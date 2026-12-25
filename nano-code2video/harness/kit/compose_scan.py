# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Compare a shard of two saved scenes on the CPU, scripts disabled.

    blender -b --factory-startup --disable-autoexec -t 8 --python-exit-code 1 -P ~/kit/compose_scan.py -- \
        S1 1 24 out/scene_s1.blend [before/scene_s1.blend]

Reads out/contracts.json. Writes out/check/compose.json. No render, no modifications to the saved files.
A shard starts with the same slide reference as every other shard. No preceding frame or running Blender
session is needed. Frame numbers are inclusive. The measurement domain is the evaluated mesh at each
integer frame, including instances and tessellated curves. It excludes volumes and shader displacement.
"""
import hashlib
import json
import math
import struct
import sys
from collections import Counter, defaultdict
from functools import cached_property
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compose_geometry as geometry  # noqa: E402
import idpass  # noqa: E402


def digest(*arrays):
    h = hashlib.blake2b(digest_size=16)
    for a in arrays:
        h.update(a)
    return h.digest()


class Shape:
    """Copy the evaluated surface once per mesh. Blender invalidates its references on the next frame."""

    def __init__(self, mesh):
        xyz = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get('co', xyz)
        triangles = np.empty(len(mesh.loop_triangles) * 3, np.int32)
        mesh.loop_triangles.foreach_get('vertices', triangles)
        if not np.isfinite(xyz).all():
            raise ValueError('non-finite vertex')
        self.xyz = xyz.reshape(-1, 3)
        self.triangles = triangles.reshape(-1, 3)
        self.topology = digest(len(xyz).to_bytes(8, 'little'), triangles)
        self.shape = digest(self.topology, xyz)
        lo, hi = self.xyz.min(0).astype(float), self.xyz.max(0).astype(float)
        self.centre, self.extent = (lo + hi) / 2, (hi - lo) / 2


class Part:
    """Keep the scale and the three rows of Blender's affine transform in one compact record.
    Only a neighbour in the narrow phase needs a matrix or a surface of its own."""
    placement = struct.Struct('=13f')

    def __init__(self, shape, matrix, scale):
        self.shape = shape
        m = matrix[0][:] + matrix[1][:] + matrix[2][:]
        if not all(map(math.isfinite, m)):
            raise ValueError('non-finite placement')
        # Normalize -0 so it does not change the fingerprint.
        self.key = shape.shape, self.placement.pack(scale, *[v or 0 for v in m])

    @cached_property
    def matrix(self):
        return self.unpack(self.key[1])

    @staticmethod
    def unpack(pose):
        m = np.frombuffer(pose, dtype=np.float32).astype(float)
        return m[1:].reshape(3, 4) * m[0]

    def moved_mm(self, pose):
        """Largest placement change at any current vertex, separate from deformation of the part."""
        delta = self.matrix - self.unpack(pose)
        vertices = self.shape.xyz
        far = 0.
        for k in range(0, len(vertices), geometry.BATCH):
            d = vertices[k:k + geometry.BATCH] @ delta[:, :3].T + delta[:, 3]
            far = max(far, np.linalg.norm(d, axis=1).max())
        return float(1000 * far)

    @cached_property
    def surface(self):
        return geometry.Surface(self.shape.xyz @ self.matrix[:, :3].T + self.matrix[:, 3], self.shape.triangles)


def parts(frame, only=None):
    scene = bpy.context.scene
    scene.frame_set(frame)
    scale = scene.unit_settings.scale_length if scene.unit_settings.system != 'NONE' else 1.
    graph = bpy.context.evaluated_depsgraph_get()
    shapes, volumes, found, problems, skipped = {}, {}, {}, {}, Counter()
    parents = {name.rpartition('/')[0] for name in only if '/' in name} if only is not None else None
    for inst in graph.object_instances:
        ob = inst.object
        if ob.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META'):
            skipped[ob.type] += 1
            continue
        name = ob.name
        # A kit can hide the pattern object while keeping every copy visible.
        owner = inst.parent if inst.is_instance else ob
        if not inst.show_self or (owner and owner.hide_render):
            skipped['hidden'] += 1
            continue
        if inst.is_instance:
            if not owner:
                problems[name] = 'no instance owner'
                continue
            if parents is not None and owner.name not in parents and '/' not in name:
                continue
            # persistent_id follows the instance through animation. Names or transforms alone do not.
            path = '.'.join(str(i) for i in inst.persistent_id if i != 2**31 - 1)
            name = '%s/%s[%s]' % (inst.parent.name, name, path)
        if only is not None and name not in only:
            continue
        if name in found or name in problems:
            problems[name] = 'ambiguous instance identity'
            found.pop(name, None)
            continue
        if ob.data is None:
            skipped['no_faces'] += 1
            continue
        ptr = (ob.original or ob).as_pointer(), ob.data.as_pointer()
        if ptr not in volumes:
            volumes[ptr] = idpass.volume_only(ob)
        if volumes[ptr]:
            skipped['volume'] += 1
            continue
        try:
            mesh = ob.type == 'MESH'
            key = ob.data.as_pointer() if mesh else ptr
            if key not in shapes:
                data = ob.data if mesh else ob.to_mesh()
                try:
                    shapes[key] = Shape(data) if data and data.polygons else None
                finally:
                    if not mesh:
                        ob.to_mesh_clear()
            if shapes[key] is None:
                skipped['no_faces'] += 1
                continue
            found[name] = Part(shapes[key], inst.matrix_world, scale)
        except (ValueError, RuntimeError, TypeError) as e:
            problems[name] = str(e)
    return found, problems, dict(skipped)


def neighbours(objects, changed):
    """All possibly overlapping intervals lie between two binary searches along the widest axis."""
    if not changed:
        return
    names = list(objects)
    # A transformed local box encloses even a rotated, reflected, sheared or non-uniformly scaled part.
    # Working in bulk avoids several allocations per copy when a pattern repeats thousands of times.
    poses = np.frombuffer(b''.join(p.key[1] for p in objects.values()), np.float32).reshape(len(names), -1)
    m = poses[:, 1:].astype(float).reshape(-1, 3, 4) * poses[:, :1, None]
    c = np.einsum('ijk,ik->ij', m[:, :, :3], [p.shape.centre for p in objects.values()]) + m[:, :, 3]
    e = np.einsum('ijk,ik->ij', np.abs(m[:, :, :3]), [p.shape.extent for p in objects.values()])
    axis = np.ptp(c, axis=0).argmax()
    order = (c[:, axis] - e[:, axis]).argsort()
    lo, hi = (c - e)[order], (c + e)[order]
    del c, e, m, poses
    left = lo[:, axis]
    reach = np.maximum.accumulate(hi[:, axis])
    for index, k in enumerate(order):
        name = names[k]
        if name not in changed:
            continue
        i = reach.searchsorted(lo[index, axis])
        j = left.searchsorted(hi[index, axis], side='right')
        inside = ((lo[i:j] <= hi[index]) & (hi[i:j] >= lo[index])).all(axis=1)
        for k in order[i:j][inside]:
            other = names[k]
            if other not in changed or name < other:
                yield tuple(sorted((name, other)))


def relative(a, b, vertices):
    """Displacement of two fixed material points, in the turning frame of b. Keep the scale in metres."""
    i, j = vertices
    if i >= len(a.shape.xyz) or j >= len(b.shape.xyz):
        raise ValueError('slide vertex missing')
    v = a.surface.xyz[i] - b.surface.xyz[j]
    u, s, vt = np.linalg.svd(b.matrix[:, :3])
    if s.min() == 0:
        raise ValueError('no reference orientation for slide')
    return (a.shape.topology, b.shape.topology), (u @ vt).T @ v * 1000


def relation(r, frame, objects, ref, m):
    kinds = m['failed']
    band = m['epsilon_mm']
    if r['kind'] == 'clear':
        if m['crossed'] or m['gap_mm'] + band < r['gap_mm']:
            kinds.append('clearance')
    else:
        if m['gap_mm'] > r['gap_mm'] + band:
            kinds.append('lost_contact')
        if m['depth_mm'] > r['depth_mm'] + band:
            kinds.append('penetration')
        if r['kind'] == 'slide':
            key = r['id']
            now = relative(objects[r['a']], objects[r['b']], r['vertices'])
            if frame == r['window'][0]:
                ref[key] = now
            if key not in ref or ref[key][0] != now[0]:
                raise ValueError('no common slide reference or changed topology')
            m['slide_mm'] = float(np.linalg.norm(now[1] - ref[key][1]))
            if m['slide_mm'] > r['slide_mm'] + band:
                kinds.append('slide')


def open_scene(path, frames):
    bpy.ops.wm.open_mainfile(filepath=str(Path(path).resolve()), use_scripts=False)
    sc = bpy.context.scene
    if (sc.frame_start, sc.frame_end) != (1, frames):
        raise ValueError('file %s covers %s..%s, contract asks for 1..%s' % (path, sc.frame_start, sc.frame_end, frames))


def compare_depth(row, pair, now, then, prior):
    """Report both the immediate delta and any unresolved excess over the earlier baseline."""
    if not now['crossed']:
        row['nearest'] = dict(now, pair=pair, before=then)
        return
    depth = then['depth_mm'] if then else 0.
    threshold = min(depth, prior['baseline_mm']) if prior else depth
    band = max(now['epsilon_mm'], then['epsilon_mm'] if then else 0.)
    if now['depth_mm'] > threshold + band:
        hit = dict(now, pair=pair, before_mm=depth, before_gap_mm=then['gap_mm'] if then else None,
                   baseline_mm=threshold, kind='new_crossing' if threshold == 0 else 'deeper_crossing',
                   worsened=now['depth_mm'] > depth + band)
        # A later pass may deepen an already new crossing. The contract can forbid either kind independently.
        if prior and threshold == 0 and depth:
            deeper = min(depth, prior.get('deeper_mm', depth))
            if now['depth_mm'] > deeper + band:
                hit['deeper_mm'] = deeper
        row['crossings'].append(hit)


def compare(sid, first, last, after, before, con, active=(), prior_frames=None):
    """Keep old signatures, never two evaluated scenes. Revisit the old poses only for the comparisons we report."""
    n = next(s['frames'] for s in con['shots'] if s['id'] == sid)
    prior_frames = n if prior_frames is None else prior_frames
    if not 1 <= first <= last <= n:
        raise ValueError('shard outside the shot')
    frames = range(first, last + 1)
    rules = [r for r in con['compose'].get('relations', []) if r['shot'] == sid]
    declarations = defaultdict(lambda: defaultdict(list))
    for r in rules:
        lo, hi = r['window']
        for f in range(max(first, lo), min(last, hi) + 1):
            declarations[f][tuple(sorted((r['a'], r['b'])))].append(r)
    old, old_errors, stamps, changes, rows = {}, {}, {}, {}, []
    readings = defaultdict(dict)
    if before:
        open_scene(before, prior_frames)
        last_keys, previous = {}, {}
        for f in frames:
            if f > prior_frames:
                break
            prior, old_errors[f], _ = parts(f)
            # A declared contact has an absolute limit, even if the pair is not a broad phase neighbour.
            cache = {}
            for a, b in declarations[f]:
                if a in prior and b in prior:
                    key = prior[a].key, prior[b].key
                    try:
                        if key not in cache:
                            cache[key] = previous.get(key) or geometry.measure(prior[a].surface, prior[b].surface)
                        readings[f][a, b] = cache[key]
                    except (ValueError, RuntimeError) as e:
                        old_errors[f][a] = 'could not measure against %s: %s' % (b, e)
            previous = cache
            # Keep one copy of the static set, however long the shot.
            delta = {k: p.key for k, p in prior.items() if p.key != last_keys.get(k)}
            for k in last_keys.keys() - prior.keys():
                delta[k] = None
                del last_keys[k]
            last_keys.update((k, v) for k, v in delta.items() if v is not None)
            old[f] = delta
            del prior
        del last_keys
    # Crossings introduced earlier stay visible at the lock, even if the shot module never moves those parts.
    outstanding = defaultdict(dict)
    for item in active:
        outstanding[item['frame']][tuple(item['pair'])] = item
    open_scene(after, n)
    refs, starts = {}, defaultdict(list)
    for r in rules:
        lo, hi = r['window']
        if r['kind'] == 'slide' and lo < first <= hi:
            starts[lo].append(r)
    for lo, slides in starts.items():
        source = parts(lo, {name for r in slides for name in (r['a'], r['b'])})[0]
        for r in slides:
            try:
                refs[r['id']] = relative(source[r['a']], source[r['b']], r['vertices'])
            except (KeyError, ValueError, np.linalg.LinAlgError):
                pass                                # the affected frames below are unobserved
        del source
    pending, previous, was = {}, {}, {}
    for f in frames:
        obj, problems, skipped = parts(f)
        if f > prior_frames:
            was.clear()
        for k, value in old.pop(f, {}).items():
            if value is None:
                del was[k]
            else:
                was[k] = value
        missing = old_errors.pop(f, {})
        row = dict(frame=f, objects=len(obj), before_objects=len(was), skipped=skipped, bounds=0,
                   measured=0, before_measured=len(readings[f]), relations=[], crossings=[], unobserved=[])
        rows.append(row)
        if f > prior_frames:
            row['unobserved'].append(dict(pair=[], why='The previous version ends before this frame.'))
        for side, errors in (('before', missing), ('after', problems)):
            for k, why in errors.items():
                row['unobserved'].append(dict(pair=[k], why=side + ': ' + why))
        changed = set()
        for name, p in obj.items():
            if name not in stamps:
                stamps[name] = hashlib.sha256(), hashlib.sha256()
            shape, motion = stamps[name]
            marker = f.to_bytes(8, 'little')
            shape.update(marker + p.key[0])
            motion.update(marker + p.key[0] + p.key[1])
            if before and f <= prior_frames and p.key != was.get(name):
                changed.add(name)
                what = changes.setdefault(name, set())
                if name not in was:
                    what.add('added')
                else:
                    if p.key[0] != was[name][0]:
                        what.add('geometry')
                    if p.key[1] != was[name][1]:
                        what.add('placement')
        for name in was.keys() - obj.keys():
            changes.setdefault(name, set()).add('removed')
        row['changed'] = len(changed)
        declared = declarations[f]
        neighbours_now = set(neighbours(obj, changed))
        row['bounds'] = len(neighbours_now)
        cache, compare_now, moved = {}, {}, {}
        nearest = None
        for pair in sorted(neighbours_now.union(declared, outstanding[f])):
            a, b = pair
            try:
                key = obj[a].key, obj[b].key
                if key not in cache:
                    cache[key] = previous.get(key) or geometry.measure(obj[a].surface, obj[b].surface)
                m = cache[key]
            except (KeyError, ValueError, RuntimeError) as e:
                problem = dict(pair=pair, why='missing part or measurement: %s' % e)
                if pair in declared:
                    row['unobserved'].extend(dict(problem, id=r['id']) for r in declared[pair])
                else:
                    row['unobserved'].append(problem)
                continue
            row['measured'] += 1
            for r in declared.get(pair, []):
                reading = dict(m, id=r['id'], pair=pair, failed=[], before=readings[f].get(pair))
                try:
                    relation(r, f, obj, refs, reading)
                except (ValueError, np.linalg.LinAlgError) as e:
                    # A missing slide reference must not erase a measured gap or intrusion.
                    row['unobserved'].append(dict(pair=pair, id=r['id'], why=str(e), only='slide'))
                for k in pair:
                    if k not in moved and k in was and obj[k].key[1] != was[k][1]:
                        moved[k] = obj[k].moved_mm(was[k][1])
                reading['moved'] = {k: moved[k] for k in pair if moved.get(k, 0) > obj[k].surface.error * 1000}
                row['relations'].append(reading)
            if m['crossed']:
                compare_now[pair] = m
            elif pair in neighbours_now and (nearest is None or m['gap_mm'] < nearest[1]['gap_mm']):
                nearest = pair, m
        # Every broad phase neighbour was measured. Retain the closest clear pair for this frame
        # and every crossing that got worse. A smaller positive gap alone is not a fault.
        if nearest:
            pair, m = nearest
            compare_now[pair] = m
        if before and f <= prior_frames:
            for pair, m in compare_now.items():
                a, b = pair
                prior = outstanding[f].get(pair)
                if a in missing or b in missing:
                    row['unobserved'].append(dict(pair=pair, why='Could not evaluate the previous pair.'))
                elif a not in was or b not in was:
                    compare_depth(row, pair, m, None, prior)
                elif pair in readings[f]:
                    compare_depth(row, pair, m, readings[f][pair], prior)
                elif a not in changed and b not in changed:
                    compare_depth(row, pair, m, m, prior)
                else:
                    pending.setdefault(f, []).append((pair, m, (was[a], was[b])))
        previous = cache
        del obj
    if pending:
        open_scene(before, prior_frames)
        previous = {}
        for f, candidates in pending.items():
            row = rows[f - first]
            need = {k for pair, _, key in candidates if key not in previous for k in pair}
            obj = parts(f, need)[0] if need else {}
            cache = {}
            for pair, now, key in candidates:
                a, b = pair
                try:
                    if key not in cache:
                        if key not in previous and key != (obj[a].key, obj[b].key):
                            raise ValueError('the previous pose was not repeatable')
                        cache[key] = previous.get(key) or geometry.measure(obj[a].surface, obj[b].surface)
                    row['before_measured'] += 1
                except (KeyError, ValueError, RuntimeError) as e:
                    row['unobserved'].append(dict(pair=pair, why='before: %s' % e))
                    continue
                compare_depth(row, pair, now, cache[key], outstanding[f].get(pair))
            previous = cache
    for row in rows:
        row['crossings'].sort(key=lambda m: m['pair'])
    return dict(shot=sid, first=first, last=last, rows=rows,
                changed={k: sorted(v) for k, v in sorted(changes.items())},
                fingerprints={k: dict(geometry=g.hexdigest(), animation=a.hexdigest()) for k, (g, a) in stamps.items()})


def main(args):
    out = Path('out')
    if '--no-shot' in args:                         # run after build.py, on a CPU without any render or CUDA setup
        sid = args[args.index('--shot') + 1]
        report = json.loads((out / 'preview/build_report.json').read_text())
        if not report['shots'][0]['ok'] or report['shots'][0]['id'] != sid:
            raise ValueError('no set for ' + sid)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str((out / ('scene_%s.blend' % sid.lower())).resolve()), compress=True)
        return
    sid, first, last, after, *before = args
    con = json.loads((out / 'contracts.json').read_text())
    active = out / 'active.json'
    report = compare(sid, int(first), int(last), after, before[0] if before else None, con,
                     json.loads(active.read_text()) if active.exists() else [], int(before[1]) if len(before) > 1 else None)
    (out / 'check').mkdir(exist_ok=True)
    (out / 'check/compose.json').write_text(json.dumps(report, allow_nan=False))
    print('COMPOSE', sid, first, last, len(report['changed']), 'changed parts')


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1:])
