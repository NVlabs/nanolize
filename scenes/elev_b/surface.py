"""surface.py (sf2): one quiet look-dev pass over the whole set.

The builders' textured materials (roughness already driven by nodes) are left as they are.
What this pass reaches are the materials that are still ONE colour and ONE roughness
(a Principled BSDF with nothing plugged in): they get, in object space,
  - a slow change of sheen across the part, a fine one inside it, and a per-object offset;
  - a small per-object and across-surface change of value (and a trace of hue) on paints, cloth, films;
  - on bare metal a faint handling/contact polish pattern (stretched noise) in the roughness only.
Nothing is moved, no lights/world/cameras/animation are touched, no images are loaded.
"""
import bpy

TAG = "SF2_"

def _kind(m, p):
    n = m.name.lower()
    met = p.inputs['Metallic'].default_value
    bc = p.inputs['Base Color'].default_value
    val = max(bc[0], bc[1], bc[2])
    if any(k in n for k in ('pane', 'glass', 'silica', 'condenser', 'lens')):
        return 'glass'
    if any(k in n for k in ('rubber', 'ink', 'groove', 'grease', 'oil', 'sleeve')) or val < 0.035:
        return 'dark'
    if any(k in n for k in ('linen', 'web', 'selvedge', 'aramid', 'wrap', 'braid', 'tracer', 'cloth', 'fabric', 'strap', 'tether')):
        return 'cloth'
    if met >= 0.5:
        return 'metal'
    return 'paint'

#            slow rough, fine rough, per-object rough, value amp, per-object value, hue amp
PARAMS = {
    'metal': (0.10, 0.05, 0.05, 0.10, 0.06, 0.006),
    'paint': (0.08, 0.04, 0.04, 0.09, 0.05, 0.008),
    'cloth': (0.06, 0.04, 0.03, 0.12, 0.07, 0.010),
    'dark':  (0.10, 0.05, 0.05, 0.00, 0.00, 0.000),
    'glass': (0.04, 0.02, 0.01, 0.00, 0.00, 0.000),
}

def _treat(m, p, kind):
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    sr, fr, orr, va, ov, hu = PARAMS[kind]
    x0, y0 = p.location.x - 900, p.location.y - 500

    def new(t, dx, dy, label):
        nd = N.new(t); nd.name = TAG + label; nd.label = TAG + label
        nd.location = (x0 + dx, y0 + dy); return nd

    tc = new('ShaderNodeTexCoord', 0, 0, 'co')
    oi = new('ShaderNodeObjectInfo', 0, -250, 'obj')
    # every object gets its own place in the pattern
    off = new('ShaderNodeVectorMath', 150, 0, 'off'); off.operation = 'ADD'
    sc = new('ShaderNodeVectorMath', 150, -250, 'offs'); sc.operation = 'SCALE'
    sc.inputs['Scale'].default_value = 37.0
    rgb = new('ShaderNodeCombineXYZ', 80, -400, 'rv')
    for k in 'XYZ':
        L.new(oi.outputs['Random'], rgb.inputs[k])
    L.new(rgb.outputs[0], sc.inputs[0])
    L.new(tc.outputs['Object'], off.inputs[0]); L.new(sc.outputs[0], off.inputs[1])

    slow = new('ShaderNodeTexNoise', 320, 0, 'slow')
    slow.inputs['Scale'].default_value = 1.7 if kind != 'cloth' else 5.0
    slow.inputs['Detail'].default_value = 5.0
    slow.inputs['Roughness'].default_value = 0.62
    if 'Distortion' in slow.inputs: slow.inputs['Distortion'].default_value = 0.6
    L.new(off.outputs[0], slow.inputs['Vector'])

    fine = new('ShaderNodeTexNoise', 320, -300, 'fine')
    fine.inputs['Detail'].default_value = 3.0
    if kind == 'metal':
        # stretched: reads as rubbing / handling along one direction
        mp = new('ShaderNodeMapping', 320, -600, 'stretch')
        mp.inputs['Scale'].default_value = (4.0, 90.0, 26.0)
        L.new(off.outputs[0], mp.inputs['Vector']); L.new(mp.outputs[0], fine.inputs['Vector'])
        fine.inputs['Scale'].default_value = 1.0
    else:
        fine.inputs['Scale'].default_value = 60.0 if kind == 'cloth' else 24.0
        L.new(off.outputs[0], fine.inputs['Vector'])

    # roughness = base + sr*(slow-.5)*2 + fr*(fine-.5)*2 + orr*(rand-.5)*2
    r0 = p.inputs['Roughness'].default_value
    def lin(src, amp, dx, dy, label):
        mr = new('ShaderNodeMapRange', dx, dy, label)
        mr.inputs['From Min'].default_value = 0.25; mr.inputs['From Max'].default_value = 0.75
        mr.inputs['To Min'].default_value = -amp; mr.inputs['To Max'].default_value = amp
        L.new(src, mr.inputs['Value']); return mr.outputs[0]
    a = lin(slow.outputs['Fac'], sr, 520, 0, 'r_slow')
    b = lin(fine.outputs['Fac'], fr, 520, -250, 'r_fine')
    c = lin(oi.outputs['Random'], orr, 520, -500, 'r_obj')
    s1 = new('ShaderNodeMath', 700, 0, 'sum1'); L.new(a, s1.inputs[0]); L.new(b, s1.inputs[1])
    s2 = new('ShaderNodeMath', 700, -200, 'sum2'); L.new(s1.outputs[0], s2.inputs[0]); L.new(c, s2.inputs[1])
    s3 = new('ShaderNodeMath', 700, -400, 'rough'); s3.use_clamp = False
    L.new(s2.outputs[0], s3.inputs[0]); s3.inputs[1].default_value = r0
    cl = new('ShaderNodeClamp', 800, -400, 'rclamp')
    cl.inputs['Min'].default_value = 0.04 if kind == 'glass' else 0.12
    cl.inputs['Max'].default_value = 0.95
    L.new(s3.outputs[0], cl.inputs['Value'])
    L.new(cl.outputs[0], p.inputs['Roughness'])

    # colour: only where nothing is plugged in and the kind wants it
    if va > 0 and not p.inputs['Base Color'].is_linked:
        hsv = new('ShaderNodeHueSaturation', 760, 300, 'hsv')
        hsv.inputs['Color'].default_value = p.inputs['Base Color'].default_value
        v1 = lin(slow.outputs['Fac'], va, 520, 300, 'v_slow')
        v2 = lin(oi.outputs['Random'], ov, 520, 550, 'v_obj')
        vs = new('ShaderNodeMath', 640, 420, 'vsum'); L.new(v1, vs.inputs[0]); L.new(v2, vs.inputs[1])
        vo = new('ShaderNodeMath', 700, 520, 'vone'); L.new(vs.outputs[0], vo.inputs[0]); vo.inputs[1].default_value = 1.0
        L.new(vo.outputs[0], hsv.inputs['Value'])
        hh = new('ShaderNodeMapRange', 520, 800, 'h_obj')
        hh.inputs['To Min'].default_value = 0.5 - hu; hh.inputs['To Max'].default_value = 0.5 + hu
        L.new(oi.outputs['Random'], hh.inputs['Value']); L.new(hh.outputs[0], hsv.inputs['Hue'])
        # low spots in the slow pattern lose a little saturation (faded / dusted)
        ss = new('ShaderNodeMapRange', 520, 1050, 's_slow')
        ss.inputs['To Min'].default_value = 0.90; ss.inputs['To Max'].default_value = 1.04
        L.new(slow.outputs['Fac'], ss.inputs['Value']); L.new(ss.outputs[0], hsv.inputs['Saturation'])
        L.new(hsv.outputs[0], p.inputs['Base Color'])


def _scuff(m, p):
    """Sparse handling scuffs, in clusters, on a material whose roughness is already driven."""
    nt = m.node_tree; N, L = nt.nodes, nt.links
    x0, y0 = p.location.x - 700, p.location.y - 700
    def new(t, dx, dy, label):
        nd = N.new(t); nd.name = TAG + label; nd.label = TAG + label
        nd.location = (x0 + dx, y0 + dy); return nd
    tc = new('ShaderNodeTexCoord', 0, 0, 'co'); oi = new('ShaderNodeObjectInfo', 0, -250, 'obj')
    rv = new('ShaderNodeCombineXYZ', 100, -250, 'rv')
    for k in 'XYZ': L.new(oi.outputs['Random'], rv.inputs[k])
    sc = new('ShaderNodeVectorMath', 200, -250, 'offs'); sc.operation = 'SCALE'; sc.inputs['Scale'].default_value = 53.0
    L.new(rv.outputs[0], sc.inputs[0])
    off = new('ShaderNodeVectorMath', 300, 0, 'off'); off.operation = 'ADD'
    L.new(tc.outputs['Object'], off.inputs[0]); L.new(sc.outputs[0], off.inputs[1])
    # where: soft patches a hand or a tool bag wide
    patch = new('ShaderNodeTexNoise', 450, 0, 'patch')
    patch.inputs['Scale'].default_value = 2.3; patch.inputs['Detail'].default_value = 2.0
    L.new(off.outputs[0], patch.inputs['Vector'])
    pm = new('ShaderNodeMapRange', 620, 0, 'patchm')
    pm.inputs['From Min'].default_value = 0.47; pm.inputs['From Max'].default_value = 0.66
    L.new(patch.outputs['Fac'], pm.inputs['Value'])
    # what: thin streaks, two directions
    masks = []
    for i, (scl, rot) in enumerate((((7.0, 210.0, 60.0), (0.0, 0.0, 0.35)), ((180.0, 9.0, 50.0), (0.3, 0.0, -0.2)))):
        mp = new('ShaderNodeMapping', 450, -300 - 350 * i, 'smap%d' % i)
        mp.inputs['Scale'].default_value = scl; mp.inputs['Rotation'].default_value = rot
        L.new(off.outputs[0], mp.inputs['Vector'])
        nz = new('ShaderNodeTexNoise', 620, -300 - 350 * i, 'streak%d' % i)
        nz.inputs['Scale'].default_value = 1.0; nz.inputs['Detail'].default_value = 4.0
        nz.inputs['Roughness'].default_value = 0.7
        L.new(mp.outputs[0], nz.inputs['Vector'])
        mr = new('ShaderNodeMapRange', 790, -300 - 350 * i, 'streakm%d' % i)
        mr.inputs['From Min'].default_value = 0.62; mr.inputs['From Max'].default_value = 0.70
        L.new(nz.outputs['Fac'], mr.inputs['Value']); masks.append(mr.outputs[0])
    mx = new('ShaderNodeMath', 950, -400, 'smax'); mx.operation = 'MAXIMUM'
    L.new(masks[0], mx.inputs[0]); L.new(masks[1], mx.inputs[1])
    mk = new('ShaderNodeMath', 1080, -300, 'smask'); mk.operation = 'MULTIPLY'
    L.new(mx.outputs[0], mk.inputs[0]); L.new(pm.outputs[0], mk.inputs[1])
    # roughness: scuffed = duller
    src = p.inputs['Roughness'].links[0].from_socket
    am = new('ShaderNodeMath', 1200, -300, 'ramp'); am.operation = 'MULTIPLY_ADD'
    L.new(mk.outputs[0], am.inputs[0]); am.inputs[1].default_value = 0.20; L.new(src, am.inputs[2])
    cl = new('ShaderNodeClamp', 1330, -300, 'rough'); cl.inputs['Min'].default_value = 0.1; cl.inputs['Max'].default_value = 0.95
    L.new(am.outputs[0], cl.inputs['Value']); L.new(cl.outputs[0], p.inputs['Roughness'])
    # colour: a scuff is a little paler than what it is on (stronger on dark coatings)
    bc = p.inputs['Base Color']
    col = tuple(bc.default_value)
    lum = max(col[:3])
    mix = new('ShaderNodeMixRGB', 1330, 0, 'cmix'); mix.blend_type = 'MIX'
    fm = new('ShaderNodeMath', 1200, 0, 'cfac'); fm.operation = 'MULTIPLY'
    fm.inputs[1].default_value = 0.30 if lum < 0.15 else 0.12
    L.new(mk.outputs[0], fm.inputs[0]); L.new(fm.outputs[0], mix.inputs['Fac'])
    if bc.is_linked: L.new(bc.links[0].from_socket, mix.inputs['Color1'])
    else: mix.inputs['Color1'].default_value = col
    pale = (0.42, 0.44, 0.46, 1.0) if lum < 0.15 else (min(1, col[0] * 1.15 + .03), min(1, col[1] * 1.15 + .03), min(1, col[2] * 1.15 + .03), 1.0)
    mix.inputs['Color2'].default_value = pale
    L.new(mix.outputs[0], bc)


def apply():
    """Improve the materials of the set that is in the scene."""
    used = set()
    for o in bpy.data.objects:
        if o.type not in ('MESH', 'CURVE'):
            continue
        for s in o.material_slots:
            if s.material:
                used.add(s.material)
    counts, skipped, left = {}, [], 0
    for m in sorted(used, key=lambda x: x.name):
        try:
            if not m.use_nodes or m.node_tree is None:
                skipped.append(m.name); continue
            nt = m.node_tree
            if any(n.name.startswith(TAG) for n in nt.nodes):
                continue
            ps = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']
            if len(ps) != 1:
                if not ps: skipped.append(m.name)
                else: left += 1
                continue
            p = ps[0]
            up = m.name.upper()
            if 'EARTH' in up or 'EMIT' in up or nt.animation_data is not None:
                left += 1; continue
            if p.inputs['Roughness'].is_linked:
                # the film's shared one-noise materials (hull graphite, alloy, forgings, paints):
                # keep the builder's sheen, add sparse clustered scuffs on top of it
                try:
                    if len(nt.nodes) <= 14 and p.inputs['Transmission Weight'].default_value < 0.1:
                        _scuff(m, p)
                        counts['scuff'] = counts.get('scuff', 0) + 1
                        continue
                except Exception as e:
                    print('SURFACE sf2: scuff failed on', m.name, repr(e)[:100])
                left += 1; continue          # richer builder material: leave it
            em = p.inputs.get('Emission Strength')
            if em is not None and (em.is_linked or em.default_value > 0.0):
                left += 1; continue
            tr = p.inputs.get('Transmission Weight')
            if tr is not None and (tr.is_linked or tr.default_value > 0.5):
                kind = 'glass'
            else:
                kind = _kind(m, p)
            _treat(m, p, kind)
            counts[kind] = counts.get(kind, 0) + 1
        except Exception as e:
            print('SURFACE sf2: failed on', m.name, repr(e)[:120])
    names = {'metal': 'bare metal, one sheen -> sheen/value variation + rubbing direction',
             'paint': 'flat paint/coating -> sheen/value/hue variation',
             'cloth': 'webbing and cloth -> value mottle, fine sheen',
             'dark': 'rubber, ink, grease -> sheen variation only',
             'glass': 'panes and optics -> faint smear in the gloss',
             'scuff': 'shared one-noise hull/alloy/paint -> sparse clustered scuffs'}
    for k in sorted(counts):
        print('SURFACE sf2: %-5s %3d materials (%s)' % (k, counts[k], names.get(k, '')))
    try:
        n_obj = sum(1 for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and any(
            s.material and s.material.use_nodes and s.material.node_tree.nodes.get(TAG + 'co') is not None
            for s in o.material_slots))
        print('SURFACE sf2: %d objects reached' % n_obj)
    except Exception:
        pass
    print('SURFACE sf2: %d materials already textured by their builder, left alone' % left)
    print('SURFACE sf2: not recognised (no Principled BSDF): %s' % (', '.join(skipped[:40]) or 'none'))
