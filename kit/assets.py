import json
import math
import os

import bpy

ROOT = os.environ.get('C2V_ASSETS') or os.path.join(os.path.dirname(__file__), '..', 'assets')
PREFIX = 'ASSET_'
_cache = {}
# sets with a regular pattern: bending the coordinates would bend the joints, so it is off unless asked for
_REGULAR = ('brick', 'tiles', 'wood', 'paving', 'roofing', 'fence', 'space craft', 'paper')


# ---------------------------------------------------------------- the index
def index():
    """The library's index.json as a dict (read once)."""
    if 'index' not in _cache:
        p = os.path.join(ROOT, 'index.json')
        if not os.path.exists(p):
            raise FileNotFoundError('no asset library at %s (index.json is missing)' % ROOT)
        with open(p) as f:
            _cache['index'] = json.load(f)
        _cache['by_id'] = {it['id']: it for it in _cache['index']['items']}
    return _cache['index']


def info(name):
    """The record of one item: id, kind ('hdri', 'pbr', 'space'), group, tags, files, resolution, size_m, desc."""
    index()
    if name not in _cache['by_id']:
        near = [i for i in _cache['by_id'] if name.lower() in i.lower()][:8]
        raise KeyError('no item %r in the library%s' % (name, '; did you mean: ' + ', '.join(near) if near else ''))
    return _cache['by_id'][name]


def names(kind=None):
    """All item ids, or those of one kind ('hdri', 'pbr', 'space'), in the order of the contact sheets."""
    return [it['id'] for it in index()['items'] if kind in (None, it['kind'])]


def find(kind, *tags):
    """Ids of the items of this kind (None: any) whose id, group, tags or description contain every given word."""
    out = []
    for it in index()['items']:
        if kind not in (None, it['kind']):
            continue
        text = ' '.join([it['id'], it.get('group', ''), it.get('desc', '')] + list(it.get('tags', []))).lower()
        if all(str(t).lower() in text for t in tags):
            out.append(it['id'])
    return out


def path(name, key=None):
    """Absolute path of a file of an item: key is one of its `files` keys ('color', 'rough', 'hdri', ...); without a
    key, the first file. A relative path such as 'space/earth_day_8k.jpg' is also accepted."""
    if '/' in name:
        return os.path.join(ROOT, name)
    files = info(name)['files']
    if key is None:
        key = sorted(files)[0] if 'color' not in files else 'color'
    if key not in files:
        raise KeyError('%s has no %r file; it has %s' % (name, key, sorted(files)))
    return os.path.join(ROOT, files[key])


def image(p, colorspace='sRGB'):
    """Load a picture (once per file) and set its colour space: 'sRGB' for colour pictures, 'Non-Color' for data
    (roughness, normal, height, masks), 'Linear Rec.709' for HDR pictures. p: absolute, or relative to assets."""
    if not os.path.isabs(p):
        p = os.path.join(ROOT, p)
    if not os.path.exists(p):
        raise FileNotFoundError(p)
    img = bpy.data.images.load(p, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except TypeError:
        img.colorspace_settings.name = 'Non-Color' if colorspace != 'sRGB' else 'sRGB'
    return img


# ---------------------------------------------------------------- node helpers
def _new(nt, kind, name, x=0.0, y=0.0):
    n = nt.nodes.new(kind)
    n.name = n.label = PREFIX + name
    n.location = (x, y)
    return n


def _math(nt, op, a, b=None, name='m', x=0.0, y=0.0, clamp=False, c=None):
    n = _new(nt, 'ShaderNodeMath', name, x, y)
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _vmath(nt, op, a, b=None, name='v', x=0.0, y=0.0):
    n = _new(nt, 'ShaderNodeVectorMath', name, x, y)
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (tuple, list)):
            n.inputs[i].default_value = tuple(v)
        elif isinstance(v, (int, float)):
            n.inputs[i].default_value = (v, v, v)
        else:
            nt.links.new(v, n.inputs[i])
    return n


def _mix(nt, blend, fac, a, b, name='mix', x=0.0, y=0.0):
    """A colour mix node; a and b are sockets or colours. Returns the result socket."""
    n = _new(nt, 'ShaderNodeMix', name, x, y)
    n.data_type = 'RGBA'
    n.blend_type = blend
    n.clamp_result = False
    n.clamp_factor = True
    if isinstance(fac, (int, float)):
        n.inputs[0].default_value = float(fac)
    else:
        nt.links.new(fac, n.inputs[0])
    for sock, v in ((n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, (tuple, list)):
            sock.default_value = tuple(v) + (1.0,) * (4 - len(v))
        else:
            nt.links.new(v, sock)
    return n.outputs[2]


def _noise(nt, vec, scale, detail=2.0, name='noise', x=0.0, y=0.0, rough=0.5):
    n = _new(nt, 'ShaderNodeTexNoise', name, x, y)
    n.noise_dimensions = '3D'
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    nt.links.new(vec, n.inputs['Vector'])
    return n


def _metric_object_coords(nt, x=-1700.0, y=0.0):
    """Object coordinates in metres: the object's own axes, each multiplied by the object's scale along it. A unit
    cube scaled to a wall of 4 x 0.2 x 3 m then carries square, unstretched texture on every face, however the
    object is rotated."""
    tc = _new(nt, 'ShaderNodeTexCoord', 'coords', x, y)
    sep = _new(nt, 'ShaderNodeSeparateXYZ', 'coords_sep', x + 200, y)
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    comb = _new(nt, 'ShaderNodeCombineXYZ', 'coords_metric', x + 800, y)
    for i, axis in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1))):
        vt = _new(nt, 'ShaderNodeVectorTransform', 'axis%d' % i, x + 200, y - 180 * (i + 1))
        vt.vector_type = 'VECTOR'
        vt.convert_from, vt.convert_to = 'OBJECT', 'WORLD'
        vt.inputs[0].default_value = axis
        ln = _vmath(nt, 'LENGTH', vt.outputs[0], name='axis%d_len' % i, x=x + 400, y=y - 180 * (i + 1))
        nt.links.new(_math(nt, 'MULTIPLY', sep.outputs[i], ln.outputs['Value'], 'coord%d' % i, x + 600, y - 180 * (i + 1)), comb.inputs[i])
    return comb.outputs[0]


# ---------------------------------------------------------------- photographed surfaces
def pbr(name, set_name, scale_m=None, mapping='box', displacement='bump', seed=0, rotation_deg=0.0, axis='z', blend=0.2,
        break_tiling=None, variation=0.10, per_object=True, relief_mm=None, bump_strength=1.0, ao=0.7,
        tint=(1.0, 1.0, 1.0), value=1.0, saturation=1.0, rough_scale=1.0, rough_add=0.0, metallic=None,
        emission_strength=1.0, repeat=1.0):
    """A material made from a texture set of the library; returns it. Needs no UV map.

    name          name of the new material (start it with your package id).
    set_name      a 'pbr' item (see names('pbr'), find('pbr', 'rust'), the contact sheets).
    scale_m       edge length in metres that one copy of the picture covers. Default: the real size of the photographed
                  patch where the source gave it (info(set)['size_m']), otherwise 1 m. Get this right first: a brick
                  must come out 20 to 25 cm long, a floor plank 10 to 20 cm wide. Check on a crop.
    mapping       'box': projected along the object's own three axes, in metres whatever the object's scale and
                  rotation (the default; sticks to the object when it moves); 'object': one flat projection along
                  the object's `axis` ('z' for floors and table tops, 'x' or 'y' for a wall that faces that way):
                  no seams, and the picture can be turned; 'uv': the active UV map, `repeat` copies across it.
    displacement  'bump': relief from the height map through a Bump node (cheap, right for nearly everything);
                  'true': the surface is really moved (the mesh must be fine enough: about one vertex per
                  relief_mm * 3; use it only for a surface the close shot grazes); 'none'.
    relief_mm     depth of the relief between the darkest and the brightest value of the height map, in millimetres.
                  Default: 8 mm per metre of scale_m. Mortar joints are 5 to 10 mm deep, wood grain 0.3, asphalt 3.
    break_tiling  0..1, how much the coordinates are bent by slow noise so that the repeat does not line up. Default
                  0.5 for irregular surfaces (concrete, ground, rust, plaster, rock), 0 for sets with straight joints
                  (bricks, tiles, planks, paving), where bending would show.
    variation     0..0.5, slow change of brightness and roughness over several copies of the picture: the main thing
                  that hides the repeat on large surfaces. 0.1 is quiet, 0.25 is clearly stained.
    per_object    every object that carries the material gets its own offset into the picture, so that forty crates
                  are not forty copies of one crate.
    seed          another number, another offset and another noise.
    rotation_deg  turns the picture about the projection axis (plank direction). Only with 'object' and 'uv': the
                  box projection cannot turn its three pictures, so for planks on a wall use mapping='object' with
                  the wall's axis and rotation_deg=90.
    blend         width of the soft seam between the three box projections (0 = hard).
    ao            0..1, how strongly the set's ambient-occlusion map darkens the colour (crevices).
    tint, value, saturation   change the colour without leaving the photograph: tint multiplies it.
    rough_scale, rough_add    roughness = map * rough_scale + rough_add (wet: 0.5 and 0; dusty: 1.0 and +0.15).
    metallic      None: the set's metal map if it has one, otherwise 0; or a number.

    Normal maps are used only with mapping='uv' (they need the UV map's tangents); with 'box' and 'object' the
    relief comes from the height map, which is right on every face.
    """
    it = info(set_name)
    if it['kind'] != 'pbr':
        raise ValueError('%s is a %s item, not a texture set' % (set_name, it['kind']))
    files = it['files']
    if scale_m is None:
        scale_m = it.get('size_m') or 1.0
    scale_m = max(1e-4, float(scale_m))
    if break_tiling is None:
        break_tiling = 0.0 if any(w in it.get('group', '') for w in _REGULAR) else 0.5
    if relief_mm is None:
        relief_mm = 8.0 * scale_m
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = _new(nt, 'ShaderNodeOutputMaterial', 'out', 600, 0)
    bsdf = _new(nt, 'ShaderNodeBsdfPrincipled', 'bsdf', 250, 0)
    nt.links.new(bsdf.outputs[0], out.inputs['Surface'])
    # ---- coordinates, in metres
    if mapping == 'uv':
        tc = _new(nt, 'ShaderNodeTexCoord', 'coords', -1700, 0)
        vec, unit = tc.outputs['UV'], 1.0 / max(1e-6, float(repeat))
    elif mapping in ('box', 'object'):
        vec, unit = _metric_object_coords(nt), scale_m
    else:
        raise ValueError("mapping must be 'box', 'object' or 'uv'")
    s = float(seed) * 7.31
    if seed and mapping != 'uv':
        vec = _vmath(nt, 'ADD', vec, ((s % 5.0) * unit, ((s * 1.7) % 5.0) * unit, ((s * 2.3) % 5.0) * unit), 'coords_seed', -1000, 200).outputs[0]
    slow = vec                                           # unbent coordinates, for the slow variation
    if per_object and mapping != 'uv':
        oi = _new(nt, 'ShaderNodeObjectInfo', 'object', -900, 420)
        off = _new(nt, 'ShaderNodeCombineXYZ', 'object_offset', -700, 420)
        for i, k in enumerate((37.0, 17.0, 29.0)):
            nt.links.new(_math(nt, 'MULTIPLY', oi.outputs['Random'], k * unit, 'object_off%d' % i, -820, 420 + 40 * i), off.inputs[i])
        vec = _vmath(nt, 'ADD', vec, off.outputs[0], 'coords_object', -560, 200).outputs[0]
        slow = vec
    if break_tiling > 0:
        nz = _noise(nt, vec, 0.55 / unit, detail=1.0, name='bend_noise', x=-560, y=-120)
        centred = _vmath(nt, 'SUBTRACT', nz.outputs[1], (0.5, 0.5, 0.5), 'bend_centre', -380, -120)
        bent = _vmath(nt, 'SCALE', centred.outputs[0], name='bend_amount', x=-240, y=-120)
        bent.inputs['Scale'].default_value = 0.35 * break_tiling * unit
        vec = _vmath(nt, 'ADD', vec, bent.outputs[0], 'coords_bent', -100, 100).outputs[0]
    if mapping == 'object':                              # one flat projection: (u, v) are the two axes across `axis`
        sep = _new(nt, 'ShaderNodeSeparateXYZ', 'flat_sep', -60, 250)
        nt.links.new(vec, sep.inputs[0])
        flat = _new(nt, 'ShaderNodeCombineXYZ', 'flat', 80, 250)
        u, v = {'z': (0, 1), 'x': (1, 2), 'y': (0, 2)}[str(axis).lower()]
        nt.links.new(sep.outputs[u], flat.inputs[0])
        nt.links.new(sep.outputs[v], flat.inputs[1])
        vec = flat.outputs[0]
    mp = _new(nt, 'ShaderNodeMapping', 'mapping', 200, 250)
    mp.vector_type = 'POINT'
    mp.inputs['Scale'].default_value = (1.0 / unit,) * 3
    if mapping != 'box':
        mp.inputs['Rotation'].default_value = (0.0, 0.0, math.radians(rotation_deg))
    if mapping == 'uv' and seed:
        mp.inputs['Location'].default_value = (s % 1.0, (s * 1.7) % 1.0, 0.0)
    nt.links.new(vec, mp.inputs['Vector'])

    def tex(key, colorspace, y):
        if key not in files:
            return None
        n = _new(nt, 'ShaderNodeTexImage', key, 300, y)
        n.image = image(files[key], colorspace)
        if mapping == 'box':
            n.projection, n.projection_blend = 'BOX', blend
        nt.links.new(mp.outputs[0], n.inputs['Vector'])
        return n
    col, rgh, hgt = tex('color', 'sRGB', 500), tex('rough', 'Non-Color', 200), tex('disp', 'Non-Color', -100)
    aom, met, opa, emi = tex('ao', 'Non-Color', -400), tex('metal', 'Non-Color', -700), tex('opacity', 'Non-Color', -1000), tex('emission', 'sRGB', -1300)
    # ---- slow variation over several copies
    var = None
    if variation > 0:
        vn = _noise(nt, slow, 0.23 / unit, detail=2.0, name='vary_noise', x=100, y=820)
        mr = _new(nt, 'ShaderNodeMapRange', 'vary_range', 300, 820)
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.25, 0.75
        mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = -1.0, 1.0
        nt.links.new(vn.outputs[0], mr.inputs['Value'])
        var = mr.outputs[0]
    # ---- colour
    c = col.outputs['Color'] if col else None
    if c is not None:
        if aom and ao > 0:
            c = _mix(nt, 'MULTIPLY', ao, c, aom.outputs['Color'], 'ao_mix', 620, 500)
        if tuple(tint) != (1.0, 1.0, 1.0):
            c = _mix(nt, 'MULTIPLY', 1.0, c, tuple(tint), 'tint', 780, 500)
        if value != 1.0 or saturation != 1.0 or var is not None:
            hsv = _new(nt, 'ShaderNodeHueSaturation', 'hsv', 940, 500)
            hsv.inputs['Saturation'].default_value = saturation
            hsv.inputs['Value'].default_value = value
            if var is not None:
                nt.links.new(_math(nt, 'MULTIPLY_ADD', var, variation * value, 'vary_value', 780, 700, c=value), hsv.inputs['Value'])
            nt.links.new(c, hsv.inputs['Color'])
            c = hsv.outputs[0]
        nt.links.new(c, bsdf.inputs['Base Color'])
    # ---- roughness
    r = rgh.outputs['Color'] if rgh else None
    if r is not None:
        r = _math(nt, 'MULTIPLY_ADD', r, rough_scale, 'rough_scale', 620, 200, c=rough_add)
        if var is not None:
            r = _math(nt, 'MULTIPLY_ADD', var, -0.6 * variation, 'rough_vary', 780, 200, c=r)
        nt.links.new(_math(nt, 'MAXIMUM', _math(nt, 'MINIMUM', r, 1.0, 'rough_max', 940, 200), 0.02, 'rough_min', 1100, 200), bsdf.inputs['Roughness'])
    else:
        bsdf.inputs['Roughness'].default_value = min(1.0, max(0.02, 0.5 * rough_scale + rough_add))
    # ---- metal, opacity, emission
    if metallic is not None:
        bsdf.inputs['Metallic'].default_value = float(metallic)
    elif met:
        nt.links.new(met.outputs['Color'], bsdf.inputs['Metallic'])
    if opa:
        nt.links.new(opa.outputs['Color'], bsdf.inputs['Alpha'])
    if emi:
        nt.links.new(emi.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = emission_strength
    # ---- relief
    if mapping == 'uv' and 'normal' in files and displacement != 'none':
        nm_img = tex('normal', 'Non-Color', -1600)
        nm = _new(nt, 'ShaderNodeNormalMap', 'normal_map', 620, -1600)
        nm.inputs['Strength'].default_value = bump_strength
        nt.links.new(nm_img.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
    elif hgt and displacement in ('bump', 'true'):
        bp = _new(nt, 'ShaderNodeBump', 'bump', 620, -100)
        bp.inputs['Strength'].default_value = min(1.0, bump_strength)
        bp.inputs['Distance'].default_value = relief_mm / 1000.0 * max(1.0, bump_strength)
        nt.links.new(hgt.outputs['Color'], bp.inputs['Height'])
        nt.links.new(bp.outputs[0], bsdf.inputs['Normal'])
    if hgt and displacement == 'true':
        dn = _new(nt, 'ShaderNodeDisplacement', 'displace', 620, -300)
        dn.inputs['Midlevel'].default_value = 0.5
        dn.inputs['Scale'].default_value = relief_mm / 1000.0
        nt.links.new(hgt.outputs['Color'], dn.inputs['Height'])
        nt.links.new(dn.outputs[0], out.inputs['Displacement'])
        for owner in (mat, getattr(mat, 'cycles', None)):
            try:
                owner.displacement_method = 'BOTH'
            except (AttributeError, TypeError):
                pass
    mat['asset_set'] = set_name
    mat['asset_scale_m'] = scale_m
    return mat


def assign(objs, mat, slot=0):
    """Give the material to one object or a list of objects (replaces the given slot, or adds the first one)."""
    for ob in (objs if isinstance(objs, (list, tuple, set)) else [objs]):
        if getattr(ob, 'data', None) is None or not hasattr(ob.data, 'materials'):
            continue
        if len(ob.data.materials) > slot:
            ob.data.materials[slot] = mat
        else:
            ob.data.materials.append(mat)
    return mat


def imperfect(mat, set_name='acg_fingerprints009', amount=0.3, scale_m=0.4, seed=0, darken=0.0):
    """Lay smears, fingerprints or scratches from an 'imperfection' set over any Principled material (one made by
    hand, by craft.py or by pbr()): they raise the roughness where the smear is, which is what a clean computer
    surface lacks most (glass, lacquer, polished metal, plastic, a phone screen). amount: roughness added at the
    thickest smear, 0..1; scale_m: metres per copy; darken > 0
    also dulls the colour a little (dust in the smear). Returns the material."""
    it = info(set_name)
    files = it['files']
    key = next((k for k in ('opacity', 'rough', 'color') if k in files), sorted(files)[0])
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        raise ValueError('material %s has no Principled BSDF' % mat.name)
    x, y = bsdf.location.x - 900, bsdf.location.y - 700
    vec = _metric_object_coords(nt, x - 1300, y)
    oi = _new(nt, 'ShaderNodeObjectInfo', 'imp_object', x - 500, y + 200)
    off = _vmath(nt, 'SCALE', (37.0, 17.0, 29.0), name='imp_offset', x=x - 340, y=y + 200)
    nt.links.new(oi.outputs['Random'], off.inputs['Scale'])
    vec = _vmath(nt, 'ADD', vec, off.outputs[0], 'imp_coords', x - 200, y).outputs[0]
    mp = _new(nt, 'ShaderNodeMapping', 'imp_mapping', x - 40, y)
    mp.inputs['Scale'].default_value = (1.0 / max(1e-4, scale_m),) * 3
    s = float(seed) * 3.17 + 0.37
    mp.inputs['Location'].default_value = (s % 1.0, (s * 1.9) % 1.0, (s * 2.7) % 1.0)
    nt.links.new(vec, mp.inputs['Vector'])
    im = _new(nt, 'ShaderNodeTexImage', 'imp_image', x + 160, y)
    im.image = image(files[key], 'Non-Color')
    im.projection, im.projection_blend = 'BOX', 0.2
    nt.links.new(mp.outputs[0], im.inputs['Vector'])
    mr = _new(nt, 'ShaderNodeMapRange', 'imp_range', x + 440, y)       # these pictures are dark: mean 0.14, brightest 0.4
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.03, 0.40
    mr.clamp = True
    nt.links.new(im.outputs['Color'], mr.inputs['Value'])
    centred = mr.outputs[0]                                            # 0 = clean, 1 = the thickest smear
    rs = bsdf.inputs['Roughness']
    if rs.is_linked:
        base = rs.links[0].from_socket
        nt.links.remove(rs.links[0])
        r = _math(nt, 'MULTIPLY_ADD', centred, amount, 'imp_rough', x + 600, y, c=base)
    else:
        r = _math(nt, 'MULTIPLY_ADD', centred, amount, 'imp_rough', x + 600, y, c=rs.default_value)
    nt.links.new(_math(nt, 'MAXIMUM', _math(nt, 'MINIMUM', r, 1.0, 'imp_max', x + 740, y), 0.015, 'imp_min', x + 880, y), rs)
    if darken > 0:
        cs = bsdf.inputs['Base Color']
        fac = _math(nt, 'MULTIPLY', centred, darken, 'imp_dark', x + 600, y + 200, clamp=True)
        if cs.is_linked:
            base = cs.links[0].from_socket
            nt.links.remove(cs.links[0])
            nt.links.new(_mix(nt, 'MULTIPLY', fac, base, (0.55, 0.52, 0.48), 'imp_colour', x + 760, y + 200), cs)
        else:
            nt.links.new(_mix(nt, 'MULTIPLY', fac, tuple(cs.default_value)[:3], (0.55, 0.52, 0.48), 'imp_colour', x + 760, y + 200), cs)
    return mat


# ---------------------------------------------------------------- environment light
def light_of(name):
    """What was measured on an HDRI (see assets/hdri_light.json): `floor` (the brightness of a white matt floor
    under it at strength 1, in scene-linear units; 1.0 is paper white at exposure 0), `sun_azimuth_deg` and
    `sun_elevation_deg` of its brightest point in an unrotated map (azimuth counted from +X towards +Y),
    `sun_share` (how much of the light on the floor comes from the brightest 0.5 % of the sky: above 0.5 the map
    has a hard sun and casts sharp shadows of its own). None when it was not measured."""
    if 'light' not in _cache:
        try:
            with open(os.path.join(ROOT, 'hdri_light.json')) as f:
                _cache['light'] = json.load(f)
        except (OSError, ValueError):
            _cache['light'] = {}
    return _cache['light'].get(name)


def hdri(scene, name, strength=1.0, rotation_deg=0.0, floor=None, sun_azimuth_deg=None, backdrop_strength=None,
         saturation=1.0, tint=(1.0, 1.0, 1.0)):
    """Light the scene with an environment picture of the library (an 'hdri' item, or 'stars_8k' / 'stars_4k').
    It REPLACES the scene's world. Returns the world.

    strength          multiplies the picture. The pictures are exposed like photographs: at 1.0 a white floor comes
                      out near paper white under a day sky AND under a night street (see light_of(name)['floor']).
                      So a night map at 1.0 is as bright as a day map; for a night scene lit by your own lamps set
                      it to 0.02 .. 0.2, and for a day scene keep your lamps as accents.
    floor             instead of strength: the brightness a white matt floor gets from the map alone, in scene-linear
                      units (1.0 = paper white at exposure 0). floor=0.05 is deep dusk, 0.005 moonlight. Needs the
                      measured table; falls back to strength when the map was not measured.
    rotation_deg      turns the map about the vertical axis (counter-clockwise seen from above).
    sun_azimuth_deg   instead of rotation_deg: turn the map so that its brightest point (the sun, the moon, the
                      strongest window) stands at this compass angle, counted from +X towards +Y. Use it to line the
                      map's sun up with the key light of the scene, or put it behind the camera's subject.
    backdrop_strength what the camera sees directly, when it should differ from what lights the scene: 0 hides the
                      picture behind the set (black), None shows it as it lights.
    saturation, tint  take colour out of the map or push it (a grey overcast sky with tint (0.9, 0.95, 1.0)).

    The map lights, reflects and can be seen through windows; it does not replace the scene's lamps. A map with
    a hard sun (light_of(name)['sun_share'] > 0.5) already casts sharp shadows: do not add a second sun, and keep
    the scene's own key light on the same side. filmlook.grade() and filmlook.haze() work on top as before; a
    haze volume lit by a bright map gets bright too, so look at a frame after adding it.
    """
    it = info(name)
    key = 'hdri' if 'hdri' in it['files'] else None
    if key is None:
        raise ValueError('%s is not an environment picture' % name)
    m = light_of(name) or {}
    if floor is not None and m.get('floor'):
        strength = float(floor) / float(m['floor'])
    if sun_azimuth_deg is not None and m.get('sun_azimuth_deg') is not None:
        rotation_deg = float(sun_azimuth_deg) - float(m['sun_azimuth_deg'])
    world = bpy.data.worlds.new(PREFIX + 'WORLD_' + name)
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    tc = _new(nt, 'ShaderNodeTexCoord', 'world_coords', -900, 0)
    mp = _new(nt, 'ShaderNodeMapping', 'world_mapping', -700, 0)
    mp.vector_type = 'POINT'
    mp.inputs['Rotation'].default_value = (0.0, 0.0, -math.radians(rotation_deg))
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    env = _new(nt, 'ShaderNodeTexEnvironment', 'world_env', -500, 0)
    env.image = image(it['files'][key], 'Linear Rec.709')
    nt.links.new(mp.outputs[0], env.inputs['Vector'])
    c = env.outputs['Color']
    if saturation != 1.0:
        hsv = _new(nt, 'ShaderNodeHueSaturation', 'world_hsv', -200, 0)
        hsv.inputs['Saturation'].default_value = saturation
        nt.links.new(c, hsv.inputs['Color'])
        c = hsv.outputs[0]
    if tuple(tint) != (1.0, 1.0, 1.0):
        c = _mix(nt, 'MULTIPLY', 1.0, c, tuple(tint), 'world_tint', 0, 0)
    bg = _new(nt, 'ShaderNodeBackground', 'world_light', 250, 0)
    bg.inputs['Strength'].default_value = strength
    nt.links.new(c, bg.inputs['Color'])
    out = _new(nt, 'ShaderNodeOutputWorld', 'world_out', 750, 0)
    if backdrop_strength is None:
        nt.links.new(bg.outputs[0], out.inputs['Surface'])
    else:
        bg2 = _new(nt, 'ShaderNodeBackground', 'world_backdrop', 250, -200)
        bg2.inputs['Strength'].default_value = backdrop_strength
        nt.links.new(c, bg2.inputs['Color'])
        lp = _new(nt, 'ShaderNodeLightPath', 'world_lightpath', 250, 250)
        mx = _new(nt, 'ShaderNodeMixShader', 'world_mix', 500, 0)
        nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0])
        nt.links.new(bg.outputs[0], mx.inputs[1])
        nt.links.new(bg2.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs['Surface'])
    world['asset_hdri'] = name
    world['asset_strength'] = strength
    world['asset_rotation_deg'] = rotation_deg
    scene.world = world
    return world
