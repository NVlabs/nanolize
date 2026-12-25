# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Measure the contribution of local media before the surface ID render changes the scene.

A volume's container covers no surface. Count the places in the picture that change when its contents are
removed, including light or shadow on a neighbour. This samples the current frame with the file's camera
and shutter, without the compositor. The count is a coarse estimate, separate from the count of pieces.
"""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import numpy as np

import idpass

# The optical pilot (kit/pilots/probe.py) measures 4 x 4 means at 256 x 144 and asks for three tiles
# changing by .04. Keep its sample budget of 16 per pixel but split it into two paired observations.
TILE, DELTA, SAMPLES = 4, .04, 8


@contextmanager
def hidden(objects):
    """A frame update overrides a simple hide_render=True, including on a mesh keyed for just this frame."""
    old = {o: o.hide_render for o in objects}
    muted = {fc: fc.mute for o in old for fc in idpass.control_curves(o, 'hide_render')}
    try:
        for fc in muted:
            fc.mute = True
        for o in old:
            o.hide_render = True
        yield
        dg = bpy.context.evaluated_depsgraph_get()
        if any(not o.evaluated_get(dg).hide_render for o in old):
            raise ValueError('the render did not hide every member of a medium')
    finally:
        for fc, mute in muted.items():
            fc.mute = mute
        for o, hide in old.items():
            o.hide_render = hide


def changed(on, off):
    """Require the same sign in the same channel on both runs, stronger than the repeat noise on either
    side. Keep groups of three touching tiles or more, so isolated specks cannot together pass the rule."""
    a, b = on - off
    noise = np.maximum(abs(on[0] - on[1]), abs(off[0] - off[1]))
    hit = ((a * b > 0) & (np.minimum(abs(a), abs(b)) > np.maximum(DELTA, noise))).any(axis=2)

    def neighbours(x):
        return np.lib.stride_tricks.sliding_window_view(np.pad(x, 1), (3, 3)).sum(axis=(2, 3))
    return hit & (neighbours(hit & (neighbours(hit) >= 3)) > 0)


def measure(sc, directory, groups):
    """{key: [objects]} -> {key: (sample, mask of changed tiles)}. Boxes are fractions from top left.
    One on pair per frame, one off pair per distinct group. Restore the scene even on a failed render."""
    if not groups:
        return {}
    r, c = sc.render, sc.cycles
    step = 256 / max(r.resolution_x, r.resolution_y) / TILE
    w, h = (max(1, round(n * step)) * TILE for n in (r.resolution_x, r.resolution_y))
    settings = [(r, dict(resolution_x=w, resolution_y=h, resolution_percentage=100, use_border=False,
                         use_compositing=False, use_sequencer=False, filepath=r.filepath)),
                (r.image_settings, dict(file_format='PNG', color_mode='RGB', color_depth='8')),
                (c, dict(samples=SAMPLES, time_limit=0, use_adaptive_sampling=False, use_denoising=False,
                         use_animated_seed=False, seed=c.seed))]
    keep = [(block, {k: getattr(block, k) for k in values}) for block, values in settings]
    frame, cam = sc.frame_current, sc.camera

    def pair(path):
        tiles = []
        for seed in (0, 1):
            c.seed = seed
            sc.update_tag()
            a = idpass.render(sc, path)
            if sc.camera != cam or sc.frame_current != frame or c.seed != seed or c.samples != SAMPLES:
                raise ValueError('medium probe changed at render time')
            if a.shape[:2] != (h, w) or not np.isfinite(a).all():
                raise ValueError('invalid picture for the medium probe')
            tiles.append(a[:, :, :3].reshape(h // TILE, TILE, w // TILE, TILE, 3).mean(axis=(1, 3)))
        return np.array(tiles)

    result, cache = {}, {}
    try:
        for block, values in settings:
            for k, v in values.items():
                setattr(block, k, v)
        # The proof and preview folders are checked for unexpected files.
        with TemporaryDirectory(dir=Path(directory).resolve()) as tmp:
            path = Path(tmp) / 'medium.png'
            on = pair(path)
            for key, obs in groups.items():
                names = tuple(o.name for o in obs)
                if not names:
                    raise ValueError('no objects for medium %s' % key)
                if names not in cache:
                    with hidden(obs):
                        m = changed(on, pair(path))
                    ys, xs = np.nonzero(m)
                    box = None
                    if len(xs):
                        box = [float(xs.min() / m.shape[1]), float(ys.min() / m.shape[0]),
                               float((xs.max() + 1) / m.shape[1]), float((ys.max() + 1) / m.shape[0])]
                    rec = dict(frame=frame, members=list(names), size=[w, h], samples_per_seed=SAMPLES, seeds=[0, 1],
                               tile=TILE, delta=DELTA, tiles=len(xs), box=box, share=float(m.mean()))
                    cache[names] = (rec, m)
                result[key] = cache[names]
    finally:
        for block, values in keep:
            for k, v in values.items():
                setattr(block, k, v)
        sc.update_tag()
    return result


def packages(sc, directory, package, moving=()):
    groups = {}
    for o in sc.objects:
        if o.type == 'VOLUME' or idpass.volume_only(o):
            groups.setdefault(package(o), []).append(o)
            if o.name in moving:
                groups.setdefault('moving', []).append(o)
    return measure(sc, directory, groups)


def include(row, surface, sample):
    """Union at ID resolution so a package with a volume in front of its own surface gets each pixel once."""
    report, tiles = sample
    h, w = surface.shape
    mask = tiles[np.ix_(np.arange(h) * len(tiles) // h, np.arange(w) * tiles.shape[1] // w)]
    row.update(volume=report, volume_share=float(mask.mean()), surface_share=float(surface.mean()))
    surface |= mask
    row['pixel_share'] = float(surface.mean())
