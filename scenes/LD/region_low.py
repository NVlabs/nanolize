"""Low maritime cumulus passing the two tracking sites.

Coordinates inside each cell group are in metres. +Z starts at the
lifting condensation level, +Y points away from the ground station and +X
runs across the line of sight. Drift is in ENU on D_Air with the other weather.
"""
import math
import os
import tempfile
import time

import bpy
from mathutils import Vector, Euler
import numpy as np
import openvdb as vdb

import base as b
import craft
import sky

# Each tracking site sees its own pair in the same moving ENU frame.
BANK, TUFT = 0, 1
N_BANKS, N_TUFTS, N_TAILS = 2, 2, 3
ADVECTION_STEPS = 4
_CEILING = (125., 74.)  # height of fully exposed parcels above the base
MARCH_RATE = (6.25, 7.)
SEED = {'S1': (151, 351), 'S2': (195, 728)}
STEP_M = {'S1': (1.32, 1.35), 'S2': (1.90, 1.64)}
# Extinction in 1/m. Affects both the optical depth bake and the shader.
EXTINCTION = {'S1': (.15, .0064), 'S2': (.097, .00485)}
SETBACK_M = {('S2', BANK): 131.}
BOUNDS = {
    ('S1', BANK): ((-263, -130, -10), (68, 183, 181)),
    ('S1', TUFT): ((-96,  -84, -10), (129, 103, 101)),
    ('S2', BANK): ((-173,   -3, -10), (282, 339, 194)),
    ('S2', TUFT): ((-64, -108, -10), (325, 113, 121)),
}
FIELDS = ('LOW_Early', 'LOW_Late')
# Keep disk grids alive for this build. build.py packs the volume files
# into the blend, and the farm's standard gas restore reads those bytes.
_TMP = tempfile.TemporaryDirectory(prefix='low-cumulus-')


# Local (x,y,height), radii and water content. The individual updraughts
# and the cool hollows between heads live together in a single volume.
def _bank(sid):
    if sid == 'S1':
        return [
            ((-198,  55,  29), (132, 109, 42), .92),
            ((-195,  25,  85), (60, 68, 56), .98),
            ((-148,  -3,  59), (54, 62, 46), .89),
            ((-117, -14,  64), (42, 46, 30), .74),
            ((-119,  74,  96), (49, 72, 44), .865),
            ((-148, -10,  92), (39, 36, 28), .78),
            ((-92, -24,  57), (35, 33, 31), .84),
            ((-78,  72,  71), (58, 51, 35), .61),
            ((-86,  94,  25), (63, 68, 32), .44),
        ]
    return [
        ((-59, 238,  32), (135, 104, 49), .81),
        ((-73, 232,  79), (67, 72, 45), .89),
        ((-3, 151,  66), (66, 87, 56), .82),
        ((18, 118,  53), (44, 56, 33), .71),
        ((52, 177,  58), (65, 78, 53), .69),
        ((105, 154,  56), (65, 75, 34), .40),
        ((144, 175,  52), (83, 58, 31), .35),
    ]


def _tuft(sid):
    if sid == 'S1':
        return [
            ((42,  22,  27), (79, 50, 39), .84),
            ((-4, -17,  45), (43, 28, 18), .69),
            ((-34,  27,  23), (43, 29, 17), .58),
        ]
    return [
        ((233,   0,  33), (95, 85, 39), .85),
        ((162,  20,  50), (67, 60, 40), .72),
        ((129,  -8,  66), (54, 49, 24), .68),
        ((83,  18,  37), (68, 35, 16), .47),
    ]


def _tails(sid, side):
    return {
        ('S1', BANK): [((-31, 102,  60), (74, 66, 21), .34)],
        ('S2', BANK): [((197, 157,  62), (75, 85, 26), .34)],
        ('S2', TUFT): [((29, 43,  47), (67, 56, 18), .27)],
    }.get((sid, side), [])


# Small saturated parcels cresting into the drier air. These are parts
# of the existing updraughts. They share both entrainment and lighting
# with the adjacent cloud and cast shadows back into its hollows.
_CAPS = {
    'S1': (
        ((-203, -1, 121), (29, 32, 20)),
        ((-183,  6, 127), (24, 21, 17)),
        ((-172, -6, 125), (19, 21, 12)),
        ((-194, -8, 136), (17, 19, 15)),
        ((-209,-15, 133), (13, 12,  9)),
        ((-181,-20, 129), (12, 14, 10)),
        ((-138, -39, 86), (24, 22, 22)),
        ((-123, -42, 81), (17, 14, 11)),
        ((-95,  54, 106), (25, 34, 14)),
        ((-82,  44, 100), (16, 23, 12)),
    ),
    'S2': (
        ((-16, 137, 103), (30, 32, 19)),
        (( -2, 142, 110), (19, 27, 16)),
        (( 15, 145,  98), (17, 19, 14)),
        (( 45, 126,  66), (20, 30, 18)),
        ((-18, 112, 104), (17, 18, 17)),
        ((-34, 123,  98), (19, 16, 10)),
    ),
}


def _smooth(v, low, high):
    u = np.clip((v-low)/(high-low), 0., 1.)
    return u*u*(3.-2.*u)


def _octave(shape, scale, rng):
    # Faster to interpolate slabs than to sample voxels separately.
    grids = [np.arange(n, dtype=np.float32)/s+rng.uniform(.05, .95) for n, s in zip(shape, scale)]
    f = rng.standard_normal(tuple(int(x[-1])+2 for x in grids), dtype=np.float32)
    for axis, x in enumerate(grids):
        i = x.astype(np.int32)
        w = (x % 1).reshape(tuple(-1 if j == axis else 1 for j in range(len(shape))))
        w = .6*w + .4*w*w*(3.-2.*w)
        a = np.take(f, i, axis=axis)
        diff = np.take(f, i+1, axis=axis)
        diff -= a
        diff *= w
        a += diff
        f = a
    return f


def _fractal(shape, scale, rng, octaves=5, rate=.72):
    size = np.array(scale)
    f = np.zeros(shape, dtype=np.float32)
    for i in range(octaves):
        if min(size) < .75:
            break
        f += _octave(shape, size, rng)*(rate**i)
        size /= 2.09
    return f


def _wind(angle):
    wind = Vector(b.WIND)
    wind.rotate(Euler((0, 0, -angle)))
    return wind


_LIPS = {
    'S1': ((-27, 106, 61), (68, 37, 9)),
    'S2': ((165, 165, 58), (89, 34, 12)),
}


def _bank_water(sid, xyz, warped, field, fine, dx):
    """Fresh, saturated crests, mixing along the flanks and an uneven base."""
    x0, y0, z0 = xyz
    x, y, z = warped
    shape = field.shape
    # Wetter air keeps a scalloped edge to the young, rising caps.
    # Smaller mixing lengths here than on the sheared flanks.
    x1 = x0 + .39*(x-x0)
    y1 = y0 + .36*(y-y0)
    z1 = z0 + .44*(z-z0)
    for (cx, cy, cz), (rx, ry, rz) in _CAPS[sid]:
        d = ((x1-cx)/rx)**2 + ((y1-cy)/ry)**2 + ((z1-cz)/rz)**2
        d = .59 - .60*np.sqrt(d)
        field = np.maximum(field, d) + np.maximum(.12-np.abs(d-field),0.)**2/.48
    del d, x1, y1, z1

    # Mix water from the bank into its long, transparent shreds.
    centre, extent = _LIPS[sid]
    folded = _fractal(shape, np.array([31., 27., 4.])/dx,
                      np.random.default_rng(187+SEED[sid][BANK]), octaves=3)
    xx = x0+.36*(x-x0)-centre[0]
    yy = y0+.5*(y-y0)-centre[1]
    zz = z0+.44*(z-z0)+.13*xx+1.85*folded-centre[2]
    d = (xx/extent[0])**2+(yy/extent[1])**2+(zz/extent[2])**2
    tongue = np.clip(1.-d,0,1)**2 * _smooth(folded+.48*fine,-.6,.86)
    del d, xx, yy, zz, folded

    surplus = field + fine*.15 - .103
    wet = _smooth(surplus, -.058, .034) * _smooth(field, -.105, .325)
    wet += (.118 if sid == 'S1' else .33)*tongue*(1.-wet)
    del tongue
    wet *= _smooth(z, -15, 17)*_smooth(z0, -9, 13)

    # Entrainment at the lifting condensation level. The air feeding
    # each updraught arrives with a different specific humidity. Let
    # cool pockets sag to 730 m and drier air bite into the underside.
    r = np.random.default_rng(1879+SEED[sid][BANK])
    lamina = _fractal(shape, np.array([27.,52.,7.])/dx,r,octaves=3)
    level = _fractal(shape[:2], np.array([62.,112.])/dx,r,octaves=4)
    lift = 7. + 20.*_smooth(level, -.46, 1.45)
    base = z0 - lift[:,:,None] + 4.1*lamina + .32*(z-z0)
    wet *= (.14+.86*_smooth(base,-6.,17.))
    wet *= 1.-.78*_smooth(lamina,-.43,1.1)*_smooth(z0,52.,6.)
    if sid == 'S1':
        # Sheltered underside. Cool water collects in shallow folds
        # across the wind before the air mixes into the warm base.
        dry = _smooth(level[:,:,None]+.52*lamina, -.75,.63)
        wet *= 1.-(.89*dry)*_smooth(z0,46.,5.)
        shelf = ((x0+157.)/82.)**2 + ((y0+17.)/50.)**2
        draft = (z0+.50*(z-z0)-14.-lamina*5.-.18*(x0+166.))/11.
        skirt = np.maximum(1.-shelf-draft**2,0.)*_smooth(fine+.55*lamina,-.72,.57)
        wet += .083*skirt*(1.-wet)*_smooth(z0,-6.,9.)
        del shelf, draft, skirt, dry

        # Two pockets of warm air feed the lifted part of the base.
        # The longer one cuts obliquely back into the bank. Humid
        # rolls between them still reach the condensation level.
        tongue = x0+.17*y0+.27*(x-x0)+3.*lamina
        dry = np.maximum(1.-((tongue+143.)/47.)**2-((y0-65.)/121.)**2,
                         1.-((tongue+222.)/31.)**2-((y0-34.)/82.)**2)
        dry = _smooth(dry,-.35,.91)
        boundary = z0-35.*dry+.26*(z-z0)+4.5*lamina
        wet *= .035 + .965*_smooth(boundary, -7., 25.)
        del dry, boundary

        # Subcloud wisps in the shade. Two unequal folds, separated
        # in depth and stretched across the front of the cold pool.
        for cx, cy, cz, rx, ry, rz, slope in (
                (-185., -40., 24., 52., 27., 11., -.20),
                (-145., -16., 19., 38., 17.,  6.,  .13)):
            u = tongue-cx
            h = z0-cz + .19*(z-z0) - slope*u + 3.1*lamina
            d = (u/rx)**2+((y0-cy)/ry)**2+(h/rz)**2
            roll = np.maximum(1.-d,0.) * _smooth(lamina+.61*fine,-1.,.45)
            wet += .27*roll*(1.-wet)
        del u, h, d, roll, tongue

        # The thin crest carries wisps into drier air above the deck.
        wet *= .19+.81*_smooth(z0, 155, 125)
        # Dry air spills into the older, receding head. The nearer
        # updraught stays saturated above its first sunlit shoulder.
        wet *= 1.-.85*_smooth(x0,-159.,-110.)*_smooth(z0+.42*(z-z0),92.,136.)
        # Unsheltered scraps below the trailing lip evaporate first.
        wet *= 1.-_smooth(x0, -67, -18)*(.25+.73*_smooth(z0, 55, 39))
        wet *= 1.-.47*_smooth(x0,-25,15)
        wet *= 1.-.57*_smooth(x0,-128,-74)*_smooth(z0,50.,16.)
    else:
        # The near bank opens onto a channel of clear blue.
        wet *= .08+.92*_smooth(x0, 141, 11)
        wet *= 1.-.985*_smooth(x0,5.,32.)*_smooth(z0+3.*lamina,78.,96.)
    return wet


def _tuft_water(sid, xyz, z, field, fine, dx, rng):
    """Less saturated, wind-sheared remnants mix with drier air."""
    x0, y0, z0 = xyz
    shape = field.shape
    surplus = field + fine*.28 - .125
    wet = _smooth(surplus, -.08, .043) * _smooth(field, -.16, .42)
    wet *= _smooth(z, -15, 17)*_smooth(z0, -9, 13)
    layers = _fractal(shape, np.array([8., 23., 4.2])/dx, rng, octaves=3)
    layers += .50*fine
    wet *= 1.71*_smooth(layers, -1., .32)
    if sid == 'S2':
        # Over the nearest fragment the wind is almost aligned with
        # the lens. A long evaporating lip breaks up in thin layers.
        u = x0-109.
        v = y0-1.
        centre = z0+.26*(z-z0)+2.8*layers-.096*u
        dist = (u/104.)**2+(v/45.)**2+((centre-52.)/8.)**2
        curl = np.clip(1.-dist,0., 1.)*_smooth(layers+.4*fine,-.85,.39)
        wet *= (.54+.69*_smooth(centre,46.,80.))
        wet *= 1.-.80*_smooth(centre,64.,50.)*_smooth(centre,38.,53.)
        # Long moist filaments mark the interface between rising
        # and sinking air without outlining the whole tuft.
        strands = _fractal(shape, np.array([26.,38.,3.6])/dx,
                           np.random.default_rng(87), octaves=2)
        torn = _smooth(strands+.24*fine,-.62,.34)
        wet *= .22+.99*torn
        wet += 1.20*curl*torn
        arc = z0-57.-.16*u+.002*u*u+2.4*layers
        seam = ((u+18.)/105.)**2+(v/32.)**2+(arc/5.8)**2
        wet += .77*np.maximum(1.-seam,0.)*torn
        # One thin, curling sheet on the windward face. Its stretched
        # edge connects the fine spray to a denser fold. Dry air can
        # still enter between folds, particularly toward the bottom.
        q = x0-93.
        fold = z0-55.-.17*q+.0031*q*q + 2.4*layers + .23*(z-z0)
        band = (q/78.)**2 + ((y0+21.)/35.)**2 + (fold/7.9)**2
        wet *= .38+.68*_smooth(strands+.54*fine,-.33,.84)
        wet *= 1.-.50*_smooth(z0+.18*(z-z0),58.,23.)
        wet += 1.03*np.maximum(1.-band,0.)*_smooth(strands+.36*fine,-1.,.48)
    return np.minimum(wet, 1.)


def _moisture(sid, side, angle, shape, xyz, dx, scale, rng):
    """Find the saturated fraction of each volume element. Turbulence
    deforms the parcels together before fine mixing erodes the boundary.
    """
    def cloudnoise(length=71.):
        return _fractal(shape, (length*scale/dx)*np.array([1.1, 1.29, .86]), rng)
    x0, y0, z0 = xyz
    x = x0+scale*cloudnoise()*17
    y = y0+scale*cloudnoise()*14
    z = z0+scale*cloudnoise(56)*13
    field = np.full(shape, -10., dtype=np.float32)
    cells = _bank(sid) if side == BANK else _tuft(sid)
    wind = _wind(angle)
    for i, ((cx, cy, cz), (rx, ry, rz), strength) in enumerate(cells+_tails(sid, side)):
        # Shear the rising tails downwind, with 0.47 s of drift per metre.
        xx = x-cx
        yy = y-cy
        if i >= len(cells):
            shear = (z-cz)*.47
            xx -= shear*wind.x
            yy -= shear*wind.y
        d = (xx/rx)**2 + (yy/ry)**2 + ((z-cz)/rz)**2
        d = strength - np.sqrt(d)
        field = np.maximum(d, field)+np.maximum(0., .18-np.abs(d-field))**2/(4.*.18)
    del xx, yy, d
    fine = cloudnoise(17)
    if side == BANK:
        wet = _bank_water(sid, xyz, (x, y, z), field, fine, dx)
    else:
        wet = _tuft_water(sid, xyz, z, field, fine, dx, rng)

    # Let the volume run out of water before reaching a box face.
    for i, n in enumerate(shape):
        u = np.minimum(np.arange(n, dtype=np.float32), np.arange(n-1, -1, -1, dtype=np.float32))
        wet *= _smooth(u, 1, 1+.09*n).reshape(tuple(-1 if j == i else 1 for j in range(3)))
    wet[wet < .002] = 0.
    return wet


def _turn(wet, dt, dx, scale, rng, wind, z, ceiling):
    """Transport liquid water for one take. Inside the drifting parcel a
    small curl field folds the edges and the warm centre rises. Advect one
    axis at a time, with the upwind flux shared by adjacent control volumes.
    """
    shape = wet.shape
    spacing = (42.*scale/dx)*np.array([1., 1., .8])
    A = [_fractal(shape, spacing, rng, octaves=3, rate=.52) for _ in range(3)]
    # A little differential drift about the advected mean, fastest
    # at the exposed head. These velocities are local to the cloud,
    # with the 3.29 m/s transport already on the parented volume.
    wind.normalize()
    shear = _smooth(z, 7., ceiling)
    vel = []
    for i in range(3):
        j, k = (i+1) % 3, (i+2) % 3
        w = np.gradient(A[k], axis=j)-np.gradient(A[j], axis=k)
        w *= 4.*scale/dx
        w = np.clip(w, -.43, .43)
        if i == 2:
            w += (.29+.30*shear)*_smooth(wet,.025,.54)
            # Lift in the saturated head, subsidence in the flanking
            # dry air. Keep the peak Courant number below one.
            w += shear*(.63*_smooth(wet,.07,.56)-.20)
            w -= .15*(1.-shear)
        else:
            w += wind[i]*(.46*shear-.16)
        vel.append(w)
    del A
    # CFL below one even at the crest. No conditions outside the dry margin.
    water = wet.copy()
    stages = ADVECTION_STEPS
    for _ in range(stages):
        for i, flow in enumerate(vel):
            f = np.moveaxis(flow, i, 0)
            w = np.moveaxis(water, i, 0)
            u = (.5*dt/(dx*stages))*(f[1:]+f[:-1])
            flux = u*np.where(u > 0., w[:-1], w[1:])
            w[1:] += flux
            w[:-1] -= flux
    # Weak parcels evaporate where the air tumbles down into the
    # unsaturated layer. A climbing parcel cools and retains its water.
    water *= np.exp(-dt*.125*_smooth(water,.42,.01)*_smooth(vel[2],.36,-.34))
    water = np.clip(water, 0., 1.)
    water[water < .002] = 0.
    return water


def _sun_depth(sigma, direction):
    """Optical thickness from each cell to the light, using successive
    planes perpendicular to the largest component of the beam."""
    d = np.array(direction)
    axis = int(np.argmax(np.abs(d)))
    signs = [slice(None, None, -1 if a < 0 else 1) for a in d]
    rays = np.moveaxis(sigma[tuple(signs)], axis, 0)
    dy, dz = np.abs(np.delete(d, axis)/d[axis])
    depth = np.empty_like(rays)
    next_plane = np.zeros((rays.shape[1]+1, rays.shape[2]+1), dtype=np.float32)
    for i in range(len(rays)-1, -1, -1):
        p = next_plane
        t = ((1-dy)*p[:-1, :-1]+dy*p[1:, :-1])*(1-dz)+((1-dy)*p[:-1, 1:]+dy*p[1:, 1:])*dz
        dt = rays[i]*(.5/abs(d[axis]))
        depth[i] = t+dt
        next_plane[:-1, :-1] = depth[i]+dt
    return np.moveaxis(depth, 0, axis)[tuple(signs)]


def _diffuse(sigma, illumination):
    """Sweep the six faces of each voxel for light already scattered
    in this cloud. The source is proportional to intercepted flux.
    A short path to sunlit water opens the hollows of the billows,
    but the thickest part of the base gets little of that light.
    """
    trans = np.exp(-sigma*.57)
    source = (1.-trans)*illumination
    result = np.zeros_like(sigma)
    for axis in range(3):
        t, e, a = [np.moveaxis(v, axis, 0) for v in (trans, source, result)]
        arriving = np.zeros_like(t[0])
        for sign in (1, -1):
            arriving.fill(0.)
            for j in range(len(t)):
                i = j if sign == 1 else -j-1
                a[i] += arriving
                arriving *= t[i]
                arriving += e[i]
    return result*(1./6.)


def _light(wet, sid, side, angle, dx, ray):
    sun = b.sky()['sun']
    direct = sun.rotation_quaternion@Vector((0, 0, 1))
    # One effective Henyey-Greenstein lobe across this small solid angle.
    g = .35
    direct_gain = (1.-g*g) / (1.+g*g-2.*g*direct.dot(ray))**1.5
    direct.rotate(Euler((0, 0, -angle)))
    sigma = wet*(EXTINCTION[sid][side]*dx)
    tau = _sun_depth(sigma, direct)
    below = np.cumsum(sigma, axis=2)
    above = below[:, :, -1:]-below+sigma*.5
    below -= sigma*.5
    # Look up through the cloud in a fan of directions. Using only
    # the vertical depth leaves the cool, nearly flat condensation
    # layer without a sense of hollows between the rising parcels.
    open_sky = np.exp(-above*.86)
    if side == BANK:
        open_sky *= .20
        for slope in ((.85,.21,.48),(-.85,-.21,.48),(.21,-.85,.48),(-.21,.85,.48)):
            light = _sun_depth(sigma, slope)
            open_sky += .20*np.exp(-light*.86)
        del light
    # Scattering broadens the angular distribution with each pass.
    # For thin scraps approximate attenuation along the solar ray alone.
    direct_term = np.exp(-tau*1.48)
    secondary = np.exp(-tau*.77)
    broad = np.exp(-tau*.28)
    if side == BANK:
        bounce = _diffuse(sigma, secondary)
        # Directional light falls off faster behind a wet ridge.
        # Preserve the softer contribution that scatters back into it.
        secondary = .51*secondary*np.exp(-.50*tau) + .98*bounce
        broad = .70*broad + .85*_diffuse(sigma, bounce)
        del bounce
    solar = (direct_gain*direct_term + .625*secondary + .208*broad)/(4*math.pi)
    zenith = .49*(.23+.77*open_sky)
    earth = .42*(.28+.72*np.exp(-below*.60))
    # flight_sky dome / Atlantic means with the approved daylight trims
    # are about (.304, .400, .557) and (.136, .180, .249). Compress
    # skylight to a single channel as the chromaticities are alike.
    # Store water content and the two premultiplied contributions.
    factors = np.empty(wet.shape+(3,), dtype=np.float32)
    factors[..., 0] = wet
    factors[..., 1] = wet*solar
    factors[..., 2] = wet*(zenith*.557 + earth*.249)
    return factors


def _storage(name, sid, side, angle, ray):
    """Store both endpoints of the 3 s transport in one VDB. Interior
    displacement stays within a few voxels between the fields. Uniform
    wind acts separately on the whole volume via its location keys.
    """
    start = time.monotonic()
    rng = np.random.default_rng(SEED[sid][side])
    dx = STEP_M[sid][side]
    scale = (1. if sid == 'S1' else 1.22) * (.68 if side == TUFT else 1.)
    lo, hi = BOUNDS[sid, side]
    ijk = tuple(int(x/dx) for x in lo)
    shape = tuple(int((y-x)/dx) for x, y in zip(lo, hi))
    axes = [dx*(a+np.arange(n, dtype=np.float32)) for a, n in zip(ijk, shape)]
    xyz = np.meshgrid(*axes, sparse=True, indexing='ij')
    path = os.path.join(_TMP.name, name+'.vdb')
    wet = _moisture(sid, side, angle, shape, xyz, dx, scale, rng)

    dt = b.time_at(sid, b.N[sid]+2)-b.time_at(sid, 0)
    clouds = []
    for index, attr in enumerate(FIELDS):
        if index:
            wet = _turn(wet, dt, dx, scale, rng, _wind(angle), xyz[2], _CEILING[side])
        grid = vdb.Vec3SGrid()
        grid.transform = vdb.createLinearTransform(voxelSize=dx)
        grid.name = attr
        grid.copyFromArray(_light(wet, sid, side, angle, dx, ray), ijk=ijk)
        grid.saveFloatAsHalf = True
        grid.prune((0., 0., 0.))
        clouds.append(grid)
    vdb.write(path, grids=clouds)
    print(name, 'vdb', shape, dx, 'm', round(os.path.getsize(path)/1e6, 2),
          'MB in', round(time.monotonic()-start, 2), 's', flush=True)
    return path


def _arrange(tree):
    # Lay out the optical transfer and detail arms from left to right.
    columns = {}

    def level(node):
        if node not in columns:
            children = [link.to_node for port in node.outputs for link in port.links]
            columns[node] = max((1+level(n) for n in children), default=0)
        return columns[node]
    rows = {}
    for node in tree.nodes:
        col = level(node)
        node.location = (-235*col, rows.get(col, 0))
        rows[col] = node.location.y - (480 if node.type == 'TEX_NOISE' else 325)
        node.select = False


def _water(name, sid, side, angle):
    mat = bpy.data.materials.new(name.replace('LOW_', 'LOW_EMIT_'))
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    mat.cycles.volume_step_rate = MARCH_RATE[side]
    t = sky._T(mat.node_tree, 'LOW_')

    # Volume extinction + emitted term of the transfer equation, carrying
    # scattered daylight only along viewing rays.
    mat.cycles.emission_sampling = 'NONE'
    v, m = t.vmath, t.math
    t1 = b.N[sid]+2
    u = t.new('ShaderNodeValue', label='Advection').outputs[0]
    for frame in (0, t1):
        u.default_value = frame/t1
        u.keyframe_insert(data_path='default_value', frame=frame)
    for fc in craft.curves(mat.node_tree):
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    a, z = (t.new('ShaderNodeAttribute', attribute_name=k, label=k).outputs['Vector']
            for k in FIELDS)
    flux = v('ADD', a, v('SCALE', v('SUBTRACT', z, a), scale=u))
    wet, sol, amb = t.sep(flux)
    # Keep light levels in labelled sockets so a later lighting pass can
    # rebalance the cloud without rebuilding the optical depth grids.
    sun = b.sky()['sun'].data
    # The daylight pass sets the disk's exposure after these grids
    # are built. Fold its +.32 stops into this directional component.
    direct = m('MULTIPLY', sol, sun.energy * (2. ** .32))
    direct.node.label = 'Solar energy'
    solar = v('SCALE', tuple(sun.color), scale=direct)
    solar.node.label = 'Solar tint'
    sky_light = v('SCALE', (.546, .718, 1.), scale=amb)
    sky_light.node.label = 'Sky and ground'
    rad = v('ADD', solar, sky_light)
    tr = t.new('ShaderNodeVolumeCoefficients', label='Daylight in water')
    tr.inputs['Scatter Coefficients'].default_value = (0., 0., 0.)
    # Rising fringes at a scale below the advection stencil. Apply the
    # same varying opacity to absorption and to premultiplied daylight.
    p = t.new('ShaderNodeTexCoord').outputs['Object']
    # Carry the unresolved fringe along the same shear profile as
    # the grid. A sheltered, cooling skirt can curl below the core.
    h = t.ramp(t.sep(p)[2], 7., _CEILING[side])
    wind = _wind(angle).normalized()
    foot = (-.16*wind.x, -.16*wind.y, -.11)
    change = (.46*wind.x, .46*wind.y, .58)
    drift = v('ADD', foot, v('SCALE', change, scale=h))
    dt = b.time_at(sid, t1) - b.time_at(sid, 0)
    p = v('SUBTRACT', p, v('SCALE', drift, scale=m('MULTIPLY', dt, u)))
    if side == TUFT:
        # More dry air reaches into the thin remnants. Leave long,
        # transparent folds even across the face of the nearer tuft.
        stretch, length, detail = (.70, .33, 2.47), 12., 4.
        bias, lo, hi = .105, .518, .583
    else:
        stretch, length, detail = (.91, .67, 1.47), 5.9, 3.
        bias, lo, hi = .31, .499, .592
    perturb = t.noise(v('MULTIPLY', p, stretch), 1./length, detail, .635).outputs[0]
    edge = t.ramp(m('ADD', perturb, m('MULTIPLY', wet, bias)), lo, hi, 0., 2.61)
    limit = m('MULTIPLY_ADD', wet, -1.61, 2.61)
    factor = m('MULTIPLY', m('MINIMUM', edge, limit), EXTINCTION[sid][side])
    t.link(m('MULTIPLY', wet, factor), tr.inputs['Absorption Coefficients'])
    t.link(t.vmath('SCALE', rad, scale=factor), tr.inputs['Emission Coefficients'])
    t.link(tr.outputs[0], t.new('ShaderNodeOutputMaterial').inputs['Volume'])
    _arrange(mat.node_tree)
    return mat


def _fragment(c, sid, side):
    f, u, v, alt = b.CLOUD_MARKS['LOW'][sid][side]
    p = b.sightline(sid, f, u, v, alt)
    to_edge = p+b.origin(sid)-b.station(sid, f)
    angle = math.atan2(-to_edge.x, to_edge.y)
    horizontal = Vector((to_edge.x, to_edge.y, 0)).normalized()
    # The foreground lip drops below the S2 gate just before the cut.
    p += horizontal*SETBACK_M.get((sid, side), 0.)
    p.z += b.LOW_MSL - alt
    name = 'LOW_'+sid+('_Shred' if side == TUFT else '_Crest')
    vol = bpy.data.volumes.new(name)
    vol.filepath = _storage(name, sid, side, angle, to_edge.normalized())
    vol.materials.append(_water(name, sid, side, angle))
    obj = bpy.data.objects.new(name, vol)
    c.objects.link(obj)
    obj.visible_diffuse = obj.visible_glossy = obj.visible_volume_scatter = False
    obj.visible_shadow = obj.visible_transmission = False
    # Follow the weather in ENU. The moving origin supplies the apparent
    # downward motion as the camera follows the stack.
    obj.parent = b.air(sid)
    obj.rotation_euler.z = angle
    for i, t in b.samples(sid, pre=2, post=2):
        obj.location = p+Vector(b.WIND)*(t-b.time_at(sid, f))
        obj.keyframe_insert('location', frame=i)


def build():
    for sid in b.views('S1', 'S2'):
        with b.package('LOW', sid) as c:
            for side in (BANK, TUFT):
                _fragment(c, sid, side)
