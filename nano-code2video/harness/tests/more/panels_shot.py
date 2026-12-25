# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Read-outs through the real build: a set module makes them before any shot exists, build.py sets up the shot,
decides its motion blur by the contract and saves; the saved file, opened with scripts off, must show the data on
every frame of a 960-frame take, on the frames the farm adds at both ends, and in a second shot with earlier
frames before it and a shutter of its own. No render, no model, no network.

Holds B1 of the review of 2615b31 (a read-out made in a region kept frames 1 to 250 and no motion blur) and the
reading of a data folder as kit/channels.py writes it (channels.npz with rate, t0 and c_<name>)."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import root, tree, blend, kit

FPS, RATE, HANDLE = 24, 120, 2
SHOTS = [dict(id='S1', frames=960), dict(id='S2', frames=600, shutter=0.25)]
out = root / 'out'
(out / 'data').mkdir(parents=True)
shutil.copyfile(kit() / 'build.py', out / 'build.py')                  # as the scheduler puts it beside the modules
(out / 'contracts.json').write_text(json.dumps(dict(fps=FPS, shutter=0.5, handle=HANDLE, shots=SHOTS)))
(out / 'regions.json').write_text('[{"id": "R"}]')

# A data folder as the data package writes it: from one frame of margin and the handle before second 0 to as much
# after the last frame. `count` is the number of frames gone by, so frame f of a shot with B before it reads B + f - 1.
t0 = -(HANDLE + 1) / FPS
steps = int(round((sum(s['frames'] for s in SHOTS) + 2 * (HANDLE + 1)) / FPS * RATE)) + 1
t = t0 + np.arange(steps) / RATE
pose = np.stack([t, 2 * t, 100 + 3 * t, 0 * t, 0 * t, 0 * t], 1)
np.savez(out / 'data' / 'channels.npz', rate=np.float64(RATE), t0=np.float64(t0), c_count=t * FPS, c_pose=pose)
(out / 'data' / 'events.jsonl').write_text('')
(out / 'data' / 'META.json').write_text(json.dumps(dict(program='simulate.py', rate=RATE, t0=t0, steps=steps, covers=[t0, float(t[-1])])))

(out / 'base.py').write_text('''import json, os, bpy
CON = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'contracts.json')))
def build_base():
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y, s.render.fps = 320, 180, CON['fps']
    cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('cam'))
    s.collection.objects.link(cam)
    cam.location.z = 1
def setup_shot(sid):
    s = bpy.context.scene
    s.camera = bpy.data.objects['CAM']
    s.frame_start, s.frame_end = 1, [x['frames'] for x in CON['shots'] if x['id'] == sid][0]
''')
# The set: made while the scene still has Blender's own range of 1 to 250 and no motion blur, with no word about time.
(out / 'region_r.py').write_text('''import os, bpy
import numpy as np
from fitout import panels as pn
HERE = os.path.dirname(os.path.abspath(__file__))
z = np.load(os.path.join(HERE, 'data', 'channels.npz'))
COUNT = (z['c_count'], float(z['rate']), float(z['t0']))
def build():
    s = bpy.context.scene
    print('REGION sees frames', s.frame_start, s.frame_end, 'motion blur', s.render.use_motion_blur)
    pn.display('matrix', COUNT, fmt='{:d}', refresh_hz=0, cells=5, seen_m=3, name='R_count')
    pn.display('seg7', COUNT, fmt='{:d}', digits=4, refresh_hz=5, seen_m=3, name='R_five', at=(0.2, 0, 0))
    pn.display('gauge', COUNT, lo=0, hi=2000, response_hz=None, seen_m=3, name='R_needle', at=(0.4, 0, 0))
    lamp = pn.lamp(name='R_lamp', at=(0.6, 0, 0))
    pn.drive(lamp, COUNT, above=499.5)
''')
# The second shot: one line gives the set's read-outs this shot's place on the clock; one more read-out is made
# here from the data folder by the channel's name.
(out / 'shot_s2.py').write_text('''import os
from region_r import pn, HERE
def apply():
    shot = dict(id='S2', frames=600, before=960, fps=24, handle=2, led=True)      # what channels.shot(out, 'S2') gives
    pn.settle(shot=shot)
    pn.display('matrix', 'count', data=os.path.join(HERE, 'data'), shot=shot, fmt='{:d}', refresh_hz=0, cells=5, seen_m=3,
               name='S_count', at=(0, 0.2, 0))
''')

check = root / 'check.py'
check.write_text(r'''
import sys, json, os, bpy
import numpy as np
B, N, SHUTTER, kitdir, result = int(sys.argv[-5]), int(sys.argv[-4]), float(sys.argv[-3]), sys.argv[-2], sys.argv[-1]
sc = bpy.context.scene
bad, facts = [], {}


def cells(name):
    return sorted([c for c in bpy.data.objects[name].children if 'pn_cell' in c.keys()], key=lambda c: c['pn_cell'])


def pnv(ob, f):
    sc.frame_set(f)
    return list(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())['pnv'])


def shown(name, f):
    """What Blender itself evaluates for a dot-matrix read-out at a frame: no code of panels is used."""
    return ''.join(chr(32 + int(round(v[0]))) if v[3] > 0.5 else ' ' for v in (pnv(c, f) for c in cells(name)))


FRAMES = [-1, 0, 1, 250, 251, 500, N, N + 1, N + 2]
facts['file'] = dict(frames=[sc.frame_start, sc.frame_end], blur=bool(sc.render.use_motion_blur), shutter=round(sc.render.motion_blur_shutter, 4),
                     texts=len(bpy.data.texts), drivers=sum(len(o.animation_data.drivers) for o in bpy.data.objects if o.animation_data))
if facts['file'] != dict(frames=[1, N], blur=True, shutter=SHUTTER, texts=0, drivers=0):
    bad.append('the saved file: %s' % facts['file'])
for name in ('R_count', 'S_count'):
    if name not in bpy.data.objects:
        if name == 'R_count' or B:
            bad.append('%s is not in the file' % name)
        continue
    got = [shown(name, f).strip() for f in FRAMES]
    facts[name] = got
    wrong = [(f, g) for f, g in zip(FRAMES, got) if g != str(B + f - 1)]
    if wrong:
        bad.append('%s: at %s the file shows %s; the data says %s' % (name, [f for f, _ in wrong], [g for _, g in wrong], [B + f - 1 for f, _ in wrong]))
whole = [shown('R_count', f).strip() for f in range(1, N + 1)]
miss = [f for f, g in zip(range(1, N + 1), whole) if g != str(B + f - 1)]
if miss:
    bad.append('R_count: %d of %d frames of the shot do not show the data, the first at frame %d' % (len(miss), N, miss[0]))
# A refresh five times a second: on the middle of frame 25 (half the exposure each), and 1/120 s before the middle
# of frame 6 (inside an exposure of half a frame: a tenth; outside one of a quarter frame).
five = cells('R_five')[-1]
mix25, mix6 = pnv(five, 25)[2], pnv(five, 6)[2]
facts['five'] = [round(mix25, 4), round(mix6, 4)]
if abs(mix25 - 0.5) > 1e-4 or abs(mix6 - (0.9 if SHUTTER >= 0.4 else 1.0)) > 1e-4:
    bad.append('R_five: the shares of the reading at frames 25 and 6 are %s with a shutter of %s' % (facts['five'], SHUTTER))
lamp = [o for o in bpy.data.objects['R_lamp'].children_recursive if o.get('pn_part') == 'glow'][0]
lit = [pnv(lamp, f)[3] > 0.5 for f in (1, N)]
if lit != [B + 0 > 499.5, B + N - 1 > 499.5]:
    bad.append('R_lamp: lit at frames 1 and %d: %s' % (N, lit))

sys.path.insert(0, kitdir)
from fitout import panels as p
try:
    for name in ('R_count', 'S_count'):
        if name in bpy.data.objects:
            back = [p.read_back(bpy.data.objects[name], f).strip() for f in FRAMES]
            if back != facts[name]:
                bad.append('%s: read_back says %s, the file shows %s' % (name, back, facts[name]))
    needle = [round(p.read_back(bpy.data.objects['R_needle'], f), 2) for f in (1, 500, N)]
    if needle != [B + 0.0, B + 499.0, B + N - 1.0]:
        bad.append('R_needle: %s' % needle)
    facts['bake'] = p.note_of(bpy.data.objects['R_five']).get('bake')
    if not facts['bake'] or facts['bake'].get('shutter') != SHUTTER or facts['bake'].get('before') != B:
        bad.append('R_five does not say what it was baked for: %s' % facts['bake'])
    stale = p.stale(sc, handle=2)
    if stale:
        bad.append('the file is called stale: %s' % stale[:2])
    sc.render.motion_blur_shutter = 0.125                # another shutter than it was baked for must be seen
    facts['other_shutter'] = len(p.stale(sc, handle=2))
    sc.render.motion_blur_shutter = SHUTTER
    sc.frame_end = N + 400                               # and a shot longer than the data
    facts['longer'] = len(p.stale(sc, handle=2))
    sc.frame_end = N
    if not facts['other_shutter'] or not facts['longer']:
        bad.append('a wrong shutter or a longer shot is not seen: %s, %s' % (facts['other_shutter'], facts['longer']))
    if B:                                                # the data folder, by name: a component of a pose, a missing name
        folder = os.path.join(os.path.dirname(bpy.data.filepath), 'data')
        shot = dict(frames=N, before=B, fps=24, handle=2)
        d = p.display('seg7', 'pose[2]', data=folder, shot=shot, fmt='{:.1f}', digits=6, refresh_hz=0, seen_m=3)
        got = [float(p.read_back(d, f)) for f in (-1, 1, N)]
        want = [round(100 + 3 * (B + f - 1) / 24.0, 1) for f in (-1, 1, N)]
        if got != want:
            bad.append('pose[2] from the folder reads %s, the data says %s' % (got, want))
        for wrong in ('nothing', 'pose', 'pose[9]'):
            try:
                p.display('seg7', wrong, data=folder, shot=shot, seen_m=3)
                bad.append('the channel %r was accepted' % wrong)
            except (KeyError, ValueError):
                pass
        if os.path.isfile(os.path.join(kitdir, 'channels.py')):      # with the data package in the kit: its own reader
            import channels
            D = channels.load(folder)
            d = p.display('matrix', 'count', data=D, shot=shot, fmt='{:d}', refresh_hz=0, cells=5, seen_m=3)
            if [int(p.read_back(d, f)) for f in (1, N)] != [int(round(float(D.frame('count', f, 24, B)))) for f in (1, N)]:
                bad.append('a read-out does not show what channels.frame gives')
            facts['channels'] = True
except Exception as e:
    bad.append('%s: %s' % (type(e).__name__, str(e)[:300]))
json.dump(dict(bad=bad, facts=facts), open(result, 'w'))
''')

failures = []
for sid, before, frames, shutter in (('S1', 0, 960, 0.5), ('S2', 960, 600, 0.25)):
    log = blend(out / 'build.py', '--shot', sid, '--save', cwd=out)
    said = [line for line in log.splitlines() if line.startswith(('REGION', 'BUILD shot', 'BUILD R', 'PANELS')) or 'Error' in line]
    result = root / ('result_%s.json' % sid)
    blend(check, before, frames, shutter, kit(), result, src=out / ('scene_%s.blend' % sid.lower()))
    got = json.loads(result.read_text())
    failures += ['%s: %s' % (sid, b) for b in got['bad']] + ['%s build: %s' % (sid, line) for line in said if 'FAILED' in line or 'Error' in line]
    print(sid, '|', '; '.join(said[:4]))
    print(sid, 'frames', got['facts'].get('R_count'), 'shares', got['facts'].get('five'), 'bake', got['facts'].get('bake'))
assert not failures, '\n'.join(failures)
print('PASS')
