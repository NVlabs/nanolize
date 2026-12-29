"""J. Parked utility twin on the second stand. All distances in metres.
Build in a frame centred on the aeroplane, with -X forward, Y starboard.
The nose is viewed from a little to starboard. The far wing is on screen right.
"""
from math import sin, cos, radians, pi, tau, copysign, hypot
from mathutils import Vector
import bpy
import base
import shared

PREFIX = 'VISITOR_'
DESIGN = (10.40, 13.80, 3.55)
SIDES = (-1, 1)
ENGINE_Y = 2.19
HUB_Z = 2.133
PROP_ANGLES = {-1:44.8, 1:16.9}        # from upright towards starboard
BLADE_COUNT = 2
DOLLY = (3.854, -4.889, 304.1)    # x, y and yaw in degrees in the aircraft frame
DOLLY_SCALE = .832
AXLES = ((-3.79,0.,.223,.156), (-.16,-ENGINE_Y,.30,.202), (-.16,ENGINE_Y,.30,.202))
TYRE_SIDES = 32
LOAD = .93
NOSE_STEER = 17.2
DOLLY_SIDES = 16
DRAW_ANGLE = -19.8
DECK_SLATS = 7
COWL_SIDES = 40
INTAKE_SIDES = 16
BLADE_SIDES = 12
WING_STEPS = 16
WIPER = {1:(6.5,49.0), -1:(8.5,48.5)}   # pivot and outer tip, section degrees

# All albedos in sRGB. The metal has a bloom of oxide. Airlight belongs to look.
PALETTE = {
    # name         sRGB     rough    metal
    'linen':      ('E1DDCF', .485,    .13),
    'warm':       ('CDC2B1', .511,    .13),
    'grime':      ('625E55', .79,     .025),
    'spinner':    ('C8C8BF', .396,    .69),
    'rudder':     ('A19D94', .61,     .0),
    'blue':       ('B2BEC4', .52,     .20),
    'alloy':      ('C3C6C4', .403,    .67),
    'boot_edge':  ('AEADA6', .515,    .29),
    'boots':      ('898F8D', .54,     .135),
    'tint':       ('3B4441', .28,     .075),
    'quarter':    ('3D515B', .239,    .04),
    'glazing':    ('485552', .237,    .143),
    'windshield': ('667275', .218,    .365),
    'shadow':     ('323638', .76,     .01),
    'seal':       ('565555', .667,    .05),
    'cooled':     ('5A5046', .61,     .27),
    'strut':      ('D3CCBC', .426,    .35),
    'tyre':       ('72685D', .693,    .0),
    'dust':       ('AE937B', .74,     .0),
    'worn':       ('816E59', .69,     .1),
    'dolly':      ('B0AEA2', .485,    .38),
    'plank':      ('918172', .77,     .0),
}

# In metres, use the actual scale of a scuffed patch. Each assembly uses the
# same aircraft space. The two sides never reuse a UV or a repeated tile.
#              scale   worn colour    clean colour    roughness spread
PATINA = {
    'linen':   (2.65,   'CEC7B6',     'EAE7DB',       .112),
    'warm':    (2.09,   'BAB0A0',     'D9D1BF',       .111),
    'alloy':   (3.37,   'ACADAA',     'CBCFCB',       .091),
    'blue':    (2.93,   '9FAEB2',     'BFCBCA',       .108),
    'rudder':  (3.4,    '938F87',     'B7B6A8',       .047),
    'tyre':    (7.80,   '615953',     '91877D',       .067),
    'dust':    (9.84,   '958977',     'CCAF93',       .075),
    'dolly':   (6.5,    '958D7E',     'C7CABF',       .115),
    'worn':    (11.3,   '65503F',     'A99C8C',       .111),
    'strut':   (5.1,    'B5AFA0',     'E3DFD8',       .099),
}
# Fine clay on the gear, trolley and lower skins scatters the low sun.
POWDER = {'tyre':.968, 'dust':.968, 'dolly':.968, 'worn':.64, 'plank':.564,
          'strut':.792, 'grime':.32, 'blue':.968, 'boots':.838, 'boot_edge':.579,
          'linen':.457, 'rudder':.579, 'warm':.518, 'alloy':.366, 'quarter':.14,
          'spinner':.488, 'cooled':.655, 'seal':.747, 'glazing':.335, 'windshield':.366}
# Dull protective finishes below the deposit, by weight and roughness.
COAT = {'blue':(.81,.565), 'linen':(.81,.565), 'warm':(.81,.565),
        'glazing':(.81,.515), 'windshield':(.81,.515),
        'boots':(.64,.565), 'strut':(.64,.565), 'dolly':(.64,.515),
        'spinner':(.64,.515), 'rudder':(.64,.515), 'alloy':(.64,.515),
        'boot_edge':(.64,.515)}
PANE_SPECULAR = {'tint':.26, 'quarter':.14, 'glazing':.325}
STAIN = PREFIX+'Exhaust'


def weather(m,p,key):
    scale,dark,light,dr = PATINA[key]
    rough = PALETTE[key][1]
    t = m.node_tree
    connect = t.links.new
    def add(kind,x,y):
        node = t.nodes.new('ShaderNode'+kind)
        node.location = (x,y)
        return node
    tex = add('TexCoord', -1100,240)
    grain = add('TexNoise', -905,245)
    grain.inputs['Scale'].default_value = scale
    grain.inputs['Detail'].default_value = 2.75
    grain.inputs['Roughness'].default_value = .61
    connect(tex.outputs['Object'],grain.inputs['Vector'])
    ramp = add('ValToRGB',-675,376)
    for a,q,c in zip(ramp.color_ramp.elements,(.328,.679),(dark,light)):
        a.position = q
        a.color = shared._linear('#'+c)
    connect(grain.outputs[0],ramp.inputs[0])
    albedo = ramp.outputs[0]
    r = add('MapRange',-625,20)
    for i,val in enumerate((.29,.711,rough-dr,rough+dr),1):
        r.inputs[i].default_value = val
    connect(grain.outputs[0],r.inputs[0])
    connect(r.outputs[0],p.inputs['Roughness'])
    if key in ('linen','warm'):
        # Sun fades up-facing panels faster than sheltered sides.
        z = add('SeparateXYZ',-865,-191)
        connect(tex.outputs['Normal'],z.inputs[0])
        top = add('MapRange',-622,-303)
        top.inputs[1].default_value = .06
        top.inputs[2].default_value = .923
        top.inputs[3].default_value = 0.
        top.inputs[4].default_value = .27
        connect(z.outputs[2],top.inputs[0])
        mix = add('MixRGB',-316,355)
        connect(top.outputs[0],mix.inputs[0])
        connect(albedo,mix.inputs[1])
        mix.inputs[2].default_value = shared._linear('#EAE7DB')
        albedo = mix.outputs[0]
    elif key=='blue':
        # Only cowl skins have this mask, where oil is carried aft of the stacks.
        attr = add('Attribute',-658,-272)
        attr.attribute_name = STAIN
        mix = add('MixRGB',-322,333)
        connect(attr.outputs['Fac'],mix.inputs[0])
        connect(albedo,mix.inputs[1])
        mix.inputs[2].default_value = shared._linear('#473C37')
        albedo = mix.outputs[0]
    connect(albedo,p.inputs['Base Color'])


def wiper_pivot(side,offset=.038):
    return hull(-3.968,side*WIPER[side][0],offset)


def blade_point(side,angle):
    return hull(-3.825,side*angle,.018)


def swept_glass(tree,p,side):
    """The glass past the parked blade's reach still carries fine windblown dust."""
    centre = wiper_pivot(side)
    edge = (Vector(blade_point(side,WIPER[side][1]))-Vector(centre)).length
    xyz = tree.nodes.new('ShaderNodeTexCoord')
    xyz.location = (-1045,56)
    pivot = tree.nodes.new('ShaderNodeVectorMath')
    pivot.operation = 'DISTANCE'
    pivot.location = (-824,99)
    pivot.inputs[1].default_value = centre
    tree.links.new(xyz.outputs['Object'],pivot.inputs[0])
    for channel,y,limits in (('Sheen Weight',160,(edge-.058,edge+.064,.207,.785)),
                             ('Roughness',-216,(edge-.051,edge+.060,.18,.378))):
        band = tree.nodes.new('ShaderNodeMapRange')
        band.location = (-590,y)
        if channel=='Sheen Weight':
            band.interpolation_type = 'SMOOTHERSTEP'
        for i,val in enumerate(limits,1):
            band.inputs[i].default_value = val
        tree.links.new(pivot.outputs['Value'],band.inputs[0])
        tree.links.new(band.outputs[0],p.inputs[channel])


def materials():
    result = {}
    for key,(color,rough,metal) in PALETTE.items():
        m = bpy.data.materials.new(PREFIX + key)
        m.use_nodes = True
        m.diffuse_color = shared._linear('#' + color)
        p = m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value = m.diffuse_color
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        if key in PANE_SPECULAR:
            p.inputs['Specular IOR Level'].default_value = PANE_SPECULAR[key]
        if key in POWDER:
            p.inputs['Sheen Weight'].default_value = POWDER[key]
            p.inputs['Sheen Tint'].default_value = shared._linear('#EFE4D5')
            p.inputs['Sheen Roughness'].default_value = .96
        if key in COAT:
            weight,polish = COAT[key]
            p.inputs['Coat Weight'].default_value = weight
            p.inputs['Coat Roughness'].default_value = polish
            p.inputs['Coat IOR'].default_value = 1.64
        if key in ('windshield','glazing'):
            swept_glass(m.node_tree,p,1 if key=='windshield' else -1)
        if key in PATINA:
            weather(m,p,key)
        result[key] = m
    return result


class Part:
    """Batch the static islands of each assembly. Keep independent material slots."""
    def __init__(self, name):
        self.name = PREFIX + name
        self.verts, self.faces, self.shade = [], [], []
        self.residue = None

    def face(self, indices, mat, smooth=False, reverse=False):
        self.faces.append(indices[::-1] if reverse else indices)
        self.shade.append((mat,smooth))

    def loft(self, rings, paint, reverse=False, smooth=True, caps=True):
        """Rings along the axis, looking CLOCKWISE from the last station."""
        n = len(rings[0])
        start = len(self.verts)
        for pts in rings:
            self.verts.extend(pts)
        def material(i,j):
            return paint(i,j) if callable(paint) else paint
        for i in range(len(rings)-1):
            a = start+i*n
            for j in range(n):
                b = a+(j+1)%n
                self.face((a+j, a+j+n, b+n, b), material(i,j), smooth, reverse)
        if caps:
            a = start+(len(rings)-1)*n
            self.face(tuple(range(start,start+n)),material(0,0),False,reverse)
            self.face(tuple(range(a,a+n)),material(len(rings)-2,0),False,not reverse)

    def rod(self, a,b,r,mat,n=10,end=None):
        d = (Vector(b)-Vector(a)).normalized()
        u = d.orthogonal().normalized()
        v = u.cross(d)
        rays = [u*cos(tau*j/n)+v*sin(tau*j/n) for j in range(n)]
        self.loft([[Vector(p)+s*e for e in rays] for p,s in ((a,r),(b,end or r))],mat)

    def block(self, center, size, mat):
        a,b,c = [l*.5 for l in size]
        x,y,z = center
        self.loft([[(x+i,y+j,z+k) for j,k in ((-b,c),(b,c),(b,-c),(-b,-c))]
                   for i in (-a,a)],mat,smooth=False)

    def finish(self, group, root, mats):
        data = bpy.data.meshes.new(self.name)
        data.from_pydata(self.verts,[],self.faces)
        slots = {}
        for face,(key,smooth) in zip(data.polygons,self.shade):
            if key not in slots:
                slots[key] = len(slots)
                data.materials.append(mats[key])
            face.material_index = slots[key]
            face.use_smooth = smooth
        if self.residue is not None:
            mask = data.attributes.new(STAIN,'FLOAT','POINT')
            for sample,value in zip(mask.data,self.residue):
                sample.value = value
        data.update()
        ob = bpy.data.objects.new(self.name,data)
        group.objects.link(ob)
        ob.parent = root
        return ob


def signed(q, power):
    return copysign(abs(q)**power,q)


# Half sections from crown to keel. The windscreen and side lights are part of
# the skin. The extra columns make the gasket and single narrow centre post.
POST, GASKET = 1.26, 2.44
ARCS = (0,POST,GASKET,4.4,9,16,23,30,37,44,49,52,54,55,56.2,58.5,61,65,69,73,
        77,80,82,83.1,88,94,98,100,104,110,112,120,131,142,153,164,172,180)
ANGLES = ARCS+tuple(360-a for a in ARCS[-2:0:-1])
# x, half-beam, keel, roof, sweep into front pillars
BODY = (
    (-5.20,.028,1.273,1.324,0),(-5.19,.081,1.225,1.373,0),
    (-5.147,.173,1.134,1.45,0),(-5.06,.272,1.03,1.518,0),
    (-4.906,.368,.947,1.575,0),(-4.882,.380,.935,1.583,0),
    (-4.662,.475,.855,1.638,0),(-4.228,.582,.772,1.71,.029),
    (-4.059,.63,.75,1.751,.098),(-3.971,.654,.732,1.779,.185),
    (-3.929,.665,.727,1.804,.242),(-3.897,.672,.722,1.832,.286),
    (-3.86,.678,.719,1.87,.311),(-3.749,.696,.713,1.985,.321),
    (-3.513,.73,.70,2.207,.305),(-3.287,.756,.694,2.397,.216),
    (-3.231,.761,.691,2.432,.195),(-3.197,.764,.69,2.453,.18),
    (-3.127,.768,.687,2.492,.145),(-3.024,.774,.684,2.531,.111),
    (-2.80,.781,.679,2.576,.041),(-2.483,.784,.676,2.596,.004),
    (-1.883,.786,.677,2.6,0),(-1.161,.785,.677,2.598,0),
    (-.612,.78,.685,2.585,0),(-.447,.775,.693,2.578,0),
    (.103,.754,.73,2.524,0),(.26,.74,.75,2.505,0),
    (.762,.679,.852,2.421,0),(1.3,.591,.991,2.307,0),
    (2.5,.411,1.257,2.116,0),(3.83,.247,1.499,1.961,0),
    (4.55,.175,1.601,1.898,0),(4.90,.113,1.671,1.856,0),
    (5.096,.028,1.751,1.797,0),
)
SIDE_LIGHTS = ((-3.024,-2.17),(-2.04,-1.36),(-1.158,-.537),(-.365,.206),(.369,.816))
FRONT = (-3.929,-3.197)


def ease(a,b,x):
    f = max(0,min(1,(x-a)/(b-a)))
    return f*f*(3-2*f)


def interpolate(rows,d):
    for a,b in zip(rows,rows[1:]):
        if d<=b[0]:
            t = (d-a[0])/(b[0]-a[0])
            return tuple(u*(1-t)+v*t for u,v in zip(a[1:],b[1:]))
    return rows[-1][1:]


def hull(x,a,offset=0.):
    w,b,t,s = interpolate(BODY,x)
    p = radians(a)
    # Flatter sides along the cabin. Bend the after windscreen pillar forward at
    # the sill so the side and front panes meet at a narrow, raked stile.
    e = .917-.139*ease(.34,.727,w)
    bow = signed(sin(p),e)
    up = signed(cos(p),e)
    sx = x+s*sin(p)**2
    sx -= .278*ease(-4.177,-2.944,x)*ease(-2.17,-3.024,x)*ease(52,86,abs(a))*ease(140,90,abs(a))
    y = w*abs(bow)
    z = (b+t)*.5+(t-b)*.5*up
    # The two windscreens were formed separately. Nearly flat, raked panes
    # meet at the centre post. Roll the fairing into the sides and brow.
    blend = ease(-4.34,FRONT[0],x)*ease(-2.37,FRONT[1],x)
    if blend and abs(a)<86:
        v = max(0.,min(1.,(x-FRONT[0])/(FRONT[1]-FRONT[0])))
        edge = radians(55.)
        u = min(1.,abs(bow)/sin(edge)**e)
        bend = .09*u*(1.-u)
        dx = (.349-.099*v)*u - bend - s*min(sin(p)**2,sin(edge)**2)
        dy = (.596-.035*v-w*sin(edge)**e)*u
        dz = 1.839+.54*v-t-.077*u+bend+(t-b)*.5*(1.-max(up,cos(edge)**e))
        k = blend*ease(86,55,abs(a))
        sx += k*dx
        y += k*dy
        z += k*dz
        # Recess the bezel along the pane normal, even at the post.
        sx -= .71*k*offset
    return (sx, copysign(y,a)+offset*bow, z+offset*up)


def window_corner(x,a,l,r,low,high,dist,arc):
    # Map the corner of each inset and its gasket onto concentric radii.
    u = 1.-min(x-l,r-x)/dist
    v = 1.-min(a-low,high-a)/arc
    if u>0 and v>0:
        q = 1.-max(u,v)/hypot(u,v)
        x += dist*u*q*(1 if x<(l+r)*.5 else -1)
        a += arc*v*q*(1 if a<(low+high)*.5 else -1)
    return x,a


def cabin():
    m = Part('Cabin')
    # Densify the actual window joints, not the unseen stretches of tail cone.
    xs = set(p[0] for p in BODY)
    for l,r in SIDE_LIGHTS:
        xs.update((l,l+.019,l+.063,r-.063,r-.019,r))
    xs = sorted(xs)
    def skin(x,angle):
        a = min(angle,360-angle)
        depth = 0
        if FRONT[0]<=x<=FRONT[1] and POST<=a<=55:
            if -3.897<=x<=-3.231 and GASKET<=a<=54:
                depth = -.009
            x,a = window_corner(x,a,*FRONT,POST,55,.093,6.2)
        for l,r in SIDE_LIGHTS:
            if l<=x<=r and 55<=a<=83.1:
                if min(x-l,r-x)>.018 and 56.2<=a<=82:
                    depth = -.008
                x,a = window_corner(x,a,l,r,55,83.1,.107,6.4)
                break
        return hull(x,a if angle<180 else -a,depth)
    def paint(i,j):
        x = (xs[i]+xs[i+1])*.5
        a = (ANGLES[j]+(ANGLES[j+1] if j+1<len(ANGLES) else 360))*.5
        a = min(a,360-a)
        if FRONT[0]<=x<=FRONT[1] and POST<a<55:
            if -3.897<x<-3.231 and GASKET<a<54:
                return 'windshield' if ANGLES[j]<180 else 'glazing'
            return 'seal'
        for l,r in SIDE_LIGHTS:
            if l<x<r and 55<a<83.1:
                if l+.019<x<r-.019 and 56.2<a<82:
                    return 'tint' if x>.3 or -1.2<x<-.5 else 'quarter'
                return 'seal'
        if x<-4.906:
            return 'warm' if a<110 else 'blue'
        if x<-4.882:
            return 'alloy'
        if a>112:
            return 'blue'
        if a>110:
            return 'alloy'
        return 'linen'
    m.loft([[skin(x,a) for a in ANGLES] for x in xs],paint)
    return m


def access():
    """Closed cabin and nose doors, latches and wipers set at the sills."""
    m = Part('Hardware')
    def seam(vertices,side,r=.008):
        for a,b in zip(vertices,vertices[1:]+vertices[:1]):
            m.rod(hull(a[0],a[1]*side,.002),hull(b[0],b[1]*side,.002),r,'seal',7)

    # Full height cabin door to starboard, narrower crew access opposite.
    for side,l,r in ((1,-1.251,-.449),(-1,-2.109,-1.264)):
        edge = [(l+.071,51),(r-.057,51),(r,54)]
        angles = (63,73,82,89,94,102,112,121,128)
        edge += [(r,a) for a in angles]
        edge += [(r-.058,131),(l+.082,131),(l,128)]
        edge += [(l,a) for a in angles[-2::-1]]
        edge.append((l,55))
        seam(edge,side,.009)
        for angle in (71,103):
            m.rod(hull(l,(angle-3)*side,.009),hull(l,(angle+3)*side,.009),.024,'strut')
        hinge = (r-.134,side*.791,1.464)
        m.rod(hinge,(r-.156,side*.823,1.46),.042,'grime')
        m.rod((r-.144,side*.822,1.46),(r-.32,side*.833,1.439),.021,'alloy')
    # Short bolted footstep on the passenger side. A light tread, not a ladder.
    for x in (-1.102,-.598):
        m.rod((x,.529,.93),(x,.826,.577),.024,'strut')
        m.rod((x,.454,.893),(x,.761,.582),.019,'cooled')
    m.block((-.846,.808,.575),(.596,.149,.043),'strut')
    m.block((-.846,.811,.598),(.561,.126,.012),'boots')
    # Top-opening nose baggage hatch, a modest worn lip and two dark catches.
    seam([(-4.75,61),(-4.65,53),(-4.11,54),(-4.061,59),(-4.04,72),(-4.032,84),
          (-4.032,94),(-4.106,99),(-4.59,104),(-4.75,102),(-4.75,90),(-4.75,75)],1,.005)
    for x in (-4.618,-4.198):
        m.rod(hull(x,96,-.012),hull(x,96,.012),.033,'cooled',10)
    for side in SIDES:
        # Fine blade and crank, following the sweep of each pane.
        end = hull(-3.803,side*26,.037)
        m.rod(wiper_pivot(side,-.018),wiper_pivot(side,.041),.032,'strut')
        m.rod(wiper_pivot(side),end,.016,'seal',8)
        m.rod(end,hull(-3.825,side*26,.019),.019,'boots',7)
        arc = (9,17,26,35,43,WIPER[side][1])
        for a,b in zip(arc,arc[1:]):
            m.rod(blade_point(side,a),blade_point(side,b),.012,'seal',7)

    # Swept dorsal antenna, just above the shoulder.
    def antenna(z,x,w,d):
        return [(x+w*cos(tau*j/12),.032+d*sin(tau*j/12),z) for j in range(12)]
    m.loft([antenna(2.527,-2.321,.108,.042),antenna(2.633,-2.313,.109,.038),
            antenna(2.646,-2.312,.074,.024),antenna(2.87,-2.152,.052,.016),
            antenna(2.896,-2.136,.032,.013)], lambda i,j:'alloy' if i==0 else 'linen',reverse=True)
    # Ventral fairing and a pitot on the opposite cheek from the forward hatch.
    m.rod((1.64,0,1.18),(2.08,0,1.134),.156,'blue',12,end=.092)
    p = hull(-4.223,-93,-.011)
    m.rod(p,(-4.301,-.765,1.197),.037,'strut',10,end=.033)
    m.rod((-4.283,-.765,1.197),(-4.702,-.782,1.203),.024,'alloy',10,end=.014)
    return m


# Semispan or fin height, leading edge, chord, baseline, thickness/chord.
MAIN_FOIL = ((.402,-1.879,2.339,2.412,.162),(.762,-1.784,2.223,2.422,.153),
             (1.1,-1.74,2.15,2.432,.147),(2.2,-1.61,1.996,2.451,.14),
             (4.0,-1.36,1.626,2.52,.128),(6.48,-1.012,1.119,2.62,.112),
             (6.68,-.971,1.056,2.627,.112),(6.813,-.894,.929,2.638,.109),
             (6.872,-.819,.776,2.639,.096),(6.90,-.695,.515,2.637,.054))
# The high-set fixed stabilizer ends just forward of the rudder hinge.
STAB = ((.024,3.243,1.447,3.158,.111),(.31,3.397,1.29,3.162,.107),
        (2.277,3.944,.743,3.252,.102),(2.401,3.98,.688,3.257,.091),
        (2.484,4.064,.543,3.26,.079),(2.511,4.138,.374,3.261,.049))
FIN = ((1.79,2.19,2.811,0,.087),(2.046,2.757,2.27,0,.094),
       (2.192,3.096,1.959,0,.105),(2.31,3.234,1.847,0,.103),
       (3.345,4.024,1.158,0,.105),(3.45,4.14,1.06,0,.101),
       (3.52,4.243,.911,0,.092),(3.547,4.366,.609,0,.085),
       (3.55,4.51,.341,0,.057))
FLAP_HINGES = (1.02, 1.727, 2.775, 3.978)
AILERON_HINGES = (4.414, 5.454, 6.359)
RUDDER_HINGES = (2.216,2.803,3.325)


def foil(m, stations, side, kind, cuts):
    """Finite trailing edges, rounded caps, slight washout and recessed hinge lines."""
    fin = kind=='fin'
    wing = kind=='main'
    a,b = (.747,.755) if wing else (.664,.678)
    samples = [(1-cos(pi*i/WING_STEPS))*.5 for i in range(WING_STEPS+1)]
    samples = sorted(samples+[a,b])
    chord = [(t,1) for t in samples]+[(t,-1) for t in samples[:0:-1]]
    def ring(d):
        x,c,h,r = interpolate(stations,d)
        out = []
        for t,sgn in chord:
            th = 5*r*(.2969*t**.5-.126*t-.3516*t*t+.2843*t**3-.1015*t**4)
            if a<=t<=b:
                th *= .90
            off = 0.
            if wing:
                off = .069*t*(1-t)-(.039-.019*ease(2.2,6.79,d))*t
            elif not fin:
                off = -.019*t-.078*max(t-b,0.)
            else:
                off = -.095*max(t-b,0.)      # rudder slightly off centre
            z = h+c*(sgn*th+off)
            out.append((x+c*t,z,d) if fin else (x+c*t,side*d,z))
        return out
    spans = sorted(set(s[0] for s in stations).union(cuts))
    def paint(i,j):
        d = (spans[i]+spans[i+1])*.5
        t = (chord[j][0]+chord[(j+1)%len(chord)][0])*.5
        inside = (wing and .84<d<6.58) or (fin and 1.982<d<3.464) or (
                  kind=='stab' and .339<d<2.48)
        if inside and a<t<b:
            return 'seal'
        if fin and t>=b and d<3.461:
            return 'rudder'
        if wing and 4.214<d<4.231 and t>=a:
            return 'seal'
        if wing and 6.484<d<6.579:
            return 'alloy'
        if wing and 5.4<d<6.48 and t>=a and side<0:
            return 'warm'
        if t<.063:
            if wing and 2.744<d<6.485:
                return 'boot_edge' if not (side>0 and 4.923<d<5.63) else 'alloy'
            return 'alloy'
        return 'linen'
    m.loft([ring(d) for d in spans],paint,side==1 and not fin)


def wing(side):
    m = Part('Wing.'+('R' if side>0 else 'L'))
    foil(m,MAIN_FOIL,side,'main',(.84,1.89,2.744,3.61,4.214,4.231,4.923,5.4,5.63,6.58))
    for d in FLAP_HINGES+AILERON_HINGES:
        x,c,h,r = interpolate(MAIN_FOIL,d)
        y = side*d
        # Hinges sit under the trailing edge, bigger inboard at the flaps.
        z = h-c*(.046-.013*ease(2.2,6.79,d))
        size = .048 if d<4.21 else .032
        m.rod((x+c*.601,y,z),(x+c*.836,y,z-.029),size,'alloy',9,end=size*.64)
        m.rod((x+c*.764,y-.05,z-.033),(x+c*.764,y+.05,z-.033),size*.63,'grime',8)
    # Short underwing probe out past the arc of the screw on the port side.
    if side<0:
        m.rod((-1.145,-4.739,2.514),(-1.391,-4.739,2.321),.03,'strut',10)
        m.rod((-1.386,-4.739,2.321),(-1.791,-4.739,2.321),.022,'alloy',10,end=.012)
    return m


def tail():
    m = Part('Empennage')
    for s in SIDES:
        foil(m,STAB,s,'stab',(.339,1.02,1.84,2.48))
    foil(m,FIN,1,'fin',(1.982,2.852,3.06,3.158,3.246,3.464))
    # Pressed saddle at the spar. It stops short of the elevator roots.
    m.loft([[(x,w*sin(tau*j/16),3.145+h*cos(tau*j/16)) for j in range(16)]
            for x,w,h in ((3.159,.019,.023),(3.23,.075,.071),(3.45,.116,.115),
                          (3.84,.122,.148),(4.11,.10,.128),(4.39,.07,.099),
                          (4.61,.047,.043))], 'linen')
    for d in RUDDER_HINGES:
        x,c,h,r = interpolate(FIN,d)
        m.rod((x+c*.668,0,d-.041),(x+c*.668,0,d+.044),r*c*.41,'strut')
    # Radio aerial pair on insulators below the stabilizer.
    for q in SIDES:
        m.rod((4.109,q*.031,2.791),(4.109,q*.123,2.791),.035,'boots',10)
        m.rod((4.109,q*.109,2.791),(4.466,q*.529,2.797),.013,'strut',7,end=.008)
    return m


def inlet(m,y,z,width,height,tilt=0.,chin=False):
    """Rolled oval front intake. A recessed dark blocking plate closes the throat."""
    def ring(x,r):
        out = []
        for j in range(INTAKE_SIDES):
            a = tau*j/INTAKE_SIDES
            u = width*r*signed(sin(a),.627)
            v = height*r*signed(cos(a),.627)
            out.append((x, y+u, z+v+u*tilt))
        return out
    offset = .006 if chin else 0.
    m.loft([ring(x+offset,r) for x,r in
            ((-2.792,1.16),(-2.912,1.04),(-2.932,.992),(-2.937,.932),(-2.927,.859),
             (-2.895,.75),(-2.89,.714))],
           lambda i,j:('blue' if chin else 'linen','linen','alloy','alloy','cooled','seal')[i],
           reverse=True)


def motor(side):
    y = side*ENGINE_Y
    m = Part('Powerplant.'+('R' if side>0 else 'L'))
    # Offset the outlet to inboard. Streaky oil reaches back to the vent doors.
    sections = [(-2.875,.354,1.847,2.409),(-2.859,.384,1.817,2.444),
                (-2.754,.448,1.768,2.49),(-2.63,.461,1.744,2.51),
                (-2.61,.46,1.74,2.512),(-2.29,.472,1.692,2.547),
                (-2.086,.473,1.674,2.569),(-2.07,.472,1.673,2.571),
                (-1.91,.468,1.659,2.589),(-1.704,.46,1.658,2.61),
                (-1.577,.451,1.664,2.62),(-1.56,.443,1.672,2.615),
                (-1.34,.441,1.69,2.619),(-.83,.398,1.74,2.6),
                (-.29,.314,1.814,2.54),(.13,.224,2.041,2.469),
                (.36,.142,2.231,2.432),(.468,.056,2.32,2.397)]
    def ring(x,w,b,t):
        return [(x,y+w*signed(sin(a),.778),(t+b)*.5+(t-b)*.5*signed(cos(a),.778))
                for a in (tau*j/COWL_SIDES for j in range(COWL_SIDES))]
    def paint(i,j):
        a = (j+.5)/COWL_SIDES
        # Map the stains to the same side as the pipes.
        d = (a-.5)*side
        if i in (3,6,10):
            return 'seal' if i==10 else 'alloy'
        if abs(d)<.204:
            return 'blue'
        return 'warm' if side>0 and i<10 else 'linen'
    m.loft([ring(*s) for s in sections],paint)
    # Every cowl ring has points on the underside. Roll the plume out in the
    # slipstream, with slightly different widths and penetration at the two pipes.
    plume = []
    for x,*_ in sections:
        u = ease(-2.09,-.37,x)
        spread = .025+.076*u
        centre = .063+.011*side+.049*u
        deposit = ease(-2.16,-1.938,x)*ease(-.23,-1.84,x)
        for j in range(COWL_SIDES):
            angle = (j/COWL_SIDES-.5)*side
            dry = .89+.077*cos(j*7.71+side*15.88*x)
            plume.append(dry*deposit*ease(spread,0.,abs(angle-centre)))
    m.residue = plume
    for q in SIDES:
        inlet(m,y+.262*q,HUB_Z+.046,.14,.104,-.15*q)
    inlet(m,y,1.887,.146,.066,chin=True)
    # A short raked stack and the return lip of the dark hollow outlet.
    m.rod((-2.16,y-side*.195,1.822),(-2.075,y-side*.229,1.614),.071,'cooled',14)
    m.rod((-2.104,y-side*.226,1.645),(-1.781,y-side*.264,1.524),.066,'cooled',14,end=.062)
    m.rod((-1.815,y-side*.261,1.536),(-1.776,y-side*.264,1.521),.058,'shadow',14)
    # Narrow blister below the aft cowl, with a rolled lip at the gear opening.
    # Its outside cheek covers the hinge at the head of the formed door.
    m.loft([[(x,y+side*o+w*signed(sin(tau*j/24),.72),
              z+h*signed(cos(tau*j/24),.68)) for j in range(24)]
            for x,o,z,w,h in ((-1.54,0.,1.834,.119,.113),(-1.33,0.,1.806,.209,.154),
                              (-1.156,.009,1.82,.26,.2),(-.922,.018,1.83,.292,.216),
                              (-.879,.018,1.839,.293,.218),(-.694,.027,1.892,.294,.243),
                              (-.42,.04,1.962,.288,.235),(-.136,.039,2.048,.24,.179),
                              (.073,.017,2.15,.143,.103),(.205,0.,2.227,.056,.03))],
           lambda i,j:'alloy' if i==3 else ('shadow' if 4<=i<=6 and 9<=j<15 else 'blue'))
    return m


def propeller(side):
    """Two twisted, tapered blades with a little bare alloy left at the tips."""
    m = Part('Propeller.'+('R' if side>0 else 'L'))
    y = side*ENGINE_Y
    m.rod((-3.141,y,HUB_Z),(-2.847,y,HUB_Z),.144,'seal',18)
    m.loft([[(u,y+r*sin(tau*j/24),HUB_Z+r*cos(tau*j/24)) for j in range(24)]
            for u,r in ((-3.447,.011),(-3.439,.043),(-3.401,.088),(-3.295,.153),
                        (-3.185,.178),(-3.089,.181),(-3.062,.181),(-3.048,.179),
                        (-3.009,.178),(-2.995,.171))],
           lambda i,j:'seal' if i==6 else 'spinner')
    for i in range(BLADE_COUNT):
        a = radians(PROP_ANGLES[side])+i*tau/BLADE_COUNT
        # Distance from hub, chord, thickness, pitch, lateral offset from radial.
        def ring(d,w,h,p,o):
            out = []
            b = radians(p)
            for j in range(BLADE_SIDES):
                t = tau*j/BLADE_SIDES
                u = h*.5*cos(t)
                v = -w*.5*sin(t)
                dx = u*cos(b)-v*sin(b)
                dy = u*sin(b)+v*cos(b)+o
                out.append((-3.117+dx,y+d*sin(a)+dy*cos(a),HUB_Z+d*cos(a)-dy*sin(a)))
            return out
        sections = [(.131,.071,.075,46,0),(.195,.083,.078,46,0),(.24,.084,.07,43,0),
                    (.304,.119,.046,35,.004),(.427,.149,.033,29,.011),
                    (.665,.159,.022,21,.015),(.866,.139,.017,16,.022),
                    (.97,.119,.014,14,.027),(1.035,.107,.012,12,.031),
                    (1.068,.076,.009,11,.037),(1.078,.034,.006,10,.041)]
        def color(row,j):
            if row<=1:
                return 'cooled'
            if row>=7:
                return 'alloy'
            return 'boots'
        m.loft([ring(*s) for s in sections],color)
    return m


def wheel(m,x,y,r,w,small=False):
    """Load at the contact patch, two or three dust-filled channels in the tread."""
    z = r*LOAD
    n = DOLLY_SIDES if small else TYRE_SIDES

    def rim(d,h):
        pts = []
        for i in range(n):
            a = tau*i/n
            height = z+r*h*cos(a)
            load = max(0,1-max(0,height)/(.38*r))
            pts.append((x+r*h*sin(a),y+w*d*(1+load**2*.095),
                        max(-.001,height)))
        return pts

    # Rolled lip, tyre wall and a paler worn shoulder. Same rubber at all axles.
    shoulder = [(-.475,.45),(-.507,.666),(-.49,.808),(-.426,.929),(-.331,.986)]
    bead = [(-.46,.1),(-.47,.343),(-.51,.42),(-.515,.464)]
    groove = [(-.25,.995),(0,1.),(.25,.995)] if small else [
        (-.248,.994),(-.19,.998),(-.173,.958),(-.139,.958),(-.125,.999),
        (.125,.999),(.139,.958),(.173,.958),(.19,.998),(.248,.994)]
    near = bead+shoulder
    row = near+groove+[(-d,h) for d,h in reversed(near)]
    def paint(i,j):
        edge = min(i,len(row)-i-2)
        if edge<4:
            return ('seal','strut','alloy','dolly')[edge]
        if edge>=7 and (small or edge not in (10,11,12)):
            return 'dust'
        return 'tyre'
    m.loft([rim(*s) for s in row],paint,True)
    m.rod((x,y-w*.60,z),(x,y+w*.60,z),r*.196,'cooled',14)
    m.rod((x,y-w*.698,z),(x,y+w*.698,z),r*.11,'strut',10)


def gear(index):
    """Telescoping oleos, forks, torque links and the drag strut into each nacelle."""
    m = Part('Gear.'+('N','L','R')[index])
    x,y,r,w = AXLES[index]
    z = LOAD*r
    s = 1 if y>0 else -1
    wheel(m,x,y,r,w)

    # The fork moves with the wheel. Lower arms wrap over the shoulders.
    leg_r = .065 if index else .059
    ankle = z+r+.098
    for q in SIDES:
        a = (x,y+q*w*.629,z)
        b = (x-.04,y+q*w*.627,z+r*.73)
        c = (x-.073,y+q*w*.461,z+r+.04)
        d = (x-.076,y,ankle)
        for f,t in ((a,b),(b,c),(c,d)):
            m.rod(f,t,leg_r*.548,'strut',9,end=leg_r*.672)
        m.rod((a[0],a[1]-w*.14,z),(a[0],a[1]+w*.14,z),leg_r*.903,'strut')
    if not index:
        m.rod((x-.067,y-.11,z+r+.051),(x-.067,y+.11,z+r+.051),.032,'strut')
        # A little steering left in the wheel when the machine came to rest.
        yaw_points(m,0,x,y,NOSE_STEER)
    start = (x-.076,y,ankle-.033)
    if index:
        top = (x-.298,y+s*.148,1.873)
    else:
        top = (x-.148,y,.812)
    stem = Vector(top)-Vector(start)
    at = lambda t: Vector(start)+stem*t
    for u,v,r1,r2,metal in ((0,.083,1.38,1.33,'strut'),(.072,.35,.87,.87,'alloy'),
                             (.33,1,1.19,1.51,'strut'),(.33,.39,1.37,1.36,'cooled'),
                             (.71,.79,1.48,1.48,'alloy')):
        m.rod(at(u),at(v),leg_r*r1,metal,12,end=leg_r*r2)
    elbow = at(.207)+Vector((-.148 if index else -.094,0,0))
    for p in (at(.024),at(.415)):
        for j in SIDES:
            m.rod(elbow+Vector((0,j*.031,0)),p+Vector((0,j*.037,0)),.018,'dolly',7)
    m.rod((elbow.x,elbow.y-.064,elbow.z),(elbow.x,elbow.y+.064,elbow.z),.027,'alloy')
    if not index:
        m.rod(at(.587),(x+.178,.106,.703),.023,'cooled',8)
        # Curved lips of the nose gear well.
        for q in SIDES:
            m.rod((x-.415,q*.119,.752),(x+.228,q*.134,.671),.042,'alloy',10,end=.067)
        return m

    joint = (x-.635,y-s*.084,1.378)
    m.rod(at(.431),joint,.046,'strut',10,end=.049)
    for q in SIDES:
        m.rod(joint,(x-1.019,y+q*.269,1.823),.038,'strut')
    m.rod((joint[0],joint[1]-.077,joint[2]),(joint[0],joint[1]+.077,joint[2]),.061,'cooled')
    # Retraction jack and brake hose, with the service loop around the slider.
    m.rod(at(.615),(x-.498,y-s*.209,1.792),.034,'cooled')
    hose = [at(.87),at(.58)+Vector((0,s*.10,0)),at(.376)+Vector((-.025,s*.102,0)),
            at(.25)+Vector((.056,s*.149,0)),at(.18)+Vector((.115,s*.178,0)),
            at(.106)+Vector((.112,s*.163,0)),Vector((x+.046,y+s*.122,z+r*.88)),
            Vector((x+.025,y+s*.127,z+r*.59)),Vector((x,y+s*.12,z))]
    for a,b in zip(hose,hose[1:]):
        m.rod(a,b,.013,'seal',6)
    # A folded leading edge turns into the airflow, partly shielding the leg.
    def door_ring(t, width, angle):
        c = at(t)
        return [(c.x+.04+u*width,c.y+s*(.143+width*d+angle*u),c.z)
                for u,d in ((-.562,-.145),(-.551,-.073),(-.48,.009),(-.343,.062),
                            (.173,.049),(.447,.013),(.486,-.021),(.442,-.042),
                            (-.353,.004),(-.456,-.028),(-.526,-.14))]
    m.loft([door_ring(.248,.12,.004),door_ring(.263,.20,.007),
            door_ring(.305,.258,.013),door_ring(.522,.346,.019),
            door_ring(.874,.424,.016),door_ring(1.10,.37,-.012)],
           lambda i,j:'alloy' if j in (0,1,2,5) else ('linen' if j<=4 else 'blue'),reverse=s<0)
    for t in (.393,.705):
        m.rod(at(t),at(t)+Vector((.023,s*.136,0)),.025,'cooled')
    return m


def yaw_points(m, first, cx,cy,angle):
    """Rotate just the islands appended since first, about a vertical pin."""
    a = radians(angle)
    m.verts[first:] = [(cx+(x-cx)*cos(a)-(y-cy)*sin(a), cy+(x-cx)*sin(a)+(y-cy)*cos(a),z)
                       for x,y,z in m.verts[first:]]


def draw_gear(m):
    # Folding drawbar. The forged eye lies flat, the axle roller runs behind it.
    for s in SIDES:
        m.rod((-1.03,s*.268,.247),(-1.735,s*.028,.042),.032,'dolly')
        m.block((-.93,s*.268,.244),(.243,.064,.092),'cooled')
        m.rod((-1.04,s*.31,.248),(-1.04,s*.35,.248),.032,'alloy',8)
    m.rod((-1.04,-.328,.248),(-1.04,.328,.248),.046,'cooled',10)
    m.rod((-1.67,0,.06),(-1.804,0,.024),.037,'strut',10,end=.023)
    eye = [(-1.89+.099*cos(i*tau/20),.079*sin(i*tau/20),.0235) for i in range(20)]
    for p,q in zip(eye,eye[1:]+eye[:1]):
        m.rod(p,q,.024,'worn',8)


def side_rail(m, side):
    # One front corner struck hard enough to fold the return, down and in.
    # Non-uniform little stretches of the rolled bead reveal oxidised metal.
    def ring(x,dent):
        edge = [(-.028,.053),(.02,.053),(.028,.044),(.028,-.046),
                (.021,-.053),(-.028,-.053)]
        return [(x,side*(.534+dy-dent*(.51+dz*8)),.414+dz-dent*(.55+6*dz))
                for dy,dz in edge]
    def paint(i,j):
        if side>0 and i in (0,1,2,3):
            if j==2 or (i in (0,1) and j==1):
                return 'worn'
            if j<2 or j==3:
                return 'alloy'
        if j==1 and i in (4,6,8):
            return 'strut'
        return 'dolly'
    sample = [(-1.087,.019),(-1.052,.032),(-1.00,.024),(-.93,.004),
              (-.881,0),(-.64,0),(-.52,0),(-.28,0),(-.09,0),
              (.51,0),(.963,0),(1.078,0)]
    m.loft([ring(x,dent if side>0 else 0) for x,dent in sample],paint,side<0,smooth=False)
    m.rod((-.871,side*.532,.456),(1.051,side*.532,.456),.023,'alloy',9)
    if side>0:
        m.rod((-.881,.528,.498),(.96,.528,.498),.029,'dolly',8)
        m.block((.036,.531,.476),(1.868,.041,.072),'dolly')
    else:
        # Pressed luggage stop with a rolled edge sagging between the hinges.
        def fold(x,z):
            return [(x,-.552+y,.44+v*z) for y,v in
                    ((-.018,0),(-.021,.79),(-.008,.96),(.017,1.),
                     (.033,.93),(.027,.83),(.013,.76),(.01,0))]
        heights = ((-1.011,.117),(-.948,.177),(-.774,.183),(-.385,.179),
                   (.354,.171),(.59,.16),(.768,.18),(.935,.179),(1.02,.12))
        m.loft([fold(x,h) for x,h in heights],
               lambda i,j:'strut' if j==2 else 'dolly',smooth=False)
        for x in (-.73,.638):
            m.rod((x-.079,-.512,.467),(x+.079,-.512,.467),.026,'cooled',8)
    # A pair of old riveted pockets showing below the rub rail.
    for x in (-.61,.47):
        m.block((x,side*.56,.395),(.093,.038,.116),'dolly')
        m.rod((x,side*.577,.416),(x,side*.588,.416),.019,'cooled',7)


def end_rails(m,side):
    # Headboard kinked down at the same corner as the damaged side rail.
    s = side
    front = s<0
    for q in SIDES:
        bent = front and q>0
        h = (.765 if bent else .817) if front else .69
        x = s*(1.034 if bent else 1.091)
        m.rod((s*1.047,q*.488,.395),(x,q*.489,h),.028,'dolly')
        m.rod((s*.88,q*.53,.392),(s*1.055,q*.51,.525),.029,'cooled')
    if front:
        m.rod((-1.091,-.503,.817),(-1.091,.29,.812),.03,'dolly')
        m.rod((-1.092,.276,.812),(-1.031,.50,.763),.032,'worn')
    else:
        m.rod((1.091,-.504,.69),(1.091,.505,.69),.027,'dolly')
    m.block((s*1.066,0,.533),(.039,1.009,.147),'dolly')
    m.rod((s*1.064,-.48,.60),(s*1.064,.481,.60),.026,'strut')


def dolly():
    """Empty baggage platform, turned front truck and low headboards."""
    m = Part('Dolly')
    for s in SIDES:
        m.block((0,s*.359,.366),(2.18,.064,.085),'cooled')
        m.block((s*1.067,0,.401),(.079,1.06,.123),'dolly')
        m.block((s*.781,0,.364),(.103,1.036,.088),'cooled')
        for j in SIDES:
            m.block((s*1.053,.405*j,.373),(.147,.132,.076),'boots')
        side_rail(m,s)
        end_rails(m,s)
    for i in range(DECK_SLATS):
        m.block((.006,(i-(DECK_SLATS-1)*.5)/DECK_SLATS,.427+sin(i*3.75)*.003),
                (2.047,.98/DECK_SLATS,.047),'worn' if i==1 else 'plank')
    for s in SIDES:
        pin = s*.747
        m.rod((pin,0,.254),(pin,0,.332),.147,'cooled',18)
        first = len(m.verts)
        for q in SIDES:
            wheel(m,pin,.485*q,.159,.116,True)
            m.block((pin,q*.27,.221),(.205,.078,.112),'cooled')
            m.rod((pin-.171,q*.265,.263),(pin+.171,q*.265,.263),.021,'worn',8)
        m.rod((pin,-.47,.147),(pin,.47,.147),.053,'cooled')
        m.block((pin,0,.277),(.18,.822,.063),'dolly')
        if s<0:
            draw_gear(m)
            yaw_points(m,first,pin,0.,DRAW_ANGLE)
    yaw_points(m,0,0.,0.,DOLLY[2])
    m.verts = [(x*DOLLY_SCALE+DOLLY[0],y*DOLLY_SCALE+DOLLY[1],z*DOLLY_SCALE)
               for x,y,z in m.verts]
    return m


def build():
    group = bpy.data.collections.new('VISITOR')
    bpy.context.scene.collection.children.link(group)
    root = bpy.data.objects.new(PREFIX+'Stand',None)
    group.objects.link(root)
    root.location = base.at(*base.VISITOR)
    root.rotation_euler.z = base.VISITOR_YAW
    root.scale = [a/b for a,b in zip(base.VISITOR_SIZE,DESIGN)]
    mats = materials()
    parts = [cabin(), access(), tail(), dolly()]
    for s in SIDES:
        parts.extend([wing(s),motor(s),propeller(s)])
    for i in range(len(AXLES)):
        parts.append(gear(i))
    for part in parts:
        part.finish(group,root,mats)
