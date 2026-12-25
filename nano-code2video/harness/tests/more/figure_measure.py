# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Frame-by-frame figure diagnostics. A captured walker and one planted fault per measurement."""
import shutil

from _gfx import blend, data, py, root, run, tree

kit = tree / 'kit' / 'people'
lib = shutil.copytree(data / 'mocap', root / 'mocap')
run([py, kit / 'library.py', 'bake', lib])

checks = r'''
import json
import sys
import bpy
import numpy as np

folder, library, path = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, folder)
import figures, measure, mocap

figures.use_library(library)
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 31, 39
arm = figures.figure('Walker', 'walk_a', height=1.84, subdiv=0)
figures.walk(arm, [(1, 3), (2, -17)], 1, 48, ground=0.7)
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
arm = bpy.data.objects['Walker']
sc = bpy.context.scene
sc.frame_set(60, subframe=0.5)
rep = measure.check(arm, 1, 48)
assert (sc.frame_current, sc.frame_subframe) == (60, 0.5)
assert rep['frames'] == [1, 48] and [r['frame'] for r in rep['rows']] == list(range(1, 49))
assert set(rep['reference']['clips']) == {'walk_a', 'walk_b'}   # walk_load has an arm override
assert not rep['findings'] and not rep['unobserved'], rep['findings']
slide = max(row[side]['slip_mm'] or 0 for row in rep['rows'] for side in 'LR')
assert abs(slide - figures.measure_slide(arm, 1, 48)['max_mm']) < 0.1
figures.remove([arm])

# Planted controls for a standing figure. Set one fault at a time in world-delta keys.
arm = figures.figure('Ringer', height=1.64, subdiv=0)
figures.place(arm, (4, 2), heading_deg=65, ground=2)
n = sc.frame_end - sc.frame_start + 1
scale = 1.64 / 1.76
W = np.tile(np.eye(3), (n, len(mocap.NAMES), 1, 1))
root = np.tile(mocap.HEAD[0], (n, 1))
# FK respects other segment lengths without changing the default skeleton.
heads = mocap.HEAD.copy()
heads[mocap.IDX['forearm.L'], 0] += 0.05
assert np.allclose(mocap.fk(W, root, heads), heads) and np.allclose(mocap.fk(W, root), mocap.HEAD)
one = measure.check(arm, 33, 33)
assert one['reference'] is None and 'reference' in one['unobserved']
for metric in ('L.jump_m_s', 'R.slip_mm'):
    assert metric in one['unobserved']
assert one['rows'][0]['R']['slip_mm'] is None and one['rows'][0]['L']['jump_m_s'] is None
json.dumps(one, allow_nan=False)

def test(w=W, p=root, expect=()):
    d = dict(names=mocap.NAMES, fps=24, cyclic=0, root=p, velocity=np.zeros(3), quat=mocap.mat2quat(w))
    figures.set_action(arm, 'wait', frame_start=sc.frame_start, data=d)
    r = measure.check(arm)
    json.dumps(r, allow_nan=False)
    assert r['reference']['tags'] == ['stand', 'wait']
    # A bent knee here also lifts that foot above the floor.
    assert set(r['unobserved']) == {k[0] + '.slip_mm' for k in expect if k.endswith('knee_deg')}, r['unobserved']
    assert set(i['measure'] for i in r['findings']) == set(expect), (r['findings'], expect)
    assert set(x for row in r['rows'] for x in row['flags']) == set(expect)
    return r

test()
for side in 'LR':
    def ix(bone):
        return mocap.IDX[bone + '.' + side]
    def bent(bone, angle, towards):
        j = ix(bone)
        along = mocap._unit(mocap.TAIL[j] - mocap.HEAD[j])
        a = np.radians(angle)
        return mocap.minrot(along, np.cos(a) * along + np.sin(a) * towards)

    def fault(metric, angle, bones, towards=np.array([0., 1., 0.])):
        w = W.copy()
        for b in bones:
            w[:, ix(b)] = bent(b, angle, towards)
        key = side + '.' + metric
        r = test(w, expect=[key])
        assert r['findings'][0]['count'] == n
        assert abs(r['rows'][0][side][metric] - angle) < 0.01, r['rows'][0]

    fault('elbow_deg', 155, ['forearm', 'hand'])
    fault('knee_deg', 155, ['shin'])
    fault('wrist_dev_deg', 51, ['hand'])
    fault('wrist_dev_deg', -33, ['hand'])
    axis = mocap._unit(mocap.TAIL[ix('hand')] - mocap.HEAD[ix('hand')])
    palm = np.cross(axis, (0, 1, 0)) * (-1 if side == 'L' else 1)
    fault('wrist_flex_deg', 85, ['hand'], palm)
    fault('wrist_flex_deg', -77, ['hand'], palm)
    # A raised arm can be perfectly straight. Find the sustained posture, even with every joint in range.
    raised = W.copy()
    for b in ('upper_arm', 'forearm', 'hand'):
        raised[:, ix(b)] = bent(b, 120, np.array([0., 1., 0.]))
    report = test(raised, expect=[side + '.raised_s'])
    assert report['rows'][-1][side]['raised_s'] == n / 24 and report['rows'][0][side]['elbow_above_mm'] > 0

# A single vertical pop at 35. The velocity change is centred on 35, unknown at both ends.
pop = root.copy()
pop[4, 2] += 0.2
r = test(p=pop, expect=['L.jump_m_s', 'R.jump_m_s'])
assert all(i['frame'] == 35 and abs(i['value'] - 2 * 0.2 * scale * 24) < 0.001 for i in r['findings'])
assert r['rows'][0]['L']['jump_m_s'] is None and r['rows'][-1]['R']['jump_m_s'] is None

# Steady horizontal drift is only a slip. The magnitude includes the rig scale exactly once.
drift = root.copy()
drift[:, 0] += np.linspace(0, 0.05, n)
r = test(p=drift, expect=['L.slip_mm', 'R.slip_mm'])
assert all(i['frame'] == 39 and abs(i['value'] - 50 * scale) < 0.01 for i in r['findings'])
arm['people_action'] = 'walk_load'
r = measure.check(arm)
assert r['reference'] is None and 'no matching clip' in r['unobserved']['reference'] and 'raised_s' not in r['limits']
# Two rigs share one frame walk. Ground is per rig, even in the same report.
other = figures.figure('Other', height=1.87, subdiv=0)
figures.place(other, (0, 0), ground=1.25)
visited = []
def visit(scene, *args):
    visited.append(scene.frame_current)
bpy.app.handlers.frame_change_post.append(visit)
try:
    assert measure.check([]) == {}
    pair = measure.check([arm, other])
finally:
    bpy.app.handlers.frame_change_post.remove(visit)
assert visited == list(range(31, 40)) + [60], visited
assert pair['Ringer'] == r and pair['Other']['ground_m'] == 1.25
assert not pair['Other']['findings']
print('Planted faults found')
'''
out = blend(checks, kit, lib, root / 'walker.blend')
assert 'Planted faults found' in out
print('figure_measure ok: saved walk, bends, wrist, sustained elbow height, velocity jump, planted foot slip and missing data')
