# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One job in a fresh Blender. Keep pictures of the fields or surfaces, never a solver in a shot."""
import gzip
import struct
import tempfile
from pathlib import Path

import bpy
import numpy as np
import openvdb


def _box(lo, hi):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(lo + hi) / 2)
    ob = bpy.context.object
    ob.dimensions = hi - lo
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return ob


def _fluid(ob, kind):
    mod = ob.modifiers.new('Fluid', 'FLUID')
    mod.fluid_type = kind
    return mod


def _solve(s, raw, start, lo, hi):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = s['fps']
    scene.frame_start = 1
    scene.frame_end = s['last'] - start + 1
    domain = _box(lo, hi)
    d = _fluid(domain, 'DOMAIN').domain_settings
    d.domain_type = s['regime'].upper()
    d.resolution_max = s['resolution']
    d.cache_type = 'ALL'
    d.cache_directory = str(raw)
    d.cache_data_format = 'OPENVDB'
    d.openvdb_data_depth = '32'  # Cells per solver tick can overflow half precision in a small domain.
    d.cache_frame_start, d.cache_frame_end = 1, scene.frame_end
    # Keep Blender's adaptive CFL test but allow substeps up to its RNA ceiling.
    d.timesteps_max = 100
    for side in ('left', 'right', 'front', 'back', 'bottom', 'top'):
        setattr(d, 'use_collision_border_' + side, False)
    gas = s['regime'] == 'gas'
    if gas:
        d.alpha = 0  # Heat drives buoyancy. A cold tracer with no velocity should stay put.
        d.vorticity = s.get('vorticity', 0)
        d.use_dissolve_smoke = True
        d.use_dissolve_smoke_log = True
        d.dissolve_speed = round(s['lifetime_s'] * s['fps'])
    else:
        d.use_mesh = True
        d.cache_mesh_format = 'BOBJECT'
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=s['radius'], location=s['source'])
    f = _fluid(bpy.context.object, 'FLOW').flow_settings
    f.flow_type = ('BOTH' if s['fuel'] else 'SMOKE') if gas else 'LIQUID'
    f.flow_behavior = 'INFLOW'
    f.volume_density = 1
    f.surface_distance = 0.5  # Half a cell across the interface.
    f.use_initial_velocity = True
    f.velocity_coord = s['velocity']
    if gas:
        f.temperature = s['temperature']
        f.fuel_amount = s['fuel']
    a, b = s['emit']
    for frame in sorted({start, a, b + 1}):
        f.use_inflow = a <= frame <= b
        f.keyframe_insert('use_inflow', frame=frame - start + 1)
    for wall in s['strikes']:
        ob = _box(*np.asarray(wall['box'], float))
        _fluid(ob, 'EFFECTOR').effector_settings.effector_type = 'COLLISION'
    bpy.context.view_layer.objects.active = domain
    bpy.context.view_layer.update()
    with bpy.context.temp_override(object=domain, active_object=domain, selected_objects=[domain]):
        if 'FINISHED' not in bpy.ops.fluid.bake_all():
            raise RuntimeError('Mantaflow did not finish')
    return d.adapt_threshold


def _velocity(path, shape, dx):
    # Blender 4.5's export_manta_script sets frameLengthRaw = 0.1 * 25 per second.
    # Centre the staggered MAC velocities on the same samples as the density.
    v = np.empty((*shape, 3), np.float32)
    openvdb.read(path, 'velocity').copyToArray(v)
    for i in range(3):
        axis = v[..., i].swapaxes(i, 0)
        axis[:-1] = (axis[:-1] + axis[1:]) / 2
        axis[-1] *= 0.5
    v *= dx * 2.5
    if not np.isfinite(v).all():
        raise ValueError('Non-finite velocity in ' + path)
    return v


def _gas(path, out, v, dx, lo, threshold, fire):
    transform = openvdb.createLinearTransform(voxelSize=dx)
    transform.postTranslate(tuple(lo + dx / 2))
    grids = []
    field = np.empty(v.shape[:3], np.float32)
    for name in (['density', 'flame'] if fire else ['density']):
        g = openvdb.read(path, name)
        g.copyToArray(field)
        if not np.isfinite(field).all():
            raise ValueError('Non-finite ' + name + ' in ' + path)
        if name == 'density':
            amount = field.sum(dtype=float) * dx**3
            active = field >= threshold
        else:
            active |= field >= threshold
        g.saveFloatAsHalf = bool(np.abs(field).max() <= np.finfo(np.float16).max)
        grids.append(g)
    vel = openvdb.Vec3SGrid()
    vel.copyFromArray(v)
    vel.name = 'velocity'
    vel.saveFloatAsHalf = bool(np.abs(v).max() <= np.finfo(np.float16).max)
    grids.append(vel)
    for g in grids:
        g.transform = transform
    openvdb.write(str(out), grids=grids)
    # Use Blender's own active smoke threshold for reach. A trace at half precision
    # can otherwise stretch it across the box. Keep even those traces in the VDB.
    return lo + (np.argwhere(active) + 0.5) * dx, v[active], amount


def _liquid(path, out, v, dx, lo, hi):
    # Blender 4.5 BOBJECT writes counts followed by triples, in units of the longest
    # side around the centre. An empty evaluated domain gives the *box* as a mesh.
    with gzip.open(path) as stream:
        def triples(dtype):
            n, = struct.unpack('<I', stream.read(4))
            return np.frombuffer(stream.read(12 * n), dtype, count=3 * n).reshape(n, 3)
        xyz = triples('<f4') * (hi - lo).max()
        triples('<f4')  # normals
        faces = triples('<i4')
    # Signed tetrahedra about the domain centre give enclosed volume in cubic metres.
    a, b, c = xyz[faces.T]
    amount = abs(np.sum(a * np.cross(b, c), dtype=float)) / 6
    xyz += (lo + hi) / 2
    np.savez(out, vertices=xyz.astype(np.float32), faces=faces)
    cells = np.floor((xyz - lo) / dx).astype(int).clip(0, np.array(v.shape[:3]) - 1)
    return xyz, v[tuple(cells.T)], amount


def bake(spec, folder):
    """Simulate from the first emission if needed and publish only the requested interval."""
    folder = Path(folder).resolve()
    start = min(spec['emit'][0], spec['first'])
    lo, hi = np.asarray(spec['box'], float)
    dx = float((hi - lo).max() / spec['resolution'])
    # Round the far sides out to cubic cells, holding the near sides fixed.
    shape = np.ceil(np.nextafter((hi - lo) / dx, 0)).astype(int)
    hi = lo + shape * dx
    rows = []
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        raw = Path(tmp)
        threshold = _solve(spec, raw, start, lo, hi)
        for frame in range(spec['first'], spec['last'] + 1):
            i = frame - start + 1
            out = folder / ('f%04d' % (frame - spec['first'] + 1))
            path = str(raw / 'data' / ('fluid_data_%04d.vdb' % i))
            v = _velocity(path, shape, dx)
            if spec['regime'] == 'gas':
                xyz, speeds, amount = _gas(path, out.with_suffix('.vdb'), v, dx, lo, threshold, spec['fuel'])
            else:
                mesh = raw / 'mesh' / ('fluid_mesh_%04d.bobj.gz' % i)
                xyz, speeds, amount = _liquid(mesh, out.with_suffix('.npz'), v, dx, lo, hi)
            rows.append(dict(frame=frame, amount=float(amount),
                             reach_m=float(np.linalg.norm(xyz - spec['source'], axis=1).max(initial=0)),
                             peak_m_s=float(np.linalg.norm(speeds, axis=1).max(initial=0))))
    return rows
