#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The small per-role table of one archived scene, the baseline of trials/estimate.py.

    python3 usage.py RUN --out USAGE.json                      (what the sessions of the scene used)
    python3 trials/baseline_make.py USAGE.json RUN/report.json NAME OUT.json

trials/baseline_booth.json was made this way from the scene `booth` of round 3. The names of
the sessions say their role; a name this file does not know stops it. The lines `what`, `sources` and `config`
below describe that scene: for another one they are written anew. Read-only but for OUT.json."""
import collections
import json
import re
import sys

usage, report, name, target = sys.argv[1:5]
d = json.load(open(usage))
rep = json.load(open(report))
ROLES = [  # role, pattern of the session name, what its number grows with
    ('lead', r'^lead$', 'one'), ('research', r'^ref_', 'research'), ('builder', r'^w\d+$', 'packages'),
    ('hero, second version', r'^r2_\w+_b$', 'hero_second'), ('round 2', r'^r2_', 'packages'), ('lighting', r'^L\d+$', 'one'), ('camera', r'^c\d+$', 'dp'), ('surface pass', r'^sf\d+$', 'surface'),
    ('motion pass', r'^mo\d+$', 'motion'), ('integrator', r'^integ$', 'one'), ('sound', r'^snd$', 'one'),
    ('shot', r'^S\d+[a-z]$', 'shots*cands'), ('fix', r'^S\d+fix$', 'shots'), ('critic', r'^crit_', 'shots'), ('checklist', r'^ckf?_', 'shots*cands'),
    ('judge: shot pairs', r'^pj', 'shots*pairs(cands)'), ('judge: cameras', r'^cj_', 'shots*pairs(dp)'), ('judge: surface pass', r'^sj_', 'shots*pairs(surface+1)'),
    ('judge: motion pass', r'^mj', 'shots*pairs(motion+1)'), ('judge: moving shot', r'^mv_', 'shots'), ('judge: fix', r'^fj_', 'shots'),
    ('judge: finish', r'^lv_', 'shots*variants'), ('judge: lighting', r'^lj_', 'shots'), ('judge: hero', r'^hj_', 'one')]
out = collections.OrderedDict((r, dict(grows_with=g, codex_sessions=0, claude_sessions=0, codex_requests=0, codex=[0, 0, 0, 0], claude_calls=0, claude_usd=0.0)) for r, _, g in ROLES)
for s in d['sessions']:
    if s['run'] != name:
        continue
    role = next((r for r, pat, _ in ROLES if re.search(pat, s['name'])), None)
    assert role, s['name']
    assert set(s['buckets']) == {'kept'}, s['name']
    b, e = s['buckets']['kept'], out[role]
    if s['kind'] == 'codex':
        e['codex_sessions'] += 1; e['codex_requests'] += b['req']
        for i, j in enumerate((0, 1, 3, 4)):
            e['codex'][i] += b['codex'][j]
    else:
        e['claude_sessions'] += 1; e['claude_calls'] += b['inv']; e['claude_usd'] += b.get('cost') or 0
for e in out.values():
    e['claude_usd'] = round(e['claude_usd'], 4)
t = d['totals'][name]
assert sum(e['codex'][0] for e in out.values()) == t['codex']['kept']['codex'][0]
assert abs(sum(e['claude_usd'] for e in out.values()) - t['claude']['kept']['cost']) < .01
roles = rep['roles']
mins = collections.Counter()
for s in rep['sessions']:
    mins[(s['kind'], 'gpu' if s.get('gpus') else 'no gpu')] += s['minutes']
base = dict(
    what='the scene `booth` of round 3, 30 s, 720 frames, 6 shots, 13 packages, kept work only',
    sources=['Per-request token counts and model costs from the usage.py summary',
             'Stage times, session times and render statistics from report.json'],
    config=dict(shots=6, cands=3, dp=3, surface=2, motion=2, variants=3, packages=13, research=True, frames=720, samples=2048, judge_inline=False),
    codex_fields=['input (cached included)', 'cached input', 'output (reasoning included)', 'reasoning output'],
    totals=dict(codex_sessions=t['codex']['kept']['sessions'], codex_requests=t['codex']['kept']['req'], codex=[t['codex']['kept']['codex'][i] for i in (0, 1, 3, 4)],
                claude_sessions=t['claude']['kept']['sessions'], claude_usd=round(t['claude']['kept']['cost'], 2)),
    roles=out,
    stage_minutes={k: round(v['minutes'], 1) for k, v in rep['stages'].items()},
    session_minutes={'%s, %s' % k: round(v) for k, v in sorted(mins.items())},
    peak_sessions=rep['peak_sessions'],
    farm=dict(frames=rep['farm']['frames'], render_gpu_h=round(rep['farm']['render_gpu_h'], 2), wall_min=round(rep['farm']['wall_min'], 1), workers=rep['farm']['workers'],
              nodes=rep['farm']['nodes'], render_s_per_frame_by_shot={k: round(v, 1) for k, v in rep['farm']['render_s_by_shot'].items()}))
json.dump(base, open(target, 'w'), indent=1)
print(json.dumps(base['totals']), base['session_minutes'], base['stage_minutes'])
for r, e in out.items():
    print('%-22s codex %3d sess %8.1f M in, claude %3d calls $%6.2f' % (r, e['codex_sessions'], e['codex'][0] / 1e6, e['claude_calls'], e['claude_usd']))
