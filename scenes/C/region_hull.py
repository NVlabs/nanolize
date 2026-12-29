"""001 • C • Skin behind the entry door, experiment deck and fin.

The painted pressure vessel and active equipment belong to the supplied model.
Keep the complete numbered row in each BASE Windows mesh, all motion physical
(light, occlusion and reflected world). All distances below are local metres.
"""
from math import sin, cos, pi, tau, sqrt, ceil, hypot
from random import Random
import bpy
from mathutils import Vector
import base as B
import shared

SEED = 19730630
SIDES = (-1, 1)
PANES_PER_SIDE = len(B.WINDOW_X)
BAYS = (0, 13, 22, 36)             # reflectance steps along the test cabin
STOCK = (('#587888', .077), ('#384F5B', .145), ('#5F6868', .106), ('#2B4D66', .082))
PANE_SPACING = .027              # apparent depth behind the outer sheet
RACK_DEPTH = .153
MARKERS = (0, 8)
ABERDEEN = 30.408
BACKED = {2: '#36424A', 6: '#59646B', 9: '#293645', 13: '#576775',
          18: '#514D47', 24: '#223746', 29: '#576870', 34: '#213343', 37: '#324A55'}
# Cross sections of equipment glimpsed behind the cabin liner. Local edge
# and top of the nearest case in metres from the pane centre, return strength.
# Port is staggered one window forward and leaves Aberdeen unobstructed.
CASES = {1: (.038,-.092,.56), 5: (-.055,.088,.44), 6: (-.20,.088,.58),
         10: (.03,.014,.60), 13: (-.077,.178,.66), 14: (-.19,.178,.38),
         18: (-.092,.063,.36), 19: (-.187,.063,.51), 23: (-.044,-.026,.73),
         28: (-.078,.145,.40), 29: (-.196,.145,.68), 31: (-.009,.054,.53),
         34: (.003,.174,.71), 35: (-.21,.174,.35), 38: (-.063,.032,.59)}
PATCHES = {(1, 0): '#D75450', (1, 26): '#9E1E32'}
EXITS = ((-1, 25), (1, 25), (1, 32))
AIRBRAKE = (48.50, .052, 1.226, .535)
R = B.DIAMETER/2
DOOR_PAIRS = 2
BAY_START = 13.844
BAY_END = 18.87
BAY_HALF_ANGLE = .3242
FIN_ROOT = (42.907, 54.849, 172, 18)
ROOT_LAP = 6                     # upper return of the root fairing
FIN_NOSE_WIDTH = .29             # chordwise, swept leading edge
RUDDER_BREAK = 3.973
HINGE_AT_FIVE, HINGE_SLOPE = 52.054, -.019
HINGE_X = HINGE_AT_FIVE + HINGE_SLOPE*(RUDDER_BREAK-5.)
# Chord station, half-height and stand-off of the pressed cover over the
# split rudder. Ease the trailing third down to the two short pale returns.
COVER = (
    (51.100,.006,.002), (51.164,.018,.009), (51.294,.036,.024),
    (51.503,.061,.049), (51.767,.084,.084), (51.933,.094,.103),
    (52.033,.097,.109), (HINGE_X-.020,.097,.110), (HINGE_X-.012,.095,.107),
    (HINGE_X-.008,.090,.093), (HINGE_X+.009,.088,.092),
    (HINGE_X+.015,.093,.105), (HINGE_X+.023,.094,.108),
    (52.244,.090,.105), (52.428,.078,.091), (52.578,.061,.077),
    (52.610,.056,.073), (52.663,.050,.070), (52.836,.043,.059),
    (53.073,.035,.041), (53.197,.032,.034), (53.235,.028,.029),
    (53.245,.024,.020), (53.253,.016,.003))
COVER_N = 24
RETURN_GAP = .085
BLADE_N = 28
# Height above skin, leading and trailing x offsets, half-thickness.
BLADE_PROFILE = (
    (-.016,-.175,.357,.038), (.024,-.111,.337,.038), (.043,-.082,.282,.037),
    (.059,-.057,.263,.034), (.075,-.034,.246,.033), (.099,.000,.243,.032),
    (.123,.036,.247,.032), (.161,.091,.273,.031), (.188,.130,.318,.031),
    (.208,.159,.356,.031), (.219,.175,.420,.030), (.225,.183,.478,.029),
    (.233,.195,.52,.027), (.246,.213,.539,.026), (.26,.232,.535,.025),
    (.272,.251,.521,.022), (.281,.269,.479,.017), (.283,.298,.453,.010))
SKID_WIDTH = .325
SKID_X = (51.44, 53.54)             # outline of folded shoe, inferred
SECTIONS = (12.375, 15.58, 18.78, 22., 25.19, 28.39, 31.58, 34.79,
            37.98, 41.18, 44.38, 46.51, 48.62, 51., 53.27)
ROOF_RUNS = ((SECTIONS[0], SECTIONS[2], .217, .0035),
             (SECTIONS[4], SECTIONS[10], .217, .005))
# Partial runs at the scarf returns. Frame, offset, angle, count, pitch.
RIVET_RUNS = ((0,.024,.054,6,.070), (0,-.024,.194,3,.07), (0,.026,.619,5,.069),
              (0,-.026,.827,4,.065), (0,.024,1.056,3,.06), (0,.026,1.633,5,.061),
              (1,-.022,.182,5,.070), (1,-.025,.81,7,.059), (1,.026,1.012,2,.061))
CROWN_ZONES = ((16., 3.15), (26.6, 4.5), (37.1, 6.4))


def part(name, i=0):
    return B.part(name + (('.%03d' % i) if i else ''))


def bind(ob, m, slot=0):
    ob.data.materials[slot] = m


def set_in(m, key, value):
    t = m.node_tree
    socket = t.nodes.get('Principled BSDF').inputs[key]
    for l in list(socket.links):
        t.links.remove(l)
    if hasattr(value, 'node'):
        t.links.new(value, socket)
    else:
        socket.default_value = value


def finish(name, kind, rgb=None, rough=None, metal=None, coat=None):
    m = shared.finish(kind, 'HULL_' + name)
    if rgb:
        m.diffuse_color = shared._linear(rgb)
        set_in(m, 'Base Color', tuple(m.diffuse_color))
    for key, value in (('Roughness', rough), ('Metallic', metal), ('Coat Weight', coat)):
        if value is not None:
            set_in(m, key, value)
    return m


class Graph:
    """Small set of shader operations. Object space is the pressure body datum."""
    def __init__(self, m):
        self.m = m
        self.t = m.node_tree
        self.pos = self.node('TexCoord').outputs['Object']
        self.x, self.y, self.z = self.node('SeparateXYZ', self.pos).outputs

    def node(self, kind, *params, **kw):
        n = self.t.nodes.new('ShaderNode' + kind)
        for key, value in kw.items():
            setattr(n, key, value)
        for i, v in enumerate(params):
            if v is None:
                continue
            if hasattr(v, 'node'):
                self.t.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n

    def calc(self, op, *args):
        return self.node('Math', *args, operation=op).outputs[0]

    def add(self, a, b):
        return self.calc('ADD', a, b)

    def mul(self, a, b):
        return self.calc('MULTIPLY', a, b)

    def smooth(self, a, lo, hi, v=0., w=1.):
        return self.node('MapRange', a, lo, hi, v, w,
                         interpolation_type='SMOOTHERSTEP').outputs[0]

    def bell(self, a, centre, width):
        v = self.calc('ABSOLUTE', self.add(a, -centre))
        return self.smooth(v, width*.12, width, 1., 0.)

    def noise(self, factors, detail=3., label=''):
        q = self.node('VectorMath', self.pos, factors, operation='MULTIPLY').outputs[0]
        n = self.node('TexNoise', q, None, 1., detail, .54, label=label)
        return n.outputs['Fac']

    def tint(self, s, color):
        return self.node('MixRGB', s, tuple(self.m.diffuse_color),
                         shared._linear(color)).outputs[0]

    def set(self, key, value):
        set_in(self.m, key, value)


class Batch:
    """Batched local ribbons and lands. Face order follows the parametric patch."""
    def __init__(self):
        self.v, self.f, self.slots, self.indices, self.smooth = [], [], [], [], []

    def loop(self, points):
        off = len(self.v)
        self.v.extend(points)
        return list(range(off, len(self.v)))

    def face(self, v, m, direction=1, smooth=True):
        if m not in self.slots:
            self.slots.append(m)
        self.indices.append(self.slots.index(m))
        self.f.append(tuple(v[::direction]))
        self.smooth.append(smooth)

    def bridge(self, a, b, m, direction=1, closed=True, smooth=True):
        if len(a) != len(b):
            raise ValueError('Mismatched outlines')
        for j in range(0 if closed else 1, len(a)):
            self.face((a[j-1], a[j], b[j], b[j-1]), m, direction, smooth)

    def submit(self, name):
        tag = 'HULL_' + name
        me = bpy.data.meshes.new(tag)
        me.from_pydata(self.v, [], self.f)
        for m in self.slots:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.indices)
        me.polygons.foreach_set('use_smooth', self.smooth)
        me.update()
        ob = bpy.data.objects.new(tag, me)
        bpy.data.collections['HULL'].objects.link(ob)
        ob.parent = B.jet()
        return ob


def lacquer():
    """A gentle change in polish at service zones. Start from CHEEK's finish."""
    m = B.paint('HULL')
    g = Graph(m)
    start = g.smooth(g.x, B.CHEEK_END, B.CHEEK_END+.53)
    upper = g.mul(start, g.smooth(g.z, .10, 1.17))
    panel = g.noise((.74, 2.60, 2.75), 3., 'Reflected banks')
    cloth = g.noise((4., 15., 10.), 3., 'Wiping along the skin')
    a, b, c = [g.bell(g.x, x, width) for x, width in CROWN_ZONES]
    # Toll of walking out to clean the instruments. A softer, hand-worked
    # return very close to the circular retainers, on the upper skin only.
    patch = 0.
    for i, x in enumerate(B.CROWN_X):
        near = g.bell(g.x, x, .74 if i == 1 else .57)
        patch = g.add(patch, near)
    patch = g.mul(patch, g.bell(g.y, -.066, .49))
    patch = g.mul(patch, g.smooth(cloth, .19, .80, .48, 1.))
    tone = g.add(g.mul(.032, a), g.add(g.mul(.054, b), g.mul(.028, c)))
    work = g.add(g.mul(.115, patch), g.smooth(panel, .26, .75, -.034, .067))
    g.set('Coat Roughness', g.add(.050, g.mul(upper, g.add(tone, work))))
    old = m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].links[0].from_socket
    g.set('Roughness', g.add(old, g.mul(upper, g.add(work, g.mul(.38, tone)))))
    g.set('Base Color', g.tint(g.mul(start, g.smooth(panel, .23, .77, 0., .23)), '#D8DADC'))
    fade = g.smooth(g.x, 44.2, 48.9, .51, .24)
    stress(g, g.mul(start, fade))


def stress(g, strength, edge=None):
    """A few tenths of a mm under pressure, picked up almost entirely by
    reflections. Do not displace the welded skin or repeat painted panel lines."""
    longitudinal = g.mul(tau/B.FRAME_PITCH, g.add(g.x, -SECTIONS[0]))
    transverse = g.mul(37., g.calc('ARCTAN2', g.y, g.z))
    c = g.calc('COSINE', longitudinal)
    d = g.calc('COSINE', transverse)
    skin = g.noise((2.5, 4.6, 4.6), 1.25, 'Shallow ripple in sheet alloy')
    draw = g.smooth(skin, .26, .73, -.36, -.043)
    shape = g.add(g.add(g.mul(.72,skin), g.mul(draw, c)), g.mul(-.083, d))
    if edge is not None:
        shape = g.add(shape, edge)
    bump = g.node('Bump', label='Frame and stringer print-through')
    bump.inputs['Distance'].default_value = .0053
    g.t.links.new(strength, bump.inputs['Strength'])
    g.t.links.new(shape, bump.inputs['Height'])
    for key in ('Normal','Coat Normal'):
        g.set(key, bump.outputs['Normal'])


def wash(g, x):
    """Local cloth marks around the leading blank. Offset the wipe slightly
    down and aft. Use little pigment difference, mostly a roughness change."""
    delta = g.node('VectorMath', g.pos, (x+.019, 0., B.WINDOW_Z-.024),
                   operation='SUBTRACT')
    scaled = g.node('VectorMath', delta.outputs[0], (8.63,0.,6.81),
                    operation='MULTIPLY')
    radius = g.node('VectorMath', scaled.outputs[0], operation='LENGTH').outputs['Value']
    grain = g.noise((29., 5., 47.), 2., 'Old polish in the rebate')
    rag = g.add(radius, g.mul(.27,grain))
    return g.mul(g.smooth(rag, 1.04, 1.71, 1., 0.), g.smooth(grain, .21, .78,.30,1.))


def plug_paint(i, color):
    """Touch-up on the two blanks. A little exposed primer at the tool edge."""
    m = finish('Patch.%d' % i, 'red', color, .355, .042, .20)
    g = Graph(m)
    dx = g.calc('ABSOLUTE', g.add(g.x,-B.WINDOW_X[i]))
    dz = g.calc('ABSOLUTE', g.add(g.z,-B.WINDOW_Z))
    q = g.add(g.mul(dx, 7.0), g.mul(dz, 5.3))
    wear = g.noise((122.,14.,90.), 2., 'Dry brush on fasteners')
    chip = g.mul(g.smooth(wear,.49,.723),g.smooth(q,.73,1.09))
    g.set('Base Color', g.tint(g.mul(.79,chip), '#C49F81'))
    g.set('Sheen Tint', shared._linear('#F56E51'))
    g.set('Sheen Weight', g.smooth(wear,.31,.68,.21,.62) if i==0 else .20)
    dry = g.noise((14.,5.,32.), 2., 'Local colour match')
    g.set('Roughness', g.smooth(dry, .28,.74,.280,.417))
    g.set('Coat Roughness', g.smooth(dry,.29,.78,.14,.225))
    return m


def lap_distances(me):
    """Carry the existing circumferential joints through the enamel.
    Each quad sees just its closest joint. Bias by 1 m so a missing
    attribute on a plug leaves its face untouched."""
    joints = [x for x in SECTIONS if x < B.STRIPE_X[1]]
    distance = []
    for f in me.polygons:
        x = f.center.x
        station = min(joints, key=lambda p: abs(p-x))
        distance.extend(me.vertices[i].co.x-station+1. for i in f.vertices)
    me.attributes.new('HULL_Lap','FLOAT','CORNER').data.foreach_set('value',distance)
    me.update()


def stripe():
    """Keep the 620 mm masked line and both rakes. Follow the cabin sill
    with a shinier interval so an actual reflection can walk along it."""
    m = finish('Test', 'red', metal=.016, coat=.72)
    g = Graph(m)
    run = g.noise((.49, 1.3, 1.3), 2.5, 'Haze in the lacquer')
    buff = g.noise((1.05, 6., 17.), 2.1, 'Drag from the buffing pad')
    sill = g.bell(g.add(g.z,g.mul(.088,buff)), B.WINDOW_Z - B.WINDOW_H*.47, .113)
    rubbed = g.mul(sill, g.smooth(run, .36, .65, .04, 1.))
    # Tape boundary, dulled a little by polish and solvent overpaint.
    lo, hi = B.STRIPE_X
    rel = g.add(g.z, -B.WINDOW_Z)
    rake = g.mul(B.STRIPE_RAKE, g.add(.5, g.mul(1/B.STRIPE_H, rel)))
    x = g.calc('SUBTRACT', g.x, rake)
    dz = g.add(B.STRIPE_H/2, g.mul(-1., g.calc('ABSOLUTE', rel)))
    dist = g.calc('MINIMUM', dz, g.calc('MINIMUM', g.add(x,-lo), g.add(hi,g.mul(x,-1))))
    grain = g.noise((34.,16.,55.), 2.1, 'Paint at tape edge')
    thickness = g.add(dist, g.mul(.010, grain))
    weather = g.smooth(thickness, .006, .019, .59, .0)
    # The feather left by masking tape is a fraction of a millimetre high.
    edge = g.mul(.065, g.bell(thickness, .010, .006))
    joint = g.node('Attribute', attribute_name='HULL_Lap').outputs['Fac']
    hairline = g.bell(joint, 1., .0045)
    edge = g.add(edge, g.mul(-.076, g.bell(joint, 1., .019)))
    handled = wash(g, B.WINDOW_X[0])
    rubbed = g.calc('MINIMUM', 1.,g.add(rubbed,g.mul(.69,handled)))
    g.set('Roughness', g.add(g.smooth(run, .32, .67, .315, .507),
                              g.add(g.mul(-.196, rubbed), g.mul(.11, weather))))
    g.set('Coat Roughness', g.add(g.smooth(buff, .32,.69,.123,.321),
                                 g.add(g.mul(-.080, rubbed), g.mul(.12,weather))))
    g.set('Coat Weight', g.add(g.smooth(run, .32,.68,.30,.59),g.mul(.41,rubbed)))
    g.set('Specular IOR Level', g.add(g.smooth(run,.29,.72,.53,.83),g.mul(.17,rubbed)))
    g.set('Specular Tint', shared._linear('#FFDFD2'))
    g.set('Coat IOR', 1.69)
    # Start with shared.TEST_RED. The exposed top coat fades unevenly,
    # with a little chalking at the tape line and around the first patch.
    colour = g.add(g.smooth(run, .19, .82, .22, .51),g.mul(.28,handled))
    dye = g.tint(colour, '#E84150')
    chalk = g.add(weather, g.mul(.26,handled))
    paint = g.node('MixRGB',chalk,dye,shared._linear('#E57761')).outputs[0]
    g.set('Base Color', g.node('MixRGB',g.mul(.42,hairline),paint,
                              shared._linear('#471624')).outputs[0])
    stress(g, g.smooth(g.x, B.CHEEK_END, B.CHEEK_END+.6, .53, .81), edge)
    for s in SIDES:
        ob = B.part('Cheatline',s)
        lap_distances(ob.data)
        bind(ob, m)
    return m


def equipment(g, ray, aperture, glass):
    """Soft glimpse of an alloy case through some of the lights, far enough
    behind the lip to slip behind the reveals as the view changes. The case
    ends and heights are estimates guided by the 1973 cabin film."""
    back = g.node('Attribute', attribute_name='HULL_Case').outputs['Vector']
    edge, top, weight = g.node('SeparateXYZ', back).outputs
    offset = g.node('VectorMath', ray, (RACK_DEPTH,0.,RACK_DEPTH), operation='MULTIPLY')
    q = g.node('VectorMath',aperture,offset.outputs[0],operation='SUBTRACT')
    x, _, z = g.node('SeparateXYZ', q.outputs[0]).outputs
    dx = g.calc('SUBTRACT',x,edge)
    dz = g.calc('SUBTRACT',top,z)
    face = g.mul(g.smooth(dx,-.006,.009),g.smooth(dz,-.008,.008))
    # Folded edge in side light. The rail is set back under the top lip.
    roll = g.mul(g.bell(dx,.008,.007),g.smooth(dz,.015,.069,.64,.16))
    seam = g.mul(g.bell(dz,.024,.010),g.smooth(dx,.009,.021))
    shade = g.smooth(dx,.017,.114,.64,.13)
    foot = g.mul(g.smooth(dz,.014,.171,.79,.11),shade)
    value = g.add(g.add(foot, roll), g.mul(.33, g.bell(dz,.012,.009)))
    value = g.mul(value, g.add(1.,g.mul(-.84,seam)))
    alloy = g.node('MixRGB',value,shared._linear('#27333F'),
                   shared._linear('#D9CDB4')).outputs[0]
    return g.node('MixRGB',g.mul(weight,face),glass,alloy).outputs[0]


def side_glass():
    """Opaque exterior. Offset the inner aperture along the sight line into
    the cabin so the bottom return appears progressively in the overhead view.
    The outer surface itself reflects the moving sky, shreds and wing."""
    m = finish('Cabin', 'glass', metal=.08, coat=.41)
    g = Graph(m)
    local = g.node('Attribute', attribute_name='HULL_Pane')
    stock = g.node('Attribute', attribute_name='HULL_Stock')
    shift = g.node('VectorTransform', g.node('NewGeometry').outputs['Incoming'],
                   vector_type='VECTOR', convert_from='WORLD', convert_to='OBJECT')
    def vec(op, v, w):
        return g.node('VectorMath', v, w, operation=op).outputs[0]
    # Interior depths are measured normal to the cabin side. Limit the
    # traverse in raking reflections. The outer sheet shortens the path.
    y = g.node('SeparateXYZ',shift.outputs[0]).outputs['Y']
    depth = g.calc('DIVIDE',1.,g.calc('MAXIMUM',.56,g.calc('ABSOLUTE',y)))
    ray = g.node('VectorMath', shift.outputs[0], None, None, depth, operation='SCALE').outputs[0]
    # The reveal follows the slope of the fuselage. Project onto a second
    # skin just behind the safety glass, measured along the radial direction.
    slope = B.WINDOW_Z/sqrt(R*R-B.WINDOW_Z**2)
    view = vec('MULTIPLY', vec('SUBTRACT',ray,(0.,0.,slope)),
               (PANE_SPACING, 0., PANE_SPACING))
    inner = vec('SUBTRACT', local.outputs['Vector'], view)
    r = B.WINDOW_R
    straight = (B.WINDOW_W/2-r, 0., B.WINDOW_H/2-r)
    dist = vec('MAXIMUM', vec('SUBTRACT', g.node('VectorMath', inner,
               operation='ABSOLUTE').outputs[0], straight), (0.,0.,0.))
    radius = g.node('VectorMath', dist, operation='LENGTH').outputs['Value']
    lip = g.smooth(radius, r-.003, r+.001)
    x, _, height = g.node('SeparateXYZ', inner).outputs
    # Leave the gasket in shadow. Only a fine, broken line of light
    # returns from the lower metal edge, with the case behind it.
    low = g.mul(g.smooth(height, -.142, -.055, 1.,0.),g.smooth(x,-.07,.06,.89,.23))
    scuff = g.noise((43.,4.,15.),2.,'Rub on the inside lip')
    edge = g.mul(g.bell(radius,r+.009,.005),g.add(.45,scuff))
    value = g.mul(low,g.add(g.smooth(radius,r+.004,r+.020,.47,.055),edge))
    wall = g.node('MixRGB',value,shared._linear('#1D2327'),
                  shared._linear('#DCD5C2')).outputs[0]
    glass = g.node('MixRGB', g.smooth(height, -.110, .12, .03, .78),
                   stock.outputs['Color'], shared._linear('#10141C')).outputs[0]
    glass = equipment(g,ray,local.outputs['Vector'],glass)
    gasket = g.bell(radius, r-.006, .006)
    glass = g.node('MixRGB', lip, glass, wall).outputs[0]
    g.set('Base Color', g.node('MixRGB', g.mul(.88, gasket), glass,
          shared._linear('#0E1218')).outputs[0])
    g.set('Roughness', stock.outputs['Alpha'])
    g.set('Coat Roughness', g.add(.019, g.mul(.41, stock.outputs['Alpha'])))
    g.set('Coat IOR',1.67)
    g.set('Coat Weight', g.smooth(stock.outputs['Alpha'], .053, .175, 1., .45))
    g.set('Specular IOR Level',g.smooth(stock.outputs['Alpha'],.054,.17,.95,.49))
    g.set('IOR',1.64)
    return m


def cabin(red):
    # Keep both supplied pane meshes. Tint and gloss depend on which
    # experimental bay lies beneath, as well as changes within the group.
    rng = Random(SEED)
    glass = side_glass()
    patches = {k: plug_paint(k[1], color) for k, color in PATCHES.items()}
    for s in SIDES:
        ob = B.part('Windows', s)
        me = ob.data
        nf = len(me.polygons)//PANES_PER_SIDE
        nv = len(me.vertices)//PANES_PER_SIDE
        bind(ob, glass)
        bind(ob, red, 1)
        indices, loc, tint, backs = [], [], [], []
        for i, x in enumerate(B.WINDOW_X):
            bay = sum(i >= j for j in BAYS)-1
            plug = i in B.PLUGS
            mat = patches.get((s, i), red) if plug else glass
            if mat.name not in me.materials:
                me.materials.append(mat)
            indices.extend([me.materials.find(mat.name)] * nf)
            color, rough = STOCK[bay]
            station = s < 0 and abs(x-ABERDEEN) < .01
            if station:
                color, rough = '#14222B', .046
            elif i in BACKED:
                color = BACKED[i]
            k = rng.uniform(.78, 1.21)
            albedo = tuple(k*v for v in shared._linear(color)[:3])
            stock = (*albedo, rough * rng.uniform(.83, 1.19))
            case = CASES.get(i if s>0 else i+1, (0.,0.,0.))
            if station or plug:
                case = (0.,0.,0.)
            bow = .0004 if plug else rng.uniform(.0013, .0024)
            for j in range(i*nv, (i+1)*nv):
                p = me.vertices[j].co
                u, v = p.x-x, p.z-B.WINDOW_Z
                loc.extend((u, 0., v))
                tint.extend(stock)
                backs.extend(case)
                profile = max(0., (1.-(2*u/B.WINDOW_W)**2)*(1.-(2*v/B.WINDOW_H)**2))
                p.y += s*(bow*profile - .00205)
        me.polygons.foreach_set('material_index', indices)
        me.attributes.new('HULL_Pane', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', loc)
        me.attributes.new('HULL_Stock', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', tint)
        me.attributes.new('HULL_Case', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', backs)
        me.update()


def window_seats():
    # Small coaming with a rolled sill, black inner packing, dry return and
    # enamel land. Cross section runs from 1 mm under the pane into the stripe.
    packing = finish('Packing', 'gasket', '#302729', .41, .04)
    rebate = finish('Return', 'steel', '#D4CABB', .27, .52)
    ox = finish('Prussian', 'steel', '#948A8A', .31, .35)
    molded = finish('Land', 'red', '#922032', .27, .12, .19)
    for side in SIDES:
        b = Batch()
        for i, x in enumerate(B.WINDOW_X):
            plug = i in B.PLUGS
            inner = molded if plug else (ox if i in BACKED else rebate)
            section = ((-.0015,.0042, None),
                       (-.0010,.0079, packing), (.0010,.0093, packing),
                       (.0041,.0092, packing), (.0058,.0080, packing),
                       (.0080,.0090, inner), (.0118,.0098, inner),
                       (.0135,.0090, inner), (.0154,.0061, molded), (.0160,.0020, molded))
            last = None
            for dr, d, m in section:
                perimeter = shared._perimeter(x, B.WINDOW_Z, B.WINDOW_W+2*dr,
                                                B.WINDOW_H+2*dr, B.WINDOW_R+dr, 8)
                row = b.loop(B.side_skin(u, v, side, d) for u,v in perimeter)
                if last is not None:
                    b.bridge(last, row, m, side)
                last = row
        b.submit('Coamings.'+('P' if side < 0 else 'S'))
        # The supplied flat gasket occupies the same section.
        old = B.part('Window.rubber', side)
        old.hide_render = old.hide_viewport = True


def corner_marks():
    """Faint broken corner marks flanking the first and second test stations.
    See look_nose_low, look_visor_rising and look_gando_prep. No wording."""
    m = finish('Stations', 'red', '#922F36', metal=.025, coat=.10)
    g = Graph(m)
    rubbed = g.noise((93., 17., 88.), 2., 'Eroded edges')
    g.set('Base Color', g.tint(g.smooth(rubbed, .34, .78, .133, .76), '#E1DACB'))
    b = Batch()
    rng = Random(SEED+41)
    for s in SIDES:
        for i in MARKERS:
            x = B.WINDOW_X[i] + rng.uniform(-.008,.014)
            for u in (-1, 1):
                for j in (-1, 1):
                    z0 = .745 if j>0 else -.328
                    X = x + u*(.244 + rng.uniform(-.003,.003))
                    Z = z0 + rng.uniform(-.004,.003)
                    a = .091 + rng.uniform(-.004,.003)
                    v = .085
                    t = .014
                    # Rounded corner, brush width maintained at return.
                    def bracket(dr):
                        path = [(dr,v), (dr,.047)] + [
                            (.029 - (.029-dr)*cos(pi*k/12), .029 - (.029-dr)*sin(pi*k/12))
                            for k in range(7)] + [(.059,dr), (a,dr)]
                        return b.loop(B.side_skin(X-dx*u, Z-dz*j,s,.00068) for dx,dz in path)
                    b.bridge(bracket(0.), bracket(t), m, -s*j*u, False)
    b.submit('Test.corners')


def service_joints():
    # Keep the jig stations but get the moulding under, not through, the paint.
    light = finish('Putty', 'seam', '#B7B5AD', .42, .05)
    for i, x in enumerate(SECTIONS):
        o = part('Frame', 3+i)
        bind(o, light)
        o.data.bevel_depth = .0017 if x < 44 else .00215
        o.data.bevel_resolution = 1
        # Carry the frame under the silica seat and the closed keel panels.
        if abs(x-B.CROWN_X[2]) < .1:
            for p in o.data.splines[0].points:
                if p.co.z > 1.35 and abs(p.co.y)<.105:
                    p.co.z -= .0042
        elif BAY_START < x < BAY_END or SKID_X[0] < x < SKID_X[1]:
            w,k,h = shared._hermite(shared._BODY,x)
            angle = BAY_HALF_ANGLE if x < BAY_END else SKID_WIDTH/(2*w)
            for p in o.data.splines[0].points:
                if p.co.z < .5*(k+h) and abs(p.co.y)<w*sin(angle):
                    p.co.z += .0044
    exits(light)


def exits(lip):
    # Keep a dark outline across the white and a much narrower pale return
    # where the two meet the red.
    for i in range(len(EXITS)):
        seam, rim = part('Exit', i), part('Exit.lip', i)
        seam.data.bevel_depth = .008
        rim.data.bevel_depth = .005
        bind(rim, lip)


def crown_lines():
    """Shallow longitudinal joints either side of the optics. The last bit
    of fairing compound almost swallows the lines where a bay ends."""
    putty = finish('Sealer', 'seam', '#B9B9B6', .373, .075)
    land = finish('Feather', 'white', '#DADAD2', .349, .046, .28)
    b = Batch()
    set_in(land, 'Coat Roughness', .207)
    for side in SIDES:
        for x0,x1,theta,width in ROOF_RUNS:
            n = ceil((x1-x0)/.138)
            last = None
            for k in range(n+1):
                x = x0+(x1-x0)*k/n
                span = min(1., .14+3.1*min(x-x0,x1-x))
                span *= .94+.06*cos(1.76*x+side)
                # Matte strip in the middle, bevelled enamel feather at the sides.
                row = b.loop(B.skin(x,side*theta+dt*width*span/R,.00039+span*(depth-.00039)) for dt,depth in
                             ((-1.52,.00029), (-.55,.00056), (.41,.00048), (1.15,.00034)))
                if last is not None:
                    for j, m in enumerate((land, putty, land)):
                        b.face((last[j], row[j], row[j+1], last[j+1]), m)
                last = row
    b.submit('Scarf.joints')


def ring_heads():
    """Short runs of sprayed-over flush heads close to the forward seam.
    Only a minority of crowns catch the return, most disappear under paint."""
    ring = finish('Dimple','white','#BBB9B4', .368, .11, .08)
    sprayed = finish('Dome','white','#E4E5DE', .26, .076, .39)
    replaced = finish('Touch.up','white','#CBC9BE',.36,.12,.20)
    tin = finish('Plug.retainer','alloy','#D3C7B4',.46,.16)
    lip = finish('Plug.seat','red','#4D252B',.38,.15)
    head = finish('Plug.cap','red','#BB4A47',.29,.29)
    set_in(sprayed, 'Coat Roughness', .152)
    set_in(replaced, 'Coat Roughness', .194)
    rng = Random(SEED+1)
    b = Batch()
    for s in SIDES:
        for section, dx, start, n, pitch in RIVET_RUNS:
            for k in range(n):
                x = SECTIONS[section] + dx + rng.uniform(-.0006,.0006)
                t = s*(start+k*pitch/R)
                rad = rng.uniform(.0048,.0069)
                p = B.skin(x,t,.00048)
                aft = B.skin(x+.001,t,.00048)-p
                across = B.skin(x,t+.001,.00048)-p
                cap = replaced if rng.random() < .16 else sprayed
                fastener(b,p,aft.cross(across),rad,ring,cap,12)
    for (s,i) in PATCHES:
        for u in (-1.,1.):
            for k in (-1.,0.,1.):
                x = B.WINDOW_X[i] + u*(.073-.012*abs(k))
                z = B.WINDOW_Z + k*.096
                cap = tin if k*u>0. else head
                on_side(b,x,z,s,.00653,.0069,lip,cap,12)
    b.submit('Flush.heads')


def blades():
    """Swept, blunt-tipped aerials. The two views during the visor test show
    the cutaway aft of the web particularly well. Keep stations and height."""
    first = finish('Blade', 'white')
    g = Graph(first)
    x0, _ = B.BLADE_STATIONS[0]
    leading_x = g.add(x0-.175, g.mul(.442/.306, g.add(g.z, -1.417)))
    edge = g.smooth(g.calc('SUBTRACT', g.x, leading_x), .004, .075, 1., 0.)
    g.set('Base Color', g.tint(edge, '#CBC4AF'))
    g.set('Coat Roughness', g.add(.092, g.mul(.243, edge)))
    trailing = finish('AftBlade', 'white', '#DCDCD5', coat=.21)
    ventral = finish('LowerBlade','seam','#AAA6A2')
    seal = finish('Antenna.shoe', 'gasket', '#5E5851', .47, .11)
    primer = finish('Insulator', 'white', '#CCCAC1', .335, .073, .16)
    b = Batch()
    for index, (x, sign) in enumerate(B.BLADE_STATIONS):
        mat = (first, trailing, ventral)[index]
        scale = (1., .90, .84)[index]
        def points(aa, bb, half):
            for i in range(BLADE_N):
                a = tau*i/BLADE_N
                u = .5 - .5*cos(a)
                yield x+scale*(aa+(bb-aa)*u), -half*sin(a)*(1.24-.63*u)
        # Streamlined bedding, seated on the circumference, not a tangent box.
        last = None
        for aa, bb, half, h, coat in ((-.205,.457,.073,-.011,seal),
                (-.210,.459,.078,.003,seal),(-.203,.45,.074,.008,seal),
                (-.199,.448,.073,.012,primer),(-.171,.407,.061,.021,primer),
                (-.135,.379,.045,.024,primer)):
            ring = b.loop(B.skin(u, (pi if sign<0 else 0.)+sign*v/R, h)
                          for u,v in points(aa,bb,half))
            if last is not None:
                b.bridge(last,ring,coat,sign)
            last = ring
        b.face(last,primer,sign,False)
        last = None
        for h, aa, bb, half in BLADE_PROFILE:
            ring = b.loop((u, v, sign*(R+h)) for u,v in points(aa,bb,half))
            if last is None:
                b.face(ring,mat,-sign,False)
            else:
                b.bridge(last,ring,mat,sign)
            last = ring
        b.face(last,mat,sign,False)
    b.submit('Aerials')
    for i in range(len(B.BLADE_STATIONS)):
        old = part('Blade', i)
        old.hide_render = old.hide_viewport = True


def fin_point(x, z, s, d=0.):
    """Conform to shared._fin, including its trailing edge radius."""
    lo, hi, width = shared._hermite(shared._FIN, z)
    u = (x-lo)/(hi-lo)
    y = width*(.051+1.16*sqrt(max(.0,4*u*(1-u)))*(1.24-.70*u))
    return Vector((x, s*(y+d), z))


def dorsal_fillet():
    """Roll the root into the taper. Intersect the supplied lofts at each
    station, then add offsets along each surface's own section. Ease the
    radius out ahead of the rudder and bury both edges in the tangent skins."""
    x0, x1, nx, nu = FIN_ROOT
    b = Batch()
    paint = B.paint('HULL')
    # Faint bed where the formed fairing meets the fixed fin. Use a strip
    # of the fairing itself so it tapers out and cannot flash through.
    bed = finish('Dorsal.bed', 'white', coat=.18)
    g = Graph(bed)
    span = g.mul(g.smooth(g.x,44.3,46.3),g.smooth(g.x,52.,54.5,1.,0.))
    rubbed = g.noise((1.4,4.,3.),1.5,'Sealer on the return')
    g.set('Base Color',g.tint(g.mul(span,g.smooth(rubbed,.24,.75,.19,.62)),'#928981'))
    g.set('Roughness',g.add(.289,g.mul(span,.143)))
    def ease(t):
        t = max(0., min(1.,t))
        return t*t*(3.-2.*t)
    last = {}
    for i in range(nx+1):
        x = x0 + (x1-x0)*i/nx
        w, k, h = shared._hermite(shared._BODY,x)
        def roof(y):
            return .5*((k+h) + (h-k)*sqrt(max(.0,1.-(y/w)**2)))
        z = h
        for _ in range(12):
            y = fin_point(x,z,1).y
            z = roof(y)
        strength = ease((x-42.82)/2.35)*ease((54.9-x)/.92)
        depth = strength * (.158-.048*ease((x-48.15)/4.23))
        width = strength * (.210-.083*ease((x-49.5)/4.86))
        section = []
        for j in range(nu+1):
            v = j/nu
            dz = (1.-v)**2.12 * depth
            dy = v**2.12 * width
            Y = fin_point(x,z+dz,1).y + dy - .0012*(1.-v)**4
            Z = roof(y+dy) + dz - .00086*v**4
            section.append((Y,Z))
        for s in SIDES:
            row = b.loop((x,s*u,v) for u,v in section)
            if i:
                prev = last[s]
                for j in range(nu):
                    b.face((prev[j],prev[j+1],row[j+1],row[j]),
                           bed if j==ROOT_LAP else paint,-s)
            last[s] = row
    b.submit('Dorsal.fillet')


def fairings():
    """Join the two pale split lines to a jacket following the fin's camber.
    Put the step directly over the hinge. See Gando taxi and tail quarter."""
    b = Batch()
    forward = finish('Jacket', 'navy', '#26456C', .216, .085, .56)
    aft_paint = finish('Jacket.aft', 'navy', '#324D71', .28, .06, .47)
    ridge = finish('Balance.edge', 'navy', '#718AA1', .218, .13, .62)
    lip = finish('Balance.joint','steel','#8B969D',.338,.36)
    worn = finish('Balance', 'alloy', '#929CA3', .31, .28)
    cap = finish('Balance.cap', 'white', '#D0CEC7', .285, .11, .29)
    rebate = finish('Balance.seal', 'gasket', '#434449', .48, .11)
    set_in(cap, 'Coat Roughness', .178)
    set_in(forward, 'Coat Roughness', .112)
    set_in(ridge, 'Specular IOR Level', .82)
    for s in SIDES:
        z = RUDDER_BREAK
        tip = shared._hermite(shared._FIN,z)[1]-.014
        aft = COVER[-1][0]+RETURN_GAP
        end = ((aft,.018,.002), (aft+.017,.024,.022), (aft+.069,.031,.032),
               (aft+.184,.034,.037), (tip-.264,.031,.036), (tip-.12,.029,.034),
               (tip-.047,.028,.028), (tip-.023,.027,.019), (tip,.026,.001))
        for sections in (COVER,end):
            last = None
            for x,h,d in sections:
                def section():
                    for i in range(COVER_N+1):
                        a = (i/COVER_N-.5)*(pi+.16)
                        yield fin_point(x,z+h*sin(a),s,d*cos(a)-.0019)
                row = b.loop(section())
                if last is not None:
                    for j in range(COVER_N):
                        v = (j+.5)/COVER_N
                        if abs(x-HINGE_X)<.010 or v<.053 or v>.947:
                            m = rebate
                        elif abs(x-HINGE_X)<.017:
                            m = lip
                        elif x<52.610:
                            m = ridge if .667<v<.79 else (forward if x<HINGE_X else aft_paint)
                        elif v<.315 or v>.812:
                            m = aft_paint
                        else:
                            m = cap if .404<v<.736 else worn
                        b.face((last[j],last[j+1],row[j+1],row[j]),m,s)
                last = row
    b.submit('Rudder.returns')
    # The four straight factory cones occupied this same span.
    for i in range(2*len(SIDES)):
        old_part = part('Fairing',i)
        old_part.hide_render = old_part.hide_viewport = True
    seam = finish('Rudder.putty','gasket','#53555A', .39, .08)
    pin = finish('Tracker', 'alloy', '#DBD7C9', .27, .24)
    for i in range(len(SIDES)):
        bind(part('Target.pin',i), pin)
        bind(part('Rudder.hinge',i), seam)
    for i in range(3*len(SIDES)):
        o = part('Rudder.break',i)
        o.data.bevel_depth = .007 if i%3!=1 else .009
        bind(o,seam)


def hinge_finish(g, key, rel, split, colour):
    """Faint drag from working the hinge and split. Keep the red target,
    the lettering and the long fields of enamel entirely clear."""
    trace = g.noise((2.7, 3., 8.), 1.8, 'Dry polish along moving edges')
    trace = g.smooth(trace, .30,.72, .07,.48)
    if key == 'navy':
        rub = g.mul(g.add(.29,trace),g.bell(rel,.021,.024))
        return g.node('MixRGB',rub,colour,shared._linear('#72849A')).outputs[0]
    root = g.bell(g.z, 1.23, .084)
    top = g.bell(g.z, 6.194, .052)
    inner = g.mul(g.smooth(rel,.001,.141), g.smooth(rel, .49, 2.4, 1., .24))
    wash = g.mul(g.mul(trace,inner),g.add(root,top))
    lip = g.mul(split,g.bell(rel,.041,.083))
    m = g.add(g.mul(.58,wash), g.mul(trace,g.mul(.38,lip)))
    return g.node('MixRGB', m, colour, shared._linear('#80736B')).outputs[0]


def rudder():
    """Split rudder stays trimmed. Slightly newer, cooler enamel on moving skins."""
    fin = part('Vertical.stabilizer')
    # Distance down the chord from the actual leading edge at each level.
    # Use the existing surface through the blue and white bands.
    verts = fin.data.vertices
    leading = {z: shared._hermite(shared._FIN,z)[0] for z in {v.co.z for v in verts}}
    offsets = [v.co.x-leading[v.co.z] for v in verts]
    fin.data.attributes.new('HULL_FinLE','FLOAT','POINT').data.foreach_set('value',offsets)
    fin.data.update()
    for slot, key, tint in ((0, 'white', '#D7E1E6'), (1, 'navy', '#163965')):
        m = finish('Tail', key)
        g = Graph(m)
        x = g.node('Attribute',attribute_name='HULL_FinLE').outputs['Fac']
        active = g.mul(g.smooth(g.z,1.93,2.63),g.smooth(g.z,6.73,6.953,1.,0.))
        nose = g.mul(active,g.smooth(x,FIN_NOSE_WIDTH-.02,FIN_NOSE_WIDTH,1.,0.))
        lap = g.mul(active,g.bell(x,FIN_NOSE_WIDTH,.017))
        worn = g.mul(nose,g.smooth(x,.016,.23,1.,0.))
        scuff = g.noise((1.03,2.,1.45),2.1,'Buffing along the rudder')
        hinge_x = g.add(HINGE_AT_FIVE, g.mul(HINGE_SLOPE, g.add(g.z, -5.)))
        rel = g.calc('SUBTRACT', g.x, hinge_x)
        split = g.smooth(g.z, 1.229, 1.231)
        area = g.mul(g.smooth(rel,-.006,.006),split)
        repaint = g.mul(area, g.smooth(g.z,RUDDER_BREAK-.009,RUDDER_BREAK+.009,.82,.58))
        colour = hinge_finish(g, key, rel, split, g.tint(repaint, tint))
        wear = g.mul(worn,g.smooth(scuff,.23,.75,.15,.38))
        shade = '#677D90' if key=='navy' else '#CAC2B8'
        colour = g.node('MixRGB',wear,colour,shared._linear(shade)).outputs[0]
        # Very slight change in pigment under the polish.
        aged = g.mul(.031,g.smooth(scuff,.26,.68))
        old = '#655D52' if key=='white' else '#5C667A'
        colour = g.node('MixRGB',aged,colour,shared._linear(old)).outputs[0]
        g.set('Base Color',g.node('MixRGB',g.mul(.16,lap),colour,shared._linear('#464047')).outputs[0])
        g.set('Roughness', g.add(g.smooth(scuff,.21,.82,.315,.364),g.mul(.081,worn)))
        g.set('Coat Weight', g.add(g.smooth(scuff,.26,.75,.58,.49),g.mul(-.16,area)))
        g.set('Coat Roughness', g.add(g.smooth(scuff,.25,.74,.074,.122), g.mul(.046,area)))
        # Rounded paint return on each side of the hinge under the seal.
        bead = g.mul(split,g.bell(rel,.0,.043))
        bump = g.node('Bump',label='Rolled edges underneath hinge')
        bump.inputs['Distance'].default_value = .0041
        bump.invert = True
        print_through = g.mul(.15, g.noise((1.3,2.,2.6),1.7,'Tension in fin skin'))
        shape = g.add(g.add(bead,g.mul(.19,lap)),print_through)
        g.t.links.new(shape,bump.inputs['Height'])
        for k in ('Normal','Coat Normal'):
            g.set(k,bump.outputs['Normal'])
        bind(fin, m, slot)


def fastener(b, p, n, r, seat, cap, facets=10):
    """Counterbore and rolled-over painted head at p on tangent normal n."""
    n = n.normalized()
    v = n.cross(Vector((1.,0.,0.))).normalized()
    u = v.cross(n)
    last = None
    for rad, h, material in ((1.07,-.075,seat), (1.,.005,seat), (.82,.008,seat),
                             (.73,.028,cap),(.56,.036,cap)):
        centre = p + n*(r*h)
        loop = b.loop(centre+r*rad*(u*cos(tau*k/facets)+v*sin(tau*k/facets))
                      for k in range(facets))
        if last is not None:
            b.bridge(last, loop, material)
        last = loop
    b.face(last, cap, smooth=False)


def on_side(b, x, z, s, d, r, seat, cap, facets=10):
    point = B.side_skin(x,z,s,d)
    right = B.side_skin(x+.001,z,s,d) - point
    up = B.side_skin(x,z+.001,s,d) - point
    fastener(b,point,s*up.cross(right),r,seat,cap,facets)


def patch(b, s, x, z, w, h, r, d, m, nx=8, nz=14):
    """A rounded rectangular landing following the actual fuselage taper."""
    last = None
    for j in range(nz+1):
        # Include a few short steps across the corners, even for large covers.
        a = j/nz
        v = -.5*h*cos(a*pi)
        inset = max(0.,abs(v)-h*.5+r)
        half = w*.5 - r + sqrt(max(0.,r*r-inset*inset))
        row = b.loop(B.side_skin(x+half*(2*i/nx-1.), z+v, s, d) for i in range(nx+1))
        if last is not None:
            b.bridge(last, row, m, -s, False)
        last = row


def brake_panels():
    """The stowed plates sit above the body joint. Keep the shared gasket."""
    x,z,w,h = AIRBRAKE
    paint = finish('Brake', 'white', '#E3E5E0', .326, .055, .36)
    cap = finish('Toggles', 'white', '#C7C7C3', .273, .19, .25)
    pivot = finish('Pivot', 'steel', '#77706A', .39, .33)
    liner = finish('Brake.seal', 'gasket', '#777778', .46)
    b = Batch()
    for s in SIDES:
        joint = B.part('Airbrake', s)
        joint.data.bevel_depth = .006
        bind(joint, liner)
        patch(b,s,x,z,w-.002,h-.002,.054,.0046,paint,20,24)
        for sign in (-1,1):
            # Small flush hinges on the leading edge and rear fastener beds.
            a, c = x-w*.5, z+sign*h*.319
            patch(b,s,a+.036,c,.095,.057,.011,.0057,cap)
            patch(b,s,a+.005,c,.016,.056,.006,.0137,pivot,2,6)
            on_side(b,a+.051,c,s,.0062,.009,pivot,cap)
            on_side(b,x+w*.5-.043,c,s,.0052,.015,pivot,cap)
    b.submit('Closed.brakes')


def latches():
    """Fretted plate, handle and rotary catches at the two aft service points."""
    x, z = B.HULL_LATCH
    tab = finish('Thumb', 'alloy', '#C4BEB1', .30, .36)
    g = Graph(tab)
    wear = g.noise((54., 21., 28.), 3., 'Fretting on the handles')
    g.set('Roughness', g.smooth(wear, .25, .78, .21, .46))
    g.set('Base Color', g.tint(g.smooth(wear, .54, .71), '#7A7367'))
    ochre = finish('Edge.fretting', 'seam','#B9AE97',.40,.26)
    latch_seat = finish('Socket','gasket','#554B4B',.43,.12)
    backing = finish('Backplate','white','#D9D9D3',.39,.06,.20)
    primer = finish('Thumb.wear','alloy','#D0CAC0',.37,.18)
    b = Batch()
    for s, k in zip(SIDES, (4, 9)):
        bind(part('Latch.tab', k), tab)
        part('Latch', k).data.bevel_depth = .0072
        # The darker plate rim in the port tail-quarter view is quite faint
        # on the other side of the same aircraft.
        edging = latch_seat if s < 0 else ochre
        patch(b,s,x,z,.470,.321,.052,.0034,edging)
        patch(b,s,x,z,.442,.294,.041,.0044,backing)
        patch(b,s,x,z,.314,.140,.052,.0055,primer)
        patch(b,s,x,z,.279,.108,.044,.0063,latch_seat)
        for u in (-1,1):
            on_side(b,x+.098*u,z,s,.012,.023,latch_seat,tab,16)
            for j in (-1,1):
                cap = ochre if j*s*u==1 else primer
                on_side(b,x+.184*u,z+.113*j,s,.00485,.012,latch_seat,cap)
        # Round dark port just aft of the cover (Gando taxi and rear quarter).
        xp, zp = AIRBRAKE[0]-.237, z+.042
        on_side(b,xp,zp,s,.0016,.057,primer,latch_seat,22)
        on_side(b,xp,zp,s,.0052,.038,tab,latch_seat,20)
    b.submit('Access')
    trails()


def trails():
    """Fine oxide below the recess washed aft. Feather in colour and width."""
    x, z = B.HULL_LATCH
    b = Batch()
    m = finish('Traces', 'white', coat=.27)
    g = Graph(m)
    weight = g.node('Attribute', attribute_name='HULL_Oxide').outputs['Fac']
    g.set('Base Color', g.tint(weight, '#786658'))
    g.set('Roughness', g.add(.276, g.mul(.19,weight)))
    values = []
    for s in SIDES:
        length = .56 if s == 1 else .42
        last = None
        for u in (0.,.04,.09,.15,.24,.37,.51,.65,.82,1.):
            X, Z = x+.184+length*u, z-.153-.077*u**.67
            width = .018*(1.-.81*u)
            row = b.loop(B.side_skin(X,Z+width*k,s,.0011) for k in (-1.,-.45,.0,.3,1.))
            values.extend((1-u)**1.55*v for v in (.0,.42,.81,.54,.0))
            if last is not None:
                b.bridge(last,row,m,s,False)
            last = row
    me = b.submit('Airflow').data
    me.attributes.new('HULL_Oxide','FLOAT','POINT').data.foreach_set('value',values)


def skid():
    """Short prototype shoe retracted, only the closed keel joint shows."""
    a, c = SKID_X
    b = Batch()
    seal = finish('Shoe', 'gasket', '#747678')
    def rim(inset):
        points = shared._perimeter((a+c)*.5, 0., c-a-2*inset, SKID_WIDTH-2*inset, .080-inset)
        def path():
            for j, (x, y) in enumerate(points):
                X, Y = points[(j+1) % len(points)]
                n = max(1, ceil(hypot(X-x,Y-y)/.047))
                for k in range(n):
                    u, v = x+(X-x)*k/n, y+(Y-y)*k/n
                    yield B.skin(u, pi+v/shared._hermite(shared._BODY,u)[0], .0018)
        return b.loop(path())
    b.bridge(rim(.0), rim(.009), seal)
    b.submit('Skid.recess')


def nose_doors():
    """Keep the supplied four closed outlines. Ease both mating edges into
    their own door so the same centreline is never traced twice. Subdivide
    long runs so the seal follows the belly through the end of the taper."""
    seal = finish('Keel.seal','seam','#726F6C',.401,.143)
    for k in range(DOOR_PAIRS*2):
        ob = part('NoseDoor',k)
        pts = ob.data.splines[0].points
        a, c = min(p.co.x for p in pts), max(p.co.x for p in pts)
        s = 1 if pts[0].co.y < 0 else -1
        # Use the same angular measurements as the shared polar templates.
        path = shared._perimeter((a+c)*.5, .164, c-a-.0104, 2*(BAY_HALF_ANGLE-.164), .045)
        co = []
        for j,(x,q) in enumerate(path):
            u, v = path[(j+1)%len(path)]
            steps = max(1, ceil(abs(x-u)/.17), ceil(abs(q-v)/.045))
            for i in range(steps):
                w = i/steps
                p = B.skin(x+(u-x)*w, pi+s*(q+(v-q)*w), .0013)
                co.extend((*p, 1.))
        pts.add(len(co)//4-len(pts))
        pts.foreach_set('co',co)
        ob.data.bevel_depth = .0047
        ob.data.bevel_resolution = 0
        bind(ob,seal)


def deck_fittings():
    """Two separate covers between IAP and LANL, different replacement ages.
    Preserve all of shared's retainers, glass and their cleaning arcs."""
    alloy = finish('Lid','alloy','#727978',.38,.52)
    old = finish('Painted.lid','white','#D7D7CD',.35,.09,.15)
    for k,x in enumerate(B.CROWN_LIDS):
        lid = part('Crown.lid',k)
        bind(lid, alloy if x < sum(B.CROWN_LIDS)/2 else old)


def arrange_nodes():
    """Space upstream operations by depth for the material and lighting passes."""
    for m in bpy.data.materials:
        if not (m.name.startswith('HULL_') or m == B.paint('HULL')):
            continue
        t = m.node_tree
        incoming = {n: [] for n in t.nodes}
        for link in t.links:
            incoming[link.to_node].append(link.from_node)
        level = {}
        def walk(n,d):
            if level.get(n,-1)<d:
                level[n] = d
                for other in incoming[n]:
                    walk(other,d+1)
        walk(t.nodes['Material Output'],0)
        for n in list(t.nodes):
            if n not in level:
                t.nodes.remove(n)
        rows = {}
        for n,d in level.items():
            y = rows.get(d,0)
            n.location = (340 if d==0 else 226*(1-d), y)
            rows[d] = y - (470 if n.type in {'TEX_NOISE','MAP_RANGE'} else 346)


def build():
    col = bpy.data.collections.new('HULL')
    bpy.context.scene.collection.children.link(col)
    lacquer()
    red = stripe()
    cabin(red)
    window_seats()
    corner_marks()
    service_joints()
    crown_lines()
    ring_heads()
    blades()
    rudder()
    dorsal_fillet()
    fairings()
    brake_panels()
    latches()
    skid()
    nose_doors()
    deck_fittings()
    arrange_nodes()
