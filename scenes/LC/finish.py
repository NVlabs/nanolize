"""C. Hammerhead clearance, the trench-to-bank join and gas render cost."""
import bpy
import bmesh
from mathutils import Vector


def _landing():
    # In the shared tower these straight members have a rectangular end
    # face at each end. Match those ends in Columns space, independently
    # of mesh indices, other members and any painted material changes.
    objects = bpy.data.objects
    if objects.get('Pad.L.Hammerhead') is None:
        return
    top = 380 * .3048
    for suffix in ('Lead oxide', 'Galvanized'):
        obj = objects.get('Pad.L.Headframe.' + suffix)
        if not obj or obj.type != 'MESH' or obj.data.shape_keys or obj.data.users != 1:
            continue
        bm = bmesh.new()
        try:
            bm.from_mesh(obj.data)
            ends = {}
            def key(pt):
                return tuple(round(v, 3) for v in pt)
            for face in bm.faces:
                if len(face.verts) == 4:
                    ends.setdefault(key(face.calc_center_median()), []).append(face)

            def member(a, c):
                for p in ends.get(key(a), ()):
                    for q in ends.get(key(c), ()):
                        verts = set(p.verts) | set(q.verts)
                        if len(verts) != 8:
                            continue
                        faces = {f for v in verts for f in v.link_faces}
                        if len(faces) == 6 and all(v in verts for f in faces for v in f.verts):
                            return p, q, list(verts) + list(faces) + list({e for f in faces for e in f.edges})

            changed = False
            def shorten(a, c, new_end):
                nonlocal changed
                part = member(a, c)
                if part:
                    for v in part[1].verts:
                        v.co += Vector(new_end) - Vector(c)
                    changed = True

            if suffix == 'Lead oxide':
                # Low removable spans under the jib, normal guard height
                # from the first clear stanchions to all four corners.
                for x in (-6.1, 6.1):
                    for h, low in ((.57, .21), (1.071, .408)):
                        z = top + h
                        part = member((x, -6.1, z), (x, 6.1, z))
                        if not part:
                            continue
                        p, q, geometry = part
                        for sign in (-1, 1):
                            cp = bmesh.ops.duplicate(bm, geom=geometry)['geom']
                            for v in cp:
                                if isinstance(v, bmesh.types.BMVert) and v.co.y * sign < 0:
                                    v.co.y = sign * 3.05
                        for v in list(p.verts) + list(q.verts):
                            v.co.y *= .5
                            v.co.z += low - h
                        changed = True
                    for y in (-1.525, 0., 1.525):
                        shorten((x, y, top), (x, y, top+1.074), (x, y, top+.415))
                # Near ladder stile stops just above last rung, below shed.
                shorten((6.36, 2.62, 30.48), (6.36, 2.62, 116.81),
                        (6.36, 2.62, top+.54))
            else:
                # Terminate the last stair handrails just past the last
                # upright. The full flight still reaches the top landing.
                for x in (-5.311, -4.173):
                    a = Vector((x, 2.22, top-3.048+.98))
                    c = Vector((x, -2.22, top+.98))
                    shorten(a, c, a.lerp(c, .81))
            if changed:
                bm.normal_update()
                bm.to_mesh(obj.data)
                obj.data.update()
        finally:
            bm.free()


def _trench():
    """Feather the lip of the short transfer solve where it meets the banks."""
    mat = bpy.data.materials.get('SPRAY_EMIT_S4_Channels.trench')
    if not mat or not mat.use_nodes:
        return
    tree = mat.node_tree
    if tree.nodes.get('Channel overlap'):
        return
    # The outer mouth solves continue well above this Z=10 m box.
    # Only the little horizontal jet is clipped at its top and ends.
    targets = []
    for node in tree.nodes:
        if node.type == 'PRINCIPLED_VOLUME':
            targets.extend([node.inputs['Density'], node.inputs['Emission Strength']])
        elif node.type == 'VOLUME_ABSORPTION':
            targets.append(node.inputs['Density'])
    if not targets:
        return
    link = tree.links.new
    pos = tree.nodes.new('ShaderNodeNewGeometry')
    pos.name = 'Channel overlap'
    xyz = tree.nodes.new('ShaderNodeSeparateXYZ')
    link(pos.outputs['Position'], xyz.inputs[0])

    def fade(axis, start, end):
        n = tree.nodes.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHERSTEP'
        link(xyz.outputs[axis], n.inputs[0])
        for i, v in enumerate((start, end, 1., 0.), 1):
            n.inputs[i].default_value = v
        return n.outputs[0]

    def times(x, y):
        n = tree.nodes.new('ShaderNodeMath')
        n.operation = 'MULTIPLY'
        link(x, n.inputs[0])
        link(y, n.inputs[1])
        return n.outputs[0]

    weight = times(fade('Z', -1., 9.5), times(fade('Y', 81., 88.), fade('Y', -53., -60.)))
    for pin in targets:
        if pin.is_linked:
            link(times(pin.links[0].from_socket, weight), pin)


def _march():
    """Budget the overlapping simulations. Keep all eight volume bounces."""
    import base
    sid = getattr(base, 'SID', '')
    if sid not in ('S1', 'S3', 'S4') or not bpy.data.collections.get('FIRE'):
        return
    sc = bpy.context.scene
    if sid in ('S1', 'S4') and bpy.data.collections.get('SPRAY'):
        # The shortest step wins where the grids overlap. These two shots
        # have spray and exhaust on the same rays. S3 needs its fine lip step.
        sc.cycles.volume_step_rate = max(sc.cycles.volume_step_rate, 2.0)
    # Distant return light and the soft background behind the masts only.
    # Keep the detailed banks on the wide view. Respect custom step sizes.
    bank = bpy.data.collections.get('SOUTH')
    if sid in ('S1', 'S3') and bank:
        for ob in bank.objects:
            if ob.type == 'VOLUME' and ob.name.startswith('SOUTH_'+sid+'_Ramp.VDB'):
                settings = ob.data.render
                if settings.step_size == 0:
                    settings.step_size = 1.6 if sid == 'S1' else 2.4
    # Keep the 128-sample ceiling. Give the heavy views the remainder
    # of a two-minute frame after sync and denoise, on a single CUDA tile.
    if not sc.cycles.time_limit:
        sc.cycles.time_limit = 108


def finish():
    _landing()
    _trench()
    _march()
