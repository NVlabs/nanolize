"""Roll up the shear layer left by the end of the incandescent jet.

The shared flow has a moving 21 m inflow in wind-relative coordinates.
In S2 we can see mostly its first second, before its edges have much
time to roll up. Backtrace that *same* soot through a population of
rotating fluid elements shed by the jet, including the shear it already
has at the end of the luminous length. This is a kinematic model of
the unresolved mixing. No second source or extra render-time volume.

All distances here are in the moving air frame already used in gas.py.
An OpenVDB file stores the transported scalar at each shutter centre.
"""
import math
import numpy as np
import openvdb

SEED = 506290
# Support radius (m), eddies shed per metre, tangential speed scale (m/s).
BANDS = ((19., .27, 28.), (10.2, .60, 23.), (5.9, 2.60, 23.), (3.5, 5.85, 18.),
         (14.3, .41, 23.), (6.6, 2.35, 19.), (3.4, 5.4, 14.))
DX = .73
HALF_WIDTH = 47.
LENGTH = 220.       # ~149 m visible on axis at the deepest pan
PRE_ROLL = .168     # s of shear in the still-burning length


def shed(spec):
    """One continuous distribution in time, reused for every frame."""
    src = spec['sources'][0]
    path = np.asarray(src['mats']).reshape(-1, 4, 4)
    pos = path[:, :3, 3]
    dt = 1. / (spec['fps'] * spec['slow'])
    # Include eddies still developing just upstream at the last exposure.
    tail = pos[-1] + np.arange(1, 9)[:, None] * (pos[-1] - pos[-2])
    pos = np.vstack((pos, tail))
    when = np.arange(len(pos)) * dt
    rng = np.random.default_rng(SEED)
    for band, (outer, rate, speed) in enumerate(BANDS):
        if band == 4:
            # Let exterior turbulence break up the lips of these rolls.
            yield from _large_rolls(path, pos, when)
        z = pos[0, 2]
        while z < pos[-1, 2]:
            z += rng.uniform(.37, 1.63) / rate
            t = np.interp(z, pos[:, 2], when)
            xyz = np.array([np.interp(t, when, a) for a in pos.T])
            q = path[min(len(path)-1, round(t/dt)), :3, :3]
            angle = rng.uniform(0., math.tau)
            radial = q @ (math.cos(angle), math.sin(angle), 0.)
            tangent = q @ (-math.sin(angle), math.cos(angle), 0.)
            axis = tangent + rng.normal(0., .4 + band * .14, 3)
            axis /= np.linalg.norm(axis)
            radius = outer * rng.uniform(.73, 1.18)
            distance = .5 * src['size'][0] * rng.uniform(.8, 1.35)
            if band >= 4:
                distance += rng.uniform(5., 14.)
            center = xyz + radial * distance
            aft = rng.uniform(15., 34.)
            drift = radial * rng.uniform(-1., 9.) - q[:, 2] * aft
            if band >= 4:
                # Continued entrainment near the thinner outer edge.
                drift += radial * rng.uniform(1., 17.)
            # Most of the time the inner half of a roll moves aft.
            omega = -speed * rng.uniform(.6, 1.5) * 3.2 / radius
            if rng.random() < .2:
                omega *= -1
            yield t, center.astype('f'), drift.astype('f'), axis.astype('f'), radius, omega


def _large_rolls(path, pos, when):
    """Shed unequal arcs of a large roller at the perimeter.

    Its opposite arc can break at another height or fail to develop.
    The small shear elements outside the roller then shred its edge.
    """
    rng = np.random.default_rng(SEED + 195)
    z = pos[0, 2]
    while z < pos[-1, 2]:
        z += rng.uniform(19., 47.)
        t = np.interp(z, pos[:, 2], when)
        angle = rng.uniform(0., math.tau)
        for j in range(1 + int(rng.random() < .65)):
            if j:
                angle += math.pi + rng.uniform(-.86, .86)
                t += rng.uniform(-.174, .132)
            xyz = np.array([np.interp(t, when, a) for a in pos.T])
            q = path[min(len(path)-1, max(0, round(t/when[1]))), :3, :3]
            radial = q @ (math.cos(angle), math.sin(angle), 0.)
            tangent = q @ (-math.sin(angle), math.cos(angle), 0.)
            axis = tangent + rng.normal(0., .25, 3)
            axis /= np.linalg.norm(axis)
            radius = rng.uniform(22., 31.)
            center = xyz + radial * rng.uniform(15., 22.)
            drift = radial * rng.uniform(8., 17.) - q[:, 2] * rng.uniform(18., 38.)
            omega = -rng.uniform(76., 129.) / radius
            yield t, center.astype('f'), drift.astype('f'), axis.astype('f'), radius, omega


def _turn(points, origin, center, axis, radius, rotation, strain):
    """Inverse Rodrigues rotation. Compact support with zero edge shear."""
    # Bound the work to a neighbourhood, including points which may
    # already have moved here in the smaller-scale shear.
    start = (center - origin) / DX
    reach = (1.75 * radius + 1.5) / DX
    bounds = (reach, reach, reach*strain)
    region = tuple(slice(max(0, math.floor(i-r)), max(0, math.ceil(i+r)+1))
                   for i, r in zip(start, bounds))
    x, y, z = (p[region] for p in points)
    d2 = (x-center[0])**2 + (y-center[1])**2 + ((z-center[2])/strain)**2
    stencil = np.nonzero(d2 < radius*radius)
    weight = 1. - d2[stencil]/(radius*radius)
    # In a strong fold a parcel can come from outside this neighbourhood.
    # Ease its contribution to zero at the limits of the search.
    for i, coord in enumerate(stencil):
        r = abs(coord.astype('f') + region[i].start - start[i])
        weight *= np.clip((bounds[i]-r)*(3./bounds[i]), 0., 1.)
    a, b, c = axis
    turn = -rotation * weight * weight
    sn, cs = np.sin(turn), np.cos(turn) - 1.
    u, v, w = x[stencil]-center[0], y[stencil]-center[1], (z[stencil]-center[2])/strain
    axial = a*u + b*v + c*w
    x[stencil] += cs*(u - axial*a) + sn*(b*w - c*v)
    y[stencil] += cs*(v - axial*b) + sn*(c*u - a*w)
    z[stencil] += strain*(cs*(w - axial*c) + sn*(a*v - b*u))


def _sample(path, points, base, step):
    """Trilinear sample at departure points with a one-cell vacuum border."""
    den = openvdb.read(str(path), 'density')
    lo, hi = den.evalActiveVoxelBoundingBox()
    grid = np.zeros(np.subtract(hi, lo) + 3, dtype='f')
    den.copyToArray(grid, ijk=tuple(int(i)-1 for i in lo))
    index = np.zeros(points[0].shape, dtype='i')
    for i, p in enumerate(points):
        p -= base[i]
        p /= step
        p -= lo[i]-1
        np.clip(p, 0., grid.shape[i]-1.001, out=p)
        cell = p.astype('i')
        index *= grid.shape[i]
        index += cell
        p -= cell
    u, v, w = points
    flat = grid.ravel()

    def lerp(a, b, f):
        return a + (b-a)*f

    def face(s):
        p = index + s
        q = p + grid.shape[2]
        return lerp(lerp(flat[p], flat[p+1], w), lerp(flat[q], flat[q+1], w), v)

    return lerp(face(0), face(grid.shape[1]*grid.shape[2]), u)


def transport(source, output, meta, fr, rolls):
    """Redistribute the native density. Keep the gas.py object transform."""
    spec = meta['params']
    n = fr['frame'] - spec['frames'][0]
    time = n / (spec['fps'] * spec['slow'])
    m = np.asarray(spec['sources'][0]['mats'][n], dtype='f').reshape(4, 4)
    tip = m[:3, 3]
    base = np.asarray(spec['box'][0], dtype='f') + meta['dx']*.5
    first = np.floor((tip-base-(HALF_WIDTH, HALF_WIDTH, LENGTH)) / DX).astype('i')
    origin = first.astype('f') * DX + base
    extent = (2*HALF_WIDTH, 2*HALF_WIDTH, LENGTH + 26.)
    lines = [np.arange(math.ceil(w/DX), dtype='f')*DX + a for a, w in zip(origin, extent)]
    points = np.meshgrid(*lines, indexing='ij')
    for t, at, vel, axis, radius, omega in reversed(rolls):
        age = time-t
        if age <= -PRE_ROLL:
            continue
        # The local jet slows as it entrains surrounding air.
        center = at + vel * (.8 * (1. - math.exp(-age/.8)))
        if tip[2]-center[2] > LENGTH + 2*radius:
            continue
        turn = math.copysign(5.6 * (1.-math.exp(-(age+PRE_ROLL)*abs(omega)/5.6)), omega)
        # Axial strain elongates the rolls as the faster stream pulls
        # ahead of still air. Ease off as they entrain surrounding air.
        # Conjugating the rotation by this stretch preserves volume.
        strain = 1. + min(.69, .047*radius)*math.exp(-max(0., age)/1.06)
        _turn(points, origin, center, axis, radius, turn/strain**.5, strain)

    # Remaining outward momentum in the turbulent core. Compensate
    # for the changing cross section so that dilution follows the spread.
    aft = np.maximum(0., tip[2]-points[2])
    stretch = .79 + 1.04*(1.-np.exp(-aft/109.))
    radial2 = np.zeros_like(aft)
    for i, p in enumerate(points[:2]):
        axis = tip[i] - m[i, 2]*aft*.74
        radial2 += (p-axis)**2
        p[:] = axis + (p-axis)/stretch
    depth = tip[2] - lines[2]

    # Fast parcels have spent less time in the shear layer. Backtrace
    # only part way along the same trajectories, just at the injection
    # end. Include some of the spread of arrival times in the nozzle.
    i = np.searchsorted(-depth, -44.)
    lip = np.meshgrid(*lines[:2], lines[2][i:], indexing='ij')
    for a, p in zip(lip, points):
        a += .26 * (p[..., i:] - a)
    lip[2] -= 2.
    hot = _sample(source, lip, base, meta['dx'])
    density = _sample(source, points, base, meta['dx'])
    density /= stretch*stretch
    # The fast filament in the centre remains bright longer. Concentrate
    # carbon in the cooler mixing layer, then let the radial differences
    # die out. Measure radius before roll-up so the sheath tears with it.
    skin = np.clip(radial2 / 175., 0., 1.)
    shell = np.exp(-((np.sqrt(radial2)-10.8)/5.)**2)
    young = np.clip((73. - aft)/53., 0., 1.)
    cool = np.clip((.35*depth + .65*aft + 6.*skin + 4.)/17., 0., 1.)
    density *= cool*cool*(3.-2.*cool)
    density *= 1. + young*young*(1.18*shell - .27)

    # Carbon starts to cool over a range of stations. The fast and slow
    # streams overlap in the last 20 m of the flame. Distribute a fraction
    # of the same tracer along the flow with a tapered kernel.
    end = np.searchsorted(-depth, -95.)  # room for all taps before the transition
    section = density[..., end:]
    plume = np.zeros_like(section)
    for distance, weight in ((4., .16), (8., .24), (12., .27), (16., .21), (20., .12)):
        k = round(distance / DX)
        plume[..., k:] += weight * section[..., :-k]
    # The warm axial stream is still fast. Its shorter, colder margin
    # has lost that velocity dispersion. Evaluate the radius at the
    # departure point so the differential spread is itself advected.
    spine = np.clip((21.**2 - radial2[..., end:]) / (21.**2-6.**2), 0., 1.)
    spread = .39*spine*spine*(3.-2.*spine)*np.clip((45.-depth[end:])/31., 0., 1.)
    section += (plume - section) * spread

    # The fastest carbon has only just entered the shear layer. Keep
    # part of the original flow inside the first two jet diameters.
    # The slow, fully entrained component takes over progressively.
    early = np.clip((37. - depth[i:])/26., 0., 1.)
    onset = np.clip((depth[i:]+8.)/18., 0., 1.)
    fraction = .255*early*early*(3.-2.*early) * onset*onset*(3.-2.*onset)
    density[..., i:] += (hot - density[..., i:])*fraction
    density *= np.clip((depth + 21.)/14., 0., 1.)
    # Suppress the distant tail outside the optical field. The lowest
    # ray in the lead camera is well inside the full-strength range.
    density *= np.clip((LENGTH-depth)/44., 0., 1.)**2
    for i, line in enumerate(lines[:2]):
        dist = np.abs(line-tip[i])
        dims = [1, 1, 1]
        dims[i] = -1
        density *= np.clip((HALF_WIDTH-dist)/10., 0., 1.).reshape(dims)
    # Prune just the thin numerical fringe beyond the last visible wisps.
    density[density < .0048] = 0.
    g = openvdb.FloatGrid()
    g.copyFromArray(density, ijk=tuple(int(i) for i in first))
    g.name = 'density'
    g.gridClass = openvdb.GridClass.FOG_VOLUME
    g.transform = openvdb.createLinearTransform(voxelSize=DX)
    g.saveFloatAsHalf = True
    g.prune()
    openvdb.write(str(output), grids=[g])
    return int(g.activeVoxelCount())


def _bake(folder, source, meta, key, spec):
    """One cold pass. Publish the complete directory in a single rename."""
    import json
    import tempfile
    import time
    from pathlib import Path

    begin = time.monotonic()
    rolls = list(shed(meta['params']))
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix='.'+key) as tmp:
        work = Path(tmp)

        def process(frame):
            output = work / frame['file']
            voxels = transport(source / frame['file'], output, meta, frame, rolls)
            return dict(frame, voxels=voxels, mb=output.stat().st_size/1.e6)

        frames = []
        for frame in meta['frames']:
            frames.append(process(frame))
            if len(frames) % 10 == 0:
                print('WAKE mixing', len(frames), 'of', len(meta['frames']), flush=True)
        files = [dict(name=f['file'], size=(work / f['file']).stat().st_size) for f in frames]
        mb = sum(x['size'] for x in files)/1.e6
        dt = time.monotonic()-begin
        stats = dict(key=key, files=files, mb=mb, frames=frames, dx=DX,
                     source=spec['source'], params=spec, bake_s=dt, kit='WAKE transport')
        (work/'done.json').write_text(json.dumps(stats))
        try:
            work.chmod(0o755)
            work.rename(folder)
        except OSError:
            if not (folder/'done.json').exists():
                raise


def cache_id(parent):
    from hashlib import sha1
    import json
    spec = dict(revision=9, source=parent, seed=SEED, bands=BANDS,
                dx=DX, extent=(HALF_WIDTH, LENGTH), preroll=PRE_ROLL)
    return sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:20], spec


def resolve(root):
    """Use the native simulation cache and a separate refined cache.

    A shader change can reuse both. Bump the revision for a new integrator.
    Keep the original grid untouched so other packages can use it.
    """
    import gas
    import json
    from pathlib import Path

    raw = root['gas']
    source = Path(raw['folder'])
    key, spec = cache_id(raw['key'])
    own = gas._cache_root()
    for cache in gas._store_roots(own) + [own]:
        folder = Path(cache)/key
        if (folder/'done.json').is_file():
            break
    else:
        meta = json.loads((source/'done.json').read_text())
        _bake(folder, source, meta, key, spec)
    stats = json.loads((folder/'done.json').read_text())
    for ob in root.children:
        if ob.type == 'VOLUME':
            volume = ob.data
            volume['gas_key'] = key
            volume.filepath = str(folder / volume['gas_file'])
    root['transport'] = spec['source'] + ' -> ' + key
    print('WAKE shear', key, '%d densities at %.2f m, %.1f MB, %.1f s cold' %
          (len(stats['frames']), DX, stats['mb'], stats['bake_s']), flush=True)
