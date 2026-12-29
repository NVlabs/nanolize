"""Camera animation for B shots S1 and S4 in local frames."""
from math import asin, atan, atan2, cos, pi, sin, sqrt

import bpy
from mathutils import Vector

import base


def _frame(eye, mark, uv, lens, focus, stop):
    """Aim a level camera so that mark lands at uv, measured from top left."""
    # The ray through uv is forward + a*right + b*up in camera coordinates.
    a = (uv[0] - .5) * 36 / lens
    b = (.5 - uv[1]) * 20.25 / lens
    ray = mark - eye
    depth = ray.length / sqrt(1 + a*a + b*b)
    tilt = asin(ray.z / (depth * sqrt(1 + b*b))) - atan(b)
    pan = atan2(-ray.x, ray.y) + atan2(a, cos(tilt) - b*sin(tilt))
    axis = Vector((-sin(pan)*cos(tilt), cos(pan)*cos(tilt), sin(tilt)))
    # The plane of sharp focus is perpendicular to the optical axis.
    return eye, (pi/2 + tilt, 0., pan), lens, (focus-eye).dot(axis), stop


def _fire(b, f, u):
    # The sector which takes the glint starts exactly at the clover cut.
    v = .23*u + .77*base.smooth(1, 70, f)
    arc = sin(pi*v)
    eye = base.aircraft_point(b, 49.89 + 2.145*v + .16*arc,
                              6.075 + 1.04*v + .14*arc,
                              -1.517 + .185*v + .218*arc)
    glow = base.aircraft_point(b, *base.CATCH)
    bolt = base.aircraft_point(b, base.HEAD_X, 6.80, -1.168)
    focus = glow.lerp(bolt, base.smooth(9, 36, f))
    # Let the top arc come down into frame. The glancing screws nearly
    # stop on the negative while the camera continues to move away.
    x = .62 + .207*v + .01*sin(2*pi*v)
    y = .44 + .013*v + .074*sin(pi*(v + .135*arc))**2 - .017*base.smooth(44, 72, f)
    return _frame(eye, glow, (x, y), 70., focus, 4.8)


def _fin(b, f, u):
    # From the inland stand let the shore slip below the rising probe.
    # The sleeve crosses the name and emerges in open air above the wake.
    eye = base.ground_point(b, -120., 1306., 5.35)
    name = base.aircraft_point(b, *base.FIN_REG)
    v = base.smooth(18, 74, f)
    x = .665 - .051*base.smooth(17, 45, f) + .043*v
    # Anticipate the rotation so the probe is fully in by beat five.
    x += .067*base.smooth(35, 62, f)
    return _frame(eye, name, (x, .417 + .052*v), 135., name, 4.)


def _contact(b, f, u):
    # Sink along the truck's sightline. Pick up only part of its lift so
    # that the fixed plane of the pavement still holds the bottom edge.
    lift = base.clearance(b)
    v = .18*u + .82*base.smooth(1, 68, f)
    eye = base.world(12.35 - .89*v, -6.52 + .61*v, .755 - .60*v)
    datum = base.world(base.TRACK/2, 0., .64)
    shoulder = base.world(4.25, -.60, .59 + lift)
    return _frame(eye, datum, (.458 + .019*v, .482 + .025*v + .185*lift),
                  94., shoulder, 4.)


def _rise(b, f, u):
    # Fixed station across the strip. Hold through the vapour crest at 15,
    # then yield some of the pan and tilt to the climbing machine.
    eye = base.ground_point(b, 157., 1775., 1.94)
    mark = base.aircraft_point(b, 28., 0., 0.)
    x = .456 + .274*base.smooth(14, 91, f)
    y = .480 - .168*base.smooth(17, 82, f)
    return _frame(eye, mark, (x, y), 82., mark, 5.6)


_ANGLES = {'S1': _fire, 'S2': _fin, 'S3': _contact, 'S4': _rise}


def apply(shots=None):
    """Replace just the requested shot cameras. Pass None for the whole reel."""
    if shots is None:
        shots = _ANGLES
    elif isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        pose = _ANGLES.get(sid)
        if pose is None:
            continue
        obj = bpy.data.objects.get('CAM_' + sid)
        if obj is None:
            continue
        cam = obj.data
        obj.animation_data_clear()
        cam.animation_data_clear()
        obj.constraints.clear()
        obj.rotation_mode = 'XYZ'
        cam.sensor_fit = 'HORIZONTAL'
        cam.sensor_width = 36.
        cam.shift_x = cam.shift_y = 0.
        cam.dof.use_dof = True
        cam.dof.focus_object = None
        cam.dof.aperture_blades = 8
        n = base.LENGTHS[sid]
        for f in range(1, n+1):
            eye, angles, lens, distance, stop = pose(base.beat_frame(sid, f), f, (f-1)/(n-1))
            obj.location = eye
            obj.rotation_euler = angles
            cam.lens = lens
            cam.dof.focus_distance = distance
            cam.dof.aperture_fstop = stop
            obj.keyframe_insert('location', frame=f)
            obj.keyframe_insert('rotation_euler', frame=f)
            cam.dof.keyframe_insert('focus_distance', frame=f)
        # The moves include their easing. Run on through the shutter interval
        # at the head and tail with the same velocity as the adjacent keys.
        for block in (obj, cam):
            for fc in block.animation_data.action.fcurves:
                fc.extrapolation = 'LINEAR'
                for key in fc.keyframe_points:
                    key.interpolation = 'LINEAR'
