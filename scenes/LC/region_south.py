"""Apollo 11 • wet exhaust crossing the south ramp of Launch Complex 39A.

All coordinates are pad coordinates. SPRAY ends inside the mouth and SITE
owns the two strips of gravel. The shared source supplies a horizontal tongue
and four staggered lift jets. A thinner, cooler current rolls over the lanes
under the rising heads and is only seen from the lagoon.
"""
import math
import bpy
import base as b
import shared as s

SEED = 505
SKIRT_SEED = 139
# West X, east X, length from the mouth, Z ceiling, base grid, upres pass.
# Only retain the part of the volume behind the shoulder of the tank in S1.
DOMAINS = {
    'S1': (-48., 94., 211., 113., 128, 1),
    'S3': (-88., 91., 223., 130., 134, 1),
    'S4': (-92., 114., 259., 207., 148, 1),
}
WARM_SECONDS = {'S1': 5.16, 'S3': 4.65, 'S4': 4.65}
THREADS = 20  # Kit child only. The scene build uses eight threads.
# Density, scattering anisotropy, radius of mouth bounce and its gain.
# Safe to tune after the bake. The opening is behind the mast in S1.
OPTICS = {
    'S1':     (.665, .21,  74., 1.17),
    'S3':     (.63,  .25,  85., 1.54),
    'S4':     (1.32, .092, 85., 1.54),
    'Runout': (.375, .131, 96.,  .73),
}

# Distance from opening, X, height above the apron, width, depth, speed,
# direction, heat, spread. Dense wet flow spreads across the two shoulders.
RUNOUT = (
    (29.,  0.,  .9, 21.8, 11.8, 69., (.045, -1., .12), .85, .21),
    (49., 12., 4.1, 17.6, 13.4, 60., (.31,  -1., .19), 1.3, .37),
    (76., -7., 3.6, 27.4, 14.2, 70., (-.085, -1., .127), .98, .35),
)
SKIRT_RES = 164


def _steam(low=False):
    """Two density fields share the same mouth light but condense separately."""
    k = 'Runout' if low else b.SID
    density, phase, reach, gain = OPTICS[k]
    mat = s.exhaust_material('SOUTH_EMIT_' + ('Under_' if low else 'Crest_') + b.SID,
                             kind='south', density=density, anisotropy=phase)
    tree = mat.node_tree
    N, L = tree.nodes.new, tree.links.new
    volume = next(n for n in tree.nodes if n.type == 'PRINCIPLED_VOLUME')
    dye = volume.inputs['Color'].links[0].from_node
    grade = dye.inputs[0].links[0].from_node
    z = grade.inputs[0].links[0].from_socket
    mass = next(n for n in tree.nodes if n.type == 'ATTRIBUTE'
                and n.attribute_name == 'density').outputs['Fac']
    distance = next(n for n in tree.nodes if n.type == 'VECT_MATH'
                    and n.operation == 'DISTANCE')
    fall = next(n for n in tree.nodes if n.type == 'MAP_RANGE' and
                n.inputs[0].is_linked and n.inputs[0].links[0].from_node == distance)

    def connect(n, label, *args):
        n.label = label
        for socket, arg in zip(n.inputs, args):
            if isinstance(arg, bpy.types.NodeSocket):
                L(arg, socket)
            else:
                socket.default_value = arg
        return n.outputs[0]

    def calc(op, label, *args):
        n = N('ShaderNodeMath')
        n.operation = op
        return connect(n, label, *args)

    def curve(label, x, start, stop, a=0., b=1.):
        n = N('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        return connect(n, label, x, start, stop, a, b)

    def mix(label, factor, a, b):
        return connect(N('ShaderNodeMixRGB'), label, factor, a, b)

    # Soot rises with pockets of heavy flow. The layers entrain independently.
    # Thin, cool skirts pass in front of warmer caps.
    wide = b.SID == 'S4'
    limits = {'S1': (.32, .92), 'S3': (.022, .51),
              'S4': (.157, .556), 'Runout': (.157, .64)}
    wet = curve('Condensed heads', mass, *limits[k])
    if low:
        # Heavy soot and cleaner droplets race side by side across
        # the slope. The soot line is carried by the runout concentration.
        ash = curve('Heavy parcels', mass, .31, .89, -7.2, 11.8)
        height = calc('SUBTRACT', 'Soot entrainment', z, ash)
    else:
        height = calc('MULTIPLY_ADD', 'Uplift from grade', wet, -7.5 if wide else -5.3, z)
    L(height, grade.inputs[0])
    grade.inputs[1].default_value = -27. if low else (-24. if wide else -23.)
    grade.inputs[2].default_value = 1.5 if low else 3.
    dye.inputs[1].default_value = (.206, .136, .095, 1.) if wide else (.215, .148, .106, 1.)
    veil = (.681, .679, .664, 1.) if low else (.641, .689, .739, 1.)
    cap = (.97, .87, .746, 1.) if low else (1., .962, .858, 1.)
    if not wide:
        veil = (.52, .552, .598, 1.) if k == 'S1' else (.832, .841, .842, 1.)
        cap = (.986, .952, .874, 1.)
    L(mix('Mist and dense heads', wet, veil, cap), dye.inputs[2])

    fall.inputs[2].default_value = reach
    fall.inputs[3].default_value = gain
    volume.inputs['Emission Color'].default_value = (1., .393, .069, 1.)
    if wide:
        # Keep the shared quadratic extinction in the wet centres.
        # The mist at the entraining surface thins faster into the sky.
        sigma = volume.inputs['Density'].links[0].from_node
        L(calc('MULTIPLY_ADD', 'Condensation', wet, density*.895, density*.105),
          sigma.inputs[1])
        # Return in the throat is proportional to local extinction.
        # The line source is longest down the axis of the blast.
        axes = (1.22, .74, 1.27)
        along = N('ShaderNodeVectorMath')
        along.operation = 'MULTIPLY'
        pos = distance.inputs[0].links[0].from_socket
        L(connect(along, 'Down the trench', pos, axes), distance.inputs[0])
        origin = tuple(distance.inputs[1].default_value)
        distance.inputs[1].default_value = tuple(d*a for d, a in zip(origin, axes))
        scatter = volume.inputs['Emission Strength'].links[0].from_node.inputs[0].links[0].from_node
        strength = calc('MULTIPLY', 'Scattering mass', mass, sigma.outputs[0])
        heat = curve('Direct return', mass, .19, 1.24, .068, 1.55)
        L(calc('MULTIPLY', 'Heat inside the fold', heat, strength), scatter.inputs[1])
        L(mix('Gold and ochre', curve('Pressure', mass, .49, 1.66),
              (1., .192, .018, 1.), (1., .492, .091, 1.)), volume.inputs['Emission Color'])
    elif k == 'S1':
        # Leave the dark lattice legible against a moving patch of warm
        # gas. Suppress excess return in the thinnest spray.
        strength = volume.inputs['Emission Strength']
        mass_gate = curve('Return behind mast', mass, .31, .96, .025, 1.52)
        L(calc('MULTIPLY', 'Mast return', strength.links[0].from_socket, mass_gate), strength)
    _layout(tree)
    return mat


# The 1 m wavelet solve resolves the bulk flow and supplies every moving
# surface. Model mixing across the thinner shear sheets as a displacement
# of the concentration gradient. Bake it into copies of the S4 crest grids
# at build time so the eight-bounce volume shader has no procedural lookup.
# Hold the temporary directories until pack_all(). Never edit simcache.
_VOLUMES = []
_INTERVAL = 10
_PERIOD = 128


def _spectrum(seed):
    """Unit variance small eddies. Roll off above the mesh cutoff and
    below the inertial range. The k^(-11/6) amplitude gives the k^(-5/3)
    radial energy spectrum in three dimensions between the two limits.
    """
    import numpy as np
    n = _PERIOD
    x = np.fft.fftfreq(n)**2
    kr = x[:, None, None]+x[None, :, None]+x[:n//2+1]
    cut = (kr+.005)**(-11/12) * (1.-np.exp(-kr/.022)) * np.exp(-kr*3.8)
    field = np.random.default_rng(seed).standard_normal((n, n, n), dtype=np.float32)
    eddies = np.fft.irfftn(np.fft.rfftn(field)*cut).astype(np.float32)
    eddies /= eddies.std()
    return np.tile(eddies, (2, 3, 3))


def _refine(grid, origin, f, old, new):
    """Break the solver's thin shear sheets. Keep the same large folds."""
    import numpy as np
    lo, hi = grid.evalActiveVoxelBoundingBox()
    dim = tuple(a-b+1 for a, b in zip(hi, lo))
    d = np.zeros(dim, dtype=np.float32)
    grid.copyToArray(d, ijk=lo)
    total = d.sum(dtype=np.float64)
    # Share some droplets with the cells above and below a thin sheet.
    d[:, :, 1:-1] = .62*d[:, :, 1:-1]+.19*(d[:, :, 2:]+d[:, :, :-2])
    # This solver grid already travels with the wind. Relative to it,
    # one cell per frame is 24 m/s in the outer crest. Two cells give
    # 48 m/s at the fast rising heads. Renew before stretching too far.
    width = grid.transform.voxelSize()[1]
    y = origin[1] + (lo[1]+np.arange(dim[1], dtype=np.float32))*width
    near = np.clip((y-b.MOUTHS[0]+114.)/76., 0., 1.)[None, :, None]
    near = near*near*(3.-2.*near)

    def sample(field, t):
        start = (lo[0], lo[1]+t, lo[2]-t)
        return field[tuple(slice(a % _PERIOD, a % _PERIOD+length) for a, length in zip(start, dim))]

    def transport(field, t, sl):
        return sample(field, t)[sl]*(1.-near)+sample(field, 2*t)[sl]*near

    t = (f-1) % _INTERVAL
    x = t/_INTERVAL
    blend = x*x*(3.-2.*x)
    gain = (.218+.096*near)/math.sqrt(blend*blend+(1.-blend)**2)
    # Process a few planes together so the temporary arrays fit in cache.
    # The one-plane halo gives each slab the same centred difference at
    # its boundary. There is no modulation where the grid is empty.
    result = np.empty_like(d)
    for i in range(0, dim[0], 6):
        j = min(i+6, dim[0])
        sl = slice(i, j)
        sheet = d[sl]
        delta = np.zeros_like(sheet)
        left, right = max(i, 1), min(j, dim[0]-1)
        if left < right:
            delta[left-i:right-i] = np.abs(d[left+1:right+1]-d[left-1:right-1])
        delta[:, 1:-1, :] += np.abs(sheet[:, 2:, :]-sheet[:, :-2, :])
        delta[:, :, 1:-1] += np.abs(sheet[:, :, 2:]-sheet[:, :, :-2])
        delta *= gain
        if t:
            delta *= (transport(old, t, sl)*(1.-blend) +
                      transport(new, t-_INTERVAL, sl)*blend)
        else:
            delta *= sample(old, 0)[sl]
        np.clip(delta, -.59*sheet, .86*sheet, out=delta)
        np.add(sheet, delta, out=result[sl])
    d = result
    # Normalize before the final solver clamp and sparse grid cutoff.
    d *= total/max(d.sum(dtype=np.float64), 1.e-9)
    np.clip(d, 0., 2., out=d)
    grid.clear()
    grid.copyFromArray(d, ijk=lo, tolerance=.004)


def _bed(grid, origin):
    """Continue the tangential wall jet through the numerical guard cells
    above the two road surfaces. Never bridge a gap away from the slope."""
    import numpy as np
    lo, hi = grid.evalActiveVoxelBoundingBox()
    # The first occupied layer is typically one voxel above the floor.
    if lo[2] == 1:
        lo = (*lo[:2], 0)
    step = grid.transform.voxelSize()[2]
    # The side shoulders join the crawler lanes at X=29 and have the
    # same 12.8 m drop in 50 m along X, in addition to the 5% grade.
    x, y, z = [origin[i]+step*np.arange(lo[i], hi[i]+1, dtype=np.float32)
               for i in range(3)]
    n = min(len(z), int((b.APRON_Z+8.-z[0])/step)+1)
    if n <= 4:
        return  # no guard region at preview resolution
    start = b.MOUTHS[0]
    apron = b.APRON_Z+.05*(y-start)
    slope = apron[None, :]-.256*np.maximum(0., np.abs(x[:, None])-29.)
    ramp = np.maximum(slope, b.GRADE)
    mask = np.clip((start-36.-y)/32., 0., 1.)[None, :, None]
    slab = np.zeros((len(x), len(y), n), np.float32)
    grid.copyToArray(slab, ijk=lo)
    # Only a few voxels immediately over the ground. Carry an average
    # across the unresolved thickness, without a solid colour at contact.
    height = z[None, None, :n-4]-ramp[:, :, None]
    fade = mask*np.clip(1.-height/4.25, 0., 1.)*np.clip(height+1., 0., 1.)
    gas = (slab[:, :, 2:n-2]+slab[:, :, 3:n-1]+slab[:, :, 4:n])*(1./3.)
    bottom = slab[:, :, :n-4]
    bottom += fade*np.maximum(gas-bottom, 0.)
    grid.copyFromArray(slab, ijk=lo, tolerance=.004)


def _detail(bank, skirt=False):
    """Pack the local condensate and leave the upstream grids reusable."""
    import openvdb as vdb
    import os
    import tempfile
    tmp = tempfile.TemporaryDirectory(prefix='SOUTH_S4_drop_')
    _VOLUMES.append(tmp)
    slot = -1
    new = None
    for ob in sorted(bank.children, key=lambda ob: ob.name):
        v = ob.data
        fn = v['gas_file']
        frame = int(fn.split('_')[-1].split('.')[0])
        k = (frame-1)//_INTERVAL
        if not skirt and slot != k:
            old = new if new is not None and slot+1 == k else _spectrum(SEED+k)
            new = _spectrum(SEED+k+1) if k*_INTERVAL+1 < b.N else None
            slot = k
        grid = vdb.read(v.filepath, 'density')
        if skirt:
            _bed(grid, ob.location)
        else:
            _refine(grid, ob.location, frame, old, new)
        target = os.path.join(tmp.name, fn)
        vdb.write(target, grids=[grid])
        v.filepath = target
        v['gas_key'] = 'SOUTH_condensed_' + v['gas_key']


def _layout(tree):
    """Lay out the shared and local nodes from physical inputs to output."""
    output = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL')
    depth = {}

    def upstream(n, d):
        if depth.get(n, -1) >= d:
            return
        depth[n] = d
        for socket in n.inputs:
            for link in socket.links:
                upstream(link.from_node, d+1)
    upstream(output, 0)
    counts = {}
    for node, d in depth.items():
        i = counts.get(d, 0)
        node.location = (-290*d, -455*i)
        counts[d] = i+1


def _bank(col):
    """Only the two shared trench walls intersect the hot domain."""
    west, east, length, ceiling, res, detail = DOMAINS[b.SID]
    y = b.MOUTHS[0]
    bounds = ((west, y-length, b.GRADE), (east, y+15., ceiling))
    walls = tuple(ob for ob in b.SOLIDS if '.Wall' in ob.name)
    return s.launch_gas('SOUTH_' + b.SID + '_Ramp', kind='south',
                        box=bounds, obstacles=walls, res=res, wind=b.WIND,
                        warm=math.ceil(b.RATE*WARM_SECONDS[b.SID]),
                        seed=SEED, threads=THREADS, detail=detail,
                        buoyancy=3.35 if b.SID == 'S4' else 6.,
                        collection=col, look=_steam(), hold=True, **b.fx_args())


def _ramp_baffles(col):
    """Invisible solids under the sloping road and the rising runout.
    Match hardstand()'s centre drainage channel and five percent grade.
    No extra visible meshes on SITE's concrete.
    """
    y, z, g = b.MOUTHS[0], b.APRON_Z, b.GRADE
    half = .5*b.TRENCH[0]
    toe = y-(z-g)/.05
    cross = -120.
    lanes = ((y, z), (toe, g))
    centre = ((y, g), (cross, z-.05*(y-cross)), (toe, g))
    for name, a, c, profile in (('West', -29., -half, lanes),
                                ('East', half, 29., lanes),
                                ('Median', -half, half, centre)):
        path = list(profile)+[(toe, g-5.), (y, g-5.)]
        n = len(path)
        verts = [(x, u, h) for x in (a, c) for u, h in path]
        faces = [tuple(reversed(range(n))), tuple(range(n, n*2))]
        for i in range(n):
            j = (i+1) % n
            faces.append((i, j, n+j, n+i))
        part = 'SOUTH_Baffle_' + name
        mesh = bpy.data.meshes.new(part)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        ob = bpy.data.objects.new(part, mesh)
        col.objects.link(ob)
        ob.hide_render = True
        ob.display_type = 'WIRE'
        yield ob


def _ground_roll(col):
    """Water-laden gas retains momentum down the grade after the hot turn."""
    gas = s._gas()
    y = b.MOUTHS[0]
    paths = []
    for dist, x, dz, w, h, speed, direction, heat, spread in RUNOUT:
        paths.append(gas.opening((x, y-dist, b.APRON_Z+dz), (w, h), speed,
                     direction, heat=heat, spread=spread, smoke=.91,
                     start=b.frame_at(-3.19+dist/67.), ramp=.32))
    mat = _steam(True)
    gain = mat.node_tree.nodes['Mouth'].outputs[0]
    for t, power in ((2., 1.), (6., .87), (12., .34), (17., 0.)):
        gain.default_value = power
        gain.keyframe_insert('default_value', frame=b.frame_at(t))
    return gas.simulate('SOUTH_' + b.SID + '_Runout',
                        ((-116., y-284., b.GRADE), (124., y-13., 84.)), paths,
                        obstacles=tuple(_ramp_baffles(col)),
                        frames=(1, b.N), slow=b.SLOW, warm=math.ceil(b.RATE*5.34),
                        res=SKIRT_RES, detail=1, floor=True, wind=b.WIND,
                        buoyancy=1.6, swirl=.82,
                        collection=col, look=mat, hold=True, seed=SKIRT_SEED, threads=THREADS)


def _handles(root):
    """Extend frame 1 across the shutter, as hold=True does at the tail."""
    first = min(root.children, key=lambda o: o.name)
    for prop in ('hide_viewport', 'hide_render'):
        first.keyframe_delete(prop, frame=0)
    mat = first.data.materials[0]
    mat.node_tree.animation_data.action.name = mat.name + '_Bounce'


def build():
    scene = bpy.context.scene
    frame, sub = scene.frame_current, scene.frame_subframe
    with b.active('SOUTH') as col:
        if b.SID not in DOMAINS:
            return
        bank = _bank(col)
        _handles(bank)
        if b.SID == 'S4':
            low = _ground_roll(col)
            _handles(low)
            _detail(low, skirt=True)
            _detail(bank)
        scene.frame_set(frame, subframe=sub)
