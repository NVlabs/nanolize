"""Held at full thrust, B264–333 · north discharge in one VDB.

The outlet and four rising regions are shared with the following scene.
Here a residual wall jet passes under the turns. A solver guard behind
the mouth is invisible, so CHANNEL owns the trench up to the exit.

S4 starts 0.57 s after the first north outflow. Include both shutter
handles and integrate from before onset. The near edge at the S3 cut
projects about half a frame beyond the right edge of the narrow view.
"""
import base
import shared as s


MOUTH = base.MOUTHS[1]
CUE = -2.79
PREROLL_START = -3.42
WARM = round((base.T(0, 'S4') - PREROLL_START) * base.CLOCK['S4'][3])
PRESSURE_SPEED = 66.
STEAM_SPEED = 65.
LIFT_ZONES = 4
SEED = 507
RES = 196
BOX = ((-44., MOUTH - 9., base.GRADE), (46., MOUTH + 132., 57.))
SWIRL = .82
LIFT = 7.08
DETAIL = 1

# Four cold, lower filaments of one pressure-driven wall jet. Positions are
# offsets from the north mouth. Timing follows a pressure front travelling
# ~66 m/s. Second and third run out sideways to make the two slower wings.
# x, y, height above grade, section, speed, tangent, density, heat, spread
WALL = (
    (2.3, 22., 3.80, (15.6, 6.10), 110., (.098, 1., -.035), .87, .88, .26),
    (9.7, 38.6, 5.2, (10.7, 6.66), 78., (.65, .98, .18), .64, 1.2, .33),
    (-8.9, 48., 4.48, (12., 6.), 65., (-.8, 1., .16), .47, .70, .37),
    (.6, 59., 4.75, (17.6, 7.94), 115., (.19, 1., .018), .63, 1.56, .357),
)

# The detail grid spans 0..2. One unit is half the undiluted concentration.
# EXTINCTION is the inverse mean free path there, in inverse metres.
ALBEDO = (.851, .685, .557)
SOOT = (.166, .134, .109)
PHASE = (.13, .40)
EXTINCTION = 1.36
GAMMA = 4.55
GLOW = 1.03
SWEEP = (12., 87.)
CROSS = (3.3, 21.3)
STEP_M = .49
HOLD_TO = 216  # Keep the kit's post-liftoff fade outside the scrub range.


def lay_out(tree):
    """Open the shader graph in editable columns from grid to output."""
    downstream = {n: [] for n in tree.nodes}
    for edge in tree.links:
        downstream[edge.from_node].append(edge.to_node)
    depths = {}

    def depth(node):
        if node not in depths:
            depths[node] = 1 + max((depth(n) for n in downstream[node]), default=-1)
        return depths[node]

    rows = {}
    for node in tree.nodes:
        column = depth(node)
        y = rows.get(column, 350.)
        node.location = (320. - 242.*column, y)
        rows[column] = y - (540 if node.type == 'PRINCIPLED_VOLUME' else 328)


def bank_material():
    """Use a single simulated density field for both the sooty wall jet
    and the breaking head. Wet condensate catches more light than the
    thin smoke it overturns through.
    Direct light on the hollow interiors comes from the base's North lamp.
    """
    mat = s.exhaust_material('NORTH_EMIT_Bank', kind='north',
                             stack=base.STACK, color=ALBEDO, density=EXTINCTION)
    nt = mat.node_tree
    link = nt.links.new

    def first(kind):
        return next(n for n in nt.nodes if n.type == kind)

    def make(kind, label):
        n = nt.nodes.new('ShaderNode' + kind)
        n.label = label
        return n

    def op(label, fn, *args):
        m = make('Math', label)
        m.operation = fn
        for sck, a in zip(m.inputs, args):
            if isinstance(a, (int, float)):
                sck.default_value = a
            else:
                link(a, sck)
        return m.outputs[0]

    def ramp(label, source, a, b, low, high, node=None):
        n = node or make('MapRange', label)
        n.label = label
        n.interpolation_type = 'SMOOTHERSTEP'
        link(source, n.inputs[0])
        for i, value in enumerate((a, b, low, high), 1):
            n.inputs[i].default_value = value
        return n.outputs[0]

    pv = first('PRINCIPLED_VOLUME')
    # The kit's explicit VDB attribute is already the concentration.
    if pv.inputs.get('Density Attribute'):
        pv.inputs['Density Attribute'].default_value = ''
    raw = first('ATTRIBUTE').outputs['Fac']
    x, y, z = first('SEPXYZ').outputs[0:3]
    d = pv.inputs['Density'].links[0].from_node
    r = first('VECT_MATH').outputs['Value']
    fall = next(n for n in nt.nodes if n.type == 'MAP_RANGE' and
                n.inputs[0].links[0].from_socket == r)
    # Condensation trails the pressure pulse. Ramp each downstream
    # inflow into the visible stream at the speed of the head.
    front = make('Value', 'Advance in metres')
    front.name = 'Steam front'
    cursor = front.outputs[0]
    for f in (0, base.N + 1):
        cursor.default_value = (base.T(f) - CUE) * STEAM_SPEED
        cursor.keyframe_insert('default_value', frame=f)
    for curve in nt.animation_data.action.fcurves:
        if 'Steam front' in curve.data_path:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    age = op('Behind pressure front', 'SUBTRACT', cursor, r)
    # The low gas keeps travelling outwards while the top turns up.
    # Offset the onset of condensation by a few metres across the shear.
    slip = ramp('First turn', z, -16., 7., 3.15, -4.8)
    advected = op('Broadening the front', 'ADD', age, slip)
    full = ramp('Steam builds', advected, -10., 18., 0., 1.)
    mixed = op('Condensation', 'MULTIPLY', raw, full)
    # Fresh vapour at the outlet is optically thick even when dilute.
    # Preserve the narrow daylight rims farther up the rolling head.
    edge = ramp('Cooler as it turns', r, 20., 44., 3.1, GAMMA)
    mass = op('Concentration', 'POWER', mixed, edge)
    # Keep contrast at the cool edge. Limit opacity inside a dense roll
    # so light can travel more than a small fraction of a voxel there.
    norm = op('Wet core', 'MULTIPLY_ADD', mass, .32, 1.)
    unit = op('Reference concentration', 'MULTIPLY', mass, 1.32)
    mass = op('Condensation limit', 'DIVIDE', unit, norm)
    # The solver has a non-rendering guard strip on the channel side.
    collar = ramp('Channel handoff', y, MOUTH, MOUTH + 8., 0., 1.)
    # A hot wall jet dilutes strongly against the ground. Ease off
    # extinction on the thin leading sheet, keeping the rolls above.
    toe = ramp('Wall shear', z, base.GRADE + .6, base.GRADE + 4.4, .025, 1.)
    held = op('Ground return', 'MULTIPLY', mass, toe)
    link(op('Beyond the rails', 'MULTIPLY', held, collar), d.inputs[0])

    # Steam lifts out of the darker jet in lobes. Use the local, advected
    # concentration to fold the colour boundary back under the rising head.
    dye = first('MIX_RGB')
    dye.inputs[1].default_value = (*SOOT, 1.)
    # Soot picked up in the fast stream rims the dilute surfaces.
    # Let the denser folds emerge even in the lower recirculation.
    wet = ramp('Dense wet pockets', mixed, .32, 1.85, -2., 12.)
    flow = op('Wet folds', 'ADD', wet, z)
    mantle = ramp('Entrained soot from the duct', r, 13., 64., 7.45, 0.)
    ash = op('Brown shadow in warm jet', 'SUBTRACT', flow, mantle)
    ramp('Condensate over soot', ash, -18., 18., 0., 1.,
         node=dye.inputs[0].links[0].from_node)

    # The denser wet rolls scatter farther forward than the thin smoke.
    phase = ramp('Droplet scattering', mixed, .28, 1.55, *PHASE)
    link(phase, pv.inputs['Anisotropy'])

    # Broad return at the mouth. Beyond the first turn, only the denser
    # interiors of the rolls carry the orange light through the black foot.
    ramp('Heat from the mouth', r, *SWEEP, GLOW, 0., node=fall)
    floor = ramp('Diffuse return', r, 21., 48., .58, .012)
    core = ramp('Open hot pockets', mixed, .75, 1.63, 0., 1.)
    contrast = op('Shade past the turn', 'SUBTRACT', 1., floor)
    hot = op('Return off the dense interior', 'MULTIPLY_ADD', core, contrast, floor)
    turn = ramp('Exposed underside', r, 14., 49., .61, 1.)
    # The newly entrained rim runs ahead of the bright, opaque steam.
    # Shade the leading roll until the crown has had time to form.
    return_light = ramp('Light behind the front', age, -2., 20., .14, 1.)
    turn = op('Settling into full flow', 'MULTIPLY', turn, return_light)
    hot = op('Inner scatter', 'MULTIPLY', hot, turn)
    up = ramp('Reflected fire beneath the cap', z, -10., 7., 1., .006)
    # The stream is collimated by the 17.7 m trench. The side facing
    # the lens catches less of the return than the channel centreline.
    offset = op('Across the stream', 'ABSOLUTE', x)
    cone = ramp('Core with wide penumbra', offset, *CROSS, 1., .034)
    reflected = op('Illumination inside bank', 'MULTIPLY', up, cone)
    exposed = op('Entrained light', 'MULTIPLY', hot, reflected)
    em = pv.inputs['Emission Strength']
    link(op('Warm inner seams', 'MULTIPLY', em.links[0].from_socket, exposed), em)
    # The hottest return is gold in the duct, reddening in the smoke.
    tint = make('MixRGB', 'Return filtered by the soot')
    tint.inputs[1].default_value = (1., .438, .118, 1.)
    tint.inputs[2].default_value = (1., .29, .063, 1.)
    link(ramp('Path through the soot', r, 16., 48., 0., 1.), tint.inputs[0])
    link(tint.outputs[0], pv.inputs['Emission Color'])
    # The power rise is complete at f25.8. Leave the wash in BASE alone.
    power = nt.nodes['Mouth'].outputs[0]
    for t, energy in ((CUE, .26), (base.T0, .66), (base.OK, 1.),
                      (base.T(base.N + 1), 1.), (base.T(HOLD_TO), 1.)):
        power.default_value = energy
        power.keyframe_insert('default_value', frame=base.frame_at(t))
    lay_out(nt)
    return mat


def wall_jet():
    """The split turns rise and lift the visible steam. A cooler part
    keeps running along the concrete, picks up soot and trips the edges."""
    import gas
    return [gas.opening((x, MOUTH + y, base.GRADE + h), section, speed, tangent,
                        smoke=dn, heat=heat, spread=spread,
                        start=base.frame_at(CUE + y / PRESSURE_SPEED), ramp=.185*base.SLOW)
            for x, y, h, section, speed, tangent, dn, heat, spread in WALL]


def north_flow(collection):
    """Retain the shared outlet, lift angles and time cues. The context
    manager restores the normal kit entry point even if the bake fails."""
    import gas
    from unittest.mock import patch
    # launch_gas has no extra-sources kwarg. Extend just this call, keeping
    # the common five sources, keyed Mouth and launch clock. Single solve.
    simulate = gas.simulate

    def together(name, box, sources, **options):
        return simulate(name, box, sources + wall_jet(), **options)

    with patch.object(gas, 'simulate', together):
        return s.launch_gas('NORTH_S4_Metric', kind='north',
                            stack=base.STACK, obstacles=base.SOLIDS,
                            box=BOX, res=RES, seed=SEED,
                            warm=WARM, hold=True, detail=DETAIL, swirl=SWIRL, buoyancy=LIFT,
                            collection=collection, look=bank_material(),
                            **base.window(0, base.N + 1))


def build():
    collection = base.package("NORTH")
    if base.SID != 'S4':
        return
    root = north_flow(collection)
    for ob in root.children:
        if ob.type == 'VOLUME':
            ob.data.render.step_size = STEP_M
            ob.data.render.clipping = .008
    root['onset_s'] = CUE
    root['capture_fps'] = base.RATE
    root['turns'] = LIFT_ZONES
    root['wall_streams'] = len(WALL)
