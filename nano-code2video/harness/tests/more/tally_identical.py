# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Judge seats that nobody is asked about, because their two pictures are the same picture (lib.judge, ask.py).

Such a seat gets "tie" on every question, marked identical. What the scheduler makes of it:

1. The counting rules, called directly: a contest of only such seats is decided (the first stays) and its record
   says `outcome: identical`; such a seat is a tie and never a vote for a side; it does not stand in for a judge who
   was asked and gave no answer (that contest still has no ballot); its text is no judge's remark.
2. A whole scene whose render tasks all leave the same pictures (CASE=identical, see _scene.py): it ends well, no
   pair of pictures is sent to a judge, every contest names itself identical and keeps the first or the holder, no
   review quotes the stand-in text; a scheduler that is killed and started again, and a redo of the shot stage, ask
   nobody either, and the running record of these seats stays where it is and names each seat once.
3. A scene in which only the hero's crops are the same in both round-2 versions (CASE=samehero): the hero is not
   voted on and version a stays, while every other contest is voted as usual; control twins go to the record only.
"""
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403  (a private run, lib, module(), root, tree)

# ---------------------------------------------------------------- 1. the counting rules
s = module()
SAME_TEXT = 'identical pictures, not sent to a judge: mean difference 0.000 of 255, largest 0'
tie = dict(better='tie', reason=SAME_TEXT, identical=True, measure=dict(mean=0.0, peak=0, share=0.0), model='codex')
real = dict(better='L', reason='The left one is sharper.')


def seat(name, flip):
    return (name, None, None, None, 'codex', flip, 'a', 'b')


def stops(f, what):
    try:
        f()
    except s.NoBallot:
        return
    raise AssertionError(what)


win, st = s.standings(['a', 'b'], [seat('x', False), seat('y', True)], dict(x=tie, y=tie))
assert win == 'a' and st['pairs'][0]['votes'] == [0, 0, 2], st
assert st['pairs'][0]['identical'] == 2 and st['pairs'][0]['outcome'] == 'identical', st
win, st = s.standings(['a', 'b'], [seat('x', False), seat('y', True)], dict(x=tie, y=real))       # y sits flipped: its left is b
assert win == 'b' and st['pairs'][0]['votes'] == [0, 1, 1] and st['pairs'][0]['identical'] == 1 and 'outcome' not in st['pairs'][0], st
win, st = s.standings(['a', 'b'], [seat('x', False)], dict(x=real))
assert win == 'a' and st['pairs'][0] == dict(a='a', b='b', votes=[1, 0, 0]), 'the record of a contest without such a seat changed: %r' % st
stops(lambda: s.standings(['a', 'b'], [seat('x', False), seat('y', True)], dict(x=tie)),
      'a seat that was asked and gave nothing was covered by a seat that was not asked')
stops(lambda: s.standings(['a', 'b'], [], {}), 'a contest without seats elected somebody')

x = dict(check=dict(rules_failed=[]))
pt = dict(better_frame='tie', more_things='tie', finer_detail='tie', reason=SAME_TEXT, identical=True)
its = [(pt, False, 'f1', 'frame'), (pt, True, 'cc', 'crop')]
w, why, v = s.decide(x, dict(x), its, [('tie', False)], (1, 1))
assert w is x and why == 'no difference found: the first' and v['better_frame'] == [0, 0, 2] and v['more_alive'] == [0, 0, 1], (why, v)
assert v['better_frame'].same == 2 and v['better_frame_frames'].seats == 1 and not s.empty(v['more_alive'])
stops(lambda: s.decide(x, dict(x), its, [], (2, 0)), 'strip judges were asked and none answered: no ballot on motion')
stops(lambda: s.decide(x, dict(x), its + [({}, False, 'f2', 'frame')], [('tie', False)], (1, 1)),
      'a frame judge was asked and gave nothing: the frames have no ballot')
w, why, v = s.decide(x, dict(x), its + [(dict(better_frame='R', more_things='tie', finer_detail='tie', reason='r'), False, 'f2', 'frame')],
                     [('tie', False)], (1, 1))
assert w is not x and why.startswith('better frame') and v['better_frame_frames'] == [0, 1, 1], (why, v)
assert s.said(tie) is None and s.said(pt) is None and s.said(real) == real['reason'] and s.said(None) is None
assert s.same_note(dict(x=tie, y=real), [seat('x', 0), seat('y', 0)]) == dict(identical=1) and s.same_note(dict(y=real), [seat('y', 0)]) == {}
c = s.count([(tie, False), (None, True), (real, True)], 'better')
assert c == [0, 1, 1] and (c.seats, c.same) == (3, 1) and not s.empty(c) and s.empty(s.count([(tie, False), (None, True)], 'better'))
assert not s.empty(s.count([(tie, False)], 'better')) and s.empty(s.count([], 'better')) and s.empty([0, 0, 0]) and not s.empty([0, 0, 1])

# the record of such seats follows the seats: one that is asked after all (its pictures differ now) leaves it, and a
# stale mark of the same name does not answer in its place
pics = []
for colour, name in (('red', 'LEFT.png'), ('green', 'RIGHT.png')):
    q = root / name
    subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', 'color=%s:s=32x32' % colour, '-frames:v', '1', q], check=True)
    pics.append((q, name))
write(run / 'reports/identical.json', dict(z=tie, y=tie))
lib.C.SAME['z'] = tie
asked = []
real_ask, real_control, real_wait, real_ballot = lib._ask, lib._control, lib.wait, lib.ballot
lib._ask = lambda name, *a, **k: asked.append(name) or run / 's' / name
lib._control = lambda *a, **k: None
lib.wait = lambda names: {}
lib.ballot = lambda *a, **k: dict(real)
try:
    assert lib.judge('z', 'Which?', pics, 'better_schema.json', model='codex') is not None and asked == ['z'] and 'z' not in lib.C.SAME
    got = lib.judged([('z', 'Which?', pics, 'better_schema.json', 'codex')])
finally:
    lib._ask, lib._control, lib.wait, lib.ballot = real_ask, real_control, real_wait, real_ballot
assert got == dict(z=real) and sorted(lib.read_json(run / 'reports/identical.json')) == ['y'], (got, lib.read_json(run / 'reports/identical.json'))
print('counting: a contest of seats nobody was asked about keeps the first; such a seat is a tie, not a judge', flush=True)

# ---------------------------------------------------------------- 2. a scene whose pictures are all the same
PAIR = ('cj_', 'lj_', 'sj_', 'mv_', 'hj_', 'pj', 'mj', 'fj_', 'lv_')          # the names of the seats of every blind comparison
out_root = Path(tempfile.mkdtemp(prefix='tally_identical-'))


def scene(run, case, kill=None, *args):
    env = dict(os.environ, CASE=case)
    env.pop('KILL', None)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run), *args], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return p.returncode, p.stdout


def read(p):
    return json.loads(Path(p).read_text())


def tasks(run):
    return sorted(p.stem for p in (run / 'tasks').glob('*.json'))


def events(run, ev):
    return [e for e in map(json.loads, (run / 'events.jsonl').read_text().splitlines()) if e.get('ev') == ev]


def picks(run):
    st = lambda n: read(run / 'stage' / (n + '.json'))
    lk, sh, fx, fin = st('3-look'), st('4-shots'), st('5-fix'), st('5b-look')
    return dict(look=lk['winner'], accepted=sh['accepted'], hero=[sh['hero'].get('winner'), sh['hero'].get('outcome')],
                layers={k: v.get('winner') for k, v in (sh.get('layers') or {}).items()},
                shots={sid: [r['winner'], r.get('outcome')] for sid, r in sh['shots'].items()},
                fix={sid: [f['version'], f.get('fixed'), f.get('fix')] for sid, f in fx['shots'].items()},
                finish={sid: v['winner'] for sid, v in fin['look'].items()}, tasks=tasks(run))


def check_identical(run):
    lk, sh, fx, fin = (read(run / 'stage' / (n + '.json')) for n in ('3-look', '4-shots', '5-fix', '5b-look'))
    assert not [n for n in tasks(run) if n.startswith(PAIR)], 'a pair of equal pictures was sent to a judge: %s' % [n for n in tasks(run) if n.startswith(PAIR)][:8]
    seats = read(run / 'reports/identical.json')
    assert seats and all(n.startswith(PAIR) and a['identical'] is True and a['measure']['peak'] == 0 for n, a in seats.items()), sorted(seats)[:8]
    # the lighting: two usable proposals, the same pictures, the first stays
    if lk.get('votes') is not None:
        assert lk['outcome'] == 'identical' and lk['winner'] == lk['valid'][0] and lk['votes'][lk['valid'][0]] == 0 and lk['identical'] == lk['votes']['tie'], lk
    # the hero: not a vote, version a stays
    h = sh['hero']
    assert h['winner'] == 'a' and h['outcome'] == 'identical' and h['identical'] == len(h['items']) > 0 and sh['accepted']['BB'] == 'r2_bb_a', h
    assert h['votes']['more_real'] == dict(a=0, b=0, tie=h['identical']) and 'same pictures' in h['why'], h
    # the layers: a pass that changes no picture is not taken
    for kind, r in (sh.get('layers') or {}).items():
        assert r['winner'] is None and all(e['outcome'] == 'identical' and not e['passes'] for e in r['votes'].values()), (kind, r['votes'])
    # the shots: the first author stays, by no vote
    for sid, r in sh['shots'].items():
        first = [c['name'] for c in r['candidates'] if c['valid']][0]
        assert r['winner'] == first and r['outcome'] == 'identical' and r['identical'] == len(r['items']) > 0, (sid, r['winner'], r.get('outcome'))
        assert all(q['outcome'] == 'identical' and q['rule'] == 'no difference found: the first' for q in r['pairs']), r['pairs']
        assert all(sum(x[k] for k in x if k != 'tie') == 0 for x in r['votes'].values()), r['votes']
    # the fix: the same pictures as before, the version before stays; the finish: the file as it is stays
    fixes = [f.get('fix') for f in fx['shots'].values()]
    assert not any(f.get('fixed') for f in fx['shots'].values()) and any(x and x.startswith('the same pictures as before the fix') for x in fixes), fixes
    for f in fx['shots'].values():
        if 'fix_votes' in f:
            assert f['fix_votes']['identical'] == f['fix_votes']['tie'] > 0 and f['fix_reasons'] == [None] * len(f['fix_reasons']), f
    for sid, r in fin['look'].items():
        assert r['winner'] == 'asis', (sid, r)
        for tag, e in r['finishes'].items():
            if e.get('usable'):
                assert e['outcome'] == 'identical' and e['score'] == 0 and e['reasons'] == [None] * len(e['reasons']), (sid, tag, e)
    # what is written down: each seat once; no text handed to a session quotes the stand-in answer
    assert len(events(run, 'identical')) == len(seats), (len(events(run, 'identical')), len(seats))
    for p in list((run / 'reviews').glob('*.md')) + list((run / 'notes').glob('*.md')) + list((run / 's').glob('*/PROMPT.md')):
        assert 'not sent to a judge' not in p.read_text(errors='replace'), p
    return seats


run = out_root / 'same'
rc, out = scene(run, 'identical')
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists() and not (run / 'failed.flag').exists(), out[-3000:]
seats = check_identical(run)
want = picks(run)
print('a scene of equal pictures ended well: %d seats not asked, every contest named identical, the first or the holder kept' % len(seats), flush=True)

# killed in the shot stage and started again: nobody is asked, the same outcome, each seat written down once
run2 = out_root / 'killed'
rc, out = scene(run2, 'identical', 'before_4-shots')
assert rc == -signal.SIGKILL and 'KILL before 4-shots.json' in out, (rc, out[-2000:])
rc, out = scene(run2, 'identical')
assert rc == 0 and (run2 / 'stop.flag').exists(), out[-3000:]
assert sorted(check_identical(run2)) == sorted(seats) and picks(run2) == want, 'a restart changed what a scene of equal pictures decides'
print('killed before the shot stage was written and started again: nobody asked, the same outcome', flush=True)

# the shot stage made again: the record of these seats stays, nobody is asked, nothing is written down twice
p = subprocess.run([sys.executable, '-B', str(tree / 'redo.py'), str(run), '--from', '4-shots'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
assert p.returncode == 0 and (run / 'reports/identical.json').exists() and not list(run.glob('redo-*/reports/identical.json')), p.stdout
assert not (run / 'stage/4-shots.json').exists() and read(run / 'reports/identical.json') == seats
rc, out = scene(run, 'identical')
assert rc == 0 and (run / 'stop.flag').exists(), out[-3000:]
assert sorted(check_identical(run)) == sorted(seats) and picks(run) == want, 'a redo changed what a scene of equal pictures decides'
print('redo.py took the scene back to the shot stage: the record stayed, nobody was asked, each seat is written down once', flush=True)

# ---------------------------------------------------------------- 3. only the hero's crops are the same
run = out_root / 'samehero'
rc, out = scene(run, 'samehero')
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists(), out[-3000:]
sh, fx, fin = (read(run / 'stage' / (n + '.json')) for n in ('4-shots', '5-fix', '5b-look'))
h = sh['hero']
assert h['winner'] == 'a' and h['outcome'] == 'identical' and not [n for n in tasks(run) if n.startswith('hj_')], h
assert sorted(read(run / 'reports/identical.json')) == sorted('hj_%d_%d' % (k, j) for k in range(h['identical'] // 2) for j in range(2)), h
for sid, r in sh['shots'].items():                  # every other contest is a vote like any other
    assert 'outcome' not in r and 'identical' not in r and all('outcome' not in q for q in r['pairs']), (sid, r.get('outcome'))
    assert [n for n in tasks(run) if n.startswith('pj') and '_%s_' % sid in n], sid
assert any(f.get('fixed') for f in fx['shots'].values()) and any(v['winner'] != 'asis' for v in fin['look'].values()), 'the other contests were not voted'
names = set(tasks(run))
twins = sorted(n for n in names if n.endswith('k') and n[:-1] in names and n[:-1].startswith(PAIR))
seat_names = [it['judge'] for r in sh['shots'].values() for it in r['items']]
assert seat_names and not [n for n in seat_names if n.endswith('k')], 'a control twin sits among the seats of a contest'
lines = [json.loads(x) for x in (run / 'reports/controls.jsonl').read_text().splitlines()] if (run / 'reports/controls.jsonl').exists() else []
assert sorted(x['control'] for x in lines) == twins, (twins, [x['control'] for x in lines])
assert not [n for n in names - set(twins) if n.endswith('k') and n.startswith(PAIR)], 'a seat of the scheduler is named like a control twin'
print('only the hero\'s crops equal: version a kept without a vote; %d other pair seats voted, %d control twins on record only'
      % (len([n for n in names if n.startswith(PAIR)]) - len(twins), len(twins)))
