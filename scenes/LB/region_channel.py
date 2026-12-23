"""Spray off the refractory and the two-way turn, scene B.

Mist and short, still attached water threads. APRON has the solid heads and refractory,
LIFE the coarse drops. JETS brings the fire down to the metal. The hot gas
continues inside the cut to the discharge planes of SOUTH and NORTH.
"""
import math
import random
from types import FunctionType, SimpleNamespace

import numpy as np
import bpy
import base
import gas
import shared as s

ID = 'CHANNEL'
HEAD_COUNT, OUTLET_COUNT = 34, 2
WATER_SEED, EXHAUST_SEED = 395061, 395062
RIM_Z = base.APRON_Z
FLOOR_Z = base.GRADE
WALL = base.TRENCH[0] / 2
TOP = -8.35
MOUTHS = base.MOUTHS
TURN = -4.31
MIST_RES, TURN_RES, LONG_RES = 263, 158, 284
MIST_WEIGHT = .43
FILM_SEED = 39116
# A little family of torn threads on each wetted lip. Only the largest
# few near the east side of the crest can subtend two pixels.
GROUPS = ((1,2),(2,3),(3,2),(4,4),(5,5),(6,5))
RINGS, SIDES = 15, 6
# Linear drag on the wet sheets, gravity is explicit. The mass breaks up
# into droplets at the ragged ends and into the mist in the gas solve.
DRAG = 2.9


# Indices are west 0..16, east 17..33. Imperfect coverage of each bank,
# strongest at the lips of the eroded patches. Facing pairs do not match.
OVERLAPS = {2:.105, 6:.145, 9:-.129, 20:-.105, 24:.154, 29:-.137}
GAPS = (3, 13, 21, 32)
SEAMS = (4, 10, 28)
# Re-atomisation, seven local hits on the centre few decimetres of the V.
# East, north, tangent and speed. Use the actual profile for the contact Z.
REBOUND = (
    (-6.91, .24, (1., -.22, .41), 7.7),
    (-5.62,-.49, (.57, -.26, .52), 5.4),
    (-3.17,-.12, (.45, .64, .28), 4.9),
    (-.68, .30, (-.36, .63, .17), 3.95),
    (2.33,-.33, (-.8, -.33, .52), 5.3),
    (5.28, .16, (-1., -.36, .31), 8.1),
    (6.83,-.20, (-1., -.05, .34), 7.5),
)
# Brief, stronger glancing splashes associated with the same impacts.
# (Return, T, duration in seconds, tangent, atomised velocity m/s)
SPATES = (
    (6,-6.81,.37,(-.44,-.78,.44),10.8),
    (5,-6.42,.45,(-.34,.61,.37),9.3),
    (4,-6.13,.35,(-.18,-.95,.40),12.1),
    (6,-5.87,.39,(-.83,.31,.52),9.7),
    (5,-5.50,.28,(-.44,-.62,.48),11.3),
    (4,-5.23,.41,(.44,.86,.31),10.5),
    (6,-4.92,.36,(-.18,-.92,.47),9.4),
    (5,-4.50,.46,(-.75,.81,.17),8.3),
)
# Outgoing smoke near the two heels, broken by slugs of burning gas.
# Coordinates are (east, north, height above invert).
FOLDS = ((-4.,-12.,4.7),(4.9,-14.,4.1),(.5,12.,4.4),
         (5.1,15.,3.7),(-5.4,16.,4.0))
HOT_SPOTS = ((-3.4,-3.78,11.8),(.56,-2.6,12.3),(3.34,-4.12,11.35),
             (3.46,3.94,11.61),(-2.7,3.21,12.07))
EDGES = ((-6.8,-7.6),(6.65,-9.4),(-6.1,8.),(6.25,11.5))


def _bake(kind, modify, **options):
    """Run shared.launch_gas with a local source adjustment before simulation.

    The shared presets expose solver overrides but build their source lists
    internally. Give just this call a private gas adapter. All preset timings,
    units and obstacle evaluation stay in the common code. No changes to
    shared, gas or the scene's other packages.
    """
    def simulate(name, box, sources, **kw):
        modify(sources)
        # The five engines are still pinned down throughout S2--4. Only the
        # thrust-stage collider has a constraint. Snapshot its actual matrix
        # and linked mesh so a cache hit doesn't step the entire production
        # rig two hundred times just to record an identical matrix.
        still = []
        try:
            collisions = list(kw['obstacles'])
            for i,ob in enumerate(collisions):
                if ob.constraints and base.T(kw['frames'][1]) < base.RELEASE:
                    proxy = bpy.data.objects.new('CHANNEL_Static stage',ob.data)
                    still.append(proxy)
                    kw['collection'].objects.link(proxy)
                    proxy.hide_render = True
                    proxy.matrix_world = ob.matrix_world.copy()
                    collisions[i] = proxy
            kw['obstacles'] = tuple(collisions)
            return gas.simulate(name, box, sources, **kw)
        finally:
            for ob in still:
                bpy.data.objects.remove(ob, do_unlink=True)
    adapter = SimpleNamespace(opening=gas.opening, simulate=simulate)
    fn = s.launch_gas
    preset = FunctionType(fn.__code__, dict(fn.__globals__, _gas=lambda: adapter),
                          fn.__name__, fn.__defaults__, fn.__closure__)
    preset.__kwdefaults__ = fn.__kwdefaults__
    name = f'{ID}_{base.SID}_{kind}'
    root = preset(name, kind=kind, obstacles=base.SOLIDS, stack=base.STACK,
                  collection=base.package(ID), hold=True, **options)
    return root


def face_height(y):
    for (a,h0),(b,h1) in zip(base.WEDGE_PROFILE, base.WEDGE_PROFILE[1:]):
        if abs(y) <= b:
            return FLOOR_Z + h0 + (h1-h0)*(abs(y)-a)/(b-a)
    return FLOOR_Z + base.WEDGE_PROFILE[-1][1]


def head_banks(src):
    assert len(src) == len(base.SPRAY_HEADS) == HEAD_COUNT
    rng = random.Random(WATER_SEED)
    for i,(head,(x,y,z)) in enumerate(zip(src,base.SPRAY_HEADS)):
        inward = -math.copysign(1.,x)
        pitch = -.46 + rng.uniform(-.065,.065)
        yaw = rng.uniform(-.036,.036) + OVERLAPS.get(i,0.)
        speed = 17. * rng.uniform(.92,1.09)
        amount = rng.uniform(.39,.58)
        if i in GAPS:
            pitch -= .32
            amount *= .42
        if i in SEAMS:
            speed *= .66
        if abs(y) < 2.0:
            pitch *= .57
        head.update(at=(x,y,z), direction=(inward,yaw,pitch), speed=speed,
                    smoke=amount, spread=rng.uniform(.17,.32))
    # These are secondary returns of the wall spray off the rough refractory.
    # Short, shallow and oblique. They share the wind and the collision field.
    for x,y,d,v in REBOUND:
        src.append(gas.source((x,y,face_height(y)+.14),.29, speed=v, direction=d,
                              smoke=rng.uniform(.21,.34), heat=-.08, spread=.43,
                              start=base.frame_at(-9.78), ramp=.35*base.SLOW))
    for site,t,duration,d,v in SPATES:
        x,y,_,_ = REBOUND[site]
        src.append(gas.source((x-.22,y*.7,face_height(y)+.18),.284,
                              speed=v, direction=d, smoke=rng.uniform(.34,.57),
                              heat=-.14, spread=.49, start=base.frame_at(t),
                              ramp=.066*base.SLOW, stop=base.frame_at(t+duration)))
    # Incoming gas begins to shear mist off the crest towards both outlets.
    for side in (-1,1):
        src.append(gas.opening((0.,side*1.08,RIM_Z+.84),(9.8,1.28),26.,
                   (0.,side,-.66),smoke=.0001,heat=0.,spread=.135,
                   start=base.frame_at(TURN-.13),ramp=.46*base.SLOW))


def outlets(src):
    assert len(src) == OUTLET_COUNT
    rng = random.Random(EXHAUST_SEED)
    for main,side in zip(tuple(src),(-1,1)):
        main.update(at=(0.,side*10.,FLOOR_Z+7.91), size=(15.12,8.31),
                    direction=(.014*side,side,-.08), speed=136.,
                    core=.72, spread=.195, ramp=1.05*base.SLOW)
        # A high shear layer curves into the main stream on each face.
        x = .61 if side < 0 else -.46
        src.append(gas.opening((x,side*4.42,RIM_Z-2.19),(10.71,3.56),
                   86.,(.058*side,side,-.53), smoke=.46, fuel=.81,
                   heat=2.1,spread=.29,core=.55,
                   start=base.frame_at(TURN),ramp=1.12*base.SLOW))
    for points,diameter,speed,fuel,density,drop in (
            (FOLDS,2.98,82.,0.,.9,-.05),
            (HOT_SPOTS,2.18,81.,.96,.33,.047)):
        for x,y,h in points:
            side = math.copysign(1.,y)
            src.append(gas.source((x,y,FLOOR_Z+h),diameter*.5,
                speed*rng.uniform(.87,1.07),(rng.uniform(-.15,.16),side,drop),
                smoke=density,fuel=fuel,heat=1.85 if fuel else .42,
                spread=.37,flicker=.29,
                start=base.frame_at(TURN+rng.uniform(.01,.26)),
                ramp=rng.uniform(.65,1.16)*base.SLOW))
    # Cold air entrained over the wall. It breaks the outer seam of the roll.
    for x,y in EDGES:
        src.append(gas.opening((x,y,RIM_Z+.32),(2.57,2.51),21.,
                (-x*.1,math.copysign(1.,y),-.32),heat=.07,smoke=.0001,
                core=.43,spread=.33,start=base.frame_at(TURN+.076),ramp=.75*base.SLOW))
    # Measured transit at 64 fps was too long with the stock settings.
    # Mantaflow time_scale already takes out the overcrank. Compensate
    # the inflow speed for the preset's additional division by slow.
    for source in src:
        source['speed'] *= base.SLOW


class FlowLook:
    """Weight the actual VDB fields at the interfaces with the other domains."""
    def __init__(self, mat):
        self.mat = mat
        nt = mat.node_tree
        self.new, self.link = nt.nodes.new, nt.links.new
        self.pv = next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
        # The Principled node multiplies by this attribute. gas.material
        # already reads the field once, preserve the thin spray at its edges.
        self.pv.inputs['Density Attribute'].default_value = ''
        self.absorb = next((n for n in nt.nodes if n.type=='VOLUME_ABSORPTION'),None)
        geo = self.new('ShaderNodeNewGeometry')
        xyz = self.new('ShaderNodeSeparateXYZ')
        self.link(geo.outputs['Position'],xyz.inputs[0])
        self.x,self.y,self.z = xyz.outputs
        self.u = self.math('ABSOLUTE',self.x)
        self.v = self.math('ABSOLUTE',self.y)

    def math(self,op,*terms):
        n = self.new('ShaderNodeMath')
        n.operation = op
        for i,t in enumerate(terms):
            if isinstance(t,(float,int)):
                n.inputs[i].default_value = t
            else:
                self.link(t,n.inputs[i])
        return n.outputs[0]

    def scale(self,sock,*args):
        value = sock.links[0].from_socket
        for term in args:
            value = self.math('MULTIPLY',value,term)
        self.link(value,sock)

    def span(self,sock,low,high,a,b):
        n = self.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHERSTEP'
        self.link(sock,n.inputs[0])
        for i,val in enumerate((low,high,a,b),1):
            n.inputs[i].default_value = val
        return n.outputs[0]

    def key(self,name,series):
        n = self.new('ShaderNodeValue')
        n.name = n.label = name
        for t,value in series:
            n.outputs[0].default_value = value
            n.outputs[0].keyframe_insert('default_value',frame=base.frame_at(t))
        return n.outputs[0]

    def trim(self,*factors):
        mask = factors[0]
        for f in factors[1:]:
            mask = self.math('MULTIPLY',mask,f)
        self.scale(self.pv.inputs['Density'],mask)
        if self.absorb:
            self.scale(self.absorb.inputs['Density'],mask)
            self.scale(self.pv.inputs['Emission Strength'],mask)


def mist_look():
    mat = s.exhaust_material('CHANNEL_S2','deflector',density=2.15,anisotropy=.58)
    g = FlowLook(mat)
    mass = g.pv.inputs['Density'].links[0].from_socket
    # The incoming plume flashes fine droplets to transparent vapour.
    # Keep the cold mass until the first arrivals, then reduce its optical
    # thickness as the VDB downwash starts. No light in the water itself.
    water = g.key('Liquid fraction', ((-4.90,1.),(-4.565,.53),
                                      (TURN,.34),(-3.99,.24)))
    # Resolve the individual entrainment lobes of the crossing jets.
    # Concentrate light in dense spray. Leave the optical path through
    # the atomised upper fringe mostly open to the far pedestal.
    clumps=g.span(mass,.315,.915,.09,2.05)
    g.scale(g.pv.inputs['Density'],clumps,MIST_WEIGHT,water)
    g.trim(g.span(g.z,RIM_Z+.64,RIM_Z+2.6,1.,0.),
           g.span(g.u,WALL-.4,WALL,1.,0.),
           g.span(g.v,14.9,17.8,1.,0.),
           g.span(g.z,RIM_Z-3.84,RIM_Z-2.61,0.,1.))
    return mat


def turn_look(close):
    mat = s.exhaust_material('CHANNEL_EMIT_'+base.SID,'trench',
          density=.57,flame_density=.23,flame_gamma=1.27,emission=61.,
          anisotropy=.34,edge=(1.,.15,.018),heart=(1.,.76,.284))
    g = FlowLook(mat)
    shade = g.new('ShaderNodeMixRGB')
    shade.inputs[1].default_value = (.029,.018,.012,1.)
    shade.inputs[2].default_value = (.424,.311,.172,1.)
    g.link(g.span(g.z,FLOOR_Z+2.,RIM_Z+.7,0.,1.),shade.inputs[0])
    g.link(shade.outputs[0],g.pv.inputs['Color'])
    # The power rises through the ignition transient. The leading, fuel-rich
    # edge is orange. Concentrated hot flow goes white under the housing.
    color = g.pv.inputs['Emission Color']
    tint = g.new('ShaderNodeMixRGB')
    tint.blend_type = 'MULTIPLY'
    g.link(color.links[0].from_socket,tint.inputs[1])
    tint.inputs[2].default_value = (1.,.195,.066,1.)
    g.link(g.key('Fuel rich',((TURN,1.),(-3.93,1.),(-3.68,.78),
               (-3.43,.42),(-3.12,.06),(-2.54,0.))),tint.inputs[0])
    g.link(tint.outputs[0],color)
    g.scale(g.pv.inputs['Emission Strength'],g.key('Combustion',
            ((TURN,0.),(-4.11,.006),(-3.96,.024),(-3.78,.068),(-3.6,.17),
             (-3.17,.87),(-2.5,1.),(base.OK,1.3))))
    edges = [g.span(g.z,RIM_Z+1.05,TOP,1.,0.), g.span(g.u,WALL-1.31,WALL,1.,0.)]
    if close:
        edges.append(g.span(g.v,13.,18.5,1.,0.))
    else:
        # These mounts barely see over the near parapet. Above it, cool
        # entrained air peels away first. Dense eddies can carry the hot
        # interface higher. Use only the transported fields, also for the
        # warm knots and cooler smoke under the optically thin upper skin.
        grids={n.attribute_name:n.outputs['Fac'] for n in mat.node_tree.nodes
               if n.type=='ATTRIBUTE'}
        soot,fire,heat=(grids[k] for k in ('density','flame','temperature'))
        feed=g.math('MAXIMUM',soot,g.math('MULTIPLY',fire,.8))
        broken=g.span(feed,.125,.66,1.21,0.)
        height=g.math('ADD',g.z,broken)
        shear=g.span(height,TOP-1.58,TOP,1.,0.)
        # Fine condensate bridges the edges of detached rolls.
        edges[0]=g.math('MULTIPLY_ADD',shear,.78,g.math('MULTIPLY',edges[0],.22))
        # Concentration contrast across the turbulent boundary layer.
        rind=g.span(soot,.14,.51,.47,1.47)
        g.scale(g.pv.inputs['Density'],rind)
        # Soot in the weakly reacting flanks absorbs short wavelengths.
        skin=g.new('ShaderNodeMixRGB')
        skin.blend_type='MULTIPLY'
        skin.inputs[2].default_value=(.71,.50,.32,1.)
        g.link(g.span(heat,1.12,2.33,1.,0.),skin.inputs[0])
        g.link(tint.outputs[0],skin.inputs[1])
        g.link(skin.outputs[0],color)
        dye=g.new('ShaderNodeMixRGB')
        dye.inputs[1].default_value=(.077,.050,.034,1.)
        g.link(shade.outputs[0],dye.inputs[2])
        g.link(g.span(heat,.69,2.14,0.,1.),dye.inputs[0])
        g.link(dye.outputs[0],g.pv.inputs['Color'])
        ember=g.span(heat,1.03,2.19,.48,1.14)
        g.scale(g.pv.inputs['Emission Strength'],ember)
        edges += [g.span(g.y,MOUTHS[0],MOUTHS[0]+1.85,0.,1.),
                  g.span(g.y,MOUTHS[1]-2.4,MOUTHS[1],1.,0.)]
    g.trim(*edges)
    return mat


def wet_glass():
    m=bpy.data.materials.new("CHANNEL_Aerated water")
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(.78,.84,.86,1.)
    bs.inputs['IOR'].default_value=1.333
    # Air caught in the lamellae whitens their roughest edges. A little
    # inter-stream variation separates the splash from the solid chips.
    nt=m.node_tree
    wet=nt.nodes.new('ShaderNodeNewGeometry')
    wet.location=(-920.,220.)
    air=nt.nodes.new('ShaderNodeAttribute')
    air.attribute_name='CHANNEL_Entrained'
    air.location=(-915.,-90.)
    mix=nt.nodes.new('ShaderNodeMath')
    mix.operation='MULTIPLY_ADD'
    mix.location=(-670.,120.)
    # Surface fraction of aerated water along the ribbon plus its own
    # small base fraction. Thinnest reaches show clear and reflective.
    nt.links.new(wet.outputs['Random Per Island'],mix.inputs[0])
    mix.inputs[1].default_value=.23
    nt.links.new(air.outputs['Fac'],mix.inputs[2])
    for i,(sock,a,b) in enumerate((('Roughness',.035,.145),
                                   ('Transmission Weight',.98,.67))):
        n=nt.nodes.new('ShaderNodeMapRange')
        n.label='Film clarity'
        n.location=(-440.,240.-i*280.)
        n.inputs[3].default_value=a
        n.inputs[4].default_value=b
        nt.links.new(mix.outputs[0],n.inputs[0])
        nt.links.new(n.outputs[0],bs.inputs[sock])
    return m


def sheets():
    rng=random.Random(FILM_SEED)
    stream=[]
    for site,n in GROUPS:
        x,y,d,_=REBOUND[site]
        for i in range(n):
            xx=x+rng.uniform(-.14,.11)
            yy=y*.67+rng.uniform(-.035,.065)
            origin=(xx,yy,face_height(yy)-.022)
            velocity=(d[0]*rng.uniform(1.4,3.4),d[1]*4.+rng.uniform(-1.9,2.6),rng.uniform(2.65,4.95))
            flight=rng.uniform(.085,.138)
            radius=rng.uniform(.0058,.0155)
            # The two nearest clusters share spray with LIFE's coarse
            # drops. Here we see through the very tips of the wet fans.
            if site>=5:
                velocity=(velocity[0],velocity[1]*1.4-.39,velocity[2]*1.065)
                flight*=1.07
            stream.append((site,origin,velocity,flight,radius))
    # Two short deflected sheets going back upwind over the east lip.
    for y,v,lifetime,width in ((-.19,(-2.45,-4.38,4.86),.145,.0097),
                                (-.17,(-2.24,-3.37,4.32),.141,.0082)):
        stream.append((6,(6.95,y,face_height(y)-.026),v,lifetime,width))
    return stream


def breakup(c):
    """Advect still-attached ribbons from the crest until atomisation.
    Bake the drag solution at every camera sample, including both handles.
    LIFE supplies free droplets.
    """
    streams=sheets()
    n=len(streams)
    rng=np.random.default_rng(FILM_SEED)
    angle=2.*math.pi*np.arange(SIDES)[None,None,:]/SIDES
    # Keep the complete section on the near ribbons. In the distance
    # their diameter is only a few pixels. Sample fewer points there and
    # use the faces for the secondary ligaments at the split edges.
    far=(0,2,4,6,9,11,13,14)
    middle=(0,2,4,5,7,8,9,11,12,13,14)
    near=tuple(range(RINGS))
    rows=[far if site<4 else middle if site==4 else near
          for site,*_ in streams]
    take=np.concatenate([np.asarray(js)+RINGS*i for i,js in enumerate(rows)])
    # Surface torn by tangential speed across the film. Each fork leaves
    # the feed at a different section, with a small relative velocity.
    # Parent, section, fraction of the flight, velocity difference, gauge.
    splits=((10,6,.54,(.6,1.4,-.55),.51),
            (11,9,.37,(.26,1.77,.36),.39),
            (14,8,.46,(-.21,-1.59,.77),.34),
            (17,9,.29,(-.36,2.15,.86),.41),
            (18,7,.49,(.32,-1.41,-.36),.46),
            (20,8,.37,(.6,.18,1.53),.38),
            (21,8,.43,(.17,1.59,-1.),.47),
            (22,9,.47,(-.5,-.56,-1.37),.33))
    parent,joint,portion,kick,neck=zip(*splits)
    a=np.array(parent)
    b=np.array(joint)
    fork_phase=np.array((0.,.11,.26,.43,.59,.72,.88,.97,1.))[None,:,None]
    rows.extend([range(fork_phase.shape[1]) for _ in splits])
    # Random disturbances travel along each thread at the emission speed.
    # Sample them at launch time, retarded by the age of each parcel.
    sites,origins,velocities,life,width=zip(*streams)
    S=np.array(sites)[:,None,None]
    origin=np.array(origins)[:,None,:]; speed=np.array(velocities)[:,None,:]
    span=np.array(life)[:,None,None]; gauge=np.array(width)[:,None,None]
    rng0=rng.standard_normal((n,450,6))
    rng1=rng.standard_normal((len(REBOUND),200,1))
    # Keep the pressure disturbance coherent over a local family of
    # fingers, with different delays at the torn edges of a sheet.
    east=(S==6)
    lip=np.zeros_like(S,dtype=float)
    lip[-2:]=1.
    # Capillary breakup lengths under a common but unsteady feed.
    ripple=rng.standard_normal((n,300,3))
    lengths=np.arange(RINGS)[None,:,None]/(RINGS-1.)
    lengths[0,-5:,0]=(.78,.856,.951,.984,1.)
    def sample(table,t):
        t=np.clip(t,0.,len(table[0])-1.01)
        j=np.floor(t).astype(int)
        frac=t-j; a=np.arange(n)[:,None]
        return table[a,j[:,:,0]]*(1.-frac)+table[a,j[:,:,0]+1]*frac

    def soften(path):
        # Bend the thin filament instead of allowing a kink every time
        # a new parcel comes off the deflector. Preserve the endpoints.
        path[:,1:-1,:]=(.245*path[:,:-2,:]+.51*path[:,1:-1,:]+
                        .245*path[:,2:,:])
        return path

    def position(t):
        # Slow fluctuations in supply, faster wrinkling of the free surfaces.
        p=sample(rng1[np.array(sites)],(t+7.-.52*span)*16.)
        wet=np.zeros_like(p)
        for site,start,dur,d,v in SPATES:
            q=(t-start)/dur
            if 0.<q<1.: wet+= (S==site)*16*q*q*(1.-q)*(1.-q)
        shear=max(0.,min(1.,(t-TURN+.09)/.40))
        flutter=sample(ripple,(t+7.-.8*span)*18.)
        # Short rebounds at the same three strikes as the resolved LIFE
        # spray. The attached film arrives before its free satellites.
        hit=np.zeros_like(p)
        for burst in (-6.59,-5.64,-4.737):
            q=(t-burst-.115)/.082
            hit+=np.exp(-q*q)*east
        live=.903+.12*p+.16*flutter[:,:,:1]+.38*wet
        # A lag across the width of the east return, where it alternates
        # between a smooth sheet and a scatter of narrow filaments.
        live[17:23,0,0]*=np.array([.91,1.074,.87,.96,.90,1.04])
        live+=.275*hit-.13*lip+.094*lip*wet
        live=np.clip(live,.43,1.31)
        age=lengths*span*live*(1.-.68*shear*shear)
        u=sample(rng0,(t+7.-age)*67.)
        # x(t) for dv/dt = g - k (v - wind), from the fixed wet lip.
        terminal=np.array((base.WIND[0],base.WIND[1],-9.81/DRAG))
        # Long waves bend the thread. Short capillary waves change the
        # section much faster than they change the direction of the jet.
        wave=sample(rng0,(t+7.-age)*24.)
        v=speed+wave[:,:,:3]*np.array((.212,.298,.174))+u[:,:,:3]*.053
        # Slow sideways bias from a glancing, wandering impact.
        v[:,:,1]+=flutter[:,:,1]*.44
        v[:,:,1]-=lip[:,:,0]*hit[:,:,0]*.81
        v[:,:,1]+=east[:,:,0]*.34*wave[:,:,3]
        # Downwash spreads the liquid along the faces of the wedge.
        v[:,:,1]+=np.sign(origin[:,:,1])*shear*shear*2.65
        v[:,:,2]*=1.-.29*shear*shear
        P=soften(origin+age*terminal+(v-terminal)*(-np.expm1(-DRAG*age)/DRAG))
        # Break the sheet into a fluted throat, a neck and a last bead.
        # Vary thickness, twist and section independently. The bead is
        # still joined to the thread the instant before it separates.
        noise=sample(ripple,(t+7.-age)*82.)
        fold=np.clip(1.08+.91*u[:,:,3:4],.13,2.05)
        width=(1.22-.59*lengths)*fold
        # Rayleigh breakup narrows a ligament rapidly behind its last
        # bulge. Offset the phase between adjacent jets.
        width*=np.clip(1.+.88*noise[:,:,2:3],.17,1.06)
        width[:,-4:,:]*=np.array([.79,.14,.74,.17])[None,:,None]
        width[:,-2,:]=np.clip(.435+.132*u[:,-2,5:6],.31,.65)
        r=gauge*width
    # Rotate each section with the stream, including the shear at
        # its free end. Smooth out the high frequency ripples in the
        # local frame to prevent self intersections inside tight bends.
        tangent=soften(np.gradient(P,axis=1))
        tangent/=np.maximum(np.linalg.norm(tangent,axis=2,keepdims=True),1.e-8)
        side=np.cross(tangent,np.array([1.,0.,0.]))
        side/=np.linalg.norm(side,axis=2,keepdims=True)
        back=np.cross(tangent,side)
        turn=.54*u[:,:,4:5]+.21*wave[:,:,4:5]
        flat=np.clip(.315+.17*noise[:,:,:1],.17,.6)
        flat[:,-2:,:]=.88
        # Transverse corrugation of the edges catches a moving glint.
        flange=np.cos(angle)
        ridge=np.sin(angle)*flat+.23*noise[:,:,1:2]*flange**2
        C=r*(flange*np.cos(turn)-ridge*np.sin(turn))
        D=r*(flange*np.sin(turn)+ridge*np.cos(turn))
        V=P[:,:,None,:]+side[:,:,None,:]*C[:,:,:,None]+back[:,:,None,:]*D[:,:,:,None]
        primary=V.reshape(-1,SIDES,3)[take]
        # Integrate the secondary ligament from the join. It travels
        # along the parent until separation. A turbulent edge can neck
        # down almost to nothing in the interval between two surges.
        along=age[a,b,None,:]
        leave=P[a,b,None,:]
        surge=np.clip(.86+.27*flutter[a,:,2:3],.27,1.22)
        flight=fork_phase*age[a,-1:,:]*np.array(portion)[:,None,None]*surge
        delta=np.array(kick)[:,None,:]+wave[a,b,None,:3]*.29
        inherited=(v[a,b,None,:]-terminal)*np.exp(-DRAG*along)
        drift=(inherited+delta)*(-np.expm1(-DRAG*flight)/DRAG)
        axis=leave+terminal*flight+drift
        arc=noise[a,-9:,:]
        axis+=np.minimum(flight,.027)*arc*np.array((.067,.098,.039))
        throat=np.clip(.89+.55*arc[:,:,2:3],.19,1.75)
        profile=np.array((.49,1.1,.89,.58,.85,.59,.19,.66,.11))[None,:,None]
        radius=gauge[a]*np.array(neck)[:,None,None]*profile*throat*surge
        rim=radius*np.cos(angle)
        bow=radius*np.sin(angle)*(.49+.33*fork_phase)
        child=(soften(axis)[:,:,None,:]+side[a,b,None,None,:]*rim[:,:,:,None]
               +back[a,b,None,None,:]*bow[:,:,:,None])
        return np.concatenate((primary,child.reshape(-1,SIDES,3))).astype('f').reshape((-1,3))
    faces=[]
    first=0
    for rings in rows:
        for k in range(len(rings)-1):
            start=first+SIDES*k
            for i in range(SIDES):
                h=start+i
                g=start+(i+1)%SIDES
                faces.append((h,g,g+SIDES,h+SIDES))
        last=first+(len(rings)-1)*SIDES
        faces.append(tuple(first+i for i in reversed(range(SIDES))))
        faces.append(tuple(last+i for i in range(SIDES)))
        first=last+SIDES
    me=bpy.data.meshes.new("CHANNEL_Rupture")
    me.from_pydata(position(base.T(0)).tolist(),[],faces)
    me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    entrained=me.attributes.new('CHANNEL_Entrained','FLOAT','POINT')
    aeration=np.concatenate([np.linspace(.66,.055,len(j)) for j in rows])
    froth=np.repeat(aeration,SIDES)*rng.uniform(.39,1.21,len(me.vertices))
    entrained.data.foreach_set("value",froth.astype('f'))
    ob=bpy.data.objects.new(me.name,me)
    c.objects.link(ob)
    me.materials.append(wet_glass())
    # Absolute shape keys. A single F-curve holds physical local time.
    ob.shape_key_add(name="CHANNEL_Spray 000")
    keys=me.shape_keys
    keys.name="CHANNEL_Aeration"
    keys.use_relative=False
    for f,t in base.samples(1):
        key=ob.shape_key_add(name=f"CHANNEL_Spray {f:03d}",from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set("co",position(t).ravel())
    for f in (0,base.N+1):
        keys.eval_time=keys.key_blocks[f].frame
        keys.keyframe_insert('eval_time',frame=f)
    for curve in keys.animation_data.action.fcurves:
        for k in curve.keyframe_points: k.interpolation='LINEAR'
    return ob


def spray():
    box = ((-WALL-1.,-18.,RIM_Z-3.9),(WALL+1.,18.,RIM_Z+3.21))
    return _bake('deflector',head_banks,box=box,res=MIST_RES,
            look=mist_look(),floor=False,fade=.33,swirl=.69,wind=base.WIND,detail=1,
            seed=WATER_SEED,**base.window(0,base.N+1))


def trench():
    close = base.SID == 'S2'
    lo,hi = (-19.,19.) if close else (MOUTHS[0]-3.,MOUTHS[1]+3.)
    box = ((-WALL-1.56,lo,FLOOR_Z),(WALL+1.56,hi,TOP+2.02))
    # Do not simulate the empty part of S2. Both metric views start with
    # preroll from just before the two-way turn, including the shutter handles.
    f0 = max(0,math.floor(base.frame_at(TURN))-2)
    return _bake('trench',outlets,box=box,res=TURN_RES if close else LONG_RES,
            warm=max(0,math.ceil((base.T(f0)-TURN)*base.RATE)+3),
            look=turn_look(close),seed=EXHAUST_SEED,swirl=.57,
            **base.window(f0,base.N+1))


def build():
    c = base.package(ID)
    if base.SID == 'S2':
        spray()
        breakup(c)
    if base.SID in ('S2','S3','S4'):
        trench()
