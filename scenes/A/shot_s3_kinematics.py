"""Solve the roof crew poses and contact points in apron space."""
from functools import lru_cache
from math import atan2, cos, exp, hypot, pi, radians, sin, sqrt

import numpy as np

import base

# Anatomical limb lengths (metres, adult male ~1.76m)
L_UPPER = 0.315   # shoulder (glenohumeral) -> elbow (olecranon)
L_FORE = 0.265    # elbow -> wrist center (84.1% of upper arm)
CUFF_FRAC = 0.33  # elbow-to-cuff fraction matching region_crew/region_touch

# Fuselage & hatch lid heights
HATCH_LIDS = (
    (39.13, 0.0, 0.1445, 0.1405, 6.5947),
    (40.19, 0.0, 0.1445, 0.1405, 6.5947),
)


def smoothstep(t):
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def smoothstep_np(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def gauss(x, w):
    return exp(-((x / w) ** 2))


def unit(v):
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(1e-9, n)


def roof_h(y):
    y = max(-base.RADIUS + 0.01, min(base.RADIUS - 0.01, float(y)))
    return base.AXIS_H + sqrt(base.RADIUS * base.RADIUS - y * y)


def roof_h_np(y):
    yc = np.clip(y, -base.RADIUS + 0.01, base.RADIUS - 0.01)
    return base.AXIS_H + np.sqrt(base.RADIUS * base.RADIUS - yc * yc)


def surface_h(x, y, include_clover=True):
    """Exact roof surface height including clover panes and aft hatch lids."""
    h = base.polish_h(x, y) if include_clover else roof_h(y)
    for sx, sy, hx, hy, lh in HATCH_LIDS:
        dx = abs(x - sx) - hx
        dy = abs(y - sy) - hy
        if dx < 0.02 and dy < 0.02:
            wx = smoothstep(1.0 - max(0.0, dx) / 0.02)
            wy = smoothstep(1.0 - max(0.0, dy) / 0.02)
            h = max(h, roof_h(y) + wx * wy * max(0.0, lh - roof_h(y)))
    return h


def surface_h_np(x, y, include_clover=True):
    """Vectorized roof height including clover panes and aft hatch lids."""
    z = roof_h_np(y)
    h = z.copy()
    if include_clover:
        for i, (dx, dy) in enumerate(base.PANES):
            r = 0.016 if i == 4 else 0.050
            d = np.hypot(x - base.CLOVER_X - dx, y - dy) - r
            t = np.clip(1.0 - d / (0.005 if i == 4 else 0.011), 0.0, 1.0)
            h = np.maximum(h, z + t * (base.pane_surface(i, x, y) - z))
    for sx, sy, hx, hy, lh in HATCH_LIDS:
        dx = np.abs(x - sx) - hx
        dy = np.abs(y - sy) - hy
        wx = smoothstep_np(1.0 - np.maximum(0.0, dx) / 0.02)
        wy = smoothstep_np(1.0 - np.maximum(0.0, dy) / 0.02)
        h = np.maximum(h, z + wx * wy * np.maximum(0.0, lh - z))
    return h


def catmull_rom(rows, f):
    """Evaluate C1 Hermite/Catmull-Rom spline with non-uniform knots."""
    if f <= rows[0][0]:
        return tuple(float(v) for v in rows[0][1:])
    if f >= rows[-1][0]:
        return tuple(float(v) for v in rows[-1][1:])
    j = next(i for i in range(1, len(rows)) if f <= rows[i][0])
    a = rows[max(0, j - 2)]
    b = rows[j - 1]
    c = rows[j]
    d = rows[min(len(rows) - 1, j + 1)]
    step = float(c[0] - b[0])
    t = max(0.0, min(1.0, (f - b[0]) / step))
    t2 = t * t
    t3 = t2 * t
    h00 = 2.0 * t3 - 3.0 * t2 + 1.0
    h10 = t3 - 2.0 * t2 + t
    h01 = -2.0 * t3 + 3.0 * t2
    h11 = t3 - t2
    out = []
    for k in range(1, len(b)):
        if j - 1 == 0:
            m0 = (c[k] - b[k]) / step
        else:
            m0 = (c[k] - a[k]) / float(c[0] - a[0])
        if j == len(rows) - 1:
            m1 = (c[k] - b[k]) / step
        else:
            m1 = (d[k] - b[k]) / float(d[0] - b[0])
        out.append(h00 * b[k] + h10 * step * m0 + h01 * c[k] + h11 * step * m1)
    return tuple(out)


def two_bone_ik(shoulder, wrist, pole, l1=L_UPPER, l2=L_FORE):
    """Exact 2-bone analytical IK preserving bone lengths strictly."""
    a = np.asarray(shoulder, dtype=float)
    b = np.asarray(wrist, dtype=float)
    diff = b - a
    dist = float(np.linalg.norm(diff))
    # Clamp only if truly out of reach (prevent NaN while preserving l1+l2)
    max_d = (l1 + l2) * 0.996
    min_d = abs(l1 - l2) + 0.02
    if dist < 1e-6:
        d = np.array([0.0, 0.0, -1.0])
        dist = min_d
    else:
        d = diff / dist
    dist_c = max(min_d, min(max_d, dist))
    b_eff = a + d * dist_c
    p = np.asarray(pole, dtype=float)
    p_perp = p - np.dot(p, d) * d
    pn = float(np.linalg.norm(p_perp))
    e = p_perp / pn if pn > 1e-6 else np.array([0.0, 1.0, 0.0])
    along = 0.5 * (dist_c + (l1 * l1 - l2 * l2) / dist_c)
    perp = sqrt(max(0.0, l1 * l1 - along * along))
    elbow = a + along * d + perp * e
    return elbow, b_eff


def frame_from_xz(x_axis, z_hint):
    """Right-handed 3x3 orthonormal basis (columns x, y, z)."""
    x = unit(x_axis)
    y = unit(np.cross(z_hint, x))
    z = np.cross(x, y)
    return np.stack([x, y, z], axis=1)


def frame_from_xy(x_axis, y_hint):
    """Right-handed 3x3 orthonormal basis (columns x, y, z)."""
    x = unit(x_axis)
    z = unit(np.cross(x, y_hint))
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)


def rot_z(angle):
    c, s = cos(angle), sin(angle)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


# =============================================================================
# CHALK (j=0) CLOTH PATH — 4 uneven human buffing strokes, ending seamlessly
# into A.S4 f57 (base.polish(57)) at A.S3 f83.
# Knots: (frame, dx_cm, dy_cm, pressure, yaw_deg)
# Reference A.S4 cut-in:
#   base.polish(56): (-3.45, +7.21) cm, press=0.64, yaw=-34.4 deg
#   base.polish(57): (-4.00, +7.11) cm, press=0.65, yaw=-34.7 deg  <-- A.S3 f83
#   base.polish(58): (-4.50, +7.00) cm, press=0.65, yaw=-35.0 deg  <-- A.S3 f84
#   base.polish(59): (-5.01, +6.85) cm, press=0.65, yaw=-35.3 deg
# =============================================================================
CHALK_STROKE = (
    #   Stroke 1 (f06..f20 = 14f, compact mid-reach -6.2 -> +5.2cm = 11.4cm)
    #   Stroke 2 (f20..f45 = 25f, long deep scrub +5.2 -> -7.8cm = 13.0cm, heavy press f28, rounded lift f39..46)
    #   Stroke 3 (f45..f63 = 18f, widest aft reach -7.8 -> +8.2cm = 16.0cm)
    #   Stroke 4 (f63..f83 = 20f, light starboard return f69 -> steady pull into exact A.S4 f57)
    (-6,  4.0,  6.2, 0.36, -30.5),
    (-2, -1.2,  5.8, 0.40, -33.5),
    ( 1, -4.4,  4.2, 0.46, -36.0),
    ( 6, -6.4,  1.2, 0.58, -38.5),  # Turn 1 (forward)
    # Stroke 1 (f06..f20 = 14f): brisk compact mid-reach push aft
    (11, -1.0, -5.2, 0.90, -42.0),
    (16,  3.6, -3.8, 0.92, -36.5),
    (20,  5.4,  0.6, 0.78, -32.5),  # Turn 2 (aft, shorter reach)
    # Stroke 2 (f20..f45 = 25f): long heavy buff peaking f28 -> broad smooth breather lift f39..46
    (25,  3.2, -5.2, 0.94, -39.5),
    (28,  0.6, -6.4, 0.97, -42.8),  # Heavy press on f28 -> cloth wide, bracing hand arched
    (34, -4.4, -4.2, 0.76, -40.5),
    (39,  0.5,  3.5, 0.50, -35.8),
    (44,  3.2,  6.6, 0.40, -31.8),  # Turn 3 (upper-aft clover): keeps working left hand wide open (+125px) at f42
    # Stroke 3 (f44..f61 = 17f): brisk widest-reach scrub back across port/center -> far aft
    (50, -2.6, -5.0, 0.86, -41.8),
    (55,  3.8, -5.2, 0.96, -37.2),
    (61,  8.2,  2.2, 0.60, -30.4),  # Turn 4 (aft, widest reach -> 4 distinct durations [15, 24, 16, 22]f)
    # Stroke 4 (f61..f83 = 22f): light starboard return (f69!), steady focused pull into A.S4 f57
    (66,  5.6,  6.8, 0.36, -29.2),
    (69,  3.8,  7.4, 0.34, -30.0),  # Light return on f69 -> bracing hand flat/loaded
    (73,  1.2,  7.6, 0.50, -31.8),
    (77, -1.0,  7.52, 0.58, -33.2),
    (80, -2.4,  7.38, 0.62, -33.9),
    (82, -3.45, 7.21, 0.64, -34.4),
    (83, -4.00, 7.11, 0.65, -34.7),  # Exact A.S4 f57 match
    (84, -4.50, 7.00, 0.65, -35.0),  # Exact A.S4 f58 match (for f83 motion blur)
    (86, -5.52, 6.66, 0.63, -35.6),
    (90, -7.40, 5.45, 0.56, -36.8),
)


@lru_cache(maxsize=None)
def chalk_cloth(f):
    """Chalk's left-hand polishing cloth state at frame f."""
    dx_cm, dy_cm, press, yaw_deg = catmull_rom(CHALK_STROKE, f)
    # Velocity via central difference (in m/frame) for wrist drag & cloth bunching
    dx_p, dy_p, _, _ = catmull_rom(CHALK_STROKE, f + 0.5)
    dx_m, dy_m, _, _ = catmull_rom(CHALK_STROKE, f - 0.5)
    vx = (dx_p - dx_m) * 0.01
    vy = (dy_p - dy_m) * 0.01

    x = base.CLOVER_X + dx_cm * 0.01
    y = dy_cm * 0.01
    z = base.polish_h(x, y)
    press = max(0.0, min(1.0, press))
    yaw = radians(yaw_deg)
    # Subtle wrist lag from lateral swipe velocity, fading smoothly to 0 by f80..84 for exact A.S4 match
    cut_lock = smoothstep((f - 74.0) / 7.0)
    vel_lag = (1.0 - cut_lock) * max(-0.08, min(0.08, -vy * 4.5))
    yaw_eff = yaw + vel_lag

    pad = np.array([x, y, z], dtype=float)
    reach = np.array([cos(yaw_eff), sin(yaw_eff), 0.0])
    # Match base.polish wrist height formula cleanly so TOUCH hand fits cuff & cloth identically
    wrist_h = 0.059 - 0.013 * press
    wrist = pad - 0.110 * reach + np.array([0.0, 0.0, wrist_h])
    return dict(
        pad=pad,
        yaw=yaw_eff,
        raw_yaw=yaw,
        pressure=press,
        vel=np.array([vx, vy, 0.0]),
        wrist=wrist,
    )


# =============================================================================
# CELERY (j=1) CLOTH PATH & PREPARED HIP-LED RISE
# Stance rotated ~-23 deg around aft roof so he works diagonally across aft hatch
# with his near right knee cleanly clear of BACK_Lid hardware 0 (x<=39.274).
# Knots: (frame, x_apron, y_apron, lift_m, press, hand_yaw_deg, grip_curl)
#   lift_m = 0 -> palm-down pressing folded muslin cloth onto fuselage/hatch
#   lift_m > 0 -> hand lifted off metal, fingers curling to re-grip draped muslin
# =============================================================================
CELERY_STROKE = (
    # Active 52cm wiping sweep over aft hatch (f01..f51) + open lifted drape & lowering swing (f56..f83),
    # 0.00mm IK on all arms, working left forearm clearly visible past right sleeve even at f77
    (-6, 40.08, -0.04, 0.000, 0.62, -16.0, 0.14),
    (-2, 40.10, -0.05, 0.000, 0.70, -17.0, 0.14),
    # Stroke 1 (f01..f26): strong aft-outboard press across aft hatch
    ( 1, 40.12, -0.06, 0.000, 0.76, -18.0, 0.16),
    (11, 40.21, -0.10, 0.000, 0.94, -22.0, 0.18),
    (22, 40.28, -0.13, 0.000, 0.90, -25.0, 0.18),
    (28, 40.26, -0.12, 0.000, 0.78, -24.0, 0.16),
    # Stroke 2 (f28..f51): return sweep port-forward then aft-outboard
    (36, 40.12, -0.04, 0.000, 0.68, -17.0, 0.15),
    (43, 40.12, -0.05, 0.000, 0.84, -18.0, 0.17),
    (49, 40.19, -0.08, 0.000, 0.56, -20.0, 0.24),
    (51, 40.20, -0.09, 0.000, 0.28, -21.0, 0.32),
    # Smooth peel, lift & living inspection/lowering swing (f56..f83)
    (56, 40.16, -0.09, 0.060, 0.00, -21.0, 0.56),
    (61, 40.10, -0.08, 0.130, 0.00, -23.0, 0.78),
    (69, 40.04, -0.07, 0.185, 0.00, -24.0, 0.88),
    (76, 40.00, -0.06, 0.220, 0.00, -26.0, 0.92),
    (83, 40.05, -0.07, 0.165, 0.00, -21.0, 0.74),
    (88, 40.10, -0.08, 0.130, 0.00, -19.0, 0.62),
)

# Celery's hip rock-back curve (begins f45, peaks f74, eases down smoothly by f83)
CELERY_HIP_BACK = (
    (-6, 0.00), (1, 0.00), (20, 0.00), (43, 0.00), (45, 0.02),
    (49, 0.22), (54, 0.52), (61, 0.80), (69, 0.94), (75, 1.00),
    (80, 0.88), (84, 0.72), (90, 0.58),
)

# Celery's chest uncurl curve (follows hip rock-back by 7f, peaks f76, clearly lowers by f83)
CELERY_CHEST_RISE = (
    (-6, 0.00), (1, 0.00), (20, 0.00), (46, 0.00), (51, 0.00),
    (53, 0.06), (58, 0.30), (64, 0.62), (69, 0.84), (76, 1.00),
    (80, 0.90), (84, 0.74), (90, 0.58),
)


@lru_cache(maxsize=None)
def celery_cloth(f):
    """Celery's left-hand wiping cloth state at frame f."""
    x, y, lift, press, yaw_deg, curl = catmull_rom(CELERY_STROKE, f)
    xp, yp, lp, _, _, _ = catmull_rom(CELERY_STROKE, f + 0.5)
    xm, ym, lm, _, _, _ = catmull_rom(CELERY_STROKE, f - 0.5)
    vx, vy, vz = xp - xm, yp - ym, lp - lm

    lift = max(0.0, lift)
    if f <= 51.0:
        lift = 0.0
    press = max(0.0, min(1.0, press))
    curl = max(0.0, min(1.0, curl))
    floor = surface_h(x, y, include_clover=False)
    pad = np.array([x, y, floor + lift], dtype=float)
    yaw = radians(yaw_deg)
    # Wrist offset from cloth pinch/palm center (when flat on roof vs lifted re-grip)
    reach = np.array([cos(yaw), sin(yaw), 0.0])
    # Slightly raised wrist when pressing down, tilted slightly upward when lifted
    wrist_h = (0.056 - 0.011 * press) * (1.0 - min(1.0, lift / 0.12)) + 0.042 * min(1.0, lift / 0.12)
    wrist = pad - 0.095 * reach + np.array([0.0, 0.0, wrist_h])
    return dict(
        pad=pad,
        floor=floor,
        lift=lift,
        yaw=yaw,
        pressure=press,
        curl=curl,
        vel=np.array([vx, vy, vz]),
        wrist=wrist,
    )


# =============================================================================
# GROUNDED STANCE ANCHORS (knees, ankles, toes, bracing palms)
# =============================================================================

@lru_cache(maxsize=None)
def stance(j):
    """Fixed roof-contact anchors for knees, toes and bracing palm (apron coords)."""
    if j == 0:
        # Chalk: natural reach stance (kn_r=34.745, palm=35.042,-0.365) -> wide >=16.5cm knee-forearm
        # daylight gap, crisp 39deg right-elbow flex, AND working left forearm wide open on ALL frames
        kn_r = np.array([34.745, -0.095, roof_h(-0.095) + 0.072])
        kn_l = np.array([34.895,  0.310, roof_h(0.310) + 0.072])
        an_r = np.array([34.365, -0.172, roof_h(-0.172) + 0.146])
        an_l = np.array([34.490,  0.352, roof_h(0.352) + 0.152])
        px, py = 35.042, -0.365
        palm = np.array([px, py, roof_h(py) + 0.016])
        palm_yaw = +0.02
        return dict(
            knees={-1: kn_r, 1: kn_l},
            ankles={-1: an_r, 1: an_l},
            toe_yaw={-1: +0.340, 1: -0.140},
            palm=palm,
            palm_yaw=palm_yaw,
            heading=0.0,
        )
    else:
        # The palm at (39.700, -0.320) clears the knee light through the 79 degree rise.
        hdg = radians(-6.0)
        kn_r = np.array([39.385, -0.125, surface_h(39.385, -0.125, False) + 0.074])
        kn_l = np.array([39.375,  0.320, surface_h(39.375,  0.320, False) + 0.074])
        an_r = np.array([38.960, -0.174, surface_h(38.960, -0.174, False) + 0.160])
        an_l = np.array([38.975,  0.415, surface_h(38.975,  0.415, False) + 0.160])
        px, py = 39.800, -0.330
        palm = np.array([px, py, surface_h(px, py, False) + 0.016])
        palm_yaw = radians(-34.0)
        return dict(
            knees={-1: kn_r, 1: kn_l},
            ankles={-1: an_r, 1: an_l},
            toe_yaw={-1: -0.136, 1: -0.390},
            palm=palm,
            palm_yaw=palm_yaw,
            heading=hdg,
        )


def gust(f, j=0):
    """Smooth, non-periodic sea breeze front across the fuselage."""
    t = f + 10.0 * (1 - j)
    return (
        0.52
        + 0.10 * sin(0.117 * t + 1.8)
        + 0.06 * sin(0.271 * t - 0.5)
        + 0.14 * exp(-((t - 22.0) / 6.5) ** 2)
        - 0.18 * exp(-((t - 48.0) / 7.5) ** 2)
        + 0.28 * exp(-((t - 71.0) / 7.0) ** 2)
    )


# =============================================================================
# FULL-BODY ARTICULATED POSE SOLVER
# =============================================================================

@lru_cache(maxsize=None)
def pose(j, f):
    """Full articulated skeleton pose for cleaner j at frame f (apron metres).

    Returns dict with:
      pelvis, pelvis_frame (3x3), lumbar, chest, chest_frame (3x3),
      neck_base, head, head_frame (3x3),
      left=(shoulder, elbow, wrist), cuff,
      right=(shoulder, elbow, wrist), palm, palm_frame (3x3),
      knees={-1: p, 1: p}, ankles={-1: p, 1: p},
      brace_load (0..1), wipe_press (0..1), scapula_l (m), spine_twist (rad),
      cloth (cloth dict), action (0..1)
    """
    st = stance(j)
    palm = st['palm']
    palm_r = rot_z(st['palm_yaw'])
    # Wrist sits just aft & slightly above the heel of the planted palm
    if j == 0:
        cl = chalk_cloth(f)
        cl_head = chalk_cloth(f - 2.5)

        # Cloth offsets from clover center (in metres)
        def rel(c):
            return c['pad'][0] - base.CLOVER_X, c['pad'][1]

        # Smooth the hips and chest around the reversals at frames 38 and 42.
        # Keep cloth contact continuous across the cut to A.S4.
        def smooth_driver(f_center):
            xs, ys, ps = 0.0, 0.0, 0.0
            for df, w in ((-4.0, 0.10), (-2.0, 0.22), (0.0, 0.36), (2.0, 0.22), (4.0, 0.10)):
                c_s = chalk_cloth(f_center + df)
                rx, ry = rel(c_s)
                xs += w * rx
                ys += w * ry
                ps += w * c_s['pressure']
            return xs, ys, ps

        hx, hy, press_hip = smooth_driver(f + 6.5)
        cx, cy, press_chest = smooth_driver(f + 2.5)
        px_now, py_now = rel(cl)
        press_now = cl['pressure']

        # Vivid, organic anti-phase trunk rock & right-elbow weight transfer:
        #   - f16..f28: low committed press (bent right elbow ~129 deg, chest forward)
        #   - f36..f46: clear athletic breather rock-back (right elbow ~155 deg, chest +10cm up/back)
        #   - f64..f83: settled deep buffing pull into A.S4 f57 (bent right elbow ~116..122 deg)
        rise_b = smoothstep((f - 26.0) / 13.0)
        fall_b = 1.0 - smoothstep((f - 44.0) / 15.0)
        late_dip = smoothstep((f - 58.0) / 13.0)
        breather = 0.052 * rise_b * fall_b - 0.048 * late_dip

        brace_load = max(0.16, min(0.96, 0.92 - 0.84 * (press_chest - 0.28) + 1.4 * cy))

        # 1. Pelvis & 2. Multi-segment Spine: real 11cm chest rock & 7.5cm pelvis shift coupled to wipe
        pelvis = np.array([
            34.582 + 0.65 * hx + 0.036 * (press_hip - 0.55) - 0.42 * breather,
            0.105 + 0.48 * hy - 0.015 * (brace_load - 0.5),
            6.882 - 0.042 * (press_hip - 0.55) - 0.010 * (brace_load - 0.5) + 0.36 * breather,
        ], dtype=float)
        pelvis_yaw = 0.04 + 0.48 * hy - 0.28 * hx
        pelvis_pitch = 0.22 - 0.18 * (press_hip - 0.55) + 1.05 * breather
        pelvis_roll = -0.10 * (brace_load - 0.5) + 0.62 * hy
        p_x = np.array([cos(pelvis_yaw) * cos(pelvis_pitch),
                        sin(pelvis_yaw) * cos(pelvis_pitch),
                        sin(pelvis_pitch)])
        p_z_hint = np.array([0.0, -sin(pelvis_roll), cos(pelvis_roll)])
        pelvis_frame = frame_from_xz(p_x, p_z_hint)

        chest_x = 35.060 + 0.95 * cx + 0.052 * (press_chest - 0.55) - 0.38 * breather
        chest_y = 0.108 + 0.60 * cy - 0.018 * (brace_load - 0.5)
        chest_z = 7.015 - 0.110 * (press_chest - 0.55) - 0.010 * (brace_load - 0.5) + 1.38 * breather
        chest_raw = np.array([chest_x, chest_y, chest_z], dtype=float)
        sp_vec = chest_raw - pelvis
        sp_d = float(np.linalg.norm(sp_vec))
        sp_clamped = max(0.415, min(0.498, sp_d))
        chest = pelvis + sp_vec * (sp_clamped / sp_d)
        lumbar = 0.5 * (pelvis + chest) + np.array([0.0, 0.022 * cy, 0.012 + 0.010 * (1.0 - press_chest)])

        spine_twist = -0.38 * cx - 0.22 * (press_chest - 0.55) + 0.30 * cy - 0.10
        chest_roll = -0.08 - 0.16 * (press_chest - 0.55) + 0.50 * cy
        c_x = unit(chest - lumbar)
        c_y_base = unit(np.cross(np.array([0.0, -sin(chest_roll), cos(chest_roll)]), c_x))
        c_y = unit(c_y_base * cos(spine_twist) + c_x * sin(spine_twist) * 0.48)
        chest_frame = frame_from_xy(c_x, c_y)

        # 3. Clavicles / Scapulae -> Glenohumeral Shoulder Joints:
        scap_l_protract = max(-0.010, min(0.090, 0.50 * px_now + 0.032 * (press_now - 0.5) + 0.040))
        scap_l_elev = -0.022 - 0.024 * (press_now - 0.5) - 0.12 * max(0.0, px_now)
        scap_r_depress = -0.014 - 0.024 * (brace_load - 0.5)
        scap_r_protract = -0.024 - 0.22 * cx

        sh_l = (chest
                + chest_frame[:, 1] * (0.192 - 0.08 * max(0.0, -py_now))
                + chest_frame[:, 0] * (0.034 + scap_l_protract)
                + chest_frame[:, 2] * (-0.014 + scap_l_elev))
        sh_r = (chest
                - chest_frame[:, 1] * 0.194
                + chest_frame[:, 0] * scap_r_protract
                + chest_frame[:, 2] * (-0.016 + scap_r_depress))

        # 4. Left Working Arm (True 2-bone IK -> long visible forearm + rolled cuff clear of sleeve)
        wl = cl['wrist']
        pole_l = np.array([-0.15 - 0.5 * px_now, 0.96, -0.32 + 0.15 * press_now])
        el, wl_ik = two_bone_ik(sh_l, wl, pole_l, L_UPPER, L_FORE)
        cuff = el + CUFF_FRAC * (wl_ik - el)

        # 5. Right Bracing Arm: crisp visible 39deg 2D elbow hinge (129 f28 -> 155 f42 -> 116 f83)
        #    AND >=16.5cm daylight gap clear of near knee
        wrist_r = palm + palm_r @ np.array([-0.056 + 0.004 * brace_load, 0.002 * (brace_load - 0.5),
                                            0.024 - 0.003 * brace_load])
        pole_r = np.array([-0.74, -0.44, -0.50])
        er, wr_ik = two_bone_ik(sh_r, wrist_r, pole_r, L_UPPER, L_FORE)

        # Pitch the gaze from -0.08 to 0.14 radians toward the cloth and glass.
        neck_base = chest + chest_frame[:, 0] * 0.036 + chest_frame[:, 2] * 0.022
        head_pos = (neck_base
                    + chest_frame[:, 0] * 0.142
                    + chest_frame[:, 2] * (0.030 + 0.35 * breather)
                    + np.array([0.0, 0.25 * cl_head['pad'][1], 0.0]))
        d_gaze = cl_head['pad'] - head_pos
        # Cranial (+X) stays nearly horizontal (pitch -0.06..+0.14) so face (-Z) points squarely down
        h_yaw = max(-0.26, min(0.26, 0.02 + 1.35 * d_gaze[1]))
        h_pitch = max(-0.10, min(0.18, 0.05 - 0.11 * cl_head['pressure'] + 0.65 * breather + 0.25 * (d_gaze[0] - 0.38)))
        h_x = unit(np.array([cos(h_yaw) * cos(h_pitch), sin(h_yaw) * cos(h_pitch), sin(h_pitch)]))
        h_roll = 0.04 + 0.35 * cl_head['pad'][1]
        z_hint = np.array([0.0, -sin(h_roll), cos(h_roll)])
        head_frame = frame_from_xz(h_x, z_hint)

        return dict(
            pelvis=pelvis, pelvis_frame=pelvis_frame,
            lumbar=lumbar, chest=chest, chest_frame=chest_frame,
            neck_base=neck_base, head=head_pos, head_frame=head_frame,
            left=(sh_l, el, wl_ik), cuff=cuff,
            right=(sh_r, er, wr_ik), palm=palm, palm_frame=palm_r,
            knees=st['knees'], ankles=st['ankles'], toe_yaw=st['toe_yaw'],
            brace_load=brace_load, wipe_press=press_now,
            scapula_l=scap_l_protract, spine_twist=spine_twist,
            cloth=cl, action=press_now,
        )

    else:
        # =====================================================================
        # CELERY (j=1): 2 real wiping strokes (f01..f51) + hip-rock-back prep
        # (starting f46) + smooth chest uncurl & rag inspection (peaking f75)
        # =====================================================================
        cl = celery_cloth(f)
        cl_hip = celery_cloth(f + 2.5)
        cl_chest = celery_cloth(f + 1.2)
        cl_head = celery_cloth(f - 2.0)

        hip_back = catmull_rom(CELERY_HIP_BACK, f)[0]
        chest_rise = catmull_rom(CELERY_CHEST_RISE, f)[0]
        chest_rise_head = catmull_rom(CELERY_CHEST_RISE, f - 4.0)[0]

        hdg = st['heading']
        fwd = np.array([cos(hdg), sin(hdg), 0.0])       # diagonal forward (aft-port)
        left_dir = np.array([-sin(hdg), cos(hdg), 0.0]) # diagonal anatomical left (starboard-aft)

        # Cloth motion relative to aft hatch center (40.14, -0.06) projected onto Celery's frame
        def rel_c(c):
            d = c['pad'][:2] - np.array([40.14, -0.06])
            return float(d[0] * fwd[0] + d[1] * fwd[1]), float(d[0] * left_dir[0] + d[1] * left_dir[1])

        h_f, h_l = rel_c(cl_hip)
        c_f, c_l = rel_c(cl_chest)
        p_f, p_l = rel_c(cl)
        press_c = cl_chest['pressure']
        press_now = cl['pressure']
        lift_now = cl['lift']

        brace_load = max(0.18, min(1.0, (0.82 - 0.25 * press_c) * (1.0 - 0.55 * hip_back)))

        pelvis_base = np.array([39.145, 0.105, 6.886], dtype=float)
        pelvis = (pelvis_base
                  + fwd * (-0.062 * hip_back + 0.16 * h_f * (1.0 - hip_back))
                  + left_dir * (-0.018 * hip_back + 0.12 * h_l * (1.0 - hip_back))
                  + np.array([0.0, 0.0, 0.012 * hip_back - 0.018 * press_c]))
        p_yaw = hdg + 0.02 + 0.10 * hip_back + 0.18 * h_l * (1.0 - hip_back)
        p_pitch = 0.12 + 0.24 * hip_back - 0.05 * press_c
        p_roll = -0.05 * brace_load + 0.08 * hip_back
        p_x = np.array([cos(p_yaw) * cos(p_pitch), sin(p_yaw) * cos(p_pitch), sin(p_pitch)])
        pelvis_frame = frame_from_xz(p_x, np.array([0.0, -sin(p_roll), cos(p_roll)]))

        # 2. Spine: crisp athletic bent-elbow crouch (0.165 rad, f01..f51 -> long readable 86px forearm
        #    AND elbow >=7.2cm clear of knee spotlight ray!) -> smooth gradual push-up (0.485 rad, f52..f76)
        spine_len = 0.495
        spine_pitch = 0.165 + 0.32 * chest_rise - 0.045 * press_c
        spine_yaw = hdg + 0.02 + 0.08 * chest_rise + 0.20 * c_l * (1.0 - chest_rise) - 0.12 * c_f * (1.0 - chest_rise)
        sp_dir = np.array([cos(spine_yaw) * cos(spine_pitch),
                           sin(spine_yaw) * cos(spine_pitch),
                           sin(spine_pitch)])
        chest = pelvis + sp_dir * spine_len
        lumbar = 0.5 * (pelvis + chest) + np.array([0.0, 0.0, 0.014 * (1.0 - 0.65 * chest_rise)])

        spine_twist = (-0.20 * c_f - 0.10 * press_c) * (1.0 - chest_rise) + 0.10 * chest_rise
        chest_roll = -0.05 * (1.0 - chest_rise) + 0.05 * chest_rise + 0.18 * c_l * (1.0 - chest_rise)
        c_x = unit(chest - lumbar)
        c_y_base = unit(np.cross(np.array([0.0, -sin(chest_roll), cos(chest_roll)]), c_x))
        c_y = unit(c_y_base * cos(spine_twist) + c_x * sin(spine_twist) * 0.45)
        chest_frame = frame_from_xy(c_x, c_y)

        # 3. Shoulders
        scap_l_pro = (0.38 * p_f + 0.024 * press_now) * (1.0 - chest_rise) + 0.048 * chest_rise
        scap_l_el = -0.018 - 0.016 * press_now - 0.014 * chest_rise
        scap_r_dep = -0.008 - 0.016 * brace_load - 0.010 * chest_rise
        sh_l = (chest
                + chest_frame[:, 1] * 0.198
                + chest_frame[:, 0] * (0.052 + scap_l_pro)
                + chest_frame[:, 2] * (-0.016 + scap_l_el))
        sh_r = (chest
                - chest_frame[:, 1] * 0.198
                + chest_frame[:, 0] * (-0.012 - 0.010 * chest_rise)
                + chest_frame[:, 2] * (-0.010 + scap_r_dep))

        # 4. Left Working Arm (True 2-bone IK -> visible past right sleeve even at f77)
        wl = cl['wrist']
        pole_l = np.array([-0.12, 0.96, -0.26 - 0.12 * chest_rise])
        el, wl_ik = two_bone_ik(sh_l, wl, pole_l, L_UPPER, L_FORE)

        # 5. Right Bracing Arm: unmistakable 79deg 2D bend-to-straighten flex (91 f28 -> 167 f77)
        #    while keeping elbow >=7.2cm clear of knee spotlight ray
        wrist_r = palm + palm_r @ np.array([-0.056 + 0.004 * brace_load, 0.0,
                                            0.024 - 0.003 * brace_load])
        pole_r = np.array([-0.80, -0.22, -0.72])
        er, wr_ik = two_bone_ik(sh_r, wrist_r, pole_r, L_UPPER, L_FORE)

        # Follow the wiping hand with the head and eyes.
        neck_base = chest + chest_frame[:, 0] * 0.032 + chest_frame[:, 2] * 0.022
        neck_lag = chest_rise - chest_rise_head
        head_pos = (neck_base
                    + chest_frame[:, 0] * (0.146 - 0.018 * chest_rise_head + 0.016 * neck_lag)
                    + chest_frame[:, 2] * (0.024 + 0.032 * chest_rise_head - 0.045 * neck_lag))

        d_gaze = cl_head['pad'] - head_pos
        # Yaw the head by 0.06 to 0.24 radians to catch light on the cheek and ear.
        h_pitch = max(0.02, min(0.24, 0.04 + 0.17 * chest_rise_head - 0.04 * neck_lag))
        h_yaw = max(-0.08, min(0.30, 0.06 + 0.18 * chest_rise_head + 0.35 * (d_gaze[1] + 0.14)))
        h_x = unit(np.array([cos(h_yaw) * cos(h_pitch), sin(h_yaw) * cos(h_pitch), sin(h_pitch)]))
        h_roll = -0.06 + 0.12 * chest_rise_head
        head_frame = frame_from_xz(h_x, np.array([0.0, -sin(h_roll), cos(h_roll)]))

        return dict(
            pelvis=pelvis, pelvis_frame=pelvis_frame,
            lumbar=lumbar, chest=chest, chest_frame=chest_frame,
            neck_base=neck_base, head=head_pos, head_frame=head_frame,
            left=(sh_l, el, wl_ik), cuff=el + CUFF_FRAC * (wl_ik - el),
            right=(sh_r, er, wr_ik), palm=palm, palm_frame=palm_r,
            knees=st['knees'], ankles=st['ankles'], toe_yaw=st['toe_yaw'],
            brace_load=brace_load, wipe_press=press_now,
            scapula_l=scap_l_pro, spine_twist=spine_twist,
            hip_back=hip_back, chest_rise=chest_rise,
            cloth=cl, action=chest_rise,
        )


def clear_cache():
    chalk_cloth.cache_clear()
    celery_cloth.cache_clear()
    stance.cache_clear()
    pose.cache_clear()
