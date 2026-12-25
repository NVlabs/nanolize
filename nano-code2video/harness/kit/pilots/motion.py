#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""How much a viewer sees move in each shot of a finished render. Report only.

    python3 motion.py FRAMES_DIR PLAN.json CONTRACTS.json OUT.json [--pairs 8] [--width 480] [--floor 0.01] [--ffmpeg FILE]

FRAMES_DIR holds the farm's frames (NNNN.png = 1000 * (place of the shot in PLAN.json's groups) + frame).
For each shot, `pairs` pairs of neighbouring frames spread over its whole length are compared at `width` pixels:
    share        part of the picture that changes by more than the grain does (the larger of 6/255 and four
                 times the pair's own noise level, at most 20/255, so that grain alone does not count as motion)
    shift        how far the whole picture moved between the two frames (a camera move), in picture widths
    share_local  the same share after that move is taken out: things moving on their own
The default floor, 0.01, is the lowest tenth of what this measure gave on the 80 shots of the 21 archived runs
that still had their frames (median 0.078; 2026-12-20): a place to start looking, not a line a shot must clear.
A shot is marked `low` when the median share is under `floor`; a shot the contract marks as a hold
(`"hold": true`) is exempt and says so. A shot that could not be measured is "failed" with the reason, which is
not the same as "nothing found". Needs numpy and ffmpeg; one thread.
"""
import json
import os
import subprocess
import sys

import numpy as np


def frame(ff, path, width):
    p = subprocess.run([ff, '-nostdin', '-v', 'error', '-threads', '1', '-i', path, '-vf', 'scale=%d:-2:flags=area' % width,
                        '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, timeout=120)
    if p.returncode or not p.stdout or len(p.stdout) % (width * 3):
        raise ValueError('cannot read %s: %s' % (os.path.basename(path), p.stderr.decode('utf-8', 'replace')[-160:]))
    rgb = np.frombuffer(p.stdout, np.uint8).reshape(-1, width, 3).astype(np.float32) / 255.0
    return rgb @ np.array([.2126, .7152, .0722], np.float32)


def shift_of(a, b):
    """The whole-picture move from a to b (dx, dy in pixels) by phase correlation."""
    fa, fb = np.fft.rfft2(a - a.mean()), np.fft.rfft2(b - b.mean())
    x = fb * np.conj(fa)
    c = np.fft.irfft2(x / np.maximum(np.abs(x), 1e-9), s=a.shape)
    dy, dx = np.unravel_index(int(np.argmax(c)), c.shape)
    h, w = a.shape
    return (dx - w if dx > w // 2 else dx), (dy - h if dy > h // 2 else dy)


def pair(a, b):
    d = b - a
    dx, dy = shift_of(a, b)
    h, w = a.shape
    dc = d
    if (dx or dy) and abs(dx) < w // 2 and abs(dy) < h // 2:
        ya, yb = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
        xa, xb = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
        dc = b[yb, xb] - a[ya, xa]
    # the grain is read where the picture stands still: after the whole-picture move is taken out, so that a
    # camera move over a detailed picture is not mistaken for noise; and it never hides more than 20/255
    sigma = 1.4826 * float(np.median(np.abs(dc - np.median(dc))))
    thr = max(6 / 255.0, min(4 * sigma, 20 / 255.0))
    share = float((np.abs(d) > thr).mean())
    return dict(share=share, share_local=min(share, float((np.abs(dc) > thr).mean())), shift=float(np.hypot(dx, dy) / w), noise=sigma)


def starts(n, pairs):
    """First frames of the pairs: spread over the whole shot, both ends included."""
    if n < 2:
        return []
    k = min(pairs, n - 1)
    return sorted({1 + int(round(i * (n - 2) / max(k - 1, 1))) for i in range(k)})


def shot(ff, folder, base, n, width, pairs, floor, hold):
    rec = dict(frames=n, hold=hold, floor=floor)
    try:
        rows, cache = [], {}

        def get(f):
            if f not in cache:
                cache[f] = frame(ff, os.path.join(folder, '%04d.png' % (base + f)), width)
            return cache[f]
        for f in starts(n, pairs):
            r = pair(get(f), get(f + 1))
            r['frame'] = f
            rows.append(r)
            cache.pop(f, None)
        if not rows:
            raise ValueError('a shot of %d frame(s) has no pair to compare' % n)
        v = np.array([r['share'] for r in rows])
        rec.update(status='measured', pairs=rows, median=float(np.median(v)), p10=float(np.percentile(v, 10)),
                   p90=float(np.percentile(v, 90)), peak=float(v.max()),
                   median_local=float(np.median([r['share_local'] for r in rows])),
                   median_shift=float(np.median([r['shift'] for r in rows])))
        rec['low'] = bool(rec['median'] < floor)
        rec['flag'] = bool(rec['low'] and not hold)
    except Exception as e:
        rec.update(status='failed', error=repr(e)[:300], low=None, flag=None)
    return rec


def main(argv):
    opt = {'--pairs': 8, '--width': 480, '--floor': .01, '--ffmpeg': os.path.expanduser('~/bin/ffmpeg')}
    args = []
    it = iter(argv)
    for a in it:
        if a in opt:
            opt[a] = type(opt[a])(next(it))
        else:
            args.append(a)
    folder, plan, contract, out = args
    if not os.path.isfile(opt['--ffmpeg']):
        import shutil
        opt['--ffmpeg'] = shutil.which('ffmpeg') or opt['--ffmpeg']
    groups = json.load(open(plan))['groups']
    holds = {s.get('id'): s.get('hold') is True for s in (json.load(open(contract)).get('shots') or [])}
    res = dict(width=opt['--width'], pairs=opt['--pairs'], floor=opt['--floor'], shots={})
    for gi, g in enumerate(groups):
        res['shots'][g['sid']] = shot(opt['--ffmpeg'], folder, (gi + 1) * 1000, int(g['frames']), opt['--width'], opt['--pairs'],
                                      opt['--floor'], holds.get(g['sid'], False))
    with open(out, 'w') as f:
        json.dump(res, f, indent=1, sort_keys=True)
    print('motion: %d shots, %d low, %d failed' % (len(res['shots']), sum(1 for s in res['shots'].values() if s.get('flag')),
                                                 sum(1 for s in res['shots'].values() if s['status'] == 'failed')))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
