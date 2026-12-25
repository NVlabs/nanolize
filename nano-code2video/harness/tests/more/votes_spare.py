# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A question that is not asked could not have changed anything (spare.py and its three uses in sched.py).

The proof is the same for each use: whenever the scheduler's rule keeps a seat back for good, the function that
decides gives the same decision, and the same text for the next stage, for EVERY answer that seat could have given,
no answer included. Here that is tried seat by seat (each seat: no answer, or any choice on every question of its
form), which is more than the scheduler tries at run time (it tries how the answers split, see spare.ways), on
many contests made at random and on every small one.

1. spare.py: its ways are exactly the splits that seat-by-seat answers can produce; a decision that quotes a judge
   is never settled; more ways than the cap, or an error in the trial, mean "ask".
2. `judge_waves`: lighting, cameras, fix, finishes. The rule (sched.moot, sched.finish_open) against the truth
   seat by seat, in both directions: it never spares a seat that matters, and it spares every seat that does not.
3. `election_short` and `checks_for: winner`: the three-way election as sched.review_rest runs it, with stand-in
   judges that answer from a prepared table, against the election on the whole table: the same candidate, the same
   review text, the same refusal; and the same again with every other answer the seats that were never asked
   could have given. sched.tally against the rule it replaces.
"""
import itertools
import json
import random
import sys
import time
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403  (a private run, lib, module(), tree)
import spare  # noqa: E402

s = module()
s.log = lambda *a: None
rnd = random.Random(20261220)
CHOICE = ('L', 'R', 'tie')
SAME = 'identical pictures, not sent to a judge: mean difference 0.000 of 255, largest 0'


def seat_by_seat(n, questions):
    """Every way n seats can answer, each on its own: no answer, or any choice on every question."""
    forms = [None] + [dict(zip(questions, c), reason=spare.MARK) for c in itertools.product(CHOICE, repeat=len(questions))]
    return itertools.product(forms, repeat=n)


def split_of(row, flips, questions):
    return tuple(tuple(s.votes_for([(a[q], f) for a, f in zip(row, flips) if a])) for q in questions) + (sum(1 for a in row if a),)


def result(fn, *a):
    try:
        return spare.frozen(fn(*a))
    except s.NoBallot as exc:
        return spare.frozen(['stopped', type(exc).__name__, str(exc)])


# ---------------------------------------------------------------- 1. spare.py
for n, nq in ((0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (1, 2), (2, 2), (3, 2), (1, 3), (2, 3), (3, 3)):
    qs = ('better', 'more_real', 'finer_detail')[:nq]
    flips = [rnd.random() < .5 for _ in range(n)]
    mine = [split_of(r, flips, qs) for r in spare.ways(flips, qs)]
    assert len(mine) == len(set(mine)) == spare.number([(flips, qs)]), (n, nq, len(mine), spare.number([(flips, qs)]))
    assert set(mine) == {split_of(r, flips, qs) for r in seat_by_seat(n, qs)}, 'the ways of %d seats on %d questions are not the splits seat by seat' % (n, nq)
assert spare.number([([False] * 6, ('a', 'b', 'c'))]) == 35832 and spare.number([([False], ('a',))] * 6) == 4096
total = lambda filled: sum(1 for row in filled for a in row if a and a['q'] == 'L')
assert spare.settled(lambda f: 'x', [([False, True], ('q',))]) and not spare.settled(total, [([False, True], ('q',))])
assert spare.settled(lambda f: total(f) > 5, [([False, False], ('q',))]), 'two seats cannot bring five votes'
assert not spare.settled(lambda f: [a and a.get('reason') for a in f[0]], [([False], ('q',))]), 'a result that quotes a judge was called settled'
assert not spare.settled(lambda f: 'x', [([False] * 6, ('a', 'b', 'c'))], cap=1000), 'more ways than the cap must mean: ask'
assert spare.outcomes(lambda f: 'x', [([False] * 6, ('a', 'b', 'c'))], cap=1000) is None


def boom(filled):
    raise ValueError('a broken rule')


try:
    spare.settled(boom, [([False], ('q',))], stops=(s.NoBallot,))
    raise AssertionError('an error in the trial was taken for a result')
except ValueError:
    pass
assert not s.moot('test', {}, [([('x', 0, 0, 0, 'claude', False)], ('better',))], lambda g: boom(g)), 'a trial that fails must mean: ask'
assert spare.joint(lambda r: max(r), [{'1', '2'}, {'3'}]) and not spare.joint(lambda r: max(r), [{'1', '4'}, {'3'}])
assert not spare.joint(lambda r: 'x', [None, {'3'}])
print('1 spare.py: the ways are the splits, quotes and errors and too many ways mean ask', flush=True)


# ---------------------------------------------------------------- 2. the second family's seats
def known(lean, flip, *more):
    """An answer of a first-family judge: for the side the contest leans to (lean: its share, and whether that side
    is the second candidate), otherwise anything; sometimes no answer."""
    share, second = lean
    if rnd.random() < .08:
        return None
    side = ('L' if flip else 'R') if second else ('R' if flip else 'L')
    return dict({q: side if rnd.random() < share else rnd.choice(CHOICE) for q in ('better',) + more}, reason='a remark')


def lean():
    return rnd.choice((0.0, 0.0, 0.5, 0.9, 1.0)), rnd.random() < .5


def same(*questions):
    return dict({q: 'tie' for q in questions}, reason=SAME, identical=True)


def truth(decide, got, held, questions):
    """Seat by seat: the results `decide` gives over every answer of the seats in `held`."""
    return {result(decide, dict(got, **{x[0]: a for x, a in zip(held, row)})) for row in seat_by_seat(len(held), questions)}


stats = {}


def tried(what, rule, real, both=True):
    """both: the rule must also spare whatever cannot matter (not asked of a contest too large to try: it asks)."""
    assert (rule == (len(real) == 1)) if both else (not rule or len(real) == 1), '%s: the rule says %s, seat by seat the seats %s change it (%d results)' % (
        what, 'spare' if rule else 'ask', 'cannot' if len(real) == 1 else 'can', len(real))
    c = stats.setdefault(what, [0, 0])
    c[0] += 1
    c[1] += rule


for case in range(600):                             # lighting: one count over all shots
    ask, got, p = [], {}, lean()
    for si in range(rnd.randint(1, 5)):
        twin = rnd.random() < .1                    # the two pictures of this shot are the same picture
        for j, model in enumerate(('codex', 'codex', 'claude')):
            x = ('lj_S%d_%d' % (si, j), 0, 0, 0, model, (si + j) % 2 == 1, 'S%d' % si)
            ask.append(x)
            if twin:
                got[x[0]] = same('better')
            elif model == 'codex':
                got[x[0]] = known(p, x[5])
    held = [x for x in ask if x[0] not in got]
    decide = lambda g: s.look_pick('L1', 'L2', [(g.get(x[0]), x[5]) for x in ask])
    tried('lighting', s.moot('lighting', got, [(held, ('better',))], decide), truth(decide, got, held, ('better',)))

t0 = time.time()
for case in range(400):                             # cameras: every pair is counted on its own
    names = ['lead'] + ['c%d' % i for i in range(1, rnd.randint(2, 4))]
    if len(names) == 4 and time.time() - t0 > 60:
        names = names[:3]
    mine, got, k, p = [], {}, 0, lean()
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            twin = rnd.random() < .08
            for m, model in enumerate(('codex', 'codex', 'claude')):
                x = ('cj_S1_%d%d_0_%d' % (i, j, m), 0, 0, 0, model, (k + m) % 2 == 1, names[i], names[j])
                mine.append(x)
                if twin:
                    got[x[0]] = same('better')
                elif model == 'codex':
                    got[x[0]] = known(p, x[5])
            k += 1
    held = [x for x in mine if x[0] not in got]
    decide = lambda g: s.cam_pick(names, mine, g)[0]
    tried('cameras', s.moot('S1', got, [([x], ('better',)) for x in held], decide), truth(decide, got, held, ('better',)))

for case in range(1500):                            # the fix: one count over three frames
    items, got, p = [], {}, lean()
    for vi, key in enumerate(('f1', 'f2', 'f3')):
        twin = rnd.random() < .1
        for j, model in enumerate(('codex', 'codex', 'claude')):
            x = ('fj_S1_%s_%d' % (key, j), 0, 0, 0, model, (vi + j) % 2 == 1, key)
            items.append(x)
            if twin:
                got[x[0]] = same('better')
            elif model == 'codex':
                got[x[0]] = known(p, x[5])
    held = [x for x in items if x[0] not in got]
    decide = lambda g: s.fix_verdict([(g.get(x[0]), x[5]) for x in items])[:2]
    tried('fix', s.moot('S1', got, [(held, ('better',))], decide), truth(decide, got, held, ('better',)))

QF = ('better', 'more_real')
t0 = time.time()
for case in range(500):                             # the finishes: each alone, then the choice among them
    by, got, kept = [], {}, {}
    for v in ('dim', 'dimmer', 'shallow')[:rnd.randint(1, 3)]:
        items, p = [], lean()
        for vi in range(3):
            twin = rnd.random() < .1
            for m, model in enumerate(('codex', 'codex', 'claude')):
                x = ('lv_S1_%s_%d_%d' % (v, vi, m), 0, 0, 0, model, (vi + m) % 2 == 1, 'S1', v)
                items.append(x)
                if twin:
                    got[x[0]] = same(*QF)
                elif model == 'codex':
                    got[x[0]] = known(p, x[5], 'more_real')
                else:
                    kept[x[0]] = x
        by.append((v, items))
    # seat by seat for each finish alone (a thousand answers of its three seats), then every combination of what
    # the finishes can come to; with two finishes and few seats also every answer of all seats at once
    alone = []
    for v, items in by:
        held = [x for x in items if x[0] in kept]
        def one(g, items=items):
            sc = s.finish_score([(g.get(x[0]), x[5]) for x in items])
            return sc and sc[:2]
        alone.append(sorted(truth(one, got, held, QF)))
    pick = lambda combo: spare.frozen(s.finish_best([(v, json.loads(r)) for (v, _), r in zip(by, combo)]))
    real = {pick(combo) for combo in itertools.product(*alone)}
    size = 1
    for a in alone:
        size *= len(a)
    wanted = s.finish_open('S1', got, by, kept)
    tried('finishes', not wanted, real, both=size <= 5 * spare.CAP)
    # finish by finish: one that is left out cannot change the choice whatever the others come to, and one that is
    # asked can, for some results of the others (seat by seat, every combination)
    for i, (v, _) in enumerate(by):
        can = False
        for others in itertools.product(*[a for k, a in enumerate(alone) if k != i]):
            if len({pick(others[:i] + (r,) + others[i:]) for r in alone[i]}) > 1:
                can = True
                break
        assert can or v not in wanted or size > 5 * spare.CAP, 'the seats of finish %s are asked, and seat by seat they cannot change the choice' % v
        assert not can or v in wanted, 'the seats of finish %s are left out, and seat by seat they can change the choice' % v
        c = stats.setdefault('finishes, finish by finish', [0, 0])
        c[0] += 1
        c[1] += v not in wanted
    held = [x for _, items in by for x in items if x[0] in kept]
    if len(held) <= 4 and time.time() - t0 < 90:
        def whole(g):
            scores = []
            for v, items in by:
                sc = s.finish_score([(g.get(x[0]), x[5]) for x in items])
                scores.append((v, sc and sc[:2]))
            return s.finish_best(scores)
        assert truth(whole, got, held, QF) == real, 'the choice among finishes tried in two steps differs from all seats at once'
        stats.setdefault('finishes, all seats at once', [0, 0])[0] += 1
for what, (n, spared) in sorted(stats.items()):
    print('2 %-28s %4d contests, %s' % (what, n, 'the same result as in two steps' if 'at once' in what else 'the second family spared in %4d' % spared), flush=True)
    assert n >= 100 or 'at once' in what, what
    assert 'at once' in what or 0 < spared < n, 'the contests made here do not show both cases: %s' % what

# ---------------------------------------------------------------- 3. the three-way election and the checklists
QP = ('better_frame', 'more_things', 'finer_detail')
KINDS = dict(s.VIEWS)


def old_tally(names, wins, tot):
    return sorted(names, key=lambda n: (-wins[n], -tot['better_frame_frames'][n], -tot['better_frame'][n], names.index(n)))[0]


for case in range(20000):                           # a candidate that has every one of its pairs has most pairs
    names = ['a', 'b', 'c', 'd'][:rnd.randint(2, 4)]
    wins = {n: 0.0 for n in names}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            wins[rnd.choice((names[i], names[j]))] += 1
    tot = {q: {n: rnd.randint(0, 12) for n in names} for q in ('better_frame_frames', 'better_frame')}
    assert s.tally(names, wins, tot) == old_tally(names, wins, tot), (names, wins, tot)


def checklist():
    ck = {q: rnd.choice(('yes', 'yes', 'no')) for q in s.QUESTIONS}
    ck.update(photo_or_render=rnd.choice(('photo', 'render')), why='why %d' % rnd.randint(0, 99),
              issues=[dict(issue='issue %d' % rnd.randint(0, 99), fix='fix') for _ in range(rnd.randint(0, 2))])
    return ck


def contest(codex, motion, fable):
    """Three candidates of one shot and a table of what every judge would answer if asked."""
    ok = [dict(name='S1' + c, valid=True, dir='', check=dict(rules_failed=['rule'] * rnd.randint(0, 1))) for c in 'abc']
    models = lambda n: ['codex'] * n + (['claude'] if fable else [])
    prs, world, twins = [], {}, set()
    clear = rnd.random() < .7                       # most elections have a favourite; the rest are close
    order = rnd.sample(range(3), 3)
    for i in range(3):
        for j in range(i + 1, 3):
            pj, mj = [], []
            fav = None if not clear else 'first' if order.index(i) < order.index(j) else 'second'
            for vi, key in enumerate(('f1', 'f2', 'f3', 'cc', 'cs')):
                twin = rnd.random() < .04
                for m, model in enumerate(models(codex)):
                    x = ('pj%d%d_S1_%s_%d' % (i, j, key, m), 0, 0, 'pair_schema.json', model, (vi + m) % 2 == 1, key)
                    pj.append(x)
                    if twin:
                        twins.add(x[0])
                        world[x[0]] = same(*QP)
                    elif rnd.random() < .06:
                        world[x[0]] = None
                    else:
                        side = {'first': 'R' if x[5] else 'L', 'second': 'L' if x[5] else 'R'}.get(fav)
                        world[x[0]] = dict({q: side if side and rnd.random() < .8 else rnd.choice(CHOICE) for q in QP}, reason='remark of ' + x[0])
            twin = rnd.random() < .04
            for m, model in enumerate(models(motion)):
                x = ('mj%d%d_S1_strip_%d' % (i, j, m), 0, 0, 'better_schema.json', model, m % 2 == 1, 'strip')
                mj.append(x)
                if twin:
                    twins.add(x[0])
                    world[x[0]] = same('better')
                else:
                    world[x[0]] = None if rnd.random() < .1 else dict(better=rnd.choice(CHOICE), reason='remark of ' + x[0])
            prs.append((i, j, pj, mj))
    checks = {}
    for e in ok:
        checks[e['name']] = [('ck%s_%s' % ('' if m == 'codex' else 'f', e['name']), 0, 0, 'check_schema.json', m) for m in models(1)]
        for x in checks[e['name']]:
            world[x[0]] = None if rnd.random() < .05 else checklist()
    return ok, prs, checks, world, twins


def record(ok, rec, got):
    return dict(candidates=[dict(name=e['name'], valid=True, why=None, fallback=False, proof=None, rules_failed=e['check']['rules_failed'],
                                 timing=None, moving=None, visible=None, checklist=got.get('ck_' + e['name']),
                                 checklist_claude=got.get('ckf_' + e['name'])) for e in ok], **rec)


def whole(ok, prs, world):
    """The election with every seat asked: (the elected, the review text and whether a fix session opens) or the refusal."""
    try:
        win, rec, _ = s.elect(ok, prs, world)
    except s.NoBallot as exc:
        return 'refused: %s' % exc
    return win['name'], s.review_text('S1', record(ok, rec, world), win['name'])


def short(ok, prs, checks, world, twins, every, cut):
    """The election as the scheduler runs it: what is asked first, then sched.review_rest with judges who answer
    from the table. Returns the same as whole(), the seats never asked and the number of times judges were waited for."""
    later = [x[:5] for _, _, pj, _ in prs for x in pj if cut and KINDS[x[6]] == 'crop' and x[0] not in twins]
    held = {x[0] for x in later}
    asked = set(checks) if every else set()
    first = [x[0] for _, _, pj, mj in prs for x in pj + mj if x[0] not in held] + [x[0] for n in asked for x in checks[n]]
    got, waves, seen = {n: world[n] for n in first}, [1], set(first)
    def judged(seats, **kw):
        assert not {x[0] for x in seats} & seen, 'a seat was asked twice'
        seen.update(x[0] for x in seats)
        waves[0] += 1
        return {x[0]: world[x[0]] for x in seats}
    s.hand, s.judged = (lambda x, later=None: None), judged
    try:
        left = s.review_rest([dict(id='S1')], {'S1': ok}, {'S1': prs}, checks, later, asked, got)
    except s.NoBallot as exc:
        return 'refused: %s' % exc, [], waves[0], asked
    win, rec, wins = s.elect(ok, prs, got)
    never = left.get('S1', [])
    if never:                                       # only close views of the pair the elected one is not in
        assert wins[win['name']] == 2
        for i, j, pj, _ in prs:
            if any(x[0] in never for x in pj):
                assert win['name'] not in (ok[i]['name'], ok[j]['name']) and all(KINDS[x[6]] == 'crop' for x in pj if x[0] in never)
    assert win['name'] in asked, 'the elected version has no checklists'
    return (win['name'], s.review_text('S1', record(ok, rec, got), win['name'])), never, waves[0], asked


seen3 = dict(elections=0, spared=0, seats=0, refused=0, three=0, other_checks=0, small=0, exhaustive=0, six=0, tried=0)
t0 = time.time()
for case in range(4000):
    if time.time() - t0 > 170:
        break
    fable = rnd.random() < .7
    codex, motion = rnd.choice((1, 2, 2)), rnd.choice((0, 1, 2)) if fable else rnd.choice((1, 2))
    s.CFG.update(frame_first=True, fable=fable, pair_judges=codex, motion_judges=motion)
    ok, prs, checks, world, twins = contest(codex, motion, fable)
    full = whole(ok, prs, world)
    for every, cut in ((False, True), (False, False), (True, True)):
        got, never, waves, asked = short(ok, prs, checks, world, twins, every, cut)
        assert got == full, 'case %d (checklists of all %s, close views kept back %s): the election run in steps gives\n%r\nwith every seat asked\n%r' % (
            case, every, cut, got, full)
        if not cut:
            assert not never and waves <= 2 and (isinstance(full, str) or asked == {full[0]}), (waves, asked)
        if every:
            assert asked == set(checks)
    got, never, waves, asked = short(ok, prs, checks, world, twins, False, True)
    seen3['elections'] += 1
    seen3['refused'] += isinstance(full, str)
    seen3['three'] += waves > 2
    seen3['other_checks'] += not isinstance(full, str) and asked != {full[0]}
    if not never:
        continue
    seen3['spared'] += 1
    seen3['seats'] += len(never)
    # every other answer the seats that were never asked could have given: the election with every seat asked is the same
    flips = {x[0]: x[5] for _, _, pj, _ in prs for x in pj}
    n = spare.number([([flips[k] for k in never], QP)])
    rows = spare.ways([flips[k] for k in never], QP)
    if n <= 300:
        seen3['small'] += 1
    elif n <= 5000 and seen3['exhaustive'] < 20:
        seen3['exhaustive'] += 1
    elif n > 5000 and seen3['six'] < 2:
        seen3['six'] += 1
    else:                                           # a sample of the ways, and answers made seat by seat
        forms = [None] + [dict(zip(QP, c), reason=spare.MARK) for c in itertools.product(CHOICE, repeat=3)]
        rows = rnd.sample(list(rows), 200) + [[rnd.choice(forms) for _ in never] for _ in range(200)]
    for row in rows:
        other = dict(world, **dict(zip(never, row)))
        seen3['tried'] += 1
        assert whole(ok, prs, other) == full, 'case %d: an answer of a seat that was not asked changes the election:\n%r' % (case, dict(zip(never, row)))
print('3 three-way elections %(elections)d (refused %(refused)d): close views spared in %(spared)d (%(seats)d seats); judges waited for three times in '
      '%(three)d; checklists also of a candidate that led first in %(other_checks)d; other answers of the spared seats tried %(tried)d '
      '(every way of two seats in %(small)d elections, of four in %(exhaustive)d, of six in %(six)d)' % seen3, flush=True)
assert seen3['elections'] >= 300 and seen3['spared'] >= 100 and seen3['refused'] >= 3 and seen3['three'] >= 5, seen3
assert seen3['small'] >= 5 and seen3['exhaustive'] >= 5 and seen3['six'] >= 1, seen3
print('PASS votes_spare')
