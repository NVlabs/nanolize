# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The saved shot in time, beside the same moments rendered as sharp stills.

    blender -b --disable-autoexec src/scene_s1.blend -t 8 --python-exit-code 1 -P ~/kit/timepreview.py -- SPEC_JSON

SPEC gives shot, frames, center (a frame in the shot), minutes and look (null for the saved compositor,
else the look as lensfilm gets it, with the run's name in run and the farm's frame number offset in base).
With provisional=true, use contracts.json in the working directory to preview the set or lead's blockout
before shot work. Render just the pair and leave the saved file untouched.
The pictures in out/time/frames/ are at film rate where consecutive. preview.json names every frame that was
rendered and every exposure, and pair.png shows the sharp strip above the strip with the delivery settings.
Only a preview. An exposure metered on a small render can change when the farm supplies the full frame.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True
KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))

import bpy
import camlike
import cuda_setup
import idpass
import reel

COUNT = 5                   # two neighbours on each side of the moment in question
WIDTH = 1920 // COUNT       # one row across the default long side of a judge picture (ask.MAX_PX)


def window(n, center, count=COUNT):
    start = max(1, min(center - count // 2, n - count + 1))
    return list(range(start, start + min(n, count)))


def prepare_set(sc, sid, n):
    """A --no-shot build has the intended field of view but has yet to take the shot's camera and shutter."""
    import shutter
    con = json.loads(Path('contracts.json').read_text())
    row = next(s for s in con['shots'] if s['id'] == sid)
    if not sc.camera or sc.camera.name != 'CAM_' + sid or row['frames'] != n:
        raise ValueError('wrong saved setup for ' + sid)
    sc.frame_start, sc.frame_end, sc.frame_step = 1, n, 1
    sc.render.fps, sc.render.fps_base = int(con.get('fps', 24)), 1.0
    if con.get('resolution'):
        sc.render.resolution_x, sc.render.resolution_y = con['resolution']
    sc.frame_set(1)
    kind = str(row.get('camera_kind') or '').strip().lower()
    if kind not in ('', 'none'):
        row['camera_kind'] = kind
        camlike.from_contract(sc, con, sid)
    shutter.decide(sc, con, sid)


def finish(farm, out, view, spec, frames, report):
    """Use the farm's numbering as well as its seed. Grain changes with both."""
    sys.path.insert(0, str(KIT / 'lensfilm'))
    import lensfilm
    base = int(spec['base'])
    series = [(f, farm / 'exr' / ('%04d.exr' % (base + f))) for f in frames]
    look = lensfilm.load_look(spec['look'])
    rep = lensfilm.apply(farm / 'exr', out, view, look, files=[p for f, p in series], series=series,
                         report=farm / 'lensfilm.json', check_every=0)
    report.update(look_id=rep['look_id'], seed=rep['seed'], lens_nodes_removed=view['lens_nodes_removed'])
    if view['lens_nodes_left']:
        report['limitations'].append('The saved lens could not be removed and also stays in the farm render.')
    if rep.get('camera'):
        report['camera'] = rep['camera']['kind']
        report['limitations'].append('The camera meters the available preview frames. Its exposure can change on the farm.')
    if len(rep['frames']) != len(frames):
        raise RuntimeError('post-processing left frames unfinished')
    for row in rep['frames']:
        f = row['frame'] - base
        report['exposure'][f] = view['view']['exposure'] + float(row.get('stops', look['exposure']))
        (out / row['file']).replace(out / ('f%04d.png' % f))


def preview(spec, tmp, out):
    started = reel.started()
    deadline, _ = reel.clock(dict(minutes=spec['minutes']), started, Path.cwd())
    n, sid = int(spec['frames']), spec['shot']
    sc = bpy.context.scene
    cam, r, c = sc.camera, sc.render, sc.cycles
    provisional = spec.get('provisional')
    if provisional:
        prepare_set(sc, sid, n)
    if not cam or (sc.frame_start, sc.frame_end) != (1, n) or not 1 <= spec['center'] <= n:
        raise ValueError('wrong camera or frame range for the preview')
    cuda_setup.enable_cuda(sc)
    size = reel.frame_size(r.resolution_x, r.resolution_y, WIDTH)
    r.resolution_x, r.resolution_y, r.resolution_percentage = *size, 100
    r.use_persistent_data = True
    r.use_border = False
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.use_file_extension = True
    r.compositor_device = 'CPU'
    c.samples = min(c.samples, reel.TEST_SAMPLES)
    sc.update_tag()
    post = spec.get('look') is not None
    pair = window(n, spec['center'])
    report = dict(shot=sid, length=n, fps=r.fps / r.fps_base, samples=c.samples, size=size,
                  source_sha256=reel.digest(bpy.data.filepath), exposure={}, look_id=None, camera=None,
                  shutter=float(r.motion_blur_shutter) if r.use_motion_blur else 0,
                  limitations=['A small preview with at most %d samples cannot settle fine detail or grain at full size.' % c.samples])
    if provisional:
        report['provisional'] = True
        report['limitations'].append('Only this strip of the provisional set or blockout was rendered. Shot work can change the motion, shutter and look.')
        if camlike._record(sc) and not camlike.keyed(sc):
            report['limitations'].append('The shot camera has no metered exposure keys yet. A post pass can meter this strip.')
    dest = out / 'frames'
    dest.mkdir(parents=True)

    def fits(prices, left, total):
        # As in reel.py the last eight renders price the next one. Reserve the post pass at lookfarm.minutes'
        # single-core rate (30 s for 8.3 MP with a half again for variation), and the reel's 10 s for the sheet.
        recent = list(prices.values())[-8:]
        reserve = 1.5 * 30 * size[0] * size[1] / 8.3e6 * total if post else 0
        return time.time() + 1.05 * sum(recent) / len(recent) * left + reserve + 10 <= deadline

    def render(f, path=None):
        if time.time() >= deadline:
            raise TimeoutError('preview clock ended at frame %d' % f)
        sc.frame_set(f)
        if sc.camera != cam:
            raise RuntimeError('camera changed at frame %d' % f)
        if path:
            r.filepath = str(path)
        if 'FINISHED' not in bpy.ops.render.render(write_still=bool(path)):
            raise RuntimeError('could not render frame %d' % f)

    def png(f):
        render(f, dest / ('f%04d.png' % f))
        report['exposure'][f] = camlike.camera_ev(sc)

    # Start with the event and a neighbour on each side. The upper row uses the lock's compositor.
    # Without blur or a post pass it is already the delivery preview, so render those frames only once.
    core = window(n, spec['center'], 3)
    blur = r.use_motion_blur
    again = post or blur
    r.use_motion_blur = False
    spent = {}
    for f in dict.fromkeys(core + pair):
        if f not in core and len(spent) == len(core):
            if not fits(spent, len(pair) - len(core) + (len(pair) if again else 0), len(pair)):
                pair = core
                report['limitations'].append('The render times allowed three paired frames instead of %d.' % min(n, COUNT))
                break
        t = time.time()
        if again:
            render(f, tmp / ('s%d.png' % f))
        else:
            png(f)
        spent[f] = time.time() - t
    report['pair'] = pair
    if again:
        spent.clear()
    r.use_motion_blur = blur
    sc.frame_set(1)
    if post:
        # The scheduler stages its own worker helpers beside the task. open_shot derives the seed
        # from the run directory name and strips only the lens nodes the worker strips.
        sys.path.append(str(Path.cwd()))
        import lookfarm
        farm = tmp / 'run' / Path(spec['run']).name / 'farm'
        farm.mkdir(parents=True)
        view = lookfarm.open_shot(sc, farm, sid)
    else:
        report['camera'] = (camlike._record(sc) or {}).get('kind')

    # Render consecutive frames of the event first, then at the lock's grid, then fill in every interval.
    moments = spec.get('moments', []) + list(reel.grid(n))
    order = pair if provisional else pair + [f for k in moments for f in window(n, k)] + list(range(1, n + 1))
    for f in dict.fromkeys(order):
        if f in spent:
            continue
        if f not in pair and not fits(spent, 1, len(spent) + 1):
            break
        t = time.time()
        if post:
            render(f)
            lookfarm.save_exr(sc, farm, spec['base'] + f, 'preview', tmp)
        else:
            png(f)
        spent[f] = time.time() - t
    frames = report['frames'] = sorted(spent)
    if len(frames) < n and not provisional:
        report['limitations'].append('The preview clock allowed %d of %d frames. Gaps were not observed.' % (len(frames), n))
    if post:
        finish(farm, dest, view, spec, frames, report)
    files = [dest / ('f%04d.png' % f) for f in pair]
    sharp = [tmp / ('s%d.png' % f) for f in pair] if again else files
    report['pair_size'] = reel.make_sheet(out / 'pair.png', sharp + files, pair * 2, size, len(pair), idpass.FFMPEG)
    report['sha256'] = {str(p.relative_to(out)): reel.digest(p) for p in [out / 'pair.png'] + sorted(dest.glob('*.png'))}
    report['wall_s'] = round(time.time() - started, 2)
    (out / 'preview.json').write_text(json.dumps(report, indent=1, allow_nan=False) + '\n')
    print('PREVIEW', sid, len(frames), 'of', n, 'frames in', report['wall_s'], 's', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        preview(json.loads(sys.argv[sys.argv.index('--') + 1]), Path(folder), Path.cwd() / 'out/time')
    os._exit(0)
