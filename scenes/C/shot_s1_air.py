"""S1 · the air between two aircraft.

The camera ship wanders and is brought back (kit tremble, seeded noise, keyed on the
delta transforms of CAM_S1); the aircraft changes its attitude by a hair about its own
centre of gravity with another seed; the elevons answer the fast part of that.
Calm in clear air, a bump or two while the ice passes (frames 24-72 and 80-108).
Frame 1 is untouched: every series starts from rest there.
"""
import math
import sys

import tremble

FRAMES = 112
CAM_SEED, JET_SEED = 23, 12
CG = (31.0, 0.0, -0.8)            # aircraft coordinates, metres aft of the nose

# sizes: % of the frame width (rms, rms, largest bump), roll in degrees, metres
tremble.PRESETS['s1_ship'] = dict(
    tremble.PRESETS['chase'], slow=(.37, .29), fast=(.034, .027), bump=(.09, .06),
    roll=(.15, .02, .05), loc_slow=(.10, .16, .06), gust_every=1.3, calm=.2,
    bump_every=1.3, recentre=.7)
tremble.PRESETS['s1_jet'] = dict(
    tremble.PRESETS['mount'], slow=(.17, .12), fast=(.030, .022), bump=(.10, .05),
    roll=(.12, .02, .05), loc_slow=(.04, .10, 0), loc_fast=(0, .028, 0), slow_hz=.4, gust_every=1.3, calm=.2,
    bump_every=1.3)


def _smooth(a, b, x):
    t = max(0., min(1., (x - a) / (b - a)))
    return t * t * (3. - 2. * t)


def cloud(f):
    """How much ice is around the two aircraft, 0 to 1."""
    first = _smooth(24, 36, f) * (1. - _smooth(60, 72, f))
    second = _smooth(80, 88, f) * (1. - _smooth(98, 108, f))
    return max(first, second)


def envelope(calm):
    return lambda f: _smooth(1., 14., f) * (calm + (1. - calm) * cloud(f))


def scan(seeds=range(1, 41), preset='s1_ship', calm=.42):
    """Plain Python: which seed puts its gusts and bumps where the ice is."""
    env = envelope(calm)
    rows = []
    for seed in seeds:
        ch = tremble.channels(FRAMES + 2, seed, preset)
        out = {}
        for k in ('pitch', 'yaw'):
            px = [38.4 * v * env(i / 4.) for i, v in enumerate(ch[k])][::4]
            fast = tremble._fast(px, 24)
            mid = fast[50:63]
            calm_part = fast[4:24] + fast[73:80]
            reg = tremble.regularity(px, 24)
            out[k] = (max(px) - min(px), math.sqrt(sum(v*v for v in mid)/len(mid)),
                      math.sqrt(sum(v*v for v in calm_part)/len(calm_part)),
                      max(abs(px[i+1]-px[i]) for i in range(len(px)-1)),
                      tremble.irregular(reg, FRAMES), px[56], px[112])
        rows.append((seed, out))
    return rows


def _curve_values(obj, path):
    cs = sorted(tremble._curves(obj, (path,)), key=lambda c: c.array_index)
    return cs


def apply(scene, cam):
    import bpy
    from mathutils import Euler, Matrix, Vector
    import base

    got = tremble.bake(cam, frames=FRAMES, seed=CAM_SEED, preset='s1_ship',
                       envelope=envelope(.42))
    print('S1 AIR camera:', got['say'])

    jet = base.jet()
    scene.frame_set(scene.frame_current)
    bpy.context.view_layer.update()
    A = cam.matrix_world.to_3x3().normalized()
    J = jet.matrix_world.to_3x3().normalized()
    got = tremble.bake(jet, frames=FRAMES, seed=JET_SEED, preset="s1_jet", strength=1.4,
                       camera=cam, location=False, envelope=envelope(.30),
                       samples=True)
    print('S1 AIR aircraft:', got['say'])
    s = got['samples']
    times = s['frame']
    arm = J @ Vector(CG)
    Ai = A.inverted()
    local = []
    for i, t in enumerate(times):
        small = Euler((s['pitch'][i], s['yaw'][i], s['roll'][i]), 'XYZ').to_matrix()
        turn = A @ small @ Ai
        # the attitude changes about the centre of gravity, not about the nose
        jet.delta_location = arm - turn @ arm + A @ Vector((s['right'][i], s['up'][i], 0.))
        jet.keyframe_insert('delta_location', frame=t)
        w = J.inverted() @ (A @ Vector((s['pitch'][i], s['yaw'][i], s['roll'][i])))
        local.append((w.y, w.x))          # nose up, starboard side (+Y) up
    for fc in tremble._curves(jet, ('delta_location',)):
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'

    # Elevons: the fast part of the disturbance, answered a tenth of a second late.
    n, half = len(local), 40

    def fast(col):
        xs = [v[col] for v in local]
        out = []
        for i in range(n):
            a, b = max(0, i - half), min(n, i + half + 1)
            out.append(xs[i] - sum(xs[a:b]) / (b - a))
        return out
    pitch, roll = fast(0), fast(1)
    lag = 10
    peak = max(max(abs(v) for v in pitch), max(abs(v) for v in roll), 1e-9)
    gain = .020 / peak
    inv = jet.matrix_world.inverted()
    count = 0
    for ob in jet.children:
        if '.Elevon' not in ob.name or ob.rotation_mode != 'XYZ':
            continue
        if tremble._curves(ob, ('delta_rotation_euler',)):
            continue
        centre = sum((inv @ (ob.matrix_world @ Vector(c)) for c in ob.bound_box), Vector()) / 8.
        side = 1. if centre.y > 0 else -1.
        outer = min(1., abs(centre.y) / 9.)     # the outer pairs carry the roll
        for f in range(0, FRAMES + 2):
            i = max(0, min(n - 1, (f - times[0]) * 4 - lag))
            i = int(round(i))
            # smoothed over half a frame either side: a jack, not a string
            a, b = max(0, i - 2), min(n, i + 3)
            p = sum(pitch[a:b]) / (b - a)
            r = sum(roll[a:b]) / (b - a)
            ob.delta_rotation_euler = (0., gain * (p - .8 * side * outer * r), 0.)
            ob.keyframe_insert('delta_rotation_euler', index=1, frame=f)
        for fc in tremble._curves(ob, ('delta_rotation_euler',)):
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
        count += 1
    print('S1 AIR elevons keyed:', count, 'largest %.2f degrees' % math.degrees(.020 * 1.8))
    return got
