"""Four locked optics for The empty ring. All movement is in the camera keys."""
from math import sin, cos, atan, atan2, asin, sqrt, tan, hypot
import bpy
from mathutils import Vector, Matrix
import base as b

# The three sea telescopes share one 125 mm camera lens. Fixed-power
# afocal front optics at the instrument. No zoom or film-plane movement.
_LENS = 125.
_POWER = {'S1':62., 'S2':37., 'S3':135.}

# Tracker error in gate fractions from the upper left. The operator
# follows the nozzle plane on S1, then the S-II side of the first joint.
# Separate times for pan and tilt corrections, including the cut handles.
_POINTS = {
    'S1': (
        [(-294,.465),(-8,.462),(19,.507),(32,.495),(54,.533),
         (66,.525),(82,.545),(99,.515),(119,.534)],
        [(-294,.534),(-6,.541),(15,.489),(29,.499),(56,.456),
         (69,.464),(79,.442),(98,.492),(115,.477)]),
    'S2': (
        [(-12,.546),(5,.5776),(19,.562),(41,.577),(49,.575),
         (79,.507),(96,.5213)],
        [(-10,.488),(8,.4665),(18,.48),(36,.47),(48,.49),
         (65,.475),(83,.526),(96,.513)]),
    'S3': (
        [(-11,.496),(16,.538),(27,.533),(47,.564),(56,.562),(81,.591)],
        [(-8,.541),(12,.499),(25,.507),(50,.467),(57,.468),(80,.424)])
}
_MOUNT = (-4.35,.42,46.56)
_GLASS = 28.25
_END = (.57,.493)
_SHIFT = -.124


def _drift(keys,frame):
    for (a,y),(b,z) in zip(keys,keys[1:]):
        if frame <= b:
            u = max(0.,(frame-a)/(b-a))
            return y+(z-y)*u*u*(3.-2.*u)
    return keys[-1][1]


def _point(sid,f):
    pan,tilt = _POINTS[sid]
    return _drift(pan,f),_drift(tilt,f)


def _pointing(line,x,y):
    # Resolve the pan and elevation that put line through (x,y,-1)
    # in camera space. Zero roll referred to local ENU vertical.
    z = line.normalized().z
    el = asin(z*sqrt((1+x*x+y*y)/(1+y*y))) - atan(y)
    az = atan2(line.y,line.x) + atan2(x, cos(el) - y*sin(el))
    sight = Vector((cos(az)*cos(el), sin(az)*cos(el), sin(el)))
    right = Vector((sin(az),-cos(az),0))
    return Matrix((right,right.cross(sight),-sight)).transposed()


def _pose(cam,f,position,rotation):
    cam.location = position
    cam.rotation_quaternion = rotation.to_quaternion()
    cam.keyframe_insert('location',frame=f)
    cam.keyframe_insert('rotation_quaternion',frame=f)


def _track(cam,sid):
    # Keep the sea station at its geographical position and model the
    # telescope optically. Cycles' lens polynomial maps actual gate radius
    # (mm) to incoming ray angle. A rectilinear taking lens behind M-power
    # glass sees atan(r/f)/M. The cubic keeps the native spherical glass
    # projection accurate over the 36 x 20.25 mm gate.
    d = cam.data
    m = _POWER[sid]
    d.lens = _LENS
    d.type = 'PANO'
    d.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'
    k = 1/(_LENS*m)
    c = .3289/_LENS**2   # cubic fit to atan across this sensor
    d.fisheye_polynomial_k0 = 0.
    d.fisheye_polynomial_k1 = -k
    d.fisheye_polynomial_k2 = 0.
    d.fisheye_polynomial_k3 = k*c
    d.fisheye_polynomial_k4 = 0.
    d.clip_start = 10.
    d.dof.use_dof = False
    for f,t in b.samples(sid):
        site = b.camera_pos(sid,f)
        line = b.station(b.AIM_Z[sid],t) - site
        x,y = _point(sid,f)
        x,y = (x-.5)*36., (.5-y)*20.25
        radius = hypot(x,y)
        a = tan(k*radius*(1.-c*radius**2))/radius if radius else k
        _pose(cam,f,site,_pointing(line,x*a,y*a))


def _bracket(cam):
    d = cam.data
    d.type = 'PERSP'
    d.lens = _GLASS
    d.clip_start = .032
    d.dof.use_dof = True
    d.dof.focus_distance = 8.5
    d.dof.aperture_fstop = 9.
    d.dof.aperture_blades = 7
    d.dof.focus_object = None
    seat = b.attitude(b.RELEASE)
    line = b.subject('S4')-seat @ Vector(_MOUNT)
    x,y = _END
    # Offset the fixed gate to balance the two nozzles without rolling
    # the limb. The bracket and its optical axis never follow the skirt.
    d.shift_x = _SHIFT
    fixed = seat.transposed() @ _pointing(
        line,(x-.5+d.shift_x)*36./_GLASS,(.5-y)*20.25/_GLASS)
    n = b.FRAMES['S4']
    for f in (0,1,n,n+1):
        _pose(cam,f,_MOUNT,fixed)


def apply(shots=None):
    """Install all four setups, or just the specified existing cameras."""
    if shots is None:
        shots = b.FRAMES
    if isinstance(shots,str):
        shots = [shots]
    for sid in shots:
        if sid not in b.FRAMES:
            continue
        cam = bpy.data.objects.get('CAM_'+sid)
        if cam is None:
            continue
        cam.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'QUATERNION'
        d = cam.data
        d.animation_data_clear()
        d.shift_x = d.shift_y = 0.
        d.sensor_fit = 'HORIZONTAL'
        d.sensor_width = 36.
        d.sensor_height = 20.25
        d.clip_end = 1.e9
        if sid == 'S4':
            _bracket(cam)
        else:
            _track(cam,sid)
        for curve in cam.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
