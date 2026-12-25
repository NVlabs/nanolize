# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The faults a review found in the course (kit/course.py), one check for each, named as the review named them
(B2 .. B4, M2 .. M8, S2, S3): each failed on the tree the review read. No GPU; Blender for the mesh.

    python3 course_review.py TREE

Every check runs, whatever the one before it did; the program ends with 1 if any failed.
"""
import math
import sys
import time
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
        print('course review: %s: %s' % (fn.__name__.replace('_', ' ', 1), said))
    except Exception as e:                                   # (an old tree lacks what a check asks for: that is a failure of that check)
        failed.append(fn.__name__)
        last = traceback.extract_tb(e.__traceback__)[-1]
        print('FAIL %s: %s: %s (line %d)' % (fn.__name__, type(e).__name__, str(e)[:600], last.lineno))
    return fn


def straight(**more):
    return course.Course(dict(route=[dict(straight=120)], **more))


LEGS = {"route": [{"straight": 80, "grade": 0.08}, {"left": 180, "radius": 7}, {"straight": 70}],
        "width": 3.6, "ground": {"far": 30}, "sides": {"both": [{"verge": 1}, {"ditch": 6}]}}


def steps(C, lines, fine=1e-5):
    """Along lines of points 0.5 mm apart: the largest change of height from one point to the next, and the same
    again in steps of `fine` metres round the three largest of each line."""
    big, small = 0.0, 0.0
    for p0, p1 in lines:
        p0, p1 = np.array(p0, dtype=float), np.array(p1, dtype=float)
        n = int(np.hypot(*(p1 - p0)) / 0.0005)
        t = np.arange(n + 1) / n
        st = np.abs(np.diff(C.height(p0[None, :] + t[:, None] * (p1 - p0)[None, :])))
        big = max(big, float(st.max()))
        way = (p1 - p0) / np.hypot(*(p1 - p0))
        for j in np.argsort(st)[-3:]:
            c = p0 + t[j] * (p1 - p0)
            tt = np.arange(-0.0005, 0.0015, fine)
            small = max(small, float(np.abs(np.diff(C.height(c[None, :] + tt[:, None] * way[None, :]))).max()))
    return big, small


@check
def B3_overlapping_strips():
    C = course.Course(LEGS)
    two = C.height(np.array([[40.0, 7.2 - 1e-8], [40.0, 7.2 + 1e-8]]))
    assert abs(two[1] - two[0]) < 1e-6, 'the review\'s two points 0.02 micrometres apart: %.5f and %.5f m' % (two[0], two[1])
    lines = [([x, 1.0], [x, 13.0]) for x in (12.0, 25.0, 40.0, 40.013, 55.5, 70.0, 79.0)]           # across, between the two legs
    lines += [([5.0, y], [78.0, y]) for y in (5.4, 6.1, 7.0, 7.2, 8.3)]                           # and along: over the cells of the search
    lines += [([5.0, 5.2], [78.0, 8.8]), ([5.0, 8.8], [78.0, 5.2])]
    big, small = steps(C, lines)
    assert big < 0.008 and small < 2e-4, 'over 0.5 mm the height changes by %.4f m, over 0.01 mm by %.6f m' % (big, small)
    q = np.stack([np.linspace(5.0, 78.0, 4001), np.linspace(5.2, 8.8, 4001)], axis=1)
    assert np.array_equal(C.height(q), C.under(q).height) and np.array_equal(C.height(q), C.height(q[::-1])[::-1])
    assert np.array_equal(C.height(q), np.concatenate([C.height(q[:17]), C.height(q[17:])]))       # whatever else is asked with a point
    s2, d2 = C.locate(np.array([[40.0, 13.0]]))                                                    # the upper leg above x = 40
    y2 = 13.0 + float(d2[0])                                                                       # (it runs back, so its left is -y)
    low, high = float(C.at(40.0).pos[2]), float(C.at(float(s2[0])).pos[2])
    mid = C.height(np.stack([np.full(200, 40.0), np.linspace(1.9, y2 - 1.9, 200)], axis=1))
    assert high - low > 5.0 and low - 1.0 < mid.min() and mid.max() < high + 1.0 and abs(mid[0] - low) < 0.2 and abs(mid[-1] - high) < 0.2, (
        low, high, y2, mid.min(), mid.max(), mid[0], mid[-1])
    D = course.Course({"route": [{"straight": 60, "grade": 0.08}, {"left": 180, "radius": 3}, {"straight": 60}], "width": 3.6})
    big2, small2 = steps(D, [([x, 0.5], [x, 5.5]) for x in (10.0, 30.0, 30.007, 50.0)] + [([3.0, y], [58.0, y]) for y in (2.4, 3.0, 3.6)])
    assert big2 < 0.03 and small2 < 6e-4, 'default strips, legs 6 m apart: %.4f m over 0.5 mm, %.6f m over 0.01 mm' % (big2, small2)
    F = course.Course(dict(LEGS, features=[dict(kind='patch', s=40, d=7.17, size=[3, 1], rise=.25)]))
    p = [40.0, 7.17]
    assert F.height(p) == F.under(p).height and F.height(p) == F.height([p, [0, 200]])[0], (F.height(p), F.under(p).height)
    return ('two legs 14 m apart and 8.5 m apart in height, each with strips 7 m wide: between them the height changes by at most %.1f mm over 0.5 mm '
            'and %.3f mm over 0.01 mm (the review saw 8.54 m over 0.00002 mm); with the default strips and legs 6 m apart %.1f mm and %.3f mm; height() and '
            'under() agree at every point, alone or in any company' % (1e3 * big, 1e3 * small, 1e3 * big2, 1e3 * small2))


@check
def B4_kind_alone():
    C = straight(sides=dict(left=[dict(verge=1), dict(ditch=5)]), ground=dict(far=30))
    p = np.zeros((course.CHUNK + 1, 2))
    p[-1] = [0, 100]
    assert np.array_equal(C.kind(p), C.kind(p[::-1])[::-1]) and np.array_equal(C.kind(p), C.under(p).kind)
    n = len(course.pieces(C))
    assert n >= 3
    return 'the kind of %d points on the road followed by one far away, in either order; the route meshes into %d pieces' % (course.CHUNK, n)


@check
def M2_stretches_meet():
    C = course.Course(dict(route=[dict(straight=50), dict(left=90, radius=14), dict(straight=50)]))
    for seam in (50.0, 53.17):
        a, b = course.pieces(C, s0=0, s1=seam), course.pieces(C, s0=seam, s1=100)
        for x, y in zip(a[-3:], b[:3]):
            assert np.array_equal(x['co'][x['rim']['last']], y['co'][y['rim']['first']]), (seam, x['name'])
        assert abs(max(p['s'].max() for p in a) - seam) < 1e-9 and abs(min(p['s'].min() for p in b) - seam) < 1e-9
    T = course.Course(dict(width=4.4, route=[dict(straight=10), dict(left=160, radius=3), dict(straight=15)]))
    flat, faces, where = 0, 0, []
    for p in course.pieces(T):
        c = p['co']
        for f in (p['quads'], p['tris']):
            for i in range(f.shape[1] - 2):                 # each face as a fan of triangles, seen from above
                a, b, d = c[f[:, 0]], c[f[:, i + 1]], c[f[:, i + 2]]
                bad = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0]) <= 0
                flat += int(bad.sum())
                faces += len(f)
                if bad.any():
                    k = f[bad].ravel()
                    where.append('%s %d (s %.2f..%.2f, d %.3f..%.3f)' % (p['name'], int(bad.sum()), p['s'][k].min(), p['s'][k].max(), p['d'][k].min(), p['d'][k].max()))
    assert flat == 0, '%d of %d triangles lie flat or upside down inside a bend of 3 m radius: %s' % (flat, faces, where)
    return 'two stretches meshed apart share their row at 50 m and at 53.17 m (in a bend) to the bit; a bend of 3 m radius on a 4.4 m road: %d triangles, none folded' % faces


@check
def M3_names_and_motion():
    base = dict(crown=0, kinds=dict(asphalt=dict(rough=0)))
    band = straight(across=[dict(d=[-1, 1], kind='gravel')], **base)
    whole = straight(surface='gravel', **base)
    label = straight(across=[dict(d=[-1, 1], kind='gravel', rough=False)], **base)
    s = np.arange(10.0, 90.0, 0.05)
    z = lambda C, d: C.profile(10.0, 90.0, d, step=0.05)[1]   # noqa: E731
    sd = [float(np.std(z(C, 0.0))) for C in (band, whole, label)]
    assert band.runs() == [(0.0, 120.0, 'gravel')] and sd[0] > 0.005 and abs(sd[0] / sd[1] - 1) < 0.02 and sd[2] == 0.0, sd
    assert float(np.std(z(band, 1.5))) == 0.0 and 0.0 < float(np.std(z(band, 0.98))) < sd[0]      # asphalt beside it; the waves come in at its side
    pw = np.abs(np.fft.rfft(z(band, 0.3) - z(band, 0.3).mean())) ** 2
    lam = len(s) * 0.05 / np.maximum(np.arange(len(pw)), 1e-9)
    octave = [float(pw[(lam >= a) & (lam < 2 * a)].sum()) for a in (0.5, 1.0, 2.0, 4.0)]            # gravel: exponent 1.5, power per octave grows by 2 ** 0.5
    slope = np.polyfit(np.log2([0.5, 1.0, 2.0, 4.0]), np.log2(octave), 1)[0]
    assert 0.1 < slope < 1.2, (slope, octave)
    R = straight(width=4, features=[dict(kind='hump', s=10), dict(kind='ruts', s=20, to=50, surface='mud'), dict(kind='rails', s=70)])
    assert R.features('hump')[0]['size'] == [3.7, 4.0] and R.features('ruts')[0]['size'] == [30.0, 0.35] and R.features('rails')[0]['size'][1] == 4.0
    assert R.kinds[int(R.kind([30.0, 0.75]))] == 'mud' and R.kinds[int(R.kind([30.0, 0.0]))] == 'asphalt'
    return ('a band of gravel across smooth asphalt: %.1f mm RMS along its middle, as a road of gravel has (%.1f mm), power per octave growing with the '
            'wavelength as 2^%.2f; 0 with "rough": false and 0 beside it; ruts given mud are mud; hump, ruts and rails say their size' % (1e3 * sd[0], 1e3 * sd[1], slope))


@check
def M4_water_and_outlet():
    cx, r = 30.0, 4.0
    ang = math.radians(3.75)                                # between two of the 48 points of the outline
    x, y = cx + r * math.cos(ang), r * math.sin(ang)
    H = course.Course(dict(route=[dict(straight=120)], width=12, crown=0, kinds=dict(asphalt=dict(rough=0)),
                           features=[dict(kind='hollow', s=cx, size=8, depth=.25, water=.25),
                                     dict(kind='patch', s=x, d=y, size=[4, .12], depth=.1, edge=.02, turn=3.75)]))
    level = float(H.height([cx, 0.0]) + H.water([cx, 0.0]))
    t = np.linspace(0.0, 5.9, 5901)
    bed = H.height(np.stack([cx + t * math.cos(ang), t * math.sin(ang)], axis=1))
    out = float(bed[(t > 3.9) & (t < 4.1)].max())           # the bed of the cut where it crosses the rim
    assert level <= out + 1e-9 and level < -0.09, 'water stands at %.4f m; the cut through the rim lies at %.4f m' % (level, out)
    wet = H.water(np.stack([cx + t * math.cos(ang), t * math.sin(ang)], axis=1))
    assert wet[(t > 3.99) & (t < 4.01)].max() < 0.003
    return 'a hollow 8 m across with a cut 12 cm wide and 10 cm deep through its rim: the water stands at %.3f m, under the cut\'s bed at the rim (%.3f m)' % (level, out)


@check
def M5_time_of_a_journey():
    C = course.Course(dict(width=8, route=[dict(straight=10), dict(left=180, radius=9), dict(straight=10)]))
    line = C.line()
    v = C.speed(line=line, vmax=5)
    path = float(np.sqrt((np.diff(line.pos, axis=0) ** 2).sum(axis=1)).sum())
    assert np.allclose(v.v, 5) and abs(v.t[-1] * 5 - path) < 1e-6 * path, (v.t[-1] * 5, path)
    hill = course.Course(dict(route=[dict(straight=100, grade=.2)]))
    assert abs(hill.speed(vmax=5).t[-1] * 5 - math.hypot(100, 20)) < 1e-6
    for kw in (dict(grip=0, v0=0), dict(vmax=0)):
        try:
            course.Course(dict(route=[dict(straight=120, grade=.12)])).speed(**kw)
        except ValueError as e:
            assert str(e).startswith('course: ')
        else:
            raise AssertionError('speed(%r) gave a time' % (kw,))
    return ('a line through a bend that is %.3f m long takes %.3f s at 5 m/s (the centre line is %.3f m); 100 m at 20 %% is %.3f m of road; no grip from '
            'rest on a climb, and no speed at all, are refused' % (path, v.t[-1], C.length, hill.speed(vmax=5).t[-1] * 5))


@check
def M6_between_the_points():
    C = course.Course(dict(route=[dict(straight=60)], crown=0, kinds=dict(asphalt=dict(rough=0)), features=[dict(kind='rails', s=30)]))
    assert abs(float(C.height([30.6525, 0.0])) + 0.04) < 1e-9

    def miss(parts, reach=9.0):                             # the faces of the road against the ground at their middles, round the rails
        worst = 0.0
        for p in parts:
            if p['part'] != 'road':
                continue
            c = p['co']
            for f in (p['quads'], p['tris']):
                if len(f):
                    mid = c[f].mean(axis=1)
                    near = (np.abs(mid[:, 0] - 30.0) < 1.2) & (np.abs(mid[:, 1]) < reach)
                    if near.any():
                        worst = max(worst, float(np.abs(mid[near, 2] - C.height(mid[near])).max()))
        return worst
    plain = miss(course.pieces(C, near=6.0))
    want = course.narrow(C)
    assert 1 <= len(want) <= 2 and want[0][0] < 29.3 and want[-1][1] > 30.7 and all(w[2] <= 0.02 for w in want), want     # (one stretch for each rail's groove)
    half = float(C._al[:, 0].max())
    fine, rim = miss(course.pieces(C, near=6.0, detail='features'), half - 0.15), miss(course.pieces(C, near=6.0, detail='features'))
    assert plain > 0.02 and fine < 0.006 and rim < 0.045, (plain, fine, rim)   # (the outermost 0.1 m of the road keeps the usual points: the sides share them)
    dense = [p for p in course.pieces(C, near=6.0, detail='features') if p['part'] == 'road' and p['step'].min() < 0.05]
    span = sum(float(p['s'].max() - p['s'].min()) for p in dense)
    assert len(dense) >= 1 and span < sum(w[1] - w[0] + 1.7 for w in want), span
    return ('rails across a road with a groove 40 mm deep and 6 cm wide: a mesh of 0.1 m lies up to %.0f mm from the ground between its points; '
            'course.narrow() names s = %.1f to %.1f at %.2f m, and with detail="features" the mesh lies within %.1f mm (%.0f mm in the outermost 0.1 m '
            'of the road, whose points the sides share), dense over %.1f m only' % (1e3 * plain, want[0][0], want[-1][1], want[0][2], 1e3 * fine, 1e3 * rim, span))


@check
def M7_curvature_of_the_line():
    out = []
    for ease in (0.1, 5.0):
        C = course.Course(dict(route=[dict(straight=60), dict(left=90, radius=10, ease=ease), dict(straight=20)]))
        s = np.concatenate([np.arange(58.0, 78.0, 0.00731), C._s[(C._s > 58.0) & (C._s < 78.0)] - 5e-7, C._s[(C._s > 58.0) & (C._s < 78.0)] + 5e-7])
        a, b = C.at(s - 2e-7).tan, C.at(s + 2e-7).tan
        turn = (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / np.sqrt((a[:, 0] ** 2 + a[:, 1] ** 2) * (b[:, 0] ** 2 + b[:, 1] ** 2)) / 4e-7
        off = float(np.abs(C.at(s).curv - turn).max())       # what at() says against what its own tangents do, also beside every joint
        assert off < 2e-4, 'ease %g: at().curv is %.5f per m away from the turning of the tangent' % (ease, off)
        k = C._s[(C._s > 58.0) & (C._s < 78.0)]
        jump = float(np.abs(C.at(k + 1e-9).curv - C.at(k - 1e-9).curv).max())
        out.append('ease %g m: at().curv within %.0e per m of the turning of the tangent everywhere, steps of at most %.5f per m where two pieces of the line meet'
                   % (ease, off, jump))
        if ease >= 5:
            assert jump < 2e-3, jump
    return 'a bend of 10 m radius, ' + '; '.join(out)


@check
def M8_many_features():
    k = 300
    fs = [dict(kind='patch', s=i * 1000 / k, d=.5, size=[1.2, 1], rise=-.012, edge=.03, turn=10, name='patch') for i in range(1, k)]
    C = course.Course(dict(route=[dict(straight=1000)], features=fs))
    r = course._rand(3, 1000000, 1)
    P = C._beside(1000.0 * r, np.full(1000000, 0.5))
    t0 = time.time()
    h = C.height(P)
    t1 = time.time()
    n = 3000
    one = np.zeros((n, 4))
    for i in range(n):                                       # a vehicle's four contacts, step after step at 24 m/s and 480 a second
        s = 100.0 + i * 0.05
        one[i] = C.under(C._beside(np.array([s, s, s + 2.6, s + 2.6]), np.array([0.75, -0.75, 0.75, -0.75]))).height
    t2 = time.time()
    s = 100.0 + np.arange(n) * 0.05
    bulk = C.height(C._beside(np.stack([s, s, s + 2.6, s + 2.6], axis=1), np.tile([0.75, -0.75, 0.75, -0.75], (n, 1))))
    assert np.array_equal(one, bulk) and h.min() < -0.011 and (h < -0.011).mean() > 0.1
    per = (t2 - t1) / n
    assert t1 - t0 < 2.5 and per < 0.002, (t1 - t0, per)
    L = course.Course({"name": "lane", "seed": 3, "width": 4.2, "route": [{"straight": 120}, {"right": 70, "radius": 60}, {"straight": 200}]})
    road = [p for p in course.pieces(L, detail=[[190, 215]]) if p['part'] == 'road' and p['step'].min() < 0.05]
    span = sum(float(p['s'].max() - p['s'].min()) for p in road)
    assert 25.0 <= span < 27.0, span
    return ('%d patches on a kilometre: a million points on them in %.2f s; four contacts in %.0f microseconds a step (the review: 5.08 s and 6980 microseconds), '
            'equal to the same points asked at once; detail asked for 25 m makes %.1f m of road dense (the review: 99.2 m)' % (k - 1, t1 - t0, 1e6 * per, span))


@check
def S2_runs_end_with_the_route():
    for length in (100, 100.1, 100.14):
        C = course.Course(dict(route=[dict(straight=length, surface='gravel')]))
        assert C.runs() == [(0.0, float(length), 'gravel')], (length, C.runs())
    return 'a route of one kind is one run from 0 to its length, at 100, 100.1 and 100.14 m'


@check
def S3_mistakes_by_their_key():
    for spec, word in ((dict(width=[[100, 3], [0, 5]]), 'width'), (dict(across=[dict(d=[1, -1], kind='mud')]), 'across'),
                       (dict(kinds=[1]), 'kinds'), (dict(sides=[{'from': 80, 'to': 40}]), 'sides')):
        try:
            straight(**spec)
        except ValueError as e:
            assert str(e).startswith('course: ') and word in str(e), (spec, str(e))
        else:
            raise AssertionError('accepted: %r' % (spec,))
    side = {'left': [dict(ditch=2)], 'from': 40, 'to': 60}
    q = [[15., 3.75], [50., 3.75], [70., 3.75]]
    a, b = straight(sides=side).height(q), straight(sides=[side]).height(q)
    assert np.array_equal(a, b) and a[1] < a[0] - 0.1 and abs(a[0] - a[2]) < 0.2, a
    assert np.isfinite(straight(kinds=dict(grass=dict(rough=0)), ground=dict(rough='A')).height([20, 50]))
    return 'widths that go back, a band from 1 to -1, kinds as a list and a set of strips that ends before it starts are refused by key; one set of strips for a stretch is a ditch only there'


# in Blender: the land round routes that come back past their own ends, and a mesh far from the origin
LAND = r'''
import sys
args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import numpy as np
import course

HAIR = {"seed": 9, "width": 3.6, "route": [{"straight": 80, "grade": 0.08}, {"left": 180, "radius": 7}, {"straight": 70}, {"right": 180, "radius": 7},
                                           {"straight": 80}, {"left": 180, "radius": 8}, {"straight": 60}],
        "ground": {"cross": 0.25, "hills": 4}, "sides": {"left": [{"verge": 0.6}, {"ditch": 0.8, "depth": 0.25}], "right": [{"verge": 0.5}, {"drop": 1.5}]}}
LOOP = dict(width=4, route=[dict(straight=80, grade=.04), dict(left=180, radius=15), dict(straight=120)])
said = []
import bpy


def arrays(o):
    """Vertices, face middles and the edges of every face of an object, as arrays."""
    me = o.data
    v = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('co', v)
    mid = np.empty(len(me.polygons) * 3, dtype=np.float32)
    me.polygons.foreach_get('center', mid)
    lv = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', lv)
    start, total = np.empty(len(me.polygons), dtype=np.int32), np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get('loop_start', start)
    me.polygons.foreach_get('loop_total', total)
    own = np.repeat(np.arange(len(start)), total)
    i = np.arange(len(lv))
    nxt = start[own] + (i - start[own] + 1) % total[own]
    return v.reshape(-1, 3).astype(np.float64), mid.reshape(-1, 3).astype(np.float64), np.stack([lv, lv[nxt]], axis=1)


for name, spec, far in (('hairpins', HAIR, 90), ('a loop back past the start', LOOP, 100)):
    C = course.Course(spec)
    objs = course.mesh(C, far=far)
    on, high, faces = 0, 0.0, 0
    co, edges, off = [], [], 0
    for o in objs:
        v, mid, e = arrays(o)
        co.append(v)
        edges.append(e + off)
        off += len(v)
        if o['part'] != 'land':
            continue
        s, d = C.locate(mid)
        hit = (s > 0) & (s < C.length) & (np.abs(d) < np.interp(s, C._s, C._al[:, 0]) - 0.05)
        on += int(hit.sum())
        faces += len(mid)
        if hit.any():
            high = max(high, float((mid[hit, 2] - C.height(mid[hit])).max()))
    assert on == 0, '%s: %d faces of the land lie over the road, up to %.2f m above it' % (name, on, high)
    co = np.concatenate(co)
    _, inv = np.unique(co, axis=0, return_inverse=True)
    e = np.sort(inv.ravel()[np.concatenate(edges)], axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    assert int((cnt > 2).sum()) == 0, '%s: %d edges are used by three faces' % (name, int((cnt > 2).sum()))
    said.append('%s: %d faces of land, none over the road, no edge used by three faces' % (name, faces))
    for o in objs:
        bpy.data.objects.remove(o)
C = course.Course(dict(route=[dict(straight=20)], start=[25000, 25000, 20], surface='gravel', runout=0))
worst = 0.0
for ob in course.mesh(C, land=False, whole=True):
    p = arrays(ob)[0]
    worst = max(worst, float(np.abs(C.height(p) - p[:, 2]).max()))
assert worst < 6e-5, 'a gravel road 35 km from the origin: a vertex lies %.3f mm off the ground at the place the file holds' % (1e3 * worst)
said.append('a gravel road 35 km from the origin: every vertex within %.4f mm of the ground at the place the file holds' % (1e3 * worst))
print('SAID ' + '; '.join(said))
'''


@check
def B2_M6_land_and_far_away():
    prog = root / 'land.py'
    prog.write_text(LAND)
    out = blend(str(prog), tree / 'kit')
    return [ln[5:] for ln in out.split('\n') if ln.startswith('SAID ')][0]


if failed:
    print('course review: FAILED: ' + ', '.join(failed))
    sys.exit(1)
print('ok course_review')
