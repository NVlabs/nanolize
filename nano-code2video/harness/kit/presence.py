# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A presence rule read over the shot (`must_see` of the contract), for the lock (shotcheck.py).

`must_see` holds for the whole shot, and the lock asked one frame, the middle one. A part that is behind something
there, or has not come in yet, or has left, failed the rule although the shot shows it. Here the middle frame stays
the first witness. Only where it does not show a part are more frames looked at: first where the contract says the
part matters (both ends and the middle of the `window` of each target of that package), then the lock's own frames
(the first and the last; in a long take the places of its grid), until every part has been seen. The report then
says which frames were looked at out of which, the share of each part at each of them and where it was hidden. A
frame that hides a part is reported and fails nothing; the rule fails only for a part that no frame looked at showed.
A lock whose middle frame shows every part looks at nothing more and reports what it always did.

Nothing of Blender is imported here: the functions get the count as a callable, so the rule can be tested bare."""

FLOOR = .001                # a part counts as seen from this share of the picture (the lock's rule, and sched.new_failures')
MOST = 12                   # frames looked at beside the middle one: the nine places of the longest grid and one window's three


def clear_things(sc, idpass):
    """The clear things idpass.count() looks through and then hides. A count at another frame needs them shown
    again, or a part that is a pane would be credited at the middle frame only."""
    return [o for o in sc.objects if o.type != 'CAMERA' and not o.hide_render and idpass.clear(o)]


def shares(res, need):
    """What one count says of each part: its share of the picture, or the share of a clear pane of its own."""
    return {k: max(res['by_package'].get(k, {}).get(s, 0.0) for s in ('pixel_share', 'clear_share')) for k in need}


def again(panes, seek, count, need):
    """look(frame) for over_shot(): the same count at another frame, with the clear things back in the picture."""
    def look(frame):
        seek(frame)
        for o in panes:
            o.hide_render = False
        return shares(count(), need)
    return look


def frames(lock, shot, missing, n):
    """Where to look for the parts the middle frame does not show, in order and without repeats: the windows the
    contract names for them, then the lock's frames. A target without a window, or with one that does not lie in
    the shot, means the whole shot (as kit/reel.py reads it)."""
    out = []
    for t in (shot.get('targets') or []) if isinstance(shot, dict) else []:
        w = t.get('window') if isinstance(t, dict) else None
        w = [w, w] if type(w) is int else w
        if not (isinstance(w, list) and len(w) == 2 and all(type(x) is int for x in w) and 1 <= w[0] <= w[1] <= n):
            continue
        part = str(t.get('part') or '').upper()        # '<PACKAGE>_<object name>', or the package itself
        if any(part == k or part.startswith(k + '_') for k in missing):
            out += [w[0], (w[0] + w[1]) // 2, w[1]]
    out += [int(f) for f in lock]
    return [f for i, f in enumerate(out) if f not in out[:i]]


def over_shot(seen, mid, where, look):
    """seen: {part: share at the middle frame}; where(missing parts) -> the frames to look at; look(frame) ->
    {part: share}. Returns (seen, report). When the middle frame shows every part: what came in, and None. Else the
    best share of each part over the frames looked at, and dict(floor; frames: looked at, the middle one first; of:
    all that were to be looked at; left: those of them the bound MOST left out; at: {part: [[frame, share], ...]};
    hidden: {part: the frames looked at that do not show it}; not_seen: the parts no frame showed)."""
    missing = sorted(k for k, v in seen.items() if not v >= FLOOR)
    if not missing:
        return seen, None
    todo = [f for f in where(missing) if f != mid]
    at = {k: [[mid, float(v)]] for k, v in seen.items()}
    looked = []
    for f in todo[:MOST]:
        if all(max(v for _, v in rows) >= FLOOR for rows in at.values()):
            break                                   # every part has been seen: the rule is decided
        got = look(f)
        looked.append(f)
        for k in at:
            at[k].append([f, float(got.get(k, 0.0))])
    best = {k: max(v for _, v in rows) for k, rows in at.items()}
    hidden = {k: [f for f, v in rows if not v >= FLOOR] for k, rows in at.items()}
    not_seen = sorted(k for k, v in best.items() if not v >= FLOOR)
    return best, dict(floor=FLOOR, frames=[mid] + looked, of=[mid] + todo, left=todo[MOST:] if not_seen else [],
                      at=at, hidden={k: v for k, v in hidden.items() if v}, not_seen=not_seen)
