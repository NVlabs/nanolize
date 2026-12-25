# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Ballistic grains, without drag or mutual contact. The shot keeps keys and instances."""
import math

import numpy as np


def _at(p, v, t, g):
    q = p + v * t[:, None]
    q[:, 2] -= g * t * t / 2
    return q


def _strike(p, v, g, boxes, lifetime):
    """First contact along the parabola, even across a box thinner than one frame's travel.
    A rough, perfectly inelastic contact takes all the speed. On a side or underside the
    grain falls straight down from there, until the highest top below it."""
    stop = np.full(len(p), float(lifetime))
    floor = np.full(len(p), -np.inf)
    for lo, hi in boxes:
        def face(t, axis, top=False):
            hit = (t >= 0) & (t <= stop)
            q = _at(p, v, np.where(hit, t, 0), g)
            for i in range(3):
                if i != axis:
                    hit &= (q[:, i] >= lo[i]) & (q[:, i] <= hi[i])
            stop[hit] = t[hit]
            floor[hit] = hi[2] if top else -np.inf

        for i in (0, 1):
            speed = v[:, i]
            dist = np.where(speed > 0, lo[i], hi[i]) - p[:, i]
            face(np.divide(dist, speed, out=np.full_like(speed, -1), where=speed != 0), i)
        for height, sign in ((lo[2], -1), (hi[2], 1)):   # underside on the rise, top on the way down
            d = v[:, 2] ** 2 + 2 * g * (p[:, 2] - height)
            t = (v[:, 2] + sign * np.sqrt(np.maximum(d, 0))) / g
            face(np.where(d >= 0, t, -1), 2, top=sign == 1)
    hit = _at(p, v, stop, g)
    for lo, hi in boxes:
        above = (hit[:, 2] >= hi[2]) & np.all((hit[:, :2] >= lo[:2]) & (hit[:, :2] <= hi[:2]), axis=1)
        floor[above] = np.maximum(floor[above], hi[2])
    return stop, floor


def bake(spec, folder):
    """Release count grains over emit, with a uniform source ball and normal spread on each velocity axis."""
    import channels

    n, g, fps = spec['count'], spec['gravity'], spec['fps']
    source = np.array(spec['source'], float)
    lo, hi = np.array(spec['box'], float)
    boxes = []
    for wall in spec['strikes']:
        a, b = np.array(wall['box'], float)
        # Offset each face by one radius. Edges and corners stay square.
        a, b = a - spec['grain_m'], b + spec['grain_m']
        if np.linalg.norm(source - np.clip(source, a, b)) < spec['radius']:
            raise ValueError('grain source overlaps ' + wall['name'])
        boxes.append((a, b))

    # Each draw has its own stream. The cheaper bake samples the first grains of the full one.
    times, axes, radii, speeds = map(np.random.default_rng, np.random.SeedSequence(spec['seed']).spawn(4))
    born = times.integers(*spec['emit'], size=n, endpoint=True)
    gone = born + math.ceil(spec['lifetime_s'] * fps)
    direction = axes.normal(size=(n, 3))
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    p = source + direction * (spec['radius'] * np.cbrt(radii.random((n, 1))))
    v = speeds.normal(spec['velocity'], spec['spread_m_s'], size=(n, 3))
    stop, floor = _strike(p, v, g, boxes, spec['lifetime_s'])
    frames = range(spec['first'], spec['last'] + 1)
    keys = np.empty((len(frames), n, 3), np.float32)
    report = []
    for i, f in enumerate(frames):
        # The age includes any warm-up before the first saved frame.
        age = np.clip((f - born) / fps, 0, spec['lifetime_s'])
        t = np.minimum(age, stop)
        q = _at(p, v, t, g)
        falling = age >= stop
        z = q[:, 2] - g * (age - t) ** 2 / 2
        q[falling, 2] = np.maximum(z, floor)[falling]
        speed = v.copy()
        speed[:, 2] -= g * t
        speed[falling] = 0
        down = falling & (z > floor)
        speed[down, 2] = -g * (age - t)[down]
        # Check the apex too. A grain that left through the lid between frames stays gone.
        apex = np.clip(v[:, 2] / g, 0, t)
        out = np.any((q < lo) | (q > hi), axis=1) | (p[:, 2] + apex * (v[:, 2] - g * apex / 2) > hi[2])
        gone[out] = np.minimum(gone[out], f)
        live = (born <= f) & (f < gone)
        keys[i] = q
        report.append(dict(frame=f, amount=float(live.sum()),
                           reach_m=float(np.linalg.norm(q[live] - source, axis=1).max(initial=0)),
                           peak_m_s=float(np.linalg.norm(speed[live], axis=1).max(initial=0))))
    channels._write_npz(str(folder / 'grains.npz'), [('keys', keys), ('born', born), ('gone', gone)])
    return report


def build(spec, folder, name, material):
    """One point per grain with a fixed index. Only live points instance geometry."""
    import bpy
    import channels
    import sim

    with np.load(folder / 'grains.npz', allow_pickle=False) as data:
        keys, born, gone = data['keys'], data['born'], data['gone']
    n = spec['count']
    if keys.shape != (spec['last'] - spec['first'] + 1, n, 3) or born.shape != (n,) or gone.shape != (n,):
        raise ValueError('wrong grain count or frame range in ' + str(folder))
    ob = sim._mesh_obj(name, keys[0])
    ob.shape_key_add(name='Basis')
    shapes = ob.data.shape_keys
    shapes.use_relative = False
    for i, co in enumerate(keys[1:], 1):
        key = ob.shape_key_add(name='f%d' % (i + spec['first']), from_mix=False)
        key.interpolation = 'KEY_LINEAR'
        key.data.foreach_set('co', co.ravel())
    channels.bake(shapes, 'eval_time', [k.frame for k in shapes.key_blocks], spec['fps'],
                  first_frame=spec['first'], fps=spec['fps'])
    for attr, values in (('born', born), ('gone', gone)):
        ob.data.attributes.new(attr, 'FLOAT', 'POINT').data.foreach_set('value', values.astype(np.float32))
    grain = sim._ico(name + '_grain', spec['grain_m'])
    if material is not None:
        grain.data.materials.append(material)
    group, start, end = sim._gn(name)
    # Keep the same instances over the shutter while their positions interpolate.
    frame = sim._m(group, 'ROUND', group.nodes.new('GeometryNodeInputSceneTime').outputs['Frame'])
    after = sim._m(group, 'SUBTRACT', 1, sim._m(group, 'LESS_THAN', frame, sim._attr(group, 'born')))
    before = sim._m(group, 'LESS_THAN', frame, sim._attr(group, 'gone'))
    instances = sim._instance(group, start.outputs[0], grain, end)
    group.links.new(sim._m(group, 'MULTIPLY', after, before), instances.inputs['Selection'])
    ob.modifiers.new(name, 'NODES').node_group = group
    scene = bpy.context.scene
    scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)
    return [ob, grain]
