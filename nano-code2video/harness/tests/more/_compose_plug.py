# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand in for the machine checks in _scene. Force both layers to win so the combined set must be measured."""
import shlex
import lib


def task_done(name, task, work, role):
    out = work / 'out'
    if name.startswith(('mv_', 'sj_')):
        index = int(name.split('_')[-2])
        answer = work / 'answer.json'
        row = lib.read_json(answer)
        for k in ('better', 'more_alive', 'more_real'):
            if k in row:
                row[k] = 'L' if index % 2 else 'R'
        lib.write_json(answer, row)
    if role[0] == 'lead':
        path = out / 'contracts.json'
        con = lib.read_json(path)
        con['compose']['fatal'] = ['miss']
        trial = dict(owner='AA', kit='closeup', width_m=.02, source='width of the moving block',
                     parts_m=dict(CC_stop=[.3, 0, 0, .01]), holds=['CC_stop'],
                     reach=dict(root_m=[0, 0, 0], links_m=[.1, .1]))
        if name == 'lead2':
            trial['high_risk'] = 'Test with a sliding base before building the hinge.'
        con['compose']['layout'] = [trial]
        lib.write_json(path, con)
    if role[0] == 'motion':
        (out / 'LIMITS.md').write_text('LIMIT chatter S1 3-6 The top of the pile moves too fast.\n')
    if name == 'S1c':
        (out / 'LIMITS.md').write_text('LIMIT miss S1 3-4 The top of the pile is missing.\n')
    if task['kind'] != 'cmd':
        return
    if name.startswith('compose_') and not name.startswith('compose_save_'):
        sid, lo, hi, after, *before = shlex.split(task['cmd'].split(' -- ')[-1].split(' > ')[0])
        lo, hi = int(lo), int(hi)
        obj = ['AA_thing_00', 'CC_thing_00']
        rows = []
        for f in range(lo, hi + 1):
            reading = dict(id='separate', pair=obj, failed=[], gap_mm=10, depth_mm=0, epsilon_mm=0, moved={})
            crossings = []
            if f == 5 and (name.startswith('compose_motion_') or (out / 'active.json').exists()):
                crossings = [dict(kind='new_crossing', pair=obj, before_mm=0, baseline_mm=0, depth_mm=1, epsilon_mm=0)]
            rows.append(dict(frame=f, objects=2, before_objects=2, bounds=len(crossings), measured=1,
                             before_measured=0, changed=1, unobserved=[], crossings=crossings,
                             relations=[reading] if sid == 'S1' and f == 1 else []))
        marks = {k: dict(geometry='0'*64, animation='1'*64) for k in obj}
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
