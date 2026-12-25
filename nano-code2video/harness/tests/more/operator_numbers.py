# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/operate without Blender: the body's measures, the arm that reaches, the hands that hold, the answer to
accelerations, the travel between two holds, the shuffle of a rim.

1. Measures: every share of the table gives a human figure; a seed changes it inside the spread, the mean does not move.
2. Reach: every target inside the arm's range is reached within a millimetre (measured on the bones the solver
   returns, not on its own wrist), with the elbow outside the trunk; a target outside is refused with a sentence
   that says how far it is and how far the arm goes.
3. Grip: on a rim, a bar, a rope, a ball and a flat handle the pads lie on the thing (gap under 0.05 mm) and no
   part of the hand is in it beyond the press (under 0.05 mm); in mittens the four fingers lie side by side.
4. A rim turned through its range: the hand's frame stays on the rim to a hundredth of a millimetre while the
   shoulder moves; past the wrist's range the plan refuses with a sentence, shuffles or goes on, as asked.
5. Travel: a hand that leaves the rim for a lever follows the path of least jerk (peak 1.875 times the mean
   speed), in 0.25 to 0.6 s for 30 cm, opens before it arrives and is closed when it has arrived.
6. Answer to accelerations: frequency, damping and limits as stated in RESPONSE.
"""
import sys
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / "kit"))
import operate                                      # noqa: E402
from operate import body as B, plan as P            # noqa: E402

DEG = B.DEG

# ---- 1. measures
b0 = operate.Body()
assert abs(b0.m["sitting height"] / b0.stature - 0.52) < 1e-9
for name, (share, sd, group) in B.MEASURES.items():
    assert 0.02 < share < 0.6 and 0.01 <= sd <= 0.07, name
ratio = b0.m["forearm"] / b0.m["upper arm"]
assert 0.78 < ratio < 0.88 and 0.17 < b0.m["hand length"] < 0.21, (ratio, b0.m["hand length"])
assert b0.J["shoulder.R"][0] > 0.15 and abs(b0.J["shoulder.R"][0] + b0.J["shoulder.L"][0]) < 1e-12
assert b0.J["crown"][2] > b0.J["skull"][2] > b0.J["neck"][2] > b0.J["shoulder.R"][2] > b0.J["chest"][2] > b0.J["lumbar"][2]
people = [operate.Body(seed=s, build=bd) for s in range(8) for bd in (-1, 1)]
arms = np.array([p.m["upper arm"] for p in people])
assert arms.std() / arms.mean() > 0.008 and abs(arms.mean() / b0.m["upper arm"] - 1) < 0.03, (arms.std(), arms.mean())
assert operate.Body(build=1).m["chest breadth"] > 1.07 * operate.Body(build=0).m["chest breadth"] / 1.0 * 0.99
try:
    operate.Body(stature=2.4)
    raise SystemExit("a stature of 2.4 m must be refused")
except ValueError:
    pass
h = b0.hand("R")
mid = h.joint["middle"][0] + h.len["middle"].sum()
assert abs(mid - h.length) < 1e-9, "the middle finger ends where the hand does"
for f, lo, hi in (("index", 0.84, 0.97), ("ring", 0.88, 1.0), ("little", 0.62, 0.82)):
    assert lo < h.len[f].sum() / h.len["middle"].sum() < hi, f
assert 0.66 < h.len["thumb"][1:].sum() / h.len["index"].sum() < 0.92
print("measures: %d shares; arm %.3f + %.3f m, hand %.3f m; 16 people differ by %.1f %% in the upper arm"
      % (len(B.MEASURES), b0.L1, b0.L2, h.length, 100 * arms.std() / arms.mean()))

# ---- 2. reach
rng = np.random.default_rng(5)
worst, tried, far_s = 0.0, 0, []
for side, sg in (("R", 1.0), ("L", -1.0)):
    S = b0.J["shoulder." + side]
    for _ in range(400):
        d = B.unit(rng.standard_normal(3) + np.array([sg * 0.2, 1.4, -0.2]))
        dist = rng.uniform(0.31, 1.0) * (b0.L1 + b0.L2)          # from the folded arm to the arm nearly straight
        w = S + d * dist
        if d[1] < 0.15:
            continue
        tried += 1
        a = b0.reach(side, w)
        # measured on the chain of bones: the forearm's far end and the hand's own origin are both at the wrist
        E = a.frames["forearm"][0][:3, 3]
        f = a.frames["forearm"][0][:3, 0]
        worst = max(worst, float(np.linalg.norm(E + f * b0.L2 - w)), float(np.linalg.norm(a.frames["hand"][0][:3, 3] - w)),
                    abs(float(np.linalg.norm(a.E[0] - a.S[0])) - b0.L1))
        assert B.LIMITS["elbow"][0] - 1e-6 <= a.elbow[0] <= B.LIMITS["elbow"][1] + 1e-6, a.elbow
        far_s.append(a.reach[0])
assert tried > 500 and worst < 1e-3, (tried, worst)
assert worst < 1e-9, "the two-bone solution is exact: %g" % worst
print("reach: %d targets from %.0f to %.0f %% of the arm's length, largest miss %.2e m" % (tried, 100 * min(far_s), 100 * max(far_s), worst))
for w, word in (((0.25, 1.05, 0.55), "cannot reach"), ((0.19, 0.10, 0.52), "nearer than the folded arm")):
    try:
        b0.reach("R", w)
        raise SystemExit("a wrist at %s must be refused" % (w,))
    except operate.Unreachable as e:
        msg = str(e)
        assert word in msg and "right hand" in msg and " m" in msg and msg.endswith("."), msg
print("reach: refused beyond the arm:", msg[:110])
# the shoulder comes forward on a long reach and not on a short one; the elbow hangs out, not in the trunk
near, long_ = b0.reach("R", (0.2, 0.40, 0.45)), b0.reach("R", (0.2, 0.62, 0.50))
assert np.linalg.norm(near.S[0] - b0.J["shoulder.R"]) < 0.004 and 0.02 < long_.S[0][1] - b0.J["shoulder.R"][1] < 0.06
assert near.E[0][0] > b0.J["shoulder.R"][0] - 0.06 and near.E[0][2] < near.S[0][2], near.E
assert abs(np.linalg.norm(long_.S[0] - b0.J["collar.R"]) - np.linalg.norm(b0.J["shoulder.R"] - b0.J["collar.R"])) < 1e-9
print("reach: shoulder forward %.0f mm on a long reach, %.1f mm on a short one; elbow swung out %.0f and %.0f deg"
      % (1e3 * (long_.S[0][1] - b0.J["shoulder.R"][1]), 1e3 * np.linalg.norm(near.S[0] - b0.J["shoulder.R"]), near.swivel[0], long_.swivel[0]))

# ---- 3. grips
C, AX = np.array([0.0, 0.50, 0.42]), B.unit([0.0, -1.0, 0.35])
ring0 = operate.rim("rim", C, AX, 0.175, 0.016)
things = [("wrap", ring0, dict(clock=3)), ("wrap", ring0, dict(clock=2)),
          ("wrap", operate.Target("bar", operate.Bar(0.014, 0.5), operate.mount((0.25, 0.45, 0.40), (1, 0, 0))), {}),
          ("wrap", operate.Target("rope", operate.Bar(0.007, 0.6), operate.mount((0.22, 0.42, 0.45), (0, 0, 1))), {}),
          ("ball", operate.lever("lever", (0.30, 0.40, 0.05), (0.0, 0.1, 1.0), 0.27, knob=0.024), {}),
          ("flat", operate.Target("handle", operate.Slab(0.030, 0.012, 0.14), operate.mount((0.24, 0.46, 0.36), (1, 0, 0))), {})]
for kind, thing, where in things:
    for side in ("R", "L") if thing is ring0 else ("R",):
        if thing is ring0 and side == "L":
            where = dict(clock=12 - where["clock"])
        g = operate.grip(b0.hand(side), thing, kind, **where)
        assert g.gap < 5e-5 and g.inside < 5e-5, g.line()
        assert g.thumb_gap < 0.003, "the thumb belongs on the thing, or against a finger within 3 mm of it: " + g.line()
        for dg in B.FINGERS:                              # the pad of every finger presses on the thing
            assert abs(g.clear[(dg, 2)] + g.press) < 5e-5, (g.line(), dg, g.clear[(dg, 2)])
        lim = np.array(B.LIMITS["finger"]) * DEG
        assert all((g.q[f] >= lim[:, 0] - 1e-9).all() and (g.q[f] <= lim[:, 1] + 1e-9).all() for f in B.FINGERS)
        a = b0.arm(side, (thing.first() @ g.H)[None, :3, 3], (thing.first() @ g.H)[None, :3, :3])
        assert a.ok[0], (g.line(), b0.why(a))
        print("grip:", g.line(), "| knuckle %.0f, middle %.0f, end joint %.0f deg (index)" % tuple(g.q["index"][1:] / DEG))
        if thing is ring0 and where["clock"] in (3, 9):   # on a rim at the sides the thumbs are up
            assert (thing.first() @ g.H)[2, 1] * (1 if side == "R" else -1) > 0.5, "thumb side should face up"


def dense_inside(g, thing):
    """How deep the hand's bars lie in the thing beyond the press, measured at 2001 places along each (the solver
    closes the joints on 65)."""
    u = np.linspace(0.0, 1.0, 2001)[:, None]
    return max(0.0, -min(float(thing.shape.sdf(x + (y - x) * u).min()) - r for _, _, x, y, r in g.hand.segments(g.q, g.H)) - g.press)


# the sizes the card names: on each the pads lie on the thing and no bar of the hand is in it between the solver's samples
sizes = ([("wrap", operate.Target("tube", operate.Bar(r, 0.5), operate.mount((0.25, 0.45, 0.40), (1, 0, 0)))) for r in (0.008, 0.012, 0.016, 0.020, 0.024, 0.030)]
         + [("wrap", operate.rim("rim", C, AX, 0.175, r)) for r in (0.012, 0.020)]
         + [("ball", operate.Target("knob", operate.Ball(r), operate.mount((0.30, 0.40, 0.30), (0, 0, 1)))) for r in (0.025, 0.035, 0.045)]
         + [("flat", operate.Target("handle", operate.Slab(w, 0.012, 0.14), operate.mount((0.24, 0.46, 0.36), (1, 0, 0)))) for w in (0.030, 0.040, 0.050)])
deepest = 0.0
for kind, thing in sizes:
    g = operate.grip(b0.hand("R"), thing, kind)
    deep = dense_inside(g, thing)
    assert g.gap < 5e-5 and g.inside < 5e-5 and deep < 1e-4, (g.line(), deep)
    deepest = max(deepest, deep)
small = operate.grip(b0.hand("R"), operate.Target("knob", operate.Ball(0.014), operate.mount((0.30, 0.40, 0.30), (0, 0, 1))), "ball")
assert small.gap > 5e-4 and "gap of a pad %.2f mm" % (small.gap * 1e3) in small.line(), "a thing too small for the hand: the line says how far the pads are off it"
print("grip sizes: tubes of 8 to 30 mm radius, knobs of 25 to 45 mm, flat handles 30 to 50 mm wide: pads on the thing, no bar deeper "
      "than %.3f mm in it measured densely; a knob of 14 mm leaves a pad %.2f mm off it, and the line says so" % (deepest * 1e3, small.gap * 1e3))
mit = operate.Body(cover="mittens")
g = operate.grip(mit.hand("R"), ring0, "wrap", clock=3)
assert g.gap < 5e-5 and g.inside < 5e-5 and all(abs(g.q[f][0]) < 1e-12 for f in B.FINGERS), g.line()
try:
    operate.grip(b0.hand("R"), ring0, "pinch")
    raise SystemExit("an unknown grip must be refused")
except ValueError:
    pass

# ---- 4. a rim turned through its range
rate, secs = 240.0, 6.0
n = int(rate * secs) + 1
t = np.arange(n) / rate
for amp in (40.0, 50.0, 60.0, 75.0, 90.0):              # with the hands fixed the wrists allow the first of these at least
    ang = amp * DEG * np.sin(2 * np.pi * t / 3.0)
    wh = operate.rim("rim", C, AX, 0.175, 0.016, angle=ang)
    p = operate.Plan(b0, rate, steps=n)
    gr, gl = p.hold("R", wh, "wrap", clock=3), p.hold("L", wh, "wrap", clock=9)
    acc = np.stack([6.0 * np.sin(2 * np.pi * t / 3.0), -3.0 * np.cos(2 * np.pi * t / 2.0), np.zeros(n)], axis=1)
    p.accel(acc)
    try:
        m = p.solve()
    except operate.Unreachable as e:
        assert amp > 40.0 and " s" in str(e) and "range" in str(e), str(e)
        print("rim turned +-%.0f deg, hands fixed: refused: %s" % (amp, str(e)[:130]))
        break
    for side, g in (("R", gr), ("L", gl)):
        want = wh.pose @ g.H                              # the hand's frame is carried by the rim, exactly
        got = m.D["hand." + side] @ b0.bind()["arms"][side].frames["hand"][0]
        assert np.abs(got - want).max() < 1e-8, (side, np.abs(got - want).max())
        segs_worst = 0.0
        for i in range(0, n, 97):                         # and the pads stay on it: the same gap at every step
            c = B._clear(b0.hand(side).segments({dg: m.fingers[side][dg][i] for dg in B.DIGITS}, g.H), wh.shape.sdf)
            segs_worst = max(segs_worst, max(abs(c[(dg, 2)] + g.press) for dg in B.FINGERS), max(0.0, -min(c.values()) - g.press))
        assert segs_worst < 5e-5, segs_worst
        moved = np.ptp(m.arms[side].S, axis=0)
        assert moved.max() > 0.004, "the shoulder should move with the trunk: %s" % moved
    assert m.worst_excess <= B.SLACK
    print("rim turned +-%.0f deg: hands on it to %.1e m, pads to %.3f mm, shoulders moved %.0f mm, wrist bend %.0f..%.0f deg"
          % (amp, np.abs(got - want).max(), segs_worst * 1e3, 1e3 * moved.max(), m.arms["R"].flex.min(), m.arms["R"].flex.max()))
n2 = int(rate * 10.0) + 1                                 # a rim turned 200 degrees and back in 10 s, from rest
big = 200.0 * DEG * np.sin(np.pi * np.arange(n2) / rate / 10.0) ** 2
wh = operate.rim("rim", C, AX, 0.175, 0.016, angle=big)
p = operate.Plan(b0, rate, steps=n2)
p.hold("R", wh, "wrap", clock=3), p.hold("L", wh, "wrap", clock=9)
try:
    p.solve()
    raise SystemExit("a rim turned 200 degrees under fixed hands must be refused")
except operate.Unreachable as e:
    assert " s" in str(e) and ("degrees" in str(e) or "reach" in str(e)), str(e)
    print("rim turned +-200 deg, hands fixed: refused:", str(e)[:120])
p = operate.Plan(b0, rate, steps=n2)
p.hold("R", wh, "wrap", clock=3, beyond="shuffle"), p.hold("L", wh, "wrap", clock=9, beyond="shuffle")
m = p.solve()
assert p.shuffles["R"] >= 1 and p.shuffles["L"] >= 1 and m.worst_excess <= B.SLACK, p.shuffles
mv = {s: [(int(h["i"]), int(h["i"] + 0.46 * rate)) for h in p.holds[s][1:]] for s in "RL"}
assert not [(a, b) for a in mv["R"] for b in mv["L"] if a[0] <= b[1] and b[0] <= a[1]], "both hands off the rim at once"
for side in "RL":                                         # between the shuffles each hand rides the rim exactly
    F = m.hand_frame(side)
    rel = B.inv(wh.pose) @ F
    still = np.abs(np.diff(rel, axis=0)).max(axis=(1, 2)) < 1e-9
    assert still.mean() > 0.5, still.mean()
    assert np.abs(wh.shape.sdf(rel[:, :3, 3]) - wh.shape.sdf(rel[:1, :3, 3])).max() < 0.02, "the hand left the rim's neighbourhood"
print("rim turned +-200 deg, shuffle: right hand took it again %d times, left %d; never both at once" % (p.shuffles["R"], p.shuffles["L"]))


def hands_apart(m, every=3):
    """The least distance between the two hands' round bars, measured here and not by the solver: 33 places along
    every bar of one hand against the axis of every bar of the other, both ways, at every third step."""
    u = np.linspace(0.0, 1.0, 33)[None, :, None, None]
    least, where = 1e9, -1
    for i in range(0, m.n, every):
        bars = []
        for side in "RL":
            segs = b0.hand(side).segments({dg: m.fingers[side][dg][i] for dg in B.DIGITS}, m.hand_frame(side)[i])
            bars.append((np.array([x[2] for x in segs]), np.array([x[3] for x in segs]), np.array([x[4] for x in segs])))
        for (a, b, r), (c, d, q) in (bars, bars[::-1]):
            pts = a[:, None, None, :] + (b - a)[:, None, None, :] * u
            cd = (d - c)[None, None, :, :]
            w = np.clip(((pts - c[None, None]) * cd).sum(-1) / (cd * cd).sum(-1), 0.0, 1.0)
            dist = np.linalg.norm(pts - c[None, None] - w[..., None] * cd, axis=-1) - r[:, None, None] - q[None, None, :]
            if dist.min() < least:
                least, where = float(dist.min()), i
    return least, where


for sign, name in ((1.0, "anticlockwise"), (-1.0, "clockwise")):       # the hand that takes the rim again stays clear of the one that holds it
    whs = operate.rim("rim", C, AX, 0.175, 0.016, angle=sign * big)
    p = operate.Plan(b0, rate, steps=n2)
    p.hold("R", whs, "wrap", clock=3, beyond="shuffle"), p.hold("L", whs, "wrap", clock=9, beyond="shuffle")
    m = p.solve()
    least, where = hands_apart(m)
    assert p.shuffles["R"] >= 1 and p.shuffles["L"] >= 1, p.shuffles
    assert least > -0.0025, "the hands lie %.1f mm in each other at %.2f s of the %s turn" % (-least * 1e3, where / rate, name)
    assert m.apart is not None and abs(m.apart - least) < 0.004 and any(ln.startswith("OPERATE hands: nearest") for ln in m.lines), (m.apart, least)
    again = p.solve()
    assert again.lines == m.lines and len(again.holds["R"]) == len(m.holds["R"]), "a second solve gives the same holds and lines"
    print("rim turned 200 deg %s, shuffle: right %d, left %d; the hands nearest to each other %.1f mm at %.2f s (the solver says %.1f)"
          % (name, p.shuffles["R"], p.shuffles["L"], least * 1e3, where / rate, m.apart * 1e3))
p = operate.Plan(b0, rate, steps=5)                       # two hands asked onto the same place are refused, with the time
st = operate.rim("rim", C, AX, 0.175, 0.016)
p.hold("R", st, "wrap", clock=12.3), p.hold("L", st, "wrap", clock=11.7)
try:
    p.solve()
    raise SystemExit("two hands in the same place must be refused")
except operate.Unreachable as e:
    assert "lie in each other" in str(e) and " s " in str(e), str(e)
m = p.solve(hands="allow")
assert m.apart < -0.002 and any("ONE IS IN THE OTHER" in ln for ln in m.lines)
print("two hands on one place: refused (%.0f mm in each other); allowed on request, and it is said" % (-m.apart * 1e3))
try:                                                      # "allow" lets the wrists pass their range, never the arm its length
    p = operate.Plan(b0, rate, steps=n2)
    p.hold("R", wh, "wrap", clock=3, beyond="allow"), p.hold("L", wh, "wrap", clock=9, beyond="allow")
    p.solve()
    raise SystemExit("a hand carried out of reach must be refused whatever is allowed")
except operate.Unreachable as e:
    assert "cannot reach" in str(e), str(e)
wh90 = operate.rim("rim", C, AX, 0.175, 0.016, angle=0.45 * big)
p = operate.Plan(b0, rate, steps=n2)
p.hold("R", wh90, "wrap", clock=3, beyond="allow"), p.hold("L", wh90, "wrap", clock=9, beyond="allow")
m = p.solve()
assert m.worst_excess > B.SLACK and any("BEYOND" in ln for ln in m.lines), m.worst_excess
print("rim turned 90 deg, hands fixed and allowed: the wrists pass their range by %.0f deg, and it is said" % m.worst_excess)

# ---- 5. travel to a lever and back
ang = 25.0 * DEG * np.sin(2 * np.pi * t / 4.0)
wh = operate.rim("rim", C, AX, 0.175, 0.016, angle=ang)
lev = operate.lever("lever", (0.32, 0.36, 0.02), (0.0, 0.15, 1.0), 0.30, knob=0.024)
p = operate.Plan(b0, rate, steps=n)
p.hold("R", wh, "wrap", clock=3), p.hold("L", wh, "wrap", clock=9)
took = p.events([dict(t=1.5, kind="hand", side=1, to="lever", grip="ball", until=3.0), dict(t=0.2, kind="bump"),
                 dict(t=0.7, kind="hand", side=1, to="handle", grip="flat"), dict(t=99.0, kind="hand", side=1, to="lever", grip="ball")], {"lever": lev})
assert took == 1 and len(p.holds["R"]) == 3
assert any("handle" in ln and "left out" in ln for ln in p.lines), "a hand event to a thing that was not given is named"
m = p.solve()
F = m.hand_frame("R")
i0, T = p.holds["R"][1]["i"], None
line = [ln for ln in m.lines if ln.startswith("OPERATE travel right hand, rim to lever")][0]
T = float(line.split(" cm in ")[1].split(" s")[0])
dist = float(line.split(": ")[1].split(" cm")[0]) / 100
assert 0.15 < dist < 0.6 and 0.25 * dist / 0.3 * 0.8 < T < 0.6 * max(dist, 0.3) / 0.3, (dist, T)
assert abs(P.travel_seconds(0.30) - 0.41) < 1e-9 and 0.24 < P.travel_seconds(0.30, 0.6) < 0.26 and 0.59 < P.travel_seconds(0.30, 1.45) < 0.6
speed = np.linalg.norm(np.diff(F[:, :3, 3], axis=0), axis=1) * rate
seg = speed[i0:i0 + int(T * rate) + 2]
k = int(np.argmax(seg))
assert 0.3 < k / (T * rate) < 0.7, "fastest in the middle of the travel: %.2f" % (k / (T * rate))
assert 1.5 < seg.max() / (dist / T) < 2.6, "peak over mean speed %.2f (least jerk: 1.875, more with the lift)" % (seg.max() / (dist / T))
jerk = np.abs(np.diff(F[i0 - 5:i0 + int(T * rate) + 30, :3, 3], n=2, axis=0)).max() * rate * rate
assert jerk < 80.0, "the hand starts and stops without a jump in acceleration: %.0f m/s2" % jerk
hold = m.drive["hold.R"]
arrive = i0 + int(T * rate)
assert hold[i0 - 1] == 1.0 and hold[i0 + int(0.12 * rate)] < 0.01 and hold[arrive - int(0.07 * rate)] < 0.01 and hold[arrive + int(0.08 * rate)] > 0.99
closed = m.drive["index.R"]
assert closed[i0 + int(0.5 * T * rate)] < closed[i0 - 1] - 0.08, "the fingers open on the way"
got = F[arrive + int(0.1 * rate)]
assert np.abs(got - lev.first() @ p.holds["R"][1]["grip"].H).max() < 1e-9
flight = float(line.split("on the way ")[1].split(" mm")[0])
assert flight > -0.5, line
back = [ln for ln in m.lines if ln.startswith("OPERATE travel right hand, lever to rim")]
assert back and "INSIDE" not in back[0] and "INSIDE" not in line, (line, back)
assert np.abs(F[-1] - wh.pose[-1] @ p.holds["R"][2]["grip"].H).max() < 1e-9
print("travel:", line[8:])
try:
    q = operate.Plan(b0, rate, steps=n)
    q.hold("R", wh, "wrap", clock=3), q.hold("L", wh, "wrap", clock=9)
    q.hold("R", lev, "ball", t=1.5), q.hold("R", wh, "wrap", t=1.6, clock=3)
    q.solve()
    raise SystemExit("a hand asked to leave before it arrived must be refused")
except operate.Unreachable as e:
    assert "still on its way" in str(e)

# ---- 6. the answer to accelerations
rate = 480.0
step = np.zeros((int(rate * 4), 3))
step[int(rate):, 0] = -5.0                                # a push to the left from 1 s on
r = b0.respond(step, rate)
roll = r["roll"] / DEG
T_ = B.RESPONSE["torso"]
settle = T_["roll_limit"][1] * np.tanh(5.0 * T_["roll"] / T_["roll_limit"][1])
assert abs(roll[-1] - settle) < 0.01 and roll[:int(rate)].max() == 0.0, (roll[-1], settle)
z = T_["damping"]
over = np.exp(-np.pi * z / np.sqrt(1 - z * z))
peak_i = int(np.argmax(roll))
assert abs((roll.max() - roll[-1]) / roll[-1] - over) < 0.06, ((roll.max() - roll[-1]) / roll[-1], over)
tp = (peak_i - int(rate)) / rate
assert abs(tp - 0.5 / (T_["hz"] * np.sqrt(1 - z * z))) < 0.01, tp
hr = r["head_roll"] / DEG
assert hr.max() > 2.0 * roll.max() and int(np.argmax(hr)) > peak_i, "the head goes further than the trunk and later"
hard = np.zeros((int(rate * 3), 3))
hard[int(rate):, 1] = -60.0                               # slowing far beyond what a harness gives
r2 = b0.respond(hard, rate)
assert r2["pitch"].max() / DEG <= T_["pitch_limit"][1] and r2["pitch"].max() / DEG > 0.9 * T_["pitch_limit"][1]
assert b0.respond(-hard, rate)["pitch"].min() / DEG >= T_["pitch_limit"][0]
free = b0.respond(step, rate, harness=False)
assert free["roll"].max() > 2.5 * r["roll"].max()
slow = b0.respond(step[::20], rate / 20)                  # the same push given at 24 steps a second
assert abs(slow["roll"][-1] - r["roll"][-1]) < 1e-4 and abs(slow["roll"].max() - r["roll"].max()) < 0.05 * r["roll"].max()
tr = b0.trunk(dict(pitch=r2["pitch"], roll=r["roll"][:len(r2["pitch"])]))
top = B.at(tr["chest"], b0.J["shoulder.R"])
assert 0.008 < np.ptp(top[:, 1]) < 0.04 and tr["pelvis"].shape == (4, 4), np.ptp(top, axis=0)
print("answer: trunk rolls %.2f deg for 5 m/s2 (peak %.2f after %.3f s, overshoot %.0f %%), head %.1f deg; slowing at 60 m/s2 "
      "stops at %.1f deg; shoulder moves %.0f mm" % (roll[-1], roll.max(), tp, 100 * (roll.max() - roll[-1]) / roll[-1], hr.max(),
                                                      r2["pitch"].max() / DEG, 1e3 * np.ptp(top[:, 1])))
print("operator_numbers: ok")
