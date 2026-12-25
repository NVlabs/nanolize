# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The walks over a shot's frames (wet._camera_path for wet.veil, scatter._eyes for scatter.keep and check) work
out only what carries the camera: everything else is hidden from the viewport while they walk and shown again
after. In a joined scene a step of a frame cost two seconds once the fields sway, and a long shot has thousands.

The subject: a camera carried along a pier. It hangs on a swing whose height a driver reads from a pole; the swing
hangs on a bearer who follows a guide (a constraint) and stands on the deck (a second constraint); the deck rises
with the tide (a hook: nothing that carries the camera names the tide itself). Planks lie about, a shed was
hidden before. Checked: the walks give the places a plain walk over the same frames gives, to a micrometre, and
those places do rise with the tide; while they walk the planks are hidden and nothing that carries the camera
is; after them every object is shown or hidden as before.

And a real `wet.pane` with a blade (the walk in half frames) in a scene where `wind.sway` is on: the window of
the pier's hut, reeds in the wind outside. Made twice, once as the kit makes it and once with the hiding taken
out: the same water (the same table of events, the same drops at the same places), the reeds hidden at every
step of the walk, half frames among them, and shown again after. Blender on a CPU, no render.

    python3 walk_hush.py TREE
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

MAKE = root / 'walk_hush_make.py'
MAKE.write_text(r'''
import bpy, sys, json
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
import wet
from flora import scatter
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
sc.frame_start, sc.frame_end, sc.render.fps = 1, 12, 24


def empty(name, at=(0.0, 0.0, 0.0)):
    o = bpy.data.objects.new(name, None)
    o.location = at
    sc.collection.objects.link(o)
    return o


def keyed(o, at):
    for f in (0, 14):                                           # (from frame 0: the shutter opens before frame 1)
        o.location = at(f)
        o.keyframe_insert('location', frame=f)
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


guide = empty('guide')
keyed(guide, lambda f: (0.0, 1.5 * (f - 1), 3.0))
tide = empty('tide')
keyed(tide, lambda f: (0.0, 0.0, 0.1 * (f - 1)))
me = bpy.data.meshes.new('deck')
me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
deck = bpy.data.objects.new('deck', me)
sc.collection.objects.link(deck)
hook = deck.modifiers.new('tide', 'HOOK')
hook.object = tide
hook.vertex_indices_set([0, 1, 2, 3])
bearer = empty('bearer')
bearer.constraints.new('COPY_LOCATION').target = guide
bearer.constraints.new('SHRINKWRAP').target = deck              # the nearest place of the deck: straight below
pole = empty('pole')
keyed(pole, lambda f: (0.02 * (f - 1), 0.0, 2.0))
swing = empty('swing')
swing.parent = bearer
d = swing.driver_add('location', 2).driver
d.type = 'SUM'
v = d.variables.new()
v.type = 'TRANSFORMS'
v.targets[0].id = pole
v.targets[0].transform_type = 'LOC_X'
cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
sc.collection.objects.link(cam)
cam.parent = swing
cam.location = (0.3, 0.0, 1.6)
sc.camera = cam
for k in range(4):
    m = bpy.data.meshes.new('plank%d' % k)
    m.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    sc.collection.objects.link(bpy.data.objects.new('plank%d' % k, m))
empty('shed').hide_viewport = True
carried = ['camera', 'swing', 'bearer', 'guide', 'deck', 'pole']


def walk(frames, of=cam):
    out = []
    for f in frames:
        whole = int(np.floor(f))
        sc.frame_set(whole, subframe=float(f - whole))
        out.append(np.array(of.matrix_world.translation))
    sc.frame_set(1)
    return np.array(out)


seen = []


def spy(*_):
    seen.append(sorted(o.name for o in bpy.data.objects if o.hide_viewport))


def state():
    return dict((o.name, bool(o.hide_viewport)) for o in bpy.data.objects)


out = dict(carried=carried)
before = state()
ref, ref_swing = walk(range(1, 14)), walk(range(1, 14), swing)
out['rise'] = float(ref[-1, 2] - ref[0, 2])
out['along'] = float(ref[-1, 1] - ref[0, 1])
bpy.app.handlers.frame_change_post.append(spy)

pos, M, there = wet._camera_path(cam, 1, 12, 24.0, [swing])
out['veil'] = dict(steps=len(seen), off=float(np.abs(np.array(pos) - ref).max()), off_also=float(np.abs(there[0][:, :3, 3] - ref_swing).max()),
                   hidden=sorted(set.intersection(*map(set, seen[:-1]))) if len(seen) > 1 else [], shown=sorted(set.union(*map(set, seen[:-1])) & set(carried)) if len(seen) > 1 else [],
                   after=state() == before)
del seen[:]

sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.5
frames = np.unique(np.concatenate([np.arange(1.0, 13.0) + h for h in (-0.25, 0.0, 0.25)]))
bpy.app.handlers.frame_change_post.remove(spy)
ref2 = walk(frames)
bpy.app.handlers.frame_change_post.append(spy)
E, lens = scatter._eyes(cam, None)
out['keep'] = dict(steps=len(seen), places=len(E), asked=len(frames), off=float(np.abs(E - ref2).max()) if E.shape == ref2.shape else None,
                   hidden=sorted(set.intersection(*map(set, seen[:-1]))) if len(seen) > 1 else [], shown=sorted(set.union(*map(set, seen[:-1])) & set(carried)) if len(seen) > 1 else [],
                   after=state() == before, lens=lens)
del seen[:]

held = wet._hush([cam, swing])                                  # and by itself: what is hidden, and that it comes back
out['hush'] = dict(held=sorted(o.name for o in held), state=dict((k, v) for k, v in state().items() if v))
wet._unhush(held)
out['hush']['after'] = state() == before
open(a[1], 'w').write(json.dumps(out))
print('WALK HUSH MADE')
''')

made = root / 'walk_hush.json'
log = blend(MAKE, kit(), made)
assert 'WALK HUSH MADE' in log, log[-1500:]
E = json.loads(made.read_text())
planks = ['plank%d' % k for k in range(4)]
assert E['rise'] > 1.0 and E['along'] > 15.0, 'the plain walk must rise with the tide and go along the pier, or the comparison proves nothing: %s' % E
for name, steps in (('veil', 13), ('keep', 36)):
    w = E[name]
    assert w['steps'] >= steps, (name, w)
    assert w['off'] is not None and w['off'] < 1e-6, '%s: the walk with the scene hushed gives other places than the plain walk: %s' % (name, w)
    assert set(planks) | {'tide', 'shed'} <= set(w['hidden']), '%s: what does not carry the camera was not hidden while it walked: %s' % (name, w)
    assert not w['shown'], '%s: something that carries the camera was hidden: %s' % (name, w)
    assert w['after'], '%s: an object is not shown or hidden as before the walk' % name
assert E['veil']['off_also'] < 1e-6, E['veil']
assert E['keep']['places'] == E['keep']['asked'] == 36, E['keep']
h = E['hush']
assert h['held'] == sorted(planks + ['tide']) and sorted(h['state']) == sorted(planks + ['shed', 'tide']) and h['after'], h
print('walk hush: a camera carried along a pier (it rises %.2f m with the tide over %.1f m): wet\'s walk of %d steps and scatter\'s of %d give the plain '
      'walk\'s places (off by %.1e and %.1e m); the planks and the tide were hidden while they walked, nothing that carries the camera was, and '
      'the shed that was hidden before stayed hidden' % (E['rise'], E['along'], E['veil']['steps'], E['keep']['steps'], E['veil']['off'], E['keep']['off']))

PANE = root / 'walk_hush_pane.py'
PANE.write_text(r"""
import bpy, sys, json, math, hashlib
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0])
import wet
from flora import wind
if a[2] == 'plain':
    wet._hush = lambda keep: []                                 # the walk as it was: nothing is hidden
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
sc.frame_start, sc.frame_end, sc.render.fps = 1, 12, 24


def mesh(name, pts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


glass = mesh('pane', [(-0.2, 0, 0.9), (0.2, 0, 0.9), (0.2, 0, 1.2), (-0.2, 0, 1.2)], [(0, 1, 2, 3)])
glass.data.materials.append(wet.glass('pane_glass'))
arm = mesh('arm', [(-0.004, 0.002, 0), (0.004, 0.002, 0), (0.004, 0.002, 0.3), (-0.004, 0.002, 0.3)], [(0, 1, 2, 3)])
arm.location = (0, 0.003, 0.88)
for f, deg in ((1, -50), (4, -50), (9, 50), (12, 50)):
    arm.rotation_euler = (0, math.radians(deg), 0)
    arm.keyframe_insert('rotation_euler', frame=f)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
cam.location, cam.rotation_euler = (0, -0.5, 1.05), (math.radians(90), 0, 0)
sc.camera = cam
pts, faces = [], []
for i in range(80):                                             # the reeds outside: eighty blades of 1.5 m
    x = -4.0 + 0.1 * i
    faces.append(tuple(range(len(pts), len(pts) + 4)))
    pts += [(x, 4.0, 0.0), (x + 0.02, 4.0, 0.0), (x + 0.02, 4.0, 1.5), (x, 4.0, 1.5)]
reeds = mesh('reeds', pts, faces)
made = wind.sway([reeds], strength=0.6, gust=0.6, seed=2)
bpy.context.view_layer.update()
seen = []


def spy(*_):
    seen.append((int(sc.frame_current), round(float(sc.frame_subframe), 3), bool(reeds.hide_viewport),
                 bool(glass.hide_viewport or arm.hide_viewport or cam.hide_viewport)))


bpy.app.handlers.frame_change_post.append(spy)
res = wet.pane('W', glass, rain_mm_h=25, seed=2, camera=cam, wind=(0, -5, 0), warm=1.5, table=a[3],
               sweeps=[dict(arm=arm, a=(0, 0, 0.04), b=(0, 0, 0.28))], splashes=[dict(frame=3, at=(0.5, 0.6), size=0.3)])
bpy.app.handlers.frame_change_post.remove(spy)
me = res['object'].data
co = np.zeros(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get('co', co)
sha = lambda b: hashlib.sha256(b).hexdigest()[:16]
open(a[1], 'w').write(json.dumps(dict(
    sway=len(made), swayed=[m.name for m in reeds.modifiers], events=len(res['table']), table=sha(repr(res['table']).encode()),
    drops=len(me.vertices), places=sha(co.tobytes()), steps=len(seen), hidden=[s[:2] for s in seen if s[2]],
    movers_hidden=sum(1 for s in seen if s[3]), after=bool(reeds.hide_viewport), rows=res['table']),
    default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
print('WALK HUSH PANE MADE')
""")
runs = {}
for mode in ('hush', 'plain'):
    made = root / ('walk_hush_pane_%s.json' % mode)
    log = blend(PANE, kit(), made, mode, root / ('wet_' + mode))
    assert 'WALK HUSH PANE MADE' in log, log[-1500:]
    runs[mode] = json.loads(made.read_text())
h, p = runs['hush'], runs['plain']
assert h['sway'] == 1 and h['swayed'], 'the reeds must sway, or the scene is not the one asked about: %s' % h
halves = sum(1 for _, sub in h['hidden'] if abs(sub - 0.5) < 1e-3)
assert len(h['hidden']) >= 23 and halves >= 11, 'the reeds were not hidden at every step of the pane\'s walk (whole and half frames): %s' % h
assert not p['hidden'] and p['steps'] >= len(h['hidden']), p
assert h['movers_hidden'] == 0 and not h['after'], h


def apart(x, y):
    """How far two values of a table are apart: 0 for the same, a share for two numbers, inf for anything else that differs."""
    if isinstance(x, dict) and isinstance(y, dict):
        return max([0.0 if set(x) == set(y) else float('inf')] + [apart(x[k], y[k]) for k in x if k in y])
    if isinstance(x, list) and isinstance(y, list):
        return max([0.0 if len(x) == len(y) else float('inf')] + [apart(u, v) for u, v in zip(x, y)])
    number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if number(x) and number(y):
        return abs(x - y) / max(1.0, abs(x), abs(y))
    return 0.0 if x == y else float('inf')


# The drops and their places are compared to the bit. The table's rows are compared number by number: in one run of
# four on the pool the text of the two tables differed while events, drops and places were equal, so
# a number of a row may differ in its last digits between two runs of Blender; a walk that saw another scene would
# give other drops, other places or other rows, not a last digit.
rows_h, rows_p = h.pop('rows'), p.pop('rows')
off = apart(rows_h, rows_p)
differ = sum(1 for x, y in zip(rows_h, rows_p) if x != y)
same = [k for k in ('events', 'drops', 'places') if h[k] == p[k]]
assert len(same) == 3 and off <= 1e-3 and h['events'] > 0 and h['drops'] > 0, (
    'the pane made with the scene hushed is not the pane of the plain walk (rows apart by %g, %d rows differ): %s against %s' % (off, differ, h, p))
if differ:
    print('walk hush: %d rows of the two tables differ, by %.3g at most (%s)' % (
        differ, off, next((x, y) for x, y in zip(rows_h, rows_p) if x != y)))
print('walk hush: a pane with a blade and reeds that sway: the walk of %d steps (%d of them half frames) hid the reeds and none of the pane, the blade and '
      'the camera; the water is the plain walk\'s (%d events, %d drops, the same places)' % (len(h['hidden']), halves, h['events'], h['drops']))
print('PASS')
