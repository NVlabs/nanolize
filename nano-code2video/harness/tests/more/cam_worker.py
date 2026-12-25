# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A shot filmed by a small camera whose keyed exposure is far from zero, through the real build, lock, farm worker
and pass after the farm, on a CPU: the worker's own check sees the frame at the exposure the file keys (at -3 stops
the stripped frame is white all over, and the worker threw every frame away before it wrote an EXR), the EXR stays
scene-linear, the pass finishes the shot as its camera and says so; and a lock whose camera is broken (a meter that
fails, another projection, a focus that was changed, the compositor switched off) is not valid."""
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *
import evidence
import fq
import lookfarm

s = module()
s.CFG.update(camera_kind='action')
shot = dict(scene(s)[0], camera_kind='action', lens_mm=16, protect=['aperture'])
res = [256, 144]
cfg = dict(res=res, frames=9, camera_kind='action', film_look='none', film_look_jobs=1)
write(run / 'config.json', cfg)
for dest in (s.HAND, s.SET):
    write(dest / 'contracts.json', dict(shots=[shot], resolution=res, fps=24))


def lock(name, body):
    m = deliver(s, name)
    m.write_text("import bpy, sys\nsys.path.insert(0, %r)\nimport camlike\ndef apply():\n    sc = bpy.context.scene\n" % str(kit()) + body)
    record(s.S / name, kind='codex')
    d = capped_lock(s, [m], name)
    return s.locked(name, 'S1'), lib.read_json(d / 'work/out/check/check.json')


v, chk = lock('S1a', """
    bg = sc.world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (1, 1, 1, 1)
    bg.inputs[1].default_value = 1.2
    ob = bpy.data.objects['BOX_test']
    ob.scale = (4, 4, 1)
    ob.active_material.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 4
    for f, x in [(1, -.5), (9, .5)]:
        ob.location.x = x
        ob.keyframe_insert('location', frame=f)
""")
assert v['valid'] and chk['camera_kind']['exposure_stops'] == [-3., -3.]
farm = run / 'farm'
for sub in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs', 'late'):
    (farm / sub).mkdir(parents=True, exist_ok=True)
group = dict(sid='S1', frames=9, length=9, version=v['name'], blend=v['blend'], sha256=evidence.digest(Path(v['blend'])), expect_s=5)
write(farm / 'plan.json', dict(groups=[group], created=time.time(), chunks=1, lost=[]))
write(farm / 'todo' / fq.chunk_name(0, 0, 15.), dict(frames=list(range(1001, 1010)), group=[0, 'S1']))
write(farm / 'open', time.time())
HARNESS = Path.home() / 'work' / 'harness'          # the install of the sandbox: the same tree, its render set-up falls back to the CPU
home = HARNESS if (HARNESS / 'node' / 'pworker.py').is_file() else tree
pin = run / 'release.sha256'
before = pin.read_text() if pin.exists() else None
if home != tree:                                    # the run is pinned to the tree: pin it to that install while its worker renders
    subprocess.run([sys.executable, '-B', '-c', 'import json, sys\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1])\nimport c2vtree, release\n'
                    'r = Path(sys.argv[2])\n(r / "release.sha256").write_text(release.identity(json.loads((r / "config.json").read_text()), "sched.py") + "\\n")',
                    str(home), str(run)], check=True)
try:
    blend(home / 'node' / 'pworker.py', '--farm', farm, '--wid', 'wc', '--idle', '.01', '--deadline', time.time() + 300)
finally:
    if before is not None:
        pin.write_text(before)
assert not list((farm / 'bad').glob('*.json'))
evidence.farm(farm / 'out', [group], res)
sys.path.insert(0, str(tree / 'kit/lensfilm'))
import lensfilm
assert lensfilm.read_exr(farm / 'exr/1001.exr').mean() > 1, 'worker exposure leaked into the EXR'


def wait(names):
    for name in names:
        execute(run / 's' / name)
    return lib.wait(names)


rec = lookfarm.apply(run, farm, cfg, res, wait=wait)
assert rec['state'] == 'applied' and not rec['neutral'] and rec['shots'][0]['camera'] == 'action', rec
report = lib.read_json(run / 's' / rec['task'] / 'work/out/S1.lensfilm.json')
assert len(report['frames']) == 9 and 'check' in report['frames'][0] and 'detail' not in report
assert report['frames'][0]['stops'] == -3.0 and report['frames'][0]['std'] > .05
evidence.farm(farm / 'out', [group], res)
for name, body in [('S1b', "    camlike.apply(sc, exposure={'meter':'spot'})"),
                   ('S1c', "    camlike.apply(sc)\n    sc.camera.data.panorama_type = 'EQUIRECTANGULAR'"),
                   ('S1d', "    camlike.apply(sc)\n    sc.camera.data.dof.focus_distance = .025"),
                   ('S1e', "    camlike.apply(sc)\n    sc.render.use_compositing = False")]:
    v, chk = lock(name, body)
    assert not v['valid'] and not chk['rules']['camera_kind_ok'], (name, chk['camera_kind'])
print('camera worker and lock passed')
