# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Plays for the owner tests. Change hand-ins only before the stand-in publishes them."""
import os
import sys
from pathlib import Path

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import closure
import lib
import qcact


play = os.environ.get('OWNER_PLAY')
if play == 'elapsed':
    from types import SimpleNamespace
    import owner_stage
    owner_stage.time = SimpleNamespace(time=lambda: float('inf'))

if play == 'late':
    waited = qcact.wait_done

    def late(name, until):
        rec = waited(name, until)
        return dict(rec, end=until + 1) if name.startswith('ownercheck') else rec
    qcact.wait_done = late

if play == 'pair':
    closure.add(Path(sys.argv[1]), 'operator', 'S1', 'placement', 'The requested arrangement cannot fit.', owner='plan')


def task_done(name, task, work, role):
    answer = work / 'answer.json'
    out = work / 'out'
    if play == 'proxy' and name == 'lock_S1aowner1':
        p = out / 'preview/build_report.json'
        rep = lib.read_json(p)
        rep['packages'][-1].update(status='error, stand-ins kept', error='missing mesh')
        lib.write_json(p, rep)
    if play == 'pair':
        if name == 'ownerroute_S1':
            a = lib.read_json(answer)
            for row, who in zip(a['routes'], ('package:CC+AA', 'simulation', 'shared')):
                row.update(owner=who)
            lib.write_json(answer, a)
        if name == 'owner1_AA_CC':
            # AA has no scope. Even if a proof does not see it an edit to its helper reaches both shots.
            (out / 'region_aa_rim.py').write_text('round_corners = True\n')
            for filename in ('region_bb.py', 'shot_s1.py', 'base.py'):
                (out / filename).write_text('# this edit has no authority\n')
    if name.startswith('ownercheck1') and play in ('again', 'worse'):
        lib.write_json(answer, dict(outcome='still there' if play == 'again' else 'worse',
                                    reason='The boxes still have razor edges.', render='yes'))
    if play == 'new' and name == 'ck_S1aowner1':
        a = lib.read_json(answer)
        a['issues'] = [dict(issue='The other pile floats.', fix='Set it on the ground.')]
        lib.write_json(answer, a)
    if play == 'new' and name == 'ownerlate_S1':
        a = lib.read_json(answer)
        a['routes'][0].update(owner='package:AA', severity='major', view='crop_l.png')
        lib.write_json(answer, a)
