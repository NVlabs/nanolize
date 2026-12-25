# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""lensing.py: a black hole with an accretion disc, computed from the physics, as the world of a Cycles scene.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import lensing
    bh = lensing.black_hole(scene, location=(0, 6000, 400), rs_m=100.0, normal=(0.1, -0.3, 1.0))

Cycles cannot bend light, so the bending is done in the world shader. For every ray that leaves the scene the
shader takes the camera position and the ray direction, works out the ray's impact parameter and its orbital
plane around the hole, and reads three small tables (packed into the .blend) that hold the exact paths of light
around a non-rotating (Schwarzschild) black hole: where the ray ends up on the sky (the stars behind are looked
up in that direction, so they are displaced, doubled and smeared into arcs near the hole), whether it falls in
(the shadow), and at which radius it crosses the plane of the disc the first, second and third time (the direct
picture of the disc, the far side lifted over the top and under the bottom, and the thin photon ring). The disc's
light is a black body whose temperature falls with radius, shifted and beamed by the orbital motion (Doppler) and
the depth of the gravity well. Nothing needs Python at render time: the camera may move, the disc turns by one
keyframed number, and the file renders on the farm.

What is exact and what is not (read `~/kit/cards/blackhole.md`):
  - exact for a camera that stands still at any distance of 2 Schwarzschild radii or more (checked against a
    direct integration of the light paths: see the card for the error);
  - the hole does not rotate (no Kerr); the disc is flat and thin;
  - the hole is part of the WORLD: every object of the scene is in front of it and is not lensed. All rays (also
    reflections and the light that falls on your set) see the hole as the camera sees it, which is right as long
    as the set is small compared with its distance to the hole;
  - sizes are free: `rs_m` and `location` are in scene metres but nothing is built there, so a hole of 100 m at
    6 km and one of 100,000 km at 6 million km give the same picture. Keep the set near the origin in real metres.

The tables are shipped next to this file (lensing_D.npy, lensing_U.npy, lensing_G.npy, 7 MB) and are rebuilt in a
few seconds by make_tables() if they are missing. Units below: lengths in Schwarzschild radii unless a name ends
in _m; angles in radians.
"""
import math
import os

import numpy as np

BC = 1.5 * math.sqrt(3.0)          # critical impact parameter: rays nearer than this fall in
EPS0, BMAX = 1e-6, 3000.0
L0, L1 = math.log(EPS0), math.log(BMAX / BC - 1.0)   # escaping rays: x = (ln(b/BC - 1) - L0) / (L1 - L0)
C0, C1 = math.log(EPS0), math.log(0.999)            # captured rays: x = (ln(1 - b/BC) - C0) / (C1 - C0)
PSI = 3.0 * math.pi + 3.0          # range of the path angle in the U table
UMAX = 0.5                         # 1 / (nearest camera distance)
NX, NPSI, NU, NA = 1024, 768, 192, 384
HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------ the tables (pure numpy)
def _escape(nx, npsi):
    """Rays that pass the hole: G[x] = (angle swept from infinity to the nearest point) - pi/2, and
    U[psi, x] = 1/r after the ray, coming from infinity, has swept the angle psi (up to its nearest point)."""
    x = np.linspace(0.0, 1.0, nx)
    b = BC * (1.0 + np.exp(L0 + x * (L1 - L0)))
    th = np.arccos(np.clip(1.0 - 13.5 / b ** 2, -1.0, 1.0))
    ut = 1.0 / 3.0 + (2.0 / 3.0) * np.cos((th + 4.0 * np.pi) / 3.0)      # 1/r at the nearest point
    m = 20000
    s = np.linspace(math.log(1e-9), 0.0, m)
    w = np.exp(s)                                                        # u = ut (1 - w^2) removes the root singularity
    ds = np.diff(s)
    psi = np.linspace(0.0, PSI, npsi)
    U, G = np.empty((npsi, nx)), np.empty(nx)
    for i in range(nx):
        t = ut[i]
        u = t * (1.0 - w * w)
        q = -u * u + (1.0 - t) * u + t * (1.0 - t)
        f = w / np.sqrt(q)
        seg = 0.5 * (f[1:] + f[:-1]) * ds
        integral = np.concatenate([np.cumsum(seg[::-1])[::-1], [0.0]])   # from w_j to 1
        phi = 2.0 * math.sqrt(t) * integral                              # angle swept from infinity to u(w_j)
        G[i] = phi[0] + 2.0 * math.sqrt(t) * w[0] / math.sqrt(q[0]) - math.pi / 2
        U[:, i] = np.interp(psi, phi[::-1], u[::-1], right=t)
    return U, G, b, ut


def _capture(nx, npsi):
    """Rays that fall in: U[psi, x] = 1/r after the angle psi from infinity; 2.0 once the ray is inside the horizon."""
    x = np.linspace(0.0, 1.0, nx)
    b = BC * (1.0 - np.exp(C0 + x * (C1 - C0)))
    u = np.linspace(0.0, 1.0, 24001)
    du = u[1] - u[0]
    psi = np.linspace(0.0, PSI, npsi)
    U = np.empty((npsi, nx))
    for i in range(nx):
        f = 1.0 / np.sqrt(1.0 / b[i] ** 2 - u * u + u ** 3)
        phi = np.concatenate([[0.0], np.cumsum(0.5 * (f[1:] + f[:-1])) * du])
        U[:, i] = np.interp(psi, phi, u, right=2.0)
    return U, b


def _camera(nu, na):
    """D[u_c, a]: for a camera at 1/r = u_c and a ray at the angle a (0..pi/2) from the line through the hole, the
    angle the ray has swept between infinity and the camera, minus a (which is what it would be without gravity)."""
    uc = np.linspace(0.0, UMAX, nu)
    al = np.linspace(0.0, math.pi / 2, na)
    al[0] = 1e-6
    m = 256
    th = al[:, None] * ((np.arange(m) + 0.5) / m)[None, :]
    k = (1.0 - np.sin(th) ** 3 / np.sin(al)[:, None]) / np.cos(th) ** 2
    D = np.empty((nu, na))
    for i in range(nu):
        D[i] = (1.0 / np.sqrt(1.0 - uc[i] * k) - 1.0).sum(axis=1) * al / m
    return D


def make_tables(nx=NX, npsi=NPSI, nu=NU, na=NA):
    """The three tables as float32 arrays: D (nu x na), U (npsi x 2 nx: captured rays in the left half, escaping
    rays in the right half), G (nx). About 3 seconds on one core."""
    ue, g, _, _ = _escape(nx, npsi)
    uc, _ = _capture(nx, npsi)
    return dict(D=_camera(nu, na).astype(np.float32), U=np.concatenate([uc, ue], axis=1).astype(np.float32), G=g.astype(np.float32))


def tables():
    """The shipped tables, or freshly made ones if the files are not there."""
    try:
        t = {k: np.load(os.path.join(HERE, 'lensing_%s.npy' % k)) for k in 'DUG'}
        if t['D'].shape == (NU, NA) and t['U'].shape == (NPSI, 2 * NX) and t['G'].shape == (NX,):
            return t
    except (OSError, ValueError):
        pass
    print('lensing: tables not found next to the module, making them')
    return make_tables()


# ------------------------------------------------------------------ the same formulas in numpy (used by the tests)
def disc_profile(r, r_in, r_out, soft=0.25):
    """Relative temperature (0..1, 1 at its peak) and the fade towards the outer edge, for a radius or an array."""
    r = np.asarray(r, float)
    f = np.where(r > r_in, r ** -0.75 * np.maximum(1.0 - np.sqrt(r_in / np.maximum(r, 1e-9)), 0.0) ** 0.25, 0.0)
    rp = 49.0 / 36.0 * r_in
    fmax = rp ** -0.75 * (1.0 - math.sqrt(r_in / rp)) ** 0.25
    t = np.clip((r - r_out * (1.0 - soft)) / (r_out * soft), 0.0, 1.0)
    return f / fmax, 1.0 - t * t * (3.0 - 2.0 * t)


def shift(r, b, n_dot, u_cam=0.0, clockwise=False):
    """Frequency ratio received / emitted for light from the disc at radius r that reaches the camera on a ray with
    impact parameter b whose orbital plane has the normal n (n_dot = n . disc normal, n = e1 x e2 of the ray as it is
    traced from the camera). Orbital Doppler shift, gravitational redshift, and the camera's own depth in the well."""
    om = np.sqrt(0.5 / np.asarray(r, float) ** 3) * (-1.0 if clockwise else 1.0)
    return np.sqrt(np.maximum(1.0 - 1.5 / r, 0.02)) / np.maximum(1.0 + om * b * n_dot, 0.05) / math.sqrt(1.0 - u_cam)


# ------------------------------------------------------------------ node building
class _B:
    """A few lines of help for writing arithmetic as shader nodes. Arguments are sockets or numbers."""

    def __init__(self, nt, prefix):
        import bpy
        self.nt, self.prefix, self.sock = nt, prefix, bpy.types.NodeSocket
        self.n = 0

    def node(self, kind):
        nd = self.nt.nodes.new(kind)
        self.n += 1
        nd.name = '%s_%04d' % (self.prefix, self.n)
        nd.hide = True
        nd.location = (220 * (self.n % 40), -60 * (self.n // 40))
        return nd

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, self.sock):
            self.nt.links.new(v, sock)
        else:
            sock.default_value = v

    def m(self, op, a, b=None, c=None, clamp=False):
        nd = self.node('ShaderNodeMath')
        nd.operation, nd.use_clamp = op, clamp
        self.put(nd.inputs[0], a)
        self.put(nd.inputs[1], b)
        self.put(nd.inputs[2], c)
        return nd.outputs[0]

    def v(self, op, a, b=None, s=None):
        nd = self.node('ShaderNodeVectorMath')
        nd.operation = op
        self.put(nd.inputs[0], a)
        self.put(nd.inputs[1], b)
        self.put(nd.inputs[3], s)
        return nd.outputs[1] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else nd.outputs[0]

    def mix(self, a, b, t):                         # a + (b - a) t
        return self.m('MULTIPLY_ADD', self.m('SUBTRACT', b, a), t, a)

    def xyz(self, x, y, z=0.0):
        nd = self.node('ShaderNodeCombineXYZ')
        self.put(nd.inputs[0], x)
        self.put(nd.inputs[1], y)
        self.put(nd.inputs[2], z)
        return nd.outputs[0]

    def sep(self, v):
        nd = self.node('ShaderNodeSeparateXYZ')
        self.put(nd.inputs[0], v)
        return nd.outputs

    def tex(self, img, u, v):
        nd = self.node('ShaderNodeTexImage')
        nd.image, nd.interpolation, nd.extension = img, 'Linear', 'EXTEND'
        self.put(nd.inputs['Vector'], self.xyz(u, v))
        return nd.outputs['Color']

    def smooth(self, v, a, b, lo=0.0, hi=1.0):
        nd = self.node('ShaderNodeMapRange')
        nd.interpolation_type = 'SMOOTHSTEP'
        for i, x in enumerate((v, a, b, lo, hi)):
            self.put(nd.inputs[i], x)
        return nd.outputs[0]

    def value(self, name, x):
        nd = self.node('ShaderNodeValue')
        nd.name = nd.label = name
        nd.outputs[0].default_value = x
        return nd

    def vector(self, name, xyz):
        nd = self.node('ShaderNodeCombineXYZ')
        nd.name = nd.label = name
        for i in range(3):
            nd.inputs[i].default_value = xyz[i]
        return nd


def _image(name, arr):
    """A table as an image that travels inside the .blend. A generated image is not stored in the file (its pixels
    come back as zeros), so the table is written to a temporary EXR file, loaded from there and packed."""
    import tempfile

    import bpy
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    h, w = arr.shape
    gen = bpy.data.images.new(name + '_gen', w, h, alpha=False, float_buffer=True, is_data=True)
    px = np.empty((h, w, 4), np.float32)
    px[..., :3] = arr[..., None]
    px[..., 3] = 1.0
    gen.pixels.foreach_set(px.ravel())
    path = os.path.join(tempfile.mkdtemp(prefix='lensing_'), name + '.exr')
    gen.filepath_raw, gen.file_format = path, 'OPEN_EXR'
    gen.save()
    bpy.data.images.remove(gen)
    img = bpy.data.images.load(path)
    img.name = name
    img.colorspace_settings.name = 'Non-Color'
    img.use_half_precision = False
    img.pack()
    back = np.empty(h * w * 4, np.float32)
    img.pixels.foreach_get(back)
    err = float(np.abs(back.reshape(h, w, 4)[..., 0] - arr).max())
    if not img.packed_file or err > 2e-3 * float(np.abs(arr).max()):
        raise RuntimeError('lensing: table %s did not survive as an image (packed %s, error %.3g)' % (name, bool(img.packed_file), err))
    return img


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def disc_axes(normal):
    """Two unit vectors t1, t2 in the plane of the disc with t1 x t2 = normal (the disc turns from t1 towards t2)."""
    n = _unit(normal)
    a = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    t1 = _unit(np.cross(a, n))
    return n, t1, np.cross(n, t1)


def _stars(B, d, stars, star_strength, seed):
    """The sky behind the hole as a colour socket, looked up in the direction d (a unit vector in world space)."""
    import bpy
    if stars == 'grid':                             # a smooth pattern in longitude and latitude, for the tests
        x, y, z = B.sep(d)
        lon, lat = B.m('ARCTAN2', y, x), B.m('ARCSINE', z, clamp=False)
        s = B.m('MULTIPLY_ADD', B.m('MULTIPLY', B.m('SINE', B.m('MULTIPLY', lon, 12.0)), B.m('SINE', B.m('MULTIPLY', lat, 12.0))), 0.25, 0.3)
        return B.v('SCALE', (1.0, 1.0, 1.0), s=B.m('MULTIPLY', s, star_strength))
    if stars in (None, 'none'):
        return (0.0, 0.0, 0.0)
    path = stars
    if stars == 'auto':
        path = '/home/c2v/assets/space/stars_8k.exr'
    if stars not in ('procedural',) and os.path.exists(path):
        env = B.node('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(path, check_existing=True)
        env.interpolation = 'Linear'
        B.put(env.inputs['Vector'], d)
        return B.v('SCALE', env.outputs['Color'], s=star_strength)
    if stars not in ('auto', 'procedural'):
        print('lensing: star map %s not found, using the procedural sky' % stars)
    total = None
    for scale, radius, gain, k in ((260.0, 0.07, 9.0, 0.0), (95.0, 0.055, 30.0, 1.0)):      # many faint stars, few bright ones
        vo = B.node('ShaderNodeTexVoronoi')
        vo.voronoi_dimensions, vo.feature = '3D', 'F1'
        B.put(vo.inputs['Vector'], B.v('ADD', B.v('SCALE', d, s=scale), (17.3 * seed + 31.0 * k, 5.1 * k, -9.7 * seed)))
        vo.inputs['Scale'].default_value = 1.0
        r, g, _ = B.sep(vo.outputs['Color'])
        core = B.smooth(vo.outputs['Distance'], radius * 0.25, radius, 1.0, 0.0)
        mag = B.m('MULTIPLY', B.m('POWER', r, 7.0), gain)
        bb = B.node('ShaderNodeBlackbody')
        B.put(bb.inputs['Temperature'], B.m('MULTIPLY_ADD', g, 9000.0, 3200.0))
        layer = B.v('SCALE', bb.outputs['Color'], s=B.m('MULTIPLY', B.m('MULTIPLY', core, mag), star_strength))
        total = layer if total is None else B.v('ADD', total, layer)
    band = B.v('DOT_PRODUCT', d, tuple(_unit((0.35, -0.2, 0.9))))                         # a faint band of unresolved stars
    nz = B.node('ShaderNodeTexNoise')
    B.put(nz.inputs['Vector'], B.v('SCALE', d, s=3.0))
    nz.inputs['Detail'].default_value = 6.0
    glow = B.m('MULTIPLY', B.m('MULTIPLY', B.smooth(B.m('ABSOLUTE', band), 0.0, 0.28, 1.0, 0.0), B.smooth(nz.outputs[0], 0.35, 0.8)), 0.035 * star_strength)
    return B.v('ADD', total, B.v('SCALE', (0.75, 0.82, 1.0), s=glow))


def black_hole(scene, location=(0.0, 6000.0, 0.0), rs_m=100.0, disc_inner=3.0, disc_outer=14.0, normal=(0.0, -0.12, 1.0),
               temperature=6500.0, color=None, doppler=0.6, spin_speed=0.6, strength=8.0, opacity=0.9, streaks=0.8,
               contrast=3.0, stars='auto', star_strength=1.0, clockwise=False, seed=0.0, time_offset=40.0, name='BH',
               sample_map=2048):
    """Make the world of `scene` a black hole with an accretion disc and a sky behind it. Returns a dict with the
    world and the nodes worth animating.

    location, rs_m   centre and Schwarzschild radius in scene metres (see the module text: only the ratio counts).
                     The shadow is 5.2 rs wide, the disc reaches 2 x disc_outer x rs: at a distance of 60 rs the
                     shadow covers 5 degrees. The camera must stay 2 rs or more from the centre.
    disc_inner, disc_outer   in rs. 3 is the innermost stable orbit; keep disc_outer under about 40.
    normal           axis of the disc (it turns counter-clockwise seen from where the normal points; clockwise=True
                     turns it the other way). A camera 5 to 20 degrees out of the disc's plane gives the arc over
                     the shadow; from the pole the disc is a plain ring.
    temperature      black-body temperature in kelvin of the hottest ring (just outside disc_inner). 3500 is red
                     orange, 6500 white, 12000 blue white. color=(r, g, b) replaces the black body by one tint.
    doppler          0 = no shift and no beaming (both sides of the disc equally bright, the "film" look),
                     1 = physical: the side that moves towards the camera is much brighter and bluer
                     (brightness goes with the fourth power of the frequency ratio).
    spin_speed       radians per second at disc_inner; farther out the disc turns more slowly (Kepler), which
                     winds the streaks up. time_offset (seconds) is how long it has wound before frame 1.
    strength         brightness of the hottest ring in world units, before the Doppler factor. At exposure 0 with
                     AgX, 8 keeps the streaks readable and 20 burns the inner half to white; to light a set
                     more strongly, raise the scene's exposure or add key_light() rather than this.
    opacity          how much the disc hides what is behind it (the lifted far side, the stars).
    streaks          0 = smooth disc, 1 = strongly streaked. contrast: how fast the disc dims outwards
                     (brightness goes with relative temperature to this power; 4 is physical).
    stars            'auto' (the star map ~/assets/space/stars_8k.exr if it is there, else procedural stars),
                     'procedural', a path to an equirectangular picture, 'grid' (a test pattern) or None.
    The lensed world also lights the scene: the disc is the key light, and Cycles samples it directly
    (sample_map is the resolution of its sampling map). See key_light() for a cheaper, cleaner key.
    Animate afterwards: bh['centre'] (inputs 0..2) and bh['rs'], and the numbers in bh['nodes'] ('doppler',
    'strength', 'opacity', 'streaks', 'temperature', 'spin'), are Value nodes whose outputs[0].default_value can be
    keyframed; the disc's turning is already in the file."""
    import bpy
    t = tables()
    imgs = {k: _image('%s_table_%s' % (name, k), t[k] if t[k].ndim == 2 else np.repeat(t[k][None, :], 2, axis=0)) for k in 'DUG'}
    world = bpy.data.worlds.new(name + '_WORLD')
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    B = _B(nt, name)
    n, t1, t2 = disc_axes(normal)
    cen, rsn = B.vector(name + '_centre', location), B.value(name + '_rs', rs_m)
    tim = B.value(name + '_time', time_offset)
    fps = scene.render.fps / scene.render.fps_base
    tim.outputs[0].default_value = time_offset
    tim.outputs[0].keyframe_insert('default_value', frame=1)
    tim.outputs[0].default_value = time_offset + 100.0 / fps
    tim.outputs[0].keyframe_insert('default_value', frame=101)
    for fc in nt.animation_data.action.fcurves:
        if 'default_value' in fc.data_path:
            fc.extrapolation = 'LINEAR'
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    sgn = -1.0 if clockwise else 1.0
    par = {k: B.value('%s_%s' % (name, k), v) for k, v in dict(doppler=doppler, strength=strength, opacity=opacity, streaks=streaks,
                                                                temperature=temperature, spin=spin_speed * sgn).items()}
    P = {k: v.outputs[0] for k, v in par.items()}

    # ---- the ray: camera position, direction, the frame (e1, e2) of its orbital plane
    geo = B.node('ShaderNodeNewGeometry')
    d = B.v('NORMALIZE', B.v('SCALE', geo.outputs['Incoming'], s=-1.0))
    vt = B.node('ShaderNodeVectorTransform')
    vt.vector_type, vt.convert_from, vt.convert_to = 'POINT', 'CAMERA', 'WORLD'
    vt.inputs[0].default_value = (0.0, 0.0, 0.0)
    op = B.v('SCALE', B.v('SUBTRACT', vt.outputs[0], cen.outputs[0]), s=B.m('DIVIDE', 1.0, rsn.outputs[0]))
    e1 = B.v('NORMALIZE', op)
    uc = B.m('MINIMUM', B.m('DIVIDE', 1.0, B.v('LENGTH', op)), UMAX)
    c = B.m('MULTIPLY', B.v('DOT_PRODUCT', e1, d), -1.0)            # cosine of the angle between the ray and the way to the hole
    perp = B.v('ADD', d, B.v('SCALE', e1, s=c))
    s = B.v('LENGTH', perp)
    e2 = B.v('SCALE', perp, s=B.m('DIVIDE', 1.0, B.m('MAXIMUM', s, 1e-7)))
    als = B.m('ARCTAN2', s, B.m('ABSOLUTE', c))
    inward = B.m('GREATER_THAN', c, 0.0)
    b = B.m('DIVIDE', s, B.m('MULTIPLY', uc, B.m('SQRT', B.m('SUBTRACT', 1.0, uc))))

    # ---- the tables
    dl = B.tex(imgs['D'], B.m('MULTIPLY_ADD', B.m('DIVIDE', als, math.pi / 2), (NA - 1.0) / NA, 0.5 / NA),
               B.m('MULTIPLY_ADD', B.m('DIVIDE', uc, UMAX), (NU - 1.0) / NU, 0.5 / NU))
    phin = B.m('ADD', als, dl)                                      # angle between infinity and the camera along the path
    esc = B.m('GREATER_THAN', b, BC)
    ratio = B.m('DIVIDE', b, BC)
    xe = B.m('DIVIDE', B.m('SUBTRACT', B.m('LOGARITHM', B.m('MAXIMUM', B.m('SUBTRACT', ratio, 1.0), EPS0), math.e), L0), L1 - L0, clamp=True)
    xc = B.m('DIVIDE', B.m('SUBTRACT', B.m('LOGARITHM', B.m('MAXIMUM', B.m('SUBTRACT', 1.0, ratio), EPS0), math.e), C0), C1 - C0, clamp=True)
    g0 = B.tex(imgs['G'], B.m('MULTIPLY_ADD', xe, (NX - 1.0) / NX, 0.5 / NX), 0.5)
    ptot = B.m('MULTIPLY_ADD', g0, 2.0, math.pi)                    # whole angle swept by a ray that passes the hole
    pturn = B.m('ADD', g0, math.pi / 2)
    pend = B.mix(phin, B.m('SUBTRACT', ptot, phin), inward)         # angle still to sweep, seen from the camera
    escaped = B.m('MAXIMUM', B.m('SUBTRACT', 1.0, inward), esc)
    dout = B.v('ADD', B.v('SCALE', e1, s=B.m('COSINE', pend)), B.v('SCALE', e2, s=B.m('SINE', pend)))
    col = B.mix(B.m('MULTIPLY_ADD', xc, (NX - 1.0) / (2 * NX), 0.5 / (2 * NX)),
                B.m('MULTIPLY_ADD', xe, (NX - 1.0) / (2 * NX), (NX + 0.5) / (2 * NX)), esc)
    falls = B.m('MULTIPLY', inward, B.m('SUBTRACT', 1.0, esc))

    # ---- where the ray's plane cuts the plane of the disc
    an, bn = B.v('DOT_PRODUCT', e1, tuple(n)), B.v('DOT_PRODUCT', e2, tuple(n))
    pn0 = B.m('ARCTAN2', B.m('MULTIPLY', an, -1.0), bn)
    pn = B.m('ADD', pn0, B.m('MULTIPLY', B.m('LESS_THAN', pn0, 0.0), math.pi))
    ndot = B.v('DOT_PRODUCT', B.v('CROSS_PRODUCT', e1, e2), tuple(n))
    rp = 49.0 / 36.0 * disc_inner
    fmax = rp ** -0.75 * (1.0 - math.sqrt(disc_inner / rp)) ** 0.25
    camfac = B.m('DIVIDE', 1.0, B.m('SQRT', B.m('SUBTRACT', 1.0, uc)))

    def crossing(k):
        pk = B.m('ADD', pn, k * math.pi) if k else pn
        valid = B.m('MAXIMUM', B.m('LESS_THAN', pk, pend), falls)
        psi = B.m('ADD', phin, pk)
        refl = B.m('MULTIPLY', esc, B.m('GREATER_THAN', psi, pturn))
        a = B.mix(B.m('SUBTRACT', pend, pk), B.mix(psi, B.m('SUBTRACT', ptot, psi), refl), inward)
        row = B.m('MULTIPLY_ADD', B.m('DIVIDE', a, PSI, clamp=True), (NPSI - 1.0) / NPSI, 0.5 / NPSI)
        r = B.m('DIVIDE', 1.0, B.m('MAXIMUM', B.tex(imgs['U'], col, row), 1e-6))
        # temperature profile and frequency shift
        f = B.m('MULTIPLY', B.m('POWER', r, -0.75),
                B.m('POWER', B.m('MAXIMUM', B.m('SUBTRACT', 1.0, B.m('SQRT', B.m('DIVIDE', disc_inner, r))), 0.0), 0.25))
        tn = B.m('MULTIPLY', B.m('MULTIPLY', f, 1.0 / fmax), B.m('GREATER_THAN', r, disc_inner))
        om = B.m('SQRT', B.m('DIVIDE', 0.5, B.m('POWER', r, 3.0)))
        g = B.m('MULTIPLY', camfac, B.m('DIVIDE', B.m('SQRT', B.m('MAXIMUM', B.m('SUBTRACT', 1.0, B.m('DIVIDE', 1.5, r)), 0.02)),
                                        B.m('MAXIMUM', B.m('MULTIPLY_ADD', B.m('MULTIPLY', om, sgn), B.m('MULTIPLY', b, ndot), 1.0), 0.05)))
        geff = B.m('MULTIPLY_ADD', B.m('SUBTRACT', g, 1.0), P['doppler'], 1.0)
        fade = B.smooth(r, disc_outer * 0.75, disc_outer, 1.0, 0.0)
        # streaks: noise in a frame that turns with the disc at this radius
        qh = B.v('ADD', B.v('SCALE', e1, s=B.m('COSINE', pk)), B.v('SCALE', e2, s=B.m('SINE', pk)))
        p1, p2 = B.v('DOT_PRODUCT', qh, tuple(t1)), B.v('DOT_PRODUCT', qh, tuple(t2))
        ang = B.m('MULTIPLY', B.m('MULTIPLY', P['spin'], tim.outputs[0]), B.m('POWER', B.m('DIVIDE', disc_inner, r), 1.5))
        ca, sa = B.m('COSINE', ang), B.m('SINE', ang)
        c1 = B.m('ADD', B.m('MULTIPLY', p1, ca), B.m('MULTIPLY', p2, sa))
        s1 = B.m('SUBTRACT', B.m('MULTIPLY', p2, ca), B.m('MULTIPLY', p1, sa))
        dens = fade
        for az, kr, det, lo, hi, floor, off in ((2.6, 2.4, 6.0, 0.32, 0.72, 0.0, 0.0), (1.1, 0.45, 2.0, 0.3, 0.75, 0.35, 23.0)):
            nz = B.node('ShaderNodeTexNoise')
            nz.noise_dimensions = '3D'
            B.put(nz.inputs['Vector'], B.xyz(B.m('MULTIPLY', c1, az), B.m('MULTIPLY', s1, az), B.m('MULTIPLY_ADD', r, kr, off + 7.7 * seed)))
            nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value, nz.inputs['Roughness'].default_value = 1.0, det, 0.6
            layer = B.m('MULTIPLY', B.smooth(nz.outputs[0], lo, hi, floor, 1.0), 1.0 if floor else 1.7)
            dens = B.m('MULTIPLY', dens, B.mix(1.0, layer, P['streaks']))
        alpha = B.m('MULTIPLY', B.m('MULTIPLY', B.m('MULTIPLY', P['opacity'], dens), B.smooth(tn, 0.0, 0.3)), valid, clamp=True)
        lum = B.m('MULTIPLY', B.m('MULTIPLY', B.m('MULTIPLY', P['strength'], B.m('POWER', geff, 4.0)), B.m('POWER', tn, contrast)),
                  B.m('MULTIPLY', dens, valid))
        if color is None:
            bb = B.node('ShaderNodeBlackbody')
            B.put(bb.inputs['Temperature'], B.m('MULTIPLY', B.m('MULTIPLY', P['temperature'], tn), geff))
            tint = bb.outputs['Color']
        else:
            tint = tuple(color)
        return B.v('SCALE', tint, s=lum), alpha

    res = B.v('SCALE', _stars(B, dout, stars, star_strength, seed), s=escaped)
    for k in (2, 1, 0):                             # third, second, first crossing: the nearest goes on top
        e, a = crossing(k)
        res = B.v('ADD', e, B.v('SCALE', res, s=B.m('SUBTRACT', 1.0, a)))
    bg, out = B.node('ShaderNodeBackground'), B.node('ShaderNodeOutputWorld')
    nt.links.new(res, bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    scene.world = world
    try:
        world.cycles.sampling_method = 'MANUAL'
        world.cycles.sample_map_resolution = int(sample_map)
    except Exception:
        pass
    return dict(world=world, centre=cen, rs=rsn, time=tim, background=bg, images=imgs, nodes=par, normal=tuple(n),
                location=tuple(location), rs_m=rs_m, disc_outer=disc_outer, temperature=temperature)


def key_light(scene, bh, target=(0.0, 0.0, 0.0), strength=4.0, temperature=None, name='BH_KEY', world_light=True):
    """A sun lamp that stands for the disc as a light source: it shines from the hole towards `target` (where your
    set is), has the angular size of the disc and the colour of its hot ring. Shadows from it are clean after few
    samples. strength is in W/m2 (3 to 6 for a set at the default exposure). With world_light=False the lensed
    world stays visible to the camera and in reflections but no longer lights diffuse surfaces, so the key is not
    counted twice; leave it True if you want the disc's own soft light as well and can afford the samples."""
    import bpy
    to = np.asarray(bh['location'], float) - np.asarray(target, float)
    dist = float(np.linalg.norm(to))
    ld = bpy.data.lights.new(name, 'SUN')
    ld.energy = strength
    ld.angle = min(math.pi / 2, 2.0 * math.atan(bh['disc_outer'] * bh['rs_m'] * 0.6 / dist))
    ld.use_nodes = True
    nt = ld.node_tree
    em = [x for x in nt.nodes if x.type == 'EMISSION'][0]
    bb = nt.nodes.new('ShaderNodeBlackbody')
    bb.inputs['Temperature'].default_value = temperature or 0.8 * bh['temperature']
    nt.links.new(bb.outputs['Color'], em.inputs['Color'])
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.location = tuple(np.asarray(target, float) + to / dist * 10.0)
    z = to / dist                                   # a sun lamp shines along its own -Z
    x = _unit(np.cross([0.0, 0.0, 1.0], z)) if abs(z[2]) < 0.99 else np.array([1.0, 0.0, 0.0])
    y = np.cross(z, x)
    from mathutils import Matrix
    ob.rotation_euler = Matrix((x, y, z)).transposed().to_euler()
    if not world_light:
        bh['world'].cycles_visibility.diffuse = False
    return ob


def angular_size_deg(bh, camera_location):
    """Width of the shadow and of the disc in degrees as seen from a point: for choosing the lens."""
    dist = float(np.linalg.norm(np.asarray(bh['location'], float) - np.asarray(camera_location, float)))
    return dict(shadow=math.degrees(2 * math.atan(BC * bh['rs_m'] / dist)), disc=math.degrees(2 * math.atan(bh['disc_outer'] * bh['rs_m'] / dist)),
                distance_rs=dist / bh['rs_m'])


if __name__ == '__main__':                          # python3 lensing.py : write the table files next to the module
    import time
    t0 = time.time()
    tb = make_tables()
    for k_, v_ in tb.items():
        np.save(os.path.join(HERE, 'lensing_%s.npy' % k_), v_)
    print('tables written in %.1f s' % (time.time() - t0), {k_: v_.shape for k_, v_ in tb.items()})
