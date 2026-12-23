"""Nose to nose · Earth. Optical depth, a high shadowing veil and Pacific cumulus.

The original Atlas layers and orbital track belong to shared.earth / base.
The Pacific deck follows the same coordinates and appears only at injection.
Build once, then call base.setup_shot(sid) to bake the selected epoch.
Lengths in the shaders are metres except in the air column calculation.
"""
import bpy
import numpy as np
import shared
import base

R = shared.EARTH_R
S = base.SUN_DIR
# Match the rig sampling, including guards on both sides of the cut.
SPIN_RATE = .004178    # deg/s
KEYS = (*range(0,217,8),217)
GLOBE_LAYERS = ('Surface', 'Weather', 'Air')
WIND_SEED = 71669
HUMIDITY_GRID = (197, 251)
DECK_CELLS = (378, 408)
# E longitude, latitude, along and across 1-sigma radii (km), degrees
# north of east. These are flow envelopes, not individual cloud sprites.
TRADE_WINDS = (
    (-154.65, 8.73, 194., 24., -21.),
    (-157.86, 8.26, 138., 34., 34.),
    (-156.62, 5.95, 242., 37., -10.),
)
BREAKS = (
    (-154.8, 8.75, 17.,  8., -31.),
    (-153.6, 8.43, 35., 13.,  28.),
    (-157.5, 8.33, 24., 15.,  34.),
    (-156.14, 6.17, 43., 14., -10.),
    (-157.97, 8.5,  32., 21.,  16.),
)
CIRRUS = ((-155.4, 7.46, 250., 59., -35.), (-63., 22., 660., 92., 20.))
DRY_AIR = (
    (-155.9, 5.5, 191., 122., 15.), (-154., 8.46, 137., 74., -36.),
    (-71., -.95, 630., 374., 22.), (-83., 8., 694., 287., -20.),
)
COASTAL_HAZE = ((-63., 9., 940., 275., -25.), (-67., 44., 710., 247., 26.))
# Regional air masses with different aerosol burdens. The upper air stays clear.
AIR_MASSES = (
    (-149., 7., 198., 97., -14.), (-146., 2., 231., 146., 34.),
    (-32., 50., 728., 314., -8.), (-93., -6., 660., 282., 33.),
)
# Broad water masses, carried with the basins. The projected water mask
# alone defines the shoreline. Avoid tracing the relief baked into day RGB.
UPWELLING = (
    (-54., 49., 412., 179., -23.), (-62.7, 45., 315., 156., 16.),
    (-51.3, 43., 168., 275., 38.), (-41., 38., 501., 152., 19.),
    (-78.5, 11.6, 430., 149., 10.), (-88., 19., 306., 155., 55.),
    (-66., 14., 443., 226., -15.), (-86.5, 3.5, 545., 187., -19.),
)
ALBEDO_OCEAN = (.0022, .0074, .020)
AIR_STRENGTH = 1.


# Preintegrate the two scattering terms in the optical shell. No volume
# intersections. The table axes are ray impact height and solar elevation
# at the 8 km point on the ray, both measured from the *current* centre.
RAY_LUT = (256, 129, 205, 69)  # disc, limb, Sun elevations, ray intervals
SUN_LEVEL = (1.0, .966, .918)
TROP = 8.
H_R, H_M = 7.7, 1.7
SIGMA_R = (.0055, .0131, .028)
SIGMA_M = (.0072, .0067, .0064)
AEROSOL_G = .725
OZONE = (.032, .024, .0027)  # effective vertical Chappuis-band absorption


class Shader(shared._PlanetShader):
    """Small extensions to shared.py. Preserve the Atlas material slots."""
    def __init__(self, mat):
        self.k = shared._Kit('EARTH_Optics')
        self.mat = mat
        mat.use_nodes = True
        self.nodes = mat.node_tree.nodes
        self.nodes.clear()
        self.rows = {}
        self.link = mat.node_tree.links.new
        self.vector = None
        self.g = self.node('NewGeometry').outputs

    def img(self, key, vec=None):
        n = self.node('TexEnvironment')
        n.label = key
        n.image = bpy.data.images['EARTH_Atlas.earth_' + key]
        n.interpolation = 'Linear'
        self.put(n, 0, self.coords() if vec is None else vec)
        return n.outputs[0]

    def attr(self, name):
        n = self.node('Attribute')
        n.attribute_name = 'EARTH_' + name
        n.label = name
        return n.outputs['Fac']

    def field(self, name, scale, detail=3., coord=None, rough=.57):
        n = self.node('TexNoise')
        n.label = name
        self.put(n, 'Vector', self.coords() if coord is None else coord)
        self.put(n, 'Scale', scale)
        self.put(n, 'Detail', detail)
        self.put(n, 'Roughness', rough)
        return n.outputs['Fac']

    def plus(self, a, b): return self.math('ADD', a, b)
    def mul(self, a, b): return self.math('MULTIPLY', a, b)
    def sub(self, a, b): return self.math('SUBTRACT', a, b)
    def dot(self, a, b): return self.v('DOT_PRODUCT', a, b)
    def scale(self, a, b): return self.v('SCALE', a, b)
    def smooth(self, x, a, b, low=0., high=1.):
        y = self.remap(x, a, b, low, high)
        y.node.interpolation_type = 'SMOOTHSTEP'
        return y

    def output(self, last):
        self.end(last)
        # Lay each calculation out by depth from the output.
        depth = {}
        for n in reversed(list(self.nodes)):
            level = depth.get(n, 0)
            for i in n.inputs:
                for link in i.links:
                    depth[link.from_node] = max(depth.get(link.from_node, 0), level + 1)
        rows = {}
        for n in self.nodes:
            d = depth.get(n, 0)
            n.location = (-268*d, -rows.get(d, 0))
            rows[d] = rows.get(d, 0) + (690 if n.type == 'BSDF_PRINCIPLED' else 420)
        return self.mat


def envelope(lon, lat, group):
    total = np.zeros_like(lon)
    for x, y, a, b, tilt in group:
        u = ((lon-x+180.) % 360. - 180.) * 111.2 * np.cos(np.radians(y))
        v = (lat-y)*111.2
        c, s = np.cos(np.radians(tilt)), np.sin(np.radians(tilt))
        total += np.exp(-.5*(((c*u+s*v)/a)**2 + ((c*v-s*u)/b)**2))
    return np.minimum(1., total)


def geographic_field(obj, **fields):
    mesh = obj.data
    for name, values in fields.items():
        attr = mesh.attributes.new('EARTH_'+name, 'FLOAT', 'POINT')
        attr.data.foreach_set('value', np.ascontiguousarray(values.ravel(), dtype=np.float32))


def lat_lon(obj):
    points = np.empty(3*len(obj.data.vertices), dtype=np.float32)
    obj.data.vertices.foreach_get('co', points)
    x, y, z = points.reshape(-1, 3).T
    return np.degrees(np.arctan2(y, x)), np.degrees(np.arctan2(z, np.hypot(x, y)))


def surface(obj):
    """Keep the real shore. Suppress the spurious depth contours in the day map."""
    lon, lat = lat_lon(obj)
    geographic_field(obj, bloom=envelope(lon,lat,UPWELLING))
    t = Shader(obj.active_material)
    day = t.img('day_8k.jpg')
    water = t.img('water_8k.png')
    relief = t.img('topo_8k.png')
    channels = t.node('SeparateXYZ')
    t.put(channels, 0, day)
    # The supplied mask misses some submerged coastal pixels.
    # Restore its continuous reflection using the colour in the source.
    shelf = t.smooth(t.sub(channels.outputs[2],channels.outputs[0]), .017, .090)
    water = t.math('MAXIMUM',water,shelf)
    lagoon = t.smooth(channels.outputs[1], .061, .21)
    wind = t.field('Wind belts · 360 km', 17., 3.5)
    chop = t.field('Swell · 63 km', 101., 2.)
    sea = t.mix(lagoon, (*ALBEDO_OCEAN,1), (.018, .121, .137, 1))
    # Subtle meanders in the surface return, including plankton-rich
    # margins. No depth contours from the geographer's bathymetric tint.
    sea = t.scale(sea, t.remap(wind, .24, .74, .64, 1.36))
    drift = t.field('Eddies · 135 km', 47., 2.)
    pigment = t.plus(t.mul(t.attr('bloom'), t.remap(wind,.29,.74,.37,1.36)),
                     t.mul(.28,t.smooth(drift,.41,.72)))
    sea = t.v('ADD',sea,t.scale((.0036,.0185,.012),pigment))
    # The supplied elevation map gives relief on the coast and Andes.
    ground = t.v('MULTIPLY', day, (.52,.535,.61))
    normal = t.bump(relief, 9250., .55)
    diffuse = t.node('BsdfDiffuse')
    t.put(diffuse, 'Color', t.mix(water, ground, sea))
    t.put(diffuse, 'Normal', normal)
    # A rough dielectric lobe. Attenuate the solar path at grazing
    # incidence, before it starts its return trip through the atmosphere.
    roughness = t.plus(t.smooth(wind,.30,.72,.413,.51), t.remap(chop,.29,.76,-.022,.026))
    sea_n = t.bump(t.field('Capillary glitter', 319., 1.), 280., .3)
    fres = t.node('Fresnel')
    t.put(fres, 'IOR', 1.335)
    t.put(fres, 'Normal', sea_n)
    solar = t.dot(t.g['Normal'],S)
    path = t.math('DIVIDE', -.141, t.math('SQRT',t.plus(.0015,t.mul(solar,solar))))
    power = t.mul(t.math('EXPONENT',path), t.smooth(solar,.04,.37,.36,.362))
    # The dense marine layer masks the farthest glitter. Fade it with the
    # angle off the waves so the physical tangent never draws a bright line.
    sea_mu = t.dot(t.g['Normal'], t.g['Incoming'])
    power = t.mul(power,t.smooth(sea_mu,.002,.068,.018,1.))
    # The long axis of the glitter follows the swell. Quieter wind lanes
    # stay correlated across the breadth of the reflection.
    lanes = t.v('MULTIPLY',t.coords(),(.41,.62,2.63))
    swell = t.field('Wind lanes · 175 km',36.,2.,lanes)
    power = t.mul(power,t.remap(swell,.28,.71,.69,1.215))
    gloss = t.node('BsdfAnisotropic')
    # Slight spectral extinction on the long, low path to the sea.
    transmission = t.mix(t.smooth(solar,.06,.38), (1.,.805,.643,1.), (1.,1.,1.,1.))
    t.put(gloss, 'Color', t.scale(transmission,t.mul(t.mul(water,power),fres.outputs[0])))
    t.put(gloss, 'Roughness', roughness)
    t.put(gloss, 'Normal', sea_n)
    pole = t.node('VectorTransform')
    pole.vector_type = 'NORMAL'
    pole.convert_from, pole.convert_to = 'OBJECT','WORLD'
    t.put(pole,0,(0.,0.,1.))
    east = t.v('CROSS_PRODUCT',pole.outputs[0],t.g['Normal'])
    t.put(gloss,'Tangent',east)
    t.put(gloss,'Anisotropy',t.remap(wind,.25,.75,.26,.48))
    t.put(gloss,'Rotation', t.remap(drift,.21,.76,.10,.20))
    add = t.node('AddShader')
    t.put(add, 0, diffuse.outputs[0])
    t.put(add, 1, gloss.outputs[0])
    t.output(add)


def map_direction(t, direction):
    """World direction in the mirrored texture coordinates of the Atlas."""
    source = t.node('VectorTransform')
    source.vector_type = 'NORMAL'
    source.convert_from, source.convert_to = 'WORLD','OBJECT'
    t.put(source,0,direction)
    return t.v('MULTIPLY',source.outputs[0],(1.,-1.,1.))


def cloud_column(t, density, albedo):
    """See part of the shaded side as the slant path lengthens.
    Reproject the lower third onto the mapped tops along the viewing ray.
    """
    mu = t.dot(t.g['Incoming'],t.g['Normal'])
    slope = t.math('DIVIDE',5400./R,t.math('MAXIMUM',mu,.082))
    offset = t.scale(map_direction(t,t.g['Incoming']),slope)
    point = t.v('SUBTRACT',t.coords(),offset)
    lower = t.img('clouds_8k.jpg',point)
    bottom = t.smooth(lower,.30,.87)
    # Absorb the side light under taller towers. Only a small continuation
    # of the cloud's footprint appears beyond the thin edge of the sheet.
    extra = t.mul(t.mul(bottom,t.sub(1.,density)),.57)
    cover = t.plus(density,extra)
    ratio = t.math('DIVIDE',extra,t.plus(cover,.0001))
    side = (.081,.125,.185,1)
    return cover, t.mix(ratio,albedo,side)


def sunlight_through(t, density, centre):
    """Integrate sunlight across a column centred on the 7.3 km datum.
    Lateral blur grows as the Sun gets lower.
    """
    local_sun = map_direction(t,S)
    mu = t.dot(S,t.g['Normal'])
    # Sample the lower and upper parts of the column at ±3 km.
    slope = t.math('DIVIDE',3000./R,t.math('MAXIMUM',mu,.055))
    offset = t.scale(local_sun,slope)
    def sample(op):
        q = t.v(op,t.coords(),offset)
        cover = t.img('clouds_8k.jpg',q)
        return t.remap(cover,.038,.86)
    near, far = sample('ADD'), sample('SUBTRACT')
    flanks = t.mul(t.plus(near,far),.5)
    column = t.plus(t.mul(.42,t.remap(centre,.02,.86)),t.mul(.58,flanks))
    # Cirrus filters weakly through its full depth, broken fields have
    # partial definition, and cumulus retains a much more distinct core.
    feather = t.mul(.22,column)
    broken = t.mul(.30,t.smooth(t.plus(column,density),.23,1.17))
    core = t.mul(.425,t.smooth(density,.37,.97))
    # A light-facing shoulder has thinner cloud sunward of it. For
    # the more oblique twilight paths retain the existing dawn shader.
    edge = t.mul(t.sub(far,near),t.smooth(mu,.18,.48))
    return t.plus(feather,t.plus(broken,core)),edge


def cloud_light(t, density, height, column=None):
    """Optical coverage, blue valleys and a softer shadow for thin cloud."""
    low = column is None
    thick = t.smooth(density,.14,.97)
    bright = (.667,.72,.782,1) if low else (.279,.308,.356,1)
    valley = (.166,.219,.293,1) if low else (.111,.153,.219,1)
    alb = t.mix(thick,valley,bright)
    # Approximate forward scattering on cloud caps at sunrise.
    sun_mu = t.dot(t.g['Normal'], S)
    dawn = t.smooth(sun_mu, -.054,.21,.53 if low else .43,0.)
    # Warm rims on the opaque tops just catching the rising sun.
    rim = t.mul(thick,dawn)
    alb = t.v('MULTIPLY',alb,t.mix(rim,(1.,1.,1.,1),(1.65,1.23,.61,1)))
    n = t.v('NORMALIZE', t.v('ADD', t.g['Normal'], t.scale(S,dawn)))
    bump = 1260. if low else t.smooth(sun_mu,.13,.56,2320.,3030.)
    n = t.bump(height, bump, .57 if low else .61, n)
    if low:
        # Silver crests with a colder lee on the tilted cloud tops.
        relief = t.smooth(t.dot(n,S),.22,.55)
        alb = t.v('MULTIPLY',alb,t.mix(relief,(.45,.55,.73,1.),(1.21,1.18,1.11,1.)))
    alpha = density
    if not low:
        relief = t.sub(t.dot(n,S),sun_mu)
        light = t.remap(relief,-.17,.13,.52,1.23)
        alb = t.scale(alb,t.remap(t.mul(light,thick),0.,1.23,.84,1.12))
        shadow,edge = sunlight_through(t,density,column)
        alb = t.scale(alb,t.remap(edge,-.36,.36,.664,1.314))
        is_shadow = t.node('LightPath').outputs['Is Shadow Ray']
        cover, alb = cloud_column(t,density,alb)
        alpha = t.mix(is_shadow, cover, shadow)
    cloud = t.node('BsdfPrincipled')
    t.put(cloud, 'Alpha', alpha)
    t.put(cloud, 'Normal', n)
    t.put(cloud, 'Base Color', alb)
    t.put(cloud, 'Specular IOR Level', 0.)
    t.put(cloud, 'Roughness', 1.)
    t.output(cloud)


def advection(t, coords):
    """Carry cloud and its shadow together on a sheared zonal wind.

    Use the elapsed seconds about the separation epoch, including the
    ellipses at the cuts. At this range the in-shot wind is subpixel.
    The larger motion is the vehicle moving past the weather.
    """
    elapsed = t.node('Value').outputs[0]
    elapsed.node.label = 'Time from separation · s'

    @base.on_shot
    def key_wind(sid):
        # Reconstruction. The turn is elided. S4 and S5 are consecutive.
        epoch = dict(S1=(-1617.,base.CUTOFF), S2=(0.,base.SEPARATE),
                     S3=(115.,35), S4=(423.,base.CAPTURE+base.FRAMES['S4']),
                     S5=(423.,base.CAPTURE), S6=(3599.,base.EJECT))
        t0, f0 = epoch[sid]
        for frame in (0,217):
            elapsed.default_value = t0 + (frame-f0)/base.FPS
            elapsed.keyframe_insert('default_value',frame=frame)
        # Only touch this socket's curve, leaving the lighting pass alone.
        anim = t.mat.node_tree.animation_data
        for fc in anim.action.fcurves:
            if fc.data_path == elapsed.path_from_id('default_value'):
                for key in fc.keyframe_points:
                    key.interpolation = 'LINEAR'

    pole = (0.,0.,1.)
    lat = t.math('ABSOLUTE',t.dot(coords,pole))
    # Equatorial easterlies, westerlies at midlatitudes. Mirrored y makes
    # sampling in the +Z sense an eastward displacement on the map.
    rate = t.smooth(lat,.21,.65,-8./R,29./R)
    return t.v('NORMALIZE',t.v('ADD',coords,
                  t.scale(t.v('CROSS_PRODUCT',pole,coords),t.mul(elapsed,rate))))


def high_weather(obj):
    lon, lat = lat_lon(obj)
    geographic_field(obj, dry=envelope(lon,lat,DRY_AIR), cirrus=envelope(lon,lat,CIRRUS))
    t = Shader(obj.active_material)
    t.vector = advection(t,t.coords())
    # The map pixel is ~5 km at the equator. Resolve the photographed
    # fronts, then condense just inside their contours. Long sheared ice
    # over a shorter-scale convective texture, with gaps in thin cloud.
    weather = t.img('clouds_8k.jpg')
    # One scalar field shears the ice and the cloud banks. At orbital
    # range the smaller scales in this warp are already below a pixel.
    flow = t.field('Anvil shear · 78 km',81.,1.)
    warped = t.v('ADD',t.coords(),t.scale((.006,.003,.005),flow))
    stretch = t.v('MULTIPLY', warped, (.59,.77,2.72))
    wind = t.field('Ice filaments · 28 km', 230., 2., stretch)
    banks = t.field('Cumulus banks · 18 km', 349., 2.,warped,.62)
    cells = t.field('Cloud turrets · 5 km', 1260., 1.35)
    moisture = t.mul(weather,t.remap(t.attr('dry'),0.,1.,1.,.50))
    moisture = t.plus(moisture,t.mul(t.attr('cirrus'),t.smooth(wind,.34,.77,0.,.238)))
    # Break the margins of the cloud more than the densest cores.
    margins = t.mul(t.smooth(moisture,.015,.205),t.remap(moisture,.51,.96,1.,.44))
    detail = t.plus(t.remap(banks,.25,.75,-.236,.218),t.remap(cells,.24,.77,-.176,.155))
    detail = t.plus(detail,t.remap(wind,.27,.74,-.125,.111))
    h = t.plus(moisture,t.mul(detail,margins))
    density = t.remap(h,.049,.83,0.,.985)
    caps = t.plus(t.remap(wind,.31,.69,-.23,.26),t.remap(banks,.31,.71,-.23,.24))
    relief = t.plus(h,t.mul(caps,t.smooth(h,.46,.90)))
    cloud_light(t,density,relief,moisture)


def map_motion(root, layers):
    """Leave base's keyed centre & angles alone. The supplied local basis
    follows the changing zenith to keep the shot-midpoint lat/lon at nadir.
    Counter that small rotation on the maps. Thus they move through nadir at
    the orbital rate, retaining the given midpoint and sidereal rotation.
    """
    pivot = bpy.data.objects.new('EARTH_Inertial map axes',None)
    base.collection('EARTH').objects.link(pivot)
    pivot.parent = root
    basis = layers['Surface'].rotation_quaternion.copy()
    for ob in layers.values():
        ob.parent = pivot

    @base.on_shot
    def spin(sid):
        middle = (base.FRAMES[sid]+1)*.5
        ref = base.earth_pose(sid,middle)[1] @ basis
        pivot.animation_data_clear()
        for f in KEYS:
            dt = (f-middle)/base.FPS
            q = base.earth_pose(sid,f)[1]
            inertial = ref @ base.rz(SPIN_RATE*dt) @ basis.inverted()
            base.keypose(pivot,f,rot=q.inverted() @ inertial)
        base.linear(pivot)
    return pivot


def humidity(rng, x, y, east, north):
    """Wind-aligned interpolation of cell clusters on the regional mesh."""
    table = rng.uniform(-1.,1.,size=HUMIDITY_GRID)
    ix, iy = x/east, y/north
    i = np.floor(ix).astype(int)
    j = np.floor(iy).astype(int)
    u,v = ix-i,iy-j
    u,v = u*u*(3-2*u), v*v*(3-2*v)
    def at(dx,dy): return table[(j+dy)%table.shape[0], (i+dx)%table.shape[1]]
    return ((1.-u)*((1.-v)*at(0,0) + v*at(0,1)) +
            u*((1.-v)*at(1,0) + v*at(1,1)))


def cumulus_heads(t, wind, field):
    """Broken groups of rounded updrafts inside the thicker trade banks."""
    v = t.node('TexVoronoi')
    v.feature = 'SMOOTH_F1'
    v.label = 'Trade updrafts'
    warp = t.v('ADD',t.coords(),t.scale(wind.node.outputs['Color'],.00061))
    t.put(v,'Vector',warp)
    t.put(v,'Scale',1120.)
    t.put(v,'Detail',.43)
    t.put(v,'Smoothness',.29)
    # Only part of a moist street condenses into distinct domes. Retain
    # the larger flat anvil shoulders on the taller groups.
    top = t.smooth(v.outputs['Distance'],.20,.66,.091,-.048)
    top = t.mul(top,t.remap(t.attr('towers'),.33,.87,1.05,.49))
    return t.plus(field, t.mul(top,t.remap(t.attr('marine'),.16,.93,.14,1.)))


def turret_groups(k, parent):
    """Lobes of rising humid air above the Pacific deck at daybreak.

    Follow the folds of the trade winds. Soft open skirts keep the higher
    groups from tracing a hard contour against the sea, and let the almost
    horizontal beam cross the thin crests. In the camera they subtend
    roughly 2–25 pixels at 4K.
    """
    rng = np.random.default_rng(WIND_SEED+8)
    # east, north, length (km), shear angle, families
    fronts = ((-155.87,8.95,82.,-22.,5), (-156.54,8.42,51.,-16.,4),
              (-158.12,7.86,84.,14.,8), (-158.78,7.23,58.,-36.,5),
              (-157.11,6.36,90.,-17.,6), (-157.85,5.72,102.,19.,4),
              (-157.19,9.06,34.,-7.,5), (-157.04,7.42,35.,-12.,4))
    groups = []
    for lon,lat,length,bearing,count in fronts:
        theta = np.radians(bearing)
        for _ in range(count):
            u = rng.uniform(-.5,.5)*length
            v = 7.6*np.sin(u*.15) + rng.normal(0.,5.4)
            x = lon+(np.cos(theta)*u-np.sin(theta)*v)/110.
            y = lat+(np.sin(theta)*u+np.cos(theta)*v)/111.
            force = rng.uniform(.62,1.51)
            # Parent updraft and a fringe of smaller turrets, some on top
            # of the first and others sheared away into its wake.
            core = 2140. + force*rng.uniform(600.,1470.)
            for j in range(9):
                offset = 1.1 if j in (1,2,3) else 4.
                dx,dy = rng.normal(0.,(offset*1.9,offset*.68)) if j else (0.,0.)
                size = force*(rng.uniform(.24,1.44) if j else rng.uniform(1.7,3.35))
                radius = 1000.*size
                axis = theta+rng.normal(0.,.38)
                cx = x+(np.cos(theta)*dx-np.sin(theta)*dy)/110.
                cy = y+(np.sin(theta)*dx+np.cos(theta)*dy)/111.
                top = core + rng.uniform(-280.,510.) - min(760.,np.hypot(dx,dy)*95.)
                groups.append((cx,cy,radius,radius*rng.uniform(.49,.95),axis,top))
    # Open, bent windward caps in local geographic coordinates. Four rings
    # surround each apex. The last ring is completely dissolved into air.
    cx,cy,rx,ry,axis,peak = np.array(groups).T[:,:,None]
    n = 10
    a = np.tile(np.arange(n)*(2.*np.pi/n),4)[None,:] + rng.uniform(0.,.5,cx.shape)
    a += rng.uniform(-.16,.16,a.shape)
    r = np.repeat((.28,.64,.94,1.14),n)[None,:]*rng.uniform(.82,1.24,a.shape)
    u,w = r*np.cos(a),r*np.sin(a)
    fall = np.repeat((.07,.21,.56,1.),n)[None,:]
    z = peak - (peak-1720.)*fall*rng.uniform(.80,1.16,a.shape)
    dx = rx*(u-.34*fall)
    dy = ry*w
    x = cx+(np.cos(axis)*dx-np.sin(axis)*dy)/110000.
    y = cy+(np.sin(axis)*dx+np.cos(axis)*dy)/111000.
    x = np.radians(np.concatenate((cx,x),axis=1))
    y = np.radians(np.concatenate((cy,y),axis=1))
    h = np.concatenate((peak,z),axis=1)
    points = np.stack([np.cos(x)*np.cos(y),np.sin(x)*np.cos(y),np.sin(y)],axis=-1)
    points *= (R+h)[:,:,None]
    weights = np.tile(np.r_[1.,np.repeat([.98,.81,.39,0.],n)],(cx.size,1))
    weights *= rng.uniform(.71,1.18,cx.shape)
    faces = []
    for idx in range(cx.size):
        centre = idx*(1+4*n)
        for j in range(n):
            a = centre+1+j
            b = centre+1+(j+1)%n
            faces.append((centre,a,b))
            for ring in range(3):
                faces.append((a,a+n,b+n,b))
                a,b = a+n,b+n
    m = bpy.data.materials.new('EARTH_Sunlit cloud crests')
    ob = k.mesh('Tower crowns', points.reshape(-1,3).tolist(),faces,m,parent,smooth=True)
    geographic_field(ob,crest=weights,alt=h)
    t = Shader(m)
    noise = t.field('Entrainment · 960 m',6570.,3.2)
    density = t.plus(t.attr('crest'),t.remap(noise,.26,.72,-.61,.53))
    coverage = t.smooth(density,.35,1.13,0.,.815)
    n = t.bump(noise,475.,.72)
    altitude = t.smooth(t.attr('alt'),1940.,4120.)
    color = t.mix(altitude,(.315,.326,.41,1.),(.759,.719,.63,1.))
    beam = t.node('BsdfDiffuse')
    t.put(beam, 'Color', color)
    t.put(beam, 'Normal', n)
    lit = t.node('BsdfTranslucent')
    t.put(lit, 'Color', t.scale(color,.48))
    t.put(lit, 'Normal', n)
    add = t.node('AddShader')
    t.put(add,0,beam.outputs[0])
    t.put(add,1,lit.outputs[0])
    clear = t.node('BsdfTransparent')
    mix = t.node('MixShader')
    t.put(mix,0,coverage)
    t.put(mix,1,clear.outputs[0])
    t.put(mix,2,add.outputs[0])
    t.output(mix)
    ob.visible_shadow = False
    ob.hide_render = True
    return ob


def trades(root, surface_obj):
    """A real curved deck below the higher map over the injection track."""
    nx, ny = DECK_CELLS
    rng = np.random.default_rng(WIND_SEED)
    # Concentrate the fixed mesh budget at the azimuth sampled by the
    # moving 32 mm camera. Wind rows turn with the trade inversion.
    lon = np.interp(np.linspace(0,1,nx+1),[0.,.065,.29,.79,.932,1.],
                    [-164.,-159.8,-158.02,-155.26,-153.36,-141.])
    lat = np.interp(np.linspace(0,1,ny+1),[0.,.08,.254,.495,.86,.935,1.],
                    [-3.,4.8,6.3,7.68,9.20,10.5,18.])
    lon,lat = np.meshgrid(lon,lat)
    shift = .31*np.tanh((lon+157.76)*.74)
    lat += shift*np.exp(-.89*(lat-8.2)**2)
    lon += rng.uniform(-.0018,.0018,lon.shape)
    lat += rng.uniform(-.0018,.0018,lat.shape)
    x,y = (lon+157)*110.,(lat-9)*111.
    flow = humidity(rng,x,y,57.,32.)
    v = lat + .21*flow + .092*np.sin(lon*3.67+lat) + .052*np.sin(lon*7.2-lat*4.8)
    belt = envelope(lon,v,TRADE_WINDS)
    opening = envelope(lon,v,BREAKS)
    margin = np.minimum.reduce([lon+164.,-141.-lon,lat+3.,18.-lat])
    taper = np.clip(margin/2.2,0.,1.)
    a,b = np.radians(lon),np.radians(lat)
    # Tiers of moisture feed the same relief and optical depth.
    banks = humidity(rng,x+flow*11,y+.23*x,34.,18.)
    lumps = humidity(rng,x-.32*y,y+flow*6,9.,8.)
    towers = np.clip(.49 + .27*flow + .37*banks + .36*lumps,0.,1.)
    turrets = humidity(rng,x+lumps,y+banks,3.7,3.)
    crests = np.clip(.54 + .53*turrets,0.,1.)**.72
    towering = belt*crests
    # At dawn the highest tops are still clear of the solid Earth's
    # shadow. Height is coupled to humidity, not uncorrelated facets.
    heads = np.clip((towers-.40)*1.9,0.,1.)**2
    height = 1160. + 372.*belt + 930.*towers + 632.*towering
    height += 1580.*heads*belt + rng.normal(0.,14.,a.shape)
    points = np.stack([np.cos(a)*np.cos(b), np.sin(a)*np.cos(b),np.sin(b)],axis=-1)
    points *= (R+height)[:,:,None]
    j = np.arange((nx+1)*(ny+1)).reshape(ny+1,nx+1)[:-1,:-1].ravel()
    faces = np.column_stack([j,j+1,j+nx+2,j+nx+1])
    k = shared._Kit('EARTH_Pacific')
    k.collection = base.collection('EARTH')
    m = bpy.data.materials.new('EARTH_Trade cumulus')
    ob = k.mesh('Low cloud',points.reshape(-1,3).tolist(),faces.tolist(),m,root,smooth=True)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = surface_obj.rotation_quaternion.copy()
    geographic_field(ob, marine=belt, openings=opening, fade=taper, towers=towers, crests=crests)
    t = Shader(m)
    wind = t.v('MULTIPLY',t.coords(),(.53,.42,1.12))
    banks = t.field('Moisture · broken wind rows',132.,3.6,wind)
    cells = t.field('Scallops',920.,3.2)
    tops = t.field('Windblown tops',3640.,3.3)
    mask = t.plus(t.mul(t.attr('marine'),.259),t.remap(banks,.28,.75,-.118,.086))
    mask = t.plus(mask,t.remap(t.attr('towers'),.12,.92,-.086,.159))
    mask = t.plus(mask, t.remap(t.attr('crests'),0.,1.,-.083,.046))
    mask = t.sub(mask, t.mul(t.attr('openings'),.34))
    h = t.plus(t.plus(t.mul(cells,.61),t.mul(tops,.39)),mask)
    h = cumulus_heads(t,cells,h)
    alpha = t.mul(t.smooth(h,.547,.765,0.,.955),t.attr('fade'))
    cloud_light(t,alpha,h)
    # Grazing shadow rays can cross many folds in a bank. Reserve the
    # transparent bounce budget for the exhaust and the high deck.
    ob.visible_shadow = False
    ob.hide_render = True
    crowns = turret_groups(k, ob)
    @base.on_shot
    def select_deck(sid):
        ob.hide_render = crowns.hide_render = sid != 'S1'
        if sid == 'S1':
            # Westward trades at 9 m/s. Parent the resolved crowns to
            # this deck so they cross the light with the same cells.
            for f in (0,217):
                angle = np.degrees(-9.*(f-base.CUTOFF)/(base.FPS*R))
                base.keypose(ob,f,rot=surface_obj.rotation_quaternion @ base.rz(angle))
            base.linear(ob)


def ozone_layer(km):
    return np.exp(-.5*((km-24.)/8.5)**2)/(8.5*np.sqrt(2.*np.pi))


def sun_column(height, r, mu, scale):
    """Slant column in km of sea level air, Chapman approximation."""
    peak = .5*np.pi*r*scale
    x = 2*scale*np.exp(-height/scale)/(np.abs(mu) + np.sqrt(mu*mu + 8*scale/(np.pi*r)))
    # If the Sun is slightly below horizontal it can still reach the
    # upper atmosphere. Integrate both sides of the tangent.
    ht = r*np.sqrt(np.maximum(0.,1.-mu*mu)) - R*.001
    return np.where(mu < 0, 2*np.sqrt(peak)*np.exp(-np.maximum(-1.,ht)/scale)-x, x)


def scatter_lut():
    nd,nl,ne,steps = RAY_LUT
    radius = R*.001
    # Sample quadratically in impact height over the disc and linearly outside.
    h = np.concatenate((-radius*np.linspace(1.,0.,nd,endpoint=False)**2,
                        np.linspace(0.,60.,nl)))[None,:]
    sun = np.linspace(-.24,1.,ne)[:,None]
    b = radius+h
    start = np.sqrt(np.maximum(0.,(radius+60.)**2-b*b))
    end = np.sqrt(np.maximum(0.,radius*radius-b*b))
    ref = np.sqrt(np.maximum(0.,(radius+TROP)**2-b*b))
    solar_at_ref = sun*(radius + np.maximum(h,TROP))
    # Keep a continuous far-side contribution at the horizon. At sea
    # level it is occluded and the tangent is already optically thick.
    v = np.clip(h/4.,0.,1.)
    end = end - start*v*v*(3.-2.*v)
    ds = (start-end)/steps
    ray, aerosol = np.array(SIGMA_R),np.array(SIGMA_M)
    solar = base.SUN_ENERGY*np.array(SUN_LEVEL)
    absorb = np.array(OZONE)
    # Integrate the two possible slopes of the solar angle along the
    # sightline separately. Angular phase is evaluated exactly per ray.
    outputs = []
    for direction in (-.79,.935):
        ray_color = np.zeros((ne,nd+nl,3),np.float64)
        mie_color = np.zeros_like(ray_color)
        optical = np.zeros((1,nd+nl,3),np.float64)
        for i in range(steps):
            s = start - ds*(i+.5)
            r = np.hypot(b,s)
            alt = r - radius
            mu = (solar_at_ref + (ref-s)*direction)/r
            sky = np.clip(.5+(mu+np.sqrt(2*alt/radius))/.016,0.,1.)
            # Molecular and aerosol mass on the path from the eye.
            dr = (np.exp(-alt/H_R)*ds)[:,:,None]*ray
            dm = (np.exp(-alt/H_M)*ds)[:,:,None]*aerosol
            step_depth = dr + dm*1.11 + (ds*ozone_layer(alt))[:,:,None]*absorb
            # Incident sunlight on the path from free space.
            rs = sun_column(alt,r,mu,H_R)
            ms = sun_column(alt,r,mu,H_M)
            # Secant to the broad middle stratosphere. The slant path
            # is capped by the finite thickness of the layer.
            sec = 1./np.sqrt(mu*mu + np.maximum(0.,2*(24.-alt)/radius) + .0029)
            ozone_path = sec/(1.+np.exp((alt-24.)/5.2))
            direct = np.exp(-rs[:,:,None]*ray-ms[:,:,None]*aerosol*1.11-ozone_path[:,:,None]*absorb)
            direct *= sky[:,:,None]
            visible = np.exp(-optical - .5*step_depth)
            # Weak blue secondary scattering in the lower air.
            fill = np.clip((mu+.16)/.22,0.,1.)*np.exp(-alt/15.)
            diffuse = fill[:,:,None]*np.array([.052,.127,.246])
            ray_color += visible*(direct + diffuse)*dr
            mie_color += visible*direct*dm
            optical += step_depth
        outputs += [ray_color*solar, mie_color*solar]
    return outputs


def optical_table():
    """Four tiles in a single packed numeric table in scene-linear units."""
    rgb = np.concatenate(scatter_lut(), axis=0)
    ny, nx, _ = rgb.shape
    im = bpy.data.images.new('EARTH_Scattering coefficients', width=nx, height=ny,
                             alpha=False, float_buffer=True, is_data=True)
    rgba = np.ones((ny,nx,4), np.float32)
    rgba[:,:,:3] = rgb
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im


def atmosphere(obj):
    """Rayleigh and maritime aerosol scattering. The shell is purely optical."""
    lon,lat = lat_lon(obj)
    geographic_field(obj, aerosols=envelope(lon,lat,AIR_MASSES),
                     littoral=envelope(lon,lat,COASTAL_HAZE))
    t = Shader(obj.active_material)
    incoming = t.g['Incoming']
    c = t.node('ObjectInfo').outputs['Location']
    p = t.scale(t.v('SUBTRACT',t.g['Position'],c),.001)
    impact = t.v('LENGTH',t.v('CROSS_PRODUCT',p,incoming))
    h = t.sub(impact,R*.001)
    h.node.label = 'Impact height · km'
    above = t.math('MAXIMUM',0.,h)
    below = t.math('MAXIMUM',0.,t.mul(h,-1.))
    # Locate the reference point *on the ray*. The Sun can set over the
    # ocean while it still lights up the air 8 km above it.
    proj = t.dot(p,incoming)
    reach = t.math('MAXIMUM',0.,t.sub(TROP,h))
    tangent = t.math('SQRT',t.mul(t.plus(R*.001+TROP,impact),reach))
    normal = t.v('NORMALIZE',t.v('ADD',p,t.scale(incoming,t.sub(tangent,proj))))
    solar = t.dot(normal,S)
    phase = t.mul(t.dot(incoming,S),-1.)
    humid = t.plus(t.mul(t.attr('aerosols'),.186),t.mul(t.attr('littoral'),.174))
    haze = t.field('Humidity · 490 km',13.,3.4)
    broad = t.plus(t.remap(haze,.26,.76,.899,1.062),humid)
    # Sample the precomputed sightline integrals, with separate angular
    # phase functions for the two species.
    nd,nl,ne,_ = RAY_LUT
    disc_x = t.mul(-nd,t.math('SQRT',t.mul(below,1000./R)))
    limb_x = t.mul(above,(nl-1)/60.)
    u = t.mul(1./(nd+nl), t.plus(nd+.5,t.plus(disc_x,limb_x)))
    v = t.remap(solar,-.24,1.,.5/(4*ne),(ne-.5)/(4*ne))
    im = optical_table()
    def table(tile):
        uv = t.node('CombineXYZ')
        t.put(uv,0,u)
        t.put(uv,1,t.plus(v,.25*tile))
        tex = t.node('TexImage')
        tex.image = im
        tex.extension = 'EXTEND'
        tex.label = ['Rayleigh back','Aerosol back','Rayleigh forward','Aerosol forward'][tile]
        t.put(tex,0,uv.outputs[0])
        return tex.outputs[0]
    slope = t.remap(phase,-.79,.935)
    ray = t.mix(slope,table(0),table(2))
    aerosol = t.mix(slope,table(1),table(3))
    rp = t.mul(.05968, t.plus(1.,t.mul(phase,phase)))
    g = AEROSOL_G
    mp = t.mul((1.-g*g)/(4*np.pi), t.math('POWER',t.sub(1.+g*g,t.mul(2*g,phase)),-1.5))
    ray = t.scale(ray,rp)
    inversion = t.field('Boundary layer · 75 km',85.,2.)
    spray = t.remap(inversion,.28,.74,.82,1.16)
    aerosol = t.scale(aerosol,t.mul(mp,t.mul(t.mul(broad,spray),.54)))
    tint = t.v('ADD',ray,aerosol)
    tint = t.v('MULTIPLY',tint,(.583,.575,.623))
    altitude = t.smooth(below,45.,1820.)
    tint = t.scale(tint,t.sub(1.,t.mul(altitude,.35)))
    # The last air over the bright disc is milky, then the transition
    # through ozone is bluer. Daylight changes the shoulder well inside
    # the tangent. Preserve the dark adapted dawn at cutoff.
    day = t.smooth(solar,.065,.55)
    shoulder = t.mul(t.smooth(below,0.,669.,1.,0.),t.smooth(above,4.,23.,1.,0.))
    # Optically thick haze has the widest pale shoulder on the
    # illuminated arc. Let the low Sun side fall away into deeper blue.
    sunlit_arc = t.mul(shoulder,day)
    back = t.smooth(phase,-.91,-.56,1.,0.)
    # Aerial perspective, with the longest blue path at the tangent.
    clear = t.mul(back,t.smooth(below,0.,870.))
    tint = t.v('MULTIPLY',tint,t.mix(clear,(1.,1.,1.,1.),(1.14,.862,.83,1.)))
    twilight = t.smooth(solar,.065,.755,.49,1.)
    tint = t.scale(tint,t.sub(1.,t.mul(back,t.sub(1.,twilight))))
    tint = t.v('MULTIPLY',tint,t.mix(sunlit_arc,(1.,1.,1.,1.),(1.34,1.325,1.13,1.)))
    thin = t.smooth(above,15.,43.,1.,.61)
    tint = t.scale(tint,thin)
    strength = t.mul(t.sub(1.,t.g['Backfacing']),t.smooth(above,25.,56.,1.,0.))
    # Lower air below a high cloud is in shade. Sample the crossing of the
    # Sun ray from the 2 km parcel with the top of the weather, in map
    # coordinates. This complements the physical shadow on the sea and
    # fades out at the tangent where the near air dominates.
    sunward = t.math('DIVIDE',8400./R,t.math('MAXIMUM',solar,.14))
    cosine = t.dot(normal,incoming)
    inward = t.math('DIVIDE',6000./R,t.math('MAXIMUM',cosine,.14))
    projected = t.v('SUBTRACT',t.scale(S,sunward),t.scale(incoming,inward))
    cut = map_direction(t,t.v('ADD',normal,projected))
    cloud = t.img('clouds_8k.jpg',advection(t,cut))
    shadow = t.mul(t.smooth(cloud,.086,.65),t.mul(day,t.smooth(cosine,.14,.49)))
    tint = t.scale(tint,t.sub(1.,t.mul(.43,shadow)))
    # A broken upper deck backscatters through the last kilometres of
    # air at the tangent. Limit its influence to the lower atmosphere.
    bow = t.mul(sunlit_arc,t.smooth(cosine,.03,.285,1.,0.))
    broken = t.mul(t.remap(inversion,.31,.69,.7,1.35),t.smooth(cloud,.07,.75))
    tint = t.scale(tint,t.plus(1.,t.mul(bow,t.remap(broken,0.,1.32,-.042,.22))))
    # The returning light from land, water and cloud is extinguished once
    # by the effective clear-air column above a mixed 0–7 km field.
    mu2 = t.mul(t.mul(below,1000./R), t.plus(1.,t.mul(impact,1000./R)))
    path = t.math('INVERSE_SQRT',t.plus(.00069,mu2))
    depth = t.mul(t.mul(path,broad),t.mul(.092,t.math('EXPONENT',t.mul(above,-1/14.))))
    # Blue is scattered out on the path to the eye faster than red.
    # On a long slant this leaves a warm silver thread on the dawn cloud.
    transmission = t.node('CombineXYZ')
    for i,relative in enumerate((.741,.955,1.45)):
        loss = t.sub(1.,t.math('EXPONENT',t.mul(depth,-relative)))
        t.put(transmission,i,t.sub(1.,t.mul(strength,loss)))
    emission = t.node('Emission')
    t.put(emission,'Color',t.scale(tint,t.mul(broad,strength)))
    t.put(emission,'Strength',AIR_STRENGTH)
    trans = t.node('BsdfTransparent')
    t.put(trans,'Color',transmission.outputs[0])
    add = t.node('AddShader')
    t.put(add,0,emission.outputs[0])
    t.put(add,1,trans.outputs[0])
    t.output(add)
    obj.active_material.cycles.emission_sampling = 'NONE'


def build():
    globe = base.part('Earth')
    layers = {name: bpy.data.objects['EARTH_Atlas.' + name] for name in GLOBE_LAYERS}
    for im in bpy.data.images:
        if im.name.startswith('EARTH_Atlas.earth_') and not im.packed_file:
            im.pack()
    surface(layers['Surface'])
    high_weather(layers['Weather'])
    earth_fixed = map_motion(globe,layers)
    trades(earth_fixed,layers['Surface'])
    atmosphere(layers['Air'])
