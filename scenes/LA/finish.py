"""Seat the interfaces of the detailed second arm. Dimensions in metres.

All work is local to the named parts. The carrier, its 490 mm pull, the arm
motion, the jumper endpoints and the fixed plug and socket faces stay keyed
by their original builders. Skip interfaces still using the shared stand-ins.
"""
import bpy
import bmesh
import numpy as np


def _mesh(name):
    obj = bpy.data.objects.get(name)
    if (obj and obj.type == 'MESH' and not obj.hide_render and obj.users_collection
            and obj.data and obj.data.users == 1 and len(obj.data.vertices)):
        return obj


def _coords(points):
    a = np.empty((len(points), 3), np.float32)
    points.foreach_get('co', a.ravel())
    return a


def _ease(x, a, b):
    u = np.clip((x-a)/(b-a), 0., 1.)
    return u*u*(3.-2.*u)


def _jumper(name, side=0, lip=False):
    """Carry a small routing offset in every pose, including the rigid handles."""
    o = _mesh(name)
    if not o or not o.parent or o.get('finish_route') or not o.data.shape_keys:
        return
    me = o.data
    keys = me.shape_keys.key_blocks
    if not len(keys) or keys[0].name != 'HOSES_Rest' or 'HOSES_Extension' not in keys:
        return
    p = _coords(keys[0].data)
    _, y, z = p.T
    d = np.zeros_like(p)
    if side:
        # Outer returns descend in front of the two vertical service feeds
        # at Y 2.498. Keep the comb, swages, rear shoulder and tie fixed.
        rear = _ease(y, 1.52, 2.22)*_ease(z, .25, .58)
        if np.any((y > 2.41) & (z < .91) & (z > .32)):
            d[:, 1] -= rear * (.193 if side < 0 else .28)
            d[:, 0] -= side*.067*_ease(y, 1.56, 2.15)*_ease(z, .25, .43)*_ease(z, 1.1, .69)
    attached = d.copy()
    if lip and _mesh('COUPLE_Platen'):
        # Starboard necks just graze the rolled back edge of the platen.
        a = o.parent.get('connected')
        if not isinstance(a, (float, int)):
            return
        w = .026*_ease(z, .252, .385)*_ease(z, .575, .402)*_ease(y, 1.47, 1.18)
        d[:, 0] += np.sin(a)*w
        d[:, 1] += np.cos(a)*w
    if not np.any(d):
        return
    for key in keys:
        delta = attached if key.name == 'HOSES_Extension' else d
        key.data.foreach_set('co', (_coords(key.data)+delta).ravel())
    me.vertices.foreach_set('co', (p+d).ravel())
    me.update()
    o['finish_route'] = True


def _bed():
    """The shared transverse beam disappears with SPAN's replacement truss.
    Bridge the resulting 277 mm gap under the rear nine-way termination."""
    comb, sill = _mesh('HOSES_Comb'), _mesh('SPAN_Bolster')
    if not comb or not sill or not comb.parent or comb.parent != sill.parent:
        return
    name = 'FINISH_Comb bed'
    if (bpy.data.objects.get(name) or not len(sill.data.materials)
            or abs(sill.location.y-comb.location.y-1.59)>.002):
        return
    # Bound the repair by the two actual seating faces, from the arm end.
    c = _coords(comb.data.vertices)
    q = _coords(sill.data.vertices)
    foot = q[(abs(q[:,0]) > .93) & (abs(q[:,1]-.72) < .08)]
    if not len(foot) or abs(c[:,1].mean()-2.30)>.06:
        return
    low, high = float(foot[:,2].max()), float(c[:,2].min())
    if abs(low+.0595) > .005 or abs(high-.2175) > .005:
        return
    b = bmesh.new()
    for x, y, z, w, l, h in [
            (0,2.307,low+.01,1.432,.170,.023),
            (0,2.31,(high+low)/2,1.397,.162,high-low-.032),
            (0,2.31,high-.009,1.429,.185,.021),
            # The centre hose enters obliquely ahead of the common comb.
            (0,2.207,.155,.144,.065,.154)]:
        block = bmesh.ops.create_cube(b, size=1.)['verts']
        bmesh.ops.scale(b, vec=(w,l,h), verts=block)
        bmesh.ops.translate(b, vec=(x,y,z), verts=block)
    m = bpy.data.meshes.new(name)
    b.to_mesh(m)
    b.free()
    m.materials.append(sill.data.materials.get('SPAN_iron') or sill.data.materials[0])
    bed = bpy.data.objects.new(name, m)
    comb.users_collection[0].objects.link(bed)
    bed.parent, bed.location = comb.parent, comb.location
    edge = bed.modifiers.new('Machined edge','BEVEL')
    edge.width, edge.segments, edge.harden_normals = .003, 2, True


def _slides():
    """The stock sleeve axes were along the bridge. SPAN's new cylinders
    follow the actual withdrawal axis. Seat the moving rods concentrically
    and keep the existing counter-travelling bearings in the gland mouths.
    """
    car = _mesh('COUPLE_Crosshead')
    glands = _mesh('SPAN_Glands')
    blocks = [_mesh('COUPLE_Bearing.'+s) for s in ('L','R')]
    if not car or not glands or not all(blocks) or not _mesh('SPAN_Sleeve lining'):
        return
    if not car.parent or car.parent.parent != glands.parent or any(o.parent != car.parent for o in blocks):
        return
    if car.get('finish_slides') or any(o.data.shape_keys for o in [car]+blocks):
        return
    # Validate both profiles before touching any of the meshes.
    xyz = _coords(car.data.vertices)
    tip = xyz[abs(xyz[:,1]-1.208) < .0001]
    if not len(tip) or abs(abs(tip[:,0]).mean()-.439)>.001 or abs(tip[:,2].mean()+.150)>.001:
        return
    g = _coords(glands.data.vertices)
    if not len(g) or abs(g[:,2].min()+.317)>.001 or abs(g[:,2].max()+.125)>.001:
        return
    # In carrier coordinates the new slide axes are X ±470, Z -221 mm.
    # Remove the now unsupported adapters to the retired, skew stock guides.
    collars = []
    for side, obj, y in zip((-1,1), blocks, (1.161,1.045)):
        b = bmesh.new()
        b.from_mesh(obj.data)
        collars.append(b)
        off_axis = [v for v in b.verts if abs(v.co.x - side*.439)>.05 or abs(v.co.y-y)>.025]
        # Include every vertex of the old bridge and its wide clamp.
        for v in off_axis:
            v.tag=True
        for v in off_axis:
            for edge in v.link_edges:
                w=edge.other_vert(v)
                if not w.tag:
                    w.tag=True
                    off_axis.append(w)
        # Only the original two 240-vertex pieces may be taken out.
        # Leave a later builder's different bearing assembly entirely alone.
        if len(off_axis) != 480 or len(b.verts)-len(off_axis) != 656:
            for bm in collars:
                bm.free()
            return
        bmesh.ops.delete(b, geom=off_axis, context='VERTS')
        bmesh.ops.translate(b, vec=(side*.031,1.275-y,-.071), verts=list(b.verts))
    # Move the rail assemblies by rigid island, including their end plates.
    b = bmesh.new()
    b.from_mesh(car.data)
    for v in b.verts:
        if v.tag or v.co.z >= -.075:
            continue
        island = [v]
        v.tag=True
        for u in island:
            for edge in u.link_edges:
                w = edge.other_vert(u)
                if not w.tag:
                    w.tag=True
                    island.append(w)
        if not all(.39 < abs(u.co.x) < .49 and .425 < u.co.y < 1.21 and u.co.z < -.03 for u in island):
            continue
        for u in island:
            u.co.x += .031 if u.co.x > 0 else -.031
            u.co.z -= .071
            if u.co.y > 1.18:
                # Keep 100 mm of engagement in the attached pose.
                u.co.y += .19
    for obj, bm in zip([car]+blocks, [b]+collars):
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
    car['finish_slides']=True


def _pivot():
    rotor = _mesh('SPAN_Kingpin valve')
    if (not rotor or not _mesh('TOWER_No 2 manifold') or rotor.get('finish_fit')
            or rotor.data.shape_keys):
        return
    # The nearest fixed union is 0.634 m off-axis. Turn down the rim and
    # its bolt circle together to pass inside it through the complete swing.
    p = _coords(rotor.data.vertices)
    y0 = -rotor.location.y
    r = np.hypot(p[:,0], p[:,1]-y0)
    rim = (r < .59) & (p[:,2] > .88)
    if not np.any(rim) or abs(r[rim].max()-.589)>.001:
        return
    p[rim,0] *= .84
    p[rim,1] = y0 + (p[rim,1]-y0)*.84
    rotor.data.vertices.foreach_set('co',p.ravel())
    rotor.data.update()
    rotor['finish_fit']=True


def finish():
    _slides()
    _pivot()
    _bed()
    feed = _mesh('SPAN_Service pipes')
    if feed:
        _jumper('HOSES_Jumper_01_Lagging',-1)
    _jumper('HOSES_Jumper_08_Braid',lip=True)
    _jumper('HOSES_Jumper_09_Neoprene',1 if feed else 0,lip=True)
