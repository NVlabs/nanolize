# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The burst of a locked shot and its motion view, with real Blender on a CPU (the fixture of tests/core), no model,
no GPU.

Two versions of one shot are locked: in both a box travels slowly among small things that stand still; in the
second the camera also jumps a few hundredths of a metre from frame to frame, which no still of the lock and no
strip of four moments can show. The task revise.py starts for a note about movement (kit/burst.py on the lock's
saved file) renders the same nine consecutive frames of each at half size with the file's motion blur, measures
them and leaves the view and the numbers; the scheduler admits them as evidence. The steady version measures as
steady, the trembling one as trembling in most of the picture, in pixels of the full frame; the lock's own folder
is not touched and stays valid evidence. What a judge of the motion view is told carries the numbers of both."""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

s = module()
shots = scene(s)
STEADY = """
import bpy, random
def apply():
    box = bpy.data.objects['BOX_test']
    box.scale = (0.4, 0.4, 0.4)
    box.location.x = -0.3
    box.keyframe_insert('location', frame=1)
    box.location.x = 0.3
    box.keyframe_insert('location', frame=9)
    mat, rnd = bpy.data.materials['bright'], random.Random(3)
    for i in range(48):                               # small things all over the frame: something to measure in every region
        bpy.ops.mesh.primitive_cube_add(size=rnd.uniform(0.06, 0.22), location=(rnd.uniform(-1.9, 1.9), rnd.uniform(-1.1, 1.1), rnd.uniform(-0.6, 0.3)),
                                        rotation=(0, 0, rnd.uniform(0, 1.5)))
        bpy.context.object.data.materials.append(mat)
"""
TREMBLE = STEADY + """    cam = bpy.data.objects['CAM_S1']
    for f, x in enumerate([0, .03, -.025, .03, -.035, .02, -.03, .035, -.02], 1):
        cam.location.x, cam.location.y = x, 0.4 * x
        cam.keyframe_insert('location', frame=f)
"""


def locked(name, module_text):
    con = dict(shots=[dict(shots[0])], resolution=[256, 144], fps=24, shutter=0.5)
    for d in (s.HAND, s.SET):
        write(d / 'contracts.json', con)
    m = deliver(s, name)
    m.write_text(module_text)
    record(s.S / name, kind='codex')
    capped_lock(s, [m], name)
    v = s.locked(name, 'S1')
    assert v['valid'], logs(s.S / ('lock_' + name))
    return v


def prints(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(folder).rglob('*')) if p.is_file()}


rv = s.REVISE
got = {}
for name, text in (('S1a', STEADY), ('S1b', TREMBLE)):
    v = locked(name, text)
    before = prints(v['dir'])
    task = rv.motion_task(name, 'S1', v, 'wide')
    assert task == 'mv_' + name and rv.motion_of(name) is None           # nothing before the task has ended
    j = lib.read_json(s.RUN / 'tasks' / (task + '.json'))
    assert j['ngpu'] == 1 and not j.get('excl') and j['ro'] == ['%s:src' % Path(v['blend']).parent], j
    out = execute(s.S / task)
    b = rv.motion_of(name)
    assert b and Path(b['dir']) == s.S / task / 'work' / 'out' and s.view_file(b['dir'], 'motion', 9).is_file(), (b, logs(s.S / task))
    m = b['motion']
    assert m['shot_frames'] == [1, 9] and m['pairs'] == 8 and m['percent'] == 50 and m['blur'] is True and m['size'] == [128, 72] and m['scale'] == 2.0, m
    assert sorted(p.name for p in (out / 'check').glob('burst_f*.png')) == ['burst_f%03d.png' % f for f in range(1, 10)]
    assert prints(v['dir']) == before and s.locked(name, 'S1')['valid'], 'the burst changed the lock it read'
    got[name] = b
a, b = got['S1a']['motion'], got['S1b']['motion']
assert a['measured'] >= 6 and b['measured'] >= 6, (a['measured'], b['measured'])
assert a['median_rms'] < 0.6 and b['median_rms'] > 2.0 and b['median_rms'] > 5 * a['median_rms'], (a['median_rms'], b['median_rms'], a['most'], b['most'])
assert b['most']['reversals_per_s'] >= 12 and b['least']['rms'] > a['median_rms'], (b['most'], b['least'])
# what the record keeps and what a judge is told
import revise  # noqa: E402
n = revise.motion_numbers(b)
assert set(n) == {'shot_frames', 'percent', 'blur', 'shutter', 'of', 'measured', 'above_seen', 'seen_px', 'most', 'middle', 'least', 'median_rms', 'change'}, n
# the same task followed the scene over every frame, without a render (kit/track.py): points in all twelve regions, nine frames each. A shot
# of nine frames is too short to say what its movement is over the whole shot, so the question of the judges is the one of the burst alone
for name in ('S1a', 'S1b'):
    t = lib.read_json(Path(got[name]['dir']) / 'check' / 'track.json')
    assert t['frames'] == 9 and t['first'] == 1 and t['size'] == [256, 144] and len({c['cell'] for c in t['cells']}) == 12 and all(len(c['path']) == 9 and c['pick'] in ('near', 'far') for c in t['cells']), t
    assert any(c['thing'] for c in t['cells']) and 'whole' not in got[name]['motion'] and 'whole_error' not in got[name]['motion'], got[name]['motion'].get('whole_error')
ta, tb = (lib.read_json(Path(got[k]['dir']) / 'check' / 'track.json') for k in ('S1a', 'S1b'))
jumps = lambda t: sorted(max(abs(c['path'][i + 1][0] - 2 * c['path'][i][0] + c['path'][i - 1][0]) for i in range(1, 8)) for c in t['cells'] if all(c['path']))
jump = lambda t: jumps(t)[len(jumps(t)) * 3 // 4]      # a point of the upper quarter: far points stand still under a camera that shifts, and a point
assert jump(ta) < 0.5 and jump(tb) > 3 * max(jump(ta), 0.3), (jumps(ta), jumps(tb))      # close to the camera bends its path in a steady move too
assert n['seen_px'] == 0.256 and b['above_seen'] >= b['measured'] - 1 and a['above_seen'] <= 2, (a['above_seen'], b['above_seen'], b['measured'])
text = s.lock_view(9, 'motion', got['S1a'], got['S1b'])
assert 'the same 9 consecutive frames (1 to 9 of the 9 of the shot) were rendered at 128 x 72' in text and 'pixels of the full 256 x 144 frame' in text, text
assert 'Measured in LEFT: %d of the 12 regions could be measured, and %d of them jump 0.3 px rms or more; the region in the middle of them (%s) jumps %.1f px rms' % (
    a['measured'], a['above_seen'], a['middle']['region'], a['middle']['rms']) in text, text
assert 'Measured in RIGHT: %d of the 12 regions could be measured, and %d of them jump 0.3 px rms or more; the region in the middle of them (%s) jumps %.1f px rms' % (
    b['measured'], b['above_seen'], b['middle']['region'], b['middle']['rms']) in text, text
assert 'the region that jumps most (%s) %.1f px rms' % (b['most']['region'], b['most']['rms']) in text, text
# a burst that fails leaves nothing that is taken for evidence
v = s.locked('S1a', 'S1')
task = rv.motion_task('S1x', 'S1', dict(v, blend=str(Path(v['blend']).with_name('scene_none.blend'))), 'wide')
execute(s.S / task, ok=False)
assert rv.motion_of('S1x') is None
print('motion_burst ok: steady %.2f px rms in the middle region (most %.2f), trembling %.2f (most %.2f, %.0f turns a second)'
      % (a['median_rms'], a['most']['rms'], b['median_rms'], b['most']['rms'], b['most']['reversals_per_s']))
