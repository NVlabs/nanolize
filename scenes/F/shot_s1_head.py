"""Animate the MakeHuman head, eyes, facial muscles and hair for F.S1."""
from math import sin, cos, pi, exp, radians
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import base
import shot_s1_rig as rig
import shot_s1_skin as skin_mod


def _pigment(label, rgb, roughness):
    old = bpy.data.materials.get('S1_' + label)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new('S1_' + label)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*rgb, 1.0)
    shader.inputs['Roughness'].default_value = roughness
    return mat


def _ss(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _line(delta, width):
    return np.exp(-((delta / width) ** 2))


def _create_hair_material(name, root_rgb=(0.018, 0.015, 0.013), tip_rgb=(0.056, 0.047, 0.041),
                          rough=0.36, spec=0.62, use_clump_attr=False):
    """Dry, natural rich dark-brown hair shader on native Cycles CURVES:
    Uses HairInfo Intercept (root->tip) + either clump-coherent `hair_rand` attribute
    (preserving macro lock-ribbon contrast & sheen breakup across Cycles denoising at 1:1 4K!)
    or HairInfo Random. Zero grey sheen dust, zero amber glow, zero greasy clearcoat!
    """
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Specular IOR Level'].default_value = spec
    if 'Specular Tint' in bsdf.inputs:
        bsdf.inputs['Specular Tint'].default_value = (0.86, 0.78, 0.70, 1.0)
    bsdf.inputs['Anisotropic'].default_value = 0.68
    bsdf.inputs['Sheen Weight'].default_value = 0.0
    bsdf.inputs['Coat Weight'].default_value = 0.0

    hi = nt.nodes.new('ShaderNodeHairInfo')
    if use_clump_attr:
        at = nt.nodes.new('ShaderNodeAttribute')
        at.attribute_name = 'hair_rand'
        rand_sock = at.outputs['Fac']
    else:
        rand_sock = hi.outputs['Random']

    # Root-to-tip linear color ramp (rich dark walnut-brown -> warm chestnut tips, zero grey dust)
    mix_rt = nt.nodes.new('ShaderNodeMix')
    mix_rt.data_type = 'RGBA'
    mix_rt.inputs['A'].default_value = (*root_rgb, 1.0)
    mix_rt.inputs['B'].default_value = (*tip_rgb, 1.0)
    nt.links.new(hi.outputs['Intercept'], mix_rt.inputs['Factor'])

    # Strong lock-coherent luminance breakup (0.40x..2.05x) so combed locks & strands pop at 1:1 4K
    mr_c = nt.nodes.new('ShaderNodeMapRange')
    mr_c.inputs['To Min'].default_value = 0.40
    mr_c.inputs['To Max'].default_value = 2.05
    nt.links.new(rand_sock, mr_c.inputs['Value'])

    mul_c = nt.nodes.new('ShaderNodeMix')
    mul_c.data_type = 'RGBA'
    mul_c.blend_type = 'MULTIPLY'
    mul_c.inputs['Factor'].default_value = 1.0
    nt.links.new(mix_rt.outputs['Result'], mul_c.inputs['A'])
    nt.links.new(mr_c.outputs['Result'], mul_c.inputs['B'])
    nt.links.new(mul_c.outputs['Result'], bsdf.inputs['Base Color'])

    # Per-lock/strand roughness breakup so specular crests split sharply into combed locks
    mr_r = nt.nodes.new('ShaderNodeMapRange')
    mr_r.inputs['To Min'].default_value = max(0.14, rough - 0.13)
    mr_r.inputs['To Max'].default_value = min(0.62, rough + 0.17)
    nt.links.new(rand_sock, mr_r.inputs['Value'])
    nt.links.new(mr_r.outputs['Result'], bsdf.inputs['Roughness'])

    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat


def _wrap_as_cycles_curves(src_ob, render_name, coll, mat):
    """Wrap an Armature+ShapeKey polyline Mesh (hidden from render) in a native Blender 4.5
    CURVES object whose Geometry Nodes modifier reads src_ob via ObjectInfo -> MeshToCurve
    -> SetCurveRadius(hair_rad) -> SetMaterial(mat). Renders natively in Cycles with motion blur!
    """
    src_ob.hide_render = True
    src_ob.hide_viewport = True
    cd = bpy.data.hair_curves.new(render_name)
    cd.materials.append(mat)
    c_ob = bpy.data.objects.new(render_name, cd)
    coll.objects.link(c_ob)
    c_ob.parent = src_ob.parent

    ng_name = f'S1_NG_{render_name}'
    old_ng = bpy.data.node_groups.get(ng_name)
    if old_ng:
        bpy.data.node_groups.remove(old_ng)
    ng = bpy.data.node_groups.new(ng_name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gout = ng.nodes.new('NodeGroupOutput')
    oi = ng.nodes.new('GeometryNodeObjectInfo')
    oi.transform_space = 'RELATIVE'
    oi.inputs['Object'].default_value = src_ob
    m2c = ng.nodes.new('GeometryNodeMeshToCurve')
    n_attr = ng.nodes.new('GeometryNodeInputNamedAttribute')
    n_attr.data_type = 'FLOAT'
    n_attr.inputs['Name'].default_value = 'hair_rad'
    sr = ng.nodes.new('GeometryNodeSetCurveRadius')
    sm = ng.nodes.new('GeometryNodeSetMaterial')
    sm.inputs['Material'].default_value = mat
    ng.links.new(oi.outputs['Geometry'], m2c.inputs['Mesh'])
    ng.links.new(m2c.outputs['Curve'], sr.inputs['Curve'])
    ng.links.new(n_attr.outputs['Attribute'], sr.inputs['Radius'])
    ng.links.new(sr.outputs['Curve'], sm.inputs['Geometry'])
    ng.links.new(sm.outputs['Geometry'], gout.inputs[0])
    mod = c_ob.modifiers.new('HairCurves', 'NODES')
    mod.node_group = ng
    return c_ob


def _mh_to_station(xyz_mh, T, origin_mm, neck_blend=False):
    """Map MakeHuman coords (mm) to HAND_Station local mm (with HEAD_SCALE=0.96).
    When neck_blend=True, smoothly seat the thickened muscular lower neck STRICTLY INSIDE
    the tilted collar axis [-536, -94, 274] so ZERO nape skin ever penetrates outside the collar!
    """
    xyz = np.asarray(xyz_mh, dtype=float)
    q = ((xyz - np.array([0.0, 812.0, 51.0])) * np.array([1.04, 1.0, 1.0]) * rig.HEAD_SCALE) @ T + origin_mm
    if neck_blend:
        # Blend lower neck (y < 746, behind chin z < 118) cleanly onto the collar stand axis
        t_y = np.clip((746.0 - xyz[:, 1]) / 62.0, 0.0, 1.0)
        # Protect jaw/chin above y=716, while smoothly containing ALL lower neck/sternum skirt below y=716
        t_z = np.maximum(np.clip((118.0 - xyz[:, 2]) / 36.0, 0.0, 1.0), _ss((716.0 - xyz[:, 1]) / 12.0))
        w = (t_y * t_z)
        w = w * w * (3.0 - 2.0 * w)
        # Collar stand axis matches torso forward lean (+10 deg forward tilt along body fwd)
        yaw_b = rig.HEAD_YAW0 + 0.145
        cy, sy = cos(yaw_b), sin(yaw_b)
        # Map MH y in [655..746] smoothly to station z in [242..335]
        z_goal = 274.0 + (xyz[:, 1] - 692.0) * 0.96
        # Collar axis centerline follows actual Neck_Low -> Neck_High spine axis coaxially
        dz = z_goal - 274.0
        cx_axis = -536.0 + 0.315 * dz
        cy_axis = -94.0  + 0.263 * dz
        # Muscular neck above collar (radius ~57 mm); smoothly tuck lower skirt inside collar hole
        in_collar = _ss((734.0 - xyz[:, 1]) / 26.0)
        across = xyz[:, 0] * (1.01 - 0.08 * in_collar)
        forward = (xyz[:, 2] - 48.0) * (0.98 - 0.14 * in_collar)
        # Smooth radial containment inside tilted collar stand ellipse (52 side x 56 front/back)
        rad_norm = np.hypot(across / 52.0, forward / 56.0)
        clamp_scale = np.where(rad_norm > 1.0, 1.0 / np.maximum(rad_norm, 1e-6), 1.0)
        eff_scale = 1.0 + (clamp_scale - 1.0) * in_collar
        across = across * eff_scale
        forward = forward * eff_scale
        forward = np.maximum(forward, -54.0 + 4.0 * in_collar)
        goal = np.stack((
            cx_axis + cy * forward - sy * across,
            cy_axis + sy * forward + cy * across,
            z_goal,
        ), axis=1)
        q = q + (goal - q) * w[:, None]
    return q


def _sculpt_head(v_raw):
    """Age-38 mature British scientist anatomical head & neck sculpt (MakeHuman mm):
    - Brow ridge +2.6 mm, tear trough -1.6 mm, cheekbone +2.2 mm, sub-malar hollow -2.6 mm,
      nasolabial fold -1.9 mm, mandibular jaw corners +3.8 mm each, square chin.
    - Narrow 10 mm bright nasal dorsal plane, -2.0 mm alar creases, -3.4 mm open nostrils.
    - Neutral calm focused mouth (ZERO corner lift / ZERO smirk!).
    - Alert 9.0 mm palpebral eye aperture, 2.0 mm lid rim thickness, clear 6.5 mm lid crease.
    - Defined sculpted ear (helix, antihelix, concha) since lower 2/3 of ear is exposed!
    - Muscular mature neck (+6% thicker, +3.5 mm SCM cords, +4.8 mm Adam's apple/larynx,
      smooth trapezius slope into collar).
    """
    v = v_raw.copy()
    x, y, z = v.T
    ax = np.abs(x)

    def zone(xx, yy, zz, rx, ry, rz):
        return np.exp(-(((ax - xx) / rx) ** 2 + ((y - yy) / ry) ** 2 + ((z - zz) / rz) ** 2))

    # --- 1. Masculine Craniofacial Bone Structure (Age 35-42!) ---
    # Stronger wider mandibular gonial jaw corners (+3.8 mm each!) & squarer chin
    jaw_angle = zone(52, 748, 86, 22, 26, 36)
    chin_w = zone(18, 732, 148, 22, 16, 22)
    v[:, 0] += np.sign(x) * (3.8 * jaw_angle + 2.0 * chin_w)
    # Supraorbital brow ridge (+2.6 mm out) & zygomatic cheekbone (+2.2 mm out + slightly wider)
    brow_ridge = zone(26, 839, 149, 28, 8.5, 16)
    zygoma = zone(43, 798, 132, 22, 14, 24)
    sub_malar = zone(47, 773, 122, 15, 17, 26)   # distinct sub-malar hollow (-2.6 mm)
    v[:, 0] += np.sign(x) * (1.8 * zygoma - 1.2 * sub_malar)
    v[:, 2] += (
        2.6 * brow_ridge
        + 2.4 * zygoma
        - 2.8 * sub_malar
        + 2.5 * zone(0, 730, 150, 26, 16, 20)    # grounded chin projection
    )

    # Tear trough (-1.6 mm), crisp nasolabial fold (-1.9 mm), subtle temple plane (-1.4 mm)
    nasolabial = _line(ax - 18.8 + 0.46 * (y - 771.0) + 0.008 * (y - 769.0) ** 2, 3.2) * zone(22, 765, 148, 15, 17, 22)
    tear_trough = _line(y - 807.5 - 0.006 * (ax - 26.0) ** 2, 2.5) * zone(31, 807, 141, 17, 8, 20)
    temple = zone(62, 832, 114, 15, 24, 22)
    v[:, 2] -= 1.95 * nasolabial + 1.65 * tear_trough + 1.40 * temple

    # --- 2. Sculpted Nose (narrow 10 mm dorsal plane, -2.0 mm alar creases, real open nostrils!) ---
    # Narrow dorsal ridge cleanly (~10 mm wide bright plane)
    nose_side = zone(9.5, 796, 162, 5.5, 16, 14)
    nose_ridge = zone(0.0, 796, 168, 5.2, 18, 14)
    ala_groove = _line(ax - 15.2 + 0.36 * (y - 779.0), 1.9) * zone(16, 779, 160, 6.0, 7.5, 11)
    nostril_cav = zone(8.8, 773.8, 162.5, 3.8, 2.9, 8.5)
    v[:, 0] -= np.sign(x) * 1.35 * nose_side
    v[:, 2] += 1.65 * nose_ridge - 2.05 * ala_groove - 2.20 * nostril_cav
    v[:, 1] += 2.60 * nostril_cav  # recess nostril base upward into genuine dark opening
    v[:, 2] -= 2.2 * zone(0, 780, 172, 13, 12, 13)  # refine nose tip subtly

    # --- 3. Neutral Calm Male Mouth (zero SMIRK! Zero upward corner lift!) ---
    mouth_corner = zone(21.5, 751.4, 152.5, 4.6, 3.6, 10.0)
    upper_lip_ctr = zone(0, 755.4, 158.0, 9.5, 2.6, 8.0)
    lower_lip = zone(0, 747.4, 157.0, 15.0, 3.5, 9.0)
    chin_cleft = zone(0, 740.8, 154.0, 15.5, 3.0, 13.0)
    philtrum = zone(0, 765.5, 159.5, 3.4, 6.0, 11.0)
    v[:, 2] += 1.30 * lower_lip + 0.90 * upper_lip_ctr - 2.4 * mouth_corner - 1.35 * chin_cleft - 1.15 * philtrum
    v[:, 1] -= 0.70 * zone(0, 754.2, 158.5, 6.0, 2.4, 8.0)
    # Explicitly keep mouth corners level / neutral (-0.4 mm calm horizontal set -> zero smirk)
    v[:, 1] -= 0.45 * mouth_corner

    # --- 4. Alert Focused Masculine Eye Aperture (clear visible iris at f001, f024, AND f042!) ---
    front_eye = _ss((z - 139.0) / 3.2)
    # Balanced crisp opening (+1.28 mm upper, -0.78 mm lower -> alert, never slit-eyed, never wide doll)
    v[:, 1] += 1.28 * zone(30.5, 823.8, 146.5, 13.5, 3.8, 8.0) * front_eye
    v[:, 1] -= 0.78 * zone(30.5, 815.2, 145.5, 12.5, 3.6, 8.0) * front_eye
    # Subtle 2.0 mm anatomical tarsal lid rim & crisp 6.5 mm upper lid fold crease
    lid_rim = zone(30.5, 824.5, 146.5, 13.5, 1.8, 7.0) + 0.7 * zone(30.5, 814.8, 145.5, 12.5, 1.6, 7.0)
    lid_crease = _line(y - 829.2 + 0.011 * (ax - 30.0) ** 2, 1.35) * zone(31, 829, 145, 14.5, 6.5, 10)
    v[:, 2] += 0.85 * lid_rim * front_eye - 1.35 * lid_crease

    # --- 5. Defined Sculpted Ear (exposed lower 2/3 -> crisp helix, antihelix, concha!) ---
    concha = zone(76, 804, 57, 8, 10, 10)
    helix = zone(83, 810, 50, 7, 20, 14)
    lobe = zone(78, 783, 56, 6, 8, 9)
    v[:, 0] -= np.sign(x) * 2.8 * concha
    v[:, 0] += np.sign(x) * (1.4 * helix + 0.9 * lobe)

    # --- 6. Mature Muscular Neck (+6% thicker, 3.5 mm SCM cords, 5 mm Adam's apple, trapezius slope!) ---
    neck_band = _ss((748.0 - y) / 26.0) * _ss((y - 665.0) / 18.0)
    v[:, 0] *= (1.0 + 0.065 * neck_band)
    # Prominent Adam's apple (thyroid cartilage, +4.8 mm)
    adams = zone(0, 712, 114, 9.5, 9.5, 13.0)
    v[:, 2] += 4.8 * adams
    # Resting bilateral SCM ridges + gentle lower trapezius slope
    t_scm = np.clip((774.0 - y) / 98.0, 0.0, 1.0)
    x_scm = 58.0 - 48.0 * t_scm
    z_scm = 46.0 + 58.0 * t_scm
    scm_bi = np.exp(-(((ax - x_scm) / 11.0) ** 2 + ((z - z_scm) / 13.0) ** 2)) * _ss((y - 674.0) / 14.0) * _ss((778.0 - y) / 16.0)
    v[:, 0] += np.sign(x) * 2.4 * scm_bi
    v[:, 2] += 1.6 * scm_bi
    return v


def _deform_face_mh(v_base, cues):
    """Exact MakeHuman-space per-frame facial deformation:
    - Spherical globe-conforming upper & lower eyelids with ACTIVE levator up-gaze lift (-7.5 deg)
      at f24/f36 AND gentle down-gaze follow (+2.8 deg max) so >=4.2 mm dark iris shows at f001/f050!
    - Full curved blink at f012 with 1.1 mm corneal bulge, dark lash line, and nasal lower-lid slide!
    - Subtle 18% brow concentration lowerer (NO surprised lift, NO smirk!).
    - Neutral lip compression during 30 deg dial turn + subtle exhale jaw soften.
    - Right SCM neck tension cord on upward/clock look!
    """
    v = v_base.copy()
    x, y, z = v_base.T
    ax = np.abs(x)

    blink = cues['blink']
    lid_low = cues['lid_low']
    lid_up = cues['lid_up']
    brow_focus = cues['brow_focus']
    lip_press = cues['lip_press']
    exhale_jaw = cues['exhale_jaw']
    scm_right = cues['scm_right']

    front_mask = _ss((z - 139.2) / 3.2)
    r_clear = rig.EYE_RADIUS_MM + 1.55  # 13.95 mm in MH space (> 12.4 globe + 0.8 cornea + 0.75 skin)

    for side in (-1, 1):
        cx = 30.2 * side
        cy = rig.EYE_CENTER_MH_Y
        cz = rig.EYE_CENTER_MH_Z
        c_eye = np.array([cx, cy, cz])
        dx = x - cx
        lat_w = np.clip(1.0 - (dx / 15.2) ** 2, 0.0, 1.0) ** 0.65
        up_w = lat_w * front_mask * _ss((y - 819.5) / 2.6) * (1.0 - _ss((y - 827.5) / 7.5))
        lo_w = lat_w * front_mask * _ss((y - 807.5) / 5.5) * (1.0 - _ss((y - 816.8) / 2.4))

        # Alert levator + subtle focused lower-lid coupling (crisp awake iris at f024 AND f040..f044!):
        #   Looking UP (f24): opens -4.8 deg so iris + warm catchlight read clearly under natural brow
        #   Looking DOWN (f001, f042): gentle +1.0 deg follow ONLY -> zero slit-eyed drowsy droop
        #   Lower lid adds gentle +2.2 deg focus engagement during instrument reading.
        open_theta = radians(1.0 * lid_low - 4.8 * lid_up)
        theta_u = open_theta + (radians(42.0) - open_theta) * blink
        theta_l = -radians(6.0 * blink + 2.2 * brow_focus * (1.0 - blink))

        sel_u = up_w > 1e-4
        if np.any(sel_u):
            rel = v[sel_u] - c_eye
            ang = theta_u * up_w[sel_u]
            ca, sa = np.cos(ang), np.sin(ang)
            ry = rel[:, 1] * ca - rel[:, 2] * sa
            rz = rel[:, 1] * sa + rel[:, 2] * ca
            rel_rot = np.column_stack((rel[:, 0], ry, rz))
            r_orig = np.linalg.norm(rel, axis=1)
            r_new = np.linalg.norm(rel_rot, axis=1)
            # Keep realistic 1.1 mm corneal dome bulge visible on closed blink lid at f012
            cornea_bump = 1.10 * blink * np.exp(-((dx[sel_u] / 6.8) ** 2))
            r_min = np.maximum(r_orig, r_clear + cornea_bump)
            scale = np.maximum(1.0, r_min / np.maximum(r_new, 1e-6))
            v[sel_u] = c_eye + rel_rot * scale[:, None]

        sel_l = lo_w > 1e-4
        if np.any(sel_l):
            rel = v[sel_l] - c_eye
            ang = theta_l * lo_w[sel_l]
            ca, sa = np.cos(ang), np.sin(ang)
            ry = rel[:, 1] * ca - rel[:, 2] * sa
            rz = rel[:, 1] * sa + rel[:, 2] * ca
            rel_rot = np.column_stack((rel[:, 0], ry, rz))
            r_orig = np.linalg.norm(rel, axis=1)
            r_new = np.linalg.norm(rel_rot, axis=1)
            scale = np.maximum(1.0, np.maximum(r_orig, r_clear) / np.maximum(r_new, 1e-6))
            v[sel_l] = c_eye + rel_rot * scale[:, None]
            v[sel_l, 0] -= side * 1.50 * blink * lo_w[sel_l]

    def zone(xx, yy, zz, rx, ry, rz):
        return np.exp(-(((ax - xx) / rx) ** 2 + ((y - yy) / ry) ** 2 + ((z - zz) / rz) ** 2))

    # Coupled brow relaxation on blink (1.85 mm drop -> cohesive blink!) + focused knit on reading
    brow_all = zone(29, 840, 146, 26, 10, 22)
    brow_inner = zone(14, 839, 149, 13, 8, 18)
    v[:, 1] -= brow_all * (1.85 * blink + 1.45 * brow_focus) + brow_inner * (0.95 * brow_focus)
    v[:, 0] -= np.sign(x) * brow_inner * (1.25 * brow_focus)

    # Neutral lip compression during active dial turning (zero corner lift / zero smirk)
    upper_lip = zone(0, 756.5, 158, 21, 4.6, 16)
    lower_lip = zone(0, 747.5, 157, 21, 5.0, 16)
    jaw_front = _ss((752.0 - y) / 14.0) * _ss((y - 715.0) / 18.0) * _ss((z - 95.0) / 35.0)
    v[:, 1] += (-0.60 * upper_lip + 0.55 * lower_lip) * lip_press
    v[:, 2] += (-0.55 * (upper_lip + lower_lip)) * lip_press
    v[:, 1] -= (0.90 * jaw_front + 0.50 * lower_lip) * exhale_jaw

    # Right (camera-side) SCM neck cord activates cleanly on upward/rack look (+2.2 mm dynamic relief)
    t_scm = np.clip((774.0 - y) / 98.0, 0.0, 1.0)
    x_scm = -58.0 + 48.0 * t_scm
    z_scm = 46.0 + 58.0 * t_scm
    scm_w = np.exp(-(((x - x_scm) / 11.0) ** 2 + ((z - z_scm) / 13.0) ** 2)) * _ss((y - 674.0) / 14.0) * _ss((778.0 - y) / 16.0)
    v[:, 0] -= 2.0 * scm_right * scm_w
    v[:, 2] += 1.4 * scm_right * scm_w
    return v


def _build_eyes(arm_obj, coll, m_inner, m_cornea, m_tear):
    """Rigid 2-layer eyeballs scaled by HEAD_SCALE=0.96, bound 100% to Eye_R / Eye_L bones."""
    eye_ctrs = rig.eye_rest_centers_mm()
    R_globe = rig.EYE_RADIUS_MM * rig.HEAD_SCALE

    T = rig.head_basis_matrix()
    fwd = T[2] / np.linalg.norm(T[2])
    up = T[1] / np.linalg.norm(T[1])
    right = np.cross(fwd, up)
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)

    na, nt = 48, 48
    a_vals = np.linspace(0.002, pi - 0.002, na)
    t_vals = np.linspace(0.0, 2.0 * pi, nt, endpoint=False)

    created_eyes = []
    for side, bname, obj_name in ((-1, 'Eye_R', 'S1_Eye'), (1, 'Eye_L', 'S1_Eye.001')):
        ctr = eye_ctrs[bname]

        pts_in, uvs_in, faces_in = [], [], []
        for i, a in enumerate(a_vals):
            r = R_globe - 0.52 * (1.0 - (a / 0.48) ** 2) if a < 0.48 else R_globe
            sa, ca = sin(a), cos(a)
            for j, phi in enumerate(t_vals):
                n_dir = (cos(phi) * right + sin(phi) * up) * sa + ca * fwd
                pts_in.append((ctr + n_dir * r) * 0.001)
                uvs_in.append((phi / (2.0 * pi), a / pi))
                if i > 0:
                    k = i * nt + j
                    h = i * nt + ((j + 1) % nt)
                    faces_in.append((k - nt, k, h, h - nt))

        na_c = 18
        ac_vals = np.linspace(0.002, 0.54, na_c)
        pts_co, faces_co = [], []
        base_idx = len(pts_in)
        for i, a in enumerate(ac_vals):
            bulge = 0.84 * max(0.0, 1.0 - (a / 0.52) ** 2) ** 1.6
            r = R_globe + 0.11 + bulge
            sa, ca = sin(a), cos(a)
            for j, phi in enumerate(t_vals):
                n_dir = (cos(phi) * right + sin(phi) * up) * sa + ca * fwd
                pts_co.append((ctr + n_dir * r) * 0.001)
                if i > 0:
                    k = base_idx + i * nt + j
                    h = base_idx + i * nt + ((j + 1) % nt)
                    faces_co.append((k - nt, k, h, h - nt))

        all_pts = pts_in + pts_co
        all_faces = faces_in + faces_co
        slots = [0] * len(faces_in) + [1] * len(faces_co)

        me = bpy.data.meshes.new(obj_name)
        me.from_pydata(all_pts, [], all_faces)
        me.materials.append(m_inner)
        me.materials.append(m_cornea)
        me.polygons.foreach_set('use_smooth', [True] * len(all_faces))
        me.polygons.foreach_set('material_index', np.asarray(slots, dtype=np.int32))

        uv_layer = me.uv_layers.new(name='S1_EyeUV')
        for poly in me.polygons:
            if poly.material_index == 0:
                l_ids = list(poly.loop_indices)
                v_ids = [me.loops[li].vertex_index for li in l_ids]
                us = [uvs_in[vi][0] for vi in v_ids]
                vs = [uvs_in[vi][1] for vi in v_ids]
                if max(us) - min(us) > 0.5:
                    us = [u + 1.0 if u < 0.5 else u for u in us]
                for li, u, v in zip(l_ids, us, vs):
                    uv_layer.data[li].uv = (u, v)

        ob = bpy.data.objects.new(obj_name, me)
        coll.objects.link(ob)
        ob.parent = arm_obj
        vg = ob.vertex_groups.new(name=bname)
        vg.add(list(range(len(all_pts))), 1.0, 'REPLACE')
        ob.modifiers.new('Rig', 'ARMATURE').object = arm_obj
        created_eyes.append(ob)

    # Delicate wet lacrimal tear meniscus along lower lid margin (0.38 mm wet line)
    pts_m, faces_m = [], []
    for side in (-1, 1):
        cx = 30.2 * side
        cy = rig.EYE_CENTER_MH_Y
        cz = rig.EYE_CENTER_MH_Z
        n_seg, n_ring = 20, 6
        start_v = len(pts_m)
        for i in range(n_seg):
            u = i / (n_seg - 1)
            x_m = side * (17.5 + 24.5 * u)
            y_m = 814.6 - 0.8 * sin(pi * u)
            z_m = cz + np.sqrt(max(1.0, (rig.EYE_RADIUS_MM + 0.45) ** 2 - (x_m - cx) ** 2 - (y_m - cy) ** 2))
            p_st = _mh_to_station(np.array([[x_m, y_m, z_m]]), T, rig.HEAD_ORIGIN_MM)[0]
            rad = 0.38 * sin(pi * (0.1 + 0.8 * u))
            for j in range(n_ring):
                ang = 2.0 * pi * j / n_ring
                pts_m.append((p_st + rad * (cos(ang) * up + sin(ang) * fwd)) * 0.001)
            if i > 0:
                for j in range(n_ring):
                    k = start_v + i * n_ring + j
                    h = start_v + i * n_ring + ((j + 1) % n_ring)
                    faces_m.append((k - n_ring, k, h, h - n_ring))

    me_m = bpy.data.meshes.new('S1_TearMeniscus')
    me_m.from_pydata(pts_m, [], faces_m)
    me_m.materials.append(m_tear)
    me_m.polygons.foreach_set('use_smooth', [True] * len(faces_m))
    ob_m = bpy.data.objects.new('S1_TearMeniscus', me_m)
    coll.objects.link(ob_m)
    ob_m.parent = arm_obj
    vg = ob_m.vertex_groups.new(name='Head')
    vg.add(list(range(len(pts_m))), 1.0, 'REPLACE')
    ob_m.modifiers.new('Rig', 'ARMATURE').object = arm_obj
    return created_eyes


def _build_brows_and_lashes(arm_obj, coll, v_sculpt, faces, T, telemetry, brow_mat, lash_mat):
    """Feathered individual curved brow hairs (420/side, 8-11 mm long, fanned at medial head,
    thinning cleanly at tail — NO airbrushed bars!) and 115 curved dark upper lashes + 36 lower
    lashes per eye tracking exact spherical levator & blink lid motion!
    """
    surface = BVHTree.FromPolygons(v_sculpt, faces)
    rng = np.random.default_rng(711)

    # --- 1. Eyebrows (340 finer organic tapered hairs per side, arched & feathered — NO black ink bars!) ---
    pts, edges, t_attr, rad_attr, rand_attr, brow_w_all, brow_w_in = [], [], [], [], [], [], []
    n_pts = 5
    for side in (-1, 1):
        placed = 0
        tries = 0
        while placed < 340 and tries < 2200:
            tries += 1
            u = rng.uniform(0.0, 1.0)
            v_off = rng.normal(0.0, 2.8) * (1.02 - 0.52 * (u ** 1.25))
            if abs(v_off) > 5.8 * (1.0 - 0.42 * u):
                continue
            if u < 0.18 and rng.random() > (0.25 + 4.2 * u):
                continue
            if u > 0.74 and rng.random() > (1.0 - 3.4 * (u - 0.74)):
                continue
            x0 = side * (12.0 + 39.5 * u)
            y_arch = 838.5 + 5.2 * sin(2.45 * u) - 1.4 * u + v_off
            length = rng.uniform(7.2, 10.6) * (1.0 - 0.26 * u)
            if u < 0.22:
                dx_len = side * length * (0.20 + 1.8 * u)
                dy_len = length * (0.90 - 1.4 * u)
            else:
                dx_len = side * length * (0.60 + 0.34 * u)
                dy_len = length * (0.50 - 0.85 * u) - 0.18 * v_off
            r_base = rng.uniform(0.052, 0.082)
            r_id = rng.random()

            hit0 = surface.ray_cast((x0, y_arch, 210.0), (0.0, 0.0, -1.0))[0]
            if hit0 is None:
                continue

            base_v = len(pts)
            ok = True
            strand_pts = []
            for j in range(n_pts):
                s = j / (n_pts - 1)
                xj = x0 + dx_len * s
                yj = y_arch + dy_len * s + 0.75 * sin(pi * s)
                hit = surface.ray_cast((xj, yj, 210.0), (0.0, 0.0, -1.0))[0]
                if hit is None:
                    ok = False
                    break
                zj = hit.z + 0.20 + 1.35 * sin(pi * s * 0.82)
                strand_pts.append((xj, yj, zj))
            if not ok:
                continue

            placed += 1
            wa = float(np.exp(-(((abs(x0) - 29.0) / 26.0) ** 2 + ((y_arch - 840.0) / 10.0) ** 2)))
            wi = float(np.exp(-(((abs(x0) - 14.0) / 13.0) ** 2 + ((y_arch - 839.0) / 8.0) ** 2)))
            for j, p_mh in enumerate(strand_pts):
                s = j / (n_pts - 1)
                pts.append(p_mh)
                t_attr.append(s)
                rad_attr.append(r_base * (1.0 - 0.78 * s * s) * 0.001)
                rand_attr.append(r_id)
                brow_w_all.append(wa)
                brow_w_in.append(wi * side)
                if j > 0:
                    edges.append((base_v + j - 1, base_v + j))

    pts_arr = np.asarray(pts, dtype=float)
    st_rest = _mh_to_station(pts_arr, T, rig.HEAD_ORIGIN_MM)
    me_b = bpy.data.meshes.new('S1_Brow_Guide')
    me_b.from_pydata((st_rest * 0.001).tolist(), edges, [])
    for aname, arr in (('hair_t', t_attr), ('hair_rad', rad_attr), ('hair_rand', rand_attr)):
        a = me_b.attributes.new(aname, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.asarray(arr, dtype=np.float32))
    ob_b = bpy.data.objects.new('S1_Brow_Guide', me_b)
    coll.objects.link(ob_b)
    ob_b.parent = arm_obj

    ob_b.shape_key_add(name='Basis')
    k_bl = ob_b.shape_key_add(name='BrowBlink', from_mix=False)
    wa_a = np.asarray(brow_w_all, dtype=float)
    k_bl.data.foreach_set('co', (_mh_to_station(pts_arr + np.column_stack((np.zeros_like(wa_a), -wa_a * 1.85, np.zeros_like(wa_a))), T, rig.HEAD_ORIGIN_MM) * 0.001).astype('f').ravel())

    k_foc = ob_b.shape_key_add(name='BrowFocus', from_mix=False)
    wi_a = np.asarray(brow_w_in, dtype=float)
    d_foc = np.column_stack((-wi_a * 1.25, -wa_a * 1.45 - np.abs(wi_a) * 0.95, np.zeros_like(wi_a)))
    k_foc.data.foreach_set('co', (_mh_to_station(pts_arr + d_foc, T, rig.HEAD_ORIGIN_MM) * 0.001).astype('f').ravel())

    for f in range(1, 86):
        c = telemetry['cues'][f]
        k_bl.value = c['blink']
        k_bl.keyframe_insert('value', frame=f)
        k_foc.value = c['brow_focus']
        k_foc.keyframe_insert('value', frame=f)

    vg = ob_b.vertex_groups.new(name='Head')
    vg.add(list(range(len(pts_arr))), 1.0, 'REPLACE')
    ob_b.modifiers.new('Rig', 'ARMATURE').object = arm_obj
    ob_b_curves = _wrap_as_cycles_curves(ob_b, 'S1_Brow', coll, brow_mat)

    # --- 2. Curved Dark Upper (115/eye -> crisp 1 mm lash edge!) & Subtle Lower (36/eye) Lashes ---
    l_pts, l_edges, l_t, l_rad, l_rand, l_meta = [], [], [], [], [], []
    n_lp = 5
    for side in (-1, 1):
        cx = 30.2 * side
        for xi in np.linspace(17.8, 42.8, 115):
            x_r = (xi + rng.normal(0.0, 0.08)) * side
            u = (xi - 30.2) / 13.0
            root = None
            for y_scan in np.arange(822.0, 829.0, 0.16):
                pt = surface.ray_cast((x_r, y_scan, 185.0), (0.0, 0.0, -1.0))[0]
                if pt and pt.z > 142.0 - 2.2 * u * u:
                    root = np.array(pt)
                    break
            if root is None:
                continue
            length = rng.uniform(5.4, 8.0) * (1.0 - 0.34 * u * u + 0.12 * u)
            r_base = rng.uniform(0.105, 0.145)
            r_id = rng.random()
            base_v = len(l_pts)
            for j in range(n_lp):
                s = j / (n_lp - 1)
                p = root + np.array([
                    side * s * (0.5 + 1.15 * u),
                    -0.45 - 0.75 * s + 2.05 * (s ** 1.8),
                    length * s * 0.88,
                ])
                l_pts.append(p)
                l_t.append(s)
                l_rad.append(r_base * (1.0 - 0.80 * s * s) * 0.001)
                l_rand.append(r_id)
                l_meta.append((side, 1, x_r - cx, s))
                if j > 0:
                    l_edges.append((base_v + j - 1, base_v + j))

        for xi in np.linspace(20.2, 41.8, 36):
            x_r = (xi + rng.normal(0.0, 0.12)) * side
            u = (xi - 30.2) / 13.0
            root = None
            for y_scan in np.arange(817.0, 811.5, -0.18):
                pt = surface.ray_cast((x_r, y_scan, 185.0), (0.0, 0.0, -1.0))[0]
                if pt and pt.z > 142.0 - 2.2 * u * u:
                    root = np.array(pt)
                    break
            if root is None:
                continue
            length = rng.uniform(2.6, 4.2) * (1.0 - 0.3 * u * u)
            r_base = rng.uniform(0.062, 0.088)
            r_id = rng.random()
            base_v = len(l_pts)
            for j in range(n_lp):
                s = j / (n_lp - 1)
                p = root + np.array([
                    side * s * (0.4 + 0.7 * u),
                    -0.25 - 1.35 * s,
                    length * s * 0.75,
                ])
                l_pts.append(p)
                l_t.append(s)
                l_rad.append(r_base * (1.0 - 0.80 * s * s) * 0.001)
                l_rand.append(r_id)
                l_meta.append((side, 0, x_r - cx, s))
                if j > 0:
                    l_edges.append((base_v + j - 1, base_v + j))

    l_arr = np.asarray(l_pts, dtype=float)
    l_meta_arr = np.asarray(l_meta, dtype=float)
    me_l = bpy.data.meshes.new('S1_Lash_Guide')
    me_l.from_pydata((_mh_to_station(l_arr, T, rig.HEAD_ORIGIN_MM) * 0.001).tolist(), l_edges, [])
    for aname, arr in (('hair_t', l_t), ('hair_rad', l_rad), ('hair_rand', l_rand)):
        a = me_l.attributes.new(aname, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.asarray(arr, dtype=np.float32))
    ob_l = bpy.data.objects.new('S1_Lash_Guide', me_l)
    coll.objects.link(ob_l)
    ob_l.parent = arm_obj

    ob_l.shape_key_add(name='Basis')
    sk_obj = ob_l.data.shape_keys
    sk_obj.use_relative = False
    for f in range(1, 85):
        c = telemetry['cues'][f]
        blink = c['blink']
        lid_low = c['lid_low']
        lid_up = c['lid_up']
        focus = c['brow_focus']
        p_f = l_arr.copy()
        for side in (-1, 1):
            cx = 30.2 * side
            c_eye = np.array([cx, rig.EYE_CENTER_MH_Y, rig.EYE_CENTER_MH_Z])
            open_theta = radians(2.8 * lid_low - 7.5 * lid_up)
            theta_u = open_theta + (radians(42.0) - open_theta) * blink
            theta_l = -radians(6.0 * blink + 1.4 * focus * (1.0 - blink))
            mu = (l_meta_arr[:, 0] == side) & (l_meta_arr[:, 1] == 1)
            if np.any(mu):
                dx = l_meta_arr[mu, 2]
                lat_w = np.clip(1.0 - (dx / 15.2) ** 2, 0.0, 1.0) ** 0.65
                ang = theta_u * lat_w
                ca, sa = np.cos(ang), np.sin(ang)
                rel = p_f[mu] - c_eye
                p_f[mu] = c_eye + np.column_stack((rel[:, 0], rel[:, 1] * ca - rel[:, 2] * sa, rel[:, 1] * sa + rel[:, 2] * ca))
            ml = (l_meta_arr[:, 0] == side) & (l_meta_arr[:, 1] == 0)
            if np.any(ml):
                dx = l_meta_arr[ml, 2]
                lat_w = np.clip(1.0 - (dx / 15.2) ** 2, 0.0, 1.0) ** 0.65
                ang = theta_l * lat_w
                ca, sa = np.cos(ang), np.sin(ang)
                rel = p_f[ml] - c_eye
                p_f[ml] = c_eye + np.column_stack((rel[:, 0] - side * 1.50 * blink * lat_w, rel[:, 1] * ca - rel[:, 2] * sa, rel[:, 1] * sa + rel[:, 2] * ca))

        k = ob_l.shape_key_add(name=f'F{f:02d}', from_mix=False)
        k.interpolation = 'KEY_LINEAR'
        k.data.foreach_set('co', (_mh_to_station(p_f, T, rig.HEAD_ORIGIN_MM) * 0.001).astype('f').ravel())
        sk_obj.eval_time = k.frame
        sk_obj.keyframe_insert('eval_time', frame=f)
    sk_obj.keyframe_insert('eval_time', frame=115)
    for fc in base.action_curves(sk_obj.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.update()

    vg = ob_l.vertex_groups.new(name='Head')
    vg.add(list(range(len(l_arr))), 1.0, 'REPLACE')
    ob_l.modifiers.new('Rig', 'ARMATURE').object = arm_obj
    ob_l_curves = _wrap_as_cycles_curves(ob_l, 'S1_Lash line', coll, lash_mat)
    return ob_b_curves, ob_l_curves


def _build_stubble(arm_obj, coll, v_sculpt, faces, T, telemetry, stubble_mat):
    """Real 3D Cycles curve stubble (11,000 crisp 0.55-0.95 mm bristles) across upper lip,
    chin, jawline, lower cheeks & submental neck — replaces airbrushed grey beard smudge!
    """
    rng = np.random.default_rng(197305)
    # Build triangle area CDF over the lower-face beard zone for fast exact uniform sampling
    tris = []
    areas = []
    probs = []
    for f in faces:
        v0, v1, v2, v3 = v_sculpt[f[0]], v_sculpt[f[1]], v_sculpt[f[2]], v_sculpt[f[3]]
        for a, b, c in ((v0, v1, v2), (v0, v2, v3)):
            ctr = (a + b + c) / 3.0
            x, y, z = ctr
            ax = abs(x)
            # Beard growth probability field matching anatomical male 5-o'clock shadow
            if y > 792.0 or y < 706.0 or z < 50.0:
                continue
            # Exclude lips & oral opening cleanly
            lip_ex = exp(-(((ax / 24.5) ** 2) + (((y - 752.2) / 6.8) ** 2) + (((z - 157.0) / 17.0) ** 2)))
            if lip_ex > 0.35:
                continue
            # Exclude nose tip & nostrils
            if y > 769.0 and ax < 18.0 and z > 148.0:
                continue
            jaw_p = float(_ss((778.0 - y + 0.14 * ax) / 20.0) * _ss((y - 708.0) / 18.0) * _ss((z - 56.0) / 28.0))
            must_p = float(exp(-(((ax / 22.0) ** 2) + (((y - 763.5) / 4.8) ** 2) + (((z - 156.0) / 15.0) ** 2))))
            p_grow = min(1.0, max(jaw_p, must_p * 0.95)) * (1.0 - min(1.0, lip_ex * 2.2))
            if p_grow < 0.06:
                continue
            nrm = np.cross(b - a, c - a)
            area = 0.5 * float(np.linalg.norm(nrm))
            if area < 1e-6:
                continue
            n_u = nrm / (2.0 * area)
            tris.append((a, b, c, n_u))
            areas.append(area * p_grow)

    weights = np.asarray(areas, dtype=float)
    cdf = np.cumsum(weights)
    cdf /= cdf[-1]

    n_hairs = 14000
    chosen = np.searchsorted(cdf, rng.random(n_hairs))
    chosen = np.minimum(chosen, len(tris) - 1)

    pts = np.empty((n_hairs, 2, 3), dtype=np.float32)
    rads = np.empty((n_hairs, 2), dtype=np.float32)
    y_mh_root = np.empty(n_hairs, dtype=np.float32)

    r1 = np.sqrt(rng.random(n_hairs))
    r2 = rng.random(n_hairs)
    w_a = 1.0 - r1
    w_b = r1 * (1.0 - r2)
    w_c = r1 * r2
    lens = rng.uniform(0.60, 1.02, size=n_hairs)
    r0s = rng.uniform(0.070, 0.098, size=n_hairs)
    jit = rng.normal(0.0, 0.16, size=(n_hairs, 3))

    for i in range(n_hairs):
        a, b, c, n_u = tris[chosen[i]]
        root = w_a[i] * a + w_b[i] * b + w_c[i] * c
        # Stubble grows outward & slightly downward along jawline grain
        grain = np.array([0.12 * np.sign(root[0]), -0.45, 0.15])
        d = n_u * 0.85 + grain + jit[i]
        d /= max(float(np.linalg.norm(d)), 1e-6)
        pts[i, 0] = root - n_u * 0.18  # embedded cleanly in dermis
        pts[i, 1] = root + d * lens[i]
        rads[i, 0] = r0s[i] * 0.001
        rads[i, 1] = r0s[i] * 0.45 * 0.001
        y_mh_root[i] = root[1]

    flat_mh = pts.reshape(-1, 3)
    flat_st = _mh_to_station(flat_mh, T, rig.HEAD_ORIGIN_MM, neck_blend=True) * 0.001
    e0 = np.arange(0, 2 * n_hairs, 2, dtype=np.int32)
    edges = np.column_stack((e0, e0 + 1)).tolist()

    me = bpy.data.meshes.new('S1_Stubble_Guide')
    me.from_pydata(flat_st.astype(np.float32).tolist(), edges, [])
    a_r = me.attributes.new('hair_rad', 'FLOAT', 'POINT')
    a_r.data.foreach_set('value', np.ascontiguousarray(rads.ravel(), dtype=np.float32))
    ob = bpy.data.objects.new('S1_Stubble_Guide', me)
    coll.objects.link(ob)
    ob.parent = arm_obj

    # Bind cleanly to Head (submental lower border blends smoothly into Neck_High)
    vg_hd = ob.vertex_groups.new(name='Head')
    vg_nh = ob.vertex_groups.new(name='Neck_High')
    y_flat = np.repeat(y_mh_root, 2)
    z_flat = flat_mh[:, 2]
    w_nh = np.clip((726.0 - y_flat) / 28.0, 0.0, 0.45) * np.clip((108.0 - z_flat) / 30.0, 0.0, 1.0)
    ids = np.arange(2 * n_hairs, dtype=np.int32)
    vg_hd.add(ids[w_nh < 0.01].tolist(), 1.0, 'REPLACE')
    for vi in ids[w_nh >= 0.01]:
        wn = float(w_nh[vi])
        vg_hd.add([int(vi)], 1.0 - wn, 'REPLACE')
        vg_nh.add([int(vi)], wn, 'REPLACE')

    ob.modifiers.new('Rig', 'ARMATURE').object = arm_obj
    return _wrap_as_cycles_curves(ob, 'S1_Stubble', coll, stubble_mat)


def _build_1973_hair(arm_obj, coll, v_sculpt, faces, T, telemetry, hair_mat):
    """Haircut for the cabin scientist in 1973.
    - Higher mature hairline (52 mm forehead + 13 mm temporal recession -> ages him to 38-42!).
    - Lower crown (-8 mm, max 3.2 mm loft -> ZERO smooth felt helmet!) + 3.5% crisp wispy flyaways.
    - Visible left side parting (theta=+0.42) with structured 3-4 mm combed locks and explicit
      4.0 mm comb-tooth grooves so strand separation reads clearly at delivery scale!
    - Narrow blunt-tapered 23 mm sideburns (fading over last 5 mm) + hair swept cleanly above and
      behind the ear helix so the LOWER TWO-THIRDS OF THE SCULPTED EAR READ CLEARLY!
    - Offline damped spring secondary inertia (3.2 Hz, zeta=0.45) baked into 3 basis shape keys.
    """
    surface = BVHTree.FromPolygons(v_sculpt, faces)
    rng = np.random.default_rng(197304)
    c_skull = np.array([0.0, 826.0, 52.0])

    # Softly rounded mature male hairline matching shot_s1_skin.py (NO hard diagonal temple slash)
    th_knots = np.array([0.0, 0.36, 0.62, 0.84, 1.04, 1.28, 1.56, 1.92, 2.50, pi])
    y_knots  = np.array([882.0, 884.0, 884.0, 854.0, 818.0, 812.0, 804.0, 756.0, 738.0, 732.0])

    part_theta = 0.44  # Crisp mature left side parting

    def scalp_hit(theta, phi_elev):
        sp, cp = sin(phi_elev), cos(phi_elev)
        d = Vector((sin(theta) * sp, cp, cos(theta) * sp))
        hit, _, _, dist = surface.ray_cast(Vector(c_skull), d, 145.0)
        if hit is None or dist is None or dist > 135.0:
            return None, None
        p = np.array(hit)
        if abs(p[0]) > 72.0 and 770.0 < p[1] < 835.0 and 15.0 < p[2] < 76.0:
            p[0] = np.sign(p[0]) * 71.0
        n_out = p - c_skull
        n_out /= max(np.linalg.norm(n_out), 1e-6)
        return p, n_out

    n_seg = 8
    s_grid = np.linspace(0.0, 1.0, n_seg)
    guides = []

    def build_strand(p0, n0, theta0, y0, length_mm, lift_mm, sweep_dir, curl_amp, down_drop, is_sideburn=False):
        pts_s = np.zeros((n_seg, 3), dtype=float)
        e_lat = np.array([cos(theta0), 0.0, -sin(theta0)])
        e_lat -= n0 * np.dot(e_lat, n0)
        e_lat /= max(np.linalg.norm(e_lat), 1e-6)
        e_dn = np.array([0.0, -1.0, 0.0])
        e_dn -= n0 * np.dot(e_dn, n0)
        e_dn /= max(np.linalg.norm(e_dn), 1e-6)

        if is_sideburn:
            flow = 0.12 * sweep_dir * e_lat + 0.99 * e_dn
        else:
            flow = sweep_dir * e_lat + down_drop * e_dn
            flow /= max(np.linalg.norm(flow), 1e-6)

        step_len = length_mm / (n_seg - 1)
        pts_s[0] = p0 - n0 * 1.1
        cur_p = p0.copy()
        for k in range(1, n_seg):
            s = k / (n_seg - 1)
            grav = np.array([0.0, -1.0, 0.0]) * (0.35 * s * s)
            wave = e_lat * (curl_amp * sin(pi * 1.6 * s))
            cand = cur_p + (flow + grav) * step_len + wave * (step_len * 0.16)
            d_c = cand - c_skull
            r_c = np.linalg.norm(d_c)
            dir_v = Vector(d_c / max(r_c, 1e-6))
            hit, _, _, dist = surface.ray_cast(Vector(c_skull), dir_v, 150.0)
            min_r = 75.0
            if hit is not None and dist is not None and dist < 135.0:
                hp = np.array(hit)
                # Sweep cleanly ABOVE and BEHIND the ear helix so lower 2/3 of ear stay 100% exposed
                if abs(hp[0]) > 71.0 and 765.0 < hp[1] < 824.0 and 16.0 < hp[2] < 76.0:
                    min_r = 72.0
                    cand[2] -= 3.2 * s  # tuck neatly behind ear
                else:
                    min_r = dist + 0.55
            # Deep 2.3 mm comb-tooth ridge-to-valley relief -> crisp lock/strand separation at 1:1 4K
            groove = 2.25 * sin(y0 * 1.65 + theta0 * 24.0) * sin(pi * s)
            loft = lift_mm * (sin(pi * (s ** 0.75)) ** 0.85) + 0.85 * (1.0 - s) + groove
            new_r = r_c * 0.25 + (min_r + loft) * 0.75
            new_r = max(new_r, min_r + 0.45)
            cur_p = c_skull + (d_c / max(r_c, 1e-6)) * new_r
            pts_s[k] = cur_p
        return pts_s

    # 1) ~500 evenly spaced scalp lock guides via dense Fibonacci lattice (zero forehead bald comb-over gaps)
    n_fib = 840
    golden = pi * (3.0 - np.sqrt(5.0))
    for k_f in range(n_fib):
        cp = -0.32 + 1.316 * (k_f + 0.5) / n_fib
        phi = float(np.arccos(np.clip(cp, -1.0, 1.0)))
        th = float(((k_f * golden + rng.normal(0.0, 0.04) + pi) % (2.0 * pi)) - pi)
        p0, n0 = scalp_hit(th, phi)
        if p0 is None:
            continue
        ath = abs(th)
        # Organic irregular hairline stagger (±3.6 mm) so hairline never reads as a hard painted edge
        y_lim = float(np.interp(ath, th_knots, y_knots)) + rng.normal(0.0, 3.6)
        if p0[1] < y_lim:
            continue
        # Strictly exclude ear & pre-auricular lower zone (handled by narrow tapered sideburn)
        if abs(p0[0]) > 67.0 and 765.0 < p0[1] < 826.0 and 16.0 < p0[2] < 78.0:
            continue
        # Fine realistic 1.5 mm parting line (NOT a wide bald runway)
        if abs(th - part_theta) < 0.020 and p0[2] > 65.0 and p0[1] > 882.0:
            continue
        margin = p0[1] - y_lim
        if part_theta < th < 2.35:
            sweep_dir = 0.90
        elif -2.4 < th <= part_theta:
            sweep_dir = -0.96
        else:
            sweep_dir = -0.28 if th < 0 else 0.24
        near_crown = exp(-((p0[1] - 912.0) / 26.0) ** 2)
        near_nape = _ss((795.0 - p0[1]) / 45.0) * _ss((ath - 1.5) / 0.5)
        length = rng.uniform(32.0, 52.0) * (1.0 - 0.50 * near_nape) * (0.55 + 0.45 * min(1.0, margin / 14.0))
        # Above camera-side ear: crisp shorter 1973 trim swept BACK cleanly above ear helix
        if -1.85 < th < -0.78 and 818.0 < p0[1] < 886.0:
            length = rng.uniform(32.0, 46.0)
            sweep_dir = -0.98
        # Lower mature crown (2.4-4.5 mm loft, distinct lock texture -> zero smooth felt cap)
        lift = rng.uniform(2.4, 4.5) * (1.0 - 0.45 * near_nape) * (0.50 + 0.50 * min(1.0, margin / 12.0))
        if near_crown > 0.30:
            lift = min(lift, 3.6)
        # Frontal hairline sweeps cleanly SIDEWAYS & softly forward along the hairline (zero comb-over gaps)
        if ath < 0.88 and margin < 28.0:
            down_drop = 0.16 + 0.14 * rng.random()
            length = rng.uniform(28.0, 46.0)
            lift = rng.uniform(2.6, 4.4)
        else:
            down_drop = 0.44 + 0.62 * near_nape + (0.24 if ath > 1.35 else 0.0)
        g = build_strand(p0, n0, th, p0[1], length, lift, sweep_dir, rng.uniform(-0.22, 0.22), down_drop)
        # Tighter 2.8-4.2 mm coherent lock ribbons -> crisp macro strand separation & comb valleys
        guides.append((g, margin, th, False, False, rng.uniform(2.8, 4.2)))

    # 2) Clean Square-Trimmed 1973 Sideburns (no pointed blade, softly faded horizontal trim at y=804)
    for side in (-1, 1):
        for _ in range(22):
            z_sb = rng.uniform(69.0, 86.0)
            y_sb = rng.uniform(804.0, 838.0)
            if y_sb < 810.0 and rng.random() > (y_sb - 803.0) / 7.0:
                continue
            hit = surface.ray_cast((side * 120.0, y_sb, z_sb), (-side, 0.0, 0.0))[0]
            if hit is None:
                continue
            p0 = np.array(hit)
            n0 = p0 - c_skull
            n0 /= max(np.linalg.norm(n0), 1e-6)
            th = float(np.arctan2(p0[0], p0[2] - 52.0))
            length = rng.uniform(5.0, 10.0) * (0.40 + 0.60 * (y_sb - 802.0) / 36.0)
            g = build_strand(p0, n0, th, y_sb, length, rng.uniform(0.5, 1.1), -0.06 * side, 0.04, 1.0, is_sideburn=True)
            guides.append((g, 8.0, th, False, True, rng.uniform(1.8, 2.8)))

    # 3) Clean Tapered Nape Guides behind BOTH ears (strictly above y=748 near ear -> zero stray spike behind lobe)
    for _ in range(44):
        th = rng.choice([-1.0, 1.0]) * rng.uniform(1.78, pi)
        y_np = rng.uniform(748.0, 804.0)
        dir_v = Vector((sin(th), (y_np - 826.0) / 95.0, cos(th))).normalized()
        hit = surface.ray_cast(Vector(c_skull), dir_v, 140.0)[0]
        if hit is None:
            continue
        p0 = np.array(hit)
        n0 = p0 - c_skull
        n0 /= max(np.linalg.norm(n0), 1e-6)
        length = rng.uniform(10.0, 22.0) * (0.45 + 0.55 * (p0[1] - 720.0) / 80.0)
        g = build_strand(p0, n0, th, p0[1], length, rng.uniform(0.9, 2.2), -0.18 * np.sign(th), 0.10, 1.0, is_sideburn=True)
        guides.append((g, 8.0, th, False, True, rng.uniform(2.4, 3.8)))

    # Populate crisp coherent combed lock ribbons + 6.5% silhouette-breaking flyaways + 4,200 feathered hairline wisps
    children_per_guide = 48
    n_guides = len(guides)
    n_baby = 4200
    total_strands = n_guides * children_per_guide + n_baby
    all_pts = np.empty((total_strands, n_seg, 3), dtype=np.float32)
    all_t = np.broadcast_to(s_grid.astype(np.float32)[None, :], (total_strands, n_seg)).copy()
    all_rad = np.empty((total_strands, n_seg), dtype=np.float32)
    all_rand = np.empty((total_strands, n_seg), dtype=np.float32)
    all_lag_w = np.empty((total_strands, n_seg), dtype=np.float32)

    idx = 0
    for g_pts, margin, th, _, is_sb, c_rad in guides:
        n_c = children_per_guide
        # Two tight sub-locks per guide so comb-stroke ribbons & dark valleys stay razor-sharp at 1:1 4K
        sub_id = rng.integers(0, 2, size=n_c)
        sub_off = rng.normal(0.0, c_rad * 0.42, size=(2, 3))
        sub_tone = rng.random(2)
        jit = sub_off[sub_id] + rng.normal(0.0, c_rad * 0.24, size=(n_c, 3))
        n_root = g_pts[0] - c_skull
        n_root /= max(np.linalg.norm(n_root), 1e-6)
        jit -= n_root[None, :] * (jit @ n_root)[:, None]

        # Strong lock clumping (clump_taper=0.52) + 6.5% crisp wispy crown/temple flyaways
        is_fly = rng.random(n_c) < 0.065
        clump_taper = (1.0 - 0.52 * (s_grid ** 1.05))[None, :, None]
        fly_lift = np.where(is_fly[:, None, None], (s_grid ** 1.05)[None, :, None] * rng.uniform(3.2, 6.2, (n_c, 1, 1)) * n_root[None, None, :], 0.0)
        kink = rng.normal(0.0, 0.45, size=(n_c, 1, 3)) * np.sin(pi * s_grid)[None, :, None]

        all_pts[idx:idx + n_c] = g_pts[None, :, :] + jit[:, None, :] * clump_taper + kink + fly_lift

        # Crisp 1:1 4K strand radius (0.14-0.21 mm root -> 0.04 mm tip -> survives OIDN denoising)
        r0 = rng.uniform(0.140, 0.210, size=(n_c, 1)) * (0.70 if is_sb else 1.0)
        r0 = np.where(is_fly[:, None], r0 * 0.52, r0)
        all_rad[idx:idx + n_c] = (r0 * (1.0 - 0.78 * (s_grid[None, :] ** 1.35)) * 0.001).astype(np.float32)
        # 68% lock-coherent tone + 32% per-strand tone -> crisp readable macro strand striations
        strand_tone = np.clip(0.68 * sub_tone[sub_id] + 0.32 * rng.random(n_c), 0.0, 1.0).astype(np.float32)
        all_rand[idx:idx + n_c] = np.broadcast_to(strand_tone[:, None], (n_c, n_seg))
        free_scale = (0.30 if is_sb else 1.0) * np.where(is_fly, 1.50, 1.0)
        all_lag_w[idx:idx + n_c] = (free_scale[:, None] * (s_grid[None, :] ** 1.85)).astype(np.float32)
        idx += n_c

    # 4,200 Feathered hairline & temple transition wisps softening the forehead border
    for _ in range(n_baby):
        th = rng.uniform(-2.5, 2.2)
        ath = abs(th)
        y_base = float(np.interp(ath, th_knots, y_knots))
        y_off = rng.triangular(-5.5, 2.0, 12.0)
        y_b = y_base + y_off
        dir_v = Vector((sin(th), (y_b - 826.0) / 96.0, cos(th))).normalized()
        hit = surface.ray_cast(Vector(c_skull), dir_v, 140.0)[0]
        if hit is None or (abs(hit.x) > 68.0 and 765.0 < hit.y < 825.0 and 16.0 < hit.z < 76.0):
            all_pts[idx] = guides[0][0]
            all_rad[idx] = 0.000030
            all_rand[idx] = 0.5
            all_lag_w[idx] = 0.0
            idx += 1
            continue
        p0 = np.array(hit)
        n0 = p0 - c_skull
        n0 /= max(np.linalg.norm(n0), 1e-6)
        sweep_dir = 0.82 if (part_theta < th < 2.2) else -0.88
        length = rng.uniform(9.0, 22.0) * (0.45 + 0.55 * max(0.0, (y_off + 5.5) / 17.5))
        b_pts = build_strand(p0, n0, th, y_b, length, rng.uniform(0.5, 1.6), sweep_dir, rng.uniform(-0.22, 0.22), 0.16, is_sideburn=(ath > 0.95))
        all_pts[idx] = b_pts
        r_b = rng.uniform(0.055, 0.092)
        all_rad[idx] = (r_b * (1.0 - 0.80 * (s_grid ** 1.35)) * 0.001).astype(np.float32)
        all_rand[idx] = rng.random()
        all_lag_w[idx] = (0.60 * (s_grid ** 1.8)).astype(np.float32)
        idx += 1

    flat_mh = all_pts.reshape(-1, 3)
    flat_st = _mh_to_station(flat_mh, T, rig.HEAD_ORIGIN_MM) * 0.001
    n_v = len(flat_st)
    base_i = np.arange(total_strands, dtype=np.int32)[:, None] * n_seg
    e0 = (base_i + np.arange(n_seg - 1, dtype=np.int32)[None, :]).ravel()
    edges = np.column_stack((e0, e0 + 1)).tolist()

    me = bpy.data.meshes.new('S1_Hair_Guide')
    me.from_pydata(flat_st.astype(np.float32).tolist(), edges, [])
    for aname, arr in (('hair_t', all_t.ravel()), ('hair_rad', all_rad.ravel()), ('hair_rand', all_rand.ravel())):
        a = me.attributes.new(aname, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.ascontiguousarray(arr, dtype=np.float32))

    ob = bpy.data.objects.new('S1_Hair_Guide', me)
    coll.objects.link(ob)
    ob.parent = arm_obj

    ob.shape_key_add(name='Basis')
    lag_w = all_lag_w.ravel()[:, None]
    axes_m = [T[0] * 0.001, T[1] * 0.001, T[2] * 0.001]
    lag_keys = []
    for axis_name, ax_v in zip(('Lag_X', 'Lag_Y', 'Lag_Z'), axes_m):
        k = ob.shape_key_add(name=axis_name, from_mix=False)
        k.slider_min = -6.0
        k.slider_max = 6.0
        co_k = flat_st + lag_w * ax_v[None, :]
        k.data.foreach_set('co', np.ascontiguousarray(co_k, dtype=np.float32).ravel())
        lag_keys.append(k)

    for f in range(1, 95):
        disp = telemetry['hair_spring'][f]
        for idx_ax, k in enumerate(lag_keys):
            k.value = float(disp[idx_ax])
            k.keyframe_insert('value', frame=f)
    for fc in base.action_curves(ob.data.shape_keys.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
        fc.update()

    vg_hd = ob.vertex_groups.new(name='Head')
    vg_nh = ob.vertex_groups.new(name='Neck_High')
    y_mh_flat = flat_mh[:, 1]
    z_mh_flat = flat_mh[:, 2]
    w_nh = np.clip((755.0 - y_mh_flat) / 45.0, 0.0, 0.45) * np.clip((40.0 - z_mh_flat) / 40.0, 0.0, 1.0)
    all_ids = np.arange(n_v, dtype=np.int32)
    vg_hd.add(all_ids[w_nh < 0.01].tolist(), 1.0, 'REPLACE')
    for vi in all_ids[w_nh >= 0.01]:
        wn = float(w_nh[vi])
        vg_hd.add([int(vi)], 1.0 - wn, 'REPLACE')
        vg_nh.add([int(vi)], wn, 'REPLACE')

    mod_arm = ob.modifiers.new('Rig', 'ARMATURE')
    mod_arm.object = arm_obj
    mod_arm.use_deform_preserve_volume = True
    return _wrap_as_cycles_curves(ob, 'S1_Combed hair', coll, hair_mat)


def fit(sc, light, arm_obj, telemetry):
    """Build mature 38yo S1_Face, dark-brown S1_Eye/Eye.001, 11k S1_Stubble, feathered S1_Brow,
    dark S1_Lash line, and regroomed S1_Combed hair skinned cleanly to S1_Skeleton.
    """
    with np.load(Path(__file__).with_name('operator_head.npz')) as data:
        v_raw = data['vertices'].astype(float) / 100.0
        faces = data['quads'].tolist()

    obs = bpy.data.objects
    station = obs['HAND_Station']
    coll = station.users_collection[0]

    for name in ('HAND_Neck', 'HAND_Nape', 'HAND_Nape strands'):
        if name in obs:
            obs[name].hide_render = obs[name].hide_viewport = True

    T = rig.head_basis_matrix()
    v_sculpt = _sculpt_head(v_raw)

    q_rest = _mh_to_station(v_sculpt, T, rig.HEAD_ORIGIN_MM, neck_blend=True)
    me = bpy.data.meshes.new('S1_Face')
    me.from_pydata((q_rest * 0.001).tolist(), [], faces)
    me.polygons.foreach_set('use_smooth', [True] * len(faces))
    face = bpy.data.objects.new('S1_Face', me)
    coll.objects.link(face)
    face.parent = arm_obj

    skin_mat = skin_mod.create_skin_material(face, v_sculpt)
    me.materials.append(skin_mat)

    face.shape_key_add(name='Basis')
    sk = me.shape_keys
    sk.use_relative = False
    for f in range(1, 85):
        v_f = _deform_face_mh(v_sculpt, telemetry['cues'][f])
        q_f = _mh_to_station(v_f, T, rig.HEAD_ORIGIN_MM, neck_blend=True)
        k = face.shape_key_add(name=f'F{f:02d}', from_mix=False)
        k.interpolation = 'KEY_LINEAR'
        k.data.foreach_set('co', np.ascontiguousarray(q_f * 0.001, dtype=np.float32).ravel())
        sk.eval_time = k.frame
        sk.keyframe_insert('eval_time', frame=f)
    sk.keyframe_insert('eval_time', frame=115)
    for fc in base.action_curves(sk.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
        fc.update()

    # Smooth cervical spine weighting (z_st collar base = 274 mm -> occiput = 352 mm)
    vg_th = face.vertex_groups.new(name='Thorax')
    vg_nl = face.vertex_groups.new(name='Neck_Low')
    vg_nh = face.vertex_groups.new(name='Neck_High')
    vg_hd = face.vertex_groups.new(name='Head')

    z_st = q_rest[:, 2]
    y_mh = v_sculpt[:, 1]
    z_mh = v_sculpt[:, 2]
    for vi in range(len(q_rest)):
        if y_mh[vi] > 762.0 or (y_mh[vi] > 722.0 and z_mh[vi] > 118.0):
            vg_hd.add([vi], 1.0, 'REPLACE')
            continue
        zs = float(z_st[vi])
        jaw_guard = float(_ss((z_mh[vi] - 96.0) / 22.0) * _ss((y_mh[vi] - 716.0) / 24.0))
        h = max(0.0, min(1.0, (zs - 262.0) / 92.0))
        w0 = exp(-((h - 0.00) / 0.24) ** 2) if h < 0.45 else 0.0
        w1 = exp(-((h - 0.32) / 0.26) ** 2)
        w2 = exp(-((h - 0.68) / 0.26) ** 2)
        w3 = exp(-((h - 1.00) / 0.28) ** 2) if h > 0.45 else 0.0
        ws = w0 + w1 + w2 + w3 + 1e-8
        w0, w1, w2, w3 = w0 / ws, w1 / ws, w2 / ws, w3 / ws
        w0 *= (1.0 - jaw_guard)
        w1 *= (1.0 - jaw_guard)
        w2 *= (1.0 - jaw_guard)
        w3 = w3 * (1.0 - jaw_guard) + jaw_guard
        for vg, w in ((vg_th, w0), (vg_nl, w1), (vg_nh, w2), (vg_hd, w3)):
            if w > 0.002:
                vg.add([vi], float(w), 'REPLACE')

    mod_arm = face.modifiers.new('Rig', 'ARMATURE')
    mod_arm.object = arm_obj
    mod_arm.use_deform_preserve_volume = True
    mod_sub = face.modifiers.new('Contour', 'SUBSURF')
    mod_sub.levels = mod_sub.render_levels = 2

    # Realistic dark-brown eyes + Fresnel cornea + tear meniscus
    m_inner, m_cornea, m_tear = skin_mod.create_eye_materials()
    eyes_objs = _build_eyes(arm_obj, coll, m_inner, m_cornea, m_tear)

    # Dedicated S1_EYES collection so pinpoint eye catchlight hits ONLY the corneas (zero hair/skin hotspot)
    eyes_coll = bpy.data.collections.get('S1_EYES') or bpy.data.collections.new('S1_EYES')
    if eyes_coll.name not in sc.collection.children:
        sc.collection.children.link(eyes_coll)
    for eo in eyes_objs:
        if eo.name not in eyes_coll.objects:
            eyes_coll.objects.link(eo)

    # Dry, natural rich dark-brown hair with clump-coherent strand breakup (zero cap, zero grey dust)
    hair_mat = _create_hair_material('S1_Hair_Principled', root_rgb=(0.025, 0.017, 0.013), tip_rgb=(0.078, 0.056, 0.042), rough=0.27, spec=0.74, use_clump_attr=True)
    brow_mat = _create_hair_material('S1_Brow_Principled', root_rgb=(0.024, 0.018, 0.014), tip_rgb=(0.064, 0.048, 0.038), rough=0.42, spec=0.40, use_clump_attr=True)
    lash_mat = _create_hair_material('S1_Lash_Principled', root_rgb=(0.010, 0.009, 0.008), tip_rgb=(0.022, 0.019, 0.017), rough=0.40, spec=0.35)
    stub_mat = _create_hair_material('S1_Stubble_Principled', root_rgb=(0.026, 0.021, 0.018), tip_rgb=(0.052, 0.044, 0.038), rough=0.52, spec=0.30)

    _build_brows_and_lashes(arm_obj, coll, v_sculpt, faces, T, telemetry, brow_mat, lash_mat)
    _build_stubble(arm_obj, coll, v_sculpt, faces, T, telemetry, stub_mat)
    _build_1973_hair(arm_obj, coll, v_sculpt, faces, T, telemetry, hair_mat)

    # Operator face/eye/hair return lighting:
    # 1) Soft diffuse Panel return (glossy=False; lifted gently from below so down-gaze eye sockets read cleanly)
    light(sc, 'Panel return', (32.685, -0.325, 0.385), (32.455, -0.515, 0.235),
          (0.86, 0.90, 0.96), 0.168, (0.28, 0.19), 54, 'HAND', False)
    # 2) Cool window trace with glossy=True -> crisp cool strand highlights across combed hair
    light(sc, 'Window trace', (32.78, -0.89, 0.47), (32.48, -0.62, 0.24),
          (0.82, 0.88, 0.96), 0.044, (0.18, 0.26), 54, 'HAND', True)
    # 3) Warm rack-lamp cornea catchlight EXCLUSIVELY linked to S1_EYES (tiny crisp golden glint in both dark eyes)
    glint = light(sc, 'Instrument glint', (32.98, -0.34, 0.34), (32.47, -0.52, 0.24),
                  (1.00, 0.86, 0.62), 5.60, (0.044, 0.032), 46, 'S1_EYES', True)
    glint.visible_diffuse = False
