"""COVER | 001, upper starboard, station 37.85. S3 'Eight screws'.

Profiles in mm, shader and light coordinates in m. The profile datum is
COUNTERBORE below the analytic wing, except for the packing. Tangent +u
is aft, +v outboard. Indices start at 0 on the aft radial and advance CCW.
#1 is the replacement, #2 carries the tool skid. The wear map is made
by region_cover_wear at build time, then packed with the scene.

Timing controls for S3 are the outward slope in shoulder() and the shape
of land() by the slot. Both reflect the show sky. Keep the hardware fixed
to the aircraft and leave the surrounding wing and timing to base.
"""
from math import pi, tau, sin, cos, tan, atan2, hypot, radians as rad, exp
from random import Random
import bpy
from mathutils import Vector, Euler
import base
import shared
import region_cover_wear as service

SEED = 730376
HEADS, WIPES, HAIRLINES, WITNESS_CUTS = 8, 3, 3, 3
BRUISED = {0: -1, 2: 1, 5: 1}
DIRTY = {2: 2.17, 7: -.43}
# A fixed fastener circle, with a mix of service lives. Dimensions below
# describe the opening in each head, not changes to shank or bolt circle.
CLOCK = (8., base.SLOT_NORMAL-90., 114., 43., -48., -32., 73., 91.)
HEAD_DULL = (.071, -.052, .046, -.018, .044, .021, -.021, .073)
HEAD_RISE = (.18, .31, .458, -.108, .205, -.067, .316, .11)
DRIVER = ((5.05,.944,.37,1.40),None,(4.86,.94,.31,1.59),
          (4.33,.739,.42,1.32),(4.66,.803,.32,1.43),(4.96,.88,.38,1.55),
          (4.48,.846,.43,1.38),(4.72,.77,.39,1.28))
SEATING = ((.004,-.002),(.0,.0),(-.001,.021),(.012,.011),(-.001,-.009),
           (.017,.009),(.008,.013),(-.019,.003))
REPLACEMENT = round(base.SLOT_RADIAL * HEADS / 360)
BOLT_R = base.COVER_BOLT_R*1000
OD_R = base.COVER_RADIUS*1000
PAINT_Z = 3.69
COUNTERBORE = 1.32
# The sectors of enamel have a real hole for each countersink.
SECTOR, CROSS, TURN, DRIVE = 48, 9, 768, 128
STRIP_W = 4.6
STRIP_POS = (1.49,4.19,2.588)
STRIP_SIZE = (3.31,.61)
# The polished replacement has a very shallow rolled land. The straight
# portion is tangent to SLOT_SLOPE. The crown retreats by only a few microns.
NEW_SLOT = (4.705, .806, .41)
LAND_END = 1.258
LAND_FALL = .00091
LAND_FLAT = .689
# Width at the centre of the rubbed land compared to the untouched ends.
BURNISH = .722
# Slightly more metal left at the exit of the driver. The surface
# turns by less than one degree across the flat. The centre of the
# swage still reflects the cream opening at S3 frame 57.
TWIST = .0054
RIM_DIV = 1152
# Differences in draw of the collar at pairs of adjacent screws. Tangent
# slope, phase, mean offset. Across the polished land this is ~55 microns.
DRAW = (.0128, 1.139, -.0018)
SEAL_RUBS = ((3.843,.073),(4.645,.109))  # angle, half span in radians
RIM_NICKS = ((.761,.016,.027),(1.403,.009,.018),(1.665,.018,.051))
# Shallow drag marks across the shoulder of the centre plug. Local to slot.
# mm from its axis, endpoints along that axis, width, drift over the cut.
SLIPS = ((4.32,-8.96,-3.21,.366,5.41),(4.93,-8.7,-4.31,.182,3.96),
         (5.14,-8.56,-6.16,.161,2.21),(4.07,-8.07,-5.98,.132,2.09))
# Slip on the head to the left of the replacement. Millimetres.
CHIP_SHAPE = ((-1.024,-.658,.58),(-.922,-.592,.806),(-.737,-.589,.964),
              (-.435,-.632,.931),(-.314,-.759,1.402),(-.218,-.766,1.242),
              (-.085,-.683,1.39),(.155,-.866,1.192),(.348,-1.06,.918),
              (.445,-1.396,.897),(.596,-1.209,.955),(.631,-1.301,.835),
              (.73,-1.153,.755),(.77,-.79,.814),(.894,-.85,.734),(.949,-.52,.702))
HAIR = ((115.24,132.55,101.65,.62,.189),(107.7,121.65,82.92,.38,.16),
        (113.23,123.11,83.55,.24,.104))
# Socket, radius, start angle, arc length in degrees, width.
SCUFFS = ((2,10.17,183,38,.274),(2,10.43,204,19,.15),(2,11.05,198,45,.12),
          (2,11.13,162,14,.124),(1,11.21,157,13.8,.154),(1,11.59,141,25,.114),
          (0,15.3,221,25,.175),(0,15.5,244,17,.128),(-1,21.4,76,35,.264),
          (-1,21.67,71,28,.18))
# Centres, radii and pressure falloff of the three cloth sweeps, in metres.
WIPE_PATHS = ((.018,-.037,.154,.029,.043,.108,.148),
              (.012,-.033,.142,.018,.084,.091,.102),
              (.015,-.029,.119,.039,-.041,.079,.133))
M = .001


def xy(r,a):
    return (r*cos(a), r*sin(a))


def bolt(i):
    return xy(BOLT_R,tau*i/HEADS)


class Datum:
    """Minimum rotation +Z to normal. Resolve the residual camber at each vertex."""
    def __init__(self):
        self.group = base.collection('COVER')
        self.jet = base.jet()
        x,y,z = self.origin = base.COVER
        gx = (base.Z(x+.001,y)-base.Z(x-.001,y))/.002
        gy = (base.Z(x,y+.001)-base.Z(x,y-.001))/.002
        self.q = Vector((0,0,1)).rotation_difference(Vector((-gx,-gy,1)).normalized())
        self.basis = self.q.to_matrix()

    def height(self,u,v):
        x,y,z = self.origin
        a,b,c = self.basis
        # Project in the local normal direction. One Newton step is sufficient
        # over a 147 mm radius (< 0.001 mm residual away from the tangent).
        X = x + M*(a[0]*u+a[1]*v)
        Y = y + M*(b[0]*u+b[1]*v)
        return ((base.Z(X,Y)-z)/M-c[0]*u-c[1]*v)*c[2]

    def paint(self,u,v):
        # Shallow spring in the sheet and the pull under each screw.
        # The lockring, its packing and the plane of the filed land are invariant.
        r = hypot(u,v)
        t = atan2(v,u)
        bow = sin(pi*min(1.,max(0.,(r-16.)/122.)))**2
        setdown = (.113+.047*sin(3*t+.42))*exp(-((r-123.)/9.4)**2)
        pressure = exp(-2.45*(1.-cos(HEADS*t)))
        flex = .065*sin(.064*u+.097*v)+.032*cos(.142*u-.078*v+.46)
        flex += .018*sin(.132*v+.15*u+.241*cos(.14*u))
        pull = .118*exp(-((r-16.25)/5.32)**2)*(.77+.21*sin(3*t-.36))
        return self.height(u,v)+PAINT_Z+bow*(.203+.083*sin(3*t+.65)
                       +.084*cos(.036*u-.066*v)+.52*flex) - pressure*setdown-pull

    def link(self,ob):
        self.group.objects.link(ob)
        ob.parent = self.jet
        ob.location = self.origin
        ob.rotation_mode = 'QUATERNION'
        ob.rotation_quaternion = self.q


class Part:
    """CCW contours from outside to inside. Weld adjacent enamel sectors."""
    def __init__(self,datum,title,drop=COUNTERBORE):
        self.drop = drop
        self.d = datum
        self.name = 'COVER_'+title
        self.v, self.f, self.ids, self.mats = [], [], [], []
        self.lookup = {}

    def vert(self,p):
        key = tuple(round(x,5) for x in p)
        if key not in self.lookup:
            self.lookup[key] = len(self.v)
            u,v,z = p
            self.v.append((u*M,v*M,(z-self.drop)*M))
        return self.lookup[key]

    def loop(self,pts):
        return [self.vert(p) for p in pts]

    def join(self,outer,inner,mat):
        if mat not in self.mats:
            self.mats.append(mat)
        slot = self.mats.index(mat)
        assert len(outer)==len(inner)
        for i in range(len(outer)):
            self.f.append((outer[i-1],outer[i],inner[i],inner[i-1]))
            self.ids.append(slot)

    def finish(self,compact=False):
        if compact:
            # Discard points inside the patch replaced by the punch.
            active = sorted({i for face in self.f for i in face})
            remap = {i:k for k,i in enumerate(active)}
            self.v = [self.v[i] for i in active]
            self.f = [tuple(remap[i] for i in face) for face in self.f]
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v, [], self.f)
        for m in self.mats:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index', self.ids)
        mesh.polygons.foreach_set('use_smooth', [True]*len(self.ids))
        mesh.update()
        ob = bpy.data.objects.new(self.name, mesh)
        self.d.link(ob)
        return ob


def finish(name,code,col,rough,metal,coat=0.):
    mat = shared.finish(code,'COVER_'+name)
    p = mat.node_tree.nodes.get('Principled BSDF')
    mat.diffuse_color = shared._linear(col)
    p.inputs['Base Color'].default_value = mat.diffuse_color
    p.inputs['Metallic'].default_value = metal
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Roughness'].default_value = rough
    for n in mat.node_tree.nodes:
        if n.type=='MAP_RANGE':
            n.inputs['To Min'].default_value = rough*.69
            n.inputs['To Max'].default_value = rough*1.31
        if n.type=='TEX_NOISE':
            n.inputs['Scale'].default_value = 380.
    return mat


class Graph(shared._Graph):
    """Shortcuts for scalar control signals. One unit = one metre."""
    def __init__(self,title):
        super().__init__('COVER_'+title)
        self.co = self.node('TexCoord',-18).outputs['Object']

    def add(self,x,y,col):
        return self.math('ADD',x,y,col)

    def mul(self,x,y,col):
        return self.math('MULTIPLY',x,y,col)

    def remap(self,x,bounds,to,col,label=None,soft=False):
        n = self.node('MapRange',col,label)
        if soft:
            n.interpolation_type = 'SMOOTHSTEP'
        return self.bind(n,[(0,x),(1,bounds[0]),(2,bounds[1]),(3,to[0]),(4,to[1])])

    def noise(self,scale,detail,col,label,vector=None):
        return self.bind(self.node('TexNoise',col,label),[(0,self.co if vector is None else vector),
                       ('Scale',scale),('Detail',detail),('Roughness',.62)])

    def fibre(self,signal,scale,col,label):
        n = self.node('TexNoise',col,label)
        n.noise_dimensions = '1D'
        return self.bind(n,[('W',signal),('Scale',scale),('Detail',2.45),('Roughness',.58)])

    def attr(self,name,col):
        n = self.node('Attribute',col,name)
        n.attribute_name = 'COVER_'+name
        return n.outputs['Fac']

    def wear(self,im):
        pos = self.vec('SCALE',self.co,1./service.SPAN,-17)
        uv = self.vec('ADD',pos,(.5,.5,0.),-16)
        n = self.node('TexImage',-15,'Wear at the fasteners')
        n.image = im
        strokes = self.bind(n,[(0,uv)])
        sep = self.node('SeparateXYZ',-14)
        self.bind(sep,[(0,strokes)])
        return sep.outputs[:]

    def mix(self,x,y,f,col):
        return self.bind(self.node('MixRGB',col),[(0,f),(1,x),(2,y)])

    def bump(self,signal,microns,strength,col):
        return self.bind(self.node('Bump',col,'Surface relief'),[('Distance',microns*.000001),
                               ('Strength',strength),('Height',signal)])

    def done(self,inputs):
        p = self.bind(self.node('BsdfPrincipled',1,'Principled BSDF'),inputs)
        self.to_surface(p,2)
        return self.mat


def cloth(g):
    """One piece of photographed rag residue, in the direction of wiping."""
    import assets
    t = g.node('TexImage',-14,'Cloth residue')
    img = bpy.data.images.load(assets.path('acg_surfaceimperfections003','color'),check_existing=False)
    img.name = 'COVER_Chamois'
    img.colorspace_settings.name = 'Non-Color'
    t.image = img
    coord = g.bind(g.node('Mapping',-16),[('Vector',g.co),('Location',(.47,.53,0)),
                        ('Rotation',(0.,0.,1.34)),('Scale',(3.2,3.2,1.))])
    return g.bind(t,[(0,coord)])


def wipe(g,idx,wander,mottle):
    # Arc origin, nominal wipe radius and half-width, broad hand location, reach.
    dx,dy,r,w,x,y,reach = WIPE_PATHS[idx]
    radius = g.vec('LENGTH',g.vec('ADD',g.co,(-dx,-dy,0.),-17),None,-16)
    radius = g.add(radius,wander,-14)
    dist = g.math('ABSOLUTE',g.add(radius,-r,-13),0.,-12)
    radial = g.remap(dist,(.2*w,w),(1.,0.),-11,soft=True)
    fall = g.vec('LENGTH',g.vec('ADD',g.co,(-x,-y,0.),-17),None,-16)
    fade = g.remap(fall,(reach*.18,reach),(1.,0.),-15,soft=True)
    stroke = g.mul(radial,fade,-10)
    lines = g.fibre(radius,1300-203*idx,-13,'Wipe %d'%(idx+1))
    pressure = g.add(lines,g.mul(mottle,-.67,-12),-11)
    return g.mul(stroke,g.remap(pressure,(.14,.927),(-.37,.94),-10),-9)


def enamel(im):
    g = Graph('RR58 enamel')
    patch = g.noise(49.,3.,-16,'Lacquer')
    fine = g.noise(2240.,1.55,-16,'Orange peel')
    old = cloth(g)
    around = g.attr('Seat rub',-14)
    wander = g.mul(patch,.00198,-15)
    mottle = g.remap(old,(0.,.43),(-.037,.094),-12)
    sweeps = [wipe(g,i,wander,mottle) for i in range(WIPES)]
    polish = g.add(g.add(sweeps[0],sweeps[1],-8),sweeps[2],-7)
    micro = g.add(g.remap(patch,(.28,.72),(-.029,.026),-8),mottle,-7)
    texture = g.add(g.add(micro,g.mul(polish,-.211,-6),-5),g.mul(around,.085,-6),-4)
    top = g.remap(texture,(-.14,.138),(.032,.141),-3,'Aged clear coat')
    rough = g.remap(texture,(-.14,.138),(.081,.227),-3,'Buff')
    grime = g.add(g.mul(around,.489,-6),g.mul(old,1.134,-6),-5)
    age = g.add(g.mul(patch,.289,-5),g.add(grime,g.mul(polish,-.108,-5),-4),-3)
    paint = g.ramp(age,[(.092,(.8,.826,.81)),(.4,(.726,.751,.742)),
                       (.71,(.434,.414,.35)),(.98,(.244,.216,.186))],-2,'White over primer')
    spray = g.noise(640.,2.4,-11,'Lacquer flow')
    peel = g.add(g.mul(fine,.73,-9),g.mul(spray,.52,-9),-8)
    soot,damage,handling = g.wear(im)
    # Pigment, dirty undercoat, bright fresh cut. The dark halo lies
    # under the chipped film, so it can remain beside a bare, bright edge.
    edge = g.ramp(damage,[(0.,(.59,.60,.57)),(.32,(.53,.53,.49)),
                         (.57,(.24,.179,.091)),(.726,(.132,.122,.092)),
                         (.87,(.514,.492,.41)),(1.,(.748,.731,.671))],-5,'Feather edge')
    bare = g.remap(damage,(.35,.97),(0.,1.),-4)
    chip = g.remap(damage,(.54,.89),(0.,1.),-4)
    dirty = g.remap(soot,(.03,.95),(0.,.942),-4)
    paint = g.mix(paint,(.049,.036,.026,1.),dirty,-3)
    paint = g.mix(paint,edge,bare,-2)
    top = g.add(top,g.mul(soot,.204,-4),-2)
    top = g.add(top,g.mul(handling,.148,-5),-2)
    rough = g.add(rough,g.mul(handling,.098,-5),-2)
    rough = g.add(rough,g.mul(soot,.24,-5),-2)
    gloss = g.add(.877,g.mul(dirty,-.589,-4),-2)
    metalness = g.add(.069,g.mul(chip,.758,-4),-2)
    relief = g.add(g.mul(peel,.647,-4),g.mul(old,.858,-4),-3)
    step = g.add(g.mul(damage,-1.27,-4),g.mul(soot,.186,-4),-3)
    normal = g.bump(g.add(relief,step,-2),28.,.57,-1)
    g.mat.diffuse_color = shared._linear(shared.ENAMEL)
    return g.done([('Base Color',paint),('Roughness',rough),('Normal',normal),
                   ('Metallic',metalness),('Coat IOR',1.54),('Coat Weight',gloss),('Coat Roughness',top),('Coat Normal',normal)])


def apron(ob):
    # Darkening is concentrated in the small hollows around the screw heads.
    data = ob.data.attributes.new(name='COVER_Seat rub',type='FLOAT',domain='POINT')
    rub = []
    for pt in ob.data.vertices:
        u,v = pt.co.x/M,pt.co.y/M
        r = hypot(u,v)
        a = atan2(v,u)
        i = round(HEADS*a/tau)%HEADS
        x,y = bolt(i)
        t = atan2(v-y,u-x)
        distance = hypot(u-x,v-y)-8.04
        f = (.225+.38*sin(t*2.1+i*1.9)**2)*exp(-max(0.,distance)/1.46)
        if i in DIRTY:
            f += .865*exp(-max(distance,0.)/2.22-4.*(1.-cos(t-DIRTY[i])))
        f += (.34+.19*sin(a*6.31))*exp((15.8-r)/1.36)
        f += (.41+.15*cos(5*a)+.06*sin(27*a))*exp((r-138.1)/1.47)
        rub.append(min(1.,f))
    data.data.foreach_set('value',rub)


def cut_data(ob,fasteners=False):
    """Local polar origin and amount of tarnish for each turned part."""
    data = ob.data.attributes.new(name='COVER_Cut',type='FLOAT_VECTOR',domain='POINT')
    factors = []
    for pt in ob.data.vertices:
        x,y = pt.co.x,pt.co.y
        age = 0.
        if fasteners:
            i = round(atan2(y,x)*HEADS/tau)%HEADS
            u,v = bolt(i)
            x -= u*M
            y -= v*M
            age = HEAD_DULL[i]
        factors.extend((x,y,age))
    data.data.foreach_set('vector',factors)


def metal(name,stops,limits,metalness,relief,spacing=2750.,rim=False,im=None):
    """Lightly turned, then wiped across the cutting direction. Heights in µm."""
    g = Graph(name)
    axis = g.node('Attribute',-17,'Machining')
    axis.attribute_name = 'COVER_Cut'
    uv = axis.outputs['Vector']
    radius = g.vec('LENGTH',g.vec('MULTIPLY',uv,(1.,1.,0.),-16),None,-15)
    sep = g.node('SeparateXYZ',-15)
    g.bind(sep,[(0,uv)])
    bias = sep.outputs[2]
    offset = g.mul(bias,.023,-14)
    if name=='Keyway':
        axis = g.vec('DOT_PRODUCT',g.co,(.4472,.8944,0.),-13)
        cuts = g.fibre(axis,spacing,-12,'Cut across slot')
    else:
        cuts = g.fibre(g.add(radius,offset,-13),spacing,-12,'Turning')
    bloom = g.noise(204.,4.,-14,'Oxide')
    v = g.vec('MULTIPLY',g.co,(.198,1.,.225),-14)
    polish = g.noise(1572.,2.1,-13,'Polish',v)
    wash = g.add(g.mul(bloom,.514,-12),g.mul(polish,.486,-12),-11)
    face = g.add(g.add(g.mul(cuts,.218,-10),g.mul(wash,.782,-10),-9),bias,-8)
    grade = g.remap(face,(.284,.713),(0.,1.),-6)
    rough = g.remap(grade,(0.,1.),limits,-5,'Lustre')
    metalness = g.remap(grade,(0.,1.),metalness,-5,'Plating')
    if rim:
        # Cleaning is concentrated at the two most recently worked screws.
        # The other stretches carry a thin, mottled film of oxide.
        film = g.attr('Tarnish',-8)
        film = g.mul(film,g.remap(face,(.317,.658),(.67,1.16),-7),-6)
        rough = g.add(rough,g.mul(film,.25,-5),-4)
        metalness = g.add(metalness,g.mul(film,-.374,-5),-4)
    color = g.ramp(grade,[(a,shared._linear(s)[:3]) for a,s in zip((.0,.53,1.),stops)],
                   -4,'Cut to patina')
    normal = g.bump(g.add(cuts,g.mul(polish,1.13,-5),-4),relief,.65,-3)
    g.mat.diffuse_color = shared._linear(stops[1])
    if im is not None:
        stain,_,_ = g.wear(im)
        color = g.mix(color,(.068,.045,.028,1.),stain,-2)
        rough = g.add(rough,g.mul(stain,.28,-3),-2)
        metalness = g.add(metalness,g.mul(stain,-.44,-3),-2)
    controls = [('Base Color',color),('Metallic',metalness),
                ('Roughness',rough),('Normal',normal)]
    if name in ('Fastener','Old passivation','New fastener','Rolled collar'):
        # Broad directional highlights follow the cut on the lathe.
        arm = g.vec('MULTIPLY',uv,(1.,1.,0.),-12)
        turn = g.node('VectorTransform',-5,'Lathe axis')
        turn.vector_type = 'VECTOR'
        turn.convert_from,turn.convert_to = 'OBJECT','WORLD'
        tangent = g.bind(turn,[(0,g.vec('NORMALIZE',arm,None,-7))])
        controls.extend([('Tangent',tangent),('Anisotropic',.79 if name!='New fastener' else .63)])
    return g.done(controls)


def burnish():
    """The blade polished most of the land. Leave the ends rolled and satin."""
    g = Graph('Slot land')
    axis = g.node('Attribute',-17,'Screw axis')
    axis.attribute_name = 'COVER_Cut'
    a = rad(CLOCK[REPLACEMENT])
    pos = g.vec('DOT_PRODUCT',axis.outputs['Vector'],(cos(a),sin(a),0.),-16)
    grain = g.noise(1540.,2.5,-16,'Tool polish')
    radius = g.math('ABSOLUTE',g.add(pos,.000073,-15),0.,-14)
    reach = g.add(radius,g.mul(grain,.00061,-14),-13)
    rounded = g.remap(reach,(.00322,.00487),(0.,1.),-12,'End of burnish',True)
    surface = g.remap(grain,(.27,.72),(.02,.044),-11)
    rough = g.add(surface,g.mul(rounded,.158,-10),-9)
    color = g.ramp(rounded,[(0.,(.82,.787,.677)),(.84,(.592,.592,.548)),
                            (1.,(.474,.487,.461))],-7,'Plating')
    g.mat.diffuse_color = shared._linear('#E6E2D8')
    return g.done([('Base Color',color),('Roughness',rough),('Metallic',.948)])


def plug_steel(im):
    """A broad face turned in a lathe. Long scratches run round the axis.
    The less exposed metal along the keyway still carries grey oxide.
    """
    g = Graph('Steel plug')
    plane = g.vec('MULTIPLY',g.co,(1.,1.,0.),-17)
    radius = g.vec('LENGTH',plane,None,-16)
    stain = g.noise(136.,3.8,-15,'Oxide')
    grit = g.noise(1130.,2.1,-15,'Patina')
    cut = g.fibre(radius,3560.,-15,'Lathe feed')
    tools = g.fibre(radius,1337.,-15,'Facing passes')
    # The file grazed the lip along the tool axis, which breaks the
    # turning marks. The bright rim was protected by the retainer.
    cross = g.vec('DOT_PRODUCT',plane,(.447214,.894427,0.),-16)
    reach = g.math('ABSOLUTE',cross,0.,-15)
    near = g.remap(reach,(.0031,.0056),(1.,0.),-13,soft=True)
    ring = g.remap(radius,(.01195,.01264),(0.,1.),-13,soft=True)
    work = g.add(g.mul(cut,.222,-13),g.mul(tools,.103,-13),-12)
    glaze = g.add(g.mul(stain,.236,-13),g.mul(grit,.125,-13),-12)
    # A bright patch where the key skated over the oxide. It also
    # weakens the reflection of the concentric machining marks.
    q = g.vec('ADD',plane,(.002,-.009,0.),-16)
    dist = g.vec('LENGTH',q,None,-15)
    burn = g.remap(g.add(dist,g.mul(grit,.0032,-14),-13),(.002,.008),(1.,0.),-12,soft=True)
    value = g.add(g.add(work,glaze,-11),g.add(.153,g.mul(near,.069,-12),-11),-10)
    grade = g.add(value,g.add(g.mul(ring,-.064,-10),g.mul(burn,-.13,-10),-9),-8)
    basecolor = g.ramp(grade,[(.224,(.732,.743,.731)),(.394,(.582,.575,.539)),
                         (.51,(.371,.362,.349)),(.664,(.177,.147,.121)),
                         (.823,(.053,.044,.037))],-7,'Worked steel')
    rough = g.remap(grade,(.318,.672),(.083,.319),-7,'Lustre')
    stain,abrasion,drag = g.wear(im)
    # The turned face survived under the flange. A file has crossed the
    # circular grain only along the opposed points of tool contact.
    face = g.add(g.mul(cut,.44,-10),g.mul(grit,.19,-10),-9)
    relief = g.add(face,g.mul(drag,-1.65,-9),-8)
    normal = g.bump(relief,11.3,.76,-7)
    basecolor = g.mix(basecolor,(.039,.028,.021,1.),stain,-6)
    basecolor = g.mix(basecolor,(.842,.83,.8,1.),abrasion,-5)
    effect = g.add(g.mul(stain,.238,-6),g.mul(abrasion,-.062,-6),-5)
    rough = g.add(rough,effect,-4)
    # The wider lobe is perpendicular to the turning marks.
    turn = g.node('VectorTransform',-6,'Plug radius in world space')
    turn.vector_type = 'VECTOR'
    turn.convert_from,turn.convert_to = 'OBJECT','WORLD'
    tangent = g.bind(turn,[(0,g.vec('NORMALIZE',plane,None,-14))])
    g.mat.diffuse_color = shared._linear('#A9A69E')
    return g.done([('Base Color',basecolor),('Roughness',rough),('Metallic',.939),
                   ('Normal',normal),('Tangent',tangent),('Anisotropic',.94)])


def packing():
    # The exposed bead has a dull powdery bloom. Where the clamp squeezed
    # it against the collar, the raised rubber takes a low satin polish.
    g = Graph('Pressure seal')
    oxide = g.noise(102.,3.15,-14,'Bloom')
    grain = g.noise(1162.,2.4,-14,'Rubber')
    flat = g.attr('Compression',-14)
    dust = g.mul(g.add(g.mul(oxide,1.32,-12),grain,-11),.397,-10)
    tone = g.add(g.mul(flat,.54,-10),dust,-9)
    shade = g.ramp(tone,[(.01,(.021,.021,.023)),(.354,(.096,.089,.076)),
                        (.638,(.298,.265,.227)),(.94,(.612,.598,.539))],-8,'Wear')
    rough = g.remap(tone,(.154,.901),(.723,.214),-7)
    normal = g.bump(grain,67.,.84,-6)
    g.mat.diffuse_color = shared._linear('#665F5C')
    return g.done([('Base Color',shade),('Roughness',rough),('Metallic',.024),
                   ('Coat Weight',g.mul(flat,.43,-6)),('Coat Roughness',.18),
                   ('Normal',normal),('Coat Normal',normal)])


def finishes():
    im = service.bake([bolt(i) for i in range(HEADS)],CLOCK)
    return dict(
        paint=enamel(im), seal=packing(),
        oxide_red=finish('Inspection red','white','#C95332',.341,.18,.241),
        old_red=finish('Inspection red rubbed','white','#8B4637',.43,.163,.18),
        varnish=finish('Dry lacquer','white','#81402B',.244,.215,.32),
        stain=finish('Polish residue','white','#A7A596',.344,.045,.294),
        grit=finish('Embedded grit','white','#685F52',.487,.053,.114),
        mastic=finish('Sealant','gasket','#B9B4A7',.475,.068),
        dusty=finish('Old compound','gasket','#898377',.58,.066),
        dark=finish('Pocket','dark','#393736',.51,.33),
        base=finish('Retainer','steel','#828283',.33,.78),
        outer=metal('Oxidised return',('#ECECE6','#D4CDBD','#8F8069'),(.122,.334),(.864,.48),5.2,1360.,im=im),
        lip=metal('Turned edge',('#E5E5E0','#D2D2CC','#B7AB94'),(.036,.098),(.962,.84),.89,rim=True),
        seat=metal('Rolled collar',('#D8D9D6','#C7BFAD','#8C7D6C'),(.084,.292),(.909,.62),4.24,im=im),
        head=metal('Fastener',('#EBEBE5','#B6B2A6','#675547'),(.123,.38),(.93,.62),5.1,im=im),
        old=metal('Old passivation',('#DEDCCA','#C7B88B','#90754D'),(.193,.445),(.87,.56),6.1,1930.,im=im),
        new=metal('New fastener',('#DBDCD9','#C3C4C0','#ADAFA9'),(.135,.32),(.896,.796),2.82,im=im),
        bright=burnish(),
        centre=plug_steel(im),
        key=metal('Keyway',('#DAD9CE','#AEA79A','#635A48'),(.173,.43),(.91,.62),6.1,1635.),
        flank=finish('Slot walls','alloy','#B3B1AB',.393,.43),
        dirt=finish('Trapped oxide','dark','#604D39',.68,.12),
        zinc=finish('Old primer','gasket','#F7CD45',.339,.37),
        zinc_edge=finish('Chromate exposed','chrome','#FFCA32',.125,.796),
        burr=finish('Burnished burr','chrome','#CFCACE',.145,.9),
        worn=finish('Chafed coat','white','#D6D7CD',.315,.116,.092),
        scratch=finish('Scored lacquer','alloy','#ABAFA9',.31,.4),
    )


def turned(part,profile,n,centre=(0.,0.),local=None):
    x,y = centre
    angles = [tau*i/n for i in range(n)]
    prev = None
    for r,h,mat in profile:
        pts = []
        for a in angles:
            R,H = local(a,r,h) if local else (r,h)
            u,v = x+R*cos(a),y+R*sin(a)
            pts.append((u,v,part.d.height(u,v)+H))
        row = part.loop(pts)
        if prev is not None:
            part.join(prev,row,mat)
        prev = row
    return prev


def seal(d,m):
    a,b = m['seal'],m['dark']
    # Two compressed, freshly rubbed stretches in otherwise dull packing.
    def rub(t):
        return sum(exp(-((t-a)/w)**4) for a,w in SEAL_RUBS)
    p = Part(d,'Packing',0.)
    def locally(angle,r,z):
        k = .052*sin(17*angle)+.027*cos(59*angle)+.018*sin(95*angle)
        k += .026*sin(78*angle)*cos(106*angle)
        edge = min(1., (OD_R-r)*2.)
        pinched = rub(angle)*exp(-((r-145.84)/.55)**2)
        # A very small wandering edge remains outside the compression land.
        drift = .09+.04*sin(71*angle)+.021*sin(169*angle+.39)+.024*cos(36*angle)
        return r+k*edge-drift*(1.-edge)*rub(angle), z+k*.96-.102*pinched
    turned(p,[(OD_R,-.55,None),(OD_R,.105,a),(146.91,.14,a),
              (146.73,.17,a),(146.52,.185,a),(146.455,.238,a),(146.405,.308,a),
              (146.28,.404,a),(146.13,.424,a),(145.946,.422,a),(145.802,.38,a),
              (145.69,.292,a),(145.59,.182,b),(145.24,.15,b),
              (144.9,.16,b),(144.55,.22,b),(144.,.28,b)], TURN,local=locally)
    ob = p.finish()
    attr = ob.data.attributes.new(name='COVER_Compression',type='FLOAT',domain='POINT')
    wear = []
    # turned() stores complete rings consecutively.
    for i,pt in enumerate(ob.data.vertices):
        t = tau*(i%TURN)/TURN
        r = hypot(pt.co.x,pt.co.y)/M
        worn = rub(t+.014*sin(133*t+1.58*r))*exp(-((r-146.1)/.796)**4)
        wear.append(worn*(.878+.15*cos(118*t)+.094*sin(217*t)+.063*cos(49*t)))
    attr.data.foreach_set('value',wear)


def mastic(d,m):
    """Four squeezed runs of sealing compound, cut through at the ends.
    The underside of each run sinks back into the older rubber bed.
    """
    rng = Random(14337)
    p = Part(d,'Sealant repairs',0.)
    material = [m['seal'],m['mastic'],m['dusty']]
    p.mats.extend(material)
    for k,(a,length,level) in enumerate(((134.,.263,.91),(158.,.372,1.),
                                          (193.,.19,.85),(282.,.48,.93))):
        n = round(length*341.)
        cuts = [rng.uniform(.12,.87) for _ in range(3)]
        grain = [rng.gauss(0.,.071) for j in range(n+3)]
        for j in range(n+1):
            t = j/n
            rag = .035*sin(t*31+1.6)+.037*sin(13*t+k)+.019*sin(79*t+k*.4)
            rag += (grain[j]+grain[j+1]*2+grain[j+2])*.173
            f = min(1.,min(1-t,t)*16.)**.6
            wide = (1.+rag)*f*level
            row = []
            for h,(u,v) in enumerate(((.0,-.02),(.059,.294),(.19,.55),(.41,.61),
                                      (.56,.58),(.62,.62),(.739,.67),(.868,.54),
                                      (.942,.312),(1.,.113),(1.025,-.099))):
                r = 146.15+(2*u-1)*(.107+.831*wide)+.048*cos(22*t+1.7*u)+rag*.35
                th = rad(a)+t*length+.0015*sin(14*t+u*3)+.003*(u-.5)
                crack = max(exp(-((t-pos+.018*(u-.5))/.009)**2) for pos in cuts)
                z = v*(wide+.047*sin(11.*u+27*t)+grain[j]*.34)-.311*crack
                x,y = xy(r,th)
                row.append(p.vert((x,y,d.height(x,y)+z)))
            if j:
                for h in range(len(row)-1):
                    p.f.append((last[h],last[h+1],row[h+1],row[h]))
                    p.ids.append(0 if h in (0,9) or crack>.47 else 2 if
                                 (h<3 or h>7 or grain[j]+.041*sin(j*.21+k+h*.18)>.058) else 1)
            last = row
    p.finish()


def shoulder(d,m):
    # Rolling the exposed shoulder through about 14 degrees opens a sliver
    # of the actual sky. The short inner return only catches soft blue.
    p = Part(d,'Burnished seat')
    a,b,c = m['base'],m['lip'],m['seat']
    def drawn(t,r,h):
        # Tiny local variations of set and pressure. Three shallow nicks
        # at the outside of the land interrupt a perfectly even reflection.
        press = .012*sin(8*t+pi/2)+.006*sin(5*t)+.003*sin(17*t-.46)
        roll = .00152*sin(5*t+.39)+.0011*cos(13*t+1.72)+.00054*cos(51*t-.443)
        roll += .00056*sin(41*t-.23)*sin(13*t)+.00028*sin(106*t+.54)
        # Tiny flats where the wrench scraped the return. The inboard
        # edge of the fold has a wobble but the outer land keeps its slope.
        force = (.039*sin(17*t+.39)+.021*cos(46*t)+.013*sin(92*t+.18)
                 +.006*cos(137*t))*exp(-((r-139.43)/.69)**2)
        force -= sum(d*exp(-((a-t)/w)**2-((r-139.51)/.71)**2) for a,w,d in
                     ((2.372,.035,.113),(2.753,.013,.084),(2.87,.036,.159),
                      (3.469,.015,.09),(4.86,.04,.071)))
        # The rim takes up slightly unevenly on tightening. This changes
        # where a near-horizontal ray can reach the lens as it moves aft.
        load, phase, offset = DRAW
        roll += (offset-load*sin(4*(t-phase)))*exp(-((r-141.83)/2.56)**8)
        dish = sum(depth*exp(-((t-a)/span)**2) for a,span,depth in RIM_NICKS)
        # A slightly curled edge on the flange where it meets the seal.
        curl = .025*sin(8*t-.84)+.021*cos(17*t)+.009*sin(53*t+.42)
        hh = h+press+roll*(141.48-r)-dish*exp(-((r-142.87)/1.13)**2)
        hh += curl*exp(-((r-145.26)/.53)**2)
        return r+.016*cos(3*t-.67)+.007*cos(23*t),hh+force
    # A narrow, matt spun flange seats in the rubber. Its rolled toe
    # breaks the deep blue reflection of the bevel above it.
    toe = m['outer']
    turned(p,[(145.42,.72,None),(145.42,1.51,a),(145.36,1.696,toe),
              (145.29,1.818,toe),(145.16,1.866,toe),(144.61,1.818,toe),
              (144.42,1.865,toe),(144.25,2.027,toe),(144.12,2.416,toe),
              (143.87,2.705,c),(143.52,2.87,c),(143.22,2.953,b),
              (142.96,3.015,b),(142.64,3.091,b),(142.10,3.219,b),(141.6,3.337,b),
              (140.73,3.541,b),(140.48,3.599,b),(140.26,3.658,c),
              (140.09,3.707,c),(139.95,3.739,c),(139.75,3.761,c),
              (139.43,3.759,c),(139.06,3.737,c),(138.77,3.717,c),
              (138.67,3.688,c),(138.54,3.60,a),(138.36,3.37,a),(137.8,3.32,a),
              (137.6,.6,a)],RIM_DIV,local=drawn)
    ob = p.finish()
    cut_data(ob)
    tarnish = ob.data.attributes.new(name='COVER_Tarnish',type='FLOAT',domain='POINT')
    vals = []
    for pt in ob.data.vertices:
        x,y = pt.co.x,pt.co.y
        t,r = atan2(y,x),hypot(x,y)/M
        cloth = exp(-((t-1.236)/.427)**8)
        ox = .622+.197*cos(4*t-.42)+.093*sin(9*t)+.087*sin(33*t+.93*r)
        ox += .092*cos(8*r+.7*sin(t*13))
        ox += .188*cos(11*t+.65)+.109*sin(79*t+2.17*r)+.044*cos(116*t)
        # The shadow side is satin where the spinning has been buffed.
        # The outer bevel remains clean along the far horizon.
        polish = exp(-((t+2.6)/.171)**6)+.78*exp(-((t+1.619)/.158)**4)
        scale = exp(-((t+1.99)/.277)**4)+exp(-((t+1.089)/.113)**2)
        ox = ox*(1.-.74*polish)+scale*.295
        vals.append(min(1.,max(0.,ox*(1.-cloth))))
    tarnish.data.foreach_set('value',vals)


def disc(d,m):
    p = Part(d,'Pressed inspection plate')
    a,b = m['paint'],m['base']
    n = HEADS*SECTOR
    def row(radius,z):
        def edge(a):
            f = min(1.,max(0.,(radius-137.71)*1.52))
            # Vary the width of the hairline between paint and spun metal.
            runout = (.154+.065*cos(3*a)+.064*sin(7*a)+.037*sin(17*a)+.062*sin(63*a+1.38))
            runout += .289*exp(-((a-2.79)/.11)**2)+.147*exp(-((a-3.4)/.092)**2)
            u,v = xy(radius-runout*f,a)
            return u,v,d.paint(u,v)+z-.041*runout*f
        return p.loop(edge(tau*i/n) for i in range(n))
    prev = row(138.55,-1.55)
    for r,h,mat in [(138.55,-.34,b),(138.52,-.17,a),(138.44,-.066,a),
                    (138.32,-.014,a),(138.13,0.,a),(137.7,.0,a)]:
        nxt = row(r,h)
        p.join(prev,nxt,mat)
        prev = nxt
    # Map each aperture to its own sector. Equal samples at the joins.
    def patch(i):
        x,y = bolt(i)
        lo,hi = (i-.5)*tau/HEADS,(i+.5)*tau/HEADS
        outside = []
        for j in range(SECTOR):
            outside.append(xy(137.7,lo+(hi-lo)*j/SECTOR))
        for j in range(CROSS):
            outside.append(xy(137.7-32.7*j/CROSS,hi))
        for j in range(SECTOR):
            outside.append(xy(105,hi-(hi-lo)*j/SECTOR))
        for j in range(CROSS):
            outside.append(xy(105+32.7*j/CROSS,lo))
        hole = []
        for j,(u,v) in enumerate(outside):
            t = tau*(j-SECTOR/2)/len(outside)+i*tau/HEADS
            hole.append((x+8.48*cos(t),y+8.48*sin(t)))
        for w in (0.,.21,.42,.59,.74,.85,.92,.968,.99,1.):
            pts = []
            for (u,v),(s,t) in zip(outside,hole):
                U,V = u+w*(s-u),v+w*(t-v)
                pts.append((U,V,d.paint(U,V)-.075*w**5))
            ring = p.loop(pts)
            if w:
                p.join(last,ring,a)
            last = ring
        for r,h,mat in ((8.21,-.109,a),(8.075,-.19,a),(8.,-.315,a),(7.96,-1.12,b)):
            ring = p.loop((u,v,d.paint(u,v)+h) for u,v in
                     ((x+(s-x)*r/8.48,y+(t-y)*r/8.48) for s,t in hole))
            p.join(last,ring,mat)
            last = ring
    for i in range(HEADS):
        patch(i)
    prev = row(105.,0.)
    for j in range(1,27):
        nxt = row(105.-88.55*j/26,0.)
        p.join(prev,nxt,a)
        prev = nxt
    for r,h,mat in [(16.1,-.01,a),(15.88,-.08,a),(15.77,-.21,a),(15.72,-.85,b)]:
        nxt = row(r,h)
        p.join(prev,nxt,mat)
        prev = nxt
    apron(p.finish())


def seats(d,m):
    p = Part(d,'Countersinks')
    a,b,c = m['seat'],m['dark'],m['base']
    for i in range(HEADS):
        def setdown(t,r,h):
            settle = (.022*sin(t+i*2.8)+.006*cos(4*t-i)-.023*sin(i*3.2))
            # A worn patch on the seating ring catches grazing light,
            # especially where a driver slipped onto the retainer.
            f = min(1.,max(0.,(h-3.43)/.27))
            scrape = exp(-6.4*(1.-cos(t-rad(CLOCK[i])+i*pi)))
            scratch = .013*sin(9*t+i)+.007*cos(17*t-i)+.004*sin(23*t)
            dr = .062*sin(2*t+i*1.45)-.105*scrape
            tilt = .19*sin(t*2.+3.58*i)+.065*sin(5*t+.8*i)
            return r+f*dr,h+settle+f*(scratch-.085*scrape+tilt*(r-7.62))
        turned(p,[(8.13,2.41,None),(8.12,3.38,c),(8.,3.53,c),(7.95,3.647,a),
                  (7.86,3.708,a),(7.795,3.731,a),(7.594,3.778,a),(7.55,3.782,a),
                  (7.451,3.776,a),(7.29,3.69,a),(7.19,3.52,c),(7.05,3.26,b),
                  (6.32,2.61,b),(6.,1.82,b)], DRIVE,bolt(i),setdown)
    cut_data(p.finish(), True)


def key_outline(l,w,r):
    """Rounded milled slot, CCW from the middle of the right end."""
    q = DRIVE//4
    quad = [(l,(w-r)*j/6) for j in range(6)]
    quad += [(l-r+r*cos(j*pi/16),w-r+r*sin(j*pi/16)) for j in range(8)]
    quad += [((l-r)*(q-j)/(q-14),w) for j in range(14,q+1)]
    return (quad[:-1]+[(-u,v) for u,v in quad[:0:-1]]+
            [(-u,-v) for u,v in quad[:-1]]+[(u,-v) for u,v in quad[:0:-1]])


def land(a):
    x = max(0.,a-LAND_FLAT)/(.978-LAND_FLAT)
    return .027+a*tan(rad(base.SLOT_SLOPE))-LAND_FALL*x**1.57


def rubbed_width(u,v,offset):
    if v >= 0. or offset <= 0.:
        return 0.
    flat = max(0.,min(1.,(4.93-abs(u))/1.23))
    return BURNISH*offset*flat*flat*(3.-2.*flat)*(1.+.104*sin(.93*u-.42)+.047*cos(2.28*u))


def drive(p,m,last,centre,clock,top,i):
    """End-milled, relieved recess. i=None for the centre plug."""
    x,y = centre
    c,s = cos(clock),sin(clock)
    central, fresh = i is None, i==REPLACEMENT
    if central:
        l,w,r,depth = 11.71,2.18,.96,1.061
        topmat,lip,floor = m['centre'],m['seat'],m['key']
    else:
        if fresh:
            l,w,r = NEW_SLOT
            depth = 1.504
        else:
            l,w,r,depth = DRIVER[i]
        topmat,lip,floor = m[head_type(i)],m['seat'],m['key']
    # mm out from the wall, height relative to the head, running surface
    if fresh:
        # A burnished swage on the lip after tightening. Its back falls away
        # so the grazing reflection clears the opposite bank of the slot.
        section = [(LAND_END,0.,topmat),(1.184,.111,topmat),
                   (1.096,.243,topmat),(1.055,.269,lip),(1.024,.275,lip)]
        section += [(a,land(a),m['bright']) for a in
                    (.99,.968,.942,.89,.78,.65,.52,.411,.345,.17,.11,.071)]
        section += [(.026,.019,lip),(0.,-.036,lip)]
    elif central:
        # Smeared metal on the lower bank. The outer flat fades into
        # satin steel, leaving a narrower polished edge inside the cut.
        section = [(1.14,0.,topmat),(1.035,.008,topmat),(.935,.024,topmat),
                   (.842,.039,lip),(.761,.042,lip),(.694,.04,lip),(.609,.038,lip),
                   (.47,.027,lip),(.31,.014,lip),(.217,.004,lip),(.144,-.017,lip),
                   (.099,-.054,lip),(.028,-.223,lip),(0.,-.32,lip)]
    else:
        section = [(.85,0.,topmat),(.692,.006,topmat),(.564,.016,topmat),
                   (.49,.018,lip),(.36,.013,lip),(.278,.008,lip),(.21,.004,lip),
                   (.146,-.011,lip),(.10,-.039,lip),(.039,-.095,lip),(0.,-.178,lip)]
    wall = m['base'] if central else m['flank']
    section += [(-.012,-min(.49,depth*.57),wall),
                (-.025,-depth+.23,m['flank'] if central else wall),
                (-.102,-depth+.039,floor),(-.175,-depth,floor),(-.25,-depth,floor),(-.28,-depth,floor)]
    for a,h,mat in section:
        pts = []
        for u,v in key_outline(l+a,w+a,r+.58*a):
            z = h
            if fresh:
                # Fade the rolled metal towards the ends of the slot.
                grip = min(1.,max(0.,(-v-.04)/.737))
                if h>0.:
                    z = h*grip
                    # A slight crown along the length where a tool has
                    # dressed the edge. This breaks up the colour in the catch.
                    z -= grip*max(0.,a)*.00082*(u/4.3)**4
                    z -= grip*min(1.,max(0.,a/.25))*.005*(u/4.3)**4
                # The flat meets a wider part of the driver's face in the
                # middle. Keep its tangent at SLOT_SLOPE as it widens.
                extra = rubbed_width(u,v,a)
                v -= extra
                z += extra*tan(rad(base.SLOT_SLOPE))*min(1.,max(0.,(LAND_END-a)/.221))
                if v<0. and a>0.:
                    # A tiny twist across the file stroke. The light can
                    # enter and leave at different ends of the same slot.
                    t = u/3.64
                    turn = TWIST*(t-.96*t*t+.048*sin(2.12*u))-.00039
                    z += turn*(a+extra)*grip*min(1.,(LAND_END-a)/.21)
                if v>0 and a>0.:
                    z -= .074*max(0.,.287-a)*min(1.,v/.8)
            if central:
                # Last few turns of the key slightly displaced the two banks
                # at opposite ends. Leave the alloy down in the rebate intact.
                lead = exp(-((u-9.12)/1.51)**2-((v+2.25)/1.11)**2)
                heel = exp(-((u+9.78)/1.03)**2-((v-2.31)/.93)**2)
                eased = min(1.,max(0.,(h+.481)*3.12))
                v += (.56*heel-.53*lead)*eased
                z += (.224*lead+.243*heel)*eased*sin(3.81*a-.63)
                # Polishing is limited to the flat of the blade.
                if h<-.42 and v>0.:
                    v += .081*exp(-((u+8.4)/2.1)**2)
                # Out-of-square draw file dragged off towards one end.
                if v < 0 and a > 0:
                    lift = exp(-((u-4.8)/5.7)**4)
                    z += lift*max(0.,min(.275*a-.053,(1.14-a)*.57))
                    z += min(1.,a*2.)*(1.12-a)*(.026*u/11.+.005*sin(u*2.15))
            if i in BRUISED:
                # Paired upsets on opposite banks where the driver twisted.
                j = BRUISED[i]
                hot = exp(-((u-j*3.65)/.836)**4) if v>0 else 0.
                back = exp(-((u+j*3.95)/.669)**2) if v<0 else 0.
                hit = min(1.,max(0.,(h+.84)*1.69))
                if i==5:
                    hit *= .64
                u -= j*.22*hit*(hot-back)*exp(-((a-.22)/.411)**2)
                v += hit*exp(-((a-.024)/.588)**2)*(.591*hot-.482*back)
                upset = max(0.,min(1.,sin(4.15*a-.36)*1.25))
                z += hit*(.268*hot+.212*back)*(upset-.83*exp(-((a+.012)/.169)**2))
            if not fresh:
                # A slightly rolled, galled edge right where the wrench bit.
                edge = exp(-((a-.17)/.396)**2)*max(0.,min(1.,(h+.42)*4.))
                dirt = sin(2.*u+.6*v)*cos(3.26*u+v)+.4*cos(5.3*v-.4*u)
                z += edge*(.013 if central else .028)*dirt
                v += edge*(.021 if central else .046)*dirt
            U,V = x+u*c-v*s,y+u*s+v*c
            pts.append((U,V,top+z))
        ring = p.loop(pts)
        p.join(last,ring,mat)
        if fresh and mat is m['bright']:
            for k in range(DRIVE):
                if k < DRIVE//2+9 or k > DRIVE-8:
                    p.ids[-DRIVE+k] = p.mats.index(topmat)
        if (i in BRUISED or central) and mat==lip and .06<a<.84:
            # Small clean patches at torque contact.
            for k in range(DRIVE):
                if (central and 97<=k<=110) or (
                        i==0 and k in (45,46,47,48,49,109,110,111,112,113,114)) or (
                        i==2 and k in (15,16,17,18,19,20,21,77,78,79,80,81,82)):
                    if m['burr'] not in p.mats:
                        p.mats.append(m['burr'])
                    p.ids[-DRIVE+k] = p.mats.index(m['burr'])
        last = ring
    # Explicit floor triangles avoid a tessellator choosing diagonals
    # along the collinear edges of a shallow slot.
    middle = p.vert((x,y,top-depth+(.102 if central else 0.)))
    for k,v in enumerate(last):
        p.f.append((last[k-1],v,middle))
        p.ids.append(p.mats.index(floor))


def head_type(i):
    return 'new' if i==REPLACEMENT else 'old' if i==3 else 'head'


def fasteners(d,m):
    for i in range(HEADS):
        p = Part(d,'Head %02d'%(i+1))
        x,y = bolt(i)
        clock = rad(CLOCK[i])
        top = d.paint(x,y)+HEAD_RISE[i]
        head = m[head_type(i)]
        edge = m['new' if i==REPLACEMENT else 'seat']
        for r,h,mat in [(5.57,-1.94,None),(6.91,-.74,m['base']),(7.,-.52,m['base']),
                        (6.98,-.37,edge),(6.9,-.24,edge),(6.825,-.165,edge),
                        (6.71,-.091,edge),(6.56,-.043,edge),(6.37,-.012,head),
                        (6.28,-.002,head),(6.21,0,head)]:
            def rolled(a):
                # Shallow tool flats and nicks in the bearing edge. Never
                # distort the plane of the one specially burnished land.
                k = .019*sin(i*4+3*a)+.013*sin(i*3+8*a)+.01*cos(i+17*a)
                k -= (.03+.033*(i in BRUISED))*exp(-77*(1-cos(a-clock-.08)))
                dr = (.016,.0,-.061,.042,-.045,-.008,.005,-.073)[i]+k
                return x+(r+dr)*cos(a),y+(r+dr)*sin(a),top+h+.61*k*min(1.,(r-6.21)*4.)
            ring = p.loop(rolled(clock+tau*j/DRIVE) for j in range(DRIVE))
            if mat:
                p.join(last,ring,mat)
            last = ring
        # Keep the upset immediately beside the drive. The flat still
        # reads the sky over most of the head.
        if i==REPLACEMENT:
            s,c = sin(clock),cos(clock)
            l,w,r = NEW_SLOT
            a = LAND_END
            outline = key_outline(l+a,w+a,r+.58*a)
            ring = []
            for k,(u,v) in enumerate(outline):
                v -= rubbed_width(u,v,a)
                X,Y,Z = p.v[last[k]]
                ring.append(p.vert((.15*X/M+.85*(x+c*u-s*v),.15*Y/M+.85*(y+s*u+c*v),top)))
            p.join(last,ring,head)
            last = ring
        drive(p,m,last,(x,y),clock,top,i)
        # Machine each head in its own tangent plane. The replacement's
        # filed land was measured directly against the cover datum instead.
        if i!=REPLACEMENT:
            gx = (d.height(x+1.,y)-d.height(x-1.,y))*.5
            gy = (d.height(x,y+1.)-d.height(x,y-1.))*.5
            sx,sy = SEATING[i]
            p.v = [(u,v,h+(gx+sx)*(u-x*M)+(gy+sy)*(v-y*M)) for u,v,h in p.v]
        cut_data(p.finish(), True)


def punch(p,m,rows):
    # The centre-punch dot aligns with the scribed index on the flange.
    # Replace a patch of the pressed surface, retaining its shared boundary.
    opening = (rows[1][22:28] + [rows[j][28] for j in range(1,7)]
             + rows[7][28:22:-1] + [rows[j][22] for j in range(7,1,-1)])
    x,y,z = (v/M for v in p.v[rows[4][25]])
    z += p.drop
    rays = [atan2(p.v[k][1]/M-y,p.v[k][0]/M-x) for k in opening]
    for r,h,mat in ((1.31,0.,'centre'),(1.08,.006,'centre'),(.974,.037,'centre'),
                    (.872,.083,'seat'),(.782,.079,'burr'),(.727,.062,'burr'),
                    (.628,-.027,'seat'),(.29,-.366,'base'),(.127,-.482,'dark')):
        def struck(t):
            k = .058*cos(t+.7)+.063*sin(3*t)+.026*sin(7*t+1.4)
            return x+.79*r*(1.+k)*cos(t),y+.79*r*(.97+k)*sin(t),z+.72*h*(1.+1.7*k)
        rim = p.loop(struck(t) for t in rays)
        p.join(opening,rim,m[mat])
        opening = rim
    p.f.append(tuple(opening))
    p.ids.append(p.mats.index(m['dark']))


def centre(d,m):
    p = Part(d,'Centre retainer')
    a,b,c = m['seat'],m['dark'],m['base']
    # Thin turned retainer. A pair of stake marks pinch the inside edge
    # over the plug, leaving a crescent of compacted oxide at the joint.
    def peened(t,r,h):
        mark = sum(w*exp(-2*(1.-cos(t-a))/s**2) for a,s,w in
                   ((.65,.053,.32),(.804,.044,.175),(3.81,.055,.17)))
        edge = min(1.,max(0.,(15.84-r)/.48))
        return r-mark*edge+.055*sin(2*t+.52),h-.43*mark+.018*sin(7*t)+.021*cos(13*t)
    turned(p,[(15.96,2.69,None),(15.95,3.46,c),(15.87,3.57,a),(15.77,3.649,a),
              (15.66,3.697,a),(15.55,3.727,a),(15.21,3.709,a),(15.12,3.664,c),
              (15.06,3.6,b),(15.,3.37,b),(14.32,2.86,b)],384,local=peened)
    cut_data(p.finish())
    p = Part(d,'Steel plug')
    clock = atan2(-1.,2.)
    a = m['centre']
    top = 4.075
    # Concentrate samples at the narrow outer clearance of each end
    # of the keyway. Adjacent quads stay convex around the milled corners.
    theta = [clock+t-.205*sin(2*t) for t in (tau*j/DRIVE for j in range(DRIVE))]
    for r,h,mat in [(14.,2.7,None),(14.96,3.36,b),(15.,3.56,c),(14.92,3.72,c),
                    (14.73,3.84,c),(14.55,3.934,m['seat']),(14.43,3.98,m['seat']),
                    (14.3,4.002,m['seat']),(14.04,4.014,m['seat']),
                    (13.94,3.998,m['seat']),(13.87,3.913,c),(13.78,3.786,b),
                    (13.64,3.819,b),(13.5,4.022,a),(13.39,4.063,a),(13.31,top,a),(13.24,top,a)]:
        def swaged(t):
            # Rolled edge with paired tool strikes, on one side where
            # the staking punch last met the shoulder of the plug.
            dent = .0
            for a,w,depth in ((.668,.05,.26),(.802,.043,.211),(3.79,.064,.146)):
                dent += depth*exp(-2.*(1.-cos(t-a))/(w*w))
            take = dent*exp(-((r-14.04)/.573)**2)
            z = h-.82*take+(.012*sin(t*17+.26)+.007*cos(t*23))*max(0.,min(1.,r-13.3))
            return (r-take)*cos(t),(r-take)*sin(t),z
        ring = p.loop(swaged(t) for t in theta)
        if mat:
            p.join(last,ring,mat)
        last = ring
    # The shallow doming of the pressed face breaks the reflection at
    # the tool slot. The key flats themselves stay down on the datum.
    outer = [p.v[j] for j in last]
    rows = [last]
    for j in range(1,10):
        f = j/10.
        row = []
        for (x,y,z),(u,v) in zip(outer,key_outline(12.85,3.32,1.6212)):
            end = complex(u,v)*complex(cos(clock),sin(clock))
            X = (1-f)*x/M+f*end.real
            Y = (1-f)*y/M+f*end.imag
            h = top+.046*sin(f*pi)*(.79+.11*sin(.41*X+.1*Y))
            row.append(p.vert((X,Y,h)))
        p.join(last,row,a)
        if 2<=j<=7:
            index = len(p.f)-DRIVE+23
            del p.f[index:index+6], p.ids[index:index+6]
        rows.append(row)
        last = row
    punch(p,m,rows)
    drive(p,m,last,(0.,0.),clock,top,None)
    cut_data(p.finish(compact=True))


def trace(p,path,mm,rng,basecoat,edge,bite=.021):
    """A shallow scratch, feathered ends, one ragged and one upturned bank.
    The path already lies on its support. Outside vertices penetrate the paint.
    """
    for j,(x,y,h) in enumerate(path):
        t = j/(len(path)-1)
        taper = .056+.944*sin(t*pi)**.675
        w = taper*mm*rng.uniform(.64,1.15)
        slide = w*rng.uniform(-.112,.112)
        x0,y0,_ = path[max(0,j-1)]
        x1,y1,_ = path[min(len(path)-1,j+1)]
        a = atan2(y1-y0,x1-x0)+pi/2
        row = []
        for k,b in ((-.53,-.025),(-.38,.009),(-.17,bite),(.09,.013),(.38,.009),(.59,-.021)):
            u = x+(k*w+slide)*cos(a)
            v = y+(k*w+slide)*sin(a)
            row.append(p.vert((u,v,h+b)))
        if j:
            for k in range(len(row)-1):
                p.f.append((prev[k],row[k],row[k+1],prev[k+1]))
                mat = basecoat if (k>1 and rng.random()>.23) or k==0 else edge
                if mat not in p.mats:
                    p.mats.append(mat)
                p.ids.append(p.mats.index(mat))
        prev = row


def skid_point(t,e=0):
    x,y = bolt(2)
    a = rad(CLOCK[2]-180.)
    return x+t*cos(a)-e*sin(a), y+t*sin(a)+e*cos(a)


def skid(p,m,rng):
    d = p.d
    # Path from the exit at the end of the drive, over the shoulder of
    # the head, interrupted by the seat, into the paint where the hand slipped.
    path = []
    for t,h in [(4.88,-.01),(5.22,.015),(5.43,.002),(5.72,0.),
                (5.98,.0),(6.21,.0),(6.56,-.039),(6.71,-.082),(6.89,-.231)]:
        u,v = skid_point(t,.065+.04*(t-5))
        camber = d.height(u,v)-d.height(*bolt(2))
        sx,sy = SEATING[2]
        camber += sx*u+sy*(v-BOLT_R)
        path.append((u,v,d.paint(*bolt(2))+HEAD_RISE[2]+h+camber))
    trace(p,path,.64,rng,m['scratch'],m['burr'],.056)
    def paint(t,e):
        u,v = skid_point(t,e+.11+.00275*(t-8)**1.94)
        return u,v,d.paint(u,v)-.082*exp(-(t-8.)*.72)
    for start,end,width,delta in ((8.18,21.73,.47,0.),(8.09,13.76,.23,.28),
                                  (13.91,17.84,.17,-.35),(22.15,24.54,.115,-.034)):
        path = [paint(start+(end-start)*j/34,delta+.055*sin(.235*j)) for j in range(35)]
        trace(p,path,width,rng,m['scratch'],m['worn'])
    # Small broken flake lifted along the stroke. One lip exposes yellow
    # primer, the other is the old, dull abraded surface. Sink into the coat.
    chip = Part(d,'Primer')
    chip.mats = [m['worn'],m['zinc'],m['zinc_edge'],m['burr'],m['scratch']]
    for n,(t0,e0,l,w) in enumerate(((12.72,.205,1.858,1.02),(14.51,.19,.38,.357),
                                     (11.39,.98,.64,.18),(13.12,-.78,.81,.264))):
        for j,(u,lo,hi) in enumerate(CHIP_SHAPE):
            t = t0+u*l
            taper = sin(pi*j/(len(CHIP_SHAPE)-1))**.62
            low = lo*w+.09*sin(j*1.07)
            high = hi*w+.065*cos(j*1.86)
            row = []
            for k,(fraction,h) in enumerate(((.0,-.13),(.084,.028),(.22,.04),
                              (.42,.053),(.67,.046),(.791,.086),(.912,.067),(1.,-.123))):
                e = e0+(.12+.88*taper)*(low+(high-low)*fraction)
                x,y = skid_point(t,e)
                z = d.paint(x,y)-.029+(.04-taper*.026)*sin(j*.9+k)+h*taper
                if j in (0,len(CHIP_SHAPE)-1):
                    z -= .127
                row.append(chip.vert((x,y,z)))
            if j:
                for k in range(len(row)-1):
                    chip.f.append((last[k],row[k],row[k+1],last[k+1]))
                    idx = (4,1,1,1,2,1,0)[k]
                    if abs(j-10)<2 and k==3 and not n:
                        idx=3
                    chip.ids.append(idx)
            last = row
    chip.finish()


def lacquer_marks(p,m,rng):
    def on_paint(x,y):
        return x,y,p.d.paint(x,y)
    # Three broken radial hairs at the hand-rest. The cut darkens at the
    # start and peters out as the point bounced free of the enamel.
    for i in range(HAIRLINES):
        r0,r1,ang,delta,w = HAIR[i]
        path = [on_paint(*xy(r0+t*(r1-r0),rad(ang+t*delta+.025*sin(8*t))))
               for t in (k/32 for k in range(33))]
        trace(p,path,w*.827,rng,m['scratch'],m['worn'],.013)
    # Very short arcs round the worked sockets, left as the cover was lifted.
    for i,r,a,span,w in SCUFFS:
        x,y = (0.,0.) if i<0 else bolt(i)
        path = []
        for k in range(39):
            theta = rad(a+span*k/38)
            R = r+.222*sin(.15*k)+.031*cos(.54*k)+k*.015
            u,v,h = on_paint(x+R*cos(theta),y+R*sin(theta))
            path.append((u,v,h-.006-.006*cos(.491*k+i)))
        trace(p,path,w*.775,rng,m['worn'],m['worn'],.013)


def countersink_dirt(p,m,rng):
    # Two little irregular accumulations inside the relieved lips.
    for i,a in DIRTY.items():
        x,y = bolt(i)
        for j in range(59):
            t = j/58
            ang = a+(1.4 if i==2 else 1.012)*(t-.5)
            w = (.13+.48*sin(t*pi)**.83)*rng.uniform(.65,1.15)
            row = []
            for r,h in ((7.08,3.28),(7.19,3.516),(7.2+w*.48,3.746),(7.21+w*.84,3.801),(7.26+w,3.719)):
                u,v = x+r*cos(ang),y+r*sin(ang)
                row.append(p.vert((u,v,p.d.height(u,v)+h)))
            if j:
                for k in range(len(row)-1):
                    p.f.append((prev[k],prev[k+1],row[k+1],row[k]))
                    mat = m['dirt'] if (k<2 or rng.random()>.18) else m['scratch']
                    if mat not in p.mats:
                        p.mats.append(mat)
                    p.ids.append(p.mats.index(mat))
            prev = row


def witness(p,m,rng):
    from mathutils.bvhtree import BVHTree
    mesh = p.d.group.objects['COVER_Steel plug'].data
    top = BVHTree.FromPolygons([v.co/M for v in mesh.vertices],
                                [tuple(f.vertices) for f in mesh.polygons])
    def supported(path):
        fitted = []
        for x,y,z in path:
            pt = top.ray_cast((x,y,4.),(0,0,-1.),4.)[0]
            fitted.append((x,y,z if pt is None else pt.z+COUNTERBORE))
        return fitted
    # Broken cuts from the end of the driver over the edge of the steel.
    # An earlier position is almost polished away.
    for angle,width,offset in ((rad(37.),.378,0.),(rad(39.6),.154,.055)):
        line = []
        for r,h in ((10.51,4.075),(10.92,4.075),(11.46,4.075),(11.96,4.075),
                    (12.63,4.075),(12.97,4.075),(13.29,4.075),
                    (13.39,4.06),(13.51,4.021)):
            u,v = xy(r,angle)
            line.append((u+offset,v,h))
        trace(p,supported(line),width,rng,m['base'],m['burr'],.056)
    for i in range(WITNESS_CUTS):
        path = [(u,v,h) for r,h in ((13.95,4.),(14.04,4.01),(14.3,3.992),
                (14.43,3.98),(14.55,3.935),(14.73,3.84))
                for u,v in [xy(r,rad(37.1+i*.565))]]
        trace(p,supported(path),.194,rng,m['burr'],m['scratch'],.025)
    # The wider mark starts near the deformed left bank, on the dome.
    # The drag marks end before the circumferential relief.
    a = atan2(-1.,2.)
    for start,x0,x1,width,delta in SLIPS:
        path = []
        for j in range(26):
            t = j/25
            x = x0+(x1-x0)*t
            y = start+delta*t+.13*sin(t*4.)+.024*sin(t*17.)
            path.append((x*cos(a)-y*sin(a),y*cos(a)+x*sin(a),4.126))
        trace(p,supported(path),width,rng,m['base'],m['burr'],.038)


def wear(d,m):
    p = Part(d,'Service traces')
    rng = Random(SEED)
    skid(p,m,rng)
    lacquer_marks(p,m,rng)
    countersink_dirt(p,m,rng)
    witness(p,m,rng)
    p.finish()


def inspection(d,m):
    """Alignment lacquer, cracked across the joints. Project each daub
    onto the actual metal and enamel surfaces, even on partly buried heads.
    """
    from mathutils.bvhtree import BVHTree
    p = Part(d,'Witness lacquer')
    p.mats = [m['oxide_red'],m['old_red'],m['varnish']]
    def bvh(title):
        mesh = d.group.objects['COVER_'+title].data
        return BVHTree.FromPolygons([v.co/M for v in mesh.vertices],
                                    [tuple(f.vertices) for f in mesh.polygons])
    common = (bvh('Pressed inspection plate'), bvh('Countersinks'))
    for i,a,w,lo,hi,idx in ((0,-61,1.13,4.96,10.23,1),(3,146,1.89,3.04,11.87,0),
                             (5,74,1.89,4.34,10.26,1)):
        support = (bvh('Head %02d'%(i+1)),)+common
        X,Y = bolt(i)
        def surface(x,y):
            h = -1.
            for tree in support:
                point = tree.ray_cast((x,y,6.),(0,0,-1.),6.)[0]
                if point is not None:
                    h = max(h,point.z+COUNTERBORE)
            return h
        for j in range(104):
            u = j/103
            t = lo+(hi-lo)*u
            r = max(.03,sin(u*pi)**.36)
            taper = .77+.41*u+.12*cos(j*.25)+.098*sin(j*1.81)+.082*cos(j*.734)
            # Breaks left as the solvent dried in the exposed bridges.
            open_cut = min(abs(t-k) for k in (6.96,8.036,4.72+.1*i))
            loss = .84*exp(-((t-8.6-.21*i)/.52)**2) if idx else .0
            theta = rad(a)+.058*sin(u*2.7-.14)-.03*u
            row = []
            for k,(v,h) in enumerate(((-.55,-.048),(-.49,.043),(-.34,.075),
                       (-.09,.044),(.068,.069),(.29,.064),(.39,.029),(.5,-.084))):
                e = v*w*r*(taper-loss)+.026*cos(j*.81+v)+.038*sin(.42*j+2*v)
                x,y = X+t*cos(theta)-e*sin(theta),Y+t*sin(theta)+e*cos(theta)
                z = surface(x,y)
                pressure = min(1.,u*19.,(1.-u)*18.)
                z += (h+.051+.024*sin(j*.78+2.*v))*pressure-.055
                if open_cut<.16+v*.076:
                    z -= .229
                row.append(p.vert((x,y,z)))
            if j:
                for k in range(len(row)-1):
                    p.f.append((last[k],row[k],row[k+1],last[k+1]))
                    p.ids.append(2 if k in (0,6) else idx)
            last = row
    p.finish()


def contact(d,m):
    """Traces of dirt dragged aft from the joint. Take heights off the
    actual aircraft triangles so the ends merge into the underlying paint.
    All five groups stop inside the clearance circle.
    """
    from mathutils.bvhtree import BVHTree
    node = bpy.data.objects.get(base.JET+'.Starboard.Ogive')
    if node is None:
        return
    q_inv = d.q.inverted()
    origin = Vector(d.origin)
    tri = node.data
    pts = [q_inv @ (v.co-origin) / M for v in tri.vertices]
    faces = [tuple(f.vertices) for f in tri.polygons
             if any(abs(pts[k].x)<630 and abs(pts[k].y)<263 for k in f.vertices)]
    tree = BVHTree.FromPolygons(pts,faces)
    def seat(u,v):
        hit = tree.ray_cast((u,v,6.),(0,0,-1.),12.)[0]
        return hit.z if hit is not None else d.height(u,v)
    p = Part(d,'Aft of seal',0.)
    p.mats = [m['stain'],m['grit']]
    rng = Random(496)
    for theta,length,width in ((11.,25.,1.13),(53.,37.,.91),(81.,31.,.85),
                               (87.,39.,.67),(316.,21.,.74)):
        x,y = xy(146.54,rad(theta))
        for j in range(5):
            drift = rng.uniform(-.046,.02)
            start = rng.uniform(-1.24,-.27)
            l = length*rng.uniform(.53,1.02)
            w = width*(1.69 if j==0 else rng.uniform(.09,.49))
            shift = rng.uniform(-1.37,1.43) if j else 0.
            for k in range(47):
                t = k/46
                xx = x+start+t*l
                yy = y+shift+(xx-x)*drift+.069*sin(t*16.)
                spread = (1.-t)**.37*(.65+.18*sin(13*t+j)+rng.uniform(-.16,.22))
                row = []
                for h,(a,z) in enumerate(((-1.,-.019),(-.54,.004),(-.24,.009),(.19,.008),(.73,.005),(1.,-.021))):
                    v = yy+a*w*spread
                    z += seat(xx,v)+.003*sin(k*.688+j*15+h)-.019*t*t-.06*(k==0)
                    row.append(p.vert((xx,v,z)))
                if k and k<46:
                    for h in range(len(row)-1):
                        p.f.append((last[h],row[h],row[h+1],last[h+1]))
                        p.ids.append(0 if h!=2 or j in (0,3,4) else 1)
                last = row
    p.finish()


def sky_return(d):
    """For the enamel alone. Keep the long axis level through the roll."""
    name = 'COVER_LAMP_Sky'
    data = bpy.data.lights.new(name,'AREA')
    data.shape = 'RECTANGLE'
    data.size,data.size_y = STRIP_SIZE
    data.energy = STRIP_W
    data.color = (.42,.70,1.)
    data.diffuse_factor = 0.
    ob = bpy.data.objects.new(name,data)
    d.link(ob)
    src = d.q @ Vector(STRIP_POS)
    broadside = base.world(src)
    aim = (-broadside).to_track_quat('-Z','Y')
    # A fixed southern opening reflected from a banking wing. Counter-
    # rotate the linked light alone against the keyed aircraft attitude.
    # This is the softer light on the white field, not the slot catch.
    for f,bank,dp in base.ATTITUDE:
        q = Euler((rad(bank),rad(base.PITCH+dp),base.TRIM[2]),'XYZ').to_quaternion().inverted()
        ob.location = Vector(d.origin)+q @ broadside
        ob.rotation_quaternion = q @ aim
        ob.keyframe_insert(data_path='location',frame=f)
        ob.keyframe_insert(data_path='rotation_quaternion',frame=f)
    ob.light_linking.receiver_collection = d.group


def build():
    d = Datum()
    m = finishes()
    seal(d,m)
    mastic(d,m)
    shoulder(d,m)
    disc(d,m)
    seats(d,m)
    fasteners(d,m)
    centre(d,m)
    wear(d,m)
    inspection(d,m)
    contact(d,m)
    sky_return(d)
