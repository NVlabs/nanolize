# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A whole scene with and without the questions that cannot change anything (spare.py), on the stand-in scene.

The stand-in scene (_scene.py, the healthy case: two shots, three authors per shot, frame_first) runs four times:
  A   the way before: `checks_for: all`, `election_short: false` (every checklist, every view of every pair);
  A2  the same again: what differs between two runs of the same scene is not counted against anybody;
  B   the defaults: the checklists of the elected version only, and no close views of the pair of the two that lost;
  C   the defaults, killed just after a checklist of the second round of questions is handed out, and started again.
Checked:
  - B and C end well and pick what A picks: lighting, cameras, round 2, hero, the elected shots, fix, finish, farm;
  - every task B hands out, A hands out too, with the same record, the same prompt and the same files; what B
    leaves out is exactly the checklists of the candidates that were not elected and the close views of the pair
    the elected one is not in (with the control twin of such a seat, where it had one), and the record of the
    election says so (`spared`, `checks_for`);
  - the review of each elected version, which is what the fix session is given, is byte for byte A's;
  - C asks nothing twice and nothing B does not ask.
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
root = Path(tempfile.mkdtemp(prefix='votes_scene-'))
VOLATILE = ('deadline', 'hard', 'born', 'question', 'dir')
OLD = dict(checks_for='all', election_short=False)


def scene(run, config=None, kill=None):
    env = dict(os.environ, CASE='healthy')
    for k in ('KILL', 'CONFIG', 'PLUG'):
        env.pop(k, None)
    if config:
        env['CONFIG'] = json.dumps(config)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=600)
    line = [x for x in p.stdout.splitlines() if x.startswith('RESULT ')]
    return p.returncode, (json.loads(line[-1][7:]) if line else None), p.stdout


def rd(p):
    return json.loads(Path(p).read_text())


def same_text(data, run):
    try:
        return data.decode().replace(str(run), '<RUN>').encode()
    except UnicodeDecodeError:
        return data


def handed(run):
    """Every task with what it was given: {name: (record, prompt, files)}."""
    out = {}
    for p in sorted((run / 'tasks').glob('*.json')):
        t = {k: v for k, v in rd(p).items() if k not in VOLATILE}
        d = run / 's' / p.stem
        prompt = same_text((d / 'PROMPT.md').read_bytes(), run).decode() if (d / 'PROMPT.md').is_file() else None
        files = {}
        for q in sorted((d / 'inputs').rglob('*')) if (d / 'inputs').is_dir() else []:
            files[str(q.relative_to(d / 'inputs'))] = 'link' if q.is_symlink() else hashlib.sha256(same_text(q.read_bytes(), run)).hexdigest() if q.is_file() else 'dir'
        out[p.stem] = (json.loads(same_text(json.dumps(t, sort_keys=True).encode(), run)), prompt, files)
    return out


def picks(run):
    st = lambda n: rd(run / 'stage' / (n + '.json'))
    lk, sh, fx, fin = st('3-look'), st('4-shots'), st('5-fix'), st('5b-look')
    plan = rd(run / 'farm/plan.json')
    return dict(look=lk['winner'], cams=lk.get('cams'), accepted=sh['accepted'], hero=[sh['hero'].get('winner'), sh['hero'].get('outcome')],
                layers={k: v.get('winner') for k, v in (sh.get('layers') or {}).items()},
                shots={sid: [r['winner'], r['rule']] for sid, r in sh['shots'].items()},
                fix={sid: [f['version'], f.get('fixed'), f.get('fix'), f.get('fix_votes')] for sid, f in fx['shots'].items()},
                finish={sid: [v['winner'], v['finishes']] for sid, v in fin['look'].items()},
                farm=[[g['sid'], g['version'], os.path.relpath(g['blend'], run), g.get('pick')] for g in plan['groups']],
                frames=sorted(p.name for p in (run / 'farm/out').glob('*.png')),
                reviews={p.name: same_text(p.read_bytes(), run).decode() for p in sorted((run / 'reviews').glob('*.md'))})


A, A2, B, C = root / 'A', root / 'A2', root / 'B', root / 'C'
rc, res, out = scene(A, OLD)
assert rc == 0 and res and res['rc'] == 0, 'the scene the way before: exit %s\n%s' % (rc, out[-3000:])
rc, res2, out = scene(A2, OLD)
assert rc == 0 and res2 == res, 'the scene the way before, again: exit %s\n%s' % (rc, out[-3000:])
rc, res_b, out = scene(B)
assert rc == 0 and res_b and res_b['rc'] == 0 and res_b['stages'] == res['stages'], 'the scene with the defaults: exit %s\n%s' % (rc, out[-3000:])
pa, pb, ha, hb, ha2 = picks(A), picks(B), handed(A), handed(B), handed(A2)
noise = sorted((n, i) for n in ha for i in range(3) if ha[n][i] != ha2.get(n, (0, 0, 0))[i])
assert sorted(ha) == sorted(ha2) and picks(A2) == pa and len(noise) <= 3 and not [n for n, _ in noise if n.startswith(('ck', 'pj', 'mj', 'S'))], \
    'two runs of the same scene differ too much to compare anything: %s' % noise[:10]
assert len(pa['reviews']) == 2 and all('Reviewers\' checklists' in t for t in pa['reviews'].values()), sorted(pa['reviews'])
for k in pa:
    assert pa[k] == pb[k], 'with the defaults the scene differs in %s:\n  before %s\n  now    %s' % (k, json.dumps(pa[k])[:600], json.dumps(pb[k])[:600])
extra = sorted(set(hb) - set(ha))
assert not extra, 'with the defaults the scene hands out tasks it did not before: %s' % extra[:10]
for name in hb:
    for i, what in enumerate(('record', 'prompt', 'files')):
        assert ha[name][i] == hb[name][i] or (name, i) in noise, 'the %s of task %s differs:\n  before %s\n  now    %s' % (
            what, name, json.dumps(ha[name][i], sort_keys=True)[:500], json.dumps(hb[name][i], sort_keys=True)[:500])
gone = sorted(set(ha) - set(hb))
sa, sb = rd(A / 'stage/4-shots.json')['shots'], rd(B / 'stage/4-shots.json')['shots']
want = []
for sid, r in sa.items():
    names = [c['name'] for c in r['candidates'] if c['valid']]
    win = r['winner']
    assert len(names) == 3 and win in names, (sid, names, win)
    lost = [n for n in names if n != win]
    i, j = sorted(names.index(n) for n in lost)
    want += ['ck_' + n for n in lost]
    views = [x['judge'] for x in r['items'] if x['kind'] == 'crop' and {x['a'], x['b']} == set(lost)]
    assert views and all(v.startswith('pj%d%d_%s_c' % (i, j, sid)) for v in views), views
    want += views
    b = sb[sid]
    assert b['winner'] == win and b['spared'] == len(views) and b['checks_for'] == 'winner' and 'spared' not in r and 'checks_for' not in r, (sid, b.get('spared'))
    assert [q.get('spared') for q in b['pairs']] == [len(views) if {q['a'], q['b']} == set(lost) else None for q in b['pairs']], b['pairs']
    for c in b['candidates']:
        mine = [x for x in r['candidates'] if x['name'] == c['name']][0]
        assert (c['checklist'] == mine['checklist'] and mine['checklist']) if c['name'] == win else c['checklist'] is None, (sid, c['name'])
    assert [x for x in b['items'] if x['judge'] not in views] == [x for x in r['items'] if x['judge'] not in views], 'answers of seats both asked differ'
    assert all(not x['answer'] for x in b['items'] if x['judge'] in views)
twins = [n for n in gone if n.endswith('k') and n[:-1] in gone]     # the control twin of a seat goes with its seat (lib._control)
gone = [n for n in gone if n not in twins]
assert gone == sorted(want), 'left out with the defaults:\n  %s\nexpected:\n  %s' % (gone, sorted(want))
print('A and B: the same picks and reviews; B hands out %d tasks, A %d; left out: %d checklists and %d close views' % (
    len(hb), len(ha), sum(1 for n in gone if n.startswith('ck')), sum(1 for n in gone if n.startswith('pj'))), flush=True)

# ---- killed in the second round of questions, and started again
first = 'ck_' + sa[sorted(sa)[0]]['winner']
rc, _, out = scene(C, kill=first)
assert rc == -9 and 'KILL %s' % first in out, 'the scene was not killed at %s: exit %s\n%s' % (first, rc, out[-1500:])
assert not (C / 'stage/4-shots.json').exists()
rc, res_c, out = scene(C)
assert rc == 0 and res_c and res_c['rc'] == 0 and res_c['stages'] == res['stages'], 'the scene started again: exit %s\n%s' % (rc, out[-3000:])
pc, hc = picks(C), handed(C)
for k in pa:
    assert pa[k] == pc[k], 'killed and started again, the scene differs in %s' % k
assert sorted(hc) == sorted(hb), 'killed and started again, other tasks: %s' % sorted(set(hc) ^ set(hb))[:10]
assert not [n for n in hc if re.search(r'r$', n) and n[:-1] in hc and n.startswith(('ck', 'pj', 'mj'))], 'a judge was asked again'
print('C: killed after %s was handed out and started again: the same picks, the same %d tasks' % (first, len(hc)))
print('PASS votes_scene')
