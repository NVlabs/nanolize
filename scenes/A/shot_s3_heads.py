"""Animate the heads, necks and hair of the two roof cleaners.

Both heads use the CC0 MakeHuman mesh in scenes/F/operator_head.npz.
"""
from math import cos, exp, pi, sin, sqrt
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import shot_s3_kinematics as K

FRAMES = list(range(-2, 90, 2))
NPZ_PATH = Path(__file__).resolve().parents[1] / 'F' / 'operator_head.npz'


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _zone(x, y, z, xx, yy, zz, rx, ry, rz, sym=True):
    ax = np.abs(x) if sym else x
    return np.exp(-(((ax - xx) / rx) ** 2 + ((y - yy) / ry) ** 2 + ((z - zz) / rz) ** 2))


def _line(delta, w):
    return np.exp(-((delta / w) ** 2))


def _hide_head_proxies():
    """Hide the head proxies and keep the
    photorealistic wind-blown hair (`CREW_Hair`, `CREW_Sweep`, `CREW_Cowlick`,
    `CREW_NapeEnds`, `CREW_Fringe`, `CREW_Whorl`, `CREW_TemplesGrey`) riding natively
    on our re-keyed articulated `CREW_Crown` / `CREW_Crown.001`!"""
    prefixes = (
        'CREW_Temples', 'CREW_Ear', 'CREW_Helix', 'CREW_Antihelix', 'CREW_Neck',
    )
    for ob in bpy.data.objects:
        # Careful: do NOT hide CREW_TemplesGrey (Celery's silvered temple hair wisps)
        if ob.name.startswith(prefixes) and not ob.name.startswith('CREW_TemplesGrey'):
            ob.hide_render = True
            ob.hide_viewport = True


def _link_obj(ob, member):
    coll = bpy.data.collections.get('CREW') or bpy.context.scene.collection
    coll.objects.link(ob)
    ob.parent = bpy.data.objects['CREW_Apron']
    ob['CREW_member'] = member
    # Link into LOOK_Reflected sky_bounce so the new heads/hair receive sky fill
    bounce = bpy.data.collections.get('LOOK_Reflected sky_bounce')
    if bounce and ob.name not in bounce.objects:
        bounce.objects.link(ob)
    return ob


def _skin_material(name, base_rgb, roughness, stubble_dark=0.36):
    """Photographic weathered outdoor mechanic skin matched directly to CREW_Burnish / CREW_Sun
    (two-scale sun freckling, matte pore relief, subtle SSS=0.16 — ZERO peach wax-doll glow!)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Subsurface Weight'].default_value = 0.16
    bs.inputs['Subsurface Scale'].default_value = 0.0031
    bs.inputs['Subsurface Radius'].default_value = (1.0, 0.45, 0.24)
    bs.inputs['Specular IOR Level'].default_value = 0.30
    bs.inputs['Coat Weight'].default_value = 0.0

    def node(kind, x, y):
        n = nt.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        return n

    rest = node('Attribute', -1100, 0)
    rest.attribute_name = 'Rig_Rest'
    comp = node('Attribute', -800, 320)
    comp.attribute_name = 'Complexion'
    whisk = node('Attribute', -800, 120)
    whisk.attribute_name = 'Whiskers'
    oil = node('Attribute', -800, -180)
    oil.attribute_name = 'SurfaceOil'

    # Two-scale outdoor sun mottling + sun-weathered freckling matching CREW_Burnish/CREW_Sun
    mottle = node('TexNoise', -820, 40)
    mottle.inputs['Scale'].default_value = 0.036
    mottle.inputs['Detail'].default_value = 3.2
    mottle.inputs['Roughness'].default_value = 0.62
    nt.links.new(rest.outputs['Vector'], mottle.inputs['Vector'])

    freck = node('TexNoise', -820, -480)
    freck.inputs['Scale'].default_value = 0.18
    freck.inputs['Detail'].default_value = 2.6
    nt.links.new(rest.outputs['Vector'], freck.inputs['Vector'])

    freck_m = node('MapRange', -590, -480)
    freck_m.inputs['From Min'].default_value = 0.54
    freck_m.inputs['From Max'].default_value = 0.72
    freck_m.inputs['To Min'].default_value = 0.0
    freck_m.inputs['To Max'].default_value = 0.38
    nt.links.new(freck.outputs['Fac'], freck_m.inputs['Value'])

    pores = node('TexNoise', -820, -340)
    pores.inputs['Scale'].default_value = 0.65
    pores.inputs['Detail'].default_value = 2.5
    pores.inputs['Roughness'].default_value = 0.60
    nt.links.new(rest.outputs['Vector'], pores.inputs['Vector'])

    follicles = node('TexNoise', -820, -110)
    follicles.inputs['Scale'].default_value = 0.95
    follicles.inputs['Detail'].default_value = 1.5
    nt.links.new(rest.outputs['Vector'], follicles.inputs['Vector'])

    f_map = node('MapRange', -590, -110)
    f_map.inputs['From Min'].default_value = 0.42
    f_map.inputs['From Max'].default_value = 0.72
    f_map.inputs['To Min'].default_value = 0.0
    f_map.inputs['To Max'].default_value = stubble_dark
    nt.links.new(follicles.outputs['Fac'], f_map.inputs['Value'])

    stub_mul = node('Math', -390, 40)
    stub_mul.operation = 'MULTIPLY'
    nt.links.new(whisk.outputs['Fac'], stub_mul.inputs[0])
    nt.links.new(f_map.outputs['Result'], stub_mul.inputs[1])

    mot_map = node('MapRange', -590, 180)
    mot_map.inputs['From Min'].default_value = 0.22
    mot_map.inputs['From Max'].default_value = 0.78
    mot_map.inputs['To Min'].default_value = 0.72
    mot_map.inputs['To Max'].default_value = 1.18
    nt.links.new(mottle.outputs['Fac'], mot_map.inputs['Value'])

    fac_sub = node('Math', -240, 140)
    fac_sub.operation = 'SUBTRACT'
    nt.links.new(mot_map.outputs['Result'], fac_sub.inputs[0])
    nt.links.new(stub_mul.outputs['Value'], fac_sub.inputs[1])

    fac_fr = node('Math', -120, 140)
    fac_fr.operation = 'SUBTRACT'
    nt.links.new(fac_sub.outputs['Value'], fac_fr.inputs[0])
    nt.links.new(freck_m.outputs['Result'], fac_fr.inputs[1])

    tint = node('MixRGB', 20, 260)
    tint.blend_type = 'MULTIPLY'
    tint.inputs['Fac'].default_value = 1.0
    nt.links.new(comp.outputs['Color'], tint.inputs[1])
    nt.links.new(fac_fr.outputs['Value'], tint.inputs[2])
    nt.links.new(tint.outputs[0], bs.inputs['Base Color'])

    # Weathered matte roughness matching CREW_Burnish / CREW_Sun (0.58 +/- 0.10)
    r_base = node('MapRange', -420, -210)
    r_base.inputs['From Min'].default_value = 0.2
    r_base.inputs['From Max'].default_value = 0.8
    r_base.inputs['To Min'].default_value = roughness - 0.10
    r_base.inputs['To Max'].default_value = roughness + 0.12
    nt.links.new(mottle.outputs['Fac'], r_base.inputs['Value'])

    oil_mul = node('Math', -420, -340)
    oil_mul.operation = 'MULTIPLY'
    oil_mul.inputs[1].default_value = 0.06
    nt.links.new(oil.outputs['Fac'], oil_mul.inputs[0])

    r_sub = node('Math', -200, -210)
    r_sub.operation = 'SUBTRACT'
    r_sub.use_clamp = True
    nt.links.new(r_base.outputs['Result'], r_sub.inputs[0])
    nt.links.new(oil_mul.outputs['Value'], r_sub.inputs[1])
    nt.links.new(r_sub.outputs['Value'], bs.inputs['Roughness'])

    h_add = node('Math', -340, -420)
    h_add.operation = 'ADD'
    nt.links.new(pores.outputs['Fac'], h_add.inputs[0])
    nt.links.new(stub_mul.outputs['Value'], h_add.inputs[1])

    bump = node('Bump', -120, -380)
    bump.inputs['Distance'].default_value = 0.00048
    bump.inputs['Strength'].default_value = 0.62
    nt.links.new(h_add.outputs['Value'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bs.inputs['Normal'])

    mat.diffuse_color = (*base_rgb, 1.0)
    return mat


def _hair_materials(j):
    """Natural directional 1973 human hair shades with crisp anisotropic specular sheen
    and rich root-to-highlight tonal contrast (kills dark flat cap read at 4K!)."""
    if j == 0:
        # Chalk: rich 1973 swept dark-chestnut hair (dark roots, warm chestnut locks, sunlit tips)
        specs = [
            ('CREW_Rig_Hair_Chalk_Dark',  (0.030, 0.018, 0.011), 0.54, 0.42),
            ('CREW_Rig_Hair_Chalk_Mid',   (0.084, 0.054, 0.035), 0.50, 0.46),
            ('CREW_Rig_Hair_Chalk_Warm',  (0.156, 0.102, 0.060), 0.47, 0.48),
        ]
    else:
        # Celery: weathered dark-ash & crisp silver-grey salt-and-pepper highlights
        specs = [
            ('CREW_Rig_Hair_Celery_Dark',   (0.032, 0.023, 0.018), 0.54, 0.44),
            ('CREW_Rig_Hair_Celery_Ash',    (0.096, 0.080, 0.067), 0.50, 0.46),
            ('CREW_Rig_Hair_Celery_Silver', (0.268, 0.248, 0.224), 0.48, 0.48),
        ]
    mats = []
    for name, rgb, rough, spec in specs:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.diffuse_color = (*rgb, 1.0)
        nt = m.node_tree
        bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        tc = nt.nodes.new('ShaderNodeTexCoord')
        tc.location = (-720, 120)
        ns = nt.nodes.new('ShaderNodeTexNoise')
        ns.location = (-500, 180)
        ns.inputs['Scale'].default_value = 95.0
        ns.inputs['Detail'].default_value = 4.0
        nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])

        mix_c = nt.nodes.new('ShaderNodeMixRGB')
        mix_c.location = (-240, 220)
        mix_c.inputs[1].default_value = (rgb[0] * 0.72, rgb[1] * 0.72, rgb[2] * 0.72, 1.0)
        mix_c.inputs[2].default_value = (rgb[0] * 1.28, rgb[1] * 1.24, rgb[2] * 1.18, 1.0)
        nt.links.new(ns.outputs['Fac'], mix_c.inputs['Fac'])
        nt.links.new(mix_c.outputs['Color'], bs.inputs['Base Color'])

        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.location = (-240, 20)
        mr.inputs['From Min'].default_value = 0.25
        mr.inputs['From Max'].default_value = 0.75
        mr.inputs['To Min'].default_value = rough - 0.10
        mr.inputs['To Max'].default_value = rough + 0.10
        nt.links.new(ns.outputs['Fac'], mr.inputs['Value'])
        nt.links.new(mr.outputs['Result'], bs.inputs['Roughness'])

        bs.inputs['Specular IOR Level'].default_value = spec
        bs.inputs['Anisotropic'].default_value = 0.46
        bs.inputs['Sheen Weight'].default_value = 0.18
        bs.inputs['Sheen Roughness'].default_value = 0.52
        bs.inputs['Sheen Tint'].default_value = (0.64, 0.52, 0.40, 1.0) if j == 0 else (0.66, 0.64, 0.60, 1.0)
        mats.append(m)
    return mats


def _simple_mat(name, rgb, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb, 1.0)
    bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value = (*rgb, 1.0)
    bs.inputs['Roughness'].default_value = rough
    return m


def _sculpt_head(v_raw, j):
    """Sculpt MakeHuman head mesh (mm, Y-up +Z-anterior) into two distinct men."""
    v = v_raw.copy()
    x, y, z = v.T

    if j == 0:
        # Chalk (~30yo): leaner cheekbones & jaw, subtle brow focus, crisp ear relief
        v[:, 0] *= 0.965  # slightly narrower cranium/jaw
        v[:, 0] *= 1.0 + 0.045 * _zone(x, y, z, 42, 756, 102, 26, 36, 52)
        v[:, 2] += (
            3.8 * _zone(x, y, z, 38, 798, 134, 24, 16, 26)   # malar plane
            - 3.4 * _zone(x, y, z, 46, 774, 122, 14, 18, 24) # hollow under cheek
            + 2.4 * _zone(x, y, z, 0, 728, 148, 28, 18, 20)  # lean chin
            + 1.8 * _zone(x, y, z, 26, 835, 149, 26, 8, 16)  # focused brow ridge
            - 1.4 * _zone(x, y, z, 62, 828, 114, 15, 24, 20) # temple plane
        )
        # Natural anatomical ear pinna: keep well-proportioned against temporal bone (NO huge
        # self-shadowing fin!) while rotating outer helix slightly forward-outward so helix &
        # antihelix ridges catch golden key light cleanly like the cheek
        ear_back = _zone(x, y, z, 78, 804, 38, 16, 26, 18)
        ear_helix = _zone(x, y, z, 82, 810, 48, 10, 22, 16)
        v[:, 0] -= np.sign(x) * 3.8 * ear_back    # tuck posterior fin closer to skull (kills deep back shadow)
        v[:, 2] += 3.2 * ear_helix                # turn helix gently toward light & camera
        # Gently taper lower neck/trapezius base into a clean 48mm anatomical column
        # so the neck seats 100% INSIDE the shirt collar (zero floating dark rim)
        low = _smooth((712.0 - y) / 38.0) * _smooth((108.0 - z) / 28.0)
        v[:, 1] -= 22.0 * low
        v[:, 0] = v[:, 0] * (1.0 - low) + np.clip(x, -48.0, 48.0) * low
        v[:, 2] = v[:, 2] * (1.0 - low) + np.clip(z, -14.0, 78.0) * low
        scalp_tuck = _smooth((y - 842.0) / 30.0) + _smooth((20.0 - z) / 38.0) * _smooth((y - 758.0) / 28.0)
        scalp_tuck = np.clip(scalp_tuck, 0.0, 1.0)
        ctr_s = np.array([0.0, 830.0, 42.0])
        v -= (v - ctr_s) * (0.075 * scalp_tuck)[:, None]
        scale = np.array([0.985, 0.985, 0.985])
    else:
        # Celery (~45yo): slightly broader brow & squarer jaw, deeper neck/cheek structure
        v[:, 0] *= 1.035  # broader build matching broader shoulders
        v[:, 0] *= 1.0 + 0.095 * _zone(x, y, z, 46, 748, 102, 28, 34, 52)  # squarer jaw
        v[:, 2] += (
            4.6 * _zone(x, y, z, 41, 795, 136, 26, 17, 27)   # stronger zygomatic arch
            - 4.2 * _zone(x, y, z, 49, 770, 120, 15, 19, 26) # weathered cheek hollow
            + 3.6 * _zone(x, y, z, 0, 726, 150, 32, 18, 22)  # stronger chin
            + 3.1 * _zone(x, y, z, 26, 836, 150, 28, 9, 17)  # prominent brow ridge
            - 2.2 * _zone(x, y, z, 63, 828, 115, 16, 25, 22) # deeper temple hollow
        )
        # Nasolabial fold & brow concentration crease
        smile = _line(np.abs(x) - 18.0 + 0.48 * (y - 771.0), 3.4) * _zone(x, y, z, 22, 765, 148, 15, 16, 22)
        v[:, 2] -= 2.0 * smile + 1.2 * _zone(x, y, z, 6, 840, 151, 3.5, 11, 10)
        # Natural anatomical ear pinna
        ear_back = _zone(x, y, z, 79, 804, 38, 16, 26, 18)
        ear_helix = _zone(x, y, z, 83, 810, 48, 10, 22, 16)
        v[:, 0] -= np.sign(x) * 4.5 * ear_back
        v[:, 2] += 3.6 * ear_helix
        low = _smooth((714.0 - y) / 38.0) * _smooth((108.0 - z) / 28.0)
        v[:, 1] -= 24.0 * low
        v[:, 0] = v[:, 0] * (1.0 - low) + np.clip(x, -49.0, 49.0) * low
        v[:, 2] = v[:, 2] * (1.0 - low) + np.clip(z, -14.0, 78.0) * low
        scalp_tuck = _smooth((y - 842.0) / 30.0) + _smooth((20.0 - z) / 38.0) * _smooth((y - 758.0) / 28.0)
        scalp_tuck = np.clip(scalp_tuck, 0.0, 1.0)
        ctr_s = np.array([0.0, 830.0, 42.0])
        v -= (v - ctr_s) * (0.085 * scalp_tuck)[:, None]
        scale = np.array([0.965, 0.965, 0.965])

    return v, scale


def _complexion(v, j):
    """Weathered outdoor sun-tanned complexion calibrated directly to CREW_Burnish / CREW_Sun
    (kills bright orange-peach plastic mannequin skin — blends seamlessly with arms & hair!)."""
    x, y, z = v.T
    # Calibrated linear RGB matching CREW_Burnish (#AE806B ~ 0.42, 0.21, 0.14 before wear/freckle)
    # darkened slightly for deep sun-tanned neck/nape realism under AgX + crown key light
    base = np.array([0.245, 0.122, 0.080]) if j == 0 else np.array([0.240, 0.118, 0.074])
    col = np.tile(base, (len(v), 1))

    nape_tan = _smooth((758.0 - y) / 48.0) * _smooth((60.0 - z) / 55.0)
    concha = _zone(x, y, z, 73, 806, 57, 10, 11, 12)
    behind_ear = _zone(x, y, z, 69, 802, 26, 14, 24, 18)
    temple_cool = _zone(x, y, z, 62, 830, 112, 18, 26, 22)
    cheek_flush = _zone(x, y, z, 42, 796, 140, 24, 18, 25) + _zone(x, y, z, 0, 779, 171, 19, 12, 19)
    orbit = _zone(x, y, z, 31, 821, 144, 21, 13, 22)
    brow = _zone(x, y, z, 29, 837, 144, 23, 4.0, 28)
    lip = _zone(x, y, z, 0, 752, 159, 25, 7, 9)
    under_jaw = _smooth((732.0 - y) / 28.0) * _smooth((z - 65.0) / 45.0)

    ear_mask = np.clip(
        _smooth((np.abs(x) - 63.0) / 10.0)
        * _smooth((y - 762.0) / 14.0) * _smooth((845.0 - y) / 14.0)
        * _smooth((z - 12.0) / 14.0) * _smooth((90.0 - z) / 16.0),
        0.0, 1.0,
    )
    col -= np.outer(nape_tan * (1.0 - 0.5 * ear_mask), [0.024, 0.015, 0.010])
    col += np.outer(ear_mask, [0.042, 0.024, 0.015])  # subtle natural warm sunlit pinna/helix
    col -= np.outer(concha, [0.065, 0.040, 0.028])
    col -= np.outer(behind_ear, [0.032, 0.020, 0.013])
    col -= np.outer(temple_cool * (1.0 - ear_mask), [0.018, 0.008, 0.004])
    col += np.outer(cheek_flush, [0.032, 0.004, 0.002])
    col -= np.outer(orbit, [0.065, 0.036, 0.022])
    col -= np.outer(brow, [0.058, 0.034, 0.022])
    col -= np.outer(lip, [0.008, 0.036, 0.022])
    col -= np.outer(under_jaw, [0.045, 0.028, 0.018])
    # Gentle scalp AO under hair (keep nape & behind-ear warm sunlit skin, zero dark ring)
    scalp_shade = (_smooth((y - 842.0) / 36.0) + _smooth((24.0 - z) / 46.0) * _smooth((y - 758.0) / 34.0)) * (1.0 - 0.80 * ear_mask)
    scalp_shade = np.clip(scalp_shade, 0.0, 1.0)
    col *= (1.0 - 0.24 * scalp_shade)[:, None]

    # Beard/jawline/sideburn stubble mask
    stubble = (np.clip((782.0 - y + 0.14 * np.abs(x)) / 36.0, 0.0, 1.0)
               * np.clip((z - 52.0) / 36.0, 0.0, 1.0)
               * np.clip((y - 692.0) / 28.0, 0.0, 1.0))
    stubble += 0.72 * _zone(x, y, z, 64, 796, 86, 15, 28, 16)
    stubble = np.clip(stubble * (1.0 - 1.4 * lip) * (1.0 - ear_mask), 0.0, 1.0)
    col -= np.outer(stubble, [0.045, 0.024, 0.015] if j == 1 else [0.034, 0.018, 0.012])

    oil = np.clip(
        _zone(x, y, z, 0, 814, 160, 18, 42, 22)
        + _zone(x, y, z, 0, 850, 140, 36, 18, 24),
        0.0, 1.0,
    )
    return np.maximum(0.008, col), stubble, oil, ear_mask


def _mh_to_crown_local(pts_mm, scale):
    """Map MakeHuman mm coords (X=L/R, Y=up, Z=anterior) -> CREW_Crown local metres
    (+X cranial shifted +10mm so anatomical MakeHuman ears align cleanly with the ear cutout).
    """
    p = (pts_mm - np.array([0.0, 820.0, 32.0])) * scale * 0.001
    return np.stack([p[:, 1], p[:, 0], -p[:, 2]], axis=-1)


def _skin_head_frame(pts_mm, scale, j, f):
    """Transform MakeHuman head+neck vertices into apron space at frame f.
    Upper head follows head_frame(f) rigidly; lower neck blends smoothly into
    the animated thoracic neck_base(f) / chest_frame(f) so collar stays sealed!
    """
    p = K.pose(j, f)
    local_head = _mh_to_crown_local(pts_mm, scale)
    world_head = p['head'][None, :] + local_head @ p['head_frame'].T

    # Smooth cervical blend weight: 0 above y=748mm (jaw/occiput rigid with skull),
    # ramps smoothly to 1.00 at neck base (y<=662mm) anchored 100% INSIDE the shirt collar
    y = pts_mm[:, 1]
    w = _smooth((748.0 - y) / 86.0)
    if np.any(w > 0.0):
        # True MakeHuman neck center is (x=0, z=32mm), matching _mh_to_crown_local exactly
        mh_x = pts_mm[:, 0] * scale[0] * 0.001
        mh_z = (pts_mm[:, 2] - 32.0) * scale[2] * 0.001
        neck_along = (y - 680.0) * 0.001
        local_chest = np.stack([neck_along, mh_x * 0.90, -mh_z * 0.88 - 0.008], axis=-1)
        world_chest = p['neck_base'][None, :] + local_chest @ p['chest_frame'].T
        return world_head * (1.0 - w[:, None]) + world_chest * w[:, None]
    return world_head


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


def _build_eyes_and_brows(v_mh, scale, surface, hair_mats, j, member):
    """Recessed anatomical eyeballs + sculpted brow ridges (read cleanly in 3/4 profile)."""
    white = _simple_mat(f'CREW_Rig_Sclera_{member}', (0.24, 0.21, 0.19), 0.22)
    iris = _simple_mat(f'CREW_Rig_Iris_{member}', (0.042, 0.022, 0.011) if j == 0 else (0.045, 0.052, 0.048), 0.12)
    pupil = _simple_mat(f'CREW_Rig_Pupil_{member}', (0.004, 0.003, 0.003), 0.08)

    eye_verts, eye_faces, eye_slots = [], [], []
    a_g, t_g = np.meshgrid(np.linspace(0.01, pi - 0.01, 20), np.arange(20) * pi / 10.0, indexing='ij')
    a_f, t_f = a_g.ravel(), t_g.ravel()
    gaze = np.array([0.0, -0.14, 0.99])
    gaze /= np.linalg.norm(gaze)
    gx = np.cross([0.0, 1.0, 0.0], gaze)
    gx /= np.linalg.norm(gx)
    gy = np.cross(gaze, gx)

    for side in (-1.0, 1.0):
        centre = np.array([30.2 * side, 820.2, 131.5])
        d = np.outer(np.cos(t_f), gx) + np.outer(np.sin(t_f), gy)
        nrm = d * np.sin(a_f)[:, None] + np.outer(np.cos(a_f), gaze)
        pts = centre + nrm * 13.8
        base_idx = len(eye_verts)
        eye_verts.extend(pts.tolist())
        for i in range(1, 20):
            for k in range(20):
                idx = base_idx + i * 20 + k
                nxt = idx + 1 if k < 19 else idx - 19
                eye_faces.append((idx - 20, idx, nxt, nxt - 20))
                eye_slots.append(2 if i <= 2 else (1 if i <= 5 else 0))

    eye_mh = np.array(eye_verts, dtype=float)
    eye_local = _mh_to_crown_local(eye_mh, scale)
    me = bpy.data.meshes.new(f'CREW_Rig_Eyes_{member}')
    me.from_pydata(_skin_head_frame(eye_mh, scale, j, FRAMES[0]).tolist(), [], eye_faces)
    for m in (white, iris, pupil):
        me.materials.append(m)
    me.polygons.foreach_set('material_index', np.asarray(eye_slots, dtype='i'))
    me.polygons.foreach_set('use_smooth', np.ones(len(eye_faces), dtype=bool))
    me.update()
    ob = bpy.data.objects.new(me.name, me)
    _link_obj(ob, member)
    _bake_abs_keys(ob, lambda f: K.pose(j, f)['head'][None, :] + eye_local @ K.pose(j, f)['head_frame'].T)

    # Eyebrows (visible along the 3/4 brow silhouette)
    rng = np.random.default_rng(7100 + j * 97)
    bp, bf, bt = [], [], []
    for side in (-1.0, 1.0):
        for _ in range(110):
            u = rng.uniform(0.0, 0.98)
            length = rng.uniform(0.10, 0.22)
            root = rng.normal(-0.8, 1.3) * (0.45 + 0.6 * sin(pi * u))
            rise = rng.uniform(2.2, 4.6) * (1.0 - 1.2 * u)
            width = rng.uniform(0.24, 0.44)
            tone = int(rng.choice(3, p=[0.45, 0.45, 0.10] if j == 0 else [0.35, 0.45, 0.20]))
            for k in range(5):
                t = k / 4.0
                s = u + length * t * (0.45 + 0.55 * u)
                bx = side * (10.5 + 41.5 * s)
                by = 833.8 + 5.6 * sin(3.05 * s) - 1.8 * s + root + rise * t
                hit = surface.ray_cast((bx, by, 210.0), (0.0, 0.0, -1.0))[0]
                if hit is None:
                    break
                rad = width * (1.0 - 0.88 * t * t)
                idx = len(bp)
                for b in range(3):
                    ang = 2.0 * pi * b / 3.0
                    bp.append((bx, by + rad * cos(ang), hit.z + 0.35 + 0.65 * sin(t * 2.6) + rad * sin(ang)))
                if k:
                    for b in range(3):
                        nxt = idx + (b + 1) % 3
                        bf.append((idx + b - 3, nxt - 3, nxt, idx + b))
                        bt.append(tone)
    if bp:
        brow_mh = np.array(bp, dtype=float)
        brow_local = _mh_to_crown_local(brow_mh, scale)
        me_b = bpy.data.meshes.new(f'CREW_Rig_Brows_{member}')
        me_b.from_pydata((K.pose(j, FRAMES[0])['head'][None, :] + brow_local @ K.pose(j, FRAMES[0])['head_frame'].T).tolist(), [], bf)
        for m in hair_mats:
            me_b.materials.append(m)
        me_b.polygons.foreach_set('material_index', np.asarray(bt, dtype='i'))
        me_b.polygons.foreach_set('use_smooth', np.ones(len(bf), dtype=bool))
        me_b.update()
        ob_b = bpy.data.objects.new(me_b.name, me_b)
        _link_obj(ob_b, member)
        _bake_abs_keys(ob_b, lambda f: K.pose(j, f)['head'][None, :] + brow_local @ K.pose(j, f)['head_frame'].T)


def _build_hair(v_mh, scale, surface, hair_mats, j, member):
    """Multi-layered tapered organic hair + recessed under-scalp cap + wind response.

    - Chalk (j=0): fuller 1973 dark-chestnut hair, natural side-part sweep, feathered
      nape taper & soft sideburns (NO blunt nape cutoff, NO orange tube spikes!).
    - Celery (j=1): shorter neat salt-and-pepper / dark-ash cut, feathered temple
      hairline with silvered strands above the ear (NO hard horizontal edge!).
    """
    centre = Vector((0.0, 830.0, 48.0))

    def comb(a, t, extra=0.0):
        # a = azimuth around Y-up axis: a=0 is anterior (+Z), a=pi is occiput (-Z),
        # a=+/-pi/2 are temples/ears (+/-X)
        theta = abs((a + pi) % (2.0 * pi) - pi)
        if j == 0:
            # Chalk: fuller 1973 tousled hair reaching lower down the nape & gently over ears
            end = float(np.interp(
                theta,
                [0.0, 0.36, 0.62, 0.84, 1.02, 1.15, 1.26, 1.48, 1.82, 2.20, pi],
                [1.02, 1.00, 1.08, 1.22, 1.50, 1.84, 1.78, 1.56, 1.80, 2.24, 2.60],
            ))
            vol_base = 16.5
            part_pos = 0.34
        else:
            # Celery: fuller 1973 weathered salt-and-pepper windswept cut (NO tight military crop)
            end = float(np.interp(
                theta,
                [0.0, 0.36, 0.62, 0.84, 1.02, 1.15, 1.26, 1.48, 1.82, 2.20, pi],
                [0.95, 0.94, 1.02, 1.15, 1.42, 1.70, 1.62, 1.46, 1.68, 2.08, 2.40],
            ))
            vol_base = 12.2
            part_pos = -0.34

        b = t * (end + 0.028 * sin(5.0 * a + j) + 0.014 * cos(17.0 * a))
        r = Vector((sin(a) * sin(b), cos(b), cos(a) * sin(b)))
        hit = surface.ray_cast(centre, r)
        dist = hit[3]
        if dist is None or dist > 142.0:
            dist = 92.0
        # Keep hair cap tucked neatly around temporal bone (clear of protruding ear pinna)
        if 1.02 < theta < 2.12:
            dist = min(dist, 78.0 + 44.0 * (r.y * r.y + r.z * r.z))
        part = exp(-((r.x - part_pos - 0.08 * r.z) / 0.055) ** 2)
        volume = (vol_base + 5.2 * max(0.0, r.y) + 2.4 * sin(5.0 * a + b) * sin(b) - 3.6 * part) * (1.0 - t ** 4.5)
        wave = (0.9 * sin(19.0 * a + b) + 0.45 * cos(37.0 * a - 3.0 * b)) * sin(b)
        # Tuck edge gently down onto skin at t->1 so no floating shelf
        tuck = -3.8 * (t ** 10)
        return centre + r * (dist + volume + wave + extra + tuck), r

    # 1. Sculpted fluted under-mass (with real spiral comb troughs, irregular feathered nape,
    #    and deep side part — tucked -4.5mm beneath the fine strand canopy so it anchors root
    #    shadow without EVER forming a smooth bowl/helmet silhouette)
    cap_pts, cap_faces = [], []
    nu, na = 28, 84
    for i in range(nu):
        t_val = 0.005 + 0.86 * i / (nu - 1)
        for k in range(na):
            idx = len(cap_pts)
            a_c = k * 2.0 * pi / na
            flute = (3.4 * sin(11.0 * a_c + 4.0 * t_val + j)
                     + 2.0 * cos(23.0 * a_c - 6.0 * t_val)
                     - 4.5 * exp(-((sin(a_c - (0.34 if j == 0 else -0.34))) / 0.11) ** 2) * (1.0 - t_val))
            pt, _ = comb(a_c, t_val, extra=-5.5 + flute * (1.0 - t_val ** 3))
            cap_pts.append((pt.x, pt.y, pt.z))
            if i:
                nxt = idx + 1 if k < na - 1 else idx + 1 - na
                cap_faces.append((idx - na, idx, nxt, nxt - na))
    cap_faces.append(tuple(range(na)))

    cap_mh = np.array(cap_pts, dtype=float)
    cap_local = _mh_to_crown_local(cap_mh, scale)
    me_c = bpy.data.meshes.new(f'CREW_Rig_HairCap_{member}')
    me_c.from_pydata((K.pose(j, FRAMES[0])['head'][None, :] + cap_local @ K.pose(j, FRAMES[0])['head_frame'].T).tolist(), [], cap_faces)
    me_c.materials.append(hair_mats[0])
    me_c.polygons.foreach_set('use_smooth', np.ones(len(cap_faces), dtype=bool))
    me_c.update()
    ob_c = bpy.data.objects.new(me_c.name, me_c)
    _link_obj(ob_c, member)
    _bake_abs_keys(ob_c, lambda f: K.pose(j, f)['head'][None, :] + cap_local @ K.pose(j, f)['head_frame'].T)

    # 2. COHERENT DIRECTIONAL FINE TAPERED LOCKS + WINDSWEPT SILHOUETTE FLYAWAYS
    #    Grows smoothly from a real occipital whorl & side part in coherent swept locks
    #    (0.58-1.30mm radius tapering to 0.10mm sharp tips -> crisp individual hair flow at 4K!),
    #    plus broken silhouette outer wisps & 6 wind-lifted cowlick locks (+14..30mm past edge)
    rng = np.random.default_rng(5120 + j * 311)
    n_locks = 360 if j == 0 else 320
    per_lock = 6 if j == 0 else 6
    n_edge = 560 if j == 0 else 500
    n_fly = 440 if j == 0 else 380
    n_seg = 9

    p_list, f_list, s_list = [], [], []
    wind_w_list = []
    phase_list = []

    def flow_sweep(a0, t):
        # Coherent spiral comb field radiating from crown whorl & parting naturally to both sides
        part = 0.34 if j == 0 else -0.34
        side = 1.0 if sin(a0 - part) >= 0.0 else -1.0
        curl = (0.48 if j == 0 else -0.44) * (1.0 - 0.55 * t)
        return (0.28 * side + curl) * t

    def add_strand(a0, start, end, width, extra_sweep, arc, tip_kick, wave_amp, wave_ph, tone, wind_amp, is_edge=False):
        ph = rng.uniform(0.0, 2.0 * pi)
        for k in range(n_seg):
            t = k / (n_seg - 1)
            u = start + (end - start) * t
            a_cur = a0 + flow_sweep(a0, t) + extra_sweep * t + wave_amp * sin(pi * 1.6 * t + wave_ph) * (t ** 1.1)
            lift = (arc * (sin(pi * (t ** 0.78)) ** 0.90) - 1.8
                    + tip_kick * (t ** 2.15))
            mid, normal = comb(a_cur, min(1.24, u), extra=lift)
            side = normal.cross(Vector((0.0, 1.0, 0.0)))
            if side.length < 1e-5:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            # Fine tapered 3D hair strand (sharp needle tips -> crisp 4K breakup, zero fat sausages)
            rad = width * (0.22 + 0.78 * (sin(pi * (0.08 + 0.88 * t)) ** 0.72)) * (1.0 - 0.88 * (t ** 2.4))
            base_k = len(p_list)
            for b in range(3):
                ang = 2.0 * pi * b / 3.0
                off = rad * (cos(ang) * side + 0.55 * sin(ang) * normal)
                pt = mid + off
                p_list.append((pt.x, pt.y, pt.z))
                wind_w_list.append(wind_amp * (t ** 2.2))
                phase_list.append(ph)
            if k:
                for b in range(3):
                    nxt = base_k + (b + 1) % 3
                    f_list.append((base_k + b - 3, base_k + b, nxt, nxt - 3))
                    s_list.append(tone)

    # (a) Coherent swept layered locks (~2,000+ fine tapered strands flowing naturally from whorl/part)
    for _ in range(n_locks):
        ca = rng.uniform(-pi, pi)
        c_start = rng.uniform(0.03, 0.58)
        c_span = rng.uniform(0.42, 0.74) if j == 0 else rng.uniform(0.36, 0.66)
        c_end = min(1.18 if j == 0 else 1.14, c_start + c_span)
        c_sw = rng.normal(0.0, 0.14)
        c_arc = rng.uniform(5.5, 13.5) if j == 0 else rng.uniform(4.5, 11.5)
        c_kick = rng.uniform(2.5, 9.5) if j == 0 else rng.uniform(2.5, 8.5)
        c_wave = rng.uniform(0.03, 0.09)
        c_wph = rng.uniform(0.0, 2.0 * pi)
        theta = abs((ca + pi) % (2.0 * pi) - pi)

        for _ in range(per_lock):
            a_s = ca + rng.normal(0.0, 0.042)
            st_s = max(0.02, c_start + rng.normal(0.0, 0.035))
            en_s = min(1.20 if j == 0 else 1.16, c_end + rng.normal(0.0, 0.045))
            w_s = rng.uniform(0.68, 1.32) if j == 0 else rng.uniform(0.62, 1.24)
            if j == 0:
                tone = int(rng.choice([0, 1, 2], p=[0.30, 0.42, 0.28]))
            else:
                if 0.72 < theta < 2.15 and st_s > 0.26:
                    tone = int(rng.choice([0, 1, 2], p=[0.18, 0.40, 0.42]))
                else:
                    tone = int(rng.choice([0, 1, 2], p=[0.30, 0.44, 0.26]))
            add_strand(a_s, st_s, en_s, w_s, c_sw + rng.normal(0.0, 0.09), c_arc + rng.normal(0.0, 2.5),
                       c_kick + rng.uniform(0.0, 4.0), c_wave, c_wph + rng.normal(0.0, 0.5),
                       tone, rng.uniform(0.6, 1.4) * (1.0 if j == 0 else 0.85))

    # (b) Long wispy silhouette-breaking outer locks & wind-lifted cowlicks (+14..30mm past edge)
    for idx_f in range(n_fly):
        a = rng.uniform(-pi, pi)
        st = rng.uniform(0.08, 0.72)
        en = min(1.22, st + rng.uniform(0.36, 0.68))
        is_cowlick = idx_f < 48
        w = rng.uniform(0.85, 1.45) if is_cowlick else rng.uniform(0.55, 1.15)
        sw = rng.normal(0.0, 0.26)
        arc = rng.uniform(11.0, 21.0) if is_cowlick else rng.uniform(7.5, 16.5)
        kick = rng.uniform(14.0, 28.0) if is_cowlick else rng.uniform(8.0, 19.0)
        tone = int(rng.choice(3, p=[0.22, 0.42, 0.36]))
        add_strand(a, st, en, w, sw, arc, kick, rng.uniform(0.04, 0.12), rng.uniform(0.0, 6.28),
                   tone, rng.uniform(1.4, 2.6) * (1.0 if j == 0 else 0.95))

    # (c) Irregular feathered nape, temple & ear-grazing wisps (completely breaks bowl hairline)
    for idx_e in range(n_edge):
        if idx_e < int(n_edge * 0.56):
            a = rng.choice([-1.0, 1.0]) * rng.uniform(1.45, pi)
            st = rng.uniform(0.54, 0.88)
            en = rng.uniform(0.96, 1.24 if j == 0 else 1.18)
            sw = rng.uniform(-0.22, 0.22)
        else:
            a = rng.choice([-1.0, 1.0]) * rng.uniform(0.75, 1.50)
            st = rng.uniform(0.52, 0.88)
            en = rng.uniform(0.96, 1.20 if j == 0 else 1.15)
            sw = rng.uniform(-0.20, 0.20)
        w = rng.uniform(0.55, 1.18)
        arc = rng.uniform(2.0, 7.0)
        kick = rng.uniform(3.0, 11.0)
        tone = int(rng.choice(3, p=[0.28, 0.44, 0.28] if j == 0 else [0.22, 0.40, 0.38]))
        add_strand(a, st, en, w, sw, arc, kick, rng.uniform(0.03, 0.08), rng.uniform(0.0, 6.28),
                   tone, rng.uniform(0.55, 1.35) * (1.0 if j == 0 else 0.80), is_edge=True)

    strands_mh = np.array(p_list, dtype=float)
    strands_local = _mh_to_crown_local(strands_mh, scale)
    wind_w = np.array(wind_w_list, dtype=float)[:, None]
    phases = np.array(phase_list, dtype=float)[:, None]

    # Precompute gentle wind displacement direction (aft along fuselage + slight flutter)
    def strands_at(f):
        p = K.pose(j, f)
        g = K.gust(f, j)
        # Subtle realistic breeze (max ~5-8 mm at loose tips — consistent with shirt)
        flutter = (0.0055 * g + 0.0022 * np.sin(0.38 * f + phases)) * wind_w
        lat = (0.0016 * np.cos(0.31 * f + phases * 1.3)) * wind_w
        world = p['head'][None, :] + strands_local @ p['head_frame'].T
        world[:, 0:1] += flutter
        world[:, 1:2] += lat
        world[:, 2:3] += 0.35 * flutter
        return world

    me_s = bpy.data.meshes.new(f'CREW_Rig_HairStrands_{member}')
    me_s.from_pydata(strands_at(FRAMES[0]).tolist(), [], f_list)
    for m in hair_mats:
        me_s.materials.append(m)
    me_s.polygons.foreach_set('material_index', np.asarray(s_list, dtype='i'))
    me_s.polygons.foreach_set('use_smooth', np.ones(len(f_list), dtype=bool))
    me_s.update()
    ob_s = bpy.data.objects.new(me_s.name, me_s)
    _link_obj(ob_s, member)
    _bake_abs_keys(ob_s, strands_at)


def apply():
    """Replace both cleaners' faceless heads with sculpted MakeHuman heads + layered hair."""
    _hide_head_proxies()
    with np.load(NPZ_PATH) as data:
        v_raw = data['vertices'].astype(float) / 100.0  # mm
        faces = data['quads'].tolist()

    for j, member in ((0, 'Chalk'), (1, 'Celery')):
        v_mh, scale = _sculpt_head(v_raw, j)
        col, stubble, oil, ear_mask = _complexion(v_mh, j)
        surface = BVHTree.FromPolygons(v_mh, faces)

        skin_mat = _skin_material(
            f'CREW_Rig_Skin_{member}',
            (0.245, 0.122, 0.080) if j == 0 else (0.220, 0.108, 0.068),
            roughness=0.58 if j == 0 else 0.59,
            stubble_dark=0.30 if j == 0 else 0.40,
        )
        hair_mats = _hair_materials(j)

        me = bpy.data.meshes.new(f'CREW_Rig_Head_{member}')
        me.from_pydata(_skin_head_frame(v_mh, scale, j, FRAMES[0]).tolist(), [], faces)
        me.materials.append(skin_mat)
        me.polygons.foreach_set('use_smooth', np.ones(len(faces), dtype=bool))

        # Store rest coords (mm) and vertex shading attributes
        a_rest = me.attributes.new('Rig_Rest', 'FLOAT_VECTOR', 'POINT')
        a_rest.data.foreach_set('vector', v_mh.astype('f').ravel())
        a_col = me.color_attributes.new('Complexion', 'FLOAT_COLOR', 'POINT')
        a_col.data.foreach_set('color', np.c_[col, np.ones(len(col))].astype('f').ravel())
        a_st = me.attributes.new('Whiskers', 'FLOAT', 'POINT')
        a_st.data.foreach_set('value', stubble.astype('f'))
        a_oil = me.attributes.new('SurfaceOil', 'FLOAT', 'POINT')
        a_oil.data.foreach_set('value', oil.astype('f'))
        a_ear = me.attributes.new('EarMask', 'FLOAT', 'POINT')
        a_ear.data.foreach_set('value', ear_mask.astype('f'))
        me.update()

        ob = bpy.data.objects.new(me.name, me)
        _link_obj(ob, member)
        sub = ob.modifiers.new('SmoothHead', 'SUBSURF')
        sub.levels = sub.render_levels = 1
        _bake_abs_keys(ob, lambda f, vm=v_mh, sc=scale, jj=j: _skin_head_frame(vm, sc, jj, f))

        _build_eyes_and_brows(v_mh, scale, surface, hair_mats, j, member)
        # Attach the nape, fringe, whorl and temples to the animated crown.
