"""Follow the real shoulder rig before drifting out to a passenger-side tracking arm."""

import bpy, math, numpy as np
from mathutils import Matrix, Vector
import chassis, track, reveal


def ease(a, b, x):
    v = min(1.0, max(0.0, (x - a) / (b - a)))
    return v * v * (3.0 - 2.0 * v)


# p, eye xyz, attention xyz, prime. All metres in car-following space.
path = [
    (0.0, -0.436, -0.178, 1.128, 0.23, 0.019, 1.00, 16.0),
    (0.10, -0.556, -0.213, 1.167, 0.28, 0.025, 0.98, 16.9),
    (0.20, -1.042, -0.427, 1.25, 0.38, 0.046, 0.893, 20.5),
    (0.31, -1.735, -0.660, 1.39, 0.36, 0.07, 0.781, 23.4),
    (0.43, -2.833, -1.193, 1.586, 0.304, 0.072, 0.624, 26.5),
    (0.55, -4.07, -2.36, 1.81, 0.081, 0.041, 0.489, 31.9),
    (0.655, -3.994, -3.804, 1.737, 0.062, 0.039, 0.528, 39.8),
    (0.79, -2.518, -5.06, 1.47, 0.037, 0.006, 0.534, 43.2),
    (0.94, -0.47, -5.61, 1.18, 0.076, 0.004, 0.552, 43.7),
    (1.054, 1.15, -5.52, 1.042, 0.094, 0.005, 0.553, 43.9),
    (1.23, 3.04, -4.635, 1.037, 0.122, 0.002, 0.537, 43.8),
]


def sample(t):
    for j in range(len(path) - 1):
        a, b = path[j : j + 2]
        if t <= b[0]:
            break
    v = path[max(j - 1, 0)]
    w = path[min(j + 2, len(path) - 1)]
    h = b[0] - a[0]
    u = min(1, max(0, (t - a[0]) / h))

    def interp(i):
        l = (b[i] - v[i]) / (b[0] - v[0]) if j else 0
        r = (w[i] - a[i]) / (w[0] - a[0])
        return a[i] + (b[i] - a[i]) * u * u * (3 - 2 * u) + h * u * (1 - u) * (l * (1 - u) - r * u)

    return [interp(i) for i in range(1, 8)]


def setup(c):
    chassis.setup(c)
    track.setup(c)
    if c.take == "chassis":
        c.view = c.obj["CAM_S1"]
        print(
            "MATCH CAM",
            c.view.data.type,
            c.view.data.lens,
            c.view.data.sensor_width,
            c.view.data.shift_x,
            c.view.data.shift_y,
            flush=True,
        )
        reveal.setup(c)
        c.soft = c.light(
            "Bounced skylight", (-0.46, -0.15, 1.57), (0.25, 0.2, 0.67), 7.5, 0.96, (0.85, 0.937, 1)
        )


def update(c, u, f):
    chassis.update(c, u, f)
    track.update(c, u, f)
    bpy.context.view_layer.update()
    if c.take == "suspension":
        # Rear-left is the largest measured landing stroke (-35 to +42 mm).
        # Start on the damper, descend to the contact patch, then travel around
        # the driver's side after droop, touchdown and the first full rebound.
        lower = ease(0.01, 0.29, u)
        clear = ease(0.55, 0.99, u)
        swing = ease(0.54, 1.105, u)
        az = math.radians(25.0 - 13.0 * ease(0.0, 0.40, u) + 6.0 * u + 60.0 * swing)
        extent = 2.04 + 0.52 * lower + 0.13 * u + 3.02 * clear
        tx = -1.255 * (1.0 - clear) - 0.035 * clear
        ty = 0.584 * (1.0 - clear) + 0.037 * clear
        ex = tx - extent * math.cos(az)
        ey = ty + extent * math.sin(az)
        # Use the smoothed road datum below the dolly, independent of spring travel
        # and body pitch. There is no simulated vibration or extra chassis movement.
        row = max(2, min(len(c.route_z) - 3, round((f - 1.0) * c.hz / 24.0 - c.sample0 * c.hz)))
        speed = max(0.018, float(np.linalg.norm(c.route_car[row + 2, :2] - c.route_car[row - 2, :2]) * 0.25))

        def grade(x):
            t = max(0.0, min(len(c.route_z) - 2.0, row + x / speed))
            k = int(t)
            return float((1.0 - (t - k)) * c.route_z[k] + (t - k) * c.route_z[k + 1] - c.route_z[row])

        h = 0.38 - 0.236 * lower + 0.053 * u + 0.74 * ease(0.57, 0.91, u)
        # Lift the travelling arm clear of the outer berm on its final arc.
        h += 0.14 * ease(2.12, 3.35, abs(ey)) * (1.0 - clear)
        eye = Vector((ex, ey, h + grade(ex)))
        focus = 0.536 - 0.118 * lower + 0.028 * ease(0.25, 0.56, u) + 0.159 * clear
        target = Vector((tx, ty, focus + grade(tx)))
        c.aim(eye, target, lens=52.0 - 2.9 * lower - 4.55 * clear)
        return
    p = max(0.0, (c.t * 24 - 553) / 185.0)
    c.reveal = p
    reveal.update(c, u, f)
    cam = c.view.matrix_world.copy()
    start = c.view.data
    a = sample(p)
    drift = ease(0.01, 0.34, p)
    eye = Vector(a[:3])
    target = Vector(a[3:6])
    delta = cam.translation - Vector(path[0][1:4])
    eye += delta * (1.0 - drift)
    rot = cam.to_quaternion().slerp((target - eye).to_track_quat("-Z", "Y"), drift)
    c.cam.matrix_world = Matrix.Translation(eye) @ rot.to_matrix().to_4x4()
    c.cam.data.lens = a[6] + (start.lens - 16) * (1.0 - drift)
    c.cam.data.sensor_width = 36 + (start.sensor_width - 36) * (1.0 - drift)
    c.cam.data.shift_x = start.shift_x * (1.0 - drift)
    c.cam.data.shift_y = start.shift_y * (1.0 - drift)
    c.cam.data.clip_start = 0.015
    c.cam.data.clip_end = 145
    # Blend CAM_S1's calibrated projection into rectilinear space over the first metre.
    if start.type == "PANO":
        cd = c.cam.data
        cd.type = "PANO"
        cd.panorama_type = start.panorama_type
        cd.fisheye_fov = start.fisheye_fov + (math.pi - start.fisheye_fov) * drift
        cd.sensor_fit = start.sensor_fit
        cd.sensor_height = start.sensor_height
        radius = np.linspace(0.01, 20.67, 161)
        coeff = np.linalg.lstsq(
            np.stack([radius**i for i in range(1, 5)], -1), -np.arctan(radius / cd.lens), rcond=None
        )[0]
        blend = ease(0.04, 0.39, p)
        for i, val in enumerate([0.0, *coeff]):
            name = "fisheye_polynomial_k" + str(i)
            setattr(cd, name, getattr(start, name) * (1.0 - blend) + blend * val)
    c.soft.data.energy = 7.5 * (1.0 - ease(0.12, 0.42, p))
