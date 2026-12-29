"""Solve wrist and finger motion, knurl contact and skin deformation for F.S3."""
import math
import random
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, bvhtree
import base
import region_hand as hand

PALM = np.array([
    [.72957712, -.22708696, .64509594],
    [.68389857,  .24225441, -.68818277],
    [0.,         .94326258,  .33204770],
], dtype=np.float64)

N_DIGIT = hand.DIGIT_ROWS
WIDTH = (56, 56, 56, 56, 88)
OFF = np.r_[0, np.cumsum(WIDTH)] * N_DIGIT
R_KNURL = base.GRIP_R * 1000.0  # 28.0 mm


def ss(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smoother(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))


def bell(x):
    return np.exp(-np.square(x))


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-9)


def rot_axis(axis, angle):
    axis = np.asarray(axis, dtype=np.float64)
    n = np.linalg.norm(axis)
    if n < 1e-12 or abs(angle) < 1e-12:
        return np.eye(3, dtype=np.float64)
    a = axis / n
    c, s = math.cos(angle), math.sin(angle)
    K = np.array([
        [0.0, -a[2], a[1]],
        [a[2], 0.0, -a[0]],
        [-a[1], a[0], 0.0],
    ], dtype=np.float64)
    return c * np.eye(3) + s * K + (1.0 - c) * np.outer(a, a)


def mat_to_quat_bl(R):
    """3x3 numpy rotation matrix -> Blender Quaternion (w,x,y,z)."""
    return Matrix((
        (R[0, 0], R[0, 1], R[0, 2]),
        (R[1, 0], R[1, 1], R[1, 2]),
        (R[2, 0], R[2, 1], R[2, 2]),
    )).to_quaternion()


def get_co_mm(data):
    a = np.empty(3 * len(data), dtype=np.float32)
    data.foreach_get('co', a)
    return a.reshape(-1, 3).astype(np.float64) * 1000.0


def set_co_mm(data, pts_mm):
    data.foreach_set('co', np.ascontiguousarray(pts_mm * 0.001, dtype=np.float32).ravel())


def _relax_mesh(me, q, factor, steps=40):
    idx = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get('vertices', idx)
    u, v = idx.reshape(-1, 2).T
    sel = factor > 1e-4
    a = np.r_[u[sel[u]], v[sel[v]]]
    b = np.r_[v[sel[u]], u[sel[v]]]
    if len(a) == 0:
        return
    sub, rev = np.unique(a, return_inverse=True)
    cost = 0.72 * factor[sub] / np.bincount(rev)
    for _ in range(steps):
        d = q[b] - q[a]
        q[sub] += np.array([np.bincount(rev, x) for x in d.T]).T * cost[:, None]


def _smooth_weights(me, W, mask, steps=18):
    """Diffuse skin weights gently across selected seam vertices, keeping rows summed to 1."""
    idx = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get('vertices', idx)
    u, v = idx.reshape(-1, 2).T
    sel = mask > 1e-4
    a = np.r_[u[sel[u]], v[sel[v]]]
    b = np.r_[v[sel[u]], u[sel[v]]]
    if len(a) == 0:
        return W
    sub, rev = np.unique(a, return_inverse=True)
    deg = np.bincount(rev).astype(np.float64)
    fac = 0.55 * mask[sub] / deg
    for _ in range(steps):
        for col in range(W.shape[1]):
            diff = W[b, col] - W[a, col]
            W[sub, col] += np.bincount(rev, weights=diff) * fac
    W = np.maximum(W, 0.0)
    s = W.sum(axis=1, keepdims=True)
    W /= np.maximum(s, 1e-9)
    return W


# ---------------------------------------------------------------------------
# 1. Rest-pose anatomy in HAND_Operator space (mm)
# ---------------------------------------------------------------------------

def fit_reach_s3(sc):
    """Self-contained F.S3 reach/scale setup (decoupled from shot_s1.py)."""
    import re
    obs = bpy.data.objects

    def _group(name, items):
        parent = bpy.data.objects.new('S1_' + name, None)
        obs['HAND_Station'].users_collection[0].objects.link(parent)
        parent.parent = obs['HAND_Station']
        for ob in items:
            ob.parent = parent
        return parent

    def _add_mesh(ob, delta):
        me = ob.data
        layers = [k.data for k in me.shape_keys.key_blocks] if me.shape_keys else []
        for data in layers + [me.vertices]:
            p = (get_co_mm(data) + delta) * 0.001
            data.foreach_set('co', np.ascontiguousarray(p, dtype=np.float32).ravel())
        me.update()

    def _add_curve(ob, delta):
        pts = ob.data.splines[0].points
        for q, d in zip(pts, delta * 0.001):
            x, y, z, w = q.co
            q.co = (x + d[0], y + d[1], z + d[2], w)
        ad = ob.data.animation_data
        if ad and ad.action:
            for fc in base.action_curves(ad.action):
                hit = re.match(r'splines\[0\]\.points\[(\d+)\]\.co$', fc.data_path)
                if not hit or fc.array_index > 2:
                    continue
                off = float(delta[int(hit.group(1)), fc.array_index]) * 0.001
                for k in fc.keyframe_points:
                    k.co.y += off
                    k.handle_left.y += off
                    k.handle_right.y += off
                fc.update()

    def _blur(g, along, around):
        g = g.copy()
        for _ in range(along):
            g[1:-1] = 0.25 * g[:-2] + 0.5 * g[1:-1] + 0.25 * g[2:]
        for _ in range(around):
            g = 0.5 * g + 0.25 * (np.roll(g, 1, 1) + np.roll(g, -1, 1))
        return g

    offset = np.array([108.0, 88.0, 0.0])
    size = 0.785
    HEEL_ST = 9.0 * PALM[:, 0]
    _group('Stance', [obs['HAND_Lean'], obs['HAND_Trousers']]).location = offset * 0.001
    limb = _group('Reach', [obs['HAND_Timepiece'], obs['HAND_Elbow']])
    limb.location = HEEL_ST * 0.001
    limb.scale = (size,) * 3
    grip = _group('Grip', [])
    grip.scale = (size,) * 3

    sleeve = obs['HAND_Sleeve']
    keys_sl = sleeve.data.shape_keys
    p = get_co_mm(keys_sl.key_blocks[0].data if keys_sl else sleeve.data.vertices).reshape(193, 88, 3)
    t = np.arange(len(p))[:, None, None] / 16.0
    centre = p.mean(1, keepdims=True)
    toward = ss((t - 1.3) / 3.85)
    distal = ss((t - 5.1) / 4.4)
    elbow = np.array([144.0, 88.0, -3.0])
    travel = (1.0 - toward) * offset + toward * elbow
    travel = (1.0 - distal) * travel + distal * (size - 1.0) * centre
    travel += bell((t - 1.4) / 1.27) * np.array([4.0, -12.0, -5.0])
    taper = 1.0 - 0.135 * toward - (0.865 - size) * distal
    cloth = p + (_blur(p, 48, 18) - p) * 0.31 * bell((t - 1.45) / 0.9)
    q = (centre + travel - (1.0 - distal) * HEEL_ST + taper * (cloth - centre)) / size
    q -= bell((t - 1.57) / 1.25) * np.array([3.0, -8.0, 15.0]) / size
    q += (_blur(q, 32, 14) - q) * 0.46 * bell((t - 6.15) / 1.83)
    move = (q - p).reshape(-1, 3)
    _add_mesh(sleeve, move)
    seams = sorted((o for o in obs if o.name.startswith('HAND_Flat felled seam')), key=lambda o: o.name)
    for i, ob in enumerate(seams[:2]):
        _add_curve(ob, move[np.arange(3, 192) * 88 + 80 + i])

    for ob in list(obs['HAND_Station'].children):
        if ob.type != 'MESH' or not ob.data.shape_keys:
            continue
        if 'Roll' not in ob.data.shape_keys.key_blocks:
            continue
        ob.parent = grip
    sc.frame_set(sc.frame_current)
    return offset * 0.001, size


def size_compensate(q, size):
    """Apply the exact S1_Grip scale compensation so distal pads keep the physical
    28 mm knob diameter while carpus/wrist/forearm shift by HEEL/size.
    """
    if size == 1.0:
        return q.copy()
    HEEL_ST = 9.0 * PALM[:, 0]
    radius = np.hypot(q[:, 0], q[:, 2])
    move = q * ((1.0 - ss((radius - 30.0) / 104.0)) * (1.0 / size - 1.0))[:, None]
    move[:, (0, 2)] *= np.minimum(1.0, 29.5 / np.maximum(1.0, radius))[:, None]
    move[:, 1] *= 1.0 - ss((-q[:, 1] - 16.0) / 17.0)
    out = q + move
    along = -(out @ PALM[:, 0])
    out = out + ss((along - 76.0) / 76.0)[:, None] * (HEEL_ST / size)
    return out


def seat_knurl_contact_station(q_local, parts, S, size):
    """Verify and seat thumb & index distal pads cleanly against the physical knurl
    (R = 28.0 mm, leaving 0.23 mm for diamond land engagement -> 27.77 mm) in Station mm.
    Guarantees zero air gap and zero core penetration at f1 rest pose.
    """
    q_st = q_local * size
    for i in (0, 4):
        part = parts[i]
        dv = q_st[part].reshape(N_DIGIT, WIDTH[i], 3)
        rr = np.hypot(dv[:, :, 0], dv[:, :, 2])
        mask = (S[:, None] > 2.35) & (dv[:, :, 1] > -15.5) & (dv[:, :, 1] < 16.0)
        if not np.any(mask):
            continue
        rmin = float(rr[mask].min())
        # Target gentle pulp contact kissing knurl top at 27.76 mm (within 0.24 mm diamond height)
        target_r = R_KNURL - 0.24
        # If pad is floating outside target_r, gently seat distal phalanx radially inward
        if rmin > target_r + 0.05:
            j, k = np.unravel_index(np.argmin(np.where(mask, rr, 1e3)), mask.shape)
            rad = unit(np.array([dv[j, k, 0], 0.0, dv[j, k, 2]]))
            pull = (rmin - (target_r - 0.65))  # compress ~0.65 mm soft pad flat against knurl
            w_s = ss((S - 1.90) / 0.65)[:, None, None]
            dv -= w_s * pull * rad[None, None, :]
            rr = np.hypot(dv[:, :, 0], dv[:, :, 2])
        # Clamp soft pulp smoothly onto knurl envelope (R - 0.23 mm), preventing core penetration
        on = ss((dv[:, :, 1] + 22.0) / 2.8) * ss((20.0 - dv[:, :, 1]) / 3.8)
        clearance = 0.35 * (1.0 - ss((dv[:, :, 1] + 15.0) / 2.2))
        press = on * np.maximum(R_KNURL - 0.23 + clearance - rr, 0.0)
        rad_all = unit(np.stack([dv[:, :, 0], np.zeros_like(rr), dv[:, :, 2]], axis=-1))
        dv += rad_all * press[:, :, None]
        q_st[part] = dv.reshape(-1, 3)
        patch = press > 0.01
        print(
            f"Knurl seat digit {i}: rmin={np.hypot(dv[mask,0], dv[mask,2]).min():.2f}mm, "
            f"patch_verts={int(patch.sum())}, mean_y={dv[patch,1].mean():.1f}mm"
            if np.any(patch) else f"Knurl seat digit {i}: empty patch"
        )
    return q_st / size


def refine_rest_anatomy(ob, q, parts, S, size):
    """Apply anatomical rest poses to q (local mm) and mesh attributes:
      - Fleshy rounded thumb-index web margin (虎口)
      - Joint creases: smooth bent index PIP, crisp cross-folds on straight thumb IP
      - Subtle watch strap indentation & edge pillows on wrist
      - Soften flat blue-grey dorsal vein paint & static knuckle redness
    """
    me = ob.data
    qs = hand.QS
    wrist_n = hand.WRIST_ROWS * qs
    q_st = q * size  # Station mm for intuitive physical coordinates

    # --- (a) Rounded fleshy free edge on thumb-index web (虎口) ---
    x, v, d = (q @ PALM).T
    # Web margin sits around x in [-68, -42], v in [22, 46], d in [2, 20]
    web_rim = bell((x + 56.0) / 14.5) * bell((v - 34.0) / 12.0) * bell((d - 10.5) / 11.0)
    web_rim[:wrist_n] = 0.0
    # Plump outward along dorsal/volar margin so silhouette holds a lush rounded U-curve even at f082 peak
    q += (web_rim * 2.05)[:, None] * (np.array([0.42, 0.14, 0.90]) @ PALM.T)
    _relax_mesh(me, q, web_rim * 0.85, steps=42)

    # --- (b) Watch strap indent & soft skin pillows on wrist ---
    U_vec = np.array(hand.U, dtype=np.float64)
    N_vec = np.array(hand.N, dtype=np.float64)
    B_vec = np.array(hand.B, dtype=np.float64)
    # In local space of HAND_Operator (after HEEL/size shift in pose_grip), watch sits around W_local
    # Compute actual watch center in HAND_Operator local mm via S1_Reach vs S1_Grip
    W_watch_st = np.array(hand.W, dtype=np.float64) * size + (9.0 * PALM[:, 0])
    W_local = W_watch_st / size
    rel_w = q - W_local
    h_arm = rel_w @ U_vec  # 0 at watch band center, negative proximal, positive distal
    r_arm = rel_w - h_arm[:, None] * U_vec
    r_len = np.linalg.norm(r_arm, axis=1, keepdims=True)
    r_dir = r_arm / np.maximum(r_len, 1e-6)
    # Strap width ~18 mm in Station mm (~23 mm in unscaled local mm), slightly cocked
    ang_w = np.arctan2(rel_w @ B_vec, rel_w @ N_vec)
    h_strap = h_arm - 1.8 * np.sin(ang_w)
    # Shallow indent directly under strap + soft tissue pillows on both edges (clearly seats strap into flesh)
    strap_band = bell(h_strap / 8.8)
    pillow_prox = bell((h_strap + 13.0) / 3.8)
    pillow_dist = bell((h_strap - 13.0) / 3.8)
    arm_gate = ss((42.0 - h_arm) / 18.0) * ss((h_arm + 60.0) / 18.0)
    radial_delta = arm_gate * (-1.85 * strap_band + 0.72 * (pillow_prox + pillow_dist))
    q += radial_delta[:, None] * r_dir

    # --- (b2) Raise bony MCP knuckles (+1.0mm), subtle resting dorsal tendons & vein relief ---
    # Ensures skin never looks overly smooth/plastic at rest
    dorsal_palm = ss((d - 10.0) / 8.5)
    dorsal_palm[:wrist_n] = 0.0
    for i_dig in range(5):
        dorsal_palm[parts[i_dig]] = 0.0
    # 4 MCP knuckle domes along dorsal distal palm (Index..Little: v ~ +16, -1, -18, -34; x ~ -54..-66)
    knuckle_lift = np.zeros(len(q), dtype=np.float64)
    for x_k, v_k, amp_k in ((-55.0, 16.0, 1.45), (-58.0, -1.5, 1.55), (-63.0, -18.0, 1.35), (-70.0, -33.5, 1.10)):
        knuckle_lift += amp_k * bell((x - x_k) / 8.2) * bell((v - v_k) / 7.0)
    # Subtle resting dorsal extensor tendons & organic branching vein relief (+0.55 mm)
    x_tend = ss((x + 128.0) / 16.0) * ss((-x - 54.0) / 12.0)
    tend_rest = np.zeros(len(q), dtype=np.float64)
    for v_kn, v_wr, a_t in ((15.5, 11.0, 0.62), (-1.5, 2.0, 0.68), (-17.5, -5.5, 0.60), (-32.5, -13.0, 0.45)):
        t_al = np.clip((x + 125.0) / 65.0, 0.0, 1.0)
        vl = v_wr + (v_kn - v_wr) * t_al
        tend_rest += a_t * bell((v - vl) / 2.6)
    # Two sinuous subcutaneous dorsal veins (real form relief, NOT flat blue paint)
    vein1 = 0.52 * bell((v - (6.0 + 0.14 * (x + 95.0) + 2.8 * np.sin((x + 95.0) * 0.12))) / 1.9) * ss((x + 122.0) / 14.0) * ss((-x - 66.0) / 14.0)
    vein2 = 0.46 * bell((v - (-12.0 - 0.10 * (x + 95.0) + 2.4 * np.cos((x + 90.0) * 0.14))) / 1.8) * ss((x + 118.0) / 14.0) * ss((-x - 68.0) / 14.0)
    q += ((knuckle_lift + x_tend * tend_rest + vein1 + vein2) * dorsal_palm)[:, None] * (np.array([0.0, 0.0, 1.0]) @ PALM.T)

    # --- (c) Joint creases (geometry + HAND_Flexion + HAND_Flush) ---
    shade = np.empty((len(q), 4), dtype=np.float32)
    me.attributes['HAND_Flush'].data.foreach_get('color', shade.ravel())
    folds = np.empty((len(q), 3), dtype=np.float32)
    me.attributes['HAND_Flexion'].data.foreach_get('vector', folds.ravel())

    # 1. Bent Index PIP (i=0, s~1.0): preserve crisp anatomical knuckle creases & bony condyle corner
    m_smooth = np.zeros(len(q), dtype=np.float64)
    for i, pip_taut in ((0, 0.42), (1, 0.30), (2, 0.34), (3, 0.38)):
        part = parts[i]
        m = WIDTH[i]
        ang = (np.arange(m) / m - 0.125) * 2.0 * np.pi
        dorsal = ss((np.cos(ang) - 0.05) / 0.55)
        pip_zone = bell((S - 1.0) / 0.22)[:, None] * dorsal[None, :]
        # Keep natural fine knuckle texture & crisp bony silhouette (no waxy over-smoothing)
        m_smooth[part] = (pip_taut * 0.22 * pip_zone).ravel()
        f_sub = folds[part].reshape(N_DIGIT, m, 3)
        f_sub[:, :, 2] *= (1.0 - pip_taut * 0.36 * pip_zone)
        c_sub = shade[part].reshape(N_DIGIT, m, 4)
        pale_tint = np.array([1.05, 1.07, 1.06], dtype=np.float32)
        blend = (pip_taut * 0.14 * pip_zone)[:, :, None]
        c_sub[:, :, :3] = c_sub[:, :, :3] * (1.0 - blend + blend * pale_tint)
    _relax_mesh(me, q, m_smooth, steps=4)
    # Sculpt a crisp, blunt bony condyle corner on the bent Index PIP
    i_surf = q[parts[0]].reshape(N_DIGIT, WIDTH[0], 3)
    i_ctr = i_surf.mean(axis=1, keepdims=True)
    i_rad = unit(i_surf - i_ctr)
    ang0 = (np.arange(WIDTH[0]) / WIDTH[0] - 0.125) * 2.0 * np.pi
    dorsal0 = ss((np.cos(ang0) - 0.16) / 0.46)[None, :]
    pip_corner = (
        1.18 * bell((S[:, None] - 1.00) / 0.11)
        - 0.24 * bell((S[:, None] - 0.76) / 0.12)
        - 0.22 * bell((S[:, None] - 1.24) / 0.12)
    ) * dorsal0
    i_surf += pip_corner[:, :, None] * i_rad
    q[parts[0]] = i_surf.reshape(-1, 3)

    # 2. Natural sculpted Thumb IP (s~2.0) & MCP (s~1.0) — crisp anatomical creases & bony relief (zero waxiness!):
    t_part = parts[4]
    t_surf = q[t_part].reshape(N_DIGIT, 88, 3)
    t_ctr = t_surf.mean(axis=1, keepdims=True)
    t_vec = t_surf - t_ctr
    t_len = np.linalg.norm(t_vec, axis=2, keepdims=True)
    t_rad = t_vec / np.maximum(t_len, 1e-6)
    j_t = np.arange(88)
    ang_t = (j_t / 88.0 - 0.125 + 0.118) * 2.0 * np.pi
    v_t = np.cos(ang_t)
    h_t = np.sin(ang_t)
    dorsal_t = ss((v_t - 0.04) / 0.45)[None, :]
    r_lo = int(np.argmin(np.abs(S - 1.56)))
    r_hi = int(np.argmin(np.abs(S - 2.38)))
    t_lin = np.clip((S - S[r_lo]) / max(S[r_hi] - S[r_lo], 1e-6), 0.0, 1.0)[:, None]
    len_target = (1.0 - t_lin) * t_len[r_lo:r_lo + 1, :, 0] + t_lin * t_len[r_hi:r_hi + 1, :, 0]
    w_flat = ss((S[:, None] - 1.54) / 0.18) * ss((2.40 - S[:, None]) / 0.18) * dorsal_t
    delta_r = t_len[:, :, 0] - len_target
    t_surf -= (0.20 * w_flat * delta_r)[:, :, None] * t_rad
    q[t_part] = t_surf.reshape(-1, 3)
    m_ip_fair = np.zeros(len(q), dtype=np.float64)
    m_ip_fair[t_part] = (0.30 * ss((S[:, None] - 1.58) / 0.16) * ss((2.34 - S[:, None]) / 0.16) * dorsal_t).ravel()
    _relax_mesh(me, q, m_ip_fair, steps=4)

    # Sculpt crisp anatomical transverse creases over BOTH Thumb IP (S~1.98) and Thumb MCP crown (S~1.01)
    # Strictly confined to dorsal knuckle crowns so skin reads tactile and human at 1:1 4K (zero diagonal scratches)
    t_surf = q[t_part].reshape(N_DIGIT, 88, 3)
    t_ctr = t_surf.mean(axis=1, keepdims=True)
    t_rad = unit(t_surf - t_ctr)
    ip_env = bell((S[:, None] - 1.98) / 0.18) * ss((v_t - 0.10) / 0.46)[None, :] * bell(h_t[None, :] / 0.68)
    ip_crease = np.zeros_like(ip_env)
    ip_dark = np.zeros_like(ip_env)
    for k_idx, (s_c, w_c, amp_c, bow_c) in enumerate([
        (1.88, 0.017, 0.28, 0.036),
        (1.95, 0.017, 0.38, 0.044),
        (2.02, 0.017, 0.32, 0.042),
        (2.09, 0.018, 0.22, 0.034),
    ]):
        ds = (S[:, None] - s_c - bow_c * (h_t[None, :] ** 2) + 0.005 * np.sin(5.0 * h_t[None, :] + k_idx)) / w_c
        ip_crease += -amp_c * bell(ds) + 0.16 * amp_c * bell((ds - 1.50) / 0.85)
        ip_dark += amp_c * bell(ds * 0.90)
    ip_disp = np.clip(ip_env * ip_crease, -0.38, 0.09)

    # 3 crisp short transverse knuckle folds tightly over the dorsal Thumb MCP crown (S~1.01)
    mcp_env = bell((S[:, None] - 1.01) / 0.17) * ss((v_t - 0.14) / 0.44)[None, :] * bell(h_t[None, :] / 0.56)
    mcp_crease = np.zeros_like(mcp_env)
    mcp_dark = np.zeros_like(mcp_env)
    for k_idx, (s_c, w_c, amp_c, bow_c) in enumerate([
        (0.93, 0.018, 0.28, 0.032),
        (1.01, 0.018, 0.34, 0.038),
        (1.09, 0.018, 0.25, 0.030),
    ]):
        ds = (S[:, None] - s_c - bow_c * (h_t[None, :] ** 2) + 0.004 * np.sin(4.5 * h_t[None, :] + k_idx)) / w_c
        mcp_crease += -amp_c * bell(ds) + 0.15 * amp_c * bell((ds - 1.50) / 0.85)
        mcp_dark += amp_c * bell(ds * 0.90)
    mcp_disp = np.clip(mcp_env * mcp_crease, -0.34, 0.08)

    t_surf += (ip_disp + mcp_disp)[:, :, None] * t_rad
    q[t_part] = t_surf.reshape(-1, 3)

    # Preserve rich anatomical HAND_Flexion micro-creases on BOTH Thumb IP and MCP + warm physiological flush
    f_t = folds[t_part].reshape(N_DIGIT, 88, 3)
    f_t[:, :, 2] = np.clip(f_t[:, :, 2] * (1.0 - 0.08 * mcp_env) + 0.36 * mcp_env, 0.0, 0.76)
    f_t[:, :, 2] = np.clip(f_t[:, :, 2] + 0.44 * ip_env, 0.0, 0.78)
    c_t = shade[t_part].reshape(N_DIGIT, 88, 4)
    c_t[:, :, :3] *= (1.0 - np.clip(0.52 * ip_env * ip_dark + 0.44 * mcp_env * mcp_dark, 0.0, 0.21))[:, :, None]
    # Natural warm-rosy physiological knuckle blush (lively human skin variation, zero patchy rash)
    flush_ip = (0.22 * ip_env)[:, :, None]
    flush_mcp = (0.14 * mcp_env)[:, :, None]
    c_t[:, :, :3] = c_t[:, :, :3] * (1.0 - flush_ip + flush_ip * np.array([1.09, 0.87, 0.84], dtype=np.float32))
    c_t[:, :, :3] = c_t[:, :, :3] * (1.0 - flush_mcp + flush_mcp * np.array([1.06, 0.91, 0.88], dtype=np.float32))

    # 3. Soften overly painted dorsal veins & static knuckle redness + add watch-strap contact shadow
    # Dorsal palm/wrist vertices: gently pull cool blue-grey stains back toward warm skin hue
    palm_slice = slice(0, len(q) - OFF[-1])
    c_palm = shade[palm_slice, :3]
    # Detect overly cool/bluish pixels (where B/R ratio is elevated vs warm skin HUE)
    hue_ref = hand.HUE.astype(np.float32)
    ref_ratio = hue_ref[2] / max(hue_ref[0], 1e-4)
    cur_ratio = c_palm[:, 2] / np.maximum(c_palm[:, 0], 1e-4)
    vein_excess = np.clip((cur_ratio - ref_ratio * 1.03) / 0.22, 0.0, 1.0)
    # Blend 52% back toward warm skin luminance-matched hue so veins stay subtle, never grey-blue paint
    lum_cur = (c_palm * np.array([0.299, 0.587, 0.114], dtype=np.float32)).sum(axis=1, keepdims=True)
    lum_ref = float((hue_ref * np.array([0.299, 0.587, 0.114])).sum())
    warm_match = hue_ref[None, :] * (lum_cur / max(lum_ref, 1e-4))
    shade[palm_slice, :3] = c_palm + (0.55 * vein_excess)[:, None] * (warm_match - c_palm)

    # Add realistic contact-shadow darkening along the watch strap edges on the wrist skin
    strap_ao = arm_gate * (0.42 * strap_band + 0.26 * bell((abs(h_strap) - 9.8) / 2.2))
    shade[:, :3] *= (1.0 - strap_ao)[:, None]

    # Gently calm static knuckle paint redness (so load/blanching does the storytelling)
    # Excessive red pixels have high R relative to G
    rg_ref = hue_ref[0] / max(hue_ref[1], 1e-4)
    rg_cur = shade[:, 0] / np.maximum(shade[:, 1], 1e-4)
    red_excess = np.clip((rg_cur - rg_ref * 1.12) / 0.35, 0.0, 1.0)
    lum_all = (shade[:, :3] * np.array([0.299, 0.587, 0.114], dtype=np.float32)).sum(axis=1, keepdims=True)
    warm_all = hue_ref[None, :] * (lum_all / max(lum_ref, 1e-4))
    shade[:, :3] += (0.18 * red_excess)[:, None] * (warm_all - shade[:, :3])

    me.attributes['HAND_Flexion'].data.foreach_set('vector', folds.ravel())
    me.attributes['HAND_Flush'].data.foreach_set('color', shade.ravel())
    return q


def refine_watch_strap():
    """Snug the lower curve of HAND_Padded calf, HAND_Saddle thread, and HAND_Leather tail
    onto the wrist contour so the strap hugs cleanly with zero stiff hanging tab.
    """
    for ob_name in ('HAND_Padded calf', 'HAND_Saddle thread', 'HAND_Leather tail'):
        ob = bpy.data.objects.get(ob_name)
        if not ob or ob.type != 'MESH':
            continue
        me = ob.data
        pts = get_co_mm(me.vertices)
        # In HAND_Timepiece local mm: z=0 is dial plane, z=-31.5 is wrist center, y=- is lower/ulnar
        dz = pts[:, 2] + 31.5
        dy = pts[:, 1]
        r_yz = np.hypot(dy, dz)
        lower = ss((-dy - 4.0) / 14.0) * ss((-pts[:, 2] - 8.0) / 11.0)
        under = ss((-pts[:, 2] - 24.0) / 16.0)
        pull = 4.2 * lower + 2.4 * under
        dir_y = dy / np.maximum(r_yz, 1e-4)
        dir_z = dz / np.maximum(r_yz, 1e-4)
        pts[:, 1] -= pull * dir_y * 0.88
        pts[:, 2] -= pull * dir_z * 0.42
        set_co_mm(me.vertices, pts)
        me.update()


def refine_nails_and_cuticles(size):
    """Enhance distal nail-bed ischemic blanching + proximal bed reddening under load,
    cuticle-lip contact shadow, and darken shaded back-3-finger nails so no bright
    sliver shows between index and middle at f001-f082.
    """
    for i, name in enumerate(hand.DIGITS):
        nail = bpy.data.objects.get('HAND_' + name + ' nail')
        if nail and nail.type == 'MESH':
            me = nail.data
            u = np.tile(np.linspace(-1.0, 1.0, hand.NAIL_U), hand.NAIL_V)
            v = np.repeat(np.linspace(0.0, 1.0, hand.NAIL_V), hand.NAIL_U)
            if i in (0, 4):
                # Distal third ischemic blanching mask (strongest v in 0.52..0.92)
                distal_blanch = (
                    np.exp(-((u + 0.04) / 0.82) ** 4)
                    * ss((v - 0.38) / 0.24)
                    * ss((0.97 - v) / 0.12)
                )
                mask = np.tile(distal_blanch, 2).astype(np.float32) * (1.55 if i == 4 else 1.25)
                me.attributes['HAND_Pressure'].data.foreach_set('value', mask)
            else:
                # Zero load blanching on free fingers
                me.attributes['HAND_Pressure'].data.foreach_set('value', np.zeros(len(me.vertices), dtype=np.float32))
            col = np.empty((len(me.vertices), 4), dtype=np.float32)
            me.attributes['HAND_Flush'].data.foreach_get('color', col.ravel())
            # Replace region_hand.py's blotchy/notched free-edge color noise at v>=0.78 on thumb & index
            # with a clean, smooth anatomical ivory smile-line (eliminates patchy/chipped 4K macro look!).
            if i in (0, 4):
                n_half = hand.NAIL_U * hand.NAIL_V
                for layer_sl in (slice(0, n_half), slice(n_half, 2 * n_half)):
                    c_lay = col[layer_sl].reshape(hand.NAIL_V, hand.NAIL_U, 4)
                    # Smooth distal bed color reference from rows v in 0.62..0.76
                    r_b0, r_b1 = int(0.62 * (hand.NAIL_V - 1)), int(0.76 * (hand.NAIL_V - 1))
                    bed_rgb = np.median(c_lay[r_b0:r_b1 + 1, 6:-6, :3], axis=(0, 1))
                    # Clean, crisp, smooth anatomical free-edge smile line (zero residual blotches or waviness)
                    u_grid = np.linspace(-1.0, 1.0, hand.NAIL_U)[None, :]
                    v_grid = np.linspace(0.0, 1.0, hand.NAIL_V)[:, None]
                    v_smile = 0.905 + 0.026 * (u_grid ** 2)
                    w_clean = ss((v_grid - 0.72) / 0.08)
                    w_edge = ss((v_grid - v_smile) / 0.036) * (1.0 - 0.14 * ss((np.abs(u_grid) - 0.80) / 0.20))
                    ivory = np.array([0.55, 0.49, 0.44], dtype=np.float32)
                    target_rgb = bed_rgb[None, None, :] * (1.0 - w_edge[:, :, None]) + ivory[None, None, :] * w_edge[:, :, None]
                    c_lay[:, :, :3] = c_lay[:, :, :3] * (1.0 - w_clean[:, :, None]) + target_rgb * w_clean[:, :, None]
                    col[layer_sl] = c_lay.reshape(-1, 4)
            root_ao = np.tile(ss((0.10 - v) / 0.10) * 0.36 + ss((np.abs(u) - 0.84) / 0.16) * 0.28, 2)
            col[:, :3] *= (1.0 - root_ao)[:, None]
            # Slightly deepen recessed back-3-finger nails so middle nail never creates a pale sliver
            if 0 < i < 4:
                col[:, :3] *= np.array([0.74, 0.68, 0.65], dtype=np.float32)
            me.attributes['HAND_Flush'].data.foreach_set('color', col.ravel())

        fold = bpy.data.objects.get('HAND_' + name + ' fold')
        if fold and fold.type == 'MESH':
            me = fold.data
            col = np.empty((len(me.vertices), 4), dtype=np.float32)
            me.attributes['HAND_Flush'].data.foreach_get('color', col.ravel())
            k = np.arange(len(col)) % 10
            lip_ao = np.where(k <= 2, 0.24 * (1.0 - k / 3.0), 0.0)
            col[:, :3] *= (1.0 - lip_ao)[:, None]
            me.attributes['HAND_Flush'].data.foreach_set('color', col.ravel())

    # Wire clear two-zone physiological nail perfusion directly into HAND_Nail shader:
    # Under load -> distal third pales noticeably toward warm ivory while proximal bed flushes slightly redder
    nail_mat = bpy.data.materials.get('HAND_Nail')
    if nail_mat and nail_mat.use_nodes:
        nt = nail_mat.node_tree
        p_bsdf = nt.nodes.get('Principled BSDF')
        pad_nd = next((n for n in nt.nodes if n.type == 'VALUE' and n.label == 'Pad pressure'), None)
        if p_bsdf and pad_nd and p_bsdf.inputs['Base Color'].is_linked:
            # First tone down the old multiply node slightly so our cleaner two-zone mix leads
            for nd in nt.nodes:
                if nd.bl_idname == 'ShaderNodeMixRGB' and nd.blend_type == 'MULTIPLY' and not nd.inputs[2].is_linked:
                    c = nd.inputs[2].default_value
                    if abs(c[0] - 1.093) < 0.02 and abs(c[1] - 1.382) < 0.02:
                        nd.inputs[2].default_value = (1.08, 1.24, 1.26, 1.0)
            old_col = p_bsdf.inputs['Base Color'].links[0].from_socket
            attr_p = nt.nodes.new('ShaderNodeAttribute')
            attr_p.attribute_name = 'HAND_Pressure'
            attr_uv = nt.nodes.new('ShaderNodeAttribute')
            attr_uv.attribute_name = 'HAND_Nail bed'
            sep = nt.nodes.new('ShaderNodeSeparateXYZ')
            nt.links.new(attr_uv.outputs['Vector'], sep.inputs['Vector'])

            # Subtle translucent distal blanching via MULTIPLY (preserves crisp nail grain & smile line, zero cloudy patch)
            m_dp = nt.nodes.new('ShaderNodeMath')
            m_dp.operation = 'MULTIPLY'
            nt.links.new(pad_nd.outputs[0], m_dp.inputs[0])
            nt.links.new(attr_p.outputs['Fac'], m_dp.inputs[1])
            m_dfac = nt.nodes.new('ShaderNodeMath')
            m_dfac.operation = 'MULTIPLY'
            m_dfac.use_clamp = True
            m_dfac.inputs[1].default_value = 0.24
            nt.links.new(m_dp.outputs[0], m_dfac.inputs[0])

            mix_pale = nt.nodes.new('ShaderNodeMixRGB')
            mix_pale.blend_type = 'MULTIPLY'
            mix_pale.inputs[2].default_value = (1.10, 1.18, 1.17, 1.0)  # translucent ischemic paling (preserves grain)
            nt.links.new(m_dfac.outputs[0], mix_pale.inputs[0])
            nt.links.new(old_col, mix_pale.inputs[1])

            # Proximal bed hyperemic flush (v in 0.12..0.48, only on loaded digits where max(HAND_Pressure)>0):
            # Use smooth map range on v: peaks at v<0.45, fades by v=0.58
            mr_prox = nt.nodes.new('ShaderNodeMapRange')
            mr_prox.clamp = True
            mr_prox.inputs[1].default_value = 0.58  # From Min
            mr_prox.inputs[2].default_value = 0.25  # From Max (inverted -> 1 at proximal bed)
            mr_prox.inputs[3].default_value = 0.0
            mr_prox.inputs[4].default_value = 1.0
            nt.links.new(sep.outputs['Y'], mr_prox.inputs[0])
            # Gate to thumb/index using small threshold on HAND_Pressure? Wait: HAND_Pressure is 0 at v<0.38
            # Instead gate proximal flush only by pad_nd * 0.36 (free fingers are darker/shadowed anyway, thumb/index catch key)
            m_pfac = nt.nodes.new('ShaderNodeMath')
            m_pfac.operation = 'MULTIPLY'
            m_pfac.use_clamp = True
            nt.links.new(pad_nd.outputs[0], m_pfac.inputs[0])
            nt.links.new(mr_prox.outputs[0], m_pfac.inputs[1])
            m_pfac2 = nt.nodes.new('ShaderNodeMath')
            m_pfac2.operation = 'MULTIPLY'
            m_pfac2.use_clamp = True
            m_pfac2.inputs[1].default_value = 0.42
            nt.links.new(m_pfac.outputs[0], m_pfac2.inputs[0])

            mix_red = nt.nodes.new('ShaderNodeMixRGB')
            mix_red.blend_type = 'MULTIPLY'
            mix_red.inputs[2].default_value = (1.14, 0.76, 0.72, 1.0)  # pooled capillary flush at proximal base
            nt.links.new(m_pfac2.outputs[0], mix_red.inputs[0])
            nt.links.new(mix_pale.outputs[0], mix_red.inputs[1])
            nt.links.new(mix_red.outputs[0], p_bsdf.inputs['Base Color'])


def seat_nails_cleanly(ob, q_rest, parts, S, size):
    """Ensure every nail plate's distal free edge (v >= 0.55) sits 100% cleanly proud of
    HAND_Operator skin with zero clipping/pink notching,
    while keeping proximal nail roots and lateral walls snugly seated in the nail folds.
    """
    q_out = q_rest.copy()
    me_s = ob.data
    me_s.calc_loop_triangles()
    tris = np.empty((len(me_s.loop_triangles), 3), dtype=np.int32)
    me_s.loop_triangles.foreach_get('vertices', tris.ravel())
    n_half = hand.NAIL_U * hand.NAIL_V
    u_n = np.tile(np.linspace(-1.0, 1.0, hand.NAIL_U), hand.NAIL_V)
    v_n = np.repeat(np.linspace(0.0, 1.0, hand.NAIL_V), hand.NAIL_U)

    for i, name in enumerate(hand.DIGITS):
        nail = bpy.data.objects.get('HAND_' + name + ' nail')
        if not nail or nail.type != 'MESH':
            continue
        me_n = nail.data
        pts = get_co_mm(me_n.vertices)
        if len(pts) != 2 * n_half:
            continue
        # Smooth out region_hand.py's 0.40 mm jagged wave along the distal nail free edge (v >= 0.75)
        if i in (0, 4):
            t_grid = pts[:n_half].reshape(hand.NAIL_V, hand.NAIL_U, 3)
            b_grid = pts[n_half:].reshape(hand.NAIL_V, hand.NAIL_U, 3)
            w_sm = ss((np.linspace(0.0, 1.0, hand.NAIL_V) - 0.72) / 0.14)[:, None, None]
            for _ in range(14):
                avg_t = 0.25 * t_grid[:, :-2] + 0.5 * t_grid[:, 1:-1] + 0.25 * t_grid[:, 2:]
                avg_b = 0.25 * b_grid[:, :-2] + 0.5 * b_grid[:, 1:-1] + 0.25 * b_grid[:, 2:]
                t_grid[:, 1:-1] = t_grid[:, 1:-1] + w_sm * (avg_t - t_grid[:, 1:-1])
                b_grid[:, 1:-1] = b_grid[:, 1:-1] + w_sm * (avg_b - b_grid[:, 1:-1])
            pts[:n_half] = t_grid.reshape(-1, 3)
            pts[n_half:] = b_grid.reshape(-1, 3)

        top = pts[:n_half]
        bot = pts[n_half:]
        # Exact outward plate normal per (u, v) station
        n_plate = unit(top - bot)
        # Smoothly lift the distal half & free lip proud of the fingertip hyponychium
        # (zero lift at cuticle root v<0.22 so proximal matrix stays 100% tucked under cuticle)
        lift_mm = (0.48 if i == 4 else 0.24) / size
        w_lift = ss((v_n - 0.24) / 0.54) * (1.0 - 0.15 * ss((np.abs(u_n) - 0.85) / 0.15))
        delta_n = (w_lift * lift_mm)[:, None] * n_plate
        pts[:n_half] = top + delta_n
        pts[n_half:] = bot + delta_n

        # Also recess any skin vertices on this digit's hyponychium (S > 2.7) that still intrude
        # into or touch the distal underside (v >= 0.72) so 0 pink triangles poke through the free edge
        if i in (0, 4):
            dist_bot = pts[n_half:][v_n >= 0.70]
            dist_nrm = n_plate[v_n >= 0.70]
            part = parts[i]
            dv = q_out[part].reshape(N_DIGIT, WIDTH[i], 3)
            # Only inspect distal rows near nail tip (S > 2.65)
            rows_d = np.flatnonzero(S > 2.65)
            for r in rows_d:
                row_pts = dv[r]
                # Vectorized distance from each vertex in row to distal underside nail points
                diff = row_pts[:, None, :] - dist_bot[None, :, :]
                d2 = np.sum(diff * diff, axis=2)
                near_j = np.argmin(d2, axis=1)
                d_min = np.sqrt(d2[np.arange(len(row_pts)), near_j])
                # Signed height of skin vertex above bottom of nail along outward plate normal
                sd_above = np.sum(diff[np.arange(len(row_pts)), near_j] * dist_nrm[near_j], axis=1)
                # If skin vertex is horizontally close (<1.6mm local) and above bottom face - 0.14mm, depress gently
                hit_m = (d_min < 2.2) & (sd_above > -0.18)
                if np.any(hit_m):
                    push = (sd_above[hit_m] + 0.22) * ss((2.2 - d_min[hit_m]) / 0.9)
                    dv[r, hit_m] -= push[:, None] * dist_nrm[near_j[hit_m]]
            q_out[part] = dv.reshape(-1, 3)

        set_co_mm(me_n.vertices, pts)
        me_n.attributes['HAND_Dermis'].data.foreach_set('vector', pts.astype(np.float32).ravel())
        me_n.update()
    return q_out


def rebuild_hair_distribution(ob, hair, q_rest, size):
    """Soften scratchy thumb-MCP hairs and enrich natural forearm vellus hair,
    returning clean strand structure on the rest surface.
    """
    # Step 1: Parse existing strands in hair (already mapped to q_rest in local mm)
    me_h = hair.data
    hq = get_co_mm(me_h.vertices)
    e = np.empty((len(me_h.edges), 2), dtype=np.int32)
    me_h.edges.foreach_get('vertices', e.ravel())
    lo, hi = np.sort(e, axis=1).T
    last = np.zeros(len(hq), dtype=np.int32)
    np.maximum.at(last, lo, hi)
    starts = np.r_[0, np.flatnonzero(np.maximum.accumulate(last)[:-1] == np.arange(len(hq) - 1)) + 1]
    sizes_s = np.diff(np.r_[starts, len(hq)])
    roots = (hq[starts] + hq[starts + 1] + hq[starts + 2]) / 3.0

    # Soften overly thick dark scratch-like hairs over thumb MCP / distal dorsum (x_station > -58 mm)
    roots_st = roots * size
    for s_idx, (st_v, sz) in enumerate(zip(starts, sizes_s)):
        if roots_st[s_idx, 0] > -58.0:
            # Make thumb/knuckle hairs much finer, shorter, and hugging closer to skin
            strand_pts = hq[st_v:st_v + sz]
            r0 = roots[s_idx]
            # Shrink length by 0.55 and width/offset by 0.55
            hq[st_v:st_v + sz] = r0 + (strand_pts - r0) * 0.52

    # Step 2: Add ~750 fine natural forearm vellus hairs (especially across visible dorsal forearm)
    me_s = ob.data
    # Temporarily compute polygon centers & normals on q_rest
    polys = me_s.polygons
    n_poly = len(polys)
    U_vec = np.array(hand.U, dtype=np.float64)
    N_vec = np.array(hand.N, dtype=np.float64)
    B_vec = np.array(hand.B, dtype=np.float64)

    # Collect forearm dorsal/radial polygons in wrist tube (verts < WRIST_ROWS*QS) + proximal dorsum
    wrist_n = hand.WRIST_ROWS * hand.QS
    candidates = []
    for p in polys:
        vs = p.vertices
        if len(vs) != 4:
            continue
        p0, p1, p2, p3 = q_rest[vs[0]], q_rest[vs[1]], q_rest[vs[2]], q_rest[vs[3]]
        ctr = 0.25 * (p0 + p1 + p2 + p3)
        ctr_st = ctr * size
        # Visible forearm zone (between cuff and wrist/proximal dorsum): x_st in [-190, -72]
        if -192.0 < ctr_st[0] < -72.0:
            nrm = np.cross(p2 - p0, p3 - p1)
            nl = np.linalg.norm(nrm)
            if nl < 1e-6:
                continue
            nrm /= nl
            # Exclude directly under the watch strap band
            W_local = (np.array(hand.W, dtype=np.float64) * size + (9.0 * PALM[:, 0])) / size
            h_arm = (ctr - W_local) @ U_vec
            if abs(h_arm) < 10.5:
                continue
            # Prefer dorsal & radial/ulnar silhouette-catching surfaces visible to camera
            if nrm @ N_vec > -0.25:
                candidates.append((vs[0], vs[1], vs[2], vs[3], nrm))

    rng = random.Random(11073)
    new_verts = []
    new_faces = []
    new_mats = []
    base_v = len(hq)
    n_add = min(820, max(1, len(candidates)))
    for _ in range(n_add):
        v0, v1, v2, v3, normal = rng.choice(candidates)
        u_r, v_r = rng.random(), rng.random()
        p0, p1, p2, p3 = q_rest[v0], q_rest[v1], q_rest[v2], q_rest[v3]
        ctr = (1.0 - v_r) * ((1.0 - u_r) * p0 + u_r * p1) + v_r * ((1.0 - u_r) * p3 + u_r * p2)
        ctr = ctr - normal * 0.14
        # Swept distally & slightly ulnarly like real forearm hair
        phi = rng.gauss(-0.24 + 0.18 * math.sin(0.08 * ctr[0]), 0.34)
        chord = U_vec * math.cos(phi) + B_vec * math.sin(phi)
        side = np.cross(normal, chord)
        sl = np.linalg.norm(side)
        if sl < 1e-6:
            continue
        side /= sl
        axis = np.cross(side, normal)
        span = rng.uniform(6.2, 13.5)
        # Let dorsal silhouette forearm hairs lift slightly more so grazing key light catches them cleanly
        silhouette_catch = (normal @ B_vec > 0.45) or (normal @ N_vec > 0.65)
        above = rng.uniform(0.14, 0.28 if silhouette_catch else 0.22) * span
        kink = rng.uniform(-0.18, 0.18) * span
        width = rng.uniform(0.036, 0.068) if silhouette_catch else rng.uniform(0.026, 0.048)
        curl = rng.uniform(-0.16, 0.44)
        blond = int(rng.random() < (0.58 if silhouette_catch else 0.35))
        samples = (0.0, 0.20, 0.45, 0.72, 1.0)
        st_idx = base_v + len(new_verts)
        for t in samples:
            c = (ctr
                 + axis * (span * t)
                 + side * (kink * math.sin(math.pi * t) + 0.10 * math.sin(6.0 * t))
                 + normal * (above * (math.sin(math.pi * t * 0.86) + curl * t)))
            for j in range(3):
                ang = math.tau * j / 3.0
                r = width * (1.0 - 0.88 * t * t)
                new_verts.append(c + r * (normal * math.cos(ang) + side * math.sin(ang)))
        for row in range(len(samples) - 1):
            for j in range(3):
                jn = (j + 1) % 3
                a0 = st_idx + row * 3 + j
                a1 = st_idx + row * 3 + jn
                b1 = st_idx + (row + 1) * 3 + jn
                b0 = st_idx + (row + 1) * 3 + j
                new_faces.append((a0, b0, b1, a1))
                new_mats.append(blond)

    hair.shape_key_clear()
    old_faces = [tuple(p.vertices) for p in me_h.polygons]
    old_mats = np.empty(len(me_h.polygons), dtype=np.int32)
    me_h.polygons.foreach_get('material_index', old_mats)
    # Soften thumb-area hair material to paler vellus
    all_verts = np.vstack([hq, np.asarray(new_verts, dtype=np.float64)]) if new_verts else hq
    all_faces = old_faces + new_faces
    all_mat_idx = np.concatenate([old_mats, np.asarray(new_mats, dtype=np.int32)]) if new_mats else old_mats

    # Build fresh mesh data retaining materials
    mats_saved = list(me_h.materials)
    new_me = bpy.data.meshes.new(me_h.name + '_bound')
    new_me.from_pydata((all_verts * 0.001).tolist(), [], all_faces)
    for mat in mats_saved:
        new_me.materials.append(mat)
    new_me.polygons.foreach_set('use_smooth', np.ones(len(all_faces), dtype=np.bool_))
    new_me.polygons.foreach_set('material_index', all_mat_idx)
    hair.data = new_me
    bpy.data.meshes.remove(me_h)
    # Slightly boost specular catchlight on Pale hairs so backlit forearm hairs gleam delicately
    pale_h = bpy.data.materials.get('HAND_Pale hairs')
    if pale_h and pale_h.use_nodes:
        pb = pale_h.node_tree.nodes.get('Principled BSDF')
        if pb:
            pb.inputs['Roughness'].default_value = 0.34
            pb.inputs['Specular IOR Level'].default_value = 0.58
    return all_verts


# ---------------------------------------------------------------------------
# 2. Exact Closed-Loop Articulated Kinematic Solver (Frames -2..149)
# ---------------------------------------------------------------------------

def _seeded_lowfreq_noise(frames, seed=1173):
    """Band-limited, non-periodic physiological motor-unit micro-correction curve.
    Zero sinusoidal repetition; smooth cubic Hermite interpolation through random knots
    spaced unevenly every 5..9 frames.
    """
    rng = np.random.default_rng(seed)
    knots_x = [-12.0]
    x = -12.0
    while x < 165.0:
        x += float(rng.uniform(5.2, 8.8))
        knots_x.append(x)
    knots_x = np.array(knots_x)
    knots_y = rng.normal(0.0, 1.0, len(knots_x))
    knots_y = np.clip(knots_y, -1.8, 1.8)
    # Catmull-Rom evaluation at frames
    out = np.zeros(len(frames), dtype=np.float64)
    for fi, f in enumerate(frames):
        k = int(np.searchsorted(knots_x, f) - 1)
        k = max(1, min(len(knots_x) - 3, k))
        u = (f - knots_x[k]) / max(knots_x[k + 1] - knots_x[k], 1e-6)
        p0, p1, p2, p3 = knots_y[k - 1], knots_y[k], knots_y[k + 1], knots_y[k + 2]
        out[fi] = p1 + 0.5 * u * (
            (p2 - p0) + u * (2 * p0 - 5 * p1 + 4 * p2 - p3 + u * (-p0 + 3 * p1 - 3 * p2 + p3))
        )
    return out


def _solve_2link_ik(root, target, L1, L2, pole_hint):
    """Exact rigid 2-link analytical IK: ||mid - root|| == L1, ||target - mid|| == L2."""
    d_vec = target - root
    d = float(np.linalg.norm(d_vec))
    d_max = (L1 + L2) * 0.9992
    d_min = abs(L1 - L2) * 1.008
    if d > d_max:
        target = root + d_vec * (d_max / d)
        d = d_max
    elif d < d_min:
        target = root + d_vec * (d_min / max(d, 1e-9))
        d = d_min
    u = (target - root) / d
    cos_a = float(np.clip((L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d), -1.0, 1.0))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    p = pole_hint - u * float(pole_hint @ u)
    pn = float(np.linalg.norm(p))
    if pn < 1e-8:
        p = np.cross(u, np.array([0.0, 1.0, 0.0]))
        pn = float(np.linalg.norm(p))
    p = p / pn
    mid = root + L1 * (cos_a * u + sin_a * p)
    return mid, target


def _frame_from_dir(axis_y, up_hint):
    """Build orthonormal right-handed 3x3 matrix whose column 1 (+Y) is axis_y (bone axis)."""
    y = unit(axis_y)
    z = up_hint - y * float(up_hint @ y)
    zn = float(np.linalg.norm(z))
    if zn < 1e-8:
        z = np.cross(y, np.array([1.0, 0.0, 0.0]))
        zn = float(np.linalg.norm(z))
    z = z / zn
    x = np.cross(y, z)
    return np.column_stack([x, y, z])


def compute_biomech_solution(sc, turn_fc, rest_joints_st, contact_pts_st, size):
    """Solve full articulated skeletal kinematics and force curves in Station mm.

    rest_joints_st: (5, 5, 3) joint centers in Station mm at rest pose
      order: [Index, Long, Ring, Little, Thumb]
      for fingers: [MCP, PIP, DIP, Pad, Tip]
      for thumb:   [CMC, MCP, IP,  Pad, Tip]
    contact_pts_st: dict {0: idx_contact_st, 4: thm_contact_st} exact knurl-touching centroids at rest.
    """
    frames = np.arange(sc.frame_start - 3, sc.frame_end + 5, dtype=np.int32)
    nf = len(frames)

    U = unit(np.array(hand.U, dtype=np.float64))
    N = unit(np.array(hand.N, dtype=np.float64))
    B = unit(np.cross(N, U))
    Y_DIAL = np.array([0.0, 1.0, 0.0], dtype=np.float64)

    # Exact wrist/watch/elbow landmarks in Station mm (matching S1_Reach scale & HEEL)
    HEEL_ST = 9.0 * PALM[:, 0]
    W_wrist = np.array(hand.W, dtype=np.float64) * size + HEEL_ST
    W_watch = np.array(hand.WATCH, dtype=np.float64) * size + HEEL_ST
    # Radiocarpal joint pivot sits ~16 mm distal of watch band center along U
    W_joint = W_wrist + 16.0 * U
    # Elbow pivot sits ~235 mm proximal of wrist along -U
    E_elbow = W_wrist - 235.0 * U

    # Evaluate exact dial rotation curve (radians, CCW is negative around +Y)
    dial_rad = np.array([float(turn_fc.evaluate(int(f))) for f in frames], dtype=np.float64)
    # Reference angle at f=1 so rest pose corresponds cleanly to f=1
    f1_idx = int(np.where(frames == 1)[0][0])
    dial_rel = dial_rad - dial_rad[f1_idx]  # 0 at f1, ~ -0.2674 rad (-15.32 deg) at f82
    peak_turn = max(abs(dial_rel.min()), 1e-5)
    p_dial = np.clip(-dial_rel / peak_turn, -0.05, 1.05)  # 0 at f1 -> 1.0 at f82 -> ~0.97 at f105

    # Dial angular speed (positive during CCW push)
    v_dial = np.gradient(p_dial)

    # --- Force & Preload Timing Curves (Smooth living build f001->f028->f082 -> poised ease f115->f145) ---
    ff = frames.astype(np.float64)
    load_knots_f = np.array([-4.0, 1.0, 12.0, 28.0, 49.0, 63.0, 81.5, 92.0, 115.0, 135.0, 152.0])
    load_knots_v = np.array([ 0.0, 0.0, 0.14, 0.36, 0.72, 0.65, 1.00, 0.52,  0.14,  0.09,  0.06])
    F_pinch = np.interp(ff, load_knots_f, load_knots_v)
    F_pinch = np.convolve(np.pad(F_pinch, 2, mode='edge'), [0.0625, 0.25, 0.375, 0.25, 0.0625], mode='valid')
    F_pinch = np.clip(F_pinch, 0.0, 1.0)

    # 2. Proximal Wrist Drive p_wrist(f):
    #    - Clear living anticipation/preload across f003..f028 (~2.7 mm wrist drop + radial set before breakaway)
    #    - Peaks at f81.5..f82 with strong forearm-wrist torque
    #    - Visibly exhales & recovers across f84..f115..f145 (continuing alive past f130 -> f145)
    dial_lead = np.array([float(turn_fc.evaluate(float(f) + 2.5)) for f in frames]) - dial_rad[f1_idx]
    p_lead = np.clip(-dial_lead / peak_turn, -0.05, 1.05)
    lead_gate = smoother((ff - 10.0) / 10.0) * (1.0 - smoother((ff - 85.0) / 12.0))
    preload_push = 0.13 * smoother((ff - 3.0) / 23.0) * (1.0 - smoother((ff - 38.0) / 20.0))
    rebound = 0.020 * bell((ff - 81.5) / 3.0) - 0.024 * bell((ff - 86.0) / 3.8)
    drift_w = smoother((ff - 106.0) / 16.0) * np.clip((ff - 106.0) / 42.0, 0.0, 1.35)
    post_relax = -0.20 * smoother((ff - 84.0) / 26.0) - 0.25 * drift_w
    p_wrist = p_dial + (p_lead - p_dial) * (0.72 * lead_gate) + preload_push + rebound + post_relax
    p_wrist -= p_wrist[f1_idx] * (1.0 - smoother((ff - 1.0) / 10.0))

    p_cuff = np.interp(ff - 1.5, ff, p_wrist)

    # 3. Tangential Bone-over-Pulp Shear (mm):
    #    Driven by torque difference (p_wrist - p_dial) + active velocity resistance
    #    Moves the distal phalanx bone 1.1-1.5 mm tangentially over the seated non-sliding pad
    torque_diff = (p_wrist - p_dial)
    shear_norm = np.clip(
        2.4 * torque_diff + 18.0 * np.maximum(v_dial, 0.0) * 0.35 + 0.32 * F_pinch * lead_gate,
        -0.35, 1.0,
    )
    # Smooth shear slightly (3-tap binomial) to eliminate any finite-diff noise
    shear_norm = np.convolve(np.pad(shear_norm, 2, mode='edge'), [0.1, 0.2, 0.4, 0.2, 0.1], mode='valid')

    # 4. Physiological load-modulated neuromuscular micro-corrections (NO 2-sine quiver)
    n_wr_rad = _seeded_lowfreq_noise(frames, seed=1101)
    n_wr_ext = _seeded_lowfreq_noise(frames, seed=1102)
    n_free = [_seeded_lowfreq_noise(frames, seed=1110 + k) for k in range(3)]
    micro_amp = np.power(np.clip(F_pinch - 0.12, 0.0, 1.0), 1.35)

    # --- Rest Bone Geometry & Lengths (100% invariant targets!) ---
    # Forearm segments along U: Prox (E_elbow -> h=-78), Mid (h=-78 -> h=-36), Dist (h=-36 -> W_joint)
    P_fmid = W_wrist - 78.0 * U
    P_fdist = W_wrist - 36.0 * U

    # Extract exact digit rest joints (Station mm)
    idx0 = rest_joints_st[0].copy()  # MCP, PIP, DIP, Pad, Tip
    thm0 = rest_joints_st[4].copy()  # CMC, MCP, IP,  Pad, Tip
    free0 = [rest_joints_st[i].copy() for i in (1, 2, 3)]  # Long, Ring, Little

    L_idx = np.linalg.norm(np.diff(idx0[:4], axis=0), axis=1)  # L_prox, L_mid, L_dist(DIP->Pad)
    L_thm = np.linalg.norm(np.diff(thm0[:4], axis=0), axis=1)  # L_mc, L_prox, L_dist(IP->Pad)
    L_free = [np.linalg.norm(np.diff(f[:4], axis=0), axis=1) for f in free0]

    # Rest poles (dorsal bend plane hints for 2-link IK)
    def _pole(pts3):
        ch = pts3[2] - pts3[0]
        cu = unit(ch)
        p = (pts3[1] - pts3[0]) - cu * float((pts3[1] - pts3[0]) @ cu)
        return unit(p)

    idx_pole0 = _pole(idx0[:3])
    thm_pole0 = _pole(thm0[:3])
    p_cnt_i0 = contact_pts_st[0].copy()
    p_cnt_t0 = contact_pts_st[4].copy()

    # Rest local bone frames (column 1 = bone direction, column 2 = dorsal normal hint)
    # Build consistent rest matrices M0[bone] = (head_st, tail_st, R0_3x3)
    def _digit_hinges(pts):
        a = unit(pts[1] - pts[0])
        b = unit(pts[2] - pts[1])
        c = unit(pts[3] - pts[2])
        h1 = unit(np.cross(a, b))
        h2 = unit(np.cross(b, c)) if np.linalg.norm(np.cross(b, c)) > 1e-3 else h1
        return h1, h2

    # Compute anatomical flexion hinges for each free finger (MCP, PIP, DIP)
    free_hinges = []
    for i_f, pts in enumerate(free0):
        h_pip, h_dip = _digit_hinges(pts)
        # Ensure hinge curls toward palm (positive rotation curls finger inward toward +Y/palm)
        # Check cross(h_pip, b) points roughly along c - b
        b = unit(pts[2] - pts[1])
        c = unit(pts[3] - pts[2])
        if np.dot(np.cross(h_pip, b), c) < 0:
            h_pip = -h_pip
        if np.dot(np.cross(h_dip, b), c) < 0:
            h_dip = -h_dip
        free_hinges.append((h_pip, h_dip))

    # Ulnar metacarpal CMC pivots (4th and 5th metacarpal bases in distal carpus)
    cmc4_0 = W_joint + 0.38 * (free0[1][0] - W_joint)
    cmc5_0 = W_joint + 0.35 * (free0[2][0] - W_joint)
    # Arch cupping axis (runs roughly longitudinally along palm U so cupping curls ulnar knuckles palmarly)
    arch_axis0 = unit(U + 0.15 * B)

    # Rest bone definitions: name -> (head, tail, R_rest)
    rest_bones = {}
    def _reg_bone(name, head, tail, up_hint):
        rest_bones[name] = (head.copy(), tail.copy(), _frame_from_dir(tail - head, up_hint))

    _reg_bone('Forearm_Prox', E_elbow, P_fmid, N)
    _reg_bone('Forearm_Mid',  P_fmid, P_fdist, N)
    _reg_bone('Forearm_Dist', P_fdist, W_joint, N)
    _reg_bone('Wrist_Carpus', W_joint, 0.5 * (idx0[0] + free0[0][0]), N)
    _reg_bone('Carpal_Ring',  cmc4_0, free0[1][0], N)
    _reg_bone('Carpal_Little', cmc5_0, free0[2][0], N)

    # Thumb & Index & Free fingers
    digit_rest_pts = [idx0, free0[0], free0[1], free0[2], thm0]
    digit_up_hints = [idx_pole0, free_hinges[0][0], free_hinges[1][0], free_hinges[2][0], thm_pole0]
    bone_names_digit = [
        ('Index_Prox', 'Index_Mid', 'Index_Dist'),
        ('Long_Prox', 'Long_Mid', 'Long_Dist'),
        ('Ring_Prox', 'Ring_Mid', 'Ring_Dist'),
        ('Little_Prox', 'Little_Mid', 'Little_Dist'),
        ('Thumb_MC', 'Thumb_Prox', 'Thumb_Dist'),
    ]
    for d_i in range(5):
        pts = digit_rest_pts[d_i]
        # For fingers use cross(seg, hinge) as dorsal up hint; for thumb use pole
        if d_i in (0, 4):
            up_h = idx_pole0 if d_i == 0 else thm_pole0
        else:
            h_pip = free_hinges[d_i - 1][0]
            up_h = unit(np.cross(pts[1] - pts[0], h_pip))
            if up_h @ N < 0:
                up_h = -up_h
        for seg in range(3):
            p_h = pts[seg]
            p_t = pts[seg + 1] if seg < 2 else pts[4]  # extend distal bone to tip for clean visuals
            _reg_bone(bone_names_digit[d_i][seg], p_h, p_t, up_h)

    # --- Per-Frame Articulated Solve ---
    # Store world (Station mm) rigid transform (pos, R_3x3) for every bone per frame
    bone_names = list(rest_bones.keys())
    bone_world = {bn: (np.zeros((nf, 3)), np.zeros((nf, 3, 3))) for bn in bone_names}

    # Watch & cuff per-frame world poses
    watch_pos = np.zeros((nf, 3))
    watch_R = np.zeros((nf, 3, 3))
    cuff_elbow_shift = np.zeros((nf, 3))
    cuff_delta_R = np.zeros((nf, 3, 3))

    # Diagnostics
    wrist_rad_deg = np.zeros(nf)
    watch_pron_deg = np.zeros(nf)

    # Staggered free-finger release curves (little -> +3.5f ring -> +3.5f middle)
    # Includes slight organic overshoot around f110-114 + steady living drift f115..f145+
    def _free_release(f_arr, start_f, dur_f, lag_j, drift_amp):
        t = f_arr - (start_f + lag_j)
        base_rel = smoother(t / dur_f)
        # Subtle organic 4.5% overshoot peaking right at release completion (doesn't cancel f115->135 drift)
        overshoot = 0.045 * bell((f_arr - (start_f + dur_f - 1.5 + lag_j * 0.4)) / 3.8)
        # Steady C2-ramped postural drift across f115..f152 (never plateaus before f145)
        t_dr = f_arr - (108.0 + lag_j * 0.7)
        drift = drift_amp * smoother(t_dr / 13.0) * np.clip(t_dr / 40.0, 0.0, 1.35)
        return base_rel + overshoot + drift

    # Pre-compute raw individual release drivers (for juncturae coupling)
    # Little starts f91, Ring starts f94, Middle starts f96.5 -> graceful curved cascade, still alive past f145
    rel_raw = {}
    for d_k, (sf, dur, d_amp) in enumerate([
        (96.5, 18.0, 0.200),  # Long (Middle): poised resting curl + gentle living settle f115->145
        (94.0, 18.0, 0.220),  # Ring:          intermediate (+2.5f)
        (91.0, 17.5, 0.240),  # Little:        starts first (f91)
    ]):
        rel_raw[d_k] = [_free_release(ff, sf, dur, lag, d_amp) for lag in (0.0, 2.0, 3.8)]

    # Apply anatomical juncturae tendinum inter-tendon coupling:
    rel_coupled = {}
    for j in range(3):
        r_long = 0.88 * rel_raw[0][j] + 0.12 * rel_raw[1][j]
        r_ring = 0.76 * rel_raw[1][j] + 0.16 * rel_raw[2][j] + 0.08 * rel_raw[0][j]
        r_litt = 0.94 * rel_raw[2][j] + 0.06 * rel_raw[1][j]
        rel_coupled[(0, j)] = r_long
        rel_coupled[(1, j)] = r_ring
        rel_coupled[(2, j)] = r_litt

    # Co-contraction tuck begins early in preload (f06..f28) so f001->f028 reads unmistakably alive
    tuck_load = (
        0.58 * smoother((ff - 6.0) / 20.0)
        + 0.42 * bell((ff - 48.0) / 14.0)
        + 0.46 * bell((ff - 79.0) / 11.0)
    ) * (1.0 - smoother((ff - 84.0) / 9.0))
    tuck_load = np.clip(tuck_load, 0.0, 1.0)

    for fi in range(nf):
        pw = float(p_wrist[fi])
        pd = float(p_dial[fi])
        fp = float(F_pinch[fi])
        sh = float(shear_norm[fi])
        ma = float(micro_amp[fi])

        # --- 1. Forearm & Elbow Chain (100% rigid elbow->wrist length!) ---
        # Clearly readable forearm/wrist drop (-14.4 mm at f082) + living early preload (f001->f028)
        # + smooth wrist exhale recovery (f084->f145) with coupled cuff tilt/follow
        post_t_ease = smoother((float(frames[fi]) - 83.0) / 23.0) + 0.50 * float(drift_w[fi])
        relax_back = np.array([-0.35, 0.0, -0.05]) * post_t_ease
        alpha_e = math.radians(3.75 * pw)
        R_elbow = rot_axis(Y_DIAL, alpha_e)
        elbow_shift = np.array([-1.6 * pw, -1.2 * pw, 0.0]) + relax_back

        # Progressive forearm pronation around U_e: -5.2 deg -> net watch ceiling tilt +3.4 deg (<5 deg)
        U_e = R_elbow @ U
        phi_pron = math.radians(-5.2 * pw)
        R_fprox = R_elbow
        R_fmid = rot_axis(U_e, 0.38 * phi_pron) @ R_elbow
        R_fdist = rot_axis(U_e, 1.00 * phi_pron) @ R_elbow

        p_e = E_elbow + elbow_shift
        p_fmid = p_e + R_fprox @ (P_fmid - E_elbow)
        p_fdist = p_fmid + R_fmid @ (P_fdist - P_fmid)
        p_wjoint = p_fdist + R_fdist @ (W_joint - P_fdist)
        p_wwrist = p_fdist + R_fdist @ (W_wrist - P_fdist)

        watch_R[fi] = R_fdist
        watch_pos[fi] = p_wwrist + R_fdist @ (W_watch - W_wrist)
        wN = R_fdist @ N
        watch_pron_deg[fi] = math.degrees(math.atan2(float(wN @ B), float(wN @ N)))

        # Cuff visibly tilts & slides subtly along forearm with 1.5-frame fabric inertia (never separates from arm)
        pc = float(p_cuff[fi])
        alpha_c = math.radians(4.55 * pc)
        phi_c = math.radians(-5.2 * pc)
        U_c = rot_axis(Y_DIAL, alpha_c) @ U
        R_cuff = rot_axis(U_c, 0.42 * phi_c) @ rot_axis(Y_DIAL, alpha_c)
        cuff_delta_R[fi] = R_cuff
        post_c_ease = smoother((float(frames[fi]) - 84.5) / 23.0) + 0.50 * float(np.interp(float(frames[fi]) - 1.5, ff, drift_w))
        cuff_elbow_shift[fi] = (
            np.array([-1.6 * pc, -1.2 * pc, 0.0])
            + np.array([-0.35, 0.0, -0.05]) * post_c_ease
            - (2.8 * pc) * U_c
        )

        # --- 2. Radiocarpal Wrist Joint (PRIMARY CCW ENGINE!) ---
        # Clear radial deviation (+10.5 deg) & wrist extension (-5.8 deg) driving the turn, relaxing visibly f84..f145
        N_d = R_fdist @ N
        B_d = R_fdist @ B
        rad_dev = math.radians(10.5 * pw + 0.16 * ma * float(n_wr_rad[fi]))
        w_ext = math.radians(-5.8 * pw + 0.12 * ma * float(n_wr_ext[fi]))
        R_wrist_local = rot_axis(N_d, rad_dev) @ rot_axis(B_d, w_ext)
        R_palm = R_wrist_local @ R_fdist
        wrist_rad_deg[fi] = math.degrees(rad_dev)

        # --- 3. Mobile Ulnar Metacarpal Arch (4th & 5th CMC) ---
        arch_ax = R_palm @ arch_axis0
        ring_cup = math.radians(2.0 * float(tuck_load[fi]) - 1.4 * float(rel_coupled[(1, 0)][fi]))
        litt_cup = math.radians(4.0 * float(tuck_load[fi]) - 2.6 * float(rel_coupled[(2, 0)][fi]))
        R_cmc4 = rot_axis(arch_ax, ring_cup) @ R_palm
        R_cmc5 = rot_axis(arch_ax, litt_cup) @ R_palm
        p_cmc4 = p_wjoint + R_palm @ (cmc4_0 - W_joint)
        p_cmc5 = p_wjoint + R_palm @ (cmc5_0 - W_joint)

        def _store(name, pos_head, R_delta):
            _, _, R0 = rest_bones[name]
            bone_world[name][0][fi] = pos_head
            bone_world[name][1][fi] = R_delta @ R0

        _store('Forearm_Prox', p_e, R_fprox)
        _store('Forearm_Mid', p_fmid, R_fmid)
        _store('Forearm_Dist', p_fdist, R_fdist)
        _store('Wrist_Carpus', p_wjoint, R_palm)
        _store('Carpal_Ring', p_cmc4, R_cmc4)
        _store('Carpal_Little', p_cmc5, R_cmc5)

        # --- 4. Closed-Loop Rigid-Bone IK for THUMB (CMC -> MCP -> IP -> Pad) ---
        R_dial = rot_axis(Y_DIAL, float(dial_rel[fi]))
        t_cmc = p_wjoint + R_palm @ (thm0[0] - W_joint)
        phi_t_ease = math.radians(6.2 * post_t_ease)
        p_cnt_t = rot_axis(Y_DIAL, float(dial_rel[fi]) + phi_t_ease) @ p_cnt_t0
        t_rad_dir = unit(np.array([p_cnt_t[0], 0.0, p_cnt_t[2]]))
        t_tan_ccw = unit(np.cross(-Y_DIAL, t_rad_dir))

        t_roll_extra = math.radians(13.5 * pd + 0.8 * sh - 4.2 * post_t_ease)
        R_t_dist_world = rot_axis(Y_DIAL, float(dial_rel[fi]) + t_roll_extra)
        rel_roll_t = t_roll_extra - phi_t_ease
        roll_rad_lift = 4.2 * math.sin(max(0.0, rel_roll_t)) - 0.12 * post_t_ease
        bone_shear_t = (0.90 * sh) * t_tan_ccw + (roll_rad_lift - 0.42 * fp) * t_rad_dir
        t_ip_target = p_cnt_t + R_t_dist_world @ (thm0[2] - p_cnt_t0) + bone_shear_t
        t_pad_target = p_cnt_t + R_t_dist_world @ (thm0[3] - p_cnt_t0) + bone_shear_t

        t_pole = R_palm @ thm_pole0
        t_mcp, t_ip = _solve_2link_ik(t_cmc, t_ip_target, L_thm[0], L_thm[1], t_pole)
        t_dist_dir = unit(t_pad_target - t_ip)

        def _store_chain_bone(name, head, tail, up_ref):
            bone_world[name][0][fi] = head
            bone_world[name][1][fi] = _frame_from_dir(tail - head, up_ref)

        t_up0 = R_palm @ rest_bones['Thumb_MC'][2][:, 2]
        t_up1 = R_palm @ rest_bones['Thumb_Prox'][2][:, 2]
        t_up2 = R_t_dist_world @ rest_bones['Thumb_Dist'][2][:, 2]
        _store_chain_bone('Thumb_MC', t_cmc, t_mcp, t_up0)
        _store_chain_bone('Thumb_Prox', t_mcp, t_ip, t_up1)
        _store_chain_bone('Thumb_Dist', t_ip, t_ip + t_dist_dir * L_thm[2], t_up2)

        # --- 5. Closed-Loop Rigid-Bone IK for INDEX (MCP -> PIP -> DIP -> Pad) ---
        # Keep Index PIP poised & visibly flexed (~44-47 deg f082..f145) gripping the lower rim with 0.0 mm valley pen
        # Positive +phi_i_ease around +Y_DIAL at bottom of knob (z<0) moves p_cnt_i toward -X (closer to i_mcp)
        # along the exact R=27.76 mm circular rim, keeping Index_PIP hooked (~45 deg) and Index_DIP <= 38 deg (0 BVH hits)
        i_mcp = p_wjoint + R_palm @ (idx0[0] - W_joint)
        phi_i_ease = math.radians(5.2 * post_t_ease)
        p_cnt_i = rot_axis(Y_DIAL, float(dial_rel[fi]) + phi_i_ease) @ p_cnt_i0
        i_rad_dir = unit(np.array([p_cnt_i[0], 0.0, p_cnt_i[2]]))
        i_tan_ccw = unit(np.cross(-Y_DIAL, i_rad_dir))

        i_roll_extra = math.radians(6.8 * pd + 1.0 * sh + 3.2 * post_t_ease)
        R_i_dist_world = rot_axis(Y_DIAL, float(dial_rel[fi]) + i_roll_extra)
        i_roll_lift = 1.6 * math.sin(max(0.0, i_roll_extra - phi_i_ease))
        bone_shear_i = (0.80 * sh) * i_tan_ccw + (i_roll_lift - 0.44 * fp) * i_rad_dir
        i_dip_target = p_cnt_i + R_i_dist_world @ (idx0[2] - p_cnt_i0) + bone_shear_i
        i_pad_target = p_cnt_i + R_i_dist_world @ (idx0[3] - p_cnt_i0) + bone_shear_i

        i_pole = R_palm @ idx_pole0
        i_pip, i_dip = _solve_2link_ik(i_mcp, i_dip_target, L_idx[0], L_idx[1], i_pole)
        i_dist_dir = unit(i_pad_target - i_dip)

        i_up0 = R_palm @ rest_bones['Index_Prox'][2][:, 2]
        i_up1 = R_palm @ rest_bones['Index_Mid'][2][:, 2]
        i_up2 = R_i_dist_world @ rest_bones['Index_Dist'][2][:, 2]
        _store_chain_bone('Index_Prox', i_mcp, i_pip, i_up0)
        _store_chain_bone('Index_Mid', i_pip, i_dip, i_up1)
        _store_chain_bone('Index_Dist', i_dip, i_dip + i_dist_dir * L_idx[2], i_up2)

        # --- 6. Coupled Free Fingers (Long, Ring, Little) ---
        # Natural human tenodesis curve: fingers gently fan open at MCP while keeping lush resting PIP/DIP curl
        release_deg = [
            (4.2, 2.2, 1.0),   # Long (Middle): stays warmly curved beside poised Index
            (5.4, 2.6, 1.2),   # Ring: intermediate staggered ease with curved cascade
            (6.8, 3.4, 1.6),   # Little: starts first (f91), gentle organic curve
        ]
        tuck_deg = [
            (3.8, 4.8, 2.6),
            (4.4, 5.6, 3.2),
            (5.2, 6.6, 3.8),
        ]
        abduct_deg = (0.0, -0.12, -0.28)

        parent_R_free = [R_palm, R_cmc4, R_cmc5]
        parent_p_free = [p_wjoint, p_cmc4, p_cmc5]
        parent_p0_free = [W_joint, cmc4_0, cmc5_0]

        for k_f in range(3):
            d_i = k_f + 1  # 1=Long, 2=Ring, 3=Little
            pts = free0[k_f]
            R_par = parent_R_free[k_f]
            p_mcp = parent_p_free[k_f] + R_par @ (pts[0] - parent_p0_free[k_f])
            h_pip0, h_dip0 = free_hinges[k_f]

            # Joint flexion deltas (positive = curl deeper, negative = open/release)
            tl = float(tuck_load[fi])
            mic = 0.22 * ma * float(n_free[k_f][fi])
            r0 = float(rel_coupled[(k_f, 0)][fi])
            r1 = float(rel_coupled[(k_f, 1)][fi])
            r2 = float(rel_coupled[(k_f, 2)][fi])

            d_mcp = math.radians(tuck_deg[k_f][0] * tl - release_deg[k_f][0] * r0 + mic)
            d_pip = math.radians(tuck_deg[k_f][1] * tl - release_deg[k_f][1] * r1 + 0.8 * mic)
            d_dip = math.radians(tuck_deg[k_f][2] * tl - release_deg[k_f][2] * r2 + 0.5 * mic)
            d_abd = math.radians(abduct_deg[k_f] * max(0.0, r0))

            # Chain rigid rotations strictly around exact anatomical hinges
            ax_mcp = R_par @ h_pip0
            ax_abd = R_par @ N
            R0 = rot_axis(ax_abd, d_abd) @ rot_axis(ax_mcp, d_mcp) @ R_par
            p_pip = p_mcp + R0 @ (pts[1] - pts[0])

            ax_pip = R0 @ h_pip0
            R1 = rot_axis(ax_pip, d_pip) @ R0
            p_dip = p_pip + R1 @ (pts[2] - pts[1])

            ax_dip = R1 @ h_dip0
            R2 = rot_axis(ax_dip, d_dip) @ R1

            _store(bone_names_digit[d_i][0], p_mcp, R0)
            _store(bone_names_digit[d_i][1], p_pip, R1)
            _store(bone_names_digit[d_i][2], p_dip, R2)

    print(
        f"Biomech solved {nf} frames | wrist_rad=[{wrist_rad_deg.min():+.1f}, {wrist_rad_deg.max():+.1f}]deg | "
        f"watch_dZ={watch_pos[:,2].min()-watch_pos[f1_idx,2]:+.1f}mm | "
        f"watch_pron=[{watch_pron_deg.min():+.2f}, {watch_pron_deg.max():+.2f}]deg"
    )
    return {
        'frames': frames,
        'f1_idx': f1_idx,
        'rest_bones': rest_bones,
        'bone_world': bone_world,
        'watch_pos': watch_pos,
        'watch_R': watch_R,
        'cuff_elbow_shift': cuff_elbow_shift,
        'cuff_delta_R': cuff_delta_R,
        'F_pinch': F_pinch,
        'p_wrist': p_wrist,
        'p_dial': p_dial,
        'shear_norm': shear_norm,
        'tuck_load': tuck_load,
        'rel_coupled': rel_coupled,
        'W_wrist': W_wrist,
        'W_watch': W_watch,
        'W_joint': W_joint,
        'E_elbow': E_elbow,
        'U': U, 'N': N, 'B': B,
    }


# ---------------------------------------------------------------------------
# 3. Native Blender Armature + Dual-Quaternion Skinning + Keyframe Baking
# ---------------------------------------------------------------------------

BONE_PARENTS = {
    'Forearm_Prox': None,
    'Forearm_Mid': 'Forearm_Prox',
    'Forearm_Dist': 'Forearm_Mid',
    'Wrist_Carpus': 'Forearm_Dist',
    'Carpal_Ring': 'Wrist_Carpus',
    'Carpal_Little': 'Wrist_Carpus',
    'Index_Prox': 'Wrist_Carpus',
    'Index_Mid': 'Index_Prox',
    'Index_Dist': 'Index_Mid',
    'Long_Prox': 'Wrist_Carpus',
    'Long_Mid': 'Long_Prox',
    'Long_Dist': 'Long_Mid',
    'Ring_Prox': 'Carpal_Ring',
    'Ring_Mid': 'Ring_Prox',
    'Ring_Dist': 'Ring_Mid',
    'Little_Prox': 'Carpal_Little',
    'Little_Mid': 'Little_Prox',
    'Little_Dist': 'Little_Mid',
    'Thumb_MC': 'Wrist_Carpus',
    'Thumb_Prox': 'Thumb_MC',
    'Thumb_Dist': 'Thumb_Prox',
}


def compute_skin_weights(ob, q_rest, parts, S, kin, size):
    """Compute crisp, smooth, zero-stretch Dual-Quaternion skin weights for HAND_Operator.
    Returns (bone_names, W_matrix [n_verts, n_bones]).
    """
    bone_names = list(BONE_PARENTS.keys())
    b_idx = {n: i for i, n in enumerate(bone_names)}
    nv = len(q_rest)
    nb = len(bone_names)
    W = np.zeros((nv, nb), dtype=np.float64)

    q_st = q_rest * size  # Station mm
    U, N, B = kin['U'], kin['N'], kin['B']
    W_wrist = kin['W_wrist']
    W_joint = kin['W_joint']
    qs = hand.QS
    wrist_n = hand.WRIST_ROWS * qs
    palm_end = nv - OFF[-1]

    # --- 1. Forearm/Wrist tube (verts 0..wrist_n) ---
    # Row 0 is proximal near cuff (~h=-140mm), row 55 is distal wrist (~h=0mm)
    h_arm = (q_st[:wrist_n] - W_wrist) @ U
    # Smoothly split across Forearm_Prox, Forearm_Mid, Forearm_Dist along forearm axis U
    # Prox: h <= -78; Mid: centered at -57; Dist: h >= -28 (watch sits at h=0, fully Dist)
    w_dist = smoother((h_arm + 52.0) / 36.0)
    w_prox = 1.0 - smoother((h_arm + 98.0) / 42.0)
    w_mid = np.clip(1.0 - w_prox - w_dist, 0.0, 1.0)
    W[:wrist_n, b_idx['Forearm_Prox']] = w_prox
    W[:wrist_n, b_idx['Forearm_Mid']] = w_mid
    W[:wrist_n, b_idx['Forearm_Dist']] = w_dist

    # --- 2. Palm / Dorsum / Web (verts wrist_n..palm_end) ---
    p_st = q_st[wrist_n:palm_end]
    h_palm = (p_st - W_joint) @ U  # 0 right at radiocarpal joint (~16mm distal of watch)
    # Smooth radiocarpal transition across h_palm in [-10, +14] mm
    w_carpus = smoother((h_palm + 10.0) / 24.0)
    w_fdist_p = 1.0 - w_carpus

    # Ulnar metacarpal arch weights (Ring & Little metacarpal zones on ulnar palm)
    # Use palm-frame coordinates (x_p distal, v_p radial->ulnar)
    xp, vp, dp = (q_rest[wrist_n:palm_end] @ PALM).T
    # In PALM frame: Index knuckle v ~ +17, Long ~ -2, Ring ~ -19, Little ~ -35, Thumb ~ +48
    distal_palm = smoother((h_palm - 4.0) / 26.0)
    w_c_litt = distal_palm * smoother((-vp - 22.0) / 14.0) * w_carpus
    w_c_ring = distal_palm * bell((vp + 18.0) / 11.0) * (1.0 - w_c_litt) * w_carpus
    # Thumb metacarpal / saddle blend on radial thumb socket margin (soft 0.40 keeps web a lush rounded U-curve at f082)
    w_th_mc = smoother((vp - 34.0) / 18.0) * smoother((xp + 110.0) / 30.0) * smoother((-xp - 48.0) / 28.0) * w_carpus * 0.40

    w_c_rem = np.clip(w_carpus - w_c_litt - w_c_ring - w_th_mc, 0.0, 1.0)
    W[wrist_n:palm_end, b_idx['Forearm_Dist']] = w_fdist_p
    W[wrist_n:palm_end, b_idx['Wrist_Carpus']] = w_c_rem
    W[wrist_n:palm_end, b_idx['Carpal_Ring']] = w_c_ring
    W[wrist_n:palm_end, b_idx['Carpal_Little']] = w_c_litt
    W[wrist_n:palm_end, b_idx['Thumb_MC']] = w_th_mc

    # --- 3. Five Digits (crisp joint blend zones, 100% rigid shafts!) ---
    digit_chains = [
        ('Wrist_Carpus', 'Index_Prox', 'Index_Mid', 'Index_Dist'),
        ('Wrist_Carpus', 'Long_Prox', 'Long_Mid', 'Long_Dist'),
        ('Carpal_Ring',  'Ring_Prox', 'Ring_Mid', 'Ring_Dist'),
        ('Carpal_Little', 'Little_Prox', 'Little_Mid', 'Little_Dist'),
        ('Wrist_Carpus', 'Thumb_MC', 'Thumb_Prox', 'Thumb_Dist'),
    ]
    for i, (b_par, b0, b1, b2) in enumerate(digit_chains):
        part = parts[i]
        m = WIDTH[i]
        if i == 4:
            # Thumb: smooth CMC blend (0..0.40) + rounded MCP & IP transitions (lush rounded U-web at f082, 0 BVH hits)
            t0 = smoother(S / 0.40)
            t1 = smoother((S - 0.72) / 0.56)
            t2 = smoother((S - 1.76) / 0.48)
        else:
            # Fingers: crisp MCP hinge (0..0.24), crisp PIP (0.84..1.16), crisp DIP (1.84..2.16)
            t0 = smoother(S / 0.24)
            t1 = smoother((S - 0.84) / 0.32)
            t2 = smoother((S - 1.84) / 0.32)
        wp = 1.0 - t0
        w0 = t0 * (1.0 - t1)
        w1 = t1 * (1.0 - t2)
        w2 = t2
        W[part, b_idx[b_par]] = np.repeat(wp, m)
        W[part, b_idx[b0]] = np.repeat(w0, m)
        W[part, b_idx[b1]] = np.repeat(w1, m)
        W[part, b_idx[b2]] = np.repeat(w2, m)

    # Normalize cleanly
    W /= np.maximum(W.sum(axis=1, keepdims=True), 1e-9)

    # Gently diffuse weights ONLY inside wrist-palm seam & palm interior
    # Leave digit rings S>=0 crisp (t0=smoother(S/0.24) already transitions C2 smoothly!) -> <0.3% bone drift
    seam_mask = np.zeros(nv, dtype=np.float64)
    seam_mask[wrist_n - 4 * qs:wrist_n + 5 * qs] = 0.70
    seam_mask[wrist_n:palm_end] = np.maximum(seam_mask[wrist_n:palm_end], 0.72)
    W = _smooth_weights(ob.data, W, seam_mask, steps=12)

    return bone_names, W


def build_armature_and_bind(sc, ob, hair, q_rest, hq_rest, parts, S, kin, size):
    """Create native Blender Armature `S3_HandRig` (parented to S1_Grip), assign
    Dual-Quaternion Armature modifiers to HAND_Operator, HAND_Forearm down, and all
    10 nail/cuticle objects, and bake clean per-frame bone keyframes (zero scripts!).
    """
    parent_grip = ob.parent  # S1_Grip (scale 0.785)
    col = ob.users_collection[0]

    # Remove any old rig if re-running
    old = bpy.data.objects.get('S3_HandRig')
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    arm_data = bpy.data.armatures.new('S3_HandRig')
    arm_ob = bpy.data.objects.new('S3_HandRig', arm_data)
    col.objects.link(arm_ob)
    arm_ob.parent = parent_grip
    arm_ob.show_in_front = True

    # Build EditBones in local space of S1_Grip (local_m = Station_mm / size * 0.001)
    scale_to_local_m = 0.001 / size
    rest_bones = kin['rest_bones']
    bone_names = list(BONE_PARENTS.keys())

    # Temporarily activate arm_ob to create EditBones cleanly
    view_layer = sc.view_layers[0]
    prev_active = view_layer.objects.active
    view_layer.objects.active = arm_ob
    bpy.ops.object.mode_set(mode='EDIT')
    ebones = arm_data.edit_bones
    created = {}
    for bn in bone_names:
        head_st, tail_st, R0 = rest_bones[bn]
        eb = ebones.new(bn)
        eb.head = Vector(head_st * scale_to_local_m)
        eb.tail = Vector(tail_st * scale_to_local_m)
        # Align edit-bone roll cleanly to R0[:, 2] (dorsal +Z axis)
        eb.align_roll(Vector(R0[:, 2]))
        eb.use_deform = True
        created[bn] = eb
    for bn in bone_names:
        par = BONE_PARENTS[bn]
        if par:
            created[bn].parent = created[par]
            created[bn].use_connect = False

    # Capture exact Blender rest matrices (4x4 in armature local space) BEFORE leaving Edit Mode
    bpy.ops.object.mode_set(mode='OBJECT')
    rest_mat_bl = {}
    for bn in bone_names:
        rest_mat_bl[bn] = arm_data.bones[bn].matrix_local.copy()

    # Keyframe PoseBones per frame from exact world (Station mm) bone transforms
    frames = kin['frames']
    bone_world = kin['bone_world']
    pbones = arm_ob.pose.bones
    for bn in bone_names:
        pbones[bn].rotation_mode = 'QUATERNION'

    # Precompute exact local rest rotation R_bl0 and rest head for each bone
    # For each bone, desired armature-space 4x4 matrix at frame fi is M_arm(fi):
    #   translation = head_st(fi) * scale_to_local_m
    #   rotation    = R_world(fi) @ R_world_rest.T @ R_bl0
    # Wait: even cleaner! Remember R_world(fi) is the exact frame whose +Y is bone axis and +Z is dorsal
    # Check alignment between rest_bones[bn][2] and arm_data.bones[bn].matrix_local.to_3x3():
    # Let R_align = R0.T @ R_bl0 (captures any tiny roll convention offset so f_rest == exact Identity!).
    R_align = {}
    for bn in bone_names:
        _, _, R0 = rest_bones[bn]
        R_bl0 = np.array(rest_mat_bl[bn].to_3x3(), dtype=np.float64)
        R_align[bn] = R0.T @ R_bl0

    # Track previous quaternion per bone for shortest-arc continuity (essential for subframe motion blur)
    prev_q = {bn: None for bn in bone_names}
    for fi, f in enumerate(frames):
        # Compute armature-space target matrix M_arm[bn] for all bones at frame fi
        M_arm = {}
        for bn in bone_names:
            pos_st = bone_world[bn][0][fi]
            R_w = bone_world[bn][1][fi] @ R_align[bn]
            M = Matrix.Identity(4)
            for r in range(3):
                for c in range(3):
                    M[r][c] = float(R_w[r, c])
                M[r][3] = float(pos_st[r] * scale_to_local_m)
            M_arm[bn] = M

        # Convert M_arm to PoseBone matrix_basis:
        #   If parent is None:  M_arm = rest_mat @ M_basis  => M_basis = rest_mat.inv() @ M_arm
        #   If parent exists:   M_arm = M_arm_par @ (rest_par.inv() @ rest_mat) @ M_basis
        #                       => M_basis = rest_local_rel.inv() @ M_arm_par.inv() @ M_arm
        for bn in bone_names:
            par = BONE_PARENTS[bn]
            if par is None:
                M_basis = rest_mat_bl[bn].inverted() @ M_arm[bn]
            else:
                rel_rest = rest_mat_bl[par].inverted() @ rest_mat_bl[bn]
                M_basis = rel_rest.inverted() @ M_arm[par].inverted() @ M_arm[bn]
            loc, quat, _ = M_basis.decompose()
            if prev_q[bn] is not None and prev_q[bn].dot(quat) < 0.0:
                quat = -quat
            prev_q[bn] = quat.copy()
            pb = pbones[bn]
            pb.location = loc
            pb.rotation_quaternion = quat
            pb.keyframe_insert('location', frame=int(f))
            pb.keyframe_insert('rotation_quaternion', frame=int(f))

    # Set smooth linear/auto-clamped interpolation (per-frame sampled, so AUTO_CLAMPED is C1 smooth for motion blur)
    if arm_ob.animation_data and arm_ob.animation_data.action:
        for fc in base.action_curves(arm_ob.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            fc.update()

    view_layer.objects.active = prev_active

    # --- Assign Vertex Groups & Dual-Quaternion Armature Modifier to HAND_Operator ---
    bone_names_w, W_skin = compute_skin_weights(ob, q_rest, parts, S, kin, size)
    ob.vertex_groups.clear()
    vgs = [ob.vertex_groups.new(name=bn) for bn in bone_names_w]
    for bi, vg in enumerate(vgs):
        col_w = W_skin[:, bi]
        nz = np.flatnonzero(col_w > 1e-4)
        for vi in nz:
            vg.add([int(vi)], float(col_w[vi]), 'REPLACE')

    # Add Armature modifier with Dual-Quaternion (Preserve Volume)
    for mod in list(ob.modifiers):
        if mod.type == 'ARMATURE':
            ob.modifiers.remove(mod)
    amod = ob.modifiers.new(name='S3_HandArmature', type='ARMATURE')
    amod.object = arm_ob
    amod.use_vertex_groups = True
    amod.use_deform_preserve_volume = True

    # --- Bind HAND_Forearm down hairs (exact per-strand root-follicle skin weights!) ---
    me_h = hair.data
    e = np.empty((len(me_h.edges), 2), dtype=np.int32)
    me_h.edges.foreach_get('vertices', e.ravel())
    lo, hi = np.sort(e, axis=1).T
    last = np.zeros(len(hq_rest), dtype=np.int32)
    np.maximum.at(last, lo, hi)
    h_starts = np.r_[0, np.flatnonzero(np.maximum.accumulate(last)[:-1] == np.arange(len(hq_rest) - 1)) + 1]
    h_sizes = np.diff(np.r_[h_starts, len(hq_rest)])
    h_roots = (hq_rest[h_starts] + hq_rest[h_starts + 1] + hq_rest[h_starts + 2]) / 3.0

    # Find exact nearest triangle on q_rest for each hair strand root (barycentric weight interpolation)
    ob.data.calc_loop_triangles()
    tri = np.empty((len(ob.data.loop_triangles), 3), dtype=np.int32)
    ob.data.loop_triangles.foreach_get('vertices', tri.ravel())
    bvh = bvhtree.BVHTree.FromPolygons(q_rest.tolist(), tri.tolist(), all_triangles=True)

    # Store exact barycentric coordinates for hair follicle tracking in correctives too
    hair_tri_idx = np.zeros(len(h_roots), dtype=np.int32)
    hair_bary = np.zeros((len(h_roots), 3), dtype=np.float64)
    hair_w_strand = np.zeros((len(h_roots), len(bone_names_w)), dtype=np.float64)
    for s_i, r_pt in enumerate(h_roots):
        loc, _, f_idx, _ = bvh.find_nearest(Vector(r_pt))
        hair_tri_idx[s_i] = f_idx
        c0, c1, c2 = tri[f_idx]
        p0, p1, p2 = q_rest[c0], q_rest[c1], q_rest[c2]
        v0, v1, v2 = p1 - p0, p2 - p0, np.array(loc) - p0
        d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
        d20, d21 = v2 @ v0, v2 @ v1
        denom = max(d00 * d11 - d01 * d01, 1e-12)
        bv = np.clip((d11 * d20 - d01 * d21) / denom, 0.0, 1.0)
        bw = np.clip((d00 * d21 - d01 * d20) / denom, 0.0, 1.0)
        bu = max(0.0, 1.0 - bv - bw)
        s_b = bu + bv + bw
        bu, bv, bw = bu / s_b, bv / s_b, bw / s_b
        hair_bary[s_i] = (bu, bv, bw)
        hair_w_strand[s_i] = bu * W_skin[c0] + bv * W_skin[c1] + bw * W_skin[c2]

    hair.vertex_groups.clear()
    hvgs = [hair.vertex_groups.new(name=bn) for bn in bone_names_w]
    for bi, vg in enumerate(hvgs):
        for s_i, (st_v, sz) in enumerate(zip(h_starts, h_sizes)):
            wval = float(hair_w_strand[s_i, bi])
            if wval > 1e-4:
                vg.add(list(range(int(st_v), int(st_v + sz))), wval, 'REPLACE')
    for mod in list(hair.modifiers):
        if mod.type == 'ARMATURE':
            hair.modifiers.remove(mod)
    hmod = hair.modifiers.new(name='S3_HandArmature', type='ARMATURE')
    hmod.object = arm_ob
    hmod.use_vertex_groups = True
    hmod.use_deform_preserve_volume = True

    # --- Bind All 10 Nails & Cuticles (100% rigid to distal phalanx bone -> 0.000mm drift!) ---
    distal_bones = ['Index_Dist', 'Long_Dist', 'Ring_Dist', 'Little_Dist', 'Thumb_Dist']
    for i, d_name in enumerate(hand.DIGITS):
        bn = distal_bones[i]
        for suffix in (' nail', ' fold'):
            nob = bpy.data.objects.get('HAND_' + d_name + suffix)
            if not nob or nob.type != 'MESH':
                continue
            nob.shape_key_clear()
            nob.vertex_groups.clear()
            vg = nob.vertex_groups.new(name=bn)
            vg.add(list(range(len(nob.data.vertices))), 1.0, 'REPLACE')
            for mod in list(nob.modifiers):
                if mod.type == 'ARMATURE':
                    nob.modifiers.remove(mod)
            nmod = nob.modifiers.new(name='S3_HandArmature', type='ARMATURE')
            nmod.object = arm_ob
            nmod.use_vertex_groups = True
            nmod.use_deform_preserve_volume = True

    # --- Re-key HAND_Timepiece (Watch + Strap) from exact Forearm_Dist kinematics! ---
    tp = bpy.data.objects.get('HAND_Timepiece')
    if tp:
        tp.animation_data_clear()
        tp.rotation_mode = 'QUATERNION'
        # S1_Reach has location = HEEL*0.001, scale = (size, size, size)
        reach = tp.parent
        reach_loc_st = np.array(reach.location, dtype=np.float64) * 1000.0
        # Rest watch orientation in Station space (matches region_hand.watch())
        R_watch0 = np.array(
            (hand.axes(hand.U, hand.B, hand.N) @ Matrix.Rotation(0.064, 3, 'Z')),
            dtype=np.float64,
        )
        prev_wq = None
        for fi, f in enumerate(frames):
            # Local location inside S1_Reach (in metres)
            pos_local_m = (kin['watch_pos'][fi] - reach_loc_st) / size * 0.001
            R_w = kin['watch_R'][fi] @ R_watch0
            wq = mat_to_quat_bl(R_w)
            if prev_wq is not None and prev_wq.dot(wq) < 0.0:
                wq = -wq
            prev_wq = wq.copy()
            tp.location = Vector(pos_local_m)
            tp.rotation_quaternion = wq
            tp.keyframe_insert('location', frame=int(f))
            tp.keyframe_insert('rotation_quaternion', frame=int(f))
        if tp.animation_data and tp.animation_data.action:
            for fc in base.action_curves(tp.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
                fc.update()

    # --- Exact elbow-pivoted forearm follow on HAND_Elbow (cuff + sleeve!) ---
    # Pivots cleanly around E_elbow in Station space so bare forearm skin never separates from cuff hem
    elbow_ob = bpy.data.objects.get('HAND_Elbow')
    if elbow_ob:
        sc.frame_set(1)
        reach = elbow_ob.parent
        reach_loc_st = np.array(reach.location, dtype=np.float64) * 1000.0
        base_el_loc = np.array(elbow_ob.location, dtype=np.float64)
        O_el0_st = reach_loc_st + base_el_loc * size * 1000.0
        E_elbow = kin['E_elbow']
        elbow_ob.animation_data_clear()
        elbow_ob.rotation_mode = 'QUATERNION'
        prev_eq = None
        for fi, f in enumerate(frames):
            R_c = kin['cuff_delta_R'][fi]
            O_el_new = E_elbow + kin['cuff_elbow_shift'][fi] + R_c @ (O_el0_st - E_elbow)
            loc_local_m = (O_el_new - reach_loc_st) / size * 0.001
            eq = mat_to_quat_bl(R_c)
            if prev_eq is not None and prev_eq.dot(eq) < 0.0:
                eq = -eq
            prev_eq = eq.copy()
            elbow_ob.location = Vector(loc_local_m)
            elbow_ob.rotation_quaternion = eq
            elbow_ob.keyframe_insert('location', frame=int(f))
            elbow_ob.keyframe_insert('rotation_quaternion', frame=int(f))

    return arm_ob, tri, hair_tri_idx, hair_bary, h_starts, h_sizes


# ---------------------------------------------------------------------------
# 4. Live Subcutaneous Anatomy & Tactile Corrective Shape Keys + Shader Sync
# ---------------------------------------------------------------------------

def add_anatomical_correctives(ob, hair, q_rest, hq_rest, parts, S, kin, tri, hair_tri_idx, hair_bary, h_starts, h_sizes, size):
    """Add compact relative corrective shape keys evaluated BEFORE Armature (local rest frame),
    and mirror exact barycentric follicle displacements onto HAND_Forearm down!
    """
    ob.shape_key_clear()
    hair.shape_key_clear()
    ob.shape_key_add(name='Basis', from_mix=False)
    hair.shape_key_add(name='Basis', from_mix=False)

    # Precompute exact barycentric follicle reference frames on q_rest
    corners = tri[hair_tri_idx]  # (n_strands, 3)
    strand_of_vert = np.repeat(np.arange(len(h_starts)), h_sizes)

    def _tri_frame(verts):
        a, b, c = verts[corners].transpose(1, 0, 2)
        orig = hair_bary[:, 0:1] * a + hair_bary[:, 1:2] * b + hair_bary[:, 2:3] * c
        e1 = unit(b - a)
        n = unit(np.cross(e1, c - a))
        return orig, np.stack([e1, np.cross(n, e1), n], axis=1)

    a0, F0 = _tri_frame(q_rest)

    def _add_corrective(name, delta_mm, frames, values):
        if np.max(np.abs(delta_mm)) < 1e-4:
            return
        k_s = ob.shape_key_add(name=name, from_mix=False)
        k_s.slider_min = -1.2
        k_s.slider_max = 1.5
        set_co_mm(k_s.data, q_rest + delta_mm)

        # Mirror exact follicle triangle motion onto hair strands
        a1, F1 = _tri_frame(q_rest + delta_mm)
        rot_strands = np.einsum('ijk,ilk->ijl', F0.transpose(0, 2, 1), F1.transpose(0, 2, 1))
        hq_def = a1[strand_of_vert] + np.einsum('ij,ijk->ik', hq_rest - a0[strand_of_vert], rot_strands[strand_of_vert])
        k_h = hair.shape_key_add(name=name, from_mix=False)
        k_h.slider_min = -1.2
        k_h.slider_max = 1.5
        set_co_mm(k_h.data, hq_def)

        for f, v in zip(frames, values):
            vf = float(v)
            k_s.value = vf
            k_s.keyframe_insert('value', frame=int(f))
            k_h.value = vf
            k_h.keyframe_insert('value', frame=int(f))

    frames = kin['frames']
    F_pinch = kin['F_pinch']
    p_wrist = kin['p_wrist']
    shear = kin['shear_norm']
    # Direct unified load curve: 0 at f001, 0.30 at f028, 0.72 at f049, 1.00 at f082, 0.22 at f115
    load_rel = np.clip(F_pinch, 0.0, 1.0)

    x, v, d = (q_rest @ PALM).T
    wrist_n = hand.WRIST_ROWS * hand.QS
    gate_hand = np.ones(len(q_rest), dtype=np.float64)
    gate_hand[:wrist_n] = 0.0
    for i, part in enumerate(parts):
        gate_hand[part] = np.repeat(ss((1.45 - S) / 0.85) if i == 4 else ss((0.75 - S) / 0.65), WIDTH[i])

    fdi_belly = (
        bell((x + 76.0) / 17.0)
        * bell((v - 29.0) / 11.5)
        * ss((d - 5.0) / 9.0)
        * gate_hand
    )
    # Balanced muscular dome (~2.0 mm Station mm) in the radial web triangle under load (keeps soft U-curve)
    d_fdi = (fdi_belly * 2.50)[:, None] * (np.array([0.14, 0.16, 0.98]) @ PALM.T)
    # Shallow anatomical snuffbox hollow just proximal to thumb CMC (between EPL & EPB tendons at f082)
    snuffbox = (
        bell((x + 104.0) / 10.0)
        * bell((v - 38.0) / 7.5)
        * ss((d - 9.0) / 8.0)
        * gate_hand
    )
    d_snuff = (-snuffbox * 1.15)[:, None] * (np.array([0.0, 0.25, 0.96]) @ PALM.T)

    # Soft broad fleshy web cushion strictly inside the saddle (zero sharp parallel scratch grooves across dorsal MCP)
    web_v = -(x + 63.0) * 0.68 + (v - 34.5) * 0.73
    web_env = bell((x + 63.0) / 13.5) * bell((v - 34.0) / 9.5) * ss((d - 7.0) / 8.0) * ss((44.0 - v) / 6.0) * gate_hand
    soft_cushion = -0.18 * bell(web_v / 4.8) + 0.24 * bell((web_v + 4.5) / 5.2)
    d_web = (web_env * soft_cushion)[:, None] * (np.array([0.15, -0.10, 0.98]) @ PALM.T)
    _add_corrective('Rig_FDI_And_Web', d_fdi + d_snuff + d_web, frames, load_rel)

    # --- 2. Dorsal Extensor Tendons (EDC II-V + EPL Bowstring on Thumb Dorsal Border!) ---
    d_tendon = np.zeros_like(q_rest)
    dorsal_mask = ss((d - 10.0) / 8.5) * gate_hand
    x_span = ss((x + 128.0) / 16.0) * ss((-x - 54.0) / 13.0)
    for v_kn, v_wr, amp_t in ((15.5, 11.0, 1.15), (-1.5, 2.0, 1.25), (-17.5, -5.5, 1.15), (-32.5, -13.0, 0.85)):
        t_along = np.clip((x + 125.0) / 65.0, 0.0, 1.0)
        v_line = v_wr + (v_kn - v_wr) * t_along
        dv = (v - v_line) / 2.6
        cord = amp_t * (bell(dv) - 0.34 * bell((np.abs(dv) - 1.85) / 0.80))
        d_tendon += (cord * x_span * dorsal_mask)[:, None] * (np.array([0.0, 0.0, 1.0]) @ PALM.T)
    # EPL bowstringing clearly along dorsal-ulnar ridge of thumb MC & snuffbox border
    epl_line = 43.0 + 0.24 * (x + 88.0)
    epl_dv = (v - epl_line) / 2.9
    epl_env = ss((x + 126.0) / 16.0) * ss((-x - 50.0) / 14.0) * ss((d - 9.0) / 8.5)
    epl_cord = 1.45 * (bell(epl_dv) - 0.42 * bell((epl_dv + 1.8) / 1.0)) * epl_env
    epl_gate = np.zeros(len(q_rest), dtype=np.float64)
    epl_gate[wrist_n:len(q_rest) - OFF[-1]] = 1.0
    epl_gate[parts[4]] = np.repeat(ss((1.25 - S) / 0.55), 88)
    d_tendon += (epl_cord * epl_gate)[:, None] * (np.array([-0.15, 0.35, 0.92]) @ PALM.T)
    # Smooth anatomical extensor tendon curve (natural resting tone 0.28 at f001, smooth ramp f010->f072,
    # zero abrupt jump between f028 and f049)
    ext_knots_f = np.array([-4.0, 1.0, 14.0, 28.0, 49.0, 68.0, 82.0, 100.0, 115.0, 135.0, 152.0])
    ext_knots_v = np.array([0.28, 0.28, 0.36, 0.52, 0.76, 0.92, 1.00,  0.70,  0.54,  0.46,  0.42])
    ext_val = np.interp(frames.astype(np.float64), ext_knots_f, ext_knots_v)
    ext_val = np.convolve(np.pad(ext_val, 2, mode='edge'), [0.0625, 0.25, 0.375, 0.25, 0.0625], mode='valid')
    _add_corrective('Rig_Extensor_Tendons', d_tendon, frames, ext_val)

    # Thumb compression displaces the visible pad by about 0.85 mm at frame 82
    # and less than 0.25 mm at frame 115. Keep the knurl radius at least 27.32 mm.
    d_pad = np.zeros_like(q_rest)
    q_st = q_rest * size
    # Index pad contact
    part0 = parts[0]
    dv0 = q_st[part0].reshape(N_DIGIT, WIDTH[0], 3)
    rr0 = np.hypot(dv0[:, :, 0], dv0[:, :, 2])
    rad0 = unit(np.stack([dv0[:, :, 0], np.zeros_like(rr0), dv0[:, :, 2]], axis=-1))
    tan0 = unit(np.cross(np.array([0.0, -1.0, 0.0]), rad0))
    dist0 = ss((S[:, None] - 2.32) / 0.40) * ss((3.95 - S[:, None]) / 0.30)
    yon0 = ss((dv0[:, :, 1] + 15.0) / 2.5) * ss((14.0 - dv0[:, :, 1]) / 4.0)
    core0 = dist0 * yon0 * ss((28.6 - rr0) / 0.85)
    rim0 = dist0 * yon0 * bell((rr0 - 29.8) / 2.1)
    yside0 = np.tanh((dv0[:, :, 1] + 8.8) / 2.6)
    sflare0 = np.tanh((S[:, None] - 3.15) / 0.38)
    d_pad[part0] = (
        (core0 * (0.44 / size))[:, :, None] * rad0
        + (rim0 * (1.25 / size) * yside0)[:, :, None] * np.array([0.0, 1.0, 0.0])
        + (rim0 * (0.65 / size) * sflare0)[:, :, None] * tan0
        + (rim0 * (0.48 / size))[:, :, None] * rad0
    ).reshape(-1, 3)

    # Thumb (visible profile bulge ~0.85 mm at f082, <0.10 mm at f115, rmin >= 27.32 mm, strictly volar-gated off nail)
    part4 = parts[4]
    dv4 = q_st[part4].reshape(N_DIGIT, WIDTH[4], 3)
    rr4 = np.hypot(dv4[:, :, 0], dv4[:, :, 2])
    rad4 = unit(np.stack([dv4[:, :, 0], np.zeros_like(rr4), dv4[:, :, 2]], axis=-1))
    tan4 = unit(np.cross(np.array([0.0, -1.0, 0.0]), rad4))
    # Strict volar hemisphere gate so pad-widen never touches or clips the thumbnail / hyponychium
    ang_t4 = (np.arange(WIDTH[4]) / float(WIDTH[4]) - 0.125 + 0.118) * 2.0 * np.pi
    volar_t4 = ss((-np.cos(ang_t4) + 0.12) / 0.42)[None, :]
    # Broad volar distal pad envelope covering the visible front chamfer & side profile
    dist4 = ss((S[:, None] - 2.22) / 0.38) * ss((3.92 - S[:, None]) / 0.28) * volar_t4
    yon4 = ss((dv4[:, :, 1] + 22.0) / 3.2) * ss((14.0 - dv4[:, :, 1]) / 4.0)
    # Contact core keeps rmin cleanly >= 27.32 mm when bone presses -0.42 mm inward
    core4 = dist4 * yon4 * ss((28.55 - rr4) / 0.80)
    # Outer radial & cap-safe gate so pulp widening never dips below 27.32 mm or intersects front cap
    outer_safe = ss((rr4 - 29.2) / 1.2)
    cap_safe = ss((dv4[:, :, 1] + 15.6) / 1.8)
    # Volar soft-pulp rim spanning the widest visible fleshy belly (rr in 29.2..35.0 mm)
    rim4 = dist4 * yon4 * outer_safe * bell((rr4 - 31.4) / 3.2)
    # Proximal & distal profile mushrooming in camera X-Z plane (~0.95 mm outward at f082, <0.08 mm at f115)
    sflare4 = np.tanh((S[:, None] - 3.00) / 0.35)
    # Prominent volar cushion hugging the brass knurl shoulder just behind & ahead of contact (clearly reads f082 vs f115)
    volar_prox = dist4 * cap_safe * outer_safe * bell((rr4 - 31.2) / 2.4) * bell((S[:, None] - 2.60) / 0.44)
    volar_dist = dist4 * cap_safe * outer_safe * bell((rr4 - 31.0) / 2.3) * bell((S[:, None] - 3.44) / 0.38)
    # Lateral widening toward camera (-Y on front face y < -10) and back (+Y)
    yside4 = np.tanh((dv4[:, :, 1] + 9.8) / 2.6)
    d_pad[part4] = (
        (core4 * (0.48 / size))[:, :, None] * rad4
        + (rim4 * (1.75 / size) * yside4)[:, :, None] * np.array([0.0, 1.0, 0.0])
        + (rim4 * (1.85 / size) * sflare4)[:, :, None] * tan4
        + (volar_prox * (-0.70 / size))[:, :, None] * rad4
        + (volar_prox * (-0.95 / size))[:, :, None] * tan4
        + (volar_dist * (-0.55 / size))[:, :, None] * rad4
        + (volar_dist * (+0.85 / size))[:, :, None] * tan4
    ).reshape(-1, 3)
    _add_corrective('Rig_Pad_Compress_Widen', d_pad, frames, load_rel)

    # --- 4. Tangential Pad Shear Counter-Pin (keeps metal-touching skin 0-slip while bone travels ~0.95mm!) ---
    d_shear = np.zeros_like(q_rest)
    for i_dig, s_mm in ((0, 0.80), (4, 0.95)):
        part = parts[i_dig]
        dv_st = q_st[part].reshape(N_DIGIT, WIDTH[i_dig], 3)
        rr = np.hypot(dv_st[:, :, 0], dv_st[:, :, 2])
        rad_dir = unit(np.stack([dv_st[:, :, 0], np.zeros_like(rr), dv_st[:, :, 2]], axis=-1))
        tan_ccw = unit(np.cross(np.array([0.0, -1.0, 0.0]), rad_dir))
        distal_s = ss((S[:, None] - 2.38) / 0.36) * (volar_t4 if i_dig == 4 else 1.0)
        y_on = ss((dv_st[:, :, 1] + 14.5) / 2.2) * ss((14.0 - dv_st[:, :, 1]) / 4.0)
        pin_w = distal_s * y_on * ss((28.5 - rr) / 0.78)
        d_s = (-pin_w * (s_mm / size))[:, :, None] * tan_ccw
        d_shear[part] = d_s.reshape(-1, 3)
    _add_corrective('Rig_Pad_Shear_Pin', d_shear, frames, shear)

    # --- 5. Radial Wrist Skin Bunching as Radial Deviation Closes +9.8 deg ---
    U, N, B = kin['U'], kin['N'], kin['B']
    W_joint = kin['W_joint']
    rel_j = q_st - W_joint
    h_j = rel_j @ U
    b_j = rel_j @ B
    n_j = rel_j @ N
    rad_zone = bell((h_j + 1.0) / 10.5) * ss((b_j - 4.0) / 12.0) * ss((n_j + 6.0) / 14.0)
    wr_fold = (
        0.90 * bell((h_j + 4.2) / 3.8)
        - 0.58 * bell((h_j + 0.0) / 2.8)
        + 0.85 * bell((h_j - 4.0) / 3.6)
    )
    d_wrist_bunch = (rad_zone * (wr_fold / size))[:, None] * (0.55 * B + 0.83 * N)
    _add_corrective('Rig_Wrist_Radial_Bunch', d_wrist_bunch, frames, np.clip(p_wrist, 0.0, 1.15))

    # --- Sync Shader Curves (Capillary Blanching & Dynamic Web Relief!) ---
    for mat_name in ('HAND_Skin', 'HAND_Nail'):
        mat = bpy.data.materials.get(mat_name)
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        for nd in nt.nodes:
            if nd.type == 'VALUE' and nd.label == 'Pad pressure':
                # Clear existing animation on this node if present
                if nt.animation_data and nt.animation_data.action:
                    dp = f'nodes["{nd.name}"].outputs[0].default_value'
                    for fc in list(base.action_curves(nt.animation_data.action)):
                        if fc.data_path == dp:
                            # Remove old keys cleanly
                            while len(fc.keyframe_points) > 0:
                                fc.keyframe_points.remove(fc.keyframe_points[0])
                out_sock = nd.outputs[0]
                for f, fp_val in zip(frames, F_pinch):
                    # Exact 1:1 unified load curve (0 at f001, 0.30 at f028, 0.72 at f049, 1.0 at f082, 0.22 at f115)
                    out_sock.default_value = float(np.clip(fp_val, 0.0, 1.0))
                    out_sock.keyframe_insert(data_path='default_value', frame=int(f) + 1)

    # Keep the skin over the thumb knuckle taut during flexion.
    skin_mat = bpy.data.materials.get('HAND_Skin')
    if skin_mat and skin_mat.use_nodes:
        nt = skin_mat.node_tree
        web_drive = np.clip(0.75 * load_rel + 0.25 * np.clip(kin['p_dial'], 0.0, 1.0) * (1.0 - 0.72 * smoother((frames - 88.0) / 26.0)), 0.0, 1.0)
        for label, rest_v, peak_v, rise, fall, delay in (
            ('Web compression', 0.06, 0.46, 0.36, 0.16, 0),
            ('Web striae',      0.14, 0.34, 0.28, 0.14, 1),
        ):
            nd = next((n for n in nt.nodes if n.type == 'VALUE' and n.label == label), None)
            if not nd:
                continue
            if nt.animation_data and nt.animation_data.action:
                dp = f'nodes["{nd.name}"].outputs[0].default_value'
                for fc in list(base.action_curves(nt.animation_data.action)):
                    if fc.data_path == dp:
                        while len(fc.keyframe_points) > 0:
                            fc.keyframe_points.remove(fc.keyframe_points[0])
            out_sock = nd.outputs[0]
            val = float(web_drive[0])
            for fi, f in enumerate(frames):
                src_i = max(0, fi - delay)
                target_p = float(web_drive[src_i])
                val += (target_p - val) * (rise if target_p > val else fall)
                out_sock.default_value = rest_v + (peak_v - rest_v) * val
                out_sock.keyframe_insert(data_path='default_value', frame=int(f))
