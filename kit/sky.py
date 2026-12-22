"""Sky, atmosphere and orbital lighting for the film. Blender 4.5 LTS."""
import math
import os
import bpy
import numpy as np
from mathutils import Matrix, Vector
P = 'SKY_'
R_EARTH = 6371000.0
from assets import ROOT
ASSETS = [ROOT]
SUN_UNIT = 3.14159
K_SKY = 0.02415
SKY_E = {0.0: [(-6, 3.8e-5), (-3, 0.00119), (0, 0.00843), (3, 0.0216), (8, 0.0382), (20, 0.0567), (45, 0.0695), (90, 0.0746)],
         3000.0: [(-6, 4.5e-5), (-3, 0.00137), (0, 0.00919), (3, 0.0188), (8, 0.0279), (20, 0.0353), (45, 0.0393), (90, 0.0411)],
         17000.0: [(-6, 4.6e-5), (-3, 0.00141), (0, 0.00411), (3, 0.00571), (8, 0.00661), (20, 0.00715), (45, 0.00742), (90, 0.00756)],
         40000.0: [(-6, 3.7e-5), (-3, 0.000334), (0, 0.00041), (3, 0.00041), (8, 0.00041), (20, 0.00042), (45, 0.00042), (90, 0.00042)]}


def _dir(elevation_deg, azimuth_deg):
    e, a = math.radians(elevation_deg), math.radians(azimuth_deg)
    return Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))


def _asset(name):
    for root in ASSETS:
        if root:
            p = os.path.join(root, 'space', name)
            if os.path.exists(p):
                return p
    return None


def _image(name, colorspace=None):
    p = _asset(name)
    if p is None:
        print('sky.py warning: map %s is not in materials/space: using the procedural stand-in' % name)
        return None
    try:
        im = bpy.data.images.load(p, check_existing=True)
        if colorspace:
            im.colorspace_settings.name = colorspace
        return im
    except Exception as e:
        print('sky.py warning: map %s could not be loaded (%s): using the procedural stand-in' % (name, e))
        return None


def _drop(prefix, kinds=('objects', 'meshes', 'materials', 'node_groups', 'lights', 'collections')):
    for kind in kinds:
        coll = getattr(bpy.data, kind)
        for x in [x for x in coll if x.name.startswith(prefix)]:
            try:
                if kind == 'objects':
                    coll.remove(x, do_unlink=True)
                else:
                    coll.remove(x)
            except Exception:
                pass


def _collection(scene, name='SKY'):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
    if c.name not in [x.name for x in scene.collection.children]:
        try:
            scene.collection.children.link(c)
        except RuntimeError:
            pass
    return c


def _ramp(owner, path, per_frame, index=None, frame=1):
    """The value grows by per_frame every frame, for ever (two keys, linear, extrapolated)."""
    idb = owner.id_data
    before = set()
    if idb.animation_data and idb.animation_data.action:
        before = {(fc.data_path, fc.array_index) for fc in idb.animation_data.action.fcurves}
    cur = getattr(owner, path)
    v0 = cur[index] if index is not None else cur
    for f, v in ((frame, v0), (frame + 100, v0 + 100.0 * per_frame)):
        if index is not None:
            cur = getattr(owner, path)
            cur[index] = v
            owner.keyframe_insert(path, index=index, frame=f)
        else:
            setattr(owner, path, v)
            owner.keyframe_insert(path, frame=f)
    if index is not None:
        getattr(owner, path)[index] = v0
    else:
        setattr(owner, path, v0)
    for fc in idb.animation_data.action.fcurves:
        if (fc.data_path, fc.array_index) not in before:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
            fc.extrapolation = 'LINEAR'


def _sun_lamp(scene, name, direction, strength, color, angle_deg=0.545):
    _drop(P + name, ('objects', 'lights'))
    ld = bpy.data.lights.new(P + name, 'SUN')
    ld.energy, ld.color, ld.angle = strength, color, math.radians(angle_deg)
    ob = bpy.data.objects.new(P + name, ld)
    ob.rotation_euler = Vector(direction).normalized().to_track_quat('Z', 'Y').to_euler()
    _collection(scene).objects.link(ob)
    return ob


class _T:
    """A node tree with short ways to add nodes. Every node gets the prefix of its layer, so a layer can be rebuilt."""

    def __init__(self, nt, prefix):
        self.nt, self.prefix, self.n = nt, prefix, 0

    def new(self, kind, **props):
        node = self.nt.nodes.new(kind)
        self.n += 1
        node.name = '%s%03d' % (self.prefix, self.n)
        node.location = (200 * (self.n % 12), -160 * (self.n // 12))
        for k, v in props.items():
            setattr(node, k, v)
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)

    def _put(self, node, i, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.link(v, node.inputs[i])
        else:
            node.inputs[i].default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        node = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self._put(node, i, v)
        return node.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        node = self.new('ShaderNodeVectorMath', operation=op)
        self._put(node, 0, a)
        self._put(node, 1, b)
        if scale is not None:
            self._put(node, 3, scale)
        return node.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else node.outputs[0]

    def vec(self, v):
        node = self.new('ShaderNodeCombineXYZ')
        for i in range(3):
            node.inputs[i].default_value = v[i]
        return node.outputs[0]

    def xyz(self, x, y, z):
        node = self.new('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self._put(node, i, v)
        return node.outputs[0]

    def sep(self, v):
        node = self.new('ShaderNodeSeparateXYZ')
        self.link(v, node.inputs[0])
        return node.outputs

    def ramp(self, value, a, b, lo=0.0, hi=1.0, smooth=True):
        node = self.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR', clamp=True)
        self._put(node, 0, value)
        for i, v in enumerate((a, b, lo, hi), 1):
            node.inputs[i].default_value = v
        return node.outputs[0]

    def mix(self, fac, a, b):
        node = self.new('ShaderNodeMix', data_type='RGBA', clamp_factor=True)
        self._put(node, 0, fac)
        self._put(node, 6, a if isinstance(a, bpy.types.NodeSocket) else (*a, 1.0)[:4])
        self._put(node, 7, b if isinstance(b, bpy.types.NodeSocket) else (*b, 1.0)[:4])
        return node.outputs[2]

    def noise(self, vector, scale, detail=4.0, rough=0.55, w=None, dims='3D'):
        node = self.new('ShaderNodeTexNoise', noise_dimensions=dims)
        self._put(node, 'Vector', vector)
        if w is not None:
            self._put(node, 'W', w)
        node.inputs['Scale'].default_value = scale
        node.inputs['Detail'].default_value = detail
        node.inputs['Roughness'].default_value = rough
        return node


def _world(scene, clear=False):
    w = scene.world
    if w is None:
        w = bpy.data.worlds.new(P + 'world')
        scene.world = w
    w.use_nodes = True
    if clear:
        w.node_tree.nodes.clear()
    return w


def _layer(scene, key, clear=False):
    """Start (again) the layer KEY of the world: returns the tree helper; finish with _chain()."""
    w = _world(scene, clear)
    nt = w.node_tree
    for n in [n for n in nt.nodes if n.name.startswith(P + key + '_')]:
        nt.nodes.remove(n)
    return _T(nt, P + key + '_')


def _background(t, key, color, strength):
    bg = t.new('ShaderNodeBackground')
    bg.name = '%sbg_%s' % (P, key)
    t._put(bg, 0, color if isinstance(color, bpy.types.NodeSocket) else (*color, 1.0)[:4])
    t._put(bg, 1, strength)
    return bg


def _chain(scene):
    """Add up all the layers' Background nodes into the world output."""
    nt = scene.world.node_tree
    for n in [n for n in nt.nodes if n.name.startswith(P + 'chain_')]:
        nt.nodes.remove(n)
    out = None
    for n in nt.nodes:
        if n.type == 'OUTPUT_WORLD':
            out = n
    if out is None:
        out = nt.nodes.new('ShaderNodeOutputWorld')
    bgs = sorted([n for n in nt.nodes if n.name.startswith(P + 'bg_')], key=lambda n: n.name)
    cur = None
    for i, bg in enumerate(bgs):
        if cur is None:
            cur = bg.outputs[0]
        else:
            add = nt.nodes.new('ShaderNodeAddShader')
            add.name = '%schain_%d' % (P, i)
            nt.links.new(cur, add.inputs[0])
            nt.links.new(bg.outputs[0], add.inputs[1])
            cur = add.outputs[0]
    if cur is not None:
        nt.links.new(cur, out.inputs['Surface'])


def _view_only(t, also_glossy=True):
    """1 for rays from the camera (and for reflections), 0 for the rays that would only add noise to the lighting."""
    lp = t.new('ShaderNodeLightPath')
    if not also_glossy:
        return lp.outputs['Is Camera Ray']
    return t.math('MAXIMUM', lp.outputs['Is Camera Ray'], lp.outputs['Is Glossy Ray'])


def _column(elevation_deg, altitude_m, profile, steps=1200):
    """Integral of a density profile (a function of height in metres, 1.0 at sea level or at its peak) along the
    line of sight from altitude_m towards elevation_deg, in metres. None when the line of sight hits the ground."""
    top = 120000.0
    r0 = R_EARTH + max(0.0, altitude_m)
    s, c = math.sin(math.radians(elevation_deg)), math.cos(math.radians(elevation_deg))
    if s < 0 and r0 * c < R_EARTH:
        return None
    if r0 >= R_EARTH + top:
        return 0.0
    b = r0 * s
    t1 = -b + math.sqrt(max(0.0, b * b - r0 * r0 + (R_EARTH + top) ** 2))
    dt = t1 / steps
    total = 0.0
    for i in range(steps):
        t = (i + 0.5) * dt
        h = math.sqrt(r0 * r0 + t * t + 2 * r0 * t * s) - R_EARTH
        total += profile(h)
    return total * dt


def sun_transmission(elevation_deg, altitude_m=0.0, turbidity=1.0, ozone=1.0):
    """The share (r, g, b) of the sunlight above the atmosphere that arrives directly at an observer, or None when
    the Earth hides the sun. turbidity 1 is clear air, 3 a hazy day, 6 thick haze."""
    air = _column(elevation_deg, altitude_m, lambda h: math.exp(-h / 8000.0))
    if air is None:
        return None
    dust = _column(elevation_deg, altitude_m, lambda h: math.exp(-h / 1500.0))
    oz = _column(elevation_deg, altitude_m, lambda h: math.exp(-((h - 22000.0) / 6000.0) ** 2))
    tau = []
    for ray, aer, o3 in ((0.0411, 0.759, 0.012), (0.0973, 1.0, 0.030), (0.2428, 1.337, 0.002)):
        tau.append(ray * air / 8000.0 + 0.03 * turbidity * aer * dust / 1500.0 + o3 * ozone * oz / 10630.0)
    return tuple(math.exp(-x) for x in tau)
_SUN0 = (1.0, 0.90, 0.84)                   # the sun above the atmosphere, as the sky texture has it
_Y = (0.2126, 0.7152, 0.0722)
_REF = sum(y * s * x for y, s, x in zip(_Y, _SUN0, sun_transmission(90.0, 0.0)))     # sea level, sun overhead


def sun_color(elevation_deg, altitude_m=0.0, turbidity=1.0, ozone=1.0):
    """(strength, (r, g, b)) of the direct sun in this module's units: strength 1.0 at sea level with the sun
    overhead, colour normalised to its largest channel. (0, white) when the sun is hidden."""
    t = sun_transmission(elevation_deg, altitude_m, turbidity, ozone)
    if t is None:
        return 0.0, (1.0, 1.0, 1.0)
    rgb = [s * x / _REF for s, x in zip(_SUN0, t)]
    m = max(max(rgb), 1e-9)
    return m, tuple(x / m for x in rgb)


def _sky_card(elevation_deg, altitude_m):
    def at(tab):
        if elevation_deg <= tab[0][0]:
            return tab[0][1]
        for (e0, v0), (e1, v1) in zip(tab, tab[1:]):
            if elevation_deg <= e1:
                f = (elevation_deg - e0) / (e1 - e0)
                return math.exp(math.log(v0) + f * (math.log(v1) - math.log(v0)))
        return tab[-1][1]
    alts = sorted(SKY_E)
    if altitude_m <= alts[0]:
        return at(SKY_E[alts[0]])
    for a0, a1 in zip(alts, alts[1:]):
        if altitude_m <= a1:
            f = (altitude_m - a0) / (a1 - a0)
            return math.exp(math.log(at(SKY_E[a0])) + f * (math.log(at(SKY_E[a1])) - math.log(at(SKY_E[a0]))))
    return at(SKY_E[alts[-1]])


def _nishita(t, elevation_deg, azimuth_deg, altitude_m, air, dust, ozone, disc, vector):
    n = t.new('ShaderNodeTexSky', sky_type='NISHITA')
    n.sun_disc = disc
    n.sun_elevation = math.radians(max(-90.0, min(90.0, elevation_deg)))
    n.sun_rotation = math.radians(azimuth_deg)
    n.altitude = max(0.0, min(60000.0, altitude_m))
    n.air_density, n.dust_density, n.ozone_density = air, dust, ozone
    if vector is not None:
        try:
            t.nt.update_tag()
        except Exception:
            pass
        vin = n.inputs.get('Vector') if hasattr(n.inputs, 'get') else None
        if vin is not None:
            t.link(vector, vin)
        else:
            print('sky.py note: this sky texture takes no direction input (%s): ground_haze is off' % [i.name for i in n.inputs])
    return n.outputs[0]


def daylight(scene, sun_elevation_deg=35.0, sun_azimuth_deg=200.0, altitude_m=0.0, strength=1.0, turbidity=1.0,
             ozone=1.0, sun=True, sun_disc=True, sun_scale=1.0, sky_scale=1.0, ground_haze=True):
    """A physical sky (Nishita) with a matching sun lamp, right from sea level to 60 km. It REPLACES the world.

    sun_elevation_deg, sun_azimuth_deg   where the sun is (see the module text for the compass)
    altitude_m    height of the set above sea level. At 17,000 m the zenith is blue-black, the horizon a bright
                  band, the sun 10 % stronger and whiter; above 60 km use space_light().
    strength      1.0: a white card facing the midday sun at sea level reads 1.0 (see "Brightness" above)
    turbidity     1 clear, 3 hazy, 6 thick haze: dims and reddens the sun, whitens the sky near the horizon
    sun, sun_disc make the sun lamp `SKY_SUN`; show the sun's disc to the camera (lighting comes from the lamp,
                  so the disc adds no noise)
    sun_scale, sky_scale   to balance the two by hand; leave at 1 for the physical ratio
    ground_haze   below the horizon the sky texture goes dark; with this on, the horizon colour continues downward,
                  so that a far ground, sea or cloud deck that fades out meets a horizon of the right colour

    The sky does not know the ground: from high up, put a cloud_deck() or an ocean() under the camera, or the
    lower half of the frame is only haze. Cost: none worth measuring (a texture and one lamp).
    Returns dict(sun=lamp object or None, sun_strength, sun_color, sky_card=what a white card facing up reads from
    the sky alone)."""
    t = _layer(scene, 'sky', clear=True)
    tc = t.new('ShaderNodeTexCoord')
    v = tc.outputs['Generated']
    if ground_haze:
        s = t.sep(v)
        v = t.vmath('NORMALIZE', t.xyz(s[0], s[1], t.math('MAXIMUM', s[2], 0.004)))
    air = 1.0
    dust = max(0.0, min(10.0, turbidity))
    base = _nishita(t, sun_elevation_deg, sun_azimuth_deg, altitude_m, air, dust, ozone, False, v)
    col = base
    if sun_disc:
        withdisc = _nishita(t, sun_elevation_deg, sun_azimuth_deg, altitude_m, air, dust, ozone, True, None)
        lp = t.new('ShaderNodeLightPath')
        col = t.mix(lp.outputs['Is Camera Ray'], base, withdisc)
    _background(t, 'sky', col, K_SKY * strength * sky_scale)
    _chain(scene)
    s, c = sun_color(sun_elevation_deg, altitude_m, turbidity, ozone)
    lamp = None
    _drop(P + 'SUN', ('objects', 'lights'))
    _drop(P + 'MOONLIGHT', ('objects', 'lights'))
    if sun and s > 1e-4:
        lamp = _sun_lamp(scene, 'SUN', _dir(sun_elevation_deg, sun_azimuth_deg), SUN_UNIT * s * strength * sun_scale, c)
    return dict(sun=lamp, sun_strength=s * strength * sun_scale, sun_color=c,
                sky_card=_sky_card(sun_elevation_deg, altitude_m) * strength * sky_scale)


def dusk(scene, sun_elevation_deg=-4.0, sun_azimuth_deg=270.0, altitude_m=0.0, level=0.12, turbidity=1.5, ozone=1.0):
    """The sky after sunset or before sunrise, exposed up the way a camera would: `level` is what a white card
    facing up reads from the sky (0.12 is three stops under daylight; lamps then read as lamps). The sun is under
    the horizon, so there is no sun lamp: the light is the big soft sky, brighter and warmer towards the sun's
    azimuth. Useful from +2 (the sun on the horizon, then a weak orange lamp is added) to about -8 degrees; darker
    than that, use night(). REPLACES the world. Returns what daylight() returns plus the strength it chose."""
    card = max(_sky_card(sun_elevation_deg, altitude_m), 1e-5)
    k = level / card
    res = daylight(scene, sun_elevation_deg, sun_azimuth_deg, altitude_m, strength=k, turbidity=turbidity, ozone=ozone,
                   sun=sun_elevation_deg > -0.3, sun_disc=sun_elevation_deg > -0.3)
    res['strength'] = k
    return res


def space_light(scene, sun_dir=(0.45, -0.65, 0.6), strength=1.0, earthshine=0.0, earth_dir=(0, 0, -1),
                earthshine_color=(0.55, 0.72, 1.0), sun_disc=True):
    """The light of vacuum: one hard sun (`SKY_SUN`, 18 % stronger and whiter than at sea level), a black sky and
    nothing else. Shadows are black unless something sends light back: the Earth (earth() does it by itself, as
    real bounce light), the Moon, the craft's own surfaces. REPLACES the world.

    sun_dir      vector from the set towards the sun
    earthshine   use ONLY when there is no earth() in the scene: a wide soft light from earth_dir, this share of
                 the sun's strength (0.1 to 0.2 over the day side; 0.01 over the night side)
    sun_disc     the sun itself, for the camera and for reflections: a disc 0.53 degrees wide, far over white. With
                 the sun in frame add the lens layer (filmlook.lens) or it is a hard white dot.
    Real pictures in vacuum look harsh; keep that. What reads as fake is grey fill from nowhere and soft shadows.
    Cost: none; a scene lit like this is the cheapest there is (no sky to sample)."""
    t = _layer(scene, 'sky', clear=True)
    if sun_disc:
        tc = t.new('ShaderNodeTexCoord')
        cosang = t.vmath('DOT_PRODUCT', tc.outputs['Generated'], t.vec(Vector(sun_dir).normalized()))
        disc = t.ramp(cosang, math.cos(math.radians(0.275)), math.cos(math.radians(0.262)), 0.0, 1.0, smooth=False)
        _background(t, 'sky', tuple(x / max(_SUN0) for x in _SUN0), t.math('MULTIPLY', t.math('MULTIPLY', disc, _view_only(t)), 20000.0 * strength))
    else:
        _background(t, 'sky', (0, 0, 0), 0.0)
    _chain(scene)
    _drop(P + 'SUN', ('objects', 'lights'))
    _drop(P + 'MOONLIGHT', ('objects', 'lights'))
    _drop(P + 'EARTHSHINE', ('objects', 'lights'))
    s = max(_SUN0) / _REF
    lamp = _sun_lamp(scene, 'SUN', Vector(sun_dir), SUN_UNIT * s * strength, tuple(x / max(_SUN0) for x in _SUN0))
    fill = None
    if earthshine > 0:
        fill = _sun_lamp(scene, 'EARTHSHINE', -Vector(earth_dir), SUN_UNIT * s * strength * earthshine, earthshine_color, angle_deg=130.0)
    return dict(sun=lamp, sun_strength=s * strength, earthshine=fill)


def _sphere(name, radius, segments=256, rings=128):
    u = np.linspace(0, 2 * np.pi, segments, endpoint=False)
    w = np.linspace(-np.pi / 2, np.pi / 2, rings + 1)[1:-1]
    cu, su, cw, sw = np.cos(u), np.sin(u), np.cos(w), np.sin(w)
    verts = [(0.0, 0.0, -radius)]
    for j in range(len(w)):
        for i in range(segments):
            verts.append((radius * cw[j] * cu[i], radius * cw[j] * su[i], radius * sw[j]))
    verts.append((0.0, 0.0, radius))
    faces = []
    top = len(verts) - 1
    for i in range(segments):
        faces.append((0, 1 + (i + 1) % segments, 1 + i))
    for j in range(len(w) - 1):
        a, b = 1 + j * segments, 1 + (j + 1) * segments
        for i in range(segments):
            k = (i + 1) % segments
            faces.append((a + i, a + k, b + k, b + i))
    a = 1 + (len(w) - 1) * segments
    for i in range(segments):
        faces.append((a + i, a + (i + 1) % segments, top))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return me


def _globe_vector(t):
    """The direction from the centre of a globe to the shaded point, turned so that an equirectangular map of a
    planet (longitude 0 in the middle, north up) reads the right way round from OUTSIDE."""
    tc = t.new('ShaderNodeTexCoord')
    s = t.sep(tc.outputs['Object'])
    return t.vmath('NORMALIZE', t.xyz(s[0], t.math('MULTIPLY', s[1], -1.0), s[2]))
