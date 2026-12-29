"""Wind from 200 at three metres per second. All timing uses the landing clock.

No shot or camera dependency. The key tracks are shifted by base.setup_shot
at build time, then read as ordinary animation by Cycles.
"""
import math
from math import cos, sin, tau, exp
import bpy
import base
from mathutils import Vector
from mathutils.kdtree import KDTree
import numpy as np


def _mesh(coll, name, points, faces, parent):
    name = 'MOTION_'+name
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    ob.parent = parent
    return ob


def _track(obj, key, positions):
    for i in range(3):
        base._keys(obj, key, i, [(f, p[i]) for f, p in positions])


def _in_motion(block):
    if block is None:
        return False
    an = block.animation_data
    return bool(an and (an.action or an.drivers or an.nla_tracks))


def _time_dependent(tree):
    if tree is None:
        return False
    if _in_motion(tree):
        return True
    for n in tree.nodes:
        if n.type in ('INPUT_SCENE_TIME', 'SIMULATION_INPUT', 'SIMULATION_OUTPUT'):
            return True
        if n.type == 'GROUP' and _time_dependent(n.node_tree):
            return True
    return False


def _free(o):
    """Allow inherited motion, never compete for a channel or an animated mesh."""
    if not o or o.type != 'MESH' or o.hide_render or o.constraints:
        return False
    if _in_motion(o) or _in_motion(o.data) or o.data.shape_keys:
        return False
    return not any(m.type != 'NODES' or _time_dependent(m.node_group)
                   for m in o.modifiers)


def _doors(_):
    # Each whole panel responds as one piece, about the two mounting bosses.
    # Preserve the relationships of paint, rivets, repairs and pressed sheet.
    # The edges move millimetres. The two hard points see very little travel.
    panels = ('EnamelReturn', 'DoorLocks', 'FlushSkin', 'PressedWeb',
              'LinerStringers', 'LinerDoubler', 'LostPrimer',
              'LapRivets', 'RibHeels', 'EdgeShoes', 'BondTerminals')
    count = 0
    for side, phase, hand in [('S', .21, 1.), ('P', 2.87, -1.)]:
        prefix = 'BAY_'+side+'_'
        gear = bpy.data.objects.get(base.PREFIX+'.Gear.'+side)
        if not gear:
            continue
        objects = [o for o in gear.children if o.name.startswith(prefix)
                   and o.name[len(prefix):].partition('.')[0] in panels]
        if not objects or not any('EnamelReturn' in o.name for o in objects):
            continue
        if any(not _free(o) or o.rotation_mode != 'XYZ' or o.location.length>.0001
               or o.delta_rotation_euler.z or o.delta_location.length for o in objects):
            continue
        # The newer inboard panel has a flexible bond with a little over
        # half a millimetre under each crimp. Its own animated mesh stays
        # independent. Place the axis between the crimps so neither seat
        # can move more than 0.4 mm relative to it.
        bonded = any(o.name.startswith(prefix+'TinBraid') for o in gear.children)
        px, py = (-.266, hand*.204) if bonded else (0., hand*.149)
        def twist(f):
            t = f/base.FPS
            # Broad gust, skin buzz, then the moment from each axle slap.
            amplitude = .0047+.0016*cos(4.8*t+phase)+.00087*sin(8.95*t)
            a = amplitude*sin(tau*(3.27+.067*hand)*t+.73*sin(t*3.17)+phase)
            a += .0021*sin(tau*5.62*t+phase)+.0019*sin(tau*1.65*t-phase)
            a *= (base.speed(f)/base.V0)**2
            for stamp,k in ((base.REAR,.009), (base.FRONT,.0073), (base.NOSE_TOUCH,.0021)):
                dt = (f-stamp-.39-.18*hand)/base.FPS
                if dt > 0:
                    a += k*exp(-6.6*dt)*sin(tau*(5.26-.1*hand)*dt)
            return hand*(.0044*math.tanh(a/.0062) if bonded else a)
        keys = [(f,twist(f)) for f in range(-3,391)]
        for o in objects:
            base._keys(o,'delta_rotation_euler',2, keys)
            base._keys(o,'delta_location',0,[(f,py*sin(a)+px*(1-cos(a))) for f,a in keys])
            base._keys(o,'delta_location',1,[(f,-px*sin(a)+py*(1-cos(a))) for f,a in keys])
            count += 1
    return count


def _wind():
    """Two scales of air advect across the whole site in field metres."""
    g = bpy.data.node_groups.new('MOTION_Leeward', 'GeometryNodeTree')
    for io in ('INPUT', 'OUTPUT'):
        g.interface.new_socket(name='Geometry', in_out=io, socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        n = g.nodes.new(kind)
        n.location = x,y
        return n
    link = g.links.new
    inp = node('NodeGroupInput',-185,410)
    out = node('NodeGroupOutput',380,410)
    lean = node('GeometryNodeRotateInstances',100,410)
    lean.inputs['Local Space'].default_value = True
    free = node('GeometryNodeInputNamedAttribute',-180,672)
    free.data_type = 'BOOLEAN'
    free.inputs['Name'].default_value = 'MOTION_FreeCrown'
    link(free.outputs['Attribute'],lean.inputs['Selection'])
    link(inp.outputs[0],lean.inputs['Instances'])
    link(lean.outputs[0],out.inputs[0])
    # Rotate about each root. Compensation keeps different tree azimuths
    # and previously planted leans intact under the common wind.
    inv = node('FunctionNodeInvertRotation',-780,210)
    link(node('GeometryNodeInputInstanceRotation',-980,210).outputs[0], inv.inputs[0])
    vec = node('FunctionNodeRotateVector',-548,210)
    vec.inputs[0].default_value = -base.WIND[1],base.WIND[0],0.
    link(inv.outputs[0],vec.inputs[1])
    turn = node('FunctionNodeAxisAngleToRotation',-198,151)
    link(vec.outputs[0],turn.inputs[0])
    link(turn.outputs[0],lean.inputs['Rotation'])
    p = node('GeometryNodeInputPosition',-1460,-100)
    adv = node('ShaderNodeVectorMath',-1240,-100)
    adv.operation='ADD'
    link(p.outputs[0],adv.inputs[0])
    for f in (-5.,390.):
        sock = adv.inputs[1]
        sock.default_value = tuple(-c*f/base.FPS for c in base.WIND)
        sock.keyframe_insert(data_path='default_value',frame=f)
    for fc in g.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    base.sync(g)
    total = node('ShaderNodeMath',-405,-164)
    total.operation = 'ADD'
    # Broad wave followed by a smaller correction, both bounded.
    for i, (scale, amplitude, bias) in enumerate(((.163,.037,.012),(.612,.011,0.))):
        n = node('ShaderNodeTexNoise',-974,-74-435*i)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = 1.65
        n.inputs['Roughness'].default_value = .41
        link(adv.outputs[0], n.inputs['Vector'])
        r = node('ShaderNodeMapRange',-717,-74-435*i)
        r.inputs[1].default_value = .21
        r.inputs[2].default_value = .79
        r.inputs[3].default_value = bias-.5*amplitude
        r.inputs[4].default_value = bias+.5*amplitude
        link(n.outputs['Fac'],r.inputs[0])
        link(r.outputs[0], total.inputs[i])
    link(total.outputs[0],turn.inputs['Angle'])
    return g


def _trees(_):
    # New growth on some of the near trees is a separate animated scatter
    # attached in field space. Leave the entire surrounding crown still so
    # the tips cannot drift off their branches. The prototype reaches less
    # than 12 m, including lean and scale. Include a generous margin for
    # neighbours within each stand. Use actual positions as the set changes.
    tips = [(v.co.x,v.co.y,0.) for o in bpy.data.objects
            if o.name.startswith('HORIZON_Tender growth') and o.type=='MESH'
            and not o.hide_render and not o.data.polygons and o.parent
            and o.parent.name==base.FIELD for v in o.data.vertices]
    if tips:
        kd = KDTree(len(tips))
        for i, p in enumerate(tips):
            kd.insert(p,i)
        kd.balance()
    group = None
    n = 0
    for o in bpy.data.objects:
        if not o.name.startswith('HORIZON_Canopy') or not _free(o):
            continue
        # Only bare point clouds feeding static tree instancers.
        if len(o.data.polygons) or not o.parent or o.parent.name!=base.FIELD or not any(m.node_group and
                any(x.type=='INSTANCE_ON_POINTS' for x in m.node_group.nodes)
                for m in o.modifiers):
            continue
        mobile = [not tips or kd.find((v.co.x,v.co.y,0.))[2]>16.
                  for v in o.data.vertices]
        if not any(mobile):
            continue
        mask = o.data.attributes.new('MOTION_FreeCrown','BOOLEAN','POINT')
        mask.data.foreach_set('value',mobile)
        if group is None:
            group = _wind()
        o.modifiers.new('MOTION_Crown movement', 'NODES').node_group = group
        n += 1
    return n


def _fringe(coll):
    """Cloud scraps crossing the verge. Only intercept direct solar rays.

    Thin edges of the opening drift in the same direction as the surface
    breeze. The active sun itself gives their shadows the right softness.
    Bake transmission in mesh space so the passage costs no texture noise.
    """
    if not (bpy.data.objects.get(base.FIELD) and bpy.data.objects.get(base.LEVEL)):
        return 0
    # Shadow locations on the plain at first contact. Give the touchdown
    # zone full direct light. The last wisp stays behind as the nose falls.
    x,y = np.meshgrid(np.arange(-1250,805,6.),np.arange(-320,620,6.))
    q = x+8.*np.sin(.059*y+.035*x)+3.*np.sin(.111*y-.085*x)
    r = y+9.*np.sin(.047*x-.044*y)+4.*np.cos(.097*x+.068*y)
    trans = np.ones_like(x)
    def shade(mx,my,sx,sy,shear,amount):
        a = (q-mx-shear*(r-my))/sx
        b = (r-my)/sy
        trans[:] *= 1.-amount*np.exp(-.5*(a*a+b*b))
    shade(492.,  3.,34., 86., .57, .56)
    shade(287.,-14.,26., 76.,-.82, .51)
    shade(315., 62.,49., 53.,-.82, .36)
    shade(-29.,124.,99., 51.,-.93, .54)
    shade(-181.,73.,47., 33., .33, .52)
    shade(-348.,-41.,47.,42., .92, .63)
    shade(-274., 86.,32.,62., .92, .53)
    shade(-464.,122.,54.,47.,-.79, .52)
    # The hole in the deck narrows along the camera side of the strip.
    shade(-656.,-51.,156.,25.,-.76, .76)
    shade(-486.,-54.,61.,26., .96, .64)
    # Cull clear sky. Keep a full transparent gutter around each patch.
    spans = np.minimum.reduce((trans[:-1,:-1],trans[1:,:-1],trans[:-1,1:],trans[1:,1:]))
    rows,cols = np.where(spans<.995)
    start = (rows*trans.shape[1]+cols).reshape(-1,1)
    stride = trans.shape[1]
    faces = start+np.array([0,1,stride+1,stride])
    ids, indices = np.unique(faces.ravel(),return_inverse=True)
    verts = np.stack((x.ravel()[ids],y.ravel()[ids],np.zeros(len(ids))),axis=-1)
    ob = _mesh(coll,'Passing cloud edge',verts.tolist(),indices.reshape(-1,4).tolist(),base.field())
    ob.visible_camera = ob.visible_glossy = ob.visible_diffuse = False
    ob.visible_transmission = ob.visible_volume_scatter = False
    ob.display_type = 'WIRE'
    value = ob.data.attributes.new('MOTION_Through','FLOAT','POINT')
    value.data.foreach_set('value',np.ascontiguousarray(trans.ravel()[ids],dtype=np.float32))
    mat = bpy.data.materials.new(ob.name)
    mat.use_nodes = True
    ob.data.materials.append(mat)
    nt = mat.node_tree
    nt.nodes.clear()
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = value.name
    a.location = (-410,0)
    sh = nt.nodes.new('ShaderNodeBsdfTransparent')
    sh.location = (-180,0)
    nt.links.new(a.outputs['Fac'],sh.inputs[0])
    nt.links.new(sh.outputs[0],nt.nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
    h = base.CEILING-41.
    bearing = math.radians(base.SUN_AZ)+base.YAW
    d = h/math.tan(math.radians(base.SUN_EL))
    sun = Vector((sin(bearing)*d,cos(bearing)*d,h))
    _track(ob,'location',[(f,sun+Vector(base.WIND)*(2.12*(f-base.REAR)/base.FPS))
                          for f in (-5,390)])
    return 1



# A single field wind indicator. Far enough back that it reads first as a
# piece of cloth in the same air as the smoke. No lamp, sign or logo.
def _surface(label, colour, metal=0., rough=.72):
    mat = bpy.data.materials.new('MOTION_'+label)
    mat.use_nodes = True
    mat.diffuse_color = (*colour,1.)
    p = mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = mat.diffuse_color
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    return mat


def _parts(coll, name, parent, mat, pieces):
    points, faces, ids = [], [], []
    for p,q,r,t,m in pieces:
        start = len(points)
        axis = (Vector(q)-Vector(p)).normalized()
        ux = axis.orthogonal().normalized()
        uy = axis.cross(ux)
        n = 10 if r>.012 else 6
        circle = [cos(tau*j/n)*ux+sin(tau*j/n)*uy for j in range(n)]
        points += [Vector(p)+r*dir for dir in circle]+[Vector(q)+t*dir for dir in circle]
        for j in range(n):
            a,b = start+j, start+(j+1)%n
            faces.append((a,b,b+n,a+n))
        faces.append(tuple(reversed(range(start,start+n))))
        faces.append(tuple(range(start+n,start+2*n)))
        ids += [m]*(n+2)
    obj = _mesh(coll,name,points,faces,parent)
    for m in mat:
        obj.data.materials.append(m)
    obj.data.polygons.foreach_set('material_index',ids)
    return obj


def _fabric(states, distance, angles):
    """Integrate the centreline tangent through the limp end. The crown of
    the cloth carries the tension while the underside puckers in less air.
    Frames are along axis 0 and sections along 1. Local X follows the vane.
    """
    u = distance[None,:]
    t = states[:,None]/base.FPS
    lag = t-.43*u
    gust = .67*np.sin(3.08*lag+.6)+.33*np.cos(5.26*lag)
    # The section beyond the hoop curves towards the ground. Faster ripples
    # take most effect at the open tail, as the tension falls away.
    a = -(.36+.49*u-.22*gust)*np.minimum(1.,5*u)
    a += u**2*(.28*np.sin(13.*lag-.8*u)+.11*np.sin(23.*lag-5*u))
    b = u*(.134*np.sin(4.28*lag-1.65)+.096*np.cos(8.7*lag-1.6*u))
    b += u**2*.127*np.cos(16.61*lag-3.08*u)
    ca,sa,cb,sb = np.cos(a),np.sin(a),np.cos(b),np.sin(b)
    tangent = np.stack((ca*cb,ca*sb,sa),axis=-1)
    lateral = np.stack((-sb,cb,0*sa),axis=-1)
    up = np.stack((-sa*cb,-sa*sb,ca),axis=-1)
    steps = .5*(tangent[:,1:]+tangent[:,:-1])*3.6*np.diff(distance)[None,:,None]
    spine = np.zeros_like(tangent)
    spine[:,1:] = np.cumsum(steps,axis=1)
    spine[:,:,0] += .55
    r = .45-.274*u
    v = angles[None,None,:]+(.22*u*np.sin(6.13*lag))[:,:,None]
    crease = (.049*np.cos(5*v-11.*u[:,:,None])+
              .034*np.cos(8*v+(9.7*lag-10*u)[:,:,None])+
              .036*np.sin(3*v+(15.*lag-19.*u)[:,:,None]))
    radius = r[:,:,None]*(1.+crease*u[:,:,None])
    narrow = 1.-(.16-.086*gust)*u**1.6
    side = radius*np.cos(v)*(1.+.07*u[:,:,None])
    top = radius*np.sin(v)*narrow[:,:,None]
    xyz = (spine[:,:,None,:]+side[:,:,:,None]*lateral[:,:,None,:]+
           top[:,:,:,None]*up[:,:,None,:])
    return xyz.reshape((len(states), -1))


def _bake(obj, frames, data):
    # A small basis on disk instead of one shape per time sample. Solve on
    # the frame dimension and put each weight on the continuous clock.
    obj.shape_key_add(name='MOTION_Rest')
    keys = obj.data.shape_keys
    keys.name = 'MOTION_Fabric'
    offsets = data-data[0:1,:]
    e, u = np.linalg.eigh(offsets@offsets.T)
    for i in range(1,15):
        if e[-i]<.00001:
            break
        v = u[:,-i]
        magnitude = np.max(np.abs(v))
        shape = data[0]+(v@offsets)*magnitude
        block = obj.shape_key_add(name='MOTION_Billow_%02d'%i,from_mix=False)
        block.slider_min = -1.
        block.data.foreach_set('co',np.ascontiguousarray(shape,dtype=np.float32))
        base._keys(keys,block.path_from_id('value'),0,zip(frames,v/magnitude))


def _sock(coll):
    if not (bpy.data.objects.get(base.FIELD) and bpy.data.collections.get('VERGE')):
        return 0
    foot = _surface('Chalked footing',(.31,.26,.184))
    post = _surface('Chalked aluminium',(.545,.497,.407),.17,.58)
    end = _surface('Dark ferrules',(.068,.055,.047),.31,.53)
    hoop = _surface('Hoop',(.42,.39,.32),.22,.44)
    red = _surface('Faded vermilion',(.574,.118,.054))
    ivory = _surface('Unbleached linen',(.62,.556,.43))
    hem = _surface('Overlocked',(.324,.061,.021))
    # Sky through the sun-thinned back of the canvas.
    for m in (red, ivory, hem):
        nt = m.node_tree
        trans = nt.nodes.new('ShaderNodeBsdfTranslucent')
        trans.inputs[0].default_value = m.diffuse_color
        trans.location = -20.,-350.
        mix = nt.nodes.new('ShaderNodeMixShader')
        mix.location = 350.,50.
        mix.inputs[0].default_value = .31
        nt.links.new(nt.nodes['Principled BSDF'].outputs[0],mix.inputs[1])
        nt.links.new(trans.outputs[0],mix.inputs[2])
        nt.nodes['Material Output'].location.x = 600.
        nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    mats = (foot,post,end,hoop)
    z = 6.48
    pole = _parts(coll,'Wind indicator',base.field(),mats,[
        ((0,0,-.22),(0,0,.104),.446,.413,0),
        ((0,0,.1),(0,0,.292),.16,.143,2),
        ((0,0,.29),(0,0,z-.29),.102,.061,1),
        ((0,0,z-.31),(0,0,z-.245),.064,.064,2),
        ((0,0,z-.25),(0,0,z+.06),.027,.027,1)])
    pole.location = (-51.,111.,base.PLAINS_Z)
    rig = [((0,0,-.14),(0,0,.09),.046,.046,2)]
    ring = [(.55,.45*cos(tau*i/24),.45*sin(tau*i/24)) for i in range(24)]
    for i, p in enumerate(ring):
        rig.append((p,ring[(i+1)%24],.013,.013,3))
        if i%6==0:
            rig.append(((0,0,0),p,.009,.009,1))
    swivel = _parts(coll,'Wind vane',pole,mats,rig)
    swivel.location.z = z
    bearing = math.atan2(base.WIND[1],base.WIND[0])
    frames = np.arange(-3,391,2,dtype=float)
    base._keys(swivel,'rotation_euler',2,[(f,bearing+.129*sin(.072*f+.91)+
               .047*sin(.134*f)+.056*cos(.032*f)) for f in frames])
    n = 20
    d = np.sort(np.r_[np.arange(31)/30,.006,.99])
    verts = _fabric(frames,d,np.arange(n)*tau/n)
    faces, ids = [], []
    for i,mid in enumerate(.5*(d[:-1]+d[1:])):
        for j in range(n):
            k = i*n+j
            h = i*n+(j+1)%n
            faces.append((k,h,h+n,k+n))
            ids.append(2 if mid<.006 or mid>.99 else int(mid*5)%2)
    sleeve = _mesh(coll,'Tell tale',verts[0].reshape(-1,3).tolist(),faces,swivel)
    for m in (red,ivory,hem):
        sleeve.data.materials.append(m)
    sleeve.data.polygons.foreach_set('material_index',ids)
    sleeve.data.polygons.foreach_set('use_smooth',[True]*len(ids))
    _bake(sleeve,frames,verts)
    return 3



# Dust caught a little above the ruts and hollows in the verge. The shell
# bounds one soft packet. Parameterise the line of sight by its nearest
# point to the centre in *ellipsoid* space. This gives each ray a continuous
# column through the patch, zero at tangency irrespective of view angle.
def _dry_air():
    mat = bpy.data.materials.new('MOTION_Wind over laterite')
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    nt = mat.node_tree
    nt.nodes.clear()
    def create(typename,x,y):
        nd = nt.nodes.new('ShaderNode'+typename)
        nd.location = x,y
        return nd
    link=nt.links.new
    def plug(source,sock):
        if isinstance(source,bpy.types.NodeSocket):
            link(source,sock)
        else:
            sock.default_value = source
    def v(x,y,op,a,b=None):
        n = create('VectorMath',x,y)
        n.operation = op
        plug(a,n.inputs[0])
        if b is not None:
            plug(b,n.inputs['Scale'] if op=='SCALE' else n.inputs[1])
        return n.outputs[1 if op=='DOT_PRODUCT' else 0]
    def m(x,y,op,a,b,c=None,clamped=False):
        n = create('Math',x,y)
        n.operation = op
        n.use_clamp = clamped
        plug(a,n.inputs[0])
        plug(b,n.inputs[1])
        if c is not None:
            plug(c,n.inputs[2])
        return n.outputs[0]
    geom = create('NewGeometry',-2570,100)
    pos = create('TexCoord',-2050,460).outputs['Object']
    ray = create('VectorTransform',-2360,100)
    ray.vector_type = 'VECTOR'
    ray.convert_from,ray.convert_to = 'WORLD','OBJECT'
    link(geom.outputs['Incoming'],ray.inputs[0])
    d = v(-2160,100,'NORMALIZE',ray.outputs[0])
    t = v(-1920,100,'DOT_PRODUCT',d,pos)
    disp = v(-1720,100,'SCALE',d,t)
    q = v(-1510,220,'SUBTRACT',pos,disp)
    rr = v(-1300,430,'DOT_PRODUCT',q,q)
    full = m(-1060,430,'SUBTRACT',1.,rr,clamped=True)
    core = m(-850,430,'MULTIPLY',full,full)
    info = create('ObjectInfo',-1500,-340)
    grain = create('TexNoise',-880,-90)
    grain.noise_dimensions = '4D'
    grain.inputs['Scale'].default_value = 1.
    grain.inputs['Detail'].default_value = 3.62
    grain.inputs['Distortion'].default_value = .34
    grain.inputs['Roughness'].default_value = .597
    grain.label = 'Strands breaking off the upper edge'
    link(v(-1240,25,'MULTIPLY',q,(4.84,2.31,1.44)),grain.inputs['Vector'])
    offset = m(-1130,-326,'MULTIPLY_ADD',info.outputs['Random'],31.,0.)
    clock = offset.node.inputs[2]
    link(offset,grain.inputs['W'])
    for f in (-4,390):
        clock.default_value = .216*f/base.FPS
        clock.keyframe_insert('default_value',frame=f)
    for fc in nt.animation_data.action.fcurves:
        for p in fc.keyframe_points:
            p.interpolation='LINEAR'
    base.sync(nt)
    # Thin single scattering in sunlight. Carry the two terms of radiance
    # together, as in the look's distant dust. Visible to the eye and through
    # the hot air only, never a light source or a cast shadow.
    density = m(-624,36,'MULTIPLY_ADD',grain.outputs[0],2.82,-.855,True)
    density = m(-410,227,'MULTIPLY',core,density)
    front = m(-1061,681,'SUBTRACT',1.,geom.outputs['Backfacing'])
    density = m(-194,333,'MULTIPLY',density,front)
    density = m(8,338,'MULTIPLY',density,info.outputs['Alpha'])
    scatter = create('Emission',-194,-150)
    link(info.outputs['Color'],scatter.inputs[0])
    clear = create('BsdfTransparent',15,85)
    result = create('MixShader',247,215)
    link(density,result.inputs[0])
    link(clear.outputs[0],result.inputs[1])
    link(scatter.outputs[0],result.inputs[2])
    link(result.outputs[0],create('OutputMaterial',476,215).inputs['Surface'])
    return mat


def _powder(coll):
    if not (bpy.data.objects.get(base.FIELD) and bpy.data.collections.get('VERGE')):
        return 0
    # One shared shell. The highest concentrations of suspended fines
    # occur downwind of the rough soil along the edge of the clearway.
    a,b = np.meshgrid(np.arange(22)*tau/22,np.linspace(-math.pi/2,math.pi/2,15)[1:-1])
    vertices = np.stack([np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b)],axis=2).reshape(-1,3).tolist()
    k = len(vertices)
    vertices.extend([(0.,0.,-1.),(0.,0.,1.)])
    faces = []
    for j in range(22):
        h = (j+1)%22
        faces.extend([(k,h,j),(k+1,k-22+j,k-22+h)])
        for i in range(0,k-22,22):
            faces.append((i+j,i+h,i+h+22,i+j+22))
    data = bpy.data.meshes.new('MOTION_Suspended silt')
    data.from_pydata(vertices,[],faces)
    data.update()
    data.materials.append(_dry_air())
    # Field positions, altitude and radii in metres. Separate lower, warmer
    # sheets race past the port track. The long, high strands stay leeward.
    sites = [
      (453.,4., .66, 16.,9.,1.6,.23,1),
      (429.,29., .62, 21.,5.,1.2,.30,1),
      (291.,29., .31, 22.,4.,.91,.29,43),
      (89.,58., 1.05, 39.,10.,2.1,.34,85),
      (13.,82., .63, 28.,8.,1.64,.29,94),
      (-54.,46., .44, 24.,7.,1.23,.28,116),
      (-97.,72., 1.18, 49.,11.,2.24,.32,120),
      (-148.,78., .71, 26.,7.,1.67,.31,150),
      (-182.,43., .64, 29.,7.,1.36,.32,168),
      (-291.,39., .24, 35.,6.,.93,.29,211),
      (-247.,69., 1.04, 49.,11.,2.37,.41,218),
      (-347.,91., .92, 41.,9.,2.02,.31,251),
      (-458.,40., .44, 18.,6.,1.16,.25,268),
      (-303.,-31., .23, 27.,5.,.92,.28,169),
      (-337.,-28., .21, 12.,3.,.71,.28,182),
      (-481.,-32., .42, 26.,5.,1.22,.28,218),
      (-611.,-29., .22, 21.,4.,.81,.25,256)]
    for i,(x,y,z,w,h,l,strength,centre) in enumerate(sites):
        ob=bpy.data.objects.new('MOTION_Powder.%02d'%i,data)
        coll.objects.link(ob)
        ob.parent=base.field()
        ob.display_type='WIRE'
        ob.visible_diffuse=ob.visible_glossy=ob.visible_volume_scatter=ob.visible_shadow=False
        peak = strength*(1.62 if y>0 else 1.32)
        ob.color = (.28,.19,.12,peak)
        ob.rotation_euler.z=.148+.106*sin(i*7.1)
        ob.rotation_euler.y=.012*sin(i*9.53)
        loc,sizes,opacity = [],[],[]
        for f in range(-4,391,4):
            t = (f-centre)/base.FPS
            v = .13*(f/base.FPS)+i*8.35
            # Integrate a light gust, with more loss of speed close to
            # the ground. Dilution follows the gust, the drift continues.
            speed = (.91 if z>.6 else .695)+.064*cos(7.7*i)
            d = speed*t+.086*(sin(1.93*t+v)-sin(v))
            life = 3.1+2.3*z
            strength_at_t = peak*(1.+.124*sin(2.2*t+v)+.067*cos(3.16*t-v))
            opacity.append((f,strength_at_t*exp(-.5*(t/life)**2)))
            loc.append((f,(x+base.WIND[0]*d,y+base.WIND[1]*d,z+l*(.108*sin(2.*t+v)+.05*sin(3.91*t-v)))))
            sizes.append((f,(w*(1+.12*sin(t*1.15+v)),h*(1+.09*cos(.64*t-v)),l*(1+.135*cos(1.24*t+v)))))
        _track(ob,'location',loc)
        _track(ob,'scale',sizes)
        base._keys(ob,'color',3,opacity)
    return len(sites)


def apply():
    """Make the set that is in the scene move."""
    coll = bpy.data.collections.new('MOTION')
    bpy.context.scene.collection.children.link(coll)
    for label, func in (
            ('fairing fittings',_doors),
            ('tree instancers',_trees),
            ('high cloud penumbra',_fringe),
            ('wind indicator',_sock),
            ('silt from the verge',_powder),
            ):
        try:
            count = func(coll)
            print('MOTION %s: %d' % (label,count))
        except Exception as exc:
            print('MOTION %s: skipped (%s)' % (label,exc))
