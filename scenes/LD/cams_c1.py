"""Ground tracking heads and ALOTS.  One camera per cut, keyed in floating ENU."""
import math
import bpy
import numpy as np
from mathutils import Euler
import base

# Body station to follow, angular magnification ahead of the prime, f-stop,
# then measured screen marks (local frame, % right, % down).  Handles outside
# the cut let the head come in and go out already travelling.
_MARKS = {
    # Black checks turning in the light
    'S1': (54., 2.2, 5.6, [
        (-8, 38.7, 42.4), (1, 39.0, 40.0), (13, 39.3, 37.2),
        (24, 39.2, 39.3), (36, 39.4, 38.4), (47, 39.9, 36.1),
        (58, 39.6, 38.8), (67, 39.8, 38.9), (78, 40.3, 36.2)]),
    # A needle measures its fire
    'S2': (-144., 1., 8., [
        (-10, 37.7, 53.1), (1, 38.1, 50.7), (15, 38.6, 47.8),
        (29, 38.3, 50.0), (36, 38.5, 50.0), (51, 39.1, 47.1),
        (62, 38.9, 49.0), (79, 39.8, 46.7)]),
    # Vapour strips from the shoulder
    'S3': (73.1, 19.6, 8., [
        (-7, 50.8, 37.2), (2, 52.4, 35.2), (13, 54.1, 34.1),
        (21, 53.8, 36.2), (32, 55.8, 34.6), (39, 56.2, 34.4),
        (53, 55.8, 36.7), (63, 57.3, 34.6), (76, 59.5, 32.3)]),
    # The widening under the fins
    'S4': (0., 18.5, 8., [
        (-10, 52.1, 44.0), (1, 54.5, 40.8), (13, 56.8, 38.6),
        (21, 56.7, 39.4), (33, 59.3, 36.5), (40, 60.0, 36.0),
        (53, 59.6, 37.9), (70, 62.3, 34.2), (81, 64.6, 31.8)]),
    # Blue opens between diverging streams
    'S5': (0., 5.5, 5.6, [
        (-9, 41.5, 56.1), (1, 45.4, 52.2), (15, 50.9, 47.0),
        (24, 53.9, 44.8), (36, 58.6, 40.4), (47, 62.0, 38.0),
        (58, 65.6, 34.6), (68, 67.7, 32.8), (80, 69.2, 32.0)]),
}
_PRIME = 135.0


def _head(marks):
    """A smooth, non-periodic pan with continuous acceleration."""
    a = np.array(marks, dtype=float)
    t, xy = a[:, 0], a[:, 1:] / 100.
    dt = np.diff(t)
    # Natural cubic spline through the residual screen positions.
    slope = np.diff(xy, axis=0) / dt[:, None]
    m = np.diag(2 * (dt[1:] + dt[:-1]))
    m += np.diag(dt[1:-1], 1) + np.diag(dt[1:-1], -1)
    d = np.zeros_like(xy)
    d[1:-1] = np.linalg.solve(m, 6 * np.diff(slope, axis=0))

    def at(f):
        i = int(np.searchsorted(t, f)) - 1
        v = (f - t[i]) / dt[i]
        u = 1 - v
        k = ((u**3 - u) * d[i] + (v**3 - v) * d[i+1]) * dt[i]**2 / 6
        return u * xy[i] + v * xy[i+1] + k
    return at


def _glass(data, power, stop):
    """36 mm gate. S2 uses the prime directly. Other stations couple the
    prime to a tracking telescope. Represent its radial ray map directly
    with Cycles' native polynomial lens, no image scaling or compositing.
    A ray at radius r mm is atan(r / focal length) / power off the axis.
    The cubic approximation is within 0.25 px even in the 4K corners.
    """
    data.lens = _PRIME
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0.
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_fstop = stop
    data.dof.aperture_blades = 9
    data['scope_power'] = power
    if power == 1.:
        data.type = 'PERSP'
    else:
        data.type = 'PANO'
        data.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'
        data.fisheye_fov = 2 * math.atan(22. / _PRIME) / power
        data.fisheye_polynomial_k0 = 0.
        data.fisheye_polynomial_k1 = -1 / (_PRIME * power)
        data.fisheye_polynomial_k2 = 0.
        data.fisheye_polynomial_k3 = 1 / (3 * _PRIME**3 * power)
        data.fisheye_polynomial_k4 = 0.


def _level(ray, u, v, power):
    """Point the level tracking head to put the given ray at u,v."""
    x, y = (u-.5)*36./_PRIME, (.5-v)*20.25/_PRIME
    radius = math.hypot(x, y)
    if radius and power != 1.:
        scale = math.tan((radius - radius**3/3) / power) / radius
        x, y = scale*x, scale*y
    r = math.sqrt((1 + x*x + y*y) / (1 + y*y))
    alt = math.asin(ray.z * r) - math.atan(y)
    az = math.atan2(ray.x, ray.y) - math.atan2(x, math.cos(alt) - y*math.sin(alt))
    return Euler((math.pi/2 + alt, 0., -az)).to_quaternion()


def apply(shots=None):
    """Set up the requested cameras only. No render-time Python."""
    if isinstance(shots, str):
        shots = [shots]
    for sid in (_MARKS if shots is None else shots):
        if sid not in _MARKS:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None or cam.type != 'CAMERA':
            continue
        cam.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'QUATERNION'
        data = cam.data
        data.animation_data_clear()
        z, power, stop, marks = _MARKS[sid]
        _glass(data, power, stop)
        pan = _head(marks)
        for f, _ in base.samples(sid):
            pos = base.camera_at(sid, f)
            axis = base.axis(sid, f)
            cam.location = pos
            cam.rotation_quaternion = _level((axis*z-pos).normalized(), *pan(f), power)
            data.dof.focus_distance = (axis*(69. if sid == 'S3' else 42.) - pos).length
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_quaternion', frame=f)
            data.keyframe_insert('dof.focus_distance', frame=f)
        for obj in (cam, data):
            anim = obj.animation_data
            for layer in anim.action.layers:
                for strip in layer.strips:
                    for curve in strip.channelbag(anim.action_slot).fcurves:
                        for key in curve.keyframe_points:
                            key.interpolation = 'LINEAR'
