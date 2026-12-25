# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The shared ground (kit/course.py): its numbers. Numpy only, no Blender.

1. The same description gives the same ground: built twice it answers to the last bit, and a digest of the ground
   under 100,000 points equals the one recorded on another machine (a CPU node; the same came from a GPU node).
2. The centre line: its length is the sum of its chords, the tangent turns as fast as the curvature says, the
   curvature has no jump (transition curves; a spline through points), the level line has no kink.
3. locate(at(s) + d * left(s)) returns (s, d) on a lane; round hairpins and between two legs 14 m apart it agrees
   with the nearest point of a fine sampling of the line.
4. The height is one function: one point at a time, twenty thousand at once and in another order give the same
   numbers to the last bit; under() agrees with height() and kind(); the made level has no step between the legs
   of a hairpin; the roughness goes on below the scale of any mesh.
5. The roughness has the spectrum asked for: Gd(n0) fitted to a generated profile lies within a factor 1.5 of the
   class's middle (asphalt, class B), inside the class's limits (class C), and the exponent is 2.
6. Kinds along and across the route, single features, standing water and grip are what the card says.
7. save/load round trip; the card's example builds; a description with a mistake is refused with a sentence that
   names the key.
8. Help for what follows a route: offset, frame, along (spacing kept on a bend's outside), line (within the road,
   no sharper than the centre line, quicker), speed (what grip and radius allow; slower when wet), map (a PNG).
9. Cost: a million points of height and of kind, and a call for four points (printed; refused only if absurd).
"""
import hashlib
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403
import numpy as np  # noqa: E402

sys.path.insert(0, str(tree / 'kit'))
import course  # noqa: E402

DIGEST = '277becec75c9943b28d5'

LANE = {"name": "lane", "seed": 3, "width": 4.2,
        "route": [{"straight": 120}, {"right": 70, "radius": 60}, {"crest": 1.5, "over": 60}, {"left": 110, "radius": 25, "grade": 0.05},
                  {"straight": 200}, {"right": 95, "radius": 40, "grade": -0.03}, {"straight": 150}],
        "sides": {"left": [{"verge": 1.2}, {"ditch": 1.4, "depth": 0.35}], "right": [{"verge": 0.8}, {"bank": 1.2, "rise": 0.7}]},
        "along": [{"from": 412, "to": 440, "kind": "gravel", "soft": 1.5}, {"kind": "patch", "every": 90, "length": [3, 9]}],
        "across": [{"d": [-0.2, 0.2], "kind": "paving", "from": 30, "to": 50, "rough": False}],     # (as round 1 made every band: a name and its grip.
        "ground": {"hills": 14, "scale": 220}}                                                       # Without "rough": false a band now has its kind's waves)
FEATURES = [{"kind": "pothole", "s": 20, "d": 0.8}, {"kind": "hump", "s": 60}, {"kind": "patch", "s": 80, "d": -1.0, "size": [3, 1.5]},
            {"kind": "ridge", "s": 90}, {"kind": "drain", "s": 95}, {"kind": "root", "s": 100, "d": 1.2}, {"kind": "ruts", "s": 130, "to": 170},
            {"kind": "rails", "s": 105}, {"kind": "hollow", "s": 10, "d": -0.9, "size": [5, 1.6], "depth": 0.05, "water": 0.04, "name": "puddle"}]
HAIR = {"seed": 9, "width": 3.6, "route": [{"straight": 80, "grade": 0.08}, {"left": 180, "radius": 7}, {"straight": 70}, {"right": 180, "radius": 7},
                                           {"straight": 80}, {"left": 180, "radius": 8}, {"straight": 60}],
        "ground": {"cross": 0.25, "hills": 4}, "sides": {"left": [{"verge": 0.6}, {"ditch": 0.8, "depth": 0.25}], "right": [{"verge": 0.5}, {"drop": 1.5}]}}


def points(C, n, salt, margin=60.0):
    """n points over the course and the land round it, from the kit's own whole-number hash (every machine alike)."""
    r = course._rand(77, 2 * n, salt)
    return np.stack([C._x.min() - margin + r[:n] * (np.ptp(C._x) + 2 * margin), C._y.min() - margin + r[n:] * (np.ptp(C._y) + 2 * margin)], axis=1)


def beside(C, n, salt, reach):
    r = course._rand(78, 2 * n, salt)
    return r[:n] * C.length, (2.0 * r[n:] - 1.0) * reach


clock = [time.time()]
# 1. the same description, the same ground
C = course.Course(LANE)
C2 = course.Course(json.loads(json.dumps(LANE)))
P = points(C, 100000, 1)
u, u2 = C.under(P), C2.under(P)
for a, b in zip(u, u2):
    assert np.array_equal(a, b, equal_nan=True)
assert np.isfinite(u.height).all() and (np.isnan(u.s) == np.isnan(u.d)).all() and 0.05 < np.isfinite(u.s).mean() < 0.9, np.isfinite(u.s).mean()
digest = hashlib.sha256(u.height.tobytes() + u.kind.tobytes() + np.nan_to_num(u.s).tobytes() + np.nan_to_num(u.d).tobytes() + u.grip.tobytes()).hexdigest()[:20]
cpu = [ln.split(':')[1].strip() for ln in open('/proc/cpuinfo') if ln.startswith('model name')][:1]
print('course: digest of the ground under 100000 points %s (numpy %s, %s)' % (digest, np.__version__, cpu))
assert digest == DIGEST, 'the ground differs from the one recorded: %s' % digest
assert not np.array_equal(course.Course(dict(LANE, seed=4)).height(P[:2000]), u.height[:2000])
B = course.Course(dict(LANE, across=[{"d": [-0.2, 0.2], "kind": "paving", "from": 30, "to": 50}]))      # the band as rough as paving is: only it changes
ub = B.under(P)
moved = np.flatnonzero(ub.height != u.height)
assert 0 < moved.size < 50 and (np.abs(u.d[moved]) < 0.3).all() and u.s[moved].min() > 29.5 and u.s[moved].max() < 50.5, (moved.size, u.s[moved], u.d[moved])
assert np.abs(ub.height - u.height).max() < 0.012 and np.array_equal(ub.kind, u.kind) and np.array_equal(ub.grip, u.grip), np.abs(ub.height - u.height).max()
print('course: a band of paving 0.4 m wide across the lane, as rough as paving is: %d of 100000 points move, all inside it, by %.1f mm at most'
      % (moved.size, 1e3 * float(np.abs(ub.height - u.height).max())))

clock.append(time.time())
# 2. the centre line
H = course.Course(HAIR)
for name, K in (('lane', C), ('hairpins', H)):
    s = np.linspace(0.0, K.length, 200001)
    a = K.at(s)
    chords = np.sqrt(np.diff(a.pos[:, 0]) ** 2 + np.diff(a.pos[:, 1]) ** 2).sum()
    assert abs(chords - K.length) < 1e-5, (name, chords, K.length)
    assert np.abs((a.tan ** 2).sum(axis=1) - 1.0).max() < 1e-12 and np.abs((a.tan * a.left).sum(axis=1)).max() < 1e-12
    turn = np.gradient(np.unwrap(np.arctan2(a.tan[:, 1], a.tan[:, 0])), s)
    jump = np.abs(np.diff(a.curv)).max()
    # (at().curv is the line's own curvature now, not a smoothed table: where two pieces of the line meet it steps a little,
    # by 0.7 % of a hairpin's curvature here, and says so)
    assert jump < (3e-4 if name == 'lane' else 2e-3) and np.abs(turn - a.curv)[5:-5].max() < 3e-3, (name, jump, np.abs(turn - a.curv)[5:-5].max())
    assert np.abs(np.diff(a.grade)).max() < 5e-4, (name, np.abs(np.diff(a.grade)).max())
    print('course: %s %.3f m; chords %.6f; largest change of curvature between points %.4f m apart %.1e (largest curvature %.4f)'
          % (name, K.length, chords, s[1], jump, np.abs(a.curv).max()))
bend = float(np.abs(H.at(np.linspace(90, 96, 7)).curv).max())                       # the bend itself has the radius asked for, as the
assert abs(bend - 1 / 7) < 2e-3, bend                                               # line itself turns (within 1.5 % of 1/7 per m)
T = course.Course({"points": [[0, 0, 0], [150, 20, 2], [300, -10, 1], [450, 30, 6], [600, 10, 3]], "width": 2.4, "surface": "gravel"})
s = np.linspace(0.0, T.length, 100001)
a = T.at(s)
step = float(np.abs(np.diff(a.curv)).max())
assert step < 1e-4 and np.abs(a.pos[0] - [0, 0, 0]).max() < 1e-9 and np.abs(a.pos[-1] - [600, 10, 3]).max() < 1e-6, step
assert abs(np.sqrt(np.diff(a.pos[:, 0]) ** 2 + np.diff(a.pos[:, 1]) ** 2).sum() - T.length) < 1e-4

clock.append(time.time())
# 3. locate
ss, dd = beside(C, 200000, 2, 7.0)
s2, d2 = C.locate(C.offset(ss, dd)[:, :2])
assert np.abs(s2 - ss).max() < 1e-6 and np.abs(d2 - dd).max() < 1e-6, (np.abs(s2 - ss).max(), np.abs(d2 - dd).max())
print('course: locate(at(s) + d left) on the lane, 200000 points within 7 m: largest error %.1e m along, %.1e m across'
      % (np.abs(s2 - ss).max(), np.abs(d2 - dd).max()))
ss, dd = beside(H, 60000, 3, 6.5)
xy = H._beside(ss, dd)
s2, d2 = H.locate(xy)
grid = np.linspace(-30.0, H.length + 30.0, 8001)                                # the nearest of samples 5 cm apart, then of
fine = H.at(grid).pos[:, :2]                                                    # samples 0.5 mm apart round that one
best = np.concatenate([((xy[i:i + 500, None, :] - fine[None, :, :]) ** 2).sum(axis=2).argmin(axis=1) for i in range(0, 6000, 500)])
local = H.at(grid[best][:, None] + np.linspace(-0.06, 0.06, 241)[None, :]).pos[:, :, :2]
near = np.sqrt(((xy[:6000, None, :] - local) ** 2).sum(axis=2).min(axis=1))
err = np.abs(np.abs(d2[:6000]) - near)
same = np.abs(s2 - ss) < 1e-5
assert err.max() < 5e-3 and same.mean() > 0.985 and np.abs(d2 - dd)[same].max() < 1e-5, (err.max(), same.mean())
print('course: locate round hairpins of 7 m radius with legs 14 m apart: largest error against the nearest of a fine sampling %.1e m; '
      '%.2f %% of the points come back to the s they were made from (the others are nearer to another stretch)' % (err.max(), 100 * same.mean()))
far = np.array([[5000.0, -3000.0], [-800.0, 40.0]])
s2, d2 = C.locate(far)                                                          # far from the route: still the nearest point
assert np.abs(np.abs(d2) - np.sqrt(((far[:, None, :] - C.at(np.linspace(-40, C.length + 40, 40001)).pos[None, :, :2]) ** 2).sum(axis=2).min(axis=1))).max() < 1e-2

clock.append(time.time())
# 4. one function
Q = points(C, 20000, 4)
h = C.height(Q)
assert np.array_equal(np.array([float(C.height(Q[i])) for i in range(1500)]), h[:1500])
assert np.array_equal(C.height(Q[::-1])[::-1], h) and np.array_equal(C.height(Q.reshape(100, 200, 2)).ravel(), h)
assert np.array_equal(C.height(np.concatenate([Q, np.zeros((len(Q), 1))], axis=1)), h)        # x, y, z points: z is ignored
uq = C.under(Q)
assert np.array_equal(uq.height, h) and np.array_equal(uq.kind, C.kind(Q)) and np.array_equal(uq.grip, C.grip(Q)) and np.array_equal(uq.water, C.water(Q))
sq, dq = C.locate(Q)
on = np.isfinite(uq.s)
assert np.abs(uq.s - sq)[on].max() < 1e-9 and np.abs(uq.d - dq)[on].max() < 1e-9
n = C.normal(Q)
assert np.abs((n * n).sum(axis=1) - 1.0).max() < 1e-12 and n[:, 2].min() > 0.3
worst = 0.0
r = course._rand(79, 3 * 60, 5)
for i in range(60):                                                              # 1 mm steps along lines across the hairpins
    c, ang = xy[int(r[3 * i] * len(xy))], r[3 * i + 1] * 2 * math.pi
    t = np.arange(-12.0, 12.0, 0.001)
    lv = H.height(c[None, :] + t[:, None] * np.array([math.cos(ang), math.sin(ang)])[None, :], level=True)
    worst = max(worst, float(np.abs(np.diff(lv)).max()))
assert worst < 0.02, worst
print('course: the made level along 60 lines of 24 m across hairpins, in steps of 1 mm: largest step %.4f m' % worst)
G = course.Course({"seed": 2, "route": [{"straight": 200}], "surface": "gravel"})
s, z = G.profile(50.0, 52.0, 0.5, step=0.001)
resid = z - np.convolve(z, np.ones(101) / 101, 'same')
assert 2e-4 < resid[100:-100].std() < 2e-2, resid[100:-100].std()                # waves shorter than 10 cm are there
print('course: gravel, 2 m of profile in steps of 1 mm: %.2f mm rms of waves shorter than 10 cm' % (1e3 * resid[100:-100].std()))

clock.append(time.time())
# 5. the spectrum of a generated profile against the class
def fitted(kinds, surface='asphalt'):
    S = course.Course({"seed": 5, "route": [{"straight": 3000}], "crown": 0.0, "surface": surface, "kinds": kinds, "ground": {"hills": 0}})
    step = 0.05
    s, z = S.profile(100.0, 2900.0, 0.7, step)
    z = z - np.polyval(np.polyfit(s, z, 1), s)
    seg, acc, cnt = 4096, 0.0, 0
    win = np.hanning(seg)
    for a0 in range(0, len(z) - seg, seg // 2):
        acc, cnt = acc + np.abs(np.fft.rfft(z[a0:a0 + seg] * win)) ** 2, cnt + 1
    psd = acc / cnt * 2 * step / (win ** 2).sum()                              # one-sided, m^3
    nf = np.fft.rfftfreq(seg, step)
    band = (nf >= 0.011) & (nf <= 2.83)                                        # the band the standard fits in
    lg = np.log(nf[band] / 0.1)
    gd = math.exp((np.log(psd[band]) + 2 * lg).mean())
    return gd, -np.polyfit(lg, np.log(psd[band]), 1)[0], float(z.std())


gd, w, rms = fitted({})
assert 64e-6 / 1.5 < gd < 64e-6 * 1.5 and abs(w - 2.0) < 0.15, (gd, w)
print('course: asphalt (class B, 64e-6 m^3): fitted Gd(n0) %.1fe-6 m^3, exponent %.2f, rms %.1f mm' % (gd * 1e6, w, rms * 1e3))
gd, w, rms = fitted({"asphalt": {"rough": "C"}})
assert 128e-6 < gd < 512e-6 and abs(w - 2.0) < 0.15, (gd, w)
print('course: class C (128 to 512e-6): fitted %.1fe-6, exponent %.2f, rms %.1f mm' % (gd * 1e6, w, rms * 1e3))
gd, w, rms = fitted({}, 'gravel')
assert 1024e-6 / 3 < gd < 1024e-6 * 4 and 1.4 < w < 1.95, (gd, w)                # gravel: class D with more short waves (exponent 1.5)
print('course: gravel (class D with exponent 1.5): fitted with exponent 2 %.0fe-6, free exponent %.2f, rms %.1f mm' % (gd * 1e6, w, rms * 1e3))

clock.append(time.time())
# 6. kinds, single features, water, grip
name = lambda K, s, d=0.0: K.kinds[int(K.kind(K._beside(s, d)))]                # noqa: E731
runs = C.runs()
plain = [0.5 * (a + b) for a, b, k in runs if k == 'asphalt' and b - a > 20 and a > 60][0]      # the middle of a stretch no rule has patched
assert name(C, plain) == 'asphalt' and name(C, 425) in ('gravel', 'patch') and name(C, 40) == 'paving' and name(C, 40, 1.0) in ('asphalt', 'patch')
assert name(C, plain, 2.5) == 'grass' and name(C, plain, -40.0) == 'grass' and C.kinds[:2] == ['asphalt', 'concrete']
grav = [(a, b) for a, b, k in runs if k == 'gravel']
assert grav and abs(grav[0][0] - 412) < 4 and abs(grav[-1][1] - 440) < 4 and runs[0][0] == 0.0 and abs(runs[-1][1] - C.length) < 0.3, runs
edge = [min(s for s in np.arange(404.0, 420.0, 0.05) if name(C, s, d) == 'gravel') for d in (-1.5, -0.5, 0.5, 1.5)]
assert max(edge) - min(edge) > 0.1 and all(abs(e - 412) < 4 for e in edge), edge     # a soft border wanders, a little
assert any(k == 'patch' for a, b, k in runs)                                         # patches by rule
F = course.Course(dict(LANE, features=FEATURES))
gap = lambda s, d=0.0: float(F.height(F._beside(s, d)) - C.height(C._beside(s, d)))   # noqa: E731
assert abs(gap(20, 0.8) + 0.05) < 1e-9 and abs(gap(60) - 0.075) < 1e-9 and abs(gap(80, -1.0) - 0.008) < 1e-9 and gap(20, -1.5) == 0.0
assert abs(gap(90) - 0.03) < 1e-9 and abs(gap(95) + 0.03) < 1e-9 and gap(100, 1.2) > 0.03 and abs(gap(150, 0.75) + 0.03) < 1e-9 and abs(gap(150, -0.75) + 0.03) < 1e-9
assert abs(gap(150, 0.0)) < 1e-9 and name(F, 80, -1.0) == 'patch' and name(F, 105 + 0.7175, 0.0) == 'metal' and gap(105 + 0.7175) > 0.01
assert [f['kind'] for f in F.features()] == [f['kind'] for f in FEATURES] and len(F.features('ruts')) == 1 and len(F.features()[0]['at']) == 2
p = F._beside(10, -0.9)
assert 0.01 < float(F.water(p)) < 0.045 and name(F, 10, -0.9) == 'water' and float(F.grip(p)) < 0.45 and float(F.water(F._beside(10, 1.5))) == 0.0
print('course: a hollow 5 cm deep on a crowned road holds %.1f cm of water (asked for 4: its rim lets no more stand); grip there %.2f, dry asphalt %.2f, wet %.2f'
      % (100 * float(F.water(p)), float(F.grip(p)), float(F.grip(F._beside(plain, 0.5))), float(F.grip(F._beside(plain, 0.5), wet=1.0))))
assert abs(float(F.grip(F._beside(plain, 0.5))) - 0.85) < 1e-9 and abs(float(F.grip(F._beside(plain, 0.5), wet=1.0)) - 0.60) < 1e-9
W = course.Course({"seed": 5, "width": 2.4, "surface": "gravel", "route": [{"straight": 200}],
                   "sides": {"right": [{"verge": 0.8}, {"drop": 1.2, "fall": 0.7}, {"water": 14, "depth": 1.6, "level": 0.6}, {"bank": 2.0, "rise": 1.6}]}})
assert 0.7 < float(W.water(W._beside(100, -10.2))) < 1.3 and name(W, 100, -10.2) == 'water' and float(W.water(W._beside(100, -1.5))) == 0.0
assert name(W, 100, -1.5) == 'grass' and name(W, 100, 0.5) == 'gravel'
lev = W.height(W._beside(np.full(5, 100.0), np.array([0.0, -1.19, -2.0, -3.2, -10.2])), level=True)
assert lev[0] > lev[1] > lev[2] > lev[3] > lev[4] and 0.6 < lev[1] - lev[3] < 1.2, lev        # the path, its verge, the drop, the bed
# the strips beside the road change along it: a ditch closes and a bank rises over some metres, without a step
ditch, bank = [{"verge": 1.0}, {"ditch": 1.2}], [{"verge": 0.5}, {"bank": 1.5, "rise": 1.2}]
one = {"seed": 4, "width": 5.0, "route": [{"straight": 200}], "ground": {"hills": 0}}
B = course.Course(dict(one, sides=[{"both": ditch}, {"from": 80, "to": 120, "left": bank, "ease": 4}]))
lv = B.height(B._beside(np.arange(70.0, 130.0, 0.001), 3.7), level=True)
assert np.abs(np.diff(lv)).max() < 5e-4 and lv.max() - lv.min() > 0.5, (np.abs(np.diff(lv)).max(), lv.max() - lv.min())
across = np.linspace(-6.0, 6.0, 61)
assert np.array_equal(B.height(B._beside(100.0, across)), course.Course(dict(one, sides={"left": bank, "right": ditch})).height(B._beside(100.0, across)))
assert np.array_equal(B.height(B._beside(40.0, across)), course.Course(dict(one, sides={"both": ditch})).height(B._beside(40.0, across)))
print('course: a bank takes over from a ditch between s = 80 and 120: the level 1.2 m beyond the edge changes by %.2f m, by %.2f mm a millimetre at most'
      % (lv.max() - lv.min(), 1e3 * np.abs(np.diff(lv)).max()))

clock.append(time.time())
# 7. save / load, and mistakes
path = root / 'course.json'
course.save(F, path)
L = course.load(path)
assert L.spec == F.spec and np.array_equal(L.height(Q[:3000]), F.height(Q[:3000])) and json.loads(path.read_text())['seed'] == 3
card = (tree / 'kit' / 'cards' / 'course.md').read_text().split('\n')
assert len(card) < 83, len(card)                                                  # the card stays under 82 lines (80, and the two the joined review's repairs took: where the route is loaded from, the window keyed again)
first = next(i for i, ln in enumerate(card) if ln.startswith('    {"name"'))
example = json.loads(' '.join(ln.strip() for ln in card[first:first + 6]))       # the card's own example is a course
E = course.Course(example)
assert 900 < E.length < 1100 and len(E.features()) == 2 and float(E.water(np.array(E.features('hollow')[0]['at']))) > 0.005, E.length
bad = [({"route": [{"straight": 100}], "widht": 4}, 'widht'), ({"route": [{"left": 90}]}, 'radius'), ({"route": [{"straight": -5}]}, 'route[0].straight'),
       ({"route": [{"left": 90, "right": 20, "radius": 30}]}, 'left'), ({"route": [{"straight": 50}], "surface": "tarmac"}, 'surface'),
       ({"route": [{"straight": 50}], "along": [{"from": 10, "to": 20}]}, 'along[0]'), ({"route": [{"straight": 50}], "features": [{"kind": "crater", "s": 5}]}, 'features[0].kind'),
       ({"route": [{"straight": 50}], "ground": {"rough": "Z"}}, 'ground.rough'), ({"route": [{"straight": 50}], "sides": {"left": [{"hedge": 2}]}}, 'left[0]'),
       ({"points": [[0, 0], [0.1, 0.1]]}, 'points[0]'), ({"route": [{"straight": 50, "grade": 0.02}], "profile": [[0, 0], [50, 1]]}, 'profile'),
       ({"route": [{"straight": 50}], "bank": {"most": 0.1}}, 'bank'), ({"route": [{"left": 20, "radius": 30, "ease": 40}]}, 'route[0].ease'),
       ({"route": [{"straight": 50}], "points": [[0, 0], [9, 9]]}, 'route'), ({"route": [{"straight": 50}], "kinds": {"asphalt": {"rough": "Q"}}}, 'kinds.asphalt.rough'),
       ({"route": [{"straight": 50}], "width": "wide"}, 'width'), ({"route": [{"straight": 50}], "sides": [{"from": 10, "ease": 0}]}, 'sides[0].ease'), ({"route": [{"straight": 50}], "ground": {"hill": 3}}, 'hill'), ({"route": []}, 'route')]
for spec, key in bad:
    try:
        course.Course(spec)
    except ValueError as e:
        assert key in str(e) and str(e).startswith('course: '), (key, str(e))
    else:
        raise AssertionError('accepted: %r' % spec)
try:
    course.Course(bad[1][0])
except ValueError as e:
    print('course: %d descriptions with a mistake refused, each naming its key, for example: %s' % (len(bad), e))

clock.append(time.time())
# 8. help for what follows a route
o = C.offset(np.array([50.0, 250.0]), np.array([2.0, -3.0]))
so, do = C.locate(o)
assert np.abs(so - [50, 250]).max() < 1e-6 and np.abs(do - [2, -3]).max() < 1e-6 and np.array_equal(o[:, 2], C.height(o))
m = C.frame(320.0, 1.0)                                                         # in the left bend of 25 m radius
at = C.at(320.0)
assert m.shape == (4, 4) and np.abs(m[:3, :3].T @ m[:3, :3] - np.eye(3)).max() < 1e-12 and m[2, 2] == 1.0 and np.abs(m[:3, 3] - C.offset(320.0, 1.0)).max() < 1e-12
assert abs(m[0, 0] * at.tan[1] - m[1, 0] * at.tan[0]) < 1e-12
m = C.frame(320.0, 1.0, upright=False)                                          # laid on the made surface: banked in the bend
assert np.abs(m[:3, 2] - at.up).max() < 1e-12 and at.left[2] < -0.03 and C.frame(np.arange(5.0)).shape == (5, 4, 4)
rows = list(course.along(C, 300.0, 345.0, 5.0, 'right', 0.6))                   # the outside of the left bend of 25 m radius
pos = np.array([mm[:3, 3] for _, _, mm in rows])
gaps = np.sqrt(((pos[1:, :2] - pos[:-1, :2]) ** 2).sum(axis=1))
assert len(rows) >= 9 and np.abs(gaps - 5.0).max() < 0.1 and all(abs(d + 2.7) < 1e-9 for _, d, _ in rows) and rows[1][0] - rows[0][0] < 4.9, gaps
for K, nm in ((C, 'lane'), (H, 'hairpins')):
    t0 = time.time()
    ln = K.line()
    tl = time.time() - t0
    S, S2 = K.speed(), K.speed(line=ln)
    hw = np.interp(ln.s, K._s, K._al[:, 0])
    assert (np.abs(ln.d) <= hw - 0.8 + 1e-9).all() and np.abs(ln.d).max() > 0.3 and np.abs(np.diff(ln.d)).max() < 0.25
    assert np.abs(ln.curv).max() < 1.06 * np.abs(K.at(ln.s).curv).max() and S2.t[-1] < S.t[-1], (nm, np.abs(ln.curv).max(), S2.t[-1], S.t[-1])
    print('course: %s: the centre line takes %.1f s, the line through the bends %.1f s (found in %.1f s); it uses up to %.2f m to either side'
          % (nm, S.t[-1], S2.t[-1], tl, np.abs(ln.d).max()))
S = C.speed(grip=0.8, vmax=40.0)
i = int(np.argmin(np.abs(S.s - 322.0)))                                         # in the bend of 25 m radius, banked 5 %
assert abs(S.v[i] - math.sqrt(9.81 * 25.0 * (0.8 + 0.05) / (1 - 0.8 * 0.05))) < 0.3 and S.v.max() <= 40.0 and (np.diff(S.t) > 0).all()
assert C.speed(grip=0.4).t[-1] > S.t[-1] and C.speed(grip=0.8, vmax=10.0).t[-1] > 0.99 * C.length / 10.0
print('course: grip 0.8, 25 m radius banked 5 %%: %.1f m/s; the whole lane (%.0f m) in %.1f s; after 20 s it is %.0f m along'
      % (S.v[i], C.length, S.t[-1], float(np.interp(20.0, S.t, S.s))))
png = course.map(F, str(root / 'map.png'), size=(900, 620))
data = Path(png).read_bytes()
assert data[:8] == b'\x89PNG\r\n\x1a\n' and len(data) > 20000

clock.append(time.time())
# 9. cost
M = points(C, 1000000, 6, 50.0)
t0 = time.time(); C.height(M); th = time.time() - t0
t0 = time.time(); C.kind(M); tk = time.time() - t0
t0 = time.time(); C.under(M); tu = time.time() - t0
R = C.offset(beside(C, 1000000, 7, 2.0)[0], beside(C, 1000000, 7, 2.0)[1])[:, :2]
t0 = time.time(); C.height(R); tr = time.time() - t0
four = R[:4].copy()
t0 = time.time()
for _ in range(1000):
    C.under(four)
tf = (time.time() - t0) / 1000
print('course: a million points over the map: height %.2f s, kind %.2f s, under %.2f s; a million on the road: height %.2f s; four points in one call: %.0f us'
      % (th, tk, tu, tr, tf * 1e6))
assert th < 4.0 and tk < 4.0 and tf < 5e-3
clock.append(time.time())
print('course: seconds for the nine parts: ' + ' '.join('%.1f' % (b - a) for a, b in zip(clock, clock[1:])))
print('ok course_numbers')
