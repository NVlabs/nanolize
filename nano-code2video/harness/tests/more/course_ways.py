# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The shared ground (kit/course.py) under ways that are no road: a towpath beside a canal, a footpath that zigzags
up a hillside, a ski run and a taxiway. The paths the two reviews had repaired on roads are walked again here:
water that stands under its rim, one height between legs that pass close, rows that do not fold in a tight turn,
faces that hold the relief they are given, a contact that is not a point, keys nobody reads. Numpy only.

    python3 course_ways.py TREE

Every check runs, whatever the one before it did; the program ends with 1 if any failed.
"""
import math
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import tree  # noqa: E402
import numpy as np  # noqa: E402
sys.path.insert(0, str(tree / 'kit'))
import course  # noqa: E402

failed = []


def check(fn):
    try:
        said = fn()
        print('course ways: %s: %s' % (fn.__name__.replace('_', ' '), said))
    except Exception as e:
        failed.append(fn.__name__)
        last = traceback.extract_tb(e.__traceback__)[-1]
        print('FAIL %s: %s: %s (line %d)' % (fn.__name__, type(e).__name__, str(e)[:600], last.lineno))
    return fn


TOWPATH = {"name": "towpath", "seed": 11, "width": 2.0, "surface": "gravel", "crown": 0.0, "kinds": {"gravel": {"rough": "C"}},
           "route": [{"straight": 120}, {"left": 40, "radius": 80}, {"straight": 100}],
           "sides": {"left": [{"verge": 1.0}, {"bank": 1.5, "rise": 0.6}], "right": [{"verge": 0.6}, {"water": 6.0}]},
           "features": [{"kind": "hollow", "s": 60, "d": 0.3, "size": [1.6, 0.9], "depth": 0.08, "water": 0.2, "name": "puddle"}]}
ZIGZAG = {"name": "zigzag path", "seed": 12, "width": 1.2, "surface": "dirt",
          "route": [{"straight": 30, "grade": 0.1}, {"left": 180, "radius": 3}, {"straight": 30}, {"right": 180, "radius": 3}, {"straight": 30}],
          "sides": {"both": [{"verge": 0.5}]}, "ground": {"hills": 3}}
SKI = {"name": "ski run", "seed": 13, "width": 30.0, "surface": "snow", "crown": 0.0,
       "route": [{"straight": 150, "grade": -0.15}, {"right": 100, "radius": 60}, {"straight": 150}],
       "sides": {"both": [{"strip": 3.0, "kind": "snow"}]}, "ground": {"kind": "forest", "hills": 8}}
TAXIWAY = {"name": "taxiway", "seed": 14, "width": 23.0, "surface": "concrete", "crown": 0.015,
           "route": [{"straight": 300}, {"left": 90, "radius": 60}, {"straight": 200}],
           "sides": {"both": [{"shoulder": 7.5, "kind": "asphalt"}, {"verge": 10.0}]}}


@check
def towpath_water_under_its_rim():
    C = course.Course(TOWPATH)
    f = C.features('hollow')[0]
    a = np.arange(20000) * (2 * math.pi / 20000)            # the puddle's outline, walked in steps of a quarter of a millimetre
    ring = np.stack([f['at'][0] + 0.8 * np.cos(a), f['at'][1] + 0.45 * np.sin(a)], axis=1)
    brim = float(C.height(ring).min())
    assert 0.001 < f['holds'] < 0.08 and 0.0 < brim - f['level'] < 0.004, (f['holds'], brim - f['level'])
    assert float(C.water(ring).max()) == 0.0 and abs(float(C.water(f['at'])) - f['holds']) < 1e-12
    s = np.arange(10.0, 110.0, 0.5)
    canal = C.under(C._beside(s, np.full(len(s), -(1.0 + 0.6 + 3.0))))           # the middle of the canal beside the path
    assert float(canal.water.min()) > 0.05 and {C.kinds[int(k)] for k in np.unique(canal.kind)} == {'water'}, float(canal.water.min())
    path = C.under(C._beside(s, np.zeros(len(s))))
    assert {C.kinds[int(k)] for k in np.unique(path.kind)} <= {'gravel', 'water'} and float(path.water[np.abs(s - 60.0) > 2.0].max()) == 0.0
    return ('a puddle 80 mm deep on a gravel towpath, asked to be full, holds %.1f mm: its water stands %.1f mm under the lowest place of its rim, none on its outline; '
            'the canal beside the path is water %.2f m deep at least along its middle' % (1e3 * f['holds'], 1e3 * (brim - f['level']), float(canal.water.min())))


@check
def zigzag_path_one_height_between_its_legs():
    C = course.Course(ZIGZAG)
    lo, hi = C.at(15.0).pos[:2], C.at(30.0 + math.pi * 3.0 + 15.0).pos[:2]       # the middles of the first and the second leg
    worst = []
    for step in (1e-3, 1e-4):                                # from one leg to the next, across the bank between them
        t = np.arange(0.0, 1.0, step / float(np.hypot(*(hi - lo))))
        h = C.height(lo[None, :] + t[:, None] * (hi - lo)[None, :])
        worst.append(float(np.abs(np.diff(h)).max()))
    assert worst[0] < 0.1 and worst[1] < 0.2 * worst[0] + 1e-7, worst      # a step would stay as high however fine the walk
    flat, faces = 0, 0
    for p in course.pieces(C):
        c = p['co']
        for f in (p['quads'], p['tris']):
            for i in range(f.shape[1] - 2):                 # each face as a fan of triangles, seen from above
                a, b, d = c[f[:, 0]], c[f[:, i + 1]], c[f[:, i + 2]]
                flat += int(((b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0]) <= 0).sum())
                faces += len(f)
    assert flat == 0, '%d of %d triangles lie flat or upside down' % (flat, faces)
    return ('a footpath 1.2 m wide that climbs in turns of 3 m radius: from one leg to the next above it (%.1f m away, %.2f m higher) the height '
            'changes by at most %.2f mm over 1 mm and %.3f mm over 0.1 mm (a bank, no step); its ground has %d triangles, none folded'
            % (float(np.hypot(*(hi - lo))), float(C.height(hi) - C.height(lo)), 1e3 * worst[0], 1e3 * worst[1], faces))


@check
def ski_run_faces_hold_their_relief():
    C = course.Course(SKI)
    e, az = math.radians(6.0), math.radians(200.0)           # a low winter sun
    sun = np.array([math.cos(e) * math.cos(az), math.cos(e) * math.sin(az), math.sin(e)])
    got = []
    for whole in (True, False):
        tilt, wrong, n = [], 0, 0
        parts = course.pieces(C, s0=100.0, s1=140.0, whole=whole)
        assert {'road', 'left', 'right'} <= {p['part'] for p in parts} <= {'road', 'left', 'right', 'land'} and all(len(p['kind']) == len(p['co']) for p in parts)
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
        got.append((float(np.sqrt((a * a).mean())), wrong, n))
    every, usual = got
    assert usual[0] < 0.7 * every[0] and usual[1] <= every[1], got
    kinds = {C.kinds[int(k)] for k in np.unique(C.kind(C._beside(np.full(5, 120.0), np.array([-14.0, -5.0, 0.0, 5.0, 14.0]))))}
    assert kinds == {'snow'}, kinds
    return ('a piste 30 m wide on a fall of 15 %%, 40 m of it meshed at 0.1 m: faces and the normals handed over lie %.2f degrees apart '
            '(rms), %.2f with every wave in the points; %d against %d of %d triangles on the other side of a sun 6 degrees up than their '
            'normals say' % (usual[0], every[0], usual[1], every[1], usual[2]))


@check
def taxiway_contacts_and_keys():
    C = course.Course(TAXIWAY)
    v, hz = 10.0, 200.0                                      # a wheel rolling at 10 m/s, read 200 times a second
    s = np.arange(20.0, 280.0, v / hz)
    one = C.height(C._beside(s, np.full(len(s), 3.0)))
    ga, gb = np.meshgrid(np.linspace(-0.15, 0.15, 5), np.linspace(-0.15, 0.15, 5), indexing='ij')     # a contact patch 0.3 m square
    mean = np.mean([C.height(C._beside(s + da, np.full(len(s), 3.0 + db))) for da, db in zip(ga.ravel(), gb.ravel())], axis=0)
    cut = C.height(C._beside(s, np.full(len(s), 3.0)), cut=0.6)
    dd = [float(np.sqrt((np.diff(h, 2) ** 2).mean())) for h in (one, mean, cut)]
    assert dd[1] < 0.6 * dd[0] and dd[2] < 0.6 * dd[0], dd
    kinds = [C.kinds[int(k)] for k in C.kind(C._beside(np.full(4, 100.0), np.array([0.0, 11.0, 15.0, 22.0])))]
    assert kinds[:3] == ['concrete', 'concrete', 'asphalt'] and kinds[3] == 'grass', kinds
    for f, word in ((dict(kind='rails', s=50, surface='metal'), 'surface'), (dict(kind='pothole', s=50, edge=0.01), 'edge')):
        try:
            course.Course(dict(TAXIWAY, features=[f]))
        except ValueError as e:
            assert 'features[0]' in str(e) and word in str(e), str(e)
        else:
            raise AssertionError('accepted: %r' % (f,))
    return ('a concrete taxiway 23 m wide with shoulders: the second difference of the height from step to step at 10 m/s and 200 steps a '
            'second is %.2f mm rms under a point, %.2f under the mean of a contact patch 0.3 m square, %.2f with C.height(xy, cut=0.6); '
            'pavement, shoulder and grass are where the description puts them; a key its feature does not read is refused'
            % (1e3 * dd[0], 1e3 * dd[1], 1e3 * dd[2]))


if failed:
    print('course ways: FAILED: ' + ', '.join(failed))
    sys.exit(1)
print('ok course_ways')
