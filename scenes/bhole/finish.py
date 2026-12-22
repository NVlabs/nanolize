"""Mating faces between the pressure vessel shoes, shield and keel, and the log clip."""
import math
import bpy
import bmesh
from mathutils import Vector
import base


def _rail_eye():
    """Give the back of the snap enough throat for the 28 degree pull at catch."""
    bow = bpy.data.objects.get('LOG_Rail shackle bow')
    rail = bpy.data.objects.get('RACK_Rail_keeper')
    if not (bow and rail and bow.type == rail.type == 'MESH' and bow.parent):
        return
    # Only the original 41 mm link, swept in 66 sections of 12 vertices.
    me = bow.data
    if (len(me.vertices) != 66*12 or me.users != 1 or me.shape_keys or
            (bow.parent.matrix_world.translation - Vector(base.CLIP)).length > .0003):
        return
    v = me.vertices
    for k, pos in [(0,(0,0,1.48)), (33,(41,0,1.48)),
                   (49,(29.7,11.3,1.48)), (50,(11.3,11.3,1.48))]:
        if (v[k*12].co - Vector(pos)).length > .01:
            return
    # Round out the return, retaining the tube gauge, nose, gate and ferrule.
    for i in range(1,33):
        a = math.pi*i/33
        c,s = math.cos(a), math.sin(a)
        p = Vector((20.5*(1+c),19.0*s,0))
        n = Vector((19.0*c,20.5*s,0)).normalized()
        for j in range(12):
            t = math.tau*j/12
            v[(33+i)*12+j].co = p + 1.48*(math.sin(t)*n + Vector((0,0,math.cos(t))))
    me.update()


def _hit(obj, p, d):
    inv = obj.matrix_world.inverted_safe()
    if not obj.data.polygons or obj.hide_render:
        return None
    try:
        ok, q, _, _ = obj.ray_cast(inv @ p, inv.to_3x3() @ d)
    except RuntimeError:
        return None  # A replacement may have no evaluated mesh.
    return obj.matrix_world @ q if ok else None


def _mounts():
    col = bpy.data.collections.get('SPINE')
    alloy = bpy.data.materials.get('SPINE_casting')
    if not col or not alloy or bpy.data.objects.get('SPINE_Load_seats'):
        return
    bm = bmesh.new()
    x = Vector((1,0,0))
    y = Vector((0,1,0))
    z = Vector((0,0,1))

    def seat(inner, outer, p, axis, width, height):
        # Probe from the nominal mating plane into the actual two parts.
        a,b = (bpy.data.objects.get(k) for k in (inner,outer))
        if not (a and b and a.type == b.type == 'MESH'):
            return
        u = _hit(a,p+.005*axis,-axis)
        v = _hit(b,p-.005*axis,axis)
        if u is None or v is None:
            return
        gap = (v-u).dot(axis)
        if not (.0002 < gap < .41) or (v-p).length > .015:
            return
        vs = bmesh.ops.create_cube(bm,size=1.)['verts']
        side = x.cross(axis)
        for vert in vs:
            i,j,k = vert.co
            vert.co = (u+v)*.5 + x*(i*width) + axis*(j*(gap+.004)) + side*(k*height)
        bm.normal_update()
        edges = list({e for pt in vs for e in pt.link_edges})
        bmesh.ops.bevel(bm,geom=edges,offset=min(.012,gap*.24,height*.14),
                        segments=2,affect='EDGES',profile=.5)

    # Feet lie either side of the flush station plate. Pick up the recessed web.
    for name, cx in zip(('Aft','Fore'),base.TANK_X):
        if cx not in base.STATIONS:
            continue
        node = 'SPINE_node_%02d' % base.STATIONS.index(cx)
        station = Vector((cx,base.Y0,0))
        for side, axis, r in [('Port_Fuel',y,base.SPINE_W/2),('Dorsal_Ox',z,base.TOP),
                              ('Starboard_Fuel',-y,base.SPINE_W/2),('Ventral_Ox',-z,base.TOP)]:
            for sign in (-1,1):
                p = station + r*axis + sign*1.435*x.cross(axis)
                seat(node,'TANKS_'+name+'_'+side+'_Saddle',p,axis,.39,.32)
        for sign in (-1,1):
            p = station + sign*(y*base.SPINE_W*.5+z*2.155)
            seat(node,'TANKS_'+name+'_HeBay',p,sign*y,.236,.025)

    # Four outboard shoes bridge to the box chords. The middle two are over locks.
    for i in range(6):
        a = (i+.5)*math.pi/3
        top = math.sin(a)>0
        if i in (1,4):
            support = 'SPINE_lock_11_' + ('high' if top else 'low')
            w,h = .077,.074
        else:
            support = 'SPINE_longeron_%d' % (3 if top else 2)
            w,h = .436,.108
        p = Vector(base.SHIELD_FOOT) + 4.25*math.cos(a)*x + (1.93 if top else -1.93)*z
        seat(support,'SHIELD_Bipod_%02d'%(i+1),p,y,w,h)

    if bm.verts:
        bm.normal_update()
        me = bpy.data.meshes.new('SPINE_Load_seats')
        bm.to_mesh(me)
        me.materials.append(alloy)
        col.objects.link(bpy.data.objects.new(me.name,me))
    bm.free()


def finish():
    bpy.context.view_layer.update()
    _rail_eye()
    _mounts()
