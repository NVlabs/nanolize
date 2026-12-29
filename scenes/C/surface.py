"""Material pass over the whole set: one lacquer for all the whites, sheen that changes along the airflow,
slight skin waviness in the clear coat, and a little life in every flat hardware material.
Works by pattern and by property, never moves or reshapes anything, no Python at render time."""
import bpy

TAG = 'Skin_'
PEEL = float(0.0)
FINE = float(.008)
PART_VAL = float(.015)
RADOME = int(1)
RADOME_VAL = float(.035)
RADOME_COAT = float(.12)
FRAMES = float(.15)
AXIS = 0          # aircraft long axis in object space (X, checked on the monocoque); streaks run along it


def _principled(m):
    if not m or not m.use_nodes or not m.node_tree:
        return None
    out = next((n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    ps = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
    if not ps:
        return None
    if out and out.inputs['Surface'].is_linked:
        n = out.inputs['Surface'].links[0].from_node
        if n.type == 'BSDF_PRINCIPLED':
            return n
    return ps[0] if len(ps) == 1 else None


def _done(m):
    return any(n.name.startswith(TAG) for n in m.node_tree.nodes)


class T:
    """Small node helper on one tree."""
    def __init__(s, m):
        s.t = m.node_tree; s.i = 0

    def new(s, kind, **kw):
        n = s.t.nodes.new(kind); s.i += 1
        n.name = TAG + '%03d' % s.i; n.location = (-1800 + 40 * s.i, -900)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def link(s, a, b):
        s.t.links.new(a, b)

    def src(s, sock, kind='ShaderNodeValue'):
        if sock.is_linked:
            return sock.links[0].from_socket
        if kind == 'ShaderNodeRGB':
            n = s.new(kind); n.outputs[0].default_value = tuple(sock.default_value)
        else:
            n = s.new(kind); n.outputs[0].default_value = float(sock.default_value)
        return n.outputs[0]

    def math(s, op, a, b=None, clamp=False):
        n = s.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for k, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            else:
                s.link(v, n.inputs[k])
        return n.outputs[0]

    def coords(s, stretch=(1, 1, 1), offset=(0, 0, 0), ref=None):
        co = s.new('ShaderNodeTexCoord')
        if ref is not None:
            co.object = ref
        mp = s.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = stretch
        mp.inputs['Location'].default_value = offset
        s.link(co.outputs['Object'], mp.inputs['Vector'])
        return mp.outputs['Vector']

    def noise(s, vec, scale, detail=3.0, rough=.55):
        n = s.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        s.link(vec, n.inputs['Vector'])
        return n.outputs['Fac']

    def centred(s, fac, amp):
        """(fac-.5)*2*amp"""
        return s.math('MULTIPLY', s.math('SUBTRACT', fac, .5), 2 * amp)


def _is_white(m, p):
    n = m.name.lower()
    if p.inputs['Metallic'].default_value > .35 or p.inputs['Transmission Weight'].default_value > .1:
        return False
    c = p.inputs['Base Color'].default_value
    lum = (c[0] + c[1] + c[2]) / 3
    sat = max(c[:3]) - min(c[:3])
    if 'white' in n and 'light' not in n:
        return lum > .45
    return lum > .68 and sat < .12 and p.inputs['Coat Weight'].default_value > .15


def lacquer(m, p, big, ref=None, joint=2.16, hull=False):
    """White polyurethane on alloy skin. big: a hull/wing field (gets waviness); small parts get only sheen."""
    t = T(m)
    stretch = [1, 1, 1]; stretch[AXIS] = .12
    v_iso = t.coords()
    v_flow = t.coords(tuple(stretch), (3.1, 0, 1.7))
    cloud = t.noise(v_iso, .55, 3.0, .5)            # metre-scale chalking / fading, shared by all whites
    flow = t.noise(v_flow, 9.0, 4.0, .6)            # streaks along the airflow, ~10 cm wide, a metre long
    fine = t.noise(v_iso, 60.0, 2.0, .5)            # hand-size wipe marks
    # colour: +-2.5 % value, a breath warmer where chalked
    base = t.src(p.inputs['Base Color'], 'ShaderNodeRGB')
    val = t.math('ADD', 1.0, t.math('ADD', t.centred(cloud, .04), t.centred(flow, .022)))
    oi = t.new('ShaderNodeObjectInfo')                 # each part its own batch of paint: +-1.5 % value
    val = t.math('ADD', val, t.centred(oi.outputs['Random'], PART_VAL))
    nose = tip = None
    if ref is not None and hull and RADOME:
        # aircraft station (m aft of the nose tip), read in the fuselage's own space whatever object carries the paint
        sx = t.new('ShaderNodeSeparateXYZ'); t.link(t.coords(ref=ref), sx.inputs[0])
        st = t.new('ShaderNodeMapRange')               # 1 on the radome, 0 aft of its joint line
        st.inputs['From Min'].default_value = joint - .004; st.inputs['From Max'].default_value = joint + .004
        st.inputs['To Min'].default_value = 1.0; st.inputs['To Max'].default_value = 0.0
        t.link(sx.outputs['X'], st.inputs['Value']); nose = st.outputs['Result']
        er = t.new('ShaderNodeMapRange', interpolation_type='SMOOTHERSTEP')   # rain and ice erosion at the tip
        er.inputs['From Min'].default_value = .03; er.inputs['From Max'].default_value = .55
        er.inputs['To Min'].default_value = 1.0; er.inputs['To Max'].default_value = 0.0
        t.link(sx.outputs['X'], er.inputs['Value'])
        tip = t.math('MULTIPLY', er.outputs['Result'], t.math('ADD', .45, t.noise(v_flow, 55.0, 3.0, .6)), clamp=True)
        val = t.math('SUBTRACT', val, t.math('ADD', t.math('MULTIPLY', nose, RADOME_VAL), t.math('MULTIPLY', tip, .10)))
    hs = t.new('ShaderNodeHueSaturation')
    t.link(base, hs.inputs['Color']); t.link(val, hs.inputs['Value'])
    t.link(t.math('ADD', 1.0, t.centred(cloud, .10)), hs.inputs['Saturation'])
    # sparse faint dirt drawn out along the airflow (fluid and soot tracks), only on the big fields
    col = hs.outputs['Color']
    if big:
        st2 = [1, 1, 1]; st2[AXIS] = .05
        track = t.noise(t.coords(tuple(st2), (7.3, 2.2, 0)), 5.0, 3.0, .55)
        ramp = t.new('ShaderNodeMapRange')
        ramp.inputs['From Min'].default_value = .60; ramp.inputs['From Max'].default_value = .78
        ramp.inputs['To Min'].default_value = 0.0; ramp.inputs['To Max'].default_value = .09
        t.link(track, ramp.inputs['Value'])
        mx = t.new('ShaderNodeMix', data_type='RGBA')
        mx.inputs['B'].default_value = (.50, .47, .42, 1)
        t.link(ramp.outputs['Result'], mx.inputs['Factor']); t.link(col, mx.inputs['A'])
        col = mx.outputs['Result']
    t.link(col, p.inputs['Base Color'])
    # sheen: base roughness and coat roughness drift with the streaks
    r0 = t.src(p.inputs['Roughness'])
    dr = t.math('ADD', t.centred(flow, .09), t.math('ADD', t.centred(cloud, .05), t.centred(fine, FINE)))
    dr = t.math('ADD', dr, t.centred(oi.outputs['Random'], .025))
    if nose is not None:
        dr = t.math('ADD', dr, t.math('ADD', t.math('MULTIPLY', nose, .07), t.math('MULTIPLY', tip, .18)))
    t.link(t.math('ADD', r0, dr, clamp=True), p.inputs['Roughness'])
    if p.inputs['Coat Weight'].default_value > .05 or p.inputs['Coat Weight'].is_linked:
        c0 = t.src(p.inputs['Coat Roughness'])
        dcv = t.math('ADD', c0, t.math('ADD', t.centred(flow, .06), t.centred(fine, FINE * .7)))
        if nose is not None:
            dcv = t.math('ADD', dcv, t.math('ADD', t.math('MULTIPLY', nose, RADOME_COAT), t.math('MULTIPLY', tip, .25)))
        dc = t.math('MAXIMUM', dcv, .02)
        t.link(dc, p.inputs['Coat Roughness'])
        # the clear coat carries skin waviness (between frames) and a trace of orange peel
        h = t.math('MULTIPLY', t.noise(v_iso, 2.6 if big else 9.0, 1.0, .4), 1.0)
        peel = t.math('MULTIPLY', t.noise(v_iso, 330.0, 1.0, .5), PEEL)
        if ref is not None and hull and FRAMES:
            # frames print through the skin: a hair-fine ridge every 0.546 m of station, in the coat only
            sx2 = t.new('ShaderNodeSeparateXYZ'); t.link(t.coords(ref=ref), sx2.inputs[0])
            ph = t.math('PINGPONG', sx2.outputs['X'], .273)                # 0 at a frame, .273 between
            rg = t.new('ShaderNodeMapRange', interpolation_type='SMOOTHERSTEP')
            rg.inputs['From Min'].default_value = 0.0; rg.inputs['From Max'].default_value = .03
            rg.inputs['To Min'].default_value = FRAMES; rg.inputs['To Max'].default_value = 0.0
            t.link(ph, rg.inputs['Value'])
            peel = t.math('ADD', peel, rg.outputs['Result'])
        b = t.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = .30 if big else .12
        b.inputs['Distance'].default_value = .004
        t.link(t.math('ADD', h, peel), b.inputs['Height'])
        if p.inputs['Coat Normal'].is_linked:
            t.link(p.inputs['Coat Normal'].links[0].from_socket, b.inputs['Normal'])
        elif p.inputs['Normal'].is_linked:
            t.link(p.inputs['Normal'].links[0].from_socket, b.inputs['Normal'])
        t.link(b.outputs['Normal'], p.inputs['Coat Normal'])


def hardware(m, p):
    """Flat one-value material on a small part: mottle of value and roughness, per-object shift."""
    t = T(m)
    v = t.coords()
    metal = p.inputs['Metallic'].default_value > .45
    a = t.noise(v, 35.0, 3.0, .6)
    b = t.noise(v, 260.0, 2.0, .5)
    oi = t.new('ShaderNodeObjectInfo')
    mix = t.math('ADD', t.math('MULTIPLY', a, .65), t.math('MULTIPLY', b, .35))
    base = t.src(p.inputs['Base Color'], 'ShaderNodeRGB')
    hs = t.new('ShaderNodeHueSaturation')
    t.link(base, hs.inputs['Color'])
    t.link(t.math('ADD', t.math('ADD', 1.0, t.centred(mix, .07)), t.centred(oi.outputs['Random'], .04)), hs.inputs['Value'])
    t.link(t.math('ADD', .5, t.centred(oi.outputs['Random'], .008)), hs.inputs['Hue'])
    t.link(hs.outputs['Color'], p.inputs['Base Color'])
    r0 = t.src(p.inputs['Roughness'])
    t.link(t.math('ADD', r0, t.centred(mix, .10 if metal else .07), clamp=True), p.inputs['Roughness'])


def apply():
    """Improve the materials of the set that is in the scene."""
    use = {}
    try:
        for o in bpy.data.objects:
            if o.type != 'MESH':
                continue
            big = max(o.dimensions) > 2.5
            for s in o.material_slots:
                if s.material:
                    u = use.setdefault(s.material.name, [0, False])
                    u[0] += 1; u[1] = u[1] or big
    except Exception as e:
        print('SURFACE: scan failed', e); return
    ref = None; joint = 2.16; hullmats = set()
    try:
        cands = [o for o in bpy.data.objects if o.type == 'MESH' and max(o.dimensions) > 40]
        cands.sort(key=lambda o: ('monocoque' not in o.name.lower(), -max(o.dimensions)))
        if cands:
            ref = cands[0]
            hullmats = {s.material.name for s in ref.material_slots if s.material}
            # paint that only the fuselage carries (the shared white is also on wings and elevons)
            from mathutils import Vector
            inv = ref.matrix_world.inverted()
            for o in bpy.data.objects:
                if o.type == 'MESH' and o is not ref and max(o.dimensions) > 1.0:
                    c = inv @ (o.matrix_world @ (sum((Vector(v) for v in o.bound_box), Vector()) / 8))
                    if abs(c[1]) > 1.6:                 # sits out on a wing, not on the fuselage
                        hullmats -= {s.material.name for s in o.material_slots if s.material}
            for o in bpy.data.objects:
                if o.type == 'MESH' and 'radome' in o.name.lower() and o.dimensions[0] < .05 and o.parent == ref.parent:
                    xs = [c[0] for c in o.bound_box]
                    if 1.0 < sum(xs) / 8 < 4.0:
                        joint = sum(xs) / 8
        print('SURFACE fuselage reference: %s, radome joint at %.3f m, hull paints: %s' % (ref.name if ref else None, joint, sorted(hullmats)))
    except Exception as e:
        print('SURFACE: reference search failed', e); ref = None
    n_white = n_hw = n_skip = 0
    o_white = o_hw = 0
    unknown = []
    for name, (count, big) in sorted(use.items()):
        m = bpy.data.materials.get(name)
        try:
            p = _principled(m)
            if p is None:
                n_skip += 1; continue                       # clouds, dust, emitters: not ours
            if _done(m):
                continue
            nn = len(m.node_tree.nodes)
            low = name.lower()
            if 'emit' in low or 'glass' in low or p.inputs['Transmission Weight'].default_value > .1 \
                    or p.inputs['Emission Strength'].default_value > 0 and low.endswith('light'):
                n_skip += 1; continue
            if _is_white(m, p):
                lacquer(m, p, big, ref, joint, name in hullmats); n_white += 1; o_white += count
            elif nn <= 3 and not p.inputs['Base Color'].is_linked and not p.inputs['Roughness'].is_linked:
                hardware(m, p); n_hw += 1; o_hw += count
            else:
                unknown.append(name)
        except Exception as e:
            print('SURFACE: %s failed: %s' % (name, e))
    print('SURFACE white lacquer: %d materials on %d objects' % (n_white, o_white))
    print('SURFACE flat hardware: %d materials on %d objects' % (n_hw, o_hw))
    print('SURFACE left alone (sky, sea, glass, emitters): %d materials' % n_skip)
    print('SURFACE not touched (already textured by their builder): ' + ', '.join(unknown[:80]))
    try:
        o = bpy.data.objects.get('BASE_001.Monocoque')
        if o: print('SURFACE axis check', tuple(round(d, 1) for d in o.dimensions), tuple(round(r, 2) for r in o.rotation_euler), o.parent.name if o.parent else None)
    except Exception:
        pass
