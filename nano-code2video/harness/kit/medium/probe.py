# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Measure named media while the saved camera is intact. For a close look, render the same place on
consecutive frames. The scheduler verifies the frames and assembles one numbered sheet for the judges."""
import json
from pathlib import Path

import bpy

import idpass
from . import play, reel, visibility


def setup(sc, settings):
    if settings['gpu']:
        import cuda_setup
        cuda_setup.enable_cuda(sc)
    else:
        sc.cycles.device = 'CPU'
    return play.farm(sc, play.store()) if sc.get('c2v_medium') else []


def union(boxes):
    return [fn(b[i] for b in boxes) for i, fn in enumerate((min, min, max, max))]


def measure(sc, spec, out, result, members, samples):
    """Take the volume targets and medium elements out of the ordinary probe. Keep its other requests."""
    settings = spec['medium']
    targets = [t for t in spec.get('targets', []) if t['mode'] == 'volume']
    elements = [e for e in spec.get('elements', []) if e['k'] in settings['bursts']]
    spec['targets'] = [t for t in spec.get('targets', []) if t not in targets]
    spec['elements'] = [e for e in spec.get('elements', []) if e not in elements]
    if not targets and not elements:
        return []
    pins = json.loads(sc.get('c2v_medium', '{}'))
    wanted = {}

    def request(record, frames, package=False):
        part = record['part']
        obs = members(part)
        if package:
            obs = [o for o in obs if o.type == 'VOLUME' or idpass.volume_only(o)]
        elif part in pins:
            obs = [o for o in obs if o.get('c2v_medium') == part]
        record.update(objects=len(obs), samples=[])
        if not obs:
            record.update(status='failed', error='no object is named ' + part)
        else:
            for f in frames:
                wanted.setdefault(f, []).append((record, obs))

    for t in targets:
        rec = result['targets'][str(t['i'])] = dict(part=t['part'], mode='volume', via=t.get('via'),
                                                     threshold=dict(tiles=3, delta=visibility.DELTA, connected=True))
        request(rec, samples(t.get('window')))
    for e in elements:
        k = e['k']
        frames = settings['bursts'][k]
        rec = result['elements'][k] = dict(part=e['part'], burst_frames=frames)
        if len(frames) < 2:
            rec.update(status='failed', error='a single frame cannot show a medium in motion')
        else:
            request(rec, frames, k in settings['packages'])

    if not wanted:
        return []
    try:
        cam, sequences = sc.camera, setup(sc, settings)
    except Exception as exc:
        for jobs in wanted.values():
            for rec, _ in jobs:
                rec.update(status='failed', error='medium setup: ' + repr(exc)[:240])
        return []
    for f, jobs in sorted(wanted.items()):
        try:
            sc.frame_set(f)
            if sc.camera != cam:
                raise ValueError('camera changed')
            play.frame(sequences, f)
            got = visibility.measure(sc, out, {i: obs for i, (_, obs) in enumerate(jobs)})
            for i, (record, _) in enumerate(jobs):
                sample = got[i][0]
                record['samples'].append(dict(sample, seen=bool(sample['tiles'])))
        except Exception as exc:
            for rec, _ in jobs:
                rec.update(status='failed', error='frame %d: %s' % (f, repr(exc)[:240]))

    for t in targets:
        rec = result['targets'][str(t['i'])]
        if not rec.get('error'):
            rec.update(status='measured', seen=all(s['seen'] for s in rec['samples']))
    todo = []
    for e in elements:
        rec = result['elements'][e['k']]
        if rec.get('error'):
            continue
        seen = [s for s in rec['samples'] if s['seen']]
        if not seen:
            # The probe ran and measured an absence. Closure can distinguish a loss from a failed probe.
            rec.update(status='measured', frame=rec['burst_frames'][0], box=None, share=0.0)
            continue
        best = max(seen, key=lambda s: s['share'])
        rec.update(frame=best['frame'], share=best['share'], box=union([s['box'] for s in seen]),
                   status='failed', error='burst render incomplete', sha256={})
        todo.append(rec)
    return todo


def render(spec, out, todo, place):
    """Reopen after the ID pass. Keep the saved shutter and compositor. Each distinct frame costs one
    render even when several bursts overlap. Limit the longest side of a crop to the probe width."""
    bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath, use_scripts=False)
    sc = bpy.context.scene
    cam, sequences = sc.camera, setup(sc, spec['medium'])
    r, c = sc.render, sc.cycles
    w, h = r.resolution_x, r.resolution_y
    limit = c.time_limit
    boxes = [place(rec['box']) for rec in todo]
    longest = max(max((x1 - x0) * w, (y1 - y0) * h) for x0, y0, x1, y1 in boxes)
    scale = min(1, spec['width'] / longest)
    r.resolution_x, r.resolution_y, r.resolution_percentage = round(w * scale), round(h * scale), 100
    r.use_border, r.use_crop_to_border = True, False
    r.image_settings.file_format = 'PNG'
    for f in sorted({f for rec in todo for f in rec['burst_frames']}):
        group = [rec for rec in todo if f in rec['burst_frames']]
        try:
            sc.frame_set(f)
            play.frame(sequences, f)
            x0, y0, x1, y1 = union([place(rec['box']) for rec in group])
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0
            c.time_limit = max(limit * scale ** 2 * (x1 - x0) * (y1 - y0), 8) if limit else 0
            path = Path(out).resolve() / ('medium_f%04d.png' % f)
            r.filepath = str(path)
            sc.update_tag()
            if 'FINISHED' not in bpy.ops.render.render(write_still=True) or sc.camera != cam:
                raise ValueError('render failed or camera changed')
            digest = reel.digest(path)
            for rec in group:
                rec['sha256'][path.name] = digest
                if len(rec['sha256']) == len(rec['burst_frames']):
                    del rec['error']
                    rec.update(status='measured', blur=bool(r.use_motion_blur))
        except Exception as exc:
            for rec in group:
                rec['error'] = 'frame %d: %s' % (f, repr(exc)[:240])
