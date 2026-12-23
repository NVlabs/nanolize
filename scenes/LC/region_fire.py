"""C • FIRE — Five F-1 turbines. The last bell passes the ridge at S5 f36.

The sources and baffles are in shared.launch_gas. Keep the source transforms,
simulation bounds and shot clocks fixed to reuse out/simcache. The optical
transfer functions below are independent of the cache.
"""
import bpy
import base as b
import shared as s

ENGINES = 5
LAMP_NAMES = ('Ridge', 'Lips', 'South', 'North', 'Impact', 'Column')
GAIN = 1.
FLOW_SEED = 506
# Resolve the film at the two ports, particularly where a ray first
# crosses a second volume. A full S3 voxel can skip the entire boundary.
FILM_STEP = {'S1': .205, 'S3': .15}
# World space. X,Y half spans, bottom and top Z, longest axis cells, preroll.
# S1 and S4 include both sides of the deck, the open well and wedge.
# S3 and S5 retain a generous lower handle below the lowest camera ray.
# The flow exits freely below these two boxes. No following domains.
DOMAINS = {
    'S1': (13., 15., b.GRADE, 12.68, 148, 30),
    'S3': (12., 12., 10., 56., 115, 17),
    'S4': (19., 22., b.GRADE, 100.68, 150, 31),
    'S5': (16., 16., 32., 207., 212, 26),
}


def bounce():
    rig = s.flame_light('FIRE_Wash', T=b.T0, gain=GAIN)
    for key in LAMP_NAMES:
        lamp = rig[key]
        lamp.name = lamp.data.name = 'FIRE_LAMP_' + key
    for frame,t in b.samples(1):
        s.set_flame_light(rig,t,frame)
    return rig


def supersonic(col):
    rig = s.f1_core('FIRE_Heart',stack=b.STACK,T=b.T0,slow=b.SLOW)
    b.collect(rig,col)
    for key in ['Lip'+str(i+1) for i in range(ENGINES)]+['Pad','Lance']:
        ob = rig[key]
        ob.data.materials[0].name = 'FIRE_EMIT_' + key
    pad = rig["Pad"]
    coalescence(pad)
    # The flight extension of the core has zero power until T+13.6.
    rig['Lance'].hide_render=True
    for frame,t in b.samples(1):
        s.set_f1_core(rig,t,frame)
    overlap(pad)
    return rig


def mantle(col):
    x,y,lo,hi,res,pre = DOMAINS[b.SID]
    box = ((-x,-y,lo),(x,y,hi))
    mat = transfer()
    gas = s.launch_gas('FIRE_'+b.SID+'_Column',kind='column',stack=b.STACK,
                        obstacles=b.SOLIDS,collection=col,look=mat,
                        box=box,res=res,warm=pre,seed=FLOW_SEED,
                        floor=lo==b.GRADE,threads=8,hold=True,**b.fx_args())
    if b.SID in FILM_STEP:
        for frame in gas.children:
            frame.data.render.step_size = FILM_STEP[b.SID]
    return gas


def sample_sources(col):
    # Sample only the rig, not the whole island, on the solver's clock.
    # Link, never copy. These are the same five bell pivots and solids.
    # launch_gas writes into the production collection even here.
    scene = bpy.context.scene
    sim = bpy.data.scenes.new('FIRE_Sample')
    try:
        sim.cycles.volume_bounces = scene.cycles.volume_bounces
        sim.render.fps = scene.render.fps
        sim.render.fps_base = scene.render.fps_base
        sim.collection.children.link(col)
        for obj in (*b.SOLIDS,*(b.bell(i+1) for i in range(ENGINES))):
            while obj and obj.name not in sim.collection.objects:
                sim.collection.objects.link(obj)
                obj = obj.parent
        layer = sim.view_layers[0]
        layer.active_layer_collection = layer.layer_collection.children[col.name]
        with bpy.context.temp_override(scene=sim,view_layer=layer,collection=col):
            return mantle(col)
    finally:
        bpy.data.scenes.remove(sim)


# The grid solves for the bulk combustion. Below, extinction of the fuel-rich
# wall film varies with distance around each injector and depth below it.
# Only the VDB supplies hot gas or soot, including along the scalloped edge.
class Field:
    def __init__(self,mat):
        self.tree = mat.node_tree
        self.node = self.tree.nodes.new
        self.link = self.tree.links.new

    def wire(self,src,dst):
        if isinstance(src, (float,int,tuple)):
            dst.default_value = src
        else:
            self.link(src,dst)

    def op(self,operation,*args):
        n = self.node('ShaderNodeMath')
        n.operation = operation
        for i,arg in enumerate(args):
            self.wire(arg,n.inputs[i])
        return n.outputs[0]

    def vec(self,operation,*args):
        n = self.node('ShaderNodeVectorMath')
        n.operation = operation
        for i,arg in enumerate(args):
            self.wire(arg,n.inputs['Scale'] if i==1 and operation=='SCALE' else n.inputs[i])
        return n.outputs['Value' if operation in {'DISTANCE','LENGTH','DOT_PRODUCT'} else 'Vector']

    def xyz(self,x,y,z):
        n = self.node('ShaderNodeCombineXYZ')
        for i,arg in enumerate((x,y,z)):
            self.wire(arg,n.inputs[i])
        return n.outputs[0]

    def stack(self):
        coord = self.node('ShaderNodeTexCoord')
        coord.object = b.STACK
        sep = self.node('ShaderNodeSeparateXYZ')
        self.wire(coord.outputs['Object'],sep.inputs[0])
        x,y,z = sep.outputs
        return self.xyz(x,y,0.), self.op('MULTIPLY',z,-1.)

    def ramp(self,socket,a,b,low=0.,high=1.):
        n = self.node('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        for i,arg in enumerate((socket,a,b,low,high)):
            self.wire(arg,n.inputs[i])
        return n.outputs[0]

    def times(self,*args):
        p = args[0]
        for a in args[1:]:
            p = self.op('MULTIPLY',p,a)
        return p

    def mix(self,a,b,t):
        n = self.node('ShaderNodeMixRGB')
        for i,arg in enumerate((t,a,b)):
            self.wire(arg,n.inputs[i])
        return n.outputs[0]

    def scalar(self,val,name):
        n = self.node('ShaderNodeValue')
        n.label = n.name = name
        n.outputs[0].default_value = val
        return n.outputs[0]

    def advect(self,speed,offset):
        val = self.scalar(offset,'Shear time')
        for frame,t in b.samples(1):
            val.default_value = speed*(t-b.T0)+offset
            val.keyframe_insert('default_value', frame=frame)
        return val

    def grain(self,vec,scale,detail):
        n = self.node('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        self.wire(vec,n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .6
        return n.outputs[0]


def film(F,xy,distance,flame,density):
    """Turbine exhaust injected against the extension wall. Resolve its
    thickness, mixing and colour in azimuth. Everything here is gated by
    the simulated F-1 gases. Positive distance points downstream."""
    v,op,mul,ramp = F.vec,F.op,F.times,F.ramp
    axis = v('LENGTH',xy)
    d = b.BELL_XY[0][0]
    outer = v('DISTANCE',v('ABSOLUTE',xy),(d,d,0.))
    radius = op('MINIMUM',axis,outer)
    outboard = op('LESS_THAN',outer,axis)
    center = v('SCALE',v('SIGN',xy),mul(d,outboard))
    offset = v('SUBTRACT',xy,center)
    normal = v('SCALE',offset,op('DIVIDE',1.,op('MAXIMUM',1.46,radius)))
    around = v('ADD',v('ADD',center,v('SCALE',normal,b.EXIT*.47)),v('SCALE',xy,.062))
    # Four inboard margins heat first in the constricted gaps. The outside
    # of the cluster retains its slower, colder skin a little longer.
    facing = v('DOT_PRODUCT',normal,center)
    inward = ramp(facing,-4.3,-.24,1.,0.)
    trim = v('DOT_PRODUCT',center,(.041,-.026,0.))
    bias = op('MULTIPLY_ADD',outboard,.094,op('ADD',trim,-.094))

    # Fuel delivery leaves narrow streaks tied to the injector. Broader
    # fluctuations convect through them. At long range prefilter out the
    # finest striations before sampling a fraction of a pixel.
    phase = op('MULTIPLY_ADD',distance,.72,F.advect(-5.14,2.43))
    folds = F.grain(v('ADD',around,F.xyz(0.,0.,phase)),1.23,2.14)
    # The fuel sheet folds along the circumference where turbulent air
    # is entrained. One axial coordinate for breakup, streaks and blend.
    curl = op('MULTIPLY_ADD',folds,.121,-.0605)
    tangent = v('CROSS_PRODUCT',normal,(0.,0.,1.))
    around = v('ADD',around,v('SCALE',tangent,mul(distance,curl)))
    streaks = F.grain(v('ADD',around,F.xyz(.1,.37,
                      op('MULTIPLY_ADD',distance,.074,F.advect(-.211,5.6)))),4.66,2.19)
    if b.SID in ('S1','S3'):
        striae = F.grain(v('ADD',around,F.xyz(.17,.631,
                    op('MULTIPLY_ADD',distance,.124,F.advect(-1.024,9.26)))),12.61,1.31)
        fuel = op('MULTIPLY_ADD',streaks,.64,mul(striae,.36))
        # Fine entrainment, mostly on the hot side of the streaks, breaks
        # up the broad filaments before they join the luminous core.
        micro = F.grain(v('ADD',around,F.xyz(1.9,.37,
                op('MULTIPLY_ADD',distance,.307,F.advect(-2.43,1.3)))),16.43,.81)
    else:
        fuel = streaks
    flux = op('MULTIPLY_ADD',fuel,.73,mul(.27,folds))
    hot = ramp(flux,.393,.601)
    mix = ramp(distance,.03,2.71)
    # At first there is almost no lateral expansion. Interrupted, scalloped
    # mixing layer downstream, including at the sides against the sky.
    turbulence = op('MULTIPLY_ADD',folds,1.07,op('MULTIPLY_ADD',fuel,.33,-.628))
    rim = op('MULTIPLY_ADD',turbulence,mix,
             op('MULTIPLY_ADD',distance,.018,b.EXIT*.5-.026))
    profile = ramp(op('SUBTRACT',radius,rim),-.149,.147,1.,0.)
    clear = ramp(distance,-.044,.013)
    strength = op('MINIMUM',1.,op('MULTIPLY_ADD',density,3.8,flame))
    # Five uneven film lengths around the 2.75 m common turbine band.
    # Radiating centre appears earlier through a thinner, eroding layer.
    burnout = ramp(op('MULTIPLY_ADD',folds,.72,mul(.28,streaks)),.333,.662)
    shoulder = op('MULTIPLY_ADD',burnout,-.808,op('ADD',bias,b.BAND+.483))
    shoulder = op('MULTIPLY_ADD',inward,-.278,shoulder)
    front = op('SUBTRACT',distance,shoulder)
    if b.SID in ('S1','S3'):
        front = op('ADD',front,op('MULTIPLY_ADD',micro,.392,-.196))
    lit = ramp(front,-.084,.072)
    soot = mul(ramp(front,-.116,.104,1.,0.),profile,clear)
    layer = ramp(radius,1.46,1.75,.168,1.)
    tau = mul(strength,soot,layer,ramp(flux,.35,.682,15.3,5.72))

    # Dark umber in the thick film. Thin parts go copper, then honey
    # yellow as oxygen reaches the boundary. Gold breaks through locally
    # before the onset of white. Keep a dark line hard against each lip.
    facing_heat = mul(ramp(radius,1.50,1.87),inward)
    warm = op('MULTIPLY_ADD',hot,.884,mul(.193,facing_heat))
    dye = F.mix((.019,.0048,.003,1.),(.264,.059,.033,1.),warm)
    gap = op('MULTIPLY_ADD',facing_heat,.049,flux)
    if b.SID in ('S1','S3'):
        gap = op('MULTIPLY_ADD',striae,.315,mul(gap,.685))
        gap = op('MULTIPLY_ADD',micro,.176,mul(.824,gap))
    thin = mul(ramp(gap,.54,.69),ramp(distance,.007,.86,.69,1.))
    color = F.mix(dye,(1.96,.723,.171,1.),thin)
    opening = ramp(front,-.69,.11)
    # The film is still gas at the limb. A little of the hot jet can be
    # seen through it where the wall layer separates.
    edge = op('MULTIPLY_ADD',opening,op('MULTIPLY_ADD',hot,2.36,.46),.815)
    # The four independent feeds and the centre unit differ in mixture
    # ratio. Even a slight temperature change shows in the visible light.
    richness = v('DOT_PRODUCT',center,(-.088,.032,0.))
    return_heat = op('ADD',richness,op('MULTIPLY_ADD',outboard,-.317,1.144))
    # Oxygen diffusing through the skin brightens grazing paths. The
    # circumference is broken up by the same shear that consumes the film.
    oxygen = ramp(op('SUBTRACT',radius,rim),-.03,.139)
    amber = mul(oxygen,ramp(flux,.36,.66,.17,1.),ramp(distance,0.,1.5,.43,1.))
    color = F.mix(color,(.94,.49,.139,1.),mul(.49,amber))
    # The thin margin between two impinging films goes incandescent
    # first. The common centre feed is surrounded on all four sides.
    gap_heat = mul(ramp(radius,1.69,1.919),ramp(distance,.04,2.17,.57,1.),
                   ramp(facing,-4.1,1.7,1.,0.),ramp(folds,.26,.73,.38,1.))
    color = F.mix(color,(2.12,.78,.135,1.),mul(.39,gap_heat))
    glow = mul(tau,edge,return_heat)
    return axis,radius,profile,lit,tau,color,glow


def boundary(F,xy,z):
    # One moving mixing boundary for core and VDB. The unresolved part of
    # energy transport across it only affects the last few decimetres.
    phase = F.op('MULTIPLY_ADD',z,.823,F.advect(-18.56,3.6))
    shear = F.grain(F.vec('ADD',xy,F.xyz(0.,0.,phase)),.484,3.14)
    return F.op('MULTIPLY_ADD',shear,-3.87,1.935)


def diffuse_return(F, full, grids, axis, radius, z, sigma, fire, spectrum):
    """Scattered and shadow rays cannot resolve individual fuel streaks.
    Use mean extinction across the injector annulus for those rays. Keep
    the simulated temperature, fuel, impingement and mean shaft width."""
    node,wire,mul,ramp=F.node,F.wire,F.times,F.ramp
    path = node('ShaderNodeLightPath').outputs
    indirect = F.op('MAXIMUM',path['Is Shadow Ray'],path['Is Volume Scatter Ray'])
    distance = ramp(z,b.BAND-.22,b.BAND+.28)
    width = ramp(axis,b.COLUMN*.5-.67,b.COLUMN*.5+.84,1.,0.)
    strength = mul(distance,width)
    # Preserve the same integrated absorption of the brown band. The
    # thinner layer at its edge is opaque over many metres of projection.
    screen = mul(grids['flame'],ramp(z,-.035,.019),
                ramp(z,b.BAND-.26,b.BAND+.24,1.,0.),
                ramp(radius,1.71,2.07,10.,0.))
    absorb = node('ShaderNodeVolumeAbsorption')
    absorb.inputs['Color'].default_value=(.181,.072,.025,1.)
    wire(F.op('MULTIPLY_ADD',sigma,strength,screen),absorb.inputs['Density'])
    em = node('ShaderNodeEmission')
    wire(spectrum,em.inputs[0])
    wire(F.op('MULTIPLY_ADD',fire,mul(strength,.44),mul(screen,.091)),em.inputs[1])
    average = node('ShaderNodeAddShader')
    wire(absorb.outputs[0],average.inputs[0])
    wire(em.outputs[0],average.inputs[1])
    combine = node('ShaderNodeMixShader')
    wire(indirect,combine.inputs[0])
    wire(full,combine.inputs[1])
    wire(average.outputs[0],combine.inputs[2])
    return combine.outputs[0]


def transfer():
    # Retain the common fourth-power flame response and all three VDB grids.
    mat = s.exhaust_material('FIRE_EMIT_Mantle',kind='column',
                             flame_density=.109,emission=56.,glow=.053,flame_gamma=1.03,
                             density=.122,edge=(1.,.38,.019),heart=(1.,.874,.49))
    F = Field(mat)
    nodes = mat.node_tree.nodes
    pv = next(n for n in nodes if n.type=='PRINCIPLED_VOLUME')
    ab = next(n for n in nodes if n.type=='VOLUME_ABSORPTION')
    grids = {n.attribute_name:n.outputs['Fac'] for n in nodes if n.type=='ATTRIBUTE'}
    xy,z = F.stack()
    axis,radius,sleeve,lit,tau,cold,glow = film(F,xy,z,grids['flame'],grids['density'])
    op,mul,ramp = F.op,F.times,F.ramp
    sigma = ab.inputs['Density'].links[0].from_socket
    energy = pv.inputs['Emission Strength'].links[0].from_socket
    spectrum = pv.inputs['Emission Color'].links[0].from_socket
    # At the deck, heat opens out across the rim of the hole. Beyond the
    # impact area SPRAY owns both the steam and the lateral flow.
    R = b.COLUMN*.5
    # Small differences in emissivity inside the turbulent mixing layer.
    # Always multiplied by the VDB heat, zero in clear air.
    thermal = boundary(F,xy,z)
    width = ramp(op('ADD',axis,thermal),R-.71,R+.67,1.,0.)
    if b.SID in ('S1','S4'):
        sep = F.node('ShaderNodeSeparateXYZ')
        F.link(F.node('ShaderNodeNewGeometry').outputs['Position'],sep.inputs[0])
        X,Y,Z = sep.outputs
        well = ramp(Z,b.DECK_Z,b.DECK_Z+4.6,1.,0.)
        impact = mul(well,ramp(axis,R+.36,R+5.3,1.,0.))
        width = op('MAXIMUM',width,impact)
    blend = ramp(z,b.BAND-.22,4.55)
    mantle = op('MAXIMUM',sleeve,blend)
    loss = mul(mantle,width,lit)
    def power(pin,scale,add=None):
        old = pin.links[0].from_socket
        val = mul(old,scale) if add is None else op('MULTIPLY_ADD',old,scale,add)
        F.wire(val,pin)
    # Keep the mixed-source inlet from showing as a luminous step.
    # Beyond the shear layer most of the entrained air is cool.
    corona = ramp(axis,R-2.05,R-.12)
    cool = ramp(axis,R-1.7,R+.09,1.,.41)
    power(pv.inputs['Emission Strength'],mul(loss,cool,F.scalar(1.,'Afterburn')))
    power(ab.inputs['Density'],loss,tau)
    ab.inputs['Color'].default_value=(.181,.072,.025,1.)
    e = F.node('ShaderNodeEmission')
    # Light in the thinner mixing layer between the jets.
    veil = mul(ramp(radius,1.78,2.32),ramp(z,.01,2.76,.22,1.),
               grids['flame'],op('SUBTRACT',1.,blend),
               ramp(radius,2.44,3.27,1.,0.),ramp(axis,R-1.18,R-.36,1.,0.))
    scattering = F.vec('SCALE',(1.,.48,.138),mul(.826,veil))
    if b.SID in ('S1','S4'):
        # Where the five hot layers strike and turn, the four faces of
        # the square return light unevenly. Wet exhaust escapes along Y.
        # Use the actual simulated fringes at the liner, not a second jet.
        end = op('ABSOLUTE',Y)
        square = op('MAXIMUM',op('ABSOLUTE',X),end)
        # The first reaction to the liner is attached to the pad. Shear
        # opens holes in the colder gas near the turn, revealing gold.
        entrained = op('MULTIPLY_ADD',thermal,.72,Z)
        close = ramp(entrained,b.DECK_Z-.87,b.DECK_Z+.46,1.,0.)
        along = ramp(end,2.78,b.LINER,.68,1.35)
        contact = ramp(op('ADD',square,thermal),b.LINER-2.87,b.LINER-.48,.16,1.)
        peel = op('MULTIPLY_ADD',thermal,-.134,radius)
        layer = mul(grids['temperature'],ramp(peel,1.599,2.036),close,contact,along,
                    ramp(Z,b.APRON_Z-3.4,b.APRON_Z+2.8),ramp(z,.29,1.13))
        wash = F.vec('SCALE',(1.,.608,.136),mul(3.64,layer))
        scattering = F.vec('ADD',scattering,wash)
    F.wire(F.vec('ADD',scattering,F.vec('SCALE',cold,glow)),e.inputs[0])
    e.inputs[1].default_value = 1.
    # Incandescent soot is predominantly an absorber / emitter. Retain
    # the inherited thermal spectrum. Only the camera inside the quench
    # spray needs single scattering inside the opaque fuel film.
    hot = F.vec('SCALE',pv.inputs['Emission Color'].links[0].from_socket,
                pv.inputs['Emission Strength'].links[0].from_socket)
    hot = F.vec('MULTIPLY',hot,F.mix((1.,1.,1.,1.),(1.,.663,.016,1.),corona))
    F.wire(F.vec('ADD',e.inputs[0].links[0].from_socket,hot),e.inputs[0])
    pair = next(n for n in nodes if n.type=='ADD_SHADER')
    F.link(e.outputs[0],pair.inputs[0])
    if b.SID=='S1':
        # A very low scattering albedo in the sooty gas. The front film
        # occludes the rear hardware even in a denoised shot through wet
        # steam. Pure absorption leaves its auxiliary passes unoccluded.
        scatter = F.node('ShaderNodeVolumeScatter')
        scatter.inputs['Color'].default_value = (.005,.002,.0005,1.)
        light_path=F.node('ShaderNodeLightPath')
        F.wire(mul(tau,light_path.outputs['Is Camera Ray']),scatter.inputs['Density'])
        extinction = F.node('ShaderNodeAddShader')
        F.link(ab.outputs[0],extinction.inputs[0])
        F.link(scatter.outputs[0],extinction.inputs[1])
        F.link(extinction.outputs[0],pair.inputs[1])
    if b.SID in ('S1','S3'):
        output = next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
        F.wire(diffuse_return(F,pair.outputs[0],grids,axis,radius,z,
                              sigma,energy,spectrum),output.inputs['Volume'])
    nodes.remove(pv)
    return mat


def overlap(pad):
    """Begin the *optical* core in the gaps where the five lips merge.
    Extend it at the head only. Retain the keyed impingement at Z -11.52.
    This is a volume integration bound and never a simulation source."""
    pad.location.z = -b.BAND+.12
    length = -min(v.co.z for v in pad.data.vertices)
    for f,t in b.samples(1):
        pad.scale.z = (s.rise(t)+pad.location.z-b.APRON_Z)/length
        pad.keyframe_insert('scale',index=2,frame=f)


def coalescence(pad):
    """Bring the common core up gradually between the individual jets.
    All distances are metres relative to the exits, even at the wedge."""
    mat = pad.data.materials[0]
    F = Field(mat)
    xy,z = F.stack()
    r = F.vec('LENGTH',xy)
    R = b.COLUMN*.5
    width = F.ramp(z,b.BAND-.15,7.36,R-.84,R+.006)
    cooling = F.op('MULTIPLY_ADD',boundary(F,xy,z),.88,r)
    shoulder = F.ramp(F.op('SUBTRACT',cooling,width),-.47,.32,1.,0.)
    gate = F.ramp(z,b.BAND-.08,4.27)
    thrust = mat.node_tree.nodes['Thrust'].inputs[0]
    F.wire(F.times(thrust.links[0].from_socket,gate,shoulder,.88),thrust)
    em = next(n for n in mat.node_tree.nodes if n.type=='EMISSION')
    edge = F.mix((1.,1.,1.,1.),(1.,.65,.017,1.),F.ramp(r,R-2.12,R-.07))
    F.wire(F.vec('MULTIPLY',em.inputs[0].links[0].from_socket,edge),em.inputs[0])


def build():
    scene = bpy.context.scene
    first = scene.frame_current
    with b.active('FIRE') as col:
        if b.SID in DOMAINS:
            sample_sources(col)
        bounce()
        supersonic(col)
    scene.frame_set(first)
