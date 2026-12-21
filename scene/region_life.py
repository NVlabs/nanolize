"""North Spur • LIFE. Wind in m/s, dimensions in metres.

All integration is done during construction. At render time Scene Time, keyed
wind travel, and the initial conditions on each point completely specify the
field. No handlers or prior frames. The broad fields share one trajectory network. Local parcels have a
separate tumbling/settling model. All snow is lit by the scene.

For density use FAR through FINES, then the individual calls in squall().
For powder height and clearance see plume_sources(), leeward(), lee_sheets(),
rebounds() and streamers(). For falloff around the fitting see wet_rime().
For porch opacity adjust cabinet_lee(). Releases are indexed as B.DRIP_TIPS.
The libraries are intentionally unlinked. Only the resulting instances enter
the LIFE collection, following the kit's collection instancing pattern.
"""
import math
from math import sin, cos, pi, exp, sqrt, atan2
import random
import bpy
from mathutils import Vector
import base as B

# Field counts, separate random streams, and event frames at 24 fps.
SNOW_SEED, SHAPE_SEED, DRIFT_SEED, WATER_SEED = 17894, 14213, 91073, 17241
FAR, MIDDLE, NEAR, LAMP_MOTES = 22400, 9700, 2130, 435
PORCH, PORCH_NEAR, BLOW_BY, FINES = 1230, 315, 725, 618
VARIANTS, RAKES, HOLES = 18, 15, 8
CLUMP_FORMS, CLOSE_RIDGE, CLOSE_PORCH, CLOSE_LIGHT = 19, 725, 285, 162
GROUND, CORNICE, TAILS = 10, 6, 4
CURLS, REVERSE = 19, 8
BURSTS=(-4,12,19,28,39,51,65,71,76,94,102)
CORNICE_OFFSET=(-3,4,2,3,-1,-5)
GROUND_GRAINS, HIGH_GRAINS, SHED_GRAINS = 154,126,156
COUNTER_GRAINS, CURL_GRAINS, BURST_GRAINS = 36,43,91
CLUSTERS, DIRTY = 54, 12
FLUE_PULSES=(-18,7,30,51,74,99)
DIESEL_PULSES=(-12,4,23,44,62,80,104)
# Source indices follow the apron + fence list in plume_sources().
ROLL_FROM=(0,10,4,1,10,5,0,2,13,10,4,1,5,10,0,13,1,4,5)
ROLL_AT=(-17,-9,1,8,16,20,33,43,45,51,58,63,67,72,77,87,92,96,102)
SHED_FROM=(0,3,4,2,5,0,4,1,2,3,0,5)
SHED_AT=(-12,6,16,20,32,48,55,66,72,80,95,106)
STEP_AT=(-14,1,12,20,34,47,58,69,76,91,99,113)
# Release frames by icicle, strongest melt on either side of the sodium hood.
DROPS=((2,37,67,95),(11,29,54,76,99,116),(-5,18,41,58,82,103),
       (8,48,89,113),(20,71,109),(4,52,94),(30,62,101))
TWINS={(0,1),(0,2),(1,0),(1,2),(1,4),(2,1),(2,3),(2,4),(3,1),(5,1)}
FILAMENTS=TWINS|{(1,1),(1,3),(1,5),(2,2),(3,2)}

FPS = B.FPS
_, WY, WZ = B.WIND
ROOF = B.ROOF_TOP + B.ROOF_SNOW
TAU = 2*pi

def gust(f):
    return sum(a*exp(-((f-g)/w)**2) for a,g,w in zip((.79,1,.69),B.GUSTS,(10.,8.,6.)))

def speed(f):
    return .84 + .71*gust(f) + .064*sin(f*.151+.24) + .06*sin(f*.32)

def new_mesh(coll, tag, verts, faces=(), mat=None):
    name='LIFE_'+tag
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    if mat: me.materials.append(mat)
    ob=bpy.data.objects.new(name,me)
    coll.objects.link(ob)
    # A cloud of grains is optically thin. Don't let stochastic transparency
    # from each tiny profile pepper the practicals' shadow or bounce rays.
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False
    if not tag.startswith(('thaw_', 'spritz_', 'neck_')):
        ob.visible_glossy=False
        ob.visible_transmission=False
    return ob

def attr(me,key,values,kind='FLOAT'):
    a=me.attributes.new(key,kind,'POINT')
    if kind=='FLOAT_VECTOR':
        a.data.foreach_set('vector',[q for v in values for q in v])
    else: a.data.foreach_set('value',values)

def key(obj,prop,val,f):
    setattr(obj,prop,val)
    obj.keyframe_insert(data_path=prop,frame=f)

def linear(ob):
    if ob.animation_data:
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'

class Graph:
    def __init__(self,tree):
        self.tree=tree
        self.nodes=tree.nodes
        self.links=tree.links
        self.depth={}
        self.rows={}
    def wire(self,val,dest):
        if isinstance(val,bpy.types.NodeSocket): self.links.new(val,dest)
        else: dest.default_value=val
    def node(self,kind,*args,**settings):
        n=self.nodes.new(kind)
        for k,v in settings.items(): setattr(n,k,v)
        level=max([self.depth.get(s.node.name,0)+1 for s in args if isinstance(s,bpy.types.NodeSocket)] or [0])
        self.depth[n.name]=level
        n.location=(205*level,-self.rows.get(level,0))
        self.rows[level]=self.rows.get(level,0)+155
        for i,v in enumerate(args):
            if v is not None: self.wire(v,n.inputs[i])
        return n
    def m(self,op,*args,clamp=False):
        return self.node('ShaderNodeMath',*args,operation=op,use_clamp=clamp).outputs[0]
    def add(self,a,b): return self.m('ADD',a,b)
    def sub(self,a,b): return self.m('SUBTRACT',a,b)
    def mul(self,*factors):
        v=factors[0]
        for b in factors[1:]: v=self.m('MULTIPLY',v,b)
        return v
    def vec(self,op,*args):
        return self.node('ShaderNodeVectorMath',*args,operation=op).outputs[0]
    def split(self,v):
        return tuple(self.node('ShaderNodeSeparateXYZ',v).outputs)
    def xyz(self,x,y,z): return self.node('ShaderNodeCombineXYZ',x,y,z).outputs[0]
    def ramp(self,x,a,b):
        return self.m('MULTIPLY',self.sub(x,a),1/(b-a),clamp=True)
    def value(self,label,keys):
        sock=self.node('ShaderNodeValue',label=label).outputs[0]
        for f,v in keys: key(sock,'default_value',v,f)
        return sock
    def get(self,name):
        n=self.node('GeometryNodeInputNamedAttribute',name,data_type='FLOAT_VECTOR')
        return self.split(n.outputs[0])

def shader(name):
    mat=bpy.data.materials.new('LIFE_'+name)
    mat.use_nodes=True
    g=Graph(mat.node_tree)
    g.nodes.clear()
    return mat,g

def veil(g,alpha,rgb,back=.36):
    """Two-sided diffuse scattering for the sky and backlit particles."""
    c=(*rgb,1.)
    diffuse=g.node('ShaderNodeBsdfDiffuse',c,.51).outputs[0]
    through=c
    if hasattr(g,'packed'):
        # Cold wind-packed ice has a dense core. Shorter wavelengths pass
        # through it more readily. The near-surface return stays neutral.
        ice=g.node('ShaderNodeMixRGB',g.packed,c,(.261,.594,.85,1.)).outputs[0]
        through=ice
        # The loose upper faces of dry grains gather more of the sky.
        # Keep the same two scattering closures even on large flakes.
        normal=g.node('ShaderNodeNewGeometry').outputs['Normal']
        tilt=g.vec('MULTIPLY',g.xyz(0.,-.58,.69),g.packed)
        slope=g.vec('NORMALIZE',g.vec('ADD',normal,tilt))
        g.wire(slope,diffuse.node.inputs['Normal'])
    trans=g.node('ShaderNodeBsdfTranslucent',through).outputs[0]
    lit=g.node('ShaderNodeMixShader',back,diffuse,trans).outputs[0]
    clear=g.node('ShaderNodeBsdfTransparent').outputs[0]
    g.node('ShaderNodeOutputMaterial',g.node('ShaderNodeMixShader',alpha,clear,lit).outputs[0])

def wet_rime(g,back):
    # The thaw region under the heated fitting is full of translucent,
    # partially melted flakes. Windblown dry powder outside is more opaque.
    pos=g.node('ShaderNodeNewGeometry').outputs['Position']
    distance=g.node('ShaderNodeVectorMath',pos,B.LAMP,operation='DISTANCE').outputs['Value']
    dry=g.mul(.342,back)
    wet=g.ramp(distance,2.07,1.18)
    # Beyond the building use the diffuse/transmission ratio of open snow.
    outer=g.ramp(distance,4.41,6.9)
    g.packed=g.sub(1.,g.add(outer,wet))
    return g.add(dry,g.mul(g.add(outer,wet),back,.658))

def rime_shader():
    mat,g=shader('windpacked_ice')
    coverage=g.node('ShaderNodeAttribute',attribute_name='sweep').outputs['Fac']
    rand=g.node('ShaderNodeObjectInfo').outputs['Random']
    scatter=g.add(.28,g.mul(.49,rand))
    veil(g,g.mul(coverage,g.add(.58,g.mul(rand,1.29))),B.SNOW_RGB,wet_rime(g,scatter))
    return mat

# ---------------------------------------------------------------- Snow

def profiles():
    """Curved shutter traces. Their interrupted bright ridges are the denser
    clump tumbling through the exposure. No object faces a particular camera."""
    lib=bpy.data.collections.new('LIFE_ice_profiles')
    rng=random.Random(SHAPE_SEED)
    u=rng.uniform
    mat=rime_shader()
    for k in range(VARIANTS):
        vs,fs,cov=[],[],[]
        nx=16 if k%4 else 23
        bow,rag,phi=u(-.22,.22),u(.06,.25),u(-pi,pi)
        hot=u(.23,.82)
        thick=u(.84,1.17)
        axis=u(-.42,.42)
        lean=u(-.26,.26)
        for i in range(nx+1):
            t=i/nx
            pulse=exp(-((t-hot)/.17)**2)
            flicker=.5+.5*cos(15*t+phi)
            halo=(.062+.56*sin(pi*t)**.41)*u(1-rag,1+rag)
            w=halo*(.87+.19*flicker+.15*pulse)
            bias=bow*(1-4*(t-.5)**2)+.073*sin(9*t+phi)
            crease=.34*sin(7*t+phi)
            for j in range(9):
                q=j*.25-1.
                z=bias+q*w*thick*u(.91,1.09)
                y=.077*(q*q-1.)+q*axis*w+.029*sin(t*8+phi)
                vs.append((t-.5+.088*lean*q,y,z))
                # A brief glint along a ridge. Only half of each arm is
                # optically dense, and its transverse position varies.
                peak=exp(-((q-crease)/.288)**2)
                a=(1-q*q)**1.46*(.31+.36*flicker+.42*pulse+.6*peak)
                cov.append(a*sin(t*pi)**.57*u(.87,1.15))
                if i and j:
                    n=len(vs)-1
                    fs.append((n-10,n-1,n,n-9))
        ob=new_mesh(lib,'trace_%02d'%k,vs,fs,mat)
        attr(ob.data,'sweep',cov)
        for p in ob.data.polygons: p.use_smooth=True
    return lib


def aggregates():
    """Open aggregates of rimed crystals rolling together through a short
    exposure. The small satellites cross the main trail at different angles.
    Use only at near distances where the individual fringes resolve."""
    lib=bpy.data.collections.new('LIFE_aggregates')
    rng=random.Random(SHAPE_SEED+325)
    u=rng.uniform
    mat,g=shader('rimed_clusters')
    coverage=g.node('ShaderNodeAttribute',attribute_name='sweep').outputs['Fac']
    obj_rand=g.node('ShaderNodeObjectInfo').outputs['Random']
    veil(g,g.mul(coverage,g.add(.54,g.mul(.87,obj_rand))),(.805,.834,.85),
         wet_rime(g,g.add(.227,g.mul(.512,obj_rand))))
    for k in range(CLUMP_FORMS):
        vs,fs,dens=[],[],[]
        phase=u(0,TAU)
        bend=u(-.22,.22)
        active=u(.31,.71)
        n=rng.randint(4,8)
        for j in range(n):
            lead=j==0
            jag=u(.04,.23)
            nx,ny=(24,6) if lead else (14,4)
            r=u(.31,.59) if lead else u(.071,.21)
            z0=u(-.047,.047) if lead else u(-.39,.39)
            y0=0. if lead else u(-.33,.33)
            angle=phase+j*TAU/n
            extent=1. if lead else u(.31,.89)
            where=0. if lead else u(-.19,.19)
            tip=u(.081,.23)
            rise=u(.37,.73) if lead else u(.48,1.06)
            scatter=u(.14,.49)
            for l in range(nx+1):
                t=l/nx
                x=(t-.5)*extent+where
                rotate=angle+2.1*x
                lobes=.65+.28*sin((x+.5)*10+angle)+.12*cos(25*x+phase)
                core=exp(-((t-active)/tip)**2)
                width=r*(.12+.89*lobes)*(.49+.71*core)*u(1-jag,1+jag)
                width*=.25+.75*sin(pi*t)**.27
                z=bend*sin(pi*(x+.5))+z0*cos(rotate)+y0*sin(rotate)
                y=z0*sin(rotate)-y0*cos(rotate)
                for h in range(ny+1):
                    q=h*2/ny-1.
                    kink=.15*r*sin(14*x+angle)*q
                    dz=width*q*u(.87,1.14)
                    vs.append((x+u(-.015,.015)*abs(q),y+.25*dz*sin(rotate)+kink,z+dz))
                    across=(1-q*q)**(1.3 if lead else .87)
                    behind=sin(pi*t)**.46
                    flicker=.5+.5*sin(17*x+rotate)
                    keel=exp(-((q+.52*sin(x*7+angle))/.355)**2)
                    dens.append(across*behind*rise*(.24+.38*flicker+scatter*lobes+
                                                   .62*keel+.49*core)*u(.75,1.22))
                    if h and l:
                        a=len(vs)-1
                        fs.append((a-ny-2,a-1,a,a-ny-1))
        ob=new_mesh(lib,'aggregate_%02d'%k,vs,fs,mat)
        attr(ob.data,'sweep',dens)
        for poly in ob.data.polygons: poly.use_smooth=True
    return lib


def clearance(g,x,y,z,wall_distance):
    """Deflect field away from the lee wall, leave the close inspection cone
    entirely empty, and suppress points inside the hut, cab and plant island.
    Positions on silhouettes are left to surface occlusion by the real set."""
    m,A,S,M=g.m,g.add,g.sub,g.mul
    def bigger(*args):
        value=args[0]
        for b in args[1:]: value=m('MAXIMUM',value,b)
        return value
    def axis(u,center,halfsize):
        return S(m('ABSOLUTE',S(u,center)),halfsize)
    side=g.ramp(axis(x,sum(B.HUT_X)/2,(B.HUT_X[1]-B.HUT_X[0])/2+B.OVERHANG),.02,.45)
    high=g.ramp(z,ROOF-.035,ROOF+.146)
    front=g.ramp(y,B.FRONT-wall_distance,B.FRONT-2.35*wall_distance)
    back=g.ramp(y,B.HUT_Y[1]+B.OVERHANG,B.HUT_Y[1]+1.4)
    shell=bigger(side,high,front,back)
    px,_,pz=B.PANE_TARGET
    pane=bigger(g.ramp(m('ABSOLUTE',S(x,px)),.61,.95),g.ramp(y,-1.,-1.28),
                g.ramp(m('ABSOLUTE',S(z,pz)),.44,.72))
    cy,sy=cos(B.TRUCK_YAW),sin(B.TRUCK_YAW)
    dx,dy=S(x,B.TRUCK[0]),S(y,B.TRUCK[1])
    u,v=A(M(cy,dx),M(sy,dy)),S(M(cy,dy),M(sy,dx))
    cab=bigger(axis(u,.11,1.08),axis(v,0.,.85),axis(z,1.58,.359))
    body=bigger(axis(u,0.,B.TRUCK_SIZE[0]*.47),axis(v,0.,.92),axis(z,.92,.386))
    tank_y,tank_z=S(y,B.TANK[1]),S(z,B.TANK[2])
    tank=bigger(axis(x,B.TANK[0],.475*B.TANK_SIZE[0]),
                S(m('SQRT',A(M(tank_y,tank_y),M(tank_z,tank_z))),.46*B.TANK_SIZE[1]))
    engine=bigger(*(axis(a,c,b*.456) for a,c,b in zip((x,y,z),B.GENSET,B.GEN_SIZE)))
    vehicle=m('MINIMUM',m('MINIMUM',cab,body),m('MINIMUM',tank,engine))
    return M(shell,pane,g.ramp(vehicle,-.05,.04))

def field_graph(lib):
    tree=bpy.data.node_groups.new('LIFE_drifting_snow','GeometryNodeTree')
    for d in ('INPUT','OUTPUT'):
        tree.interface.new_socket('Geometry',in_out=d,socket_type='NodeSocketGeometry')
    g=Graph(tree)
    m,A,S,M=g.m,g.add,g.sub,g.mul
    src=g.node('NodeGroupInput').outputs[0]
    px,py,pz=g.get('origin')
    vx,fall,amp=g.get('wind')
    phase,omega,roll=g.get('curl')
    left,span,top=g.get('lane')
    w,sweep,dy=g.get('grain')
    zmin,yaw,y_flutter=g.get('offset')
    f=g.node('GeometryNodeInputSceneTime').outputs['Frame']
    t=M(S(f,60.),1/FPS)
    travel={60:0.}
    for i in range(61,125): travel[i]=travel[i-1]+speed(i-.5)/FPS
    for i in range(59,-5,-1): travel[i]=travel[i+1]-speed(i+.5)/FPS
    wind=g.value('Integrated gusts / seconds',sorted(travel.items()))
    gain=g.value('Gust speed',[(i,speed(i)) for i in sorted(travel)])
    theta=A(phase,M(omega,t))
    sn,cs=m('SINE',theta),m('COSINE',theta)
    theta2=A(M(1.73,theta),phase)
    sn2,cs2=m('SINE',theta2),m('COSINE',theta2)
    run=M(vx,wind)
    dx=A(run,M(amp,A(M(sn,.68),M(.19,sn2))))
    # Lane ends are tapered into the surrounding field. Z re-entry at the
    # top is tapered too. Depth is shear in the moving wind frame.
    x0=m('FLOORED_MODULO',A(px,dx),span)
    x=A(left,x0)
    y=A(py,A(M(dy,S(x0,M(.5,span))),M(y_flutter,sn2)))
    dz=A(S(M(WZ,run),M(fall,t)),M(amp,A(cs,M(.28,cs2))))
    h=m('FLOORED_MODULO',A(pz,dz),top)
    z=A(zmin,h)
    pos=g.xyz(x,y,z)
    v=A(M(vx,gain),M(amp,omega,A(M(.68,cs),M(.329,cs2))))
    sink=A(S(fall,M(WZ,vx,gain)),M(amp,omega,A(sn,M(.484,sn2))))
    pitch=m('ARCTAN2',sink,v)
    bank=A(roll,A(M(theta,.79),M(.43,sn2)))
    orient=g.xyz(bank,pitch,A(yaw,M(.118,cs2)))
    edge=g.ramp(m('MINIMUM',x0,S(span,x0)),0,.4)
    vertical=g.ramp(m('MINIMUM',h,S(top,h)),0,.32)
    fade=M(edge,vertical)
    for sid,lo,hi in [('S1',1.55,3.15),('S2',1.17,2.14)]:
        paths=B.CAM_PATHS[sid]
        mid=tuple((a+b)/2 for a,b in zip(paths[0][0],paths[1][0]))
        distance=g.node('ShaderNodeVectorMath',pos,mid,operation='DISTANCE').outputs['Value']
        fade=M(fade,g.ramp(distance,lo,hi))
    fade=M(fade,clearance(g,x,y,z,.38))
    speed2=m('SQRT',A(M(v,v),M(sink,sink)))
    length=A(M(w,.9),M(sweep,speed2))
    # Advect raked pockets of fine and coarse snow through the more
    # exposed layers. Sheltered lanes are already broken up by the jamb.
    sx=S(x,M(3.59,wind))
    sz=A(z,A(M(1.18,t),M(.31,sx)))
    curl=g.node('ShaderNodeTexNoise',g.xyz(M(.117,sx),M(.056,y),M(.35,sz)))
    curl.inputs['Scale'].default_value=1.
    curl.inputs['Detail'].default_value=1.45
    band=S(g.ramp(curl.outputs['Fac'],.286,.698),.5)
    width=M(w,A(1.,M(.233,cs2)),A(1.,M(band,.91,g.ramp(span,9.1,15.))))
    scale=g.xyz(M(fade,length),M(fade,width),M(fade,width))
    setpos=g.node('GeometryNodeSetPosition',src,None,pos)
    srcs=g.node('GeometryNodeCollectionInfo',lib)
    srcs.inputs['Separate Children'].default_value=True
    srcs.inputs['Reset Children'].default_value=True
    inst=g.node('GeometryNodeInstanceOnPoints',setpos.outputs[0],m('GREATER_THAN',fade,.013),srcs.outputs[0],True)
    g.wire(orient,inst.inputs['Rotation'])
    g.wire(scale,inst.inputs['Scale'])
    # Fixed index for the life of each point.
    g.wire(g.node('GeometryNodeInputIndex').outputs[0],inst.inputs['Instance Index'])
    out=g.node('NodeGroupOutput',inst.outputs[0])
    out.location.x=inst.location.x+240
    linear(tree)
    return tree

def flake_depth(soft):
    """Two extremes of the distribution of sizes. The large foreground
    feathered shapes spread the energy of nearby clumps over a wider area.
    Fine grains catch the light at the back of the gust."""
    name='soft_blown_clumps' if soft else 'fine_dust'
    lib=bpy.data.collections.new('LIFE_'+name)
    mat,g=shader(name)
    obj=g.node('ShaderNodeObjectInfo').outputs['Random']
    a=g.node('ShaderNodeAttribute',attribute_name='sweep').outputs['Fac']
    back=g.add(.36,g.mul(obj,.24))
    veil(g,g.mul(a,g.add(.52,g.mul(obj,.81))),(.802,.84,.85),wet_rime(g,back))
    rng=random.Random(SHAPE_SEED+(154 if soft else 35))
    u=rng.uniform
    for i in range(9):
        phase=u(-pi,pi)
        warp=u(-.17,.17)
        center=u(.34,.66)
        weight=u(.19,.41) if soft else u(.29,.54)
        def profile(t,q):
            arch=.86+.17*cos(phase+6*t)
            rhythm=exp(-((t-center)/.21)**2)
            if soft:
                opacity=exp(-3.4*q*q)*(sin(pi*t)**1.21)*(.79+.41*rhythm)
            else:
                opacity=(1.-q*q)**.7*sin(pi*t)**.64*(.71+.55*rhythm)
            co=((t-.5)*1.46,.127*q*q+.07*sin(4*t+phase),
                q*arch*(.82 if soft else .62)+warp*sin(t*6+phase))
            return co,weight*opacity
        fs,vs,alpha=sheet_grid(16,10,profile) if soft else sheet_grid(5,4,profile)
        ob=new_mesh(lib,name+'_%02d'%i,vs,fs,mat)
        attr(ob.data,'sweep',alpha)
        for poly in ob.data.polygons: poly.use_smooth=True
    return lib


def squall(coll,lib):
    rng=random.Random(SNOW_SEED)
    u=rng.uniform
    graph=field_graph(lib)
    near=graph.copy()
    near.name='LIFE_tumbling_clusters'
    next(n for n in near.nodes if n.type=='COLLECTION_INFO').inputs['Collection'].default_value=aggregates()
    def alternate(source,name):
        nodes=graph.copy()
        nodes.name='LIFE_'+name
        next(n for n in nodes.nodes if n.type=='COLLECTION_INFO').inputs['Collection'].default_value=source
        return nodes
    soft=alternate(flake_depth(True),'foreground')
    dust=alternate(flake_depth(False),'suspended_dust')
    s1,s2=(tuple((a+b)/2 for a,b in zip(*[p[0] for p in B.CAM_PATHS[s]])) for s in ('S1','S2'))
    def sheet(tag,n,xc,xspan,yl,yh,z0,zt,vel,depth,width,sweep,banded=False,cluster=False,layer=None):
        vs=[]
        attrs={a:[] for a in ('wind','curl','lane','grain','offset')}
        rakes=[(u(0,1),u(.05,.93),u(-.72,.49),u(.018,.079),u(.69,1.25),u(.17,.89)) for i in range(RAKES)]
        gaps=[(u(.15,.86),u(.22,.89),u(.036,.12),u(.04,.18)) for i in range(HOLES)]
        flutter=0
        while len(vs)<n:
            a,b=rng.random(),rng.random()
            gain=1.
            terminal=u(.31,1.11)
            if banded and rng.random()<.41:
                x0,z1,angle,sd,gain,terminal=rng.choice(rakes)
                a=(rng.gauss(x0,.129))%1.
                b=(z1+angle*(a-x0)+rng.gauss(0,sd))%1.
                terminal*=u(.75,1.27)
            if banded and any(((a-xh)/sx)**2+((b-zh)/sz)**2<1 for xh,zh,sx,sz in gaps):
                if rng.random()<.79: continue
            vs.append((xspan*a,u(yl,yh),b*(zt-z0)))
            fast=vel*gain*u(.58,1.24)
            amp=u(.027,.235)
            wave=u(2.3,6.7)
            if rng.random()<.069:
                flutter+=1
                amp*=1.38
                wave*=1.49
                fast*=.52
            if cluster:
                amp*=1.49
                wave*=1.22
                terminal*=1.17
            tilt=u(-.31,.295)
            grain=width*(.57+1.43*rng.random()**1.97)
            lag=u(.36,1.42)*sweep
            if rng.random()<.26: lag*=.175
            attrs['wind'].append((fast,terminal,amp))
            attrs['curl'].append((u(0,TAU),wave,u(-pi,pi)))
            attrs['lane'].append((xc-.5*xspan,xspan,zt-z0))
            attrs['grain'].append((grain,lag,depth*u(.71,1.12)))
            attrs['offset'].append((z0,math.atan(depth)+tilt,amp*.49))
        ob=new_mesh(coll,tag,[(x+xc-.5*xspan,y,z+z0) for x,y,z in vs])
        ob['fluttering_grains']=flutter
        ob['density_bands']=RAKES if banded else 0
        ob['curtain_gaps']=HOLES if banded else 0
        attr(ob.data,'origin',vs,'FLOAT_VECTOR')
        for k,data in attrs.items(): attr(ob.data,k,data,'FLOAT_VECTOR')
        ob.modifiers.new('LIFE_entrainment','NODES').node_group=layer or (near if cluster else graph)
    sheet('summit_curtains',FAR,-6.,53.,4.1,15.37,0.,18.9,4.34,WY,.0104,.0122,True)
    sheet('crosswind',MIDDLE,.64,30.,-8.99,.49,-.14,12.84,3.65,WY,.0098,.014,True)
    sheet('cutting_across_gate',NEAR,s1[0]-1.5,16.,s1[1]+2.1,s1[1]+7.25,-.6,7.25,3.84,WY,.0076,.0138,True)
    sheet('porch',PORCH,-.12,9.,-3.3,-.88,.02,4.85,2.37,WY*.61,.0069,.014,True)
    sheet('passing_close',PORCH_NEAR,s2[0]+.3,6.,s2[1]+1.29,s2[1]+2.51,.1,3.25,2.68,WY*.46,.0051,.0132)
    sheet('sodium_motes',LAMP_MOTES,B.LAMP[0],3.34,-1.36,-.57,.06,3.17,1.39,WY*.36,.0089,.0154)


    sheet('gate_aggregates',CLOSE_RIDGE,s1[0]-1.56,12.,s1[1]+2.16,s1[1]+6.48,
          -.52,6.48,2.72,WY,.0154,.022,True,True)
    sheet('porch_aggregates',CLOSE_PORCH,s2[0]+.57,6.49,s2[1]+1.67,s2[1]+3.42,
          .05,3.78,1.97,WY*.61,.0119,.019,True,True)
    sheet('amber_aggregates',CLOSE_LIGHT,B.LAMP[0],3.57,-1.38,-.59,
          .04,3.28,1.14,WY*.51,.0128,.014,False,True)

    sheet('sheltered_drift',BLOW_BY,B.DOOR_CENTER+.64,7.96,-3.83,-1.61,-.06,
          3.86,2.53,WY*.46,.0078,.015,True)
    sheet('fine_crystals',FINES,B.DOOR_CENTER-.09,3.16,-1.3,-.53,1.18,
          B.EAVE[2]+.17,1.48,WY*.4,.00394,.0151,True)

    # A light fraction carried up from the step. A shorter shutter trace
    # than the wind-driven aggregates, since the grains are still accelerating.
    sheet('shovel_fines',332,-2.28,2.86,-1.74,-.49,-.11,2.23,
          1.39,WY*.56,.0048,.0074,True)
    sheet('tray_fines',395,2.07,3.76,-1.95,-.66,-.04,1.92,
          1.95,WY*.47,.0056,.0081,True)
    sheet('loose_frost',278,-.95,4.05,-2.42,-1.18,.02,3.45,
          1.68,WY*.51,.00364,.0065,True)
    sheet('grille_flurry',747,-3.82,7.74,-7.89,-5.03,-.12,2.58,
          3.07,WY*.68,.0087,.0086,True)

    # Fine continuous fall close to the wall, filaments blown into gaps
    # in the crosswinds, and large soft flakes well short of either lens.
    sheet('wall_curtain',5174,-.13,7.884,-1.59,-.667,-.041,3.28,
          1.62,WY*.48,.00269,.0036,True,layer=dust)
    sheet('soft_near_gate',256,s1[0]-.94,9.55,s1[1]+2.52,s1[1]+4.36,
          -.36,5.14,3.23,WY*.66,.038,.0231,True,True,soft)
    sheet('soft_near_lamp',242,s2[0]+.31,5.33,s2[1]+1.64,s2[1]+2.53,
          .014,3.26,2.31,WY*.54,.0282,.0176,True,True,soft)

# ------------------------------------------------- Local suspended powder

def distance_keys(rate):
    d=0.
    for f in range(-4,126):
        yield f,d
        d+=rate*speed(f+.5)/FPS

def plume_shader(name,rgb,rate,stretch,amount,boil,back=.35):
    """In advected coordinates a broad billow bends thin combs of turbulence.
    Local transverse coordinate and opacity fade exactly to zero at the hem."""
    mat,g=shader(name)
    A,M,S=g.add,g.mul,g.sub
    coverage=g.node('ShaderNodeAttribute',attribute_name='fray').outputs['Fac']
    uvw=g.node('ShaderNodeAttribute',attribute_name='stream').outputs['Vector']
    shift=g.value('Wind integral / m',distance_keys(rate))
    life=g.value('Rolling turbulence',[(-4,0.),(125,boil*5.375)])
    amp=g.value('Lift at bank',[(i,1.+.62*gust(i-1.6)) for i in range(-4,126,2)])
    # Break up the wake with faster, flatter streaks that travel *through*
    # each evolving billow. Tilted banks must not turn into glossy arches.
    hot=name.startswith(('flue','diesel'))
    if not hot:
        sheet_scale={'powder_aloft':.32,'yard_spray':.49,'paving_dust':.61}.get(name,1.)
        u,v,w=g.split(uvw)
        world_z=g.split(g.node('ShaderNodeNewGeometry').outputs['Position'])[2]
        v=A(M(.32,v),M(.68*sheet_scale,world_z))
        uvw=g.xyz(u,v,w)
    coords=g.vec('SUBTRACT',uvw,g.xyz(shift,0,life))
    def noise(vector,scale,detail,rough=.54):
        n=g.node('ShaderNodeTexNoise',vector)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs
    knots=noise(g.vec('MULTIPLY',coords,(1.13,1.8,1)),1.65,2.7)
    curl=g.vec('MULTIPLY',knots['Color'],(.47,.29 if hot else .211,.09))
    eddy=g.vec('ADD',coords,curl)
    main=noise(g.vec('MULTIPLY',eddy,(1,stretch,1)),3.87,3.3,.575)['Fac']
    fiber=noise(g.vec('MULTIPLY',eddy,(1.2,stretch*2.25,1.3)),11.4,2.1)['Fac']
    clouds=A(M(.41,knots['Fac']),A(M(.45,main),M(.14,fiber)))
    mass=g.ramp(clouds,.375 if hot else .411,.669 if hot else .656)
    if hot:
        mass=A(.225,M(.78,mass))
    filament=g.ramp(fiber,.26,.71)
    opac=g.node('ShaderNodeObjectInfo').outputs['Alpha']
    alpha=M(coverage,amount,amp,mass,A(.33,M(1.05,filament)),opac)
    geom=g.node('ShaderNodeNewGeometry')
    facing=g.node('ShaderNodeVectorMath',geom.outputs['Incoming'],geom.outputs['Normal'],
                  operation='DOT_PRODUCT').outputs['Value']
    alpha=M(alpha,g.ramp(g.m('ABSOLUTE',facing),.09,.48))
    veil(g,alpha,rgb,back)
    linear(mat.node_tree)
    return mat

def morph(ob,coords,frames):
    """Linear shape deltas baked at regular time knots. Topology stays fixed."""
    ob.shape_key_add(name='LIFE_rest',from_mix=False)
    data=ob.data.shape_keys
    data.name=ob.name+'_waves'
    for i,f in enumerate(frames):
        sk=ob.shape_key_add(name='LIFE_phase_%03d'%f,from_mix=False)
        sk.data.foreach_set('co',[q for xyz in coords(f) for q in xyz])
        if i: key(sk,'value',0.,frames[i-1])
        key(sk,'value',1.,f)
        if i+1<len(frames): key(sk,'value',0.,frames[i+1])
    linear(data)

def sheet_grid(nx,ny,profile):
    faces,uvw,den=[],[],[]
    for i in range(nx+1):
        for j in range(ny+1):
            p,d=profile(i/nx,2*j/ny-1.)
            uvw.append(p)
            den.append(d)
            if i and j:
                a=i*(ny+1)+j
                faces.append((a-ny-2,a-1,a,a-ny-1))
    return faces,uvw,den

def membrane(coll,tag,mat,coords,faces,uvw,den):
    ob=new_mesh(coll,tag,list(coords),faces,mat)
    attr(ob.data,'fray',den)
    attr(ob.data,'stream',uvw,'FLOAT_VECTOR')
    for p in ob.data.polygons: p.use_smooth=True
    return ob

def plume(coll,tag,mat,rng,pos,length,h,rise,rate,alpha,mode='apron',dy=WY):
    """Torn cross-sections of entrained powder and heated gas, anchored at
    their source. The profiles, opacity fields, and wave trains move separately."""
    nx,ny=42,12
    vapor=mode in ('flue','diesel')
    peel=mode=='roof'
    tail=mode=='fence'
    phase,phase2,seed=rng.uniform(-pi,pi),rng.uniform(0,TAU),rng.uniform(-60,60)
    timing=dict(distance_keys(rate))
    def profile(t,q):
        lead=min(1,t*(49 if vapor else 9))
        end=(1.-t)**(.86 if vapor else .63)
        blot=1.+.24*cos(18*t+phase)*sin(5*t+phase2)
        edge=(1.-q*q)**2.44
        return (t*length,q*h*.5,seed),edge*lead*end*blot*alpha
    fs,uv,den=sheet_grid(nx,ny,profile)
    def shape(f):
        shear=timing[f]
        for i in range(nx+1):
            t=i/nx
            grow=t**.62
            boost=gust(f-10*t+phase)
            stretch=1.+.23*(boost-.25)
            x=t*length*stretch
            s=TAU*(x-shear)/max(.72,length*.63)+phase
            roll=sin(s)+.46*sin(s*1.61+phase2)+.22*cos(s*2.51-.12*f)
            spread=1.+.24*sin(s+phase2)+.17*cos(.67*s)+.43*boost
            if vapor:
                # First turn is nearly vertical, then the plume flattens.
                zc=rise*(1-exp(-7*t))*(1.-.28*boost)+grow*roll*h*.21
                x*=.25+.75*(1-exp(-9*t))
                radius=h*(.25+.8*grow)*spread
            elif peel or tail:
                zc=rise*(1-exp(-6*t))*(1.-.56*t)+h*grow*.193*roll
                radius=h*(.13+grow*.98)*spread
            else:
                zc=rise*(1.-exp(-6*t))+h*(.082+.076*grow)*roll
                radius=h*(.57+.41*t)*spread
            yc=dy*x+.16*h*grow*cos(s*.73)
            for j in range(ny+1):
                q=2*j/ny-1.
                # Rounded cross-section, wind shear and local rolling scallops.
                axial=q*radius*(.26+.36*sin(s+1.7*q))
                across=radius*(.42*q-.41*cos(q*1.93))+.09*radius*sin(q*3+s)
                if vapor:
                    # Turn the cross-section along the bending jet at the lip.
                    bend=1.35*exp(-10*t)
                    axial=-radius*q*sin(bend)+axial*.133
                    yield (x+axial,yc+across,zc+radius*q*cos(bend))
                else:
                    yield (x+axial,yc+across,zc+radius*q)
    ob=membrane(coll,tag,mat,shape(0),fs,uv,den)
    ob.location=pos
    morph(ob,shape,range(-4,125,2))
    return ob

def plume_sources():
    """Anchor, fetch, half-thickness, lift, optical weight, cross slope."""
    fx,fy=B.FENCE_X[0],B.FENCE_Y[0]
    ga,gb=B.GATE
    left,right=B.HUT_X
    zf=B.grade(ga,fy)+B.BANK_H
    tx,ty,_=B.truck_world(-2.62,-1.49)
    walk=B.BOOT_PATH
    ground=[
      ((tx,ty-.26,.14),4.7,.40,.16,.89,.033),
      ((tx+2.09,ty-1.43,.11),5.37,.29,.14,.73,.087),
      ((ga-.28,fy-.82,.075),6.0,.42,.12,.93,.18),
      ((ga+2.73,fy-.54,.07),5.93,.23,.19,.68,.22),
      ((ga+1.27,fy-2.81,B.grade(ga+1.27,fy-2.81)+.12),4.97,.31,.23,.84,.25),
      ((gb-2.77,fy+2.76,.11),5.07,.32,.21,.67,.14),
      ((B.SHOVEL[0]-.62,walk[-2][1]-.14,.159),2.52,.192,.095,.73,.07),
      ((walk[5][0]-.53,walk[5][1]-.56,.086),3.75,.206,.13,.83,.166),
      ((B.ENTRY[0]-.68,-1.26,.09),2.67,.29,.22,.73,.19),
      ((B.TANK[0]-2.32,-3.03,.17),5.12,.48,.17,.75,.08)]
    roof=[
      ((left-.13,.44,ROOF-.02),3.18,.37,.41,.82,.21),
      ((left+1.91,.14,ROOF-.023),3.66,.27,.19,.96,.155),
      ((right-2.28,1.9,ROOF-.017),4.71,.52,.47,.8,.18),
      ((right-.56,.36,ROOF-.008),3.38,.42,.28,1.14,.23),
      ((right-.24,3.98,ROOF-.02),3.1,.43,.34,.99,.21),
      ((right-2.13,B.EAVE[1],ROOF),2.92,.224,.23,.84,.057)]
    fence=[
      ((ga-.08,fy-.09,zf-.055),3.67,.38,.19,1.05,.195),
      ((B.POLE[0],fy+.12,zf),2.01,.27,.26,.8,.12),
      ((gb-.06,fy-.14,zf-.1),3.18,.41,.22,1.04,.19),
      ((gb,fy+.14,B.FENCE_H-.11),1.96,.245,.16,.84,.235)]
    return ground[:GROUND],roof[:CORNICE],fence[:TAILS]

def spindrift(coll):
    rng=random.Random(DRIFT_SEED)
    ground,roof,fence=plume_sources()
    for mode,anchors,rate,stretch,strength in (
            ('apron',ground,2.28,3.4,.585),
            ('roof',roof,3.56,2.48,.71),
            ('fence',fence,2.94,2.98,.675)):
        mat=plume_shader(mode+'_suspension',B.SNOW_RGB,rate,stretch,strength,.38)
        for i,(p,length,h,rise,alpha,dy) in enumerate(anchors):
            if (mode,i) in (('apron',0),('fence',0)): alpha*=.77
            plume(coll,mode+'_spindrift_%02d'%i,mat,rng,p,length,h,rise,rate,alpha,mode,dy)

def burst_shape(coll,tag,rng,mat):
    """A folded, feathered lobe scaled and sheared along a moving path."""
    phi=rng.uniform(0,TAU)
    seed=rng.uniform(-70,70)
    def profile(u,q):
        w=sin(pi*u)**1.6*(1-q*q)**2.4
        return (u*1.17,q*.24,seed),w*(.86+.14*sin(q*5+u*9+phi))
    fs,uv,den=sheet_grid(20,10,profile)
    vs=[]
    for i in range(21):
        t=i/20
        z=.201*sin(t*8+phi)+.06*sin(t*17)
        for j in range(11):
            q=j/5-1.
            vs.append((t-.5+q*.065*sin(t*4+phi),.29*cos(q*2+t*5+phi),z+q*(1+.26*cos(t*13+phi))))
    return membrane(coll,tag,mat,vs,fs,uv,den)

def outlets(coll):
    rng=random.Random(DRIFT_SEED+19)
    for mode,p,rgb,rate,stretch,strength,boil,length,h,rise,pulses in (
       ('flue',B.FLUE,(.72,.755,.77),1.87,1.46,.711,.31,3.86,.64,.81,FLUE_PULSES),
       ('diesel',B.EXHAUST,(.56,.568,.561),3.15,1.14,1.09,.69,3.06,.48,.62,DIESEL_PULSES)):
        mat=plume_shader(mode+'_condensation',rgb,rate,stretch,strength,boil,.43)
        plume(coll,mode+'_jet',mat,rng,p,length,h,rise,rate,1.,mode)
        slow=mode=='flue'
        mist=plume_shader(mode+'_puffs',rgb,.42 if slow else .69,1.47,strength*1.31,boil,.44)
        for i,start in enumerate(pulses):
            ob=burst_shape(coll,mode+'_pulse_%02d'%i,rng,mist)
            life=rng.uniform(36,51) if slow else rng.uniform(24,32)
            dy=rng.uniform(.11,.24)
            phase=rng.uniform(0,TAU)
            for j in range(13):
                t=j/12.
                f=start+t*life
                x=rate*life/FPS*t**1.32*(1.+.29*gust(start+10))
                z=rise*(1-exp(-5.4*t))+.19*t+.11*sin(t*8+phase)*t
                r=(.12+t*.93) if 0<j<12 else 0.
                visibility=sin(pi*t)**.76 if 0<j<12 else 0.
                key(ob,'color',(1.,1.,1.,visibility),f)
                key(ob,'location',Vector(p)+Vector((x,x*dy,z)),f)
                key(ob,'scale',(r*4.62,r*.66,r*(.97 if slow else .78)),f)
                key(ob,'rotation_euler',(.22*sin(t*6+phase),-.88*exp(-9*t)+.146*sin(8*t),dy),f)
            linear(ob)


# -------------------------------------------------- Detached melt and spray

def water_shader():
    mat,g=shader('meltwater')
    p=g.node('ShaderNodeBsdfPrincipled')
    for k,v in {'Base Color':(.64,.784,.89,1.),'Roughness':.041,'IOR':1.333,
                'Transmission Weight':.91,'Coat Weight':.64,'Coat Roughness':.045}.items():
        p.inputs[k].default_value=v
    alpha=g.node('ShaderNodeAttribute',attribute_name='droplet_density').outputs['Fac']
    clear=g.node('ShaderNodeBsdfTransparent').outputs[0]
    # Refractive core, entrained air in the thin edge and pinched-off tail.
    milk=g.node('ShaderNodeBsdfTranslucent',(.82,.844,.851,1.)).outputs[0]
    surface=g.node('ShaderNodeBsdfDiffuse',(.808,.841,.85,1.),.18).outputs[0]
    milk=g.node('ShaderNodeMixShader',.63,milk,surface).outputs[0]
    fresnel=g.node('ShaderNodeFresnel',1.338).outputs[0]
    foam=g.node('ShaderNodeAttribute',attribute_name='aeration').outputs['Fac']
    mix=g.node('ShaderNodeMixShader',g.add(g.mul(.39,fresnel),foam),p.outputs[0],milk).outputs[0]
    g.node('ShaderNodeOutputMaterial',g.node('ShaderNodeMixShader',alpha,clear,mix).outputs[0])
    return mat

def bead_mesh(rng,mat,coll,tag,small=False):
    """Bottom-weighted refracting core and a fading, necking wake."""
    nr=8 if small else 12
    rings=[(-1.,.08,.91),(-.975,.44,.98),(-.942,.74,1.),(-.891,.94,1.),(-.824,1.,1.),
           (-.722,.98,1.),(-.619,.94,1.),(-.461,.86,.96),(-.34,.91,.96),(-.18,.81,.85),
           (.06,.64,.74),(.33,.51,.57),(.59,.428,.63),(.83,.318,.48),(.97,.17,.19),(1.,.02,.018)]
    bend=rng.uniform(-.24,.24)
    phi=rng.uniform(-pi,pi)
    vs,fs,mask,air=[],[],[],[]
    for i,(z,r,a) in enumerate(rings):
        for j in range(nr):
            ang=TAU*j/nr
            d=r*(1.+.065*sin(ang*3+z*.7+phi))
            vs.append((cos(ang)*d+bend*z*z,sin(ang)*d,z))
            mask.append(a)
            air.append(.85*exp(-((z+.82)/.098)**2)+.59*max(0.,z)+.46*max(0.,cos(ang+phi)))
            if i:
                b=(i-1)*nr+j
                c=(i-1)*nr+(j+1)%nr
                fs.append((b,c,c+nr,b+nr))
    fs.extend((tuple(reversed(range(nr))),tuple(range(len(vs)-nr,len(vs)))))
    ob=new_mesh(coll,tag,vs,fs,mat)
    attr(ob.data,'aeration',air)
    attr(ob.data,'droplet_density',mask)
    for poly in ob.data.polygons: poly.use_smooth=True
    return ob

def impact(coll,mat,rng,p,hit,tag):
    """Independent ballistic micro-spray, one deforming mesh for each impact."""
    # The tipped scoop throws most of its spray towards the approach.
    scoop=p.x<B.STEP_X[0]
    paths=[]
    for i in range(rng.randint(6,11)):
        phi=rng.uniform(-pi,pi)
        r=rng.uniform(.00231,.00392)
        u=rng.uniform(.23,1.23)
        vz=rng.uniform(.68,1.61)
        if scoop:
            vz*=1.09
        paths.append((r,u*cos(phi)+.27,u*sin(phi)*.8-(.48 if scoop else 0.),vz,rng.uniform(-.43,.51)))
    faces=[]
    mask=[]
    for j in range(len(paths)):
        b=j*18
        for i in range(6):
            a=b+i
            c=b+(i+1)%6
            faces.extend(((a,c,c+6,a+6),(a+6,c+6,c+12,a+12)))
        faces.extend((tuple(reversed(range(b,b+6))),tuple(range(b+12,b+18))))
        mask.extend([.58]*6+[1.]*6+[.47]*6)
    def splash(f):
        for r,vx,vy,vz,delay in paths:
            t=(f-hit-delay)/FPS
            h=t*(vz-4.905*t)
            alive=h>0
            center=Vector((t*(vx+.59*t),t*vy,max(0.,h)))
            vel=Vector((vx+1.18*t,vy,vz-9.81*t))
            rot=vel.to_track_quat('Z','Y')
            for along,w in ((-1.,.45),(0,1.),(1.,.31)):
                for j in range(6):
                    q=j*TAU/6
                    off=Vector((r*w*cos(q),r*w*sin(q),along*(r+.0057*vel.length)))
                    yield center+(rot@off if alive else Vector())
    ob=new_mesh(coll,tag,list(splash(hit-1)),faces,mat)
    attr(ob.data,'droplet_density',mask)
    attr(ob.data,'aeration',([.81]*6+[.34]*6+[.88]*6)*len(paths))
    ob.location=p
    for poly in ob.data.polygons: poly.use_smooth=True
    morph(ob,splash,[hit+df for df in range(-1,12)])


def breakaway(coll,mat,rng,peak,path,depart,tag):
    """Smaller beads stripped from a thinning connection to a thawing tip.
    They follow the heavy drop for a few centimetres, then blow aside."""
    u=rng.uniform
    paths=[]
    rings=[(-1.,.13),(-.77,.87),(-.5,1.),(.12,.72),(.69,.37),(1.,.014)]
    fs,mask,air=[],[],[]
    for j in range(rng.choice((2,3,4))):
        delay=u(.29,.59)+j*.41
        paths.append((delay,u(.00176,.00331),u(.061,.249),u(1.18,2.35),u(-.071,.024),u(7.8,13.9)))
        for i,(along,r) in enumerate(rings):
            for k in range(7):
                a=42*j+7*i+k
                c=42*j+7*i+(k+1)%7
                if i: fs.append((a-7,c-7,c,a))
                mask.append(.92-.31*along)
                air.append(.36+.29*sin(k*TAU/7.))
        fs.extend((tuple(reversed(range(42*j,42*j+7))),tuple(range(42*j+35,42*j+42))))
    # The sheltered tip just to the left of the window is in the lee
    # of the jamb. Keep its pinched-off beads to that side of the glass.
    wind_drag=.32 if abs(peak.x-B.WIN_X[0])<.39 else 1.
    def spray(f):
        for delay,r,vx,ax,dy,life in paths:
            age=f-depart-delay
            t=max(0.,age/FPS)
            decay=min(1.,max(0.,(life-age)*.42)) if age>=0 else 0.
            drift=Vector(((vx*t+.5*ax*t*t)*wind_drag,dy*t,-4.66*t*t))
            pos=drift+Vector((path.x*.26*t*t,0.,-.003))
            vel=Vector(((vx+ax*t)*wind_drag,dy,-9.32*t))
            rot=(-vel).to_track_quat('Z','Y')
            for along,w in rings:
                for j in range(7):
                    a=TAU*j/7.
                    d=rot@Vector((cos(a)*r*w,sin(a)*r*w,(r*1.19+.0044*vel.length)*along))
                    yield pos+d*decay
    ob=new_mesh(coll,tag,list(spray(depart-1)),fs,mat)
    attr(ob.data,'droplet_density',mask)
    attr(ob.data,'aeration',air)
    ob.location=peak
    for poly in ob.data.polygons: poly.use_smooth=True
    morph(ob,spray,[depart+df for df in range(-1,18)])

def water(coll):
    rng=random.Random(WATER_SEED)
    mat=water_shader()
    spray_rng=random.Random(WATER_SEED+728)
    u=rng.uniform
    for i,((x,y,z),releases) in enumerate(zip(B.DRIP_TIPS,DROPS)):
        for j,f in enumerate(releases):
            # Shovel, step grate, or drift. Crosswinds sweep fine mist
            # at tip 4 down the facade, clear of the inspection sightline.
            if i==0:
                land=Vector((B.SHOVEL[0]+u(-.043,.096),B.SHOVEL[1]-.032,B.SHOVEL[2]+.429+u(-.004,.004)))
            elif i in (1,2):
                land=Vector((x+u(.128,.273),y-u(.02,.11),B.STEP_TOP+.005))
            else:
                dx={3:.256,4:1.16,5:.46,6:.27}[i]*u(.94,1.18)
                land=Vector((x+dx,y-u(.037,.148),.022))
            for twin in range(1+((i,j) in TWINS)):
                label='thaw_%02d_%02d_%d'%(i,j,twin)
                ob=bead_mesh(rng,mat,coll,label,twin)
                depart=f+twin*u(1.26,2.35)
                r=u(.00478,.00609)*(.78 if twin else 1.)
                peak=Vector((x,y,z-.001))
                finish=land+Vector((u(-.02,.056),-.01,0))*twin
                path=finish-peak
                duration=FPS*sqrt(-2*path.z/9.81)*(1.+.039*twin)
                for age in (-1.,0.,.55,*range(1,math.ceil(duration)),duration,duration+.29):
                    t=max(0.,age/duration)
                    dr=1.+.081*sin(age*1.78)
                    h=r*(1.53+.85*exp(-((age-1)/1.1)**2))+.057*t
                    # Displacement is quadratic under gravity. Smaller grains
                    # catch the crosswind first. A short, soft trace trails up.
                    wind=t**(1.56 if i==4 else 1.85)
                    pt=peak+Vector((path.x*wind,path.y*wind,path.z*t*t-h*(1-t)**3))
                    lean=atan2(-path.x,-path.z)*min(1,t*6)
                    key(ob,'location',pt,depart+age)
                    key(ob,'scale',(r*dr,r/dr,h) if 0<=age<=duration else (0,0,0),depart+age)
                    key(ob,'rotation_euler',(.051,lean,.057*sin(t*8)),depart+age)
                # Cut at collision, independent of the fractional shutter time.
                key(ob,'scale',(0.,0.,0.),depart+duration+.36)
                linear(ob)
                if i in (0,1,2,3) and not twin and (i,j) in FILAMENTS:
                    breakaway(coll,mat,spray_rng,peak,path,depart,'neck_%02d_%02d'%(i,j))
                if i<3 and not twin and depart+duration<=120:
                    impact(coll,mat,rng,land,depart+duration,'spritz_%02d_%02d'%(i,j))


# ---------------------------------------------------- Small airborne grains

def parcel_graph(lib):
    """Saltation and wall eddies. A parcel follows a curved launch, screw
    around its path, and settling arc. Differentiate for shutter alignment."""
    tree=bpy.data.node_groups.new('LIFE_leeward_curl','GeometryNodeTree')
    for d in ('INPUT','OUTPUT'):
        tree.interface.new_socket('Geometry',in_out=d,socket_type='NodeSocketGeometry')
    g=Graph(tree)
    m,A,S,M=g.m,g.add,g.sub,g.mul
    src=g.node('NodeGroupInput').outputs[0]
    f=g.node('GeometryNodeInputSceneTime').outputs['Frame']
    wtime=g.value('Shear time',[(frame,v*FPS) for frame,v in distance_keys(1.)])
    gain=g.value('Bank gust',[(i,gust(i)) for i in range(-4,125,2)])
    ox,oy,oz=g.get('origin')
    tx,ty,tz=g.get('fetch')
    birth,duration,periodic=g.get('pulse')
    radius,turns,phase=g.get('orbit')
    lift,width,shutter=g.get('shear')
    theta=A(phase,M(f,.053))
    clock=A(f,M(periodic,S(wtime,f)))
    cycle=m('DIVIDE',S(clock,birth),duration)
    t=A(M(periodic,m('FRACT',cycle)),M(S(1.,periodic),m('MULTIPLY',cycle,1.,clamp=True)))
    # Position and derivative in the local frame of the eddy. The roll changes
    # its phase on successive gusts, and waxes and wanes smoothly at both ends.
    roll=A(theta,M(t,turns))
    sn,cs=m('SINE',roll),m('COSINE',roll)
    arc=M(4.,t,S(1.,t))
    slope=S(4.,M(8.,t))
    radius=M(radius,A(.92,M(.39,gain)))
    x=A(ox,A(M(t,tx),M(arc,radius,sn)))
    y=A(oy,A(M(t,ty),M(.68,arc,radius,m('COSINE',M(roll,1.39)))))
    z=A(oz,A(M(t,tz),M(arc,A(lift,M(.71,radius,cs)))))
    pos=g.xyz(x,y,z)
    vx=A(tx,M(radius,A(M(arc,turns,cs),M(sn,slope))))
    vz=A(tz,A(M(slope,lift),M(.71,radius,S(M(cs,slope),M(arc,turns,sn)))))
    pitch=m('ARCTAN2',M(-1.,vz),vx)
    tumble=A(M(.89,roll),M(.54,m('COSINE',M(roll,1.61))))
    rot=g.xyz(tumble,pitch,A(.14,M(.31,cs)))
    fade=M(clearance(g,x,y,z,.146),g.ramp(arc,0.,.55))
    faster=A(.94,M(.25,gain))
    speed2=m('SQRT',A(M(vx,vx),M(vz,vz)))
    sweep=M(shutter,faster,FPS,m('DIVIDE',speed2,duration))
    diameter=M(width,fade,faster,A(.87,M(.18,cs)))
    scale=g.xyz(A(diameter,M(sweep,fade)),diameter,diameter)
    selection=m('GREATER_THAN',fade,.018)
    setpos=g.node('GeometryNodeSetPosition',src,None,pos)
    srcs=g.node('GeometryNodeCollectionInfo',lib)
    srcs.inputs['Separate Children'].default_value=True
    srcs.inputs['Reset Children'].default_value=True
    inst=g.node('GeometryNodeInstanceOnPoints',setpos.outputs[0],selection,srcs.outputs[0],True)
    g.wire(rot,inst.inputs['Rotation'])
    g.wire(scale,inst.inputs['Scale'])
    g.wire(g.node('GeometryNodeInputIndex').outputs[0],inst.inputs['Instance Index'])
    g.node('NodeGroupOutput',inst.outputs[0])
    linear(tree)
    return tree

class Parcels:
    def __init__(self,coll,lib):
        self.coll=coll
        self.rng=random.Random(DRIFT_SEED+821)
        self.graph=parcel_graph(lib)
        self.empty()
    def empty(self):
        self.attrs={k:[] for k in ('origin','fetch','pulse','orbit','shear')}
    def group(self,n,origin,travel,spread,lift,radius,turns,duration,diam,shutter,start=None):
        """start=None for a continually replenished wave, else a short release."""
        u,normal=self.rng.uniform,self.rng.gauss
        spin=u(-pi,pi)
        for j in range(n):
            t0=u(-duration,0.) if start is None else normal(start,2.69)
            phase=u(-pi,pi) if start is None else normal(spin,1.03)
            age=duration*u(.74,1.31)
            self.attrs['origin'].append(tuple(a+max(-2.,min(2.,normal(0.,1.)))*b for a,b in zip(origin,spread)))
            self.attrs['fetch'].append(tuple(v*u(.76,1.28) for v in travel))
            self.attrs['pulse'].append((t0,age,float(start is None)))
            self.attrs['orbit'].append((radius*u(.49,1.39),turns*u(.77,1.18),phase))
            self.attrs['shear'].append((lift*u(.52,1.4),diam*(.41+1.11*self.rng.random()**1.7),shutter*u(.35,1.09)))
    def publish(self,name):
        ob=new_mesh(self.coll,name,self.attrs['origin'])
        for tag,v in self.attrs.items(): attr(ob.data,tag,v,'FLOAT_VECTOR')
        ob.modifiers.new('LIFE_roll','NODES').node_group=grit_graph(self.graph) if name=='grit_fans' else self.graph
        self.empty()

def lifted(p):
    rng=p.rng
    u=rng.uniform
    ground,roof,fence=plume_sources()
    sources=ground+roof+fence
    for i,(org,length,h,rise,alpha,dy) in enumerate(sources):
        n=GROUND_GRAINS if i<GROUND else HIGH_GRAINS
        wide=i not in (6,7,8)
        z=rng.uniform(-.14,.09) if i<GROUND else -.047
        maxdist=length*u(.64,1.06)
        p.group(n,org,(maxdist,dy*maxdist,z),(.11,.073,.047),rise*.95,h*.34,u(4.,8.4),
                length*u(5.,9.),.0079 if wide else .0041,.0125 if wide else .0085)
    p.publish('saltation')
    for i in range(CORNICE):
        org,length,h,rise,_,dy=roof[i]
        start=(B.GUSTS[i%3]-8)+CORNICE_OFFSET[i]
        p.group(SHED_GRAINS,org,(length,dy*length,-.12),(.147,.143,.035),rise*1.48,h*.38,
                u(7.,9.),length*5.37,.0109,.0142,start)
    p.publish('cornice_breaks')
    # Fresh and road-stained powder curled over the windrow at the gate.
    for i in range(CLUSTERS-len(sources)-CORNICE):
        org,length,h,rise,_,dy=rng.choice(ground[:6]+fence+ground[-1:])
        dx=u(-.17,.36)
        start=(B.GUSTS[i%3]+u(-15.,1.)) if i<16 else u(-11,109)
        p.group(rng.randint(48,99),(org[0]+dx,org[1]+u(-.28,.13),org[2]),
                (length*.79,dy*length,-.079),(.094,.071,.061),rise*1.4,
                h*.54,u(-9.,-4.),length*u(5.1,8.1),.0122 if i<DIRTY else .0087,.014,start)
        if i+1==DIRTY: p.publish('grit_fans')
    p.publish('spindrift_chunks')

def swirls(p):
    rng=p.rng
    u=rng.uniform
    lx,ly,lz=B.LAMP
    # Countercurrents in the lee of the lamp hood, jamb and flanking cabinets.
    for i in range(REVERSE):
        x,y,z=[(lx+.58,ly-.29,lz-.28),(lx+.76,ly-.27,lz-.83),
          (B.SHOVEL[0]+.48,-.67,1.62),(B.DOOR_X[1]+.17,-.63,.67),
          (B.ENTRY[0]+.52,-.77,2.02),(B.ENTRY[0]+.49,-.72,1.17),
          (lx+.34,-.66,1.08),(lx-.05,-.92,lz-.32)][i]
        p.group(COUNTER_GRAINS,(x,y,z),(u(-1.38,-.49),u(-.046,.125),u(-.78,-.21)),
                (.124,.071,.123),u(-.12,.21),u(.096,.254),u(-10.,-6.1),
                u(19.,34.),.0059,.012)
    for i in range(CURLS-REVERSE):
        want_light=i<6
        p.group(CURL_GRAINS,(u(-2.63,-1.47) if want_light else u(-3.41,1.86),u(-1.58,-.98),
                    u(1.72,2.81) if want_light else u(.66,2.84)),
                (u(1.44,2.81),u(.04,.24),u(-1.52,-.49)),(.116,.128,.26),
                u(-.37,.22),u(.121,.31),u(6.4,11.1),u(22.,37.),.0061,.0122)
    p.publish('jamb_recirculation')
    for i,start in enumerate(BURSTS):
        upper=i%2==0
        p.group(BURST_GRAINS,(lx+u(-1.82,-.86),u(-1.38,-1.),u(2.,2.68) if upper else u(.17,.36)),
                (u(2.12,3.27),.21,u(-1.21,-.63) if upper else -.11),
                (.205,.12,.114 if upper else .077),u(-.26,.29) if upper else u(.28,.64),
                u(.17,.29),u(5.8,8.7),u(20.,31.),.007,.0145,start)
    p.publish('recess_flurries')


# --------------------------------------- Shedding, bank rolls and turbulence

def windroll(coll,tag,rng,mat,p,fetch,length,h,lift,dy,start,duration,weight):
    """Shed a free tip. It uncurls, flattens, and dissipates downwind.
    Transparent edges permit a single local scattering surface per roller."""
    phi=rng.uniform(0,TAU)
    roll=rng.choice((-1,1))
    seed=rng.uniform(-94,94)
    nx,ny=28,12
    def profile(t,q):
        edge=(1.-q*q)**2.2*sin(pi*t)**1.27
        split=1.-.36*exp(-((t-.68)/.127)**2)*(1.-q)
        return (t*length*.8,q*h*.73,seed),edge*split*weight
    fs,uv,den=sheet_grid(nx,ny,profile)
    def shape(frame):
        a=max(0.,min(1.,(frame-start)/duration))
        for i in range(nx+1):
            s=i/nx
            phase=phi+9.32*s-6.21*a
            eddy=sin(phase)+.38*cos(phase*1.61+phi)-.25*sin(phase*2.36)
            r=(.94+.23*cos(phase+1.3)+.17*cos(s*19-4*a))*(.72+.35*s)
            for j in range(ny+1):
                q=2*j/ny-1.
                turn=2.7*q-3*a+5*s
                x=s-.5+.018*roll*(sin(turn)+q*.58)
                y=.21*cos(phase*.62)*r+.36*q+.12*sin(turn)
                z=.17*eddy+r*q+.081*roll*cos(turn)
                yield x,y,z
    ob=membrane(coll,tag,mat,shape(start),fs,uv,den)
    times=[start+duration*i/10 for i in range(11)]
    morph(ob,shape,times)
    for i,f in enumerate(times):
        t=i/10
        x=fetch*(t*.83+.17*t*t)
        z=lift*(.79*sin(t*2.64)+.16*t+.29*sin(t*8+phi)*t)
        r=h*(.37+.77*t**.7)*(.89+.22*cos(t*8+phi))
        key(ob,'location',Vector(p)+Vector((x,x*dy,z)),f)
        key(ob,'scale',(length*(.26+1.14*t),r*.74,r),f)
        key(ob,'rotation_euler',(.17*sin(5*t+phi),.041*sin(t*7+phi)-.124*exp(-6*t),math.atan(dy)),f)
        visibility=sin(pi*t)**.88 if 0<i<10 else 0.
        key(ob,'color',(1.,1.,1.,visibility),f)
    # Once dissolved, remove the area of a roller from the ray budget.
    key(ob,'scale',(0.,0.,0.),start-1.)
    key(ob,'scale',(0.,0.,0.),start+duration+1.)
    linear(ob)

def leeward(coll):
    rng=random.Random(DRIFT_SEED+448)
    u=rng.uniform
    ground,roof,fence=plume_sources()
    bright=(.812,.828,.846)
    sheddings=plume_shader('entrained_powder',bright,.83,2.7,.94,.32,.48)
    room=plume_shader('step_haze',bright,.47,2.38,.67,.19,.56)
    torn=plume_shader('fractured_lip',B.SNOW_RGB,.90,1.86,.73,.34,.43)
    # Open gate, below the bumper, and front anchor. A few left over from
    # before the cut, then a new roll as each of the three gusts arrives.
    for i,(idx,start) in enumerate(zip(ROLL_FROM,ROLL_AT)):
        p,length,h,rise,alpha,dy=(ground+fence)[idx]
        fetch=u(3.41,5.85)
        height=h*u(.95,1.47)
        life=u(27.,41.)*(1.-.23*gust(start+10))
        windroll(coll,'gate_roll_%02d'%i,rng,sheddings,p,fetch,length*u(.61,.98),
                 height,rise*u(.94,1.79),dy,start,life,u(.71,1.25)*(.76 if idx in (0,10) else 1.))
    for i,start in enumerate(SHED_AT):
        p,length,h,rise,alpha,dy=roof[SHED_FROM[i]]
        q=Vector(p)+Vector((.43,.21,.11))
        windroll(coll,'peeling_tip_%02d'%i,rng,torn,q,length*1.27,length*.84,
                 h*.96,rise*1.58,dy,start,u(19.,33.),u(.69,1.07))
    for i,start in enumerate(STEP_AT):
        x=B.SHOVEL[0]+u(-.66,.17)
        y=B.BOOT_PATH[7][1]-(.81 if i%3==0 else .36)
        z=B.STEP_TOP+u(-.057,.04)
        windroll(coll,'boot_swirl_%02d'%i,rng,room,(x,y,z),u(2.67,3.81),u(2.09,3.02),
                 u(.201,.37),u(.102,.29),.129,start,u(22.,33.),u(.83,1.07))

def grit_graph(graph):
    """A bank of wet, darker grains snatched from the scarred access road."""
    mat,g=shader('road_dust')
    coverage=g.node('ShaderNodeAttribute',attribute_name='sweep').outputs['Fac']
    veil(g,g.mul(coverage,1.33),(.289,.244,.218),.27)
    dirty=graph.copy()
    dirty.name='LIFE_bank_spray'
    library=bpy.data.collections.new('LIFE_road_profiles')
    node=next(n for n in dirty.nodes if n.type=='COLLECTION_INFO')
    for i,src in enumerate(list(node.inputs['Collection'].default_value.objects)[:6]):
        ob=src.copy()
        ob.name='LIFE_ruts_%02d'%i
        ob.data=src.data.copy()
        ob.data.name=ob.name
        ob.data.materials[0]=mat
        library.objects.link(ob)
    node.inputs['Collection'].default_value=library
    return dirty


def lee_sheets(coll):
    """Wind-scoured shelf shoulders and flat wakes ripped off the banks.
    Keep these local, broken and low, clear of mast head and window."""
    rng=random.Random(DRIFT_SEED+65)
    ridge=plume_shader('powder_aloft',(.752,.798,.84),1.46,3.29,.40,.18,.61)
    yard=plume_shader('yard_spray',(.817,.83,.85),1.69,4.1,.508,.22,.57)
    door=plume_shader('paving_dust',(.746,.755,.77),1.25,3.61,.47,.284,.64)
    gx,xx=B.GATE
    fy=B.FENCE_Y[0]
    tx,ty,tz=B.TRUCK
    hx=B.HUT_X[0]
    # Anchor, fetch, thickness, rise, opacity, cross slope, speed.
    areas=[
      (ridge,(B.FENCE_X[0]-10.7,4.08,2.32),15.,2.05,1.32,.94,.24,4.56),
      (ridge,(B.FENCE_X[0]-6.8,1.09,1.05),13.2,1.43,.94,1.1,.12,4.21),
      (ridge,(hx-3.42,B.FENCE_Y[1]+.62,1.83),16.7,1.71,1.18,.69,.23,4.78),
      (ridge,(B.MAST[0]+.13,B.FENCE_Y[1]-.92,1.44),12.6,1.66,1.13,1.23,.2,4.94),
      (yard,(tx-3.92,ty-2.44,.75),6.39,.68,.28,.74,.07,3.47),
      (yard,(gx-.11,fy-.89,.19),6.47,.71,.13,.91,.18,3.73),
      (yard,(xx-1.38,fy-.57,.34),5.89,.79,.34,.69,.08,3.11),
      (door,(B.SHOVEL[0]-.82,-1.67,.26),3.37,.47,.14,.66,.22,1.84),
      (door,(B.DOOR_CENTER-.63,B.BOOT_PATH[4][1]-.25,.091),4.96,.33,.22,.78,.09,2.33)]
    for i,(mat,p,fetch,h,lift,alpha,dy,rate) in enumerate(areas):
        nx,ny=38,14
        seed=rng.uniform(-40,40)
        phase=rng.uniform(-pi,pi)
        scale=(1.46 if mat==ridge else 1.69 if mat==yard else 1.25)/rate
        advect=dict(distance_keys(rate))
        def profile(t,q):
            # Let pressure lobes advect and intermittently reveal large gaps.
            edge=(1-q*q)**2.29*sin(pi*t)**.93
            return (fetch*t*scale,h*q*scale,seed),edge*alpha
        def form(f):
            s=advect[f]
            for u in range(nx+1):
                t=u/nx
                x=t*fetch
                a=TAU*(x-s)/(fetch*.87)+phase
                g=gust(f-5*t-2*phase)
                zc=lift*(1-exp(-4.7*t))+h*(.159*sin(a)+.071*cos(a*2.27+.6))
                width=h*(.63+.41*t)*(.9+.3*cos(a*1.6)+.38*g)
                for v in range(ny+1):
                    q=2*v/ny-1.
                    curl=.21*cos(q*2.74+a+.038*f)
                    yield (x+width*(.27*q+curl),dy*x+width*(.45*q-.52*sin(q+a)),zc+width*(q+curl*.53))
        fs,uv,den=sheet_grid(nx,ny,profile)
        ob=membrane(coll,'lee_wave_%02d'%i,mat,form(0),fs,uv,den)
        ob.location=p
        morph(ob,form,range(-4,125,4))
        for f in range(-4,125,4):
            puff=.33+.18*sin(f*.167+phase)+.23*cos(f*.102+phase*3)+.62*gust(f-2*phase)
            key(ob,'color',(1,1,1,max(.13,min(1.,puff))),f)
        linear(ob)


def cabinet_lee(coll):
    """Local patches of very fine spray between the sodium hood and the
    camera. The sheltered return flow rolls beneath the fast through-current.
    No emission. Light passing through the sheet inherits the actual sag."""
    rng=random.Random(DRIFT_SEED+73)
    x,y,z=B.LAMP
    back=plume_shader('backlit_fines',(.813,.815,.82),1.26,1.81,.241,.29,.78)
    low=plume_shader('scouring',(.766,.796,.81),1.54,2.54,.336,.25,.51)
    # Spread old frost torn from the eave beneath the light, with clear
    # channels at eye height. Separate bursts scud over the bottoms of bays.
    lanes=[
      (back,(x-1.63,y-.44,z-.078),2.63,.42,-.68,.87,.062,1.19),
      (back,(x-1.28,y-.78,z-.16),3.08,.57,-.34,.96,.094,1.37),
      (back,(x-1.09,y-.55,z+.269),1.69,.29,-.93,.75,.064,1.27),
      (low,(B.SHOVEL[0]-.89,-1.08,1.09),2.85,.52,-.36,.86,.066,1.67),
      (low,(B.SHOVEL[0]-.103,-1.86,.47),3.81,.42,.16,.92,.137,2.05),
      (low,(B.WIN_X[0]+.458,-1.58,.86),3.38,.415,-.33,.75,.191,2.07),
      (low,(B.ENTRY[0]-.86,-1.2,2.69),1.91,.44,-.98,.73,.135,1.78)]
    for i,(mat,origin,dx,h,dz,weight,dy,rate) in enumerate(lanes):
        phi=rng.uniform(-pi,pi)
        seed=rng.uniform(11,97)
        travel=dict(distance_keys(rate))
        nx,ny=29,14
        def profile(t,q):
            alpha=sin(pi*t)**1.18*(1.-q*q)**1.98
            return (t*dx*.84,h*q*.75,seed),alpha*weight
        def wave(f):
            d=travel[f]
            for k in range(nx+1):
                t=k/nx
                phase=TAU*(t*dx-d)/2.16+phi
                curl=sin(phase)+.33*cos(2.38*phase)
                r=(.89+.21*cos(phase)+.27*gust(f-8*t))*h
                zc=dz*(.63*t+.37*t*t)+h*.23*curl
                for j in range(ny+1):
                    q=2*j/ny-1
                    yield (dx*t+r*.138*q*cos(phase),t*dx*dy+r*.31*sin(q*2.9+phase),zc+q*r)
        faces,uvw,den=sheet_grid(nx,ny,profile)
        ob=membrane(coll,'suspended_ice_%02d'%i,mat,wave(0),faces,uvw,den)
        ob.location=origin
        morph(ob,wave,range(-4,125,3))
        for f in range(-4,125,4):
            density=.43+.32*sin(.12*f+phi)+.16*cos(.241*f+2*phi)+.41*gust(f-phi*2)
            key(ob,'color',(1.,1.,1.,min(1.,max(.07,density))),f)
        linear(ob)


# ----------------------------------------- Local rebounds from the crust

def scud_forms():
    """Wind-packed grains have a dense centre, split into smaller chips on
    impact. A crescent of powder trails each tumbling shard. These work at
    shovel distance and at the foot of the chain-link posts."""
    rng=random.Random(SHAPE_SEED+49)
    u=rng.uniform
    lib=bpy.data.collections.new('LIFE_chipped_grains')
    mat,g=shader('wind_scoured_crust')
    obj=g.node('ShaderNodeObjectInfo').outputs['Random']
    a=g.node('ShaderNodeAttribute',attribute_name='sweep').outputs['Fac']
    veil(g,g.mul(a,g.add(.95,g.mul(obj,.89))),(.775,.823,.85),wet_rime(g,g.add(.21,g.mul(obj,.67))))
    for i in range(15):
        vs,fs,cov=[],[],[]
        # Chips split on a transverse seam. Offset along local Y as well
        # as Z, so they separate visibly as each fragment tumbles.
        for j in range(1+i%4):
            core=j==0
            y,z=(0.,0.) if core else (u(-.65,.65),u(-.74,.74))
            sharp=u(-.37,.37)
            phi=u(-pi,pi)
            tail=u(.24,.54)
            r=u(.35,.56) if core else u(.128,.259)
            dx=u(-.23,.09) if not core else 0.
            width=u(.25,.64) if not core else 1.
            nx,ny=(12,6) if core else (6,4)
            for k in range(nx+1):
                t=k/nx
                x=dx+width*(t-.5)
                w=(sin(pi*t)**.46+.015)*r*(.75+.27*sin(10*t+phi))*u(.77,1.19)
                keel=exp(-((t-tail)/.236)**2)
                for l in range(ny+1):
                    q=l*2/ny-1.
                    side=.58*q*math.sin(phi)-.45*(1.-q*q)
                    vs.append((x+w*.11*q*cos(phi),y+side*w+.07*sin(4*x+phi),
                               z+q*w+sharp*sin(3.14*t)*r))
                    cov.append((1.-abs(q)**1.55)*sin(pi*t)**.72*(.88+.87*keel)*u(.86,1.13))
                    if k and l:
                        a=len(vs)-1
                        fs.append((a-ny-2,a-1,a,a-ny-1))
        ob=new_mesh(lib,'plate_%02d'%i,vs,fs,mat)
        attr(ob.data,'sweep',cov)
        for poly in ob.data.polygons: poly.use_smooth=True
    return lib

def rebounds(coll):
    """Short fetches from surveyed surfaces, interleaved with loose fronts
    racing past them. Origins are on the windward slopes of the banks."""
    p=Parcels(coll,scud_forms())
    p.graph.name='LIFE_rebound_arcs'
    p.rng=random.Random(DRIFT_SEED+898)
    u=p.rng.uniform
    # Sources near the boot track, then the bank under the inspection bays.
    # (start, displacement, throw height, radius, nominal lifetime, seeds)
    lanes=[
      ((-3.10,-1.16,.237),(1.56,.094,-.17),.179,.059,21,77),
      ((-2.75,-1.39,.213),(2.12,.26,-.162),.092,.034,19,96),
      ((-2.34,-.78,.078),(.97,.084,.12),.30,.092,22,61),
      ((-2.24,-.676,.437),(1.24,.072,-.24),.12,.064,22,42),
      ((-1.61,-1.96,.104),(2.63,.38,.018),.132,.048,21,75),
      ((-.61,-1.33,.093),(1.37,.12,.037),.15,.043,18,47),
      ((-.067,-.696,.211),(1.87,.177,.011),.18,.065,25,73),
      ((.433,-.474,.32),(2.043,.12,-.089),.185,.099,26,89),
      ((.91,-1.18,.137),(1.72,.28,-.024),.123,.024,18,83),
      ((1.38,-1.94,.13),(2.19,.27,.032),.165,.046,21,73),
      ((1.79,-.814,.232),(1.49,.112,.13),.393,.134,26,54),
      ((2.45,-.74,.415),(-.91,.069,-.12),.11,.101,27,38)]
    for i,(org,d,lift,r,life,n) in enumerate(lanes):
        p.group(n,org,d,(.116,.067,.038),lift,r,u(4.,9.),life,u(.0061,.0086),u(.0048,.0097))
        if i in (3,5,7,11):
            p.publish('shovel_and_bank_%02d'%i)
    # Gust fronts below the camera's axis. The release walks across the
    # ridge with the wind. Several partial collapses on each pass.
    for j,t in enumerate((-8,14,45,68,97)):
        for i in ((0,3,6,9) if j%2 else (1,2,7,10)):
            org,d,lift,r,life,n=lanes[i]
            p.group(37,org,d,(.139,.067,.03),1.38*lift,r*1.53,u(-9.,-4.),
                    life*.81,.0078,.0079,t+i*1.22+u(-3.,3.))
    p.publish('loose_windrows')
    # Much coarser saltation beyond the gate. Strips at several different
    # heights peel off the old drift over the tread marks and front guy.
    outside=[
      ((-3.04,-8.05,.836),(2.99,.36,-.63),.27,.141,20),
      ((-2.91,-8.74,.635),(3.38,.412,-.61),.17,.108,25),
      ((-2.47,-9.07,.11),(4.83,.54,-.04),.225,.124,29),
      ((-.47,-9.53,-.053),(3.04,.48,.018),.265,.11,21),
      ((2.38,-7.12,.157),(3.62,.28,.026),.244,.12,24),
      ((3.24,-6.57,.27),(2.29,.236,-.07),.39,.161,19),
      ((-5.36,-5.35,.227),(3.97,.21,-.17),.36,.154,25),
      ((-3.83,-5.48,.163),(3.92,.21,-.08),.24,.089,27),
      ((-4.82,-4.98,1.07),(3.18,.264,-.72),.194,.134,22),
      ((5.67,-8.15,.32),(3.25,.337,.29),.62,.21,21)]
    for i,(org,d,lift,r,life) in enumerate(outside):
        p.group(116,org,d,(.164,.104,.044),lift,r,u(4.,10.),life,u(.0083,.0132),u(.007,.013))
        if i in (3,5,8,9):
            p.publish('gate_saltation_%02d'%i)
    p.group(87,(1.038,-.753,.206),(1.718,.22,.133),(.146,.091,.027),
            .327,.096,8.4,21.,.0084,.0094)
    p.group(73,(1.511,-1.804,.107),(1.587,.243,.063),(.084,.056,.041),
            .196,.058,5.2,17.,.0076,.0079)
    p.publish('melt_edge_curl')


# ----------------------------------------------- Powder at separation edges

def spray_shader(tag,weight):
    """Ridges of concentrated ice in a sheared flow. Density varies slowly
    along a path but very quickly across it. The finer grains race ahead."""
    mat,g=shader(tag)
    a,m=g.add,g.mul
    den=g.node('ShaderNodeAttribute',attribute_name='fray').outputs['Fac']
    uvw=g.node('ShaderNodeAttribute',attribute_name='stream').outputs['Vector']
    seed=g.node('ShaderNodeObjectInfo').outputs['Alpha']
    x,y,z=g.split(uvw)
    pos=g.value('Travel',distance_keys(1.))
    roll=g.value('Mixing',[(-4,-.055),(124,1.86)])
    def stream(u,v,w,stretch,scale,detail):
        field=g.node('ShaderNodeTexNoise',g.xyz(u,m(stretch,v),w))
        field.inputs['Scale'].default_value=scale
        field.inputs['Roughness'].default_value=.641
        field.inputs['Detail'].default_value=detail
        return field.outputs['Fac']
    dx=g.sub(x,pos)
    lift=stream(dx,y,a(z,roll),1.43,3.1,2.4)
    bend=a(y,m(.053,g.sub(lift,.5)))
    n=stream(dx,bend,z,4.6,8.2,3.3)
    fiber=stream(g.sub(x,m(1.14,pos)),bend,a(z,roll),6.1,16.9,2.8)
    cloud=g.ramp(a(m(lift,.56),m(n,.44)),.393,.63)
    veil_mass=g.ramp(a(m(fiber,.55),m(n,.45)),.36,.67)
    # A porous gap between the rolled-up edge and the trailing wisp.
    alpha=m(den,seed,weight,cloud,a(.11,m(1.41,veil_mass)))
    veil(g,alpha,(.803,.83,.85),.644)
    linear(mat.node_tree)
    return mat

def streamers(coll):
    """Sinuous narrow jets lofting translucent, wind-combed powder off
    surveyed breaks in the crust. Each has an independent release envelope."""
    rng=random.Random(DRIFT_SEED+161)
    porch=spray_shader('tread_spray',1.15)
    open_air=spray_shader('wind_combed_snow',1.39)
    x,y,_=B.SHOVEL
    ledge=B.SILL_FRONT
    # Source, X fetch, exit height change, initial roll height, spread,
    # Y/X, m/s, weight. A little reverse flow returns under the tray.
    jets=[
      ((-2.862,-1.296,.236),1.97,-.12,.166,.15,.122,2.3,.88),
      ((x-.087,y-.155,.424),1.071,-.124,.113,.112,.088,1.51,.79),
      ((-1.921,-1.641,.094),2.845,.02,.121,.148,.137,3.16,.69),
      ((-.556,-.706,.273),1.68,.121,.159,.226,.093,2.16,.73),
      ((.841,-.578,.254),2.187,-.069,.238,.201,.067,2.64,1.54),
      ((1.418,-1.532,.132),1.762,.094,.093,.144,.215,2.43,1.03),
      ((2.819,-.492,.455),-1.389,-.21,.333,.24,-.063,1.28,1.07),
      ((1.604,ledge-.031,1.027),1.046,-.44,.107,.159,-.083,1.79,.69)]
    n_close=len(jets)
    jets.extend([
      ((-3.202,-8.139,.899),3.647,-.58,.15,.312,.157,3.82,.57),
      ((-2.241,-9.093,.097),4.38,-.11,.209,.219,.071,4.26,.88),
      ((1.246,-9.338,-.058),3.814,.081,.199,.306,.141,4.17,.84),
      ((3.469,-6.589,.343),2.535,-.16,.217,.295,.208,3.17,.97),
      ((5.866,-8.263,.632),2.25,.16,.26,.384,.154,3.79,.93),
      (B.truck_world(-.96,-1.265,.29),3.43,-.027,.273,.248,.081,3.23,.81),
      (B.truck_world(2.22,-.76,1.377),1.346,-.226,.184,.247,.168,3.05,.74),
      (B.truck_world(.64,-.71,2.084),2.549,-.333,.168,.252,.083,3.53,.74),
      ((B.HUT_X[0]+.39,-.178,ROOF+.011),3.07,.212,.231,.352,.138,4.19,.92),
      ((.19,-.108,ROOF+.04),3.79,.045,.251,.304,.108,4.49,.99),
      ((B.HUT_X[1]-.79,.264,ROOF+.026),3.211,-.103,.509,.494,.167,4.22,1.2),
      ((B.HUT_X[1]-.14,1.47,ROOF+.034),3.923,-.322,.346,.294,.208,4.66,1.04)])
    # Below the window the crest is in shadow. Split the thin return
    # stream above the melt into a higher swirl and a fast ground skim.
    jets.extend([
      ((.962,-.849,.216),1.949,.138,.307,.166,.113,2.53,1.51),
      ((1.513,-1.798,.104),1.639,.071,.177,.102,.19,2.89,1.26)])
    for i,(source,dx,dz,lift,h,dy,rate,opacity) in enumerate(jets):
        nx,ny=38,10
        seed=rng.uniform(-39.,39.)
        phase=rng.uniform(-pi,pi)
        lag=rng.uniform(-3,5)
        travel=dict(distance_keys(rate))
        def profile(t,q):
            density=(1.-q*q)**1.61*min(1.,t*8.1)*(1.-t)**.77
            return (abs(dx)*t/rate,q*h/rate,seed),density*opacity
        def coords(f):
            for k in range(nx+1):
                t=k/nx
                adv=t*abs(dx)-travel[f]
                a=adv*TAU/(abs(dx)*.71)+phase
                b=a*1.68+phase*2+f*.028
                push=gust(f-9*t-lag)
                rim=(.18+1.33*t**.78)*h*(1+.47*push+.29*sin(a)+.17*sin(b))
                # Start low, strike the wind, fall into the lee of the ridge.
                cz=lift*(1-exp(-9*t))*(1.-t)*(.82+.52*push)+dz*t*t
                cz+=rim*(.24*sin(a+phase)+.15*cos(b))
                cy=dy*t*dx+rim*.25*cos(a*.71)
                for j in range(ny+1):
                    q=2*j/ny-1
                    wave=cos(q*2.17+b*.8)
                    yield (t*dx+rim*(.24*wave+.27*q),cy+rim*(.31*q+.17*wave),
                           cz+rim*(q*(.89+.23*cos(b+2*q))+.12*wave))
        faces,uvw,den=sheet_grid(nx,ny,profile)
        ob=membrane(coll,'lifted_veil_%02d'%i,porch if i<n_close or i>=len(jets)-2 else open_air,
                    coords(0),faces,uvw,den)
        ob.location=source
        morph(ob,coords,range(-4,125,2))
        for f in range(-4,125,2):
            flow=.58+.21*sin(.164*f+phase)+.17*cos(.23*f+phase*2.1)+.61*gust(f-lag)
            key(ob,'color',(1.,1.,1.,max(.09,min(1.,flow))),f)
        linear(ob)

def vent_breath(coll):
    """Local condensation. Outside air sweeps through the intake, while
    damp air comes off the rotary extractor and the equipment-room cowl."""
    rng=random.Random(DRIFT_SEED+106)
    x,y,z=B.LAMP
    ht=B.ROOF_TOP
    chimney=plume_shader('flue_eddies',(.745,.799,.833),1.46,1.74,.87,.51,.61)
    seam=plume_shader('flue_door',(.764,.797,.822),.55,1.67,.247,.329,.49)
    # Cover edges of the real vents, and the sheltered side of the hood.
    mouths=[
      ((-2.172,1.13,ht+.531),1.24,.233,.213,1.16,.64,.13),
      ((.672,2.91,ht+.639),1.67,.39,.418,1.68,1.05,.25),
      ((2.008,1.27,ht+.484),1.89,.326,.329,1.57,1.06,.26),
      ((B.FLUE[0]+.174,B.FLUE[1]-.059,B.FLUE[2]+.038),1.57,.274,.521,1.4,1.21,.22),
      ((x+.159,y-.114,z+.063),.583,.113,.325,.71,.91,.067),
      ((B.DOOR_X[0]+.108,-.127,B.DOOR_Z[1]-.026),.79,.162,.324,.62,.81,-.12)]
    for i,(o,d,h,lift,rate,amount,dy) in enumerate(mouths):
        ob=plume(coll,'cowl_draft_%02d'%i,chimney if i<4 else seam,
                 rng,o,d,h,lift,rate,amount,'flue',dy)
        phase=rng.uniform(-pi,pi)
        for f in range(-4,125,3):
            power=.74+.21*sin(.143*f+phase)+.13*sin(.234*f+phase*3)-.18*gust(f-4)
            key(ob,'color',(1,1,1,min(1.,power)),f)
        linear(ob)

def cable_ice(p):
    """Small shocks shed brittle rime from the outbound conductors. Use the
    surveyed sag and wind at the instant of release, then free trajectories."""
    for n,f in enumerate((9,22,27,37,55,66,74,79,96,104)):
        i=n%3
        u=(.731,.539,.356,.813,.423,.64,.274,.722,.831,.568)[n]
        pin=Vector((B.POLE[0]+(-1.54,-1.181,-.834)[i],B.POLE[1]+.161,5.805))
        end=Vector(B.SERVICE)+Vector((.038*(i-1),-.015,.021*(i-1)-.012))
        t=f-2*u-.36*i
        push=sum(a*exp(-((t-b)/c)**2) for a,b,c in zip((.84,1.,.79),B.GUSTS,(10.,8.7,6.4)))
        shift=.111+.28*push+.048*(sin(.201*t-4.6*u+.82*i)+.38*sin(.49*t-6.1*u))
        sag=.786-i*.087-.12*push+.038*sin(.239*t+.92*i)
        lip=pin.lerp(end,u)+Vector((shift,0.,-sag))*(4*u*(1.-u))
        p.group(17,lip,(1.8,.34,-1.34),(.029,.037,.012),.23,.076,6.7,19.,
                .0136,.0113,f)
        p.group(6,lip,(1.02,.17,-1.98),(.013,.022,.009),.49,.036,4.1,15.,
                .0261,.0082,f)
    p.publish('rime_slough')

# ---------------------------------------------------------------- Assembly

def build():
    coll=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(coll)
    lib=profiles()
    squall(coll,lib)
    spindrift(coll)
    leeward(coll)
    lee_sheets(coll)
    cabinet_lee(coll)
    outlets(coll)
    water(coll)
    p=Parcels(coll,lib)
    lifted(p)
    swirls(p)
    rebounds(coll)
    streamers(coll)
    vent_breath(coll)
    cable_ice(p)
