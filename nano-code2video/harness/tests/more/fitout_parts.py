# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""fitout.parts, the rest: frames, sheet, soft goods and bought things build, stay under their triangle budgets,
have the size asked for, give every real material its own named slot, and a strap goes through each kind of buckle.
The card is short enough and points to its two neighbours."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _fitout_util import blender, rows, tree  # noqa: E402

BODY = r'''
def say(name, ob, budget, size=None):
    V = co(ob)
    ext = V.max(0) - V.min(0)
    mats = [m.name for m in ob.data.materials]
    print('PART', name, parts.tris(ob), budget, int(all(m.startswith('FIT_') for m in mats)), len(mats), len(set(mats)),
          *(['%.4f' % x for x in ext] + ['%.4f' % x for x in (size or (0, 0, 0))]))

# ---- frames and sheet
nodes = dict(a=(0, 0, 0), b=(0, 0, .5), c=(.6, 0, .5), d=(.6, 0, 0), e=(0, .3, .5), f=(.3, 0, .5), g=(.3, 0, .2))
fr = parts.tube_frame(nodes, [('a', 'b', 'c', 'd'), ('b', 'e'), ('f', 'g')], .038, finish='bare', feet=('a', 'd'), gussets=[('b', 'a', 'c')],
                      tabs=[((.45, 0, .5), (0, 0, 1))], name='round')
say('frame_round_bare', fr, 90000, (.6 + .10, .3 + .05 + .005, .5 + .019 + .04))       # feet, a plug, the tab
fs = parts.tube_frame(nodes, [('a', 'b'), ('b', 'c'), ('c', 'd')], .025, section='square', finish='paint', color='yellow', feet=('a', 'd'), name='square')
say('frame_square', fs, 30000)
print('WELDS', len(json.loads(fr['fit_members'])), int('weld' in ' '.join(m.name for m in fr.data.materials)), int(fr.data.attributes.get('fit_heat') is not None))
c, ax, r = parts.on_tube(fr, (.3, 0, .52))
print('ONTUBE', float(np.linalg.norm(np.array(c) - np.array([.3, 0, .5]))), abs(float(np.dot(ax, (1, 0, 0)))), r)
say('tube_clamp', parts.tube_clamp(c, ax, .038), 3000)
say('padding', parts.padding([(0, 0, .1), (0, 0, .4)], .038), 9000)
say('plate_swaged', parts.plate((.22, .14), .003, holes=[(-.06, 0, .05, 'swage'), (.06, 0, .05, 'swage'), (0, .045, .012)]), 3000, (.22, .14, 0))
say('bracket_z', parts.bracket((.03, .04, .03), (90, -90), width=.025), 2500)
say('sheet_ribs', parts.sheet((.30, .20), ribs=3), 60000, (.30, .20, 0))

# ---- soft goods
kinds = ('cam', 'ladder', 'slide', 'side', 'latch', 'rotary')
for i, k in enumerate(kinds):
    bk = parts.buckle(k, .038, at=(i * .5, 0, 0))
    say('buckle_' + k, bk, 2500)
    s = parts.strap([((i * .5 - .25, 0, 0), (0, 0, 1))], .038, ends=('bracket', bk), floor=0.0, name='strap_' + k)
    V = co(s)
    near = float(np.linalg.norm(V - np.array([i * .5, 0, 0]), axis=1).min())
    print('THROUGH', k, near, float(V[:, 2].min()), s['fit_tris'], s['fit_length'])
box = bpy.data.objects.new('box', bpy.data.meshes.new('box'))
import bmesh
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(box.data); bm.free()
bpy.context.scene.collection.objects.link(box)
box.scale, box.location = (.2, .3, .2), (0, 2, .1)
bpy.context.view_layer.update()
s = parts.strap([((-.2, 2, 0), (0, 0, 1)), (-.11, 2, .21), (.11, 2, .21), ((.2, 2, 0), (0, 0, 1))], .05, ends=('bracket', 'bracket'), over=[box], name='over')
P = np.array(json.loads(s['fit_path']))
inside = (np.abs(P[:, 0]) < .099) & (P[:, 2] < .199)
print('OVER', int(inside.sum()), float(P[:, 2].max()), s['fit_tris'])
say('pad', parts.pad((.3, .2), .03, piping=True, seam_color='white'), 7000, (.3, .2, .036))
say('pad_plain', parts.pad((.3, .2), .03), 2000, (.3, .2, .036))
say('seam_100mm', parts.seam([(0, 3, 0), (.1, 3, 0)], rows=2), 2500)
say('zipper_100mm', parts.zipper([(0, 3.1, 0), (.1, 3.1, 0)]), 2000)
say('hook_loop', parts.hook_loop(), 1500, (.05, .025, 0))
nt = parts.net((.4, .3), [box], at=(0, 2, 0))
say('net', nt, 25000)
print('NET', float(co(nt)[:, 2].max()))
say('pocket', parts.net((.16, .14), at=(1, 2, 0), solid=True), 9000)
say('cover', parts.cover([box], floor=0.0), 60000)

# ---- bought things
for i, k in enumerate(sorted(parts._STOCK)):
    say('stock_' + k, parts.stock(k, at=(i * .3, 5, 0)), 9000)
g = parts.stock('gas_strut', at=(0, 6, 0), to=(.2, 6, .2))
V = co(g)
print('STRUT', float(np.linalg.norm(V - np.array([.2, 6, .2]), axis=1).min()), float(np.ptp(V @ np.array([.7071, 0, .7071]))))
a, b = parts.stock('hinge', at=(0, 7, 0)), parts.stock('hinge', at=(1, 7, 0))
print('SHARED', int(a.data == b.data))
kinds = set(parts.kinds())
print('KINDS', len(kinds), int(all(parts.material(k)['fit_kind'] == k for k in kinds)))

# ---- a countersunk screw in a real countersink, padding with a flat face, a sealed seam, printed marks, a hand-laid loom
pc = parts.plate((.10, .04), .004, holes=[(-.03, 0, .0052, 'csk'), (.03, 0, .0052, 'csk')], at=(0, 8, .002))
say('plate_csk', pc, 1500, (.10, .04, 0))
row = parts.fasten(pc, [(-.03, 0), (.03, 0)], size='M5', head='csk', sunk=True, wander_mm=0, seat_mm=0, tilt_deg=0)
sunk, proud = parts.bolt('M5', 0, 'csk', sunk=True), parts.bolt('M5', 0, 'csk')
# (where the renderer has the screws: the instances themselves)
zs = [i.matrix_world.translation.z for i in bpy.context.evaluated_depsgraph_get().object_instances
      if i.is_instance and i.parent and i.parent.original == row]
print('CSK', len(zs), float(max(zs)), float(co(sunk)[:, 2].max()), float(co(proud)[:, 2].max()),
      float(co(sunk)[:, 2].min()), float(co(pc)[:, 2].max()))
pa = parts.padding([(0, 9, .1), (0, 9, .4)], .045, section='arch', side=(1, 0, 0))
say('padding_arch', pa, 12000)
V = co(pa)
print('ARCH', float(np.ptp(V[:, 1])), float(V[:, 0].max()), float(V[:, 0].min()))
say('sealer_300mm', parts.sealer([(0, 10, 0), (.3, 10, 0)]), 6000)
mk = parts.mark('sticker', ['MAX 5 KG', 'KEEP CLEAR'], header='CAUTION', at=(0, 11, 0), size=(.06, .04))
V = co(mk)
print('MARK', int(parts._panels() is not None), float(np.ptp(V[:, 0])), float(np.ptp(V[:, 1])), parts.tris(mk))
wm = parts.mark('wrap', 'SERVICE DUE 2028', around=.1, at=(0, 12, .2), axis=(0, 0, 1), normal=(0, -1, 0), size=(.08, .05))
V = co(wm)
print('WRAP', float(np.abs(np.hypot(V[:, 0], V[:, 1] - 12) - .0503).max()), float(np.ptp(V[:, 2])))
even = parts.loom([(0, 13, .2), (.3, 13, .2)], wires=9, slack=0.0, lay=0.0, name='even')
hand = parts.loom([(0, 13.2, .2), (.3, 13.2, .2)], wires=9, slack=0.0, name='hand')
say('loom_ties_300mm', parts.loom([(0, 13.4, .2), (.3, 13.4, .2)], wires=9, slack=0.0, wrap='ties', name='tied'), 27000)
ve, vh = co(even), co(hand)
# (the call another package makes for a strap in a hand: keywords only, one mesh back)
op = parts.strap(path=[((0, 14, 0), (0, 0, 1)), ((.3, 14, 0), (0, 0, 1))], width=0.048, thickness=0.0022, ends=("cut", "cut"), name='held', collection=None)
print('OPSTRAP', op.type, len(op.children), float(np.ptp(co(op)[:, 1])), op['fit_tris'])
print('LAY', len(ve), len(vh), float(np.hypot(ve[:, 1] - 13, ve[:, 2] - .2).max()), float(np.hypot(vh[:, 1] - 13.2, vh[:, 2] - .2).max()),
      even['fit_tris'], hand['fit_tris'])
'''

out = blender(BODY)
print("triangles: " + ", ".join("%s %s" % (r[0], r[1]) for r in rows(out, "PART ")))
n = 0
for r in rows(out, "PART "):
    name, tris, budget, named, slots, distinct = r[0], int(r[1]), int(r[2]), r[3], int(r[4]), int(r[5])
    ext, size = [float(x) for x in r[6:9]], [float(x) for x in r[9:12]]
    assert 0 < tris <= budget, "%s costs %d triangles, its budget is %d" % (name, tris, budget)
    assert named == "1" and slots == distinct >= 1, "%s: material slots %d, distinct %d, named by the kit %s" % (name, slots, distinct, named)
    for e, s in zip(ext, size):
        assert s == 0 or abs(e - s) <= .06 * s + .004, "%s measures %s, asked %s" % (name, ext, size)
    n += 1
assert n >= 38, n
members, weld, heat = map(int, rows(out, "WELDS ")[0])
assert members == 3 and weld == 1 and heat == 1, (members, weld, heat)
off, along, r = map(float, rows(out, "ONTUBE ")[0])
assert off < 1e-3 and along > .999 and abs(r - .019) < 1e-4, (off, along, r)
thr = rows(out, "THROUGH ")
assert len(thr) == 6
for k, near, low, tris, length in thr:
    assert float(near) < .06, "the strap ends %.0f mm from its %s buckle" % (float(near) * 1000, k)
    assert float(low) > -.0125, "the strap through the %s buckle dips %.1f mm under the floor" % (k, -float(low) * 1000)
    assert 0 < int(tris) < 15000 and float(length) > .2, (k, tris, length)
inside, top, tris = rows(out, "OVER ")[0]
# (its path is given 10 mm clear of the box's corners, and a strap pulled tight still bows a little between them)
assert int(inside) == 0 and .2 < float(top) < .23, "the strap over the box: %s points inside, top %s" % (inside, top)
assert .2 < float(rows(out, "NET ")[0][0]) < .22
near, length = map(float, rows(out, "STRUT ")[0])
assert near < .012 and abs(length - .2828) < .03, (near, length)
assert rows(out, "SHARED ")[0] == ["1"]
nk, ok = rows(out, "KINDS ")[0]
assert int(nk) >= 38 and ok == "1"
count, z_row, top_sunk, top_proud, low_sunk, z_plate = map(float, rows(out, "CSK ")[0])
assert count == 2 and abs(z_row - z_plate) < 1e-4, "the screws of a countersunk plate are not in its holes (%s at %s, plate %s)" % (count, z_row, z_plate)
assert -3e-4 < top_sunk <= 0 < top_proud and low_sunk < -.002, "a sunk head must end under the surface, a plain one above it: %s %s" % (top_sunk, top_proud)
wide, x1, x0 = map(float, rows(out, "ARCH ")[0])
assert .070 <= wide <= .084 and x1 > .045 and x0 > -.035, "arch padding on a 45 mm tube: %s wide, from %s to %s" % (wide, x0, x1)
typed, mw, mh, mtris = rows(out, "MARK ")[0]
assert abs(float(mw) - .06) < .012 and abs(float(mh) - .04) < .010 and 0 < int(mtris) < 5000, "a 60 x 40 mm sticker measures %s x %s" % (mw, mh)
off, high = map(float, rows(out, "WRAP ")[0])
assert off < .0012 and abs(high - .05) < .012, "a wound label leaves its cylinder by %.2f mm or is %s high" % (off * 1000, high)
n_e, n_h, thick_e, thick_h, tris_e, tris_h = map(float, rows(out, "LAY ")[0])
assert n_e == n_h and thick_h > thick_e + .0008, "a hand-laid loom must have the even one's mesh and stand out further where a wire crosses (%s, %s; %s, %s)" % (
    n_e, n_h, thick_e, thick_h)
assert tris_h == tris_e < 60000 * .3, (tris_e, tris_h)
kind, kids, wide, otris = rows(out, "OPSTRAP ")[0]
assert kind == "MESH" and kids == "0" and abs(float(wide) - .048) < .003 and 0 < int(otris) < 6000, "a strap asked for by keywords: %s" % rows(out, "OPSTRAP ")[0]

card = (tree / "kit" / "cards" / "fitout.md").read_text()
assert len(card.splitlines()) < 70, "the card has %d lines" % len(card.splitlines())
for word in ("~/kit/fitout/CARD_panels.md", "~/kit/fitout/CARD_wear.md", "parts.fasten", "parts.tube_frame", "parts.cable", "parts.strap", "parts.stock",
             "parts.swing", "parts.mark"):
    assert word in card, "the card does not mention %s" % word
print("fitout_parts ok: %d parts under budget; marks %s" % (n, "set in type by panels" if typed == "1" else "blank (no panels module in this tree)"))
