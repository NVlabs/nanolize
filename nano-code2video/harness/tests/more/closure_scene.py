# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`closure` on a whole scene: what the report-only checks find is acted on or closed (closure.py), on the stand-in
scene with both judge families (_scene.py, _closure_scene.py). The play is the fault as it happened, with made-up
things: S1 has an element that every judge rejects in every version and a named thing that is never visible; the
fix session of S2 hides a named thing and leaves an element that 5 of 6 judges passed with 2 of 6.

B  `closure` off (the default): the fault. The flags stay flags, nobody looks at a fix version, the fix of S2 is
   kept though it hides what the plan names. Nothing of closure appears: no task, no file, no record, no log line.
A  "act": every flag is settled. In S1 the rejected element is a note by rule and the invisible thing a note by the
   triage seat, and the review of the fix session carries it; the fix is looked at, the element is still rejected,
   it gets one more round (S1fix2) and is then written down as left, with the bound. In S2 every flag is dismissed
   and the fix session is handed byte for byte what it is handed in B; the look at its fix finds the shot worse and
   the fix is not kept; the finish the look pass chose for it leaves the element with 2 of 6 judges and is not kept
   either, while the finish of S1, which changes no judge's answer, is. Nothing is open when the scene ends; the report carries the tally and what was left; what
   arrives later (`python3 pilots.py RUN`) opens nothing.
C  "report": the tasks of B and the triage seats, nothing else; the same picks, reviews and prompts as B. A seat
   that ends without an answer is asked once more. A fault stands as left, with the note that went nowhere."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='closure_scene-'))
VOLATILE = ('deadline', 'hard', 'born', 'question', 'dir')
BASE = dict(fable=True, checks_for='all', election_short=False, inject=['tagged'])
PLAY = dict(
    targets=dict(S2=[dict(part='BB_thing_02', mode='direct', what='a cube of the middle pile (stand-in: hide)'),
                     dict(part='AA_thing_01', mode='direct', what='a cube of the left pile (stand-in: no fault)'),
                     dict(box=[.4, .4, .6, .6], risk='contact', what='the cube that lies on its side (stand-in: pass)')]),
    seen=dict(S2={'1': False}),
    close=dict({'S2' + c: dict(t2=[0, 1]) for c in 'abc'}, S2fix=dict(t2=[1, 3])), finish=dict(S2=dict(t2=[1, 3])), asis=dict(S2=dict(t2=[0, 1])),
    card=dict(S1='three piles of boxes', S2='three piles of boxes (stand-in: no fault)'), motion=dict(S1=.002), round='new')
PROBES = ('pilot_', 'qc_')        # tasks whose files name the run's own folders or times (as votes_waves.py leaves them out)
MINE = ('triage_', 'pilot_probe_S1fix', 'pilot_probe_S2fix', 'close_S1fix', 'close_S2fix', 'S1fix2', 'lock_S1fix2', 'fj2_', 'closef_', 'closea_', 'closer_')


def scene(run, config, play):
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(config), PLUG=str(here / '_closure_scene.py'), PLAY=json.dumps(play))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=800)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), \
        'the scene with %s: exit %s\n%s' % (config, p.returncode, p.stdout[-5000:])


def rd(p):
    return json.loads(Path(p).read_text())


def same_text(data, run):
    try:
        return data.decode().replace(str(run), '<RUN>').encode()
    except UnicodeDecodeError:
        return data


def handed(run):
    """Every task of a run: its record, its prompt and the files it was handed, without what differs from run to run."""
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
    return dict(look=lk['winner'], shots={sid: [r['winner'], r['rule']] for sid, r in sh['shots'].items()},
                fix={sid: [f['version'], f.get('fixed'), f.get('fix')] for sid, f in fx['shots'].items()},
                finish={sid: v['winner'] for sid, v in fin['look'].items()},
                farm=[[g['sid'], g['version'], os.path.relpath(g['blend'], run), g.get('pick')] for g in rd(run / 'farm/plan.json')['groups']],
                frames=sorted(p.name for p in (run / 'farm/out').glob('*.png')),
                reviews={p.name: same_text(p.read_bytes(), run).decode() for p in sorted((run / 'reviews').glob('*.md'))})


def ledger(run):
    return {x['id']: x for x in rd(run / 'findings.json')['items']}


def before_finish(run):
    """The names of the tasks that were handed out before the look pass began (the fix stage and all before it)."""
    born = {p.stem: rd(p)['born'] for p in (run / 'tasks').glob('*.json')}
    first = min(b for n, b in born.items() if n.startswith('lk_'))
    return {n for n, b in born.items() if b < first and n != 'pilot_motion'}


# ---------------------------------------------------------------- B: off. The fault as it happened
B = root / 'B'
scene(B, BASE, PLAY)
hB, pB, dB = handed(B), picks(B), rd(B / 'pilots.json')
won = {sid: v[0] for sid, v in pB['shots'].items()}
flags = {f['id']: f for f in dB['flagged']}
assert flags['close:S1:t0']['level'] == 'address' and 'targets:S1:2' in flags and 'targets:S2:1' in flags and 'motion:S1:low' in flags, sorted(flags)
assert [k for k in flags if k.startswith('card:S1:')] and [k for k in flags if k.startswith('card:S2:')], sorted(flags)
assert pB['fix'] == dict(S1=['S1fix', True, 'accepted'], S2=['S2fix', True, 'accepted']), pB['fix']
assert not [t for t in dB['looks'] if 'fix' in t] and all(v['open'] == v['flagged'] for v in dB['tally'].values()), (sorted(dB['looks']), dB['tally'])
assert not (B / 'closure').exists() and not (B / 'findings.json').exists() and not list(B.glob('.findings*')) and not [n for n in hB if n.startswith(MINE)]
fxB = rd(B / 'stage/5-fix.json')
assert not [k for f in fxB['shots'].values() for k in f if 'closure' in k or k == 'fix_round'] and 'closure:' not in (B / 'sched.log').read_text()
assert 'To address in this fix' in pB['reviews']['S1.md'] and 'reviewer confirmed' not in ''.join(pB['reviews'].values())
p = subprocess.run([sys.executable, '-B', str(tree / 'report.py'), str(B), '--out', str(root / 'B.json')], capture_output=True, text=True)
assert p.returncode == 0 and 'findings' not in rd(root / 'B.json') and 'findings of' not in p.stdout, p.stdout[-800:] + p.stderr[-800:]
print('off: %d flags stay flags (%s), no fix version is looked at, both fixes are kept; nothing of closure in %d tasks, the records, the log, the report'
      % (len(flags), ', '.join(sorted(flags)), len(hB)), flush=True)
print('     the facts card: %s' % {k: (r.get('status'), r.get('changed'), {f: [v['binding'], v['shadow']] for f, v in (r.get('fields') or {}).items()})
                                   for k, r in dB['card'].items()}, flush=True)

# ---------------------------------------------------------------- A: act
A = root / 'A'
scene(A, dict(BASE, closure='act'), PLAY)
hA, pA, got, log = handed(A), picks(A), ledger(A), (A / 'sched.log').read_text()
assert 'closure:' in log and 'left out' not in log, [ln for ln in log.splitlines() if 'left out' in ln][:5]
assert pA['shots'] == pB['shots'] and pA['look'] == pB['look'], (pA['shots'], pB['shots'])
# nothing is open, and every flag of the pilots is in the ledger
dA = rd(A / 'pilots.json')
assert not [x for x in got.values() if x['state'] == 'open'] and rd(A / 'findings.json')['scene']['tally']['open'] == 0
assert not {f['id'] for f in dA['flagged']} - set(got) and set(flags) <= set(got), sorted({f['id'] for f in dA['flagged']} - set(got))
# S1: the rejected element is a note by rule; the thing that is never visible is a note by the seat; the fix session reads it
t0, small = got['close:S1:t0'], got['targets:S1:2']
assert t0['history'][0]['state'] == 'note' and t0['history'][0]['by'] == 'rule', t0
assert small['state'] == 'note' and small['by'] == 'triage_S1' and small['note'].startswith('The thing F'), small
notes = (A / 'closure/S1/notes.md').read_text()
assert '## Findings of the checks that a reviewer confirmed' in notes and small['note'] in notes
assert pA['reviews']['S1.md'] == pB['reviews']['S1.md'] + notes and (A / 's/S1fix/inputs/REVIEW.md').read_text() == (A / 'reviews/S1.md').read_text()
assert hA['S1fix'][1] == hB['S1fix'][1], 'the prompt of the fix session is the same: the notes are in its review'
# ... the fix is looked at: the element is still rejected by every family, so it gets its one round, and then it is left
fxA = rd(A / 'stage/5-fix.json')['shots']
assert pA['fix']['S1'] == ['S1fix2', True, 'accepted (round 2)'] and fxA['S1']['fix_round'] == 2, pA['fix']
rounds = fxA['S1']['closure_rounds']
assert len(rounds) == 1 and rounds[0]['base'] == 'S1fix' and rounds[0]['version'] == 'S1fix2' and rounds[0]['result'] == 'accepted' and rounds[0]['votes']['after'] > rounds[0]['votes']['before'], rounds
assert rd(A / 'closure/S1/second_S1fix.json')['worse'] == [] and rd(A / 'closure/S1/second_S1fix2.json')['worse'] == []
r2 = (A / 'reviews/S1.r2.md').read_text()
assert 'round 2' in r2 and 'To address in this fix' in r2 and 'the lamp cube on the middle pile' in r2 and (A / 's/S1fix2/inputs/REVIEW.md').read_text() == r2
assert hA['S1fix2'][1] == hA['S1fix'][1], 'a round is a fix session like the first'
assert t0['state'] == 'left' and t0['by'] == 'closure' and 'still reject it in the delivered version S1fix2' in t0['why'] and 'closure_rounds 1' in t0['why'], t0
assert t0['after'] == 'still' and t0['after_version'] == 'S1fix2' and t0['after_passes'] == [0, 6] and small['after'] == 'still' and small['after_version'] == 'S1fix2'
assert rd(A / 'closure/spent.json') == dict(sessions=['S1fix2']) and dA['chosen']['S1'] == 'S1fix2'
# S2: every flag is dismissed, and its fix session is handed what it is handed without closure
s2 = {k: x for k, x in got.items() if x['shot'] == 'S2' and x.get('version') != 'S2fix' and x['source'] != 'motion'}
assert 'targets:S2:1' in s2 and [k for k in s2 if k.startswith('card:')] and all(x['state'] == 'dismissed' for x in s2.values()), {k: x['state'] for k, x in s2.items()}
assert s2['targets:S2:1']['by'] == 'triage_S2' and (A / 'closure/S2/notes.md').read_text() == ''
assert pA['reviews']['S2.md'] == pB['reviews']['S2.md'] and hA['S2fix'] == hB['S2fix'], 'a dismissed flag changed what the fix session of S2 is handed'
# ... the look at its fix: the element passes fewer judges than before and a named thing is gone. The fix is not kept
words = pA['fix']['S2'][2]
assert pA['fix']['S2'][:2] == [won['S2'], False] and words.startswith('rejected: the close look at the fix: '), pA['fix']['S2']
assert 'passes 2 of 6 judges, before it passed 5 of 6' in words and 'BB_thing_02 (direct) was visible where the plan says and no longer is' in words, words
assert dA['chosen']['S2'] == won['S2'] and 'closure_rounds' not in fxA['S2'], (dA['chosen'], fxA['S2'].get('closure_rounds'))
assert [g[:2] for g in pA['farm']] == [['S1', 'S1fix2'], ['S2', won['S2']]] and [g[:2] for g in pB['farm']] == [['S1', 'S1fix'], ['S2', 'S2fix']], (pA['farm'], pB['farm'])
# what the fix stage and the stages before it handed out: all of B unchanged but the review of S1's fix session, and closure's own tasks
eA, eB = before_finish(A), before_finish(B)
assert eB <= eA and not [n for n in eA - eB if not n.startswith(MINE)], (sorted(eB - eA)[:8], sorted(n for n in eA - eB if not n.startswith(MINE))[:8])
differ = sorted(n for n in eB if hA[n] != hB[n] and not n.startswith(PROBES))
assert differ == ['S1fix'] and set(hA['S1fix'][2]) == set(hB['S1fix'][2]) and [k for k in hA['S1fix'][2] if hA['S1fix'][2][k] != hB['S1fix'][2][k]] == ['REVIEW.md'], differ
mine = sorted(n for n in hA if n.startswith(MINE))
want = ['S1fix2', 'lock_S1fix2', 'pilot_probe_S1fix', 'pilot_probe_S1fix2', 'pilot_probe_S2fix', 'triage_S1', 'triage_S2']
want += ['close_%s_%s%d' % (v, fam, j) for v in ('S1fix_t0', 'S1fix2_t0', 'S2fix_t2') for fam in ('codex', 'claude') for j in range(3)]
dim = pB['finish']['S2']
want += ['%s_%s_%s%d' % (side, v, fam, j) for side in ('closef', 'closea') for v in ('S1fix2_%s_t0' % dim, '%s_%s_t2' % (won['S2'], dim))
         for fam in ('codex', 'claude') for j in range(3)]
want += ['closer_S1fix2_%s' % dim, 'closer_%s_%s' % (won['S2'], dim)]     # one task per shot renders the elements' frames of both files
assert sorted(n for n in mine if not n.startswith(('fj2_', 'triage_S1_end'))) == sorted(want), sorted(set(mine) ^ set(want))
assert len([n for n in mine if n.startswith('fj2_S1_') and not n.endswith(('k', 'r'))]) == 9, [n for n in mine if n.startswith('fj2_')]
# the look pass: the finish of S1 is kept (the judges answer as before it); the finish of S2 made its element worse and is not kept
lkA = rd(A / 'stage/5b-look.json')
assert pB['finish'] == dict(S1=dim, S2=dim) and dim != 'asis' and pA['finish'] == dict(S1=dim, S2='asis'), (pA['finish'], pB['finish'])
assert lkA['look']['S1']['closure'] == dict(looked=['t0'], skipped=[], worse=[]) and lkA['shots']['S1']['look'] == dim, lkA['look']['S1'].get('closure')
assert lkA['look']['S2']['refused'] == dim and 'passes 2 of 6 judges, before it passed 5 of 6' in lkA['look']['S2']['closure']['worse'][0], lkA['look']['S2']
assert (A / 'dailies/6-look-S1/mid_small.jpg').is_file()
assert not (A / 'dailies/6-look-S2/mid_small.jpg').exists(), 'the daily still shows a refused finish'
assert 'look' not in lkA['shots']['S2'] and lkA['shots']['S2'] == rd(A / 'stage/5-fix.json')['shots']['S2']
assert pA['farm'][0][2].startswith('s/lk_S1_%s/' % dim) and pA['farm'][1][2].startswith('s/lock_%s/' % won['S2']) and pB['farm'][1][2].startswith('s/lk_S2_%s/' % dim), (pA['farm'], pB['farm'])
# the end of the scene: what came after the fix stage went to one seat per shot; the report carries the tally and what was left
slow = got['motion:S1:low']
assert slow['state'] == 'left' and slow['by'] == 'triage_S1_end' and slow['note'].startswith('The thing F1') and 'after the last author session' in slow['why'], slow
assert sorted(n for n in hA if n.startswith('triage_') and n.endswith('_end')) == ['triage_S1_end'] and 'little visible motion' in hA['triage_S1_end'][1]
cards = {k: (x['state'], x['by']) for k, x in got.items() if x['source'] == 'card'}
assert all(v in (('dismissed', 'rule'), ('note', 'triage_S1'), ('dismissed', 'triage_S2')) for v in cards.values()), cards
p = subprocess.run([sys.executable, '-B', str(tree / 'report.py'), str(A), '--out', str(root / 'A.json')], capture_output=True, text=True)
rep = rd(root / 'A.json')['findings'] if p.returncode == 0 else None
assert rep and rep['tally']['open'] == 0 and rep['tally']['items'] == len(got) and rep['ended'] is True, p.stdout[-800:] + p.stderr[-800:]
left = {x['id']: x for x in rep['left']}
assert rd(root / 'A.json')['shots']['S1'].get('fix_votes_delivered') and rd(root / 'A.json')['shots']['S1']['rounds'][0]['version'] == 'S1fix2', 'the report names the votes of the round that is delivered'
assert left['close:S1:t0']['shot'] == 'S1' and left['close:S1:t0']['frames'] == [6, 6] and 'closure_rounds 1' in left['close:S1:t0']['why'], left
assert 'findings of the report-only checks: %d (' % len(got) in p.stdout and '    left: S1 frame 6 | the lamp cube on the middle pile' in p.stdout, p.stdout[-1500:]
sp = rep['spent']
assert sp['author_sessions'] == ['S1fix2'] and sp['triage_seats'] == len([n for n in hA if n.startswith('triage_')]) and sp['second_looks'] == 3 and sp['finish_looks'] == 2, sp
assert sp['fix_look_probes'] == 3 and sp['fix_look_judges'] == 18 and sp['finish_look_judges'] == 24 and sp['finish_look_renders'] == 2 and sp['frames_rendered'] == 4, sp
assert sp['triage_seats_minutes'] > 0 and sp['finish_look_judges_minutes'] > 0 and '    closure started: 1 author session(s)' in p.stdout, (sp, p.stdout[-600:])
# after the scene: `python3 pilots.py RUN` takes in what arrived late; it settles and opens nothing
snap = {k: (x['state'], x['by'], x['why']) for k, x in got.items()}
p = subprocess.run([sys.executable, '-B', str(tree / 'checks' / 'pilots.py'), str(A)], capture_output=True, text=True)
assert p.returncode == 0 and json.loads(p.stdout[p.stdout.index('{'):])['findings']['tally']['open'] == 0, p.stdout[-800:] + p.stderr[-800:]
assert {k: (x['state'], x['by'], x['why']) for k, x in ledger(A).items()} == snap and sorted(handed(A)) == sorted(hA), 'a late look changed what was settled'
t = rep['tally']
print('act: %d findings: note %d, dismissed %d, left %d, open %d; S1 delivered as S1fix2 after one more round, the fix of S2 not kept; %d tasks of closure'
      % (t['items'], t['note'], t['dismissed'], t['left'], t['open'], len(mine)), flush=True)
print('     the flags of the facts card: %s' % cards, flush=True)

# ---------------------------------------------------------------- C: report
C = root / 'C'
scene(C, dict(BASE, closure='report'), dict(PLAY, silent=['triage_S1']))
hC, pC, gotC, log = handed(C), picks(C), ledger(C), (C / 'sched.log').read_text()
assert 'closure:' in log and 'left out' not in log, [ln for ln in log.splitlines() if 'left out' in ln][:5]
seats = sorted(n for n in hC if n.startswith('triage_'))
assert sorted(set(hC) - set(seats)) == sorted(hB) and not [n for n in hB if hC[n] != hB[n] and not n.startswith(PROBES)], (
    sorted(set(hC) ^ set(hB) - set(seats))[:8], sorted(n for n in hB if hC.get(n) != hB[n])[:8])
assert pC == pB, [k for k in pB if pC[k] != pB[k]]
assert {'triage_S1', 'triage_S1r', 'triage_S2'} <= set(seats) and hC['triage_S1r'][1:] == hC['triage_S1'][1:], seats
assert not [x for x in gotC.values() if x['state'] == 'open'] and not list((C / 'closure').glob('*/second_*')) + list((C / 'closure').glob('*/finish_*')) and not (C / 'closure/spent.json').exists()
small, t0 = gotC['targets:S1:2'], gotC['close:S1:t0']
assert small['state'] == 'left' and small['by'] == 'triage_S1r' and small['note'].startswith('The thing F') and '"report"' in small['why'], small
assert t0['state'] == 'note' and t0['by'] == 'rule' and t0['after'] == 'unverified' and t0['after_version'] == 'S1fix', t0
assert gotC['targets:S2:1']['state'] == 'dismissed' and (C / 'closure/S1/notes.md').read_text() == ''
print('report: the tasks of the scene without closure and %d triage seats (one asked again), the same picks, reviews and prompts; %d findings, none open'
      % (len(seats), len(gotC)))
