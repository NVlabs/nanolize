# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The camera's exposure, from a CPU worker's receipts through the farm audit. No look after the farm."""
import sys
import time
from pathlib import Path

# Use the sandbox install throughout so fixture pins the same programs the worker runs.
harness = Path.home() / 'work/harness'
for name in ('node/pworker.py', 'kit/camlike.py', 'kit/timeaudit.py', 'kit/qc/temporal.py'):
    assert (harness / name).read_bytes() == (Path(sys.argv[1]) / name).read_bytes(), name
sys.argv[1] = str(harness)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import evidence
import fq
import qcheck

source = root / 'scene_s1.blend'
make = root / 'camera.py'
make.write_text("""
import bpy, sys
sys.path.insert(0, %r)
import camlike
sc = bpy.context.scene
sc.frame_end = 5
sc.render.engine = 'CYCLES'
sc.render.resolution_x, sc.render.resolution_y = 96, 54
sc.cycles.samples = 4
sc.cycles.use_denoising = False
camlike.apply(sc, kind='broadcast', process=False, shutter=0)
sc.view_settings.exposure = -.5
camlike._key(sc, [1, 2, 3, 4, 5], [.25, .25, 1.25, .25, .25])
bpy.ops.wm.save_as_mainfile(filepath=%r)
""" % (str(tree / 'kit'), str(source)))
blend(make)

farm = run / 'farm'
for sub in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs', 'late'):
    (farm / sub).mkdir(parents=True)
group = dict(sid='S1', frames=5, length=5, version='S1a', blend=str(source), sha256=evidence.digest(source), expect_s=1)
write(farm / 'plan.json', dict(groups=[group], time=True, created=time.time(), chunks=1, lost=[]))
write(farm / 'todo' / fq.chunk_name(0, 0, 5), dict(frames=list(range(1001, 1006)), group=[0, 'S1']))
write(farm / 'open', time.time())
blend(c2vtree.find('pworker.py', tree), '--farm', farm, '--wid', 'time', '--idle', '0', '--deadline', time.time() + 300)
evidence.farm(farm / 'out', [group], [96, 54])
expected = [-.25, -.25, .75, -.25, -.25]
assert [lib.read_json(farm / 'out' / ('%04d.json' % f))['camera_ev'] for f in range(1001, 1006)] == expected

write(root / 'contracts.json', dict(shots=[dict(id='S1', frames=5)]))
shutil.copyfile(farm / 'plan.json', root / 'plan.json')
shutil.copyfile(qcheck._frame_manifest(farm, 'time_farm'), root / 'frame_manifest.json')
(root / 'frames').symlink_to(farm / 'out')


def audit():
    subprocess.run([sys.executable, tree / 'kit/timeaudit.py', 'farm'], cwd=root, timeout=60, check=True)
    return lib.read_json(root / 'out/time/S1/audit.json')


r = audit()
assert r['coverage']['camera_frames'] == 5 and [t['camera_ev'] for t in r['timeline']] == expected
assert [t['d_camera_ev'] for t in r['timeline']] == [None, 0, 1, -1, 0]
assert any(x['kind'] == 'pump' and x['peak'] == 3 and x['measure']['source'] == 'camera_ev' for x in r['findings'])

# Exercise the post-pass report format with the same images. Only rows matching the actual pixels count.
post = root / 'S1.lensfilm.json'
rows = []
for f in range(1001, 1006):
    p = farm / 'out' / ('%04d.json' % f)
    rec = lib.read_json(p)
    write(p, dict(rec, look_id='test stock'))
    rows.append(dict(file='%04d.png' % f, sha256=rec['sha256'] if f != 1002 else 'stale'))
rows[2]['stops'] = 1.25
write(post, dict(frames=rows, view=dict(exposure=.25), look=dict(exposure=.5)))
assert [t['camera_ev'] for t in audit()['timeline']] == [.75, None, 1.5, .75, .75]
post.unlink()
for p in (farm / 'out').glob('*.json'):
    rec = lib.read_json(p)
    rec.pop('look_id')
    write(p, rec)

# A missing frame breaks the chain. The audit cannot infer a pulse across the gap.
(farm / 'out/1003.png').unlink()
r = audit()
assert r['coverage']['missing'] == [[3, 3]] and r['coverage']['camera_frames'] == 4
assert [t['d_camera_ev'] for t in r['timeline']] == [None, 0, None, 0] and not r['findings']
print('Camera exposure from five worker receipts and a gap on the farm passed')
