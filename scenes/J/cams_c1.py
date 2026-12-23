"""Tranquility Base · camera proposal c1. All transforms in metres.
The three cabin cameras use the airframe's axes, with their motion baked
out to world coordinates. Ground cameras have no tie to the moving LM.
"""
import bpy
from mathutils import Vector, Matrix
import base as B

_SHOTS = ('S1', 'S2', 'S3', 'S4', 'S5', 'S6')


def _ease(f, start, end):
    t = min(1., max(0., (f - start) / (end - start)))
    return t*t*t*(10 + t*(-15 + 6*t))


# Lens, eye, optical axis target, focus mark, f-number.
def _view(sid, f):
    if sid == 'S1':
        # One continuing shot with I. No pan, refocus or change of gate.
        return 34.58, B.RIGHT_EYE, B.RIGHT_AIM, None, 0
    if sid == 'S2':
        # Keep the nameplate plane and the dome in the same focus band.
        return 85, (.298,-1.626,5.207), (.1705,-1.921,5.196), (.187,-1.925,5.193), 15
    if sid == 'S3':
        # Optical centre sits between the streams for the whole descent.
        return 54, (-.41,8.98,.25), (-1.647,4.4,.612), (-1.23,4.64,.11), 12
    if sid == 'S4':
        # Stationary focus across the ragged edge, even before the dust clears.
        return 78, (-16.12,2.12,1.018), (-17.680,3.301,.096), (-17.528,3.286,.141), 7.5
    if sid == 'S5':
        # Rise past the cuff, then pick up the paper above the thumb.
        u = _ease(f, 36, 149)
        eye = Vector((-.186,-1.605,4.675)) + u*Vector((-.034,.180,.062))
        aim = Vector((.336,-1.636,4.586)) + u*Vector((.002,-.012,.034))
        mark = Vector((.292,-1.671,4.584)).lerp(Vector(B.CHECK_CARD), _ease(f, 62, 145))
        return 46, eye, aim, mark, 9.5
    if sid == 'S6':
        # Low horizon with Earth and all four dishes in one rectilinear field.
        eye = Vector((16.,-16.75,1.64))
        return 14, eye, eye+B.direction(286.,26.5), None, 0


def _set(sid, camera):
    camera.animation_data_clear()
    camera.constraints.clear()
    camera.rotation_mode = 'QUATERNION'
    data = camera.data
    data.animation_data_clear()
    data.type = 'PERSP'
    data.sensor_width = 36.
    data.sensor_fit = 'HORIZONTAL'
    data.clip_start, data.clip_end = .009, 1.e9
    data.shift_x, data.shift_y = (-.016,.0018) if sid == 'S6' else (0.,0.)
    dof = data.dof
    dof.focus_object = None
    dof.aperture_blades = 9

    local = sid in ('S1','S2','S5')
    end = B.FRAMES[sid]
    # Add a sample on either side of moving shots for the shutter interval.
    frames = range(end+2) if local else (1,end)
    prior = None
    for f in frames:
        focal, eye, aim, mark, stop = _view(sid,f)
        axis = Vector(aim)-Vector(eye)
        quat = axis.to_track_quat('-Z','Y')
        pose = Matrix.Translation(eye) @ quat.to_matrix().to_4x4()
        if local:
            pose = B.lm_matrix(sid,f) @ pose
        orient = pose.to_quaternion()
        if prior is not None and prior.dot(orient) < 0:
            orient.negate()
        prior = orient
        camera.location = pose.translation
        camera.rotation_quaternion = orient
        camera.keyframe_insert('location',frame=f)
        camera.keyframe_insert('rotation_quaternion',frame=f)
        data.lens = focal
        dof.use_dof = mark is not None
        if mark is not None:
            dof.aperture_fstop = stop
            dof.focus_distance = (Vector(mark)-Vector(eye)).dot(axis.normalized())
            if sid == 'S5':
                dof.keyframe_insert('focus_distance',frame=f)
    for target in (camera, data):
        if target.animation_data and target.animation_data.action:
            for curve in target.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'


def apply(shots=None):
    """Set up each requested shot, or all six cameras by default."""
    if shots is None:
        shots = _SHOTS
    if isinstance(shots,str):
        shots = (shots,)
    for sid in shots:
        if sid not in _SHOTS:
            continue
        camera = bpy.data.objects.get('CAM_'+sid)
        if camera is not None:
            _set(sid, camera)
