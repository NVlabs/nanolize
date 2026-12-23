"""G • The yellow square. Five camera mounts in LM metres, shot-local time."""
from math import sin, exp, radians

import bpy
from mathutils import Vector, Quaternion, Matrix, Euler
from base import BELL, DSKY_POS, DSKY_ROT, FRAMES, R1, TILE

_UP = Vector((0, 0, 1))
_INSTRUMENT = Euler(DSKY_ROT).to_matrix()
_PLATE = _INSTRUMENT @ _UP


def _face(x, y, z):
    """Face coordinates in metres, x across to the right and z up."""
    return Vector(DSKY_POS) + _INSTRUMENT @ Vector((x, y, z))


def _ease(t):
    t = max(0., min(t, 1.))
    return t*t*(3 - 2*t)


def _compose(sid, f):
    """Eye, centre, vertical, roll, focal length, stop and focus plane."""
    u = _ease((f - 1) / (FRAMES[sid] - 1))
    if sid == 'S1':
        # One black mouth leading west. Allow the ship to overtake the lens.
        eye = Vector((-17.47 + 1.36*u, 3.90 - .40*u, -10.42 + .90*u))
        aim = Vector((0, .12, -.63 + .95*u))
        return eye, aim, Vector((0, 1, 0)), -9.3, 35.5, 6.3, Vector(BELL)
    if sid == 'S2':
        # Running tapes between standing backs. Cross the crater sightline on frame 40.
        v = _ease((f-1)/64)
        eye = Vector((-.234 - .048*v, -.430 - .311*v, 5.177 + .097*v))
        aim = Vector((.144 - .057*u, -1.89, 5.163 - .084*u))
        # Two packets of vibration through the mount at full throttle and roll.
        shake = .0022*exp(-((f-19)/4)**2) + .00048*exp(-((f-55)/7)**2)
        aim += Vector((sin(f*2.13), 0, sin(f*1.84+.7)))*shake
        return eye, aim, _UP, -1.5, 29, 3.8, Vector((.12, -1.896, 5.041))
    if sid == 'S3':
        # Two worlds trade one opening. The cabin vertical stays fixed.
        v = _ease((f-1)/30)
        eye = Vector((-.609 + .017*v, -1.197 - .018*v, 5.275))
        aim = eye + Vector((-.10752, -1, -.257 - .19893*v))
        # Focus in dioptres from the bar to the landscape.
        focus = 1/(.0002 + 1.79*(1-_ease((f-1)/16)))
        return eye, aim, _UP, 0, 43, 11, focus
    if sid == 'S4':
        # Yellow interrupts. One finger answers. Follow it from left to right.
        v = _ease((f-20)/93)
        # Lift past the cuff between VERB and 5 so the next cap reads in time.
        eye = _face(-.235 + .043*v, -.581 + .030*v, .031 + .092*_ease((f-16)/77))
        # At frame 20 the centre of PROG replaces the disc at the end of S3.
        aim = _face(.0229 - .0059*v, -.008, .0044*(1-v))
        # Favour the first bank for both returns, then cross for 9 and ENTR.
        focus = _face(*TILE)
        focus = focus.lerp(_face(-.048, -.013, -.049), _ease((f-21)/21))
        focus = focus.lerp(_face(.051, -.012, -.046), _ease((f-69)/40))
        return eye, aim, _PLATE, 1.35, 53, 11, focus
    if sid == 'S5':
        # Blank glass, then five digits. Keep the plane through R1 fixed.
        eye = _face(.014, -.465, .035)
        aim = _face(.003, -.0074, .0365)
        return eye, aim, _PLATE, 0, 81, 5.6, _face(*R1)


def apply(shots=None):
    """Set the requested CAM_ objects, ignoring shot ids outside this scene."""
    if shots is None:
        shots = FRAMES
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in FRAMES:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None or cam.type != 'CAMERA':
            continue
        data = cam.data
        cam.animation_data_clear()
        data.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'QUATERNION'
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36.
        data.clip_start, data.clip_end = .004, 1e9
        data.shift_x = data.shift_y = 0.
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.dof.aperture_blades = 8
        last = None
        for frame in range(1, FRAMES[sid] + 1):
            eye, aim, up, roll, lens, stop, focus = _compose(sid, frame)
            back = (eye-aim).normalized()
            right = up.cross(back).normalized()
            rot = Matrix((right, back.cross(right), back)).transposed().to_quaternion()
            rot = rot @ Quaternion(_UP, radians(roll))
            if last is not None and rot.dot(last) < 0:
                rot.negate()
            last = rot
            cam.location, cam.rotation_quaternion = eye, rot
            data.lens = lens
            data.dof.aperture_fstop = stop
            data.dof.focus_distance = (eye-focus).dot(back) if isinstance(focus, Vector) else focus
            cam.keyframe_insert('location', frame=frame)
            cam.keyframe_insert('rotation_quaternion', frame=frame)
            data.dof.keyframe_insert('focus_distance', frame=frame)
        for item in (cam, data):
            for curve in item.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'
