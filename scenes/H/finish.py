"""H assembly. Fit shared hardware and couple the two optical layers at build time."""
import sys
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import base


def mesh(name):
    ob = bpy.data.objects.get(name)
    return ob if ob and ob.type == 'MESH' and ob.data.users == 1 else None


def seat_navigation_lenses():
    # The tip and cylindrical housing cut across the centre of the lens.
    # Follow the outward normal of the housing, retaining both end caps.
    for side, sign in [('Port', -1), ('Starboard', 1)]:
        name = base.JET+'.'+side+'.'
        lamp, seat, tip = (mesh(name+k) for k in ('Nav', 'NavSeat', 'Tip'))
        if not (lamp and seat and tip and lamp.parent == seat.parent == tip.parent):
            continue
        axis = lamp.rotation_euler.to_matrix().col[2]
        out = Vector((-abs(axis.y), sign*axis.x, 0))
        if (not lamp.modifiers and len(lamp.data.vertices) == 48 and len(seat.data.vertices) == 48
                and abs(lamp.location.y-sign*12.251) < .0001
                and abs(seat.location.y-sign*12.247) < .0001):
            lamp.location += out*.014
            # Round the exposed ends back into the two alloy collars.
            mod = lamp.modifiers.new('H_Lens shoulder', 'BEVEL')
            mod.limit_method = 'ANGLE'
            mod.angle_limit = .7
            mod.width, mod.segments = .040, 4


def clear_weather_strip():
    # The shared turned heads and their socket rings are separate meshes.
    # Check actual contact with the new rubber, keeping each pair together.
    head = mesh(base.JET+'.AftLight.Trim.Heads')
    slot = mesh(base.JET+'.AftLight.Trim.Slots')
    strip = mesh('GLASS_AftLight_channel')
    if not (head and slot and strip and head.parent == slot.parent == strip.parent):
        return
    if any(len(o.data.vertices) != 38*nv or len(o.data.polygons) != 38*nf
           for o,nv,nf in ((head,80,61),(slot,84,62))):
        return
    if not strip.data.polygons or any(o.matrix_basis != head.matrix_basis for o in (strip,slot)):
        return
    def tree(o):
        return BVHTree.FromPolygons([v.co for v in o.data.vertices],
                                    [p.vertices[:] for p in o.data.polygons])
    rubber = tree(strip)
    hits = {i//n for o,n in ((head,61),(slot,62)) for i,_ in tree(o).overlap(rubber)}
    for k in hits:
        face = head.data.polygons[61*k+60]
        p, n = face.center.copy(), face.normal.copy()
        q, _, _, d = rubber.find_nearest(p)
        if q is None or not (7.1 < p.x < 8 and p.y < 0 and 0 < d < .005):
            continue
        away = p-q
        away -= n*away.dot(n)
        target = p + away.normalized()*(.009-d)
        delta = base.side(target.x,target.z)-base.side(p.x,p.z)
        for o,nv in ((head,80),(slot,84)):
            for v in o.data.vertices[k*nv:(k+1)*nv]:
                v.co += delta
    if hits:
        head.data.update()
        slot.data.update()


def match_limb_scatter():
    # The inner scatter on the lunar mesh was sampled before modulation by
    # CORONA_Density. Carry the chromaticity of the exposed hydrogen into
    # the narrow scattered edge, keeping the original contact PSF intact.
    corona, moon = mesh(base.SUN+'.corona'), mesh(base.SUN+'.moon')
    image = bpy.data.images.get('CORONA_Density')
    if not (corona and moon and image and bpy.data.collections.get('VALLEY')
            and corona.data.attributes.get('CORONA_Polar') and moon.parent == corona.parent):
        return
    attr = moon.data.attributes.get(base.SUN+'.radiance')
    if not attr or attr.domain != 'POINT' or attr.data_type != 'FLOAT_VECTOR':
        return
    fields = sys.modules.get('region_corona')
    params = ('NA','NR','GUARD','INNER_H','OUTER_H','SCALE_H','WASH')
    if not all(hasattr(fields,key) for key in params):
        return
    cols, rows, pad = fields.NA, fields.NR, fields.GUARD
    if (tuple(image.size) != (cols+2*pad,rows) or image.channels != 4 or
            not image.has_data or pad < 1 or not fields.WASH or
            not 0 < fields.SCALE_H or not -fields.SCALE_H < fields.INNER_H < fields.OUTER_H):
        return
    if not all(isinstance(pair,(list,tuple)) and len(pair)==2 and
               all(isinstance(value,(int,float)) for value in pair) for pair in fields.WASH):
        return
    mat = moon.active_material
    if not (mat and mat.use_nodes and mat.users == 1):
        return
    tree = mat.node_tree
    em = next((n for n in tree.nodes if n.type=='EMISSION'),None)
    if not em or not em.inputs['Color'].is_linked:
        return
    src = em.inputs['Color'].links[0].from_node
    if src.type != 'ATTRIBUTE' or src.attribute_name != attr.name:
        return
    # Use the true outer contour, including the extra samples in the pass.
    m = moon.data
    xyz = np.empty((len(m.vertices),3),'f')
    m.vertices.foreach_get('co', xyz.ravel())
    edges = np.empty((len(m.edges),2),'i')
    m.edges.foreach_get('vertices',edges.ravel())
    links = np.empty(len(m.loops),'i')
    m.loops.foreach_get('edge_index',links)
    rim = np.unique(edges[np.bincount(links,minlength=len(edges)) == 1])
    a = np.arctan2(xyz[:,1],xyz[:,0])
    r = np.hypot(xyz[:,0],xyz[:,1])
    use = (np.abs(a-base.CONTACT_ANGLE)<.44) & (r>1.067)
    if not use.any() or len(rim)<10:
        return
    radius = np.interp(a[use], a[rim], r[rim],period=2*np.pi)
    xy = np.column_stack((np.cos(a[use]),np.sin(a[use])))
    scale = 1.-moon.location.z*base.SOLAR_R/base.SKY_D
    # Sample the first few pixels outside the mountains. Same guarded
    # angular seam and log-height mapping as CORONA's packed polar field.
    data = np.empty((rows,cols+2*pad,4),'f')
    image.pixels.foreach_get(data.ravel())
    tint = np.zeros((len(radius),3))
    lo,hi = np.log1p(np.array((fields.INNER_H,fields.OUTER_H))/fields.SCALE_H)
    for offset, weight in ((.0005,.48),(.0016,.35),(.0034,.17)):
        x,y = ((xy*radius[:,None]+base.MOON)/scale+xy*offset).T
        angle = np.arctan2(y,x)-corona.rotation_euler.z
        height = np.hypot(x,y)-1.
        u = np.rint(pad+cols*(angle/(2*np.pi)%1)).astype(int)
        v = np.rint((rows-1)*(np.log1p(height/fields.SCALE_H)-lo)/(hi-lo)).astype(int)
        tint += weight*data[v.clip(0,rows-1),u,:3]
    chroma = np.minimum(1.,tint/np.maximum(1e-6,tint[:,:1]))
    depth = np.maximum(0.,radius-r[use])
    mix = .94*np.exp(-depth/.0036)
    rgb = np.empty_like(xyz)
    attr.data.foreach_get('vector',rgb.ravel())
    rgb[use] *= 1.+mix[:,None]*(chroma-1.)
    if not np.isfinite(rgb).all():
        return
    # Retain less colour where the same glare is washing out the adjacent
    # strands. Key the source radius in H time, so the white edge recovers
    # progressively on either side. The two passes share the same profile.
    d4 = np.ones(len(xyz), 'f')
    d4[use] = ((a[use]-base.CONTACT_ANGLE)**2+.000012)**2
    for name,typ,prop,values in [('H_EdgeColour','FLOAT_VECTOR','vector',rgb),
                                 ('H_EdgeDistance4','FLOAT','value',d4)]:
        field = m.attributes.new(name,typ,'POINT')
        field.data.foreach_set(prop,values.ravel())
    m.update()
    def node(kind,x,y,label):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = n.label = 'H_'+label
        n.location = x,y
        return n
    link = tree.links.new
    def calc(op,x,y,label,left,right):
        n = node('Math',x,y,label)
        n.operation = op
        link(left,n.inputs[0])
        if isinstance(right,float):
            n.inputs[1].default_value = right
        else:
            link(right,n.inputs[1])
        return n.outputs[0]
    near = node('Attribute',-500,80,'EdgeColour')
    near.attribute_name = 'H_EdgeColour'
    dist = node('Attribute',-1290,320,'EdgeDistance4')
    dist.attribute_name = 'H_EdgeDistance4'
    radius = node('Value',-1510,590,'EdgeWash').outputs[0]
    base.hkey(radius,'default_value',fields.WASH)
    r4 = calc('POWER',-1290,590,'Radius4',radius,4.)
    total = calc('ADD',-1080,390,'Footprint',dist.outputs['Fac'],r4)
    loss = calc('DIVIDE',-885,590,'Overlap',r4,total)
    weight = calc('MULTIPLY',-665,590,'Loss',loss,.82)
    blend = node('MixRGB',-210,355,'Limb')
    src.location = -500,-180
    link(weight,blend.inputs[0])
    link(near.outputs['Vector'],blend.inputs[1])
    link(src.outputs['Vector'],blend.inputs[2])
    link(blend.outputs[0],em.inputs['Color'])


def finish():
    seat_navigation_lenses()
    clear_weather_strip()
    match_limb_scatter()
