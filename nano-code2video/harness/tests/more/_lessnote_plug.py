# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins of lessnote_scene.py (see _scene.py: PLUG). The trial sets of round 2 show much less of the package CC
than round one did, as a session that thinned its package out would leave it; with `note` in LESSNOTE_PLUG the
package's notes begin with that text before the scene starts."""
import json
import os
import sys
from pathlib import Path

SET = json.loads(os.environ.get('LESSNOTE_PLUG') or '{}')
RUN = Path(sys.argv[1])
if SET.get('note') and not (RUN / 'notes').exists():
    (RUN / 'notes').mkdir(parents=True)
    (RUN / 'notes' / 'CC.md').write_text(SET['note'])


def task_done(name, task, work, role):
    if name not in ('r2set', 'r2setb'):
        return
    for p in sorted((Path(work) / 'out/views').glob('S*.json')):
        v = json.loads(p.read_text())
        for rows in (v['packages'], v['visible']['by_package']):           # round one: 14 pieces, 20 % of the frame
            rows['CC'].update(pixel_share=.01, pieces_ge_64px=2)
        p.write_text(json.dumps(v))
