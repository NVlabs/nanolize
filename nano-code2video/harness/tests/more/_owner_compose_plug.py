# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for a scene with `compose` and `owner_rounds` (owner_compose.py, _owner_compose.py).

The scan of every assembled version reports the declared gap between the piles of AA and CC as kept. OWNER_COMPOSE
says what the scan of the owner's trial lock (lock_S1aowner1) measures besides:
  kept     the pile of CC moved by 4 mm: the package its author edited in this round, which the relation lets move it
  broken   the gap is gone: the piles cross by 3 mm, and the contract names `clearance` as fatal
Without OWNER_COMPOSE nothing of a run is changed that a scene with one of the two switches alone would not have."""
import os
import shlex

import lib

play = os.environ.get('OWNER_COMPOSE')
PAIR = ['AA_thing_00', 'CC_thing_00']


def task_done(name, task, work, role):
    out = work / 'out'
    if role[0] == 'lead':
        path = out / 'contracts.json'
        con = lib.read_json(path)
        if 'compose' in con:
            con['compose']['fatal'] = ['clearance', 'moved']
            lib.write_json(path, con)
    if play and role[0] == 'owner':
        (out / 'LIMITS.md').write_text('LIMIT thin S1 2-3 The bevel is narrower than the orders ask.\n')
    if play == 'kept' and name == 'ck_S1aowner1':
        # A new finding on the kept lock goes to the shot author: the fix is then a version after the owner's.
        answer = work / 'answer.json'
        a = lib.read_json(answer)
        a['issues'] = [dict(issue='The other pile floats.', fix='Set it on the ground.')]
        lib.write_json(answer, a)
    if task['kind'] != 'cmd' or not lib.cfg('compose'):
        return
    if name.startswith('compose_') and not name.startswith('compose_save_'):
        sid, lo, hi, after, *before = shlex.split(task['cmd'].split(' -- ')[-1].split(' > ')[0])
        lo, hi = int(lo), int(hi)
        trial = name.startswith('compose_lock_S1aowner')
        rows = []
        for f in range(lo, hi + 1):
            reading = dict(id='separate', pair=PAIR, failed=[], gap_mm=10, depth_mm=0, epsilon_mm=0, moved={})
            if trial and play == 'kept':
                reading['moved'] = {'CC_thing_00': 4.0}
            if trial and play == 'broken':
                reading.update(failed=['clearance'], gap_mm=0, depth_mm=3)
            rows.append(dict(frame=f, objects=2, before_objects=2, bounds=0, measured=1, before_measured=0, changed=1,
                             unobserved=[], crossings=[], relations=[reading] if sid == 'S1' and f == 1 else []))
        marks = {k: dict(geometry='0' * 64, animation='1' * 64) for k in PAIR}
        lib.write_json(out / 'check/compose.json', dict(shot=sid, first=lo, last=hi, rows=rows, changed={}, fingerprints=marks))
        return
    p = out / 'preview/build_report.json'
    rep = lib.read_json(p)
    if rep:
        for s in rep['shots']:
            file = out / ('scene_%s.blend' % s['id'].lower())
            if not file.exists():
                file.write_bytes(b'B' * 2000)
        rep.update(warnings={}, warning_count=0)
        lib.write_json(p, rep)
