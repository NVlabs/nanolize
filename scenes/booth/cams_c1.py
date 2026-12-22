"""Classical coverage of the projection booth. Values in metres, angles in radians."""
import math
import bpy
from mathutils import Vector
import base as b


def _m(x, y, z):
    return b.M(0, x, y, z)


def _plans():
    # Lens, f-number, subject for framing, plane of focus, two camera stations.
    # A station gives the nodal point and the subject's fractions from left & top.
    return {
        'S1': (23.5, 4, _m(0, -.35, .06), _m(.10, -.31, .045),
               ((2.506, -3.55, 1.532), .543, .446),
               ((1.974, -3.225, 1.609), .429, .457)),
        'S2': (15.25, 3.5, _m(0, .014, .025), _m(.024, .014, 0),
               ((.421, -1.308, 1.134), .647, .416),
               ((.459, -1.114, 1.089), .629, .410)),
        'S3': (89, 18, _m(*b.LOOP), _m(.0139, 0., .098),
               (_m(.139, -.198, .241), .379, .609),
               (_m(.124, -.189, .233), .372, .614)),
        'S4': (34, 11, b.SCREEN, 16.,
               ((.035, -.502, 1.498), .618, .434),
               ((.062, -.368, 1.474), .657, .384)),
        'S5': (37.5, 10, _m(.022, .085, -.572), _m(.017, .032, -.615),
               (_m(.829, -.321, -.899), .658, .267),
               (_m(.829, -.321, -.899), .658, .267)),
        'S6': (48, 6.3, b.ray(0, .19), b.ray(0, .93),
               ((1.365, 3.82, -.505), .340, .662),
               ((1.365, 3.82, -.505), .340, .662)),
    }


def _place(camera, lens, subject, focus, station, frame):
    """Solve for a specific ray with a level horizon and no lens shift."""
    origin, u, v = station
    direction = (Vector(subject) - Vector(origin)).normalized()
    x, y = (u - .5)*36/lens, (.5 - v)*20.25/lens
    pitch = math.asin(direction.z * math.sqrt(1 + x*x/(1 + y*y))) - math.atan(y)
    pan = math.atan2(-direction.x, direction.y) + math.atan2(x, math.cos(pitch) - y*math.sin(pitch))
    camera.location = origin
    camera.rotation_euler = (math.pi/2 + pitch, 0, pan)
    forward = camera.rotation_euler.to_matrix() @ Vector((0, 0, -1))
    distance = focus if isinstance(focus, (int,float)) else (Vector(focus) - Vector(origin)).dot(forward)
    camera.data.dof.focus_distance = distance
    camera.keyframe_insert('location', frame=frame)
    camera.keyframe_insert('rotation_euler', frame=frame)
    camera.data.dof.keyframe_insert('focus_distance', frame=frame)


def apply(shots=None):
    """Set up only the specified cameras, or all six by default."""
    plans = _plans()
    if isinstance(shots, str):
        shots = [shots]
    for sid in (plans if shots is None else shots):
        if sid not in plans:
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is None:
            continue
        lens, stop, subject, focus, first, last = plans[sid]
        data = camera.data
        camera.animation_data_clear()
        data.animation_data_clear()
        camera.constraints.clear()
        camera.rotation_mode = 'XYZ'
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36.
        data.shift_x = data.shift_y = 0.
        data.lens = lens
        data.dof.focus_object = None
        data.dof.use_dof = True
        data.dof.aperture_fstop = stop
        data.dof.aperture_blades = 8
        _place(camera, lens, subject, focus, first, 1)
        # Let the operator's view settle by the second cue. The image then changes on its own.
        if sid == 'S4':
            _place(camera, lens, subject, focus, last, 85)
        _place(camera, lens, subject, focus, last, b.FRAMES[sid])
        for owner in (camera, data):
            # Camera and data can occupy distinct action slots in the same Action.
            ad = owner.animation_data
            for layer in ad.action.layers:
                for strip in layer.strips:
                    bag = strip.channelbag(ad.action_slot)
                    if bag is None:
                        continue
                    for fc in bag.fcurves:
                        for key in fc.keyframe_points:
                            key.interpolation = 'BEZIER'
                            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
                        if sid == 'S1':
                            # Stay with the supper for the first beat of the move.
                            a, z = fc.keyframe_points
                            span = z.co.x - a.co.x
                            a.handle_right_type = z.handle_left_type = 'FREE'
                            a.handle_right = (a.co.x + span * .476, a.co.y)
                            z.handle_left = (z.co.x - span * .202, z.co.y)
                        fc.update()
