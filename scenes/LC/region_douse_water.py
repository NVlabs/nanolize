"""Resolved part of the deluge. See region_douse for the corresponding fine mist.
Guttering and spray are in pad coordinates once a truck is home. Shape keys
describe liquid ligaments, scene time carries detached packets with drag.
"""
from math import pi, sqrt, sin, cos
import random
import bpy
import numpy as np
import base as b

G = 9.81
GIRDERS = (4,6,8)
HEAVY = (1,6,8)
LIP_SPRAY = (1,4,6,7,8)
STRINGS = (1,1,1,1,1,1,2,2)
BEADS = (2,3,5,6,7,8)
SEGMENTS, SIDES = 25, 6
SLIT = .928   # x of the lower chord of the service arms
# Cross-sectional area handed to the central flow and the two edges of
# each fan, respectively. The three sections are fed by a single bore.
SPLIT = tuple(sqrt(a) for a in (.63,.215,.155))
FRINGE = (.0, -1.06, 1.32)
# The right-hand lagging gets wet unevenly, leaving dry-backed sections
# between clips under the shadow of the upper rail.
WET = {4:.85, 5:.69, 6:1.03, 7:.61, 8:.52}
DROP_ARMS = (7,8)


def _mesh(col,name,v,f,mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    ob = bpy.data.objects.new(name,me)
    col.objects.link(ob)
    if mat:
        me.materials.append(mat)
        me.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    return ob


def water(name, clarity, rough, tint, filling=1.):
    m = bpy.data.materials.new('DOUSE_' + name)
    m.use_nodes = True
    m.diffuse_color = (*tint, 1.)
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['IOR'].default_value = 1.333
    p.inputs['Transmission Weight'].default_value = clarity
    p.inputs['Roughness'].default_value = rough
    # A subpixel filament stands for a string of particles with air gaps.
    # The fill fraction is especially important in the glare of the column.
    if filling < 1.:
        tree = m.node_tree
        passthrough = tree.nodes.new('ShaderNodeBsdfTransparent')
        passthrough.location = (190,-510)
        mix = tree.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value = filling
        mix.location = (390,220)
        output = tree.nodes.get('Material Output')
        output.location = (630,220)
        tree.links.new(passthrough.outputs[0],mix.inputs[1])
        tree.links.new(p.outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],output.inputs['Surface'])
    return m


def _aerated(mat, cloudy, clear, polished, rough):
    """Clear drops reflect a tighter image of the flame. Broken, aerated
    packets return a broader highlight. Use the stable instance and mesh
    island IDs so the state travels with the water and never flickers.
    """
    nt = mat.node_tree
    node, link = nt.nodes.new, nt.links.new
    mix = node('ShaderNodeMath')
    mix.operation = 'ADD'
    link(node('ShaderNodeObjectInfo').outputs['Random'],mix.inputs[0])
    link(node('ShaderNodeNewGeometry').outputs['Random Per Island'],mix.inputs[1])
    state = node('ShaderNodeMath')
    state.operation = 'FRACT'
    link(mix.outputs[0],state.inputs[0])
    bsdf = nt.nodes.get('Principled BSDF')
    for pin,lo,hi in (('Roughness',rough,polished),('Transmission Weight',cloudy,clear)):
        value = node('ShaderNodeMath')
        value.operation = 'MULTIPLY_ADD'
        value.inputs[1].default_value = hi-lo
        value.inputs[2].default_value = lo
        link(state.outputs[0],value.inputs[0])
        link(value.outputs[0],bsdf.inputs[pin])
    layout(nt)
    return mat


def materials():
    # Millimetre bubbles entrained in the dispersed sprays return much more
    # skylight than glass-clear drips hanging on the metal.
    return (_aerated(water('Pressurised',.75,.085,(.69,.83,.89),.79),.36,.98,.035,.175),
            _aerated(water('Shear',.42,.17,(.85,.91,.93),.56),.185,.958,.052,.236),
            _aerated(water('Runoff',.79,.079,(.73,.84,.89),.86),.42,.92,.048,.16),
            water('Film',.95,.065,(.81,.9,.92)),
            _aerated(water('Fan',.72,.138,(.73,.86,.91),.255),.36,.94,.048,.173))


def _jets(arm, seed, flow):
    """Area-equivalent orifice per head. Each arm actuates at its own stop.
    The six staggered starts and initial speeds are the ones in launch_gas.
    Return main flight, two splitting edges, then the same for each head.
    """
    rng = random.Random(seed+arm*137)
    specs = []
    q = flow / (60 * 8 * len(b.QUENCH[arm]))
    # A fouled outlet and a pair of heavier ones per arm. Preserve the
    # total flow, vary the breakup length and angular spread with head.
    shares = [1.23,.71,1.18,.93,1.09,.86]
    random.Random(seed+arm*93).shuffle(shares)
    for j, point in enumerate(b.QUENCH[arm]):
        speed = 9. + .46*j
        radius = sqrt(q*shares[j] / (pi * speed))
        start = b.PARK_T[arm-1] + .035*(j%3)
        # Broad side of the fans is across the truck. Outer tips catch air.
        vx = -.11*speed + rng.uniform(-.32,.31)
        vy = -.14*speed + rng.uniform(-.84,.74)
        until = rng.uniform(.18,.395)*shares[j]
        for k, (frac,splay) in enumerate(zip(SPLIT,FRINGE)):
            tx = vx + rng.uniform(-.63,.49) * abs(splay)
            ty = vy + splay*rng.uniform(.54,1.93)
            vz = -sqrt(speed*speed-tx*tx-ty*ty) * rng.uniform(.96,1.)
            life = until * (1. if not k else rng.uniform(.45,1.17))
            specs.append((point,(tx,ty,vz),radius*frac,start,life,k))
    return specs


def _drains(arm,seed):
    """Return flow spills over two low points of the flanged bottom chord."""
    rng = random.Random(seed + 113*arm)
    drains = []
    for side,along in ((1,.64),(-1,.82)):
        along = (along + rng.uniform(-.11,.05)) * (b.ARM_LENGTH[arm-1]-1.59)
        p = b.parked_point(arm, (side*(SLIT+.085),-along,b.ARM_DZ[arm-1]-1.126))
        t = b.PARK_T[arm-1] + rng.uniform(.14,.38)
        heavy = arm in HEAVY and side == 1
        radius = .029 if heavy else rng.uniform(.010,.018)
        v = (rng.uniform(-.13,.06),-side*rng.uniform(.19,.50), -rng.uniform(.7,1.57))
        life = rng.uniform(.4,.72) * (1.29 if heavy else 1.)
        drains.append((p,v,radius,t,life,3))
        if side == 1 and arm in GIRDERS:
            # Part of the same return flicked out by the toe of the girder.
            drains.append((p,(v[0]-.56,v[1]-rng.uniform(1.82,2.46),.36),.014,
                           t+.043,rng.uniform(.26,.42),4))
    # The broken edge of the short deflected sheet rolls into two thin
    # threads either side of the rivet line. Both start on the same lip.
    if arm in GIRDERS:
        p,v,r,t,span,k = drains[1]
        for offset,turn in ((-.042,.71),(.067,1.23)):
            edge = (p[0]+offset,p[1]+.044*offset,p[2])
            along = v[0]+rng.uniform(-.43,.43)
            drains.append((edge,(along,v[1]*turn,rng.uniform(-.54,.48)),
                           r*rng.uniform(.43,.7),t+.025,span*rng.uniform(.67,1.26),4))
    return drains


def _smooth(a):
    a = np.clip(a,0.,1.)
    return a*a*(3.-2.*a)


def _deform(spec,seed):
    """Follow the leading edge out of each outlet. The velocity of a packet
    sampled at emission travels down with the water.
    Vary the breakup point by advecting changes in thickness and aeration.
    """
    p,V,r,t0,life,k = (np.array(a) for a in zip(*spec))
    rng = np.random.default_rng(seed)
    n = len(p)
    eta = np.linspace(0,1,SEGMENTS+1)
    a = life[:,None]*eta
    # Seeded line pressure and breakup noise, in range time. Identical state
    # at the same instant in different shots. Smoothly interpolate the samples.
    field = rng.normal(0.,1.,(n,406,4))
    flutter = rng.normal(0.,1.,(n,128,4))
    phase = rng.random((n,1))
    row = np.arange(n)[:,None]
    rough = np.where(k==0,.43,np.where(k<3,1.14,.51))[:,None]
    angle = np.arange(SIDES)[None,None,:]*(2*pi/SIDES)
    # Outer lip of a fan nozzle: the sheet gets broader and thinner
    # before it tears. Its area is conserved as the cross section flattens.
    opening = (1.+9.6*_smooth(eta*1.65))[None,:,None]
    across = np.where(k[:,None,None]==1,opening,
                      np.where(k[:,None,None]==4,.37*opening+.63,1.28))
    def advect(values,clock):
        ix = np.clip(clock.astype(int),0,values.shape[1]-2)
        s = _smooth(clock-ix)[...,None]
        return (1-s)*values[row,ix] + s*values[row,ix+1]
    def shape(t):
        q = t-t0[:,None]
        tau = np.minimum(a, np.maximum(q,0.))
        release = t-tau+1.
        m = advect(field,27.*release+phase)
        X,Y,Z,H = np.moveaxis(m,-1,0)
        U,W,P,D = np.moveaxis(advect(flutter,7.83*release+phase),-1,0)
        # No horizontal acceleration within the last 18 cm of the sleeve.
        # A slowly wandering sheet tears into finer, faster fluctuations.
        # Accelerate the leading sheet as pressure builds, without a
        # following ring overtaking its neighbour during the first surge.
        pwr = .77+.23*_smooth(q/.17)
        z = p[:,2,None] + tau*(V[:,2,None]*pwr - .5*G*tau)
        free = np.where(k[:,None]<3,np.maximum(0.,tau-.18/np.maximum(1.,-V[:,2,None])),tau)
        x = p[:,0,None] + free*(V[:,0,None]*pwr + rough*(.11*X+.28*U)) + b.WIND[0]*free*free*.24
        y = p[:,1,None] + free*(V[:,1,None]*pwr + rough*(.14*Y+.34*W)) + b.WIND[1]*free*free*.24
        # A compact throat, aerated torn edges then necking and pinch-off.
        w = r[:,None] * (1.+.34*_smooth(eta*3.)) * _smooth((q-a)/.061)
        w *= np.clip(1.+(.53*Z+.29*P)*eta,.02,1.91)
        w *= _smooth((1.-eta)*4.) * _smooth((.78-eta+.235*H+.18*D)*6.)
        w *= np.where(k[:,None]==1,np.maximum(.12,1.+.3*X),1.)
        # Only the core runs inside the sleeve. Let the edges open from
        # there, avoiding multiple transparent surfaces at the throat.
        w *= np.where((k[:,None]==1)|(k[:,None]==2),_smooth(free/.049),1.)
        w *= np.where(k[:,None]==4, .15+.85*_smooth(.62+.79*P),1.)
        ang = angle + ((.52*H+.76*P)*eta)[:,:,None]
        dx = w[:,:,None]*np.cos(ang)/across
        dy = w[:,:,None]*np.sin(ang)*across
        # Lie across the velocity vector, even on a slow edge drain.
        dz = np.clip((dx*V[:,None,None,0]+dy*V[:,None,None,1]) /
                     np.maximum(.56, -V[:,None,None,2]+G*tau[...,None]),-.025,.025)
        return np.stack((x[...,None]+dx, y[...,None]+dy, z[...,None]+dz),-1).reshape(-1,3).astype('f')
    return shape


def _streams(col,arm,mats,spec,seed):
    """An absolute shape per shutter centre plus two handles. Interpolate
    linearly so a filament cannot overshoot the outlet during birth.
    """
    f = []
    stride = SEGMENTS*SIDES+2
    for j in range(len(spec)):
        first = j * (SEGMENTS+1)*SIDES
        for n in range(SEGMENTS):
            for m in range(SIDES):
                x = first+n*SIDES+m
                y = first+n*SIDES+(m+1)%SIDES
                f.append((x,x+SIDES,y+SIDES,y))
        f.extend((tuple(range(first,first+SIDES)),
                  tuple(reversed(range(first+SEGMENTS*SIDES,first+(SEGMENTS+1)*SIDES)))))
    deform = _deform(spec,seed+arm)
    # A fractional key holds the dry state right up to the mechanical
    # stop. Starting one integer frame earlier wets the truck mid-swing.
    first = max(0.,b.frame_at(b.PARK_T[arm-1]))
    next_frame = int(first)+1
    ob = _mesh(col,'DOUSE_A%02d_FallingWater'%arm,deform(b.time_at(first)),f,mats[0])
    ob.data.materials.append(mats[1])
    ob.data.materials.append(mats[2])
    ob.data.materials.append(mats[4])
    ids = [(0,3,1,2,2)[k] for *_,k in spec]
    ob.data.polygons.foreach_set('material_index',np.repeat(ids,stride).astype('i'))
    ob.shape_key_add(name='Basis', from_mix=False)
    keys = ob.data.shape_keys
    keys.name = ob.name+'_States'
    keys.use_relative = False
    keys.key_blocks[0].interpolation = 'KEY_LINEAR'
    for frame in range(next_frame,b.N+2):
        key = ob.shape_key_add(name='T%05d'%round(1000*b.time_at(frame)),from_mix=False)
        key.interpolation = 'KEY_LINEAR'
        key.data.foreach_set('co', deform(b.time_at(frame)).ravel())
    for frame, k in ((first,keys.key_blocks[0]),(next_frame,keys.key_blocks[1]),
                     (b.N+1,keys.key_blocks[-1])):
        keys.eval_time = k.frame
        keys.keyframe_insert('eval_time',frame=frame)
    for curve in keys.animation_data.action.fcurves:
        for pt in curve.keyframe_points:
            pt.interpolation = 'LINEAR'
    return ob


def _rain(arm,jets,drains,seed):
    """Make one list of real launches. No looping particles or recycled IDs
    through a shutter. Each sub-source has independent timing and drag.
    """
    rng = random.Random(seed*5 + arm)
    packets = []
    # A pressure surge affects an entire fan of drops at once. Sample a
    # shared history per nozzle at the physical time of emission.
    fluctuations = np.random.default_rng(seed+arm).normal(size=(6,220,3)).tolist()
    def surge(j,t):
        w = 15.*t
        n = int(w)
        f = w-n
        f = f*f*(3.-2.*f)
        a,c = fluctuations[j][n:n+2]
        return (a[0]*(1-f)+c[0]*f,a[1]*(1-f)+c[1]*f,a[2]*(1-f)+c[2]*f)
    def bead(p,v,birth,life,tau,r,elongation,lag=0.):
        if birth+life < b.T0-.09 or birth > b.END_T+.09:
            return
        tx,ty,tz = b.WIND[0],b.WIND[1],-G*tau
        packets.append((*p,birth,life,tau,tx,ty,tz,v[0]-tx,v[1]-ty,v[2]-tz,r,elongation,lag))
    def ticks(on,rate):
        # Launch through C351 for all shots so neighbouring shot files
        # sample matching rain across a cut, including the oldest water in air.
        q = on
        while q < b.time_at(b.FRAMES['S5'],'S5') + .09:
            yield q
            q += rng.expovariate(rate)

    # Short grains beside each fan, then more dispersed slanting rain.
    for j,(p,(vx,vy,vz),r,on,life0,k) in enumerate(jets[::len(SPLIT)]):
        # Keep slightly dry tracks behind the outer ends of the channel.
        rate = (307 if j in (0,4) else 438) * (1.+.18*arm/8.)
        for t in ticks(on,rate):
            broad = rng.random()<.31
            fx,fy,fz = surge(j,t)
            scatter = .24 if not broad else 1.23
            # The southward launch momentum gradually gives way to the wind.
            v = (rng.gauss(vx+.44*fx,scatter),rng.gauss(vy-.25+.62*fy,scatter),
                 vz*rng.uniform(.6 if broad else .83,1.063)+.4*fz)
            tau = rng.uniform(.49,1.42) if broad else rng.uniform(.92,1.88)
            life = rng.uniform(.53,1.28)
            r1 = rng.uniform(.0011,.0039) * (.81 if broad else 1.02) * min(max(1.+.42*fx,.26),1.65)
            bead(p,v,t,life,tau,r1,rng.uniform(.028,.104),rng.uniform(.02,.16))
        # Coherent threads pinch apart in short bursts. Nearby beads are
        # launched within milliseconds of each other at almost the same speed.
        for t in ticks(on,5.7):
            dx = rng.uniform(-1.1,.8)
            dy = rng.uniform(-1.83,.94)
            tau = rng.uniform(.78,1.51)
            for n in range(rng.randint(5,12)):
                r1 = rng.uniform(.0023,.0087)
                v = (vx+dx+rng.gauss(0.,.052),vy+dy+rng.gauss(0.,.051),vz+rng.uniform(-.25,.32))
                bead(p,v,t+n*.012,rng.uniform(.63,1.16),tau,r1,r1*rng.uniform(9.,18.6),life0*.48)

    # Distinct long strings under slow edge drains. The first gutter runs
    # hard on 1, 6 and 8. As on the sheets, delay the spray behind the flood.
    edge = [d for d in drains if d[-1]==3]
    for j in range(STRINGS[arm-1]):
        p,v,r,on,life0,k = edge[j]
        for t in ticks(on,30.):
            vv = (v[0]+rng.gauss(0.,.12),v[1]+rng.gauss(0.,.18),v[2]*rng.uniform(.77,1.36))
            r1 = rng.uniform(.0027,.0074)
            bead(p,vv,t,rng.uniform(.73,1.45),rng.uniform(1.,1.79),r1,r1*rng.uniform(1.2,3.7),.05)
    if arm in BEADS:
        p,v,r,on,life0,k = jets[-1]
        for t in ticks(on,4.6):
            vec = (v[0]+.35, v[1]-rng.uniform(.7,1.6), v[2]+rng.uniform(.12,1.15))
            for n in range(15):
                vr = tuple(u+rng.gauss(0,.165) for u in vec)
                bead(p,vr,t+.004*n,rng.uniform(.51,.91),1.28,rng.uniform(.0016,.0068),rng.uniform(.026,.071),.162)
    if arm in LIP_SPRAY:
        # A wave along the toe of the channel periodically clears its lip.
        # A few heavier, faster packets run out ahead of the deflection.
        # Fine droplets have a shorter response and blow back under it.
        p,v,r,on,span,k = drains[1 if arm in GIRDERS else 0]
        t = on+.061
        while t < b.time_at(b.FRAMES['S5'],'S5'):
            width = rng.uniform(.062,.18)
            speed = abs(v[1])+rng.uniform(.71,1.75)
            lift = rng.uniform(-.39,.67)
            weight = rng.uniform(.69,1.19)
            for n in range(rng.randint(28,65)):
                u = rng.random()
                tau = rng.uniform(.46,1.35)
                radius = weight*rng.uniform(.0036,.0107)*tau**.65
                vel = (v[0]+rng.gauss(0.,.49),-speed*(1.12-.53*u)+rng.gauss(0.,.36),
                       lift+rng.gauss(0.,.52)-1.36*u)
                bead(p,vel,t+width*u,rng.uniform(.59,1.11),tau,radius,
                     radius*rng.uniform(2.2,7.8),rng.uniform(.034,.13))
            t += width+rng.uniform(.14,.38)
    return np.asarray(packets,dtype='f')


def _template(col,mat,kind):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=1,radius=1.)
    name = 'DOUSE_'+kind+'Packet'
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),dtype=bool))
    ob = bpy.data.objects.new(name,me)
    col.objects.link(ob)
    ob.hide_render = ob.hide_viewport = True
    me.materials.append(mat)
    return ob


def _flight(col,mat,kind='Water'):
    """Store closed-form trajectories in a single instancer for all arms.
    With v∞ = wind + gτ, displacement is v∞t + (v0−v∞)τ(1−exp(−t/τ)).
    """
    src = _template(col,mat,kind)
    ng = bpy.data.node_groups.new('DOUSE_'+kind+'Flight','GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT',socket_type='NodeSocketGeometry')
    L = ng.links.new
    N = ng.nodes.new
    def plug(x,d):
        if isinstance(x,(int,float)):
            d.default_value = x
        else:
            L(x,d)
    def op(fn,*values,clip=False):
        o = N('ShaderNodeMath')
        o.operation = fn
        o.use_clamp = clip
        for j,x in enumerate(values): plug(x,o.inputs[j])
        return o.outputs[0]
    def vec(fn,a,c):
        o = N('ShaderNodeVectorMath')
        o.operation = fn
        L(a,o.inputs[0])
        L(c,o.inputs['Scale' if fn=='SCALE' else 1])
        return o.outputs[0]
    def field(name,kind='FLOAT'):
        o = N('GeometryNodeInputNamedAttribute')
        o.data_type = kind
        o.inputs['Name'].default_value = name
        return o.outputs['Attribute']
    frame = N('GeometryNodeInputSceneTime').outputs['Frame']
    T = op('MULTIPLY_ADD',frame,1./b.RATE,b.T0-1./b.RATE)
    age = op('SUBTRACT',T,field('released'))
    t = op('MAXIMUM',age,0.)
    tau = field('response')
    e = op('EXPONENT',op('DIVIDE',op('MULTIPLY',-1.,t),tau))
    v = field('terminal','FLOAT_VECTOR')
    dv = field('excess','FLOAT_VECTOR')
    advect = vec('SCALE',v,t)
    slip = vec('SCALE',dv,op('MULTIPLY',op('SUBTRACT',1.,e),tau))
    velocity = vec('ADD',v,vec('SCALE',dv,e))
    points = N('GeometryNodeSetPosition')
    L(N('NodeGroupInput').outputs[0],points.inputs['Geometry'])
    L(vec('ADD',advect,slip),points.inputs['Offset'])
    orient = N('FunctionNodeAlignRotationToVector')
    orient.axis = 'Z'
    L(velocity,orient.inputs['Vector'])
    fadein = op('MULTIPLY',op('SUBTRACT',age,field('breakup')),14.,clip=True)
    fadeout = op('MULTIPLY',op('SUBTRACT',field('life'),age),4.5,clip=True)
    amount = op('MULTIPLY',fadein,fadeout)
    size = vec('SCALE',field('water_size','FLOAT_VECTOR'),amount)
    info = N('GeometryNodeObjectInfo')
    info.inputs['Object'].default_value = src
    info.inputs['As Instance'].default_value = True
    inst = N('GeometryNodeInstanceOnPoints')
    L(points.outputs[0],inst.inputs['Points'])
    L(info.outputs['Geometry'],inst.inputs['Instance'])
    L(orient.outputs['Rotation'],inst.inputs['Rotation'])
    L(size,inst.inputs['Scale'])
    L(op('GREATER_THAN',amount,.0001),inst.inputs['Selection'])
    L(inst.outputs[0],N('NodeGroupOutput').inputs[0])
    # Give the next artist a readable node graph when inspecting the file.
    layout(ng)
    return ng


def layout(ng):
    levels = {}
    def level(node):
        if node not in levels:
            levels[node] = 1 + max((level(l.from_node) for a in node.inputs for l in a.links),default=-1)
        return levels[node]
    for o in ng.nodes:
        i = level(o)
        row = sum(v==i for v in levels.values())
        o.location = (215*(i-6),-305*(row-1))


def _drops(col,arm,group,packets,kind='Rain'):
    ob = _mesh(col,'DOUSE_A%02d_%s'%(arm,kind),packets[:,:3],[],None)
    me = ob.data
    def attr(name,a,kind='FLOAT'):
        d = me.attributes.new(name,kind,'POINT')
        d.data.foreach_set('vector' if kind=='FLOAT_VECTOR' else 'value',np.ascontiguousarray(a).ravel())
    attr('id',np.arange(len(packets),dtype='i'),'INT')
    for name,j in (('released',3),('life',4),('response',5),('breakup',14)):
        attr(name,packets[:,j])
    attr('terminal',packets[:,6:9],'FLOAT_VECTOR')
    attr('excess',packets[:,9:12],'FLOAT_VECTOR')
    attr('water_size',packets[:,[12,12,13]],'FLOAT_VECTOR')
    ob.modifiers.new('DOUSE_Drag','NODES').node_group = group
    return ob


# Condensed water knocked off the damp coupling faces. Times in range
# seconds. These are short, finite spits with a diminishing tail, unrelated
# to the six header outlets that open much later when each arm is home.
# For each: onset, duration, count of visible packets, initial exit speed.
SHED = {
    4: ((2.64,.41,76,3.1),(3.46,.18,46,2.55),(4.17,.12,27,1.54)),
    5: ((2.77,.23,32,2.3),(3.78,.27,49,2.10)),
    6: ((2.52,.66,102,4.7),(3.57,.36,91,4.15),(4.36,.14,33,2.5)),
    7: ((2.91,.34,64,3.6),(3.70,.22,35,2.1),(4.59,.11,15,1.55)),
    8: ((2.61,.29,36,3.55),(3.32,.25,40,2.64),(4.14,.13,18,1.97)),
}


def condensate(col, paths, first, seed):
    """Interpolate the sampled carrier poses at the instant of release.
    Each packet inherits both the swing velocity and the outlet's aim.
    After that nothing is parented. The same analytic drag as for rain
    lets the gusts peel the finest water out of each short filament.
    """
    group = _flight(col,water('Condensate',.27,.148,(.89,.93,.95),.86),'Condensate')
    for i, trains in SHED.items():
        rng = random.Random(seed+612*i)
        basis = np.array(paths[i])
        deriv = np.gradient(basis[:,:3,3],axis=0)*b.RATE
        packets = []
        for t, span, count, speed in trains:
            # Run-off sheets pinch apart in small groups with similar drag.
            sheared = rng.uniform(-.11,.84)
            for n in range(count):
                u = n/count
                if n%8 == 0:
                    yaw = rng.gauss(sheared,.32)
                    pitch = rng.uniform(.41,1.04)
                    response = rng.uniform(.35,1.22)
                    scale = rng.uniform(.63,1.28)
                birth = t + span*u
                f = b.frame_at(birth)-first
                j = int(f)
                blend = f-j
                frame = basis[j]*(1-blend)+basis[j+1]*blend
                carried = deriv[j]*(1-blend)+deriv[j+1]*blend
                d = np.array((rng.gauss(yaw,.13),-1.,-rng.gauss(pitch,.18)))
                d *= speed * rng.uniform(1.1,1.52)*(1.-.47*u)/np.linalg.norm(d)
                origin = frame[:3,3]
                v0 = carried+frame[:3,:3] @ d
                tau = response*rng.uniform(.82,1.18)
                terminal = np.array((*b.WIND[:2],-G*tau))
                # Optical area of a narrow cluster of drops. The largest
                # ligaments leave first, followed by the finer scatter.
                r = scale*rng.uniform(.006,.022)*(.76+.38*(1.-u))
                life = rng.uniform(.52,1.14)
                packets.append((*origin,birth,life,tau,*terminal,*(v0-terminal),r,
                                r*rng.uniform(3.7,9.1),rng.uniform(.012,.079)))
        _drops(col,i,group,np.asarray(packets,dtype='f'),'CouplingMist')


def _pipe_runs(arm):
    """Find the actual horizontal sections of the insulated service pipe.
    ARMS adds a drop on 4 and a step up over the shelf on 8. Keeping each
    growing patch on a single level prevents floating as it lengthens.
    """
    sections = []
    for ob in b.arm(arm).children:
        if ob.type!='CURVE' or '.Insulated elbow' not in ob.name:
            continue
        pts = [q.co.to_3d() for q in ob.data.splines[0].points]
        for a,c in zip(pts,pts[1:]):
            if a.y> -2.72 or a.x < 1.02 or abs(a.x-c.x)+abs(a.z-c.z)>.001:
                continue
            if a.y-c.y>1.17:
                sections.append((-a.y+.04,-c.y-.055,a.x,a.z,ob.data.bevel_depth))
    if not sections:
        return ()
    sections.sort(key=lambda r:r[0])
    if len(sections)>1:
        return (sections[0],sections[-1])
    lo,hi,*profile = sections[0]
    return ((lo,lo+(hi-lo)*.44,*profile),(lo+(hi-lo)*.57,hi,*profile))


def _lagging(col, arm, seed, mats):
    """Water alone on the existing white tube. Two uneven wet tracks stop
    either side of a sheltered dry interval. The tube radius, lower tangent
    and straight run follow shared.tower's insulated elbow, in truck space.
    """
    if arm not in WET:
        return
    runs = _pipe_runs(arm)
    if not runs:
        return
    rng = random.Random(seed+970*arm)
    start = b.PARK_T[arm-1]+rng.uniform(.11,.32)
    wet_time = WET[arm]
    name = 'DOUSE_A%02d_WettedSleeve'%arm
    for k,(from_,to,x,z,radius) in enumerate(runs):
        angle = rng.uniform(.21,.42)
        pts,faces=[],[]
        for j in range(17):
            w = .5+.38*sin(pi*j/16)
            wide = rng.uniform(1.25,1.71)*w
            for i in range(7):
                theta = angle + wide*(i/6-.45)
                a = radius + rng.uniform(.0005,.002)
                y = -(to-from_)*j/16.-rng.uniform(0,.036)
                pts.append((x+a*sin(theta),y,z-a*cos(theta)))
                if j and i:
                    n = len(pts)-1
                    faces.append((n-8,n-7,n,n-1))
        film = _mesh(col,name+str(k),pts,faces,mats[3])
        film.parent = b.arm(arm)
        film.location.y = -from_
        # The collapsed cross section would otherwise glint before parking.
        f = b.frame_at(start+.21*k)
        film.hide_render = True
        film.keyframe_insert('hide_render',frame=f)
        film.hide_render = False
        film.keyframe_insert('hide_render',frame=f+.025)
        for dt,coverage in ((.0,0.),(.25,.26),(1.,.96)):
            film.scale.y = coverage
            film.keyframe_insert('scale',index=1,frame=b.frame_at(start+.21*k+wet_time*dt))
    if arm in DROP_ARMS:
        lo,hi,x,z,radius = runs[0]
        pts,faces=[],[]
        for j,(width,h) in enumerate(((.76,0.),(.54,.24),(.83,.54),(1.,.78),(.62,.95),(.02,1.))):
            for i in range(7):
                a = 2*pi*i/7
                pts.append((.009*width*cos(a),.009*width*sin(a)-.004*h,-.041*h))
                if j:
                    n = len(pts)-1
                    r = n+1 if i<6 else n-6
                    faces.append((n-7,n,r,r-7))
        drop = _mesh(col,name+'_Pendant',pts,faces,mats[2])
        drop.parent = b.arm(arm)
        drop.location = (x,-(lo+.44),z-radius+.004)
        when = start+wet_time*.65
        for dt,h in ((0.,0.),(.09,.21),(.32,.86),(.5,.73),(.76,.91),(1.,1.),
                     (1.14,.92),(1.37,1.1),(1.45,.84),(2.4,1.07),(3.6,1.17)):
            drop.scale = (sqrt(h),sqrt(h),h)
            drop.keyframe_insert('scale',frame=b.frame_at(when+dt))


def waterworks(col,arms,seed,flow):
    if not arms:
        return
    mats = materials()
    group = _flight(col,mats[1])
    for arm in arms:
        jets = _jets(arm,seed,flow)
        drains = _drains(arm,seed)
        ob = _streams(col,arm,mats,jets+drains,seed)
        ob['opening_T'] = b.PARK_T[arm-1]
        ob['rate_lps'] = flow*1000/60/8
        _drops(col,arm,group,_rain(arm,jets,drains,seed))
        _lagging(col,arm,seed,mats)
