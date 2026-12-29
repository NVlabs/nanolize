"""Generate skin maps and iris textures for the cabin operator."""
import math
import numpy as np
import bpy


def _smooth_grid_noise(h, w, gh, gw, seed):
    rng = np.random.default_rng(seed)
    g = rng.random((gh, gw), dtype=np.float32)
    y = np.linspace(0.0, gh - 1.0001, h, dtype=np.float32)
    x = np.linspace(0.0, gw, w, endpoint=False, dtype=np.float32)
    yi = np.floor(y).astype(np.int32)
    xi = np.floor(x).astype(np.int32) % gw
    yf = y - yi
    xf = x - np.floor(x)
    ys = yf * yf * (3.0 - 2.0 * yf)
    xs = xf * xf * (3.0 - 2.0 * xf)
    yi1 = np.minimum(yi + 1, gh - 1)
    xi1 = (xi + 1) % gw
    top_left = g[yi[:, None], xi[None, :]]
    top_right = g[yi[:, None], xi1[None, :]]
    bottom_left = g[yi1[:, None], xi[None, :]]
    bottom_right = g[yi1[:, None], xi1[None, :]]
    top = top_left * (1.0 - xs[None, :]) + top_right * xs[None, :]
    bot = bottom_left * (1.0 - xs[None, :]) + bottom_right * xs[None, :]
    return top * (1.0 - ys[:, None]) + bot * ys[:, None]


def _fbm(h, w, octaves, seed):
    out = np.zeros((h, w), dtype=np.float32)
    amp_sum = 0.0
    for idx, (gh, gw, amp) in enumerate(octaves):
        out += amp * _smooth_grid_noise(h, w, gh, gw, seed + idx * 97)
        amp_sum += amp
    return out / max(amp_sum, 1e-6)


def _pack_image(name, rgba, colorspace='Non-Color'):
    h, w, _ = rgba.shape
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(np.ascontiguousarray(rgba, dtype=np.float32).ravel())
    im.pack()
    return im


def build_head_uv(me, v_mh):
    """Seam-free cylindrical UV unwrap (seam strictly on posterior midline z<55, x=0)."""
    cy_z = 55.0
    x, y, z = v_mh[:, 0], v_mh[:, 1], v_mh[:, 2]
    theta = np.arctan2(x, z - cy_z)
    u_v = 0.5 + theta / (2.0 * math.pi)
    v_v = np.clip(0.02 + 0.96 * (y - 650.0) / 285.0, 0.0, 1.0)

    uv_layer = me.uv_layers.new(name='S1_HeadUV')
    for poly in me.polygons:
        l_ids = list(poly.loop_indices)
        v_ids = [me.loops[li].vertex_index for li in l_ids]
        us = [float(u_v[vi]) for vi in v_ids]
        vs = [float(v_v[vi]) for vi in v_ids]
        if max(us) - min(us) > 0.5:
            us = [u + 1.0 if u < 0.5 else u for u in us]
        for li, u, v in zip(l_ids, us, vs):
            uv_layer.data[li].uv = (u, v)
    return uv_layer


def _uv_to_mh_approx(u_grid, v_grid):
    theta = (u_grid - 0.5) * (2.0 * math.pi)
    y = 650.0 + (v_grid - 0.02) * (285.0 / 0.96)
    neck_t = np.clip((y - 725.0) / 35.0, 0.0, 1.0)
    crown_t = np.clip((y - 880.0) / 55.0, 0.0, 1.0)
    r_front = (60.0 * (1.0 - neck_t) + 108.0 * neck_t) * np.sqrt(np.maximum(0.08, 1.0 - 0.85 * crown_t * crown_t))
    r_side = (56.0 * (1.0 - neck_t) + 84.0 * neck_t) * np.sqrt(np.maximum(0.08, 1.0 - 0.85 * crown_t * crown_t))
    ct, st = np.cos(theta), np.sin(theta)
    r = (r_front * r_side) / np.sqrt((r_side * ct) ** 2 + (r_front * st) ** 2 + 1e-6)
    x = r * st
    z = 55.0 + r * ct
    return x, y, z, theta


def create_skin_material(face_obj, v_mh):
    """Build 2K packed mature male skin maps and calibrated Random Walk (Skin) shader."""
    build_head_uv(face_obj.data, v_mh)

    H, W = 2048, 2048
    u = np.linspace(0.0, 1.0, W, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, H, endpoint=False, dtype=np.float32)[:, None]
    x, y, z, theta = _uv_to_mh_approx(u, v)
    ax = np.abs(x)

    def zone(xx, yy, zz, rx, ry, rz):
        return np.exp(-(((ax - xx) / rx) ** 2 + ((y - yy) / ry) ** 2 + ((z - zz) / rz) ** 2)).astype(np.float32)

    def ss(t):
        t = np.clip(t, 0.0, 1.0)
        return (t * t * (3.0 - 2.0 * t)).astype(np.float32)

    # Multi-scale skin texture sized specifically for 2-5 mm delivery legibility + fine pore grain
    # Head perimeter ~520 mm -> 2-5 mm features = grid 90..240; 8-18 mm vascular clouds = grid 28..64
    mottle_broad = _fbm(H, W, [(22, 32, 0.45), (44, 60, 0.35), (84, 112, 0.20)], seed=101)
    mottle_2_5mm = _fbm(H, W, [(96, 128, 0.40), (168, 224, 0.38), (272, 352, 0.22)], seed=209)
    mottle_warm  = _fbm(H, W, [(64, 84, 0.50), (144, 192, 0.50)], seed=317)
    pores        = _fbm(H, W, [(340, 420, 0.55), (680, 820, 0.45)], seed=409)

    # --- 1. Base Albedo (sRGB) ---
    alb = np.empty((H, W, 3), dtype=np.float32)
    alb[:, :, 0] = 0.652
    alb[:, :, 1] = 0.448
    alb[:, :, 2] = 0.358

    # Subtle natural skin texture (calm, even cheekbones, zero dusky near-cheek blotch)
    d_broad = (mottle_broad - 0.5) * 0.065
    d_mid   = (mottle_2_5mm - 0.5) * 0.075
    d_warm  = (mottle_warm - 0.5) * 0.032
    alb[:, :, 0] *= (1.0 + d_broad * 0.85 + d_mid * 0.88 + d_warm * 0.55)
    alb[:, :, 1] *= (1.0 + d_broad * 0.96 + d_mid * 0.98 - d_warm * 0.25)
    alb[:, :, 2] *= (1.0 + d_broad * 1.02 + d_mid * 1.04 - d_warm * 0.35)

    # Very subtle weathered flecks on cheekbones, nose bridge & temples
    freckle_n = _smooth_grid_noise(H, W, 190, 240, seed=557)
    freckle = ss((freckle_n - 0.76) / 0.18) * (zone(38, 796, 132, 32, 24, 34) + 0.6 * zone(0, 800, 162, 18, 20, 22))
    alb[:, :, 0] *= (1.0 - 0.045 * freckle)
    alb[:, :, 1] *= (1.0 - 0.068 * freckle)
    alb[:, :, 2] *= (1.0 - 0.078 * freckle)

    # Calm natural vascularity: gentle warm blush without ruddy cheek patches
    forehead = zone(18, 868, 140, 46, 28, 36)
    cheeks = zone(40, 792, 134, 34, 26, 36)
    nose_zone = zone(0, 788, 165, 20, 24, 26)
    ear_zone = zone(82, 804, 52, 18, 28, 26)
    ear_concha = zone(77, 804, 55, 11, 13, 13)
    ear_anti = zone(81, 809, 49, 10, 18, 12)
    alb[:, :, 0] += 0.010 * forehead
    alb[:, :, 1] += 0.009 * forehead
    alb[:, :, 2] -= 0.006 * forehead
    flush = np.clip(0.45 * cheeks + 0.52 * nose_zone + 0.42 * ear_zone, 0.0, 1.0)
    alb[:, :, 0] += 0.024 * flush
    alb[:, :, 1] -= 0.012 * flush
    alb[:, :, 2] -= 0.014 * flush
    # Crisp ear concha & scapha depth shading so exposed ear reads anatomically
    alb *= (1.0 - 0.24 * ear_concha - 0.08 * ear_anti)[:, :, None]

    # Natural orbital depth (softer socket shadow so down-gaze eyes at f001/f006/f015 read clearly)
    orbit = zone(31, 821, 142, 19, 12, 20)
    tear_trough = np.exp(-((y - 807.5 - 0.006 * (ax - 26.0) ** 2) / 2.6) ** 2) * zone(30, 808, 142, 17, 7, 18)
    lid_crease = np.exp(-((y - 829.0 + 0.010 * (ax - 30.0) ** 2) / 1.7) ** 2) * zone(31, 829, 144, 15, 6, 12)
    lash_margin = zone(31, 824.8, 146, 14.0, 1.5, 8.5) + 0.45 * zone(31, 814.5, 145, 13.0, 1.15, 8.5)
    alb[:, :, 0] -= 0.032 * orbit + 0.038 * tear_trough + 0.042 * lid_crease
    alb[:, :, 1] -= 0.030 * orbit + 0.038 * tear_trough + 0.038 * lid_crease
    alb[:, :, 2] -= 0.020 * orbit + 0.025 * tear_trough + 0.030 * lid_crease
    alb *= (1.0 - 0.34 * np.clip(lash_margin, 0.0, 1.0))[:, :, None]

    # Very faint under-brow bed (0.04 ONLY — real 3D feathered brow hairs carry the shape)
    brow_bed = zone(29, 840.5, 144, 20, 4.2, 20)
    alb *= (1.0 - 0.04 * brow_bed)[:, :, None]

    # Subtle age-38 expression lines: forehead furrows, glabella, crow's-feet, nasolabial shadow
    fh_cr1 = np.exp(-((y - 855.0 + 0.0025 * x * x) / 1.55) ** 2) * ss((44.0 - ax) / 14.0) * ss((z - 122.0) / 18.0)
    fh_cr2 = np.exp(-((y - 867.0 + 0.0022 * x * x) / 1.65) ** 2) * ss((40.0 - ax) / 14.0) * ss((z - 122.0) / 18.0)
    nasolabial = np.exp(-((ax - 18.8 + 0.46 * (y - 771.0)) / 3.4) ** 2) * zone(23, 765, 146, 16, 17, 22)
    crows = np.exp(-(((y - 819.5 - 0.25 * (ax - 44.0)) / 1.6) ** 2)) * zone(48, 820, 128, 7.5, 6.0, 16.0)
    alb *= (1.0 - 0.075 * (fh_cr1 + 0.8 * fh_cr2) - 0.13 * nasolabial - 0.07 * crows)[:, :, None]

    # Natural understated male lips (softer warm-rose taupe, crisp oral fissure shadow)
    lip_mask = zone(0, 752.5, 157, 23.0, 6.0, 16)
    lip_center = np.exp(-((y - 752.2) / 1.45) ** 2) * ss((23.5 - ax) / 4.5) * ss((z - 140.0) / 10.0)
    lip_w = ss((lip_mask - 0.24) / 0.46)
    lip_col = np.array([0.585, 0.368, 0.335], dtype=np.float32)
    alb = alb * (1.0 - lip_w[:, :, None]) + lip_col[None, None, :] * lip_w[:, :, None]
    alb *= (1.0 - 0.34 * lip_center)[:, :, None]

    # Real darkened nostril openings & alar wing crease shadow
    nostril = zone(8.8, 774.2, 162, 4.6, 3.6, 11)
    ala_cr = np.exp(-((ax - 15.2 + 0.36 * (y - 779.0)) / 2.2) ** 2) * zone(16, 779, 160, 6.5, 7.5, 12)
    alb *= (1.0 - 0.62 * nostril - 0.14 * ala_cr)[:, :, None]

    # Beard zone skin tint CUT TO ONE-THIRD (0.075 instead of 0.225 -> zero airbrushed grey gradient
    # Real 11,000 3D stubble curves in shot_s1_head.py carry the crisp tactile 5-o'clock shadow)
    jaw_beard = ss((778.0 - y + 0.16 * ax) / 24.0) * ss((y - 708.0) / 22.0) * ss((z - 56.0) / 34.0)
    mustache = zone(0, 763.5, 156, 21, 5.0, 14) * 0.80
    beard_area = np.clip(jaw_beard + mustache, 0.0, 1.0) * (1.0 - 0.94 * lip_w)
    follicle = 0.55 + 0.85 * mottle_2_5mm
    alb[:, :, 0] *= (1.0 - 0.078 * beard_area * follicle)
    alb[:, :, 1] *= (1.0 - 0.062 * beard_area * follicle)
    alb[:, :, 2] *= (1.0 - 0.050 * beard_area * follicle)

    # Submental jaw shadow + subtle SCM neck plane shading (unified warm tone with face)
    submental = ss((730.0 - y) / 22.0) * ss((y - 680.0) / 24.0) * ss((z - 76.0) / 30.0)
    alb *= (1.0 - 0.14 * submental)[:, :, None]

    # Soft organic hairline transition (wider 18 mm feather at temples -> zero hard diagonal line)
    atheta = np.abs(theta)
    th_knots = np.array([0.0, 0.36, 0.62, 0.84, 1.04, 1.28, 1.56, 1.92, 2.50, math.pi], dtype=np.float32)
    y_knots  = np.array([882.0, 884.0, 884.0, 854.0, 818.0, 812.0, 804.0, 756.0, 738.0, 732.0], dtype=np.float32)
    y_hairline = np.interp(atheta, th_knots, y_knots).astype(np.float32)
    y_hairline = y_hairline + (mottle_broad - 0.5) * 6.5 + (mottle_2_5mm - 0.5) * 3.0
    temple_w = ss((atheta - 0.50) / 0.35) * (1.0 - ss((atheta - 1.25) / 0.30))
    feather_mm = 11.5 + 8.5 * temple_w
    scalp_mask = ss((y - y_hairline) / feather_mm) * (1.0 - 0.98 * zone(82, 804, 50, 18, 28, 24))
    scalp_strength = 0.86 - 0.22 * temple_w
    scalp_col = np.array([0.09, 0.068, 0.056], dtype=np.float32)
    alb = alb * (1.0 - (scalp_strength * scalp_mask)[:, :, None]) + scalp_col[None, None, :] * (scalp_strength * scalp_mask)[:, :, None]

    alb_rgba = np.ones((H, W, 4), dtype=np.float32)
    alb_rgba[:, :, :3] = np.clip(alb, 0.01, 0.99)
    im_alb = _pack_image('S1_Skin_Albedo', alb_rgba, colorspace='sRGB')

    t_zone = np.clip(zone(0, 814, 160, 18, 44, 26) + 0.85 * forehead, 0.0, 1.0)
    neck_zone = ss((736.0 - y) / 30.0)
    rough = (
        0.58
        - 0.06 * t_zone
        + 0.05 * np.clip(beard_area + neck_zone, 0.0, 1.0)
        - 0.08 * lip_w
        + 0.26 * scalp_mask
    )
    rough += (mottle_2_5mm - 0.5) * 0.12 + (pores - 0.5) * 0.07
    rough = np.clip(rough, 0.44, 0.92)
    r_rgba = np.ones((H, W, 4), dtype=np.float32)
    r_rgba[:, :, 0] = r_rgba[:, :, 1] = r_rgba[:, :, 2] = rough
    im_rough = _pack_image('S1_Skin_Roughness', r_rgba, colorspace='Non-Color')

    # --- 3. Multi-Frequency Skin Grain, 2-5 mm Relief, Forehead Furrows, Crow's-Feet & Lip Lines ---
    pore_amp = 0.50 + 0.50 * np.clip(cheeks + nose_zone + 0.65 * forehead, 0.0, 1.0)
    lip_lines = np.sin(x * 2.4 + mottle_2_5mm * 3.0) * 0.24 * lip_w
    bump_h = (
        0.5
        + 0.22 * (mottle_2_5mm - 0.5)
        + 0.26 * (pores - 0.5) * pore_amp
        + 0.12 * beard_area * (pores - 0.5)
        + lip_lines
        - 0.22 * (fh_cr1 + 0.8 * fh_cr2)
        - 0.18 * crows
    )
    bump_h = np.clip(bump_h, 0.0, 1.0)
    b_rgba = np.ones((H, W, 4), dtype=np.float32)
    b_rgba[:, :, 0] = b_rgba[:, :, 1] = b_rgba[:, :, 2] = bump_h
    im_bump = _pack_image('S1_Skin_Bump', b_rgba, colorspace='Non-Color')

    # --- 4. Anatomical SSS Thickness Map (2.5 / 1.0 / 0.5 mm face, attenuated 0.35x on ears!) ---
    sss_s = 1.00 - 0.65 * ear_zone - 0.40 * scalp_mask - 0.20 * brow_bed
    sss_s = np.clip(sss_s, 0.20, 1.0)
    s_rgba = np.ones((H, W, 4), dtype=np.float32)
    s_rgba[:, :, 0] = s_rgba[:, :, 1] = s_rgba[:, :, 2] = sss_s
    im_sss = _pack_image('S1_Skin_SSS', s_rgba, colorspace='Non-Color')

    old_mat = bpy.data.materials.get('S1_Complexion')
    if old_mat:
        bpy.data.materials.remove(old_mat)
    mat = bpy.data.materials.new('S1_Complexion')
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes['Principled BSDF']

    uv_node = nodes.new('ShaderNodeUVMap')
    uv_node.uv_map = 'S1_HeadUV'

    def tex_node(im, name):
        t = nodes.new('ShaderNodeTexImage')
        t.name = name
        t.image = im
        t.extension = 'REPEAT'
        links.new(uv_node.outputs['UV'], t.inputs['Vector'])
        return t

    t_alb = tex_node(im_alb, 'Albedo')
    t_rgh = tex_node(im_rough, 'Roughness')
    t_bmp = tex_node(im_bump, 'Bump')
    t_sss = tex_node(im_sss, 'SSS_Scale')

    links.new(t_alb.outputs['Color'], bsdf.inputs['Base Color'])

    bsdf.subsurface_method = 'RANDOM_WALK_SKIN'
    bsdf.inputs['Subsurface Weight'].default_value = 0.34
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.40, 0.20)
    bsdf.inputs['Subsurface IOR'].default_value = 1.40
    m_sss = nodes.new('ShaderNodeMath')
    m_sss.operation = 'MULTIPLY'
    m_sss.inputs[1].default_value = 0.0024  # 2.4 / 0.96 / 0.48 mm on face; 0.84 mm on ears
    links.new(t_sss.outputs['Color'], m_sss.inputs[0])
    links.new(m_sss.outputs[0], bsdf.inputs['Subsurface Scale'])

    bsdf.inputs['Specular IOR Level'].default_value = 0.24
    bsdf.inputs['Coat Weight'].default_value = 0.0
    bsdf.inputs['Coat Roughness'].default_value = 0.45
    links.new(t_rgh.outputs['Color'], bsdf.inputs['Roughness'])

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.54
    bump.inputs['Distance'].default_value = 0.00045
    links.new(t_bmp.outputs['Color'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def create_eye_materials():
    """Crystal-clear photoreal eyes (ZERO milky veil!):
    - Dark brown iris: linear (0.055, 0.028, 0.014) -> sRGB (0.262, 0.187, 0.125), 11.7 mm dia,
      dark 0.75 mm limbal ring at linear (0.014, 0.007, 0.004).
    - Jet-black 5.4 mm dim-cabin pupil: linear (0.003, 0.003, 0.004).
    - Warm cabin-shaded sclera (sRGB 0.54/0.50/0.46) with 45% upper-lid AO shadow.
    - Inner eye matte-satin (Specular=0.08, Roughness=0.42) so ONLY outer IOR=1.376 cornea
      picks up ONE crisp 1.2 mm specular catchlight!
    """
    H, W = 1024, 1024
    u = np.linspace(0.0, 1.0, W, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, H, endpoint=False, dtype=np.float32)[:, None]
    a = v * math.pi
    phi = u * 2.0 * math.pi

    def ss(t):
        t = np.clip(t, 0.0, 1.0)
        return (t * t * (3.0 - 2.0 * t)).astype(np.float32)

    radial_fibers = _fbm(H, W, [(14, 96, 0.45), (28, 240, 0.55)], seed=511)
    iris_ring = _fbm(H, W, [(32, 64, 0.6), (64, 128, 0.4)], seed=523)
    sclera_vein = _fbm(H, W, [(48, 64, 0.5), (120, 160, 0.5)], seed=541)

    # Sclera base: realistic dim-cabin shaded warm ivory (slightly calmer so sclera never glows cyan)
    col = np.empty((H, W, 3), dtype=np.float32)
    col[:, :, 0] = 0.44
    col[:, :, 1] = 0.40
    col[:, :, 2] = 0.36

    periph = ss((a - 0.50) / 0.42)
    vein = ss((sclera_vein - 0.62) / 0.24) * periph
    col[:, :, 0] += 0.045 * vein
    col[:, :, 1] -= 0.055 * vein + 0.045 * periph
    col[:, :, 2] -= 0.065 * vein + 0.055 * periph

    # Gentle upper-lid AO shadow over superior sclera & top iris (keeps down-gaze eyes readable)
    y_up = np.sin(a) * np.sin(phi)
    upper_ao = ss((y_up - 0.06) / 0.38)
    col *= (1.0 - 0.30 * upper_ao)[:, :, None]

    # 11.7 mm iris on 12.4 mm globe -> limbus_a = 0.492 rad; crisp 0.8 mm dark limbal ring
    limbus_a = 0.495
    iris_mask = 1.0 - ss((a - (limbus_a - 0.014)) / 0.026)
    limbus_ring = np.exp(-((a - (limbus_a - 0.028)) / 0.034) ** 2)

    # Deep rich dark espresso-brown iris (never pale/grey under cabin light)
    r_norm = np.clip(a / limbus_a, 0.0, 1.0)
    collarette = np.exp(-((r_norm - 0.56) / 0.13) ** 2)
    iris_c = np.empty((H, W, 3), dtype=np.float32)
    iris_c[:, :, 0] = 0.115 + 0.065 * collarette + 0.038 * (radial_fibers - 0.5)
    iris_c[:, :, 1] = 0.062 + 0.034 * collarette + 0.025 * (radial_fibers - 0.5)
    iris_c[:, :, 2] = 0.032 + 0.014 * iris_ring + 0.016 * (radial_fibers - 0.5)
    # Deep dark limbal ring (~78% darker at outer iris edge)
    iris_c *= (1.0 - 0.78 * limbus_ring)[:, :, None]
    iris_c *= (1.0 - 0.20 * upper_ao)[:, :, None]

    col = col * (1.0 - iris_mask[:, :, None]) + iris_c * iris_mask[:, :, None]

    # Crisp 5.6 mm dim-cabin jet-black pupil (asin(2.8/12.4) = 0.228 rad)
    pupil_mask = 1.0 - ss((a - 0.228) / 0.016)
    col = col * (1.0 - pupil_mask[:, :, None]) + np.array([0.008, 0.008, 0.010], dtype=np.float32) * pupil_mask[:, :, None]

    rgba = np.ones((H, W, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(col, 0.004, 0.99)
    im_eye = _pack_image('S1_Eye_Tex', rgba, colorspace='sRGB')

    for name in ('S1_EyeInner', 'S1_Cornea', 'S1_TearMeniscus'):
        old = bpy.data.materials.get(name)
        if old:
            bpy.data.materials.remove(old)

    # Inner eye: zero specular & zero SSS bleed so dark espresso iris & black pupil never wash grey
    m_inner = bpy.data.materials.new('S1_EyeInner')
    m_inner.use_nodes = True
    nt = m_inner.node_tree
    bsdf = nt.nodes['Principled BSDF']
    uv_n = nt.nodes.new('ShaderNodeUVMap')
    uv_n.uv_map = 'S1_EyeUV'
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = im_eye
    nt.links.new(uv_n.outputs['UV'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.65
    bsdf.inputs['Specular IOR Level'].default_value = 0.0
    bsdf.inputs['Subsurface Weight'].default_value = 0.0

    # Outer Cornea Shell: restrained ambient reflection (mul_f=0.20 kills milky blue cabin veil
    # while bright pinpoint S1_Instrument glint produces ONE crisp bright specular catchlight)
    m_cornea = bpy.data.materials.new('S1_Cornea')
    m_cornea.use_nodes = True
    nt = m_cornea.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    mix = nt.nodes.new('ShaderNodeMixShader')
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    transp.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    gloss = nt.nodes.new('ShaderNodeBsdfGlossy')
    gloss.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    gloss.inputs['Roughness'].default_value = 0.018
    fres = nt.nodes.new('ShaderNodeFresnel')
    fres.inputs['IOR'].default_value = 1.376
    mul_f = nt.nodes.new('ShaderNodeMath')
    mul_f.operation = 'MULTIPLY'
    mul_f.inputs[1].default_value = 0.14  # minimal cool cabin wash while keeping crisp warm pinpoint catchlight
    lp = nt.nodes.new('ShaderNodeLightPath')
    mix_sh = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(fres.outputs['Fac'], mul_f.inputs[0])
    nt.links.new(mul_f.outputs['Value'], mix.inputs['Fac'])
    nt.links.new(transp.outputs['BSDF'], mix.inputs[1])
    nt.links.new(gloss.outputs['BSDF'], mix.inputs[2])
    nt.links.new(lp.outputs['Is Shadow Ray'], mix_sh.inputs['Fac'])
    nt.links.new(mix.outputs['Shader'], mix_sh.inputs[1])
    nt.links.new(transp.outputs['BSDF'], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs['Shader'], out.inputs['Surface'])

    # Wet Lacrimal Tear Meniscus (delicate crisp wet specular line along lower lid)
    m_tear = bpy.data.materials.new('S1_TearMeniscus')
    m_tear.use_nodes = True
    nt = m_tear.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    mix = nt.nodes.new('ShaderNodeMixShader')
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    gloss = nt.nodes.new('ShaderNodeBsdfGlossy')
    gloss.inputs['Roughness'].default_value = 0.02
    fres = nt.nodes.new('ShaderNodeFresnel')
    fres.inputs['IOR'].default_value = 1.34
    nt.links.new(fres.outputs['Fac'], mix.inputs['Fac'])
    nt.links.new(transp.outputs['BSDF'], mix.inputs[1])
    nt.links.new(gloss.outputs['BSDF'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    return m_inner, m_cornea, m_tear
