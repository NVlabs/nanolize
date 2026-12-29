"""Secondary motion pass for F, "The length of a minute".

Secondary motion in the cabin includes three effects.
  1. the aircraft rolls a fraction of a degree: the band of horizon rides up and down in every pane;
  2. stray cold light thrown back by the three mirror stations wanders over the cream lining:
     London's scanning flat (once a second early, once in eleven late), Paris's steering flat (slow creep),
     the Los Alamos servo flat far aft (slow hunt);
  3. small hanging ends tremble with the airframe.
Everything is keyframes + F-curve modifiers: no Python at render time, any frame order.
"""
import math, sys
import bpy
from mathutils import Vector

FULL = 216
W_SCAN, W_CLOVER, W_SERVO = .05, .10, .10     # watts of the three returns (area lamps, 0.36 m off the lining)


def _shot():
    a = sys.argv
    return a[a.index('--shot') + 1].upper() if '--shot' in a and a.index('--shot') + 1 < len(a) else ''


def _coll():
    c = bpy.data.collections.get('MOTION_Cabin')
    if not c:
        c = bpy.data.collections.new('MOTION_Cabin')
        bpy.context.scene.collection.children.link(c)
    return c


def _fc(idb, path, index=None):
    """The F-curve of idb.path; looks through every slot (object and data may share one action in 4.4+)."""
    ad = idb.animation_data
    if not ad or not ad.action:
        return None
    act = ad.action
    try:
        slot = ad.action_slot
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(slot)
                if bag:
                    for f in bag.fcurves:
                        if f.data_path == path and (index is None or f.array_index == index):
                            return f
    except Exception:
        pass
    for f in act.fcurves:
        if f.data_path == path and (index is None or f.array_index == index):
            return f
    return None


def _noise(fc, strength, scale, seed, depth=1):
    m = fc.modifiers.new('NOISE')
    m.strength, m.scale, m.phase, m.depth = strength, scale, seed * 7.31, depth
    return m


def _sine(ob, path, index, base, amp, period, phase, f0=-40, f1=FULL + 40, step=None):
    """Smooth sinusoid as bezier keys over the whole range (state is a function of the frame)."""
    step = step or max(2, int(period / 8))
    f = f0
    while f <= f1:
        v = base + amp * math.sin(2 * math.pi * (f / period + phase))
        cur = getattr(ob, path)
        cur[index] = v
        ob.keyframe_insert(path, index=index, frame=f)
        f += step
    fc = _fc(ob, path, index)
    for k in fc.keyframe_points:
        k.interpolation = 'BEZIER'
        k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
    fc.update()
    return fc


def _roll():
    """Slow, large: the horizon outside rides in the panes as the aircraft rolls +-0.45 degrees."""
    roots = [o for o in bpy.data.objects if o.name.endswith('.Atmosphere') and o.parent is None
             and not o.animation_data]
    if not roots:
        return 0
    piv = bpy.data.objects.new('MOTION_Roll', None)
    _coll().objects.link(piv)
    for r in roots:
        r.parent = piv
    _sine(piv, 'rotation_euler', 0, 0.0, math.radians(1.2), 224., .25)
    _sine(piv, 'rotation_euler', 1, 0.0, math.radians(.12), 97., .4)   # a breath of pitch
    _noise(_fc(piv, 'rotation_euler', 0), math.radians(.12), 31., 3)
    return len(roots)


def _receivers():
    """The lining only: the returns light cream panels, never an instrument, a hand or the optics."""
    c = bpy.data.collections.get('MOTION_air_lining')
    if c:
        return c
    obs = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(('LINER', 'Roof.'))]
    if not obs:
        return None
    c = bpy.data.collections.new('MOTION_air_lining')
    for o in obs:
        c.objects.link(o)
    return c


def _lining(src, tgt):
    """Where the ray from a mirror (src) towards tgt meets the lining, and the normal there."""
    src, tgt = Vector(src), Vector(tgt)
    d = (tgt - src).normalized()
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        start = tgt - d * .45
        for _ in range(4):
            ok, loc, nor, _i, ob, _m = bpy.context.scene.ray_cast(dg, start, d, distance=1.5)
            if not ok:
                break
            if ob.name.startswith(('LINER', 'Roof.')):
                if nor.dot(d) > 0:
                    nor = -nor
                return loc, nor, d
            start = loc + d * .01
    except Exception:
        pass
    n = Vector((0., -tgt.y, -tgt.z + .0))
    n = n.normalized() if n.length > 1e-6 else -d
    return tgt, n, d


def _return(name, src, tgt, watts, rgb, w, h, spread, moves, stand=.36, step=3, energy_noise=.12, seed=1):
    """A scrap of cold light on the lining: a small area lamp that stands close to the panel, on the side the
    mirror is on, and slides along it. `moves` = [(axis 'x' or 'c', amplitude m, period frames, phase)].

    Small and close on purpose. A strong lamp far away (the first version: spots of 8 to 200 W) outweighs
    the look's sub-watt lamps in the light tree and their light is lost to the clamp: the watch dial behind
    its crystal went dark in S3."""
    hit, nor, d = _lining(src, tgt)
    off = (nor * .6 - d * .4).normalized() * stand
    base = hit + off
    L = bpy.data.lights.new(name, 'AREA')
    L.shape = 'ELLIPSE'
    L.size, L.size_y = w, h
    L.spread = math.radians(spread)
    L.energy = watts * 1.0
    L.color = rgb
    L.cycles.max_bounces = 1
    o = bpy.data.objects.new(name, L)
    o.rotation_euler = (-off).to_track_quat('-Z', 'Y').to_euler()
    o.visible_glossy = False
    o.visible_camera = False
    _coll().objects.link(o)
    rc = _receivers()
    if rc:
        o.light_linking.receiver_collection = rc
    ux = Vector((1., 0., 0.))
    uc = nor.cross(ux)
    uc = uc.normalized() if uc.length > 1e-6 else Vector((0., 1., 0.))
    f = -40
    while f <= FULL + 40:
        p = base.copy()
        for ax, amp, period, ph in moves:
            p += (ux if ax == 'x' else uc) * (amp * math.sin(2 * math.pi * (f / period + ph)))
        o.location = p
        o.keyframe_insert('location', frame=f)
        f += step
    for i in range(3):
        fc = _fc(o, 'location', i)
        if fc:
            for k in fc.keyframe_points:
                k.interpolation = 'BEZIER'
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
            fc.update()
    L.keyframe_insert('energy', frame=1)
    fe = _fc(L, 'energy')
    if fe:
        _noise(fe, L.energy * energy_noise * 2, 9. + seed, seed, 2)
    return o


def _returns():
    """Steady and slow: scraps of cold light from the three mirror stations move over lining and ceiling."""
    late = _shot() in ('S4', 'S5', 'S6')
    ICE = (.55, .78, 1.)
    n = 0
    # London: the scanning flat throws a pale oval across the aisle onto the port lining above the panes.
    # One scan a second before the cut, one in eleven after it.
    _return('MOTION_LAMP_ScanReturn', (32.95, -.37, .42), (33.0, -1.2, .62), W_SCAN, ICE, .10, .035, 38,
            [('x', .20, 264. if late else 24., .15), ('c', .015, 61., .3)], step=12 if late else 2, seed=5)
    n += 1
    # Paris: the steering flat nods under the clover; its return creeps over the ceiling panels beside it.
    _return('MOTION_LAMP_CloverReturn', (35.62, .05, .98), (36.75, .55, 1.25), W_CLOVER, (.62, .82, 1.), .12, .06, 46,
            [('x', .26, 211., .62), ('c', .13, 131., .3), ('x', .02, 17., .1)], step=4, seed=11)
    n += 1
    # Los Alamos: the servo flat hunts; a grazing scrap wanders on the shoulder lining aft of the long camera.
    _return('MOTION_LAMP_ServoReturn', (41.2, 0., 1.0), (38.9, .62, 1.15), W_SERVO, ICE, .16, .04, 40,
            [('x', .42, 149., .55), ('c', .07, 83., .2), ('x', .025, 13., .7)], step=3, seed=7)
    n += 1
    return n


def _tremble():
    """Small and quick: free ends shiver with the airframe (cloth tags and labels)."""
    import re
    pat = re.compile(r'(?i)(TagEnd|ClothLabel)')
    n = 0
    for ob in bpy.data.objects:
        if not pat.search(ob.name) or ob.animation_data or ob.rotation_mode != 'XYZ':
            continue
        if max(ob.dimensions) > .3:
            continue
        for i, (ax, amp) in enumerate(((0, .05), (1, .03))):
            ob.keyframe_insert('rotation_euler', index=ax, frame=1)
            _noise(_fc(ob, 'rotation_euler', ax), amp, 7. + (n % 4) * 1.7 + i * 2.3, n * 3 + i, 1)
        n += 1
    return n


def apply():
    """Make the set that is in the scene move."""
    for label, fn in (('horizon roll in the panes', _roll),
                      ('mirror returns on the lining', _returns),
                      ('free ends that tremble', _tremble)):
        try:
            print('MOTION %s: %d' % (label, fn()))
        except Exception as e:
            print('MOTION %s FAILED: %r' % (label, e))
