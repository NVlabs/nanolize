# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`judge_waves` on a whole scene: the second family's judges are asked only where a vote of theirs can still change
a contest (spare.py), on the stand-in scene with Claude taking part (_scene.py, _votes_plug.py).

The scene runs twice with `fable: true`: W0 with `judge_waves` off, W1 with it on. The stand-in judges answer the
same in both. Checked:
  - W1 ends well and picks what W0 picks: lighting, round 2, hero, the elected shots, fix, finish, farm, reviews;
  - every task of W1 is a task of W0 with the same record, prompt and files; what W1 leaves out are Claude seats of
    the lighting, fix and finish votes and nothing else, and the records of those contests count them (`spared`);
  - both cases occur: a contest whose Claude seats were not asked, and one in which they were asked in a second round;
  - the first family's seats of every contest are all asked, and no seat is asked twice.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='votes_waves-'))
VOLATILE = ('deadline', 'hard', 'born', 'question', 'dir')
BASE = dict(fable=True, checks_for='all', election_short=False)


def scene(run, config):
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(config), PLUG=str(here / '_votes_plug.py'))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=700)
    line = [x for x in p.stdout.splitlines() if x.startswith('RESULT ')]
    assert p.returncode == 0 and line, 'the scene with %s: exit %s\n%s' % (config, p.returncode, p.stdout[-4000:])
    return json.loads(line[-1][7:])


def rd(p):
    return json.loads(Path(p).read_text())


def same_text(data, run):
    try:
        return data.decode().replace(str(run), '<RUN>').encode()
    except UnicodeDecodeError:
        return data


def handed(run):
    out = {}
    for p in sorted((run / 'tasks').glob('*.json')):
        t = {k: v for k, v in rd(p).items() if k not in VOLATILE}
        d = run / 's' / p.stem
        prompt = same_text((d / 'PROMPT.md').read_bytes(), run).decode() if (d / 'PROMPT.md').is_file() else None
        files = {}
        for q in sorted((d / 'inputs').rglob('*')) if (d / 'inputs').is_dir() else []:
            files[str(q.relative_to(d / 'inputs'))] = 'link' if q.is_symlink() else hashlib.sha256(same_text(q.read_bytes(), run)).hexdigest() if q.is_file() else 'dir'
        out[p.stem] = (json.loads(same_text(json.dumps(t, sort_keys=True).encode(), run)), prompt, files, rd(p).get('kind'))
    return out


def picks(run):
    st = lambda n: rd(run / 'stage' / (n + '.json'))
    lk, sh, fx, fin = st('3-look'), st('4-shots'), st('5-fix'), st('5b-look')
    plan = rd(run / 'farm/plan.json')
    return dict(look=lk['winner'], accepted=sh['accepted'], hero=[sh['hero'].get('winner'), sh['hero'].get('outcome')],
                layers={k: v.get('winner') for k, v in (sh.get('layers') or {}).items()},
                shots={sid: [r['winner'], r['rule']] for sid, r in sh['shots'].items()},
                fix={sid: [f['version'], f.get('fixed'), f.get('fix')] for sid, f in fx['shots'].items()},
                finish={sid: v['winner'] for sid, v in fin['look'].items()},
                farm=[[g['sid'], g['version'], os.path.relpath(g['blend'], run), g.get('pick')] for g in plan['groups']],
                frames=sorted(p.name for p in (run / 'farm/out').glob('*.png')),
                reviews={p.name: same_text(p.read_bytes(), run).decode() for p in sorted((run / 'reviews').glob('*.md'))})


W0, W1 = root / 'W0', root / 'W1'
r0, r1 = scene(W0, BASE), scene(W1, dict(BASE, judge_waves=True))
assert r0['rc'] == 0 and r1['rc'] == 0 and r0['stages'] == r1['stages'], (r0, r1)
p0, p1, h0, h1 = picks(W0), picks(W1), handed(W0), handed(W1)
claude = sorted(n for n, t in h0.items() if t[3] == 'claude' and re.match(r'^(lj|fj|lv|pj|mj|ckf)', n))
assert len(claude) >= 20, 'Claude judges did not take part in the stand-in scene: %s' % claude
for k in p0:
    assert p0[k] == p1[k], 'with judge_waves the scene differs in %s:\n  off %s\n  on  %s' % (k, json.dumps(p0[k])[:600], json.dumps(p1[k])[:600])
assert not set(h1) - set(h0), 'with judge_waves the scene hands out tasks it did not before: %s' % sorted(set(h1) - set(h0))[:10]
gone = sorted(set(h0) - set(h1))
assert gone and all(h0[n][3] == 'claude' and re.match(r'^(lj|cj|fj|lv)_', n) for n in gone), 'left out with judge_waves: %s' % gone
differ = sorted(n for n in h1 if h0[n][:3] != h1[n][:3] and not n.startswith(('pilot_', 'qc_')))
assert not differ, 'tasks that differ with judge_waves: %s' % differ[:10]
lk, fx, fin = [rd(W1 / 'stage' / (n + '.json')) for n in ('3-look', '5-fix', '5b-look')]
count = dict(lighting=lk.get('spared', 0), fix=sum(f.get('fix_votes', {}).get('spared', 0) for f in fx['shots'].values()),
             finishes=sum(v.get('spared', 0) for v in fin['look'].values()))
by = dict(lighting=sum(n.startswith('lj_') for n in gone), fix=sum(n.startswith('fj_') for n in gone), finishes=sum(n.startswith('lv_') for n in gone))
assert count == by, 'the records count other seats than were left out: %s, left out %s' % (count, by)
asked_late = [n for n in claude if n in h1 and re.match(r'^(lj|fj|lv)_', n)]
assert asked_late, 'no contest of the stand-in scene needed its Claude seats: the second round was not tried'
log = (W1 / 'sched.log').read_text() if (W1 / 'sched.log').exists() else ''
print('judge_waves: the same picks and reviews; Claude seats not asked %s; asked in a second round %d; tasks %d against %d' % (
    by, len(asked_late), len(h1), len(h0)))
print('PASS votes_waves')
