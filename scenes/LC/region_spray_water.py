"""Only liquid here. Short continuous jets, disintegrating ligaments, impact
crowns and resolved glints in the northwest deck camera. Mist is in the VDB.
"""
import math
from math import pi, tau, sin, cos, exp, sqrt, atan2
import numpy as np
import bpy
import sim
import base as b

# 190 m3/min over the 29 ports. A coherent jet is ~80 mm across at pressure.
Q = 190. / (60 * len(b.NOZZLES))
G = 9.80665
LIP = b.LINER
T = b.WATER_T
T_MAX = 1.0  # S1 duration after T+2, including a shutter handle.
LOOSE_STRANDS = 5
SPLIT_FANS = (4,5,23,24)
BACKFLOW = ((-6.86,3.3),(-6.86,4.66),(-6.86,6.19),
            (-5.48,6.86),(-3.61,6.86),(-2.23,6.86))
Z = b.DECK_Z
FIRST = (4,5,6,7,22,23,24,28)
TORN = (4,5,6,23,24)
# Distance at which the dense neck has been torn into loose streams.
# North 24 grazes the casting. West 4 strikes the tail mast nearly square.
NECKS = {4:1.54,5:1.13,6:.97,7:.62,22:.92,23:1.67,24:1.23}
LATE = (3,7,22)
RETURN = (5,23)
# Sites of pooling and breakup at the slot. Local distances along each side.
RUNS = ((1,-4.6),(1,3.07),(0,3.78),(0,-3.17),(2,3.96),(2,-5.56),(3,-3.42),(3,5.15))
# (nozzle, arrival time after T+2, lateral displacement)
CROWNS = ((4,.18,.21),(5,.31,-.15),(23,.23,.07),(24,.40,-.08),(6,.54,.17),(22,.64,-.11))
# Groups of spray carried back off the NW lip.
CLUSTERS = ((-6.86,3.17,.43),(-3.76,6.86,.56),(-6.54,6.91,.79))
SEED = 32571
STEPS, SIDES = 16, 7
SLITS, SLOT_STEPS, SLOT_SIDES = 42, 9, 6
SLIT_RAIN = 950
SUBDIV = 1
BEADS = 1350     # satellite tracks per near port
BACKSPRAY = 3420 # per striking jet
MAIN_TRACKS = {3:16300,4:38100,5:33750,6:20400,7:7200,22:8100,23:34300,
               24:38900,25:12400,28:2500}
PLUME_GRAIN = 1300
FRINGE_SPLITS = 8

FAN_SPEED = (19.0, 24.0)

# Each tuple is one entrainment zone just outside the liner. Gas strips
# the head off the inward stream and throws the smaller fragments back.
# Along each zone, packets at adjacent times inherit the same velocity
# fluctuations. Upward speed drops as larger drops settle out.
SHEAR_ZONES = ((-6.89,3.28,.41,1.7,.78), (-6.9,5.06,.515,1.4,1.15),
               (-5.19,6.9,.655,2.11,.95),(-3.53,6.86,.32,1.42,.84))
SHEAR_BATCHES, SHEAR_FAMILY = 310, 17



def water_material():
    """Roughened by entrained air. The translucent lobe catches backlight."""
    m = bpy.data.materials.new('SPRAY_S1_AeratedWater')
    m.use_nodes = True
    nt=m.node_tree
    N,L=nt.nodes.new,nt.links.new
    bs=nt.nodes['Principled BSDF']
    bs.inputs['IOR'].default_value = 1.333
    bs.inputs['Transmission Weight'].default_value=.88
    bs.inputs['Roughness'].default_value=.046
    bs.inputs['Base Color'].default_value=(.936,.975,.993,1)
    tr=N('ShaderNodeBsdfTranslucent')
    tr.inputs['Color'].default_value=(.92,.952,.972,1)
    mix=N('ShaderNodeMixShader')
    tex=N('ShaderNodeTexNoise')
    tex.noise_dimensions='4D'
    tex.inputs['Scale'].default_value=48.
    tex.inputs['Roughness'].default_value=.7
    tex.inputs['Detail'].default_value=3.
    for f in (1,b.N+1):
        tex.inputs['W'].default_value = f * .78
        tex.inputs['W'].keyframe_insert('default_value',frame=f)
    L(N('ShaderNodeTexCoord').outputs['Object'],tex.inputs['Vector'])
    bump=N('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.006
    bump.inputs['Strength'].default_value=.48
    L(tex.outputs[0],bump.inputs['Height'])
    L(bump.outputs[0],bs.inputs['Normal'])
    L(bump.outputs[0],tr.inputs['Normal'])
    air=sim._m(nt,'MULTIPLY_ADD',tex.outputs[0],1.48,-.46,clamp=True)
    L(air,mix.inputs[0])
    L(bs.outputs[0],mix.inputs[1])
    L(tr.outputs[0],mix.inputs[2])
    L(mix.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    return m

def droplet_material():
    m=bpy.data.materials.new('SPRAY_S1_DispersedWater')
    m.use_nodes=True
    nt=m.node_tree
    N,L=nt.nodes.new,nt.links.new
    bs=nt.nodes['Principled BSDF']
    bs.inputs['Transmission Weight'].default_value=.82
    bs.inputs['IOR'].default_value=1.333
    fac=N('ShaderNodeObjectInfo').outputs['Random']
    rough=sim._m(nt,'MULTIPLY_ADD',fac,.159,.019)
    L(rough,bs.inputs['Roughness'])
    bs.inputs['Base Color'].default_value=(.97,.984,.994,1.)
    air=N('ShaderNodeBsdfTranslucent')
    air.inputs[0].default_value=(.98,.985,.994,1)
    mix=N('ShaderNodeMixShader')
    # Fewer entrained microbubbles in clear fragments of the jet.
    scatter=sim._m(nt,'MULTIPLY_ADD',fac,.72,.038)
    L(scatter,mix.inputs[0])
    L(bs.outputs[0],mix.inputs[1])
    L(air.outputs[0],mix.inputs[2])
    L(mix.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    return m

def _unit(a):
    return np.array((cos(a),sin(a),0.))

UP=np.array((0.,0.,1.))
def side(d):
    return np.array((-d[1],d[0],0.))

def smooth(t):
    u=np.clip(t,0,1)
    return u*u*(3-2*u)

class Flow:
    """An interval of water leaving a narrow slot. Speed, initial slope,
    fan angle and coherent travel length are in the slot's own frame."""
    def __init__(self, pos, d, speed, pitch, length, w, h, fan, start=0.,
                 end=10., rise=.17, curl=0., ripple=1., twist=0., drift=0.):
        self.pos,self.d=pos,d
        self.speed,self.pitch,self.length,self.w,self.h = speed,pitch,length,w,h
        self.fan,self.start,self.end,self.rise=fan,start,end,rise
        self.curl,self.ripple,self.twist,self.drift=curl,ripple,twist,drift

def heads(rng):
    """Water out of all heads and the torn edges of the five closest sheets."""
    primary=[]
    tufts=[]
    U=rng.uniform
    for i,pt in enumerate(b.NOZZLES):
        x,y,z=pt
        d=_unit(atan2(-y,-x))
        v=U(*FAN_SPEED)
        r=sqrt(Q/(pi*v))
        a=U(.193,.333)
        l=U(.29,.51)
        if i in TORN: l=U(.46,.76)
        if i==28: l=.25 # cut short by north foot
        j=Flow(np.array(pt),d,v,a,l,r,r,U(.035,.068),rise=U(.14,.24),
               twist=U(-.38,.38),drift=U(-.034,.057))
        if i in NECKS:
            j.length=NECKS[i]
            j.fan*=1.36
            j.curl=-.019
        primary.append(j)
        if i not in FIRST and i!=3: continue
        for rank,sign in enumerate((-1.,1.,-1.,1.)):
            # Split streams at the edge of the neck with different momentum.
            td=_unit(atan2(-y,-x)+sign*U(.038,.096))
            tufts.append(Flow(j.pos+side(d)*.015*sign,td,v*U(.85,1.03),a+U(-.118,.102),
                        l*U(.79,1.62),.014,.015,U(.002,.016),
                        start=U(.16,.265) if i in LATE else U(.01,.089),
                        twist=U(-.78,.78),ripple=1.15,drift=sign*.027))
            if i in NECKS:
                twig=tufts[-1]
                twig.length=j.length*(1.19,.66,1.07,.92)[rank]
                twig.w=(.018,.029,.011,.007)[rank]
                twig.h=(.011,.014,.006,.009)[rank]
                twig.fan*=(.6,1.27,.9,.46)[rank]
    return primary,tufts

def rim(rng):
    """Water curtains in the well flow down. The thick parts jump and
    atomise at the exposed edge. Five smaller trailing filaments snap free."""
    U=rng.uniform
    streams=[]
    for index,(i,y) in enumerate(RUNS):
        d=_unit(i*pi/2)
        p=d*(LIP-.051)+side(d)*y+UP*b.CURTAIN_Z
        streams.append(Flow(p,-d,3.3,-3.9,.646,U(.153,.31),.023,.20,
                       rise=U(.09,.16),twist=U(-.45,.36),ripple=1.7))
        if index<LOOSE_STRANDS:
            streams.append(Flow(p+side(d)*.17,-d,5.2,-1.76,1.16,.025,.018,.027,
                         start=U(.03,.24),end=U(.54,.9),rise=.07,ripple=1.9))
    return streams

def curtain(rng):
    """Meet the 42 individual slit faces in each side of the shared liner.
    The ribbons are thin enough to see the breaks between adjacent outlets
    before they fall into the atomised curtain in the well."""
    streams=[]
    U=rng.uniform
    for i in range(4):
        d=_unit(i*pi/2)
        # ML slots use increasing world X along N/S, Y along E/W.
        along=np.array((1.,0.,0.) if i%2 else (0.,1.,0.))
        for j in range(SLITS):
            pos=d*(LIP-.009)+along*(-6.72+.32*j+.139)+UP*(b.CURTAIN_Z+.004)
            v=U(1.86,3.36)
            m=U(11.7,14.2)
            streams.append(Flow(pos,-d,v,-m/v,U(.037,.093)*v,.148,U(.007,.012),
                       U(-.134,-.069),rise=U(.09,.198),ripple=1.73,
                       curl=U(.18,.67),twist=U(-.33,.34),drift=U(-.25,.25)))
    return streams

def well_particles(slots,rng):
    """Torn edges of the curtain accelerated by the downward current.
    Resolve more beads between the bells on the east and south liners.
    """
    result=[]
    U,N=rng.uniform,rng.normal
    for j in slots:
        clear=(j.pos[0]>LIP-1. or j.pos[1]<-LIP+1.) and abs(j.pos[0]+j.pos[1])<6.92
        n=SLIT_RAIN if clear else SLIT_RAIN//11
        d,across=j.d,side(j.d)
        birth=U(.023,T_MAX,n)
        pressure=.29+.71*smooth(birth/j.rise)
        # Near the ends of each slit, small masses tear off first.
        edge=U(-1.,1.,n)
        lateral=edge*np.sqrt(np.abs(edge))
        p=j.pos+across*lateral[:,None]*.125+N(0.,.003,(n,3))
        v_axial=j.pitch*j.speed*U(.73,1.12,n)
        v_lateral=N(0.,.91,n)-edge*.36
        v_forward=np.maximum(.39,N(j.speed,.83,n))
        v=(UP*v_axial[:,None]+across*v_lateral[:,None]+d*v_forward[:,None])*pressure[:,None]
        k=U(2.61,6.5,n)
        air=d*U(2.,5.)-UP*(U(21.,32.,(n,1))+G/k[:,None])
        life=U(.107,.209,n)
        r=.0018+.00552*U(0.,1.,n)**2.18
        stretch=U(1.56,5.82,n)
        result.append((p,v-air,air,birth,k,life,r,stretch))
    return result

def lee(rng):
    """The crossflow sheds narrow trailing streams behind the four castings."""
    U=rng.uniform
    flows=[]
    for i in range(4):
        d=_unit(i*pi/2)
        for sign in (-1,1):
            x=d*8.58+side(d)*(.928*sign)+UP*(Z+.105)
            flows.append(Flow(x,d,U(12.,16.),U(.048,.20),U(.32,.58),.055,.027,U(.037,.086),
                        start=.32+U(-.09,.153),rise=.092,drift=-.072*sign,twist=.53*sign))
    return flows

def kickback(rng):
    """Two reflected flows blown back along the near feeds."""
    flows=[]
    for i in RETURN:
        p=np.array(b.NOZZLES[i])
        d=_unit(atan2(p[1],p[0]))
        q=p-3.54*d
        q[2]=Z+.052
        for sign in (-1,1):
            flows.append(Flow(q+side(d)*sign*.16,d,rng.uniform(14.,22.),rng.uniform(.22,.40),
                   rng.uniform(.42,.67),.042,.033,.066,start=rng.uniform(.38,.6),
                   rise=.21,curl=-.15,drift=sign*.153,twist=rng.uniform(-.6,.6)))
    return flows

def ligaments(col,flows,material,rng,slots=False):
    """Sample the advected cross section and centreline every shutter interval.
    Closed, tapered tubes with a travelling, corrugated rim and variable width.
    The differential travel time splits their tips under falling pressure.
    """
    count=len(flows)
    def column(attr):
        a=np.array([getattr(j,attr) for j in flows])
        return a.reshape(count,1,1,-1)
    p,d=column('pos'),column('d')
    across=np.stack([-d[...,1],d[...,0],d[...,2]],axis=3)
    v,pitch,run,width,thick,fan=(column(s) for s in ('speed','pitch','length','w','h','fan'))
    start,end,rise,curl,ripple,twist,drift=(column(s) for s in
                                      ('start','end','rise','curl','ripple','twist','drift'))
    length,n=(SLOT_STEPS,SLOT_SIDES) if slots else (STEPS,SIDES)
    u=np.linspace(0.,1.,length).reshape(1,length,1,1)
    if slots: u[0,1,0,0]=.008  # retain a sharp junction at the orifice
    theta=np.arange(n).reshape(1,1,n,1)*tau/n
    # Frozen eddies swept out of each mouth. Main bends are correlated
    # across ~45 cm, with smaller ripples at shear edges.
    samples = rng.normal(size=(count,256,7))
    rings = rng.normal(size=(count,256,n))
    ix=np.arange(count).reshape(-1,1)
    def point_at(t):
        retarded = (t-u*run/v)
        q=(retarded+.61)*122.
        floor=np.floor(q).astype(int)[:,:,0,0]
        f=(q%1)[:,:,0,:]
        lo,hi=samples[ix,floor],samples[ix,floor+1]
        e=lo+(hi-lo)*f
        lo,hi=rings[ix,floor],rings[ix,floor+1]
        wave=(lo+(hi-lo)*f)[...,None]
        bend,lift,tear,bank,pinch,fold,rip=(z[:, :, None, None] for z in e.transpose(2,0,1))
        # A pressure front travels a shorter distance while the valve opens.
        age=np.maximum(0.,t-start)
        tip=np.minimum(run*(1+.132*rip[:, -1:]),v*age*(.24+.66*smooth(age/rise)))
        tail=np.maximum(0.,(t-end)*v)
        path=tail+u*np.maximum(0.,tip-tail)
        flow=np.clip((path/run),0.,1.2)
        speed=v*(.29+.71*smooth((t-start-.5*path/v)/rise))
        height=(pitch+curl*flow)*path-.5*G*(path/speed)**2
        # Feed elbows tip up 31 degrees. The water flattens under load.
        if not slots:
            height[:len(b.NOZZLES)]+=((.59-pitch)*path*.087/(.087+path))[:len(b.NOZZLES)]
        axis=p+d*path+across*path*drift+UP*height
        amplitude=path*flow*ripple
        axis+=amplitude*(bend*.035*across+lift*.039*UP)
        width1=(width+path*fan)*np.maximum(.09,1+.32*tear*flow)
        depth=thick*(1.-.46*flow)*np.maximum(.1,1.+.32*pinch*flow)
        # Azimuthal corrugations ripple differently on opposite edges.
        bank_angle=twist*flow+.23*bank*flow*ripple
        # At the upright liner the exit section is nearly horizontal.
        # Use the perpendicular to the stream, even for the fast descent.
        cross_up=np.where(pitch<-.7,(UP-d*pitch)/np.sqrt(1.+pitch*pitch),UP)
        tangent=np.cos(bank_angle)*across+np.sin(bank_angle)*cross_up
        normal=-np.sin(bank_angle)*across+np.cos(bank_angle)*cross_up
        taper=(smooth(age/.034)*smooth((tip-tail)/.27)*(.035+.965*smooth((1.-u)/.49)))
        edge=(1.+np.clip(ripple*(.08+.41*flow)*wave,-.57,.64))
        bark=(np.cos(theta)*width1*tangent+np.sin(theta)*depth*normal)
        bark+=fold*(np.cos(theta)**2)*normal*.037*path
        coords=axis+taper*edge*bark
        if t<0: return np.broadcast_to(p,coords.shape).reshape(-1,3).copy()
        return np.where((tail>=tip),p,coords).reshape(-1,3)
    faces=[]
    for k in range(count):
        root=k*n*length
        for j in range(length-1):
            index=root+j*n
            for ii in range(n):
                a=index+ii
                f=index+(ii+1)%n
                faces.append((a,f,f+n,a+n))
        faces.extend([tuple(root+i for i in reversed(range(n))),
                      tuple(root+(length-1)*n+i for i in range(n))])
    name='SPRAY_S1_Slots' if slots else 'SPRAY_S1_Ligaments'
    return animate_water(col,name,material,point_at,faces)

def animate_water(col,name,material,point_at,faces):
    """One closed surface per flow type, evaluated on the range clock."""
    mesh=bpy.data.meshes.new(name)
    f0=math.floor(b.frame_at(T))
    mesh.from_pydata(point_at(b.time_at(f0)-T),[],faces)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=np.bool_))
    mesh.materials.append(material)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    col.objects.link(ob)
    basis=ob.shape_key_add(name='Valve shut')
    keys=mesh.shape_keys
    keys.name=name
    keys.use_relative=False
    basis.interpolation='KEY_LINEAR'
    for frame in range(f0+1,b.N+2):
        arr=np.ascontiguousarray(point_at(b.time_at(frame)-T),dtype=np.float32)
        key=ob.shape_key_add(name='T%03d'%frame,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',arr.ravel())
    for f,time in ((b.frame_at(T),0.),(f0+1,10.),(b.N+1,key.frame)):
        keys.eval_time=time
        keys.keyframe_insert('eval_time',frame=f)
    for fc in sim._fcurves(keys):
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    if SUBDIV:
        sub=ob.modifiers.new(name,'SUBSURF')
        sub.levels=sub.render_levels=SUBDIV
    # No dry shape in the BVH before the quench reaches the deck.
    for f,state in ((f0,True),(f0+1,False)):
        ob.hide_render=state
        ob.keyframe_insert('hide_render',frame=f)
    return ob

class Swarm:
    """Sparse non-repeating trajectories. Store launch conditions, not a mesh
    per frame. A point becomes one linked droplet only during flight.
    """
    def __init__(self):
        self.arcs=[]
    def add(self,t,p,v,air,k,life,r,stretch):
        if t>T_MAX: return
        terminal=air-UP*(G/k)
        self.arcs.append((p, v-terminal, terminal, t, k, life, r, stretch))

    def geometry(self,col,batches):
        name='SPRAY_S1_Scatter'
        p,dv,w,t,k,life,r,stretch=(np.concatenate([np.asarray(items),*parts])
                           for items,parts in zip(zip(*self.arcs),zip(*batches)))
        # In the engineering view 1 pixel spans ~3 mm at the near edge
        # and ~7 mm along the back of the liner. Sample subpixel mist in
        # proportion to its cross section, conserving the expected area.
        # Do this once per trajectory, never resample between frames.
        optical=np.linalg.norm(p-np.array(b.s.ML_E8),axis=1)
        limit=np.clip(optical*.000212,.0017,.0039)
        prob=np.clip((r/limit)**2,.14,1.)
        retain=(np.random.default_rng(SEED+11).random(len(t))<prob)&(t<b.time_at(b.N+1)-T)
        r=r/np.sqrt(prob)
        p,dv,w,t,k,life,r,stretch=(a[retain] for a in (p,dv,w,t,k,life,r,stretch))
        mesh=bpy.data.meshes.new(name)
        mesh.vertices.add(len(t))
        mesh.vertices.foreach_set('co',np.ascontiguousarray(p,dtype=np.float32).ravel())
        mesh.update()
        ob=bpy.data.objects.new(name,mesh)
        col.objects.link(ob)
        def store(key,data,vec=False):
            at=ob.data.attributes.new(key,'FLOAT_VECTOR' if vec else 'FLOAT','POINT')
            at.data.foreach_set('vector' if vec else 'value',np.ascontiguousarray(data,dtype=np.float32).ravel())
        store('slip',dv,True)
        store('terminal',w,True)
        store('birth',t)
        store('drag',k)
        store('bottom',np.where(p[:,2]<Z-.1,b.UNDERSIDE,Z+.016))
        store('life',life)
        store('radius',r)
        store('stretch',stretch)
        ob.data.attributes.new('id','INT','POINT').data.foreach_set('value',np.arange(len(t),dtype=np.int32))
        ng,in_node,out_node=sim._gn(name)
        N,L=ng.nodes.new,ng.links.new
        def math_node(op,a,b): return sim._m(ng,op,a,b)
        def mul(a,b): return math_node('MULTIPLY',a,b)
        def sub(a,b): return math_node('SUBTRACT',a,b)
        def plus(a,b): return sim._vm(ng,'ADD',a,b)
        def scale(a,b): return sim._vm(ng,'SCALE',a,scale=b)
        def get(key,vec=False): return sim._attr(ng,key,'FLOAT_VECTOR' if vec else 'FLOAT')
        def clamp(a): return sim._m(ng,'MULTIPLY',a,1.,clamp=True)
        frame=math_node('MINIMUM',N('GeometryNodeInputSceneTime').outputs['Frame'],b.N+1.)
        age=sub(mul(sub(frame,b.frame_at(T)),1./b.RATE),get('birth'))
        lf=get('life')
        age=math_node('MINIMUM',lf,math_node('MAXIMUM',age,0.))
        # dv/dt = k (w_air - v) - g. Integrate analytically in the file so
        # subframe shutter samples and out-of-order renders agree.
        dv=get('slip',True)
        term=get('terminal',True)
        drag=get('drag')
        e=math_node('POWER',exp(1.),mul(mul(-1.,age),drag))
        delta=plus(scale(term,age),scale(dv,math_node('DIVIDE',sub(1.,e),drag)))
        velocity=plus(term,scale(dv,e))
        sp=N('GeometryNodeSetPosition')
        L(in_node.outputs[0],sp.inputs['Geometry'])
        L(delta,sp.inputs['Offset'])
        height=N('ShaderNodeSeparateXYZ')
        L(N('GeometryNodeInputPosition').outputs[0],height.inputs[0])
        # Smooth collapse on reaching the steel or a hot, dry patch.
        contact=clamp(mul(sub(height.outputs[2],get('bottom')),33.))
        age_gain=mul(clamp(mul(age,64.)),clamp(mul(sub(lf,age),27.)))
        gain=mul(age_gain,contact)
        radius=mul(get('radius'),gain)
        size=sim._xyz(ng,radius,radius,mul(radius,get('stretch')))
        align=N('FunctionNodeAlignRotationToVector')
        align.axis='Z'
        L(velocity,align.inputs['Vector'])
        turn=N('FunctionNodeRandomValue')
        turn.data_type='FLOAT'
        turn.inputs[3].default_value=tau
        turn.inputs['Seed'].default_value=SEED
        L(sim._xyz(ng,0.,0.,turn.outputs[1]),align.inputs['Rotation'])
        # Capillary necks, flattened drops, nearly round beads and fragments
        # peeling off a fold. Index is fixed throughout a flight, including
        # subframe samples. The turn about the velocity is independent.
        shapes=N('GeometryNodeGeometryToInstance')
        material=droplet_material()
        for i,(taper,bend,squash,neck,aspect) in enumerate((
                (.36,.23,.81,.0,1.),(.14,.06,1.,.0,.78),(.11,.19,.67,.38,1.21),
                (.56,-.39,.91,.12,1.34),(.17,-.26,.65,.10,1.),(.06,.09,1.,.04,.65),
                (-.31,.18,.91,.48,1.17),(.41,.39,.77,.17,1.09))):
            bead=sim._ico(name+'_Bead%d'%i,1.,col)
            for v in bead.data.vertices:
                x,y,z=v.co
                thin=1.-neck*exp(-15.*z*z)
                v.co.x=x*thin*(1.-taper*z)+bend*z*z-.092*y
                v.co.y=y*thin*(squash-.21*z)+.166*x-bend*.83*z*z
                v.co.z=z*aspect
            bead.data.materials.append(material)
            # The drop samples one refraction of the surrounding light.
            bead.visible_transmission=False
            src=N('GeometryNodeObjectInfo')
            src.inputs['Object'].default_value=bead
            L(src.outputs['Geometry'],shapes.inputs['Geometry'])
        ob.visible_transmission=False
        io=N('GeometryNodeInstanceOnPoints')
        io.inputs['Pick Instance'].default_value=True
        L(shapes.outputs[0],io.inputs['Instance'])
        L(sp.outputs[0],io.inputs['Points'])
        L(size,io.inputs['Scale'])
        L(align.outputs[0],io.inputs['Rotation'])
        L(io.outputs['Instances'],out_node.inputs[0])
        L(math_node('GREATER_THAN',gain,.002),io.inputs['Selection'])
        ob.modifiers.new(name,'NODES').node_group=ng
        return ob

def jet_particles(swarm,primary,rng):
    """Dense near spray with thinning satellite arcs. Reserve a dark split in
    each of four near fans where the streams divide at a fitting or loud jet."""
    U,N=rng.uniform,rng.normal
    for i,j in enumerate(primary):
        n=BEADS if i in FIRST else BEADS//7
        transverse=side(j.d)
        for l in range(n):
            t=U(.018,T_MAX)
            a=min(1.,t/j.rise)
            speed=j.speed*(.23+.77*a*a*(3.-2.*a))*U(.72,1.08)
            strip=N(0.,.079)
            if i in SPLIT_FANS and abs(strip)<.052:
                strip+=.064 if strip>=0 else -.064
            if i in LATE and t<.274:
                strip*=.40
            dir0=j.d+transverse*(strip+j.drift)
            z0=j.pitch+N(-.011,.081)
            k=U(1.04,3.86)
            r=.00122+.00584*rng.random()**2.72
            # Air opposing the jet turns the smallest beads back.
            air=-j.d*(7.+12.*(k-1.)/2.86)*a+np.array(b.WIND)*.55
            swarm.add(t,j.pos+transverse*N(0.,.018),speed*(dir0+UP*z0),air,k,U(.113,.34),r,U(1.,3.91))

def impact_particles(swarm,rng):
    """The outbound sheet has a fast, fine tail and a much heavier short
    range component. Most of it stays within the lowest metre of the view."""
    U,N=rng.uniform,rng.normal
    for x,y in BACKFLOW:
        d=_unit(atan2(y,x))
        transverse=side(d)
        for _ in range(BACKSPRAY):
            t=U(.192,T_MAX)
            q=min(1.,(t-.142)/.5)
            contrast=.49+.51*q
            air=d*U(12.,36.)*contrast+np.array(b.WIND)
            v=(d*U(5.,22.)+transverse*N(0.,2.6)+UP*N(2.23,2.56))*contrast
            p=np.array((x,y,Z+U(.10,.28)))+transverse*N(.0,.37)
            swarm.add(t,p,v,air,U(2.9,9.81),U(.076,.258),
                      .00118+.0055*rng.random()**2.4,U(1.05,3.64))

def crown_particles(swarm,rng):
    """Six distinct split impacts in standing water. The breaking edge
    separates into prongs and then into smaller beads, sheared downwind."""
    U,N=rng.uniform,rng.normal
    landings=[]
    for i,t,drift in CROWNS:
        p=np.array(b.NOZZLES[i])
        d=_unit(atan2(p[1],p[0]))
        # Three side fans hit the rising spray near the inner lip, the
        # other three fall short and punch into water pooled by the feet.
        hit={6:3.84,22:4.02,23:2.94}.get(i,U(.95,1.68))
        p=p-d*hit+side(d)*drift
        p[2]=Z+.064
        landings.append((p,t))
        for _ in range(rng.integers(10,17)):
            r=_unit(U(0,tau))
            u=U(1.,4.7)
            lift=U(.77,3.15)
            delay=U(-.036,.041)
            for j in range(13):
                swarm.add(t+delay+N(0,.008),p+r*U(.04,.12),
                      r*(u+N(0,.35))+UP*(lift+N(.0,.37))+d*U(1.5,2.5),
                      d*U(4.5,9.5)+np.array(b.WIND),U(1.6,7.),U(.094,.225),
                      .0021+.0105*rng.random()**2.1,U(1.22,3.6))
    return landings

def free_clusters(swarm,rng):
    """Hollow pockets let a few clots escape from the rolling sheet."""
    U,N=rng.uniform,rng.normal
    for x,y,t in CLUSTERS:
        d=_unit(atan2(y,x))
        for _ in range(7):
            vel=d*U(8.,15.)+UP*U(1.62,5.74)+side(d)*U(-2.2,3.3)
            start=t+N(0.,.027)
            base=np.array((x,y,Z+U(.19,.55)))+side(d)*N(0.,.142)
            for __ in range(rng.integers(11,54)):
                r=.0018+.0066*rng.random()**2.3
                swarm.add(start+N(0.,.013),base+N(0.,.033,3),vel+N(0.,.94,3),
                    d*16.+np.array(b.WIND),U(1.25,4.35),U(.15,.316),r,U(1.,3.01))

def mast_strike(initial,vel,term,k,birth,life,r,rng):
    """Intersect the #4 trajectories with the inclined face of the mast
    cabinet. Water goes broadside against the cover, with a thinner spray
    coming off its sides. Solve time at contact in the same drag field as
    the node tree, so that the splash cannot precede the reaching jet.
    """
    out=_unit(math.radians(155.))
    tangent=side(out)
    mast=_unit(math.radians(b.TAIL_AZ[1]))*b.TAIL_RZ[0]+out*2.27
    normal=out*cos(.092)+UP*sin(.092)
    face=mast+out*.36+UP*(Z+.93)+normal*.699
    lo=np.zeros_like(k)
    hi=np.maximum(0.,np.minimum(life,1.-birth))
    dv=vel-term
    offset=(initial-face)@normal
    drift=term@normal
    slip=dv@normal
    for _ in range(10):
        t=.5*(lo+hi)
        approaching=offset+t*drift+slip*(-np.expm1(-k*t)/k)>0.
        lo=np.where(approaching,t,lo)
        hi=np.where(approaching,hi,t)
    loc=initial+term*hi[:,None]+dv*(-np.expm1(-k*hi)/k)[:,None]
    hood=(np.abs((loc-face)@tangent)<.49)&(np.abs(loc[:,2]-face[2])<.58)
    hit=(np.abs((loc-face)@normal)<.005)&hood
    life[hit]=hi[hit]+.008
    # Detach several smaller flecks at the larger impacts.
    idx=np.repeat(np.flatnonzero(hit),np.where(r[hit]>.004,5,2))
    n=len(idx)
    start=birth[idx]+hi[idx]
    punch=-(term[idx]+dv[idx]*np.exp(-k[idx]*hi[idx])[:,None])@normal
    U=rng.uniform
    angle=U(0,tau,n)
    s=np.maximum(1.2,punch*U(.22,.67,n))
    v=(tangent*(s*np.cos(angle))[:,None]+UP*(s*np.sin(angle)+1.04)[:,None]
       +normal*U(.61,3.75,(n,1)))
    p=loc[idx]+normal*.012
    drag=U(3.,9.,n)
    ambient=np.array(b.WIND)*.52+out*U(1.,6.,(n,1))-UP*(G/drag[:,None])
    print('SPRAY mast',hit.sum(),'strikes',n,'secondary arcs')
    arcs=p,v-ambient,ambient,start,drag,U(.061,.167,n),U(.0008,.0028,n)+r[idx]*.34,U(1.,3.55,n)
    return arcs,face,normal,tangent

def disintegration(primary,wakes,rng):
    """Spray ligaments split in clumps. Each parcel retains most of the
    donor velocity, with a size distribution down to subpixel mist.
    Fast air off the liner reverses only the lighter droplets at first.
    """
    result=[]
    U,N=rng.uniform,rng.normal
    for i,j in enumerate(primary+wakes):
        at_foot=i>=len(primary)
        n=MAIN_TRACKS.get(i,PLUME_GRAIN if not at_foot else 2380)
        # A succession of families with a shared launch direction and a
        # range of masses. A few unbound beads form the sparse envelope.
        n0=(n+FRINGE_SPLITS-1)//FRINGE_SPLITS
        def spread(x): return np.repeat(x,FRINGE_SPLITS,axis=0)[:n]
        birth=spread(U(j.start+.005,T_MAX,n0))+N(0,.0017,n)
        birth=np.maximum(j.start+.005,birth)
        q=smooth((birth-j.start)/j.rise)
        fade=.32+.68*q
        v0=j.speed*fade*spread(U(.77,1.10,n0))*U(.89,1.06,n)
        scatter=U(.005,.019,n)
        z=spread(N(0.,.039,n0))+scatter*N(0,1,n)+.022
        u=spread(N(0.,.059,n0))+scatter*N(0,1,n)
        # Short coherent packets buckle before they shear off. Common
        # perturbations down the length of the spray keep it from reading
        # as an even cone of independent, fountain-like particles.
        knots=np.linspace(0.,1.,58)
        z+=np.interp(birth,knots,N(0.,.028,len(knots)))
        u+=np.interp(birth,knots,N(0.,.036,len(knots)))
        if at_foot:
            u*=2.1
            z=z*1.55+.077
        if i in LATE:
            f=.25+.75*smooth((birth-.157)/.108)
            u*=f
            z*=f
        if i in SPLIT_FANS:
            # Two lobes shear apart around a thinning gap.
            u+=np.sign(u)*.045*q
        if i in NECKS:
            # Coherent turbulent parcels shed a fringe of fine drops.
            # Time at the orifice, not the current frame, determines how
            # much of each side lets go. Pulses propagate along the spray.
            pulse=np.interp(birth,np.linspace(0.,1.,16),N(0.,.036,16))
            u+=np.sign(u)*pulse
            z+=(.27+u*3.)*pulse
            flank=spread(U(0.,1.,n0))<.23
            u[flank]*=1.69
            z[flank]*=1.85
        across=side(j.d)
        initial=j.pos+across*N(0,.016,(n,1))+UP*N(0,.014,(n,1))
        vel=v0[:,None]*(j.d+across*(u+j.drift)[:,None]+UP*(j.pitch+z)[:,None])
        size=U(0.,1.,n)
        # Most drops are unresolved. The few large fragments stay close
        # to the axis, where neighbouring beads coalesce into broken streaks.
        r=(.00108+.00672*size**2.91)*(1.19-1.72*np.clip(abs(z),0,.24))
        stretch=U(1.17,5.18,n)
        torn=U(0.,1.,n)<.066
        stretch[torn]*=1.77
        r[torn]*=.77
        k=U(1.3,3.85,n)*(1.-.49*size)
        life=U(.074,.203,n)*(.87+.25*size)
        if i in NECKS:
            # Drops span sub-pixel mist to ~24 mm aerated slugs. A few
            # heavy ones punch through the shear layer before dispersing.
            heavy=spread(U(0.,1.,n0))<.16
            r[heavy]*=1.36
            stretch[heavy]*=.73
            k[heavy]*=.72
            life[heavy]*=1.31
            r[flank]*=.76
            k[flank]*=1.34
            if i==4: life*=1.16
        # Counterflow under the white edge. The heavier beads penetrate
        # farther. The feed beside the north foot stops at the pressure box.
        air=np.array(b.WIND)*.46-j.d*fade[:,None]*(U(9.,18.,(n,1)) if not at_foot else -13.)
        if i==28: life=np.minimum(life,.748/v0)
        term=air-UP*(G/k[:,None])
        if i==4:
            contact=mast_strike(initial,vel,term,k,birth,life,r,
                                np.random.default_rng(SEED+17))
            result.append(contact[0])
        result.append((initial,vel-term,term,birth,k,life,r,stretch))
    return result,contact

def shear_particles(rng):
    """Short secondary spray where fan and wall jet meet. Faster, finer
    spray at the top stays airborne longer. Clumps come off together.
    """
    result=[]
    U,N=rng.uniform,rng.normal
    n=SHEAR_BATCHES*SHEAR_FAMILY
    def repeat(a): return np.repeat(a,SHEAR_FAMILY)
    for x,y,start,width,gain in SHEAR_ZONES:
        d=_unit(atan2(y,x))
        across=side(d)
        times=np.linspace(start,T_MAX,16)
        roll=N(0.,1.,len(times))
        t=U(start,T_MAX,SHEAR_BATCHES)
        birth=np.clip(repeat(t)+N(0.,.004,n),start,T_MAX)
        eddy=np.interp(birth,times,roll)
        # The first and last points diverge the most in the radial flow.
        along=repeat(U(-.5,.5,SHEAR_BATCHES))*width+N(0.,.038,n)
        initial=np.array((x,y,Z+.58))+along[:,None]*across
        initial+=N(0.,.072,(n,3))
        initial[:,2]+=repeat(U(-.27,.33,SHEAR_BATCHES))+.051*eddy
        mass=U(0.,1.,n)**2.26
        gain_t=.45+.55*smooth((birth-start)/.232)
        fwd=repeat(U(6.,16.,SHEAR_BATCHES))+N(0.,1.32,n)+2.*eddy
        out=repeat(N(0.,2.51,SHEAR_BATCHES))+N(0.,.67,n)+along*3.
        lift=repeat(N(4.43,2.,SHEAR_BATCHES))+N(0.,.86,n)+1.38*eddy
        vel=(d*fwd[:,None]+across*out[:,None]+UP*lift[:,None]*gain)*gain_t[:,None]
        k=U(3.64,8.51,n)*(1.-.57*mass)
        r=(.00103+.00457*mass)*U(.79,1.14,n)
        stretch=U(1.21,4.78,n)
        # Air follows the upward roll at separation and spreads out.
        air=np.array(b.WIND)+d*U(16.,27.,(n,1))+UP*(gain*(2.+eddy[:,None]))
        term=air-UP*(G/k[:,None])
        life=U(.093,.217,n)*(.93-.25*mass)
        result.append((initial,vel-term,term,birth,k,life,r,stretch))
    return result

def build(col):
    import region_spray_return as back
    rng=np.random.default_rng(SEED)
    primary,tufts=heads(rng)
    liner=rim(rng)
    wakes=lee(rng)+kickback(rng)
    flows=primary+tufts+liner+wakes
    material=water_material()
    ligaments(col,flows,material,rng)
    film=back.film()
    back.sheet(col,film,np.random.default_rng(SEED+103))
    slit_rng=np.random.default_rng(SEED+SLITS)
    slots=curtain(slit_rng)
    ligaments(col,slots,material,slit_rng,slots=True)
    swarm=Swarm()
    jet_particles(swarm,primary,rng)
    impact_particles(swarm,rng)
    landings=crown_particles(swarm,rng)
    back.contacts(col,film,landings,np.random.default_rng(SEED+227))
    free_clusters(swarm,rng)
    dense,contact=disintegration(primary,wakes,rng)
    back.cabinet(col,film,*contact,np.random.default_rng(SEED+374))
    dense.extend(shear_particles(rng))
    dense.extend(well_particles(slots,slit_rng))
    dense.extend(back.off_crest(np.random.default_rng(SEED+185)))
    sw=swarm.geometry(col,dense)
    print('SPRAY liquid', len(flows),'streams,',len(slots),'slits and',len(sw.data.vertices),'ballistic paths')
    return sw
