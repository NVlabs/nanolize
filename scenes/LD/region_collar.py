"""D177, S3 f36. Water in the expanding air behind the S-II shoulder.

The grid transports the water. A reconstructed pressure change sets the
fraction visible as droplets. The same grid rolls over and carries them
away. All coordinates are in the rotating flight frame. Scattering only.
"""
from math import tau

import bpy
import base as b
import shared as s

SHOT, PREFIX = 'S3', 'COLLAR_Mist'
SECTORS = 18               # layout and start/stop stagger from shared, seed 912
# In the shared source order the first three are 9, 2 and 3 and the last
# two to shut off are 11 and 16. Their stagger is in the bake.
SEED = 506
TRANSPARENT_HITS = 24
RES = 296                  # MIST_BOX, .206 m
SWIRL, DECAY = .74, .215   # entrainment, nominal evaporation time in s
AXIAL = 1.62               # local axial reach calibration about MIST_Z
EXTINCTION = .886          # m^-1 at unit water density
BEND = .146                # curvature of the expansion front
SKIRT_FRACTION = .162

# Time in seconds relative to Mach one, liquid fraction relative to the
# shared Mach envelope, aft travel of pressure recovery in metres.
# Recovery accelerates down the hull as the last two sources turn off.
# Relax the extra thinning in the last 0.4 s. The water grid and shared
# envelope are both already drying out, leaving one transparent peel.
_START, _PEAK, _RELEASE, _CLEAR = b.MIST_TIMES
RECOVERY = (
    (_START-_PEAK, .88, 0.), (-.38, .48, 0.), (-.16, .716, 0.),
    (-1/24, .914, 0.), (0., 1.128, 0.), (1/24, .86, 0.), (3/24, .665, 0.),
    (6/24, .555, .86), (9/24, .702, 4.27), (_RELEASE-_PEAK, 1.18, 9.25),
    (15/24, 1.89, 14.88), (17/24, 1.53, 19.63), (_CLEAR-_PEAK, 0., 30.),
)

ONSET = (
    (_START-_PEAK, 1.), (-.48, .99), (-.36, .94), (-.255, .64), (-.145, 0.))

# Distance behind station 73.1 of the 90th percentile of simulated
# water mass outside r=5.05 m, including the axial stretch. Relative to
# the peak position. Sampled every few frames from the 296-cell bake.
TRANSPORT = tuple(((f - 36) / 24., metres - 12.8) for f, metres in (
    (22, 1.3), (25, 2.8), (28, 5.0), (31, 7.6), (34, 10.8), (36, 12.8),
    (39, 16.), (42, 18.8), (45, 22.), (48, 25.8), (51, 29.3), (54, 32.2),
    (58, 36.1)))

# Body angle, relative humidity, first saturation and residual moisture.
# Use separate channels of a single native table for these three fields.
# Three warm-side scallops, broader port rolls and gaps between them.
HUMIDITY = (
    (  0, .59, .34, .43), ( 20, .93, .76, .07), ( 53, .09, 1., .0),
    ( 72, .77, .51, .04), (108, .56, .02, .01), (141, .41, .0, .015),
    (168, .94, .39, .07), (186, .54, 1., .17), (195, .39, .74, .22),
    (220, .81, .095, .55), (248, .44, .035, .08), (271, .92, .69, .03),
    (286, .89, .96, .04), (293, .96, .49, .08), (318, .08, .025, .63),
    (330, .75, .095, 1.), (341, .135, .23, .88), (360, .59, .34, .43))


def _droplets(stack):
    mat = s.exhaust_material(PREFIX, 'mach', stack=stack,
                              color=(.978, .992, .999), density=EXTINCTION)
    pv = next(n for n in mat.node_tree.nodes if n.type == 'PRINCIPLED_VOLUME')
    # gas.material has already sampled this grid with an Attribute node.
    # A second multiplication by it loses the thin sheet across the checks.
    pv.inputs['Density Attribute'].default_value = ''
    mat.cycles.volume_step_rate = 1.48
    return mat


class _Field:
    """Scalar maths on the baked water field. Outputs are native sockets."""
    def __init__(self, mat):
        self.tree = mat.node_tree
        self.node = self.tree.nodes.new
        self.link = self.tree.links.new

    def calc(self, code, *args):
        n = self.node('ShaderNodeMath')
        n.operation = code
        for value, socket in zip(args, n.inputs):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                self.link(value, socket)
        return n.outputs[0]

    def ramp(self, name, value, low, high, start=0., end=1., mode='SMOOTHSTEP'):
        n = self.node('ShaderNodeMapRange')
        n.label = name
        n.interpolation_type = mode
        n.clamp = True
        self.link(value, n.inputs[0])
        for i, x in enumerate((low, high, start, end), 1):
            n.inputs[i].default_value = x
        return n.outputs[0]

    def control(self, name, col, keys=RECOVERY):
        n = self.node('ShaderNodeValue')
        n.name = n.label = name
        for row in keys:
            f = 1 + (_PEAK + row[0] - b.T0[SHOT]) * b.FPS * b.SLOW
            n.outputs[0].default_value = row[col]
            n.outputs[0].keyframe_insert('default_value', frame=f)
        return n.outputs[0]


def _humidity(field, x, y, d, wet, grid):
    """Compressed, entrained air. A small local change in humidity strongly
    changes the onset of condensation. This only modulates water in the bake.
    Stretch the eddies axially, with divergence as they come off the taper.
    """
    op = field.calc
    drift = field.control('Travel along slipstream (m)', 1, TRANSPORT)
    stretch = op('DIVIDE', 1., op('MULTIPLY_ADD', d, .031, 1.))
    co = field.node('ShaderNodeCombineXYZ')
    field.link(op('MULTIPLY', x, stretch), co.inputs[0])
    field.link(op('MULTIPLY', y, stretch), co.inputs[1])
    along = op('MULTIPLY_ADD', grid, -1.29, op('MULTIPLY', op('SUBTRACT', d, drift), .162))
    field.link(along, co.inputs[2])
    variation = field.node('ShaderNodeTexNoise')
    variation.label = 'Moisture in shear layers'
    variation.noise_dimensions = '3D'
    variation.inputs['Scale'].default_value = 1.43
    variation.inputs['Detail'].default_value = 2.2
    variation.inputs['Roughness'].default_value = .603
    field.link(co.outputs[0], variation.inputs['Vector'])
    fibres = field.ramp('Cold filaments', variation.outputs['Fac'], .343, .657, -.65, .65)
    return field.ramp('Humidity', op('ADD', wet, fibres), -.07, 1.17, .06, 1.03, 'LINEAR')


def _surroundings(field, stack, grid):
    """Actual station and radius, independent of each frame's grid bounds."""
    op = field.calc
    tc = field.node('ShaderNodeTexCoord')
    tc.object = stack
    sep = field.node('ShaderNodeSeparateXYZ')
    field.link(tc.outputs['Object'], sep.inputs[0])
    x, y, z = sep.outputs
    d = op('SUBTRACT', b.MIST_Z, z)
    r = op('SQRT', op('MULTIPLY_ADD', x, x, op('MULTIPLY', y, y)))
    # No collision obstacles in the free-air sim. Exclude the metal from the
    # optical field, including the increase in radius from 3.30 to 5.03 m.
    body_r = field.ramp('Taper', z, b.TAPER, b.SHOULDER,
                        b.DIAM*.5, b.III_D*.5, 'LINEAR')
    air = field.ramp('Outside skin', op('SUBTRACT', r, body_r), 0., .16)
    angle = op('MULTIPLY_ADD', op('ARCTAN2', y, x), 1./tau, 1.)
    # Small crossflow in the boundary layer pulls one edge obliquely.
    turn = op('FRACT', op('MULTIPLY_ADD', d, -.0019, angle))
    n = field.node('ShaderNodeValToRGB')
    n.label = 'Uneven drying around the shoulder'
    field.link(turn, n.inputs['Fac'])
    ramp = n.color_ramp
    ramp.interpolation = 'CARDINAL'
    for a, h, first, last in HUMIDITY:
        if a == 0:
            knot = ramp.elements[0]
        elif a == 360:
            knot = ramp.elements[-1]
        else:
            knot = ramp.elements.new(a/360)
        knot.color = (h, first, last, 1.)
    layers = field.node('ShaderNodeSeparateColor')
    layers.mode = 'RGB'
    field.link(n.outputs[0], layers.inputs[0])
    sector, first, last = layers.outputs[:3]
    wet = _humidity(field, x, y, d, sector, grid)
    return d, r, air, sector, wet, first, last


def _lip(field, d, r, wet, grid, recovery, sector, onset):
    # Behind the small-radius crown the expansion front curves back. A wet
    # parcel reaches its dew point sooner. There is no shell outside the gas.
    op = field.calc
    offset = op('SUBTRACT', r, sum(b.MIST_R)*.5)
    # The front follows the circumferential change in pressure more
    # closely than the small turbulent fluctuations behind it do.
    phase = op('MULTIPLY_ADD', sector, -.66, 1.12)
    phase = op('MULTIPLY_ADD', wet, -.37, phase)
    phase = op('MULTIPLY_ADD', grid, -.86, op('ADD', phase, recovery))
    # Break up the dry outer rim without scalloping the attached crown.
    mix = field.ramp('Separation into the slipstream', r, 7.24, 11.51)
    shear = op('MULTIPLY_ADD', wet, -1.92, 1.27)
    phase = op('MULTIPLY_ADD', mix, shear, phase)
    front = op('MULTIPLY_ADD', offset, op('MULTIPLY_ADD', offset, BEND, .44), phase)
    distance = op('SUBTRACT', d, front)
    # Fresh condensation falls to half its peak in 0.54 m normal to
    # the front. Axial extent grows as the front turns towards
    # the streamlines. A small undulation in the flow shifts the onset.
    slope = op('MULTIPLY_ADD', offset, 2*BEND, .44)
    normal = op('DIVIDE', distance, op('SQRT', op('MULTIPLY_ADD', slope, slope, 1.)))
    boundary = op('DIVIDE', normal, op('MULTIPLY_ADD', recovery, .91, 1.))
    cold = field.ramp('Dew point', boundary, -.112, .097, .002, 1.)
    # Peak condensation immediately aft of the expansion wave. The dry
    # boundary layer at the metal contributes much less to this crest.
    cooling = field.ramp('Cold air', normal, .16, .924, 23.7, 0.)
    separation = field.ramp('Clear of wall', r, 4.42, 6.12)
    # The first water flashes close to the skin. The clear boundary
    # layer develops as the expansion away from the metal grows.
    wall = op('SUBTRACT', .58, separation)
    separation = op('MULTIPLY_ADD', onset, wall, separation)
    # When the front sweeps aft, the high-contrast crest collapses.
    # Only water already in the wake survives the full strip.
    drop = field.ramp('Pressure loss', recovery, .04, 3.74, 1., 0.)
    # A short-lived saturated sheet and much thinner turbulent water
    # evaporating behind it. Clearances in the sheet carry through aft.
    flow = field.ramp('Wake in cool air', distance, .85, 7.66, 1.05, .478)
    transfer = field.ramp('Rewarming', recovery, .55, 6.0, 0., .55)
    flow = op('MULTIPLY_ADD', onset, 2.85, flow)
    skin = field.ramp('Cloud folds', wet, .285, .90, .022, 1.86)
    condensation = op('MULTIPLY', skin, op('ADD', flow, transfer))
    base = op('MULTIPLY_ADD', skin, .60, .36)
    rollover = field.ramp('Breaking wave', r, 7.39, 10.72, 1., .024)
    core = op('MULTIPLY', op('MULTIPLY', separation, base), rollover)
    peak = op('MULTIPLY_ADD', op('MULTIPLY', cooling, drop), core, condensation)
    # Forward scattering rises as the nascent droplets grow downstream.
    # Finite thickness of the leading wave and saturation in its lee.
    scatter = field.ramp('Droplet growth', normal, .24, 1.67, .29, .736)
    scatter = op('MULTIPLY_ADD', mix, .145, scatter)
    return op('MULTIPLY', cold, peak), scatter


def _skirt(field, d, r, wet, grid, recovery):
    # Moisture survives longer in the returning folds. Quicker drying in
    # diluted gas breaks the skirt at the edges as the pressure recovers.
    op = field.calc
    depth = op('MULTIPLY_ADD', recovery, -.79, d)
    humid = field.ramp('Saturated air near taper', depth, 4.56, 10.36, .72, .0)
    wet = op('MAXIMUM', wet, humid)
    exposure = op('MULTIPLY_ADD', wet, -11.3, op('ADD', depth, 6.22))
    exposure = op('MULTIPLY_ADD', grid, -4.42, exposure)
    decay = field.ramp('Entrained dry air', exposure, 5.3, 11.65, 1., SKIRT_FRACTION)
    edge = field.ramp('Outer mixing layer', r, 10.38, 13.63, 1., .038)
    dilution = field.ramp('Uneven stripping', depth, 3.1, 14., .24, 1.)
    margin = op('MULTIPLY_ADD', wet, 1.70, -.94)
    folds = op('MULTIPLY_ADD', dilution, margin, 1.)
    mixed = field.ramp('Loss in sparse gas', grid, .011, .178, 1.16, 1.46)
    return op('MULTIPLY', op('MULTIPLY', decay, edge), op('MULTIPLY', folds, mixed))


def _condensation(mat, stack):
    field = _Field(mat)
    op = field.calc
    nodes = field.tree.nodes
    pv = next(n for n in nodes if n.type == 'PRINCIPLED_VOLUME')
    attr = next(n for n in nodes if n.type == 'ATTRIBUTE' and n.attribute_name == 'density')
    grid = attr.outputs['Fac']
    water = pv.inputs['Density'].links[0].from_socket
    water.node.label = 'Water transport and shared time gate'
    recovery = field.control('Pressure recovery (m)', 2)
    liquid = field.control('Liquid fraction', 1)
    d, r, air, sector, wet, first, last = _surroundings(field, stack, grid)
    # The driest sectors lose their cloud earlier. A slanted last fold
    # survives the recovery on the sunward flank.
    motion = op('MULTIPLY', recovery, op('MULTIPLY_ADD', last, -.35, 1.23))
    onset = field.control('Near-wall saturation', 1, ONSET)
    lip, g = _lip(field, d, r, wet, grid, motion, sector, onset)
    skirt = _skirt(field, d, r, wet, grid, recovery)
    # The earliest condensate favours the boundary layer. As the front
    # spreads, release this bias before the full crest forms.
    initial = op('MULTIPLY_ADD', first, 1.20, -.83)
    patch = op('MULTIPLY_ADD', onset, initial, 1.)
    inner = field.ramp('Skin first', r, 4.21, 6.72, .48, -.43)
    patch = op('MULTIPLY', patch, op('MULTIPLY_ADD', onset, inner, 1.))
    stripped = field.ramp('Strip aft', recovery, .6, 10.38)
    thinning = op('MULTIPLY_ADD', last, 2.32, -.95)
    remnant = op('MULTIPLY_ADD', stripped, thinning, 1.)
    # Only the wettest fold carries enough water for one final wisp.
    final = field.ramp('Final peel', recovery, 10.5, 18.9)
    sparse = field.ramp('Last curl', last, .36, .90, -.982, .48)
    remnant = op('MULTIPLY', remnant, op('MULTIPLY_ADD', final, sparse, 1.))
    lip = op('MULTIPLY', lip, op('MULTIPLY', patch, remnant))
    fraction = op('MULTIPLY', op('MULTIPLY', air, liquid), op('MULTIPLY', lip, skirt))
    field.link(op('MULTIPLY', water, fraction), pv.inputs['Density'])
    field.link(g, pv.inputs['Anisotropy'])
    _arrange(field.tree)


def _arrange(tree):
    """Collect time controls on the left and follow water to the right."""
    depth = {}

    def place(node):
        if node not in depth:
            inputs = (link.from_node for pin in node.inputs for link in pin.links)
            depth[node] = 1 + max((place(up) for up in inputs), default=-1)
        return depth[node]

    row = {}
    for node in tree.nodes:
        x = place(node)
        node.location = (310 * x, -360 * row.get(x, 0))
        row[x] = row.get(x, 0) + 1
        if node.type == 'VALTORGB':
            node.width = 252
        elif node.label:
            node.width = 215
        node.select = node.type == 'VALUE'


def _shutter(obj, t, f):
    """The baked grids contain density only. Use local aft travel over
    the exposure for each. All grid positions at shutter centre are
    exact. Dew point and hull exclusion stay fixed to the moving stack.
    """
    for (ta, da), (tb, db) in zip(TRANSPORT, TRANSPORT[1:]):
        if t <= tb + 1.e-5:
            break
    speed = (db - da) / (tb - ta)
    delta = speed / (AXIAL * b.FPS * b.SLOW)
    for offset in (-1, 0, 1):
        obj.delta_location.z = -delta * offset
        obj.keyframe_insert('delta_location', index=2, frame=f+offset)
    obj.delta_location.z = 0.
    animation = obj.animation_data
    bag = animation.action.layers[0].strips[0].channelbag(animation.action_slot)
    for fc in bag.fcurves:
        if fc.data_path == 'delta_location':
            for key in fc.keyframe_points:
                key.interpolation = 'LINEAR'


def _prepare_frames(root, sid):
    """Save and trace only the VDBs that can intersect the pressure cue."""
    for obj in tuple(root.children):
        if obj.type != 'VOLUME':
            continue
        # The kit names each frame's file f_NNNN.vdb. Keep either shutter
        # handle, even where only a trace of liquid remains.
        data = obj.data
        file = data.get('gas_file', '')
        if not (file.startswith('f_') and file.endswith('.vdb') and file[2:-4].isdigit()):
            continue
        f = int(file[2:-4])
        if b.time_at(sid, f - .5) > _CLEAR:
            bpy.data.objects.remove(obj, do_unlink=True)
            if not data.users:
                bpy.data.volumes.remove(data)
        else:
            _shutter(obj, b.time_at(sid, f) - _PEAK, f)


def _flow(sid):
    stack = b.body(sid)
    mat = _droplets(stack)
    root = s.launch_gas(PREFIX, kind='mach', stack=stack, obstacles=(),
                        box=b.MIST_BOX, res=RES, warm=0, swirl=SWIRL, fade=DECAY,
                        look=mat, seed=SEED, **b.clock(sid))
    _prepare_frames(root, sid)
    # Each crossing of the VDB's sparse boundary counts as transparent.
    # Protect the frost even when testing without look.py. In full builds
    # look.py sets the final limit (16).
    cycles = bpy.context.scene.cycles
    cycles.transparent_max_bounces = max(cycles.transparent_max_bounces, TRANSPARENT_HITS)
    root['pressure_time'] = _PEAK
    root['source_count'] = SECTORS
    # Preserve the source plane and all the shot's time samples. Extend only
    # the axial distance swept by water entrained in the fast slipstream.
    root.scale.z = AXIAL
    root.location.z = (1.-AXIAL)*b.MIST_Z
    _condensation(mat, stack)
    return root


def build():
    for sid in b.views(SHOT):
        with b.package('COLLAR', sid):
            _flow(sid)
