# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a viewer sees of a hand, in numbers.

    from closeup import hand, seen
    seen.failures(seen.shape(h))                       # the hand itself, at rest: [] when it is inside every range
    seen.failures(seen.posed(h, fit))                  # one fitted grip
    seen.failures(seen.painted(h))                     # the nails in the baked skin maps

The fit's contact error says that the pads sit on the thing. It says nothing about whether the hand looks like a
hand, and the first judged round showed the gap: 0.00 mm of contact error and green proportions on hands that
four or five of five judges refused on every card. These are the quantities behind the items they failed, so
that a hand people would refuse for the same reasons does not come out green again:

* the thumb, "as long and slim as a finger, a tube from near the wrist with no fleshy base": where the thumb
  turns (the length of its base bone), how much of the ball of the thumb goes with it, how wide the thumb is
  against the index finger and against its own length, how far the base bone stands off the index finger;
* the fingers, "short tapered cones, knuckle-less": how much they narrow from the middle joint to the last joint
  and to the nail, and whether the middle joint is wider than the shaft;
* the pads, which "only touch without flattening": how much skin lies flat on the thing under each pressing pad;
* the nails, "a nail-less stump" (second round): how much of the back of each fingertip the painted plate covers.

Every range says where it comes from. `FIRST_ROUND` holds what the refused hand measured, `tests/more/
body_numbers.py` checks that the refused hand still fails and the present one passes. Numpy only; everything
is measured on the control mesh the rig skins, in metres.

These ranges refuse a hand; they do not accept one. In the second judged round the shape, the opening and the
patches were all inside them, and five of six cards were refused all the same: the open hand seen from above
passed, the same hand seen from the height of the table and the closed grips did not, because the judges could
not name the digits there (README, "The judged checks of the hand"). What decides is the judged card of the
shot as it is framed.
"""
import numpy as np

try:
    from . import hand as H
except ImportError:                                   # run as a script next to hand.py
    import hand as H

# name: (least, most, where the range comes from). None = no bound on that side.
SHAPE = {
    "thumb base bone / hand length": (
        0.21, 0.29, "the first metacarpal is a quarter of the hand's length (44-47 mm in a hand of 180-190 mm); "
                    "a shorter base bone means the thumb turns in the middle of the ball of the thumb"),
    "ball of the thumb that goes with the thumb": (
        0.60, None, "the muscles of the ball of the thumb sit on the first metacarpal and move with it; "
                    "share of the base bone in the skin over them"),
    "free thumb / free index": (
        0.60, 0.95, "crotch-to-tip lengths of adult hands: thumb about 59 mm, index finger 72-75 mm, so 0.8"),
    "thumb width / index width (joints)": (
        1.02, 1.30, "breadth of the thumb's joint against the index finger's middle joint in adult hands: 1.05-1.2"),
    "free thumb / thumb width": (
        2.2, 2.9, "a thumb is 58-60 mm from the crotch and 22-23 mm across its joint: 2.6; a finger is 3.6 and more"),
    "finger width, last joint / middle joint": (
        0.85, 1.0, "joint breadths of adult fingers: the last joint is 0.86-0.92 of the middle joint; a cone is less"),
    "finger width, nail / middle joint": (
        0.80, 0.95, "halfway along the nail a finger is still about 0.8 of its middle joint: a rounded tip, not a point"),
    "finger width, middle joint / shaft": (
        1.02, 1.15, "the middle joint is the widest part of a finger: wider than the shaft of the first segment"),
    "index length / width": (
        3.4, 4.8, "adult index fingers: about 72 mm long (three segments) and 18-20 mm across the middle joint"),
}
POSED = {
    "thumb base bone off the index (degrees)": (
        10.0, 50.0, "the web lets the first metacarpal stand about 50 degrees off the second; they never cross"),
    "contact patch / least to see (pressing pads)": (
        1.0, None, "the pulp of a fingertip gives 1-2 mm under a light hold and lays 30 mm2 and more flat on a "
                   "plane (6 mm across), less on a thin thing: least = 30 mm2 x sqrt(r / (r + 8 mm))"),
}
PAINTED = {
    "nail plate / fingertip breadth squared (least digit)": (
        0.30, None, "a nail is 0.6-0.7 of its fingertip's breadth and about as long as wide: 0.35-0.45. The cards of "
                    "the second judged round had 0.02 on the thumb and 0.17 on the index finger, and judges wrote "
                    "'a nail-less stump'; the first round's thumb had 0.25"),
    "nail plate / fingertip breadth squared (largest digit)": (
        None, 0.60, "a plate larger than that runs over the end or the sides of the fingertip: the first round's "
                    "fingers had 0.50-0.69 with the plate drawn over the tip, and judges saw nails on the pad side"),
}
RANGES = dict(SHAPE, **POSED, **PAINTED)
# What the hand of the first judged round measured (the asset as extracted, its own rig and the fits of that round:
# knob, pen, flat hand). All six cards were refused; the thumb failed with 28 of 30 judges, the lengths with 24.
FIRST_ROUND = {
    "thumb base bone / hand length": 0.149,
    "ball of the thumb that goes with the thumb": 0.46,
    "free thumb / free index": 0.80,
    "thumb width / index width (joints)": 0.99,
    "free thumb / thumb width": 3.00,
    "finger width, last joint / middle joint": 0.83,
    "finger width, nail / middle joint": 0.79,
    "finger width, middle joint / shaft": 0.98,
    "index length / width": 3.96,
    "thumb base bone off the index (degrees)": (46.2, 57.6, 48.7),
    "contact patch / least to see (pressing pads)": (0.44, 0.98, 0.61),
    "nail plate / fingertip breadth squared (least digit)": 0.25,
    "nail plate / fingertip breadth squared (largest digit)": 0.69,
}


def _faces(h):
    out, k = [], 0
    for n in h.face_len:
        out.append(h.loop_vert[k:k + n])
        k += n
    return out


def _region(h):
    return h.region if hasattr(h, "region") else h.wi[:, 0]


def section(h, S, p0, n, faces=None):
    """Cut the skin `S` with the plane through `p0` across `n`. Returns the loop of the cut that lies round `p0`
    as an array of points (empty when the plane misses the skin)."""
    faces = _faces(h) if faces is None else faces
    d = (S - p0) @ n
    pts, links, key = [], {}, {}
    for f in faces:
        df = d[f]
        if df.min() > 0 or df.max() < 0:
            continue
        cut = []
        for a, b in zip(f, np.roll(f, -1)):
            da, db = d[a], d[b]
            if (da > 0) != (db > 0):
                e = (min(a, b), max(a, b))
                if e not in key:
                    key[e] = len(pts)
                    pts.append(S[a] + (S[b] - S[a]) * (da / (da - db)))
                cut.append(key[e])
        for i in range(0, len(cut) - 1, 2):
            links.setdefault(cut[i], []).append(cut[i + 1])
            links.setdefault(cut[i + 1], []).append(cut[i])
    if not pts:
        return np.zeros((0, 3))
    P = np.array(pts)
    start = int(np.argmin(np.linalg.norm(P - p0, axis=1)))
    seen_, todo = {start}, [start]
    while todo:
        u = todo.pop()
        for v in links.get(u, ()):
            if v not in seen_:
                seen_.add(v)
                todo.append(v)
    return P[sorted(seen_)]


def profile(h, digit, step=0.002, faces=None):
    """Sections of one digit of the rest hand, from its tip toward the wrist. Each row: dict(bone, frac (along the
    bone from its head), arc (metres from the tip of the skin), width (across, along the flexion axis), thick,
    reach (the farthest point of the loop from the bone))."""
    M = h.matrices()
    S = h.skin(M)
    J = h.joints(M)
    faces = _faces(h) if faces is None else faces
    rows = []
    last = digit + ".3"
    hd, tl = J[last]
    dirn = H.unit(tl - hd)
    tipv = np.where(_region(h) == h.ix[last])[0]
    tip_arc = float(((S[tipv] - hd) @ dirn).max())            # where the skin ends, beyond the bone's tail
    arc0 = 0.0
    for b in [digit + ".%d" % j for j in ((3, 2, 1) if digit == "thumb" else (3, 2, 1, 0))]:
        hd, tl = J[b]
        L = float(np.linalg.norm(tl - hd))
        dirn = (tl - hd) / L
        s = M[h.ix[b]][:3, :3] @ h._mir(h.s[b])
        nn = np.cross(dirn, s)
        top = tip_arc if b == last else L
        for i in range(int(top / step) + 1):
            x = top - i * step                                 # distance from the bone's head
            if b == last and i == 0:
                continue
            p0 = hd + dirn * x
            loop = section(h, S, p0, dirn, faces)
            if not len(loop):
                continue
            Q = loop - p0
            rows.append(dict(bone=b, frac=x / L, arc=arc0 + (top - x), width=float(np.ptp(Q @ s)),
                             thick=float(np.ptp(Q @ nn)), reach=float(np.linalg.norm(Q, axis=1).max())))
        arc0 += top
    return rows


def free_length(rows, wide=2.4):
    """Arc length from the tip to where the digit stops being a tube of its own: the first section whose loop
    reaches `wide` times farther from the bone than the digit's own sections near the tip."""
    near = [r["reach"] for r in rows if r["bone"].endswith(".3") and 0.15 < r["frac"] < 0.85]
    ref = float(np.median(near)) if near else 0.01
    for r in rows:
        if r["reach"] > wide * ref:
            return r["arc"]
    return rows[-1]["arc"]


def _at(rows, bone, frac):
    c = [r for r in rows if r["bone"] == bone]
    return min(c, key=lambda r: abs(r["frac"] - frac)) if c else None


def _share(h, bone):
    w = np.zeros(len(h.V))
    for k in range(h.wi.shape[1]):
        w += np.where(h.wi[:, k] == h.ix[bone], h.ww[:, k], 0.0)
    return w


def shape(h):
    """The quantities of `SHAPE` for the hand at rest: {name: value}."""
    faces = _faces(h)
    rows = {dg: profile(h, dg, faces=faces) for dg in ("thumb", "index", "middle", "ring")}
    seg = lambda b: float(np.linalg.norm(h.tail[h.ix[b]] - h.head[h.ix[b]]))
    q = {"thumb base bone / hand length": seg("thumb.1") / h.length}
    # the ball of the thumb: palm-side skin under the line from the thumb's knuckle to the wrist joint
    a, b = h.head[h.ix["thumb.2"]], h.head[h.ix["hand"]]
    d = b - a
    t = (h.V - a) @ d / (d @ d)
    foot = a + np.outer(t, d)
    ball = (t > 0.25) & (t < 0.60) & (np.linalg.norm((h.V - foot)[:, :2], axis=1) < 0.07 * h.length) & (h.V[:, 2] < foot[:, 2])
    q["ball of the thumb that goes with the thumb"] = float(_share(h, "thumb.1")[ball].mean()) if ball.any() else 0.0
    ft, fi = free_length(rows["thumb"]), free_length(rows["index"])
    q["free thumb / free index"] = ft / fi
    tj, ij = _at(rows["thumb"], "thumb.3", 0.0), _at(rows["index"], "index.2", 0.0)
    q["thumb width / index width (joints)"] = tj["width"] / ij["width"]
    q["free thumb / thumb width"] = ft / tj["width"]
    last, nail, knuckle = [], [], []
    for f in ("index", "middle", "ring"):
        pip, dip = _at(rows[f], f + ".2", 0.0), _at(rows[f], f + ".3", 0.0)
        mid, shaft = _at(rows[f], f + ".3", 0.5), _at(rows[f], f + ".1", 0.6)
        last.append(dip["width"] / pip["width"])
        nail.append(mid["width"] / pip["width"])
        knuckle.append(pip["width"] / shaft["width"])
    q["finger width, last joint / middle joint"] = float(np.mean(last))
    q["finger width, nail / middle joint"] = float(np.mean(nail))
    q["finger width, middle joint / shaft"] = float(np.mean(knuckle))
    q["index length / width"] = (seg("index.1") + seg("index.2") + seg("index.3")) / ij["width"]
    return q


def patch_areas(h, S, thing):
    """Area (m2) of skin inside `thing`, per pad: `Hand.patches`, also for a hand of the first round's module."""
    if not hasattr(h, "region"):
        h.region = h.wi[:, 0]
    return H.Hand.patches(h, S, thing) if not hasattr(h, "patches") else h.patches(S, thing)


def posed(h, fit=None, pose=None, root=None, thing=None, pads=None, M=None):
    """The quantities of `POSED` for one posed hand: a `Fit`, or a pose (with `thing` and the digits `pads` that
    press on it, the contact patches are measured too). Returns {name: value}; "patches" holds every patch in mm2."""
    if fit is not None:
        pose, root, thing = fit.pose, fit.root, fit.shape
        pads = [n for n, _ in fit.marks if n in h.pad] if pads is None else pads
    M = h.matrices(pose, root) if M is None else M
    J = h.joints(M)
    a, b = H.unit(J["thumb.1"][1] - J["thumb.1"][0]), H.unit(J["index.0"][1] - J["index.0"][0])
    q = {"thumb base bone off the index (degrees)": float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))}
    if thing is not None and pads:
        A = patch_areas(h, h.skin(M), thing)
        q["contact patch / least to see (pressing pads)"] = min(A.get(dg, 0.0) for dg in pads) / H.least_patch(thing)
        q["patches"] = {k: round(v * 1e6, 1) for k, v in A.items()}
    return q


def painted(h, maps=None, res=512):
    """The quantities of `PAINTED`: what the baked skin maps show of the nails. For every digit the area of the
    nail plate over the square of the breadth of its fingertip; the least and the largest of the five are held
    against the ranges, "nails" has all five. `maps`: what `skin.bake` returned for this hand (baked here when
    not given). A hand can have every bone right and still show a thumb without a nail: the plate is painted
    by rule, and the rule can miss the back of a fingertip."""
    try:
        from . import skin
    except ImportError:
        import skin
    if not hasattr(h, "region"):
        h.region = h.wi[:, 0]
    if maps is None:
        maps = skin.bake(h, res=res)
    plate = maps["mask"][..., 0]
    covered, _, B = skin.raster(h, plate.shape[0])
    area = sum(0.5 * np.linalg.norm(np.cross(h.V[f[j]] - h.V[f[0]], h.V[f[j + 1]] - h.V[f[0]]))
               for f in _faces(h) for j in range(1, len(f) - 1))
    texel = area / covered.sum()
    nails = {}
    for dg in H.DIGITS:
        b = dg + ".3"
        i = h.ix[b]
        P = h.V[_region(h) == i] - h.head[i]
        a = P @ h.d[b] / np.linalg.norm(h.tail[i] - h.head[i])
        breadth = np.ptp(P[(a > 0.4) & (a < 0.8)] @ h.s[b])
        nails[dg] = float((plate[covered & (B == i)] > 0.5).sum() * texel / breadth ** 2)
    return {"nail plate / fingertip breadth squared (least digit)": min(nails.values()),
            "nail plate / fingertip breadth squared (largest digit)": max(nails.values()),
            "nails": {k: round(v, 2) for k, v in nails.items()}}


def failures(q, ranges=None):
    """Lines naming every quantity of `q` that is outside its range."""
    out = []
    for name, (lo, hi, why) in (ranges or RANGES).items():
        if name not in q:
            continue
        v = q[name]
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            out.append("%s = %.2f, outside %s to %s (%s)" % (name, v, "-" if lo is None else "%g" % lo,
                                                            "-" if hi is None else "%g" % hi, why))
    return out


def table(q, ranges=None):
    return ["%-46s %7.2f   %s to %s" % (n, q[n], "-" if lo is None else "%g" % lo, "-" if hi is None else "%g" % hi)
            for n, (lo, hi, _) in (ranges or RANGES).items() if n in q]
