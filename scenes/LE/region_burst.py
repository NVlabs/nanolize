"""BURST | first separation, 66.7 km, Atlantic tracking stations S2 and S3.

Re-profile the twelve gas.fan volumes in shared.staging. A single field on
Bloom joins their fronts. Volumes emit only, with a glossy return at the
motors. The air is too thin for buoyant, rolling smoke. The visible gas
expands along the nozzle axes, then bends at the pressure boundary.

All positions and directions are inherited. Shared sets reach and Thrust,
including the short first exposure at E142. The previous shot's clock
continues on S3. All time-varying shader inputs are native keyframes.
Lengths below are metres at unit reach. Time is relative to first separation, T+162.30 s.
"""
import math
from mathutils import Vector
import base as b

SEED = 506
N_RETRO, N_ULLAGE = 8, 4
SOFT_FRONTS = (3, 6)
FINGERS = (1, 5)
RINGS, SECTORS = 20, 28
BEND = .334
RETRO_SECONDS = .55
RETRO_GLOSS = .255
ULLAGE_CORE = (.076, .088, .057, .091)
# Trim only Balance for exposure changes. Thrust belongs to the stage rig.
FRONT_GAIN, RETRO_GAIN, ULLAGE_GAIN = .28, .21, .049
# Flow length, divergence slope, radiance. Each pair shares a fin fairing.
# Two tips are shorter. The two long free tails are Ullage 0 and 3.
RETRO = ((154, .717, .84), (165, .680, .95),
         (126, .615, .37), (158, .634, .60),
         (137, .709, .96), (154, .675, .89),
         (134, .646, .82), (117, .713, .61))
ULLAGE = ((102, .137, .94), (78, .147, .86),
          (85, .121, 1.), (119, .143, .94))
# Local radius of each emitting motor exit, as built by shared.saturn.
RETRO_RADIUS = .106
ULLAGE_RADIUS = .152


class Field:
    """Shader operations on sockets and constants in the motor's frame."""

    def __init__(self, o, gain, step):
        self.o = o
        mat = o.data.materials[0]
        mat.cycles.volume_step_rate = step
        self.tree = mat.node_tree
        self.link = self.tree.links.new
        self.new = self.tree.nodes.new
        self.nodes = self.tree.nodes
        self.em = next(n for n in self.nodes if n.type == 'EMISSION')
        self.gate = self.nodes['Thrust']
        self.balance = self.nodes['Balance']
        self.balance.inputs[1].default_value = gain
        self.balance.label = 'Balance'
        self.gate.label = 'Thrust'

        # Keep both live multipliers and the exit transform. Replace just
        # the scalar field and its colour. No changes to adjacent effects.
        tex = next(n for n in self.nodes if n.type == 'TEX_COORD')
        self.p = tex.outputs['Object']
        keep = (self.em, self.gate, self.balance, tex)
        for n in list(self.nodes):
            if n.type != 'OUTPUT_MATERIAL' and n not in keep:
                self.nodes.remove(n)
        self.t = self.timer()

    def set(self, dest, source):
        if hasattr(source, 'node'):
            self.link(source, dest)
        else:
            dest.default_value = source

    def timer(self):
        n = self.new('ShaderNodeValue')
        n.label = n.name = 'Seconds from first cut'
        v = n.outputs[0]
        for f in (0, b.N + 1):
            v.default_value = b.T(f) - b.FIRST_SPLIT
            v.keyframe_insert('default_value', frame=f)
        for fc in self.tree.animation_data.action.fcurves:
            if fc.data_path == v.path_from_id('default_value'):
                for pt in fc.keyframe_points:
                    pt.interpolation = 'LINEAR'
        v.default_value = b.T(1) - b.FIRST_SPLIT
        return v

    def m(self, op, *args):
        n = self.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate(args):
            self.set(n.inputs[i], v)
        return n.outputs[0]

    def mul(self, a, c, *others):
        p = self.m('MULTIPLY', a, c)
        for v in others:
            p = self.m('MULTIPLY', p, v)
        return p

    def add(self, a, c, *others):
        p = self.m('ADD', a, c)
        for v in others:
            p = self.m('ADD', p, v)
        return p

    def mad(self, a, c, d):
        return self.m('MULTIPLY_ADD', a, c, d)

    def sub(self, a, c):
        return self.m('SUBTRACT', a, c)

    def div(self, a, c):
        return self.m('DIVIDE', a, c)

    def sq(self, a):
        return self.mul(a, a)

    def smooth(self, v, left, right, a=0., c=1.):
        n = self.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        for i, f in enumerate((v, left, right, a, c)):
            self.set(n.inputs[i], f)
        return n.outputs[0]

    def unpack(self):
        n = self.new('ShaderNodeSeparateXYZ')
        self.link(self.p, n.inputs[0])
        return n.outputs

    def vec(self, *args):
        n = self.new('ShaderNodeCombineXYZ')
        for i, v in enumerate(args):
            self.set(n.inputs[i], v)
        return n.outputs[0]

    def noise(self, p, scale, detail=2.3, rough=.57):
        n = self.new('ShaderNodeTexNoise')
        line = p.type == 'VALUE'
        n.noise_dimensions = '1D' if line else '3D'
        self.link(p, n.inputs['W' if line else 'Vector'])
        for k, v in [('Scale', scale), ('Detail', detail), ('Roughness', rough)]:
            n.inputs[k].default_value = v
        return n.outputs['Fac']

    def mix(self, fac, lo, hi):
        n = self.new('ShaderNodeMixRGB')
        self.set(n.inputs[0], fac)
        self.set(n.inputs[1], lo)
        self.set(n.inputs[2], hi)
        return n.outputs[0]

    @staticmethod
    def label(**sockets):
        """Name useful branches for the next pass in the node editor."""
        for name, socket in sockets.items():
            socket.node.label = name.replace('_', ' ')

    def out(self, intensity, color):
        self.link(intensity, self.gate.inputs[0])
        self.set(self.em.inputs[0], color)
        self.o['flow_model'] = 'Free expansion'
        self.o['separation_epoch'] = b.FIRST_SPLIT
        self.arrange()

    def arrange(self):
        """Open the two controls at right, upstream branches by depth."""
        downstream = {node: [] for node in self.nodes}
        for link in self.tree.links:
            downstream[link.from_node].append(link.to_node)
        columns = {}
        depths = {}

        def depth(node):
            if node not in depths:
                depths[node] = max((1 + depth(dst) for dst in downstream[node]), default=0)
            return depths[node]

        for node in self.nodes:
            columns.setdefault(depth(node), []).append(node)
        for col, group in columns.items():
            for j, node in enumerate(group):
                node.hide = not (node.type in ('OUTPUT_MATERIAL', 'EMISSION', 'VALUE')
                                 or node in (self.gate, self.balance))
                node.location = (-242 * col, (len(group) - 1 - 2 * j) * (141 if col < 5 else 57))


def _trim_fan(o, r0, slope, length):
    # Closed guard around the new smooth gas.fan support, zero at its skin.
    for v in o.data.vertices:
        far = v.co.z < -1.
        r = r0+slope*length if far else r0
        f = r/math.hypot(v.co.x, v.co.y)
        v.co = (v.co.x*f, v.co.y*f, -length if far else 0.)
    o.data.update()


def _swept_fan(o, L, k, into):
    """Follow the bend and taper of the density field. The guard stays
    clear of the last visible contour, including at the interpolated rings.
    """
    verts = []
    faces = []
    for n in range(RINGS+1):
        t = n/RINGS
        d = L*t
        turn = BEND*d*t
        r = .178+(1.185-.824*t**5)*k*d
        for j in range(SECTORS):
            a = j*math.tau/SECTORS
            verts.append((r*math.cos(a)-turn*into.x,
                          r*math.sin(a)-turn*into.y, -d))
            if n:
                i = (n-1)*SECTORS+j
                h = (n-1)*SECTORS+(j+1)%SECTORS
                faces.append((i, i+SECTORS, h+SECTORS, h))
    faces.append(tuple(range(SECTORS)))
    faces.append(tuple(reversed(range(RINGS*SECTORS, len(verts)))))
    mesh = o.data
    mesh.clear_geometry()
    mesh.from_pydata(verts, [], faces)
    mesh.update()


def ullage(o, i):
    """Short hot throat and long optically thin spray of a canted solid."""
    L, k, level = ULLAGE[i]
    o.visible_glossy = True
    _trim_fan(o, .275, .302, L)
    g = Field(o, ULLAGE_GAIN, 5.)
    x, y, z = g.unpack()
    d = g.mul(z, -1)
    w = g.mad(k, d, ULLAGE_RADIUS)
    u, v = g.div(x, w), g.div(y, w)
    age = g.add(g.t, b.FIRST_SPLIT-b.ULLAGE)
    travel = g.mad(age, -(467., 411., 503., 436.)[i], d)

    # Pressure varies along the stream. Resolve the finer streaks
    # across the cool sleeve in angle space. Each parcel keeps its
    # launch angle. Both views sample the same absolute motor clock.
    flow = g.mad(travel, .00453, SEED*.01+i*7.2)
    packet = g.noise(flow, .97, 1.05)
    # Faster variations in the feed are carried out along the jet.
    # Develop them past the lip so the bright kernel stays on the motor.
    pulse = g.noise(g.mad(travel, .0127, 9.73*i+.16), 1., .86, .48)
    free = g.smooth(d, .85, 13.6)
    lean = g.mul(g.add(g.mul(g.sub(packet, .5), .49),
                       g.mul(g.sub(pulse, .5), .28)), free)
    a = g.mad(lean, (.83, -.34, .96, -.73)[i], u)
    c = g.mad(lean, (.32, .89, -.41, -.61)[i], v)
    q2 = g.add(g.sq(a), g.sq(c))
    p = g.vec(a, c, g.mad(flow, .397, g.mul(packet, .274)))
    streak = g.noise(p, 4.87, 2.11, .61)
    lanes = g.smooth(streak, .315, .716, .075, 1.935)
    pressure = g.smooth(packet, .212, .79, .65, 1.35)
    # A pinched, hotter column within a translucent, cooler sheath. Most
    # of the longitudinal contrast belongs to the middle of the spray.
    relief = g.mul(free, g.smooth(d, .31*L, .86*L, 1., .19))
    surge = g.mul(relief, g.smooth(pulse, .28, .71, -.62, .63))
    radius2 = g.mul(pressure, ULLAGE_CORE[i], g.mad(surge, .38, .604))
    hot = g.smooth(q2, .0, radius2, 1., 0.)
    skin = g.smooth(g.mul(q2, g.mad(lanes, -.53, 1.55)), .016, .51, .128, 0.)
    skirt = g.smooth(q2, .077, 2.38, .024, 0.)
    beam = g.mul(hot, g.mad(lanes, .87, .436), g.mad(surge, .93, 1.))
    radial = g.add(beam, g.mul(g.add(skin, skirt), lanes))

    tip = g.smooth(g.mad(age, -913., d), -16., 0., 1., 0.)
    end = g.smooth(d, .225*L, L, 1., 0.)
    # Weakening gas near the mouth, a last travelling tail and then
    # the same extinction instant for all four motors at T+166.10.
    cool = b.ULLAGE_OUT-b.FIRST_SPLIT
    drop = (.196, .229, .213, .179)[i]
    trail = g.smooth(g.mad(d, -.00114, g.t), cool-drop, cool+.012, 1., .038)
    expiry = g.mul(trail, g.smooth(g.t, cool-.048, cool, 1., 0.))
    core = g.smooth(d, .24, (4.23, 5.36, 3.6, 4.81)[i], 6.7, 1.)
    ignition = g.smooth(age, .0, .49, 3.35, 1.)
    light = g.mul(g.div(4.18*level, g.sq(w)), radial, pressure, tip, end, expiry, core, ignition)
    warmth = g.smooth(d, .35, (25., 21., 28., 36.)[i], 1., 0.)
    warmth = g.mul(warmth, g.smooth(q2, .042, .695, 1., .24))
    color = g.mix(warmth, (.569, .762, 1., 1.), (1., .864, .646, 1.))
    g.label(Advected_pressure=pulse, Core_radius_squared=radius2, Hot_column=beam)
    g.label(Exit_profile=radial, Lanes=lanes, Ignition=tip, Jet_extent=end,
            Hot_packets=pressure, Final_packet=expiry, Radiance=light)
    g.out(light, color)


def retro(o, i):
    """Forward jet and its pressure front. Cooling gas shears back after cut."""
    L, k, level = RETRO[i]
    into = o.rotation_quaternion.inverted() @ Vector((0., 0., 1.))
    o.visible_glossy = True      # Catch the motor on metal in grazing reflection.
    _swept_fan(o, L, k, into)
    g = Field(o, RETRO_GAIN, 7.)
    x, y, z = g.unpack()
    d = g.mul(z, -1.)
    t = g.div(d, L)
    # Flight velocity is along the stack. Project into each nozzle frame.
    turn = g.mul(g.sq(t), BEND*L)
    u = g.mad(turn, into.x, x)
    v = g.mad(turn, into.y, y)
    w = g.mad(d, k, RETRO_RADIUS)
    a, c = g.div(u, w), g.div(v, w)
    q2 = g.add(g.sq(a), g.sq(c))
    # Each pair develops a different leading fold. Gas at the rim moves
    # less quickly in the axial direction than the stream on centreline.
    speed = (1.08, 1.19, .91, 1.03, .98, 1.17, 1.02, .94)[i]
    travel = g.mad(g.t, -speed, t)
    # Coordinates in velocity space. After expansion the outer layer
    # turns back, drawing out the pressure folds on the leading face.
    p = g.vec(g.mad(a, 1.44, SEED*.011+i*4.22), g.mul(c, 1.44), g.mul(travel, 1.73))
    wave = g.noise(p, 1.93, 2.71)
    r = g.vec(g.mad(a, 1.07, i*4.71), c, g.mad(travel, .71, g.mul(wave, .58)))
    fine = g.noise(r, 16.9, 3.14, .623)
    ripple = g.mad(wave, .493, g.mad(fine, .34, -.4165))
    q = g.mul(q2, g.mad(ripple, 1.08, 1.))
    # More energetic in the core, shock compression at the end of the
    # path. Part of the envelope fades into the neighbouring lobe.
    bend = g.mad(q, .272, t)
    advance = g.smooth(g.t, .16, .45/speed, .081, -.012)
    # The shorter pair is intercepted earlier at the stagnation surface.
    if i >= 6:
        advance = g.add(advance, .061 if i == 6 else .043,
                        g.smooth(g.t, .333, .731, .0, .076))
    bow = g.add(bend, advance)
    # The forward edge meets the oncoming flow first. The outer
    # flank runs on, opening a longer and less luminous spray.
    wind = g.mad(a, into.x, g.mul(c, into.y))
    leading = g.mad(wind, (.151, .128, .096, .1, .115, .08, .131, .12)[i], bow)
    front = g.mad(ripple, 1.16 if i in (0, 5) else 1.03, leading)
    width = g.mad(g.m('POWER', t, 5), -.84, 1.115)
    bound = g.smooth(g.div(q2, g.sq(width)), .63, 1., 1., 0.)
    side = g.mul(g.smooth(q, .08, 1.04, 1., 0.), bound)
    if i in SOFT_FRONTS:
        cap = g.smooth(front, .609, .871, 1., 0.)
    else:
        cap = g.smooth(front, .706, .812, 1., 0.)
    edge = g.mul(cap, g.smooth(t, .89, 1., 1., 0.))
    shoulder = g.smooth(front, .42, .694, .43, 1.08)
    # Keep the pressure crest inside the wispy leading front. A broken
    # layer of hotter gas is compressed just behind it, like the arcs
    # seen through the tracking lens in S69-39957.
    ridge = (.726, .746, .751, .719, .698, .767, .737, .722)[i]
    crest = g.mad(ripple, .71 if i in (0, 5) else .54, leading)
    curl = g.smooth(g.m('ABSOLUTE', g.sub(crest, ridge)), .006, .034, 4.35, 0.)
    if i in (0, 4):
        # Seen obliquely, the pressure fold doubles back on itself.
        # Its tenuous inner edge breaks up before the luminous crest.
        fold = g.mad(wind, .157, g.mad(ripple, -.18, bow))
        rind = g.smooth(g.m('ABSOLUTE', g.sub(fold, .636)), .0, .024, 3.32, 0.)
        curl = g.mad(rind, g.smooth(g.t, .285, .583, 1., 0.), g.mul(curl, .73))
    filaments = g.mul(g.smooth(wave, .357, .68, .055, 1.83),
                      g.smooth(fine, .374, .657, .036, 1.98))
    # At the rim, parcels peel away progressively from the hot stream.
    # Resolve wide gaps as well as the finer streaks. Slow gas on the
    # inside of a fold trails the crest as the paired jets fan out.
    drift_rate = {0: -.51, 1: .87, 4: .65, 5: -.39}
    if i in drift_rate:
        shear = g.mad(t, g.mad(wave, .95, -.33), g.mul(travel, .63))
        folded = g.vec(g.mad(shear, drift_rate[i], a),
                       g.mad(shear, -.54, c), g.mad(travel, .52, i*2.7))
        ribbons = g.noise(folded, 4.12, 2.14, .58)
        opened = g.mul(g.smooth(t, .175, .57),
                       g.smooth(g.t, .125, .516, .41, .94))
        band = g.smooth(ribbons, .406, .681, .042, 1.92)
        filaments = g.mul(filaments, g.mad(opened, g.sub(band, 1.), 1.))
        # Let the thin flank of one pair cool sooner. Keep the forward
        # fold luminous as the lower-density gas behind it disperses.
        shoulder = g.mul(shoulder, g.mad(opened, -.72 if i < 2 else -.49, 1.))
        curl = g.mul(curl, g.mad(opened, .77 if i < 2 else .39, 1.))
        g.label(Sheared_ribbons=ribbons, Opening=opened)
    # Release the source, leaving the last packet of gas travelling on.
    release = g.mul(g.sub(g.t, RETRO_SECONDS), 204.)
    dying = g.smooth(g.sub(d, release), -4., 43.)
    cool = (-.038, .022, -.008, -.041, .009, -.022, -.041, -.031)[i]
    fade = g.smooth(g.t, .466+cool, .809+cool, 1., .009)
    # Small sources are unresolved at first light. Keep radiance high
    # through the brief transient when the source is still filling.
    ignition = g.smooth(g.t, 0., .108, 22., 1.)
    shut = g.smooth(g.t, .499, RETRO_SECONDS, 1., 0.)
    narrow = g.smooth(g.t, .014, .143, .079, .047)
    angles = g.add(g.smooth(q, .003, narrow, 1., 0.),
                   g.smooth(q, .014, .479, .184, 0.))
    root = g.mul(angles, g.smooth(fine, .18, .81, .51, 1.56), g.smooth(wave, .24, .85, .18, 1.64))
    root_gain = g.smooth(g.t, .018, .195, 3.81, 1.63)
    nozzle = g.smooth(t, .008, .134, root_gain, .68)
    core = g.mul(g.div(42.*level, g.sq(w)), ignition, shut, root, nozzle)

    # The shorter pair sheds its heat faster after interception.
    # Leave a brief transparent notch between the larger lobes.
    if i >= 6:
        fade = g.mul(fade, g.smooth(g.t, .312, .655, 1., .125))
    plume = g.mul((.019 if i >= 6 else .038)*level,
                  side, edge, g.add(shoulder, curl), filaments)
    # A thin extension alongside each of the two faster lobes. Gas
    # follows the same path as the lobe and remains attached at its base.
    if i in FINGERS:
        drift = g.mad(t, .54, -.377)
        dist2 = g.add(g.sq(g.mad(drift, -.77 if i == 1 else .94, a)),
                    g.sq(g.mad(drift, 1.45, c)))
        fade_start, fade_end = (.718, .89) if i == 5 else (.785, .948)
        finger = g.mul(g.smooth(g.add(dist2, g.mul(ripple, .068)), .001, .029, .018, 0.),
                     g.smooth(t, .3, .65), g.smooth(g.mad(ripple, .37, t), fade_start, fade_end, 1., 0.),
                     g.smooth(t, .94, 1., 1., 0.), filaments, bound)
        plume = g.add(plume, finger)
    color = g.mix(g.smooth(q, .09, .79, 1., 0.), (.461, .688, 1., 1.), (1., .917, .832, 1.))
    fire = g.add(g.mul(core, edge, bound), g.mul(plume, dying, fade))
    # Preserve a sliver of the fairing in the flare. The direct ray
    # stays white. Reduce just the return in specular reflections.
    glossy = g.new('ShaderNodeLightPath').outputs['Is Glossy Ray']
    g.label(Nozzle=core, Pressure_fold=curl, Shell=edge, Veil=plume,
            Streaks=filaments, Cutoff=shut, Moving_front=dying, Radiance=fire)
    g.out(g.mul(fire, g.mad(glossy, RETRO_GLOSS-1., 1.)), color)


def joint(o):
    """A luminous pressure sheet over a thinner interior. The four streams
    meet at the joint, spill sideways and peel back into long, cool lanes.
    """
    # Same support and expansion as the first pass. Coordinates below are
    # expressed in units of reach, 88 m across and 68 m along the stack.
    for v in o.data.vertices:
        v.co.x *= 2.04
        v.co.y *= 2.04
        v.co.z = v.co.z*2.46-.37
    o.data.update()
    g = Field(o, FRONT_GAIN, 6.)
    x, y, z = g.unpack()
    r2 = g.add(g.sq(x), g.sq(y))
    axis = g.mul(g.add(x, y), math.sqrt(.5))
    cross = g.mul(g.sub(x, y), math.sqrt(.5))

    # In the expanding frame the gas moves aft. Larger folds open out
    # first and fine threads follow their curvature into the wake.
    flow = g.mad(g.t, 1.06, g.mul(z, .426))
    sweep = g.mad(z, .168, g.mad(g.t, -.38, 1.22))
    a, c = g.mul(x, sweep), g.mul(y, sweep)
    wave = g.noise(g.vec(a, c, flow), 2.62, 2.45)
    folds = g.vec(g.mad(a, 1.56, wave), g.mad(c, 1.71, wave), g.mad(wave, .7, flow))
    fine = g.noise(folds, 6.28, 3.24, .62)
    shear = g.noise(g.vec(g.mad(a, 1.86, g.mul(fine, .31)), g.mad(c, 2.33, wave),
                          g.add(g.mul(flow, .75), g.mul(fine, .25))), 14., 2.12, .64)
    breakup = g.mad(shear, .102, g.mad(fine, .222, g.mad(wave, .713, -.5185)))

    # One ridge for each pair in the S-IC fairings. The two shorter
    # opposing streams carry less forward momentum. Split their cap down
    # the centre as the longer pair overtakes them on either side.
    streams = g.sq(g.div(g.mul(x, y, 2.), g.add(r2, .051)))
    bias = g.mad(axis, .072, g.smooth(g.m('ABSOLUTE', cross), .05, .785, .55, .071))
    forward = g.mul(streams, bias)
    along = g.add(axis, g.mul(breakup, .34), g.mul(cross, .118), g.mul(z, .082))
    saddle = g.mul(g.smooth(g.t, .415, .816, 1., .34),
                   g.smooth(g.m('ABSOLUTE', cross), .0, 1.34, 1., .25),
                   g.smooth(z, -.68, .374))
    cuts = g.add(g.smooth(g.m('ABSOLUTE', g.add(along, .486)), 0., .164, .31, 0.),
                 g.smooth(g.m('ABSOLUTE', g.sub(along, .364)), 0., .12, .23, 0.),
                 g.smooth(g.m('ABSOLUTE', g.sub(along, .987)), 0., .162, .218, 0.))
    point = g.mul(g.smooth(g.add(r2, g.mul(breakup, .073)), .0, .153, -.128, 0.),
                  g.smooth(g.t, .471, .724, 1., .121))
    # The pair with the shortest reach bleeds momentum before the
    # larger lobes. As it cools, the forward sheet opens between them.
    trough = g.mad(cross, .057, g.mad(breakup, .18, axis))
    spill = g.mul(g.smooth(g.m('ABSOLUTE', trough), .045, .47, 1., 0.),
                  g.smooth(g.t, .09, .685, .078, .354))
    arrival = g.add(z, g.mad(r2, .444, -.353), g.sub(breakup, forward),
                    g.mul(cuts, saddle), point, spill)
    cap = g.smooth(arrival, -.16, .187, 1., 0.)

    # Streamline coordinates, gently bowed by the wide folds. The
    # irregular outer strands outlive the steadily fed interior.
    bunch = g.noise(g.vec(g.mul(a, .816), g.add(c, .738), g.mul(flow, .154)), 3.81, 2.22, .53)
    filament = g.noise(g.vec(g.mad(bunch, .185, a), g.mad(wave, .052, c),
                             g.mad(flow, .112, g.mul(wave, .024))), 26., 2.05, .59)
    lane = g.mul(g.smooth(bunch, .336, .72, .128, 2.46),
                 g.smooth(filament, .345, .72, .084, 2.6))
    trace = g.smooth(arrival, -1.03, .117, 1., .104)
    aft = g.smooth(arrival, -2.58, -.08)
    lip = g.smooth(g.m('ABSOLUTE', g.sub(arrival, .061)), .011, .078, 1., 0.)
    glancing = g.smooth(g.m('ABSOLUTE', g.sub(arrival, .161)), .004, .032, 1., 0.)
    threads = g.mul(glancing, g.smooth(shear, .36, .71, .012, 1.57))
    rad = g.smooth(g.add(r2, breakup), .096, 2.371, 1., 0.)
    bound = g.add(g.mul(r2, .25), g.mul(g.sq(g.add(z, .37)), .17))
    side = g.smooth(bound, .61, .979, 1., 0.)
    texture = g.mul(g.smooth(wave, .28, .69, .053, 1.87), g.smooth(fine, .3, .704, .03, 1.82),
                    g.smooth(shear, .287, .7, .055, 1.76))
    release = g.smooth(g.t, .433, .762, 1., .012)
    edge = g.smooth(g.t, .526, .835, 1., .107)
    shear_drop = g.smooth(g.t, .468, .821, .0, .96)
    remnants = g.mul(g.smooth(bunch, .274, .718, .105, 1.57),
                      g.smooth(filament, .323, .73, .08, 1.69))
    lace = g.mad(shear_drop, g.sub(remnants, 1.), 1.)
    energy = g.add(g.mul(cap, g.m('POWER', aft, 2.33), release,
                         g.mad(trace, g.mad(lane, .941, -.503), .535)),
                   g.mul(g.mad(lip, 3.07, g.mul(threads, 4.18)), edge, lace))

    # A narrow, transient white seam. The gas behind it thins quickly
    # along the axis while the pressure ridges travel past the flanks.
    early = g.smooth(g.t, 0., .174, 4.31, 1.)
    inner = g.smooth(r2, .105, 1.96, 1., .096)
    streak = g.smooth(g.m('ABSOLUTE', cross), .09, .625, 1., 0.)
    patches = g.add(g.smooth(g.m('ABSOLUTE', g.sub(along, .772)), .05, .304, 1., 0.),
                    g.smooth(g.m('ABSOLUTE', g.add(along, .716)), .07, .262, .94, 0.))
    ridges = g.mul(streak, patches, 1.495)
    heart = g.smooth(g.add(r2, g.mul(5.19, g.sq(g.sub(z, .016))), g.mul(breakup, .15)),
                     .008, .184, 1., 0.)
    hot = g.smooth(g.t, .168, .449, 1., 0.)
    hollow = g.smooth(g.add(r2, g.sq(g.add(z, .756))), .024, .68, .171, 1.)
    # Cooling is fastest in the channel between the paired streams.
    relief = g.smooth(g.m('ABSOLUTE', along), .055, .41, .139, 1.)
    emission = g.mul(energy, rad, side, texture, hollow, g.mad(inner, relief, ridges), .102)
    # The initial transverse pressure pulse is much hotter and more
    # compact than the folded front. It spreads off the opening seam,
    # losing heat to expansion well before the retros burn out.
    plane = g.add(z, g.mad(r2, .231, -.009), g.mul(breakup, .491))
    arc = g.smooth(g.m('ABSOLUTE', plane), .012, .098, 1., 0.)
    strip = g.mul(arc, g.smooth(g.mad(breakup, .37, r2), .064, .497, 1., 0.),
                  g.smooth(wave, .307, .718, .186, 1.85),
                  g.smooth(g.t, .002, .119, 4.98, .558))
    # The cavity grows outwards from the feed line. A last arc stays
    # bright at each shoulder after the centre has gone transparent.
    vent = g.smooth(g.t, .204, .445, -.16, .366)
    vented = g.smooth(g.m('ABSOLUTE', along), vent, g.add(vent, .195), .108, 1.)
    flash = g.mul(g.mad(heart, g.mad(wave, 1.39, .197), strip), hot, vented)
    fresh = g.mul(g.smooth(arrival, -.97, .085, .083, 1.),
                  g.add(g.mul(inner, .882), ridges, g.mul(lip, .276)))
    heat = g.mul(g.add(fresh, heart, strip), g.mad(shear_drop, -.377, 1.))
    color = g.mix(heat, (.151, .457, 1., 1.), (1., .936, .904, 1.))
    g.label(Four_streams=forward, Lobe_breaks=cuts, Front=arrival, Expansion_channel=relief, Separation=spill,
            Compressed_lip=lip, Filaments=lane, Fragmentation=lace,
            Pressure_ridges=ridges, Seam=flash, Opening_arc=strip, Rear_hollow=hollow,
            Sheet=emission, Heat=heat)
    g.out(g.mul(g.add(emission, flash), early), color)


def _retire(o, last):
    # The stage gate is zero for an entire shutter before this
    # reduction begins. Preserve the factory scale curves and visibility.
    # Use delta scale to avoid tracing empty volumes downrange.
    for f, scale in ((last, 1.), (last+1., .008)):
        o.delta_scale = (scale,)*3
        o.keyframe_insert(data_path='delta_scale', frame=f)
    o.delta_scale = (1.,)*3


def build():
    """Reuse the thirteen factory volumes in BURST. Only ullage survives the cut."""
    if b.SID not in ('S2', 'S3'):
        return
    rig = b.fx('Stage')
    for i in range(N_ULLAGE):
        o = rig['Ullage'+str(i)]
        ullage(o, i)
        if b.SID == 'S3':
            _retire(o, b.frame_at(b.ULLAGE_OUT+.22))
    if b.SID == 'S2':
        for i in range(N_RETRO):
            retro(rig['Retro'+str(i)], i)
        joint(rig['Bloom'])
        for k in ['Bloom']+['Retro'+str(i) for i in range(N_RETRO)]:
            _retire(rig[k], b.frame_at(b.FIRST_SPLIT+1.))
    print('BURST %s | %d existing volumes | %d polygons' % (
        b.SID, len(b.owned('BURST')), sum(len(o.data.polygons) for o in b.owned('BURST'))))
