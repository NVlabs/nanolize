"""Camera animation for I shots S3 in local frames."""
from math import asin, atan, atan2, cos, sin, pi, sqrt, exp
import bpy
from mathutils import Vector
import base


def _bearing(eye, point, uv, lens):
    """Euler XYZ for a level horizon with point at uv on the negative."""
    x, y, z = point - eye
    h = (uv[0] - .5) * 36 / lens
    v = (.5 - uv[1]) * 20.25 / lens
    tilt = asin(z * sqrt((1 + h*h + v*v) / (x*x + y*y + z*z))) - atan(v)
    yaw = atan2(y, x) + atan2(h, cos(tilt) - v*sin(tilt))
    return pi/2 + tilt, 0., yaw - pi/2


def _approach(f, lens):
    # A band of moving earth behind the chrome, then a patch of darkness
    # catching the tyre. Leave the lens on the tread after the glint.
    t = (f - 1) / 83
    w = .19*t + .81*base.smooth(t*1.175)
    eye = base.rw(-7.51, -.645, 4.34).lerp(base.rw(-5.18, -1.08, 4.41), w)
    glint = base.piston(f, 'S', -.067, -.098, .649)
    tread = base.rw(-1.10, 3.51, .77)
    focus = glint.lerp(tread, .91*base.smooth((f-8)/46))
    u = .421 - .048*w + .00043*sin(.19*f)
    v = .554 - .335*w + .00084*sin(.156*f) + .0004*sin(.57*f)
    return eye, _bearing(eye, glint, (u, v), lens), focus


def _strike(f, lens):
    F = f + base.OFFSET['S2']
    # Stay below the hub. Start the lift at the second slap. Ease the
    # sideways part of the travel early to give the last look to the seal.
    a = base.smooth((f+2)/47)
    height = .446 - .378*base.smooth((f+1)/31) + .083*base.smooth((f-31)/14)
    eye = base.rw(2.845 - .523*a, .38 + .37*a, height)
    lift = base.smooth((f-36)/45)
    bend = base.smooth((f-39)/41)
    eye = eye.lerp(base.rw(-.065, 2.661, 1.219), 1 - (1-lift)**1.32)
    eye += base.rw(-.205, -.205, .054) * (4*bend*(1-bend))

    heel = base.rw(base.CONTACT_X, base.CONTACT_Y['SI'], base.surface(base.REAR))
    # Follow part of the stroke with the head and all of it with focus.
    wiper = base.WIPER - base.LOAD
    seal = base.piston(F, 'S', -.015, -.132, wiper + .43*base.extension(F))

    def bump(impact):
        d = max(f-impact, 0)
        return sin(d*.93) * exp(-d*.195)

    # Start on the heel, carry only the two axle strikes through the head.
    # By the first recoil let the lurch of the lines lead the tilt.
    v = .826 + .044*base.smooth((f-16)/24) + .007*bump(29) + .004*bump(33.5)
    on_tyre = _bearing(eye, heel, (.586 + .00045*sin(.219*f), v), lens)
    settle = base.smooth((f-42)/32)
    on_seal = _bearing(eye, seal, (.448-.029*settle, .114+.217*settle), lens)
    direction = Vector(on_tyre).lerp(Vector(on_seal), base.smooth((f-34)/8))

    lip = base.piston(F, 'S', -.017, -.132, wiper + .001 + base.extension(F))
    focus = base.rw(.743, 3.416, .401).lerp(lip, base.smooth((f-29)/28))
    return eye, direction, focus


def _rollout(f, lens):
    # Level track off the port bow. Pan with only part of the descent
    # so that the long white point can be seen to fall against the trees.
    F = f + base.OFFSET['S3']
    t = (f - 1) / 111
    w = .21*t + .79*base.smooth(t)
    eye = base.rw(-158.1 + 2.24*w, -59., 4.43)
    point = base.rw(-34.86 + base.drift(F), 0., 2.565)
    u = .27 - .049*w + .00056*sin(.138*f)
    v = .634 - .078*base.smooth((f-3)/63) + .00074*sin(.125*f)
    focus = base.air(F, 13., -1., 0.)
    return eye, _bearing(eye, point, (u, v), lens), focus


_SHOTS = {
    'S1': (_approach, 40., 4.),
    'S2': (_strike, 35., 5.6),
    'S3': (_rollout, 129., 4.),
}


def apply(shots=None):
    """Set up the selected camera moves in shot-local time."""
    if isinstance(shots, str):
        shots = (shots,)
    for sid in (_SHOTS if shots is None else shots):
        if sid not in _SHOTS:
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is None:
            continue
        pose, lens, stop = _SHOTS[sid]
        data = camera.data
        camera.animation_data_clear()
        data.animation_data_clear()
        camera.constraints.clear()
        camera.rotation_mode = 'XYZ'
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36.
        data.lens = lens
        data.shift_x = data.shift_y = 0.
        data.dof.use_dof = True
        data.dof.focus_object = None
        data.dof.aperture_blades = 8
        data.dof.aperture_fstop = stop
        for f in range(0, base.FRAMES[sid]+2):
            eye, direction, focus = pose(f, lens)
            camera.location = eye
            camera.rotation_euler = direction
            forward = camera.rotation_euler.to_matrix() @ Vector((0., 0., -1.))
            data.dof.focus_distance = (focus-eye).dot(forward)
            camera.keyframe_insert(data_path='location', frame=f)
            camera.keyframe_insert(data_path='rotation_euler', frame=f)
            data.dof.keyframe_insert(data_path='focus_distance', frame=f)
        for block in (camera, data):
            for curve in block.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = 'LINEAR'
