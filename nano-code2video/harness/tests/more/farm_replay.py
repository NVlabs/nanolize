# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The farm's price on every archived farm that rendered whole shots (tests/data/farm_replay.json: 46 farms,
12,669 frames, made by tests/data/farm_collect.py from the workers' records).

1. Replay, no model: the plan's price, the price measured before the farm (the middle frame of the file the farm
   rendered) and the price at the moment the fix stage began (the winner's lock), each against the mean render time
   of the shot's frames, weighted by frames.
2. The farms of 200 frames or more run again in a small model of the queue (the recorded workers arrive when they
   did, every frame costs what it did). When 5, 10, 25, 50 and 75 % of the frames are back, the price of the frames
   nobody has begun is compared with what they then cost, and the GPU time the farm still asks for with what it
   then took. Four ways: the plan's price; the price measured before the farm, never revised; revised from whatever
   came back, chunks taken by name; and as it is now (the first half of a shot's chunks spread over the shot, the
   price read from the frames begun before the earliest one still out, a frame in flight counted with what is left
   of its price).
   The end of the farm is compared between the two orders: the same frames on the same workers.
3. When the farm opens (tests/data/farm_open.json: the 20 archived runs that reached their farm through real
   sessions): the time the forecast gave at the end of the shot stage, from the stages' time limits, against the
   time made from what the run had measured by then (farmprice.opens_in), and the same at the end of the fix stage.
The numbers are printed; the limits asserted are the acceptance of the change, with room.
"""
import heapq
import json
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import farmprice as fp  # noqa: E402

FARMS = json.loads((tree / 'tests/data/farm_replay.json').read_text())['farms']
assert len(FARMS) >= 40 and sum(len(s['pub']) for f in FARMS for s in f['shots'].values()) > 12000


def real(shot):
    return sum(r[0] for r in shot['pub']) / 10 / len(shot['pub'])


def measured(shot):
    return fp.opening(shot.get('finish_mid') or shot.get('lock_mid'), shot.get('lock_est'), shot['plan'])


# ---------------------------------------------------------------- 1. replay
rows = dict(plan=[], open=[], fix=[])
per_farm, low = [], []
for f in FARMS:
    mine = dict(plan=[], open=[], fix=[])
    for sid, s in f['shots'].items():
        a, n = real(s), s['frames']
        price, source = measured(s)
        assert source == 'measured', (f['name'], sid, source)       # every archived lock carries the measured middle frame
        mine['plan'].append((n, s['plan'], a))
        mine['open'].append((n, price, a))
        if s.get('winner_mid'):
            mine['fix'].append((n, s['winner_mid'], a))
        if price < a:
            low.append((round(price / a, 3), f['pool'], f['name'], sid))
    for k in rows:
        rows[k] += mine[k]
    per_farm.append((f['pool'] + '.' + f['name'], sum(n for n, _, _ in mine['plan']), fp.error(mine['plan']), fp.error(mine['open']),
                     fp.error(mine['fix']) if mine['fix'] else None,
                     sum(n * p for n, p, _ in mine['plan']) / 3600, sum(n * p for n, p, _ in mine['open']) / 3600, sum(n * a for n, _, a in mine['open']) / 3600))
print('farm                              frames  plan err  open err  fix-start err   GPU h: plan  open  real')
for name, n, e0, e1, e2, h0, h1, h2 in per_farm:
    print('%-34s %5d   %6.0f %%  %6.1f %%  %s   %10.2f %6.2f %6.2f' % (name[:34], n, 100 * e0, 100 * e1, '%6.1f %%' % (100 * e2) if e2 is not None else '     -  ', h0, h1, h2))
tot = {k: fp.error(v) for k, v in rows.items()}
hours = {k: sum(n * p for n, p, _ in v) / 3600 for k, v in rows.items()}
print('ALL %d shots: plan %.1f %% (%.1f GPU h), measured before the farm %.1f %% (%.1f GPU h), at the start of the fix stage %.1f %% '
      '(%d shots); real %.1f GPU h' % (len(rows['plan']), 100 * tot['plan'], hours['plan'], 100 * tot['open'], hours['open'], 100 * tot['fix'],
                                       len(rows['fix']), sum(n * a for n, _, a in rows['plan']) / 3600))
big = [x for x in per_farm if x[1] >= 200]
print('farms of 200 frames or more: %d; measured price off by more than 15 %% in %d: %s' % (
    len(big), sum(1 for x in big if x[3] > .15), [(x[0], round(100 * x[3])) for x in big if x[3] > .15]))
low.sort()
print('shots priced low before the farm: %d of %d; the lowest: %s' % (len(low), len(rows['open']), low[:6]))
assert tot['plan'] > .5, tot                          # the plan's price is what it was found to be
assert tot['open'] < .15, tot                         # acceptance: under 15 %, weighted by frames
assert tot['fix'] < .25, tot                          # a stage earlier, before fixes and finishes: good enough to order by
assert not low or low[0][0] > .8, low[:3]             # no shot priced below four fifths of what it cost


# ---------------------------------------------------------------- 2. the farms run again in a model of the queue
SHARES = (.05, .1, .25, .5, .75)
WAYS = (('plan', 'name'), ('measured', 'name'), ('by name', 'name'), ('now', 'spread'))


def run(farm, order):
    """The farm in the model. Returns (shots, [(came back, shot, begun, seconds)] in the order frames come back)."""
    sids = farm['order']
    cost = [{r[2]: r[0] / 10 for r in farm['shots'][s]['pub']} for s in sids]
    todo, chunks = [], []                             # per shot the chunks that wait, in the order they are taken; chunk -> (shot, frames)
    for gi, s in enumerate(sids):
        per = int(max(2, min(8, round(200 / max(farm['shots'][s]['plan'], 1)))))      # as stage_farm cuts chunks
        frames = sorted(cost[gi])
        mine = []
        for k in range(0, len(frames), per):
            mine.append(len(chunks))
            chunks.append((gi, frames[k:k + per]))
        first, count = mine[0], len(mine)
        todo.append([first + r for r in fp.taken(count, order)])
    ev, out = [], []                                  # out: (end, shot) of the chunks that are held
    free = [(t, w, None) for w, t in enumerate(farm['arrive'])]
    heapq.heapify(free)
    while free:
        t, w, own = heapq.heappop(free)
        out = [x for x in out if x[0] > t]
        if own is not None and todo[own]:             # a worker stays with the shot it has loaded
            g = own
        else:                                         # ... or takes the shot with the most work left per worker on it
            cand = [g for g in range(len(sids)) if todo[g]]
            if not cand:
                continue
            held = [sum(1 for _, h in out if h == g) for g in range(len(sids))]
            g = max(cand, key=lambda g: len(todo[g]) * farm['shots'][sids[g]]['plan'] / (1 + held[g]))
        clock = t
        for fr in chunks[todo[g].pop(0)][1]:
            ev.append((clock + cost[g][fr], g, clock, cost[g][fr]))
            clock += cost[g][fr]
        out.append((clock, g))
        heapq.heappush(free, (clock, w, g))
    ev.sort()
    assert len(ev) == sum(len(c) for c in cost)       # every frame is rendered once, whatever the order
    return sids, ev


def judge(farm, sids, ev, way, share):
    """(sum over shots of frames x |price - what they cost|, what the frames not begun cost, the rest of the farm as
    predicted, the rest as it was) at the moment `share` of the frames are back."""
    shots = [farm['shots'][s] for s in sids]
    t = ev[int(share * len(ev)) - 1][0]
    G = range(len(sids))
    back = [[(b, s) for p, g, b, s in ev if g == gi and p <= t] for gi in G]
    fly = [[b for p, g, b, s in ev if g == gi and b <= t < p] for gi in G]
    rest = [[s for p, g, b, s in ev if g == gi and b > t] for gi in G]
    if way == 'plan':
        price = [s['plan'] for s in shots]
    elif way == 'measured':
        price = [measured(s)[0] for s in shots]
    else:
        seen = [fp.cohort(back[gi], fly[gi]) if way == 'now' else [s for _, s in back[gi]] for gi in G]
        price = [x[0] for x in fp.revise([measured(s) for s in shots], seen)[0]]
    if way == 'now':
        pred = sum(fp.remaining(price[gi], len(rest[gi]), fly[gi], t) for gi in G)
    else:                                             # every frame that is not back, in full
        pred = sum(price[gi] * (len(rest[gi]) + len(fly[gi])) for gi in G)
    true = sum(map(sum, rest)) + sum(p - t for p, g, b, s in ev if b <= t < p)
    return sum(len(r) * abs(price[gi] - sum(r) / len(r)) for gi, r in enumerate(rest) if r), sum(map(sum, rest)), pred, true


print()
print('the farms of 200 frames or more in the model of the queue; per farm: error of the price of the frames not begun, '
      'at 10 / 25 / 50 % of the frames back')
acc = {}
ends = []
for f in FARMS:
    if sum(s['frames'] for s in f['shots'].values()) < 200:
        continue
    runs = {order: run(f, order) for order in ('name', 'spread')}
    line = []
    for way, order in WAYS:
        sids, ev = runs[order]
        mine = []
        for share in SHARES:
            e, spent, pred, true = judge(f, sids, ev, way, share)
            a = acc.setdefault((way, share), [0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            a[0] += e
            a[1] += spent
            a[2] += abs(pred - true)
            a[3] += true
            a[4] = max(a[4], e / spent if spent else 0.0)
            a[5] = min(a[5], (pred - true) / true if true else 0.0)
            mine.append(e / spent if spent else 0.0)
        line.append('%s %s' % (way, ' '.join('%5.1f' % (100 * x) for x in mine[1:4])))
    a, b = runs['name'][1][-1][0], runs['spread'][1][-1][0]
    ends.append((b / a, f['pool'] + '.' + f['name'], a / 60, b / 60, sum(1 for x in runs['spread'][1] if x[0] > a), len(runs['spread'][1])))
    print('%-26s' % (f['pool'] + '.' + f['name'])[:26], ' | '.join(line), '| ends %5.1f -> %5.1f min' % (a / 60, b / 60))
print()
print('frames back                     5 %      10 %      25 %      50 %      75 %')
for title, col in (('price of the frames not begun, error weighted by frames (%)', lambda a: a[0] / a[1]),
                   ('the same, the worst farm (%)', lambda a: a[4]),
                   ('GPU time the farms still ask for, error (%)', lambda a: a[2] / a[3]),
                   ('the same, the farm priced lowest (%)', lambda a: a[5])):
    print(title)
    for way, _ in WAYS:
        print('  %-28s' % way, '  '.join('%8.1f' % (100 * col(acc[(way, sh)])) for sh in SHARES))
ends.sort()
sum_name, sum_spread = sum(x[2] for x in ends), sum(x[3] for x in ends)
after = sum(x[4] for x in ends)
print('end of the farm, chunks by name against chunks spread: %.1f against %.1f minutes over %d farms (x %.3f); per farm x %.3f to x %.3f; '
      'frames that come back after the moment the farm by name had ended: %d of %d (%.1f %%)' % (
          sum_name, sum_spread, len(ends), sum_spread / sum_name, ends[0][0], ends[-1][0], after, sum(x[5] for x in ends),
          100 * after / sum(x[5] for x in ends)))
print('the farms that end more than 3 %% later: %s' % [(x[1], round(x[0], 3), round(x[2], 1), round(x[3], 1)) for x in ends if x[0] > 1.03])
for sh in SHARES[1:]:
    now, was, plan = acc[('now', sh)], acc[('by name', sh)], acc[('plan', sh)]
    assert plan[0] / plan[1] > .5, (sh, plan)                          # the plan's price stays what it was
    assert now[0] / now[1] < .08, (sh, now)                            # acceptance is 15 %, weighted by frames; measured 3 to 5 %
    assert now[0] / now[1] < was[0] / was[1], (sh, now, was)           # better than reading whatever came back
    assert now[2] / now[3] < .08, (sh, now)                            # what the farm still asks for: measured 3 to 4 %
    assert now[2] / now[3] < acc[('measured', sh)][2] / acc[('measured', sh)][3], sh
    assert now[4] < .35, (sh, now)                                     # no farm of the archive far off (measured: 20 to 30 %)
# The order changes which chunks are the last ones out, so single farms end a little earlier or later (taken by name
# backwards they do too: x 1.004 over the archive). Asserted: the sum within 1.5 %, no farm more than 8 % later, and
# no frame lost (in `run`).
assert sum_spread < 1.015 * sum_name, (sum_name, sum_spread)
assert ends[-1][0] < 1.08, ends[-1]


# ---------------------------------------------------------------- 3. when the farm opens
OPEN = json.loads((tree / 'tests/data/farm_open.json').read_text())['runs']
assert len(OPEN) >= 18, len(OPEN)
old, new, fin_old, fin_new = [], [], [], []
print()
print('when the farm opens: minutes by which the forecast is later (+) or earlier (-) than the opening')
print('run                        real min |  limits  measured | at the end of the fix: left   limits  measured')
for r in OPEN:
    secs, how = fp.opens_in(r['fix_s'], r['finish'], r['locks'], r['shares'])
    assert how == 'measured', r['name']
    old.append((r['said'] - r['real']) / 60)
    new.append((secs - r['real']) / 60)
    line = '%-26s %8.1f | %+7.1f %+9.1f |' % (r['name'][:26], r['real'] / 60, old[-1], new[-1])
    if r['finish']:
        left = r['real'] - r['fix_end']
        s2, how2 = fp.finish_in(True, r['locks'] + r['fixlocks'])
        assert how2 == 'measured', r['name']
        fin_old.append((480 - left) / 60)
        fin_new.append((s2 - left) / 60)
        line += '%28.1f %+8.1f %+9.1f' % (left / 60, fin_old[-1], fin_new[-1])
    print(line)


def said(what, b):
    late = sum(1 for x in b if x > 2)
    print('%-34s mean %+5.1f, mean of |.| %4.1f, from %+5.1f to %+5.1f, more than 2 min late: %d of %d' % (
        what, sum(b) / len(b), sum(map(abs, b)) / len(b), min(b), max(b), late, len(b)))
    return sum(b) / len(b), sum(map(abs, b)) / len(b), late


m_old, a_old, l_old = said('end of the shot stage, limits', old)
m_new, a_new, l_new = said('end of the shot stage, measured', new)
f_old = said('end of the fix stage, limits', fin_old)
f_new = said('end of the fix stage, measured', fin_new)
assert a_new < 3 and a_new < .6 * a_old, (a_new, a_old)                # closer
assert m_new < .5 and m_old > 2, (m_new, m_old)                        # and not late on average, as the limits were
assert l_new < l_old and l_new <= len(new) // 4, (l_new, l_old)        # seldom late by more than two minutes
assert max(new) < 6 and min(new) > -6, (min(new), max(new))
assert f_new[1] < .6 * f_old[1] and f_new[2] < f_old[2], (f_new, f_old)
# nothing measured: the limits, as it was (8 minutes over the sessions for each stage)
assert fp.opens_in(600, True, [], []) == (600 + 960, 'limits') and fp.opens_in(600, False, [], [.9]) == (1080, 'limits')
assert fp.opens_in(600, True, [100, 300, 200], [.2, .9, 1.4]) == (600 * .9 + 300 + 200, 'measured')
assert fp.opens_in(600, False, [100], [.1]) == (300 + 100, 'measured')                                  # a session never counts below half its limit
assert fp.finish_in(False, [100]) == (0.0, 'now') and fp.finish_in(True, []) == (480.0, 'limits') and fp.finish_in(True, [100, 300, 200]) == (200.0, 'measured')
print('farm_replay PASS')
