"""Fuel-rich F-1 turbine exhaust, in metres in the moving lip frame.

One prewarmed simulation for the five exits. Only the short cooling film
belongs here. The incandescent flow inside and downstream is CORE's.

Edit FEEDS, SPREAD, EXTINCTION or the heat response to trim the picture
without rebaking. Changing a gas.nozzle or solver setting needs a new bake.
The packed scalar table gives the gas a circumferential fuel distribution
below the grid scale. All support and turbulent margins use the simulation.
"""
import bpy
import numpy as np

import base as b
import shared as s
import gas

# Bake once at 24 fps. Use different continuous excerpts across time cuts.
SEED = 506031
N_EXIT = 5
RESOLUTION = 64
WARM_FRAMES = 12
OFFSETS = {'S1': 0, 'S2': 9, 'S3': 17, 'S4': 24}
LAST_FRAME = max(b.N[sid] + offset for sid, offset in OFFSETS.items())
# Engines 1 to 4 run NE, NW, SW, SE in local axes. No. 5 is fixed.
SPEED = (70., 68., 71., 69., 70.)
SMOKE = (.246, .263, .252, .236, .242)


# Material parameters. SPREAD is radial growth (m per metre aft) of the
# mixing region as ambient pressure decreases. It never dilates the VDB.
SPREAD = {'S1': .052, 'S2': .055, 'S3': .070, 'S4': .097}
EXTINCTION = 10.2
FADE = (4.52, 5.83)
# Stop within the 30 mm exit rim and reach full opacity just outside it.
AT_LIP = (-.013, .035)

# A passive scalar in the gas. Each F-1 has an uneven circumferential
# supply of gas from the turbine manifold. Listed in local degrees, angular
# standard deviation and departure from mean film loading. The two nearer bells
# (3/4) have thicker stripes with narrow, more luminous gaps between.
# These variations are reconstructed from the look of the running jets.
FEEDS = (
    ((-141, 8, .53), (-108, 5, -.46), (-72, 6, .78), (-42, 8, -.65)),
    ((-132, 6, -.32), (-105, 8, .65), (-78, 8, -.86), (-60, 3, .58)),
    ((-153, 6, -.59), (-133, 7, .85), (-116, 3.5, -1.08), (-102, 7, .77),
     (-91, 2.6, -1.07), (-84, 3.8, .66), (-72, 4.3, -1.25), (-51, 3.4, .82),
     (-41, 4, -.79), (-29, 7, .56), (-4, 9, -.68)),
    ((-165, 9, -.82), (-139, 6, .86), (-116, 3.5, -.89), (-98, 7, .94),
     (-82, 2.5, -.64), (-73, 4, .86), (-58, 3.2, -1.18), (-47, 6, .61),
     (-33, 2.8, -.63), (-12, 6, .74)),
    ((-161, 6, -.47), (-138, 7, .43), (-116, 6, .63), (-101, 4, -.61),
     (-91, 6, .72), (-78, 5, -.74), (-69, 5, .80), (-46, 7, .43)),
)
SPLITS = 49
SAMPLES_AROUND = 192
SUBSTEPS = 4
LEAD = 5  # pad both sides for transit across the grid and shutter handles
ROW_COUNT = (LAST_FRAME + 2*LEAD)*SUBSTEPS


def fuel_supply():
    """Integrate a fluctuating source rate around each annular exit.

    Lookup axes are discharge azimuth and discharge time. This table carries
    film loading, its angular gradient and local pressure variation.
    The density and flame grids determine where that gas actually is.
    """
    name = 'BAND_TurbineSupply'
    existing = bpy.data.images.get(name)
    if existing:
        return existing

    n = SAMPLES_AROUND
    angle = np.arange(n)*(360./n)
    rates = np.ones((N_EXIT, ROW_COUNT, n, 4), dtype=np.float32)

    def pressure(tau, count):
        # Integrate stationary partial pressure departures with the given
        # relaxation times. One time step per row in the table.
        rho = np.exp(-1. / (tau*b.FPS*SUBSTEPS*b.SLOW))
        p = rng.standard_normal((ROW_COUNT, count))
        p[1:] *= np.sqrt(1.-rho*rho)
        for i in range(1, ROW_COUNT):
            p[i] += rho*p[i-1]
        return p

    def pulse(angle0, scale):
        d = (angle-angle0[:, None]+180.) % 360. - 180.
        return np.exp(-.5*(d/scale)**2)

    for j, peaks in enumerate(FEEDS):
        # Each feed has its own random stream. Editing one nozzle leaves
        # the neighbouring jets unchanged.
        rng = np.random.default_rng([SEED, j + 1])
        # Persistent differences across the manifold, plus smaller splits.
        loading = np.zeros((ROW_COUNT, n))
        feed = .68+.35*pressure(.085, len(peaks))
        shift = .43*pressure(.105, len(peaks))
        for i, (center, size, strength) in enumerate(peaks):
            loading += strength * feed[:, i, None]*pulse(
                center + size*shift[:, i], size)
        amp = .30*pressure(.036, SPLITS) + rng.normal(0., .13, SPLITS)
        shift = .62*pressure(.072, SPLITS)
        for i in range(SPLITS):
            center = rng.uniform(-180, 180)
            sigma = rng.uniform(1.25, 3.3)
            loading += amp[:, i, None]*pulse(center+sigma*shift[:, i], sigma)
        # Short-lived eddies on the same injection ring. Diffuse laterally.
        f = pressure(.015, n)
        f = .54*f + .23*(np.roll(f, 1, axis=1)+np.roll(f, -1, axis=1))
        loading += f*.78
        # A nonuniform side velocity at discharge bends neighbouring
        # streaks together without translating the whole film sideways.
        slip = pressure(.021, n)
        for i in range(14):
            slip = .5*slip + .25*(np.roll(slip, -1, axis=1)+np.roll(slip, 1, axis=1))
        skew = np.arange(n) + 4.32 * slip
        left = np.floor(skew).astype(int)
        weight = skew - left
        t = np.arange(ROW_COUNT)[:, None]
        loading = ((1.-weight)*loading[t, left % n] +
                   weight*loading[t, (left+1) % n])
        loading -= loading.mean(axis=1, keepdims=True)
        gradient = np.roll(loading, -1, axis=1) - np.roll(loading, 1, axis=1)
        # The fixed centre jet is table section zero.
        parcel = rates[(j+1) % N_EXIT]
        parcel[..., 0] = .5+.5*np.tanh(loading*1.17)
        parcel[..., 1] = .5+.5*np.tanh(gradient*2.2)
        # The larger fluctuations span several fine filaments. Their
        # external mixing rate is only partially correlated with mass.
        parcel[..., 2] = .5+.5*np.tanh(f*1.07 + slip*2.18)

    # Average the subframe source samples over a half-frame shutter.
    # A VDB changes at frame rate and cannot integrate this scalar itself.
    rates[:, 1:-1] = .25*(rates[:, :-2] + 2.*rates[:, 1:-1] + rates[:, 2:])
    table = bpy.data.images.new(name, width=n, height=ROW_COUNT*N_EXIT,
                                 float_buffer=False, alpha=False, is_data=True)
    table.pixels.foreach_set(rates.ravel())
    table.pack()
    return table


def cooling_streams():
    """The inflow starts just inside each exit to cover the first voxel."""
    assert len(b.F1_XY) == N_EXIT
    return [gas.nozzle((x, y, .11), b.LIP_D, SPEED[i], smoke=SMOKE[i],
                       heat=.2, spread=.055, ramp=.09, core=.33, flicker=.11)
            for i, (x, y) in enumerate(b.F1_XY)]


def film_material(sid):
    """Extinction in the simulated gas. Use flight distance along each jet
    for the transition from the annular cooling film to re-ignition.
    """
    mat = s.exhaust_material('BAND_EMIT_'+sid, kind='close', stack=b.body(sid),
                             emission=1.1, density=.16, flame_density=.04)
    nt = mat.node_tree
    N, L = nt.nodes.new, nt.links.new

    def op(kind, *args):
        n = N('ShaderNodeMath')
        n.operation = kind
        for i, v in enumerate(args):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    def curve(x, a, b, u=0., v=1.):
        n = N('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        L(x, n.inputs[0])
        for i, q in enumerate((a, b, u, v), 1):
            n.inputs[i].default_value = q
        return n.outputs[0]

    def product(first, *items):
        for x in items:
            first = op('MULTIPLY', first, x)
        return first

    def grid(name):
        return next(n for n in nt.nodes if n.type == 'ATTRIBUTE' and
                    n.attribute_name == name).outputs['Fac']

    x, y, z = next(n for n in nt.nodes if n.type == 'SEPXYZ').outputs
    depth = product(z, -1.)

    # Distance from the nearest of the five F-1 axes. They are at the
    # four corners of a square and the centre. Use only the shared datums.
    a = b.F1_XY[0][0]
    u, v = op('ABSOLUTE', x), op('ABSOLUTE', y)
    outer = op('GREATER_THAN', op('ADD', u, v), a)

    def relative(pos):
        return op('SUBTRACT', pos, product(outer, a, op('SIGN', pos)))

    dx, dy = relative(x), relative(y)
    radius = op('SQRT', op('ADD', product(dx, dx), product(dy, dy)))
    # Suppress dilute entrainment in quiet air and end inside the white core.
    spread = SPREAD[sid]
    edge = op('SUBTRACT', radius, op('MULTIPLY_ADD', depth, spread, b.LIP_D/2))
    lip = curve(depth, *AT_LIP)
    # 0 is the centre. 1–4 follow AS-506 engine numbering.
    sx, sy = op('SIGN', x), op('SIGN', y)
    sector = product(outer, op('SUBTRACT', 2.5,
                               product(sy, op('MULTIPLY_ADD', .5, sx, 1.))))

    # Transport the fuel fraction from the rim to the current parcel.
    # Evaluate at t - d / v using the mean axial speed. The simulated
    # shear layer deflects the colder gas more as it travels aft.
    clock = N('ShaderNodeValue')
    clock.name = 'BAND_DischargeFrame'
    for f, _ in b.samples(sid):
        clock.outputs[0].default_value = f+OFFSETS[sid]+LEAD
        clock.outputs[0].keyframe_insert('default_value', frame=f)
    # The outer shear layer is retarded by entrainment. Follow the mean
    # speed on the inside and the slower, dilute gas on the outside.
    transit = curve(grid('flame'), .32, .93, -b.FPS*b.SLOW/50.,
                    -b.FPS*b.SLOW/float(np.mean(SPEED)))
    past = op('MULTIPLY_ADD', depth, transit, clock.outputs[0])
    drift = op('MULTIPLY_ADD', grid('flame'), -.093, .103)
    drift = product(drift, op('MULTIPLY_ADD', outer, op('ADD', sx, -.4), .4))
    theta = op('MULTIPLY_ADD', drift, depth, op('ARCTAN2', dy, dx))
    start = op('MULTIPLY_ADD', sector, ROW_COUNT, .5)
    supply = fuel_supply()

    def parcel(angle, sent, label):
        row = op('MULTIPLY_ADD', sent, SUBSTEPS, start)
        uv = N('ShaderNodeCombineXYZ')
        L(op('MULTIPLY_ADD', angle, .5/np.pi, .5/SAMPLES_AROUND), uv.inputs[0])
        L(product(row, 1./(ROW_COUNT*N_EXIT)), uv.inputs[1])
        tex = N('ShaderNodeTexImage')
        tex.label = label
        tex.image = supply
        tex.interpolation = 'Linear'
        tex.extension = 'REPEAT'
        L(uv.outputs[0], tex.inputs[0])
        components = N('ShaderNodeSeparateColor')
        L(tex.outputs[0], components.inputs[0])
        return components.outputs

    def departure(channel):
        return op('MULTIPLY_ADD', channel, 2., -1.)

    # The same discharge viewed at the speed of an eddy rolling between
    # the jet and the air. Pressure differences there deflect and dilute
    # the faster film. Keep the inlet exactly at the metal.
    pickup = curve(depth, .12, 2.22)
    wake_time = op('MULTIPLY_ADD', depth, -b.FPS*b.SLOW/31., clock.outputs[0])
    wake = parcel(theta, wake_time, 'Entrained edge')
    side = product(pickup, departure(wake[2]))
    turn = op('MULTIPLY_ADD', side, .067, theta)
    film = parcel(turn, past, 'Cooling film')

    # The small departures in thickness grow aft from zero at the metal.
    # Constrain them to the actual mixture in the VDB, including the
    # narrowing gaps between adjacent streams.
    loading, gradient, gas_pulse = (departure(c) for c in film)
    ripple = op('MULTIPLY_ADD', loading, .104, product(gas_pulse, .154))
    ripple = op('MULTIPLY_ADD', side, .096, ripple)
    margin = op('SUBTRACT', edge, product(ripple, pickup))
    skin = op('ADD', edge, product(ripple, pickup, .41))
    window = product(lip, curve(depth, *FADE, 1., 0.),
                     curve(radius, 2.08, 2.29, 1., 0.),
                     curve(margin, -.236, .194, 1., 0.),
                     curve(grid('flame'), .122, .75))
    rim = curve(skin, -.718, -.295)
    rich = product(loading, rim)
    # Only a sustained oversupply, still rich after local entrainment,
    # carries dark streaks past the first light. A single pressure pulse
    # must not be able to detach an opaque spot inside the hot volume.
    reserve = op('MULTIPLY_ADD', loading, .56, product(departure(wake[0]), .44))
    persistent = product(curve(reserve, .075, .69), rim, pickup)
    # At the edges of two streams the mixture heats sooner. The contrast
    # increases as outside air dilutes the exhaust in the simulated flow.
    shear = product(op('ABSOLUTE', gradient), rim,
                    curve(grid('flame'), .29, .98, 1.25, .46))
    pulse = product(gas_pulse, rim)
    entrained = product(side, rim)
    # The film is dense at the wall. Some sooty gas mixes inwards,
    # attenuating, but not completely hiding, the far side of the lip.
    skirt = op('MULTIPLY_ADD', rim, 1.83, .163)

    # Depth from the lip at equal mixing ratio. The receding central
    # fringe is shorter, being surrounded by four outside streams.
    lag = op('MULTIPLY_ADD', outer, .77, -.94)
    distance = op('SUBTRACT', op('MULTIPLY_ADD', rich, -1.12, depth), lag)
    distance = op('MULTIPLY_ADD', shear, .47, distance)
    distance = op('MULTIPLY_ADD', pulse, -.30, distance)
    distance = op('MULTIPLY_ADD', entrained, -.28, distance)
    distance = op('MULTIPLY_ADD', persistent, -.53, distance)
    switch = op('MULTIPLY_ADD', rim, -.81, distance)
    burnout = curve(switch, b.DARK-.24, b.DARK+1.18, 1., .008)
    # Thin spots are channels through a hot film, with no extra light source.
    load = op('POWER', 3.26, rich)
    # Cool, unmixed filaments survive the first glow. A few stay
    # optically thick while neighbouring sectors burn through.
    fringe = product(curve(depth, 1.94, 2.79), curve(depth, 3.62, 4.88, 1., 0.),
                     persistent)
    load = product(load, op('MULTIPLY_ADD', fringe, 4.1, 1.))
    gas_mass = product(grid('density'), window)
    # Saturate smoothly before the mean free path falls far below a voxel.
    optical = product(gas_mass, skirt, EXTINCTION, load)
    soot = op('DIVIDE', product(optical, burnout), op('MULTIPLY_ADD', optical, 1./28., 1.))
    ab = next(n for n in nt.nodes if n.type == 'VOLUME_ABSORPTION')
    L(soot, ab.inputs['Density'])
    ab.inputs['Color'].default_value = (.365, .194, .098, 1.)

    # Single-pass hot soot return. Scattering by this short, dark jet
    # contributes very little, particularly against the much hotter core.
    pv = next(n for n in nt.nodes if n.type == 'PRINCIPLED_VOLUME')
    glow = N('ShaderNodeEmission')
    L(glow.outputs[0], pv.outputs[0].links[0].to_socket)
    # Selective reflection on the thin side of the film at the metal.
    seam = product(curve(depth, -.02, .33, .062, 0.), rim,
                   curve(rich, -.58, .25, 1.28, .22))
    hot = op('ADD', seam, curve(distance, 2.16, 4.3, .024, .108))
    variation = op('POWER', 4.2, product(rich, -1.))
    heat = op('MULTIPLY_ADD', shear, 1.34,
              op('MULTIPLY_ADD', pulse, -.57, .72))
    # Even the thickest streak slowly heats through before disappearing
    # inside the white jet. Keep distant fragments from going black.
    radiance = op('ADD', product(hot, variation, heat),
                  curve(depth, 3.64, 5.15, 0., .341))
    # Light penetrates the film first where lean pockets arrive. Flame
    # and smoke from the solver bound even its hottest translucent parts.
    thin = product(curve(rich, -.81, -.20, 1., 0.), curve(depth, .11, 1.82),
                   curve(pulse, -.78, .51, 1.88, .4))
    # Patches heated from below in the permeable outer mixing layer.
    fray = product(curve(grid('flame'), .42, .94, 1., 0.), pickup, rim,
                   curve(pulse, -.42, .82, .47, 1.55))
    penetration = curve(entrained, -.69, .59, 1.90, .16)
    paths = op('MULTIPLY_ADD', product(thin, penetration), 3.08, product(fray, 2.5))
    reheat = product(gas_mass, grid('flame'), paths)
    L(op('MULTIPLY_ADD', soot, radiance, reheat), glow.inputs['Strength'])
    tint = N('ShaderNodeMixRGB')
    tint.inputs[1].default_value = (1., .196, .113, 1.)
    tint.inputs[2].default_value = (1., .454, .113, 1.)
    L(curve(op('MULTIPLY_ADD', shear, 1.58, distance), 1.04, 4.0), tint.inputs[0])
    L(tint.outputs[0], glow.inputs['Color'])
    for socket, label in (
            (depth, 'Metres below the lip'), (radius, 'Nearest F-1 axis'),
            (window, 'Active mixing region'), (past, 'Time at exit'),
            (side, 'Edge displacement'), (rich, 'Annular loading'),
            (persistent, 'Residual fuel'), (shear, 'Mixing'),
            (burnout, 'Film depletion'), (soot, 'Brown extinction'),
            (radiance, 'Hot soot return')):
        socket.node.label = label
    _layout(nt)
    return mat


def _layout(tree):
    # Keep the editable material readable in the node editor.
    # The new soot and tint branches supersede part of the factory graph.
    # Follow live sockets from the output to keep only the branches in use.
    root = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL')
    levels = {}
    upstream = {node: [] for node in tree.nodes}
    for link in tree.links:
        upstream[link.to_node].append(link.from_node)

    def visit(n, level):
        if levels.get(n, -1) >= level:
            return
        levels[n] = level
        for source in upstream[n]:
            visit(source, level + 1)

    visit(root, 0)
    for node in list(tree.nodes):
        if node not in levels:
            tree.nodes.remove(node)
    heights = {}
    for node, level in levels.items():
        y = heights.get(level, 0)
        node.location = (900 - level*280, y)
        heights[level] = y - (540 if node.type == 'TEX_IMAGE' else 380)


def time_window(root, sid):
    """Offset the sampled gas, keeping native local-frame visibility keys."""
    ordered = sorted(root.children, key=lambda ob: ob.name)
    if len(ordered) != LAST_FRAME:
        raise RuntimeError('Incomplete F-1 exhaust bake')
    grids = [ob.data for ob in ordered]
    for f, ob in enumerate(ordered):
        if f < b.N[sid]:
            ob.data = grids[f + OFFSETS[sid]]
        else:
            action = ob.animation_data.action
            bpy.data.objects.remove(ob, do_unlink=True)
            if not action.users:
                bpy.data.actions.remove(action)
    for grid in grids:
        if not grid.users:
            bpy.data.volumes.remove(grid)


def exhaust_grid(sid, collection):
    root = gas.simulate('BAND_Exits_'+sid, b.BAND_BOX, cooling_streams(),
                        frames=(1, LAST_FRAME), warm=WARM_FRAMES,
                        res=RESOLUTION, buoyancy=0., floor=False, swirl=.43,
                        slow=b.SLOW, seed=SEED, look=film_material(sid),
                        collection=collection)
    # All inlets and the grid use body coordinates. The exact same
    # rotation and translation are keyed by base for the physical stack.
    root.parent = b.body(sid)
    root['first_gas_frame'] = 1 + OFFSETS[sid]
    root['last_gas_frame'] = b.N[sid] + OFFSETS[sid]
    time_window(root, sid)
    return root


def build():
    for sid in b.views(*OFFSETS):
        with b.package('BAND', sid) as collection:
            exhaust_grid(sid, collection)
