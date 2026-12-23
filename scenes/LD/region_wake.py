"""S2 • F-1 soot deposited at the cooling end of the lance.

The air parent cancels the tracking origin's translation. Only the
source moves up the inertial column. All render-time motion is native.
"""
import base as b
import shared as s

SEED = 506
WARM = 90                        # 3.75 s before the cut
RES = 252                        # 3.08 m primary cells, 6.8 across the feed
EXTINCTION = .405                # inverse metres per unit of VDB density
ANISOTROPY = .105
# Scattering albedo. Thin entrained air, cooled soot and the warm fold.
EDGE = (.393, .431, .476)
SOOT = (.075, .065, .059)
FRESH = (.204, .156, .112)
TRANSMIT = (.069, .032, .009)


def _soot(sid):
    """Let the same mass which darkens the sky pick up light from the east."""
    mat = s.exhaust_material('WAKE_EMIT_' + sid, 'trail', color=EDGE,
                             density=EXTINCTION, anisotropy=ANISOTROPY)
    nt = mat.node_tree
    pv = next(n for n in nt.nodes if n.type == 'PRINCIPLED_VOLUME')
    # The shared material links the VDB attribute to Density explicitly.
    # Clear the additional named multiplier to preserve the thinnest frays.
    pv.inputs['Density Attribute'].default_value = ''
    gain = pv.inputs['Density'].links[0].from_node
    mass = gain.inputs[0].links[0].from_socket
    mass.node.location = (-840, 140)
    gain.location = (-300, -200)
    gain.label = 'Extinction per metre'
    pv.location = (230, 150)
    next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').location = (540, 150)

    # Tabulate scattering and extinction together at build time. Thin
    # sunlit aerosol, cooled carbon, then warmer fresh carbon. The alpha
    # channel holds the extinction coefficient in inverse metres.
    dye = nt.nodes.new('ShaderNodeValToRGB')
    dye.label = 'Scattering albedo and extinction'
    dye.location = (-555, 180)
    nt.links.new(mass, dye.inputs[0])
    table = dye.color_ramp
    table.interpolation = 'EASE'
    table.elements.remove(table.elements[1])
    for x, rgb, ext in ((0., EDGE, EXTINCTION), (.03, EDGE, EXTINCTION),
                        (.207, SOOT, .391), (.292, SOOT, .35), (.594, FRESH, .255)):
        entry = table.elements.new(x) if x else table.elements[0]
        entry.color = (*rgb, ext)
    nt.links.new(dye.outputs['Color'], pv.inputs['Color'])
    nt.links.new(dye.outputs['Alpha'], gain.inputs[1])
    pv.inputs['Absorption Color'].default_value = (*TRANSMIT, 1.)

    # Light returned by the last hot station. The soot stays on the wind
    # while the illuminating end moves away. Fold the unresolved warm
    # bounce into the scattering volume in proportion to optical depth.
    coord = nt.nodes.new('ShaderNodeTexCoord')
    coord.object = b.body(sid)
    coord.location = (-1240, -490)
    stretch = nt.nodes.new('ShaderNodeVectorMath')
    stretch.location = (-1030, -490)
    stretch.operation = 'MULTIPLY'
    stretch.label = 'Length of luminous tip'
    nt.links.new(coord.outputs['Object'], stretch.inputs[0])
    axial = .498
    stretch.inputs[1].default_value = (1., 1., axial)
    radius = nt.nodes.new('ShaderNodeVectorMath')
    radius.location = (-815, -490)
    radius.operation = 'DISTANCE'
    nt.links.new(stretch.outputs[0], radius.inputs[0])
    radius.inputs[1].default_value = (0., 0., axial * (b.TRAIL_Z + 1.))
    fall = nt.nodes.new('ShaderNodeMapRange')
    fall.location = (-565, -480)
    fall.interpolation_type = 'SMOOTHSTEP'
    for i, v in enumerate((3., 16.4, .287, 0.), 1):
        fall.inputs[i].default_value = v
    nt.links.new(radius.outputs['Value'], fall.inputs[0])
    power = nt.nodes.new('ShaderNodeMath')
    power.label = 'Light returned from RIM'
    power.operation = 'MULTIPLY'
    power.location = (-60, -395)
    nt.links.new(gain.outputs[0], power.inputs[0])
    nt.links.new(fall.outputs[0], power.inputs[1])
    pv.inputs['Emission Color'].default_value = (1., .379, .061, 1.)
    nt.links.new(power.outputs[0], pv.inputs['Emission Strength'])
    return mat


def _deposit(sid):
    from region_wake_mix import resolve
    # The shared trail preset keys Afterburn at TRAIL_Z through preroll.
    # Its swept bounds are in the first lip's chart and include the rise.
    trail = s.launch_gas('WAKE_S2', kind='trail', obstacles=(), res=RES,
                         warm=WARM, seed=SEED, wind=b.WIND,
                         look=_soot(sid), **b.clock(sid))
    trail.parent = b.air(sid)
    resolve(trail)
    # Integrate at roughly three cells per step through this outer column.
    # Overlapping RIM near the source retains its own finer sampling.
    for ob in trail.children:
        if ob.type == 'VOLUME':
            ob.data.render.step_size = 2.45
    return trail


def build():
    for sid in b.views('S2'):
        with b.package('WAKE', sid):
            _deposit(sid)
