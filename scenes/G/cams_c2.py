"""The yellow square | camera proposal c2. All distances in LM metres.
Local frame clock. One optical gate. No scene changes outside the cameras.
"""
from math import sin, exp, radians
import bpy
from mathutils import Matrix, Vector, Quaternion, Euler
import base

V = Vector
panel = base.face
PANEL_UP = Euler(base.DSKY_ROT).to_matrix() @ V((0, 0, 1))


def ease(t):
    t = max(0., min(1., t))
    return t*t*(3.-2.*t)


def _pose(sid, f):
    t = (f - 1) / (base.FRAMES[sid] - 1)
    g = f + base.START[sid] - 1
    u = ease(.11+.78*t)
    up = V((0, 0, 1))

    if sid == 'S1':
        # Outside. Following the throat into braking.
        up = V((0, 1, 0))
        pos = V((-19.4 + 2.12*u, 3.71 - .20*u, -10.48 + 2.51*u))
        at = V((0, .16 - .063*u, -.72 + 1.38*u))
        lens, bank, stop = 37, -13.2, 4.5
        focus = V(base.BELL)
    elif sid == 'S2':
        # The tapes between the bubbles. A small kick as the load reaches this mount.
        pos = V((-.249 - .092*u, -.441 - .208*u, 5.163 + .166*u))
        at = V((.165-.059*u, -1.902, 5.148-.047*u))
        kick = .00023 + .0023*exp(-((g-90)/4.7)**2) + .00057*exp(-((g-125)/6.1)**2)
        at += kick*V((sin(g*2.1),0,sin(g*1.56)))
        lens, bank, stop = 28.25, -4.4, 2.8
        focus = V((.085, -1.894, 5.052))
    elif sid == 'S3':
        # A fixed angle on the crash bar while the horizon sweeps away.
        pos = V((-.591, -1.199-.028*u, 5.272))
        at = pos + V((-.106, -1., -.434))
        lens, bank, stop = 43, 4.75, 11
        focus = pos + (at-pos).normalized()/(.001+1.50*(1-ease((f+3)/13)))
    elif sid == 'S4':
        # Face coordinates: take the first light, then the keys under it.
        up = PANEL_UP
        pos = panel(-.271+.066*u, -.592+.046*u, .065+.125*u)
        at = panel(.0136+.005*u, -.008, .002-.009*u)
        lens, bank, stop = 53.5, -4.2, 9.5
        a = ease((f-20)/22)
        focus = panel(-.023+.029*ease((f-28)/80), -.009, .05-.100*a)
    elif sid == 'S5':
        # Settle on the empty top register and lock off before G353.
        up = PANEL_UP
        a = ease((f+4)/16)
        pos = panel(.029-.004*a, -.498+.006*a, .034+.003*a)
        at = panel(.001*a, -.007, .0364)
        lens, bank, stop = 82, -.28*(1-a), 4.5
        focus = panel(*base.R1)
    else:
        raise KeyError(sid)

    back = (pos-at).normalized()
    right = up.cross(back).normalized()
    q = Matrix((right, back.cross(right), back)).transposed().to_quaternion()
    q = q @ Quaternion((0, 0, 1), radians(bank))
    return pos, q, lens, stop, (pos-focus).dot(back)


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = base.FRAMES
    elif isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        if sid not in base.FRAMES:
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is None:
            continue
        camera.animation_data_clear()
        camera.constraints.clear()
        camera.rotation_mode = 'QUATERNION'
        data = camera.data
        data.animation_data_clear()
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36
        data.shift_x = data.shift_y = 0
        data.clip_start, data.clip_end = .004, 1e9
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.dof.aperture_blades = 8
        last = None
        for f in range(1, base.FRAMES[sid]+1):
            p, q, lens, stop, dist = _pose(sid, f)
            if last is not None and q.dot(last) < 0:
                q.negate()
            camera.location, camera.rotation_quaternion = p, q
            camera.keyframe_insert('location', frame=f)
            camera.keyframe_insert('rotation_quaternion', frame=f)
            last = q
            data.lens, data.dof.aperture_fstop = lens, stop
            data.dof.focus_distance = dist
            data.dof.keyframe_insert('focus_distance', frame=f)
        for item in (camera, data):
            for curve in item.animation_data.action.fcurves:
                for pt in curve.keyframe_points:
                    pt.interpolation = 'LINEAR'
