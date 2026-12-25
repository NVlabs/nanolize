# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""sky.py: skies, weather, sea and space. Blender 4.5, Cycles.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import sky

    sky.daylight(scene, sun_elevation_deg=35, sun_azimuth_deg=220, altitude_m=0)   # sky + sun lamp, sea level to 60 km
    sky.dusk(scene, sun_elevation_deg=-4, sun_azimuth_deg=270)                    # the same after sunset, exposed up
    sky.night(scene, moon_elevation_deg=35, moon_azimuth_deg=140)                 # moonlight and a dark sky
    sky.space_light(scene, sun_dir=(0.4, -0.7, 0.55))                             # vacuum: one hard sun, black sky
    sky.eclipse(scene, sun_elevation_deg=58, sun_azimuth_deg=200)                 # totality: corona, dark sky, horizon glow
    sky.stars(scene)                                                              # a star layer on top of any of these
    sky.earth(scene, altitude_m=400e3)             # the Earth below the set, true size (see "Scale" below)
    sky.moon(scene, direction=(0.2, 0.9, 0.3))
    sky.cloud_deck(scene, top_z=-7000)             # a sea of clouds as a displaced shell; kind='volume' for near cloud
    sky.cumulus(scene, count=10)                   # separate clouds as volumes
    sky.ocean(scene, size_m=300, wind_m_s=9)       # an animated sea and its horizon
    sky.umbra(scene, center=(0, 0, -7000), radius_m=120e3)   # the Moon's shadow on whatever lies below
    sky.storm(scene)                               # heavy overcast with lightning

Directions. Azimuth is a compass bearing: 0 = +Y (north), 90 = +X (east), clockwise seen from above. Elevation is
the angle above the horizontal. Z is up, units are metres and seconds.

Brightness. One convention for all of it: with `strength=1` the midday sun at sea level makes a white card that
faces it read 1.0 in scene-linear values (so a grey card sits where the view transform expects it at exposure 0).
Everything else follows from the physics: the sky fills the shade at about 7 % of that (measured), the sun at
17 km is a little stronger and whiter, a low sun weaker and orange. `dusk`, `night`, `eclipse` and `storm` take a `level`
instead: what a white card facing up reads, because a camera would open up for them.

Scale. Cycles traces rays; it has no depth buffer, so one scene can hold a bolt and a planet. `earth()`, `moon()`,
`cloud_deck()` and the far part of `ocean()` are built at TRUE SIZE in metres around your set, which stays at the
origin: the Earth is a sphere of 6,371 km whose surface lies `altitude_m` below the origin. Single-precision
numbers resolve about 0.5 m at that distance, far finer than a texel of the maps (5 km). Three things to do:
cameras need a far `clip_end` (the functions set it on every camera that exists; do it yourself for cameras you
make later: `cam.data.clip_end = 1e9`); do not move the camera by kilometres, turn the Earth instead (`earth()`
keyframes the orbit for you); and do not wrap the set and the planet in one volume.

Farm. Everything made here lives in the saved file and renders with Python switched off: keyframes with linear
extrapolation, animated node values, the Ocean modifier, Geometry Nodes that read Scene Time. External maps
(`~/assets/space/*`) are optional: every function works without them, with a simpler result and a printed
warning; `build.py --save` packs the maps into the file.

Tested (built, saved, reopened with scripts off, rendered): every function at its defaults, with
and without the maps. NOT tested, render a check frame first: earth(scale=0.001), eclipse(bead=...),
daylight(sun_scale<1) with umbra(), cloud_deck() as a lid seen from below.

Every function removes what an earlier call of the same function made (names start with `SKY_`), returns a small
dict with what it built, and has its measured cost in the docstring (one H100, 3840 x 2160).
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

_warn = sys.modules['compose_warn'].printer('sky') if 'compose_warn' in sys.modules else print
P = 'SKY_'
R_EARTH = 6371000.0
R_MOON = 1737400.0
ASSETS = [os.environ.get('C2V_ASSETS', ''), '/home/c2v/assets']
# measured: a sun lamp of this strength makes a white card that faces it read 1.0, and the
# Nishita sky texture needs this world strength for its own sun to do the same at sea level with the sun overhead
SUN_UNIT = 3.14159
K_SKY = 0.02415
# what a white card facing up reads from the Nishita sky alone (no sun disc) at world strength K_SKY:
# {altitude_m: [(sun elevation in degrees, reading), ...]}   (measured; the sun itself adds up to 1.0 at sea level)
SKY_E = {0.0: [(-6, 3.8e-5), (-3, 0.00119), (0, 0.00843), (3, 0.0216), (8, 0.0382), (20, 0.0567), (45, 0.0695), (90, 0.0746)],
         3000.0: [(-6, 4.5e-5), (-3, 0.00137), (0, 0.00919), (3, 0.0188), (8, 0.0279), (20, 0.0353), (45, 0.0393), (90, 0.0411)],
         17000.0: [(-6, 4.6e-5), (-3, 0.00141), (0, 0.00411), (3, 0.00571), (8, 0.00661), (20, 0.00715), (45, 0.00742), (90, 0.00756)],
         40000.0: [(-6, 3.7e-5), (-3, 0.000334), (0, 0.00041), (3, 0.00041), (8, 0.00041), (20, 0.00042), (45, 0.00042), (90, 0.00042)]}


# ---------------------------------------------------------------- small tools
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
        _warn('sky.py warning: map %s is not in ~/assets/space: using the procedural stand-in' % name)
        return None
    try:
        im = bpy.data.images.load(p, check_existing=True)
        if colorspace:
            im.colorspace_settings.name = colorspace
        return im
    except Exception as e:
        _warn('sky.py warning: map %s could not be loaded (%s): using the procedural stand-in' % (name, e))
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


def _far_clip(scene, distance):
    for ob in bpy.data.objects:
        if ob.type == 'CAMERA':
            ob.data.clip_end = max(ob.data.clip_end, distance)


def _sun_lamp(scene, name, direction, strength, color, angle_deg=0.545):
    _drop(P + name, ('objects', 'lights'))
    ld = bpy.data.lights.new(P + name, 'SUN')
    ld.energy, ld.color, ld.angle = strength, color, math.radians(angle_deg)
    ob = bpy.data.objects.new(P + name, ld)
    ob.rotation_euler = Vector(direction).normalized().to_track_quat('Z', 'Y').to_euler()
    _collection(scene).objects.link(ob)
    return ob


def sun_direction(scene):
    """Unit vector towards the sun (or moon) lamp that a function of this module made, or None."""
    for name in ('SUN', 'MOONLIGHT'):
        ob = bpy.data.objects.get(P + name)
        if ob is not None:                       # from the rotation itself: matrix_world of a new object is not yet set
            return (ob.rotation_euler.to_matrix() @ Vector((0, 0, 1))).normalized()
    return None


# ---------------------------------------------------------------- node helpers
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


# ---------------------------------------------------------------- the sun through the air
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


# ---------------------------------------------------------------- daylight, dusk, night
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


def night(scene, moon_elevation_deg=35.0, moon_azimuth_deg=140.0, level=0.03, moon=1.0, sky_color=(0.30, 0.42, 1.0),
          glow=0.0, glow_color=(1.0, 0.55, 0.22), glow_azimuth_deg=0.0):
    """Night: a dark blue sky, moonlight with hard shadows, and (glow > 0) the dome of a town's light on the horizon.
    level   what a white card that faces the moon reads; three quarters of it come from the moon lamp
            `SKY_MOONLIGHT`, a quarter from the sky. 0.03 leaves lamps and windows as the brightest things; 0.1 is
            the "day for night" of a film.
    moon    scale of the moon lamp alone (0: an overcast or moonless night)
    glow    brightness of the horizon glow relative to the sky, strongest towards glow_azimuth_deg
    REPLACES the world. Add stars() afterwards. Cost: none worth measuring."""
    t = _layer(scene, 'sky', clear=True)
    tc = t.new('ShaderNodeTexCoord')
    s = t.sep(tc.outputs['Generated'])
    up = t.math('MAXIMUM', s[2], 0.0)
    # a little brighter near the horizon (air glow), and the town's dome
    horizon = t.math('POWER', t.math('SUBTRACT', 1.0, up, clamp=True), 4.0)
    col = t.mix(horizon, tuple(0.8 * x for x in sky_color), tuple(min(1.0, 1.5 * x) for x in sky_color))
    if glow > 0:
        g = _dir(0, glow_azimuth_deg)
        toward = t.ramp(t.vmath('DOT_PRODUCT', tc.outputs['Generated'], t.vec(g)), -0.6, 1.0, 0.15, 1.0)
        amount = t.math('MULTIPLY', t.math('POWER', t.math('SUBTRACT', 1.0, up, clamp=True), 9.0), toward)
        gc = t.new('ShaderNodeMix', data_type='RGBA', blend_type='ADD')
        t._put(gc, 0, t.math('MULTIPLY', amount, glow))
        t._put(gc, 6, col)
        gc.inputs[7].default_value = (*[4.0 * x for x in glow_color], 1.0)
        col = gc.outputs[2]
    lum = sum(y * x for y, x in zip(_Y, sky_color))
    _background(t, 'sky', col, 0.25 * level / max(lum, 1e-6))
    _chain(scene)
    _drop(P + 'SUN', ('objects', 'lights'))
    _drop(P + 'MOONLIGHT', ('objects', 'lights'))
    lamp = None
    if moon > 0 and moon_elevation_deg > 0:
        lamp = _sun_lamp(scene, 'MOONLIGHT', _dir(moon_elevation_deg, moon_azimuth_deg), SUN_UNIT * 0.75 * level * moon, (0.78, 0.86, 1.0))
    return dict(moon=lamp, sky_card=0.25 * level)


def storm(scene, level=0.18, flashes=(22, 71), flash_azimuth_deg=40.0, flash_strength=6.0, color=(0.62, 0.70, 0.80), seed=0):
    """Heavy overcast: light from the whole sky, three times as bright overhead as at the horizon, no sun; and
    lightning as keyframes: at each frame in `flashes` a hard light from flash_azimuth_deg jumps on for two frames,
    flickers once and is gone, and the cloud base lights up with it. level: what a white card facing up reads
    between flashes. REPLACES the world. Rain itself is geometry and belongs to the set. Cost: none worth measuring."""
    t = _layer(scene, 'sky', clear=True)
    tc = t.new('ShaderNodeTexCoord')
    s = t.sep(tc.outputs['Generated'])
    up = t.math('MAXIMUM', s[2], 0.0)
    n = t.noise(tc.outputs['Generated'], 2.2, 6.0, 0.6)
    shade = t.math('MULTIPLY', t.math('ADD', 0.35, t.math('MULTIPLY', up, 0.65)), t.ramp(n.outputs[0], 0.25, 0.8, 0.55, 1.25))
    col = t.new('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    col.inputs[0].default_value = 1.0
    col.inputs[6].default_value = (*color, 1.0)
    t.link(shade, col.inputs[7])
    lum = sum(y * x for y, x in zip(_Y, color))
    bg = _background(t, 'sky', col.outputs[2], level / max(lum * 0.72, 1e-6))
    _chain(scene)
    _drop(P + 'SUN', ('objects', 'lights'))
    _drop(P + 'MOONLIGHT', ('objects', 'lights'))
    _drop(P + 'FLASH', ('objects', 'lights'))
    lamp = None
    if flashes:
        rng = np.random.default_rng(seed)
        lamp = _sun_lamp(scene, 'FLASH', _dir(38, flash_azimuth_deg), 0.0, (0.80, 0.86, 1.0), angle_deg=3.0)
        base = float(bg.inputs[1].default_value)
        keys = [(1, 0.0)]
        for f in flashes:
            a = float(rng.uniform(0.6, 1.0))
            keys += [(f - 1, 0.0), (f, a), (f + 1, 0.25 * a), (f + 2, 0.8 * a), (f + 4, 0.1 * a), (f + 6, 0.0)]
        for f, a in keys:
            lamp.data.energy = SUN_UNIT * flash_strength * level * a
            lamp.data.keyframe_insert('energy', frame=f)
            bg.inputs[1].default_value = base * (1.0 + 2.5 * a)
            bg.inputs[1].keyframe_insert('default_value', frame=f)
        bg.inputs[1].default_value = base
        lamp.data.energy = 0.0
        for idb in (lamp.data, scene.world.node_tree):
            for fc in idb.animation_data.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = 'CONSTANT'
    return dict(flash=lamp, sky_card=level)


# ---------------------------------------------------------------- space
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


def stars(scene, strength=1.0, px=1.3, density=1.0, milky_way=1.0, seed=0, camera=None, tilt_deg=(62.0, 0.0, 33.0),
          use_map=True):
    """A star layer added on top of the world that is there (call it AFTER daylight / night / space_light / eclipse,
    which replace the world). Seen only by the camera and in reflections, so it adds no noise to the lighting.

    strength   1.0: the brightest stars read about 1.0, the bulk under 0.1. In sunlight a real camera sees no
               stars at all; if the set is sunlit and you want them, keep them faint (0.3 to 1), not a planetarium.
    px         radius of a star in pixels of the present camera and resolution (1.2 to 1.6 stays sharp without
               flicker when the camera moves). The size is fixed in the sky when you call this: call it per shot,
               after the lens is chosen.
    density    1.0: about 100,000 stars over the whole sky down to the faintest
    milky_way  brightness of the band of the galaxy: from `~/assets/space/stars_8k.exr` if that file exists
               (use_map), otherwise a procedural band; 0 switches it off
    tilt_deg   orientation of the sky (Euler angles)
    Cost: under 1 s per 4K frame. Returns dict(star_radius_deg, map)."""
    cam = camera or scene.camera
    fov = 0.69
    if cam is not None and cam.type == 'CAMERA':
        fov = cam.data.angle_x
    resx = scene.render.resolution_x
    theta = max(1e-5, px * fov / max(resx, 1))          # radians
    t = _layer(scene, 'stars')
    tc = t.new('ShaderNodeTexCoord')
    mp = t.new('ShaderNodeMapping', vector_type='POINT')
    mp.inputs['Rotation'].default_value = [math.radians(a) for a in tilt_deg]
    t.link(tc.outputs['Generated'], mp.inputs[0])
    v = t.vmath('NORMALIZE', mp.outputs[0])
    total = None
    theta0 = 2.1e-4
    for scale, keep, bright, power in ((90.0, 0.55, 1.0, 3.0), (230.0, 0.35, 0.22, 3.0), (540.0, 0.16, 0.06, 2.0)):
        vo = t.new('ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature='F1', distance='EUCLIDEAN')
        t.link(v, vo.inputs['Vector'])
        vo.inputs['Scale'].default_value = scale
        vo.inputs['Randomness'].default_value = 1.0
        if seed:
            off = t.vmath('ADD', v, t.vec((seed * 1.37, seed * 2.11, seed * 0.73)))
            t.link(off, vo.inputs['Vector'])
        r = theta * scale
        disc = t.math('POWER', t.math('SUBTRACT', 1.0, t.math('DIVIDE', vo.outputs['Distance'], r), clamp=True), 2.0)
        rnd = t.sep(vo.outputs['Color'])
        frac = min(1.0, keep * density * theta0 / theta)
        on = t.math('LESS_THAN', rnd[0], frac)
        mag = t.math('POWER', rnd[1], power)
        temp = t.new('ShaderNodeBlackbody')
        t.link(t.math('ADD', 2800.0, t.math('MULTIPLY', t.math('POWER', rnd[2], 1.6), 9500.0)), temp.inputs[0])
        amount = t.math('MULTIPLY', t.math('MULTIPLY', disc, on), t.math('MULTIPLY', t.math('ADD', mag, 0.06), bright * 4.0))
        layer = t.vmath('SCALE', temp.outputs[0], scale=amount)
        total = layer if total is None else t.vmath('ADD', total, layer)
    im = _image('stars_8k.exr') if (use_map and milky_way > 0) else None
    if milky_way > 0:
        if im is not None:
            env = t.new('ShaderNodeTexEnvironment')
            env.image = im
            t.link(v, env.inputs[0])
            total = t.vmath('ADD', total, t.vmath('SCALE', env.outputs[0], scale=0.3 * milky_way))
        else:
            s = t.sep(v)
            band = t.math('EXPONENT', t.math('MULTIPLY', t.math('POWER', t.math('DIVIDE', s[2], 0.16), 2.0), -1.0))
            n1 = t.noise(v, 3.5, 8.0, 0.62)
            n2 = t.noise(v, 9.0, 6.0, 0.7)
            clumps = t.math('MULTIPLY', t.ramp(n1.outputs[0], 0.35, 0.75), t.ramp(n2.outputs[0], 0.42, 0.62, 0.25, 1.0))
            amount = t.math('MULTIPLY', t.math('MULTIPLY', band, clumps), 0.035 * milky_way)
            total = t.vmath('ADD', total, t.vmath('SCALE', t.vec((0.78, 0.84, 1.0)), scale=amount))
    seen = _view_only(t)
    _background(t, 'stars', total, t.math('MULTIPLY', seen, strength))
    _chain(scene)
    return dict(star_radius_deg=math.degrees(theta), map=bool(im))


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


def earth(scene, altitude_m=400e3, lat_deg=10.0, lon_deg=20.0, heading_deg=60.0, nadir=(0, 0, -1), north=(0, 1, 0),
          sun_dir=None, ground_speed_m_s=7660.0, cloud_drift_deg_per_min=0.02, clouds=1.0, night_lights=1.0,
          atmosphere=1.0, scale=1.0, segments=384):
    """The Earth under the set, at true size (see "Scale" in the module text): a sphere of 6,371 km whose surface
    lies altitude_m below the origin in the direction `nadir`. Day map, night lights on the dark side, a cloud layer
    that casts shadows and drifts, a sea that glints, and the atmosphere as a thin blue line at the limb that is
    densest at the ground, fades out over 60 km and turns bright where you look towards the sun through it.

    altitude_m        400e3 for a low orbit (the limb then lies 20 degrees under the horizontal), 36e6 for the
                      geostationary ring (the whole disc, 17 degrees wide). Below about 50 km use daylight() with a
                      cloud_deck() or ocean() instead: from there the Earth is a horizon, not a globe.
    lat_deg, lon_deg  the place straight below the set; heading_deg: the compass direction of travel there
    north             the world direction that north at that place points to (projected); it fixes how the map is turned
    sun_dir           vector towards the sun; default: the lamp that space_light() made
    ground_speed_m_s  the Earth turns under the set as if the set flew this fast along `heading_deg` (7,660 m/s in a
                      low orbit: the ground slides 320 m per frame). 0 for a geostationary view.
    clouds, night_lights, atmosphere   strengths; 0 leaves the layer out
    scale             1.0 = true size. 0.001 builds a miniature 1,000 times smaller and closer (same picture from a
                      still camera, wrong as soon as the camera moves or the set should shade the ground).
    Maps: `earth_day_8k.jpg`, `earth_night_8k.jpg`, `earth_clouds_8k.jpg`, `earth_topo_8k.png`,
    `earth_water_8k.png` in `~/assets/space/`; each one that is missing is replaced by a procedural stand-in
    (continents from noise), which holds up only when the Earth is small or out of focus.
    The day side lights the set by itself (real bounce light): do not add earthshine to space_light() as well.
    Sets clip_end of all cameras to 1e9. Cost, measured: 27 s per 4K frame at 128 samples for globe, clouds,
    atmosphere, stars, moon and a small station together (an empty daylight scene on the same node: 17.5 s).
    Returns dict(root, surface, clouds, atmosphere, centre, limb_dip_deg)."""
    _drop(P + 'earth')
    col = _collection(scene)
    R = R_EARTH * scale
    up = (-Vector(nadir)).normalized()
    centre = -up * (R + altitude_m * scale)
    L = Vector(sun_dir).normalized() if sun_dir is not None else (sun_direction(scene) or Vector((0.45, -0.65, 0.6)).normalized())
    # orientation: the place (lat, lon) under the set, its north towards `north`
    la, lo = math.radians(lat_deg), math.radians(lon_deg)
    up_o = Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)))
    north_o = Vector((-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)))
    east_o = north_o.cross(up_o)
    n_w = Vector(north) - up * Vector(north).dot(up)
    if n_w.length < 1e-6:
        n_w = Vector((1, 0, 0)) - up * up.x
    n_w.normalize()
    e_w = n_w.cross(up)
    M = Matrix((e_w, n_w, up)).transposed() @ Matrix((east_o, north_o, up_o))
    root = bpy.data.objects.new(P + 'earth_root', None)
    root.location = centre
    root.rotation_mode = 'AXIS_ANGLE'
    h = math.radians(heading_deg)
    head = (n_w * math.cos(h) + e_w * math.sin(h)).normalized()
    axis = head.cross(up).normalized()
    root.rotation_axis_angle = (0.0, axis.x, axis.y, axis.z)
    col.objects.link(root)
    if ground_speed_m_s:
        _ramp(root, 'rotation_axis_angle', ground_speed_m_s / (R_EARTH + altitude_m) / 24.0, index=0)

    def child(name, radius, mat, shadow=True):
        ob = bpy.data.objects.new(P + 'earth_' + name, _sphere(P + 'earth_' + name, radius, segments, segments // 2))
        ob.parent = root
        ob.matrix_local = M.to_4x4()
        ob.data.materials.append(mat)
        ob.visible_shadow = shadow
        col.objects.link(ob)
        return ob

    # ---- the surface
    m = bpy.data.materials.new(P + 'earth_surface')
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = _T(m.node_tree, P + 'es_')
    g = _globe_vector(t)
    geo = t.new('ShaderNodeNewGeometry')
    sun = t.vec(L)
    ndl = t.vmath('DOT_PRODUCT', geo.outputs['Normal'], sun)
    day_im, night_im = _image('earth_day_8k.jpg'), _image('earth_night_8k.jpg') if night_lights > 0 else None
    water_im, topo_im = _image('earth_water_8k.png', 'Non-Color'), _image('earth_topo_8k.png', 'Non-Color')

    def env(im):
        n = t.new('ShaderNodeTexEnvironment')
        n.image = im
        t.link(g, n.inputs[0])
        return n.outputs[0]
    land_noise = t.noise(g, 2.3, 9.0, 0.58)
    land = t.ramp(land_noise.outputs[0], 0.52, 0.56)
    if day_im is not None:
        colr = env(day_im)
    else:
        s = t.sep(g)
        lat = t.math('ABSOLUTE', s[2])
        veg = t.noise(g, 6.0, 5.0, 0.6)
        ground = t.mix(t.ramp(veg.outputs[0], 0.35, 0.7), (0.05, 0.11, 0.03), (0.32, 0.24, 0.13))
        ground = t.mix(t.ramp(lat, 0.80, 0.93), ground, (0.85, 0.87, 0.9))
        colr = t.mix(land, (0.006, 0.022, 0.06), ground)
    water = env(water_im) if water_im is not None else (t.math('SUBTRACT', 1.0, land) if day_im is None else None)
    pb = t.new('ShaderNodeBsdfPrincipled')
    t.link(colr, pb.inputs['Base Color'])
    if water is not None:
        t.link(t.ramp(water, 0.3, 0.7, 0.92, 0.28), pb.inputs['Roughness'])
    else:                                            # no mask: the sea is the dark, blue part of the day map
        hsv = t.new('ShaderNodeSeparateColor', mode='HSV')
        t.link(colr, hsv.inputs[0])
        t.link(t.ramp(hsv.outputs[2], 0.02, 0.16, 0.30, 0.92), pb.inputs['Roughness'])
    if topo_im is not None:
        bump = t.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.35
        bump.inputs['Distance'].default_value = 12000.0 * scale
        t.link(env(topo_im), bump.inputs['Height'])
        t.link(bump.outputs[0], pb.inputs['Normal'])
    if night_lights > 0:
        dark = t.ramp(ndl, -0.22, -0.02, 1.0, 0.0)
        if night_im is not None:
            lights = env(night_im)
        else:
            towns = t.new('ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature='F1')
            t.link(g, towns.inputs['Vector'])
            towns.inputs['Scale'].default_value = 160.0
            pop = t.noise(g, 5.0, 6.0, 0.7)
            amount = t.math('MULTIPLY', t.math('MULTIPLY', t.ramp(towns.outputs['Distance'], 0.0, 0.22, 1.0, 0.0), t.ramp(pop.outputs[0], 0.52, 0.72)), land)
            lights = t.vmath('SCALE', t.vec((1.0, 0.72, 0.38)), scale=amount)
        t.link(lights, pb.inputs['Emission Color'])
        t.link(t.math('MULTIPLY', dark, 0.06 * night_lights), pb.inputs['Emission Strength'])
    out = t.new('ShaderNodeOutputMaterial')
    t.link(pb.outputs[0], out.inputs['Surface'])
    surface = child('surface', R, m)

    # ---- the clouds: a shell 8 km up that casts its shadows on the ground
    cl = None
    if clouds > 0:
        m = bpy.data.materials.new(P + 'earth_clouds')
        m.use_nodes = True
        m.node_tree.nodes.clear()
        t = _T(m.node_tree, P + 'ec_')
        g = _globe_vector(t)
        im = _image('earth_clouds_8k.jpg', 'Non-Color')
        if im is not None:
            n = t.new('ShaderNodeTexEnvironment')
            n.image = im
            t.link(g, n.inputs[0])
            cover = t.ramp(n.outputs[0], 0.08, 0.75)
        else:
            s = t.sep(g)
            stretch = t.xyz(s[0], s[1], t.math('MULTIPLY', s[2], 2.2))
            big = t.noise(stretch, 2.6, 10.0, 0.62)
            big.inputs['Distortion'].default_value = 1.4
            fine = t.noise(g, 22.0, 6.0, 0.6)
            cover = t.math('MULTIPLY', t.ramp(big.outputs[0], 0.47, 0.70), t.ramp(fine.outputs[0], 0.25, 0.7, 0.35, 1.0))
        pb = t.new('ShaderNodeBsdfPrincipled')
        pb.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
        pb.inputs['Roughness'].default_value = 1.0
        pb.inputs['Specular IOR Level'].default_value = 0.0
        t.link(t.math('MULTIPLY', cover, min(1.0, clouds)), pb.inputs['Alpha'])
        out = t.new('ShaderNodeOutputMaterial')
        t.link(pb.outputs[0], out.inputs['Surface'])
        cl = child('clouds', R + 8000.0 * scale, m)
        if cloud_drift_deg_per_min:
            cl.rotation_mode = 'XYZ'
            _ramp(cl, 'rotation_euler', math.radians(cloud_drift_deg_per_min) / (60.0 * 24.0), index=2)

    # ---- the atmosphere: a shell 60 km up that only adds light, by how low the line of sight passes
    at = None
    if atmosphere > 0:
        Hs = 11000.0 * scale
        m = bpy.data.materials.new(P + 'earth_atmosphere')
        m.use_nodes = True
        m.node_tree.nodes.clear()
        t = _T(m.node_tree, P + 'ea_')
        geo = t.new('ShaderNodeNewGeometry')
        sun = t.vec(L)
        rel = t.vmath('SUBTRACT', geo.outputs['Position'], t.vec(centre))
        b = t.vmath('LENGTH', t.vmath('CROSS_PRODUCT', rel, geo.outputs['Incoming']))       # how close the ray passes the centre
        above = t.math('EXPONENT', t.math('DIVIDE', t.math('SUBTRACT', R, b), Hs))          # exp(-(b-R)/H) for rays that miss
        mu = t.math('SQRT', t.math('MAXIMUM', t.math('SUBTRACT', 1.0, t.math('POWER', t.math('DIVIDE', b, R), 2.0)), 0.0))
        inside = t.math('DIVIDE', 0.05, t.math('ADD', mu, 0.05))                            # haze over the disc, thick at the edge
        hit = t.math('LESS_THAN', b, R)
        ndl_a = t.vmath('DOT_PRODUCT', geo.outputs['Normal'], sun)
        inside = t.math('MULTIPLY', inside, t.math('SUBTRACT', 1.0, t.math('MULTIPLY', hit, t.ramp(ndl_a, -0.05, 0.6, 0.75, 0.0))))
        amount = t.math('MINIMUM', above, inside)
        lit = t.ramp(ndl_a, -0.18, 0.15)
        toward = t.vmath('DOT_PRODUCT', t.vmath('SCALE', geo.outputs['Incoming'], scale=-1.0), sun)
        forward = t.math('ADD', 1.0, t.math('MULTIPLY', t.math('POWER', t.math('MAXIMUM', toward, 0.0), 10.0), 5.0))
        colr = t.mix(t.ramp(ndl_a, -0.16, 0.05), (1.0, 0.42, 0.16), (0.30, 0.56, 1.0))
        front = t.math('SUBTRACT', 1.0, geo.outputs['Backfacing'])
        seen = _view_only(t)
        em = t.new('ShaderNodeEmission')
        t.link(colr, em.inputs['Color'])
        k = t.math('MULTIPLY', t.math('MULTIPLY', amount, lit), t.math('MULTIPLY', forward, front))
        t.link(t.math('MULTIPLY', t.math('MULTIPLY', k, seen), 1.15 * atmosphere), em.inputs['Strength'])
        tr = t.new('ShaderNodeBsdfTransparent')
        add = t.new('ShaderNodeAddShader')
        t.link(tr.outputs[0], add.inputs[0])
        t.link(em.outputs[0], add.inputs[1])
        out = t.new('ShaderNodeOutputMaterial')
        t.link(add.outputs[0], out.inputs['Surface'])
        at = child('atmosphere', R + 60000.0 * scale, m, shadow=False)
    _far_clip(scene, 1e9)
    dip = math.degrees(math.acos(R_EARTH / (R_EARTH + altitude_m)))
    return dict(root=root, surface=surface, clouds=cl, atmosphere=at, centre=tuple(centre), limb_dip_deg=dip)


def moon(scene, direction=(0.3, 0.8, 0.5), distance_m=384.4e6, scale=1.0, sun_dir=None, turn_deg=0.0):
    """The Moon at true size and distance (0.52 degrees wide from the Earth) in `direction` from the set, lit by
    the scene's sun lamp, so its phase is right by itself. Map `moon_color_8k.jpg` (+ `moon_disp_4k.tif` as relief)
    from `~/assets/space/`, or a procedural stand-in (maria and craters from noise). scale > 1 is the old film
    trick of a moon that is too big; say so in your notes if you use it. Sets clip_end of all cameras to 1e9.
    Cost: none worth measuring. Returns the object."""
    _drop(P + 'moon')
    d = Vector(direction).normalized()
    R = R_MOON * scale
    ob = bpy.data.objects.new(P + 'moon', _sphere(P + 'moon', R, 192, 96))
    ob.location = d * distance_m
    ob.rotation_euler = (-d).to_track_quat('X', 'Z').to_euler()         # the map's longitude 0 faces the set
    ob.rotation_euler.rotate_axis('X', math.radians(turn_deg))
    m = bpy.data.materials.new(P + 'moon')
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = _T(m.node_tree, P + 'mo_')
    g = _globe_vector(t)
    pb = t.new('ShaderNodeBsdfPrincipled')
    pb.inputs['Roughness'].default_value = 1.0
    pb.inputs['Specular IOR Level'].default_value = 0.0
    im = _image('moon_color_8k.jpg')
    if im is not None:
        n = t.new('ShaderNodeTexEnvironment')
        n.image = im
        t.link(g, n.inputs[0])
        t.link(t.mix(0.0, n.outputs[0], (0, 0, 0)), pb.inputs['Base Color'])
        dm = _image('moon_disp_4k.tif', 'Non-Color')
        if dm is not None:
            n2 = t.new('ShaderNodeTexEnvironment')
            n2.image = dm
            t.link(g, n2.inputs[0])
            bump = t.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value = 0.6
            bump.inputs['Distance'].default_value = 20000.0 * scale
            t.link(n2.outputs[0], bump.inputs['Height'])
            t.link(bump.outputs[0], pb.inputs['Normal'])
    else:
        maria = t.noise(g, 1.6, 6.0, 0.6)
        cr = t.new('ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature='F1')
        t.link(g, cr.inputs['Vector'])
        cr.inputs['Scale'].default_value = 14.0
        fine = t.noise(g, 30.0, 8.0, 0.65)
        base = t.mix(t.ramp(maria.outputs[0], 0.45, 0.62), (0.05, 0.05, 0.052), (0.17, 0.165, 0.155))
        base = t.mix(t.math('MULTIPLY', t.ramp(cr.outputs['Distance'], 0.05, 0.3, 1.0, 0.0), 0.5), base, (0.25, 0.25, 0.24))
        t.link(t.mix(t.ramp(fine.outputs[0], 0.3, 0.7, 0.0, 0.25), base, (0.03, 0.03, 0.03)), pb.inputs['Base Color'])
        bump = t.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.5
        bump.inputs['Distance'].default_value = 30000.0 * scale
        t.link(t.math('ADD', cr.outputs['Distance'], fine.outputs[0]), bump.inputs['Height'])
        t.link(bump.outputs[0], pb.inputs['Normal'])
    out = t.new('ShaderNodeOutputMaterial')
    t.link(pb.outputs[0], out.inputs['Surface'])
    ob.data.materials.append(m)
    _collection(scene).objects.link(ob)
    _far_clip(scene, 1e9)
    return ob


# ---------------------------------------------------------------- eclipse
def eclipse(scene, sun_elevation_deg=58.0, sun_azimuth_deg=200.0, level=0.02, corona=1.0, glow=1.0,
            glow_color=(1.0, 0.50, 0.14), sky_color=(0.10, 0.16, 0.42), streamers=0.7, seed=0, bead=0.0, bead_angle_deg=40.0,
            far_sun=0.0):
    """Totality of a solar eclipse: the black disc of the Moon with the corona around it, a sky as dark as deep
    twilight, and all around the horizon the orange glow of the places outside the shadow. REPLACES the world; there
    is no sun lamp (inside the shadow the light is the horizon glow, soft and from everywhere low). Add stars()
    afterwards with a low strength for the planets and bright stars a camera catches.

    level      what a white card facing up reads (0.02: the set and the cloud under it are dark shapes, the
               horizon glow and the corona are the bright things; 0.05 opens the shadows)
    corona     brightness of the corona (1.0: its inner part clips to white, the streamers reach three to four
               solar radii); streamers 0..1: how uneven it is (0 a plain halo)
    glow       strength of the horizon glow: a narrow orange band, brightest in the first 3 degrees and gone by
               12 (at level 0.02 its peak reads about 0.6, the brightest thing in a wide shot after the corona)
    bead       0..1: a "diamond ring", one point of the sun's edge returning at bead_angle_deg on the disc; at 1 it
               lights the set a little from the sun's direction (a lamp `SKY_SUN` is then made)
    far_sun    > 0 makes the sun lamp `SKY_SUN` for the country OUTSIDE the shadow, this strong (0.8: sunlit cloud
               far away reads a little under white). Use it only together with umbra(), which keeps it off the set
               and off everything else inside the shadow.
    From high up (the stratosphere) combine it with cloud_deck() and umbra(): the clouds beyond the shadow's edge
    stay sunlit and make the bright ring at the horizon for real.
    The sun's disc is 0.53 degrees wide: with a 50 mm lens at 4K it is 57 pixels, with 200 mm 228. Frame it long.
    Cost: none worth measuring. Returns dict(sun_dir, sky_card)."""
    t = _layer(scene, 'sky', clear=True)
    tc = t.new('ShaderNodeTexCoord')
    v = tc.outputs['Generated']
    s = t.sep(v)
    up = t.math('MAXIMUM', s[2], 0.0)
    L = _dir(sun_elevation_deg, sun_azimuth_deg)
    # the sky: dark, a little lighter low down, and the glow all around the horizon
    low = t.math('EXPONENT', t.math('MULTIPLY', up, -22.0))
    lower = t.math('EXPONENT', t.math('MULTIPLY', up, -2.2))
    base = t.vmath('SCALE', t.vec(sky_color), scale=t.math('ADD', 0.30, t.math('MULTIPLY', lower, 0.4)))
    n = t.noise(t.xyz(s[0], s[1], 0.0), 1.2, 2.0, 0.5)
    uneven = t.ramp(n.outputs[0], 0.3, 0.7, 0.85, 1.15)
    glowc = t.vmath('SCALE', t.vec(glow_color), scale=t.math('MULTIPLY', t.math('MULTIPLY', low, uneven), 2.0 * glow))
    sky = t.vmath('ADD', base, glowc)
    # the corona: radius in solar radii around the sun's direction
    sunv = t.vec(L)
    cosang = t.vmath('DOT_PRODUCT', v, sunv)
    ang = t.math('ARCCOSINE', t.math('MINIMUM', cosang, 1.0))
    r = t.math('DIVIDE', ang, math.radians(0.2665))
    ref = Vector((0, 0, 1)) if abs(L.z) < 0.95 else Vector((1, 0, 0))
    u_ax = L.cross(ref).normalized()
    v_ax = L.cross(u_ax).normalized()
    phi = t.math('ARCTAN2', t.vmath('DOT_PRODUCT', v, t.vec(v_ax)), t.vmath('DOT_PRODUCT', v, t.vec(u_ax)))
    ring = t.xyz(t.math('COSINE', phi), t.math('SINE', phi), float(seed) * 3.1)
    st = t.noise(ring, 1.4, 4.0, 0.6)
    fine = t.noise(t.xyz(t.math('MULTIPLY', t.math('COSINE', phi), 9.0), t.math('MULTIPLY', t.math('SINE', phi), 9.0), r), 1.0, 5.0, 0.7)
    reach = t.math('ADD', 1.0 - streamers, t.math('MULTIPLY', t.ramp(st.outputs[0], 0.3, 0.72), 2.0 * streamers))
    fall = t.math('POWER', t.math('MAXIMUM', r, 1.0), t.math('SUBTRACT', -1.6, t.math('DIVIDE', 2.6, t.math('ADD', reach, 0.35))))
    rays = t.ramp(fine.outputs[0], 0.25, 0.75, 0.72, 1.18)
    outside = t.math('GREATER_THAN', r, 1.035)
    cor = t.math('MULTIPLY', t.math('MULTIPLY', fall, rays), t.math('MULTIPLY', outside, 26.0 * corona))
    corc = t.vmath('SCALE', t.vec((0.93, 0.96, 1.0)), scale=cor)
    disc = t.math('LESS_THAN', r, 1.035)                               # the Moon: black, and it hides the sky behind it
    total = t.vmath('ADD', t.vmath('SCALE', sky, scale=t.math('SUBTRACT', 1.0, disc)), corc)
    if bead > 0:
        ba = math.radians(bead_angle_deg)
        bd = (L + (u_ax * math.cos(ba) + v_ax * math.sin(ba)) * math.radians(0.2665) * 1.02).normalized()
        bang = t.math('ARCCOSINE', t.math('MINIMUM', t.vmath('DOT_PRODUCT', v, t.vec(bd)), 1.0))
        br = t.math('DIVIDE', bang, math.radians(0.2665))
        spot = t.math('MULTIPLY', t.math('EXPONENT', t.math('MULTIPLY', t.math('POWER', t.math('DIVIDE', br, 0.07), 2.0), -1.0)), 4000.0 * bead)
        halo = t.math('MULTIPLY', t.math('POWER', t.math('ADD', br, 0.05), -2.2), 0.6 * bead)
        total = t.vmath('ADD', total, t.vmath('SCALE', t.vec((1.0, 0.98, 0.95)), scale=t.math('ADD', spot, halo)))
    seen = _view_only(t)
    # the sky lights the scene; the corona and bead are for the camera and reflections only
    lit = t.vmath('ADD', t.vmath('SCALE', sky, scale=t.math('SUBTRACT', 1.0, seen)), t.vmath('SCALE', total, scale=seen))
    # what a card facing up collects: 2 * integral of L(u) u du over u = sin(elevation)
    lum = sum(y * x for y, x in zip(_Y, sky_color)) * 0.407 + 0.00826 * glow * sum(y * x for y, x in zip(_Y, glow_color))
    _background(t, 'sky', lit, level / max(lum, 1e-6))
    _chain(scene)
    _drop(P + 'SUN', ('objects', 'lights'))
    _drop(P + 'MOONLIGHT', ('objects', 'lights'))
    lamp = None
    if bead > 0 or far_sun > 0:
        sstr, sc = sun_color(sun_elevation_deg)
        lamp = _sun_lamp(scene, 'SUN', L, SUN_UNIT * (far_sun if far_sun > 0 else level * 4.0 * bead), sc)
    return dict(sun_dir=tuple(L), sky_card=level, sun=lamp)


def umbra(scene, center=(0.0, 0.0, 0.0), radius_m=120e3, edge=0.6, sun_dir=None, height_m=300e3, darkness=1.0):
    """The Moon's shadow on whatever lies below (a cloud deck, the sea, the ground): a disc `height_m` up the line
    from `center` to the sun that blocks the SUN LAMP only: the camera, reflections and sky light pass through it. Its
    middle is opaque, its outer `edge` share fades out (the penumbra), so the patch on the ground has a soft rim
    and stretches by itself when the sun is low.

    center     the point on the ground or deck in the middle of the shadow (put the set inside it for totality)
    radius_m   radius of the dark patch across the sun's direction (the 1973 eclipse over Africa: about 125 km)
    darkness   1.0 blocks the sun fully in the middle
    Use it with daylight() for the partial phases and for the far country outside the shadow, or with eclipse()
    plus a sun lamp of your own for the lit clouds at the horizon. Needs a sun lamp to act on. Cost: none.
    Returns the disc object."""
    _drop(P + 'umbra')
    L = Vector(sun_dir).normalized() if sun_dir is not None else (sun_direction(scene) or Vector((0, 0, 1)))
    R = radius_m * (1.0 + edge)
    n = 96
    verts = [(0.0, 0.0, 0.0)] + [(R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n), 0.0) for i in range(n)]
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    me = bpy.data.meshes.new(P + 'umbra')
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(P + 'umbra', me)
    ob.location = Vector(center) + L * height_m
    ob.rotation_euler = L.to_track_quat('Z', 'Y').to_euler()
    m = bpy.data.materials.new(P + 'umbra')
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = _T(m.node_tree, P + 'um_')
    tc = t.new('ShaderNodeTexCoord')
    r = t.vmath('LENGTH', tc.outputs['Object'])
    clear = t.ramp(r, radius_m * (1.0 - 0.25 * edge), R, 1.0 - darkness, 1.0)
    tr = t.new('ShaderNodeBsdfTransparent')
    t.link(t.xyz(clear, clear, clear), tr.inputs['Color'])
    out = t.new('ShaderNodeOutputMaterial')
    t.link(tr.outputs[0], out.inputs['Surface'])
    me.materials.append(m)
    ob.visible_camera = ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    ob.visible_shadow = True
    _collection(scene).objects.link(ob)
    _far_clip(scene, 1e9)
    return ob


# ---------------------------------------------------------------- clouds
def _polar_grid(name, r_in, r_out, segments=360, ratio=1.035, square=None, drop_radius=None):
    """A flat ring grid around the origin whose cells grow with distance. square=a: the inner edge is the square
    of half-size a instead of a circle. drop_radius: the Earth's radius, to bend the grid down with the curvature."""
    th = np.linspace(0, 2 * np.pi, segments, endpoint=False)
    c, s = np.cos(th), np.sin(th)
    inner = np.full(segments, float(r_in)) if square is None else square / np.maximum(np.abs(c), np.abs(s))
    k = int(math.ceil(math.log(r_out / float(inner.min())) / math.log(ratio))) + 1
    rows = []
    for j in range(k):
        r = np.minimum(inner * ratio ** j, r_out * inner / inner.min())
        z = -(r * r) / (2.0 * drop_radius) if drop_radius else np.zeros(segments)
        rows.append(np.stack([r * c, r * s, z], 1))
    v = np.concatenate(rows)
    faces = []
    for j in range(k - 1):
        a, b = j * segments, (j + 1) * segments
        for i in range(segments):
            n = (i + 1) % segments
            faces.append((a + i, a + n, b + n, b + i))
    if square is None and r_in > 0:
        pass
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return me


def _disc_grid(name, r_out, segments=360, ratio=1.035, r0=None, drop_radius=None):
    """A full disc: a small fan in the middle, then rings that grow with distance."""
    r0 = r0 or r_out / 2000.0
    me = _polar_grid(name + '_tmp', r0, r_out, segments, ratio, drop_radius=drop_radius)
    verts = [tuple(v.co) for v in me.vertices]
    faces = [tuple(p.vertices) for p in me.polygons]
    bpy.data.meshes.remove(me)
    c = len(verts)
    verts.append((0.0, 0.0, 0.0))
    faces += [(c, i, (i + 1) % segments) for i in range(segments)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return me


def _gn(name):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    t = _T(ng, name + '_')
    return ng, t, t.new('NodeGroupInput'), t.new('NodeGroupOutput')


def cloud_deck(scene, top_z=-7000.0, relief_m=1300.0, feature_m=5000.0, coverage=1.0, extent_m=450e3, center=(0.0, 0.0),
               drift_m_s=(12.0, 4.0), seed=0, kind='shell', altitude_m=None, visibility_m=260e3, thickness_m=1500.0,
               volume_extent_m=20e3, density=0.006, color=(0.93, 0.94, 0.96), name='deck'):
    """A layer of cloud around the set, seen from above (a sea of clouds under an aircraft) or from below (a lid).

    kind='shell'   a displaced, shaded surface: billows of `relief_m` height and `feature_m` width with finer ones
                   on top, valleys in shade, holes where coverage < 1, out to `extent_m` and bent down with the
                   Earth's curvature (so the horizon is where it belongs: 4 degrees under the horizontal from 17 km).
                   It fades into the horizon's colour over `visibility_m`. This is the right choice whenever the
                   cloud is more than about 2 km from the camera; it costs next to nothing.
    kind='volume'  real cloud in a box of 2 x `volume_extent_m` around `center`, `thickness_m` deep under top_z,
                   for a camera that flies close over it or through its edge; beyond the box the shell continues.
                   Measured: 11 s more per 4K frame at 128 samples for 10 km x 10 km x 0.9 km (28.3 s against
                   17.5 s). `density` is its extinction per metre (0.006: soft and bright; 0.02: harder tops that
                   want more volume bounces).
    top_z          world height of the cloud tops (the set is at the origin: -7000 puts them 7 km below it)
    coverage       1.0 closed deck, 0.6 broken cloud with holes to whatever is below
    drift_m_s      the pattern moves this fast (it reads Scene Time, so it moves on the farm)
    altitude_m     height of the ORIGIN above sea level; needed for the curvature (default: taken from -top_z + 9 km)
    For a lid seen from below pass a positive top_z and look up: the same shell, flat grey from below (light it by
    the sky; add storm() for the mood).
    Cost of the shell: about 1 s per 4K frame on top of the sky. Returns dict(shell, volume)."""
    _drop(P + name)
    col = _collection(scene)
    alt = altitude_m if altitude_m is not None else max(0.0, -top_z) + 9000.0
    rad = R_EARTH + max(0.0, alt + top_z)
    me = _disc_grid(P + name + '_shell', extent_m, segments=400, ratio=1.03, r0=max(40.0, feature_m / 40.0), drop_radius=rad)
    ob = bpy.data.objects.new(P + name + '_shell', me)
    ob.location = (center[0], center[1], top_z - relief_m)
    col.objects.link(ob)
    # ---- geometry nodes: billows that drift
    ng, t, gin, gout = _gn(P + name + '_gn')
    pos = t.new('GeometryNodeInputPosition')
    time = t.new('GeometryNodeInputSceneTime')
    sp = t.sep(pos.outputs[0])
    flat = t.xyz(t.math('ADD', sp[0], t.math('MULTIPLY', time.outputs['Seconds'], -drift_m_s[0])),
                 t.math('ADD', sp[1], t.math('MULTIPLY', time.outputs['Seconds'], -drift_m_s[1])), float(seed) * 977.0)
    big = t.noise(flat, 1.0 / (feature_m * 4.0), 3.0, 0.5)
    mid = t.noise(flat, 1.0 / feature_m, 7.0, 0.55)
    mid.inputs['Distortion'].default_value = 0.6
    small = t.noise(flat, 3.2 / feature_m, 4.0, 0.6)
    h = t.math('ADD', t.math('MULTIPLY', t.math('POWER', t.ramp(mid.outputs[0], 0.25, 0.85, 0.0, 1.0, smooth=False), 1.4), 0.7),
               t.math('ADD', t.math('MULTIPLY', big.outputs[0], 0.45), t.math('MULTIPLY', small.outputs[0], 0.22)))
    cover = t.ramp(t.math('ADD', t.math('MULTIPLY', big.outputs[0], 0.6), t.math('MULTIPLY', mid.outputs[0], 0.4)),
                   0.5 + (0.5 - coverage) * 0.45 - 0.03, 0.5 + (0.5 - coverage) * 0.45 + 0.03) if coverage < 0.999 else None
    setp = t.new('GeometryNodeSetPosition')
    t.link(gin.outputs[0], setp.inputs['Geometry'])
    t.link(t.xyz(0.0, 0.0, t.math('MULTIPLY', h, relief_m)), setp.inputs['Offset'])
    st = t.new('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT')
    st.inputs['Name'].default_value = 'sky_h'
    t.link(setp.outputs[0], st.inputs['Geometry'])
    t.link(h, st.inputs['Value'])
    last = st
    if cover is not None:
        st2 = t.new('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT')
        st2.inputs['Name'].default_value = 'sky_cover'
        t.link(st.outputs[0], st2.inputs['Geometry'])
        t.link(cover, st2.inputs['Value'])
        last = st2
    t.link(last.outputs[0], gout.inputs[0])
    mod = ob.modifiers.new(P + name, 'NODES')
    mod.node_group = ng
    # ---- material
    m = bpy.data.materials.new(P + name + '_shell')
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = _T(m.node_tree, P + 'cd_')
    att = t.new('ShaderNodeAttribute', attribute_name='sky_h')
    geo = t.new('ShaderNodeNewGeometry')
    fine = t.noise(geo.outputs['Position'], 1.0 / (feature_m * 0.3), 5.0, 0.55)
    valley = t.ramp(att.outputs['Fac'], 0.32, 0.85, 0.12, 1.0)
    shade = t.math('MULTIPLY', valley, t.ramp(fine.outputs[0], 0.3, 0.7, 0.9, 1.03))
    if cover is not None:                             # the rims of the holes are thin: darker and bluer
        rim = t.new('ShaderNodeAttribute', attribute_name='sky_cover')
        shade = t.math('MULTIPLY', shade, t.ramp(rim.outputs['Fac'], 0.35, 1.0, 0.45, 1.0))
    base = t.mix(shade, tuple(0.55 * x for x in (0.72, 0.80, 1.0)), color)
    pb = t.new('ShaderNodeBsdfPrincipled')
    t.link(base, pb.inputs['Base Color'])
    pb.inputs['Roughness'].default_value = 1.0
    pb.inputs['Specular IOR Level'].default_value = 0.0
    pb.inputs['Sheen Weight'].default_value = 0.35
    pb.inputs['Sheen Roughness'].default_value = 0.9
    pb.inputs['Subsurface Weight'].default_value = 0.0
    bump = t.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.3
    bump.inputs['Distance'].default_value = feature_m * 0.03
    t.link(fine.outputs[0], bump.inputs['Height'])
    t.link(bump.outputs[0], pb.inputs['Normal'])
    cam = t.new('ShaderNodeCameraData')
    gone = t.math('SUBTRACT', 1.0, t.math('EXPONENT', t.math('DIVIDE', cam.outputs['View Distance'], -visibility_m)))
    lp = t.new('ShaderNodeLightPath')
    gone = t.math('MULTIPLY', gone, lp.outputs['Is Camera Ray'])
    if cover is not None:
        hole = t.new('ShaderNodeAttribute', attribute_name='sky_cover')
        gone = t.math('MAXIMUM', gone, t.math('SUBTRACT', 1.0, hole.outputs['Fac']))
    tr = t.new('ShaderNodeBsdfTransparent')
    mixs = t.new('ShaderNodeMixShader')
    t.link(gone, mixs.inputs[0])
    t.link(pb.outputs[0], mixs.inputs[1])
    t.link(tr.outputs[0], mixs.inputs[2])
    out = t.new('ShaderNodeOutputMaterial')
    t.link(mixs.outputs[0], out.inputs['Surface'])
    me.materials.append(m)
    vol = None
    if kind == 'volume':
        vol = _cloud_box(scene, P + name + '_volume', (center[0], center[1], top_z - thickness_m / 2.0),
                         (volume_extent_m, volume_extent_m, thickness_m / 2.0), feature_m * 0.5, density, drift_m_s, seed,
                         coverage=coverage, slab=True)
    _far_clip(scene, 1e9)
    return dict(shell=ob, volume=vol)


def _cloud_box(scene, name, location, half, feature_m, density, drift_m_s, seed, coverage=0.6, slab=False):
    """A box filled with cloud: density from noise in world space, rounded off towards the box's faces."""
    hx, hy, hz = half
    v = [(sx * hx, sy * hy, sz * hz) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]     # normals point outward
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    _collection(scene).objects.link(ob)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = _T(m.node_tree, name + '_')
    tc = t.new('ShaderNodeTexCoord')
    geo = t.new('ShaderNodeNewGeometry')
    o = t.sep(tc.outputs['Object'])
    # the shape: 1 in the middle, 0 at the faces; a slab keeps its full width and is round only in height
    nz = t.math('DIVIDE', o[2], hz)
    if slab:
        # full from the base up to a little under the middle, then falling to below zero at the top face, so the
        # noise (not the box) decides how high each tower reaches
        shape = t.math('MULTIPLY', t.ramp(nz, -1.0, -0.8, 0.0, 1.0), t.ramp(nz, -0.2, 1.0, 1.0, -0.3))
        edge = t.math('MINIMUM', t.ramp(t.math('ABSOLUTE', t.math('DIVIDE', o[0], hx)), 0.8, 1.0, 1.0, 0.0),
                      t.ramp(t.math('ABSOLUTE', t.math('DIVIDE', o[1], hy)), 0.8, 1.0, 1.0, 0.0))
        shape = t.math('MULTIPLY', shape, edge)
    else:
        rr = t.vmath('LENGTH', t.xyz(t.math('DIVIDE', o[0], hx), t.math('DIVIDE', o[1], hy), t.math('MULTIPLY', t.math('ADD', nz, 0.35), 0.9)))
        shape = t.math('MULTIPLY', t.ramp(rr, 0.25, 1.0, 1.0, 0.0), t.ramp(nz, -1.0, -0.75, 0.0, 1.0))   # a flat base
    w = t.new('ShaderNodeValue')
    w.outputs[0].default_value = 0.0
    wind = t.vmath('ADD', geo.outputs['Position'], t.xyz(t.math('MULTIPLY', w.outputs[0], -drift_m_s[0]), t.math('MULTIPLY', w.outputs[0], -drift_m_s[1]), float(seed) * 531.0))
    big = t.noise(wind, 1.0 / feature_m, 4.0, 0.5)
    fine = t.noise(wind, 1.0 / (feature_m * 0.13), 3.0, 0.6)
    vo = t.new('ShaderNodeTexVoronoi')                     # round billows: bright in the middle of each cell
    vo.voronoi_dimensions = '3D'
    vo.feature = 'F1'
    vo.inputs['Scale'].default_value = 1.0 / (feature_m * 0.42)
    t.link(t.vmath('ADD', wind, t.vmath('SCALE', t.vmath('SUBTRACT', fine.outputs['Color'], t.vec((0.5, 0.5, 0.5))), scale=feature_m * 0.16)), vo.inputs['Vector'])
    bil = t.math('SUBTRACT', 1.0, t.math('MULTIPLY', vo.outputs['Distance'], 1.15), clamp=True)
    field = t.math('ADD', t.math('ADD', t.math('MULTIPLY', big.outputs[0], 0.50), t.math('MULTIPLY', bil, 0.36)), t.math('MULTIPLY', fine.outputs[0], 0.14))
    if slab:
        thr = 0.65 if coverage >= 0.95 else 1.5 + (0.5 - coverage) * 0.32
        d = t.ramp(t.math('SUBTRACT', t.math('ADD', field, shape), thr), 0.0, 0.07)
    else:
        thr = 1.02 - 0.6 * coverage
        d = t.ramp(t.math('SUBTRACT', t.math('ADD', field, t.math('MULTIPLY', shape, 0.55)), thr), 0.0, 0.05)
        d = t.math('MULTIPLY', d, t.ramp(shape, 0.04, 0.3))           # no loose crumbs far from the body
    pv = t.new('ShaderNodeVolumePrincipled')
    pv.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    pv.inputs['Anisotropy'].default_value = 0.3
    t.link(t.math('MULTIPLY', d, density), pv.inputs['Density'])
    out = t.new('ShaderNodeOutputMaterial')
    t.link(pv.outputs[0], out.inputs['Volume'])
    me.materials.append(m)
    if drift_m_s[0] or drift_m_s[1]:
        _ramp(w.outputs[0], 'default_value', 1.0 / 24.0)            # seconds, as a keyframed value in the material
    for key, val in (('volume_step_rate', 1.0), ('homogeneous_volume', False)):
        if hasattr(m.cycles, key):
            setattr(m.cycles, key, val)
    scene.cycles.volume_bounces = max(scene.cycles.volume_bounces, 8)
    scene.cycles.volume_max_steps = max(64, min(scene.cycles.volume_max_steps, 256))
    return ob


def cumulus(scene, count=10, area=((-6000.0, 2000.0), (6000.0, 14000.0)), base_z=-800.0, size_m=(900.0, 2600.0),
            density=0.02, drift_m_s=(6.0, 2.0), seed=0, name='cumulus'):
    """Separate clouds as real volumes: `count` of them spread over the ground rectangle `area` ((x0, y0), (x1, y1)),
    flat bases at base_z, widths from size_m[0] to size_m[1] and about 0.6 times as tall. Each is one box with a
    density from noise (so they differ), soft at the edges; they move with drift_m_s as a whole.

    density   extinction per metre. 0.02 gives a lit side and a grey base with 8 volume bounces; 0.008 soft thin
              cloud with no shading of its own; 0.05 the hard cauliflower of a summer afternoon, which wants 16
              bounces or its shadow side goes dark grey.
    Keep clouds away from the camera by at least their own width, and never put the camera inside one (the frame
    time goes up several times). For clouds farther than about 15 km use cloud_deck(coverage=0.5): at that distance
    nobody sees the difference. Sets scene.cycles.volume_bounces to at least 8.
    Cost, measured: 7 clouds at the defaults add 23 s to a 4K frame at 128 samples (41 s against 17.5 s; at density
    0.008 and 6 bounces 11 s): the dearest thing in this module. Returns the list of objects."""
    _drop(P + name)
    rng = np.random.default_rng(seed)
    (x0, y0), (x1, y1) = area
    made = []
    for i in range(count):
        wdt = float(rng.uniform(size_m[0], size_m[1]))
        hgt = wdt * float(rng.uniform(0.45, 0.75))
        loc = (float(rng.uniform(x0, x1)), float(rng.uniform(y0, y1)), base_z + hgt / 2.0)
        ob = _cloud_box(scene, '%s%s_%02d' % (P, name, i), loc, (wdt / 2.0, wdt / 2.0 * float(rng.uniform(0.7, 1.0)), hgt / 2.0),
                        wdt * 0.45, density, (0.0, 0.0), seed * 100 + i, coverage=0.62)
        ob.rotation_euler[2] = float(rng.uniform(0, math.pi))
        if drift_m_s[0] or drift_m_s[1]:
            _ramp(ob, 'location', drift_m_s[0] / 24.0, index=0)
            _ramp(ob, 'location', drift_m_s[1] / 24.0, index=1)
        made.append(ob)
    _far_clip(scene, 1e6)
    return made


# ---------------------------------------------------------------- sea
def _sea_material(name, storm, wind_dir, crest_m, level_z, far=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    t = _T(m.node_tree, name + '_')
    geo = t.new('ShaderNodeNewGeometry')
    deep = (0.010, 0.030, 0.034) if storm else (0.006, 0.030, 0.050)
    crest = (0.035, 0.105, 0.095) if storm else (0.020, 0.120, 0.130)
    pb = t.new('ShaderNodeBsdfPrincipled')
    pb.inputs['Roughness'].default_value = 0.11 if storm else 0.07
    pb.inputs['IOR'].default_value = 1.333
    z = t.sep(geo.outputs['Position'])[2]
    colr = t.mix(t.ramp(z, level_z + 0.15 * crest_m, level_z + 1.1 * crest_m), deep, crest)
    # small waves that the mesh does not carry: two layers of ripples that run with the wind
    w = t.new('ShaderNodeValue')
    w.outputs[0].default_value = 0.0
    _ramp(w.outputs[0], 'default_value', 1.0 / 24.0)
    wd = Vector((wind_dir[0], wind_dir[1], 0.0)).normalized()
    side = Vector((-wd.y, wd.x, 0.0))
    p = geo.outputs['Position']
    along = t.vmath('DOT_PRODUCT', p, t.vec(wd))
    across = t.vmath('DOT_PRODUCT', p, t.vec(side))
    h = None
    for size, speed, amp, stretch in ((2.6, 1.9, 1.0, 2.5), (0.55, 0.9, 0.45, 1.6), (9.0 if far else 0.14, 3.2 if far else 0.4, 1.6 if far else 0.2, 3.0)):
        v = t.xyz(t.math('DIVIDE', t.math('SUBTRACT', along, t.math('MULTIPLY', w.outputs[0], speed)), size),
                  t.math('DIVIDE', across, size * stretch), t.math('MULTIPLY', w.outputs[0], 0.35 / size))
        n = t.noise(v, 1.0, 3.0, 0.55)
        part = t.math('MULTIPLY', n.outputs[0], amp * size)
        h = part if h is None else t.math('ADD', h, part)
    bump = t.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = (0.22 if storm else 0.12) * (3.0 if far else 1.0)
    t.link(h, bump.inputs['Height'])
    t.link(bump.outputs[0], pb.inputs['Normal'])
    if not far:
        foam = t.new('ShaderNodeAttribute', attribute_name='foam')
        patch = t.noise(p, 1.6, 6.0, 0.7)
        f = t.math('MULTIPLY', t.ramp(foam.outputs['Fac'], 0.35, 1.0), t.ramp(patch.outputs[0], 0.34, 0.66, 0.1, 1.0), clamp=True)
        colr = t.mix(f, colr, (0.78, 0.82, 0.82))
        t.link(t.ramp(f, 0.0, 1.0, 0.11 if storm else 0.07, 0.6, smooth=False), pb.inputs['Roughness'])
    t.link(colr, pb.inputs['Base Color'])
    out = t.new('ShaderNodeOutputMaterial')
    t.link(pb.outputs[0], out.inputs['Surface'])
    return m


def ocean(scene, size_m=300.0, level_z=0.0, wind_m_s=9.0, wind_azimuth_deg=250.0, wave_scale=1.0, choppiness=1.0,
          foam=0.5, storm=False, resolution=18, repeat=3, far_m=40e3, center=(0.0, 0.0), time_scale=1.0, seed=0,
          altitude_m=0.0, name='sea'):
    """An animated sea around the set with its horizon. Near the set it is real geometry (Blender's Ocean modifier,
    whose time is keyframed, so the farm animates it without Python): tiles of `size_m`, `repeat` x `repeat` of them.
    Beyond the tiles a flat ring carries the same water with animated ripples out to `far_m`, bent with the Earth's
    curvature, so the horizon is sharp and where it belongs.

    wind_m_s         4 a light breeze, 9 a fresh one with white caps, 18 and more a gale (storm=True sets 20 if you
                     leave the default, with taller, steeper waves, more foam and darker, greener water)
    wind_azimuth_deg where the waves run TO (compass)
    wave_scale       height multiplier (1.0: about 0.7 m significant height at 9 m/s, 4 m in a storm)
    choppiness       1.0 pointed crests; over 1.6 they fold over and tear
    foam             0..1 white caps on the crests (a vertex colour written by the modifier)
    resolution       grid of the modifier; 18 gives cells of about 1 m on a 300 m tile; put the camera within
                     the tiles and keep it at least a few metres above the water
    level_z          world height of the still water
    The water is opaque on purpose: open sea is a mirror of the sky over a dark green-blue body, not glass. What
    makes it read as sea is the sky it reflects (give it one: daylight(), dusk(), storm()) and the glitter path of
    a low sun or moon. A pool, a harbour basin seen from above or a wave breaking on a hull needs more than this.
    Cost, measured: 3 s per 4K frame at 128 samples on top of the sky (20.4 s against 17.5 s without the sea; the
    storm sea under storm(): 21.5 s). Returns dict(tile, far, material, crest_m)."""
    _drop(P + name)
    col = _collection(scene)
    if storm:
        wind_m_s = max(wind_m_s, 20.0) if wind_m_s == 9.0 else wind_m_s
        wave_scale *= 1.6
        choppiness = max(choppiness, 1.35)
        foam = max(foam, 0.75)
    wd = _dir(0, wind_azimuth_deg)
    crest = 0.35 * wave_scale * (wind_m_s / 9.0) ** 1.7
    me = bpy.data.meshes.new(P + name + '_tile')
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    me.update()
    tile = bpy.data.objects.new(P + name + '_tile', me)
    span = size_m * repeat
    tile.location = (center[0] - span / 2.0, center[1] - span / 2.0, level_z)
    col.objects.link(tile)
    mod = tile.modifiers.new('Ocean', 'OCEAN')
    mod.geometry_mode = 'GENERATE'
    mod.repeat_x = mod.repeat_y = repeat
    mod.resolution = resolution
    if hasattr(mod, 'viewport_resolution'):
        mod.viewport_resolution = resolution
    mod.spatial_size = int(round(size_m))
    mod.size = size_m / max(1, int(round(size_m)))
    mod.wind_velocity = wind_m_s
    mod.wave_scale = wave_scale * (2.0 if storm else 1.0)
    mod.wave_scale_min = 0.01
    mod.choppiness = choppiness
    mod.wave_alignment = 0.55 if not storm else 0.75
    mod.wave_direction = math.atan2(wd.y, wd.x)
    mod.depth = 200.0
    mod.random_seed = seed
    mod.use_normals = False
    mod.use_foam = foam > 0
    if foam > 0:
        mod.foam_layer_name = 'foam'
        mod.foam_coverage = -0.45 + 0.6 * foam
    mod.time = 0.0
    _ramp(mod, 'time', time_scale / 24.0)
    for p in me.polygons:
        p.use_smooth = True
    ng, t, gin, gout = _gn(P + name + '_smooth')                  # the generated grid comes flat-shaded
    sm = t.new('GeometryNodeSetShadeSmooth')
    t.link(gin.outputs[0], sm.inputs['Geometry'])
    mat = _sea_material(P + name + '_water', storm, wd, crest * 2.0, level_z)
    me.materials.append(mat)
    sem = t.new('GeometryNodeSetMaterial')
    sem.inputs['Material'].default_value = mat
    t.link(sm.outputs[0], sem.inputs['Geometry'])
    t.link(sem.outputs[0], gout.inputs[0])
    tile.modifiers.new(P + name + '_smooth', 'NODES').node_group = ng
    try:                                                           # put the middle of the tiles at `center`
        bpy.context.view_layer.update()
        bb = [tile.matrix_world @ Vector(c) for c in tile.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box]
        mid = sum(bb, Vector()) / 8.0
        tile.location.x += center[0] - mid.x
        tile.location.y += center[1] - mid.y
    except Exception as e:
        _warn('sky.py warning: could not centre the sea tiles:', e)
    far = None
    if far_m > span:
        fme = _polar_grid(P + name + '_far', 0.0, far_m, segments=256, ratio=1.06, square=span / 2.0,
                          drop_radius=R_EARTH + max(0.0, altitude_m))
        far = bpy.data.objects.new(P + name + '_far', fme)
        far.location = (center[0], center[1], level_z - 0.15 * crest)
        fme.materials.append(_sea_material(P + name + '_farwater', storm, wd, crest * 2.0, level_z, far=True))
        col.objects.link(far)
    _far_clip(scene, max(far_m * 3.0, 1e5))
    return dict(tile=tile, far=far, material=mat, crest_m=crest)
