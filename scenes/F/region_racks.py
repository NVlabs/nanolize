"""F / Flight-test furniture. Built in metres in aisle-facing coordinates.

The big IAP rack is D. Local (0,0) is its front left corner as seen by a
standing operator, depth = +y. z is always aircraft z. Change the upper
shelf in iap() and its fittings in patch_shelf(). No render-time code.

BAYS A through E follow the order in base. Only E faces starboard.
Each has one child collection. Static components are batched by type,
e.g. RACKS_D.Patch0 is the upper row of wires, RACKS_D.Couplings the
plugs on both shelves. The tethered caps, safety ring and inspection
card each pivot on their fastenings. The camera cable ends on RACKS_D.Glands.

For another camera path, check the overlap of the lens tube with the
aft blank on D before changing the instrument placement. Controls and
markings take their dimensions from each drawer face. Bay D also has
a small service plate at the back of the vacant slide ways.
"""
from collections import Counter
from math import pi, tau, sin, cos, radians
from random import Random

import bpy
from mathutils import Vector, Matrix
import base
import shared
import craft

SEED = 37673
PENCIL_SEED = 72
PREFIX = 'RACKS_'
FLOOR = base.FLOOR
IAP = 3
FACE = .081
D_EXT = .21
D_SPLIT = .763
# One connector is back on the second pitch in each row. Two unused
# feeds have been tied off at the rear, dust covers on short lanyards.
D_PATCH_OFFSETS = ((.068, .1275, .210, .294, .350, .418),
                   (.072, .143, .247, .313, .376, .431))
D_PATCH_DEPTHS = ((.048, .035, .031, .044, .034, .066),
                  (.037, .031, .047, .034, .091, .049))
PARKED = {(0,2), (1,1)}
JACKET = {(0,2):'sage', (0,3):'cord', (1,1):'cord', (1,4):'loom', (1,0):'sage'}
# Rise of each individual plug from the box to the last rubber bush.
D_PLUG_HEIGHTS = ((.055, .039, .057, .048, .053, .042),
                  (.036, .035, .037, .035, .041, .039))
KEEPER_TURNS = 92
CONDUCTORS = 10  # outer singles around one insulated core
WRAPPED = {(0,0):(4,7), (0,1):(6,9), (0,5):(3,7), (1,1):(6,10), (1,4):(2,6)}
ZERO_X = .091
PENDANT_SWING = .029
RING_SWING = .046
BOTTLE_PROFILE = ((.004, .016), (.007, .026), (.013, .035), (.022, .043),
                  (.034, .0485), (.042, .0504), (.049, .051), (.304, .051),
                  (.314, .049), (.325, .043), (.333, .036), (.342, .026),
                  (.348, .021), (.352, .0195), (.364, .0195))

# Drawer type, fractional height within its upright pair, and equipment.
# A blank and a shelf are counted separately. D has hand-set shelf heights.
# Equipment is (instruments, knobs, toggle pairs, sockets, connected, handles, ID).
TWIN = (
    (('test', .22, (4, 0, 1, 0, 0, 1, 'GTS')),
     ('zero', .14), ('radio', .18, (0, 4, 1, 0, 0, 1, '')),
     ('shelf', .26), ('comm', .20, (0, 0, 1, 0, 0, 0, ''))),
    (('patch', .22, (0, 0, 1, 6, 4, 0, '')),
     ('test', .19, (0, 3, 1, 0, 0, 1, '')),
     ('zero', .25), ('comm', .34, (0, 1, 1, 0, 0, 1, ''))),
)
FORWARD = (
    (('zero', .11), ('test', .14, (4, 0, 1, 0, 0, 1, 'ESSAI')),
     ('patch', .19, (0, 2, 0, 6, 4, 1, '')), ('shelf', .15),
     ('comm', .14, (0, 1, 2, 0, 0, 0, '')), ('zero', .09),
     ('radio', .18, (0, 3, 1, 4, 0, 1, 'VHF'))),)
CLOCK_SIDE = (
    (('test', .19, (3, 1, 1, 0, 0, 1, 'P CAB')),
     ('shelf', .25), ('radio', .15, (0, 4, 1, 0, 0, 0, '')),
     ('patch', .23, (0, 0, 1, 8, 2, 1, '')), ('zero', .18)),)
AFT = (
    (('zero', .22), ('radio', .25, (3, 2, 1, 0, 0, 1, '')),
     ('shelf', .19), ('patch', .21, (0, 2, 2, 8, 2, 1, '')), ('zero', .13)),)
LAYOUTS = (TWIN, FORWARD, CLOCK_SIDE, None, AFT)
CAP_SWAP = {4:'ivory', 14:'red', 19:'phenolic', 21:'grey', 23:'cord'}
OMIT = {(1, 1, 2), (3, 0, 3), (3, 1, 1)}
# Indices are zero-based. Omitted screws use (bay,panel,corner),
# intermediate screws and dust caps use (bay,panel). Shelves have no panel ID.
MORE_SCREWS = {(1, 1):2, (1, 2):2, (2, 2):2, (3, 1):1, (3, 2):1, (4, 1):1}
TETHERS = {(1, 2), (2, 2), (3, 1), (4, 2)}
# Actual quantities are counted at creation and checked in build().
COUNT = dict(frames=5, feet=20, drawers=18, shelves=6, pulls=24, blanks=8,
             gauges=14, knobs=28, pairs=18, sockets=48, leads=24, screws=110,
             roof=5, barrel=1, bottle=1, straps=2, valve=1, strips=6,
             slides=1, old=4, holes=5, double=1, wear=8, pencil=3,
             chip=1, swap=5, tether=8, new=2, service_jacks=2,
             inspection_cards=1, parked=2, stowed=1, jackets=5)
X, Y, Z = (Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
FRONT = -Y


# --- Paint, metal and the glass on the unlit instruments ----------------

def abraded_finish(mat, kind):
    """A muted scumble of pigment, with a separate pattern in the specular.

    Object coordinates are in real metres. On paint, a second, very shallow
    orange peel softens the reflected window. Thin brushed lines sit in the
    nickel instead. Only the exposed sills collect heel marks.
    """
    tree = mat.node_tree
    nodes, links = tree.nodes, tree.links
    bsdf = craft.principled(mat)
    def feed(node, port, source):
        dst = node.inputs[port]
        if isinstance(source, (int, float, tuple)): dst.default_value = source
        else: links.new(source, dst)
    def calc(code, a, b):
        op = nodes.new('ShaderNodeMath')
        op.operation = code
        feed(op, 0, a)
        feed(op, 1, b)
        return op.outputs[0]
    def mix(f, a, b):
        op = nodes.new('ShaderNodeMixRGB')
        feed(op, 0, f)
        feed(op, 1, a)
        feed(op, 2, b)
        return op.outputs[0]
    def noise(co, scale, detail):
        tex = nodes.new('ShaderNodeTexNoise')
        feed(tex, 'Vector', co)
        feed(tex, 'Scale', scale)
        feed(tex, 'Detail', detail)
        feed(tex, 'Roughness', .64)
        return tex.outputs['Fac']
    coord = nodes.new('ShaderNodeTexCoord').outputs['Object']
    if kind=='metal':
        vm = nodes.new('ShaderNodeVectorMath')
        vm.operation = 'MULTIPLY'
        feed(vm, 0, coord)
        feed(vm, 1, (.46, .92, 5.6))
        fine = noise(vm.outputs[0], 141., 2.)
    else:
        fine = noise(coord, 345., 2.)
    smudge = noise(coord, 24., 3.)
    micro = nodes.new('ShaderNodeBump')
    feed(micro, 'Strength', .27 if kind=='metal' else .32)
    feed(micro, 'Distance', .000089 if kind=='metal' else .00017)
    feed(micro, 'Height', fine)
    feed(bsdf, 'Normal', micro.outputs['Normal'])
    rough = bsdf.inputs['Roughness'].links[0].from_socket
    ground = nodes.new('ShaderNodeMapRange')
    split = nodes.new('ShaderNodeSeparateXYZ')
    feed(split, 'Vector', nodes.new('ShaderNodeNewGeometry').outputs['Position'])
    feed(ground, 0, split.outputs['Z'])
    feed(ground, 'From Min', FLOOR+.05)
    feed(ground, 'From Max', FLOOR+.27)
    feed(ground, 'To Min', .89)
    feed(ground, 'To Max', 0.)
    scuff = calc('MULTIPLY', smudge, ground.outputs[0])
    relief = calc('MULTIPLY', calc('SUBTRACT', smudge, .54), .29 if kind=='metal' else .20)
    rough = calc('ADD', calc('ADD', rough, relief), calc('MULTIPLY', scuff, .31))
    feed(bsdf, 'Roughness', calc('MAXIMUM', .14, rough))
    col = bsdf.inputs['Base Color'].links[0].from_socket
    feed(bsdf, 'Base Color', mix(scuff, col, (.035, .031, .028, 1.)))


def handled_panel(paint, left, y, z):
    """Dark polish around the zero pot, switch and gain trim, in local metres."""
    mat = paint.copy()
    mat.name = PREFIX+'Test drawer'
    bsdf = craft.principled(mat)
    tree = mat.node_tree
    co = tree.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def patch(x, h, radius):
        dist = tree.nodes.new('ShaderNodeVectorMath')
        dist.operation = 'DISTANCE'
        tree.links.new(co, dist.inputs[0])
        dist.inputs[1].default_value = (left+x, y, z+h)
        fall = tree.nodes.new('ShaderNodeMapRange')
        fall.inputs['From Min'].default_value = .012
        fall.inputs['From Max'].default_value = radius
        fall.inputs['To Min'].default_value = 1.
        fall.inputs['To Max'].default_value = 0.
        tree.links.new(dist.outputs['Value'], fall.inputs[0])
        return fall.outputs[0]
    def math(op, a, b):
        return craft._math(tree, op, a, b)
    zero = patch(ZERO_X-.002, -.020, .039)
    gain = patch(.242, -.023, .044)
    lever = patch(.368, -.021, .045)
    trims = math('MAXIMUM',patch(.250,.016,.065), patch(.145,.005,.041))
    contact = math('MAXIMUM', math('MAXIMUM',zero,trims), math('MAXIMUM', gain, lever))
    smear = craft._noise(tree, 52, 4., coords=co, rough=.63).outputs['Fac']
    smear = craft._math(tree, 'MULTIPLY', math('SUBTRACT',smear,.31), 2.7, clamp=True)
    amount = math('MULTIPLY', contact, smear)
    rough = bsdf.inputs['Roughness']
    col = bsdf.inputs['Base Color']
    polished = math('SUBTRACT', rough.links[0].from_socket, math('MULTIPLY', amount, .21))
    tree.links.new(math('MAXIMUM', .17, polished), rough)
    tree.links.new(craft._mix_color(tree, math('MULTIPLY', amount, .66),
                                   col.links[0].from_socket, (.06,.048,.03,1)), col)
    arrange_nodes(mat)
    return mat


def clamped_finish(enamel):
    """The packing strips have fretted two dull bands into the enamel.
    Use the actual strap centres (local to the bottle batch, in metres)."""
    mat=enamel.copy()
    mat.name=PREFIX+'Bottle enamel'
    p=craft.principled(mat)
    nt=mat.node_tree
    co=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    split=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(co,split.inputs[0])
    def op(name,a,b):
        return craft._math(nt,name,a,b)
    def delta(z):
        return op('ABSOLUTE',op('SUBTRACT',split.outputs[2],z),0.)
    noise=craft._noise(nt,82,3.2,coords=co,rough=.66).outputs['Fac']
    distance=op('MINIMUM',delta(.092),delta(.278))
    distance=op('ADD',distance,op('MULTIPLY',op('SUBTRACT',noise,.5),.0087))
    scuff=nt.nodes.new('ShaderNodeMapRange')
    scuff.inputs[1].default_value=.014
    scuff.inputs[2].default_value=.023
    scuff.inputs[3].default_value=1.
    scuff.inputs[4].default_value=0.
    nt.links.new(distance,scuff.inputs[0])
    mask=scuff.outputs[0]
    def feed(k,value):
        nt.links.new(value,p.inputs[k])
    def source(k):
        return p.inputs[k].links[0].from_socket
    feed('Roughness',op('ADD',source('Roughness'),op('MULTIPLY',mask,.21)))
    feed('Coat Roughness',op('ADD',source('Coat Roughness'),op('MULTIPLY',mask,.26)))
    feed('Coat Weight',op('SUBTRACT',.25,op('MULTIPLY',.19,mask)))
    stain=op('MULTIPLY',mask,op('ADD',.18,op('MULTIPLY',noise,.65)))
    feed('Base Color',craft._mix_color(nt,stain,source('Base Color'),(.050,.027,.021,1)))
    arrange_nodes(mat)
    return mat


def glass_finish():
    """A little reflected light on closed disks of clear instrument glass."""
    m = shared.finish('rack', PREFIX+'Crystal')
    p = craft.principled(m)
    p.inputs['Base Color'].default_value = (.89, .945, .97, 1.)
    p.inputs['Transmission Weight'].default_value = 1.
    p.inputs['Roughness'].default_value = .058
    p.inputs['Coat Weight'].default_value = 0.
    p.inputs['Metallic'].default_value = 0.
    p.inputs['IOR'].default_value = 1.47
    # Transmit shadows straight through the two thin surfaces.
    t = m.node_tree
    shade = t.nodes.new('ShaderNodeMixShader')
    t.links.new(t.nodes.new('ShaderNodeLightPath').outputs['Is Shadow Ray'], shade.inputs[0])
    t.links.new(p.outputs[0], shade.inputs[1])
    t.links.new(t.nodes.new('ShaderNodeBsdfTransparent').outputs[0], shade.inputs[2])
    out = next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
    t.links.new(shade.outputs[0], out.inputs[0])
    return m


def finishes():
    m = {}
    for key in ('rack', 'testlead', 'loom', 'alloy', 'steel', 'red', 'rubber', 'ink'):
        m[key] = shared.finish(key, PREFIX+'Shop')
    for key, col, metal, rough in (
        ('panel', '#8C8C83', .19, .46), ('grey', '#626970', .24, .47),
        ('deck', '#4D555B', .37, .49), ('blue', '#727E8B', .3, .44),
        ('fresh', '#A1A6A5', .21, .36), ('ivory', '#CCC4AD', .07, .43),
        ('nickel', '#B9B7AC', .81, .31), ('zinc', '#8F928D', .71, .42),
        ('phosphate', '#333738', .45, .42), ('legend', '#C3BCAD', .1, .54),
        ('brass', '#AA8855', .67, .36), ('dark', '#191B1D', .04, .59),
        ('binding', '#ACA081', .03, .57), ('adhesive', '#77776A', .08, .59), ('wire', '#52493F', .1, .40),
        ('phenolic', '#55352A', .08, .31), ('sage', '#66604A', .51, .52), ('cord', '#605040', .02, .49),
        ('dull', '#827E70', .67, .53), ('oxide', '#88382A', .03, .56),
        ('card','#B7A37E',.0,.78), ('linen', '#999689', .03, .72), ('wax', '#7C6750', .02, .46),
        ('glass', '#23323B', .48, .16)):
        mat = shared.finish('rack', PREFIX+key)
        mat.name = PREFIX+key
        p = craft.principled(mat)
        mat.diffuse_color = shared._linear(col)
        p.inputs['Base Color'].default_value = mat.diffuse_color
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        m[key] = mat
    for key in ('rack', 'loom', 'testlead', 'panel', 'grey', 'deck', 'blue', 'fresh',
                'ivory', 'nickel', 'zinc', 'phenolic', 'sage', 'dull', 'cord', 'oxide', 'adhesive', 'phosphate', 'wire'):
        craft.vary(m[key], hue=.012, value=.115, rough=.14, scale=7.5)
    for key in ('rack', 'blue', 'panel', 'grey', 'deck', 'nickel', 'zinc', 'dull', 'sage', 'cord'):
        abraded_finish(m[key], 'metal' if key in ('nickel', 'zinc', 'dull', 'sage') else 'paint')
    p=craft.principled(m['card'])
    p.inputs['Coat Weight'].default_value=0.
    craft.vary(m['card'],hue=.010,value=.19,rough=.085,scale=29.)
    # Old moulded insert polished at the ridge, less so at the spindle.
    craft.principled(m['phenolic']).inputs['Coat Weight'].default_value = .21
    # The factory red on the cylinder still takes a tight highlight.
    # Slight orange peel breaks it up around the drawn shoulder.
    craft.vary(m['red'], hue=.003, value=.094, rough=.078, scale=14.)
    abraded_finish(m['red'], 'paint')
    lacquer = craft.principled(m['red'])
    m['red'].node_tree.links.new(lacquer.inputs['Normal'].links[0].from_socket,
                                 lacquer.inputs['Coat Normal'])
    coat = m['red'].node_tree.nodes.new('ShaderNodeMapRange')
    coat.inputs['From Min'].default_value = .19
    coat.inputs['From Max'].default_value = .40
    coat.inputs['To Min'].default_value = .12
    coat.inputs['To Max'].default_value = .32
    m['red'].node_tree.links.new(lacquer.inputs['Roughness'].links[0].from_socket, coat.inputs[0])
    m['red'].node_tree.links.new(coat.outputs[0], lacquer.inputs['Coat Roughness'])
    m['flank'] = shared.finish('rack', PREFIX+'Ends')
    craft.principled(m['flank']).inputs['Roughness'].default_value = .56
    craft.vary(m['flank'], hue=.008, value=.07, rough=.046, scale=4.1)
    m['crystal'] = glass_finish()
    for mat in m.values(): arrange_nodes(mat)
    return m


def arrange_nodes(mat):
    # Leave the generated shader graphs readable for the look pass.
    tree = mat.node_tree
    columns = {}
    def place(node, k):
        if columns.get(node, -1)>=k: return
        columns[node] = k
        for socket in node.inputs:
            for link in socket.links:
                place(link.from_node, k+1)
    for node in tree.nodes:
        if node.type=='OUTPUT_MATERIAL': place(node, 0)
    y = Counter()
    for node, k in columns.items():
        node.location = (380-310*k, y[k])
        y[k] -= 410 if node.type!='BSDF_PRINCIPLED' else 780


# --- Mesh batching and the local axes of each bay ------------------------

def basis(n):
    n = Vector(n).normalized()
    u = (Z.cross(n) if abs(n.z)<.95 else X-n*n.x).normalized()
    return u, n.cross(u), n


class Batch:
    """Closed profiles and small parts batched per function, never per bolt."""
    def __init__(self):
        self.verts, self.faces, self.mats, self.smooth = [], [], [], []
        self.slots = {}
    def face(self, indices, mat, smooth=False):
        self.faces.append(tuple(indices))
        self.mats.append(self.slots.setdefault(mat, len(self.slots)))
        self.smooth.append(smooth)

    def loft(self, rings, mat, smooth=True, caps=True):
        first = len(self.verts)
        n = len(rings[0])
        for k, ring in enumerate(rings):
            start = len(self.verts)
            self.verts.extend(ring)
            if k:
                surf = mat[k-1] if isinstance(mat, list) else mat
                sm = smooth[k-1] if isinstance(smooth, list) else smooth
                for i in range(n):
                    a, b = start+i, start+(i+1)%n
                    self.face((a-n, b-n, b, a), surf, sm)
        if caps:
            self.face(range(first+n-1, first-1, -1), mat[0] if isinstance(mat, list) else mat)
            self.face(range(start, start+n), mat[-1] if isinstance(mat, list) else mat)

    def box(self, p, dims, mat, b=0, rot=0):
        """Chamfered stock. b is in metres. Rotation is about local depth."""
        p = Vector(p)
        a, d, h = (v*.5 for v in dims)
        assert min(a, d, h)>0
        b = min(b, .92*min(a, d, h))
        u, v = X*cos(rot)+Z*sin(rot), Z*cos(rot)-X*sin(rot)
        if not b:
            self.loft([[p+u*(i*a)+v*(j*h)+FRONT*k for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
                         for k in (-d, d)], mat, False)
        else:
            # Eight small triangular corners. Long faces reach their full flat
            # normal all the way to the break, even on a very oblique view.
            idx = {}
            for i in (-1, 1):
                for j in (-1, 1):
                    for k in (-1, 1):
                        face = []
                        for ax in range(3):
                            key = (i, j, k, ax)
                            idx[key] = len(self.verts)
                            self.verts.append(p+u*(i*(a-(ax!=0)*b))+v*(j*(h-(ax!=1)*b))+FRONT*(k*(d-(ax!=2)*b)))
                            face.append(idx[key])
                        self.face(face[::i*j*k], mat)
            for ax in range(3):
                def at(i, j, k, s):
                    return idx[(*((i, j, k)[3-ax:]+(i, j, k)[:3-ax]), s%3)]
                for i in (-1, 1):
                    self.face([at(i, j, k, ax) for j, k in ((1, 1), (-1, 1), (-1, -1), (1, -1))][::i], mat)
                    for j in (-1, 1):
                        self.face([at(i, j, -1, ax), at(i, j, -1, ax+1), at(i, j, 1, ax+1), at(i, j, 1, ax)][::i*j], mat)

    def lathe(self, p, axis, profile, mat, steps=16, smooth=True, phase=0, lobes=0, caps=True):
        """Profile is a list of (distance along axis, radius)."""
        u, v, w = basis(axis)
        dirs = []
        for i in range(steps):
            a = tau*i/steps+phase
            dirs.append((u*cos(a)+v*sin(a))*(1+.086*cos(a*lobes) if lobes else 1))
        o = Vector(p)
        self.loft([[o+w*z+q*r for q in dirs] for z, r in profile], mat, smooth, caps)

    def disk(self, p, axis, r, length, mat, n=16, b=0):
        t = min(b, length*.4, r*.45)
        prof = [(0, r), (length, r)] if t<=0 else [(0, r), (length-t, r), (length, r-t)]
        self.lathe(p, axis, prof, mat, n, smooth=n>8)

    def line(self, points, r, mat, n=8):
        pts = list(map(Vector, points))
        seg = [(b-a).normalized() for a, b in zip(pts, pts[1:])]
        tangent = [seg[0]]+[(a+b).normalized() for a, b in zip(seg, seg[1:])]+[seg[-1]]
        u, v, w = basis(seg[0])
        rings = []
        for i, (p, w) in enumerate(zip(pts, tangent)):
            u = (u-w*u.dot(w)).normalized()
            v = w.cross(u)
            rings.append([p+(u*cos(tau*j/n)+v*sin(tau*j/n))*r for j in range(n)])
        self.loft(rings, mat)

    def flush(self, name, col, mats, origin, angle, pivot):
        if not self.faces: return
        me = bpy.data.meshes.new(name)
        me.from_pydata([v-pivot for v in self.verts], [], self.faces)
        for k in self.slots: me.materials.append(mats[k])
        me.polygons.foreach_set('material_index', self.mats)
        me.update()
        # set_sharp_from_angle also smooths every polygon. Restore the flat
        # faces *afterwards*, or the drawer fronts look inflated.
        me.set_sharp_from_angle(angle=radians(62))
        me.polygons.foreach_set('use_smooth', self.smooth)
        me.update()
        obj = bpy.data.objects.new(name, me)
        col.objects.link(obj)
        obj.location = origin+Matrix.Rotation(angle, 3, 'Z')@pivot
        obj.rotation_euler.z = angle
        return obj


class Bay:
    """Original panel order runs down each column, then to the right."""
    def __init__(self, i, root, mats, tally):
        self.i = i
        self.rng = Random(SEED+117*i)
        self.near = i==IAP
        x0, x1, y0, y1, self.top = base.BAYS[i]
        self.sign = 1 if y0>0 else -1
        self.origin = Vector((x0, y0, 0) if self.sign==1 else (x1, y1, 0))
        self.w, self.d = x1-x0, y1-y0
        self.hi = self.top-.060
        self.lo = FLOOR+.097
        self.mats = mats
        self.name = PREFIX+'ABCDE'[i]
        self.col = bpy.data.collections.new(self.name)
        root.children.link(self.col)
        self.count = tally
        self.batches = {}
        self.pivots = {}
        self.panel = 0
    def part(self, key):
        if key not in self.batches: self.batches[key] = Batch()
        return self.batches[key]
    def local(self, p):
        x, y, z = Vector(p)-self.origin
        return Vector((x*self.sign, y*self.sign, z))
    def flush(self):
        for key, g in self.batches.items():
            pivot = self.pivots.get(key, Vector())
            ob = g.flush(self.name+'.'+key, self.col, self.mats, self.origin, 0 if self.sign>0 else pi, pivot)
            if key=='Pin':
                # Small oscillation with a varying envelope about the drilled eye.
                # A free length of about 32 mm gives a period near 9 frames.
                # The lead seal and split wire carry almost all the mass.
                for f in range(-4, 225):
                    a = tau*f/8.75
                    ob.rotation_euler.y = RING_SWING*(.61*sin(a)+.33*sin(a*.84+.4)+.15*cos(.15*a))
                    ob.rotation_euler.x = .008+.018*sin(.935*a-.52)
                    ob.rotation_euler.z = .075*cos(.40*a+.27)+.022*sin(.78*a)
                    ob.keyframe_insert('rotation_euler', frame=f)
            elif key=='Card':
                # Short, light card swings a few millimetres, twisting more
                # than the crimped metal seal. The corner trails the nozzle.
                for f in range(-4,225):
                    a=tau*f/11.34
                    swing=.043*sin(a+.56)+.026*sin(a*.87+1.8)+.019*sin(a*.41)
                    ob.rotation_euler.x=.018+.50*swing
                    ob.rotation_euler.y=-.044+.88*swing
                    ob.rotation_euler.z=.11*sin(a*.42+.55)+.069*cos(a*.24)
                    ob.keyframe_insert('rotation_euler',frame=f)
            elif key.startswith('Drop'):
                # Soft cabin vibration, with a slight twist in the free chain.
                for f in range(-4, 225):
                    if key=='Drop0':
                        a=tau*f/9.7
                        ob.rotation_euler.y = .018+.059*sin(a+.45)+.038*sin(.90*a+1.1)
                        ob.rotation_euler.z = .148*cos(.31*a)+.11*sin(.19*a+.51)
                        ob.rotation_euler.x = .014*cos(.86*a+.7)
                    else:
                        # The heavier cover below hangs on a doubled cord.
                        # Less torsion, and a later response than the chain.
                        a=tau*(f-2.8)/10.6
                        ob.rotation_euler.y=.014+.041*sin(a+.61)+.025*sin(a*1.086+2.60)
                        ob.rotation_euler.z=.064*cos(.44*a-.57)+.033*sin(.23*a+.2)
                        ob.rotation_euler.x=.017*cos(.94*a+.512)
                    ob.keyframe_insert('rotation_euler', frame=f)
            elif key.startswith('Jack'):
                craft.sway(ob,'rotation_euler',1,amplitude=.045,frames_per_swing=10.3,
                           seed=901+int(key[-1]))
            elif key in self.pivots:
                craft.sway(ob, 'rotation_euler', 1, amplitude=PENDANT_SWING,
                           frames_per_swing=17.3+self.i*1.96,
                           seed=SEED+31*self.i+len(key))


# --- Cross feet, structural members and interfaces to the adjacent packages

def rail_feet(b):
    g = b.part('Shoes')
    rails = [b.local((0, y, 0)).y for y in base.TRACKS if .012 < b.local((0, y, 0)).y < b.d-.012]
    for x in (.080, b.w-.080):
        g.box((x, b.d*.5, FLOOR+.029), (.069, b.d-.028, .033), 'grey', .003)
        for y in (.047, b.d-.047):
            g.box((x, y, FLOOR+.007), (.071, .049, .014), 'rubber', .002)
        for s in (-1, 1):
            a = x+s*.035
            y = rails[0 if s<0 else -1]
            g.box((a, y, FLOOR+.009), (.066, .026, .018), 'steel', .002)
            g.disk((a, y, FLOOR+.014), Z, .009, .035, 'zinc', 10)
            g.disk((a, y, FLOOR+.046), Z, .010, .007, 'nickel', 6)
            b.count['feet'] += 1


def rounded(x, z, width, height, r, n=4):
    """A folded return seen in plan or elevation. Positive winding."""
    pts = []
    for j, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for k in range(n+1):
            a = pi*.5*(j+k/n)
            pts.append((x+sx*(width*.5-r)+r*cos(a), z+sz*(height*.5-r)+r*sin(a)))
    return pts


def folded_edge(b):
    """Single cast surround, soft shoulders on both the inside and outside."""
    g = b.part('Surround')
    mid = (b.hi+b.lo)*.5
    ht = b.hi-b.lo+.080
    w = b.w-.003
    depth = .034
    ret = .092
    loops = []
    def lip(inset, y, r):
        pts = rounded(b.w/2, mid, w-2*inset, ht-2*inset, r, 7 if b.near else 3)
        loops.append([Vector((x, y, z)) for x, z in pts])
    lip(0, ret, .029)
    for i in range(6):
        a = pi*i/10
        d = .013*(1-cos(a))
        lip(d, depth+.013*(1-sin(a)), .029-d)
    for i in range(4):
        a = pi*i/6
        d = .005*sin(a)
        lip(.030+d, depth+.005*(1-cos(a)), .012-d)
    lip(.035, ret, .007)
    g.loft(loops+[loops[0]], 'rack', [True]*6+[False]+[True]*4+[False], False)
    for x in (.014, b.w-.014):
        if b.near:
            for z in (b.hi-.038, b.hi-.301, b.lo+.10):
                # Flush retaining screws at the removable side cover.
                g.disk((x, depth+.001, z), FRONT, .0046, .0015, 'zinc', 14)
                g.disk((x, depth+.0001, z), FRONT, .002, .0008, 'deck', 6)
    # Stretch a folded skin between the front extrusion and the rear flanges.
    for s in (-1, 1):
        x = b.w/2+s*(b.w/2-.006)
        side_shroud(b, s, x, mid, ht)
        g.box((x-s*.012, b.d-.032, mid), (.025, .050, ht-.018), 'rack', .005)


def side_shroud(b, s, x, mid, height):
    """Pale side skins retained behind the rolled front. At the two ends
    of the cabin only, a short pressed louvre over the power drawer."""
    g = b.part('Shroud')
    axis = X*s
    y = (b.d+.080)*.5
    h = height-.032
    d = b.d-.095
    service = (b.i in (0, 4) and s==1)
    if service:
        x -= .010*s
        # The cover is recessed so the five hoods stay in the assigned bay.
        zg = b.hi-.142
        yg = b.d-.207
        p = Vector((x, yg, zg))
        g.box(p+axis*.003, (.004, .245, .156), 'deck', .0015)
        g.box(p+axis*.005, (.003, .237, .148), 'flank', .001)
        for k in range(5):
            q = p+Z*(.040-.020*k)+axis*.006
            g.box(q, (.002, .183, .009), 'phosphate', .0008)
            # Stamped curved returns, with the air slot on the underside.
            for yoff in (-.085, .085):
                g.box(q+axis*.0017+Y*yoff, (.006, .006, .008), 'grey', .001)
            loops = []
            for delta, view, height_ in ((-.09, .004, .004), (-.083, .005, .006), (.083, .005, .006), (.09, .004, .004)):
                loops.append([q+Y*delta+axis*u+Z*v for u, v in (
                        (-.0014, height_+.002), (.002, height_), (view, .0015),
                        (view, -.002), (view-.0015, -.002), (-.0014, height_-.001))][::s])
            g.loft(loops, 'flank')
        for j in (-1, 1):
            for k in (-1, 1):
                q = p+axis*.006+Y*(j*.106)+Z*(k*.063)
                g.disk(q, axis, .0045, .0025, 'zinc', 10, .0006)
        g.box((x+s*.002, b.d-.051, mid), (.015, .046, h-.003), 'grey', .002)
        g.box((x+s*.002, .106, mid), (.015, .044, h-.003), 'grey', .002)
    g.box((x, y, mid), (.008, d-.001, h), 'flank', .0014)
    for z in (b.hi-.011, b.hi-.285, b.lo+.122):
        for y1 in (.126, b.d-.088):
            p = Vector((x, y1, z))
            g.disk(p+axis*.003, axis, .005, .0027, 'zinc', 12, .0005)
            g.disk(p+axis*.0053, axis, .002, .0006, 'steel', 6)
    # A tiny rolled edge bridges to the lid. On the far service panel, the
    # same section steps back to the leading rivet line.
    g.box((x-s*.0057, y, b.hi+.021), (.015, d-.004, .015), 'rack', .0032)
    if service:
        g.box((x-s*.0018, y, b.lo-.021), (.023, d-.004, .017), 'grey', .003)


def inventory_shadow(g, p, w, h, angle, backing, seed):
    """A pale rectangle left by an inventory ticket. The residual strip
    is irregular, with dust along just the lower edge of adhesive."""
    rng = Random(seed)
    u = X*cos(angle)+Z*sin(angle)
    v = Z*cos(angle)-X*sin(angle)
    # Grubby gum towards the edge, a sliver of paper still adhering.
    g.box(p, (w,.00025,h), 'adhesive', rot=angle)
    for j in range(9):
        a,hx=rng.uniform(-.35,.35),rng.uniform(-.45,.44)
        q=p+u*(a*w)+v*(hx*h)+FRONT*(.00014+.00001*j)
        rub(g, q, angle+rng.uniform(-.13,.13), rng.uniform(.09,.24)*w,
            rng.uniform(.025,.12)*h, backing, rng)
    q=p-v*(.446*h)+FRONT*.00027
    rub(g,q,angle,w*.97,.00086,'wire',rng)
    rub(g,q+v*.0024+u*(.22*w)+FRONT*.00002,angle-.012,w*.41,.00121,'linen',rng)
    remnant=[]
    for k in range(7):
        a=k/6
        x=q+u*(w*(.31+.19*a))+v*.0021+FRONT*(.00024+.0025*a*a)
        d=.0012-.0004*a
        remnant.append([x-v*d,x+v*d,x+v*d+FRONT*.00024,x-v*d+FRONT*.00024])
    g.loft(remnant,'binding',True)


def bruised_stile(b, x):
    """Damage is local to the socket holes and exposed rolled arrises.
    Distances along the face continue around the 8 mm return."""
    g = b.part('Witness')
    rng = Random(70+int(1000*x))
    def skin(dx,z,amount):
        arc=max(0,(abs(dx)-.0075)/.008)
        s=-1 if dx<0 else 1
        radius=.008+amount
        return Vector((x+s*(min(.0075,abs(dx))+radius*sin(arc)),.0615-radius*cos(arc),z))
    def nick(u,z,angle,length,width,depth,mat):
        for k in range(9):
            t=k/8
            a=(t-.5)*length
            h=width*(.07+sin(t*pi))
            j=len(g.verts)
            for s in (-1,1):
                d=s*rng.uniform(.32,1.3)*h
                g.verts.append(skin(u+cos(angle)*a-sin(angle)*d,z+sin(angle)*a+cos(angle)*d, depth))
            if k: g.face((j-2,j,j+1,j-1),mat,True)
    groups=(
        ((-.008,.362,4),(-.009,.321,3),(.004,.266,4),(-.0105,.157,4),
         (-.009,.099,2),(.003,.049,4),(-.009,-.091,2),(-.009,-.189,2))
        if x==D_EXT else
        ((-.010,.390,2),(-.010,.315,3),(-.010,.265,3),(-.007,.155,2),(-.004,.051,3)))
    for dx,h,n in groups:
        for j in range(n):
            a=rng.uniform(0,tau)
            r=rng.uniform(.0032,.009)
            u,z=dx+cos(a)*r,h+sin(a)*r
            u=max(-.016,min(.015,u))
            angle=(pi*.5 if abs(u)>.009 else a+.94)+rng.uniform(-.47,.42)
            size=rng.uniform(.0025,.0085)
            width=rng.uniform(.00085,.00225)
            d=.00016+.000014*j
            nick(u,z,angle,size,width,d,rng.choice(('steel','dull','wire','phosphate')))
            nick(u-.0003,z+.00019,angle,size*.66,width*.56,d+.00007,rng.choice(('alloy','zinc','fresh')))
    # Scraped down from the top, bright at the pressure points only.
    for u,h,w in ((-.0126,.334,.036),(-.0111,.135,.056),(-.0081,.068,.015),(.0084,-.077,.040)):
        if x!=D_EXT and h<.2: continue
        nick(u,h,1.57,w,.00043,.00025,'dull')
        for i in range(4):
            nick(u+rng.uniform(-.001,.0011),h+w*rng.uniform(-.45,.45),1.59,
                 rng.uniform(.003,.011),.00054,.00030+i*.00001,'alloy')
    if x==D_EXT:
        b.count['old'] += 1
        inventory_shadow(g,Vector((x,.05345,.212)),.044,.012,1.61,'rack',209)


def upright(b, x):
    g = b.part('Stiles')
    hi, lo = b.hi, b.lo
    h = hi-lo
    mid = (lo+hi)/2
    # The rolled cap covers two narrow, bolted return angles.
    g.box((x, (b.d+.05)*.5, mid), (.013, b.d-.102, h+.005), 'grey', .002)
    g.box((x, .084, mid), (.030, .043, h+.0044), 'deck', .002)
    rings = []
    contour = rounded(x, .071, .031, .035, .008, 5 if b.near else 2)
    for z in (lo-.003, hi+.002):
        rings.append([Vector((a, d, z)) for a, d in contour])
    g.loft(rings, 'rack')
    if b.near:
        bruised_stile(b, x)
        for h in (hi-.05, .394, .265, .047, -.041, -.226, -.476, lo+.033):
            q = Vector((x, .054, h))
            g.lathe(q, FRONT, [(0, .0048), (.001, .0046), (.0014, .0034), (.0015, .0028)], 'steel', 16)
            if h in (.394, .265, -.226):
                g.disk(q+FRONT*.001, FRONT, .0031, .002, 'zinc', 8, .0006)
                g.box(q+FRONT*.003, (.0036, .00022, .0008), 'dark', rot=13*h)
            else:
                g.disk(q+FRONT*.0013, FRONT, .0025, .00035, 'dark', 10)
        for h in (.362, .319, .156, .1, -.091, -.147, -.190):
            q = Vector((x-.0075, .054, h))
            g.lathe(q, FRONT, [(-.001,.0034),(.0006,.0034),(.0012,.0029),(.0012,.0023),
                     (.00066,.00225)],['dull','alloy','zinc','steel'],14)
            g.disk(q+FRONT*.00056, FRONT, .00219, .00018, 'dark', 12)
        for h in (hi-.023, .26, -.058):
            # Punched keepers stop the removable trim walking up the angle.
            g.box((x+.004, .053, h), (.019, .0024, .011), 'phosphate', .0006)
            g.disk((x+.008, .052, h), FRONT, .0025, .002, 'steel', 6)


def frame(b, splits):
    b.count['frames'] += 1
    g = b.part('Stiles')
    rail_feet(b)
    w, d, t = b.w, b.d, b.top
    folded_edge(b)
    for x in splits: upright(b, x)
    for z in (b.lo-.019, b.hi+.019):
        g.box((w*.5, d-.032, z), (w-.027, .040, .038), 'deck', .003)
    g.box((w*.5, d/2+.026, FLOOR+.057), (w-.012, d-.082, .025), 'grey', .003)
    g.box((w*.5, d/2+.034, t-.032), (w-.013, d-.107, .019), 'panel', .003)
    g.box((w*.5, d-.022, (b.lo+b.hi)*.5), (w-.056, .006, b.hi-b.lo+.009), 'deck', .0015)
    for x in (.045, w-.045):
        for z in (b.lo-.018, b.hi+.018):
            g.disk((x, .035, z), FRONT, .008, .002, 'steel', 16)
            g.disk((x, .0335, z), FRONT, .0055, .0042, 'zinc', 6, .0007)
            if b.near:
                g.disk((x, .0295, z), FRONT, .0025, .0005, 'phosphate', 6)
    harness_socket(b)


def mounting_angles(b, l, r):
    """Shelf and drawer screws land in these recessed rails, behind the ears."""
    g = b.part('Angles')
    h = b.hi-b.lo
    mid = .5*(b.hi+b.lo)
    for side, x in ((1, l), (-1, r)):
        g.box((x+side*.002, .104, mid), (.031, .008, h+.008), 'zinc', .0016)
        g.box((x-side*.008, (b.d+.067)*.5, mid), (.010, b.d-.130, h+.006), 'grey', .0015)
        # Continuous edge channel exposed only in the gaps between trays.
        g.box((x+side*.007, .100, mid), (.012, .003, h-.006), 'steel', .0007)
        for z in (b.lo+.043, b.hi-.043):
            g.disk((x+side*.005, .101, z), FRONT, .0055, .007, 'nickel', 6)


def harness_socket(b):
    p = b.local(base.DROP_POINTS[b.i])
    g = b.part('Glands')
    g.box(p-Z*.023, (.102, .093, .008), 'grey', .002)
    g.lathe(p, Z, [(-.021, .037), (-.017, .037), (-.016, .031), (-.012, .031),
                 (-.011, .034), (-.002, .034), (0, .032), (0, .026), (-.007, .026)],
                 'zinc', 24)
    g.disk(p-Z*.009, Z, .0262, .0089, 'rubber', 24)
    g.lathe(p, Z, [(-.020, .035), (-.011, .035)], 'steel', 10, False)
    for i in (-1, 1):
        for j in (-1, 1):
            g.disk(p+X*(i*.041)+Y*(j*.036)-Z*.020, Z, .004, .004, 'nickel', 6)
    b.count['roof'] += 1


def camera_socket(b):
    g = b.part('Glands')
    p = b.local(base.CAMERA_SOCKET)
    g.box(p+Y*(FACE-.003), (.079, .009, .079), 'blue', .002)
    for i in (-1, 1):
        for j in (-1, 1):
            q = p+X*(i*.031)+Z*(j*.031)+Y*.074
            g.disk(q, FRONT, .0042, .0033, 'zinc', 12, .00065)
            g.disk(q+FRONT*.0031, FRONT, .0018, .0004, 'phosphate', 6)
    g.disk(p+Y*.074, FRONT, .031, .007, 'steel', 8, .0008)
    g.lathe(p, FRONT, [(-.069, .028), (-.065, .028), (-.063, .025), (-.051, .025),
                     (-.048, .030), (-.031, .030), (-.029, .021), (-.003, .021), (0, .019),
                     (0, .014), (-.024, .014)], 'nickel', 36)
    g.lathe(p, FRONT, [(-.046, .0305), (-.034, .0305)], 'zinc', 80, False, lobes=40)
    for d in (.009, .018):
        g.disk(p+Y*d, FRONT, .0213, .0017, 'steel', 30)
    for s in (-1, 1):
        g.disk(p+Y*.022+X*s*.020, X*s, .003, .006, 'zinc', 12, .0006)
    # Hard limits y == CAMERA_SOCKET[1]. The hanging rig supplies the cable.
    g.lathe(p, FRONT, [(-.017, .0143), (-.0002, .0143), (-.0002, .009), (-.0177, .009)], 'rubber', 32)
    b.count['barrel'] += 1


def grounding_bond(g, r, hi):
    """Flat tinned ground braid left behind the empty drawer.

    The lug at the rail turns it nearly edge-on for the last inch. The little
    ridges here are folded into the metal surface to break up the highlights.
    """
    p = Vector((r-.047, .153, hi-.002))
    q = Vector((r-.019, .307, hi-.068))
    g.disk(p-Z*.006, Z, .008, .006, 'nickel', 14, .0007)
    g.disk(p-Z*.010, Z, .0055, .006, 'steel', 6)
    g.disk(q+X*.012, -X, .009, .014, 'zinc', 12, .00055)
    g.disk(q-X*.002, -X, .005, .003, 'steel', 6)
    start = p-Z*.009
    end = q-X*.003
    path = arc(start, start-Z*.084-X*.014, end-Y*.049-Z*.052-X*.019, end, 96)
    strip = []
    u = (X-.24*Y).normalized()
    for j, pos in enumerate(path):
        v = (path[min(96, j+1)]-path[max(0, j-1)]).normalized()
        u = (u-v*u.dot(v)).normalized()
        across = u.lerp(v.cross(u), .017).normalized()
        n = v.cross(across)
        bump = .00016 if j%2 else -.00016
        strip.append([pos+across*h+n*(th+amp*bump) for h, th, amp in (
                      (-.0059, -.001, 1), (0., -.0013, -1), (.0059, -.001, 1),
                      (.0059, .001, -1), (0., .0013, 1), (-.0059, .001, -1))])
        u = across
    g.loft(strip, 'zinc', False)
    for a, z in ((0, 2), (90, 96)):
        g.loft([[path[j]+(v-path[j])*1.33 for v in strip[j]] for j in (a, z)], 'zinc', False)
    # Black heat-shrink over the neck of the forward crimp.
    g.loft([[path[j]+(v-path[j])*1.25 for v in strip[j]] for j in (1, 4, 7, 9)], 'rubber', True)


def service_plate(b, hi):
    """With the drawer out its cable pair and one new blank are exposed.
    Stow the short test lead on the left stud. Keep the other
    end of the back completely free of equipment.
    """
    g = b.part('Drawer services')
    b.count['stowed'] += 1
    b.count['new'] += 1
    y = b.d-.049
    origin = Vector((.537, y, hi-.059))
    g.box(origin+Y*.001, (.148,.005,.087), 'deck', .002)
    face = origin+FRONT*.0037
    g.box(origin+FRONT*.0024, (.144,.0026,.083), 'grey', .00115)
    for dx in (-.065,.065):
        for dz in (-.034,.034):
            q = face+X*dx+Z*dz
            g.disk(q+Y*.0005, FRONT, .0037,.0034,'dull',10,.0005)
            g.box(q+FRONT*.00288,(.0055,.00024,.0011),'phosphate',rot=43*dx+9*dz)
    # Plated circular receptacles, black phenolic liner, five contacts.
    for i, dx in enumerate((-.040, -.004)):
        q = face+X*dx+Z*(.015 if i else .010)
        g.disk(q+Y*.0004, FRONT,.0165,.0036,'phosphate',12,.0007)
        g.lathe(q, FRONT, [(.002,.0154),(.005,.0154),(.006,.0137)], 'dull',6,False,.71*i)
        g.lathe(q, FRONT, [(.005,.0117),(.011,.0117),(.012,.0124),
                (.015,.0124),(.016,.0112),(.016,.0096),(.009,.0096)],
                ['steel','dull','zinc','nickel','zinc','steel'],18)
        g.disk(q+FRONT*.008, FRONT,.0096,.002,'dark',14)
        for j in range(5):
            a=tau*j/5+.38*i
            g.disk(q+FRONT*.009+(X*cos(a)+Z*sin(a))*.0059,FRONT,.00125,.004,'brass',7)
        # Short tether is riveted to the lower edge. The second once kinked
        # around its clip and rides slightly high.
        p = q+FRONT*.006-Z*.012
        key='Jack'+str(i)
        b.count['service_jacks'] += 1
        b.count['tether'] += 1
        b.pivots[key]=p
        t = b.part(key)
        vec = X*(.013 if i else -.007)+FRONT*(.012 if i else .007)-Z*(.014 if i else .019)
        u = p+vec
        t.line(arc(p,p+FRONT*.010+X*.005-Z*.003,u+Z*.017+X*(.006 if i else -.008),u,8),
               .00112, 'dull' if i else 'wire',6)
        axis=(FRONT+X*(.51 if i else -.43)-Z*.22).normalized()
        c = u-Z*.012
        t.disk(u+Z*.002,-Z,.0023,.005,'zinc',9)
        t.lathe(c,axis,[(-.005,.0122),(-.004,.0132),(.0001,.0132),(.001,.0141),
                (.003,.0141),(.004,.0131),(.0047,.0118)],
                ['wire','rubber','dull' if i else 'sage','sage','wire','phosphate'],20)
        t.disk(c+axis*.0045,axis,.008,.0016,'phosphate',14,.00055)
        t.disk(c+axis*.0058,axis,.0029,.0013,'dull',10)
        t.disk(c+axis*.0069,axis,.0016,.00046,'nickel',8)
    # Unpainted replacement blank over the third harness opening. One
    # mismatched slot screw and one hex, both through spring washers.
    q = face+X*.037+Z*.003
    g.box(q+FRONT*.001, (.034,.003,.062), 'fresh',.001,rot=-.025)
    for i in (-1,1):
        p = q+Z*(i*.024)+X*(i*.00059)+FRONT*.0021
        g.disk(p,FRONT,.004,.0012,'steel',12)
        g.disk(p+FRONT*.001,FRONT,.003,.0021,'zinc',6 if i<0 else 14,.00043)
        if i>0: g.box(p+FRONT*.00308,(.0046,.00025,.00092),'phosphate',rot=.81)
    # A stowed patch cord. Both terminal boots hang below the retaining
    # stud. The continuous bight drops lower than the tips, with the
    # forward part of the loop pulled sideways by the binding.
    hook = face-X*.116+Z*.023+FRONT*.024
    g.disk(hook+Y*.029,FRONT,.008,.007,'dull',12,.001)
    g.disk(hook+Y*.024,FRONT,.0036,.037,'steel',12)
    g.disk(hook+FRONT*.012,FRONT,.0075,.004,'zinc',14,.001)
    turns=[]
    for j in range(73):
        a=-1.39+j*(tau+2.88)/72
        t=j/72
        free=(1-cos(a))
        point=hook+X*((.025+.0045*free)*sin(a)+.003*free-.007*t)
        point+=Z*(.007-.036*free+.004*sin(2*a)-.001*t)
        point+=Y*(.0065-.013*t+.0021*sin(a*2.7)*free)
        # The boots bend free of the turn and hang in front of it.
        point+=FRONT*(.017*max(0,1-j/10)**2+.011*max(0,(j-63)/9)**2)
        point+=X*(.011*max(0,1-j/10)**2-.008*max(0,(j-63)/9)**2)
        turns.append(point)
    g.line(turns,.00328,'loom',9)
    for i,(tip,prev) in enumerate(((turns[0],turns[1]),(turns[-1],turns[-2]))):
        axis=((tip-prev).normalized()-Z*.61).normalized()
        q=tip-axis*.002
        g.lathe(q,axis,[(0,.00385),(.005,.0044),(.007,.0063),(.016,.0063),
               (.017,.0056),(.021,.0056),(.022,.0048)],
               ['rubber','wire','wire' if i else 'phenolic','rubber','zinc','nickel'],12)
        g.disk(q+axis*.010,axis,.00653,.0034,'binding' if i else 'oxide',12,.00036)
        g.disk(q+axis*.021,axis,.004,.004,'phosphate',10,.0004)
        g.disk(q+axis*.024,axis,.0021,.008 if i else .005,'brass',10,.00035)
    # A folded strip of cloth tape holds both turns to the stud.
    for dx in (-.0045,.0036):
        g.disk(hook+X*dx+Z*.007, X+Z*(dx*12),.011,.0086,'binding',14,.0004)


def rim_scuffs(b, l, r, z):
    """Burnished islands and hairlines along the paired drawer lips."""
    g = b.part('Witness')
    rng = Random(307)
    for x,span in ((l+.084,.049),(l+.136,.021),(l+.310,.031),(r-.072,.023)):
        b.count['wear'] += 1
        p=Vector((x,FACE+.00185,z+.0027))
        rub(g,p,.014,span,.00128,'dull',rng)
        rub(g,p+Z*.00018+FRONT*.000046,-.012,.64*span,.00066,'alloy',rng)
        for j in range(6):
            q=p+X*(span*rng.uniform(-.66,.71))+Z*rng.uniform(-.0028,.0006)
            rub(g,q+FRONT*(.00006+.000012*j),rng.uniform(-.19,.28),
                rng.uniform(.0029,.0098),rng.uniform(.00028,.00122),
                rng.choice(('alloy','wire','zinc','steel')),rng)
    # Grease pencil re-mark on a trimmed sliver of masking tape on the lip.
    p=Vector((l+.182, FACE+.00172,z+.0007))
    # A thumb pressed this strip flat across the raised bead. Torn ends,
    # one corner lifting. Return the sides onto the lower part of the lip.
    paper=[]
    torn=Random(244)
    for j in range(15):
        u=j/7-1.
        rough=torn.uniform(-.00031,.00036)
        row=[]
        for side in (-1,1):
            v=side*.0086
            dx=(u*.019+v*.066+rough*.5)
            row.append(p+X*dx+Z*(v-.044*dx+rough))
        if j in (0,14):
            for k in range(2):
                row[k]+=X*torn.uniform(-.0004,.0014)
        h=max(0,(u-.55)/.45)
        lower=row[0]+FRONT*(.0038*h*h)+Z*(.0007*h)
        upper=row[1]+FRONT*(.00057*h)
        paper.append([lower+Y*.0002,upper+Y*.0002,upper+FRONT*.00031,lower+FRONT*.00031])
    g.loft(paper, 'binding', True)
    for side in (-1,1):
        g.box(p+Y*.00239+Z*(side*.0083)+X*(side*.00055), (.035,.005,.00058),
              'adhesive',.00018,rot=-.044)
    pencil(b, p+FRONT*.00040-X*.005, '23')
    # Two impacts that took the finish off the left stop and the sill.
    for i in range(9):
        x=l+.028+rng.uniform(.002,.007)
        q=Vector((x, FACE-.0001-.000013*i,z+rng.uniform(-.011,.003)))
        rub(g,q,.52,.0046,.00085,'steel' if i%4 else 'nickel',rng)


def slides_and_lip(b, l, r, hi):
    g = b.part('Slide ways')
    x = (l+r)*.5
    z = hi-.144
    # Rolled lip of the vacant drawer, its aligning sockets and well-worn
    # side runners. The space between those is intentionally quiet in S5.
    g.box((x, FACE+.023, z), (r-l, .033, .022), 'blue', .002)
    g.box((x, FACE+.005, z+.001), (r-l-.013, .006, .006), 'grey', .0014)
    g.box((x, FACE+.009, z-.011), (r-l-.009, .021, .004), 'zinc', .0008)
    g.box((x, b.d-.044, hi-.080), (r-l-.003, .010, .136), 'panel', .002)
    g.box((x, b.d-.037, hi-.074), (r-l-.025, .022, .113), 'deck', .002)
    for s, u in ((1, l), (-1, r)):
        q = Vector((u+s*.017, FACE, z))
        g.box(q+Y*.007+Z*.012, (.038, .014, .051), 'rack', .002)
        g.box(q+Y*.014+Z*.049, (.024, .017, .033), 'deck', .0014)
        for h in (-.002, .024):
            g.disk(q+Z*h+Y*.001, FRONT, .005, .0035, 'nickel', 14, .0006)
            g.disk(q+Z*h-FRONT*.0001, FRONT, .002, .003, 'phosphate', 6)
        d = b.d-FACE-.036
        y = FACE+.006+d*.5
        height = hi-.082
        g.box((u+s*.010, y, height), (.019, d, .034), 'steel', .002)
        g.box((u+s*.017, y+.005, height-.003), (.017, d-.005, .018), 'zinc', .002)
        g.box((u+s*.022, y+.006, height-.003), (.016, d, .008), 'nickel', .001)
        g.box((u+s*.020, FACE+.017, height-.004), (.032, .028, .025), 'grey', .002)
        g.disk((u+s*.020, FACE+.005, height-.003), FRONT, .0055, .006, 'phosphate', 14)
        for off in (.057, .106, .149, .197, .239):
            g.disk((u+s*.018, FACE+off, height+.010), X*s, .0028, .004, 'nickel', 10, .0004)
        # Blanking plugs on the exposed rear bulkhead.
        for off in (.025, .121):
            p = Vector((u+s*.046, b.d-.048, hi-off))
            g.disk(p, FRONT, .0048, .0025, 'zinc', 14, .0006)
            g.disk(p+FRONT*.0023, FRONT, .0022, .0006, 'steel', 6)
        # Nylon runner tips, a polished telltale on the worn channel and
        # a spring detent down the right rail, where it faces the camera.
        cap = Vector((u+s*.020, FACE-.0008, height-.003))
        g.disk(cap+Y*.001, FRONT, .008, .0017, 'dull', 16, .0004)
        g.disk(cap, FRONT, .0056, .0038, 'wire' if s==1 else 'phosphate', 14, .0009)
        g.disk(cap+FRONT*.0034, FRONT, .0029, .0011, 'zinc', 10)
        g.box(cap+FRONT*.00447, (.0044,.00021,.0011),'dark',rot=.7*s)
        g.box((u+s*.030, y-.029,height-.001), (.0014,d*.56,.002), 'alloy',.00042)
        if s<0:
            q=cap+X*s*.007+Y*.044-Z*.003
            g.box(q,(.010,.035,.019),'dull',.0016)
            g.disk(q-X*.003,-X,.008,.005,'steel',14,.001)
            g.disk(q-X*.007,-X,.0045,.003,'nickel',6,.00055)
    service_plate(b,hi)
    rim_scuffs(b,l,r,z)
    grounding_bond(g, r, hi)
    b.count['slides'] += 1


def shelf(b, l, r, lo, hi, slides=False):
    g = b.part('Shelves')
    x = (l+r)*.5
    g.box((x, (b.d+FACE)*.5-.006, lo+.010), (r-l, b.d-FACE-.012, .018), 'grey', .002)
    g.box((x, FACE, lo+.012), (r-l+.001, .012, .024), 'blue', .002)
    for s, side in ((1, l+.009), (-1, r-.009)):
        g.box((side, FACE+.020, lo+.055), (.018, .045, .076), 'deck', .002)
        g.disk((side, FACE-.002, lo+.05), FRONT, .005, .004, 'zinc', 10)
        for y in (.087, b.d-.073):
            g.box((side+s*.006, y+.026, lo+.020), (.036, .060, .005), 'zinc', .001)
            g.disk((side+s*.013, y+.031, lo+.021), Z, .005, .005, 'steel', 6)
    if slides: slides_and_lip(b, l, r, hi)
    b.count['shelves'] += 1


# --- Individual drawer construction ----------------------------------------

def panel_fix(b, l, r, y, lo, hi):
    """The three discarded screws leave actual empty, countersunk holes."""
    g = b.part('Turnlocks')
    sockets = []
    corners = [(x, z) for x in (l+.013, r-.013) for z in (lo+.014, hi-.014)]
    for v in range(MORE_SCREWS.get((b.i, b.panel), 0)):
        corners.append(((l+r)*.5+(.063 if v==1 else 0), lo+.012 if v==0 else hi-.012))
    for j, (x, z) in enumerate(corners):
        p = Vector((x, y, z))
        if (b.i, b.panel, j) in OMIT:
            sockets.append(p)
            g.disk(p+Y*.011, FRONT, .0051, .0021, 'dark', 14)
            b.count['holes'] += 1
        else:
            n = 16 if b.near else 12
            # Single-slotted type with a dished washer. Angles vary by hand.
            if j<4:
                g.disk(p+Y*.0003, FRONT, .0063, .0012, 'steel', n, .00029)
            g.lathe(p, FRONT, [(.0002, .0048), (.0016, .0050), (.00245, .0046),
                    (.003, .0038), (.0033, .0026)], 'zinc' if j!=2 else 'nickel', n)
            g.box(p+FRONT*.00328, (.0062, .00024, .00106), 'phosphate', rot=b.rng.random()*pi)
            b.count['screws'] += 1
    return sockets


def rolled_panel(g, x, y, z, w, h, mat, sockets):
    """Two millimetre corner radii, fine highlight around the lip."""
    from mathutils.geometry import tessellate_polygon
    def edge(offset, depth):
        pts = rounded(x, z, w-offset*2, h-offset*2, .0038-offset, 4)
        return [Vector((u, y+depth, v)) for u, v in pts]
    rings = [edge(0, .010), edge(0, .0013), edge(.00042, .00044), edge(.00132, 0)]
    g.loft(rings, mat, True, False)
    cuts = []
    for p in sockets:
        def circle(radius, depth):
            return [p+Y*depth+radius*(X*cos(tau*i/16)+Z*sin(tau*i/16)) for i in range(16)]
        bore = [circle(.0054, 0), circle(.003, .0018), circle(.003, .01)]
        g.loft(bore, ['zinc', 'dark'], True, False)
        cuts.append(bore)
    for which, sgn in ((0, -1), (-1, 1)):
        contours = [rings[which]]+[c[-1 if which==0 else 0][::-1] for c in cuts]
        flat = [[Vector((v.x, v.z, 0)) for v in loop] for loop in contours]
        offset = len(g.verts)
        g.verts.extend(v for loop in contours for v in loop)
        for tri in tessellate_polygon(flat):
            g.face(tuple(offset+j for j in tri[::sgn]), mat)


def handle(b, x, y, z, h):
    g = b.part('Pulls')
    h = min(.197, h-.045)
    path = [(x, y+.001, z-h/2)]
    for i in range(6):
        a = pi*i/10
        path.append((x, y-.030-.016*sin(a), z-h/2+.016*(1-cos(a))))
    path += [(x, v, 2*z-w) for _, v, w in path[::-1]]
    g.line(path, .0063, 'nickel', 10)
    for s in (-1, 1):
        g.disk((x, y+.0003, z+s*h*.5), FRONT, .010, .006, 'steel', 12, .001)
    b.count['pulls'] += 1


def fascia(b, l, r, lo, hi, kind, fit=None):
    rng = b.rng
    l += .0015
    r -= .0015
    lo += rng.uniform(.001, .0025)
    hi -= rng.uniform(.001, .0025)
    y = FACE+rng.uniform(-.0012, .0012)
    x, z = (l+r)/2, (lo+hi)/2
    w, h = r-l, hi-lo
    if kind=='zero':
        mat = 'rack'
        if (b.i, b.panel)==(1, 0):
            mat = 'fresh'
            b.count['new'] += 1
        b.count['blanks'] += 1
    else:
        m = {'test':'panel', 'comm':'grey', 'patch':'deck', 'radio':'blue', 'source':'rack', 'iap':'panel'}
        mat = m[kind]
        b.count['drawers'] += 1
        b.part('Chassis').box((x, (b.d+FACE)*.5-.021, z), (w-.024, b.d-FACE-.045, h-.020), 'deck', .003)
    g = b.part('Faces')
    sockets = panel_fix(b, l, r, y, lo, hi)
    if kind=='iap':
        # Exposed fastening holes on the low flange of the removable drawer.
        for dx in (.055,.303):
            p=Vector((l+dx, y, z-.054))
            sockets.append(p)
            b.part('Turnlocks').disk(p+Y*.011, FRONT,.0051,.0021,'dark',14)
            b.count['holes']+=1
        b.mats['handled'] = handled_panel(b.mats[mat], l, y, z)
        mat = 'handled'
    if b.near or sockets: rolled_panel(g, x, y, z, w, h, mat, sockets)
    else: g.box((x, y+.005, z), (w, .010, h), mat, .0018)
    for a in (l+.009, r-.009):
        g.box((a, y+.016, z), (.017, .015, h+.003), 'phosphate', .001)
    if fit:
        ng, nk, nt, ns, nl, pulls, ident = fit
        if pulls:
            for a in (l+.036, r-.036): handle(b, a, y, z, h)
        if kind=='iap': iap_controls(b, x, y, z, w, h)
        else: controls(b, x, y, z, w, h, ng, nk, nt, ns, nl)
        if ident:
            if kind=='iap': id_strip(b, l+ZERO_X+.005, y, hi-.013, ident)
            else: id_strip(b, x, y, hi-.017, ident)
    markings(b, x, y, z, w, h)
    b.panel += 1


# --- Bay layouts -----------------------------------------------------------

def ordinary(b):
    cols = LAYOUTS[b.i]
    c = (.023+b.w*.5) if len(cols)>1 else None
    frame(b, [c] if c else [])
    spans = [(.037, c-.016), (c+.016, b.w-.037)] if c else [(.037, b.w-.037)]
    for col, (l, r) in zip(cols, spans):
        mounting_angles(b, l, r)
        hi = b.hi
        for kind, fraction, *args in col:
            lo = hi-(b.hi-b.lo)*fraction
            if kind=='shelf':
                shelf(b, l, r, lo, hi)
            else:
                fascia(b, l, r, lo, hi, kind, *args)
            hi = lo


def iap(b):
    # The two lower connector trays are visible from the passage. The aft
    # blank catches a broad wash behind the tube through the S5 dolly.
    frame(b, [D_EXT, D_SPLIT])
    l, r = D_EXT+.016, D_SPLIT-.016
    mounting_angles(b, l, r)
    mounting_angles(b, D_SPLIT+.016, b.w-.037)
    fascia(b, l, r, .412, b.hi, 'iap', (0, 5, 2, 0, 0, 0, 'ZX 34'))
    shelf(b, l, r, .018, .412, True)
    shelf(b, l, r, -.237, .018)
    fascia(b, l, r, b.lo, -.237, 'patch', (0, 0, 0, 4, 0, 0, 'ZX 163'))
    fascia(b, D_SPLIT+.016, b.w-.037, -.194, b.hi, 'zero')
    fascia(b, D_SPLIT+.016, b.w-.037, b.lo, -.194, 'source', (0, 0, 0, 0, 0, 1, ''))
    camera_socket(b)
    patch_shelf(b, l, r, .018, 0)
    patch_shelf(b, l, r, -.237, 1)
    extinguisher(b)
    witness(b)


def arc(a, b, c, d, n):
    a, b, c, d = map(Vector, (a, b, c, d))
    return [a*(1-t)**3+b*(3*t*(1-t)**2)+c*(3*t*t*(1-t))+d*t**3 for t in (i/n for i in range(n+1))]


# --- Panel equipment -------------------------------------------------------

def gauge(b, p, r):
    """Glazed test instrument. The red limit is printed on the scale."""
    g = b.part('Dials')
    face = b.part('Scales')
    kind = b.i in (1, 2)
    h = r*1.17
    z = .004
    # A compact panel-mounted gauge on a square plate with radiused corners.
    outline = rounded(p.x, p.z, 2*h, 2*h, .007 if kind else .012, 3)
    g.loft([[Vector((u, p.y+d, v)) for u, v in outline] for d in (.001, -z)],
           'blue' if kind else 'grey')
    for i in (-1, 1):
        for j in (-1, 1):
            q = p+(X*i+Z*j)*h*.81+FRONT*z
            g.disk(q+Y*.0003, FRONT, .0035, .0021, 'zinc', 10, .0004)
            g.box(q+FRONT*.00184, (.004, .00015, .0007), 'dark', rot=b.rng.uniform(-1.5, 1.5))
    g.lathe(p, FRONT, [(.003, r), (.009, r), (.012, .96*r), (.014, .91*r), (.014, .84*r), (.0065, .82*r)],
            ['phosphate', 'phosphate', 'dark', 'steel', 'dark'], 32)
    g.disk(p+FRONT*.006, FRONT, r*.823, .001, 'ink', 32)
    n = 41 if kind else 31
    for i in range(n):
        a = radians(-130+260*i/(n-1))
        length = .0041 if i%5==0 else .002
        color = 'red' if (i>n-6 and b.i in (0, 1)) else 'legend'
        q = Z*cos(a)+X*sin(a)
        face.box(p+FRONT*.00713+q*(r*.78-length*.5),
                 (.00125 if i%5==0 else .00067, .00016, length), color, rot=-a)
        if i%5==0:
            stamp(face, str(i//5), p+FRONT*.00713+q*r*.54, .0036, 'legend')
    stamp(face, 'V' if b.i in (0, 1) else 'BAR', p+FRONT*.00715-Z*(r*.52), .004, 'ivory')
    a = b.rng.uniform(-1.78, 2.02)
    q = Z*cos(a)+X*sin(a)
    g.box(p+FRONT*.0093+q*.26*r, (.00175, .00049, r*.90), 'ivory', rot=-a)
    g.box(p+FRONT*.0093-q*.135*r, (.0035, .0007, r*.23), 'zinc', rot=-a)
    g.disk(p+FRONT*.007, FRONT, .0039, .0037, 'phosphate', 14, .0007)
    g.disk(p+FRONT*.0106, FRONT, .0015, .0004, 'nickel', 10)
    # Keep the front flat with an actual edge bedded inside the retaining ring.
    b.part('Lenses').disk(p+FRONT*.0111, FRONT, r*.841, .00155, 'crystal', 36, .00028)
    b.count['gauges'] += 1


def knob(b, p, scale=1, stops=False):
    g = b.part('Bakelite')
    k = b.count['knobs']
    a = b.rng.uniform(-2.5, 2.5)
    # Occasional larger grip and an out-of-stock insert, turned to the test setting.
    if not b.near: scale *= b.rng.choice((.84, 1, 1, 1, 1.07))
    g.disk(p+Y*.0005, FRONT, .017*scale, .0035, 'phosphate', 20, .0006)
    g.disk(p+FRONT*.0027, FRONT, .015*scale, .0025, 'zinc' if stops else 'steel', 20, .0005)
    if b.near:
        g.lathe(p, FRONT, [(.0019, .0172*scale), (.0035, .0172*scale), (.0041, .0163*scale)],
                'zinc' if k%3 else 'steel', 32)
    prof = [(.0045, .013), (.006, .014), (.016, .014), (.019, .0134), (.021, .011)]
    g.lathe(p, FRONT, [(z*scale if z>.005 else z, r*scale) for z, r in prof],
            'dark', 56 if b.near else 28, phase=a, lobes=7)
    mat = CAP_SWAP.get(k, 'rubber')
    if k in CAP_SWAP: b.count['swap'] += 1
    if b.near:
        # The cap is polished where thumbs have caught the rim. Moulding
        # lines around the grip disappear under the little alloy insert.
        g.lathe(p, FRONT, [(h*scale, r*scale) for h, r in (
            (.0196, .0112), (.0200, .0118), (.0207, .0119), (.0214, .0116),
            (.022, .0102), (.022, .0092))], ['dark', 'ink', 'ink', mat, mat], 32)
        cap = {'grey':'zinc','phenolic':'dull','cord':'steel'}.get(mat,'ink')
        g.lathe(p, FRONT, [(h*scale, r*scale) for h, r in (
            (.0213,.0094), (.0221,.0097), (.0227,.0094), (.0228,.0086), (.0225,.0082))],
            ['phosphate', cap, cap, mat], 28)
        g.disk(p+FRONT*.0224*scale, FRONT, .0081*scale, .00019, mat, 28)
    else:
        g.disk(p+FRONT*.020*scale, FRONT, .0109*scale, .002*scale, mat, 24, .0007)
    if b.near and k==19:
        # Old cross pin and the small arrow cut into the setback zero cap.
        g.disk(p+FRONT*.0224,FRONT,.0036,.0013,'brass',14,.00038)
        g.box(p+FRONT*.0237,(.0056,.00025,.001),'phosphate',rot=.57)
    if b.near and k==23:
        g.lathe(p,FRONT,[(.016,.0113),(.017,.0125),(.018,.0123),(.0185,.011)],
                 'dull',26)
    depth, thickness = (.02282, .00052) if b.near else (.022, .00035)
    g.box(p+FRONT*depth*scale+(X*sin(a)+Z*cos(a))*.006*scale, (.00165, thickness, .008*scale),
          'legend' if mat!='ivory' else 'dark', rot=-a)
    if b.near:
        # Countersunk eccentric grub screws and spindle calibration graduations.
        axis = X*cos(a)+Z*sin(a)
        g.disk(p+FRONT*.011*scale+axis*.0118*scale, axis, .00155, .0023*scale, 'steel', 9)
        g.disk(p+FRONT*.011*scale+axis*.014*scale, axis, .0009, .0006*scale, 'ink', 6)
    if stops:
        for j in range(11):
            theta = radians(-144+28.8*j)
            g.box(p+FRONT*.00009+(X*sin(theta)+Z*cos(theta))*.0210*scale,
                  (.00096, .0002, (.0044 if j%5==0 else .0022)*scale), 'phosphate', rot=-theta)
        dx, dz = (.017, .0234) if b.near else (.016, .021)
        stamp(g, '0', p-X*dx*scale-Z*dz*scale+FRONT*.00018, .0045, 'dark')
        stamp(g, '10', p+X*dx*scale-Z*dz*scale+FRONT*.00018, .0044, 'dark')
    b.count['knobs'] += 1


def toggle_pair(b, p, guard=False):
    g = b.part('Levers')
    for side in (-1, 1):
        root = p+X*.017*side
        g.disk(root+Y*.0005, FRONT, .010, .002, 'steel', 16)
        g.disk(root+FRONT*.001, FRONT, .0085, .005, 'zinc', 6, .00065)
        g.disk(root+FRONT*.005, FRONT, .006, .004, 'phosphate', 12, .0006)
        s = b.rng.choice((-.38, .38, .38))
        if guard: s = .42*side
        axis = (FRONT+Z*s).normalized()
        prof = [(0, .0025), (.011, .0028), (.021, .004), (.024, .0038), (.025, .0031)]
        if b.near:
            prof = [(0, .0023), (.010, .0024), (.019, .0038), (.022, .0043), (.024, .0040),
                  (.025, .00347), (.026, .00235), (.0266, .0007)]
        g.lathe(root+FRONT*.006, axis, prof, 'nickel', 18 if b.near else 12)
        if b.near:
            g.disk(root+FRONT*.004, FRONT, .007, .0015, 'steel', 18, .0004)
            # Rubber gaiter folds toward the engaged side of the lever.
            g.lathe(root+FRONT*.007, axis, [(-.001, .0055), (.0014, .006),
                    (.003, .0046), (.004, .0049), (.006, .00285)], 'rubber', 14)
            g.disk(root+FRONT*.006+axis*.0069, axis, .00289, .00145, 'brass', 14, .00032)
            for j, c in ((1, 'M'), (-1, 'A')):
                stamp(g, c, root+Z*(.016*j)+FRONT*.00013, .0055, 'phosphate')
    if guard:
        a = p-X*.031+Z*.026
        e = p+X*.029+Z*.026
        rail = [a]+[a+FRONT*(.022+.009*sin(t*pi/12))+X*(.009-.009*cos(t*pi/12))
                    for t in range(7)]
        rail += [e+FRONT*(.022+.009*sin(t*pi/12))-X*(.009-.009*cos(t*pi/12))
                 for t in range(6,-1,-1)]+[e]
        g.line(rail, .00235, 'zinc', 12)
        for r in (a, e):
            g.disk(r+Y*.001, FRONT, .005, .003, 'phosphate', 16)
            g.disk(r+FRONT*.0019, FRONT, .0048, .0031, 'nickel', 6, .00051)
    b.count['pairs'] += 1


def gain_scales(g, p):
    """Engraved channel trims over the main gain. Scuffs follow the spindle."""
    rng = Random(SEED+701)
    for j in range(4):
        master = j==3
        r = .0165 if master else .01795
        q = p+X*(.233 if master else .213+j*.040)+Z*(-.026 if master else .018)+FRONT*.00012
        for k in range(-4, 5):
            a = radians(k*(30 if master else 24))
            u = X*sin(a)+Z*cos(a)
            g.box(q+u*r, (.00091, .00025, .0034 if k%4==0 else .0017), 'phosphate', rot=-a)
        if not master:
            stamp(g, str(j+1), q+Z*.0275, .0053, 'dark', weight=.139)
        else:
            for s, label in ((-1,'-'),(1,'+')):
                stamp(g, label, q+X*(s*.0195)-Z*.012, .0045, 'dark', weight=.14)
    q = p+X*ZERO_X-Z*.015
    # Wear from turning zero, concentrated on the lower rim of the skirt.
    for k in range(16):
        a = rng.uniform(3.13, 4.04)
        pos = q+FRONT*(.00008+k*.000007)+(.0175+.0019*rng.random())*(X*sin(a)+Z*cos(a))
        rub(g, pos, -a+.13, rng.uniform(.001,.005), rng.uniform(.00014,.00053),
            rng.choice(('zinc', 'grey', 'phosphate', 'alloy')), rng)


def service_legend(g, q, text, tilt, tape=False):
    """The same small pantograph alphabet on two generations of label.
    A wrinkled tape edge at GAIN and black embossed strip elsewhere."""
    q += FRONT*.00037
    width=.010+.0066*len(text)
    h=.0103
    u=X*cos(tilt)+Z*sin(tilt)
    v=Z*cos(tilt)-X*sin(tilt)
    if tape:
        lo=[]
        rng=Random(390)
        for k in range(13):
            t=k/12
            p=q+u*(width*(t-.5))
            ring=[]
            for s,d in ((-1,-.00048),(-1,.00013),(1,.00013),(1,-.00048)):
                curl=max(0,t-.78)**2*(.037 if s<0 else .013)
                dx=rng.uniform(-.001,.001) if k in (0,12) else 0
                ring.append(p+u*dx+v*s*(h*.5+rng.uniform(-.00029,.00029))+FRONT*(d+curl))
            lo.append(ring)
        g.loft(lo,'binding')
        stamp(g,text,q+FRONT*.00029,.0058,'dark',tilt,weight=.132)
        rub(g,q-X*.011+Z*.0041+FRONT*.00036,tilt,.007,.00068,'adhesive',rng)
    else:
        g.box(q,(width,.00098,h),'phosphate',.00032,rot=tilt)
        stamp(g,text,q+FRONT*.00055,.0053,'legend',tilt,weight=.128)
        # Raised line below embossed letters, split right where cut.
        g.box(q-v*.0041+FRONT*.00049,(width-.003,.00034,.00062),'grey',rot=tilt)


def calibration_marks(g,p):
    """Ink witness ticks, lacquer and the trace of an earlier setting."""
    rng=Random(331)
    for j,ang in enumerate((-.93,.56,1.18)):
        q=p+X*(.213+j*.040)+Z*.018
        n=Z*cos(ang)+X*sin(ang)
        rub(g,q+n*.0193+FRONT*.00031,-ang+pi/2,.0096,.00122,
            'oxide' if j==1 else 'ivory',rng)
    # The technician climbed out of the empty fastener hole with a
    # screwdriver. A bevel of paint came away on the counterbore.
    for dx in (.055,.303):
        q=p+X*dx-Z*.054+FRONT*.00018
        for j in range(6):
            a=rng.uniform(1.1,2.85)
            n=X*cos(a)+Z*sin(a)
            rub(g,q+n*.0059+FRONT*(j*.000016),a+1.6,rng.uniform(.0016,.005),
                rng.uniform(.00049,.00102),'alloy' if j%3 else 'dull',rng)
        rub(g,q-X*.009+Z*.005,-.59,.0134,.00055,'dull',rng)
    # Two short scratches on the hinge side. A stashed slotted screw
    # replaced a small black rivet when the panel was last fitted.
    for i,u in enumerate((.176,.200,.331,.427,.456)):
        q=p+X*u-Z*.054
        g.disk(q+Y*.0002, FRONT,.00315,.0011,'dull' if i in (0,4) else 'steel',12,.0004)
        if i in (0,1,3):
            g.disk(q+FRONT*.00052, FRONT,.00228,.0014,'zinc' if i!=1 else 'phosphate',12,.00048)
            g.box(q+FRONT*.00191,(.0034,.00028,.00088),'ink',rot=2.11*i+.57)
    q=p+X*.090+Z*.016+FRONT*.00016
    for i in range(6):
        rub(g,q+X*.015-Z*(.002*i)+FRONT*(.000014*i),rng.uniform(-1.21,-.94),
            rng.uniform(.002,.005),.00067,'dull',rng)


def iap_controls(b, x, y, z, w, h):
    """Little clusters of controls on the short upper drawer in the IAP photo."""
    g = b.part('Lacquer')
    p = Vector((x-w/2, y, z))
    # Indexing lines and the access ears either side of the bus controls.
    for dx in (.065, .188, .319, .443):
        g.box(p+X*dx+FRONT*.00008, (.0024, .00022, h-.016), 'legend' if dx!=.188 else 'binding')
    for s in (0, 1):
        q = p+X*(.029 if s==0 else w-.029)
        g.box(q+FRONT*.0015, (.022, .0035, h-.008), 'phosphate' if s==0 else 'zinc', .0007)
        for offset in (-.043, .0, .043):
            r = q+Z*offset
            g.disk(r+FRONT*.003, FRONT, .007, .002, 'steel', 16, .0005)
            g.lathe(r, FRONT, [(.0045, .006), (.007, .006), (.008, .0047)],
                    'nickel' if s==0 else 'steel', 6, False, phase=offset*37+.21)
            if s==0 and offset==0:
                g.disk(r+FRONT*.0078, FRONT, .0047, .0013, 'zinc', 14, .00052)
                g.box(r+FRONT*.00905, (.008, .00022, .0013), 'phosphate', rot=-.97)
            else: g.disk(r+FRONT*.0079, FRONT, .0032, .0005, 'phosphate', 6)
    knob(b, p+X*ZERO_X-Z*.015, 1.00, True)
    toggle_pair(b, p+X*.146+Z*.008, True)
    for j in range(3): knob(b, p+X*(.213+j*.040)+Z*.018, .944)
    knob(b, p+X*.233-Z*.026, .85)
    gain_scales(g, p)
    for u, v, text in ((ZERO_X, .018, 'ZERO'), (.157, -.023, 'ESSAI'), (.276, -.022, 'GAIN'),
                     (.390, .044, 'ALIM'), (.401, -.016, '+  -')):
        if text in ('ESSAI','ALIM','GAIN'):
            service_legend(g,p+X*u+Z*v,text,{'ESSAI':.036,'ALIM':-.044,'GAIN':.061}[text],text=='GAIN')
        else:
            stamp(g, text, p+X*u+Z*v+FRONT*.0001, .0058, 'dark')
    toggle_pair(b, p+X*.361-Z*.019)
    for i in range(2):
        q = p+X*(.353+i*.026)+Z*.021
        g.lathe(q, FRONT, [(0, .0092), (.0014, .0094), (.0038, .0082)],
                'steel' if i==0 else 'zinc', 24)
        g.disk(q+Y*.001, FRONT, .008, .005, 'dark', 20, .001)
        g.lathe(q, FRONT, [(.003, .0064), (.006, .0064), (.008, .0054), (.010, .003),
                         (.0104, .001)], 'glass', 24)
    calibration_marks(g,p)
    # Pressed black underside and flush fasteners in the vacant shelf.
    bot = p-Z*(h*.5+.0017)
    g.box(bot+X*(w/2)+Y*.121, (w-.006, .241, .004), 'phosphate', .0011)
    for j in range(16):
        g.disk(bot+X*(.025+j*.031)+Y*.012-Z*.002, -Z, .003, .0015, 'zinc', 9)


def connector(b, p, n, linked):
    g = b.part('Receptacles')
    r = .016
    m = 14
    g.disk(p-n*.001, n, r*1.14, .006, 'phosphate', m)
    g.disk(p+n*.005, n, r*1.04, .004, 'zinc', 6)
    g.lathe(p, n, [(.008, r*.84), (.018, r*.84), (.019, r*.78), (.019, r*.68), (.012, r*.68)], 'nickel', m)
    g.disk(p+n*.0115, n, r*.67, .0025, 'rubber', m)
    if linked:
        g.lathe(p, n, [(.010, r), (.014, r*1.04), (.028, r*1.04), (.030, r), (.031, r*.70), (.039, r*.64)], 'zinc', m)
        g.disk(p+n*.038, n, r*.65, .006, 'rubber', m)
    else:
        u, v, _ = basis(n)
        for j in range(4):
            a = j*pi/2
            g.disk(p+n*.013+(u*cos(a)+v*sin(a))*.38*r, n, .0013, .003, 'brass', 6)
    b.count['sockets'] += 1


def tether(b, p):
    # Retain the four original panel cap names independently of shelf caps.
    key = 'Cap'+str(sorted(TETHERS).index((b.i, b.panel)))
    b.pivots[key] = p
    g = b.part(key)
    a = p+FRONT*.009
    end = a+Z*(-.066)+X*.007+FRONT*.003
    g.line(arc(a, a+X*.014+FRONT*.013-Z*.005, end-X*.014+Z*.025, end, 9), .0014, 'wire', 6)
    g.disk(end-Z*.014, FRONT, .017, .011, 'rubber', 18, .002)
    g.disk(end-Z*.014+FRONT*.010, FRONT, .013, .004, 'phosphate', 18, .001)
    b.count['tether'] += 1


def front_leads(b, points, h):
    """Small patch cords dressed down to a common strain relief."""
    g = b.part('Jumpers')
    n = len(points)
    direction = -1 if b.i in (1, 4) else 1
    exit_x = sum(p.x for p in points)/n+direction*n*.011
    q = Vector((exit_x, points[0].y, points[0].z-h*.355))
    g.box(q+FRONT*.001, (.024*n+.021, .004, .030), 'phosphate', .0015)
    for i in (-1, 1):
        g.disk(q+X*i*(.012*n+.003)+FRONT*.002, FRONT, .003, .003, 'zinc', 9, .0004)
    for j, p in enumerate(points):
        end = q+X*((j-(n-1)*.5)*.023)
        hinge = p+FRONT*.043
        mid = (end+hinge)*.5+FRONT*(.041+j*.0014)-Z*h*.056
        # A little excess at the loop. Keep the 9 mm PVC clear of the flange.
        tangent = (end-hinge+Y*.039).normalized()
        path = arc(hinge, hinge+FRONT*.023, mid-tangent*.022, mid, 7)[:-1]
        path += arc(mid, mid+tangent*.024, end+FRONT*.043-Z*.012, end, 8)
        mat = (('wire', 'testlead', 'loom', 'loom') if direction==1 else
             ('loom', 'wire', 'loom', 'testlead'))[j%4]
        g.line(path, base.LEAD_D*.5, mat)
        g.disk(end+FRONT*.002, FRONT, .0092, .008, 'rubber', 14, .0015)
        g.disk(end+FRONT*.009, FRONT, .006, .006, 'steel', 12, .001)
        for i in (5, 10):
            g.disk(path[i], path[i+1]-path[i-1], .0054, .004, 'phosphate', 9)
        if (b.i+j)%3==0:
            g.disk(path[3], path[4]-path[2], .0052, .009, 'ivory', 10)
        b.count['leads'] += 1


def controls(b, x, y, z, w, h, ng, nk, nt, ns, nl):
    """Keep the instrument group off-centre, roomy enough to operate."""
    g = b.part('Legends')
    reach = .102*ng+.050*nk+.091*nt+.052*ns
    s = min(1., (w-.113)/max(.001, reach))
    free = w-.113-s*reach
    shift = (.22 if (b.i+b.panel)%2==0 else -.29)*free
    if b.near: shift = -.048
    ax = x-.5*reach*s+shift
    if ng:
        g.box((ax+.051*ng*s, y-.00009, z-.051*s), (.102*ng*s+.009, .00024, .0021), 'legend')
        for a in (ax-.004, ax+.102*ng*s+.004):
            g.box((a, y-.0001, z), (.0021, .00028, .104*s), 'legend')
    for n, pitch, fn in ((ng, .102, gauge), (nk, .050, knob), (nt, .091, toggle_pair)):
        for k in range(n):
            p = Vector((ax+pitch*.5*s, y, z))
            if fn==gauge:
                fn(b, p, .036*s)
            elif fn==knob:
                fn(b, p, scale=.9, stops=(k==0 and not ng))
                stamp(g, ('GAIN', 'REF', 'CDE', 'P', 'V')[k%5], p+Z*.032+FRONT*.0002, .005,
                      'phosphate' if b.panel%2==0 else 'legend')
            else:
                fn(b, p)
                stamp(g, 'M    M', p+Z*.020+FRONT*.00016, .0051, 'legend')
                stamp(g, 'A    A', p-Z*.019+FRONT*.00016, .0051, 'legend')
            ax += pitch*s
    q = []
    for j in range(ns):
        p = Vector((ax+.026*s, y, z+h*.108))
        connector(b, p, FRONT, j<nl)
        stamp(g, 'J '+str(j+1), p+FRONT*.00017+Z*.025, .0056, 'legend')
        if j<nl: q.append(p)
        if j==ns-1 and (b.i, b.panel) in TETHERS: tether(b, p)
        ax += .052*s
    if nl: front_leads(b, q, h)


# --- IAP patch shelves and their local wiring ------------------------------

def saddle_clamp(g, p, s, a, mat, tier):
    """Stamped split saddles around a soft insulating bush. The mounting
    holes in the projecting flanges line up on the screw axes."""
    across = X*cos(a)+Y*sin(a)
    out = X*sin(a)+FRONT*cos(a)
    rad = .0139*s
    for side in (-1, 1):
        profile = [(-.0224*s, .0015, .0035), (-.0206*s, .0015, .0048),
                   (-.0150*s, .0015, .0048), (-.0139*s, .0023, .0047)]
        turns = 14 if not tier else 9
        for j in range(turns+1):
            t = .205+(pi-.410)*j/turns
            profile.append((-rad*cos(t), rad*sin(t), .0043))
        profile.extend([(-x, y, z) for x, y, z in profile[:4][::-1]])
        rings = []
        for j, (x, y, h) in enumerate(profile):
            prev = profile[max(0, j-1)]
            nxt = profile[min(j+1, len(profile)-1)]
            normal = (out*side*(nxt[0]-prev[0])-across*(nxt[1]-prev[1])).normalized()
            pt = p+across*x+out*(side*y)
            # Sweep the rolled edge, facing the outside of the saddle.
            rings.append([pt+Z*dz+normal*dn for dz, dn in (
                (-h, -.0003), (h, -.0003), (h, .001), (h-.0005, .0015),
                (-h+.0005, .0015), (-h, .001))][::side])
        g.loft(rings, mat, True)
    for side in (-1, 1):
        site = p+across*side*.0184*s
        g.disk(site-out*.008, out, .0022, .014, 'steel', 10)
        g.disk(site-out*.006, out, .00374, .0036, 'zinc', 6)
        g.disk(site+out*.0028, out, .00395, .0011, 'phosphate', 12)
        g.disk(site+out*.0036, out, .00334, .003, 'nickel', 12, .00055)
        g.disk(site+out*.00648, out, .0017, .00027, 'steel', 6)


def drain_lead(g,p,a,s):
    """An auxiliary earth runs off one saddle bolt to a nearby stud,
    close to the loom but never strapped tightly to it."""
    across=X*cos(a)+Y*sin(a)
    out=X*sin(a)+FRONT*cos(a)
    stud=p+across*(-.0184*s)+out*.005+Z*.044
    lug=p-X*.024+FRONT*.019+Z*(.044-D_PLUG_HEIGHTS[0][1])
    g.disk(lug-Z*.001, Z, .0049,.003,'steel',12,.0004)
    g.disk(lug+Z*.001, Z, .0039,.003,'dull',6,.00047)
    g.disk(lug+Z*.002, Z, .0019,.003,'zinc',10,.00035)
    g.disk(stud-out*.001,out,.0041,.0018,'brass',12,.00026)
    eye=stud-X*.006+FRONT*.002
    first=lug+X*.004+Z*.003
    mid=stud+FRONT*.029+Z*.008+X*.012
    # The rolled eye rests under the screw. Its slack falls forward.
    h=arc(stud,eye+Z*.008,mid+Z*.017,mid,9)[:-1]
    # Turn underneath the lug from the outside, not through the barrel.
    h+=arc(mid,mid-Z*.020+FRONT*.009,first+FRONT*.012+Z*.007,first,10)
    h.append(lug+Z*.0016)
    g.line(h,.00146,'cord',7)
    for a,b in ((1,3),(-4,-2)):
        g.disk(h[a],h[b]-h[a],.00212,(h[b]-h[a]).length,'rubber' if a==1 else 'dull',9,.00048)


def multipole(b, p, i, tier):
    """A silver plug, grip ring and two-piece cable clamp. Terminals face up."""
    g = b.part('Couplings')
    s = (.94, 1., 1.06, .90, 1., .98)[i]
    if tier: s *= (.9,.9,.85,.89,.94,1.)[i]
    n = 24 if not tier else 18
    metal = (('dull', 'zinc', 'alloy', 'phosphate', 'nickel', 'zinc'),
             ('phosphate', 'zinc', 'dull', 'nickel', 'sage', 'dull'))[tier][i]
    locking = ('dull' if i in (0, 1) else 'zinc') if not tier else 'steel'
    blackened = (tier, i) in ((0,0), (0,3), (1,0), (1,4))
    delta = D_PLUG_HEIGHTS[tier][i]-.052
    low = delta < -.007
    g.disk(p-Z*.001, Z, .023*s, .004, 'steel', n, .0007)
    g.lathe(p, Z, [(.0025,.022*s), (.0077,.022*s), (.0085,.021*s)],
            locking, 8, False, phase=.23*i+.1*tier-.1)
    # Machined recess, dull finish on the milled flats and a black gasket.
    # Recessed short brass inserts on the lower box. Two older locking
    # rings have spanner flats in place of the fine milled grip.
    if low:
        profile = [(.007, .018), (.009, .0205), (.011, .0205), (.012, .0192),
                   (.0185, .0192), (.020, .0175), (.0208, .0153), (.043+delta, .0153)]
        mats = ['steel', metal, 'steel', 'zinc', metal, 'zinc', 'zinc' if tier or i==5 else 'nickel']
        at = .011
    else:
        profile = [(.007, .017), (.010, .017), (.012, .020), (.015, .020),
                 (.0155, .018), (.025, .018), (.026, .0205), (.028, .0205),
                 (.030, .0165), (.034+delta*.46, .0165), (.035+delta*.46, .015), (.043+delta, .015)]
        mats = [metal, 'zinc', 'alloy', 'steel', metal, 'steel', metal, 'zinc', metal, 'steel', 'phosphate']
        at = .015
    if blackened:
        mats = [metal if m in ('nickel','alloy','zinc') else m for m in mats]
    g.lathe(p, Z, [(h, r*s) for h, r in profile], mats, n)
    grip = [(0, .0197*s), (.001, .021*s), (.007, .021*s), (.008, .0199*s)]
    flats = (tier,i) in ((0, 1), (1, 3))
    ridges = 24 if not tier else 18
    g.lathe(p+Z*at, Z, grip, metal, 10 if flats else 2*ridges, False,
            phase=.39 if flats else 0, lobes=0 if flats else ridges)
    if flats:
        g.lathe(p+Z*(at+.0025), Z, [(0, .02133*s), (.0017, .02133*s)], 'brass', 10, False, phase=.39)
    if i==2 and not tier:
        g.disk(p+Z*.010, Z, .0208, .0027, 'brass', n, .0004)
    if (i+tier)%2==1 and not blackened:
        g.lathe(p, Z, [(.004, .0227*s), (.005, .0233*s), (.006, .0227*s)], 'zinc', n)
    p = p+Z*delta
    g.disk(p+Z*.042, Z, .014*s, .009, 'ivory' if i%3 else 'loom', n, .0005)
    g.disk(p+Z*.048, Z, .012, .007, 'rubber', n, .0008)
    if i==0 or i==4:
        g.disk(p+Z*.041, Z, .013, .0024, 'binding', n)
    a = b.rng.uniform(-1.21, 1.21)
    saddle_clamp(g, p+Z*.044, s, a, ('sage' if tier else 'dull') if blackened else 'zinc', tier)
    if not tier and i==1:
        drain_lead(g,p,a,s)
    b.count['sockets'] += 1
    return p+Z*.052


def cable_route(start, end, i, tier):
    """Two joined bends, with a little weight between the last tie and the gland."""
    sign = 1 if tier==0 else -1
    j = 5-i if tier else i
    reach = (.076, .121, .057, .029, .042, .041)[j]
    rise = (.032, .092, .016, .023, .067, .043)[j]
    depth = (.053, .011, .006, .052, .035, .066)[j]
    if tier:
        # The lower loom runs across the tray. Leads at this end have been
        # strapped down for clearance, with a short dressed loop at plug 7.
        rise = (.059, .054, .036, .071, .031, .045)[j]
        reach = (.052, .103, .049, .070, .018, -.012)[j]
        depth = (.051, .022, .055, -.022, .040, .045)[j]
    elbow = start+X*(sign*reach)+Y*depth+Z*rise
    out = (end-elbow).normalized()
    slope = (out+Z*(.34 if j%2 else .2)).normalized()
    a = arc(start, start+Z*(rise*.80)-Y*.004+X*(.007*sin(i*3.7)), elbow-slope*.028, elbow, 8)
    gap = (end-elbow).length
    c = arc(elbow, elbow+slope*(gap*.37), end-Y*(gap*.28), end, 12)
    # Fair out the change of curvature where the two arcs meet.
    for j in (6, 7, 8):
        a[j] = a[j].lerp((a[j-1]+(c[1] if j==8 else a[j+1]))*.5, .65)
    c[0] = a[8]
    droop = (.110 if tier else .086)*gap
    return a[:-1]+[v-Z*(droop*sin(pi*k/12)**2) for k, v in enumerate(c)]


def tape_flag(g, p, axis, side, digits):
    """A folded number tag with one end no longer stuck down."""
    # y0 is the face of the tape toward the passage. The free edge has
    # the spring of a double fold. The turned-back corner shows old gum.
    mat = 'binding'
    up = axis.normalized()
    front = (FRONT-up*up.dot(FRONT)).normalized()
    u = up.cross(front)*side
    g.disk(p-up*.0075, up, .0117, .015, mat, 18, .00034)
    def tail(a, h, d=0):
        rise = .0009*sin(pi*a)+.0003*a
        if digits=='J2':
            # Stretch at the fold and a slightly ragged tear across the end.
            rise -= .0024*a*a
            if a>.96:
                a += .017*sin(860*h+.6)+.045*h/.0074
        curl = .0021*sin(a*1.5*pi)+.0066*a*a
        crease = max(0, (a-.70)*3.3)*max(0, h+.005)
        if digits=='J2': curl += .43*h*a
        return p+up*(h+rise-.27*crease)+u*(.005+a*.0283)+front*(.006+curl+.31*crease+d)
    rings = []
    for j in range(14):
        a = j/13
        rings.append([tail(a, .0074*(k/5-1), d) for d, row in (
                      (0,range(11)),(-.0006,range(10,-1,-1))) for k in row][::-side])
    # The paper faces a camera near the floor, so retain the curled tip.
    g.loft(rings, mat, True)
    stamp(g, digits, p, .0062, 'dark', weight=.135,
          wrap=lambda x, z:tail(.51+side*x/.0283, z, .00025))


def overwrap(g, path, a, z, mat):
    """Friction tape at a chafe point. Half-lap ridges, low split on the fold."""
    rings = []
    u = X
    for j in range(4*(z-a)+1):
        index = min(z-1, a+j//4)
        t = a+.25*j-index
        p = path[index].lerp(path[index+1], t)
        slope = (path[index+1]-path[index-1]).lerp(path[index+2]-path[index], t).normalized()
        u = (u-slope*u.dot(slope)).normalized()
        v = slope.cross(u)
        ring = []
        for k in range(14):
            h = tau*k/14
            layer = (.5+.5*cos(h-pi*j*.84))**3
            radius = .0111+.00062*layer+.00032*sin(3*h+.24*j)+.00013*cos(7*h)
            fold = .0014*sin(h+j*.21)+.00056*cos(2*h-.36)
            ring.append(p+radius*(u*cos(h)+v*sin(h))+slope*fold)
        rings.append(ring)
    g.loft(rings, mat)
    # Overlapping linen turns with an exposed edge on the outside.
    if mat=='linen':
        strand = []
        for j in range(29):
            k = 1+j*(len(rings)-3)/28
            a = int(k)
            p = rings[a][j%14].lerp(rings[a+1][j%14], k-a)
            strand.append(p)
        g.line(strand, .00083, 'binding', 5)


def lacing(b, g, path, i, tier, indices):
    """Dark lacing tape and split cotton ends. A few later repairs."""
    rng = Random(7*i+343*tier+SEED)
    a, z = WRAPPED.get((tier, i), (-1, -1))
    if a>0:
        overwrap(g, path, a, z, 'linen' if tier==0 else 'wax')
    for j in indices:
        if a<j<z: continue
        p = path[j]
        axis = (path[j+1]-path[j-1]).normalized()
        r = .0122 if j in (a, z) else .0108
        m = 'dark' if j<12 else 'wire'
        width = rng.uniform(.0032, .0049)
        g.disk(p-axis*(width*.5), axis, r, width, m, 14, .00032)
        if j<12:
            knot_dir = (FRONT-axis*axis.dot(FRONT)).normalized()
            knot = p+knot_dir*(r-.0007)
            g.disk(knot-axis*.002, axis, .0024, .004, m, 7)
            v = (axis.cross(knot_dir))*rng.choice((-1, 1))
            g.line((knot, knot+axis*.002+v*.005,
                    knot+axis*rng.uniform(-.001, .006)+v*rng.uniform(.008, .014)-Z*.002), .00088, m, 5)
            if i in (0, 1, 3) and j in (3, 6, 9, 10):
                tip = knot+axis*.006+v*.017-Z*.009+FRONT*.004
                g.line(arc(knot, knot-axis*.003+v*.006, tip+Z*.011, tip, 5), .00079, 'wire', 5)
    if tier and i==4:
        # The last turn of old waxed cloth has lifted and caught dust.
        axis=(path[7]-path[5]).normalized()
        g.disk(path[6]-axis*.0024,axis,.0118,.0049,'binding',16,.0005)
        g.disk(path[6]+axis*.001,axis,.0122,.001,'wire',16,.0003)
        root=path[6]+FRONT*.0102
        g.line(arc(root,root-Z*.012,root+X*.007+FRONT*.003-Z*.011,root+X*.003-Z*.018,7),
               .00124,'wax',6)
    if (i, tier) in ((1, 0), (4, 0), (2, 1)):
        axis = (path[5]-path[3]).normalized()
        if i in (1, 2):
            tape_flag(g, path[4], axis, 1 if i==1 else -1, 'J2' if i==1 else '09')
        else:
            g.disk(path[4]-axis*.006, axis, .011, .013, 'ivory', 18)
            g.disk(path[4]-axis*.004, axis, .0113, .0016, 'red', 18)
    # A stiffer black overwrap at the foot of the replaced signal lead.
    if (tier, i) in ((0,3), (1,0)):
        g.line(eased(path[:4]), .0111, 'rubber', 14)
        u = (path[3]-path[2]).normalized()
        g.disk(path[3]-u*.005, u, .0117, .005, 'binding' if not tier else 'phosphate', 16)


def loomed_tail(b, g, start, end, i, tier):
    path = cable_route(start, end, i, tier)
    rng = b.rng
    angle = rng.uniform(0, pi)
    twist = rng.uniform(-1.2, 1.8)+(.3, -1.1, .4, 1.3, -.7, .9)[i]
    # Parallel transport around the bends keeps conductors in the same order.
    u = X
    axes = []
    for j, q in enumerate(path):
        axis = (path[min(j+1, 20)]-path[max(j-1, 0)]).normalized()
        u = (u-axis*u.dot(axis)).normalized()
        axes.append((u, axis.cross(u)))
    indices = (rng.choice((2, 3, 4)), rng.choice((9, 10, 11)), rng.choice((14, 15, 16)))
    if tier==0 and i==0:
        indices = (2, 3, 10, 16)
        b.count['double'] += 1
    elif i in (1, 4) and not tier:
        indices = (6, 11, indices[-1])
    elif tier and i==2:
        indices = (8, 11, indices[-1])
    if (tier, i)==(0, 2): indices = (4, 9, 16)
    wrap = WRAPPED.get((tier, i), ())
    tagged = (i, tier) in ((1, 0), (4, 0), (2, 1))
    ties = sorted(set((0,)+indices+wrap+((4,) if tagged else ())+(20,)))
    if (tier, i) in JACKET:
        b.count['jackets'] += 1
        # Tinned braid under a rubber or varnished cambric oversleeve.
        g.line(eased(path), .00992 if i!=4 else .0085, JACKET[tier,i], 14)
        lacing(b, g, path, i, tier, indices)
        b.count['leads'] += 1
        return
    g.line(path, .0053, 'loom', 7)
    # Position and amount of slack between two lashings. Give the loose
    # spans a second corner cut so they have soft bends even in profile.
    loose = {(0,1,2):(0,.016), (0,1,3):(0,.010), (0,1,6):(0,.017),
             (0,1,7):(0,.006), (0,4,3):(0,.013), (0,4,5):(0,.005),
             (1,2,5):(4,.014), (1,2,6):(4,.008), (1,2,8):(0,.008),
             (1,3,1):(0,.005), (1,5,4):(4,.015)}
    for wire in range(CONDUCTORS):
        seq = []
        restraint, bow = loose.get((tier,i,wire),(-1,0))
        for j, (q, (u, v)) in enumerate(zip(path, axes)):
            a = angle+wire*tau/CONDUCTORS+twist*(j/20+.116*sin(j*.7))+.047*sin(j*.52+wire*1.1)
            r = .00741+.00033*cos(.75*j+wire*.37)
            # A wire takes a slightly longer arc than its neighbours and
            # settles under its own weight between its two lashings.
            span = next((pair for pair in zip(ties, ties[1:]) if pair[0]<j<pair[1]), None)
            if span and span!=wrap:
                lo, hi = span
                amt = sin(pi*(j-lo)/(hi-lo))**2
                free = (.0021+.0019*sin((i+3)*1.738+wire*1.51))
                if (wire+i)%7==2 and (i, tier) in ((0, 0), (1, 0), (2, 0), (3, 1)): free += .0036
                if lo==0: free *= .62
                if lo==restraint:
                    t=(j-lo)/(hi-lo)
                    amt=sin(pi*t)**1.44
                    free += bow*(.88+.24*sin(wire*5.1)*cos(pi*t))
                    # At the fronts of the bundles, individual singles lift
                    # forward, then fall back at different points before
                    # entering the same binding. No shift under a tie.
                    a += amt*.30*sin(wire+i)
                    q = q + FRONT*(amt*bow*(.47+.24*cos(wire)))
                    q = q - Z*(bow*.16*amt*t)
                if j>10: free *= .26
                r += amt*free
                q = q-Z*(amt*free*.33)
            seq.append(q+(u*cos(a)+v*sin(a))*r)
        color = 'loom' if tier else 'ivory'
        if (wire+i)%4==0: color = 'adhesive' if tier else 'loom'
        if (wire+i*3)%5==1: color = 'linen'
        if not tier and i==1 and wire in (2,4): color = 'adhesive'
        if not tier and i==1 and wire==6: color = 'linen'
        if not tier and i==1 and wire==7: color = 'oxide'
        if tier and i==2 and wire==8: color = 'cord'
        if not tier and (i, wire) in ((5,1),(4,3)): color = 'testlead'
        if tier and i==2 and wire==5: color='linen'
        if tier and i==5 and wire==4: color='cord'
        if not tier and i==0 and wire%2==0: color = 'binding'
        if tier and i==5 and wire%4==1: color = 'cord'
        if i==3 and wire==2: color = 'wire'
        # Preserve the near arcs, decrease sampling behind the box.
        front = eased(seq[:10])
        if bow:
            front=eased(front)
            for j in range(2,14):
                front[j]=front[j].lerp((front[j-2]+front[j+2])*.5,.76)
        strand = front[:-1]+seq[10:15]+seq[16::2]
        g.line(strand, .00228+.00016*sin(7*wire+i), color, 7 if not tier else 6)
        # Split insulating ferrules on three long free strands. Sleeve
        # follows the wire, even at the change of direction under J2.
        if (tier,i,wire) in ((0,1,2),(0,1,6),(1,2,8)):
            mid = (6 if wire==6 else 11) if not tier else 8
            centre=strand[mid]
            along=(strand[mid+1]-strand[mid-1]).normalized()
            g.lathe(centre,along,[(-.0068,.0025),(-.006,.00345),(-.002,.00345),
                    (0,.00365),(.006,.00345),(.0066,.0027)],
                    ['wire','wax' if wire==6 else 'wire','oxide' if not tier else 'wax','wire','dark'],10)
    lacing(b, g, path, i, tier, indices)
    b.count['leads'] += 1


def eased(path):
    """One corner-cutting pass smooths the small-radius cable bends."""
    result = [path[0]]
    for a, b in zip(path, path[1:]):
        result.extend((a.lerp(b, .24), a.lerp(b, .76)))
    return result+[path[-1]]


def keeper(b, g, l, r, z):
    """Jacketed draw spring across the upper box. Anchors into both cheeks."""
    start = Vector((l+.037, .070, z+.038))
    length = r-l-.074
    def at(t):
        return start+X*(length*t)-Z*(.0036*t*(1-t)*4)
    g.line([at(i/24) for i in range(25)], .0033, 'steel', 10)
    turns = KEEPER_TURNS
    loop = []
    for j in range(8*turns+1):
        a = tau*j/8
        t = .014+.801*j/(turns*8)
        loop.append(at(t)+(.00353*(Z*cos(a)+FRONT*sin(a))))
    g.line(loop, .00124, 'zinc', 6)
    for shift in (.007, .82, .934):
        g.disk(at(shift), X, .0052, .004, 'nickel', 16, .00065)
    for k in range(5):
        g.disk(at(.835)+X*(k*.004), X, .008, .0037, 'panel', 16, .00072)
    for s, t in ((1, 0), (-1, 1)):
        g.disk(at(t)-X*s*.0045, X*s, .0065, .007, 'steel', 16, .001)
        g.disk(at(t)-X*s*.006, X*s, .007, .003, 'zinc', 8, .00055)


def spare_port(b, p, tier):
    """An open keyed socket and its dust cover on the front lip of the tray."""
    g=b.part('Couplings')
    g.disk(p-Z*.001,Z,.023,.005,'phosphate',8,.0007)
    g.disk(p+Z*.003,Z,.021,.005,'dull',8,.001)
    g.lathe(p,Z,[(.007,.016),(.010,.016),(.011,.018),(.014,.018),
              (.015,.016),(.022,.016),(.023,.0155),(.023,.0132),(.012,.0132)],
              ['zinc','steel','zinc','zinc','steel','nickel','nickel','phosphate'],20)
    g.disk(p+Z*.011,Z,.0135,.003,'rubber',20)
    for j in range(7):
        a=j*pi/3
        q=p+Z*.012+(X*cos(a)+Y*sin(a))*(.0077 if j else 0)
        g.disk(q,Z,.0015,.0065,'brass',8,.00042)
    for a in (0,2.094,4.188):
        n=X*sin(a)+FRONT*cos(a)
        g.disk(p+Z*.018+n*.0154,n,.0018,.0031,'nickel',10,.0004)
    b.count['sockets']+=1
    # The ball chain runs over a small retaining tab. Free section pivots at
    # the lip, forward of the draw spring. Centre the cap's mass below it.
    anchor=p+FRONT*.017+Z*.010
    extension=.018 if tier else 0.
    tab=anchor+FRONT*(.047+extension)+X*(.011 if tier else -.010)-Z*.009
    g.line(arc(anchor,anchor+FRONT*.014+Z*.006,tab+Y*.014+Z*.003,tab,6),.0011,'steel',6)
    edge=p+FRONT*.031
    g.box(tab+Y*(.018+extension*.5)-Z*.002,(.009,.042+extension,.003),'dull',.0006)
    g.disk(tab-Z*.003,X*.09+Z,.003,.0039,'zinc',10,.00054)
    g.disk(edge+X*(tab.x-edge.x)+Y*.005-Z*.002,Z,.003,.003,'nickel',10)
    b.count['tether'] += 1
    key='Drop'+str(tier)
    b.pivots[key]=tab
    g=b.part(key)
    length=.036 if tier else .029
    end=tab-Z*length+FRONT*.003
    if tier:
        # The lower cover hangs on its original short loop of stiff cord.
        end-=X*.010
        for side in (-1,1):
            q=tab+X*(side*.001)
            g.line(arc(q,q+X*(side*.009)+FRONT*.006-Z*.009,
                       end+Z*.016+X*(side*.007),end,9),.00084,'dull',6)
        g.disk(tab-Z*.009,Z,.003,.006,'rubber',9,.0005)
    else:
        g.line((tab,end),.0009,'steel',6)
        for j in range(7):
            q=tab.lerp(end,j/7)
            g.lathe(q,-Z,[(0,.001),(.001,.0019),(.0022,.00185),(.003,.001)],'zinc',7)
    color='oxide' if not tier else 'rubber'
    axis=(FRONT+X*(1.4 if tier else .13)+Z*(.34 if tier else -.16)).normalized()
    q=end-Z*.017
    g.disk(end+Z*.003,-Z,.003,.006,'nickel',9,.00045)
    g.lathe(q,axis,[(-.008,.0168),(-.007,.0183),(-.004,.0185),
                 (-.003,.017),(.006,.017),(.008,.0155),(.0085,.014)],
                 ['wire' if tier else 'phenolic',color,color,color,color,color],28)
    g.lathe(q,axis,[(-.002,.017),(.004,.017)],color,40,False,lobes=20)
    g.disk(q+axis*.008,axis,.0105,.0012,'phosphate' if tier else 'oxide',20,.00055)
    # Moulded lip around a recessed centre, swaged chain anchor.
    g.lathe(q,axis,[(.0078,.014),(.0091,.0136),(.0099,.0122),(.0099,.0109),
            (.0091,.010)],color,28,caps=False)
    g.disk(q+axis*.009,axis,.0036,.0012,'dull',14,.00032)
    g.disk(q+axis*.0101,axis,.0023,.00084,'zinc',12,.00045)
    g.disk(q+axis*.0109,axis,.0011,.00011,'phosphate',10)
    if not tier:
        # Wear is confined to the raised outer lip of the twisting cap.
        u,v,_=basis(axis)
        for a, extent, mat in ((.67,.43,'cord'),(.19,.15,'wax'),(2.3,.67,'phenolic'),(4.4,.37,'wire')):
            rings=[]
            for k in range(9):
                theta=a+k*extent/8
                n=u*cos(theta)+v*sin(theta)
                radius=.01197+.00024*sin(k*1.19)
                half=.00052*sin(k*pi/8)**.62+.00009
                rings.append([q+n*(radius+r)+axis*d for r,d in (
                              (-half,.00994),(-half,.00953),(half,.00953),(half,.00994))])
            g.loft(rings,mat)


def tray_wear(g,l,r,y,z,tier):
    """Spanner slips, rubs on the shelf lip and old lacquer at one fixing."""
    rng=Random(8374+tier)
    for x,span in ((l+.093,.033), (l+.275,.019), (r-.071,.040)):
        q=Vector((x,FACE-.00612,z+.019))
        for i in range(9):
            a,b=rng.uniform(-.48,.48),rng.uniform(-.002,.002)
            p=q+X*(a*span)+Z*b+FRONT*(i*.000022)
            rub(g,p,rng.uniform(-.18,.21),span*rng.uniform(.08,.55),rng.uniform(.00042,.00156),
                rng.choice(('alloy','zinc','dull','grey','wire','steel')),rng)
    # On the older painted plate a small crescent shows where the
    # retaining nut slipped. The marked number was stamped over it.
    if tier:
        q=Vector((l+.314, y-.00012, z+.062))
        for i in range(8):
            a=rng.uniform(-1.,.17)
            pos=q+X*(sin(a)*.018)-Z*(cos(a)*.018)+FRONT*(i*.000022)
            rub(g,pos,a,rng.uniform(.002,.006),rng.uniform(.0004,.00136),
                rng.choice(('dull','zinc','phosphate')),rng)
    else:
        q=Vector((l+.041, y-.0032, z+.044))
        g.line((q+Z*.002,q+Z*.004+Y*.00043,q+Z*.005+Y*.0029,
                q+Z*.008+Y*.0029),.00091,'oxide',6)


def patch_shelf(b, l, r, z, tier):
    g = b.part('Patch'+str(tier))
    x = (l+r)*.5
    # Breakout boxes in two colours. The feet sit down into the sheet tray.
    y = .085 if not tier else .104
    g.box((x, y+.1195, z+.0465), (r-l-.058, .239, .059), 'phosphate' if not tier else 'blue', .0025)
    for h in (.026, .066):
        g.box((x, y, z+h), (r-l-.061, .004, .003), 'deck', .0006)
    for a in (l+.041, r-.041):
        g.disk((a, y+.0005, z+.044), FRONT, .004, .003, 'nickel', 10, .0008)
    for i, offset in enumerate(D_PATCH_OFFSETS[tier]):
        # The lower patching is already going the other way. Their looms
        # gather in opposite corners, through a single gland in the back.
        p = Vector((l+offset, y+D_PATCH_DEPTHS[tier][i], z+.076))
        if (tier,i) in PARKED:
            b.count['parked'] += 1
            spare_port(b, p, tier)
            # Park the spare plug in a deep clip, on the same mounting plate.
            # Its original feed still reaches the gland with the others.
            pedestal = p+Y*(.104 if not tier else .078)+X*(-.018 if not tier else .012)
            g.box(pedestal+Z*.007, (.044,.043,.016), 'deck', .0018)
            g.disk(pedestal+Z*.013, Z, .018, .018, 'phosphate', 18, .0015)
            g.disk(pedestal+Z*.024, Z, .019, .011, 'dull', 15, .001)
            g.disk(pedestal+Z*.032, Z, .012, .014, 'rubber', 16, .0015)
            start=pedestal+Z*.044
            b.rng.random()  # retain the hand-set rotations of the saddles
        else:
            start = multipole(b, p, i, tier)
        j = i if tier==0 else 5-i
        end = Vector((r-.167+.023*j if tier==0 else l+.167-.023*j,
                    b.d-.019, z+.190+.021*(j%2)))
        loomed_tail(b, g, start, end, i, tier)
        stamp(g, str(i+1+tier*6), (p.x, y-.00017, z+.056), .005, 'legend')
    tray_wear(g,l,r,y,z,tier)
    # Two support cheeks and a horizontal metal keeper across the drawer.
    g.box((r-.106 if not tier else l+.106, b.d-.030, z+.200), (.162, .018, .069), 'rubber', .005)
    for s, a in ((1, l+.014), (-1, r-.014)):
        g.box((a, .094, z+.037), (.023, .054, .044), 'grey', .003)
        g.disk((a, .068, z+.038), FRONT, .005, .004, 'steel', 6)
        if not tier:
            g.disk((a, .070, z+.038), X*s, .006, .026, 'zinc', 14)
            g.disk((a, .067, z+.052), FRONT, .0038, .002, 'nickel', 12, .00055)
            g.box((a, .0649, z+.052), (.005, .00033, .00093), 'steel', rot=-s*.72)
    if tier==0:
        keeper(b, g, l, r, z)
        b.count['old'] += 1
        inventory_shadow(g, Vector((l+.240, y-.00008,z+.057)),.036,.012,-.049,'phosphate',432)
        # Dry cloth originally taped across two sockets. Residue at the
        # back of the tray remains where the lead was torn out.
        rng=Random(396)
        for j in range(8):
            q=Vector((l+.127+rng.uniform(-.023,.023),y-.00018-j*.000023,z+.071))
            rub(g,q,rng.uniform(-.07,.18),rng.uniform(.003,.011),
                rng.uniform(.0008,.0022),rng.choice(('dull','deck','steel','zinc')),rng)
    else:
        pos=Vector((x-.046,y-.0007,z+.045))
        g.box(pos, (.045, .0018, .013), 'dull', .00048,rot=.031)
        g.box(pos+FRONT*.00073, (.042, .00065, .0115), 'phosphate', .00024,rot=.031)
        stamp(g, 'ZX 15', pos+FRONT*.00113, .0057, 'legend',angle=.031)
        for side in (-1,1):
            g.disk(pos+X*(side*.0186)+Z*(side*.00056)+FRONT*.0009, FRONT, .00144, .0011,'zinc',10,.00044)


# Pantograph alphabet on a 4 by 6 grid, y up. Also used for the silk screen
# on the red bottle. Ink has no visible edge thickness at this scale.
GLYPH = {
    '0':'103041453616050110',
    '1':'052620 1030',
    '2':'0516364544230040', '3':'06364534233441301001',
    '4':'30360242', '5':'4606033341301001', '6':'4536160501103041322303',
    '7':'06461310', '8':'13334241301001021304051636454433', '9':'0110304145361605041343',
    'A':'00041526354440 0242', 'B':'00063645433303 3342413000', 'C':'4536160501103041',
    'D':'00062645413000', 'E':'46060040 0333', 'F':'460600 0333', 'G':'45361605011030414323',
    'H':'0006 4046 0343', 'I':'0646 2620 0040', 'J':'4641100112', 'K':'0006 460240',
    'L':'060040', 'M':'0006234640', 'N':'00064046', 'O':'103041453616050110',
    'P':'00063645443303', 'Q':'103041453616050110 2240', 'R':'00063645443303 2340',
    'S':'453616050413334241301001', 'T':'0646 2620', 'U':'060110304146',
    'V':'0602204246', 'W':'0600234046', 'X':'0640 0046', 'Y':'062346 2320',
    'Z':'06460040', '/':'0046', '-':'0343', '.':'2021', '+':'0343 2125', ' ':''
}


# --- Stencilling and evidence of use ---------------------------------------

def ink_line(g, pts, width, mat):
    # Letters are ribbons on the local XZ skin. Short chords follow the bottle.
    for a, b in zip(pts, pts[1:]):
        if (b-a).length<.000001: continue
        q = (b-a).normalized()
        w = FRONT.cross(q).normalized()*width*.5
        i = len(g.verts)
        g.verts.extend((a-w, b-w, b+w, a+w))
        g.face((i, i+1, i+2, i+3), mat)


def stamp(g, text, p, h, mat='legend', angle=0, weight=.105, wrap=None):
    c = Vector(p)
    scale = h/6
    for k, ch in enumerate(text):
        for stroke in GLYPH[ch].split():
            pts = []
            for j in range(0, len(stroke), 2):
                u = ((k-(len(text)-1)*.5)*6+int(stroke[j])-2)*scale
                v = (int(stroke[j+1])-3)*scale
                u, v = u*cos(angle)-v*sin(angle), u*sin(angle)+v*cos(angle)
                pts.append(c+X*u+Z*v if wrap is None else wrap(u, v))
            ink_line(g, pts, h*weight, mat)


def id_strip(b, x, y, z, ident):
    g = b.part('ID')
    w = max(.046, .0074*len(ident)+.013)
    g.box((x, y-.0006, z), (w, .0013, .013), 'phosphate', .00045)
    stamp(g, ident, (x, y-.00134, z), .0068, 'legend')
    for s in (-1, 1):
        g.disk((x+s*(w*.5-.0035), y-.0012, z), FRONT, .0012, .0006, 'zinc', 8)
    b.count['strips'] += 1


def rub(g, p, angle, length, halfwidth, mat, rng):
    """An irregular feather of exposed primer or metal on a front edge."""
    axis = X*cos(angle)+Z*sin(angle)
    across = Z*cos(angle)-X*sin(angle)
    n = 12
    last = None
    for i in range(n+1):
        t = i/n
        sz = halfwidth*(.05+sin(t*pi))*rng.uniform(.32, 1.35)
        centre = p+axis*((t-.5)*length)+across*(rng.uniform(-.18, .18)*halfwidth)
        v = len(g.verts)
        g.verts.extend((centre-across*sz, centre+across*sz))
        if last is not None: g.face((last, v, v+1, last+1), mat)
        last = v


def witness(b):
    """Finger catches on the IAP uprights and lip, under the test panel."""
    g = b.part('Witness')
    rng = Random(SEED+206)
    # In front of the load-bearing pillar, and where it slid into the rail.
    for x, y, z, span, ang in (
            (D_EXT-.006, .0535, .056, .045, pi*.5),
            (D_EXT+.004, .0535, .371, .026, pi*.5),
            (D_SPLIT-.005, .0535, .242, .023, pi*.5),
            (D_EXT+.098, .034, b.hi+.006, .065, 0),
            (.025, .034, .264, .031, pi*.5),
            (.34, FACE-.006, .033, .080, 0),
            (.568, FACE-.006, .030, .023, 0),
            (.68, FACE-.006, -.223, .028, 0),
            (.314, FACE+.00648, .276, .056, 0)):
        p = Vector((x, y-.0001, z))
        axis = X*cos(ang)+Z*sin(ang)
        off = Z*cos(ang)-X*sin(ang)
        for j in range(rng.randint(5, 10)):
            pt = p+axis*(span*rng.uniform(-.4, .4))+off*rng.uniform(-.002, .002)
            mat = rng.choice(('zinc', 'alloy', 'grey', 'grey', 'steel'))
            rub(g, pt+FRONT*(j*.000013), ang+rng.uniform(-.21, .19),
                span*rng.uniform(.04, .32), rng.uniform(.00021, .00145), mat, rng)
    # Red inspection lacquer over the shank of one of the frame bolts.
    q = Vector((.045, .0292, b.hi+.018))
    g.line([q-X*.003, q-X*.006+Y*.0002, q-X*.007+Y*.0033, q-X*.011+Y*.0045], .00071, 'red', 6)
    # One scratch under the bottom row of screws, left by the driver.
    q = Vector((.213, .05338, .389))
    for j, dx in enumerate((0, .0016)):
        rub(g, q+X*dx, -1.16, .012, .00041, 'zinc', rng)


def pencil(b, p, digits):
    # Chinagraph with a slight rightward lean and blunted, doubled ends.
    g = b.part('Witness')
    rng = Random(PENCIL_SEED+b.i)
    for k, digit in enumerate(digits):
        strokes={'3':'05163645443423334241301001','7':'064611 1333'} if b.near else {}
        for line in strokes.get(digit, GLYPH[digit]).split():
            pts = []
            for i in range(0, len(line), 2):
                u, v = int(line[i]), int(line[i+1])
                v += rng.uniform(-.3, .3)
                x = (u+(k-.5)*6+.21*v+rng.uniform(-.2, .2))*.00158
                z = (v-3)*.00183+x*.143
                pts.append(p+X*x+Z*z)
            g.line(pts, .00061, 'ink', 6)
    b.count['pencil'] += 1


def markings(b, x, y, z, w, h):
    g = b.part('Witness')
    panel = (b.i, b.panel)
    rng = Random(SEED+b.i*11+b.panel)
    if panel in ((1, 2), (3, 1)):
        angle = rng.uniform(-.046, .058)
        q = Vector((x-w*.28, y-.0001, z-h*.29))
        g.box(q, (.062, .00035, .031), 'adhesive', rot=angle)
        # Edges and a narrow remnant of the old strip.
        for k in range(4):
            rub(g, q+Z*(.012-.007*k)+FRONT*.00025, angle,
                .043-k*.004, .00032, 'grey', rng)
        rub(g, q-Z*.014+X*.016+FRONT*.00024, angle, .023, .001, 'panel', rng)
        b.count['old'] += 1
    if panel in ((2, 0), (3, 0)):
        dx, dz, text = (.162, .007, '17') if b.near else (w*.34, h*.29, '43')
        pencil(b, Vector((x+dx, y, z+dz)), text)
    if panel in ((0, 0), (1, 2), (2, 0), (3, 0)):
        q = Vector((x-w*.31, y-.00010, z+h*.5-.0023))
        rub(g, q, 0, .039, .00088, 'zinc', rng)
        rub(g, q-X*.008+FRONT*.00004, -.035, .014, .00056, 'alloy', rng)
        rub(g, q+X*.026-Z*.00024, .014, .007, .00046, 'alloy', rng)
        b.count['wear'] += 1


# --- Flight extinguisher ---------------------------------------------------

def bottle_label(b, p):
    g = b.part('Silkscreen')
    def point(u, v, h=.0516):
        a = u/.051-.34
        return p+X*(h*sin(a))+FRONT*(h*cos(a))+Z*v
    # Lacquered curved transfer with a narrow buff rule. The lettering runs
    # slightly out of square, as it would on a hand-applied water slide.
    def transfer(h, width, height, mat):
        for i in range(36):
            q = []
            for j in (i, i+1):
                u = width*(j/36-.5)
                t = max(0, abs(u)-width*.5+.009)
                mz = height*.5-.009+(.009**2-t*t)**.5
                q.append((point(u, .162-mz+u*.028, h), point(u, .162+mz+u*.028, h)))
            v = len(g.verts)
            g.verts.extend((q[0][0], q[1][0], q[1][1], q[0][1]))
            g.face(range(v, v+4), mat, True)
    transfer(.05118, .078, .121, 'legend')
    transfer(.05131, .075, .118, 'phosphate')
    for title, h, size in (('TIRER', .207, .008), ('PRESSER', .153, .006), ('CONTROLE', .135, .0042),
                         ('TYPE 3', .298, .0076), ('2 1/2 LB', .284, .0068)):
        stamp(g, title, p, size, 'legend', .028, weight=.116, wrap=lambda u, v: point(u, h+v, .05175))
    # Keep long rules at the radius of the transfer, right around the curve.
    def draw(d, width=.0011):
        pts = []
        for (a, h), (c, k) in zip(d, d[1:]):
            n = 1+int(abs(a-c)/2.5)
            for j in range(n):
                t = j/n
                x, z = a+(c-a)*t, h+(k-h)*t
                pts.append(point(x*.001, (z+.028*x)*.001, .05162))
        x, z = d[-1]
        pts.append(point(x*.001, (z+.028*x)*.001, .05162))
        ink_line(g, pts, width, 'legend')
    # Outline of the lever and pin.
    draw([(-15, 165), (-15, 177), (-12, 180), (-9, 181), (-9, 194), (2, 194), (2, 181), (9, 177), (9, 165)])
    draw([(2, 192), (7, 192), (18, 177), (17, 174), (5, 187), (2, 187)])
    draw([(-14, 189), (5, 189)], .0019)
    draw([(-17, 189), (-23, 189)], .002)
    draw([(-20, 192), (-24, 189), (-20, 186)], .0017)
    # Little maintenance field. The stamp is offset on the printed line.
    draw([(-25, 142), (25, 142)], .00058)
    draw([(-23, 113), (-23, 128), (23, 128), (23, 113), (-23, 113)], .00060)
    stamp(g, '4 73', p, .0072, 'binding', .064, weight=.148,
          wrap=lambda u, v: point(u-.002, .1207+v, .05165))
    # Tiny scratches in the water slide where the band was slid down.
    for u, h, du in ((-36, 134, 1), (-35, 137, 2), (-32, 198, 1), (22, 114, 3),
                     (20, 111, 5), (19, 110, .5), (-28, 218, 3), (-27, 219, 4)):
        ink_line(g, [point(u*.001, h*.001, .05194),
                     point((u+du)*.001, (h-1.6)*.001, .05194)], .00073, 'red')


def bottle_wear(g, p):
    """Small curved witness marks under the bands and at the filler neck."""
    rng = Random(SEED+72)
    def surface(a, z, gap):
        for (h, r), (hh, rr) in zip(BOTTLE_PROFILE, BOTTLE_PROFILE[1:]):
            if h<=z<=hh:
                d = r+(rr-r)*(z-h)/(hh-h)+gap
                return p+(X*sin(a)+FRONT*cos(a))*d+Z*z
    def mark(a, z, da, dz, width, mat, depth):
        for j in range(15):
            t = j/14
            w = width*sin(.07+3*t)*rng.uniform(.29, 1.14)
            m = z+dz*t+.00023*sin(7*t+a)
            v = len(g.verts)
            g.verts.extend([surface(a+da*t, m+k*w, depth) for k in (-1,1)])
            if j: g.face((v-2, v, v+1, v-1), mat)
    # Two old clamp positions show as thin arcs of dulled primer, mainly
    # under the catch. A previous band slipped up the neck during service.
    for j,(a,z,da,dz) in enumerate(((.29,.238,.46,-.002),(.08,.274,.52,.0018),
                                   (-1.24,.274,.39,-.003),(-1.16,.241,.70,-.0007),
                                   (-.29,.089,.51,.0007),(.34,.087,.29,.0026),
                                   (-.45,.046,.34,.0018),(.34,.324,.19,-.004),
                                   (-.061,.339,.4,-.001))):
        mark(a,z,da,dz,.0011,'wire',.00013)
        for k in range(3):
            t=rng.uniform(.08,.77)
            mark(a+da*t,z+dz*t+rng.uniform(-.0012,.0016),da*rng.uniform(.11,.31),
                 dz*.16,rng.uniform(.0005,.0012),('dull','steel','zinc')[k],.00018+k*.000025)
    for a,z,da,dz in ((.18,.316,.101,-.006),(.2,.313,.037,-.004),
                      (.45,.232,-.033,-.017),(-.94,.262,-.026,.014)):
        mark(a,z,da,dz,.0017,'wire',.00013)
        mark(a,z,da*.72,dz*.72,.00086,'dull',.00019)
    for a, z, da, dz in ((-.82, .052, .41, .003), (-.48, .271, .54, -.0008),
                         (-1.03, .240, .48, .001), (-.89, .353, 1.16, .001),
                         (.03, .328, .22, -.0015), (-.51, .314, .18, .003)):
        mark(a, z, da, dz, .00075, 'wire', .00011)
        for i in range(4):
            t = rng.uniform(.04,.84)
            mark(a+t*da, z+t*dz+rng.uniform(-.0016, .0016), da*rng.uniform(.053,.22),
                 dz*.37, rng.uniform(.00016, .00073),
                 ('grey','zinc','steel','wire')[i], .00014+i*.000026)


def inspection_card(b,p):
    """Die-cut 39 by 69 mm inspection slip, one folded corner.
    Secure the brass eye to the neck with a double soft-wire loop.
    Coordinates on the card are relative to the hole, front towards aisle.
    """
    g=b.part('Valve')
    eye=p+X*.0475+FRONT*.0415+Z*.342
    b.pivots['Card']=eye
    b.count['inspection_cards'] += 1
    out=(FRONT*.87+X*.50).normalized()
    right=Z.cross(out)
    neck=p+Z*.389
    for k in (-1,1):
        start=neck+Z*(.001*k)
        a=.562+.08*k
        noose=[start+(X*sin(a+t*tau/32)+FRONT*cos(a+t*tau/32))*.01665 for t in range(33)]
        g.line(noose,.00062,'dull',6)
        tail=eye+out*(.0036*k)
        bend=start+FRONT*.020+X*.023
        wire=arc(noose[0],noose[0]+X*.002+FRONT*.005,bend+Z*.001,bend,6)[:-1]
        wire+=arc(bend,bend-Z*.002+FRONT*.007,tail+Z*.013+right*(k*.003),tail,10)
        wire.append(eye)
        g.line(wire,.00079,'nickel' if k<0 else 'dull',7)
    g.disk(bend+Z*.0013,-Z,.00231,.0058,'brass',10,.0004)

    t=b.part('Card')
    def point(x,z,d=.00038):
        # Slight transverse curl and the dog-ear turn up independently.
        fold=max(0.,-x-z-.067)
        dy=4*x*x+.0007*sin(119*z)+.00024*sin(104*x-41*z)+.9*fold
        dx=x+.33*fold+.00092*sin(z*132)*max(0,-z/.06)
        return eye+right*dx+Z*(z+.33*fold)+out*(dy+d)
    def edge(z):
        return .0195-max(0,z-.0016)*.92-.24*max(0,-z-.058)
    # Build the paper below the reinforcement, then the punched head.
    rows=(-.060,-.058,-.055,-.052,-.049,-.046,-.043,-.040,-.036,-.032,
          -.028,-.024,-.020,-.016,-.012,-.008,-.006)
    rings=[]
    for v in rows:
        rings.append([point(edge(v)*(i/5-1),v,zz) for zz,arr in (
                     (.00022,range(11)),(-.00022,range(10,-1,-1))) for i in arr])
    t.loft(rings,'card',True,False)
    start=len(t.verts)-len(rings)*22
    t.face(range(start+21,start-1,-1),'card')
    rim=[(-.0195,-.006),(0,-.006),(.0195,-.006),(.0195,.0016),
         (.0127,.009),(0,.009),(-.0127,.009),(-.0195,.0016)]
    for j in range(8):
        a=5*pi/4+j*tau/8
        c=a+tau/8
        u,v=rim[j],rim[(j+1)%8]
        def inner(a,d):
            return point(.003*cos(a),.003*sin(a),d)
        i=len(t.verts)
        for d in (.00022,-.00022):
            t.verts.extend([point(*u,d),point(*v,d),inner(c,d),inner(a,d)])
        t.face((i,i+1,i+2,i+3),'card')
        t.face((i+7,i+6,i+5,i+4),'card')
        if j>1: t.face((i+4,i+5,i+1,i),'binding')
    t.lathe(eye,out,[(-.0014,.0021),(-.0013,.0048),(-.0007,.005),
                    (.0009,.005),(.00135,.0045),(.0015,.0026),(.00096,.0021),(-.0014,.0021)],
                    ['dull','dull','dull','brass','brass','wire','wire'],18,True,caps=False)
    # Faded ruled boxes, offset inspector's stamp, penned tick and initials.
    # The month/year copies the maintenance field on the transfer.
    def ruled(points,w=.00052,ink='cord'):
        path=[]
        for (a0,z0),(a1,z1) in zip(points,points[1:]):
            for i in range(7):
                f=i/7.
                path.append(point((a0+(a1-a0)*f)*.001,(z0+(z1-z0)*f)*.001,.00048))
        path.append(point(a1*.001,z1*.001,.00048))
        ink_line(t,path,w,ink)
    stamp(t,'VERIF.',eye,.0046,'ink',weight=.135,wrap=lambda u,v:point(u,v-.010,.00055))
    ruled([(-16,-14),(16,-14)],.00065)
    ruled([(-16,-17),(16,-17),(16,-49),(-16,-49),(-16,-17)])
    for z in (-27,-38):
        ruled([(-16,z),(16,z)])
    ruled([(6,-17),(6,-49)])
    stamp(t,'4 73',eye,.0043,'oxide',angle=-.085,weight=.19,
          wrap=lambda u,v:point(u-.005,v-.022,.0006))
    ruled([(8,-20),(10,-24),(16,-15)],.00107,'ink')
    ruled([(-10,-35),(-6,-30),(-8,-34),(-5,-33),(-3,-34),(2,-31)],.0009,'ink')
    for x in (-.007,.007):
        q=point(x,-.0548,.00038)
        t.disk(q,out,.0016,.00028,'adhesive',10)
        t.disk(q+out*.00024,out,.00085,.00013,'wire',9)


def strap(b, p, tier):
    g = b.part('Spring bands')
    # Enamelled split band with rubber packing and a draw latch. Bend it
    # around the bottle, with a rolled hinge and real overlap at the ends.
    def band(r, w, a0, a1, mat, d=.0015, n=42):
        section = [(-w*.5, r), (w*.5, r), (w*.5, r+d), (-w*.5, r+d)]
        rings = []
        for i in range(n+1):
            a = a0+(a1-a0)*(i/n)
            q = cos(a)*FRONT+sin(a)*X
            rings.append([p+Z*h+q*radius for h, radius in section])
        g.loft(rings, mat, True)
    band(.0506, .026, .025, 6.26, 'rubber', .0014)
    band(.0519, .023, .016, tau-.195, 'panel' if tier else 'fresh', .002)
    band(.0539, .0184, -.42, .12, 'zinc', .0014, 10)
    for s in (-1, 1):
        g.disk(p+X*(s*.017)+FRONT*.052-Z*.011, Z, .0034, .022, 'nickel', 12, .0005)
        for h in (-.009, .005):
            g.disk(p+X*(s*.017)+FRONT*.052+Z*h, Z, .0045, .005, 'zinc', 12, .0004)
    g.box(p+FRONT*.054-X*.002, (.030, .004, .0174), 'phosphate', .001)
    g.box(p+FRONT*.056-X*.003, (.025, .004, .013), 'zinc', .0014)
    g.box(p+FRONT*.059+X*.007, (.021, .002, .010), 'nickel', .0007)
    if tier:
        for j in range(3):
            g.box(p+FRONT*.060+X*(.011+j*.002), (.00087, .001, .008), 'zinc', .00024)
    else:
        # Bent return of the replacement catch. The original has three
        # pressed ribs and the lower one has a spring wire over the hook.
        stop = p+FRONT*.061+X*.006
        g.disk(stop-Z*.0073, Z, .0024, .0146, 'zinc', 16, .0004)
        g.line([stop+X*u+Z*v+FRONT*w for u,v,w in (
            (0, .005, 0), (0, .006, .0018), (.011, .006, .0026),
            (.014, .005, .001), (.014, .004, -.003), (.014, -.004, -.003),
            (.014, -.005, .001), (.011, -.006, .0026), (0, -.006, .0018), (0, -.005, 0))],
            .00112, 'nickel', 8)
    g.disk(p+FRONT*.060+X*.008, FRONT, .002, .001, 'steel', 8)
    if tier:
        for i, (a, w, dh, h) in enumerate(((-.79, .21, .009, .004), (-.825, .021, .007, .002),
                                        (-.633, .102, .007, .002), (-.697, .023, .005, .002))):
            pts = [p+Z*(dh+du)+(FRONT*cos(aa)+X*sin(aa))*.05416 for aa, du in
                ((a, 0), (a+w*.25, -h*.5), (a+w, -h*.9), (a+w*.44, h*.5))]
            v = len(g.verts)
            g.verts.extend(pts)
            g.face(range(v, v+4), 'alloy' if i else 'zinc')
        # The clasp chews away the top coat. Broken flakes continue
        # past the latch on its aisle-facing cheek in the moving frame.
        rng=Random(883)
        for i,(a,w,z,h) in enumerate(((.408,.22,.0076,.0032),(.475,.18,-.006,.0022),
                                      (.621,.045,.009,.0011),(-1.06,.19,-.009,.0017),
                                      (.32,.09,-.009,.0017),(-.55,.066,.001,.0024))):
            for j in range(2):
                for k in range(11):
                    t=k*.1
                    aa=a+w*t*(1 if j==0 else .70)
                    v=len(g.verts)
                    for side in (-1,1):
                        rough=.00051*sin(16*t+i)
                        zz=z+rough+side*h*rng.uniform(.36,1.1)*sin(t*pi)*(.57 if j else 1.)
                        g.verts.append(p+(FRONT*cos(aa)+X*sin(aa))*(.05406+.00013*j)+Z*zz)
                    if k:
                        g.face((v-2,v,v+1,v-1),('alloy' if i in (0,4) else 'zinc') if j else 'phosphate')
        b.count['chip'] += 1
    b.count['straps'] += 1


def pin_and_seal(b, g, pin):
    # Sliding brass pin with a turned shoulder and an eye drilled crosswise.
    g.disk(pin+Y*.018, FRONT, .002, .039, 'brass', 16)
    g.disk(pin+FRONT*.0135, FRONT, .0032, .0027, 'steel', 14, .00045)
    pivot = pin+FRONT*.0238
    g.lathe(pivot, X, [(-.0016, .00165), (-.0016, .0032), (-.0012, .00355),
                       (.0012, .00355), (.0016, .0032), (.0016, .00165), (-.0016, .00165)],
            'brass', 20, caps=False)
    b.pivots['Pin'] = pivot
    ring = b.part('Pin')
    r = .0107
    eye = pivot-Z*r
    side = (X+Y*.22).normalized()
    # The split end doubles back beside the first turn.
    ring.line([eye+r*(Z*cos(j*.15708)+side*sin(j*.15708))+FRONT*max(0, j-18)*.000101
               for j in range(-5, 48)], .00104, 'nickel', 8)
    seal = eye+X*.0014+FRONT*.008-Z*.033
    for s in (-1,1):
        wire = arc(eye-Z*(r+.00036)+FRONT*(.00015+s*.00093), eye-Z*.019+X*(.006*s)+FRONT*.001,
                   seal+Z*.012+X*(s*.004)+FRONT*.003, seal+X*(s*.0015), 12)
        ring.line(wire, .00049, 'zinc', 6)
    ring.disk(eye-Z*.014+FRONT*.00045, -Z, .0024, .0023, 'brass', 11, .0003)
    n = (FRONT-X*.41+Z*.16).normalized()
    ring.lathe(seal-n*.002, n, [(0, .0044), (.0006, .0052), (.003, .0052),
               (.0043, .0047), (.0044, .0039), (.0038, .0034)], 'zinc', 22)
    ring.disk(seal+n*.00174, n, .00327, .0002, 'phosphate', 18)
    u,v,_ = basis(n)
    ring.line([seal+n*.002+u*x+v*y for x,y in [(-.0012,.0016),(.0014,.0011),(-.0009,-.0021)]],
              .00048, 'zinc', 6)


def valve(b, p):
    g = b.part('Valve')
    g.lathe(p, Z, [(0, .0195), (.006, .0195), (.008, .017), (.010, .017),
                  (.011, .0185), (.017, .0185), (.019, .016), (.075, .016),
                  (.078, .0145), (.079, .011)], 'nickel', 36)
    # Spanner flats, fibre gasket, two narrow grooves below the gland.
    g.disk(p+Z*.007, Z, .0212, .0069, 'zinc', 8, .0006)
    g.lathe(p, Z, [(.0139, .0191), (.0158, .0191), (.016, .0186),
                   (.0172, .0186), (.0189, .0167), (.0217, .0168), (.0222, .0163),
                   (.0228, .0163), (.0235, .01675), (.0247, .01675), (.0253, .016)],
            ['phosphate','steel','nickel','nickel','zinc','steel','steel','nickel','zinc','nickel'], 36)
    g.disk(p+Z*.064, Z, .0167, .0023, 'steel', 32, .00065)
    g.disk(p+Z*.066, Z, .01695, .0024, 'zinc', 32, .00065)
    g.disk(p+Z*.078, Z, .0115, .004, 'steel', 24, .0007)
    q = p+Z*.041
    axis = (-X+.18*FRONT+Z*.11).normalized()
    g.disk(q+axis*.011, axis, .0124, .006, 'zinc', 26, .0005)
    g.disk(q+axis*.0167, axis, .0108, .002, 'phosphate', 24)
    g.disk(q+axis*.018, axis, .011, .006, 'brass', 6, .00055)
    g.lathe(q, axis, [(.023, .0085), (.026, .0098), (.027, .0102), (.032, .0102),
                    (.033, .0094), (.046, .0108), (.047, .0115), (.050, .0115), (.052, .010),
                    (.052, .007), (.044, .006)],
            ['zinc','zinc','nickel','steel','zinc','zinc','nickel','zinc','zinc','phosphate'], 28)
    g.disk(q+axis*.044, axis, .0068, .001, 'dark', 16)
    # Pressed channel seen edge-on beside the split pin. Hold the full
    # depth at the hinge and curl the folded edges back at the thumb end.
    for d in (-.005, .005):
        g.box(p+X*.018+Y*d+Z*.071, (.022, .0028, .016), 'steel', .001, rot=-.27)
    # Outside and return edges in the elevation, then half width, in mm.
    profile = ((11,81, 12,65, 8), (18,82, 18,63, 9), (24,81, 22,62, 9.6),
               (29,79, 25,60, 9.8), (33,75, 27,56, 10), (36,69, 29,52, 10),
               (40,59, 31,47, 9.8), (44,48, 33,41, 10.3), (48,36, 36,33, 11),
               (52,26, 40,24, 11.5), (56,18, 44,17, 12), (60,12, 48,11, 12),
               (64,9, 52,6, 11), (65,8, 55,4, 9.5), (65,7, 58,3, 8))
    sections, spine, hems = [], [], []
    for j,(x,z,x1,z1,w) in enumerate(profile):
        outer=p+(X*x+Z*z)*.001
        inner=p+(X*x1+Z*z1)*.001
        n=(outer-inner).normalized()
        depth=(outer-inner).length*1000
        # Inside, rolled rim, return under the press, rounded outer face.
        section = ((-depth,-w+.4),(-depth,-w+1.3),(-depth+.45,-w+1.8),
                   (-2.4,-w+1.8),(-1.65,-w+2.7),(-1.65,w-2.7),(-2.4,w-1.8),
                   (-depth+.45,w-1.8),(-depth,w-1.3),(-depth,w-.4),
                   (-depth+.6,w),(-1.9,w),(-.48,w-.65),(0,w-1.85),
                   (0,-w+1.85),(-.48,-w+.65),(-1.9,-w),(-depth+.6,-w))
        # Shallow pressed rib in the aisle-side flange. It is drawn
        # out of the sheet and dies away before the turn at the tip.
        lift = (0,0,0,.1,.45,.83,1,1,1,.88,.64,.18,0,0,0)[j]
        rib = tuple((-depth*.48+du, -w-amount*lift) for du,amount in
                    ((1.68,0.),(1.17,.43),(.66,.81),(-.66,.81),(-1.17,.43),(-1.68,0.)))
        section = section[:-1]+rib+section[-1:]
        sections.append([outer+(n*u+Y*v)*.001 for u,v in section])
        spine.append(outer)
        hems.append(inner+FRONT*(w-.72)*.001+n*.00085)
    g.loft(sections,'ivory',True)
    g.line(spine[2:13], .00143, 'panel', 10)
    g.line(hems[6:11],.00096,'dull',8)
    g.line([sections[k][-3]+FRONT*.00019 for k in range(8,11)],.00053,'zinc',6)
    g.line([sections[k][16]+FRONT*.00006 for k in (3,4,5)],.00051,'dull',6)
    g.line(hems[12:],.00104,'nickel',8)
    g.disk(p+X*.060+Z*.0075+Y*.010, FRONT, .0032, .021, 'dull', 16, .0007)
    pivot=p+X*.020+Z*.072
    g.disk(pivot+Y*.0118,FRONT,.0049,.0236,'zinc',18,.00055)
    g.disk(pivot+FRONT*.0115,FRONT,.0039,.0022,'nickel',16,.00075)
    g.disk(pivot+FRONT*.0135,FRONT,.00195,.00042,'phosphate',12)
    # A short brush mark across the pivot washer onto the enamel.
    g.line([pivot+X*x+Z*z+FRONT*y for x,y,z in (
        (-.001,.0139,.0028),(-.0014,.0133,.004),(-.0018,.0117,.0049),
        (-.0021,.0093,.0051),(-.0026,.0093,.0081))],.00073,'oxide',7)
    pin_and_seal(b, g, p+Z*.056+X*.007)
    b.count['valve'] += 1


def extinguisher(b):
    g = b.part('Bottle')
    p = Vector((.114, .073, .022))
    # Return flange ties to the foremost uprights and carries the clamp ears.
    g.box((.113, .165, (b.hi+b.lo)/2), (.191, .020, b.hi-b.lo), 'grey', .004)
    for x in (.044, .188):
        g.box((x, .123, (b.hi+b.lo)/2), (.016, .073, b.hi-b.lo), 'grey', .002)
    g.box(p+Y*.073+Z*.209, (.130, .021, .417), 'panel', .004)
    for s in (-1, 1):
        g.box(p+X*(s*.062)+Y*.063+Z*.209, (.007, .013, .416), 'fresh', .0015)
        for h in (.029, .392):
            g.disk(p+X*(s*.048)+Y*.064+Z*h, FRONT, .006, .004, 'zinc', 6, .0006)
    g.box(p+Z*.003+Y*.036, (.092, .070, .009), 'grey', .002)
    b.mats['bottle']=clamped_finish(b.mats['red'])
    g.lathe(p, Z, BOTTLE_PROFILE, 'bottle', 72)
    bottle_wear(g, p)
    b.count['bottle'] += 1
    bottle_label(b, p)
    for j, h in enumerate((.070, .256)):
        g.box(p+Z*h+Y*.052, (.115, .027, .031), 'phosphate', .002)
        for s in (-1, 1):
            g.box(p+X*(s*.048)+Z*h+Y*.034, (.016, .040, .021), 'zinc', .002)
        strap(b, p+Z*h, j)
    valve(b, p+Z*.36)
    inspection_card(b,p)


def build():
    """Build all five bays in base.BAYS order, preserving the shot setup."""
    root = bpy.data.collections.new('RACKS')
    bpy.context.scene.collection.children.link(root)
    mats = finishes()
    tally = Counter()
    for i in range(len(base.BAYS)):
        b = Bay(i, root, mats, tally)
        if b.near: iap(b)
        else: ordinary(b)
        b.flush()
    assert tally==COUNT, (tally-Counter(COUNT), Counter(COUNT)-tally)
