"""Small junction repairs for One more portion. Only affect the original static meshes."""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _mesh(name):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'MESH' and ob.data.polygons and not ob.hide_render:
        return ob


def _tree(ob):
    world = ob.matrix_world
    return BVHTree.FromPolygons([world @ v.co for v in ob.data.vertices],
                                [p.vertices[:] for p in ob.data.polygons])


def _ledger():
    timber = _mesh('HATCH_inner rain ledger')
    pipe = _mesh('ROOM_cold supply')
    if not timber or not pipe or timber.data.users != 1 or timber.data.shape_keys:
        return
    # Keep the lower edge covering the tin penetration. Plane just the top
    # of the board where the pipe's round wall plate needs clearance.
    verts = timber.data.vertices
    if len(verts) != 8 or not _tree(timber).overlap(_tree(pipe)):
        return
    upper = [v for v in verts if abs((timber.matrix_world @ v.co).z - 2.7605) < .0001]
    if len(upper) == 4:
        for v in upper:
            v.co.z -= .005
        timber.data.update()


def _street():
    steps = _mesh('SHOPS_chipped_steps')
    ground = [_mesh(n) for n in ('STREET_flags', 'STREET_dressed crowns')]
    if not steps or not all(ground):
        return
    lip = _tree(steps)
    road = [_tree(ob) for ob in ground]
    # STREET packs several disconnected parts per item. Group the blade
    # with its vein, and every third stem with its extra twig. Leave other
    # batches alone if a later version changes their topology.
    batches = [('STREET_fig and laurel', [27+30]*51),
               ('STREET_stripped stems', [25,25,25+8]*9+[25]),
               ('STREET_grit drifts', [10]*820)]
    for name, sizes in batches:
        ob = _mesh(name)
        if not ob or ob.data.users != 1 or ob.data.shape_keys or ob.modifiers:
            continue
        me = ob.data
        if len(me.vertices) != sum(sizes) or not ob.matrix_world.is_identity:
            continue
        hit = {v for _, face in lip.overlap(_tree(ob)) for v in me.polygons[face].vertices}
        if not hit:
            continue
        start = 0
        moved = 0
        for size in sizes:
            indices = range(start, start+size)
            start += size
            if hit.isdisjoint(indices):
                continue
            # A short push out from under the step preserves the scatter.
            points = [me.vertices[i].co.copy() for i in indices]
            if not all(-7.43 < p.y < -7.17 for p in points):
                continue
            clearance = []
            for p in points:
                p.y += .081
                for surface in road:
                    pt = surface.ray_cast((p.x,p.y,.06), (0,0,-1), .08)[0]
                    if pt is not None:
                        clearance.append(p.z - pt.z)
            if not clearance or abs(min(clearance)) > .014:
                continue
            dz = -min(clearance) - .00015
            for i, p in zip(indices,points):
                me.vertices[i].co = p + Vector((0,0,dz))
            moved += 1
        if moved:
            me.update()
            print('SET', name, moved, 'cleared the shop step')


def finish():
    bpy.context.view_layer.update()
    _ledger()
    _street()
