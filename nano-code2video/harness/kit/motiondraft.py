# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Draw what a candidate does, through the lead's camera, before any shot work depends on it.

    blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py -P ~/kit/motiondraft.py -- --shot S1

One task per led shot and candidate. The strip carries numbered runs of neighbours. The slice and
the signed traces use every frame. The raw frames and the numbers stay with the question.
"""
import json
import sys
from pathlib import Path

import numpy as np

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import channels
    import telemetry
    from qc import qc_media
else:
    from kit import channels, telemetry
    from kit.qc import qc_media


def turns(values):
    """Frame at which a new direction is first seen, including stops. A step belongs to its arrival frame."""
    sign = np.sign(np.diff(values))
    return [[i + 2, int(s)] for i, s in enumerate(sign) if not i or sign[i - 1] != s]


def measure(data, con, shot):
    """Sample on the scene clock, even for a led shot after a shot not driven by data."""
    n, before, fps = shot['frames'], shot['before'], con['fps']
    cols = []
    for ch in con['data']['channels']:
        name = ch['name']
        if ch['kind'] == 'pose':
            # Match the binding's treatment of Euler wraps and quaternion signs before interpolating.
            loc, rot = channels.pose_parts(data[name])
            samples = channels.at(np.column_stack((loc, rot)), data.rate, (before + np.arange(n)) / fps, data.t0)
        else:
            samples = data.frame(name, np.arange(1, n + 1), fps, before).reshape(n, -1)
        for j, a in enumerate(samples.T):
            unit = data.meta['channels'][name].get('unit', '')
            if ch['kind'] == 'pose':
                unit = 'm' if j < 3 else 'rad' if samples.shape[1] == 6 else 'quaternion component'
            speed = np.diff(a) * fps
            cols.append(dict(channel=name, component=j, unit=unit, values=a.tolist(), signed_rate=speed.tolist(),
                             directions=turns(a), extent=float(np.ptp(a)), peak_rate=float(np.max(abs(speed), initial=0))))
    events = [dict(frame=int(np.floor(e['t'] * fps - before)) + 1, kind=e['kind'], t=e['t'])
              for e in data.events() if before <= e['t'] * fps < before + n]
    return dict(shot=shot['id'], before=before, fps=fps, frames=n, columns=cols, events=events)


def windows(n, moments, width=8, rows=4):
    """Consecutive frames at the named moments. Fill spare rows along the shot."""
    if n <= width * rows:
        return list(range(1, n + 1))
    starts = []
    for f in list(moments) + list(np.linspace(1, n, rows + 1)):
        i = max(1, min(n - width + 1, int(f) - width // 2))
        if all(abs(i - j) >= width for j in starts):
            starts.append(i)
            if len(starts) == rows:
                break
    return [f for i in sorted(starts) for f in range(i, i + width)]


def strip(pics, frames, across=8):
    """A numbered sheet. Each picture is labelled with its source frame, including after gaps."""
    h, w, _ = pics[0].shape
    out = telemetry.canvas(across * w, ((len(frames) + across - 1) // across) * (h + 24), telemetry.DARK['bg'])
    for i, (rgb, f) in enumerate(zip(pics, frames)):
        x, y = i % across * w, i // across * (h + 24)
        out[y:y+h, x:x+w] = rgb
        telemetry.text(out, x + 8, y + h + 4, str(f), telemetry.DARK['text'], 2)
    return out


def sheet(pics, timeline, planned):
    """One picture per shot per version. 8 x 240 fits ask.MAX_PX without reduction."""
    n = len(pics)
    moments = [e['frame'] for e in planned if isinstance(e, dict) and type(e.get('frame')) is int]
    moments.extend(e['frame'] for e in timeline['events'])
    moments.extend(f for c in timeline['columns'] for f, _ in c['directions'][1:])
    frames = timeline['shown'] = windows(n, moments)
    top = strip([pics[i - 1] for i in frames], frames)
    # Follow a horizontal scan line over time. Choose the one that changed most across the shot.
    a = np.stack(pics)
    row = timeline['slice_row'] = int(sum(a[..., k].var(axis=0, dtype=np.float32).sum(axis=1) for k in range(3)).argmax())
    h, w = top.shape[:2]
    varying = [c for c in timeline['columns'] if c['extent'] > 0]
    traces = varying[:16]                       # a single sheet inside 1920 px, full list in timeline.json
    out = telemetry.canvas(w, h + a.shape[2] + 88 + len(traces) * 50, telemetry.DARK['bg'])
    out[:h] = top
    ink = telemetry.DARK['text']
    telemetry.text(out, 8, h + 8, '%s   f1 to f%d   %g fps     TIME >     X down   (row %d)' %
                   (timeline['shot'], n, timeline['fps'], row), ink, 2)
    y = h + 34
    out[y:y+a.shape[2]] = a[np.arange(w) * n // w, row].transpose(1, 0, 2)
    y += a.shape[2] + 10
    telemetry.text(out, 8, y, 'Value   /   each trace spans its own range     blue rising   orange falling   grey level', ink, 2)
    y += 32
    for c in traces:
        telemetry.text(out, 8, y + 8, '%s[%d]' % (c['channel'], c['component']), ink, 2)
        v = np.array(c['values'])
        x = np.arange(w - 464)
        level = np.interp(x, np.linspace(0, len(x) - 1, n), (v - v.min()) / c['extent'])
        colors = np.array([telemetry.DARK['dim'], *telemetry.SERIES[:2]])
        col = colors[np.sign(np.diff(level, prepend=level[0])).astype(int)]
        for dy in range(3):
            out[y + dy + np.rint((1 - level) * 39).astype(int), x + 448] = col
        y += 50
    return out


def render():
    import bpy
    import cuda_setup
    out = Path('out').resolve()
    con = json.loads((out / 'contracts.json').read_text())
    setup, = json.loads((out / 'preview/build_report.json').read_text())['shots']
    shot = channels.shot(out, setup['id'])
    sc = bpy.context.scene
    if not (setup['ok'] and shot['led'] and sc.camera and sc.camera.name == 'CAM_' + shot['id']):
        raise ValueError('the draft has no setup for ' + shot['id'])
    timeline = measure(channels.load(out / 'data'), con, shot)
    timeline.update(pin=setup['data']['pin'], waiting=setup['data']['waiting'], errors=setup['data']['errors'])
    cuda_setup.enable_cuda(sc)
    r = sc.render
    # Four samples on the blockout, a quarter of the smallest reel budget. Time and direction only.
    sc.cycles.samples = min(sc.cycles.samples, 4)
    sc.cycles.use_denoising = False
    sc.frame_start, sc.frame_end, sc.frame_step = 1, shot['frames'], 1
    w, h = 240, max(4, round(240 * r.resolution_y / r.resolution_x))
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.use_border, r.use_persistent_data, r.compositor_device = False, True, 'CPU'
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'PNG', 'RGB', '8'
    r.use_file_extension, r.use_overwrite = True, True
    r.filepath = str(out / 'draft' / 'f####')
    bpy.ops.render.render(animation=True)
    files = [out / 'draft' / ('f%04d.png' % i) for i in range(1, shot['frames'] + 1)]
    pics = qc_media.read_images(qc_media.ffmpeg(), files, (w, h))
    if any(p is None for p in pics):
        raise ValueError('missing frame in motion draft')
    planned = next(s for s in con['shots'] if s['id'] == shot['id']).get('events', [])
    image = sheet(pics, timeline, planned)
    timeline.update(size=list(image.shape[1::-1]), samples=sc.cycles.samples, shutter=r.motion_blur_shutter if r.use_motion_blur else 0)
    check = out / 'check'
    check.mkdir(exist_ok=True)
    telemetry.write_png(check / 'motion.png', image)
    (check / 'timeline.json').write_text(json.dumps(timeline, allow_nan=False))


if __name__ == '__main__':
    render()
