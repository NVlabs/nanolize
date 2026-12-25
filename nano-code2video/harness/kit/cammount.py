#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""cammount.py: how a camera moves against what it is fixed to, in the units a camera person uses.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import cammount
    m = cammount.of_file(scene, cam, carrier=hull)                # in Blender: the camera of a saved file, against its carrier
    m = cammount.of_channels('out/data', 'cam', carrier='body', lens_mm=16)     # the same from a data folder (numpy only)
    r = cammount.of_track(shift, fps=fps, height=height, hfov_deg=fov)          # a measured track of another film, with its own lens and clock
    print(m['say']); print(cammount.compare(m, r)['say'])

    PY kit/cammount.py track SHIFT.npy --fps FPS --height LINES --hfov DEGREES  # the measure of a track, as JSON
    PY kit/cammount.py channels FOLDER cam [--carrier body] [--lens 16]

It only measures. What a mount does to a camera comes from elsewhere: on a shot led by data the camera's pose is
bound to a channel and nothing here or in tremble.py may move it; in a scene without data, tremble.bake() keys an
irregular movement and this file says how large it came out, in the same units as a measured reference.

The words (measure()):
  slow / fast     the movement under and from 1 Hz, the split kit/proofs.py character() has: what a viewer follows
                  as a move, and what he sees as shake. Slow is the lean of the carrier and the operator's own
                  move; fast is what the mount lets through.
  degrees         RMS, 99th percentile and largest of the fast part, per axis: across (pan), up/down (tilt), roll
  share of frame  the same as parts of the picture's height at this lens (`*_height`), and the shift from one frame
                  to the next (`step_*`): what a viewer sees as shake
  bands           where the fast part's power lies: octaves from the split (1-2, 2-4, 4-8 Hz ...) up to half the
                  samples a second, as character() has them
  ring            after a hit a mount swings and dies away: its frequency and its damping ratio (0.05 rings long,
                  0.2 two or three swings, 0.7 none), from the fast part's correlation with itself
  hits            the largest jumps from one frame to the next, with their times
  tremble         the same sizes in the unit of tremble.py's presets (per cent of the frame width, RMS), so a
                  measured mount can be handed to tremble.bake(strength=...) (as_tremble())
No Blender import at the top: everything but of_file() is numpy.
"""
import json
import math
import os
import sys

import numpy as np

SPLIT = 1.0                                         # Hz between the slow and the fast part: the split of kit/proofs.py character()
AXES = ('across', 'updown', 'roll')


# ---------------------------------------------------------------- the measure
def _split(p, rate):
    """A series without its straight drift, as (slow, fast): under and over SPLIT. Before it is split the series is
    continued past both ends by its own mirror through the end point: a slow lean that does not end where it
    began would otherwise leave a shake behind at the ends that nobody made."""
    n = len(p)
    t = np.arange(n) / rate
    p = p - np.polyval(np.polyfit(t, p, 1), t)
    ext = np.concatenate([2 * p[0] - p[:0:-1], p, 2 * p[-1] - p[-2::-1]])
    f = np.fft.rfftfreq(len(ext), 1.0 / rate)
    slow = np.fft.irfft(np.where(f < SPLIT, np.fft.rfft(ext), 0), len(ext))[n - 1:2 * n - 1]
    return slow, p - slow


def _ring(fast, rate):
    """Frequency and damping of the swing, from the fast part's correlation with itself: a mount that is hit again
    and again swings at its own frequency; the depth of the first trough of the correlation says how fast a swing
    dies (depth d: damping ratio = -ln d / sqrt(pi^2 + ln^2 d))."""
    n = len(fast)
    ac = np.correlate(fast, fast, 'full')[n - 1:]
    if ac[0] <= 0:
        return dict(hz=None, damping_ratio=None, settle_s=None, first_zero_s=None, trough=None)
    ac = ac / ac[0]
    neg = np.nonzero(ac < 0)[0]
    if not len(neg):
        return dict(hz=None, damping_ratio=None, settle_s=None, first_zero_s=None, trough=None)
    z = int(neg[0])
    i = z
    while i + 1 < min(n - 1, int(rate)) and ac[i + 1] < ac[i]:
        i += 1
    lag, depth = float(i), float(-ac[i])
    if 0 < i < n - 1:                               # the trough between samples: a parabola through three of them
        a, b, c = ac[i - 1], ac[i], ac[i + 1]
        den = a - 2 * b + c
        if den > 1e-12:
            d = 0.5 * (a - c) / den
            lag, depth = i + d, float(-(b - 0.25 * (a - c) * d))
    depth = min(max(depth, 1e-6), 0.999)
    zeta = -math.log(depth) / math.sqrt(math.pi ** 2 + math.log(depth) ** 2)
    hz = rate / (2.0 * lag)
    wn = 2 * math.pi * hz / math.sqrt(max(1 - zeta * zeta, 1e-6))
    zero = z - ac[z] / (ac[z] - ac[z - 1]) if z > 0 else float(z)     # where the correlation first crosses zero
    return dict(hz=round(hz, 2), damping_ratio=round(zeta, 3), settle_s=round(3.0 / (zeta * wn), 3), first_zero_s=round(float(zero) / rate, 4),
                trough=round(-depth, 3))


def _frame_steps(p, rate, fps):
    """Measure at picture times even when the simulation rate is not a multiple of fps."""
    n = int(math.floor((len(p) - 1) * fps / rate + 1e-9)) + 1
    pos = np.arange(n) * (rate / fps)
    return np.diff(np.interp(pos, np.arange(len(p)), p))


def _axis(p, rate, fps, per_height):
    n = len(p)
    slow, fast = _split(np.asarray(p, np.float64), rate)
    f = np.fft.rfftfreq(n, 1.0 / rate)
    S = np.abs(np.fft.rfft(fast * np.hanning(n))) ** 2
    band = f >= SPLIT
    tot = float(S[band].sum()) or 1.0
    shares, a = {}, SPLIT
    while a < rate / 2.0:                           # octaves, the last one cut at half the samples a second: no band names what cannot be there
        b = min(2.0 * a, rate / 2.0)
        inside = (f >= a) & ((f < b) if b < rate / 2.0 else (f <= rate / 2.0))
        shares['%g-%g Hz' % (a, b)] = round(float(S[inside].sum() / tot), 3)
        a = b
    step = _frame_steps(p, rate, fps)
    var = float(fast.var())
    out = dict(range_deg=float(np.ptp(slow + fast)), slow_rms_deg=float(slow.std()), slow_range_deg=float(np.ptp(slow)), fast_rms_deg=float(fast.std()),
               fast_p99_deg=float(np.percentile(np.abs(fast), 99)), fast_peak_deg=float(np.abs(fast).max()),
               step_rms_deg=float(np.sqrt((step ** 2).mean())) if len(step) else 0.0, step_p99_deg=float(np.percentile(np.abs(step), 99)) if len(step) else 0.0,
               kurtosis_fast=float(((fast - fast.mean()) ** 4).mean() / var ** 2) if var > 0 else None)
    out = {k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in out.items()}
    if per_height:
        for k_ in ('fast_rms', 'fast_p99', 'step_rms', 'step_p99'):
            out[k_ + '_height'] = round(out[k_ + '_deg'] / per_height, 5)
    out.update(fast_power_share=shares, strongest_hz=[round(float(x), 2) for x in f[band][np.argsort(S[band])[-3:][::-1]]], ring=_ring(fast, rate))
    return out


def measure(angles, rate, fps=None, deg_per_height=None, deg_per_width=None, what='the camera'):
    """ANGLES: (N, 2) or (N, 3), degrees: how far the camera has turned against its carrier across, up/down (and
    about its own view axis), at RATE samples a second. FPS: the picture's frames a second (default: RATE).
    deg_per_height / deg_per_width: the angle one picture height / width takes at the picture's centre at this lens
    (lens_scale()). Returns the measure, with `say`: one paragraph."""
    a = np.asarray(angles, np.float64)
    if a.ndim != 2 or a.shape[1] not in (2, 3) or len(a) < 16:
        raise ValueError('cammount: angles are (N, 2) or (N, 3) with at least 16 samples, not %r' % (a.shape,))
    fps = float(fps or rate)
    out = dict(samples=len(a), rate=float(rate), fps=fps, seconds=round(len(a) / float(rate), 3), split_hz=SPLIT, deg_per_height=deg_per_height,
               deg_per_width=deg_per_width)
    for i in range(a.shape[1]):
        out[AXES[i]] = _axis(a[:, i], rate, fps, deg_per_height if i < 2 else None)
    s = np.column_stack([_frame_steps(p, rate, fps) for p in a[:, :2].T])
    out['corr_across_updown_step'] = round(float(np.corrcoef(s[:, 0], s[:, 1])[0, 1]), 3) if len(s) > 2 and s[:, 0].std() > 0 and s[:, 1].std() > 0 else None
    m = np.hypot(s[:, 0], s[:, 1])
    out['hits'] = [dict(t=round(float(i / fps), 3), deg=round(float(m[i]), 4)) for i in sorted(np.argsort(m)[-5:][::-1])] if len(m) else []
    if deg_per_width:                               # tremble.py gives its sizes as per cent of the frame width, RMS
        out['tremble'] = dict(slow_pct=[round(100 * out[k_]['slow_rms_deg'] / deg_per_width, 4) for k_ in ('updown', 'across')],
                              fast_pct=[round(100 * out[k_]['fast_rms_deg'] / deg_per_width, 4) for k_ in ('updown', 'across')])
    x, y = out['across'], out['updown']
    worst = y if y['fast_rms_deg'] >= x['fast_rms_deg'] else x
    name = 'up and down' if worst is y else 'across'
    band = max(worst['fast_power_share'].items(), key=lambda kv: kv[1]) if worst['fast_power_share'] else ('', 0)
    ring = worst['ring']
    out['say'] = ('%s over %.1f s: the fast part (over %.1f Hz) is %.3f degrees RMS across and %.3f up and down (99 %% of the time under %.2f and '
                  '%.2f, at most %.2f and %.2f)%s; %s most, with %.0f %% of that power at %s%s; the slow part ranges over %.2f degrees across and %.2f up '
                  'and down%s.' % (
                      what, out['seconds'], SPLIT, x['fast_rms_deg'], y['fast_rms_deg'], x['fast_p99_deg'], y['fast_p99_deg'], x['fast_peak_deg'],
                      y['fast_peak_deg'],
                      '; at this lens that is %.2f %% of the picture height RMS up and down, and %.2f %% from one frame to the next (%.2f %% at the worst '
                      'percent of frames)' % (100 * y['fast_rms_height'], 100 * y['step_rms_height'], 100 * y['step_p99_height']) if deg_per_height else '',
                      name, 100 * band[1], band[0],
                      '; after a hit it swings at %.1f Hz with a damping ratio of %.2f (still for practical purposes after %.2f s)' % (
                          ring['hz'], ring['damping_ratio'], ring['settle_s']) if ring['hz'] else '',
                      x['slow_range_deg'], y['slow_range_deg'],
                      '; roll %.3f degrees RMS fast' % out['roll']['fast_rms_deg'] if 'roll' in out else ''))
    return out


def lens_scale(lens_mm=None, hfov_deg=None, bent=False, aspect=9.0 / 16.0):
    """(degrees per picture width, degrees per picture height) at the picture's centre: from the focal length for a
    36 mm wide frame, or from the angle the picture is wide (BENT: an equidistant small lens, else a straight one)."""
    if lens_mm:
        w = math.degrees(36.0 / float(lens_mm))
    elif hfov_deg:
        half = math.radians(hfov_deg) / 2.0
        w = math.degrees(2.0 * (half if bent else math.tan(half)))
    else:
        raise ValueError('cammount: give lens_mm or hfov_deg')
    return w, w * aspect


# ---------------------------------------------------------------- where the angles come from
def of_track(shift, fps, height, width=None, hfov_deg=100.0, bent=False, what='the reference camera'):
    """A reference clip: SHIFT is (N, 2), the shift in pixels (dx, dy) from each frame to the next of something
    that is fixed to the carrier (a panel, a rail, a handlebar), as a tracker measured it; the picture is HEIGHT
    lines high and HFOV_DEG wide. The shift is read as turning only, which is right for a thing close to the
    camera's axis and wrong by the parallax of a thing that is near and far off the axis."""
    s = np.asarray(shift, np.float64)
    width = float(width or height * 16.0 / 9.0)
    per_w, per_h = lens_scale(hfov_deg=hfov_deg, bent=bent, aspect=height / width)
    # N frame-to-frame differences describe N+1 poses, including the initial rest position.
    angles = np.vstack((np.zeros((1, 2)), np.cumsum(s[:, :2], 0))) * (per_w / width)
    out = measure(angles, fps, fps, per_h, per_w, what)
    out['source'] = dict(kind='track', frames=len(angles), fps=fps, height=height, width=width, hfov_deg=hfov_deg, bent=bool(bent))
    return out


def _matrices(rot):
    """Rotation matrices (N, 3, 3) from Euler angles XYZ in radians (N, 3) or quaternions w, x, y, z (N, 4)."""
    rot = np.asarray(rot, np.float64)
    if rot.shape[1] == 4:
        q = rot / np.linalg.norm(rot, axis=1, keepdims=True)
        w, x, y, z = q.T
        return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], 1),
                         np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], 1),
                         np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1)], 1)
    cx, sx, cy, sy, cz, sz = np.cos(rot[:, 0]), np.sin(rot[:, 0]), np.cos(rot[:, 1]), np.sin(rot[:, 1]), np.cos(rot[:, 2]), np.sin(rot[:, 2])
    return np.stack([np.stack([cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz], 1),
                     np.stack([cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz], 1),
                     np.stack([-sy, sx * cy, cx * cy], 1)], 1)


def turns(cam, carrier=None):
    """The camera's turning against its carrier, as accumulated angles in degrees about the camera's own axes:
    (N, 3) = across (about its up axis), up/down (about its right axis), roll (about its view axis). CAM, CARRIER:
    rotation matrices (N, 3, 3) in the world; without a carrier the camera's turning in the world. Taken step by
    step in the camera's own frame, which is what the picture shows, also where the camera pans far."""
    r = np.asarray(cam, np.float64)
    if carrier is not None:
        r = np.einsum('nji,njk->nik', np.asarray(carrier, np.float64), r)
    d = np.einsum('nji,njk->nik', r[:-1], r[1:])                # each step, in the camera's frame before it
    ang = np.arccos(np.clip((np.trace(d, axis1=1, axis2=2) - 1) / 2, -1, 1))
    k = np.where(ang > 1e-9, ang / np.maximum(np.sin(ang), 1e-12), 1.0) / 2.0
    w = np.stack([d[:, 2, 1] - d[:, 1, 2], d[:, 0, 2] - d[:, 2, 0], d[:, 1, 0] - d[:, 0, 1]], 1) * k[:, None]     # about x (right), y (up), z (back)
    steps = np.degrees(np.stack([w[:, 1], w[:, 0], w[:, 2]], 1))
    return np.concatenate([np.zeros((1, 3)), np.cumsum(steps, 0)], 0)


def _load(folder):
    """The channels of a data folder: (rate, t0, {name: array}). Through kit/channels.py where it is there."""
    try:
        import channels
        d = channels.load(str(folder))
        return float(d.rate), float(getattr(d, 't0', 0.0)), {n: np.asarray(d[n]) for n in d.names}
    except ImportError:
        pass
    path = str(folder) if str(folder).endswith('.npz') else os.path.join(str(folder), 'channels.npz')
    z = np.load(path)
    return float(z['rate']), float(z['t0']) if 't0' in z.files else 0.0, {k[2:]: np.asarray(z[k]) for k in z.files if k.startswith('c_')}


def of_channels(folder, cam='cam', carrier=None, fps=24.0, lens_mm=None, hfov_deg=None, bent=False, frames_before=0, frames=None, what=None):
    """A data folder (out/data): the pose channel CAM against the pose channel CARRIER (None: against the world),
    both in the same coordinates. A pose that is stored against its own support already (a mount against what
    carries it) is measured without CARRIER: taking the carrier's turning off it a second time puts that turning
    into the measure.
    A pose channel is (N, 6): location and Euler angles XYZ in radians, or (N, 7): location and a quaternion
    w, x, y, z (Euler angles are read in the order XYZ). frames_before, frames: the part of the scene's clock that
    is one shot: the scene's clock starts at frame 1 of the first shot, so a shot with FRAMES_BEFORE frames of
    earlier shots before it shows its frame f at (frames_before + f - 1) / fps (default: the whole channel)."""
    rate, t0, ch = _load(folder)
    for n in (cam, carrier):
        if n is not None and (n not in ch or ch[n].ndim != 2 or ch[n].shape[1] not in (6, 7)):
            raise ValueError('cammount: %s has no pose channel %r (channels: %s)' % (folder, n, ', '.join(sorted(ch))))
    i0, i1 = 0, len(ch[cam])
    if frames is not None:
        i0 = max(0, int(round((frames_before / float(fps) - t0) * rate)))
        i1 = min(i1, int(round(((frames_before + frames - 1) / float(fps) - t0) * rate)) + 1)
    a = turns(_matrices(ch[cam][i0:i1, 3:]), _matrices(ch[carrier][i0:i1, 3:]) if carrier else None)
    per_w, per_h = lens_scale(lens_mm, hfov_deg, bent) if (lens_mm or hfov_deg) else (None, None)
    out = measure(a, rate, fps, per_h, per_w, what or ('channel %s against %s' % (cam, carrier or 'the world')))
    out['source'] = dict(kind='channels', folder=str(folder), cam=cam, carrier=carrier, rate=rate, span_s=[round(t0 + i0 / rate, 4), round(t0 + (i1 - 1) / rate, 4)])
    return out


def of_file(scene, camera=None, carrier=None, sub=4, frames=None, what=None):
    """In Blender, on the saved file: the camera against CARRIER (an object; default: the camera's parent; None and
    no parent: against the world), sampled SUB times a frame over FRAMES = (first, last) (default: the shot).
    The lens is read from the camera (a bent lens of camlike.py keeps its focal length at the centre in `lens`)."""
    camera = camera or scene.camera
    carrier = carrier if carrier is not None else camera.parent
    f0, f1 = frames or (scene.frame_start, scene.frame_end)
    keep = (scene.frame_current, scene.frame_subframe)
    cams, bases = [], []
    try:
        for f in range(f0, f1 + 1):
            for s in range(sub if f < f1 else 1):
                scene.frame_set(f, subframe=s / float(sub))
                cams.append(np.array(camera.matrix_world.to_3x3().normalized()))
                if carrier is not None:
                    bases.append(np.array(carrier.matrix_world.to_3x3().normalized()))
    finally:
        scene.frame_set(keep[0], subframe=keep[1])
    r = scene.render
    fps = r.fps / r.fps_base
    cd = camera.data
    aspect = (r.resolution_y * r.pixel_aspect_y) / (r.resolution_x * r.pixel_aspect_x)
    per_w = math.degrees(cd.sensor_width / cd.lens)
    out = measure(turns(np.array(cams), np.array(bases) if bases else None), fps * sub, fps, per_w * aspect, per_w,
                  what or ('camera %s against %s' % (camera.name, carrier.name if carrier is not None else 'the world')))
    out['source'] = dict(kind='file', camera=camera.name, carrier=carrier.name if carrier is not None else None, frames=[f0, f1], sub=sub,
                         lens_mm=round(cd.lens * 36.0 / cd.sensor_width, 3))
    return out


# ---------------------------------------------------------------- two measures side by side
def compare(a, b, names=('this camera', 'the reference')):
    """How measure A stands against measure B: ratios of the fast part, of the shift from frame to frame, where the
    power lies, how it rings; with `say`. A ratio is A over B."""
    out, parts = dict(names=list(names)), []

    def ratio(x, y):
        return round(x / y, 3) if x is not None and y else None
    for ax in ('across', 'updown'):
        p, q = a[ax], b[ax]
        unit = '_height' if 'fast_rms_height' in p and 'fast_rms_height' in q else '_deg'
        out[ax] = dict(fast_rms=ratio(p['fast_rms_deg'], q['fast_rms_deg']), fast_p99=ratio(p['fast_p99_deg'], q['fast_p99_deg']),
                       on_screen=ratio(p['fast_rms' + unit], q['fast_rms' + unit]), step_on_screen=ratio(p['step_rms' + unit], q['step_rms' + unit]),
                       slow_range=ratio(p['slow_range_deg'], q['slow_range_deg']),
                       strongest_band=[max(m['fast_power_share'].items(), key=lambda kv: kv[1])[0] if m['fast_power_share'] else None for m in (p, q)],
                       ring_hz=[p['ring']['hz'], q['ring']['hz']], damping_ratio=[p['ring']['damping_ratio'], q['ring']['damping_ratio']])
        o = out[ax]
        word = 'across' if ax == 'across' else 'up and down'
        if o['fast_rms'] is not None:
            parts.append('%s the fast part is %.2f times that of %s in degrees (%.3f against %.3f RMS)%s, most of it at %s against %s%s' % (
                word, o['fast_rms'], names[1], p['fast_rms_deg'], q['fast_rms_deg'],
                ' and %.2f times on screen' % o['on_screen'] if unit == '_height' and o['on_screen'] is not None else '',
                o['strongest_band'][0], o['strongest_band'][1],
                '; it swings at %.1f Hz and damps with %.2f, against %.1f Hz and %.2f' % (p['ring']['hz'], p['ring']['damping_ratio'], q['ring']['hz'],
                                                                                         q['ring']['damping_ratio']) if p['ring']['hz'] and q['ring']['hz'] else ''))
    out['say'] = '%s against %s: %s.' % (names[0], names[1], '; '.join(parts) or 'nothing to compare')
    return out


def as_tremble(m, preset='ground', fps=24.0, seeds=(1, 2, 3, 4)):
    """What to give tremble.bake() so that its fast part is as large on screen as measure M's: dict(preset,
    strength, say). The preset itself is measured here the same way (ten seconds of it, a few seeds), so the two
    files speak of the same size: a tremble baked with this strength measures, with of_file(), the fast part of
    M. tremble's presets are far calmer than a hard-mounted small camera on a rough surface; this is the factor
    between them. The slow part and the bumps of the preset grow by the same factor."""
    import tremble
    if 'tremble' not in m:
        raise ValueError('cammount: the measure has no lens (deg_per_width); give lens_mm or hfov_deg where it was taken')
    own = []
    for seed in seeds:                              # the preset's channels are per cent of the frame width: measured as if one degree were one per cent
        ch = tremble.channels(240, seed, preset, fps)
        own.append(math.hypot(*measure(np.stack([ch['yaw'], ch['pitch']], 1), fps * tremble.SUB, fps, deg_per_width=100.0)['tremble']['fast_pct']))
    own = float(np.mean(own))
    want = math.hypot(*m['tremble']['fast_pct'])
    k = want / own
    return dict(preset=preset, strength=round(k, 2), fast_pct=round(want, 4), preset_fast_pct=round(own, 4),
                say='tremble.bake(obj, frames, seed, preset=%r, strength=%.2f) gives a fast part (over %.1f Hz) of %.3f %% of the frame width RMS, as '
                    'measured (the preset alone measures %.3f %%)' % (preset, k, SPLIT, want, own))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('track')
    t.add_argument('npy')
    t.add_argument('--fps', type=float, default=30.0)
    t.add_argument('--height', type=float, default=1080.0)
    t.add_argument('--hfov', type=float, default=100.0)
    t.add_argument('--bent', action='store_true')
    c = sub.add_parser('channels')
    c.add_argument('folder')
    c.add_argument('cam')
    c.add_argument('--carrier')
    c.add_argument('--fps', type=float, default=24.0)
    c.add_argument('--lens', type=float)
    a = ap.parse_args(argv)
    m = of_track(np.load(a.npy), a.fps, a.height, hfov_deg=a.hfov, bent=a.bent) if a.cmd == 'track' else of_channels(a.folder, a.cam, a.carrier, a.fps, a.lens)
    print(json.dumps(m, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
