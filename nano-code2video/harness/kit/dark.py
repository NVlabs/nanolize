# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A picture that is dark on purpose is not a failed render (the rule `not_black` of kit/shotcheck.py).

The lock looks at a few stills of a shot and refuses a version whose render came out empty: no light, a camera
inside a wall, a compositor that returned black. It asked every still for a mean above 0.02 and a spread above
0.01 of full scale. Two kinds of designed picture cannot meet that and are no failed render:

  sparse        a few bright things on black: a title, credits, a caption on a black card, a candle in a dark
                room, stars. The mean is small because little of the picture is lit, not because the light is
                weak. Such a still is lit when it is not flat (the same spread, 0.01) and its light sits where a
                properly exposed picture's does: level() at GREY or above. A dim render is still refused: its
                light sits low.
  planned dark  the plan says the picture is black there: a fade from or to black, a blackout, a black gap
                between two cards. The contract's shot carries `dark`, [[first, last], ...] in frames of the shot,
                which the scheduler writes from the shot's `events` by the rule the film's quality check reads
                them with (qcsort.dark_plan). A still inside such a passage is not asked to be lit.

What is kept: a dark still outside every planned passage refuses the version, as before; and a lock that saw no lit
still at all has not observed the shot's picture and does not pass on that (every still dark, each inside a planned
passage: `not_black` stays false and the record says why). Plain Python: the lock calls it inside Blender, a test
without.
"""
FLOOR, SPREAD = .02, .01   # the lock's old rule: a still is lit when its mean is above FLOOR and its spread above SPREAD
GREY = .18                 # the reflectance photography exposes for. A proof is read in display values, where a grey
                           # card lies higher still (near .46), so as a bound on level() this is the lenient side:
                           # light that sits lower than this is a dim picture, not a sparse one


def level(st):
    """Where the light of a picture sits: the mean brightness weighted by brightness, E[y^2] / E[y], from the mean and
    the spread the lock already measures. Two per cent of the picture at 0.6 on black gives about 0.6; the same mean
    spread evenly over a dim picture gives about that mean."""
    return (st['std'] ** 2 + st['mean'] ** 2) / st['mean'] if st['mean'] > 0 else 0.0


def how(st):
    """`lit` (the old rule), `sparse` (a few bright things on black) or `dark`."""
    if st['mean'] > FLOOR and st['std'] > SPREAD:
        return 'lit'
    return 'sparse' if st['std'] > SPREAD and level(st) >= GREY else 'dark'


def planned(shot, f):
    """Is frame f of this shot inside a passage the plan made dark? (`dark` of the contract's shot; a frame beside
    the shot, an extra frame for the cut, belongs to the passage that touches that end.)"""
    n = int(shot.get('frames') or 0) if isinstance(shot, dict) else 0
    f = min(max(int(f), 1), n) if n else int(f)
    spans = shot.get('dark') if isinstance(shot, dict) else None
    return any(isinstance(s, list) and len(s) == 2 and all(type(v) is int for v in s) and s[0] <= f <= s[1]
               for s in (spans if isinstance(spans, list) else []))


def verdict(shot, judged):
    """(not_black, note). judged: [(frame, name of the still, its statistics)] of the stills the rule reads. The note
    is None where every still was lit or dark by the old rule and no passage was planned over a dark one: then the
    result is the one the lock always gave. Else it says, still by still, how each was read."""
    rows = {name: (how(st), planned(shot, f)) for f, name, st in judged}
    seen = [name for name, (h, _) in rows.items() if h != 'dark']
    ok = bool(seen) and all(h != 'dark' or p for h, p in rows.values())
    if not any(h == 'sparse' or (h == 'dark' and p) for h, p in rows.values()):
        return ok, None
    note = dict(stills={name: ('planned dark' if h == 'dark' and p else h) for name, (h, p) in rows.items()}, seen=len(seen), of=len(rows))
    if not seen:
        note['why'] = 'every still lies in a planned dark passage: the lock saw no picture of this shot'
    return ok, note
