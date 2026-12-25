# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""fitout.parts, fasteners: the built parts have the sizes of the table, the same part is one mesh however often it
is used, a row on a panel is one object of instances, and no part costs more triangles than its budget."""
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _fitout_util import blender, rows  # noqa: E402

BODY = r'''
def width(P, sides=None):
    """Smallest width of a set of points seen along Z (the across-flats size of a hexagon; the diameter of a disc)."""
    a = np.radians(np.arange(0, 180, 1.0))
    w = [np.ptp(P[:, 0] * math.cos(t) + P[:, 1] * math.sin(t)) for t in a]
    return min(w), max(w)

def metal(ob):
    """The points of a part without those of its dark lines (the line of a countersink lies round the head)."""
    keep = [i for i, m in enumerate(ob.data.materials) if 'shadow' not in m.name]
    idx = sorted({v for p in ob.data.polygons if p.material_index in keep for v in p.vertices})
    return co(ob)[idx]

for sz in ('M3', 'M4', 'M5', 'M6', 'M8', 'M10', 'M12', '#6', '#10', '1/4', '3/8', '1/2'):
    S = parts.size(sz)
    L = max(.02, 4 * S['d'])
    P = co(parts.bolt(sz, L, 'hex'))
    head, shank = P[P[:, 2] > 1e-5], P[P[:, 2] < -.3 * L]
    print('SIZE', sz, 'hex_af', width(head)[0], S['hex_af'], 'hex_h', head[:, 2].max(), S['hex_h'], 'thread', width(shank)[1], S['d'],
          'length', -P[:, 2].min(), L)
    P = co(parts.bolt(sz, 0, 'cap'))
    print('SIZE', sz, 'cap_d', width(P)[1], S['cap_d'], 'cap_h', P[:, 2].max(), S['d'])
    P = co(parts.bolt(sz, 0, 'button'))
    print('SIZE', sz, 'button_d', width(P)[1], S['button_d'], 'button_h', P[:, 2].max(), S['button_h'])
    print('SIZE', sz, 'csk_d', width(metal(parts.bolt(sz, 0, 'csk')))[1], S['csk_d'])
    P = co(parts.nut(sz))
    print('SIZE', sz, 'nut_af', width(P)[0], S['nut_af'], 'nut_h', np.ptp(P[:, 2]), S['nut_h'])
    P = co(parts.nut(sz, 'nyloc'))
    print('SIZE', sz, 'nyloc_h', np.ptp(P[:, 2]), S['nyloc_h'])
    P = co(parts.washer(sz))
    r = np.hypot(P[:, 0], P[:, 1])
    print('SIZE', sz, 'washer_bore', 2 * r.min(), S['washer'][0], 'washer_d', 2 * r.max(), S['washer'][1], 'washer_t', np.ptp(P[:, 2]), S['washer'][2])
for sz, (body, hd, hh) in parts.RIVETS.items():
    P = co(parts.rivet(sz))
    print('SIZE', sz, 'rivet_head', width(P)[1], hd)

# ---- the same part twice is one mesh; another size is another
a, b, c = parts.bolt('M6', .02), parts.bolt('M6', .02, at=(.1, 0, 0)), parts.bolt('M8', .02)
print('SHARED', int(a.data == b.data), int(a.data != c.data), int(parts.material('zinc') == parts.material('zinc')),
      int(a.data.materials[0].name.startswith('FIT_')))
panel = parts.plate((.4, .3), .003)
n0 = len(bpy.data.meshes)
row = parts.fasten(panel, 'edge', size='M5', head='button', spacing=.05)
n_inst, meshes = 0, set()
for i in bpy.context.evaluated_depsgraph_get().object_instances:    # (an instance is only valid while the loop is on it)
    if i.is_instance and i.parent and i.parent.original == row:
        n_inst += 1
        meshes.add(i.object.data.name)
print('ROW', row['fit_count'], n_inst, len(meshes), len(bpy.data.meshes) - n0, int(row.parent == panel))

# ---- what each part costs
def t(ob):
    return parts.tris(ob)
cost = [('bolt_hex_head', t(parts.bolt('M6', 0)), 250), ('bolt_cap_head', t(parts.bolt('M6', 0, 'cap')), 450), ('bolt_button_head', t(parts.bolt('M5', 0, 'button')), 600),
        ('bolt_csk_head', t(parts.bolt('M5', 0, 'csk')), 450), ('bolt_m6x20', t(parts.bolt('M6', .02)), 2500), ('bolt_lod1', t(parts.bolt('M6', .02, lod=1)), 400),
        ('bolt_lod2', t(parts.bolt('M6', .02, lod=2)), 150), ('screw_pan', t(parts.screw('M4', 0)), 600), ('nut', t(parts.nut('M6')), 500),
        ('nut_nyloc', t(parts.nut('M6', 'nyloc')), 800), ('washer', t(parts.washer('M6')), 450), ('rivet_pop', t(parts.rivet('4.0')), 500),
        ('rivet_solid', t(parts.rivet('4.0', 'solid')), 500), ('quarter_turn', t(parts.quarter_turn()), 900), ('clip_p', t(parts.clip('p', .01)), 2500),
        ('clip_saddle', t(parts.clip('saddle', .01)), 2500), ('clip_base', t(parts.clip('base', .01)), 2500), ('clip_tool', t(parts.clip('tool', .025)), 1500),
        ('clip_spring', t(parts.clip('spring', .005)), 400), ('clip_r', t(parts.clip('r', .008)), 1500), ('tie', t(parts.tie((0, 0, .5), radius=.008)), 900),
        ('plate_4_holes', t(parts.plate((.2, .12), holes=[(.08, .04, .006), (-.08, .04, .006), (.08, -.04, .006), (-.08, -.04, .006)])), 1500),
        ('bracket', t(parts.bracket()), 1500), ('tube_clamp', t(parts.tube_clamp((0, 0, 1), (1, 0, 0))), 3000)]
for name, n, budget in cost:
    print('COST', name, n, budget)
lods = [t(parts.bolt('M8', .03, lod=k)) for k in (0, 1, 2)]
print('LOD', *lods)
'''

out = blender(BODY)
n = 0
for r in rows(out, "SIZE "):
    for name, got, want in zip(r[1::3], r[2::3], r[3::3]):
        got, want = float(got), float(want)
        tol = .03 if name in ("thread", "csk_d", "button_h", "nut_af", "hex_af", "cap_d", "button_d", "rivet_head", "washer_bore") else .012
        assert abs(got - want) <= tol * want + 2e-5, "%s %s is %.3f mm, the table says %.3f mm" % (r[0], name, got * 1000, want * 1000)
        n += 1
assert n > 150, n
shared = rows(out, "SHARED ")[0]
assert shared == ["1", "1", "1", "1"], shared
count, inst, meshes, new, parented = map(int, rows(out, "ROW ")[0])
assert count == inst >= 20 and meshes == 1 and parented == 1, (count, inst, meshes)
assert new <= 2, "a row of %d fasteners added %d meshes" % (count, new)       # the fastener, and the points that carry it
print("triangles: " + ", ".join("%s %s" % (name, got) for name, got, _ in rows(out, "COST ")))
for name, got, budget in rows(out, "COST "):
    assert 0 < int(got) <= int(budget), "%s costs %s triangles, its budget is %s" % (name, got, budget)
a, b, c = map(int, rows(out, "LOD ")[0])
assert a > 2 * b > 2 * c > 0, (a, b, c)
print("M8 x 30 at lod 0, 1, 2: %d, %d, %d triangles" % (a, b, c))
print("fitout_sizes ok: %d sizes checked" % n)
