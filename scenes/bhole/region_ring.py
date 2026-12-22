"""Tern | high-temperature rejection train. Metres, geometry in bank coordinates.
+X ship forward, +Y out along the journal, +Z tangent CCW from the bow.
Bank 00 starts on the source side, just ventral of the equator.
All bank and leaf subscripts are zero-based. The reference shot is S2.
PHASE opens the sightline to the tank cluster between banks 00 and 01.
DX is axial standoff, FOLD is the peak displacement of alternate hinge lines.
TRIM and TRAVEL are degrees about the local radial axis. Keep the hub fixed.
One mesh for each journal, flex assembly and bank, plus five hub meshes.
The baked hose shape keys share the keyed pitch curve and the S2 clock.
To rebalance the glow, change the three gains in finishes().
"""
import bpy
import base
from mathutils import Vector as V, Matrix
from math import sin, cos, pi, radians as rad
from random import Random

SEED = 81851
RISERS, HOSE_STEPS, CHANNELS = 5, 18, 22
N, LEAVES, SUPPORTS = base.WINGS, 8, 8
ROOT, END, WIDTH = base.ROOT_R, base.ROOT_R+base.WING_L, base.WING_W
HEEL = ROOT+2.17
# Doublets have alternating thrust faces, to stow without fouling the next sector.
PHASE = (-5.8, 45.5, 62.75, 81.5, 103.25, 120.6, 141.25, 162.5, 183, 211, 231, 256, 273.5, 301.25, 318, 336.25)
DX = (.96, -.91, .77, -.76, .85, -.825, 1.16, -.84, 1., -.97, .88, -1.05, .86, -.87, .95, -1.)
FOLD = (.097, .179, .242, .221, .238, .226, .139, .235, .138, .21, .217, .243, .191, .142, .136, .085)
TIP_LOSS = (0., .31, .09, .14, .82, .13, 0., .46, .37, .52, .29, .89, .1, .21, .68, .16)
TRIM = (-7, -4, -14, 4, -6, -10, -2.75, -8, -9, 12, 10, -5, 14, 12, -2, 13)
# Bank index maps to first frame, last frame and signed pitch change.
TRAVEL = {1:(32, 139, -7.8), 2:(15, 146, 8), 3:(1, 98, -8.8), 4:(46, 163, -6),
          11:(17, 132, 8.7), 13:(-27, 97, -7.5), 14:(35, 135, 8),
          15:(59, 157, -8.1)}
SHORT, PEELED, SWAP = 15, 2, (13, 5)
COLD = {(5, 1), (12, -1)}
OFFSET = {(0, -1, -1), (1, 1, -1), (3, -1, -1), (4, 1, 1),
          (6, 1, -1), (11, 1, -1), (14, -1, -1)}
TEMPER = {(1, -1), (2, -1), (4, 1), (0, -1), (12, 1), (15, 1)}
DARK = {(1, 5), (3, 3), (15, 4), (12, 7)}
BENT = {(0, 3), (4, 7), (14, 6)}
CHIPPED = {(3, 6), (0, 7)}
TARGETS = {(0, 7):1, (1, 6):-1, (3, 7):1, (5, 6):1, (11, 6):-1, (14, 5):-1}
# Spare laminate, three panels still carrying their old high-temperature coat,
# one darkened by repeated deployment against a loose thermal blanket.
OCHRE = {(1, 4), (5, 3), (14, 5)}
HEAT_SET = (3, 5)
DOUBLER = {(0, 6):1, (2, 6):-1}
FLUSH = {(0, 3):-1, (1, 4):1, (1, 6):-1, (2, 7):1, (3, 4):-1, (5, 2):1,
         (12, 5):-1, (13, 3):1, (15, 5):-1}
# Debris strikes in small groups on exposed surfaces. Panel indices count
# from the root. Values are the position and number of impacts in each group.
STRIKES = {(0,7):(.39,-.53,2), (0,5):(.73,.4,1), (1,5):(.31,.22,3),
           (1,7):(.63,-.59,1), (2,6):(.42,.31,2), (3,3):(.61,-.32,3),
           (3,6):(.728,-.77,2), (5,4):(.51,.39,2), (11,3):(.72,.46,1),
           (12,3):(.67,-.68,2), (13,7):(.53,.20,2), (14,4):(.36,-.54,2),
           (15,7):(.59,-.35,2)}
SIDES = (-1, 1)
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def incandescence(nt, b, heat):
    """R10 shoulder falloff. Most of the visible red is lost within one coupling."""
    def node(kind, x, y):
        n = nt.nodes.new('ShaderNode'+kind)
        n.location = (x, y)
        return n
    xyz = node('SeparateXYZ', -1450, -395)
    tex = node('TexCoord', -1690, -402)
    nt.links.new(tex.outputs['Object'], xyz.inputs[0])
    fall = node('MapRange', -1230, -395)
    nt.links.new(xyz.outputs[1], fall.inputs['Value'])
    for i, v in enumerate([ROOT+.939, ROOT+3., 0., 1.]):
        fall.inputs[i+1].default_value = v
    ramp = node('ValToRGB', -1000, -395)
    nt.links.new(fall.outputs[0], ramp.inputs[0])
    el = ramp.color_ramp.elements
    el[0].color = (.059, .008, .004, 1.)
    for f, c in ((.106, (.32, .036, .017)), (.224, (.78, .125, .043)),
                (.32, (.49, .054, .025)), (.461, (.305, .024, .012)),
                (.58, (.182, .014, .006)), (.812, (.051, .005, .002))):
        el.new(f).color = (*c, 1.)
    el[-1].color = (0., 0., 0., 1.)
    ramp.label = 'Inlet to condenser · radius in metres'
    # Duller glaze at a grazing angle. The slight spread is fixed to each bank.
    layer = node('LayerWeight', -1450, -715)
    amount = node('Math', -1200, -735)
    amount.operation = 'MULTIPLY_ADD'
    nt.links.new(layer.outputs['Facing'], amount.inputs[0])
    amount.inputs[1].default_value = -.71
    amount.inputs[2].default_value = 1.02
    obj = node('ObjectInfo', -1450, -930)
    mult = node('Math', -1200, -950)
    mult.operation = 'MULTIPLY_ADD'
    nt.links.new(obj.outputs['Random'], mult.inputs[0])
    mult.inputs[1].default_value = .575
    mult.inputs[2].default_value = .61
    v = node('Math', -920, -751)
    v.operation = 'MULTIPLY'
    nt.links.new(mult.outputs[0], v.inputs[0])
    nt.links.new(amount.outputs[0], v.inputs[1])
    shade = node('VectorMath', -639, -481)
    shade.operation = 'SCALE'
    nt.links.new(ramp.outputs[0], shade.inputs[0])
    nt.links.new(v.outputs[0], shade.inputs['Scale'])
    nt.links.new(shade.outputs[0], b.inputs['Emission Color'])
    # Leave a physical gain on the Principled node for the lighting pass.
    b.inputs['Emission Strength'].default_value = heat


def coating(mat):
    """Only a grazing suggestion of the channels under the bonded white skin."""
    nt = mat.node_tree

    def add(kind, x, y):
        node = nt.nodes.new('ShaderNode'+kind)
        node.location = (x, y)
        return node
    coord = add('TexCoord', -1410, -1180)
    sep = add('SeparateXYZ', -1160, -1000)
    nt.links.new(coord.outputs['Object'], sep.inputs[0])
    line = add('Math', -950, -1000)
    line.operation = 'MULTIPLY'
    # The 22 channels are welded in pairs. Each pair lifts one shallow ridge.
    line.inputs[1].default_value = pi*CHANNELS/WIDTH
    nt.links.new(sep.outputs['Z'], line.inputs[0])
    wave = add('Math', -730, -1000)
    wave.operation = 'SINE'
    nt.links.new(line.outputs[0], wave.inputs[0])
    # Slightly less transfer in some bays. No painted stripes.
    n = add('TexNoise', -935, -1234)
    n.inputs['Scale'].default_value = 1.41
    n.inputs['Detail'].default_value = 2.
    nt.links.new(coord.outputs['Object'], n.inputs['Vector'])
    mod = add('Math', -512, -1011)
    mod.operation = 'MULTIPLY'
    nt.links.new(wave.outputs[0], mod.inputs[0])
    nt.links.new(n.outputs['Fac'], mod.inputs[1])
    bump = add('Bump', -277, -1058)
    bump.inputs['Strength'].default_value = .79
    bump.inputs['Distance'].default_value = .00184
    nt.links.new(mod.outputs[0], bump.inputs['Height'])
    nt.links.new(bump.outputs[0], nt.nodes['Principled BSDF'].inputs['Normal'])
    # Shallow seams compressed around the core and heat exposure beneath them.
    # Colour is interpolated across the skin, independent of the camera angle.
    tone = add('Attribute', -635, 450)
    tone.attribute_name = 'RING_Bond'
    pigment = add('MixRGB', -350, 409)
    pigment.blend_type = 'MULTIPLY'
    pigment.inputs[0].default_value = 1.
    socket = nt.nodes['Principled BSDF'].inputs['Base Color']
    nt.links.new(socket.links[0].from_socket, pigment.inputs[1])
    nt.links.new(tone.outputs['Color'], pigment.inputs[2])
    nt.links.new(pigment.outputs[0], socket)


def finishes():
    mats = {}

    def new(name, c, metal=.5, rough=.32, heat=0.):
        m = bpy.data.materials.new('RING_'+('EMIT_' if heat else '')+name)
        mats[name] = m
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value = (*c, 1.)
        b.inputs['Roughness'].default_value = rough
        b.inputs['Metallic'].default_value = metal
        if heat:
            m.cycles.emission_sampling = 'NONE'
            incandescence(nt, b, heat)
        return b
    new('graphite', (.043, .048, .055), .55, .42)
    new('pitch', (.022, .024, .03), .18, .55)
    new('steel', (.21, .222, .217), .78, .28)
    new('nickel', (.53, .498, .443), .74, .24)
    new('wash', (.56, .57, .55), .28, .39)
    new('bright_alloy', (.767, .746, .693), .969, .091)
    new('silver', (.65, .65, .63), .91, .127)
    new('foil', (.39, .346, .388), .78, .28)
    new('bronze', (.37, .202, .082), .71, .32)
    new('temper', (.154, .135, .253), .7, .24)
    new('zircon', (.533, .43, .299), .85, .19)
    new('insulator', (.348, .34, .336), .19, .592)
    new('worn_land', (.194, .201, .226), .81, .205)
    new('amber', (.54, .198, .032), .46, .38)
    new('baked', (.135, .087, .065), .43, .48)
    new('furnace', (.137, .088, .068), .67, .242, 1.23)
    new('refractory', (.094, .064, .057), .59, .32, .76)
    new('inlet', (.135, .093, .072), .62, .286, .94)
    new('mica', (.676, .679, .66), .075, .43)
    new('china', (.721, .738, .748), .05, .386)
    new('aged', (.573, .563, .517), .10, .508)
    new('spare', (.235, .248, .266), .29, .35)
    new('packing', (.275, .27, .306), .33, .47)
    new('seal', (.806, .817, .81), .1, .33)
    import craft
    for j, name in enumerate(('mica', 'china', 'aged', 'spare', 'steel', 'nickel', 'foil', 'wash', 'bronze', 'graphite', 'insulator')):
        craft.vary(mats[name], hue=.012, value=.116 if j<4 else .18, rough=.155, scale=1.6 if j<4 else 3.9, seed=SEED+j)
        if j<4:
            coating(mats[name])
    return mats


class Kit:
    """One batched mesh per serviceable assembly. Explicit bevels and section profiles."""
    def __init__(self, moving=False):
        self.moving = moving
        self.v = []
        self.f = []
        self.index = []
        self.smooth = []
        self.slots = {}
        self.bond = {}

    def face(self, ids, m, sm=False):
        self.f.append(ids)
        self.index.append(self.slots.setdefault(m, len(self.slots)))
        self.smooth.append(sm)

    def sheet(self, pts, m):
        o = len(self.v)
        self.v.extend(pts)
        self.face(tuple(range(o, o+len(pts))), m)

    def loft(self, rings, m, smooth=False, caps=True):
        n = len(rings[0])
        o = len(self.v)
        if caps:
            self.face(tuple(range(o+n-1, o-1, -1)), m)
        self.v.extend(rings[0])
        for row in rings[1:]:
            self.v.extend(row)
            for k in range(n):
                a = o+k
                b = o+(k+1)%n
                self.face((a, b, b+n, a+n), m, smooth)
            o+=n
        if caps:
            self.face(tuple(range(o, o+n)), m)

    def tangent(self, d):
        # A shape key must keep the same circumferential vertex order at both poses.
        # An arbitrary orthogonal vector can reverse on a barely tilted hose ferrule.
        if self.moving:
            return d.cross(Y if abs(d.z)>.9 else Z).normalized()
        return d.orthogonal().normalized()

    def rod(self, a, b, r, m, n=8, r2=None):
        a = V(a)
        b = V(b)
        d = (b-a).normalized()
        u = self.tangent(d)
        w = d.cross(u)
        c = [u*cos(2*pi*j/n)+w*sin(2*pi*j/n) for j in range(n)]
        self.loft([[a+v*r for v in c], [b+v*(r2 if r2 is not None else r) for v in c]], m, n>6)

    def tube(self, path, r, m, n=8):
        pts = [V(p) for p in path]
        rings = []
        w = None
        for i, p in enumerate(pts):
            d = (pts[min(len(pts)-1, i+1)]-pts[max(i-1, 0)]).normalized()
            u = self.tangent(d) if w is None else w.cross(d).normalized()
            w = d.cross(u)
            rings.append([p+(u*cos(2*pi*k/n)+w*sin(2*pi*k/n))*r for k in range(n)])
        self.loft(rings, m, True)

    def box(self, p, size, m, axes=(X, Y, Z)):
        a, b, c = [v*s*.5 for v, s in zip(axes, size)]
        p = V(p)
        self.loft([[p+d-a-b, p+d+a-b, p+d+a+b, p+d-a+b] for d in (-c, c)], m)

    def create(self, coll, mats, name, a=0., dx=0., trim=None):
        """Place the pitch rotation before the fixed installation angle about ship X."""
        mesh = bpy.data.meshes.new('RING_'+name)
        mesh.from_pydata(self.v, [], self.f)
        for slot in self.slots:
            mesh.materials.append(mats[slot])
        mesh.polygons.foreach_set('material_index', self.index)
        mesh.polygons.foreach_set('use_smooth', self.smooth)
        if self.bond:
            import numpy as np
            colours = np.ones((len(self.v),4), dtype=np.float32)
            for start, patch in self.bond.items():
                colours[start:start+len(patch),:3] = patch
            att = mesh.color_attributes.new(name='RING_Bond', type='FLOAT_COLOR', domain='POINT')
            att.data.foreach_set('color', colours.ravel())
        mesh.update()
        ob = bpy.data.objects.new(mesh.name, mesh)
        coll.objects.link(ob)
        ob.location = V(base.RING)+X*dx
        ob.rotation_mode = 'YXZ'
        ob.rotation_euler.x = a
        if trim is not None:
            feather(ob, trim)
        return ob


def circ(x, r, a):
    return V((x, r*cos(a), r*sin(a)))


def hoop(g, x, r, w, h, m, start=0, end=2*pi, n=128):
    g.loft([[circ(x+s*w*.5, r+t*h*.5, start+(end-start)*j/n) for s, t in
            ((-1, -1), (1, -1), (1, 1), (-1, 1))] for j in range(n+1)], m, caps=(end-start<2*pi-.00001))


def expansion_jacket(g, s, deg, stop):
    """Polished sliding sleeve across the long unsupported runs of either main."""
    r = ROOT-.62
    a, b = rad(deg), rad(stop)

    def section(t, rr, n=24):
        return [circ(1.61*s+rr*cos(k*2*pi/n), r+rr*sin(k*2*pi/n), t) for k in range(n)]
    g.loft([section(a+(b-a)*j/12, .231) for j in range(13)], 'steel', True)
    rows = [section(a, .231), section(a+.006, .272), section(a+.017, .29)]
    for j in range(1, 19):
        f = j/19
        rows.append(section(a+.017+(b-a-.034)*f, .29+.031*sin(f*pi)))
    rows.extend([section(b-.017, .29), section(b-.006, .272), section(b, .231)])
    g.loft(rows, 'bright_alloy', True, False)
    if deg<2 and s<0:
        slide_plate(g,s,r,rad(10.55))
    for t, k in ((a, -1), (b, 1)):
        g.loft([section(t-.009, .283), section(t+.009, .283)], 'graphite', True)
        g.loft([section(t+k*.009, .283), section(t+k*.014, .27)][::k], 'nickel', True, False)
        g.loft([section(t+k*.014, .244), section(t+k*.026, .235)][::k], 'steel', True, False)
        # Three shallow bellows separated by dark valleys
        for j in range(3):
            u = t+k*(.027+j*.0091)
            g.loft([section(u, .223, 16), section(u+.004, .246, 16),
                    section(u+.008, .217, 16)], 'steel' if j<2 else 'nickel', True, False)


def slide_plate(g,s,r,a):
    """Spring cover across the exposed face of the long expansion sleeve.
    A slight compound twist spreads the reflection of the moving sky along
    the polished strip. The high spots at its ends sit on two stop collars."""
    h = circ(0,1,a)
    z = X.cross(h)
    t = rad(25.6)
    n = h*cos(t)-X*sin(t)
    w = X*cos(t)+h*sin(t)
    p = h*r+X*(1.61*s)

    def at(v,u,d=0.):
        crown = .338-.028*v*v-.102*u*u-.087*v*u
        return p+w*u+z*v+n*(crown+d)
    # The cross section is folded under along both edges.
    o = len(g.v)
    count = 20
    for k in range(count+1):
        v = -.941+1.882*k/count
        profile = [(-.136,-.058),(-.136,-.012),(-.123,0.),(-.063,0.),(0.,0.),
                   (.063,0.),(.123,0.),(.136,-.012),(.136,-.058),(.116,-.061),(.108,-.028),
                   (-.108,-.028),(-.116,-.061)]
        row = [at(v,u,d) for u,d in profile]
        m = len(row)
        g.v.extend(row)
        if k:
            for j in range(m):
                b = o+(k-1)*m+j
                c = o+(k-1)*m+(j+1)%m
                top = 2<=j<6
                g.face((b,b+m,c+m,c),'bright_alloy' if top else 'steel',top)
    g.face(tuple(range(o,o+m)),'nickel')
    g.face(tuple(range(o+(count+1)*m-1,o+count*m-1,-1)),'nickel')
    for k in SIDES:
        v = .864*k
        u = a+v/r
        d = circ(1.61*s,r,u)
        axis = X.cross(circ(0,1,u))
        g.rod(d-axis*.066,d+axis*.066,.334,'graphite',20)
        g.box(at(v,0.,-.057),(.297,.133,.115),'steel',(w,n,z))
        g.rod(at(v,0.,-.059),at(v,0.,.036),.048,'nickel',6)


def keeper(g, angle):
    """Single bridge through the long gap facing the hot side. Holds both sliding sleeves."""
    h = circ(0, 1, rad(angle))
    z = X.cross(h)
    c = h*(ROOT-.62)
    g.box(c, (2.818, .175, .159), 'graphite', (X, h, z))
    for s in SIDES:
        p = c+X*(1.61*s)
        g.rod(p-z*.081, p+z*.081, .351, 'graphite', 20)
        g.rod(p-z*.05, p+z*.05, .367, 'steel', 20)
        for k in SIDES:
            tip = p+h*k*.3
            g.box(tip, (.578, .154, .152), 'steel', (X, h, z))
            g.rod(tip+X*.213*s, tip+X*.321*s, .069, 'nickel', 6)
            q = tip-X*s*.54
            g.rod(q, q+h*.181*k, .066, 'graphite', 8)
        # Marker on the service face of the bus.
        t = p-X*s*.256+h*.274
        g.box(t, (.348, .044, .318), 'wash', (X, h, z))
        g.box(t+h*.029, (.178, .023, .071), 'pitch', (X, h, z))


def tracks(g, s):
    """Turned wear lands stop at the four breaks in each ring. The chamfer
    catches the shoulder of the disc without making a fully bright rim."""
    xc = 1.02*s
    for k in range(4):
        start = k*pi/2+.052
        stop = (k+1)*pi/2-.052
        for offset, mat in ((-.234,'steel'),(.191,'worn_land')):
            section = [(-.052,-.006),(.052,-.006),(.051,.019),(.024,.045),(-.031,.045),(-.053,.029)]
            g.loft([[circ(xc+offset+x,ROOT-.21+y,start+(stop-start)*j/47)
                     for x,y in section] for j in range(48)],mat)
        hoop(g,xc-.037,ROOT-.204,.196,.021,'pitch',start,stop,46)
        for j in range(12):
            a = start+(stop-start)*(j+.5)/12
            h = circ(0,1,a)
            c = h*(ROOT-.198)+X*(xc-.029)
            g.rod(c,c+h*.035,.092,'steel',8)
            g.rod(c+h*.033,c+h*.079,.061,'nickel' if (j+k)%4 else 'graphite',6)


def pickups(g):
    """Two position pickups on a free stretch of the bearing. Shielded
    sense leads run to a single patch jack under the header support."""
    for s,deg in ((1,13.2),(-1,31.7)):
        x = 1.02*s
        a = rad(deg)
        h = circ(0,1,a)
        z = X.cross(h)
        c = h*(ROOT-.119)+X*x
        g.box(c,(.625,.193,.334),'pitch',(X,h,z))
        g.box(c+h*.094,(.702,.103,.384),'steel',(X,h,z))
        g.box(c+h*.165,(.536,.066,.25),'graphite',(X,h,z))
        g.box(c+h*.207,(.27,.035,.145),'wash',(X,h,z))
        for k in SIDES:
            d = c+h*.126+X*k*.278
            g.rod(d,d+h*.063,.049,'nickel',6)
        t = circ(0,1,rad(26.5))
        jack = t*(ROOT-.455)+X*.193*s
        g.box(jack-t*.072,(.337,.239,.245),'steel',(X,t,X.cross(t)))
        p = c+h*.143-X*.347*s
        g.rod(p,p-X*.204*s,.092,'nickel',9)
        for k in SIDES:
            # One loose return lying across the bound lead at a shallow angle.
            u = p+h*.037*k
            v = jack+t*.024+X*.065*k
            path = []
            for j in range(17):
                f = j/16
                path.append(u.lerp(v,f)+sin(pi*f)*(
                    h*(.173+.037*k+.079*cos(f*pi))-X*(.146+.109*k)*s+z*.093*s))
            g.tube(path,.039,'nickel' if k>0 else 'foil',8)
            g.rod(path[12],path[13],.051,'pitch',8)
        g.rod(jack-t*.085,jack+t*.087,.124,'graphite',8)
        # Three contrasting bars cut through the black identification band.
        for j in range(3):
            hoop(g,x,ROOT-.19,.316 if j==0 else .144,.019,
                 'wash' if j==0 else 'steel',a+.052+j*.017,a+.061+j*.017,2)


def condenser_shoe(g, a, x, y, s):
    """Dark thermal contact foil and a shallow brazing bar under the five condenser tips."""
    c = a-x*.061+y*.59+Z*.631*s
    e = (Z*s+y*.312).normalized()
    t = e.cross(x)
    g.box(c+y*.133+x*.009, (.021, .377, 1.1), 'steel', (x, t, e))
    b = c+y*.305
    g.box(b-x*.014, (.056, .082, 1.159), 'nickel', (x, t, e))
    for k in SIDES:
        q = b+e*k*.513
        g.rod(q-x*.026, q-x*.066, .044, 'pitch', 6)


def header(g, s):
    """Uninterrupted toroidal main. Short saddle straps cross the polished run."""
    for i in (0, 4, 6, 8, 10, 12):
        expansion_jacket(g, s, PHASE[i]+6.73, PHASE[i+1]-6.73)
    major = 192
    minor = 22
    o = len(g.v)
    for j in range(major):
        a = j*2*pi/major
        for i in range(minor):
            b = i*2*pi/minor
            g.v.append(circ(s*1.61+.197*cos(b), ROOT-.62+.197*sin(b), a))
    for j in range(major):
        a = o+j*minor
        b = o+(j+1)%major*minor
        for i in range(minor):
            k = (i+1)%minor
            g.face((a+i, a+k, b+k, b+i), 'silver', True)
    for i, angle in enumerate(PHASE):
        h = circ(0, 1, rad(angle))
        z = X.cross(h)
        p = h*(ROOT-.62)+X*(1.61*s)
        g.box(p-X*(s*.204), (.328, .50, .203), 'steel', (X, h, z))
        g.rod(p-z*.09, p+z*.09, .248, 'pitch', 16)
        g.rod(p-z*.061, p+z*.061, .263, 'steel' if i%4 else 'bronze', 16)
        for u in SIDES:
            # Butt welds at the branch saddles. Captive nuts either side of the band.
            q = circ(1.61*s, ROOT-.62, rad(angle)+u*.078)
            g.rod(q-z*.114, q+z*.114, .214, 'nickel', 14)
            g.rod(q+u*z*.088, q+u*z*.12, .22, 'graphite', 14)
            g.rod(p+h*(u*.204), p+h*(u*.204)+X*(s*.207), .049, 'nickel', 6)


def races(g):
    for s in SIDES:
        tracks(g,s)
        for k in range(4):
            a = k*pi/2+.024
            hoop(g, s*1.02, ROOT-.71, .58, 1., 'graphite', a, a+pi/2-.048, 38)
            hoop(g, s*.77, ROOT-1.174, .226, .166, 'steel', a, a+pi/2-.048, 38)
            hoop(g, s*1.206, ROOT-1.211, .159, .078, 'nickel', a, a+pi/2-.048, 38)
            for j in range(3):
                b = a+.093+j*.47
                hoop(g, s*1.345, ROOT-1.08, .139, .194, 'steel', b, b+.367, 13)
                hoop(g, s*1.413, ROOT-1.118, .033, .058, 'nickel', b, b+.367, 13)
                if (j+k)%3:
                    hoop(g, s*1.341, ROOT-.305, .163, .096, 'bronze' if j else 'steel', b, b+.354, 13)
        hoop(g, s*1.35, ROOT-.75, .09, .553, 'pitch')
        hoop(g, s*1.415, ROOT-.956, .064, .057, 'nickel')
        for i, deg in enumerate(PHASE):
            a = rad(deg)
            h = circ(0, 1, a)
            z = X.cross(h)
            p = h*(ROOT-.447)
            if s==1:
                # Fixed bridge piece and the head of the drive's foot stay.
                g.box(p, (2.372, .363, .473), 'steel', (X, h, z))
                foot = X*(DX[i]+(1.245 if DX[i]<0 else -1.245))
                g.box(p+foot+z*.493, (.285, .283, 1.00), 'graphite', (X, h, z))
                g.rod(p+foot+z*.91, p+foot+z*.91+h*.294, .119, 'nickel', 8)
            r = h*(ROOT-1.095)+X*s*1.325
            g.box(r, (.32, .352, .313), 'graphite', (X, h, z))
            g.box(r+X*s*.162, (.076, .312, .258), 'steel', (X, h, z))
            for k in SIDES:
                d = r+h*.087*k
                g.rod(d+X*s*.193, d+X*s*.264, .053, 'nickel', 6)
        for i in range(4):
            # Lap splice across split, twin heavy dogs.
            a = i*pi/2
            h = circ(0, 1, a)
            z = X.cross(h)
            p = X*s*1.02+h*(ROOT-.681)
            g.box(p, (.48, .72, .619), 'steel', (X, h, z))
            for u in SIDES:
                g.box(p+u*z*.239, (.774, 1.049, .123), 'pitch', (X, h, z))
                g.rod(p+u*z*.243-X*.433, p+u*z*.243+X*.433, .086, 'nickel', 8)


def strut(g, i):
    a = (i+.5)*2*pi/SUPPORTS
    h = Y*cos(a)+Z*sin(a)
    z = X.cross(h)
    # Land exactly on the outside face of a perimeter chord.
    yside = abs(h.y)*base.SPINE_H > abs(h.z)*base.SPINE_W
    v = Y if yside else Z
    if h.dot(v)<0:
        v = -v
    d = base.SPINE_W/2 if yside else base.TOP
    p = h*(d/h.dot(v))
    g.box(p+v*.082, (.72, .164, .815), 'steel', (X, v, X.cross(v)))
    g.box(p+v*.199, (.56, .085, .594), 'graphite', (X, v, X.cross(v)))
    g.rod(circ(-1.16, ROOT-1.14, a), circ(1.16, ROOT-1.14, a), .23, 'steel', 10)
    for s in SIDES:
        q = circ(s*.98, ROOT-1.14, a)
        k = p+v*.213+X*.14*s
        g.rod(k, q, .157, 'graphite', 10, .238)
        g.rod(k, k.lerp(q, .17), .179, 'nickel', 10, .196)
        g.rod(q.lerp(k, .04), q.lerp(k, .182), .247, 'steel', 10)
        g.rod(q.lerp(k, .19), q.lerp(k, .227), .235, 'nickel', 10)
        g.rod(p+v*.23+X*s*.195+z*.132, q+X*s*.33+z*.147, .054, 'nickel')
        # Braced wing of the fork, naked bolt heads on the shoe.
        for u in SIDES:
            g.rod(q+z*u*.03, q+z*u*.404+h*.012, .099, 'steel', 8)
            r = p+X*s*.277+X.cross(v)*u*.313+v*.157
            g.rod(r, r+v*.083, .06, 'nickel', 6)
    if i%2==0:
        # Lagged crossfeed. This circuit never enters the pressure cabin.
        s = -1 if i in (0, 4) else 1
        k = p+v*.146+X*s*.255-z*.144
        q = h*(ROOT-.71)+X*s*1.627
        path = [k, k+v*.381, k+h*.79+X*.31*s, k+h*1.215+X*.88*s,
              q-h*.813-X*s*.078, q-h*.548, q]
        g.tube(path, .132, 'wash' if i==0 else 'steel', 11)
        g.rod(path[0], path[1], .155, 'graphite', 12)
        for j in (1, 4, 5):
            g.rod(path[j], path[j].lerp(path[j+1], .21), .169, 'bronze' if j==4 else 'nickel', 10)


def junction(g, i):
    """Blanket pulled taut under its bands, puckered across the access flap."""
    rng = Random(SEED*3+i)
    a = rad(PHASE[i])+rng.uniform(-.053, .045)
    h = circ(0, 1, a)
    z = X.cross(h)
    p = h*(ROOT-1.248)-X*1.854
    g.box(p+X*.178, (.665, .409, .532), 'graphite', (X, h, z))
    g.box(p, (.556, .59, .862), 'foil', (X, h, z))
    g.box(p+X*.21, (.116, .642, .906), 'steel', (X, h, z))
    g.box(p-X*.274, (.086, .607, .875), 'graphite', (X, h, z))
    o = len(g.v)
    for j in range(8):
        for k in range(11):
            ripple = .016*cos(k*1.73+j*3.1)+rng.uniform(-.019, .019)
            g.v.append(p+h*((j/7-.5)*.573)+z*((k/10-.5)*.853)-X*(.358+ripple))
            if k>0 and j>0:
                r = o+j*11+k
                g.face((r-12, r-11, r, r-1), 'foil', True)
    for k in SIDES:
        g.box(p+z*k*.314-X*.062, (.692, .611, .068), 'bronze' if i%3 else 'nickel', (X, h, z))
        g.box(p+z*k*.314-X*.415, (.055, .139, .113), 'steel', (X, h, z))
    c = p-h*.278+z*.157
    g.rod(c, c-h*.145, .081, 'nickel')
    g.tube([c-h*.08, c-h*.24-X*.034, c-h*.317-z*.15,
            c-h*.312-z*.43, c-h*.163-z*.52, c-z*.52], .043, 'wash', 7)
    g.box(p-X*.4+h*.07-z*.063, (.024, .122, .216), 'wash' if i in (0, 4, 10) else 'steel', (X, h, z))


def hub(coll, mats):
    g = Kit()
    races(g)
    keeper(g, PHASE[1]-19.)
    pickups(g)
    g.create(coll, mats, 'Split_carrier')
    for s, name in ((-1, 'Hot_header'), (1, 'Return_header')):
        g = Kit()
        header(g, s)
        g.create(coll, mats, name)
    g = Kit()
    for i in range(SUPPORTS):
        strut(g, i)
    g.create(coll, mats, 'Forks_and_feeds')
    g = Kit()
    for i in range(0, N, 2):
        junction(g, i)
    g.create(coll, mats, 'Foil_interface_boxes')


def valves(g, s, cold):
    """Paired isolators, one sleeve per half bank. Amber key lies across a locked valve."""
    c = V((-.49, ROOT+.093, s*.48))
    g.box(c, (.27, .55, .394), 'steel')
    p = c-X*.192
    g.rod(p+X*.073, p-X*.071, .165, 'graphite', 10)
    g.rod(p-X*.051, p-X*.094, .127, 'nickel', 10)
    g.box(p-X*.118, (.074, .297 if cold else .074, .068 if cold else .251),
          'amber' if cold else 'pitch')
    g.rod(c+Y*.249, c+Y*.349, .095, 'silver', 8)


def bearing(g, i):
    g.box((0, ROOT-.095, 0), (1.14, .535, 1.32), 'graphite')
    for r1, r2, r, m in [(.144, .26, .656, 'steel'), (.26, .35, .62, 'nickel'), (.35, .51, .554, 'pitch'),
                      (.505, .599, .588, 'graphite'), (.60, .677, .575, 'steel')]:
        g.rod((0, ROOT+r1, 0), (0, ROOT+r2, 0), r, m, 24)
    for s in SIDES:
        valves(g, s, (i, s) in COLD)
    # Radial bearing races are split either side of the stator.
    for j in range(12):
        a = 2*pi*(j+.5)/12
        p = V((cos(a)*.577, ROOT+.512, sin(a)*.577))
        g.rod(p-Y*.038, p+Y*.093, .054, 'nickel', 6)


def elbow(g, p, q, r, m):
    g.rod(p, p.lerp(q, .37), r*1.05, 'pitch', 10)
    g.rod(p.lerp(q, .34), q, r, m, 12)
    g.rod(p.lerp(q, .62), p.lerp(q, .72), r*1.12, 'nickel', 12)


def hose(g, i, s, x, rot):
    """Feed and return across the pitch joint. The set of the jacket takes up travel."""
    t = .473 if (i, s, x) in OFFSET else 0.
    far = (x*DX[i]<0)
    rng = Random(SEED+13*i+x+4*s)
    p = V((x*1.715-DX[i], ROOT-.646, s*.51))
    a = p+V((x*(.96+t+rng.uniform(-.178, .179)), rng.uniform(-.071,.139), s*rng.uniform(.065,.206)))
    q = rot@V((x*.481, ROOT+.949, s*.41))
    b = p.lerp(q, .27 if far else .64)+V((x*(.819+t), rng.uniform(1.35,1.79) if far else rng.uniform(.646,.89), s*(.176+t*.21)))
    # A compact ferrule holds the end normal to the pivot block.
    d = rot@V((x*.744, ROOT+.949, s*.41))
    path = []
    for j in range(HOSE_STEPS+1):
        f = j/HOSE_STEPS
        v = 1-f
        path.append(p*v**3+a*(3*f*v*v)+b*(3*f*f*v)+d*f**3)
    r = rng.uniform(.060,.095) if x<0 else rng.uniform(.053,.078)
    finish = 'wash' if (x<0 and i%3) else 'nickel' if i%4 else 'foil'
    if (x<0 and (i+2*s)%5==0) or t:
        finish = 'insulator' if s>0 or i in (0,3,14) else 'wash'
    start = len(g.v)
    g.tube(path,r,finish,9)
    if finish in ('insulator','wash'):
        # The cover gathers inside the bend. Hold the ferrules fixed at both
        # ends and carry the same folds through the two hose poses.
        for j,pivot in enumerate(path[1:-1],1):
            crimp = .057*sin(2.32*j+i)+.019*cos(j*1.84+s)
            for k in range(9):
                idx = start+j*9+k
                g.v[idx] += (g.v[idx]-pivot)*(crimp+.046*cos(4*pi*k/9+.3*j))
    elbow(g, q, d, .107, 'steel')
    elbow(g, p, p+X*x*.232, .122, 'steel')
    for j in (5, 14 if far else 12):
        g.rod(path[j-1], path[j], r*1.19, 'graphite' if j==5 or t==0 else 'bronze', 9)
    for j in (1, 2, 3):
        g.rod(path[j], path[j].lerp(path[j+1], .23), r*1.085, 'steel', 8)
    if x==-1 and (s==(-1 if i%2 else 1) or (i,s) in ((3,1),(14,-1))):
        # Split crimp and a short stretch of replacement lagging. All parts
        # are rebuilt in both drive poses, including the short side of the bend.
        j = rng.choice([6,7,8,9])
        g.tube(path[j-1:j+2],r*1.12,'foil' if not t else 'insulator',9)
        c = path[j]
        h = (path[j+1]-path[j-1]).normalized()
        g.rod(c-h*.066,c+h*.066,r*1.36,'graphite',9)
        g.rod(c-h*.035,c+h*.035,r*1.4,'bronze' if i in (1,3,5,13) else 'nickel',9)
        g.box(c-X*r*.91,(.072,.117,.095),'steel')
    # Keep terminal direction, with a small overlap of flexible jacket and ferrule
    g.rod(path[-2], d, r*1.14, 'nickel', 9)


def actuator(g, i, rot):
    side = 1 if DX[i]<0 else -1
    p = V((1.245*side, ROOT-.071, .917))
    q = rot@V((0., ROOT+.786, .913))
    h = (q-p).normalized()
    # Clevis is carried by a fixed cross saddle. Ram projects out of its barrel.
    g.box(p-Y*.233, (.322, .553, .224), 'steel')
    g.rod(p-Z*.172, p+Z*.174, .116, 'nickel', 10)
    g.rod(p, q, .068, 'silver', 10)
    g.rod(p, p+.84*h, .136, 'graphite', 12)
    g.rod(p+.114*h, p+.642*h, .14, 'steel', 12)
    g.rod(p+.79*h, p+.903*h, .144, 'nickel', 12)
    g.rod(q-rot@Z*.125, q+rot@Z*.106, .113, 'nickel', 10)


def flex_kit(i, angle):
    rot = Matrix.Rotation(rad(angle), 3, 'Y')
    g = Kit(moving=True)
    for s in SIDES:
        for x in SIDES:
            hose(g, i, s, x, rot)
    actuator(g, i, rot)
    return g


def drive(coll, mats, i):
    """The pitch change is small. Interpolate the two elastic states about the fixed ends.
    For the longest move (8.8 degrees) the pin chord departs from its arc by <3 mm.
    """
    obj = flex_kit(i, TRIM[i]).create(coll, mats, 'Lines_and_drive_%02d'%i, rad(PHASE[i]), DX[i])
    if i in TRAVEL:
        t0, t1, delta = TRAVEL[i]
        coords = flex_kit(i, TRIM[i]+delta).v
        obj.shape_key_add(name='RING_Neutral')
        key = obj.shape_key_add(name='RING_Take_up', from_mix=False)
        block = obj.data.shape_keys
        block.name = obj.name+'_flexure'
        key.data.foreach_set('co', [v for p in coords for v in p])
        for t, val in ((t0, 0.), (t1, 1.)):
            key.value = val
            key.keyframe_insert('value', frame=t)
        set_easing(block)


def pipes(g, i, s, q, cold):
    """Bank of condenser risers set into the first leaf. Each is pinched into a ferrule."""
    (a, _), (b, _) = folds(i)[:2]
    y = (b-a).normalized()
    x = y.cross(Z)
    condenser_shoe(g, a, x, y, s)
    for k in range(RISERS):
        f = k/(RISERS-1)
        p = q+V((-.037, -.068, s*(f-.5)*.328))
        d = a+y*(.728+.332*f+.036*sin(k*pi*.8))+Z*s*(.186+.879*f)-x*.062
        r = .058 if k%2 else .072
        c = p.lerp(d, .63)-x*.045
        g.rod(p, c, r, 'steel' if cold else 'inlet', 9, .049)
        g.rod(c, d, .049, 'steel' if cold else 'inlet', 8, .029)
        g.rod(c.lerp(d, .78), d, .044, 'steel', 8, .031)
        g.rod(d-y*.028, d+y*.063, .038, 'nickel', 7)
        g.box(d+y*.058+x*.026, (.052, .127, .08), 'steel', (x, y, Z))


def collar(g, i, s):
    """Sheltered hot throat, cooling neck, black keeper band and a routed sensor."""
    cold = (i, s) in COLD
    rng = Random(SEED+i*4+s)
    p = V((-.239, ROOT+1.011, s*.414))
    q = V((-.202, HEEL-.242, s*.55))
    d = (q-p).normalized()
    m = 'graphite' if cold else 'furnace' if s==1 or i%3 else 'refractory'
    # Swaged hot inlet diameter 0.44 m with tapered shoulder, returned cooler to the other face.
    g.rod(p-d*.058, p+d*.125, .264, 'steel', 14)
    g.rod(p+d*.096, p+d*.147, .257, 'temper' if (i, s) in TEMPER else 'nickel', 16)
    g.rod(p+d*.14, p.lerp(q, .44), .23, m, 16, .205)
    g.rod(p.lerp(q, .44), p.lerp(q, .75), .205, m, 16, .153)
    g.rod(p.lerp(q, .75), q, .153, m, 16, .213)
    g.rod(q-d*.077, q+d*.045, .211, 'graphite' if cold else 'inlet', 16)
    g.rod(q+d*.034, q+d*.098, .226, 'steel', 16)
    g.rod((.24, ROOT+1.02, .411*s), (.207, HEEL-.194, .636*s), .168, 'steel', 12, .123)
    mid = p.lerp(q, rng.uniform(.41, .59))
    g.rod(mid-d*.027, mid+d*.027, .217, 'steel' if i%3 else 'nickel', 12)
    if (i, s) in TEMPER:
        g.rod(mid+d*.029, mid+d*.138, .217, 'temper', 16, .193)
        g.rod(mid+d*.134, mid+d*.194, .195, 'bronze', 16, .188)
        g.rod(mid+d*.185, mid+d*.211, .19, 'zircon', 16, .176)
    if cold:
        loop = [p+Y*.11, p-X*.33+Y*.12, p-X*.48+Y*.22, q-X*.42-Y*.08, q-X*.31, q]
        g.tube(loop, .085, 'wash')
        g.rod(loop[3],loop[3].lerp(loop[2],.414),.112,'graphite',10)
        g.rod(loop[3],loop[3].lerp(loop[2],.215),.117,'amber',9)
    else:
        k = 1 if i%2==0 else -1
        g.tube([p-X*.266, p-X*.249+d*.174+Z*.046*k, mid-X*.215-Z*.044*k,
                q-X*.2-Y*.137-Z*.096*k, q-X*.18-Z*.125*k], .028, 'pitch', 6)
    pipes(g, i, s, q, cold)


def root(g, i):
    # Captured spindle. Only the thrust race and outer fairlead rotate with the blades.
    g.rod((0, ROOT+.653, 0), (0, ROOT+1.337, 0), .443, 'graphite', 20)
    g.rod((0, ROOT+.698, 0), (0, ROOT+.79, 0), .594, 'silver', 24)
    g.box((0, ROOT+.883, 0), (.852, .243, 1.291), 'steel')
    g.box((0, ROOT+.791, .735), (.236, .173, .462), 'graphite')
    g.box((.21, HEEL-.115, 0), (.288, .221, 1.87), 'graphite')
    for s in SIDES:
        g.box((0, ROOT+.955, .41*s), (1.063, .211, .348), 'graphite')
        g.rod((.127, HEEL-.116, s*.795), (.194, HEEL+.079, s*.798), .116, 'nickel', 10)
        g.rod((.144, ROOT+.97, s*.215), (.217, HEEL-.061, s*.813), .074, 'nickel', 8)
        collar(g, i, s)


def set_easing(block):
    ac = block.animation_data.action
    ac.name = block.name+'_trim'
    for pt in ac.fcurves[0].keyframe_points:
        pt.interpolation = 'BEZIER'
        pt.handle_left_type = pt.handle_right_type = 'AUTO_CLAMPED'
    base.sync(block, 'S2')


def feather(ob, i):
    ob.rotation_euler.y = rad(TRIM[i])
    if i in TRAVEL:
        t0, t1, delta = TRAVEL[i]
        for t, deg in [(t0, TRIM[i]), (t1, TRIM[i]+delta)]:
            ob.rotation_euler.y = rad(deg)
            ob.keyframe_insert('rotation_euler', index=1, frame=t)
        set_easing(ob)


def folds(i):
    """Slight thermal set survives deployment. The three over-travel stops are permanent."""
    rng = Random(SEED+i)
    height = FOLD[i]
    tip = END-(2.48 if i==SHORT else TIP_LOSS[i])
    widths = [1.91, 2.42, 2.91, 3.25]+[WIDTH]*(LEAVES-3)
    stations = []
    for j in range(LEAVES+1):
        if (i,j) in BENT:
            stress = rng.uniform(.143,.183)*(-1)**j
            if i==0:
                stress *= .44
        else:
            stress = rng.uniform(-.015,.015)
        stations.append((V((height*(-1)**j+stress,HEEL+(tip-HEEL)*j/LEAVES,0)), widths[j]*.5))
    return stations


def skin(g, i, j, p, q, x, wa, wb, mat):
    """Bonded skins. Pressed corners with a line of exposed core around the sandwich."""
    rng = Random(SEED+211*i+17*j)
    y = (q-p).normalized()
    bow = rng.uniform(-.017, .026)
    warp = rng.uniform(-.011, .012)
    chip = (i, j) in CHIPPED
    # first bevel, broad crown, rolled edge / twin plies in a narrow channel
    yz = [0, .023, .034, .056, .15, .32, .51, .74, .87, .94, .966, .977, 1]
    zz = [-1, -.962, -.948, -.892, -.8, -.59, -.33, -.11, .14, .36, .61, .77, .884, .948, .962, 1]
    field = []
    lot = rng.uniform(.89, 1.035)
    age = rng.uniform(-.032, .031) + (.032 if mat=='aged' else 0.)
    # There is no rain in vacuum. The change in white is strongest at the
    # bonded margin, at the clevis feet and where the risers enter the first bay.
    clamp = rng.uniform(.17, .36)
    dose = .337+.102*sin(5.21*i+1.)
    if (i,j) == SWAP:
        lot, age, dose = 1., -.015, 0.
    elif (i,j) in OCHRE:
        lot, age = .855, .082
    elif (i,j)==HEAT_SET:
        lot, age = .695, -.041
    elif (i,j) in DOUBLER:
        lot, age = .832, .013
    flush = FLUSH.get((i,j))

    def point(f, s):
        w = wa*(1-f)+wb*f
        edge = max(0., (abs(s)-.92)/.08)
        end = max(0., 1-min(f, 1-f)/.045)
        clip = edge*end*.037
        notch = max(0., -s-.80)*(1.16 if f==.87 else .374) if chip and f in (.74,.87,.94) else 0.
        z = s*(w-.049-clip-notch)
        rim = min(min(f, 1-f)*2.6, (1-abs(s))*1.59)
        wear = max(0., min(1., (.089-rim)*39.))
        seat = max(0., 1.-abs(w-abs(z)-.32)*3.8)*max(0., 1.-min(f, 1-f)*7.7)
        hot = dose*(max(0., 1.-(j+f)/3.2)**2)*(1.-abs(s)*.41)
        if (i, (1 if s>0 else -1)) in COLD:
            hot *= .27
        mark = 0.
        if flush:
            # A flush scar from the fluid coupler tapers away along the rail.
            mark = .46*max(0., 1.-f*2.41)*max(0., 1.-abs(s*flush-(.61-.15*f))*6.85)
        shade = lot*(1.-wear*clamp)*(1.-.22*seat)*(1.-hot)*(1.-mark)
        shade *= 1.+rng.uniform(-.042,.042)+wear*rng.uniform(-.093,.064)
        field.append((shade*(1.+age+.52*hot-.055*wear),
                      shade*(1.-.28*hot), shade*(1.-1.52*age-.864*hot+.027*wear)))
        d = .047+bow*sin(f*pi)*(1-s*s)+warp*sin(2*f*pi)*sin(s*pi)
        d+=rng.uniform(-.0027, .0027)*(.41+max(edge, end))-.006*wear-.007*seat
        return p.lerp(q, f)+Z*z-x*d
    grid = [[point(f, s) for s in zz] for f in yz]
    m, n = len(yz), len(zz)
    o = len(g.v)
    g.bond[o] = field
    for row in grid:
        g.v.extend(row)
    for row in range(m-1):
        for col in range(n-1):
            a = o+row*n+col
            material = 'baked' if chip and (row,col) in ((7,0),(7,1),(7,2),(8,0),(8,1)) else mat
            g.face((a, a+1, a+1+n, a+n), material, True)
    # Sweep around the edge, leaving a straight bevel glint along the return.
    ring = grid[0]+[row[-1] for row in grid[1:-1]]+grid[-1][::-1]+[row[0] for row in grid[-2:0:-1]]
    ring.reverse()
    mid = (p+q)*.5

    def lip(h, inset):
        return [pt+x*(h-(pt-mid).dot(x))+
                (Z*(pt-mid).dot(Z)+y*(pt-mid).dot(y)).normalized()*inset for pt in ring]
    outer = lip(-.022, .031)
    g.loft([ring, outer], mat, False, False)
    inner = lip(.026, .031)
    g.loft([outer, inner], 'wash', False, False)
    # The back lamina is flat. It returns against the same rolled edge.
    back = lip(.043, 0.)
    g.loft([inner, back], mat, False, False)
    g.sheet(back, mat)
    if (i,j) in STRIKES or (i,j) in DOUBLER:
        # Bonded patches and impact rims follow the bowed sheet. Sample it in
        # panel coordinates so the marks ride the skin through the pitch move.
        def surface(f,s):
            r = next(k for k in range(1,m) if yz[k]>=f)
            c = next(k for k in range(1,n) if zz[k]>=s)
            u = (f-yz[r-1])/(yz[r]-yz[r-1])
            v = (s-zz[c-1])/(zz[c]-zz[c-1])
            return grid[r-1][c-1].lerp(grid[r-1][c],v).lerp(
                grid[r][c-1].lerp(grid[r][c],v),u)
        if (i,j) in STRIKES:
            f,s,count = STRIKES[i,j]
            for k in range(count):
                centre = surface(f+rng.uniform(-.083,.083),s+rng.uniform(-.12,.12))
                size = rng.uniform(.048,.086) if not k else rng.uniform(.022,.048)
                rim = [size*rng.uniform(.77,1.24)*(y*cos(a*.785398)+Z*sin(a*.785398)) for a in range(8)]
                # White chipped lip with a dark, exposed core and one polished facet.
                lip = [centre-x*rng.uniform(.006,.017)+d*.57 for d in rim]
                g.loft([lip,[centre+d+x*.002 for d in rim]], 'packing', False, False)
                g.loft([[centre-x*.006+d*.39 for d in rim],lip], 'nickel', False, False)
                g.sheet([centre-x*.007+d*.42 for d in reversed(rim)], 'pitch')
        if (i,j) in DOUBLER:
            s = DOUBLER[i,j]
            edge = [(-.094,-.10),(.054,-.10),(.105,-.04),(.099,.22),(.034,.25),(-.11,.20)]
            if i==2:
                edge = [(-.082,-.147),(.024,-.19),(.092,-.046),(.066,.211),
                        (.018,.25),(-.075,.221),(-.102,.067)]
            f0,s0 = (.355,.48) if i==0 else (.687,-.39)
            def patch(k,h):
                return [surface(f0+k*a,s0+k*b*s)-x*h for a,b in edge[::s]]
            g.loft([patch(.998,.006),patch(1.,-.012)],'packing')
            g.loft([patch(.917,.012),patch(.969,.004)],'seal')
            c = surface(f0-.026,s0+.211*s)-x*.012
            g.box(c,(.008,.193,.042),'bronze' if i==0 else 'foil',(x,y,Z))


def hinges(g, i, j, a, wa, x, y):
    """Split pin, offset clevises and removable lock. Dark replaced lock on one side."""
    for s in SIDES:
        rng = Random(SEED+311*i+47*j+s)
        c = a+Z*s*(wa-.32)
        # Spread the load of the clevis feet across the folded sheet. A pair
        # of exposed fasteners stays proud of the compression plate.
        dark = s<0 and (i,j) in DARK
        length = rng.uniform(.163,.243)
        pad = c+y*(.067+length*.5)-x*.046
        g.box(pad, (.033, length, .348), 'packing' if not dark else 'pitch', (x,y,Z))
        for d in SIDES:
            t = pad+y*(length*.5-.046)+Z*d*.131
            g.rod(t-x*.009, t-x*.048, .037, 'steel' if not dark else 'nickel', 6)
        g.rod(c-Z*.206, c+Z*.206, .055, 'graphite', 9)
        for d in SIDES:
            g.rod(c+Z*.101*d, c+Z*.165*d, .071, 'steel', 8)
            g.box(c+Z*.13*d+y*.071, (.101, .182, .076), 'nickel', (x, y, Z))
        g.rod(c-Z*.088, c+Z*.088, .079, 'nickel', 10)
        g.box(c-y*.086-x*.028, (.096, .187, .147), 'steel', (x, y, Z))
        if dark:
            g.box(c-y*.144-x*.078, (.079,.234,.222), 'pitch', (x,y,Z))
            g.box(c-y*.201-x*.119, (.022,.066,.133), 'bronze', (x,y,Z))
            g.rod(c-y*.124-Z*.143-x*.102, c-y*.124+Z*.143-x*.102, .037, 'steel', 8)
        else:
            g.box(c-y*.139-x*.078, (.033, .126, .118),
                  'wash' if rng.random()>.22 else 'nickel', (x,y,Z))
    # A second, small, free hinge at midspan relieves the two side bearings.
    g.rod(a-Z*.155, a+Z*.155, .051, 'steel', 8)
    for side in SIDES:
        g.box(a+Z*(.062*side)+y*(side*.056), (.105, .187, .068), 'nickel', (x, y, Z))


def jumper(g, i, j, a, s, w):
    """Short C bend across a hinge. Always on the opening side of a fold."""
    k = (-1)**j
    rng = Random(SEED+237*i+j*11+s)
    c = a+Z*s*(w-.697+rng.uniform(-.084,.079))
    r = .15+rng.uniform(-.048, .052)
    reach = rng.uniform(.012,.054)
    skew = rng.uniform(-.075,.11)
    path = []
    for n in range(11):
        t = n*pi/10
        path.append(c+Y*(r*cos(t))+X*k*(.024+(r+reach)*sin(t))+Z*s*skew*sin(t))
    g.tube(path, .031, 'steel' if (j+i)%3 else 'nickel', 6)
    for p in (path[0], path[-1]):
        g.rod(p-X*k*.03, p+X*k*.05, .048, 'steel', 8)
        g.rod(p+X*k*.046, p+X*k*.069, .046, 'bronze' if j in (3, 5) else 'nickel', 7)


def doubler(g, q, x, y):
    """Field repair at the tip. A thin doubler and joggled corners under preloaded straps."""
    p = q-y*.49+Z*.847-x*.071
    a = cos(.071)*y+sin(.071)*Z
    b = x.cross(a)
    # Trimmed diagonally at one end to fit the spare seal. Laminate under clips.
    boundary = [(-.447, -.691), (-.386, -.736), (.29, -.736), (.357, -.672),
              (.359, .57), (.288, .62), (-.134, .62), (-.453, .342)]
    g.loft([[p+a*f+b*z+x*d for f, z in boundary] for d in (-.006, .026)], 'baked')
    g.loft([[p+a*f*.953+b*z*.952+x*d for f, z in boundary] for d in (-.019, -.004)], 'foil')
    for k, z in enumerate([-.576, .29]):
        g.box(p-x*.034+b*z, (.035, .904, .106), 'nickel' if k else 'bronze', (x, a, b))
        for d in SIDES:
            t = p+b*z+a*d*.332
            g.rod(t-x*.046, t-x*.068, .048, 'steel', 6)
    g.box(p-x*.031+a*.252, (.024, .109, .807), 'wash', (x, a, b))
    g.box(p-x*.058+a*.19-b*.485, (.017, .17, .317), 'amber', (x, a, b))
    g.box(p-x*.026-a*.399-b*.219, (.025, .129, .503), 'wash', (x, a, b))
    # Pair of braided shunts over a shorted channel, clamped to the edge rail.
    for k in SIDES:
        t = q-y*(.77+.20*k)+Z*1.681
        g.rod(t-y*.093,t+y*.093,.087,'nickel',9)
        u = p+b*(.445+.068*k)-a*.264
        g.rod(u,u-x*.146,.055,'steel',8)
        g.tube([t,t-x*.118,t-x*.151-Z*.113,u-x*(.164+.034*k)+b*.123,
                u-x*.116],.037,'steel' if k<0 else 'foil',7)
    t = p-a*.44-b*.443
    g.rod(t+x*.045,t-x*.091,.071,'graphite',10)
    g.rod(t-x*.088,t-x*.104,.043,'nickel',6)


def spall(g, p, x, y, w, i):
    """Exposure at torn edge of a single bonded panel, backed by oxidised metal."""
    rng = Random(SEED+i)
    for _ in range(14):
        t = rng.uniform(.241, .724)
        z = .159+.189*(.94-abs(t-.383)*1.86)+rng.uniform(.0, .174)
        c = p-y*t-Z*(w-z)-x*.065
        l = rng.uniform(.048, .148)
        w0 = rng.uniform(.018, .061)
        g.sheet([c-y*l, c+Z*w0, c+y*l*.64+Z*w0*.38, c+y*l-Z*w0*.27, c-Z*w0*.6],
                rng.choice(['silver', 'baked', 'temper']))


def witness(g, a, w, x, y, s):
    # Small paired survey fiducials. Clear of the wetted channels.
    p = a+Z*(w-.155)*s+y*.309
    g.rod(p-x*.041, p-x*.068, .111, 'pitch', 16)
    g.rod(p-x*.067, p-x*.076, .087, 'china', 16)
    g.rod(p-x*.074, p-x*.081, .039, 'graphite', 10)


def slab(g, i, j, u, v, rng):
    a, wa = u
    b, wb = v
    y = (b-a).normalized()
    x = y.cross(Z)
    p = a+y*.054
    q = b-y*.054
    mat = 'spare' if (i, j)==SWAP else rng.choice(('mica', 'mica', 'mica', 'china', 'aged'))
    skin(g, i, j, p, q, x, wa, wb, mat)
    for s in SIDES:
        # Edge extrusions protect both outboard coolant galleries. Each has
        # an exposed swage and an interrupted, darker band at the joint.
        t = p+Z*((wa-.022)*s)-x*.012
        u1 = q+Z*((wb-.022)*s)-x*.012
        g.rod(t, u1, .053, 'steel' if s<0 else 'nickel', 10)
        g.rod(t, t.lerp(u1,.085), .072, 'graphite' if j%3 else 'steel', 8)
        g.rod(u1.lerp(t,.048), u1, .068, 'nickel' if s<0 else 'steel', 8)
        if (i,j) in BENT:
            g.rod(t.lerp(u1,.124), t.lerp(u1,.267), .083, 'bronze', 10)
            # A reshimmed stop with an offset brace where the scissor overran.
            if s==(-1 if i!=4 else 1):
                foot = t.lerp(u1,.184)
                end = foot-Z*s*.305-y*.099-x*.044
                g.rod(foot-Z*s*.03,end,.062,'steel',9)
                g.box(end,(.083,.223,.125),'packing',(x,y,Z))
                g.rod(end-x*.037,end-x*.083,.047,'graphite',6)
    if j:
        hinges(g, i, j, a, wa, x, y)
        for s in SIDES:
            jumper(g, i, j, a, s, wa)
    if (i, j) in CHIPPED:
        spall(g, q, x, y, wb, i)
    if (i, j) in TARGETS:
        witness(g, p, wa, x, y, TARGETS[i, j])
    if i==PEELED and j==LEAVES-1:
        peel(g, q-x*.054, x, y, wb)
    if i==SHORT and j==LEAVES-1:
        doubler(g, q, x, y)


def peel(g, p, x, y, w):
    """Face sheet delamination. Curve around the diagonal crease without stretching."""
    c = p-Z*(w-.095)-y*.035
    a = c+Z*1.87
    b = c-y*1.81
    g.sheet([a, b, c], 'baked')
    m = (a+b)*.5
    axis = (b-a).normalized()
    u = (c-m)-axis*(c-m).dot(axis)
    span = u.length
    u.normalize()
    scale = span/2.61
    n = 21
    o = len(g.v)

    def curl(i, j):
        t = i/n
        d = a.lerp(b, j/max(1, n-i)).lerp(c, t)-m
        ang = 2.61*t+.19*sin(5.19*t+d.dot(axis)*1.343)*t
        ruffle = (.083*sin(d.dot(axis)*6+t*2.8)+.029*sin(14*d.dot(axis)+8*t))*t
        return m+axis*d.dot(axis)+u*(scale*sin(ang)+ruffle)-x*(scale*(1-cos(ang))+ruffle*.54+.01)
    for i in range(n+1):
        g.v.extend([curl(i, j) for j in range(n-i+1)])
    for i in range(n):
        for j in range(n-i):
            k = o+j
            l = k+n+1-i
            g.face((k, l, k+1), 'seal', True)
            if j<n-i-1:
                g.face((k+1, l, l+1), 'seal', True)
        o+=n+1-i
    for d in (0, 1):
        g.tube([curl(i, (n-i)*d) for i in range(n+1)], .019, 'nickel', 6)
    # Flecks of still-adhering facing follow the tear, leaving most of the
    # brown core dark and clean. The little steps break the knife-straight rim.
    rng = Random(SEED+901)
    for k in range(14):
        t = (k+.5)/14
        s0 = a.lerp(b,t)-x*.006
        s1 = s0+axis*rng.uniform(.04,.135)
        g.sheet([s0,s1,s1+u*rng.uniform(.02,.107)-x*.026,s0+u*.045-x*.017],
                rng.choice(['packing','wash','foil']))


def tip_cap(g, i, q, w, s):
    """Fork over the last knee, pull-down pad and small pinched gas port."""
    a = q+Z*s*(w+.083)
    b = a-2*q.x*X
    g.rod(a, b, .051, 'steel', 8)
    g.rod(a-Z*s*.164, a+Z*s*.117, .092, 'nickel', 8)
    g.rod(b-Z*s*.046, b+Z*s*.08, .061, 'steel', 8)
    g.box(a-Z*s*.12, (.17, .165, .16), 'graphite')
    if s==1 or i in (0, 3, 6, 13):
        d = q-Z*(-w+.245)*s
        l = .188 if (i%4==0 or i==SHORT) else .113
        g.rod(d-Y*.174, d+Y*l, .074, 'steel', 10)
        g.rod(d+Y*l, d+Y*(l+.067), .039, 'nickel', 8)
        g.box(d+Y*(l+.076), (.035, .059, .091), 'bronze')


def closure(g,i,q,w):
    """Terminal return plenum and captive tool sockets. Four wings retain an
    arched guard over the pinched port, two retain the earlier stay design.
    """
    rng = Random(SEED+1093+i)
    t = q+Y*.018
    g.rod(t-Z*(w-.053),t+Z*(w-.053),.064,'nickel' if i in (0,1,4,12) else 'steel',10)
    for s in SIDES:
        k = t+Z*s*(w-.192)
        g.rod(k-Z*.148,k+Z*.148,.094,'graphite',10)
        g.rod(k-Z*.071,k+Z*.071,.097,'wash' if i!=SHORT else 'bronze',10)
        # Lock pulled over the edge frame. A little of the cap is left visible.
        p = k-Z*s*.303
        g.box(p-Y*.042,(.157,.188,.141),'steel')
        g.rod(p-X*.08,p-X*.123,.045,'nickel',6)
    if i in (0,3,5,13):
        h = rng.uniform(.288,.444)
        a = t+Z*(w-.737)
        b = t+Z*(w-.054)
        g.rod(a-Z*.064,a+Z*.064,.091,'graphite',10)
        path = [a,a+Y*(h*.7),a+Y*h+Z*.088,b+Y*(h+.047)-Z*.141,
                b+Y*(h-.033)-Z*.031,b+Y*(h-.12),b]
        g.tube(path,.041,'nickel',8)
        g.rod(path[2],path[3],.056,'amber' if i==3 else 'steel',10)
    if i in (1,14):
        p = t-Z*(w-.099)
        k = t+Y*.324-Z*(w-.294)
        g.rod(p,k,.051,'steel',8)
        g.rod(t-Z*(w-1.034),k,.034,'nickel',8)
        g.rod(k-X*.124,k+X*.072,.095,'pitch',10)
        g.rod(k-X*.137,k-X*.115,.067,'wash',9)


def scissors(g, i, stations, s):
    """Diamond deployer beyond the two edges. Dark pins and glancing flat links."""
    for j, ((a, wa), (b, wb)) in enumerate(zip(stations, stations[1:])):
        for k in SIDES:
            p = V((a.x*k, a.y, s*(wa+.082+k*.034)))
            q = V((b.x*k, b.y, s*(wb+.082+k*.034)))
            d = (q-p).normalized()
            e = d.cross(Z).normalized()
            g.box((p+q)*.5, (.071, (q-p).length+.048, .047),
                   'nickel' if k==-1 else 'steel', (e, d, e.cross(d)))
        g.rod(p-Z*.168*s, p+Z*.088*s, .078, 'steel', 9)
        g.rod(p+Z*.082*s, p+Z*.111*s, .042, 'wash', 8)
        r = V((-a.x, a.y, s*(wa+.082)))
        g.rod(r-Z*.064*s, r+Z*.087*s, .063, 'nickel', 8)
        c = V((0., (p.y+q.y)/2, s*((wa+wb)*.5+.082)))
        g.rod(c-Z*.07*s, c+Z*.069*s, .066, 'graphite', 8)
        g.rod(c+Z*.059*s, c+Z*.081*s, .039, 'nickel', 7)
        if j==0:
            g.rod(p, r, .061, 'steel', 8)
    tip_cap(g, i, b, wb, s)


def bank(g, i):
    """Assemble around local Y so all solid components move together on one bearing."""
    root(g, i)
    stations = folds(i)
    rng = Random(SEED+101*i)
    for j in range(LEAVES):
        slab(g, i, j, stations[j], stations[j+1], rng)
    for s in SIDES:
        scissors(g, i, stations, s)
    closure(g,i,*stations[-1])


def build():
    """Entry point for build.py. Only the leading RING collection is unprefixed."""
    coll = bpy.data.collections.new('RING')
    bpy.context.scene.collection.children.link(coll)
    mats = finishes()
    hub(coll, mats)
    for i in range(N):
        f = Kit()
        bearing(f, i)
        drive(coll, mats, i)
        f.create(coll, mats, 'Journal_%02d'%i, rad(PHASE[i]), DX[i])
        g = Kit()
        bank(g, i)
        g.create(coll, mats, 'Bank_%02d'%i, rad(PHASE[i]), DX[i], i)
