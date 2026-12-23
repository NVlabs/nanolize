"""Eagle RCS clusters and the four guards installed on the descent stage.

Ref. LOOK 10, 14, 16, 17. Dimensions in metres. The two inherited pivots
per station are important: jets leave with the ascent stage, shields stay.
All geometry lives in LM local space or the local axes of those pivots.
"""
import math
import random
from math import sin, cos, exp, tau, radians, sqrt
from types import SimpleNamespace

import bpy
from mathutils import Vector as V
import base
import shared

SEED = 5061969
SIDES = (-1, 1)
JET_DATUM = .083                            # shared.eagle Jet origin
# At the nearest camera a mouth spans 28 px. 40 radial steps put chord
# error below .05 px and leave room for the return and throat shoulders.
BELL_N = 40
BEADS = 8
# Heat tint varies with service. Pairs in order X, Y, up, down.
HOT_PAIRS = ((1,3), (0,2), (0,3), (1,2))
SHOE_N = 24
# Interval boundaries coincide across the insulation and its closures.
INBOARD_TIE = (.781,.812,.843,.873)
OUTBOARD_TIE = (.162,.184,.207)
PLEATS = (0.,.04,.08,.12, *OUTBOARD_TIE, .24,.28,.32,.36,.4,.44,.48,.52,
          .56,.6,.64,.68,.72,.75, *INBOARD_TIE, .916,.96,1.)
# Widths in eighths of a turn round the boot, at the quad and at the root.
LAP_WIDTHS = ((.36,.76),(.30,.15),(.65,.225),(.24,.505))
HOOD_LIFT = .004
BAND_LIFT = .0078                          # clear the raised hem at both ties
CLASPS = ((8,15),(10,),(12,),(7,16))
RIPPLED = ((0,1),(2,-1),(3,1))
SECTOR = radians(47)
CANT = radians(10)
SHIELD_U, SHIELD_V = 48, 82
FOLDS = (34, 25, 43, 21)
LOWER_HEADS, UPPER_HEADS = 30, 8
RIVETS = 40                                # along each of the side channels
X, Y, Z = base.X, base.Y, base.Z
ZERO = V((0, 0, 0))


def parts(parent, kind):
    return sorted((o for o in parent.children
                   if o.get('factory', '').split('.', 2)[:2] == ['LM', kind]),
                  key=lambda o: o.name)


class Mesh:
    """Batch small fixed parts belonging to one parent, with per-face finishes."""
    def __init__(self):
        self.v, self.f, self.mats, self.idx, self.smooth = [], [], [], [], []

    def face(self, ids, mat, smooth=False):
        if mat not in self.mats:
            self.mats.append(mat)
        self.f.append(tuple(ids))
        self.idx.append(self.mats.index(mat))
        self.smooth.append(smooth)

    def grid(self, rows, mat, closed=False, caps=False, smooth=True, flip=False):
        n, start = len(rows[0]), len(self.v)
        for j, row in enumerate(rows):
            self.v.extend(row)
            if j:
                a = start + (j - 1)*n
                for i in range(n if closed else n-1):
                    l, r = a + i, a + (i+1)%n
                    face = (l, r, r+n, l+n)
                    self.face(face[::-1] if flip else face,
                              mat[j-1] if isinstance(mat, list) else mat, smooth)
        if caps:
            lower = range(start+n-1, start-1, -1)
            upper = range(len(self.v)-n, len(self.v))
            self.face(lower[::-1] if flip else lower, self.mats[self.idx[-1]])
            self.face(upper[::-1] if flip else upper, self.mats[self.idx[-1]])

    def rod(self, a, b, radius, mat, n=10, end=None):
        a, b = V(a), V(b)
        d = (b - a).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        circle = [u*cos(tau*i/n) + v*sin(tau*i/n) for i in range(n)]
        self.grid([[a + radius*q for q in circle], [b + (end or radius)*q for q in circle]],
                  mat, True, True, smooth=n>7)

    def box(self, o, x, y, z, mat):
        # x, y, z are half axes
        self.grid([[o+s*z-x-y, o+s*z+x-y, o+s*z+x+y, o+s*z-x+y] for s in SIDES],
                  mat, True, True, False, x.cross(y).dot(z)<0)

    def data(self, name, sharp=None):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        for mat in self.mats:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index', self.idx)
        mesh.polygons.foreach_set('use_smooth', self.smooth)
        mesh.update()
        if sharp:
            mesh.set_sharp_from_angle(angle=radians(sharp))
        return mesh

    def replace(self, ob, sharp=None):
        install(ob, self.data(ob.name + ' shell', sharp))

    def add(self, k, name, parent, sharp=None):
        return k._obj(name, self.data(k._name(name), sharp), ZERO, ZERO, parent)


def install(o, mesh):
    """Leave factory objects and their parents in place, re-fit their mesh."""
    old = o.data
    o.modifiers.clear()
    o.location = ZERO
    o.rotation_mode = 'XYZ'
    o.rotation_euler = ZERO
    o.scale = (1, 1, 1)
    o.data = mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)


def temper(mat, colours):
    """Axial bands on the extensions like LOOK 16/17. Very little colour
    survives at the shot distance. Softly break up the boundaries on the metal.
    """
    nt = mat.node_tree
    node, link = nt.nodes.new, nt.links.new
    coords = next(n for n in nt.nodes if n.type=='TEX_COORD')
    noise = next(n for n in nt.nodes if n.type=='TEX_NOISE')
    axis = node('ShaderNodeSeparateXYZ')
    axis.location = (-730,510)
    link(coords.outputs['Object'],axis.inputs[0])
    skew = node('ShaderNodeMath')
    skew.location = (-530,480)
    skew.operation = 'MULTIPLY_ADD'
    skew.inputs[1].default_value = .023
    link(noise.outputs['Fac'],skew.inputs[0])
    link(axis.outputs['Z'],skew.inputs[2])
    ramp = node('ShaderNodeValToRGB')
    ramp.location = (-305,495)
    ramp.color_ramp.interpolation = 'EASE'
    stops = ramp.color_ramp.elements
    stops.remove(stops[1])
    for j,(z,colour) in enumerate(zip((.089,.129,.166,.182,.195,.209,.228),colours)):
        e = stops[0] if j==0 else stops.new(z)
        e.position = z
        e.color = shared._rgba(colour)
    link(skew.outputs[0], ramp.inputs[0])
    link(ramp.outputs['Color'],nt.nodes['Principled BSDF'].inputs['Base Color'])


def finishes(k):
    m = SimpleNamespace()
    def stock(name):
        return bpy.data.materials['JETS_' + name]
    m.black, m.dural, m.tape = stock('Pyromark'), stock('Skin 2024'), stock('Tape')
    m.lip, m.void = stock('Machined lip'), stock('Void')
    m.burnish = k.mat('Swaged beads', '939496', .90, .272, noise=38)
    m.cobalt = k.mat('Extension alloy', '69696B', .89, .18, noise=25)
    m.warm = k.mat('Temper', '806960', .88, .199, noise=19)
    # Mostly uniform polish between the beads. Keep the brushed bands in
    # the alloy without breaking the thin axial reflections into specks.
    for metal in (m.warm, m.cobalt, m.burnish):
        rough = next(n for n in metal.node_tree.nodes if n.type == 'MAP_RANGE')
        rough.inputs[3].default_value = metal.roughness - .035
        rough.inputs[4].default_value = metal.roughness + .035
    # The straw / plum / blue transition is on the wall between the
    # smoother raised beads. Restrict darkening to the hot metal itself.
    temper(m.cobalt, ('414047','74717B','969296','A69276','846B6D','546684','778494'))
    temper(m.warm, ('342F2B','514641','75645B','9E7950','854F48','64465B','485970'))
    m.lip.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .21
    m.lip.roughness = .21
    m.hot_lip = k.mat('Tempered return', 'AEA8A1', .90, .27, noise=23)
    m.inner = k.mat('Bore', '5D5853', .62, .45, noise=37)
    m.liner = k.mat('Oxidised bore', '494343', .51, .468, noise=33)
    m.recess = k.mat('Throat shoulder', '292628', .43, .49, noise=45)
    m.returned = k.mat('Spun return', 'A8A29A', .815, .303, noise=28)
    m.trim = k.mat('Crimp', '9E9C98', .83, .36, noise=46)
    m.tube = k.mat('Satin stay', 'ACAEAC', .76, .35, noise=30)
    m.steel = k.mat('Dull stay', '797670', .804, .378, noise=36)
    m.tie = k.mat('Cross stay', 'ADA59A', .78, .328, noise=27)
    m.brace = k.mat('Boom stay', '9E988E', .77, .338, noise=25)
    m.sleeve = k.mat('Coupling', '544D46', .78, .33, noise=21)
    m.braid = k.mat('Bond wire', '7C7466', .79, .414, noise=47)
    m.edge = k.mat('Return', '5D5753', .7, .41)
    m.ni = stock('Nickel blanket')
    # Shared metre-scale foil map. On the backed shields it is held taut.
    def facing(name, col, metal, rough, relief):
        f = m.ni.copy()
        f.name = 'JETS_' + name
        f.diffuse_color = shared._rgba(col)
        f.metallic, f.roughness = metal, rough
        for node in f.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                node.inputs['Base Color'].default_value = f.diffuse_color
                node.inputs['Metallic'].default_value = metal
            if node.type == 'MAP_RANGE':
                node.inputs[3].default_value = rough - .12
                node.inputs[4].default_value = rough + .12
            if node.type == 'BUMP':
                node.inputs['Distance'].default_value *= relief
        return f
    m.back = facing('Guard facing', '92908F', .921, .324, .056)
    m.ferric = k.mat('Rolled Inconel', '7D7873', .83, .383, noise=29)
    m.hem = k.mat('Folded channel', '504A46', .75, .388, noise=32)
    # Finer transverse folds bunch across the tension direction.
    tree = m.back.node_tree
    tex = next(n for n in tree.nodes if n.type == 'TEX_IMAGE')
    scale = tex.inputs[0].links[0].from_node
    fit = tree.nodes.new('ShaderNodeVectorMath')
    fit.location=(-960,-740)
    fit.operation='MULTIPLY_ADD'
    fit.inputs[1].default_value=(.53,.64,1.)
    offset = tree.nodes.new('ShaderNodeObjectInfo')
    offset.location=(-1170,-932)
    # Successive shields were cut from different areas of stock. Sample
    # a fixed offset for each object, independent of the inspection turn.
    tree.links.new(offset.outputs['Random'],fit.inputs[2])
    tree.links.new(scale.inputs[0].links[0].from_socket, fit.inputs[0])
    tree.links.new(fit.outputs[0],scale.inputs[0])
    # The more tightly bound aft panels carry softer reflections in
    # the oblique return light. Keep the same unpainted foil grain.
    m.aft = m.back.copy()
    m.aft.name = 'JETS_Aft facing'
    m.aft.diffuse_color = shared._rgba('868280')
    m.aft.roughness = .36
    for n in m.aft.node_tree.nodes:
        if n.type == 'MAP_RANGE':
            n.inputs[3].default_value, n.inputs[4].default_value = .28,.44
        elif n.type == 'BSDF_PRINCIPLED':
            n.inputs['Base Color'].default_value = m.aft.diffuse_color
    m.wrap = facing('Bare Inconel', '867B71', .909, .353, .76)
    m.flange = facing('Collar facing', '807C77', .895, .347, .65)
    m.cuff = facing('Boom lining', '78726A', .922, .314, .605)
    m.seal = facing('Bonded return', 'A17952', .82, .356, .205)
    m.patch = facing('Folded nickel', 'BCB9B1', .87, .31, .49)
    m.edgeband = k.mat('Amber seam', '704525', .83, .395, noise=39)
    m.ash = facing('Coated apron', '1F2023', .05, .638, .15)
    # The sprayed face is much more diffuse than the exposed alloy.
    # Hold a dark wrap above the folded junction even towards the Sun.
    m.ash.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = .18
    m.dark = facing('Aft hood', shared.CARBON, .12, .56, .26)
    return m


def extension(m, warm):
    """Thin spun cobalt alloy. Metal continues over the cut edge into the bore.
    Each row gives radius, Z and the material arriving at that station.
    """
    r = shared.LM_JET_D / 2
    h = base.JET_EXIT - JET_DATUM
    mat = m.warm if warm else m.cobalt
    section = [(.046, 0, None), (.046, .057, m.edge), (.050, .058, m.trim),
               (.050, .063, m.trim), (.041, .065, m.edge), (.0284, .074, m.black),
               (.0284, .079, mat)]
    # Raise a narrow stiffener over the unbroken conical wall. The ring
    # shoulders roll over at the sides without scalloping the flats between.
    for i in range(BEADS):
        z = .0878 + i*.0172
        u = (z-.079)/(h-.079)
        a = .0284 + u*(r-.0291) + .0024*sin(math.pi*u)
        section.extend([(a, z, mat), (a+.00194, z+.00127, m.edge),
                        (a+.00269, z+.00354, m.burnish), (a+.00140, z+.00458, mat)])
    # Rolled return. Preserve the mouth plane and OD while carrying a
    # narrow reflection round the lip onto the darker wall of the bore.
    bore = m.liner if warm else m.inner
    # All cut edges carry a polished thread of silver. Temper only the
    # return inside the hotter bells so the two pairs reflect differently.
    lip = m.hot_lip if warm else m.lip
    section.extend([(r-.00215, h-.0072, mat), (r-.00067, h-.0049, m.trim),
                    (r, h-.00265, m.lip), (r-.00024, h-.00112, m.lip),
                    (r-.00112, h-.00030, m.lip), (r-.00220, h, m.lip),
                    (r-.00362, h-.00019, lip), (r-.00460, h-.00093, lip),
                    (r-.00510, h-.00240, lip), (r-.00531, h-.0057, m.returned),
                    (.0658, .211, m.returned), (.0636, .202, m.inner),
                    (.0596, .188, bore),
                    (.0461, .141, bore), (.0262, .079, bore),
                    (.0241, .070, m.recess), (.0241, .050, m.recess)])
    mesh = Mesh()
    mesh.grid([[(a*cos(tau*j/BELL_N), a*sin(tau*j/BELL_N), z) for j in range(BELL_N)]
               for a, z, _ in section], [s[2] for s in section[1:]], closed=True)
    return mesh.data('JETS_Spun bell ' + ('warm' if warm else 'cool'), sharp=33)


def jets(q, pos, bells, hot):
    sx, sy = (1 if c>0 else -1 for c in pos[:2])
    available = parts(q, 'Jet')
    for i, d in enumerate((sx*X, sy*Y, Z, -Z)):
        j = max(available, key=lambda a: a.location.dot(d))
        j.location = JET_DATUM*d
        j.rotation_mode = 'QUATERNION'
        j.rotation_quaternion = d.to_track_quat('Z', 'Y')
        install(parts(j, 'Jet exit')[0], bells[i in hot])
        # Keep the shared occluding recess deep inside the tube.
        throat, = parts(j, 'Jet throat')
        throat.location.z = .0447
        throat.scale = (1.04, 1.04, .85)


def rod(o, a, b, r, mat):
    """Fit an inherited straight tube exactly to the two eyes."""
    a,b = V(a),V(b)
    o.location = (a+b)*.5
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = (b-a).to_track_quat('Z','Y')
    x,y,z = o.data.vertices[0].co
    o.scale = (r/abs(x), r/abs(x), .5*(b-a).length/abs(z))
    o.material_slots[0].link = 'OBJECT'
    o.material_slots[0].material = mat


class Sector:
    """90 degree full cone, cut to 47 degrees around its axis.
    The middle generator runs ten degrees outboard towards the bottom.
    +X goes away from the cabin. v=1 is the narrow, upper edge.
    """
    def __init__(self, i, w):
        self.i = i
        self.w = w
        self.R = X*cos(radians(45)-CANT) - Z*sin(radians(45)-CANT)
        self.A = -X*sin(radians(45)-CANT) - Z*cos(radians(45)-CANT)
        self.slant = (1.064 if base.QUADS[i][1] < 0 else .946) / cos(CANT)
        self.r = .282
        self.p = .307*X

    def arc(self,v):
        return (self.r+self.slant*(1-v)/sqrt(2))*SECTOR*.5

    def across(self,u,v):
        """Developed distance from the high crease at this slant station."""
        i = self.i
        t = self.slant*(1-v)
        sign = 1 if i in (0,3) else -1
        path = (.08,-.24,.26,-.15)[i] + .148*sin(5*v+i) - .049*sin(8*v+2*i)
        slip = .007*sin(31*t+i)*exp(-((t-.39)/.21)**2)
        return (sign*u-path)*self.arc(v) + slip

    def point(self, u, v, depth=0):
        t = u*SECTOR*.5
        rad = self.R*cos(t)+Y*sin(t)
        centre = self.p - self.slant*v*(X*sin(CANT)-Z*cos(CANT))
        r = self.r + self.slant*(1-v)/sqrt(2)
        # Slight set at the margins. Keep the crimp, both sheets and the
        # holes registered even on the three rippled binding ends.
        x = .0021*sin(7*v + self.i*1.7 + 3*u)
        # A local set in the side channel where the facing has been pulled
        # over the bottom corner. Both sheets and all fasteners stay captive.
        x += .0062*exp(-((v-.143)/.078)**2)*max(0.,u*(-1)**self.i)**3
        if (self.i, 1 if u>0 else -1) in RIPPLED:
            x += .0057*exp(-7*(1-v))*sin(58*v+1.7*self.i)*abs(u)**4
        return centre + (rad-self.R)*r + (depth+x)*((rad-self.A)/sqrt(2))

    def deck(self, radius, sideways, z):
        """Attach to the diagonal bay itself, not its nearest leg."""
        x, y, _ = base.QUADS[self.i]
        n = V((math.copysign(1,x),math.copysign(1,y),0)).normalized()
        pt = n*radius + Z.cross(n)*sideways + Z*z
        return self.w.matrix_basis.inverted() @ pt


def creases(s):
    """Short folds running away from the high seam of the loose facing."""
    i = s.i
    rng = random.Random(SEED + 19*i)
    rand = rng.uniform
    out = []
    for _ in range(FOLDS[i]):
        side = rng.choice(SIDES)
        x = side*rand(.008,.180)
        t = rand(.11,.87)
        angle = side*rand(.12,.78) + .25*sin(9*t)
        width = rand(.014,.033)
        h = rand(.004,.010)*rng.choice((1,1,-.69))
        out.append((x,t,cos(angle),sin(angle),rand(.058,.175),width,h))
    # Three short tucks off the upper binding, opening as they run down
    # the panel. Give each a short hard edge and a long shallow return.
    for j in range(3):
        t = (.218,.32,.46)[j]+rand(-.021,.021)
        angle = rand(.23,.52) if j!=1 else -rand(.38,.56)
        out.append((rand(-.067,-.02),t,cos(angle),sin(angle),
                    rand(.138,.172),rand(.024,.032),rand(.005,.008)))
    # Pinched corner. Several folds open from one clamp, as in LOOK 16.
    # px is measured across the panel, pt down its slant.
    sign = 1 if i in (0,3) else -1
    side = sign*(-1)**i
    v = (.081,.104,.112,.072)[i]
    x0 = s.across(.74*(-1)**i,v)
    t0 = (1.-v)*s.slant
    for j in range(4):
        angle = side*(.24 + j*.32 + rand(-.065,.065))
        c,d = cos(angle),sin(angle)
        half = rand(.076,.163)
        out.append((x0-side*half*c,t0-side*half*d,c,d,half*1.42,
                    rand(.019,.031),rand(.007,.013)*(1 if j%2 else -.82)))
    # Three groups of transverse creases end at the rolled edges. Stretch
    # the tightly clamped end into a point and let the centre relax.
    for j, v in enumerate((.216,.415,.674)):
        v += rand(-.049,.052)
        edge = (-1)**(i+j)
        x0, t0 = s.across(.886*edge,v), (1.-v)*s.slant
        offset = sign*edge
        for l in range(3):
            angle = -.53+.52*l+rand(-.117,.117)
            c,d = cos(angle),sin(angle)
            length = s.arc(v)*rand(.33,.62)
            out.append((x0-offset*c*length,t0-offset*d*length,c,d,
                        length*1.12,rand(.012,.025),rand(.005,.012)))
    # Compression breaks the long crest into alternating mountain and valley
    # folds. Keep the opposite half of the facing in tension. A group of
    # short angled ridges runs into a larger one near each pinch.
    for y in (.20,.42,.64,.82):
        t = s.slant*(y + rand(-.066,.056))
        a = rand(.17,.62) * rng.choice(SIDES)
        x = rand(-.042,.062)
        direction = rng.choice(SIDES)
        for j in range(rng.randint(3,5)):
            offset = rand(-.047,.047)
            angle = a+offset*7
            width = rand(.013,.028)
            out.append((x+direction*abs(offset),t+offset,cos(angle),sin(angle),
                        rand(.069,.138),width,rand(.004,.008)*(-1)**j))
    # Higher tension on the aft covers. Two wide facets turn the lunar
    # reflection where they join on the bias beneath the upper saddle.
    if i in (1,3):
        out.extend([(.064,.42,.34,.94,.304,.034,.018),
                    (-.028,.58,-.3,.954,.282,.032,.015),
                    (.095,.68,.68,.733,.167,.033,-.009)])
        # Fan from one clamp in the wide hem. The long middle fold
        # tapers into the field under tension at the opposite edge.
        origin = s.across(.21 if i==1 else -.32,.064)
        for j, length in enumerate((.11,.159,.233,.167,.101)):
            a = -2.1+.298*j+rand(-.061,.061)
            c,d = cos(a),sin(a)
            out.append((origin+length*c,s.slant*.93+length*d,c,d,
                        1.14*length,rand(.021,.033),rand(.009,.016)))
    return out


def buckle(s, u, v, rng, folds):
    """Three uneven folds between the end channels of a thin metal blanket.
    The broad low side stays smooth. The tighter side breaks into a fan of
    shallow creases under the clamp. All four margins return to the channel.
    """
    i = s.i
    arc = s.arc(v)
    t = (1-v)*s.slant
    x = s.across(u,v)
    # One kink at a different height in each high fold. A long straight
    # trough otherwise throws an unbroken black reflection at grazing angles.
    kink = exp(-((v-(.31,.53,.376,.46)[i]-.37*x)/.067)**2)
    # A second, smaller set where the high crease runs out towards
    # the upper crimp. The valley opens out, and closes again at the tuck.
    pinch = exp(-((t-(.28,.25,.324,.195)[i]+.54*x)/.059)**2)
    x += .024*kink - .015*pinch
    width = .017 + .026*t + .003*sin(14*t+i)
    ridge = exp(-abs(x/width)**1.08)
    trough = exp(-((x+1.34*width)/(.75*width))**2)
    roll = ((.017+.007*cos(16*v+i))*ridge - .004*trough)*(1.-.89*kink-.62*pinch)
    crease = x - .013*sin(11*v+2*i) - 2.4*width
    roll += .010*exp(-abs(crease/(.98*width))**1.2)
    crease = x + 3.7*width - .020*cos(7*t+i)
    roll += .010*exp(-abs(crease/(.72*width))**1.36 - ((v-.52)/.37)**2)
    roll *= min(1., .51 + 2.6*t)*(.84, .80, .95, .92)[i]
    # Form a pair of tapering darts where material is gathered from
    # opposite directions. They interrupt the long trough at the two
    # pressure points. Distances are on the developed cone in metres.
    for side, centre, span, bias in ((1,.31,.26,.37),(-1,.68,.32,-.18)):
        a = (t-(centre+.037*cos(i*5+side))-bias*x)/span
        b = side*(x-.009)/(.04+.029*t)
        dart = max(0.,1.-abs(a)-abs(b-a))
        height = .010 if i in (1,3) else .018
        roll += (height*dart-.005*max(0.,1.-abs(a)-abs(b-a+1.))) * (.79+.24*sin(i+side))
    # Ease the wide end down to the lower mounting points.
    roll += .0045*cos(20*x+1.3*i+3*v) + .003*cos(36*x-5*v)
    corner = exp(-((u-.74*(-1)**i)/.193)**2 - ((v-.117)/.109)**2)
    ripple = .0014*cos(32*t+21*x+i)*sin(26*x-2*t)
    for px,pt,c,d,length,w,h in folds:
        a = ((x-px)*c+(t-pt)*d)/length
        b = ((t-pt)*c-(x-px)*d)/w
        k = 1. - abs(a) - abs(b)
        if k > 0.:
            ripple += h*k**.89
    ripple += .011*corner*sin(36*t-10*u+i)
    if i in (1,3):
        ripple += .0021*exp(-((x+.08)/.13)**2)*sin(48*t-13*x)*cos(50*x+7*t)
    ripple += rng.uniform(-.00054,.00054)*(.21+.52*ridge+.95*corner)
    margin = min(t,v*s.slant,(1-abs(u))*arc)
    amount = base.smooth((margin-.015)/.052)
    return .007 + amount*max(-.007,.006+roll+ripple)


def shield(s, m, rng):
    w = s.w
    outer, inner = sorted(parts(w, 'Plume guard'), key=lambda ob: -len(ob.data.vertices))
    nu, nv = SHIELD_U, SHIELD_V
    folds = creases(s)
    facing = m.aft if s.i in (1,3) else m.back
    for face, back in ((inner, False), (outer, True)):
        g = Mesh()
        rows = []
        n = nv if back else 12
        for j in range(n+1):
            row=[]
            for a in range(nu+1):
                move = back and 0<a<nu and 0<j<n
                v = (j+(rng.uniform(-.20,.20) if move else 0))/n
                u = 2*(a+(rng.uniform(-.20,.20) if move else 0))/nu-1
                t = buckle(s,u,v,rng,folds) if back else -.005
                row.append(s.point(u,v,t))
            rows.append(row)
        g.grid(rows, facing if back else m.black, flip=not back)
        g.replace(face)
        if back:
            # Soften the rolled sheet without erasing its short sharp kinks.
            data = face.data
            ns = [data.vertices[j].normal.lerp(poly.normal,.57).normalized()
                  for poly in data.polygons for j in poly.vertices]
            data.normals_split_custom_set(ns)


def pitches(count, rng):
    """Nominal one-inch centres. Allow small take-up along a curved seam."""
    spacing = [rng.uniform(.84,1.16) for _ in range(count-1)]
    line = sum(spacing) + 1.
    t = .5
    yield t/line
    for pitch in spacing:
        t += pitch
        yield t/line


def rivet(g, s, m, u, v, rng):
    n = (s.point(u,v,1)-s.point(u,v)).normalized()
    a = s.point(u,v,.009)
    r = rng.uniform(.00425,.00486)
    finish = rng.choice((m.trim, m.trim, m.ferric, m.ferric, m.edge))
    g.rod(a, a+n*rng.uniform(.0035,.0051),r,finish,8,r*.68)


def edging(s, k, m):
    w = s.w
    rng = random.Random(SEED + 952*s.i + 1)
    hems = Mesh()
    profile = [(-.0065,.023),(-.007,0),(.002,-.003),(.010,0),(.010,.019),
               (.012,.021),(.009,.024),(.006,.024)]
    finishes = [m.black, m.hem, m.edge, m.hem, m.ferric, m.ferric, m.edge]
    for side, curve, studs in zip(SIDES, parts(w, 'Shield binding'), parts(w, 'Guard rivets')):
        line = [s.point(side,j/SHIELD_V,.002) for j in range(SHIELD_V+1)]
        sp = curve.data.splines[0]
        sp.points.add(len(line)-len(sp.points))
        sp.points.foreach_set('co', [x for q in line for x in (*q,1.)])
        curve.data.bevel_depth = .0074
        curve.data.materials[0] = m.ferric
        # Each U-channel folds around both the dark and light sheets.
        vs = [j/SHIELD_V for j in range(SHIELD_V+1)]
        hems.grid([[s.point(side*(1-off/s.arc(v)),v,d) for v in vs]
                   for d,off in profile], finishes, flip=side<0)
        riv = Mesh()
        for v in pitches(RIVETS,rng):
            rivet(riv,s,m,side*(1-rng.uniform(.0095,.0115)/s.arc(v)),v,rng)
        riv.replace(studs)
    heads = Mesh()
    for v,count in ((0.,LOWER_HEADS),(1.,UPPER_HEADS)):
        rims=[]
        for d,off in profile:
            d += .0012 if d>0 else -.001
            rims.append([s.point(u*2/SHIELD_U-1,v+off*(1-2*v),d) for u in range(SHIELD_U+1)])
        hems.grid(rims,finishes,flip=v==1)
        for t in pitches(count,rng):
            rivet(heads,s,m, (2*t-1)*(1.-.017/s.arc(v)),v+.010*(1-2*v),rng)
    hems.add(k,'Hem',w,41)
    heads.add(k,'Hem fasteners',w)


def pin(g, m, centre, axis, radius=.018, width=.046):
    """Black shoulders and a peened end either side of an eye."""
    d = axis.normalized()
    g.rod(centre-width*.5*d, centre+width*.5*d, radius, m.edge)
    for t in SIDES:
        a = centre+t*d*(width*.5-.001)
        g.rod(a,a+t*d*.005,radius*1.09,m.trim,10)
        g.rod(a+t*d*.004,a+t*d*.012,radius*.72,m.dural,6)


def swage(g, m, a, b, r, sealed=False):
    """A flattened nut and dark pressed shoulder close each pin socket."""
    d = (b-a).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    circle = [u*cos(tau*i/10) + v*sin(tau*i/10) for i in range(10)]
    # Sizes follow tube gauge. The first ring seats into the cross pin.
    profile = ((.72,1.1),(1.52,1.47),(2.62,1.43),(4.28,1.39),
               (4.57,1.55),(5.38,1.55),(5.84,1.15),(6.18,.97))
    g.grid([[a+r*(z*d+radius*t) for t in circle] for z,radius in profile],
           [m.trim,m.trim,m.sleeve,m.sleeve,m.sleeve,m.trim,m.edge], True, True)
    g.rod(a+d*r*1.78, a+d*r*3.13, r*1.79, m.dural, 6)
    if sealed:
        # A narrow strip folded over the joint on the deck end.
        cuff = ((4.81,1.5),(4.88,1.62),(5.39,1.62),
                (5.95,1.18),(6.54,1.061),(6.61,.973))
        g.grid([[a+r*(z*d+radius*t) for t in circle] for z,radius in cuff],
               m.tape, closed=True)


def collar(g, p, d, r, m, lock=False):
    """Double over the last few mm of band. The pale crimp is deliberately
    narrow against the sleeve. d is a unit vector along the tube."""
    u = d.orthogonal().normalized()
    v = d.cross(u)
    points = [u*cos(tau*i/10)+v*sin(tau*i/10) for i in range(10)]
    stations = ((-1.96,.94),(-1.87,1.28),(-1.22,1.30),(-1.06,1.18),
                (1.49,1.18),(1.88,1.28),(1.97,.94))
    g.grid([[p+r*(d*z+t*q) for t in points] for z,q in stations],
           [m.edge,m.trim,m.ferric,m.sleeve if lock else m.hem,
            m.seal if lock else m.ferric,m.edge],closed=True)


def braid(g, b, m, centre, d):
    """Short, protected bonding lead to the upper sleeve. The ends disappear
    into the compression band and a lug inside the blanket respectively."""
    n = b.y - d*b.y.dot(d)
    n.normalize()
    start = b.point(.633,6.53,-.009)
    end = centre+n*.014
    outward = .032*b.u+.021*n
    shape = []
    for j in range(11):
        t = j*.1
        shape.append(start.lerp(end,t)+outward*sin(math.pi*t)+.016*Z*sin(tau*t))
    line = []
    for j,p in enumerate(shape):
        tangent = (shape[min(10,j+1)]-shape[max(0,j-1)]).normalized()
        u = tangent.cross(n).normalized()
        v = tangent.cross(u)
        radius = .0049 if 1<j<9 else .0072
        line.append([p+radius*(u*cos(tau*l/7)+v*sin(tau*l/7)) for l in range(7)])
    g.grid(line,[m.edge,m.trim]+[m.braid]*6+[m.trim,m.edge],True,True)
    g.rod(centre+.009*n,centre+.027*n,.0105,m.trim,8)
    g.rod(centre+.025*n,centre+.030*n,.0072,m.sleeve,6)


def bonding_strap(g, a, b, m, side):
    """A short flat strap goes round the clevis. Slight set from forming."""
    d = (b-a).normalized()
    n = d.cross(Z).normalized()
    v = d.cross(n)
    rows = []
    for j in range(15):
        t = j/14
        twist = side*(t*(1.39+.17*side)+.31*sin(t*math.pi))
        r = n*cos(twist) + v*sin(twist)
        s = v*cos(twist) - n*sin(twist)
        c = a.lerp(b,t) + .024*sin(math.pi*t)*n - (.014*sin(t*math.pi)+.006*sin(t*tau))*v
        rows.append([c+x*.010*r+y*.001*s for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))])
    g.grid(rows, m.braid, True, True)


def pickup(g, m, p, i, side, high):
    """Raised face of the pickup, shaped insulation return and edge tape.
    Smaller end points outboard (+X in the local guard frame).
    """
    phase = (1+i)*2.67 + side + 1.6*high
    # It is a roughly octagonal hole in the jacket. Crimp the rim as it
    # meets the bracket. Each section is distance outboard, scale, softness.
    rings = []
    for x,r,w in ((-.055,1.,.2),(-.019,1.12,1.),(-.010,1.10,.96),(-.006,.94,.72),
                  (.002,.86,.49),(.004,.64,.31),(.017,.51,.04),(.017,.4,0.)):
        row=[]
        for j in range(SHOE_N):
            a = tau*j/SHOE_N
            d = (cos(a)**6+sin(a)**6)**(-1/6)
            q = r*d*(1+w*(.074*sin(7*a+phase)+.046*cos(13*a-phase)))
            y = q*cos(a)*.059
            z = q*sin(a)*(.044 if high else .054)
            f = w*(.005*cos(11*a-phase)+.005*sin(5*a+phase))
            row.append(p+(x+f)*X+y*Y+z*Z)
        rings.append(row)
    g.grid(rings,[m.ash,m.wrap,m.tape,m.wrap,m.ash if high else m.trim,m.edge,m.trim],
           closed=True, caps=True)
    # A pair of short tabs on the return. Let the tape lie over the folds.
    for j in (2,13):
        strip=[]
        for row in rings[1:6]:
            strip.append([row[h]+.0012*X+(row[h]-p)*.016 for h in range(j,j+3)])
        g.grid(strip,m.tape if (side==-1)^high else m.ni)


def supports(s, k, m, brace):
    """Two high stays, crossed stays at different depths, low tie rods.
    Feet lie far enough inboard on the diagonal bay to miss both outriggers.
    """
    w, i = s.w, s.i
    x, y, z = base.QUADS[i]
    metal, hardware, shoes = Mesh(), Mesh(), Mesh()
    for side, upper, cross, low in zip(SIDES, parts(w,'Deflector support'),
                                       parts(w,'X brace'), parts(w,'Truss')):
        # Bent edge shoe with two take-offs, one above and one over the edge.
        foot = s.deck(2.012, .647*side, base.DECK)
        attach = s.deck(2.001, .661*side, base.DECK+.051)
        lower = s.deck(2.134, .636*side, base.DECK-.178)
        metal.box(foot, .060*X, .058*Y, .023*Z, m.edge)
        pickup(shoes,m,foot+.070*X-.012*Z,i,side,True)
        metal.box(attach-.019*Z, .023*X, .019*Y, .029*Z, m.trim)
        pin(hardware,m,attach,Y)
        pickup(shoes,m,lower-.031*X,i,side,False)
        metal.rod(lower-.044*X,lower,.023,m.edge)
        pin(hardware,m,lower,Y,.016)
        # The upper stays terminate at the inside of the stiffening channel.
        top = s.point(side,.968,-.026)
        # The dull end of each pair is toward the ladder on the flag side.
        rod(upper,attach,top,.013,m.steel if side*y<0 else m.tube)
        metal.rod(top,s.point(side,.968,.009),.020,m.trim)
        pin(hardware,m,top,Y,.014,.034)
        swage(hardware,m,attach,top,.013,True)
        swage(hardware,m,top,attach,.013)
        high_axis = (attach-top).normalized()
        # Keep a clear length of plain tube between the ferrules (LOOK 16).
        space = .137+.013*sin(3*i+side)
        collar(hardware,top+high_axis*space,high_axis,.013,m)
        # The two crossed stays land on the back of the lower arc.
        a = s.deck(2.095,.621*side,base.DECK+.018 + .011*side)
        b = s.point(-side*.398,.071+.021*side,-.029)
        metal.rod(a-.032*X-.020*Z,a,.019,m.trim)
        pin(hardware,m,a,Z,.015,.036)
        rod(cross,a,b,.0115,m.tie)
        metal.rod(b, s.point(-side*.398,.071+.021*side), .021,m.edge)
        pin(hardware,m,b,Z,.015,.036)
        swage(hardware,m,b,a,.0115)
        swage(hardware,m,a,b,.0115,True)
        # A fork of narrower, steeper ties to the lower backing plate.
        c = s.point(side*.073,0,-.019)-Z*.014
        rod(low,lower,c,.0105,m.tube)
        metal.rod(c,s.point(side*.073,.015),.018,m.trim)
        pin(hardware,m,c,Y,.013,.036)
        swage(hardware,m,lower,c,.0105,True)
        swage(hardware,m,c,lower,.0105)
        if y<0 and side==(1 if x>0 else -1):
            takeoff = a.lerp(b,.188+.022*side)
            collar(hardware,takeoff,(b-a).normalized(),.0115,m,True)
            bonding_strap(hardware,a-.015*X-.019*Z,takeoff+.010*Z,m,side)
        if side == (1 if x*y>0 else -1):
            # Inboard ... separate from FACE_Front brace and clear of the bore.
            root = V((x-math.copysign(.18,x), y-math.copysign(.173,y), z-.097))
            eye = s.deck(1.964,.468*side,base.DECK+.046)
            back = w.matrix_basis.inverted() @ root
            rod(brace,root,w.matrix_basis @ eye,.0155,m.brace)
            metal.box(eye-.045*Z,.049*X,.051*Y,.021*Z,m.edge)
            metal.box(eye-.021*Z,.025*X,.022*Y,.026*Z,m.trim)
            pin(hardware,m,eye,Y,.020,.044)
            swage(hardware,m,eye,back,.0155,True)
    shoes.add(k,'Sealed pickup faces',w,48)
    metal.add(k,'Shield clevises',w,38)
    hardware.add(k,'Lock pins and ferrules',w,38)


def folded_lip(g, m, rows, normal, v, i, clamp_side):
    """Fold the dark Inconel over the bare metal from collar to corner."""
    for j,sign in ((12,1),(28,-1)):
        lap = []
        for k,row in enumerate(rows):
            p = row[j]
            ridge = p + v*(.0033*sin(k*1.1+i)+.003*sign)
            lap.append([p-.008*v-.003*normal,
                        ridge-.0053*v+.0056*normal,
                        ridge+.0059*v+.0048*normal,
                        p+.011*v-.003*normal])
        g.grid(lap,[m.edge,m.seal,m.edge,m.seal,m.black],flip=sign>0)
        if sign == clamp_side:
            # One metal clamp across the lap on each outboard panel.
            tab=[]
            for row in lap[1:4]:
                p = row[1]
                tab.append([p-.015*v-.006*normal,p-.012*v+.002*normal,
                            p+.016*v+.002*normal,p+.02*v-.006*normal])
            g.grid(tab,m.trim,flip=sign>0)


def skirt(g, m, rows, i, sx, sy):
    """Crushed lower rim of the manifold blanket. Lay one length of folded
    stock across the two outer faces, twisting it sharply at the corner.
    The two ends tuck back inside the lower face, clear of the jet flange.
    """
    # On the downward face the perimeter runs from (-X,+Y) round towards +X.
    corner = {(-1,1):0,(1,1):8,(1,-1):16,(-1,-1):24}[sx,sy]
    run = range(-8+(i%2), 9-(i//2))
    seam = [[] for _ in range(7)]
    for j in run:
        l = (corner+j)%32
        p = rows[-1][l]
        n = V((p.x,p.y,0)).normalized()
        x = base.smooth(min(j-run[0],run[-1]-j)*.68)
        # Deepest bunching on the corner nearest the lower port.
        w = .005*sin(2.3*j+i)+.0028*sin(5.6*j-.7*i)
        bunch = .009*exp(-.38*j*j)
        depth = x*(.007+bunch+w) - .010*(1-x)
        a = rows[5][l].lerp(rows[6][l],.51+.41*sin(i+j*.72))
        seam[0].append(a+.005*Z)
        seam[1].append(a+.003*n-depth*.85*Z)
        seam[2].append(rows[6][l]+.003*n-depth*Z)
        seam[3].append(rows[7][l]+(.003+w)*n-(depth+.002)*Z)
        seam[4].append(p+(depth+.003)*n-(.008+w)*Z)
        seam[5].append(p+(depth+.006)*n+(.004+.005*cos(j+i))*Z)
        seam[6].append(p-.006*n+.018*Z)
    g.grid(seam,[m.edge,m.seal,m.patch,m.wrap,m.flange,m.edge],flip=True,smooth=False)
    # Tabs over the riveted joints. Their turned ends break the outline.
    for j in (2+i%2,len(run)-5):
        row = []
        for t in range(1,7):
            strip = []
            for a in (j,j+1,j+2):
                p = seam[t][a]
                d = V((p.x,p.y,-.15+.042*(t-1))).normalized()
                strip.append(p+d*(.0039 if 1<t<6 else -.002))
            row.append(strip)
        g.grid(row, m.trim if j<5 else m.patch, flip=True)


def cradles(q, m, sx, sy, i):
    """Shape the two folded outer blankets around the four throat collars.
    Use a common eight-power profile so all six sides meet at tucked corners.
    """
    block, = parts(q,'Inconel housing')
    block.scale = (.853, .85, .725)
    block.data.materials[0] = m.black
    nx, ny = sx*X, sy*Y
    side_mats = (m.wrap, m.ash, m.flange, m.wrap)
    def corner(v):
        r = (v.x**8+v.y**8+v.z**8)**(-.125)
        d = .009*sin(4*v.x+3*v.y-5*v.z+i) + .014*cos(7*v.x-3*v.y+7*v.z)
        d += .019*cos(11*v.x-5*v.y+9*v.z+1.33*i)*(.63-.37*v.z)
        return V((.123*v.x,.121*v.y,.134*v.z))*(r+d)

    outline=[]
    for a,b in (((-1,-1),(1,-1)),((1,-1),(1,1)),((1,1),(-1,1)),((-1,1),(-1,-1))):
        outline.extend([((a[0]*(8-j)+b[0]*j)/8,(a[1]*(8-j)+b[1]*j)/8) for j in range(8)])
    for g_ob, h in zip(parts(q,'Quad lap'), SIDES):
        g = Mesh()
        for normal, mat in ((ny if h<0 else nx, side_mats[i] if h<0 else m.flange),
                            (h*Z, m.ash if h>0 else (m.flange if i==0 else m.wrap)),
                            (-nx if h<0 else -ny, m.ash)):
            u = Z.cross(normal) if not normal.z else X
            v = normal.cross(u)
            border = [corner(normal + u*a + v*b) for a,b in outline]
            has_jet = normal not in (-nx,-ny)
            if not has_jet:
                start = len(g.v)
                g.grid([[corner(normal + t*(u*a+v*b)) for a,b in outline]
                        for t in (.12,.5,1.)], mat, True, flip=True)
                g.face(range(start,start+len(border)),mat)
                continue
            # Closed ring around the mounting flange, black thermal break,
            # then the dull folded metal curling down into the next panel.
            dirs = [(a*u+b*v).normalized() for a,b in outline]
            rows=[]
            for r,z in ((.044,.131),(.049,.136),(.056,.133),(.067,.132)):
                rows.append([normal*z+r*d for d in dirs])
            for t in (.23,.48,.72,.88,1.):
                row=[]
                for l,(a,b) in enumerate(zip(rows[3],border)):
                    f=(.0061*sin(11*t+.91*l+i)+.0034*sin(6*t-3*l+i))*sin(math.pi*t)
                    if not normal.z:
                        # The lower half gathers into two narrow darts.
                        # They begin at the hard collar and lose their
                        # height as the skirt curls round the corner.
                        p = (l+4)%32-4
                        dart = p-(.72*t+1.2*i-1.6)
                        pleat = p-8.7+1.6*t-.29*i
                        f += (.017*exp(-1.47*dart**2) - .008*exp(-1.71*(dart-1.)**2)
                              +.011*exp(-1.65*pleat**2))*sin(math.pi*t)
                    row.append(a.lerp(b,t)+normal*f)
                rows.append(row)
            start = len(g.f)
            g.grid(rows,[m.edge, m.trim, m.black]+5*[mat],closed=True,flip=True)
            if not normal.z:
                # Dark upper half of the lap, silver lower half.
                if m.ash not in g.mats:
                    g.mats.append(m.ash)
                coating = g.mats.index(m.ash)
                for n in range(3,len(rows)-1):
                    for j in range(12,28):
                        g.idx[start+len(border)*n+j] = coating
                folded_lip(g, m, rows[3:], normal, v, i, -sx if normal==nx else 0)
            elif normal.z < 0:
                skirt(g, m, rows, i, sx, sy)
        g.replace(g_ob,41)


class Blanket:
    """Asymmetric octagonal boot, tapered into the pressure shell.
    t measures distance from the engine, p walks the 8 edges of the section.
    """
    poly = ((1,-.69),(1,.68),(.65,1),(-.71,1),(-1,.63),(-1,-.68),(-.65,-1),(.72,-1))

    def __init__(self, i, sx, sy):
        self.i = i
        self.u, self.y = -sx*X, sy*Y
        self.front = sy < 0
        self.length = .410 if self.front else .628
        self.flip = sx*sy > 0

    def centre(self, t):
        y = -.043 - (.145 if self.front else .045)*t
        return (.093 + (self.length-.093)*t)*self.u + y*self.y - (.016+.009*t)*Z

    def point(self, t, p, offset=0):
        j = math.floor(p)
        a,b = self.poly[j%8], self.poly[(j+1)%8]
        y = a[0] + (b[0]-a[0])*(p-j)
        z = a[1] + (b[1]-a[1])*(p-j)
        phase = self.i*1.15
        pinch = exp(-((t-.827)*17)**2)
        # Wide facets break into finer gathers just outside a tightened band.
        wave = sin(14*p+3*t+phase+.8*sin(6*p+4*t))
        ridge = sin(5*p+4*t+phase)+.6*cos(12*p-12*t)
        wrinkle = .004*sin(22*t-7*p+phase) + .0035*ridge + .0028*wave
        wrinkle += exp(-((t-.723)*13)**2)*(.010*wave+.0035*cos(20*p+5*t))
        wrinkle += exp(-((t-.412)*8)**2)*.004*cos(18*p-17*t+phase)
        if self.front:
            # Short diagonal pleat beneath the two layers of foil. Draw
            # the exposed side up into the overlap ahead of the clamp.
            around = (p+4.)%8.-4.
            x = (t-.48-.27*sin(2*around+.3*phase))/.078
            wrinkle += .013*exp(-x*x-((around-.18)/.52)**2)
        r = offset + wrinkle*(1.-pinch*.89) - .018*pinch
        width = .101 + t*(.051 if self.front else .087)
        height = .104 + t*(.082 if self.front else .132)
        return self.centre(t)+(width+r)*y*self.y + (height+r)*z*Z

    def seam(self,t):
        a,b = LAP_WIDTHS[self.i]
        # The cover is cut on a bias. Ease a small bit of slack into the
        # corners where it disappears underneath the compression bands.
        return a+(b-a)*base.smooth((t-.16)/.66) + .033*sin(8*t+self.i*3)

    def ring(self, t, lift=0., hood=False):
        # Share all nodes across the underlap and cover, down to the diagonal
        # creases under the strap. Keep an extra division at both folded edges.
        seam = self.seam(t)
        spans = [(seam,1.,3),(1.,4.,18),(4.,4.29,2)]
        if not hood:
            spans += [(4.29,5.,4),(5.,8.,18),(8.,8.+seam,3)]
        points = [a+(b-a)*j/n for a,b,n in spans for j in range(n)]
        def pt(p,h):
            slip = .005*sin(p*math.pi*.5+self.i)*min(t*9,(1-t)*9,1.)
            return self.point(t+slip,p,h)
        if hood:
            return ([pt(seam-.016,-.003)] + [pt(p,lift) for p in points] +
                    [pt(4.29,lift),pt(4.31,-.003)])
        return [pt(p,lift) for p in points]

    def panel(self, g, mat, fn, nt, np):
        rows=[]
        for t in range(nt+1):
            rows.append([self.point(*fn(t/nt,p/np)) for p in range(np+1)])
        g.grid(rows,mat,flip=self.flip)


def boom(b, q, m):
    beam, = parts(q,'Boom')
    g=Mesh()
    g.rod(b.centre(0),b.centre(1),.073,m.edge,16,.097)
    g.replace(beam)
    for side,tie in zip(SIDES,parts(q,'Quad tie')):
        rod(tie,b.centre(0)+.064*side*Z,b.centre(1)+.116*side*Z,.012,m.trim)
    blanket, = parts(q,'Thruster blanket')
    g=Mesh()
    rows = [b.ring(t) for t in PLEATS]
    # Tuck both ends underneath the tied boot.
    rows = [[p.lerp(b.centre(0),.54) for p in rows[0]]]+rows+[[p.lerp(b.centre(1),.56) for p in rows[-1]]]
    g.grid(rows,m.cuff,closed=True,flip=b.flip)
    g.replace(blanket,45)
    hood, = parts(q,'Quad hood')
    g=Mesh()
    g.grid([b.ring(t,HOOD_LIFT,hood=True) for t in PLEATS],
           m.dark if b.i==1 else m.ash,flip=b.flip)
    g.replace(hood,47)


def closures(b, g, m):
    """Fold over the cut edge of the black cover. The silver fastener
    patches bridge that fold and follow the gathers in the backing itself.
    """
    hem = []
    patches = []
    for t in PLEATS:
        cover = b.ring(t,HOOD_LIFT,hood=True)
        under = b.ring(t)
        a, c = under[0], cover[1]
        d = cover[2]
        x = b.y
        hem.append([a.lerp(under[-1],.21)-.002*x, c+.003*x,
                    c.lerp(d,.38)+.002*x, c.lerp(d,.43)-.003*x])
        patches.append([under[-1]-.002*x, under[-1].lerp(a,.20)+.003*x,
                        a+.011*x, d+.003*x, d.lerp(cover[3],.36)-.002*x])
    g.grid(hem,m.edge,flip=b.flip)
    # Keep the amber binding on the lifted land only. Roll the cut
    # edge into a dark reveal, and peen a tab across its two plies.
    fold=[]
    for t,row in zip(PLEATS,hem):
        p = row[1]
        z = .0052+.0017*cos(t*16+b.i)
        fold.append([p-.003*b.y-z*Z,p+.002*b.y-z*Z,
                     p+.003*b.y+z*Z,p-.006*b.y+z*Z])
    g.grid(fold,m.edgeband,flip=b.flip)
    for j in CLASPS[b.i]:
        g.grid(patches[j:j+3],m.patch,flip=b.flip)
        p=patches[j+1][2]
        g.rod(p-.006*b.y,p+.004*b.y,.0075,m.trim,8)


def laps(b, q, k, m):
    # The bright outer binding is compressed into the boot. Both its ends
    # and the folded tabs tuck under the edge of the neighbouring layer.
    g = Mesh()
    for band,mat in ((INBOARD_TIE,m.trim),(OUTBOARD_TIE,m.edge)):
        rows = [b.ring(band[0],-.002)] + [b.ring(t,BAND_LIFT) for t in band] + [b.ring(band[-1],-.002)]
        g.grid(rows,mat,closed=True,flip=b.flip)
    for t,p,w,z in ((.763,.25,.144,.228),(.708,2.6,.084,.30),(.227,6.15,.073,.31)):
        def flap(x,y):
            lift = .010+.0019*sin(math.pi*x)
            if x in (0,1) or y in (0,1):
                lift = -.002
            return t+w*x,p+z*y+.047*x,lift
        b.panel(g,m.tape if p>2 else m.ni,flap,8,6)
    closures(b,g,m)
    # Bright, individually cut nickel tabs pin the upper cloth into the
    # boom. Follow the unrolled section across its change of slope.
    if b.front:
        t0, p0 = ((.437,.91) if b.i==0 else (.355,.763))
        for t1,p1,slant in ((t0,p0,-.086), (.662,p0+.064,.038)):
            def tab(x,y):
                t = t1+.108*x+.012*y
                lift = -.003 if x in (0,1) or y in (0,1) else .009+.003*sin(3*x+5*y)
                return t, p1+.139*y+slant*x, lift
            b.panel(g,m.patch,tab,5,5)
    # The underside is exposed to the inspection camera. Follow the actual
    # pressed facets between the bands. A small nickel patch at the inboard
    # end bridges the seam and covers the cut end of the warm tape.
    folded = []
    def joint(t):
        return (6.72,6.30,6.52,6.63)[b.i]+.093*sin(7*t+b.i)
    for t in PLEATS[6:21]:
        p = joint(t)
        lift = .0062+.0023*sin(31*t+b.i)
        if t in (OUTBOARD_TIE[-1],INBOARD_TIE[0]):
            lift = .001
        folded.append([b.point(t,p+dp,h) for dp,h in
                       ((-.080,-.005),(-.046,lift),(.033,lift),(.12,.003),(.16,-.005))])
    g.grid(folded,m.seal if b.i!=2 else m.edge,flip=b.flip)
    def bridge(x,y):
        t = .565+.112*x+.028*y
        return (t, joint(t)-.168+.402*y, -.003 if x in (0,1) or y in (0,1) else .011)
    b.panel(g,m.patch,bridge,5,7)
    g.add(k,'Taped pinch',q,44)


def tabs(q, k, m, i, sx, sy):
    g=Mesh()
    # One folded, doubled silver tab touching the hot/cold lap on every pack.
    y = sy*Y
    h = (-.012,.008,.005,-.005)[i]
    for j, offset in enumerate((.086,.099)):
        along = Z + X*(.12-j*.25)*sx
        p = X*sx*offset + y*(.130-.004*j) + (h+.017*j)*Z
        rows=[]
        for z,d in ((-.038,-.026),(-.029,0.),(-.006,-.001),(.019,.0025),(.033,-.024)):
            rows.append([p+x*X+(d+.0023*cos(x*271+z*154+i))*y+z*along
                         for x in (-.017,.002,.018)])
        g.grid(rows,m.patch if j==0 else m.trim,flip=sy>0)
    p = sx*.086*X + sy*.118*Y + h*Z
    g.rod(p,p+.015*y,.007,m.edge,6)
    # Two clips along the lateral lap with the pin ends peened over.
    for side in SIDES:
        p = sx*.121*X + sy*.066*side*Y + Z*(.067+.004*i)
        g.box(p,.004*X,.009*Y,.019*Z,m.trim)
        g.rod(p+.002*sx*X,p+.008*sx*X,.005,m.dural,6)
    g.add(k,'Corner clips',q,39)


def boom_shoes(k, q, m, b, sx, brace):
    g=Mesh()
    a = .18*b.u - .173*b.y -.097*Z
    # Centre the fork on the mating pin of FACE's forward brace.
    bracket = -sx*.139*X+.031*Y-.170*Z
    back = b.centre(1)
    g.box(back,.027*X,.109*Y,.142*Z,m.edge)
    pin(g,m,a,Y,.024,.061)
    # Keep the upper end fitting under the ascent pivot with the boom.
    mid = brace.location-q.location
    swage(g,m,a,mid,.0155)
    d = (mid-a).normalized()
    band = a+d*(.214+.019*sin(1.9*b.i))
    collar(g,band,d,.0155,m,True)
    braid(g,b,m,band,d)
    g.rod(a,b.centre(.19),.039,m.edge)
    if b.front:
        pin(g,m,bracket,Y,.022,.053)
        g.rod(bracket,b.centre(.12),.033,m.edge)
    g.add(k,'Boom shoes',q,43)


def housing(i, q, k, m, brace):
    sx, sy = (1 if c>0 else -1 for c in q.location[:2])
    cradles(q, m, sx, sy, i)
    b = Blanket(i,sx,sy)
    boom(b, q, m)
    laps(b, q, k, m)
    tabs(q, k, m, i, sx, sy)
    boom_shoes(k, q, m, b, sx, brace)


def build():
    k = base.kit('JETS')
    m = finishes(k)
    bells = [extension(m, warm) for warm in (False, True)]
    a = base.obj('BASE_Ascent')
    d = base.obj('BASE_Descent')
    for i, station in enumerate(base.QUADS):
        rng = random.Random(SEED + 131*i)
        point = V(station)
        q = min(parts(a,'RCS quad'), key=lambda o: (o.location-point).length)
        w = min(parts(d,'Deflector'), key=lambda o: (o.location.xy-point.xy).length)
        brace = min(parts(a,'Low brace'), key=lambda o: (o.location.xy-point.xy).length)
        q.location = point
        jets(q, point, bells, HOT_PAIRS[i])
        s = Sector(i,w)
        shield(s, m, rng)
        edging(s, k, m)
        supports(s, k, m, brace)
        housing(i, q, k, m, brace)
