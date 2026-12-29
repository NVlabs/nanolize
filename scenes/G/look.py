"""G · Daylight beyond the shadow. All bearings true, all RGB scene linear.

The middle-phase shell in AIR supplies the camera sky and sharp reflections.
The matching World integrates the bright low southern horizon for diffuse
paths. It contains no direct sun. G_LAMP_Sun already shines through the
graded lunar shadow, so the aeroplane receives only the sky and the earth.
"""
import random
import bpy
import base
import shared
import filmlook

EXPOSURE = .15
LENS = dict(grain=.029, grain_size=1.44, chroma=.28, softness=0.,
            chromatic=.0025, distortion=-.0014, halation=.084, vignette=.29)
CORONA = .83
DESERT = 1.59
NAV = {'001.greenlight': 7., '001.redlight': 8., '001.whitelight': 5.}
# These are reflections of the same twilight as the World below, with soft
# shoulders where the cool scatter overtakes the light filtered by dust.
# Azimuth, cosine cutoff and scale, then stops by sine of elevation.
SHEEN = (
    # A slight trough between the bright low sky and the blue above it
    # keeps the ink visible as the lacquer turns through the reflection.
    ('SE', 144., .670, 5.4, (
        (.098, (0.,)*3), (.19, (.069,.107,.152)), (.27, (.114,.176,.221)),
        (.36, (.046,.079,.144)), (.45, (.121,.159,.208)),
        (.537, (.390,.556,.687)), (.755, (0.,)*3))),
    # The same arc is seen across the seat, its packing and the surrounding
    # paint. The bank and the viewing angle move it, with no animated gain.
    ('SW', 209., .803, 15., (
        (.34, (0.,)*3), (.394, (.065,.08,.092)), (.428, (.32,.339,.31)),
        (.464, (1.41,1.39,1.18)), (.494, (.25,.53,.90)),
        (.54, (.028,.087,.187)), (.66, (0.,)*3))))


class _Sky:
    """Small shader helpers. The same radiance profile works in both trees."""
    def __init__(self, tree, origin=(0, 0)):
        self.tree = tree
        self.origin = origin
        self.row = {}

    def node(self, column, kind, label):
        n = self.tree.nodes.new('ShaderNode'+kind)
        n.name = n.label = 'LOOK_'+label
        n.select = False
        n.location = (self.origin[0]+column*225, self.origin[1]-self.row.get(column, 0))
        self.row[column] = self.row.get(column, 0) + (455 if kind == 'ValToRGB' else 290)
        return n

    def bind(self, n, *args):
        for i, v in enumerate(args):
            if isinstance(v, bpy.types.NodeSocket):
                self.tree.links.new(v, n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n.outputs[0] if n.outputs else None

    def dot(self, col, d, az, label):
        n = self.node(col, 'VectorMath', label)
        n.operation = 'DOT_PRODUCT'
        self.bind(n, d, shared._bearing(az))
        return n.outputs['Value']

    def scalar(self, col, op, a, b, label, clamp=False):
        n = self.node(col, 'Math', label)
        n.operation = op
        n.use_clamp = clamp
        return self.bind(n, a, b)

    def add(self, col, a, b, weight, label, method='ADD'):
        n = self.node(col, 'MixRGB', label)
        n.blend_type = method
        return self.bind(n, weight, a, b)

    def ramp(self, col, y, pts, label):
        n = self.node(col, 'ValToRGB', label)
        r = n.color_ramp
        r.interpolation = 'EASE'
        for i, (x, rgb) in enumerate(pts):
            el = r.elements[i] if i < 2 else r.elements.new(x)
            el.position = x
            el.color = (*rgb, 1)
        return self.bind(n, y)


def _world(sc):
    w = bpy.data.worlds.get('LOOK_Mali') or bpy.data.worlds.new('LOOK_Mali')
    sc.world = w
    w.use_nodes = True
    t = w.node_tree
    t.nodes.clear()
    g = _Sky(t)
    ray = g.node(0, 'TexCoord', 'Sky rays').outputs['Generated']
    south = g.dot(1, ray, 202, 'Away from axis')
    s = g.scalar(2, 'MULTIPLY', south, .48, 'South bias')
    s = g.scalar(3, 'ADD', s, .55, 'Open horizon', True)
    xyz = g.node(1, 'SeparateXYZ', 'Sine elevation')
    g.bind(xyz, ray)
    el = g.scalar(2, 'ADD', xyz.outputs['Z'], .5, 'Latitude of light')
    high = g.ramp(3, el, [
        (0., (.026, .048, .087)), (.29, (.055, .083, .123)),
        (.424, (.091, .073, .069)), (.493, (.105, .160, .242)),
        (.66, (.043, .060, .081)), (1., (.019, .024, .045))], 'Indigo skylight')
    # LAND admits part of the diffuse sky under the wing. Concentrate the
    # return close to the southern limb, keeping the dark overhead view.
    band = g.ramp(4, el, [
        (.00, (.003, .007, .022)), (.241, (.128, .203, .287)),
        (.413, (.36, .159, .065)), (.445, (1.29, 1.36, .96)),
        (.48, (.27, .69, .97)), (.53, (.110, .256, .52)),
        (.68, (.030, .052, .081)), (.90, (0., 0., 0.))], 'Daylight outside shadow')
    sky = g.add(5, high, band, s, 'Southern sky')
    bg = g.bind(g.node(6, 'Background', 'Diffuse sky'), sky, 1.)
    g.bind(g.node(7, 'OutputWorld', 'World'), bg)
    w.cycles.sampling_method = 'MANUAL'
    w.cycles.sample_map_resolution = 256


def _atmosphere():
    m = base.air_mat()
    if not m or not m.use_nodes:
        return
    t = m.node_tree
    for key, val in (('Partial', 0.), ('Gain', 1.)):
        if key in t.nodes:
            t.nodes[key].outputs[0].default_value = val
    if 'LOOK_Sky rays' in t.nodes:
        return
    # The builders own dust and the physical rim. Work above it, in the
    # angles returned by the upper wing and in the last few degrees at zenith.
    em = next((n for n in t.nodes if n.type=='EMISSION' and n.inputs[0].is_linked), None)
    if em is None:
        return
    x = max(n.location.x for n in t.nodes) + 260.
    g = _Sky(t, (x, 1300))
    pos = g.node(0, 'TexCoord', 'Sky rays').outputs['Object']
    unit = g.node(1, 'VectorMath', 'Normalise')
    unit.operation = 'NORMALIZE'
    d = g.bind(unit, pos)
    xyz = g.node(2, 'SeparateXYZ', 'Altitude')
    g.bind(xyz, d)
    el = xyz.outputs[2]
    c = em.inputs[0].links[0].from_socket
    # Long openings on either side of the brighter southern arc. Paint and
    # fasteners keep their own roughness and Fresnel profiles.
    for i, (key, az, cutoff, slope, stops) in enumerate(SHEEN):
        u = g.dot(2, d, az, key+' opening')
        u = g.scalar(3, 'SUBTRACT', u, cutoff, key+' length')
        u = g.scalar(4, 'MULTIPLY', u, slope, key+' taper', True)
        v = g.ramp(3, el, stops, key+' skylight')
        c = g.add(5+i, c, v, u, key+' return')
    high = g.ramp(5, el, [(.91, (1.,1.,1.)), (.982, (1.44,1.97,1.80)),
                           (1., (1.33,1.26,1.34))], 'Blue to violet')
    c = g.add(7, c, high, 1., 'High air', 'MULTIPLY')
    t.links.new(c, em.inputs[0])
    em.location.x = x + 1820
    for n in t.nodes:
        if n.type == 'OUTPUT_MATERIAL':
            n.location.x = x + 2100


def _scale(data, gain, socket=None):
    """Store calibration once, including for linked mesh/lamp pairs."""
    if socket is not None and not socket.is_output and socket.is_linked:
        return
    if 'LOOK_nominal' not in data:
        data['LOOK_nominal'] = socket.default_value if socket is not None else data.energy
    value = data['LOOK_nominal'] * gain
    if socket is None:
        data.energy = value
    else:
        socket.default_value = value


def _balance():
    # G_ strips are part of KEEL's rig. Preserve trajectories and receiver
    # links. Warm trace is light scattered through dust below the blue rim.
    for ob in bpy.context.scene.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name:
            continue
        package, name = ob.name.split('_LAMP_',1)
        d = ob.data
        if ob.name == 'G_LAMP_Sun':
            d.energy = 85.
            d.angle = 0.
            d.color = (1., .969, .918)
            continue
        if ob.name == 'G_LAMP_Cool':
            d.energy = 12200. if d.use_nodes else 5450.
            d.color = (.474, .748, 1.)
            continue
        if ob.name == 'G_LAMP_Warm':
            d.energy = 7870. if d.use_nodes else 1520.
            d.color = (1., .635, .398)
            continue
        if d.type == 'AREA' and package in ('PODS','BLADE','COVER','KEEL','INK','SKIN'):
            if 'warm' not in name.lower():
                d.color = {'COVER':(.46,.73,1.), 'PODS':(.58,.79,1.),
                           'BLADE':(.52,.81,1.)}.get(package,(.54,.77,1.))
            # Spread the southern return over the paired shoulders. At the
            # hatch let the sky do most of the work, with a narrow core in
            # the smoother enamel. Keep both strips on their original links.
            # Keep the calibrated wattage multipliers local to these named
            # sources. New linked reflectors start at their authored power.
            gain = 1.
            if ob.name == 'BLADE_LAMP_Southern band':
                gain = 2.78 if d.use_nodes else 1.25
            elif ob.name == 'PODS_LAMP_SouthernRim' and d.shape == 'RECTANGLE':
                d.size_y, gain = 2.55, 4.85
            elif ob.name == 'COVER_LAMP_Sky' and d.shape == 'RECTANGLE':
                d.size_y, gain = .37, .45
            _scale(d, gain)
            d.cycles.max_bounces = min(d.cycles.max_bounces, 1)
        else:
            _practical(ob.name, d)
    root = base.solar_root()
    corona = root.name.rsplit('.',1)[0]+'.corona' if root else ''
    for m in bpy.data.materials:
        if not m.users or not m.use_nodes:
            continue
        if m.name == corona or m.name.startswith('LAND_EMIT_') or m.name == 'P_Reg':
            m.cycles.emission_sampling = 'NONE'
            # The current terrain exposes an unkeyed gain. Early and
            # stand-in versions have a plain Emission strength instead.
            scatter = m.node_tree.nodes.get('Scatter gain')
            if scatter and scatter.type == 'VALUE':
                _scale(scatter, DESERT, scatter.outputs[0])
                continue
            for n in m.node_tree.nodes:
                if n.type == 'EMISSION':
                    _scale(n, CORONA if m.name == corona else DESERT, n.inputs['Strength'])
            continue
        if '_EMIT_' not in m.name:
            continue
        package, name = m.name.split('_EMIT_', 1)
        if package in ('AIR','CORONA','LIFE'):
            m.cycles.emission_sampling = 'NONE'
        elif package == 'G' and name in NAV:
            # These three lights have calibrated intensities. Do not alter
            # the angle-dependent transmission of the starboard hood.
            for p in m.node_tree.nodes:
                if p.type == 'BSDF_PRINCIPLED' and not p.inputs['Emission Strength'].is_linked:
                    p.inputs['Emission Strength'].default_value = NAV[name]
        else:
            _practical(m.name, m)


def _practical(name, data):
    """Optional fittings. The bulb and the lamp get the same colour and age.

    Approximate Blender temperature_color by interpolation, normalised to
    unit peak like the shared lamp gels. Only unlinked sockets are touched.
    """
    key = name.replace('_EMIT_', '_LAMP_')
    rng = random.Random('G376/' + key)
    gain = rng.uniform(2/3, 4/3)
    lower = key.split('_LAMP_', 1)[-1].lower()
    if 'redlight' in lower or 'port_red' in lower:
        tint = (1., .015, .021)
    elif 'greenlight' in lower or 'starboard_green' in lower:
        tint = (.029, .81, .48)
    else:
        kelvin = 3000
        if 'meter' in lower or 'panel' in lower:
            kelvin = 2400
        elif 'tube' in lower or 'fluor' in lower:
            kelvin = 4200
        elif 'landing' in lower or 'halogen' in lower:
            kelvin = 3200
        elif 'sky' in lower or 'rim' in lower:
            kelvin = 8500
        k = kelvin + rng.uniform(-300, 300)
        stops = ((2100, (1., .281, .017)), (2700, (1., .416, .099)),
                 (3200, (1., .516, .194)), (3900, (1., .637, .353)),
                 (4500, (1., .726, .502)), (6500, (1., .943, .992)),
                 (9000, (.677, .742, 1.)))
        for (low, a), (high, b) in zip(stops, stops[1:]):
            if k <= high:
                tint = tuple(x+(y-x)*(k-low)/(high-low) for x, y in zip(a, b))
                break
    if isinstance(data, bpy.types.Light):
        data.color = tint
        _scale(data, gain)
    else:
        for n in data.node_tree.nodes:
            if n.type not in ('BSDF_PRINCIPLED','EMISSION'):
                continue
            a,b = ('Color','Strength') if n.type=='EMISSION' else ('Emission Color','Emission Strength')
            if not n.inputs[a].is_linked:
                n.inputs[a].default_value = (*tint, 1.)
            _scale(n, gain, n.inputs[b])


def _negative(sc):
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = EXPOSURE
    sc.render.dither_intensity = .8
    filmlook.grade(sc, saturation=.96, look='AgX - Medium High Contrast')
    filmlook.lens(sc, **LENS)
    halation = sc.node_tree.nodes['FILM_lens_halation']
    halation.inputs['Tint'].default_value = (1.,.755,.61,1.)
    halation.inputs['Size'].default_value = .62
    halation.inputs['Threshold'].default_value = .99


def _sampling(sc):
    filmlook.motion_blur(sc)
    c = sc.cycles
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .027
    c.adaptive_min_samples = 24
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 5, 2, 3
    c.transmission_bounces, c.transparent_max_bounces = 4, 14
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct, c.sample_clamp_indirect = 54., 5.
    c.use_light_tree = True
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    if hasattr(c, 'denoising_use_gpu'):
        c.denoising_use_gpu = True


def apply():
    sc = bpy.context.scene
    _world(sc)
    _atmosphere()
    _balance()
    _sampling(sc)
    _negative(sc)
