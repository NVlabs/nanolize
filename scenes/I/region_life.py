"""LIFE | A rock standing still in the last seconds of approach.

Metres in the site frame. Key in scene I time throughout. Both ballistic
paths, the Skim flag, the split stone's obstruction and the Travel clock come
from the constructor shared with J. The added variations in the supply of
dust and the grade at launch ease away before the cut.
"""
from math import atan, cos, radians, sin, tan, tau

from mathutils import Euler, Vector

import base
import shared


PREFIX = 'LIFE_D'
START = base.FIRST_DUST - 4
END = base.SPLICE + 6
BED_WIDTH = 64.              # Metres centred on touchdown
BED_CELLS = 512              # 12.5 cm samples
FOOTPRINT_SAMPLES = 12
RADIUS = .75                  # Radius of the DPS lip
RIDGE_GAP = .052              # Clearance above the rise at the split stone
RESPONSE = (1., 4., 6., 4., 1.)   # Binomial smoothing, sigma one frame
# Allow for the filter's two neighbours before the straight eight-frame run.
JOIN = (base.TWENTY, base.SPLICE - 8 - len(RESPONSE) // 2)
PACKET_SEED = (13.2, 17.1)    # Offset in noise space, then offset for low arc
PACKET_LENGTH = 28.           # Along the arc, 28 m on the upper path, 19.32 m below
PACKET_FREQUENCY = 7.2        # Per radian

# Directions of three populations of dust leaving a finite patch of soil.
# E, N offset from centre in metres, then angular scale, length, noise seed
# and sensitivity to lateral changes in the ejection point.
FANS = (
    ((-7.24, .19, 0.), 21., 20.6, 24.3, .74),
    ((-5.6, -.46, 0.), 84., 13.8, 14.8, .38),
    ((-4.61, .65, 0.), 297., 9.3, 22.6, .107),
)
SPREAD = ((START, .65), (735, .87), (755, .93), (806, .96), (base.SPLICE - 3, 0.))

# Position in shared Travel metres, fraction of crest.
SURGES = ((36, 0.), (62, .58), (78, 0.), (95, .82), (113, 0.),
          (122, 0.), (132, 1.), (150, 0.), (166, .32), (177, 0.),
          (194, .9), (212, 0.), (228, 0.), (248, .94), (269, 0.))

# Lift grows in pulses. Leave the field thin during the height call, and
# interleave the stronger bursts with brief clearings as we get lower.
DENSITY = (
    (base.FIRST_DUST - 1, 0.),
    (base.FIRST_DUST, .045), (644, .080), (654, .048),
    (base.HUNDRED, .092), (683, .061), (702, .12),
    (716, .075), (726, .13), (738, .112),
    (755, .39), (764, .26), (777, .46), (790, .35),
    (base.TWENTY, .54), (814, .43), (829, .59),
    (base.SPLICE, base.DUST_AT_CUT),
)

# Transition from the first fine strands over Little West to a much more
# continuous layer. The approach modulation is exactly out before the seam.
CONTACT = ((base.FIRST_DUST, 1.), (820, 1.), (base.SPLICE - 3, 0.))
SOUTH = ((base.FIRST_DUST, 0.), (739, 0.), (762, 1.))
STRANDS = ((base.FIRST_DUST, 39.), (665, 9.1), (704, 3.6), (738, 3.1),
           (755, .09), (772, 0.))
# At first only a few far-travelling needles escape the basin. Far end
# of the upper arc, where the angular distribution of lift is strongest.
REACH = ((base.FIRST_DUST, 2.35), (649, 1.87), (669, 1.69), (706, 1.37),
         (738, 1.37), (755, 1.13), (775, 1.), (base.SPLICE - 3, 1.))
TONE = ((735, 0.), (755, .68), (784, .63), (815, .53), (base.SPLICE - 3, 0.))
SEPARATION = ((base.FIRST_DUST, 1.), (750, .95), (795, .82), (817, .65),
              (base.SPLICE - 3, 0.))


def _ease(start, end, t):
    u = max(0., min(1., (t - start) / (end - start)))
    return u * u * (3. - 2. * u)


def _soil(x, y):
    # Average over a bell-width footprint. No kick when the axis crosses
    # the lip of a small hollow between samples.
    z = 4. * base.height(x, y)
    for i in range(FOOTPRINT_SAMPLES):
        a = tau * i / FOOTPRINT_SAMPLES
        z += base.height(x + RADIUS * cos(a), y + RADIUS * sin(a))
    return z / (FOOTPRINT_SAMPLES + 4)


def _source(frame, clearance):
    pos, rotation = base.pose(frame)
    axis = Euler(rotation).to_matrix().col[2]
    # Extend the thrust axis to the bed. Refine once with local relief.
    p = Vector(pos)
    q = p - axis * (p.z / axis.z)
    q = p - axis * ((p.z - base.height(q.x, q.y)) / axis.z)
    q.z = _soil(q.x, q.y) + clearance

    # The westward stream initially climbs out of Little West. Use the
    # broad grade from the source towards the plain.
    pitch = 0.
    if frame < 674:
        plain = sum(base.height(q.x - 65., q.y + dy) for dy in (-3., 0., 3.)) / 3.
        slope = min(.025, max(0., (plain - q.z) / 65.))
        pitch = atan(slope) * (1. - _ease(648, 674, frame))

    # A lip on the west side of the swale carries the split stone. The
    # stream launches relative to this grade as the bell passes the low
    # point. Return to the shared horizontal datum ahead of the splice.
    if 758 < frame < 836:
        u, v = base.MARKER[:2]
        dx = q.x - u
        # Same arc, speed ratio and 92 mm offset as shared.dust_sheet.
        skim = .69 * shared.DUST_VELOCITY
        drop = .5 * shared.GRAVITY_MOON * (dx / skim) ** 2
        height = dx * tan(radians(.84)) - drop - .092
        slope = max(0., min(.02, (base.height(u, v) + RIDGE_GAP - q.z - height) / dx))
        pitch = atan(slope) * _ease(758, 778, frame) * (1. - _ease(813, 836, frame))

    # Ease onto the common tangent. The horizontal velocity is the LM's,
    # while the source stays at soil level through the I/J splice.
    tangent = Vector(base.DUST_HANDOFF)
    for k in (0, 1):
        tangent[k] += base.HANDOFF_V[k] * (frame - base.SPLICE) / base.FPS
    return q.lerp(tangent, _ease(*JOIN, frame)), pitch


def _track(sheet):
    x, y, z = base.DUST_HANDOFF
    clearance = z - _soil(x, y)
    half = len(RESPONSE) // 2
    track = [_source(f, clearance) for f in range(START - half, END + half + 1)]
    for frame in range(START, END + 1):
        # Suppress a vertical jolt as the centre crosses the small ridge at
        # I678. Average only the grade and elevation over the moving footprint.
        i = frame - START
        sample = track[i:i+len(RESPONSE)]
        sheet.location = sample[half][0]
        sheet.location.z = sum(w*p.z for w, (p, _) in zip(RESPONSE, sample)) / sum(RESPONSE)
        sheet.rotation_euler.y = sum(w*r for w, (_, r) in zip(RESPONSE, sample)) / sum(RESPONSE)
        sheet.keyframe_insert('location', frame=frame)
        sheet.keyframe_insert('rotation_euler', index=1, frame=frame)
    base.linear(sheet)
    sheet.animation_data.action.name = PREFIX + '.Footprint'


def _key(value, samples):
    for frame, level in samples:
        value.default_value = level
        value.keyframe_insert('default_value', frame=frame)
    return value


def _bed_map():
    """Bake the local terrain height in metres once, with pixel-centre samples."""
    import bpy
    import numpy as np

    n = BED_CELLS
    axis = [BED_WIDTH * ((i + .5) / n - .5) for i in range(n)]
    # The same ground-space ray as base.height. Cache the bound method for
    # the grid so there is only one lookup of the active terrain object.
    cast = base.ground().ray_cast
    z = np.array([[cast((x, y, 2000.), (0., 0., -1.))[1].z
                   for x in axis] for y in axis], dtype='f')
    data = np.ones((n, n, 4), dtype='f')
    data[:, :, :3] = z[:, :, None]
    height = bpy.data.images.new(PREFIX + '.Bed', width=n, height=n,
                                 alpha=False, float_buffer=True, is_data=True)
    height.colorspace_settings.name = 'Non-Color'
    height.pixels.foreach_set(data.ravel())
    height.update()
    height.pack()
    return height


class _Lift(shared._Flow):
    """Use the same shader helpers, working above the factory node layout."""

    def __init__(self, tree):
        self.nodes = tree.nodes
        self.link = tree.links.new
        self.k = shared._Kit(PREFIX)
        self.rows = {}
        # Locate signals by function, without Blender's numeric suffixes.
        def find(kind, op=None):
            return next(n for n in tree.nodes if n.type == kind and
                        (op is None or n.operation == op))

        site = next(n for n in tree.nodes if n.type == 'TEX_COORD' and n.object)
        site.name = PREFIX + '.Site'
        site.location = (-3760, -990)
        self.skim = find('ATTRIBUTE').outputs['Fac']
        self.ray = find('VECT_MATH', 'NORMALIZE').outputs[0]
        travel = tree.nodes[PREFIX + '.Travel'].outputs[0]
        self.distance = travel.links[0].to_node.outputs[0]   # r/speed_ratio - Travel
        self.colour_factor = find('MIX_RGB').inputs[0]
        self.fine = self.colour_factor.links[0].from_socket
        self.outer = next(n for n in tree.nodes if n.type == 'MAP_RANGE'
                          and n.inputs[2].is_linked)
        self.delta = find('VECT_MATH', 'DOT_PRODUCT').inputs[1].links[0].from_socket

    def node(self, kind, step=0):
        n = super().node(kind, step)
        n.location.y += 3800.
        return n

    def feather(self, x, start, end, a, b, step):
        out = self.remap(x, start, end, a, b, step)
        out.node.interpolation_type = 'SMOOTHSTEP'
        return out

    def fan(self, launch, offset, frequency, length, seed, response):
        # Use the radius of the factory arc for *travel*, and its azimuth
        # from a small patch off axis for the distribution of the grains.
        m = self.math
        xy = self.ray.node.inputs[0].links[0].from_socket
        # Adjacent packets can leave the eroding patch a few cm apart.
        # Carry the origin with the packet, via its time of ejection, so
        # the individual grains keep moving along their original rays.
        source = self.v('ADD', offset, self.v('SCALE', launch, response, -22), -21)
        direction = self.v('NORMALIZE', self.v('SUBTRACT', xy, source, -20), step=-19)
        origin = self.xyz(seed, m('MULTIPLY', self.skim, 7.51, -19),
                          m('MULTIPLY', self.distance, 1. / length, -19), -18)
        coord = self.v('ADD', self.v('SCALE', direction, frequency, -18), origin, -17)
        field = self.field(coord, 1., 2.4, -16)
        field.node.inputs['Roughness'].default_value = .55
        return self.feather(field, .336, .685, 0., 1., -15)

    def blend(self, fac, a, b, step):
        node = self.node('Mix', step)
        node.data_type = 'FLOAT'
        self.put(node, 0, fac)
        self.put(node, 2, a)
        self.put(node, 3, b)
        return node.outputs[0]

    def spread(self, field):
        # The strands still travel along ballistic rays. Alternate between
        # finite parts of the footprint as the supply rises and falls.
        links = [link.to_socket for link in self.fine.links]
        shift = self.math('SUBTRACT', field, .5, -11)
        launch = self.v('SCALE', (-.64, 1., 0.), shift, -10)
        wide, narrow, hair = (self.fan(launch, *params) for params in FANS)
        self.wide, self.hair = wide, hair
        share = self.feather(field, .35, .67, .23, .69, -10)
        strands = self.blend(.28, narrow, hair, -10)
        streams = self.blend(share, strands, wide, -9)
        self.fine = self.blend(_key(self.value('Spread', 0.), SPREAD), self.fine, streams, -8)
        for socket in links:
            self.link(self.fine, socket)

    def packets(self):
        # Local variation in the supply of loose soil. Long groups of rays
        # escape together. Each packet travels with the filaments inside it.
        m = self.math
        origin = self.xyz(PACKET_SEED[0], m('MULTIPLY', self.skim, PACKET_SEED[1], -14),
                          m('MULTIPLY', self.distance, 1. / PACKET_LENGTH, -14), -13)
        angular = self.v('SCALE', self.ray, PACKET_FREQUENCY, -13)
        point = self.v('ADD', angular, origin, -12)
        field = self.field(point, 1., 1.4, -11)
        field.node.inputs['Roughness'].default_value = .42
        field.node.label = 'Lift along ballistic rays'
        self.spread(field)
        self.tone(field)
        main = self.feather(field, .39, .67, .055, 2.32, -10)
        dose = self.supply(field)
        crest = m('ADD', 1.54, m('MULTIPLY', main, .48, -6), -5)
        packet = self.blend(dose, main, crest, -4)
        # A few long, coherent sheaves carry fine streaks within them.
        # Allow near-clear channels between the stronger moving groups.
        mass = self.blend(.36, self.wide, self.fine, -8)
        grouping = self.feather(mass, .13, .81, .49, 1.80, -7)
        fine = self.feather(self.hair, .41, .93, .94, 1.24, -7)
        return m('MULTIPLY', packet, m('MULTIPLY', grouping, fine, -6), -3)

    def tone(self, field):
        # Concentrated streaks pick up their group's tone within the two
        # shared dust colours. Keep the fine detail in the transmission.
        strength = _key(self.value('Group tone', 0.), TONE)
        group_colour = self.blend(.71, self.wide, field, -6)
        tint = self.blend(strength, self.fine, group_colour, -5)
        tint.node.label = 'Colour of a group of grains'
        self.link(tint, self.colour_factor)

    def rim(self):
        # The first spill is north of west. The southern sector opens as
        # the ground closes in. This angle is in site coordinates.
        north = self.v('DOT_PRODUCT', self.ray, (0., 1., 0.), -12)
        south = _key(self.value('Southern flow', 0.), SOUTH)
        gate = self.feather(north, -.07, .12, south, 1., -10)
        line = self.feather(self.blend(.50, self.fine, self.hair, -12), .56, .81, 0., 1., -11)
        strength = _key(self.value('Fine lift', 0.), STRANDS)
        emphasis = self.math('MULTIPLY', strength, line, -10)
        return self.math('MULTIPLY', gate, self.math('ADD', 1., emphasis, -9), -8)

    def falloff(self):
        # The trailing tips die at different ranges within the two factory
        # falloffs. Higher concentrations carry farther on the same arc.
        r, span = (self.outer.inputs[i].links[0].from_socket for i in (0, 2))
        end = self.math('ADD', .83, self.math('MULTIPLY', self.fine, .22, -12), -11)
        fraction = self.math('DIVIDE', r, span, -12)
        return self.feather(fraction, .71, end, 1., 0., -10)

    def lee(self):
        # Shared shield already splits the low stream around MARKER. The
        # taller southern piece clears a longer, slightly wider area.
        # Only the grazing particles are blocked.
        m = self.math
        down = self.v('DOT_PRODUCT', self.delta, self.ray, -12)
        cross = self.v('CROSS_PRODUCT', self.delta, self.ray, -12)
        side = self.v('DOT_PRODUCT', cross, (0., 0., 1.), -11)
        across = m('ABSOLUTE', m('ADD', side, .17, -10), step=-9)
        narrow = self.feather(across, .11, .57, 1., 0., -8)
        rise = self.feather(down, .0, 1.15, 0., 1., -10)
        tail = self.feather(down, 2.25, 5.9, 1., 0., -10)
        patch = m('MULTIPLY', narrow, m('MULTIPLY', rise, tail, -9), -7)
        # Concentrations on the flanks. Two different widths because the
        # taller cleft lies south of the lower one. Project these from the
        # stone in the instantaneous direction of the low stream.
        flank = m('ABSOLUTE', m('ADD', side, .065, -10), step=-9)
        skirt = m('MULTIPLY', self.feather(flank, .305, .46, 0., 1., -8),
                  self.feather(flank, .46, .87, 1., 0., -8), -7)
        run = m('MULTIPLY', self.feather(down, -1.25, .3, 0., 1., -8), tail, -7)
        skirt = m('MULTIPLY', skirt, m('MULTIPLY', run, 1.25, -6), -5)
        change = m('MULTIPLY', self.skim, m('SUBTRACT', skirt, patch, -4), -3)
        return m('ADD', 1., change, -2)

    def supply(self, field):
        # Profile of soil entrainment as we pass over the uneven bed. Read
        # it at launch, so a crest crossing the foreground runs over the
        # leg shadow later, with the low arc trailing the fast one.
        m = self.math
        lag = m('MULTIPLY', m('SUBTRACT', field, .5, -10), -24., -9)
        distance = m('ADD', self.distance, lag, -8)
        profile = self.node('ValToRGB', -7)
        profile.label = 'Lift at time of ejection'
        self.put(profile, 0, m('MULTIPLY', distance, 1. / 300., -8))
        ramp = profile.color_ramp
        ramp.interpolation = 'EASE'
        ramp.elements[0].color = ramp.elements[1].color = (0., 0., 0., 1.)
        for d, level in SURGES:
            ramp.elements.new(d / 300.).color = (level, level, level, 1.)
        return profile.outputs[0]

    def grazing(self):
        # A single mathematical sheet intersecting the lip of the double
        # hollow left a hard cut. Fade the low grains over their last few
        # centimetres of clearance. Rock tips still occlude by ray tracing.
        m = self.math
        site = self.nodes[PREFIX + '.Site'].outputs['Object']
        xy = self.v('SCALE', site, 1. / BED_WIDTH, -15)
        uv = self.v('ADD', xy, (.5, .5, 0.), -14)
        bed = self.node('TexImage', -13)
        bed.label = 'Height of the regolith in site space'
        bed.image = _bed_map()
        bed.extension = 'EXTEND'
        self.put(bed, 'Vector', uv)
        z = self.v('DOT_PRODUCT', site, (0., 0., 1.), -14)
        gap = m('SUBTRACT', z, bed.outputs['Color'], -12)
        settle = self.feather(gap, .012, .093, 0., 1., -11)
        # The low stream briefly thickens where it skims a rise.
        bank = self.feather(gap, .11, .32, 2.23, 1., -11)
        skim_gain = m('MULTIPLY', settle, bank, -10)
        strength = _key(self.value('Ground contact', 1.), CONTACT)
        return self.blend(m('MULTIPLY', strength, self.skim, -9), 1., skim_gain, -8)

    def apply(self):
        m = self.math
        group = m('MULTIPLY', self.packets(), self.rim(), -7)
        group = m('MULTIPLY', group, self.falloff(), -6)
        group = m('MULTIPLY', group, self.lee(), -4)

        # Interpolate the density multiplier back to exactly 1. The baked
        # motion, BSDFs and the two factory arcs continue unchanged into J.
        separate = _key(self.value('Separation', 1.), SEPARATION)
        gain = m('ADD', 1., m('MULTIPLY', separate, m('SUBTRACT', group, 1., -3), -2), -1)
        gain = m('MULTIPLY', gain, self.grazing(), 0)
        density = self.nodes[PREFIX + '.Density'].outputs[0]
        target = density.links[0].to_socket
        # Grains overlap along the line of sight. Soft saturation keeps the
        # highest concentrations translucent, even where both arcs cross.
        layer = target.node.inputs[0].links[0].from_socket
        column = m('MULTIPLY', layer, gain, 1)
        overlap = m('MULTIPLY', column, m('MULTIPLY', separate, .67, -1), 2)
        gain = m('DIVIDE', gain, m('ADD', 1., overlap, 3), 4)
        gain = m('MULTIPLY', gain, _key(self.value('Reach', 1.), REACH), 5)
        self.link(m('MULTIPLY', gain, _key(density, DENSITY), 6), target)

        # Only the response eases. Never change the linear Travel clock.
        for curve in density.id_data.animation_data.action.fcurves:
            if PREFIX + '.Travel' in curve.data_path:
                continue
            curve.extrapolation = 'CONSTANT'
            for key in curve.keyframe_points:
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'


def build():
    with base.collection('LIFE'):
        sheet = shared.dust_sheet('LIFE_D', location=base.DUST_HANDOFF,
                                  phase_frame=base.SPLICE)
        sheet.parent = base.site()
        base.orient_sheet(sheet)
        _track(sheet)
        tree = sheet.active_material.node_tree
        _Lift(tree).apply()
        base.clock(sheet, tree)
