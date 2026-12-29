"""Camera animation for F shots S2 in local frames."""
import math
import bpy
from mathutils import Vector
import base

# Frame, optical centre in aircraft coordinates, screen mark (from left and top).
# Screen marks refer to the same fixed anchor throughout each shot.
# The last list gives focus targets independently of the pan and track.
_VIRTUAL = Vector(base.MIRROR) + (Vector(base.MIRROR)-Vector(base.REFLECT_EYE)).normalized()*.498
_D = base.DIGITS
_S = base.SCAN
_L = base.MIRROR
_H = base.GRIP
_B = (33.000,-.145,-.394)
_C = (38.015,-.016,.143)

_TAKES = {
    # The line of windows hands off to the warm numerals.
    'S1': (25, 5, _D, [
        (1,    (34.148,-.766,.523), (.831,.454)),
        (27,   (34.027,-.785,.525), (.819,.471)),
        (56,   (33.721,-.838,.522), (.797,.536)),
        (85,   (33.446,-.900,.475), (.728,.564)),
        (112,  (33.306,-.915,.455), (.687,.560)),
    ], [(1,(32.540,-1.260,.33)), (17,(32.540,-1.260,.33)),
        (49,_D), (63,_D), (82,_S), (87,_S), (103,_D), (112,_D)]),

    # The clean windows above are caught in the moving flat below.
    'S2': (35, 5.6, _L, [
        (1,    (34.496,.370,.558), (.621,.792)),
        (17,   (34.579,.479,.603), (.639,.636)),
        (34,   (34.714,.613,.678), (.663,.435)),
        (44,   (34.744,.639,.694), (.668,.408)),
        (56,   (34.772,.649,.706), (.674,.390)),
        (84,   (34.801,.665,.730), (.695,.283)),
    ], [(1,base.CLOVER), (10,base.CLOVER), (30,_VIRTUAL), (55,_VIRTUAL),
        (78,_L), (84,_L)]),

    # A thumb turns almost imperceptibly while the paper runs.
    'S3': (58, 9.5, _H, [
        (1,    (33.125,-.944,.115), (.778,.553)),
        (28,   (33.119,-.995,.093), (.690,.554)),
        (61,   (33.102,-1.109,.046), (.524,.568)),
        (77,   (33.096,-1.125,.033), (.481,.560)),
        (93,   (33.088,-1.131,.019), (.453,.539)),
        (124,  (33.069,-1.122,-.026), (.393,.246)),
        (147,  (33.064,-1.117,-.040), (.379,.102)),
    ], [(1,base.WRIST), (25,base.WRIST), (48,(32.938,-.495,-.135)),
        (76,(32.935,-.503,-.136)), (89,base.INK), (102,base.INK),
        (130,(32.851,-.160,-.394)), (147,(32.857,-.162,-.394))]),

    # Match the left glint across the missing minutes, then follow it aft.
    'S4': (45, 11, _B, [
        (1,    (32.748,-.803,-.180), (.527,.490)),
        (46,   (32.814,-.788,-.178), (.517,.467)),
        (80,   (32.906,-.777,-.178), (.500,.448)),
        (122,  (33.006,-.742,-.187), (.470,.439)),
        (160,  (33.061,-.725,-.195), (.454,.438)),
    ], [(1,(32.831,-.160,-.394)), (66,(32.931,-.171,-.394)),
        (115,(33.022,-.180,-.394)), (151,(33.090,-.307,-.390)),
        (160,(33.090,-.307,-.390))]),

    # The black stem leads to the mechanism choosing the square back.
    'S5': (35, 5, _C, [
        (1,    (36.141,-.978,.461), (.372,.902)),
        (26,   (36.442,-.833,.408), (.368,.792)),
        (56,   (37.100,-.634,.282), (.358,.568)),
        (87,   (37.491,-.591,.219), (.373,.487)),
        (112,  (37.558,-.587,.208), (.384,.480)),
    ], [(1,(38,.023,.793)), (14,(38,.023,.793)), (47,_C),
        (80,_C), (101,(38.147,-.077,.130)), (112,(38.147,-.077,.130))]),

    # The carriage slows enough to count off a second by the clock.
    'S6': (78, 9, _D, [
        (1,    (33.000,-1.131,.509), (.774,.481)),
        (36,   (33.009,-1.119,.501), (.768,.475)),
        (56,   (33.037,-1.095,.485), (.754,.471)),
        (74,   (33.177,-.942,.437), (.626,.468)),
        (92,   (33.259,-.860,.420), (.547,.470)),
        (112,  (33.266,-.855,.418), (.542,.470)),
    ], [(1,_S), (46,_S), (72,_D), (112,_D)]),
}


def _angles(eye, target, uv, lens):
    """Level gate. Solve pitch and pan for an off-axis point at uv."""
    ray = (Vector(target) - Vector(eye)).normalized()
    x = (uv[0] - .5) * 36 / lens
    y = (.5 - uv[1]) * 20.25 / lens
    pitch = math.asin(ray.z * math.sqrt((1 + x*x + y*y)/(1 + y*y))) - math.atan(y)
    pan = math.atan2(ray.y, ray.x) + math.atan2(x, math.cos(pitch) - y*math.sin(pitch))
    return (math.pi/2 + pitch, 0., pan - math.pi/2)


def apply(shots=None):
    """Install selected F camera takes, or all six. H remains independent."""
    if shots is None:
        shots = _TAKES
    if isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in _TAKES:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None:
            continue
        lens, stop, mark, poses, focus = _TAKES[sid]
        cam.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'XYZ'
        data = cam.data
        data.animation_data_clear()
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36
        data.lens = lens
        data.dof.use_dof = True
        data.dof.aperture_fstop = stop
        data.dof.focus_object = None
        previous = None
        for frame, eye, uv in poses:
            angles = list(_angles(eye, mark, uv, lens))
            if previous is not None:
                angles[2] += math.tau * round((previous - angles[2]) / math.tau)
            previous = angles[2]
            cam.location = eye
            cam.rotation_euler = angles
            cam.keyframe_insert(data_path='location', frame=frame)
            cam.keyframe_insert(data_path='rotation_euler', frame=frame)
        # Sample the native Bezier camera path directly, without touching scene
        # time. The optical distance is the axial depth of the selected detail.
        curves = {(fc.data_path, fc.array_index):fc for fc in
                  base.action_curves(cam.animation_data.action)}
        # Keep a chosen point sharp while tracking. Pull smoothly in optical
        # power, with flat tangents on the settled marks.
        frames = set(range(1, poses[-1][0], 4))
        frames.update(frame for frame, _ in focus)
        for frame in sorted(frames):
            centre = Vector(curves['location', i].evaluate(frame) for i in range(3))
            pitch = curves['rotation_euler', 0].evaluate(frame) - math.pi/2
            pan = curves['rotation_euler', 2].evaluate(frame) + math.pi/2
            axis = Vector((math.cos(pan)*math.cos(pitch),
                           math.sin(pan)*math.cos(pitch), math.sin(pitch)))
            for (f0, a), (f1, b) in zip(focus, focus[1:]):
                if f0 <= frame <= f1:
                    t = (frame - f0)/(f1 - f0)
                    weight = t*t*(3 - 2*t)
                    z0 = (Vector(a)-centre).dot(axis)
                    z1 = (Vector(b)-centre).dot(axis)
                    data.dof.focus_distance = 1 / ((1-weight)/z0 + weight/z1)
                    break
            data.keyframe_insert(data_path='dof.focus_distance', frame=frame)
