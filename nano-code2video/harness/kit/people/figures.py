# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""figures.py: distant and middle-distance people that move like people (Blender 4.5, Cycles).

For figures between about 40 and 250 pixels tall on a 2160-line frame (2 % to 12 % of the frame height): backs,
silhouettes, profiles in a wide or a medium-wide shot. NOT for anything closer: the body is a low tube figure
with clothes shaped in, no face, mitt hands, no cloth simulation. Close hands, faces and bodies are out of scope.

    import sys; sys.path.insert(0, "/home/c2v/kit/people"); import figures
    figures.use_library("~/assets/mocap")                 # actions/*.npz + actions.json (made by library.py)
    man = figures.figure("PEOPLE_a", figures.pick(["walk"], k=0), outfit=dict(shirt=(.3, .3, .32), trousers=(.1, .1, .11)),
                         height=1.78, seed=3, collection=col, speed=0.95, phase=0.3)
    figures.walk(man, [(-20, 4), (-12, -9)], 1, 126)      # along a path at exactly the speed of his feet
    figures.place(other, (-19, -17), face=(-27, -14))     # a one-shot action on a spot
    figures.link_lights(figures.parts(man))               # into the receiver sets of the lamps that light the ground he stands on
    figures.hold(prop, man, "hand.R"); figures.camera_only(prop)      # a prop on a bone; a glowing one is for the camera only
    figures.measure_slide(man, 1, 126)                    # millimetres of foot slide in the stored motion
    figures.pixel_height(man, scene, [1, 63, 126])        # how tall he is in the picture, without rendering

Everything is keyframes on bones and objects (cyclic walks use the Cycles F-curve modifier): no driver, no
constraint, nothing needs Python at render time. Whole scenes are placed from the contract by people.py.
Ported from an earlier exploration (B4): body, skinning, action baking, paths and the slide measure are its
code; outfits and actions now come from the caller and the library, lights are linked from the ground under the
feet, glowing props are camera-only, and the outline of each figure varies.
"""
import os
import sys
import json
import math
import numpy as np
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mocap  # noqa: E402

LIBRARY = os.path.expanduser('~/assets/mocap')
MIN_PX_2160, MAX_PX_2160 = 40, 250            # figure height in pixels on a 2160-line frame between which the kit may be used
_cache = {}

# neutral clothes for a film that gives none: greys and earth colours, cloth albedo under 0.5
OUTFITS = [dict(shirt=(0.30, 0.30, 0.31), trousers=(0.09, 0.09, 0.10), long=True, cap=None),
           dict(shirt=(0.22, 0.24, 0.27), trousers=(0.16, 0.14, 0.12), long=True, cap=(0.06, 0.06, 0.07)),
           dict(shirt=(0.36, 0.33, 0.28), trousers=(0.11, 0.11, 0.12), long=False, cap=None, belt=True),
           dict(shirt=(0.18, 0.20, 0.19), trousers=(0.20, 0.19, 0.17), long=True, cap=None),
           dict(shirt=(0.40, 0.39, 0.37), trousers=(0.07, 0.08, 0.10), long=False, cap=(0.10, 0.09, 0.08), belt=True)]
SKIN = [(0.50, 0.33, 0.24), (0.42, 0.27, 0.19), (0.56, 0.38, 0.28), (0.36, 0.23, 0.16), (0.24, 0.15, 0.10), (0.60, 0.44, 0.34)]
HAIR = [(0.02, 0.016, 0.012), (0.05, 0.035, 0.02), (0.09, 0.08, 0.07), (0.20, 0.19, 0.18), (0.12, 0.07, 0.03)]


def scene_fps():
    r = bpy.context.scene.render
    return r.fps / r.fps_base


# -------------------------------------------------------------------------------------------------- library
def use_library(path):
    """Take actions from this folder (actions/NAME.npz and actions.json). Returns the folder."""
    global LIBRARY
    LIBRARY = os.path.expanduser(str(path))
    _cache.clear()
    return LIBRARY


def index():
    """{action name: row of actions.json (kind, tags, speed, seconds, slide, clip)}."""
    if 'index' not in _cache:
        p = os.path.join(LIBRARY, 'actions.json')
        if not os.path.isfile(p):
            raise FileNotFoundError('no action library at %s: bake one with library.py (clips and their licence manifest lie outside the tree)' % LIBRARY)
        _cache['index'] = json.load(open(p))['actions']
    return _cache['index']


def action_names(tags=None, kind=None):
    """Names of the actions that carry every one of the tags (and are of the kind 'walk' or 'clip')."""
    tags = set(tags or [])
    return sorted(n for n, r in index().items() if tags <= set(r.get('tags') or []) and kind in (None, r.get('kind')))


def pick(tags, k=0, kind=None):
    """The k-th action with these tags (wrapping round): different k give different clips while there are any."""
    names = action_names(tags, kind)
    if not names:
        raise KeyError('the library %s has no action with the tags %s; it has: %s' % (LIBRARY, sorted(tags), sorted({t for r in index().values() for t in r.get('tags', [])})))
    return names[k % len(names)]


def action_data(name):
    if name not in _cache:
        d = mocap.load(os.path.join(LIBRARY, 'actions', name + '.npz'))
        d['meta'] = json.loads(str(d['meta']))
        _cache[name] = d
    return _cache[name]


# ----------------------------------------------------------------------------------------------------- body
def _ring(c, ax, ay, rx, ry, n, phase=0.0):
    c, ax, ay = np.asarray(c, float), np.asarray(ax, float), np.asarray(ay, float)
    a = np.arange(n) * 2 * math.pi / n + phase
    return c[None] + np.outer(np.cos(a) * rx, ax) + np.outer(np.sin(a) * ry, ay)


class _Builder:
    def __init__(self):
        self.v, self.f, self.w, self.m = [], [], [], []

    def tube(self, rings, mats, cap0=True, cap1=True):
        """rings: list of (points (n,3), weights dict); mats: material index per span (len rings - 1) or int."""
        n = len(rings[0][0])
        base = len(self.v)
        for pts, w in rings:
            for p in pts:
                self.v.append(tuple(p))
                self.w.append(w)
        for i in range(len(rings) - 1):
            mi = mats if isinstance(mats, int) else mats[i]
            for k in range(n):
                a = base + i * n + k
                b = base + i * n + (k + 1) % n
                self.f.append((a, b, b + n, a + n))
                self.m.append(mi)
        for cap, i, mi in ((cap0, 0, mats if isinstance(mats, int) else mats[0]),
                           (cap1, len(rings) - 1, mats if isinstance(mats, int) else mats[-1])):
            if cap:
                idx = [base + i * n + k for k in range(n)]
                self.f.append(tuple(idx[::-1]) if i == 0 else tuple(idx))
                self.m.append(mi)


M_SKIN, M_SHIRT, M_TROUSERS, M_BOOT, M_CAP, M_HAIR = range(6)


def body_mesh(name, long_sleeves=True, cap=True, build=1.0, seed=0, belt=False, flare=1.0, shoulders=1.0, hips=1.0, head=1.0):
    """The body in the rest pose of mocap.SKELETON. Returns (mesh, weights list). build: 0.9 slight .. 1.15 heavy.
    flare: width of the trouser hem (1.0 wide, 0.85 straight). shoulders, hips: breadth factors (0.92 .. 1.08);
    head: size factor (0.94 .. 1.06). These change the outline, which is what tells two distant figures apart."""
    B = _Builder()
    X, Y, Z = np.eye(3)
    g = build
    belly = 0.035 * max(0.0, g - 1.0) / 0.15
    # torso: (z, rx, ry, y offset, weights). +y is the back.
    torso = [
        (0.800, 0.060, 0.070, 0.010, {'hips': 1}),
        (0.860, 0.168 * g * hips, 0.110 * g, 0.012, {'hips': 1}),
        (0.930, 0.172 * g * hips, 0.120 * g, 0.016, {'hips': 1}),
        (1.000, 0.165 * g, 0.114 * g + belly * 0.5, 0.010 - belly * 0.5, {'hips': .6, 'spine': .4}),
        (1.060, 0.152 * g, 0.104 * g + belly, 0.002 - belly, {'spine': 1}),
        (1.130, 0.150 * g, 0.102 * g + belly * 0.7, -0.002 - belly * 0.7, {'spine': .7, 'spine2': .3}),
        (1.220, 0.162 * g, 0.108 * g, -0.004, {'spine2': 1}),
        (1.310, 0.178 * g * shoulders, 0.116 * g, 0.000, {'spine2': .4, 'chest': .6}),
        (1.380, 0.192 * g * shoulders, 0.118 * g, 0.006, {'chest': 1}),
        (1.432, 0.204 * g * shoulders, 0.106 * g, 0.012, {'chest': 1}),
        (1.468, 0.168 * shoulders, 0.094, 0.016, {'chest': 1}),
        (1.495, 0.088, 0.074, 0.012, {'chest': .7, 'neck': .3}),
        (1.515, 0.064, 0.066, 0.006, {'chest': .3, 'neck': .7}),
    ]
    rings = [(_ring((0, y, z), X, Y, rx, ry, 14), w) for z, rx, ry, y, w in torso]
    B.tube(rings, [M_TROUSERS] * 3 + [M_SHIRT] * 9)
    if belt:
        B.tube([(_ring((0, 0.010, 0.985), X, Y, 0.170 * g, 0.119 * g + belly * 0.4, 14), {'hips': .7, 'spine': .3}),
                (_ring((0, 0.008, 1.022), X, Y, 0.165 * g, 0.115 * g + belly * 0.7, 14), {'hips': .5, 'spine': .5})], M_BOOT, False, False)
    # collar: a short band that stands off the neck
    B.tube([(_ring((0, 0.010, 1.488), X, Y, 0.094, 0.080, 12), {'chest': .7, 'neck': .3}),
            (_ring((0, 0.004, 1.532), X, Y, 0.072, 0.072, 12), {'chest': .3, 'neck': .7})], M_SHIRT, False, False)
    # neck and head
    B.tube([(_ring((0, 0.004, 1.505), X, Y, 0.057, 0.061, 10), {'neck': 1}),
            (_ring((0, -0.006, 1.575), X, Y, 0.055, 0.060, 10), {'neck': .5, 'head': .5})], M_SKIN, True, True)
    hc = np.array([0.0, -0.020, 1.652])
    hr = (0.081 * head, 0.101 * head, 0.120 * head)
    rings = []
    lat = np.linspace(-82, 82, 10)
    for la in lat:
        c, sn = math.cos(math.radians(la)), math.sin(math.radians(la))
        jaw = 1.0 - 0.22 * max(0.0, -sn)                     # narrower below the ears
        ctr = hc + np.array([0, -0.014 * max(0.0, -sn), sn * hr[2]])
        pts = _ring(ctr, X, Y, hr[0] * c * jaw, hr[1] * c, 12)
        front = pts[:, 1] < ctr[1]
        pts[front, 1] = ctr[1] + (pts[front, 1] - ctr[1]) * 0.90   # the face is flatter than the back of the head
        rings.append((pts, {'head': 1}))
    B.tube(rings, M_SKIN)
    # hair or cap: a dome whose axis leans back, so that it covers the crown and the back, not the brow
    def dome(tilt, grow, lats, mat, down=0.0):
        a = math.radians(tilt)
        Yt = np.array([0, math.cos(a), -math.sin(a)])
        Zt = np.array([0, math.sin(a), math.cos(a)])
        rs = []
        for la in lats:
            c, sn = math.cos(math.radians(la)), math.sin(math.radians(la))
            rs.append((_ring(hc + Zt * (sn * hr[2] * grow + down), X, Yt, hr[0] * grow * c, hr[1] * grow * c, 12), {'head': 1}))
        B.tube(rs, mat, False, True)
    dome(35.0, 1.045, (5, 22, 40, 58, 74, 86), M_HAIR)
    if cap:
        dome(8.0, 1.085, (12, 30, 50, 68, 84), M_CAP, 0.004)
        z = hc[2] + 0.034
        pk = []
        for t in (0.0, 0.5, 1.0):
            y = hc[1] - hr[1] * 0.90 - 0.085 * t
            wdt = 0.078 * (1 - 0.45 * t * t)
            pk.append((np.array([[-wdt, y, z - 0.016 * t + 0.007], [wdt, y, z - 0.016 * t + 0.007],
                                 [wdt, y, z - 0.016 * t - 0.005], [-wdt, y, z - 0.016 * t - 0.005]]), {'head': 1}))
        B.tube(pk, M_CAP)
    for sgn, side in ((1.0, 'L'), (-1.0, 'R')):
        x = sgn * 0.092
        fl = flare
        leg = [
            (0.935, 0.080 * g, 0.102 * g, {'thigh.' + side: .3, 'hips': .7}),
            (0.865, 0.091 * g, 0.108 * g, {'thigh.' + side: .6, 'hips': .4}),
            (0.780, 0.092 * g, 0.103 * g, {'thigh.' + side: 1}),
            (0.680, 0.086 * g, 0.094 * g, {'thigh.' + side: 1}),
            (0.560, 0.078, 0.084, {'thigh.' + side: .8, 'shin.' + side: .2}),
            (0.495, 0.074, 0.080, {'thigh.' + side: .5, 'shin.' + side: .5}),
            (0.430, 0.072, 0.077, {'thigh.' + side: .15, 'shin.' + side: .85}),
            (0.300, 0.074 * (0.9 + 0.1 * fl), 0.078 * (0.9 + 0.1 * fl), {'shin.' + side: 1}),
            (0.160, 0.082 * fl, 0.088 * fl, {'shin.' + side: 1}),
            (0.065, 0.090 * fl, 0.100 * fl, {'shin.' + side: .8, 'foot.' + side: .2}),
        ]
        B.tube([(_ring((x, 0.006, z), X, Y, rx, ry, 10), w) for z, rx, ry, w in leg], M_TROUSERS)
        boot = [
            (0.068, 0.030, 0.030, 0.032, 'foot'), (0.050, 0.042, 0.052, 0.052, 'foot'),
            (0.000, 0.047, 0.064, 0.064, 'foot'), (-0.060, 0.049, 0.046, 0.046, 'foot'),
            (-0.125, 0.051, 0.035, 0.035, 'foot'), (-0.180, 0.047, 0.029, 0.029, 'toe'),
            (-0.218, 0.031, 0.019, 0.021, 'toe'),
        ]
        B.tube([(_ring((x, y, zc), X, Z, rx, rz, 8), {bn + '.' + side: 1}) for y, rx, rz, zc, bn in boot], M_BOOT)
        B.tube([(_ring((x, 0.004, 0.16), X, Y, 0.043, 0.047, 8), {'shin.' + side: 1}),
                (_ring((x, 0.002, 0.07), X, Y, 0.045, 0.052, 8), {'foot.' + side: 1})], M_BOOT)
        ua, ha = mocap.IDX['upper_arm.' + side], mocap.IDX['hand.' + side]
        sh = mocap.HEAD[ua]
        d = mocap._unit(mocap.TAIL[ua] - mocap.HEAD[ua])
        e1 = np.array([0.0, 1.0, 0.0])
        e2 = np.cross(d, e1)
        arm = [
            (-0.020, 0.040, {'chest': .5, 'shoulder.' + side: .3, 'upper_arm.' + side: .2}),
            (0.045, 0.049 * g, {'shoulder.' + side: .25, 'upper_arm.' + side: .75}),
            (0.130, 0.047 * g, {'upper_arm.' + side: 1}),
            (0.220, 0.043 * g, {'upper_arm.' + side: 1}),
            (0.285, 0.041, {'upper_arm.' + side: .5, 'forearm.' + side: .5}),
            (0.350, 0.042, {'forearm.' + side: 1}),
            (0.460, 0.036, {'forearm.' + side: 1}),
            (0.535, 0.030, {'forearm.' + side: .7, 'hand.' + side: .3}),
        ]
        cut = 7 if long_sleeves else 3
        mats = [M_SHIRT if i < cut else M_SKIN for i in range(len(arm) - 1)]
        loose = 1.14 if long_sleeves else 1.16
        rr = [loose if 1 < i < cut or (i == cut and not long_sleeves) else (1.06 if i == 1 else 1.0) for i in range(len(arm))]
        if long_sleeves:
            rr[cut] = 1.26                                        # the cuff stands off the wrist
        B.tube([(_ring(sh + d * t, e1, e2, r * rr[i], r * rr[i], 8), w) for i, (t, r, w) in enumerate(arm)], mats)
        wr = mocap.HEAD[ha]
        hand = [(-0.005, 0.027, 0.021), (0.040, 0.047, 0.023), (0.090, 0.049, 0.021), (0.140, 0.041, 0.018), (0.176, 0.024, 0.012)]
        B.tube([(_ring(wr + d * t + e1 * (-0.020 * (t / 0.17) ** 2), e1, e2, a_, b_, 8), {'hand.' + side: 1}) for t, a_, b_ in hand], M_SKIN)
    me = bpy.data.meshes.new(name)
    me.from_pydata(B.v, [], B.f)
    me.polygons.foreach_set('material_index', B.m)
    me.polygons.foreach_set('use_smooth', [True] * len(B.f))
    me.update()
    return me, B.w


def _cloth_material(name, colour, rough=0.85, seed=0, sheen=0.3):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    if 'Sheen Weight' in p.inputs:
        p.inputs['Sheen Weight'].default_value = sheen
    # worn cloth: a low-contrast object-space noise, so that no figure is one flat colour
    tc = nt.nodes.new('ShaderNodeTexCoord')
    no = nt.nodes.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value = 9.0
    no.inputs['Detail'].default_value = 3.0
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Location'].default_value = (seed * 1.7, seed * 0.9, 0)
    mix = nt.nodes.new('ShaderNodeMixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Fac'].default_value = 1.0
    ramp = nt.nodes.new('ShaderNodeMapRange')
    ramp.inputs['To Min'].default_value = 0.62
    ramp.inputs['To Max'].default_value = 1.18
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], no.inputs['Vector'])
    nt.links.new(no.outputs['Fac'], ramp.inputs['Value'])
    mix.inputs['Color1'].default_value = (*colour, 1)
    nt.links.new(ramp.outputs['Result'], mix.inputs['Color2'])
    nt.links.new(mix.outputs['Color'], p.inputs['Base Color'])
    if sheen > 0:                                                  # cloth: folds, as shading only
        fo = nt.nodes.new('ShaderNodeTexNoise')
        fo.inputs['Scale'].default_value = 16.0
        fo.inputs['Detail'].default_value = 1.5
        st = nt.nodes.new('ShaderNodeMapping')
        st.inputs['Scale'].default_value = (1.0, 1.0, 0.35)       # folds run along the limbs
        st.inputs['Location'].default_value = (seed * 0.37, 0, seed * 0.11)
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = 0.55
        bp.inputs['Distance'].default_value = 0.012
        nt.links.new(tc.outputs['Object'], st.inputs['Vector'])
        nt.links.new(st.outputs['Vector'], fo.inputs['Vector'])
        nt.links.new(fo.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    return m


def _materials(name, outfit, seed):
    rnd = np.random.RandomState(seed + 11)
    o = outfit
    j = lambda c, a=0.12: tuple(float(v * (1 + a * (rnd.rand() - 0.5))) for v in c)
    skin = _cloth_material(name + '_skin', j(SKIN[rnd.randint(len(SKIN))]), 0.55, seed, 0.0)
    if 'Subsurface Weight' in skin.node_tree.nodes['Principled BSDF'].inputs:
        skin.node_tree.nodes['Principled BSDF'].inputs['Subsurface Weight'].default_value = 0.0
    shirt = _cloth_material(name + '_shirt', j(o['shirt']), 0.8, seed)
    trs = shirt if tuple(o['shirt']) == tuple(o['trousers']) else _cloth_material(name + '_trousers', j(o['trousers']), 0.85, seed + 1)
    boot = _cloth_material(name + '_boot', (0.02, 0.018, 0.016), 0.45, seed, 0.0)
    cap = _cloth_material(name + '_cap', j(o.get('cap') or (0.05, 0.05, 0.05)), 0.75, seed)
    hair = _cloth_material(name + '_hair', j(HAIR[rnd.randint(len(HAIR))]), 0.6, seed, 0.0)
    return [skin, shirt, trs, boot, cap, hair]


def _armature(name, collection, joints=None):
    ad = bpy.data.armatures.new(name + '_rig')
    ob = bpy.data.objects.new(name, ad)
    collection.objects.link(ob)
    vl = bpy.context.view_layer
    vl.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    eb = {}
    for n in mocap.NAMES:
        par, head, tail = mocap.SKELETON[n]
        if joints is not None:
            head, tail = joints[n]
        b = ad.edit_bones.new(n)
        b.head, b.tail = Vector(head), Vector(tail)
        if par:
            b.parent = eb[par]
        b.roll = 0.0
        eb[n] = b
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ob.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    return ob



def shape_of(seed):
    """The outline of one figure from a seed: build, breadth of shoulders and hips, head size."""
    rnd = np.random.RandomState(int(seed) * 7919 + 13)
    return dict(build=float(rnd.uniform(0.92, 1.13)), shoulders=float(rnd.uniform(0.93, 1.08)), hips=float(rnd.uniform(0.94, 1.07)),
                head=float(rnd.uniform(0.95, 1.05)))


def figure(name, action=None, outfit=None, height=1.76, build=None, seed=0, collection=None,
           subdiv=1, frame_start=1, speed=1.0, phase=0.0, frame_end=None, shape=None):
    """One person: an armature object (returned) with its body as a child. action: a name of the library (or
    None: rest pose). outfit: dict(shirt=rgb, trousers=rgb, long=bool, cap=rgb or None, belt=bool, flare=float);
    default: one of the neutral OUTFITS by seed. height scales the whole figure (and its stride). shape: see
    shape_of; by default it follows the seed, so that no two seeds give the same outline."""
    col = collection or bpy.context.scene.collection
    o = dict(OUTFITS[int(seed) % len(OUTFITS)] if outfit is None else outfit)
    sh = dict(shape_of(seed), **(shape or {}))
    if build is not None:
        sh['build'] = float(build)
    if action:
        action_data(action)                                        # a missing action stops here, before anything is made
    arm = _armature(name, col)
    try:
        me, weights = body_mesh(name + '_body', o.get('long', True), o.get('cap') is not None, sh['build'], seed,
                                o.get('belt', False), o.get('flare', 0.9), sh['shoulders'], sh['hips'], sh['head'])
        body = bpy.data.objects.new(name + '_Body', me)
        col.objects.link(body)
        body.parent = arm
        for m in _materials(name, o, seed):
            me.materials.append(m)
        groups = {n: body.vertex_groups.new(name=n) for n in mocap.NAMES}
        for vi, w in enumerate(weights):
            for bn, val in w.items():
                groups[bn].add([vi], float(val), 'REPLACE')
        mod = body.modifiers.new('rig', 'ARMATURE')
        mod.object = arm
        if subdiv:
            sd = body.modifiers.new('smooth', 'SUBSURF')
            sd.levels = sd.render_levels = subdiv
        s = height / 1.76
        arm.scale = (s, s, s)
        arm['crowd_scale'] = s
        arm['people_height'] = float(height)
        arm['people_shape'] = json.dumps(sh)
        arm['people_cloth'] = json.dumps([list(o['shirt']), list(o['trousers'])])
        if action:
            set_action(arm, action, frame_start, speed, phase, frame_end)
    except Exception:
        remove([arm])                                              # a figure is made whole or not at all
        raise
    return arm


def remove(arms):
    """Take figures out of the file again, with their bodies, props, meshes, materials and actions."""
    for arm in arms:
        if arm is None or arm.name not in bpy.data.objects:
            continue
        for o in parts(arm)[::-1]:
            data, act = o.data, (o.animation_data.action if o.animation_data else None)
            mats = [s.material for s in o.material_slots if s.material] if o.type == 'MESH' else []
            bpy.data.objects.remove(o, do_unlink=True)
            if act is not None and act.users == 0:
                bpy.data.actions.remove(act)
            if data is not None and data.users == 0:
                for kind, coll in ((bpy.types.Mesh, bpy.data.meshes), (bpy.types.Armature, bpy.data.armatures), (bpy.types.Light, bpy.data.lights)):
                    if isinstance(data, kind):
                        coll.remove(data)
            for m in mats:
                if m.users == 0:
                    bpy.data.materials.remove(m)


def parts(arm):
    """The armature, its body and every prop that hangs on it (for collections and light linking)."""
    out = [arm]
    stack = [arm]
    while stack:
        o = stack.pop()
        for c in o.children:
            out.append(c)
            stack.append(c)
    return out



# --------------------------------------------------------------------------------------------------- actions
def _rest(arm):
    return {b.name: np.array(b.matrix_local.to_3x3()) for b in arm.data.bones}


def set_action(arm, name, frame_start=1, speed=1.0, phase=0.0, frame_end=None, data=None):
    """Bake an action of the library onto the bones as keyframes (quaternions and the root location).
    Cyclic actions get the Cycles F-curve modifier: they run for ever. speed scales time (1.1 = 10 % faster);
    phase (0..1) shifts a cycle, or delays a one-shot action by phase * its length."""
    d = data or action_data(name)
    if data is None and arm.get('people_body') == 'hm08':
        from dressed import retarget
        d = retarget(d, name)
    W = mocap.quat2mat(d['quat'])                                  # (F,B,3,3) world delta
    F = W.shape[0]
    rest = _rest(arm)
    names = [str(n) for n in d['names']]
    act = bpy.data.actions.new(arm.name + '_' + name)
    arm.animation_data_create()
    arm.animation_data.action = act
    cyclic = bool(int(d['cyclic']))
    dt = scene_fps() / float(d['fps']) / speed                     # scene frames per key
    period = dt * (F - 1)
    t0 = frame_start - (phase % 1.0) * period if cyclic else frame_start + phase * period
    times = t0 + np.arange(F) * dt
    par = {n: mocap.SKELETON[n][0] for n in names}
    idx = {n: i for i, n in enumerate(names)}

    def curve(path, i, values, group):
        fc = act.fcurves.new(path, index=i, action_group=group)
        fc.keyframe_points.add(F)
        co = np.empty(F * 2)
        co[0::2] = times
        co[1::2] = values
        fc.keyframe_points.foreach_set('co', co)
        fc.keyframe_points.foreach_set('interpolation', [1] * F)     # LINEAR
        if cyclic:
            fc.modifiers.new('CYCLES')
        fc.update()

    for n in names:
        Rb = rest[n]
        Wb = W[:, idx[n]]
        Wp = W[:, idx[par[n]]] if par[n] else np.broadcast_to(np.eye(3), Wb.shape)
        Q = Rb.T @ np.swapaxes(Wp, 1, 2) @ Wb @ Rb
        q = mocap.mat2quat(Q)
        for t in range(1, F):                                      # keep the sign continuous
            if np.dot(q[t], q[t - 1]) < 0:
                q[t] = -q[t]
        for i in range(4):
            curve('pose.bones["%s"].rotation_quaternion' % n, i, q[:, i], n)
    Rb = rest['hips']
    loc = (d['root'] - mocap.HEAD[mocap.IDX['hips']]) @ Rb          # row vectors: Rb^T applied
    for i in range(3):
        curve('pose.bones["hips"].location', i, loc[:, i], 'hips')
    ad = arm.animation_data
    if getattr(ad, 'action_slot', None) is None and getattr(act, 'slots', None):
        ad.action_slot = act.slots[0]
    arm['people_action'] = name
    arm['people_cyclic'] = int(cyclic)
    arm['people_start'] = float(frame_start)
    arm['people_phase'] = float(phase % 1.0) if cyclic else float(phase)
    arm['crowd_speed'] = float(np.linalg.norm(d['velocity'])) * speed * arm.get('crowd_scale', 1.0)
    return act


# ----------------------------------------------------------------------------------------------- paths, places
def _key_object(ob, frames, locs, headings):
    ob.rotation_mode = 'XYZ'
    ob.animation_data_create()
    act = bpy.data.actions.new(ob.name + '_path')
    # the armature already has a bone action: object channels go into the same action
    act_bones = ob.animation_data.action
    target = act_bones or act
    if act_bones is not None:
        bpy.data.actions.remove(act)
    else:
        ob.animation_data.action = act
    n = len(frames)
    hd = np.unwrap(np.asarray(headings, float))
    for path, i, vals in (('location', 0, locs[:, 0]), ('location', 1, locs[:, 1]), ('location', 2, locs[:, 2]),
                          ('rotation_euler', 2, hd)):
        old = target.fcurves.find(path, index=i)
        if old:
            target.fcurves.remove(old)
        fc = target.fcurves.new(path, index=i, action_group='path')
        fc.keyframe_points.add(n)
        co = np.empty(n * 2)
        co[0::2] = frames
        co[1::2] = vals
        fc.keyframe_points.foreach_set('co', co)
        fc.keyframe_points.foreach_set('interpolation', [1] * n)
        fc.extrapolation = 'LINEAR'
        fc.update()
    ad = ob.animation_data
    if getattr(ad, 'action_slot', None) is None and getattr(target, 'slots', None):
        ad.action_slot = target.slots[0]


def _polyline(points, radius=6.0, step=0.05):
    """A polyline whose corners are rounded by circular arcs of the given turning radius (smaller where the
    neighbouring stretches are too short for it), sampled every `step` metres.
    Returns (xy (n,2), arclength (n,), smallest turning radius used or None for a straight path)."""
    P = np.asarray([p[:2] for p in points], float)
    tight = None
    if len(P) > 2 and radius > 0:
        out = [P[0]]
        for i in range(1, len(P) - 1):
            a, b, c = P[i - 1], P[i], P[i + 1]
            la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b)
            if la < 1e-6 or lc < 1e-6:
                continue
            u, w = (a - b) / la, (c - b) / lc                       # from the corner back, and onward
            turn = math.pi - math.acos(float(np.clip(np.dot(u, w), -1.0, 1.0)))
            if turn < 1e-3:
                out.append(b)
                continue
            t = min(radius * math.tan(min(turn, 3.0) / 2), la / 2, lc / 2)   # from the corner to where the arc begins
            R = t / math.tan(min(turn, 3.0) / 2)
            tight = R if tight is None else min(tight, R)
            bis = u + w
            bis = bis / max(np.linalg.norm(bis), 1e-9)
            ctr = b + bis * (R / max(math.cos(min(turn, 3.0) / 2), 1e-6))
            p0 = b + u * t
            a0 = math.atan2(p0[1] - ctr[1], p0[0] - ctr[0])
            left = (-u[0]) * w[1] - (-u[1]) * w[0] > 0             # does the path turn to the left
            for ang in a0 + (1 if left else -1) * np.linspace(0.0, min(turn, 3.0), max(3, int(R * turn / step) + 1)):
                out.append(ctr + R * np.array([math.cos(ang), math.sin(ang)]))
        out.append(P[-1])
        P = np.array(out)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    ss = np.arange(0, s[-1] + step, step)
    return np.stack([np.interp(ss, s, P[:, 0]), np.interp(ss, s, P[:, 1])], 1), ss, tight


def walk(arm, points, frame_start=1, frame_end=126, ground=0.0, start=0.0, corner_radius=6.0):
    """Move a figure with a cyclic action along a path of (x, y) points at exactly the speed of its feet
    (arm['crowd_speed'] metres per second, set by set_action: clip speed * speed factor * height scale), so
    that planted feet do not slide on a straight stretch. start: metres along the path at frame_start. Past the
    path's end the figure keeps its last heading. Straight paths get two keys, bent paths one key per frame.
    Corners are rounded to arcs of corner_radius metres (less where the stretches beside a corner are short):
    the whole figure turns about its middle, so a planted foot is dragged sideways in a bend, the more the
    tighter it is. Measured on three clips, worst slide of a planted sole: straight 10 mm; turning radius 9 m
    15 mm, 6 m 17 mm, 4 m 22 mm, 2.5 m 33 mm, 1.5 m 55 mm (turns of 37 to 90 degrees). Returns the speed; arm['people_turn_radius'] holds
    the tightest arc of the path (0 for a straight one)."""
    v = float(arm['crowd_speed'])
    xy, ss, tight = _polyline(points, corner_radius)
    arm['people_turn_radius'] = float(tight or 0.0)
    frames = np.arange(frame_start - 2, frame_end + 3)
    s = start + v * (frames - frame_start) / scene_fps()
    tan = np.gradient(xy, axis=0)
    tan = tan / np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    d0, d1 = tan[0], tan[-1]

    def at(sv):
        if sv <= 0:
            return xy[0] + d0 * sv, d0
        if sv >= ss[-1]:
            return xy[-1] + d1 * (sv - ss[-1]), d1
        return np.array([np.interp(sv, ss, xy[:, 0]), np.interp(sv, ss, xy[:, 1])]), \
            np.array([np.interp(sv, ss, tan[:, 0]), np.interp(sv, ss, tan[:, 1])])
    locs, heads = [], []
    for sv in s:
        p, t = at(sv)
        locs.append((p[0], p[1], ground))
        heads.append(math.atan2(t[0], -t[1]))                      # local -Y looks along the tangent
    locs, heads = np.array(locs), np.array(heads)
    first = int(np.argmin(np.abs(frames - frame_start)))
    here, facing = locs[first].copy(), float(np.unwrap(heads)[first])
    if len(points) == 2:
        frames, locs, heads = frames[[0, -1]], locs[[0, -1]], heads[[0, -1]]
    _key_object(arm, frames, locs, heads)
    arm.location, arm.rotation_euler = here, (0.0, 0.0, facing)
    return float(v)



def place(arm, xy, heading_deg=0.0, ground=0.0, face=None):
    """Stand a figure with a one-shot action on a spot. heading_deg: 0 = facing -Y, counter-clockwise from above.
    face=(x, y): look at that point instead."""
    arm.rotation_mode = 'XYZ'
    arm.location = (xy[0], xy[1], ground)
    if face is not None:
        t = np.array(face[:2], float) - np.array(xy[:2], float)
        arm.rotation_euler = (0, 0, math.atan2(t[0], -t[1]))
    else:
        arm.rotation_euler = (0, 0, math.radians(heading_deg))




def hold(prop, arm, bone, position=(0.0, 0.0, 0.0), direction=(0.0, -1.0, 0.0), up=(0.0, 0.0, 1.0)):
    """Parent a prop to a bone so that in the REST pose it sits `position` metres from the bone's tail (in the
    figure's frame: -Y front, +X its left, +Z up) with its local -Y along `direction` and local +Z near `up`.
    Bone parenting: no constraint, no Python, survives the farm."""
    b = arm.data.bones[bone]
    f = -mocap._unit(np.asarray(direction, float))                 # local +Y
    x = mocap._unit(np.cross(f, np.asarray(up, float)))
    z = np.cross(x, f)
    M = Matrix.Identity(4)
    for i in range(3):
        M[i][0], M[i][1], M[i][2] = x[i], f[i], z[i]
    tail = np.array(b.tail_local) + np.asarray(position, float)
    M.translation = Vector(tail)
    prop.parent = arm
    prop.parent_type = 'BONE'
    prop.parent_bone = bone
    prop.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted() @ M
    prop.location = (0, 0, 0)
    prop.rotation_euler = (0, 0, 0)
    return prop

# ---------------------------------------------------------------------------------------- lights, props, checks
def floor_under(arm, reach=3.0):
    """(object, z) of what a figure stands on at the current frame: the first rendered mesh below its hips that
    is not part of a figure. (None, None) when there is nothing within reach."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    figs = set()
    for o in sc.objects:
        if o.type == 'ARMATURE' and (o.get('people_id') or o.get('people_height')):
            figs.update(q.name for q in parts(o))
    figs.update(o.name for o in parts(arm))
    ev = arm.evaluated_get(dg)
    origin = Vector(ev.matrix_world.translation) + Vector((0, 0, 1.0 * float(arm.get('crowd_scale', 1.0))))
    if arm.get('figure_request'):
        # A bench can be under the hips. Check the floor under the lower foot.
        ankle = min((ev.matrix_world @ ev.pose.bones['foot.' + s].head for s in 'LR'), key=lambda v: v.z)
        origin = Vector((ankle.x, ankle.y, origin.z))
    for _ in range(32):
        hit, p, _n, _i, ob, _m = sc.ray_cast(dg, origin, Vector((0, 0, -1)), distance=reach)
        if not hit:
            return None, None
        if ob.name not in figs and not ob.hide_render:
            return ob.original, float(p.z)
        origin = p + Vector((0, 0, -1e-4))
    return None, None


def ground_under(arm, reach=3.0):
    """The object a figure stands on (see floor_under)."""
    return floor_under(arm, reach)[0]


def linked_lights():
    """Lamps (and glowing objects) that light only a set of receivers, or cast shadows only from a set of blockers."""
    out = []
    for lamp in bpy.data.objects:
        ll = getattr(lamp, 'light_linking', None)
        if ll is not None and (ll.receiver_collection or ll.blocker_collection):
            out.append(lamp)
    return out


def link_lights(objs, like=None):
    """Make new objects receive the same lamps as the thing they stand next to. A lamp with a receiver set
    ignores every object that is not in it: a figure left out gets only bounced light and renders far too dark beside a lit neighbour.
    like: an object (or list); default: the ground under the first armature among objs. Returns
    dict(like=name or None, collections=[...]). With no linked lamp in the file there is nothing to do."""
    if not linked_lights():
        return dict(like=None, collections=[], linked_lamps=0)
    if like is None:
        arm = next((o for o in objs if o.type == 'ARMATURE'), None)
        like = ground_under(arm) if arm is not None else None
        if like is None:
            raise ValueError('lamps in this file light chosen receivers only, and nothing was found under %s to copy the '
                             'membership from: pass like=<an object that is lit as the figure should be>' % (arm.name if arm else objs[0].name))
    done = light_like(objs, like)
    return dict(like=(like[0] if isinstance(like, (list, tuple)) else like).name, collections=done, linked_lamps=len(linked_lights()))


def blockers_of(ob):
    out = []
    for lamp in bpy.data.objects:
        ll = getattr(lamp, 'light_linking', None)
        if ll and ll.blocker_collection and ob.name in ll.blocker_collection.objects:
            out.append(lamp.name)
    return sorted(out)


def emissive(ob):
    """Does a mesh object glow (a material with an emission strength above zero, or an Emission shader)?"""
    for slot in getattr(ob, 'material_slots', []):
        m = slot.material
        if not m or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED' and 'Emission Strength' in n.inputs:
                st = n.inputs['Emission Strength']
                col = n.inputs.get('Emission Color')
                lit = col is None or col.is_linked or max(col.default_value[:3]) > 0
                if (st.is_linked or st.default_value > 0) and lit:
                    return True
            if n.type == 'EMISSION' and (n.inputs['Strength'].is_linked or n.inputs['Strength'].default_value > 0):
                return True
    return False


def camera_only(ob):
    """A small glowing thing on a figure (a lamp lens, a screen, a cigarette end) is there to be seen, not to
    light the set: as a light source a 5 cm emitter made every 4K frame of a full set 34 % slower (measured in
    the exploration). The camera still sees it; it no longer takes part in diffuse, glossy, transmission or
    volume light, and its materials are not sampled as lamps. Give the light itself with a small lamp object."""
    ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    for slot in ob.material_slots:
        if slot.material is not None:
            slot.material.cycles.emission_sampling = 'NONE'
    return ob


def is_camera_only(ob):
    return not (ob.visible_diffuse or ob.visible_glossy or ob.visible_transmission or ob.visible_volume_scatter) and \
        all(s.material is None or s.material.cycles.emission_sampling == 'NONE' for s in ob.material_slots)


def drivers(objs):
    """Names of everything on these objects that would need evaluation beyond keyframes: drivers and constraints."""
    out = []
    for o in objs:
        ids = [o, o.data] + [s.material for s in getattr(o, 'material_slots', []) if s.material]
        ids += [m.node_tree for m in ids[2:] if getattr(m, 'node_tree', None)]
        for d in ids:
            ad = getattr(d, 'animation_data', None) if d is not None else None
            if ad and ad.drivers:
                out.append('%s: %d drivers' % (d.name, len(ad.drivers)))
        if o.constraints:
            out.append('%s: constraints %s' % (o.name, [c.type for c in o.constraints]))
        if o.type == 'ARMATURE':
            for pb in o.pose.bones:
                if pb.constraints:
                    out.append('%s.%s: bone constraints' % (o.name, pb.name))
    return out


def _projection(sc):
    from bpy_extras.object_utils import world_to_camera_view
    if sc.camera.data.type == 'PANO' and sc.camera.data.get('camlike_lens'):      # a bent lens of kit/camlike.py: its own projection
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from camlike import to_view as world_to_camera_view
    return world_to_camera_view


def _in_view(sc, arm, project):
    """Can a skinned part meet the camera frustum? Use evaluated mesh bounds so a prop
    or the empty space beside the actor cannot put the person in the picture."""
    graph = bpy.context.evaluated_depsgraph_get()
    lens = sc.camera.data
    for child in arm.original.children:
        if child.type != 'MESH' or not any(m.type == 'ARMATURE' and m.object == arm.original for m in child.modifiers):
            continue
        body = child.evaluated_get(graph)
        if body.hide_render or not body.visible_camera or not any(not c.hide_render for c in child.users_collection):
            continue
        corners = [project(sc, sc.camera, body.matrix_world @ Vector(p)) for p in body.bound_box]
        x, y, z = zip(*corners)
        if max(z) < lens.clip_start or min(z) > lens.clip_end:
            continue
        if min(z) <= 0 or (min(x) <= 1 and max(x) >= 0 and min(y) <= 1 and max(y) >= 0):
            return True
    return False


def stature_pixels(scene, ob):
    """Full stature on the image plane through the pelvis, even for a crouch or a tilted camera.
    Include a part entering at an edge. This bounds the scale, it cannot tell us about occlusion."""
    project = _projection(scene)
    cam = scene.camera
    h = scene.render.resolution_y * scene.render.resolution_percentage / 100.0
    hips = ob.matrix_world @ ob.pose.bones['hips'].head
    half = cam.matrix_world.to_quaternion() @ Vector((0, ob.data.bones['head'].tail_local.z * ob.matrix_world.to_scale().z / 2, 0))
    a, b = project(scene, cam, hips + half), project(scene, cam, hips - half)
    if min(a.z, b.z) <= 0:
        return 0., False
    dy = abs(a.y - b.y)
    return round(dy * h, 1), _in_view(scene, ob, project)


def pixel_height(arm, scene=None, frames=None):
    """Height of a figure in the picture, in pixels, at the given frames, from the camera alone (no rendering):
    {frame: (pixels, inside the frame?)}. Measured between the soles' ground point and the top of the head."""
    sc = scene or bpy.context.scene
    world_to_camera_view = _projection(sc)
    keep = sc.frame_current
    H = sc.render.resolution_y * sc.render.resolution_percentage / 100.0
    out = {}
    for f in frames or [sc.frame_start, (sc.frame_start + sc.frame_end) // 2, sc.frame_end]:
        sc.frame_set(int(f))
        dg = bpy.context.evaluated_depsgraph_get()
        ev = arm.evaluated_get(dg)
        top = ev.matrix_world @ ev.pose.bones['head'].tail
        hips = ev.matrix_world @ ev.pose.bones['hips'].head
        foot = Vector((hips.x, hips.y, ev.matrix_world.translation.z))
        a = world_to_camera_view(sc, sc.camera, top)
        b = world_to_camera_view(sc, sc.camera, foot)
        inside = a.z > 0 and b.z > 0 and 0 <= a.x <= 1 and 0 <= b.x <= 1 and a.y >= 0 and b.y <= 1
        out[int(f)] = (round(abs(a.y - b.y) * H, 1) if a.z > 0 and b.z > 0 else 0.0, bool(inside))
    sc.frame_set(keep)
    return out


def alike(a, b):
    """Would two figures read as copies of one person? Same clip in step, or the same outline and clothes."""
    in_step = False
    if a.get('people_action') == b.get('people_action'):
        if a.get('people_cyclic'):
            d = abs(a.get('people_phase', 0) - b.get('people_phase', 0))
            in_step = min(d, 1 - d) < 0.08
        else:
            in_step = abs(a.get('people_start', 0) - b.get('people_start', 0)) < 6
    sa, sb = json.loads(a.get('people_shape', '{}')), json.loads(b.get('people_shape', '{}'))
    same_shape = abs(a.get('people_height', 0) - b.get('people_height', 0)) < 0.015 and \
        all(abs(sa.get(k, 1) - sb.get(k, 1)) < 0.015 for k in ('build', 'shoulders', 'hips', 'head'))
    ca, cb = json.loads(a.get('people_cloth', '[]')), json.loads(b.get('people_cloth', '[]'))
    same_cloth = bool(ca) and ca == cb
    return bool(in_step) or (same_shape and same_cloth)


def light_like(objs, like):
    """Put objs into every light-linking receiver / blocker collection that contains `like` (an object or a list
    of objects), with the same link state. Returns the names of the collections. A new object that is missing
    from them is lit by a different set of lamps than its neighbours: wrong comparison pictures."""
    likes = like if isinstance(like, (list, tuple)) else [like]
    done = []
    for lamp in bpy.data.objects:
        ll = getattr(lamp, 'light_linking', None)
        if ll is None:
            continue
        for col in (ll.receiver_collection, ll.blocker_collection):
            if col is None or col.name in done:
                continue
            state = None
            for i, co in enumerate(col.objects):
                if co in likes:
                    state = col.collection_objects[i].light_linking.link_state
                    break
            if state is None:
                continue
            for o in objs:
                if o.type not in ('MESH', 'CURVE') or o.name in col.objects:
                    continue
                col.objects.link(o)
                for i, co in enumerate(col.objects):
                    if co == o:
                        col.collection_objects[i].light_linking.link_state = state
            done.append(col.name)
    return done


def receivers_of(ob):
    out = []
    for lamp in bpy.data.objects:
        ll = getattr(lamp, 'light_linking', None)
        if ll and ll.receiver_collection and ob.name in ll.receiver_collection.objects:
            out.append(lamp.name)
    return sorted(out)


PLANTED_MM, NEAR_MM = 6., 25.


def measure_slide(arm, frame_start, frame_end, ground=None, planted_mm=PLANTED_MM, near_mm=NEAR_MM):
    """Foot slide of the motion as it is stored in the scene (evaluated frame by frame, path included).
    arm: one figure, or a list of figures (one pass over the frames; returns {name: numbers}).
    max_mm / mean_mm: for every run of two or more frames in which a sole point (heel or ball) is planted
    (within planted_mm of the ground), the horizontal distance it gets from where the run began.
    skate_mm_per_frame: the usual skating score, the horizontal speed of sole points that are lower than
    near_mm, weighted by 2 - 2^(height / near_mm), averaged over all frames (0 = none).
    lowest_sole_mm: negative = a sole goes under the ground."""
    if isinstance(arm, (list, tuple)):
        tr = _sole_tracks(arm, frame_start, frame_end)
        return {a.name: _slide_numbers(a, tr[a.name], ground, planted_mm, near_mm) for a in arm}
    return _slide_numbers(arm, _sole_tracks([arm], frame_start, frame_end)[arm.name], ground, planted_mm, near_mm)


def _sole_tracks(arms, frame_start, frame_end, observe=None):
    """World tracks of heel and ball of both feet for several figures, in one pass over the frames."""
    sc = bpy.context.scene
    keep = sc.frame_current
    pts = {}
    for arm in arms:
        for side in 'LR':
            inv = arm.data.bones['foot.' + side].matrix_local.inverted()
            for k, p in enumerate(mocap.SOLE[side]):
                pts[(arm.name, side, k)] = inv @ Vector(p)
    tracks = {a.name: {} for a in arms}
    for f in range(frame_start, frame_end + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for arm in arms:
            ev = arm.evaluated_get(dg)
            if observe:
                observe(f, ev)
            for side in 'LR':
                M = ev.matrix_world @ ev.pose.bones['foot.' + side].matrix
                for k in range(2):
                    tracks[arm.name].setdefault((side, k), []).append(np.array(M @ pts[(arm.name, side, k)]))
    if observe is None:                   # the observer restores the subframe too, even on error
        sc.frame_set(keep)
    return tracks


def _slide_numbers(arm, tracks, ground, planted_mm=PLANTED_MM, near_mm=NEAR_MM, scale=None):
    s = float(arm.get('crowd_scale', 1.0)) if scale is None else scale
    g = arm.location.z if ground is None else ground
    runs, lowest, skate = [], 1e9, []
    for key, tr in tracks.items():
        tr = np.array(tr)
        hgt = tr[:, 2] - g
        lowest = min(lowest, float(hgt.min()))
        step = np.linalg.norm(np.diff(tr[:, :2], axis=0), axis=1)
        hh = np.clip(hgt[1:] / (near_mm / 1000 * s), 0, 1)
        skate.append(step * (2 - 2 ** hh) * (hh < 1))
        start, worst, n = None, 0.0, 0
        for i in range(len(tr)):
            if hgt[i] < planted_mm / 1000 * s:
                if start is None:
                    start, worst, n = tr[i, :2].copy(), 0.0, 0
                worst = max(worst, float(np.linalg.norm(tr[i, :2] - start)))
                n += 1
            else:
                if start is not None and n >= 2:
                    runs.append(worst)
                start = None
        if start is not None and n >= 2:
            runs.append(worst)
    return dict(max_mm=round(1000 * max(runs), 1) if runs else 0.0,
                mean_mm=round(1000 * float(np.mean(runs)), 1) if runs else 0.0, runs=len(runs),
                skate_mm_per_frame=None if scale is not None and not skate[0].size else round(1000 * float(np.mean(skate)), 2),
                lowest_sole_mm=round(1000 * lowest, 1))


def stats(arm):
    """Triangles (after modifiers) of a figure with its props."""
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for o in parts(arm):
        if o.type == 'MESH':
            me = o.evaluated_get(dg).data
            n += sum(len(p.vertices) - 2 for p in me.polygons)
    return n


