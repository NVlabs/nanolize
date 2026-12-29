"""Camera animation for J.S1 in local frames."""
from math import radians, sin, cos, atan2, sqrt
import bpy
from mathutils import Vector
import base


def _ease(a, b, x):
    t = min(1., max(0., (x - a) / float(b - a)))
    return t * t * (3. - 2. * t)


def _mix(a, b, x):
    return tuple(p + (q - p) * x for p, q in zip(a, b))


# ----------------------------------------------------------------- S1 · The curl
# The frame is about: a curl of paint with the shape of the nose above it.
# Opens on the match frame for the cut from I (white tip at .23,.55),
# then the lens SINKS to 46 mm above the paving and slides in until the lifted
# lip stands in profile directly below the soft bowed nose: two needles, one
# 4 mm high, one 4 m high, pointing the same way.  The 9.6 degree tilt holds the aircraft at the top edge.
S1_LOC0 = (-.125, -26.60, .066)      # the opening: scene I cuts onto this
S1_LOC1 = (-.031, -26.212, .046)     # 0.175 m from the flake, lens axis 46 mm up
S1_YAW = (19.55, 8.5)                # degrees from +v towards +u
S1_PITCH = (10.44, -3.6)              # degrees, + is up
S1_FSTOP = 11.
S1_LENS = 28.


def _pose_s1(f):
    q = _ease(4, 44, f)                      # travel: landed for the middle frame, long before the dust (f57)
    r = _ease(6, 43, f)                      # tilt
    p = _mix(S1_LOC0, S1_LOC1, q)
    # sink late: the height comes off mostly in the second half, so the opening holds
    z = S1_LOC0[2] + (S1_LOC1[2] - S1_LOC0[2]) * _ease(10, 44, f)
    p = (p[0], p[1], z)
    a = radians(S1_YAW[0] + (S1_YAW[1] - S1_YAW[0]) * r)
    e = radians(S1_PITCH[0] + (S1_PITCH[1] - S1_PITCH[0]) * r)
    axis = Vector(base.at(sin(a) * cos(e), cos(a) * cos(e), sin(e)))
    eye = Vector(base.at(*p))
    near = axis.dot(Vector(base.at(*base.FLAKE)) - eye)
    pull = _ease(14, 41, f)                  # rack from the nose (27 m) to the lip
    focus = 1. / ((1. - pull) / 27. + pull / max(near, .05))
    return tuple(eye), tuple(eye + axis), focus, S1_LENS, S1_FSTOP



POSES = {'S1': _pose_s1}
CLIP = {'S1': (.012, 150000.)}


def _one(sid):
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None or cam.type != 'CAMERA' or sid not in POSES:
        return False
    data = cam.data
    for owner in (cam, data):
        if owner.animation_data:
            owner.animation_data_clear()
    for con in list(cam.constraints):
        cam.constraints.remove(con)
    cam.parent = None
    cam.rotation_mode = 'XYZ'
    cam.scale = (1., 1., 1.)
    cam.delta_location = (0., 0., 0.)
    cam.delta_rotation_euler = (0., 0., 0.)
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0.
    data.clip_start, data.clip_end = CLIP[sid]
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    frames = base.FRAMES.get(sid, 140)
    prev = None
    for frame in range(1, frames + 1):
        p, aim, focus, lens, fstop = POSES[sid](frame)
        cam.location = p
        e = (Vector(aim) - Vector(p)).to_track_quat('-Z', 'Y').to_euler('XYZ')
        if prev is not None:
            e.make_compatible(prev)
        prev = e.copy()
        cam.rotation_euler = e
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
        data.lens = lens
        data.dof.aperture_fstop = fstop
        data.dof.focus_distance = focus
        data.dof.keyframe_insert('focus_distance', frame=frame)
    return True


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if shots is None:
        shots = list(POSES)
    if isinstance(shots, str):
        shots = [shots]
    done = []
    for sid in shots:
        try:
            if _one(sid):
                done.append(sid)
        except Exception as err:            # never break the build for a camera
            print('Camera: %s skipped: %s' % (sid, err))
    return done
