"""Animate the cabin operator, including the reach, grip and return."""
from math import sin, cos, pi, tau, radians, degrees, atan2, asin, acos, exp, sqrt
import numpy as np
import bpy
from mathutils import Vector, Matrix
import base
import region_hand as rh


# ---------------------------------------------------------------------------
# Smooth curve utilities
# ---------------------------------------------------------------------------
def _ss(x):
    t = max(0.0, min(1.0, float(x)))
    return t * t * (3.0 - 2.0 * t)


def _smoother(x):
    t = max(0.0, min(1.0, float(x)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _bell(x):
    return exp(-(float(x) ** 2))


def _norm(v):
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v * 0.0


def _interp_keys(f, keys):
    if f <= keys[0][0]:
        return float(keys[0][1])
    if f >= keys[-1][0]:
        return float(keys[-1][1])
    for i in range(len(keys) - 1):
        f0, v0 = keys[i]
        f1, v1 = keys[i + 1]
        if f0 <= f <= f1:
            t = (f - f0) / max(f1 - f0, 1e-9)
            return float(v0 + (v1 - v0) * _ss(t))
    return float(keys[-1][1])


def _euler_xyz_mat(rx, ry, rz):
    cx, sx = cos(rx), sin(rx)
    cy, sy = cos(ry), sin(ry)
    cz, sz = cos(rz), sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _solve_2bone_ik(root, target, L1, L2, pole_hint):
    d = target - root
    dist = np.linalg.norm(d)
    min_d = abs(L1 - L2) + 2.0
    max_d = (L1 + L2) - 1.5
    clamped = max(min_d, min(max_d, dist))
    u = d / max(dist, 1e-8)
    cos_a = max(-1.0, min(1.0, (L1 * L1 + clamped * clamped - L2 * L2) / (2.0 * L1 * clamped)))
    sin_a = sqrt(max(0.0, 1.0 - cos_a * cos_a))
    p = pole_hint - root
    p_orth = p - u * np.dot(p, u)
    if np.linalg.norm(p_orth) < 1e-6:
        p_orth = np.cross(u, np.array([0.0, 0.0, 1.0]))
    p_orth = _norm(p_orth)
    return root + L1 * (cos_a * u + sin_a * p_orth)


def _clear_action(idb):
    if idb and idb.animation_data:
        idb.animation_data_clear()


# ---------------------------------------------------------------------------
# Performance choreography curves (frames -4 .. 115)
# ---------------------------------------------------------------------------
def dial_angle_deg(f):
    """Unmistakable 30.0 deg CCW dial turn over f002..f009 (+15.5 -> -14.5 deg),
    strictly inside shot_s3_hand's +/-17.4 deg analytical pad-lock envelope,
    followed by hold during clock check (f010..f020) and crisp +8.0 deg CW
    precision trim (f021..f030: -14.5 -> -6.5 deg) + subtle detent settle!
    """
    t_main = _smoother((f - 1.2) / 8.3)     # f=1.2 -> 0, f=9.5 -> 1 (full 30 deg CCW)
    t_trim = _smoother((f - 20.5) / 9.5)    # f=20.5 -> 0, f=30 -> 1 (+8.0 deg CW trim)
    t_settle = _ss((f - 30.0) / 5.0)
    ang = 15.5 - 30.0 * t_main + 8.0 * t_trim - 0.3 * t_settle
    return float(max(-14.6, min(15.6, ang)))


def dial_torque_load(f):
    """Grip load / wrist brace intensity synced to dial turning phases."""
    turn1 = _bell((f - 5.2) / 4.2) * 0.92
    turn2 = _bell((f - 25.0) / 4.5) * 0.62
    rest = 0.14
    return float(max(rest, min(1.0, rest + turn1 * 0.80 + turn2 * 0.65)))


def wrist_brace_val(f):
    """Coupled forearm/wrist/watch/cuff pronation-supination roll strictly inside
    HAND_Operator's Brace slider limits [-1.0, +1.2]:
      f001: +1.15 -> f010: -0.92 (visibly rolls watch, cuff & wrist with 30 deg CCW turn!)
      f021..f030: rolls gently back to -0.15 during +8 deg CW fine trim!
    """
    t_main = _smoother((f - 1.0) / 8.8)
    t_trim = _smoother((f - 20.5) / 9.5)
    val = 1.15 - 2.07 * t_main + 0.78 * t_trim
    return float(max(-0.98, min(1.18, val)))


def breath_curve(f):
    """ONE slow resting breath over f01..f80 (zero panting loop):
    f01..f10: quiet pre-inhale floor (0.18 -> 0.10)
    f10..f45: smooth slow inhale peaking during instrument check (0.10 -> 1.00)
    f45..f80: controlled slow exhale as he returns to dial (1.00 -> 0.14)
    """
    if f <= 10.0:
        return 0.18 - 0.08 * _ss((f - 1.0) / 9.0)
    elif f <= 45.0:
        return 0.10 + 0.90 * _smoother((f - 10.0) / 35.0)
    elif f <= 80.0:
        return 1.00 - 0.86 * _smoother((f - 45.0) / 35.0)
    return 0.14 + 0.04 * _ss((f - 80.0) / 30.0)


def blink_curve(f):
    """Single motivated, asymmetric gaze-shift blink (NO redundant second blink at f40 ->
    keeps f040..f044 100% awake and crisp!):
      starts f10, fully shut by f12 (gaze jumps while shut!), half-open f15, fully open f18.
    """
    return float(_interp_keys(f, [
        (9.5, 0.0), (10.2, 0.08), (11.1, 0.58), (12.0, 1.00),
        (12.7, 1.00), (13.6, 0.80), (15.0, 0.44), (16.5, 0.16),
        (18.0, 0.0),
    ]))


def gaze_target_station_mm(f, targets_mm):
    """Exact 3D fixation targets with binocular convergence (~4-5 deg):
      f001..f011.2: locked on dial knob (HAND_Correction)
      f011.2..f012.4: saccade UP-AND-RIGHT into rack bay WHILE BLINK IS SHUT (f12)!
      f012.4..f028.0: locked on interferometer bay/cryostat window ([185, 190, 488],
                      yaw=+20.5 deg, pitch=+6.8 deg -> local eye pitch +12 deg so FULL DARK
                      ESPRESSO IRIS + WARM CATCHLIGHT stay cleanly visible & never roll under lid!)
      f028.0..f029.2: crisp saccade across to UT clock readout ([330, 62, 545], yaw=+8.9, pitch=+9.7)
      f029.2..f035.5: holds on UT clock readout while finishing CW fine trim
      f035.5..f036.8: crisp return saccade down to dial knob (arrives by f036.8!)
      f036.8..f115: focused on dial knob with subtle 0.8 mm optical micro-drift
    """
    p_knob = targets_mm['knob']
    p_bay = np.array([185.0, 190.0, 488.0])
    p_panel = np.array([330.0, 62.0, 496.0])
    if f <= 11.2:
        tgt = p_knob
    elif f < 12.4:
        u = (f - 11.2) / 1.2
        tgt = p_knob + (p_bay - p_knob) * u
    elif f <= 28.0:
        tgt = p_bay
    elif f < 29.2:
        u = (f - 28.0) / 1.2
        tgt = p_bay + (p_panel - p_bay) * u
    elif f <= 35.5:
        tgt = p_panel
    elif f < 36.8:
        u = (f - 35.5) / 1.3
        tgt = p_panel + (p_knob - p_panel) * u
    else:
        tgt = p_knob
    drift = np.array([0.0, 0.8 * sin(0.19 * f), 0.7 * cos(0.14 * f)])
    return tgt + drift


def head_pose_deg(f):
    """Total target head orientation (pitch, yaw, roll) in degrees:
      f001..f012.5: committed down on dial (-18.5, +14.5, -1.2)
      f012.8..f024.5: rises +12.2 deg & turns +4.2 deg TOWARD rack (-6.3, +18.7, +1.6)
                      -> keeps local eye elevation a natural +12 deg (full dark iris clearly visible!)
      f024.5..f036.0: steady on rack bay -> UT clock (subtle yaw/pitch follow on f29 saccade)
      f036.0..f045.5: lowers promptly right behind f35.5 downward saccade -> awake & down by f42!
    """
    p0, y0, r0 = -18.5, 14.5, -1.2
    turn_nod = -0.55 * _bell((f - 5.5) / 3.8)
    u_up = _smoother((f - 12.8) / 11.7)
    ov_up = 0.40 * _bell((f - 23.2) / 2.6)
    u_mic = _smoother((f - 29.0) / 4.0)
    u_dn = _smoother((f - 36.0) / 9.5)
    ov_dn = -0.45 * _bell((f - 44.8) / 2.4)
    drift_p = 0.35 * sin(2 * pi * f / 68.0 + 0.4)
    drift_y = 0.30 * cos(2 * pi * f / 79.0 + 1.1)
    drift_r = 0.22 * sin(2 * pi * f / 61.0 + 2.0)

    pitch = p0 + turn_nod + 12.2 * u_up + ov_up + 1.1 * u_mic - 13.1 * u_dn + ov_dn + drift_p
    yaw = y0 + 4.2 * u_up - 4.5 * u_mic + 0.2 * u_dn + drift_y
    roll = r0 + 2.8 * u_up - 0.5 * u_mic - 2.2 * u_dn + drift_r
    return float(pitch), float(yaw), float(roll)


def torso_pose(f):
    """Coupled Pelvis/Lumbar/Thorax response with committed working forward lean!
    Maintains a subtle -3.8 deg forward working commitment toward the rack/dial at rest
    (easing to -1.5 deg during the f024 rack check), settling promptly at f37..f48.
    """
    br = breath_curve(f)
    brace_w = _smoother((f - 10.5) / 4.5) * (1.0 - _smoother((f - 37.5) / 10.0))
    chest_up = _smoother((f - 15.0) / 11.5) - _smoother((f - 37.5) / 10.0)
    turn_act = _bell((f - 5.5) / 4.0)
    sway = 0.22 * sin(2 * pi * f / 74.0)

    pelvis_shift = np.array([
        4.5 + 2.2 * brace_w + 0.8 * chest_up + 0.6 * br,
        2.5 + 1.8 * brace_w + 0.8 * chest_up,
        -2.5 + 0.7 * chest_up + 0.8 * br - 0.5 * turn_act,
    ])
    lumbar_deg = (
        -1.35 + 0.75 * chest_up + 0.35 * br - 0.35 * turn_act + sway,
        0.55 + 0.65 * chest_up + 0.25 * brace_w,
        0.30 * chest_up,
    )
    thorax_deg = (
        -2.45 + 1.95 * chest_up + 0.85 * br - 0.45 * turn_act,
        1.10 + 2.20 * chest_up - 0.55 * turn_act,
        0.75 * chest_up - 0.30 * turn_act,
    )
    return {
        'pelvis_shift': pelvis_shift,
        'lumbar_deg': lumbar_deg,
        'thorax_deg': thorax_deg,
        'breath': br,
        'chest_up': float(chest_up),
    }


def facial_cues(f, eye_pitch_local_deg):
    """Per-frame facial expression & anatomical neck-relief cues (alert focused scientist)."""
    br = breath_curve(f)
    bl = blink_curve(f)
    load = dial_torque_load(f)
    clock_look = _smoother((f - 14.0) / 5.5) * (1.0 - _smoother((f - 35.0) / 4.0))
    focus = (
        0.30 * _bell((f - 5.5) / 4.5)
        + 0.36 * clock_look
        + 0.20 * _bell((f - 25.5) / 5.0)
        + 0.16 * _ss((f - 44.0) / 8.0)
    )
    lip_press = max(0.0, min(0.75, (load - 0.14) / 0.85))
    exhale_jaw = _bell((f - 62.0) / 12.0) * 0.55
    scm_right = 0.28 + 0.72 * clock_look
    lid_low = _ss((-4.0 - eye_pitch_local_deg) / 24.0)
    lid_up = _ss((eye_pitch_local_deg - 1.0) / 14.0)
    return {
        'blink': bl,
        'lid_low': float(lid_low),
        'lid_up': float(lid_up),
        'brow_lift': 0.0,
        'brow_focus': float(min(0.48, focus)),
        'lip_press': float(lip_press),
        'exhale_jaw': float(exhale_jaw),
        'scm_right': float(scm_right),
        'breath': float(br),
        'eye_pitch_deg': float(eye_pitch_local_deg),
    }


# ---------------------------------------------------------------------------
# Dial, Fixed-Length Cable Solver (HAND_Bow/Swage), Watch & Cuff Sync
# ---------------------------------------------------------------------------
def _rebuild_fixed_length_cable(bow, sw0, sw1, wheel_angles_by_f):
    """Directly re-solve HAND_Bow (stock = 128.05 mm) & HAND_Swage/001 using the
    exact mathematical solver from region_hand.py:skin_cord across our 30 deg dial
    turn (+15.5 -> -14.5 deg), guaranteeing <0.01 mm attachment error on every frame!
    """
    stock = 128.05
    n_cord = rh.N_CORD  # 113
    n_ring = 16
    span = np.linspace(0.0, stock, n_cord)
    t = span[:, None] / stock
    wave = np.sin(t * pi)
    for idx_e in (0, 1):
        sl = slice(0, 20) if idx_e == 0 else slice(-20, None)
        wave[sl] = np.linspace(wave[sl][0, 0], wave[sl][-1, 0], 20)[:, None]

    def memory(u):
        d = np.hypot(t - u, 0.039)
        return d - d[0] * (1.0 - t) - d[-1] * t

    kinks = 5.12 * memory(0.341) - 4.76 * memory(0.637)
    eye = Vector((36.0, 43.0, 6.0))
    top = np.array(rh.PIN - 11.0 * rh.Y, dtype=float)

    ang_ring = np.arange(n_ring)[None, :] * tau / n_ring
    twist = 0.021 * span[:, None] + 0.017 * np.sin(t * 14.61)
    radius = 2.365 + 0.055 * np.cos(5 * ang_ring - span[:, None] * 1.86) + 0.041 * np.sin(2 * ang_ring + twist)
    A = (radius * np.cos(ang_ring + twist))[:, :, None]
    B = (radius * np.sin(ang_ring + twist))[:, :, None]

    def solve_pts(turn_rad, f):
        foot = np.array(Matrix.Rotation(turn_rad, 3, 'Y') @ eye, dtype=float)
        v = top - foot
        rest = foot + v * t
        sec = tau * (f - 5.0) / 25.67
        sway = (0.015 + 0.042 * _bell((f - 6.0) / 10.0)) * (sin(sec) + 0.317 * sin(1.58 * sec + 0.63))
        axis = np.array((20.0, -11.85, -5.0))
        axis = axis + np.cross(v, axis) * (sway / max(np.linalg.norm(v), 1e-6))
        bow_v = wave * axis
        side = np.array((0.78, 0.46, -0.32))
        bow_v = bow_v + side * (kinks * 0.743 + np.sin(t * tau) * 0.523)
        start = rest + side * kinks * 0.233
        low, high = 0.0, 2.20
        for _ in range(24):
            q = 0.5 * (low + high)
            pts = start + bow_v * q
            run = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
            if run[-1] < stock:
                low = q
            else:
                high = q
        return np.stack([np.interp(span, run, row) for row in pts.T], axis=1)

    def ring_verts(pts):
        def unit_rows(a):
            return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-8)
        v = unit_rows(np.gradient(pts, axis=0))
        y = unit_rows(np.cross(v, (1.0, 0.0, 0.0)))
        x = np.cross(y, v)
        return (pts[:, None, :] + x[:, None, :] * A + y[:, None, :] * B).reshape(-1, 3)

    # Clear old HAND_Bow shape keys & rebuild cleanly for S1 frames (-4..116, dense over f-2..38)
    bow.shape_key_clear()
    _clear_action(sw0)
    _clear_action(sw1)
    sw0.rotation_mode = 'QUATERNION'
    sw1.rotation_mode = 'QUATERNION'

    # Dense keys during motion (every frame -4..40, every 4 frames 44..116)
    key_frames = list(range(-4, 41)) + list(range(44, 117, 4))
    if 116 not in key_frames:
        key_frames.append(116)

    for idx_k, f in enumerate(key_frames):
        pts = solve_pts(wheel_angles_by_f[f], f)
        co = ring_verts(pts) * 0.001
        if idx_k == 0:
            bow.data.vertices.foreach_set('co', np.ascontiguousarray(co, dtype=np.float32).ravel())
            bow.data.update()
        k = bow.shape_key_add(name='Rest' if idx_k == 0 else f'S1_F{f}', from_mix=False)
        keys = bow.data.shape_keys
        keys.use_relative = False
        k.interpolation = 'KEY_LINEAR'
        k.data.foreach_set('co', np.ascontiguousarray(co, dtype=np.float32).ravel())
        keys.eval_time = k.frame
        keys.keyframe_insert('eval_time', frame=f)

        for j, pivot in enumerate((sw0, sw1)):
            end = pts[::-1] if j else pts
            pivot.location = rh.mm(end[0])
            d_end = Vector((end[18] - end[0]).tolist()).normalized()
            pivot.rotation_quaternion = rh.Z.rotation_difference(d_end)
            pivot.keyframe_insert('location', frame=f)
            pivot.keyframe_insert('rotation_quaternion', frame=f)

    for owner in (bow.data.shape_keys, sw0, sw1):
        if owner.animation_data and owner.animation_data.action:
            for fc in base.action_curves(owner.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
                fc.update()


def sync_dial_cable_and_hand(sc, size):
    """Animate HAND_Correction with full 30 deg visible precision turn, directly re-solve
    fixed-length HAND_Bow/Swage, and sync HAND_Operator / Watch / S1_CuffPivot.
    Must be called BEFORE shot_s3_hand.pose_grip(sc, preload=False, size=size)!
    """
    obs = bpy.data.objects
    wheel = obs['HAND_Correction']
    bow = obs['HAND_Bow']
    sw0 = obs['HAND_Swage']
    sw1 = obs['HAND_Swage.001']
    watch = obs['HAND_Timepiece']

    frames = list(range(-4, 117))
    w_rad_by_f = {f: radians(dial_angle_deg(f)) for f in frames}

    # 1) Rewrite HAND_Correction rotation_euler (Y axis only)
    for fc in base.action_curves(wheel.animation_data.action):
        if fc.data_path == 'rotation_euler':
            while len(fc.keyframe_points) > 0:
                fc.keyframe_points.remove(fc.keyframe_points[-1], fast=True)
            for f in frames:
                val = w_rad_by_f[f] if fc.array_index == 1 else 0.0
                kp = fc.keyframe_points.insert(float(f), float(val), options={'FAST'})
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()

    # 2) Re-solve fixed-length HAND_Bow & swages across the full 30 deg turn
    _rebuild_fixed_length_cable(bow, sw0, sw1, w_rad_by_f)

    # 3) Sync HAND_Operator, HAND_Forearm down, nails, cuticles shape-key curves
    turn_deg = degrees(rh.TURN)  # +14.8 deg in S1
    roll_s = [(f, dial_angle_deg(f) / turn_deg) for f in frames]
    brace_s = [(f, wrist_brace_val(f)) for f in frames]
    load_s = [(f, dial_torque_load(f)) for f in frames]
    gather_s = [(f, 0.14 + 0.58 * dial_torque_load(f)) for f in frames]
    lean_s = [(f, -0.30 + 0.35 * _smoother((f - 15.5) / 14.0)) for f in frames]

    table_map = {
        'key_blocks["Roll"].value': roll_s,
        'key_blocks["Brace"].value': brace_s,
        'key_blocks["Press"].value': load_s,
        'key_blocks["Yield"].value': load_s,
        'key_blocks["Gather"].value': gather_s,
        'key_blocks["Lean"].value': lean_s,
    }
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or not ob.data.shape_keys:
            continue
        sk = ob.data.shape_keys
        if not sk.animation_data or not sk.animation_data.action:
            continue
        if not ob.name.startswith('HAND_') or 'Roll' not in sk.key_blocks:
            continue
        for fc in base.action_curves(sk.animation_data.action):
            if fc.data_path in table_map:
                while len(fc.keyframe_points) > 0:
                    fc.keyframe_points.remove(fc.keyframe_points[-1], fast=True)
                for f, v in table_map[fc.data_path]:
                    kp = fc.keyframe_points.insert(float(f), float(v), options={'FAST'})
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
                fc.update()

    # 4) Sync HAND_Timepiece (watch) to exact same Brace(f) curve
    orig_mat = rh.axes(rh.U, rh.B, rh.N) @ Matrix.Rotation(0.064, 3, 'Z')
    roll_rad = radians(-1.88)

    def _watch_rot(bv):
        return (Matrix.Rotation(roll_rad * bv, 3, rh.U) @ orig_mat).to_quaternion()

    _clear_action(watch)
    watch.rotation_mode = 'XYZ'
    for f, bv in brace_s:
        loc_mm = rh.mix(rh.WATCH, rh.W + rh.ROLL @ (rh.WATCH - rh.W) + rh.SHIFT, bv)
        watch.location = rh.mm(loc_mm)
        watch.rotation_euler = _watch_rot(bv).to_euler()
        watch.keyframe_insert('location', frame=f)
        watch.keyframe_insert('rotation_euler', frame=f)
    for fc in base.action_curves(watch.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()

    reach = obs['S1_Reach']
    cuff_piv = bpy.data.objects.new('S1_CuffPivot', None)
    obs['HAND_Station'].users_collection[0].objects.link(cuff_piv)
    cuff_piv.parent = reach
    cuff_piv.rotation_mode = 'XYZ'

    elbow_orig = obs['HAND_Elbow']
    sc.frame_set(1)
    cuff_tokens = ('cuff', 'button', 'stitch', 'placket', 'slit', 'slot', 'edge')
    cuff_children = [o for o in elbow_orig.children if any(t in o.name.lower() for t in cuff_tokens)]
    saved_mw = {o: o.matrix_world.copy() for o in cuff_children}
    cuff_piv.location = (0.0, 0.0, 0.0)
    cuff_piv.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    inv_piv = cuff_piv.matrix_world.inverted()
    for o in cuff_children:
        o.parent = cuff_piv
        o.matrix_basis = inv_piv @ saved_mw[o]

    bv0 = brace_s[5][1]  # f=1 (index 5 from -4)
    loc0 = rh.mix(rh.WATCH, rh.W + rh.ROLL @ (rh.WATCH - rh.W) + rh.SHIFT, bv0)
    rot0 = _watch_rot(bv0)
    rot0_inv = rot0.inverted()
    for f, bv in brace_s:
        loc_f = rh.mix(rh.WATCH, rh.W + rh.ROLL @ (rh.WATCH - rh.W) + rh.SHIFT, bv)
        rot_f = _watch_rot(bv)
        drot = rot_f @ rot0_inv
        c_watch = Vector(rh.mm(loc0))
        dloc = Vector(rh.mm(loc_f - loc0))
        piv_shift = c_watch + dloc - (drot.to_matrix() @ c_watch)
        cuff_piv.location = piv_shift
        cuff_piv.rotation_euler = drot.to_euler()
        cuff_piv.keyframe_insert('location', frame=f)
        cuff_piv.keyframe_insert('rotation_euler', frame=f)
    for fc in base.action_curves(cuff_piv.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()

    sc.frame_set(1)
    return cuff_piv


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# At a 274 mm collar height the visible neck measures 52 mm.
# The 18 degree elbow swing exposes 8 cm of forearm at LONDON_Pull.
REST_JOINTS = {
    'Pelvis':     (np.array([-582.0, -162.0, -248.0]), np.array([-574.0, -154.0, -104.0])),
    'Lumbar':     (np.array([-574.0, -154.0, -104.0]), np.array([-560.0, -134.0,   74.0])),
    'Thorax':     (np.array([-560.0, -134.0,   74.0]), np.array([-536.0,  -94.0,  274.0])),
    'Neck_Low':   (np.array([-536.0,  -94.0,  274.0]), np.array([-524.0,  -84.0,  312.0])),
    'Neck_High':  (np.array([-524.0,  -84.0,  312.0]), np.array([-512.0,  -74.0,  350.0])),
    'Head':       (np.array([-512.0,  -74.0,  350.0]), np.array([-500.0,  -62.0,  476.0])),
    # Right arm (camera side, -Y): natural 18-deg sloping wide anatomical shoulder -> elbow -> cuff
    'Clavicle_R': (np.array([-536.0,  -94.0,  256.0]), np.array([-508.0, -264.0,  212.0])),
    'UpperArm_R': (np.array([-508.0, -264.0,  212.0]), np.array([-312.0, -202.0,   14.0])),
    'Forearm_R':  (np.array([-312.0, -202.0,   14.0]), np.array([-180.0, -124.0,   16.0])),
    # Left arm (far side, +Y): centered squarely on vertical mid-shaft of LONDON_Pull (z=+18 ->
    # +50 mm above lower bracket & +69 mm below upper bracket!), natural 0.79 ratio & straight ~30 deg wrist
    'Clavicle_L': (np.array([-536.0,  -94.0,  256.0]), np.array([-586.0,   52.0,  214.0])),
    'UpperArm_L': (np.array([-586.0,   52.0,  214.0]), np.array([-634.0,   82.0,  -46.0])),
    'Forearm_L':  (np.array([-634.0,   82.0,  -46.0]), np.array([-438.0,   38.0,   14.0])),
    'Hand_L':     (np.array([-438.0,   38.0,   14.0]), np.array([-403.0,   48.9,   20.0])),
}

BONE_PARENTS = {
    'Pelvis': None,
    'Lumbar': 'Pelvis',
    'Thorax': 'Lumbar',
    'Neck_Low': 'Thorax',
    'Neck_High': 'Neck_Low',
    'Head': 'Neck_High',
    'Eye_R': 'Head',
    'Eye_L': 'Head',
    'Clavicle_R': 'Thorax',
    'UpperArm_R': 'Clavicle_R',
    'Forearm_R': 'UpperArm_R',
    'Clavicle_L': 'Thorax',
    'UpperArm_L': 'Clavicle_L',
    'Forearm_L': 'UpperArm_L',
    'Hand_L': 'Forearm_L',
}

# Mature grounded head placement (-4% scale, seated cleanly over collar axis, 5.2 cm exposed neck)
HEAD_SCALE = 0.96
HEAD_ORIGIN_MM = np.array([-508.0, -70.0, 401.0])
HEAD_YAW0 = 0.218     # +12.5 deg toward rack
HEAD_PITCH0 = 0.288


def head_basis_matrix(yaw=HEAD_YAW0, pitch=HEAD_PITCH0):
    return np.array([
        [-sin(yaw),               cos(yaw),              0.0],
        [cos(yaw) * sin(pitch),   sin(yaw) * sin(pitch), cos(pitch)],
        [cos(yaw) * cos(pitch),   sin(yaw) * cos(pitch), -sin(pitch)],
    ])


EYE_CENTER_MH_Y = 820.0
EYE_CENTER_MH_Z = 133.2
EYE_RADIUS_MM = 12.4


def eye_rest_centers_mm():
    T = head_basis_matrix()
    out = {}
    for side, key in ((-1, 'Eye_R'), (1, 'Eye_L')):
        c_mh = np.array([30.2 * side, EYE_CENTER_MH_Y, EYE_CENTER_MH_Z])
        c_st = ((c_mh - np.array([0.0, 812.0, 51.0])) * np.array([1.04, 1.0, 1.0]) * HEAD_SCALE) @ T + HEAD_ORIGIN_MM
        out[key] = c_st
    return out


def _set_bone_world_matrix(arm_obj, pb, R_target_3x3, loc_target_mm, parent_world_4x4):
    M_target = Matrix.Translation(Vector(loc_target_mm * 0.001)) @ Matrix(R_target_3x3.tolist()).to_4x4()
    bone = pb.bone
    if bone.parent is None:
        M_basis = bone.matrix_local.inverted() @ M_target
    else:
        rest_rel = bone.parent.matrix_local.inverted() @ bone.matrix_local
        M_basis = rest_rel.inverted() @ parent_world_4x4.inverted() @ M_target
    pb.matrix_basis = M_basis
    return M_target


def build_and_animate(sc, cuff_piv):
    """Create native Blender Armature S1_Skeleton under HAND_Station, bake all 16
    bones cleanly across frames -2..114, and return trajectory/cue telemetry.
    """
    obs = bpy.data.objects
    station = obs['HAND_Station']
    coll = station.users_collection[0]

    eye_ctrs = eye_rest_centers_mm()
    joints = dict(REST_JOINTS)
    fwd0 = head_basis_matrix()[2]
    joints['Eye_R'] = (eye_ctrs['Eye_R'], eye_ctrs['Eye_R'] + fwd0 * 28.0)
    joints['Eye_L'] = (eye_ctrs['Eye_L'], eye_ctrs['Eye_L'] + fwd0 * 28.0)

    arm_data = bpy.data.armatures.new('S1_Skeleton')
    arm_obj = bpy.data.objects.new('S1_Skeleton', arm_data)
    coll.objects.link(arm_obj)
    arm_obj.parent = station
    arm_obj.show_in_front = False

    vl = bpy.context.view_layer
    vl.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    ebones = arm_data.edit_bones
    created = {}
    for name in [
        'Pelvis', 'Lumbar', 'Thorax', 'Neck_Low', 'Neck_High', 'Head',
        'Eye_R', 'Eye_L',
        'Clavicle_R', 'UpperArm_R', 'Forearm_R',
        'Clavicle_L', 'UpperArm_L', 'Forearm_L', 'Hand_L',
    ]:
        h, t = joints[name]
        eb = ebones.new(name)
        eb.head = Vector(h * 0.001)
        eb.tail = Vector(t * 0.001)
        eb.use_deform = True
        par_name = BONE_PARENTS[name]
        if par_name:
            eb.parent = created[par_name]
            eb.use_connect = False
        created[name] = eb
    bpy.ops.object.mode_set(mode='OBJECT')

    rest_head = {b.name: np.array(b.head_local) * 1000.0 for b in arm_data.bones}
    rest_tail = {b.name: np.array(b.tail_local) * 1000.0 for b in arm_data.bones}
    rest_R = {b.name: np.array(b.matrix_local.to_3x3()) for b in arm_data.bones}

    st_inv = station.matrix_world.inverted()
    def to_st(pt):
        return np.array(st_inv @ Vector(pt)) * 1000.0

    targets_mm = {
        'knob': np.array([0.0, 0.0, 0.0]),
        'clock': to_st(base.DIGITS),
        'meter': to_st(base.METER),
    }

    # Pre-sample animated right cuff mouth in HAND_Station local mm
    cuff_mouth_rest = rest_tail['Forearm_R'].copy()
    cuff_mouth_by_f = {}
    frames = list(range(-2, 115))
    for f in frames:
        sc.frame_set(f)
        cuff_mouth_by_f[f] = (st_inv @ cuff_piv.matrix_world).copy()
    M_cuff_f1_inv = cuff_mouth_by_f[1].inverted()
    wrist_r_target = {}
    for f in frames:
        M_delta = cuff_mouth_by_f[f] @ M_cuff_f1_inv
        p = M_delta @ Vector(cuff_mouth_rest * 0.001)
        wrist_r_target[f] = np.array(p) * 1000.0

    # Left hand RIGIDLY locked onto LONDON_Pull vertical grab bar (0.00 mm bar drift)
    wrist_l_anchor = rest_head['Hand_L'].copy()
    hand_l_tail_anchor = rest_tail['Hand_L'].copy()

    L1_R = float(np.linalg.norm(rest_tail['UpperArm_R'] - rest_head['UpperArm_R']))
    L2_R = float(np.linalg.norm(rest_tail['Forearm_R'] - rest_head['Forearm_R']))
    L1_L = float(np.linalg.norm(rest_tail['UpperArm_L'] - rest_head['UpperArm_L']))
    L2_L = float(np.linalg.norm(rest_tail['Forearm_L'] - rest_head['Forearm_L']))

    pitch0_deg = -degrees(HEAD_PITCH0)
    yaw0_deg = degrees(HEAD_YAW0)

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = 'QUATERNION'

    telemetry = {
        'frames': frames,
        'cues': {},
        'hair_spring': {},
        'elbow_r_flex_deg': {},
        'elbow_l_flex_deg': {},
        'chest_up': {},
        'eye_pitch_local_deg': {},
    }

    def _drot(dp, dy, dr):
        return _euler_xyz_mat(radians(-dr), radians(-dp), radians(dy))

    def _align_bone(bname, h_pos, t_pos, ref_up):
        u0 = rest_R[bname][:, 1]
        u1 = _norm(t_pos - h_pos)
        z1 = ref_up - u1 * np.dot(ref_up, u1)
        if np.linalg.norm(z1) < 1e-5:
            z1 = np.array([0.0, 0.0, 1.0])
        z1 = _norm(z1)
        x1 = _norm(np.cross(u1, z1))
        z1 = np.cross(x1, u1)
        R1 = np.column_stack((x1, u1, z1))
        z0 = ref_up - u0 * np.dot(ref_up, u0)
        z0 = _norm(z0)
        x0 = _norm(np.cross(u0, z0))
        z0 = np.cross(x0, u0)
        R0 = np.column_stack((x0, u0, z0))
        return (R1 @ R0.T) @ rest_R[bname]

    head_rots_list = []
    for f in frames:
        tp = torso_pose(f)
        br = tp['breath']
        pel_shift = tp['pelvis_shift']
        telemetry['chest_up'][f] = tp['chest_up']

        # --- Spine chain: Pelvis -> Lumbar -> Thorax ---
        R_pel = _drot(0.30 * br, 0.25 * tp['lumbar_deg'][1], 0.0)
        p_pel = rest_head['Pelvis'] + pel_shift

        R_lum = R_pel @ _drot(*tp['lumbar_deg'])
        p_lum = p_pel + R_pel @ (rest_head['Lumbar'] - rest_head['Pelvis'])

        R_tho = R_lum @ _drot(*tp['thorax_deg'])
        p_tho = p_lum + R_lum @ (rest_head['Thorax'] - rest_head['Lumbar'])

        # --- Multi-segment Neck & Head (distributed share; neck stays <10 deg from collar axis!) ---
        hp_sk, hy_sk, hr_sk = head_pose_deg(f)
        hp_nh, hy_nh, hr_nh = head_pose_deg(f - 0.6)
        hp_nl, hy_nl, hr_nl = head_pose_deg(f - 1.2)

        tho_p = tp['lumbar_deg'][0] + tp['thorax_deg'][0]
        tho_y = tp['lumbar_deg'][1] + tp['thorax_deg'][1]
        tho_r = tp['lumbar_deg'][2] + tp['thorax_deg'][2]

        dp_nl, dy_nl, dr_nl = (hp_nl - pitch0_deg - tho_p), (hy_nl - yaw0_deg - tho_y), (hr_nl - tho_r)
        dp_nh, dy_nh, dr_nh = (hp_nh - pitch0_deg - tho_p), (hy_nh - yaw0_deg - tho_y), (hr_nh - tho_r)
        dp_sk, dy_sk, dr_sk = (hp_sk - pitch0_deg - tho_p), (hy_sk - yaw0_deg - tho_y), (hr_sk - tho_r)

        R_nl = R_tho @ _drot(0.32 * dp_nl, 0.25 * dy_nl, 0.35 * dr_nl)
        p_nl = p_tho + R_tho @ (rest_head['Neck_Low'] - rest_head['Thorax'])

        R_nh = R_nl @ _drot(0.26 * dp_nh, 0.25 * dy_nh, 0.45 * dr_nh)
        p_nh = p_nl + R_nl @ (rest_head['Neck_High'] - rest_head['Neck_Low'])

        R_hd = R_nh @ _drot(0.42 * dp_sk, 0.50 * dy_sk, 0.20 * dr_sk)
        p_hd = p_nh + R_nh @ (rest_head['Head'] - rest_head['Neck_High'])
        head_rots_list.append(R_hd.copy())

        # --- Rigid Orbital Eye Bones (Exact VOR & Binocular Convergence!) ---
        tgt = gaze_target_station_mm(f, targets_mm)
        head_basis_world = R_hd @ head_basis_matrix().T
        eye_pitches = []
        eye_world_R = {}
        eye_world_p = {}
        up_rest = head_basis_matrix()[1]
        for ename in ('Eye_R', 'Eye_L'):
            p_eye = p_hd + R_hd @ (rest_head[ename] - rest_head['Head'])
            gaze_w = _norm(tgt - p_eye)
            g_loc = head_basis_world.T @ gaze_w
            yaw_loc = max(radians(-30.0), min(radians(30.0), atan2(g_loc[0], max(g_loc[2], 0.1))))
            pitch_loc = max(radians(-43.0), min(radians(36.0), asin(max(-0.99, min(0.99, g_loc[1])))))
            eye_pitches.append(degrees(pitch_loc))
            g_clamped = np.array([
                sin(yaw_loc) * cos(pitch_loc),
                sin(pitch_loc),
                cos(yaw_loc) * cos(pitch_loc),
            ])
            gaze_final = _norm(head_basis_world @ g_clamped)
            up_h = head_basis_world[:, 1]
            r0_y = rest_R[ename][:, 1]
            rx0 = _norm(np.cross(r0_y, up_rest))
            rz0 = np.cross(rx0, r0_y)
            R_list0 = np.column_stack((rx0, r0_y, rz0))
            ey_x = _norm(np.cross(gaze_final, up_h))
            ey_z = np.cross(ey_x, gaze_final)
            R_list_f = np.column_stack((ey_x, gaze_final, ey_z))
            eye_world_R[ename] = (R_list_f @ R_list0.T) @ rest_R[ename]
            eye_world_p[ename] = p_eye

        avg_eye_pitch = 0.5 * sum(eye_pitches)
        telemetry['eye_pitch_local_deg'][f] = avg_eye_pitch
        telemetry['cues'][f] = facial_cues(f, avg_eye_pitch)

        # --- Right Clavicle + 2-Bone IK Right Arm (visible elbow swing with 30 deg dial turn!) ---
        load = dial_torque_load(f)
        p_clav_r = p_tho + R_tho @ (rest_head['Clavicle_R'] - rest_head['Thorax'])
        clav_r_lift = 4.2 * br + 1.8 * tp['chest_up'] + 1.2 * load
        R_clav_r = R_tho @ _drot(1.0 * br + 0.8 * tp['chest_up'], -1.4 * load, -2.4 * br)
        sh_r_pos = p_clav_r + R_clav_r @ (rest_head['UpperArm_R'] - rest_head['Clavicle_R'])
        sh_r_pos[2] += 0.55 * clav_r_lift

        wr_r_pos = wrist_r_target[f]
        # Coupled lateral elbow swing (14 mm outward sweep during 30 deg CCW dial turn f02..f09)
        ang_norm = (dial_angle_deg(f) + 14.5) / 30.0  # 1.0 at f01 (+15.5) -> 0.0 at f10 (-14.5)
        swivel_y = -18.0 * (1.0 - ang_norm) + 8.0 * _bell((f - 25.0) / 5.0)
        swivel_z = -8.0 * (1.0 - ang_norm)
        pole_r = rest_tail['UpperArm_R'] + np.array([-30.0, -75.0 + swivel_y, -120.0 + swivel_z])
        el_r_pos = _solve_2bone_ik(sh_r_pos, wr_r_pos, L1_R, L2_R, pole_r)

        R_ua_r = _align_bone('UpperArm_R', sh_r_pos, el_r_pos, np.array([0.0, -1.0, 0.3]))
        # Couple forearm axial roll subtly with wrist_brace_val(f)
        R_fa_r = _align_bone('Forearm_R', el_r_pos, wr_r_pos, np.array([0.0, -0.3, 1.0]))
        v_ua = _norm(el_r_pos - sh_r_pos)
        v_fa = _norm(wr_r_pos - el_r_pos)
        telemetry['elbow_r_flex_deg'][f] = degrees(acos(max(-1.0, min(1.0, float(np.dot(v_ua, v_fa))))))

        # --- Left Clavicle + 2-Bone IK Left Arm (RIGID 0.00 mm brace on LONDON_Pull -> elbow flexes ~3 deg!) ---
        p_clav_l = p_tho + R_tho @ (rest_head['Clavicle_L'] - rest_head['Thorax'])
        R_clav_l = R_tho @ _drot(0.8 * br + 0.6 * tp['chest_up'], 0.9 * tp['thorax_deg'][1], 2.0 * br)
        sh_l_pos = p_clav_l + R_clav_l @ (rest_head['UpperArm_L'] - rest_head['Clavicle_L'])
        sh_l_pos[2] += 0.45 * clav_r_lift
        # Hand_L is 100% LOCKED to LONDON_Pull (zero slip/drift)
        wr_l_pos = wrist_l_anchor.copy()
        hd_l_tail = hand_l_tail_anchor.copy()
        pole_l = rest_tail['UpperArm_L'] + np.array([-65.0, 95.0, -70.0])
        el_l_pos = _solve_2bone_ik(sh_l_pos, wr_l_pos, L1_L, L2_L, pole_l)
        R_ua_l = _align_bone('UpperArm_L', sh_l_pos, el_l_pos, np.array([-0.8, 0.6, 0.0]))
        R_fa_l = _align_bone('Forearm_L', el_l_pos, wr_l_pos, np.array([0.0, 0.3, 1.0]))
        R_hd_l = _align_bone('Hand_L', wr_l_pos, hd_l_tail, np.array([0.0, 0.0, 1.0]))
        v_ual = _norm(el_l_pos - sh_l_pos)
        v_fal = _norm(wr_l_pos - el_l_pos)
        telemetry['elbow_l_flex_deg'][f] = degrees(acos(max(-1.0, min(1.0, float(np.dot(v_ual, v_fal))))))

        world_mats = {}
        pose_specs = [
            ('Pelvis',     R_pel @ rest_R['Pelvis'],         p_pel),
            ('Lumbar',     R_lum @ rest_R['Lumbar'],         p_lum),
            ('Thorax',     R_tho @ rest_R['Thorax'],         p_tho),
            ('Neck_Low',   R_nl  @ rest_R['Neck_Low'],       p_nl),
            ('Neck_High',  R_nh  @ rest_R['Neck_High'],      p_nh),
            ('Head',       R_hd  @ rest_R['Head'],           p_hd),
            ('Eye_R',      eye_world_R['Eye_R'],             eye_world_p['Eye_R']),
            ('Eye_L',      eye_world_R['Eye_L'],             eye_world_p['Eye_L']),
            ('Clavicle_R', R_clav_r @ rest_R['Clavicle_R'],  p_clav_r),
            ('UpperArm_R', R_ua_r,                           sh_r_pos),
            ('Forearm_R',  R_fa_r,                           el_r_pos),
            ('Clavicle_L', R_clav_l @ rest_R['Clavicle_L'],  p_clav_l),
            ('UpperArm_L', R_ua_l,                           sh_l_pos),
            ('Forearm_L',  R_fa_l,                           el_l_pos),
            ('Hand_L',     R_hd_l,                           wr_l_pos),
        ]
        for bname, R_m, p_m in pose_specs:
            pb = arm_obj.pose.bones[bname]
            par_name = BONE_PARENTS[bname]
            par_M = world_mats[par_name] if par_name else Matrix.Identity(4)
            M_w = _set_bone_world_matrix(arm_obj, pb, R_m, p_m, par_M)
            world_mats[bname] = M_w
            pb.keyframe_insert('location', frame=f)
            pb.keyframe_insert('rotation_quaternion', frame=f)

    if arm_obj.animation_data and arm_obj.animation_data.action:
        for fc in base.action_curves(arm_obj.animation_data.action):
            is_eye = '"Eye_' in fc.data_path
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR' if is_eye else 'BEZIER'
                if not is_eye:
                    kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()

    # --- Offline damped harmonic spring for S1_Combed hair secondary inertia (3.2 Hz, zeta=0.45) ---
    dt = 1.0 / 24.0
    omega = 2.0 * pi * 3.2
    zeta = 0.45
    ang_vel = [np.zeros(3)]
    for i in range(1, len(frames)):
        dR = head_rots_list[i - 1].T @ head_rots_list[i]
        w = np.array([dR[2, 1] - dR[1, 2], dR[0, 2] - dR[2, 0], dR[1, 0] - dR[0, 1]]) * (0.5 / dt)
        ang_vel.append(w)
    ang_acc = [np.zeros(3)]
    for i in range(1, len(frames)):
        ang_acc.append((ang_vel[i] - ang_vel[i - 1]) / dt)

    x_sp = np.zeros(3)
    v_sp = np.zeros(3)
    sub = 8
    h_dt = dt / sub
    for i, f in enumerate(frames):
        a_in = ang_acc[i]
        for _ in range(sub):
            force = -1.65 * a_in - 2.0 * zeta * omega * v_sp - (omega ** 2) * x_sp
            v_sp += force * h_dt
            x_sp += v_sp * h_dt
        telemetry['hair_spring'][f] = np.clip(x_sp * 42.0, -4.5, 4.5).copy()

    sc.frame_set(1)
    return arm_obj, telemetry
