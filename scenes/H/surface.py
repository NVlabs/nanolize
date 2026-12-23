"""surface.py (sf2): one look-development pass over the assembled MOCR set.

It only changes shading. It finds materials by what they are (colour family, metal or not, size of the things
that wear them, name pattern as a hint), never by a fixed list, and it adds, between each material's own colour /
roughness and its BSDF:
  * a shift of brightness and hue per object (so forty bays of one paint are forty sheets of metal),
  * a slow drift across the room in world space (paint batches, fading, where hands and cleaners go),
  * a film of dust on faces that look up (lighter, duller, greyer), broken by wipe marks,
  * wipe marks and handling in the roughness, so a highlight breaks instead of lying evenly.
No image textures, no bump, no displacement, no bevel/AO nodes: the cost is a few arithmetic nodes per material.
Nothing here needs Python at render time.
"""
import bpy

TAG = 'sf2_done'
DUST = (0.50, 0.49, 0.45)


# ------------------------------------------------------------------ plumbing
def _principled(mat):
    if not mat or not mat.use_nodes or mat.node_tree is None:
        return None
    out = next((n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    ps = [n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
    if len(ps) != 1:
        return None                                  # mixed or custom shaders: somebody built them on purpose
    return ps[0]


def _src(nt, sock, colour=True):
    if sock.is_linked:
        return sock.links[0].from_socket
    if colour:
        n = nt.nodes.new('ShaderNodeRGB')
        n.outputs[0].default_value = tuple(sock.default_value)
    else:
        n = nt.nodes.new('ShaderNodeValue')
        n.outputs[0].default_value = float(sock.default_value)
    return n.outputs[0]


def _m(nt, op, a, b=None, c=None, clamp=False):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _noise(nt, vec, scale, detail=3.0, rough=.55, stretch=None, offset=0.0):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    if stretch or offset:
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = stretch or (1, 1, 1)
        mp.inputs['Location'].default_value = (offset, offset * 1.7, offset * .6)
        nt.links.new(vec, mp.inputs['Vector'])
        vec = mp.outputs[0]
    nt.links.new(vec, n.inputs['Vector'])
    return n.outputs['Fac']


def _emissive(p):
    e = p.inputs.get('Emission Strength')
    c = p.inputs.get('Emission Color')
    if e is None:
        return False
    if e.is_linked or (c is not None and c.is_linked and e.default_value > 0):
        return True
    return e.default_value > 0 and c is not None and max(c.default_value[:3]) > 0.001


def layer(mat, obj_value=0.0, obj_hue=0.0, drift=0.0, drift_scale=0.5, dust=0.0, rough=0.0, smear=0.0,
          world=True, seed=0.0, obj_rough=0.0, coat=0.0):
    """Insert the layers described in the module docstring. All amounts are half-ranges (0.05 = +-5 %)."""
    p = _principled(mat)
    if p is None or mat.get(TAG):
        return False
    nt = mat.node_tree
    base = _src(nt, p.inputs['Base Color'])
    r0 = _src(nt, p.inputs['Roughness'], colour=False)
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    oi = nt.nodes.new('ShaderNodeObjectInfo')
    if world:
        vec = geo.outputs['Position']
    else:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        add = nt.nodes.new('ShaderNodeVectorMath')
        add.operation = 'ADD'
        sc = nt.nodes.new('ShaderNodeVectorMath')
        sc.operation = 'SCALE'
        sc.inputs[0].default_value = (31.0, 17.0, 23.0)
        nt.links.new(oi.outputs['Random'], sc.inputs['Scale'])
        nt.links.new(tc.outputs['Object'], add.inputs[0])
        nt.links.new(sc.outputs[0], add.inputs[1])
        vec = add.outputs[0]
    rnd = oi.outputs['Random']
    rnd2 = _m(nt, 'FRACT', _m(nt, 'MULTIPLY', rnd, 7.317))
    rnd3 = _m(nt, 'FRACT', _m(nt, 'MULTIPLY', rnd, 13.73))

    # brightness: 1 + per object + slow drift
    val = _m(nt, 'MULTIPLY_ADD', _m(nt, 'SUBTRACT', rnd, .5), 2 * obj_value, 1.0)
    if drift:
        big = _noise(nt, vec, drift_scale, 3.0, .5, offset=seed)
        val = _m(nt, 'MULTIPLY_ADD', _m(nt, 'SUBTRACT', big, .5), 2.6 * drift, val)   # noise sits in .25-.75
    hs = nt.nodes.new('ShaderNodeHueSaturation')
    nt.links.new(_m(nt, 'MULTIPLY_ADD', _m(nt, 'SUBTRACT', rnd2, .5), 2 * obj_hue, .5), hs.inputs['Hue'])
    nt.links.new(_m(nt, 'MULTIPLY_ADD', _m(nt, 'SUBTRACT', rnd3, .5), 6 * obj_hue, 1.0), hs.inputs['Saturation'])
    nt.links.new(val, hs.inputs['Value'])
    nt.links.new(base, hs.inputs['Color'])
    col = hs.outputs['Color']

    # wipe marks: long soft strokes, used by dust and by the sheen
    wipe = None
    if smear or dust:
        wipe = _noise(nt, vec, 2.2, 4.0, .6, stretch=(1.0, 3.5, 3.5), offset=seed + 3.1)
        wipe = _m(nt, 'MULTIPLY', _m(nt, 'SUBTRACT', wipe, .32), 2.8, clamp=True)     # 0 clean .. 1 untouched

    rough_out = r0
    if obj_rough:
        rough_out = _m(nt, 'MULTIPLY_ADD', _m(nt, 'SUBTRACT', rnd2, .5), 2 * obj_rough, rough_out)
    if rough:
        fine = _noise(nt, vec, 9.0, 3.0, .6, offset=seed + 7.0)
        rough_out = _m(nt, 'MULTIPLY_ADD', _m(nt, 'SUBTRACT', fine, .5), 2.6 * rough, rough_out)
    if smear:
        rough_out = _m(nt, 'MULTIPLY_ADD', _m(nt, 'SUBTRACT', wipe, .5), 2 * smear, rough_out)

    if dust:
        sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['Normal'], sep.inputs[0])
        up = nt.nodes.new('ShaderNodeMapRange')
        up.inputs['From Min'].default_value, up.inputs['From Max'].default_value = 0.80, 0.98
        nt.links.new(sep.outputs['Z'], up.inputs['Value'])
        f = _m(nt, 'MULTIPLY', up.outputs[0], _m(nt, 'MULTIPLY_ADD', wipe, .7, .3), clamp=True)
        f = _m(nt, 'MULTIPLY', f, dust, clamp=True)
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.inputs[7].default_value = DUST + (1.0,)
        nt.links.new(f, mx.inputs[0])
        nt.links.new(col, mx.inputs[6])
        col = mx.outputs[2]
        rough_out = _m(nt, 'MULTIPLY_ADD', f, .45, rough_out)

    if coat and 'Coat Weight' in p.inputs and not p.inputs['Coat Weight'].is_linked \
            and p.inputs['Coat Weight'].default_value < 0.01:
        # enamel has a skin: a thin glossy layer, dulled where dust lies and where a cloth never reaches
        cw = _m(nt, 'MULTIPLY_ADD', wipe, -0.55 * coat, coat, clamp=True) if wipe is not None else coat
        cr = _m(nt, 'MULTIPLY_ADD', wipe, 0.22, 0.20, clamp=True) if wipe is not None else 0.25
        if not isinstance(cw, float):
            nt.links.new(cw, p.inputs['Coat Weight'])
            nt.links.new(cr, p.inputs['Coat Roughness'])
        else:
            p.inputs['Coat Weight'].default_value = cw
            p.inputs['Coat Roughness'].default_value = cr
    nt.links.new(col, p.inputs['Base Color'])
    if rough_out is not r0:
        nt.links.new(_m(nt, 'MAXIMUM', _m(nt, 'MINIMUM', rough_out, 0.95), 0.06), p.inputs['Roughness'])
    mat[TAG] = 1
    return True


# ------------------------------------------------------------------ what is in the scene
def _survey():
    """material -> dict(objects, biggest dimension, moving, collections)"""
    info = {}
    for ob in bpy.data.objects:
        if ob.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT'):
            continue
        moving = False
        o = ob
        while o is not None:                           # animated itself or carried by something animated
            if (o.animation_data and (o.animation_data.action or o.animation_data.drivers)) or \
               (o.parent_type == 'BONE') or any(m.type == 'ARMATURE' for m in getattr(o, 'modifiers', [])):
                moving = True
                break
            o = o.parent
        size = max(ob.dimensions) if ob.dimensions else 0.0
        cols = [c.name for c in ob.users_collection]
        for s in ob.material_slots:
            m = s.material
            if m is None:
                continue
            e = info.setdefault(m, dict(n=0, size=0.0, moving=False, cols=set(), up=0))
            e['n'] += 1
            e['size'] = max(e['size'], size)
            e['moving'] = e['moving'] or moving
            e['cols'].update(cols)
    return info


def _colour(p):
    s = p.inputs['Base Color']
    if not s.is_linked:
        return tuple(s.default_value[:3])
    # look one or two nodes back for a constant that names the colour
    seen, todo = set(), [s.links[0].from_node]
    while todo and len(seen) < 12:
        n = todo.pop(0)
        if n in seen:
            continue
        seen.add(n)
        if n.type == 'RGB':
            return tuple(n.outputs[0].default_value[:3])
        for i in n.inputs:
            if i.type == 'RGBA' and not i.is_linked and i.name in ('Color', 'Color1', 'A', 'Base Color'):
                c = tuple(i.default_value[:3])
                if max(c) > 0.0:
                    return c
            if i.is_linked:
                todo.append(i.links[0].from_node)
    return tuple(s.default_value[:3])


def _has(p, *words):
    return any(w in p for w in words)


def classify(mat, e):
    """Return a kind, or None to leave the material alone."""
    p = _principled(mat)
    if p is None:
        return None
    name = mat.name.lower()
    if _emissive(p) or 'emit' in name:
        return None                                        # clocks, plots, tubes, lamps: not ours
    tr = p.inputs.get('Transmission Weight')
    if tr is not None and (tr.is_linked or tr.default_value > 0.05):
        return None
    al = p.inputs.get('Alpha')
    if al is not None and (al.is_linked or al.default_value < 0.99):
        return None
    if _has(name, 'skin', 'hair', 'flag', 'paper', 'leaf', 'glass', 'screen', 'diffuser'):
        return None
    pack = mat.name.split('_')[0].upper()
    if pack in ('TALK', 'LIFE', 'NOTES', 'PLOT', 'WINGS', 'CREW', 'PEOPLE'):
        return None                                        # the close-up and the people: built for their lens
    met = p.inputs['Metallic'].default_value if not p.inputs['Metallic'].is_linked else 0.5
    r, g, b = _colour(p)
    mx, mn = max(r, g, b), min(r, g, b)
    linked = p.inputs['Base Color'].is_linked or p.inputs['Roughness'].is_linked
    if e['moving']:
        return 'plain_small' if not linked else None
    if _has(name, 'loom', 'carpet', 'broadloom', 'rug'):
        return 'carpet'
    green_paint = met < 0.3 and 0.2 < mx < 0.62 and g >= r and g >= b * 0.97 and (g - min(r, b)) > 0.015
    if pack == 'RACKS' and met < 0.3 and mx > 0.2 and e['size'] > 0.3 and (green_paint or _has(
            name, 'writing', 'laminate', 'cuff', 'enamel', 'face', 'bottle', 'batch', 'corner', 'adhesive 1',
            'adhesive 2', 'adhesive 3')):
        return 'console_paint'
    if pack in ('ROOM', 'BOARD') and met < 0.25 and e['size'] > 1.2 and mx > 0.15 and (mx - mn) < 0.12 and _has(
            name, 'wall', 'lacquer', 'board', 'limestone', 'pear', 'door', 'acoustic', 'panel', 'plaster', 'enamel',
            'body'):
        return 'wall'
    if pack in ('ROOM', 'GALLERY') and e['size'] > 2.0 and mx <= 0.15 and met < 0.3 and linked and _has(
            name, 'cove', 'plenum', 'ceiling', 'ash', 'shoe', 'cloth'):
        return 'dark_field'
    if not linked:
        return 'plain_metal' if met > 0.45 else 'plain_small'
    return None


RECIPE = {
    # the paint of the consoles: 43 bays, sprayed in batches, wiped daily on top, never behind
    'console_paint': dict(obj_value=.16, obj_hue=.012, drift=.10, drift_scale=.35, dust=.40, smear=.12,
                          obj_rough=.08, coat=.35),
    # wall panels and doors: slow blotches, a little per panel
    'wall': dict(obj_value=.10, obj_hue=.006, drift=.15, drift_scale=.45, rough=.05),
    # carpet: paths trodden lighter and flatter, the rest darker
    'carpet': dict(drift=.30, drift_scale=.55, rough=.03),
    # the big dark surfaces above and behind: only a slow drift, so that they are not one black
    'dark_field': dict(obj_value=.10, drift=.15, drift_scale=.3),
    # small things of one flat colour (seals, rims, caps, tape, tin): each its own shade and sheen
    'plain_small': dict(obj_value=.12, obj_hue=.01, rough=.05, obj_rough=.05, world=False),
    'plain_metal': dict(obj_value=.09, obj_hue=.004, rough=.06, obj_rough=.06, smear=.05, world=False),
}


def apply():
    """Improve the materials of the set that is in the scene."""
    try:
        info = _survey()
    except Exception as ex:                                # nothing to work on
        print('SURF sf2: survey failed:', ex)
        return
    kinds = {}
    for mat, e in info.items():
        try:
            k = classify(mat, e)
        except Exception:
            k = None
        kinds.setdefault(k, []).append((mat, e))
    import os
    only = os.environ.get('SF2_ONLY')
    for k, recipe in RECIPE.items():
        if only and k not in only.split(','):
            continue
        done = objs = 0
        try:
            for i, (mat, e) in enumerate(sorted(kinds.get(k, []), key=lambda t: t[0].name)):
                try:
                    if layer(mat, seed=(i * 1.37) % 11.0, **recipe):
                        done += 1
                        objs += e['n']
                except Exception as ex:
                    print('SURF sf2: %s skipped (%s)' % (mat.name, ex))
        except Exception as ex:
            print('SURF sf2: kind %s failed (%s)' % (k, ex))
        print('SURF sf2: %-14s %3d materials on %4d object slots' % (k, done, objs))
    left = sorted(m.name for m, e in kinds.get(None, []))
    print('SURF sf2: left alone (%d): %s' % (len(left), ', '.join(left[:400])))
