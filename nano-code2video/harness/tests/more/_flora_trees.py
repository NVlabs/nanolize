# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Run inside Blender by flora_trees.py.
  build KIT KIND ...   make the kinds and check what every tree must be; prints HASH lines for the caller
  save KIT FILE        a few trees with wind, saved
  open KIT             (Blender opened the saved file) the file moves by itself and needs nothing of the kit"""
import hashlib
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
mode, kit = argv[0], argv[1]


def co(me):
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


def tris(me):
    n = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_total', n)
    return int((n - 2).sum())


def digest(me):
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].uv.foreach_get('vector', uv)
    return hashlib.sha1(np.round(co(me), 4).tobytes() + np.round(uv, 5).tobytes()).hexdigest()[:16]


if mode == 'build':
    sys.path[:0] = [kit, kit + '/flora']
    import trees
    assert set(argv[2:]) <= set(trees.kinds()), trees.kinds()
    assert all(isinstance(v, str) and v for v in trees.kinds().values())
    for kind in argv[2:]:
        a, b, c = trees.make(kind, seed=3), trees.make(kind, seed=3), trees.make(kind, seed=4)
        assert len(a['lods']) == 3 and len(a['tris']) == 3
        # the same tree twice, and a copy placed in the scene, are new objects on the same meshes
        assert all(x.data is y.data and x is not y for x, y in zip(a['lods'], b['lods'])), kind
        p = trees.place(a, (5.0, 1.0, 0.0), 30.0, 1.1, lod=1)
        assert p.data is a['lods'][1].data and abs(p.scale[0] - 1.1) < 1e-6
        # another seed is another tree
        assert c['lods'][0].data is not a['lods'][0].data
        assert digest(c['lods'][0].data) != digest(a['lods'][0].data), kind
        assert len(c['lods'][0].data.vertices) != len(a['lods'][0].data.vertices), kind
        w, d, h = a['size_m']
        for i, ob in enumerate(a['lods']):
            me = ob.data
            n = tris(me)
            assert n == a['tris'][i], (kind, i, n, a['tris'])
            assert 0 < n <= trees.BUDGET[i], '%s level %d has %d triangles, budget %d' % (kind, i, n, trees.BUDGET[i])
            assert len(me.materials) >= 1 and all(m is not None for m in me.materials), (kind, i)
            mi = np.empty(len(me.polygons), np.int32)
            me.polygons.foreach_get('material_index', mi)
            assert mi.max() < len(me.materials)
            for at in ('flora', 'wind', 'wind_pivot'):
                assert at in me.attributes, (kind, i, at)
            v = co(me)
            size = (v[:, 0].max() - v[:, 0].min(), v[:, 1].max() - v[:, 1].min(), v[:, 2].max())
            # the near level is the measure. A card is the box of its branch, so the mesh of a card level may
            # stand out by the empty corners of its cards, but it is never much smaller and never taller
            for q, (got, want) in enumerate(zip(size, (w, d, h))):
                low, high = (0.998, 1.002) if i == 0 else (0.75, 1.06 if q == 2 else 1.45)
                assert low * want - 0.01 <= got <= high * want + (0.01 if i == 0 else 0.4), '%s level %d measures %s, size_m says %s' % (
                    kind, i, np.round(size, 2), np.round((w, d, h), 2))
            print('HASH %s %d %s' % (kind, i, digest(me)))
        print('TREE %s height %.1f size %s tris %s built in %.1fs' % (kind, a['height'], np.round(a['size_m'], 1), a['tris'], a['seconds']))
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            assert ob.material_slots and all(s.material is not None for s in ob.material_slots), ob.name
    try:
        trees.make('palm')
        raise SystemExit('an unknown kind must be refused')
    except KeyError as e:
        assert 'spruce' in str(e)
    if 'spruce' in argv[2:]:
        # at the edge of a wood a spruce is green down to the grass on its open side and bare behind
        e = trees.make('spruce', seed=5, height=16.0, crowding=0.4, light_from=0.0)
        me = e['lods'][0].data
        mid = np.empty(len(me.polygons) * 3, np.float32)
        me.polygons.foreach_get('center', mid)
        mi = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get('material_index', mi)
        mid = mid.reshape(-1, 3)[mi == 1]
        low = mid[mid[:, 2] < 1.5]
        front, behind = int((low[:, 0] > 0.5).sum()), int((low[:, 0] < -0.5).sum())
        print('EDGE spruce: %d faces of foliage below 1.5 m on the open side, %d behind' % (front, behind))
        assert front > 50 and front > 10 * behind, (front, behind)
        # toward() turns that side to the nearest point of a line; a placed tree can lean or lie
        line = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
        got = [trees.toward(q, line) for q in ((2.0, 2.0), (2.0, -3.0), (14.0, 5.0), (-3.0, 0.0))]
        assert np.allclose(got, [-90.0, 90.0, 180.0, 0.0], atol=1e-6), got
        p = trees.place(e, (0.0, 0.0, 0.0), turn_deg=90.0, lean_deg=60.0, lod=2)
        up = np.array(p.rotation_euler.to_matrix().col[2])
        assert np.allclose(up, [0.0, 0.866, 0.5], atol=1e-3), up
        assert tuple(trees.place(e, (1.0, 0.0, 0.0), 30.0).rotation_euler)[:2] == (0.0, 0.0)
        # a larch turns and sheds, a spruce keeps what it has; a wet material carries the mark wet.wetten looks for
        for kind, sheds in (('larch', True), ('spruce', False)):
            green, late = trees.make(kind, seed=6, height=12.0), trees.make(kind, seed=6, height=12.0, season=0.9, wet=0.7)
            had, has = ((np.array([q.material_index for q in t['lods'][0].data.polygons]) == 1).sum() for t in (green, late))
            assert (has < 0.4 * had) == sheds and (sheds or has == had), (kind, int(had), int(has))
            assert all(m.get('wet') for m in late['lods'][0].data.materials), kind
            assert not any(m.get('wet') for m in green['lods'][0].data.materials), kind
    if 'oak' in argv[2:]:
        # an oak of a closed stand is a tall pole with a small high crown, not the dome of a field oak: a stand of
        # domes adds up to many times its ground and renders black. cover() gives that number and says so
        alone, closed = trees.make('oak', seed=2, height=22.9), trees.make('oak', seed=2, height=22.9, crowding=0.9)
        me = closed['lods'][0].data
        z = np.array([q.center[2] for q in me.polygons if q.material_index == 1])
        wide, lowest = max(closed['size_m'][:2]), float(np.percentile(z, 5))
        got = [trees.cover(t, 476) for t in (alone, closed)]
        print('STAND oak: grown alone %.1f m wide, in a stand %.1f m wide with leaves from %.1f m; 476 a hectare cover %.1f and %.1f times'
              % (max(alone['size_m'][:2]), wide, lowest, got[0], got[1]))
        assert wide < 0.45 * 22.9 and lowest > 0.3 * 22.9, (wide, lowest)
        assert got[0] > trees.CLOSED > got[1], got
        assert abs(trees.cover([alone, closed], 476) - 0.5 * sum(got)) < 1e-6
        # the scene's limit of transparent bounces is raised as far as the picture needs and no further
        assert 32 <= bpy.context.scene.cycles.transparent_max_bounces < 64, bpy.context.scene.cycles.transparent_max_bounces

elif mode == 'save':
    sys.path[:0] = [kit, kit + '/flora']
    import trees
    import wind
    sc = bpy.context.scene
    birch, spruce = trees.make('birch', seed=1, height=7.0), trees.make('spruce', seed=1, height=8.0)
    placed = [trees.place(birch, (0.0, 0.0, 0.0), name='T_birch'), trees.place(spruce, (6.0, 0.0, 0.0), lod=1, name='T_spruce_mid'),
              trees.place(spruce, (12.0, 3.0, 0.0), lod=2, name='T_spruce_far')]
    still = trees.place(birch, (-6.0, 0.0, 0.0), name='T_still')
    mods = wind.sway(placed, strength=0.6, gust=0.6, seed=2)
    assert len(mods) == 3, mods
    # the wind can be left out of the motion blur and put back; the same modifier is used again
    assert all(o.cycles.use_deform_motion for o in placed)
    assert wind.sway(placed[:1], strength=0.6, gust=0.6, seed=2, blur=False)[0] == mods[0] and not placed[0].cycles.use_deform_motion
    assert wind.sway(placed[:1], strength=0.6, gust=0.6, seed=2)[0] == mods[0] and placed[0].cycles.use_deform_motion
    assert len(placed[0].modifiers) == 1
    cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
    sc.collection.objects.link(cam)
    cam.location, cam.rotation_euler = (3.0, -30.0, 3.0), (1.5708, 0.0, 0.0)
    sc.camera = cam
    sc.frame_start, sc.frame_end = 1, 24
    bpy.ops.wm.save_as_mainfile(filepath=argv[2])

elif mode == 'open':
    sys.path.insert(0, kit)
    import idpass
    assert not any(m in sys.modules for m in ('trees', 'wind', 'flora')), 'the kit was imported'
    sc = bpy.context.scene
    names, kinds = idpass.moving(sc, sc.camera, [1, 12, 24])
    assert {'T_birch', 'T_spruce_mid', 'T_spruce_far'} <= set(names) and 'T_still' not in names, names
    assert kinds['shape'] == 3, kinds
    blocks = list(bpy.data.objects) + list(bpy.data.materials) + list(bpy.data.node_groups) + list(bpy.data.meshes) + list(bpy.data.worlds)
    drivers = sum(len(b.animation_data.drivers) for b in blocks if getattr(b, 'animation_data', None))
    assert drivers == 0 and len(bpy.data.texts) == 0, (drivers, len(bpy.data.texts))
    for im in bpy.data.images:
        if im.name.startswith('FLORA_'):
            assert im.packed_file is not None, im.name + ' is not in the file'

    def shape(name, frame):
        sc.frame_set(frame)
        ob = bpy.data.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get())
        return co(ob.data).copy()
    for name in ('T_birch', 'T_spruce_mid', 'T_spruce_far', 'T_still'):
        a, b = shape(name, 1), shape(name, 12)
        step = np.linalg.norm(a - b, axis=1)
        lever = np.empty(len(a) * 3, np.float32)                    # 0 on the trunk, more the further out on a branch
        bpy.data.objects[name].data.attributes['wind'].data.foreach_get('vector', lever)
        low = (a[:, 2] < 0.3) & (lever[0::3] == 0.0)                 # the foot of the trunk, not a low branch
        print('MOVES %s most %.4f m, at the foot %.5f m' % (name, step.max(), step[low].max()))
        if name == 'T_still':
            assert step.max() == 0.0
        else:
            assert 0.002 < step.max() < 0.6, (name, step.max())       # it moves, and it does not fly apart
            assert step[low].max() < 0.004, (name, step[low].max())   # the foot stays where it stands
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            assert ob.material_slots and all(s.material is not None for s in ob.material_slots), ob.name
print('OK', mode)
