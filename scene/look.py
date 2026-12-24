"""Lighting, atmospheric extinction and the camera response."""
import math
import os
import sys
import zlib

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit"), HERE, os.path.dirname(HERE)):
    if _p not in sys.path:
        sys.path.append(_p)

SEED = 20261021

# ---- the numbers of the look (rain | dry) ---------------------------------------------------------------------
# Compass bearings as in kit/sky.py: 0 = +Y, 90 = +X. The route runs along +X (bearings 66 to 102 for the first
# kilometre, 139 at the end), so the gap at 112 stands ahead and a little to the RIGHT for 36 seconds and ahead-left
# in the last spruce tunnel ("towards a bright slot").
GAP_BEARING = 112.0
LOOKS = dict(
    rain=dict(level=0.84,
              lid=(0.665, 0.692, 0.718), lid_zenith=2.6,
              gap=(1.00, 0.97, 0.93), gap_gain=0.45, gap_power=2.6, gap_floor=0.25,   # thinner cloud low ahead: pale, hardly warm; added on the lid; width of the lobe; the share all round the horizon
              cloud=(0.80, 1.20), ground=(0.030, 0.036, 0.030),
              fill=1.0,                        # the cabin's panels at this share of FILL_W (they stand for the whole sky's light, which did not change)
              haze=0.0020, haze_color=(1.0, 1.0, 1.0), exposure=0.9),
    dry=dict(level=1.55,                       # a higher, brighter, more even overcast
             lid=(0.76, 0.81, 0.87), lid_zenith=1.9,
             gap=(1.00, 0.93, 0.82), gap_gain=1.6, gap_power=2.0, gap_floor=0.45,
             cloud=(0.90, 1.10), ground=(0.045, 0.048, 0.040),
             fill=1.55,
             haze=0.0010, haze_color=(1.0, 1.0, 1.0), exposure=0.2),
)

KELVIN = ((1900, (1, .22, .005)), (2700, (1, .39, .10)), (3000, (1, .44, .16)), (3500, (1, .53, .27)), (4000, (1, .62, .38)),
          (5000, (1, .78, .62)), (6500, (1, 1, 1)), (8000, (.72, .79, 1)), (12000, (.55, .64, 1)))


def _weather():
    try:
        import settings
        return 'rain' if settings.get('weather', 'rain') == 'rain' else 'dry'
    except Exception:
        return 'rain'


def kelvin(t):
    t = max(KELVIN[0][0], min(KELVIN[-1][0], float(t)))
    for (t0, c0), (t1, c1) in zip(KELVIN, KELVIN[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0)
            return tuple(a + (b - a) * f for a, b in zip(c0, c1))
    return KELVIN[-1][1]


def _rnd(name, salt=''):
    """-1 .. 1, the same for the same name on every machine and in every build."""
    return (zlib.crc32(('%d|%s|%s' % (SEED, name, salt)).encode()) % 100000) / 50000.0 - 1.0


# ---------------------------------------------------------------- the sky
def _sky(scene, L):
    w = bpy.data.worlds.get('LOOK_sky') or bpy.data.worlds.new('LOOK_sky')
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    lk = nt.links.new

    def math_(op, a, b=None, c=None, clamp=False):
        n = N('ShaderNodeMath')
        n.operation = op
        n.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                lk(v, n.inputs[i])
        return n.outputs[0]

    def maprange(v, a0, a1, b0, b1, kind='LINEAR'):
        n = N('ShaderNodeMapRange')
        n.interpolation_type = kind
        n.clamp = True
        lk(v, n.inputs['Value'])
        for k, x in (('From Min', a0), ('From Max', a1), ('To Min', b0), ('To Max', b1)):
            n.inputs[k].default_value = x
        return n.outputs['Result']

    def rgbmul(col, fac):
        """colour (socket or tuple) x value (socket or number)"""
        n = N('ShaderNodeVectorMath')
        n.operation = 'SCALE'
        if isinstance(col, tuple):
            n.inputs[0].default_value = col[:3]
        else:
            lk(col, n.inputs[0])
        if isinstance(fac, (int, float)):
            n.inputs['Scale'].default_value = fac
        else:
            lk(fac, n.inputs['Scale'])
        return n.outputs['Vector']

    tc = N('ShaderNodeTexCoord')
    d = tc.outputs['Generated']                                  # in a world: the direction looked along
    sep = N('ShaderNodeSeparateXYZ')
    lk(d, sep.inputs[0])
    z = sep.outputs['Z']

    # the gap: a wide lobe in azimuth round GAP_BEARING, a band low over the horizon
    flat = N('ShaderNodeVectorMath'); flat.operation = 'MULTIPLY'
    lk(d, flat.inputs[0]); flat.inputs[1].default_value = (1.0, 1.0, 0.0)
    nrm = N('ShaderNodeVectorMath'); nrm.operation = 'NORMALIZE'
    lk(flat.outputs[0], nrm.inputs[0])
    dot = N('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
    b = math.radians(GAP_BEARING)
    lk(nrm.outputs[0], dot.inputs[0]); dot.inputs[1].default_value = (math.sin(b), math.cos(b), 0.0)
    lobe = math_('MULTIPLY_ADD', math_('POWER', maprange(dot.outputs['Value'], -1.0, 1.0, 0.0, 1.0), L['gap_power']),
                 1.0 - L['gap_floor'], L['gap_floor'])
    ramp = N('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'B_SPLINE'
    lk(maprange(z, -0.2, 1.0, 0.0, 1.0), ramp.inputs['Fac'])
    el = ramp.color_ramp.elements
    stops = ((-0.07, 0.0), (0.0, 0.62), (0.085, 1.0), (0.24, 0.80), (0.42, 0.45), (0.68, 0.14), (1.0, 0.04))   # (sin elevation, share)
    while len(el) < len(stops):
        el.new(0.5)
    for e, (zz, v) in zip(el, stops):
        e.position = (zz + 0.2) / 1.2
        e.color = (v, v, v, 1.0)

    # cloud structure: long flat masses (the direction squeezed in z), a large and a finer scale
    sq = N('ShaderNodeVectorMath'); sq.operation = 'MULTIPLY'
    lk(d, sq.inputs[0]); sq.inputs[1].default_value = (1.0, 1.0, 3.2)
    n1 = N('ShaderNodeTexNoise'); n1.noise_dimensions = '3D'
    lk(sq.outputs[0], n1.inputs['Vector'])
    n1.inputs['Scale'].default_value = 1.7; n1.inputs['Detail'].default_value = 6.0; n1.inputs['Roughness'].default_value = 0.58
    n1.inputs['Distortion'].default_value = 0.35
    n2 = N('ShaderNodeTexNoise'); n2.noise_dimensions = '3D'
    off = N('ShaderNodeVectorMath'); off.operation = 'ADD'
    lk(sq.outputs[0], off.inputs[0]); off.inputs[1].default_value = (7.3, -2.1, 4.4)
    lk(off.outputs[0], n2.inputs['Vector'])
    n2.inputs['Scale'].default_value = 0.9; n2.inputs['Detail'].default_value = 3.0; n2.inputs['Roughness'].default_value = 0.5
    cloud = maprange(n1.outputs['Fac'], 0.30, 0.72, L['cloud'][0], L['cloud'][1], 'SMOOTHSTEP')
    breaks = maprange(n2.outputs['Fac'], 0.32, 0.68, 0.55, 1.25, 'SMOOTHSTEP')

    lid = math_('MULTIPLY', math_('MULTIPLY_ADD', math_('MAXIMUM', z, 0.0), L['lid_zenith'] - 1.0, 1.0), cloud)
    gap = math_('MULTIPLY', math_('MULTIPLY', lobe, ramp.outputs['Color']), math_('MULTIPLY', breaks, L['gap_gain']))
    add = N('ShaderNodeVectorMath'); add.operation = 'ADD'
    lk(rgbmul(L['lid'], lid), add.inputs[0]); lk(rgbmul(L['gap'], gap), add.inputs[1])
    # under the horizon: wet dark land, so that nothing is lit from below and the far rim is not a white card
    mix = N('ShaderNodeMix'); mix.data_type = 'RGBA'
    lk(maprange(z, -0.045, 0.0, 1.0, 0.0, 'SMOOTHSTEP'), mix.inputs['Factor'])
    lk(add.outputs['Vector'], mix.inputs['A']); mix.inputs['B'].default_value = (*L['ground'], 1.0)
    bg = N('ShaderNodeBackground')
    lk(mix.outputs['Result'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = L['level']
    out = N('ShaderNodeOutputWorld')
    lk(bg.outputs[0], out.inputs['Surface'])
    try:
        w.cycles.sampling_method = 'MANUAL'
        w.cycles.sample_map_resolution = 1024
    except Exception:
        pass
    return w


# ---------------------------------------------------------------- the practical lamps
EMIT_KINDS = (       # (words in the name, kind)
    (('display', 'screen', 'lcd', 'digit', 'gear', 'readout', 'temp'), 'display'),
    (('shift', 'rev'), 'shift'),
    (('back', 'key', 'button', 'switch', 'label', 'legend', 'glow'), 'backlight'),
    (('led', 'pilot', 'warn', 'lamp', 'light', 'ind', 'status', 'alarm', 'tell'), 'led'),
    (('tail', 'brake', 'head', 'beam', 'beacon', 'torch'), 'carlamp'),
)
# what the eye should get from each kind: radiance (strength x the brightest channel of the colour), as (low, high).
# The outside is exposed for the road (lid 1.0, tarmac 0.05 to 0.6, view exposure +0.6): a display at 1 to 1.8 has
# white digits and coloured fields, a pilot lamp under 2.4 keeps its colour (the subject is the road and the hands,
# not a lamp), a dim one stays dim (a builder's 0.3 is a lamp that needs replacing), a lamp built at 0 stays off.
EMIT_RANGE = dict(display=(0.9, 1.8), shift=(1.6, 5.0), led=(0.25, 2.4), backlight=(0.12, 0.9), carlamp=(3.0, 30.0), far=(1.0, 12.0))
EMIT_SPREAD = dict(display=0.08, shift=0.15, led=0.33, backlight=0.33, carlamp=0.2, far=0.33)


def _kind(name, table, default):
    low = name.lower()
    tail = low.split('_emit_')[-1].split('_lamp_')[-1]
    for words, kind in table:
        if any(wd in tail for wd in words):
            return kind
    return default


def _bound_names():
    """What the contract's block `data` binds: such a lamp or value is the data's and is left alone."""
    import json
    names = set()
    try:
        with open(os.path.join(HERE if os.path.isfile(os.path.join(HERE, 'contracts.json')) else os.path.dirname(HERE), 'contracts.json')) as f:
            con = json.load(f)

        def walk(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    if k in ('to', 'object', 'material', 'rides') and isinstance(v, str):
                        names.add(v)
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(con.get('data') or {})
    except Exception:
        pass
    return names


def _emitters(report, bound):
    for m in bpy.data.materials:
        if '_EMIT_' not in m.name or not m.use_nodes or m.node_tree is None or m.name in bound:
            continue
        pkg = m.name.split('_')[0]
        kind = _kind(m.name, EMIT_KINDS, 'led' if pkg in ('DASH', 'WHEEL', 'SHELL', 'DRIVER', 'LIFE', 'GLASS') else 'far')
        lo, hi = EMIT_RANGE[kind]
        nt = m.node_tree
        animated = {fc.data_path for fc in (nt.animation_data.action.fcurves if nt.animation_data and nt.animation_data.action else [])}
        animated |= {d.data_path for d in (nt.animation_data.drivers if nt.animation_data else [])}
        for n in nt.nodes:
            if n.bl_idname == 'ShaderNodeBsdfPrincipled':
                s, c = n.inputs.get('Emission Strength'), n.inputs.get('Emission Color')
            elif n.bl_idname == 'ShaderNodeEmission':
                s, c = n.inputs.get('Strength'), n.inputs.get('Color')
            else:
                continue
            if s is None or s.is_linked or s.path_from_id('default_value') in animated:
                continue                                          # driven or wired by its builder: it stays what it is
            key = 'LOOK_e0_' + n.name
            if key not in m:
                m[key] = float(s.default_value)                  # the builder's own value, so a second apply() starts from it
            e0 = float(m[key])
            if e0 <= 0.0:
                continue
            peak = 1.0
            if c is not None and not c.is_linked:
                peak = max(max(c.default_value[:3]), 1e-3)
            want = min(hi, max(lo, e0 * peak)) * (1.0 + EMIT_SPREAD[kind] * _rnd(m.name, 'e'))   # into the kind's range, then its spread
            s.default_value = want / peak
            if c is not None and not c.is_linked:
                r, g, bl = c.default_value[:3]
                if max(r, g, bl) - min(r, g, bl) < 0.25 * max(r, g, bl):          # a white lamp: its own age, +- 300 K
                    k = kelvin(6500 + 300 * _rnd(m.name, 'k') * (2.0 if kind == 'backlight' else 1.0))
                    c.default_value = (r * k[0], g * k[1], bl * k[2], 1.0)
            if kind in ('led', 'shift', 'backlight', 'display'):
                try:
                    m.cycles.emission_sampling = 'NONE' if kind != 'display' else 'AUTO'   # they glow; only the display lights the gloves
                except Exception:
                    pass
            report.append((m.name, kind, round(e0, 3), round(s.default_value, 3)))


LAMP_KINDS = (
    (('head', 'beam', 'pod', 'spot', 'fog'), 'head'),
    (('tail', 'brake', 'rear'), 'tail'),
    (('display', 'screen', 'dash', 'digit', 'lcd'), 'display'),
    (('shift', 'warn', 'pilot', 'led', 'ind'), 'led'),
    (('map', 'read', 'dome', 'cabin', 'strip', 'foot'), 'map'),
    (('torch', 'beacon', 'marshal', 'hand'), 'torch'),
)
# kind: (kelvin or rgb, watts low, watts high)
LAMP_RULE = dict(head=(3300, 30.0, 300.0), tail=((1.0, 0.05, 0.02), 0.5, 8.0), display=((0.55, 0.80, 1.0), 0.004, 0.06),
                 led=(None, 0.002, 0.03), map=(5200, 0.02, 0.4), torch=(4300, 1.0, 12.0), cabin=(4000, 0.004, 0.3), set=(3000, 2.0, 120.0))


def _lights(report, bound):
    for o in bpy.data.objects:
        if o.type != 'LIGHT' or '_LAMP_' not in o.name or o.name in bound or o.name.startswith('LOOK_'):
            continue
        d = o.data
        pkg = o.name.split('_')[0]
        kind = _kind(o.name, LAMP_KINDS, 'cabin' if pkg in ('DASH', 'WHEEL', 'SHELL', 'DRIVER', 'LIFE', 'GLASS') else 'set')
        col, lo, hi = LAMP_RULE[kind]
        keyed = bool(d.animation_data and (d.animation_data.action or d.animation_data.drivers))
        if d.type == 'SUN':                                       # no sun under this cloud: at most a brighter patch of it
            if not keyed:
                d.energy = min(d.energy, 0.25)
            d.angle = max(d.angle, math.radians(35.0))
            d.color = LOOKS['rain']['gap']
            report.append((o.name, 'sun->cloud patch', round(d.energy, 3)))
            continue
        if not keyed:
            if 'LOOK_w0' not in d:
                d['LOOK_w0'] = float(d.energy)
            e = min(hi, max(lo, float(d['LOOK_w0']))) * (1.0 + 0.33 * _rnd(o.name, 'w'))
            d.energy = e
            if col is not None:
                base = kelvin(col + 300 * _rnd(o.name, 'k')) if isinstance(col, (int, float)) else col
                d.color = base
        d.shadow_soft_size = max(d.shadow_soft_size, 0.008)
        try:
            if d.energy < 4.0:
                d.cycles.max_bounces = 1                          # a small lamp needs no indirect light
        except Exception:
            pass
        report.append((o.name, kind, round(d.energy, 4)))


# ---------------------------------------------------------------- the sky that comes in through the glass
def _fill(scene, L):
    """LOOK_fill_*: the sky as it comes in through the windscreen and the side glass."""
    for o in [o for o in bpy.data.objects if o.name.startswith('LOOK_fill')]:
        bpy.data.objects.remove(o, do_unlink=True)
    for ld in [ld for ld in bpy.data.lights if ld.name.startswith('LOOK_fill') and ld.users == 0]:
        bpy.data.lights.remove(ld)
    car = bpy.data.objects.get('RIG_car')
    if car is None or not FILL_W:
        return []
    from mathutils import Matrix
    try:
        import world as W
        gb, gt, n = W.GLASS_BASE, W.GLASS_TOP, Vector(W.GLASS_NORMAL).normalized()
        hw, half = sum(W.GLASS_HALF_W) / 2.0, W.CABIN_HALF_W
    except Exception:
        gb, gt, n, hw, half = (0.80, 0.88), (0.26, 1.33), Vector((0.640, 0.0, 0.768)), 0.65, 0.74
    mid = Vector(((gb[0] + gt[0]) / 2.0, 0.0, (gb[1] + gt[1]) / 2.0))
    length = math.hypot(gb[0] - gt[0], gb[1] - gt[1])
    key = tuple(0.7 * g + 0.3 * l for g, l in zip(L['gap'], L['lid']))     # the screen looks at the gap: warmer than the side glass
    made = []
    coll = bpy.data.collections.get('LOOK') or bpy.data.collections.new('LOOK')
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    # (name, place in the car frame, the way it shines, the panel's long side, long and short size, colour, share of FILL_W)
    for name, loc, aim, along, sx, sy, col, share in (
            ('LOOK_fill_screen', mid - n * 0.05, -n, Vector((0, 1, 0)), 2 * hw - 0.12, length - 0.12, key, 1.0),
            ('LOOK_fill_side_R', Vector((-0.05, -(half - 0.07), 1.06)), Vector((0.15, 1.0, -0.55)), Vector((1, 0, 0)), 0.80, 0.32, L['lid'], FILL_SIDE[0]),
            ('LOOK_fill_side_L', Vector((-0.05, half - 0.07, 1.06)), Vector((0.15, -1.0, -0.55)), Vector((1, 0, 0)), 0.80, 0.32, L['lid'], FILL_SIDE[1])):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.shape = 'RECTANGLE'
        ld.size, ld.size_y = sx, sy
        ld.energy = FILL_W * share * L.get('fill', L['level'])
        ld.color = col
        ld.spread = math.radians(130.0)
        try:
            ld.cycles.max_bounces = 3
        except Exception:
            pass
        o = bpy.data.objects.new(name, ld)
        coll.objects.link(o)
        o.parent = car
        z = (-Vector(aim)).normalized()
        x = (along - z * along.dot(z)).normalized()
        y = z.cross(x)
        m = Matrix((x, y, z)).transposed().to_4x4()
        m.translation = loc
        o.matrix_local = m
        o.visible_camera = False
        o.visible_glossy = False                                  # light, not a white card in the visor and the display glass
        o.visible_transmission = False
        made.append(name)
    _breathe(scene, made)
    return made


def _openness():
    """How much sky the road has at each frame of the take, 0.35 (spruce on both sides) .."""
    try:
        import numpy as np
        import base
        import channels
        import world as W
        out = os.path.dirname(os.path.abspath(base.__file__))
        D, C = channels.load(os.path.join(out, 'data')), base.course_of()
        frames = sorted(set(list(range(1, W.FRAMES + 1, 6)) + [W.FRAMES]))
        xy = np.array([[float(v) for v in D.frame('car', float(f), frames_before=0)[:2]] for f in frames])
        s = np.nan_to_num(np.asarray(C.locate(xy)[0], float), nan=W.S_START)

        def side(words):
            w = words.lower()
            if any(k in w for k in ('dark', 'tall', 'tunnel', 'wall', 'plantation')):
                return 0.35
            return 0.75 if any(k in w for k in ('birch', 'bush', 'mixed', 'broadlea', 'alder', 'young')) else 1.0
        grid = np.arange(0.0, float(C.length), 2.0)
        room = np.ones_like(grid)
        for s0, s1, left, right in W.ROOMS:
            room[(grid >= s0) & (grid < s1)] = 0.5 * (side(left) + side(right))
        k = np.hanning(21)                                        # the edge of a room is 40 m of half shade, not a line
        room = np.convolve(np.pad(room, 10, mode='edge'), k / k.sum(), mode='valid')
        return [(f, float(np.interp(v + 12.0, grid, room))) for f, v in zip(frames, s)]     # the light is that of the road just ahead
    except Exception as e:
        print('LOOK fill: steady (%s)' % repr(e)[:120])
        return None


def _breathe(scene, names):
    """The panels are the sky seen from the cabin, so they dim under the spruce and open in the birches and the
    clear-cut: plain keys on the lamps' own strength (linear), nothing on any object."""
    op = _openness()
    if not op:
        return
    for n in names:
        ld = bpy.data.objects[n].data
        e0 = ld.energy
        for f, v in op:
            ld.energy = e0 * v
            ld.keyframe_insert('energy', frame=f)
        if ld.animation_data and ld.animation_data.action:
            for fc in ld.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
    print('LOOK fill: follows the rooms, %.2f .. %.2f of its strength over %d keys' % (min(v for _, v in op), max(v for _, v in op), len(op)))


VIEW = 'Standard'       # the picture of S1's small camera (kit/camlike.py) is a plain video picture: the stills agree with it
AGX_STOPS = 0.7         # what AgX needs on top to show the same road at the same level
FILL_W = 2.4            # watts of the windscreen panel at level 1; the side panels take their shares (0: the world alone)
FILL_SIDE = (0.50, 0.20)   # the right and the left side panel, as shares of FILL_W (the co-driver's side glass is the nearer one)


# ---------------------------------------------------------------- air
def _air(scene, L):
    import filmlook
    # In rain the air is the RAIN package's: its far shells (RAIN_far_*) take contrast away with distance and are lit
    # by this sky. A slab of haze on top of them greyed the birches and the verge (looked at side by side on frame
    # 480, and +8 % frame time), so the slab is made only where those shells are not: a build without RAIN, and dry.
    theirs = any(o.name.startswith('RAIN_far') for o in bpy.data.objects)
    if os.environ.get('LOOK_AB') == 'noair' or not L['haze'] or (theirs and os.environ.get('LOOK_AB') != 'air'):
        filmlook.haze(scene, density=0.0)
        return None
    lo, hi = [1e9] * 3, [-1e9] * 3
    try:
        import base
        import numpy as np
        C = base.course_of()
        s = np.arange(0.0, C.length - 1.0, 10.0)
        p = np.asarray(C.at(s).pos, float)
        lo = [float(p[:, 0].min()) - 600.0, float(p[:, 1].min()) - 600.0, float(p[:, 2].min()) - 8.0]
        hi = [float(p[:, 0].max()) + 600.0, float(p[:, 1].max()) + 600.0, float(p[:, 2].max()) + 60.0]
    except Exception:
        lo, hi = [-700.0, -900.0, -30.0], [2100.0, 900.0, 80.0]
    return filmlook.haze(scene, density=L['haze'], box=[lo, hi], color=L['haze_color'], anisotropy=0.62, layers=1, bounces=0)


# ---------------------------------------------------------------- render
def _render(scene, L):
    c = scene.cycles
    c.max_bounces = max(c.max_bounces, 8)
    c.diffuse_bounces = 3                      # the cabin is lit by what comes in through glass and bounces once or twice
    c.glossy_bounces = max(c.glossy_bounces, 4)
    c.transmission_bounces = max(c.transmission_bounces, 6)       # pane in, drop, pane out, a side glass
    c.transparent_max_bounces = max(c.transparent_max_bounces, 12)   # never lowered: the water kit raises it for its sheets
    c.volume_bounces = 0
    c.caustics_reflective = c.caustics_refractive = False
    c.blur_glossy = 0.6
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 8.0
    c.use_light_tree = True
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.adaptive_min_samples = 32
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    if hasattr(c, 'denoising_use_gpu'):
        c.denoising_use_gpu = True
    scene.render.compositor_device = 'CPU'
    vs = scene.view_settings
    view = os.environ.get('LOOK_VIEW', VIEW)
    vs.view_transform = view
    try:
        vs.look = 'AgX - Punchy' if view == 'AgX' else 'None'
    except Exception:
        pass
    vs.exposure = L['exposure'] + (AGX_STOPS if view == 'AgX' else 0.0)
    vs.gamma = 1.0


def apply():
    scene = bpy.context.scene
    weather = _weather()
    L = LOOKS[weather]
    _sky(scene, L)
    fills = _fill(scene, L)
    bound = _bound_names()
    rep = []
    _emitters(rep, bound)
    _lights(rep, bound)
    air = _air(scene, L)
    _render(scene, L)
    import filmlook
    filmlook.motion_blur(scene, 0.15)
    filmlook.lens(scene, grain=0.04, halation=0.06, vignette=0.18)   # replaced by the small camera's own layer in S1 (never both); little halation: the sky is a large white
    kinds = {}
    for r in rep:
        kinds[r[1]] = kinds.get(r[1], 0) + 1
    print('LOOK L2 %s: sky LOOK_sky (lid %.2f, gap +%.1f at bearing %.0f), fills %s, lamps %s, air %s, exposure %+.2f' % (
        weather, L['level'], L['gap_gain'], GAP_BEARING, fills or 'none', kinds or 'none',
        ('%.4f /m' % L['haze']) if air else 'none', L['exposure']))
    for r in rep:
        print('LOOK lamp', *r)
    return dict(weather=weather, lamps=rep)
