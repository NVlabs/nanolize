# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The shapes the figure is made of, as arrays: tubes, rounded lumps, the folds of cloth, the weights that tie
a surface to the bones. Only numpy; `build.py` turns them into meshes."""
import numpy as np

try:
    from . import body as B
except ImportError:
    import body as B

unit, X, Y, Z, DEG = B.unit, B.X, B.Y, B.Z, B.DEG


def step(x):
    """0 below 0, 1 above 1, smooth between."""
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


# ---------------------------------------------------------------------- closed surfaces to be joined
def tube(path, ra, rb=None, up=Z, seg=20, power=2.0, caps=("round", "round"), shift=None):
    """A closed tube along `path` (K, 3): its sections are superellipses (power 2: an ellipse; more: boxier)
    with half-axes ra (sideways) and rb (along `up`, carried along the path), one of each per point of the
    path. caps: "round", "flat" or None (left open) at the start and the end. shift: (K,) moves each section
    along its `up`. Returns (vertices, faces), the faces turned outwards."""
    path = np.asarray(path, dtype=float)
    K = len(path)
    ra = np.broadcast_to(np.asarray(ra, dtype=float), (K,))
    rb = ra if rb is None else np.broadcast_to(np.asarray(rb, dtype=float), (K,))
    t = unit(np.gradient(path, axis=0))
    n = np.empty((K, 3))
    v = np.asarray(up, dtype=float) - t[0] * (np.asarray(up, dtype=float) @ t[0])
    if np.linalg.norm(v) < 1e-6:
        v = np.cross(t[0], X if abs(t[0] @ X) < 0.9 else Y)
    n[0] = unit(v)
    for i in range(1, K):
        n[i] = unit(n[i - 1] - t[i] * (n[i - 1] @ t[i]))
    side = np.cross(n, t)
    th = np.linspace(0.0, 2.0 * np.pi, seg, endpoint=False)
    c, s = np.cos(th), np.sin(th)
    cx, sy = np.sign(c) * np.abs(c) ** (2.0 / power), np.sign(s) * np.abs(s) ** (2.0 / power)
    centre = path if shift is None else path + n * np.asarray(shift, dtype=float)[:, None]

    def ring(i, k=1.0, off=0.0):
        return centre[i] + t[i] * off + k * (ra[i] * cx[:, None] * side[i] + rb[i] * sy[:, None] * n[i])
    rings, poles = [ring(i) for i in range(K)], [centre[0], centre[K - 1]]
    for e, i, sg in ((0, 0, -1.0), (1, K - 1, 1.0)):
        if caps[e] == "round":
            r = min(ra[i], rb[i])
            extra = [ring(i, np.cos(a), sg * r * np.sin(a)) for a in (30 * DEG, 60 * DEG)]
            rings = (extra[::-1] + rings) if e == 0 else (rings + extra)
            poles[e] = centre[i] + t[i] * sg * r
    V = np.concatenate(rings + [np.array(poles)])
    F, nr = [], len(rings)
    for i in range(nr - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            F.append((i * seg + j, i * seg + j2, (i + 1) * seg + j2, (i + 1) * seg + j))
    p0, p1 = nr * seg, nr * seg + 1
    for j in range(seg):
        j2 = (j + 1) % seg
        if caps[0] is not None:
            F.append((p0, j2, j))
        if caps[1] is not None:
            F.append((p1, (nr - 1) * seg + j, (nr - 1) * seg + j2))
    return V, F


def loop(path, r, seg=8):
    """A closed ring of round section along a closed, nearly flat path (K, 3): an edge trim, a ring, a brim."""
    path = np.asarray(path, dtype=float)
    K = len(path)
    t = unit(np.roll(path, -1, axis=0) - np.roll(path, 1, axis=0))
    c = path.mean(axis=0)
    nrm = unit(np.cross(path - c, np.roll(path, -1, axis=0) - c).sum(axis=0))
    side = unit(np.cross(nrm, t))
    th = np.linspace(0.0, 2.0 * np.pi, seg, endpoint=False)
    V = (path[:, None, :] + r * (np.cos(th)[None, :, None] * side[:, None, :] + np.sin(th)[None, :, None] * nrm)).reshape(-1, 3)
    F = []
    for i in range(K):
        i2 = (i + 1) % K
        for j in range(seg):
            j2 = (j + 1) % seg
            F.append((i * seg + j, i * seg + j2, i2 * seg + j2, i2 * seg + j))
    return V, F


def lump(center, radii, R=None, seg=16):
    """A rounded lump: an ellipsoid with half-axes `radii`, turned by R."""
    z = np.cos(np.linspace(0.0, np.pi, seg // 2 + 1))[1:-1][::-1]
    V, F = tube(np.stack([0 * z, 0 * z, z], axis=1), np.sqrt(1.0 - z * z), up=Y, seg=seg, caps=("flat", "flat"))
    V[-2], V[-1] = (0, 0, -1), (0, 0, 1)
    V = V * np.asarray(radii, dtype=float)
    return (V @ np.asarray(R, dtype=float).T if R is not None else V) + np.asarray(center, dtype=float), F


def join(parts):
    """Several (vertices, faces) as one."""
    V, F, k = [], [], 0
    for v, f in parts:
        V.append(v)
        F += [tuple(int(i) + k for i in face) for face in f]
        k += len(v)
    return np.concatenate(V), F


def arc(a, corner, b, radius, n=5):
    """The path a, corner, b with the corner rounded: points from a to b."""
    a, corner, b = (np.asarray(p, dtype=float) for p in (a, corner, b))
    r = min(radius, 0.45 * np.linalg.norm(a - corner), 0.45 * np.linalg.norm(b - corner))
    p0, p1 = corner + unit(a - corner) * r, corner + unit(b - corner) * r
    u = np.linspace(0.0, 1.0, n)[:, None]
    return np.concatenate([[a], (1 - u) ** 2 * p0 + 2 * u * (1 - u) * corner + u * u * p1, [b]])


def along(points, n):
    """n points spread evenly by length along a path through `points`, rounded by a spline through them."""
    P = np.asarray(points, dtype=float)
    P = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    out = []
    for i in range(1, len(P) - 2):
        for u in np.linspace(0.0, 1.0, 12, endpoint=False):
            out.append(0.5 * ((2 * P[i]) + (-P[i - 1] + P[i + 1]) * u + (2 * P[i - 1] - 5 * P[i] + 4 * P[i + 1] - P[i + 2]) * u * u
                              + (-P[i - 1] + 3 * P[i] - 3 * P[i + 1] + P[i + 2]) * u ** 3))
    out = np.array(out + [P[-2]])
    d = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    want = np.linspace(0.0, d[-1], n)
    return np.stack([np.interp(want, d, out[:, k]) for k in range(3)], axis=1)


# ---------------------------------------------------------------------- where a point is on a limb
def chart(V, a, b, ref):
    """For points V and a limb from a to b: metres along it from a, distance from its axis, and the angle
    about it counted from the direction `ref`."""
    d = unit(np.asarray(b, dtype=float) - a)
    P = V - a
    s = P @ d
    perp = P - s[:, None] * d
    e1 = unit(np.asarray(ref, dtype=float) - d * (np.asarray(ref, dtype=float) @ d))
    return s, np.linalg.norm(perp, axis=1), np.arctan2(perp @ np.cross(d, e1), perp @ e1)


def to_segment(P, a, b):
    """Distance of points from a segment, and where along it (0..1) the nearest point is."""
    ab = np.asarray(b, dtype=float) - a
    u = np.clip((P - a) @ ab / max(float(ab @ ab), 1e-12), 0.0, 1.0)
    return np.linalg.norm(P - (a + u[:, None] * ab), axis=1), u


def to_path(P, pts):
    """Distance of points from a path through `pts`."""
    return np.min([to_segment(P, pts[i], pts[i + 1])[0] for i in range(len(pts) - 1)], axis=0)


# ---------------------------------------------------------------------- folds
def draw_folds(rng, count, u_range, v_range, length, width, height, slant=0.0, slant_sd=0.2):
    """`count` folds of cloth in a chart (u: metres along a limb, v: metres round it). Each is a ridge
    `length` long (lowest, highest) that runs round the limb when slant is 0, `width` wide and `height`
    high. Returns rows (u, v, slant, half length, width, height)."""
    f = np.empty((count, 6))
    f[:, 0], f[:, 1] = rng.uniform(*u_range, count), rng.uniform(*v_range, count)
    f[:, 2] = slant + slant_sd * rng.standard_normal(count)
    f[:, 3], f[:, 4], f[:, 5] = 0.5 * rng.uniform(*length, count), rng.uniform(*width, count), rng.uniform(*height, count)
    return f


def folds(f, u, v, period=None):
    """The height (m) of the folds `f` at points (u, v); `period`: the length after which v comes round again.
    A fold is a rounded ridge with a shallow valley on each side, fading towards its ends."""
    h = np.zeros(len(u))
    for u0, v0, a, half, w, top in f:
        du, dv = u - u0, v - v0
        if period is not None:
            dv = (dv + 0.5 * period) % period - 0.5 * period
        xi = (du * np.sin(a) + dv * np.cos(a)) / half
        eta = (du * np.cos(a) - dv * np.sin(a)) / w
        near = (np.abs(xi) < 1.0) & (np.abs(eta) < 4.0)
        if not near.any():
            continue
        e, x = eta[near], xi[near]
        h[near] += top * (1.0 - x * x) ** 2 * (np.exp(-np.abs(e) ** 1.6) - 0.42 * np.exp(-((np.abs(e) - 1.8) ** 2) / 0.9))
    return h


# ---------------------------------------------------------------------- what ties a surface to the bones
def suit_weights(V, body, bind):
    """{bone: weight per vertex} for the suit in the pose it is modelled in. The arms take what is near
    them, the trunk the rest by height; where two bones meet the weights cross over a hand's breadth, so
    cloth bends in a curve and not in a crease."""
    J, n = body.J, len(V)
    s = body.stature / 1.756
    lean = B.rot(X, body.recline * DEG)
    Vu = (V - J["pelvis"]) @ lean + J["pelvis"]          # as if the back stood upright
    up_z = lambda name: float(((J[name] - J["pelvis"]) @ lean + J["pelvis"])[2])        # noqa: E731
    flat = np.array([body.m["chest depth"] / body.m["chest breadth"], 1.0, 1.0])          # the trunk is wider than deep
    spine = [J["pelvis"] - Z * 0.07 * s, J["pelvis"], J["lumbar"], J["chest"], J["neck"]]
    d_trunk = to_path(V * flat, [p * flat for p in spine]) - 0.5 * body.m["chest depth"]
    d_leg = {sd: to_path(V, [J["hip." + sd], J["knee." + sd], J["ankle." + sd]]) - 0.5 * body.m["thigh thickness"] for sd in B.SIDES}
    W = {}
    arm_share = {}
    for sd in B.SIDES:
        a = bind["arms"][sd]
        S, E, Wr = a.S[0], a.E[0], a.W[0]
        d_arm = to_path(V, [S, E, Wr]) - 0.5 * body.m["upper arm thickness"]
        rest = np.minimum(d_trunk, np.minimum(d_leg["R"], d_leg["L"]))
        arm_share[sd] = step(0.5 + (rest - d_arm) / 0.07)
        u, f = unit(E - S), unit(Wr - E)
        up = step(((V - S) @ u + 0.035) / 0.115)
        fore = step(((V - E) @ unit(u + f) + 0.05) / 0.10)
        twist = step((((V - E) @ f) / body.L2 - 0.50) / 0.45)
        W["clavicle." + sd] = arm_share[sd] * (1.0 - up)
        W["upper_arm." + sd] = arm_share[sd] * up * (1.0 - fore)
        W["forearm." + sd] = arm_share[sd] * up * fore * (1.0 - twist)
        W["wrist." + sd] = arm_share[sd] * up * fore * twist
    trunk = np.clip(1.0 - arm_share["R"] - arm_share["L"], 0.0, 1.0)
    legs = step(0.5 + (d_trunk - np.minimum(d_leg["R"], d_leg["L"])) / 0.06) * (Vu[:, 2] < up_z("lumbar"))
    sp = step((Vu[:, 2] - (up_z("lumbar") - 0.05)) / 0.10) * (1.0 - legs)
    ch = step((Vu[:, 2] - (up_z("chest") - 0.06)) / 0.12)
    W["pelvis"] = trunk * (1.0 - sp)
    W["spine"] = trunk * sp * (1.0 - ch)
    chest = trunk * sp * ch
    for sd in B.SIDES:                                   # the top of the shoulder goes with the collar bone
        c = 0.8 * step(1.0 - np.linalg.norm(V - J["shoulder." + sd], axis=1) / (0.13 * s))
        W["clavicle." + sd] = W["clavicle." + sd] + chest * c
        chest = chest * (1.0 - c)
    W["chest"] = chest
    tot = sum(W.values())
    return {b: w / np.maximum(tot, 1e-9) for b, w in W.items()}


def glove_weights(P, hand):
    """{bone: weight per vertex} for a glove. P: its vertices in the hand's own frame, as a right hand, in the
    half-open pose it is modelled in. Each digit takes what lies round it past its knuckle; its joints cross
    over a few millimetres; the cuff end goes with the forearm's turn."""
    q = hand.rest
    parts, W = {}, {}
    for dg in B.DIGITS:
        G = hand.chain(dg, q[dg])
        parts[dg] = [(B.at(G[k], a), B.at(G[k], b)) for k, (a, b) in enumerate(hand.ends(dg))]
    dist = {dg: np.min([to_segment(P, a, b)[0] for a, b in parts[dg]], axis=0) / hand.rad[dg][0] for dg in B.DIGITS}
    order = np.argmin(np.stack([dist[dg] for dg in B.DIGITS]), axis=0)
    palm = np.ones(len(P))
    for i, dg in enumerate(B.DIGITS):
        mine = order == i
        (a0, b0), (a1, b1), (a2, b2) = parts[dg]
        d0, d1, d2 = unit(b0 - a0), unit(b1 - a1), unit(b2 - a2)
        r = hand.rad[dg]
        if dg == "thumb":                                # the ball of the thumb goes with it, the further from the wrist the more
            root = step(((P - a0) @ d0 - 0.004) / (0.55 * np.linalg.norm(b0 - a0))) * step((2.6 - dist[dg]) / 1.2)
        else:
            root = step(((P - a0) @ d0 + 0.6 * r[0]) / (1.5 * r[0])) * step((2.2 - dist[dg]) / 0.9)
        share = np.where(mine, root, 0.0)
        w1 = step(((P - a1) @ unit(d0 + d1) + 0.6 * r[1]) / (1.2 * r[1]))
        w2 = step(((P - a2) @ unit(d1 + d2) + 0.6 * r[2]) / (1.2 * r[2]))
        if dg == "thumb":                                # the web towards the forefinger goes with the thumb's base, not with its end joints:
            w1 = w1 * step((1.6 - dist[dg]) / 0.4)        # else a thumb that bends far draws it out to a point
        W["%s.1" % dg], W["%s.2" % dg], W["%s.3" % dg] = share * (1 - w1), share * w1 * (1 - w2), share * w1 * w2
        palm = palm - share
    cuff = step((-P[:, 0] - 0.004) / 0.03)                # behind the wrist joint
    W["hand"], W["wrist"] = np.clip(palm, 0.0, 1.0) * (1.0 - cuff), np.clip(palm, 0.0, 1.0) * cuff
    return W, order, parts
