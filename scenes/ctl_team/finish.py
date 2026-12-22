"""Small cross-package contact corrections for The Last Drops."""
import bpy


def _mesh(name):
    obj = bpy.data.objects.get(name)
    if obj and obj.type == 'MESH' and obj.data and len(obj.data.vertices):
        return obj


def _laundry():
    # Both end garments catch a projecting window surround in the gusts.
    # Curve the free edges inward. Apply the same bias to all relative keys
    # so the clothes still respond to the wind and stay fixed at the pegs.
    for wall, name, edge, sign, top in (
        ('LANE_Upper_floors', 'WIRE_Wash_rag', 2.52, 1, 5.66),
        ('LANE_Upper_floors.001', 'WIRE_Wash_shirt.001', 5.62, -1, 5.84),
    ):
        cloth = _mesh(name)
        if not _mesh(wall) or not cloth or cloth.parent or cloth.location.length > .001:
            continue
        me = cloth.data
        if me.users != 1 or not me.shape_keys:
            continue
        keys = me.shape_keys.key_blocks
        for i, v in enumerate(me.vertices):
            x, y, z = v.co
            if not 0.7 < y < 2.1 or not 5.12 < z < top:
                continue
            w = max(0, min(1, (top-z)/.18))
            u = max(0, min(1, 1-sign*(x-edge)/.245))
            dx = sign*.085*w*w*(3-2*w)*u*u*(3-2*u)
            if dx:
                v.co.x += dx
                for key in keys:
                    key.data[i].co.x += dx
        me.update()


def _beads():
    # The small LIFE beads were suspended at a fixed height, up to 85 mm
    # adrift of the moving hem. Use the sewn lower binding as their anchor.
    cord = _mesh('FRAME_Cord')
    if not cord or cord.parent or cord.location.length > .001:
        return
    me = cord.data
    slots = {i for i,m in enumerate(me.materials) if m and m.name == 'FRAME_Fawn'}
    rim = {i for p in me.polygons if p.material_index in slots for i in p.vertices
           if 2.23 < me.vertices[i].co.z < 2.39}
    if not rim:
        return
    verts = [(me.vertices[i].co.x, me.vertices[i].co.z, i) for i in rim]
    for drop in bpy.context.scene.objects:
        if not drop.name.startswith('LIFE_Held by tension') or drop.parent or drop.type != 'MESH':
            continue
        x,y,z = drop.location
        if abs(y+3.649)>.005 or abs(z-2.28)>.005:
            continue
        # Select a low point on the closest loop. Leave the ballistic
        # objects unparented so that they fall freely after detaching.
        near = [(h+abs(u-x)*.35, i) for u,h,i in verts if abs(u-x)<.007]
        if not near:
            continue
        i = min(near)[1]
        drop.parent = cord
        drop.parent_type = 'VERTEX'
        drop.parent_vertices[0] = i
        if drop.animation_data:
            # Stay registered to the five existing release paths, where
            # FRAME already has a water bead sewn into the binding.
            drop.location = (x, y-.0015, z)
            drop.location -= me.vertices[i].co
        else:
            drop.location = (0,0,-.54*drop.scale.z)


def _labels():
    # Three very short menus occupy the same patch of shelf trim as the
    # drying towel and order tickets. Slide each together with its own tacks.
    tacks = _mesh('FRAME_Thumbtack')
    if not tacks or tacks.data.users != 1 or tacks.location.length > .001:
        return
    for n, neighbour, x, z, dest in (
        (6, 'GOODS_dishcloth.001', -1.72, 1.717, -1.848),
        (8, 'GOODS_order_07', -.49, 2.127, -.147),
        (9, 'GOODS_order_02', -.195, 1.717, -.534),
        (10, 'GOODS_hardware', .31, 1.717, .31),
        (11, 'GOODS_hardware', .575, 2.127, .575),
    ):
        label = _mesh('FRAME_Chit.%03d' % n)
        if not label or not _mesh(neighbour) or label.parent or label.location.length > .001:
            continue
        center = sum(v.co.x for v in label.data.vertices)/len(label.data.vertices)
        if abs(center-x)>.01 or abs(label.data.vertices[0].co.z-z)>.012:
            continue
        pins = [v for v in tacks.data.vertices if abs(v.co.x-x)<.078
                and abs(v.co.y+.798)<.02 and abs(v.co.z-z)<.035]
        if not pins:
            continue
        # Stand just proud of the zinc fasteners under the paper.
        label.location.x += dest-x
        label.location.y -= .002
        for v in pins:
            v.co.x += dest-x
            v.co.y -= .002
    tacks.data.update()


def finish():
    _beads()
    _labels()
    _laundry()
