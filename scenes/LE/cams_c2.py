"""The empty ring • camera proposal C2. All dimensions in metres except optics."""
import bpy
from mathutils import Vector, Matrix
import base as b

# Long-lens heads on the three reconstructed sea stations. Afocal telescope
# magnifications in front of the prime. Use the paraxial, parallel-ray
# limit at these ranges. Keep the true field width at the tracked plane.
_PRIME = 135.0
_POWER = {'S1': 56., 'S2': 35.5, 'S3': 130.}

# Sighting marks are (local frame, x from left, y from top). Track the
# F-1 exit plane in the first view and the separation plane in S2 and S3.
_PAN = {
    'S1': [(-293,.498,.50),(-6,.452,.529),(18,.509,.488),(29,.500,.497),
           (48,.548,.451),(60,.555,.445),(69,.549,.449),
           (83,.566,.429),(93,.563,.421),(116,.604,.406)],
    'S2': [(-8,.548,.460),(10,.568,.425),(19,.566,.429),
           (36,.530,.487),(49,.536,.490),(65,.577,.461),
           (78,.569,.469),(94,.594,.455)],
    'S3': [(-9,.495,.537),(12,.538,.491),(27,.520,.506),
           (42,.540,.488),(52,.550,.465),(60,.545,.466),(79,.587,.431)]
}
# S-II rigid analogue. Jacket edges are just closer than the focus.
_AFT = (-4.38, .36, 46.56)
_GLASS = 29.15
_LAST = (.570,.483)
_SHIFT = (-.088, -.035)


def _pin(sid,f):
    """Cubic Hermite through sighting marks with continuous velocity."""
    keys = _PAN[sid]
    for i,(start,x,y) in enumerate(keys[:-1]):
        end,u,v = keys[i+1]
        if f > end:
            continue
        before = keys[max(0,i-1)]
        after = keys[min(len(keys)-1,i+2)]
        d = end-start
        a = max(0.,(f-start)/d)
        ease = a*a*(3.-2.*a)
        def axis(j,p,q):
            incoming = d*(q-before[j])/(end-before[0])
            outgoing = d*(after[j]-p)/(after[0]-start)
            return p+(q-p)*ease+a*(1-a)*((1-a)*incoming-a*outgoing)
        return axis(1,x,u),axis(2,y,v)
    return keys[-1][1:]


def _axes(forward,zenith):
    front = forward.normalized()
    right = front.cross(zenith).normalized()
    return Matrix((right,right.cross(front),-front)).transposed()


def _keys(cam,f):
    cam.keyframe_insert(data_path='location',frame=f)
    cam.keyframe_insert(data_path='rotation_quaternion',frame=f)


def _station(cam,sid):
    lens = cam.data
    lens.type = 'ORTHO'
    lens.lens = _PRIME
    lens.clip_start = 10.
    lens.dof.use_dof = False
    lens.shift_x = lens.shift_y = 0.
    zenith = Vector((0,0,1))
    for f,t in b.samples(sid):
        x,y = _pin(sid,f)
        cam.location = b.camera_pos(sid,f)
        sight = b.station(b.AIM_Z[sid],t)-cam.location
        field = lens.sensor_width*sight.length/(lens.lens*_POWER[sid])
        # Put the operator lag into head rotation. This way shutter blur
        # follows the changing aim even though Cycles holds gate offsets.
        error = Vector(((.5-x)*field,(y-.5)*field*9/16,0.))
        target = sight + _axes(sight,zenith)@error
        cam.rotation_quaternion = _axes(target,zenith).to_quaternion()
        lens.ortho_scale = field
        lens.keyframe_insert(data_path='ortho_scale',frame=f)
        _keys(cam,f)


def _bracket(cam):
    lens = cam.data
    lens.type = 'PERSP'
    lens.lens = _GLASS
    lens.clip_start = .032
    lens.dof.use_dof = True
    lens.dof.aperture_fstop = 8.0
    lens.dof.focus_object = None
    lens.dof.focus_distance = 12.0
    lens.dof.aperture_blades = 7
    cam.location = _AFT
    # Sight once on the bench at the final centre. The attitude hold
    # keeps the bracket level. No pan, zoom or lens pull at release.
    local = b.attitude(b.RELEASE).transposed()
    up = local @ Vector((0,0,1))
    end = (local @ b.subject('S4')-cam.location).normalized()
    lens.shift_x, lens.shift_y = _SHIFT
    x = (_LAST[0]-.5+lens.shift_x)*36/_GLASS
    y = ((.5-_LAST[1])*20.25+36*lens.shift_y)/_GLASS
    view = end
    for _ in range(6):
        basis = _axes(view,up)
        view = (end*(1+x*x+y*y)**.5-basis@Vector((x,y,0))).normalized()
    cam.rotation_quaternion = _axes(view,up).to_quaternion()
    for f in (0,1,b.FRAMES['S4'],b.FRAMES['S4']+1):
        _keys(cam,f)


def apply(shots=None):
    """Set up the selected CAM_ objects, or all four if shots is None."""
    if shots is None:
        shots = b.FRAMES
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if not isinstance(sid, str) or sid not in b.FRAMES:
            continue
        cam = bpy.data.objects.get('CAM_'+sid)
        if cam is None or cam.type != 'CAMERA':
            continue
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        cam.constraints.clear()
        cam.data.sensor_fit = 'HORIZONTAL'
        cam.data.sensor_width = 36.
        cam.data.clip_end = 1.e9
        cam.rotation_mode = 'QUATERNION'
        if sid == 'S4':
            _bracket(cam)
        else:
            _station(cam,sid)
        for ob in (cam,cam.data):
            if ob.animation_data and ob.animation_data.action:
                for fc in ob.animation_data.action.fcurves:
                    for key in fc.keyframe_points:
                        key.interpolation = 'LINEAR'
