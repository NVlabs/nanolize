# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Repairs to kit/operate after its second review (2026-12-21), numpy only. Parts 1 to 4 are the reviewer's own
test; 5 to 8 hold what was repaired beside it. Every part is run, what it measured is printed, and the test
fails at the end with the list of the parts that did not hold.

1. A switch written as the text "off" (docs/CONFIG.md shows that as the default) is off: no note, no lead paragraph.
2. An acceleration with a NaN in it is refused with a sentence that counts the rows; before, every later step of
   trunk and head was NaN and the plan solved without a word.
3. A hand on a lever's ball is not inside the lever's shaft, the grip's `inside` counts the shaft, and the
   travel to the ball does not pass through it.
4. A hand that an event sends away from a bar comes back to the place and the roll it had.
5. A hand wrapped on a bar lever that swings fore and aft follows it (the slant across the palm is chosen); a
   lever that leans back is held within the wrist's range, and the room left there is printed, with the slant
   chosen and with one given by hand.
6. `solve(strict=False)` never raises on what data can cause: a rim that turns too far under fixed hands and a
   hand asked to leave while it is on its way give a motion with `OPERATE BEYOND` lines, finite, the holding
   hands exactly on their things; the rim slips through the hands from where the wrist ends, so the wrist stays
   within its range, and `beyond="slip"` asks for the same in a strict plan.
7. Shuffling a rim: what is promised on the card solves (a steady 90 degrees a second, a bend to 180 degrees
   in 1.2 s, a slow turn to the end of the data) with never both hands off the rim; faster turns are refused
   with a sentence when strict; when not, the rim slips through the hands: the wrist stays within its range
   and the gloves stay on the ring, with `OPERATE BEYOND` lines. The sweep is printed.
8. A hand that goes to a rail overhead and back never passes through it with its fingers without a word: the
   way is measured here (33 points on every segment of the hand, every step) and is either clear to 3 mm, or
   the plan is refused with a sentence, and `solve(strict=False)` solves it and carries that sentence.
"""
import sys
import traceback
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(tree / "kit"))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import kits                                         # noqa: E402
import operate                                      # noqa: E402
from operate import body as B                       # noqa: E402

K = tree / "kit"
DEG = B.DEG
b0 = operate.Body()
failed = []


def part(f):
    try:
        f()
        print("part %s: ok" % f.__name__, flush=True)
    except Exception:
        failed.append(f.__name__)
        print("part %s: FAILED\n%s" % (f.__name__, traceback.format_exc()), flush=True)


def finite(m):
    return all(np.isfinite(D).all() for D in m.D.values()) and all(np.isfinite(np.asarray(v)).all() for v in m.drive.values())


def on_things(m, p):
    """The largest distance of a holding hand's frame from where its hold puts it."""
    worst = 0.0
    for sd in "RL":
        hs, hold = m.holds[sd], m.drive["hold." + sd]
        for k, h in enumerate(hs):
            j = hs[k + 1]["i"] if k + 1 < len(hs) else m.n
            ii = np.arange(h["i"], j)
            ii = ii[hold[ii] >= 1.0]
            if k and len(ii):                       # the steps after it has arrived
                ii = ii[ii > h["i"]]
            if len(ii):
                want = np.broadcast_to(h["grip"].target.pose, (m.n, 4, 4))[ii] @ h["grip"].H
                worst = max(worst, float(np.abs(m.frames[sd][ii] - want).max()))
    return worst


def p1_switch():
    con = {"shots": [{"id": "S1", "targets": [{"part": "AA_hands", "risk": "hand", "what": "gloved hands on the rim"}]}]}
    kw = {"SID": "S1", "ID": "AA"}
    for role in ("SHOT.md", "BUILDER.md", "LEAD.md"):
        none = kits.note(role, K, con, kw, {})
        assert "operate" not in none, role
        for v in (True, 1, "on", "true", "yes"):
            assert "kit/operate" in kits.note(role, K, con, kw, {"operator_kit": v}), (role, v)
        for v in (False, 0, None, "", "off", "Off", " false ", "no", "0", "none"):
            assert kits.note(role, K, con, kw, {"operator_kit": v}) == none, (role, v)


def p2_nan():
    rate = 240.0
    t = np.arange(int(2 * rate)) / rate
    acc = np.stack([3.0 * np.sin(2 * np.pi * t), 0 * t, 0 * t], axis=1)
    assert np.isfinite(b0.respond(acc, rate)["head_roll"]).all()
    for bad in (np.nan, np.inf):
        a = acc.copy()
        a[100:103, 0] = bad
        try:
            b0.respond(a, rate)
            raise AssertionError("an acceleration with %r in it was taken" % bad)
        except ValueError as e:
            assert "3 rows" in str(e), e
        p = operate.Plan(b0, rate, steps=len(t))
        try:
            p.accel(a)
            raise AssertionError("a plan took an acceleration with %r in it" % bad)
        except ValueError:
            pass


def p3_shaft():
    said, deepest, thumbs = [], 0.0, {}
    for knob in (0.018, 0.022, 0.024, 0.028, 0.034):
        for shaft in (0.005, 0.007, 0.010):
            for side in "RL":
                lev = operate.lever("lever", (0.32 if side == "R" else -0.32, 0.36, 0.02), (0.0, 0.15, 1.0), 0.30, knob=knob, shaft=shaft)
                g = b0.grip(side, lev, "ball")
                c = B._clear(b0.hand(side).segments(g.q, B.inv(lev.shaft.M(0)) @ lev.M(0) @ g.H), lev.shaft.shape.sdf, samples=15)
                deep = -min(c.values()) - g.press
                deepest = max(deepest, deep)
                assert deep < 0.0005, "knob %g shaft %g %s: %.1f mm inside the shaft (%s)" % (knob, shaft, side, 1e3 * deep, min(c, key=c.get))
                assert g.inside < 0.0005 and g.gap < 0.004, (knob, shaft, side, g.line())
                thumbs[knob] = max(thumbs.get(knob, 0.0), float(g.thumb_gap))
        said.append("%.0f mm: %s; over three shafts and both hands the thumb at most %.1f mm off ball and shaft"
                    % (1e3 * knob, g.line()[g.line().find("largest"):], 1e3 * thumbs[knob]))
    print("a ball on a shaft (deepest in the shaft %.2f mm):\n  " % (deepest * 1e3) + "\n  ".join(said))
    far = operate.lever("lever", (0.32, 0.36, 0.02), (0.0, 0.15, 1.0), 0.30, knob=0.024)
    g = b0.grip("R", operate.Target("knob alone", operate.Ball(0.024), far.first()), "ball")       # the same hand, no shaft known
    c = B._clear(b0.hand("R").segments(g.q, B.inv(far.shaft.M(0)) @ far.M(0) @ g.H), far.shaft.shape.sdf, samples=15)
    alone = -min(c.values()) - g.press
    print("the same ball given without its shaft: the hand would be %.1f mm inside one" % (1e3 * alone))
    assert alone > 0.005, "the test's own case no longer shows the fault"
    # the way to the ball and back, with the shaft in the way
    n = int(4 * 240) + 1
    ring = operate.rim("rim", (0.0, 0.50, 0.42), (0.0, -1.0, 0.35), 0.175, 0.016)
    p = operate.Plan(b0, 240.0, steps=n)
    p.hold("L", ring, "wrap", clock=9)
    p.hold("R", ring, "wrap", clock=3)
    p.events([dict(t=1.0, kind="hand", side="R", to="lever", grip="ball", until=2.5)], {"lever": far})
    m = p.solve()
    tr = [ln for ln in m.lines if ln.startswith("OPERATE travel")]
    print("  " + "\n  ".join(tr))
    assert len(tr) == 2 and not any("INSIDE" in ln for ln in tr), tr


def p4_back():
    n = int(4 * 120) + 1
    bar = operate.Target("bar", operate.Bar(0.013, 0.36), operate.mount((0.25, 0.44, 0.20), (0.0, 0.05, 1.0)))
    rail = operate.Target("rail", operate.Bar(0.013, 0.7), operate.mount((-0.05, 0.36, 0.70), (1.0, 0.0, 0.0)))
    p = operate.Plan(b0, 120.0, steps=n)
    p.hold("L", rail, "wrap", along=-0.2)
    p.hold("R", bar, "wrap", along=0.10, roll=40.0)
    assert p.events([dict(t=1.0, kind="hand", side="R", to="rail", grip="wrap", along=0.15, until=2.0)], {"rail": rail}) == 1
    h = p.holds["R"]
    assert [x["grip"].target.name for x in h] == ["bar", "rail", "bar"]
    assert float(np.abs(h[2]["grip"].H - h[0]["grip"].H).max()) < 1e-9, \
        "the hand came back %.0f mm from where it was" % (1e3 * np.linalg.norm(h[2]["grip"].H[:3, 3] - h[0]["grip"].H[:3, 3]))
    ring = operate.rim("rim", (0.0, 0.50, 0.42), (0.0, -1.0, 0.35), 0.175, 0.016)
    p = operate.Plan(b0, 120.0, steps=n)
    p.hold("L", ring, "wrap", clock=9)
    p.hold("R", ring, "wrap", clock=2)
    p.events([dict(t=1.0, kind="hand", side="R", to="rail", grip="wrap", until=2.0)], {"rail": rail})
    h = p.holds["R"]
    assert abs(h[2]["grip"].clock - 2.0) < 1e-9 and np.abs(h[2]["grip"].H - h[0]["grip"].H).max() < 1e-9


def p5_swing():
    rate, n = 120.0, 361
    t = np.arange(n) / rate
    rail = operate.Target("rail", operate.Bar(0.013, 0.7), operate.mount((-0.05, 0.36, 0.70), (1.0, 0.0, 0.0)))
    out = []
    for swing in (5.0, 10.0, 14.0, 20.0, 30.0):
        lev = operate.lever("lever", (0.25, 0.43, 0.02), (0.0, 0.05, 1.0), 0.36, knob=0.022, shaft=0.013,
                            angle=swing * DEG * np.sin(2 * np.pi * t / 1.5))
        p = operate.Plan(b0, rate, steps=n)
        p.hold("L", rail, "wrap", along=-0.2)
        g = p.hold("R", lev.shaft, "wrap", along=0.06)
        try:
            m = p.solve()
            a = m.arms["R"]
            out.append("%2.0f deg: solved, slant %2.0f, wrist sideways %.0f to %.0f, bent %.0f to %.0f, inside %.2f mm"
                       % (swing, getattr(g, "oblique", 24.0), a.dev.min(), a.dev.max(), a.flex.min(), a.flex.max(), g.inside * 1e3))
            assert a.excess.max() <= B.SLACK and finite(m) and on_things(m, p) < 1e-9
        except operate.Unreachable as e:
            out.append("%2.0f deg: refused: %s" % (swing, str(e)[:150]))
            assert swing > 14.0, "a lever that swings %g degrees was refused: %s" % (swing, e)
            assert "roll=" in str(e) and "oblique=" in str(e), e
    print("a hand wrapped on a bar lever that swings:\n  " + "\n  ".join(out))
    back = 19.0 * DEG                               # a lever that leans back, at rest
    lev = operate.lever("lever", (0.25, 0.47, 0.02), (0.0, -np.sin(back), np.cos(back)), 0.36, knob=0.022, shaft=0.013)
    g = b0.grip("R", lev.shaft, "wrap", along=0.06)
    Hw = lev.shaft.first() @ g.H
    a = b0.arm("R", Hw[None, :3, 3], Hw[None, :3, :3])
    lim = B.LIMITS
    room = min(lim["wrist flex"][1] - a.flex[0], a.flex[0] - lim["wrist flex"][0], lim["wrist side"][1] - a.dev[0], a.dev[0] - lim["wrist side"][0])
    print("a lever leaning 19 degrees back: slant %.0f, wrist bent %.0f, sideways %.0f: %.0f degrees of room"
          % (getattr(g, "oblique", 24.0), a.flex[0], a.dev[0], room))
    assert a.ok[0] and room >= 0.0, (a.flex[0], a.dev[0])
    for obl in (-10.0, -20.0):                      # a slant given by hand, the other way across the palm
        g2 = b0.grip("R", lev.shaft, "wrap", along=0.06, oblique=obl)
        H2 = lev.shaft.first() @ g2.H
        a2 = b0.arm("R", H2[None, :3, 3], H2[None, :3, :3])
        print("  with oblique=%.0f: wrist bent %.0f, sideways %.0f, within its range %s; %s"
              % (obl, a2.flex[0], a2.dev[0], bool(a2.ok[0]), g2.line()[g2.line().find("largest"):]))


def p6_lenient():
    rate, n = 120.0, 481
    t = np.arange(n) / rate
    ring = operate.rim("rim", (0.0, 0.50, 0.42), (0.0, -1.0, 0.35), 0.175, 0.016, angle=75.0 * DEG * np.sin(2 * np.pi * t / 4.0))
    lev = operate.lever("lever", (0.32, 0.36, 0.02), (0.0, 0.15, 1.0), 0.30, knob=0.024)

    def plan(early=False):
        p = operate.Plan(b0, rate, steps=n)
        p.hold("L", ring, "wrap", clock=9)
        p.hold("R", ring, "wrap", clock=3)
        if early:
            p.hold("R", lev, "ball", t=3.0)
            p.hold("R", ring, "wrap", t=3.1, clock=3)
        return p
    for early in (False, True):
        try:
            plan(early).solve()
            raise AssertionError("the strict solve took it (early=%s)" % early)
        except operate.Unreachable as e:
            strict = str(e)
        p = plan(early)
        m = p.solve(strict=False)
        said = [ln for ln in m.lines if ln.startswith("OPERATE BEYOND")]
        print("not strict (%s): %d lines, the first: %s" % ("a hand asked to leave on its way" if early else "a rim turned 75 degrees",
                                                           len(said), said[0][:170] if said else None))
        assert m.beyond and len(said) == len(m.beyond) and finite(m), (m.beyond, said)
        assert on_things(m, p) < 1e-9, on_things(m, p)
        assert any("slips through" in w for w in m.beyond), (strict, m.beyond)
        print("  the wrist at most %.1f degrees past its range while a hand holds" % m.worst_excess)
        if early:
            assert any("still on its way" in w for w in m.beyond), m.beyond
        else:
            assert m.worst_excess <= B.SLACK + 1e-6, m.worst_excess
            try:
                p.solve()
                raise AssertionError("after a solve that let the rim slip the plan is no longer what was asked")
            except operate.Unreachable:
                pass
    p = operate.Plan(b0, rate, steps=n)                 # the same asked for: no refusal, no BEYOND
    p.hold("L", ring, "wrap", clock=9, beyond="slip")
    p.hold("R", ring, "wrap", clock=3, beyond="slip")
    m = p.solve()
    said = [ln for ln in m.lines if ln.startswith("OPERATE slip")]
    print("asked to slip: %s" % (said[0][:200] if said else None))
    assert said and not m.beyond and finite(m) and m.worst_excess <= B.SLACK + 1e-6 and on_things(m, p) < 1e-9, (said, m.beyond, m.worst_excess)
    quiet = operate.Plan(b0, rate, steps=n)
    still = operate.rim("rim", (0.0, 0.50, 0.42), (0.0, -1.0, 0.35), 0.175, 0.016, angle=20.0 * DEG * np.sin(2 * np.pi * t / 4.0))
    quiet.hold("L", still, "wrap", clock=9)
    quiet.hold("R", still, "wrap", clock=3)
    a, b = quiet.solve(), quiet.solve(strict=False)
    assert not b.beyond and all(np.array_equal(a.D[k], b.D[k]) for k in a.D), "a plan within range is the same either way"


def p7_shuffle():
    rate = 120.0
    rows, ok, slips = [], {}, {}

    def run(name, ang):
        n = len(ang)
        ring = operate.rim("rim", (0.0, 0.50, 0.42), (0.0, -1.0, 0.35), 0.175, 0.016, angle=ang)

        def plan():
            p = operate.Plan(b0, rate, steps=n)
            p.hold("L", ring, "wrap", clock=9, beyond="shuffle")
            p.hold("R", ring, "wrap", clock=3, beyond="shuffle")
            return p
        try:
            p = plan()
            m = p.solve()
            both = int(((m.drive["hold.R"] < 1.0) & (m.drive["hold.L"] < 1.0)).sum())
            rows.append("%-34s solved: %d + %d re-grips, hands nearest %s, both hands off the rim at %d steps"
                        % (name, p.shuffles["R"], p.shuffles["L"], "%.1f mm" % (1e3 * m.apart) if m.apart is not None else "never near", both))
            ok[name] = both == 0 and finite(m)
        except operate.Unreachable as e:
            p = plan()
            m = p.solve(strict=False)
            off = 0.0
            for sd in "RL":                         # the gloves on the ring itself while it slips through them
                hand, ref = b0.hand(sd), None
                for i in np.unique(np.linspace(0, n - 1, 25).astype(int)):
                    if m.drive["hold." + sd][i] < 1.0:
                        continue
                    c = B._clear(hand.segments({dg: m.fingers[sd][dg][i] for dg in B.DIGITS}, B.inv(ring.pose[i]) @ m.frames[sd][i]),
                                 ring.shape.sdf, samples=15)
                    ref = min(c.values()) if ref is None else ref
                    off = max(off, abs(min(c.values()) - ref))
            rows.append("%-34s refused (%s...); not strict: %d BEYOND lines, the wrist at most %.1f deg past its range while a hand "
                        "holds, the gloves stay on the ring to %.5f mm, finite %s"
                        % (name, str(e)[9:80], len(m.beyond), m.worst_excess, off * 1e3, finite(m)))
            ok[name] = False
            slips[name] = bool(m.worst_excess <= B.SLACK + 1e-6 and off < 1e-6 and any("slips through" in w for w in m.beyond))
            assert m.beyond and finite(m), name
    for dps in (45.0, 90.0, 135.0, 180.0, 270.0, 360.0):
        t = np.arange(int(3.0 * rate) + 1) / rate
        run("steady %3.0f deg/s for 3 s" % dps, dps * DEG * t)
    for deg, sec in ((90.0, 0.8), (180.0, 1.2), (270.0, 1.5), (270.0, 0.9), (450.0, 1.6)):
        t = np.arange(int((sec + 1.0) * rate) + 1) / rate
        s = np.clip(t / sec, 0.0, 1.0)
        run("a bend to %3.0f deg in %.1f s" % (deg, sec), deg * DEG * (10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5))
    print("shuffling a rim of 175 mm:\n  " + "\n  ".join(rows))
    for name in ("steady  45 deg/s for 3 s", "steady  90 deg/s for 3 s", "a bend to  90 deg in 0.8 s", "a bend to 180 deg in 1.2 s"):
        assert ok[name], name
    assert slips and all(slips.values()), "beyond what is shuffled the rim did not slip cleanly: %s" % [k for k, v in slips.items() if not v]


def p8_rail():
    rate, n = 120.0, 481
    out = []
    for stature in (1.62, 1.76, 1.88):
        b = operate.Body(stature=stature)
        s = stature / 1.76
        lev = operate.Target("lever B", operate.Bar(0.013, 0.36), operate.mount((-0.25 * s, 0.44 * s, 0.20 * s), (0.0, 0.05, 1.0)))
        rail = operate.Target("rail", operate.Bar(0.013, 0.7), operate.mount((-0.10 * s, 0.40 * s, 0.52 * s), (1.0, 0.0, 0.0)))
        rest = operate.Target("lever A", operate.Bar(0.013, 0.36), operate.mount((0.25 * s, 0.44 * s, 0.20 * s), (0.0, 0.05, 1.0)))

        def plan():
            p = operate.Plan(b, rate, steps=n)
            p.hold("R", rest, "wrap", along=0.06)
            p.hold("L", lev, "wrap", along=0.06)
            p.events([dict(t=1.0, kind="hand", side="L", to="rail", grip="wrap", along=-0.1, until=2.4)], {"rail": rail})
            return p

        def deepest(m, p):
            """How deep (m) the left hand is in the lever or the rail while it is not holding: measured here."""
            hand = b.hand("L")
            F = m.frames["L"] if getattr(m, "frames", None) else p._hand("L")[0]
            Q = m.fingers["L"] if getattr(m, "fingers", None) else p._hand("L")[1]
            ii = np.nonzero(m.drive["hold.L"] < 1.0)[0]
            u = np.linspace(0.0, 1.0, 33)[None, :, None]
            worst = 1e9
            for tg in (lev, rail):
                H = B.inv(np.broadcast_to(tg.pose, (n, 4, 4))[ii]) @ F[ii]
                for _, _, a, c, r in hand.segments({dg: Q[dg][ii] for dg in B.DIGITS}, H):
                    d = tg.shape.sdf((a[:, None] + (c - a)[:, None] * u).reshape(-1, 3))
                    worst = min(worst, float(d.min()) - r)
            return -worst
        p = plan()
        try:
            m = p.solve()
            deep = deepest(m, p)
            out.append("%.2f m: solved, the hand at most %.1f mm in a thing on its way; %s"
                       % (stature, 1e3 * deep, "; ".join(ln[len("OPERATE travel left hand, "):] for ln in m.lines if ln.startswith("OPERATE travel left hand"))))
            assert deep < 0.003, "\n".join(out)
        except operate.Unreachable as e:
            out.append("%.2f m: refused: %s" % (stature, str(e)[:230]))
            assert "deep through" in str(e), "\n".join(out)
            p = plan()
            m = p.solve(strict=False)
            assert any("deep through" in w for w in m.beyond) and finite(m) and on_things(m, p) < 1e-9, "\n".join(out + m.beyond)
            out.append("        not strict: solved, the hand at most %.1f mm in a thing on its way, %d OPERATE BEYOND lines" % (1e3 * deepest(m, p), len(m.beyond)))
    print("to a rail overhead and back:\n  " + "\n  ".join(out))


for f in (p1_switch, p2_nan, p3_shaft, p4_back, p5_swing, p6_lenient, p7_shuffle, p8_rail):
    part(f)
assert not failed, "parts that did not hold: %s" % ", ".join(failed)
print("operator_repairs: ok")
