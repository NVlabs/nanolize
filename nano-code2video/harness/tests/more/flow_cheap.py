# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A bad range, a cut between grid frames and a dark extra still all stop a real queued lock before its reel."""
import os
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import deliver, execute, lib, module, pin, run, scene, tree, write
import c2vtree  # noqa: E402
import flow

write(run / 'config.json', dict(lib.read_json(run / 'config.json'), lock_queue=True, take_from=12, frames=24))
(run / 'release.sha256').unlink()
pin(run)
s = module()
scene(s)
for d in (s.SET, s.HAND):
    con = lib.read_json(d / 'contracts.json')
    con['shots'][0].update(frames=24, targets=[dict(part='BOX_', window=[17, 17])])
    write(d / 'contracts.json', dict(con, take={'from': 12}))
base = s.SET / 'base.py'
base.write_text(base.read_text().replace("'S1':9", "'S1':24"))


def capped(name, files, cmd, **kw):
    return lib.code_task(name, files, cmd.replace('-t 8', '-t 2').replace('144 wide >>', '144 wide 16 >>'), **kw)


s.code_task = capped


def rejected(name, body, why, stills=False):
    m = deliver(s, name)
    m.write_text('import bpy\ndef apply():\n    sc = bpy.context.scene\n' + body)
    d = s.lock(name, 'S1', [m], 'wide')
    task = lib.read_json(run / 'tasks' / (d.name + '.json'))
    assert task['proof'] == 'S1' and 'kit/reel.py' in task['cmd']
    task['deadline'] = time.time() + 600
    (d / 'inputs/DEADLINE').write_text(str(task['deadline']))
    claim = run / 'q/todo' / ('g_' + d.name + '.json')
    farm = flow.prepare(run, task, d / 'gen', claim)
    for script in ('fq.py', 'farmprice.py'):
        (farm / script).symlink_to(tree / 'common' / script)
    with patch.dict(os.environ, BOX_PROOF=str(farm)):
        out = execute(d, ok=False)
    log = (out / 'build.log').read_text()
    assert why in log and 'REEL chose' not in log, log[-1300:]
    assert not (out / 'check/reel').exists()
    assert (farm / 'queue/open').exists() == stills
    if stills:
        report = lib.read_json(out / 'check/check.json')
        assert report['proofs']['proof_f017.png']['mean'] < .02
        assert report['proofs']['proof_f012.png']['mean'] > .02
        assert 'not_black' in report['rules_failed']
        assert (farm / 'queue/closed').exists()
    flow.close(farm)
    print(name, 'stopped before', 'reel' if stills else 'timing', why)


rejected('S1a', '    sc.frame_end = 19\n', 'another frame range')
rejected('S1b', """    cam = sc.camera
    sc.timeline_markers.new('start', frame=1).camera = cam
    other = bpy.data.objects.new('CAM_more', bpy.data.cameras.new('CAM_more'))
    sc.collection.objects.link(other)
    sc.timeline_markers.new('cut', frame=8).camera = other
    sc.timeline_markers.new('back', frame=9).camera = cam
""", 'a marker at frame 8')
rejected('S1c', """    for f in (1, 16, 17, 18, 24):
        sc.view_settings.exposure = -30 if f == 17 else 0
        sc.view_settings.keyframe_insert(data_path='exposure', frame=f)
    sc.frame_set(1)
""", 'lock refused before the reel: not_black', stills=True)
print('flow_cheap ok')
