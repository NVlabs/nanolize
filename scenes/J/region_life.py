"""J, LIFE. Two isolated parcels of dust and one light seed shell.
Apron coordinates in metres. Husk pattern and SALTATION table in mm.
The air travels on object keys. Within it a sheared density field unravels.
The fine tail has baked vertex motion, the larger flecks use rigid transforms.
NEAR_DENSITY and FAR_DENSITY independently trim the two scattering fields.
No callbacks, lights, external data, substrate or scene-wide shader changes.
"""
import math
from math import sin, cos, atan2, pi
import random

import bpy
from mathutils import Vector
import base
import shared


SEED_DUST = 205
SEED_WIDE = 376
SEED_GRAINS = 19730630
SEED_FINES = 61543
SEED_HUSK = 293
FINE_COUNT = 1484
LIFT_COUNT = 432
SOFT_COUNT = 52
GRIT_PERCENTILE = .87
FLECKS = 19
# f relative to the gust, duration in frames, u from lip, displacement,
# distance in front of lip, loft, mean diameter. Last five entries in mm.
# Fragments clearing the cut come down on its opposite bank.
SALTATION = (
    (-18,9, -55, 31,38,26, .67), (-17,7,-43, 19,34,14, .48),
    (-10,10,-50, 35,49,16, .47), ( -7,8,-38, 31,32,10, .78),
    (  0,13,-27, 57,33,23, .58), ( -4, 8,-24, 23,26,11, .79),
    ( -6,9, -21, 55,43,19, .51), ( -3,7,  22, 19,22,15, .72),
    ( -5,11, 38,122,38,21, .65), ( -2,12, 56,115,53,12, .52),
    (  1,15, 37, 24,27,29, .58), ( -8,7,  -6, 29,25,10, .76),
    ( -2,7,  10, 25,27, 7, .75), ( -3,9, 53,108,37,18, .53),
    (  4,8, -28, 38,41,13, .55), (  6,14,20, 38,32,12, .66),
    (  3,6, -53, 48,48, 7, .30), (  8,6,  6, 37,26, 9, .37),
    (  1,9, -19, 35,35,17, .63))

OCHRE = (3, 12)  # Zero-based indices in SALTATION
LATE = (4, 10, 15)
DENSE = (1, 5, 8, 14, 16)
BROADSIDE = (3, 5, 7, 12)
HUSK_LENGTH_MM = 14.
STEM_FIBRES = 5
# Vein centres and widths as fractions of the open curl, relief in mm.
RIBS = ((.052,.021,.041),(.203,.017,.066),(.339,.013,.034),
        (.487,.022,.089),(.685,.014,.057),(.847,.017,.045),(.963,.011,.048))
# Longitudinal and transverse attachment fractions, reach and lift in mm.
SPLINTERS = ((.613,.002,1.24,.397),(.642,.02,.77,.285),(.203,.021,.66,.29))
# Relative lengths on the two sides of the split.
AWNS = ((-1,.73),(1,1.))
# Takeoff and contact in frames, clearance at the apex in metres.
HOPS = ((45.56,49.86,.00935),(55.43,58.97,.00615))

FPS = base.FPS
BEAT = base.DUST_HIT
DU, DV = (x / base.WIND_SPEED for x in base.WIND_UV[:2])
BEARING = base.YAW + atan2(DV,DU)
SLIP = .32
CLOSE_SIZE = (.393, .027, .041)
WIDE_SIZE = (8.96, 5.68, .448)
NEAR_DENSITY = 13.85
FAR_DENSITY = .188
# Low sun, almost collinear with the viewing ray. Restrained forward lobe.
PHASE_NEAR = .524
PHASE_FAR = .48
# The close parcel has only 27 mm of depth. The two step rates affect
# only these volume materials.
STEP_NEAR = 28.
STEP_FAR = 2.65

# Ellipsoid lobes in the moving parcel. x and y in half lengths, z in full
# heights from the floor. Each has a centre, three radii, and a relative mass.
THREAD = ((-.024,.09,.356), (.85,.441,.124), 1.22)
FRAYS = (
    ((-.26,-.135,.521), (.609,.281,.064), .762),
    ((.581,.2,.479), (.408,.344,.102), .81),
    ((-.41,.37,.246), (.378,.329,.106), .85))
DRAG = (
    ((-.238,-.32,.158), (.548,.262,.061), .566),
    ((.277,.35,.202), (.44,.27,.072), .487))
SCALLOPS = (
    ((-.304,.025,.354), (.128,1.23,.169)),
    ((.121,-.18,.24), (.114,1.27,.155)),
    ((.46,-.12,.404), (.155,1.23,.178)))
# At the long lens the projected depth across this patch is about
# the same as its height. Steer the leading tongues up away from the
# lens, leaving space under them for the lower, slower wake.
SHEET = ((.042,-.183,.202), (.917,.663,.239), .405)
STREAMERS = (
    ((-.409,-.629,.177), (.497,.313,.163), .593),
    ((.431,.576,.593), (.469,.363,.344), .821),
    ((-.148,.228,.354), (.512,.425,.324), .671))
EDDIES = (
    ((-.731,.08,.207), (.236,.479,.204), .43),
    ((-.394,.543,.651), (.313,.356,.31), .613),
    ((-.451,-.162,.457), (.264,.42,.289), .438),
    ((-.162,-.446,.685), (.183,.37,.266), .44))
LINGER = (
    ((-.233,-.606,.142), (.651,.314,.149), .713),
    ((.346,.372,.379), (.555,.418,.259), .682))


def _mesh(collection, name, vertices, faces, materials):
    name = 'LIFE_' + name
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    for m in materials:
        data.materials.append(m)
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    return obj


def _keys(socket, pairs):
    for frame, value in pairs:
        socket.default_value = value
        socket.keyframe_insert('default_value', frame=frame)


def _action(owner, name, linear=False):
    a = owner.animation_data.action
    a.name = 'LIFE_' + name
    if linear:
        for fc in a.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = 'LINEAR'


class Field:
    """Build the reusable arithmetic for a single local scattering field."""
    def __init__(self,name):
        self.mat = bpy.data.materials.new('LIFE_'+name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.link = self.tree.links.new
        self.y = {}

    def node(self, kind, x=0, label=''):
        a = self.tree.nodes.new('ShaderNode'+kind)
        a.location = (x*205, self.y.get(x,0))
        height = {'TexNoise':600, 'MapRange':390, 'TexCoord':410, 'VectorMath':325}.get(kind,260)
        self.y[x] = a.location.y - height
        if label:
            a.label = label
            a.name = 'LIFE_' + label
        return a

    def feed(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.link(value,socket)
        else:
            socket.default_value = value

    def math(self,op,a,b,x=10):
        n = self.node('Math',x)
        n.operation = op
        self.feed(n.inputs[0],a)
        self.feed(n.inputs[1],b)
        return n.outputs[0]

    def vec(self,op,a,b,x=4):
        n = self.node('VectorMath',x)
        n.operation = op
        self.feed(n.inputs[0],a)
        self.feed(n.inputs[1],b)
        return n.outputs['Value' if op=='DOT_PRODUCT' else 'Vector']

    def ramp(self,a,lo,hi,out1=0.,out2=1.,x=8):
        n = self.node('MapRange',x)
        n.interpolation_type='SMOOTHERSTEP'
        self.feed(n.inputs[0],a)
        for i,val in enumerate((lo,hi,out1,out2),1):
            n.inputs[i].default_value=val
        return n.outputs[0]

    def value(self, label, times, x=0):
        n = self.node('Value',x,label)
        _keys(n.outputs[0],times)
        return n.outputs[0]

    def lobe(self, co, pos, size, mass=1., x=8):
        a = self.vec('SUBTRACT',co,pos,x)
        r = self.vec('MULTIPLY',a,tuple(1/v for v in size),x+1)
        d2 = self.vec('DOT_PRODUCT',r,r,x+2)
        return self.ramp(d2,0,1,mass,0.,x+3)

    def layers(self, co, shapes):
        parts = [self.lobe(co,*d) for d in shapes]
        while len(parts)>1:
            parts.append(self.math('ADD',parts.pop(0),parts.pop(0),12))
        return parts[0]

    def noise(self,co,scale,detail,w,x):
        n = self.node('TexNoise',x)
        n.noise_dimensions = '4D'
        self.link(co,n.inputs['Vector'])
        self.feed(n.inputs['W'],w)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.59
        return n.outputs


def dust_material(wide):
    """One volume per patch. Ragged gaps through depth, torn strands above
    it and an undershear in the last few mm next to the concrete."""
    title = 'Suspended silt' if wide else 'Saltation'
    g = Field(title)
    g.mat.cycles.volume_step_rate=STEP_FAR if wide else STEP_NEAR
    mul = lambda a,b,x=14:g.math('MULTIPLY',a,b,x)
    add = lambda a,b,x=14:g.math('ADD',a,b,x)
    xyz = g.node('TexCoord',-2).outputs['Generated']
    uv = g.vec('SUBTRACT',g.vec('MULTIPLY',xyz,(2,2,1),-1),(1,1,0),0)
    sep = g.node('SeparateXYZ',0)
    g.link(xyz,sep.inputs[0])
    z = sep.outputs[2]
    if wide:
        live = ((-4,.81),(1,.92),(23,1.),(38,.93),(54,.61),(66,.397),(74,.119),(81,0.))
        residue = ((-4,.38),(17,.73),(42,.88),(56,1.),(64,.95),(70,.787),(77,.217),(82,0.))
        drift = ((-5,-.05),(1,0.),(38,.46),(81,1.),(89,1.1))
        strength=FAR_DENSITY
    else:
        live = ((32,0.),(42,.73),(49,.94),(57,1.),(62,.715),(67,.48),(72,.23),(80,0.))
        residue = ((35,0.),(44,.31),(57,.89),(61,.81),(67,.49),(73,.28),(81,0.))
        drift = ((30,-.15),(42,.12),(57,.46),(73,.84),(82,1.07))
        strength=NEAR_DENSITY
    tau = g.value('Time through gust',drift)
    breath = g.value('Suspension',live,12)
    wake = g.value('Boundary layer',residue,12)
    # Height-dependent acceleration, independent of the overall translation.
    shear = mul(add(tau,-.43,1),add(.31,mul(-1.,z,1),2),3)
    shift = g.node('CombineXYZ',4)
    g.link(mul(shear,.89 if wide else 1.03,3),shift.inputs[0])
    sheared = g.vec('ADD',uv,shift.outputs[0],5)
    period = g.vec('MULTIPLY',sheared,(3.63,.561,1.67) if wide else (4.17,.324,1.36),5)
    if wide:
        # Lift in the eddies carries some powder through a diagonal,
        # leaving the skirt behind. Correlate depth with height.
        incline = g.node('CombineXYZ',5)
        lean = add(.29,mul(z,-1.,3),4)
        g.link(mul(lean,.287,5),incline.inputs[0])
        g.link(mul(lean,.438,5),incline.inputs[1])
        sheared = g.vec('ADD',sheared,incline.outputs[0],6)
    phase = add((SEED_WIDE*.014+3.67 if wide else SEED_DUST*.014),mul(tau,1.15,1),2)
    roll = g.noise(period,1.,2.2,phase,6)
    warp = g.vec('MULTIPLY',g.vec('SUBTRACT',roll['Color'],(.5,.5,.5),6),(.297,.478,.604) if wide else (.245,.44,.542),7)
    co = g.vec('ADD',sheared,warp,7)
    if not wide:
        # Tilt across the wind, so suspended fines unravel in layers.
        cross = g.vec('DOT_PRODUCT',sheared,(0.,.056,0.),6)
        tilt = g.node('CombineXYZ',7)
        g.link(cross,tilt.inputs[2])
        co = g.vec('ADD',co,tilt.outputs[0],8)
    # Fracture the flow along elongated strata. Powder approaches clear air
    # at a torn edge, with an occasional curl lifted away by the spin.
    broken = g.noise(g.vec('MULTIPLY',co,(3.9,.41,5.8),8),1.47,2.85,phase,9)
    ridge = g.math('ABSOLUTE',add(broken[0],-.522,10),0.,10)
    torn = g.ramp(ridge,.009,.087,1.69,.0,11)
    grain = mul(torn,g.ramp(roll[0],.332,.58,.175,1.09,11),12)
    grain = add(grain,g.ramp(broken[0],.41,.62,.039,.415,11),13)
    if not wide:
        # Lift thin filaments into the occasional eddy. A narrow peak
        # in the local density gives a thin glancing line against the rolled lip.
        jiggle=g.node('CombineXYZ',8)
        g.link(mul(tau,1.33,7),jiggle.inputs[1])
        # Flow-aligned streaks cross the larger, curling strata obliquely.
        # Keep the last scale of erosion coherent along the ray through
        # the thin sheet. Otherwise its small openings integrate to grey.
        streaks=g.vec('ADD',co,g.vec('MULTIPLY',warp,(-.61,-.77,-.4),8),8)
        uv3=g.vec('MULTIPLY',streaks,(16.9,.32,26.3),9)
        thin = g.node('TexNoise',10)
        g.link(g.vec('ADD',uv3,jiggle.outputs[0],9),thin.inputs[0])
        thin.inputs['Scale'].default_value=1.
        thin.inputs['Roughness'].default_value=.542
        thin.inputs['Detail'].default_value=2.2
        # High local contrast survives the convolution through depth.
        scratch=g.ramp(thin.outputs[0],.438,.584,.145,2.50,12)
        grain=mul(grain,scratch,14)
    # Open pockets in the flow, with a single raking break at apron scale.
    if wide:
        # A low trailing skirt hangs back while the high, sunward fringe
        # stretches ahead and falls away. Let the gap open into the wake.
        # A few decimetres of correlated lift along the broad front, opening
        # into more widely spaced wisps as the high fringe pulls ahead.
        fast = g.vec('MULTIPLY',sheared,(8.63,.64,5.16),8)
        ruffle = g.noise(fast,1.,2.3,phase,9)
        # Retain long, cross-lit rakes where the air is still thin.
        # The upper edge has a finer structure that stretches as it goes.
        rake = g.vec('MULTIPLY',co,(5.6,1.73,13.9),8)
        cut = g.noise(rake,1.,1.75,phase,9)[0]
        grain = mul(grain,g.ramp(ruffle[0],.365,.635,.31,1.75,11),14)
        grain = mul(grain,g.ramp(cut,.403,.584,.221,1.894,11),15)
        top = g.value('Fringe',((-4,.78),(12,1.),(24,.86),(45,.46),(63,.17),(76,0.)),10)
        curl = g.value('Roll',((-4,.62),(12,.76),(33,1.),(51,.61),(65,.27),(76,0.)),10)
        gap = g.vec('DOT_PRODUCT',co,(1.,.075,-.105),9)
        gap = add(gap,add(-.141,mul(tau,.128,8),9),10)
        holes = g.ramp(g.math('ABSOLUTE',gap,0,10),.041,.162,.015,1.,11)
        main = g.layers(co,(SHEET,STREAMERS[0],STREAMERS[2]))
        main = add(main,mul(g.lobe(co,*STREAMERS[1]),top,12),13)
        eddy = mul(g.layers(co,EDDIES),curl,12)
        fray = g.ramp(roll[0],.28,.53,.11,1.,11)
        density = mul(add(main,mul(eddy,fray,13)),holes,15)
        holes = g.ramp(holes,0.,1.,.082,1.,14)
        lag = g.node('CombineXYZ',8)
        g.link(mul(add(tau,-.1,7),.24,8),lag.inputs[0])
        # The lee side slips across the breeze where it lingers. Each of
        # the two low tails holds a different pitch as the dust falls out.
        sweep = g.math('SINE',add(mul(g.vec('DOT_PRODUCT',co,(1.,0.,0.),8),5.35,8),mul(tau,-3.15,8),9),0.,9)
        g.link(mul(sweep,.252,9),lag.inputs[1])
        g.link(mul(sweep,.083,9),lag.inputs[2])
        wake_co = g.vec('ADD',co,lag.outputs[0],9)
        under = mul(g.layers(wake_co,LINGER),holes,15)
    else:
        holes = g.layers(co,SCALLOPS)
        mask = g.ramp(holes,0.,1.,1.,.024,13)
        # Sparse outer frays drift ahead. The leading end breaks up
        # before the lower wake has cleared the lip.
        fade = g.value('Torn edge',((32,1.18),(42,1.16),(49,.97),(56,.55),(63,.28),(75,.12)),10)
        apron = g.vec('DOT_PRODUCT',sheared,(1.,0.,.43),9)
        gate = g.ramp(apron,.06,.62,0.,1.,10)
        edge = add(1.,mul(gate,add(fade,-1.,11),12),13)
        density = mul(mul(g.layers(co,(THREAD,)+FRAYS),mask),edge,15)
        # Stubborn drag streaks pull apart on the slower air at the slab.
        tug = g.node('CombineXYZ',8)
        g.link(mul(add(tau,-.413,7),.73,8),tug.inputs[0])
        base_flow = g.layers(g.vec('ADD',co,tug.outputs[0],9),DRAG)
        # The openings also cut into the low streaks while the crest
        # runs past. Keep enough dust at the foot to see the drag.
        under = mul(base_flow,g.ramp(mask,.03,.91,.37,.92,14),15)
    d = add(mul(density,breath,16),mul(under,wake,16),17)
    # All three axes vanish before reaching the mesh walls.
    rim = g.vec('ABSOLUTE',g.vec('SUBTRACT',xyz,(.5,.5,.5),1),(0,0,0),2)
    side = g.node('SeparateXYZ',3)
    g.link(rim,side.inputs[0])
    boundary = g.math('MAXIMUM',g.math('MAXIMUM',side.outputs[0],side.outputs[1],5),side.outputs[2],6)
    taper = g.ramp(boundary,.404,.499,1.,0.,7)
    gain = g.node('Value',15,'Density')
    gain.outputs[0].default_value = strength
    rho = mul(mul(d,grain,18),mul(gain.outputs[0],taper,16),19)
    scatter = g.node('VolumeScatter',20,'Low sun in mineral fines')
    scatter.inputs['Color'].default_value=(.859,.616,.319,1.) if wide else (.865,.746,.591,1.)
    scatter.inputs['Anisotropy'].default_value=PHASE_FAR if wide else PHASE_NEAR
    g.link(rho,scatter.inputs['Density'])
    g.link(scatter.outputs[0],g.node('OutputMaterial',21).inputs['Volume'])
    _action(g.tree, title+' • diffuse')
    return g.mat


def dust(collection,wide=False):
    """An optically thin patch, translated along the shared wind vector."""
    size = WIDE_SIZE if wide else CLOSE_SIZE
    area = base.DUST_WIDE if wide else base.DUST_CLOSE
    a,b,h = size[0]*.5,size[1]*.5,size[2]
    verts = [(x,y,z) for z in (0,h) for y in (-b,b) for x in (-a,a)]
    faces = [(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    name = 'Apron sweep' if wide else 'Crossing'
    ob = _mesh(collection,name,verts,faces,[dust_material(wide)])
    ob.rotation_euler.z = BEARING
    ob.display_type='WIRE'
    # Keep an optically thin backlit wisp out of indirect and shadow rays.
    ob.visible_shadow=ob.visible_diffuse=ob.visible_glossy=ob.visible_transmission=False
    if wide:
        p,q=base.BREEZE_PATH
        for f,t in ((-8,-.10),(1,0.),(22,.27),(43,.59),(64,.86),(82,1.),(91,1.04)):
            ob.location=base.at(p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1]),area[4]+.00024)
            ob.keyframe_insert('location',frame=f)
        active=((-8,False),(83,True))
    else:
        u,v,_=base.FLAKE
        for f in (25,33,43,51,BEAT,64,72,81,87):
            run = (f-BEAT)*SLIP/FPS
            run *= 1.-.115*(run/.409)**2
            ob.location=base.at(u+DU*run,v+DV*run-.024,area[4]+.00019)
            ob.keyframe_insert('location',frame=f)
        active=((1,True),(32,False),(82,True))
    for f,hide in active:
        ob.hide_render=hide
        ob.keyframe_insert('hide_render',frame=f)
    _action(ob,name+' • advection')


def fibre(name, pigment, transmission, rough=.67, clarity=0.):
    mat=bpy.data.materials.new('LIFE_'+name)
    mat.use_nodes=True
    mat.diffuse_color=shared._linear(pigment)
    t=mat.node_tree
    bs=t.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=mat.diffuse_color
    bs.inputs['Roughness'].default_value=rough
    thin=t.nodes.new('ShaderNodeBsdfTranslucent')
    thin.inputs[0].default_value=mat.diffuse_color
    a=t.nodes.new('ShaderNodeMixShader')
    a.inputs[0].default_value=transmission
    t.links.new(bs.outputs[0],a.inputs[1])
    t.links.new(thin.outputs[0],a.inputs[2])
    t.links.new(a.outputs[0],t.nodes['Material Output'].inputs[0])
    thin.location=(40,-600)
    a.location=(380,0)
    t.nodes['Material Output'].location=(630,0)
    if clarity:
        # Thin platy minerals transmit some light through one face
        # to illuminate the flake's second rough face.
        clear=t.nodes.new('ShaderNodeBsdfTransparent')
        clear.location=(370,-314)
        clear.inputs[0].default_value=(.985,.941,.834,1.)
        back=t.nodes.new('ShaderNodeMixShader')
        back.location=(607,0)
        back.inputs[0].default_value=clarity
        t.links.new(a.outputs[0],back.inputs[1])
        t.links.new(clear.outputs[0],back.inputs[2])
        t.nodes['Material Output'].location=(865,0)
        t.links.new(back.outputs[0],t.nodes['Material Output'].inputs[0])
    return mat


def flecks(collection):
    """Nineteen tiny fragments of thin mineral crust. A grain tumbles into
    and out of backlight, then slips a final fraction of its run on the pad."""
    rng=random.Random(SEED_GRAINS)
    dusts=[fibre('Mica','#E7E3D2',.81,.49,.36),fibre('Binder','#CCC3AE',.57,.67,.18),
           fibre('Lime','#ECE6CF',.72,.67,.286),fibre('Oxide','#E5AB65',.71,.65,.42),
           fibre('Weathered shale','#675D54',.095,.75)]
    assert len(SALTATION)==FLECKS
    for i,(phase,span,offset,run,gap,peak,diameter) in enumerate(SALTATION):
        # Faceted, irregular lamina, folded rim. Thin enough for sun through it.
        r=.0005*diameter
        count=rng.randint(6,9)
        vertices=[(r*.16,r*-.09,r*rng.uniform(.16,.46))]
        faces=[]
        for j in range(count):
            a=(j+rng.uniform(-.23,.22))*2*pi/count
            x=cos(a)*r*rng.uniform(.82,1.49)
            y=sin(a)*r*rng.uniform(.63,1.)
            z=r*rng.uniform(-.19,.20)
            vertices.extend(((x,y,z),(x*.96,y*.96,z-r*rng.uniform(.14,.28))))
            h=1+2*j
            k=1+2*((j+1)%count)
            faces.extend(((0,h,k),(h,h+1,k+1,k)))
        name='Grain %02d'%(i+1)
        mat=dusts[3 if i in OCHRE else rng.randrange(3)]
        if i in DENSE:
            mat=dusts[4]
        elif i in (0,10,15):
            mat=dusts[0]
        # Worn underface, slightly broken. The rim of a grain retains
        # a trace of the darker substrate it was attached to.
        vertices.append((-r*.13,r*.14,-r*.27))
        for j in range(count):
            faces.append((len(vertices)-1,2+2*((j+1)%count),2+2*j))
        ob=_mesh(collection,name,vertices,faces,[mat,dusts[4] if mat!=dusts[4] else dusts[1]])
        for j in range(1,count,3):
            ob.data.polygons[2*j+1].material_index=1
        late=i in LATE
        # Four thin plates catch the air broadside. Drag nearly
        # stalls their travel at the apex of the hop.
        broadside=i in BROADSIDE
        drag=.77 if late else (.46 if diameter>.61 else .136)
        if broadside:
            drag=.872
        sign=rng.choice((1.,-1.))
        bend=rng.uniform(-.0027,.0029)
        yaw=rng.uniform(-.41,.48)
        end=rng.uniform(-.31,.39)
        tumble=sign*rng.uniform(.87,1.09)*pi
        if late: tumble*=2.
        start=BEAT+phase
        for tick in range(-4,span*4+13):
            dt=tick*.25
            t=max(0.,min(dt/span,1.))
            fall=_ease(0.,1.,t)
            skid=_ease(0.,2.7,dt-span)**.51
            snag=_ease(-.41,1.43,dt-span)
            p=t+.068*sin(t*pi) if late else t
            flutter=drag*sin(2*pi*p)/(2*pi)
            forward=.001*run*(.935*(p+flutter)+.065*skid)
            u=base.FLAKE[0]+.001*offset+DU*forward
            v=base.FLAKE[1]-.001*gap+DV*forward+bend*sin(t*pi)
            # Air catches the lightest three. At maximum loft they turn
            # in the tail of the gust and take longer to fall.
            rise=(4*p*(1.-p))*(1. if late or broadside else 1.+.16*cos(pi*t))
            height=.001*peak*rise
            roll=tumble*(p-.13*sin(2*pi*p)/pi+(.193*sin(pi*p) if late else 0.))
            # The last scraping turn beds the flat on the concrete.
            bed=sign*pi*(2. if late else 1.)+.36*end
            roll=(roll+.20*skid)*(1.-snag)+bed*snag
            pitch=(.14+end*fall+.47*sin(2*pi*t)*sign)*(1.-.81*snag)
            ob.rotation_euler=(roll,pitch,BEARING+yaw+.32*sign*sin(pi*t)+.11*skid)
            axis=ob.rotation_euler.to_matrix()[2]
            seat=-min(axis.dot(vtx.co) for vtx in ob.data.vertices)
            ob.location=base.at(u,v,seat+height)
            ob.keyframe_insert('location',frame=start+dt)
            ob.keyframe_insert('rotation_euler',frame=start+dt)
        _action(ob,name+' • suspension',True)


def _ease(lo,hi,t):
    p=max(0.,min(1.,(t-lo)/(hi-lo)))
    return p*p*(3.-2.*p)


def _hermite(stops,f):
    """Shape preserving cubic through sparse measurements, in frame units."""
    if f <= stops[0][0]:
        return stops[0][1:]
    if f >= stops[-1][0]:
        return stops[-1][1:]

    def slope(i,j):
        a,b=stops[i:i+2]
        return (b[j]-a[j])/(b[0]-a[0])

    def tangent(i,j):
        if i==0 or i==len(stops)-1:
            return 0.
        a,b=slope(i-1,j),slope(i,j)
        return 0. if a*b<=0. else 2.*a*b/(a+b)

    i=next(i for i in range(len(stops)-1) if stops[i+1][0]>=f)
    a,b=stops[i:i+2]
    dt=b[0]-a[0]
    t=(f-a[0])/dt
    h=t*t*(3.-2.*t)
    return tuple(a[j]+(b[j]-a[j])*h +
                 dt*t*(1.-t)*((1.-t)*tangent(i,j)-t*tangent(i+1,j))
                 for j in range(1,len(a)))


def _shell_skin():
    """Pigments and optical thickness follow the ribs into the two awns.
    One thin surface with a rolled rim, so low light reaches the inner skin."""
    m=fibre('Hollow lemma','#C59F65',.36,.57)
    t=m.node_tree
    a=t.nodes.new('ShaderNodeAttribute')
    a.location=(-690,160)
    a.attribute_name='LIFE_Sheath'
    for n in t.nodes:
        if n.type in ('BSDF_TRANSLUCENT','BSDF_PRINCIPLED'):
            t.links.new(a.outputs['Color'],n.inputs[0])
        if n.type=='MIX_SHADER':
            t.links.new(a.outputs['Alpha'],n.inputs[0])
    bs=t.nodes['Principled BSDF']
    bs.inputs['Specular IOR Level'].default_value=.163
    rough=t.nodes.new('ShaderNodeMapRange')
    rough.location=(-390,20)
    for j,v in enumerate((.15,.64,.73,.49),1):
        rough.inputs[j].default_value=v
    t.links.new(a.outputs['Alpha'],rough.inputs[0])
    t.links.new(rough.outputs[0],bs.inputs['Roughness'])
    # A dried casing separates along the fibres. Pigment and light passed
    # through the fine outer paper both vary with the fibrils. Keep the
    # unbleached veins and bruised neck quite opaque.
    def node(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    tex=node('TexCoord',-1580,46)
    pulp=node('VectorMath',-1350,46)
    pulp.operation='MULTIPLY'
    pulp.inputs[1].default_value=(1120.,5180.,4620.)
    t.links.new(tex.outputs['Object'],pulp.inputs[0])
    strand=node('TexNoise',-1130,46)
    strand.inputs['Scale'].default_value=1.
    strand.inputs['Detail'].default_value=2.7
    strand.inputs['Roughness'].default_value=.58
    t.links.new(pulp.outputs[0],strand.inputs[0])
    amount=node('MapRange',-882,383)
    for j,v in enumerate((.35,.615,.59,1.095),1):
        amount.inputs[j].default_value=v
    t.links.new(strand.outputs[0],amount.inputs[0])
    pigment=node('VectorMath',-392,415)
    pigment.operation='SCALE'
    t.links.new(a.outputs['Color'],pigment.inputs[0])
    t.links.new(amount.outputs[0],pigment.inputs['Scale'])
    ridges=node('Bump',-392,-352)
    ridges.inputs['Strength'].default_value=.34
    ridges.inputs['Distance'].default_value=.000032
    t.links.new(strand.outputs[0],ridges.inputs['Height'])
    for face in (bs,next(n for n in t.nodes if n.type=='BSDF_TRANSLUCENT')):
        t.links.new(pigment.outputs[0],face.inputs[0])
        t.links.new(ridges.outputs[0],face.inputs['Normal'])
    by_thickness=node('MapRange',28,461)
    for j,v in enumerate((.22,.64,.014,.265),1):
        by_thickness.inputs[j].default_value=v
    t.links.new(a.outputs['Alpha'],by_thickness.inputs[0])
    paper=node('BsdfTransparent',379,-219)
    paper.inputs[0].default_value=(.92,.74,.461,1.)
    layer=node('MixShader',623,0)
    t.links.new(by_thickness.outputs[0],layer.inputs[0])
    t.links.new(next(n for n in t.nodes if n.type=='MIX_SHADER' and n!=layer).outputs[0],layer.inputs[1])
    t.links.new(paper.outputs[0],layer.inputs[2])
    out=t.nodes['Material Output']
    out.location=(849,0)
    t.links.new(layer.outputs[0],out.inputs[0])
    return m


def husk(collection):
    """An empty 14 mm floret. A crushed stalk end opens into a trough.
    Units in this pattern are mm. The cross-section twists as it dries."""
    rng=random.Random(SEED_HUSK)
    vs,fs,cols=[],[],[]
    def vertex(p,c,through):
        vs.append(tuple(x*.001 for x in p))
        cols.append((*c,through))
    def panel(length,width,sample):
        for i in range(length+1):
            for j in range(width+1):
                vertex(*sample(i/length,j/width))
                if i and j:
                    q=len(vs)-1
                    fs.append((q-width-2,q-1,q,q-width-1))
    def colour(a,b,t):
        return tuple((1.-t)*u+t*v for u,v in zip(a,b))
    dried,ear,edge,base_colour,stain=[shared._linear(c)[:3] for c in
                   ('#A29074','#DCD1A7','#E8DFC3','#644F3F','#725138')]
    # Irregularly spaced veins, tiny fold lines run along the lobes.
    def blade(t,s):
        root=1.-_ease(.0,.168,t)
        tip=_ease(.70,1.,t)
        margin=_ease(.38,.492,abs(s-.5))
        nick=_ease(.465,.5,abs(s-.5))*(.022*sin(132.*t+2.9*sin(25.*t)+s)+
                                        .044*cos(49*t+2.8*sin(13.*t)+8.*s))
        # A torn bite in the near lip has bent one bleached fibre back.
        bite=math.exp(-((t-.664)/.030)**2)*_ease(.218,0.,s)
        crease=math.exp(-((t+.11*s-.61)/.025)**2)*_ease(.39,.08,s)
        da=.12*sin(t*4.7)+.15*t*t+.37*bite
        a=(s-.5)*(4.26+.26*sin(8*t-1))+da+nick
        # Shattered, pressed folds within a millimetre of the stem.
        scar=.11*cos(3*a+.9)+.068*sin(8*a-.7)+.055*cos(19*a)
        x=-6.06+10.61*t+root*scar+tip*.10*sin(7*s)
        w=.145+.965*max(0.,sin(pi*t))**.82*(1.42-.95*t)+.22*root
        throat=0.
        for off,width,h in RIBS:
            d=(s-off+.008*sin(t*9.+off*17.))/width
            throat+=h*math.exp(-d*d)
        w+=throat*(.80+.18*cos(12*t+4*s))+.013*sin(13*t+14*s)
        w+=root*(.13*cos(4*a-.6)-.061*sin(9*a))-.124*crease
        w+=.024*sin(22.*t+34*s)+.041*sin(33*t-16*s)*margin
        centre=.42*sin(4.65*t+.41)+.08*sin(9*t)
        y=centre+sin(a)*w-.22*root
        foot=.24*root + .053*sin(8.3*t-1.51)**2 + 1.20*_ease(.57,1.07,t)
        z=foot + (1.-cos(a))*w*(1.07+.13*cos(7*s+2*t)) - 1.38*throat
        z+=.09*sin(9*t+8*s)*margin-.21*root*sin(4*s)
        stripe=.15+.68*_ease(.002,.057,throat)+.14*sin(20*s+3*t)
        strand=colour(dried,ear,stripe)
        strand=colour(strand,stain,.37*_ease(.38,.74,t)*_ease(.98,.66,t)+.31*crease)
        strand=colour(strand,stain,.6*math.exp(-((t-.284)/.056)**2-((s-.253)/.073)**2))
        strand=colour(strand,base_colour,root*(.75+.13*cos(34*s)))
        strand=colour(strand,edge,min(1.,(.63+.2*sin(29.*t))*margin+.32*tip))
        wear=.94+.071*sin(s*119.3+t*7.)+.15*sin(s*66.-t*2.1)+rng.uniform(-.085,.07)
        c=tuple(v*wear for v in strand)
        return ((x,y,z),c,.46+.145*margin-.22*root-2.3*throat+.075*bite)
    panel(111,60,blade)

    # Thin rolled hems and the fine whiskers of a crushed break.
    def strand(steps,fn,r,c,through=.44,n=7):
        last=Vector((0.,0.,1.))
        for j in range(steps+1):
            t=j/steps
            p=Vector(fn(t))
            axis=(Vector(fn(min(1,t+.006)))-Vector(fn(max(0,t-.006)))).normalized()
            side=axis.cross(last).normalized()
            last=side.cross(axis).normalized()
            for k in range(n):
                a=2*pi*k/n
                vertex(p+r(t)*(cos(a)*side+.76*sin(a)*last),c,through)
            if j:
                q=len(vs)-n
                for k in range(n):
                    h,l=q+k,q+(k+1)%n
                    fs.append((h-n,h,l,l-n))
    for s in (0.,1.):
        def rim(t):
            return (.016+.017*sin(t*pi))*(.89+.28*sin(t*18+4.*s)+.13*cos(t*49.-3.*s))
        strand(115,lambda t:blade(t,s)[0],rim,colour(edge,dried,.47),.46)
    for i in range(STEM_FIBRES):
        s=rng.uniform(.11,.94)
        p=blade(.006,s)[0]
        dx,dy,dz=rng.uniform(-.54,-.22),rng.uniform(-.31,.21),rng.uniform(.13,.39)
        strand(8,lambda t:(p[0]+t*dx,p[1]+t*dy,p[2]+dz*t*t),
               lambda t:.073-.063*t,colour(ear,edge,rng.random()))
    for t0,s0,dx,dz in SPLINTERS:
        p=blade(t0,s0)[0]
        strand(10,lambda t:(p[0]+t*dx,p[1]-.13*t,p[2]+dz*t+.064*sin(5.*t)),
               lambda t:.058*(1.-t)**.69+.006,edge,.56,8)
    # Strands that pulled free lengthways when the stem was crushed.
    # Rejoin the shell after an uneven length, leaving tiny slits.
    for start,end,lip,lift in ((.019,.31,.222,.148),(.039,.35,.717,.079),
                               (.027,.18,.111,.237),(.128,.432,.081,.18)):
        def shred(t):
            h=sin(t*pi)
            p=blade(start+t*(end-start),lip+.039*h)[0]
            return (p[0],p[1]-.073*h,p[2]+lift*h+.042*sin(t*3*pi))
        strand(24,shred,lambda t:.037+.021*sin(t*pi),colour(edge,dried,.49),.46)
    # Three fine tears along the high side of the break. The two
    # that peeled back along the grain still spring away at the tips.
    for i,(u,s,dx,dz) in enumerate(((.029,.93,-.68,.39),(.053,.885,-.87,.13),
                                    (.353,.971,-1.52,.31))):
        p=blade(u,s)[0]
        def peel(t):
            q=blade(u+t*max(-u,dx/10.61),s-.044*t)[0]
            return (p[0]+t*dx,q[1]-.087*t+.048*sin(4*t),
                    q[2]+dz*t**.85+.114*sin(3.84*t))
        strand(18,peel,lambda t:.062*(1.-t)**.7+.011,colour(edge,ear,.23*i),.56)
    # One pale awn, frayed into unequal needles. Curl the longer one up.
    barbs=[]
    for sign,limit in AWNS:
        p=blade(.978,.5+.113*sign)[0]
        def arm(t):
            d=t*limit
            kink=(.115 if sign>0 else .052)*sin(11.16*d)
            return (p[0]+d*(HUSK_LENGTH_MM-6.59-p[0]),
                    p[1]-.23*d+sign*(.23*d+.39*d*d),
                    p[2]+.33*d+.42*d*d+.69*sign*d+.121*sin(6.59*d)+kink)
        barbs.append((len(vs),sign,limit))
        def taper(t):
            return (.168*(1.-t)**.81+.011)*(.95+.113*cos(t*18.+sign*1.4))
        strand(24,arm,taper,colour(edge,ear,.11 if sign>0 else .75),.63,10)
    # The broken upper lobe partly folded over the opening.
    def flap(t,s):
        p=blade(.07+.79*t,.969)[0]
        width=(.89+.059*sin(37*t)+.029*sin(98*t))*sin(pi*t)**.84
        return ((p[0]+s*.47,p[1]-width*s,p[2]-width*s*(.13+.59*s)+.069*sin(6*s)),
                colour(ear,edge,s),.43+s*.16)
    panel(73,13,flap)
    ob=_mesh(collection,'Husk',vs,fs,[_shell_skin()])
    for f in ob.data.polygons: f.use_smooth=True
    att=ob.data.color_attributes.new(name='LIFE_Sheath',type='FLOAT_COLOR',domain='POINT')
    att.data.foreach_set('color',[x for c in cols for x in c])
    animate_husk(ob,vs)
    # Only the split ends yield. The air turns them under in each leap.
    # A short damped quiver follows the last half roll on the apron.
    ob.shape_key_add(name='LIFE_Dry')
    flex=ob.data.shape_keys
    flex.name='LIFE_Awns'
    for first,sign,limit in barbs:
        tail=ob.shape_key_add(name='LIFE_Long tip' if sign>0 else 'LIFE_Short tip',from_mix=False)
        tail.slider_min=-1.
        for j in range(250):
            u=(j//10)/24.
            p=tail.data[first+j].co
            p+=Vector((-.000044*sign,.000134,.00031))*(limit*u**1.86)
        for f,v in ((45.5,0.),(46.6,-.91),(48.2,.68),(49.5,0.),
                    (55.5,0.),(56.5,-.72),(57.7,.59),(58.75,0.),
                    (67.5,0.),(69.,-.66),(70.6,.71),(72.4,-.44),
                    (73.65,.26),(75.5,-.13),(77.,.043),(79.,0.)):
            # Once the shell beds down the short tip nearly touches
            # the slab and can recoil only a fraction as far as the long one.
            tail.value=v*(1. if sign>0 else (-.31 if f>=67.5 else -.69))
            tail.keyframe_insert('value',frame=f)
    _action(flex,'Husk • roll, catch and spring')


def animate_husk(ob,vs):
    """Airborne lift rides on the rolling shell. Sample support at each
    quarter-frame as it turns so neither the long barb nor the lip digs in."""
    import numpy as np
    points=np.asarray(vs)
    # frame, advance in mm, small lateral deflection in mm, spin, pitch, yaw
    # Loose in the wind before the first lift. The shell hesitates when
    # its mouth turns away from the flow. It catches the gust broadside
    # after the first landing and turns over once more on the second.
    stops=[(1,-91,-.8,-1.68,.00,.36),(27,-91,-.8,-1.68,.00,.36),
           (33,-90.6,-.72,-1.62,.008,.39),(37,-87.7,-.7,-1.39,.062,.52),
           (42,-81,-.32,-.47,-.09,.39),(45.56,-75,.04,.67,-.122,.08),
           (47.65,-65,.75,1.77,.32,-.21),(49.86,-53,-1.15,3.94,.13,.07),
           (50.67,-49,-1.45,4.38,.053,.25),(53.3,-27,-1.81,5.09,-.03,.33),
           (55.43,-8.45,-.14,7.08,-.081,.11),
           (56.87,-.75,1.45,7.64,-.23,-.26),(57.44,.36,1.55,7.81,-.245,-.28),
           (58,2.51,1.42,8.33,-.19,-.20),(58.97,7.16,.31,9.18,-.112,-.11),
           (63.2,18.5,-1.36,11.15,.036,.61),(67,24.6,-.51,12.45,-.046,.205),
           (70,27.7,-.28,13.44,.035,.043),(73,29.6,.01,13.09,.006,-.055),
           (76,29.87,.12,13.30,.004,-.09),(79,29.88,.11,4*pi+.66,.004,-.094)]
    for j in range(27*4,79*4+1):
        f=j/4
        x,tuck,roll,pitch,yaw=_hermite(stops,f)
        u=base.STRIPE_O[0]+x*.001
        # At each touchdown keep both ends on the bare strip. The
        # rolling rim steers with the ragged paint edge, then drags off.
        v=base.STRIPE_O[1]-.056+.184*u+tuck*.001
        ob.rotation_euler=(roll,pitch,base.YAW+yaw)
        rotation=ob.rotation_euler.to_matrix()
        z=-float((points @ np.asarray(rotation[2])).min())
        for start,stop,height in HOPS:
            t=(f-start)/(stop-start)
            z+=height*4*max(0.,t*(1.-t))
        ob.location=base.at(u,v,z)
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)
    _action(ob,'Husk • roll and catch',True)


def fines(collection):
    """The transition from unresolved powder to flecks. Wind lifts a few fine
    grains from each of four patches on the bare lip of the slab. All grain
    positions are sampled into a single mesh, independent of render order."""
    import numpy as np
    rng=np.random.default_rng(SEED_FINES)
    n=FINE_COUNT
    u01=lambda:rng.uniform(size=n)
    norm=lambda:rng.normal(size=n)
    cloud=rng.choice(4,size=n,p=[.29,.16,.37,.18])
    choose=lambda a,b,c,d:np.choose(cloud,[a,b,c,d])
    # Touch down on bare concrete. Some of the fines cross the joint.
    u0=np.clip(choose(-.117,-.077,-.004,.014)+norm()*.023,-.178,.043)
    # The original stripe is rotated relative to u. The seed patches are
    # each a few mm clear of its near lip even at the upwind end.
    v0=-np.maximum(.057-.19*u0,.069+norm()*.008)
    u1=u0+np.clip(.128+norm()*.046,.035,.23)
    stranded=(u1>=.047)&(u1<=.119)
    u1[stranded]=np.where(u1<.079,.045-u01()*.014,.123+u01()*.039)[stranded]
    u1=np.maximum(np.minimum(u0+.012,.046),u1)
    v1=np.minimum(-.055+.173*u1,v0+(u1-u0)*DV/DU+norm()*.004)
    high=np.clip(choose(.015,.008,.019,.012)+norm()*.005,.0035,.035)
    flight=np.clip((u1-u0)*FPS/(.25+u01()*.10),6.,20.)
    mid=BEAT+((u0+u1)*.5-base.FLAKE[0])/SLIP*FPS+norm()*2.43
    start=np.clip(mid-.48*flight,37.,74.)
    span=np.minimum(flight,80.-start)
    size=u01()
    scale=(.058+.085*size**.94)*.001
    # The coarsest fines skitter just ahead of the thread. They leave
    # on the leading edge and settle close to their point of departure.
    grit=size>GRIT_PERCENTILE
    scale[grit]=.001*(.16+.104*(size[grit]-GRIT_PERCENTILE)/(1.-GRIT_PERCENTILE))
    u1[grit]=np.minimum(.045,u0[grit]+.009+.021*u01()[grit])
    v0[grit]=np.minimum(-.055+.18*u0,v0+.009*u01())[grit]
    v1[grit]=v0[grit]+(u1[grit]-u0[grit])*DV/DU
    high[grit]*=.31+.46*u01()[grit]
    span[grit]=5.+4.*u01()[grit]
    front=BEAT-3.1+(u0-base.FLAKE[0])*FPS/SLIP
    start[grit]=np.clip(front+norm()*2.83,37.,80.-span)[grit]
    tilt=u01()*6.28
    spin=(2+u01()*6)*np.sign(norm())
    a=norm()*.0017
    b=norm()*.0015
    # A few fragments of the loose top crust leave more slowly than
    # the wind. They turn almost edge on as they land. The near edge
    # of the strip throws a handful of soft grains past the focus plane.
    k=LIFT_COUNT
    m=rng.choice(4,size=k,p=(.26,.18,.355,.205))
    def grouped(a,b,c,d):
        return np.choose(m,[a,b,c,d])
    def scatter():
        return rng.random(k)
    def spread():
        return rng.normal(size=k)
    fuzzy=np.arange(k)<SOFT_COUNT
    source=np.clip(grouped(-.081,-.06,-.031,.004)+spread()*.012,-.098,.021)
    travel=.011+.043*scatter()**1.6
    sink=np.minimum(.041,source+travel)
    y0=-.0545+.194*source-.014*scatter()**1.4-fuzzy*(.008+.015*scatter())
    y1=np.minimum(-.055+.184*sink,y0+(sink-source)*DV/DU+spread()*.0023)
    release=grouped(40.1,48.9,54.65,58.8)+spread()*2.21+2.*scatter()
    delay=np.clip(release,38.,65.)
    duration=grouped(8.25,6.2,8.15,7.9)+scatter()*4.+fuzzy*2.
    delay=np.minimum(delay,79.-duration)
    loft=grouped(.013,.007,.015,.009)*(.51+scatter()**1.4)+fuzzy*.013
    sizes=.001*(.102+.141*scatter()**1.29+fuzzy*.038)
    # A few on the leading side clear the narrow cut in the slab.
    # Rise along the gust, turn briefly broadside and come down on
    # the opposite edge, well in front of the stems in the joint.
    leap=(m==3)&~fuzzy&(sizes>.000154)&(sizes<.000209)
    source[leap]=.027+.014*np.sin(source[leap]*133.)
    sink[leap]=.136+.009*np.cos(sink[leap]*143.)
    y0[leap]=np.minimum(-.053,y0[leap])-.004*(1.+np.sin(sink[leap]*612.))
    y1[leap]=y0[leap]+(sink[leap]-source[leap])*DV/DU
    delay[leap]-=6.31+1.81*np.sin(source[leap]*742.)
    duration[leap]+=2.+1.86*np.cos(source[leap]*710.)
    loft[leap]=.0055+loft[leap]*1.17
    n+=k
    u0,u1=np.r_[u0,source],np.r_[u1,sink]
    v0,v1=np.r_[v0,y0],np.r_[v1,y1]
    start,span=np.r_[start,delay],np.r_[span,duration]
    scale,high=np.r_[scale,sizes],np.r_[high,loft]
    grit=np.r_[grit,np.ones(k)]
    tilt=np.r_[tilt,spread()*.77]
    spin=np.r_[spin,(1.2+scatter()*4.5)*np.sign(spread())]
    a=np.r_[a,spread()*.00135]
    b=np.r_[b,spread()*.0011]
    pts=np.array([[1.19,.28,-.06],[.21,.92,-.07],[-.96,.11,.18],
                  [-.33,-.79,-.07],[.03,-.11,.29]])
    shape=pts[None,:,:]*scale[:,None,None]*rng.uniform(.79,1.20,(n,5,1))
    shape[-k:,:,0]*=(.94+.77*scatter())[:,None]
    shape[-k:,:,1]*=(.75+.53*scatter())[:,None]
    def positions(f):
        t=np.clip((f-start)/span,0.,1.)
        h=4*t*(1.-t)
        tx=t+grit*.74*np.sin(2*np.pi*t)/(2*np.pi)
        x=u0*(1.-tx)+u1*tx
        y=v0*(1.-t)+v1*t+a*np.sin(t*5)*h
        z=np.maximum(.001,high+b*np.sin(t*7.1))*h
        # Scraps turn in flight, landing flat to avoid bright static points.
        r=np.sign(spin)*np.pi*t+(.3*spin+.41*np.sin(tilt+t*5))*h
        r[-k:]-=.21*spin[-k:]*h[-k:]
        c,d=np.cos(r)[:,None],np.sin(r)[:,None]
        m=tilt+t
        u,v=np.cos(m)[:,None],np.sin(m)[:,None]
        dx,dy,dz=[shape[:,:,j] for j in range(3)]
        rx=c*dy-d*dz
        rz=d*dy+c*dz*(.28+.72*h[:,None])
        pp=np.stack((x[:,None]+dx*u-rx*v,
                     y[:,None]+dx*v+rx*u,
                     z[:,None]+rz-rz.min(axis=1)[:,None]),axis=2)
        return pp.reshape((-1,3)).astype(np.float32)

    faces=[(i*5+j,i*5+(j+1)%4,i*5+4) for i in range(n) for j in range(4)]
    mat=fibre('Silt scatter','#D5CFC0',.55,.61)
    clay=fibre('Feldspar','#D0B699',.57,.64)
    pale=fibre('Fresh cleave','#E0DCCB',.75,.58)
    dark=fibre('Weathered crust','#938A78',.38,.77)
    ob=_mesh(collection,'Fines',positions(36).tolist(),faces,[mat,clay,pale,dark])
    shades=rng.choice(4,n,p=(.53,.18,.17,.12))
    shades[-k:]=rng.choice(4,k,p=(.18,.24,.47,.11))
    ob.data.polygons.foreach_set('material_index',np.repeat(shades,4).astype(np.int32))
    ob.location=base.at(*base.STRIPE_O)
    ob.rotation_euler=base.ROT
    block=ob.shape_key_add(name='LIFE_Still')
    keys=ob.data.shape_keys
    keys.name='LIFE_Silt'
    keys.use_relative=False
    for f in range(36,82):
        if f>36:
            block=ob.shape_key_add(name='LIFE_f%02d'%f,from_mix=False)
            block.data.foreach_set('co',positions(f).ravel())
        block.interpolation='KEY_LINEAR'
        keys.eval_time=block.frame
        keys.keyframe_insert('eval_time',frame=f)
    _action(keys,'Fines • flight',True)


def build():
    coll=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(coll)
    dust(coll)
    dust(coll,wide=True)
    flecks(coll)
    fines(coll)
    husk(coll)
