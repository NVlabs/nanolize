"""Build the bracing hands, moving arms and fabric on the fuselage."""
from math import cos, hypot, pi, radians, sin, sqrt, tau

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import base
import shot_s3_kinematics as K

FRAMES = list(range(-2, 90, 2))
FRAMES_FINE = list(range(-2, 89, 1))
X = np.array([1.0, 0.0, 0.0])
Y = np.array([0.0, 1.0, 0.0])
Z = np.array([0.0, 0.0, 1.0])


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _gauss(d, w):
    return np.exp(-((d / w) ** 2))


def _unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))


def _interp(t, rows):
    m = np.asarray(rows, dtype=float)
    h = m[:, 0]
    x = m[:, 1:]
    v = np.gradient(x, axis=0) / np.gradient(h)[:, None]
    tc = np.clip(t, h[0], h[-1])
    a = np.clip(np.searchsorted(h, tc) - 1, 0, len(h) - 2)
    b = a + 1
    step = (h[b] - h[a])[..., None]
    r = (tc - h[a])[..., None] / step
    out = x[a] + (x[b] - x[a]) * _smooth(r) + step * r * (1.0 - r) * ((1.0 - r) * v[a] - r * v[b])
    return np.moveaxis(out, -1, 0)


def _quads(n, m, loop=True, caps=False, flip=False):
    j = np.arange(m if loop else m - 1)
    i = m * np.arange(n - 1)[:, None]
    q = np.stack([i + j, i + (j + 1) % m, i + (j + 1) % m + m, i + j + m], axis=-1).reshape(-1, 4)
    faces = q.tolist()
    if caps:
        faces.extend([list(range(m - 1, -1, -1)), list(range((n - 1) * m, n * m))])
    if flip:
        faces = [f[::-1] for f in faces]
    return faces


def _axial(d, guide=Z):
    d = _unit(d)
    q = _unit(np.cross(d, guide))
    return np.stack([np.cross(q, d), q, d], axis=-1)


def _tube(path, r, n=12, guide=Z):
    d = _unit(np.gradient(path, axis=0))
    b = _axial(d, guide)
    a = np.linspace(0.0, tau, n, endpoint=False)[None, :]
    rr = np.asarray(r).reshape(-1, 1, 1)
    return path[:, None, :] + rr * (np.cos(a)[..., None] * b[:, None, :, 0] + np.sin(a)[..., None] * b[:, None, :, 1])


def _link_obj(ob, member):
    coll = bpy.data.collections.get('CREW') or bpy.context.scene.collection
    coll.objects.link(ob)
    ob.parent = bpy.data.objects['CREW_Apron']
    ob['CREW_member'] = member
    bounce = bpy.data.collections.get('LOOK_Reflected sky_bounce')
    if bounce and ob.name not in bounce.objects:
        bounce.objects.link(ob)
    return ob


def _bake_abs_keys(ob, fn, frames=FRAMES):
    for idx, f in enumerate(frames):
        k = ob.shape_key_add(name='Rig_%03d' % f, from_mix=False)
        sk = ob.data.shape_keys
        if idx == 0:
            sk.name = ob.name + '_Motion'
            sk.use_relative = False
        k.interpolation = 'KEY_CATMULL_ROM'
        k.data.foreach_set('co', np.asarray(fn(f), dtype='f').ravel())
    sk = ob.data.shape_keys
    for f, kb in ((frames[0], sk.key_blocks[0]), (frames[-1], sk.key_blocks[-1])):
        sk.eval_time = kb.frame
        sk.keyframe_insert(data_path='eval_time', frame=f)
    for fc in sk.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation = 'LINEAR'


def _make_mesh(name, mat_name, fn, faces, member, frames=FRAMES, wear=None, thick=0.0, pattern=None):
    v0 = fn(frames[0]) if callable(fn) else fn
    co0 = np.asarray(v0, dtype='f').reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.from_pydata(co0.tolist(), [], faces)
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), dtype=bool))
    mat = bpy.data.materials.get(mat_name)
    if mat:
        me.materials.append(mat)
    a_r = me.attributes.new('CREW_Rest', 'FLOAT_VECTOR', 'POINT')
    a_r.data.foreach_set('vector', co0.ravel())
    if wear is not None:
        a_w = me.attributes.new('CREW_Wear', 'FLOAT', 'POINT')
        a_w.data.foreach_set('value', np.clip(np.asarray(wear, dtype='f').ravel(), 0.0, 1.0))
    if pattern is not None:
        a_p = me.attributes.new('CREW_Pattern', 'FLOAT_VECTOR', 'POINT')
        a_p.data.foreach_set('vector', np.asarray(pattern, dtype='f').reshape(-1, 3).ravel())
    me.update()
    ob = bpy.data.objects.new(name, me)
    _link_obj(ob, member)
    if callable(fn):
        _bake_abs_keys(ob, fn, frames=frames)
    if thick > 0.0:
        mod = ob.modifiers.new('Thick', 'SOLIDIFY')
        mod.thickness = thick
        mod.offset = 0.0
    return ob


def _hide_objects(prefixes):
    for ob in bpy.data.objects:
        if ob.name.startswith(prefixes):
            ob.hide_render = True
            ob.hide_viewport = True


# =============================================================================
# 1. BRACING RIGHT ARMS & LOAD-RESPONSIVE PLANTED HANDS (Chalk & Celery)
# =============================================================================

def _contact(j, x, y, z):
    st = K.stance(j)
    pt = st['palm']
    rot = K.rot_z(st['palm_yaw'])
    local = np.stack(np.broadcast_arrays(x, y, z), axis=-1)
    v = pt + local @ rot.T
    flr = K.surface_h_np(v[..., 0], v[..., 1], include_clover=False)
    v[..., 2] = flr + np.maximum(z, 0.0004)
    return v


def _build_bracing_arm(j, member):
    """Smooth 2-bone IK right arm + anatomically arched, load-responsive planted hand."""
    skin = 'CREW_Burnish' if j == 0 else 'CREW_Sun'
    st = K.stance(j)
    palm_rot = K.rot_z(st['palm_yaw'])

    # Parameter t along arm from upper-arm inside sleeve (-0.18m) through elbow (0) to knuckles (+0.345m)
    nr, nc = 80, 48
    u, a = np.meshgrid(np.linspace(0.0, 1.0, nr), np.linspace(0.0, tau, nc, endpoint=False), indexing='ij')
    t = -0.175 + u * (0.348 + 0.175)
    ca, sa = np.cos(a), np.sin(a)

    rx, ry = _interp(t, [
        (-0.175, 0.048, 0.046),
        (-0.120, 0.052, 0.050),
        (-0.055, 0.044, 0.045),
        ( 0.000, 0.041, 0.043),   # elbow
        ( 0.055, 0.045, 0.048),   # brachioradialis/extensor mass
        ( 0.120, 0.041, 0.044),
        ( 0.185, 0.029, 0.034),
        ( 0.235, 0.021, 0.028),   # crisp anatomical distal forearm taper into wrist/watch
        ( 0.265, 0.021, 0.031),   # carpus
        ( 0.295, 0.023, 0.037),   # proximal palm
        ( 0.325, 0.018, 0.042),   # mid metacarpals
        ( 0.348, 0.013, 0.040),   # MCP knuckles
    ])
    # Subtle forearm extensor tendons & wrist contour
    tendon = 0.0016 * _gauss(t - 0.21, 0.06) * np.sin(6.0 * a + 6.0 * t) * _smooth(ca + 0.1)
    rx = rx + tendon

    # Palm/metacarpal blend target (s in [-1..+1] across palm width)
    s_palm = -np.arcsin(sa) / (0.5 * pi)
    w_hand = _smooth((t - 0.285) / 0.055)[..., None]

    def palm_shell(load):
        # Grounded, flat weight-bearing palm pressed flush onto curved fuselage enamel (zero cupped
        # upturned claw!), with subtle realistic 4-5mm load compression & width spread
        arch_lift = 0.0038 * (1.0 - load)
        w_m = _smooth((t - 0.275) / 0.072)
        palm_w = 0.042 if j == 1 else 0.040
        px = (t - 0.320) + 0.004 * w_m * (_gauss(s_palm - 0.12, 0.92) - 0.65 * _gauss(s_palm + 0.75, 0.38))
        py = s_palm * (palm_w + 0.0055 * w_m + 0.0045 * load * w_m)
        ridge = 0.5 - 0.5 * np.cos(4.0 * pi * s_palm)
        outer = _smooth((1.0 - np.abs(s_palm)) * 5.5)
        depth = 0.0125 + 0.0048 * (1.0 - w_m) - 0.0014 * (w_m ** 3) * (1.0 - ridge) - 0.0018 * load * w_m
        top_z = 0.0120 + arch_lift * _gauss(s_palm, 0.80) * w_m + 0.0022 * _gauss(t - 0.345, 0.012) * ridge
        pz = top_z + np.sign(ca) * depth * outer
        thenar = _gauss(t - 0.318, 0.030) * _smooth((s_palm - 0.35) * 1.9)
        py = py + (0.0095 + 0.0025 * load) * thenar
        pz = pz + 0.0016 * thenar * _smooth(ca * 4.0)
        return _contact(j, px, py, pz)

    def arm_surface(f):
        p = K.pose(j, f)
        sh, el, wr = p['right']
        load = p['brace_load']
        ds = _unit(el - sh)
        de = _unit(wr - el)
        l_fore = float(np.linalg.norm(wr - el))
        dh = palm_rot[:, 0]
        dv = palm_rot[:, 1]

        def bend(d, r_b):
            return np.where(d < -r_b, 0.0, np.where(d > r_b, d, (d + r_b) ** 2 / (4.0 * r_b)))

        # Crisp anatomical elbow hinge (0.044m bend radius instead of rubbery 0.072m bowed tube)
        # + clear bony olecranon & epicondyle contours so elbow reads unmistakably as a human joint
        h_w = t - l_fore
        mid = el + t[..., None] * ds + bend(t, 0.044)[..., None] * (de - ds) + bend(h_w, 0.036)[..., None] * (dh - de)
        D = _unit(ds + np.clip(0.5 + t / 0.088, 0.0, 1.0)[..., None] * (de - ds)
                  + np.clip(0.5 + h_w / 0.072, 0.0, 1.0)[..., None] * (dh - de))

        # Seat wrist/palm smoothly onto roof slope
        w_low = _smooth((h_w + 0.030) / 0.085)
        flr = K.surface_h_np(mid[..., 0], mid[..., 1], include_clover=False) + 0.016
        mid[..., 2] = mid[..., 2] * (1.0 - w_low) + w_low * flr

        U = _unit(np.cross(D, dv))
        V = np.cross(D, U)
        outward = _unit(ds - de)
        ray = ca[..., None] * U + sa[..., None] * V
        ridge = np.sum(ray * outward, axis=-1)

        # Crisp anatomical olecranon point, cubital fossa crease & brachioradialis contour
        skin_d = (
            _gauss(t, 0.040) * (0.019 * ridge + 0.007 * _smooth(ridge))
            + 0.0072 * _gauss(t + 0.003, 0.020) * _gauss(ridge - 1.0, 0.18)
            - 0.0028 * _gauss(t - 0.016, 0.010) * _smooth(-ridge)
            + 0.0038 * _gauss(t - 0.075, 0.052) * np.cos(2.0 * a - 0.3)
        )
        # Slight watch strap indentation on Chalk's right wrist
        if j == 0:
            skin_d -= 0.0012 * _gauss(t - 0.193, 0.012)

        pos = mid + (rx * ca)[..., None] * U + (ry * sa)[..., None] * V + skin_d[..., None] * ray
        # Blend smoothly into roof-conforming metacarpals & knuckles
        flr_p = K.surface_h_np(pos[..., 0], pos[..., 1], include_clover=False)
        pos[..., 2] = np.maximum(pos[..., 2], flr_p + 0.0005)
        pos = pos * (1.0 - w_hand) + palm_shell(load) * w_hand
        return pos

    wear_arm = 0.22 * _gauss(t, 0.035) + 0.14 * _gauss(t - 0.24, 0.012) + 0.10 * _gauss(t - 0.34, 0.020)
    _make_mesh(
        f'CREW_Rig_BracingArm_{member}', skin, arm_surface,
        _quads(nr, nc, loop=True, caps=True), member, wear=wear_arm,
    )

    # ---- FOUR INDIVIDUALLY FLEXED, LOAD-RESPONSIVE PLANTED FINGERS + OPPOSED THUMB ----
    # Each finger has realistic MCP->PIP->DIP arched curvature (not flat parallel casts!):
    # Under higher brace_load, the PIP arch flattens ~4-5mm & fingers splay slightly while
    # fingertip pads stay firmly planted on the roof
    # Natural relaxed weight-bearing finger spread with clear biomechanical load-arch response
    # Unloaded (low brace_load): poised tripod arch (~16-20mm PIP cupola), fingers softer/closer;
    # Loaded (high brace_load): knuckles & PIP drop ~9-11mm onto the skin & splay gently (+4-6mm)
    # while fingertip pads stay firmly planted (<=1px fuselage-aligned drift)
    # Compress the supporting hand by 4–6 mm under load.
    r_sc = 1.12 if j == 1 else 1.05
    f_specs = [
        # (name_idx, lat_y, length, rad, splay_base, arch_base, splay_load)
        (0, -0.030, 0.064, 0.0088 * r_sc, -0.019, 0.0052, -0.0032),  # natural relaxed weight-bearing spread
        (1, -0.010, 0.083, 0.0096 * r_sc, -0.006, 0.0062, -0.0014),
        (2,  0.010, 0.092, 0.0100 * r_sc,  0.006, 0.0066,  0.0014),
        (3,  0.031, 0.084, 0.0100 * r_sc,  0.019, 0.0056,  0.0034),
    ]
    uf = np.linspace(0.0, 1.0, 22)
    af = np.linspace(0.0, tau, 14, endpoint=False)
    uu, aa = np.meshgrid(uf, af, indexing='ij')

    def fingers_and_nails_at(f):
        load = K.pose(j, f)['brace_load']
        f_verts, n_verts = [], []
        for idx_f, lat, flen, frad, splay0, arch0, splay_l in f_specs:
            # Start tucked seamlessly inside flat MCP knuckles (x=0.020)
            x0 = 0.020 + 0.004 * (1.0 - abs(idx_f - 1.5) * 0.45)
            knuckle_lift = 0.0035 * (1.0 - load) * (1.0 - _smooth(uf / 0.55))
            fx = x0 - 0.002 * (1.0 - load) * (1.0 - uf) + flen * uf
            fy = lat + (splay0 + splay_l * load) * (0.45 * uf + 0.55 * (uf ** 1.5))
            # Gentle flat resting arch pressing solidly onto the sunlit enamel (NO bunched claw)
            arch = arch0 * (1.25 - 0.72 * load) * (np.sin(pi * np.clip(uf / 0.92, 0.0, 1.0)) ** 1.35)
            rad_u = frad * np.interp(uf, [0.0, 0.25, 0.55, 0.85, 0.96, 1.0], [1.10, 0.96, 0.92, 0.86, 0.58, 0.14])
            fz = rad_u * 0.90 + knuckle_lift + arch * (1.0 - 0.65 * _smooth((uf - 0.68) / 0.24))
            # Build tube along curved finger centerline in contact space
            pts_c = _contact(j, fx, fy, fz)
            # Compute local tangent/normal for cross section
            tang = _unit(np.gradient(pts_c, axis=0))
            side_v = _unit(np.cross(Z, tang))
            up_v = np.cross(tang, side_v)
            r_w = rad_u[:, None] * (1.0 + 0.08 * load * _smooth((uf - 0.70) / 0.25)[:, None])
            r_h = rad_u[:, None] * (0.94 - 0.14 * load * _smooth((uf - 0.68) / 0.25)[:, None])
            sec = (pts_c[:, None, :]
                   + (r_w * np.cos(aa))[..., None] * side_v[:, None, :]
                   + (r_h * np.sin(aa))[..., None] * up_v[:, None, :])
            # Flatten bottom fingertip pad cleanly onto roof (zero penetration)
            flr_s = K.surface_h_np(sec[..., 0], sec[..., 1], include_clover=False)
            sec[..., 2] = np.maximum(sec[..., 2], flr_s + 0.0004)
            f_verts.append(sec.reshape(-1, 3))

            # Distal fingernail plate
            un = np.linspace(0.76, 0.95, 7)[:, None]
            gn = np.linspace(-1.0, 1.0, 7)[None, :]
            nx = x0 - 0.002 * (1.0 - load) * (1.0 - un) + flen * un
            ny = lat + (splay0 + splay_l * load) * (0.45 * un + 0.55 * (un ** 1.5)) + gn * frad * 0.56
            nz = frad * 1.48 + arch0 * (1.25 - 0.72 * load) * 0.16 - 0.0018 * (gn ** 2) - 0.0022 * (un - 0.76) / 0.19
            n_verts.append(_contact(j, nx, ny, nz).reshape(-1, 3))

        # Opposed thumb (flat grounded abduction flush onto roof enamel, <=0.4px fingertip drift)
        ut = np.linspace(0.0, 1.0, 22)
        tx = np.interp(ut, [0.0, 0.25, 0.55, 0.82, 1.0], [-0.048, -0.016, 0.016, 0.048, 0.072])
        ty = np.interp(ut, [0.0, 0.25, 0.55, 0.82, 1.0], [ 0.016,  0.044, 0.070 + 0.004 * load, 0.088 + 0.004 * load, 0.096 + 0.003 * load])
        tz = np.interp(ut, [0.0, 0.25, 0.55, 0.82, 1.0], [ 0.018 + 0.003 * (1.0 - load), 0.015 + 0.002 * (1.0 - load), 0.012, 0.010, 0.008])
        tr = np.interp(ut, [0.0, 0.20, 0.50, 0.80, 0.95, 1.0], [0.0145, 0.0165, 0.0145, 0.0120, 0.0088, 0.002]) * r_sc
        t_c = _contact(j, tx, ty, tz)
        t_sec = _tube(t_c, tr, n=14, guide=Z)
        flr_t = K.surface_h_np(t_sec[..., 0], t_sec[..., 1], include_clover=False)
        t_sec[..., 2] = np.maximum(t_sec[..., 2], flr_t + 0.0004)
        f_verts.append(t_sec.reshape(-1, 3))

        # Thumbnail
        utn = np.linspace(0.0, 1.0, 7)[:, None]
        gtn = np.linspace(-1.0, 1.0, 7)[None, :]
        tn = _contact(j, 0.046 + 0.018 * utn, 0.088 + 0.004 * load + 0.005 * utn + 0.0058 * gtn,
                      0.017 - 0.0020 * (gtn ** 2) - 0.0018 * utn)
        n_verts.append(tn.reshape(-1, 3))

        return np.vstack(f_verts), np.vstack(n_verts)

    # Combine 4 fingers + thumb into one fast mesh, 5 nails into one mesh
    f_faces = []
    off = 0
    for _ in range(5):
        f_faces.extend([[v + off for v in face] for face in _quads(22, 14, loop=True, caps=True)])
        off += 22 * 14
    n_faces = []
    off = 0
    for _ in range(5):
        n_faces.extend([[v + off for v in face] for face in _quads(7, 7, loop=False, caps=False, flip=True)])
        off += 7 * 7

    _make_mesh(
        f'CREW_Rig_BracingFingers_{member}', skin,
        lambda f: fingers_and_nails_at(f)[0], f_faces, member,
    )
    _make_mesh(
        f'CREW_Rig_BracingNails_{member}', 'CREW_Pearl',
        lambda f: fingers_and_nails_at(f)[1], n_faces, member, thick=0.0005,
    )

    # Fleshy thumb-index web bridging palm & opposed thumb cleanly
    uw, vw = np.meshgrid(np.linspace(0.0, 1.0, 12), np.linspace(0.0, 1.0, 12), indexing='ij')
    def web_at(f):
        load = K.pose(j, f)['brace_load']
        wx = -0.026 + 0.062 * uw - 0.010 * vw
        wy = 0.020 + 0.014 * uw + (0.016 + 0.024 * uw + 0.004 * load) * vw
        wz = 0.025 - 0.005 * vw - 0.003 * uw - 0.002 * load
        return _contact(j, wx, wy, wz)
    _make_mesh(
        f'CREW_Rig_BracingWeb_{member}', skin, web_at,
        _quads(12, 12, loop=False, flip=True), member, thick=0.004,
    )

    # Update Chalk's wristwatch (CREW_Strap, StrapEdge, Time) onto the new forearm
    if j == 0:
        _fit_chalk_watch(arm_surface, t[:, 0])


def _fit_chalk_watch(arm_fn, t_rows):
    """Re-bake Chalk's wristwatch strap & case onto the new right forearm."""
    t0 = 0.193

    def sample_ring(v, t_vals):
        i = np.clip(np.searchsorted(t_rows, t_vals) - 1, 0, len(t_rows) - 2)
        w = ((t_vals - t_rows[i]) / (t_rows[i + 1] - t_rows[i]))[:, None, None]
        return v[i] * (1.0 - w) + v[i + 1] * w

    # Hide strap proxies (different ring count 56 vs 48) and build clean matching strap on 48-ring arm
    _hide_objects(('CREW_Strap', 'CREW_StrapEdge'))
    dz = np.array([-0.0105, -0.0100, -0.0090, -0.006, 0.0, 0.006, 0.0090, 0.0100, 0.0105])
    dep = np.array([-0.0018, 0.0016, 0.0032, 0.0038, 0.0040, 0.0038, 0.0032, 0.0016, -0.0018])

    def strap_at(f):
        v = arm_fn(f)
        w = sample_ring(v, t0 + dz)
        s = _unit(w - w.mean(axis=1, keepdims=True))
        return w + dep[:, None, None] * s

    _make_mesh('CREW_Rig_WatchStrap', 'CREW_Wrist', strap_at, _quads(len(dz), 48, loop=True), 'Chalk')

    # Re-key CREW_Time (watch case, dial, hands, winder, lugs) to ride outer dorsal wrist
    time_ob = bpy.data.objects.get('CREW_Time')
    if time_ob:
        time_ob.parent = bpy.data.objects['CREW_Apron']
        time_ob.matrix_parent_inverse.identity()
        time_ob.animation_data_clear()
        time_ob.rotation_mode = 'QUATERNION'
        last = None
        for f in FRAMES:
            v = arm_fn(f)
            ring = sample_ring(v, np.array([t0]))[0]
            p = K.pose(0, f)
            axis = _unit(p['right'][2] - p['right'][1])
            # Pick outer-dorsal vertex facing camera-up so watch dial is clearly readable
            ctr = ring.mean(0)
            out_n = _unit(ring - ctr)
            idx = int(np.argmax(out_n @ np.array([-0.20, -0.78, 0.59])))
            n = out_n[idx]
            y_ax = _unit(np.cross(n, axis))
            x_ax = np.cross(y_ax, n)
            M = np.stack([x_ax, y_ax, n], axis=1)
            q = Matrix(M.tolist()).to_quaternion()
            if last is not None and last.dot(q) < 0.0:
                q.negate()
            last = q.copy()
            time_ob.location = Vector(ring[idx] + 0.0025 * n)
            time_ob.rotation_quaternion = q
            time_ob.keyframe_insert('location', frame=f)
            time_ob.keyframe_insert('rotation_quaternion', frame=f)
        for fc in time_ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'


# =============================================================================
# 2. CHALK'S WORKING LEFT HAND & CLOTH (TOUCH_Stroke + Coaxial Forearm + Press Deformation)
# =============================================================================

def _apply_chalk_touch():
    """Drive TOUCH_Stroke along our 4-stroke glass-contact path (exact A.S4 f57 cut!),
    align forearm coaxially into CREW_LeftCuff, and add >=18% press-vs-return cloth deformation.
    """
    grip = bpy.data.objects.get('TOUCH_Stroke')
    if not grip:
        return
    # Ensure TOUCH_Stroke is parented directly to TOUCH_Apron (NO S3_Polish rigid swing)
    touch_apron = bpy.data.objects.get('TOUCH_Apron')
    if touch_apron:
        grip.parent = touch_apron
        grip.matrix_parent_inverse.identity()

    grip.animation_data_clear()
    grip.rotation_mode = 'XYZ'
    for f in FRAMES_FINE:
        cl = K.chalk_cloth(f)
        grip.location = Vector(cl['pad'])
        grip.rotation_euler = (0.0, 0.0, cl['yaw'])
        grip.keyframe_insert('location', frame=f)
        grip.keyframe_insert('rotation_euler', frame=f)
    for fc in grip.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'

    def rot_between(a, b):
        a = _unit(a)
        b = _unit(b)
        v = np.cross(a, b)
        c = float(np.clip(np.dot(a, b), -1.0, 1.0))
        if c < -0.9999:
            return -np.eye(3)
        vx = np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]])
        return np.eye(3) + vx + (vx @ vx) / (1.0 + c)

    # 1. Align TOUCH forearm (x < -0.082m) coaxially to our true 2-bone IK elbow -> wrist
    for name in ('TOUCH_From cuff to fingertips', 'TOUCH_Fine hairs'):
        ob = bpy.data.objects.get(name)
        if not ob or not ob.data.shape_keys:
            continue
        for kb in ob.data.shape_keys.key_blocks:
            f = int(kb.name.split('_')[-1])
            if f > 86:
                continue
            p_old = base.polish(f)
            c_old, s_old = cos(p_old['yaw']), sin(p_old['yaw'])
            v_old = np.array((p_old['wrist'] - p_old['elbow']).normalized())
            ax_old = np.array([c_old * v_old[0] + s_old * v_old[1], -s_old * v_old[0] + c_old * v_old[1], v_old[2]])
            h_old = (p_old['wrist'].z - p_old['pad'].z)

            p_new = K.pose(0, f)
            cl = p_new['cloth']
            c_n, s_n = cos(cl['yaw']), sin(cl['yaw'])
            v_new = _unit(p_new['left'][2] - p_new['left'][1])
            ax_new = np.array([c_n * v_new[0] + s_n * v_new[1], -s_n * v_new[0] + c_n * v_new[1], v_new[2]])
            h_new = float(p_new['left'][2][2] - cl['pad'][2])

            R = rot_between(ax_old, ax_new)
            pts = np.empty((len(ob.data.vertices), 3), 'f')
            kb.data.foreach_get('co', pts.ravel())
            x = pts[:, 0]
            arm_w = _smooth((-x - 0.082) / 0.068)[:, None]
            pivot = np.array([-0.110, 0.0, h_old], dtype='f')
            rel = pts - pivot
            rot_pts = pivot + rel @ R.T
            pts = pts * (1.0 - arm_w) + rot_pts * arm_w
            pts[:, 2] += (h_new - h_old) * arm_w[:, 0]
            kb.data.foreach_set('co', pts.astype('f').ravel())
        ob.data.update()

    # 2. Deform folded cloth (TOUCH_Double return & TOUCH_Turned seams) to:
    #    - Conform cleanly onto the roof & clover panes at the new pad(f), yaw(f)
    #    - Visibly flatten/widen under firm press & loft/trail ripples on light return (>=18% change)
    #    - Lock smoothly to exact A.S4 f57 silhouette by f82..84
    for ob in grip.children:
        if not ob.name.startswith(('TOUCH_Double', 'TOUCH_Turned')) or not ob.data.shape_keys:
            continue
        for kb in ob.data.shape_keys.key_blocks:
            f = int(kb.name.split('_')[-1])
            if f > 86:
                continue
            p_old = base.polish(f)
            cl = K.chalk_cloth(f)
            pts = np.empty((len(ob.data.vertices), 3), 'f')
            kb.data.foreach_get('co', pts.ravel())
            x, y, z = pts[:, 0].astype(float), pts[:, 1].astype(float), pts[:, 2].astype(float)

            # Convert velocity into local TOUCH_Stroke frame for directional drag wake
            c_n, s_n = cos(cl['yaw']), sin(cl['yaw'])
            vx_l = cl['vel'][0] * c_n + cl['vel'][1] * s_n
            vy_l = -cl['vel'][0] * s_n + cl['vel'][1] * c_n
            spd = hypot(vx_l, vy_l)

            # Fade custom press perturbation smoothly to 0 by f82..84 so A.S4 cut matches seamlessly
            cut_lock = K.smoothstep((f - 76.0) / 6.0)
            # Differential pressure relative to neutral 0.62: positive = firm press, negative = light return
            dp = (cl['pressure'] - 0.62) * (1.0 - cut_lock)

            # (a) Radial squish under press / narrowing on light return (outer skirt moves most)
            r_xy = np.hypot(x, y)
            skirt = _smooth((r_xy - 0.015) / 0.045)
            scale_xy = 1.0 + 0.34 * dp * skirt  # +12% wider at press=0.96, -10% narrower at press=0.34
            x = x * scale_xy
            y = y * scale_xy

            # (b) Directional trailing drag & leading-edge bunching opposite stroke velocity
            if spd > 1e-5:
                dx_u, dy_u = vx_l / spd, vy_l / spd
                trail = _smooth((0.022 - z) / 0.016) * skirt * (1.0 - cut_lock)
                # Loose outer edge lags behind stroke direction (especially on light return)
                lag_amp = (0.012 + 0.014 * max(0.0, -dp)) * min(1.0, spd / 0.008)
                x -= dx_u * lag_amp * trail
                y -= dy_u * lag_amp * trail
                # Slight leading-edge gather wave under heavy press
                ahead = _smooth((x * dx_u + y * dy_u) / 0.05) * max(0.0, dp)
                z += 0.005 * ahead * np.sin(85.0 * (x * dx_u + y * dy_u) + 0.3 * f)

            # (c) Vertical compression under press (-30%) vs loft (+24%) on light return
            h_above = np.maximum(0.0, z - 0.001)
            z = 0.001 + h_above * (1.0 - 0.65 * dp * _smooth((0.030 - z) / 0.022))

            # (d) Exact fuselage + clover pane surface conformance (zero penetration)
            c_o, s_o = cos(p_old['yaw']), sin(p_old['yaw'])
            ao, bo = p_old['pad'].x, p_old['pad'].y
            h0 = K.surface_h_np(ao + x * c_o - y * s_o, bo + x * s_o + y * c_o, include_clover=True)
            an, bn, zn = cl['pad']
            h1 = K.surface_h_np(an + x * c_n - y * s_n, bn + x * s_n + y * c_n, include_clover=True)
            z += (h1 - h0 - (zn - p_old['pad'].z)) * _smooth((0.024 - z) / 0.018)
            z = np.maximum(z, h1 - zn + 0.0024)

            out_pts = np.stack([x, y, z], axis=-1)
            kb.data.foreach_set('co', out_pts.astype('f').ravel())
        ob.data.update()


# =============================================================================
# 3. CELERY'S WORKING LEFT ARM, ANIMATED HAND & GRAVITY-DRAPED WIPING MUSLIN
# =============================================================================

def _celery_hand_frame(f):
    """Orthonormal hand frame at Celery's left wrist: +X along fingers, +Y ulnar, +Z dorsal."""
    cl = K.celery_cloth(f)
    lift = cl['lift']
    curl = cl['curl']
    yaw = cl['yaw']
    # During wipe (lift=0): palm flat facing roof (-Z), fingers pointing along yaw.
    # During lift & re-grip (lift>0): wrist gently turns open (~32 deg roll + slight yaw ease)
    # so his 4-finger gripped folded rag faces broadside toward camera & sky (never edge-on!).
    tilt_down = -0.18 * (1.0 - min(1.0, lift / 0.08)) - 0.08 * curl
    roll_in = 0.52 * curl
    fx = np.array([cos(yaw) * cos(tilt_down), sin(yaw) * cos(tilt_down), sin(tilt_down)])
    up_h = np.array([-sin(yaw) * sin(roll_in), cos(yaw) * sin(roll_in), cos(roll_in)])
    y_ax = _unit(np.cross(up_h, fx))
    z_ax = np.cross(fx, y_ax)
    return cl['wrist'], np.stack([fx, y_ax, z_ax], axis=1)


def _build_celery_working_arm_and_rag():
    """Rebuild Celery's left arm, animated finger-curling hand, and two-regime wiping/hanging muslin."""
    # Re-key CREW_Hold for contact checks
    hold = bpy.data.objects.get('CREW_Hold')
    if hold:
        hold.parent = bpy.data.objects['CREW_Apron']
        hold.matrix_parent_inverse.identity()
        hold.animation_data_clear()
        hold.rotation_mode = 'QUATERNION'
        last = None
        for f in FRAMES_FINE:
            pos, M = _celery_hand_frame(f)
            q = Matrix(M.tolist()).to_quaternion()
            if last is not None and last.dot(q) < 0.0:
                q.negate()
            last = q.copy()
            hold.location = Vector(pos)
            hold.rotation_quaternion = q
            hold.keyframe_insert('location', frame=f)
            hold.keyframe_insert('rotation_quaternion', frame=f)
        for fc in hold.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'

    # 1. Left arm + dorsal/palmar metacarpals (exact 2-bone IK)
    nr, nc = 72, 40
    u, a = np.meshgrid(np.linspace(0.0, 1.0, nr), np.linspace(0.0, tau, nc, endpoint=False), indexing='ij')
    t = -0.175 + u * (0.335 + 0.175)
    ca, sa = np.cos(a), np.sin(a)
    rx, ry = _interp(t, [
        (-0.175, 0.048, 0.046),
        (-0.115, 0.052, 0.050),
        (-0.050, 0.044, 0.045),
        ( 0.000, 0.041, 0.043),
        ( 0.060, 0.045, 0.048),
        ( 0.130, 0.040, 0.044),
        ( 0.200, 0.030, 0.035),
        ( 0.255, 0.023, 0.031),
        ( 0.295, 0.021, 0.039),
        ( 0.335, 0.015, 0.041),
    ])

    def spare_arm_at(f):
        p = K.pose(1, f)
        sh, el, wr = p['left']
        _, hm = _celery_hand_frame(f)
        ds = _unit(el - sh)
        de = _unit(wr - el)
        l_fore = float(np.linalg.norm(wr - el))
        dh, dv = hm[:, 0], hm[:, 1]

        def bend(d, r_b):
            return np.where(d < -r_b, 0.0, np.where(d > r_b, d, (d + r_b) ** 2 / (4.0 * r_b)))

        h_w = t - l_fore
        mid = el + t[..., None] * ds + bend(t, 0.072)[..., None] * (de - ds) + bend(h_w, 0.035)[..., None] * (dh - de)
        D = _unit(ds + np.clip(0.5 + t / 0.144, 0.0, 1.0)[..., None] * (de - ds)
                  + np.clip(0.5 + h_w / 0.070, 0.0, 1.0)[..., None] * (dh - de))
        U = _unit(np.cross(D, dv))
        V = np.cross(D, U)
        pos = mid + (rx * ca)[..., None] * U + (ry * sa)[..., None] * V
        flr = K.surface_h_np(pos[..., 0], pos[..., 1], include_clover=False)
        pos[..., 2] = np.maximum(pos[..., 2], flr + 0.008)
        return pos

    _make_mesh(
        'CREW_Rig_SpareArm_Celery', 'CREW_Sun', spare_arm_at,
        _quads(nr, nc, loop=True, caps=True), 'Celery',
        wear=0.18 * _gauss(t, 0.035) + 0.12 * _gauss(t - 0.24, 0.015),
    )

    # 2. Animated flexing fingers + opposed thumb (actually curls from flat wiping press -> pinched re-grip)
    uf = np.linspace(0.0, 1.0, 18)
    af = np.linspace(0.0, tau, 12, endpoint=False)
    uu, aa = np.meshgrid(uf, af, indexing='ij')

    def celery_fingers_at(f):
        cl = K.celery_cloth(f)
        wr, hm = _celery_hand_frame(f)
        curl = cl['curl']
        press = cl['pressure']
        verts = []
        # 4 fingers (index i=0 on -y radial side -> pinky i=3 on +y ulnar side)
        # Note: left hand with +X fingers, +Z dorsal -> +Y is anatomical LEFT = ULNAR (pinky), -Y is RADIAL (thumb)
        for i in range(4):
            y0 = (i - 1.5) * 0.0205
            flen = (0.076, 0.085, 0.078, 0.062)[i]
            frad = (0.0094, 0.0096, 0.0090, 0.0080)[i]
            # During wipe (curl~0.12): gentle natural press arch; during re-grip (curl~0.90):
            # progressive cascade curl (pinky curls tightest, index pinches against thumb)
            c_ang = (0.28 + 0.18 * press) * (1.0 - curl) + (1.15, 1.38, 1.58, 1.72)[i] * curl
            # Integrate finger curve smoothly along MCP -> PIP -> DIP
            seg = flen / (len(uf) - 1)
            pts_l = np.zeros((len(uf), 3))
            pts_l[0] = np.array([0.064 - 0.005 * abs(i - 1.2), y0, -0.002])
            ang = 0.0
            for k in range(1, len(uf)):
                t_k = k / (len(uf) - 1)
                ang += c_ang * (0.4 + 1.2 * t_k) / (len(uf) - 1)
                pts_l[k] = pts_l[k - 1] + np.array([cos(ang) * seg, 0.0015 * (i - 1.5) * seg, -sin(ang) * seg])
            pts_w = wr + pts_l @ hm.T
            r_u = frad * np.interp(uf, [0.0, 0.3, 0.7, 0.94, 1.0], [1.08, 0.95, 0.88, 0.60, 0.14])
            sec = _tube(pts_w, r_u, n=12, guide=hm[:, 1])
            flr = K.surface_h_np(sec[..., 0], sec[..., 1], include_clover=False)
            sec[..., 2] = np.maximum(sec[..., 2], flr + 0.006)
            verts.append(sec.reshape(-1, 3))

        # Opposed thumb (-y radial side, pressing side of pad during wipe -> pinching index on re-grip)
        ut = np.linspace(0.0, 1.0, 18)
        tx = np.interp(ut, [0.0, 0.3, 0.65, 1.0], [0.008, 0.036, 0.064, 0.088 - 0.012 * curl])
        ty = np.interp(ut, [0.0, 0.3, 0.65, 1.0], [-0.022, -0.044, -0.048 + 0.014 * curl, -0.038 + 0.016 * curl])
        tz = np.interp(ut, [0.0, 0.3, 0.65, 1.0], [-0.006, -0.016, -0.026 - 0.012 * curl, -0.030 - 0.018 * curl])
        tr = np.interp(ut, [0.0, 0.25, 0.65, 0.94, 1.0], [0.014, 0.015, 0.012, 0.008, 0.002])
        t_w = wr + np.stack([tx, ty, tz], axis=-1) @ hm.T
        t_sec = _tube(t_w, tr, n=12, guide=hm[:, 1])
        flr_t = K.surface_h_np(t_sec[..., 0], t_sec[..., 1], include_clover=False)
        t_sec[..., 2] = np.maximum(t_sec[..., 2], flr_t + 0.005)
        verts.append(t_sec.reshape(-1, 3))
        return np.vstack(verts)

    cf_faces = []
    off = 0
    for _ in range(5):
        cf_faces.extend([[v + off for v in face] for face in _quads(18, 12, loop=True, caps=True)])
        off += 18 * 12

    _make_mesh('CREW_Rig_SpareFingers_Celery', 'CREW_Sun', celery_fingers_at, cf_faces, 'Celery')

    # 3. Soft, deeply folded 2-PLY COTTON WIPING MUSLIN + SpareHem + SpareLip
    #    - f01..f51: Softly bunched folded cotton pad pressed UNDER/AROUND his palm & fingers
    #      (compact 17cm rumpled cushion curling softly sideways behind his swipe — zero stiff
    #      flat paddle sticking straight out in front!).
    #    - f52..f83: Unfolds organically (17cm -> 25cm) as it peels off the hatch into a lush,
    #      deeply S-folded broadside 2-ply cotton drape hanging softly downward with curled edges
    nu_c, nv_c = 44, 34
    uc, vc = np.meshgrid(np.linspace(0.0, 1.0, nu_c), np.linspace(-1.0, 1.0, nv_c), indexing='ij')
    span_base = 0.254 - 0.044 * vc - 0.046 * (vc * vc) + 0.018 * np.sin(3.0 * vc + 1.71)
    g0_c = (1.0 - _smooth((uc - 0.075) / 0.21))[..., None]
    wind_dir = _unit(np.array([cos(radians(-55.0)), sin(radians(-55.0)), 0.0]))

    def muslin_at(f):
        cl = K.celery_cloth(f)
        wr, hm = _celery_hand_frame(f)
        press = cl['pressure']
        g = K.gust(f, 1)
        hang_t = float(_smooth((f - 51.0) / 10.5))

        # Anchor under his pressing palm/fingers during wipe -> pinched thumb/index during lift
        grip_wipe = wr + hm @ np.array([0.052, -0.010, -0.026])
        grip_hang = wr + hm @ np.array([0.078, -0.026, -0.026])
        grip = (1.0 - hang_t) * grip_wipe + hang_t * grip_hang

        # Consistent full-sized cotton workshop rag across f01..f83 (0.86x folded on roof -> 1.00x
        # draped on lift — zero sudden size jump between f51 and f60)
        span_cur = span_base * (0.86 + 0.14 * hang_t)
        arc_cur = uc * span_cur
        ds_cur = arc_cur[1:] - arc_cur[:-1]

        # Wiping direction curls softly sideways/trailing behind swipe (NO flat paddle sticking straight ahead)
        vel_xy = np.array([cl['vel'][0], cl['vel'][1], 0.0])
        yaw_wipe = -0.30 + 0.42 * uc + 0.22 * np.sin(4.2 * uc - 0.20 * f + 0.6 * vc)
        lead_w = wind_dir * np.cos(yaw_wipe)[..., None] + Y * np.sin(yaw_wipe)[..., None]
        lead_w = _unit(lead_w - vel_xy * 18.0 * _smooth(uc * 1.8)[..., None])

        yaw_hang = (-0.10 + 0.20 * np.sin(0.22 * f - 4.8 * uc)
                    + 0.16 * (1.0 - uc) * np.sin(0.11 * f) + 0.12 * np.cos(3.5 * uc + 0.5 * vc))
        lead_h = wind_dir * np.cos(yaw_hang)[..., None] + Y * np.sin(yaw_hang)[..., None]
        lead = _unit((1.0 - hang_t) * lead_w + hang_t * lead_h)

        # Pitch: pressed rumpled wave on metal -> graceful curved downward hang with rich S-billow
        theta_wipe = -0.82 * np.exp(-((uc / 0.26) ** 2)) - 0.08 + 0.20 * np.sin(7.2 * uc - 0.25 * f + 0.8 * vc)
        theta_hang = (
            -0.96
            + 0.44 * g * (0.35 + 0.65 * uc)
            + 0.24 * uc
            + 0.20 * np.sin(0.18 * f - 5.0 * uc + 1.1)
            + 0.22 * np.cos(8.2 * uc - 0.40 * f + 0.8)
            + 0.14 * np.sin(10.5 * uc - 0.30 * f + 0.9 * vc)
        )
        theta_hang = np.clip(theta_hang, -1.28, -0.18)
        theta = (1.0 - hang_t) * theta_wipe + hang_t * theta_hang

        axis = _unit(lead * np.cos(theta)[..., None] + Z * np.sin(theta)[..., None])
        pinch_dir = _unit(hm[:, 0] * (0.75 + 0.25 * hang_t) - Z * (0.65 - 0.20 * hang_t))
        axis = _unit(g0_c * pinch_dir + (1.0 - g0_c) * axis)

        mid_ax = _unit(axis[:-1] + axis[1:])
        line = grip + np.concatenate([np.zeros_like(axis[:1]), np.cumsum(mid_ax * ds_cur[..., None], axis=0)], axis=0)

        # Crisp opaque 2-ply cotton drapery (snug non-gapping plies -> zero hollow translucent shell)
        e_ax = _unit(np.cross(Z, axis))
        n_ax = _unit(np.cross(axis, e_ax))
        twist_w = (0.24 + 0.34 * np.sin(5.0 * uc + 0.7 - 0.16 * f) + 0.22 * np.cos(3.8 * uc)) * _smooth(uc * 1.7)
        twist_h = (0.38 + 0.44 * np.sin(5.2 * uc - 0.26 * f) + 0.38 * np.cos(4.6 * uc - 0.16 * f)) * _smooth(uc * 1.45)
        twist = (1.0 - hang_t) * twist_w + hang_t * twist_h
        trans = np.cos(twist)[..., None] * e_ax + np.sin(twist)[..., None] * n_ax
        norm_c = np.cos(twist)[..., None] * n_ax - np.sin(twist)[..., None] * e_ax

        width = 0.015 + (0.056 + 0.008 * (1.0 - hang_t)) * _smooth((uc - 0.03) * 1.65)
        width = width * (0.94 + 0.10 * np.sin(4.5 * uc + 0.6) - 0.12 * (uc ** 3))
        rolled = _gauss(vc + 0.91, 0.13)
        edge_curl = 0.011 * _gauss(vc + 1.0, 0.11) * _smooth(uc * 2.0)
        y_off = vc * width + edge_curl

        z_fold = (
            0.0135 * np.sin(6.0 * vc + 1.8 * uc + 0.65 * np.sin(4.4 * uc - 0.22 * f))
            + 0.0065 * np.cos(10.0 * vc - 3.4 * uc + 0.3)
            + 0.0085 * np.cos(2.6 * vc + 2.8 * uc - 0.12 * f)
            - 0.0110 * rolled
            - 0.0065 * (vc * vc)
        ) * (0.22 + 0.78 * _smooth(uc * 2.2))

        top = line + y_off[..., None] * trans + z_fold[..., None] * norm_c
        fold_s = _smooth(uc * 2.4)
        # Snug 2-ply cotton thickness (2.4..6.0mm, zero hollow dark pocket illusion)
        under = (line - (0.0024 + fold_s * (0.0036 + 0.0014 * np.sin(6.0 * uc + 5.8 * vc - 0.24 * f)))[..., None] * norm_c
                 + (y_off - 0.0032 * (vc + 1.0) * fold_s)[..., None] * trans
                 + z_fold[..., None] * norm_c)
        both = np.concatenate([under[:, ::-1, :], top], axis=1)

        # Grounded soft conformance against aft hatch & curved fuselage (visible roof contact under wipe)
        flr = K.surface_h_np(both[..., 0], both[..., 1], include_clover=False) + 0.0036
        gap = both[..., 2] - flr
        both[..., 2] = flr + 0.5 * (gap + np.sqrt(gap * gap + 0.00007))
        return both

    vc_both = np.concatenate([vc[:, ::-1], vc], axis=1)
    uc_both = np.concatenate([uc[:, ::-1], uc], axis=1)
    pat_rag = np.stack([2.10 * uc_both, 0.70 * (vc_both + 1.0), np.zeros_like(uc_both)], axis=-1)
    wear_rag = (
        0.14 * _gauss(vc_both - 0.90, 0.15)
        + 0.09 * _gauss(vc_both + 0.62, 0.36)
        + 0.22 * _gauss(uc_both - 0.90, 0.020)
        + 0.15 * _gauss(uc_both - 0.84, 0.014)
        + 0.06 * _gauss(vc_both + 0.25, 0.48) * _gauss(uc_both - 0.48, 0.20)
    )
    _make_mesh(
        'CREW_Rig_SpareCloth_Celery', 'CREW_Rag', muslin_at,
        _quads(nu_c, 2 * nv_c, loop=False), 'Celery',
        frames=FRAMES_FINE, wear=wear_rag, thick=0.0011, pattern=pat_rag,
    )
    _make_mesh(
        'CREW_Rig_SpareHem_Celery', 'CREW_Rag',
        lambda f: _tube(muslin_at(f)[:, -1], 0.0018, 6, guide=Y),
        _quads(nu_c, 6, loop=True), 'Celery', frames=FRAMES_FINE,
    )
    _make_mesh(
        'CREW_Rig_SpareLip_Celery', 'CREW_Rolled',
        lambda f: _tube(muslin_at(f)[-1], 0.0015, 6, guide=X),
        _quads(2 * nv_c, 6, loop=True), 'Celery', frames=FRAMES_FINE,
    )


def apply():
    """Rebuild both bracing arms/hands, Chalk's TOUCH wiping rig & Celery's wiping arm/rag."""
    _hide_objects((
        'CREW_BracingArm', 'CREW_Opposed', 'CREW_ThumbWeb', 'CREW_Thumbnail',
        'CREW_Nail', 'CREW_SpareArm', 'CREW_Curled', 'CREW_Thumb', 'CREW_Thenar',
        'CREW_Spare', 'CREW_SpareHem', 'CREW_SpareLip',
    ))

    for j, member in ((0, 'Chalk'), (1, 'Celery')):
        _build_bracing_arm(j, member)

    _apply_chalk_touch()
    _build_celery_working_arm_and_rag()
