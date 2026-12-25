# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The shared ground (kit/course.py): relief that something rolling on it feels. Numpy only, no Blender.

1. Relief by wavelength: a band of waves has the RMS asked for and its waves lie inside the band; 'sides' gives left
   and right their own waves, 'edges' leaves the middle alone; a stretch (from, to, eased) and a strip across (d)
   bound it; a gain makes a part rougher; relief_report says what was asked and what is there.
2. Along and across: ruts lie where they are put, as deep as asked, and wander no further than allowed; crown and
   crossfall follow their lists along s.
3. Single features have the shape their outline says: changed inside, unchanged outside; a repair stands proud by
   its millimetres behind an edge a few centimetres wide and has its own short waves; a pothole has a flat floor
   and a rim that is not round; a cover is metal and sunk; an edge breaks up between the road's edge and its bite.
4. Grades: the level line follows the closed form, its second derivative is continuous and at most 1.5 times the
   change over the length; vertical_report gives v * v * curvature and names the crest and the foot.
5. For a wheel: on the road the slope has no crease (along and across); what looked like a step of 4 mm between
   the legs of a hairpin is the slope of the bank between them (the change shrinks with the step); the largest
   second difference along two wheel paths at 30 m/s and 480 samples a second is printed.
6. Water stands in a pothole, a sunk repair, a hollow and ruts, never above the rim; ponds() gives a flat piece of
   mesh for each with an outline that the water touches. detail_maps writes what a mesh leaves out.
7. Everything above is inside the digest: a description that uses all of it gives the ground recorded here (a CPU
   node; the same came from a GPU node), built twice it answers to the last bit, and the old description of
   course_numbers.py still gives the digest of round 1 (asserted there). Mistakes are refused by name.
8. Cost at a kilometre (printed).
"""
import hashlib
import json
import math
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403
import numpy as np  # noqa: E402

sys.path.insert(0, str(tree / 'kit'))
import course  # noqa: E402

DIGEST = 'c567515b900a7152691d'

FLAT = {"seed": 4, "width": 4.0, "route": [{"straight": 600}], "kinds": {"asphalt": {"rough": 0}}, "crown": 0.0}
# The relief of the worn track is a way of ISO 8608 class B given wave by wave, octave by octave: a spectrum Gd(n0) (n / n0)^-2
# holds a variance of Gd(n0) n0^2 (l1 - l0) between the wavelengths l0 and l1, so Gd(n0) = 64e-6 m^3 (the middle of class B)
# gives 2.26, 1.60, 1.13 and 0.80 mm RMS in the octaves from 16 m down to 1 m (what both sides share), and 16e-6 (the middle
# of class A) half of each (what left and right have of their own).
WORN = {"name": "worn track", "seed": 5, "width": 3.6,
        "route": [{"straight": 150}, {"right": 60, "radius": 70}, {"straight": 60}, {"left": 95, "radius": 45}, {"straight": 180},
                  {"right": 50, "radius": 90}, {"straight": 220}],
        "grades": [[0, 0, 0.01], [110, 50, 0.0], [270, 60, 0.05], [420, 40, -0.04], [560, 55, 0.035], [700, 60, 0.0]],
        "crown": [[0, 0.025], [150, 0.025], [185, 0.004], [245, 0.004], [280, 0.03]], "camber": [[0, 0.0], [480, 0.0], [520, 0.02]],
        "kinds": {"asphalt": {"rough": "A"}},
        "sides": {"left": [{"verge": 1.2, "rise": 0.03}, {"ditch": 1.2, "depth": 0.3}], "right": [{"verge": 1.0, "rise": 0.03}, {"bank": 1.5, "rise": 0.8}]},
        "relief": [{"waves": [8, 16], "rms": 0.00226}, {"waves": [4, 8], "rms": 0.0016}, {"waves": [2, 4], "rms": 0.00113},
                   {"waves": [1, 2], "rms": 0.0008},
                   {"waves": [8, 16], "rms": 0.00113, "across": "sides"}, {"waves": [4, 8], "rms": 0.0008, "across": "sides"},
                   {"waves": [2, 4], "rms": 0.00057, "across": "sides"}, {"waves": [1, 2], "rms": 0.0004, "across": "sides"},
                   {"waves": [1, 3], "rms": 0.006, "across": "edges", "reach": 0.6},
                   {"waves": [0.5, 1.0], "rms": 0.005, "from": 300, "to": 340, "ease": 8, "d": [-1.7, 0.1]},
                   {"gain": 1.7, "from": 380, "to": 450, "ease": 20}, {"gain": 0.5, "from": 560, "to": 640, "ease": 20},
                   {"ruts": 1.5, "depth": 0.014, "width": 0.7, "from": 150, "to": 420, "ease": 25, "water": 0.009}],
        "features": [{"kind": "patch", "s": 200, "d": -0.7, "size": [2.4, 1.3], "rise": 0.009, "edge": 0.015, "rough": "A", "name": "proud repair"},
                     {"kind": "patch", "s": 207, "d": 0.6, "size": [1.2, 1.6], "depth": 0.007, "edge": 0.015, "rough": "B", "turn": 12},
                     {"kind": "pothole", "s": 203.5, "d": 0.35, "size": [0.7, 0.5], "depth": 0.045, "rim": 0.3, "floor": 0.6, "rough": "D", "water": 0.03},
                     {"kind": "pothole", "s": 197.3, "d": 0.0, "size": [0.4, 0.45], "depth": 0.03, "rim": 0.35, "floor": 0.5, "rough": "D", "water": 0.02},
                     {"kind": "hump", "s": 235, "size": [3.0, 3.6], "rise": 0.03, "name": "culvert"},
                     {"kind": "edge", "s": 196, "to": 216, "side": "left", "depth": 0.04},
                     {"kind": "cover", "s": 209.5, "d": -0.2},
                     {"kind": "hollow", "s": 140, "d": 0.0, "size": [5.0, 1.4], "depth": 0.03, "water": 0.02, "name": "puddle"}]}
HAIR = {"seed": 9, "width": 3.6, "route": [{"straight": 80, "grade": 0.08}, {"left": 180, "radius": 7}, {"straight": 70}, {"right": 180, "radius": 7},
                                           {"straight": 80}, {"left": 180, "radius": 8}, {"straight": 60}],
        "ground": {"cross": 0.25, "hills": 4}, "sides": {"left": [{"verge": 0.6}, {"ditch": 0.8, "depth": 0.25}], "right": [{"verge": 0.5}, {"drop": 1.5}]}}
OLD = {"name": "lane", "seed": 3, "width": 4.2,
       "route": [{"straight": 120}, {"right": 70, "radius": 60}, {"crest": 1.5, "over": 60}, {"left": 110, "radius": 25, "grade": 0.05},
                 {"straight": 200}, {"right": 95, "radius": 40, "grade": -0.03}, {"straight": 150}],
       "sides": {"left": [{"verge": 1.2}, {"ditch": 1.4, "depth": 0.35}], "right": [{"verge": 0.8}, {"bank": 1.2, "rise": 0.7}]},
       "along": [{"from": 412, "to": 440, "kind": "gravel", "soft": 1.5}, {"kind": "patch", "every": 90, "length": [3, 9]}],
       "across": [{"d": [-0.2, 0.2], "kind": "paving", "from": 30, "to": 50}], "ground": {"hills": 14, "scale": 220}}


def rms(a):
    return float(np.sqrt(np.mean(np.square(a))))


def line(C, d, s0, s1, step=0.05):
    """The relief along a line beside the centre line: height less the made level."""
    s = np.arange(s0, s1, step)
    p = C._beside(s, np.full(len(s), float(d)))
    return s, C.height(p) - C.height(p, level=True)


def share(z, step, l0, l1):
    """The share of the variance of a profile that lies in wavelengths l0 .. l1."""
    pw = np.abs(np.fft.rfft(z - z.mean())) ** 2
    lam = len(z) * step / np.maximum(np.arange(len(pw)), 1e-9)
    return float(pw[(lam >= l0) & (lam <= l1)].sum() / pw[1:].sum())


clock = [time.time()]
# 1. relief by wavelength
B = course.Course(dict(FLAT, relief=[{"waves": [2, 4], "rms": 0.002}]))
s, z = line(B, 0.7, 20, 580)
assert abs(rms(z) / 0.002 - 1) < 0.1 and share(z, 0.05, 1.9, 4.2) > 0.97, (rms(z), share(z, 0.05, 1.9, 4.2))
assert np.array_equal(z, line(B, -1.5, 20, 580)[1])                              # 'same': one wave across the whole width
print('course relief: a band of 2 to 4 m asked at 2.00 mm RMS has %.2f mm, %.1f %% of it inside the band' % (1e3 * rms(z), 100 * share(z, 0.05, 1.9, 4.2)))
S = course.Course(dict(FLAT, relief=[{"waves": [2, 4], "rms": 0.002, "across": "sides", "blend": 0.5}]))
zl, zr, zc = line(S, 1.2, 20, 580)[1], line(S, -1.2, 20, 580)[1], line(S, 0.0, 20, 580)[1]
corr = float(np.corrcoef(zl, zr)[0, 1])
assert abs(rms(zl) / 0.002 - 1) < 0.1 and abs(rms(zr) / 0.002 - 1) < 0.1 and abs(corr) < 0.3 and np.abs(zc - 0.5 * (zl + zr)).max() < 1e-12, (rms(zl), rms(zr), corr)
E = course.Course(dict(FLAT, relief=[{"waves": [1, 3], "rms": 0.006, "across": "edges", "reach": 0.6}]))
assert rms(line(E, 0.0, 20, 580)[1]) == 0.0 and rms(line(E, 1.3, 20, 580)[1]) == 0.0 and abs(rms(line(E, 1.999, 20, 580)[1]) / 0.006 - 1) < 0.1
assert abs(float(np.corrcoef(line(E, 1.99, 20, 580)[1], line(E, -1.99, 20, 580)[1])[0, 1])) < 0.3
print('course relief: left and right of a band across "sides" correlate %.2f and meet half and half at the centre; a band at the "edges" is 0 '
      'at 0.7 m inside the edge and %.2f mm RMS at it (6.00 asked)' % (corr, 1e3 * rms(line(E, 1.999, 20, 580)[1])))
W = course.Course(dict(FLAT, relief=[{"waves": [0.4, 0.8], "rms": 0.004, "from": 200, "to": 300, "ease": 10, "d": [-1.8, 0.2], "soft": 0.3}]))
assert rms(line(W, -1.0, 20, 199.9)[1]) == 0.0 and rms(line(W, -1.0, 300.1, 580)[1]) == 0.0 and rms(line(W, 0.3, 20, 580)[1]) == 0.0
assert abs(rms(line(W, -1.0, 212, 288)[1]) / 0.004 - 1) < 0.15 and 0.0 < rms(line(W, -1.0, 200, 205)[1]) < 0.002
G = course.Course(dict(FLAT, relief=[{"waves": [2, 4], "rms": 0.002}, {"gain": 2.0, "from": 300, "to": 400, "ease": 10}]))
assert abs(rms(line(G, 0.5, 315, 385)[1]) / rms(line(B, 0.5, 315, 385)[1]) - 2.0) < 1e-9 and np.array_equal(line(G, 0.5, 20, 290)[1], line(B, 0.5, 20, 290)[1])
rep = B.relief_report(d=[0.7, -0.7])
assert abs(rep['asked'][0]['found'][0] / 0.002 - 1) < 0.1 and rep['asked'][0]['waves'] == [2.0, 4.0] and rep['asked'][0]['rms'] == 0.002
s, z = line(B, 0.7, 0.0, 600.001)
assert abs(rep['over_1m'][0] - rms(z[20:] - z[:-20])) < 1e-9 and abs(rep['over_10m'][0] - rms(z[200:] - z[:-200])) < 1e-9
assert abs(sum(r[2][0] ** 2 for r in rep['bands']) / np.var(z) - 1) < 0.05                 # the bands of the report hold all of it
R = course.Course(WORN)
rep = R.relief_report(d=[0.75, -0.75])
assert 0.003 < rep['over_1m'][0] < 0.009 and 0.003 < rep['over_10m'][0] < 0.02 and len(rep['asked']) == 10
for b in rep['asked'][:4]:                                                       # (stretches with a gain of 1.7 and 0.5 are in it)
    assert abs(b['found'][0] / b['rms'] - 1) < 0.25, b
print('course relief: the worn track along its wheel paths (d = 0.75, -0.75): RMS of the change over 1 m %.1f, %.1f mm, over 10 m %.1f, %.1f mm; by '
      'wavelength %s' % (1e3 * rep['over_1m'][0], 1e3 * rep['over_1m'][1], 1e3 * rep['over_10m'][0], 1e3 * rep['over_10m'][1],
                         '; '.join('%g-%g m %.1f mm' % (a, b, 1e3 * f[0]) for a, b, f in rep['bands'])))
print('course relief: asked and found, mm: ' + '; '.join('%g-%g m %s %.2f %.2f' % (b['waves'][0], b['waves'][1], b['across'], 1e3 * b['rms'], 1e3 * b['found'][0])
                                                        for b in rep['asked']))

clock.append(time.time())
# 2. ruts, crown and crossfall along s
U = course.Course(dict(FLAT, relief=[{"ruts": [0.8, -0.75], "depth": 0.012, "width": 0.7, "wander": 0.06, "uneven": 0.3, "from": 100, "to": 500, "ease": 20}]))
s = np.arange(130.0, 470.0, 0.5)
dd = np.arange(-1.6, 1.6001, 0.01)
z = U.height(U._beside(np.repeat(s, len(dd)), np.tile(dd, len(s)))).reshape(len(s), len(dd)) - U.height(U._beside(s, 0.0 * s), level=True)[:, None]
left, right = dd[160 + z[:, 160:].argmin(axis=1)], dd[z[:, :160].argmin(axis=1)]
deep = -z.min(axis=1)
assert np.abs(left - 0.8).max() <= 0.0601 and np.abs(right + 0.75).max() <= 0.0601 and np.abs(left - 0.8).max() > 0.02, (left.min(), left.max())
assert 0.012 * 0.69 < deep.min() and deep.max() < 0.012 * 1.31 and deep.max() - deep.min() > 0.002, (deep.min(), deep.max())
assert np.abs(z[:, 160]).max() == 0.0 and rms(line(U, 0.8, 20, 99)[1]) == 0.0 and np.abs(z[:, [0, -1]]).max() == 0.0
half = np.abs(dd[160:][None, :] - left[:, None])[z[:, 160:] < 0].max()
assert 0.33 < half <= 0.3501, half
print('course relief: ruts asked at d = 0.80 and -0.75, 12 mm deep, 0.70 m wide: deepest lines at %.2f..%.2f and %.2f..%.2f, %.1f to %.1f mm deep, '
      'half width %.2f m, nothing at the centre line or before their stretch' % (left.min(), left.max(), right.min(), right.max(), 1e3 * deep.min(), 1e3 * deep.max(), half))
V = course.Course(dict(FLAT, crown=[[0, 0.03], [200, 0.03], [260, 0.0], [400, 0.0]], camber=[[0, 0.0], [400, 0.0], [460, 0.04]]))
fall = lambda s0, d: float(V.offset(s0, d, level=True)[2] - V.offset(s0, 0.0, level=True)[2])  # noqa: E731
assert abs(fall(100.0, 1.5) + 0.03 * (math.sqrt(1.5 ** 2 + 0.09) - 0.3)) < 1e-9 and abs(fall(100.0, -1.5) - fall(100.0, 1.5)) < 1e-12
assert abs(fall(330.0, 1.5)) < 1e-12 and abs(fall(520.0, 1.5) - 0.06) < 1e-9 and abs(fall(520.0, -1.5) + 0.06) < 1e-9
steps = np.abs(np.diff([fall(a, 1.5) for a in np.arange(180.0, 480.0, 0.25)]))
assert steps.max() < 3e-4, steps.max()                                           # the cross-section turns over smoothly along s

clock.append(time.time())
# 3. single features and their outlines
bare = course.Course({k: v for k, v in WORN.items() if k != 'features'})
feats = [f for f in R.features() if 'relief' not in f]                           # (the ruts of the relief are listed after them)
assert [f['kind'] for f in feats] == [f['kind'] for f in WORN['features']] and all(len(f['outline']) >= 1 for f in feats)
ruts = [f for f in R.features('ruts') if 'relief' in f]
assert len(ruts) == 1 and len(ruts[0]['outline']) == 2 and 0.004 < ruts[0]['holds'] < 0.02 and 0.1 < ruts[0]['wet_part'] < 0.6, (ruts[0]['holds'], ruts[0]['wet_part'])
for f in feats:
    for poly in f['outline']:
        poly = np.array(poly)
        assert poly.ndim == 2 and poly.shape[1] == 2 and len(poly) >= 4, f['kind']
        mid = poly.mean(axis=0)
        if f['kind'] in ('patch', 'pothole', 'cover', 'hump'):
            inner, outer = mid + 0.8 * (poly - mid), mid + 1.25 * (poly - mid) + 0.05 * np.sign(poly - mid)
            dh_in = R.height(R._beside(inner[:, 0], inner[:, 1])) - bare.height(bare._beside(inner[:, 0], inner[:, 1]))
            dh_out = R.height(R._beside(outer[:, 0], outer[:, 1])) - bare.height(bare._beside(outer[:, 0], outer[:, 1]))
            centre = float(R.height(R._beside(mid[0], mid[1])) - bare.height(bare._beside(mid[0], mid[1])))
            if f['kind'] != 'hump':                                              # (a hump fades towards its ends and is cut by the edge)
                assert np.abs(dh_in).min() > 1e-4, (f['kind'], np.abs(dh_in).min())
            near = 0.02 if f['kind'] == 'pothole' else 0.012                 # (a pothole's floor is broken: class D, 4 mm RMS)
            assert np.abs(dh_out).max() < 2.5e-3 and abs(centre - f['rise']) < near, (f['kind'], np.abs(dh_out).max(), centre, f['rise'])
at = lambda C, s0, d0: float(C.height(C._beside(s0, d0)))  # noqa: E731
P = course.Course(dict(FLAT, features=[{"kind": "patch", "s": 100, "d": 0.5, "size": [2.0, 1.2], "rise": 0.008, "edge": 0.02},
                                       {"kind": "pothole", "s": 120, "d": -0.5, "size": [0.8, 0.6], "depth": 0.05, "rim": 0.3, "floor": 0.6},
                                       {"kind": "cover", "s": 140, "d": 0.3}, {"kind": "edge", "s": 200, "to": 260, "side": "right", "depth": 0.04, "size": 0.3}]))
assert abs(at(P, 100, 0.5) - 0.008) < 1e-12 and abs(at(P, 100.99, 0.5) - 0.004) < 5e-4 and at(P, 101.0001, 0.5) == 0.0 and abs(at(P, 100.98, 0.5) - 0.008) < 1e-12
ang = np.linspace(0, 2 * math.pi, 400, endpoint=False)
fl = P.height(P._beside(120 + 0.4 * 0.55 * np.cos(ang) * 0.69, -0.5 + 0.3 * 0.55 * np.sin(ang) * 0.69))
assert np.abs(fl + 0.05).max() < 1e-12                                           # the floor is flat: 0.6 of the way to a rim that comes in to 0.7
rim = np.array(P.features('pothole')[0]['outline'][0])
rad = np.sqrt(((rim[:, 0] - 120) / 0.4) ** 2 + ((rim[:, 1] + 0.5) / 0.3) ** 2)
assert 0.7 <= rad.min() < 0.9 and 1.1 < rad.max() <= 1.3 and np.abs(P.height(P._beside(120 + 1.001 * (rim[:, 0] - 120), -0.5 + 1.001 * (rim[:, 1] + 0.5)))).max() == 0.0
assert np.abs(P.height(P._beside(120 + 0.97 * (rim[:, 0] - 120), -0.5 + 0.97 * (rim[:, 1] + 0.5)))).min() > 0.0
assert abs(at(P, 140, 0.3) + 0.012) < 1e-12 and P.kinds[int(P.kind(P._beside(140, 0.3)))] == 'metal' and P.kinds[int(P.kind(P._beside(140, 0.65)))] == 'asphalt'
eo = np.array(P.features('edge')[0]['outline'][0])
assert eo[:, 0].min() == 200.0 and abs(eo[:, 0].max() - 260.0) < 0.11 and -2.0 - 1e-9 <= eo[:, 1].min() and eo[:, 1].max() <= -1.7 + 1e-9 and eo[:, 1].max() > -1.75
s = np.arange(205.0, 255.0, 0.05)
z = P.height(P._beside(s, np.full(len(s), -1.95)))
assert z.min() < -0.035 and z.max() <= 0.0 and (z == 0.0).mean() > 0.05 and np.abs(P.height(P._beside(s, np.full(len(s), -1.65)))).max() == 0.0
assert np.abs(P.height(P._beside(s, np.full(len(s), 1.95)))).max() == 0.0          # the left edge was not asked for
print('course relief: a repair 8 mm proud behind a 2 cm edge; a pothole with a flat floor 50 mm down and a rim between %.2f and %.2f of its size; '
      'a metal cover 12 mm sunk; an edge eaten up to 0.30 m in, %.0f %% of 50 m bitten 5 cm inside the edge, %.0f mm down at most'
      % (rad.min(), rad.max(), 100 * (z < -0.001).mean(), -1e3 * z.min()))
D = course.Course({"seed": 4, "width": 4.0, "route": [{"straight": 200}], "kinds": {"asphalt": {"rough": "D"}}, "crown": 0.0,
                   "features": [{"kind": "patch", "s": 100, "size": [20, 3], "rise": 0.0, "rough": "A", "surface": "asphalt"}]})
short = lambda s0: rms((lambda z: z - np.convolve(z, np.ones(21) / 21, 'same'))(D.profile(s0, s0 + 8, 0.4, step=0.01)[1])[30:-30])  # noqa: E731
assert short(96.0) < 0.3 * short(40.0), (short(96.0), short(40.0))
print('course relief: waves shorter than 0.2 m on a class D road %.2f mm RMS, inside a repair of class A %.2f mm' % (1e3 * short(40.0), 1e3 * short(96.0)))
own = {}
for g in 'BD':                                                                   # what a feature's own class is in millimetres
    with_it = course.Course({"seed": 4, "width": 4.0, "route": [{"straight": 200}], "kinds": {"asphalt": {"rough": "A"}}, "crown": 0.0,
                             "features": [{"kind": "patch", "s": 100, "size": [20, 3], "rise": 0.0, "rough": g, "surface": "asphalt"}]})
    without = course.Course({"seed": 4, "width": 4.0, "route": [{"straight": 200}], "kinds": {"asphalt": {"rough": "A"}}, "crown": 0.0})
    q = with_it._beside(np.arange(92.0, 108.0, 0.01), np.full(1600, 0.4))
    scale = math.sqrt(course.ISO[g] / course.ISO['A'])
    own[g] = rms(with_it.height(q) - without.height(q)) * scale / (scale - 1.0)
assert 0.0005 < own['B'] < 0.002 and abs(own['D'] / own['B'] - 4.0) < 1e-6, own
print('course relief: the waves under 1 m of a feature that says "rough": class B %.1f mm RMS, class D %.1f mm' % (1e3 * own['B'], 1e3 * own['D']))

clock.append(time.time())
# 4. grades
s = np.linspace(0.0, R.length, 160001)
a = R.at(s)
want = 0.01 * s
was = 0.01
for a0, w, g in WORN['grades'][1:]:
    b = np.clip((s - a0) / w, 0.0, 1.0)
    want = want + (g - was) * w * (b ** 3 - b ** 4 / 2 + np.maximum((s - a0) / w - 1.0, 0.0))
    was = g
assert np.abs(a.pos[:, 2] - want).max() < 1e-6, np.abs(a.pos[:, 2] - want).max()
got = [float(R.at(v).grade) for v in (400.0, 500.0, 50.0)]
assert np.abs(np.array(got) - [0.05, -0.04, 0.01]).max() < 1e-7, got
vr = R.vertical_report(speed=30.0, step=0.25)
assert np.abs(np.diff(vr.curv)).max() < 1.2e-4 and abs(vr.curv.min() + 1.5 * 0.09 / 40) < 2e-5 and abs(vr.curv.max() - 1.5 * 0.075 / 55) < 2e-5, (np.abs(np.diff(vr.curv)).max(), vr.curv.min())
assert np.allclose(vr.accel, 900.0 * vr.curv) and abs(float(vr.s[vr.accel.argmin()]) - 440.0) < 0.5
assert len(vr.notes) >= 2 and vr.notes[0].startswith('foot at s = ') or vr.notes[0].startswith('crest at s = ')
crest = [n for n in vr.notes if n.startswith('crest at s = 440 m')]
assert crest and '0.31 g lighter at 30.0 m/s' in crest[0] and 'above %.1f m/s' % math.sqrt(9.81 / (1.5 * 0.09 / 40)) in crest[0], vr.notes
slow = R.vertical_report(speed=(np.array([0.0, 400.0, 440.0, 480.0, 800.0]), np.array([30.0, 30.0, 12.0, 30.0, 30.0])))
assert slow.accel.min() > 0.5 * vr.accel.min() and len(R.vertical_report().s) == int(R.length) + 1
print('course relief: grades %s: level line within %.0e m of the closed form; curvature between %.5f and %.5f per m, changing by at most %.1e between '
      'points 0.25 m apart' % (WORN['grades'], np.abs(a.pos[:, 2] - want).max(), vr.curv.min(), vr.curv.max(), np.abs(np.diff(vr.curv)).max()))
for n in vr.notes:
    print('course relief:   at 30 m/s: ' + n)

clock.append(time.time())
# 5. for a wheel
r = course._rand(5, 80000, 2)
worst = {}
for name, K in (('worn track', R), ('old lane', course.Course(OLD))):
    hw = np.interp(5 + r[:40000] * (K.length - 10), K._s, K._al[:, 0])
    ss, dd = 5 + r[:40000] * (K.length - 10), (2 * r[40000:] - 1) * (hw - 0.02)
    for way, ds, dv in (('along', 1.0, 0.0), ('across', 0.0, 1.0)):
        for e in (1e-4, 1e-5):
            h = [K.offset(ss + k * e * ds, dd + k * e * dv)[:, 2] for k in (-1, 0, 1)]
            worst[name, way, e] = float(np.abs((h[2] - h[1]) - (h[1] - h[0])).max() / e)
        assert worst[name, way, 1e-5] < 4e-3 and worst[name, way, 1e-5] < 0.3 * worst[name, way, 1e-4] + 1e-4, (name, way, worst)
print('course relief: on the road the slope changes across 0.01 mm by at most %.1e (along), %.1e (across) on the worn track and %.1e, %.1e on the old '
      'lane; a tenth of what it does across 0.1 mm: no crease' % (worst['worn track', 'along', 1e-5], worst['worn track', 'across', 1e-5],
                                                             worst['old lane', 'along', 1e-5], worst['old lane', 'across', 1e-5]))
H = course.Course(HAIR)
rr = course._rand(78, 2 * 60000, 3)
xy = H._beside(rr[:60000] * H.length, (2.0 * rr[60000:] - 1.0) * 6.5)
rr = course._rand(79, 3 * 60, 5)
big = {1e-3: 0.0, 1e-4: 0.0, 1e-5: 0.0}
for i in range(60):                                                              # the lines of course_numbers.py across the hairpins
    c, ang = xy[int(rr[3 * i] * len(xy))], rr[3 * i + 1] * 2 * math.pi
    way = np.array([math.cos(ang), math.sin(ang)])
    t = np.arange(-12.0, 12.0, 0.001)
    lv = H.height(c[None, :] + t[:, None] * way[None, :], level=True)
    st = np.abs(np.diff(lv))
    big[1e-3] = max(big[1e-3], float(st.max()))
    for j in np.argsort(st)[-3:]:                                                # round its largest changes again, ten and a hundred times finer
        for e in (1e-4, 1e-5):
            tt = t[j] + np.arange(-0.0005, 0.0015, e)
            big[e] = max(big[e], float(np.abs(np.diff(H.height(c[None, :] + tt[:, None] * way[None, :], level=True))).max()))
assert big[1e-5] < 2e-4 and big[1e-4] < 0.12 * big[1e-3] and big[1e-5] < 0.12 * big[1e-4], big
print('course relief: between the legs of hairpins the made level changes by at most %.2f mm over 1 mm, %.3f mm over 0.1 mm, %.4f mm over 0.01 mm: '
      'a slope of %.1f (the bank between two legs %.0f m apart in height), not a step' % (1e3 * big[1e-3], 1e3 * big[1e-4], 1e3 * big[1e-5], big[1e-3] / 1e-3,
                                                                                       abs(float(H.at(277.0).pos[2] - H.at(102.0).pos[2]))))
for name, K in (('worn track', R), ('old lane', course.Course(OLD))):
    out = []
    for d in (0.75, -0.75):
        s, z = K.profile(2.0, K.length - 2.0, d, step=30.0 / 480.0)
        d2 = np.abs(z[2:] - 2 * z[1:-1] + z[:-2])
        out.append('d = %+.2f: %.1f mm at s = %.0f (RMS %.2f mm)' % (d, 1e3 * d2.max(), s[1 + d2.argmax()], 1e3 * rms(d2)))
        assert d2.max() < 0.05
    print('course relief: %s, second difference of the height at 30 m/s and 480 a second (points 6.25 cm apart): %s' % (name, '; '.join(out)))

clock.append(time.time())
# 6. water, and what a mesh leaves out
ponds = course.ponds(R)
feat = {f.get('name') or '%s at %g' % (f['kind'], f['s']): f for f in feats}
found = {}
for p in ponds:
    o = np.array(p['outline'])
    assert len(p['quads']) >= 1 and p['quads'].max() < len(p['co']) and len(p['outline_xy']) == len(o), (len(p['quads']), len(p['outline_xy']), len(o))
    assert np.ptp(p['co'][:, 2]) < 0.03 + 0.004 * np.ptp(o[:, 0]), (np.ptp(p['co'][:, 2]), np.ptp(o[:, 0]))      # (in a rut it lies along the rut: under 0.4 %)
    assert p['depth'] >= 0.002 and (p['co'][:, 2] <= np.maximum(R.height(p['co']) + R.water(p['co']), R.height(p['co']) - 0.002) + 1e-9).all()
    inside = np.array(p['outline_xy']).mean(axis=0)
    for key, f in feat.items():
        if abs(o[:, 0].mean() - f['s']) < 1.5 and abs(o[:, 1].mean() - f.get('d', 0.0)) < 0.6 and f.get('water'):
            found[key] = p
for key in ('pothole at 203.5', 'pothole at 197.3', 'puddle'):
    p = found[key]
    f = feat[key]
    o = np.array(p['outline'])
    deep = float(R.water(R._beside(f['s'], f.get('d', 0.0))))
    ring = R.water(R._beside(f['s'] + 1.6 * (o[:, 0] - o[:, 0].mean()), f.get('d', 0.0) + 1.6 * (o[:, 1] - o[:, 1].mean())))
    wetp = R.water(p['co']) > 0.0
    assert 0.003 < deep <= f['water'] + 0.02 and np.ptp(p['co'][wetp, 2]) < 1e-9 and abs(p['depth'] - R.water(p['co']).max()) < 1e-12, (key, deep)
    assert (p['co'][~wetp, 2] <= R.height(p['co'][~wetp]) - 0.002 + 1e-9).all() and (p['co'][:, 2] <= p['level'] + 1e-12).all()
    assert abs(p['level'] - (float(R.height(R._beside(f['s'], f.get('d', 0.0)))) + deep)) < 1e-9          # the mirror lies at the water's level
    edge_w = R.water(np.array(p['outline_xy']))
    assert edge_w.max() < 0.004, (key, edge_w.max())                             # the outline runs where the water ends
ruts = [p for p in ponds if np.ptp(np.array(p['outline'])[:, 0]) > 3.0 and p not in found.values()]
assert len(ruts) >= 2 and all(150 <= np.array(p['outline'])[:, 0].min() and np.array(p['outline'])[:, 0].max() <= 420 for p in ruts)
wet = R.under(R._beside(np.arange(150.0, 420.0, 0.05), np.full(5400, 0.75)))
assert 0.02 < (wet.water > 0.001).mean() < 0.98 and wet.water.max() < 0.014 * 1.3 + 0.01 and R.kinds[int(wet.kind[wet.water.argmax()])] in ('water', 'asphalt')
dry = course.Course(dict(WORN, relief=[e for e in WORN['relief'] if 'ruts' not in e]))
assert float(dry.water(dry._beside(np.arange(150.0, 420.0, 0.05), np.full(5400, 0.75))).max()) == 0.0
print('course relief: %d ponds: water %.0f mm deep in a pothole of 45 mm, %.0f mm in one of 30 mm, %.0f mm in a hollow of 30 mm on the crown, each a flat piece of '
      'mesh whose outline has under 4 mm of water; %d strips in the ruts, wet along %.0f %% of the left one'
      % (len(ponds), 1e3 * float(R.water(R._beside(203.5, 0.35))), 1e3 * float(R.water(R._beside(197.3, 0.0))), 1e3 * float(R.water(R._beside(140.0, 0.0))),
         len(ruts), 100 * (wet.water > 0.001).mean()))
q = R._beside(190 + 30 * r[:20000], 1.7 * (2 * r[40000:60000] - 1))
full = R.height(q)
assert np.array_equal(R.height(q, cut=1e-6), full)
left_out = [rms(full - R.height(q, cut=c)) for c in (0.1, 0.2, 0.8, 3.2)]
assert 0.0 < left_out[0] < left_out[1] < left_out[2] < left_out[3], left_out
m = course.detail_maps(R, str(root / 'detail'), 195.0, 215.0, texel=0.02, cut=0.2)
for key, depth, colour in (('disp', 16, 0), ('normal', 8, 2)):
    head = open(m[key], 'rb').read(26)
    assert head[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB', head[16:26]) == (1000, 180, depth, colour), struct.unpack('>IIBB', head[16:26])
assert m['size'] == [1000, 180] and m['texel'] == 0.02 and 0.0 < m['rms'] < m['amp'] < 0.05
print('course relief: a mesh leaves out %.2f mm RMS at cut 0.1 m, %.2f at 0.2, %.2f at 0.8, %.2f at 3.2; detail maps of 20 m of road at 2 cm a texel: '
      '%d x %d, +-%.1f mm, %.2f mm RMS' % (1e3 * left_out[0], 1e3 * left_out[1], 1e3 * left_out[2], 1e3 * left_out[3], m['size'][0], m['size'][1], 1e3 * m['amp'], 1e3 * m['rms']))

clock.append(time.time())
# 7. the digest of all of it, and mistakes
R2 = course.Course(json.loads(json.dumps(WORN)))
rr = course._rand(77, 200000, 1)
P = np.stack([R._x.min() - 60 + rr[:100000] * (np.ptp(R._x) + 120), R._y.min() - 60 + rr[100000:] * (np.ptp(R._y) + 120)], axis=1)
P = np.concatenate([P, R._beside(rr[:60000] * R.length, (2 * rr[100000:160000] - 1) * 2.4)])     # and many on the road itself
u, u2 = R.under(P), R2.under(P)
for a, b in zip(u, u2):
    assert np.array_equal(a, b, equal_nan=True)
digest = hashlib.sha256(u.height.tobytes() + u.kind.tobytes() + np.nan_to_num(u.s).tobytes() + np.nan_to_num(u.d).tobytes() + u.grip.tobytes()
                        + u.water.tobytes() + R.height(P[-60000:], cut=0.2).tobytes()
                        + json.dumps([f['outline'] for f in feats]).encode() + R.vertical_report(speed=20.0).curv.tobytes()).hexdigest()[:20]
cpu = [ln.split(':')[1].strip() for ln in open('/proc/cpuinfo') if ln.startswith('model name')][:1]
print('course relief: digest of the worn track under 160000 points (height, kind, s, d, grip, water, the height a mesh gets, outlines, curvature) %s '
      '(numpy %s, %s)' % (digest, np.__version__, cpu))
assert digest == DIGEST, 'the ground differs from the one recorded: %s' % digest
assert np.array_equal(np.array([float(R.height(P[-1 - i])) for i in range(400)]), u.height[::-1][:400])       # one at a time, the same
bad = [({"relief": [{"waves": [3, 2], "rms": 0.001}]}, 'waves'), ({"relief": [{"waves": [2, 3], "rms": 0.001, "across": "both"}]}, 'across'),
       ({"relief": [{"rms": 0.001}]}, 'waves'), ({"relief": [{"waves": [2, 3], "ruts": 1.5}]}, 'one of'), ({"relief": [{"waves": [2, 3], "rsm": 1}]}, 'rsm'),
       ({"relief": {"waves": [2, 3]}}, 'list'), ({"grades": [[0, 0, 0.02], [100, 0, 0.05]]}, 'at least 1 m'), ({"grades": [[0, 10]]}, 'grades'),
       ({"grades": [[0, 0, 0.02]], "profile": [[0, 0], [100, 1]]}, 'profile'), ({"grades": [[0, 0, 0.02]], "route": [{"straight": 100, "grade": 0.01}]}, 'grades'),
       ({"crown": [[0, 0.5]]}, 'crown'), ({"features": [{"kind": "edge", "s": 10, "to": 5}]}, 'to'), ({"features": [{"kind": "pothole", "s": 10, "rim": 0.9}]}, 'rim'),
       ({"features": [{"kind": "patch", "s": 10, "rough": "Z"}]}, 'rough'), ({"relief": [{"ruts": 1.5, "depth": 2}]}, 'depth')]
for more, word in bad:
    try:
        course.Course(dict({"route": [{"straight": 100}]}, **more))
    except ValueError as e:
        assert str(e).startswith('course: ') and word in str(e), (more, str(e))
    else:
        raise AssertionError('accepted: %r' % (more,))
print('course relief: %d descriptions with a mistake refused, each with a sentence that names the key' % len(bad))

clock.append(time.time())
# 8. cost at a kilometre
KM = dict(WORN, route=WORN['route'] + [{"left": 40, "radius": 120}, {"straight": 160}])
t0 = time.time()
K = course.Course(KM)
t1 = time.time()
Q = K._beside(rr[:50000].repeat(20) * K.length, np.tile((2 * rr[100000:100020] - 1) * 1.7, 50000))
K.height(Q)
t2 = time.time()
K.under(Q)
t3 = time.time()
for _ in range(500):
    K.under(Q[:4])
t4 = time.time()
K.relief_report()
K.vertical_report()
t5 = time.time()
pp = course.ponds(K)
t6 = time.time()
parts = course.pieces(K, near=30.0)
t7 = time.time()
assert K.length > 1000 and t1 - t0 < 20 and t3 - t2 < 30 and t7 - t6 < 120
print('course relief: a route of %.0f m with %d columns of relief every %.3f m: built in %.2f s; a million points on the road: height %.2f s, under %.2f s; '
      'four points %.0f microseconds; both reports %.2f s; %d ponds %.2f s; the whole made ground as %d pieces with %d points %.1f s'
      % (K.length, K._rnc, 1.0 / K._rinv, t1 - t0, t2 - t1, t3 - t2, (t4 - t3) / 500 * 1e6, t5 - t4, len(pp), t6 - t5, len(parts), sum(len(p['co']) for p in parts), t7 - t6))
print('course relief: seconds per part ' + ' '.join('%.1f' % (b - a) for a, b in zip(clock, clock[1:])))
print('ok course_relief')
