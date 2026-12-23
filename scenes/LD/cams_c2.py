"""D • c2. ENU tracking heads, filmed through fixed afocal optics.

Each head watches one axial station. The operator cues below are measured
on the gate from top left. The vehicle, the clouds and the field rotate
relative to the head only through true parallax and pan/tilt.
"""
import math
import bpy
from mathutils import Euler
import base as b

# Axial mark (m from centre exit), taking lens (mm), telescope power,
# f-stop, focus station (m). 1x is an unassisted perspective lens.
_HEADS = {
    'S1': (54., 135., 2.25, 4., 40.),
    'S2': (-144., 135., 1., 5.6, 42.),
    'S3': (68., 135., 19.20, 2.8, 67.),
    'S4': (0., 135., 16.80, 4., 18.),
    'S5': (0., 135., 5.50, 5.6, 12.),
}

# (local exposure, %W, %H). Extend the tracking passes across both cuts.
_CUES = {
    # The black blocks climb clear of the cloud scallop.
    'S1': [(-9,51.0,43.2),(1,51.6,41.0),(13,52.5,37.1),(24,52.1,39.8),
           (31,52.5,40.1),(47,54.2,36.4),(57,54.4,38.8),(64,54.1,39.1),
           (77,54.8,36.5)],
    # One uninterrupted stroke from the point to the first grey fold.
    'S2': [(-8,49.3,51.6),(1,49.9,49.4),(16,51.4,46.3),(29,51.1,48.8),
           (36,51.2,48.9),(44,51.6,48.5),(56,53.0,46.5),(69,52.5,48.6),
           (80,52.9,48.2)],
    # The air whitens over the taper, with a long run of checks below.
    'S3': [(-7,52.4,41.0),(1,53.2,39.2),(12,54.7,36.4),(24,54.3,38.7),
           (36,55.5,37.3),(42,55.6,37.1),(54,55.1,38.8),(64,56.3,36.8),
           (78,57.3,34.3)],
    # Read the new width directly against the silhouette of the fins.
    'S4': [(-7,55.1,40.6),(1,56.6,38.1),(17,59.6,34.6),(28,59.3,36.9),
           (36,60.8,35.9),(46,62.9,33.4),(58,62.4,35.3),(78,65.5,32.2)],
    # The aircraft briefly gives the moving point its head.
    'S5': [(-8,45.1,56.0),(1,48.4,52.1),(16,54.4,46.5),(23,56.1,45.7),
           (37,61.6,40.0),(50,66.6,35.9),(61,68.7,34.8),(77,70.2,33.1)],
}


def _aim(sid, f):
    """Cubic Hermite through successive pan corrections, in gate fractions."""
    points = _CUES[sid]
    for i in range(1, len(points)-1):
        p, a, c = points[i-1:i+2]
        n = points[min(i+2,len(points)-1)]
        if f <= c[0]:
            dt = c[0] - a[0]
            u = (f-a[0])/dt
            s = u*u*(3-2*u)
            return tuple(.01*(a[k]*(1-s) + c[k]*s + u*(1-u)*dt*(
                (1-u)*(c[k]-p[k])/(c[0]-p[0]) - u*(n[k]-a[k])/(n[0]-a[0])))
                for k in (1, 2))


def _optics(data, mm, power, stop):
    """Trace the 36 mm gate through the taking lens and tracking telescope.

    The afocal attachment multiplies the tangent of the field angle by M.
    For a recording radius r in mm, scene angle is atan(r / (M*f)).
    Cycles' native radial camera accepts that inverse map as a polynomial.
    At these narrow fields the cubic gives rectilinear imaging to <.02 px.
    """
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.sensor_height = 20.25
    data.lens = mm
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_fstop = stop
    data.dof.aperture_blades = 9
    data.shift_x = data.shift_y = 0.
    data['afocal_power'] = power
    if power == 1.:
        data.type = 'PERSP'
        return
    data.type = 'PANO'
    data.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'
    scale = 1./(mm * power)
    data.fisheye_polynomial_k0 = 0.
    data.fisheye_polynomial_k1 = -scale
    data.fisheye_polynomial_k2 = 0.
    data.fisheye_polynomial_k3 = scale**3 / 3.
    data.fisheye_polynomial_k4 = 0.
    data.fisheye_fov = 2*math.atan(25.*scale)


def _level(ray, x, y):
    """Point a two-axis head at ray, offset by (x,y) tangent units."""
    # Solve for elevation first, then correct the azimuth for the offset.
    v = ray.normalized()
    h = v.z * math.sqrt(1+x*x+y*y)
    tilt = math.asin(h / math.sqrt(1+y*y)) - math.atan(y)
    az = math.atan2(v.x, v.y) - math.atan2(x, math.sqrt(1+y*y-h*h))
    return Euler((math.pi/2 + tilt, 0., -az), 'XYZ').to_quaternion()


def apply(shots=None):
    """Key the requested existing CAM_Sn objects. Leave all others untouched."""
    if isinstance(shots, str):
        shots = (shots,)
    for sid in (_HEADS if shots is None else shots):
        if sid not in _HEADS:
            continue
        cam = bpy.data.objects.get('CAM_'+sid)
        if cam is None:
            continue
        data = cam.data
        cam.animation_data_clear()
        data.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'QUATERNION'
        mark, mm, power, stop, focus = _HEADS[sid]
        _optics(data, mm, power, stop)
        for f in range(0,b.N[sid]+2):
            eye = b.camera_at(sid, f)
            axis = b.axis(sid, f)
            u, v = _aim(sid, f)
            cam.location = eye
            cam.rotation_quaternion = _level(axis*mark - eye,
                (u-.5)*36./(mm*power), (.5-v)*20.25/(mm*power))
            data.dof.focus_distance = (axis*focus-eye).length
            cam.keyframe_insert(data_path='location', frame=f)
            cam.keyframe_insert(data_path='rotation_quaternion', frame=f)
            data.keyframe_insert(data_path='dof.focus_distance', frame=f)
