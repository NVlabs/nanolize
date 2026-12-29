"""H533–783. The aircraft and the returning Sun in one frame.

Restaged from the note: the close view that continues S4. A tracking plate
from another aircraft, below 001 on the solar ray, 120 mm. The Sun stands
74 degrees up and astern, so the lens looks up past the tail: the diamond
sits just clear of the tail cone, swells to a thin crescent and drifts into
clear air while daylight comes back along the belly from tail to nose and
the four exits burn. Everything below is keyed into the file.

Aircraft metres from the straight nose, +X aft, +Y starboard, +Z up.
"""
import sys
from math import atan2, cos, sin, radians, pi
import bpy
import numpy as np
from mathutils import Vector, Quaternion

import base
import filmlook
import tremble

N = 251
MM = 120.
STOP = 5.6
SLANT = 311.                  # lens to the tail tip, m
BETA = 30.                    # the nose points this far above screen right
# Where the white point and the tail tip sit in the frame (from left, from
# top) at the two cuts. The point leaves the tail for clear air; 001 only drifts.
SUN_IN, SUN_OUT = (.416, .630), (base.BRIDGE[0] + .002, base.BRIDGE[1] + .002)
TAIL_IN, TAIL_OUT = (.432, .640), (.430, .668)
EV_IN = base.EXPOSURE['S4'] - base.EXPOSURE['S5']      # open on S4's stop
EV_CLOSE = -.42
GRAIN = .65
CRESCENT = .17                # solar radii uncovered at the last frame
PHOTOSPHERE = 100.
POWER = 760.                  # each strip of lit country, W


def _ease(t):
    # Under way at both cuts.
    return .72*t + .28*t*t


def _camera(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'QUATERNION'
    cam.delta_location = (0, 0, 0)
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = MM
    data.shift_x = data.shift_y = 0.
    data.clip_start = 1.
    data.clip_end = max(data.clip_end, 1.2e6)
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    data.dof.focus_distance = SLANT
    filmlook.dof(cam, 'medium', fstop=STOP)
    cu = base.CONTACT_UNIT
    point = Vector((cu.x, cu.y, 0))*base.SOLAR_R - Vector((0, 0, base.SKY_D))
    fwd = base.Q.inverted() @ base.world((-1, 0, 0))
    roll = Quaternion((0, 0, 1), atan2(fwd.y, fwd.x) - radians(BETA))
    aim = roll.inverted() @ point
    previous = None
    # The aft end of the tail cone, from the loft itself.
    hull = bpy.data.objects[base.JET + '.Monocoque']
    last = max(hull.data.vertices, key=lambda v: v.co.x).co
    tip = base.jet().matrix_world @ (base.jet().matrix_world.inverted() @ hull.matrix_world @ last)
    print('S5DBG tail tip', tuple(round(v, 2) for v in base.local(tip)))

    def ray(uv):
        return Vector(((uv.x - .5)*36, (.5 - uv.y)*20.25, -MM))

    for frame in range(-2, N + 4):
        t = (frame - 1) / (N - 1)
        q = base.Q @ roll @ ray(Vector(SUN_IN).lerp(Vector(SUN_OUT), t)).rotation_difference(aim)
        to_tip = (q @ ray(Vector(TAIL_IN).lerp(Vector(TAIL_OUT), _ease(t)))).normalized()
        p = tip - SLANT*to_tip
        if previous is not None and previous.dot(q) < 0:
            q.negate()
        previous = q
        cam.location = p
        cam.rotation_quaternion = q
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_quaternion', frame=frame)
    a = cam.animation_data
    for c in base._curves(a.action, a.action_slot):
        c.extrapolation = 'LINEAR'
        for key in c.keyframe_points:
            key.interpolation = 'LINEAR'
        c.update()


def _curve(owner, socket):
    a = owner.animation_data
    if not a or not a.action:
        return None
    path = socket.path_from_id('default_value')
    return [c for c in base._curves(a.action, a.action_slot) if c.data_path == path]


def _stretch(owner):
    """The slow change of the sky keeps its course over the longer shot."""
    a = owner.animation_data
    if not a or not a.action:
        return
    k = (N - 1) / 82.
    for c in base._curves(a.action, a.action_slot):
        for p in c.keyframe_points:
            for v in (p.co, p.handle_left, p.handle_right):
                v.x = 1 + (v.x - 1)*k
        c.update()


def _value(tree, name, keys, at=(0, 0)):
    n = tree.nodes.new('ShaderNodeValue')
    n.name = n.label = name
    n.location = at
    for f, v in keys:
        n.outputs[0].default_value = v
        n.outputs[0].keyframe_insert('default_value', frame=f)
    a = tree.animation_data
    for c in base._curves(a.action, a.action_slot):
        if c.data_path == n.outputs[0].path_from_id('default_value'):
            c.extrapolation = 'LINEAR'
            for k in c.keyframe_points:
                k.interpolation = 'LINEAR'
            c.update()
    return n.outputs[0]


class _G:
    """A few node helpers, laid out left to right."""
    def __init__(self, tree):
        self.t, self.x = tree, -1800

    def _at(self, n):
        self.x += 150
        n.location = (self.x, -120*((self.x//150) % 4))
        return n

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        else:
            sock.default_value = v

    def m(self, op, a, b=None, c=None):
        n = self._at(self.t.nodes.new('ShaderNodeMath'))
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[i], v)
        return n.outputs[0]

    def step(self, v, lo, hi, a=0., b=1.):
        n = self._at(self.t.nodes.new('ShaderNodeMapRange'))
        n.interpolation_type = 'SMOOTHSTEP'
        for i, x in enumerate((v, lo, hi, a, b)):
            self.put(n.inputs[i], x)
        return n.outputs[0]

    def dot(self, v, axis):
        n = self._at(self.t.nodes.new('ShaderNodeVectorMath'))
        n.operation = 'DOT_PRODUCT'
        self.put(n.inputs[0], v)
        n.inputs[1].default_value = axis
        return n.outputs['Value']

    def scale(self, v, s):
        n = self._at(self.t.nodes.new('ShaderNodeVectorMath'))
        n.operation = 'SCALE'
        self.put(n.inputs[0], v)
        self.put(n.inputs['Scale'], s)
        return n.outputs[0]

    def add(self, a, b):
        n = self._at(self.t.nodes.new('ShaderNodeVectorMath'))
        n.operation = 'ADD'
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]


# ------------------------------------------------------------- the Sun
def _sun():
    """The photosphere behind the Moon. The Moon uncovers a thin crescent."""
    root = base.solar()
    kids = list(root.children_recursive)
    moon = next((o for o in kids if 'moon' in o.name.lower()), None)
    print('S5DBG solar', [(o.name, tuple(round(v, 4) for v in o.location)) for o in kids])
    if moon is None:
        return
    n = 256
    v = [(0, 0, 0)] + [(cos(2*pi*i/n), sin(2*pi*i/n), 0) for i in range(n)]
    f = [(0, i + 1, (i + 1) % n + 1) for i in range(n)]
    me = bpy.data.meshes.new('S5_Photosphere')
    me.from_pydata(v, [], f)
    ob = bpy.data.objects.new('S5_Photosphere', me)
    for c in moon.users_collection:
        c.objects.link(ob)
    ob.parent = root
    ob.location = (0, 0, moon.location.z - .004)
    ob.visible_diffuse = ob.visible_shadow = ob.visible_volume_scatter = False
    mat = bpy.data.materials.new('S5_Photosphere')
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    t = mat.node_tree
    t.nodes.clear()
    g = _G(t)
    co = t.nodes.new('ShaderNodeTexCoord')
    co.location = (-2000, 0)
    r = t.nodes.new('ShaderNodeVectorMath')
    r.operation = 'LENGTH'
    r.location = (-1850, 0)
    t.links.new(co.outputs['Object'], r.inputs[0])
    rr = g.m('MULTIPLY', r.outputs['Value'], r.outputs['Value'])
    mu = g.m('SQRT', g.m('MAXIMUM', g.m('SUBTRACT', 1., rr), 0.))
    limb = g.m('MULTIPLY_ADD', mu, .55*PHOTOSPHERE, .45*PHOTOSPHERE)
    em = t.nodes.new('ShaderNodeEmission')
    em.location = (0, 0)
    em.inputs['Color'].default_value = (1., .955, .88, 1.)
    t.links.new(limb, em.inputs['Strength'])
    out = t.nodes.new('ShaderNodeOutputMaterial')
    out.location = (220, 0)
    t.links.new(em.outputs[0], out.inputs['Surface'])
    me.materials.append(mat)
    # Away from the point of contact, a little faster as it goes.
    ang = base.CONTACT_ANGLE
    for frame in range(-3, N + 6, 4):
        t_ = max(0., (frame + 6) / (N + 5))
        w = CRESCENT*(.22*t_ + .78*t_*t_)
        moon.delta_location = (-w*cos(ang), -w*sin(ang), 0)
        moon.keyframe_insert('delta_location', frame=frame)
    # The corona goes under as the sky comes up.
    for o in kids:
        if 'corona' not in o.name.lower() or o.type != 'MESH':
            continue
        for mat in {s.material for s in o.material_slots if s.material}:
            em = next((x for x in mat.node_tree.nodes if x.type == 'EMISSION'), None)
            if em is None:
                continue
            s = em.inputs['Strength']
            if s.is_linked:
                src = s.links[0].from_socket
                fade = _value(mat.node_tree, 'S5_Corona', ((1, 1.), (90, .86), (N, .34)),
                              (em.location.x - 400, em.location.y - 300))
                mul = mat.node_tree.nodes.new('ShaderNodeMath')
                mul.operation = 'MULTIPLY'
                mul.location = (em.location.x - 200, em.location.y - 300)
                mat.node_tree.links.new(src, mul.inputs[0])
                mat.node_tree.links.new(fade, mul.inputs[1])
                mat.node_tree.links.new(mul.outputs[0], s)
            else:
                v0 = s.default_value
                for f_, k in ((1, 1.), (90, .86), (N, .34)):
                    s.default_value = v0*k
                    s.keyframe_insert('default_value', frame=f_)
            print('S5DBG corona fade on', mat.name)


def _rekey(tree, name, keys):
    """Replace what a set curve does from frame 1 on; keys are (frame, factor of its value at 1 or None, value)."""
    node = tree.nodes.get(name)
    if node is None:
        return
    for c in _curve(tree, node.outputs[0]) or ():
        v1 = c.evaluate(1)
        for k in [k for k in c.keyframe_points if k.co.x > .5][::-1]:
            c.keyframe_points.remove(k)
        for f, v in [(1, v1)] + list(keys):
            k = c.keyframe_points.insert(f, v)
            k.interpolation = 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        c.update()
        print('S5DBG', name, [tuple(round(x, 3) for x in k.co) for k in c.keyframe_points][-4:])


def _sky(sc):
    rim = bpy.data.materials.get(base.RIM_MAT)
    if rim:
        _stretch(rim.node_tree)
        _rekey(rim.node_tree, 'Partial', ((126, .70), (N, .92)))
        _rekey(rim.node_tree, 'Gain', ((60, 1.06), (150, 1.45), (N, 2.0)))
    if sc.world and sc.world.node_tree:
        _stretch(sc.world.node_tree)


# ----------------------------------------------------------- the exits
def _exits(jet):
    """(x, y, z, radius) of the four round exits, in aircraft metres."""
    inv = jet.matrix_world.inverted()
    found = []
    for ob in jet.children_recursive:
        if ob.type != 'MESH' or not ob.name.endswith('OlympusPair'):
            continue
        co = np.empty((len(ob.data.vertices), 3), 'f')
        ob.data.vertices.foreach_get('co', co.ravel())
        m = np.array(inv @ ob.matrix_world)
        co = co @ m[:3, :3].T + m[:3, 3]
        ring = co[co[:, 0] > co[:, 0].max() - .01]
        mid = .5*(ring[:, 1].min() + ring[:, 1].max())
        for part in (ring[ring[:, 1] < mid], ring[ring[:, 1] >= mid]):
            y = .5*(part[:, 1].min() + part[:, 1].max())
            z = .5*(part[:, 2].min() + part[:, 2].max())
            r = .5*(part[:, 2].max() - part[:, 2].min())
            found.append((float(part[:, 0].max()), float(y), float(z), float(r), ob))
    print('S5DBG exits', [tuple(round(v, 3) for v in e[:4]) for e in found])
    return found


def _flame_material(r, seed):
    """Thin burning gas behind a dry exit: emission in depth, nothing solid."""
    mat = bpy.data.materials.new('S5_Cruise flame')
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.clear()
    g = _G(t)
    co = t.nodes.new('ShaderNodeTexCoord')
    co.location = (-2200, 0)
    P = co.outputs['Object']
    x = g.dot(P, (1, 0, 0))
    y = g.dot(P, (0, 1, 0))
    z = g.dot(P, (0, 0, 1))
    s = g.m('MULTIPLY', x, 1/(2*r))                       # diameters aft of the lip
    rho = g.m('DIVIDE', g.m('ADD', g.m('MULTIPLY', y, y), g.m('MULTIPLY', z, z)), r*r)
    flow = _value(t, 'Flow', ((0, seed*7.3), (N + 1, seed*7.3 + (N + 1)*.085)), (-2200, -300))
    noise = t.nodes.new('ShaderNodeTexNoise')
    noise.noise_dimensions = '4D'
    noise.location = (-2000, -300)
    stretch = t.nodes.new('ShaderNodeVectorMath')
    stretch.operation = 'MULTIPLY'
    stretch.location = (-2200, -500)
    t.links.new(P, stretch.inputs[0])
    stretch.inputs[1].default_value = (.9, 3.4, 3.4)
    t.links.new(stretch.outputs[0], noise.inputs['Vector'])
    t.links.new(flow, noise.inputs['W'])
    noise.inputs['Scale'].default_value = 1.6
    noise.inputs['Detail'].default_value = 3.
    noise.inputs['Roughness'].default_value = .6
    lick = g.m('MULTIPLY_ADD', noise.outputs['Fac'], .9, .55)   # about 0.75 to 1.25
    # The core narrows downstream and breathes a little with the gas.
    w = g.m('MAXIMUM', g.m('MULTIPLY_ADD', s, -.17, .56), .12)
    w = g.m('MULTIPLY', w, g.m('MULTIPLY_ADD', noise.outputs['Fac'], .5, .75))
    radial = g.m('EXPONENT', g.m('MULTIPLY', g.m('DIVIDE', rho, g.m('MULTIPLY', w, w)), -1.))
    axial = g.m('MULTIPLY', g.m('EXPONENT', g.m('MULTIPLY', g.m('MAXIMUM', s, 0.), -(2.2, 2.5, 2.3, 2.65)[seed % 4])),
                g.step(s, -.10, .10))
    # Two faint knots of the under-expanded jet close to the lip.
    knot = g.m('MULTIPLY_ADD', g.m('COSINE', g.m('MULTIPLY', s, 2*pi/.46)), .2, 1.)
    burn = _value(t, 'Burn', ((1, 1.), (N, .92)), (-2200, -700))
    blue = g.m('MULTIPLY', g.m('MULTIPLY', g.m('MULTIPLY', radial, axial),
                               g.m('MULTIPLY', knot, lick)), g.m('MULTIPLY', burn, (12.4, 11., 12.9, 11.6)[seed % 4]))
    tint = t.nodes.new('ShaderNodeMixRGB')
    tint.location = (-300, 200)
    tint.inputs[1].default_value = (.66, .82, 1., 1.)
    tint.inputs[2].default_value = (.40, .27, .95, 1.)
    t.links.new(g.step(s, .12, 1.1), tint.inputs[0])
    cool = g.scale(tint.outputs[0], blue)
    # Deep in the pipe the turbine glows warm.
    bore = g.m('MULTIPLY', g.m('MULTIPLY', g.step(s, -.02, -.5), g.step(s, -1.35, -1.0)),
               g.m('EXPONENT', g.m('MULTIPLY', rho, -2.2)))
    warm = g.scale((1., .40, .11), g.m('MULTIPLY', bore, g.m('MULTIPLY', burn, 1.6)))
    em = t.nodes.new('ShaderNodeEmission')
    em.location = (g.x + 400, 0)
    t.links.new(g.add(cool, warm), em.inputs['Color'])
    em.inputs['Strength'].default_value = 1.
    out = t.nodes.new('ShaderNodeOutputMaterial')
    out.location = (g.x + 600, 0)
    t.links.new(em.outputs[0], out.inputs['Volume'])
    return mat


def _flames(sc, jet):
    group = bpy.data.collections.new('S5_Flames')
    sc.collection.children.link(group)
    pods = bpy.data.collections.new('S5_Nacelle lips')
    sc.collection.children.link(pods)
    n = 28
    for i, (x, y, z, r, pod) in enumerate(_exits(jet)):
        if pod.name not in pods.objects:
            pods.objects.link(pod)
        x0, x1, rad = -1.5, 2.6*2*r, 1.3*r
        v = [(xx, rad*cos(2*pi*j/n), rad*sin(2*pi*j/n)) for xx in (x0, x1) for j in range(n)]
        f = [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
        f += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2*n))]
        me = bpy.data.meshes.new('S5_Flame %d' % (i + 1))
        me.from_pydata(v, [], f)
        ob = bpy.data.objects.new(me.name, me)
        group.objects.link(ob)
        ob.parent = jet
        ob.location = (x, y, z)
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        me.materials.append(_flame_material(r, i + 1))
        # A weak warm light on the lip that the gas leaves.
        d = bpy.data.lights.new('S5_Lip glow %d' % (i + 1), 'POINT')
        d.shadow_soft_size = .28
        d.color = (1., .56, .30)
        lamp = bpy.data.objects.new(d.name, d)
        group.objects.link(lamp)
        lamp.parent = jet
        lamp.location = (x + .5, y, z)
        lamp.light_linking.receiver_collection = pods
        for f_, e in ((1, 95.), (110, 70.), (N, 30.)):
            d.energy = e
            d.keyframe_insert('energy', frame=f_)


# --------------------------------------------------- the light comes back
def _daylight(sc):
    """The country behind has left the shadow: its light climbs the belly, tail first.
    Eight broad strips of lit ground far aft and below, each with a narrow spread,
    come up one after the other, so the edge of the light travels along the metal."""
    group = bpy.data.collections.new('S5_Lit country')
    sc.collection.children.link(group)
    back, deep = 15., 23.
    beam = base.world((-back, 0., deep)).normalized()
    turn = beam.to_track_quat('-Z', 'Y').to_euler()
    for i in range(8):
        station = 60. - 8.2*i
        d = bpy.data.lights.new('S5_Lit country %d' % (i + 1), 'AREA')
        d.shape = 'RECTANGLE'
        d.size, d.size_y = 46., 9.
        d.spread = radians(38.)
        d.color = (1., .90, .75)
        ob = bpy.data.objects.new(d.name, d)
        group.objects.link(ob)
        ob.location = base.world((station + back, 0., -deep - 1.))
        ob.rotation_euler = turn
        first = 16 + 24*i
        for f, e in ((first - 30, 0.), (first, 0.), (first + 42, POWER), (N + 4, POWER)):
            d.energy = e
            d.keyframe_insert('energy', frame=f)
        a = d.animation_data
        for c in base._curves(a.action, a.action_slot):
            for k in c.keyframe_points:
                k.interpolation = 'BEZIER'
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
            c.update()


def _exposure(sc):
    sc.view_settings.exposure += EV_IN
    e = sc.view_settings.exposure
    for f, v in ((1, e), (70, e), (N, e + EV_CLOSE)):
        sc.view_settings.exposure = v
        sc.keyframe_insert('view_settings.exposure', frame=f)
    sc.view_settings.exposure = e
    grain = sc.node_tree.nodes.get('FILM_lens_grain') if sc.use_nodes else None
    if grain:
        grain.inputs[0].default_value = GRAIN


def _layers():
    # Keep the shared geometry in H_SHARED. Also link the actual carriers
    # of the shot's animated materials to the layers that furnish them.
    layers = {base.RIM_MAT: 'RIM', 'HULL_EMIT_Daylight on red': 'HULL'}
    for ob in bpy.data.collections['H_SHARED'].objects:
        if ob.active_material is None:
            continue
        name = layers.get(ob.active_material.name)
        if name:
            group = bpy.data.collections.get(name)
            if group and ob.name not in group.objects:
                group.objects.link(ob)


def _air(sc, cam, jet):
    """The lens rides another aircraft; 001 has a little life of her own."""
    # The air comes in stretches: both aircraft fly through the same calm and
    # the same rougher patches, each answering in its own way (own seed).
    # Full strength at the head, around the middle and at the tail.
    knots = ((1, 1.), (16, 1.), (36, .30), (60, .38), (80, 1.), (96, .85), (110, .42), (119, 1.), (134, 1.),
             (150, .30), (176, .34), (192, .95), (206, .50), (222, .30), (238, 1.), (N, 1.))
    def swell(f):
        f = float(f)
        if f <= knots[0][0] or f >= knots[-1][0]:
            return 1.
        for (f0, v0), (f1, v1) in zip(knots, knots[1:]):
            if f0 <= f <= f1:
                u = .5 - .5*cos(pi*(f - f0)/(f1 - f0))
                return v0 + (v1 - v0)*u
        return 1.
    got = tremble.bake(cam, frames=N, seed=383, preset='chase', strength=1.2, envelope=swell)
    print('S5DBG cam', got['say'])
    got = tremble.bake(jet, frames=N, seed=1973, preset='mount', strength=4.2, camera=cam, envelope=swell)
    print('S5DBG jet', got['say'])
    # The elevons work by a hair: trim in common, a little against each other.
    rng = np.random.default_rng(630)
    frames = list(range(-6, N + 12, 9))
    def walk(size):
        w = np.cumsum(rng.normal(0, 1, len(frames)))
        w -= np.linspace(w[0], w[-1], len(w))*.6
        return size*w/max(1e-6, np.abs(w).max())
    common = walk(radians(.55))
    for sign, side in ((-1, 'Port'), (1, 'Starboard')):
        against = walk(radians(.35))
        for ob in jet.children_recursive:
            if 'Elevon' not in ob.name or side not in ob.name:
                continue
            own = walk(radians(.12))
            y0 = ob.rotation_euler.y
            for f, a, b, c in zip(frames, common, against, own):
                ob.rotation_euler.y = y0 + a + sign*b + c
                ob.keyframe_insert('rotation_euler', index=1, frame=f + int(rng.integers(-2, 3)))
            ob.rotation_euler.y = y0


def apply():
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, N
    cam, jet = sc.camera, base.jet()
    bpy.context.view_layer.update()
    _camera(cam)
    _layers()
    _sky(sc)
    _sun()
    _flames(sc, jet)
    _daylight(sc)
    _exposure(sc)
    _air(sc, cam, jet)
    filmlook.motion_blur(sc)
    cap, tree = sc.cycles.samples, sc.cycles.use_light_tree
    filmlook.quality(sc, 'medium', threshold=.030)
    sc.cycles.samples, sc.cycles.use_light_tree = cap, tree
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 2
    sc.frame_set(sc.frame_current)
