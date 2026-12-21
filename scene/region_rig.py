"""North Spur 17 | broadcast hardware, outboard from the four lattice chords.
Metres. Reflector coordinates use -Y for boresight, X/Z in the aperture.
Each Batch is a single final mesh. All transforms and flex are baked as keys.
"""
import random
from collections import Counter
from math import pi, sin, cos, atan2, asin, radians, sqrt, exp, tau
import bpy
from mathutils import Vector as V, Matrix, Quaternion

import base
import craft

# Survey and repeat counts. World mount coordinates refer to base.MAST.
# Every angle in these tables is in degrees except STAY_ROLL (radians).
# Index convention for pairs is tracking reflector first, fixed reflector second.
SEED = 17149
ICE_SEED = SEED+51
STAIN_SEED = SEED+17
LAMP_WATTS = 3.
LAMP_RADIUS = .11
LENS_STRENGTH = 14.5
VALLEY_STRENGTH = 1.15
EAST_STAYS = 3
EAST_RIBS = 8
RIM_CLIPS = (24, 14)
LENS_GUARDS = 5
DISH_STEPS = (15, 9)

RIBS = 14
SECTORS = 8
STAYS = 4
STAY_ROLL = (.315, 1.322)
FRESNEL = 10
TAG_STEPS = 18
TAG_L = .278
YAGI_ELEMENTS = (12, 10)
# Panel centre, azimuth from south, width, height, anchor, case finish
PANELS = [
    ((4.76, 2.73, 9.858), -49, .31, 1.43, 0, 'old'),
    ((5.24, 2.11, 9.57),  14, .27, 1.23, 0, 'pale'),
    ((6.45, 2.27, 9.81),  53, .36, 1.71, 1, 'fibreglass'),
    ((7.02, 3.18, 9.98), 115, .28, 1.28, 2, 'old'),
    ((5.60, 1.96, 6.89), -16, .267, 1.25, 1, 'fibreglass')]
DOWNTILT = (2.6, 5.9, 2.8, .65, 4.25)
MOUNT_Z = ((9.24, 10.17), (8.98, 9.94), (8.99, 10.13), (9.70, 10.16), (6.51, 7.28))
# boom roots, unit direction (normalised during build), length, mast corner
YAGIS = [((6.29, 2.34, 8.12), (1, -.28, .087), 1.64, 1),
       ((4.84, 2.43, 5.78), (-1, -.22, .03), 1.41, 0)]
# whip foot, rod length and corresponding chord
WHIPS = [((4.27, 3.14, 9.88), 1.19, 3), ((7.46, 3.84, 9.97), 1.27, 2),
       ((7.68, 2.75, 6.07), 1.21, 1)]
RADOME = (6.98, 2.19, 6.86)
EAST_NORMAL = (.75, -.70, .09)
C = V((0, 0, 0))
X = V((1, 0, 0))
Y = V((0, 1, 0))
Z = V((0, 0, 1))
F = -Y
AXES = (X, Y, Z)
# Counts of subparts in the assembled meshes, for inventory reconciliation.
STATS = Counter()
SIDE = ('West', 'East')
PATCH_COLORS = ('seal', 'petrol', 'seal', 'iron', 'seal', 'seal', 'seal', 'brick', 'oxide', 'seal',
              'seal', 'cable', 'seal', 'petrol', 'seal', 'seal', 'seal', 'brick', 'seal', 'seal')
BENT_FINS = ((1, 2, 7), (4, 5, 9))
FINIAL_H = (.79, .655)



# ------ Math and keyframes

def cubic(p, a, b, q, steps=14):
    return [p*((1-t)**3)+a*(3*t*(1-t)**2)+b*(3*t*t*(1-t))+q*(t**3)
            for t in [i/steps for i in range(steps+1)]]

def gust(frame, phase=0):
    return sum(f*exp(-((frame-k-phase)/6.4)**2) for f, k in zip((.85, 1, .76), base.GUSTS))

def flex(o, deform, values, name='Blown'):
    """One relative shape, coefficients stored in the mesh animation."""
    # Each mode is relative to the same unloaded rod. Inheriting the
    # last keyed pose here would also bend the rod when it twists.
    if o.data.shape_keys is None:
        o.shape_key_add(name='RIG_Rest', from_mix=False)
    basis = o.data.shape_keys.reference_key
    sk = o.shape_key_add(name='RIG_'+name, from_mix=False)
    o.data.shape_keys.name = 'RIG_'+o.name[4:]+'_flex'
    sk.slider_min = -1.5
    sk.slider_max = 1.5
    for src, dst in zip(basis.data, sk.data): dst.co = deform(src.co)
    animate(sk, 'value', values)
    return sk

def chord(i, z):
    return V(base.mast_chord(i, z))

def polar(a):
    return X*cos(a)+Z*sin(a)

def axes(n):
    n = V(n).normalized()
    x = (Z if abs(n.z)<.94 else X).cross(n).normalized()
    return x, n.cross(x), n

def turn(a):
    return Matrix.Rotation(radians(a), 3, 'Z')

def obj(name, data=None, loc=C, parent=None):
    o = bpy.data.objects.new('RIG_'+name, data)
    coll.objects.link(o)
    o.location = loc
    if parent: o.parent = parent
    if data is None: o.empty_display_size = .09
    return o

def animate(block, prop, keys, gain=1):
    for t, k in keys:
        setattr(block, prop, k*gain)
        block.keyframe_insert(data_path=prop, frame=t)


# ------ Surface finishes

def weather(key, m):
    """Runoff follows the cases' local vertical, so it stays baked into the
    enamel during a slew. The metal clip rows have a stronger vertex mask."""
    paint = key in ('pale', 'old', 'fibreglass', 'china', 'ceramic', 'porcelain', 'canvas', 'honey', 'slate')
    metal = key in ('steel', 'iron', 'galv', 'aluminium', 'bright', 'frame')
    ice = key in ('powder', 'rime', 'ice', 'glaze', 'windpack')
    if not (paint or metal or ice): return
    nt = m.node_tree
    p = craft.principled(m)

    def node(kind):
        return nt.nodes.new('ShaderNode'+kind)

    def link(src, dest):
        if isinstance(src, (float, int, tuple)):
            dest.default_value = src
        else: nt.links.new(src, dest)

    def op(kind, x, y):
        a = node('Math')
        a.operation = kind
        link(x, a.inputs[0])
        link(y, a.inputs[1])
        return a.outputs[0]

    def maprange(x, low, high, a, b):
        n = node('MapRange')
        for i, k in enumerate((x, low, high, a, b)):link(k, n.inputs[i])
        return n.outputs[0]

    def mix(a, b, f):
        n = node('MixRGB')
        for i, x in enumerate((f, a, b)):link(x, n.inputs[i])
        return n.outputs[0]
    co = node('TexCoord').outputs['Object']

    def noise(stretch, detail):
        vec = node('VectorMath')
        vec.operation = 'MULTIPLY'
        link(co, vec.inputs[0])
        link(stretch, vec.inputs[1])
        n = node('TexNoise')
        link(vec.outputs[0], n.inputs['Vector'])
        link(1., n.inputs['Scale'])
        link(detail, n.inputs['Detail'])
        link(.62, n.inputs['Roughness'])
        return n.outputs['Fac']
    bcol = p.inputs['Base Color']
    base_rgb = bcol.links[0].from_socket
    rough = p.inputs['Roughness']
    initial = rough.links[0].from_socket
    if paint:
        vertical = noise((27, 18, 2.45), 4)
        fleck = noise((8.5, 10, 9), 4.2)
        attr = node('Attribute')
        attr.attribute_name = 'RIG_seep'
        mask = op('ADD', op('MULTIPLY', vertical, .71), op('MULTIPLY', fleck, .29))
        flow = op('ADD', mask, op('MULTIPLY', attr.outputs['Fac'], .205))
        haze = maprange(flow, .51, .676, 0., .46 if key != 'canvas' else .55)
        rust = maprange(flow, .682, .758, 0., .68)
        weathered = mix(base_rgb, (.148, .143, .118, 1.), haze)
        link(mix(weathered, (.341, .109, .031, 1.), rust), bcol)
        link(op('ADD', initial, maprange(flow, .41, .71, -.064, .154)), rough)
        src = fleck
        dist = .0024
        strength = .33
    if metal:
        src = noise((30, 26, 19), 3.5)
        patina = maprange(src, .568, .729, 0, .32 if key != 'iron' else .72)
        link(mix(base_rgb, (.126, .056, .022, 1), patina), bcol)
        link(op('ADD', initial, maprange(src, .4, .68, -.09, .13)), rough)
        dist = .0017
        strength = .34
    if ice:
        src = noise((61, 52, 57), 3.6)
        mask = maprange(src, .35, .635, .47, 0.)
        link(mix(base_rgb, (.241, .322, .379, 1), mask), bcol)
        link(op('ADD', initial, maprange(src, .43, .661, -.16, .12)), rough)
        dist = .006
        strength = .58
        if key in ('glaze','windpack'):
            scoured=noise((12.6,8.2,6.1),4.8)
            damp=maprange(scoured,.49,.649,0.,.83)
            frost = bcol.links[0].from_socket
            link(mix(frost,(.214,.284,.328,1),damp),bcol)
            link(maprange(scoured,.42,.631,.73,.245),rough)
            src=op('ADD',op('MULTIPLY',src,.37),op('MULTIPLY',scoured,.63))
            dist=.013
            strength=.67
        if key in ('ice','glaze'):
            p.inputs['IOR'].default_value = base.ICE_IOR
            p.inputs['Coat Weight'].default_value = .63
            p.inputs['Coat Roughness'].default_value = .15
            p.inputs['Coat IOR'].default_value = base.ICE_IOR
    bump = node('Bump')
    link(src, bump.inputs['Height'])
    link(dist, bump.inputs['Distance'])
    link(strength, bump.inputs['Strength'])
    link(bump.outputs[0], p.inputs['Normal'])


def palette():
    # Colour samples are linear.

    def paint(key, rgb, metal=0, rough=.48, var=.22):
        m = bpy.data.materials.new('RIG_'+key)
        mats[key] = m
        p = craft.principled(m)
        p.inputs['Base Color'].default_value = (*rgb, 1)
        p.inputs['Metallic'].default_value = metal
        p.inputs['Roughness'].default_value = rough
        m.diffuse_color = (*rgb, 1)
        if var: craft.vary(m, hue=.013, value=var, rough=.24, scale=6., seed=len(mats))
        weather(key, m)
        return m
    paint('galv', (.33, .372, .39), .63, .42)
    paint('steel', (.16, .183, .18), .67, .42)
    paint('aluminium', (.46, .482, .5), .4, .58, .18)
    paint('bright', (.58, .61, .62), .82, .27)
    paint('frame', (.076, .099, .12), .54, .44)
    paint('iron', (.168, .186, .125), .51, .57)
    paint('seal', (.028, .033, .039), 0, .52, .08)
    paint('cable', (.04, .043, .049), .18, .35, .08)
    paint('brass', (.51, .316, .123), .72, .37)
    paint('oxide', (.39, .112, .04), .22, .78, .35)
    paint('hazard', (.708, .416, .049), .045, .47, .27)
    paint('strap', (.674, .229, .039), 0, .574, .39)
    paint('tape', (.65, .155, .039), 0, .44)
    paint('old', (.44, .41, .31), .06, .58, .32)
    paint('tanwash', (.298, .225, .151), .13, .59, .46)
    paint('rustwash', (.258, .133, .064), .15, .64, .42)
    paint('graphite', (.054, .066, .058), .35, .45, .15)
    paint('pale', (.69, .66, .53), .08, .54)
    paint('fibreglass', (.53, .575, .59), 0, .37)
    paint('china', (.584, .544, .429), .12, .49, .24)
    paint('ceramic', (.492, .466, .402), .14, .52, .28)
    paint('porcelain', (.418, .495, .53), .13, .48, .36)
    paint('canvas', (.645,.586,.404), .04, .524, .31)
    paint('powder', base.SNOW_RGB, 0, .81, .14)
    paint('rime', base.CRUST_RGB, 0, .64, .23)
    paint('windcrust', (.75, .807, .85), 0, .47, .23)
    paint('ice', (.39, .51, .59), .12, .20, .27)
    paint('honey', (.678,.492,.233), .04,.57,.33)
    paint('slate', (.254,.32,.333), .17,.62,.26)
    paint('ink', (.043,.068,.084), .12,.54,.31)
    paint('mustard', (.391,.226,.094), .02,.68,.34)
    paint('primer', (.63,.155,.029), .01,.65,.29)
    paint('brick', (.474,.041,.019), 0,.61,.28)
    paint('petrol', (.056,.215,.208), .0,.51,.22)
    paint('windpack',(.72,.764,.783),0,.609,.25)
    paint('glaze',(.43,.525,.588),.02,.38,.24)
    for name, v in [('EMIT_lens', LENS_STRENGTH), ('EMIT_lensValley', VALLEY_STRENGTH)]:
        m = paint(name, (.42, .009, .005), .12, .23, 0)
        m.cycles.emission_sampling = 'NONE'
        p = craft.principled(m)
        # Ruby shoulder and a hot central arc. A steeper view through the
        # moulded lens travels through more coloured material.
        nt = m.node_tree
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        dot = nt.nodes.new('ShaderNodeVectorMath')
        dot.operation = 'DOT_PRODUCT'
        nt.links.new(geo.outputs['Normal'], dot.inputs[0])
        nt.links.new(geo.outputs['Incoming'], dot.inputs[1])
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = .27
        ramp.color_ramp.elements[0].color = (.147, .0005, .0002, 1)
        ramp.color_ramp.elements[1].position = .97
        ramp.color_ramp.elements[1].color = (1, .004, .0015, 1)
        nt.links.new(dot.outputs['Value'], ramp.inputs[0])
        nt.links.new(ramp.outputs['Color'], p.inputs['Emission Color'])
        animate(p.inputs['Emission Strength'], 'default_value', base.BEACON_KEYS, v)


# ------ Geometry batching and fasteners

class Batch:
    """Collect unrelated small parts of one rigid assembly, with multi-material strips."""

    def __init__(self, name):
        self.name = name
        self.v = []
        self.f = []
        self.ids = []
        self.sm = []
        self.slots = {}
        self.seep = {}

    def face(self, ids, m, s=False):
        self.f.append(tuple(ids))
        self.sm.append(s)
        self.ids.append(self.slots.setdefault(m, len(self.slots)))

    def mesh(self, loc=C, parent=None):
        """Flush one assembly, preserving its local axes for the shaders."""
        me = bpy.data.meshes.new('RIG_'+self.name)
        me.from_pydata(self.v, [], self.f)
        for m in self.slots: me.materials.append(mats[m])
        me.polygons.foreach_set('material_index', self.ids)
        me.polygons.foreach_set('use_smooth', self.sm)
        if self.seep:
            seep = me.attributes.new('RIG_seep', 'FLOAT', 'POINT')
            seep.data.foreach_set('value', [self.seep.get(i, 0.) for i in range(len(self.v))])
        me.update()
        return obj(self.name, me, loc, parent)

    def join(self, u, v, m, s=False, wrap=True):
        n = len(u)
        for i in range(n if wrap else n-1):
            j = (i+1)%n
            self.face((u[i], u[j], v[j], v[i]), m, s)

    def verts(self, pts):
        i = len(self.v)
        self.v.extend(tuple(p) for p in pts)
        return range(i, len(self.v))

    def box(self, c, size, m, ax=AXES, b=0):
        x, y, z = ax
        w, h, l = (s/2 for s in size)
        b = min(b, .75*min(w, h, l))
        last = None
        for t, k in ([(-l, b), (-l+b, 0), (l-b, 0), (l, b)] if b else [(-l, 0), (l, 0)]):
            a = w-k
            d = h-k
            r = max(b*.2, b-k)
            xy = [(-a+r, -d), (a-r, -d), (a, -d+r), (a, d-r), (a-r, d), (-a+r, d), (-a, d-r), (-a, -d+r)] if b else [(-a, -d), (a, -d), (a, d), (-a, d)]
            now = self.verts(c+x*i+y*j+z*t for i, j in xy)
            if last is None: self.face(reversed(now), m)
            else: self.join(last, now, m)
            last = now
        self.face(last, m)

    def beam(self, p, q, w, m, h=None, b=0):
        self.box((p+q)*.5, (w, h or w, (q-p).length), m, axes(q-p), b)

    def lathe(self, p, d, profile, m, n=16, s=True, cap=True):
        x, y, z = axes(d)
        ring = [x*cos(i*tau/n)+y*sin(i*tau/n) for i in range(n)]
        last = None
        for i, a in enumerate(profile):
            t, r = a[:2]
            mat = a[2] if len(a)>2 else m
            if not cap and i == len(profile)-1 and a[:2] == profile[0][:2]:
                now = start
            else: now = self.verts(p+z*t+v*r for v in ring)
            if not i: start = now
            if last is not None: self.join(last, now, mat, s)
            elif cap: self.face(reversed(now), mat)
            last = now
        if cap: self.face(last, mat)

    def rod(self, p, q, r, m, n=10, r2=None):
        self.lathe(p, q-p, [(0, r), ((q-p).length, r2 or r)], m, n, n>6)

    def tube(self, pts, r, m, n=7, loop=False):
        last = None
        for i, p in enumerate(pts):
            t = pts[(i+1)%len(pts) if loop else min(i+1, len(pts)-1)]-pts[i-1 if loop else max(i-1, 0)]
            z = t.normalized()
            x = axes(t)[0] if i == 0 else (x-z*x.dot(z)).normalized()
            y = z.cross(x)
            rad = r[i] if isinstance(r, (tuple, list)) else r
            now = self.verts(p+(x*cos(j*tau/n)+y*sin(j*tau/n))*rad for j in range(n))
            if last is None:
                start = now
                if not loop: self.face(reversed(now), m)
            else: self.join(last, now, m, True)
            last = now
        if loop: self.join(last, start, m, True)
        else: self.face(last, m)

    def bolt(self, p, d, r=.019):
        STATS['bolt ends'] += 1
        d = d.normalized()
        self.rod(p-d*.003, p+d*.005, r*1.34, 'steel', 9)
        self.rod(p+d*.004, p+d*r, r, 'bright', 6)

    def lug(self, i, z):
        STATS['clamps and collars'] += 1
        n = STATS['clamps and collars']
        p = chord(i, z)
        plate = ('galv', 'steel', 'iron', 'galv', 'steel', 'aluminium')[n%6]
        self.box(p, (.164, .166, .139), 'iron', b = .007)
        self.box(p+F*.088, (.198, .023, .101), plate, b = .005)
        self.box(p+Y*.085, (.186, .022, .119), 'steel', b = .005)
        for t in [-1, 1]:
            self.box(p+Z*t*.054, (.191, .187, .024), 'galv', b = .003)
            q = p+X*t*.067
            # Stud, compression washer, nuts on both faces of the split collar.
            self.rod(q-Y*.132, q+Y*.121, .011, 'steel', 7)
            self.bolt(q+F*.099, F, .02)
            self.rod(q+Y*.093, q+Y*.11, .019, 'brass' if n in (2, 7, 19) else 'bright', 6)
            if n%3 == 0 or n == 2:
                self.rod(q+F*.118, q+F*.127, .016, 'oxide', 6)
        # Offset compression tabs. Select a few exposed corners for extra loss of zinc.
        side = X if i in (1, 2) else -X
        self.box(p+side*.079+Z*.017, (.026, .163, .047), plate, b = .003)
        if n in (2, 5, 11, 17, 22):
            self.box(p+F*.093+side*.024-Z*.034, (.063, .018, .028), 'oxide', b = .004)
        return p

    def arm(self, i, end, w=.068, dz=0):
        STATS['outboard mounting arms'] += 1
        p = self.lug(i, end.z+dz)
        self.beam(p, end, w, 'galv', w*1.12, .004)
        if (p-end).length>.31:
            x, y, axis = axes(end-p)
            a = p+axis*.115
            self.box(a, (w*1.37, w*1.38, .034), 'steel', (x, y, axis), .005)
            self.bolt(a-x*w*.674, -x, .013)
            self.bolt(a+x*w*.674, x, .013)
            if w>.061:
                # Short folded foot stiffener.
                lead = p+axis*.072-y*w*.53
                tail = p+axis*min(.207, (p-end).length*.5)-y*w*.53
                u = self.verts(v+x*w*.196 for v in (lead, tail, lead-y*w*.41))
                v = self.verts(v-x*w*.196 for v in (lead, tail, lead-y*w*.41))
                self.join(v, u, 'steel')
                self.face(u, 'galv')
                self.face(reversed(v), 'galv')
        return p

    def cable_gland(self, p, d, boot, r, j):
        """Two die-cast parts, a nut, then the neck of the strain relief."""
        self.lathe(p, d, [(-.014, .031), (.005, .035), (.019, .035, 'galv'), (.027, .028, 'brass'),
                         (.038, .028), (.045, .031), (.063, .028), (.081, .021),
                         (.093, r*1.27)], boot, 10)
        self.rod(p+d*.013, p+d*.031, .034, 'brass' if j%4 else 'steel', 6)
        for t in (.063, .073):
            self.rod(p+d*t, p+d*(t+.005), .029-(t-.063)*.23, 'seal', 9)
        if boot!='seal':
            self.rod(p+d*.032,p+d*.064,.032, 'brick' if j%2 else 'petrol', 9)
            self.rod(p+d*.048,p+d*.058,.034, 'pale' if j%2 else 'hazard', 9)
        if j%7 in (1, 4):
            # Heatshrink identification ring on only one end.
            self.rod(p+d*.046, p+d*.059, .032, 'old' if j%2 else 'oxide', 9)
            STATS['heatshrink markers'] += 1

    def patch(self, p, q, sag=.3, m='cable', r=.013, shift=C):
        j = STATS['short feeder jumpers']
        STATS['short feeder jumpers'] += 1
        if sag >= .39:STATS['drooping patch leads'] += 1
        dx = q-p
        off = shift+V((.043*sin(p.x*9+p.z*6), -.067+.022*sin(q.z*11.3+p.x), 0))
        pts = cubic(p, p+dx*.09+off-Z*sag*1.64, q-dx*.06+off*.47-Z*sag*.96, q, 16)
        self.tube(pts, r, m, 8)
        for end, (a, b) in enumerate(((p, pts[1]), (q, pts[-2]))):
            k = (b-a).normalized()
            boot = PATCH_COLORS[(j+end*9)%len(PATCH_COLORS)]
            if boot != 'seal':STATS['mismatched rubber boots'] += 1
            STATS['connector boots'] += 1
            self.cable_gland(a, k, boot, r, j*2+end)
        return pts


# ------ Windward accretions and corrosion

def rime_teeth(a, rows, sides, w, h, mat):
    """Build hard spines where glaze meets the wind. Start from the actual
    deformed surface vertices, keeping the accretions buried at their roots."""
    if h<.022 or w<.022 or len(rows)<8: return
    rng2 = ice_rng
    west = a.name.endswith('West')
    east = a.name.endswith('East')
    wind = V((-.72, -.68, .18)) if west else V((-.71, .67, .18)) if east else -V(base.WIND)
    wind.normalize()
    if 'Stand' in a.name or 'Copper' in a.name or 'Whip_' in a.name: return
    if mat == 'powder' and rng2.random()>.63: return
    groups = 1+int(len(rows)>14)+int(len(rows)>21)
    for run in range(groups):
        place = rng2.randint(2, len(rows)-3)
        for k in range(rng2.randint(3, 6)):
            row = rows[min(len(rows)-2, max(1, place+rng2.randint(-2, 2)))]
            verts = [V(a.v[idx]) for idx in row]
            center = sum(verts, V((0, 0, 0)))/sides
            d = wind+Z*rng2.uniform(-.43, .48)+Y*rng2.uniform(-.35, .51)
            d.normalize()
            peak = max(verts, key=lambda v: (v-center).normalized().dot(d))
            root = peak*.69+center*.31
            n = (peak-center).normalized()
            axis = (.62*d+.41*n).normalized()
            x, y, z = axes(axis)
            size = min(.038, max(.015, min(w, h)*.72))
            width = size*rng2.uniform(.37, .8)
            length = (peak-root).length+size*rng2.uniform(.71, 1.77)
            x = x*width
            y = y*width*rng2.uniform(.52, .83)
            e = x*rng2.uniform(-.48, .48)+y*rng2.uniform(-.21, .21)
            for j, (t, scale) in enumerate(((0, .77), (.42, 1), (.84, .49), (1., .09))):
                pos = root+axis*(length*t)+e*t*t
                ring = a.verts(pos+(x*cos(i*tau/5)+y*sin(i*tau/5))*
                             rng2.uniform(.68, 1.17)*scale for i in range(5))
                if j: a.join(prev, ring, 'rime' if j == 1 else ('powder' if k%3 else 'windcrust'), True)
                else: a.face(reversed(ring), 'rime')
                prev = ring
            a.face(ring, 'windcrust')
            STATS['windward ice spines'] += 1

def feathers(a, roots, wind, length, spread, dice):
    """Lens-shaped hard rime grown into the airflow. Blend crystal fans
    into the older snow with their rough grey heels buried at the joint."""
    for j, root in enumerate(roots):
        w = (wind+V((dice.uniform(-.09,.08),dice.uniform(-.13,.14),
                    dice.uniform(-spread,spread)))).normalized()
        x,y,w = axes(w)
        r = length*dice.uniform(.084,.16)
        l = length*dice.uniform(.49,1.13)
        twist = dice.uniform(-.6,.57)
        v = x*r*cos(twist)+y*r*sin(twist)
        u = w.cross(v)*dice.uniform(.48,.95)
        for n,(t,k) in enumerate(((-.091,.69),(.31,1),(.82,.55),(1,.041))):
            p = root+w*(t*l)+Z*t*t*l*dice.uniform(-.08,.11)
            row = a.verts(p+i*k for i in (v,u,-v,-u))
            if n: a.join(prev,row,'rime' if n==1 else ('windcrust' if j%3 else 'powder'),True)
            else: a.face(reversed(row),'rime')
            prev=row
        a.face(row,'windcrust')
        STATS['rime blades'] += 1


def loaded_skin(a, R, surface, normal, polar_fn, which, lo, hi):
    """One lopsided snow fan on windward fabric / enamel. The scalloped
    inner edge has melt channels below it and a partly detached icy crust."""
    dice = random.Random(17036+which)
    depth = (.043,.031,.021)[which]
    reach = (.63,.54,.41)[which]
    steps = (77,51,47)[which]
    crumbs=[]
    # Taper off towards the top and bottom of the upwind quadrant.
    for i in range(steps+1):
        t = i/steps
        phi = lo+(hi-lo)*t
        e = polar_fn(phi)
        teeth = (1+.23*sin(23*t+.35*which)+.098*cos(61*t)+dice.uniform(-.109,.115))
        scale = .05+.95*sin(pi*t)**.58
        run = min(.76,reach*scale*teeth)
        width = depth*scale*(.88+.26*sin(18*t)+dice.uniform(-.16,.17))
        outline=[]
        for j,(dr,h) in enumerate(((.0,-.28),(.0,.59),(.115,.97),(.19,.94),(.24,.82),(.387,.93),
                                      (.525,.91),(.601,.81),(.748,.70),(.82,.60),(.96,.43),(1.,.29),(1.,-.21))):
            r=R*(.984-run*dr)
            q=surface(e,r)
            relief = .27*sin(phi*18+dr*13)+.19*cos(dr*24+phi*4.3)
            # Leave a couple of small bare patches under the heated rib.
            scoured= (1.4*exp(-((t-.324)/.038)**2-((dr-.46)/.22)**2)+
                       1.7*exp(-((t-.72)/.052)**2-((dr-.66)/.24)**2))
            outline.append(q+normal*(width*h*(dice.uniform(.71,1.18)+relief-scoured)))
        row=a.verts(outline)
        if i:
            # Cross section runs along the surface and back into it on both sides.
            for n in range(len(outline)-1):
                m='rime' if n in (0,11) else ('windpack' if n<10 else 'glaze')
                a.face((prev[n], row[n],row[n+1],prev[n+1]),m,True)
        else: a.face(row,'rime')
        prev=row
        if i%2 and scale>.19:
            crumbs.append(surface(e,R*(.984-run)-.019))
        if i%3==1 and scale>.35:
            # Crusted fingers extend from the toe. A few detached patches
            # of glaze are still frozen into the painted surface.
            radius=R*(.984-run)
            start=radius+.035
            end=max(.16*R,radius-R*dice.uniform(.025,.13))
            pts=[surface(e,start+(end-start)*k/3)+normal*.004 for k in range(4)]
            a.tube(pts,[.012,.018,.013,.003],'powder' if i%2 else 'rime',5)
    a.face(reversed(row),'rime')
    crumb_edge(a,crumbs,normal,which)


def dish_weather(a,shell,R,d,big):
    def face(e,r): return shell(r)+e*r
    loaded_skin(a,R,face,F,polar,int(not big),1.22 if big else 1.89,3.59 if big else 3.98)
    dice=random.Random(SEED+int(big))
    wind=V((-.73,-.65,.08) if big else (-.73,.67,.11)).normalized()
    # The lower, lee rim stays bare except for broken glaze and drain ice.
    for phi,size,count in ([(1.49,.11,7),(1.93,.187,14),(2.49,.137,11),
                             (2.89,.165,12),(3.33,.081,6)] if big else
                           [(2.28,.115,11),(2.64,.139,8),(3.13,.105,9)]):
        points=[d+polar(phi+dice.uniform(-.105,.10))*(R-.013)+Y*dice.uniform(-.012,.044) for _ in range(count)]
        feathers(a,points,wind,size,.31,dice)
    # Small icy melt pendants at the breaks in the channel, separate from
    # the wind comb above. The heated strip keeps the rest of the rim open.
    for phi in ((3.76,3.89,3.966) if big else (3.64,4.12)):
        for j in range(4):
            k = phi+j*.018
            root=d+polar(k)*(R-.006)+Y*.034
            drop=dice.uniform(.049,.211)*(1 if big else .8)
            a.tube([root,root-Z*.026,root-Z*drop*.75+X*.009,root-Z*drop+X*.012],
                   [.016,.014,.009,.001],'ice' if j%2 else 'rime',6)


def skin_ice(a, shell, R, d, big):
    """Short fans of frost growing inwards from the heater channel, on
    the part of the aperture most exposed to wind-driven snow."""
    rng2 = ice_rng
    angles = (1.14, 1.42, 2.12, 3.02, 3.49, 3.67) if big else (1.84, 2.05, 3.56)
    for ang in angles:
        extent = rng2.uniform(.048, .153)*R
        for i in range(6):
            phi = ang+(i-2.5)*.026
            e = polar(phi)
            reach = extent*rng2.uniform(.27, 1.03)*(1-.18*abs(i-2.5))
            pts = []
            for j in range(6):
                r = R*.984-reach*j/5
                q = shell(r)+e*r
                pts.append(q+F*.004+F.cross(e)*rng2.uniform(-.003, .003))
            a.tube(pts, [.024, .017, .015, .011, .008, .002], 'rime' if i in (0, 4) else 'powder', 6)
            STATS['edge frost fingers'] += 1
    # Wet rim. On the leeward side the glaze has split over the clips.
    for lo, hi in ((.12, .63), (3.46, 3.68), (5.23, 5.85)):
        steps = 17
        a.tube([d+polar(lo+(hi-lo)*j/steps)*(R-.02)+F*.017 for j in range(steps+1)],
               [rng2.uniform(.009, .022)*(.14+.86*sin(pi*j/steps)) for j in range(steps+1)], 'ice', 7)
    if big:
        for ang in (.95, 1.44, 2.24, 2.48):
            pt = d+F*.012+polar(ang)*(R-.027)
            beard(a, pt, F.cross(polar(ang)), .074, rng2.uniform(.061, .105), 4)

def snow(a, pts, width, height, up=Z, mat='powder', sides=8, shape=None, rag=.18):
    """A tapering wind slab. The base penetrates its support along the spine.
    Up may be a function returning a radial normal along a curved path."""
    STATS['patchy snow caps' if mat == 'powder' else 'distinct rime formations'] += 1
    prev = None
    rows = []
    offset = rng.uniform(0, tau)
    for i, p in enumerate(pts):
        t = i/(len(pts)-1)
        n = up(t) if callable(up) else up
        d = (pts[min(len(pts)-1, i+1)]-pts[max(0, i-1)]).normalized()
        side = n.cross(d).normalized()
        roof = d.cross(side)
        k = (shape(t) if shape else (.07+.93*sin(pi*t)**.39))
        k *= 1+rag*(.65*sin(offset+14*t)+rng.uniform(-.82, .82))
        v = width*k*(1+rag*sin(24*t))
        w = height*k*(1+rag*cos(17*t))
        # Drift sits off centre with a blunt windward toe and ragged lee fringe.
        c = p+roof*(w*.35)+side*(v*.1*cos(11*t))
        def section(j):
            phi = j*tau/sides
            rv = 1+rng.uniform(-rag, rag)
            return c+side*(cos(phi)*v*rv)+roof*(sin(phi)*w*rv)
        row = a.verts(section(j) for j in range(sides))
        rows.append(row)
        if i: a.join(prev, row, mat, True)
        else: a.face(reversed(row), mat)
        prev = row
    a.face(row, mat)
    rime_teeth(a, rows, sides, width, height, mat)

def drift(a, p, q, w, h, up=Z, m='powder', steps=11):
    snow(a, [p.lerp(q, k/steps) for k in range(steps+1)], w, h, up, m)

def beard(a, p, axis, extent, drop, count, down=-Z):
    STATS['erratic rime beards'] += 1
    drift(a, p-axis*extent*.55, p+axis*extent*.55, .026, .032, down, 'rime')
    for j in range(count):
        k = (j+rng.uniform(-.25, .25))/(count-1)-.5
        tip = p+axis*k*extent
        length = rng.uniform(.34, 1)*drop*(1-.85*abs(k))
        w = rng.uniform(.009, .021)
        tangent = axis*rng.uniform(-.018, .021)
        a.tube([tip-down*.008, tip+down*length*.21, tip+tangent*.37+down*length*.61,
                tip+tangent+down*length], [w*1.14, w*1.02, w*.522, .002],
               'ice' if j%3 else 'rime', 6)
        STATS['ice spines'] += 1

# ------ Obstruction lights

def beacon_stand(a, p, j):
    basepoint = p-Z*.226
    if j == 0:
        anchor = V((*base.MAST[:2], base.MAST_Z))
        a.beam(chord(0, anchor.z), chord(2, anchor.z), .082, 'steel', .074, .005)
        a.beam(chord(1, anchor.z), chord(3, anchor.z), .072, 'galv', .088, .004)
        a.box(anchor, (.297, .283, .087), 'iron', b = .008)
        a.rod(anchor, basepoint, .061, 'galv', 20)
        a.lathe(anchor, Z, [(-.095, .086), (-.062, .127), (-.045, .127), (.053, .127), (.072, .092), (.13, .077)], 'steel', 16)
        for i in range(4):
            c = chord(i, anchor.z)
            q = basepoint-Z*(.222+.038*(i//2))
            a.rod(c, q, .019, 'steel')
            a.rod(c+Z*.032, q.lerp(c, .8), .028, 'galv', 8)
            a.bolt(anchor+turn(90*i+45)@X*.092-Z*.07, -Z, .02)
        for t in (.147, .415, .593):
            a.rod(anchor+Z*t, anchor+Z*(t+.03), .074, 'iron', 18)
        # Conduit follows a brace, enters the cable gland below the heated lens.
        a.tube([chord(1, anchor.z-.1), chord(1, anchor.z)+Z*.045, anchor+X*.074+Z*.13,
                basepoint+X*.078-Z*.097, basepoint+X*.091+Z*.04], .014, 'cable', 8)
        a.lathe(basepoint+X*.091, Z, [(-.036, .022), (-.013, .029), (.051, .031)], 'brass', 8)
        a.rod(anchor+Z*.402+X*.079, anchor+Z*.45+X*.079, .017, 'tape')
        drift(a, anchor+Z*.126-X*.064, basepoint-X*.067, .053, .038, -X, 'rime', 22)
        drift(a, chord(0, anchor.z)+Z*.043, anchor+Z*.055, .061, .029)
    else:
        arm = a.arm(2, basepoint, .09)
        a.arm(2, basepoint, .066, -.28)
        a.patch(basepoint, arm, .195, r=.011, shift=X*.06)
        drift(a, arm+Z*.051, basepoint+Z*.041, .061, .032)
    # Braided ground bonds to the service flange. Use a drip bow so a
    # field replacement can be lifted off the socket without cutting it.
    contact=p-X*.099-Z*.174
    terminal=basepoint-Z*.164 if j==0 else basepoint-X*.178
    end=terminal+F*.052
    lead=cubic(contact,contact-X*.153-Z*.126+F*.077,end+F*.146-Z*.207,end,16)
    a.tube(lead,.012,'petrol',8)
    for k in (1,2,12,14):
        a.rod(lead[k],lead[k+1],.016,'hazard' if k in (2,12) else 'brass',7)
    a.box(end,(.096,.048,.056),'slate',b=.006)
    a.bolt(end+F*.023,F,.017)
    if j==0:
        for h in (.236,.294):
            a.rod(anchor+Z*h,anchor+Z*(h+.031),.065,'aluminium',16)
    # Cast, ribbed head and stainless drip collar.
    a.lathe(p, Z, [(-.249, .074), (-.217, .078), (-.195, .106, 'iron'), (-.188, .139),
                 (-.168, .143), (-.156, .121, 'iron'), (-.122, .112), (-.091, .113),
                 (-.083, .146, 'steel'), (-.069, .147, 'bright'), (-.064, .126, 'seal')], 'frame', 32)
    for i in range(10):
        d = turn(36*i)@X
        a.box(p+d*.116-Z*.13, (.042, .023, .079), 'steel', (d, Z.cross(d), Z), .003)
    for i in range(6):
        d = turn(60*i+8)@X
        a.bolt(p+d*.112-Z*.187, -Z, .013)
    a.lathe(p, Z, [(.091, .123), (.095, .141), (.103, .139, 'bright'), (.108, .113, 'steel'),
                 (.119, .075, 'iron'), (.124, .026, 'frame')], 'seal', 32)
    a.rod(p+Z*.122, p+Z*(base.TIP_Z-base.BEACONS[0][2]), .026, 'bright', 8)
    for i in range(LENS_GUARDS):
        d = turn(360*i/LENS_GUARDS+7+12*j)@X
        a.tube([p+d*.132-Z*.078, p+d*.144-Z*.052, p+d*.144+Z*.069,
                p+d*.135+Z*.105, p+d*.111+Z*.119, p+d*.044+Z*.121], .0115, 'frame', 8)
        a.rod(p+d*.135-Z*.079, p+d*.135-Z*.052, .018, 'bright')
    # Retaining hoop at the lower lens shoulder.
    a.tube([p+(turn(i*11.25)@X)*.145-Z*.042 for i in range(32)],.0065,'steel',6,True)
    drift(a, p-X*.107-Z*.142, p-X*.109-Z*.082, .052, .023, -X, 'rime')
    # Ice grows on the cold flange only. Keep the flashing surfaces uncovered.
    beard(a, p-X*.105-Z*.178, Y, .085, .067, 5)

def beacons():
    for j, xyz in enumerate(base.BEACONS):
        p = V(xyz)
        name = ('Crown', 'East')[j]
        ld = bpy.data.lights.new('RIG_LAMP_'+name, 'POINT')
        ld.color = (1., .016, .004)
        ld.shadow_soft_size = LAMP_RADIUS
        ld.cycles.max_bounces = 1
        animate(ld, 'energy', base.BEACON_KEYS, LAMP_WATTS)
        obj('LAMP_'+name, ld, p+F*.148)
        a = Batch('Stand_'+name)
        beacon_stand(a, p, j)
        a.mesh()
        a = Batch('Fresnel_'+name)
        pf = [(-.068, .106)]
        for i in range(FRESNEL):
            t = -.067+.0157*i
            pf.extend([(t+.002, .114, 'EMIT_lensValley'), (t+.007, .12, 'EMIT_lens'),
                       (t+.011, .12, 'EMIT_lens'), (t+.0157, .106, 'EMIT_lensValley')])
        a.lathe(p, Z, pf+[(.099, .091)], 'EMIT_lens', 40, False)
        lens = a.mesh()
        lens.visible_shadow = False


# ------ Tracker and flexible feeder tails

def motor(a, origin, d, r, length, index):
    STATS['geared drive motors'] += 1
    u, v, d = axes(d)
    a.lathe(origin, d, [(0, r*1.21), (.02, r*1.21), (.033, r*.9), (.063, r*.9),
                     (.065, r*1.15, 'bright'), (.073, r*1.15), (.075, r),
                     (length-.045, r), (length-.042, 1.04*r, 'seal'), (length-.015, r*1.04),
                     (length, r*.84)], 'iron', 20)
    for j in range(12):
        direction = u*cos(j*tau/12)+v*sin(j*tau/12)
        y = d.cross(direction)
        h = length-.13
        k = origin+direction*r*1.055+d*(.08+h*.5)
        if j in BENT_FINS[index]:
            y = Quaternion(direction, radians(-12))@y
            STATS['bent cooling ribs'] += 1
        a.box(k, (.028, .012, h), 'galv', (direction, y, direction.cross(y)))
    a.rod(origin+d*(length-.005), origin+d*(length+.01), .064, 'steel', 10)
    a.box(origin+d*length*.65+u*r, (.089, .105, .115), 'frame', (u, v, d), .008)
    for sign in (-1, 1):
        a.bolt(origin+d*(length+.009)+v*(.037*sign), d, .014)

def sway_loop(o, p, q, scale, phase):
    """Two modes about a taut chord. No translation of either cable gland."""
    axis = (q-p).normalized()
    span = (q-p).length

    def rotate(v):
        foot = p+axis*(v-p).dot(axis)
        weight = max(0., min(1., ((v-foot).length-.04)*7.))
        return foot+Quaternion(axis, .43*scale*weight)@(v-foot)

    def sway(v):
        t = max(0., min(1., (v-p).dot(axis)/span))
        return v+V((.129, .013, .039))*sin(pi*t)**1.47*scale
    swing = []
    bend = []
    for f in range(-4, 126, 2):
        g = gust(f, phase*1.43)
        swing.append((f, .16+.65*g+(.23+.115*g)*sin(.211*f+phase)+.096*sin(.339*f+.8)))
        bend.append((f, .086+.72*g+.24*sin(.183*f+1.1*phase)+.19*sin(.307*f+phase)))
    flex(o, rotate, swing, 'Swing')
    flex(o, sway, bend, 'Wind')

def dressed_loop(name, p, q, sag, shift, r, phase, colour='cable', gain=1.):
    a = Batch(name)
    pts = a.patch(p, q, sag, colour, r, shift)
    for j in (2, 3, 12, 14):
        d = (pts[j+1]-pts[j-1]).normalized()
        a.rod(pts[j]-d*.011, pts[j]+d*.011, r+.003, 'galv' if j in (2, 14) else 'old', 7)
    if sag>.4:
        # Weather tape over a chafed jacket.
        for i in range(4):
            c = pts[9].lerp(pts[10], i*.237)
            a.rod(c, c+(pts[10]-pts[9])*.259, r+.006, 'seal' if i == 2 else 'tape', 9)
    o = a.mesh()
    sway_loop(o, p, q, gain, phase)
    return o

def tilt_drive(az, el):
    a = Batch('Trunnions')
    a.box(-Z*.227, (.548, .262, .107), 'iron', b = .012)
    a.rod(-X*.31, X*.31, .076, 'steel', 24)
    for s in [-1, 1]:
        d = X*s
        a.beam(d*.211-Z*.239, d*.211, .107, 'galv', .144, .009)
        a.box(d*.202-Z*.168, (.127, .195, .027), 'steel', b = .006)
        a.lathe(d*.156, d, [(0, .093), (.018, .105), (.076, .105), (.082, .117, 'bright'),
                          (.107, .117), (.112, .099, 'frame'), (.12, .095)], 'iron', 28)
        for k in range(8):
            point = d*.275+(Y*cos(k*tau/8)+Z*sin(k*tau/8))*.078
            a.bolt(point, d, .012)
        if s<0:
            a.rod(d*.278, d*.323, .053, 'galv')
            a.bolt(d*.321, d, .023)
    motor(a, X*.272, X, .093, .274, 0)
    a.tube(cubic(X*.42+Y*.111, X*.462+Y*.237, X*.334+Y*.179-Z*.212, X*.232+Y*.101-Z*.232),
           .018, 'seal')
    drift(a, X*.284+Z*.093, X*.527+Z*.082, .063, .037, steps=13)
    drift(a, -X*.266+Z*.09, -X*.157+Z*.088, .072, .038)
    a.mesh(parent=az)
    spindle = Batch('Pitch_spindle')
    spindle.rod(C, F*.173, .093, 'iron', 24)
    spindle.rod(-X*.16, X*.16, .113, 'frame', 24)
    spindle.rod(F*.112, F*.135, .124, 'galv', 24)
    for i in range(8):
        e = polar(tau*i/8)
        spindle.bolt(e*.106+F*.113, Y, .014)
    spindle.mesh(parent=el)

def tracking_stand():
    a = Batch('Tracking_truss')
    p = V(base.ROTATOR)-Z*.395
    c = a.arm(0, p, .133)
    c2 = a.arm(3, p, .084)
    foot = a.arm(0, p, .089, -.612)
    # Fishplates, paired bearing races and open angle toe of the cantilever.
    d = (c-p).normalized()
    y = Z.cross(d).normalized()
    q = p.lerp(c, .618)
    for s in (-1, 1):
        a.beam(p+Z*.064*s, c+Z*.064*s, .198, 'steel', .024, .003)
        a.beam(p+Z*.077*s-y*.082, c+Z*.077*s-y*.082, .022, 'bright', .009)
    for t in (.18, .231, .772, .896):
        a.box(p.lerp(c, t), (.031, .216, .177), 'iron', (d, y, Z), .005)
        a.bolt(p.lerp(c, t)-y*.107, -y, .018)
    for t in (.21, .84):
        a.beam(p.lerp(foot, t), p.lerp(c, t), .039, 'iron', .045)
        a.beam(p.lerp(c, t), p.lerp(c2, t), .043, 'galv', .039)
    a.lathe(p, Z, [(-.114, .111), (-.092, .148), (-.079, .154), (-.065, .126),
                 (.058, .126), (.062, .164), (.089, .164, 'bright'), (.095, .146, 'seal'),
                 (.108, .146, 'seal'), (.111, .159, 'galv'), (.124, .159, 'galv'), (.125, .137),
                 (.153, .137)], 'steel', 36)
    for i in range(16):
        radial = turn(i*22.5)@X
        a.bolt(p+radial*.141+Z*.121, Z, .009)
    # Worm gear to starboard. Cable enters over the mast-facing web.
    motor(a, p+X*.097-Z*.019, X, .085, .241, 1)
    a.tube(cubic(p+X*.258+Y*.103-Z*.021, p+X*.339+Y*.271, p+X*.68+Y*.137, c+Y*.012), .018, 'seal')
    a.box(q-y*.078, (.321, .116, .214), 'iron', (d, y, Z), .015)
    a.box(q-y*.152, (.337, .048, .224), 'frame', (d, y, Z), .008)
    a.box(q-y*.171, (.309, .027, .203), 'galv', (d, y, Z), .005)
    for k in (-1, 1):
        for l in (-1, 1):
            a.bolt(q+d*.129*k+Z*.078*l-y*.184, -y, .012)
    # Porcelain handle of the isolator, inspection catches, fresh seal.
    a.box(q-y*.192+d*.127,(.043,.027,.133),'steel',(d,y,Z),.004)
    a.box(q-y*.213+d*.127+Z*.009,(.034,.027,.097),'pale',(d,y,Z),.005)
    a.box(q-y*.213-d*.126,(.054,.067,.113),'frame',(d,y,Z),.006)
    a.rod(q-y*.226-d*.126,q-y*.259-d*.126,.036,'aluminium',12)
    a.beam(q-y*.267-d*.122-Z*.046,q-y*.264-d*.129+Z*.027,.023,'brick',.031,.004)
    for i in range(3):
        a.box(q-y*.187+d*(.035*i-.052)-Z*.079,(.022,.012,.014),
              'old' if i==0 else 'brass',(d,y,Z))
    # yellow drive warning, raised triangle over the old plate
    a.box(q-y*.188, (.175, .009, .116), 'hazard', (d, y, Z), .003)
    w = q-y*.198
    tri = [w-d*.057-Z*.038, w+d*.057-Z*.038, w+Z*.039]
    for j in range(3):a.beam(tri[j], tri[(j+1)%3], .008, 'frame')
    a.rod(w-Z*.011, w+Z*.018, .006, 'frame', 6)
    a.rod(w-y*.006-Z*.025, w+y*.006-Z*.025, .007, 'frame', 7)
    for t in (.32, .71):
        q1 = q+d*(t-.5)*.42-y*.121
        a.lathe(q1, -Z, [(.085, .029), (.124, .032), (.147, .029, 'brass'), (.163, .026)], 'seal', 8)
    a.tube(cubic(q-d*.078-y*.124-Z*.154, q-d*.067-y*.28-Z*.21,
                 p+d*.377-y*.13-Z*.21, p+d*.302-y*.071), .017, 'cable')
    a.tube(cubic(q+d*.092-y*.121-Z*.157, q+d*.136-y*.132-Z*.225,
                 c-Y*.116-Z*.227, c+F*.071-Z*.027), .013, 'cable')
    drift(a, p+d*.334+Z*.087, c+Z*.075, .093, .053, steps=30)
    drift(a, q-y*.13+Z*.118-d*.191, q-y*.12+Z*.112+d*.186, .076, .065, steps=17)
    drift(a, p.lerp(c2, .27)+Z*.047, c2+Z*.053, .055, .043, steps=17)
    beard(a, q-y*.163-Z*.107+d*.09, d, .147, .126, 7)
    a.mesh()
    # Separate pieces permit the sagging spans to flex without disturbing
    # either half of the bearing or their snow.
    dressed_loop('Rotator_output', p+F*.139-Z*.075, c+F*.078-Z*.057,
                 .548, F*.32, .019, 1.5, gain = .93)
    dressed_loop('Rotator_heater', p+F*.094-Z*.088+X*.079, c+F*.073-Z*.007-X*.074,
                 .394, F*.141, .013, 3.25, 'cable', .65)

def steer():
    """Local -Y is the boresight. The outer axis yaws about world Z and the
    inner bearing pitches about the local X shaft, with easing at each stop.
    """
    az = obj('Azimuth', None, V(base.ROTATOR))
    el = obj('Elevation', None, C, az)
    for t, u in [(1, 0), (12, .052), (107, .943), (120, 1)]:
        n = V(base.DISH_NORMALS[0]).lerp(V(base.DISH_NORMALS[1]), u).normalized()
        az.rotation_euler.z = atan2(n.x, -n.y)
        el.rotation_euler.x = -asin(n.z)
        az.keyframe_insert(data_path='rotation_euler', index=2, frame=t)
        el.keyframe_insert(data_path='rotation_euler', index=0, frame=t)
    # A pair of small servo corrections in elevation during the longer
    # azimuth slew. Leave the two survey bearings and end eases intact.
    for t,hunt in ((32,.91),(49,-.62),(69,.21),(81,1.16),(98,-.47)):
        n=V(base.DISH_NORMALS[0]).lerp(V(base.DISH_NORMALS[1]),(t-1)/119).normalized()
        el.rotation_euler.x=-asin(n.z)-radians(hunt)
        el.keyframe_insert(data_path='rotation_euler',index=0,frame=t)
    tracking_stand()
    tilt_drive(az, el)
    return el


# ------ Reflector skins, heaters, stay assemblies and fixed mount

def rib(a, shell, direction, R, big):
    """Pressed rear hat channel, wider at hub, turned-out flanges."""
    side = direction.cross(F)
    for j in range(13):
        t = j/12
        r = R*(.142+.858*t)
        w = (.051-.019*t if big else .029-.009*t)
        h = (.108-.05*t if big else .065-.028*t)
        p = shell(r)+direction*r+Y*.01
        row = a.verts(p+side*(u*w)+Y*(v*h) for u, v in
                    ((-1.3, 0), (-1.3, .11), (-.74, .11), (-.50, 1), (.50, 1), (.74, .11), (1.3, .11), (1.3, 0)))
        if j: a.join(row, prev, 'galv')
        else: a.face(row, 'steel')
        prev = row
    a.face(reversed(row), 'steel')

def ding(q,R,big):
    """A crease in a single outer sheet from a small falling ice block."""
    c=polar(4.33 if big else 5.87)*R*(.676 if big else .72)
    u=(q-c).dot(X)+.33*(q-c).dot(Z)
    v=(q-c).dot(Z)
    k=(u/.082)**2+(v/.064)**2
    if k>10:return C
    return Y*((.033 if big else .022)*exp(-k)-.007*exp(-.60*(k-2.5)**2))


def seams(a,shell,R,big):
    """Shallow retaining screws, two field splices, and the interrupted
    paint register used to line up replacement panels on the ground."""
    dice=random.Random(33+int(big))
    for j in range(SECTORS):
        e=polar(tau*j/SECTORS)
        across=F.cross(e)
        k=1. if big else .82
        splice= j in ((1,5) if big else (6,))
        if splice:
            for i in range(12):
                r=R*(.24+.633*i/11)
                u=shell(r)+e*r
                row=a.verts(u+across*(k*x)+F*z for x,z in
                            ((-.042,-.004),(.042,-.004),(.038,.006),(-.038,.006)))
                if i:a.join(prev,row,'old' if j!=5 else 'porcelain')
                else:a.face(reversed(row),'iron')
                prev=row
            a.face(row,'galv')
        lengths=(.279,.421,.56,.706,.839) if big else (.308,.491,.662,.818)
        for i,t in enumerate(lengths):
            r=R*t
            n=(F-e*(.598*t)).normalized()
            for sign in ((-1,1) if splice else ((1,) if j%2 else (-1,))):
                q=shell(r)+e*r+across*sign*(.024 if splice else .021)*k
                if splice:q+=F*.006
                oxidised = dice.random()<.2
                a.rod(q-n*.004,q+n*.005,k*(.017 if oxidised else .014),
                      'oxide' if oxidised else 'graphite',7)
                a.rod(q+n*.004,q+n*.008, .009*k,'steel' if oxidised else 'galv',6)
                STATS['flush screws']+=1
    # Narrow strips on the glazed lip. The damaged one breaks across
    # two tabs of bare rim. They are far outside the focal region.
    for offset,span,colour in ([(5.46,.29,'brick'),(5.78,.044,'primer'),(5.863,.11,'oxide'),
                                  (4.04,.135,'mustard'),(.54,.121,'brick')]
                                 if big else [(4.61,.25,'mustard'),(4.92,.21,'oxide')]):
        count=max(3,round(38*span))
        for i in range(count+1):
            e=polar(offset+span*i/count)
            r=R-.083*k+dice.uniform(-.004,.003)
            w=.029*k*dice.uniform(.78,1.13)
            row=a.verts(shell(r+v)+e*(r+v)+F*t for v,t in
                        ((0,-.004),(0,.004),(w,.004),(w,-.004)))
            if i:a.join(prev,row,colour if i!=2 else 'tanwash')
            else:a.face(reversed(row),colour)
            prev=row
        a.face(row,colour)
    # Old sealant and chips on the pressed edge of the impact.
    c=polar(4.33 if big else 5.87)*R*(.676 if big else .72)
    for i in range(3):
        path=[]
        for j in range(7):
            v=c+polar(.82+.15*j+.67*i)*(.064+.022*i)
            path.append(shell(v.length)+v+ding(v,R,big)+F*.005)
        a.tube(path,[.001,.004,.006,.007,.009,.004,.001],
               ('aluminium','tanwash','oxide')[i],5)


def crumb_edge(a,surface,normal,which):
    """Flat granular landings and broken flakes on the exposed thaw line."""
    dice=random.Random(17074+which)
    x,z,n=axes(normal)
    for root in surface:
        for i in range(dice.randint(1,4)):
            r=dice.uniform(.007,.029)*(.76 if which else 1)
            c=root+x*dice.uniform(-.043,.025)+z*dice.uniform(-.039,.048)
            top=a.verts([c+normal*(r*.46+.009)])[0]
            row=a.verts(c+x*(sin(i*tau/6)*r*dice.uniform(.6,1.4))
                         +z*(cos(i*tau/6)*r*dice.uniform(.6,1.2))-normal*.008 for i in range(6))
            a.face(row,'rime')
            for j in range(6):
                a.face((row[(j+1)%6],row[j],top),'powder' if i!=2 else 'rime',True)


def stretched_cover(a,p,x,z,d,spoke):
    """Sealed backhaul membrane tensioned by the individual draw hooks."""
    def cloth_point(r,phi):
        depth=.237-.14*(r-.266) if r>.266 else .237+.027*(.266-r)
        depth-=.016*max(0,(r-.383)/.06)
        depth-=.022*exp(-((r-.323)/.063)**2-((phi-5.46)/.23)**2)
        wave=sin(18*phi+.61*sin(5*phi+r*21))
        depth-=(.009*wave+.004*sin(35*phi+r*38))*(max(0,(r-.134)/.31)**1.4)
        return p+d*depth+spoke(phi)*r
    for j,r in enumerate((.444,.422,.397,.364,.32,.277,.23,.188,.151,.104,.041)):
        row=a.verts(cloth_point(r,tau*i/108) for i in range(108))
        for i,k in enumerate(row):
            a.seep[k]=min(.95, max(0,(r-.285)*3.85))*(.76+.24*sin(i*.94))
        if j:a.join(prev,row,'canvas',True)
        prev=row
    a.face(row,'canvas')
    for i in range(8):
        # The stitched darts die into the intact fabric well short of the ID.
        phi=.152+tau*i/8
        run=(.156,.219,.181,.195,.248,.132,.158,.246)[i]
        points=[cloth_point(.43-run*k/7,phi)+d*.002 for k in range(8)]
        a.tube(points,[.007,.008,.007,.006,.005,.005,.003,.001], 'old' if i in (0,2,5,6) else 'tanwash',5)
    for i in range(8):
        phi=4.937+.085*i
        q=cloth_point(.321,phi)
        a.rod(q-d*.005,q+d*.008,.015 if i%3 else .021,'mustard' if i%2 else 'pale',6)


def petals(a, shell, R, big):
    # Individual skins with separate return edges into the gasket. Slightly
    # different baths of enamel, and a cool replacement at about 11 o'clock.
    sets = ('china', 'china', 'fibreglass', 'ceramic', 'pale', 'ceramic', 'china', 'china') if big else ('porcelain','porcelain','ceramic','china','porcelain','fibreglass','ceramic','porcelain')
    steps = DISH_STEPS[int(not big)]
    depth = .014 if big else .012
    for i, m in enumerate(sets):
        phi = tau*i/SECTORS
        for j in range(steps+1):
            r = .101+j*(R-.101)/steps
            gap = .0048/r if big else .003/r
            points = [shell(r)+r*polar(phi+gap+k/steps*(tau/SECTORS-2*gap)) for k in range(steps+1)]
            if i==(5 if big else 7):
                points=[pt+ding(pt-shell(r),R,big) for pt in points]
            face = a.verts(points)
            # Chalk and oxide collect in the heater groove, along folded
            # seams and downhill of the central access cover.
            for k, index in enumerate(face):
                seam = max(0, 1-min(k, steps-k)/1.15)
                lip = max(0, 1.-(R-r)/.154)
                hub = max(0, 1.-(r-.136)/.123)
                rate = .48*seam+.86*lip+.66*hub
                a.seep[index] = min(.92, rate)*(.85+.21*sin(i*2.737+j))
            back = a.verts(p+Y*depth for p in points)
            if j:
                a.join(face, old, m, True, False)
                a.join(under, back, 'galv', True, False)
                a.face([under[0], back[0], face[0], old[0]], 'steel')
                a.face([back[-1], under[-1], old[-1], face[-1]], 'steel')
            if j == 0: a.join(face, back, 'steel', False, False)
            if j == steps: a.join(back, face, 'steel', False, False)
            old, under = face, back
        e = polar(phi)
        a.tube([shell(r)+e*r+Y*.013 for r in [R*(.111+.889*k/steps) for k in range(steps+1)]], .012, 'steel', 6)
        for k in (0, 1):
            r = R*(.91+k*.037)
            toward = (F-.56*e).normalized()
            q = e*r+shell(r)
            a.bolt(q, toward, .013 if big else .01)
    nr = RIBS if big else EAST_RIBS
    for i in range(nr):
        rib(a, shell, polar((i+.24)*tau/nr), R, big)
    r = .157 if big else .121
    a.lathe(shell(0), F, [(-.124, r*.83), (-.11, r*1.13), (-.085, r*1.13), (-.062, r),
                           (.024, r), (.033, r*.92, 'bright'), (.04, r*.86, 'seal'),
                           (.045, r*.81, 'galv'), (.049, r*.61, 'galv')], 'frame', 40)
    for i in range(8):
        q = shell(0)+F*.046+polar(tau*i/8)*r*.694
        a.rod(q-F*.006, q+F*.007, .013, 'steel', 6)

def hoops(a, d, R, big):
    """Rolled bead over a dark heater belt and segmented stainless clips."""
    r = R-.021
    a.lathe(d, F, [(-.097, r-.020), (-.096, r-.004), (-.088, r), (-.059, r),
                 (-.055, r-.009), (-.032, r-.009, 'seal'), (-.031, r+.012),
                 (-.024, r+.021), (.006, r+.021, 'bright'), (.015, r+.014),
                 (.017, r-.003, 'bright'), (.003, r-.014), (-.097, r-.020, 'frame')],
                  'steel', 112 if big else 80, True, False)
    count = RIM_CLIPS[int(not big)]
    for i in range(count):
        angle = (i+.16)*tau/count
        e = polar(angle)
        t = F.cross(e)
        pos = d+e*r
        if i in (1, 8, 15, 16):
            mat = 'brass'
        else: mat = 'galv' if i%3 else 'frame'
        a.box(pos+Y*.043+e*.016, (.018, .045, .116), mat, (e, t, F), .0035)
        a.box(pos+F*.012, (.066, .045, .015), mat, (e, t, F))
        if i%2 == 1: a.bolt(pos+F*.02-e*.016, F, .013)
    for j,phi in enumerate((-.114,.198,.786,1.077,5.237) if big else (-.16,.175,.58)):
        e=polar(phi)
        t=F.cross(e)
        c=d+e*(R+.012)+Y*.045
        a.box(c,(.044,.064,.113),'iron',(e,t,F),.006)
        a.box(c+e*.022,(.014,.072,.072),'galv',(e,t,F),.004)
        a.rod(c+e*.023-t*.043,c+e*.023+t*.042,.015,'bright',7)
        p=c+F*.061
        a.box(p-e*.038,(.113,.041,.024),'primer' if j in (0,2) else 'steel',(e,t,F),.004)
        a.bolt(p+F*.011-e*.073,F,.013)
        if not j:
            a.box(c+e*.026-Y*.018,(.038,.102,.073),'slate',(e,t,F),.005)
            a.tube(cubic(c+e*.034,c+e*.137+t*.033,c+e*.054+t*.193,
                         c-e*.014+t*.164,11),.009,'seal',6)
            a.rod(c+e*.036,c+e*.061,.016,'brass',7)
    # Two insulated runs along the underside of the lip.
    for i in [0, 1]:
        a.tube([d+polar(2.71+2.57*k/42)*(R-.018)+Y*(.046+.027*i)
                for k in range(43)], .012, 'seal' if i == 0 else 'iron', 7)

def tracking_marks(a, shell, R, d, big):
    """Weather under clips, controller inspection cap and heater connectors."""
    scale = 1 if big else .75
    cap = shell(0)+F*.047
    a.lathe(cap, F, [(-.003, .086*scale), (.005, .085*scale), (.008, .077*scale, 'steel'),
                  (.016, .073*scale, 'aluminium'), (.018, .047*scale, 'aluminium')], 'graphite', 28)
    for k in range(2):
        q = cap+X*.043*scale*(1-2*k)+F*.018
        a.rod(q-F*.005, q+F*.005, .012*scale, 'steel', 6)
        a.box(q+F*.006, (.014, .004, .004), 'seal')
    a.box(cap+F*.019+Z*.024, (.053*scale, .005, .012), 'oxide' if big else 'old')
    seams(a,shell,R,big)
    # Each stain is laid along the parabola. The painted surface remains
    # visible in thin channels between streaks.
    stains = random.Random(STAIN_SEED if big else SEED)
    for angle in ((.31, .82, 1.349, 2.63) if big else (.48, 1.32, 2.77)):
        start = polar(angle)*R*.964
        STATS['dish runoff fans'] += 1
        for strip in range(5):
            length = R*stains.uniform(.113, .291)
            shift = (strip-2)*.014
            for i in range(9):
                t = i/8
                q = start+X*(shift+sin(t*9+angle)*.004)-Z*(t*length)
                w = stains.uniform(.005, .015)*(1.07-t)*scale
                r = q.length
                p = shell(r)+q+F*(.0017+.00017*strip)
                # extrude in the falling direction. Side scale follows curvature.
                across = X*w+F*(.598*q.x*w/R)
                row = a.verts([p+across+Y*.004, p+across, p-across, p-across+Y*.004])
                m = 'oxide' if strip==3 else ('rustwash' if strip in (0,1) else 'tanwash')
                if i: a.join(last, row, m, True)
                else: a.face(reversed(row), m)
                last = row
            a.face(last, m)
    # Two junctions terminate the parallel rim heaters. Short returns
    # are recessed behind the folded rear ribs.
    for j, phi in enumerate((2.72, 5.26)):
        e = polar(phi)
        t = F.cross(e)
        q = d+e*(R-.026)+Y*.082
        a.box(q, (.062, .129, .093), 'graphite', (e, t, F), .008)
        a.box(q+e*.033, (.018, .128, .087), 'galv', (e, t, F), .006)
        for sign in (-1, 1): a.bolt(q+e*.042+t*.041*sign, e, .011)
        guide = q-e*.044
        a.rod(guide+e*.017, guide-e*.029, .021, 'brass', 8)
        c = shell(R*.61)+e*R*.61+Y*(.111 if big else .081)
        a.tube(cubic(guide, guide-e*.127+Y*.06, c+e*.157+Y*.067, c, 10), .012, 'cable')
        a.box(c, (.044, .044, .056), 'steel', (e, t, F), .004)
        a.tube(cubic(c, c-e*R*.18+Y*.051, shell(0)+e*.217+Y*.14,
                     shell(0)+e*(.135 if big else .11)+Y*.102, 10), .012, 'cable')

def receiver_trim(a, tip, k, big):
    # Rotary polarizer index, corrugations inside the bell mouth and
    # weather-sleeved lead from an axial plug to the terminal.
    for i in range(3):
        q = tip+F*(.012+.019*i)*k
        r = (.104-i*.012)*k
        a.lathe(q, F, [(0, r), (.008*k, r), (.011*k, r-.006)], 'aluminium', 20)
    a.lathe(tip, F, [(.113*k, .095*k), (.117*k, .104*k), (.139*k, .104*k),
                   (.142*k, .094*k)], 'oxide' if big else 'old', 24)
    for j in range(6):
        e = polar(j*tau/6)
        a.bolt(tip+(.222*F+e*.079)*k, F, .009*k)
    p = tip+(F*.172-X*.093)*k
    q = tip+(F*.264-X*.069)*k
    a.rod(p+X*.012, p-X*.042*k, .023*k, 'brass', 8)
    a.rod(q+X*.018, q-X*.027*k, .022*k, 'graphite', 8)
    a.tube(cubic(p-X*.038*k, p-X*.107*k+Z*.041*k,
                 q-X*.111*k-Z*.024*k, q-X*.021*k, 12), .011*k, 'cable')
    a.rod(tip+.27*F*k, tip+.279*F*k, .072*k, 'galv', 14)
    for index in range(9):
        phi = 3.71+index*.151
        e = polar(phi)
        q = tip+e*.099*k+F*.115*k
        a.box(q, (.015*k, .004*k, (.025 if index%3 else .036)*k), 'pale', (e, F.cross(e), F))


def feedhead(a, shell, R, d, big):
    k = 1 if big else .69
    # Focus of a .299R deep paraboloid. The flared guide opens toward the bowl.
    tip = d+F*(R/(4*.299)-.299*R)
    a.lathe(tip, F, [(t*k, r*k, m) for t, r, m in (
        (-.062, .114, 'brass'), (-.057, .127, 'steel'), (-.042, .127, 'bright'),
        (-.038, .111, 'seal'), (-.014, .113, 'iron'), (.067, .059, 'galv'), (.08, .056, 'steel'),
        (.084, .099, 'frame'), (.108, .100, 'iron'), (.11, .092, 'bright'), (.211, .092, 'frame'),
        (.214, .099, 'bright'), (.224, .094, 'bright'), (.228, .072, 'iron'), (.27, .069, 'iron'),
        (.281, .059, 'steel'))], 'iron', 28)
    a.rod(tip+F*.281*k, tip+F*.289*k, .044*k, 'seal', 18)
    a.bolt(tip+F*.289*k, F, .021*k)
    for i in range(10):
        e = polar(i*tau/10)
        a.beam(tip+(F*.099+e*.092)*k, tip+(F*.198+e*.092)*k, .012*k, 'steel')
    receiver_trim(a, tip, k, big)
    arms = STAYS if big else EAST_STAYS
    for i in range(arms):
        ang = (STAY_ROLL[0] if big else STAY_ROLL[1])+tau*i/arms
        e = polar(ang)
        t = F.cross(e)
        r = R*.937
        p = shell(r)+e*r
        q = tip+e*.081*k+F*.093*k
        ax = (q-p).normalized()
        right = ax.cross(t)
        a.box(p+F*.016, (.103*k, .081*k, .053*k), 'frame', (e, t, F), .008)
        a.rod(p+F*.039*k-t*.061*k, p+F*.039*k+t*.061*k, .026*k, 'galv')
        a.bolt(p+F*.04*k+t*.06*k, t, .018*k)
        a.rod(p, q, .016*k, 'frame', 10)
        a.rod(p+ax*.034*k, p+ax*.12*k, .024*k, 'bright')
        a.rod(q-ax*.123*k, q, .024*k, 'steel')
        a.rod(q-ax*.133*k, q-ax*.097*k, .026*k, 'brass')
        if i == 0:
            service_strut(a,tip,p,q,t,k,big)
        if (big and i == 2) or (not big and i == 1):
            # P-clip right alongside the strut, service bow to a weather boot.
            pts = [p+t*.037*k, (p+ax*.24*k)+t*.032*k, q-ax*.159*k+t*.035*k]
            pts.extend(cubic(pts[-1], q+t*.035*k+F*.19*k, q+e*.14*k+F*.126*k, tip+(F*.176+e*.084)*k, 12)[1:])
            a.tube(pts, .014*k, 'cable')
            for u in (.14, .34, .62, .81):
                pos = p.lerp(q, u)+t*.017*k
                a.box(pos, (.088*k, .047*k, .021*k), 'galv', (t, right, ax), .003)
            if big:
                for u, col in ((.24, 'tape'), (.72, 'old')):
                    pos = p.lerp(q, u)+t*.033*k
                    a.rod(pos-ax*.044, pos+ax*.049, .021, col, 10)
                    a.rod(pos-ax*.028, pos-ax*.017, .022, 'seal')
                    STATS['repairs on feed insulation'] += 1
            rear = d+e*(R+.044)+Y*.093
            a.tube(cubic(pts[0], p+F*.067+e*.15, rear+F*.145, rear)+
                   cubic(rear, rear+Y*.089, shell(R*.51)+e*.51*R+Y*.177, shell(0)+Y*.099+e*.13)[1:], .016*k, 'seal')
    drift(a, tip+Z*.094*k-Y*.249*k, tip+Z*.114*k+Y*.067*k, .066*k, .031*k)
    drift(a, tip-X*.083*k, tip+F*.222*k-X*.085*k, .035*k, .02*k, -X, 'rime')
    if big: beard(a, tip-Z*.092+F*.16, F, .116, .098, 6)
    return tip

def rim_ice(a, R, d, big):
    k = 1 if big else .69
    # Keep the East arc clear of the lower obstruction beacon.
    intervals = [(1.10, 1.66, .058), (1.79, 2.57, .093), (2.71, 3.52, .045)] if big else [(1.32, 1.94, .039), (2.19, 3.49, .059)]
    for start, end, h in intervals:
        STATS['broken ice crescents'] += 1
        steps = int(44*(end-start))
        points = [d+polar(start+(end-start)*i/steps)*(R-.009)+Y*.024 for i in range(steps+1)]
        snow(a, points, .071*k, h, lambda t: polar(start+(end-start)*t), 'rime', 10, rag = .26)
        if end<2.7:
            snow(a, [p+polar(start+(end-start)*i/steps)*h*.48 for i, p in enumerate(points)], .068*k, h*.81,
                 lambda t: polar(start+(end-start)*t), 'powder', 10, rag = .19)
        for j in range(6):
            pos = rng.randint(2, steps-4)
            q = points[pos]
            drift(a, q-Y*.03, q+Y*.084, k*.036, k*rng.uniform(.015, .052), polar(start+(end-start)*pos/steps), 'rime', 6)
    # A discontinuous packed bed inside the lower arc.
    for low, high, w in [(3.51, 4.02, .052), (4.17, 4.39, .037)]:
        snow(a, [d+polar(low+(high-low)*i/29)*(R-.026*k) for i in range(30)], .064*k, w*k, Z)
    for angle in ((3.72, 4.18, 4.35) if big else (3.98, 4.12)):
        beard(a, d+polar(angle)*(R-.003)+Y*.026, F.cross(polar(angle)), rng.uniform(.073, .166)*k,
              rng.uniform(.069, .186)*k, rng.randint(5, 10))

def brace(a, p, q, r):
    """In-line turnbuckle, jam nuts and transverse pins."""
    _, v, d = axes(q-p)
    a.rod(p, q, r*.55, 'bright', 8)
    a.rod(p.lerp(q, .26), p.lerp(q, .77), r, 'steel', 8)
    for k in (.21, .77):
        c = p.lerp(q, k)
        a.rod(c, c+d*.024, r*1.23, 'brass', 6)
    for end in (p, q):
        a.rod(end-v*.034, end+v*.034, .025, 'galv', 10)
        a.bolt(end+v*.032, v, .012)

def fixed_cradle(n):
    a = Batch('East_cradle')
    p = V(base.EAST_DISH)-n*.39
    a.rod(p-n*.023, p+n*.102, .084, 'iron', 14)
    upper = a.arm(2, p, .095)
    lower = a.arm(2, p, .064, -.36)
    x, z, n = axes(n)
    a.rod(p-x*.173, p+x*.173, .048, 'steel', 14)
    for sign in (1, -1):
        c = p+x*.122*sign
        a.box(c-z*.065, (.031, .148, .245), 'galv', (x, -n, z), .006)
        a.rod(c-x*.024, c+x*.024, .069, 'iron', 14)
        a.bolt(p+x*sign*.173, x*sign, .027)
        a.rod(c-z*.13-n*.02, c-z*.13+n*.051, .021, 'bright')
    a.lathe(p, Z, [(-.163, .074), (-.137, .082), (-.125, .068, 'bright'), (-.05, .067), (-.031, .102)], 'steel', 18)
    a.beam(p-Z*.093, p-Z*.142-n*.147, .061, 'iron')
    brace(a, p-Z*.14-n*.137, lower+X*.074, .028)
    a.patch(p-X*.069, upper+X*.027, .45)
    a.patch(p+n*.042-X*.062, lower+X*.067, .209, 'iron', .014, shift=Y*.082+X*.094)
    drift(a, upper+Z*.049, p+Z*.047, .054, .033, steps=18)
    drift(a, p-x*.137+z*.069, p+x*.147+z*.064, .077, .038, steps=15)
    beard(a, p-Z*.158, x, .079, .108, 6)
    a.mesh()

def back_detail(a, shell, R, d, big):
    # Visible under the rolled edge when the bowl turns nearly edge-on.
    nr = RIBS if big else EAST_RIBS
    for i in range(nr):
        phi = (i+.24)*tau/nr
        e = polar(phi)
        r = R*.957
        t = F.cross(e)
        h = .062 if big else .041
        q = shell(r)+r*e+Y*h
        a.box(q, (.067, .088, .024), 'iron' if i%3 else 'steel', (e, t, F), .004)
        a.bolt(q+Y*.009, Y, .014)
        for s in (-1, 1):
            c = q+Y*.009+t*s*.033
            a.rod(c-Y*.005, c+Y*.011, .009, 'bright', 6)
        # Another lug at the common load-distributing hoop.
        q = shell(R*.622)+e*R*.622+Y*(.094 if big else .062)
        a.box(q, (.049, .081, .018), 'steel', (e, t, F), .005)
        a.bolt(q+Y*.006, Y, .013)
    r = R*.621
    h = .085 if big else .059
    a.lathe(shell(r)+Y*h, F, [(-.014, r-.014), (-.014, r+.017),
            (-.006, r+.017), (-.005, r+.005), (.019, r+.005), (.019, r-.014),
            (-.014, r-.014)], 'steel', 80 if big else 52, False, False)
    for side in (-1, 1):
        e = polar(1.5+side*.44)
        q = e*R*.918+shell(R*.918)+Y*.064
        drift(a, q-e*.141, q+e*.079, .039, .024, Z, 'rime')
    if not big:
        for phi in (3.69, 4.15, 4.21):
            e = polar(phi)
            q = e*(R-.022)+d+Y*.082
            drift(a, q-Y*.063, q+Y*.041, .034, .027, e, 'rime')
        beard(a, polar(4.48)*(R-.012)+d+Y*.08, X, .126, .093, 7)

def reflector(big=True):
    """Parent every piece, including the weather, in the aperture frame.
    The fixed dish origin is its aperture. The tracking origin is the pivot.
    """
    R = (base.DISH_D if big else base.EAST_D)*.5
    d = F*(base.DISH_OFFSET if big else 0)
    if big: el = steer()
    else:
        el = obj('Fixed_dish', None, V(base.EAST_DISH))
        n = V(EAST_NORMAL).normalized()
        el.rotation_euler = (-asin(n.z), 0, atan2(n.x, -n.y))
        fixed_cradle(n)

    def shell(r):
        return d+Y*(R*.299*(1-r*r/(R*R)))
    suffix = SIDE[int(not big)]
    for tag, fn, args in [('Reflector', petals, (shell, R)), ('Edge', hoops, (d, R)),
                        ('Receiver', feedhead, (shell, R, d)), ('Glaze', rim_ice, (R, d)),
                        ('Rear_lugs', back_detail, (shell, R, d)), ('Thin_frost', skin_ice, (shell, R, d)),
                        ('Heater', tracking_marks, (shell, R, d))]:
        a = Batch(tag+'_'+suffix)
        fn(a, *args, big)
        a.mesh(parent=el)
    weather_layer = Batch('Windward_'+suffix)
    dish_weather(weather_layer,shell,R,d,big)
    weather_layer.mesh(parent=el)
    heater = Batch('Heater_bridge_'+suffix)
    feet = Batch('Heater_terminals_'+suffix)
    p,q = deicer_loop(heater, feet, R, d, big)
    feet.mesh(parent=el)
    jumper = heater.mesh(parent=el)
    sway_loop(jumper, p, q, .64 if big else .44, 2.7 if big else .4)


# ------ Sector arrays and pole-mounted transceivers

def clasp(a, p, x, y, z, w=.048):
    # Threaded saddle around an accessory rail with the two ears in front.
    bend = [p-x*w-y*.081, p-x*w+y*.011]
    for k in range(1, 9):
        angle = k*pi/8
        bend.append(p-x*w*cos(angle)+y*(w*sin(angle)+.011))
    bend.append(p+x*w-y*.081)
    a.tube(bend, .009, 'bright', 6)
    a.box(p-y*.044, (w*2+.044, .026, .047), 'steel', (x, y, z), .003)
    for sign in (-1, 1):
        a.rod(p+x*w*sign-y*.054, p+x*w*sign-y*.072, .017, 'galv', 6)
    STATS['threaded saddles'] += 1

def sector_collar(a, rear, x, y, h, j):
    for sign in (-1, 1):
        q = rear+Z*sign*(h*.307+.012)
        clasp(a, q, x, y, Z, .059)
        if j in (0, 2, 3):
            clasp(a, q+Z*(.099*sign), x, y, Z, .042)
            a.box(q+Z*.045*sign-y*.046, (.036, .031, .13), 'iron', (x, y, Z), .004)
    if j in (0, 3):
        # The pole electronics have a folded louvre on the side the lens sees.
        side = x if j == 0 else -x
        half = (.226 if j == 0 else .271)*.5
        c = rear+y*.154-Z*.029+side*(half+.004)
        a.box(c, (.017, .128, .239), 'frame', (x, y, Z), .004)
        for k in range(7):
            q = c+Z*(.026*(k-3))+side*.012
            bent = (j,k) in ((0,1),(0,2),(0,5),(3,2),(3,3),(3,6))
            r = Quaternion(x,radians((9 if k%2 else -8) if bent else 0))
            a.box(q, (.027, .117, .012), 'oxide' if bent and k==3 else 'galv',
                  (x, r@y, r@Z), .003)
        a.box(c+side*.009+Z*.104, (.008, .106, .022), 'tape', (x, y, Z), .002)

def adjustment(a, pos, d, v, u):
    # Pole-to-boom azimuth pivot. Four index lines on a shallow platen.
    a.lathe(pos, v, [(-.062, .076), (-.042, .077), (-.03, .067, 'bright'),
                    (.027, .067), (.034, .086, 'frame'), (.042, .087, 'galv'),
                    (.051, .064, 'iron')], 'steel', 18)
    for k in range(6):
        e = d*cos(k*tau/6)+u*sin(k*tau/6)
        a.rod(pos+e*.071+v*.04, pos+e*.071+v*.053, .01, 'brass' if k == 1 else 'bright', 6)
    a.box(pos+d*.219, (.101, .067, .05), 'steel', (d, u, v), .005)
    a.bolt(pos+d*.225+u*.032, u, .014)
    a.rod(pos+d*.161, pos+d*.189, .04, 'seal')

def oxide_run(a, head, x, y, extent, width, seed):
    """Tide mark, ochre stain and darker run from the screw centre.
    Flat strips penetrating the skin avoid a raised bead of 'paint'."""
    dice=random.Random(seed)
    for i, (ratio,offset,mat) in enumerate(((1.44,.0,'mustard'),(.81,.085,'primer'),(.23,-.75,'oxide'))):
        length=extent*(1,.86,.52)[i]
        w=width*ratio
        for k in range(12):
            t=k/11
            drift=(.0041*sin(t*9+seed)+dice.uniform(-.0019,.0019))*t
            c=head-Z*(length*t)+x*(width*offset+drift)-y*(.0016+.00065*i)
            left=w*((1.05-t)**1.3)*dice.uniform(.34,1.08)
            right=w*((1.05-t)**1.64)*dice.uniform(.28,1.06)
            row=a.verts([c-x*left,c+x*right,c+x*right+y*.004,c-x*left+y*.004])
            if k:a.join(row,prev,mat)
            else:a.face(row,mat)
            prev=row
        a.face(reversed(row),mat)
    STATS['orange corrosion streaks']+=1


def field_mark(a,p,x,y,j):
    # Field numbers painted from a tin stencil. Leave a small bridge
    # between the vertical stem and cross stroke of the four.
    m = 'graphite' if j==4 else 'ink'
    glyph = ([(.021,.07,-.049,-.021),(-.053,-.025,.010,-.025),
              (.039,-.025,.061,-.025),(.025,.07,.025,-.07)] if j==4 else
             [(-.046,.044,-.027,.068),(-.027,.068,.026,.068),(.026,.068,.043,.053),
              (.043,.053,.043,.025),(.043,.025,-.046,-.055),(-.046,-.064,.049,-.064)])
    for l,t,r,b in glyph:
        a.beam(p+x*l+Z*t,p+x*r+Z*b,.020,m,.018)
    a.box(p-Z*.097,(.109,.009,.013),'primer',(x,y,Z))


def panel_details(a,p,x,y,w,h,j):
    """Mouldings, repairs, clamp bleed and surveyed numbers. Five
    different service histories on adapters with a common rail pitch."""
    ax = x,y,Z
    face=p-y*.0815
    for sign in (-1,1):
        root=face+x*sign*(w*.5-.043)+Z*(h*.5-.044)
        length = ((.177,.331),(.263,.134),(.174,.295),(.319,.156),(.113,.268))[j][(1+sign)//2]
        oxide_run(a, root-y*.0009,x,y,length,.021 if sign==1 else .014,89+j*34+sign)
        a.rod(root+y*.002,root-y*.008,.017,'oxide' if (j+sign)%3 else 'galv',8)
        a.rod(root-y*.007,root-y*.013,.01,'steel',6)
    if j==0:
        # Two side ridges in the older resin layup and a strapped cover.
        for side in (-1,1):
            c=face+x*side*(w/2-.044)
            a.box(c+Z*.062,(.016,.014,h-.352),'ceramic',ax,.004)
        c=face+x*.024-Z*.125
        a.box(c,(.141,.009,.215),'tanwash',ax,.003)
        a.box(c-y*.005,(.119,.005,.195),'honey',ax)
        oxide_run(a,face+x*.035-Z*.191,x,y,.188,.019,57)
        for l in (0,.053):
            a.box(face+Z*(h*.28+l), (w-.046,.014,.019),'mustard',ax,.004)
    elif j==1:
        # A short yellowed radome fitted to the full size original tray.
        # The lower fifth is a vented weather box, with four folded fins.
        seam=face-Z*h*.3
        a.box(seam, (w+.006,.033,.037),'frame',ax,.006)
        a.box(seam-y*.011+Z*.009,(w,.024,.019),'aluminium',ax,.004)
        box=face-Z*(h*.396)
        a.box(box, (w-.014,.045,.212),'iron',ax,.008)
        a.box(box-y*.023, (w-.037,.016,.176),'frame',ax,.004)
        for k in range(4):
            tip=box+Z*(.038*k-.057)-y*.039
            plate=Quaternion(x,radians(14+(13 if k==2 else 0)))
            a.box(tip,(w-.075,.031,.017),'galv' if k!=1 else 'steel',
                  (x,plate@y,plate@Z),.003)
        field_mark(a,face+x*.017+Z*.092-y*.002,x,y,j)
    elif j==2:
        # Moulded raised shoulders and a pair of faded service bands.
        for side in (-1,1):
            a.box(face+x*side*(w/2-.051),(.041,.027,h-.23),'porcelain',ax,.009)
        for l in (.113,.142):
            a.box(p+Z*h*l,(w+.016,.179,.023),'ink' if l<.14 else 'galv',ax,.006)
        a.box(face+Z*.211-y*.018,(.142,.024,.106),'steel',ax,.006)
        a.box(face+Z*.211-y*.032,(.126,.008,.084),'hazard',ax)
        for u in (-1,1):
            a.rod(face+Z*.211-y*.031+x*.046*u,face+Z*.211-y*.042+x*.046*u,.012,'graphite',6)
        oxide_run(a,face+x*.049+Z*.165,x,y,.142,.016,61)
    elif j==3:
        # The rear pan catches the back light. Break up the reflection
        # with a pressed inspection cover and two offset fixing bars.
        c=p+y*.086+x*.061
        a.box(c, (.087,.017,h*.74),'slate',ax,.006)
        for i in range(6):
            a.box(c+Z*(i-2.5)*.126+y*.012, (.083,.015,.029),'iron' if i%3 else 'galv',ax,.004)
        for i in (-1,1):
            a.box(c+Z*i*.404+y*.015,(.085,.033,.034),'galv',ax,.003)
            a.bolt(c+Z*i*.404+y*.031,y,.013)
    else:
        # South pot is a newer replacement. Number and low tape patch.
        field_mark(a,face+x*.009+Z*.046-y*.003,x,y,j)
        for k,t in enumerate((-.18,-.165)):
            c=p+Z*(h*t)
            a.box(c,(w+.006,.174,.022),'ink' if k else 'aluminium',ax,.004)
        pad=face-x*.082-Z*.19
        a.box(pad-y*.016,(.055,.046,.088),'steel',ax,.006)
        a.bolt(pad-y*.039,-y,.014)
        oxide_run(a,face-x*.077-Z*.238,x,y,.138,.014,34)


def abandoned_mount(a, arm, foot, j):
    """Open clevis and a cut, taped-off feeder with a loose tail.
    The bracket remains on the cantilever after a radio was taken down."""
    s = 1 if j else -1
    side = X*s
    origin = arm.lerp(foot,.196 if j else .11)
    c = origin+F*.078+Z*(.025 if j else -.059)
    end = c+side*(.196 if j else .304)
    a.box(origin,(.125,.106,.119),'iron',b=.006)
    a.box(origin+F*.051,(.167,.021,.132),'galv',b=.004)
    for u in (-1,1):
        a.bolt(origin+F*.062+X*.056*u,F,.014)
    a.beam(c,end,.054,'steel',.062,.006)
    a.beam(c- Z*.046,end-Z*.046,.036,'galv',.029,.003)
    a.box(c,(.092,.072,.139),'iron',b=.008)
    for k in (-1,1):
        q = end+X*.062*k
        a.beam(q+Z*.029,q-Z*.124,.027,'galv',.052,.004)
        a.rod(q+Z*.006-F*.03,q+Z*.006+F*.04,.022,'oxide' if k==1 else 'bright',6)
        a.rod(q-Z*.089+F*.024,q-Z*.089+F*.033,.013,'seal',7)
    a.box(end,(.166,.054,.05),'bright',b=.005)
    a.rod(end-Z*.112-X*.092,end-Z*.112+X*.092,.01,'oxide',7)
    dice=random.Random(SEED+168+j)
    feathers(a,[end+X*dice.uniform(-.065,.066)+Z*.021 for _ in range(5)],-V(base.WIND),.064,.48,dice)
    b = Batch('Cut_lead_%d'%j)
    seat=c-Z*.024+F*.031
    b.rod(C,Z*.034,.031,'brass',8)
    b.rod(C,-Z*.065,.026,'seal',9)
    path=cubic(-Z*.047, -Z*.276+F*.067,
               -Z*.42+X*(.091 if j else -.127),-Z*(.273 if j else .343)+X*(.28 if j else .128),16)
    b.tube(path,.013,'cable')
    for n in (3,4,12,13,14):
        b.rod(path[n],path[n+1],.019, 'tape' if n in (3,12,14) else 'old',8)
    t=(path[-1]-path[-2]).normalized()
    b.rod(path[-1]-t*.021,path[-1]+t*.016,.016,'seal',8)
    b.rod(path[-1]+t*.016,path[-1]+t*.032,.011,'brass',8)
    ob=b.mesh(seat)
    def blow(v):
        weight=min(1,max(0.,(v.length-.06)/.34))**1.6
        return v+V((.123,.032,.067))*weight
    flex(ob,blow,[(f,.17+.73*gust(f,j)+.29*sin(.361*f+j)+.14*sin(.53*f+.89*j))
                  for f in range(-4,125,2)],'Gust')


def survey_marks(a, p, x, y, w, h, j):
    """Sector colour codes and one field repair with a pair of SS bands."""
    ax = x, y, Z
    tag = p-x*w*(.077, -.048, .126, .09, -.014)[j]-y*.0815-Z*h*(.337, .202, .259, .24, .339)[j]
    w0 = (.116,.153,.096,.099,.133)[j]
    r = Quaternion(y, radians((-.8, .65, -4, 1, .25)[j]))
    local = (r@x, y, r@Z)
    a.box(tag, (w0, .004, .079), 'frame', local)
    a.box(tag-y*.002, (w0-.013, .003, .061), ('pale','pale','hazard','old','pale')[j], local)
    for k, width in enumerate((.006, .013, .006, .004, .008)):
        a.box(tag+local[0]*((k-2)*.014)-y*.0042, (width, .003, .034), 'steel', local)
    if j in (1, 4):
        a.box(tag+local[2]*.058, (w0, .006, .024), 'tape' if j == 4 else 'oxide', local)
    if j in (0, 3):
        STATS['faded replacement panels'] += 1
        for h0 in (.28, .323):
            a.box(p-y*.083+Z*h0*h, (w-.054, .005, .019), 'ceramic', ax)
    if j == 2:
        # Newer cover, contrasting gloss and a small alignment mark.
        a.box(p+Z*h*.24-y*.082, (w-.055, .005, .009), 'old', ax)
        a.box(p+Z*h*.237-y*.087+x*.083, (.069, .013, .014), 'hazard', ax)
    if j == 0:
        for k, dz in enumerate((-.182, -.084)):
            r = Quaternion(y, radians(1.13-1.9*k))
            c = p+Z*dz
            for sign in (-1, 1):
                a.box(c+y*sign*.085, (w+.008, .011, .025), 'bright', (r@x, y, r@Z))
                b = c+sign*w*.5*(r@x)
                a.box(b, (.011, .177, .025), 'steel', (r@x, y, r@Z))
                if sign == 1:
                    a.box(b+x*.011, (.024, .048, .039), 'iron', (r@x, y, r@Z), .004)
                    a.bolt(b+x*.021, x, .011)
        a.box(p+Z*(-.133)-y*.083+x*.052, (.096, .006, .14), 'tanwash', ax, .003)
    if j == 4:
        for k in (0, 1, 2):
            a.box(p+Z*h*.28-y*.083+x*(.024*k-.044), (.014, .007, .061),
                  'oxide' if k != 2 else 'tape', (r@x, y, r@Z))

def radio(a, centre, x, y, w, h, colour, ports):
    """Remote transceiver. Deep fin extrusion, slide-in electronics cover
    and strain-relieved lower glands. +Y is towards its mounting pole."""
    STATS['remote radios'] += 1
    p = centre
    ax = x, y, Z
    a.box(p, (w, .172, h), colour, ax, .013)
    a.box(p+y*.083, (w+.019, .034, h+.012), 'steel', ax, .008)
    a.box(p-y*.085, (w-.019, .023, h-.013), 'frame', ax, .005)
    n = max(5, int(w/.03))
    for i in range(n):
        c = p+x*(i/(n-1)-.5)*(w-.05)-y*.121
        a.box(c, (.012, .066, h-.059), 'galv' if i%2 else 'aluminium', ax, .004)
        STATS['radio cooling fins'] += 1
    for side in (-1, 1):
        c = p+x*.497*w*side
        for sign in (-1, 1):
            a.box(c+Z*h*.35*sign, (.031, .193, .031), 'galv', ax, .004)
            a.bolt(c+Z*h*.35*sign-y*.096, -y, .012)
    for i in range(ports):
        c = p-Z*h*.5+x*(i-(ports-1)*.5)*.056
        a.lathe(c, -Z, [(-.009, .026), (.016, .026), (.024, .019, 'brass'), (.049, .016, 'seal')], 'steel', 8)
    for sign in (-1, 1):
        c = p-y*.104+Z*h*.419*sign
        a.box(c, (w+.024, .035, .041), colour, ax, .006)
    drift(a, p+Z*(h*.50)-x*w*.61, p+Z*(h*.51)+x*w*.54, .139, .047, steps = 17)
    drift(a, p-Z*(h*.41)-x*w*.5, p+Z*(h*.48)-x*w*.5, .089, .043, -x, 'rime', 15)
    beard(a, p-Z*(h*.49)-y*.083, x, w*.65, .098, 6)

def rear_equipment(a, p, x, y, h, j, i):
    # Back of NE sector and one pole-mounted retrofit on the upper west,
    # tucked between hinge stations.
    if j not in (0, 3): return
    rail = p+y*.255
    sign = 1 if j == 0 else -1
    centre = rail+y*.154-Z*.029
    x1 = -x
    y1 = -y
    w = .226 if j == 0 else .271
    length = h*.34
    radio(a, centre, x1, y1, w, length, 'iron' if j == 3 else 'old', 3)
    for f in (-1, 1):
        b = rail+Z*(length*.33*f-.03)
        a.lathe(b, Z, [(-.039, .049), (-.028, .054), (.028, .054), (.039, .049)], 'galv', 12)
        a.box(b+y*.058, (.141, .073, .076), 'steel', (x, y, Z), .006)
    p0 = centre-Z*(length*.5+.039)
    # One short jumper to the antenna, one power tail to a tower clamp.
    a.patch(p0+x1*.056, p+y*.056+Z*(-length*.45)+x*sign*.051, .158,
            'cable', .012, shift=x*sign*.166)
    a.patch(p0-x1*.056, chord(i, MOUNT_Z[j][0])+Y*.069, .243, 'cable', .012,
            shift = y*.141+Y*(.36 if j == 3 else .112))

def mounting_ears(a, q, x, y, sign, j, reach):
    z = Z
    ax = (x, y, z)
    a.lathe(q, Z, [(-.064, .051), (-.048, .057), (.049, .057), (.064, .051)], 'steel', 12)
    a.box(q-y*.042, (.151, .032, .139), 'galv', ax, .005)
    replaced = (j, sign) in ((0, -1), (3, 1), (4, -1))
    if replaced: STATS['replaced mounting ears'] += 1
    for index in (-1, 1):
        side = q-y*(.102+reach*.5)+x*index*.056
        a.box(side, (.019, .143+reach, .121 if sign == 1 else .094), 'iron' if not replaced else 'bright', ax, .004)
        a.bolt(side+x*index*.009, x*index, .023)
        if replaced:
            a.box(side+x*index*.012+Z*.031,(.009,.11,.018),'strap',ax)
            a.rod(side+x*index*.025,side+x*index*.036,.023,'brass',6)
    a.box(q-y*(.170+reach), (.183, .029, .166), 'frame', ax, .005)
    for k in range(2):
        a.bolt(q-y*(.155+reach)+x*(k*2-1)*.069, y, .012)
    drift(a, q+Z*.063, q-y*(.155+reach)+Z*.065, .067, .032)

def sector_body(a, p, x, y, w, h, m, j):
    ax = x, y, Z
    # Weather shell, split line and a powder coated cast backplate.
    a.box(p+y*.047, (w+.003, .073, h-.012), 'slate' if j==3 else 'galv', ax, .016)
    a.box(p+y*.025, (w+.007, .026, h-.025), 'seal', ax, .009)
    start = len(a.v)
    if j==1:
        a.box(p-y*.024+Z*h*.1,(w,.115,h*.80),'honey',ax,.029)
        a.box(p-y*.021-Z*h*.4,(w,.108,h*.20),'iron',ax,.009)
    else:
        a.box(p-y*.024,(w,.115,h),'pale' if j==2 else m, ax, .026)
    for k in range(start, len(a.v)):
        a.seep[k] = (.33 if (a.v[k][2]-p.z)>0 else .15)*(.47 if j in (1, 2) else 1.)
    for sign in (-1, 1):
        q = p+Z*sign*(h*.5-.04)
        a.box(q, (w+.004, .168, .082), 'old' if j in (1, 3) else 'fibreglass', ax, .015)
        a.box(q-Z*sign*.041, (w-.006, .16, .011), 'steel', ax, .004)
        for i in (-1, 1):
            a.bolt(q+x*i*(w*.5-.043)-y*.081, -y, .011)
        if sign>0:
            drift(a, q-x*w*.55+Z*.045, q+x*w*.495+Z*.042, .108, .077 if j == 0 else .052, steps=16)
            drift(a, q+y*.125+Z*.045, q-y*.081+Z*.043, .075, .037)

        else:
            beard(a, q-x*.047-Z*.049-y*.064, x, .117, .146 if j == 0 else .08, 7)
    for i in (-1, 1):
        q = p+x*i*(w*.5+.001)+y*.051
        for k in range(5):
            v = q+Z*(.392-.196*k)*h
            a.rod(v-x*i*.004, v+x*i*.009, .012, 'steel', 6)
        if i == 1: continue
        for low, high in ((-.48, -.27), (-.18, .04), (.21, .49)):
            v = p-x*(w*.5-.004)-y*.033
            drift(a, v+Z*low*h, v+Z*high*h, .067, .032, -x, 'rime', 18)
    panel_details(a,p,x,y,w,h,j)
    survey_marks(a, p, x, y, w, h, j)

def panel_arrays():
    for j, (xyz, az, w, h, i, m) in enumerate(PANELS):
        a = Batch('Sector_%02d'%j)
        p = V(xyz)
        rot = turn(az)
        x, y, z = [rot@v for v in AXES]
        sector_body(a, p, x, y, w, h, m, j)
        # Preset electrical sector plus a small mechanical downtilt. The
        # mounting pipes stay plumb. The upper ears bridge the larger gap.
        tip = radians(DOWNTILT[j])
        tilt = Quaternion(x, tip) @ Quaternion(y, radians((-4.1,.4,3.35,0,-.8)[j]))
        a.v = [tuple(p+tilt@(V(v)-p)) for v in a.v]
        rear_equipment(a, p, x, y, h, j, i)
        rear = p+y*.255
        sector_collar(a, rear, x, y, h, j)
        a.rod(rear-Z*(h*.47), rear+Z*(h*.514), .038, 'galv', 16)
        a.rod(rear+Z*h*.512, rear+Z*(h*.514+.017), .043, 'seal', 16)
        drift(a, rear+Z*(h*.514+.013)-x*.05, rear+Z*(h*.514+.013)+x*.046, .047, .032)
        for sign in (-1, 1):
            q = rear+Z*sign*h*.307
            dz = MOUNT_Z[j][int(sign>0)]-q.z
            anchor = a.arm(i, q, dz=dz)
            mounting_ears(a, q, x, y, sign, j, sin(tip)*sign*h*.307)
            if sign>0:
                drift(a, q+Z*.033, anchor+Z*.041, .051, .043)
        for sign in [-1, 1]:
            source = p+tilt@(x*sign*w*.258-Z*(h*.5-.001)+y*.012)
            a.rod(source+Z*.01, source-Z*.027, .038, 'steel', 12)
            target = chord(i, MOUNT_Z[j][0])+X*sign*.036-Y*.049
            if j == 0: target += Y*.123-X*.064
            if j == 3: target += Y*.122
            sag = .206+.013*j+sign*.041
            shift = -y*.045+x*sign*.102+(Y*.28-X*.073 if j == 0 else (Y*.287 if j == 3 else C))
            if (j,sign) in ((1,1),(2,-1)):
                dressed_loop('Sector_loop_%d'%j,source,target,sag+.06,shift,.016,
                             .19 if j==1 else 3.71,gain=.64)
            elif j == 4 and sign<0:
                dressed_loop('South_drop', source, target, sag+.084, shift, .015, 2.2, gain=.73)
            else:
                a.patch(source, target, sag, r=.013+.001*(j%3), shift=shift)
        a.mesh()


# ------ Enclosed microwave antenna

def abrasion(a, p, x, z, d, w, h):
    """Resin patch over a ragged oxidized chip."""
    STATS['patched radome chips'] += 1
    ring = [(x*cos(i*tau/13)*w+z*sin(i*tau/13)*h)*rng.uniform(.66, 1.15) for i in range(13)]
    for scale, t, c, m in [(1.19, .0, -x*.005, 'oxide'), (1, .004, C, 'old'), (.76, .008, x*.007, 'pale')]:
        bottom = a.verts(p+c+v*scale+d*(t-.007) for v in ring)
        top = a.verts(p+c+v*scale+d*(t+.003) for v in ring)
        a.join(bottom, top, m)
        a.face(top, m)
        a.face(reversed(bottom), m)

def radome():
    a = Batch('Backhaul')
    p = V(RADOME)
    d = V((.48, -1, .024)).normalized()
    x, z, d = axes(d)
    y = -d

    def spoke(phi): return x*cos(phi)+z*sin(phi)
    a.lathe(p, d, [(-.43, .075), (-.35, .112), (-.322, .231),
                 (-.252, .403), (-.25, .473, 'steel'), (-.238, .482, 'bright'),
                 (-.214, .479, 'galv'), (-.21, .468, 'seal'), (.143, .468, 'old'),
                 (.145, .482, 'steel'), (.163, .485, 'bright'), (.169, .476, 'seal'),
                 (.181, .481, 'seal'), (.193, .483, 'galv'), (.204, .473, 'bright'),
                 (.207, .448, 'frame'), (.197, .438, 'seal')], 'galv', 72)
    stretched_cover(a,p,x,z,d,spoke)
    for i in range(18):
        phi = tau*i/18
        e = spoke(phi)
        t = d.cross(e)
        q = p+e*.482
        a.box(q+d*.161, (.023, .041, .153), 'steel', (e, t, d), .005)
        a.box(q+d*.223-e*.019, (.053, .027, .012), 'galv', (e, t, d))
        a.bolt(q+d*.23-e*.023, d, .012)
        # rear lugs and spring-loaded draw hooks
        pos = q+y*.207
        a.box(pos, (.034, .047, .062), 'frame', (e, t, d), .006)
        a.tube([pos, pos+e*.012+d*.037, pos+e*.012+d*.23, q+d*.112], .007, 'bright')
        if i%2 == 0:
            a.rod(pos+e*.014+d*.087, pos+e*.014+d*.202, .014, 'steel')
        if i in (7, 9, 10):
            STATS['orange corrosion streaks'] += 1
            for index in (-1, 0, 1):
                pts = [p+y*(.209+index*.012-.006*sin(k*.66))+
                     spoke(phi+.037*k*(1. if index == 0 else .72))*.469 for k in range(11)]
                a.tube(pts, [.013*(1.-.079*k) for k in range(11)], 'oxide', 6)
    for phi in (.39, 1.19, 4.06, 5.91):
        q = p+d*.226+.335*spoke(phi)
        abrasion(a, q, x, z, d, rng.uniform(.048, .071), rng.uniform(.027, .044))
    # Sailcloth style radial darts just inside the clamps.
    for i in range(18):
        e = spoke((i+.51)*tau/18)
        a.rod(p+e*.431+d*.201, p+e*.343+d*.229, .008, 'old', 6, .001)
    # Faded service ID stencilled onto the fabric in two passes.
    marks = [(-.084, .035, -.053, .059), (-.053, .062, -.053, -.067),
           (-.081, -.064, -.029, -.064), (-.009, .055, .068, .055), (.064, .053, .005, -.069)]
    for x0, h0, x1, h1 in marks:
        q = p-x*.037-z*.076+d*.244
        a.beam(q+x*x0+z*h0, q+x*x1+z*h1, .021, 'ink', .013)
    a.box(p-x*.048-z*.181+d*.244, (.193, .013, .012), 'oxide', (x, y, z))
    for sign in (-1, 1):
        q = p-d*.323+z*.138*sign
        # Cheek plates at either end of the elevation axle.
        for side in (-1, 1):
            q1 = q+x*.081*side-d*.022
            a.box(q1, (.023, .173, .119), 'iron', (x, y, z), .005)
            a.bolt(q1-d*.064+x*.012*side, x*side, .018)
        anchor = a.arm(1, q, .077)
        a.rod(q-x*.101, q+x*.101, .056, 'steel')
        for s in [-1, 1]: a.bolt(q+x*s*.099, x*s, .026)
        if sign>0: drift(a, anchor+Z*.04, q+Z*.044, .066, .048)
    a.patch(p-d*.368, chord(1, p.z-.12)+X*.086, .41, shift=X*.21)
    a.patch(p-d*.394-z*.083, chord(1, p.z-.167)+X*.074+Y*.056, .32, 'iron', .02, shift=y*.12+X*.252)
    for low, high, h in [(1.09, 2.23, .079), (2.32, 3.24, .062)]:
        steps = int((high-low)*28)
        def rad(t): return spoke(low+(high-low)*t)
        for off, w in ((-.132, .16), (.08, .154), (.184, .073)):
            points = [p+d*off+rad(i/steps)*.478 for i in range(steps+1)]
            snow(a, points, w, h, rad, 'powder' if high<2.4 else 'rime', 10, rag=.26)
    def cloth(e,r):
        return p+e*r+d*(.237-.14*(r-.266) if r>.266 else .237+.027*(.266-r))
    loaded_skin(a,.42,cloth,d,spoke,2,1.66,3.56)
    dice=random.Random(122)
    for phi,depth in ((1.67,.087),(2.22,.133),(2.66,.154),(2.94,.11)):
        points=[p+spoke(phi+dice.uniform(-.137,.12))*.479+d*dice.uniform(-.12,.155) for _ in range(8)]
        feathers(a,points,-V(base.WIND),depth,.31,dice)
    for phi, depth in [(3.45, .162), (4.21, .203), (4.51, .101)]:
        e = spoke(phi)
        beard(a, p+d*.19+e*.481, d.cross(e), .174, depth, 10)
    a.mesh()


# ------ Flexible antennas, aerial arrays and grounding

def tag_pose(f):
    """Integrate a fixed-length, tapering jacket strip along its tangent.
    Phase lag grows toward the torn edge. The base is fixed to the gland."""
    pts = []
    p = C.copy()
    for k in range(TAG_STEPS+1):
        u = k/TAG_STEPS
        t = f-u*3.2
        g = gust(t, 1.3)
        v = sin(t*.529)+.43*sin(t*.873+.32)+.2*cos(t*.213)
        phi = .45+.72*g+u*.23+(.27+.12*u)*v+.09*sin(t*1.43)
        yaw = .12+.23*sin(t*.401+1.2)+.084*sin(f*.89-u*2.2)
        d = V((cos(yaw)*sin(phi), sin(yaw)*sin(phi), -cos(phi))).normalized()
        w = d.cross(Y).normalized()
        w = Quaternion(d, .52+u*(.54*sin(.5*t+2.7)+.83*sin(.286*t)+.43))@w
        normal = d.cross(w)
        if k: p += d*(TAG_L/TAG_STEPS)
        for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            rag = -.014 if s1 == 1 and k == TAG_STEPS else 0
            pts.append(tuple(p+w*(.023*s1*(1-.22*u))+normal*.0018*s2+d*rag))
    return pts

def tie_tail(p):
    a = Batch('Loose_binder')
    verts = tag_pose(0)
    a.v.extend(verts)
    for i in range(TAG_STEPS):
        a.join(range(4*i, 4*i+4), range(4*i+4, 4*i+8),
               'old' if i in (3, 4, 14) else 'strap', True)
    a.face([3, 2, 1, 0], 'strap')
    a.face(range(len(a.v)-4, len(a.v)), 'strap')
    o = a.mesh(p)
    o.shape_key_add(name='RIG_Calm')
    keys = o.data.shape_keys
    keys.name = 'RIG_Tag_poses'
    # Linear interpolation between sampled poses. No runtime simulation.
    for f in range(0, 123, 2):
        key = o.shape_key_add(name='RIG_f%03d'%f, from_mix=False)
        key.data.foreach_set('co', [x for v in tag_pose(f) for x in v])
        animate(key, 'value', ((f-2, 0), (f, 1), (f+2, 0)))
    for curve in keys.animation_data.action.fcurves:
        for point in curve.keyframe_points: point.interpolation = 'LINEAR'

def beam_flex(o, p, d, length, j):
    coef = []
    for f in range(-3, 125):
        g = gust(f, .4+1.4*j)
        v = (.26+.29*g)*sin((.622+j*.21)*f+3*j)+.19*sin(f*.95+j*.8)
        coef.append((f, .16+.45*g+v))

    def offset(v):
        t = max(0, ((v-p).dot(d)-.36)/(length-.36))
        return v+(Y*(.041 if j == 0 else -.02)-Z*.032)*t**1.93
    flex(o, offset, coef, 'Boom')

def cable_knot(a, p):
    a.rod(p-Z*.094, p-Z*.052, .032, 'strap', 12)
    a.box(p-Z*.083+X*.032, (.021, .056, .052), 'steel', b = .004)
    a.bolt(p+X*.039-Z*.081, X, .01)
    tie_tail(p-Z*.099+X*.029)

def dipole(a, q, d, v, h, j):
    # Driven element. Folded back both ends with an insulated terminal block.
    r = .039 if j else .047
    u = v.cross(d)
    x = q-d*r
    a.box(q+u*.043, (r*2.5, .131, .088), 'frame', (d, u, v), .01)
    a.box(q+u*.098, (r*2.3, .032, .09), 'iron', (d, u, v), .005)
    for sign in (-1, 1):
        a.bolt(q+u*.113+v*sign*.028, u, .012)
    path = [x+v*.053]
    for s in [1, -1]:
        for k in range(9):
            theta = k*pi/8
            path.append(q+s*(v*(h-r+r*sin(theta))-d*r*cos(theta))+u*.032)
    path.append(x-v*.053)
    a.tube(path, .013, 'aluminium', 9)
    drift(a, q-v*h*.81-d*.042, q+v*h*.92-d*.043, .012, .014, -d, 'rime', 13)
    a.rod(q+u*.088-v*.04, q+u*.088-v*.084, .023, 'brass', 8)
    a.tube(cubic(q+u*.088-v*.09, q+u*.105-v*.258, q-d*.186-v*.251, q-d*.15-v*.026), .013, 'cable')
    drift(a, q+u*.021+v*.071, q+u*.104+v*.053, .058, .039)

def director_backplane(a, p, d, u, v, j):
    """Folded grid behind the lower dipole. The upper antenna has a
    narrow twin reflector and a split clamp for the match box instead."""
    baseplate = p-d*(.073 if j else .064)
    sides = (-1, 1) if j else (1,)
    for sign in sides:
        wing = u*sign*(.23 if j else .177) + d*(.146 if j else -.043)
        for end in (-1,1):
            q = baseplate + v*(.189 if j else .147)*end
            a.beam(q+d*.042, q+wing, .027, 'galv', .021, .003)
            a.beam(p+v*end*.051, q+wing*.68, .016, 'steel')
            a.rod(q+d*.018, q+d*.094, .026, 'iron', 8)
        count = 3 if j else 1
        for i in range(count):
            root = baseplate + wing * ((i+1)/count)
            height = (.342 if j else .388)+.006*cos(i+sign)
            top = root+v*height
            bottom = root-v*height
            a.rod(bottom, top, .011 if j else .014, 'galv' if i==1 else 'aluminium', 8)
            for k in (-1,1):
                c = root+v*k*(.189 if j else .147)
                a.rod(c-v*.026, c+v*.026, .019, 'frame', 7)
                a.rod(root+v*k*(height-.027), root+v*k*(height+.003),
                      .016, 'tape' if (sign==1 and i==2) else 'seal', 7)
            if i == 2 or not j:
                a.tube([top-v*.162-X*.012, top-X*.012, top+Z*.024-X*.02],
                       [.005,.026,.006], 'powder', 7)
    # Drip loop on the outside face below the driven element.
    side = u if j else -u
    root = p+side*.075-v*.021
    tip = p+d*.286+side*.049-v*.031
    a.box(root, (.116, .069, .114), 'frame', (d,u,v), .009)
    a.box(root+side*.036, (.096,.015,.092), 'aluminium', (d,u,v), .004)
    a.box(root+side*.046, (.074,.007,.026), 'hazard' if j else 'oxide', (d,u,v))
    a.box(tip, (.083, .075, .061), 'iron', (d,u,v), .007)
    path = cubic(root, root+side*.13-v*.455, tip-v*.54+side*.123-d*.044, tip, 17)
    a.tube(path,.013,'cable')
    for k in (1, 15):
        t = (path[k+1]-path[k-1]).normalized()
        a.rod(path[k]-t*.031,path[k]+t*.031,.025, 'brass' if k==1 else 'seal', 8)
    for k in (5,6,7):
        a.rod(path[k],path[k+1],.018,'old' if k==6 else 'tape',8)


def director_wear(a, d, u, v, q, h, k, j):
    """Bent rods, a couple of salvaged mounting blocks and wind crust.
    Fixed to the same mesh as the vibrating arm."""
    side = u if j else -u
    if (k+j)%3==0 or k==2:
        shoe = q+side*.023
        a.box(shoe, (.053, .037, .071), 'steel' if k!=6 else 'brass', (d,u,v), .005)
        a.rod(shoe+side*.012,shoe+side*.029,.014,'bright',6)
    if (j,k) in ((0,3),(0,7),(0,8),(0,10),(1,4),(1,5)):
        for n in range(2):
            b = q+v*h*(.39+.09*sin(k)+n*.23)-X*.01
            a.tube([b-v*.063, b-v*.008-X*.005, b+v*.035-X*.018,b+v*.064],
                   [.006,.026,.018,.004], 'rime' if n else 'powder', 6)
        dice = random.Random(17+k+13*j)
        roots = [q+v*h*dice.uniform(.41,.79)-X*.008 for i in range(5)]
        feathers(a, roots, -V(base.WIND),.071,.44,dice)
        a.rod(q-v*.105,q-v*.147,.016,'oxide' if k%2 else 'seal',7)
    if (j,k) in ((1,3),(1,8),(0,5),(0,9)):
        b = q-v*(h-.008)
        a.tube([b+v*.024,b,b-Z*.046-X*.009,b-Z*(.091+.026*sin(k))],
               [.021,.019,.013,.002],'ice',6)
    if k in ((3,7,11) if not j else (4,9)):
        a.rod(q-v*.063,q-v*.09,.022,'tape' if k%2 else 'hazard',7)
    if (j,k) in ((0,7),(1,5)):
        # Swaged ferrule over a replacement section.
        a.rod(q+v*h*.45, q+v*h*.72,.022,'bright',8)
        a.rod(q+v*h*.52, q+v*h*.59,.023,'seal',8)


def service_strut(a, tip, p, q, t, k, big):
    """Second, heater-side loom. Two strain relief bends and a little
    service slack leave sky between the wire and its stay."""
    side = t if big else -t
    start = tip+(F*.184+Z*.079)*k
    gland = p+(side*.041+F*.045)*k
    u = (p-q).normalized()
    off = (side*.051+F*.012)*k
    mid = q.lerp(p,.228)+off
    end = q.lerp(p,.803)+off
    harness = cubic(start, start+(Z*.156+F*.018)*k, mid+Z*.106*k-u*.04*k, mid, 10)
    harness += cubic(mid, mid+u*.172+side*.03, end-u*.175+side*.046, end, 10)[1:]
    harness += cubic(end, end+u*.068*k, gland+F*.082*k, gland, 6)[1:]
    a.tube(harness, .013*k,'seal',8)
    a.rod(start-Z*.012*k, start+Z*.053*k, .029*k, 'brass', 8)
    for v in (mid,end):
        c = v-off*.48
        a.box(c,(.105*k,.046*k,.024*k),'bright',(side,u.cross(side),u),.004)
        a.rod(v-u*.027*k,v+u*.028*k,.018*k,'iron',7)
    a.rod(gland-F*.049*k,gland+F*.03*k,.023*k,'brass',8)
    for j in (6,7,8,16,17):
        a.rod(harness[j], harness[j+1], .019*k,
              'strap' if j in (6,8,16) else 'pale',8)
    # Ferrule clamps and two narrow salt bands on the horn.
    for depth in (.155,.193):
        a.rod(tip+F*depth*k,tip+F*(depth+.013)*k,.098*k,'bright',20)


def deicer_loop(a, feet, R, d, big):
    """Short flexible jumper between the two lower rim heater sections."""
    for index, phi in enumerate((4.14,4.82) if big else (4.39,5.05)):
        e = polar(phi)
        t = F.cross(e)
        b = d+e*(R+.024)+Y*.048
        feet.box(b, (.098,.131,.122), 'frame', (e,t,F), .01)
        feet.box(b+e*.049, (.021,.139,.119), 'iron' if index else 'galv', (e,t,F), .005)
        for sign in (-1,1):
            feet.bolt(b+e*.059+t*sign*.047,e,.014)
        if not index: p = b+e*.063
        else: q = b+e*.063
    down = (.271 if big else .183)
    path = cubic(p,p-Z*down-X*.015+F*.135,q-Z*down+F*.053-X*.021,q,20)
    a.tube(path,.015 if big else .012,'cable')
    for w,x in ((p,path[1]),(q,path[-2])):
        a.lathe(w,x-w,[(-.013,.033),(.019,.034,'brass'),(.031,.025),
                      (.059,.024),(.073,.019,'seal')],'graphite',8)
    for j in (5,6,7,14):
        a.rod(path[j],path[j+1],.019, 'tape' if j in (5,7) else 'old', 8)
    return p,q


def yagis():
    for j, (xyz, dr, length, i) in enumerate(YAGIS):
        a = Batch('Yagi_%02d'%j)
        p = V(xyz)
        d = V(dr).normalized()
        anchor = a.arm(i, p, .058)
        v = Quaternion(d, radians(9 if not j else -29))@(Z-d*d.z).normalized()
        u = v.cross(d)
        a.box(p+d*(length*.5-.037), (.048, .045, length+.087), 'galv', (u, v, d), .004)
        a.box(p+d*length, (.056, .056, .047), 'seal', (u, v, d), .004)
        a.rod(p-v*.142, p+v*.124, .044, 'iron')
        adjustment(a, p, d, v, u)
        # Foot adjustment and plumb stop.
        a.bolt(p+v*.119, v, .022)
        a.rod(anchor-Z*.16, p+d*.34-v*.036, .018, 'steel')
        a.box(p+d*.34, (.082, .076, .061), 'frame', (u, v, d), .003)
        a.bolt(p+d*.34+u*.039, u, .018)
        a.box(p+u*.038, (.148, .119, .043), 'steel', (d, v, -u), .006)
        director_backplane(a, p, d, u, v, j)
        n = YAGI_ELEMENTS[j]
        for k in range(n):
            fraction = (k/(n-1))**1.1
            q = p+d*(length-.055)*fraction
            h = (.375 if j == 0 else .327)-(.114 if j == 0 else .088)*sqrt(fraction)
            if k == 1:
                dipole(a, q, d, v, h, j)
                continue
            # The upper rods face the worst icing. One has taken a strike.
            v0 = v
            angle = {(0, 6): -6.4, (0,10): 9.9, (1, 3): 5.3, (1,8): -12.3}.get((j,k),sin(k*4.67+j)*1.35)
            v = Quaternion(u, radians(angle))@v
            director_wear(a,d,u,v,q,h,k,j)
            snapped = (j==1 and k==7)
            if snapped:
                a.rod(q-v*h,q+v*.102,.0125,'aluminium',8)
                a.rod(q+v*.084,q+v*.114,.014,'oxide',7,.009)
            else:
                a.rod(q-v*h, q+v*h, .0125 if k>0 else .0165, 'aluminium', 9)
            a.rod(q-v*.039, q+v*.039, .027, 'frame', 9)
            a.rod(q+u*.017, q+u*.031, .012, 'bright', 6)
            for sign in (-1, 1):
                collar = q+v*.037*sign
                a.rod(collar, collar+v*.012*sign, .019, 'iron' if j == 0 else 'steel', 8)
            for sign in (1, -1):
                if snapped and sign==1: continue
                a.rod(q+v*sign*(h-.025), q+v*sign*(h+.001), .015,
                      'oxide' if k == 0 else 'seal', 7)
            if rng.random()>.49 and not snapped:
                start = rng.uniform(.09, .47)
                drift(a, q-X*.011+v*start*h, q-X*.011+v*h*.97, .011,
                      rng.uniform(.009, .022), -X, 'rime', 11)
            if k in (0, 2, 6, 9):
                drift(a, q+v*(h-.006)-d*.023, q+v*h+d*.024, .016, .019)
            v = v0
        # Balun shield, service clamp and the grounded end of the dipole.
        shoe = p+d*.275-v*.061+u*.034
        a.box(shoe, (.092, .065, .087), 'iron', (d, u, v), .007)
        a.rod(shoe+u*.031, shoe+u*.045, .027, 'galv', 10)
        a.bolt(shoe+u*.045, u, .013)
        a.tube(cubic(shoe-v*.048, shoe-v*.169, p+d*.081-v*.156, p+d*.089-v*.013), .009, 'oxide', 7)
        a.box(p+d*.087, (.029, .072, .07), 'aluminium', (d, u, v), .004)
        for l, r in ((-.02, .234), (.34, .7), (.76, .992)):
            drift(a, p+Z*.022+d*length*l, p+Z*.022+d*length*r, .032, .023, steps=18)
        a.patch(p+d*.12-v*.021, chord(i, p.z-.063), .243+.032*j, shift=F*.088)
        a.patch(p-v*.135, anchor, .25, 'iron', r=.01, shift=Y*.057)
        beard(a, p-v*.136, d, .091, .099, 6)
        o = a.mesh()
        beam_flex(o, p, d, length, j)

def finials():
    a = Batch('Copper_air_terminals')
    for index, ch in enumerate((0, 2)):
        p = chord(ch, base.MAST_Z)
        height = FINIAL_H[index]
        a.lathe(p, Z, [(-.08, .048), (.038, .048), (.055, .028), (.135, .028),
                     (.149, .019, 'brass'), (height-.164, .012, 'brass'), (height-.143, .025),
                     (height-.116, .025), (height-.111, .015), (height, .002, 'brass')], 'galv', 12)
        a.tube(cubic(p+Z*.067, p+Y*.133, p+Y*.079-Z*.041, p+Y*.059-Z*.115), .012, 'brass')
        for j in range(2):
            a.box(p+Z*(-.04+.116*j), (.115, .129, .027), 'steel', b = .003)
            a.bolt(p+Z*(-.04+.116*j)+F*.062, F, .015)
        drift(a, p-X*.013+Z*.143, p-X*.013+Z*(height-.12), .012, .022, -X, 'rime', 14)
    a.mesh()

def whip_curve(j, l, t):
    kink = (.075, -.044, .0)[j]*max(0, t-.88)/.12
    return V((kink+(.033-.016*j)*t*t, .023*sin(t*4+j)*t, l*t))

def whip_hardware(a,j,l):
    """Different generations of splice, matching coil and UV hood.
    The light crust is modelled around the same bent axis as the rod."""
    colours=('brick','hazard','primer')
    axis=lambda t:whip_curve(j,l,t)
    start=(.396,.535,.31)[j]
    if j!=1:
        # Centre loaded. The turns run off under the spacer at both ends.
        a.rod(axis(start-.02),axis(start+.12),.023,'graphite',10)
        pts=[]
        for i in range(65):
            t=start+i*.00152
            pts.append(axis(t)+.03*(X*cos(.627*i)+Y*sin(.627*i)))
        a.tube(pts,.0058,'brass' if not j else 'bright',5)
        for t in (start-.016,start+.101):
            a.rod(axis(t),axis(t+.018),.033,'old' if j else 'galv',8)
    else:
        a.lathe(axis(start),axis(start+.1)-axis(start),[(-.061,.019),(-.049,.031),
                (-.021,.03,'slate'),(-.012,.036),(.056,.036,'petrol'),(.074,.024,'steel')],'seal',8)
        for t in (.01,.033):
            a.rod(axis(start+t),axis(start+t+.006),.038,'aluminium',8)
    a.rod(axis(.923),axis(.98),.016, colours[j],8)
    a.rod(axis(.977),axis(1),.019, 'seal',8)
    a.rod(axis(.865),axis(.89),.016,'galv',8)
    dice=random.Random(775+j)
    for t in ((.73,.83) if not j else (.76,) if j==1 else (.68,.812)):
        roots=[axis(t+dice.uniform(-.036,.029))-X*.009 for n in range(6)]
        feathers(a,roots,-V(base.WIND),dice.uniform(.041,.073),.67,dice)
    # Hinge crimp catches light on the otherwise black tip.
    a.rod(axis(.994),axis(1)+Z*.015,.022,'bright',8,.014)


def whips():
    for j, (xyz, l, i) in enumerate(WHIPS):
        p = V(xyz)
        a = Batch('Whip_base_%02d'%j)
        foot = a.arm(i, p, .052)
        if j in (0,2): abandoned_mount(a, p, foot, j)
        a.rod(p-Z*.033, p-Z*.11, .026, 'galv')
        clasp(a, p, X, Y, Z)
        if j == 2:
            toward = (p-foot).normalized()
            across = Z.cross(toward)
            c = foot.lerp(p, .452)
            a.box(c, (.196, .086, .073), 'iron', (toward, across, Z), .004)
            for s in (-1, 1):
                a.box(c+toward*.074*s, (.017, .103, .084), 'aluminium', (toward, across, Z), .003)
                a.bolt(c+toward*.074*s-across*.052, -across, .013)
            a.box(c-across*.044, (.11, .005, .039), 'old', (toward, across, Z), .002)
        a.lathe(p, Z, [(-.06, .048), (.032, .048), (.04, .058, 'bright'), (.053, .057),
                      (.068, .04, 'steel'), (.103, .039), (.124, .025, 'brass')], 'seal', 14)
        if j == 2:
            cable_knot(a, p)
            dressed_loop('East_drop', p-Z*.092, foot-Z*.019, .276, Y*.108, .014, 2.4, gain=.81)
        else:
            a.patch(p-Z*.1, foot, .19+.047*j, shift=Y*.136)
        if j>0:
            brace = foot-Z*.135
            a.rod(brace, p.lerp(foot, .25), .016, 'steel')
            a.box(brace, (.155, .161, .064), 'galv', b = .007)
            a.bolt(brace+F*.079, F, .017)
        q = p+Z*.043-X*.041
        drift(a, q-Z*.07, q+Z*.071, .041, .031, -X, 'rime')
        drift(a, foot+Z*.025, p+Z*.022, .034, .039)
        beard(a, p.lerp(foot, .1)-Z*.023, X, .078, .103, 6)
        a.mesh()
        a = Batch('Whip_%02d'%j)
        a.tube([whip_curve(j, l, i/30.) for i in range(31)],
               [.018-i/30.*.008 for i in range(31)], 'bright', 8)
        # Spring winding seen above the insulator. The lower turn is seated
        # and the top moves with the keyed spring rather than the steel arm.
        a.tube([Z*(.117+i*.00139)+.023*(X*cos(i*.68)+Y*sin(i*.68))
                for i in range(62)], .005, 'brass' if j == 1 else 'galv', 6)
        for t in (.16, .52, .93, 1.0):
            h = whip_curve(j, l, t)
            a.rod(h-Z*.023, h+Z*.006, .021 if t<.6 else .012,
                  'tape' if t == .93 and j == 1 else 'seal')
        a.rod(Z*.118, Z*.202, .020, 'graphite', 10)
        for t in (.19, .68):
            pts = [whip_curve(j, l, t+i*.017)-X*.011 for i in range(rng.randint(8, 14))]
            snow(a, pts, .009, .014, -X, 'rime', 6, rag=.35)
        whip_hardware(a,j,l)
        o = a.mesh(p)
        # Flex increases toward the tip. Different elastic periods and travel
        # times through the array. Positions at the clamp stay fixed.
        values = []
        for f in range(-4, 127, 2):
            g = gust(f, j*1.2)
            v = .24+.52*g+(.26+.165*g)*sin(f*(.306+j*.061)+j*1.614)+.117*sin(.757*f+j)
            values.append((f, v+.095*sin(.89*f+.74*j)))
        travel=(.252,.237,.216)[j]
        def bend(v):
            t = max(0, (v.z-.108)/(l-.108))
            return v+V((travel*t**2, .055*t**2, 0))
        flex(o, bend, values, 'Spring')
        # Arc-length compensation for a quadratically bowed spring,
        # proportional to the square of the deflection, in either direction.
        def shorten(v):
            t=max(0,(v.z-.108)/(l-.108))
            return v-Z*((travel**2+.055**2)*.667/(l-.108)*t**3)
        flex(o,shorten,[(f,min(1.49,g*g)) for f,g in values],'Foreshorten')
        def cross(v):
            t = max(0, (v.z-.105)/(l-.105))
            return v+V((.022, .081, 0))*t**2
        flex(o, cross, [(f, .57*sin(.37*f+2*j)+.11*cos(f)) for f, _ in values], 'Torsion')


# ------ Package entry point

def build():
    """Assemble only outboard equipment. STATS counts parts inside batches.
    No handlers or runtime Python are required. Animation lives on the two
    nested pivots, material sockets, lights and relative mesh shape keys.
    """
    global coll, mats, rng, ice_rng
    coll = bpy.data.collections.new('RIG')
    bpy.context.scene.collection.children.link(coll)
    STATS.clear()
    mats = {}
    rng = random.Random(SEED)
    ice_rng = random.Random(ICE_SEED)
    palette()
    beacons()
    reflector()
    reflector(False)
    finials()
    panel_arrays()
    radome()
    yagis()
    whips()
