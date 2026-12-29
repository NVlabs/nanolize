"""Clear moving controls and seat the shared markings against the built wing."""
import bpy


def _clear_rail(side, sign):
    rail = bpy.data.objects.get('PODS_' + side + '_Shoulders')
    shoe = bpy.data.objects.get('TRIM_' + side + '.Folded_edges.2')
    if not rail or not shoe or rail.type != 'MESH' or shoe.type != 'MESH':
        return
    if not shoe.parent or not rail.parent or shoe.parent.parent != rail.parent:
        return
    if not rail.data.vertices or not shoe.data.vertices or rail.data.users != 1:
        return

    # The control hinges about local Y. Its spanwise clearance is constant
    # through the trim cue. Measure from the actual fold, not the bare duct.
    relative = rail.matrix_local.inverted_safe() @ shoe.parent.matrix_local @ shoe.matrix_local
    inner = min(sign * (relative @ v.co).y for v in shoe.data.vertices)
    outer = max(sign * v.co.y for v in rail.data.vertices)
    inset = outer - (inner - .002)
    if not (7.003 < inner < 7.020 and 0.00001 < inset < .015):
        return

    # Narrow only the outboard flange. Leave the screw seats intact through
    # 6.993 m and translate the last 5 mm as a unit to retain the rolled edge.
    width = outer - .005 - 6.993
    if width <= inset:
        return
    for v in rail.data.vertices:
        span = sign * v.co.y
        if span > 6.993:
            v.co.y -= sign * inset * min(1., (span - 6.993) / width)
    rail.data.update()


def _mesh(name):
    ob = bpy.data.objects.get(name)
    if (ob and ob.type == 'MESH' and ob.data and ob.data.users == 1
            and ob.data.polygons and not ob.data.shape_keys):
        return ob


def _panel_lines(side):
    """Stop shared strokes at inspection seals and fit them to the rolled nose."""
    import base
    import bmesh
    from mathutils.bvhtree import BVHTree

    prefix = 'G_001.' + side + '.'
    marks = _mesh(prefix+'Skin.seam')
    wing, tip = _mesh(prefix+'Ogive'), _mesh(prefix+'Tip')
    if not marks or not wing or not tip:
        return
    if any(o.parent != wing.parent or o.matrix_local != wing.matrix_local for o in (marks, tip)):
        return
    dg = bpy.context.evaluated_depsgraph_get()
    skins = [BVHTree.FromObject(o, dg) for o in (wing, tip)]
    lamp = _mesh('TRIM_'+side+'.Recessed_surround') and _mesh(prefix+'NavSeat')
    bm = bmesh.new()
    bm.from_mesh(marks.data)
    remove = []
    # The shared flat strokes have four private vertices each. Don't touch
    # rings, screw heads, connected meshes or replacement detail.
    for f in list(bm.faces):
        if len(f.verts) != 4 or any(len(v.link_faces) != 1 for v in f.verts):
            continue
        x,y,z = f.calc_center_median()
        ay = abs(y)
        if abs(x-35.90) < .0001 and all(abs(abs(v.co.x-x)-.0021)<.0001 for v in f.verts):
            # The 220 mm blanks sit exactly on this joint. Terminate the
            # 100 mm seam segments inside each 5 mm gasket.
            for cy in (1.96,3.47,5.07,6.76):
                if abs(ay-cy) > .159:
                    continue
                ends = [v for v in f.verts if abs(abs(v.co.y)-cy)<.1075]
                if len(ends)==4:
                    remove.append(f)
                elif len(ends)==2:
                    for v in ends:
                        other = min((q for q in f.verts if q not in ends),
                                    key=lambda q: abs(q.co.x-v.co.x))
                        if abs(other.co.y-v.co.y) < .001:
                            continue
                        end = (cy + (.1075 if ay>cy else -.1075)) * (1 if y>0 else -1)
                        v.co = v.co.lerp(other.co,(end-v.co.y)/(other.co.y-v.co.y))
            continue
        # Short transverse marks over the tightest curvature. Their first
        # 106 mm chord cuts through both surfaces of the wing.
        # First two segments of shared._wing_markings, from 42 to 253.2 mm.
        dx = x - base.LE(ay)
        if min(abs(dx-.0948), abs(dx-.2004)) > .0001:
            continue
        if any(abs(abs(v.co.y-y)-.003)>.0001 for v in f.verts):
            continue
        at_seat = lamp and abs(ay-12.27)<.0001
        if at_seat and dx<.15:
            # This segment ends within the lamp seat. Clear the last 10 mm
            # of its tapered heel on the next segment below.
            remove.append(f)
            continue
        tree = skins[0 if ay < base.TIP_START else 1]
        sign = 1 if z > (base.Z(x,ay)+base.Z(x,ay,False))*.5 else -1
        a,b,c,d = [v.co.copy() for v in f.verts]
        if abs(a.x-b.x) < .1:
            continue
        if at_seat:
            for p in (a,b,c,d):
                p.x = max(p.x, base.LE(ay)+.1586)
        # The long root chord needs a finer grid across the paint as
        # well. Even 6 mm of span crosses several facets on the nose.
        nx, ny = (24, 4) if ay < 4.1 and dx < .15 else (8, 1)
        prev = None
        for k in range(nx+1):
            left, right = a.lerp(b,k/nx), d.lerp(c,k/nx)
            row = []
            for j in range(ny+1):
                p = left.lerp(right,j/ny)
                hit = tree.ray_cast((p.x,p.y,sign*4),(0,0,-sign))[0]
                if hit is None:
                    bm.free()
                    return
                p.z = hit.z + sign*.0009
                row.append(bm.verts.new(p))
            if prev:
                for j in range(ny):
                    face = (prev[j],row[j],row[j+1],prev[j+1])
                    bm.faces.new(face).material_index = f.material_index
            prev = row
        remove.append(f)
    if remove:
        bmesh.ops.delete(bm,geom=[v for f in remove for v in f.verts],context='VERTS')
        bm.to_mesh(marks.data)
        marks.data.update()
    bm.free()


def _walk_paint():
    """Wrap the walk stripe over SKIN's raised joint and keep its scuffs."""
    import base
    import bmesh
    from mathutils.bvhtree import BVHTree

    ink = _mesh('G_001.Starboard.Skin.ink')
    scuffs = _mesh('SKIN_DryScuffs')
    edge = _mesh('SKIN_WalkEdge')
    if not ink or not scuffs or not edge:
        return
    if any(o.parent != ink.parent or o.matrix_local != ink.matrix_local for o in (edge, scuffs)):
        return
    if not all(.0014 < v.co.z-base.Z(v.co.x,v.co.y) < .0015 for v in ink.data.vertices):
        return

    bm = bmesh.new()
    bm.from_mesh(ink.data)
    # Height above camber in mm. Keep the paint just above each shoulder,
    # dropping to a thin film outside the last roll at 10.9 mm.
    profile = ((-16,.18),(-10,.23),(-6.5,.54),(-3.6,1.04),
               (3.6,1.04),(6.5,.54),(10,.23),(16,.18))
    for f in list(bm.faces):
        x,y,z = f.calc_center_median()
        if not (37.15 < x < 40.02 and abs(y-3.95)<.0001 and len(f.verts)==4):
            continue
        if any(len(v.link_faces)!=1 or abs(abs(v.co.y-y)-.016)>.0001 for v in f.verts):
            continue
        ends = min(v.co.x for v in f.verts), max(v.co.x for v in f.verts)
        last = None
        for dy,h in profile:
            t = y+dy*.001
            row = [bm.verts.new((u,t,base.Z(u,t)+.001*h)) for u in ends]
            if last:
                bm.faces.new((*last,*reversed(row))).material_index = f.material_index
            last = row
        for v in list(f.verts):
            bm.verts.remove(v)

    # Fleck depths in the original package refer to the flat quad.
    old = BVHTree.FromObject(ink,bpy.context.evaluated_depsgraph_get())
    new = BVHTree.FromBMesh(bm)
    heights = []
    for v in scuffs.data.vertices:
        x,y,z = v.co
        a,b = [tree.ray_cast((x,y,0),(0,0,-1))[0] for tree in (old,new)]
        if a is None or b is None:
            bm.free()
            return
        heights.append(z+b.z-a.z)
    bm.to_mesh(ink.data)
    bm.free()
    ink.data.update()
    for v,z in zip(scuffs.data.vertices,heights):
        v.co.z = z
    scuffs.data.update()


def finish():
    bpy.context.view_layer.update()
    _clear_rail('Port', -1)
    _clear_rail('Starboard', 1)
    _panel_lines('Port')
    _panel_lines('Starboard')
    _walk_paint()
