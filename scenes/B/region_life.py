"""B • Gando. Local scattering and refraction in the moving track frame.

In plan, +d in the ribbons means distance back along a jet, from GAS_X.
Cross-sections carry a flow coordinate. Preserve this when editing a profile.
Motion lives on the B timeline, including the invisible handles at the cuts.

To adjust timing, WHITE and SOOT set optical depth in B frames. BREAKS and
SHREDS follow the thin upper sheet. The ramp values in FOLD and CURL are in
aircraft-local metres. SHEET_SPEED is in metres per frame, SOOT_SPEED as
fractions of the local airspeed. The broad mirage motion is ground-relative.

The geometry moves with parcels. The section profiles and end fades are
evaluated at the instantaneous position in a ribbon. Inactive sections of
the mesh pool at an invisible end so topology and velocities stay coherent
through the shutter interval. No simulation cache or per-frame Python.
"""
import math
from functools import lru_cache
from math import sin, cos, pi
import bpy
import numpy as np
import base
import shared

SIDES = (-1, 1)   # port, starboard
SEED = 376
JET_LENGTH = 13.0
WAKE_LENGTH = 211.0
SHEET_SPEED = (.482,.379,.314)
SOOT_SPEED = {-1:1.02, 1:.975}
WAKE_STEP = .685
RIM_STEPS = 76
JET_STEPS = 35
WASH_STEPS, SHED_STEPS, SHRED_STEPS = 69,54,43
REFRACT_STEPS = 63
INVERSION_STEP = 2.36
FOLD_STEP = .23
FOLD_SAMPLES = 421
CREST = 225
MIRAGE_T = 10.3
# Altitude, travel, oscillation, roll thickness
MIRAGE_BANDS = ((-.19,.24,.13,.11),(.14,.34,.11,.082),(.44,.17,.092,.097))
# Flight test photograph • long, dilute soot, separate traces from each pair.
SOOT = ((1,0), (70,0), (71,.90), (111,1.00), (137,1.04), (188,1.04),
        (217,1.20), (246,1.15), (263,1.405), (280,1.54))
WHITE = ((1,0), (186,0), (194,.055), (205,.34), (213,.54),
         (220,.92), (CREST,1.0), (230,.91), (239,.507), (248,.179),
         (256,.059), (268,0), (282,0))
# x (nose datum), half span, height above tube axis, radius, optical depth
FOLD = ((31.8,3.3,-.19,.15,0), (34,3.92,-.12,.25,.09),
        (37.7,4.1,-.052,.44,.112), (41.3,4.6,.17,.66,.36),
        (44.7,4.91,.48,.95,.612), (48.4,4.63,.87,.931,.82),
        (51.7,4.06,1.04,1.03,.593), (54.1,3.79,1.14,.92,.373),
        (57.4,3.6,1.61,.80,0))
CURL = ((38,2.8,.22,.30,0), (42,2.85,.69,.59,.21),
        (46.5,2.61,1.13,.86,.58), (49.5,2.31,1.28,.93,.842),
        (53.1,1.94,1.34,.965,.96), (54.6,1.35,1.49,.88,.72),
        (56.6,.27,1.77,.81,.21), (58.6,-1.3,1.79,.54,0))
# Holes in the rolling edge. Start time, x, q, radii and downstream speed.
BREAKS = ((213,36.5,.02,1.36,.43,.53), (218,43.17,-.10,1.46,.63,.46),
          (227,49.9,.26,2.25,.85,.61))
# Time of separation, x, y, z, length, thickness, climb, depth, lifetime.
SHREDS = ((221,50.3,3.83,1.13,8.1,.43,.39,.58,22),
          (229,47.4,2.89,1.08,6.6,.48,.20,.72,26),
          (233,41,4.62,.57,9.1,.44,.83,.60,35),
          (218,50.87,3.5,.99,8.6,.275,.79,.50,19),
          (225,52.1,4.29,1.33,7.4,.24,.91,.62,24),
          (232,48.6,4.34,1.16,9.5,.31,.74,.68,23),
          (238,51.9,4.45,1.66,7.1,.205,.65,.46,21))
# Pressure irregularities. Side, B frame, station, drift, reach, density delta.
KNOTS = ((-1,83,7,1.05,4.8,.49), (1,99,5,1.43,4.6,.56),
         (-1,123,7,1.12,4.8,.41), (1,225,7,1.27,5.5,.43),
         (-1,267,6,1.08,6.8,.54))
GAPS = ((1,77,11,1.19,5.5,-.61), (-1,115,8,1.15,4.2,-.48),
        (-1,234,10,.91,7.1,-.52), (1,267,17,1.13,7.45,-.53))
# Vertical circulation in fractions of the section. Before rotation the
# crosswind undercuts the port side. Ground wash reverses this roll. As
# both pipes clear, the history in base.wake_point takes over entirely.
TURN = ((67,-.167),(83,-.20),(105,-.26),(133,-.222),(179,-.094),
        (200,.119),(213,.226),(225,.322),(239,.309),(247,.254),
        (257,.060),(269,0),(284,0))
# Detached soot: metre range aft of the mouths, vertical offset, radius, opacity
FINES = ((3.8,28., .72,.54,.235), (8.,47.,-.86,.51,.174))
TAILS = ((19.,118.,.60,.65,.157), (29.,190.,-.79,.76,.116))
# Side, start, end, lift, depth of the returning wall jets
CURLS = ((-1,7.,34.,.48,.237), (1,9.,42.,.64,.287), (-1,18.,65.,.77,.216))
SM = base.smooth


def _side(s):
    return 'S' if s>0 else 'P'


def _activate(ob, on, off=283):
    """Keep the nozzle lens corridor and the rubber silhouette unobstructed."""
    # Separate actions keep visibility and Key.eval_time in the first slot.
    ob.animation_data_create().action=bpy.data.actions.new(ob.name+".gate")
    for f,h in ((-2,True),(on,False),(off,True)):
        ob.hide_render=h
        ob.keyframe_insert('hide_render', frame=f)
    base.master(ob)


def _ribbon(name,material,stations,across,flow,shape,frames=(),parent=None):
    """A swept, deforming ribbon in 3D. q = -1..1. Zeros well before its boundary."""
    name='LIFE_'+name
    nq=across+1
    samples=[(d,2*j/across-1) for d in stations for j in range(nq)]
    faces=[(k,k+nq,k+nq+1,k+1)
           for k in range(len(samples)-nq) if k%nq!=across]
    mesh=bpy.data.meshes.new(name)
    points=shape(frames[0] if frames else 1,samples)
    mesh.from_pydata(points.tolist() if isinstance(points,np.ndarray) else points,[],faces)
    mesh.update()
    mesh.materials.append(material)
    values=np.array([flow(d,q) for d,q in samples],dtype='f')
    field=mesh.attributes.new('LIFE_flow','FLOAT_VECTOR','POINT')
    field.data.foreach_set('vector',values[:,:3].copy().ravel())
    mass=mesh.attributes.new('LIFE_depth','FLOAT','POINT')
    mass.data.foreach_set('value',values[:,3].copy())
    ob=bpy.data.objects.new(name,mesh)
    bpy.data.collections['LIFE'].objects.link(ob)
    ob.parent=parent
    ob.visible_shadow=ob.visible_diffuse=ob.visible_glossy=False
    ob.visible_volume_scatter=False
    if frames:
        basis=ob.shape_key_add(name='LIFE_start',from_mix=False)
        block=mesh.shape_keys
        block.name=name+'.flow'
        block.use_relative=False
        basis.interpolation='KEY_LINEAR'
        for i,b in enumerate(frames):
            if i:
                key=ob.shape_key_add(name='LIFE_B%03d'%b,from_mix=False)
                key.interpolation='KEY_LINEAR'
                xy=np.asarray(shape(b,samples),dtype='f')
                key.data.foreach_set('co',xy.ravel())
            else:
                key=basis
            block.eval_time=key.frame
            block.keyframe_insert('eval_time',frame=b)
        base.master(block,True)
    return ob


class _Field:
    """Small node vocabulary. The texture coordinates travel with the air."""
    def __init__(self,name):
        self.mat=bpy.data.materials.new('LIFE_'+name)
        self.mat.use_nodes=True
        self.mat.cycles.emission_sampling='NONE'
        self.tree=self.mat.node_tree
        self.tree.nodes.clear()
        self.geo=self.node('NewGeometry').outputs
        coord=self.node('Attribute')
        coord.attribute_name='LIFE_flow'
        self.co=coord.outputs['Vector']
        self.x,self.q,self.seed=self.node('SeparateXYZ',self.co).outputs
        den=self.node('Attribute')
        den.attribute_name='LIFE_depth'
        self.depth=den.outputs['Fac']

    def wire(self,value,socket):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,socket)
        elif value is not None:
            socket.default_value=value

    def node(self,kind,*args,**attrs):
        n=self.tree.nodes.new('ShaderNode'+kind)
        for k,v in attrs.items():
            setattr(n,k,v)
        for a,inp in zip(args,n.inputs):
            self.wire(a,inp)
        return n

    def math(self,op,*a):
        return self.node('Math',*a,operation=op).outputs[0]

    def mul(self,a,*xs):
        for v in xs:
            a=self.math('MULTIPLY',a,v)
        return a

    def add(self,a,*xs):
        for v in xs:
            a=self.math('ADD',a,v)
        return a

    def shift(self,a,b,c):
        return self.math('MULTIPLY_ADD',a,b,c)

    def vec(self,op,a,b=None):
        return self.node('VectorMath',a,b,operation=op).outputs[0]

    def combine(self,x,y,z):
        return self.node('CombineXYZ',x,y,z).outputs[0]

    def ramp(self,x,a,b,lo=0,hi=1):
        return self.node('MapRange',x,a,b,lo,hi,interpolation_type='SMOOTHSTEP').outputs[0]

    def keys(self,name,keys):
        v=self.node('Value',label=name,name=name).outputs[0]
        for f,x in keys:
            v.default_value=x
            v.keyframe_insert('default_value',frame=f)
        return v

    def speed(self,amount,ref=CREST):
        return self.keys('Drift %g'%amount,[(f,amount*(f-ref)) for f in (0,282)])

    def noise(self,vec,scale,detail=3,rough=.54,distort=0.):
        n=self.node('TexNoise',vec)
        for k,val in zip(('Scale','Detail','Roughness','Distortion'),(scale,detail,rough,distort)):
            n.inputs[k].default_value=val
        return n.outputs[0]

    def finish(self,shader):
        out=self.node('OutputMaterial',shader)
        # Arrange the visible network from left to right.
        inputs={n:[] for n in self.tree.nodes}
        for link in self.tree.links:
            inputs[link.to_node].append(link.from_node)
        levels={}
        def visit(n,i):
            if levels.get(n,-1)>=i:
                return
            levels[n]=i
            for dep in inputs[n]:
                visit(dep,i+1)
        visit(out,0)
        rows={}
        for n,k in levels.items():
            n.location=(350-215*k,-rows.get(k,0))
            rows[k]=rows.get(k,0)+(480 if n.type=='TEX_NOISE' else 340)
        base.master(self.tree, True)
        return self.mat


def _scatter(f,tau,colour,soot=False):
    """Beer attenuation + once-scattered daylight. No energy into the scene."""
    transmittance=f.math('EXPONENT',f.mul(-1,tau))
    alpha=f.shift(transmittance,-1,1)
    # Directional single scattering with an isotropic skylight fill. The
    # directional term is normalized at the port and starboard angles used
    # to judge soot and condensate. Its chromaticity lives in the profile.
    az=math.radians(base.SUN_AZ)
    el=math.radians(base.SUN_EL)
    key=(sin(az)*cos(el),cos(az)*cos(el),sin(el))
    dot=f.node('VectorMath',key,f.geo['Incoming'],operation='DOT_PRODUCT').outputs['Value']
    g,mu=(.28,-.19) if soot else (.41,.53)
    norm=(1+g*g+2*g*mu)**1.5
    denom=f.math('POWER',f.shift(dot,2*g,1+g*g),1.5)
    phase=f.math('DIVIDE',norm,denom)
    scatter=f.shift(phase,base.SUN_SCALE,1.-base.SUN_SCALE)
    daylight=f.node('Emission',colour,f.mul(alpha,scatter))
    if soot:
        r=f.math('EXPONENT',f.mul(-.86,tau))
        b=f.math('EXPONENT',f.mul(-1.164,tau))
        transmittance=f.combine(r,transmittance,b)
    through=f.node('BsdfTransparent',transmittance)
    return f.finish(f.node('AddShader',through.outputs[0],daylight.outputs[0]).outputs[0])


def _air_travel(b):
    dt=(b-CREST)/base.FPS
    return base.station(b)-base.station(CREST)+base.HEADWIND*dt


def _smoke_material(side,advect=False):
    """Hot soot absorbing more blue than red, whitening towards the sunlit edge.
    Use spectral extinction for a warm brown against the blue beyond the field.
    Irregular pulses of fuel and clear air pass at different speeds each side."""
    f=_Field(('EMIT_Wake.' if advect else 'EMIT_Soot.')+_side(side))
    if advect:
        # Travel in the gas frame. Emission, depth and release waves are
        # evaluated at distance aft of the mouths, not at the parcel origin.
        x=f.x
        point=f.node('SeparateXYZ',f.node('TexCoord').outputs['Object']).outputs['Y']
        path=base.world(0,1,0)
        origin=f.keys('Pipe centre',[(b,base.wake_point(b,side,0).dot(path))
                                     for b in range(68,285,3)])
        station=f.add(origin,f.mul(point,-1))
        start=f.ramp(station,1.9,10.5)
        stop=f.ramp(station,WAKE_LENGTH,103)
        rate=f.shift(station,.005,1.)
        mass=f.math('DIVIDE',f.mul(.776,start,stop),rate)
    else:
        station=f.x
        x=f.add(f.x,f.speed(-.882-.061*side))
        mass=f.depth
    timing=f.keys('Exhaust',SOOT)
    # Centre of optical depth within each jet. The lift develops after
    # the potential core. Leave the positions of the actual mouths fixed.
    turn=f.mul(f.keys('Crosswind roll',TURN),side,
               f.ramp(station,.65,7.28),f.ramp(station,61.,14.))
    q0=f.add(f.q,turn)
    # A longer scale for the wake than for the inner folds. Bend streamlines
    # before sampling density so the smaller eddies lie along the larger ones.
    phase=f.add(f.seed,f.speed(.045))
    if advect:
        # Pressure fluctuations travel through the section. Their crests
        # sweep aft at a lower phase speed than hot parcels inside them.
        slip=f.add(station,f.speed(-.59+.071*side))
        # The spreading layer high over the verge lets long billows
        # gather several small whorls before stretching apart.
        peel=f.keys('Release',((1,0),(237,0),(253,.58),(269,1.),(282,1.)))
        billow=f.noise(f.combine(f.mul(slip,.091),f.mul(q0,.74),phase),1.,1.53,.42)
        rolloff=f.mul(peel,f.ramp(station,3.,18.))
        slip=f.add(slip,f.mul(rolloff,f.shift(billow,5.6,-2.8)))
        stream=f.combine(f.mul(slip,.309),q0,phase)
        edge=f.noise(stream,1.49,3,.53,.32)
        folded=f.add(q0,f.shift(edge,1.044,-.522))
        swell=f.combine(f.add(f.mul(slip,.432),f.mul(.31,folded)),folded,
                        f.add(f.seed,f.speed(.066)))
        roll=f.noise(swell,3.104,3,.561,.39)
        r=f.add(folded,f.shift(roll,.525,-.2625))
    else:
        r=q0
    coord=f.combine(f.mul(x,.155 if advect else .247),r,phase)
    twist=f.noise(coord,1.26,3,.575,.29)
    q=f.add(r,f.shift(twist,.70,-.35) if advect else f.shift(twist,1.065,-.5325))
    swirl=f.combine(f.add(f.mul(x,.34),f.mul(.38,q)),q,f.add(f.seed,f.speed(.071)))
    wisps=f.noise(swirl,2.63,3.5,.58,.53)
    q=f.add(q,f.shift(wisps,.48,-.24))
    if not advect:
        q=f.add(q0,f.mul(f.add(q,f.mul(q0,-1)),f.ramp(station,.12,4.8,.39,1.)))
    p=f.combine(f.mul(x,.37),q,phase)
    soot=f.noise(p,5.93,2.3,.545,.17)
    a=f.math('ABSOLUTE',q)
    # A concentrated middle opens out into a much more dilute halo.
    # Preserve a little transmitted background even between two jets.
    profile=f.add(f.mul(.74,f.ramp(a,.61,.008)),f.mul(.26,f.ramp(a,.98,.067)))
    soft=f.ramp(f.math('ABSOLUTE',f.q),.987,.677)
    fog=f.add(f.mul(.42,twist),f.mul(.36,wisps),f.mul(.22,soot))
    if advect:
        fog=f.add(f.mul(.38,fog),f.mul(.34,edge),f.mul(.28,roll))
        fog=f.add(fog,f.mul(rolloff,f.add(billow,f.mul(-1.,fog)),.236))
    rho=f.ramp(fog,.36,.645,.19,1.91)
    if not advect:
        # Fine peripheral breakup starts outside the potential core.
        pool=f.ramp(station,6.6,.7)
        rho=f.add(f.mul(rho,f.shift(pool,-.65,1)),f.mul(pool,.661))
    # Uneven pulses, one per actual knot. Coarser breaks travel down the old
    # exhaust as it spreads. Each wake dilutes without a regular repeat interval.
    density=f.mul(soft,profile,rho,mass,timing)
    if side<0:
        # A rarefaction travels down the near pair during rotation. It
        # leaves the far pair of mouths visible through the hot core.
        thin=f.keys('Pressure trough',((68,1),(110,1),(122,.78),(132,.66),
                                        (140,.75),(165,1),(285,1)))
        density=f.mul(density,f.add(1,f.mul(f.add(thin,-1),f.ramp(station,22,11))))
    for sign,when,origin,rate,reach,depth in KNOTS+GAPS:
        if sign!=side:
            continue
        age=f.add(station,f.speed(-rate,when),-origin,f.shift(twist,2.36,-1.18),f.mul(-1.57,q))
        pulse=f.ramp(f.math('ABSOLUTE',age),.05,reach,1+depth,1.)
        density=f.mul(density,pulse)
    albedo=f.ramp(f.add(q0,f.mul(.69,twist),f.mul(-.41,wisps)),-.405,.836)
    colour=f.node('MixRGB',albedo,(.011,.010,.012,1),(.056,.052,.050,1)).outputs[0]
    return _scatter(f,density,colour,True)


def _fray(f,x,envelope,soot):
    """A thinner, torn edge outside the main flow. Very little multiple
    scattering here. Let the old wisps open in places along their length."""
    tide=f.add(f.seed,f.speed(.051))
    p=f.combine(f.mul(x,.21 if soot else .46),f.q,tide)
    cell=f.noise(p,1.29,2.4,.562,.29)
    u=f.add(f.q,f.shift(cell,1.44,-.72))
    p=f.combine(f.add(f.mul(x,.377),f.mul(-.43,u)),u,f.add(f.seed,f.speed(.081)))
    whorl=f.noise(p,3.23,2.5,.57,.38)
    v=f.add(u,f.shift(whorl,.85,-.425))
    thread=f.noise(f.combine(f.mul(x,.284),v,tide),6.7,1.7,.577)
    grain=f.add(f.mul(.50,cell),f.mul(.36,whorl),f.mul(.14,thread))
    holes=f.ramp(grain,.386,.619,.011,1.83)
    core=f.ramp(f.math('ABSOLUTE',v),.927,.025)
    soft=f.ramp(f.math('ABSOLUTE',f.q),.99,.54)
    tau=f.mul(f.depth,envelope,holes,core,soft)
    high=f.ramp(f.add(v,f.mul(.58,thread)),-.38,.87)
    low,bright=(((.012,.010,.008,1),(.080,.070,.061,1)) if soot else
                ((.301,.361,.424,1),(1.88,1.94,1.98,1)))
    colour=f.node('MixRGB',high,low,bright).outputs[0]
    return _scatter(f,tau,colour,soot)


def _cloud(strand=None,knots=None,section="Crown"):
    """Condensate in wing-relative coordinates. The pressure envelope moves
    aft more slowly than the eddies rolling through it. Bright crest, cool
    transparent half-tones where the underside is lit by sky fill."""
    main=strand is None
    f=_Field('EMIT_Pearl.'+section if main else 'EMIT_Shear.%d'%strand)
    station=f.x
    density=f.depth
    if knots:
        # Project the density profile onto the moving parcels. The local
        # position at the moment of the ray fixes the tear-off at each end.
        station=f.node('SeparateXYZ',f.node('TexCoord').outputs['Object']).outputs[0]
        ramp=f.node('ValToRGB',f.mul(station,1/64))
        curve=ramp.color_ramp
        curve.interpolation='CARDINAL'
        for i,k in enumerate(knots):
            x=k[0]/64
            point=curve.elements[0] if i==0 else curve.elements[-1] if i==len(knots)-1 else curve.elements.new(x)
            point.position=x
            point.color=(k[4],k[4],k[4],1.)
        density=f.mul(f.depth,ramp.outputs[0])
    if main:
        power=f.keys('Condensation',WHITE)
        front=f.keys('Leading end',((185,35),(200,42),(210,49),(225,58),(237,62),(259,65)))
        onset=f.keys('Withdrawal',((190,27),(224,32),(234,36),(246,45),(257,54),(271,65)))
        gate=f.ramp(f.add(front,f.mul(-1,station)),-2,6)
        lift=f.ramp(f.add(station,f.mul(-1,onset)),0,6)
        envelope=f.mul(power,gate,lift)
    else:
        b,*_,life=SHREDS[strand]
        envelope=f.keys('Shedding',((1,0),(b-8,0),(b,.38),(b+5,.70),
                                     (b+.62*life,.34),(b+life,0),(282,0)))
    # Signed height in the rolled-up field. Fine eddies grow out of the
    # larger, elongated cells as they reach the edge of the pressure drop.
    x=f.x if knots else f.add(f.x,f.speed(-.52 if main else -.09))
    if not main and strand>=3:
        return _fray(f,x,envelope,False)
    phase=f.add(f.seed,f.speed(.049))
    p=f.combine(f.mul(x,.375),f.q,phase)
    rise=f.noise(p,1.08,3,.56,.25)
    q=f.add(f.q,f.shift(rise,1.05,-.525))
    spiral=f.combine(f.add(f.mul(x,.425),f.mul(-.49,q)),q,
                     f.add(f.seed,f.speed(.092)))
    twist=f.noise(spiral,2.68,3,.578,.445)
    v=f.add(q,f.shift(twist,.77,-.385))
    # A lifted crest draws out fine streaks. Let them follow the local
    # curl instead of cutting horizontally across the wing.
    tip=f.combine(f.add(f.mul(x,.26),f.mul(.37,v)),v,phase)
    trace=f.noise(tip,7.6,2.8,.585,.43)
    fringe=f.noise(f.combine(f.mul(x,.20),f.add(v,f.shift(trace,.17,-.085)),phase),
                   14.7,1.65,.53,.15)
    a=f.math('ABSOLUTE',f.add(v,f.shift(trace,.335,-.1675),f.shift(fringe,.149,-.0745)))
    profile=f.ramp(a,.86,.058)
    soft=f.ramp(f.math('ABSOLUTE',f.q),.985,.66)
    mist=f.add(f.mul(.54,twist),f.mul(.27,rise),f.mul(.19,trace))
    rho=f.ramp(mist,.343,.663,.132,1.87)
    fray=f.ramp(f.add(f.mul(.7,trace),f.mul(.30,fringe)),.26,.704,.54,1.38)
    tau=f.mul(envelope,soft,profile,rho,fray,density)
    if main:
        for when,x0,q0,rx,rq,rate in BREAKS:
            keys=((when-5,0.),(when+1,.65),(when+5,1.),(when+17,1.),(when+25,0.))
            widen=f.keys('Entrainment',keys)
            along=f.add(station,f.speed(-rate,when),-x0,f.shift(twist,1.2,-.6))
            across=f.add(v,-q0)
            r2=f.add(f.mul(along,along,1/rx**2),f.mul(across,across,1/rq**2))
            torn=f.ramp(r2,.08,1.45,1.,0.)
            tau=f.mul(tau,f.shift(f.mul(widen,torn),-.94,1))
    # Within the fold, look from the cooler underside up to the sunlit
    # lip. The lee of each large crest receives mostly skylight.
    # On the sunward side the hot enamel and the top of the cloud both
    # print near white. Hold a cool recess below the rolling lip. The
    # depth of that recess changes as one billow overruns the next.
    shade=f.add(f.mul(1.16,v),f.mul(1.14,mist),f.mul(-.87,rise),
                f.mul(.46,trace),f.mul(.24,fringe))
    sky=f.ramp(shade,.152,.769)
    ridge=f.mul(f.ramp(shade,.286,.67),f.ramp(shade,1.19,.78))
    # Thickest along the compression edge. Atomised spray outside the
    # edge is mostly transparent, with a smaller contrast range.
    if main:
        foot=f.ramp(station,36,47)
        lower=f.ramp(shade,.569,.065)
        tau=f.mul(tau,f.shift(foot,.48,.86),f.shift(lower,.57,1))
        sun=f.shift(ridge,1.11,1.38)
        shadow=(.095,.13,.18,1)
    else:
        sun=f.shift(ridge,.68,1.48)
        shadow=(.264,.351,.431,1)
    lit=f.combine(sun,f.mul(sun,1.035),f.mul(sun,1.063))
    colour=f.node('MixRGB',sky,shadow,lit).outputs[0]
    return _scatter(f,tau,colour)


def _wing_sheets():
    """Pressure drop over the ogive. The mesh itself streams through this
    area, so that even small cloud filaments have a real shutter interval."""
    # One sheet each side, and a third that crosses the centreline aft of
    # the fin. Station of maximum pressure drop moves with the rotation.
    for i,s in enumerate(SIDES+(1,)):
        core=i==len(SIDES)
        knots=CURL if core else FOLD
        speed=SHEET_SPEED[i]
        name='Overrun' if core else 'Fold.'+_side(s)
        mat=_cloud(knots=knots,section=name)
        frames=range(183,274,2)
        first=knots[0][0]
        last=knots[-1][0]
        xs=np.arange(first-speed*(frames[-1]-CREST)-1,last-speed*(frames[0]-CREST)+1,FOLD_STEP)
        phase=(2.98,1.03,5.7)[i]
        def flow(u,q):
            return u,q,phase+SEED*.01,1 if core else .88
        table=np.linspace(first,last,FOLD_SAMPLES)
        profile=np.array([shared._hermite(knots,x)[:3] for x in table]).T
        q=np.linspace(-1,1,9)[None,:]
        def geo(b,_):
            x=np.clip(xs+speed*(b-CREST),first,last)[:,None]
            y,z,r=[np.interp(x,table,dim) for dim in profile]
            k=x-.47*(b-CREST)
            swell=np.sin(.71*k+phase)+.48*np.cos(1.39*k-1.6*phase+q)
            shear=_smooth(39,55,x)
            t=s*(y+.29*np.sin(.42*k+phase)+r*q*(1.20 if not core else .66))
            t-=SM(226,260,b)*shear*1.25
            h=z+r*(q*(.96+.13*swell)+.135*swell+.09*np.sin(.37*k-2*q))
            # The roll flattens a little as the top entrains the free stream.
            cap=.115+.085*SM(229,237,b)
            h-=cap*_smooth(-.59,.73,q)*shear**.5
            h-=.189*SM(221,207,b)
            h+=r*.068*np.sin(.31*k+q+phase)*np.cos(k*2.51-.13*b)
            # The foot touches the real cambered upper surface.
            for j,p in zip(*np.where((h<-.06)&(x<46))):
                h[j,p]=max(shared._wing_z(x[j,0],t[j,p])+.009,h[j,p])
            h+=.096*np.sin(.48*k+phase)*shear
            return _grid(x,t,h)
        ob=_ribbon(name,mat,xs,8,flow,geo,frames,base.jet())
        _activate(ob,184,272)


def _vortex_rims(mat):
    """The shallow foot of each fold leaves the skin inboard of the leading edge.
    Sweep across the real camber and bend inwards towards the vortex core."""
    stations=np.linspace(31.9,52.2,RIM_STEPS)
    for s in SIDES:
        def flow(x,q):
            tau=(.26+.23*SM(33,43,x))*SM(31.9,38,x)*SM(52.2,44.1,x)
            return x,q,31.3*s,tau
        def geo(b,samples):
            verts=[]
            for x,q in samples:
                u=(q+1)*.5
                c=SM(32.,46.2,x)
                y0=3.58+.208*(x-32.)-.068*max(0,x-44)**1.64
                y0+=.11*sin(.45*x-s*.4-.15*b)
                r=.58+.94*c
                v=y0-r*(.81*u-.23*cos(1.21*pi*u)-.38*sin(1.24*pi*u))
                edge=shared._wing_z(x,v)
                z=edge+.021+.23*SM(44.6,47,x)
                k=x-.49*(b-CREST)
                h=.32+.66*c+.89*SM(42,53,x)
                h*=1+.096*sin(.96*k+s)+.052*cos(1.5*k+4.8*s+q)
                z+=h*(u-.073*sin(2*pi*u))
                z+=.092*SM(38,47,x)*sin(.55*k+.82*q)
                verts.append((x,s*v,z))
            return verts
        ob=_ribbon('Crown.'+_side(s),mat,stations,8,flow,geo,range(185,273,3),base.jet())
        _activate(ob,186,269)


def _strands():
    for i,(begin,x0,y,z,length,rise,dz,tau,life) in enumerate(SHREDS):
        mat=_cloud(i)
        fine=i>=3
        def flow(u,q):
            return x0+u*length,q,8.7*i,tau*SM(0,.38,u)*SM(1,.47,u)
        def geo(b,samples):
            t=SM(begin-8,begin+life,b)
            verts=[]
            for u,q in samples:
                x=x0+length*(u-.47)+t*(8.8+2.9*u if not fine else 7.25+4.72*u)
                a=5.7*u-.18*(b-begin)+5*i
                v=y+.51*cos(a)+.49*q-2.89*t
                h=z+u*dz+.17*sin(a)+.087*cos(2.73*a)+.052*t+rise*q*(1.+.37*t)
                # The gust reaches detached filaments first, about half a
                # beat before their feet. Give the free end a higher curl.
                gust=SM(224+i,239+i,b+6*u)*SM(264,243,b+3*u)
                v-=gust*(.45+.36*u)*t
                h+=gust*t*(.125*sin(14*u-2.54*a)+.12*q)
                if fine:
                    # Unwind into the free stream a little above the
                    # falling tail line, each length opening at its own rate.
                    h+=t*(.47*u-.28+rise*q*(.18+.76*u))+.092*sin(16.3*u+.9*a+t)
                    h+=.082*cos(21*u-.56*a+q)*t
                    v+=.24*sin(7.6*u+.33*i)+.46*u*t
                verts.append((x,v,h))
            return verts
        ob=_ribbon('Filament.%d'%i,mat,np.linspace(0,1,SHRED_STEPS),6,flow,geo,
                   range(begin-9,begin+life+3,2),base.jet())
        _activate(ob,begin-8,begin+life+1)


def _grid(x,y,z):
    return np.stack(np.broadcast_arrays(x,y,z),axis=-1).reshape(-1,3)


def _smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)


@lru_cache(maxsize=320)
def _guide(b,s):
    """One table of the lead's trajectory shared by all cross-sections.
    The moving nozzle and the first few metres are sampled most closely."""
    stations=np.r_[np.arange(0,15,.5),np.arange(15,65,1.25),
                   np.linspace(65,WAKE_LENGTH,51)]
    axes=np.array([base.world(1,0,0),base.world(0,1,0),base.world(0,0,1)])
    points=np.array([base.wake_point(b,s,d) for d in stations])
    return stations,axes @ points.T


def _centre(b,s,d):
    """Wake history in track metres. Turn with the pipe, relax into downwash."""
    grid,trajectory=_guide(b,s)
    t,pos,z=[np.interp(d,grid,dim) for dim in trajectory]
    sweep=_smooth(0,6,d)
    drop=np.clip((z-.96)*.43,0,.68)
    z-=drop*(1-np.exp(-d/4))*SM(123,192,b)
    # Preserve a trace of the jet angle aft of rotation. The nearer hot
    # stream is carried on the downward side of the two rolling wing wakes.
    fall=SM(226,267,b)
    z-=fall*np.minimum(2.21,.058*d)*_smooth(172,70,d)
    z-=s*fall*.62*_smooth(5,33,d)
    k=d-.91*(b-CREST)
    t+=sweep*(.18*np.sin(k*.49+s)+.28*np.cos(.16*k+3*s))
    z+=sweep*(.064*np.sin(.66*k-2*s)+.104*np.sin(.27*k+4*s))
    # Gas leaves along the pipe axis. Let the jet turn into the wake
    # gradually, including during rotation very close to the ground.
    tangent=trajectory[2,0]-d*math.tan(base.pitch(b))
    z+=_smooth(9,.2,d)*(tangent-z)
    return t,pos,np.maximum(.69,z)


def _wake_strip(name,mat,s,a,end,n,radius,centre,depth,phase,across=6,pipe=None,advection=0.):
    """Travel with the flow on the main strip. Hold the outlet edges steady.
    Sample shaped cross sections in the streamwise and vertical directions."""
    frames=range(67,284,2) if advection else range(68,285,3)
    if advection:
        stations=np.arange(a-advection*_air_travel(frames[-1])-1,
                           end-advection*_air_travel(frames[0])+1,WAKE_STEP)
    else:
        u=np.linspace(0,1,n)
        stations=a+(end-a)*(.34*u+.66*u*u)
    q=np.linspace(-1,1,across+1)[None,:]
    def flow(d,q):
        return d,q,phase,depth(d)
    def geo(b,_):
        d=np.clip(stations+advection*_air_travel(b),a,end)[:,None]
        t,pos,h=_centre(b,s,d)
        if pipe:
            lip=base.aircraft_point(b,*pipe)
            reach=base.GAS_X-pipe[0]
            mouth=lip+base.world(0,-reach*cos(base.pitch(b)),-reach*sin(base.pitch(b)))
            delta=mouth-base.wake_point(b,s,0)
            t+=delta.dot(base.world(1,0,0))*(1-.35*_smooth(0,JET_LENGTH,d))
            h+=delta.z
        k=d-.98*(b-CREST)
        # Above the ground layer the old curls stretch at different
        # rates. Vary their spacing as the pressure rolls spread out.
        if b>237:
            stretch=SM(237,263,b)*_smooth(5,24,d)
            k=k+stretch*(1.64*np.sin(k*.186+phase)+.85*np.sin(.362*k-.16*phase)
                          +2.02*np.sin(.069*k+.25*phase))
        wobble=np.sin(.48*k+phase)+.39*np.cos(.96*k-.31*q)
        width=radius(d)
        t=t+width*(.32*q+.22*wobble)*_smooth(.1,10,d)
        h=h+width*(centre(d,b)+.10*wobble*_smooth(0,8,d))
        h=np.maximum(.29,h)
        dz=width*q*(1+.14*wobble*_smooth(.3,6,d))
        dz*=np.where(q<0,np.minimum(1.,(h-.043)/(width*1.22)),1.)
        return _grid(t,pos,h+dz)
    ob=_ribbon(name,mat,stations,across,flow,geo,frames)
    ob.rotation_euler.z=base.YAW
    _activate(ob,base.FIRST['S2'])
    return ob


def _transition(mat):
    for i,pipe in enumerate(base.PIPES):
        s=-1 if pipe[1]<0 else 1
        _wake_strip('Core.%d'%(i+1),mat[s],s,0.,JET_LENGTH,JET_STEPS,
                    lambda d:base.LIP_R+.048+.028*d, lambda d,b:0.,
                    lambda d:.388*SM(.008,1.3,d)**.72*SM(JET_LENGTH,3.25,d),
                    1.39+2.75*i,8,pipe)


def _wake():
    for s in SIDES:
        def radius(d):
            return .91+np.minimum(3.18,.028*d)
        _wake_strip('Paired.'+_side(s),_smoke_material(s,True),s,0.,WAKE_LENGTH,None,
                    radius,lambda d,b:0.,lambda d:1.,16.87*s,8,advection=SOOT_SPEED[s])


def _shed():
    for s in SIDES:
        f=_Field('EMIT_Wake.Fringe.'+_side(s))
        x=f.add(f.x,f.speed(-.719-.092*s))
        mat=_fray(f,x,f.keys('Exhaust',SOOT),True)
        for i,(start,end,c,r,depth) in enumerate(FINES+TAILS):
            def offset(d,b):
                # The edges peel away from different portions of each
                # rolling jet. Larger eddies survive much longer downwind.
                k=d-(.71+.092*s)*(b-CREST)
                scale=.39 if i<2 else .198
                turn=scale*k+2.8*s+i*1.53
                return c*1.53+.354*np.sin(turn)+.182*np.cos(.427*turn+1.3*s)
            _wake_strip(('Edge.' if i<len(FINES) else 'Thread.')+_side(s)+str(i),
                        mat,s,start,end,SHED_STEPS,lambda d:r+.009*d,offset,
                        lambda d:depth*SM(start,.81*start+.19*end,d)*SM(end,.47*end+.53*start,d),
                        5.58*i+9.5*s,4)


def _wash_material():
    """Low remnants that no longer follow the climbing aircraft."""
    f=_Field('EMIT_Groundwash')
    # The entrained air takes longer to arrive at the outer verge. These
    # two moving fronts are the beginning and end of low tail clearance.
    speed=base.HEADWIND/base.FPS
    def age(b,reference):
        return base.station(b)-base.station(reference)+speed*(b-reference)
    frames=range(140,286,5)
    front=f.keys('Approach',[(b,age(b,164)) for b in frames])
    tail=f.keys('Leave ground',[(b,age(b,227)) for b in frames])
    spread=f.ramp(f.add(front,f.mul(-1,f.x)),3,55)
    clear=f.ramp(f.add(f.x,f.mul(-1,tail)),-31,6)
    u=f.add(f.x,f.speed(-1.31))
    v=f.add(f.seed,f.speed(.073))
    cell=f.noise(f.combine(f.mul(u,.23),f.q,v),1.28,3,.57,.26)
    q=f.add(f.q,f.shift(cell,.79,-.395))
    roll=f.noise(f.combine(f.mul(u,.38),q,v),2.3,3,.535,.43)
    blend=f.ramp(f.math('ABSOLUTE',f.q),1,.43)
    above=f.ramp(f.math('ABSOLUTE',q),.91,.12)
    pigment=f.ramp(f.add(f.mul(.62,cell),f.mul(.38,roll)),.367,.63,.042,1.87)
    tau=f.mul(spread,clear,blend,above,pigment,f.depth)
    colour=f.node('MixRGB',f.ramp(q,-.64,.5),
                  (.040,.029,.020,1),(.138,.106,.076,1)).outputs[0]
    return _scatter(f,tau,colour,True)


def _ground_wash():
    """Broadening radial wall jets over the asphalt. Attenuate as their
    sources climb, leaving only a trace of sand-coloured haze over the verge."""
    mat=_wash_material()
    def place(name,s,x0,x1,height,tau,phase,outer):
        stations=np.linspace(x0,x1,WASH_STEPS)
        def flow(d,q):
            u=(d-x0)/(x1-x0)
            envelope=SM(.0,.17,u)*SM(1.,.47,u)
            return d,q,phase,tau*envelope
        def shape(b,samples):
            result=[]
            for d,q in samples:
                u=(d-x0)/(x1-x0)
                lag=d/(base.speed(b)+base.HEADWIND)
                k=d-1.26*(b-211)
                # Enter the narrow jet from below, then turn sideways. The
                # vigorous middle curls fade into much wider, flatter lobes.
                span=(5+(13.3+.91*s)*SM(.04,.75,u) if outer else 1.46+3.45*u)
                a=.43*k+phase+q*.53
                w=sin(a)+.35*sin(1.86*a+q)
                heading=math.radians(base.WIND_FROM-base.HEADING)
                gust=base.WIND_SPEED+1.73*sin(.19*(b-base.FPS*lag))
                drift=-lag*gust*sin(heading)
                if outer:
                    drift*=.47
                t=s*(5.6+span+.75*sin(q*1.73+.65*w))+drift
                amp=height*(.77+.52*SM(0,.46,u))*(1+.21*w)
                z=.045+amp*(1+q)*.64+.16*amp*(1-cos(.71*k+q+phase))
                result.append((t,base.MAIN_X-base.GAS_X-d,z))
            return result
        ob=_ribbon(name,mat,stations,6,flow,shape,range(162,286,3))
        ob.rotation_euler.z=base.YAW
        _activate(ob,164)
    for i,(s,a,b,h,tau) in enumerate(CURLS):
        place('Roll.%d'%i,s,a,b,h,tau,9.37+3.03*i,False)
    for s in SIDES:
        place('Verge.'+_side(s),s,18,207,1.12,.159,8.19*s,True)


def _heat_material(lamp=False):
    """Single traversal through an index gradient. Include a clear path beside
    the refracted one to split the distant lamp. No caustic light is cast."""
    f=_Field('RunwayMirage' if lamp else 'BurntAir')
    if lamp:
        # Low air is lifted and broken into three travelling caustic bands on
        # either side. At their crossings the lower image can briefly vanish.
        # Gentle cell-to-cell variation moving with the field. The narrower
        # rolls advect along the pressure front at the edge of the plume.
        point=f.node('SeparateXYZ',f.node('TexCoord').outputs['Object']).outputs['Y']
        z=f.mul(f.q,1.31)
        coarse=f.combine(f.x,z,f.add(f.seed,f.speed(.041)))
        still=f.noise(coarse,.41,2.25,.47)
        origin=f.add(point,f.speed(.32))
        pos=f.combine(origin,z,f.add(f.seed,f.speed(.090)))
        broad=f.noise(pos,.87,2.25,.47)
        small=f.noise(pos,3.28,1.5,.51)
        fine=f.noise(pos,7.9,1.3,.49)
        # The camera on the apron is higher above the far lights than
        # the one on the seaward verge. The paths cross different strata
        # of the same strip of low air. Bias towards the longer paths.
        elevation=f.node('SeparateXYZ',f.geo['Incoming']).outputs['Z']
        axis=f.add(f.q,f.ramp(elevation,.019,.054,-.215,-.558))
        kink=f.add(axis,f.shift(broad,.47,-.235),f.shift(small,.18,-.09))
        bands=0
        for level,rate,amp,width in MIRAGE_BANDS:
            along=f.add(f.mul(point,.34),f.seed,f.speed(rate))
            curve=f.shift(f.math('SINE',along),amp,level)
            r=f.math('ABSOLUTE',f.add(kink,curve))
            bands=f.add(bands,f.ramp(r,width,.009))
        rim=f.mul(f.ramp(f.math('ABSOLUTE',f.q),.997,.665),
                  f.ramp(f.math('ABSOLUTE',axis),1.24,.39))
        ends=f.mul(f.ramp(point,-104,-68),f.ramp(point,89,61))
        amp=f.mul(rim,ends)
        dy=f.shift(small,1.14,-.57)
        dz=f.add(f.shift(broad,1.42,.153),f.shift(small,.58,-.29),
                 f.shift(fine,.41,-.205),f.mul(.229,bands),f.shift(still,.74,-.37))
        weight=f.mul(amp,f.shift(bands,-.183,.436),f.ramp(still,.29,.67,.74,1.14))
        # Viewed from the opening pipe shot and from beside the tyres,
        # only a shallower part of the gradient lies along the line of sight.
        # At axle height leave the ground and the contact line entirely
        # clear. Only the distant shoulder above them can ripple.
        gate=f.keys('Optical path',[(0,.53),(69,.53),(71,1.),(140,1.),
                                    (141,.58),(209,.58),(211,1.),(282,1.)])
        path=f.keys('Ray bend',[(0,.005),(69,.005),(71,.0149),(140,.0149),
                                (141,.00176),(209,.00176),(211,.012),(282,.012)])
        above=f.keys('Horizon clearance',[(0,0),(140,0),(141,1),(210,1),(211,0),(282,0)])
        fence=f.add(1,f.mul(-1,above,f.ramp(elevation,-.006,-.001)))
        weight=f.mul(weight,gate,fence,f.ramp(elevation,-.027,-.012))
        strength=path
    else:
        # Corrugation on a different scale in each stream. The index gradient
        # vanishes as the hot shear layer entrains cool air.
        x=f.mul(f.add(f.x,f.speed(-.43)),f.shift(f.seed,.056,1))
        xyz=f.combine(x,f.mul(f.q,1.67),f.add(f.seed,f.speed(.108)))
        broad=f.noise(xyz,.88,2.4,.51)
        # Stretch the little billows along the exhaust, and bend them
        # round the larger ones. A faster inner shear rolls underneath.
        curl=f.add(f.q,f.shift(broad,.892,-.446))
        xyz=f.combine(f.mul(x,.687),f.mul(curl,1.89),f.add(f.seed,f.speed(.147)))
        small=f.noise(xyz,3.05,1.5,.52)
        fine=f.noise(xyz,8.13,1.2,.455)
        h=f.math('ABSOLUTE',f.add(f.q,f.shift(broad,.235,-.1175)))
        amp=f.mul(f.ramp(h,.935,.28),f.depth,f.ramp(f.math('ABSOLUTE',f.q),.99,.81))
        dy=f.shift(small,1.48,-.74)
        dz=f.add(f.shift(broad,1.91,-.955),f.shift(fine,.79,-.395),f.shift(small,1.19,-.595))
        # Only bend rays through the hot layer towards the distant field.
        # A transmission ray high into a camera-only sky could show a seam.
        elevation=f.node('SeparateXYZ',f.geo['Incoming']).outputs['Z']
        below=f.ramp(elevation,-.074,-.018)
        loss=f.keys('Mixing',((70,1.),(95,1.01),(107,.94),(120,.987),(140,.849),
                              (196,.81),(213,.688),(226,.633),(240,.73),
                              (251,.68),(266,.771),(280,.72)))
        strength=f.mul(f.ramp(f.x,1.4,31.5,.00678,.00364),loss)
        weight=f.mul(amp,.783,below)
    # Incoming-relative normal rejects incidence bias at the ends of both pans.
    tilt=f.combine(f.mul(dy,-sin(base.YAW)),f.mul(dy,cos(base.YAW)),dz)
    return _bend(f,tilt,amp,strength,weight)


def _bend(f,tilt,amp,strength,weight):
    normal=f.vec('NORMALIZE',f.vec('ADD',f.geo['Incoming'],tilt))
    ior=f.shift(amp,strength,1)
    hot=f.node('BsdfRefraction')
    hot.inputs['Color'].default_value=(1.,1.,1.,1.)
    hot.inputs['Roughness'].default_value=0.
    f.wire(ior,hot.inputs['IOR'])
    f.wire(normal,hot.inputs['Normal'])
    clear=f.node('BsdfTransparent')
    return f.finish(f.node('MixShader',weight,clear.outputs[0],hot.outputs[0]).outputs[0])


def _far_strip():
    """S1, the small window past the right lip. Long grazing rays see
    the inversion over the asphalt ahead of the aeroplane. The nearest
    point of this cross-section is >70 m beyond the camera."""
    f=_Field('ForwardInversion')
    drift=f.add(f.mul(f.x,1.24),f.speed(-.039,35))
    pos=f.combine(drift,f.mul(f.q,4.01),f.speed(.168,35))
    swell=f.noise(pos,1.14,2.37,.528,.105)
    p=f.combine(drift,f.add(f.mul(f.q,3.76),f.mul(.65,swell)),f.speed(.153,35))
    fast=f.noise(p,4.42,1.5,.538)
    tilt=f.shift(fast,.87,-.435)
    dz=f.add(f.shift(swell,2.79,-1.395),f.shift(fast,1.7,-.85))
    normal=f.combine(f.mul(tilt,cos(base.YAW)),f.mul(tilt,sin(base.YAW)),dz)
    amp=f.mul(f.ramp(f.q,-.995,-.72),f.ramp(f.q,.985,.41),f.depth)
    mat=_bend(f,normal,amp,.00528,f.mul(amp,.693))
    def flow(t,q):
        return t,q,0.,SM(2.1,5.8,t)*SM(24.4,21.,t)
    def geo(b,samples):
        return [(t,68.5+4.9*cos(.66*t+q)+2.7*sin(1.14*t-1.66*q),
                 .055+(1.+q)*(2.42+.092*cos(1.6*t))) for t,q in samples]
    ob=_ribbon('Ahead',mat,np.linspace(2.1,24.4,50),6,flow,geo)
    ob.rotation_euler.z=base.YAW
    _activate(ob,1,71)


def _refraction(mat):
    for s in SIDES:
        _wake_strip('Heat.'+_side(s),mat,s,0.,66.,REFRACT_STEPS,
                    lambda d:1.29+np.minimum(2.31,d*.09),lambda d,b:0.,
                    lambda d:SM(0,1.09,d)*SM(66,13,d),1.9*s,4)


def _mirage(mat):
    """An inversion above the hot strip, swept along by the ground wind.
    The angular centre of the band follows the far row of edge lights."""
    for s in SIDES:
        cam=base.FIN_POST if s>0 else base.CLIMB_POST
        height=base.LAMP_H+(cam[2]-base.LAMP_H)*(base.LAMP_T-MIRAGE_T)/(abs(cam[0])+base.LAMP_T)
        shot='S2' if s>0 else 'S4'
        start=base.FIRST[shot]
        end=start+base.LENGTHS[shot]
        def displacement(b):
            j=b-start
            return base.station(b)-base.station(start)+.62*base.HEADWIND*j/base.FPS
        first=base.FIRST['S1' if s>0 else 'S3']
        frames=range(first-2,end+3,2)
        origin=math.floor((displacement(frames[0])-displacement(start-2))/INVERSION_STEP)
        lo=-106.+displacement(start-2)+origin*INVERSION_STEP
        stations=np.arange(lo,91.+displacement(frames[-1]),INVERSION_STEP)
        q=np.linspace(-1,1,3)[None,:]
        def flow(x,q):
            return x,q,2.51*s,1.
        def geo(b,_):
            d=np.clip(stations-displacement(b),-105.,89.)[:,None]
            u=.25*stations[:,None]+s+.061*b
            z=height+.038*np.sin(u)+.026*np.cos(2.15*u-.1*b)
            # S1 only samples the remote shoulder near the edge lamps,
            # clear of the hot bores, the wing and the entire lens corridor.
            across=MIRAGE_T
            if s>0:
                across+=(base.LAMP_T-3.66-MIRAGE_T)*SM(start-1,start-6,b)
            return _grid(s*across,d,np.maximum(.043,z+s*q*.519))
        ob=_ribbon('Lamps.'+_side(s),mat,stations,2,flow,geo,frames)
        ob.rotation_euler.z=base.YAW
        _activate(ob,first,end)


def build():
    """Add the LIFE collection to the scene built by base.build_base()."""
    coll=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(coll)
    _wing_sheets()
    _vortex_rims(_cloud())
    _strands()
    brown={s:_smoke_material(s) for s in SIDES}
    _transition(brown)
    _wake()
    _shed()
    _ground_wash()
    _refraction(_heat_material())
    _mirage(_heat_material(True))
    _far_strip()
    _guide.cache_clear()
