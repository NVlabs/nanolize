# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""operate: a seated, clothed, gloved figure at work, seen from close behind. Its hands hold and reach for
controls and its body answers to accelerations; everything it does comes from targets over time and is baked
into the file as plain keys. Read `~/kit/operate/README.md` first.

    body     the figure as numbers: measures, joints, arms that reach, gloved hands that hold, the answer of
             trunk and head to accelerations (numpy only, no Blender)
    plan     what it does over time: holds, travels between them, shuffling a rim (numpy only)
    build    the figure in Blender: suit, gloves, head cover, harness, seat, bones, the keys
    look     a small stand that renders the figure at work, to look at it before it goes into a scene

    import sys; sys.path.insert(0, "/home/c2v/kit")
    import operate
    fig = operate.figure("OP_worker", collection=package_collection, stature=1.78, seed=4, head="helmet", hands="gloves")       # in Blender; operate.Body(...) alone needs none
    ring = operate.rim("rim", center, axis, radius=0.175, tube=0.016, angle=D["rim_angle"])
    plan = operate.Plan(fig.body, rate=D.rate, steps=D.n, t0=D.t[0])
    plan.hold("R", ring, "wrap", clock=3); plan.hold("L", ring, "wrap", clock=9)
    plan.accel(D["acc"])
    fig.bake(plan.solve(strict=False), fps=24)          # led by data: a hand the data carries past its reach slips or
                                                        # stays, and a line `OPERATE BEYOND` says so. plan.solve() alone
                                                        # is for a plan you pose by hand: there a refusal is wanted

Sessions are pointed here by kits.py (see kit.json) when their contract tags a body, a hand or a contact, says
that the figure is gloved or clothed, and the run has `operator_kit` on (off unless config.json sets it).
"""
from .body import (Ball, Bar, Body, Grip, Hand, Rim, Slab, Target, Unreachable, lever, mount, rim, turned,  # noqa: F401
                   GRIPS, LIMITS, MEASURES, RESPONSE)
from .plan import Motion, Plan, travel_seconds  # noqa: F401


def figure(name="Operator", body=None, **kw):
    """Build the figure in the open Blender file (see `build.figure`). Returns a `build.Figure`."""
    from . import build
    return build.figure(name, body, **kw)


def attach(name):
    """The `Figure` of that name again, in a later module of the same build or in a file that was opened
    again (see `build.attach`)."""
    from . import build
    return build.attach(name)


def grip(hand, target, kind="wrap", **where):
    """Close a hand on a thing. hand: `body.hand("R")` or (body, "R"). Returns the solved `Grip`; its `line()`
    has the worst gap and the worst penetration in millimetres."""
    b, side = (hand.body, hand.side) if isinstance(hand, Hand) else hand
    return b.grip(side, target, kind, **where)


def reach(body, side, wrist, rotation=None, **kw):
    """One arm to one place by the two-bone solution (see `Body.reach`); raises `Unreachable` with a sentence."""
    return body.reach(side, wrist, rotation, **kw)


def feasible(sites, *, side, stature_m, wrists_m, seed=None, recline_deg=None):
    """Reach at the planned holds, in the seat's frame. Yield site, distance, least and most, in m.
    The arm solver moves the shoulder and sets the elbow limits. The wrist's turn and the fit of the
    fingers need the actual grip, which the blockout does not have."""
    import math
    import numpy as np
    if side not in ('L', 'R') or type(stature_m) not in (float, int):
        raise ValueError('give side as L or R and stature_m as a number')
    if seed is not None and (type(seed) is not int or seed < 0):
        raise ValueError('seed must be a non-negative integer')
    if recline_deg is not None and (type(recline_deg) not in (int, float) or not math.isfinite(recline_deg)):
        raise ValueError('recline_deg must be a finite angle')
    if not (isinstance(wrists_m, dict) and wrists_m.keys() == sites.keys() and all(
            isinstance(w, list) and len(w) == 3 and all(type(x) in (int, float) for x in w) for w in wrists_m.values())):
        raise ValueError('give wrists_m as the planned xyz of the wrist at each named hold')
    body = Body(stature=stature_m, seed=seed, **({} if recline_deg is None else dict(recline=recline_deg)))
    hand = body.hand(side)
    arm = body.arm(side, [wrists_m[k] for k in sites], np.eye(3))
    for i, (name, ball) in enumerate(sites.items()):
        yield 'wrist at ' + name, arm.far[i], arm.dmin, arm.dmax
        yield 'from wrist to ' + name, math.dist(wrists_m[name], ball[:3]), 0., hand.length + hand.thick + ball[3]


layout_reach = feasible             # the same check under a name that stays: `operate.feasible` is the module feasible.py once that is loaded
