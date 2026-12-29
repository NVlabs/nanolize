"""Flight 376, E. Position lights and outboard enamel on the common flex cage.

The Tip, NavSeat and Nav objects belong to the shared airframe. Keep those anchors
and the original animated Principled emitters. All other parts live in TIP.
Aircraft coordinates in metres except for the lamp profiles, in millimetres.

For an adjusted S5 mount, inspect the exposed part of the pressed glass at
the low point (f22) and over the lift (f57). The cover represents thin-wall
absorption in one pass. The emission sockets and light levels belong to base.
The lacquer wear follows the bent sheet through the TIP_ mesh attributes.
"""
from math import cos, sin, sqrt, pi, tau, exp, hypot
import random

import bpy
from mathutils import Vector

import base
import shared


SIDES = (('Port', -1), ('Starboard', 1))
STATIONS = tuple(s for s in base.SECTION if s > base.TIP_START)
GLASS_STEPS = 96
FLAT_RADIUS = .352
FLAT_SLOPE = {'Port': .095, 'Starboard': .271}
SCATTER = {'Port': .049, 'Starboard': .018}
STUD_STEPS = 32
SCREWS = ((-84.0, 19.5), (-84.0, -19.5), (84.0, 19.5), (84.0, -19.5))
BURNISHED = {('Port', 0), ('Port', 2), ('Starboard', 3)}
SEED = 376518
PITS = 9
NICKS = ((11.834, .127), (12.647, .108))
PORT_NICKS = ((11.828, .414), (12.598, .343))
MM = .001
CORE_OFFSET = {'Port': (-4.2, 12.4), 'Starboard': (-4.2, 9.7)}
CORE_STEPS, COVER_STEPS, PRESS_FLUTES = 16, 25, 18

# The span coordinates of the control hinge and the first row come from the
# neighbouring Ogive. The first 81 vertices must coincide on both surfaces.
INBOARD_STEPS, OUTBOARD_STEPS = 80, 18
TURN_STEPS = 4
END = shared.SPAN/2
RETURN = base.STRIP
CLOSE = base.TIP_START
LE, TE, Z = base.LE, shared._wing_te, base.Z
SECTION_STEPS = (8, 22, 24, 25)
# Slight depressions over the rib lands, followed by the curved faces of
# the last two skins. Station, x aft of nose, half-widths, draw in mm.
DRAW = ((11.870, 44.305, .018, .120, .294),
        (11.912, 44.329, .019, .097, -.088),
        (12.270, 45.307, .017, .191, .265),
        (12.411, 45.716, .033, .098, .224),
        (12.454, 46.056, .026, .092, -.286))

# The last few visible fixings are pressed through the sheet at the ends
# of the transverse joins. Only the edge of a head should take a glint.
IMPRESSIONS = ((-.026, .657), (.024, .653), (-.024, .656),
               (.024, .660), (-.038, .658), (-.024, .499))
HEAD_STEPS = 32
LANDS = tuple((STATIONS[j//2]+ds, LE(STATIONS[j//2]+ds)+du)
              for j, (ds,du) in enumerate(IMPRESSIONS))
# The outboard side of the splice, from the back of the detachable nose
# to the elevon clearance. The last head sits just short of the hinge.
SPLICE = ((11.765, 43.892), (11.764, 44.088), (11.762, 44.276),
          (11.763, 44.474))
COAT_RELIEF = .00045

# E_Flex rises 100 mm per unit at full span. Keep the pressure changes common
# to both sides with a small differential. The two bending frequencies are the
# ones recorded in the flight planning notes. Times refer only to C2, so the
# track across the S4/S5 edit is continuous.
BEND_HZ = (3., 5.)
# Peak time, characteristic width in seconds, amplitude, lateral component.
LOADS = ((-6.27, .83, .23, .024), (-5.18, .85, -.335, -.032),
         (-3.48, .79, .531, -.018), (-2.18, 1.12, -.407, .039),
         (-.86, .59, .103, .025), (.34, .81, .225, -.014),
         # Hold the lift against the tilt of the mount until bar 36.
         (2.72, .73, -.326, .018), (4.075, .618, .445, -.014),
         (5.22, .76, -.096, -.012), (6.06, 1.15, .049, .019))


def _host(side, kind):
    return bpy.data.objects[base.JET + '.' + side + '.' + kind]


def _geometry(label, verts, faces, materials, indices=None, anchor=None, smooth=True):
    """Install aircraft-space geometry. Keep the original rod mounts on the jet."""
    if anchor is None:
        name = 'TIP_' + label
        mesh = bpy.data.meshes.new(name)
        obj = bpy.data.objects.new(name, mesh)
        bpy.data.collections['TIP'].objects.link(obj)
        obj.parent = base.jet()
    else:
        obj = anchor
        mesh = obj.data
        mesh.clear_geometry()
        mesh.materials.clear()
        if obj.location.length_squared > 0:
            to_local = obj.matrix_basis.inverted()
            verts = [to_local @ Vector(p) for p in verts]
    mesh.from_pydata(verts, [], faces)
    for mat in materials:
        mesh.materials.append(mat)
    if indices is not None:
        mesh.polygons.foreach_set('material_index', indices)
    if smooth:
        mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.update()
    return base.flex(obj)


def _mat(name, color, metallic, rough, coat=0.):
    mat = bpy.data.materials.new('TIP_' + name)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get('Principled BSDF')
    mat.diffuse_color = (*color, 1)
    p.inputs['Base Color'].default_value = mat.diffuse_color
    p.inputs['Metallic'].default_value = metallic
    p.inputs['Roughness'].default_value = rough
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = .085
    return mat


def _finishes():
    return dict(
        jacket=_mat('FerruleEnamel', (.773, .769, .707), .095, .288, .53),
        mist=_mat('ThinReturn', (.772,.765,.709), .068, .284, .53),
        baked=_mat('Backplate', (.658,.655,.606), .14, .282, .4),
        seat=_mat('SatinRR58', (.64, .65, .654), .32, .395, .08),
        lip=_mat('BrightTurn', (.59, .59, .56), .87, .20, .10),
        swage=_mat('SpunShoulder', (.674, .662, .632), .62, .29, .29),
        well=_mat('BackOfCup', (.071, .066, .061), .65, .34),
        joint=_mat('HingeEdge', (.323, .32, .295), .18, .355, .15),
        seal=_mat('Seal', (.038, .037, .042), .07, .52),
        aged=_mat('GreySeal', (.084, .078, .069), .09, .61),
        mirror=_mat('SilverReflector', (.66, .67, .67), .94, .16),
        screw=_mat('Cadmium', (.39, .38, .34), .74, .35),
        slot=_mat('DriverSeat', (.11, .103, .095), .52, .45),
        tool=_mat('ToolPolish', (.68, .69, .65), .84, .155),
        paint=base.skin('TIP'),
        seam=bpy.data.materials['E_Port_seam'],
        bed=_mat('RecessedMastic', (.204, .215, .217), .16, .43),
        filled=_mat('SealantTouchedIn', (.585, .566, .508), .124, .36, .29),
        nick=_mat('BluntedPrimer', (.379, .331, .246), .31, .43),
        grit=_mat('ColdPit', (.285, .283, .269), .36, .36),
    )


class _Lamp:
    """Local T along the rolled lip, H up, B out across the sweep."""
    def __init__(self, side, sign):
        self.side, self.sign = side, sign
        self.c = Vector((base.NAV[0], sign * base.NAV_S, base.NAV[2]))
        lo, hi = base.port(base.NAV_S - .002), base.port(base.NAV_S + .002)
        d = hi - lo
        self.t = Vector((d.x, -sign*d.y, d.z)) * (MM / hypot(d.x, d.y))
        self.b = Vector((-abs(self.t.y), sign*self.t.x, 0.))
        self.h = Vector((0., 0., MM))

    def point(self, t, h, b):
        return self.c + self.t*t + self.h*h + self.b*b

    def turn(self, name, rings, materials, n=GLASS_STEPS, anchor=None,
             offset=(0, 0), cap=False, wrap=False, form=None):
        """Rings give radii T and H, depth B, finish index and optional H offset.
        Use cap=True for both ends, cap='front' for the crown of the glass.
        """
        v, f, ids = [], [], []
        for i, ring in enumerate(rings):
            r, h, b, mat = ring[:4]
            centre = ring[4] if len(ring) > 4 else 0.
            for j in range(n):
                a = tau*j/n
                x, z = offset[0]+r*cos(a), offset[1]+h*sin(a)+centre
                v.append(self.point(x, form(x,z,b) if form else z, b))
                if i+1 < len(rings) or wrap:
                    k, l = i*n, ((i+1) % len(rings))*n
                    jj = (j+1) % n
                    f.append((k+j, k+jj, l+jj, l+j))
                    ids.append(mat)
        if cap is True:
            f.append(tuple(reversed(range(n))))
            ids.append(rings[0][3])
        if cap:
            f.append(tuple(range(len(v)-n, len(v))))
            ids.append(rings[-1][3])
        if self.sign > 0:
            f = [face[::-1] for face in f]
        return _geometry(self.side+'_'+name, v, f, materials, ids, anchor)


def _seat(lamp, m):
    # The silver surrounds end outside the glass. A solid cylinder here bisects
    # the lamp in the tracking shot. Tuck the tail of the ferrule into the roll.
    # The back of the stamped fairing curves up with the lower skin. It is
    # painted except for the narrow spun rim which holds the moulded packing.
    rings = [(76, 9, -90, 3, 51), (78, 16, -78, 3, 44),
             (85, 21, -66, 3, 36.5), (93, 25, -56, 3, 29.5),
             (102, 30, -44, 3, 22.9), (108, 34.4, -33, 3, 16.9),
             (112, 38, -24, 3, 11.7), (113, 40, -19, 3, 8.1),
             (113, 41.5, -16, 3, 5.4), (112.9, 42.3, -13, 3, 3.9),
             (112.7, 42.5, -11.8, 0, 3.18), (112, 42.55, -11., 2, 2.98),
             (112.04, 43.03, -10.3, 4, 2.74), (112.39, 43.91, -9.5, 4, 2.8),
             (112.55, 44.24, -8.8, 1, 2.86), (112.33, 44.43, -7.9, 4, 2.61),
             (111.5, 44.9, -5.5, 0, 1.65), (111.2, 45.2, -4, 0, 1.15),
             (110, 45.45, -3, 3, .76), (109.9, 46, -2.4, 3, .26),
             (109.4, 46.25, -.5, 4), (108, 46.1, 2.2, 4),
             (106, 46.45, 3.9, 1), (104, 46.43, 4.3, 1),
             (102, 46.3, 4.46, 1), (100, 45.97, 4.5, 0),
             (87, 43.5, 4.5, 1), (86, 43.1, 4.1, 2), (85, 42.4, 2.6, 2),
             (82, 40, .2, 2), (70, 33, -.2, 2)]
    def pressed_flat(x, z, b):
        # A short flat left by the forming die, just behind the rolled bead.
        # Let the horizon graze it when the wing rises.
        if z < 28. or b < -33.:
            return z
        land = 48.05-.162*(b+14.)-.00013*x*x
        k = _smoother(39.,20.,abs(x+3.))*_smoother(-33.,-19.,b)
        k *= _smoother(-7.5,-11.8,b)
        if lamp.sign < 0:
            # The short rolled flat looks into the horizon. The upper
            # wall behind the glass is relieved to receive its ground heel.
            k = _smoother(59.,33.,abs(x))*_smoother(-31.,-19.,b)
            k *= _smoother(-8.8,-12.7,b)
            cut = _smoother(76.,59.,abs(x))*_smoother(-10.4,-3.,b)
            # Ease the ledge back to full height at the two inner rings.
            z -= cut*min(3.6, max(0., .82*(z-43.1)))
        return z + k*(land-z)
    if lamp.sign > 0:
        # The aluminium rim has a short rolled edge facing the upper sky.
        # Outer land flush with the paint and a narrower silver ring inside.
        rings[20:25] = [(109.4, 46.25, -.5, 3), (108, 46.1, 2.2, 0),
                        (106, 46.35, 3.9, 1), (104, 46.27, 4.23, 4),
                        (102, 46.17, 4.45, 4)]
    lamp.turn('Seat', rings, [m['seat'], m['lip'], m['well'], m['jacket'], m['swage']],
              anchor=_host(lamp.side, 'NavSeat'), cap=True, form=pressed_flat)


def _gasket(lamp, m):
    rings = [(86.2, 43, 1.8, 0), (86.35, 43.19, 4.25, 0),
             (85.9, 43, 4.85, 0), (84.3, 42.6, 4.98, 0),
             (82.2, 41.5, 4.68, 0), (81.7, 41.2, 3.65, 0),
             (81.5, 41, 1.4, 0)]
    lamp.turn('Packing', rings, [m['aged' if lamp.sign < 0 else 'seal']], wrap=True)


def _cup(lamp, m):
    rings = [(82.5, 41.6, 2.4, 0), (82.8, 41.8, 4., 1),
             (80, 40.3, 4.8, 1), (78, 39, 5.1, 0),
             (75, 37, 5.1, 2), (73, 35, 4.9, 2), (71.5, 34.6, 4.1, 0),
             (70, 34.5, 3.9, 1), (69, 33.7, 3.6, 1), (65, 31, 2.55, 1),
             (62, 29.5, 1.82, 1), (57, 27, 1.26, 1), (50, 24, 1., 0),
             (36, 16, .8, 0)]
    lamp.turn('Bowl', rings, [m['well'], m['mirror'], m['seat']], cap=False)


def _optic(lamp):
    # Only this coloured element uses the pre-keyed material. The rear is
    # nestled into the reflector, the crown can be seen over its near cheek.
    ob = _host(lamp.side, 'Nav')
    source = ob.data.materials[0]
    # Lower the rear skirt into the cup. A 2.7 mm difference at the upper
    # shoulder gives port a little more clearance at grazing incidence.
    recess = 2.7 if lamp.sign < 0 else 0.
    rings = [(38., 20., .68, 0, -recess), (45., 24., 4.6, 0, -.78*recess),
             (49., 26.25, 9., 0, -.1*recess)]
    for i in range(CORE_STEPS):
        a = .5*pi*i/CORE_STEPS
        rings.append((49.4*cos(a), 26.45*cos(a), 11+26.5*sin(a), 0))
    lamp.turn('Optic', rings, [source], anchor=ob, offset=CORE_OFFSET[lamp.side], cap=True)


def _cover_finish(lamp):
    """Thin glass with both interfaces represented in one forward transmission.
    The deeper border absorbs more than the centre. A rubbed arc softens the sheen.
    """
    mat = bpy.data.materials.new('TIP_' + lamp.side + '_PressedGlass')
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()

    def node(kind, x, y):
        n = t.nodes.new('ShaderNode'+kind)
        n.location = x, y
        return n

    pigment = node('Attribute', -640, 200)
    pigment.attribute_name = 'TIP_Filter'
    carrier = node('BsdfTransparent', -150, 165)
    t.links.new(pigment.outputs['Color'], carrier.inputs['Color'])
    polish = node('BsdfAnisotropic', -150, -80)
    polish.inputs['Color'].default_value = (.94, .965, 1., 1.)
    t.links.new(pigment.outputs['Alpha'], polish.inputs['Roughness'])
    edge = node('Fresnel', -640, 560)
    edge.inputs['IOR'].default_value = 1.49
    blend = node('MixShader', 105, 170)
    # Both uncoated interfaces contribute to the specular reflection.
    # Summing the successive returns in a thin wall gives 2F/(1+F).
    returns = node('Math', -430, 610)
    returns.operation = 'ADD'
    t.links.new(edge.outputs[0], returns.inputs[0])
    returns.inputs[1].default_value = 1.
    reciprocal = node('Math', -240, 610)
    reciprocal.operation = 'DIVIDE'
    reciprocal.inputs[0].default_value = 2.
    t.links.new(returns.outputs[0], reciprocal.inputs[1])
    total = node('Math', -55, 560)
    total.operation = 'MULTIPLY'
    t.links.new(edge.outputs[0], total.inputs[0])
    t.links.new(reciprocal.outputs[0], total.inputs[1])
    for socket, n in zip(blend.inputs, (total, carrier, polish)):
        t.links.new(n.outputs[0], socket)
    # Diffuse transmission from the finely ground inner face of the glass.
    frost = node('BsdfTranslucent', 108, -120)
    frost.inputs['Color'].default_value = ((.8, .12, .1, 1.) if lamp.sign < 0 else
                                          (.1, .92, .42, 1.))
    mix = node('MixShader', 350, 170)
    mix.inputs[0].default_value = SCATTER[lamp.side]
    t.links.new(blend.outputs[0], mix.inputs[1])
    t.links.new(frost.outputs[0], mix.inputs[2])
    out = node('OutputMaterial', 580, 170)
    t.links.new(mix.outputs[0], out.inputs[0])
    return mat


def _glass(lamp):
    rings = [(83, 41.9, 2.1, 0), (82.9, 41.85, 4.6, 0)]
    for i in range(COVER_STEPS+1):
        a = .5*pi*i/(COVER_STEPS+.3)
        # Roll from the packing to a shallow optical flat.
        r = cos(a)
        bowl = max(0., (r-FLAT_RADIUS)/(1.-FLAT_RADIUS))
        crown = sqrt(1.-bowl*bowl)
        rings.append((82.6*r, 41.7*r, 5.4+37.6*crown, 0))
    ob = lamp.turn('Cover', rings, [_cover_finish(lamp)], cap='front')
    mesh = ob.data
    # The thin wall ends inside the moulded packing.
    attr = mesh.color_attributes.new('TIP_Filter', 'FLOAT_COLOR', 'POINT')
    red = lamp.sign < 0
    for i, (rx, rz, b, _) in enumerate(rings):
        for j in range(GLASS_STEPS):
            a = tau*j/GLASS_STEPS
            x, z = rx*cos(a), rz*sin(a)
            # Upward cant of the optical flat inside the roll.
            flat = _smoother(.86,.38,rx/82.6)
            shift = flat*(FLAT_SLOPE[lamp.side]*z + 1.25*(rx/82.6)**2)
            mesh.vertices[i*GLASS_STEPS+j].co -= lamp.b*shift
            if red:
                r2 = ((x+5)/58)**2 + ((z-8)/32)**2
                k = exp(-1.53*r2)
            else:
                # Shorter optical path over the centre of the mould. Keep
                # colour in the edges even at peak filament temperature.
                k = exp(-((x-5.)/33.)**2-((z-13.)/18.5)**2)
            # The pressed optic is deepest at the seal. Very fine changes of
            # thickness across its shoulder around the edge of the pressed die.
            edge = _smoother(0., 1., rx/82.6)
            flute = 1. - edge * .22 * (1.-cos(PRESS_FLUTES*a))*.5
            colour = ((.088+.783*k, .043+.246*k, .044+.26*k) if red else
                      (.035+.49*k*k, .052+.935*k, .030+.524*k**1.56))
            start = .39 if red else 1.1
            swept = _smoother(start, start+.2, a)*_smoother(start+2.15, start+1.6, a)
            arc = swept*exp(-((rx/82.6-.81+.15*cos(a))/.034)**2)
            # A polished shoulder let into each end of the mould. More
            # coloured light escapes along it, the thicker foot goes wine-dark.
            angle = abs(cos(a))
            turn = exp(-((angle-.665)/.112)**2)*edge
            thick = _smoother(.56,.98,angle)*edge
            land = _smoother(15.,8.,b)
            gain = (1.-.66*thick)*(1.-.48*land)
            tr = flute*(1.-.23*arc)*gain
            colour = [v*tr for v in colour]
            # Polished glass is thinnest along one curved land. Keep the
            # light together through it, with a denser ruby shoulder below.
            if red:
                # The face thins towards a polished crescent, just under the
                # heel. A deeper red at either end sets off the hot centre.
                flashed = exp(-((x+38.)/10.7)**2-((z-34.5)/5.4)**2)
                shoulder = .067*turn + .767*flashed
            else:
                shoulder = .036*turn
            for c in range(3):
                colour[c] = min(.997, colour[c]+shoulder)
            hazed = .062 if red else .122
            attr.data[i*GLASS_STEPS+j].color = (*colour, .041+.135*arc+hazed*flat)
    mesh.update()


def _collar(lamp):
    """The port glass rolls over the top of the retaining ring. Its ground
    edge picks up a little transmitted red from the same recessed optic.
    """
    mat = _mat('FrostedHeel', (.128, .069, .065), .06, .21, .73)
    t = mat.node_tree
    trans = t.nodes.new('ShaderNodeBsdfTranslucent')
    trans.location = (30,-200)
    trans.inputs['Color'].default_value = (.84, .14, .06, 1.)
    mix = t.nodes.new('ShaderNodeMixShader')
    mix.location = (300,100)
    mix.inputs[0].default_value = .59
    output = t.nodes['Material Output']
    output.location = (500,100)
    t.links.new(trans.outputs[0], mix.inputs[2])
    t.links.new(t.nodes['Principled BSDF'].outputs[0], mix.inputs[1])
    t.links.new(mix.outputs[0], output.inputs['Surface'])
    # Tangential length follows the arc between the two upper fasteners.
    path = [(107, 43.1, -8.1), (108, 46.41, -7.63), (108, 48.61, -6.6),
            (107, 49.53, -4.4), (104, 49.74, -.4), (101, 49.35, 3.2),
            (97, 47.55, 6.8), (95.5, 47.18, 7.7), (91, 46.2, 7.91),
            (87, 44.1, 7.4), (83, 42.5, 6.2), (82, 41.72, 5.2)]
    v, f = [], []
    n = 55
    for i,(r,h,b) in enumerate(path):
        for j in range(n):
            phi = 1.56*(j/(n-1)-.5)
            fade = _smoother(.785,.644,abs(phi))
            v.append(lamp.point(r*sin(phi), h*cos(phi)-(1.-fade)*3., b-(1.-fade)*5.))
            if j and i:
                k = len(v)-1
                f.append((k-n,k-n-1,k-1,k))
    _geometry('Port_Heel',v,f,[mat])


def _fasteners(lamp, m, rng):
    """Rolled-in, slotted heads. Three of the eight show a bright tool witness."""
    for i, (x, z) in enumerate(SCREWS):
        used = (lamp.side, i) in BURNISHED
        phi = rng.uniform(.1, pi)
        s, c = sin(phi), cos(phi)
        n = STUD_STEPS
        # Cross section of each shoulder in millimetres. The grey ring is
        # pressed into the ferrule. Head crown is 0.26 mm above its face.
        rings = [(4.79, 4.79, 4.18, 0), (4.81, 4.81, 4.505, 0),
                 (4.63, 4.63, 4.56, 0), (4.32, 4.32, 4.59, 0),
                 (4.14, 4.14, 4.54, 1), (3.96, 3.96, 4.70, 1),
                 (3.75, 3.75, 4.76, 1), (3.53, 3.53, 4.77, 1),
                 (3.27, .88, 4.77, 1), (3.16, .67, 4.77, 1),
                 (3.04, .55, 4.68, 0), (2.94, .5, 4.52, 0)]
        v, f, ids = [], [], []
        taper = .033 * (i-1.5)
        for k, (rx, ry, depth, mat) in enumerate(rings):
            for j in range(n):
                a = tau*j/n
                dx, dy = cos(a), sin(a)
                if k >= 8:
                    # Rounded ends of the driver pocket.
                    radius = min(1./max(abs(dx), abs(dy), .001), 1.32)
                    dx *= radius
                    dy *= radius
                u,w = dx*rx, dy*ry
                v.append(lamp.point(x+c*u-s*w, z+s*u+c*w, depth+taper))
                if k == len(rings)-1:
                    continue
                p, q = n*k+j, n*k+(j+1)%n
                f.append((p, q, q+n, p+n))
                rubbed = used and ((k == 9 and dy > -.3) or
                                    (k == 8 and dy > .75 and -.49 < dx < .36))
                ids.append(2 if rubbed else mat)
        f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
        ids.extend((0,0))
        if lamp.sign > 0:
            f = [face[::-1] for face in f]
        _geometry(lamp.side+'_Flush_%d'%(i+1), v, f, [m['slot'],m['screw'],m['tool']], ids)


def _smoother(a, b, x):
    u = min(1, max(0, (x-a)/(b-a)))
    return u*u*(3-2*u)


def _sections(sign):
    # Extra rings either side of a removable panel so the paint can curl into
    # a join. At the trailing corner follow the plan radius of the shared tip.
    out = [CLOSE, CLOSE+.00032, CLOSE+.00116, CLOSE+.0022, CLOSE+.0046, CLOSE+.009]
    spans = (out[-1], *STATIONS, END-.01)
    for a, b, n in zip(spans, spans[1:], SECTION_STEPS):
        out.extend([a+(b-a)*i/n for i in range(1, n)])
    for s in STATIONS:
        out.extend(s+v*MM for v in (-6, -3.2, -1.58, 0, 1.58, 3.2, 6))
    if sign < 0:
        for s in STATIONS[:2]:
            out.extend(s+v*MM for v in (-27, -14, -10, 10, 14, 26, 43))
        out.extend((12.399, 12.407, 12.415, 12.427, 12.443, 12.454, 12.469))
    out.extend(END-v*MM for v in (10., 7., 5., 3.3, 1.85, .9, .24, 0))
    return sorted(out)


def _lift(s, u, chord, sign):
    """Low crown between fixings and two shallow worked areas. Metres."""
    edge = (_smoother(CLOSE, CLOSE+.074, s) * _smoother(0, .10, u)
            * _smoother(0, .10, chord-u) * _smoother(END, END-.045, s))
    if not edge:
        return 0.
    ripple = .046*sin(26*s+7*u+1.9*sign)*cos(19*s+.23*u)
    ripple += .034*sin(8.2*s+31*u+sign)*cos(14*s+9*u)
    x = LE(s)+u
    if sign < 0:
        ripple -= .198*exp(-((s-12.47)/.114)**2-((u-1.13)/.31)**2)
        ripple += .18*exp(-((s-12.031)/.061)**2-((u-.85)/.12)**2)
        # Where the skin is drawn down into the last ribs, reflections of a
        # narrow source can change direction over just a few centimetres.
        for at, centre, width, length, depth in DRAW:
            if abs(s-at) < 3.6*width:
                ripple -= depth*exp(-((s-at)/width)**2-((x-centre)/length)**2)
        # The hinge ends against the fixed panel. Let the outer sheet
        # draw a little here, with the load spreading into the free skin.
        if u > .86:
            hinge = x-shared._WING_HINGE
            ds = s-11.983+.38*hinge
            draw = -.43*exp(-(ds/.083)**2-(hinge/.064)**2)
            draw += .205*exp(-((ds+.043)/.104)**2-((hinge-.105)/.105)**2)
            draw -= .27*exp(-((s-12.264)/.040)**2-((x-45.49)/.175)**2)
            ripple += draw*_smoother(.86,1.14,u)
        # A little draw around the shank extends behind the spun heads.
        for start, x0 in LANDS:
            along = x - x0
            if abs(along) < .28 and abs(s-start) < .12:
                span = (s-start) - .09*along
                ripple -= .28*exp(-(span/.027)**2-(along/.113)**2)
    for r in STATIONS:
        a = abs(s-r)
        if a < .0062 and u < RETURN+.012:
            ripple -= .125*exp(-(a/.00165)**2)*_smoother(RETURN+.012, RETURN-.012, u)
    # Pulled down around the buried shanks. The outer skin is easier to
    # see by the deflection of the reflected horizon than by its colour.
    bed = 0.
    if s < CLOSE+.162 and x < 44.68:
        for i,(at,centre) in enumerate(SPLICE):
            dx = x-centre
            a = s-at + .031*dx
            bed -= (.26,.19,.32,.24)[i]*exp(-(a/.022)**2-(dx/.064)**2)
        bed *= _smoother(CLOSE+.009, CLOSE+.030, s)
    return (edge*ripple + bed)*MM


def _polish(s, u, sign):
    # A waxier area along the return, one dry patch over the port repair,
    # the dull brushed end, and the two faintly differing adjacent sheets.
    k = _smoother(CLOSE, CLOSE+.084, s)
    rough = .050 + k*(.005*sin(29*s+14*u+sign)*sin(6*u-4*s) +
                      .004*sin(41*s+3*u) + .004*cos(7*s+22*u))
    rough += k*_smoother(.04, .26, u)*.005
    if s > STATIONS[0] and s < STATIONS[1]:
        rough += .009
    if sign < 0:
        # Come out of satin at the backing sheet, keeping a polished lip.
        rough += .031*_smoother(.55,.71,u)*_smoother(.121,.0,s-CLOSE)
        rough -= k*.024*_smoother(.33,.55,u)*_smoother(1.62,1.22,u)
        rough += .045*exp(-((s-11.883)/.053)**2-((u-.675)/.187)**2)
        rough += .051*exp(-((s-12.423)/.066)**2-((u-1.268)/.175)**2)
        rough += .058*exp(-((s-12.146)/.021)**2-((u-.863)/.103)**2)
        # A narrower strip just the other side of the dulled lacquer
        # takes a fine catch as the reflected horizon moves through it.
        edge = s-12.038+.43*(u-1.633)
        rough -= .028*exp(-(edge/.044)**2-((u-1.633)/.205)**2)
    # The return of the thin aft sheet is satiny where it has been handled.
    # Let the warm edge fade irregularly as it approaches the control gap.
    back = _smoother(.235, .026, TE(s)-LE(s)-u)
    dry = .067*_smoother(12.399, 11.741, s)
    dry += .093*exp(-((s-11.886)/.057)**2) + .046*exp(-((s-12.172)/.047)**2)
    dry += .048*exp(-((s-12.425)/.054)**2)
    return rough + back*dry + .104*_smoother(END-.08, END-.01, s)


def _enamel_state(s, u, sign, top):
    """Remaining pigment and loss of polish around the edges of the sheets."""
    if not top:
        return 1., 1., 1., 0.
    x = LE(s)+u
    outboard = _smoother(CLOSE, CLOSE+.035, s)
    nose = _smoother(.601,.55,u)
    # Two paint batches, a rubbed terminal cap, and grime that remains
    # just under the turnover of the mastic. The cut itself is real mesh.
    middle = _smoother(11.865,11.875,s)*_smoother(12.274,12.266,s)
    cap = _smoother(12.60,12.71,s)
    land = _smoother(.006,.042,u)
    shade = (.039 + .039*middle + .077*cap)*nose + .038*cap
    matte = .04*cap
    for station in STATIONS:
        d = s-station
        if abs(d)<.052:
            trace = exp(-(d/(.009 if d>0 else .0055))**2)*nose*land
            if sign > 0 and station == STATIONS[1]:
                trace *= .39 + .61*_smoother(.05,.4,u)
            shade += (.155+.047*cos(15.*u+7.*station))*trace
            matte += .17*trace
    # The join beside the control gap has a narrow dull feather of overspray.
    bed = exp(-((s-CLOSE-.0038)/.0061)**2)
    bed *= _smoother(.55,.65,u)*_smoother(44.69,44.57,x)
    # A short run of the first seam is touched in on port. Light paint
    # pools on the seam, leaving a thin, dry fringe at the masked edge.
    if sign < 0:
        d = s-11.87+.042*(u-.466)
        patch = exp(-(d/.028)**2-((u-.459)/.118)**4)
        shade += .124*patch
        matte += .077*patch
    else:
        # Dust trails aft from the rim, softening on the polished face.
        trail = exp(-((s-base.NAV_S+.012*u)/(.066+.041*u))**2-(u/.245)**2)
        trace = exp(-((s-base.NAV_S+.023+.061*u)/.033)**2-((u-.15)/.206)**2)
        shade += .072*trail + .084*trace + .027*middle
        matte += .069*trail
    gain = 1. - outboard*shade - .226*bed
    return gain, gain-.009*cap, gain-.036*cap, matte+.092*bed


def _buff(s, u, sign):
    # Hand finishing close to the touched-in joint, and a softer, longer
    # pass towards the point. Marks run with the grain of the rolled sheet.
    if sign > 0:
        return 0.
    def smear(station, return_x, span, chord, rake):
        ds, du = s-station, u-return_x
        return exp(-((ds-rake*du)/span)**2-(du/chord)**2)
    wear = .97*smear(11.848, .866, .032, .177, .19)
    wear += .48*smear(11.898, .741, .057, .036, .28)
    wear += .69*smear(12.437, 1.31, .068, .073, -.23)
    wear += .54*smear(12.492, 1.14, .048, .064, -.45)
    wear += .50*smear(12.298, .804, .063, .046, -.43)
    # The edge of the rag ran out along the return, then crossed the repair.
    wear += .93*smear(11.941, .853, .022, .105, -.11)
    wear += .72*smear(12.212, .859, .013, .134, .095)
    wear += .80*smear(12.393, .848, .024, .073, .26)
    wear += .59*smear(12.436, 1.044, .021, .111, -.21)
    wear += .56*smear(11.805, 3.296, .041, .105, -.28)
    wear += .33*smear(12.233, 2.215, .038, .135, -.14)
    wear += .97*smear(12.268, .932, .028, .243, .026)
    wear += .81*smear(11.870, 1.017, .022, .263, -.029)
    # Two overlapping passes across the grain meet a thinner return
    # stroke. A short length of clean paint separates them from the lamp.
    wear += .99*smear(12.073, 1.061, .072, .048, -.31)
    wear += .83*smear(12.156, 1.015, .049, .043, -.63)
    wear += .91*smear(11.967, 1.255, .053, .056, -.28)
    wear += .56*smear(11.807, .475, .025, .121, -.15)
    wear += .93*smear(12.583, .368, .043, .075, -.18)
    # Traces left by polishing beside the outboard end of the hinge.
    # The return stroke feathers out before the outer fasteners.
    wear += .74*smear(11.918, 1.861, .048, .083, -.29)
    wear += .48*smear(12.005, 1.794, .057, .067, -.37)
    wear += .44*smear(12.093, 1.742, .034, .053, -.47)
    wear += .56*smear(11.878, 2.12, .024, .224, .18)
    wear += .65*smear(12.219, 1.207, .051, .085, -.41)
    return min(1., wear)


def _paint(m):
    # The clear coat has lost its polish in a few areas. Keep the
    # same shared enamel underneath and the same response at the root.
    t = m['paint'].node_tree
    p = t.nodes.get('Principled BSDF')
    def node(kind, x, y):
        n = t.nodes.new('ShaderNode'+kind)
        n.location = x,y
        return n
    def math(op, x, y, a, b):
        n = node('Math',x,y)
        n.operation = op
        for i, inp in enumerate((a,b)):
            if isinstance(inp,float):
                n.inputs[i].default_value = inp
            else:
                t.links.new(inp,n.inputs[i])
        return n.outputs[0]
    a = node('Attribute', -800, -300)
    a.attribute_name = 'TIP_Clearcoat'
    point = node('Attribute', -1460, -600)
    point.attribute_name = 'TIP_Buffed'
    # Surface coordinates follow the mesh even in a moving reflection.
    coord = node('Attribute', -2080, -770)
    coord.attribute_name = 'TIP_Lay'
    n = node('TexNoise', -1860, -770)
    n.inputs['Scale'].default_value = 1.
    n.inputs['Detail'].default_value = 2.
    n.inputs['Roughness'].default_value = .57
    t.links.new(coord.outputs['Vector'], n.inputs['Vector'])
    blot = node('MapRange', -1650, -770)
    t.links.new(n.outputs['Fac'], blot.inputs[0])
    for i,value in enumerate((.315,.675,.05,1.68),1):
        blot.inputs[i].default_value = value
    wear = math('MULTIPLY',-1170,-675,point.outputs['Fac'],blot.outputs[0])
    temp = math('MULTIPLY',-928,-665,wear,.256)
    roughness = math('ADD',-460,-292,a.outputs['Fac'],temp)
    weight = math('SUBTRACT',-460,-564,.56,math('MULTIPLY',-732,-780,wear,.45))
    polish = node('Attribute', -1420, -250)
    polish.attribute_name = 'TIP_Depth'
    weight = math('ADD',-210,-560,weight,polish.outputs['Fac'])
    weight.node.use_clamp = True
    t.links.new(weight,p.inputs['Coat Weight'])
    film = node('Attribute',-1110,815)
    film.attribute_name = 'TIP_Film'
    tint = node('MixRGB',-425,765)
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = 1.
    tint.inputs[1].default_value = p.inputs['Base Color'].default_value
    t.links.new(film.outputs['Color'],tint.inputs[2])
    t.links.new(tint.outputs[0],p.inputs['Base Color'])
    t.links.new(math('ADD',-211,-304,roughness,film.outputs['Alpha']),
                p.inputs['Coat Roughness'])
    # The fine undulation of sprayed lacquer travels with the wing. Carry the
    # surface in object space to keep the coat from swimming under flex.
    tool = node('Attribute',-2060,-1130)
    tool.attribute_name = 'TIP_Dressed'
    lay = node('TexNoise',-1790,-1160)
    lay.inputs['Scale'].default_value = 1.
    lay.inputs['Detail'].default_value = 1.
    lay.inputs['Roughness'].default_value = .33
    t.links.new(tool.outputs['Vector'], lay.inputs['Vector'])
    ripple = node('Bump',-810,-1110)
    ripple.inputs['Distance'].default_value = COAT_RELIEF
    t.links.new(tool.outputs['Alpha'], ripple.inputs['Strength'])
    t.links.new(lay.outputs['Fac'], ripple.inputs['Height'])
    t.links.new(ripple.outputs['Normal'], p.inputs['Coat Normal'])


def _rolled_row(s, sign):
    """One closed section. Round the exposed trailing sheet into a flat web."""
    chord = TE(s) - LE(s)
    split = (shared._WING_HINGE-.010-LE(CLOSE))/(TE(CLOSE)-LE(CLOSE))
    # Match the lower and upper surface to the supplied wing at CLOSE.
    rim = .0055*_smoother(END-.0055, END, s)
    span_roll = sqrt(max(0, 1-(rim/.0055)**2))*.69 + .31
    radius = .0042*span_roll*(1. - .059*exp(-((s-11.94)/.135)**2))
    nose = LE(s)
    mid = chord*split
    forward = [mid*(j/INBOARD_STEPS)**2 for j in range(INBOARD_STEPS+1)]
    aft = [mid+(chord-radius-mid)*j/OUTBOARD_STEPS for j in range(1, OUTBOARD_STEPS+1)]
    curve = [*forward, *aft]
    # Mid to outer roll. Keep a single vertex at the exact leading edge.
    row, polish = [], []
    for top in (True, False):
        def add(u, drop=0.):
            x = nose + u
            c = .5*(Z(x,s)+Z(x,s,False))
            z = c + (Z(x,s,top)-c)*span_roll
            if s < CLOSE+.0022 and x > shared._WING_HINGE:
                # Narrow round-over looking into the open elevon clearance.
                t = 1-(s-CLOSE)/.0022
                drop += .0022*(1-sqrt(max(0.,1.-t*t)))*_smoother(.0,.12,x-shared._WING_HINGE)
            if top:
                z += _lift(s, u, chord, sign)-drop
            else:
                z += drop
            row.append((x, sign*s, z))
            polish.append(_polish(s,u,sign) if top else .055)
        if top:
            for u in curve:
                add(u)
        for i in (range(1,TURN_STEPS+1) if top else range(TURN_STEPS,0,-1)):
            phi = pi*.5*i/TURN_STEPS
            add(chord-radius*(1-sin(phi)), radius*(1-cos(phi)))
        if not top:
            for u in curve[:0:-1]:
                add(u)
    return row, polish


def _join_index(s, u, sign):
    """Station cut, including the short enamel touch-in on port."""
    for j, at in enumerate(STATIONS):
        d = s-at
        if abs(d) < .0016 and .014 < u < RETURN:
            if sign < 0 and j == 0 and .343 < u < .532:
                return 2
            # As the coat fills the hairline one side closes first.
            if j == 2 and d > 0 and u > .327+.036*sin(42*u+sign):
                return 2
            return 4
    if CLOSE+.0003<s<CLOSE+.0046 and RETURN<u and LE(s)+u<44.64:
        return 1 if sign < 0 else 4
    return 0


def _fair_root(side, tip, row):
    """Borrow the normals at the open Ogive boundary. No inboard edits."""
    skin = _host(side, 'Ogive').data
    n = 2*INBOARD_STEPS + 1
    start = len(skin.vertices)-n
    normals = {}
    # The shared Ogive ends on this row. Ignore any unrelated indices if
    # working with a subsequently re-topologised wing.
    for poly in skin.polygons:
        if not poly.use_smooth or max(poly.vertices) < start:
            continue
        for loop in poly.loop_indices:
            j = skin.loops[loop].vertex_index-start
            if j >= 0:
                k = j if j <= INBOARD_STEPS else j+row-n
                if (skin.vertices[start+j].co-tip.vertices[k].co).length < .00003:
                    normals[k] = skin.corner_normals[loop].vector.copy()
    fitted = [(0.,0.,0.)]*len(tip.loops)
    for poly in tip.polygons[:row]:
        for loop in poly.loop_indices:
            j = tip.loops[loop].vertex_index
            if j in normals:
                fitted[loop] = normals[j]
    tip.normals_split_custom_set(fitted)
    tip.update()


def _lacquer(x, s, u):
    """Relief and relative thickness of the clear coat on the upper port sheet."""
    k = _smoother(CLOSE, CLOSE+.086, s)*_smoother(END, END-.087, s)
    k *= _smoother(.13,.61,u)*_smoother(TE(s),TE(s)-.09,x)
    k *= .41 + .57*_smoother(.5,.82,u)*(.5 + .5*sin(27*s-2.7*x))
    # A stronger finish just aft of the leading return, with two places
    # rubbed thin beside the fasteners. Fade to the shared paint on all edges.
    strip = _smoother(CLOSE,CLOSE+.117,s)*_smoother(END,END-.074,s)
    strip *= _smoother(.44,.65,u)*_smoother(2.39,1.94,u)
    stain = exp(-((s-12.306)/.045)**2-((u-.892)/.241)**2)
    stain += .72*exp(-((s-11.979)/.016)**2-((u-.791)/.18)**2)
    return k, strip*(.19-.44*stain)


def _blade(side, sign, m):
    verts, faces, ids, rough = [], [], [], []
    stations = _sections(sign)
    for i, s in enumerate(stations):
        row, weights = _rolled_row(s, sign)
        n = len(row)
        mid = n//2
        verts.extend(row)
        rough.extend(weights)
        if not i:
            continue
        k = (i-1)*n
        ss = .5*(stations[i-1]+s)
        for j in range(n):
            a, b = k+j, k+(j+1)%n
            u = .5*(row[j][0]+row[(j+1)%n][0])-LE(s)
            faces.append((a,b,b+n,a+n))
            ids.append(_join_index(ss,u,sign) if j<mid else 0)
    # Inner wall only past the hinge. The outer cap is a series of thin
    # strips, giving a real blunt rim to the final few centimetres.
    first_cap = len(faces)
    for offset in (0, (len(stations)-1)*n):
        for j in range(0 if offset else INBOARD_STEPS, mid):
            strip = (j, j+1, n-j-1, n-j) if j else (0, 1, n-1)
            faces.append(tuple(offset+q for q in (strip if offset else strip[::-1])))
            ids.append(0 if offset else 3)
    if sign < 0:
        faces = [face[::-1] for face in faces]
    ob = _geometry(side+'_Blade', verts, faces, [m['paint'], m['seam'], m['filled'], m['joint'], m['bed']],
                   ids, _host(side,'Tip'))
    mesh = ob.data
    coat = mesh.attributes.new('TIP_Clearcoat', 'FLOAT', 'POINT')
    coat.data.foreach_set('value', rough)
    buff, lay, tool, depth, film = [], [], [], [], []
    for i,(x,y,z) in enumerate(verts):
        s = abs(y)
        u = x-LE(s)
        film.extend(_enamel_state(s, u, sign, i%n <= mid))
        buff.append(_buff(s,u,sign) if i%n <= mid else 0.)
        lay.extend((x*15.,(s-.061*x)*123.,z*19.))
        k, value = _lacquer(x, s, u) if sign < 0 and i%n <= mid else (0.,0.)
        tool.extend(((x-43.)*13.5, (s-CLOSE-.122*(x-43.))*31., z*10., k))
        depth.append(value)
    attr = mesh.attributes.new('TIP_Buffed','FLOAT','POINT')
    attr.data.foreach_set('value',buff)
    grain = mesh.attributes.new('TIP_Lay','FLOAT_VECTOR','POINT')
    grain.data.foreach_set('vector',lay)
    finish = mesh.color_attributes.new('TIP_Dressed', 'FLOAT_COLOR', 'POINT')
    finish.data.foreach_set('color',tool)
    peel = mesh.attributes.new('TIP_Depth','FLOAT','POINT')
    peel.data.foreach_set('value',depth)
    paint = mesh.color_attributes.new('TIP_Film','FLOAT_COLOR','POINT')
    paint.data.foreach_set('color',film)
    for i in range(first_cap, first_cap+mid-INBOARD_STEPS):
        mesh.polygons[i].use_smooth = False
    mesh.update()
    _fair_root(side, mesh, n)
    return ob


def _remove_rules():
    # Only top-side seam polygons beyond the final common station. The
    # underside and every inboard fitting stay with the shared model.
    import bmesh
    for side, sign in SIDES:
        mesh = _host(side, 'Skin.seam').data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        remove = []
        for poly in bm.faces:
            x, y, z = poly.calc_center_median()
            if sign*y >= CLOSE and z > (Z(x,y)+Z(x,y,False))*.5:
                remove.append(poly)
        bmesh.ops.delete(bm, geom=remove, context='FACES')
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()


def _on_surface(ob, sign):
    # Match the triangulated sheet to avoid floating marks at grazing angles.
    from mathutils.bvhtree import BVHTree
    mesh = ob.data
    tree = BVHTree.FromPolygons([v.co for v in mesh.vertices],
                                [p.vertices[:] for p in mesh.polygons])

    def point(s, u, dz):
        x = LE(s)+u
        p = tree.ray_cast((x, sign*s, 0.), (0., 0., -1.))[0]
        return (x, sign*s, (p.z if p else Z(x,s))+dz)
    return point


def _return_rule(side, sign, m, surface):
    v, f, indices = [], [], []
    # Fill tapers where the fastener paint has run over the land at the end.
    stations = [s for s in _sections(sign) if s <= STATIONS[-1]]
    for i, s in enumerate(stations):
        length = (STATIONS[-1]-s)
        fade = .28 + .72*_smoother(0.,.088,length)
        slope = (LE(s+.001)-LE(s-.001))/.002
        w = .00161*hypot(1., slope)*fade*(1+.115*sin(s*93+sign)+.074*cos(s*51))
        d = .00039*cos(40*s+sign)
        for q in (-1., -.52, .59, 1.):
            v.append(surface(s, RETURN+w*q+d, .000105+.000049*abs(q)))
        if i:
            k = (i-1)*4
            for j in range(3):
                a, b = k+j, k+j+1
                f.append((a,b,b+4,a+4)[::sign])
                indices.append(int(j == 1 and length > .021))
    _geometry(side+'_Return',v,f,[m['filled'],m['bed']],indices)


def _fastener_rings(side, sign, m, surface, rng):
    v, f, ids = [], [], []
    n = HEAD_STEPS
    for j,(station,centre) in enumerate(LANDS+SPLICE):
        s = station+rng.uniform(-.00079,.00079)
        x = centre+rng.uniform(-.0015,.0015)
        angle = rng.random()*tau
        depth = rng.uniform(.67,1.13)
        start = len(v)
        for k, (r, height, finish) in enumerate(((14.5,.05,0), (11.8,.145,0), (9.,.193,1),
                                               (7.6,.135,1), (7.15,.07,2), (6.47,.079,3),
                                               (6.21,.106,3), (5.86,.13,3))):
            for i in range(n):
                a = tau*i/n
                dy = r*.001*sin(a)
                dx = r*.001*cos(a)
                lip = height * (.93+.12*sin(a+angle))
                v.append(surface(s+dy,x+dx-LE(s+dy),.000036+.001*lip*depth))
                if k < 7:
                    p, q = start+k*n+i, start+k*n+(i+1)%n
                    f.append((p,q,q+n,p+n)[::sign])
                    if finish == 3 and sin(angle+a)>.34:
                        ids.append(4 if j in (1,4) else 1)
                    else:
                        ids.append(finish)
        f.append(tuple(range(len(v)-n,len(v)))[::sign])
        ids.append(1)
    _geometry(side+'_Countersinks', v, f, [m['mist'],m['baked'],m['seam'],
                                           m['filled'],m['seat']],ids)


def _erosion(side, sign, m, surface, rng):
    # Very shallow chipped lacquer on the exposed shoulder only. Primer on
    # one side of each divot, a compressed dull centre, no black punctures.
    v, f, indices = [], [], []

    def pit(s, u, radius, aspect, tilt, steps, nick):
        start = len(v)
        edge = [rng.uniform(.82,1.16) for _ in range(steps)]
        for i, (sz, height) in enumerate(((1., .00009), (.74, .00023), (.46, .00013))):
            for j, noise in enumerate(edge):
                a = tau*j/steps
                da = radius*sz*noise*cos(a)
                db = radius*aspect*sz*noise*sin(a)
                ds = da*sin(tilt)+db*cos(tilt)
                dx = da*cos(tilt)-db*sin(tilt)
                v.append(surface(s+ds, u+dx+LE(s)-LE(s+ds), height))
                if i:
                    k = start+(i-1)*steps
                    x, y = k+j, k+(j+1)%steps
                    f.append((x,y,y+steps,x+steps)[::sign])
                    indices.append(1 if i == 1 or j < steps//3 else 2)
        f.append(tuple(range(len(v)-steps,len(v)))[::sign])
        indices.append(3 if nick else 0)
    if sign < 0:
        for _ in range(PITS):
            s = 11.771+rng.uniform(-.013,.013)
            u = .344+rng.uniform(-.026,.018)
            pit(s,u,rng.uniform(.0017,.0042),rng.uniform(.35,.91),rng.uniform(-.17,.4),12,False)
    for s, u in (PORT_NICKS if sign < 0 else NICKS):
        pit(s+sign*.003, u, rng.uniform(.0042,.0062),.35,rng.uniform(.02,.41),14,True)
    _geometry(side+'_Shoulder',v,f,[m['grit'],m['filled'],m['seat'],m['nick']],indices)


def _bend(t, sign):
    # Baseline cruise, with irregular loading on the run into the shadow.
    long = .234*sin(1.713*t+.21*sign) + .145*sin(2.87*t+.4*sign)
    long += .094*sin(1.24*t+3.4) + .064*sin(4.36*t+.47*sign)
    slow = long * (1. - .916*_smoother(-9.9, -6.2, t))
    quiver = .44 + .12*cos(1.54*t) + .13*sin(2.85*t-.34)
    for at, width, load, diff in LOADS:
        phase = (t-at-.036*sign)/width
        slow += (load+sign*diff)*exp(-phase*phase)
        quiver += .30*exp(-((phase-.53)*2.2)**2)
    # Fast modes have less than a few millimetres of excursion at the light.
    a, b = BEND_HZ
    quiver *= 1.-.41*_smoother(4.71,6.03,t)
    return slow + quiver*(.036*sin(tau*a*t+.24*sign+.36*sin(1.4*t))
                          + .012*sin(tau*b*t+1.37*sign+.47*cos(.925*t)))


def _sheet_pressure(blade):
    """Local change of crown in the clear bay between two port rib lands.

    Flex carries the whole assembly. This very small change of the sheet
    between the supports only affects the direction of its reflection.
    Keep the fixings, perimeter, lamp recess and lower skin exactly still.
    """
    blade.shape_key_add(name='TIP_Rest',from_mix=False)
    blade.data.shape_keys.name = 'TIP_PortSheet'
    key = blade.shape_key_add(name='TIP_Bay',from_mix=False)
    key.slider_min = -1.
    for v in key.data:
        x,y,z = v.co
        s = -y
        if not 11.915 < s < 12.225:
            continue
        u = x-LE(s)
        if not .716 < u < 1.51 or z < Z(x,s)-.005:
            continue
        # The strain dies away against the fasteners and rib lands.
        edge = _smoother(11.915,11.986,s)*_smoother(12.225,12.166,s)
        edge *= _smoother(.716,.833,u)*_smoother(1.51,1.345,u)
        ds = s-12.115-.061*(x-45.1)
        crown = exp(-(ds/.086)**2-((x-45.063)/.214)**2)
        draw = exp(-((ds+.104)/.045)**2-((x-44.85)/.141)**2)
        v.co.z += edge*(.000208*crown-.000087*draw)

    def pressure(t):
        # A small phase lag behind the bending mode of the whole wing.
        return 1.39*_bend(t-.052,-1) + .46*_bend(t-.095,-1)
    base.animate(key,'value',pressure,step=1)


def _flex_tracks():
    keys = bpy.data.objects['E_Flex'].data.shape_keys.key_blocks
    for side, sign in SIDES:
        base.animate(keys[side], 'value', lambda t, q=sign: _bend(t, q), step=1)


def build():
    """Add both ends of the delta to the already-built Flight 376."""
    collection = bpy.data.collections.new('TIP')
    bpy.context.scene.collection.children.link(collection)
    m = _finishes()
    _paint(m)
    _remove_rules()
    for side, sign in SIDES:
        rng = random.Random(SEED + sign)
        blade = _blade(side, sign, m)
        surface = _on_surface(blade, sign)
        _return_rule(side, sign, m, surface)
        _erosion(side, sign, m, surface, rng)
        lamp = _Lamp(side, sign)
        _seat(lamp, m)
        _gasket(lamp, m)
        _cup(lamp, m)
        _optic(lamp)
        _glass(lamp)
        if sign < 0:
            _collar(lamp)
        _fasteners(lamp, m, rng)
        _fastener_rings(side, sign, m, surface, rng)
        if sign < 0:
            _sheet_pressure(blade)
    _flex_tracks()
