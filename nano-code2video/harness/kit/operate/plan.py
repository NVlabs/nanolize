# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the figure does over time, from targets: which hand holds what from when, how a hand travels from one
hold to the next, how the trunk and the head answer to the seat's accelerations. Only numpy.

    p = Plan(body, rate=D.rate, steps=D.n, t0=D.t0)     # one row per step of the data D; t0: the time of its first row
    p.hold("R", ring, "wrap", clock=3); p.hold("L", ring, "wrap", clock=9)
    p.hold("R", stick, "ball", t=3.2); p.hold("R", ring, "wrap", t=4.4, clock=3)      # leaves at 3.2 s, and again at 4.4 s
    p.accel(D["acc"])                                   # (N, 3) m/s2 in the seat's frame
    m = p.solve()                                       # a Motion: every bone at every step; raises Unreachable with a sentence
                                                        # (a plan posed by hand; one led by data: p.solve(strict=False))

A hold rides with its thing exactly: the hand's frame is the thing's pose times a fixed matrix, so the pads stay
where the grip put them whatever the thing does, and the arm is solved again at every step while the shoulder
moves. A travel follows the path of least jerk between the two (moving) holds, lifts off along the back of the
hand at both ends, opens the fingers as it leaves, shapes them for the next hold on the way and closes them as
it arrives.
"""
import sys

import numpy as np

try:
    from . import body as B
except ImportError:                                     # run as a plain script folder
    import body as B

DEG = B.DEG
LIFT = 0.030                                            # how far a hand lifts off along its back when it leaves or arrives (m)
OPEN_S, CLOSE_S, EARLY_S = 0.10, 0.11, 0.05             # fingers open in 0.10 s as the hand leaves; they close in 0.11 s, starting 0.05 s before it arrives
THROUGH = 0.003                                         # a travel that still passes deeper than this through a thing is refused (m): a glove gives less


def travel_seconds(distance, pace=1.0):
    """How long a hand takes for a distance: 0.41 s for 30 cm at pace 1 (pace 0.6 .. 1.45 spans the 0.25 to
    0.6 s that people take for it)."""
    return float(np.clip(pace * (0.20 + 0.70 * distance), 0.16, 1.5))


def _bump(s):
    """Lift away from the departing pose, peaking at 3/7 with zero endpoint velocity and acceleration."""
    return s ** 3 * (1.0 - s) ** 4 / ((3.0 / 7) ** 3 * (4.0 / 7) ** 4)


def _mix(a, b, w):
    return {k: a[k] + (b[k] - a[k]) * (w[:, None] if np.ndim(w) else w) for k in a}


class Motion:
    """What `Plan.solve` returns. t: seconds of every step. D: per bone the (N, 4, 4) that carries its rest
    position to its place. drive: series that the cloth and the gloves are shaped by (elbow flexion in degrees
    per side, how far each digit is closed 0..1, how hard each hand holds 0..1). arms: the solved arms.
    lines: what was done and measured, to print."""

    def __init__(self, body, rate, n, t0=0.0):
        self.body, self.rate, self.n, self.t0 = body, float(rate), int(n), float(t0)
        self.t = self.t0 + np.arange(n) / float(rate)
        self.D, self.drive, self.arms, self.lines, self.fingers, self.frames = {}, {}, {}, [], {}, {}
        self.worst_excess = 0.0
        self.beyond = []                                 # what a strict solve would have refused, as sentences (see Plan.solve)

    def local(self, rest, parent):
        """Per bone the location (N, 3) and the quaternion (N, 4) to key on a pose bone. rest: {bone: its 4 x 4
        in the armature at rest}; parent: {bone: its parent's name or None}."""
        out = {}
        for b, D in self.D.items():
            if b not in rest:
                continue
            Rb = np.asarray(rest[b], dtype=float)
            M = D @ Rb
            p = parent.get(b)
            base = (self.D[p] @ Rb) if p else np.broadcast_to(Rb, M.shape)
            L = B.inv(base) @ M
            out[b] = (L[..., :3, 3], B.steady(B.quat(L[..., :3, :3])))
        return out

    def hand_frame(self, side):
        """Where the hand's own frame is at every step: (N, 4, 4) in the seat's frame."""
        return self.frames[side]


class Plan:
    def __init__(self, body, rate, seconds=None, steps=None, t0=0.0):
        """rate: steps a second. steps: how many rows the series have (or `seconds`, which gives seconds * rate
        + 1). t0: the time of the first row on the scene's clock (it may be negative: a run-in before frame 1);
        every time a caller gives (`t` of a hold, of an event) is on that clock."""
        self.body, self.rate, self.t0 = body, float(rate), float(t0)
        self.n = int(steps) if steps is not None else int(round(float(seconds) * self.rate)) + 1
        if self.n < 1 or not np.isfinite(self.rate) or self.rate <= 0 or not np.isfinite(self.t0):
            raise ValueError("operate: give a positive rate and step count and a finite first time")
        self.t = self.t0 + np.arange(self.n) / self.rate
        self.holds = {"R": [], "L": []}
        self.lean, self.gaze = None, {}
        self.lines = []
        self._strict, self._late = True, []

    # ---- what a caller says
    def hold(self, side, target, kind="wrap", t=0.0, seconds=None, pace=1.0, beyond="refuse", **where):
        """From `t` seconds on, this hand goes to `target` and holds it (as its first hold it is there from the
        first step, whatever `t` says). kind and `where` as in `Body.grip`. seconds: how long the travel takes (default:
        from the distance, times `pace`). beyond: what happens when the thing moves further than the wrist can
        follow: "refuse" (an error that says when and why), "shuffle" (a rim only: the hand lets go, takes the
        rim again where it has room, and goes on; one hand at a time), "slip" (a rim only: the hand goes with
        it as far as the wrist allows and lets it turn on under the glove), "allow" (go on and report the excess).
        Returns the solved `Grip`."""
        side = "L" if str(side).upper().startswith("L") else "R"
        i = int(np.clip(round((float(t) - self.t0) * self.rate), 0, self.n - 1))
        if pose_steps(target) not in (1, self.n):
            raise ValueError("operate: %s has %d poses and the plan %d steps" % (target.name, pose_steps(target), self.n))
        if not self.holds[side]:
            t, i = self.t0, 0
        elif t < self.t0 - 1e-9 or t > self.t[-1] + 1e-9:
            raise ValueError("operate: hold at %g s outside the plan (%g to %g s)" % (t, self.t0, self.t[-1]))
        g = self.body.grip(side, target, kind, step=i, **where)
        g.home = g.clock if target.shape.kind == "rim" else None
        self.holds[side].append(dict(t=float(t), i=i, grip=g, seconds=seconds, pace=float(pace), beyond=beyond, lift=LIFT,
                                     where=dict(where)))
        self.holds[side].sort(key=lambda h: h["t"])
        self.lines.append("OPERATE grip " + g.line())
        return g

    def events(self, events, targets):
        """Holds from events of the data (`D.events("hand")`): {"t": s, "kind": "hand", "side": "R" | "L" | +1 | -1,
        "to": name of a target, "grip": "wrap" | "ball" | "flat", "clock" | "along": where, "until": s when the
        hand goes back to what it held before}. targets: {name: Target}. Returns how many were taken.
        An event that begins after the plan's last step or ends before its first is left out; a return
        (`until`) after the last step is not made. A hand event that names something that is not among
        `targets` is left out too, and a line says so (other readers may share the events)."""
        took = 0
        other = sorted({str(e.get("to")) for e in events if e.get("kind") == "hand" and e.get("to") not in targets})
        if other:
            self.lines.append("OPERATE events: hand events to %s were left out: not among the targets given (%s)"
                              % (", ".join(other), ", ".join(sorted(map(str, targets)))))
            if "compose_warn" in sys.modules:
                sys.modules["compose_warn"].warn("dropped", self.lines[-1])
        for e in sorted((e for e in events if e.get("kind") == "hand" and e.get("to") in targets), key=lambda e: e["t"]):
            if e["t"] > self.t[-1] + 1e-9 or e.get("until", np.inf) < self.t0 - 1e-9:
                continue
            sd = e.get("side", "R")
            side = ("R" if sd > 0 else "L" if sd < 0 else "") if isinstance(sd, (int, float)) else str(sd).strip().upper()[:1]
            if side not in ("R", "L"):
                raise ValueError('operate: the side of a hand event is "R", "L", +1 or -1 (got %r at %g s)' % (sd, e["t"]))
            where = {k: e[k] for k in ("clock", "along", "roll") if k in e}
            before = next((h for h in reversed(self.holds[side]) if h["t"] <= e["t"]), None)
            self.hold(side, targets[e["to"]], e.get("grip", "wrap"), t=e["t"], pace=e.get("pace", 1.0),
                      beyond=e.get("beyond", "refuse"), **where)
            if "until" in e and e["until"] <= self.t[-1] + 1e-9 and before is not None:
                g = before["grip"]
                back = before.get("where", {"clock": g.home} if g.home is not None else {})
                self.hold(side, g.target, g.kind, t=e["until"], beyond=before["beyond"], **back)
            took += 1
        return took

    def accel(self, accel, harness=None, helmet=None, strength=1.0):
        """The acceleration of the seat, (N, 3) m/s2 in its own frame: the trunk and the head answer to it. harness,
        helmet: as the figure was built (a body no figure was built from: both), unless given."""
        worn = getattr(self.body, "worn", None) or {}
        harness = worn.get("harness", True) if harness is None else harness
        helmet = worn.get("helmet", True) if helmet is None else helmet
        a = np.asarray(accel, dtype=float)
        if a.shape != (self.n, 3):
            raise ValueError("operate: the acceleration has shape %s and the plan %d steps of 3" % (a.shape, self.n))
        self.lean = self.body.respond(a, self.rate, harness, helmet, strength)
        say = lambda k, unit, f: "%s %.1f %s" % (k, f * float(np.abs(self.lean[k]).max()), unit)     # noqa: E731
        self.lines.append("OPERATE answer to the seat: trunk %s, %s, %s; head against the chest %s, %s" % (
            say("pitch", "deg", 1 / DEG), say("roll", "deg", 1 / DEG), say("heave", "mm", 1e3),
            say("head_pitch", "deg", 1 / DEG), say("head_roll", "deg", 1 / DEG)))
        return self.lean

    def look(self, yaw=None, pitch=None):
        """Where the head turns by will: degrees per step (yaw + to the left, pitch + down), followed with a
        short delay. It adds to the answer to the seat."""
        if yaw is not None:
            self.gaze["head_yaw"] = B._spring(np.broadcast_to(np.asarray(yaw, dtype=float), (self.n,)), self.rate, 1.6, 0.8, (-70.0, 70.0)) * DEG
        if pitch is not None:
            self.gaze["head_pitch"] = B._spring(np.broadcast_to(np.asarray(pitch, dtype=float), (self.n,)), self.rate, 1.6, 0.8, (-30.0, 40.0)) * DEG

    # ---- one hand over the whole length
    def _hand(self, side, how=None):
        """The hand's frame (N, 4, 4), every digit's angles (N, 4), how hard it holds (N,) and the travels.
        how: {(side, k): dict(lift=metres, wide=bool)} for travels that leave otherwise than by default (wide:
        the fingers open all the way, and the hand waits until they have before it moves)."""
        hs, n, rate = self.holds[side], self.n, self.rate
        hand = self.body.hand(side)
        if not hs:                                       # a hand nobody gave a hold rests on the thigh
            raise ValueError("operate: the %s hand has no hold; give it one (a rail, the thigh as a Slab)" % side)
        g0 = hs[0]["grip"]
        F = pose_rows(g0.target, n) @ g0.H
        Q = {dg: np.broadcast_to(g0.q[dg], (n, 4)).copy() for dg in B.DIGITS}
        hold = np.ones(n)
        moves = []
        for k in range(1, len(hs)):
            h, ga, gb = hs[k], hs[k - 1]["grip"], hs[k]["grip"]
            i0 = h["i"]
            A, Bf = pose_rows(ga.target, n) @ ga.H, pose_rows(gb.target, n) @ gb.H
            dist = float(np.linalg.norm(Bf[i0, :3, 3] - A[i0, :3, 3]))
            T = float(h["seconds"]) if h["seconds"] else travel_seconds(dist, h["pace"])
            i1 = min(n - 1, i0 + int(np.ceil((T + CLOSE_S - EARLY_S) * rate)))
            if moves and moves[-1]["i1"] > i0:
                why = ("operate: the %s hand is asked to leave for %s at %.2f s while it is still on its way to %s "
                       "(it arrives at %.2f s)" % ("right" if side == "R" else "left", gb.target.name, h["t"],
                                                   ga.target.name, self.t[moves[-1]["i1"]]))
                if self._strict:
                    raise B.Unreachable(why)
                if why not in self._late:
                    self._late.append(why)
                i0 = min(n - 1, moves[-1]["i1"] + 1)     # not strict: it leaves as soon as it has arrived
                h["i"], h["t"] = i0, float(self.t[i0])
            ii = np.arange(i0, n)
            tau = (ii - i0) / rate
            o = (how or {}).get((side, k), {})
            lift, wide = o.get("lift", h["lift"]), bool(o.get("wide", False))
            wait = OPEN_S if wide else 0.03
            s = np.clip((tau - wait) / max(T - wait, 1e-6), 0.0, 1.0)
            e = B.ease(s)
            around = _around(ga, gb)
            if around is not None:                       # along one rim the hand goes round with it, lifted a little off it
                up = B.frame(np.eye(3), np.outer(lift * (4.0 * s * (1.0 - s)) ** 3, B.Z))
                F[ii] = pose_rows(ga.target, n)[ii] @ B.frame(B.rot(B.Z, around * e), np.zeros(3)) @ ga.H @ up
            else:
                pa, pb = A[ii, :3, 3], Bf[ii, :3, 3]
                p = pa + (pb - pa) * e[:, None] + A[ii, :3, 2] * (lift * _bump(s))[:, None] + Bf[ii, :3, 2] * (lift * _bump(1.0 - s))[:, None]
                R = B.quat_matrix(B.slerp(B.steady(B.quat(A[ii, :3, :3])), B.steady(B.quat(Bf[ii, :3, :3])), e))
                F[ii] = B.frame(R, p)
            qa, qao, qbo, qb = ga.q, ga.opened(*([1.0] if wide else [])), gb.opened(*([1.0] if wide else [])), gb.q
            w1 = B.ease(tau / OPEN_S)
            w2 = np.clip((s - 0.10) / 0.55, 0.0, 1.0)
            w2 = w2 * w2 * (3.0 - 2.0 * w2)
            w3 = B.ease((tau - (T - EARLY_S)) / CLOSE_S)
            q = _mix(_mix(_mix(qa, qao, w1), qbo, w2), qb, w3)
            for dg in B.DIGITS:
                Q[dg][ii] = q[dg]
            hold[ii] = np.maximum(1.0 - w1, w3)
            moves.append(dict(side=side, k=k, i0=i0, i1=i1, T=T, dist=dist, a=ga, b=gb, lift=lift, wide=wide))
        return F, Q, hold, moves

    def _flight(self, side, F, Q, mv):
        """The least distance (m) between the hand and the two things, with what is fixed to them (`also`),
        while it travels (negative: inside)."""
        hand, worst = self.body.hand(side), 1e9
        # Visit all travel samples, including short contacts between frames.
        # Bound the temporary array even for a long high-rate move.
        u = np.linspace(0., 1., 65)[None, :, None]
        stop = mv["i1"] + 1
        for start in range(mv["i0"], stop, 128):
            rows = slice(start, min(start + 128, stop))
            q = {dg: Q[dg][rows] for dg in B.DIGITS}
            for g in (mv["a"], mv["b"]):
                for tg in [g.target] + list(getattr(g.target, "also", ())):
                    H = B.inv(pose_rows(tg, self.n)[rows]) @ F[rows]
                    for _, _, a, b, r in hand.segments(q, H):
                        points = a[:, None] + (b - a)[:, None] * u
                        d = tg.shape.sdf(points.reshape(-1, 3))
                        worst = min(worst, float(d.min()) - r + g.press)
        return worst

    def _solve_hand(self, side, chest):
        how = {}
        for turn in range(6):                            # a travel that would pass through a thing lifts off further (twice); if that
            F, Q, hold, moves = self._hand(side, how)    # does not clear it, the fingers open all the way before the hand moves
            low = [(mv, self._flight(side, F, Q, mv)) for mv in moves]
            if turn == 2:
                again = [mv for mv, c in low if c < -0.0005 and not mv["wide"]]
                for mv in again:
                    how[(side, mv["k"])] = dict(wide=True)
            else:
                again = [mv for mv, c in low if c < -0.0005 and mv["lift"] < 0.075]
                for mv in again:
                    how[(side, mv["k"])] = dict(lift=mv["lift"] + 0.02, wide=mv["wide"])
            if not again or turn == 5:
                break
        arm = self.body.arm(side, F[:, :3, 3], F[:, :3, :3], chest, rate=self.rate)
        return F, Q, hold, moves, low, arm

    def _segment(self, side, i):
        """The hold that is in force at step i: its place in the list."""
        k = 0
        for j, h in enumerate(self.holds[side]):
            if h["i"] <= i:
                k = j
        return k

    def _shuffle(self, side, arm, iv, moves, busy):
        """Take the rim again before step iv, where the wrist is at its limit or the rim has carried the hand
        out of the arm's reach: add a hold on the same rim at the clock position from which the hand can ride
        longest. Returns False when the fault is not one a shuffle can mend."""
        k = self._segment(side, iv)
        h = self.holds[side][k]
        g = h["grip"]
        if h["beyond"] != "shuffle" or g.target.shape.kind != "rim" or g.home is None or getattr(g.target, "slips", None) is not None:
            return False
        held = self.holds["L" if side == "R" else "R"]
        if held and getattr(held[self._segment("L" if side == "R" else "R", iv)]["grip"].target, "slips", None) is g.target:
            return False                                 # the rim already slips through the other hand: this one lets it slip too
        start = max([h["i"]] + [mv["i1"] for mv in moves if mv["i1"] <= iv]) + int(0.05 * self.rate)
        for T in (0.30, 0.22):                           # a hand that has no time for its usual way round takes a quicker one
            lead = int(np.ceil((T + 0.16) * self.rate))
            i0 = iv - lead
            for (a, b) in sorted(busy, reverse=True):    # moving earlier can only meet earlier trips
                if i0 <= b and a <= i0 + lead:
                    i0 = a - lead - int(0.04 * self.rate)
            if i0 >= start:
                break
        if i0 < start:
            raise B.Unreachable("operate: the %s hand reaches the limit of its wrist or its arm on %s at %.2f s and has no time to take it "
                                "again before (the other hand is on its way, or it has only just arrived). Turn the thing "
                                "less, or let the hands leave it one after the other."
                                % ("right" if side == "R" else "left", g.target.name, self.t[iv]))
        # the clock position (as the figure sees it when the hand arrives) from which it rides longest
        i1 = min(self.n - 1, i0 + lead)
        end = min(self.n, i1 + int(6.0 * self.rate))
        nxt = self.holds[side][k + 1]["i"] if k + 1 < len(self.holds[side]) else self.n
        end = min(self.n, max(i1 + 2, min(end, nxt)))
        ii = np.arange(i1, end)
        chest = self._chest[ii] if self._chest.ndim == 3 else self._chest
        other = "L" if side == "R" else "R"
        fixed = self.holds[other][self._segment(other, i0)]["grip"]
        best = None
        for d in sorted(range(-90, 91, 15), key=abs):
            c = g.home + d / 30.0
            cand = turned_grip(g, c, i1)
            if fixed.target is g.target and _blocked(g, cand, fixed):
                continue
            Fc = pose_rows(g.target, self.n)[ii] @ cand.H
            a = self.body.arm(side, Fc[:, :3, 3], Fc[:, :3, :3], chest, rate=self.rate)       # solved as the whole will be: the elbow cannot jump
            ride = int(np.argmax(~a.ok)) if (~a.ok).any() else len(ii)
            if best is None or ride > best[0] + int(0.1 * self.rate):
                best = (ride, cand, c)
        if best is None or (best[0] < int(0.2 * self.rate) and best[0] < len(ii)):      # riding to the end of the data is long enough
            raise B.Unreachable("operate: the %s hand finds no place on %s from which it could follow it after %.2f s: it turns "
                                "too fast for a hand that takes it again." % ("right" if side == "R" else "left", g.target.name, self.t[i1]))
        cand = best[1]
        cand.home = g.home
        self.holds[side].append(dict(t=float(self.t[i0]), i=i0, grip=cand, seconds=T, pace=1.0, beyond="shuffle", lift=0.012, automatic=True))
        self.holds[side].sort(key=lambda x: x["t"])
        self.shuffles[side] += 1
        return True

    def _slip(self, side, iv, limit=None, hold=None):
        """Let a rim slip through the hand that cannot follow it at step iv: the hand goes with the rim as far
        as its wrist and its arm allow and stays there while the rim turns on under the glove (a ring is the
        same all the way round, so the pads stay on it), and comes back with it. Returns the sentence that
        says so, or None when the hold is not of a turning rim or the hand cannot hold it there at all."""
        h = hold if hold is not None else self.holds[side][self._segment(side, iv)]
        g = h["grip"]
        real = getattr(g.target, "slips", g.target)
        if real.shape.kind != "rim" or real.pose.ndim != 3:
            return None
        i0 = h["i"]
        rel = B.inv(real.pose[i0]) @ real.pose
        th = np.unwrap(np.arctan2(rel[:, 1, 0], rel[:, 0, 0]))
        th = th - th[i0]                                 # how far the rim has turned since the hand took it
        now = getattr(g.target, "slip_angle", th)        # how far the hand went with it at the last try
        L = 0.85 * abs(float(now[iv])) if limit is None else float(limit)      # limit: the angle the other hand lets it slip from
        if L < 3.0 * DEG:
            return None
        knee = 0.6 * L                                   # up to here the hand holds the rim exactly
        x = np.abs(th)
        phi = np.where(x <= knee, th, np.sign(th) * (knee + (L - knee) * np.tanh((x - knee) / (L - knee))))
        ghost = B.Target(real.name, real.shape, real.pose @ B.frame(B.rot(B.Z, phi - th), np.zeros(3)))
        ghost.slips, ghost.slip_angle, ghost.also = real, phi, list(real.also)
        turn0 = float(real.turn(i0)) if hasattr(real, "turn") else 0.0
        ghost.turn = lambda i: turn0 + float(phi[int(np.clip(i, 0, len(phi) - 1))])
        h.setdefault("slip_of", g)
        h["slip_limit"] = L
        c = B.Grip.__new__(B.Grip)
        c.__dict__.update(h["slip_of"].__dict__)
        c.target = ghost
        h["grip"] = c
        return ("operate: the %s hand cannot follow %s further than %.0f degrees from where it took it at %.2f s: beyond that "
                "the rim slips through the hand, which stays on it where the wrist allows. Hand over hand is not made: show "
                "the hands only while the rim is within what they follow, or lead it less."
                % ("right" if side == "R" else "left", real.name, L / DEG, self.t[i0]))

    # ---- the whole figure
    def solve(self, hands="refuse", strict=True):
        """Solve every step. Raises `Unreachable` with a sentence that says which hand, when and why. hands:
        what happens when the two hands would lie in each other (more than 2 mm deep, at any step, holding or
        on the way): "refuse" (an error that says when), "allow" (go on; the line `OPERATE hands` says it).
        strict=False: nothing the data can cause is refused. A rim that turns further or faster than a hand
        can follow slips through it (see `_slip`); a hand that cannot follow another thing stays on it with
        the wrist past its range (or as near as the arm reaches), a hand asked to leave too early leaves when
        it has arrived, a travel through a thing and two hands in each other stay as they are; every one of
        them is a line `OPERATE BEYOND ...` and a sentence in `motion.beyond`. For the modules of a scene,
        whose data may change after they were written: a figure that is a little wrong can be seen and
        repaired, a build that raises loses the figure."""
        body, n = self.body, self.n
        self._strict, self._late = bool(strict), []
        beyond, excused = [], {sd: np.zeros(n, dtype=bool) for sd in B.SIDES}
        lean = dict(self.lean or {})
        for k, v in self.gaze.items():
            lean[k] = lean.get(k, 0.0) + v
        trunk = body.trunk(lean)
        self._chest = trunk["chest"]
        m = Motion(body, self.rate, n, self.t0)
        # Recompute generated holds on each solve. Replacing the lists keeps
        # the handoff from the previous solve independent of later plan edits.
        self.holds = {sd: [h for h in hs if not h.get("automatic")] for sd, hs in self.holds.items()}
        for hs in self.holds.values():
            for h in hs:
                if "slip_of" in h:                       # what an earlier solve let slip is held again as it was asked
                    h["grip"] = h.pop("slip_of")
                h.pop("slip_limit", None)
        slipped = {}
        m.lines = list(self.lines)
        for b, D in trunk.items():
            m.D[b] = np.broadcast_to(D, (n, 4, 4))
        self.shuffles = {"R": 0, "L": 0}
        solved = {}

        def fault(side):
            """The first step at which this hand's arm is beyond what its hold allows (n when there is none)."""
            arm = solved[side][5]
            bad = arm.miss > 1e-9
            hs = self.holds[side]
            over = np.where(flying(side), 15.0, B.SLACK)   # in the air the wrist may pass its limit for a moment
            for k, h in enumerate(hs):
                if h["beyond"] != "allow":
                    j = hs[k + 1]["i"] if k + 1 < len(hs) else n
                    bad[h["i"]:j] |= arm.excess[h["i"]:j] > over[h["i"]:j]
            bad &= ~excused[side]
            return int(np.argmax(bad)) if bad.any() else n

        def flying(side):
            air = np.zeros(n, dtype=bool)
            for mv in solved[side][3]:
                air[mv["i0"]:mv["i1"] + 1] = True
            return air

        for _ in range(400):
            for side in B.SIDES:
                if side not in solved:
                    solved[side] = self._solve_hand(side, self._chest)
            first = {sd: fault(sd) for sd in B.SIDES}
            side = min(first, key=first.get)
            if first[side] == n:
                break
            arm, other = solved[side][5], "L" if side == "R" else "R"
            try:
                why = None
                if not self._shuffle(side, arm, first[side], solved[side][3], [(mv["i0"], mv["i1"]) for mv in solved[other][3]]):
                    why = body.why(arm, first[side], self.t[first[side]])
            except B.Unreachable as e:
                why = str(e)
            if why is not None:
                hs, k = self.holds[side], self._segment(side, first[side])
                asked = hs[k]["beyond"] == "slip"
                say = self._slip(side, first[side]) if (asked or not strict) and not flying(side)[first[side]] else None
                if say is not None:                      # a rim: it slips through the hand from where the wrist ends
                    slipped[id(hs[k])] = (say, asked)
                    del solved[side]
                    # Every other hold on the same rim, of either hand, lets it slip from the same angle. One hand
                    # can follow a rim much further one way than the other can (its arm stretches across the rim),
                    # and a hand that comes back to the rim takes it anew: left to itself it rides round with the
                    # rim into the hand that stays.
                    rim_, lim = hs[k]["grip"].target.slips, hs[k]["slip_limit"]
                    for sd in B.SIDES:
                        for o in self.holds[sd]:
                            to = o["grip"].target
                            if o is not hs[k] and getattr(to, "slips", to) is rim_ and o.get("slip_limit", np.inf) > lim + 1e-9:
                                also = self._slip(sd, first[side], limit=lim, hold=o)
                                if also is not None:
                                    slipped[id(o)] = (also, o["beyond"] == "slip")
                                    solved.pop(sd, None)
                    continue
                if strict:
                    raise B.Unreachable(why)
                excused[side][first[side]:(hs[k + 1]["i"] if k + 1 < len(hs) else n)] = True     # to the end of this hold
                beyond.append(why)
                continue
            del solved[side]
        else:
            why = "operate: the hands did not settle after 400 shuffles; the thing turns more than this plan can follow"
            if strict:
                raise B.Unreachable(why)
            beyond.append(why)
            for side in B.SIDES:
                if side not in solved:
                    solved[side] = self._solve_hand(side, self._chest)
        bind = body.bind()
        for side in B.SIDES:
            F, Q, hold, moves, low, arm = solved[side]
            hand, rest = body.hand(side), bind["arms"][side]
            m.arms[side], m.frames[side], m.fingers[side] = arm, F, Q
            SC, S = arm.collar
            v0 = B.unit(B.at(self._chest, body.J["shoulder." + side]) - SC)
            v1 = B.unit(S - SC)
            ax = np.cross(v0, v1)
            sn = np.linalg.norm(ax, axis=-1)
            Rmin = B.rot(np.where(sn[..., None] > 1e-12, ax / np.maximum(sn[..., None], 1e-12), B.X), np.arctan2(sn, np.sum(v0 * v1, axis=-1)))
            m.D["clavicle." + side] = B.about(SC, Rmin) @ self._chest
            for b in ("upper_arm", "forearm", "wrist", "hand"):
                m.D["%s.%s" % (b, side)] = arm.frames[b] @ B.inv(rest.frames[b][0])
            Hr = rest.frames["hand"][0] @ hand.mirror
            for dg in B.DIGITS:
                G, G0 = hand.chain(dg, Q[dg]), hand.chain(dg, bind["hands"][side][dg])
                for j in range(3):
                    m.D["%s.%d.%s" % (dg, j + 1, side)] = F @ hand.mirror @ G[j] @ B.inv(G0[j]) @ B.inv(Hr)
            m.drive["elbow." + side] = arm.elbow
            m.drive["hold." + side] = hold
            for dg in B.DIGITS:
                lim = np.array(B.LIMITS["thumb" if dg == "thumb" else "finger"])[1:, 1] * DEG
                m.drive["%s.%s" % (dg, side)] = np.clip(np.mean(Q[dg][:, 1:] / lim, axis=1), 0.0, 1.0)
            m.worst_excess = max(m.worst_excess, float(arm.excess[~flying(side)].max(initial=0.0)))
            who = "right" if side == "R" else "left"
            for mv, c in low:
                path = F[mv["i0"]:mv["i1"] + 1, :3, 3]
                peak = np.linalg.norm(np.diff(path, axis=0), axis=1).max(initial=0.) * self.rate
                m.lines.append("OPERATE travel %s hand, %s to %s at %.2f s: %.0f cm in %.2f s, fastest %.1f m/s, nearest to the "
                               "things on the way %.1f mm%s%s" % (who, mv["a"].target.name, mv["b"].target.name, self.t[mv["i0"]],
                                                                  mv["dist"] * 100, mv["T"], peak, c * 1e3,
                                                                  ", the fingers opened all the way first" if mv["wide"] else "",
                                                                  " (INSIDE)" if c < -0.0005 else ""))
                if c < -THROUGH:
                    why = ("operate: the %s hand passes %.0f mm deep through %s or %s on its way at %.2f s, also with the fingers "
                           "opened all the way and lifted off %.0f mm. Take hold of one of them elsewhere (`along=`, `roll=`, "
                           "`clock=`) or from another side." % (who, -c * 1e3, mv["a"].target.name, mv["b"].target.name,
                                                               self.t[mv["i0"]], mv["lift"] * 1e3))
                    if strict:
                        raise B.Unreachable(why)
                    beyond.append(why)
            if self.shuffles[side]:
                m.lines.append("OPERATE shuffle %s hand: took its rim again %d times" % (who, self.shuffles[side]))
            m.lines.append("OPERATE arm %s: elbow %.0f to %.0f deg, wrist bend %.0f to %.0f (range %.0f to %.0f), sideways %.0f to %.0f "
                           "(%.0f to %.0f), forearm turn %.0f to %.0f (%.0f to %.0f), reach at most %.0f %% of the arm%s"
                           % (who, arm.elbow.min(), arm.elbow.max(), arm.flex.min(), arm.flex.max(), *B.LIMITS["wrist flex"],
                              arm.dev.min(), arm.dev.max(), *B.LIMITS["wrist side"], arm.turn.min(), arm.turn.max(),
                              *B.LIMITS["forearm turn"], 100 * arm.reach.max(),
                              ", BEYOND its range by %.0f deg" % arm.excess.max() if arm.excess.max() > 0 else ""))
        m.holds = {sd: [h.copy() for h in hs] for sd, hs in self.holds.items()}
        m.apart, i = _apart(body, solved["R"][0], solved["R"][1], solved["L"][0], solved["L"][1])
        if m.apart is not None:
            deep = m.apart < -HANDS_IN
            m.lines.append("OPERATE hands: nearest to each other %.1f mm, at %.2f s%s" % (m.apart * 1e3, self.t[i], " (ONE IS IN THE OTHER)" if deep else ""))
            if deep and hands != "allow":
                why = ("operate: at %.2f s the two hands would lie in each other, %.0f mm deep: give one of them another "
                       "place on what it holds or let it go there later (solve(hands=\"allow\") goes on and reports it)."
                       % (self.t[i], -m.apart * 1e3))
                if strict:
                    raise B.Unreachable(why)
                beyond.append(why)
        for say, asked in slipped.values():
            if asked:
                m.lines.append("OPERATE slip " + say.replace("operate: ", "", 1))
            else:
                beyond.append(say)
        m.beyond = self._late + beyond
        m.lines += ["OPERATE BEYOND " + w.replace("operate: ", "", 1) for w in m.beyond]
        if "compose_warn" in sys.modules:
            warn = sys.modules["compose_warn"].warn
            for why in m.beyond:
                warn("operate_beyond", why)
            for why, asked in slipped.values():
                if asked:
                    warn("operate_slip", why)
            if hands == "allow" and m.apart is not None and deep:
                warn("operate_beyond", "The hands cross at %.2f s." % self.t[i], amount=-m.apart * 1000, unit="mm")
        return m


def pose_steps(target):
    return 1 if target.pose.ndim == 2 else len(target.pose)


def pose_rows(target, n):
    """The poses of a thing as (n, 4, 4), also when it does not move."""
    return np.broadcast_to(target.pose, (n, 4, 4))


def turned_grip(g, clock, step):
    """The same hold of a rim at another clock position (as the figure sees it at `step`): the rim is the
    same all the way round, so the hand is carried about the rim's axis and nothing is solved again."""
    turn = float(getattr(g.target, "turn", lambda i: 0.0)(step))
    was = np.arctan2(g.site_p[1], g.site_p[0])
    want = (3.0 - float(clock)) * 30.0 * DEG - turn
    c = B.Grip.__new__(B.Grip)
    c.__dict__.update(g.__dict__)
    R = B.rot(B.Z, want - was)
    c.H, c.site_p, c.clock = B.frame(R, np.zeros(3)) @ g.H, R @ g.site_p, float(clock)
    return c


HANDS_IN = 0.002                                         # how deep the round bars of two hands may lie in each other (m): the gloves give that much


def _apart(body, FR, QR, FL, QL, reach=0.34, chunk=256):
    """The least distance (m) between the skins of the two hands over all steps, and the step where it is
    (negative: one is in the other); (None, -1) when the wrists are never within `reach` of each other. Every
    round bar of one hand, at 9 places along it, against the axis of every bar of the other, and the other
    way round."""
    near = np.where(np.linalg.norm(FR[:, :3, 3] - FL[:, :3, 3], axis=1) < reach)[0]
    best, where = None, -1
    u = np.linspace(0.0, 1.0, 9)[None, None, :, None]
    for k in range(0, len(near), chunk):
        rows = near[k:k + chunk]
        sides = []
        for sd, F, Q in (("R", FR, QR), ("L", FL, QL)):
            segs = body.hand(sd).segments({dg: Q[dg][rows] for dg in B.DIGITS}, F[rows])
            a = np.stack([np.broadcast_to(x[2], (len(rows), 3)) for x in segs], axis=1)
            b = np.stack([np.broadcast_to(x[3], (len(rows), 3)) for x in segs], axis=1)
            sides.append((a, b, np.array([x[4] for x in segs])))
        for (a, b, r), (c, d, q) in (sides, sides[::-1]):
            P = (a[:, :, None, :] + (b - a)[:, :, None, :] * u)[:, :, :, None, :]          # (rows, bars, 9, 1, 3)
            cd = (d - c)[:, None, None, :, :]
            t = np.clip(np.sum((P - c[:, None, None, :, :]) * cd, axis=-1) / np.maximum(np.sum(cd * cd, axis=-1), 1e-12), 0.0, 1.0)
            dist = np.linalg.norm(P - c[:, None, None, :, :] - t[..., None] * cd, axis=-1) - r[None, :, None, None] - q[None, None, None, :]
            least = dist.min(axis=(1, 2, 3))
            j = int(np.argmin(least))
            if best is None or least[j] < best:
                best, where = float(least[j]), int(rows[j])
    return best, where


def _blocked(start, end, fixed):
    """A regrip must not cross the stationary hand or land on its fingers.
    Both grips ride the same rim, so check the closed hands once in its frame."""
    sweep = _around(start, end)
    angle = lambda g: np.arctan2(g.site_p[1], g.site_p[0])
    offset = (angle(fixed) - angle(start) + np.pi) % (2 * np.pi) - np.pi
    if min(0., sweep) <= offset <= max(0., sweep):
        return True
    parts = fixed.hand.segments(fixed.q, fixed.H)
    a = np.array([s[2] for s in parts])
    ab = np.array([s[3] for s in parts]) - a
    length2 = np.maximum(np.sum(ab * ab, axis=1), 1e-12)
    radii = np.array([s[4] for s in parts])
    u = np.linspace(0., 1., 33)[:, None]
    for _, _, x, y, r in end.hand.segments(end.q, end.H):
        ap = (x + (y - x) * u)[:, None, :] - a
        t = np.clip(np.sum(ap * ab, axis=2) / length2, 0., 1.)
        delta = ap - t[:, :, None] * ab
        if np.any(np.sum(delta * delta, axis=2) < (r + radii) ** 2):
            return True
    return False


def _around(ga, gb):
    """The angle (radians) by which the second hold lies round the same rim from the first, or None when the
    two are not the same hold of one rim at two clock positions."""
    if ga.target is not gb.target or ga.target.shape.kind != "rim" or ga.kind != gb.kind:
        return None
    d = np.arctan2(gb.site_p[1], gb.site_p[0]) - np.arctan2(ga.site_p[1], ga.site_p[0])
    d = (d + np.pi) % (2.0 * np.pi) - np.pi
    same = np.abs(B.frame(B.rot(B.Z, d), np.zeros(3)) @ ga.H - gb.H).max() < 1e-6
    return float(d) if same else None
