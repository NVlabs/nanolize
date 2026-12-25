# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Try a layout before anyone builds it. Metres in the seat frame (right, forward, up).

    from operate.feasible import feasible
    fit = feasible(dict(side='R', statures=[1.6, 1.8],
        holds=[dict(name='a', center=[.08, .41, .38], radius=.03),
               dict(name='b', center=[.38, .41, .38], radius=.03)],
        obstacles=[dict(name='shelf', min=[0, .3, .1], max=[.5, .6, .25])]))
    print(fit['ok'], fit['why'], fit['samples'])

Give at least two statures and one hand's holds in order. A hold is a ball, a bar (add length)
or a rim (add tube radius as 'tube', optionally 'clock'). The axis points towards the back of
the hand for a ball, along the bar or out of the rim. Default +Z. For a return, append the
name of a previous hold to the list. Give other solids as boxes.

This tries the actual grips, arm and transfers of operate at each listed stature, on the mean
seated body (MEASURES in body.py, ANSUR and Drillis & Contini). It sweeps the arm and
glove's round segments against static objects. It cannot see the other hand, the sleeve
or the scene's meshes. A refusal means outside this kit's tested way of moving. Another
layout or grip may work. All distances in the samples are metres. Clearance is a lower
bound. A travel margin includes the planner's allowance for pressing into a held object.
"""
import math

import numpy as np

from . import body as B, plan as P


def _number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError('give a finite number')
    return float(x)


def _point(x):
    if not isinstance(x, (list, tuple)) or len(x) != 3:
        raise ValueError('give three coordinates')
    return np.array([_number(a) for a in x])


def _named(item, fields):
    if not isinstance(item, dict) or not isinstance(item.get('name'), str) or not item['name'].strip():
        raise ValueError('name each hold and obstacle')
    unknown = set(item) - {'name'} - fields
    if unknown:
        raise ValueError('unknown fields for %s: %s' % (item['name'], sorted(unknown)))
    return item['name']


def _hold(h):
    name = _named(h, {'center', 'radius', 'length', 'tube', 'clock', 'axis'})
    c, r, axis = _point(h.get('center')), _number(h.get('radius')), _point(h.get('axis', [0, 0, 1]))
    if r <= 0 or not axis.any():
        raise ValueError('%s needs a positive radius and nonzero axis' % name)
    if ('clock' in h and 'tube' not in h) or ('length' in h and 'tube' in h):
        raise ValueError('%s: clock is for a rim, length for a bar' % name)
    where = {}
    if 'tube' in h:
        shape = B.Rim(r, _number(h['tube']))
        if not 0 < shape.r < r:
            raise ValueError('%s: give a positive tube radius below the ring radius' % name)
        if 'clock' in h:
            where['clock'] = _number(h['clock'])
    elif 'length' in h:
        shape = B.Bar(r, _number(h['length']))
        if shape.h <= 0:
            raise ValueError('%s needs positive length' % name)
    else:
        shape = B.Ball(r)
    # The sizes tested for full grips in operate/README.md, Hands that hold.
    lo, hi = (.024, .045) if shape.kind == 'ball' else (.008, .030)
    if not lo <= shape.r <= hi:
        raise B.Unreachable('%s needs a grip radius of %.0f to %.0f mm' % (name, lo * 1000, hi * 1000))
    return B.Target(name, shape, B.mount(c, axis)), where


def _box(o):
    name = _named(o, {'min', 'max'})
    a, b = _point(o.get('min')), _point(o.get('max'))
    if (b <= a).any():
        raise ValueError('%s needs min below max on each axis' % name)
    return B.Target(name, B.Slab(*(b - a), edge=0), B.frame(np.eye(3), (a + b) / 2))


def _sweep(segs, solids):
    """Lower clearance bound for linearly swept capsules. Cover a round segment with balls at
    spacing s, radius hypot(r,s/2). Cover each ball's travel between two rows the same way.
    Choose s so the first cover adds at most the glove's own compression allowance."""
    points, radii = [], []
    for a, b, ra, rb in segs:
        length = np.linalg.norm(b - a, axis=1).max()
        n = max(1, math.ceil(length / (2 * math.sqrt(B.PRESS * (2 * min(ra, rb) + B.PRESS)))))
        u = np.linspace(0., 1., n + 1)
        # Where the arm tapers, cover the larger radius in either adjoining interval.
        r = np.minimum(max(ra, rb), ra + (rb - ra) * u + abs(ra - rb) / n)
        p = a[:, None] + (b - a)[:, None] * u[None, :, None]
        step = np.linalg.norm(np.diff(p, axis=0), axis=2)
        span = np.pad(step, ((1, 1), (0, 0)))
        points.append(p)
        radii.append(np.hypot(np.hypot(r, length / (2 * n)), np.maximum(span[:-1], span[1:]) / 2))
    q, rad = np.concatenate(points, axis=1).reshape(-1, 3), np.concatenate(radii, axis=1)
    gaps = {}
    for obj in solids:
        d = obj.shape.sdf(B.at(B.inv(obj.first()), q)).reshape(rad.shape)
        gaps[obj] = (d - rad).min(axis=1)
    return gaps


def _nearest(gaps, i, j, a, b=None):
    """Smallest margin in a hold on a or a transfer from a to b."""
    near = []
    for part, distances in gaps.items():
        for obj, d in distances.items():
            gap = float(d[i:j + 1].min())
            if b is None and obj is a:
                # The grip measures its own contact. Still report the arm crossing it.
                if part == 'hand' or gap >= 0:
                    continue
            elif part == 'hand' and obj in (a, b):
                # Only the two things in the transfer allow compression.
                gap += B.PRESS + P.THROUGH
            near.append((gap, obj.name, part))
    return min(near, default=None)


def _trial(body, side, holds, solids):
    # The README example uses 120 steps/s. Leave enough room for even the longest
    # transfer the planner makes, including finger closure. No final move is cut short.
    rate = 120
    span = math.ceil(rate * (P.travel_seconds(math.inf) + P.CLOSE_S))
    plan = P.Plan(body, rate, steps=2 + (len(holds) - 1) * span)
    issues = []
    for k, (target, where) in enumerate(holds):
        grip = plan.hold(side, target, 'ball' if target.shape.kind == 'ball' else 'wrap',
                         t=(1 + (k - 1) * span) / rate if k else 0, **where)
        if grip.gap > grip.press or grip.inside > P.THROUGH:
            issues.append(grip.line())

    # This is the one-hand solve inside Plan.solve. Ask for the held wrist limits
    # even in transit, and never let the thing slip through the hand to pass.
    F, Q, _, moves, _, arm = plan._solve_hand(side, body.trunk()['chest'])
    if not arm.ok.all():
        i = int(np.argmax(~arm.ok))
        target = holds[sum(i >= m['i0'] for m in moves)][0]
        issues.append('%s, step %d: %s' % (target.name, i, body.why(arm, i)))
    # Check whole holds too. A fixed grip does not mean a stationary elbow.
    segs = body.hand(side).segments(Q, F)
    m = body.m
    arms = [(arm.S, arm.E, m['upper arm thickness'] / 2, m['upper arm thickness'] / 2),
            (arm.E, arm.W, m['forearm thickness'] / 2, m['wrist thickness'] / 2)]
    gaps = {'hand': _sweep([(a, b, r, r) for _, _, a, b, r in segs], solids), 'arm': _sweep(arms, solids)}
    checks = []
    arrivals = [0] + [move['i1'] for move in moves]
    departures = [move['i0'] for move in moves] + [plan.n - 1]
    for (target, _), i, j in zip(holds, arrivals, departures):
        near = _nearest(gaps, i, j, target)
        if near:
            gap, name, part = near
            checks.append(dict(at=target.name, other=name, part=part, clearance_m=gap))
            if gap < 0:
                issues.append('at %s the %s needs %.1f mm more clearance from %s' % (target.name, part, -1000 * gap, name))
    for move in moves:
        a, b = move['a'].target, move['b'].target
        margin, name, part = _nearest(gaps, move['i0'], move['i1'], a, b)
        checks.append(dict(travel=[a.name, b.name], other=name, part=part, margin_m=margin))
        if margin < 0:
            issues.append('way from %s to %s blocked by %s (%s %.1f mm short)' %
                          (a.name, b.name, name, part, -1000 * margin))
    return dict(stature=body.stature, steps=plan.n, miss_m=float(arm.miss.max()), checks=checks, issues=issues)


def _layout(layout):
    if not isinstance(layout, dict) or set(layout) - {'side', 'statures', 'holds', 'obstacles'}:
        raise ValueError('give a layout with side, statures, holds and optional obstacles')
    side, sizes = layout.get('side'), layout.get('statures')
    items, boxes = layout.get('holds'), layout.get('obstacles', [])
    if side not in B.SIDES or not items or not all(isinstance(x, list) for x in (sizes, items, boxes)):
        raise ValueError('give side R or L, lists of statures and holds (at least one hold) and optional obstacles')
    sizes = [_number(h) for h in sizes]
    if len(sizes) < 2 or len(set(sizes)) != len(sizes):
        raise ValueError('give at least two different statures with no repeats')
    try:
        bodies = [B.Body(stature=h) for h in sizes]
    except ValueError as e:
        raise B.Unreachable(str(e)) from e
    holds, names = [], {}
    for item in items:
        if isinstance(item, str):
            if item not in names:
                raise ValueError('no previous hold named %r' % item)
            holds.append(names[item])
        else:
            hold = _hold(item)
            if hold[0].name in names:
                raise ValueError('give the name alone to return to a hold')
            names[hold[0].name] = hold
            holds.append(hold)
    solids = [t for t, _ in names.values()] + [_box(b) for b in boxes]
    if len({t.name for t in solids}) != len(solids):
        raise ValueError('give each hold and obstacle a distinct name')
    return bodies, side, holds, solids


def feasible(layout):
    """All samples must fit. Return a JSON report. Raise ValueError on malformed layout data."""
    try:
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            bodies, side, holds, solids = _layout(layout)
            rows = [_trial(b, side, holds, solids) for b in bodies]
    except (OverflowError, FloatingPointError) as e:
        raise ValueError('layout numbers out of range') from e
    except B.Unreachable as e:
        return dict(ok=False, why='outside the kit: ' + str(e), samples=[])
    faults = ['%g m: %s' % (r['stature'], issue) for r in rows for issue in r['issues']]
    return dict(ok=not faults, why='outside the kit: ' + ' / '.join(faults) if faults else '', samples=rows)
