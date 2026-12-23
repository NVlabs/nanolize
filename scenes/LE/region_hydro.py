"""Hydrogen above the sensible atmosphere. Refine the six shared gas.fans.

The tracking lens sees a pressure boundary by integration through a
curved volume. The short jets and their local returns survive into the aft view.
Only the HYDRO components of BASE_Stage are touched. Keep Thrust and
Balance wired last so the lighting pass can trim the emission separately.

Metres in each nozzle's own coordinates. d is axial distance aft, r is
radial distance, w the local shell radius, q = r/w and z the fractional
distance to extinction. All clocks use range seconds. No frame handlers.
"""

from math import cos, sin, radians, tau, exp
from random import Random
import base as b

N_JETS = len(b.J2_XY)
SEED = 506

# Linear gains at the last multiply in each material.
TRACK_GAIN = .61
MOUTH_GAIN = .789
TRACK_MOUTH_GAIN = .362
WATTS = 15.
LIGHT_REACH = 7.

# Spindle radius and radiance estimated from FBR staging 04.
REACH = 460.
MOUTH_LENGTH = 1.03 if b.AFT else 15.
AFT_DECAY = 24.8   # inverse metres, about 4 cm to 1/e at the lip
FLARE = 39.4       # additional radius as the envelope flattens
BEND = .0109       # inverse relaxation distance in metres
BOUND_RATIO = 1.72 # integration mesh only, independent of the luminous radius
FLOW_SPEED = 91.   # apparent motion of pressure fluctuations in m/s
# Mainstage distances, axial sigma, gain and outboard sector. Oriented
# in the radial plane of engines 1 and 3. Widths are reconstructions.
HIGH = ((17.,5.5,.47,1),(48.,11.,.56,-1),(98.,21.,.48,1))
LOW = ((187.,21.,-.34,-1),(257.,30.,-.43,1))
SHEAR = ((1.,.714,.24,.102,.25),(-1.,.67,.13,.073,.31))
THROAT = b.J2_D * .5
R0 = b.J2_CIRCLE * .5 + THROAT
# Linear light, matched in order to the four outboards and centre.
MILK = ((.433,.649,1.),(.461,.694,1.),(.319,.568,1.),
        (.407,.665,1.),(.367,.620,1.))
# Centre of the bright returning part of each expanding jet.
# The two near lamps sample the outboard shoulders of jets 2 and 3.
# An axial lamp falls in the shadow of its own lip. Off axis the rim,
# straps and fasteners split up the return, especially on the right bell.
# angle [station degrees], offset, distance from lip, effective radius.
PATCH = ((40.,.43,.73,.63),(190.,1.036,.62,.48),
         (166.,1.173,.615,.523),(325.,.48,.71,.62),(14.,.07,.69,.59))
REACH_VAR = (.89,1.07,1.13,.98,1.)
MERGE = (.94,.90,1.,.92,.86)


def _arrange(tree):
    """Leave the native controls findable in the saved shader editor."""
    parents = {n: [] for n in tree.nodes}
    for link in tree.links:
        parents[link.to_node].append(link.from_node)
    depth = {}
    def place(node, column):
        if depth.get(node,-1) >= column:
            return
        depth[node] = column
        for parent in parents[node]:
            place(parent,column+1)
    place(next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL'),0)
    row = {}
    for node, column in depth.items():
        y = row.get(column,0)
        node.location = (480 - 212*column,y)
        node.select = False
        if node.type == 'MATH' and node.name not in ('Thrust','Balance'):
            node.hide = True
        elif node.name in ('Thrust','Balance'):
            node.label = node.name
        row[column] = y - (74 if node.hide else 480)


class Field:
    """Small helpers to wire a scalar field in the existing fan material."""
    def __init__(self, obj, step, balance):
        self.mat = obj.data.materials[0]
        self.mat.cycles.emission_sampling = 'NONE'
        self.mat.cycles.volume_step_rate = step
        nt = self.mat.node_tree
        self.link = nt.links.new
        self.nodes = nt.nodes
        for node in list(self.nodes):
            if node.type in {'EMISSION','OUTPUT_MATERIAL','TEX_COORD','SEPXYZ'}:
                continue
            if node.name not in {'Balance','Thrust'}:
                self.nodes.remove(node)
        self.emit = next(n for n in self.nodes if n.type=='EMISSION')
        sep = next(n for n in self.nodes if n.type=='SEPXYZ')
        self.nodes['Balance'].inputs[1].default_value = balance
        self.x, self.y, z = sep.outputs
        self.d = self.mul(z, -1.)
        self.r = self.op('SQRT',self.add(self.mul(self.x,self.x),self.mul(self.y,self.y)))

    def op(self, operation, *args, clamp=False):
        n = self.nodes.new('ShaderNodeMath')
        n.operation = operation
        n.use_clamp = clamp
        for src, dst in zip(args,n.inputs):
            if isinstance(src, (float,int)):
                dst.default_value = src
            else:
                self.link(src,dst)
        return n.outputs[0]

    def add(self,a,c):
        return self.op('ADD',a,c)

    def mul(self,a,c):
        return self.op('MULTIPLY',a,c)

    def div(self,a,c):
        return self.op('DIVIDE',a,c)

    def sub(self,a,c):
        return self.op('SUBTRACT',a,c)

    def mad(self,a,c,d):
        return self.op('MULTIPLY_ADD',a,c,d)

    def bell(self,u):
        return self.op('EXPONENT', self.mul(-.5,self.mul(u,u)))

    def value(self, label, keys, linear=False):
        node = self.nodes.new('ShaderNodeValue')
        node.name = node.label = label
        out = node.outputs[0]
        for t,v in keys:
            out.default_value = v
            out.keyframe_insert('default_value',frame=b.frame_at(t))
        if linear:
            curve = next(c for c in self.mat.node_tree.animation_data.action.fcurves
                         if c.data_path==out.path_from_id('default_value'))
            for key in curve.keyframe_points:
                key.interpolation='LINEAR'
        return out

    def smooth(self, val, lo, hi):
        node = self.nodes.new('ShaderNodeMapRange')
        node.interpolation_type = 'SMOOTHERSTEP'
        node.inputs[1].default_value = lo
        node.inputs[2].default_value = hi
        self.link(val,node.inputs[0])
        return node.outputs[0]

    def noise(self, label, x, y, z, detail):
        axes = self.nodes.new('ShaderNodeCombineXYZ')
        for i,src in enumerate((x,y,z)):
            self.link(src,axes.inputs[i])
        node = self.nodes.new('ShaderNodeTexNoise')
        node.label = label
        node.inputs['Scale'].default_value = 1.
        node.inputs['Detail'].default_value = detail
        node.inputs['Roughness'].default_value = .5
        self.link(axes.outputs[0],node.inputs['Vector'])
        return self.sub(node.outputs['Fac'],.5)

    def finish(self, density, color):
        if isinstance(color,tuple):
            self.emit.inputs['Color'].default_value = (*color,1.)
        else:
            self.link(color,self.emit.inputs['Color'])
        self.link(density, self.nodes['Thrust'].inputs[0])
        _arrange(self.mat.node_tree)


def _pressure_radius(d):
    # Loose enclosing profile only. The true boundary is a smooth field.
    return R0 + FLARE*(1.-exp(-d*BEND))


def _bound(obj, profile, sides=48):
    """Fit the integration mesh to the gas. No distant empty cone."""
    mesh = obj.data
    verts,faces = [],[]
    for d,r in profile:
        for i in range(sides):
            a = tau*i/sides
            verts.append((r*cos(a), r*sin(a), -d))
    for start in range(0,len(verts)-sides,sides):
        for i in range(sides):
            u,v = start+i, start+(i+1)%sides
            faces.append((u,u+sides,v+sides,v))
    faces.append(tuple(range(sides)))
    faces.append(tuple(reversed(range(len(verts)-sides,len(verts)))))
    mesh.clear_geometry()
    mesh.from_pydata(verts,[],faces)
    mesh.update()


def _ripple(g, w):
    """Advect the three pressure scales along the same expanding streamlines."""
    t0 = b.J2_START
    clock = g.value('Convection', [(t0, SEED*.01),(t0+6.,SEED*.01+6.*FLOW_SPEED)],True)
    phase = g.sub(g.d,clock)
    span = g.mul(.36,w)
    variation = g.noise('Interface',g.div(g.x,span),g.div(g.y,span),
                        g.div(phase,25.),2.15)
    # Fine structure is drawn out axially. Keep its principal time
    # scale above five tracking exposures to avoid a boiling contour.
    span = g.mul(.079,w)
    grain = g.noise('Mixing',g.div(g.x,span),g.div(g.y,span),
                    g.div(phase,31.),1.45)
    # A longer-lived compression changes the surface brightness as
    # well as the spread of the narrow interface. It is advected aft.
    broad = g.noise('Compression',g.div(g.x,w),g.div(g.y,w),
                    g.div(phase,61.),1.5)
    return variation, grain, broad


def _mixing(g,s,w,variation,grain):
    """Two unequal pale strands from the shearing edges of J-2s 1 and 3."""
    t = g.div(g.mul(.707107,g.sub(g.x,g.y)),w)
    # Between each outboard and the centre a slipstream opens more
    # slowly than the outer pressure boundary. Both get lost in the wash.
    near = g.div(1.,g.mad(.024,g.d,1.))
    cross = g.bell(g.div(t,.218))
    streams = []
    for sign,start,rate,width,contrast in SHEAR:
        offset = g.mad(.158,variation,g.mad(rate,near,start-rate))
        lane = g.bell(g.div(g.mad(-sign,offset,s),width))
        streams.append(g.mul(contrast,lane))
    fleck = g.op('MAXIMUM',.09,g.mad(4.1,grain,g.mad(2.7,variation,1.)))
    return g.mul(g.mul(cross,g.mul(near,near)),g.mul(fleck,g.add(*streams)))


def _interface(g,s,run,variation):
    """Wide, weak compressions followed by rarefactions as the flow expands.
    Their envelope grows as chamber pressure comes up. A short wavelength
    pressure variation travels through them, sharing the fan coordinates.
    """
    sectors = {1:g.smooth(s,.29,1.),-1:g.smooth(s,-.29,-1.)}
    d = g.div(g.d,g.mad(.37,run,.63))
    dist = g.mad(15.,variation,d)
    modulation = 0.
    for at,sigma,amount,side in HIGH+LOW:
        local = g.bell(g.div(g.sub(dist,at),sigma))
        modulation = g.mad(g.mul(sectors[side],amount),local,modulation)
    return modulation


def _spindle(obj):
    obj.hide_render = b.AFT
    if b.AFT:
        return
    obj.location.z = b.J2_Z
    # Leave space beyond the q=1.33 fade. Tighter bounds gave a fine
    # line where the dark ullage volumes cross the upper limb at S3 f70.
    _bound(obj,[(d,min(57.,_pressure_radius(d)*BOUND_RATIO))
                for d in (0.,8.,22.,48.,80.,130.,180.,240.,330.,REACH)])
    g = Field(obj, 1.62, TRACK_GAIN)
    d = g.d
    z = g.div(d, REACH)
    run = g.value('Pressure rise',[(b.J2_START,.24),(164.,.48),(165.25,.76),(b.MAINSTAGE,1.)])
    end = g.smooth(z,.36,1.)
    # At the exits the expansion starts steeply. Let that extra
    # divergence die away by the first vehicle length as the five
    # nozzles settle into a single pressure envelope.
    flare = g.sub(1.,g.op('EXPONENT',g.mul(-BEND,d)))
    relax = g.op('EXPONENT',g.mul(-.068,d))
    opening = g.mad(g.mul(.235,d),relax,g.mul(FLARE,flare))
    growth = g.mul(opening,g.mad(.125,run,.875))
    w = g.mul(g.add(growth,R0),g.mad(-.19,end,1.))
    variation,grain,broad = _ripple(g,w)
    s = g.div(g.mul(.707107,g.add(g.x,g.y)),w)
    pressure = _interface(g,s,run,variation)
    q = g.div(g.r,w)
    radius = g.mad(.216,variation,g.mad(.063,grain,g.mad(.062,pressure,1.)))
    delta = g.sub(q,radius)
    # The compressed boundary is a little hotter than the more diffuse
    # shoulder. Keep the centre optically thin through the dead stage.
    compression = g.op('MULTIPLY_ADD',2.65,broad,.49,clamp=True)
    sigma = g.mul(g.mad(.041,z,.019),g.mad(-.81,compression,1.37))
    fringe = g.bell(g.div(delta,sigma))
    shoulder = g.bell(g.div(g.add(delta,.021),g.mad(.028,s,.136)))
    rim = g.mul(g.mad(2.21,compression,.46),fringe)
    # The cooler gas entrained at the inside of the pressure surface
    # spreads out where that surface is weak. It rejoins the hot skin in
    # compression. Use the same drifting parcels for position and light.
    lag = g.mad(-.104,compression,g.mad(.18,variation,.147))
    slip = g.bell(g.div(g.add(delta,lag),g.mad(.03,z,.033)))
    caught = g.op('MULTIPLY_ADD',3.8,grain,g.mad(-2.2,variation,.48),clamp=True)
    rim = g.mad(g.mul(.24,caught),slip,rim)
    # The centre-to-outboard spacing is 2.665 m. The flaring streams
    # first touch after about 0.6 m. Brightening is confined to that
    # mixing zone and falls away well before the retreating tank.
    merge = g.bell(g.div(g.sub(d,1.42),1.19))
    overlap = g.mul(g.op('SUBTRACT',1.,g.mul(q,q),clamp=True),
                    g.mad(.31,merge,g.mad(.096,relax,.004)))
    body = g.mad(.034,shoulder,rim)
    # Expansion mixes out the fine structure first.
    flecks = g.mad(g.mad(-1.4,z,2.35),grain,1.)
    mottling = g.op('MAXIMUM',.08,g.mad(2.73,variation,flecks))
    body = g.mad(body,g.mul(mottling,g.add(1.,pressure)),overlap)
    body = g.add(body,_mixing(g,s,w,variation,grain))
    # Expansion dilutes the shell. At the tangents it has a longer column
    # along the sightline, with the same shader from every angle.
    energy = g.mad(.133,g.bell(g.div(d,19.)),.209)
    tail = g.mul(g.mad(-.51,z,1.),g.sub(1.,end))
    # Native first-arrival time, inside the existing Thrust gate.
    front = g.value('Arrival',[(b.J2_START,0.),(b.J2_START+.24,640.)],True)
    gate = g.smooth(g.sub(front,d),0.,138.)
    edge = g.mul(g.smooth(q,1.33,1.17),g.smooth(d,.19,1.28))
    rise = g.mad(.70,run,.30)
    field = g.mul(g.div(g.mul(energy,body),w),g.mul(tail,g.mul(edge,rise)))
    density = g.mul(gate,field)
    mix = g.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (.272,.558,1.,1.)
    mix.inputs['B'].default_value = (.585,.84,1.,1.)
    g.link(fringe,mix.inputs['Factor'])
    g.finish(density,mix.outputs['Result'])


def _return_path(i):
    """Sample the same bright sector for the light and the emitting gas."""
    angle,offset,distance,_ = PATCH[i]
    rng = Random(SEED+37*i)
    t = b.T(0)-.18
    while t < b.T(b.N+1)+.24:
        arc = radians(angle)+rng.uniform(-.055,.055)
        rho = offset+rng.uniform(-.019,.019)
        depth = distance+rng.uniform(-.012,.012)
        yield t,arc,rho,depth
        t += rng.uniform(.093,.236)


def _aft_flow(g,i,width,q,core):
    """Look almost down the jet. Only the first few cm light the silhouettes.

    Use the azimuth of a streamline so the boundary layer keeps its fine
    structure as it expands. A slow change of mixture in each sector and
    a faster modulation of the thin filaments are integrated together.
    """
    t = b.RELEASE
    speed = (6.1,5.3,6.7,5.9,6.2)[i]
    phase = g.value('Discharge',[(t-1.,i*9.),(t+5.,i*9.+6.*speed)],True)
    nx,ny = g.div(g.x,g.r),g.div(g.y,g.r)
    coarse = g.noise('Injector sectors',g.mul(7.,nx),g.mul(7.,ny),
                     g.mad(4.8,g.d,g.mul(-.312,phase)),1.4)
    # Neighbouring filaments shear across one another as the layer
    # thickens. Diffusion quickly takes out the fine contrast.
    fine = g.noise('Film mixing',g.mad(51.,nx,coarse),g.mad(51.,ny,coarse),
                   g.mad(16.,g.d,g.mul(-1.,phase)),1.2)
    # At the plane of the metal seat the gas is inside the rolled
    # land. The luminous boundary softens downstream of that lip.
    spread = g.mad(.18,g.d,.036)
    crest = g.mad(.052,coarse,.939)
    sheath = g.bell(g.div(g.sub(q,crest),spread))
    seat = g.smooth(g.mad(-.43,g.d,q),.982,.948)
    body = g.mad(1.13,sheath,g.mul(.65,g.mul(core,core)))
    fine = g.mul(fine,g.smooth(g.d,.103,.012))
    light = g.op('MAXIMUM',.03,g.mad(4.3,fine,g.mad(3.36,coarse,.98)))
    if i in (1,2):
        # Keep the strongest return on the same part of the rim as
        # the glow. Key the azimuth in the shader with no driver.
        arc = g.value('Return sector',[(t,a) for t,a,_,_ in _return_path(i)])
        facing = g.mad(nx,g.op('COSINE',arc),g.mul(ny,g.op('SINE',arc)))
        light = g.mul(light,g.mad(1.19,g.smooth(facing,.64,.99),.54))
    decay = g.mad(15.,coarse,-AFT_DECAY)
    fade = g.op('EXPONENT',g.mul(decay,g.d))
    return g.mul(g.mul(body,seat),g.mul(light,fade)), MILK[i]


def _tracking_flow(g,i,width,q,core):
    """Small hot centres and the longer-lived, much fainter overlapping jets."""
    t = b.J2_START
    speed = (4.9,5.7,4.3,4.6,5.1)[i]
    phase = g.value('Discharge',[(t,i*7.4),(t+6.,i*7.4+6.*speed)],True)
    scale = g.div(5.3,width)
    entrained = g.noise('Mixing',g.mul(g.x,scale),g.mul(g.y,scale),
                        g.mad(-.28,g.d,phase),1.8)
    # When adjacent jets start to intersect, their shear layers broaden.
    # Compress the hot centre inside this cooler expanding fan. The light
    # at the rim and on axis shares the same local mixture fluctuations.
    spread = g.mad(.096,g.smooth(g.d,.14,2.3),.063)
    crest = g.mad(.12,entrained,.865)
    sheath = g.bell(g.div(g.sub(q,crest),spread))
    fall = g.op('EXPONENT',g.mul(-.91/REACH_VAR[i],g.d))
    skin = g.mad(.416,sheath,g.mul(.35,g.mul(core,core)))
    pin = g.bell(g.div(q,g.mad(.076,fall,.092)))
    body = g.mad(g.mul(5.8,pin),fall,g.mul(skin,g.mad(.91,fall,.165)))
    body = g.mul(body,g.op('MAXIMUM',.08,g.mad(4.4,entrained,1.)))
    mix = g.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*MILK[i],1.)
    mix.inputs['B'].default_value = (.94,.93,1.,1.)
    g.link(g.mul(core,g.smooth(g.d,2.17,0.)), mix.inputs['Factor'])
    return body, mix.outputs['Result']


def _mouth(obj,i):
    x,y = b.J2_XY[i]
    obj.location = (x,y,b.J2_Z)
    g = Field(obj, 1.36 if b.AFT else 1.78, MOUTH_GAIN if b.AFT else TRACK_MOUTH_GAIN)
    # Keep all six original integration bounds. Only the light within
    # them changes. The near mouths flare, then mix inside the fan.
    if b.AFT:
        profile = [(d,1.20*(THROAT+.455*d)) for d in (0.,MOUTH_LENGTH)]
        width = g.mad(.455,g.d,THROAT)
        z = g.div(g.d,MOUTH_LENGTH)
    else:
        profile = [(d,1.25*(THROAT+.194*d+.635*(1.-exp(-.75*d))))
                   for d in (0.,.45,1.5,3.5,MOUTH_LENGTH)]
        reach = g.value('Starting length',[(b.J2_START,.29*REACH_VAR[i]),
                        (164.3,.73*REACH_VAR[i]),(b.MAINSTAGE,MERGE[i])])
        z = g.div(g.d,g.mul(MOUTH_LENGTH,reach))
        bend = g.sub(1.,g.op('EXPONENT',g.mul(-.75,g.d)))
        width = g.mad(.635,bend,g.mad(.194,g.d,THROAT))
    _bound(obj,profile,32)
    q = g.div(g.r,width)
    core = g.op('SUBTRACT',1.,g.mul(q,q),clamp=True)
    flow = _aft_flow if b.AFT else _tracking_flow
    body,color = flow(g,i,width,q,core)
    end = g.mul(g.smooth(z,1.,0.),g.smooth(q,1.17,1.045))
    thin = g.div(THROAT**2,g.mul(width,width))
    g.finish(g.mul(body,g.mul(thin,end)),color)


def _return(obj,i):
    x,y = b.J2_XY[i]
    angle,offset,distance,radius = PATCH[i]
    a = radians(angle)
    obj.location = (x+cos(a)*offset,y+sin(a)*offset,b.J2_Z-distance)
    if b.AFT and i in (1,2):
        # A small shift of the luminous centroid across the shear layer.
        # Leave the nozzles, total output and shared burn keys untouched.
        # Each source has an independent history at the 40 fps capture rate.
        for t,arc,rho,depth in _return_path(i):
            obj.location = (x+cos(arc)*rho,y+sin(arc)*rho,b.J2_Z-depth)
            obj.keyframe_insert('location',frame=b.frame_at(t))
    data = obj.data
    data.color = MILK[i]
    data.shadow_soft_size = radius
    data.cycles.max_bounces = 1
    data.use_custom_distance = True
    data.cutoff_distance = LIGHT_REACH
    # Cycles uses the ray length for a soft cutoff. Leave the factory
    # light strength on the data block so the keyed 15 W ramp is intact.
    data.use_nodes = True
    nt = data.node_tree
    emission = next(n for n in nt.nodes if n.type=='EMISSION')
    reach = nt.nodes.new('ShaderNodeMapRange')
    reach.interpolation_type = 'SMOOTHERSTEP'
    reach.inputs[1].default_value = data.cutoff_distance
    reach.inputs[2].default_value = 3.25
    path = nt.nodes.new('ShaderNodeLightPath')
    nt.links.new(path.outputs['Ray Length'],reach.inputs[0])
    nt.links.new(reach.outputs[0],emission.inputs['Strength'])
    path.location = (-610,85)
    reach.location = (-400,-5)


def _subframes(jets):
    """Retain the factory power curves. Fill their two missing subframes.

    The common rig samples every whole frame. Its interpolation otherwise
    lets through a small amount of energy before the start command.
    """
    if b.SID == 'S2':
        frame,power = b.frame_at(b.J2_START),0.
    elif b.SID == 'S3':
        frame,power = b.frame_at(b.MAINSTAGE),1.
    else:
        return

    def pin(data,path,value):
        before = getattr(data,path)
        setattr(data,path,value)
        data.keyframe_insert(data_path=path,frame=frame)
        setattr(data,path,before)

    def thrust(obj):
        return obj.data.materials[0].node_tree.nodes['Thrust'].inputs[1]

    # The long fan's own atmospheric gate reaches its peak earlier.
    if b.SID == 'S2':
        pin(thrust(jets['Spindle']),'default_value',power)
    for i in range(N_JETS):
        pin(thrust(jets['Hydrogen'+str(i)]),'default_value',power)
        pin(jets['Return'+str(i)].data,'energy',WATTS*power)


def build():
    jets = b.fx('Stage')
    if jets is None:
        return
    _spindle(jets['Spindle'])
    for i in range(N_JETS):
        _mouth(jets['Hydrogen'+str(i)],i)
        _return(jets['Return'+str(i)],i)
    _subframes(jets)
