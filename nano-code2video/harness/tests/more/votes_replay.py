# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The ballots of fourteen finished scenes, decided again by this tree with and without the questions that cannot
change anything (spare.py). No decision may change.

tests/data/votes_ballots.json.gz (made by tests/data/votes_collect.py) holds, for the scenes of four films, every
seat of the lighting vote, the camera votes, the elections of the shots with their checklists, the fix votes and
the finish votes: the choices of its judge and the relative start and end times on a synthetic clock. For each contest the functions of
sched.py decide twice from these answers:
  whole   with every answer, as the scene asked them;
  spared  as the scene would ask them now: the seats that sched.py keeps back are given their answer only if it asks.
Checked: the same camera, lighting, elected version with the same review text, fix verdict and finish, in every
contest; and that the decision with every answer is the one the scene recorded (the rules of the vote have changed
since: where they differ it is printed, and it must be the same with and without sparing).
Printed: per film, the seats asked before and the seats not asked now, by family; and from the recorded times how
long the judges of each kind of contest were waited for and what two rounds of questions would make of it (a model:
the seats of a round start one after the other at the scene's own pace, and the round ends with its slowest seat).
"""
import gzip
import json
import re
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403  (a private run, lib, module(), tree)

s = module()
s.log = lambda *a: None
ballots = (here.parent / 'data' / 'votes_ballots.json.gz').read_bytes()
assert ballots[3:8] == bytes(5), 'the gzip header must omit the original filename and timestamp'
data = json.loads(gzip.decompress(ballots))
KINDS = dict(s.VIEWS)
FILM = lambda run: run.split('_')[0]
tab, drift, clock = {}, [], {}


def add(film, item, model, asked=0, spared=0, contests=0, changed=0, needed=0):
    c = tab.setdefault((film, item), dict(contests=0, changed=0, needed=0, codex=[0, 0], claude=[0, 0]))
    c['contests'] += contests
    c['changed'] += changed
    c['needed'] += needed
    if model:
        c[model][0] += asked
        c[model][1] += spared


def tup(x, *more):
    return (x['name'], 0, 0, 0, x['model'], x['flip']) + more


def pace(sc, names):
    """The scene's own pace on these seats: seconds between two starts, and when the first started."""
    t = sorted(sc['times'][n][1] for n in names if n in sc['times'])
    return ((t[-1] - t[0]) / (len(t) - 1) if len(t) > 1 else 0.0), (t[0] if t else 0.0)


def paced(sc, names, gap):
    """A round of these seats: they start one after the other, `gap` apart, in the order they started then; each
    takes as long as it took then; the round ends with the last to end."""
    t = sorted((sc['times'][n][1], sc['times'][n][2] - sc['times'][n][1]) for n in names if n in sc['times'])
    return max([k * gap + d for k, (_, d) in enumerate(t)] or [0.0])


def waited(sc, names):
    t = [sc['times'][n] for n in names if n in sc['times']]
    return max(x[2] for x in t) - min(x[1] for x in t) if t else 0.0


def rounds(sc, kind, every, *waves):
    """What the recorded wait for the seats of a scene's contests becomes when they are asked in rounds. `every`:
    all seats that were asked then; waves: the rounds in which this tree asks those it asks. The model is run on
    the one round of then as well, to show how far it is from what was measured."""
    every = [n for n in every if n in sc['times']]
    gap, _ = pace(sc, every)
    c = clock.setdefault((FILM(sc['run']), kind), [0, 0.0, 0.0, 0.0, 0.0, 0, 0])
    c[0] += 1
    c[1] += waited(sc, every)
    c[2] += paced(sc, every, gap)
    c[3] += sum(paced(sc, w, gap) for w in waves if w)
    c[4] += gap
    c[5] += len(every)
    c[6] += len(every) - sum(len(w) for w in waves)


for sc in data['scenes']:
    film, run = FILM(sc['run']), sc['run']
    assert re.fullmatch(r'film\d+_\d+', run), 'use fixture-local film and scene IDs'
    stamps = [t for row in (*sc['stages'].values(), *sc['times'].values()) for t in row[-2:] if t]
    assert min(stamps) == 946684800 and max(stamps) < 946684800 + 86400, 'check the synthetic scene clock'
    s.CFG.update(frame_first=True, fable=True, pair_judges=2, motion_judges=2, gate=.7)
    # ---- lighting
    lt = sc['light']
    if len(lt.get('valid') or []) == 2 and lt['seats']:
        a, b = lt['valid']
        ask = [tup(x, x['shot']) for x in lt['seats']]
        got = {x['name']: x['answer'] for x in lt['seats']}
        whole = s.look_pick(a, b, [(got.get(x[0]), x[5]) for x in ask])
        if whole != lt['winner']:
            drift.append((run, 'lighting', lt['winner'], whole))
        first = {x[0]: got[x[0]] for x in ask if x[4] == 'codex'}
        held = [x for x in ask if x[4] == 'claude']
        quiet = s.moot('lighting', first, [(held, ('better',))], lambda g: s.look_pick(a, b, [(g.get(x[0]), x[5]) for x in ask]))
        now = s.look_pick(a, b, [((first if quiet else got).get(x[0]), x[5]) for x in ask])
        add(film, 'lighting', None, contests=1, changed=now != whole, needed=not quiet)
        add(film, 'lighting', 'codex', asked=len(first))
        add(film, 'lighting', 'claude', asked=len(held), spared=len(held) if quiet else 0)
        rounds(sc, 'lighting', [x[0] for x in ask], list(first), [] if quiet else [x[0] for x in held])
    # ---- cameras
    for sid, c in sc['cams']['shots'].items():
        if not c['seats']:
            continue
        names = c['candidates']
        mine = [tup(x, x['a'], x['b']) for x in c['seats']]
        got = {x['name']: x['answer'] for x in c['seats']}
        whole = s.cam_pick(names, mine, got)[0]
        if whole != (c['winner'] or 'lead'):
            drift.append((run, 'camera ' + sid, c['winner'], whole))
        first = {x[0]: got[x[0]] for x in mine if x[4] == 'codex'}
        held = [x for x in mine if x[4] == 'claude']
        quiet = s.moot(sid, first, [([x], ('better',)) for x in held], lambda g: s.cam_pick(names, mine, g)[0])
        now = s.cam_pick(names, mine, first if quiet else got)[0]
        add(film, 'cameras', None, contests=1, changed=now != whole, needed=not quiet)
        add(film, 'cameras', 'codex', asked=len(first))
        add(film, 'cameras', 'claude', asked=len(held), spared=len(held) if quiet else 0)
        c['_rounds'] = (list(first), [] if quiet else [x[0] for x in held], [x[0] for x in mine])
    cams = [c['_rounds'] for c in sc['cams']['shots'].values() if '_rounds' in c]
    if cams:                                        # the cameras of all shots of a scene are asked together
        rounds(sc, 'cameras', [n for _, _, e in cams for n in e], [n for a, _, _ in cams for n in a], [n for _, b, _ in cams for n in b])
    # ---- the election of each shot, and the checklists
    two, all_seats = ([], [], []), []
    for sid, r in sc['shots'].items():
        ok = [dict(name=c['name'], valid=True, dir='', check=dict(rules_failed=c.get('rules_failed') or [])) for c in r['candidates'] if c['valid']]
        if len(ok) < 2:
            continue
        names = [e['name'] for e in ok]
        world = {x['name']: x['answer'] for x in r['seats']}
        prs = []
        for i in range(len(ok)):
            for j in range(i + 1, len(ok)):
                mine = [x for x in r['seats'] if x['a'] == names[i] and x['b'] == names[j]]
                prs.append((i, j, [tup(x, x['view']) for x in mine if x['kind'] != 'motion'], [tup(x, 'strip') for x in mine if x['kind'] == 'motion']))
        checks = {}
        for c in r['candidates']:
            if c['valid']:
                checks[c['name']] = [('ck_' + c['name'], 0, 0, 0, 'codex'), ('ckf_' + c['name'], 0, 0, 0, 'claude')]
                world['ck_' + c['name']], world['ckf_' + c['name']] = c['checklist'], c['checklist_claude']

        def record(rec, got):
            return dict(candidates=[dict(name=e['name'], valid=True, rules_failed=e['check']['rules_failed'], timing=None, moving=None, visible=None,
                                         checklist=got.get('ck_' + e['name']), checklist_claude=got.get('ckf_' + e['name'])) for e in ok], **rec)
        win, rec, _ = s.elect(ok, prs, world)
        whole = (win['name'], s.review_text(sid, record(rec, world), win['name']))
        if win['name'] != r['winner']:
            drift.append((run, 'election ' + sid, r['winner'], win['name']))
        for item, every, cut in (('checklists', False, False), ('close views', True, True), ('both', False, True)):
            cut = cut and len(ok) == 3
            later = [x[:5] for _, _, pj, _ in prs for x in pj if cut and KINDS[x[6]] == 'crop']
            held = {x[0] for x in later}
            asked = set(checks) if every else set()
            wave = [[x[0] for _, _, pj, mj in prs for x in pj + mj if x[0] not in held] + [x[0] for n in asked for x in checks[n]]]
            got = {n: world[n] for n in wave[0]}

            def judged(seats, **kw):
                wave.append([x[0] for x in seats])
                return {x[0]: world[x[0]] for x in seats}
            s.hand, s.judged = (lambda x, later=None: None), judged
            left = s.review_rest([dict(id=sid)], {sid: ok}, {sid: prs}, checks, later, asked, got)
            w2, rec2, _ = s.elect(ok, prs, got)
            now = (w2['name'], s.review_text(sid, record(rec2, got), w2['name']))
            add(film, item, None, contests=1, changed=now != whole, needed=len(wave) > 2)
            model = {x[0]: x[4] for _, _, pj, mj in prs for x in pj + mj}
            model.update({x[0]: x[4] for n in checks for x in checks[n]})
            seen = {n for w in wave for n in w}
            for m in ('codex', 'claude'):
                add(film, item, m, asked=sum(1 for n in model if model[n] == m), spared=sum(1 for n in model if model[n] == m and n not in seen))
            if item == 'both':
                all_seats += list(model)
                assert set(left.get(sid, [])) == {x[0] for x in later} - seen
                for k, w in enumerate(wave[:3]):
                    two[k].extend(w)
                assert len(wave) <= 3
    if two[0]:                                      # the elections of all shots of a scene are asked together
        rounds(sc, 'elections', all_seats, *two)
    # ---- the fix
    fixes = ([], [], [])
    for sid, f in sc['fix'].items():
        if not f['seats']:
            continue
        items = [tup(x, x['view']) for x in f['seats']]
        got = {x['name']: x['answer'] for x in f['seats']}
        verdict = lambda g: s.fix_verdict([(g.get(x[0]), x[5]) for x in items])[:2]
        whole = verdict(got)
        if whole[0] != bool(f['fixed']):
            drift.append((run, 'fix ' + sid, f['fixed'], whole))
        first = {x[0]: got[x[0]] for x in items if x[4] == 'codex'}
        held = [x for x in items if x[4] == 'claude']
        quiet = s.moot(sid, first, [(held, ('better',))], verdict)
        now = verdict(first if quiet else got)
        add(film, 'fix', None, contests=1, changed=now != whole, needed=not quiet)
        add(film, 'fix', 'codex', asked=len(first))
        add(film, 'fix', 'claude', asked=len(held), spared=len(held) if quiet else 0)
        fixes[0].extend(first)
        fixes[1].extend([] if quiet else [x[0] for x in held])
        fixes[2].extend(x[0] for x in items)
    if fixes[0]:
        rounds(sc, 'fix', fixes[2], fixes[0], fixes[1])
    # ---- the finishes
    fins = ([], [], [])
    for sid, lk in sc['finish'].items():
        by, got = [], {}
        for v, e in lk['finishes'].items():
            if e['seats']:
                by.append((v, [tup(x, sid, v) for x in e['seats']]))
                got.update({x['name']: x['answer'] for x in e['seats']})
        if not by:
            continue

        def best(g):
            out = []
            for v, items in by:
                sc_ = s.finish_score([(g.get(x[0]), x[5]) for x in items])
                out.append((v, sc_ and sc_[:2]))
            return s.finish_best(out) or 'asis'
        whole = best(got)
        if whole != lk['winner']:
            drift.append((run, 'finish ' + sid, lk['winner'], whole))
        kept = {x[0]: x for _, items in by for x in items if x[4] == 'claude'}
        first = {n: a for n, a in got.items() if n not in kept}
        wanted = s.finish_open(sid, first, by, kept)
        late = [x[0] for v, items in by if v in wanted for x in items if x[0] in kept]
        now = best(dict(first, **{n: got[n] for n in late}))
        add(film, 'finishes', None, contests=1, changed=now != whole, needed=bool(late))
        add(film, 'finishes', 'codex', asked=len(first))
        add(film, 'finishes', 'claude', asked=len(kept), spared=len(kept) - len(late))
        fins[0].extend(first)
        fins[1].extend(late)
        fins[2].extend(got)
    if fins[0]:
        rounds(sc, 'finishes', fins[2], fins[0], fins[1])

print('%-6s %-12s %9s %8s %7s | %-13s %-13s' % ('film', 'contest', 'contests', 'changed', 'again', 'Codex asked/not', 'Claude asked/not'))
order = ['lighting', 'cameras', 'fix', 'finishes', 'checklists', 'close views', 'both']
films = list(dict.fromkeys(FILM(sc['run']) for sc in data['scenes']))
assert len(films) == 4 and len(data['scenes']) == 14
for film in films:
    for item in order:
        c = tab[(film, item)]
        print('%-6s %-12s %9d %8d %7d | %6d %6d %6d %6d' % (film, item, c['contests'], c['changed'], c['needed'], c['codex'][0], c['codex'][1],
                                                         c['claude'][0], c['claude'][1]))
print('again: contests in which a second round of questions was needed (lighting, cameras, fix, finishes: the second family; '
      'elections: a third round)')
bad = {k: c['changed'] for k, c in tab.items() if c['changed']}
assert not bad, 'decisions changed by sparing: %s' % bad
total = lambda item, m, i: sum(c[m][i] for (f, it), c in tab.items() if it == item)
print('all four films, seats not asked: the second family where it cannot change the result %d; checklists of candidates not elected %d Codex + %d Claude; '
      'close views of the pair of two that lost %d Codex + %d Claude' % (
          sum(total(i, 'claude', 1) for i in order[:4]), total('checklists', 'codex', 1), total('checklists', 'claude', 1),
          total('close views', 'codex', 1), total('close views', 'claude', 1)))
assert sum(total(i, 'claude', 1) for i in order[:4]) > 300 and total('checklists', 'claude', 1) > 80 and total('close views', 'codex', 1) > 150
print()
print('%-6s %-10s %6s %6s %8s | %9s %9s %9s %9s %7s' % ('film', 'contest', 'scenes', 'seats', 'not asked', 'measured', 'model', 'in rounds', 'change', 'pace'))
for (film, kind), (n, was, model, now, gap, seats, spared) in sorted(clock.items()):
    print('%-6s %-10s %6d %6d %8d | %8.0fs %8.0fs %8.0fs %+8.0fs %6.2fs' % (film, kind, n, seats, spared, was, model, now, now - model, gap / n))
print('Seconds summed over the scenes of a film. measured: from the first start to the last end of the seats of the scene\'s contests of this kind.')
print('model: the same seats in one round, started one after the other at the scene\'s own pace (the last column, per seat), each taking as')
print('long as it took. in rounds: the seats this tree asks, in its rounds (elections: close views and the checklists of the elected in the')
print('second round; the others: the second family second, where needed). change: in rounds minus model.')
print()
print('decisions that the rules of this tree make differently from the record, with every answer (not a matter of sparing):', len(drift))
for d in drift[:20]:
    print('  ', d)
print('PASS votes_replay')
