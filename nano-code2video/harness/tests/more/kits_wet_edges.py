# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The faults a review found in the wet kit at ab45936, each held by a check that fails there: what binds a saved
simulation to its table, tables and archives that appear whole or not at all, a simulation made again from the
events alone, the water balance of hollows, a blade's own history, the last partial step, thrown water as one
sheet, a throw late in a long shot, the flux on a turned pane, rain kept out of rooms, transparent bounces kept,
materials of other objects left alone, sticks that follow the shutter, sides with a shifted lens, uneven scale refused, rings counted as
the shader makes them, a piece that begins just after a frame; and of the second review: no speed at which
nothing moves on a raked pane, small drops that creep, strength that does not run into its top, the impacts as a
small file with the blade's time on each swept drop, the mass of the rain as channels, a shot that may not make
water other than the events name, the drops of a moving pane as one mesh in the pane's own frame."""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *
import numpy as np
sys.path.insert(0, str(tree / 'kit'))
import wet

errors = []


def check(ok, message):
    if not ok:
        errors.append(message)


# (Whether a scene is told of the card is decided where the packages are joined: config `kit_cards`. Not held here.)

# An unchanged table must reject a different clock or a different placement.
ch = wet.chart_flat(.2, .2)
d = wet.simulate(ch, 1, wind=(0, -5, 0), warm=0)
assert len(d.events) > 5
folder = root / 'water'
p = Path(wet.save(d, folder, 'W'))
events = d.table(pane='W')
(folder / 'events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in events))
assert wet.load(folder, 'W').digest() == d.digest()
with np.load(p) as z:
    data = dict(z)
for key, value in [('t0', np.array(2.)), ('chart_P', ch.P + 1),
                   ('stats', np.frombuffer(json.dumps(dict(d.stats, contact_deg=100)).encode(), np.uint8))]:
    np.savez_compressed(p, **dict(data, **{key: value}))
    try:
        wet.load(folder, 'W')
        errors.append('loaded different ' + key)
    except ValueError:
        pass


def fail():
    yield events[0]
    raise InterruptedError()


wet.save_table(folder, 'W', events)
try:
    wet.save_table(folder, 'W', fail())
except InterruptedError:
    pass
check(wet.table(folder, 'W') == events, 'partial table replaced complete table')
wet.save(d, folder, 'W')
old = p.read_bytes()


def partial(path, **kw):
    if hasattr(path, 'write'):
        path.write(b'partial')
    else:
        Path(path).write_bytes(b'partial')
    raise InterruptedError()


with patch.object(wet.np, 'savez_compressed', partial):
    try:
        wet.save(d, folder, 'W')
    except InterruptedError:
        pass
check(p.read_bytes() == old, 'partial archive replaced complete archive')

z = np.full((10, 10), .01)
z[1:-1, 1:-1] = 0
bs = wet.basins(z, .1, amount=4)['basins']
check(len(bs) == 1 and abs(bs[0]['depth'] - .004) < 1e-9, 'lost direct rain in flat pit')
check(wet.rain_density(0) == 0, 'nonzero rain at zero rate')


def blade(a, b, t):
    xs = (a, a, b, b)
    return dict(t=[0, t, t+.2, 1], a=[[x, 0] for x in xs], b=[[x, .4] for x in xs])


level = wet.chart_flat(.5, .4, right=(-1, 0, 0), up=(0, 1, 0))
counts = []
for sweeps in ([blade(.26, .49, .6)], [blade(.26, .49, .6), blade(.01, .2, .05)]):
    trial = wet.simulate(level, 1, seed=7, warm=2, sweeps=sweeps)
    x = trial.state(0)[0]
    counts.append(int(((x > .27) & (x < .48)).sum()))
check(counts[0] > 100 and counts[0] == counts[1], 'parked blade cleared by another blade')

trial = wet.simulate(level, 9/24, rate=60, warm=0, rain_mm_h=20)
check(trial.stats['arrivals'] == trial.stats['drops_shown'] == len(trial.events), 'lost partial final step')
# Thrown water is one sheet whose thickness has a history: no patches that begin again at every junction.
trial = wet.simulate(level, 1, warm=0, rain_mm_h=0, splashes=[dict(t=.2, at=(.5, .5), size=.2)])
tiles = getattr(trial, 'skin', None) and trial.skin.get('tiles')
check(not (trial.seg['kind'] == wet.SHEET).any() and tiles is not None, 'thrown water is patches, not a sheet')
if tiles is not None:
    water = tiles[..., 0].astype(float).reshape(len(tiles), -1).sum(1)
    top = int(water.argmax())
    check(water[top] > 0 and (np.diff(water[top:]) <= 1e-3 * water[top]).all(), 'the sheet gains water after it has arrived')
# Water thrown long after the first throw is shown as well: a stretch of frames is kept from each throw on, and
# none for the seconds between them, so the second throw of a long shot is not lost to the first one's frames.
trial = wet.simulate(level, 12, warm=0, rain_mm_h=0, splashes=[dict(t=.2, at=(.5, .5), size=.2), dict(t=10., at=(.5, .5), size=.2)])
sk = getattr(trial, 'skin', None) or {}
rows = np.asarray(sk.get('starts', np.zeros((0, 2))), float)
kept = np.asarray(sk.get('tiles', np.zeros((0, 1, 1, 3))), float)
late = int(rows[1:, 1].sum())
check(len(rows) == 2 and int(rows[1, 0]) == 10 * 24 - 1 and int(rows[:, 1].sum()) == len(kept) and late > 3
      and kept[-late:, ..., 0].max() > 0.05 and [e['kind'] for e in trial.events].count('splash') == 2,
      'water thrown ten seconds after the first throw is in the table and not on the pane')
check(len(rows) == 2 and kept[0, ..., 0].max() == 0 and kept[-late, ..., 0].max() == 0 and kept[1 - late:, ..., 0].max() > 0.05,
      'thrown water lies on the pane before it is thrown')
once = wet.simulate(level, 1, warm=0, rain_mm_h=0, splashes=[dict(t=.2, at=(.5, .5), size=.2)])
check(once.skin is not None and 'starts' not in once.skin, 'one throw is kept as more than one stretch of frames')
trial = wet.simulate(level, 1, warm=0, rain_mm_h=0, splashes=[dict(t=.2, at=(.5, .5), strength=0), dict(t=3., at=(.5, .5))])
check(len(trial) == 0 and getattr(trial, 'skin', 1) is None and not trial.events, 'a throw of no strength, or after the shot, still covers the pane')

# On a pane raked 30 degrees from level that heads into the rain: at 18 m/s the large drops climb (there was a
# band of speeds, 13 to 22 m/s, in which nothing moved); at 100 km/h the small ones creep, they do not race.
c30, s30 = np.cos(np.radians(30)), np.sin(np.radians(30))
raked = lambda: wet.chart_flat(.3, .3, origin=(-.15, 0, 0), right=(1, 0, 0), up=(0, -c30, s30))
mid = wet.simulate(raked(), 1.5, rain_mm_h=15, seed=2, speed=(0, 18, 0), warm=6)
q = mid.seg
up = (q['run'] > .5) & (q['hy'] > .3) & (q['speed'] > .002)
check(up.sum() > 5, 'nothing climbs the pane at 18 m/s: %d pieces' % up.sum())
fast = wet.simulate(raked(), 1.5, rain_mm_h=8, seed=2, speed=(0, 27.8, 0), warm=3)
q = fast.seg
small = (q['run'] > .5) & (q['speed'] > 0) & (q['r0'] < .001)
check(small.sum() == 0 or np.median(q['speed'][small]) < .04, 'small drops race up the pane at %.3f m/s' % (np.median(q['speed'][small]) if small.any() else 0))
hard = [e['strength'] for e in fast.events if e['kind'] == 'drop']
check(len(hard) > 500 and max(hard) < 1 and all('speed' in e and e['speed'] > 5 for e in fast.events if e['kind'] == 'drop'),
      'strength runs into its top at speed, or the table does not say how fast a drop comes at the glass')

# The events alone make the same water again: a build that is handed events.jsonl and nothing else.
arc = wet.sweep_arc((.25, 0.), (.05, .3), lambda t: 1.57 + 1.0 * np.cos(4.2 * t), seconds=1.1)
made = wet.simulate(wet.chart_flat(.5, .4, right=(-1, 0, 0), up=(0, 1, 0)), 1, seed=5, warm=1, rain_mm_h=20, surface='filmed',
                    sweeps=[arc], splashes=[dict(t=.3, at=(.4, .5), size=.3)], speed=(0, 20, 0))
made.t0 = 1 / 3
alone = root / 'alone'
alone.mkdir()
(alone / 'events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in made.table(pane='R', recipe=True)))
back = wet.load(alone, 'R')
# what the sound is made from: every impact as a row, the blade's time on what it took, and the rain's mass as channels
made.t0 = 1 / 3
H = wet.hits(made, pane='R')
drops_ = [e for e in made.table(pane='R') if e['kind'] == 'drop']
check(set(wet.HIT_COLUMNS) <= set(H) and len(H['t']) == len(drops_) > 100 and H['t'].dtype == np.float64 and (np.diff(H['t']) >= 0).all()
      and abs(H['t'][0] - drops_[0]['t']) < 1e-9, 'the impacts are not the table\'s drops on the scene clock')
took = np.isfinite(H['swept'])
check(took.sum() > 20 and (H['swept'][took] >= H['t'][took] - 1e-3).all() and (~took).sum() > 20 and len(H['wipes']) >= 1 and H['wipes'].shape[1] == 9
      and len(H['splashes']) == 1, 'the impacts do not say which drops a blade took, and when')
hp = Path(wet.save_hits(made, alone, 'R'))
check(hp.name == 'wet_R_hits.npz' and hp.stat().st_size < 60 * len(drops_), 'the file of impacts is not small: %d bytes for %d drops' % (hp.stat().st_size, len(drops_)))
# a data folder is compared by its bytes: the kept files are the same bytes each time, and where the data's module is
# at hand both are described for it
import types, zipfile
first = hp.read_bytes()
wet.save_hits(made, alone, 'R')
with zipfile.ZipFile(hp) as z:
    check({i.date_time for i in z.infolist()} == {(1980, 1, 1, 0, 0, 0)} and hp.read_bytes() == first, 'the file of impacts has other bytes each time it is written')
said, stub = [], types.ModuleType('channels')
stub.about = lambda folder, name, what, clock=None, columns=None, units=None, fixed=False: said.append((name, clock, columns, units))
kept = alone.parent / 'kept'
with patch.dict(sys.modules, {'channels': stub}):
    sp = Path(wet.save(made, kept, 'r'))
with zipfile.ZipFile(sp) as z:
    check({i.date_time for i in z.infolist()} == {(1980, 1, 1, 0, 0, 0)}, 'the kept simulation carries the time of day')
check([x[0] for x in said] == ['wet_r.npz', 'wet_r_hits.npz'] and said[1][1] == {'column': 't'} and set(said[1][2]) == set(H) == set(said[1][3])
      and wet.load(kept, 'r').digest() == made.digest(), 'the kept files are not described for the data folder: %s' % [x[:2] for x in said])
back.stats['took'] = made.stats.get('took', 0.0) + 1.0     # another run on another machine: the water is the same
check(Path(wet.save(back, alone.parent / 'kept2', 'r')).read_bytes() == sp.read_bytes(), 'two runs of one simulation keep other bytes')
ch = made.channels(48, 60, t0=0.25)
check(sorted(ch) == ['rain_power', 'rain_rate'] and ch['rain_rate'].shape == (60, 2)
      and abs(ch['rain_rate'].sum() / 48 - sum(1 for e in drops_ if 0.25 <= e['t'] < 1.5)) < 2, 'the channels do not hold the rain of the table')
few = made.table(pane='R', heard_mm=3.0)
check(few[0]['kind'] == 'wet' and all(e['size'] >= 3 for e in few if e['kind'] == 'drop') and len(few) < len(drops_) / 5
      and sum(1 for e in few if e['kind'] in ('wipe', 'splash')) >= 2, 'the events heard singly')
check(back.digest() == made.digest() and back.t0 == made.t0 and len(back) == len(made) > 100, 'the recipe gives other water')
rows = [json.loads(x) for x in (alone / 'events.jsonl').read_text().splitlines()]
rows[0]['recipe']['args']['seed'] = 6
(alone / 'events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in rows))
try:
    wet.load(alone, 'R')
    errors.append('a changed recipe passes for the water the events name')
except ValueError:
    pass
try:
    wet.load(alone, 'other')
    errors.append('a pane the folder does not know is loaded')
except FileNotFoundError:
    pass

z = np.full((6, 9), .1)
z[1:5, 1:4], z[1:5, 5:8] = 0., .04
lv = wet.basins(z, .02, level_fn=lambda b: b['floor'] + .01)['level']
verts, faces, depth = wet._water_sheet(0, 0, .02, z, lv)
check(len(faces) == 40 and np.ptp(verts[faces, 2], axis=1).max() < 1e-8, 'shore joins different levels')
check(len(np.unique(verts[:, 2])) == 2 and np.all(depth >= 0), 'wrong water levels')
v, f, _ = wet._water_sheet(0, 0, .02, z, np.full_like(z, np.nan))
check(v.shape == (0, 3) and f.shape == (0, 4), 'empty water mesh')
with patch.object(sys, 'argv', ['blender', '-P', str(root / 'build.py'), '--', '--shot', 'MISSING']):
    try:
        wet._shot()
        errors.append('missing clock accepted')
    except ValueError:
        pass

# Rotating an upright pane and the wind together should preserve the incident flux.
incident = []
for yaw in (0., np.pi/4):
    c, s0 = np.cos(yaw), np.sin(yaw)
    window = wet.chart_flat(.5, .4, right=(c, s0, 0.))
    d0 = wet.simulate(window, 1, wind=(60*s0, -60*c, 0.), spatter=0, warm=0)
    incident.append(d0.stats['arrivals'])
check(incident[0] == incident[1] > 7000, 'diagonal wind exceeds the candidate bound')

script = root / 'rain.py'
script.write_text(r"""
import bpy, sys, json, os
import numpy as np
path, output = sys.argv[-2:]
os.chdir(os.path.dirname(output))
sys.path.insert(0, path)
import wet
sc = bpy.context.scene
sc.render.fps = 30
sc.frame_end = 15
sc.render.use_motion_blur = True
cam = sc.camera
cam.location = (0, 0, 0)
cam.rotation_euler = (0, 0, 0)
room = bpy.data.objects['Cube']
bpy.context.view_layer.update()
had = sc.cycles.transparent_max_bounces
v = wet.veil('V', cam, max_count=5000, reach=2, shelter=[room], seed=11)
data = dict(bounces=sc.cycles.transparent_max_bounces - had, sheets=len(v['sheets']))
for f in (1, 7, 15):
    sc.frame_set(f)
    points = np.array([tuple(i.matrix_world.translation) for i in bpy.context.evaluated_depsgraph_get().object_instances
                       if i.is_instance and i.parent and i.parent.original == v['object']])
    data[str(f)] = [len(points), int((np.abs(points) < 1).all(axis=1).sum()), int((np.abs(points) > 1.98001).any(axis=1).sum())]
other = room.copy()
sc.collection.objects.link(other)
original = other.material_slots[0].material
wet.wetten(room, copy=True)
data['isolated'] = other.material_slots[0].material == original and room.material_slots[0].material != original
cloth = bpy.data.materials.new('cloth')
wet.wetten(cloth, 0)
data['dry'] = not cloth.get('wet') and len(wet.wetten(cloth, .8)) == 1
bpy.ops.mesh.primitive_plane_add(size=.4)
glass = bpy.context.object
room.keyframe_insert('location', frame=1)
room.location.x = .1
room.keyframe_insert('location', frame=10)
try:
    res = wet.pane('W', glass, sweeps=[dict(arm=room, a=(0, y, 0), b=(0, y+.12, 0)) for y in (-.15, .02)],
                   warm=0, frames=(1, 10), table=False)
    data['two'] = res['stats']['wipes']
    data['skin'] = sc.cycles.transparent_max_bounces - had
except ValueError as exc:
    data['two'] = str(exc)
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from pathlib import Path

sc.render.use_motion_blur = False
def length(shutter):
    sc.render.motion_blur_shutter = shutter
    sc.frame_set(7)
    a = [i.matrix_world.col[2].length for i in bpy.context.evaluated_depsgraph_get().object_instances
         if i.is_instance and i.parent and i.parent.original == v['object']]
    return float(np.median(a))


data['shutter'] = length(.125) / length(.5)
dry = wet.veil('off', cam, rain_mm_h=0)
data['norain'] = dry['count'] == len(dry['sheets']) == 0
glass.location.z = -1
cam.data.shift_x = .25
sc.frame_set(1)
d0 = wet.pane('test', glass, wind=(0, 0, 10), camera=cam, warm=0, table=False)
d = d0['drops']
err = []
for e in d0['table']:
    if e['kind'] == 'drop':
        p, _ = d.chart.at(e['u'] * d.chart.W, e['v'] * d.chart.H)
        ref = 2 * world_to_camera_view(sc, cam, glass.matrix_world @ Vector(p)).x - 1
        if abs(ref) < 1:
            err.append(abs(e['side'] - ref))
data['shift'] = [len(err), max(err)]
folder = str(Path(output).parent / 'archive')
wet.save(d, folder, 'test')
omit = next(e['id'] for e in d0['table'] if e['kind'] == 'drop')
res = wet.pane('test', glass, camera=cam, drops=folder, skip=[omit], table=folder)
data['saved'] = bool(res['file']) and wet.table(folder, 'test') == res['table'] and not any(
    e.get('id') == omit and e['kind'] == 'drop' for e in res['table'])
try:
    wet.pane('test', glass, drops=folder, frames_before=90, table=False)
    data['late'] = False
except ValueError as exc:
    data['late'] = 'cover' in str(exc)
# a shot that makes its own water while the scene's events name another water for the pane
os.makedirs('out/data', exist_ok=True)
open('out/data/events.jsonl', 'w').write(json.dumps(dict(t=0.0, kind='wet', pane='own', digest='another', drops=1, seconds=1.0)) + '\n')
try:
    wet.pane('own', glass, warm=0, table=False)
    data['own'] = False
except ValueError as exc:
    data['own'] = 'drops=' in str(exc)
os.remove('out/data/events.jsonl')
# a pane that moves: the drops are one mesh in its own frame, not instances
glass.keyframe_insert('location', frame=1)
glass.location.y += 5
glass.keyframe_insert('location', frame=15)
mv = wet.pane('mv', glass, warm=1, table=False)['object']
sc.frame_set(5)
ev = mv.evaluated_get(bpy.context.evaluated_depsgraph_get())
data['one'] = [sum(1 for i in bpy.context.evaluated_depsgraph_get().object_instances if i.is_instance and i.parent and i.parent.original == mv),
               len(ev.data.vertices), bool(mv.cycles.use_deform_motion), 'wet_dirty' in ev.data.attributes]
glass.animation_data_clear()
glass.location.y -= 5
glass.scale.x = 2.
try:
    wet.pane('scale', glass, warm=0, table=False)
    data['scale'] = False
except ValueError as exc:
    data['scale'] = 'scale' in str(exc)

m = bpy.data.materials.new('rings')
m.use_nodes = True
nt = m.node_tree
xy = nt.nodes.new('ShaderNodeTexCoord').outputs['Generated']
clock = nt.nodes.new('ShaderNodeValue').outputs[0]
_, flux = wet._rings(nt, xy, clock, 8, 3)
scales = [n.inputs['Scale'].default_value.x for n in nt.nodes if n.type == 'MAPPING']
periods = [l.to_node.inputs[1].default_value for l in clock.links]
assert len(scales) == len(periods) and len(scales) >= 2      # however many layers of cells carry them
data['flux'] = sum(scale**2 / period for scale, period in zip(scales, periods)) / flux
# Place one short trajectory immediately after frame 2. It is still alive at frame 3.
glass.scale.x = 1.
sc.frame_set(1)
one = wet.Drops(d.chart, {k: a[:1].copy() for k, a in d.seg.items()}, [], d.stats.copy())
one.seg['t0'][0] = 1/30 + .000010
one.seg['t1'][0] = 2/30 + .000010
one_ob = wet.pane('one', glass, drops=one, table=False)['object']
data['centers'] = []
for f in (1, 2, 3, 4):
    sc.frame_set(f)
    data['centers'].append(sum(1 for i in bpy.context.evaluated_depsgraph_get().object_instances
                               if i.is_instance and i.parent and i.parent.original == one_ob))
json.dump(data, open(output, 'w'))
""")
file = root / 'check.json'
blend(script, kit(), file)
data = json.loads(file.read_text())
print(data)
for f in (1, 7, 15):
    n, inside, outside = data[str(f)]
    check(n > 3000 and inside == outside == 0, 'wrong rain mask at frame %d' % f)
check(data['sheets'] > 0 and data['bounces'] >= data['sheets'] + 1, 'too few transparent bounces for the far sheets')
check(data.get('skin', 0) >= data['bounces'] + 2, "no transparent bounces kept for the pane's skin")
check(data['isolated'], 'wet copy changed another object')
check(data['dry'], 'zero wetness prevents subsequent treatment')
check(data['two'] == 2, 'two blades on one arm')
# a quarter of the shutter, a quarter of the stick; not to the last digit, because a longer stick reaches into the
# camera's clear space from further off and is left out, so the two medians are of nearly the same drops
check(abs(data['shutter'] - .25) < 1e-3, 'sticks ignore the resolved shutter')
check(data['norain'], 'veil left at zero rain')
check(data['shift'][0] > 50 and data['shift'][1] < .00051, 'camera shift ignored in table')
check(data['saved'], 'no filtered table on explicit replay request')
check(data['late'], 'shot outside saved simulation')
check(data['scale'], 'nonuniform scale used as uniform')
check(data['own'], 'a shot shows water of its own where the events name another')
check(data['one'][0] == 0 and data['one'][1] > 1000 and not data['one'][2] and data['one'][3], 'the drops of a moving pane are instances: %s' % data['one'])
check(abs(data['flux'] - 1) < 1e-5, 'ring rate disagrees with shader')
check(data['centers'] == [0, 0, 1, 0], 'ten microseconds after a center rounded into that frame')
assert not errors, errors
print('PASS')
