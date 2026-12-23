"""LIFE | Thin altocumulus seen from two tracking stations, 4.57 km MSL.

The two viewpoints sample quite different places in the same layer. Only
the far bank is used in S2. Only the two shreds are used in S3. The small
OpenVDB files are generated in this build and packed by build.py --save.

Each field is stirred in three dimensions before the local saturation
test. Older moisture stretches under the large shears. Newer filaments
trace shorter paths through the little rolls along the broken edge.
Three transported densities per field carry these folds through the pan.
Extinction is in inverse metres. The sightline fixes one reference time.
"""
from dataclasses import dataclass
import math
import os

import bpy
from mathutils import Vector

import base as b

# The isolated builds for the other three shots can skip the solver.
SHOTS = ('S2', 'S3')
if b.views(*SHOTS):
    from concurrent.futures import ThreadPoolExecutor
    import tempfile
    import numpy as np
    import openvdb
    import craft

    # Keep the backing files alive through save, then release them on exit.
    _TEMP = tempfile.TemporaryDirectory(prefix='LIFE_cloud_')


@dataclass(frozen=True)
class Field:
    label: str
    seed: int
    box: tuple              # Local ENU metres
    edge: tuple             # Mark on the edge inside the box
    pitch: float            # Metres per voxel
    extinction: float
    outer: float            # Largest eddy scale in metres
    shear: float
    lift: float             # Sensitivity to cooling by uplift
    mixing: float           # Dry layer contrast
    saturation: tuple       # Threshold and slope for liquid water
    half_frames: int        # Transport either side of the reference
    eddy: float             # Local stirring length in metres
    speed: float            # Residual speed in m/s, on top of MID_WIND


DISTANT = Field(
    'Sunlit_break', seed=4569, box=((-1530,-177,-161),(449,1060,342)),
    edge=(0.,0.,0.), pitch=3.2, extinction=.00158,
    outer=378., shear=.25, lift=.24, mixing=.25, saturation=(.485,6.5),
    half_frames=38, eddy=137., speed=1.85)
OPENING = Field(
    'Opening_curl', seed=4611, box=((-12,-24,-16),(87,32,17)),
    edge=(0.,0.,0.), pitch=.21, extinction=.0138,
    outer=22., shear=.232, lift=.21, mixing=.27, saturation=(.385,2.95),
    half_frames=13, eddy=8.4, speed=.25)
TRAILING = Field(
    'Trailing_thread', seed=4649, box=((-77,-19,-18),(17,28,22)),
    edge=(1.,12.,-8.), pitch=.21, extinction=.01275,
    outer=24., shear=.238, lift=.19, mixing=.34, saturation=(.385,2.95),
    half_frames=13, eddy=9.7, speed=.235)

OCTAVES, WAVES_PER_OCTAVE = 5, 7
DRY_OCTAVES, DRY_MODES = 3, 3
FINE_SEED, DRY_SEED, EDDY_SEED = 972, 683, 598  # offsets from field seed
TRANSPORT = (('LIFE_inflow', -1), ('LIFE_outflow', 1))
SLAB_CELLS, WORKERS = 175000, 4

# Initial moisture distributions before stirring. Each row gives a centre,
# three radii, relative water content and the slopes dN/dE, dZ/dE.
# Five overlapping sources, a denser detached head and two sunward flecks.
BANK = (
    ((-994, 135, 112), (452,161,105), .79, .24, -.06),
    ((-835, 322,  47), (240,124, 88), .70, .31, -.12),
    ((-749,  35, 126), (166,104, 95), .90, .28, -.05),
    ((-592, 136,  81), (122,103, 72), 1.05, .33, -.12),
    ((-377, 192,  62), (193, 102, 67), .93, .27, .04),
    ((-124, 138,  11), (136, 99, 69), 1.07, .30, .02),
    ((  65, 214,  34), (89, 62, 39), .78, .21, -.10),
    (( 169, 232,  30), (70, 42, 34), .55, .53, -.12),
)
# Disintegrating streamers. Their projection gets lower as they extend
# northward. Two pale strands under the bank, one pulled off its end.
STREAMERS = (
    ((-844,517,-13), (235,100,65), .67, .53, .02),
    ((-464,748,-34), (262, 87,36), .47, .46, -.09),
    ((-212,520,  0), (221, 66,41), .51, .74, -.06),
)
# Foreground at the long lens. On entry the camera catches a ragged
# upwind edge on the right. On exit a much thinner strand hangs left.
ENTRY = (
    (( 48, -2,  2), (27, 10,  6), .97, .20, .09),
    (( 27, -4,  2), (14, 6,  3.8), .84, .21, .11),
    (( 13, -3,  1), (14, 4,  2.3), .67, .32, .13),
    ((  6,  0,  0), (7,  4,  2.4), .39,-.21, .15),
    (( 21,  7, -4), (20, 5,  2.1), .64, .31, .06),
    (( 47, 13, -3), (22, 6,  3.6), .82, .42, .08),
    (( 35, 20, -5), (14, 4,  1.7), .45, .10, .13),
)
EXIT = (
    ((-42, 0,  2), (24, 11,  6), 1., -.45, .01),
    ((-24, 0,  3), (13,  6,  4), .88, -.10, .09),
    (( -9,-5,  2), (15,  4,  2), .62, .47, -.16),
    ((-21, 8, -2), (18,  5,  2.6), .58, .54, .07),
    ((-10,13, -2), (15,  3,  1.4), .47, .46, .13),
)


# Fast entrainment on the sides of the older cells. These pockets only
# experience the short wavelengths before the moist filaments evaporate.
# Negative amounts denote subsiding dry air punching through from above.
BANK_MIX = (
    ((-745, 225, 103), (77, 183, 33), -.18, -.72,  .17),
    ((-419, 195,  76), (56, 124, 36), -.46,  .09, -.19),
    ((-585, 179, 145), (109, 81, 38), .35,  .21, -.21),
    ((-965, 557, -27), (167, 57, 24), .62,  .91, -.09),
    ((-534, 718, -21), (191, 51, 17), .43,  .77,  .07),
    ((-287, 514,  17), (245, 54, 16), .49,  .59, -.16),
    (( 154, 227,  52), (123, 45, 16), .44,  .83, -.16),
    ((-827, 100, 108), (154, 66, 19), .47,  .95,  .15),
    ((-509, 148, 153), (253, 46, 16), .52,  .83, -.19),
    ((-278, 311,  79), (176, 55, 21), .31,  .64, -.24),
    (( -61, 175,   3), (112, 84, 25),-.39,  .52,  .17),
    (( -85,  94,  49), (128,64, 21), .71,  .72, -.13),
    ((-484, 607, -31), (237, 69, 21), .65,  .81,  .13),
    ((-681, 215,  82), (180, 72, 24), .53,  .44, -.11),
    ((-624, 310,  51), (139, 87, 31),-.54,  .65, -.11),
    (( 185, 255,  -8), (131, 65, 22), .82,  .82, -.32),
    ((-695, 167, 171), (180, 97, 16),-.49,  .22,  .11),
    ((-932, 311,  61), ( 84, 46, 16),-.37,  .45, -.06),
    ((-803,  92, 139), (156,114, 11), .39,  .55, -.21),
)


# The close fragments lie in two patches of wind shear. Their upstream
# lips just catch the sun as the camera climbs. The smaller cell is in
# drier air. Its last tongue narrows out towards the east.
ENTRY_MIX = (
    (( 13, -.4,   .9), (6.3,  6., 1.8), -.55,  .31,   .17),
    (( 17, -6.,  2.5), (13.,  5., 1.5),  .64,  .34,   .15),
    (( 13,  7., -4.1), (11., 4.8, 1.3),  .70, -.13,   .26),
    (( 25,  7.,   -.8), ( 8., 3.8, 1.4),  .56,  .45,   .17),
)
EXIT_MIX = (
    ((-16,   1,  2.), (5.5, 9.,  3.), -.46,  .18,  -.25),
    ((-10, -7.,  1.), (13., 5., 1.8),  .62,  .22,  -.12),
    (( -8,  8., -2.), (16., 5., 1.5),  .54,  .54,  -.18),
    (( -1, 13.,  .8), ( 9., 3.,  .9),  .23,  .59,  -.17),
    ((-13, 1.5, -.7), ( 9., 4.,  2.), -.36, -.22,   .05),
)


def _turn(x,y,z, at, radius, depth, angle, yaw):
    """Backtrace a local roll in a tilted vertical section of the wind.
    Rotation on concentric shells preserves the air volume. A short
    vortex turns faster at the centre and dies away along its axis.
    """
    cx,cy,cz = at
    u,v = math.cos(yaw),math.sin(yaw)
    dx,dy,h = x-cx,y-cy,z-cz
    r = u*dx+v*dy
    a = angle*np.exp(-(r*r+h*h)/(radius**2)-((u*dy-v*dx)/depth)**2)
    ca,sa = np.cos(a),np.sin(a)
    shift = (ca-1.)*r - sa*h
    x += u*shift
    y += v*shift
    z += (ca-1.)*h + sa*r


def _mixture(x,y,z,pockets):
    """Sum humidity in a slab. Beyond four radii a contribution
    is below 2e-11, so skip those sources for the whole slab.
    """
    low, high = float(x.min()), float(x.max())
    water = np.zeros_like(x)
    for (cx,cy,cz), (rx,ry,rz), amount, slope, tilt in pockets:
        if low > cx+4*rx or high < cx-4*rx:
            continue
        de = x-cx
        r2 = (de/rx)**2 + ((y-cy-de*slope)/ry)**2 + ((z-cz-de*tilt)/rz)**2
        water += amount*np.exp(-1.58*r2)
    return water


def _shears(seed, outer, strength):
    """Each velocity is perpendicular to its wave vector. Its phase is
    constant along a trajectory, so a shear step is exact. Backtrack in
    reverse order from the smallest eddy to the largest.
    """
    rng = np.random.default_rng(seed)
    for octave in reversed(range(OCTAVES)):
        for _ in range(WAVES_PER_OCTAVE):
            wavelength = outer * 2.**(-octave) * rng.uniform(.71,1.36)
            k, v = rng.normal(size=(2,3))
            k /= np.linalg.norm(k)
            v -= k * np.dot(k,v)
            v *= wavelength*strength / (np.linalg.norm(v)*math.sqrt(WAVES_PER_OCTAVE))
            yield ((k*(2*math.pi/wavelength)).astype(np.float32),
                   v.astype(np.float32), np.float32(rng.uniform(0,2*math.pi)))


def _dry_layers(field):
    """Small variations in the water already present in the source air."""
    rng = np.random.default_rng(field.seed + DRY_SEED)
    for octave in range(DRY_OCTAVES):
        for _ in range(DRY_MODES):
            direction = rng.normal(size=3)
            direction[2] *= 3.
            direction /= np.linalg.norm(direction)
            k = (2*math.pi/field.outer)*rng.uniform(1.7,4.6)*2**octave
            yield ((k*direction).astype(np.float32), rng.uniform(0,2*math.pi),
                   .63 * .73**octave)


def _stir(x, y, z, waves):
    """Trace the same air backwards through one band of eddy sizes."""
    for (a,c,d), (u,v,w), phi in waves:
        phase = a*x + c*y + d*z + phi
        np.sin(phase, out=phase)
        x += u*phase
        y += v*phase
        z += w*phase


def _parcel_density(xyz, field, waves, layers, pockets):
    x,y,z = xyz
    if field is DISTANT:
        # The large eddies are flattened by the stratification.
        x /= 1.09
        z /= .83
    height = z.copy()
    # Intercept moisture at successively older stages in the airflow.
    # The last sliver seen on the left has barely started to fold.
    size = WAVES_PER_OCTAVE
    _stir(x, y, z, waves[:-3*size])
    if field is TRAILING:
        _turn(x,y,z, (1.,7.,-1.), 4.3, 7.2, 1.15, .63)
        folded = _mixture(x,y,z,(
            ((-7.,5., -2.), (14.,5.,1.52), .91, .47,  -.13),
            (( .5,7.,-1.2), (7.1,3.1,1.), .64, .89,   .50)))

    _stir(x, y, z, waves[-3*size:-2*size])
    if field is DISTANT:
        # Two rolls at the base and two breaking up the sunlit edge.
        _turn(x,y,z, (-751,575,-13), 87., 138., -1.17, .53)
        _turn(x,y,z, (-286,528,  3), 74., 116.,   .86, .92)
        _turn(x,y,z, (-628,195,108), 91., 142.,  -.60, .47)
        _turn(x,y,z, ( 133,238, 34), 63.,  98.,  -.73, .58)
        mixed = _mixture(x,y,z,BANK_MIX)
        # Stratified sheets of condensation drawn out along the shear.
        humidity = np.zeros_like(x)
        for (a,c,d), ph, amp in layers:
            humidity += np.sin(a*.53*x+c*.63*y+d*(1.34*z+.14*x-.18*y)+ph)*amp
    elif field is OPENING:
        _turn(x,y,z, (14.,-2., 2.), 5.1, 9.7, -1.7, .46)
        _turn(x,y,z, (22., 6.,-3.), 3.7, 7.4,  1.3, .18)
        mixed = _mixture(x,y,z,ENTRY_MIX)
    else:
        _turn(x,y,z, (-14., -4., 2.), 4.6, 9.1, 1.48, .61)
        _turn(x,y,z, ( -6.,  9.,-2.), 3.9, 7.8, -1.7, .29)
        mixed = _mixture(x,y,z,EXIT_MIX)

    _stir(x, y, z, waves[-2*size:])
    # Vertical shear stretching the parcels downwind.
    x -= z*.65
    y -= z*1.02
    water = _mixture(x,y,z,pockets)
    layer = np.zeros_like(water)
    for (a,c,d), phi, amplitude in layers:
        layer += np.sin(a*x+c*y+d*z+phi)*amplitude
    # Approximate cooling with displacement. Descending air dries first.
    lifted = np.tanh((height-z)*(8./field.outer))
    water *= np.clip(1. + field.lift*lifted + field.mixing*layer, .08, 1.9)
    threshold, slope = field.saturation
    if field is DISTANT:
        water += mixed * np.clip(1. + .19*layer, .48, 1.55)
        water *= np.clip(1. + .48*humidity, .08, 1.74)
        # Continue to resolve the concentrated, newly lifted cells above
        # saturation instead of clipping the whole interior to one value.
        excess = np.maximum(0., (water-threshold)*slope)
        return (1.-np.exp(-excess)) * np.clip(
            1. + .31*lifted + .12*layer + .12*excess + .26*humidity, .24, 2.35)
    if field is TRAILING:
        water += folded * np.clip(1. + .14*layer, .61, 1.37)
    water += mixed * np.clip(1. + .21*layer, .42, 1.6)
    excess = np.maximum(0., (water-threshold)*slope)
    return (1.-np.exp(-excess)) * np.clip(
        1. + .15*lifted + .16*layer + .19*excess, .35, 1.48)


def _condense(field, pockets):
    """Backtrace through the shear field in parallel slabs. NumPy only
    in the workers. No Blender data or VDB grids are touched there.
    """
    lo,hi = np.array(field.box)
    origin = np.floor(lo/field.pitch).astype(int)
    dims = np.ceil(hi/field.pitch).astype(int) - origin + 1
    water = np.empty(dims, dtype=np.float32)
    waves = tuple(_shears(field.seed, field.outer, field.shear))
    if field is DISTANT:
        # One additional octave on scales of 12 to 20 m.
        fine = _shears(field.seed + FINE_SEED, field.outer*.040, .192)
        waves = tuple(fine)[-WAVES_PER_OCTAVE:] + waves
    layers = tuple(_dry_layers(field))
    step = max(1, SLAB_CELLS//(dims[1]*dims[2]))

    def fill(start):
        part = water[start:start+step]
        xyz = np.indices(part.shape, dtype=np.float32)
        off = origin.astype(np.float32)
        off[0] += start
        xyz += off[:,None,None,None]
        xyz *= field.pitch
        part[:] = _parcel_density(xyz, field, waves, layers, pockets)

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(fill, range(0,dims[0],step)))

    # The saturated air should already end inside the box. Measure the
    # amount caught by the soft safety margin if changing the sources.
    total = float(water.sum())
    for axis, span in enumerate(dims):
        edge = np.arange(span, dtype=np.float32)
        edge = np.minimum(edge, span-1-edge)
        edge = np.clip(edge/(span*.12), 0., 1.)
        weight = edge*edge*(3.-2.*edge)
        water *= weight.reshape(tuple(-1 if p == axis else 1 for p in range(3)))
    loss = 1. - float(water.sum())/total
    print('LIFE %s | %s cells at %.3g m | margin removes %.3f%%' %
          (field.label, ' x '.join(map(str,dims)), field.pitch, loss*100))
    water[water < .001] = 0.
    return water, tuple(map(int,origin))


def _sample(water, coords):
    """Trilinear interpolation of liquid water."""
    ijk = np.floor(coords).astype(np.int32)
    ix,iy,iz = ijk
    a,c,d = coords - ijk.astype(np.float32)

    def plane(j):
        return ((1-c)*((1-d)*water[j,iy,iz] + d*water[j,iy,iz+1])
                + c*((1-d)*water[j,iy+1,iz] + d*water[j,iy+1,iz+1]))
    return (1-a)*plane(ix) + a*plane(ix+1)


def _evolve(field, water, origin):
    """Advect on either side of the crossing in the co-moving air.

    Each component of velocity varies in the two transverse axes. In S2
    there is time for a head to rise while the downwind wisps dry.
    Use a two-voxel halo for the trilinear sampling of the endpoints.
    """
    active = water > 0
    for _ in range(2):
        for axis in range(3):
            active |= np.roll(active,1,axis=axis) | np.roll(active,-1,axis=axis)
    for axis in range(3):
        slabs = active.swapaxes(axis,0)
        slabs[:3] = slabs[-3:] = False
    ijk = np.array(np.nonzero(active), dtype=np.int32)
    xyz = (ijk.astype(np.float32) + np.asarray(origin,dtype=np.float32)[:,None])*field.pitch
    motion = np.zeros_like(xyz)
    rng = np.random.default_rng(field.seed + EDDY_SEED)
    for axis in range(3):
        for freq in (1.,2.1):
            a = rng.uniform(-math.pi,math.pi)
            phase = math.cos(a)*xyz[(axis+1)%3] + math.sin(a)*xyz[(axis+2)%3]
            phase *= 2*math.pi*freq/field.eddy
            phase += rng.uniform(-math.pi,math.pi)
            motion[axis] += np.sin(phase)/freq
    motion *= field.speed
    dt = field.half_frames/(b.FPS*b.SLOW)
    if field is DISTANT:
        # A broad rising column under the windward flank and a smaller
        # updraught under the head. Vertical speed varies across the
        # horizontal plane only. Bulk travel stays at MID_WIND.
        x,y = xyz[:2]
        rise = np.exp(-((x+688.)/416.)**2 - ((y-222.)/315.)**2)
        rise += .87*np.exp(-((x+65.)/170.)**2 - ((y-139.)/201.)**2)
        motion[2] += 2.4*rise
        # Lifting moist air condenses. Dry air mixes into the base
        # from below, reaching further up the downwind face. The
        # thinnest strands there evaporate first.
        low = np.clip((83. - xyz[2] + .065*(y-245.))/109., 0., 1.)
        lee = np.clip((y-360.)/235., 0., 1.)
        loss = low * (.14 + .14*lee) + .049*lee
        change = dt*(.087*np.tanh(motion[2]/1.6) - loss)
    else:
        change = dt*.21*np.tanh(motion[2]/.26)
    motion *= dt/field.pitch
    np.clip(motion, -1.96, 1.96, out=motion)
    for name, side in TRANSPORT:
        grid = np.zeros_like(water)
        q = _sample(water, ijk.astype(np.float32)-side*motion)
        q *= 1. + side*change/(.7+q)
        grid[tuple(ijk)] = q
        grid[grid < .001] = 0
        yield name,grid


def _drops(name, field, frame):
    """Single material for the three times. Lit entirely by the set."""
    mat = bpy.data.materials.new(name+'_Water')
    mat.use_nodes = True
    # Subdivide each visible fold several times along the ray.
    mat.cycles.volume_step_rate = 1.75
    nt = mat.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    info = new('ShaderNodeVolumeInfo')
    info.location = (-1220,120)
    water = info.outputs['Density']
    for j,(attr,side) in enumerate(TRANSPORT):
        channel = new('ShaderNodeAttribute')
        channel.attribute_name = attr
        channel.location = (-1220+j*350,-225)
        mix = new('ShaderNodeMix')
        mix.data_type = 'FLOAT'
        mix.location = (-900+j*300,0)
        link(water,mix.inputs[2])
        link(channel.outputs['Fac'],mix.inputs[3])
        for key,val in ((frame,0.), (frame+side*field.half_frames,1.)):
            mix.inputs[0].default_value = val
            mix.inputs[0].keyframe_insert('default_value',frame=key)
        water = mix.outputs[0]
    for fc in craft.curves(nt):
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'
    gain = new('ShaderNodeMath')
    gain.operation = 'MULTIPLY'
    gain.name = 'Local extinction'
    gain.inputs[1].default_value = field.extinction
    gain.location = (-285,0)
    scatter = new('ShaderNodeVolumeScatter')
    scatter.inputs['Color'].default_value = (.995,.998,1.,1.)
    scatter.inputs['Anisotropy'].default_value = .23
    scatter.location = (-65,0)
    output = new('ShaderNodeOutputMaterial')
    output.location = (165,0)
    link(water,gain.inputs[0])
    link(gain.outputs[0],scatter.inputs['Density'])
    link(scatter.outputs[0],output.inputs['Volume'])
    return mat


def _drift(obj, sid, mark, edge):
    frame,u,v,alt = mark
    anchor = b.sightline(sid,frame,u,v,alt) - Vector(edge)
    obj.parent = b.air(sid)
    obj['crossing'] = frame
    obj['altitude_msl'] = alt
    for f in (0,b.N[sid]+1):
        elapsed = b.time_at(sid,f) - b.time_at(sid,frame)
        obj.location = anchor + Vector(b.MID_WIND)*elapsed
        obj.keyframe_insert(data_path='location',frame=f)
    for fc in craft.curves(obj):
        fc.extrapolation = 'LINEAR'
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'


def _field(collection, sid, field, mark, pockets):
    name = 'LIFE_' + sid + '_' + field.label
    fog,origin = _condense(field, pockets)

    def bake(channel, density):
        grid = openvdb.FloatGrid()
        grid.name = channel
        grid.gridClass = openvdb.GridClass.FOG_VOLUME
        grid.transform = openvdb.createLinearTransform(voxelSize=field.pitch)
        grid.copyFromArray(density, ijk=origin)
        grid.saveFloatAsHalf = True
        grid.prune()
        return grid

    grids = [bake('density',fog)]
    grids.extend(bake(key,d) for key,d in _evolve(field,fog,origin))
    path = os.path.join(_TEMP.name, name+'.vdb')
    openvdb.write(path, grids=grids)
    vol = bpy.data.volumes.new(name)
    vol.filepath = path
    vol.materials.append(_drops(name,field,mark[0]))
    cloud = bpy.data.objects.new(name,vol)
    collection.objects.link(cloud)
    _drift(cloud,sid,mark,field.edge)


def _altocumulus(collection, marks):
    _field(collection, 'S2', DISTANT, marks[0], BANK + STREAMERS)


def _fragments(collection, marks):
    _field(collection, 'S3', OPENING, marks[0], ENTRY)
    _field(collection, 'S3', TRAILING, marks[1], EXIT)


def build():
    for sid in b.views(*SHOTS):
        with b.package('LIFE',sid) as collection:
            make = _altocumulus if sid == 'S2' else _fragments
            make(collection, b.CLOUD_MARKS['LIFE'][sid])
