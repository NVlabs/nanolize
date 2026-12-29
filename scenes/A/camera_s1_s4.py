"""Camera animation for A shots S1 and S4 in local frames."""
import bpy
import base

_PLANS = {
    # Pan along the line of streamers, keeping the tip clear of the edge.
    'S1': (39., 3.2, (
        (  1, ( 9.430, -10.050,  1.240),  ( 1.221,  0.211,  5.110),  (-0.750, -0.140,  3.630)),
        ( 29, (11.130, -10.980,  1.590),  ( 4.068, -0.137,  5.302),  ( 2.890, -0.340,  4.130)),
        ( 49, (12.320, -11.260,  1.860),  ( 5.940, -0.280,  5.406),  ( 7.910, -1.040,  5.650)),
        ( 73, (13.040, -11.040,  1.950),  ( 6.550, -0.320,  5.452),  base.NAME),
        ( 98, (13.300, -10.910,  1.960),  ( 6.790, -0.290,  5.440),  base.NAME),
    )),
    # Keep the nearer cleaner on the right third as the service light passes.
    'S2': (32., 4.5, (
        (  1, (-5.720, -44.420,  1.530),  (21.850,  0.000,  8.410),  (29.000, -0.280,  6.480)),
        (126, (-4.870, -43.880,  1.830),  (22.200,  0.000,  8.470),  (33.000, -0.230,  6.610)),
    )),
    # One set of hands breaks the rhythm of the four stations.
    'S3': (36., 4., (
        (  1, (31.000, -6.910, 13.040),  (37.390,  0.390,  6.830),  (35.670,  0.030,  6.750)),
        ( 84, (31.170, -6.670, 12.820),  (36.870,  0.260,  6.770),  (35.500,  0.000,  6.600)),
    )),
    # The screw catches the lamp at the return of the cloth around frame 57.
    # Hold the reflection on the aft bevel for the cut to the engine.
    'S4': (85., 11., (
        (  1, (35.006, -0.554,  7.327),  (35.454, -0.008,  6.610),  (35.416, -0.051,  6.620)),
        ( 16, (35.010, -0.538,  7.346),  (35.471, -0.014,  6.611),  (35.478, -0.099,  6.610)),
        ( 29, (35.014, -0.528,  7.363),  (35.487, -0.010,  6.612),  (35.534, -0.071,  6.613)),
        ( 43, (35.029, -0.520,  7.391),  (35.488,  0.001,  6.609),  (35.503,  0.026,  6.614)),
        ( 57, (35.059, -0.520,  7.426),  (35.482,  0.002,  6.606),  (35.480,  0.025,  6.613)),
        ( 70, (35.091, -0.538,  7.448),  (35.475, -0.006,  6.604),  (35.402,  0.011,  6.618)),
        ( 84, (35.112, -0.552,  7.451),  (35.485, -0.014,  6.601),  (35.416, -0.030,  6.617)),
        ( 98, (35.124, -0.559,  7.439),  (35.509, -0.029,  6.599),  (35.527, -0.048,  6.612)),
        (126, (35.131, -0.563,  7.425),  (35.532, -0.040,  6.596),  base.CATCH),
        (139, (35.131, -0.563,  7.425),  (35.532, -0.040,  6.596),  base.CATCH),
    )),
}


def _set_camera(cam, lens, aperture, keys):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = lens
    data.shift_x = data.shift_y = 0.
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    data.dof.aperture_fstop = aperture

    previous = None
    for frame, xyz, target, focus in keys:
        pos = base.W(xyz)
        view = (base.W(target) - pos).normalized()
        quat = view.to_track_quat('-Z', 'Y')
        rot = quat.to_euler('XYZ', previous) if previous is not None else quat.to_euler('XYZ')
        previous = rot
        cam.location = pos
        cam.rotation_euler = rot
        # Focus distance is measured along the optical axis.
        data.dof.focus_distance = (base.W(focus) - pos).dot(view)
        cam.keyframe_insert(data_path='location', frame=frame)
        cam.keyframe_insert(data_path='rotation_euler', frame=frame)
        data.keyframe_insert(data_path='dof.focus_distance', frame=frame)

    # Leave some velocity over the first cut, then ease the head to rest.
    for ob in (cam, data):
        # In 4.5 the camera object and its datablock can share an action.
        anim = ob.animation_data
        strip = anim.action.layers[0].strips[0]
        for fc in strip.channelbag(anim.action_slot).fcurves:
            points = fc.keyframe_points
            for key in points:
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
            p = points[0]
            p.handle_right_type = 'FREE'
            delta = (points[1].co - p.co) / 3
            p.handle_right = p.co + delta
            fc.update()


def apply(shots=None):
    """Apply the camera settings to the indicated shots."""
    if isinstance(shots, str):
        shots = (shots,)
    for sid in (_PLANS if shots is None else shots):
        if not isinstance(sid, str) or sid not in _PLANS:
            continue
        camera = bpy.data.objects.get('CAM_' + sid)
        if camera is not None:
            _set_camera(camera, *_PLANS[sid])
