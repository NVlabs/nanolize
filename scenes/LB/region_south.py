"""B / South flame trench exit, looking across the crawler lanes.
One world-space, pressure-driven flow. Frame numbers are local to S4.
In S3 the southernmost crop is well to the right of this plume, so S4
runs the launch through S3's range times before its first picture.

For later adjustments, edit the optical coefficients without rebaking.
Changing the box, DRIVE, warm frames, resolution or turbulence changes
the cache key. The shot and solver clocks stay with base and shared.
"""
import base
import shared as s

SEED = 505
RESOLUTION = 212
DETAIL = 1
SWIRL = .80
BUOYANCY = 6.
STEP_M = .85
CLIP = .013
FIRST = -7     # T -2.42. Keep the 55 m measurement frame and shutter handles.
HOLD_TO = 216  # The set can be scrubbed this far beyond the last S4 key.
# The solver's upsampled plume peaks at 2, low resolution at 1.
GRID_PEAK = 2. if DETAIL else 1.


# Corrections for entrainment at 40 fps. Index follows shared.launch_gas
# south openings. Dimensions and velocities are in metres and m/s. A slower
# pressure rise feeds the same hot column as the tongue gets further out.
# speed    direction           section    heat  core   ramp s   shift downstream
DRIVE = (
    (110., (.000,-1.00,.073), (17.2,10.9), 2.7, 1.00, .18,  0.),
    (221., (.113,-.285,.954), (19.0,15.1), 5.6, 1.13, .34,  0.),
    (158., (-.23,-.286,.930), (16.5,13.9), 3.9, 1.01, .23,  0.),
    (228., (-.025,-.387,.923), (21.0,15.1), 5.3, 1.18, .255, -5.7),
    (191., (.176,-.921,.412), (18.1,14.0), 4.3, 1.00, .16, -2.3),
)


# Linear-light optical coefficients. The common daylight and South practical
# stay untouched. Density is per metre of undiluted exhaust.
EXTINCTION = 12.0
DENSITY_GAMMA = 3.75
STEAM = (.998, .963, .875)
SOOT = (.079, .051, .039)
PHASE_G = .155
LIGHT_RADIUS = 72.
CORE_GLOW = 2.93
GLOW_COLOUR = (1., .360, .044)
THIN = (.313, .382, .465)
BLEND_WIDTH = 4.6


def domain():
    y = base.MOUTHS[0]
    # Extra air upwind lets a roll curl back. The shader reaches zero
    # at the seam, leaving CHANNEL the whole run inside the trench.
    return ((-72., y - 188., base.GRADE),
            (84., y + 21., base.CRANE + 29.))


def steam_material():
    """Wet condensate above a torn soot-rich layer, with reflected fire.
    Drive every variation off the same hot flow that moves the silhouette.
    """
    m = s.exhaust_material('SOUTH_EMIT_Mouth', kind='south',
                           density=EXTINCTION, anisotropy=PHASE_G, color=STEAM)
    nt = m.node_tree
    link = nt.links.new

    def node(kind, label):
        n = nt.nodes.new('ShaderNode' + kind)
        n.label = label
        return n

    def math_node(op, a, b, label):
        n = node('Math', label)
        n.operation = op
        for sock, value in zip(n.inputs, (a, b)):
            if isinstance(value, (float, int)):
                sock.default_value = value
            else:
                link(value, sock)
        return n.outputs[0]

    def ramp(value, a, b, lo, hi, label):
        n = node('MapRange', label)
        n.interpolation_type = 'SMOOTHSTEP'
        link(value, n.inputs[0])
        for sock, p in zip(n.inputs[1:5], (a, b, lo, hi)):
            sock.default_value = p
        return n.outputs[0]

    pv = next(n for n in nt.nodes if n.type == 'PRINCIPLED_VOLUME')
    dye = pv.inputs['Color'].links[0].from_node
    grade = dye.inputs[0].links[0].from_node
    axes = grade.inputs[0].links[0].from_node
    density = pv.inputs['Density'].links[0].from_node
    mass = math_node('MULTIPLY', density.inputs[0].links[0].from_socket,
                     1. / GRID_PEAK, 'Mixed gas fraction')
    fall = next(n for n in nt.nodes if n.type == 'MAP_RANGE' and n != grade)

    # CHANNEL owns everything in the trench. Raise our contribution from
    # zero just downstream of the mouth, on the south side of the seam.
    x, y, z = axes.outputs[:3]
    mouth = base.MOUTHS[0]
    gate = ramp(y, mouth, mouth - BLEND_WIDTH, 0., 1., 'Mouth overlap')

    # Carbon fines in the wall jet still absorb light at low concentration
    # below apron level. Their density is linear in advected gas mass.
    wall = ramp(z, base.APRON_Z - 3., base.APRON_Z + 3., .35, 0., 'Low wall jet')
    radius = fall.inputs[0].links[0].from_socket
    downstream = ramp(radius, 40., 58., 1., 0., 'Turbulent dilution')
    lower = math_node('MULTIPLY', wall, downstream, 'Firebrick channel outflow')
    fines = math_node('MULTIPLY', mass, lower, 'Entrained carbon')
    contrast = math_node('POWER', mass, DENSITY_GAMMA, 'Condensed fraction')
    opacity = math_node('ADD', contrast, fines, 'Fog and carbon')
    sigma = math_node('MULTIPLY', opacity, gate, 'At south outlet')
    pv.inputs['Density Attribute'].default_value = ''
    link(sigma, density.inputs[0])

    # A tongue rich in condensate carries its cream colour down into
    # the soot. The fringes of a rising roll still show the dark gas.
    dye.inputs[1].default_value = (*SOOT, 1.)
    grey = node('MixRGB', 'Smoke entrained in the thin edges')
    grey.inputs[1].default_value = (*THIN, 1.)
    grey.inputs[2].default_value = (*STEAM, 1.)
    fraction = ramp(mass, .202, .472, .095, 1., 'Condensate')
    # Larger droplets in the receding spray scatter more light forward.
    phase = ramp(mass, .27, .511, .602, PHASE_G, 'Droplet scatter')
    link(phase, pv.inputs['Anisotropy'])
    link(fraction, grey.inputs[0])
    link(grey.outputs[0], dye.inputs[2])
    grade.inputs[1].default_value = base.APRON_Z - 2.15
    grade.inputs[2].default_value = base.APRON_Z + 32.
    fold = ramp(mass, .15, .752, -9., 10.1, 'Soot caught in rolls')
    link(math_node('ADD', z, fold, 'Height of mixed layer'), grade.inputs[0])

    # Light escapes the trench along its axis. Shade the outside folds
    # and the upper face. The illuminated run grows until thrust OK.
    fall.label = 'Reach of reflected fire'
    for t, extent in ((-2.45, 48.), (-2.06, 57.),
                      (base.OK, LIGHT_RADIUS), (-.4, LIGHT_RADIUS)):
        fall.inputs[2].default_value = extent
        fall.inputs[2].keyframe_insert('default_value', frame=base.frame_at(t))
    fall.inputs[3].default_value = CORE_GLOW
    bright = pv.inputs['Emission Strength'].links[0].from_socket
    lateral = math_node('ABSOLUTE', x, 0., 'Distance from trench axis')
    side = ramp(lateral, 8., 20.8, 1., .056, 'Penumbra')
    lift = ramp(z, -8., 17., 1., .027, 'Shade under the overturn')
    exposed = math_node('MULTIPLY', side, lift, 'View to fire')
    inner = ramp(mass, .19, .97, .115, 1., 'Hot inner walls')
    glow = math_node('MULTIPLY', exposed, inner, 'Deep pockets')
    link(math_node('MULTIPLY', bright, glow, 'Reflected light'), pv.inputs['Emission Strength'])
    pv.inputs['Emission Color'].default_value = (*GLOW_COLOUR, 1.)
    power = nt.nodes['Mouth'].outputs[0]
    # Keep the common post-liftoff fade outside this shot's hold.
    for t, strength in ((-2.45, .58), (-1.93, .73), (base.OK, 1.),
                        (-.4, 1.), (base.T(HOLD_TO), 1.)):
        power.default_value = strength
        power.keyframe_insert('default_value', frame=base.frame_at(t))
    arrange(nt)
    return m


def arrange(nt):
    """Lay out the shared and added volume controls from inputs to outputs."""
    columns = {}
    def visit(n, col):
        if columns.get(n, -1) >= col:
            return
        columns[n] = col
        for socket in n.inputs:
            for wire in socket.links:
                visit(wire.from_node, col + 1)

    visit(next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), 0)
    rows = {}
    for n, col in sorted(columns.items(), key=lambda entry: entry[1]):
        n.location = (-290 * col, rows.get(col, 0))
        n.width = 224
        rows[col] = n.location.y - (460 if n.type == 'MAP_RANGE' else 362)


def run_flow(**options):
    import bpy
    import gas
    from unittest.mock import patch

    # The common preset does not expose individual source velocities.
    # Scope these adjustments to construction of this set of dictionaries.
    # Leave source timing, stack motion, solids and solver in shared hands.
    # For the south mouth a negative downstream shift brings the two
    # furthest turns back toward the mouth. Positive Y points north.
    opening = gas.opening
    drive = iter(DRIVE)

    def expansion(*args, **kwargs):
        src = opening(*args, **kwargs)
        speed, direction, size, heat, core, ramp, shift = next(drive)
        x, y, z = src['at']
        src.update(speed=speed, direction=direction, size=size,
                   heat=heat, core=core, ramp=ramp*base.SLOW,
                   at=(x, y-shift, z))
        return src

    # S4 ends before release. Use the fixed pose of the stage collider.
    # Its geometry and transform are unchanged until after the last grid.
    # This avoids evaluating 119 frames of unrelated motion on a cache hit.
    solids = list(options['obstacles'])
    pinned = None
    try:
        if base.T(options['frames'][1]) < base.RELEASE:
            for i, ob in enumerate(solids):
                if any(c.type == 'COPY_TRANSFORMS' and c.target == base.STACK
                       for c in ob.constraints):
                    bpy.context.view_layer.update()
                    pinned = bpy.data.objects.new('SOUTH_Pinned stage', ob.data)
                    options['collection'].objects.link(pinned)
                    pinned.hide_render = True
                    pinned.matrix_world = ob.matrix_world.copy()
                    solids[i] = pinned
                    break
        options['obstacles'] = tuple(solids)
        with patch.object(gas, 'opening', expansion):
            return s.launch_gas('SOUTH_S4', kind='south', **options)
    finally:
        if pinned is not None:
            bpy.data.objects.remove(pinned, do_unlink=True)


def build():
    collection = base.package('SOUTH')
    if base.SID != 'S4':
        return
    root = run_flow(box=domain(), collection=collection,
                    stack=base.STACK, obstacles=base.SOLIDS,
                    seed=SEED, res=RESOLUTION, detail=DETAIL,
                    wind=base.WIND, swirl=SWIRL, buoyancy=BUOYANCY, hold=True,
                    look=steam_material(), **base.window(FIRST, base.N + 1))
    # Timed against the default step at 1:1. Only our grids are affected.
    for ob in root.children:
        if ob.type == 'VOLUME':
            ob.data.render.step_size = STEP_M
            ob.data.render.clipping = CLIP
    root['mouth_y_m'] = base.MOUTHS[0]
    root['lift_zones'] = len(DRIVE) - 1
    root['seed'] = SEED
    root['capture_fps'] = base.RATE
