# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The plan review and the pilots inside the scene scheduler, on a CPU with stand-in sessions (_scene.py with the
stand-ins of _hooks_scene.py: a contract that uses the optional fields, answers for the readers and judges).

1. Both off: nothing of theirs appears (no task, no file, no entry in a stage record, no text in a prompt, no field
   in the contract), and the scene hands out exactly the tasks of the scene with both on less the advisory ones,
   with the same picks.
2. Both on, to the end: a reader of the plan, the review handed to every later stage, a close look at every
   candidate started beside the vote, shadows asked after the judges of their round and never before them, the look
   of the elected version in the review of its fix session, the motion measure, the tally. Advisory judges get no
   control twin and no hook raised.
3. Both on, killed four times and started again: no reading, shadow, probe or look is started a second time.
4. No prepared home to spare: the advisory Codex judges are not asked and the scene ends as usual."""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import ask  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='core_hooks-'))
OFF = dict(plan_review='off', pilots='off')


def scene(run, config=None, kill=None):
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_hooks_scene.py'), CONFIG=json.dumps(config or {}))
    env.pop('KILL', None)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return p.returncode, p.stdout


def read(p):
    return json.loads(Path(p).read_text())


def tasks(run):
    """The journal of a run by task name."""
    return {p.stem: read(p) for p in (run / 'tasks').glob('*.json')}


def advisory(name):
    return name.startswith(('plan_read_', 'pilot_', 'close_')) or name.endswith('_card')


def picks(run):
    st = lambda n: read(run / 'stage' / (n + '.json'))
    lk, sh, fx, fin = st('3-look'), st('4-shots'), st('5-fix'), st('5b-look')
    return dict(look=lk['winner'], accepted=sh['accepted'], hero=sh['hero'].get('winner'),
                layers={k: v.get('winner') for k, v in (sh.get('layers') or {}).items()},
                shots={sid: [r['winner'], r['rule'], r['votes']] for sid, r in sh['shots'].items()},
                fix={sid: [f['version'], f.get('fixed'), f.get('fix'), f.get('protect')] for sid, f in fx['shots'].items()},
                finish={sid: v['winner'] for sid, v in fin['look'].items()},
                farm=[[g['sid'], g['version'], os.path.relpath(g['blend'], run), g.get('pick')] for g in read(run / 'farm/plan.json')['groups']],
                frames=sorted(p.name for p in (run / 'farm/out').glob('*.png')))


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-3000:]


# ---------------------------------------------------------------- 1. both off
off = root / 'off'
ended(off, *scene(off, OFF))
t_off = tasks(off)
assert not [n for n in t_off if advisory(n)], sorted(n for n in t_off if advisory(n))
assert not (off / 'plan').exists() and not (off / 'pilots').exists() and not (off / 'pilots.json').exists()
assert 'plan' not in read(off / 'stage/1-lead.json') and not list(off.glob('s/*/inputs/out/PLANREVIEW.md'))
assert not (off / 'hand/PLANREVIEW.md').exists() and not (off / 'set/PLANREVIEW.md').exists()
con = read(off / 'hand/contracts.json')
assert 'card' not in con and all(not {'card', 'targets', 'hold', 'events'} & set(s) for s in con['shots']), con
assert con['shots'][0]['protect'] == ['aperture'] and 'protect' not in con['shots'][1], con['shots']
prompts = {p.parent.name: p.read_text() for p in off.glob('s/*/PROMPT.md')}
assert len(prompts) > 20 and not [n for n, text in prompts.items() if 'Plan review' in text or 'PLANREVIEW' in text or '"targets"' in text]
log = (off / 'sched.log').read_text()
assert 'advisory step' not in log and 'plan review:' not in log and 'pilot ' not in log and 'pilots:' not in log
print('both off: %d tasks, none advisory; no file, record, contract field or prompt text of the plan review or the pilots' % len(t_off), flush=True)

# ---------------------------------------------------------------- 2. both on, to the end
on = root / 'on'
ended(on, *scene(on))
t_on = tasks(on)
adv = sorted(n for n in t_on if advisory(n))
assert sorted(set(t_on) - set(adv)) == sorted(t_off), (sorted(set(t_on) - set(adv) - set(t_off)), sorted(set(t_off) - set(t_on)))
want = picks(on)
assert picks(off) == want, (picks(off), want)
assert len(want['shots']) == 2 and all(v[0] for v in want['shots'].values()), want
log = (on / 'sched.log').read_text()
assert 'advisory step' not in log and 'not asked' not in log, [ln for ln in log.splitlines() if 'advisory step' in ln or 'not asked' in ln][:5]
# the plan review: one reader, asked once; every later stage was handed the review with its reading
lead = read(on / 'stage/1-lead.json')['plan']
readers = [n for n in adv if n.startswith('plan_read_')]
assert lead['mode'] == 'report' and readers == lead['readers'] and len(readers) == 1 and readers[0].startswith('plan_read_codex_'), lead
state = read(on / 'plan/state.json')
assert sorted(state['stages']) == ['2-build', '3-look', '4-shots', '5-fix'] and all(v['readings'] == 1 for v in state['stages'].values()), state['stages']
for f in (on / 'hand/PLANREVIEW.md', on / 'set/PLANREVIEW.md', on / 's/w01/inputs/out/PLANREVIEW.md', on / 's/S1a/inputs/out/PLANREVIEW.md',
          on / 's/S1fix/inputs/out/PLANREVIEW.md'):
    assert 'What a first-time viewer understood' in f.read_text() and 'which room this is' in f.read_text(), f
assert '## Plan review and pilots' in (on / 's/w01/PROMPT.md').read_text() and '"targets"' in (on / 's/lead/PROMPT.md').read_text()
# the contract: the optional fields are in, `protect` as the scheduler checked it
con = read(on / 'hand/contracts.json')
assert con['card']['time'] == 'evening' and all(len(s['targets']) == 2 and s['card']['keep'] for s in con['shots']) and con['shots'][1]['hold'] is True
assert con['shots'][0]['protect'] == ['aperture'] and 'protect' not in con['shots'][1], con['shots']
d = read(on / 'pilots.json')
versions = sorted(s + c for s in ('S1', 'S2') for c in 'abc')
# the close look: every candidate, begun beside the vote; the elected version's is the shot's
assert sorted(d['looks']) == versions, sorted(d['looks'])
assert sorted(n for n in adv if n.startswith('pilot_probe_')) == ['pilot_probe_' + v for v in versions]
assert sorted(n for n in adv if n.startswith('close_')) == sorted('close_%s_t0_codex%d' % (v, j) for v in versions for j in range(3))
for v in versions:
    rec = d['looks'][v]['close']['t0']
    assert rec['status'] == 'examined' and rec['level'] == 'advise' and rec['votes']['codex']['fail'] == 2, rec
    assert d['looks'][v]['targets']['1']['seen'] is (v[:2] == 'S1'), d['looks'][v]['targets']
chosen = {sid: want['shots'][sid][0] for sid in ('S1', 'S2')}
assert d['chosen'] == chosen and all(d['close'][sid] == d['looks'][v]['close'] for sid, v in chosen.items()), d['chosen']
assert all(d['close_election'][sid]['elected'] == v and sorted(d['close_election'][sid]['worst']) == [sid + c for c in 'abc']
           for sid, v in chosen.items()), d['close_election']
flags = {f['id']: f for f in d['flagged']}
assert flags['targets:S2:1']['version'] == chosen['S2'] and 'targets:S1:1' not in flags and flags['close:S1:t0']['version'] == chosen['S1'], sorted(flags)
born = {n: t['born'] for n, t in t_on.items()}
review = [n for n in t_on if n.startswith(('ck_', 'pj', 'mj')) and not advisory(n) and not n.endswith(('r', 'k'))]
# The first votes of an election are on the whole frames and the motion; the close views of the leader's pairs and
# the checklists of the elected version are asked when those are in (checks_for, election_short: votes_scene.py).
later = [n for n in review if n.startswith('ck_') or n.split('_')[2] in ('cc', 'cs')]
first = [n for n in review if n not in later]
assert first and later and min(born[n] for n in later) > max(born[n] for n in first), (len(first), len(later))
looks = [n for n in adv if n.startswith(('pilot_probe_', 'close_'))]
assert min(born[n] for n in looks) > max(born[n] for n in first), 'a look began before the judges that decide were handed out'
assert max(born[n] for n in looks) < born['S1fix'], 'the looks ran beside the vote, not before the fix stage'
# the fix session of each shot reads the look of its elected version
for sid in ('S1', 'S2'):
    text = (on / 's' / (sid + 'fix') / 'inputs/REVIEW.md').read_text()
    assert 'Close look at elements that easily go wrong' in text and 'Remarks for whoever made the element' in text and 'the cube that lies on its side' in text, text[-800:]
    assert text == (on / 'reviews' / (sid + '.md')).read_text() and 'To address in this fix' not in text
# the shadows: one for every pair judge that was asked, after all the judges of its round, with the facts card; their answers are kept
shadows = [n for n in adv if n.endswith('_card')]
pair = [n for n in review if n.startswith('pj')]
assert len(pair) >= 30 and sorted(shadows) == sorted(n + '_card' for n in pair), (len(pair), len(shadows))
assert all(born[n] > max(born[m] for m in (later if n[:-5] in later else first)) for n in shadows), 'a shadow was asked before a judge of its round'
assert 'Facts about this shot' in (on / 's' / shadows[0] / 'PROMPT.md').read_text() and 'the lamp stays on' in (on / 's' / shadows[0] / 'PROMPT.md').read_text()
assert sorted(d['card']) == sorted('%s_%s' % (s, p) for s in ('S1', 'S2') for p in ('01', '02', '12')), sorted(d['card'])
sizes = {}
for key, rec in d['card'].items():
    sid, tg = key.split('_')
    sizes[key] = len([n for n in pair if n.startswith('pj%s_%s_' % (tg, sid))])
    assert rec['status'] == 'compared' and rec['answered'] == len(rec['pairs']) == len(rec['binding']) == sizes[key], (key, rec['status'], rec.get('answered'))
    assert rec['fields']['better_frame']['shadow'] == 'second' and 'better_frame' in rec['changed'] and 'card:%s:vote_%s' % tuple(key.split('_')) in flags, rec['fields']
# ten judges for each pair the elected version is in, six (the whole frames) for the pair it is not in
assert sizes == {'%s_%s' % (s, p): 6 if chosen[s][-1] not in ('abc'[int(p[0])], 'abc'[int(p[1])]) else 10 for s in ('S1', 'S2') for p in ('01', '02', '12')}, sizes
# no control twin for an advisory judge, though some of their names would have drawn one
judges = [n for n in adv if not n.startswith('pilot_')]
assert [n for n in judges if ask.is_control(n)[0]] and not [n for n in t_on if n.endswith('k') and advisory(n[:-1])], 'a control twin of an advisory judge'
assert [n for n in t_on if n.endswith('k') and n[:-1] in review], 'the judges that decide keep their control twins'
# the motion measure and the tally
assert sorted(d['motion']['shots']) == ['S1', 'S2'] and 'pilot_motion' in adv, d['motion']
assert sorted(d['tally']) and d['tally']['card']['flagged'] == 6 and 'pilots:' in log and "'tally'" in log, d['tally']
print('both on: %d tasks, %d of them advisory (%d shadows, %d close-look judges, 6 probes, 1 reader, the motion measure); same picks as with both off'
      % (len(t_on), len(adv), len(shadows), len([n for n in adv if n.startswith('close_')])), flush=True)

# ---------------------------------------------------------------- 3. both on, killed and started again
run = root / 'killed'
seen = {}
for kill in ['pilot_probe_S1a', 'before_4-shots', 'before_5-fix', 'before_7-film']:
    rc, out = scene(run, kill=kill)
    assert rc == -signal.SIGKILL and 'KILL' in out, (kill, rc, out[-3000:])
    assert not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), kill
    for n, t in tasks(run).items():
        if advisory(n):
            assert seen.setdefault(n, t['born']) == t['born'], (kill, n, 'was handed out again')
    print('killed at', kill, 'with', len(seen), 'advisory tasks in the journal', flush=True)
ended(run, *scene(run))
t_run = tasks(run)
assert sorted(t_run) == sorted(t_on), (sorted(set(t_run) - set(t_on)), sorted(set(t_on) - set(t_run)))
assert all(t_run[n]['born'] == b for n, b in seen.items()) and sorted(seen) == adv, sorted(set(adv) - set(seen))
assert not [p.name for p in (run / 's').glob('*.old*') if advisory(p.name.split('.old')[0])], 'an advisory session was made a second time'
assert picks(run) == want, (picks(run), want)
k = read(run / 'pilots.json')
assert k['chosen'] == d['chosen'] and sorted(k['looks']) == versions and sorted(k['card']) == sorted(d['card']) and k['tally'] == d['tally'], k['tally']
assert all(k['looks'][v]['close']['t0']['level'] == 'advise' for v in versions)
assert [r['model'] for r in read(run / 'plan/state.json')['readers']] == ['codex'] and len(list((run / 'tasks').glob('plan_read_*'))) == 1
for sid in ('S1', 'S2'):
    assert (run / 'reviews' / (sid + '.md')).read_text() == (on / 'reviews' / (sid + '.md')).read_text(), sid
print('four kills, five starts: the same %d tasks, no advisory task handed out twice, the same picks and the same tally' % len(t_run), flush=True)

# ---------------------------------------------------------------- 4. no prepared home to spare for advisory judges
tight = root / 'tight'
ended(tight, *scene(tight, dict(home_reserve=100000)))      # every prepared home is kept for the seats that count
t_tight = tasks(tight)
assert sorted(n for n in t_tight if advisory(n)) == sorted(n for n in adv if n.startswith('pilot_')), sorted(n for n in t_tight if advisory(n))[:8]
twin = lambda n, names: n.endswith('k') and n[:-1] in names       # control twins keep the same reserve: none here
assert not [n for n in t_tight if twin(n, t_tight)] and picks(tight) == want
assert sorted(n for n in t_tight if not advisory(n)) == sorted(n for n in t_off if not twin(n, t_off))
log = (tight / 'sched.log').read_text()
assert 'kept for the seats that count' in log and 'advisory step' not in log
k = read(tight / 'pilots.json')
assert all(k['looks'][v]['close']['t0']['status'] == 'not examined' and k['looks'][v]['close']['t0']['level'] == 'none' for v in versions)
assert 'Close look' not in (tight / 'reviews/S1.md').read_text() and read(tight / 'plan/state.json')['readers'] == []
print('no home to spare: no advisory judge was asked, the probes and the motion measure ran, the scene ended with the same picks')
