# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One ground for every reader (kit/course.py): what the second review found (B1, M1, M6, M8 of that review) and what
the decision on one ground asks of the course: the water it reports and refuses, the keys a feature reads, a closed
lap, the paving's block and what a paving writes back (ruts whose depth and width change, an edge by a line, a
deposit), a part and a material slot per kind on every object, and fine ground that goes with a camera. No GPU.

    python3 course_ground.py TREE

Every check runs, whatever the one before it did; the program ends with 1 if any failed.
"""
import math
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import blend, root, tree  # noqa: E402
import numpy as np  # noqa: E402
sys.path.insert(0, str(tree / 'kit'))
import course  # noqa: E402

failed = []


def check(fn):
    try:
        said = fn()
        print('course ground: %s: %s' % (fn.__name__.replace('_', ' ', 1), said))
    except Exception as e:                                   # (an old tree lacks what a check asks for: that is a failure of that check)
        failed.append(fn.__name__)
        last = traceback.extract_tb(e.__traceback__)[-1]
        print('FAIL %s: %s: %s (line %d)' % (fn.__name__, type(e).__name__, str(e)[:600], last.lineno))
    return fn


def refused(spec, word):
    try:
        course.Course(spec)
    except ValueError as e:
        assert str(e).startswith('course: ') and word in str(e), (word, str(e))
        return str(e)
    raise AssertionError('accepted: %r' % (spec,))


LANE = {"seed": 3, "width": 4.2, "route": [{"straight": 60}, {"right": 70, "radius": 40}, {"crest": 1.0, "over": 40}, {"left": 100, "radius": 22, "grade": 0.05}, {"straight": 60}],
        "sides": {"left": [{"verge": 1.2}, {"ditch": 1.4, "depth": 0.35}], "right": [{"verge": 0.8}, {"bank": 1.2, "rise": 0.7}]},
        "along": [{"from": 100, "to": 120, "kind": "gravel"}], "features": [{"kind": "pothole", "s": 30, "d": 0.5}], "ground": {"hills": 10, "far": 120},
        "kinds": {"asphalt": {"rough": "D"}}}
HAIR = {"seed": 9, "width": 3.4, "surface": "gravel", "heading": 10,
        "route": [{"straight": 60, "grade": 0.069}, {"left": 160, "radius": 8, "width": 4.6}, {"straight": 60, "width": 3.4}, {"right": 160, "radius": 8}, {"straight": 50}],
        "ground": {"fall": [0.0, 0.4], "hills": 4, "blend": 5, "far": 100},
        "sides": {"left": [{"verge": 0.5}, {"ditch": 0.8, "depth": 0.25}], "right": [{"verge": 0.5}, {"drop": 1.5}]}}


def faces(C, parts, sun):
    """The road's triangles against the normals that mesh() hands over for their corners: degrees between the two
    (rms), and how many triangles the two put on different sides of a low sun."""
    tilt, wrong, n = [], 0, 0
    for p in parts:
        if p['part'] != 'road':
            continue
        co, t = p['co'], np.concatenate([p['quads'][:, [0, 1, 2]], p['quads'][:, [0, 2, 3]], p['tris']])
        ng = np.cross(co[t[:, 1]] - co[t[:, 0]], co[t[:, 2]] - co[t[:, 0]])
        ng /= np.sqrt((ng * ng).sum(axis=1))[:, None]
        nm = C.normal(co, step=p['step'], cut=p['cut'])[t].mean(axis=1)
        nm /= np.sqrt((nm * nm).sum(axis=1))[:, None]
        tilt.append(np.degrees(np.arccos(np.clip((ng * nm).sum(axis=1), -1.0, 1.0))))
        wrong += int((((ng * sun).sum(axis=1) > 0.0) != ((nm * sun).sum(axis=1) > 0.0)).sum())
        n += len(t)
    a = np.concatenate(tilt)
    return float(np.sqrt((a * a).mean())), wrong, n


@check
def B1_faces_and_their_normals():
    e, az = math.radians(4.0), math.radians(250.0)           # a sun low enough to graze a rough road: which side of it is a face on?
    sun = np.array([math.cos(e) * math.cos(az), math.cos(e) * math.sin(az), math.sin(e)])
    got = {}
    for name, spec, kw in (('lane', LANE, dict(near=20.0, piece=40.0)), ('hairpins', HAIR, dict(near=20.0, piece=40.0, fine=0.125, coarse=0.5))):
        C = course.Course(spec)
        got[name] = [faces(C, course.pieces(C, whole=whole, **kw), sun) for whole in (True, False)]
    (every, usual), (hevery, husual) = got['lane'], got['hairpins']
    assert usual[0] < 1.5 and every[0] > 2.0, 'a class D lane: faces and normals %.2f degrees apart, %.2f with every wave' % (usual[0], every[0])
    assert husual[0] < 0.6 * hevery[0] and husual[1] * 2 <= hevery[1] + 3, (husual, hevery)
    return ('a class D lane meshed at 0.1 m: faces and the normals handed over lie %.2f degrees apart (rms), %.2f when every wave is put into '
            'the points; gravel hairpins at 0.125 m: %.2f against %.2f degrees, and of %d triangles %d against %d lie on the other side of a '
            'sun 4 degrees up than their normals say' % (usual[0], every[0], husual[0], hevery[0], husual[2], husual[1], hevery[1]))


FLAT = dict(route=[dict(straight=120)], width=8, crown=0, kinds=dict(asphalt=dict(rough='C')))


@check
def M1_one_water():
    H = course.Course(dict(FLAT, features=[dict(kind='hollow', s=30, d=-0.9, size=[6, 1.6], depth=.05, water=.08, name='pond')]))
    f = H.features('hollow')[0]
    a = np.arange(40000) * (2 * math.pi / 40000)             # the outline, walked in steps of half a millimetre
    ring = np.stack([f['at'][0] + 3.0 * np.cos(a), f['at'][1] + 0.8 * np.sin(a)], axis=1)
    brim = float(H.height(ring).min())
    assert f['water'] == .08 and 0.0 < brim - f['level'] < 0.003, 'the level %.4f m against the lowest place of the rim %.4f m' % (f['level'], brim)
    assert float(H.water(ring).max()) == 0.0 and abs(float(H.water(f['at'])) - f['holds']) < 1e-12 and 0.02 < f['holds'] < .08
    inner = np.stack([f['at'][0] + 2.97 * np.cos(a), f['at'][1] + 0.792 * np.sin(a)], axis=1)
    made = course.ponds(H)                                   # one sheet for the one hollow, and none for water that is nowhere deeper than `least`
    assert len(made) == 1 and abs(made[0]['depth'] - f['holds']) < 0.03, [p['depth'] for p in made]
    assert len(course.ponds(H, least=made[0]['depth'])) == 0 and len(course.ponds(H, least=made[0]['depth'] - 1e-6)) == 1
    assert float(H.water(inner).max()) < 0.004, 'a wall of water %.1f mm high just inside the outline' % (1e3 * float(H.water(inner).max()))
    said = refused(dict(route=[dict(straight=120, grade=.05)], features=[dict(kind='hollow', s=30, size=[2, 2], depth=.03, water=.02)]), 'features[0].water')
    two = refused(dict(route=[dict(straight=120, grade=.05)], features=[dict(kind='hollow', s=30, size=[2, 2], depth=.03, water=.02),
                                                                        dict(kind='hump', s=50), dict(kind='hollow', s=70, size=[2, 2], depth=.03, water=.02)]), 'features[2].water')
    assert 'features[0].water' in two and 'features[1]' not in two      # every dry place in the one sentence
    R = course.Course(dict(FLAT, features=[dict(kind='ruts', s=45, to=75, depth=.02, water=.015)]))
    r = R.features('ruts')[0]
    wet = R.water(np.array([[60.0, 0.75], [60.0, -0.75], [60.0, 0.0], [30.0, 0.75]]))
    assert wet[0] > 0.005 and wet[1] > 0.005 and wet[2] == 0.0 and wet[3] == 0.0 and r['holds'] > 0.01 and r['wet_part'] > 0.8 and len(r['outline']) == 2, (wet, r['holds'])
    refused(dict(route=[dict(straight=120, grade=.05)], features=[dict(kind='ruts', s=45, to=75, depth=.02, water=.015)]), 'features[0].water')
    T = course.Course(dict(FLAT, relief=[dict(ruts=1.5, depth=.012, water=.01, wander=0, **{'from': 20, 'to': 90})]))    # (straight ruts: the rim is where it says)
    t = T.features('ruts')[0]
    assert t['relief'] == 0 and len(t['outline']) == 2 and 0.002 < t['holds'] < .02 and t['size'][0] > 60, t['holds']
    a = np.arange(20.0, 90.0, 0.01)                         # no wall at a rut's rim: the depth passes the rim without a step
    for off in (0.75, -0.75):                               # (it laps over it where the surface dips) and ends on the ground just outside
        for side in (0.35, -0.35):
            within, beyond = (T.water(T._beside(a, np.full(len(a), off + k * side))) for k in (0.997, 1.003))
            step = float(np.abs(within - beyond).max())
            assert step < 0.001, 'a step of %.1f mm in the water across the rim of a rut' % (1e3 * step)
            assert float(T.water(T._beside(a, np.full(len(a), off + side + math.copysign(0.15, side)))).max()) == 0.0
    puddle = dict(route=[dict(straight=120)], width=6, features=[dict(kind='hollow', s=30, d=-1.4, size=[3, 1.2], depth=.03, water=.009)])
    try:
        crown = 'reports %.1f mm' % (1e3 * course.Course(puddle).features('hollow')[0]['holds'])
    except ValueError as e:
        assert 'features[0].water' in str(e)
        crown = 'is refused'
    return ('a hollow asked for 80 mm of water holds %.1f mm and says so (level %.4f m, %.1f mm under the lowest place of its rim, walked in steps '
            'of half a millimetre; no water on the outline, at most %.1f mm just inside it); a puddle of 9 mm beside the crown %s; '
            'ruts as a feature hold %.1f mm along %.0f %% of their length, ruts of the relief %.1f mm, both listed with their outlines; on a '
            'grade of 5 %% both hollow and ruts are refused: "%s"'
            % (1e3 * f['holds'], f['level'], 1e3 * (brim - f['level']), 1e3 * float(H.water(inner).max()), crown, 1e3 * r['holds'],
               100 * r['wet_part'], 1e3 * t['holds'], said[:150]))


@check
def M7_a_contact_is_not_a_point():
    C = course.Course({"seed": 3, "width": 4.2, "route": [{"straight": 300}], "kinds": {"asphalt": {"rough": "C"}}})
    v, rate = 30.0, 480.0
    s = np.arange(20.0, 280.0, v / rate)

    def second(h):
        return 1e3 * float(np.sqrt(np.mean(np.diff(h, 2) ** 2)))
    point = second(C.height(C._beside(s, np.full(len(s), 0.8))))
    du, dv = np.meshgrid(np.linspace(-0.06, 0.06, 5), np.linspace(-0.08, 0.08, 5))        # a contact patch 0.12 m long, 0.16 m wide
    patch = second(np.mean([C.height(C._beside(s + a, np.full(len(s), 0.8 + b))) for a, b in zip(du.ravel(), dv.ravel())], axis=0))
    cut = second(C.height(C._beside(s, np.full(len(s), 0.8)), cut=0.24))
    assert patch < 0.6 * point and cut < 0.6 * point, (point, patch, cut)
    return ('a class C road at 30 m/s and 480 steps a second: the second difference of the height from step to step is %.2f mm rms under a single '
            'point, %.2f mm under the mean of 25 points over a patch of 0.12 x 0.16 m, %.2f mm with C.height(xy, cut=0.24)' % (point, patch, cut))


@check
def M8_keys_nobody_reads():
    for f, key in ((dict(kind='pothole', s=5, edge=.01), 'edge'), (dict(kind='patch', s=5, to=9), 'to'), (dict(kind='hump', s=5, at=[5, 0]), 'at'),
                   (dict(kind='rails', s=5, surface='mud'), 'surface'), (dict(kind='edge', s=5, d=1), '.d'), (dict(kind='hollow', s=5, track=2), 'track'),
                   (dict(kind='cover', s=5, gauge=1), 'gauge'), (dict(kind='ruts', s=5, rim=.2), 'rim')):
        refused(dict(route=[dict(straight=50)], features=[f]), 'features[0]' + (key if key[0] == '.' else '.' + key))
    return 'eight descriptions with a key their feature does not read (edge on a pothole, to on a patch, at on a hump ...) are refused by that key'


@check
def M6_a_closed_lap():
    lap = [dict(straight=100), dict(left=90, radius=30)] * 4
    said = refused(dict(route=lap, width=6), 'closed lap')
    short = [dict(straight=100), dict(left=90, radius=30), dict(straight=100), dict(left=90, radius=30), dict(straight=112), dict(left=90, radius=30),
             dict(straight=100), dict(left=90, radius=30)]                        # it ends 12 m before its start
    refused(dict(route=short, width=6), 'runout')
    C = course.Course(dict(route=short, width=6, runout=0))
    end = C.at(C.length).pos
    assert abs(end[0] + 12.0) < 0.05 and abs(end[1]) < 0.05, end
    course.Course({"route": [{"straight": 80, "grade": 0.08}, {"left": 180, "radius": 7}, {"straight": 70}, {"right": 180, "radius": 7}, {"straight": 80}], "width": 3.6})
    return 'a lap that ends on its start is refused ("%s ..."); ended 12 m short it is refused for its run-outs and built with "runout": 0; hairpins are built' % said[:96]


@check
def G_paving_and_what_it_writes_back():
    P = dict(kind='asphalt_old', width=4.2, seed=7, calls=[['patches', dict(per_100m=10)], ['edges', dict(breakup=.6)]])
    base = dict(route=[dict(straight=120)], width=4.2, crown=0, kinds=dict(asphalt=dict(rough=0)))
    A = course.Course(dict(base, paving=P))
    q = np.stack([np.linspace(5, 115, 3001), np.linspace(-2, 2, 3001)], axis=1)
    assert A.paving() == P and course.Course(base).paving() is None and np.array_equal(A.height(q), course.Course(base).height(q))
    course.save(A, str(root / 'paved.json'))
    assert course.load(str(root / 'paved.json')).paving() == P
    refused(dict(base, paving=[1]), 'paving')
    feats = [dict(kind='ruts', s=20, to=100, track=1.5, depth=[[20, .004], [60, .016], [100, .008]], width=[[20, .5], [100, .9]], edge=1),
             dict(kind='edge', side='left', depth=.03, edge=.05, line=[[30, 0], [40, .3], [50, .1], [70, 0]]),
             dict(kind='patch', s=110, d=1.0, size=[3, 1.2], rise=.012, surface='patch')]
    B = course.Course(dict(base, paving=P, features=feats))

    def off(s, d):
        return float(B.height([s, d]) - A.height([s, d]))
    assert abs(off(60, .75) + .016) < 3e-4 and abs(off(60, -.75) + .016) < 3e-4 and abs(off(40, .75) + .010) < 3e-4, (off(60, .75), off(40, .75))
    assert abs(off(60, .75 + .175) + .016 * .5625) < 3e-4 and off(60, .75 + .36) == 0.0 and off(10, .75) == 0.0       # 0.7 m wide at s = 60
    assert abs(off(40, 1.95) + .03) < 1e-3 and off(60, 1.95) == 0.0 and off(40, -1.95) == 0.0 and abs(off(45, 1.99) + .03) < 1e-3, (off(40, 1.95), off(60, 1.95))
    assert abs(off(110, 1.0) - .012) < 1e-6 and B.kinds[int(B.kind([110, 1.0]))] == 'patch'
    r, e = B.features('ruts')[0], B.features('edge')[0]
    assert len(r['outline']) == 2 and len(e['outline']) == 1 and e['size'][1] == .3
    refused(dict(base, features=[dict(kind='edge', line=[[30, 0], [20, .3]])]), 'line')
    refused(dict(base, features=[dict(kind='ruts', s=20, to=100, depth=[[20, .004]])]), 'depth')
    lines = B.ruts(np.array([10.0, 60.0]))                  # where the ruts run: nowhere at s = 10, at +-0.75 and 0.7 m wide at s = 60
    assert len(lines) == 2 and all(np.isnan(m[0]) and np.isnan(h[0]) for m, h in lines), lines
    assert sorted(round(float(m[1]), 6) for m, _ in lines) == [-.75, .75] and all(abs(float(h[1]) - .35) < 1e-6 for _, h in lines), lines
    # what a paving writes back, in its own words: its block with keys of its own, features named by it (a patch as laid, a
    # pothole of gravel with water, the drop at a broken edge on both sides, mud as a patch with a soft edge), ruts into the relief
    block = dict(P, s=[0, 120], d=0.0, centre=0.0, tracks=[-.75, .75], track_w=.45, stretches=[], laid=[], name='lane', off=[], written=True)
    W = course.Course(dict(base, paving=block, features=[
        dict(kind='patch', name='paving patch 0', s=25, d=.6, size=[2.0, 1.1], rise=.006, edge=.03),
        dict(kind='pothole', name='paving pothole 0', s=35, d=0.0, size=[.5, .4], depth=.04, surface='gravel', water=.02),
        dict(kind='edge', name='paving edge', s=10, to=110, side='both', size=[100, .17], rise=-.02, edge=.05),
        dict(kind='patch', name='paving mud 0', s=113, d=1.2, size=[6, 1.5], rise=.008, edge=.5, surface='mud'),
        dict(kind='ruts', s=20, to=40, d=0.0, track=1.5, size=[20, .7], rise=-.004)],
        relief=[{'ruts': [.75, -.75], 'depth': .02, 'width': .7, 'wander': .1, 'uneven': .45, 'from': 45, 'to': 105, 'ease': 2.0, 'water': .015}]))
    assert W.paving() == block and W.features('pothole')[0]['holds'] > .01 and W.features('ruts')[-1]['holds'] > .005
    s = np.arange(50.0, 100.0, 0.5)
    for m, h in W.ruts(s)[2:]:                              # the relief's two ruts wander: the line given is their deepest line
        low = [W.height(W._beside(s, m + k), level=False) - course.Course(base).height(W._beside(s, m + k)) for k in (-.12, 0.0, .12)]
        assert float((low[1] - np.minimum(low[0], low[2])).max()) < 5e-4 and float(np.abs(m - np.sign(m[0]) * .75).max()) > .005, float(np.abs(m).max())
        assert float(np.abs(h - .35).max()) < 1e-9
    plain = W.ruts(30.0)
    assert len(plain) == 4 and sorted(round(float(m), 6) for m, _ in plain[:2]) == [-.75, .75] and np.isnan(plain[2][0])
    return ('the description carries a "paving" block as written (C.paving(); saved and read back; also one with the keys a paving adds) and it moves no height; ruts with depth and width '
            'as [[s, value]] are %.1f mm deep at s 60 and %.1f mm at s 40, 0.70 m wide at s 60; an edge given as a line of [s, metres eaten] is '
            'eaten 0.3 m at s 40 on its side only; a deposit is a patch with a rise: all three are in C.height and C.features(); C.ruts(s) '
            'gives the middle and half the width of each rut, a feature\'s or the relief\'s: the relief\'s wander up to %.0f mm and the line given '
            'is their deepest' % (-1e3 * off(60, .75), -1e3 * off(40, .75), 1e3 * max(float(np.abs(m - np.sign(m[0]) * .75).max()) for m, _ in W.ruts(s)[2:])))


@check
def G_twins_of_fine_road():
    C = course.Course(LANE)
    ps = course.pieces(C, near=12.0, piece=25.0, detail=[[20.0, 70.0, 0.05]], twins=True)
    by = {p['name']: p for p in ps}
    pairs = [(p, by[p['name'] + '_far']) for p in ps if p['part'] == 'road' and p['dense']]
    assert len(pairs) >= 2 and all(q['twin'] and not q['dense'] and q['span'] == p['span'] for p, q in pairs), [p['name'] for p in ps if p['part'] == 'road']
    for p, q in pairs:
        fine, far = {r.tobytes() for r in p['co']}, {r.tobytes() for r in q['co']}
        for side in ('left', 'right'):
            edge = by['%s_%03d' % (side, p['zone'])]
            row = edge['co'][:len(np.unique(q['s']))]                      # the side piece starts with the road's own edge points
            assert all(r.tobytes() in fine and r.tobytes() in far for r in row), (p['name'], side)
        assert len(p['co']) > 3 * len(q['co'])
    assert not any(p.get('twin') for p in course.pieces(C, near=12.0, piece=25.0, detail=[[20.0, 70.0, 0.05]]))
    return 'a stretch of detail made with twins: each fine piece of road has a twin at the usual grid, and the side pieces start with points that both have, to the last bit'


# in Blender: parts, material slots, the water's objects, and fine ground that goes with a camera
PARTS = r'''
import sys
args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import bpy
import numpy as np
import course

spec = {"seed": 3, "width": 4.2, "route": [{"straight": 60}, {"right": 70, "radius": 40}, {"straight": 60}], "ground": {"hills": 6, "far": 60},
        "sides": {"left": [{"verge": 1.2}, {"ditch": 1.4, "depth": 0.35}], "right": [{"shoulder": 0.8}, {"bank": 1.2, "rise": 0.7}]},
        "along": [{"from": 100, "to": 120, "kind": "gravel"}],
        "features": [{"kind": "patch", "s": 30, "d": 0.5, "surface": "patch"}, {"kind": "hollow", "s": 45, "d": -0.9, "size": [5, 1.6], "depth": 0.05, "water": 0.04}]}
C = course.Course(spec)
path = [[1, 10.0], [50, 120.0]]
objs = course.mesh(C, far=60, piece=25, near=14, detail=dict(path=path, ahead=20, behind=5, grid=0.05))
seen = set()
for o in objs:
    me = o.data
    assert o['part'] in ('road', 'left', 'right', 'land'), o.name
    slots = list(o['slots'])
    assert [s.name for s in o.material_slots] == ['COURSE_' + k for k in slots] and len(slots) == len(set(slots)) > 0, (o.name, slots)
    mi = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get('material_index', mi)
    mid = np.empty(len(me.polygons) * 3, dtype=np.float32)
    me.polygons.foreach_get('center', mid)
    kind = C.kind(mid.reshape(-1, 3)[:, :2].astype(np.float64))
    same = np.array(slots)[mi] == np.array(C.kinds)[kind]
    assert same.mean() > 0.995, (o.name, float(same.mean()))               # (the middles as the file holds them: single precision)
    assert set(np.unique(mi)) == set(range(len(slots)))
    seen |= {(o['part'], k) for k in slots}
mats = [m for m in bpy.data.materials if m.name.startswith('COURSE_')]
assert all(not m.use_nodes and m.node_tree is None for m in mats) and len(mats) == len({k for _, k in seen})
assert {('road', 'asphalt'), ('road', 'gravel'), ('road', 'patch'), ('left', 'grass'), ('right', 'gravel')} <= seen, sorted(seen)
assert not any(part == 'road' and k == 'grass' for part, k in seen)
water = course.water_mesh(C)
assert water and all(o['part'] == 'water' and list(o['slots']) == ['water'] and o.material_slots[0].name == 'WATER_water' for o in water)
assert all({v.value for v in o.data.attributes['kind'].data} == {list(o['kinds']).index('water')} for o in water)      # the point attribute, as on the ground
near = [o for o in objs if o.get('window') == 'near']
far = {o.name: o for o in objs if o.get('window') == 'far'}
assert len(near) >= 4 and len(far) == len(near) and all(o.name + '_far' in far for o in near), (len(near), len(far))
sc = bpy.context.scene
shown = []
for f in (1, 12, 25, 40, 50):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    cam = float(np.interp(f, [1, 50], [10.0, 120.0]))
    n = 0
    for o in near:
        close = cam + 20 > o['span'][0] and cam - 5 < o['span'][1]
        a, b = o.evaluated_get(dg).hide_render, far[o.name + '_far'].evaluated_get(dg).hide_render
        assert (a, b) == (not close, close), (f, o.name, a, b, close)
        n += close
    assert 1 <= n <= 4
    shown.append(n)
verts = sum(len(o.data.vertices) for o in near)
print('SAID %d objects, each with its part and one empty material per kind among its faces (%s); %d water objects with part water and their slot; '
      'a window of fine road that goes with the camera: %d pieces made twice (%d fine vertices in all), %s of them rendered at frames 1, 12, 25, 40, 50 and their '
      'twins at the usual grid in the others' % (len(objs), ', '.join(sorted({k for _, k in seen})), len(water), len(near), verts, shown))
'''


@check
def G_parts_slots_and_a_window():
    prog = root / 'parts.py'
    prog.write_text(PARTS)
    out = blend(str(prog), tree / 'kit')
    return [ln[5:] for ln in out.split('\n') if ln.startswith('SAID ')][0]


if failed:
    print('course ground: FAILED: ' + ', '.join(failed))
    sys.exit(1)
print('ok course_ground')
