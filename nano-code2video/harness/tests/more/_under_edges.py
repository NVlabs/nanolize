# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The Blender side of under_edges.py."""
import contextlib
import io
import sys
from pathlib import Path

import bpy
import numpy as np

kit, tmp = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, kit)
import idpass
from flora import under

bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh(name, x, y, height):
    n = len(x)
    v = [(a, b, height(a, b)) for b in y for a in x]
    q = [(i, i + 1, i + n + 1, i + n) for i in range(len(v) - n) if i % n != n - 1]
    m = bpy.data.meshes.new(name)
    m.from_pydata(v, [], q)
    m.update()
    ob = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def contacts():
    a = mesh('A', [0, 1], [0, 2], lambda x, y: 0)
    b = mesh('B', [2, 3], [0, 2], lambda x, y: 4)
    g = under.Ground([a, b], cell=.1)
    f, = under.cover(g, [under.layer('sticks', [('twig', 1)], 200, slope=(0, 90))])
    assert len(f.data.vertices) > 600
    for v in f.data.vertices:
        x, y, z = v.co
        assert x <= 1 or x >= 2, ('gap', x)
        assert abs(z - (4 if x >= 2 else 0)) < 1.e-4, (x, z)
    assert not g.inside([[1.01, 1]])[0]
    mod = a.modifiers.new('land', 'DISPLACE')
    mod.strength, mod.mid_level = 1., 0.
    assert abs(under.Ground(a).height([[.5, 1]])[0] - 1.) < 1.e-4


def rims():
    # Beside a hole the slope is the ground's own, not a cliff down to the mean of everything.
    a = mesh('A2', [0, 1], [0, 2], lambda x, y: 0)
    b = mesh('B2', [2, 3], [0, 2], lambda x, y: 4)
    g = under.Ground([a, b], cell=.1)
    assert g.slope[g.ok].max() < 1., g.slope[g.ok].max()


def paths():
    terrain = mesh('T', [-1, 1], [-1, 1], lambda x, y: 0)
    line = [(-1, 0), (1, 0)]
    g = under.Ground(terrain, passes=line, pass_width=.6, near=[[0., 0.]])
    assert np.allclose(g.cam[0, 0], np.sqrt(2.))
    assert np.allclose(g.edge[20, 20], -.3)


def overrides():
    t = mesh('Plot', [-1, 1], [-1, 1], lambda x, y: 0)
    g = under.Ground(t)
    line = np.array([[-1, 0], [1, 0]])
    assert not under.cover(g, 'meadow', near=line + 100, only=['turf'])
    assert not under.cover(g, 'meadow', passes=[line], pass_width=3., worn=1., only=['turf'])
    assert g.cam is None and not g.lines
    under.floor(g, 'verge', near=line, litter=0.)
    assert g.cam is not None and len(t.data.polygons) > 1


def distances():
    rng = np.random.default_rng(2026)
    lines = [rng.uniform(-3, 3, (5, 2)) for _ in range(60)]
    widths = rng.uniform(.1, 1., len(lines))
    g = under.Ground(lambda xy: xy[:, 0] * 0, bounds=(-1, -1, 1, 1),
                     cell=.05, passes=lines, pass_width=widths)
    y, x = np.indices(g.edge.shape) * g.cell - 1
    d = np.full_like(x, np.inf)
    tangent = np.zeros_like(g.along)
    for line, width in zip(lines, widths):
        for p, q in zip(line, line[1:]):
            a, b = q - p
            u = np.clip(((x - p[0]) * a + (y - p[1]) * b) / (a*a + b*b), 0, 1)
            dist = np.hypot(x - p[0] - u * a, y - p[1] - u * b) - width / 2
            tangent[dist < d] = (q - p) / np.hypot(a, b)
            d = np.minimum(d, dist)
    assert np.allclose(g.edge, d, atol=1.e-10, rtol=0)
    assert np.allclose(g.along, tangent)


def recipes():
    rec = under.mix('meadow')
    rec['layers'][0]['per_m2'] = 0
    assert under.mix('meadow')['layers'][0]['per_m2'] > 0


def shared():
    a = mesh('ground', [0, 1], [0, 1], lambda x, y: 0)
    b = a.copy()
    bpy.context.scene.collection.objects.link(b)
    b.location.x = 5.
    under.floor(a, 'meadow', litter=0)
    assert not b.data.materials and not b.data.color_attributes


def water():
    pools = []
    for dx in (0, 10):
        t = mesh('ditch', dx + np.linspace(-3, 3, 61), [-4, 4], lambda x, y: -.65 * np.exp(-(x - dx)**2 / .7))
        g = under.Ground(t)
        pools.append(under.floor(g, 'ditch', litter=0)['water'])
    assert all(o is not None for o in pools)
    assert sum(o.get('under_kind') == 'water' for o in bpy.context.scene.objects) == 2
    under.floor(g, 'ditch', water=0, litter=0)
    assert [o for o in bpy.context.scene.objects if o.get('under_kind') == 'water'] == pools[:1]


def ivy():
    bpy.ops.mesh.primitive_cylinder_add(radius=.2, depth=3., location=(0, 0, 1.5))
    post = bpy.context.object
    reserved = 'UNDER_climb_' + post.name + '_s7'
    other = bpy.data.objects.new(reserved, None)
    bpy.context.scene.collection.objects.link(other)
    plant = under.climb(post, seed=7, height=1., cover=.2)
    assert bpy.data.objects.get(reserved) == other and plant.parent == post


def cache():
    a = under.make('fern', seed=100)
    for o in a['lods']:
        bpy.data.objects.remove(o, do_unlink=True)
    b = under.make('fern', seed=100)
    assert b['tris'] == a['tris']
    assert b['lods'] == under.make('fern', seed=100)['lods']


def wet():
    for w in (.56, .64):
        for m in under.make('turf', wet=w)['lods'][0].data.materials:
            assert abs(m.node_tree.nodes['UNDER_wet'].outputs[0].default_value - w) < 1.e-6


def scale():
    for kind, size, expected in [('pebble', .04, .5), ('boulder', 1., 2.)]:
        m = under.make(kind, size=size)['lods'][0].data.materials[2]
        assert m['asset_scale_m'] == expected, (kind, m['asset_scale_m'])


def missing():
    lookup = under._scan_things
    try:
        under._scan_things = lambda k: []
        g = under.Ground(lambda xy: xy[:, 0] * 0, bounds=(0, 0, 1, 1))
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            assert not under.cover(g, [under.layer('flowers', [('scan_dandelion', 1)], 100)])
        assert 'scan_dandelion' in log.getvalue() and 'omitted' in log.getvalue()
    finally:
        under._scan_things = lookup


def scans():
    # A one-piece library. Changing seed keeps the piece but changes its press.
    me = bpy.data.meshes.new('Example')
    me.from_pydata([(0, 0, 0), (1., 0, 0), (.4, .2, 1.)], [], [(0, 1, 2)])
    mat = bpy.data.materials.new('Dry scan')
    mat.use_nodes = True
    me.materials.append(mat)
    lookup, loader = under._scan_things, getattr(under.assets, 'model', None)
    try:
        under._scan_things = lambda kind: [('example', 'one')]
        under.assets.model = lambda name, **kw: [bpy.data.objects.new(name, me)]
        a = under.make('scan_fern', seed=0, trodden=.8, wet=.56)
        b = under.make('scan_fern', seed=4, trodden=.8, wet=.56)
        c = under.make('scan_fern', seed=0, trodden=.81, wet=.64)
        assert a['seed'] == 0 and b['seed'] == 4
        assert a['lods'][0].data.vertices[2].co != b['lods'][0].data.vertices[2].co
        assert c['lods'][0]['under_trodden'] == .81
        assert c['lods'][0].data.materials[0]['under_wet'] == .64
        assert a['lods'][0].data.materials[0]['under_wet'] == .56
        assert me.vertices[2].co.z == 1 and 'wet' not in mat
    finally:
        under._scan_things = lookup
        if loader is None:
            del under.assets.model
        else:
            under.assets.model = loader


def count():
    g = under.Ground(lambda xy: 0 * xy[:, 0], bounds=(0, -15, 1000, 15), near=np.array([[0, 0], [1000, 0]]))
    fields = under.cover(g, 'verge', only=['long grass'], density=2.)
    f, = fields
    idx = np.empty(len(f.data.vertices), np.int32)
    f.data.attributes['idx'].data.foreach_get('value', idx)
    tris = np.array([len(bpy.data.objects[a].data.loop_triangles) for a in f['under_sources']], dtype=np.int64)
    expected = int(tris[idx].sum())
    assert expected > 2**31
    assert sum(under.cost(fields)['tris']) == expected
    print('EDGE counted', expected)


def budgets():
    over = []
    for kind in ('stone', 'rush', 'bramble', 'bracken', 'sward', 'brackenbed', 'stalks'):
        for seed in [*range(10), 36, 66, 70, 97, 1000, 4002, 6007]:
            a = under.make(kind, seed)
            actual = [len(o.data.loop_triangles) for o in a['lods']]
            assert a['tris'] == actual
            assert actual[0] > actual[1] > actual[2] > 0
            if any(t > limit for t, limit in zip(actual, under.KINDS[kind]['budget'])):
                over.append((kind, seed, actual))
    assert not over, over[:4]


def sparse():
    # 200 square metres in a 90,000 square metre bounding rectangle.
    plots = [mesh('Plot', [x, x + 10], [x, x + 10], lambda x, y: 0) for x in (0, 290)]
    g = under.Ground(plots, cell=.25)
    f, = under.cover(g, [under.layer('sticks', [('twig', 1)], 200, slope=(0, 90))])
    n = len(f.data.vertices)
    assert 37000 <= n <= 40400, n                       # 40,000 asked for; the rim of each plot is by chance
    assert 18000 <= sum(v.co.x < 20 for v in f.data.vertices) <= 21000


def longpath():
    # 20,000 samples of a camera's path on a kilometre must not cost a set build its time (it took ten minutes).
    import time
    t = time.time()
    path = np.stack([np.linspace(0, 1000, 20000), np.zeros(20000)], 1)
    g = under.Ground(lambda xy: 0 * xy[:, 0], bounds=(0, -15, 1000, 15), near=path)
    took = time.time() - t
    assert abs(g.cam[0, 0] - 15.) < 1.e-6 and took < 120, took
    print('EDGE dense path %.1f s' % took)


def function():
    # A ground that is a function (a course is one) is asked for its height at the very point, not at grid nodes.
    f = lambda xy: .8 * xy[:, 0] + .3 * np.sin(3 * xy[:, 1])
    g = under.Ground(f, bounds=(0, 0, 6, 6))
    o, = under.cover(g, [under.layer('sticks', [('twig', 1)], 20, slope=(0, 90), sink=0.)])
    p = np.array([v.co for v in o.data.vertices], float)
    assert len(p) > 500 and np.abs(p[:, 2] - f(p)).max() < 1.e-4, (len(p), np.abs(p[:, 2] - f(p)).max())


def refine():
    # One coarse quad of 10 m: the ground under the camera's path comes out fine wherever on it the path lies.
    for y in (0., 4.):
        t = mesh('Coarse', [-5, 5], [-5, 5], lambda a, b: 0)
        under.floor(t, 'meadow', near=np.array([[-5., y], [5., y]]), litter=0)
        size = [p.area ** .5 for p in t.data.polygons if abs(p.center.y - y) < 1. and abs(p.center.x) < 4.]
        assert size and max(size) < .06, (y, len(t.data.polygons), max(size) if size else None)
        bpy.data.objects.remove(t)


def slots():
    # A piece of a course that gives every face the slot of its kind (a face's kind is the kind at its middle): the
    # floor fills the slots of land, also on the faces at the road's edge that have one corner on the road, and the
    # bed under standing water beside the road; it adds no slot, leaves the road's slot as it is and plants
    # nothing on the road or in the water.
    x = [-4. + .5 * i for i in range(17)]
    t = mesh('Piece', x, [.5 * i for i in range(17)], lambda a, b: 0)
    me = t.data
    for label in ('COURSE_asphalt', 'COURSE_grass', 'COURSE_water'):
        me.materials.append(bpy.data.materials.new(label))
    kind = lambda a, b: 0 if abs(a) < 1.2 else (2 if a > 2.6 and b > 5.6 else 1)
    me.attributes.new('kind', 'INT', 'POINT').data.foreach_set('value', [kind(v.co.x, v.co.y) for v in me.vertices])
    for p in me.polygons:
        p.material_index = kind(p.center.x, p.center.y)
    t['part'], t['kinds'], t['slots'] = 'left', ['asphalt', 'grass', 'water'], ['asphalt', 'grass', 'water']
    road = sum(p.material_index == 0 for p in me.polygons)
    g = under.Ground(t, near=[[2., 0.], [2., 8.]])
    under.floor(g, 'meadow', litter=0)
    assert len(me.polygons) == 256, ('a course cuts its own close mesh; the floor cut it', len(me.polygons))
    names = [m.name for m in me.materials]
    assert len(names) == 3 and names[0] == 'COURSE_asphalt' and names[1].startswith('UNDER_floor') and names[2] == names[1], names
    assert sum(p.material_index == 0 for p in me.polygons) == road == 64, road
    assert not [m for m in bpy.data.materials if m.name in ('COURSE_grass', 'COURSE_water') and m.users], 'a face of land kept the empty material'
    f, = under.cover(g, [under.layer('patch', [('turf', 1)], 30)])
    p = np.array([v.co for v in f.data.vertices], float)
    on_road = int((np.abs(p[:, 0]) < 1. - g.cell).sum())      # the grid knows the road's edge to one cell
    in_water = int(((p[:, 0] > 3.) & (p[:, 1] > 6.)).sum())
    assert len(p) > 500 and not on_road and not in_water, (len(p), on_road, in_water, g.cell)


def reach():
    # A thing keeps all of itself off what passes, not only its origin: wood, stone and every plant that stands
    # 0.6 m high wholly, a lower plant but for a hand's width of overhang. Each instance's reach is the longest
    # side of its own box, as it is scaled.
    t = mesh('Flat', [-10, 10], [-10, 10], lambda a, b: 0)
    g = under.Ground(t, passes=[[(0, -10), (0, 10)]], pass_width=3.)
    for kind, tread in (('branch', 'stay'), ('boulder', 'stay'), ('bramble', 'none'), ('tussock', 'none')):
        f, = under.cover(g, [under.layer('things', [(kind, 1)], 2., tread=tread, slope=(0, 90))])
        n = len(f.data.vertices)
        p, scl, idx = np.empty(n * 3, np.float32), np.empty(n, np.float32), np.empty(n, np.int32)
        f.data.vertices.foreach_get('co', p)
        f.data.attributes['scl'].data.foreach_get('value', scl)
        f.data.attributes['idx'].data.foreach_get('value', idx)
        box = np.array([list(bpy.data.objects[nm]['under_box']) for nm in f['under_sources']])
        r = np.abs(box[:, [0, 1, 3, 4]]).max(1)[idx] * scl
        edge = np.abs(p.reshape(-1, 3)[:, 0]) - 1.5
        big = r >= .3
        over = np.where((box[:, 5][idx] * scl < .6) & (tread == 'none'), .25, 0.)
        assert n > 40 and big.any() and (edge[big] >= (r - over)[big] - .02).all(), (kind, n, float((edge - r + over)[big].min()))


def ownership():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    under._cache.clear()  # isolate the ID test from earlier deletions
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
    sc.render.resolution_x, sc.render.resolution_y = 96, 64
    bpy.ops.object.camera_add(location=(0, 0, 2))
    sc.camera = bpy.context.object
    sc.camera.data.type, sc.camera.data.ortho_scale = 'ORTHO', 2.
    g = under.Ground(lambda xy: 0 * xy[:, 0], bounds=(-1, -1, 1, 1))
    for package, lo, hi in [('WEST', -1, 0), ('EAST', 0, 1)]:
        c = bpy.data.collections.new(package)
        sc.collection.children.link(c)
        f, = under.cover(g, [under.layer('patch', [('turf', 1)], 140)], zone=(lo, -1, hi, 1), collection=c)
        assert len(f.data.vertices) > 200
    assert len(bpy.data.meshes) == 2 + 5 * 3, 'instances and owners should share source meshes'
    path = str(Path(tmp) / 'plots.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
    sc = bpy.context.scene
    idpass.prepare(sc)
    names = ['other', 'WEST', 'EAST']
    pkg = lambda o: next((i for i, k in enumerate(names) if o.name.startswith(k + '_')), 0)
    res, labels = idpass.count(sc, Path(tmp) / 'plots.exr', names, pkg, 96, 64)
    print('EDGE ID', res['by_package'])
    assert (labels[:, :35] == 1).mean() > .45 and (labels[:, -35:] == 2).mean() > .45
    assert res['by_package']['other']['pixel_share'] == 0
    for package in ('WEST', 'EAST'):
        assert all(o.name.startswith(package + '_') for o in bpy.data.collections[package].objects)


failed = []
for test in (contacts, rims, paths, overrides, distances, recipes, shared, water, ivy, cache, wet, scale,
             missing, scans, budgets, count, sparse, longpath, function, refine, slots, reach, ownership):
    try:
        test()
    except Exception as e:
        failed.append((test.__name__, repr(e)))
    else:
        print('EDGE pass', test.__name__, flush=True)
assert not failed, failed
print('EDGE all passed')
