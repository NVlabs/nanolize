"""Gando, looking through the undercarriage towards the sea.

Metres in the apron frame (s aft, t starboard). Surface pieces share their
borders. The only things on the slab are the two service-road lanterns.
S2 f63: pool heads at x .132 and .287, glazing around y .63. The transport
nose and arch are at x .55-.66, the eroded shoulder continues to frame right.
Moving traffic, global air and all shot choices are outside this package.
"""
import math
from math import cos, sin, pi, tau, radians, sqrt
from random import Random

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import base
import shared

SEED = 730630
N_BLUE_PER_EDGE = 22
N_RUNWAY_PER_EDGE = 12
N_THRESHOLD_SIDE = 6
N_RIDGE = 2
N_DOORS = 3
N_FLATTENED = 3
N_BLADE = 3
# Each number of openings is followed by the indices of the lit ones.
GLAZING = {'arch': (5,(2,)), 'tin': (4,(0,1)), 'tower4': (4,(0,)),
           'tower2': (2,()), 'north': (7,(3,4)), 'south': (8,(0,1,4))}
FOGGED = {(0,1), (1,4)}
# Indices start at -6 in each staggered bank
BLUE_BANKS = ((7.5, 28.), (16., 29.56))
# A half-pitch section beside the apron tie-in. Keep the same bank length
# in lamps, the same gaps after the stand and the stagger between sides.
TIGHTEN_AT = 0
DOME = ((.073,.0),(.070,.024),(.079,.05),(.077,.068),
        (.075,.09),(.067,.11),(.058,.123),(.039,.136),(.017,.142))
DEAD = {(0,-2), (0,4), (1,2), (1,7)}
OCCLUDED = {(0,1), (0,6), (0,3), (1,4), (1,0)}
# Frangible couplings knocked off true, in degrees downwind and across.
LEAN = {(0,0):(-7.,3.), (0,3):(8.,-2.), (0,6):(-5.,-4.),
        (1,-1):(6.,3.), (1,5):(8.5,-3.5)}
# Assembled from several generations of crown, with different baffles.
# The older lenses expose a smaller band of the prism to the horizontal.
# First and last unobstructed rings, indexed from 1 at the lip.
BAND = {(0,2):(3,5), (0,3):(2,7), (0,5):(2,6), (0,6):(2,7),
        (1,-1):(3,4), (1,0):(2,5), (1,1):(3,5), (1,3):(3,4),
        (1,4):(2,6), (1,5):(3,5), (1,6):(2,5), (1,8):(3,5)}
APRON_SPUR = BLUE_BANKS[0][0]-2.5*BLUE_BANKS[0][1]
EXIT_AT = ((-810., 1), (676., -1))
PATCHES = ((24., -1, 9.), (163., 1, 16.))
SODIUM_RGB = (1., .265, .033)
POOL_W = 300.
POOL_CORE = (5.55,4.05)
# Throw along s, beam width, edge softness, roll of the fitting.
POOL_AIM = ((2.14,88.,.65,-1.7), (-.91,66.,.89,3.2))
# Half-width scale across the road, soft radius in metres.
POOL_SHAPE = ((1.24,.137),(.82,.091))
WORN = ((1, 4, 10), (0, 6, 8))
# s, t, reach along s, reach across t, patches, relative radius
SCRUB = ((14,71,14,1.8,6,.85), (131,73,19,2.5,5,.8), (249,120,41,3.5,6,1.12),
         (74,173,58,8.,7,1.46), (275,204,95,11.,10,1.78), (603,329,174,16.,9,2.64))
# s, t, number of fragments, scatter, rise
OUTCROPS = ((26.,408.,6,13.,.26),(201.,405.,9,21.,.35),
            (263.,408.,6,11.,.43),(565.,402.,18,20.,.70),
            (641.,406.,7,25.,.57),(726.,409.,16,14.,.77),
            (817.,410.,5,4.,.65),(1066.,544.,13,27.,.97),
            (644.,532.,14,19.,.64),(747.,534.,11,18.,.86),
            (881.,529.,9,37.,.7),(1010.,531.,11,23.,.97),
            (1104.,536.,17,21.,.73),(1130.,542.,19,12.,.92),
            (114.,412.,5,17.,.57),(18.,405.,9,7.,.38))
# s,t,radius,height above soil, lee-side neighbours. Woody saltbush in
# irregular islands, well clear of the taxi strip, both lanes and the pad.
THICKETS = (
    (2.56, 68.2, .52,.43, 3), (20.08, 70.3, .64,.66, 1),
    (112.4, 72.7, .39,.29, 1), (151.9, 69.3, .56,.38, 2),
    (179.5, 70.7, .7,.51, 0),
    (11.6, 163., 1.25,.77, 3), (47.2, 158., .89,.61, 2),
    (123.8, 193., .74,.84, 3), (278.2, 190., .81,.68, 0),
    (362.4, 186., 1.13,.89, 3),
    (42., 313., 1.53,1.08, 2), (271., 331., 1.57,1.39, 3),
    (337., 342., 1.44,1.46, 2), (431., 321., 1.86,1.57, 3),
    (461., 313., .97,.94, 2), (609., 338., 1.49,1.37, 4),
)
N_FLEXIBLE = 5
# Graded flat along the runway, with low windrows in the unpaved middle.
# s, t, scatter along/across, number of runs, max height in metres.
WINDROWS = ((10,131,23,9,12,.19), (49,187,38,13,16,.27),
            (92,145,16,7,7,.15), (161,204,32,9,8,.16),
            (187,157,22,13,10,.23), (243,123,23,7,7,.19),
            (326,199,51,13,17,.29), (391,171,24,9,5,.20))

RIM = 15980.

def mat(tag, rgb, rough=.63, metal=0., light=None):
    col = shared._linear('#'+rgb)
    m = bpy.data.materials.new('FIELD_'+('EMIT_' if light else '')+tag)
    m.use_nodes = True
    m.diffuse_color = col
    p = m.node_tree.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value = col
    p['Roughness'].default_value = rough
    p['Metallic'].default_value = metal
    if light:
        color, value = light
        p['Emission Color'].default_value = (*color,1.)
        p['Emission Strength'].default_value = value
        m.cycles.emission_sampling = 'NONE'
    return m

def materials():
    m = {}
    for k,c,r,z in (
        ('Sand','E5CBA0',.78,0), ('Dust','D3BC9A',.84,0), ('Shingle','756352',.90,0),
        ('Infield','C49A6D',.84,0), ('Cinder','534944',.85,0),
        ('Bitumen','4A4746',.73,0), ('Taxi','766E63',.72,0),
        ('Paving','857A6C',.79,0), ('Repair','554D47',.64,0),
        ('Rubber','302B2D',.87,0), ('Chalk','C0BDB0',.71,0),
        ('Yellow','BC924A',.72,0), ('Ridge','574C48',.86,0),
        ('Mesa','786B65',.88,0), ('Ocean','15354A',.22,.1),
        ('Marl','A1937C',.81,0), ('Enamel','988F80',.46,.18),
        ('Zinc','848084',.5,.62), ('Pole','635D59',.53,.45),
        ('Black','272831',.63,.17), ('Brass','987444',.46,.4),
        ('Prism','283655',.18,.3), ('Stone','827975',.79,0),
        ('Roof','DCDAD2',.41,.22), ('Lime','E3DED1',.71,0), ('Sill','B5A994',.78,0),
        ('Battens','B7AEA2',.66,.08), ('Flashing','B3B0AB',.46,.28),
        ('Louvre','605C58',.63,.09), ('Reeded','626462',.39,.18),
        ('Overpaint','BEB5A5',.66,.06), ('DustCoat','A39281',.8,.02),
        ('Door1','E9E8DC',.46,.03), ('Door2','A9A6A1',.58,.07),
        ('Door3','DDCCB5',.62,.05), ('Truss','655754',.65,.21),
        ('Shade','25252C',.82,0), ('Tar','393536',.91,0),
        ('Glass','23303A',.24,.38), ('Fogged','716E6D',.42,.11),
        ('Hull','E2E4D9',.255,.13), ('Dural','D3D2C9',.316,.4),
        ('BrightAlloy','D6D4C7',.285,.77), ('Deicer','3D3735',.6,.02),
        ('DipGalvanised','A9ABAD',.29,.68), ('Sleeve','DDD6B8',.44,.13),
        ('Reflector','A09582',.31,.67), ('Film','817862',.42,.54),
        ('Stand','D7A455',.65,.14), ('Throat','3A4045',.64,.29),
        ('Ochre','856645',.88,0), ('Straw','D0B484',.71,0),
        ('Oxide','806B59',.68,.32), ('Broom','AD8E65',.76,0),
        ('Stem','6F5943',.85,0), ('Saltbush','655D45',.87,0)):
        m[k] = mat(k,c,r,z)
    for n, power in enumerate(POOL_CORE):
        m['Na'+str(n)] = mat('Sodium'+str(n),'E9AB64',.27,.04,(SODIUM_RGB,power))
        tint = (.097,.020,.002) if n else (.154,.036,.005)
        m['NaRim'+str(n)] = mat('SodiumEdge'+str(n),'AF7935',.34,.15,(tint,power))
    m['Skirt'] = mat('LensShoulder','161A38',.16,.09,((.0008,.009,.106),6.2))
    for n, (tint,w) in enumerate((((.0025,.049,1.),11.7),
                                  ((.003,.027,.71),6.1),
                                  ((.004,.148,.93),8.36))):
        lens = mat('Cobalt'+str(n),'143886',.21,.09,(tint,w))
        # Oblique rays cross more of the blue filter. Keep a brighter
        # patch in the middle of the optic, with darker rolled edges.
        nt = lens.node_tree
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        dot = nt.nodes.new('ShaderNodeVectorMath')
        dot.operation = 'DOT_PRODUCT'
        nt.links.new(geo.outputs['Incoming'],dot.inputs[0])
        nt.links.new(geo.outputs['Normal'],dot.inputs[1])
        focus = nt.nodes.new('ShaderNodeMapRange')
        focus.interpolation_type = 'SMOOTHSTEP'
        focus.inputs['From Min'].default_value = (.49,.78,.625)[n]
        focus.inputs['From Max'].default_value = .99
        nt.links.new(dot.outputs['Value'], focus.inputs[0])
        mix = nt.nodes.new('ShaderNodeMixRGB')
        mix.inputs[1].default_value = (.0005,.004,.064,1.)
        mix.inputs[2].default_value = (*tint,1.)
        nt.links.new(focus.outputs[0],mix.inputs[0])
        nt.links.new(mix.outputs[0],nt.nodes['Principled BSDF'].inputs['Emission Color'])
        m['Blue'+str(n)] = lens
    # The conical nickel surround gathers a little of the blue inside
    # the casting. The sockets on unlit units stay dark.
    m['Nickel'] = mat('NickelRing','78808A',.31,.71,((.008,.055,.31),.164))
    m['Milk'] = mat('Runway','AFA790',.24,.04,((1.,.77,.48),2.1))
    m['OldMilk'] = mat('RunwayApricot','B3915B',.33,.06,((1.,.46,.15),1.12))
    m['Quartz'] = mat('RunwayWhite','C9BDB3',.24,.05,((1.,.84,.65),2.67))
    for n,(tint,w) in enumerate((((1.,.58,.27),.78),((1.,.78,.58),.59),((1.,.44,.2),1.13))):
        m['Room'+str(n)] = mat('Slit'+str(n),'908477',.4,.05,(tint,w))
    shore_materials(m)
    finish_materials(m)
    works_materials(m)
    # These are filtered colours. Keep them through the grade's lamp
    # temperature pass. The gain for each bulb remains independent.
    for k in ('OldMilk','Quartz','Nickel','Guide','Guide2','OldGuide','Sliver'):
        nt=m[k].node_tree
        socket=nt.nodes['Principled BSDF'].inputs['Emission Color']
        color=nt.nodes.new('ShaderNodeRGB')
        color.outputs[0].default_value=socket.default_value
        nt.links.new(color.outputs[0],socket)
    return m

def finish_materials(m):
    """Use metre-scale variations: a whole threshold is a few pixels deep in S2."""
    import craft
    for i,key in enumerate(('DipGalvanised','Sleeve','Reflector')):
        craft.vary(m[key],hue=.014,value=.32,rough=.17,scale=4.4,seed=SEED%71+i)
    craft.grime(m['Sleeve'],height=.55,amount=.68,seed=51)
    for i,key in enumerate(('Dust','Shingle','Infield','Cinder','Sand','Marl','Broom',
                            'Bitumen','Taxi','Repair','Paving','Chalk','Yellow','Rubber')):
        if key in ('Infield','Dust','Bitumen','Taxi'):
            aggregate(m[key],key)
            continue
        s = (.16,.55,.24,.31,.11,.23,.54,.034,.069,.87,.18,.8,.64,.42)[i]
        craft.vary(m[key],hue=.012,value=.39 if i<7 else .27,rough=.19,scale=s,seed=i+42)
    for i,key in enumerate(('Zinc','Pole','Brass','Enamel','Oxide','Stone','Lime','Truss',
                            'Door1','Door2','Door3','Dural','Hull','Sill','Roof')):
        craft.vary(m[key],hue=.015,value=.24,rough=.16,scale=2.75 if i<6 else .22,seed=i+27)
        if key in ('Stone','Lime','Truss','Pole','Door1','Door2','Door3','Sill'):
            craft.grime(m[key],amount=.62,height=.55 if i<6 else 2.8,seed=i,streaks=i<6)

    # Dust-choked laps, with broad, irregular runs down the old sheets.
    # Stay in object space so the stain follows the slope of the barrel roof.
    for key in ('Door1','Door2','Door3','Lime','Roof','Battens','Overpaint'):
        coat = m[key]
        nt = coat.node_tree
        bs = nt.nodes['Principled BSDF']
        coords = nt.nodes.new('ShaderNodeTexCoord')
        stretch = nt.nodes.new('ShaderNodeVectorMath')
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = ((.12,1.55,.13) if key=='Roof' else (.98,1.32,.125))
        nt.links.new(coords.outputs['Object'], stretch.inputs[0])
        wash = nt.nodes.new('ShaderNodeTexNoise')
        wash.inputs['Scale'].default_value = .87
        wash.inputs['Detail'].default_value = 2.4
        nt.links.new(stretch.outputs[0],wash.inputs[0])
        level = nt.nodes.new('ShaderNodeMapRange')
        level.inputs['From Min'].default_value = .52
        level.inputs['From Max'].default_value = .72
        level.inputs['To Max'].default_value = .44 if key=='Roof' else .56
        nt.links.new(wash.outputs['Fac'],level.inputs[0])
        mix = nt.nodes.new('ShaderNodeMixRGB')
        mix.inputs[2].default_value = shared._linear('#7F6C57')
        nt.links.new(level.outputs[0],mix.inputs[0])
        inlet = bs.inputs['Base Color']
        if inlet.is_linked:
            nt.links.new(inlet.links[0].from_socket,mix.inputs[1])
        else:
            mix.inputs[1].default_value = inlet.default_value
        nt.links.new(mix.outputs[0],inlet)

    # Salt-chalked sheets. A diffuse nap on the long rake of the roof
    # rolls the sky over the crown, the pressed vertical sheets less so.
    for key in ('Roof','Door1','Door2','Door3','Lime','Battens','Overpaint'):
        p = m[key].node_tree.nodes['Principled BSDF'].inputs
        p['Sheen Roughness'].default_value = .58
        p['Sheen Tint'].default_value = shared._linear('#E6DBCE')
        p['Sheen Weight'].default_value = .32 if key=='Roof' else .22
        p['Coat Weight'].default_value = .39 if key=='Roof' else .26
        p['Coat Roughness'].default_value = .24 if key=='Roof' else .32

def aggregate(m,key):
    """Broad patches of shell sand, scoured dark beds on the headland.
    Thin lines of smoother aggregate on the two paved strips pick up sky.
    All coordinates are in metres. Avoid fine bump at grazing incidence.
    """
    nt = m.node_tree
    new,link = nt.nodes.new,nt.links.new
    p = nt.nodes['Principled BSDF'].inputs
    scale,lo,hi,dark,pale,r0,r1 = {
        'Infield': ((.254,.062,.87),.404,.577,'744E35','DEB578',.82,.486),
        'Dust': ((.087,.056,.37),.413,.565,'694D3C','EBD3A3',.79,.43),
        'Bitumen': ((.039,.174,.05),.36,.625,'312F32','736D70',.51,.285),
        'Taxi': ((.048,.228,.12),.357,.626,'564F4A','9A8A78',.63,.37)
    }[key]
    freq = new('ShaderNodeVectorMath')
    freq.operation = 'MULTIPLY'
    freq.inputs[1].default_value = scale
    link(new('ShaderNodeTexCoord').outputs['Object'],freq.inputs[0])
    texture = new('ShaderNodeTexNoise')
    texture.inputs['Scale'].default_value = 1.
    texture.inputs['Detail'].default_value = 4.5
    texture.inputs['Roughness'].default_value = .61
    texture.inputs['Distortion'].default_value = .19
    link(freq.outputs[0],texture.inputs[0])
    fac = new('ShaderNodeMapRange')
    fac.inputs['From Min'].default_value = lo
    fac.inputs['From Max'].default_value = hi
    link(texture.outputs['Fac'],fac.inputs[0])
    mix = new('ShaderNodeMixRGB')
    mix.inputs[1].default_value = shared._linear('#'+dark)
    mix.inputs[2].default_value = shared._linear('#'+pale)
    link(fac.outputs[0],mix.inputs[0])
    link(mix.outputs[0],p['Base Color'])
    rough = new('ShaderNodeMapRange')
    rough.inputs['To Min'].default_value,rough.inputs['To Max'].default_value = r0,r1
    link(fac.outputs[0],rough.inputs[0])
    link(rough.outputs[0],p['Roughness'])
    if key in ('Infield','Dust'):
        # Bleached seed and shell fragments catch the return at grazing
        # angles. The exposed reddish beds have much less of this nap.
        p['Sheen Tint'].default_value = shared._linear('#F9C590')
        nap = new('ShaderNodeMapRange')
        nap.inputs['To Min'].default_value = .08
        nap.inputs['To Max'].default_value = .81 if key=='Dust' else .65
        link(fac.outputs[0],nap.inputs[0])
        link(nap.outputs[0],p['Sheen Weight'])
        p['Sheen Roughness'].default_value = .48

class Batch:
    """One mesh per assembly. Work around a local pivot for accuracy."""
    def __init__(self, site, tag, pivot=base.ORIGIN, yaw=0):
        self.site, self.tag, self.pivot, self.yaw = site, 'FIELD_'+tag, pivot, yaw
        self.v, self.f, self.idx, self.smooth, self.slots = [], [], [], [], {}

    def face(self, verts, key, smooth=False):
        self.f.append(tuple(verts))
        self.idx.append(self.slots.setdefault(key,len(self.slots)))
        self.smooth.append(smooth)

    def poly(self, points, key):
        j = len(self.v)
        self.v.extend(points)
        self.face(range(j,len(self.v)),key)

    def land(self, x0,x1,y0,y1,z, key):
        self.poly(((x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)),key)

    def loft(self, rows, key, smooth=False, caps=True):
        # Sections ordered CCW when viewed from the last end.
        j, n = len(self.v), len(rows[0])
        for row in rows:
            self.v.extend(row)
        if caps:
            self.face(reversed(range(j,j+n)),key)
        for i in range(len(rows)-1):
            for k in range(n):
                a,b = j+k, j+(k+1)%n
                self.face((a,b,b+n,a+n),key,smooth)
            j += n
        if caps:
            self.face(range(j,j+n),key)

    def box(self, p, dims, key, rot=None):
        a,b,c = (s*.5 for s in dims)
        corners = ((-a,-b),(a,-b),(a,b),(-a,b))
        if rot is None:
            x,y,z = p
            rows = [[(x+i,y+j,z+k) for i,j in corners] for k in (-c,c)]
        else:
            rows = [[Vector(p)+rot@Vector((i,j,k)) for i,j in corners] for k in (-c,c)]
        self.loft(rows,key)

    def rod(self, a,b, r, key, end=None, n=10):
        a,b = Vector(a),Vector(b)
        q = (b-a).to_track_quat('Z','Y')
        circle = [q@Vector((cos(tau*i/n),sin(tau*i/n),0)) for i in range(n)]
        self.loft([[p+d*v for v in circle] for p,d in ((a,r),(b,end or r))],key,True)

    def build(self):
        coll,root,mats = self.site
        mesh = bpy.data.meshes.new(self.tag)
        mesh.from_pydata(self.v,[],self.f)
        for key in self.slots:
            mesh.materials.append(mats[key])
        mesh.polygons.foreach_set('material_index',self.idx)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        o = bpy.data.objects.new(self.tag,mesh)
        coll.objects.link(o)
        o.parent, o.location, o.rotation_euler.z = root,self.pivot,self.yaw
        return o

def shoal(x,centre,width):
    return math.exp(-((x-centre)/width)**2)

def ease(a,b,x):
    u = max(0.,min(1.,(x-a)/(b-a)))
    return u*u*(3.-2.*u)

def bay(site):
    """Roll off the shoulder, hold a pad for the military hangar, then lose 25 m.
    Most of the water is naturally occulted at an eye height of only 1 metre.
    """
    g = Batch(site,'Bay')
    rng = Random(SEED+1)
    w = base.RUNWAY_T+base.RUNWAY_W/2+5.
    prev = None
    # Finer ridge sampling around the shallow exposed shelves of the south bay.
    steps = list(range(-2500,-140,20))+list(range(-140,1550,2))+list(range(1550,2500,19))+[2500]
    for x in steps:
        u = rng.uniform(-1,1)
        v = .48*cos(x*.027)+.27*sin(x*.047)+.154*cos(x*.15)+.098*sin(x*.34)+u*.129
        coast = (base.COAST_T+27*sin(x*.012)+57*cos(x*.0041)+13*v
                 +8*sin(x*.038)+rng.uniform(-4,4))
        pad = ease(289.,321.,x)*ease(552.,502.,x)
        run = 1.-pad
        baymouth = shoal(x,90,108)
        bank = (.78*shoal(x,12,29)+2.06*shoal(x,234,61)+1.47*shoal(x,596,64)
                +2.37*shoal(x,710,151)+.72*v-.46*shoal(x,640,22))
        point = (5.4*shoal(x,1245,245)+2.25*shoal(x,1108,97)+
                 1.67*shoal(x,566,56)+.53*v)
        # A low broken headland overlaps the nearer shelf south of the hangar.
        # A second, steeper band near the edge shows through in a few places.
        shelf = (.89*shoal(x,651,48)+2.76*shoal(x,756,104)
                 +1.68*shoal(x,735,26)+.87*shoal(x,808,21)
                 +3.54*shoal(x,1118,98)+1.59*shoal(x,964,63))
        rubble = ease(535.,624.,x)*(.21*u+.35*sin(x*.091)+.32*sin(x*.227+u))
        point += shelf+rubble
        weather = ease(891.,1044.,x)
        # Keep the apron at the hangar level. Break up every other skyline.
        y = 402.+6*sin(x*.101)+2*u
        row = [(x,w,0.),
               (x,w+5+.56*v,run*(.031*u-.06*baymouth)),
               (x,308.+1.2*v,run*(.11*v-.09-.26*baymouth)),
               (x,344.+1.6*v,run*(.23*v-.42-.61*baymouth)),
               (x,y-24,run*(.20*bank-.63*baymouth-.22+.1*u)),
               (x,y,run*(.71*bank+.16*v-.68*baymouth-.27)),
               (x,y+6+1.7*u,run*(.79*bank+.15*u-.71*baymouth-.31)),
               (x,478.+4*v,run*(.37*v-.91-.5*baymouth)),
               (x,509.+3*v,run*(.52*point+.21*u-1.-.41*baymouth)),
               (x,521.+4*v,run*(.72*point+.08*u-.63-.41*baymouth)),
               (x,527.+5*v,run*((.74+.066*weather)*point+.14*u-.77-.42*baymouth)),
               (x,532.+6*v,run*(.94*point+.24*u-.81-.46*baymouth)),
               (x,542.+7*v,point+.25*u-.75-.57*baymouth),
               (x,569.+6*v,point*.70+.23*v-1.62),
               (x,coast-52,-7.3+2.6*v),
               (x,coast-15,base.SEA_H+3.6+2.2*v),
               (x,coast+10,base.SEA_H-2.7)]
        # Blend normals across the eroded shoulders so a tessellation edge
        # doesn't turn into a long stripe when viewed from near the ground.
        idx = len(g.v)
        g.v.extend(row)
        if prev is not None:
            for j in range(len(row)-1):
                a = idx+j
                b = a-len(row)
                col = 'Dust' if j<14 else 'Shingle'
                if x>530:
                    if j==9: col = 'Marl' if v>-.19 else 'Dust'
                    if j==10: col = 'Marl' if x<891 and v<.23 else 'Dust'
                    if j==3 and v<.12: col = 'Marl'
                g.face((b,a,a+1,b+1),col,True)
        prev = row
    g.build()

def shore(site):
    """All four slab boundaries are shared with APRON. No second ground below it."""
    a,b,l,r = base.APRON
    t0,t1 = base.TAXI_T-base.TAXI_W/2,base.TAXI_T+base.TAXI_W/2
    u0,u1 = base.RUNWAY_T-base.RUNWAY_W/2,base.RUNWAY_T+base.RUNWAY_W/2
    x0,x1 = sorted(base.THRESHOLDS)
    g = Batch(site,'Land')
    g.land(-2500,2500,-2200,l,0,'Dust')
    g.land(-2500,a,l,r,0,'Marl')
    g.land(b,2500,l,r,0,'Marl')
    g.land(-2500,x0,r,u1+5,0,'Dust')
    g.land(x1,2500,r,u1+5,0,'Dust')
    for v,w,k in ((r,r+2.1,'Paving'),(r+2.1,t0-1.75,'Infield'),(t0-1.75,t0,'Shingle'),
                  (t1,t1+2,'Shingle'),(t1+2,u0-5,'Infield'),(u0-5,u0,'Cinder'),
                  (u1,u1+5,'Cinder')):
        g.land(x0,x1,v,w,0,k)
    g.build()
    bay(site)

def water_material(m):
    """Dark water with short wind streaks. Fade to the existing sky at long range."""
    tree = m.node_tree
    link = tree.links.new
    new = tree.nodes.new
    p = tree.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value = 1.34
    uv = new('ShaderNodeTexCoord')
    scale = new('ShaderNodeVectorMath')
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = (.10,.018,.04)
    link(uv.outputs['Object'],scale.inputs[0])
    n = new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 1.
    n.inputs['Detail'].default_value = 3.4
    link(scale.outputs[0],n.inputs[0])
    bump = new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .57
    bump.inputs['Distance'].default_value = .89
    link(n.outputs['Fac'],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    # The camera grazes the sea at about 5-14 km. Resolve bands of
    # rougher water tens of metres across where the trade scuffs it.
    wind = new('ShaderNodeTexNoise')
    wind.inputs['Scale'].default_value = .153
    wind.inputs['Detail'].default_value = 2.8
    link(scale.outputs[0],wind.inputs[0])
    rough = new('ShaderNodeMapRange')
    rough.inputs['From Min'].default_value = .431
    rough.inputs['From Max'].default_value = .597
    rough.inputs['To Min'].default_value = .128
    rough.inputs['To Max'].default_value = .341
    link(wind.outputs['Fac'],rough.inputs[0])
    link(rough.outputs[0],p.inputs['Roughness'])
    p.inputs['Specular Tint'].default_value = (.48,.81,.97,1.)
    fade = new('ShaderNodeMapRange')
    fade.interpolation_type = 'SMOOTHERSTEP'
    fade.inputs['From Min'].default_value = 4040.
    fade.inputs['From Max'].default_value = 14000.
    link(new('ShaderNodeCameraData').outputs['View Distance'],fade.inputs[0])
    mix = new('ShaderNodeMixShader')
    link(fade.outputs[0],mix.inputs[0])
    link(p.outputs[0],mix.inputs[1])
    link(new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[2])
    link(mix.outputs[0],tree.nodes.get('Material Output').inputs[0])

def sea(site):
    # Distant water only, set on the same curved Earth as the airborne scenes.
    water_material(site[2]['Ocean'])
    g = Batch(site,'Atlantic')
    nr = 128
    radii = (534.,750.,1300.,2400.,4000.,6500.,9000.,11500.,14000.,RIM)
    for j,r in enumerate(radii):
        z = base.SEA_H-r*r/(2*shared.EARTH_RADIUS)
        for i in range(nr):
            a = tau*i/nr
            g.v.append((r*cos(a),r*sin(a),z))
            if j:
                k,l = j*nr+i,j*nr+(i+1)%nr
                g.face((k-nr,k,l,l-nr),'Ocean',True)
    g.build()

def ridges(site):
    """Interleaved bare shoulders seen behind the terminal in the glass."""
    rng = Random(SEED+12)
    for layer in range(N_RIDGE):
        g = Batch(site,'Inland%d'%layer)
        key = ('Ridge','Mesa')[layer]
        profile = ((-420,-.09),(-125,.63),(-48,.94),(0,1.),(76,.78),(178,.46),(274,.2),(410,-.06))
        m = len(profile)
        for i in range(-175,176):
            x = i*18.
            y = -705-layer*665+49*sin(i*.16)+rng.uniform(-13,13)
            h = (26+layer*31+11*cos(.126*i+layer)+6*sin(.052*i)+5*cos(i*.49)+rng.uniform(-2,2))
            start = len(g.v)
            for j,(offset,f) in enumerate(profile):
                r = h*f
                if j not in (0,3,m-1):
                    r *= 1.+.116*sin(.275*i+.91*j)+rng.uniform(-.04,.03)
                g.v.append((x,y+offset+7.*cos(i*.11+j),r))
                if start and j:
                    a = start+j
                    g.face((a-m-1,a-1,a,a-m),key,True)
        g.build()

def paint(g,x0,x1,t,width,z,key,breaks=()):
    """Interrupt longitudinal paint on each turnout."""
    cur = x0
    for x,r in sorted(breaks):
        if x-r>cur:
            g.land(cur,x-r,t-width/2,t+width/2,z,key)
        cur = x+r
    if cur<x1:
        g.land(cur,x1,t-width/2,t+width/2,z,key)

def taxi(site):
    g = Batch(site,'Taxi')
    a,b = sorted(base.THRESHOLDS)
    y,w = base.TAXI_T,base.TAXI_W/2
    g.land(a,b,y-w,y+w,0,'Taxi')
    paint(g,a,b,y,.167,.003,'Yellow')
    for side in (-1,1):
        breaks = [(x,29.5) for x,_ in EXIT_AT] if side>0 else [(APRON_SPUR,13.25)]
        for d in (.24,.54):
            t = y+side*(w-d)
            paint(g,a,b,t,.14,.0027,'Yellow',breaks)
    # Irregular scarf on the milled-in edge, with a black tar seal and re-striping.
    rng = Random(SEED+3)
    for x,side,L in PATCHES:
        t = y+side*w
        prev = None
        for j in range(28):
            u = j/27
            s = x+u*L
            d = (.85+.45*sin(u*12.)+.52*rng.random())*min(u*19,(1.-u)*7,1.)
            d += .51
            row = ((s,t,.001),(s,t-d*side,.001),(s,t-(d+.15)*side,.001))
            if prev:
                for m,k in enumerate(('Repair','Tar')):
                    p = (prev[m],row[m],row[m+1],prev[m+1])
                    g.poly(p if side<0 else p[::-1],k)
            prev = row
    g.build()

def stripe_path(g,pts,width,z,k):
    prev = None
    for i,p in enumerate(pts):
        u = (Vector(pts[min(i+1,len(pts)-1)])-Vector(pts[max(i-1,0)])).normalized()
        row = [(p[0]-u.y*d,p[1]+u.x*d,z) for d in (-width/2,width/2)]
        if prev:
            g.poly((prev[0],row[0],row[1],prev[1]),k)
        prev = row

def exits(site):
    """Two angled runway exits, then the narrow taxi spur at the north apron."""
    g = Batch(site,'Turnoffs')
    y0,y1 = base.TAXI_T+base.TAXI_W/2,base.RUNWAY_T-base.RUNWAY_W/2
    for x,direction in EXIT_AT:
        # Two straight tangents and flared corners.
        ends = ((0.,11.),(.032,5.85),(.067,2.21),(.133,0.),
                (.855,0.),(.926,1.88),(.969,6.6),(1.,14.))
        for width,z,k in ((18.6,.003,'Taxi'),(20.7,.0016,'Cinder')):
            prev = None
            for u,spill in ends:
                t = y0+(y1-y0)*u
                s = x+direction*(t-y0)*1.25
                row = ((s-width-spill,t,z),(s+width+spill,t,z))
                if prev: g.poly((prev[0],prev[1],row[1],row[0]),k)
                prev = row
        # Curve the yellow centre line away onto each parallel.
        pts=[]
        for j in range(61):
            v = j/60
            t = base.TAXI_T+v*(base.RUNWAY_T-base.TAXI_T)
            s = x+direction*((t-y0)*1.25-24*(1-v)**15+32*v**10)
            pts.append((s,t))
        stripe_path(g,pts,.14,.007,'Yellow')
        # A double holding line at the field side of the runway.
        t = y1-59
        s = x+(t-y0)*1.25*direction
        for j in (-.6,-.28,.28,.6):
            for a,b in (((-11.,11.),) if j<0 else ((k,k+.55) for k in range(-11,11))):
                points=[]
                for p in (a,b):
                    points.append((s+.625*p+.781*j*direction,t-.781*p*direction+.625*j))
                stripe_path(g,points,.127,.009,'Yellow')
    # Keep this spur beyond the service lane and between two blue lights.
    y = base.APRON[3]
    x = APRON_SPUR
    w = base.TAXI_W*.5
    g.poly(((x-13.28,y,.001),(x+13.28,y,.001),(x+w,y+6,.001),
            (x+w,base.TAXI_T-w-3,.001),(x+13.28,base.TAXI_T-w,.001),
            (x-13.28,base.TAXI_T-w,.001),(x-w,base.TAXI_T-w-3,.001),(x-w,y+6,.001)),'Taxi')
    for f in (-1,1):
        pts = [(x,y),(x,y+4)]+[(x+f*24*(1.-cos(i*pi/40)),
                      y+4+(base.TAXI_T-y-4)*sin(i*pi/40)) for i in range(1,21)]
        stripe_path(g,pts[1:] if f>0 else pts,.14,.004+f*.00045,'Yellow')
    g.build()

def runway(site):
    g = Batch(site,'Runway03_21')
    a,b = sorted(base.THRESHOLDS)
    y,w = base.RUNWAY_T,base.RUNWAY_W/2
    g.land(a,b,y-w,y+w,0,'Bitumen')
    dy = y-w-(base.TAXI_T+base.TAXI_W*.5)
    for sign in (-1,1):
        breaks = [(x+direction*dy*1.25,32.5) for x,direction in EXIT_AT] if sign<0 else []
        paint(g,a,b,y+sign*(w-.43),.5,.003,'Chalk',breaks)
    count = int((base.RUNWAY_L-170)/60)
    for j in range(count):
        s = (a+b)*.5 + (j-count*.5)*60.+14.
        g.land(s,s+32.,y-.37,y+.37,.003,'Chalk')
    g.build()

def designation(g,code):
    """Cut angular runway numerals directly from a 6 x 18 m stencil."""
    glyphs = {
        '3': ((0,18),(6,18),(6,10),(5,9),(6,8),(6,0),(0,0),(0,3),(1.27,3),
              (1.27,1.36),(4.67,1.36),(4.67,8),(2.25,8.44),(2.25,9.61),
              (4.67,10.12),(4.67,16.67),(1.27,16.67),(1.27,15),(0,15)),
        '2': ((0,18),(6,18),(6,11.3),(1.33,6.03),(1.33,1.33),(6,1.33),
              (6,0),(0,0),(0,6.55),(4.66,11.87),(4.66,16.67),(1.33,16.67),
              (1.33,13.6),(0,13.6)),
        '1': ((.62,14.82),(2.91,18),(4.18,18),(4.18,1.33),(5.5,1.33),
              (5.5,0),(1,0),(1,1.33),(2.79,1.33),(2.79,15.47),(.62,12.5))}
    for i,digit in enumerate(code):
        x = (-7.62,1.62)[i]
        if digit=='0':
            for u,v,a,b in ((0,1.34,0,18),(4.66,6.,0,18),(1.34,4.66,0,1.33),(1.34,4.66,16.67,18)):
                g.land(-50.-b,-50.-a,x+u,x+v,.003,'Chalk')
        else:
            g.poly([(-50.-v,x+u,.003) for u,v in reversed(glyphs[digit])],'Chalk')

def rubber(g,s,t,length,width,level,k,rng):
    left,right = [],[]
    for i in range(10):
        u = i/9.
        d = width*(.1+.83*sin(pi*u))*rng.uniform(.41,1.)
        y = t+width*rng.uniform(-.1,.1)
        left.append((-s-u*length,y-d,level))
        right.append((-s-u*length,y+d,level))
    g.poly(right+left[::-1],k)

def thresholds(site):
    for i,x in enumerate(base.THRESHOLDS):
        code = ('03','21')[i]
        g = Batch(site,'Threshold'+code,(x,base.RUNWAY_T,0),pi*i)
        rng = Random(SEED+50+i)
        designation(g,code)
        for j in range(N_THRESHOLD_SIDE*2):
            t = (-1 if j<N_THRESHOLD_SIDE else 1)*(2.6+(j%N_THRESHOLD_SIDE)*3.)
            if j in WORN[i]:
                cut = rng.uniform(-24,-13)
                g.land(-36,cut,t-.86,t+.86,.004,'Chalk')
                g.land(cut+rng.uniform(.62,1.2),-6,t-.86,t+.86,.004,'Chalk')
                for m in range(4):
                    rubber(g,5+rng.uniform(0,8),t-.63+.367*m,22+rng.uniform(-6,6),
                           rng.uniform(.09,.24),.006+.0005*m,'Rubber' if m!=1 else 'Tar',rng)
            else:
                g.land(-36,-6,t-.86,t+.86,.004,'Chalk')
        for f in (-1,1):
            for m,count in enumerate((3,3,2,2,1,1)):
                for k in range(count):
                    s = -148.-150.*m
                    t = f*(7.16+k*2.2)
                    g.land(s-22.5,s,t-.66,t+.66,.003,'Chalk')
        # Heaviest deposits close to the centreline in the touchdown zone.
        for j in range(71):
            s = rng.uniform(128,554)
            t = rng.gauss(0,2.42)
            rubber(g,s,t,rng.uniform(20,157),rng.uniform(.12,.43),
                   .005+j*.00015,rng.choice(('Tar','Rubber','Repair')),rng)
        g.build()

def edge_marker(g,x,y,h,k,angle,address):
    """Raised omnidirectional light. Worn stem, cast socket, fluted dome."""
    dx,dy = .008*cos(angle),.008*sin(angle)
    g.rod((x,y,-.003),(x,y,.026),.202,'Stone',.193,8)
    g.rod((x,y,.023),(x,y,.055),.118,'Truss',.114,7)
    g.rod((x,y,.048),(x,y,.121),.071,'Zinc',.05,7)
    pin = Vector((x,y,.108))
    first = len(g.v)
    g.rod((x,y,.101),(x+dx,y+dy,h-.018),.032,'Stand',.028,6)
    x,y=x+dx,y+dy
    g.rod((x,y,h-.063),(x,y,h-.014),.053,'Throat',.092,8)
    g.rod((x,y,h-.021),(x,y,h+.004),.092,'Zinc' if k=='Prism' else 'Nickel',n=8)
    # The curb masks some of the bulb on the oldest fittings. A deeper
    # lip and foot to the lens leave round dots with a small hot heart.
    n = 9
    start = len(g.v)
    scale = {'Blue0':1.055,'Blue1':.946,'Blue2':1.025}.get(k,1.)
    if address in ((1,-1),(1,3),(1,5)):
        scale *= .90
    low,high = BAND.get(address,(2,6))
    for j,(r,z) in enumerate(DOME):
        for a in range(n):
            g.v.append((x+r*scale*cos(tau*a/n),y+r*scale*sin(tau*a/n),h+z*scale))
        if j:
            tint = 'Skirt' if k!='Prism' and not low<=j<=high else k
            for a in range(n):
                u,v = start+(j-1)*n+a,start+(j-1)*n+(a+1)%n
                g.face((u,v,v+n,u+n),tint,True)
    g.face(range(len(g.v)-n,len(g.v)), 'Prism')
    g.rod((x,y,h+.046*scale),(x,y,h+.052*scale),.081*scale,'Prism',n=n)
    for a in (angle,angle+pi):
        g.rod((x+.081*cos(a),y+.081*sin(a),h),
              (x+.066*cos(a),y+.066*sin(a),h+.115),.004,'Zinc',n=4)
    if address in LEAN:
        pitch,roll = LEAN[address]
        turn = Matrix.Rotation(radians(pitch),3,'Y') @ Matrix.Rotation(radians(roll),3,'X')
        for j in range(first,len(g.v)):
            g.v[j] = pin+turn@(Vector(g.v[j])-pin)

def lamps(site):
    """Two offset stretches of low lights. No sampled emitters along the field."""
    rng = Random(SEED+35)
    for bank,y in enumerate(base.BLUE_T):
        g = Batch(site,'TaxiLightBank%d'%bank)
        start,spacing = BLUE_BANKS[bank]
        for i in range(-6,N_BLUE_PER_EDGE-6):
            station = i
            if bank==1 and i<=TIGHTEN_AT:
                station += .5 if i==TIGHTEN_AT else 1.
            x = start+spacing*station+rng.uniform(-.12,.12)
            h = rng.uniform(.251,.365)
            k = 'Prism' if (bank,i) in DEAD else 'Blue%d'%rng.randrange(3)
            edge_marker(g,x,y,h,k,rng.uniform(0,pi),(bank,i))
            if (bank,i) in OCCLUDED:
                # verge at these footings grows up in front of the optics
                weedy_foot(site,x,y,h,bank,i)
        g.build()
    g = Batch(site,'RunwayEdge')
    for side in (-1,1):
        y = base.RUNWAY_T+side*(base.RUNWAY_W*.5+1.6)
        # Incandescent runway fixtures. The light in the side lobes is
        # faint, strongest at the cleaner glasses on the seaward bank.
        for i in range(N_RUNWAY_PER_EDGE):
            x = 60.*i+(29. if side<0 else 56.)
            if side < 0 and abs(x-508.5)<33: continue  # south exit
            glass = rng.choice(('Milk','Milk','Quartz','OldMilk','OldMilk'))
            z = rng.uniform(.226,.32)
            g.rod((x,y,-.002),(x,y,.096),.108,'Stone',.079,6)
            g.rod((x,y,.095),(x,y,z),.034,'Brass',n=5)
            g.rod((x,y,z-.02),(x,y,z+.011),.074,'Black',n=6)
            g.rod((x,y,z),(x,y,z+rng.uniform(.085,.14)),.069,glass,.046,7)
    g.build()

def round_rect(x,y,r):
    return [(a*(x*.5-r)+r*cos(i*pi/2+j*pi/6),b*(y*.5-r)+r*sin(i*pi/2+j*pi/6))
            for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for j in range(4)]

def plinth(g,n,height):
    skew = (.039,-.062)[n]
    R = Matrix.Rotation(skew,3,'Z')
    g.loft([[R@Vector((u,v,z)) for u,v in round_rect(w,d,.038)]
            for z,w,d in ((-.002,.51,.48),(.11,.50,.47),(.18,.49,.46),(.208,.45,.42))],'Stone')
    # The edge of the footing was picked out in white. The lower coat
    # has gone on the older footing, exposing rough concrete.
    g.loft([[R@Vector((u,v,z)) for u,v in round_rect(w,d,.043)]
            for z,w,d in ((.056+.078*n,.506,.476),(.18,.494,.464),(.213,.45,.42))],
           'Sleeve',caps=False)
    g.box((0.,0.,.22),(.35,.33,.032),'Truss',R)
    for sign in (-1,1):
        for sign2 in (-1,1):
            x,y,_ = R@Vector((sign*.132,sign2*.115,0))
            g.rod((x,y,.226),(x,y,.280),.029,'Zinc',n=6)
    for a,b,r,r2,k in ((.225,.32,.112,.099,'Truss'),(.3,.59,.087,.083,'Pole'),
                       (.58,.62,.089,.086,'Zinc'),(.617,.93,.081,.076,'Pole'),
                       (.91,.985,.079,.07,'Truss'),(.981,height-.53,.067,.048,'DipGalvanised'),
                       (height-.58,height-.52,.062,.061,'Black'),
                       (height-.54,height-.208,.048,.048,'Pole')):
        g.rod((0,0,a),(0,0,b),r,k,r2,n=14)
    # Old, sun-faded band at the top of a safety sleeve. One still has its strap.
    g.rod((0,0,.329),(0,0,.535),.089,'Sleeve',.087,14)
    g.rod((0,0,1.02),(0,0,1.36-.16*n),.07,'Sleeve',.068,14)
    if n==0:
        g.rod((0,0,.365),(0,0,.39),.091,'Truss',n=14)
    else:
        g.rod((0,0,.373),(0,0,.413),.089,'Oxide',n=14)
    # Junction box forward of the older pole. Short, sunburnt conduit
    # clips to the shaft and drops to the cable trench through the plinth.
    if n:
        g.box((.133,.006,.514),(.142,.162,.271),'Oxide')
        g.box((.133,-.079,.514),(.159,.025,.258),'DipGalvanised')
        g.rod((.147,-.001,.193),(.147,-.001,.385),.031,'Black')
        g.rod((.132,-.001,.64),(.132,-.001,.83),.031,'Black')
        g.rod((.132,-.001,.82),(.049,-.001,.93),.031,'Black')
    # Fuse door and sleeve connection.
    g.box((.004,-.072,.696),(.132,.054,.373),'Pole')
    g.box((.004,-.102,.698),(.105,.015,.317),'Truss')
    g.box((.005,-.113,.685),(.082,.011,.274),'Stone')
    for z in (.576,.791):
        g.rod((.002,-.11,z),(.002,-.137,z),.011,'Zinc',n=6)

def lantern(g,n,tilt,head):
    """Pressed metal shell, pivot yoke, visor and recessed amber reflector."""
    def at(x,y,z):
        return head+tilt@Vector((x,y,z))
    def shell(rows,key):
        g.loft([[at(u,v,z) for u,v in round_rect(w,h,r)] for z,w,h,r in rows],key)
    h = head.z
    lamp = 'Na%d'%n
    back = 'Oxide' if n else 'Enamel'
    # Bring the yoke up behind the lamp. Keep the bulb clear in silhouette.
    mount = at(0.,-.285,.262)
    g.rod((0,0,h-.31),mount,.044,'Pole',n=12)
    g.rod(at(-.332,-.285,.262),at(.332,-.285,.262),.032,'Zinc')
    for sign in (-1,1):
        g.rod(at(sign*.327,-.282,.262),at(sign*.327,.008,.24),.025,'Truss',n=8)
        g.rod(at(sign*.275,.005,.240),at(sign*.357,.005,.240),.041,'Pole',n=10)
        g.rod(at(sign*.351,.005,.240),at(sign*.377,.005,.240),.021,'Zinc',n=6)
    # +Z is the back of the fitting. Rear barrel and ballast housing.
    shell(((.17,.574,.310,.058),(.246,.572,.306,.056),
           (.321,.484,.250,.051),(.363,.335,.192,.042)) ,back)
    shell(((.333,.286,.182,.032),(.442,.241,.173,.031)), 'Pole')
    for x in (-.09,-.044,0,.044,.09):
        g.box(at(x,0,.446),(.012,.153,.04),'Zinc',tilt)
    shell(((.150,.598,.337,.058),(.178,.599,.336,.06),(.185,.583,.321,.048)),'Black')
    shell(((.14,.571,.31,.047),(.155,.575,.312,.047)),'Zinc')
    shell(((.13,.522,.265,.048),(.145,.546,.279,.050)),'Truss')
    # A dished, rolled reflector. The return under the brow is the real
    # reflection of the tube. The two ends darken behind the sockets.
    g.loft([[at(u,v,z) for u,v in round_rect(w,h,r)] for z,w,h,r in
            ((.019,.537,.267,.044),(.03,.541,.276,.043),(.041,.518,.244,.048),
             (.088,.486,.201,.042),(.126,.367,.109,.037))],'Film' if n else 'Reflector',caps=False)
    shell(((.105,.385,.107,.05),(.115,.408,.14,.044),(.129,.415,.169,.044)),'NaRim%d'%n)
    # A shorter luminous tube on the older unit.
    g.rod(at(-.18,.001,.088),at(.176-.051*n,.001,.088),.034-.006*n,lamp,n=14)
    # The ceramic holders and one old bent guard overlap the tube ends.
    for end in (-1,1):
        x = -.197 if end<0 else .192-.047*n
        g.rod(at(x,.001,.088),at(x-end*.036,.001,.088),.049,'Film',.046,8)
    g.rod(at(-.207,.073,.04),at(.199,.069,.037),.013,'Throat',n=7)
    for dx in (-.188,.188):
        g.rod(at(dx,-.064,.078),at(dx,.064,.078),.014,back,n=8)
    # Thin face guard. Replaced with a finer wire on the newer lamp.
    for v in (-.249,.249):
        g.rod(at(v,-.108,.077),at(v,.108,.077),.011,'Zinc',n=6)
    for k in range(5):
        x = (k-2)*.079
        bend = .012*n if k==3 else 0.
        for a,b in ((at(x,-.124,.121),at(x+bend,-.09,.035)),
                    (at(x+bend,-.09,.035),at(x,.087,.034)),
                    (at(x,.087,.034),at(x,.12,.145))):
            g.rod(a,b,.0035+.0027*n,'Pole',n=6)
    for v in (-.09,.087):
        g.rod(at(-.197,v,.035),at(.192,v,.035),.0065,'Pole',n=6)
    # Short aluminium cowl rolled over at the lip. One visor has been knocked.
    overhang = -.121+.11*n
    for y0,z0,y1,z1 in ((.14,.194,.18,overhang),(.18,overhang,.17,overhang-.011)):
        g.loft([[(at(x,y,z)) for x,y in ((-.304,a),(.304,a),(.304,a+.014),(-.304,a+.014))]
                for a,z in ((y1,z1),(y0,z0))],back)
    for j in (-1,1):
        g.loft([[at(j*.29+dx,y,z) for y,z in ((-.15,.184),(-.15,.052),(.18,overhang),(.167,.191))]
                for dx in (-.011,.011)],'Pole')
    # A rolled lower return shields the bottom of the polished cup.
    g.box(at(0,-.14,.060),(.565,.036,.144),'DipGalvanised',tilt)
    g.rod(at(-.28,-.138,-.012),at(.28,-.138,-.012),.017,'Zinc',n=9)
    # Ballast mounted on the rear of the newer luminaire, and a jointed
    # short conduit on its weather side. A few rounded steps break the lip.
    if n==0:
        shell(((.41,.299,.209,.026),(.485,.288,.195,.027),(.52,.19,.17,.026)),'Enamel')
        for dx in (-.101,-.058,-.015,.028,.071):
            g.box(at(dx,.106,.454),(.018,.053,.07),'Pole',tilt)
        g.rod(at(.145,.02,.446),at(.227,.02,.446),.031,'Black')
        g.rod(at(.222,.02,.446),at(.221,.01,.28),.029,'Pole')
    else:
        for j in (-1,1):
            g.rod(at(.144*j,-.203,.36),at(.144*j,-.224,.106),.022,'Zinc')
            g.rod(at(.144*j,-.224,.106),at(.144*j,-.13,.083),.021,'Pole')
    # The short insulated cable runs down one cheek of the yoke.
    last = None
    for j in range(12):
        u = j/11.
        p = at(.124+.181*sin(u*pi),-.027,.353).lerp(Vector((.055,0,h-.61+.137*n)),u)
        p.z -= (.16-.039*n)*sin(pi*u)
        p.y += (.156+.075*n)*sin(pi*u)
        if last is not None:
            g.rod(last,p,.013,'Black',n=7)
        last = p

def service(site):
    coll,root,_ = site
    for n,(x,y,h) in enumerate(base.SERVICE_POOLS):
        tag = 'Pool'+str(n+1)
        g = Batch(site,tag,(x,y,0))
        head = Vector((0.,0.,h))
        reach,angle,blend,roll = POOL_AIM[n]
        axis = (Vector((reach,base.LANE_T-y,0.))-head).normalized()
        tilt = axis.to_track_quat('-Z','Y').to_matrix()@Matrix.Rotation(radians(roll),3,'Z')
        plinth(g,n,h)
        lantern(g,n,tilt,head)
        g.build()
        name = 'FIELD_LAMP_'+tag
        data = bpy.data.lights.new(name,'SPOT')
        data.energy = POOL_W
        data.color = SODIUM_RGB
        data.spot_size, data.spot_blend = radians(angle), blend
        data.shadow_soft_size = POOL_SHAPE[n][1]
        obj = bpy.data.objects.new(name,data)
        coll.objects.link(obj)
        obj.parent = root
        obj.location = x,y,h
        obj.rotation_euler = tilt.to_euler()
        obj.scale.x = POOL_SHAPE[n][0]

def slits(g,x,y,z,w,h,n,lit,side=-1,infill=.93,workshop=False):
    """Recessed lights and deep unlit panes. Irregular shutters and vent bars."""
    rng = Random(SEED+int(13*x+127*z))
    for i in range(n):
        cx = x-w*.5+w*(i+.5)/n
        b = w/n*infill
        k = 'Room%d'%((i+int(x))%3) if i in lit else 'Glass'
        def part(dx,t,dz,u,v,a,m):
            g.box((cx+dx,y+side*t,z+dz),(u,v,a),m)
        if workshop:
            if i in lit:
                k = 'Room1' if i==1 else 'Room0'
            else:
                k = 'Reeded'
        # Dark recess with cast concrete reveal.
        part(0,.063,0,b+.23,.20,h+.28,'Truss')
        part(0,.173,0,b,.042,h,k)
        for f in (-1,1):
            part((b*.5+.07)*f,.19,0,.14,.42,h+.12,'Sill')
            part(0,.23,(h*.5+.08)*f,b+.31,.50,.16,'Marl')
        if b>=1.6:
            part(-b*.092 if i%2 else .0,.221,0,.068,.074,h,'Truss')
            part(0,.222,h*.19,b,.078,.071,'Zinc')
        top = rng.uniform(.1,.44) if i in lit else rng.choice((.08,.17,.36,.75))
        if workshop and i in lit:
            # Pull the roller down across the upper panes in the night bay.
            top = .53 if i==2 else .39 if i==1 else .25
            part(-.11*b,.256,-h*.34,.14,.145,h*.38,'Battens')
            if i==1:
                part(.13*b,.302,-h*.36,b*.21,.068,h*.31,'Louvre')
        part(0,.25,h*(.5-top*.5),b,.087,h*top,'Louvre' if i%4 else 'Overpaint')
        if i%3==0:
            part(-b*.21,.31,0,b*.065,.125,h,'Zinc')

def sliding_doors(g,w,d,e):
    """Three independently painted steel leaves. One slid short of the jamb."""
    y = -.5*d
    g.box((0,y+1.05,e*.49),(w-.37,.13,e*.98),'Shade')
    g.box((0,y-.22,e-.045),(w+.14,.61,.34),'Battens')
    g.box((0,y-.56,e+.09),(w+.59,.32,.12),'Flashing')
    rng = Random(SEED+128)
    for i in range(N_DOORS):
        x = (i-(N_DOORS-1)*.5)*w/N_DOORS
        if i==0:
            x += 2.06
        dy = y+.115+.247*i
        bay = w/N_DOORS-.16
        k = 'Door%d'%(1+i)
        g.box((x,dy,e*.5),(bay,.21,e-.26),k)
        g.box((x,dy-.11,.313),(bay-.11,.06,.48),'Sill')
        for j in range(4):
            t = x-bay*.5+j*bay/3
            g.box((t,dy-.167,e*.50),(.275,.16,e-.18),'Battens')
            if j!=3:
                g.box((t+bay/6,dy-.132,.88),(bay/3-.24,.08,.27),'Flashing')
        for h in (.14,e*.49,e-.22):
            g.box((x,dy-.182,h),(bay,.135,.193),'Battens')
        for j in range(24):
            t = x-bay*.5+(j+.5)*bay/24
            g.box((t,dy-.135,e*.51),(.062,.079,e-.55),k)
            if (i,j) in ((0,6),(0,7),(1,4),(1,17),(1,18),(2,13)):
                g.box((t-.374,dy-.117,e*.5),(.734,.051,e-.51),'Overpaint')
            # The lower corrugations catch dust kicked up on the hardstanding.
            width = rng.uniform(.13,.69)
            rise = rng.uniform(.23,1.06)
            g.box((t,dy-.129,.34+rise*.5),(width,.049,rise),'DustCoat')
    g.box((-w/2+.31,y+.42,e*.5),(.43,.42,e),'Battens')
    g.box((-w/2+1.19,y+.48,.026),(1.51,1.18,.047),'Flashing')
    # Small inset personnel door with a push rail.
    p = w*.5-4.91
    g.box((p,y+.41,1.22),(1.12,.131,2.44),'Battens')
    g.box((p,y+.339,1.18),(.96,.049,2.26),'Door2')
    g.box((p,y+.28,1.03),(.81,.06,.12),'Flashing')

def hangar_detail(g,w,d,e,H):
    """Weatherboards, ventilation fins and buttresses along the visible side wall."""
    rng = Random(SEED+67)
    s = -w*.5
    for i in range(8):
        t = d*((i+.5)/8-.5)
        # Replaced panels of the main wall, above the splash course.
        if i in (0,2,3,7):
            shade = ('Door1','Marl','Door3')[i%3]
            g.box((s-.037,t,2.61),(.131,d/8-.38,3.18),shade)
        for z in (1.,6.15):
            g.box((s-.091,t,z),(.147,d/8-.36,.089),'Door1')
        for j in range(4):
            u = t-d/16+.72+1.43*j
            h = min(rng.gauss(.75,.38),1.4)
            if h>.32:
                g.box((s-.068,u,e-.13-h*.5),(.128,rng.uniform(.14,.39),h),'Marl')
        # Heat-extraction louvers grouped toward the rear, two partly blocked.
        if i in (1,4,5,7):
            g.box((s-.167,t,6.84),(.18,3.34,.99),'Door2')
            for j in range(4):
                g.box((s-.282,t,6.46+.21*j),(.17,3.15,.086),'Flashing',Matrix.Rotation(.31,3,'Y'))
        if i%3==1:
            g.box((s-.127,t-2.18,2.48),(.38,.41,4.94),'Marl')
            g.box((s-.21,t-2.18,.45),(.53,.68,.91),'Stone')
    # Feed conduit and two small junction boxes.
    g.rod((s-.24,-d*.32,.12),(s-.24,-d*.32,e-.30),.084,'Flashing')
    for j in (0,1):
        g.box((s-.32,-d*.32+.61*j,1.55-.17*j),(.41,.48,.81),'Battens')
    g.rod((s-.285,-d*.44,2.78),(s-.285,-d*.32,2.78),.072,'Pole')
    # Old extraction stacks on the back sheet set the total height.
    for x,t in ((-21.7,11.),(-21.7,15.6),(23.,18.2)):
        cap = H - (.58 if t>13 else 0.) if x<0 else H-1.35
        g.rod((x,t,e+1.01),(x,t,cap-.41),.31,'Flashing')
        if t<13:
            # Larger mushroom cowl and a band around the old flue.
            g.rod((x,t,cap-1.99),(x,t,cap-1.81),.397,'Battens')
            g.rod((x,t,cap-.74),(x,t,cap-.16),.46,'Pole',.408)
            g.rod((x,t,cap-.32),(x,t,cap-.19),.71,'Louvre')
            g.rod((x,t,cap-.19),(x,t,cap-.13),.715,'Flashing',.23)
        else:
            g.rod((x,t,cap-.76),(x,t,cap),.323,'Flashing',.294)
            if x<0:
                # Replacement rain hat, left of the mushroom vent in S2.
                g.rod((x,t,cap-.34),(x,t,cap-.28),.474,'Truss',n=7)
                g.rod((x,t,cap-.24),(x,t,cap),.611,'Zinc',.192,n=9)
                g.rod((x-.11,t-.19,cap-1.19),(x-1.67,t-.21,cap-4.26),.086,'Pole',n=6)
            g.rod((x,t,cap-.47),(x,t,cap-.39),.389,'Pole')
            g.rod((x,t,cap-.10),(x,t,cap),.381,'Flashing')
    # Roof access in the lee, beside the rainwater pipe. Two stiles crook
    # over the lip, lower end above the ground to clear trolleys.
    p = -d*.40
    for f in (-1,1):
        y = p+.358*f
        g.rod((s-.64,y,1.85),(s-.64,y,e+.91),.064,'Pole',n=7)
        g.rod((s-.64,y,e+.91),(s+.22,y,e+.91),.059,'Flashing',n=7)
        g.rod((s+.22,y,e+.91),(s+.22,y,e-.07),.059,'Pole',n=7)
        for j in range(3):
            g.rod((s-.64,y,1.96+2.46*j),(s,y,1.96+2.46*j),.054,'Pole',n=7)
    for i in range(22):
        h=1.90+i*.319
        g.rod((s-.64,p-.34,h),(s-.64,p+.34,h),.04,'Flashing',n=6)
    # A few stowed low trestles in the shelter of the wall.
    for t,len_s in ((-10.69,1.87),(-12.9,1.73),(-13.46,1.76)):
        for x in (s-3.22,s-.98):
            for dt in (-.36,.36):
                g.rod((x,t+dt,0.),(x,t,len_s),.064,'Louvre',n=6)
            g.rod((x,t-.24,.64),(x,t+.24,.64),.05,'Pole',n=6)
        g.box((s-2.1,t,len_s),(2.74,.25,.21),'Oxide')

def hangar(site):
    """Shallow cylindrical vault with five square vents under the arch."""
    x,y,_ = base.HANGAR
    w,d,H = base.HANGAR_SIZE
    g = Batch(site,'Hangar',(x,y,0))
    # The overall height includes the low ventilators on the back slope.
    # Keep the nearer crown clear of the nacelle as the S2 camera rises.
    top = H-1.76
    e = top-4.35
    r = ((w*.5)**2+(top-e)**2)/(2*(top-e))
    def roof(s):
        return top-r+sqrt(r*r-s*s)
    g.box((0,d/2-.27,e*.5-.005),(w,.54,e+.016),'Marl')
    for f in (-1,1):
        g.box((f*(w*.5-.24),0,e*.5-.01),(.48,d,e+.023),'Lime')
        g.box((f*(w*.5+.067),.01,.47),(.15,d,.95),'Sill')
        for a in (e*.51,e-.17):
            g.box((f*w*.5,0,a),(.35,d+.32,.265),'Battens')
        for j in range(9):
            b = d*(j/8-.5)
            g.box((f*w*.5,b,e*.5),(.36,.235,e),'Battens')
            if j%4==0:
                g.rod((f*(w*.5+.29),b,.14),(f*(w*.5+.29),b,e),.13,'Flashing',n=8)
        # Half-round rainwater gutter on the long edge.
        g.rod((f*(w*.5+.246),-d*.5,e-.11),(f*(w*.5+.246),d*.5,e-.11),.168,'Flashing')
    sliding_doors(g,w,d,e)
    hangar_detail(g,w,d,e,H)
    n = 40
    arc = [(s,roof(s)) for s in (w*(.5-i/n) for i in range(n+1))]
    # Sheet cladding above the main lintel.
    g.loft([[(s,t,z-.134) for s,z in arc] for t in (d*.5,-d*.5)],'Lime')
    for sign in (-1,1):
        t = sign*(d*.5+.07)
        for j in range(10):
            s = w*(j/9-.5)
            u = max(.12,roof(s)-e)
            g.box((s,t,e+u*.5-.06),(.293,.255,u+.03),'Battens')
        for j in range(n):
            a,z0 = arc[j]
            b,z1 = arc[j+1]
            g.rod((a,t,z0-.19),(b,t,z1-.19),.154,'Battens',n=8)
    slits(g,0.,-d*.5,e+1.74,w*5/9,1.69,*GLAZING['arch'],infill=.367,workshop=True)
    # Three lengths of sheet were replaced on the rear slope.
    for x0,x1,y0,y1 in ((-26.,-7.,3.,7.2),(-26.,-15.,7.2,9.),(-19.,-4.,-11.,-9.5)):
        for i in range(int(x0),int(x1)):
            g.poly([(s,t,roof(s)+.026) for s,t in ((i,y0),(i+1,y0),(i+1,y1),(i,y1))],
                   'Overpaint')
    # Sheets cross the top beyond the edge trim. Eight transverse seam bands.
    for j in range(n):
        a,z0 = arc[j]
        b,z1 = arc[j+1]
        g.poly(((a,d/2+.43,z0),(b,d/2+.43,z1),(b,-d/2-.43,z1),(a,-d/2-.43,z0)),'Roof')
    for j in range(9):
        y = d*(j/8-.5)
        for i in range(0,n,2):
            a,z0 = arc[i]
            b,z1 = arc[i+2]
            g.rod((a,y,z0-.017),(b,y,z1-.017),.071,'Flashing',n=6)
    # Dull aluminium repairs below the flues and at the end of one seam.
    for y0,y1,first,last in ((-5.3,-3.1,31,36),(-3.,-2.,33,36),(13.1,17.54,31,35)):
        for j in range(first,last):
            a,z0 = arc[j]
            b,z1 = arc[j+1]
            g.poly(((a,y1,z0+.044),(b,y1,z1+.044),(b,y0,z1+.044),(a,y0,z0+.044)),
                   'Flashing')
    weatherboards(g,w,d,e)
    bulkheads(g,YARD,0)
    wall_return(g.build(),YARD,0)

def shed(site):
    x,y,_ = base.SHED
    w,d,h = base.SHED_SIZE
    g = Batch(site,'Tin',(x,y,0))
    z = h-.88
    g.box((0,0,z*.5-.01),(w,d,z+.02),'Door2')
    for f in (-1,1):
        g.box((f*w*.5,0,.375),(.30,d,.762),'Stone')
        for j in range(6):
            g.box((f*w*.5,d*(j/5-.5),z*.5),(.29,.23,z),'Battens')
        tilt = Matrix.Rotation(f*math.atan2(h-z,w/2),3,'Y')
        g.box((w*.25*f,0,(z+h)*.5),(w*.5+1.02,d+1.12,.21),'Flashing',tilt)
    g.loft([[(a,t,c) for a,c in ((w/2,z),(0,h),(-w/2,z))]
            for t in (d/2,-d/2)],'Door2')
    g.box((0,-d*.5-.14,z-.06),(w+.4,.34,.21),'Battens')
    g.box((-6.08,-d*.5-.069,2.57),(10.52,.225,5.12),'Shade')
    g.box((-6.08,-d*.5-.24,2.56),(10.03,.18,4.97),'Battens')
    for j in range(13):
        g.box((-6.08,-d*.5-.328,.25+.365*j),(9.95,.095,.097),'Pole')
    for j in range(10):
        g.box((.6+j*1.42,-d*.5-.053,z*.48),(.067,.144,z*.95),'Door1')
    slits(g,5.26,-d*.5-.08,3.85,10.,1.22,*GLAZING['tin'],infill=.84,workshop=True)
    g.box((6.,-d*.5-.53,4.81),(11.3,1.45,.117),'Door1',Matrix.Rotation(.11,3,'X'))
    for u in (-8.7,-6.9):
        g.rod((u,-2.,z+.02),(u,-2.,h+.34),.3,'Pole')
        g.rod((u,-2.,h+.34),(u,-2.,h+.52),.46,'Flashing',.06,10)
    bulkheads(g,TIN,2)
    wall_return(g.build(),TIN,2)

def terminal(site):
    """Cream wings and a deep porch. The west side is for the reflected views."""
    x,y,_ = base.TERMINAL
    w,d,h = base.TERMINAL_SIZE
    g = Batch(site,'Terminal',(x,y,0))
    face = d/2
    g.box((0,-1.,h*.43-.006),(w,d-2.,h*.86+.01),'Lime')
    g.box((0,-.55,h*.863),(w+.29,d-.53,.31),'Marl')
    # Long strips of receding glazing, with shaded lower entrance walks.
    for c,b,count,lit in ((-38.,35.,*GLAZING['north']),(33.,43.,*GLAZING['south'])):
        t = face-1.87
        slits(g,c,t,5.86,b,2.64,count,lit,1)
        g.box((c,t+.55,4.07),(b+.65,1.89,.43),'Lime')
        g.box((c,t+.23,1.92),(b-.06,.42,3.84),'Sill')
        g.box((c,t+.39,.26),(b,.23,.52),'Truss')
        for j in range(count+1):
            g.box((c+b*(j/count-.5),face-.83,1.94),(.44,.69,3.88),'Marl')
        # Horizontal coping at the top, patched white render at the returns.
        g.box((c,t+.48,7.52),(b+.82,1.61,.76),'Lime')
        for f in (-1,1):
            g.box((c+f*(b/2+.43),t+.51,3.81),(.78,1.53,7.63),'Lime')
    for cx,u,h0 in ((-64.,16.,6.6),(63.7,16.6,6.88),(5.4,12.,7.6),(-22.2,6.4,7.17)):
        g.box((cx,face-1.33,h0*.5-.007),(u,2.66,h0+.016),'Lime')
        g.box((cx,face-.28,.4),(u+.2,.71,.81),'Sill')
        g.box((cx,face-.44,h0),(u+.47,1.12,.42),'Marl')
    # A deep shaded entrance under the projecting lintel.
    c = -9.
    g.box((c,face-1.88,3.58),(18.04,.36,7.16),'Shade')
    for dx in (-7.,-3.5,0.,3.5,7.):
        g.box((c+dx,face-1.43,3.58),(.31,.48,7.14),'Truss')
    g.box((c,face-1.56,3.39),(18.,.67,.52),'Truss')
    g.box((c,face-.75,8.026),(21.9,2.79,1.948),'Lime')
    for f in (-1,1):
        g.box((c+10.05*f,face-.69,3.56),(1.77,2.81,7.135),'Lime')
    g.box((c,face+.25,.11),(21.97,2.38,.224),'Stone')
    g.box((c,face+.44,.217),(21.93,.95,.22),'Marl')
    g.build()

def tower(site):
    x,y,_ = base.TOWER
    w,d,h = base.TOWER_SIZE
    g = Batch(site,'Tower',(x,y,0))
    g.box((0,0,(h-3)*.5),(w*.78,d*.78,h-3),'Lime')
    slits(g,0,d*.39,16.45,4.25,2.34,*GLAZING['tower4'],side=1,infill=.74)
    slits(g,0,d*.39,12.22,2.21,2.25,*GLAZING['tower2'],side=1,infill=.74)
    # Two wrap-around landings below the raked glass and a light alloy sunshade.
    g.box((0,0,h-3.46),(w*.835,d*.835,.55),'Marl')
    g.box((0,0,h-3.14),(w*.906,d*.906,.24),'Lime')
    for i in range(4):
        rot = Matrix.Rotation(pi*i*.5,3,'Z')
        for j in range(5):
            def p(u,z):
                a = (w-.17)*.5+(z-h+0.5)*.31
                return rot@Vector((a*u,a,z))
            a = j*.4-1.
            g.poly((p(a,h-3.055),p(a,h-.5),p(a+.4,h-.5),p(a+.4,h-3.055)),
                   'Fogged' if (i,j) in FOGGED else 'Glass')
            g.rod(p(a,h-3.08),p(a,h-.5),.066,'Zinc')
    g.box((0,0,h-.355),(w+1.28,d+1.28,.29),'Marl')
    g.box((0,0,h-.102),(w+.48,d+.48,.21),'Lime')
    g.box((0,0,h+.18),(3.27,2.87,.43),'Stone')
    for dx,dy,z in ((.26,-.53,8.),(-2.8,-1.74,4.),(2.96,.43,3.36)):
        g.rod((dx,dy,h-.03),(dx,dy,h+z),.112,'Pole',.032)
        g.rod((dx-.47,dy,h+z*.75),(dx+.47,dy,h+z*.75),.044,'Zinc')
    g.build()

def airfoil(g,stations,key):
    """Straight inner wing, swept and upswept outer panels, rounded tips."""
    contour = ((1.,0.),(.7,.40),(.36,.55),(.12,.43),(.028,.24),
               (0.,.03),(.025,-.21),(.14,-.33),(.43,-.36),(.76,-.22))
    sections = []
    for y,x0,x1,z,t,angle in stations:
        sections.append([(x0+u*(x1-x0),y,z+v*t-u*(x1-x0)*angle)
                         for u,v in contour])
    if stations[-1][0]>0:
        sections.reverse()
    g.loft(sections,key,True)

def cockpit(g,prof,sign):
    """Lay the dark windscreen and quarterlights just proud of the rounded nose."""
    def skin(x,a):
        left,right = next((p,q) for p,q in zip(prof,prof[1:]) if p[0]<=x<=q[0])
        u = (x-left[0])/(right[0]-left[0])
        h,w,d = [left[i]*(1-u)+right[i]*u for i in (1,2,3)]
        return (x,(w+.026)*sin(radians(a))*sign,h+(d+.026)*cos(radians(a)))
    for x0,x1,x2,x3,a,b,c,d in ((-9.18,-8.55,-8.25,-8.06,2,53,2,39),
                                 (-8.45,-7.83,-8.,-7.69,57,69,42,52),
                                 (-7.76,-7.14,-7.62,-7.17,69,72,52,55)):
        prev = None
        for i in range(7):
            u = i/6
            lo,hi = x0*(1-u)+x1*u,x2*(1-u)+x3*u
            lower,upper = a*(1-u)+b*u,c*(1-u)+d*u
            row = [skin(lo+v*(hi-lo),lower+v*(upper-lower)) for v in (0,.22,.48,.74,1.)]
            if prev:
                for j in range(4):
                    face = (prev[j],row[j],row[j+1],prev[j+1])
                    g.poly(face[::-1] if sign>0 else face,'Glass')
            prev = row

def fuselage(g,n):
    # Tail-down attitude. Cross-sections in the horizontal apron frame.
    prof = ((-9.90,3.62,.13,.14),(-9.69,3.63,.56,.54),(-9.27,3.55,.82,.608),
            (-8.76,3.59,.99,.723),(-7.97,3.61,1.089,1.26),(-7.35,3.69,1.14,1.283),
            (-5.7,3.43,1.178,1.32),(-.4,2.584,1.199,1.32),
            (1.92,2.235,1.141,1.247),(4.32,1.897,.926,1.03),
            (6.05,1.59,.709,.81),(7.52,1.37,.469,.541),
            (8.72,1.238,.26,.287),(9.78,1.161,.062,.09))
    first_panel = len(g.idx)+1  # skip the forward cap
    g.loft([[(x,y*cos(tau*j/18),h+r*sin(tau*j/18)) for j in range(18)]
            for x,h,y,r in prof],'Hull' if not n else 'Dural',True)
    # Wrapped metal belly, dull under the engines and brighter at the chin.
    for i in range(len(prof)-1):
        metal = g.slots.setdefault('BrightAlloy' if i<5 else 'Dural',len(g.slots))
        for j in range(9,18):
            g.idx[first_panel+i*18+j] = metal
    for side in (-1,1):
        cockpit(g,prof,side)
        for j in range(6):
            x = -4.82+j*1.17
            g.box((x,side*(1.17-.055*max(0,x-1.)),2.87-.16*x),
                  (.54,.052,.45),'Glass',Matrix.Rotation(.16,3,'Y'))
        airfoil(g,[(side*t,x0,x1,h,z,p) for t,x0,x1,h,z,p in (
            (.51,-5.07,.86,2.54,.96,.189),(4.39,-5.07,.92,2.58,.81,.182),
            (12.67,-1.19,1.08,2.74,.294,.142),(13.52,-.76,.99,2.79,.217,.134),
            (14.04,-.33,.68,2.78,.154,.121),(14.42,.14,.31,2.79,.08,.118))],'Dural')
        # Rubber boot over the leading edge, bare return at the tip.
        g.rod((-5.077,side*4.36,2.602),(-1.21,side*12.68,2.745),.109,'Deicer',.061,n=8)
        g.rod((-1.22,side*12.68,2.752),(-.33,side*14.04,2.793),.066,'BrightAlloy',.033,n=8)
        g.rod((-5.078,side*1.08,2.596),(-5.078,side*3.54,2.607),.105,'BrightAlloy',n=8)
        airfoil(g,[(side*t,x0,x1,h,z,p) for t,x0,x1,h,z,p in (
            (.19,5.41,8.7,2.08,.475,.158),(3.91,6.73,8.72,1.878,.267,.151),
            (4.62,7.092,8.53,1.91,.17,.151),(4.97,7.7,8.1,1.81,.077,.141))],'Hull')
    outline = ((4.06,2.71),(5.65,2.94),(6.73,3.96),(7.68,4.94),
               (8.13,5.13),(8.99,5.171),(9.45,4.927),(9.64,4.21),
               (9.991,1.55),(9.51,1.209),(6.39,1.75))
    g.loft([[(x,t,h) for x,h in outline] for t in (-.109,.109)],'Hull')
    for side in (-1,1):
        g.rod((8.77,side*.109,5.153),(9.287,side*.109,1.723),.037,'Truss',n=6)
    g.rod((5.64,0,2.927),(7.67,0,4.934),.123,'Deicer',.113,n=8)
    g.rod((7.65,0,4.93),(8.1,0,5.107),.118,'Deicer',.084,n=8)
    # Split aerial above the canopy, well below the top of the hangar.
    g.rod((-6.18,0,4.77),(-6.29,0,5.57),.054,'Zinc',.03,n=6)
    for f in (-1,1):
        g.rod((-6.28,0,5.55),(-5.7,f*.77,5.82),.029,'Pole',.017,n=5)
    g.rod((7.66,0,.97),(7.96,0,.223),.076,'Zinc')
    g.rod((7.97,-.11,.232),(7.97,.11,.232),.24,'Rubber',n=12)

def nacelle(g,n,side):
    y = 4.18*side
    skin = 'Door2' if n==1 else 'Dural'
    repaired = n==0 and side<0
    cowl = 'RedLead' if repaired else 'Hull'
    # Axis of both engines is pitched up in the parked attitude.
    def origin(x):
        return Vector((x,y,2.971-.155*(x+5.74)))
    def ring(a,b,r,s,k):
        g.rod(origin(a),origin(b),r,k,s,16)
    ring(-5.48,-3.92,.793,.786,skin)
    ring(-3.92,-.42,.786,.189,skin)
    ring(-6.69,-5.52,.878,.908,cowl)
    ring(-6.789,-6.674,.775,.878,'BrightAlloy')
    ring(-6.793,-6.782,.682,.714,'Shade')
    ring(-5.576,-5.30,.912,.863,'Truss')
    ring(-6.93,-6.773,.188,.32,'Black')
    # Blade clocks are independent across the stand.
    hub = origin(-6.936)
    for j in range(N_BLADE):
        a = j*tau/N_BLADE+(.37,.94)[n]+side*(.41 if n else .17)
        d = Vector((.155*cos(a),sin(a),cos(a)))
        q = Vector((0.,cos(a),-sin(a)))
        edges = ((.18,.047),(.61,.136),(1.337,.121),(1.721,.065),(1.74,.03))
        for u,v in zip(edges,edges[1:]):
            g.poly([hub+d*r+q*b for r,b in ((u[0],u[1]),(v[0],v[1]),(v[0],-v[1]),(u[0],-u[1]))],
                   'Marl' if v[0]>1.72 else 'Black')
    ring(-7.102,-6.918,.149,.186,'BrightAlloy')
    ring(-7.224,-7.102,.042,.15,'Hull')
    # Main oleo, rear drag link, quite tall dark foot.
    for k in (-1,1):
        t = y+k*.227
        g.rod((-4.788,t,.527),(-4.21,t,2.46),.079,'Zinc')
        g.rod((-4.788,t,.527),(-2.33,t,2.157),.045,'Truss')
    g.rod((-4.79,y-.197,.549),(-4.79,y+.197,.549),.553,'Rubber',n=16)
    g.rod((-4.79,y-.219,.549),(-4.79,y+.219,.549),.246,'Pole',n=12)
    g.rod((-5.67,y,3.533),(-4.63,y,3.41),.237,'Dural',.12)

def transports(site):
    for n,(x,y,yaw) in enumerate(base.TRANSPORTS):
        g = Batch(site,'Piston%d'%n,(x,y,0.),yaw)
        fuselage(g,n)
        for side in (-1,1):
            nacelle(g,n,side)
        g.build()

def clod(g,p,rx,ry,h,k,rng):
    """Broken crumbs of caliche and blown sand around a root."""
    x,y,z=p
    n = 7
    rings = []
    phase = rng.uniform(0.,tau)
    for u,r in ((-.12,1),(.48,.85),(1.,.33)):
        rings.append([(x+rx*(r*cos(phase+tau*i/n)*rng.uniform(.68,1.18)+u*.15),
                       y+ry*r*sin(phase+tau*i/n)*rng.uniform(.76,1.12),
                       z+h*u*rng.uniform(.7,1.18)) for i in range(n)])
    # No underside under the earth. Keep the broken top cap.
    g.loft(rings,k,caps=False)
    g.face(range(len(g.v)-n,len(g.v)),k)

def blade(g,base_pt,mid,end,width,key):
    at = end.x*29+end.y*79+end.z*38
    q = Vector((sin(at),cos(at),.24*sin(at*.34)))*width
    g.poly((base_pt-q,base_pt+q,mid+q*.6,mid-q*.6),key)
    g.poly((mid-q*.6,mid+q*.6,end),key)

def tuft(g,x,y,r,h,rng,spikes=35,twig=False):
    """Small wind-combed clumps. The upper third is very porous against the sky."""
    core = rng.choice(['Stem','Ochre','Saltbush'])
    clod(g,(x,y,-.004),r*.89,r*.67,h*.24,core,rng)
    for i in range(spikes):
        a = rng.uniform(0,tau)
        b = sqrt(rng.random())
        s,t = cos(a)*r*b,sin(a)*r*b
        kick = rng.uniform(.21,.61)*h
        lift = h*(1.-b*b*.57)*rng.uniform(.59,1.21)
        start = Vector((x+.46*s,y+.48*t,-.008))
        mid = Vector((x+s*.76+kick*.41,y+.80*t,lift*.56))
        end = Vector((x+s+kick,y+t,lift))
        k = rng.choice((core,'Straw','Broom','Ochre','Marl')) if twig else rng.choice((core,'Straw','Straw','Ochre'))
        w = r*rng.uniform(.027,.099)
        blade(g,start,mid,end,w,k)
        if twig and i%3:
            a = rng.uniform(-1.2,1.2)
            tip = mid+(end-mid)*.55+Vector((r*.39*a,rng.uniform(-.27,.27)*r,.046*h))
            blade(g,mid,mid.lerp(tip,.57)+Vector((.026*r,0,.025*h)),tip,w*.68,k)
        if i%4==1:
            # Light-coloured seed tips well above the woody centre.
            a = end.lerp(mid,.33)
            b = end+(end-mid)*.13
            blade(g,a,a.lerp(b,.61),b,w*.86,'Straw')

def wind_at_foot(o,delay):
    """One gust drops seed heads across the glass. The socket stays fixed."""
    o.shape_key_add(name='Rooted')
    o.data.shape_keys.name = o.name+'_Keys'
    for k in (0,1):
        key = o.shape_key_add(name=('Leeward','Recover')[k])
        for v in key.data:
            x,y,z = v.co
            weight = max(0.,min(1.,z/.42))**1.62
            if k==0:
                v.co += Vector((.085,.006,-.074))*weight*(1.+.25*sin(x*9.))
            else:
                v.co += Vector((-.036,.016,.018))*weight*(1.+.46*cos(y*13.))
        for f in range(-7,228,3):
            a = f-delay
            luff = .42*sin(.219*a+.38)+.23*sin(.531*a-.2)+.18*sin(.973*a)
            pulse = sum(math.exp(-((a-u)/w)**2) for u,w in ((27.,5.),(69.,9.),(129.,7.),(174.,11.)))
            key.value = (min(.99,.24+.26*luff+.49*pulse) if k==0
                         else max(.0,.32-.39*luff-.31*pulse))
            key.keyframe_insert(data_path='value',frame=f)
    o.data.shape_keys.animation_data.action.name = o.name+'_Bend'

def weedy_foot(site,x,y,h,bank,i):
    rng = Random(SEED+90+bank*49+i)
    g = Batch(site,'SocketGrass%d_%d'%(bank,i),(x,y,0))
    # Keep a few bent stems across the lens from the west apron.
    # Seed heads bow towards the warmer side of the field. Leave part
    # of the glass exposed even at the top of the gust.
    dx = -.25*(x+7.)/(y+45.)-.077 + radians(LEAN.get((bank,i),(0,0))[0])*(h-.04)
    for j in range(9):
        clod(g,(dx+rng.uniform(-.5,.44),-.22+rng.uniform(-.21,.19),.001),
             rng.uniform(.06,.22),rng.uniform(.04,.13),rng.uniform(.035,.088),'Shingle',rng)
    rise = .211 if (bank,i)==(0,1) else .238
    tuft(g,dx-.08,-.25,.178,h+rise,rng,80,True)
    tuft(g,dx-.36,-.18,.16,h*.89,rng,51,True)
    tuft(g,dx+.215,-.34,.12,h*.63,rng,28)
    if not bank:
        g.v = [(u,v,z*1.04) for u,v,z in g.v]
    obj = g.build()
    wind_at_foot(obj,(x*base.FPS/base.WIND_SPEED+bank*1.7)%53.)

def drape_bay(g,terrain):
    """Put each root on the triangulated fall of the shoulder."""
    x,y,_ = g.pivot
    for i,(u,v,h0) in enumerate(g.v):
        hit = terrain.ray_cast((x+u,y+v,25),(0.,0.,-1))[0]
        if hit is not None:
            g.v[i] = (u,v,h0+hit.z)

def outcrops(site,terrain):
    """The seaward edge exposes short, broken ledges of brown volcanic stone."""
    rng = Random(SEED+170)
    g = Batch(site,'Outcrops')
    for x,y,total,spread,rise in OUTCROPS:
        for j in range(total):
            u,v = rng.gauss(x,spread),rng.gauss(y,2.9)
            r = rng.uniform(.42,1.87)
            h = rise*rng.uniform(.29,.94)
            col = rng.choice(('Shingle','Marl','Sand','Shingle','Marl'))
            clod(g,(u,v,-.046),r*1.58,r*.81,h,col,rng)
            if j%3==1:
                for k in range(4):
                    b = rng.uniform(.21,.77)
                    clod(g,(u+rng.uniform(-4.,3.),v+rng.uniform(-.79,.43),-.014),
                         b,.77*b,h*rng.uniform(.18,.48),'Shingle',rng)
    drape_bay(g,terrain)
    g.build()

def saltbush(g,x,y,r,h,rng,main):
    """Low, wind-pruned woody mounds with a porous fringe of forked sprays.
    Older wood crowds the upwind edge. Flexible new growth trails in its lee.
    """
    def point(a,R,Z):
        return Vector((x+r*R*cos(a)+.34*h*Z,y+r*.77*R*sin(a),h*Z))
    # Short branches start a fraction below grade. Differently lit little
    # fans coalesce in the middle without a solid ball at the centre.
    root = point(0.,0.,-.025)
    n = rng.randint(8,11) if main else rng.randint(4,7)
    young = rng.choice(('Broom','Saltbush','Saltbush','Straw'))
    # A low skirt of dry undergrowth and downturned shoots at the edge
    # of the woody crown. Each grows to a different height.
    if main:
        tuft(g,x,y,r*.89,h*.58,rng,34,True)
        for j in range(rng.randrange(2,6)):
            u = rng.choice((-1,1))*rng.uniform(.66,1.21)
            tuft(g,x+r*u,y+r*rng.uniform(-.47,.31),r*.49,h*rng.uniform(.15,.56),rng,14)
    for j in range(n):
        a = j*2.40+rng.uniform(-.49,.49)
        p = sqrt((j+.3)/n)*1.16
        Z = (.96-.53*p*p)*rng.uniform(.63,1.04)
        elbow = point(a+.23,p*.63,Z*.27)
        knot = point(a,p*.8,Z*.74)
        blade(g, root,elbow,knot,.044*r,'Stem')
        mat = rng.choice(('Stem','Saltbush','Ochre',young))
        # A small twig carries a spray which kinks near the growing tip.
        for i in range(9 if main else 6):
            b = rng.uniform(0.,tau)
            R = rng.uniform(.04,.34)*r
            rise = rng.uniform(.02,.36)*h
            tip = knot+Vector((R*cos(b)+.59*rise,.82*R*sin(b),rise))
            start = elbow.lerp(knot,rng.uniform(.21,.91))
            bend = start.lerp(tip,.58)+Vector((-.066*r,.034*r*sin(b),.09*h))
            key = rng.choice((mat,mat,young,'Ochre','Broom'))
            blade(g,start,bend,tip,rng.uniform(.039,.1)*r,key)
            side = bend.lerp(tip,.52)+Vector((.12*r*sin(b),.14*r*cos(b),rng.uniform(-.1,.16)*h))
            branch = bend.lerp(side,.55)
            blade(g,bend,branch,side,.046*r,key)
            # Scattered sun-bleached seed heads at the edge of the plant.
            if (i+j)%4==0:
                head = tip+Vector((.13*r,.065*r*cos(b),rng.uniform(.04,.18)*h))
                blade(g,tip,tip.lerp(head,.72),head,.023*r,'Straw')

def flex_sprays(o,h,seed):
    """A broad push, and quicker uneven slips in the fine sprays. The two
    patterns are fixed on the mesh. Only their weights vary during the shot.
    """
    o.shape_key_add(name='Still')
    o.data.shape_keys.name = o.name+'_Keys'
    # At 10 m/s the leading edge takes about 2.4 frames to cross a metre.
    travel = base.FPS*o.location.x/base.WIND_SPEED
    for mode in range(2):
        k = o.shape_key_add(name=('Wind','Tips')[mode])
        for vert in k.data:
            x,y,z = vert.co
            a = min(1.2,max(0.,z/h))
            bent = a**(2.3 if mode==0 else 3.1)
            if mode:
                spread = cos(8.*x+9.*y+seed)*.63+.33*sin(x*14.-seed)
                vert.co += Vector((.09*spread,.086*spread,-.041*spread))*h*bent
            else:
                vert.co += Vector((.214,.011,-.138))*h*bent*(.81+.26*cos(4*x+3*y))
        for f in range(-6,225,2):
            u = f-travel
            if mode:
                w = .45+.235*cos(.6*u+seed)+.17*sin(.845*u+.24*seed)+.099*sin(.222*u)
            else:
                push = sum(shoal(u,t,d) for t,d in ((-388.,7.),(-337.,12.),(-285.,7.),
                           (-236.,11.),(-181.,6.),(-129.,14.),(-73.,8.),(-16.,5.),
                           (26.,6.),(67.,10.),(124.,6.),(177.,14.),(214.,7.)))
                w = .28+.48*push+.133*sin(.214*u+seed)+.114*cos(.496*u+.38*seed)
            k.value = max(0.,min(1.,w))
            k.keyframe_insert(data_path='value',frame=f)
    o.data.shape_keys.animation_data.action.name = o.name+'_Gust'

def deflation(g,x,y,r,h,rng):
    """Wind-blown deposits caught at the shrubs, tapering to leeward.
    Leave the ground fully exposed between islands. A low stony edge,
    not a continuous change of surface along the length of the field.
    """
    # The deposit is lowest over undisturbed ground. Bleached patches
    # sit over the lee face. Eroded portions expose the darker material.
    for n in range(3):
        scale = (1.,.64,.28)[n]*rng.uniform(.82,1.35)
        start = x + (.05,2.3,-2.2)[n]*r
        shift = y + (.14,-.52,-.13)[n]*r
        a,b = scale*r*rng.uniform(1.36,1.78),scale*r*rng.uniform(3.42,6.25)
        width = scale*r*rng.uniform(.7,1.33)
        rise = h*scale*rng.uniform(.22,.42)
        k = len(g.v)
        count = (27,16,8)[n]
        for i in range(count+1):
            u = i/count
            t = u**1.24
            s = start + (a+b)*t-a
            top = shift + (sin(u*9+n)*.25+.55*t+rng.uniform(-.1,.1))*width
            crown = max(0.,sin(pi*u))**.57 * (1.-t)**.76
            mound = rise*crown*(.98+.29*cos(u*26-n)+.15*sin(u*44))*rng.uniform(.8,1.3)
            for j,(w,z) in enumerate(((-1.16,0),(-.7,.41),(-.47,.68),(-.14,.93),(.36,.66),(.94,0))):
                d = top+width*max(.04,crown)**.45*(w+rng.uniform(-.075,.075))
                g.v.append((s,d,-.012+mound*z*rng.uniform(.65,1.32)))
                if i and j:
                    index = len(g.v)-1
                    key = ('Shingle','Sand','Marl','Infield','Ochre')[j-1]
                    if rng.random()<.21: key = rng.choice(('Broom','Dust','Cinder'))
                    g.face((index-7,index-1,index,index-6),key,True)
        # A few short scuffed stones just upwind of the exposed roots.
        for j in range(6-n):
            u = start + rng.gauss(-a,.74*r)
            v = shift + rng.gauss(-.47*width,.37*r)
            t = rng.uniform(.07,.39)*r
            clod(g,(u,v,-.007),t,rng.uniform(.46,.87)*t,
                 t*rng.uniform(.24,.61),rng.choice(('Sand','Marl','Shingle','Stone')),rng)

def thickets(site,surface):
    deposits = Batch(site,'Nebkhas')
    remote = Batch(site,'Pumice')
    for i,(s,t,r,h,others) in enumerate(THICKETS):
        g = Batch(site,'Brush%02d'%i,(s,t,0.))
        rng = Random(SEED+241+i)
        saltbush(g,0.,0.,r,h,rng,True)
        deflation(deposits if t<base.RUNWAY_T else remote,s,t,r,h,Random(SEED+352+i))
        for j in range(others):
            u = rng.uniform(.82,1.65)*(j+.72)*r
            if j and rng.random()<.36: u *= -1.
            v = rng.gauss(0.,.561)*r
            a = rng.uniform(.36,.82)
            saltbush(g,u,v,r*a,h*a*rng.uniform(.65,1.12),rng,False)
        if t>base.RUNWAY_T:
            drape_bay(g,surface)
        o = g.build()
        if i<N_FLEXIBLE:
            flex_sprays(o,h,i*3.12+s)
    deposits.build()
    drape_bay(remote,surface)
    remote.build()

def scrub(site,surface):
    """Isolated stands among empty stretches of the low verge."""
    outcrops(site,surface)
    thickets(site,surface)
    for n,(x,y,d,reach,patches,scale) in enumerate(SCRUB):
        rng = Random(SEED+47+n)
        g = Batch(site,'Saltbush%d'%n,(x,y,0))
        # The near verge is cut shorter than the scrub beyond the runway.
        for j in range(patches):
            s,t = rng.uniform(-d,d),rng.uniform(-reach,reach)
            r = rng.uniform(.19,.39)*scale
            h = r*rng.uniform(.68,1.57)
            for i in range(rng.randrange(2,6)):
                a,b = rng.gauss(s,r*2.91),rng.gauss(t,r*1.26)
                fallen = j==0 and i==0 and n<N_FLATTENED
                s1 = .24 if fallen else rng.uniform(.64,1.25)
                first = len(g.v)
                tuft(g,a,b,r*rng.uniform(.58,1.35),h*s1,rng,(50 if n<3 else 33),i%3==0)
                if fallen:
                    # Dried mats lie flat and splay to leeward.
                    for idx in range(first,len(g.v)):
                        u,v,z = g.v[idx]
                        g.v[idx]=(a+(u-a)*2.29+5.72*max(0.,z),v,z)
        if n==len(SCRUB)-1:
            drape_bay(g,surface)
        g.build()

def bank(g,start,end,centre,width,rise,rng,sections):
    """A ragged blister of compacted soil with short, straw-coloured stubble."""
    if end<=start:
        return
    phase = rng.uniform(0.,tau)
    j0 = len(g.v)
    for i in range(sections+1):
        u = i/sections
        s = start+(end-start)*u
        scale = (.67+.14*sin(u*16+phase)+.13*sin(u*55)+.11*rng.random())*sin(u*pi)**.52
        t = centre + width*(.105*cos(19*u+phase)+rng.uniform(-.041,.041))
        h = rise*scale*rng.uniform(.62,1.3)
        w = width*(scale+.068)
        row = ((s,t-w,-.007),(s,t-w*.68,h*.47),(s,t-w*.29,h),(s,t+w*.21,h*.78),
               (s,t+w*.64,h*.24),(s,t+w,-.007))
        g.v.extend(row)
        if i:
            for j in range(5):
                a = j0+(i-1)*6+j
                g.face((a,a+6,a+7,a+1),('Shingle','Ochre','Broom','Infield','Marl')[j],True)
    for i in range(sections):
        a = j0+i*6+2
        x,y,h = g.v[a]
        for j in range(rng.randrange(1,6)):
            s = x+rng.uniform(-.16,.17)
            t = y+rng.uniform(-.21,.19)*width
            z = rng.uniform(.15,1.13)*h
            w = rng.uniform(.014,.048)
            g.poly(((s-w,t,.0),(s+w,t,.0),
                    (s+w*.64+z*.81,t+.022,z+.63*h),(s+z*.59,t+.007,z+.94*h)),
                   rng.choice(('Broom','Straw','Ochre','Stem')))

def verges(site):
    rng = Random(SEED+39)
    g = Batch(site,'Gravel')
    y = base.APRON[3]
    for start,end,t,strip,rise,density in (
        (-11,200,y+2.63,.52,.064,2.5),
        (-20,292,base.BLUE_T[1]+1.21,1.28,.14,1.65),
        (18,475,base.RUNWAY_T-36.,1.7,.26,.79),
        (32,580,base.RUNWAY_T+24.5,1.15,.29,.73)):
        # Uneven fingers of material caught along the pavement edges, not a kerb.
        x = start
        while x<end:
            L = rng.uniform(4.2,27.3)
            # Gaps are flat and wind-scoured. Isolated higher deposits
            # build up from a few metres of stubble around the low spots.
            swell = .86+.37*cos(.121*x+t)+.22*sin(.206*x)
            size = rise*rng.uniform(.44,1.41)*swell
            bank(g,x,x+L,t+rng.uniform(-strip*.3,strip*.8),strip,size,rng,int(7+L*density))
            x += L+rng.uniform(-1.9,10.)
    # Local patch of rough brown gravel either side of the split in the old top coat.
    for pos,sgn,l in PATCHES:
        y = base.TAXI_T+sgn*(base.TAXI_W/2+.16)
        for i in range(42):
            x = pos+rng.uniform(-1.71,l+1.92)
            r = rng.uniform(.021,.16)
            clod(g,(x,y+rng.uniform(-.13,.14),0),r,r*.76,.41*r,
                 rng.choice(('Cinder','Marl','Sand','Shingle')),rng)
    g.build()

def windrows(site):
    """Sand caught by low stubble on the undisturbed land between strips.
    The steeper upwind end is scoured down to gravel in places. Across
    each run the crest wanders and the thinner side breaks up first.
    """
    g = Batch(site,'Windrows')
    rng = Random(SEED+484)
    stems = Random(SEED+485)
    for x,y,rx,ry,count,rise in WINDROWS:
        for j in range(count):
            s = x+rng.uniform(-rx,rx)
            t = y+rng.uniform(-ry,ry)
            length = rng.uniform(2.,12.)
            width = rng.uniform(.52,2.65)
            height = rise*rng.uniform(.37,1.03)
            lean = rng.uniform(-.17,.24)
            phase = rng.uniform(0,tau)
            n = int(8.+1.32*length)
            grit = 'Marl' if sin(phase*9.+j)>.54 else 'Infield'
            for k in range(n+1):
                u = k/n
                a = s+length*u
                b = t+lean*u*length+.24*width*cos(phase+7.*u)
                frac = max(0.,sin(u*pi))**.55*(1.-u)**.32
                z = height*frac*(1.+.35*sin(phase+17.*u)+rng.uniform(-.35,.35))
                w = width*(frac+.14)
                for l,(v,f) in enumerate(((-1,0.),(-.54,.48),(-.08,1.),(.32,.84),(1.,0.))):
                    g.v.append((a,b+w*(v+rng.uniform(-.11,.11)),z*f*rng.uniform(.72,1.22)-.009))
                    if l and k:
                        i = len(g.v)-1
                        g.face((i-6,i-1,i,i-5),grit if l==2 else 'Infield',True)
            # The uprights which trapped this sand are exposed here and
            # there along the leading edge. Leave the thinner runs bare.
            if height>.10:
                for k in range(stems.randint(1,4)):
                    a = s+length*stems.uniform(.07,.31)
                    b = t+lean*(a-s)-width*stems.uniform(.18,.53)
                    for l in range(stems.randint(6,16)):
                        pos = Vector((a+stems.gauss(0,.21),b+stems.gauss(0,.13),-.009))
                        h = height*stems.uniform(.46,1.35)
                        tip = pos + Vector((h*stems.uniform(.32,1.3),stems.uniform(-.06,.06),h))
                        bend = pos.lerp(tip,.54)+Vector((-.031,.003,.037))
                        blade(g,pos,bend,tip,stems.uniform(.015,.055),
                              stems.choice(('Straw','Broom','Ochre','Stem')))
    g.build()

def military_apron(site):
    """Back the far transports with a scuffed hardstanding, empty of moving traffic."""
    g = Batch(site,'Dispersal')
    x,y,_ = base.HANGAR
    v = y-base.HANGAR_SIZE[1]*.5
    g.poly(((x-100,v-38,.001),(x-85,v-57,.001),(x+75,v-57,.001),
            (x+75,v+44,.001),(x-56,v+44,.001),(x-100,v+24,.001)),'Paving')
    for j in range(11):
        g.land(x-83,x+74,v+4-j*6,v+4.051-j*6,.002,'Repair')
    for j in range(26):
        u = x-82.+6*j
        g.land(u,u+.052,v-56,v+4,.003,'Repair')
    for p,q,az in base.TRANSPORTS:
        for dx in (-4.14,4.14):
            vec = Matrix.Rotation(az,3,'Z')@Vector((-4.82,dx,0))
            g.rod((p+vec.x,q+vec.y,.003),(p+vec.x,q+vec.y,.006),.98,'Repair')
    g.build()

def shore_materials(m):
    """Dulled enamel, awning cotton and a handful of small luminous apertures."""
    m['Canvas'] = mat('Cotton', 'DFD6BB',.84)
    m['Clay'] = mat('Vermilion','B65030',.77)
    m['Bleach'] = mat('Bleached','C76338',.86)
    m['Guy'] = mat('Strand','817971',.56,.32)
    m['Moulding'] = mat('Pressing','A9956A',.74,.14)
    m['Obstruction'] = mat('RedCap','7D2017',.23,.04,((1.,.03,.007),1.18))
    m['Keel'] = mat('Mooring','B3AE7B',.44,0.,((1.,.74,.29),1.73))
    m['Guide'] = mat('Honey','D0A559',.72,0.,((.94,.52,.15),.077))
    m['Guide2'] = mat('Eggshell','C9B56F',.65,0.,((1.,.69,.25),.084))
    m['OldGuide'] = mat('Stained','B79749',.83,0.,((.93,.48,.13),.062))
    m['Chaff'] = mat('Oats','E9CE96',.81)
    # Sun-crazed yellow diffusers. Shadows under the retaining strip.
    for key in ('Guide','Guide2','OldGuide'):
        nt=m[key].node_tree
        glass=nt.nodes['Principled BSDF'].inputs
        uv=nt.nodes.new('ShaderNodeTexCoord')
        age=nt.nodes.new('ShaderNodeTexNoise')
        age.inputs['Scale'].default_value=3.75
        age.inputs['Detail'].default_value=1.6
        nt.links.new(uv.outputs['Object'],age.inputs[0])
        wash=nt.nodes.new('ShaderNodeMapRange')
        wash.inputs['From Min'].default_value=.36
        wash.inputs['From Max'].default_value=.71
        gain=glass['Emission Strength'].default_value
        wash.inputs['To Min'].default_value=gain*.58
        wash.inputs['To Max'].default_value=gain*1.05
        nt.links.new(age.outputs[0],wash.inputs[0])
        nt.links.new(wash.outputs[0],glass['Emission Strength'])
    for key in ('Canvas','Clay','Bleach','Chaff','Straw'):
        p = m[key].node_tree.nodes['Principled BSDF'].inputs
        p['Sheen Weight'].default_value = .76
        p['Sheen Tint'].default_value = m[key].diffuse_color
        # Two faces of the same thin, sun-bleached cloth. A little of the
        # eastern sky comes through the upper, tauter folds.
        nt = m[key].node_tree
        thin = nt.nodes.new('ShaderNodeBsdfTranslucent')
        thin.inputs[0].default_value = m[key].diffuse_color
        mix = nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value = .41
        nt.links.new(nt.nodes['Principled BSDF'].outputs[0],mix.inputs[1])
        nt.links.new(thin.outputs[0],mix.inputs[2])
        cloth = mix.outputs[0]
        if key in ('Canvas','Clay','Bleach'):
            # A glimpse of bright sky through both walls of the cotton
            # tube. The weave closes up along the rolled edges.
            tint = nt.nodes.new('ShaderNodeBsdfTransparent')
            tint.inputs[0].default_value = (1.,.97,.81,1.) if key=='Canvas' else (1.,.31,.16,1.)
            normal = nt.nodes.new('ShaderNodeLayerWeight')
            thru = nt.nodes.new('ShaderNodeMapRange')
            thru.inputs['To Min'].default_value = {'Canvas':.264,'Clay':.139,'Bleach':.19}[key]
            thru.inputs['To Max'].default_value = .026
            nt.links.new(normal.outputs['Facing'],thru.inputs[0])
            scatter = nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(thru.outputs[0],scatter.inputs[0])
            nt.links.new(cloth,scatter.inputs[1])
            nt.links.new(tint.outputs[0],scatter.inputs[2])
            cloth = scatter.outputs[0]
        nt.links.new(cloth,nt.nodes['Material Output'].inputs[0])

def ground(site):
    mesh = site[0].objects['FIELD_Bay'].data
    return BVHTree.FromPolygons([v.co for v in mesh.vertices],
                                [p.vertices for p in mesh.polygons])

def wind_indicator(site,surface):
    """The sock across the runway is small against the Atlantic.
    Its swivel is at the post. The gust travels along a filled cloth tube
    to a loose turning hem, with the cuff held at constant diameter.
    """
    x,y = 58.4,362.
    z = surface.ray_cast((x,y,25),(0,0,-1))[0].z
    g = Batch(site,'Swivel',(x,y,z))
    g.box((0,0,.13),(.83,.92,.44),'Stone')
    g.rod((0,0,.25),(0,0,4.81),.116,'Sleeve',.072,n=8)
    g.rod((0,0,4.8),(0,0,6.63),.079,'Pole',.062,n=7)
    for a,b in ((.41,.93),(2.68,3.24),(4.51,4.82)):
        g.rod((0,0,a),(0,0,b),.104 if a>2 else .121,'Clay',n=7)
    g.rod((0,0,6.57),(0,0,6.71),.115,'Truss',n=7)
    g.rod((0,0,6.71),(0,0,6.91),.103,'Obstruction',.082,n=7)
    g.rod((0,0,5.59),(0,0,6.24),.092,'Truss',n=7)
    g.build()
    g = Batch(site,'Sock',(x,y,z+5.91))
    rings, sides = 25,12
    for i in range(rings+1):
        u = i/rings
        for j in range(sides):
            a = tau*j/sides
            g.v.append((u,cos(a),sin(a)))
            if i:
                a1 = (i-1)*sides+j
                b1 = (i-1)*sides+(j+1)%sides
                key = ('Clay','Canvas','Bleach','Canvas','Clay')[(i-1)//5]
                g.face((a1,b1,b1+sides,a1+sides),key,True)
    # Stitched canvas rim held open by a steel hoop.
    for j in range(sides):
        a,b = tau*j/sides,tau*(j+1)/sides
        g.rod((.39,.468*cos(a),.468*sin(a)),(.39,.468*cos(b),.468*sin(b)),.023,'Pole',n=4)
    for j in range(4):
        a = tau*j/4
        g.rod((0,0,.284*sin(a)),(.39,.468*cos(a),.468*sin(a)),.031,'Pole',n=5)
    g.rod((0,0,0),(.392,0,0),.073,'Zinc',.042,n=6)
    cloth = list(g.v[:(rings+1)*sides])
    arm = [Vector(a) for a in g.v[len(cloth):]]
    def pose(f):
        t = (f+5.)/base.FPS
        gust = sum(shoal(f,u,w) for u,w in ((-10,10),(21,8),(71,11),(121,10),(185,13),(229,10)))
        sag = .64-.41*gust+.13*sin(3.74*t)
        yaw = radians(base.HEADING-base.WIND_FROM)+.14*sin(3.11*t)+.069*sin(5.14*t+1.83)
        rot = Matrix.Rotation(yaw,3,'Z')
        pts = []
        for u,c,s in cloth:
            q = t-.376*u
            z = u**1.62*(-sag+.288*sin(12.42*q)+.138*cos(21.72*q))
            v = u**1.39*(.32*sin(7.5*q)+.12*cos(14.51*q))
            r = (.468-.271*u)*(1.+u*(.152*sin(18.*q)+.21*c*s*cos(13.*q+u)))
            h = .39+3.63*u-u*u*(.105*sag+.041*cos(12.42*q))+.049*u*c*sin(20.*q)
            z += .057*s*u*sin(19.61*q-1.44*s)
            pts.append(rot@Vector((h,v+c*r*(1.+.104*u*cos(15.7*q)),z+s*r)))
        return pts+[rot@p for p in arm]
    g.v = pose(-2)
    o = g.build()
    o.shape_key_add(name='Rest')
    keys = o.data.shape_keys
    keys.name = o.name+'_Cloth'
    keys.use_relative = False
    for f in range(-2,221,2):
        if f==-2:
            k = keys.key_blocks[0]
        else:
            k = o.shape_key_add(name='Gust%03d'%f)
            for v,p in zip(k.data,pose(f)):
                v.co = p
        k.interpolation = 'KEY_CATMULL_ROM'
    keys.eval_time = 0.
    keys.keyframe_insert(data_path='eval_time',frame=-2)
    keys.eval_time = k.frame
    keys.keyframe_insert(data_path='eval_time',frame=220)
    ac = keys.animation_data.action
    ac.name = o.name+'_Stream'
    for fc in ac.fcurves:
        for pt in fc.keyframe_points: pt.interpolation='LINEAR'

def direction_board(site,idx,x,y,yaw,lens,direction):
    """Short two-footed cases, warm paint behind dusty ribbed glazing.
    Only the broad arrow and a route letter can read from the apron.
    """
    g = Batch(site,'Direction%d'%idx,(x,y,0),radians(yaw))
    for f in (-1,1):
        g.box((.59*f,0,.04),(.32,.36,.106),'Stone')
        g.rod((.59*f,0,.062),(.59*f,0,.272),.055,'Pole',n=5)
    g.box((0,0,.52),(1.85,.254,.619),'Throat')
    g.box((0,-.131,.532),(1.73,.026,.49),lens)
    g.box((0,-.026,.837),(1.89,.324,.043),'Moulding')
    # Recessed black enamel strokes. The face points towards traffic.
    def ink(x,z,w,h,ang=0.):
        g.box((x,-.149,z),(w,.018,h),'Black',Matrix.Rotation(ang,3,'Y'))
    ink(.316*direction,.535,.648,.075)
    for a in (-1,1):
        ink(.538*direction,.535+.088*a,.283,.078,a*direction*.73)
    if idx in (1,3):
        ink(-.452*direction,.539,.081,.387)
        ink(-.452*direction,.692,.354,.081)
    else:
        ink(-.456*direction,.486,.204,.058)
        for a in (-1,1):
            ink(-.456*direction+a*.081,.541,.082,.414,a*-.36)
    # Shorter plinth at the infield bend. The old eastern casing has
    # settled at one end. Both feet remain at grade.
    slope = (.031,-.009,-.046,.022)[idx]
    for j,(a,b,h) in enumerate(g.v):
        if h>.2:
            g.v[j]=(a,b,h+(.019,-.061,.05,.01)[idx]-slope*a)
    g.build()

def boards(site):
    for i,args in enumerate(((19.54,108.7,-72.,'OldGuide',-1),
                             (81.84,107.3,-83.,'Guide',1),
                             (134.1,73.5,-87.,'Guide2',-1),
                             (225.7,110.4,-82.,'OldGuide',1))):
        direction_board(site,i,*args)
    for i,(s,t,a) in enumerate(((98.6,218.,-1.42),(366.4,219.,-1.51))):
        g = Batch(site,'RunwayBoard%d'%i,(s,t,0),a)
        g.box((0,0,.652),(1.27,.14,1.013),'Shade')
        for f in (-1,1):
            g.box((.387*f,0,.106),(.092,.075,.23),'Zinc')
        g.box((-.112,-.081,.649),(.159,.04,.734),'Sleeve')
        if i==0:
            g.box((.15,-.081,.649),(.154,.04,.734),'Sleeve')
        g.build()

def wire(site,surface):
    """Compressed perimeter between the dispersal and the back of the strip.
    A double gate by the relay box. Top wire sags between stayed ends.
    """
    rng = Random(SEED+230)
    g = Batch(site,'Wire')
    def height(x,y):
        return surface.ray_cast((x,y,25),(0,0,-1))[0].z
    def line(a,b,dip):
        mid = a.lerp(b,.50)-Vector((0,0,dip))
        for u,v in ((a,mid),(mid,b)):
            # A strand is sub-pixel at this distance. Two adjacent barbs
            # together have the projected thickness of this ribbon.
            q = Vector((0,0,.021))
            g.poly((u-q,v-q,v+q,u+q),'Guy')
    for side,(begin,end,n) in enumerate(((434.,513.,21),(522.,634.,29))):
        old = None
        for j in range(n+1):
            u = j/n
            x = begin+(end-begin)*u + (0 if j in (0,n) else rng.uniform(-.234,.234))
            y = 359.3+4.2*sin(x*.047)+.037*(x-487.)
            z = height(x,y)
            a = Vector((x,y,z-.123))
            lean = rng.uniform(-.102,.103)
            if (side,j) in ((0,2),(1,1),(1,24)): lean+=.395
            b = a+Vector((lean,.12*lean,2.22+rng.uniform(-.081,.076)))
            endpost = j in (0,n)
            g.rod(a,b,.099 if endpost else .059,'Truss' if j%4 else 'Zinc',n=4)
            if endpost:
                xx = x+(-1 if j else 1)*2.28
                g.rod((xx,y,height(xx,y)-.06),b-Vector((0,0,.27)),.053,'Truss',n=4)
            if old is not None:
                for dz in (.05,.73):
                    v = Vector((0,0,dz))
                    line(old-v,b-v,rng.uniform(.037,.122) if j!=17 else .52)
            old=b
    g.build()
    # Concrete pad under a low corrugated relay kiosk. The narrow side
    # wall faces the service gate. The roof has a single pitch.
    x,y=524.1,370.9
    g=Batch(site,'Relay',(x,y,height(x,y)),radians(-17))
    g.box((0,0,.031),(5.96,3.88,.46),'Stone')
    g.box((0,0,1.63),(5.42,3.42,2.82),'Lime')
    g.box((0,0,.64),(5.49,3.49,.836),'DustCoat')
    g.box((0,0,3.15),(6.06,3.97,.278),'Flashing',Matrix.Rotation(.063,3,'X'))
    g.box((.81,-1.81,1.38),(1.53,.206,2.26),'Truss')
    g.box((.81,-1.94,1.41),(1.31,.12,2.11),'Louvre')
    g.box((-1.1,-1.76,2.24),(1.23,.24,.66),'Shade')
    for j in range(3):
        g.box((-1.1,-1.92,2.01+j*.217),(1.32,.21,.091),'Zinc')
    g.box((-2.77,.36,1.36),(.21,1.02,1.49),'Pole')
    for x in (-2.33,2.27):
        g.rod((x,-1.84,.64),(x,-1.84,2.98),.088,'Guy',n=5)
    g.rod((-1.81,.75,3.16),(-1.81,.75,3.73),.19,'Pole',n=6)
    g.rod((-1.81,.75,3.67),(-1.81,.75,3.87),.354,'Zinc',.12,n=6)
    g.build()
    g=Batch(site,'Gatebank')
    for x,y in ((511.2,357.),(527.,369.),(550.7,359.)):
        for i in range(7):
            u=x+rng.gauss(0.,1.71)
            v=y+rng.uniform(-1.35,1.07)
            r=rng.uniform(.24,1.31)
            clod(g,(u,v,-.05),r,r*.78,rng.uniform(.22,.7),
                 rng.choice(('Dust','Shingle','Stone','Marl')),rng)
    drape_bay(g,surface)
    g.build()

def shoal_marks(site):
    # The crest of each lantern is at most a pixel at this distance.
    # Use the same depression below tangent as the sea mesh.
    for i,(x,y) in enumerate(((711.,5478.), (1720.,6592.))):
        z=base.SEA_H-(x*x+y*y)/(2*shared.EARTH_RADIUS)
        g=Batch(site,'Float%d'%i,(x,y,z))
        g.rod((0,0,-1.2),(0,0,.72),1.48,'Truss',1.09,7)
        g.rod((0,0,.71),(0,0,3.56),.83,'Sleeve',.41,7)
        g.rod((0,0,3.55),(0,0,4.55-.26*i),.56,'Keel',.39,7)
        g.build()

def oats(site):
    """Separate clumps, with the tallest seed all growing from one side.
    Tips bend across the wind, and thin out towards the graded strip.
    """
    for i,(x,y,count,r,h) in enumerate((
            (8.92,66.6,7,.54,.39),(15.77,73.22,4,.41,.25),
            (39.38,70.6,6,.49,.41),(64.51,71.2,4,.34,.26),
            (103.67,67.81,7,.56,.36),(135.92,74.23,5,.48,.32),
            (164.71,67.16,9,.66,.47),(198.16,69.4,5,.54,.39))):
        rng = Random(SEED+628+i)
        g=Batch(site,'Seed%02d'%i,(x,y,0))
        for j in range(count):
            xx = rng.gauss(0,1.)*r*1.65
            yy = rng.gauss(0,.51)*r
            height = rng.uniform(.43,1.18)*h
            for k in range(13):
                lean = rng.uniform(.17,.97)
                a = rng.random()*tau
                size = height*rng.uniform(.48,1.18)
                near = Vector((xx+cos(a)*r*.172,yy+sin(a)*r*.136,-.012))
                mid = near+Vector((.28*size*lean,.077*sin(a),.62*size))
                end = near+Vector((size*lean+.08*cos(a),.13*sin(a),size))
                seed = rng.choice(('Broom','Saltbush','Straw','Straw','Chaff'))
                blade(g,near,mid,end,rng.uniform(.013,.044),seed)
                if k%4==1:
                    tip=end+(end-mid)*.28
                    blade(g,end.lerp(mid,.21),end,tip,.023,'Chaff')
        o=g.build()
        flex_sprays(o,h,i*.73+64.)

def sea_scrub(site,surface):
    # Low, tightly pruned bushes on the windward edge of the bluffs.
    # Keep the bay mouth clear. Only the tallest sprays break the skyline.
    rng=Random(SEED+914)
    g=Batch(site,'Crest')
    for x,y,r,h in ((123.,409.,1.57,1.38),(218.5,403.,1.76,1.26),
                    (680.,539.,1.98,1.31),(848.,541.,2.21,1.54),(978.,539.,2.45,2.17)):
        saltbush(g,x,y,r,h,rng,False)
        for j in range(5):
            t = rng.uniform(-.65,4.8) if j else 0.
            factor = 1. if not j else rng.uniform(.28,.68)
            clod(g,(x+r*t,y+r*rng.uniform(-.31,.41),-.047),r*factor,
                   r*factor*.75,h*factor*.64,rng.choice(('Saltbush','Broom','Shingle')),rng)
    drape_bay(g,surface)
    g.build()

def seaward(site):
    surface = ground(site)
    scrub(site,surface)
    sea_scrub(site,surface)
    shoal_marks(site)
    oats(site)
    wind_indicator(site,surface)
    boards(site)
    wire(site,surface)


# Local wall fittings and the corresponding reflected colour on the sheet.
# These are the only breaks in the long, cool hangar wall.
YARD = ((-31.64,21.01,6.44),(-31.67,-14.52,5.13))
TIN = ((-.93,-16.86,4.97),)
BULBS = (((1.,.47,.16),1.58),((1.,.74,.53),.82),((1.,.57,.22),1.13))

def works_materials(m):
    for i,light in enumerate(BULBS):
        m['Bulkhead%d'%i] = mat('WindowDock%d'%i,'EAC98F',.32,.03,light)
    m['Sliver'] = mat('DoorGlass','AF8B61',.5,.12,((1.,.52,.19),.175))
    m['Ferric'] = mat('Ferric','7D5036',.84)
    m['GreySheet'] = mat('GreySheet','B7AE9F',.58,.27)
    m['Tote'] = mat('Tote','A8916A',.76)
    m['RedLead'] = mat('Primer','874A37',.7,.16)
    for key in ('Dural','Hull','BrightAlloy'):
        p=m[key].node_tree.nodes['Principled BSDF'].inputs
        p['Coat Weight'].default_value=.37
        p['Coat Roughness'].default_value=.213
    for i,key in enumerate(('Door1','Door2','Door3','Lime','Roof')):
        p=m[key].node_tree.nodes['Principled BSDF'].inputs
        p['Sheen Weight'].default_value=(.94,.27,.58,.86,.58)[i]
        p['Sheen Roughness'].default_value=(.39,.53,.48,.47,.43)[i]
        p['Sheen Tint'].default_value=shared._linear(('#EBDFC6','#A8ACB1','#EDA774','#E9DCC6','#D8DFFA')[i])
        p['Coat Roughness'].default_value=(.29,.51,.35,.35,.192)[i]
        p['Coat Weight'].default_value=(.33,.17,.24,.24,.6)[i]

def bulkheads(g,fittings,offset):
    """Enamel hoods. Only the small frosted underside is luminous."""
    for j,(x,y,z) in enumerate(fittings):
        i = offset+j
        rot = Matrix.Rotation(-pi/2 if i<2 else 0.,3,'Z')
        at = lambda u,v,t: Vector((x,y,z))+rot@Vector((u,v,t))
        g.box(at(0,.36,.146),(.152,.84,.097),'Pole',rot)
        g.box(at(0,.52,-.06),(.303,.19,.61),'Oxide',rot)
        d = (.36,.49,.34)[i]
        g.rod(at(0,0,.057),at(0,0,.28),d,'GreySheet',.127,8)
        g.rod(at(0,0,-.214),at(0,0,.059),d*.62,'Bulkhead%d'%i,d*.81,9)
        g.rod(at(0,0,-.233),at(0,0,-.204),d*.58,'Truss',n=7)

def wall_return(obj,fittings,offset):
    """Approximate the diffuse return of the hood on the sheets beside it.
    Inverse square with a broad skirt below the fixture. No sampled source.
    The coordinates follow the wall, in metres, in its local space.
    """
    receivers=('Door2','Battens') if offset else ('Lime','Door1','GreySheet','Door2')
    for slot in obj.material_slots:
        orig = slot.material
        if orig.name[6:] not in receivers:
            continue
        m = orig.copy()
        m.name = 'FIELD_EMIT_Cladding%d_%s'%(offset,orig.name[6:])
        m.cycles.emission_sampling = 'NONE'
        slot.material=m
        nt=m.node_tree
        new,link=nt.nodes.new,nt.links.new
        co=new('ShaderNodeTexCoord').outputs['Object']
        result=None
        for j,p in enumerate(fittings):
            i=offset+j
            point=new('ShaderNodeVectorMath')
            point.operation='SUBTRACT'
            link(co,point.inputs[0])
            point.inputs[1].default_value=p
            depth=new('ShaderNodeSeparateXYZ')
            link(point.outputs[0],depth.inputs[0])
            flag=new('ShaderNodeMapRange')
            flag.interpolation_type='SMOOTHSTEP'
            flag.inputs['From Min'].default_value=.08
            flag.inputs['From Max'].default_value=-1.51
            link(depth.outputs[2],flag.inputs[0])
            d2=new('ShaderNodeVectorMath')
            d2.operation='DOT_PRODUCT'
            link(point.outputs[0],d2.inputs[0])
            link(point.outputs[0],d2.inputs[1])
            bias=new('ShaderNodeMath')
            bias.operation='ADD'
            link(d2.outputs['Value'],bias.inputs[0])
            bias.inputs[1].default_value=.69
            w=new('ShaderNodeMath')
            w.operation='DIVIDE'
            link(flag.outputs[0],w.inputs[0])
            link(bias.outputs[0],w.inputs[1])
            tint=new('ShaderNodeMixRGB')
            tint.blend_type='ADD'
            link(w.outputs[0],tint.inputs[0])
            if result is None:
                tint.inputs[1].default_value=(0.,0.,0.,1.)
            else: link(result,tint.inputs[1])
            k=(.46,.17,.186)[i]
            tint.inputs[2].default_value=(*(k*u for u in BULBS[i][0]),1.)
            result=tint.outputs[0]
        socket=nt.nodes['Principled BSDF'].inputs
        link(result,socket['Emission Color'])
        socket['Emission Strength'].default_value=1.

def weatherboards(g,w,d,e):
    """Ribs, overlap shadows, and loose scale running from iron straps."""
    rng=Random(SEED+706)
    # The warm inner reveal is just visible around the partly shut leaf.
    g.box((-w/2+1.74,-d/2+.625,2.06),(.32,.083,4.12),'Sliver')
    # Three pairs of deep seamed edges on the hanging leaves.
    for i in range(3):
        s = (i-1)*w/3 + (2.06 if i==0 else 0.)
        t = -d/2+.115+.247*i
        for sign in (-1,1):
            x=s+sign*w/18
            g.box((x,t-.263,e*.5),(.32,.119,e-.53),'Truss')
            g.box((x-.132,t-.322,e*.5),(.118,.093,e-.81),'Flashing')
            g.box((x,t-.287,.61),(.43,.11,1.13),'Oxide')
        for j in range(11):
            x=s+rng.uniform(-9.65,9.65)
            u=rng.uniform(.056,.31)
            z=rng.uniform(.44,2.01)
            y=t-.19
            g.poly(((x,y,.18),(x+u,y,.19),(x+u*.62,y,z),(x+u*.17,y,z*.84)),
                   'Ferric' if j%3 else 'DustCoat')
    # Sheet overlaps on the long elevation, including a dark replacement.
    for j in (0,1,3,4,6,7):
        t=d*((j+.5)/8-.5)
        if j in (1,6):
            g.box((-w*.5-.122,t,3.38),(.108,5.47,4.63),'GreySheet' if j==6 else 'Door2')
        g.box((-w*.5-.111,t-2.72,e*.49),(.204,.28,e-.37),'Truss')
        for i in range(4):
            y=t+rng.uniform(-2.6,2.64)
            h=rng.uniform(.5,1.93)
            x=-w*.5-.201
            u=rng.uniform(.121,.45)
            g.poly(((x,y,.12),(x,y-.06,h),(x,y+u*.72,h*.91),(x,y+u,.11)),
                   'DustCoat' if i%2 else 'Ferric')
    g.rod((-21.7,11.,13.85),(-21.7,11.,14.),.18,'Obstruction',.136,n=7)

def apron_kit(site):
    """Tug out of use and two carts pulled up clear of the parked twins."""
    g=Batch(site,'Tractor',(332.5,421.,.001),radians(9.6))
    g.box((0.,0.,.581),(3.44,1.73,.49),'Moulding')
    g.box((-.91,0.,.974),(1.55,1.61,.39),'Lime')
    g.box((.45,0.,.956),(1.06,1.59,.64),'Overpaint')
    g.box((.48,0.,1.59),(1.03,1.42,.64),'Glass')
    g.box((.46,0.,1.97),(1.38,1.69,.138),'GreySheet')
    g.box((-.31,0,.31),(3.21,1.45,.19),'Shade')
    g.box((-1.73,0.,.57),(.176,1.86,.42),'Oxide')
    g.box((1.38,0.,.99),(.68,1.73,.53),'Truss')
    for f in (-1,1):
        for k in (-1,1):
            g.rod((k*1.06,f*.661,.41),(k*1.06,f*.987,.41),.414,'Rubber',n=9)
            g.rod((k*1.06,f*.98,.41),(k*1.06,f*1.01,.41),.206,'Zinc',n=6)
            g.box((.48+.51*k,.72*f,1.597),(.104,.074,.79),'Lime')
    g.build()
    for i,(x,y,a) in enumerate(((337.2,420.7,-8.),(341.37,419.36,-17.9))):
        g=Batch(site,'Barrow%d'%i,(x,y,.001),radians(a))
        g.box((0,0,.56),(2.62,1.45,.225),'Pole')
        for f in (-1,1):
            for k in (-1,1):
                g.rod((.92*k,.46*f,.26),(.92*k,.736*f,.26),.263,'Rubber',n=7)
            g.box((1.22*f,0,.95),(.16,1.42,.82),'GreySheet')
        g.rod((-1.15,0,.45),(-2.48,0,.1),.072,'Truss',n=5)
        if i:
            g.box((-.476,0,1.049),(1.23,1.31,.823),'Tote')
            g.box((.591,.061,.921),(.88,1.17,.55),'Dural')
            g.box((-.66,.064,1.61),(.86,1.06,.319),'Canvas')
        g.build()
    # Weathered drums and a rolling set of steps parked out of the wind.
    g=Batch(site,'Stowage',(432.7,426.,.001),radians(18.3))
    for i,(x,y) in enumerate(((0.,0.),(-1.25,.3),(-1.64,-.561),(2.22,-.13))):
        g.rod((x,y,0),(x,y,.99),.338,('Oxide','RedLead','Moulding','Pole')[i],n=7)
        g.rod((x,y,.721),(x,y,.809),.351,'Sill',n=7)
    g.build()
    g=Batch(site,'FlightSteps',(437.,422.,.001),radians(-8))
    for f in (-1,1):
        g.rod((-1.15,.71*f,.148),(1.14,.71*f,2.28),.132,'Moulding',n=5)
        g.rod((1.32,.71*f,.19),(1.32,.71*f,2.29),.097,'Pole',n=5)
        g.rod((-.9,.68*f,.969),(1.29,.68*f,3.16),.05,'Pole',n=5)
        g.rod((1.29,.68*f,3.16),(1.29,.71*f,2.22),.048,'Pole',n=5)
        g.rod((-.9,.68*f,.969),(-.9,.71*f,.37),.055,'Pole',n=5)
        for x in (-1.06,1.24):
            g.rod((x,f*.58,.197),(x,f*.81,.197),.198,'Shade',n=6)
    for j in range(8):
        g.box((-1.063+j*.31,0,.25+.284*j),(.42,1.41,.104),'Zinc')
    g.box((1.173,0,2.25),(.72,1.56,.159),'Lime')
    g.build()


def build():
    coll,root = base.package('FIELD')
    site = coll,root,materials()
    for part in (shore,sea,ridges,taxi,exits,runway,thresholds,lamps,service,
                 hangar,shed,terminal,tower,transports,military_apron,seaward,verges,windrows,apron_kit):
        part(site)
