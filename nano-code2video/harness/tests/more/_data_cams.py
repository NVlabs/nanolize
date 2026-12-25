# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for data_cams.py (PLUG of _scene.py): those of _data_scene.py, and a camera proposal that shakes a camera.

DATA_CAMS (environment) names the build that says the lock will refuse shot S1 (what kit/channels.py bind_shot puts
into the shot's entry of the build report, `data.noise`):
  proposal   the preview of the set through the proposal of c2 (tasks cam_c2, cam2_c2)
  set        only the set with the chosen cameras together (task setf)
A lock of S1 then fails data_noise_ok whenever the set it was built on has the cameras that shake: S1 given to c2
(proposal), any chosen camera on S1 (set). Nothing is done in a run whose config has no `data`."""
import json
import os
import re
import runpy
from pathlib import Path

import lib

HERE = Path(__file__).resolve().parent
base = runpy.run_path(str(HERE / '_data_scene.py'))
WHERE = os.environ.get('DATA_CAMS') or ''
WHY = 'CAM_S1 carries a tremble (kit/tremble.py)'


def task_done(name, t, w, role):
    base['task_done'](name, t, w, role)
    if not lib.cfg('data'):
        return
    out = w / 'out'
    if (WHERE == 'proposal' and re.fullmatch(r'cam2?_c2', name)) or (WHERE == 'set' and name == 'setf'):
        p = out / 'preview/build_report.json'
        rep = json.loads(p.read_text())
        for e in rep['shots']:
            e['data'] = dict(led=True, bound={}, waiting={}, errors={}, noise=[WHY] if e['id'] == 'S1' else [])
        p.write_text(json.dumps(rep))
    if name.startswith('lock_') and re.search('S[1-9]', name)[0] == 'S1':
        con = json.loads((w.parent / 'inputs/out/contracts.json').read_text())
        by = next(s for s in con['shots'] if s['id'] == 'S1').get('camera_by')
        if (WHERE == 'proposal' and by == 'c2') or (WHERE == 'set' and by):
            p = out / 'check/check.json'
            chk = json.loads(p.read_text())
            chk['rules']['data_noise_ok'] = False
            chk['rules_failed'] = sorted(k for k, v in chk['rules'].items() if v is not True)
            chk['data']['why'] = [WHY]
            p.write_text(json.dumps(chk))
