# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Read the same frozen simulation in a set preview, a lock and the farm.

Only the VDB sequence stays external. Blender 4.5 packs its first frame only. The farm worker changes
the root of that sequence on open. Frame selection is native even for negative handles, with scripts off.
"""
import json
from pathlib import Path

import bpy
import numpy as np

import sim
from . import files, reel, require, verify


def material(item):
    name = item['part']
    kind = item['spec']['regime']
    color = (*item['color'], 1)
    if kind != 'gas':
        mat = sim._water(name) if kind == 'liquid' else bpy.data.materials.new(name)
        sim._principled(mat).inputs['Base Color'].default_value = color
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    gas = nt.nodes.new('ShaderNodeVolumePrincipled')
    gas.inputs['Color'].default_value = color
    gas.inputs['Density'].default_value = item['density']
    gas.inputs['Density Attribute'].default_value = 'density'
    if item.get('emission'):
        # Only burning cells give off light. The smoke continues after the fuel stops.
        flame = nt.nodes.new('ShaderNodeAttribute')
        flame.attribute_name = 'flame'
        rgb = item['emission']
        gas.inputs['Emission Color'].default_value = (*(v / max(rgb) for v in rgb), 1)
        nt.links.new(sim._m(nt, 'MULTIPLY', flame.outputs['Fac'], max(rgb)), gas.inputs['Emission Strength'])
    nt.links.new(gas.outputs[0], nt.nodes.new('ShaderNodeOutputMaterial').inputs['Volume'])
    return mat


def objects(item, folder):
    spec, name = item['spec'], item['part']
    mat = material(item)
    if spec['regime'] == 'grains':
        from . import grains
        return grains.build(spec, folder, name, mat)
    if spec['regime'] == 'gas':
        v = bpy.data.volumes.new(name)
        v.filepath = str(folder / 'f0001.vdb')
        v.is_sequence, v.sequence_mode = True, 'CLIP'
        v.frame_start = spec['first']
        v.frame_duration = spec['last'] - spec['first'] + 1
        v.velocity_unit = 'SECOND'
        v.materials.append(mat)
        return [sim._link(bpy.data.objects.new(name, v))]

    # FLIP changes the topology. Never interpolate two unrelated surfaces or show the solver's box.
    obs = []
    for f, path in enumerate(files(spec), spec['first']):
        with np.load(folder / path, allow_pickle=False) as cache:
            if not len(cache['faces']):
                continue
            ob = sim._mesh_obj('%s_%04d' % (name, f), cache['vertices'], cache['faces'], smooth=True, material=mat)
        ob['c2v_frame'] = f
        for t in [f - 1, f, f + 1]:
            ob.hide_render = ob.hide_viewport = t != f
            ob.keyframe_insert('hide_render', frame=t)
            ob.keyframe_insert('hide_viewport', frame=t)
        obs.append(ob)
    return obs


def store():
    return Path.home() / 'work' / 'medium'


def worker_store(run):
    # A variant or look experiment reuses the source scene's locks and cache.
    if json.loads((run / 'sched.json').read_text()).get('script') in ('variant.py', 'relook.py'):
        run = Path(json.loads((run / 'config.json').read_text())['src'])
    return run / 'medium'


def around(setup, here):
    """The opted-in build script wraps its usual setup_shot. No solve during a build."""
    previous = []

    def load(rep, base, sid, with_module):
        for ob in previous:
            sim._drop(ob)
        previous.clear()
        sc = bpy.context.scene
        sc.pop('c2v_medium', None)
        contract = json.loads((Path(here) / 'contracts.json').read_text())
        pins = {}
        for item in contract.get('medium', []):
            if item['shot'] != sid:
                continue
            if 'pin' not in item:                  # first, local build by the writer of the contract
                print('BUILD medium awaiting scheduler bake', item['part'])
                continue
            part, pin = item['part'], item['pin']
            folder = store() / pin
            doc = verify(folder, pin, item['spec'])
            made = objects(item, folder)
            require(made and all(o.name.startswith(part) for o in made), 'missing baked objects for ' + part)
            for ob in made:
                ob['c2v_medium'] = part
            previous.extend(made)
            pins[part] = pin
            print('BUILD medium', part, pin, doc['measured'], flush=True)
        if pins:
            sc['c2v_medium'] = json.dumps(pins, sort_keys=True)
            sc.frame_set(sc.frame_current)
        ok = setup(rep, base, sid, with_module)
        if pins:
            rep['shots'][-1]['medium'] = pins
        return ok
    return load


def check(sc, contract, sid):
    """Read back the saved file, including its sequence clock. Return the pins for the lock's receipt."""
    items = [e for e in contract['medium'] if e['shot'] == sid]
    pins = {e['part']: e['pin'] for e in items}
    require(json.loads(sc.get('c2v_medium', '{}')) == pins, 'the saved medium differs from the contract')
    for o in sc.objects:
        if o.type == 'VOLUME' and o.data.filepath:
            require(o.get('c2v_medium') in pins, 'unregistered volume sequence ' + o.name)
    for e in items:
        spec, part, pin = e['spec'], e['part'], e['pin']
        folder = store() / pin
        doc = verify(folder, pin, spec)
        require(spec['first'] <= sc.frame_start and spec['last'] >= sc.frame_end, 'short medium bake for ' + part)
        obs = [o for o in sc.objects if o.get('c2v_medium') == part]
        require(obs and all(o.name.startswith(part) for o in obs), 'missing saved medium ' + part)
        if spec['regime'] == 'liquid':
            import idpass
            actual = set()
            for o in obs:
                f = o.get('c2v_frame')
                require(o.type == 'MESH' and f not in actual and len(o.data.polygons), 'wrong liquid mesh ' + o.name)
                # A stack of static meshes looks like a full cache too. Each must play on just its own frame.
                curve, = idpass.control_curves(o, 'hide_render')
                require(not curve.mute and [curve.evaluate(t) for t in (f - 1, f, f + 1)] == [1, 0, 1]
                        and len(curve.keyframe_points) == 3, 'wrong liquid clock for ' + o.name)
                actual.add(f)
            require(all(r['frame'] in actual for r in doc['frames'] if r['amount']), 'missing liquid frame ' + part)
        elif spec['regime'] == 'gas':
            ob, = obs
            require(ob.type == 'VOLUME' and not ob.hide_render, 'missing gas ' + part)
            v = ob.data
            require(v.is_sequence and v.sequence_mode == 'CLIP' and v.frame_offset == 0 and v.frame_start == spec['first']
                    and v.frame_duration == len(doc['frames']) and Path(bpy.path.abspath(v.filepath)).resolve()
                    == (folder / 'f0001.vdb').resolve(), 'wrong VDB sequence or clock for ' + part)
            require(v.grids.load() and 'density' in v.grids and 'velocity' in v.grids and
                    (not spec['fuel'] or 'flame' in v.grids), 'unreadable gas ' + part)
            require(v.velocity_unit == 'SECOND' and v.velocity_grid == 'velocity', 'wrong gas velocity units for ' + part)
        else:
            ob, = [o for o in obs if not o.hide_render]
            require(ob.type == 'MESH' and len(ob.data.vertices) == spec['count'] and ob.data.shape_keys
                    and len(ob.data.shape_keys.key_blocks) == len(doc['frames']) and
                    any(m.type == 'NODES' and m.show_render and m.node_group for m in ob.modifiers), 'missing grains ' + part)
    return pins


def farm(sc, root):
    """One mount in the build sandbox, the run's own read-only folder on a worker. Do not unpack to /tmp."""
    sequences = []
    for part, pin in json.loads(sc['c2v_medium']).items():
        folder = root / pin
        doc = verify(folder, pin, full=False)
        if doc['spec']['regime'] == 'gas':
            ob, = [o for o in sc.objects if o.get('c2v_medium') == part]
            ob.data.filepath = str(folder / 'f0001.vdb')
            sequences.append((folder, doc, ob))
    return sequences


def frame(sequences, f):
    """A missing VDB can give a perfectly good picture with no gas. Check the actual file before rendering."""
    for folder, doc, ob in sequences:
        i = f - doc['spec']['first'] + 1
        path = folder / ('f%04d.vdb' % i)
        require(path.name in doc['files'] and reel.digest(path) == doc['files'][path.name],
                'no verified gas for frame %d in %s' % (f, folder))
        v = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        require(v.grids.load() and Path(v.grids.frame_filepath) == path and 'density' in v.grids,
                'wrong gas at frame %d in %s' % (f, folder))
