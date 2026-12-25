# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The shared ground as mesh (kit/course.py: pieces, mesh).

1. (numpy) The pieces of the made ground of a lane with a bend, and of hairpins: every vertex lies, to the last
   bit, on C.height without the waves its grid cannot carry (cut = twice the spacing there; with whole=True on
   C.height itself); every point has s, d and kind and locate() gives its s, d back; welded by position the pieces
   are one surface with one border (no gap, no edge that three faces use); every face looks up. A stretch with
   detail (a 2 cm grid set in a rim of the usual points) joins its neighbours the same way, is 25 times as dense
   and carries every wave. Beside the road the mesh without the short waves is several times less ragged from
   one point to the next than the one with them: what broke the shadows of round 1 at the grid's size.
2. (Blender, on a CPU) course.mesh with land: objects of all four parts, each with point attributes s, d (FLOAT)
   and kind (INT), a UV map in metres, smooth faces and its own normals pointing up; with whole=True the vertices
   as stored (single precision) lie within 0.2 mm of C.height; welded by position the whole ground is one surface
   whose only border is the land's outer one; the road's UVs are (s, d); saved, and opened again with scripts off,
   it is all there. course.water_mesh makes a flat object at the water's level for a puddle.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403
import numpy as np  # noqa: E402

sys.path.insert(0, str(tree / 'kit'))
import course  # noqa: E402

LANE = {"seed": 3, "width": 4.2, "route": [{"straight": 60}, {"right": 70, "radius": 40}, {"crest": 1.0, "over": 40}, {"left": 100, "radius": 22, "grade": 0.05}, {"straight": 60}],
        "sides": {"left": [{"verge": 1.2}, {"ditch": 1.4, "depth": 0.35}], "right": [{"verge": 0.8}, {"bank": 1.2, "rise": 0.7}]},
        "along": [{"from": 100, "to": 120, "kind": "gravel"}], "features": [{"kind": "pothole", "s": 30, "d": 0.5}], "ground": {"hills": 10, "far": 120}}
HAIR = {"seed": 9, "width": 3.4, "surface": "gravel", "heading": 10,
        "route": [{"straight": 60, "grade": 0.069}, {"left": 160, "radius": 8, "width": 4.6}, {"straight": 60, "width": 3.4}, {"right": 160, "radius": 8}, {"straight": 50}],
        "ground": {"fall": [0.0, 0.4], "hills": 4, "blend": 5, "far": 100},
        "sides": {"left": [{"verge": 0.5}, {"ditch": 0.8, "depth": 0.25}], "right": [{"verge": 0.5}, {"drop": 1.5}]}}


def border(parts):
    """Weld the pieces by position; -> points, edges used once, edges used more than twice, loops of the border."""
    co = np.concatenate([p['co'] for p in parts])
    _, inv = np.unique(co, axis=0, return_inverse=True)
    inv = inv.ravel()
    edges, base = [], 0
    for p in parts:
        for f in (p['quads'], p['tris']):
            for i in range(f.shape[1]):
                edges.append(np.stack([inv[base + f[:, i]], inv[base + f[:, (i + 1) % f.shape[1]]]], axis=1))
        base += len(p['co'])
    e = np.sort(np.concatenate(edges), axis=1)
    u, cnt = np.unique(e, axis=0, return_counts=True)
    once = u[cnt == 1]
    nxt = {}
    for a, b in once.tolist():
        nxt.setdefault(a, []).append(b)
        nxt.setdefault(b, []).append(a)
    assert all(len(v) == 2 for v in nxt.values()), 'the border forks: %d points' % sum(len(v) != 2 for v in nxt.values())
    seen, loops = set(), 0
    for start in nxt:
        if start in seen:
            continue
        loops += 1
        a, prev = start, None
        while a not in seen:
            seen.add(a)
            a, prev = (nxt[a][0] if nxt[a][0] != prev else nxt[a][1]), a
    return int(inv.max()) + 1, len(once), int((cnt > 2).sum()), loops


def up(p):
    c = p['co']
    for f in (p['quads'], p['tris']):
        if len(f):
            a, b, d = c[f[:, 0]], c[f[:, 1]], c[f[:, 2]]
            assert ((b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0]) > 0).all(), p['name']


# 1. the pieces as arrays
for name, spec, kw in (('lane', LANE, dict(near=20.0, piece=40.0)), ('hairpins', HAIR, dict(near=20.0, piece=40.0, fine=0.125, coarse=0.5)),
                       ('lane with detail', LANE, dict(near=12.0, piece=20.0, s0=40.0, s1=100.0, detail=[[62.0, 70.0]]))):
    C = course.Course(spec)
    parts = course.pieces(C, **kw)
    assert {p['part'] for p in parts} == {'road', 'left', 'right'} and len({p['name'] for p in parts}) == len(parts)
    worst = 0.0
    for p in parts:
        assert np.array_equal(p['co'][:, 2], C.height(p['co'], cut=p['cut'])), p['name']     # on the function, to the last bit
        assert np.array_equal(p['cut'], 2.0 * p['step'])
        assert len(p['s']) == len(p['d']) == len(p['kind']) == len(p['step']) == len(p['co'])
        s2, d2 = C.locate(p['co'])
        worst = max(worst, float(np.abs(s2 - p['s']).max()), float(np.abs(d2 - p['d']).max()))
        up(p)
    assert worst < 1e-6, worst
    points, once, many, loops = border(parts)
    assert many == 0 and loops == 1, (name, many, loops)
    kinds = sorted({C.kinds[k] for p in parts for k in np.unique(p['kind'])})
    print('course mesh: %s: %d pieces, %d points; s and d of every point agree with locate to %.0e m; one surface with one border of %d edges; kinds %s'
          % (name, len(parts), points, worst, once, kinds))
    if 'detail' in kw:
        road = [p for p in parts if p['part'] == 'road']
        dense = [len(p['co']) / (p['s'].max() - p['s'].min()) for p in road]
        assert max(dense) > 20 * min(dense) and abs(min(float(p['step'].min()) for p in road) - 0.02) < 1e-9, dense
        fine = [p for p in road if p['step'].min() < 0.05][0]
        inner = fine['step'] < 0.05
        assert np.array_equal(fine['co'][inner, 2], C.height(fine['co'][inner]))            # a 2 cm grid carries every wave
    rag = {}
    for whole in (True, False):                              # halfway between two points of the apron: the mesh against the ground it stands for
        ps = course.pieces(C, whole=whole, **kw)
        dev = []
        for p in ps:
            if whole:
                assert np.array_equal(p['co'][:, 2], C.height(p['co'])) and p['cut'] is None
            if p['part'] != 'road':
                far = np.flatnonzero(p['step'] > 0.3)
                i, j = far[:-1], far[1:]
                pair = (j == i + 1) & (p['s'][i] == p['s'][j])       # neighbours across, in one row
                i, j = i[pair], j[pair]
                mid = 0.5 * (p['co'][i, :2] + p['co'][j, :2])
                ground = C.height(mid) if whole else C.height(mid, cut=np.maximum(p['cut'][i], p['cut'][j]))
                dev.append(0.5 * (p['co'][i, 2] + p['co'][j, 2]) - ground)
        rag[whole] = float(np.sqrt(np.mean(np.concatenate(dev) ** 2)))
    print('course mesh: %s: halfway between two points of the apron the mesh lies %.1f mm (RMS) from the ground with every wave in its points, %.1f mm '
          'from the ground without the waves its grid cannot carry' % (name, 1e3 * rag[True], 1e3 * rag[False]))
    assert rag[False] < 0.75 * rag[True], rag
C = course.Course(LANE)
road = [p for p in course.pieces(C, near=20.0, piece=40.0) if p['part'] == 'road']
assert all(abs(float(np.diff(np.unique(p['s'])).max()) - 0.1) < 1e-9 for p in road)        # the road's grid: 0.1 m unless asked otherwise
assert 'gravel' in {C.kinds[k] for p in road for k in np.unique(p['kind'])}
try:
    course.pieces(C, near=2.0)
except ValueError as e:
    assert 'near' in str(e)
else:
    raise AssertionError('near=2 accepted')

# 2. in Blender
MAKE = r'''
import sys, json
args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import bpy, numpy as np
import course
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
C = course.load(args[1])
every = course.mesh(C, near=16, far=90, piece=60, fine=0.2, coarse=0.8, name='EVERY', whole=True)
worst = 0.0
for o in every:                                              # with every wave in the points: on C.height itself
    co = np.zeros(len(o.data.vertices) * 3, dtype=np.float32); o.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3).astype(np.float64)
    worst = max(worst, float(np.abs(co[:, 2] - C.height(co)).max()))
    bpy.data.objects.remove(o)
objs = course.mesh(C, near=16, far=90, piece=60, fine=0.2, coarse=0.8, name='GROUND')
out = dict(names=[o.name for o in objs], parts=sorted({o['part'] for o in objs}), worst=worst, up=1.0, verts=0, left_out=0.0)
W = course.Course({"seed": 2, "width": 4.0, "route": [{"straight": 80}], "crown": 0.0,
                   "features": [{"kind": "hollow", "s": 40, "d": 0.5, "size": [5, 2], "depth": 0.04, "water": 0.03, "name": "puddle"}]})
ponds = course.water_mesh(W, name='WATER')
pc = np.array([list(v.co) for v in ponds[0].data.vertices], dtype=np.float64)
zs = [float(z) for z, w in zip(pc[:, 2], W.water(pc)) if w > 0.0]              # the wet points: all at the level
assert (pc[:, 2] <= W.height(pc) + W.water(pc) + 1e-5).all() and all(p.use_smooth for p in ponds[0].data.polygons)
out['ponds'] = [len(ponds), len(zs), max(zs) - min(zs), ponds[0]['level'] - max(zs), float(W.water(np.array([[40.0, 0.5]]))[0]), len(ponds[0]['outline']),
                ponds[0].data.uv_layers[0].name, float(ponds[0]['level'] - W.height(np.array([[40.0, 0.5]]))[0])]
for o in objs:
    me = o.data
    n = len(me.vertices)
    co = np.zeros(n * 3, dtype=np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3).astype(np.float64)
    out['left_out'] = max(out['left_out'], float(np.abs(co[:, 2] - C.height(co)).max()))
    out['verts'] += n
    assert me.attributes['s'].data_type == 'FLOAT' and me.attributes['d'].data_type == 'FLOAT' and me.attributes['kind'].data_type == 'INT'
    assert all(me.attributes[k].domain == 'POINT' for k in ('s', 'd', 'kind')) and me.uv_layers[0].name == 'UVMap'
    assert all(p.use_smooth for p in me.polygons) and list(o['kinds']) == C.kinds and o['zone'] >= 0
    nz = np.zeros(len(me.corner_normals) * 3, dtype=np.float32); me.corner_normals.foreach_get('vector', nz)
    out['up'] = min(out['up'], float(nz.reshape(-1, 3)[:, 2].min()))
    if o['part'] == 'road':                                  # u along the route, v to the left, in metres
        s = np.zeros(n, dtype=np.float32); me.attributes['s'].data.foreach_get('value', s)
        d = np.zeros(n, dtype=np.float32); me.attributes['d'].data.foreach_get('value', d)
        uv = np.zeros(len(me.loops) * 2, dtype=np.float32); me.uv_layers[0].data.foreach_get('uv', uv)
        vi = np.zeros(len(me.loops), dtype=np.int32); me.loops.foreach_get('vertex_index', vi)
        assert np.abs(uv.reshape(-1, 2) - np.stack([s[vi], d[vi]], axis=1)).max() < 1e-6
        s2, d2 = C.locate(co)
        assert np.abs(s2 - s).max() < 1e-3 and np.abs(d2 - d).max() < 1e-3
# one surface: weld by position, count the faces on every edge
co, faces, base = [], [], 0
for o in objs:
    me = o.data
    c = np.zeros(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get('co', c); co.append(c.reshape(-1, 3))
    faces += [[base + v for v in p.vertices] for p in me.polygons]
    base += len(me.vertices)
co = np.concatenate(co)
_, inv = np.unique(co, axis=0, return_inverse=True)
inv = inv.ravel()
edges = {}
for f in faces:
    w = [int(inv[v]) for v in f]
    for a, b in zip(w, w[1:] + w[:1]):
        k = (a, b) if a < b else (b, a)
        edges[k] = edges.get(k, 0) + 1
first = {}
for i, v in enumerate(inv):
    first.setdefault(int(v), i)
once = [k for k, n in edges.items() if n == 1]
mid = np.array([(co[first[a]] + co[first[b]]) / 2 for a, b in once], dtype=np.float64)
dist = np.abs(C.locate(mid[:, :2])[1])
out.update(edges=len(edges), once=len(once), many=sum(1 for n in edges.values() if n > 2), inner=int((dist < 60).sum()), faces=len(faces))
bpy.ops.wm.save_as_mainfile(filepath=args[2])
json.dump(out, open(args[3], 'w'))
'''
CHECK = r'''
import sys, json
import bpy
args = sys.argv[sys.argv.index('--') + 1:]
obs = [o for o in bpy.data.objects if o.name.startswith('GROUND_')]
ok = all(set(('s', 'd', 'kind')) <= set(o.data.attributes.keys()) and o.data.uv_layers and 'kinds' in o and 'part' in o for o in obs)
json.dump(dict(n=len(obs), ok=bool(ok), verts=sum(len(o.data.vertices) for o in obs), handlers=len(bpy.app.handlers.frame_change_pre)), open(args[0], 'w'))
'''
(root / 'make.py').write_text(MAKE)
(root / 'check.py').write_text(CHECK)
course.save(course.Course(LANE), root / 'lane.json')
blend(str(root / 'make.py'), tree / 'kit', root / 'lane.json', root / 'ground.blend', root / 'made.json')
made = json.loads((root / 'made.json').read_text())
assert made['parts'] == ['land', 'left', 'right', 'road'] and 'GROUND_road_000' in made['names'] and 'GROUND_land_000' in made['names'], made
assert made['worst'] < 2e-4 and made['up'] > 0.2 and 1e-3 < made['left_out'] < 0.3, made
pd = made['ponds']
assert pd[0] == 1 and pd[1] >= 9 and pd[2] < 1e-6 and abs(pd[3]) < 1e-5 and 0.005 < pd[4] <= 0.0301 and pd[5] >= 16 and pd[6] == 'UVMap' and abs(pd[7] - pd[4]) < 1e-9, pd
assert made['many'] == 0 and made['inner'] == 0 and made['once'] > 0, made
blend(str(root / 'check.py'), root / 'back.json', src=str(root / 'ground.blend'))
back = json.loads((root / 'back.json').read_text())
assert back['ok'] and back['n'] == len(made['names']) and back['verts'] == made['verts'] and back['handlers'] == 0, back
print('course mesh: in Blender %d objects (%s), %d vertices, %d faces; largest |vertex - C.height| %.1e m with every wave in the mesh (the usual mesh '
      'leaves out up to %.0f mm); %d edges, %d on the outer border, none open nearer than 60 m to the route, none used by three faces; saved and read '
      'back with scripts off; a puddle %.0f mm deep as one flat object of %d points at its level'
      % (len(made['names']), ', '.join(made['parts']), made['verts'], made['faces'], made['worst'], 1e3 * made['left_out'], made['edges'], made['once'],
         1e3 * pd[4], pd[1]))
print('ok course_mesh')
