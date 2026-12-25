# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Render frames of a farm once more, exactly as the farm renders them (config qc_act, qcact.py).

    blender -b --factory-startup -t 12 --python-exit-code 1 -P ~/kit/qc/again.py -- SPEC.json OUT

SPEC: {"size": [w, h], "frames": "frames", "groups": [{"index": 0, "sid": "S1", "blend": "blend_0/scene_s1.blend",
"sha256": "...", "frames": [15, 16]}]}; a group is a shot of the farm's plan, `index` its place in the plan, `blend`
the shot's saved file as this task sees it, `sha256` what the plan says the file is; `frames` at the top is the
folder of the farm's own pictures as this task sees it. For every frame: OUT/NNNN.png (NNNN = (index + 1) * 1000 +
frame, the farm's name for it) and, written last, OUT/NNNN.json, a receipt in the farm's form with `qc_again: true`
and `against`: how the picture differs from the one the farm has ({"equal": every pixel is the same, "mean" and
"max": the difference in codes, "tile": the largest mean difference of one block of the picture, a 32nd of its
width by an 18th of its height}; null when the farm has no picture of that size to compare). Two renders of one
frame are never the same file (a PNG carries the time it was rendered), so the pictures are compared, not the
files. OUT/again.json lists every frame with what became of it.

The file is opened without running its Python, and rendered with the file's own settings. The lines between
"as the farm's worker" and "end" are the lines of pworker.open_group(); a test compares them (tests/more/
qcact_again.py), so that a frame rendered here is the picture the farm would have rendered. A picture that is
black, flat, not finite or of another size is refused as the worker refuses it, and no receipt is written.
This is not a second farm: it renders a handful of frames that the quality check doubts, once.
"""
import hashlib
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cuda_setup  # noqa: E402

MIN_MEAN, MIN_STD = 0.004, 0.002       # as pworker.py: a frame darker or flatter than this is rejected (fractions of full scale)


def pixels(path):
    im = bpy.data.images.load(str(path), check_existing=False)
    try:
        w, h = im.size
        buf = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(buf)
    finally:
        bpy.data.images.remove(im)
    return buf.reshape(h, w, 4)[::-1, :, :3]


def stats(rgb):
    y = rgb @ np.array([.2126, .7152, .0722], np.float32)
    return dict(mean=float(y.mean()), std=float(y.std()), finite=bool(np.isfinite(y).all()), size=[rgb.shape[1], rgb.shape[0]])


def against(rgb, old):
    """How this picture differs from the one the farm has, in codes of 8 bits; None when there is none to compare."""
    try:
        was = pixels(old)
    except Exception:
        return None
    if was.shape != rgb.shape or not rgb.size:
        return None
    d = np.abs(rgb - was).max(axis=2) * 255.0
    h, w = d.shape
    th, tw = max(1, h // 18), max(1, w // 32)
    # Include the last partial tile on each axis.
    rows, cols = np.arange(0, h, th), np.arange(0, w, tw)
    total = np.add.reduceat(np.add.reduceat(d, rows, axis=0), cols, axis=1)
    tiles = total / np.outer(np.diff(rows, append=h), np.diff(cols, append=w))
    return dict(equal=bool(d.max() == 0), mean=round(float(d.mean()), 4), max=round(float(d.max()), 2), tile=round(float(tiles.max()), 4))


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def open_group(g):
    if digest(g['blend']) != g['sha256']:
        raise RuntimeError('farm file changed: ' + g['sid'])
    bpy.ops.wm.open_mainfile(filepath=str(Path(g['blend']).resolve()), use_scripts=False)
    sc = bpy.context.scene
    cuda_setup.enable_cuda(sc)
    r = sc.render
    # as the farm's worker
    r.compositor_device = 'CPU'
    r.use_persistent_data = True
    r.use_border = False
    r.resolution_percentage = 100
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.image_settings.compression = 15
    r.use_file_extension = True
    # end
    return sc, sc.camera, [r.resolution_x, r.resolution_y]


def main():
    args = sys.argv[sys.argv.index('--') + 1:]
    spec, out = json.loads(Path(args[0]).read_text()), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for g in spec['groups']:
        sc, camera, size = open_group(g)
        for f in g['frames']:
            fid = (g['index'] + 1) * 1000 + f
            t0 = time.time()
            sc.frame_set(f)
            if not sc.camera or sc.camera != camera:
                raise RuntimeError('camera changed after frame_set')
            tmp = out / ('part_%04d.png' % fid)
            tmp.unlink(missing_ok=True)
            sc.render.filepath = str(tmp)
            if 'FINISHED' not in bpy.ops.render.render(write_still=True):
                raise RuntimeError('frame not rendered')
            rgb = pixels(tmp)
            s = stats(rgb)
            bad = None
            if s['size'] != size or s['size'] != spec['size']:
                bad = 'wrong size'
            elif not s['finite']:
                bad = 'not finite'
            elif s['mean'] < MIN_MEAN:
                bad = 'black (mean %.5f)' % s['mean']
            elif s['std'] < MIN_STD:
                bad = 'flat (std %.5f)' % s['std']
            row = dict(frame=fid, shot=g['sid'], f=f, render_s=time.time() - t0, mean=s['mean'], std=s['std'], size=s['size'], begin=t0)
            if bad:
                tmp.unlink(missing_ok=True)
                rows.append(dict(row, rejected=bad))
                continue
            row.update(sha256=digest(tmp), blend_sha256=g['sha256'], qc_again=True,
                       against=against(rgb, Path(spec['frames']) / ('%04d.png' % fid)) if spec.get('frames') else None)
            tmp.replace(out / ('%04d.png' % fid))
            part = out / ('.%04d.json' % fid)
            part.write_text(json.dumps(row))
            part.replace(out / ('%04d.json' % fid))
            rows.append(row)
            print('again: frame', fid, 'in %.1f s' % row['render_s'], flush=True)
    (out / 'again.json').write_text(json.dumps(dict(frames=rows, samples=bpy.context.scene.cycles.samples), indent=1))


main()
