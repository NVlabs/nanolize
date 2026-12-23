"""The little Earth beyond the right pane. All times here are scene G frames.

The three spherical layers, maps, centre and projected north are the same ones
used for Earth in the rest of the film. No lamps, stars or image-space effects.
"""

import bpy
import numpy as np

import base
import shared


SEGMENTS = 224  # three shells of 224 x 112 faces each
AIR_STRENGTH = 2.5
# Hold blue in the ocean openings even under the high Pacific cloud. In
# long, grazing paths the pale multiple-scattering component takes over.
AIR_BLUE = (.089, .171, .402, 1.)
LIMB_BLUE = (.137, .483, .92, 1.)
SLANT_DENSITY = (.083, .39)
TWILIGHT_BLUE = (.192, .265, .397, 1.)
# Light incidence at the shell, as cosines, bracketing the geometric horizon.
AIR_DAYLIGHT = (-.127, .231)
AIR_SUNSET = (-.113, .115)
TWILIGHT = (-.061, .084)
# At lunar range even a central pixel integrates about 90 km of weather.
CLOUD_WIDTH = 1280
CELL_RADIUS = 3  # one output pixel spans about three map texels
WISP_RADIUS = 6
BANK_RADIUS = 10  # texels, about 310 km either side at the equator
CLOUD_COVER = .705
WISP_CONTRAST = .85
BANK_CONTRAST = 1.16
CLOUD_RANGE = (.021, .61)
CLOUD_THIN = (.27, .375, .508, 1.)
CLOUD_WHITE = (.996, .999, 1., 1.)
CELL_CONTRAST = .04
CLOUD_BUMP = .36
SEA_STATE_SCALE = 11.
WATER_ROUGHNESS = (.219, .337)
DEEP_WATER = (.004, .009, .034, 1.)
BROKEN_WATER = (.032, .080, .143, 1.)
LAND_GAMMA = .751

# Reconstructed weather, in degrees north and east. Each system turns the
# cloud field around its own local vertical. The last two numbers give
# angular radius in degrees and inverse rotation at the centre in radians.
SYSTEMS = (
    (-44., -99., 8.5, 2.43),    # curl west of the Andes
    (38., -63., 10.5, -1.12),   # North Atlantic front
    (-35., -54., 9., 1.92),     # broken cloud off southern Brazil
    (-30., -91., 11., -.79),    # southeast Pacific high
)


def _globe():
    """Centre Brazil at the end of the roll. Keep the shared projected north."""
    g = base.EARTH_BEAT
    return shared.earth(
        'HOME_Orb',
        direction=base.earth_enu(g),
        distance_m=base.EARTH_RANGE,
        # The air shader uses world normals, while the position is in ENU.
        sun_dir=base.sun_dir(g),
        air_strength=AIR_STRENGTH,
        segments=SEGMENTS,
    )


def _sun_direction(tree):
    """Follow the moving LM Sun with both existing Rayleigh phase terms."""
    nodes = tree.nodes
    dots = [n for n in nodes if n.type == 'VECT_MATH' and n.operation == 'DOT_PRODUCT']
    incidence = next(n for n in dots if n.inputs[0].links[0].from_socket.name == 'Normal')

    # The exterior changes basis in the turn. Key the lamp direction in LM
    # space on the same samples, so even the first sliver shares its terminator.
    direction = nodes.new('ShaderNodeVectorMath')
    direction.name = 'HOME_Solar direction'
    direction.operation = 'NORMALIZE'
    direction.location = (-3300, -420)
    vector = direction.inputs[0]
    for g in base.SKY_KEYS:
        vector.default_value = base.sun_dir(g)
        vector.keyframe_insert('default_value', frame=g)
    base._linear(tree)
    for n in dots:
        tree.links.new(direction.outputs['Vector'], n.inputs[1])
    return incidence.outputs['Value']


def _limb(tree, tint):
    """Paler along long paths through the lower atmosphere.

    Use the shared ray's density, leaving the 8.4 km exponential falloff
    outside the disc and its deep blue upper layer alone.
    """
    density = next(n for n in tree.nodes if n.type == 'MATH' and n.operation == 'MINIMUM')
    reach = tree.nodes.new('ShaderNodeMapRange')
    reach.name = 'HOME_Air path length'
    reach.location = (-1900, -1250)
    reach.inputs['From Min'].default_value, reach.inputs['From Max'].default_value = SLANT_DENSITY
    sky = tree.nodes.new('ShaderNodeMixRGB')
    sky.name = 'HOME_Oblique air colour'
    sky.location = (-1650, -1250)
    sky.inputs[1].default_value = AIR_BLUE
    sky.inputs[2].default_value = LIMB_BLUE
    tree.links.new(density.outputs[0], reach.inputs['Value'])
    tree.links.new(reach.outputs[0], sky.inputs[0])
    tree.links.new(sky.outputs[0], tint.inputs[1])


def _air_over_cloud(tree, image, incidence, emission):
    """Paler scattered light over the bright cloud tops, strongest at dusk.

    Sample the same weather at the altitude of the shared air layer. This
    modulates the existing solar scattering term. Its path length, falloff
    above the limb and total extinction on the night side remain intact.
    """
    add = tree.nodes.new
    link = tree.links.new
    coord = add('ShaderNodeTexCoord')
    coord.name = 'HOME_Local column'
    coord.location = (-2400, -1650)
    uv = add('ShaderNodeVectorMath')
    uv.name = 'HOME_Cloud longitude'
    uv.location = (-2190, -1650)
    uv.operation = 'MULTIPLY'
    uv.inputs[1].default_value = (1., -1., 1.)
    link(coord.outputs['Object'], uv.inputs[0])
    tex = add('ShaderNodeTexEnvironment')
    tex.name = 'HOME_Cloud below air'
    tex.location = (-1980, -1650)
    tex.image = image
    link(uv.outputs[0], tex.inputs[0])

    depth = add('ShaderNodeMapRange')
    depth.name = 'HOME_Backscatter'
    depth.location = (-1640, -1650)
    link(tex.outputs['Color'], depth.inputs['Value'])
    depth.inputs['From Min'].default_value = .081
    depth.inputs['From Max'].default_value = .69
    depth.inputs['To Min'].default_value = .033
    depth.inputs['To Max'].default_value = .88
    sun = add('ShaderNodeMapRange')
    sun.name = 'HOME_Low Sun'
    sun.location = (-1640, -2010)
    link(incidence, sun.inputs['Value'])
    sun.inputs['From Min'].default_value = -.06
    sun.inputs['From Max'].default_value = .49
    sun.inputs['To Min'].default_value = .8
    sun.inputs['To Max'].default_value = .37
    weight = add('ShaderNodeMath')
    weight.name = 'HOME_High cloud influence'
    weight.location = (-1370, -1650)
    weight.operation = 'MULTIPLY'
    link(depth.outputs[0], weight.inputs[0])
    link(sun.outputs[0], weight.inputs[1])
    tint = add('ShaderNodeMixRGB')
    tint.name = 'HOME_Pale air over cloud'
    tint.location = (-535, -660)
    tint.inputs[2].default_value = (.738, .825, .94, 1.)
    link(weight.outputs[0], tint.inputs[0])
    link(emission.inputs['Color'].links[0].from_socket, tint.inputs[1])
    link(tint.outputs[0], emission.inputs['Color'])
    return depth.outputs[0]


def _atmosphere(tree, image):
    nodes = tree.nodes
    link = tree.links.new
    incidence = _sun_direction(tree)
    emission = next(n for n in nodes if n.type == 'EMISSION')
    twilight = emission.inputs['Color'].links[0].from_node
    twilight.inputs[1].default_value = TWILIGHT_BLUE
    _limb(tree, twilight.inputs[2].links[0].from_node)

    # Dim the air on the long sunward path at dusk. Let the last directly
    # illuminated cloud tops show through before the air goes fully dark.
    hue = twilight.inputs[0].links[0].from_node
    day = next(l.to_node for l in incidence.links
               if l.to_node.type == 'MAP_RANGE' and l.to_node != hue)
    day.interpolation_type = 'SMOOTHSTEP'
    day.inputs['From Min'].default_value = AIR_DAYLIGHT[0]
    hue.inputs['From Min'].default_value, hue.inputs['From Max'].default_value = AIR_SUNSET

    # Extinguish the unlit surface under the twilight band. Otherwise denoising
    # uses invisible land and cloud albedos to texture the dim pane reflection.
    # The shared air scattering itself carries on across the darkening edge.
    fade = nodes.new('ShaderNodeMapRange')
    fade.name = 'HOME_Twilight'
    fade.location = (-940, -800)
    fade.interpolation_type = 'SMOOTHSTEP'
    fade.inputs['From Min'].default_value, fade.inputs['From Max'].default_value = TWILIGHT
    link(incidence, fade.inputs['Value'])
    transmission = next(n for n in nodes if n.type == 'BSDF_TRANSPARENT').inputs['Color']
    mul = nodes.new('ShaderNodeMath')
    mul.name = 'HOME_Surface transmission'
    mul.location = (-265, -400)
    mul.operation = 'MULTIPLY'
    link(transmission.links[0].from_socket, mul.inputs[0])
    link(fade.outputs[0], mul.inputs[1])
    link(mul.outputs[0], transmission)
    cloud = _air_over_cloud(tree, image, incidence, emission)

    # Cloud tops retain more light than the sea where the sun grazes
    # the horizon. Keep the same limit for the last trace of blue.
    last_light = nodes.new('ShaderNodeMath')
    last_light.name = 'HOME_Last light on high cloud'
    last_light.location = (-2410, -830)
    last_light.operation = 'MULTIPLY_ADD'
    link(cloud, last_light.inputs[0])
    last_light.inputs[1].default_value = -.102
    last_light.inputs[2].default_value = AIR_DAYLIGHT[1]
    link(last_light.outputs[0], day.inputs['From Max'])


def _average(field, radius, sigma):
    """Separable Gaussian average of a global field. Only longitude wraps."""
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    weights = np.exp(-.5 * (x / sigma) ** 2)
    weights /= weights.sum()
    for axis, mode in ((0, 'symmetric'), (1, 'wrap')):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (radius, radius)
        field = np.apply_along_axis(np.convolve, axis, np.pad(field, pad, mode), weights, 'valid')
    return field


def _fronts(field):
    """Advect the supplied weather on a sphere, once during assembly.

    Trace each texel back through the pressure systems. A rotation about
    the radial vector at each centre keeps its circulation round, including
    the high latitudes. Bilinear lookup wraps at the date line.
    """
    h, w = field.shape
    lat = np.pi * ((np.arange(h, dtype=np.float32) + .5) / h - .5)[:, None]
    lon = 2 * np.pi * ((np.arange(w, dtype=np.float32) + .5) / w - .5)[None, :]
    x = np.cos(lat) * np.cos(lon)
    y = np.cos(lat) * np.sin(lon)
    z = np.sin(lat)
    for north, east, radius, turn in SYSTEMS:
        a, b, sigma = np.deg2rad((north, east, radius)).astype(np.float32)
        u, v, k = np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a)
        dot = u*x + v*y + k*z
        angle = turn * np.exp((dot - 1.) / (sigma*sigma))
        co, si = np.cos(angle), np.sin(angle)
        q = dot * (1. - co)
        x, y, z = (x*co + (v*z - k*y)*si + u*q,
                   y*co + (k*x - u*z)*si + v*q,
                   z*co + (u*y - v*x)*si + k*q)

    i = (np.arctan2(y, x) / (2*np.pi) + .5) * w - .5
    j = np.clip((np.arcsin(np.clip(z, -1., 1.)) / np.pi + .5) * h - .5, 0, h-1.001)
    p, t = np.floor(i).astype(np.int32), np.floor(j).astype(np.int32)
    di, dj = i - p.astype(np.float32), j - t.astype(np.float32)
    p0, p1 = p % w, (p+1) % w
    swirled = ((1.-dj) * ((1.-di)*field[t, p0] + di*field[t, p1])
               + dj * ((1.-di)*field[t+1, p0] + di*field[t+1, p1]))
    # Leave some of the underlying sheet in place beneath the high fronts.
    return .77 * swirled + .23 * field


def _cloud_banks(field):
    """Separate short streamers from the larger banks at lunar distance."""
    h, w = field.shape
    # Advect the weather west with more shear south of the equator.
    # Sample between columns so the filaments stay continuous.
    lat = np.linspace(-90, 90, h, dtype=np.float32)[:, None]
    lon = np.linspace(-180, 180, w, dtype=np.float32)[None, :]
    shift = (15.5 - 5.5 * np.tanh((lat + 4.) / 17.)) * (w / 360.)
    col = np.arange(w)[None, :] + np.floor(shift).astype(np.int32)
    frac = shift % 1.
    row = np.arange(h)[:, None]
    field = _fronts((1. - frac) * field[row, col % w] + frac * field[row, (col + 1) % w])
    field = _average(field, CELL_RADIUS, .53)
    mid = _average(field, WISP_RADIUS, 2.95)
    broad = _average(field, BANK_RADIUS, BANK_RADIUS * .5)
    local = _average(broad, 26, 13.)
    # Emphasise structure within each bank while preserving gaps between them.
    cover = CLOUD_COVER * field + WISP_CONTRAST * (field - mid) + BANK_CONTRAST * (mid - broad)
    cover += .54 * (broad - local)

    # Regional optical depth. Thin eastern Pacific stratocumulus and
    # thicker banks on the two Atlantic fronts. Retain all the map gaps.
    def region(a, b, dy, dx):
        return np.exp(-.5 * (((lat-a)/dy)**2 + ((lon-b)/dx)**2))

    atlantic = region(-19, -40, 17, 14) + region(40, -42, 17, 21)
    pacific = region(-20, -102, 17, 20)
    trades = region(20, -56, 13, 16)
    chile = region(-23, -82, 9, 8)
    thin = .53*pacific + .51*trades + .44*chile
    return np.clip(cover * (1. + .245*atlantic) * (1. - thin), 0., 1.)


def _coverage_map(texture):
    """Average subpixel cloud cover before tracing rays through it.

    The full 8K map gives ~19 texels per pixel along each axis at disc centre.
    Keep ~3 instead. Pack this private copy so the farm uses the same filter.
    """
    original = texture.image  # shared.earth loads a fresh image per prefix
    w, h = CLOUD_WIDTH, CLOUD_WIDTH // 2
    original.scale(w, h)
    rgba = np.empty(w * h * 4, dtype=np.float32)
    original.pixels.foreach_get(rgba)
    pixels = rgba.reshape(h, w, 4)
    pixels[:, :, :3] = _cloud_banks(pixels[:, :, 0])[:, :, None]
    coverage = bpy.data.images.new('HOME_Cloud coverage', width=w, height=h, alpha=False)
    coverage.colorspace_settings.name = 'Non-Color'
    coverage['source_map'] = original.filepath
    coverage.pixels.foreach_set(rgba)
    coverage.update()
    coverage.pack()
    texture.image = coverage
    bpy.data.images.remove(original)


def _weather(tree):
    """Keep the high cloud streamers but tame unresolved sub-5 km breakup."""
    texture = next(n for n in tree.nodes if n.type == 'TEX_ENVIRONMENT')
    _coverage_map(texture)
    veil = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    veil.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value = CLOUD_BUMP
    coverage = veil.inputs['Alpha'].links[0].from_node
    coverage.inputs['From Min'].default_value, coverage.inputs['From Max'].default_value = CLOUD_RANGE
    cell = next(n for n in tree.nodes if n.type == 'TEX_NOISE')
    breakup = cell.outputs['Fac'].links[0].to_node
    breakup.inputs['To Min'].default_value = -CELL_CONTRAST
    breakup.inputs['To Max'].default_value = CELL_CONTRAST

    # Thin cloud banks present a longer path at grazing angles. Screen(a,a)
    # gives 1 - (1-a)^2, i.e. two optical depths at the limb, one head-on.
    angle = tree.nodes.new('ShaderNodeLayerWeight')
    angle.name = 'HOME_View across cloud'
    angle.location = (-1175, -425)
    angle.inputs['Blend'].default_value = .5
    path = tree.nodes.new('ShaderNodeMixRGB')
    path.name = 'HOME_Slant path'
    path.location = (-675, -230)
    path.blend_type = 'SCREEN'
    link = tree.links.new
    link(angle.outputs['Facing'], path.inputs[0])
    for i in (1, 2):
        link(coverage.outputs[0], path.inputs[i])
    link(path.outputs[0], veil.inputs['Alpha'])

    # Use that same path to grade cool, thin veils into white cloud tops.
    reflectance = tree.nodes.new('ShaderNodeMixRGB')
    reflectance.name = 'HOME_Cloud depth'
    reflectance.location = (-200, 410)
    reflectance.inputs[1].default_value = CLOUD_THIN
    reflectance.inputs[2].default_value = CLOUD_WHITE
    link(path.outputs[0], reflectance.inputs[0])
    link(reflectance.outputs[0], veil.inputs['Base Color'])
    return texture.image


def _ocean(tree):
    """Use the shared wind field for both glint width and diffuse return."""
    sea = next(n for n in tree.nodes if n.type == 'TEX_NOISE')
    sea.inputs['Scale'].default_value = SEA_STATE_SCALE
    sea.inputs['Detail'].default_value = 4.
    sheen = next(l.to_node for l in sea.outputs['Fac'].links if l.to_node.type == 'MAP_RANGE')
    sheen.inputs['To Min'].default_value, sheen.inputs['To Max'].default_value = WATER_ROUGHNESS

    # Wind-roughened water lightens in patches several hundred km across.
    # Keep the mapped coastal colour in the other arm of the shared mix.
    blue = next(n for n in tree.nodes if n.type == 'MIX_RGB' and not n.inputs[0].is_linked)
    blue.inputs[0].default_value = .695
    wind = tree.nodes.new('ShaderNodeMapRange')
    wind.name = 'HOME_Sea state'
    wind.location = (-1840, -860)
    wind.inputs['From Min'].default_value = .31
    wind.inputs['From Max'].default_value = .68
    water = tree.nodes.new('ShaderNodeMixRGB')
    water.name = 'HOME_Open water'
    water.location = (-1530, -760)
    water.inputs[1].default_value = DEEP_WATER
    water.inputs[2].default_value = BROKEN_WATER
    tree.links.new(sea.outputs['Fac'], wind.inputs[0])
    tree.links.new(wind.outputs[0], water.inputs[0])
    tree.links.new(water.outputs[0], blue.inputs[2])


def _land(tree):
    """Lift the dimmer continental midtones under blue air and coated glass."""
    surface = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    mix = surface.inputs['Base Color'].links[0].from_node
    # The shared water mask selects the second colour. Leave that branch alone.
    land = mix.inputs[1]
    coast = tree.nodes.new('ShaderNodeGamma')
    coast.name = 'HOME_Land reflectance'
    coast.location = (-850, 500)
    coast.inputs['Gamma'].default_value = LAND_GAMMA
    # Separate the ochre of the high Andes from the adjacent blue haze.
    rock = tree.nodes.new('ShaderNodeVectorMath')
    rock.name = 'HOME_Continental colour'
    rock.location = (-1090, 500)
    rock.operation = 'MULTIPLY'
    rock.inputs[1].default_value = (1.22, .975, .84)
    tree.links.new(land.links[0].from_socket, rock.inputs[0])
    tree.links.new(rock.outputs[0], coast.inputs[0])
    tree.links.new(coast.outputs[0], land)


def build():
    with base.package('HOME'):
        root = _globe()
        base.sky_keys(root, 'HOME')
        layers = {o.name.rsplit('.', 1)[-1]: o.active_material.node_tree for o in root.children}
        _ocean(layers['Surface'])
        _land(layers['Surface'])
        coverage = _weather(layers['Weather'])
        _atmosphere(layers['Air'], coverage)
