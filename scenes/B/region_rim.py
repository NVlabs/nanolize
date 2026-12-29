"""B • Burning alloy
The bright spot in S1 is an unstable part of the existing two-depth Reheat.
Nothing in open air emits. All repeat units are in jet space, +X out of the pipe.
Use GLOW_GAIN for the two gas layers and GAS_IOR for the integrated ray bend.
The shared lip is the origin for each mesh. x is negative inside, azimuth a=0
is starboard, a=pi/2 is the crown. k=0 is the outer nozzle. No frame handlers.
The contact marks, cooling slot distribution and recess are reconstructions.
"""
import bpy
from math import sin, cos, atan2, tau, pi, exp, sqrt
import random
from mathutils import Vector
import base
import shared

SEED = 593376
LIP, N = base.LIP_X, base.PETALS
PIPES = (base.HERO, base.PIPES[2])       # 4, then 3
DA = tau/N
HUB = base.HEAD_PCD/2
# shared._flush_heads includes three turned bands, a base and a driver slot.
SLOT_FACES = 3*20+2
HEADS_PER_PIPE = 2*N
BAFFLES = 38
CHEEK_FIXINGS = 16
GRILLE_FIXINGS = 8
LOUVRES = 4       # per leaf, at each of two steps
# High shoulder carries the heavier collars and the long tool marks.
SEATS = ((0,2,3,4,5,6,7,8,9,10,13,15),(0,1,3,5,6,8,11))
SHIMS = ({4:.41,5:.74,7:.64,8:.54,10:.43},{3:.38,5:.78,6:.63})  # extra seat depth, mm
# Short tool slips crossing the outside roll. Leaf, fraction, count, lateral reach in mm.
PEENED = (((2,.25,4,11),(3,-.30,5,-18),(3,.24,3,-6),(4,.14,2,12),(5,-.32,3,17),(9,-.43,4,-11)),
          ((1,-.23,4,-15),(2,.31,3,9),(18,-.34,3,-13)))
WIPES = ((0,1),(0,2),(0,3),(0,4),(0,9),(0,10),(0,12),(0,14),(0,19),(1,0),(1,1),(1,2),(1,18))
UMBRA = ((1.16,.53,.24), (2.86,.84,.062), (-.78,.44,.19))
GAS_DIST = .66
GAS_IOR = 1.0151
GAS_WIDTH = .68
GLOW_GAIN = (1.04,.94)
STAGGER = 1.63                 # injector phasing between adjacent chambers
# local angular index per leaf. Each entry is (nozzle index, leaf index).
NEW = {(0,1),(0,12),(1,17)}
BRUISE = {(0,0),(0,2),(0,3),(0,8),(0,9),(0,10),(0,19),(1,1),(1,19)}
CARBON = {(0,j) for j in (0,2,3,6,8,9,11,14,17,19)} | {(1,j) for j in (0,3,14,19)}
POLISHED = {(0,j) for j in (1,3,8,10,13,16)} | {(1,j) for j in (2,10,14,18)}
BURRS = {(0,1),(0,5),(0,17),(0,18),(0,21),(0,38),(1,0),(1,35)}
FANS = ((0,0),(0,2),(0,3),(0,8),(0,9),(0,10),(0,11),(0,18),(0,19),(1,0),(1,3),(1,18))
SCORES = ((0,1),(0,2),(0,4),(0,7),(0,8),(0,9),(0,10),(0,11),(0,17),(0,18),(0,19),(1,0),(1,2),(1,16))

# All coordinates per nozzle angle from lateral, measured towards +Z.
CATCH = atan2(base.CATCH[2]-base.HERO[2], base.CATCH[1]-base.HERO[1])
BURST_ANGLE = (CATCH, CATCH-2.76)  # No.3 flares just clear of the cool lower arc

class Graph:
    """Shader shorthand. Leave key controls labelled and place nodes by dependency."""
    def __init__(self,name,src=None):
        if src:
            self.mat=src.copy()
            # Material.copy shares the Action, even across independent node trees.
            ad=self.mat.node_tree.animation_data
            if ad and ad.action: ad.action=ad.action.copy()
            self.mat.name='RIM_'+name
        else:
            self.mat=bpy.data.materials.new('RIM_'+name)
        self.mat.use_nodes=True
        self.nt=self.mat.node_tree
        for q in list(self.nt.nodes):
            if q.name!='Flow': self.nt.nodes.remove(q)
        self.h={}
        self.d={}
    def node(self,k,name=''):
        q=self.nt.nodes.new('ShaderNode'+k)
        if name: q.label=q.name=name
        return q
    def bind(self,q,args=(),out=0):
        level=0
        for key,v in args:
            if isinstance(v,bpy.types.NodeSocket):
                self.nt.links.new(v,q.inputs[key])
                level=max(level,1+self.d.get(v.node,0))
            else: q.inputs[key].default_value=v
        self.d[q]=level
        q.location=(260*level,self.h.get(level,0))
        self.h[level]=q.location.y-(430 if q.type in {'TEX_NOISE','TEX_COORD','VALTORGB','TEX_IMAGE'} else 300)
        if q.outputs: return q.outputs[out]
    def op(self,kind,*args,label=''):
        q=self.node('Math',label)
        q.operation=kind
        return self.bind(q,enumerate(args))
    def mul(self,*args):
        p=args[0]
        for v in args[1:]: p=self.op('MULTIPLY',p,v)
        return p
    def add(self,a,b): return self.op('ADD',a,b)
    def mad(self,a,b,c): return self.op('MULTIPLY_ADD',a,b,c)
    def vec(self,kind,*args,label=''):
        q=self.node('VectorMath',label)
        q.operation=kind
        return self.bind(q,[(3 if kind=='SCALE' and i==1 else i,v) for i,v in enumerate(args)],
                         1 if kind in {'LENGTH','DISTANCE','DOT_PRODUCT'} else 0)
    def scale(self,a,b): return self.vec('SCALE',a,b)
    def obj(self): return self.bind(self.node('TexCoord'),out='Object')
    def xyz(self,v):
        q=self.node('SeparateXYZ')
        self.bind(q,[(0,v)])
        return q.outputs
    def join(self,x,y,z): return self.bind(self.node('CombineXYZ'),[(0,x),(1,y),(2,z)])
    def ramp(self,x,points,name='',mode='LINEAR'):
        q=self.node('ValToRGB',name)
        cr=q.color_ramp
        cr.interpolation=mode
        for i,(pos,c) in enumerate(points):
            s=cr.elements[i] if i<2 else cr.elements.new(pos)
            s.position=pos
            if isinstance(c,str): s.color=shared._linear(c)
            else: s.color=(*c,1.)
        return self.bind(q,[(0,x)])
    def remap(self,x,a,b,c=0,d=1,name='',mode='SMOOTHSTEP'):
        q=self.node('MapRange',name)
        q.interpolation_type=mode
        return self.bind(q,enumerate((x,a,b,c,d)))
    def mix(self,v,a,b,mode='MIX'):
        q=self.node('MixRGB')
        q.blend_type=mode
        return self.bind(q,enumerate((v,a,b)))
    def noise(self,v,scale,detail=2,rough=.53,warp=0,t=None,color=False,name=''):
        q=self.node('TexNoise',name)
        params=[('Vector',v),('Scale',scale),('Detail',detail),('Roughness',rough),('Distortion',warp)]
        if t is not None:
            q.noise_dimensions='4D'
            params.append(('W',t))
        return self.bind(q,params,1 if color else 0)
    def key(self,name,keys):
        result=self.bind(self.node('Value',name))
        for f,v in keys:
            result.default_value=v
            result.keyframe_insert('default_value',frame=f)
        return result
    def surface(self,shader):
        self.bind(self.node('OutputMaterial'),[(0,shader)])
        if self.nt.animation_data:
            self.nt.animation_data.action.name=self.mat.name+'.pressure'
            base.master(self.nt,True)
        return self.mat

def object_at(col,name,c,mesh):
    ob=bpy.data.objects.new('RIM_'+name,mesh)
    ob.parent=base.jet()
    ob.location=c
    col.objects.link(ob)
    return ob

def currents(col,k):
    """An integrated bend through the core, resolved in local metres.
    Fade the change of direction before fading coverage. No ray bouncing
    nearly parallel to this section should see it as a piece of glass.
    """
    x,y,z=PIPES[k]
    name='Shear.%d'%(4-k)
    g=Graph(name)
    co=g.obj()
    # The section lies at X=0. Sweep the noise field through its unused
    # axial dimension. The larger eddies persist across several frames.
    t=g.key('Shear time',[(f,.0128*f+7.477*k) for f in (-2,283)])
    radius=g.vec('LENGTH',co)
    # A little crossflow carries the refracting pattern up and to port.
    # Slow, broad displacement and a shorter glancing shimmer share this drift.
    wind=g.vec('ADD',co,g.scale((1.,.16,-.42),t))
    large=g.noise(g.vec('MULTIPLY',wind,(.856,1.4,.85)),20,2,.49,.29,None,True,'Hot cells')
    small=g.noise(wind,57,1.,.5,0.,None,True,'Filaments')
    dev=g.vec('SUBTRACT',g.mix(.303,large,small),(.5,.5,.5))
    normal=g.vec('ADD',(1,0,0),g.vec('MULTIPLY',dev,(0,1.17,1.47)))
    n=g.node('VectorTransform')
    n.vector_type='NORMAL'
    n.convert_from,n.convert_to='OBJECT','WORLD'
    normal=g.bind(n,[(0,normal)])
    # Where will this ray hit the physical mouth? Keep the effect off the
    # runway and the sky, even near the edge of the field on a wide lens.
    ray=g.bind(g.node('NewGeometry'),out='Incoming')
    q=g.node('VectorTransform')
    q.vector_type='VECTOR'
    q.convert_from,q.convert_to='WORLD','OBJECT'
    line=g.bind(q,[(0,ray)])
    oblique=g.remap(g.xyz(line)[0],.81,.935)
    projected=g.vec('LENGTH',g.vec('SUBTRACT',g.vec('ADD',co,(GAS_DIST,0,0)),
            g.scale(line,g.op('DIVIDE',GAS_DIST,g.op('MAXIMUM',.15,g.xyz(line)[0])))))
    # Longer optical path at the opposite rim. Keep the near edge steady
    # when it is in focus. Both terms are zero at the physical silhouette.
    across=g.remap(g.op('SUBTRACT',projected,radius),.043,.163)
    stop=g.remap(projected,.606,.642,1,0)
    core=g.remap(projected,.42,.642,1,0)
    taper=g.op('MAXIMUM',core,g.mul(across,stop,.89))
    fadeout=g.mul(taper,g.remap(radius,.405,.65,1,0))
    ior=g.mad(fadeout,GAS_IOR-1,1)
    # An aperture integrates many thermal states within a single exposure.
    # Add a small angular spread in the hottest sheets, taper to zero at exit.
    spread=g.mul(fadeout,g.remap(g.xyz(large)[0],.26,.74,.073,.199))
    gas=g.bind(g.node('BsdfRefraction','Line of sight through exhaust'),
               [('Color',(1,1,1,1)),('Normal',normal),('Roughness',spread),('IOR',ior)])
    fade=g.mul(g.remap(radius,.52,.666,1,0),g.remap(projected,.62,.644,1,0),oblique)
    mat=g.surface(g.bind(g.node('MixShader'),[(0,fade),(1,g.bind(g.node('BsdfTransparent'))),(2,gas)]))
    me=bpy.data.meshes.new('RIM_'+name)
    me.from_pydata([(0,GAS_WIDTH*cos(tau*i/64),GAS_WIDTH*sin(tau*i/64)) for i in range(64)],
                   [],[tuple(range(64))])
    me.materials.append(mat)
    ob=object_at(col,name,(min(base.GAS_X-.15,x+GAS_DIST),y,z),me)
    ob.visible_diffuse=ob.visible_glossy=ob.visible_shadow=ob.visible_volume_scatter=False

def sector(g,direction,a,w,edge=0):
    # Chord distance is continuous through the polar seam.
    d=g.vec('DISTANCE',direction,(0,cos(a),sin(a)))
    return g.remap(d,.035,w,1,edge)

def load_pattern(g,direction,clock,elapsed):
    """Broad changes in delivery are continuous in angle and shared by
    both depths of gas and the metal behind them. No rotating pattern."""
    slow=g.noise(direction,1.32,1.,.51,.0,clock,name='Mixture')
    # Leave the first, concentrated catch clear for the cut from A. As
    # that pocket dissipates, the rest of the annulus comes up behind it.
    rise=g.remap(elapsed,.016,.19,.40,1.,name='First pressure rise')
    return g.mul(rise,g.remap(slow,.346,.65,.117,1.36))

def delivery(f,k):
    # Five beat accents. Let the outer plume ease briefly as the
    # adjacent pipe rises, then swell into the cut. Keep moving beyond it.
    flow=(1+.102*sin(.431*f+1.5*k)+.076*sin(.773*f+.49+2*k)
          +.093*cos(.212*f+k)+.046*sin(f*1.62+3*k))
    pulses=(((15,2.8,.15),(27,3.5,.17),(42,4.3,-.23),(56,2.8,.175),(67,3.5,.18)),
            ((19,3.1,.14),(34,3.8,-.15),(43,2.,.077),(58,2.5,-.113),(64,3.,.16)))
    return flow*(1+sum(gain*exp(-((f-frame)/sigma)**2) for frame,sigma,gain in pulses[k]))

def reheat(k):
    """Dress shared._afterburner. Keep both sheets and the original Flow F-curve.
    Pressure changes slowly. Ripples change about 5x faster. The cooler sectors
    stay near the flameholder, while the luminous eddies travel across them.
    """
    y=PIPES[k][1]
    ob=next(o for o in bpy.data.objects if o.name.startswith(base.PREFIX+'.Starboard.Reheat')
            and abs(o.location.y-y)<.001)
    g=Graph('EMIT_Reheat.%d'%(4-k),ob.data.materials[0])
    g.mat.cycles.emission_sampling='NONE'
    flow=g.nt.nodes['Flow']
    flow.location=(-240,0)
    t=flow.outputs[0]
    co=g.obj()
    x=g.xyz(co)[0]
    p=g.vec('MULTIPLY',co,(0,1,1))
    radius=g.vec('LENGTH',p)
    unit=g.vec('NORMALIZE',p)
    # The near sheet has more spray, less temperature and more open space.
    sheet=g.remap(x,0,.39)
    turbulence=g.noise(co,8.4,3,.56,.29,g.mul(t,1.07),name='Eddies')
    lobes=g.noise(g.vec('ADD',p,g.scale(unit,.21)),4.25,2.,.53,.0,
                  g.mul(t,1.19),name='Shear at the inner boundary')
    ragged=g.add(g.mad(turbulence,.173,-.0865),g.mad(lobes,.147,-.0735))
    # Taper the turbulence at the axis. Offset the two thermal peaks
    # slightly in radius so the hot line opens up in the oblique view.
    r=g.add(radius,g.mul(g.remap(radius,.06,.295),g.mad(sheet,.056,ragged)))
    profile=g.ramp(r,[(0,(.001,.00085,.00077)),(.152,(.003,.001,.00065)),(.244,(.034,.006,.004)),
        (.313,(.114,.017,.011)),(.37,(.41,.088,.028)),(.403,(.746,.219,.073)),
        (.448,(.371,.073,.032)),(.494,(.117,.021,.012)),(.548,(.005,.001,.001)),(.57,(0,0,0))],
        'Incandescence','B_SPLINE')
    # An unsteady shear across the veil gives it parallax against the
    # hot gutter. The small streaks have more angular than radial variation.
    shear=g.mad(turbulence,.092,g.mad(lobes,.127,-.1095))
    thread=g.vec('ADD',g.scale(unit,g.remap(radius,.03,.30,.013,.169)),g.scale(co,.87))
    fibres=g.vec('ADD',thread,g.scale((0,.9,-.56),shear))
    filament=g.noise(fibres,22,2.,.52,.0,g.mul(t,.691),name='Spreading streamers')
    fill=g.noise(g.scale(p,2.92),1.53,2,.56,0.,g.mul(t,2.9),name='Burning sectors')
    # The heel of each cool arc is anchored to the ring. The penumbra
    # breathes on a longer time scale than the fine bright tongues.
    swell=g.noise(g.scale(unit,2.),1.45,2,.54,0.,g.mul(t,3.55),name='Sector width')
    ordered=1.
    for ang,width,floor in UMBRA:
        ordered=g.mul(ordered,g.remap(sector(g,unit,ang+STAGGER*k,g.mul(width,g.mad(swell,1.95,.055))),0,1,1,floor))
    pressure=load_pattern(g,unit,g.mul(t,2.22),g.add(t,-y))
    variation=g.mad(filament,.33,g.mad(turbulence,.469,g.mul(fill,.785)))
    plume=g.ramp(variation,[(.40,(.06,.05,.15)),(.57,(.16,.11,.16)),(.72,(.47,.39,.38)),
             (.845,(1.03,1.03,.84)),(.954,(2.06,2.46,2.41)),(1,(2.68,3.74,4.48))],'Combustion')
    # Brief eddy, in the upper right of no.4 on the cut. Stagger the two
    # surges, with the second near the moment no.3 comes into the picture.
    burst=g.key('Clover catch',(
        [(-3,.69),(1,1),(4,.77),(11,.04),(18,.012),(26,.23),(33,.04),(57,0),(283,0)]
        if k==0 else [(-3,.01),(21,.09),(33,.0),(43,.54),(53,.132),(63,0),(283,0)]))
    pocket=g.mul(g.remap(radius,.26,.357),burst,sector(g,unit,BURST_ANGLE[k],.35),g.remap(turbulence,.36,.62,.30,1.54))
    pocket=g.mul(pocket,g.remap(filament,.32,.655,.14,1.6))
    plume=g.vec('ADD',g.scale(plume,pressure),g.scale((4.81,8.32,9.47),pocket))
    surge=g.key('Delivery',[(f,delivery(f,k)) for f in range(-3,285)])
    color=g.vec('MULTIPLY',plume,profile)
    # A short, bright line ignites in the turbulent wake of the
    # flameholder. Anchor the hottest points to the ten supports. Only
    # the gas radiates here. The hardware can still occlude the far line.
    _,y0,z0=g.xyz(unit)
    theta=g.op('ARCTAN2',z0,y0)
    az=g.mad(theta,10,g.mad(filament,2.9,-1.45))
    feed=g.mad(g.op('COSINE',az),-.378,.627)
    gutter=g.op('ABSOLUTE',g.add(g.mad(ragged,.50,g.mad(sheet,.021,radius)),-.381))
    band=g.remap(gutter,.003,.033,1,0,name='Ignition in lee of ring')
    fine=g.noise(fibres,73,1.,.51,.0,g.mul(t,.238),name='Jets of hot gas')
    broken=g.remap(g.mad(fine,.57,g.mul(filament,.43)),.358,.658,.079,1.58)
    hot=g.mul(band,feed,broken,g.mad(sheet,-.75,1.),pressure,g.remap(fill,.25,.75,.28,1.35))
    # Narrow threads crossing the hottest catch are cooler in the wake
    # of a stay. Shear in the two layers pulls them apart towards the lip.
    comb=g.remap(g.mad(fine,.66,g.mul(filament,.34)),.318,.679,.315,1.58)
    weight=g.remap(pocket,.016,.338,.168,.846)
    color=g.scale(color,g.mad(weight,g.add(comb,-1.),1.))
    color=g.vec('ADD',color,g.scale((1.47,.759,.384),hot))
    # Inboard, give the mounting rim and the feet of the stays
    # room to read through the flame. The nearer gas is optically thin.
    washout=g.remap(r,.268,.389,.11,1.)
    window=g.remap(g.mad(ragged,.36,radius),.303,.384,.056,1.)
    color=g.scale(color,g.mul(washout,g.mad(sheet,-.048,1.0)))
    # Fine, cool scattering through the low temperature inner path.
    # Let some of the gas cross the front flange, mostly in passing wisps.
    roll=g.mul(g.remap(r,.215,.322),g.remap(r,.31,.429,1,0),
               g.remap(fine,.25,.73,.22,1.),g.remap(fill,.27,.72,.0,1.58),
               g.remap(filament,.31,.67,.008,.166),pressure)
    color=g.vec('ADD',color,g.scale((.59,.147,.133),roll))
    # A softer, deeper, cooler return from the centre of the hot stream.
    core=g.mul(g.remap(radius,.18,.397,1.,0.),g.remap(turbulence,.21,.78,.002,.010))
    color=g.vec('ADD',color,g.scale((.52,.418,.608),core))
    # A dim violet fringe in the mixing zone, mostly extinguished in
    # the bright gas. Let small threads cross the return in the shadows.
    cooler=g.mul(roll,g.remap(fine,.248,.723,1.,.09),g.remap(variation,.379,.901,1.,.061))
    color=g.vec('ADD',color,g.scale((.084,.133,.421),cooler))
    # Broader red streaks in the shear layer soften the outside of the ring.
    veil=g.mul(g.remap(radius,.247,.415),g.op('SUBTRACT',1,g.remap(radius,.425,.55)),g.remap(filament,.34,.65,.005,.13))
    color=g.vec('ADD',color,g.scale((.657,.098,.068),g.mul(window,veil)))
    strength=g.mul(GLOW_GAIN[k],ordered,surge,g.mad(sheet,-.42,1.),g.remap(radius,.508,.567,1.,0.))
    # Don't project cool-sector or strut shadows through the whole dark core.
    strength=g.add(strength,g.mul(g.remap(radius,.136,.365,1,0),.42))
    # Rays reflected by the tube travel farther in the luminous gas.
    # Refraction alone should not change the direct path gain.
    reflected=g.bind(g.node('LightPath'),out='Is Reflection Ray')
    strength=g.mul(strength,g.mad(reflected,.086,.43))
    emit=g.bind(g.node('Emission','Reheat'),[(0,color),(1,strength)])
    ob.data.materials[0]=g.surface(g.bind(g.node('AddShader'),[(0,emit),(1,g.bind(g.node('BsdfTransparent')))]))

def holder():
    """Temper the static incandescent metal behind the moving gas."""
    pair=base.jet('Starboard.OlympusPair').data
    hot=next(i for i,m in enumerate(pair.materials) if m.name.endswith('.hot'))
    g=Graph('EMIT_Soaked runner')
    co=g.obj()
    grain=g.noise(co,22,3,.58,.19)
    patch=g.noise(co,4.3,3,.54,.2)
    col=g.ramp(g.mad(grain,.35,g.mul(patch,.65)),[
        (.27,(.04,.005,.003)),(.48,(.379,.089,.024)),(.6,(.805,.229,.058)),(.74,(1.52,.656,.245))],
        'Dull red')
    x=g.xyz(co)[0]
    # Cooler near the two edges of the runner where gas spills past it.
    # The struts remain legible through the more luminous centre.
    falloff=g.mad(grain,.026,-.013)
    station=g.add(x,falloff)
    shade=g.mul(g.remap(station,45.344,45.375,.018,1.28),
                g.remap(station,45.398,45.446,1.,.027))
    pulse=g.key('Soak',[(f,1+.061*sin(f*.34)+.08*sin(f*.596)) for f in range(-4,285,2)])
    # The physical ring and both layers of gas share weak sectors. Avoid an
    # unbroken white annulus when seen through a relatively cool pocket.
    _,ay,az=g.xyz(co)
    engine=g.op('LESS_THAN',ay,.5*(PIPES[0][1]+PIPES[1][1]))
    dy=g.add(ay,g.mad(engine,PIPES[0][1]-PIPES[1][1],-PIPES[0][1]))
    dz=g.add(az,g.mad(engine,PIPES[0][2]-PIPES[1][2],-PIPES[0][2]))
    unit=g.vec('NORMALIZE',g.join(0,dy,dz))
    spin=g.node('VectorRotate')
    spin.rotation_type='X_AXIS'
    turn=g.bind(spin,[('Vector',unit),('Angle',g.mul(engine,-STAGGER))])
    drift=g.key('Temperature',[(f,.019*f) for f in (-3,283)])
    active=g.noise(co,6,2.,.55,.0,drift,name='Uneven load across the runner')
    elapsed=g.mul(drift,.021/.019)
    mix_time=g.mul(g.add(g.mad(engine,PIPES[1][1]-PIPES[0][1],PIPES[0][1]),elapsed),2.22)
    illum=g.mul(shade,pulse,g.remap(active,.36,.665,.12,1.98),load_pattern(g,unit,mix_time,elapsed))
    for ang,width,floor in UMBRA:
        illum=g.mul(illum,g.remap(sector(g,turn,ang,width),0,1,1,.076+floor))
    # At oblique angles the inner wall eclipses much of the glowing
    # channel. Shorten the emitting path as it grazes the physical rims.
    incoming=g.bind(g.node('NewGeometry'),out='Incoming')
    q=g.node('VectorTransform')
    q.vector_type='VECTOR'
    q.convert_from,q.convert_to='WORLD','OBJECT'
    line=g.bind(q,[(0,incoming)])
    travel=g.op('DIVIDE',g.op('SUBTRACT',45.685,x),g.op('MAXIMUM',.25,g.xyz(line)[0]))
    cross=g.vec('ADD',g.join(0,dy,dz),g.scale(g.vec('MULTIPLY',line,(0,1,1)),travel))
    r=g.mad(active,.023,g.add(g.vec('LENGTH',cross),-.0115))
    illum=g.mul(illum,g.remap(r,.344,.388,.052,1.),g.remap(r,.473,.515,1.,.06))
    bs=g.bind(g.node('BsdfPrincipled'),[('Base Color',(.055,.035,.027,1)),('Metallic',.64),
              ('Roughness',.43),('Emission Color',col),('Emission Strength',illum)])
    pair.materials[hot]=g.surface(bs)
    chamber(pair)

def chamber(pair):
    """Dull nickel behind the guide webs catches a little of the existing
    gas reflection. Patches of carbon break up the otherwise regular fins."""
    g=Graph('Recess')
    co=g.obj()
    x=g.xyz(co)[0]
    mottling=g.noise(co,11,3,.6,.14)
    carbon=g.noise(co,3.5,2,.54,.28)
    return_light=g.mul(g.remap(mottling,.27,.77,.65,1.04),
                       g.remap(carbon,.34,.565,.18,1.),
                       g.remap(x,45.19,45.318,1,.13))
    # The backing shows between the guide webs, at least two stops
    # below the hot liner. Fade it into the shadow of the central cone.
    back=g.remap(g.xyz(co)[0],45.1899,45.201,.445,1)
    _,y,z=g.xyz(co)
    inside=g.op('LESS_THAN',y,5.6)
    dy=g.mad(inside,1.4,g.add(y,-PIPES[0][1]))
    dz=g.mad(inside,PIPES[0][2]-PIPES[1][2],g.add(z,-PIPES[0][2]))
    outer=g.remap(g.vec('LENGTH',g.join(0,dy,dz)),.148,.249,.43,1.)
    alloy=g.scale((.47,.294,.211),g.mul(return_light,back,outer))
    slot=len(pair.materials)
    pair.materials.append(metal(g,alloy,g.remap(mottling,.27,.77,.37,.49),.89))
    for face in pair.polygons:
        if 45.18999<=face.center.x<=45.33:
            _,y,z=PIPES[1 if face.center.y<5.6 else 0]
            if all(45.18999<=v.x<45.46 and (v.y-y)**2+(v.z-z)**2<.27**2
                   for v in (pair.vertices[i].co for i in face.vertices)):
                face.material_index=slot


class Batch:
    """Grids with milled coordinates and local patina baked at vertices.
    RIM_stock stores sheet coordinates in metres in x and y, with reflectance in z.
    RIM_finish stores polish, carbon, oxide. No world mapping on the jet.
    """
    def __init__(self):
        self.pts,self.faces,self.indices,self.mats=[],[],[],[]
        self.stock,self.finish=[],[]
    def v(self,pt,stock=(0,0,.5),finish=(0,0,0)):
        self.pts.append(pt)
        self.stock.append(stock)
        self.finish.append(finish)
        return len(self.pts)-1
    def face(self,indices,mat):
        if mat not in self.mats: self.mats.append(mat)
        self.indices.append(self.mats.index(mat))
        self.faces.append(indices)
    def patch(self,prev,row,mat,wrap=False,flip=False):
        if prev is None: return
        for i in range(0 if wrap else 1,len(row)):
            f=(prev[i-1],prev[i],row[i],row[i-1])
            self.face(f[::-1] if flip else f,mat)
    def emit(self,col,k,name,attributes=True,smooth=True):
        if not self.faces: return
        name=name+'.%d'%(4-k)
        data=bpy.data.meshes.new('RIM_'+name)
        data.from_pydata(self.pts,[],self.faces)
        for mat in self.mats: data.materials.append(mat)
        data.polygons.foreach_set('material_index',self.indices)
        data.polygons.foreach_set('use_smooth',[smooth]*len(self.faces))
        if attributes:
            for key,arr in (('RIM_stock',self.stock),('RIM_finish',self.finish)):
                attr=data.attributes.new(key,'FLOAT_VECTOR','POINT')
                attr.data.foreach_set('vector',[a for v in arr for a in v])
        ob=object_at(col,name,PIPES[k],data)
        ob['RIM_duct']=float(k)
        data.update()
        return ob

def point(x,r,a):
    return (x,r*cos(a),r*sin(a))

def attr(g,key):
    q=g.node('Attribute')
    q.attribute_name='RIM_'+key
    return g.bind(q,out='Vector')

def metal(g,basic,rough,metal=.84,normal=None):
    settings=[('Base Color',shared._linear(basic) if isinstance(basic,str) else basic),
              ('Roughness',rough),('Metallic',metal)]
    if normal: settings.append(('Normal',normal))
    return g.surface(g.bind(g.node('BsdfPrincipled'),settings))

def heat_return(g,p,col,rough):
    # Model the warm reflection in the rolled edges as a subtle shift in
    # reflected colour. No new light source, no glow on the exposed fittings.
    t=g.key('Gas return time',[(f,f*.0441) for f in (-2,283)])
    cell=g.noise(p,6.3,1.,.55,0.,t,name='Return in the chamfers')
    facing=g.bind(g.node('LayerWeight'),out='Facing')
    strength=g.mul(g.remap(cell,.351,.639),g.remap(facing,.002,.35,.125,.52))
    col=g.mix(strength,col,(.97,.29,.093,1))
    return col,g.mad(strength,-.088,rough)

def solid(name,col,rough=.36,m=.84):
    g=Graph(name)
    p=g.obj()
    wear=g.noise(p,67,3)
    color=g.scale(shared._linear(col)[:3],g.mad(wear,.68,.71))
    rough=g.mad(wear,.22,rough-.11)
    if name=='Turned seats': color,rough=heat_return(g,p,color,rough)
    return metal(g,color,rough,m)

def brushed(g,p,code,scale):
    """Only the measured roughness of two CC0 metals: brushing and faint scuffs."""
    import assets
    q=g.node('TexImage','Rolled grain' if code=='009' else 'Hairlines')
    im=assets.image(assets.path('acg_metal'+code,'rough'),'Non-Color')
    im.name='RIM_Mill.'+code
    q.image=im
    return g.bind(q,[(0,g.scale(p,1/scale))])

def sheet_material(name,inside=False,case=False):
    g=Graph(name)
    u,v,stock=g.xyz(attr(g,'stock'))
    bright,ash,temper=g.xyz(attr(g,'finish'))
    uv=g.join(u,v,0)
    streak=brushed(g,uv,'009',.61 if inside else .30)
    scuff=brushed(g,uv,'007',.39 if inside else .217)
    roughmarks=g.remap(scuff,.182,.342,0,1)
    hot=g.noise(uv,28,3,.63,.13,name='Oxide blooms')
    flux=g.noise(uv,8,2,.61,.14,name='Thermal cycles')
    pores=g.noise(uv,432,1.)
    soot=g.mul(ash,g.mad(hot,.94,.53))
    wear=g.op('MINIMUM',g.mad(roughmarks,.79,bright),1.)
    value=g.mad(stock,.58,g.mad(flux,.39,g.mad(hot,.39,-.185)))
    patina=[(.15,'#232026'),(.30,'#302F38'),(.5,'#5A5D6C'),(.69,'#A1A8B4'),(.96,'#C4C7CA')] if inside else [
            (.13,'#554646'),(.29,'#857469'),(.44,'#B3AFA9'),(.67,'#CBCAC6'),(.88,'#E2DDCC')]
    if case:
        patina=[(.19,'#393436'),(.38,'#4D4140'),(.48,'#575354'),(.61,'#686566'),(.9,'#897B71')]
    color=g.ramp(value,patina,'Nickel alloy')
    oxide=g.ramp(g.mad(hot,.49,g.mad(flux,.54,-.02)),[
           (.18,'#976744'),(.325,'#966950'),(.405,'#954D36'),(.481,'#814373'),
           (.57,'#6E61AA'),(.622,'#4B6BA1'),(.69,'#548B97'),(.78,'#8D8574')],'Straw to indigo')
    if not inside:
        blue=g.ramp(g.mad(temper,.41,g.mad(hot,.61,.006)),[
          (.15,'#A59776'),(.34,'#B59871'),(.455,'#9C6848'),(.546,'#994A43'),
          (.589,'#8D4663'),(.678,'#524589'),(.76,'#46699A'),(.855,'#6898AD'),(.962,'#878A98')],'Oxidised seat')
        oxide=g.mix(.74,oxide,blue)
    color=g.mix(g.mul(temper,g.mad(hot,.55,.75)),color,oxide)
    if inside:
        streaks=g.vec('MULTIPLY',uv,(.22,3,1))
        wash=g.noise(streaks,15,2,.6,.17,name='Blown deposits')
        veil=g.remap(wash,.29,.72,.017,.43 if not case else .12)
        color=g.mix(veil,color,shared._linear('#B5B7BB' if not case else '#686663'))
    color=g.mix(soot,color,shared._linear('#211E23'))
    color=g.mix(wear,color,shared._linear('#C4C5C7'))
    color=g.scale(color,g.mad(streak,1.56,.27))
    rough=g.mad(streak,.46,g.mad(hot,.25,.029 if not inside else .075))
    rough=g.mad(soot,.22,g.mad(wear,-.145,rough))
    height=g.mad(pores,.3,g.mad(hot,.46,g.mad(roughmarks,-.52,streak)))
    n=g.bind(g.node('Bump'),[('Strength',.74),('Distance',.00023),('Height',height)])
    # Thin chalky deposits scatter skylight. The bearing edge stays metallic.
    if inside:
        scale=g.remap(value,.29,.65,.03,.042 if case else .54)
        pale=g.mul(scale,g.remap(hot,.39,.65))
        if case:
            pale=g.mul(pale,.21)
        color=g.mix(pale,color,shared._linear('#A1A8BA'))
        conductor=g.mad(g.mul(scale,g.mad(wear,-1,1)),-1.23,g.mad(soot,-.39,.91))
    else:
        conductor=g.mad(soot,-.48,.94)
        # Arc of turning marks in the cut face. Interrupt the specular
        # line on the roll where it was locally stoned smooth again.
        lathe=g.noise(g.vec('MULTIPLY',uv,(.063,1,1)),594,1.35,.49,.11,name='Tool feed')
        glint=g.noise(uv,62,2.6,.58,.31,name='Runout')
        burnish=g.mul(g.remap(bright,.027,.35),g.remap(glint,.335,.63,.15,.92))
        color=g.scale(color,g.remap(lathe,.29,.70,.695,1.21))
        color=g.scale(color,g.remap(soot,.06,.56,1.,.56))
        # Discrete islands of oxides break up the interference band.
        stain=g.remap(temper,.24,.72)
        pits=g.remap(g.mad(pores,.42,g.mul(glint,.58)),.52,.692,0,.97)
        exposed=g.mul(stain,pits,g.remap(soot,.031,.49,.98,.25))
        # A dark friable edge to the bloom, interrupted by polishing.
        film=g.mul(stain,g.remap(glint,.257,.51,.59,.0),g.mad(burnish,-.93,1.))
        color=g.mix(film,color,shared._linear('#4B4341'))
        color=g.mix(exposed,color,shared._linear('#A6A49F'))
        rough=g.mad(pits,.102,rough)
        rough=g.mad(temper,.05,rough)
        glaze=g.mul(g.remap(bright,.035,.29),g.remap(glint,.345,.615,.21,-.155))
        rough=g.op('MAXIMUM',.12,g.add(glaze,g.mad(lathe,.27,g.add(rough,-.124))))
        color=g.mix(g.mul(burnish,.36),color,shared._linear('#CDD0D9'))
    if case:
        # Streaks of iron oxide, interrupted by fresh metal on the polished edges.
        rub=g.remap(bright,.075,.29)
        burn=g.remap(flux,.27,.666,.03,.72)
        brassed=g.mul(soot,burn)
        color=g.mix(brassed,color,shared._linear('#392F2D'))
        color=g.scale(color,g.remap(stock,.22,.82,.68,1.29))
        color=g.mix(g.mul(rub,g.remap(hot,.3,.64,.23,.68)),color,shared._linear('#B9BEC4'))
        rough=g.mad(rub,-.12,g.mad(soot,.16,rough))
    if inside and not case:
        # A thin chalk bloom develops in axial streaks in the low-velocity
        # boundary layer. Cooler slate in the matt sections, warm and
        # specular at the ridges and sliding contacts where it rubs away.
        axial=g.xyz(g.obj())[0]
        lip=g.remap(axial,-.78,-.30,.12,1.)
        track=g.remap(bright,.074,.46)
        trace=g.noise(g.vec('MULTIPLY',uv,(.32,2.4,1)),68,2,.58,.22,name='Film streaks')
        deposit=g.mul(lip,g.remap(g.mad(trace,.32,g.mul(wash,.68)),.28,.675,.155,.695),
                      g.remap(soot,.12,.68,1.,.14),g.mad(track,-.77,1))
        color=g.mix(deposit,color,shared._linear('#BBCBDA'))
        matte=g.mad(deposit,-.66,conductor)
        conductor=g.mad(track,.94,g.mul(matte,g.mad(track,-1.,1.)))
        # Two scales of roughness keep specular light moving along the
        # seam, leaving carbon channels beside them quiet.
        color=g.mix(g.mul(track,.65),color,shared._linear('#BCC1CA'))
        color=g.scale(color,g.remap(trace,.285,.70,.83,1.08))
        rough=g.mad(track,-.089,g.mad(veil,-.17,rough))
        rough=g.op('MAXIMUM',.187,rough)
        color,rough,conductor=bore_wear(g,color,rough,conductor,track,soot,ash,hot,stock,trace,streak)
    return metal(g,color,rough,conductor,n)

def bore_wear(g,color,rough,metallic,track,soot,ash,hot,stock,trace,streak):
    """Split the finish into sliding lands, etched sheet, and residue
    carried aft by the gas. Use axial distance, not a tile, for the marks
    left by successive positions of the hot end of the fixed liner.
    """
    p=g.obj()
    axial,y,z=g.xyz(p)
    leaf=g.remap(axial,-.65,-.54)
    burn=g.mad(hot,.013,g.mad(trace,.004,-.0085))
    d=g.add(axial,burn)
    cycle=0.
    for centre,width in ((-.967,.012),(-1.235,.026),(-1.53,.017),(-1.8,.024)):
        band=g.remap(g.op('ABSOLUTE',g.add(d,centre*-1.)),.002,width,1.,0.)
        cycle=g.add(cycle,band)
    ashes=g.mul(cycle,g.remap(hot,.27,.641,.28,.77))
    # The aft line on each seal is a dust trap. A little light grey
    # remains where rapid heating and cooling have flaked the oxide.
    crust=g.op('MINIMUM',g.op('ABSOLUTE',g.add(d,.874)),g.op('ABSOLUTE',g.add(d,1.528)))
    ashes=g.add(ashes,g.mul(g.remap(crust,.0025,.018,1.,0.),g.remap(trace,.22,.71,.15,.68)))
    ashes=g.op('MINIMUM',ashes,.95)
    color=g.mix(ashes,color,shared._linear('#C8C7C3'))
    # In the shadow of an overlap the deposit is feathered. On the
    # narrow worn bearing the dark film has polished off again.
    erosion=g.remap(g.mad(trace,.63,g.mul(hot,.37)),.305,.68,.036,1.)
    burnt=g.mul(g.remap(ash,.22,.98),g.mad(erosion,-.66,1.),g.mad(track,-.82,1.))
    color=g.mix(burnt,color,shared._linear('#1F1F23'))
    color=g.scale(color,g.remap(stock,.30,.79,.65,1.19))
    brighter=g.mul(leaf,g.mad(erosion,.73,.25),g.mad(burnt,-.88,1.))
    slip=g.mul(brighter,g.remap(track,.064,.54,.081,.92))
    # Nickel comes up cold in the sky reflection against the warmer
    # oxide. Lower roughness lets the actual two reheat layers return.
    color=g.mix(slip,color,shared._linear('#B5C3CF'))
    color=g.scale(color,g.remap(streak,.267,.711,.74,1.19))
    rough=g.mad(ashes,.081,g.mad(burnt,.21,g.mad(brighter,-.089,rough)))
    # The pale track is interrupted by dense carbon and the curled
    # expansion joints. A little specularity picks up the ring beyond.
    metallic=g.mad(g.mul(ashes,g.mad(metallic,-1.,1.)),.52,metallic)
    metallic=g.mix(g.mul(leaf,g.remap(erosion,.17,.72,.12,.6)),metallic,(.89,.89,.89,1))
    # Diffuse heat stain outside the rubbed track flickers in sympathy
    # with the gas. This is a colour on a reflective surface, never emission.
    unit=g.vec('NORMALIZE',g.join(0,y,z))
    # The two mouths share this material. Their separate RIM_duct
    # object properties specify the two injector phases.
    index=g.node('Attribute','Duct number')
    index.attribute_type='OBJECT'
    index.attribute_name='RIM_duct'
    inboard=g.bind(index,out='Fac')
    clock=g.key('Time at burner',[(f,.021*f) for f in (-3,284)])
    phase=g.mad(inboard,-1.4,g.add(clock,6.3))
    load=load_pattern(g,unit,g.mul(phase,2.22),clock)
    return_flow=g.noise(g.vec('ADD',g.scale(unit,.73),g.scale(p,.2)),5.3,1.2,.57,.0,g.mul(phase,2.62),name='Return from hot sector')
    reflection=g.mul(leaf,g.mad(track,.25,.13),g.remap(return_flow,.28,.71,.03,.68),
                     g.remap(load,.16,1.4,.08,1.0),g.mad(burnt,-.65,1))
    color=g.mix(reflection,color,(.92,.206,.058,1.))
    return color,g.op('MAXIMUM',.174,rough),metallic


def fastener_material():
    g=Graph('Turned heads')
    p=g.obj()
    oxide=g.noise(p,61,3,.63,.3)
    speck=g.noise(p,647,1)
    rnd=g.bind(g.node('NewGeometry'),out='Random Per Island')
    col=g.ramp(g.mad(oxide,.6,g.mul(rnd,.4)),[(.19,'#825A48'),(.34,'#877B7C'),(.5,'#ABB4C6'),
                             (.71,'#DEDAC1'),(.8,'#E8E8E5')],'Replaced fasteners')
    normal=g.bind(g.node('Bump'),[('Strength',.51),('Distance',.000048),('Height',speck)])
    col,rough=heat_return(g,p,col,g.mad(oxide,.31,.071))
    return metal(g,col,rough,.69,normal)

def finishes():
    return dict(case=sheet_material('Nacelle fairings',True,True),edge=sheet_material('Drawn edges'), bore=sheet_material('Oxidised nickel',True),
                gutter=solid('Stabiliser flanges','#7D7067',.39,.82),
                black=solid('Carbon in the joints','#28232A',.63,.36),
                fastener=fastener_material(),washer=solid('Turned seats','#A6A6AB',.215,.89),
                land=solid('Burnished fillet','#C8C6C2',.162,.92),
                shim=solid('Bright bevel','#D9D9D6',.136,.87),
                tin=solid('Peened corner','#BFBEC2',.22,.89),
                bronze=solid('Dull keeper','#73594A',.375,.88),
                slot=solid('Buried slots','#242128',.55,.49),
                abrasion=solid('Nickel rubbed through','#766A63',.42,.72),
                lever=lever_metal(),
                iron=solid('Hot partitions','#4C4544',.47,.75))

def outer_edges(col,k,m):
    """Return lips over shared._wing_pod's sheet edges. A narrow burnish on the
    turned corners faces the sun. Core of each cover rolls into the lined bore."""
    b=Batch()
    rng=random.Random(SEED+26*k)
    # Relative x, radius in mm, hardness of the highlight, carbon.
    profile=[(-103,656.7,.03,.31),(-34,642.45,.06,.18),(-6,636.5,.1,.09),
             (-1,635.5,.26,.06),(-.39,635.30,.50,0),(.18,634.95,.69,0),(.52,634.38,.44,.01),
             (.617,633.71,.28,.035),(.628,632.45,.12,.075),(.62,630.0,.05,.07),
             (.619,626,.02,.095),(.62,623,.0,.09),(.62,619.8,.02,.1),
             (.62,615.3,.07,.14),(.61,614.0,.25,.10),(.465,613.22,.43,.05),
             (.09,612.45,.61,.05),(-.58,611.94,.44,.14),(-1.4,611.76,.21,.19),
             (-4.5,611.58,.06,.25),(-9.,611.0,.025,.44),(-10.1,610.34,.02,.43),
             (-10.9,608.35,.1,.37),(-11.44,606,.03,.61),(-11.8,598,.02,.76),
             (-12.36,596.35,.16,.37),(-13.44,595.2,.18,.22),(-15,594.4,.02,.44),(-23.,593.88,0,.45)]
    samples=[-.958,-.954,-.947,-.933,-.895,-.79,-.735,-.691,-.66,-.607,-.56,-.5,-.36,-.19,0.]
    if k:
        samples=[v for i,v in enumerate(samples) if i not in (1,5,7,9,11)]
    samples=samples+[-s for s in samples[-2::-1]]
    for j in range(N):
        index=(k,j)
        new=index in NEW
        patina=rng.uniform(.3,.64) if not new else .8
        stained=(1.31+.17*cos(3.44*j)) if index in BRUISE else rng.uniform(.10,.36)
        dirn=rng.choice((-1,1))
        offset=rng.uniform(-.000039,.000038)
        roll=rng.uniform(.34,.82)
        u0,v0=rng.random(),rng.random()
        # The steel bears on its two screws, with a shallow ripple
        # left by the brake and independent springback at each end.
        warp=.000060+.000053*sin(j*3.61+1.58*k)
        relief=.014*sin(5.47*j+1.15*k+.83)
        prev=None
        for dx,rad,polish,ash in profile:
            row=[]
            for f in samples:
                rolloff=max(0,(abs(f)-.935)/.023)**2
                a=DA*(j+.5*(f+relief*f**9))
                # A little tool runout and a relieved corner at the joint.
                x=.001*dx+offset+.000033*sin(12*a+3*j)-.000485*rolloff
                r=.001*rad
                zone=max(0.,1.-.001*abs(dx)/.03)
                t=(abs(f)-.66)*DA*.5*HUB
                dist=sqrt(t*t+(r-HUB)**2)
                # A little radial leakage drags the heat tint sideways.
                # The contact imprint is centred on the washer, but the
                # plume of tarnish follows the side of the tool stroke.
                slope=.65*sin(38*a+u0*18)+.41*cos(15*a)
                rr=r-HUB
                bloom=sqrt((t+slope*rr)**2+(.94*rr-.0016*dirn)**2)
                radius=.026+.005*sin(17.4*a+v0*7)
                halo=exp(-(bloom/radius)**2)*zone
                violet=stained*halo*(1 if f*dirn>0 else .55)
                hue=base.smooth(.004,.024,bloom)
                violet*=.79+.37*sin(hue*5.8)
                x+=warp*zone*(.62*cos(5*f)+.54*sin(7*f+275*r+j))
                x-=.000176*zone*exp(-(dist/.013)**2)
                corner=base.smooth(.771,.958,abs(f))
                dirt=ash+rolloff*.19+.68*exp(-(dist/.0112)**2)+corner*(.21+.18*cos(j+rad*.27))
                shine=roll*polish*(.75+.46*sin(13*f+v0*4))
                land=exp(-((dist-.0108)/.0019)**2)
                shine+=land*(.142+.127*sin(65*f+7*u0+380*rr))*zone
                dirt+=zone*land*(.071+.058*sin(47*f+3*u0-120*rr))
                if index in WIPES:
                    # Wider dull mark around a score, worn through the oxide.
                    dent=exp(-((f-.35*dirn)/.28)**2-((r-HUB-.014*(f-.35*dirn))/.0031)**2)
                    shine+=.79*dent
                row.append(b.v(point(x,r,a),(u0+f*.5*DA*HUB,v0+r-HUB+.70*x,patina),
                    (shine*.94,dirt*(.58 if new else 1),violet)))
            b.patch(prev,row,m['edge'])
            prev=row
        for sign in (-1,1):
            a=DA*(j+sign*(.958+relief*.958**9)*.5)
            prev=None
            for rad,x in ((634.58,.47),(633.7,.6),(628,.63),(618,.62),(614,.6),(612.6,.17),(611.7,-1.4)):
                row=[]
                for q,rise in ((-.86,.03),(-.27,-.28),(.17,-.75),(.35,-1.16),(.36,-4.1),(.23,-11.9)):
                    row.append(b.v(point((x+rise)*.001,rad*.001,a+sign*q*.001/.623)))
                b.patch(prev,row,m['abrasion' if (j+sign)%4 else 'bronze'],flip=sign<0)
                prev=row
        # A beaten backing strip is visible behind the narrow slot.
        prev=None
        for r,dx in ((612.,-12.9),(614.,-10.1),(617.,-8.7),(624.,-8.8),(631.,-9.4),(637.,-12.2)):
            a=DA*(j+.5)
            row=[b.v(point(.001*(dx+x),r*.001,a+d)) for d,x in
                ((-.0095,-2.),(-.004,0.),(.0035,-.36),(.0095,-1.52))]
            b.patch(prev,row,m['iron'],flip=True)
            prev=row
    b.emit(col,k,'Turned end returns')

def ring_at(b,centre,axis,u,section,m,n=28,cap=False):
    """Small formed part. Section goes from outside to inside, measured in mm."""
    v=axis.cross(u)
    prev=None
    for r,h in section:
        v0=centre+axis*(h*.001)
        row=[b.v(tuple(v0+(u*cos(tau*j/n)+v*sin(tau*j/n))*(r*.001))) for j in range(n)]
        b.patch(prev,row,m,True)
        prev=row
    if cap: b.face(row,m)

POLISH_SEATS={(0,j) for j in (1,3,5,6,7,9,10,14,19,39)} | {(1,j) for j in (1,3,6)}

def seats(col,k,m):
    b=Batch()
    rng=random.Random(SEED+3+k)
    axis,u=Vector((1,0,0)),Vector((0,1,0))
    for i in range(HEADS_PER_PIPE):
        a=(i//2+(-.33 if i%2==0 else .33))*DA
        pos=Vector(point(base.HEAD_X-LIP,HUB,a))
        mat=m['bronze'] if rng.random()<.18 else m['washer']
        proud=i in SEATS[k]
        h=(rng.uniform(.99,1.28) if proud else rng.uniform(.40,.62))+SHIMS[k].get(i,0)
        if i in SHIMS[k]: mat=m['shim']
        # A few replacements are more heavily countersunk, particularly on no. 3.
        breadth=.8+.31*(.5+.5*sin(i*8.11-k))
        edge=7.+1.62*breadth
        if (k,i) in POLISH_SEATS:
            # Shallow domed ring burnished where a socket has passed over
            # the shoulder. Most of the seat is still buried in its oxide.
            h+=.21+.135*sin(4*i)
            profile=[(edge+.205,-.65),(edge+.194,h-1.46),(edge+.145,h-1.12),
                     (edge+.079,h-.912),(edge-.382,h-.251),(edge-.681,h-.057),
                     (edge-.96,h),(6.87,h-.139),(6.46,h-.54),(5.92,-.45)]
            ring_at(b,pos,axis,u,profile,m['land'] if i%3 else m['shim'],32)
        else:
            ring_at(b,pos,axis,u,[(edge,-.65),(edge-.17,h-.84),(edge-.32,h-.34),
                    (6.64+.97*breadth,h-.029),(6.54+.68*breadth,h),(6.86,h-.125),(6.37,h-.48),(5.92,-.51)],
                    mat,24 if not k else 18)
        ring_at(b,pos,axis,u,[(6.20,-.45),(6.11,-.22),(5.95,-.3),(5.55,-.32)],m['black'],15)
    b.emit(col,k,'Dished screw seats',False)
    split_crowns(col,k,m)

def split_crowns(col,k,m):
    """A rolled crown either side of every shared slot. Its base sinks
    into the turned head, the shared slot remains the well floor. Tangent
    and depth are measured from the individual slit on the stock mesh.
    """
    rng=random.Random(SEED+818+k)
    b=Batch()
    slots=base.jet('Starboard.Lip.Slots').data
    axis=Vector((1,0,0))
    for j in range(HEADS_PER_PIPE):
        index=HEADS_PER_PIPE*(1-k)+j
        p=slots.polygons[(index+1)*SLOT_FACES-1]
        pts=[slots.vertices[i].co-Vector(PIPES[k]) for i in p.vertices]
        orig=sum(pts,Vector())*.25
        u=((pts[1]-pts[0])+(pts[2]-pts[3])).normalized()
        v=axis.cross(u)
        crushed=(k,j) in BURRS
        proud=rng.uniform(.28,.625) if j in SEATS[k] else rng.uniform(.21,.4)
        slant=rng.uniform(-.105,.138)
        sides=9 if not k else 8
        for sign in (-1,1):
            prev=None
            nick=rng.uniform(.11,.39) if crushed else rng.uniform(-.02,.05)
            # Four concentric sweeps meet the bevel of the original screw.
            for r,dx,cut in ((4.66,-.22,.65),(4.38,proud-.062,.76),(4.05,proud,.965)):
                row=[]
                for i in range(sides+1):
                    a=.227+(pi-.454)*i/sides
                    du=r*cos(a)
                    dv=sin(a)*r+(cut-.93)+nick*max(0.,cos(a)*sign)**4
                    h=dx+slant*cos(a)*sign
                    row.append(b.v(tuple(orig+.001*(du*u+sign*v*dv+axis*h))))
                b.patch(prev,row,m['fastener'],flip=sign<0)
                prev=row
            # Flat machined land with a slight dish. A cut glints on the
            # driven side. One shoulder of a burred slot is rolled wider.
            row=[]
            for i in range(sides+1):
                a=.227+(pi-.454)*i/sides
                du=3.993*cos(a)
                dv=.79+nick*max(0.,cos(a)*sign)**4
                h=proud+.046*sin(a)+slant*cos(a)*sign
                row.append(b.v(tuple(orig+.001*(du*u+sign*v*dv+axis*h))))
            b.patch(prev,row,m['fastener'],flip=sign<0)
            prev=row
            row=[]
            for i in range(sides+1):
                a=.227+(pi-.454)*i/sides
                du=4.021*cos(a)
                dv=.61+nick*.69*max(0.,cos(a)*sign)**4
                row.append(b.v(tuple(orig+.001*(du*u+sign*v*dv-axis*.073))))
            b.patch(prev,row,m['iron'] if sign>0 or crushed else m['tin'],flip=sign<0)
    b.emit(col,k,'Tool slot cheeks',False)


def screws(m):
    # Keep the shared turned profiles, the orientation and the dark slit on each.
    ob=base.jet('Starboard.Lip.Heads')
    ob.data.materials[0]=m['fastener']
    for p in ob.data.polygons:
        p.use_smooth=len(p.vertices)==4
    ob=base.jet('Starboard.Lip.Slots')
    ob.data.materials[0]=m['slot']
    ob.data.materials.append(m['black'])
    # Worn driver slots spread at the corners. Work on the four vertices
    # unique to the flat recess, preserving the shared head and tool angle.
    for k in range(len(PIPES)):
        for i in range(HEADS_PER_PIPE):
            index=HEADS_PER_PIPE*(1-k)+i
            face=ob.data.polygons[(index+1)*SLOT_FACES-1]
            vs=[ob.data.vertices[j] for j in face.vertices]
            width=vs[3].co-vs[0].co
            chipped=(k,i) in BURRS
            for j,v in enumerate(vs):
                wear=.29 if chipped and j%2 else .094
                v.co+=width*(wear if j>1 else -wear)
            if chipped: face.material_index=1
    ob.data.update()


def leaves(col,k,m):
    """Thin hot shields. The left edge turns under the preceding leaf with a
    rubbed flange. Accumulated carbon splays aft from these joints. Two axial
    pressing lines strengthen the flat between folds."""
    b=Batch()
    rng=random.Random(SEED+461*k)
    # x from lip, radius, rubbed strength, ash. Dimensions in mm.
    section=[(-14,594.95,.1,.65),(-15.7,594.1,.17,.32),(-17,593.68,.45,.09),
             (-20,593.45,.08,.0),(-31,593.15,.01,.06),(-34,592.44,.15,.21),
             (-36,592.1,.2,.21),(-37,592.05,.32,.08),(-40,591.99,.22,.1),
             (-45,592.07,.05,.02),(-65,591.6,.02,.04),(-79,591.04,.17,.06),
             (-80,590.95,.02,.27),(-81.6,591.5,.12,.39),(-84.8,591.45,.0,.22),
             (-111,590.42,.02,.08),(-145,588.46,0,.02),(-168,588.1,.01,.04),
             (-230,587.35,0,.07),(-325,586.08,0,.09),(-455,585.15,0,.08),
             (-532,584.88,0,.09),(-600,584.54,.03,.06),(-626,583.38,.11,.04),
             (-637,583.05,.16,.07),(-640,583.7,.42,.04),(-642,585.97,.03,.4)]
    side=[(-.996,.85),(-.986,.36),(-.96,-.15),(-.91,-.49),(-.861,-.87),
          (-.815,-1.77),(-.781,-.76),(-.752,-.16),(-.704,0),(-.58,.10),
          (-.51,.04),(-.47,-1.76),(-.415,-1.72),(-.385,-.07),(-.33,.0),
          (-.15,.14),(.14,.16),(.35,.0),(.434,-.05),(.471,-1.72),(.518,-1.81),
          (.56,.0),(.628,.09),(.81,.04),(.9,-.11),(.936,-.89),(.951,-1.46),
          (.976,-1.51),(.983,-.87),(.986,.42)]
    if k:
        section=[p for i,p in enumerate(section) if i not in (1,4,6,9,13,15,17,21,24)]
    for j in range(N):
        index=(k,j)
        new=index in NEW
        base_tone=rng.uniform(.32,.65) if not new else .85
        ash=rng.uniform(.10,.39) if not new else .032
        temper=rng.uniform(.07,.45) if not new else .02
        bow=rng.uniform(.50,1.12)
        u0,v0=rng.random(),rng.random()
        prev=None
        for dx,rr,shine,dirt in section:
            row=[]
            spine=base.smooth(25,139,-dx)*base.smooth(635,468,-dx)
            for f,dr in side:
                a=DA*(j+.5*f)
                lap=base.smooth(.80,.95,abs(f))
                # The embossing runs out before reaching the end lip.
                swell=spine*bow*(1.1*cos(5.5*f+u0+.006*dx)+.7*sin(.043*dx+v0*10+f))
                # Keep the raised pressings inside the supporting sleeve.
                r=.001*(rr+dr*(.30+spine*.80+.37*lap)+swell-1.45*spine)
                if f<-.844: r-=.0015*base.smooth(23,85,-dx)
                stain=0.
                if index in CARBON:
                    # Each overlap leaks a different amount. Lay a dark tongue
                    # in its lee, with occasional narrow skips down its centre.
                    wander=.04*sin(15*u0+.016*dx)+.06*(v0-.5)
                    breadth=(.192+u0*.176)*(.65+.35*spine+.16*sin(j+dx*.013))
                    t=(f+.752+wander)/breadth
                    stain=exp(-t*t)*base.smooth(343+247*v0,105+168*u0,-dx)
                    stain*=.68+v0*.36-.39*exp(-((t-.25)/.21)**2)*sin(14*v0)**2
                crown=base.smooth(.37,.47,abs(f))*base.smooth(.59,.51,abs(f))*spine
                rubbing=lap*(.65 if index in POLISHED else .29)+crown*(.235+.115*sin(dx*.011+j))
                val=ash*.55+dirt+stain*1.14+.29*base.smooth(.91,1,abs(f))
                row.append(b.v(point(.001*dx,r,a),(u0+.001*dx,v0+.094*f,base_tone),
                                (shine+rubbing,val,temper+.16*lap)))
            b.patch(prev,row,m['bore'])
            prev=row
    b.emit(col,k,'Hinged inner leaves')

def liner(col,k,m):
    """Fixed liner, interrupted at the shared expansion steps.
    Two pale heat-cycle marks per bay, baked ash just inside each joint.
    """
    b=Batch()
    # x, radius, pale metal, soot. Profile runs against the flow.
    shape=[(0,1.2,.0,.63),(3,2.6,.23,.12),(5,3.25,.36,.08),(10,3.44,.19,.09),
           (15,3.3,.0,.27),(20,2.93,.0,.54),(29,2.2,.04,.45),(42,2.0,.12,.18),
           (60,2.5,.025,.13),(84,2.5,.07,.05),(97,2.55,.21,.06),(103,2.5,.27,.08),
           (117,2.42,.06,.1),(151,2.3,.02,.15),(184,2.45,.0,.23),(239,2.55,.02,.31),
           (301,2.2,.06,.19),(334,2.1,.04,.14),(342,2.55,.25,.14),(346,2.64,.32,.06),
           (349,2.48,.11,.09),(365,2.41,.06,.19),(411,2.0,.03,.25),(470,1.8,.05,.31),
           (494,3.6,.11,.0),(496,4.45,.21,.07),(500,4.48,.1,.13),(503,3.55,.02,.25)]
    for part,(x,r0,r1) in enumerate(((46.843,.585,.578),(46.191,.578,.575))):
        prev=None
        sides=160 if not k else 128
        for d,dr,pale,dirt in shape:
            row=[]
            for i in range(sides+1):
                a=tau*i/sides
                # Stagger seams and just barely ripple the shingle edges.
                flutes=sin(40*a+.08*part)
                creep=sin(15*a+part)+.56*sin(4*a+.012*d+3*k)
                vx=x-LIP-.001*d+.0019*creep
                r=r0+(r1-r0)*d/503-.001*(dr+.35*flutes+.3*sin(21*a+.053*d))
                streak=(.5+.5*sin(20*a+.001*d+.31*part))**4
                tone=.40+.103*sin(6*a+3*k)+.073*sin(31*a)
                row.append(b.v(point(vx,r,a),(vx+1.8*k,a*.581,tone),
                            (pale*(.74+.36*sin(9*a)),dirt+streak*.184,.08+.22*streak)))
            b.patch(prev,row,m['bore'])
            prev=row
    b.emit(col,k,'Heat shields and expansion lips')

def pins(col,k,m):
    """Peened keepers for the lap edges, seen glancing down the inside of
    the petal run. Their axis points inwards. Backing extends under the skin."""
    b=Batch()
    rng=random.Random(SEED+785*k)
    for j in range(N):
        a=(j-.456)*DA
        n=Vector((0,-cos(a),-sin(a)))
        t=Vector((1,0,0))
        for dx in (-.059,-.498):
            rr=.5866 if dx>-.3 else .579
            p=Vector(point(dx,rr,a))
            ring_at(b,p,n,t,[(3.88,-5.3),(3.90,-.4),(3.71,.39),(3.3,.61),(2.85,.71)],
                    m['iron'],10)
            ring_at(b,p,n,t,[(2.96,.48),(2.94,.88),(2.67,1.2),(2.08,1.51),(1.3,1.65)],
                    m['washer' if rng.random()<.43 else 'bronze'],10,True)
    b.emit(col,k,'Lap rivets',False)

def scores(col,k,m):
    """Small grooves through oxide. Two different facets at the cut edges
    pick up the sun and sky independently. Some score fans run off the stock."""
    b=Batch()
    rng=random.Random(SEED+161+k)
    def groove(j,f,r,dr,dt,w,bright=False,lip=False):
        prev=None
        tilt=rng.uniform(-.00087,.00076)
        if lip:
            tilt*=.27
            dr*=.24
        # The tool curls up a thin burr at the exit, feathered at the ends.
        if lip: w=.00039+.42*w
        for i in range(8):
            s=i/7
            row=[]
            radius=r+dr*s
            if radius<.614 or radius>.6339: break
            a=(j+f*.5)*DA+(dt*s+tilt*sin(s*pi))/HUB
            rwidth=w*(.08+1.23*sin(pi*s)**.64)*rng.uniform(.65,1.17)
            if j==0: rwidth*=.78
            rise=(.000626+.731*rwidth if lip else
                  .000638+.000245*sin(pi*s)**.42)
            for q,dx in ((-1,.00051),(-.49,rise),(.26,rise-.000038),(1,.00046)):
                vr=radius+q*rwidth*dt/max(.0005,sqrt(dt*dt+dr*dr))
                va=a-q*rwidth*dr/max(.0005,sqrt(dt*dt+dr*dr))/HUB
                row.append(b.v(point(dx,vr,va)))
            if prev:
                polished=('tin','shim','washer') if j!=0 else ('tin','washer','tin')
                for j0,ma in enumerate(polished if bright else ('shim','abrasion','tin')):
                    b.face((row[j0],row[j0+1],prev[j0+1],prev[j0]),m[ma])
            prev=row
    for kk,j in FANS:
        if k!=kk: continue
        d=rng.choice((-1,1))
        f=rng.uniform(.06,.39)*d
        lean=.50+.41*cos(j*3.952+1.46*k)
        for n in range(rng.randint(4,8)):
            run=rng.uniform(.010,.025)
            groove(j,f+n*.014,.6151+rng.uniform(0,.0028),
                   run*(lean+.049*n)*rng.uniform(.88,1.13),
                   d*run,rng.uniform(.000243,.00057),bright=(n==2))
    for kk,j in SCORES:
        if k!=kk: continue
        groove(j,rng.choice((-.51,.17,.46,.825)),.6338,rng.uniform(-.019,-.009),
               rng.uniform(-.006,.004),rng.uniform(.00037,.00078))
    for kk,j in WIPES:
        if k!=kk: continue
        start=rng.uniform(-.58,-.34)
        sign=rng.choice((1,-1))
        dr=rng.uniform(.0008,.0047)
        margin=(k==0 and j in (2,3,9,12))
        r0=HUB+rng.uniform(-.004,-.0005)
        if margin:
            r0=.63136
            sign=-1
        for i in range(rng.randint(4,8)):
            groove(j,start+rng.uniform(-.10,.14),r0+(.000545 if margin else .00072)*i,
                sign*(dr+.00027*i),rng.uniform(.023,.054),rng.uniform(.00028,.00069),True,margin)
    corner_marks(b,rng,k,m)
    seat_wear(b,k,m)
    used=sorted({i for face in b.faces for i in face})
    remap={old:i for i,old in enumerate(used)}
    b.pts=[b.pts[i] for i in used]
    b.faces=[tuple(remap[v] for v in face) for face in b.faces]
    b.emit(col,k,'Witness marks',False,False)

def seat_wear(b,k,m):
    """Discontinuous crescents left by turned washers, alongside the
    original driver marks. Local coordinates are in the flat of the roll.
    Diameters follow individual seats, with a small off-centre scrape.
    """
    rng=random.Random(SEED+95*k+119)
    first=SEATS[k]+((18,19,21,38) if k==0 else (0,36,39))
    for i in sorted(set(first)):
        j=i//2
        a0=(j+(.33 if i%2 else -.33))*DA
        # Head-centred scuff. A partial arc stops at the tangent, before
        # reaching the rolled edge. Deeper tool slips pick up the sunlight.
        a0+=rng.uniform(-.0009,.00105)
        astart=rng.uniform(-1.17,1.5)+rng.choice((0,pi))
        turns=rng.choice((1,1,2,3))
        start_radius=rng.uniform(.0086,.0093)
        angle=rng.uniform(.56,1.94)
        for t in range(turns):
            arc=angle*rng.uniform(.56,1.)
            level=start_radius+.00072*t
            begin=astart+rng.uniform(-.16,.21)
            prev=None
            width=rng.uniform(.000225,.000472)
            for n in range(11):
                h=sin(n*pi/10)**.5
                th=begin+arc*n/10
                radius=level+.00024*n/10-.00014*cos(6*th)
                row=[]
                for u,x in ((-1,.000394),(-.42,.000751),(.34,.000752),(1,.000411)):
                    rr=radius+width*u*h
                    r=HUB+rr*sin(th)
                    a=a0+rr*cos(th)/HUB
                    if r<.6140 or r>.63385: break
                    row.append(b.v(point(x+.000055*h,r,a)))
                if len(row)<4:
                    prev=None
                    continue
                if prev:
                    for v,mat in enumerate(('bronze','tin','washer')):
                        b.face((prev[v],prev[v+1],row[v+1],row[v]),m[mat])
                prev=row

def corner_marks(b,rng,k,m):
    """The file skips across a rolled corner. Dull furrow and bright burr
    turn from the outer shoulder onto the aft face. Dimensions in mm."""
    for j,pos,count,run in PEENED[k]:
        for i in range(count):
            aim=pos+.01*rng.uniform(-1,1)+.026*i
            w=rng.uniform(.57,1.12)
            reach=run*rng.uniform(.42,1.1)
            depth=rng.uniform(4.9,13.7)
            prev=None
            for x,r,s in ((-2.1,635.75,0),(-.88,635.50,.13),(-.22,635.20,.22),
                          (.28,634.85,.29),(.55,634.41,.34),(.62,633.54,.42),
                          (.62,633.54-.52*depth,.77),(.62,633.54-depth,1)):
                nr=base.smooth(.42,.025,s)
                nx=sqrt(1.-nr*nr)
                row=[]
                a=(j+.5*aim)*DA+.001*(s*reach+.66*sin(s*pi))/.634
                taper=(.042+.97*sin(s*pi)**.64)*w
                for q,h in ((-1,-.16),(-.26,.18),(.15,.67),(1,-.19)):
                    row.append(b.v(point(.001*(x+nx*h*taper),.001*(r+nr*h*taper),
                                         a+q*taper*.001/.634)))
                if prev:
                    for e,ma in enumerate(('iron','shim','tin')):
                        b.face((prev[e],prev[e+1],row[e+1],row[e]),m[ma])
                prev=row


def lever_metal():
    # Drop forged steel, catcher polished on the moving web.
    g=Graph('Forgings')
    p=g.obj()
    face=g.bind(g.node('NewGeometry'),out='Random Per Island')
    grain=g.noise(g.vec('MULTIPLY',p,(.19,1.31,1.18)),76,2.4,.55,.18)
    martensite=g.noise(p,29,2,.64,.07)
    var=g.mad(face,.37,g.mad(grain,.39,g.mul(martensite,.24)))
    finish=g.ramp(var,[(.13,'#3E302A'),(.32,'#57473D'),(.49,'#71655F'),
                    (.68,'#7B7E84'),(.87,'#AEA695')],'Forged skin')
    rough=g.remap(grain,.28,.74,.19,.53)
    n=g.bind(g.node('Bump'),[('Height',martensite),('Distance',.0007),('Strength',.44)])
    return metal(g,finish,rough,.82,n)

def casing(col,k,m):
    """Skirts under the paired actuating rods. They bridge the straight
    facets of the shared blank and return to the dark sleeve in the kerf."""
    b=Batch()
    rng=random.Random(SEED+k+441)
    side=((- .961,-8),(-.959,-2),(-.95,.12),(-.933,.85),(-.866,.74),(-.67,.49),
          (-.36,.32),(-.17,.47),(.0,.78),(.17,.45),(.36,.47),(.67,.49),
          (.866,.62),(.933,.75),(.95,.17),(.959,-2),(.961,-8))
    shape=[(-.759,.687),(-.751,.702),(-.747,.7055),(-.723,.7038),(-.619,.6955),
           (-.582,.69266),(-.573,.69201),(-.383,.67832),(-.299,.67214),(-.237,.66797),
           (-.158,.6619),(-.144,.66044),(-.123,.65931),(-.115,.65839),(-.112,.65746),(-.108,.652)]
    for j in range(N):
        prev=None
        if j==(0 if k else N//2): continue
        tone=.773 if (k,j) in NEW else rng.uniform(.28,.54)
        u,v=rng.random(),rng.random()
        for dx,r in shape:
            row=[]
            for f,dr in side:
                edge=base.smooth(.85,.97,abs(f))
                trace=exp(-((abs(f)-.17)/.11)**2)
                root=base.smooth(.141,.232,-dx)*base.smooth(.687,.58,-dx)
                mark=exp(-((abs(f)-.52)/.174)**2)
                scar=mark*base.smooth(.182,.303,-dx)*base.smooth(.69,.47,-dx)
                oiled=trace*root*(.57+.36*sin(13*u+2*f+13*dx))
                oxid=.06+.20*v+.29*oiled+.17*sin(7*f-12*dx+3*u)
                row.append(b.v(point(dx,r+.001*(dr+.38*scar),DA*(j+f*.5)),
                    (u+dx,v+f*.104,tone),(.018+edge*(.13+u*.108)+scar*.137,
                     .062+.39*edge+.85*oiled+.22*root*mark,oxid)))
            b.patch(prev,row,m['case'])
            prev=row
    b.emit(col,k,'Outer skirts')

def linkages(col,k,m):
    """Webs below shared ribs. Round the cover into two cheeks, taper to a heel,
    and pass a shorter pivot through each shoe. Keep the kerf visible."""
    b=Batch()
    pins=Batch()
    # x, outer radius, half-width, inner radius at the mating shoe.
    shape=((-866,705,15,685),(-862,708,16.5,685),(-839,708.6,16.5,685),
           (-755,712,16.5,689),(-656,716,16.5,693),(-589,718.6,16.5,692),
           (-586,718.9,16.5,690),(-584,718.9,16.1,690),(-581,718.32,14.5,690),
           (-568,717.42,11.9,690),(-552,716.1,9.24,689),(-514,712.79,8.9,687),
           (-349,697.15,8.72,666),(-259,688.6,8.91,662),(-240,687.21,10.2,662),
           (-234,686.79,11.62,662),(-219,685.2,12.48,662),(-207,684.34,12.01,662),
           (-201,682.94,10.85,662),(-197.3,680.8,9.1,662),(-195.8,677.8,8.5,662),
           (-195.5,673.,8.4,662),(-196.5,666.8,8.1,662))
    for j in range(N):
        prev=None
        a=j*DA
        # In the tight gap between the two ducts, the existing shared shoe
        # occupies the full clearance. Do not thicken either side there.
        if j==(0 if k else N//2): continue
        relief=(k==1 and j==N//2)
        for dx,r,w,rfoot in shape:
            if relief: r=min(r,707.85)
            row=[]
            swage=base.smooth(-566,-512,dx)*base.smooth(-230,-293,dx)
            # Two raised lands with a shallow recess along the upper face.
            for width,radius in ((-w-.82,rfoot),(-w,r-4.7),(-w+.28,r-2.23),
                    (-w+1.16,r-.73),(-w+2.4,r+.21),(-w+3.5,r+swage*1.92),
                    (-w+5.2,r+swage*.58),(0,r+.13),(w-5.2,r+swage*.58),(w-3.5,r+swage*1.92),
                    (w-2.4,r+.21),(w-1.16,r-.73),(w-.28,r-2.23),(w,r-4.7),(w+.82,rfoot)):
                row.append(b.v(point(.001*dx,.001*radius,a+width/r)))
            b.patch(prev,row,m['lever'])
            prev=row
        # Dog-legged foot at the end of the link. Attach the cheek to a
        # dark sliding shoe instead of leaving an unsupported square bar.
        prev=None
        for dx,width,h in ((-307,14,-4),(-296,15.4,.8),(-268,15.34,1.6),(-238,16.1,2.2),
                (-223,17.9,2.5),(-199,17.7,2.6),(-190,15.9,2.1),(-187,14,.72),(-186,10,-3)):
            r=659.+(-dx-115)*.074
            row=[]
            for f,dh in ((-1,-5),(-1,-1.3),(-.94,-.38),(-.88,0),(0,.08),(.88,0),(.94,-.38),(1,-1.3),(1,-5)):
                row.append(b.v(point(.001*dx,.001*(r+h+dh),a+width*f/r)))
            b.patch(prev,row,m['bronze' if j%7==1 else 'iron'])
            prev=row
        axis=Vector((0,cos(a),sin(a)))
        # Heel stop with a small recessed centre, dark except at the upper edge.
        boss=Vector(point(-.196,.6745,a))
        face=Vector((1,0,0))
        ring_at(pins,boss,face,axis,[(5.,-2.),(5.1,1.1),(4.6,1.75),(3.7,1.9),(3.1,1.12)],
                m['lever' if j%5 else 'bronze'],10)
        ring_at(pins,boss,face,axis,[(3.19,.59),(3.04,1.28)],m['black'],8,True)
        centre=Vector(point(-.223,.68545, a))
        ring_at(pins,centre,axis,Vector((1,0,0)),
              [(7,-1.25),(7.1,.93),(6.65,1.44),(5.1,1.45),(4.84,1.05)],m['bronze'],12)
        ring_at(pins,centre,axis,Vector((1,0,0)),
              [(4.86,.54),(4.7,1.68),(4.4,2.05),(3.85,2.18)],m['washer'],8,True)
        # Hinge pins on the flanks of the forward boss.
        for side in (-1,1):
            pin_axis=Vector((0,-side*sin(a),side*cos(a)))
            pos=Vector(point(-.579,.6985 if relief else .706,a))+pin_axis*.014
            ring_at(pins,pos,pin_axis,axis,[(10.75,-6),(10.95,3.17),(10.61,4.14),(8.52,4.35),(8.30,5.57),
                    (7.9,6.76),(6.12,7.1),(5.39,6.36)],m['lever'] if (j+side)%4 else m['washer'],10,True)
    b.emit(col,k,'Operating yokes',False)
    pins.emit(col,k,'Rib pivot ends',False)

def buttons(col,k,m):
    """Tuck the paired outer button heads into a shallow, chamfered counterbore."""
    b=Batch()
    for j in range(N):
        for s in (-.33,.33):
            a=(j+s)*DA
            v=Vector((0,cos(a),sin(a)))
            n=(v+Vector((.209,0,0))).normalized()
            t=Vector((0,-sin(a),cos(a)))
            p=Vector(point(-.067,.654,a))
            ring_at(b,p,n,t,[(13.55,-6.8),(13.23,-.12),(12.75,.11),(11.5,.32)],
                    m['iron'],12)
            ring_at(b,p,n,t,[(11.98,.12),(11.8,.81),(11.3,1.48),(10.84,1.66),(8.1,1.73),
                   (7.48,1.4),(7.02,.54)],m['washer' if (k,j) in POLISHED else 'bronze'],12,True)
    b.emit(col,k,'Button head swages',False)

def shoulders(col,k,m):
    """Two spring-loaded stepped shoulders with curled rims. The narrowest
    diameter remains well outside the line of sight to the flameholder."""
    b=Batch()
    clips=Batch()
    rng=random.Random(SEED+83*k)
    for layer,(x,rr) in enumerate(((46.972,.574),(46.315,.565))):
        prev=None
        profile=[(0,12.3,.03,.57),(2.5,8,.11,.23),(8,1.66,.47,.04),
            (10,0,.56,.06),(11.7,-.82,.35,.12),(14.6,-1.14,.19,.34),
            (21,-1.25,.10,.17),(21.8,-1.48,.24,.19),(22.4,-2.24,.46,.04),
            (23.3,-2.96,.62,.02),(25.1,-3.43,.34,.09),(33.6,-3.48,.14,.29),
            (36,-2.72,.2,.16),(36.9,-1.68,.10,.35),(45,-1.5,.06,.49),
            (82,-1.28,.13,.25),(86,-1.08,.15,.24),(92,1.61,.03,.18),(124,12.5,.04,.57)]
        for dx,rad,polish,carbon in profile:
            row=[]
            n=160 if k==0 else 128
            for i in range(n+1):
                a=tau*i/n
                r=rr+.001*rad
                a0=a+layer*DA*.5
                q=x-LIP-.001*dx
                radius=r+.0002*sin(6*a+.19*layer)
                row.append(b.v(point(q,radius,a0),(a*rr,q-.001*rad,.59+.125*sin(6*a+2*k)),
                                      (polish,carbon,.13)))
            b.patch(prev,row,m['edge'])
            prev=row
        # A half pitch stagger between the spring retaining tabs at the two steps.
        for j in range(N):
            a=(j+layer*.5+.494)*DA
            width=rng.uniform(.020,.022)
            prev=None
            for dx,dr,w in [(8,6,.81),(9,.87,.96),(15,-1.54,1),(20,-3.7,1),
                            (27,-4.9,1),(37,-5.23,1),(61,-3.17,1),(65,-2,.9),(69,.1,.85)]:
                row=[]
                for f,h in [(-1,3),(-1,.77),(-.89,.1),(-.79,0),(.79,0),(.89,.11),
                            (1,.77),(1,3)]:
                    row.append(clips.v(point(x-LIP-.001*dx,rr+.001*(dr+h),a+w*width*f)))
                clips.patch(prev,row,m['iron' if (j,k) not in POLISHED else 'bronze'])
                prev=row
    b.emit(col,k,'Liner joint steps')
    clips.emit(col,k,'Refractory keepers',False)


def throat(col,k,m):
    """Back wall of the deep recess. Short radial guide webs disappear in the
    dark haze, behind the existing shared flameholder and its ten struts.
    Only their receding edges catch the orange return.
    """
    b=Batch()
    origin=-LIP+45.192
    rings=[(.0,.147),(.028,.135),(.038,.133),(.087,.102),(.163,.078),
           (.217,.054),(.222,.049),(.224,.037),(.232,.034),(.244,.017),(.246,.011)]
    prev=None
    for xx,r in rings:
        row=[b.v(point(origin+xx,r,tau*j/64)) for j in range(64)]
        b.patch(prev,row,m['iron' if xx in (.038,.224) else 'black'],True)
        prev=row
    b.face(row,m['iron'])
    for j in range(BAFFLES):
        a=tau*(j+.5*k)/BAFFLES
        prev=None
        for z,r in ((.016,.127),(.04,.145),(.046,.183),(.056,.217),(.054,.252)):
            row=[]
            for x,w in ((0,.051),(-.002,.043),(-.008,.024),(-.014,-.019),(-.017,-.051)):
                row.append(b.v(point(origin+z+x,r,a+w+1.14*r+.036*cos(r*29))))
            b.patch(prev,row,m['iron' if j%5 else 'slot'])
            prev=row
    # Dark seal at the housing.
    ring_at(b,Vector((origin+.028,0,0)),Vector((1,0,0)),Vector((0,1,0)),
            [(252,2),(249,6),(244,8),(238,9),(236,8),(235,3)],m['iron'],96)
    b.emit(col,k,'Guide webs in deep shadow',False)


def flameholder(col,k,m):
    """Return on the inner wall of the shared gutter. The stays are caught
    between a pressed foot and two curved straps. Everything stays behind
    the reheat, inside the ten spoke shadows. Details are reconstructed."""
    b=Batch()
    rng=random.Random(SEED+542+k)
    xx=45.721-LIP
    flared=m['gutter']
    # Wrapped rim on the inner side of the existing flameholder.
    section=[(-26,311),(-7,306),(9,308),(12,311),(13,318),(11,321),
             (2,322),(1,333),(6,336),(7,342),(4,344),(-37,347)]
    prev=None
    sides=140 if k==0 else 110
    for i,(dx,r) in enumerate(section):
        row=[]
        for j in range(sides):
            a=tau*j/sides
            roll=.0009*sin(a*11+2*k)+.00077*sin(a*4.)
            row.append(b.v(point(xx+.001*dx+roll,r*.001+roll*.64,a)))
        b.patch(prev,row,flared if i in (2,3,4,5,8,9,10) else m['black'],True)
        prev=row
    for j in range(10):
        a=j*tau/10
        prev=None
        s=rng.uniform(.91,1.07)
        for rad,dx,w in ((309,11,30),(312,16,30),(318,16,28),(334,12,21),(350,11,13),
                            (366,8,10),(404,5,7.5),(461,3,7.5),(477,7,9),(503,13,17),
                            (514,13,19),(523,1,20)):
            row=[]
            for v,d in ((-1,-17),(-1,-2),(-.75,0),(0,1),(.75,0),(1,-2),(1,-17)):
                row.append(b.v(point(xx+.001*(dx+d),.001*rad,a+s*w*v/rad)))
            b.patch(prev,row,flared if rad<350 else (m['iron'] if rad>477 else m['black']))
            prev=row
        for v in (-1,1):
            pos=Vector(point(xx+.0154,.317,a+.053*v))
            ring_at(b,pos,Vector((1,0,0)),Vector((0,1,0)),[(5.4,-2),(5.2,1),(4.6,2)],m['bronze'],8,True)
    b.emit(col,k,'Flameholder return and saddles',False)


def nicks(col,k,m):
    b=Batch()
    slots=base.jet('Starboard.Lip.Slots').data
    rng=random.Random(SEED+k-12)
    for j in SEATS[k]:
        index=HEADS_PER_PIPE*(1-k)+j
        p=slots.polygons[(index+1)*SLOT_FACES-1]
        points=[slots.vertices[i].co-Vector(PIPES[k]) for i in p.vertices]
        u=(points[1]-points[0]).normalized()
        v=(points[3]-points[0]).normalized()
        n=Vector((1,0,0))
        # Raised burr along the driving side and nick across one edge.
        for side in (-1,1):
            origin=points[0] if side==-1 else points[2]
            lift=.000815 if (k,j) in BURRS else .00056
            span=rng.uniform(.0013,.0039)
            prev=None
            for i in range(5):
                a=i/4
                row=[]
                for offset,h in ((-.00035,-.00029),(-.00010,lift),(.000125,.00047),(.000493,-.00008)):
                    row.append(b.v(tuple(origin-side*a*span*u+side*v*offset+n*(h-.00019*(2*a-1)**2))))
                b.patch(prev,row,m['tin'])
                prev=row
    b.emit(col,k,'Rolled driver burrs',False,False)


def film_cooling(col,k,m):
    # The hood protects a shallow slot from direct flow. A narrow witness
    # around the stamped opening is burnished before the surrounding liner.
    rng=random.Random(SEED+383+k)
    b=Batch()
    for layer,(x,r0) in enumerate(((46.750,.58109),(46.095,.57487))):
        for j in range(N):
            for i in range(LOUVRES):
                a=(j-.46+(i+.5)*.91/LOUVRES+layer*.25)*DA
                half=.019+rng.uniform(-.001,.0013)
                h=rng.uniform(.0041,.0069)
                x0=x-LIP+rng.uniform(-.0006,.0006)
                # Section across the slot and along the gas path.
                rows=[]
                for dx,depth,w in ((.001,.10,.93),(.0,.63,1.),(-.0012,1.,1.),(-.011,.77,1.),
                                   (-.028,-.28,.82)):
                    row=[]
                    for f,d in ((-1.07,-.36),(-.94,.74),(-.74,1.),(.74,1.),(.94,.74),(1.07,-.36)):
                        row.append(b.v(point(x0+dx,r0-h*(depth if abs(f)<.9 else depth*d)-dx*.001,a+half*f*w)))
                    rows.append(row)
                for q,ma in enumerate(('black','abrasion','iron','iron')):
                    metal=m[ma]
                    if q==1 and rng.random()<.32: metal=m['bronze']
                    b.patch(rows[q],rows[q+1],metal)
    b.emit(col,k,'Liner film slots',False,False)


def fairing_material():
    g=Graph('Flash shield')
    p=g.obj()
    long=g.vec('MULTIPLY',p,(.31,1.4,1.62))
    scale=g.noise(p,6.2,4,.62,.23)
    scratches=g.noise(long,65,2,.55)
    film=g.noise(long,19,3,.57,.2)
    tone=g.mad(scale,.68,g.mul(film,.32))
    colour=g.ramp(tone,[(.17,'#332D2E'),(.36,'#514744'),(.5,'#635E5E'),(.62,'#717176'),(.81,'#8C867C')],
                  'Aft heat stain')
    rough=g.mad(film,.284,g.mad(scratches,.25,.238))
    colour=g.scale(colour,.56)
    normal=g.bind(g.node('Bump'),[('Height',scratches),('Distance',.00051),('Strength',.65)])
    return metal(g,colour,rough,.79,normal)

def fairings(m):
    # Only material assignments on the aft cheek and grilles of the existing
    # starboard object. Keep the mixed-section transition to the wing intact.
    mesh=base.jet('Starboard.OlympusPair').data
    slots={}
    for key in ('iron','black','casework'):
        slots[key]=len(mesh.materials)
        mesh.materials.append(m[key])
    for face in mesh.polygons:
        if face.center.x<45.19 or face.center.x>46.876: continue
        vs=[mesh.vertices[i].co for i in face.vertices]
        a=min(v.x for v in vs)
        if a<45.19: continue
        if any(abs(a-x)<.00005 for x in (45.28,46.271,46.704)):
            face.material_index=slots['casework']
            continue
        zc=PIPES[1 if face.center.y<5.6 else 0][2]
        if abs(face.center.z-zc)>.719 and 45.30<=a<=46.40:
            face.material_index=slots['iron' if face.normal.x>-.5 else 'black']


def cheek_join(col,k,m):
    # Follow shared's actual polygonal section. The geometry of the cheek
    # changes from round to a rounded rectangle here, ahead of the hinges.
    mesh=base.jet('Starboard.OlympusPair').data
    _,y,z=PIPES[k]
    b=Batch()
    x0=46.704
    def section(station):
        return [v.co-Vector(PIPES[k]) for v in mesh.vertices
                if abs(v.co.x-station)<.00001 and abs(v.co.y-y)<.7]
    before,edge,after=map(section,(46.271,x0,46.858))
    assert len(before)==len(edge)==len(after)==40
    def along(i,dx,rise):
        a=edge[i]
        if dx<=0:
            pos=a.lerp(before[i],-dx/(x0-46.271))
        else:
            pos=a.lerp(after[i],dx/(46.858-x0))
        n=Vector((0,pos.y,pos.z)).normalized()
        return pos+n*rise
    prev=None
    for dx,dr,ma in ((-.011,.0002,'iron'),(-.008,.0014,'iron'),(-.006,.0015,'bronze'),
                     (-.004,.00045,'black'),(.003,.00048,'black'),(.004,.0016,'washer'),
                     (.007,.00158,'iron'),(.009,.00035,'iron')):
        row=[b.v(tuple(along(i,dx,dr))) for i in range(len(edge))]
        b.patch(prev,row,m[ma],True)
        prev=row
    # Retained screws on the two accessible arcs between grilles.
    for i in (0,1,2,3,6,7,8,10,11,12,13,16,17,18,28,31)[:CHEEK_FIXINGS]:
        p=along(i,-.035,.00012)
        t=(along((i+1)%40,-.035,0)-along(i-1,-.035,0)).normalized()
        n=t.cross(along(i,-.034,0)-p).normalized()
        u=n.cross(t)
        ring_at(b,p,n,u,[(7.9,-1.75),(7.73,.13),(7.17,.82),(6.63,.99),(5.56,.77)],
                m['iron' if (i+k)%4 else 'bronze'],10,True)
    b.emit(col,k,'Fixed cheek joints',False)

def grille_aprons(col,k,m):
    # The rear lips of the upper and lower grille frames project just
    # beyond the turning section. Form the trailing edge around a gasket.
    b=Batch()
    for side in (-1,1):
        prev=None
        for dx,dz,material in ((-.014,34,'black'),(-.001,34,'iron'),(.0011,33,'bronze'),
                  (.0018,32,'iron'),(.0019,27,'iron'),(.0019,20,'iron'),(.002,18,'black'),
                  (.002,11,'black'),(.0019,9,'iron'),(.0019,-1,'iron'),(.0019,-26,'iron'),
                  (.0012,-30,'iron'),(.0,-31,'black')):
            x=46.3745+dx-LIP
            row=[b.v((x,offs*side,side*(.739+.001*dz))) for offs in (-.663,-.66,.66,.663)]
            b.patch(prev,row,m[material])
            prev=row
        for i in range(GRILLE_FIXINGS):
            p=Vector((46.3765-LIP,(i-.5*(GRILLE_FIXINGS-1))*.163,.737*side))
            ring_at(b,p,Vector((1,0,0)),Vector((0,1,0)),[(7.91,-1.81),(7.81,.5),(7.06,.99),
                    (6.83,1.2),(5.75,1.14)],m['iron' if i%3==1 else 'bronze'],10,True)
    b.emit(col,k,'Cascade trailing rails',False)

def build():
    col=base._collection('RIM')
    m=finishes()
    m['casework']=fairing_material()
    fairings(m)
    screws(m)
    for k in range(len(PIPES)):
        reheat(k)
        currents(col,k)
        outer_edges(col,k,m)
        seats(col,k,m)
        leaves(col,k,m)
        liner(col,k,m)
        pins(col,k,m)
        scores(col,k,m)
        nicks(col,k,m)
        casing(col,k,m)
        linkages(col,k,m)
        buttons(col,k,m)
        shoulders(col,k,m)
        throat(col,k,m)
        flameholder(col,k,m)
        film_cooling(col,k,m)
        cheek_join(col,k,m)
        grille_aprons(col,k,m)
    holder()
