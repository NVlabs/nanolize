"""Transient mixing at the F-1 turbine boundary.

Mantaflow resolves the large scale motion. At 19 cm per cell it cannot
resolve individual fuel streaks at the wall. Integrate a second, periodic
transport problem around each annular feed. Bake the time histories of
mixture, extinction & lean fronts into a packed numerical lookup table.
Evaluate along downstream characteristics INSIDE the VDB, never on a surface.
"""
import bpy
import numpy as np
import math

import base

SEED = 110716
SPOKES = 1024                  # 11.2 mm at radius 1.82
ROWS = 448
ENGINES = 5
SLIP = 38.0                   # m/s, visible fluctuations of the mixing layer
# Azimuth, 1-sigma half width in degrees. Feed-side pairs shelter cool gas.
COOL = (((-91,2.7),(-44,1.3),(-40,1.0),(12,3.1)),
        ((-21,1.1),(74,1.9)), ((49,2.0),), ((115,1.9),), ((-14,1.8),))
DIM = (((-67,6.4),(4,3.2)), ((32,7),), ((66,4.5),), ((102,6),), ((-21,3.4),))
# Azimuth, range second, width in degrees and duration of a lean pocket as
# fed at the lip. It arrives at the reaction front about 72 ms later.
LEAN = ((-87,-.492,3.2,.019),(-19,-.371,5.3,.022),
        (-61,-.296,3.8,.013),(-45,-.176,6.8,.021))
# Two opposed extension igniters. Clocking & slight imbalance are inferred.
PORT = (1.5,2.99,4.76,.22,.83)


def smooth(x):
    x = np.clip(x,0,1)
    return x*x*(3-2*x)


def sector(angle,centre,width):
    d = (angle-math.radians(centre)+math.pi)%math.tau - math.pi
    return np.exp(-.5*(d/math.radians(width))**2)


def profile(rng,n):
    """Periodic manifold fluctuations smoothed over n neighbouring sectors."""
    a = rng.standard_normal(SPOKES)
    k = math.tau*np.fft.rfftfreq(SPOKES)
    a = np.fft.irfft(np.fft.rfft(a)*np.exp(-.5*(k*n)**2))
    return a/max(.001,a.std())


# Extra heat reaches the lip between sheltering feeds. Positions are in
# local engine coordinates, independent of the camera. A narrow hot run
# often sits just beside one of the broader cold streaks.
BLEED = (((-73,3.1,.16),(-58,1.1,.17),(-37,5.1,.19),(-29,1.9,.18),(16,2.5,.15)),
         ((-25,3.7,.18),(-3,2.2,.20),(38,1.2,.14)),
         ((18,4.3,.20),(52,2.3,.16)),
         ((81,3.2,.22),(125,4.,.17)),
         ((-36,4.5,.13),(-11,1.6,.24),(15,4.6,.14),(24,2.6,.18)))


def annulus(i,seconds):
    rng = np.random.default_rng(SEED+29*i)
    a = (np.arange(SPOKES)+.5)*math.tau/SPOKES-math.pi
    dt = seconds[1]-seconds[0]
    running = base.SID in ("S5","S6")
    cold = sum(sector(a,c,w) for c,w in COOL[i])
    group = sum(sector(a,c,w) for c,w in DIM[i])
    feed = .074*profile(rng,21)+.081*profile(rng,5)+.071*profile(rng,1.35)
    feed -= .23*cold+.13*group
    if running:
        # A hot filament and cooler wake on the margins of a feed.
        feed = .67*feed
        for c,w,h in BLEED[i]:
            feed += h*(sector(a,c,w)+.94*sector(a,c-.49*w,.51)-.59*sector(a,c+.32*w,.75))
        feed += (.022,-.019,-.036,.007,-.016)[i]
        feed -= .075*cold+.060*group
    veins = .099*profile(rng,1.7)
    # Mixture fluctuations convected around the feed by a weak residual
    # swirl. Periodic upwind step, diffusive mixing, irregular replenishment.
    film = .11*profile(rng,5)
    width = .11*profile(rng,7)
    step = (1.8 if i%2 else -1.13)*dt*SPOKES/(base.F1_D*math.pi)
    alpha = min(.7,abs(step))
    relax = 1.-math.exp(-dt/(.023 if running else .012))
    steer = .14*profile(rng,39)
    # At mainstage the ignition channel is free. Integrate a thinner,
    # more rapidly mixed shear layer there without changing ignition.
    fine = np.random.default_rng(SEED+611*i+53)
    shear = .21*profile(fine,1.33)
    tex = np.ones((ROWS,SPOKES,4),dtype=np.float32)
    for j,t in enumerate(seconds):
        shifted = np.roll(film,int(np.sign(step)))
        film += alpha*(shifted-film)
        film += .044*(np.roll(film,-1)+np.roll(film,1)-2*film)
        film += .178*math.sqrt(2*relax)*profile(rng,5.2)-relax*film
        width += .176*math.sqrt(2*relax)*profile(rng,8)-relax*width
        veins += (.102 if running else .082)*math.sqrt(relax)*profile(rng,.97 if running else 1.8)-relax*.5*veins
        lean = 0.
        if i==0:
            lean = sum(sector(a,c,w)*math.exp(-.5*((t-t0)/dur)**2) for c,t0,w,dur in LEAN)
        arrival = t-base.GLOW[i]
        # At start the two ignition fronts move into a turbulent, rich film.
        phase = a-PORT[i]
        travel = ((.101,.117,.104,.093,.124)[i]*(1.-np.abs(np.cos(phase)))
                  + .029*steer + .012*(1.-np.cos(phase)))
        front = smooth((arrival-travel+.067)/.064)
        tex[j,:,0] = .475 + feed + (.62 if running else 1.)*film + veins + .24*lean
        tex[j,:,1] = .51 + steer + width - .43*lean
        if running:
            shear += min(.65,1.95*alpha)*(np.roll(shear,int(np.sign(step)))-shear)
            loss = 1.-math.exp(-dt/.0078)
            shear += .137*math.sqrt(2*loss)*profile(fine,.86)-loss*shear
            tex[j,:,2] = .5+shear
        else:
            tex[j,:,2] = front
    return np.clip(tex,0,1)


def boundary_flux(i,seconds):
    """Transport the slower fraction entrained at the outer edge.

    Each sector exchanges heat with its neighbours and the surrounding
    air. A parcel in this layer slips behind the much faster inner sheet.
    Keep separate histories of cross-flow, rotation and oxygen entrainment.
    """
    rng=np.random.default_rng(SEED+356*i+711)
    ds=math.pi*base.F1_D/SPOKES
    dt=seconds[1]-seconds[0]
    # Residual circumferential slip and lifetime of advected eddies.
    slip=(1.92,-1.48,1.22,-1.14,1.64)[i]*dt/ds
    bend=1-math.exp(-dt/.018)
    mix=1-math.exp(-dt/.0113)
    # Windward streams against the liner have more rapid exchange.
    size=(1.,.86,.88,1.08,.81)[i]
    theta=(np.arange(SPOKES)+.5)*math.tau/SPOKES-math.pi
    wall=.8+.42*np.maximum(0,np.cos(theta))**2 if i in (0,3) else 1.
    roll=.13*profile(rng,9)
    oxygen=.15*profile(rng,4)
    lateral=.10*profile(rng,12)
    tex=np.ones((ROWS,SPOKES,4),dtype=np.float32)
    for j in range(ROWS):
        # Advect vorticity and fresh air. The parcel deforms the layer as
        # it turns and breaks down through exchange with the faster flow.
        left=np.roll(roll,1)
        right=np.roll(roll,-1)
        roll+=.10*(left+right-2*roll)-.5*slip*(right-left)
        roll+=bend*(-roll-.48*lateral)+.173*math.sqrt(2*bend)*profile(rng,8.)
        lateral+=bend*(1.31*roll-lateral)
        vel=np.clip(slip+.67*roll,-.72,.72)
        oxygen+=np.maximum(0.,vel)*(np.roll(oxygen,1)-oxygen)+np.maximum(0.,-vel)*(np.roll(oxygen,-1)-oxygen)
        oxygen+=mix*(-oxygen+.52*roll)+.154*math.sqrt(2*mix)*profile(rng,3.)
        fine=.024*profile(rng,1.47)
        tex[j,:,0]=.5+size*wall*(oxygen+fine)
        tex[j,:,1]=.5+size*wall*(roll+.35*oxygen)
        tex[j,:,2]=.5+size*(1.25*lateral+.25*roll)
    # A local difference in phase speed shears the fronts along the
    # interface. Interpolate the transported quantities, preserving their
    # relative phase, to avoid simultaneous steps around the perimeter.
    arc=np.arange(SPOKES)
    lag=4.6*profile(rng,8.7)+1.8*profile(rng,3.5)
    f=np.clip(np.arange(ROWS)[:,None]+lag,0.,ROWS-1.0001)
    k=f.astype(np.int32)
    v=(f-k).astype(np.float32)[...,None]
    return np.clip((1-v)*tex[k,arc]+v*tex[k+1,arc],0,1)


def feed_history(source=annulus,name='JETS_Film mass flux'):
    """U = circumferential position. V = engine number and feed time."""
    first = max(base.T0,min(base.GLOW))-.37
    last = base.T(base.N+2)+.035
    times = np.linspace(first,last,ROWS)
    table = np.concatenate([source(i,times) for i in range(ENGINES)])
    im = bpy.data.images.new(name,SPOKES,ROWS*ENGINES,
                             alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(table.ravel())
    im.update()
    im.pack()
    return im,first,last


class Film:
    """Material helpers. All distances & speeds in stack metres and range time."""
    def __init__(self,mat):
        self.nt = mat.node_tree
        self.N = self.nt.nodes.new
        self.L = self.nt.links.new
        self.ab = next(n for n in self.nt.nodes if n.type=='VOLUME_ABSORPTION')
        self.pv = next(n for n in self.nt.nodes if n.type=='PRINCIPLED_VOLUME')
        self.gate = next(n for n in self.nt.nodes if n.type=='MAP_RANGE')
        self.gate.label='Turbine film burns through'
        self.x,self.y,self.z = next(n for n in self.nt.nodes if n.type=='SEPXYZ').outputs
        self.vdb = {n.attribute_name:n.outputs['Fac'] for n in self.nt.nodes if n.type=='ATTRIBUTE'}
        self.em = self.pv.inputs['Emission Strength']
        self.density = self.pv.inputs['Density']
        self.sigma = self.ab.inputs['Density']
        self.col = self.pv.inputs['Emission Color']

    def wire(self,value,target):
        if hasattr(value,'node'):
            self.L(value,target)
        else:
            target.default_value=value

    def m(self,op,*values):
        n=self.N('ShaderNodeMath')
        n.operation=op
        for i,x in enumerate(values): self.wire(x,n.inputs[i])
        return n.outputs[0]

    def ramp(self,signal,a,b,x=0.,y=1.,linear=False):
        n=self.N('ShaderNodeMapRange')
        n.interpolation_type='LINEAR' if linear else 'SMOOTHSTEP'
        for j,v in enumerate((signal,a,b,x,y)): self.wire(v,n.inputs[j])
        return n.outputs[0]

    def mix(self,weight,a,b):
        n=self.N('ShaderNodeMixRGB')
        for j,v in enumerate((weight,a,b)): self.wire(v,n.inputs[j])
        return n.outputs[0]

    def value(self,name,func,frames=None):
        n=self.N('ShaderNodeValue')
        n.name=n.label=name
        s=n.outputs[0]
        if frames is None: frames=(0,base.N+1)
        for f in frames:
            s.default_value=func(base.T(f))
            s.keyframe_insert('default_value',frame=f)
        return s

    def product(self,x,*s):
        for y in s: x=self.m('MULTIPLY',x,y)
        return x

    def add(self,x,y): return self.m('ADD',x,y)
    def sub(self,x,y): return self.m('SUBTRACT',x,y)
    def mad(self,x,y,z): return self.m('MULTIPLY_ADD',x,y,z)
    def input(self,target): return target.links[0].from_socket
    def modulate(self,target,*gains):
        self.wire(self.product(self.input(target),*gains),target)

    def skin_sample(self,u,v,z):
        """Locate the mean free path inside a ray-march interval.

        The dense film is much thinner than one solver cell. For sampling
        its feed history, integrate to the nearest crossing of the mean
        mixing radius along this segment of the ray. Limit the correction
        on tangents and outside the cooling layer. Neither the gas grids
        nor the extinction boundary are moved. The stack is vertical.
        """
        g=self.N('ShaderNodeNewGeometry')
        ray=self.N('ShaderNodeSeparateXYZ')
        self.L(g.outputs['Incoming'],ray.inputs[0])
        dx,dy,dz=ray.outputs
        rr=self.mad(self.spread,.121,1.78)
        h=self.sub(self.product(rr,rr),self.product(self.radius,self.radius))
        b=self.mad(u,dx,self.product(v,dy))
        a=self.mad(dz,self.product(dz,-1.),1.)
        # Rationalised small root of a*s^2+2*b*s-h=0
        root=self.m('SQRT',self.mad(a,h,self.product(b,b)))
        den=self.add(root,self.m('ABSOLUTE',b))
        step=self.m('DIVIDE',self.product(h,self.m('SIGN',b)),self.m('MAXIMUM',den,1.22))
        ds=self.ramp(step,-.34,.34,-.326,.326,linear=True)
        ds.node.label='Path to dense gas within cell • m'
        return self.mad(dx,ds,u),self.mad(dy,ds,v),self.mad(dz,ds,z)

    def characteristic(self):
        """Fold the five discharge axes onto local cylindrical coordinates."""
        x,y,z=self.x,self.y,self.z
        pitch=base.F1_XY[0][0]
        ax,ay=[self.m('ABSOLUTE',q) for q in (x,y)]
        outer=self.m('GREATER_THAN',self.add(ax,ay),pitch)
        u,v=[self.sub(q,self.product(self.m('SIGN',q),outer,pitch)) for q in (x,y)]
        self.radius=self.m('SQRT',self.mad(u,u,self.product(v,v)))
        self.radius.node.label='Distance to nearest bore axis'
        xs,ys=[self.m('LESS_THAN',q,0.) for q in (x,y)]
        k=self.mad(self.mad(xs,-2.,3.),ys,xs)
        self.engine=self.mad(self.sub(k,4.),outer,4.)
        if base.SID=='S5':
            self.spread=self.ramp(z,0.,-3.)
            u,v,z=self.skin_sample(u,v,z)
        angle=self.mad(self.m('ARCTAN2',v,u),1/math.tau,.5)
        atlas,first,last=feed_history()
        # Use linear keys for the clock. More than two avoids Bézier ease.
        t=self.value('Feed time',lambda t:t,range(-1,base.N+3))
        self.t=t
        def sample(track,arc,speed,description):
            lag=self.mad(z,1/speed,t)
            time=self.ramp(lag,first,last,.5/ROWS,1.-.5/ROWS,linear=True)
            vv=self.product(self.add(self.engine,time),1/ENGINES)
            coords=self.N('ShaderNodeCombineXYZ')
            self.L(arc,coords.inputs[0])
            self.L(vv,coords.inputs[1])
            im=self.N('ShaderNodeTexImage')
            im.label=description
            im.image=track
            self.L(coords.outputs[0],im.inputs[0])
            split=self.N('ShaderNodeSeparateXYZ')
            self.L(im.outputs[0],split.inputs[0])
            return split.outputs

        if base.SID=='S5':
            boundary,_,_=feed_history(boundary_flux,'JETS_Edge exchange')
            air,roll,bend=sample(boundary,angle,14.3,'Outer film • oxygen, roll and lateral drift')
            self.air=self.sub(air,.5)
            self.roll=self.sub(roll,.5)
            drift=self.product(self.sub(bend,.5),self.spread)
            angle=self.mad(drift,.0082,angle)
        self.heat,self.width,self.front=sample(atlas,angle,SLIP,'Advected mixture • arc by launch time')

    def attenuate(self,weight):
        for target in (self.density,self.em,self.sigma):
            self.modulate(target,weight)

    def ignition(self):
        """Transient colour from the flame grid and fuel-rich turbine sheet."""
        self.characteristic()
        heat=self.heat
        # Ramp the dense first cells until the hot fronts have met.
        self.gate.inputs[1].default_value=-5.55
        self.gate.inputs[2].default_value=.025
        self.gate.inputs[4].default_value=.43
        fl=self.vdb['flame']
        fuel=self.vdb['density']
        # Limit angular contrast to the annular region that carries
        # turbine gas. It diffuses rapidly after the first diameter.
        inner=self.ramp(self.radius,.58,1.35)
        outer=self.ramp(self.radius,1.77,2.29,1.,0.)
        annular=self.product(inner,outer)
        wall=self.product(annular,self.ramp(self.z,-5.46,-1.42))
        streak=self.mad(self.sub(heat,.51),wall,.503)
        hot=self.ramp(streak,.11,.89,.39,1.59)
        # Keep less luminous, cool gas along the edges between neighbours
        # until entrainment has had a diameter or so to close the gaps.
        sides=self.ramp(self.radius,1.56,2.16)
        opening=self.product(sides,self.ramp(self.z,-7.42,-2.61))
        # Self absorption in the leading slug of fuel. Its flame grid
        # first appears one sample after the density. The fuel is luminous
        # earlier at the igniter ports and stays dark on the cold bow.
        caught=self.ramp(fl,.027,.78)
        early=self.ramp(fuel,.018,.052,1.,0.)
        centre=self.ramp(fuel,.009,.033,.24,1.)
        advance=self.mad(self.sub(self.front,centre),wall,centre)
        gain=self.product(advance,hot)
        lip=self.ramp(self.z,-2.10,-.15)
        kindle=self.product(early,wall,self.front,lip,54.)
        # Through the low gap the head rolls into fresh air. Dilution
        # reduces extinction, so the hot gas behind it lights the wet liner.
        open_flow=self.ramp(self.z,-2.48,-6.94)
        clear=self.mad(open_flow,-.38,1.)
        ember=self.product(fuel,self.add(kindle,self.ramp(fl,.05,.58,.97,.32)))
        # Metal and sooty exhaust screen the opposite sky. Most visible
        # orange comes from burning *between* the pockets of cooler fuel.
        skin=self.ramp(self.width,.15,.83,1.38,.74)
        neck=self.ramp(self.z,-.54,-3.41,.29,1.)
        interface=self.product(caught,self.ramp(fuel,.015,.085,.67,1.23),neck)
        energy=self.mad(self.input(self.em),1.24,self.add(interface,ember))
        self.wire(self.product(energy,gain),self.em)
        hue=self.mad(fl,.64,self.mad(open_flow,.17,self.product(streak,.45)))
        self.wire(self.mix(self.ramp(hue,.27,.92),
                           (1.,.073,.003,1.),(1.,.319,.013,1.)),self.col)
        self.ab.inputs['Color'].default_value=(.198,.085,.018,1.)
        self.modulate(self.sigma,self.ramp(streak,.23,.93,.97,.52))
        # The initial fuel mist has a higher opacity per unit mass.
        # Attenuate according to local flame progress and droplet loading.
        fresh=self.product(self.ramp(self.z,-4.31,-2.86),outer)
        # Only the first rich head is packed with unburnt droplets.
        # Past it the same mass is dispersed between neighbouring jets.
        load=self.mad(fresh,self.ramp(fuel,.028,.098,51.,0.),7.75)
        rich=self.ramp(fl,.24,.79,1.28,.46)
        sheltered=self.mad(self.sub(skin,1.),wall,1.)
        self.wire(self.product(fuel,load,rich,sheltered,clear),self.density)
        # Noise refinement leaves faint traces one sample before ignition.
        # Gate those out per engine at the half-frame boundary. The collar
        # is fully open once the first hot patch reaches the turbine sheet.
        delay=base.GLOW[0]
        for k in range(1,ENGINES):
            diff=base.GLOW[k]-base.GLOW[k-1]
            delay=self.mad(self.m('GREATER_THAN',self.engine,k-.5),diff,delay)
        alive=self.ramp(self.sub(self.t,delay),-.5/base.RATE,-.145/base.RATE)
        # At first only the oxygenated crests show outside the radius.
        # Do not let the five optically thin shrouds merge too early.
        crest=self.ramp(fl,.04,.77,.083,.71)
        shroud=self.mad(opening,self.sub(crest,1.),1.)
        self.attenuate(self.product(alive,self.ramp(self.z,.095,-.015),shroud))

    def turbine(self):
        """Resolve a cool outer film against the much hotter flow inside it."""
        self.characteristic()
        r=self.radius
        fl=self.vdb['flame']
        d=self.vdb['density']
        # The colder the local mixture the further down it burns through.
        # Reuse the shared axial gate so both soot and light move together.
        front=self.mad(self.width,.48,-.24)
        front=self.mad(self.heat,-.139,self.add(.076,front))
        # The fast outer layer shows best at the ragged edge where the
        # film is consumed. It contributes less close to the wall.
        shear=self.sub(self.front,.5)
        if base.SID=='S5':
            # The axial mixing length depends more strongly on local
            # entrainment here than on the narrow streaks at the lip.
            front=self.mad(front,.66,self.product(self.roll,.119))
            front=self.mad(self.air,-.25,front)
            # Breakthrough begins near the axis, even for each partial
            # filament. Keep the scattered halo clear of the cold film.
            front=self.product(front,self.ramp(r,1.88,2.18,1.,.04))
            front=self.add(front,self.ramp(r,1.65,1.95,.004,.052))
        else:
            front=self.mad(shear,.275,front)
        front=self.mad(self.sub(1.,fl),.11,front)
        self.wire(self.add(self.z,front),self.gate.inputs[0])
        self.gate.inputs[1].default_value=-base.DARK-.063
        self.gate.inputs[2].default_value=-base.DARK+.222
        self.gate.inputs[4].default_value=.0005
        burning=self.gate.outputs[0]
        # Match the true inside diameter of the nozzle extension at exit.
        # Let the layer spread and mix into the surrounding gas downstream.
        spread=self.spread if base.SID=="S5" else self.ramp(self.z,0.,-3.)
        edge=self.mad(self.width,.164,.035)
        edge=self.mad(shear,.049,edge)
        if base.SID=='S5':
            edge=self.mad(self.roll,.109,edge)
            edge=self.mad(self.air,.057,edge)
        edge=self.mad(spread,edge,base.F1_D*.5-.036)
        veil=self.ramp(self.sub(r,edge),-.043,.067,1.,0.)
        plane=self.ramp(self.z,.026,-.005)
        shape=self.mad(self.sub(1.,veil),self.ramp(self.z,-2.32,-3.60),veil)
        # Gas absorption in a thin dense outer mixing layer gives optical
        # depth quickly. Most visible light here is in that same layer.
        shell=self.ramp(self.sub(r,edge),-.19,-.061,.32,1.)
        absorb=self.product(d,shell,veil,self.ramp(self.heat,.05,.98,141.,100.))
        self.wire(self.mad(self.sub(1.,burning),absorb,self.input(self.sigma)),self.sigma)
        self.ab.inputs['Color'].default_value=(.24,.103,.019,1.)
        heat=self.heat
        if base.SID=='S5':
            mixout=self.ramp(self.z,-.51,-2.49,1.,.58)
            heat=self.mad(self.sub(heat,.5),mixout,.5)
        light=self.mad(self.m("POWER",heat,3.06),.547,.025)
        light=self.product(light,self.mad(shear,1.11,1.))
        if base.SID=='S5':
            # Lower down, hot flecks at the reaction surface are lit
            # through the semi-transparent edge of cool exhaust.
            eddy=self.product(self.air,spread)
            light=self.product(light,self.mad(eddy,.72,1.))
        light=self.product(light,self.ramp(self.z,-.075,-2.22,1.42,.48))
        # Cool film thermal emission is proportional to its optical depth.
        if base.SID=='S5':
            fringe=self.ramp(self.z,-1.69,-2.59)
            leak=self.ramp(self.air,-.24,.46,.0,.073)
            light=self.mad(fringe,leak,light)
            # Reflected radiation from the belt below reaches the optically
            # thin outer face first. Keep soot between these narrow flashes.
            embers=self.ramp(self.z,-2.25,-2.89,.0,.375)
            pressure=self.ramp(self.heat,.17,.83,.24,1.)
            light=self.mad(embers,pressure,light)
        thermal=self.product(absorb,light,self.sub(1.,burning))
        # Newly exposed, hot particles at the thin mixing front. Energy
        # scales with the concentration of burning gas, not just depth.
        sheet=self.product(d,fl,burning,123.)
        hot=self.add(self.input(self.em),sheet)
        self.wire(self.add(hot,thermal),self.em)
        brown=self.mix(self.heat,(1.,.194,.136,1.),(1.,.368,.141,1.))
        gold=self.mix(fl,(1.,.405,.011,1.),(1.,.79,.092,1.))
        self.wire(self.mix(self.ramp(burning,.0006,.32),brown,gold),self.col)
        self.attenuate(self.product(shape,plane))

    def exterior(self):
        # At the S2/S3 cut none of the chambers is at mainstage yet.
        # Continue the gas-generator red through the low gap. Go white as
        # main propellants arrive, underneath BURST's separate deck roll.
        if base.SID=='S3':
            def step(t):
                x=min(1.,max(0.,(t+3.76)/.62))
                return x*x*(3.-2.*x)
            transition=self.value("Main flow",step,range(0,base.N+2))
            self.modulate(self.em,self.mad(transition,.96,.04))
            self.wire(self.mix(transition,(1.,.134,.008,1.),self.input(self.col)),self.col)
        self.attenuate(self.ramp(self.z,.08,-.025))

    def handover(self):
        """Feather gas at the handoff to the trench inside the dark margins."""
        side=self.m('MAXIMUM',self.m('ABSOLUTE',self.x),self.m('ABSOLUTE',self.y))
        keep=self.ramp(side,base.RIM-.31,base.RIM+.66,1.,0.)
        world=self.N('ShaderNodeNewGeometry')
        split=self.N('ShaderNodeSeparateXYZ')
        self.L(world.outputs['Position'],split.inputs[0])
        low=self.ramp(split.outputs[2],base.APRON_Z-.025,base.APRON_Z+.92)
        self.attenuate(self.product(keep,low))

    def black_soot(self):
        """Optically thick kerosene soot is nearly completely absorbing.
        Neglect its few percent of re-scatter. Retain the same VDB extinction,
        flame and temperature fields, and both direct and reflected emission.
        """
        output=next(n for n in self.nt.nodes if n.type=='ADD_SHADER')
        em=self.N('ShaderNodeEmission')
        em.label='Hot particles'
        self.wire(self.input(self.col),em.inputs[0])
        self.wire(self.input(self.em),em.inputs[1])
        self.wire(em.outputs[0],output.inputs[0])
        self.wire(self.add(self.input(self.sigma),self.input(self.density)),self.sigma)
        self.nt.nodes.remove(self.pv)

    def arrange(self):
        """Leave a readable signal path, from the gas grids to the closures."""
        nt=self.nt
        out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
        depths={}
        def visit(node,k):
            if depths.get(node,-1)>=k:
                return
            depths[node]=k
            for sock in node.inputs:
                for link in sock.links:
                    visit(link.from_node,k+1)
        visit(out,0)
        rows={}
        for n in list(nt.nodes):
            if n not in depths:
                nt.nodes.remove(n)
                continue
            k=depths[n]
            y=rows.get(k,0)
            n.location=(-k*255,y)
            rows[k]=y-(540 if n.type in ('TEX_IMAGE','PRINCIPLED_VOLUME','TEX_COORD','NEW_GEOMETRY') else 340)
