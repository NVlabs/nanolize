"""F · A line in the metal opens to become the distance between the ships."""
from math import radians, sin, cos, pi
import bpy
from mathutils import Vector as V
import base

_X, _Y, _Z = V((1,0,0)), V((0,1,0)), V((0,0,1))


def _compose(eye, mark, up, roll, lens, x, y, stop, plane=0.):
    """Put the mark at (x,y) from the top left of a 36 mm, 16:9 gate.
    The focus plane offset is measured in metres along the viewing axis.
    """
    axis = base.orientation(eye, mark, up, roll)
    ray = V(((x - .5)*36, (.5 - y)*20.25, -lens)).normalized()
    rotation = axis @ ray.rotation_difference(-_Z)
    depth = (mark-eye).dot(rotation @ -_Z)
    return eye, rotation, lens, stop, depth + plane


def _setup(sid, f):
    t = (f-1)/(base.FRAMES[sid]-1)
    u = .34*t + .66*base.smooth(t)
    if sid == 'S1':
        # A silver hairline turns into a strip of highlands. Keep the camera
        # almost in the plane of separation to see through the early slit.
        a = radians(22.15 + 3.36*u)
        sight = V((0, cos(a), sin(a)))
        line = base.A0
        north = (sight - line*sight.dot(line)).normalized()
        eye = north*(2.45 + .18*u) - line*(.076 + .068*u)
        # The near nickel lands lie well in front of the centre of the bore.
        return _compose(eye, V((0,0,0)), -_Z, 43.8 - 2.8*u, 35.,
                        .51 - .024*u, .375 + .03*u, 6.3, -.412)

    if sid == 'S2':
        # The same gap now spans twelve metres. Keep the black between
        # the collars and the uppermost needle clear of the curved limb.
        eye = V((-21.05 + 2.39*u, 25.15 + 1.15*u, 4.86 + .25*u))
        return _compose(eye, V((-1,0,0)), -_Z, 3.8, 35.,
                        .564 + .002*u, .604, 5.6, -2.8)

    l, q, c, r = base.pose(sid, f)
    if sid == 'S3':
        # Three needles turn under four pads. Refer the frame to the fixed
        # inspection axis, allowing the ladder and radar to turn past us.
        center = base.along(l, q, (0,0,base.LM_CG))
        eye = center + V((12.85 + .50*u, -18.09 + .36*u, 12.10 + .05*u))
        return _compose(eye, center, base.INSPECT_AXIS, -7., 44.,
                        .448 - .041*u, .464, 4.5, -1.75)

    # One cabin recedes between the needles. Look from beneath the idle
    # bell down the bisector of the +X and +Y legs in Eagle coordinates.
    fore = (_X + _Y).normalized()
    side = fore.cross(_Z)
    # Begin the retreat first. Let the lateral move carry through the cut
    # as the cabin nearly settles on screen.
    bend = sin(pi*t)
    back = .71*t + .29*u + .164*bend
    slide = .84*t + .16*u - .067*bend
    off = -fore*(4.63 + 2.28*back) + side*(-1.32 + 4.72*slide) - _Z*(1.20 + .34*u)
    eye = base.along(l, q, off)
    cm = base.along(c, r, (0,0,5.65))
    return _compose(eye, cm, q@_Z, -1.1 + 2.55*u, 28.,
                    .552 + .048*back, .522 - .055*u, 4.5)


def apply(shots=None):
    """Set the selected CAM objects, or all four by default."""
    if shots is None:
        shots = base.FRAMES
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in base.FRAMES:
            continue
        cam = bpy.data.objects.get('CAM_'+sid)
        if cam is None:
            continue
        data = cam.data
        cam.animation_data_clear()
        cam.constraints.clear()
        data.animation_data_clear()
        cam.rotation_mode = 'QUATERNION'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36.
        data.clip_end = 1.e9
        data.clip_start = .018
        data.shift_x = data.shift_y = 0.
        data.dof.use_dof = True
        data.dof.focus_object = None
        prev = None
        for f in range(1, base.FRAMES[sid]+1):
            p, rot, lens, stop, focus = _setup(sid, f)
            if prev is not None and prev.dot(rot) < 0.:
                rot = -rot
            prev = rot
            cam.location = p
            cam.rotation_quaternion = rot
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_quaternion', frame=f)
            data.lens = lens
            data.dof.aperture_fstop = stop
            data.dof.focus_distance = focus
            data.dof.keyframe_insert('focus_distance', frame=f)
        for owner in (cam, data):
            for curve in owner.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'
