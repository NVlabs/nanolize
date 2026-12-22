"""Contact corrections for the assembled sea set. Only the original joins apply."""
import bpy
from mathutils import Vector
import base


def _mesh(name, count):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'MESH' and len(ob.data.vertices) == count:
        return ob
    return None


def _permit():
    # TAG is where the eye is welded to the underside of the handrail.
    # The running loop loads the lower wire, 5 + 9 mm below that datum.
    eye = _mesh('GALLERY_Permit pad eye', 290)
    axis = bpy.data.objects.get('LIFE_Tie lug axis')
    cord = bpy.data.objects.get('LIFE_Cord load')
    strands = [_mesh('LIFE_Three lay' + suffix, 918) for suffix in ('', '.001', '.002')]
    if not eye or not axis or not cord or cord.parent != axis:
        return
    if any(not ob or ob.parent != cord or ob.data.shape_keys for ob in strands):
        return
    if axis.rotation_mode != 'QUATERNION' or axis.rotation_quaternion.magnitude < .99:
        return
    if (axis.location - Vector(base.TAG)).length > .0001:
        return
    if (eye.location - Vector(base.RAIL_END)).length > .0001:
        return
    if abs(eye.dimensions.z - .02345) > .0005:
        return
    # Align the bight with the wire and open it to fit over the 5.6 mm
    # section. Transport the three plies and frayed fibres together.
    x = Vector((1,0,0))
    turn = x.rotation_difference(axis.rotation_quaternion.inverted() @
                                 (eye.rotation_euler.to_matrix() @ -x))
    centre = Vector((0,.05,0))
    bends = []
    for j in range(0, 918, 6):
        p = sum((v.co for ob in strands for v in ob.data.vertices[j:j+6]), Vector()) / 18
        u = p - centre
        w = min(1., max(0., (p.y - .042) / .004))
        # Leave the standing part and the actual knot as tied.
        v = Vector((0, u.y, u.z))
        shift = (turn @ (v.normalized()*max(.00465, v.length)) - u)*w
        bends.append((p,shift))
    for ob in strands:
        for v in ob.data.vertices:
            v.co += bends[v.index // 6][1]
        ob.data.update()
    for ob in cord.children:
        if ob.type == 'MESH' and ob.name.startswith('LIFE_Lint.') and not ob.data.shape_keys:
            for v in ob.data.vertices:
                if v.co.y > .039:
                    v.co += min(bends, key=lambda b: (v.co-b[0]).length_squared)[1]
            ob.data.update()
    axis.location.z -= .014


def _lead_to_bitts(ob, target):
    # The original eight-sided warp has 43 rings, followed by two sleeves
    # and optionally loose fibres at the ship. Keep the ship end untouched.
    mesh = ob.data
    keys = mesh.shape_keys
    if not keys or len(keys.key_blocks) != 5 or keys.key_blocks[0].name != 'FLEET_Mean':
        return
    if ob.parent or ob.location.length > .001 or mesh.get('bitt_lead'):
        return
    blocks = list(keys.key_blocks)
    basis = blocks[0].data
    def centre(j):
        return sum((v.co for v in basis[j*8:j*8+8]), Vector()) / 8
    old = [centre(j) for j in range(43)]
    if (old[-1]-target).length > .04 or (centre(49)-old[38]).length > .001:
        return
    side = 1 if old[0].y > target.y else -1
    # Lead round the seaward face of the first upright, over its diagonal
    # gusset and under the cap, then into the bar between the two uprights.
    wrap = [target + Vector((x,side*y,z)) for x,y,z in (
        (-.512,.89,.121),(-.432,.596,.144),(-.366,.414,.144),
        (-.246,.290,.128),(-.091,.209,.078),(0.,0.,0.))]
    path = old[:]
    path[37:] = wrap
    for j in range(10,37):
        path[j] = old[j] + (wrap[0] - old[37]) * ((j-9)/28)
    def tangent(points, j):
        return (points[min(j+1,42)] - points[j-1]).normalized()
    # Apply the same bend to the chafe sleeve and to each shape key.
    # The shore turn is fixed while the span still takes the ship motion.
    for i in [*range(10,43), *range(49,54)]:
        j = i if i < 43 else i-11
        turn = tangent(old,j).rotation_difference(tangent(path,j))
        weight = min(1., (j-9)/28)
        for k in range(8*i,8*i+8):
            p = basis[k].co.copy()
            q = path[j] + turn @ (p-old[j])
            # Seat the flattened end a couple of mm into the faceted bar.
            if j == 42:
                q.x = min(q.x + .004, target.x + .004)
            for block in blocks[1:]:
                block.data[k].co = q + (block.data[k].co-p)*(1.-weight)
            basis[k].co = mesh.vertices[k].co = q
    mesh['bitt_lead'] = True
    mesh.update()


def finish():
    _permit()
    bitts = _mesh('PORT_Double bitts | four warps', 1648)
    if bitts and bitts.location.length < .001 and abs(bitts.dimensions.z - 1.05) < .001:
        for i, (point,count) in enumerate(zip(base.BOLLARDS,(684,432,684,432)),1):
            ob = _mesh('FLEET_Hawser_%02d' % i, count)
            if ob:
                _lead_to_bitts(ob, Vector(point))
