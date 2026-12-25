# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the two reviews of the first paving found (kit/paving.py), each finding as a check that fails on that version
(the second review's: the same rules give the same road in any order of calls and whatever is switched off; a hole
written back for a wet road asks the course for water; a window too long for a render is refused with the length
it can have; the loose things' sampler gets one scale). The first review's:
a strip takes only its own faces and lays its stones only there; a mesh is moved in metres, also without a
close-up, a tall repair keeps its height, a close-up's grid is in world metres and a ground of one face is not
said to be divided; a road edge without grass or stones builds; a neighbour's pictures,
objects and node groups stay; a layer looked at while it is off comes back; relief is 0 beside the surface and
where there is no place; nothing changes after write_back; a control out of its range is refused at once; a wet
mark does not outlive the tree it was made for; a close-up that is refused changes nothing; loose things lie on
the mesh that is there; repairs placed by rule stay on the road; the shapes of the loose things are objects of
the scene, under the ground's own name.

    python paving_review.py TREE        exit 0 = pass     (Blender's Python; starts headless Blender once; no GPU, no render)

Every check runs, also after one has failed: the lines say which finding it was.
"""
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import paving  # noqa: E402

results = []
PATCH = dict(kind='patch', s=3.0, d=0.0, length=1.0, width=1.0, height=0.010)


def check(name, fn, limit=120):
    """Run one check; a check that does not end within `limit` seconds has failed (a control that never ends)."""
    def late(*_):
        raise TimeoutError('did not end within %d s' % limit)
    signal.signal(signal.SIGALRM, late)
    signal.alarm(limit)
    try:
        fn()
        results.append((name, None))
    except Exception as e:
        results.append((name, '%s: %s' % (type(e).__name__, ' '.join(str(e).split())[:240])))
    finally:
        signal.alarm(0)


def strip(length=8.0, seed=3):
    return paving.Paving('asphalt_old', s=(0.0, length), d=(-3.0, 3.0), width=5.5, seed=seed, cell=0.04)


def yard(length=8.0, seed=7):
    """The second subject of a check: a yard of concrete slabs, without an edge and without lanes."""
    return paving.Paving('concrete', s=(0.0, length), d=(-6.0, 6.0), width=None, seed=seed, cell=0.04)


def off_and_on():
    P = strip()
    paving.patches(P, per_100m=0.0, potholes=0.0, at=[PATCH])
    P.off('patches')
    P.digest('patches')
    P.on('patches')
    got = float(P.relief([3.0], [0.0], lanes=False)[0])
    assert abs(got - 0.010) < 1e-4, 'a repair of 10 mm reads %.1f mm after its layer was looked at while it was off' % (1000 * got)


def nowhere():
    P = strip()
    paving.patches(P, per_100m=0.0, potholes=0.0, at=[PATCH, dict(PATCH, s=7.9, height=0.020)])
    r = P.relief(np.array([3.0, np.nan, 20.0, 3.0]), np.array([0.0, np.nan, 0.0, 9.0]), lanes=False)
    assert abs(r[0] - 0.010) < 1e-4 and r[1] == 0 and r[2] == 0 and r[3] == 0, 'relief on it, nowhere, beyond its end, beside it: %s' % r
    z = P.height_fn()(np.array([3.0, 3.5]), 0.0)                            # an array with a single number
    assert np.shape(z) == (2,), np.shape(z)


def after_write_back():
    for P in (strip(), yard()):
        paving.patches(P, per_100m=0.0, potholes=0.0, at=[PATCH])
        paving.write_back(P, [])
        try:
            paving.patches(P, per_100m=0.0, potholes=0.0, at=[dict(PATCH, s=5.0)])
        except ValueError:
            continue
        raise AssertionError('a repair added after write_back was taken: the course would never hear of it')


def bad_controls():
    for call in (lambda P: paving.cracks(P, long=1.1), lambda P: paving.cracks(P, edge=1.1), lambda P: paving.paint(P, dash=(0.0, 0.0))):
        try:
            call(strip(40.0))
        except ValueError:
            continue
        raise AssertionError('a control out of its range was taken')


def on_the_road():
    for seed in (5, 134):
        P = strip(80.0, seed)
        paving.cracks(P)
        paving.patches(P, potholes=2.0)
        out = [f['s'] for f in P.features('patches') if not 0.0 <= f['s'] <= 80.0]
        assert not out, 'seed %d: a repair has its middle at s = %.2f on a road that ends at 80' % (seed, out[0])
    yard = paving.Paving('concrete', s=(0.0, 8.0), d=(-0.5, 0.5), width=None, seed=5, cell=0.04)
    paving.patches(yard, per_100m=500.0, potholes=200.0)                    # a yard one metre wide: nothing has room to spare


def bare_edge():
    P = strip()
    paving.edges(P, grass=0.0, stones=0.0)
    paving.points(P)
    paving.edges(P, grass=0.0001)
    paving.points(P)


def tall_repair():
    for P in (strip(), yard()):
        paving.patches(P, per_100m=0.0, potholes=0.0, at=[dict(PATCH, height=0.050)])
        top = float(P.maps('patches').get('rise_range', 0.03))              # what the picture the material reads can hold
        assert top >= 0.050, 'a repair of 50 mm is cut off at %.0f mm in the picture' % (1000 * top)


def any_order():
    def road(ground, order, hide=False):
        P = ground(80.0)
        rules = dict(cracks=lambda: paving.cracks(P, alligator=0.3), patches=lambda: paving.patches(P, potholes=2.0),
                     seams=lambda: paving.seams(P, share=0.5, patch_edges=0.5))
        for name in order:
            rules[name]()
            if hide and name == 'cracks':
                P.off('cracks')
        P.on('cracks')
        return [P.digest(name) for name in ('cracks', 'patches', 'seams')]
    for ground in (strip, yard):
        first = road(ground, ('cracks', 'patches', 'seams'))
        assert road(ground, ('seams', 'patches', 'cracks')) == first, \
            'the same rules with the same seed, called in another order, give another ground (%s)' % ground.__name__
        assert road(ground, ('cracks', 'patches', 'seams'), hide=True) == first, \
            'repairs laid while the cracks were switched off are other repairs (%s)' % ground.__name__


def water_in_holes():
    for P in (strip(), yard()):
        paving.patches(P, per_100m=0.0, potholes=0.0, at=[dict(kind='pothole', s=3.0, d=0.0, length=0.8, width=0.8, depth=0.05)])
        spec = paving.write_back(P, {'route': [{'straight': 8}]}, water=0.02)
        hole = [f for f in spec['features'] if f['kind'] == 'pothole'][0]
        assert hole.get('water') == 0.02, 'a hole written back for a wet ground asks for no water: %s' % hole
        for e in spec.get('relief', []):
            assert 0.0 < e['water'] < e['depth'], e


BLENDER = r'''
import sys
sys.path.insert(0, '@KIT@')
import bpy, numpy as np
import paving
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)


def taken(ob, mat):
    idx = np.zeros(len(ob.data.polygons), np.int32)
    ob.data.polygons.foreach_get('material_index', idx)
    return np.isin(idx, [i for i, m in enumerate(ob.data.materials) if m == mat]), idx


def strip_only():
    g = paving.plane('b2', 8.0, 8.0, cell=0.25)
    P = paving.surface(g, 'concrete', width=2.0, margin=0.5, seed=1, cell=0.05, loose=False)
    t, idx = taken(g, P.material)
    assert 0 < t.sum() < 0.6 * len(t), 'a strip 2 m wide took %d of %d faces' % (t.sum(), len(t))
    assert all(g.data.materials[i] is None for i in set(idx[~t].tolist())), 'the faces beside the strip were given a material'


def stones_on_its_faces():
    g = paving.plane('b2b', 8.0, 4.0, cell=0.25, origin=(0, 20, 0))
    sv = np.empty(len(g.data.vertices), np.float32)
    g.data.attributes['s'].data.foreach_get('value', sv)
    g.data.attributes['kind'].data.foreach_set('value', ((sv > 1.9) & (sv < 6.1)).astype(np.int32))
    P = paving.surface(g, 'gravel', where=[0], seed=2, cell=0.05)
    t, _ = taken(g, P.material)
    assert 0 < t.sum() <= len(t) // 2, 'gravel asked for on kind 0 took %d of %d faces' % (t.sum(), len(t))
    name = P.scatter['stones'][0]
    dg = bpy.context.evaluated_depsgraph_get()
    xs = [i.matrix_world.translation.x for i in dg.object_instances if i.is_instance and i.parent.original.name == name]
    inside = sum(1 for x in xs if 2.5 < x < 5.5)
    assert len(xs) > 50 and inside == 0, '%d of %d stones lie on faces that are not the surface' % (inside, len(xs))


def metres_are_metres():
    g = paving.plane('b3', 8.0, 4.0, cell=0.25, origin=(0, 40, 0))
    P = paving.surface(g, 'asphalt_old', width=3.0, seed=3, cell=0.05, relief='true', loose=False)
    nodes = P.material.node_tree.nodes
    disp = [n for n in nodes if n.type == 'DISPLACEMENT']
    assert disp and P.material.displacement_method == 'BOTH', "relief='true' made no displacement"
    assert disp[0].space == 'WORLD', "the mesh is moved in the object's own units: a scaled ground gets other heights"
    assert not any(n.type == 'ATTRIBUTE' and n.attribute_name == 'pave_close' for n in nodes), \
        "relief='true' alone moves nothing: it waits for the mask of a close-up"


def one_face():
    g = paving.plane('b3q', 4.0, 4.0, cell=4.0, origin=(0, 160, 0))
    P = paving.surface(g, 'concrete', seed=1, cell=0.1, loose=False)
    said = sum(n for _, _, n in paving.close_up(P, grid=0.01))
    ev = g.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert said == 0 and len(ev.polygons) == 1, \
        'a ground of one face, where no point can move, is said to have %d faces after the close-up and has %d' % (said, len(ev.polygons))


def grid_is_world_metres():
    g = paving.plane('b3s', 8.0, 4.0, cell=0.25, origin=(0, 180, 0))
    g.scale = (4.0, 4.0, 1.0)                                               # the ground was scaled: its faces are 1 m wide
    P = paving.surface(g, 'concrete', seed=1, cell=0.1, loose=False)
    paving.close_up(P, grid=0.1)
    ev = g.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    wide = (len(g.data.polygons) / len(ev.polygons)) ** 0.5
    assert wide <= 0.12, 'on a ground scaled four times a close-up at 0.1 m leaves faces %.2f m wide' % wide


def long_window_refused():
    g = paving.plane('km', 1000.0, 6.0, cell=0.5, origin=(0, 200, 0))
    P = paving.surface(g, 'concrete', seed=1, cell=0.5, loose=False)
    try:
        paving.close_up(P, grid=0.02)
    except ValueError as e:
        assert ' m long' in str(e), 'the refusal does not say how long the window can be: %s' % e
        return
    raise AssertionError('a kilometre divided to 2 cm (25 million faces) was accepted: no render worker holds it')


def one_scale():
    g = paving.plane('long', 400.0, 6.0, cell=0.5, origin=(0, 220, 0))
    P = paving.surface(g, 'gravel', seed=2, cell=0.25)
    carrier = bpy.data.objects[P.scatter['stones'][0]]
    group = next(m.node_group for m in carrier.modifiers if m.type == 'NODES')
    scales = set()
    for n in group.nodes:
        if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD' and n.inputs[0].is_linked:
            src = n.inputs[0].links[0].from_node
            if src.bl_idname == 'GeometryNodeInputNamedAttribute' and src.inputs['Name'].default_value in ('s', 'd'):
                scales.add(round(n.inputs[1].default_value, 9))
    assert len(scales) == 1, 'the sampler of the loose things gets s and d at %d scales: on a long road its table grows with their ratio' % len(scales)


def neighbours_keep_theirs():
    im = bpy.data.images.new('JETTY_stretch', 4, 4)
    ob = bpy.data.objects.new('JETTY_stones', bpy.data.meshes.new('JETTY_other'))
    ng = bpy.data.node_groups.new('JETTY_stones', 'GeometryNodeTree')
    g = paving.plane('m7', 6.0, 4.0, cell=0.25, origin=(0, 60, 0))
    twin = bpy.data.objects.new('m7_twin', g.data)
    P = paving.surface(g, 'gravel', name='JETTY', seed=4, cell=0.05)
    assert im.name == 'JETTY_stretch' and ob.name == 'JETTY_stones' and ng.name == 'JETTY_stones'
    assert len(ob.modifiers) == 0 and len(ob.data.vertices) == 0, "another builder's object was used for the stones"
    assert 'stones' in P.scatter and bpy.data.objects[P.scatter['stones'][0]] != ob
    assert twin.data != g.data and len(twin.data.materials) == 0, 'an object that shared the mesh was paved with it'


def wet_mark_goes():
    g = paving.plane('m10', 6.0, 4.0, cell=0.25, origin=(0, 80, 0))
    P = paving.surface(g, 'asphalt_old', width=3.0, seed=3, cell=0.05, loose=False)
    P.material['wet'] = 'asphalt'
    paving.paint(P, centre='solid')
    assert P.material.get('wet') is None, 'the tree was made again and the material still says it is wet'


def refused_whole():
    g = paving.plane('m14', 60.0, 12.0, cell=0.25, origin=(0, 100, 0))
    P = paving.surface(g, 'concrete', seed=1, cell=0.1, loose=False)
    n, before = len(g.data.polygons), set(bpy.data.objects.keys())
    try:
        paving.close_up(P, grid=0.0005)
    except ValueError:
        pass
    else:
        raise AssertionError('47 million faces were not refused')
    assert len(g.data.polygons) == n and len(g.modifiers) == 0 and set(bpy.data.objects.keys()) == before, 'the refused call changed the ground'
    paving.close_up(P, grid=0.07, s=(1.0, 3.0))
    paving.close_up(P, grid=0.5, s=(1.0, 3.0))
    ev = g.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(g.data.polygons) == n and len(ev.polygons) == n and set(bpy.data.objects.keys()) == before, \
        'after a coarser second close-up %d faces are rendered where the ground has %d' % (len(ev.polygons), n)


def loose_things_lie_on_it():
    g = paving.plane('m6', 10.0, 4.0, cell=0.25, origin=(0, 120, 0))
    P = paving.surface(g, 'asphalt_old', width=3.0, seed=3, cell=0.05)
    paving.patches(P, per_100m=0.0, potholes=0.0, at=[dict(kind='pothole', s=6.0, d=0.0, length=0.8, width=0.8, depth=0.06)])
    paving.close_up(P, grid=0.06, s=(0.0, 2.0))
    me = bpy.data.objects[P.scatter['stones'][0]].data
    ps, lift = np.empty(len(me.vertices), np.float32), np.empty(len(me.vertices), np.float32)
    me.attributes['ps'].data.foreach_get('value', ps), me.attributes['lift'].data.foreach_get('value', lift)
    far = ps > 3.0
    assert far.sum() >= 20, far.sum()
    assert lift[far].min() > -0.005, 'stones at the hole lie %.0f mm under a mesh that is not moved there' % (-1000 * lift[far].min())


def shapes_in_the_scene():
    col = bpy.data.collections.new('QUAY')                                  # a builder's package: its collection, its prefix
    bpy.context.scene.collection.children.link(col)
    g = paving.plane('QUAY_ground', 6.0, 4.0, cell=0.25, origin=(0, 140, 0), collection=col)
    P = paving.surface(g, 'dirt_track', width=3.0, seed=2, cell=0.05)
    carriers = [v[0] for v in P.scatter.values()]
    dg = bpy.context.evaluated_depsgraph_get()
    shapes = {i.object.original.name for i in dg.object_instances if i.is_instance and i.parent.original.name in carriers}
    assert len(shapes) >= 2, shapes
    lost = shapes - {o.name for o in bpy.context.scene.objects}
    assert not lost, 'the shapes that are instanced are in no scene (%s): an id pass cannot say whose they are' % sorted(lost)[0]
    assert all(n.startswith('QUAY_') and bpy.data.objects[n].hide_render for n in shapes), sorted(shapes)[:2]


for fn in (strip_only, stones_on_its_faces, metres_are_metres, one_face, grid_is_world_metres, neighbours_keep_theirs, wet_mark_goes,
           refused_whole, loose_things_lie_on_it, shapes_in_the_scene, long_window_refused, one_scale):
    try:
        fn()
        print('CHECK %s ok' % fn.__name__)
    except Exception as e:
        print('CHECK %s FAILED %s: %s' % (fn.__name__, type(e).__name__, ' '.join(str(e).split())[:240]))
print('CHECKS done')
'''

FINDING = dict(strip_only=2, stones_on_its_faces=2, metres_are_metres=3, tall_repair=3, one_face=3, grid_is_world_metres=3, bare_edge=4,
               shapes_in_the_scene=5, loose_things_lie_on_it=6,
               neighbours_keep_theirs=7, off_and_on=8, nowhere=9, after_write_back=9, wet_mark_goes=10, bad_controls=11,
               refused_whole=14, on_the_road=15,
               long_window_refused=102, one_scale=102, water_in_holes=103, any_order=104)   # 101 to 104: the second review's B1 to B4

check('any_order', any_order)
check('water_in_holes', water_in_holes)
check('off_and_on', off_and_on)
check('nowhere', nowhere)
check('after_write_back', after_write_back)
check('bad_controls', bad_controls, limit=5)
check('on_the_road', on_the_road)
check('bare_edge', bare_edge)
check('tall_repair', tall_repair)
assert 'bpy' not in sys.modules

with tempfile.TemporaryDirectory() as tmp:
    script = Path(tmp) / 'review.py'
    script.write_text(BLENDER.replace('@KIT@', str(tree / 'kit')))
    p = subprocess.run(['blender', '-b', '--factory-startup', '--disable-autoexec', '-t', '4', '--python-exit-code', '1', '-P', str(script)],
                       cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=700)
lines = [ln.split(' ', 3) for ln in p.stdout.splitlines() if ln.startswith('CHECK ')]
for ln in lines:
    results.append((ln[1], None if ln[2] == 'ok' else ln[3] if len(ln) > 3 else 'failed'))
if p.returncode != 0 or 'CHECKS done' not in p.stdout:
    results.append(('blender', 'the checks in Blender did not run to their end: ' + ' '.join(p.stdout[-600:].split())))

bad = 0
for name, why in sorted(results, key=lambda r: (FINDING.get(r[0], 99), r[0])):
    print('finding %s  %-24s %s' % (FINDING.get(name, '-'), name, 'ok' if why is None else 'FAILED  ' + why))
    bad += why is not None
missing = set(FINDING) - {n for n, _ in results}
if missing:
    print('not run: ' + ', '.join(sorted(missing)))
if bad or missing:
    sys.exit(1)
print('PASS')
