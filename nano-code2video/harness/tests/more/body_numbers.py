# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""closeup.hand without Blender: proportions, joint limits, grips fitted to objects, contact error, obstacles."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _body_util import asset, tree  # noqa: E402,F401

import numpy as np  # noqa: E402
from closeup import hand as H, seen, skin  # noqa: E402

ok, lines = H.selftest(verbose=False)
bad = [l for l in lines if l.startswith("FAIL")]
assert ok and not bad, "\n".join(bad)
assert len(lines) > 60, len(lines)

h = H.Hand()
# the stated numbers are the ones the hand is checked against, and a wrong hand is caught by them
pr = h.proportions()
assert set(pr) == set(H.PROPORTIONS)
slit = H.Hand()
keep = slit.loop_vert.copy()
k, cut = 0, 0
a = int(np.argmin(np.linalg.norm(slit.V - 0.5 * (slit.head[slit.ix["thumb.2"]] + slit.head[slit.ix["index.1"]]), axis=1)))
near = set(np.where(np.linalg.norm(slit.V - slit.V[a], axis=1) < 0.022)[0].tolist())
lv, fl = [], []
for n in slit.face_len:                       # cut the web between thumb and index away
    f = keep[k:k + n]
    k += n
    if all(int(v) in near for v in f):
        cut += 1
        continue
    lv.extend(f.tolist())
    fl.append(n)
slit.loop_vert, slit.face_len = np.array(lv), np.array(fl)
assert cut > 3 and not slit.closed(), "a hand with the web cut out must not count as one closed skin"

# what a viewer sees: the hand is inside every range, and the hand that judges refused (the asset as extracted,
# with its own rig) is not: the recorded numbers of that round are what it still measures
now, then = seen.shape(h), seen.shape(H.Hand(anatomy=False))
assert not seen.failures(now, seen.SHAPE), seen.failures(now, seen.SHAPE)
refused = seen.failures(then, seen.SHAPE)
for item in ("thumb base bone / hand length", "ball of the thumb that goes with the thumb", "thumb width / index width (joints)",
             "free thumb / thumb width", "finger width, last joint / middle joint", "finger width, middle joint / shaft"):
    assert any(r.startswith(item) for r in refused), (item, refused)
    lo, hi, why = seen.SHAPE[item]
    assert len(why) > 30, "every range says where it comes from"
for k, v in then.items():
    assert abs(v - seen.FIRST_ROUND[k]) < 0.015, (k, v, seen.FIRST_ROUND[k])
# a thumb opened wider than its web allows is reported and counts against the fit, and so does a hand that
# only touches: without the press there is no patch to see
wide = h.matrices({"thumb": (-30, 40, 0, 0, 0)})
assert h.thumb_open(wide) > H.LIMITS["thumb_open"][1], h.thumb_open(wide)
assert any("off the index" in r for r in seen.failures(seen.posed(h, pose={"thumb": (-30, 40, 0, 0, 0)}), seen.POSED))
table = H.Plane((0, 0, 0), (0, 0, 1))
light = H.fit(h, "flat", table, root=H.stand(h, "flat", table, (-1, 0, 0)), press=0.0002)
firm = H.fit(h, "flat", table, root=H.stand(h, "flat", table, (-1, 0, 0)))
assert any("contact patch" in r for r in seen.failures(seen.posed(h, light), seen.POSED)), seen.posed(h, light)
assert not seen.failures(seen.posed(h, firm), seen.POSED) and firm.patch > 2 * seen.posed(h, light)["contact patch / least to see (pressing pads)"]
for f in (light, firm):
    assert f.limits_ok and f.open <= H.LIMITS["thumb_open"][1]
# the nails in the baked skin: every digit shows a plate on the back of its fingertip, and maps that lost one
# (the thumb's, as on the cards of the second judged round) are named
maps = skin.bake(h, res=512)
nails = seen.painted(h, maps)
assert not seen.failures(nails, seen.PAINTED), (seen.failures(nails, seen.PAINTED), nails)
covered, _, bone = skin.raster(h, 512)
lost = dict(maps, mask=maps["mask"].copy())
lost["mask"][..., 0][covered & (bone == h.ix["thumb.3"])] = 0.0
assert any("least digit" in r for r in seen.failures(seen.painted(h, lost), seen.PAINTED)), seen.painted(h, lost)
print("seen: nail plate over fingertip breadth squared %s" % nails["nails"])
print("seen: the refused hand is outside %d of %d ranges; touching lays %.0f mm2 under the smallest pad, pressing %.0f mm2"
      % (len(refused), len(seen.SHAPE), min(light.patches[d] for d in ("index", "middle", "ring", "little")) * 1e6,
         min(firm.patches[d] for d in ("index", "middle", "ring", "little")) * 1e6))

# joint limits: a pose outside them is clamped and reported
full, notes = h.clamp({"index": (140, 0, 150, 120), "thumb": (0, 0, 0, 0, -60), "wrist": (120, 0)})
assert len(notes) == 5 and full["index"][0] == 90 and full["index"][2] == 110 and full["thumb"][4] == -15, (full, notes)
try:
    h.clamp({"pinky": (0, 0, 0, 0)})
    raise SystemExit("an unknown pose entry must be refused")
except KeyError:
    pass

# scale and side come from the caller; the look of the hand in its own frame does not change
big = H.Hand(length=0.20, side="R")
assert abs(big.length - 0.20) < 1e-9 and abs(big.proportions()["index / middle"] - pr["index / middle"]) < 1e-9
assert big.rest_vertices()[:, 1].max() > -h.rest_vertices()[:, 1].min() * 1.1     # mirrored and larger

# a grip is refused for a thing it is not made for, and a missing asset is an error, not a made-up hand
try:
    H.fit(h, "flat", H.Cylinder((0, 0, 0), (0, 0, 1), 0.01, 0.1))
    raise SystemExit("flat on a cylinder must be refused")
except ValueError:
    pass
os.environ["C2V_CLOSEUP_HAND"] = "/nonexistent/hand.npz"
home = os.environ.get("HOME")
os.environ["HOME"] = "/nonexistent"
try:
    H.Hand()
    raise SystemExit("a missing asset must raise")
except FileNotFoundError as e:
    assert "Do not model a hand" in str(e)
finally:
    os.environ["C2V_CLOSEUP_HAND"] = str(asset)
    if home is not None:
        os.environ["HOME"] = home

# an obstacle next to the thing (the panel a knob sits on) keeps the other fingers out of it
knob = H.Cylinder((0, 0, 0.25), (0, -1, 0), 0.012, 0.03)
panel = H.Plane((0, 0.015, 0.25), (0, -1, 0))
r0 = H.stand(h, "pinch", knob, (-0.25, -1, -0.25))
free = H.fit(h, "pinch", knob, root=r0)
kept = H.fit(h, "pinch", knob, root=r0, avoid=[panel])
S = h.skin(h.matrices(free.pose, free.root))
S2 = h.skin(h.matrices(kept.pose, kept.root))
assert kept.error < 0.0003 and -panel.sdf(S2).min() < 0.0005, kept.line()
print("panel: skin inside it without the obstacle %.1f mm, with it %.2f mm" % (max(0, -panel.sdf(S).min()) * 1e3, max(0, -panel.sdf(S2).min()) * 1e3))

# following a thing that moves keeps every contact on it (a pen dragged 3 cm with the hand)
pen_a = H.unit((-0.22, -0.38, 0.9))
pen = H.Cylinder(pen_a * 0.07, pen_a, 0.004, 0.14)
paper = H.Plane((0, 0, 0), (0, 0, 1))
f0 = H.fit(h, "tripod", pen, root=H.stand(h, "tripod", pen, (-0.45, -1, 0.35), pen_a * 0.032), avoid=[paper])
assert f0.error < 0.0003 and f0.depth < 0.001 and len(f0.marks) == 3, f0.line()
moves = [H.rigid((0.005 * k, 0.002 * k, 0)) for k in range(1, 7)]
fits, worst = H.follow(h, f0, moves, move_root=True)
assert len(fits) == 7 and worst < 0.0003, worst
assert all(f.limits_ok for f in fits)
print("body_numbers: %d self-test lines ok, pen dragged with largest contact error %.3f mm" % (len(lines), worst * 1e3))
