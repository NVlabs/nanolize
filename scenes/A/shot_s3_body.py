"""Fit the roof crew clothing to the animated shoulders, pelvis and legs."""
from math import cos, pi, sin, sqrt, tau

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
CLOTH_WEAVE_M = 0.197


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _gauss(d, w):
    return np.exp(-((d / w) ** 2))


def _wrinkle(x, w):
    return _gauss(x, w) - 0.68 * _gauss(x - w * 1.05, 0.56 * w)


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


def _tube(path, r, n=6, guide=X):
    d = _unit(np.gradient(path, axis=0))
    b = _axial(d, guide)
    a = np.linspace(0.0, tau, n, endpoint=False)[None, :]
    rr = np.asarray(r).reshape(-1, 1, 1)
    return path[:, None, :] + rr * (np.cos(a)[..., None] * b[:, None, :, 0] + np.sin(a)[..., None] * b[:, None, :, 1])


def _pattern_uv(me, v, loop=True):
    """Recreate CREW_Pattern corner attribute so linen/poplin weaves & stripes work cleanly."""
    n, m = v.shape[:2]
    horiz = np.median(np.linalg.norm(np.diff(v, axis=1), axis=2).sum(axis=1))
    vert = np.r_[0.0, np.median(np.linalg.norm(np.diff(v, axis=0), axis=2), axis=1).cumsum()]
    width = max(horiz / CLOTH_WEAVE_M, 0.25)
    U = np.arange(m) * (max(round(width), 1) / m if loop else width / max(1, m - 1))
    co = np.stack(np.broadcast_arrays(U[None, :], vert[:, None] / CLOTH_WEAVE_M, 0.0), axis=-1).reshape(-1, 3)
    corners = np.zeros(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', corners)
    attr = me.attributes.get('CREW_Pattern') or me.attributes.new('CREW_Pattern', 'FLOAT_VECTOR', 'CORNER')
    data = co[corners]
    if loop:
        for corner in (1, 2):
            ids = np.arange((m - 1) * 4 + corner, (n - 1) * m * 4, 4 * m)
            last = ids[corners[ids] % m == 0]
            data[last, 0] = max(round(width), 1)
    attr.data.foreach_set('vector', data.astype('f').ravel())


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


def _make_surface(name, mat_name, fn, member, frames=FRAMES, loop=True, caps=False, flip=False, wear=None, thick=0.0, weave=True):
    v0 = fn(frames[0]) if callable(fn) else fn
    faces = _quads(v0.shape[0], v0.shape[1], loop=loop, caps=caps, flip=flip)
    me = bpy.data.meshes.new(name)
    co0 = v0.reshape(-1, 3).astype('f')
    me.from_pydata(co0.tolist(), [], faces)
    me.polygons.foreach_set('use_smooth', np.ones(len(faces), dtype=bool))
    mat = bpy.data.materials.get(mat_name)
    if mat:
        me.materials.append(mat)
    a_rest = me.attributes.new('CREW_Rest', 'FLOAT_VECTOR', 'POINT')
    a_rest.data.foreach_set('vector', co0.ravel())
    if wear is not None:
        a_w = me.attributes.new('CREW_Wear', 'FLOAT', 'POINT')
        a_w.data.foreach_set('value', np.clip(np.broadcast_to(wear, v0.shape[:2]), 0.0, 1.0).astype('f').ravel())
    if weave:
        _pattern_uv(me, v0, loop=loop)
    me.update()
    ob = bpy.data.objects.new(name, me)
    _link_obj(ob, member)
    if callable(fn):
        _bake_abs_keys(ob, fn, frames=frames)
    if thick > 0.0:
        mod = ob.modifiers.new('Thickness', 'SOLIDIFY')
        mod.thickness = thick
        mod.offset = 0.0
    return ob


def _rekey_empty(ob, fn, frames=FRAMES_FINE):
    """Overwrite an EMPTY's apron-space transform animation cleanly."""
    ob.parent = bpy.data.objects['CREW_Apron']
    ob.matrix_parent_inverse.identity()
    ob.animation_data_clear()
    ob.rotation_mode = 'QUATERNION'
    last = None
    for f in frames:
        pos, mat3 = fn(f)
        q = Matrix(mat3.tolist()).to_quaternion()
        if last is not None and last.dot(q) < 0.0:
            q.negate()
        last = q.copy()
        ob.location = Vector(pos)
        ob.rotation_quaternion = q
        ob.scale = (1.0, 1.0, 1.0)
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_quaternion', frame=f)
    for fc in ob.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


def _hide_objects(prefixes):
    for ob in bpy.data.objects:
        if ob.name.startswith(prefixes):
            ob.hide_render = True
            ob.hide_viewport = True


# =============================================================================
# 1. RE-KEY CORE EMPTIES (Spine, Belt, Collar, Crown, LeftCuff, Humerus)
# =============================================================================

def _rekey_core_rig():
    get = bpy.data.objects.get
    for j, sfx in ((0, ''), (1, '.001')):
        sp = get('CREW_Spine' + sfx)
        if sp:
            # Belt, Waistband, Buckle, Loops are parented to CREW_Spine
            # Keep belt seated cleanly on pelvis_frame(f).
            _rekey_empty(sp, lambda f, jj=j: (K.pose(jj, f)['pelvis'], K.pose(jj, f)['pelvis_frame']))
        cb = get('CREW_Collar_base' + sfx)
        if cb:
            _rekey_empty(cb, lambda f, jj=j: (K.pose(jj, f)['neck_base'], K.pose(jj, f)['chest_frame']))
        cr = get('CREW_Crown' + sfx)
        if cr:
            _rekey_empty(cr, lambda f, jj=j: (K.pose(jj, f)['head'], K.pose(jj, f)['head_frame']))

    # Keep belt/waistband sized cleanly OUTSIDE the tucked shirt hem & trouser top
    # so the worn leather belt, belt loops, and waist break read crisply
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.parent and ob.parent.name.startswith('CREW_Spine'):
            if ob.name.startswith(('CREW_Waistband', 'CREW_Belt', 'CREW_Loop', 'CREW_BarTack', 'CREW_Buckle', 'CREW_Eyelet', 'CREW_MarkedEdge', 'CREW_KeeperWear')):
                co = np.empty((len(ob.data.vertices), 3), 'f')
                ob.data.vertices.foreach_get('co', co.ravel())
                # Keep belt seated cleanly just outside tailored waist (0.158m x 0.123m)
                co[:, 1] *= 0.96
                co[:, 2] = 0.016 + (co[:, 2] - 0.017) * 0.95
                ob.data.vertices.foreach_set('co', co.ravel())
                ob.data.update()

    # Re-key Chalk's LeftCuff (carries rolled Turnback, Darn, stitches, InsideBias)
    cuff = get('CREW_LeftCuff')
    if cuff:
        def cuff_fn(f):
            p = K.pose(0, f)
            _, el, wl = p['left']
            return p['cuff'], _axial(wl - el, Z)
        _rekey_empty(cuff, cuff_fn)

    # Re-key Humerus empties for contact checks (our new sleeves live directly in apron space)
    h0 = get('CREW_Humerus')
    if h0:
        _rekey_empty(h0, lambda f: (K.pose(0, f)['right'][0], _axial(K.pose(0, f)['right'][1] - K.pose(0, f)['right'][0], X)))
    h1 = get('CREW_Humerus.001')
    if h1:
        _rekey_empty(h1, lambda f: (K.pose(1, f)['right'][0], _axial(K.pose(1, f)['right'][1] - K.pose(1, f)['right'][0], X)))
    h2 = get('CREW_Humerus.002')
    if h2:
        _rekey_empty(h2, lambda f: (K.pose(1, f)['left'][0], _axial(K.pose(1, f)['left'][1] - K.pose(1, f)['left'][0], X)))


# =============================================================================
# 2. SEAMLESS SHIRTS, SHOULDERS, SHORT SLEEVES, WORKING SLEEVE & COLLARS
# =============================================================================

def _spine_curve(p, u):
    """Quadratic Bezier starting INSIDE the leather belt (s=0.21..1.0) up to C7 neck root,
    leaving CREW_Belt, CREW_Waistband and CREW_Loop 100% cleanly visible at the waist break!
    """
    a, b, c = p['pelvis'], p['lumbar'], p['chest']
    # Belt sits at x=0.073..0.105m ahead of pelvis (s ~ 0.16..0.23). Start shirt tuck at s=0.22
    s = 0.215 + 0.785 * np.clip(u, 0.0, 1.0)
    pos = ((1.0 - s) ** 2)[:, None] * a + (2.0 * (1.0 - s) * s)[:, None] * b + (s ** 2)[:, None] * c
    # Smoothly extend top 10% toward neck_base so yoke slopes cleanly into collar (NO neck dome)
    top = _smooth((u - 0.88) / 0.12)[:, None]
    pos = pos + top * (p['neck_base'] - p['chest'])[None, :] * 0.82
    tang = _unit(np.gradient(pos, axis=0))
    w = _smooth(s)
    y_hint = _unit((1.0 - w)[:, None] * p['pelvis_frame'][:, 1] + w[:, None] * p['chest_frame'][:, 1])
    z_ax = _unit(np.cross(tang, y_hint))
    y_ax = np.cross(z_ax, tang)
    return pos, tang, y_ax, z_ax


def _build_shirt_and_sleeves(j, member):
    """Seamless tailored 1973 work shirt + rounded deltoid sleeves + thin collar."""
    mat = 'CREW_Chalk' if j == 0 else 'CREW_Celery'
    nu, na = 96, 96
    u, a = np.meshgrid(np.linspace(0.0, 1.0, nu), np.linspace(0.0, tau, na, endpoint=False), indexing='ij')
    ca, sa = np.cos(a), np.sin(a)
    back = _smooth((sa + 0.12) * 2.2)

    # Tailored masculine V-taper: tucked cleanly INSIDE belt at u=0 (0.138 x 0.096),
    # billowing naturally just above belt (u=0.10..0.24), shoulders clearly wider (0.210m)
    # than hips, with a SLEEK FLAT upper-back slope into trapezius/neck (zero upper-back dome)
    ry, rz, h_off = _interp(u, [
        (0.00, 0.138, 0.096, 0.008),
        (0.07, 0.147, 0.107, 0.009),
        (0.16, 0.162, 0.120, 0.011),
        (0.28, 0.166, 0.121, 0.013),
        (0.45, 0.178, 0.122, 0.014),
        (0.62, 0.197, 0.118, 0.011),
        (0.77, 0.210, 0.105, 0.008),
        (0.87, 0.190, 0.088, 0.006),
        (0.94, 0.130, 0.074, 0.004),
        (1.00, 0.070, 0.063, 0.003),
    ])
    if j == 1:
        # Celery has a slightly fuller, heavier work-shirt drape
        ease = _smooth((0.92 - u) * 2.4) * _smooth(u * 7.0)
        ry = ry + 0.010 * ease
        rz = rz + 0.007 * ease

    # Soft, rolling 1973 cotton shirt creases (broader organic widths -> kills jagged card look)
    yoke_line = u - 0.76 + 0.03 * (1.0 - sa)
    waist_gather = _gauss(u - 0.16, 0.15) * back
    base_d = (
        -0.0082 * _gauss(ca, 0.24) * _gauss(u - 0.56, 0.28) * back   # gentle spinal valley (no dark dimples)
        + 0.0045 * _gauss(np.abs(ca) - 0.52, 0.26) * _gauss(u - 0.66, 0.18) * back  # subtle scapulae
        - 0.0036 * _gauss(yoke_line, 0.010) * back                   # crisp stitched yoke seam
        + 0.0020 * _gauss(yoke_line - 0.016, 0.011) * back
        # Soft rolling waist & diagonal mid-back pleats (broad woven cotton drape — zero sharp spikes)
        + 0.0085 * _wrinkle(u - 0.145 - 0.034 * np.cos(2.0 * a + 0.6 * j), 0.044) * back
        + 0.0068 * _wrinkle(u - 0.245 + 0.028 * np.sin(3.0 * a - 0.4 * j), 0.042) * back
        + waist_gather * (0.0082 * _wrinkle(a - 2.34 + 0.62 * u, 0.20)
                          + 0.0074 * _wrinkle(a - 1.28 - 0.54 * u, 0.21)
                          + 0.0060 * _wrinkle(a - 1.82 + 0.32 * u, 0.18))
        + 0.0072 * _wrinkle(u - 0.36 + 0.12 * ca * (1.0 + sa), 0.044) * back
        + 0.0065 * _wrinkle(u - 0.49 - 0.22 * ca, 0.042) * _gauss(ca - 0.15, 0.58) * back
        + 0.0058 * _wrinkle(u - 0.57 + 0.24 * ca, 0.042) * _gauss(ca + 0.20, 0.58) * back
        + 0.0022 * np.sin(11.0 * a + 8.0 * u + j) * _smooth(u * 6.0) * _smooth((0.92 - u) * 8.0)
    )
    wear = (
        0.18 * _gauss(yoke_line, 0.010) * back
        + 0.18 * _gauss(u - 0.10, 0.05) * back
        + (0.48 if j == 0 else 0.28) * _gauss(ca - 0.04, 0.22) * _gauss(u - 0.54, 0.25) * back
        + 0.18 * _gauss(a - 2.52, 0.36) * _gauss(u - 0.26, 0.18) * back
        + 0.12 * _gauss(u - 0.88, 0.04) * back
    )

    def shirt_at(f):
        p = K.pose(j, f)
        centers, tang, y_ax, z_ax = _spine_curve(p, u[:, 0])
        # Real pose-driven dynamic diagonal tension folds
        pro = p['scapula_l'] / 0.05  # roughly -0.5 .. +1.2
        tw = p['spine_twist']        # radians
        g = K.gust(f, j)

        left_mask = _smooth((ca - 0.15) / 0.65) * _smooth((u - 0.45) / 0.35) * _smooth((0.96 - u) / 0.12)
        right_mask = _smooth((-ca - 0.15) / 0.65) * _smooth((u - 0.45) / 0.35) * _smooth((0.96 - u) / 0.12)

        # Soft rolling diagonal tension creases actively evolving with reach, pressure & twist
        diag_l = u - 0.43 - 0.35 * ca - 0.065 * pro - 0.18 * tw
        diag_r = u - 0.47 + 0.31 * ca + 0.055 * pro + 0.15 * tw
        dyn_d = (
            (0.0085 + 0.0055 * max(0.0, pro)) * _wrinkle(diag_l, 0.044) * _gauss(ca - 0.45, 0.60) * back
            + (0.0065 + 0.0040 * max(0.0, -pro)) * _wrinkle(diag_l + 0.115, 0.040) * _gauss(ca - 0.28, 0.55) * back
            + (0.0080 + 0.0048 * p['brace_load']) * _wrinkle(diag_r, 0.046) * _gauss(ca + 0.48, 0.55) * back
            + 0.0055 * _wrinkle(diag_r + 0.125, 0.038) * _gauss(ca + 0.55, 0.50) * back
            + 0.0050 * _wrinkle(u - 0.58 + 0.24 * ca - 0.10 * tw, 0.038) * _gauss(ca - 0.2, 0.48) * back
            + 0.0050 * _wrinkle(u - 0.24 + 0.08 * tw * ca, 0.038) * _gauss(sa - 0.6, 0.72)
            + 0.0022 * g * _gauss(u - 0.24, 0.20) * back * np.sin(12.0 * u + 4.0 * a - 0.26 * f + j)
        )
        dyn_d = 0.013 * np.tanh(dyn_d / 0.013)
        d = (base_d + dyn_d) * _smooth((0.97 - u) * 14.0) * _smooth((u + 0.03) * 14.0)
        # Two gentle Laplacian passes -> crisp woven cotton pleats with zero isolated dimples
        for _ in range(2):
            d_u = 0.5 * (np.roll(d, 1, axis=0) + np.roll(d, -1, axis=0))
            d_u[0], d_u[-1] = d[0], d[-1]
            d_a = 0.5 * (np.roll(d, 1, axis=1) + np.roll(d, -1, axis=1))
            d = 0.68 * d + 0.16 * d_u + 0.16 * d_a

        # Add gentle draped ease at Celery's lower back hem (softly following belt/hips)
        if j == 1:
            hem_ease = _smooth((0.30 - u) / 0.26) * back * _gauss(a - 1.85, 0.75)
            d = d + hem_ease * (0.012 + 0.006 * g + 0.004 * np.cos(7.0 * a - 6.0 * u - 0.22 * f))

        # Assemble 3D world-apron surface from spine curve
        y_rad = (ry + d) * ca
        z_rad = h_off + (rz + d) * sa
        pts = (
            centers[:, None, :]
            + y_rad[..., None] * y_ax[:, None, :]
            + z_rad[..., None] * z_ax[:, None, :]
        )
        # Pull shoulder zones cleanly toward the true animated scapula positions
        sh_l_off = p['left'][0] - (p['chest'] + p['chest_frame'][:, 1] * 0.195)
        sh_r_off = p['right'][0] - (p['chest'] - p['chest_frame'][:, 1] * 0.195)
        pts += left_mask[..., None] * sh_l_off[None, None, :] * 0.65
        pts += right_mask[..., None] * sh_r_off[None, None, :] * 0.65
        return pts

    _make_surface(f'CREW_Rig_Shirt_{member}', mat, shirt_at, member, wear=wear)

    # Yoke piping seam riding cleanly on the shirt surface
    def yoke_fn(f):
        v = shirt_at(f)
        ids = np.arange(8, 42)
        aa = ids * tau / na
        uu = (0.76 - 0.03 * (1.0 - np.sin(aa))) * (nu - 1)
        i0 = np.clip(uu.astype(int), 0, nu - 2)
        w = (uu - i0)[:, None]
        pts = (1.0 - w) * v[i0, ids] + w * v[i0 + 1, ids]
        return _tube(pts, 0.0012, 6, guide=X)
    _make_surface(f'CREW_Rig_Yoke_{member}', mat, yoke_fn, member, weave=False)

    # Snug, fitted 1973 turned-down shirt collar hugging the continuous neck cleanly & lying flat on the yoke
    uc, ac = np.meshgrid(np.linspace(0.0, 1.0, 22), np.linspace(-0.92, pi + 0.92, 60), indexing='ij')
    rx_c, ry_c, rz_c = _interp(uc, [
        (0.00, -0.022, 0.064, 0.060),
        (0.26,  0.006, 0.063, 0.059),
        (0.45,  0.022, 0.067, 0.063),
        (0.58,  0.022, 0.073, 0.068),
        (0.80,  0.000, 0.082, 0.075),
        (1.00, -0.020, 0.086, 0.078),
    ])
    tip_c = _smooth((uc - 0.46) * 2.2)
    front_c = _smooth((-np.sin(ac) + 0.15) * 1.4)

    def collar_at(f):
        p = K.pose(j, f)
        # Seat collar cleanly around the continuous neck_base opening (zero shadow ring)
        base_pos = p['neck_base'] + p['chest_frame'][:, 0] * 0.002
        M_c = p['chest_frame']
        M_h = p['head_frame']
        cx = rx_c - 0.040 * tip_c * front_c + 0.005 * np.cos(ac)
        cy = (ry_c + 0.0018 * np.sin(5.0 * ac)) * np.cos(ac)
        cz = (rz_c + 0.0022 * tip_c * np.sin(4.0 * ac)) * np.sin(ac) - 0.010 * tip_c * front_c
        local = np.stack([cx, cy, cz], axis=-1)
        w_h = (0.26 * _smooth((uc - 0.18) / 0.55))[..., None]
        pts_c = base_pos[None, None, :] + local @ M_c.T
        pts_h = base_pos[None, None, :] + local @ M_h.T
        return pts_c * (1.0 - w_h) + pts_h * w_h

    _make_surface(
        f'CREW_Rig_Collar_{member}', mat, collar_at, member,
        loop=False, flip=True, thick=0.0016,
        wear=0.12 * _gauss(uc - 0.50, 0.22) + 0.10 * _gauss(uc - 0.94, 0.05),
    )

    # ---- SEAMLESS ROUNDED DELTOID SHORT SLEEVES ----
    # Chalk right arm (k=-1) & Celery both arms (k=-1, k=+1)
    short_sides = (-1,) if j == 0 else (-1, 1)
    for k in short_sides:
        _build_short_sleeve(j, k, member, mat)

    # Chalk left arm (k=+1): full rolled-up working sleeve connected cleanly to CREW_LeftCuff
    if j == 0:
        _build_working_sleeve()


def _build_short_sleeve(j, k, member, mat):
    """Rounded anatomical deltoid-hugging short sleeve with seamless armhole tuck.
    """
    side_tag = 'R' if k < 0 else 'L'
    nu, na = 56, 56
    u, a = np.meshgrid(np.linspace(0.0, 1.0, nu), np.linspace(0.0, tau, na, endpoint=False), indexing='ij')
    ca, sa = np.cos(a), np.sin(a)

    # Closed, seamless rounded anatomical deltoid cap (r_prof(0)=0.001 + caps=True ->
    # COMPLETELY eliminates the open black pinhole on Celery's far shoulder at f69..f83)
    r_prof, = _interp(u, [
        (0.00, 0.0005),
        (0.06, 0.044),
        (0.14, 0.065),
        (0.26, 0.071),
        (0.45, 0.069),
        (0.68, 0.066),
        (0.88, 0.065),
        (0.95, 0.064),
        (1.00, 0.066),
    ])
    cuff_seam = _gauss(u - 0.91, 0.016)
    arm_seam = _gauss(u - 0.22, 0.018)

    # Organic cotton compression folds & gravity hem drape (kills rigid tube silhouette)
    d_static = (
        0.0085 * _wrinkle(u - 0.42 + 0.14 * ca - 0.06 * sa, 0.032) * (0.65 + 0.35 * ca)
        + 0.0080 * _wrinkle(u - 0.58 - 0.11 * ca + 0.08 * sa, 0.030)
        + 0.0072 * _wrinkle(u - 0.74 + 0.09 * sa - 0.06 * ca, 0.026)
        + 0.0065 * _wrinkle(u - 0.85 - 0.05 * ca, 0.022)
        + 0.0062 * _wrinkle(a - 1.85 + 0.65 * u, 0.17) * _smooth((u - 0.20) * 3.0)
        + 0.0055 * _wrinkle(a - 2.65 + 0.55 * u, 0.15) * _smooth((u - 0.26) * 3.0)
        + 0.0034 * np.sin(5.0 * a + 5.0 * u + j + k) * _smooth(u * 4.0)
        # Soft turned-up cuff roll right at hem (u=0.90..1.0)
        + 0.0038 * _gauss(u - 0.945, 0.026)
        - 0.0030 * cuff_seam
        - 0.0018 * arm_seam
    ) * _smooth((u - 0.10) * 6.0)

    def sleeve_at(f):
        p = K.pose(j, f)
        sh, el, wr = p['right'] if k < 0 else p['left']
        arm_dir = _unit(el - sh)
        # Stable shoulder-space radial basis transported from chest_frame (no twisting/spiraling)
        M_ch = p['chest_frame']
        # Guide axis points toward chest spine (+X) projected perpendicular to humerus
        guide = M_ch[:, 0]
        ax_x = _unit(guide - np.dot(guide, arm_dir) * arm_dir)
        ax_y = _unit(np.cross(arm_dir, ax_x))
        # Ensure +ax_y points toward the back/top of the shoulder (+chest_z)
        if np.dot(ax_y, M_ch[:, 2]) < 0.0:
            ax_y = -ax_y
            ax_x = -ax_x

        # Shorter tailored short-sleeve hem (~0.200m, cleanly above elbow -> clear forearm + open hand)
        sl_len = 0.198 if (j == 0 or k < 0) else 0.215
        # Start slightly medial-superior inside the shirt shoulder slope so there is zero slit
        inward = -k * M_ch[:, 1]
        up_back = M_ch[:, 2]

        z_along = -0.022 + (sl_len + 0.022) * u
        under_side = np.maximum(0.0, np.sum((ca[..., None] * ax_x + sa[..., None] * ax_y) * (-up_back), axis=-1))
        cap_blend = _smooth((0.36 - u) / 0.30)

        # Gentle breeze ripple + realistic gravity droop on the lower side of the open sleeve cuff
        g = K.gust(f, j)
        flutter = (u ** 2.2) * (0.0026 * g * np.sin(5.0 * a - 0.32 * f + k))
        # Stronger pose-driven crease pinching across the inner elbow/armpit
        flex = max(0.0, 1.0 - float(np.dot(arm_dir, _unit(wr - el))))
        dyn = (0.0062 * flex * _wrinkle(u - 0.62 - 0.10 * sa, 0.036) * _smooth(u * 3.0)
               + 0.0048 * flex * _wrinkle(u - 0.78 + 0.08 * ca, 0.030) * _smooth(u * 3.0))

        rad = r_prof + d_static + dyn + flutter
        # Guaranteed minimum radial clearance over the ~50mm biceps/triceps skin (zero poke-through)
        rad = np.maximum(rad, 0.0615 * _smooth((u - 0.14) / 0.16))
        # Soft elliptical compression + gravity sag along -Z at the sleeve opening (kills rigid tube)
        rad_y = rad * (1.0 - 0.15 * cap_blend * np.maximum(0.0, sa) - 0.04 * _smooth((u - 0.55) / 0.45) * np.cos(2.0 * a))
        rad_x = rad * (1.0 + 0.07 * cap_blend + 0.04 * _smooth((u - 0.55) / 0.45) * np.sin(2.0 * a))

        pts = (
            sh[None, None, :]
            + z_along[..., None] * arm_dir
            + (rad_x * ca)[..., None] * ax_x
            + (rad_y * sa)[..., None] * ax_y
        )
        # Soft gravity sag on loose lower hem edge (bounded so inner bicep stays >=8mm clear of skin)
        sag = (0.005 * _smooth((u - 0.52) / 0.48) * (0.4 + 0.6 * under_side))[..., None]
        pts -= sag * Z
        # Tuck closed cap seamlessly inside shoulder yoke (zero pinhole or protruding cap above collar)
        pts += (cap_blend * (0.038 + 0.016 * under_side))[..., None] * inward
        pts -= (cap_blend * 0.008 * (1.0 - under_side))[..., None] * up_back
        return pts

    wear = 0.14 * arm_seam + 0.16 * cuff_seam + 0.09 * _gauss(u - 0.78, 0.08)
    _make_surface(f'CREW_Rig_ShortSleeve_{member}_{side_tag}', mat, sleeve_at, member, wear=wear, thick=0.0014)


def _build_working_sleeve():
    """Chalk's left rolled-up sleeve following exact 2-bone IK shoulder -> elbow -> cuff."""
    nu, na = 88, 64
    u, a = np.meshgrid(np.linspace(0.0, 1.0, nu), np.linspace(0.0, tau, na, endpoint=False), indexing='ij')
    ca, sa = np.cos(a), np.sin(a)
    # Parameter t: 0 at shoulder cap -> 1 at cuff (trimmed deltoid cap tucked cleanly inside yoke)
    r_prof, = _interp(u, [
        (0.00, 0.002),
        (0.06, 0.042),
        (0.14, 0.063),
        (0.26, 0.069),
        (0.48, 0.068),
        (0.68, 0.066),
        (0.84, 0.063),
        (0.94, 0.059),
        (1.00, 0.054),
    ])
    d_base = (
        0.0040 * _wrinkle(u - 0.45 + 0.07 * ca, 0.032)
        + 0.0046 * _wrinkle(u - 0.68 - 0.05 * sa, 0.028)
        + 0.0052 * _wrinkle(u - 0.84 + 0.03 * np.cos(3.0 * a), 0.022)
        + 0.0016 * np.sin(6.0 * a + 9.0 * u) * _smooth(u * 6.0)
    ) * _smooth((u - 0.08) * 8.0) * _smooth((0.97 - u) * 18.0)

    def sleeve_at(f):
        p = K.pose(0, f)
        sh, el, wl = p['left']
        cuff = p['cuff']
        M_ch = p['chest_frame']
        g = _unit(el - sh)
        h = _unit(wl - el)
        l_up = float(np.linalg.norm(el - sh))
        l_cf = float(np.linalg.norm(cuff - el))
        total = l_up + l_cf

        # Smooth rounded elbow bend along arc-length s in [-0.016 .. total] (NO shoulder ball at f42)
        s_lin = -0.016 + (total + 0.016) * u[:, 0]
        s_el = s_lin - l_up
        off = 0.078
        bend = np.where(s_el < -off, 0.0, np.where(s_el > off, s_el, (s_el + off) ** 2 / (4.0 * off)))
        center = el[None, :] + s_el[:, None] * g[None, :] + bend[:, None] * (h - g)[None, :]
        ratio = _smooth(np.clip((s_el + off) / (2.0 * off), 0.0, 1.0))
        D = _unit((1.0 - ratio)[:, None] * g[None, :] + ratio[:, None] * h[None, :])

        V = _unit(np.cross(h, Z))
        A = _unit(np.cross(V[None, :], D))
        B = np.cross(D, A)

        radial = ca[..., None] * A[:, None, :] + sa[..., None] * B[:, None, :]
        inside = np.maximum(0.0, np.sum(radial * _unit(h - g)[None, None, :], axis=-1))
        el_bump = _gauss(s_el[:, None], 0.055)
        ease = (inside ** 2) * el_bump * (0.006 + 0.014 * (1.0 - float(np.dot(g, h))))
        gather = 0.0028 * inside * el_bump * np.cos(75.0 * s_el[:, None] + 2.0 * np.sin(4.0 * a))
        rad = r_prof + d_base - ease + gather

        pts = center[:, None, :] + rad[..., None] * radial
        # Tuck shoulder cap cleanly DOWN inside shirt shoulder yoke (kills white bulge at Chalk f42)
        cap_blend = _smooth((0.28 - u) / 0.24)
        inward = -M_ch[:, 1]
        pts += (cap_blend * 0.040)[..., None] * inward
        pts -= (cap_blend * 0.014)[..., None] * M_ch[:, 2]
        return pts

    _make_surface('CREW_Rig_WorkingSleeve_Chalk', 'CREW_Chalk', sleeve_at, 'Chalk', caps=True,
                  wear=0.09 * _gauss(u - 0.85, 0.08))


# =============================================================================
# 3. TAILORED TROUSERS (Slimmer hips/seat, zero balloon butt, reactive folds)
# =============================================================================

def _build_trousers(j, k, member):
    """Tailored 1973 work trousers from moving pelvis -> grounded knee -> ankle."""
    mat = 'CREW_Ink' if j == 0 else 'CREW_Smoke'
    side_tag = 'R' if k < 0 else 'L'
    nu, na = 112, 56
    u, a = np.meshgrid(np.linspace(0.0, 1.0, nu), np.linspace(0.0, tau, na, endpoint=False), indexing='ij')
    ca, sa = np.cos(a), np.sin(a)

    # Slim tailored seat seated flush inside leather belt (zero dark side notch under belt loops)
    breadth, = _interp(u, [
        (0.00, 0.152),
        (0.08, 0.156),
        (0.17, 0.156),
        (0.26, 0.153),
        (0.32, 0.140),
        (0.38, 0.124),
        (0.45, 0.111),
        (0.52, 0.101),
        (0.58, 0.092),
        (0.65, 0.088),
        (0.71, 0.087),
        (0.77, 0.082),
        (0.86, 0.076),
        (0.95, 0.070),
        (1.00, 0.068),
    ])

    # Tailored relaxed-fit 1973 work-trouser seat & thigh (NO tight twin-lobe spandex cleft!):
    # Smoothly bridges across the rear midline while keeping shoulders clearly wider than hips
    open_seam = _smooth((u - 0.26) / 0.16)
    # Gently smooth the midline (sa near 0) on the upper rear seat so left & right halves form
    # a single tailored draped cotton-twill trouser yoke rather than pinched twin spheres
    sa_seat = np.where(sa >= 0.0, sa, 0.18 * sa)
    shape = (1.0 - open_seam) * sa_seat + open_seam * sa
    seed = k * 1.15 + j * 2.2
    ease = _smooth((u - 0.08) * 16.0)

    # Rich, worn-in heavy-twill work-trouser folds with crisp hip/seat compression creases
    # (kills smooth/inflated hips while preserving clean silhouette)
    d_static = (
        0.0086 * _wrinkle(u - 0.15 + 0.03 * sa - 0.04 * ca, 0.020) * _gauss(ca - 0.80, 0.62) * ease
        + 0.0112 * _wrinkle(u - 0.21 + 0.04 * sa - 0.05 * ca, 0.019) * _gauss(a - 0.82, 0.90) * ease
        + 0.0110 * _wrinkle(u - 0.27 - 0.04 * np.cos(2.3 * a + seed) - 0.02 * ca, 0.018) * _gauss(a - 0.92, 0.72) * ease
        + 0.0108 * _wrinkle(u - 0.33 + 0.05 * sa + 0.05 * ca, 0.019) * _gauss(a - 1.25, 0.88) * ease
        + 0.0102 * _wrinkle(u - 0.39 + 0.05 * sa + 0.05 * ca, 0.019) * _gauss(a - 1.42, 0.85) * ease
        + 0.0096 * _wrinkle(u - 0.45 + 0.06 * ca, 0.017) * _gauss(a - 1.55, 0.82)
        + 0.0108 * _wrinkle(u - 0.51 + 0.055 * ca - 0.015 * sa, 0.017) * _gauss(a - 1.75, 0.92)
        + 0.0112 * _wrinkle(u - 0.58 + 0.075 * ca + 0.01 * k, 0.019) * _gauss(a - 1.66, 0.90)
        + 0.0092 * _wrinkle(u - 0.69 - 0.035 * ca + 0.018 * sa, 0.016) * _gauss(a - 1.48, 0.82)
        + 0.0086 * _wrinkle(u - 0.78 + 0.032 * ca + 0.015 * sa, 0.017) * _gauss(a - 1.15, 0.90)
        + 0.0080 * _wrinkle(u - 0.86 + 0.038 * np.cos(a + seed), 0.017) * _smooth((0.95 - u) * 14.0)
        + 0.0056 * _wrinkle(u - 0.93 - 0.020 * sa, 0.015) * _smooth((0.97 - u) * 18.0)
        + 0.0036 * np.sin(8.0 * a + 12.0 * u + seed) * _smooth((u - 0.16) * 6.0) * _smooth((0.95 - u) * 14.0)
    )
    # Subtle rear pocket seam crease & centre-seat dart breaking up the back-of-hip plane naturally
    d_static -= 0.0038 * _gauss(u - 0.175 - 0.018 * sa, 0.011) * _gauss(a - 0.65, 0.42) * ease
    d_static -= 0.0032 * _gauss(sa, 0.08) * _gauss(u - 0.22, 0.16) * _smooth(ca)
    sideline = pi * 0.50 + 0.06 * np.cos(8.0 * u + seed)
    seam = _gauss(a - sideline, 0.055)
    d_static -= 0.0024 * seam * ease
    d_static *= 1.0 - 0.42 * _gauss(sa, 0.16) * _gauss(u - 0.18, 0.18)

    relief = np.clip(d_static * 95.0, 0.0, 1.0) * _smooth((sa + 0.1) * 2.4)
    mud = (0.90 if k < 0 else 0.24) * _gauss(u - 0.68, 0.080) * _gauss(a - 1.85, 1.15)
    mud += 0.36 * _gauss(u - 0.73, 0.028) * _gauss(a - 1.40, 0.68)
    mud += 0.28 * _gauss(u - 0.96, 0.025)
    mud += 0.24 * _gauss(u - 0.25, 0.095) * _gauss(a - 0.85, 0.65)
    wear = mud + 0.14 * seam * ease + 0.18 * relief

    st = K.stance(j)
    knee = st['knees'][k]
    ankle = st['ankles'][k]
    calf = ankle - knee
    calf_u = _unit(calf)
    shinline = _unit(np.cross(Z, -calf)) * k
    sock_len = 0.068 + (0.012 if k < 0 else -0.010) * (1 - 2 * j)
    hem = ankle - sock_len * calf_u
    top_hem = hem + 0.054 * Z - 0.008 * calf_u
    bot_hem = hem - 0.052 * Z + 0.008 * calf_u

    # Base hip offset for reactive thigh/knee crease modulation
    hip_ref = K.pose(j, 42)['pelvis']

    def trousers_at(f):
        p = K.pose(j, f)
        h = p['pelvis']
        T = p['pelvis_frame']
        lumbar = k * T[:, 1]
        # Dynamic hip-to-knee thigh vector! Thigh pivots & compresses organically as hips move
        hip_j = h + 0.095 * lumbar
        thigh = _unit(knee - hip_j)
        outer = k * _unit(np.cross(Z, knee - hip_j))
        front = _unit(np.cross(thigh, k * outer))
        # Measure hip shift relative to knee for reactive crease compression
        hip_shift = float(np.dot(h - hip_ref, T[:, 0]))

        def pelv(x_l, z_l):
            return h + T @ np.array([x_l, 0.0, z_l])

        # Flatter, realistic draped 1973 cotton-twill trouser seat (NO spherical twin-lobe buttock)
        axis = T[:, 2]
        fwd_dir = T[:, 0]
        high_b = h + 0.112 * _unit(0.74 * axis - 0.36 * fwd_dir)
        low_b = h + 0.114 * _unit(0.36 * axis - 0.76 * fwd_dir)

        # Fixed horizontal knee forward axis (aligned along ankle->knee!) so the patella contour
        # never pinches to a triangular point when hips rock back & pitch up at f51..f77
        knee_fwd = _unit(np.array([knee[0] - ankle[0], knee[1] - ankle[1], 0.0]))

        # Blend the kneecap into the cylindrical thigh where the knee rests on the roof.
        def lp_knee(kx_o, kz_o):
            return knee + kx_o * knee_fwd + kz_o * Z

        lines = [
            (0.000, pelv(0.115,  0.112), pelv(0.115, -0.088), lumbar),
            (0.080, pelv(0.062,  0.124), pelv(0.062, -0.094), lumbar),
            (0.165, pelv(-0.004, 0.134), pelv(0.048, -0.090), lumbar),
            (0.238, high_b,              pelv(0.054, -0.068), lumbar),
            (0.285, low_b,               h + 0.064 * fwd_dir - 0.046 * Z, lumbar),
            (0.335, h - 0.138 * fwd_dir + 0.002 * Z, h + 0.078 * fwd_dir - 0.022 * Z, lumbar),
            (0.390, h - 0.116 * fwd_dir - 0.078 * Z, h + 0.108 * fwd_dir + 0.008 * Z, _unit(0.80 * lumbar + 0.20 * outer)),
            (0.436, h - 0.054 * fwd_dir - 0.112 * Z, h + 0.116 * fwd_dir + 0.020 * Z, _unit(0.48 * lumbar + 0.52 * outer)),
            (0.505, knee - 0.208 * thigh - 0.098 * front, knee - 0.208 * thigh + 0.098 * front, outer),
            (0.563, knee - 0.128 * thigh - 0.080 * front, knee - 0.128 * thigh + 0.094 * front, outer),
            (0.600, lp_knee(-0.092,  0.038), lp_knee( 0.032,  0.102), _unit(outer + shinline)),
            (0.641, lp_knee(-0.096,  0.044), lp_knee( 0.090,  0.041), shinline),
            (0.679, lp_knee(-0.104,  0.060), lp_knee( 0.082, -0.048), shinline),
            (0.719, lp_knee(-0.118,  0.079), lp_knee( 0.014, -0.082), shinline),
            (0.775, knee + 0.39 * calf + 0.080 * Z, knee + 0.31 * calf - 0.088 * Z, shinline),
            (0.845, knee + 0.58 * calf + 0.074 * Z, knee + 0.53 * calf - 0.077 * Z, shinline),
            (0.910, 0.43 * (knee + 0.58 * calf + 0.074 * Z) + 0.57 * top_hem,
                    0.43 * (knee + 0.53 * calf - 0.077 * Z) + 0.57 * bot_hem, shinline),
            (1.000, top_hem, bot_hem, shinline),
        ]
        knots = []
        for vv, bk, fw, out in lines:
            if vv <= 0.436:
                off = 0.098 * lumbar * _smooth((vv - 0.206) / 0.25)
                bk = bk + off
                fw = fw + off
            knots.append((vv, *bk, *fw, *out))
        data = np.moveaxis(_interp(u, knots), 0, -1)
        bk, fw, out = data[..., :3], data[..., 3:6], _unit(data[..., 6:])
        ax_d = (bk - fw) * 0.5
        rad_d = _unit(ax_d)
        # Strictly orthogonalize transverse axis `out` against `rad_d` across the thigh & knee
        # so the cross-section is MATHEMATICALLY guaranteed to stay a full 3D non-degenerate cylinder
        out_perp = out - np.sum(out * rad_d, axis=-1, keepdims=True) * rad_d
        out_p_norm = np.linalg.norm(out_perp, axis=-1, keepdims=True)
        out = np.where(out_p_norm > 0.25, out_perp / np.maximum(1e-9, out_p_norm), out)
        ctr = (bk + fw) * 0.5

        # Reactive folds deepen behind knee/thigh when hips rock back
        d_dyn = (
            -0.030 * hip_shift * _wrinkle(u - 0.52 + 0.05 * ca, 0.025) * _gauss(a - 1.7, 0.85)
            -0.024 * hip_shift * _wrinkle(u - 0.29 - 0.04 * sa, 0.025) * _gauss(a - 1.1, 0.80)
        )
        d = d_static + d_dyn
        v = ctr + ca[..., None] * ax_d + (breadth * shape)[..., None] * out
        v += d[..., None] * (ca[..., None] * rad_d + shape[..., None] * out)
        # Smoothly bridge the trouser seat across centre-back midline (matching vv<=0.436 exactly)
        bridge = _smooth((0.436 - u) / 0.09) * _smooth((ca - 0.16) * 1.2)
        off_b = 0.098 * _smooth((u - 0.206) / 0.25)
        v -= (off_b * bridge)[..., None] * lumbar
        v += (0.0090 * _gauss(u - 0.394, 0.103) * _gauss(a - 0.955, 0.636))[..., None] * out
        v += (0.0078 * _gauss(u - 0.804, 0.116) * _gauss(a - 0.853, 0.785))[..., None] * out
        v += (0.0066 * _gauss(u - 0.474, 0.130) * _gauss(a - 1.908, 0.650))[..., None] * rad_d
        mid_lift = (0.015 * _smooth((0.36 - u) / 0.10) * _gauss(sa, 0.24) * _smooth((ca - 0.25) * 2.0))[..., None]
        v += mid_lift * rad_d
        seamlock = (0.14 * _smooth((0.436 - u) / 0.08) * _gauss(sa, 0.10) * _smooth(ca))[..., None]
        keep = bk - (off_b + 0.001)[..., None] * lumbar + 0.012 * rad_d
        v += seamlock * (keep - v)

        # Clean grounded contact against fuselage & hatch lids (zero penetration, crisp shadow)
        flr = K.surface_h_np(v[..., 0], v[..., 1], include_clover=False)
        # Soft contact flattening under weight-bearing knee & shin
        gap = v[..., 2] - (flr + 0.0005)
        v[..., 2] = flr + 0.0005 + 0.5 * (gap + np.sqrt(gap * gap + 0.000015))
        return v

    _make_surface(f'CREW_Rig_Trousers_{member}_{side_tag}', mat, trousers_at, member, flip=(k < 0), wear=wear)

    # Turned trouser hem & crisp outseam
    def outseam_fn(f):
        v = trousers_at(f)
        ids = np.arange(10, nu - 2)
        ti = sideline[ids, 0] * na / tau
        idx = ti.astype(int)
        pts = v[ids, idx] + (ti - idx)[:, None] * (v[ids, (idx + 1) % na] - v[ids, idx])
        return _tube(pts, 0.0020, 5, guide=Y)
    _make_surface(f'CREW_Rig_Outseam_{member}_{side_tag}', mat, outseam_fn, member, weave=False)


# =============================================================================
# 4. BALL-BENT BOOTS & SOCKS (Kill plank-straight rigid boot soles)
# =============================================================================

def _reposition_and_bend_boots():
    """Move all 4 boot+sock assemblies to our exact grounded ankles and apply a
    realistic ~34 deg metatarsophalangeal (ball-of-foot) bend so toes press flat
    onto the curved roof while the sole & heel arch naturally behind!
    """
    # Map existing boot/sock objects by member & side (k=-1 is .000/.002, k=+1 is .001/.003)
    # In region_crew.py: worker(0) builds k=-1 then k=+1, then worker(1) builds k=-1 then k=+1.
    # Let's compute old ankle vs new ankle for each of the 4 feet cleanly
    boot_prefixes = (
        'CREW_Oxfords', 'CREW_Welt', 'CREW_Sole', 'CREW_Heel', 'CREW_SoleMargin',
        'CREW_Traction', 'CREW_LiftPlug', 'CREW_HalfSole', 'CREW_HighCollar',
        'CREW_BootPiping', 'CREW_Quarters', 'CREW_Topline', 'CREW_CounterSeam',
        'CREW_Backstay', 'CREW_HeelRub', 'CREW_WeltBead', 'CREW_Sock', 'CREW_SockBand',
    )

    # Identify each static boot/sock piece's nearest old ankle to group into the 4 feet
    old_ankles = []
    for j, (s, t) in enumerate((base.WORKER, base.OTHER)):
        for k in (-1, 1):
            x = s + (0.09 + 0.027 * k if not j else 0.071 - 0.036 * k)
            y = t + k * (0.218 if k < 0 else 0.185) + j * (0.033 * k - 0.026)
            foot_t = y + (k * (0.092 if k < 0 else 0.039) if not j else 0.036 + 0.063 * k)
            foot_x = x - sqrt(0.411 ** 2 - (y - foot_t) ** 2)
            an = np.array([foot_x, foot_t, base.roof(foot_t) + 0.164])
            ty = ({-1: 0.375, 1: -0.14} if not j else {-1: -0.136, 1: -0.39})[k]
            old_ankles.append((j, k, an, ty))

    # Group all boot/sock sub-objects per foot (j, k) so every sub-mesh (sole, welt,
    # traction treads, backstay, quarters, socks) gets the exact SAME shared bend & vertical seat
    groups = {}
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or not ob.name.startswith(boot_prefixes) or ob.data.shape_keys:
            continue
        ob.parent = bpy.data.objects['CREW_Apron']
        ob.matrix_parent_inverse.identity()
        ob.location = (0.0, 0.0, 0.0)
        ob.rotation_euler = (0.0, 0.0, 0.0)

        co = np.empty((len(ob.data.vertices), 3), 'f')
        ob.data.vertices.foreach_get('co', co.ravel())
        pts = co.astype(float)
        ctr = pts.mean(0)
        mem = ob.get('CREW_member')
        j_ob = 1 if mem == 'Celery' else 0
        cands = [item for item in old_ankles if item[0] == j_ob]
        j, k, old_an, old_yaw = min(cands, key=lambda it: np.linalg.norm(ctr - it[2]))
        groups.setdefault((j, k, old_yaw), []).append((ob, pts, old_an))

    for (j, k, old_yaw), items in groups.items():
        st = K.stance(j)
        new_an = st['ankles'][k]
        new_yaw = st['toe_yaw'][k]
        old_an = items[0][2]
        old_origin = old_an - np.array([0.0, 0.0, 0.164])
        new_origin = new_an - np.array([0.0, 0.0, 0.156])
        R_old = K.rot_z(old_yaw)
        R_new = K.rot_z(new_yaw)

        # Keep the sole facing away from the camera as the foot follows the ankle.
        bent_list = []
        foot_min_gap = 1e9
        for ob, pts, _ in items:
            loc = (pts - old_origin) @ R_old
            h = loc[:, 2]
            h_piv = 0.055
            toe_w = _smooth((h_piv - h) / 0.050)
            ang_toe = 0.14 * toe_w  # gentle ~8 deg toe-pad conform onto fuselage curve
            dx = loc[:, 0]
            dz = h - h_piv
            ct, st_a = np.cos(ang_toe), np.sin(ang_toe)
            nx = dx * ct - dz * st_a
            nz = h_piv + dx * st_a + dz * ct
            world = new_origin + np.stack([nx, loc[:, 1], nz], axis=-1) @ R_new.T
            bent_list.append((ob, world))
            if ob.name.startswith(('CREW_Oxfords', 'CREW_Sole', 'CREW_Welt')):
                flr = K.surface_h_np(world[:, 0], world[:, 1], include_clover=False)
                foot_min_gap = min(foot_min_gap, float((world[:, 2] - flr).min()))

        # Second pass: apply ONE shared vertical seat shift across the entire foot (zero stray treads)
        dz_shift = -(foot_min_gap - 0.0005) if foot_min_gap < 1e8 else 0.0
        for ob, world in bent_list:
            world[:, 2] += dz_shift
            flr = K.surface_h_np(world[:, 0], world[:, 1], include_clover=False)
            world[:, 2] = np.maximum(world[:, 2], flr + 0.0003)
            ob.data.vertices.foreach_set('co', world.astype('f').ravel())
            ob.data.update()


# =============================================================================
# 5. CLEAN DISTRACTING HIP FLAP & BACK POCKET SCRAP
# =============================================================================

def _calm_accessories():
    # Hide distracting crumpled pocket scrap, pale raised welt bars & whipping belt flap
    _hide_objects((
        'CREW_Kerchief', 'CREW_CheckHem',
        'CREW_JettedPocket', 'CREW_WeltShadow', 'CREW_PocketFlap', 'CREW_FlapSeam',
        'CREW_Button', 'CREW_ButtonThread', 'CREW_SeatFastening',
        'MOTION_Belt fold',
    ))


def apply():
    """Rebuild core rig empties, shirts, seamless sleeves, collars, trousers & ball-bent boots."""
    _hide_objects((
        'CREW_Shirt', 'CREW_Shirttail', 'CREW_YokeSeam', 'CREW_BoxPleat', 'CREW_BreastPocket',
        'CREW_ShortSleeve', 'CREW_SleeveEdge', 'CREW_SleeveSeam', 'CREW_HemCord', 'CREW_Armscye',
        'CREW_HemPatch', 'CREW_MendingThread',
        'CREW_WorkingSleeve', 'CREW_FelledSeam', 'CREW_FellingThread',
        'CREW_OpenCollar', 'CREW_CollarPiping', 'CREW_CollarSeam',
        'CREW_Trousers', 'CREW_Outseam', 'CREW_SeatSeam', 'CREW_TurnedHem',
    ))

    _rekey_core_rig()
    for j, member in ((0, 'Chalk'), (1, 'Celery')):
        _build_shirt_and_sleeves(j, member)
        for k in (-1, 1):
            _build_trousers(j, k, member)
    _reposition_and_bend_boots()
    _calm_accessories()
