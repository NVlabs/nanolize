"""001, the paired control forks. All shop dimensions in mm about each yoke
datum. +x is aft. The switch chest rises with its branch. The free grips are
separate, bowed mouldings. See facts_panel_1973, right side and altimeter still.
The fork shares a neck and crown. Each free end has a separate handgrip,
a turned ferrule and a rubber plug. Use grip_frame() for sweep, CASE_SECTION
for the casting, and SWITCH_CENTRES for the small actuators. PRINTS only
switches the CC0 opacity map on and off. In cruise the steering stays
fixed. The short auxiliary flex under the port pilot's elbow can settle.
"""
import math
import random
from functools import lru_cache
from math import pi, tau, cos, sin, exp
import bpy
from mathutils import Vector, Matrix, geometry
import base
import shared
import craft
import assets

PREFIX = 'COLUMN_'
SEED = 3761973
STATIONS = ((-1, 'Port'), (1, 'Starboard'))
BRANCHES = ((-1, 'Left'), (1, 'Right'))
SWITCH_CENTRES = (-21., 20.)
PLATE_SCREWS = ((-11.3,36.3),(11.3,36.3),(0.,-38.5))
FLANGE_SCREWS = (pi/4, 3*pi/4, 5*pi/4, 7*pi/4)
TEETH = 36
# Two halves of a compression mould meet just forward of the thumb.
# Concentrate samples along the narrow line of flash on either side.
LAND = 3*tau/64
GRIP_ANGLES = tuple(sorted([j*tau/64 for j in range(64)] +
                    [a+eps for a in (LAND, LAND+pi) for eps in (-.051,-.024,.024,.051)]))
GRIP_DIRECTIONS = tuple((cos(a),sin(a)) for a in GRIP_ANGLES)
GRIP_SIDES, GRIP_STEPS = len(GRIP_ANGLES), 84
CASE_STEPS = 7
RIM_SIDES = 96
PLATE_SCREW_R = 2.66
CASE_RISE, CASE_TOE = .274, .199
HEEL_AFT = 17.5  # from YOKE_X, mm. Tightest sightline to the tip is S1 f1.
# Each score is given as axial fraction, start and span in radians, skew and half-width.
RING_WEAR = ((.651,.32,1.01,.087,.386),(.625,.74,.61,.009,.213),(.672,.21,.57,.009,.175))
DENTS = ((.715,.73),(.77,1.01))
SCORES_PER_SHAFT = 7
LOOM_STEPS, TAPE_STEPS = 48, 240
PRINTS = True
FORK_SIDES = 24
CASE_SECTION = [(-24,23,73,10),(-23,32,82,12),(-20,39,90,13),
                     (-16,43,94,13),(-10,45,96,12),(8,45,96,11),
                     (17,44.6,95.5,10),(21.3,43,94,9),(23.4,40,92,8),
                     (23.9,37,89,7)]
WHEEL_Z = -137.
RAD = base.YOKE_R * 1000
FLOOR = (base.FLOOR-base.YOKE_Z)*1000
FOOT_X = -165.
LOOM_R = shared.FLIGHT_LOOM_D*500
EX, EY, EZ = (Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))


def enamel(name, rgb, roughness, metal=0., coat=0., variation=0.):
    m = bpy.data.materials.new(PREFIX + name)
    m.diffuse_color = shared._linear('#'+rgb)
    p = craft.principled(m)
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Roughness'].default_value = roughness
    p.inputs['Metallic'].default_value = metal
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = .216
    if variation:
        craft.vary(m, value=variation, rough=variation*.74, scale=32., seed=6.2)
    return m


def phenolic():
    """The window light on the grip changes width across the palm and heel.
    Pressure is a smooth float field on the actual moulding."""
    m = enamel('Palm buffed black', '3B3533', .325, coat=.12)
    p = craft.principled(m)
    p.inputs['IOR'].default_value=1.54
    p.inputs['Specular IOR Level'].default_value=.395
    p.inputs['Anisotropic'].default_value=.41
    p.inputs['Coat IOR'].default_value=1.50
    p.inputs['Diffuse Roughness'].default_value=.18
    t = m.node_tree
    w = t.nodes.new('ShaderNodeAttribute')
    w.attribute_name = PREFIX+'buff'
    w.location = (-1060,590)
    # A slightly mottled polish over the pebble of the mould.
    nc = craft._noise(t, 91., detail=2.6, seed=1.7).outputs['Fac']
    fine = craft._noise(t, 678., detail=2.4, seed=.9).outputs['Fac']
    patch = craft._math(t, 'MULTIPLY', w.outputs['Fac'], -.273)
    r = craft._math(t, 'ADD', .482, patch)
    for source, scale in ((nc,.49),(fine,.23)):
        delta = craft._math(t,'SUBTRACT',source,.5)
        r = craft._math(t, 'ADD', r, craft._math(t,'MULTIPLY',delta,scale))
    if PRINTS:
        marks = t.nodes.new('ShaderNodeTexImage')
        marks.location = (-1110,140)
        marks.image = bpy.data.images.load(assets.path('acg_fingerprints009','opacity'),check_existing=False)
        marks.image.name = PREFIX+'Finger contact'
        marks.image.colorspace_settings.name = 'Non-Color'
        marks.image.pack()
        # Clouding is strongest on the buffed faces. The colour stays black.
        smear = craft._math(t,'MULTIPLY',marks.outputs['Color'], craft._math(t,'MAXIMUM',w.outputs['Fac'],0.))
        r = craft._math(t,'ADD',r,craft._math(t,'MULTIPLY',smear,.56))
    r = craft._math(t,'MAXIMUM',.16,r,True)
    t.links.new(r,p.inputs['Roughness'])
    # Let the skin of the phenolic resin share part of the wear on the body.
    t.links.new(craft._math(t,'ADD',.036,craft._math(t,'MULTIPLY',r,.71)),p.inputs['Coat Roughness'])
    t.links.new(craft._math(t,'ADD',.095,craft._math(t,'MULTIPLY',w.outputs['Fac'],.185),True),
                p.inputs['Coat Weight'])
    tangent = t.nodes.new('ShaderNodeTangent')
    tangent.direction_type='UV_MAP'
    tangent.uv_map=PREFIX+'Wrap'
    t.links.new(tangent.outputs[0],p.inputs['Tangent'])
    tint = craft._mix_color(t, w.outputs['Fac'], tuple(m.diffuse_color), shared._linear('#2A2726'))
    # A little pale filler shows where flash was pared off the moulding
    # and the lands between the fingers have been rubbed through.
    flash = t.nodes.new('ShaderNodeAttribute')
    flash.attribute_name = PREFIX+'parting'
    tint = craft._mix_color(t, flash.outputs['Fac'], tint, shared._linear('#6D655C'))
    t.links.new(tint, p.inputs['Base Color'])
    bump = t.nodes.new('ShaderNodeBump')
    # Fine, moulded pebble is rubbed off on the palm bed and the web of
    # the thumb. It breaks up the sky in the rougher, protected hollows.
    bump.inputs['Distance'].default_value = .00030
    t.links.new(craft._math(t,'ADD',.52,craft._math(t,'MULTIPLY',w.outputs['Fac'],-.43),True),
                bump.inputs['Strength'])
    t.links.new(fine,bump.inputs['Height'])
    t.links.new(bump.outputs[0],p.inputs['Normal'])
    t.links.new(bump.outputs[0],p.inputs['Coat Normal'])
    return m


def guard_paint():
    """Variable exposure of the dull substrate at the edge of the casting."""
    m = enamel('Burnished guard','222327',.36,.11,.035)
    p = craft.principled(m)
    p.inputs['Specular IOR Level'].default_value = .32
    t = m.node_tree
    attr = t.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = PREFIX+'buff'
    grain = craft._noise(t,483.,detail=2.5,seed=2.73).outputs['Fac']
    n = craft._math(t,'SUBTRACT',grain,.5)
    var = craft._math(t,'ADD',attr.outputs['Fac'],craft._math(t,'MULTIPLY',n,.76))
    mask = craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',var,.47),3.05,True)
    col = craft._mix_color(t,mask,tuple(m.diffuse_color),shared._linear('#A99E89'))
    t.links.new(col,p.inputs['Base Color'])
    t.links.new(craft._math(t,'ADD',.11,craft._math(t,'MULTIPLY',mask,.48)),p.inputs['Metallic'])
    r = craft._math(t,'ADD',.39,craft._math(t,'MULTIPLY',n,.24))
    t.links.new(craft._math(t,'SUBTRACT',r,craft._math(t,'MULTIPLY',mask,.087)),p.inputs['Roughness'])
    return m


def ferrule():
    """Blackened nickel, with the finish rubbed through on the hand side."""
    m = enamel('Blackened nickel','3E3937',.405,.67)
    p = craft.principled(m)
    t = m.node_tree
    wear = t.nodes.new('ShaderNodeAttribute')
    wear.attribute_name = PREFIX+'buff'
    grain = craft._noise(t,550.,detail=2.5,seed=.35).outputs['Fac']
    noise = craft._math(t,'SUBTRACT',grain,.5)
    mask = craft._math(t,'ADD',wear.outputs['Fac'],craft._math(t,'MULTIPLY',noise,.79),True)
    col = craft._mix_color(t,mask,tuple(m.diffuse_color),shared._linear('#998E7D'))
    t.links.new(col,p.inputs['Base Color'])
    rough = craft._math(t,'ADD',.50,craft._math(t,'MULTIPLY',noise,.29))
    t.links.new(craft._math(t,'SUBTRACT',rough,craft._math(t,'MULTIPLY',mask,.149)),p.inputs['Roughness'])
    return m


def amber_resin():
    m=enamel('Pressed honey resin','C58745',.29,.0,.10)
    p=craft.principled(m)
    p.inputs['Specular IOR Level'].default_value=.34
    t=m.node_tree
    attr=t.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=PREFIX+'buff'
    cloud=craft._noise(t,193.,detail=2.5,seed=3.73).outputs['Fac']
    dust=craft._math(t,'SUBTRACT',cloud,.5)
    w=craft._math(t,'ADD',attr.outputs['Fac'],craft._math(t,'MULTIPLY',dust,.38),True)
    s=craft._mix_color(t,w,shared._linear('#642A0C'),shared._linear('#D09042'))
    t.links.new(s,p.inputs['Base Color'])
    wiped = craft._math(t,'SUBTRACT',.423,craft._math(t,'MULTIPLY',w,.166))
    t.links.new(craft._math(t,'ADD',wiped,craft._math(t,'MULTIPLY',dust,.26)),p.inputs['Roughness'])
    return m


def plate_paint():
    """Blue-black lacquer, satin in the clear and thumb-buffed by the key.
    The cover uses local coordinates in mm with the top key at v=20."""
    m = enamel('Blued face','333237',.46,.09,.018)
    t = m.node_tree
    p = craft.principled(m)
    p.inputs['Specular IOR Level'].default_value = .235
    field=t.nodes.new('ShaderNodeAttribute')
    field.attribute_name = PREFIX+'Blank'
    region=t.nodes.new('ShaderNodeVectorMath')
    region.operation='DISTANCE'
    region.inputs[1].default_value=(5.,17.,0.)
    t.links.new(field.outputs['Vector'],region.inputs[0])
    peen=craft._noise(t,345.,detail=2.7,seed=.327).outputs['Fac']
    n=craft._math(t,'SUBTRACT',peen,.50)
    thumb=craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',19.,region.outputs['Value']),.09,True)
    pressure=craft._math(t,'ADD',thumb,craft._math(t,'MULTIPLY',n,.6),True)
    t.links.new(craft._mix_color(t,pressure,tuple(m.diffuse_color),shared._linear('#201E21')),p.inputs['Base Color'])
    r=craft._math(t,'ADD',.449,craft._math(t,'MULTIPLY',n,.43))
    t.links.new(craft._math(t,'SUBTRACT',r,craft._math(t,'MULTIPLY',pressure,.211)),p.inputs['Roughness'])
    return m


def finishes():
    return dict(
        grip=phenolic(), ridge=guard_paint(), trim=ferrule(),
        fork=enamel('Stoved gloss','1D1C20',.24,.075,.26,.10),
        pillar=enamel('Graphite shaft','303137',.374,.13,.055,.13),
        black=enamel('Black switch case','222328',.28,.20,.10,.135),
        plate=plate_paint(),
        gum=enamel('Aged moulded rubber','302D2B',.53,variation=.11),
        new=enamel('New stopper','29282A',.426,variation=.08),
        cavity=enamel('Under the flanges','121317',.64),
        bead=enamel('Seal lip','55514D',.278,.42,.16,.16),
        cap=enamel('Vulcanite keys','1F1F22',.29,.04,.15),
        rib=enamel('Worn ebonite','65584A',.342,.026,.085,.19),
        red=enamel('Wine coloured cap','743844',.34,.02,.14),
        amber=amber_resin(),
        ivory=enamel('Old ivory','C2B699',.335,.06,.08,.125),
        nickel=enamel('Nickel edging','A6A5A3',.267,.81,.02,.13),
        alloy=enamel('Exposed cover alloy','A59C89',.394,.48,variation=.18),
        darksteel=enamel('Old washers','696255',.46,.70,variation=.137),
        oxide=enamel('Black oxide fixing','53473C',.40,.64,variation=.19),
        steel=enamel('Cadmium','BAB6AB',.335,.59,variation=.125),
        oldhead=enamel('Oxidised slot','6C655A',.47,.53,variation=.15),
        letter=enamel('Engraving infill','A39C8A',.54,variation=.154),
        chalked=enamel('Bruised phenolic','988F87',.58,variation=.19),
        rub=enamel('Rubs and scores','797671',.465,.38),
        chalk=enamel('Flex bloom','554F4D',.61),
        tape=enamel('Splice tape','262528',.41,variation=.155),
        flex=enamel('Spiral flex','968F83',.294,.028,.19,.12),
        loom=shared.finish('loom', PREFIX+'Short')
    )


def rrect(w, h, r, n=4):
    """Rounded rectangle, CCW. Equal count around the corners for lofts."""
    r = min(w*.499,h*.499,r)
    return [((w*.5-r)*u+r*cos(a),(h*.5-r)*v+r*sin(a))
            for k,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for i in range(n+1) for a in ((k+i/n)*pi*.5,)]


@lru_cache(maxsize=20)
def circ(n):
    return tuple((cos(i*tau/n), sin(i*tau/n)) for i in range(n))


class Part:
    """Direct mesh builder. Each kind of hardware is batched per station/side."""
    def __init__(self, kit, name):
        self.k = kit
        self.name = PREFIX+kit.station+'.'+name
        self.vert, self.faces, self.ids, self.smooth, self.buff = [],[],[],[],[]
        self.mats = []

    def ring(self, pts, buff=None):
        i = len(self.vert)
        self.vert.extend(pts)
        self.buff.extend(buff if buff is not None else [0.]*(len(self.vert)-i))
        return list(range(i, len(self.vert)))

    def face(self, ids, mat, smooth=False, rev=False):
        if mat not in self.mats:
            self.mats.append(mat)
        self.faces.append(ids[::-1] if rev else ids)
        self.ids.append(self.mats.index(mat))
        self.smooth.append(smooth)

    def bridge(self, a, b, mat, rev=False, smooth=True):
        for i in range(len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]), mat, smooth, rev)

    def shell(self, loops, mat, caps=True, rev=False):
        if caps:
            self.face(loops[0],mat,False,not rev)
        for a,b in zip(loops,loops[1:]):
            self.bridge(a,b,mat,rev)
        if caps:
            self.face(loops[-1],mat,False,rev)

    def lathe(self, root, axis, profile, mat, n=32, caps=True, roll=0., oval=1.):
        """Profile pairs are (axial station, radius)."""
        x = axis.orthogonal().normalized()
        y = axis.cross(x)
        unit = [x*cos(roll+i*tau/n)+y*(oval*sin(roll+i*tau/n)) for i in range(n)]
        loops = [self.ring(root+axis*d+e*r for e in unit) for d,r in profile]
        self.shell(loops,mat,caps)
        return loops

    def slab(self, root, right, up, profile, mat, n=4, caps=True):
        """Profile entries are (depth, width, height, corner radius)."""
        normal = right.cross(up)
        loops = [self.ring(root+normal*d+right*x+up*y for x,y in rrect(w,h,r,n))
                 for d,w,h,r in profile]
        self.shell(loops,mat,caps)
        return loops

    def finish(self, subdiv=0):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([tuple(p*.001) for p in self.vert],[],self.faces)
        for key in self.mats:
            me.materials.append(self.k.paint[key])
        me.polygons.foreach_set('material_index', self.ids)
        me.polygons.foreach_set('use_smooth', self.smooth)
        if {'grip','ridge','amber','trim'}.intersection(self.mats):
            a = me.attributes.new(PREFIX+'buff','FLOAT','POINT')
            a.data.foreach_set('value',self.buff)
        me.update()
        ob = bpy.data.objects.new(self.name,me)
        self.k.col.objects.link(ob)
        ob.location = self.k.hub
        if subdiv:
            mod = ob.modifiers.new(PREFIX+'Casting fillets','SUBSURF')
            mod.levels = mod.render_levels = subdiv
        return ob


class Station:
    def __init__(self, s, tag, col, mats):
        self.s, self.station, self.col, self.paint = s, tag, col, mats
        self.hub = (base.YOKE_X,s*base.PILOT_Y,base.YOKE_Z)
        self.rng = random.Random(SEED + 83*s)


class Shoulder:
    def __init__(self, kit, side, name):
        self.k, self.side, self.name = kit,side,name
        self.inner = side != kit.s
        self.horn = [Vector((0,side*y*1000,(z-base.YOKE_Z)*1000)) for y,z in base.HORN]
        self.knee = self.horn[3] - Vector((-14.5,side*4,4))
        self.end = self.horn[4]+EX*HEEL_AFT
        lift = (self.horn[2]-self.horn[1]).normalized()
        # The thumb plates tilt slightly up and in toward the seat.
        self.up = lift*cos(CASE_RISE) - EX*sin(CASE_RISE)
        front = EX*cos(CASE_RISE) + lift*sin(CASE_RISE)
        self.normal = front*cos(CASE_TOE)-side*lift.cross(EX)*sin(CASE_TOE)
        self.right = self.up.cross(self.normal)
        self.c = self.knee-self.up*24.+self.normal*7.
        self.rng = random.Random(SEED+kit.s*227+side*3)

    def at(self, u=0., v=0., h=0.):
        return self.c+self.right*u+self.up*v+self.normal*h

    def part(self,name):
        return Part(self.k,self.name+'.'+name)


def cut_face(p, ring, holes, right, up, mat, rev=False):
    """Triangulate one flat face between the return and its apertures."""
    normal = right.cross(up)
    parts = [ring] + [h[::-1] for h in holes]
    indices = [i for ids in parts for i in ids]
    pts = [[Vector((right.dot(p.vert[i]),up.dot(p.vert[i]))) for i in ids]
           for ids in parts]
    for tri in geometry.tessellate_polygon(pts):
        face = [indices[i] for i in tri]
        a,b,c = (p.vert[i] for i in face)
        p.face(face,mat,False,rev ^ ((b-a).cross(c-a).dot(normal)<0.))


def screw(part, p, right, up, rng, radius=2.4, washer=None, head='steel'):
    """Timid glints from the rims. The asymmetric cut in a head is real.
    p is the bottom of the counterbore. The two crown halves run from just
    inside its flat base up to either side of the screwdriver slot.
    """
    normal = right.cross(up)
    r = radius
    if washer:
        part.lathe(p,normal,[(-.1,r*1.43),(.36,r*1.43),(.52,r*1.35),
                             (.52,r*1.15),(.21,r*1.02),(.04,r*1.02)],washer,28,False)
    part.lathe(p,normal,[(-.16,r*1.1),(.36,r*1.08),(.41,r*1.04),(.45,r*.87)],'cavity',24)
    part.lathe(p,normal,[(.06,r*.9),(.23,r),(.51,r)],'cavity' if washer else 'darksteel',24)
    a = rng.uniform(0,pi)
    dx,dy = right*cos(a)+up*sin(a), up*cos(a)-right*sin(a)
    rw = rng.uniform(.113,.151) + (.078 if washer else 0.)
    for side in (-1,1):
        loops = []
        for depth,rad,gap in ((.46,1,rw),(.77,1.,rw),(.852,.98,rw*1.08),
                              (1.03,.89,rw*1.26),(1.15,.73,rw*1.38),
                              (1.225,.568,rw*1.43),(1.243,.382,rw*1.46)):
            delta = math.asin(gap/rad)
            loops.append(part.ring(p+normal*depth+side*rad*r*(dx*cos(q)+dy*sin(q))
                                   for i in range(13) for q in (delta+(pi-2*delta)*i/12,)))
        part.shell(loops,head)
        if head=='oxide':
            # One burr of bright steel at the exit of the driver slot.
            # Follow the existing shoulder of the slot up onto the crown.
            for a,b in zip(loops[2:5],loops[3:6]):
                corner = 0 if side<0 else -1
                end = 1 if side<0 else -2
                def lip(ids):
                    x,y = part.vert[ids[corner]],part.vert[ids[end]]
                    return part.ring((x+normal*.019,x.lerp(y,.8 if side<0 else .5)+normal*.019))
                j,k=lip(a),lip(b)
                part.face((j[0],j[1],k[1],k[0]),'steel',True,side>0)


def fixing_hole(p, centre, right, up, radius, washer, material):
    """Return the mouth of a small turned recess for cut_face()."""
    normal = right.cross(up)
    top = radius * (1.47 if washer else 1.155)
    rings = []
    for i,(d,r) in enumerate(((0,top+.43),(-.06,top+.24),(-.30,top+.025),
                              (-.44,top),(-1.24,top),(-1.38,top-.09))):
        ids=p.ring(centre+normal*d+right*(r*x)+up*(r*y) for x,y in circ(28))
        if i:
            # A tool has burnished parts of the mouth while tightening the screw.
            if i==2 and washer:
                for j in range(len(ids)):
                    edge = washer if cos(j*tau/len(ids)+centre.z*.03)+.43*sin(j*1.322)>-.35 else material
                    old=rings[-1]
                    p.face((old[j-1],old[j],ids[j],ids[j-1]),edge,True)
            else:
                p.bridge(rings[-1],ids,material if i<4 else 'cavity')
        rings.append(ids)
    p.face(rings[-1],'cavity')
    return rings[0]


def foot(kit):
    p = Part(kit,'Sill')
    c = EX*FOOT_X+EZ*FLOOR
    seat = p.slab(c,EX,EY,[(0.,197,163,28),(2,197,163,28),(4,194,160,27),
                           (4.2,185,151,25)],'pillar',6,False)
    p.face(seat[0],'pillar',False,True)
    aperture = p.slab(c,EX,EY,[(4.2,158,127,21),(3.8,156,125,20),(2.8,154,123,19)],
                      'pillar',6,False)
    p.face(aperture[-1],'cavity')
    holes = [aperture[0]]
    for angle in FLANGE_SCREWS:
        centre = c+EX*(112*cos(angle))+EY*(87*sin(angle))+EZ*4.2
        holes.append(fixing_hole(p,centre,EX,EY,3.25,False,'pillar'))
        screw(p,centre-EZ*1.35,EX,EY,kit.rng,3.25)
    cut_face(p,seat[-1],holes,EX,EY,'pillar')
    p.finish()


def rake():
    foot = EX*FOOT_X + EZ*FLOOR
    reach = Vector((-31.,0.,WHEEL_Z)) - foot
    axis = reach.normalized()
    return foot,axis,EY.cross(axis),reach.length


def boot(kit):
    """Accordion gaiter. The folds compress on the aft side of the rake.
    The lower flange is horizontal and the upper rolls over against the post."""
    p = Part(kit,'Bellows')
    c,axis,aft,_ = rake()
    # Centre height and major radius of each section, including the grey
    # hairline at the apex of one of the folds.
    sections = ((2.1,74),(6,74),(8,73),(10,70),(15,61),(17,60),
                (22,68),(24,70),(25,70.4),(25.86,70.4),(27.5,70),
                (30,66),(34,55),(36,54),(37,55),
                (42,63),(44,64.3),(44.94,64.3),(46,63.9),(48,62.1),
                (53,51),(55,50.5),(57,51),(62,58),(64,58.5),(66,57),
                (71,48),(73,47),(75,48),(79,54),(81,54.3),(83,53.1),
                (89,44.1),(91,43.2),(95,44.6),(99,44.6),(102,44),(106,42.6),
                (108,41.3),(109,35.2))
    loops = []
    line = 9 if kit.s>0 else 17
    count = 56
    phase = kit.rng.random()*pi
    for j,(height,r) in enumerate(sections):
        def point(a):
            ca,sa = cos(a),sin(a)
            f = height/109.
            elastic = sin(f*pi)
            dr = elastic*(1.04*sin(3*a+phase+f*5.3)+.42*cos(7*a+f*10))
            h = height+elastic*(.99*sin(4*a+kit.s+j*.31)+1.22*cos(2*a+phase+f*3))
            # The creases tighten into a rounded rectangle at the shaft.
            m = 2.47+.47*f
            scale = (abs(ca)**m+abs(sa)**m)**(-1./m)
            x = (r+dr)*ca*scale
            y = (.812*r+dr)*sa*scale
            return c+axis*h+aft*x+EY*y+EZ*(axis.x*x)*(1-f)
        ids = p.ring(point(i*tau/count) for i in range(count))
        if loops:
            if j==line:
                for i in range(count):
                    bleached = cos(tau*i/count+.83*kit.s)>.06+kit.rng.random()*.18
                    p.face((loops[-1][i-1],loops[-1][i],ids[i],ids[i-1]),
                           'chalk' if bleached else 'gum',True)
            else:
                p.bridge(loops[-1],ids,'gum')
        loops.append(ids)
    p.face(loops[0],'gum',False,True)
    p.face(loops[-1],'gum')
    p.finish()


def shaft(kit):
    p = Part(kit,'Raked pillar')
    c,axis,aft,length = rake()
    p.slab(c,aft,EY,[(72,74,59,18),(120,74,59,18),(131,70,55,16),
                   (length-85,63,52,19),(length-53,65,57,20),
                   (length-16,91,74,27),(length+3,91,74,27)],'pillar',6)
    p.slab(c,aft,EY,[(104,87,71,22),(106,87,71,22),(112,83,67,20),
                      (114,81,65,19),(114.3,74,59,18)],'black')
    p.slab(c,aft,EY,[(107,86.8,70.8,21.95),(109,86,70,21.5),
                      (109.5,85,69,21)],'darksteel',5)
    # Scuffed under the knees, at an angle across the flat on the aisle side.
    rng = kit.rng
    for j in range(SCORES_PER_SHAFT):
        lo = 195.+kit.s*27+rng.random()*36
        span = rng.uniform(23,102)
        offset = rng.uniform(-6.,6.)
        skew = rng.uniform(-.08,.02)
        width = rng.uniform(.095,.63)
        for i in range(23):
            t = i/22
            h = lo + t*span
            y = 27.5-1.5*(h-131)/(length-216)
            u = offset+skew*(h-lo)+sin(5.*t)*.51
            w = .015+width*rng.uniform(.52,1.25)*sin(pi*t)
            ids=p.ring(c+axis*h+aft*(u+w*s)-kit.s*EY*(y+.036) for s in (-1,1))
            if i and rng.random()>.135:
                p.face((prev[0],prev[1],ids[1],ids[0]),'rub' if j==1 else 'chalk',
                       False,kit.s<0)
            prev=ids
    p.finish()


def wheel(kit):
    p = Part(kit,'Setting wheel')
    c = EZ*WHEEL_Z
    p.lathe(c,EX,[(-82,40),(-78,51),(-68,58),(-48,61),(11,61),(18,58),
                  (20,55),(20,50),(16,48)],'black',56)
    p.lathe(c,EX,[(16,52),(20,52),(21,51)],'cavity',48)
    p.lathe(c,EX,[(19,49),(22,49),(23,48),(23,46)],'darksteel',48)
    # Rounded integral flutes in the sides die away into the blank ivory dome.
    rim = []
    phase = kit.rng.random()*tau
    for depth,radius,amount in ((18,44,0),(21,45,0),(23,46,.35),(24,46.8,.8),
                                (26,47.2,1),(31.,47.2,1),(34,46.8,.94),(36,45.8,.65),
                                (38,44.,.29),(39,42,0),(41,37,0),(43.3,27,0),
                                (44.7,14,0),(45,6,0)):
        vs=[]
        for i in range(TEETH*6):
            a=tau*i/(TEETH*6)
            r=radius-amount*(.5+.5*cos(TEETH*a+phase))**1.83*(1.6+.16*sin(a*3))
            vs.append(c+EX*depth+r*(cos(a)*EY+sin(a)*EZ))
        rim.append(p.ring(vs))
    p.shell(rim,'ivory')
    p.finish()


def fork(kit):
    """One hollow Y casting, no cylinder overlap in the saddle highlight.
    Top half of first section meets its mirror, lower arcs form the neck."""
    p = Part(kit,'Y bridge')
    n = FORK_SIDES
    half = n//2
    # centre path and upper/lower contour in the y,z plane, then fore/aft radius
    rail = ((0,-20, 0,21, 31,-29,30),
            (17,-5, 11,21, 32,-17,28),
            (34,7, 25,25, 40,-7,24),
            (50,23, 36,35, 63,11,19.8),
            (65,43, 51,54, 79,32,17.9),
            (80,64, 66,75, 94,53,17.6),
            (94,84, 80,95, 108,73,18.1),
            (105,99, 91,110, 119,88,18.3),
            (108,103, 94,114, 122,92,18.3))
    roots = []
    for side,tag in BRANCHES:
        rings = []
        for k,(yc,zc,yt,zt,yb,zb,rx) in enumerate(rail):
            # Downstream of the saddle, the angled spokes converge on the
            # lower sockets of the tilted cases.
            sweep = (0.,1.6,6.,13.,20.7,26.,29.,28.75,27.)[k]
            ids = []
            for i,(x,t) in enumerate(circ(n)):
                if k == 0 and roots and i<=half:
                    ids.append(roots[0][i])
                    continue
                y,z = (yt,zt) if i<=half else (yb,zb)
                ids.extend(p.ring([Vector((sweep+rx*x,side*(yc+(y-yc)*abs(t)),zc+(z-zc)*abs(t)))]))
            rings.append(ids)
        p.shell(rings,'fork',False,side>0)
        p.face(rings[-1],'fork',False,side>0)
        roots.append(rings[0])
    collar = roots[0][:1]+roots[0][:half:-1]+roots[1][half:]
    # Collar goes from +X toward -Y, hence outward normals for downward loft.
    loops = [collar]
    for z,rx,ry,dx in ((-42,30,30,-2),(-57,31,31,-4),(-74,32,34,-8),
                      (-87,33,40,-14.2),(-104,34,47,-18),(-132,35,47,-21)):
        loops.append(p.ring(Vector((rx*ca+dx,-ry*sa,z)) for ca,sa in circ(n)))
    p.shell(loops,'fork',False)
    p.face(loops[-1],'fork')
    p.finish(1)


def boss(kit):
    """The pivot axis passes fore and aft through the fork datum. A cheek
    on the instrument side carries the bearing above the low trim wheel.
    """
    p = Part(kit,'Swivel bearing')
    c = EZ*WHEEL_Z
    p.lathe(c,EX,[(-96,35),(-90,47),(-82,48),(-77,46),(-71,41)],'pillar',40)
    p.lathe(c,EX,[(-84,47),(-83,48.5),(-80,48.5),(-79,47)],'darksteel',40)
    # Back of the mounting tapers into a small raised eye at the top.
    rings = []
    for z,x,w,h,r in ((-108,-60,33,55,16),(-96,-60,32.7,52,15),
                      (-86,-60,32.2,49,14),(-80,-60,31.7,48.8,14),
                      (-76,-60,30.2,47.8,14),(-71,-60,28.8,45,13),
                      (-42,-61,26.8,37,11),(-25,-61,26,34,10),
                      (-18,-61,26,34,10),(-13,-61,27,35,11),(-7,-61,28,34,11)):
        rings.append(p.ring(Vector((x+a,b,z)) for a,b in rrect(w,h,r,5)))
    p.shell(rings,'pillar')
    pivot = Vector((0.,0.,0.))
    p.lathe(pivot,EX,[(-83,13),(-82.4,15.5),(-81.6,16.8),(-79.,17.4),
                      (-78.7,19),(-77,19.9),(-46,19.9),(-44.,19.4),
                      (-43.2,18.),(-43.2,16.3)],'pillar',40)
    p.lathe(pivot,EX,[(-44.,16.),(-42.5,16.2),(-41.,16.2),(-40,15.2),
                      (-40,14.7),(-38,14.7),(-36.7,15.2)],'cavity',40)
    p.lathe(pivot,EX,[(-39.,15.),(-38.,16.7),(-37.,17.),(-33.,17.),
                      (-32.,16.)],'darksteel',40)
    p.lathe(pivot,EX,[(-34,12.),(-32.,13.),(-31.,13.87),(-30,14.),
                      (-25,14.),(-22,14.55),(-14,14.),(0.,14.)],'fork',40)
    p.finish()


def gland(p, mount, axis, angle):
    """A bell-mouthed rubber strain relief retained by a dull hex gland."""
    p.lathe(mount,axis,[(-11,17.7),(4.1,17.7),(4.89,16.6),(5.1,15.9),
                        (11.33,15.9),(12.,15.1),(13,14.8),(14,13.7),
                        (16,13.4),(17,14.8),(18.45,14.8),(19,13.3),
                        (21,13.2),(21.9,14.),(23.4,14.),(24.45,12.3),
                        (30,12.1),(30.8,11.6),(30.8,10.4)],'gum',24)
    p.lathe(mount,axis,[(5,18.7),(5.8,19.8),(10.85,19.8),(11.6,18.85)],'darksteel',6,roll=angle)
    p.lathe(mount,axis,[(11.2,15.9),(11.65,16.2),(12.1,16.2),(12.6,15.4)],
            'steel',24,False)


def tape_repair(p, sample):
    """One short hand-wound tape splice. Edges step over the previous turn."""
    count,turns = TAPE_STEPS,3.22
    for i in range(count+1):
        turn = i*turns/count
        phi = turn*tau+.32
        vs = []
        for dt,dr in ((-.025,-.18),(-.024,.22),(-.022,.42),(-.017,.45),
                      (.019,.44),(.024,.38),(.026,.05),(.026,-.16)):
            t = .343+.043*turn+dt+.004*sin(turn*1.71)
            c,a,b = sample(t)
            r = LOOM_R+dr+.176*turn+.025*cos(9*phi+dt*105)
            vs.append(c+(a*cos(phi)+b*sin(phi))*r)
        ids = p.ring(vs)
        if i:
            p.bridge(prev,ids,'tape',True)
        if i in (0,count):
            p.face(ids,'tape',False,i==count)
        prev = ids


def wire(kit):
    """The short stiff loop has two anchored strain reliefs and a little sag."""
    p = Part(kit,'Return loom')
    s = kit.s
    a = Vector((-52, s*56,-146))
    b = Vector((-66, s*23,-284))
    va = Vector((-.08,s*.94,-.37)).normalized()
    vb = Vector((0,s*.96,-.28)).normalized()
    for start,d in ((a,va),(b,vb)):
        gland(p,start,d,kit.rng.uniform(0.,pi/3))
    a0,a1,b1,b0 = a+va*24,a+va*(111+5*s),b+vb*(118-3*s),b+vb*24
    def sample(t):
        u=1-t
        c = a0*u**3 + 3*a1*t*u*u + 3*b1*u*t*t + b0*t**3
        d = ((a1-a0)*u*u+2*(b1-a1)*u*t+(b0-b1)*t*t).normalized()
        x = d.cross(EX).normalized()
        return c,x,d.cross(x)
    loops=[]
    for i in range(LOOM_STEPS+1):
        c,x,y = sample(i/LOOM_STEPS)
        loops.append(p.ring(c+LOOM_R*(x*ca+y*sa) for ca,sa in circ(24)))
    p.shell(loops,'loom')
    if kit.s<0:
        tape_repair(p,sample)
    p.finish()
    if s<0:
        return_flex(kit,a,va,b,vb)


def return_flex(kit, a, va, b, vb):
    """Four millimetre flying lead sharing the two strain reliefs. Its bow
    shows under the elbow in S1. Let the free length take a little vibration
    while the sockets, heavy loom and both yokes remain rigidly seated."""
    p = Part(kit,'Auxiliary flex')
    top = a+va*12.2+EX*13.8
    bottom = b+vb*12.2+EX*13.8
    for root,axis in ((top,va),(bottom,vb)):
        p.lathe(root,axis,[(-1.8,3.84),(.0,3.85),(1.,3.61),(6.,3.28),
                           (8.6,3.11),(9.35,2.83),(9.6,2.41)],'gum',16)
    def bend(a,b,c,d,t):
        u=1.-t
        return a*u**3+3*u*u*t*b+3*u*t*t*c+t**3*d
    def coil(t):
        ang = 11.5*tau*t
        bow = sin(t*pi)
        r = 7.2+.23*cos(2.4*tau*t)
        return Vector((-40.-6.*t+3.6*bow+r*cos(ang),
                       -90.+5.*t-21.*bow-r*sin(ang),
                       -177.-96.*t-1.88*sin(t*1.6*pi)-.56*sin(7.*t)))
    c,d = coil(0.),coil(1.)
    path = [bend(top,top+va*16,c+11.*EY+2.*EZ,c,i/16.) for i in range(16)]
    path += [coil(i/276.) for i in range(277)]
    path += [bend(d,d+13.*EY-2.3*EZ,bottom+19.*vb,bottom,i/24.) for i in range(1,25)]
    loops=[]
    u=EX
    for i,x in enumerate(path):
        axis=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        u=(u-axis*u.dot(axis)).normalized()
        v=axis.cross(u)
        loops.append(p.ring(x+(u*ca+v*sa)*2. for ca,sa in circ(10)))
    p.shell(loops,'flex')
    ob=p.finish()
    ob.shape_key_add(name=PREFIX+'Rest position')
    ob.data.shape_keys.name=p.name
    key = ob.shape_key_add(name=PREFIX+'Free length')
    key.slider_min = -1.
    for i,ids in enumerate(loops[16:293]):
        t = i/276.
        delta = Vector((-.00132,.00315,-.00075*cos(t*pi)))*sin(t*pi)**2
        for k in ids:
            key.data[k].co += delta
    for f,value in ((-7,-.26),(0,.49),(6,-.7),(12,.84),(17,-.55),(22,.36),
                    (27,-.68),(32,.75),(37,-.46),(42,.34),(47,-.23),
                    (53,.21),(59,-.18),(64,.097),(69,-.052),(76,.03),(84,0.)):
        key.value=value
        key.keyframe_insert(data_path='value',frame=f)
    action=ob.data.shape_keys.animation_data.action
    action.name=p.name+' settling'
    for k in action.fcurves[0].keyframe_points:
        k.interpolation='BEZIER'
        k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'


def grip_frame(sh, t):
    """Gentle bow in elevation and a small aft sweep in plan."""
    a, d = sh.knee, sh.end
    b = a + Vector((37.,sh.side*44.,-19.))
    c = d + Vector((12.,-sh.side*31.,32.))
    u = 1-t
    pos = u**3*a+3*u*u*t*b+3*u*t*t*c+t**3*d
    tangent = ((b-a)*u*u+(c-b)*2*t*u+(d-c)*t*t).normalized()
    x = (EX-EX.dot(tangent)*tangent).normalized()
    z = x.cross(tangent)*sh.side
    return pos,x,z,tangent


def shoulder_blend(sh, grip, rings):
    """Run the moulding tangentially into the rounded side of the box.

    Work in longitudinal strips. Locate the intersection with the casting
    and replace the concealed rows of the handgrip with a small rolled
    fillet. Each strip ends on an existing section of the grip, following
    its local slope. All of the resulting surfaces are ordinary mesh.
    """
    from mathutils.bvhtree import BVHTree
    case = sh.part('Form')
    case.slab(sh.c, sh.right, sh.up, CASE_SECTION, 'black', CASE_STEPS)
    surface = BVHTree.FromPolygons(case.vert,case.faces)
    source = [v.copy() for v in grip.vert]
    for j in range(GRIP_SIDES):
        strip = [row[j] for row in rings]
        for k,index in enumerate(strip):
            p = source[index]
            q,n,_,distance = surface.find_nearest(p)
            if (p-q).dot(n)>0:
                break
            d0 = distance
        if k < 3 or k > GRIP_STEPS//3:
            continue
        # Surface normal at the contact, and direction away across the case.
        hit = source[strip[k-1]].lerp(p,d0/(d0+distance))
        _,normal,_,_ = surface.find_nearest(hit)
        along = (source[strip[k+1]] - source[strip[k-1]]).normalized()
        across = source[rings[k][(j+1)%GRIP_SIDES]]-source[rings[k][j-1]]
        outward = along.cross(across).normalized()*sh.side
        sideways = (outward-normal.dot(outward)*normal).normalized()
        a = hit + sideways*3.8
        a,an,_,_ = surface.find_nearest(a)
        limit=k+2
        d=source[strip[limit]]
        tangent=source[strip[limit+1]]-d
        b=a+.59*((hit-a)-an.dot(hit-a)*an)
        c=d-.60*(d-hit).length*tangent.normalized()
        a-=an*.054
        for i in range(limit):
            t = i/limit
            u = 1.-t
            grip.vert[strip[i]]=a*u**3 + 3*b*u*u*t + 3*c*t*t*u + d*t**3
            grip.buff[strip[i]]*=.30+.7*t


def shoulder_normals(sh, ob):
    """Blend the cast shoulder's normals into those of the rounded case
    over the first fraction of a millimetre. Meshes share local coordinates.
    Leave the parting groove, grip and caps using generated normals.
    """
    from mathutils.bvhtree import BVHTree
    case = sh.case.data
    points = [v.co.copy() for v in case.vertices]
    normals = [v.normal.copy() for v in case.vertices]
    # The first loft is the switch body. Omit the front plate and fittings.
    tris = [tuple(t.vertices) for t in case.loop_triangles
            if max(t.vertices)<sh.case_count]
    bvh = BVHTree.FromPolygons(points,tris,all_triangles=True)
    me = ob.data
    joined = {}
    reach = .000365
    for v in me.vertices[:sh.shoulder_count]:
        q,_,j,d = bvh.find_nearest(v.co,reach)
        if j is None:
            continue
        tri = tris[j]
        n = geometry.barycentric_transform(q,*(points[i] for i in tri),
                                            *(normals[i] for i in tri)).normalized()
        t = max(0., (d-.00004)/(reach-.00004))
        joined[v.index] = n.lerp(v.normal,t*t*(3.-2.*t)).normalized()
    me.normals_split_custom_set([joined.get(loop.vertex_index,(0.,0.,0.))
                                 if loop.index>=GRIP_SIDES else (0.,0.,0.)
                                 for loop in me.loops])


def handgrip(sh):
    p = sh.part('Handgrip')
    loops = []
    filler = []
    phase = sh.rng.uniform(-.04,.04)
    # The inboard grip with the renewed end plug still has more of its
    # original finish. The port grip has been rubbed down across the palm.
    wear = .86 if sh.k.s>0 and sh.inner else 1.
    stations = [.045+.937*i/GRIP_STEPS for i in range(GRIP_STEPS+1)]
    # Very narrow parting joint, just where the two moulds would meet.
    stations = ([t for t in stations if t<.217]+[.221,.225,.227,.229,.232,.234,.236,.239,.245]
                +[t for t in stations if t>.249])
    for i,t in enumerate(stations):
        c,x,z,axis = grip_frame(sh,t)
        # The thumb rests at the transition, fingers underneath. A little
        # more meat by the heel arrests the hand as it reaches the end stop.
        fillet = exp(-((t-.154)/.099)**2)
        thumb = exp(-((t-.304)/.070)**2)
        heel = exp(-((t-.96)/.068)**2)
        swell = exp(-((t-.391)/.118)**2)
        width = RAD*(.86+.16*fillet-.051*thumb+.048*swell+.11*heel)
        height = RAD*(.793+.201*fillet-.042*thumb+.046*swell+.103*heel)
        groove = .027*exp(-((t-.2305)/.0034)**4)
        palm = wear*exp(-((t-.583-phase)/.258)**4)
        flatter = exp(-((t-.545)/.306)**6)
        points, pressure = [],[]
        for j,(a,b) in enumerate(GRIP_DIRECTIONS):
            # Finger pressure leaves a gentle hollow and the mould is never quite round.
            phi = GRIP_ANGLES[j]
            striae = (.0031*cos(13*phi+7*t+22*phase)+.002*sin(6*phi-17*t)
                      +.0022*sin(46*t+4*phi+25*phase)+.0011*sin(111*t-6*phi))
            # A slight asymmetry across the heel catches the window just above the fingers.
            heel_wear = .022*exp(-((t-.782+phase)/.085)**2)*max(.0,.46*a+.888*b)**5
            flat = 1.+1.45*striae-groove-heel_wear-.057*thumb*max(0,a)**4
            # The top of the cast shoulder falls away steeply into the thumb rest.
            pad = max(0,.60*a+.80*b)**2
            flat += pad*(.183*exp(-((t-.214)/.082)**2)+.012*exp(-((t-.411)/.104)**2))
            # The worn palm bed is subtly oval and flattest below the index finger.
            flat -= max(0.,.42*a+.9*b)**4*(.029*exp(-((t-.592+phase)/.081)**2)
                                           -.015*exp(-((t-.681-phase)/.064)**2))
            # Four finger seats cut only into the return, deepest near the
            # middle finger and swept toward the heel as the fingers curl.
            # Unbroken crown on top, scalloped silhouette underneath.
            curl = t-.034*a-.018*a*b
            finger = sum(depth*exp(-((curl-v)/w)**2)
                         for v,w,depth in ((.347,.048,2.82),(.504,.051,3.1),
                                           (.652,.047,3.0),(.790,.043,2.70)))
            # The fingertips curve around the return, leaving a softly
            # rolled lip on the near flank of each finger seat. Let the
            # hollows carry on up the side, fading short of the seam.
            return_side = max(0.,-.815*b+.58*a)
            flat -= finger/height*return_side**1.46
            flat += .029*flatter*return_side**4*(1-min(1.,finger*.43))
            # Slight flats worked into the sides of the oval by the palm
            # and the web of the thumb. Fade out at the turned ends.
            flat -= flatter*(.049*wear**3*max(0.,.542*a+.84*b)**10
                            +.047*wear*max(0.,.975*a-.222*b)**9)
            if sh.inner and sh.k.s>0:
                # The right seat moulding retains a little of its rounded
                # crown by the heel. Wear is deeper toward the case.
                palm_edge = t-.742+.067*(phi-.95)
                bed = exp(-(palm_edge/.113)**2-((phi-.96)/.49)**2)
                flat += .026*bed
            if sh.k.s==sh.side==1:
                for f,theta in DENTS:
                    flat -= .051*exp(-((t-f)/.021)**2-((phi-theta)/.168)**2)
            # Raised witness where the two dies meet, worn smooth at mid grip.
            flash = exp(-(sin(phi-LAND)/.029)**2)
            if t>.234:
                flat += flash*(.018-.008*palm+.0024*cos(47*t))*min(1.,(t-.234)*84.)
            seam = exp(-(sin(phi-LAND)/.033)**2)*min(1.,max(0.,(t-.235)*83.))
            seam *= (.72-.60*exp(-((t-.524+.036*sh.side)/.158)**2)+.11*sin(107*t)+.13*sin(37*t+sh.side))
            # One side of each finger rest is exposed to the slide of
            # the fingers when the pilot lets go. The centre stays dark.
            land = max(0.,.715*a-.699*b)**7
            mark = sum(w*exp(-((curl-v-.017*b)/.034)**2)
                       for v,w in ((.286,.23),(.408,.68),(.556,.39),(.706,.54),(.832,.16)))
            filler.append(max(seam,land*mark*wear*(.84+36.*striae)))
            points.append(c+(x*(width*a)+z*(height*b))*flat)
            polish = palm*(.13+.87*max(0,.67*a+.74*b)**1.25)
            polish += .90*thumb*max(0,.906*a+.423*b)
            polish += .29*finger*max(0.,.81*a-.586*b)**2
            polish += .18*flash
            # The ring has dulled a little more of the hard surface than
            # just the narrow scores that have cut into it.
            if sh.inner and sh.k.s>0:
                track = t-.653-.074*(phi-.78)
                polish -= .16*bed
                polish -= 1.33*exp(-(track/.052)**2-((phi-.94)/.67)**2)
                polish -= .41*exp(-((t-.435)/.055)**2-((phi-.84)/.37)**2)
            pressure.append(min(1.,polish))
        loops.append(p.ring(points,pressure))
    sh.shoulder_count = GRIP_SIDES*sum(t < .227 for t in stations)
    shoulder_blend(sh,p,loops)
    p.face(loops[0],'black',False,sh.side<0)
    for i,(a,b) in enumerate(zip(loops,loops[1:])):
        t = .5*(stations[i]+stations[i+1])
        mat = 'black' if t<=.227 else 'cavity' if t<.234 else 'grip'
        p.bridge(a,b,mat,sh.side>0)
    p.face(loops[-1],'grip',False,sh.side>0)
    ob = p.finish()
    grip_uv(ob,sh,stations,filler)
    return ob


def grip_uv(ob,sh,stations,filler):
    # Roughly 142 mm along the grip, 108 mm around. The seam is underneath.
    # The same U axis sets the polish direction with the map switched off.
    me = ob.data
    flash = me.attributes.new(PREFIX+'parting','FLOAT','POINT')
    flash.data.foreach_set('value',filler)
    uv = me.uv_layers.new(name=PREFIX+'Wrap')
    du,dv = sh.rng.random(), sh.rng.random()
    for face in me.polygons:
        if len(face.vertices) != 4:
            continue
        wraps = set([0, GRIP_SIDES-1]).issubset(
            (v+GRIP_SIDES//2)%GRIP_SIDES for v in face.vertices)
        for lid in face.loop_indices:
            i, j = divmod(me.loops[lid].vertex_index, GRIP_SIDES)
            f = (GRIP_ANGLES[j]/tau+.5)%1.
            if wraps and f==0:
                f=1.
            uv.data[lid].uv = (du+(stations[i]-.045)*1.03, dv+f*.739)


def ring_marks(sh, grip):
    """Three rubs where a ring can catch the inner starboard grip.
    Trace directly on the oval moulding and taper the ends into the surface."""
    from mathutils.bvhtree import BVHTree
    if not (sh.inner and sh.k.s>0):
        return
    p = sh.part('Ring rub')
    mesh = grip.data
    tree = BVHTree.FromPolygons([v.co*1000 for v in mesh.vertices],
                                [f.vertices[:] for f in mesh.polygons])
    rng = random.Random(SEED-77)
    for index,(t0,angle,span,drift,width) in enumerate(RING_WEAR):
        steps = int(span*42)
        for j in range(steps+1):
            u = j/steps
            f = angle + span*u
            bow = (.015,-.004,.007)[index]
            t = t0 + drift*(u-.5) + bow*sin(u*pi) + .0016*cos(9.*u+span*3)
            c,x,z,d = grip_frame(sh,t)
            r = x*cos(f)+z*sin(f)
            h,n,_,_ = tree.ray_cast(c+r*22,-r,13)
            pressure = .55+.45*cos(11*u+index)**2
            w = (.016+width*pressure*(.62+.52*rng.random())*sin(pi*u)**.56)
            vs = [h+n*(.041-.061*(2*u-1)**6)+d*(w*s) for s in (-1.,1.)]
            ids = p.ring(vs)
            if j>0 and rng.random()>.087:
                p.face((prev[0],prev[1],ids[1],ids[0]),'chalked',True,sh.side<0)
            prev = ids
    p.finish()


def stop(sh):
    """Rolled rim retaining the rubber stopper. The thin edge faces the
    hand. The deeper, blackened return shields the outside of the plug."""
    p = sh.part('Heel stop')
    pos,x,z,d = grip_frame(sh,.959)
    newer = sh.k.s>0 and sh.inner
    p.lathe(pos,d,[(-3.9,16.85),(-2.8,18.1),(-2.6,18.38),(-2.,18.54),
                   (-1.37,18.75),(-.97,19.6),(-.65,20.26),(3.82,20.35),
                   (4.,19.82),(4.1,16.8)],'black',56)
    # Small tool marks and worn areas of nickel on the rolled lip.
    phase = sh.rng.uniform(0.,tau)
    band = []
    count = RIM_SIDES
    for i,(off,r) in enumerate(((-1.94,18.14),(-1.93,18.68),(-1.83,18.94),
                               (-1.59,19.29),(-1.46,20.26),(-1.18,20.74),
                               (-.81,21.0),(-.43,21.12),(.65,21.12),
                               (.96,21.06),(1.17,20.87),(1.26,20.57),(1.3,19.94))):
        vs, buff = [], []
        for j in range(count):
            a=tau*j/count
            drift = .026*sin(4*a-phase)+.019*cos(9*a+phase)
            if not newer:
                drift+=.097*cos(3*a-phase)-.156*max(0.,cos(5*a+phase))**7
            contact = .56+.23*cos(3*a+phase)+.116*sin(8*a-phase)+.06*cos(19*a+phase)
            patina = contact+.25-.21*abs(i-5)
            if newer:
                # The replated return on the replacement plug has not yet
                # worn through except for a single spanner mark.
                patina = patina*.46+.61*exp(-((a-.59-.07*off)/.082)**2)
            elif sh.inner:
                # The old lip is pushed in over a short arc on the top.
                # Preserve the seat on the underside of the roll.
                tap=exp(-((a-5.28+.092*off)/.134)**2)
                drift -= .486*tap*max(0.,min(1.,(r-19.5)*.86))
                patina -= .52*tap+.30*exp(-((a-5.77)/.096)**2)
            buff.append(max(0.,min(1.,patina)))
            vs.append(pos+d*(off+.47*drift)+(x*cos(a)-sh.side*z*sin(a))*(r+drift))
        band.append(p.ring(vs,buff))
        if i:
            # The face of the fresh retaining lip is turned back to bright
            # metal. Keep the much broader outside of the roll blackened.
            p.bridge(band[-2],band[-1],'nickel' if newer and i in (4,5) else 'trim')
    p.lathe(pos,d,[(.9,20.27),(1.35,20.68),(1.68,21.02),(2.02,21.18),
                   (4.32,21.16),(4.61,20.97),(4.88,20.62),(4.95,19.6),
                   (4.5,19.24)],'new' if newer else 'gum',64,False)
    # The renewal has no inset circle, and a slightly squarer edge.
    plug = ([(3.7,19.85),(4.9,19.79),(5.81,19.66),(6.32,19.24),(6.57,14),(6.8,6)]
            if newer else [(3.6,19.5),(4.35,19.5),(5.32,19.42),(5.8,18.6),
                           (6.12,15.6),(6.2,13.9),(5.9,13.4),(5.54,13.3),
                           (5.47,12.82),(5.68,12.),(5.8,8.)])
    p.lathe(pos,d,plug,'new' if newer else 'gum',56)
    p.finish()


def shoulder(sh):
    p = sh.part('Thumb case')
    q, r, u = sh.at, sh.right, sh.up
    # Long chamfer into the side of the switch box. Upper front is flattened.
    p.slab(q(),r,u,CASE_SECTION,'black',CASE_STEPS)
    sh.case_count = len(p.vert)
    # Dark return behind the inset detachable cover.
    p.slab(q(),r,u,[(23.2,40.4,91.6,8),(24.2,40.,91.2,8),
                     (24.5,39,90,7.6)],'cavity',5)
    cover=p.slab(q(),r,u,[(24.32,38.5,89.1,6.7),(25.7,38.5,89.1,6.7),
                     (26.17,37.6,88.3,6.1),(26.38,36.5,87.2,5.7)],'plate',6,False)
    p.face(cover[0],'plate',False,True)
    holes=[]
    for v in SWITCH_CENTRES:
        mouth=p.slab(q(0,v),r,u,[(26.38,29.8,18.7,3.9),(26.10,29.15,18.05,3.58),
                           (25.77,28.8,17.7,3.41),(24.62,28.8,17.7,3.41)],'black',5,False)
        p.face(mouth[-1],'cavity')
        holes.append(mouth[0])
    for i,(aa,bb) in enumerate(PLATE_SCREWS):
        washer = None if i==2 else ('darksteel' if i==0 else 'nickel')
        centre = q(aa,bb,26.38)
        holes.append(fixing_hole(p,centre,r,u,PLATE_SCREW_R,washer,'plate'))
        head = 'oldhead' if i==int(sh.side>0) else 'steel'
        if sh.inner and sh.k.s<0 and i==0:
            head = 'oxide'
        screw(p,centre-sh.normal*1.33,r,u,sh.rng,PLATE_SCREW_R,washer,head)
    cut_face(p,cover[-1],holes,r,u,'plate')
    sh.case = p.finish()
    blank = sh.case.data.attributes.new(PREFIX+'Blank','FLOAT_VECTOR','POINT')
    blank.data.foreach_set('vector',[c for pt in p.vert for c in
                                      ((pt-sh.c).dot(r),(pt-sh.c).dot(u),0.)])


def guard(sh):
    """A radiused keeper cast into the switch housing. A thumb has rubbed
    through the enamel on its crown, particularly at the lead-in at the top."""
    p = sh.part('Thumb guard')
    rng = sh.rng
    side = sh.side
    # v, height above plate datum, half width
    path = ((-42,22.9,1.25),(-40.6,24.5,1.64),(-39.4,26.25,1.9),
            (-38,27.56,1.95),(-36,28.59,2.),(-33,29.13,2.05),
            (-28,29.48,2.15),(-22,29.65,2.25),(-8,29.73,2.26),
            (12,29.66,2.2),(22,29.5,2.08),(27,29.1,2.02),
            (31,28.6,1.97),(34,27.96,1.91),(36,27.1,1.84),
            (38,25.81,1.74),(40,23.5,1.4),(41,22.1,1.1))
    sections = []
    for (v0,h0,r0),(v1,h1,r1) in zip(path,path[1:]):
        steps = math.ceil((v1-v0)/1.35)
        for i in range(steps):
            t = i/steps
            sections.append((v0+(v1-v0)*t,h0+(h1-h0)*t,r0+(r1-r0)*t))
    sections.append(path[-1])
    rings = []
    phase = rng.uniform(0.,5.)
    for v,h,r in sections:
        centre = side*(19.46+.11*cos(.163*v))
        edges = [(centre-r,20.)]
        # From -R around to +R along the arch, viewed end-on.
        edges += [(centre-r*cos(a*pi/12),h-r+r*sin(a*pi/12)) for a in range(13)]
        edges.append((centre+r,20.))
        width = 2.22+1.09*cos(phase+v*.24)+.39*sin(phase+v*.6)+rng.random()*.31
        width += .93*exp(-((v-31)/6.5)**2)
        # Exposed alloy survives in two patches along the guard ridge.
        # Lacquer between them is rubbed, without a continuous silver line.
        contact = (.32 + .62*exp(-((v-15.-2.6*cos(phase))/7.7)**2)
                   +.83*exp(-((v+14.-4.1*sin(phase))/5.8)**2)
                   +.46*exp(-((v-31.)/2.5)**2)+.10*sin(v+phase))
        buff = []
        for i in range(len(edges)):
            offset = abs(i-7+.49*side+.71*cos(.18*v))
            press = .56+.409*(width-offset)
            buff.append(max(0.,min(1.,press))*contact if -37<v<39 else 0.)
        rings.append(p.ring((sh.at(x,v,z) for x,z in edges),buff))
    p.shell(rings,'ridge')
    p.finish()


def lip_wear(sh):
    """The cover loses paint along its highest edges first. Some chips
    come into the flat, others rub through only on the bevel. Locations
    are measured in mm along the top corner, starting at its tangent."""
    p = sh.part('Edge breaks')
    rng = sh.rng
    # Match both bevels, including the six facets of the corner. Avoid
    # curved strips bridging air above the fillet.
    def point(xs,ys,t,w):
        a = max(0.,min(6.,t*12/(pi*6.1)))
        k = min(5,int(a))
        f = a-k
        ca = (1-f)*cos(k*pi/12) + f*cos((k+1)*pi/12)
        sa = (1-f)*sin(k*pi/12) + f*sin((k+1)*pi/12)
        def on(z,w,h,r):
            x = w*.5-r+(r+.033)*ca-max(0.,t-6.1*pi*.5)
            y = h*.5-r+(r+.033)*sa+min(0.,t)
            return sh.at(xs*x,ys*y,z+.031)
        if w<.5:
            return on(25.2+w,38.5,89.1,6.7)
        if w<1.16:
            return on(25.7,38.5,89.1,6.7).lerp(on(26.17,37.6,88.3,6.1),(w-.5)/.66)
        if w<1.75:
            return on(26.17,37.6,88.3,6.1).lerp(on(26.38,36.5,87.2,5.7),(w-1.16)/.59)
        d = w-1.75
        return on(26.38,36.5-2*d,87.2-2*d,5.7-d)
    areas = ((-1,-39, 2.4,.57),(-1,-28, 5.1,1.33),(-1,-19, 1.8,.63),
             (-1,-14, 2.7,.76),(-1, -3, 7.6,1.72),(-1, 8., 1.9,.61),
             ( 1, 2., 2.4,.52),( 1,13., 4.6,1.19))
    for side,t0,span,width in areas:
        xs = side*sh.side
        t0+=rng.uniform(-1.5,1.5)
        span*=rng.uniform(.76,1.14)
        steps = math.ceil(span/.35)
        for j in range(steps+1):
            v = j/steps
            t = t0+span*v
            reach = width*(.012+sin(pi*v)**.52)*(.93+rng.uniform(-.22,.21)+.22*cos(t*2.2))
            mid = 1.08+.11*cos(t*2.6)+rng.uniform(-.084,.084)
            lo,hi = max(.05,mid-.42*reach), mid+.72*reach
            ids=p.ring(point(xs,1,t,lo+(hi-lo)*i/4.) for i in range(5))
            if j:
                for i in range(4):
                    p.face((prev[i],ids[i],ids[i+1],prev[i+1]),
                           'rub' if i==3 else 'alloy',True,xs<0)
            prev=ids
    p.finish()


def switch(sh,index,v):
    p = sh.part('Key '+str(index+1))
    r,u = sh.right, sh.up
    q = sh.at(0,v)
    resin = index == (sh.side>0)
    strange = sh.k.s==1 and sh.side==1 and index==0
    key = 'amber' if resin else ('red' if strange else 'cap')
    p.slab(q,r,u,[(24.38,28.,17.,3.),(25.42,28.,17.,3.),(26.18,27.9,16.9,3.),
                   (26.46,27.35,16.35,2.75),(26.49,25.8,14.8,2.56),(26.33,25,14,2.35),
                   (24.81,25,14,2.35)],'cavity',6)
    # Raised, pressed edge to the dark seal. A very fine bead running
    # around the cap is polished where a fingertip rocks over it.
    p.slab(q,r,u,[(26.12,27.85,16.85,3.),(26.51,27.98,16.98,3.),
                   (26.87,27.84,16.84,3.),(27.08,27.5,16.5,2.9),
                   (27.13,26.83,15.83,2.81),(27.04,26.3,15.3,2.7),
                   (26.83,25.87,14.87,2.63),(26.43,25.86,14.86,2.63)],'bead',6,False)
    if strange:
        p.lathe(q,sh.normal,[(24.7,6.8),(28.1,6.8),(30.2,6.3),(31.5,5.1),(31.6,4.)],key,28)
    else:
        # Recessed resin keys are always unlit.
        depth = sh.rng.uniform(-.31,.27)
        q += sh.normal*depth
        if resin:
            # A shallow dished thumb key. Its pressed shoulder stands a
            # millimetre above the bed. A darker band of amber at the lip
            # turns brown against the seal where the fingertip can't reach.
            lens = p.slab(q,r,u,[(23.46,23.4,12.3,2.25),(27.7,23.4,12.3,2.25),
                            (29.13,23.32,12.22,2.22),(29.76,22.83,11.80,2.18),
                            (30.11,22.1,11.15,2.15),(30.29,21.,10.1,2.06),
                            (30.28,19.93,9.07,2.0),(30.13,18.61,7.64,1.87),
                            (29.71,16.,5.72,1.78),(29.41,12.36,4.0,1.7),
                            (29.29,8.06,2.38,1.)],key,6)
            for ring,tint in zip(lens,(.01,.05,.085,.105,.20,.32,.61,.82,.965,.99,1.)):
                for i in ring:
                    b = (p.vert[i]-q).dot(u)
                    p.vert[i] -= sh.normal*(.192*b)
                    if sh.k.s==-1 and sh.inner:
                        # A single cloudy insert, darkest at the lower right.
                        a = (p.vert[i]-q).dot(r)
                        stain = exp(-((a-6.6)/4.5)**2-((b+2.5)/3.1)**2)
                        p.buff[i]=tint*(1.01-.134*a/11.+.19*b/6.-.275*stain)
                    else:
                        p.buff[i]=tint
        else:
            toe = len(p.vert)
            p.slab(q,r,u,[(23.96,23.4,12.3,2.25),(27.7,23.4,12.3,2.25),
                       (28.9,22.9,11.8,2.2),(29.66,21.7,10.6,2.05),
                       (29.89,20.,9.3,1.95),(29.98,16.,5.6,1.85)],key,6)
            # The near edge of each raised rib gets rubbed back to the
            # brown of the ebonite. The recesses stay black.
            for i in (-1,0,1):
                h = 31.34+.11*i-.19*(i==0)
                p.slab(q+u*i*3.14,r,u,[(29.08,18.4,2.17,.75),(h-.66,18.,1.97,.71),
                                         (h-.22,17.43,1.56,.62),(h,16.7,1.04,.4)],
                       'rib' if sh.inner else 'cap',3)
            # The black rocker rests tipped opposite the amber one. The
            # lands nearest the guard are worn down by the thumb pad.
            for pt in p.vert[toe:]:
                a,b,h = (pt-q).dot(r),(pt-q).dot(u),(pt-q).dot(sh.normal)
                rub = exp(-((a-3.7*sh.side)/4.1)**2-(b/4.35)**2)
                pt += sh.normal*(.245*b-.54*rub*max(0.,min(1.,h-29.5)))
    p.finish()


def legend(sh):
    # A single line in dull infill, readable from the seat.
    name = PREFIX + sh.k.station+'.'+sh.name+'.Inlay'
    cu = bpy.data.curves.new(name,'FONT')
    cu.body = 'COUP.  P.A.'
    cu.size = .00528
    cu.offset = .000071
    cu.extrude = .000033
    cu.space_character = 1.09
    cu.align_x = cu.align_y = 'CENTER'
    cu.resolution_u = 3
    cu.materials.append(sh.k.paint['letter'])
    ob = bpy.data.objects.new(name, cu)
    sh.k.col.objects.link(ob)
    ob.location = Vector(sh.k.hub)+sh.at(0,0,26.38)*.001
    ob.rotation_euler = Matrix((sh.right,sh.up,sh.normal)).transposed().to_euler()


def scores(sh):
    if sh.k.s==sh.side==1:
        return
    p = sh.part('Nail score')
    v = SWITCH_CENTRES[int(sh.side>0)]
    # On the port pilot's right key the nail catches the lacquer several
    # times on the way in. The marks stop before the lettering.
    arcs = [(14.6,-8.7,6.1,5.4,.183)]
    if sh.inner and sh.k.s<0:
        arcs.extend(((12.0,-9.58,3.5,3.37,.103),(7.1,-9.51,7.8,2.2,.127)))
    for k,(x,y,span,drop,width) in enumerate(arcs):
        for i in range(17):
            t = i/16
            u = x-span*t*(.58+.42*t)
            h = v+y-drop*t*(1.4-.4*t)
            w = (.014+width*sin(t*pi)**.56)*sh.rng.uniform(.66,1.19)
            ids=p.ring([sh.at(u+sign*w,h-sign*w,26.415) for sign in (-1,1)])
            if i:
                p.face((prev[0],ids[0],ids[1],prev[1]),'rub' if k or i<5 else 'alloy')
            prev=ids
    p.finish()


def arrange_nodes(mats):
    """Give the next material pass a legible graph in the Shader Editor."""
    for mat in mats.values():
        t = mat.node_tree
        levels = {}
        inputs = {node: [] for node in t.nodes}
        for link in t.links:
            inputs[link.to_node].append(link.from_node)

        def level(node, depth):
            if levels.get(node,-1)>=depth:
                return
            levels[node]=depth
            for source in inputs[node]:
                level(source,depth+1)

        level(next(node for node in t.nodes if node.type=='OUTPUT_MATERIAL'),0)
        tops = {}
        for node,depth in levels.items():
            y=tops.get(depth,400.)
            node.location = 680.-depth*345.,y
            tops[depth] = y-(490 if node.type in {'TEX_IMAGE','TEX_NOISE','MAPPING'} else 338)


def build():
    col = bpy.data.collections.new('COLUMN')
    bpy.context.scene.collection.children.link(col)
    mats = finishes()
    arrange_nodes(mats)
    for s,tag in STATIONS:
        kit = Station(s,tag,col,mats)
        foot(kit)
        boot(kit)
        shaft(kit)
        wheel(kit)
        wire(kit)
        fork(kit)
        boss(kit)
        for j,name in BRANCHES:
            sh = Shoulder(kit,j,name)
            grip = handgrip(sh)
            stop(sh)
            shoulder(sh)
            shoulder_normals(sh,grip)
            ring_marks(sh,grip)
            guard(sh)
            lip_wear(sh)
            for i,v in enumerate(SWITCH_CENTRES):
                switch(sh,i,v)
            legend(sh)
            scores(sh)
