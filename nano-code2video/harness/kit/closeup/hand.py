# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The shared hand as numbers: skeleton, joint limits, proportions, poses, grips fitted to an object, contact error.

Only numpy is needed here, so everything in this file can be checked without Blender (`python hand.py` runs the
self-test). `build.py` turns the same data into a Blender mesh with an armature and keys the poses.

Units are metres and degrees. The hand lives in its own frame: the wrist joint at the origin, +X towards the
fingers, +Z out of the back of the hand; a left hand has its thumb at -Y, a right hand is the mirror image at +Y.
A pose is a dict of anatomical joint angles, 0 = the digit straight in line with its metacarpal:

    {"wrist": (flex, dev),                      # + flex bends the palm towards the forearm, + dev towards the little finger
     "thumb": (cmc_flex, cmc_abd, cmc_twist, mcp, ip),   # the base of the thumb is measured from its rest position
     "index": (mcp, spread, pip, dip), "middle": ..., "ring": ..., "little": ...,   # + spread = away from the middle finger
     "cup": deg}                                # the little-finger side of the palm folding in

A missing entry means the rest position of the asset (a relaxed hand, `Hand.rest`). Every angle is clamped to
`LIMITS`; `Hand.clamp` says what it clamped.
"""
import os

import numpy as np

FINGERS = ("index", "middle", "ring", "little")
DIGITS = ("thumb",) + FINGERS

# Joint limits in degrees (active range of a healthy adult hand, rounded; goniometry tables agree within about 10).
LIMITS = {
    "wrist": ((-70.0, 80.0), (-20.0, 30.0)),                      # flexion (- = extension), deviation (+ = ulnar)
    # the base of the thumb is measured from the rest position, where its base bone stands 16 degrees out of the
    # plane of the palm and 28 degrees off the index finger's metacarpal: across the palm (- = away from the
    # index), out of the palm, turning the pad to the fingers; then the knuckle and the joint
    "thumb": ((-30.0, 45.0), (-25.0, 40.0), (-15.0, 85.0), (-10.0, 60.0), (-15.0, 85.0)),
    # how far the thumb's base bone may stand off the index finger's metacarpal, whatever the three angles above
    # add up to: the web of skin between them allows about 50 degrees, and the two bones never cross
    "thumb_open": (10.0, 50.0),
    "finger": ((-30.0, 90.0), (-20.0, 20.0), (0.0, 110.0), (-5.0, 80.0)),
    "cup": (0.0, 20.0),
}
# What a human hand measures, as ratios of lengths between joint centres (and to fingertips). The asset must lie
# inside every range; `Hand.proportions()` gives its values, `selftest` compares them.
PROPORTIONS = {
    "middle finger / hand length": (0.40, 0.52),
    "index / middle": (0.84, 0.97),
    "ring / middle": (0.88, 1.00),
    "little / middle": (0.62, 0.82),
    "thumb (two free segments) / index": (0.66, 0.92),
    "thumb width / index width": (1.08, 1.50),
    "palm width / hand length": (0.38, 0.52),
    "middle segment / first segment (fingers, mean)": (0.55, 1.00),
    "last segment / middle segment (fingers, mean)": (0.70, 1.25),
    "thumb base thickness / palm thickness": (1.10, 2.20),
    "web path / straight line (thumb to index knuckle)": (1.00, 1.60),
}
# Where the thumb's base joint is, from the wrist joint, in hand lengths: along the hand, toward the thumb's side,
# toward the palm (the trapezium; the first metacarpal is then a quarter of the hand's length).
THUMB_BASE = (0.085, 0.115, -0.060)
# Breadth of the digits: position along the digit (0 the knuckle, 1 the middle joint, 2 the last joint, 3 the end
# of the last bone; for the thumb 1 the knuckle, 2 its joint, 3 the end), factor across, factor in thickness.
PROFILE = {
    "finger": ((0.0, 0.3, 0.62, 1.0, 1.5, 2.0, 2.5, 2.85, 3.3),
               (1.0, 0.99, 0.975, 1.05, 1.03, 1.115, 1.11, 1.06, 1.0),
               (1.0, 1.0, 0.985, 1.03, 1.01, 1.06, 1.05, 1.02, 1.0)),
    "thumb": ((0.0, 0.6, 1.0, 1.5, 2.0, 2.5, 2.9, 3.4),
              (1.0, 1.0, 1.06, 1.10, 1.17, 1.17, 1.10, 1.0),
              (1.0, 1.0, 1.02, 1.03, 1.05, 1.05, 1.03, 1.0)),
}
# The part of the thumb's turn about its base bone that the skin on that bone follows.
TWIST_SHARE = 0.4
# How far a touching pad sinks into a hard thing (metres): the pulp of a fingertip gives 1 to 2 mm under the
# light force of holding or touching, and that is what lays down a contact patch one can see.
PRESS = 0.0015
# The least patch of skin (m2) that one sees lie flat under a pressing pad: 30 mm2 on a plane (6 mm across, a
# third of a fingertip's width) at the full press, less on a thin thing, which a pad of 8 mm radius wraps less.
PATCH, PAD_RADIUS = 30e-6, 0.008
SEARCH = ("C2V_CLOSEUP_HAND", "~/assets/closeup/hand_hm08_L.npz")


def least_patch(thing, press=PRESS):
    r = getattr(thing, "r", None)
    return PATCH * (1.0 if r is None else float(np.sqrt(r / (r + PAD_RADIUS)))) * min(1.0, press / PRESS)


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / max(1e-12, np.linalg.norm(v))


def rot(axis, deg):
    """3 x 3 rotation about a unit axis."""
    a = np.radians(deg)
    x, y, z = axis
    c, s = np.cos(a), np.sin(a)
    C = 1.0 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def about(p, R):
    """4 x 4: the rotation R about the point p."""
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = p - R @ p
    return M


def rigid(t=(0, 0, 0), rv=(0, 0, 0)):
    """4 x 4 from a translation and a rotation vector (axis times angle in radians)."""
    M = np.eye(4)
    a = float(np.linalg.norm(rv))
    if a > 1e-12:
        M[:3, :3] = rot(np.asarray(rv) / a, np.degrees(a))
    M[:3, 3] = t
    return M


def find_asset(path=None):
    cands = [path] if path else []
    if os.environ.get(SEARCH[0]):
        cands.append(os.environ[SEARCH[0]])
    cands.append(os.path.expanduser(SEARCH[1]))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    raise FileNotFoundError(
        "closeup: the hand asset was not found (looked at %s). Do not model a hand in its place: ask for the "
        "asset library (~/assets/closeup) or set C2V_CLOSEUP_HAND." % ", ".join(str(c) for c in cands))


class Hand:
    """Rest data of one hand and its kinematics. All coordinates are in the hand's own frame."""

    def __init__(self, path=None, side="L", length=None, anatomy=True):
        """anatomy=False gives the asset as it was extracted (the hand of the first judged round): its thumb turns
        about a joint in the middle of the ball of the thumb and its digits are slimmer; kept for comparison."""
        d = np.load(find_asset(path))
        self.side = "R" if str(side).upper().startswith("R") else "L"
        self.bones = [str(b) for b in d["bones"]]
        self.ix = {b: i for i, b in enumerate(self.bones)}
        self.parent = d["parent"].astype(int)
        k = 1.0 if length is None else float(length) / float(d["hand_length"])
        self.scale = k
        self.length = float(d["hand_length"]) * k
        self.V = d["V"].astype(float) * k
        self.head = d["head"].astype(float) * k
        self.tail = d["tail"].astype(float) * k
        self.wi = d["wi"].astype(int)
        self.ww = d["ww"].astype(float)
        self.loop_vert = d["loop_vert"].astype(int)
        self.loop_uv = d["loop_uv"].astype(float)
        self.face_len = d["face_len"].astype(int)
        self.source = str(d["source"])
        self.region = self.wi[np.arange(len(self.V)), np.argmax(self.ww, axis=1)].copy()   # the part each vertex belongs to
        self.anatomy = bool(anatomy)
        self._axes()
        if self.anatomy:
            self._reshape()
            self._thumb_base()
            self._axes()
        self._landmarks()

    # ------------------------------------------------------------------ rest geometry
    def _axes(self):
        H, T, ix = self.head, self.tail, self.ix
        Z = np.array([0.0, 0.0, 1.0])
        self.s, self.n, self.d = {}, {}, {}          # per bone: flexion axis, back-of-digit normal, direction
        for f in FINGERS:
            d1 = unit(T[ix[f + ".3"]] - H[ix[f + ".1"]])
            s_palm = unit(np.cross(Z, d1))
            a, b = unit(T[ix[f + ".1"]] - H[ix[f + ".1"]]), unit(T[ix[f + ".3"]] - H[ix[f + ".3"]])
            s_plane = np.cross(a, b)
            if np.linalg.norm(s_plane) > 0.05:       # the finger rests a little curled: use its own plane too
                s_plane = unit(s_plane)
                if np.dot(s_plane, s_palm) < 0:
                    s_plane = -s_plane
                s = unit(s_palm + s_plane) if np.dot(s_plane, s_palm) > 0.9 else s_palm
            else:
                s = s_palm
            for j in (0, 1, 2, 3):
                b = f + ".%d" % j
                dj = unit(T[ix[b]] - H[ix[b]])
                sj = unit(s - dj * np.dot(s, dj))
                self.s[b], self.d[b], self.n[b] = sj, dj, np.cross(dj, sj)
        t = [unit(T[ix["thumb.%d" % j]] - H[ix["thumb.%d" % j]]) for j in (1, 2, 3)]
        s = getattr(self, "_thumb_s", None)          # set once, from the asset's own bones (see `_thumb_base`)
        if s is None:
            s = np.cross(t[0], t[1]) + np.cross(t[1], t[2])
            if np.linalg.norm(s) < 0.02:             # a perfectly straight thumb: fall back to the palm normal
                s = Z
            s = unit(s)
            if np.cross(s, t[1])[1] < 0:             # flexing the thumb carries its tip across the palm (+Y)
                s = -s
            self._thumb_s = s
        for j in (1, 2, 3):
            b = "thumb.%d" % j
            sj = unit(s - t[j - 1] * np.dot(s, t[j - 1]))
            self.s[b], self.d[b], self.n[b] = sj, t[j - 1], np.cross(t[j - 1], sj)
        self.s["hand"], self.d["hand"], self.n["hand"] = np.array([0.0, 1.0, 0.0]), np.array([1.0, 0, 0]), Z
        mid = H[ix["middle.1"]]
        self.spread_sign = {}
        for f in FINGERS:
            side = np.dot(H[ix[f + ".1"]] - mid, self.s[f + ".1"])
            self.spread_sign[f] = -1.0 if (side < 0 or f == "middle") else 1.0
        # anatomical angles of the rest position
        def ang(a, b, s_):
            return float(np.degrees(np.arctan2(np.dot(np.cross(self.d[a], self.d[b]), s_), np.dot(self.d[a], self.d[b]))))
        rest = {"wrist": (0.0, 0.0), "cup": 0.0}
        for f in FINGERS:
            rest[f] = (ang(f + ".0", f + ".1", self.s[f + ".1"]), 0.0,
                       ang(f + ".1", f + ".2", self.s[f + ".2"]), ang(f + ".2", f + ".3", self.s[f + ".3"]))
        rest["thumb"] = (0.0, 0.0, 0.0, ang("thumb.1", "thumb.2", self.s["thumb.2"]),
                         ang("thumb.2", "thumb.3", self.s["thumb.3"]))
        self.rest = rest

    def _reshape(self):
        """Give the digits the breadth a hand has. The asset's fingers narrow from the middle joint to the tip
        like cones and have no knuckles, and its thumb is as slim as its index finger. Each vertex of a digit is
        moved away from (or toward) its bone by a factor that depends on where along the digit it sits; lengths
        and joints stay where they are. The factors are `PROFILE`; `seen.RANGES` holds what they must reach."""
        V, H, T, ix = self.V, self.head, self.tail, self.ix
        for dg in DIGITS:
            us, across, thick = PROFILE["thumb" if dg == "thumb" else "finger"]
            for j in (1, 2, 3):
                b = dg + ".%d" % j
                ids = np.where(self.region == ix[b])[0]
                if not len(ids):
                    continue
                L = np.linalg.norm(T[ix[b]] - H[ix[b]])
                P = V[ids] - H[ix[b]]
                along = P @ self.d[b]
                u = (j - 1) + along / L
                ks, kn = np.interp(u, us, across), np.interp(u, us, thick)
                a, c = P @ self.s[b], P @ self.n[b]
                V[ids] = H[ix[b]] + np.outer(along, self.d[b]) + np.outer(a * ks, self.s[b]) + np.outer(c * kn, self.n[b])

    def radius_of(self, bone):
        """Mean distance of a digit segment's own skin from its bone (rest)."""
        ids = np.where(self.region == bone)[0]
        h, t = self.head[bone], self.tail[bone]
        d = unit(t - h)
        P = self.V[ids] - h
        a = P @ d / np.linalg.norm(t - h)
        m = (a > 0.3) & (a < 0.7)
        return float(np.linalg.norm(P[m] - np.outer(P[m] @ d, d), axis=1).mean())

    def _thumb_base(self):
        """Let the thumb turn where a thumb turns. The asset's thumb pivots in the middle of the ball of the
        thumb, 15 % of the hand's length behind its knuckle, and only a narrow strip of skin goes with it: posed,
        it hinges out of a flat palm like a stick. A real thumb turns at the wrist (the saddle joint on the
        trapezium, a quarter of the hand's length behind the knuckle) and carries the ball of the thumb and the
        web to the index finger with it. So the base bone's head moves to the wrist, and every vertex between
        the thumb's base bone and the bones of the palm gets a share of the base bone that falls off smoothly
        with its distance from that bone against its distance from the palm's bones."""
        V, H, T, ix, L = self.V, self.head, self.tail, self.ix, self.length
        t1 = ix["thumb.1"]
        sgn = 1.0 if H[ix["thumb.2"]][1] > 0 else -1.0                     # the asset's thumb side in Y
        H[t1] = H[ix["hand"]] + np.array([THUMB_BASE[0], sgn * THUMB_BASE[1], THUMB_BASE[2]]) * L
        a, b = H[t1], T[t1]
        def to_segment(P, p, q):
            d = q - p
            u = np.clip((P - p) @ d / (d @ d), 0.0, 1.0)
            return np.linalg.norm(P - (p + np.outer(u, d)), axis=1)
        def smooth(x):
            x = np.clip(x, 0.0, 1.0)
            return x * x * (3.0 - 2.0 * x)
        d1 = to_segment(V, a, b)
        dp = np.min([to_segment(V, H[ix[n]], T[ix[n]]) for n in ("hand", "index.0", "middle.0")], axis=0)
        along = (V - a) @ unit(b - a) / np.linalg.norm(b - a)
        share = smooth((0.64 - d1 / (d1 + dp + 1e-12)) / 0.24) * smooth((along + 0.25) / 0.5)
        share *= smooth((0.21 * L - d1) / (0.06 * L))                      # only the skin round the base bone
        fingers = [ix[f + ".%d" % j] for f in FINGERS for j in (1, 2, 3)]
        share[np.isin(self.region, fingers)] = 0.0
        nb = len(self.bones)
        W = np.zeros((len(V), nb))
        for k in range(self.wi.shape[1]):
            np.add.at(W, (np.arange(len(V)), self.wi[:, k]), self.ww[:, k])
        # the two free segments keep the skin that lies round them; the web, which the asset hangs on the first
        # free segment, goes to the base bone and the palm instead: it then stretches between those two and is
        # not dragged along when the thumb bends at its knuckle or turns about itself
        t2 = ix["thumb.2"]
        off = to_segment(V, H[t2], T[ix["thumb.3"]]) / self.radius_of(t2)
        keep = 1.0 - smooth((off - 1.25) / 0.9)
        W[:, t2] *= keep
        W[:, ix["thumb.3"]] *= keep
        free = W[:, t2] + W[:, ix["thumb.3"]]
        rest = W.copy()
        rest[:, [t1, ix["thumb.2"], ix["thumb.3"]]] = 0.0
        other = rest.sum(axis=1)
        # skin that has only the thumb stays with it; web skin that had no palm bone gets the index metacarpal
        lone = (other <= 1e-6) & (keep < 1.0)
        rest[lone, ix["index.0"]] = 1.0
        other = rest.sum(axis=1)
        scale = np.where(other > 1e-6, (1.0 - free) * (1.0 - share) / np.maximum(other, 1e-6), 0.0)
        Wn = rest * scale[:, None]
        Wn[:, ix["thumb.2"]], Wn[:, ix["thumb.3"]] = W[:, ix["thumb.2"]], W[:, ix["thumb.3"]]
        Wn[:, t1] = (1.0 - free) * np.where(other > 1e-6, share, 1.0)
        order = np.argsort(-Wn, axis=1)[:, :self.wi.shape[1]]
        ww = np.take_along_axis(Wn, order, axis=1)
        self.wi, self.ww = order.astype(int), ww / ww.sum(axis=1, keepdims=True)

    def _landmarks(self):
        """Points of the skin that touch things: one pad per digit, the nail of each digit, the heel of the palm."""
        V, H, T, ix = self.V, self.head, self.tail, self.ix
        dom = self.region
        self.pad, self.nail, self.radius = {}, {}, {}
        for dg in DIGITS:
            b = dg + ".3"
            h, t = H[ix[b]], T[ix[b]]
            L = np.linalg.norm(t - h)
            ids = np.where(dom == ix[b])[0]
            P = V[ids] - h
            along = P @ self.d[b] / L
            up = P @ self.n[b]
            side = P @ self.s[b]
            sel = (along > 0.35) & (along < 0.75) & (np.abs(side) < 0.25 * np.abs(side).max())
            k = ids[sel][np.argmin(up[sel])]
            region = ids[(along > 0.25) & (up < 0.35 * up.max())]      # the pad, the tip and the sides
            self.pad[dg] = dict(bone=ix[b], p=V[k].copy(), out=-self.n[b], vert=int(k), verts=region)
            seln = (along > 0.30) & (along < 0.95) & (up > 0.55 * up.max())
            self.nail[dg] = dict(bone=ix[b], verts=ids[seln], n=self.n[b])
            for j in (1, 2, 3):
                bb = dg + ".%d" % j
                idj = np.where(dom == ix[bb])[0]
                Pj = V[idj] - H[ix[bb]]
                aj = Pj @ self.d[bb] / np.linalg.norm(T[ix[bb]] - H[ix[bb]])
                mid = (aj > 0.3) & (aj < 0.7)
                perp = Pj[mid] - np.outer(Pj[mid] @ self.d[bb], self.d[bb])
                self.radius[bb] = float(np.linalg.norm(perp, axis=1).mean()) if mid.any() else 0.008
        palm = {}
        def lowest(xy, r):
            m = np.linalg.norm(V[:, :2] - xy, axis=1) < r
            ids = np.where(m)[0]
            return ids[np.argmin(V[ids, 2])], float(np.ptp(V[ids, 2])), ids[V[ids, 2] < np.median(V[ids, 2])]
        r = 0.045 * self.length
        for f in FINGERS:
            palm["ball_" + f] = lowest(H[ix[f + ".1"]][:2], r)
        palm["thenar"] = lowest(0.5 * (H[ix["thumb.1"]][:2] + H[ix["thumb.2"]][:2]), r)
        self._thenar_thick = palm["thenar"][1]
        hyp = np.array([0.22 * self.length, 0.5 * (H[ix["ring.1"]][1] + H[ix["little.1"]][1])])
        palm["hypothenar"] = lowest(hyp, r)
        self._palm_thick = lowest(0.5 * (H[ix["middle.0"]][:2] + H[ix["middle.1"]][:2]), r)[1]
        self.palm = {}
        for name, (k, _, region) in palm.items():
            self.palm[name] = dict(bone=int(self.region[k]), p=V[k].copy(), out=np.array([0.0, 0.0, -1.0]),
                                   vert=int(k), verts=region)
        # the two parts of the palm that carry a flat hand: its heel and the balls under the knuckles
        inner = np.isin(dom, [ix["hand"], ix["thumb.1"]] + [ix[f + ".0"] for f in FINGERS] + [ix[f + ".1"] for f in FINGERS])
        def low_part(mask):
            ids = np.where(mask)[0]
            z = V[ids, 2]
            ids = ids[z < z.min() + 0.4 * np.ptp(z)]
            k = ids[np.argmin(V[ids, 2])]
            return dict(bone=int(ix["hand"]), p=V[k].copy(), out=np.array([0.0, 0.0, -1.0]), vert=int(k), verts=ids)
        self.palm["heel"] = low_part(inner & (V[:, 0] > 0.02 * self.length) & (V[:, 0] < 0.30 * self.length))
        xk = np.mean([H[ix[f + ".1"]][0] for f in FINGERS])
        self.palm["balls"] = low_part(inner & (np.abs(V[:, 0] - xk) < 0.09 * self.length)
                                      & (V[:, 1] > H[ix["index.1"]][1] - 0.02 * self.length))

    # ------------------------------------------------------------------ poses
    def full(self, pose=None):
        """The pose with every entry present (rest where missing) and inside the limits."""
        return self.clamp(pose)[0]

    def clamp(self, pose=None):
        pose = dict(pose or {})
        out, notes = {}, []
        def lim(key, vals, limits, rest):
            vals = list(rest) if vals is None else list(vals) + list(rest)[len(vals):]
            res = []
            for i, (v, (lo, hi)) in enumerate(zip(vals, limits)):
                c = min(hi, max(lo, float(v)))
                if abs(c - v) > 1e-9:
                    notes.append("%s[%d] %.1f -> %.1f" % (key, i, v, c))
                res.append(c)
            return tuple(res)
        out["wrist"] = lim("wrist", pose.get("wrist"), LIMITS["wrist"], self.rest["wrist"])
        out["thumb"] = lim("thumb", pose.get("thumb"), LIMITS["thumb"], self.rest["thumb"])
        for f in FINGERS:
            out[f] = lim(f, pose.get(f), LIMITS["finger"], self.rest[f])
        out["cup"] = lim("cup", [pose["cup"]] if "cup" in pose else None, [LIMITS["cup"]], [self.rest["cup"]])[0]
        unknown = set(pose) - set(out)
        if unknown:
            raise KeyError("closeup: unknown pose entries %s" % sorted(unknown))
        return out, notes

    def vector(self, pose=None):
        p = self.full(pose)
        v = list(p["wrist"]) + list(p["thumb"])
        for f in FINGERS:
            v += list(p[f])
        return np.array(v + [p["cup"]])

    def from_vector(self, v):
        v = list(v)
        p = {"wrist": tuple(v[0:2]), "thumb": tuple(v[2:7]), "cup": v[23]}
        for i, f in enumerate(FINGERS):
            p[f] = tuple(v[7 + 4 * i: 11 + 4 * i])
        return p

    def bounds(self):
        lo = [a for a, _ in LIMITS["wrist"]] + [a for a, _ in LIMITS["thumb"]] + [a for a, _ in LIMITS["finger"]] * 4
        hi = [b for _, b in LIMITS["wrist"]] + [b for _, b in LIMITS["thumb"]] + [b for _, b in LIMITS["finger"]] * 4
        return np.array(lo + [LIMITS["cup"][0]]), np.array(hi + [LIMITS["cup"][1]])

    def matrices(self, pose=None, root=None):
        """One 4 x 4 per bone that carries rest positions to posed positions (root: where the forearm stub is)."""
        p = self.full(pose)
        H, ix, r = self.head, self.ix, self.rest
        M = [None] * len(self.bones)
        base = np.eye(4) if root is None else np.asarray(root, dtype=float)
        M[ix["forearm"]] = base
        fl, dv = p["wrist"]
        M[ix["hand"]] = base @ about(H[ix["hand"]], rot(self.n["hand"], dv) @ rot(self.s["hand"], fl))
        Mh = M[ix["hand"]]
        cup = {"index": 0.0, "middle": 0.0, "ring": 0.5, "little": 1.0}
        for f in FINGERS:
            b0, b1, b2, b3 = (f + ".%d" % j for j in range(4))
            m0 = Mh @ about(H[ix[b0]], rot(self.s[b0], p["cup"] * cup[f]))
            mcp, sp, pip, dip = p[f]
            m1 = m0 @ about(H[ix[b1]], rot(self.n[b0], sp * self.spread_sign[f]) @ rot(self.s[b1], mcp - r[f][0]))
            m2 = m1 @ about(H[ix[b2]], rot(self.s[b2], pip - r[f][2]))
            m3 = m2 @ about(H[ix[b3]], rot(self.s[b3], dip - r[f][3]))
            M[ix[b0]], M[ix[b1]], M[ix[b2]], M[ix[b3]] = m0, m1, m2, m3
        cf, ca, ct, mcp, ip = p["thumb"]
        b1, b2, b3 = "thumb.1", "thumb.2", "thumb.3"
        R1 = rot(-self.n[b1], ca) @ rot(self.s[b1], cf)
        if self.anatomy:
            # the base bone swings (across the palm, out of the palm) and the thumb turns about that bone's own
            # axis. The two free segments take the whole turn; the ball of the thumb and the web, which hang on
            # the base bone, take only a part of it: skin does not spin round a bone
            m1 = Mh @ about(H[ix[b1]], R1 @ rot(self.d[b1], ct))
            M[ix[b1]] = Mh @ about(H[ix[b1]], R1 @ rot(self.d[b1], ct * TWIST_SHARE))
        else:
            m1 = Mh @ about(H[ix[b1]], rot(self.d[b1], ct) @ R1)
            M[ix[b1]] = m1
        m2 = m1 @ about(H[ix[b2]], rot(self.s[b2], mcp - r["thumb"][3]))
        m3 = m2 @ about(H[ix[b3]], rot(self.s[b3], ip - r["thumb"][4]))
        M[ix[b2]], M[ix[b3]] = m2, m3
        M = np.array(M)
        if self.side == "R":
            S = np.diag([1.0, -1.0, 1.0, 1.0])
            if root is not None:                 # the mirror applies to the hand, not to where it is put
                Mi = np.array([np.linalg.inv(base) @ m for m in M])
                M = np.array([base @ S @ m @ S for m in Mi])
            else:
                M = np.array([S @ m @ S for m in M])
        return M

    def rest_vertices(self):
        V = self.V.copy()
        if self.side == "R":
            V[:, 1] *= -1.0
        return V

    def skin(self, M, V=None):
        """Posed vertex positions by linear blending of the bone matrices."""
        V = self.rest_vertices() if V is None else V
        Vh = np.concatenate([V, np.ones((len(V), 1))], axis=1)
        out = np.zeros((len(V), 3))
        for k in range(self.wi.shape[1]):
            Mk = M[self.wi[:, k]]
            out += self.ww[:, k:k + 1] * np.einsum("nij,nj->ni", Mk[:, :3, :], Vh)
        return out

    def _mir(self, p):
        p = np.array(p, dtype=float)
        if self.side == "R":
            p[..., 1] *= -1.0
        return p

    def point(self, M, mark):
        """Posed position of a landmark (an entry of `pad` or `palm`)."""
        return M[mark["bone"]][:3, :3] @ self._mir(mark["p"]) + M[mark["bone"]][:3, 3]

    def normal(self, M, mark):
        return M[mark["bone"]][:3, :3] @ self._mir(mark["out"])

    def thumb_open(self, M):
        """Degrees between the thumb's base bone and the index finger's metacarpal in the posed hand."""
        a = M[self.ix["thumb.1"]][:3, :3] @ self._mir(self.d["thumb.1"])
        b = M[self.ix["index.0"]][:3, :3] @ self._mir(self.d["index.0"])
        return float(np.degrees(np.arccos(np.clip(a @ b, -1.0, 1.0))))

    def triangles(self):
        if getattr(self, "_tris", None) is None:
            t, k = [], 0
            for n in self.face_len:
                f = self.loop_vert[k:k + n]
                t += [(f[0], f[i], f[i + 1]) for i in range(1, n - 1)]
                k += n
            self._tris = np.array(t, dtype=int)
        return self._tris

    def patches(self, S, thing):
        """Area (m2) of the skin `S` that lies inside `thing`, which is what the press lays flat on it: per digit
        pad ("thumb", "index", ...), per digit's inner segments, and "palm" for the rest. Faces are clipped where
        the thing's surface crosses them."""
        tris = self.triangles()
        d = thing.sdf(S)
        names = {}
        for dg in DIGITS:
            for j in (1, 2, 3):
                names[self.ix[dg + ".%d" % j]] = dg if j == 3 else dg + " (inner segments)"
        out = {}
        for t in tris[d[tris].min(axis=1) < 0]:
            dt, P = d[t], S[t]
            area = 0.5 * float(np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0])))
            inside = dt < 0
            k = int(inside.sum())
            if k == 3:
                part = 1.0
            else:                                        # the surface cuts the triangle along a straight line
                i = int(np.where(inside)[0][0]) if k == 1 else int(np.where(~inside)[0][0])
                fa, fb = dt[i] / (dt[i] - dt[(i + 1) % 3]), dt[i] / (dt[i] - dt[(i + 2) % 3])
                part = fa * fb if k == 1 else 1.0 - fa * fb
            name = names.get(int(np.bincount(self.region[t]).argmax()), "palm")
            out[name] = out.get(name, 0.0) + area * part
        return out

    def joints(self, M):
        """Posed joint centres {bone: (head, tail)}."""
        out = {}
        for b, i in self.ix.items():
            h, t = self._mir(self.head[i]), self._mir(self.tail[i])
            out[b] = (M[i][:3, :3] @ h + M[i][:3, 3], M[i][:3, :3] @ t + M[i][:3, 3])
        return out

    # ------------------------------------------------------------------ what the self-test measures
    def proportions(self):
        H, T, ix = self.head, self.tail, self.ix
        def seg(b):
            return float(np.linalg.norm(T[ix[b]] - H[ix[b]]))
        def digit(f):
            return seg(f + ".1") + seg(f + ".2") + seg(f + ".3")
        def width(b):
            idj = np.where(self.region == ix[b])[0]
            P = self.V[idj] - H[ix[b]]
            a = P @ self.d[b] / seg(b)
            m = (a > 0.35) & (a < 0.65)
            return float(np.ptp(P[m] @ self.s[b]))
        mid = digit("middle")
        ratios_m = [seg(f + ".2") / seg(f + ".1") for f in FINGERS]
        ratios_d = [seg(f + ".3") / seg(f + ".2") for f in FINGERS]
        pw = float(np.ptp(self.V[(self.V[:, 0] > H[ix["little.1"]][0] - 0.01 * self.scale)
                                 & (self.V[:, 0] < H[ix["index.1"]][0] + 0.002 * self.scale)
                                 & (self.region != ix["thumb.1"]) & (self.region != ix["thumb.2"])
                                 & (self.region != ix["thumb.3"]), 1]))
        return {
            "middle finger / hand length": mid / self.length,
            "index / middle": digit("index") / mid,
            "ring / middle": digit("ring") / mid,
            "little / middle": digit("little") / mid,
            "thumb (two free segments) / index": (seg("thumb.2") + seg("thumb.3")) / digit("index"),
            "thumb width / index width": width("thumb.3") / width("index.3"),
            "palm width / hand length": pw / self.length,
            "middle segment / first segment (fingers, mean)": float(np.mean(ratios_m)),
            "last segment / middle segment (fingers, mean)": float(np.mean(ratios_d)),
            "thumb base thickness / palm thickness": self._thenar_thick / self._palm_thick,
            "web path / straight line (thumb to index knuckle)": self.web(),
        }

    def edges(self):
        e, k = set(), 0
        for n in self.face_len:
            f = self.loop_vert[k:k + n]
            for a, b in zip(f, np.roll(f, -1)):
                e.add((min(a, b), max(a, b)))
            k += n
        return np.array(sorted(e))

    def closed(self):
        """True when the skin is one closed surface: every edge has exactly two faces, in one piece."""
        cnt, k = {}, 0
        for n in self.face_len:
            f = self.loop_vert[k:k + n]
            for a, b in zip(f, np.roll(f, -1)):
                cnt[(min(a, b), max(a, b))] = cnt.get((min(a, b), max(a, b)), 0) + 1
            k += n
        two = all(c == 2 for c in cnt.values())
        par = list(range(len(self.V)))
        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        for a, b in cnt:
            par[find(a)] = find(b)
        return two and len({find(i) for i in range(len(self.V))}) == 1

    def web(self):
        """Length of the shortest path over the skin from the thumb's knuckle to the index knuckle, divided by
        the straight distance. A thumb that joins the hand through a web gives a value near 1; a thumb that is
        stuck on through a slit, or a separate piece, gives a long path or none."""
        import heapq
        V, ix = self.V, self.ix
        a = int(np.argmin(np.linalg.norm(V - 0.5 * (self.tail[ix["thumb.2"]] + self.head[ix["thumb.2"]]), axis=1)))
        b = int(np.argmin(np.linalg.norm(V - self.head[ix["index.1"]] - self.s["index.1"] * -0.008 * self.scale, axis=1)))
        E = self.edges()
        adj = {}
        for u, v in E:
            w = float(np.linalg.norm(V[u] - V[v]))
            adj.setdefault(int(u), []).append((int(v), w))
            adj.setdefault(int(v), []).append((int(u), w))
        dist, pq = {a: 0.0}, [(0.0, a)]
        while pq:
            d0, u = heapq.heappop(pq)
            if u == b:
                break
            if d0 > dist.get(u, 1e9):
                continue
            for v, w in adj.get(u, ()):
                nd = d0 + w
                if nd < dist.get(v, 1e9):
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))
        if b not in dist:
            return float("inf")
        return dist[b] / max(1e-9, float(np.linalg.norm(V[a] - V[b])))

    def nails_up(self, M):
        """Smallest cosine between the nail's outward direction and the back of its fingertip, over the digits."""
        V = self.rest_vertices()
        P = self.skin(M, V)
        worst = 1.0
        k, tris = 0, {}
        for n in self.face_len:
            f = self.loop_vert[k:k + n]
            k += n
            for v in f:
                tris.setdefault(int(v), []).append(f)
        for dg in DIGITS:
            nb = self.normal(M, dict(bone=self.nail[dg]["bone"], out=self.nail[dg]["n"]))
            acc = np.zeros(3)
            for v in self.nail[dg]["verts"]:
                for f in tris.get(int(v), ()):
                    if all(int(x) in set(self.nail[dg]["verts"].tolist()) for x in f):
                        c = np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[0]])
                        acc += c if self.side == "L" else -c
            if np.linalg.norm(acc) > 0:
                worst = min(worst, float(np.dot(unit(acc), unit(nb))))
        return worst


# ---------------------------------------------------------------------- things a hand holds or touches
class Shape:
    """A simple solid in world coordinates with a signed distance (negative inside)."""
    kind = "shape"

    def sdf(self, P):
        raise NotImplementedError

    def moved(self, M):
        raise NotImplementedError


class Cylinder(Shape):
    """A round bar, knob, pen or handle: centre, axis, radius, length."""
    kind = "cylinder"

    def __init__(self, center, axis, radius, length):
        self.c, self.a, self.r, self.h = np.asarray(center, dtype=float), unit(axis), float(radius), 0.5 * float(length)

    def sdf(self, P):
        P = np.atleast_2d(P) - self.c
        z = P @ self.a
        rad = np.linalg.norm(P - np.outer(z, self.a), axis=1) - self.r
        cap = np.abs(z) - self.h
        outside = np.sqrt(np.maximum(rad, 0) ** 2 + np.maximum(cap, 0) ** 2)
        return np.where((rad < 0) & (cap < 0), np.maximum(rad, cap), outside)

    def moved(self, M):
        return Cylinder(M[:3, :3] @ self.c + M[:3, 3], M[:3, :3] @ self.a, self.r, 2 * self.h)


class Sphere(Shape):
    kind = "sphere"

    def __init__(self, center, radius):
        self.c, self.r = np.asarray(center, dtype=float), float(radius)

    def sdf(self, P):
        return np.linalg.norm(np.atleast_2d(P) - self.c, axis=1) - self.r

    def moved(self, M):
        return Sphere(M[:3, :3] @ self.c + M[:3, 3], self.r)


class Plane(Shape):
    """A surface the hand lies or presses on: a point of it and the normal that points at the hand."""
    kind = "plane"

    def __init__(self, point, normal):
        self.c, self.nrm = np.asarray(point, dtype=float), unit(normal)

    def sdf(self, P):
        return (np.atleast_2d(P) - self.c) @ self.nrm

    def moved(self, M):
        return Plane(M[:3, :3] @ self.c + M[:3, 3], M[:3, :3] @ self.nrm)


class Box(Shape):
    kind = "box"

    def __init__(self, center, size, rotation=None):
        self.c, self.half = np.asarray(center, dtype=float), 0.5 * np.asarray(size, dtype=float)
        self.R = np.eye(3) if rotation is None else np.asarray(rotation, dtype=float)

    def sdf(self, P):
        q = np.abs((np.atleast_2d(P) - self.c) @ self.R) - self.half
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(axis=1), 0)

    def moved(self, M):
        return Box(M[:3, :3] @ self.c + M[:3, 3], 2 * self.half, M[:3, :3] @ self.R)


# ---------------------------------------------------------------------- grips and gestures
# name -> (pose to start from, digits whose pads are locked to the object, palm points locked, digits that stay free)
# pose: where the fit starts and what it stays near. pads / palm: skin regions locked onto the thing. settle:
# digits laid on afterwards. soft: parts that should lie on it if they can. sink: how far soft flesh may be
# pressed in beyond the contacts (metres); `build.press` flattens it. axis: how the thing lies in the hand.
GRIPS = {
    # thumb and index pads meet on a small thing: a knob, a key, a bead, a pinch of cloth
    "pinch": dict(pose={"thumb": (20, 14, 62, 8, -8), "index": (48, 0, 41, 0), "middle": (48, 0, 42, 22),
                        "ring": (58, 0, 62, 30), "little": (64, 4, 66, 34), "cup": 6},
                  pads=("thumb", "index"), palm=(), settle=(), sink=0.0003, hold=0.1, axis="along", kinds=("cylinder", "sphere")),
    # the same with the middle finger under the thing: how a pen, a brush or a small tool is held
    "tripod": dict(pose={"thumb": (13, 18, 44, 15, 34), "index": (68, 0, 55, 2), "middle": (52, 0, 68, 34),
                         "ring": (65, 0, 75, 40), "little": (70, 4, 78, 42), "cup": 8},
                   pads=("thumb", "index"), palm=(), settle=("middle",), sink=0.0003, hold=0.1, axis="pen", kinds=("cylinder",)),
    # the whole hand closed round a handle, bar, rail or rope
    "power": dict(pose={"thumb": (29, 9, 41, 19, 42), "index": (70, 0, 84, 48), "middle": (74, 0, 86, 50),
                        "ring": (76, 0, 88, 52), "little": (78, 2, 88, 52), "cup": 12, "wrist": (-18, 8)},
                  pads=("thumb", "index", "middle", "ring", "little"), palm=(), soft=("ball_index", "ball_little"),
                  settle=(), sink=0.001, axis="across", kinds=("cylinder",)),
    # the flat hand on a surface: pressing, wiping, leaning, stroking
    "flat": dict(pose={"thumb": (-22, -15, -5, 2, 0), "index": (2, 6, 3, 2), "middle": (2, 0, 3, 2),
                       "ring": (2, 5, 3, 2), "little": (4, 10, 3, 2), "wrist": (-24, 0)},
                 pads=("index", "middle", "ring", "little"), palm=("heel",), soft=("balls",), settle=("thumb",),
                 sink=0.003, hold=0.2, axis="surface", kinds=("plane",)),
    # the index finger out, the others closed under the thumb; with a target the fingertip touches it
    "point": dict(pose={"thumb": (24, 9, 36, 15, 46), "index": (4, 0, 4, 2), "middle": (80, 0, 96, 60),
                        "ring": (84, 0, 98, 62), "little": (86, 2, 98, 62), "cup": 8},
                  pads=("index",), palm=(), settle=(), sink=0.0003, axis=None,
                  kinds=("plane", "box", "sphere", "cylinder")),
    # the hand at rest, half closed; with a surface the fingertips and the heel of the palm lie on it
    "rest": dict(pose={"thumb": (0, -10, -3, 0, 10), "index": (24, 2, 30, 14), "middle": (28, 0, 34, 16),
                       "ring": (32, 2, 38, 18), "little": (36, 6, 38, 18), "cup": 4, "wrist": (-12, 4)},
                 pads=("index", "middle", "ring", "little"), palm=("heel",), settle=("thumb",),
                 sink=0.0015, hold=0.2, axis="surface", kinds=("plane",)),
}


def _numjac(fun, x, eps):
    f0 = fun(x)
    J = np.zeros((len(f0), len(x)))
    for i in range(len(x)):
        xi = x.copy()
        xi[i] += eps[i]
        J[:, i] = (fun(xi) - f0) / eps[i]
    return f0, J


def solve(fun, x0, lo, hi, eps, iters=40, lam=1e-2):
    """Bounded Levenberg-Marquardt with a numeric Jacobian. Returns x and the last residual vector."""
    x = np.clip(np.asarray(x0, dtype=float), lo, hi)
    f, J = _numjac(fun, x, eps)
    cost = float(f @ f)
    for _ in range(iters):
        A = J.T @ J
        g = J.T @ f
        step = np.linalg.solve(A + lam * (np.diag(np.diag(A)) + 1e-9 * np.eye(len(x))), -g)
        xn = np.clip(x + step, lo, hi)
        fn = fun(xn)
        cn = float(fn @ fn)
        if cn < cost:
            x, lam = xn, max(1e-6, lam * 0.4)
            done = cost - cn < 1e-12
            f, J = _numjac(fun, x, eps)
            cost = cn
            if done:
                break
        else:
            lam *= 6.0
            if lam > 1e6:
                break
    return x, f


class Fit:
    """What `fit` found: the pose, where the forearm stub stands, the contact points and the numbers to check.

    error: the largest distance (metres) of a locked contact from where it has to be: from the surface (less the
    pressing depth), or from its target point when the hand follows something. depth: how far skin is inside
    the object beyond the pressing depth (metres). verts, points: the skin vertex of every contact and where it
    is in the world.
    """

    def __init__(self, hand, pose, root, marks, shape, press, targets=None):
        self.hand, self.pose, self.root, self.marks, self.shape, self.press, self.targets = \
            hand, pose, root, marks, shape, press, targets
        S = hand.skin(hand.matrices(pose, root))
        errs, self.points, self.verts = [], [], []
        for i, (name, ids) in enumerate(marks):
            if targets is not None:
                k = int(ids[0])
                errs.append(float(np.linalg.norm(S[k] - targets[i])))
            else:
                sd = shape.sdf(S[ids])
                k = int(ids[int(np.argmin(sd))])
                errs.append(abs(float(sd.min()) + press))
            self.points.append(S[k])
            self.verts.append(k)
        self.points = np.array(self.points).reshape(-1, 3)
        self.error = max(errs) if errs else 0.0
        self.depth = float(max(0.0, -(shape.sdf(S).min()) - press)) if shape is not None else 0.0
        self.open = hand.thumb_open(hand.matrices(pose, root))
        # the smallest patch of skin a pressing pad lays on the thing, against the least one can see (see `PATCH`)
        self.patch, self.patches = 1.0, {}
        pads = [n for n, _ in marks if n in hand.pad]
        if shape is not None and pads and press > 0:
            self.patches = hand.patches(S, shape)
            self.patch = min(self.patches.get(n, 0.0) for n in pads) / least_patch(shape, press)
        lo, hi = LIMITS["thumb_open"]
        self.limits_ok = not hand.clamp(pose)[1] and lo - 0.5 <= self.open <= hi + 0.5
        self.avoid, self.sink, self.tries = (), 0.0, 1

    def line(self):
        return "contact error %.2f mm, skin inside the object beyond the press %.2f mm (soft flesh may give %.1f), %d contact(s)%s%s%s" % (
            self.error * 1e3, self.depth * 1e3, self.sink * 1e3, len(self.marks),
            ", %d starts" % self.tries if self.tries > 1 else "",
            ", smallest pad patch %.0f mm2 (%.1f x the least to see)" % (
                min(self.patches.get(n, 0.0) for n, _ in self.marks if n in self.hand.pad) * 1e6, self.patch) if self.patches else "",
            ", thumb opened %.0f degrees" % self.open)


def _pack(hand, free):
    """Index list of the pose vector entries that the fit may change."""
    idx = []
    names = ["wrist"] * 2 + ["thumb"] * 5 + [f for f in FINGERS for _ in range(4)] + ["cup"]
    for i, n in enumerate(names):
        if n in free:
            idx.append(i)
    return np.array(idx, dtype=int)


_STIFF = np.array([1.0, 1.0] + [1.0] * 5 + [1.0, 25.0, 1.0, 1.0] * 4 + [1.0])    # spreading is held much harder


def fit(hand, grip, shape=None, root=None, move_root=True, press=PRESS, avoid=(), tries=5, **more):
    """Close a grip on an object: `fit_once`, tried again when the result does not sit (a contact off by more
    than 0.2 mm, or skin in the thing): first from a few turned starts, then from the same turns with the
    holding digits a little more open or closed (the same every time: no chance in it). Each start touches
    lightly first and presses then. Returns the best `Fit`; `Fit.tries` says how many starts it took. All
    arguments as for `fit_once`.
    """
    root = np.eye(4) if root is None else np.asarray(root, dtype=float)
    g = GRIPS[grip] if isinstance(grip, str) else grip
    best = None
    turns = (0.0, 18.0, -18.0, 36.0, -36.0, 54.0, -54.0)[:max(1, tries)]
    single = shape is None or not move_root or "targets" in more
    starts = [(deg, None) for deg in (turns[:1] if single else turns)]
    if not single and "start" not in more:
        rng = np.random.default_rng(7)
        lo, hi = hand.bounds()
        base = hand.vector(g["pose"])
        bend = np.array([0.0, 0.0] + [1.0] * 5 + [1.0, 0.0, 1.0, 1.0] * 4 + [0.0])     # not the wrist, not the spread
        for k in range(2 * len(turns)):
            q = np.clip(base + bend * rng.normal(0.0, 9.0, len(base)), lo, hi)
            starts.append((turns[k % len(turns)], hand.from_vector(q)))
    for k, (deg, pose0) in enumerate(starts):
        r = root @ about(hand._mir(hand.head[hand.ix["hand"]]), rot(np.array([1.0, 0.0, 0.0]), deg))
        kw = dict(more, start=pose0) if pose0 is not None else more
        light = min(press, 0.0005)                         # touch first, then press
        f = fit_once(hand, grip, shape, root=r, move_root=move_root, press=light, avoid=avoid, **kw)
        if press > light and "targets" not in more and shape is not None and f.error < 0.0005:
            f = _press_in(hand, f, press, move_root)
        # a pad that touches with an edge counts like a contact that is off: half a millimetre for no patch at all
        score = f.error + max(0.0, f.depth - f.sink) + (0.0 if f.limits_ok else 0.001) + 0.0005 * max(0.0, 1.0 - f.patch)
        if best is None or score < best[0]:
            best = (score, f)
        if f.error < 0.0002 and f.depth < f.sink + 0.0003 and f.limits_ok and (f.patch >= 1.0 or k + 1 >= len(turns) + 3):
            break
    best[1].tries = k + 1
    return best[1]


def _press_in(hand, f, press, move_root=True):
    """Push the touching skin of a fitted grip further into the thing, to the depth `press`: every contact goes
    straight in along the surface's normal, and the digits and the hand follow as they follow a moving thing."""
    P = f.points
    h = 1e-4
    G = np.stack([(f.shape.sdf(P + h * e) - f.shape.sdf(P - h * e)) / (2 * h) for e in np.eye(3)], axis=1)
    G = G / np.maximum(np.linalg.norm(G, axis=1, keepdims=True), 1e-9)
    tg = P - G * (f.shape.sdf(P) + press)[:, None]
    names = [n for n, _ in f.marks]
    g = dict(pose=f.pose, pads=tuple(n for n in names if n in hand.pad), palm=tuple(n for n in names if n in hand.palm),
             kinds=(), sink=f.sink)
    order = list(g["pads"]) + list(g["palm"])
    pick = [names.index(n) for n in order]
    d = fit_once(hand, g, f.shape, root=f.root, move_root=move_root, press=press, targets=tg[pick],
                 verts=[f.verts[i] for i in pick], start=f.pose, hold=0.01, iters=16, avoid=f.avoid)
    out = Fit(hand, d.pose, d.root, f.marks, f.shape, press)
    out.avoid, out.sink, out.depth = f.avoid, f.sink, max(out.depth, d.depth)
    return out


def fit_once(hand, grip, shape=None, root=None, move_root=True, press=PRESS, targets=None, verts=None, start=None,
             free=None, hold=0.02, iters=40, avoid=()):
    """Close a grip on an object, from one start.

    hand: a `Hand`. grip: a name of `GRIPS` (or a dict of the same form). shape: the object as a `Shape` in world
    coordinates. root: 4 x 4, where the forearm stub stands to begin with (the hand's frame in the world; see
    `stand`). move_root: let the fit also move the whole hand (a few centimetres) so that the contacts land.
    press: how far the touching skin sinks into the surface (metres); `build.press` flattens it there.
    targets and verts: instead of landing anywhere on the surface, hold these skin vertices exactly at these
    world points (this is how a hand follows a moving thing, see `follow`). start: a pose to begin from (the
    frame before). avoid: other shapes near the hand that no skin may enter (the panel a knob sits on, the
    paper under a pen). Returns a `Fit`.
    """
    g = GRIPS[grip] if isinstance(grip, str) else grip
    if shape is not None and isinstance(grip, str) and shape.kind not in g["kinds"]:
        raise ValueError("closeup: the grip %r is not made for a %s (use one of %s)" % (grip, shape.kind, g["kinds"]))
    root = np.eye(4) if root is None else np.asarray(root, dtype=float)
    names = list(g["pads"]) + list(g["palm"])
    soft = [] if targets is not None else ([(p, hand.palm[p]["verts"]) for p in g.get("soft", ())]
                                           + [(d, hand.pad[d]["verts"]) for d in g.get("settle", ())])
    if targets is not None:
        names = names + list(g.get("settle", ()))
        targets = np.asarray(targets, dtype=float).reshape(-1, 3)
        marks = [(n, np.array([v])) for n, v in zip(names, verts)]
    else:
        marks = [(d, hand.pad[d]["verts"]) for d in g["pads"]] + [(p, hand.palm[p]["verts"]) for p in g["palm"]]
    q0 = hand.vector(start if start is not None else g["pose"])
    pref = hand.vector(g["pose"])
    hold = float(g.get("hold", hold))                      # how strongly this grip keeps its named shape
    if shape is None and targets is None:
        return Fit(hand, hand.from_vector(q0), root, [], None, press)
    # every digit may move: the ones that hold, and the others so that they can get out of the way
    free = set(free) if free is not None else (set(DIGITS) | {"wrist"} | ({"cup"} if len(g["pads"]) > 3 else set()))
    idx = _pack(hand, free)
    lo_all, hi_all = hand.bounds()
    for i in (8, 12, 16, 20):                              # fingers close on a thing by bending, not by fanning out
        lo_all[i], hi_all[i] = max(lo_all[i], pref[i] - 8.0), min(hi_all[i], pref[i] + 8.0)
    nq, nr = len(idx), 6 if move_root else 0
    q0 = np.clip(q0, lo_all, hi_all)
    x0 = np.concatenate([q0[idx], np.zeros(nr)])
    span = np.array([0.08, 0.08, 0.08, 0.9, 0.9, 0.9])[:nr]
    lo, hi = np.concatenate([lo_all[idx], -span]), np.concatenate([hi_all[idx], span])
    eps = np.concatenate([np.full(nq, 0.05), np.array([1e-5] * 3 + [1e-4] * 3)[:nr]])
    wrist0 = root[:3, :3] @ hand._mir(hand.head[hand.ix["hand"]]) + root[:3, 3]
    Vh = np.concatenate([hand.rest_vertices(), np.ones((len(hand.V), 1))], axis=1)
    # a digit that is only laid on the thing afterwards lies on it with whatever side comes down first
    pad_n = [hand.pad[n] if (n in hand.pad and not g.get("lie")) else None for n in names]
    open_lo, open_hi = LIMITS["thumb_open"]
    # the hand is first brought to the thing nearly as the named grip has it, then the digits close exactly
    stage = {"contact": 1.0, "soft": 1.0, "hold": 8.0 if targets is None else 0.15, "active": None}
    sink = float(g.get("sink", 0.0001))
    give = np.full(len(hand.V), press + sink)              # how deep each skin vertex may be in the thing
    for _, ids in marks:
        give[ids] = press + 0.0001                         # a contact touches with its deepest point
    for dg in g.get("settle", ()):
        give[hand.pad[dg]["verts"]] = press + 0.0001

    def place(x):
        q = q0.copy()
        q[idx] = x[:nq]
        r = root
        if move_root:                                # turn about the wrist, then shift
            r = rigid(x[nq:nq + 3]) @ about(wrist0, rigid((0, 0, 0), x[nq + 3:nq + 6])[:3, :3]) @ root
        return q, r

    def skin_of(x):
        q, r = place(x)
        M = hand.matrices(hand.from_vector(q), r)
        S = np.zeros((len(Vh), 3))
        for k in range(hand.wi.shape[1]):
            S += hand.ww[:, k:k + 1] * np.einsum("nij,nj->ni", M[hand.wi[:, k]][:, :3, :], Vh)
        return q, M, S

    def lowest(S):
        return [int(ids[int(np.argmin(shape.sdf(S[ids])))]) for _, ids in marks]

    def res(x):
        q, M, S = skin_of(x)
        out = []
        if targets is not None:
            out.append(stage["contact"] * ((S[[int(m[1][0]) for m in marks]] - targets) / 0.0005).ravel())
        else:
            if stage["active"]:
                P = S[stage["active"]]
                out.append(stage["contact"] * (shape.sdf(P) + press) / 0.0005)
            else:
                # while the grip closes, each contact is the blend of the deepest few vertices of its region: a
                # single deepest vertex jumps from one to the next and the closing would jump with it
                P, deep = [], []
                for _, ids in marks:
                    d = shape.sdf(S[ids])
                    w = np.exp(-(d - d.min()) / 0.0004)
                    w /= w.sum()
                    P.append(w @ S[ids])
                    deep.append(d.min() - 0.0004 * np.log(np.exp(-(d - d.min()) / 0.0004).sum()) + 0.0004 * np.log(3.0))
                P = np.array(P)
                out.append(stage["contact"] * (np.array(deep) + press) / 0.0005)
            h = 1e-4
            G = np.stack([(shape.sdf(P + h * e) - shape.sdf(P - h * e)) / (2 * h) for e in np.eye(3)], axis=1)
            N = np.array([hand.normal(M, m) if m is not None else -G[i] for i, m in enumerate(pad_n)])
            out.append(0.3 * (1.0 + np.einsum("ij,ij->i", N, G)))                      # pads face the surface
            if names[0] == "thumb" and len(g["pads"]) > 1 and shape.kind != "plane":
                rest_n = unit(G[1:len(g["pads"])].mean(axis=0))
                out.append(np.array([stage["soft"] * 0.8 * (1.0 + float(np.dot(G[0], rest_n)))]))   # thumb opposes fingers
            for _, ids in soft:                            # parts that should lie on the thing if they can
                out.append(np.array([0.15 * (shape.sdf(S[ids]).min() + press) / 0.0005]))
        if shape is not None:                              # no skin inside the object beyond what flesh gives
            out.append(np.maximum(0.0, -shape.sdf(S) - give) / 0.0003)
        for other in avoid:
            out.append(np.maximum(0.0, -other.sdf(S) - 0.0001) / 0.0003)
        opening = hand.thumb_open(M)                       # the thumb opens as far as its web lets it
        out.append(np.array([max(0.0, opening - (open_hi - 3.0)), max(0.0, open_lo + 3.0 - opening)]) / 1.5)
        out.append(stage["hold"] * hold * _STIFF[idx] * (q[idx] - pref[idx]) / 10.0)     # stay near the named grip
        if move_root:
            out.append(stage["soft"] * hold * 3.0 * x[nq:nq + 3] / 0.01)
            out.append(stage["soft"] * hold * 3.0 * x[nq + 3:] / 0.2)
        return np.concatenate(out)

    x, _ = solve(res, x0, lo, hi, eps, iters=iters)
    stage["contact"], stage["soft"], stage["hold"] = 8.0, 0.15, 0.15       # then sit exactly on the contacts
    if targets is not None:
        x, _ = solve(res, x, lo, hi, eps, iters=iters)
    else:
        for _ in range(8):                                 # fix the touching vertex of each contact, solve, look again
            act = lowest(skin_of(x)[2])
            if act == stage["active"]:
                break
            stage["active"] = act
            x, _ = solve(res, x, lo, hi, eps, iters=iters)
    q, r = place(x)
    pose = hand.from_vector(q)
    if targets is None:
        for dg in g.get("settle", ()):                     # then lay the remaining digits onto the thing
            sub = fit_once(hand, dict(pose=pose, pads=(dg,), palm=(), kinds=(), sink=sink, lie=True), shape, root=r, move_root=False,
                      press=press, free={dg}, hold=0.08, iters=iters, avoid=avoid)
            pose = sub.pose
            marks = marks + [(dg, hand.pad[dg]["verts"])]
    f = Fit(hand, pose, r, marks, shape, press, targets)
    if avoid:
        S = hand.skin(hand.matrices(f.pose, f.root))
        f.depth = max(f.depth, max(float(max(0.0, -o.sdf(S).min())) for o in avoid))
    f.avoid, f.sink = tuple(avoid), sink
    return f


def _frame(u, v):
    """Columns u, v', u x v' with v' the part of v square to u."""
    u = unit(u)
    v = unit(np.asarray(v, dtype=float) - u * np.dot(v, u))
    return np.stack([u, v, np.cross(u, v)], axis=1)


def _square(u, prefer):
    """A direction square to u, as close to `prefer` as possible."""
    u = unit(u)
    for cand in (prefer, (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)):
        v = np.asarray(cand, dtype=float) - u * np.dot(cand, u)
        if np.linalg.norm(v) > 0.2:
            return unit(v)
    return unit(np.cross(u, (1.0, 0.0, 0.0)))


def stand(hand, grip, shape, toward=None, at=None, palm=(0.0, 0.0, -1.0), twist=0.0):
    """A first guess of where the forearm stub stands for a grip on an object (a 4 x 4 for `fit(root=...)`).

    toward: world direction from the object to the elbow (where the arm comes from). at: the world point that
    is gripped or touched (default: the centre of the shape). palm: world direction the palm should face where
    the grip leaves that open (a bar can be taken from above or from below). twist: degrees about the forearm
    added at the end. The fit then moves the hand the last centimetres, so this needs to be right to within a
    few centimetres and some tens of degrees only.
    """
    g = GRIPS[grip] if isinstance(grip, str) else grip
    M = hand.matrices(g["pose"])
    P = np.array([hand.point(M, hand.pad[d]) for d in g["pads"]])
    N = np.array([hand.normal(M, hand.pad[d]) for d in g["pads"]])
    Xh, Zh = np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0])
    toward = unit((-1.0, 0.0, 0.0) if toward is None else toward)
    if at is None and g.get("axis") == "along" and shape.kind == "cylinder":
        at = shape.c + shape.a * (0.5 * shape.h * (1.0 if np.dot(shape.a, toward) >= 0 else -1.0))   # nearer the end that faces the hand
    at = np.asarray(shape.c if at is None else at, dtype=float)
    palm = unit(palm)
    how = g.get("axis")
    if how == "surface":
        n = shape.nrm if shape.kind == "plane" else np.array([0.0, 0.0, 1.0])
        Rw = _frame(n, -toward)                           # columns: normal, fingers' direction, third
        # the palm lies along the surface; the forearm rises from it by the bend the named pose gives the wrist
        Mh = M[hand.ix["hand"]][:3, :3]
        R = Rw @ _frame(Zh, Xh).T @ Mh.T
        nh = Mh @ Zh
        pts = list(P) + [hand.point(M, hand.palm[k]) for k in g["palm"]]
        pts += [hand.point(M, hand.pad[d]) for d in g.get("settle", ()) or g["pads"]]
        low = min(float(np.dot(p, nh)) for p in pts)
        m = P.mean(axis=0)
        c = m + (low - float(np.dot(m, nh))) * nh
    elif len(P) == 1:
        # one fingertip touches: the finger points away from the elbow, the back of the hand away from `palm`
        R = _frame(-toward, -palm) @ _frame(Xh, Zh).T
        c = P[0]
    else:
        c = 0.5 * (P[0] + P[1:].mean(axis=0))
        a = shape.a if shape.kind == "cylinder" else -toward
        if how == "across":                               # a bar across the palm
            ah = np.array([0.0, 1.0, 0.0])
            c = c * 0.35 + 0.65 * 0.5 * (hand.point(M, hand.palm["ball_index"]) + hand.point(M, hand.palm["ball_little"]))
            c = c + np.array([0.0, 0.0, -1.0]) * shape.r * 0.6
        elif how == "pen":                                # the shaft leans back against the thumb side of the index knuckle
            J = hand.joints(M)
            k1 = hand.ix["index.1"]
            rk = hand.radius["index.1"] + getattr(shape, "r", 0.004)
            side = M[k1][:3, :3] @ hand._mir(-hand.s["index.1"] * hand.spread_sign["index"] * -1.0)
            up = M[k1][:3, :3] @ hand._mir(hand.n["index.1"])
            c = P.mean(axis=0)
            ah = unit(J["index.1"][0] + unit(side + 0.6 * up) * rk * 1.15 - c)
        else:                                             # a knob or a small thing: its axis runs with the fingers
            ah = Xh
        best = None
        for sgn in (1.0, -1.0):
            if how == "pen":
                # the upper end of the pen points back to the elbow side
                if sgn * np.dot(a, toward) < 0:
                    continue
            if abs(np.dot(ah, Xh)) > 0.9:                 # axis along the fingers: free turn about it
                Rh = _frame(ah, Zh)
                Rw = _frame(sgn * a, _square(a, -palm))
                if sgn * np.dot(a, -toward) < 0:
                    continue
            else:
                Rh = _frame(ah, -Xh)
                Rw = _frame(sgn * a, _square(a, toward))
            Rc = Rw @ Rh.T
            score = float(np.dot(Rc @ -Zh, palm)) + 2.0 * float(np.dot(Rc @ -Xh, toward))
            if best is None or score > best[0]:
                best = (score, Rc)
        if best is None:
            best = (0.0, _frame(a, _square(a, toward)) @ _frame(ah, -Xh).T)
        R = best[1]
    if twist:
        R = R @ rot(Xh, twist)
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = at - R @ c
    return T


def follow(hand, first, moves, move_root=True, iters=12, avoid=None):
    """Keep a fitted grip on a thing that moves.

    first: the `Fit` of the first frame. moves: one 4 x 4 per later frame, the movement of the object since the
    first frame (world). The contact points ride with the object; the fingers and the whole hand are solved
    again for every frame, starting from the frame before. move_root=False keeps the forearm where it is, so
    that only the fingers and the wrist work (the error then says whether they can). Returns the list of `Fit`
    (the first included) and the largest contact error of all frames in metres.
    """
    fits, worst, prev = [first], first.error, first
    names = [n for n, _ in first.marks]
    pads = tuple(n for n in names if n in hand.pad)
    g = dict(pose=first.pose, pads=pads, palm=tuple(n for n in names if n in hand.palm), kinds=(), sink=first.sink)
    order = list(g["pads"]) + list(g["palm"])
    pick = [names.index(n) for n in order]
    for Mv in moves:
        Mv = np.asarray(Mv, dtype=float)
        tg = ((Mv[:3, :3] @ first.points.T).T + Mv[:3, 3])[pick]
        shp = first.shape.moved(Mv) if first.shape is not None else None
        f = fit_once(hand, g, shp, root=prev.root, move_root=move_root, press=first.press, targets=tg,
                verts=[first.verts[i] for i in pick], start=prev.pose, hold=0.01, iters=iters,
                avoid=first.avoid if avoid is None else avoid)
        fits.append(f)
        worst = max(worst, f.error)
        prev = f
    return fits, worst


# ---------------------------------------------------------------------- self-test
def selftest(path=None, verbose=True):
    """Numbers only. Returns (ok, lines). Besides the rig and the fits it holds the hand and every fitted grip
    against what a viewer sees (`seen.py`): the shape at rest, the nails in the baked skin, how far the thumb
    opens, the patch under each pressing pad. The asset as it was extracted, which judges refused, must fail that."""
    try:
        from . import seen
    except ImportError:
        import seen
    lines, ok = [], True
    def say(good, text):
        nonlocal ok
        ok = ok and bool(good)
        lines.append(("ok   " if good else "FAIL ") + text)
    q = seen.shape(Hand(path))
    for name, (lo, hi, _) in seen.SHAPE.items():
        say((lo is None or q[name] >= lo) and (hi is None or q[name] <= hi), "seen: %s = %.2f (%s to %s; first round %.2f)" % (
            name, q[name], "-" if lo is None else "%g" % lo, "-" if hi is None else "%g" % hi, seen.FIRST_ROUND[name]))
    q = seen.painted(Hand(path))
    for name, (lo, hi, _) in seen.PAINTED.items():
        say((lo is None or q[name] >= lo) and (hi is None or q[name] <= hi), "seen: %s = %.2f (%s to %s; first round %.2f)" % (
            name, q[name], "-" if lo is None else "%g" % lo, "-" if hi is None else "%g" % hi, seen.FIRST_ROUND[name]))
    refused = seen.failures(seen.shape(Hand(path, anatomy=False)), seen.SHAPE)
    say(len(refused) >= 5, "seen: the asset as extracted (the hand judges refused) is outside %d of %d ranges" % (len(refused), len(seen.SHAPE)))
    for side in ("L", "R"):
        h = Hand(path, side=side)
        if side == "L":
            say(h.closed(), "the skin is one closed surface (%d vertices)" % len(h.V))
            pr = h.proportions()
            for k, (lo, hi) in PROPORTIONS.items():
                say(lo <= pr[k] <= hi, "%s = %.3f (human %.2f to %.2f)" % (k, pr[k], lo, hi))
            say(not h.clamp(h.rest)[1], "the rest position is inside the joint limits")
        M0 = h.matrices()
        say(np.abs(h.skin(M0) - h.rest_vertices()).max() < 1e-6, "%s: the rest pose leaves the skin where it is" % side)
        thumb_y = h.joints(M0)["thumb.3"][1][1]
        say((thumb_y < 0) == (side == "L"), "%s: the thumb is on the right side of the hand" % side)
        for name, g in GRIPS.items():
            pose, notes = h.clamp(g["pose"])
            M = h.matrices(pose)
            say(not notes, "%s %s: the grip's pose is inside the joint limits %s" % (side, name, "; ".join(notes)))
            say(h.nails_up(M) > 0.5, "%s %s: every nail faces the back of its fingertip (cos %.2f)" % (side, name, h.nails_up(M)))
        # flexing closes towards the palm, for every digit
        for dg in FINGERS:
            a = h.joints(h.matrices({dg: (0, 0, 0, 0)}))[dg + ".3"][1]
            b = h.joints(h.matrices({dg: (80, 0, 90, 60)}))[dg + ".3"][1]
            say(b[2] < a[2] - 0.02 * h.scale, "%s %s: flexing carries the fingertip to the palm side" % (side, dg))
        cases = [("pinch", Cylinder((0.0, 0.0, 0.0), (0, 0, 1), 0.012, 0.03), (-1, 0, 0)),
                 ("tripod", Cylinder((0.0, 0.0, 0.0), unit((0.3, 0.2, 1)), 0.004, 0.14), (-1, -0.2, 0.3)),
                 ("power", Cylinder((0.0, 0.0, 0.0), (0, 1, 0), 0.016, 0.3), (-1, 0, 0.4)),
                 ("flat", Plane((0.0, 0.0, 0.0), (0, 0, 1)), (-1, 0, 0)),
                 ("point", Plane((0.0, 0.0, 0.0), (0, 0, 1)), (-1, 0, 0.8)),
                 ("rest", Plane((0.0, 0.0, 0.0), (0, 0, 1)), (-1, 0, 0))]
        for name, shape, toward in cases:
            f = fit(h, name, shape, root=stand(h, name, shape, toward))
            say(f.error < 0.0003 and f.depth < f.sink + 0.0005 and f.limits_ok,
                "%s %s on a %s: %s" % (side, name, shape.kind, f.line()))
            bad = seen.failures(seen.posed(h, f), seen.POSED)
            say(not bad, "%s %s as seen: %s" % (side, name, "; ".join(bad) if bad else "the thumb's opening and every pad's patch are inside their ranges"))
        f0 = fit(h, "pinch", cases[0][1], root=stand(h, "pinch", cases[0][1], (-1, 0, 0)))
        moves = [about(np.zeros(3), rot(np.array([0, 0, 1.0]), a)) for a in np.linspace(3, 30, 10)]
        _, worst = follow(h, f0, moves)
        say(worst < 0.0003, "%s pinch following a knob turned by 30 degrees: largest contact error %.2f mm" % (side, worst * 1e3))
    if verbose:
        print("\n".join(lines))
        print("closeup hand self-test: %s" % ("PASS" if ok else "FAIL"))
    return ok, lines


if __name__ == "__main__":
    import sys
    raise SystemExit(0 if selftest(sys.argv[1] if len(sys.argv) > 1 else None)[0] else 1)
