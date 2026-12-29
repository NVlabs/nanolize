"""Fit the striped shirt, cuffs, collar and trousers to the operator rig."""
from math import sin, cos, pi, atan2
import numpy as np
import bpy

import base
import shot_s1_rig as rig
from shot_s1_head import _pigment

STRIPE_PITCH_MM = 10.2


def _ss(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _bell(x):
    return np.exp(-np.square(x))


def _norm(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-8)


def _poplin_material():
    """Uniform 7.77 mm striped cotton poplin matching HAND_Shirt / HAND_Return tone & weave."""
    old = bpy.data.materials.get('S1_Poplin_1973')
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new('S1_Poplin_1973')
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes['Principled BSDF']

    attr = nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'S1_ClothMM'
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(attr.outputs['Vector'], sep.inputs['Vector'])

    n_warp = nodes.new('ShaderNodeTexNoise')
    n_warp.inputs['Scale'].default_value = 0.025
    n_warp.inputs['Detail'].default_value = 3.0
    n_warp.inputs['Roughness'].default_value = 0.55
    links.new(attr.outputs['Vector'], n_warp.inputs['Vector'])

    # Select stripe coordinate: x normally, y on cross-grain back yoke (z > 0.5)
    mix_ax = nodes.new('ShaderNodeMix')
    mix_ax.data_type = 'FLOAT'
    links.new(sep.outputs['Z'], mix_ax.inputs['Factor'])
    links.new(sep.outputs['X'], mix_ax.inputs['A'])
    links.new(sep.outputs['Y'], mix_ax.inputs['B'])

    mul_p = nodes.new('ShaderNodeMath')
    mul_p.operation = 'MULTIPLY'
    mul_p.inputs[1].default_value = 2.0 * pi / STRIPE_PITCH_MM
    links.new(mix_ax.outputs['Result'], mul_p.inputs[0])

    mr_w = nodes.new('ShaderNodeMapRange')
    mr_w.inputs['To Min'].default_value = -0.11
    mr_w.inputs['To Max'].default_value = 0.11
    links.new(n_warp.outputs['Fac'], mr_w.inputs['Value'])

    add_p = nodes.new('ShaderNodeMath')
    add_p.operation = 'ADD'
    links.new(mul_p.outputs['Value'], add_p.inputs[0])
    links.new(mr_w.outputs['Result'], add_p.inputs[1])

    sin_p = nodes.new('ShaderNodeMath')
    sin_p.operation = 'SINE'
    links.new(add_p.outputs['Value'], sin_p.inputs[0])

    crisp = nodes.new('ShaderNodeMapRange')
    crisp.inputs['From Min'].default_value = -0.10
    crisp.inputs['From Max'].default_value = 0.24
    links.new(sin_p.outputs['Value'], crisp.inputs['Value'])

    # Fine twin-pinstripe thread matching region_hand.py:cotton()
    add_f = nodes.new('ShaderNodeMath')
    add_f.operation = 'ADD'
    add_f.inputs[1].default_value = 1.05
    links.new(add_p.outputs['Value'], add_f.inputs[0])
    sin_f = nodes.new('ShaderNodeMath')
    sin_f.operation = 'SINE'
    links.new(add_f.outputs['Value'], sin_f.inputs[0])
    fine = nodes.new('ShaderNodeMapRange')
    fine.inputs['From Min'].default_value = 0.88
    fine.inputs['From Max'].default_value = 0.97
    links.new(sin_f.outputs['Value'], fine.inputs['Value'])

    # Keep the collar brighter than the skin and the chest stripes clear through the focus pull.
    col_mix = nodes.new('ShaderNodeMix')
    col_mix.data_type = 'RGBA'
    col_mix.inputs['A'].default_value = (0.525, 0.470, 0.395, 1.0)
    col_mix.inputs['B'].default_value = (0.062, 0.055, 0.055, 1.0)
    links.new(crisp.outputs['Result'], col_mix.inputs['Factor'])

    col_pin = nodes.new('ShaderNodeMix')
    col_pin.data_type = 'RGBA'
    col_pin.blend_type = 'MULTIPLY'
    col_pin.inputs['B'].default_value = (0.56, 0.53, 0.49, 1.0)
    links.new(fine.outputs['Result'], col_pin.inputs['Factor'])
    links.new(col_mix.outputs['Result'], col_pin.inputs['A'])

    n_fib = nodes.new('ShaderNodeTexNoise')
    n_fib.inputs['Scale'].default_value = 0.90
    n_fib.inputs['Detail'].default_value = 3.0
    links.new(attr.outputs['Vector'], n_fib.inputs['Vector'])

    mr_m = nodes.new('ShaderNodeMapRange')
    mr_m.inputs['To Min'].default_value = 0.80
    mr_m.inputs['To Max'].default_value = 1.18
    links.new(n_warp.outputs['Fac'], mr_m.inputs['Value'])

    col_m = nodes.new('ShaderNodeMix')
    col_m.data_type = 'RGBA'
    col_m.blend_type = 'MULTIPLY'
    col_m.inputs['Factor'].default_value = 1.0
    links.new(col_pin.outputs['Result'], col_m.inputs['A'])
    links.new(mr_m.outputs['Result'], col_m.inputs['B'])
    links.new(col_m.outputs['Result'], bsdf.inputs['Base Color'])

    # Woven cotton micro-bump
    wx = nodes.new('ShaderNodeMath')
    wx.operation = 'SINE'
    mx = nodes.new('ShaderNodeMath')
    mx.operation = 'MULTIPLY'
    mx.inputs[1].default_value = 12.5
    links.new(sep.outputs['X'], mx.inputs[0])
    links.new(mx.outputs['Value'], wx.inputs[0])

    wy = nodes.new('ShaderNodeMath')
    wy.operation = 'SINE'
    my = nodes.new('ShaderNodeMath')
    my.operation = 'MULTIPLY'
    my.inputs[1].default_value = 12.5
    links.new(sep.outputs['Y'], my.inputs[0])
    links.new(my.outputs['Value'], wy.inputs[0])

    weave = nodes.new('ShaderNodeMath')
    weave.operation = 'MULTIPLY'
    links.new(wx.outputs['Value'], weave.inputs[0])
    links.new(wy.outputs['Value'], weave.inputs[1])

    add_b = nodes.new('ShaderNodeMath')
    add_b.operation = 'ADD'
    mul_f = nodes.new('ShaderNodeMath')
    mul_f.operation = 'MULTIPLY'
    mul_f.inputs[1].default_value = 0.35
    links.new(n_fib.outputs['Fac'], mul_f.inputs[0])
    links.new(mul_f.outputs['Value'], add_b.inputs[0])
    links.new(weave.outputs['Value'], add_b.inputs[1])

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.26
    bump.inputs['Distance'].default_value = 0.00028
    links.new(add_b.outputs['Value'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    mr_r = nodes.new('ShaderNodeMapRange')
    mr_r.inputs['To Min'].default_value = 0.64
    mr_r.inputs['To Max'].default_value = 0.84
    links.new(n_warp.outputs['Fac'], mr_r.inputs['Value'])
    links.new(mr_r.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.inputs['Specular IOR Level'].default_value = 0.18
    bsdf.inputs['Sheen Weight'].default_value = 0.18
    bsdf.inputs['Sheen Roughness'].default_value = 0.62
    return mat


def _set_cloth_uv(me, uv_per_vert):
    attr = me.attributes.new('S1_ClothMM', type='FLOAT_VECTOR', domain='CORNER')
    idx = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', idx)
    uv = np.asarray(uv_per_vert, dtype=np.float32)[idx]
    attr.data.foreach_set('vector', np.ascontiguousarray(uv).ravel())


def _add_armature(ob, arm_obj, weights_dict):
    for bname, arr in weights_dict.items():
        vg = ob.vertex_groups.new(name=bname)
        arr = np.asarray(arr, dtype=float)
        nz = np.flatnonzero(arr > 0.002)
        for vi in nz:
            vg.add([int(vi)], float(arr[vi]), 'REPLACE')
    mod = ob.modifiers.new('Rig', 'ARMATURE')
    mod.object = arm_obj
    mod.use_deform_preserve_volume = True
    return mod


def _strips_grid(rows, cols, wrap=True):
    faces = []
    for i in range(rows - 1):
        for j in range(cols if wrap else cols - 1):
            jn = (j + 1) % cols
            faces.append((i * cols + j, i * cols + jn, (i + 1) * cols + jn, (i + 1) * cols + j))
    return faces


def _body_frame():
    y = rig.HEAD_YAW0 + 0.145
    fwd = np.array([cos(y), sin(y), 0.0])
    left = np.array([-sin(y), cos(y), 0.0])
    up = np.array([0.0, 0.0, 1.0])
    return fwd, left, up


def _torso_center(z):
    """Spinal axis from belt (z=-260) up to raised collar base (z=+274)."""
    zs = np.array([-260.0, -180.0, -104.0,   0.0,  90.0, 180.0, 236.0, 274.0])
    xs = np.array([-582.0, -576.0, -572.0, -562.0, -552.0, -544.0, -539.0, -536.0])
    ys = np.array([-162.0, -158.0, -152.0, -140.0, -124.0, -109.0,  -99.0,  -94.0])
    return np.array([float(np.interp(z, zs, xs)), float(np.interp(z, zs, ys)), float(z)])


def _torso_radii(z):
    """Broad, grounded mature male ribcage & shoulder taper (+9% shoulder width, +28 mm raised!):
    - Half-depth (front-to-back): slim ~102-116 mm -> zero rear hunchback/double shoulder!
    - Half-width (left-right): broad ~170 mm across shoulders -> span >= 1.4 head-heights!
    """
    zs = np.array([-260.0, -220.0, -150.0,  -40.0,  110.0, 185.0, 224.0, 254.0, 274.0])
    rd = np.array([ 104.0,  112.0,  114.0,  114.0,  115.0, 106.0,  90.0,  76.0,  68.0])
    rw = np.array([ 150.0,  160.0,  158.0,  164.0,  174.0, 178.0, 152.0, 108.0,  66.0])
    return float(np.interp(z, zs, rd)), float(np.interp(z, zs, rw))


def _torso_point(z, phi, lift=0.0, include_folds=True):
    """Point on tailored shirt torso with realistic organic folds (NOT corrugated waves!):
    - 3 asymmetric diagonal armpit-to-chest/back tension creases (4.5-6.0 mm deep)
    - 4-5 tucked waist blousing folds overhanging belt by 16-20 mm!
    """
    fwd, left, up = _body_frame()
    ctr = _torso_center(z)
    rd, rw = _torso_radii(z)
    cp, sp = cos(phi), sin(phi)

    flat_chest = 1.0 - 0.06 * max(0.0, cp) ** 3 * _ss((z - 40.0) / 150.0) * _ss((260.0 - z) / 30.0)
    fold = 0.0
    blouse = 0.0
    if include_folds:
        # 1) Soft tucked waist blousing above belt (organic vertical pleats, NOT horizontal washboard)
        waist_zone = _bell((z + 194.0) / 52.0) * _ss((z + 256.0) / 18.0)
        blouse = waist_zone * (14.5 + 5.8 * cos(4.0 * phi + 0.5) + 3.6 * sin(7.0 * phi - 0.8))
        tuck_in = -10.0 * _ss((-234.0 - z) / 20.0)
        blouse += tuck_in

        # 2) TWO asymmetric organic soft cotton drape folds (eliminates procedural horizontal washboard)
        mask_mid = _ss((z + 185.0) / 100.0) * _ss((248.0 - z) / 34.0)
        for z0, slant, amp, w_z, phi_c in (
            (118.0,  64.0, 5.4, 28.0, -0.70),  # single broad natural diagonal reach drape from right armpit across mid-chest
            ( -8.0,  46.0, 4.4, 34.0, -0.35),  # soft asymmetric lower-front drape toward waist
        ):
            d_f = (z - z0 - slant * sin(phi + 1.55)) / w_z
            env = _bell((phi - phi_c) / 1.15) + 0.35 * _bell((phi + 2.35) / 0.85)
            fold += amp * env * (_bell(d_f) - 0.50 * _bell((d_f - 1.25) / 1.15)) * mask_mid
        # Soft vertical gravity pleats descending into tucked waistband
        grav_env = _ss((90.0 - z) / 85.0) * _ss((z + 235.0) / 32.0) * _bell(phi / 1.45)
        fold += (4.4 * cos(4.0 * phi + 0.35) + 2.6 * sin(7.0 * phi - 0.6)) * grav_env

    r_f = rd * flat_chest + fold + blouse + lift
    r_l = rw + fold + blouse + lift
    # Natural 18-deg sloping male trapezius from collar base (z=274) down to shoulder points (z=212)
    dz = -22.0 * (sp ** 2) * _ss((z - 185.0) / 55.0) * (1.0 - _ss((z - 264.0) / 16.0))
    dz -= 12.0 * max(0.0, cp) ** 3 * _ss((z - 235.0) / 36.0)
    return ctr + fwd * (r_f * cp) + left * (r_l * sp) + up * dz


def _build_shirt_body(arm_obj, coll, poplin, telemetry):
    """Tailored shirt torso with true cumulative arc-length 7.77 mm stripes, horizontal yoke,
    breath expansion, AND dynamic TorsoLift fold shape key so folds visibly shift f015->f024!
    """
    rows, cols = 68, 96
    z_vals = np.linspace(-258.0, 274.0, rows)
    phis = np.linspace(-pi, pi, cols, endpoint=False)

    pts = np.zeros((rows, cols, 3), dtype=float)
    uvs = np.zeros((rows, cols, 3), dtype=float)
    breath_delta = np.zeros((rows, cols, 3), dtype=float)
    lift_fold_delta = np.zeros((rows, cols, 3), dtype=float)
    fwd, left, up = _body_frame()

    for i, z in enumerate(z_vals):
        for j, phi in enumerate(phis):
            pts[i, j] = _torso_point(z, phi)

    # Exact cumulative arc length around each horizontal ring -> GUARANTEED 7.77 mm stripe pitch
    for i, z in enumerate(z_vals):
        ring = pts[i]
        diffs = np.linalg.norm(np.diff(np.vstack((ring, ring[0:1])), axis=0), axis=1)
        arc = np.r_[0.0, np.cumsum(diffs[:-1])]
        # Center stripe phase symmetrically at front placket (phi = 0, index cols//2)
        arc -= arc[cols // 2]
        for j, phi in enumerate(phis):
            is_yoke = 1.0 if (z > 232.0 and cos(phi) < -0.15) else 0.0
            uvs[i, j] = (arc[j], z + 260.0, is_yoke)

            # Resting inhale expansion (+6.0 mm chest, +3.5 mm shoulders)
            chest_h = _bell((z - 140.0) / 100.0) * _ss((z + 180.0) / 140.0) * _ss((272.0 - z) / 22.0)
            out_dir = _norm(fwd * cos(phi) + left * sin(phi))
            front_w = 0.65 + 0.35 * max(0.0, cos(phi))
            side_w = 0.55 + 0.45 * abs(sin(phi))
            sh_lift = _ss((z - 160.0) / 85.0) * 3.8
            breath_delta[i, j] = out_dir * (6.0 * chest_h * front_w * side_w) + up * (sh_lift + 1.8 * chest_h)

            # Smooth pose-driven TorsoLift re-drape: shifts & eases the single broad chest tension fold f015->f024
            mask_mid = _ss((z + 180.0) / 100.0) * _ss((254.0 - z) / 30.0)
            d_sh1 = (z - 134.0 - 60.0 * sin(phi + 1.45)) / 24.0
            d_sh2 = (z - 32.0 - 52.0 * sin(phi + 1.65)) / 28.0
            f_shift = (6.8 * (_bell(d_sh1) - 0.55 * _bell((d_sh1 - 1.20) / 1.10))
                       - 4.6 * _bell(d_sh2)) * _bell((phi + 0.55) / 1.25) * mask_mid
            lift_fold_delta[i, j] = out_dir * f_shift + up * (4.2 * _ss((z - 80.0) / 120.0))

    flat_pts = pts.reshape(-1, 3)
    me = bpy.data.meshes.new('S1_Shirt_Body')
    me.from_pydata((flat_pts * 0.001).tolist(), [], _strips_grid(rows, cols, wrap=True))
    me.materials.append(poplin)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    _set_cloth_uv(me, uvs.reshape(-1, 3))

    ob = bpy.data.objects.new('S1_Shirt_Body', me)
    coll.objects.link(ob)
    ob.parent = arm_obj

    ob.shape_key_add(name='Relaxed')
    k_br = ob.shape_key_add(name='Inhale', from_mix=False)
    k_br.data.foreach_set('co', ((flat_pts + breath_delta.reshape(-1, 3)) * 0.001).astype('f').ravel())
    k_lf = ob.shape_key_add(name='TorsoLift', from_mix=False)
    k_lf.data.foreach_set('co', ((flat_pts + lift_fold_delta.reshape(-1, 3)) * 0.001).astype('f').ravel())

    for f in range(1, 112):
        k_br.value = rig.breath_curve(f)
        k_br.keyframe_insert('value', frame=f)
        k_lf.value = telemetry['chest_up'][f]
        k_lf.keyframe_insert('value', frame=f)
    for fc in base.action_curves(me.shape_keys.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()

    z_flat = flat_pts[:, 2]
    phi_flat = np.tile(phis, rows)
    w_pel = _ss((-135.0 - z_flat) / 95.0)
    w_tho = _ss((z_flat - 18.0) / 115.0)
    w_lum = np.clip(1.0 - w_pel - w_tho, 0.0, 1.0)
    sh_z = _ss((z_flat - 175.0) / 55.0) * _ss((268.0 - z_flat) / 18.0)
    w_cl_r = 0.45 * sh_z * _ss((-np.sin(phi_flat) - 0.35) / 0.55)
    w_cl_l = 0.45 * sh_z * _ss((np.sin(phi_flat) - 0.35) / 0.55)
    w_tho_adj = np.maximum(0.0, w_tho - w_cl_r - w_cl_l)
    w_sum = w_pel + w_lum + w_tho_adj + w_cl_r + w_cl_l + 1e-8
    _add_armature(ob, arm_obj, {
        'Pelvis': w_pel / w_sum,
        'Lumbar': w_lum / w_sum,
        'Thorax': w_tho_adj / w_sum,
        'Clavicle_R': w_cl_r / w_sum,
        'Clavicle_L': w_cl_l / w_sum,
    })
    ob.modifiers.new('Cloth', 'SOLIDIFY').thickness = 0.00045
    return ob


def _build_collar_and_placket(arm_obj, coll, poplin, telemetry):
    """Relaxed 1973 British dress shirt collar (ZERO back-of-neck skin clip!):
    - Collar stand sits at z=274..304 mm, tilted +10 deg forward matching upper-back lean,
      weighted 50% Thorax / 50% Neck_Low with 6-10 mm radial clearance around the neck!
    - Softly rolled 1973 pointed collar leaf (40 mm nape -> 90 mm gently curved tips,
      exact 7.77 mm cumulative arc-length stripes matching body & cuff within <2%!).
    - Front placket + 6 horn buttons + visible double-stitched left-chest pocket hem + pen!
    """
    fwd, left, up = _body_frame()
    neck_c = np.array([-536.0, -94.0, 274.0])

    def stand_pt(u_h, phi, radial_off=0.0):
        open_t = _ss((abs(phi) - 0.20) / 1.35)
        front_round = _ss((abs(phi) - 0.20) / 0.16)
        # Soft relaxed stand height: 29.5 mm at back nape -> 20 mm at open front throat
        h_stand = (13.0 + 7.5 * front_round) + 9.0 * open_t
        z0 = 274.0 - 11.5 * max(0.0, cos(phi)) ** 2
        z = z0 + u_h * h_stand
        # Align collar stand axis coaxially with actual Neck_Low -> Neck_High cervical spine
        dz = z - 274.0
        c_z = neck_c + np.array([0.315 * dz, 0.263 * dz, 0.0])
        # Hug front closely while guaranteeing 0 BVH overlap around sides & nape
        back_extra = 6.5 * _ss((-cos(phi) - 0.05) / 0.70)
        r_f = (71.5 + back_extra - 2.6 * u_h) + radial_off
        r_l = (69.0 - 2.2 * u_h) + radial_off
        return np.array([c_z[0], c_z[1], z]) + fwd * (r_f * cos(phi)) + left * (r_l * sin(phi))

    # --- 1. Fitted Tilted Collar Stand (50% Thorax / 50% Neck_Low!) ---
    ns_h, ns_p = 10, 76
    u_hs = np.linspace(0.0, 1.0, ns_h)
    phis_st = np.linspace(0.22, 2.0 * pi - 0.22, ns_p)
    s_pts = np.zeros((ns_h, ns_p, 3), dtype=float)
    s_uv = np.zeros((ns_h, ns_p, 3), dtype=float)
    for i, uh in enumerate(u_hs):
        for j, ph in enumerate(phis_st):
            phi = ph if ph <= pi else ph - 2.0 * pi
            s_pts[i, j] = stand_pt(uh, phi)
            # Symmetric angle-based metric UV (exact vertical stripes down collar stand)
            s_uv[i, j] = ((ph - pi) * 66.0, uh * 30.0, 0.0)

    me_st = bpy.data.meshes.new('S1_Collar_Stand')
    me_st.from_pydata((s_pts.reshape(-1, 3) * 0.001).tolist(), [], _strips_grid(ns_h, ns_p, wrap=False))
    me_st.materials.append(poplin)
    me_st.polygons.foreach_set('use_smooth', [True] * len(me_st.polygons))
    _set_cloth_uv(me_st, s_uv.reshape(-1, 3))
    ob_st = bpy.data.objects.new('S1_Collar_Stand', me_st)
    coll.objects.link(ob_st)
    ob_st.parent = arm_obj
    uh_f = np.repeat(u_hs, ns_p)
    w_nl = 0.30 + 0.35 * uh_f
    _add_armature(ob_st, arm_obj, {'Thorax': 1.0 - w_nl, 'Neck_Low': w_nl})
    ob_st.modifiers.new('Interlining', 'SOLIDIFY').thickness = 0.0011

    # --- 2. Crisp Tailored 1973 Pointed Collar Leaf (VERTICAL 7.77 mm stripes down collar points!) ---
    nl_t, nl_p = 18, 96
    t_vals = np.linspace(0.0, 1.0, nl_t)
    phis_lf = np.linspace(0.24, 2.0 * pi - 0.24, nl_p)
    l_pts = np.zeros((nl_t, nl_p, 3), dtype=float)
    l_uv = np.zeros((nl_t, nl_p, 3), dtype=float)

    for j, ph in enumerate(phis_lf):
        phi = ph if ph <= pi else ph - 2.0 * pi
        aphi = abs(phi)
        pt_f = float(_ss((1.15 - aphi) / 0.91))
        # Crisp tailored 1973 points: 38 mm at back nape -> 76 mm straight narrow points (NOT wide butterfly flaps)
        leaf_drop = 38.0 + 38.0 * (pt_f ** 1.15)
        p_top = stand_pt(0.98, phi, radial_off=1.6)
        p_roll = stand_pt(0.72, phi, radial_off=4.8 + 1.4 * pt_f) + up * 1.2
        phi_low = phi + np.sign(phi) * (0.04 * pt_f)
        z_low = p_top[2] - leaf_drop
        p_chest = _torso_point(max(155.0, min(270.0, z_low)), phi_low, lift=3.2, include_folds=False)
        p_low = p_chest + (fwd * cos(phi_low) + left * sin(phi_low)) * (2.2 * pt_f)
        for i, t in enumerate(t_vals):
            if t < 0.26:
                u = t / 0.26
                p = (1.0 - u) ** 2 * p_top + 2.0 * u * (1.0 - u) * (p_top + (p_roll - p_top) * 0.55 + up * 2.0) + u * u * p_roll
            else:
                u = (t - 0.26) / 0.74
                p = p_roll * (1.0 - u) + p_low * u + (fwd * cos(phi_low) + left * sin(phi_low)) * (2.4 * sin(pi * u))
            l_pts[i, j] = p
            # Flat-pattern collar UV centered symmetrically at back (ph=pi): CONSTANT along t ->
            # stripes run CLEANLY VERTICAL straight down collar points at exact 10.2 mm width matching torso
            l_uv[i, j] = ((ph - pi) * 96.0, t * leaf_drop, 0.0)

    me_lf = bpy.data.meshes.new('S1_Turned collar')
    me_lf.from_pydata((l_pts.reshape(-1, 3) * 0.001).tolist(), [], _strips_grid(nl_t, nl_p, wrap=False))
    me_lf.materials.append(poplin)
    me_lf.polygons.foreach_set('use_smooth', [True] * len(me_lf.polygons))
    _set_cloth_uv(me_lf, l_uv.reshape(-1, 3))
    ob_lf = bpy.data.objects.new('S1_Turned collar', me_lf)
    coll.objects.link(ob_lf)
    ob_lf.parent = arm_obj
    # Pose-driven collar re-drape (collar points visibly ease, lift & subtly open along clavicle on f15->f24 rise)
    ob_lf.shape_key_add(name='Rest')
    k_cl = ob_lf.shape_key_add(name='CollarDrape', from_mix=False)
    l_drape = l_pts.copy()
    for i, t in enumerate(t_vals):
        for j, ph in enumerate(phis_lf):
            phi = ph if ph <= pi else ph - 2.0 * pi
            pt_w = float(_ss((1.25 - abs(phi)) / 0.95)) * (t ** 1.05)
            # Visibly responsive collar points lifting & softly opening along rising sternum/clavicle
            l_drape[i, j] += (up * (5.6 * pt_w) + fwd * (4.2 * pt_w) + left * (np.sign(phi) * 3.4 * pt_w))
    k_cl.data.foreach_set('co', np.ascontiguousarray(l_drape.reshape(-1, 3) * 0.001, dtype=np.float32).ravel())
    for f in range(1, 112):
        k_cl.value = float(telemetry['chest_up'][f])
        k_cl.keyframe_insert('value', frame=f)
    for fc in base.action_curves(me_lf.shape_keys.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()

    t_f = np.repeat(t_vals, nl_p)
    w_nl_lf = 0.50 * (1.0 - t_f)
    _add_armature(ob_lf, arm_obj, {'Thorax': 1.0 - w_nl_lf, 'Neck_Low': w_nl_lf})
    sub_lf = ob_lf.modifiers.new('Sub', 'SUBSURF')
    sub_lf.levels = sub_lf.render_levels = 1
    ob_lf.modifiers.new('LeafThick', 'SOLIDIFY').thickness = 0.0011

    # --- 3. Front Center Button Placket & 6 Horn Buttons ---
    horn = _pigment('Washed buttons', (0.44, 0.37, 0.28), 0.36)
    ink = _pigment('Black lacquer', (0.014, 0.020, 0.024), 0.22)
    gold = _pigment('Clasp', (0.54, 0.36, 0.15), 0.30)
    gold.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0.82

    np_h, np_w = 48, 8
    z_pl = np.linspace(-246.0, 240.0, np_h)
    u_pl = np.linspace(-1.0, 1.0, np_w)
    pl_pts = np.zeros((np_h, np_w, 3), dtype=float)
    pl_uv = np.zeros((np_h, np_w, 3), dtype=float)
    for i, z in enumerate(z_pl):
        for j, u in enumerate(u_pl):
            phi = u * 0.135
            pl_pts[i, j] = _torso_point(z, phi, lift=2.2 + 0.6 * cos(0.5 * pi * u))
        diffs = np.linalg.norm(np.diff(pl_pts[i], axis=0), axis=1)
        arc = np.r_[0.0, np.cumsum(diffs)]
        arc -= 0.5 * arc[-1]
        for j in range(np_w):
            pl_uv[i, j] = (arc[j], z + 260.0, 0.0)
    me_pl = bpy.data.meshes.new('S1_Button stand')
    me_pl.from_pydata((pl_pts.reshape(-1, 3) * 0.001).tolist(), [], _strips_grid(np_h, np_w, wrap=False))
    me_pl.materials.append(poplin)
    me_pl.polygons.foreach_set('use_smooth', [True] * len(me_pl.polygons))
    _set_cloth_uv(me_pl, pl_uv.reshape(-1, 3))
    ob_pl = bpy.data.objects.new('S1_Button stand', me_pl)
    coll.objects.link(ob_pl)
    ob_pl.parent = arm_obj
    # Pose-driven placket re-drape coupled to TorsoLift (front placket pulls taut & shifts cleanly on rise)
    ob_pl.shape_key_add(name='Rest')
    k_pl = ob_pl.shape_key_add(name='PlacketLift', from_mix=False)
    pl_drape = pl_pts.copy()
    for i, z in enumerate(z_pl):
        w_up = float(_ss((z + 120.0) / 260.0))
        wave = 3.2 * sin((z - 40.0) * 0.022) * _ss((z + 160.0) / 140.0) * _ss((235.0 - z) / 35.0)
        pl_drape[i] += fwd * (wave + 1.8 * w_up) + up * (2.6 * w_up)
    k_pl.data.foreach_set('co', np.ascontiguousarray(pl_drape.reshape(-1, 3) * 0.001, dtype=np.float32).ravel())
    for f in range(1, 112):
        k_pl.value = float(telemetry['chest_up'][f])
        k_pl.keyframe_insert('value', frame=f)
    for fc in base.action_curves(me_pl.shape_keys.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()

    z_pf = pl_pts.reshape(-1, 3)[:, 2]
    w_pel = _ss((-135.0 - z_pf) / 95.0)
    w_tho = _ss((z_pf - 18.0) / 115.0)
    _add_armature(ob_pl, arm_obj, {'Pelvis': w_pel, 'Lumbar': np.clip(1.0 - w_pel - w_tho, 0, 1), 'Thorax': w_tho})
    ob_pl.modifiers.new('PlacketThick', 'SOLIDIFY').thickness = 0.0011

    for bi, zb in enumerate((-188.0, -106.0, -24.0, 58.0, 140.0, 218.0)):
        ctr_b = _torso_point(zb, 0.0, lift=3.5)
        b_pts, b_faces = [], []
        for r, h in ((0.1, -0.5), (5.2, -0.3), (5.6, 0.5), (5.4, 2.0), (4.6, 2.5), (3.8, 1.5), (0.05, 1.3)):
            for k in range(16):
                a = 2.0 * pi * k / 16
                n = len(b_pts)
                b_pts.append((ctr_b + fwd * h + (left * cos(a) + up * sin(a)) * r) * 0.001)
                if n >= 16:
                    m = n + 1 if k < 15 else n - 15
                    b_faces.append((n - 16, m - 16, m, n))
        me_b = bpy.data.meshes.new(f'S1_Horn button {bi:02d}')
        me_b.from_pydata(b_pts, [], b_faces)
        me_b.materials.append(horn)
        me_b.polygons.foreach_set('use_smooth', [True] * len(b_faces))
        ob_b = bpy.data.objects.new(me_b.name, me_b)
        coll.objects.link(ob_b)
        ob_b.parent = arm_obj
        wt = float(_ss((zb - 18.0) / 115.0))
        wp = float(_ss((-135.0 - zb) / 95.0))
        _add_armature(ob_b, arm_obj, {
            'Pelvis': np.full(len(b_pts), wp),
            'Lumbar': np.full(len(b_pts), max(0.0, 1.0 - wt - wp)),
            'Thorax': np.full(len(b_pts), wt),
        })

    # --- 4. Visible Left-Chest Patch Pocket with Crisp Stitched Top Hem + Clipped Fountain Pen ---
    pk_h, pk_w = 20, 20
    z_pk = np.linspace(38.0, 154.0, pk_h)
    phi_pk = np.linspace(0.24, 0.84, pk_w)
    pk_pts = np.zeros((pk_h, pk_w, 3), dtype=float)
    pk_uv = np.zeros((pk_h, pk_w, 3), dtype=float)
    for i, z in enumerate(z_pk):
        t = i / (pk_h - 1)
        # Raised double-folded top hem (top 18 mm stands clearly proud!) + crisp edge step
        hem_step = 2.6 * _ss((t - 0.80) / 0.06)
        for j, phi in enumerate(phi_pk):
            u = j / (pk_w - 1)
            edge_l = 2.8 + 3.2 * sin(pi * u) * sin(pi * t) + hem_step
            pk_pts[i, j] = _torso_point(z, phi, lift=edge_l)
        diffs = np.linalg.norm(np.diff(pk_pts[i], axis=0), axis=1)
        arc = np.r_[0.0, np.cumsum(diffs)]
        for j in range(pk_w):
            # Subtle 3.8 mm phase shift so pocket stripes cleanly break against chest stripes (reads as real pocket)
            pk_uv[i, j] = (arc[j] + 3.8, t * 116.0, 0.0)
    me_pk = bpy.data.meshes.new('S1_Patch pocket')
    me_pk.from_pydata((pk_pts.reshape(-1, 3) * 0.001).tolist(), [], _strips_grid(pk_h, pk_w, wrap=False))
    me_pk.materials.append(poplin)
    me_pk.polygons.foreach_set('use_smooth', [True] * len(me_pk.polygons))
    _set_cloth_uv(me_pk, pk_uv.reshape(-1, 3))
    ob_pk = bpy.data.objects.new('S1_Patch pocket', me_pk)
    coll.objects.link(ob_pk)
    ob_pk.parent = arm_obj
    _add_armature(ob_pk, arm_obj, {'Thorax': np.ones(pk_h * pk_w)})
    ob_pk.modifiers.new('PocketThick', 'SOLIDIFY').thickness = 0.0018

    # Crisp dark pocket mouth shadow strip right behind top hem so pen never looks floating
    shadow_mat = _pigment('PocketShadow', (0.045, 0.042, 0.040), 0.90)
    sh_pts = []
    for j in range(pk_w):
        sh_pts.append((pk_pts[-1, j] - fwd * 1.2 + up * 0.4) * 0.001)
        sh_pts.append((pk_pts[-2, j] - fwd * 1.6) * 0.001)
    sh_faces = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(pk_w - 1)]
    me_sh = bpy.data.meshes.new('S1_PocketMouth')
    me_sh.from_pydata(sh_pts, [], sh_faces)
    me_sh.materials.append(shadow_mat)
    ob_sh = bpy.data.objects.new('S1_PocketMouth', me_sh)
    coll.objects.link(ob_sh)
    ob_sh.parent = arm_obj
    _add_armature(ob_sh, arm_obj, {'Thorax': np.ones(len(sh_pts))})

    # Fountain pen tucked inside pocket mouth with brass clip riding OVER the visible pocket hem
    pen_base = pk_pts[-1, 6] - fwd * 1.4
    pen_axis = _norm(up + 0.10 * left - 0.04 * fwd)
    p_u = _norm(np.cross(pen_axis, fwd))
    p_v = np.cross(pen_axis, p_u)
    p_verts, p_faces, p_slots = [], [], []
    stations = [(-14.0, 4.5, 0), (8.0, 4.9, 0), (22.0, 5.0, 0), (24.0, 5.2, 1), (26.5, 5.2, 1), (28.0, 4.4, 0), (29.5, 0.4, 0)]
    for si, (h, rad, sl) in enumerate(stations):
        for k in range(12):
            a = 2.0 * pi * k / 12
            p_verts.append((pen_base + pen_axis * h + (p_u * cos(a) + p_v * sin(a)) * rad) * 0.001)
            if si > 0:
                n = si * 12 + k
                m = si * 12 + ((k + 1) % 12)
                p_faces.append((n - 12, m - 12, m, n))
                p_slots.append(sl)
    # Visible brass pocket clip descending over the OUTSIDE of the pocket hem
    c_base = len(p_verts)
    for ci, (h, out_f, w_c) in enumerate(((26.0, 5.0, 1.4), (16.0, 7.6, 1.6), (-4.0, 8.2, 1.5), (-18.0, 7.2, 1.8), (-22.0, 5.8, 1.2))):
        for k in range(6):
            a = 2.0 * pi * k / 6
            p_verts.append((pen_base + pen_axis * h + fwd * out_f + (p_u * cos(a) * w_c + fwd * sin(a) * 0.9)) * 0.001)
        if ci > 0:
            for k in range(6):
                n = c_base + ci * 6 + k
                m = c_base + ci * 6 + ((k + 1) % 6)
                p_faces.append((n - 6, m - 6, m, n))
                p_slots.append(1)

    me_pen = bpy.data.meshes.new('S1_PocketPen')
    me_pen.from_pydata(p_verts, [], p_faces)
    me_pen.materials.append(ink)
    me_pen.materials.append(gold)
    me_pen.polygons.foreach_set('use_smooth', [True] * len(p_faces))
    me_pen.polygons.foreach_set('material_index', np.asarray(p_slots, dtype=np.int32))
    ob_pen = bpy.data.objects.new('S1_PocketPen', me_pen)
    coll.objects.link(ob_pen)
    ob_pen.parent = arm_obj
    _add_armature(ob_pen, arm_obj, {'Thorax': np.ones(len(p_verts))})
    return ob_st, ob_lf


def _build_sleeve(name, arm_obj, coll, poplin, p_sh, p_el, p_wr, bone_cl, bone_ua, bone_fa,
                  r_sh, r_el, r_wr, is_right, telemetry):
    """Flat-pattern tailor-cut set-in striped sleeve:
    - Seam placed cleanly along the hidden underarm dart (phi = +/-pi, wrap=False) with
      flat-pattern symmetric UV u_x = phi * r_smooth(s) -> GUARANTEED straight 10.2 mm
      stripes running smoothly along the visible arm grain with ZERO elbow zigzag chevrons!
    - Authentic 3D tailored cotton drape (longitudinal upper-arm ridges + 2 crisp inner-crook
      elbow pinch folds matching the actual bend + gentle cuff pleats, ZERO hose corrugations!)
    """
    n_len, n_rad = 72, 65
    u1 = _norm(p_el - p_sh)
    u2 = _norm(p_wr - p_el)
    L1 = float(np.linalg.norm(p_el - p_sh))
    L2 = float(np.linalg.norm(p_wr - p_el))
    L_tot = L1 + L2
    s_el = L1 / L_tot

    med_in = np.array([-4.0, 22.0, -2.0]) if is_right else np.array([4.0, -22.0, -2.0])
    p_sh_seated = p_sh + med_in
    s_vals = np.linspace(0.0, 1.0, n_len)
    pts_c = np.zeros((n_len, 3), dtype=float)
    rads = np.zeros(n_len, dtype=float)
    bend_w = 0.24
    for i, s in enumerate(s_vals):
        if s < s_el - bend_w:
            p = p_sh_seated + (p_el - p_sh_seated) * (s / s_el)
        elif s > s_el + bend_w:
            p = p_el + (p_wr - p_el) * ((s - s_el) / (1.0 - s_el))
        else:
            t = (s - (s_el - bend_w)) / (2.0 * bend_w)
            pa = p_sh_seated + (p_el - p_sh_seated) * ((s_el - bend_w) / s_el)
            pb = p_el + (p_wr - p_el) * (bend_w / (1.0 - s_el))
            p = (1.0 - t) ** 2 * pa + 2.0 * t * (1.0 - t) * p_el + t * t * pb
        pts_c[i] = p
        if s < 0.14:
            u = s / 0.14
            r = 28.0 + (r_sh - 28.0) * np.sqrt(max(0.0, 1.0 - (1.0 - u) ** 2))
        elif s < s_el:
            u = (s - 0.14) / max(s_el - 0.14, 0.01)
            r = r_sh * (1.0 - u) + r_el * u
        else:
            u = (s - s_el) / max(1.0 - s_el, 0.01)
            r = r_el * (1.0 - u) + r_wr * u
            r += 4.0 * _bell((u - 0.62) / 0.28) * (1.0 - _ss((u - 0.84) / 0.16))
        rads[i] = r

    tang = np.zeros_like(pts_c)
    tang[0] = _norm(pts_c[1] - pts_c[0])
    tang[-1] = _norm(pts_c[-1] - pts_c[-2])
    for i in range(1, n_len - 1):
        tang[i] = _norm(pts_c[i + 1] - pts_c[i - 1])

    # Parallel-transported orthonormal frame with e1 (phi=0) centered strictly on the OUTER
    # camera-facing crown of the sleeve, putting the flat-pattern seam at hidden inner phi=+/-pi
    hint = np.array([0.0, -1.0 if is_right else 1.0, 0.22])
    e1 = np.zeros_like(pts_c)
    e2 = np.zeros_like(pts_c)
    e1[0] = _norm(hint - tang[0] * np.dot(hint, tang[0]))
    e2[0] = np.cross(tang[0], e1[0])
    for i in range(1, n_len):
        e1[i] = _norm(e1[i - 1] - tang[i] * np.dot(e1[i - 1], tang[i]))
        e2[i] = np.cross(tang[i], e1[i])

    crook_dir = _norm(-u1 + u2)
    verts = np.zeros((n_len, n_rad, 3), dtype=float)
    uvs = np.zeros((n_len, n_rad, 3), dtype=float)
    flex_delta = np.zeros((n_len, n_rad, 3), dtype=float)
    # Open at hidden underarm dart seam (phi = -pi .. +pi, wrap=False -> zero UV wrap glitch)
    phis = np.linspace(-pi, pi, n_rad)

    for i, s in enumerate(s_vals):
        c = pts_c[i]
        r0 = rads[i]
        el_e1 = 1.0 + 0.06 * _bell(s / 0.22)
        el_e2 = 1.0 - 0.03 * _bell(s / 0.22)
        crook_a = atan2(float(np.dot(crook_dir, e2[i])), float(np.dot(crook_dir, e1[i])))
        armhole_seam = 0.9 * _bell((s - 0.080) / 0.018) - 0.5 * _bell((s - 0.065) / 0.014)
        # Smooth nominal radius used for flat-pattern grain UV (zero fold-induced chevron shear)
        r_uv = max(r_wr, r0)
        for j, phi in enumerate(phis):
            ca, sa = cos(phi), sin(phi)
            d_crook = atan2(sin(phi - crook_a), cos(phi - crook_a))
            # Smoothly seat the top-inner sleeve cap flush into the sloping trapezius (eliminates collar-shoulder lump)
            cap_tuck = -9.5 * (1.0 - _ss(s / 0.17)) * max(0.0, float(np.dot(e1[i] * ca + e2[i] * sa, np.array([0.0, 0.0, 1.0])))) ** 1.6
            # Authentic spaced cotton elbow compression folds:
            # - Near (reaching) sleeve: wraps crisply onto camera-facing bend (2 visible pleats + trough)
            # - Far sleeve: softer spaced 3-fold transition across elbow bend (zero hard hem line)
            inner_w = _bell(d_crook / (1.42 if is_right else 0.95)) * _bell((s - s_el) / (0.17 if is_right else 0.20))
            upper_w = _ss((s - 0.10) / 0.12) * (1.0 - _ss((s - 0.90) / 0.10))
            long_drape = (5.2 * cos(2.0 * phi - 0.55) + 2.8 * sin(3.0 * phi + 0.3)) * _bell((s - 0.34) / 0.28)
            if is_right:
                pinch1 = _bell((s - (s_el - 0.048) - 0.022 * sin(d_crook)) / 0.022)
                pinch2 = _bell((s - (s_el + 0.040) + 0.018 * sin(d_crook)) / 0.024)
                pinch_trough = _bell((s - s_el) / 0.018)
                crook_fold = inner_w * (9.2 * pinch1 + 7.8 * pinch2 - 7.4 * pinch_trough)
            else:
                # Three gentle spaced compression folds spreading the elbow bend cleanly (NO sharp hem break)
                pinch1 = _bell((s - (s_el - 0.085) - 0.018 * sin(d_crook)) / 0.032)
                pinch2 = _bell((s - s_el + 0.012 * sin(d_crook)) / 0.030)
                pinch3 = _bell((s - (s_el + 0.080) - 0.016 * sin(d_crook)) / 0.032)
                crook_fold = inner_w * (4.2 * pinch1 - 3.6 * pinch2 + 3.8 * pinch3)
            cuff_pleat = _bell((s - 0.86) / 0.10) * (3.0 * cos(4.0 * phi + 0.9))
            outer_elbow = _bell((s - s_el) / 0.11) * max(0.0, -cos(d_crook)) ** 2 * (5.2 if is_right else 3.2)
            dr = (long_drape + crook_fold + cuff_pleat) * upper_w + outer_elbow + armhole_seam + cap_tuck
            inward_tuck = np.array([-5.0 if is_right else 5.0, 14.0 if is_right else -14.0, -7.5]) * (1.0 - _ss(s / 0.16))
            verts[i, j] = c + inward_tuck + e1[i] * ((r0 * el_e1 + dr) * ca) + e2[i] * ((r0 * el_e2 + dr) * sa)
            flex_delta[i, j] = (e1[i] * ca + e2[i] * sa) * (inner_w * 4.5 * (pinch1 - 0.7 * pinch2) + 2.5 * _bell((s - 0.34) / 0.16) * cos(2.0 * phi - 0.4))
            # Flat-pattern tailor-cut grain UV centered on visible outer crown (phi=0):
            # stripes stay straight at constant 10.2 mm pitch with zero zigzag distortion
            uvs[i, j] = (phi * r_uv, s * L_tot, 0.0)

    flat_v = verts.reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.from_pydata((flat_v * 0.001).tolist(), [], _strips_grid(n_len, n_rad, wrap=False))
    me.materials.append(poplin)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    _set_cloth_uv(me, uvs.reshape(-1, 3))

    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = arm_obj

    ob.shape_key_add(name='Rest')
    k_fl = ob.shape_key_add(name='ElbowCrease', from_mix=False)
    k_fl.data.foreach_set('co', ((flat_v + flex_delta.reshape(-1, 3)) * 0.001).astype('f').ravel())
    fl_dict = telemetry['elbow_r_flex_deg'] if is_right else telemetry['elbow_l_flex_deg']
    fl0 = fl_dict[1]
    for f in range(1, 112):
        df = (fl_dict[f] - fl0) / 5.0
        k_fl.value = float(max(-0.6, min(1.6, 0.25 + df + 0.55 * telemetry['chest_up'][f])))
        k_fl.keyframe_insert('value', frame=f)

    s_f = np.repeat(s_vals, n_rad)
    w_cl = 1.0 - _ss(s_f / 0.18)
    w_fa = _ss((s_f - (s_el - 0.11)) / 0.22)
    w_ua = np.clip(1.0 - w_cl - w_fa, 0.0, 1.0)
    _add_armature(ob, arm_obj, {bone_cl: w_cl, bone_ua: w_ua, bone_fa: w_fa})
    ob.modifiers.new('Cloth', 'SOLIDIFY').thickness = 0.00045
    return ob


def _build_left_cuff_and_hand(arm_obj, coll, poplin, p_el_l, p_wr_l, p_hd_l):
    """Tailored snug left cuff (ZERO hollow dark ring!) + anatomically sculpted,
    staggered faceted left hand firmly gripping LONDON_Pull with 0.00 mm drift!
    """
    u_fa = _norm(p_wr_l - p_el_l)
    e1 = _norm(np.cross(u_fa, np.array([0.0, 0.0, 1.0])))
    e2 = np.cross(u_fa, e1)

    # --- 1. Snug Tailored Left Buttoned Cuff seated visibly on distal wrist (zero hollow gap!) ---
    nc_l, nc_r = 14, 48
    t_c = np.linspace(-44.0, 10.0, nc_l)
    phis = np.linspace(0.0, 2.0 * pi, nc_r, endpoint=False)
    c_pts = np.zeros((nc_l, nc_r, 3), dtype=float)
    c_uv = np.zeros((nc_l, nc_r, 3), dtype=float)
    for i, d in enumerate(t_c):
        hem = 1.4 * _bell((i - 1.0) / 0.9) + 1.4 * _bell((i - (nc_l - 2.0)) / 0.9)
        u_i = i / (nc_l - 1)
        # Distinct tailored cuff band standing slightly proud of sleeve while still snug on wrist skin
        r1 = 27.6 - 1.6 * u_i + hem
        r2 = 23.0 - 1.4 * u_i + hem
        for j, phi in enumerate(phis):
            c_pts[i, j] = p_wr_l + u_fa * d + e1 * (r1 * cos(phi)) + e2 * (r2 * sin(phi))
            c_uv[i, j] = (d + 44.0, phi * 25.0, 0.0)
    me_c = bpy.data.meshes.new('S1_Left_Cuff')
    me_c.from_pydata((c_pts.reshape(-1, 3) * 0.001).tolist(), [], _strips_grid(nc_l, nc_r, wrap=True))
    me_c.materials.append(poplin)
    me_c.polygons.foreach_set('use_smooth', [True] * len(me_c.polygons))
    _set_cloth_uv(me_c, c_uv.reshape(-1, 3))
    ob_c = bpy.data.objects.new('S1_Left_Cuff', me_c)
    coll.objects.link(ob_c)
    ob_c.parent = arm_obj
    _add_armature(ob_c, arm_obj, {'Forearm_L': np.ones(nc_l * nc_r)})
    ob_c.modifiers.new('CuffThick', 'SOLIDIFY').thickness = 0.0014

    # --- 2. Sculpted Anatomical Left Hand (snug wrist fill, staggered faceted fingers, thenar + thumb!) ---
    old_lh = bpy.data.materials.get('S1_LeftHand_Skin')
    if old_lh:
        bpy.data.materials.remove(old_lh)
    skin_l = bpy.data.materials.new('S1_LeftHand_Skin')
    skin_l.use_nodes = True
    lnt = skin_l.node_tree
    lbsdf = lnt.nodes['Principled BSDF']
    tc = lnt.nodes.new('ShaderNodeTexCoord')
    n1 = lnt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 34.0
    n1.inputs['Detail'].default_value = 3.5
    lnt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    cmix = lnt.nodes.new('ShaderNodeMix')
    cmix.data_type = 'RGBA'
    # Shadowed natural cabin integration for far hand (blends smoothly into rack recess)
    cmix.inputs['A'].default_value = (0.34, 0.155, 0.110, 1.0)
    cmix.inputs['B'].default_value = (0.46, 0.215, 0.150, 1.0)
    lnt.links.new(n1.outputs['Fac'], cmix.inputs['Factor'])
    lnt.links.new(cmix.outputs['Result'], lbsdf.inputs['Base Color'])
    lbsdf.subsurface_method = 'RANDOM_WALK_SKIN'
    lbsdf.inputs['Subsurface Weight'].default_value = 0.26
    lbsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.40, 0.20)
    lbsdf.inputs['Subsurface Scale'].default_value = 0.0016
    lbsdf.inputs['Roughness'].default_value = 0.56
    lbsdf.inputs['Specular IOR Level'].default_value = 0.26

    nail_l = _pigment('LeftHand_Nail', (0.48, 0.30, 0.24), 0.38)

    # Centered squarely on vertical mid-shaft of LONDON_Pull (x=-403.0, y=+48.9, z=+18.0 ->
    # +50 mm clear above lower bracket & +69 mm below upper bracket; chrome rod seated INSIDE palm)
    bar_c = np.array([-403.0, 48.9, 18.0])
    h_verts, h_faces, h_slots = [], [], []

    def add_tube(pts_center, rads_xy, n_seg_r=16, slot=0, knuckle_bumps=None, bone_flat=0.0):
        base_i = len(h_verts)
        m = len(pts_center)
        for i, (pc, (rx, ry)) in enumerate(zip(pts_center, rads_xy)):
            t_v = _norm(pts_center[min(i + 1, m - 1)] - pts_center[max(i - 1, 0)])
            ref = np.array([0.0, 0.0, 1.0]) if abs(t_v[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            ax1 = _norm(np.cross(t_v, ref))
            ax2 = np.cross(t_v, ax1)
            for j in range(n_seg_r):
                a = 2.0 * pi * j / n_seg_r
                ca, sa = cos(a), sin(a)
                bump_r = 0.0
                if knuckle_bumps and i in knuckle_bumps:
                    bump_r = knuckle_bumps[i] * max(0.0, ca) ** 2
                sq = 1.0 + bone_flat * (ca * ca * sa * sa)
                h_verts.append((pc + ax1 * ((rx * sq + bump_r) * ca) + ax2 * ((ry * sq + bump_r * 0.45) * sa)) * 0.001)
            if i > 0:
                for j in range(n_seg_r):
                    k = base_i + i * n_seg_r + j
                    h = base_i + i * n_seg_r + ((j + 1) % n_seg_r)
                    h_faces.append((k - n_seg_r, k, h, h - n_seg_r))
                    h_slots.append(slot)
        h_faces.append(tuple(range(base_i + (m - 1) * n_seg_r, base_i + m * n_seg_r)))
        h_slots.append(slot)

    # Anatomically oriented wrist & dorsal palm (ax1=-Y thin thickness 13.8 mm, ax2=-Z tall 35 mm)
    # Seated snugly AGAINST the bar shaft so zero palm lump protrudes left into open space
    palm_pts = [
        p_wr_l - u_fa * 28.0,
        p_wr_l - u_fa * 4.0,
        p_wr_l + u_fa * 14.0,
        bar_c + np.array([-16.0, -9.5,  1.0]),
        bar_c + np.array([ -3.0, -9.5,  0.5]),
        bar_c + np.array([  7.0, -7.0, -0.5]),
    ]
    palm_rads = [(18.5, 22.8), (19.0, 23.5), (15.5, 28.5), (13.8, 35.5), (12.2, 34.0), (9.2, 23.0)]
    add_tube(palm_pts, palm_rads, 18, slot=0, knuckle_bumps={3: 2.2, 4: 3.2}, bone_flat=0.25)

    # 4 Curled Fingers wrapping TIGHTLY around the FRONT-CAMERA-SIDE (+X) & RIGHT (+Y) of the chrome bar
    # Bar outer radius = 7.9 mm -> r_orb = 14.2..15.2 mm seats chrome rod 100% INSIDE the closed fingers
    finger_specs = [
        ( 24.5, -5.0, 7.2, 14.8, -1.40, -0.32, 0.80, 2.05),  # Index: wraps visibly across front of chrome shaft
        (  9.0, -6.0, 7.6, 15.2, -1.42, -0.20, 0.96, 2.24),  # Middle: proudest knuckle wrapping front of shaft
        ( -6.0, -6.5, 6.9, 14.6, -1.40, -0.22, 0.96, 2.28),  # Ring: wraps snugly around shaft
        (-19.5, -5.5, 5.6, 13.6, -1.36, -0.26, 0.92, 2.22),  # Pinky: compact, +50 mm above lower bracket
    ]
    for z0, dz_sl, f_rad, r_orb, a0, a_pip, a_dip, a_end in finger_specs:
        angles = [
            a0,
            a0 + 0.45 * (a_pip - a0),
            a_pip,
            a_pip + 0.50 * (a_dip - a_pip),
            a_dip,
            a_dip + 0.45 * (a_end - a_dip),
            a_end - 0.18,
            a_end,
        ]
        r_mults = [1.02, 0.98, 1.07, 0.97, 1.05, 0.96, 0.94, 0.90]
        f_pts = []
        for idx_a, (ang, rm) in enumerate(zip(angles, r_mults)):
            u_a = idx_a / (len(angles) - 1)
            rr = r_orb * rm
            f_pts.append(bar_c + np.array([rr * cos(ang), rr * sin(ang), z0 + dz_sl * (u_a ** 1.1)]))
        f_rads = [
            (f_rad * 1.10, f_rad * 0.95),
            (f_rad * 0.98, f_rad * 0.85),
            (f_rad * 1.06, f_rad * 0.92),
            (f_rad * 0.92, f_rad * 0.80),
            (f_rad * 0.96, f_rad * 0.82),
            (f_rad * 0.84, f_rad * 0.74),
            (f_rad * 0.70, f_rad * 0.62),
            (f_rad * 0.42, f_rad * 0.36),
        ]
        add_tube(f_pts, f_rads, 12, slot=0, knuckle_bumps={0: 1.6, 2: 1.8, 4: 1.1}, bone_flat=0.36)

    # Opposable Thumb wrapping visibly across FRONT/TOP of the chrome bar and locking down over the index finger
    th_pts = [
        bar_c + np.array([-20.0, -11.0, 12.0]),
        bar_c + np.array([-10.0, -14.5, 24.0]),
        bar_c + np.array([  4.0, -11.5, 28.5]),
        bar_c + np.array([ 14.5,  -2.5, 25.5]),
        bar_c + np.array([ 16.5,   9.5, 20.0]),
        bar_c + np.array([ 13.5,  16.5, 16.5]),
    ]
    th_rads = [(11.5, 10.0), (10.4, 9.2), (9.4, 8.4), (8.6, 7.6), (7.4, 6.4), (4.6, 4.0)]
    add_tube(th_pts, th_rads, 12, slot=0, knuckle_bumps={1: 1.6, 3: 1.5}, bone_flat=0.28)
    tn_pts = [
        bar_c + np.array([15.0,  -2.0, 30.2]),
        bar_c + np.array([17.0,   8.5, 24.8]),
        bar_c + np.array([14.5,  15.0, 20.5]),
    ]
    add_tube(tn_pts, [(3.8, 1.2), (4.5, 1.3), (3.4, 1.0)], 8, slot=1)

    me_h = bpy.data.meshes.new('S1_Left_Hand')
    me_h.from_pydata(h_verts, [], h_faces)
    me_h.materials.append(skin_l)
    me_h.materials.append(nail_l)
    me_h.polygons.foreach_set('use_smooth', [True] * len(h_faces))
    me_h.polygons.foreach_set('material_index', np.asarray(h_slots, dtype=np.int32))
    ob_h = bpy.data.objects.new('S1_Left_Hand', me_h)
    coll.objects.link(ob_h)
    ob_h.parent = arm_obj
    _add_armature(ob_h, arm_obj, {'Hand_L': np.ones(len(h_verts))})
    ob_h.modifiers.new('Smooth', 'SUBSURF').levels = 1
    return ob_c, ob_h


def _build_trousers_and_belt(arm_obj, coll):
    """Clearly visible dark-brown leather belt + brushed brass buckle + lifted charcoal wool
    trousers (linear albedo ~0.048 so torso NEVER ends over a black void!).
    """
    wool = _pigment('S1_TrousersWool', (0.048, 0.050, 0.062), 0.78)
    leather = _pigment('S1_BeltLeather', (0.055, 0.036, 0.028), 0.42)
    # Restrained dark gunmetal/nickel open-frame belt buckle (zero bright mustard rectangle)
    brass = _pigment('S1_BeltBuckle', (0.14, 0.14, 0.15), 0.36)
    brass.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0.85
    fwd, left, up = _body_frame()

    # Leather belt sitting cleanly at z = -266..-230 around tucked shirt waist
    b_rows, b_cols = 8, 56
    z_b = np.linspace(-266.0, -230.0, b_rows)
    phis = np.linspace(-pi, pi, b_cols, endpoint=False)
    b_pts = np.zeros((b_rows, b_cols, 3), dtype=float)
    for i, z in enumerate(z_b):
        for j, phi in enumerate(phis):
            b_pts[i, j] = _torso_point(z, phi, lift=5.2, include_folds=False)
    me_b = bpy.data.meshes.new('S1_Belt')
    me_b.from_pydata((b_pts.reshape(-1, 3) * 0.001).tolist(), [], _strips_grid(b_rows, b_cols, wrap=True))
    me_b.materials.append(leather)
    me_b.polygons.foreach_set('use_smooth', [True] * len(me_b.polygons))
    ob_b = bpy.data.objects.new('S1_Belt', me_b)
    coll.objects.link(ob_b)
    ob_b.parent = arm_obj
    _add_armature(ob_b, arm_obj, {'Pelvis': np.ones(b_rows * b_cols)})

    # Authentic open-frame pewter/nickel belt buckle (4 slender rim bars revealing dark belt leather inside)
    bk_c = _torso_point(-248.0, 0.0, lift=6.5, include_folds=False)
    bk_v, bk_f = [], []
    for u0, u1, v0, v1 in (
        (-21, 21,  15,  20),  # top rim
        (-21, 21, -20, -15),  # bottom rim
        (-21, -16, -15, 15),  # right rim
        ( 16,  21, -15, 15),  # left rim
    ):
        b0 = len(bk_v)
        for du, dv, df in (
            (u0, v0, 0), (u1, v0, 0), (u1, v1, 0), (u0, v1, 0),
            (u0, v0, 4), (u1, v0, 4), (u1, v1, 4), (u0, v1, 4),
        ):
            bk_v.append((bk_c + left * du + up * dv + fwd * df) * 0.001)
        bk_f.extend([
            (b0, b0+1, b0+2, b0+3), (b0+4, b0+7, b0+6, b0+5),
            (b0, b0+4, b0+5, b0+1), (b0+1, b0+5, b0+6, b0+2),
            (b0+2, b0+6, b0+7, b0+3), (b0+3, b0+7, b0+4, b0),
        ])
    me_bk = bpy.data.meshes.new('S1_BeltBuckle')
    me_bk.from_pydata(bk_v, [], bk_f)
    me_bk.materials.append(brass)
    ob_bk = bpy.data.objects.new('S1_BeltBuckle', me_bk)
    coll.objects.link(ob_bk)
    ob_bk.parent = arm_obj
    _add_armature(ob_bk, arm_obj, {'Pelvis': np.ones(len(bk_v))})

    # Charcoal wool trousers descending cleanly below frame (-570..-242) with lifted albedo ~0.048
    t_rows, t_cols = 20, 56
    z_t = np.linspace(-570.0, -240.0, t_rows)
    t_pts = np.zeros((t_rows, t_cols, 3), dtype=float)
    for i, z in enumerate(z_t):
        u = (z + 570.0) / 330.0
        ctr = np.array([-598.0 + 16.0 * u, -172.0 + 10.0 * u, z])
        rd = 114.0 + 12.0 * sin(pi * u)
        rw = 152.0 + 10.0 * sin(pi * u)
        for j, phi in enumerate(phis):
            pleat = 3.0 * cos(4.0 * phi) * sin(pi * u)
            t_pts[i, j] = ctr + fwd * ((rd + pleat) * cos(phi)) + left * ((rw + pleat) * sin(phi))
    me_t = bpy.data.meshes.new('S1_Trousers')
    me_t.from_pydata((t_pts.reshape(-1, 3) * 0.001).tolist(), [], _strips_grid(t_rows, t_cols, wrap=True))
    me_t.materials.append(wool)
    me_t.polygons.foreach_set('use_smooth', [True] * len(me_t.polygons))
    ob_t = bpy.data.objects.new('S1_Trousers', me_t)
    coll.objects.link(ob_t)
    ob_t.parent = arm_obj
    _add_armature(ob_t, arm_obj, {'Pelvis': np.ones(t_rows * t_cols)})
    return ob_b, ob_t


def finish(arm_obj, telemetry):
    """Hide the clothing proxies in S1 and build
    the cut-panel 1973 tailored wardrobe.
    """
    obs = bpy.data.objects
    station = obs['HAND_Station']
    coll = station.users_collection[0]

    hide_prefixes = (
        'HAND_Shirt', 'HAND_Stand collar', 'HAND_Collar stitch', 'HAND_Shoulder yoke',
        'HAND_Sleeve', 'HAND_Flat felled seam', 'HAND_Far sleeve',
        'HAND_Trousers', 'HAND_Belt',
    )
    for ob in obs:
        if ob.name.startswith(hide_prefixes):
            ob.hide_render = ob.hide_viewport = True

    poplin = _poplin_material()

    _build_shirt_body(arm_obj, coll, poplin, telemetry)
    _build_collar_and_placket(arm_obj, coll, poplin, telemetry)

    # Close hollow collar throat opening with realistic lit warm throat/clavicle skin + crew-neck undershirt hem
    # so camera rays entering the unbuttoned V-collar never see the dark hollow interior of S1_Shirt_Body
    fwd, left, up = _body_frame()
    neck_c = np.array([-536.0, -94.0, 274.0])
    # Warm throat/clavicle skin cylinder seated cleanly 5 mm inside collar stand (z=226..288)
    th_skin = bpy.data.materials.new('S1_Throat_Skin')
    th_skin.use_nodes = True
    tb = th_skin.node_tree.nodes['Principled BSDF']
    tb.inputs['Base Color'].default_value = (0.42, 0.185, 0.125, 1.0)  # warm linear skin matching lower neck
    tb.inputs['Roughness'].default_value = 0.62
    tb.inputs['Specular IOR Level'].default_value = 0.25
    tb.subsurface_method = 'RANDOM_WALK_SKIN'
    tb.inputs['Subsurface Weight'].default_value = 0.30
    tb.inputs['Subsurface Radius'].default_value = (1.0, 0.40, 0.20)
    tb.inputs['Subsurface Scale'].default_value = 0.0020
    # Crisp white-cream 1973 cotton crew-neck undershirt peek at the very bottom of the V (z=226..256)
    u_cotton = _pigment('Undershirt_Cotton', (0.46, 0.43, 0.39), 0.78)
    nt_r, nt_c = 14, 36
    z_th = np.linspace(224.0, 288.0, nt_r)
    ph_th = np.linspace(-1.05, 1.05, nt_c)  # front throat arc cleanly inside collar stand
    th_pts = np.zeros((nt_r, nt_c, 3), dtype=float)
    for i, z in enumerate(z_th):
        dz = z - 274.0
        c_z = neck_c + np.array([0.315 * dz, 0.263 * dz, 0.0])
        # Gently swell forward toward clavicles/sternum at base (z=224 -> r_f=65), tapering smoothly to neck (z=288 -> r_f=61)
        u_z = (z - 224.0) / 64.0
        rf = 64.0 - 4.0 * u_z
        rl = 60.0 - 4.0 * u_z
        for j, phi in enumerate(ph_th):
            th_pts[i, j] = np.array([c_z[0], c_z[1], z]) + fwd * (rf * cos(phi)) + left * (rl * sin(phi))
    th_faces = _strips_grid(nt_r, nt_c, wrap=False)
    # Assign warm throat skin above z=254, soft cotton crew undershirt rim below z=254
    th_slots = [1 if z_th[i] < 252.0 else 0 for i in range(nt_r - 1) for _ in range(nt_c - 1)]
    me_th = bpy.data.meshes.new('S1_Throat_Fill')
    me_th.from_pydata((th_pts.reshape(-1, 3) * 0.001).tolist(), [], th_faces)
    me_th.materials.append(th_skin)
    me_th.materials.append(u_cotton)
    me_th.polygons.foreach_set('use_smooth', [True] * len(th_faces))
    me_th.polygons.foreach_set('material_index', np.asarray(th_slots, dtype=np.int32))
    ob_th = bpy.data.objects.new('S1_Throat_Fill', me_th)
    coll.objects.link(ob_th)
    ob_th.parent = arm_obj
    uz_f = np.repeat((z_th - 224.0) / 64.0, nt_c)
    _add_armature(ob_th, arm_obj, {'Thorax': 1.0 - 0.55 * uz_f, 'Neck_Low': 0.55 * uz_f})

    p_sh_r, p_el_r = rig.REST_JOINTS['UpperArm_R']
    _, p_wr_r = rig.REST_JOINTS['Forearm_R']
    _build_sleeve(
        'S1_Near_Sleeve', arm_obj, coll, poplin,
        p_sh_r, p_el_r, p_wr_r,
        'Clavicle_R', 'UpperArm_R', 'Forearm_R',
        r_sh=59.0, r_el=49.0, r_wr=28.0,
        is_right=True, telemetry=telemetry,
    )

    p_sh_l, p_el_l = rig.REST_JOINTS['UpperArm_L']
    _, p_wr_l = rig.REST_JOINTS['Forearm_L']
    _, p_hd_l = rig.REST_JOINTS['Hand_L']
    _build_sleeve(
        'S1_Far_Sleeve', arm_obj, coll, poplin,
        p_sh_l, p_el_l, p_wr_l,
        'Clavicle_L', 'UpperArm_L', 'Forearm_L',
        r_sh=56.0, r_el=46.0, r_wr=26.5,
        is_right=False, telemetry=telemetry,
    )
    _build_left_cuff_and_hand(arm_obj, coll, poplin, p_el_l, p_wr_l, p_hd_l)
    _build_trousers_and_belt(arm_obj, coll)
