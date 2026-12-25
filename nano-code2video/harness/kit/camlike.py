# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""camlike.py: a camera that reads as a real small camera (action, dash, phone, security, broadcast). Blender 4.5, Cycles.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import camlike
    rec = camlike.apply(scene, scene.camera, 'action', light='overcast')     # in shot_<id>.py, after the camera is placed
    got = camlike.expose(scene)                 # optional: the exposure follows the picture, keyed into the file
    print(rec['say']); print(got['say'])

A film camera is a choice of lens, stop and stock by a person. A small camera is a fixed wide lens that bends
straight lines, a tiny sensor on which everything is sharp, and a program that sets the exposure by itself, a
little late. apply() sets up these pieces on one camera and one shot; each piece can be given, changed or left out:

  lens       a real bent projection (a Cycles panoramic camera with a polynomial lens, fitted here), the field of
             view of the kind, and `correct`: how much of the bend the camera's own processing takes out
             (0 = the lens as it is, 1 = straight lines: then it is an ordinary perspective camera)
  focus      fixed at the hyperfocal distance of the small sensor: sharp from about half a metre to the horizon, no pull
  shutter    the exposure time follows the light (`light`: a word or an exposure value), short in daylight, never
             longer than 1/50 s; what the time cannot give is gain, and gain is noise. Written before the lock
             decides the shutter (kit/shutter.py), so it counts as the author's; a `shutter` in the contract still
             wins. Rolling shutter (`roll`) is an option.
  layer      what the lens and the sensor add, as compositor nodes: built on filmlook.lens() (the same grain
             generator and the same colour fringes, never a second one), with the sensor's own law for the noise
             (it grows in the shadows and with gain), veiling glare and a little bloom, softer corners, a highlight
             that rolls off to white, a sharpening halo, the camera's saturation and contrast
  exposure   one node of that layer holds the exposure in stops. expose() meters small renders of the shot (or the
             reel of the lock), runs the camera's response over them and keys the node: plain keys, nothing else.

After the farm (config `film_look`): the layer is left out of the render like every lens layer, and kit/lensfilm
calls prepare() and finish() of this file for each shot that carries a camera: the exposure is metered on the
real scene-linear frames, the same response runs over the whole shot, and the same processing is applied in numpy.

Pure numpy and usable anywhere: settle(), respond(), weights(), shutter_rule(), lens_fit(), preset(), after(),
prepare(), finish(). Needs Blender: apply(), expose(), pane(), to_view(), from_contract(), check().
No Blender import at the top. The card is ~/kit/cards/camlike.md; the mount's measures are in ~/kit/cammount.py.
"""
import copy
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROP = 'c2v_camlike'                    # scene property: the record of the camera this shot is filmed with (JSON text)
NODE = 'FILM_lens_cam_'                 # this file's compositor nodes; inside the FILM_lens layer, so the farm's look path leaves them out with it
GAIN = NODE + 'gain'                    # the node whose Exposure input holds the exposure in stops
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
GROUPS = ('camera', 'shutter', 'aperture', 'focus')     # what a later stage may be forbidden to change (kit/lookpass.py)
STEPS = 3                               # motion steps of the camera object: the renderer reads its pose at nine moments of the exposure
FILL_S = 120.0                          # seconds the build that saves a shot may spend on metering the frames between its four a second
# The metering of a build is bounded by time, not by a count: a small render of a heavy animated scene costs the
# scene's whole frame change, whatever its size. All of expose()'s renders (grid, refinement, filling) end here.
BUDGET_S = 420.0                        # seconds of metering in the build that saves a shot
PREVIEW_S = 90.0                        # seconds of metering in a preview build
COARSEST_S = 2.0                        # seconds of film between two readings of the grid at most, unless the budget does not hold even that
KEPT = 0.25                             # share of the budget a finer grid leaves for the frames where the light changes

# The light a shot is filmed in, as an exposure value at ISO 100. A scene's pixel values do not say it (a render is
# already "exposed"), so the author says it; guess_light() is a fallback and is recorded as a guess.
LIGHT = dict(sun=15.0, day=14.0, cloud=13.0, overcast=12.0, shade=11.0, dull=10.0, dusk=8.0, interior=7.0, room=5.5, street=4.0, night=2.5)

# Every number of a kind is a default and can be given to apply(). They are estimates by class of camera, from how
# such cameras are built (sensor width, fixed stop, read-out time) and from what their footage is known to do (a
# meter that protects highlights, a response of some tenths of a second, lifted shadows, a sharpening halo); none is
# a measurement of one camera or of one film's footage. A film that measured its own reference gives its values.
# Lengths: lens_mm for a 36 mm wide frame, sensor_mm
# the real sensor's width; pixel sizes of `process` for a picture 3840 wide (they scale with the picture).
#   exposure   tau_bright / tau_dark: seconds of the first-order response when the picture got brighter / darker;
#              stops: the range the exposure may take, against the scene as it is lit; dead: a change of the metered
#              value under this many stops starts no move; step: the size of one step of the exposure, in stops;
#              meter: centre, average, lower, or a box [x0, y0, x1, y1] (0..1 from the top left); target: the mean the
#              meter aims at (scene-linear, after clipping); bias: stops added to what the meter wants; burn: the share
#              of the metered picture that may be burnt out (the meter takes the exposure down until no more is: a
#              dark room with a large bright window is exposed for the window); guard: the most stops it takes off
#              for that (a window many stops over is given up)
#   process    veil: share of the light spread over the whole picture; bloom: share spread near; soft / corner:
#              Gaussian sigma at the centre / added at the corner; fringe: pixels red is imaged larger and blue smaller
#              at the corner; vignette: share lost at the corner; noise: noise at mid-grey as a share of it, at base
#              gain; floor: noise that stays in black (scene-linear); grain_px, chroma: its size and coloured share;
#              shoulder: the level from which a highlight rolls off to white (0 = hard clip left to the display);
#              lift: stops by which the processing raises the deepest shadows, fading out at mid-grey (the noise in
#              them comes up with them);
#              sharpen: strength of the halo; saturation, contrast; compress: softness when the whole picture moves
#              (after the farm only); dirt: seeded marks on the lens that light up near bright things (after the farm only)
KINDS = {
    'action': dict(
        about='a small camera on a helmet, a chest, a pole or a bracket: very wide, lines bow, everything sharp, hard and punchy',
        lens_mm=16.0, bend='equidistant', correct=0.35, sensor_mm=6.3, fnumber=2.5, shutter_s=(1 / 2000.0, 1 / 50.0), readout_ms=16.0,
        exposure=dict(tau_bright=0.35, tau_dark=0.9, stops=(-3.0, 3.0), dead=0.08, step=1 / 32.0, meter='centre', target=0.18, bias=0.0, burn=0.04, guard=1.5),
        process=dict(veil=0.035, bloom=0.05, soft=0.0, corner=1.6, fringe=1.2, vignette=0.22, noise=0.012, floor=0.0010, grain_px=1.1, chroma=0.5,
                     shoulder=0.72, lift=0.5, sharpen=0.45, saturation=1.12, contrast=1.08, compress=0.0, dirt=0.0)),
    'dash': dict(
        about='a camera behind a front window or on a console that records all day: wide, metered for the lower part of the frame, cheap optics',
        lens_mm=17.0, bend='equidistant', correct=0.15, sensor_mm=5.6, fnumber=1.8, shutter_s=(1 / 1500.0, 1 / 50.0), readout_ms=25.0,
        exposure=dict(tau_bright=0.5, tau_dark=1.3, stops=(-3.0, 3.5), dead=0.1, step=1 / 32.0, meter='lower', target=0.18, bias=0.0, burn=0.08, guard=1.0),
        process=dict(veil=0.05, bloom=0.06, soft=0.0, corner=2.2, fringe=1.8, vignette=0.30, noise=0.018, floor=0.0018, grain_px=1.2, chroma=0.55,
                     shoulder=0.65, lift=0.8, sharpen=0.6, saturation=1.05, contrast=1.12, compress=0.5, dirt=0.0)),
    'phone': dict(
        about='a phone held in a hand: a moderate wide angle with straight lines, heavy processing, quick exposure',
        lens_mm=26.0, bend='equidistant', correct=1.0, sensor_mm=9.8, fnumber=1.8, shutter_s=(1 / 2000.0, 1 / 50.0), readout_ms=10.0,
        exposure=dict(tau_bright=0.3, tau_dark=0.7, stops=(-3.0, 3.0), dead=0.06, step=1 / 32.0, meter='centre', target=0.18, bias=0.0, burn=0.03, guard=2.0),
        process=dict(veil=0.025, bloom=0.04, soft=0.0, corner=1.0, fringe=0.5, vignette=0.12, noise=0.008, floor=0.0007, grain_px=1.0, chroma=0.4,
                     shoulder=0.8, lift=0.8, sharpen=0.55, saturation=1.15, contrast=1.05, compress=0.0, dirt=0.0)),
    'security': dict(
        about='a fixed camera under a ceiling or on a wall: wide and bent, slow to adjust, soft, noisy, hard sharpening',
        lens_mm=15.0, bend='equidistant', correct=0.10, sensor_mm=5.6, fnumber=1.6, shutter_s=(1 / 1000.0, 1 / 50.0), readout_ms=30.0,
        exposure=dict(tau_bright=0.8, tau_dark=1.5, stops=(-2.5, 4.0), dead=0.12, step=1 / 16.0, meter='average', target=0.18, bias=0.0, burn=0.2, guard=0.7),
        process=dict(veil=0.06, bloom=0.08, soft=1.3, corner=2.6, fringe=2.2, vignette=0.30, noise=0.02, floor=0.0025, grain_px=1.3, chroma=0.6,
                     shoulder=0.6, lift=0.4, sharpen=0.7, saturation=0.92, contrast=1.15, compress=0.7, dirt=0.0)),
    'broadcast': dict(
        about='a shoulder or tripod camera of a news or sports crew: a zoom with straight lines, deep focus, an operator on the iris',
        lens_mm=35.0, bend='equidistant', correct=1.0, sensor_mm=9.6, fnumber=4.0, shutter_s=(1 / 100.0, 1 / 50.0), readout_ms=6.0,
        exposure=dict(tau_bright=0.9, tau_dark=0.9, stops=(-2.0, 2.0), dead=0.15, step=1 / 32.0, meter='centre', target=0.18, bias=0.0, burn=0.02, guard=1.0),
        process=dict(veil=0.015, bloom=0.03, soft=0.0, corner=0.6, fringe=0.4, vignette=0.08, noise=0.006, floor=0.0005, grain_px=1.0, chroma=0.35,
                     shoulder=0.78, lift=0.0, sharpen=0.5, saturation=1.05, contrast=1.05, compress=0.0, dirt=0.0)),
}
BENDS = ('equidistant', 'equisolid', 'stereographic')


# ---------------------------------------------------------------- the kinds
def preset(kind, **over):
    """The numbers of one kind, complete, with what is given in their place: top-level values by name, `exposure`
    and `process` as objects of the values that differ (process=False: no processing at all)."""
    if kind not in KINDS:
        raise ValueError('camlike: no camera kind %r (kinds: %s)' % (kind, ', '.join(sorted(KINDS))))
    p = copy.deepcopy(KINDS[kind])
    p['kind'] = kind
    for k, v in over.items():
        if v is None:
            continue
        if k in ('exposure', 'process'):
            if v is False:
                if k == 'process':
                    p[k] = dict(dict.fromkeys(p[k], 0.0), grain_px=1.0, saturation=1.0, contrast=1.0)
                continue
            bad = sorted(set(v) - set(p[k]))
            if bad:
                raise ValueError('camlike: unknown %s value %s (known: %s)' % (k, ', '.join(bad), ', '.join(sorted(p[k]))))
            p[k].update(v)
        elif k in p:
            p[k] = v
        else:
            raise ValueError('camlike: unknown value %r (known: %s)' % (k, ', '.join(sorted(p))))
    if p['bend'] not in BENDS:
        raise ValueError('camlike: bend is one of %s' % ', '.join(BENDS))
    return p


# ---------------------------------------------------------------- the lens (numpy)
def _bend(theta, bend):
    if bend == 'equisolid':
        return 2.0 * np.sin(theta / 2.0)
    if bend == 'stereographic':
        return 2.0 * np.tan(theta / 2.0)
    return theta


def radius(theta, f, bend='equidistant', correct=0.0):
    """Where a ray that comes in at THETA (radians from the axis) lands, in mm from the centre of the frame, for a
    lens of focal length F at the centre: the bent lens and the straight one, mixed by CORRECT."""
    theta = np.asarray(theta, np.float64)
    return f * ((1.0 - correct) * _bend(theta, bend) + (correct * np.tan(theta) if correct else 0.0))


def _theta_table(f, bend, correct):
    top = math.radians(86.0) if correct > 0 else (math.radians(175.0) if bend == 'equidistant' else math.radians(170.0))
    t = np.linspace(0.0, top, 6000)
    return t, radius(t, f, bend, correct)


def lens_fit(f, bend, correct, width_mm, height_mm):
    """The polynomial lens of Cycles for this projection. Cycles wants the angle as a polynomial of the distance from
    the centre in mm, theta = -(k0 + k1 r + k2 r^2 + k3 r^3 + k4 r^4), so the fit is of theta against r, out to the
    corner. Returns dict(k: the five coefficients, fov: the angle to give as fisheye_fov (radians), hfov_deg,
    vfov_deg, dfov_deg, fit_error_deg: the largest error of the fit inside the frame)."""
    t, r = _theta_table(f, bend, correct)
    corner = math.hypot(width_mm, height_mm) / 2.0
    if r[-1] < corner:
        raise ValueError('camlike: a %g mm %s lens does not fill a frame %g mm wide; take a longer lens or more correction' % (f, bend, width_mm))
    at = lambda x: np.interp(x, r, t)                        # noqa: E731
    u = np.linspace(0.0, 1.02, 500)
    want = at(u * corner)
    basis = np.stack([u, u ** 2, u ** 3, u ** 4], 1)
    c = np.linalg.lstsq(basis, want, rcond=None)[0]
    inside = u <= 1.0
    err = float(np.abs(basis @ c - want)[inside].max())
    k = [0.0] + [float(-c[i] / corner ** (i + 1)) for i in range(4)]
    deg = lambda x: round(2.0 * math.degrees(float(at(x))), 2)      # noqa: E731
    return dict(k=k, fov=min(2.0 * float(at(corner)) * 1.04, 2.0 * math.pi), hfov_deg=deg(width_mm / 2.0), vfov_deg=deg(height_mm / 2.0),
                dfov_deg=deg(corner), fit_error_deg=round(math.degrees(err), 4))


def lens_for(hfov_deg, bend, correct, width_mm=36.0):
    """The focal length (mm, for a frame WIDTH_MM wide) at which the picture is HFOV_DEG wide."""
    half = math.radians(hfov_deg) / 2.0
    if correct > 0 and half >= math.radians(85.0):
        raise ValueError('camlike: %g degrees across needs correct=0 (a corrected lens cannot reach it)' % hfov_deg)
    return float(width_mm / 2.0 / radius(half, 1.0, bend, correct))


def poly_radius(theta, k, corner):
    """The inverse of the fitted polynomial: the distance from the centre (mm) for an angle, as the render has it."""
    r = np.linspace(0.0, corner * 1.3, 4000)
    t = -(k[0] + k[1] * r + k[2] * r ** 2 + k[3] * r ** 3 + k[4] * r ** 4)
    keep = np.concatenate([[True], np.diff(t) > 0])
    stop = int(np.argmin(keep)) if not keep.all() else len(r)       # the polynomial is only used where it still rises
    r, t = r[:stop], t[:stop]
    theta = np.asarray(theta, np.float64)
    out = np.interp(theta, t, r)
    return np.where(theta > t[-1], r[-1] * theta / max(t[-1], 1e-9), out)


# ---------------------------------------------------------------- the shutter (numpy)
def shutter_rule(kind, light, fps=24.0, nd=0.0, **over):
    """The exposure time a camera of this kind takes in this light, and the gain that is left to make.
    light: a word of LIGHT or an exposure value at ISO 100 (15 = full sun, 12 = overcast, 7 = a lit interior).
    nd: stops of a neutral filter in front of the lens (a filter is how such a camera gets motion blur in daylight).
    Returns dict(ev, time_s, shutter: the share of the frame interval, gain: the factor above base sensitivity
    (1 = clean), iso, limit: 'short' or 'long' when the time ran into the camera's limit, else None)."""
    p = preset(kind, **over) if isinstance(kind, str) else kind
    ev = float(LIGHT[light]) if isinstance(light, str) else float(light)
    need = p['fnumber'] ** 2 / 2.0 ** (ev - float(nd))              # seconds at ISO 100
    short, long_ = p['shutter_s']
    long_ = min(long_, 1.0 / fps)
    t = min(max(need, short), long_)
    gain = max(1.0, need / t)
    return dict(ev=ev, light=light if isinstance(light, str) else None, nd=float(nd), need_s=need, time_s=t, shutter=round(t * fps, 5), gain=round(gain, 3),
                iso=int(round(100 * gain, -1)), limit='short' if need < short else ('long' if need > long_ else None))


# ---------------------------------------------------------------- the exposure (numpy)
def weights(h, w, meter='centre'):
    """The weight of each pixel of a metering picture (h, w): `centre` (the middle counts most), `average`, `lower`
    (the lower three fifths: the ground in front, not the sky), or a box [x0, y0, x1, y1] in 0..1 from
    the top left."""
    yy, xx = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w, indexing='ij')
    if isinstance(meter, (list, tuple)):
        x0, y0, x1, y1 = [float(v) for v in meter]
        m = ((xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1)).astype(np.float64)
        return m + 0.02 if m.any() else np.ones((h, w))
    if meter == 'average':
        return np.ones((h, w))
    if meter == 'lower':
        return np.where(yy >= 0.4, 1.0, 0.15)
    if meter == 'centre':
        return 0.25 + np.exp(-(((xx - .5) / .35) ** 2 + ((yy - .5) / .35) ** 2))
    raise ValueError('camlike: meter is centre, average, lower or a box [x0, y0, x1, y1], not %r' % (meter,))


def luminance(lin):
    a = np.asarray(lin, np.float32)
    return np.maximum(a[..., :3] @ LUMA if a.ndim == 3 else a, 0.0)


def small(lin, most=64):
    """A metering picture: the luminance of a frame, reduced by block means to at most MOST columns."""
    y = luminance(lin)
    k = max(1, int(math.ceil(y.shape[1] / float(most))))
    h, w = y.shape[0] // k * k, y.shape[1] // k * k
    if h == 0 or w == 0:
        return y
    return y[:h, :w].reshape(h // k, k, w // k, k).mean((1, 3))


def settle(lum, meter='centre', target=0.18, clip=1.0, bias=0.0, burn=None, guard=1.5):
    """The exposure, in stops against the picture as it is, at which this camera would rest on this picture: the
    weighted mean of what the sensor then holds (everything above CLIP held at CLIP) is TARGET. A camera that meters
    its own clipped picture does not darken a room for the sake of a small window that is white anyway. BURN: the
    share of the metered picture (by the meter's weights) that may be burnt out; with it the exposure comes down to
    the one at which that share reaches CLIP, but by GUARD stops at most: a bright outside that fills much of the
    frame is held and the dark around it goes down, a window many stops over is given up (None: no such guard).
    LUM is a luminance picture (scene-linear). A black picture asks for 16 stops; the range of the response bounds it."""
    y = luminance(lum).astype(np.float64)
    w = weights(y.shape[0], y.shape[1], meter)
    w = w / w.sum()

    def mean(e):
        return float((w * np.minimum(y * 2.0 ** e, clip)).sum())
    lo, hi = -16.0, 16.0
    if mean(hi) <= target:
        lo = hi
    elif mean(lo) >= target:
        hi = lo
    for _ in range(48):
        mid = (lo + hi) / 2.0
        if mean(mid) < target:
            lo = mid
        else:
            hi = mid
    e = (lo + hi) / 2.0
    if burn is not None and burn < 1.0:
        order = np.argsort(y, axis=None)
        at = min(int(np.searchsorted(np.cumsum(w.ravel()[order]), 1.0 - float(burn))), y.size - 1)
        top = float(y.ravel()[order][at])                   # the level above which BURN of the meter's weight lies
        if top > 0:
            e = max(e - float(guard), min(e, math.log2(clip / top)))
    return e + bias


def respond(wanted, fps=24.0, tau_bright=0.35, tau_dark=0.9, stops=(-3.0, 3.0), dead=0.08, step=1 / 32.0, start=None, times=None, **_):
    """The exposure a camera really has on each frame, from the exposure it would rest at on each (WANTED, stops):
    a first-order response, quicker when the picture got brighter (the exposure must come down: TAU_BRIGHT seconds)
    than when it got darker (TAU_DARK), held inside the range STOPS, at rest while the wish stays within DEAD of
    where it is (a camera does not hunt after every flicker), and moved in steps of STEP stops. A frame is exposed
    before it is metered: the exposure of a frame answers the picture of the frame before, so the first frame after
    a sudden change still has the old exposure. It starts at rest on the first frame (the camera ran before the
    shot began) unless START gives the exposure it starts from.
    TIMES: the time of each value in seconds, when the values are not one per frame."""
    w = np.clip(np.asarray(wanted, np.float64), stops[0], stops[1])
    n = len(w)
    out = np.empty(n)
    if n == 0:
        return out
    t = np.arange(n) / float(fps) if times is None else np.asarray(times, np.float64)
    e = float(w[0]) if start is None else float(np.clip(start, stops[0], stops[1]))
    moving = start is not None and abs(w[0] - e) > dead
    out[0] = e
    for i in range(1, n):
        err = w[i - 1] - e                                  # what the meter saw on the frame before
        if not moving and abs(err) > dead:
            moving = True
        if moving:
            tau = tau_bright if err < 0 else tau_dark
            e += err * (1.0 - math.exp(-abs(t[i] - t[i - 1]) / max(tau, 1e-6)))
            if abs(w[i - 1] - e) < dead / 4.0:
                moving = False
        out[i] = e
    out = np.clip(out, stops[0], stops[1])
    return np.round(out / step) * step if step else out


def follow(frames, wanted, exposure, fps=24.0, anchor=1, start=None):
    """The response over one shot. FRAMES: frame numbers in rising order (they may have gaps and may begin before
    the shot's first frame: the extra frames of a shot); WANTED: the exposure the camera would rest at on each. The
    camera is at rest on frame ANCHOR, the shot's first own frame (or has the exposure START there), so the shot's
    own frames come out the same with and without extra frames; the frames before it are followed backwards in
    time from there. Returns {frame: stops}."""
    frames = [int(f) for f in frames]
    wanted = [float(v) for v in wanted]
    ex = {k: exposure[k] for k in ('tau_bright', 'tau_dark', 'stops', 'dead', 'step') if k in exposure}
    own = [i for i, f in enumerate(frames) if f >= anchor] or list(range(len(frames)))
    first = own[0]
    out = {}
    fwd = respond([wanted[i] for i in own], fps=fps, start=start, times=[(frames[i] - frames[first]) / float(fps) for i in own], **ex)
    out.update({frames[i]: float(v) for i, v in zip(own, fwd)})
    before = [i for i in range(first, -1, -1)]              # the anchor, then back in time
    if len(before) > 1:
        back = dict(ex, tau_bright=ex.get('tau_dark', 0.9), tau_dark=ex.get('tau_bright', 0.35))
        rev = respond([wanted[i] for i in before], fps=fps, start=out[frames[first]], times=[(frames[first] - frames[i]) / float(fps) for i in before], **back)
        out.update({frames[i]: float(v) for i, v in list(zip(before, rev))[1:]})
    return out


# ---------------------------------------------------------------- after the farm (numpy; called by kit/lensfilm)
def _lensfilm():
    p = os.path.join(HERE, 'lensfilm')
    if p not in sys.path:
        sys.path.insert(0, p)
    import lensfilm
    return lensfilm


def _filmlook():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import filmlook
    return filmlook


def after(spec, record=None):
    """The camera of a shot after the farm, or None. SPEC is the look's `camera` (the config key
    `film_look_camera`): None or "shot" = the camera the shot's file carries (RECORD, written by apply()), if any;
    "off" or false = none; a kind's name = that kind for every shot; an object {"kind": ..., "exposure": {...},
    "process": {...}, "gain": g} = that kind with these values (without "kind": the shot's own camera with them)."""
    if spec in ('off', False) or (spec in (None, 'shot') and not record):
        return None
    rec = record if isinstance(record, dict) else {}
    if spec in (None, 'shot'):
        spec = {}
    if isinstance(spec, str):
        spec = dict(kind=spec)
    if not isinstance(spec, dict):
        raise ValueError('camlike: the camera of a look is a kind\'s name, "shot", "off" or an object, not %r' % (spec,))
    kind = spec.get('kind') or rec.get('kind')
    if not kind:
        return None
    own = rec if rec.get('kind') == kind else {}
    cam = preset(kind, exposure=dict(own.get('exposure') or {}, **(spec.get('exposure') or {})) or None,
                 process=dict(own.get('process') or {}, **(spec.get('process') or {})) or None)
    for k in ('exposure', 'process'):
        cam[k] = {n: cam[k][n] for n in KINDS[kind][k]}
    gain = spec.get('gain', (own.get('shutter') or {}).get('gain', 1.0))
    return dict(kind=kind, exposure=cam['exposure'], process=cam['process'], gain=float(gain), fps=float(rec.get('fps') or spec.get('fps') or 24.0),
                by='look' if spec.get('kind') else 'shot')


def _meter_file(job):
    path, exposure = job
    return small(_lensfilm().read_exr(path) * np.float32(2.0 ** exposure))


# The exposure of a take is one history: the exposure of a frame follows from what the meter saw of every frame
# between the shot's first frame and it. A farm renders a take in chunks, some of them twice, some late, and the
# pass that finishes the frames may run more than once (frames that come later, a restart, another look). So what
# the meter saw is kept: a ledger per shot beside its EXR frames. A frame is metered once (the first metering
# stands, also when the frame is rendered again), and a frame gets an exposure only when the line from the shot's
# first frame to it has no hole; else it is held back, never finished with the exposure of another history.
LEDGER = '%s.meter.npz'
SMALL = 64                              # columns of a metering picture (small())


def ledger_key(cam, view_exposure=0.0, file=None):
    """What a ledger is good for: this version of the shot's file (its sha256), this meter, this view exposure."""
    ex = cam['exposure']
    return json.dumps(dict(file=file, meter=ex['meter'], target=ex['target'], bias=ex['bias'], burn=ex.get('burn'), guard=ex.get('guard'), view_exposure=round(float(view_exposure), 6), most=SMALL),
                      sort_keys=True)


def ledger_read(path, key):
    """A shot's ledger: ({frame: [the exposure the camera would rest at, how much the picture moved against the
    frame beside it (None: not known yet), the metering picture]}, why it is empty or None). A ledger that is not
    there, cannot be read or was written for another KEY counts as none: the frames are then metered from their EXR."""
    if not path or not os.path.isfile(str(path)):
        return {}, 'none'
    try:
        with np.load(str(path), allow_pickle=False) as z:
            if str(z['key']) != key:
                return {}, 'of another version of the shot or another meter'
            return {int(f): [float(w), None if np.isnan(m) else float(m), np.array(t, np.float32)]
                    for f, w, m, t in zip(z['frames'], z['wanted'], z['motion'], z['thumbs'])}, None
    except Exception as e:                                  # half a file, another format: as if there were none, and said
        return {}, 'unreadable (%s)' % type(e).__name__


def ledger_write(path, key, book):
    """Write a ledger whole (a temporary file, then a rename: a reader sees the old one or the new one)."""
    frames = sorted(book)
    tmp = '%s.%d.tmp' % (path, os.getpid())
    with open(tmp, 'wb') as f:
        np.savez(f, key=np.array(key), frames=np.array(frames, np.int32), wanted=np.array([book[k][0] for k in frames], np.float64),
                 motion=np.array([np.nan if book[k][1] is None else book[k][1] for k in frames], np.float64),
                 thumbs=np.stack([np.asarray(book[k][2], np.float32) for k in frames]) if frames else np.zeros((0, 1, 1), np.float32))
    os.replace(tmp, str(path))


def _moved(a, b, gap=1):
    """How much of the picture changed between two metering pictures, 0..1 (a change of the level alone is none)."""
    la, lb = np.log2(a + 0.02), np.log2(b + 0.02)
    d = float(np.abs(lb - lb.mean() - la + la.mean()).mean()) if la.shape == lb.shape else 0.0
    return round(min(1.0, d / 0.5 / max(1, gap)), 4)


def prepare(cam, series, view_exposure=0.0, jobs=1, anchor=1, order=None, book=None):
    """Before the frames of one shot are finished: meter the frames of the shot and run the camera's response.
    SERIES: [(frame number in the shot, path of its EXR)] for every frame of the shot that is on disk, not only the
    ones to finish now. BOOK: what was metered before (ledger_read()); a frame in it is not read again.
    ORDER: the shot's own frames as the farm renders them (1..N, or the frames a plan picks). With it the exposure
    is one history along that line: a frame gets an exposure when every frame from the shot's first one to it is
    metered (now or in the book); the extra frames beyond the shot's ends likewise, each from its end outwards.
    Without ORDER the frames at hand are the take, holes and all, and ANCHOR is its first own frame.
    Returns dict(stops: {frame: exposure}, wanted: {frame: ...}, motion: {frame: 0..1, how much of the picture
    changed against the frame beside it, towards the shot's first frame}, held: the frames of SERIES that got no
    exposure, book: BOOK with the frames metered now, summary: for the report)."""
    series = sorted((int(f), str(p)) for f, p in series)
    book = dict(book or {})
    new = [(f, p) for f, p in series if f not in book]
    work = [(p, float(view_exposure)) for _, p in new]
    if jobs > 1 and len(work) > 1:
        import multiprocessing
        with multiprocessing.get_context('fork').Pool(min(jobs, len(work))) as pool:
            thumbs = pool.map(_meter_file, work, 4)
    else:
        thumbs = [_meter_file(w) for w in work]
    ex = cam['exposure']
    for (f, _), t in zip(new, thumbs):
        book[f] = [settle(t, ex['meter'], ex['target'], 1.0, ex['bias'], ex.get('burn'), ex.get('guard', 1.5)), None, t]
    known = sorted(book)
    if order:
        line = sorted(int(f) for f in order)
        anchor, run, back = line[0], [], []
        for f in line:
            if f not in book:
                break
            run.append(f)
        f = line[-1] + 1
        while len(run) >= len(line) and f in book:          # past the shot's last frame, outwards
            run.append(f)
            f += 1
        f = anchor - 1
        while run and f in book:                            # before its first, outwards
            back.append(f)
            f -= 1
    else:
        run = [f for f in known if f >= anchor] or known
        back = [f for f in known if f < run[0]][::-1] if run else []
    use = back[::-1] + run
    stops = follow(use, [book[f][0] for f in use], ex, cam['fps'], anchor) if use else {}
    for inner, f in list(zip(run, run[1:])) + list(zip(run[:1] + back, back)):
        if book[f][1] is None:
            book[f][1] = _moved(book[inner][2], book[f][2], abs(f - inner))
    if run and book[run[0]][1] is None:
        book[run[0]][1] = 0.0
    held = [f for f, _ in series if f not in stops]
    v = np.array([stops[f] for f in use])
    summary = dict(kind=cam['kind'], by=cam['by'], gain=cam['gain'], frames=len(use), first=use[0] if use else None, last=use[-1] if use else None, anchor=anchor,
                   metered=len(new), known_before=len(book) - len(new), held=len(held))
    lo, hi = ex.get('stops') or (-99.0, 99.0)
    summary['beyond'] = sum(1 for f in use if not lo <= book[f][0] <= hi)     # frames on which the meter asks for more than the kind's range gives
    if use:
        summary.update(stops_min=round(float(v.min()), 3), stops_max=round(float(v.max()), 3), stops_first=round(float(stops[use[0]]), 3),
                       stops_last=round(float(stops[use[-1]]), 3), largest_step=round(float(np.abs(np.diff(v)).max()) if len(v) > 1 else 0.0, 4))
    return dict(stops=stops, wanted={f: book[f][0] for f in known}, motion={f: book[f][1] for f in use}, held=held, book=book, summary=summary)


def _dirt(shape, seed):
    """Marks on a lens: a few dozen soft specks and two smears, the same for every frame of a shot."""
    h, w = shape
    rng = np.random.default_rng([int(seed) & 0xffffffff, 0xd127])
    k = max(1, w // 480)
    hs, ws = h // k + 1, w // k + 1
    m = np.zeros((hs, ws), np.float32)
    yy, xx = np.mgrid[0:hs, 0:ws].astype(np.float32)
    for _ in range(40):
        cx, cy, r = rng.random() * ws, rng.random() * hs, (0.004 + 0.02 * rng.random() ** 2) * ws
        m += np.float32(0.3 + 0.7 * rng.random()) * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))
    for _ in range(2):
        cx, cy, a = rng.random() * ws, rng.random() * hs, rng.random() * np.pi
        u, v = (xx - cx) * np.cos(a) + (yy - cy) * np.sin(a), -(xx - cx) * np.sin(a) + (yy - cy) * np.cos(a)
        m += 0.5 * np.exp(-(u / (0.2 * ws)) ** 2 - (v / (0.012 * ws)) ** 2)
    m = np.clip(m, 0.0, 1.0)
    return np.ascontiguousarray(np.kron(m, np.ones((k, k), np.float32))[:h, :w])


def finish(lin, cam, stops=0.0, view=None, seed=0, frame=0, config=None, motion=0.0, lf=None):
    """One frame after the farm: scene-linear (h, w, 3) -> the camera's picture, uint8 (h, w, 3).
    Order: the lens (glare, softness, fringes, fall-off) -> the sensor (noise at its own level, then the exposure
    of this frame as gain, so that gain lifts the noise with the picture) -> contrast, the roll-off to white ->
    saturation -> the shot's display transform -> the sharpening halo, softness of a picture that moves -> 8 bit.
    (Between contrast and the roll-off the shadows are raised, where the kind's processing does that.)"""
    lf = lf or _lensfilm()
    view = view or {}
    p = cam['process']
    h, w = lin.shape[:2]
    s = w / 3840.0
    half_diag = float(np.hypot(w, h)) / 2.0
    rng = np.random.default_rng([int(seed) & 0xffffffff, int(frame) & 0xffffffff, 0xca3])
    a = np.maximum(lin, 0.0).astype(np.float32)

    # ---- the lens: everything here is linear in the light, so it does not matter that the gain comes after it
    if p['veil'] or p['bloom'] or p['dirt']:
        src = lf.soft_limit(a, 64.0)
        add = np.zeros_like(a)
        if p['bloom']:
            add += np.float32(p['bloom']) * (0.6 * lf.gauss(src, 9.0 * s) + 0.4 * lf.gauss(src, 36.0 * s) - src)
        wide = lf.gauss(src, 300.0 * s) if (p['veil'] or p['dirt']) else None
        if p['veil']:
            add += np.float32(p['veil']) * (wide - src)
        if p['dirt']:
            add += np.float32(p['dirt']) * _dirt((h, w), seed)[:, :, None] * (0.5 * wide + 0.5 * lf.gauss(src, 80.0 * s))
        a = a + add
    yy = ((np.arange(h, dtype=np.float32) - (h - 1) / 2.0) / half_diag) ** 2
    xx = ((np.arange(w, dtype=np.float32) - (w - 1) / 2.0) / half_diag) ** 2
    r2 = (yy[:, None] + xx[None, :])[:, :, None]
    if p['soft'] or p['corner']:
        centre = lf.gauss(a, p['soft'] * s) if p['soft'] else a
        a = centre + (lf.gauss(a, math.hypot(p['soft'], p['corner']) * s) - centre) * r2 if p['corner'] else centre
    if p['fringe']:
        a = a.copy()
        a[:, :, 0] = lf.scale_shift(a[:, :, 0], 1.0 + p['fringe'] * s / half_diag, 0.0, 0.0)
        a[:, :, 2] = lf.scale_shift(a[:, :, 2], 1.0 - p['fringe'] * s / half_diag, 0.0, 0.0)
    if p['vignette']:
        a = a * (1.0 - np.float32(p['vignette']) * r2)

    # ---- the sensor
    if p['noise'] or p['floor']:
        g = float(cam.get('gain', 1.0))
        sig = np.sqrt(np.float32(p['noise'] ** 2 * 0.18 * g) * (a @ LUMA) + np.float32((p['floor'] * g) ** 2))
        shared = lf.noise(rng, (h, w), p['grain_px'] * s)
        ch = float(np.clip(p['chroma'], 0.0, 1.0))
        if ch > 0:
            grain = np.stack([np.sqrt(1.0 - ch * ch) * shared + ch * lf.noise(rng, (h, w), p['grain_px'] * s) for _ in range(3)], -1)
        else:
            grain = shared[:, :, None]
        a = a + sig[:, :, None] * grain
    a = a * np.float32(2.0 ** float(stops))
    a = np.maximum(a, 0.0)                                  # noise under black is cut off, as a sensor's black level does: shadows lift a little
    if p['contrast'] != 1:
        lum = a @ LUMA
        a = a * (np.float32(0.18) * np.power(np.maximum(lum, 1e-6) / np.float32(0.18), np.float32(p['contrast'])) / np.maximum(lum, 1e-6))[:, :, None]
    if p.get('lift'):                                       # the processing raises the shadows, and the noise in them; mid-grey and above stay
        lum = a @ LUMA
        a = a * np.exp2(np.float32(p['lift']) * np.square(np.clip(1.0 - lum / np.float32(0.18), 0.0, 1.0)))[:, :, None]
    standard = (view.get('view_transform') or 'Standard') == 'Standard'
    if p['shoulder'] and standard:                          # another view transform has a shoulder of its own
        k = np.float32(p['shoulder'])
        lum = (a @ LUMA)[:, :, None]
        near = np.clip((lum - k) / np.float32(1.6 - p['shoulder']), 0.0, 1.0)
        a = lum + (a - lum) * (1.0 - 0.6 * near * near * (3.0 - 2.0 * near))        # a channel that clips alone would turn the sky cyan
        a = np.minimum(a, k + (1.0 - k) * np.tanh((a - k) / (1.0 - k)))
    if p['saturation'] != 1:
        lum = (a @ LUMA)[:, :, None]
        a = np.maximum(lum + (a - lum) * np.float32(p['saturation']), 0.0)

    # ---- the picture the camera writes
    d = lf.display(a, view, config)
    if p['sharpen']:
        y = d @ LUMA
        d = np.clip(d + np.float32(p['sharpen']) * (y - lf.gauss(y, max(1.3 * s, 0.6)))[:, :, None], 0.0, 1.0)
    if p['compress'] and motion > 0:
        d = lf.gauss(d, p['compress'] * float(motion) * 2.0 * s)
    return lf.to8(d, rng, 0.5)


# ---------------------------------------------------------------- in the file (Blender)
def _record(scene):
    try:
        rec = json.loads(scene.get(PROP) or 'null')
    except (TypeError, ValueError):
        rec = None
    return rec if isinstance(rec, dict) else None


def _frame_mm(cd, render):
    """Width and height of the picture on the sensor, in mm, as Cycles takes them."""
    rx, ry = render.resolution_x * render.pixel_aspect_x, render.resolution_y * render.pixel_aspect_y
    if cd.sensor_fit == 'VERTICAL':
        return cd.sensor_height * rx / ry, cd.sensor_height
    if cd.sensor_fit == 'AUTO' and ry > rx:
        return cd.sensor_width * rx / ry, cd.sensor_width
    return cd.sensor_width, cd.sensor_width * ry / rx


def _fcurves(owner):
    """The F-curves of a data block: those of its own slot of the action (Blender 4.5 keeps curves per slot)."""
    ad = owner.animation_data if owner is not None else None
    if ad is None or ad.action is None:
        return None
    slot = getattr(ad, 'action_slot', None)
    if slot is None or not hasattr(ad.action, 'layers'):
        return ad.action.fcurves
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            if bag is not None:
                return bag.fcurves
    return None


def guess_light(scene):
    """A modest guess of the light from the lamps, for a shot whose author did not say it: a strong sun lamp is
    daylight, a weak one dusk; lamps without a sun are an interior; a world alone is an overcast day."""
    suns = [o.data.energy for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render]
    lamps = [o for o in scene.objects if o.type == 'LIGHT' and o.data.type != 'SUN' and not o.hide_render]
    if suns and max(suns) >= 1.5:
        return 'day'
    if suns and max(suns) >= 0.4:
        return 'cloud'
    if suns and max(suns) >= 0.03:
        return 'dusk'
    return 'interior' if lamps else 'overcast'


def _lens(scene, camera, p, rec):
    cd = camera.data
    sw, sh = _frame_mm(cd, scene.render)
    f = p['lens_mm'] * sw / 36.0
    if p['correct'] >= 0.999:
        cd.type = 'PERSP'
        cd.lens = f
        fit = dict(k=None, hfov_deg=round(2 * math.degrees(math.atan(sw / 2 / f)), 2), vfov_deg=round(2 * math.degrees(math.atan(sh / 2 / f)), 2),
                   dfov_deg=round(2 * math.degrees(math.atan(math.hypot(sw, sh) / 2 / f)), 2), fit_error_deg=0.0)
    else:
        fit = lens_fit(f, p['bend'], p['correct'], sw, sh)
        cd.type = 'PANO'
        cd.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'
        cd.fisheye_fov = fit.pop('fov')
        for i, v in enumerate(fit['k']):
            setattr(cd, 'fisheye_polynomial_k%d' % i, v)
        cd.lens = f                                         # the focal length at the centre: depth of field, and whoever reads `lens`, stay right
    cd['camlike'] = p['kind']
    cd['camlike_lens'] = json.dumps(dict(k=fit['k'], width_mm=sw, height_mm=sh))
    rec['lens'] = dict(lens_mm=round(p['lens_mm'], 3), bend=p['bend'], correct=p['correct'], type=cd.type, **{k: v for k, v in fit.items() if k != 'k'})


def _focus(camera, p, rec, focus_m):
    cd = camera.data
    n = p['fnumber'] * 36.0 / p['sensor_mm']                # the stop that gives a 36 mm frame the small sensor's depth of field
    f = cd.lens * 36.0 / cd.sensor_width
    hyper = (f * f / (n * 0.030) + f) / 1000.0
    pulled = 0
    bag = _fcurves(cd)
    for fc in [fc for fc in (bag or []) if fc.data_path in ('dof.focus_distance', 'dof.aperture_fstop')]:
        bag.remove(fc)                                      # such a camera does not pull focus
        pulled += 1
    cd.dof.use_dof = True
    cd.dof.focus_object = None
    cd.dof.aperture_fstop = n
    cd.dof.focus_distance = float(focus_m) if focus_m else hyper
    s = cd.dof.focus_distance
    rec['focus'] = dict(fstop=round(n, 2), focus_m=round(s, 3), hyperfocal_m=round(hyper, 3), sharp_from_m=round(hyper * s / (hyper + s), 3),
                        sharp_to_m=None if s >= hyper * 0.999 else round(hyper * s / (hyper - s), 2), pulls_removed=pulled)


def _shutter(scene, p, rec, light, shutter, roll, nd, camera=None):
    """The shutter of the shot. Three cases, named in the record as `by`: `light`, the camera's own rule (the time
    this kind takes in this light); `given`, a number (the shot's contract names one: it is the whole window and
    is kept to the digit); `kept`, shutter='keep' (what the file has stays, motion blur on or off)."""
    r, c = scene.render, scene.cycles
    fps = r.fps / r.fps_base
    read = (p['readout_ms'] if roll is True else float(roll or 0)) / 1000.0 * fps        # the read-out of a frame, in frame intervals
    rule = shutter_rule(p, guess_light(scene) if light is None else light, fps, nd)
    sh = dict(ev=rule['ev'], fnumber=p['fnumber'], light=rule['light'], light_by='given' if light is not None else 'guess', nd=rule['nd'])
    if shutter == 'keep':
        sh['by'], window = 'kept', float(r.motion_blur_shutter) if r.use_motion_blur else 0.0
    elif isinstance(shutter, (int, float)) and not isinstance(shutter, bool):
        sh['by'], window = 'given', float(shutter)
    else:
        sh['by'], window = 'light', rule['shutter'] + read    # each line is open for the rule's time; the read-out comes on top
        sh['limit'] = rule['limit']
    # Cycles: the shutter value is the whole window; with a rolling shutter each line is open for `duration` of it
    line = max(window - read, 0.02 * window) if read else window     # a given window shorter than the read-out leaves a sliver for each line
    rolling = bool(read) and window > 0 and hasattr(c, 'rolling_shutter_type')
    if sh['by'] != 'kept':
        r.use_motion_blur = window > 0
        if window > 0:
            r.motion_blur_shutter = window
            (r if hasattr(r, 'motion_blur_position') else c).motion_blur_position = 'CENTER'
            # Cycles reads a moving camera at 2 ** motion_steps + 1 moments of the window and joins them by straight
            # pieces. At its default (1: open, centre, close) what a mount does between those three is not in the
            # picture: no blur from a swing that comes back, a hit rendered as a slow ramp, a read-out that leans
            # by the frame's ends only. Never lowered: the author, or a channel of data, may have asked for more.
            if camera is not None and hasattr(camera, 'cycles'):
                if camera.cycles.motion_steps < STEPS:
                    camera.cycles.motion_steps = STEPS
                sh['motion_steps'] = int(camera.cycles.motion_steps)
    if hasattr(c, 'rolling_shutter_type'):
        c.rolling_shutter_type = 'TOP' if rolling else 'NONE'
        if rolling:
            c.rolling_shutter_duration = min(1.0, line / window)
    time_s = (line if rolling else window) / fps
    # what the time does not give is gain; without a stated light a fixed shutter says nothing about it
    gain = max(1.0, rule['need_s'] / time_s) if time_s > 0 and (sh['by'] == 'light' or light is not None) else 1.0
    sh.update(shutter=round(window, 5), time_s=round(time_s, 6), gain=round(gain, 3), iso=int(round(100 * gain, -1)))
    rec['shutter'] = sh
    rec['roll'] = (dict(on=True, requested_ms=read / fps * 1000, readout_ms=round((window - line) / fps * 1000, 2), line=round(line / window, 4)) if rolling
                   else dict(on=False, why='no motion blur: Cycles needs it for a rolling shutter') if read else None)


def _radial(fl, nt, scene, x, y):
    """Distance from the centre squared, 1 at the corner, as a value socket (the same circle filmlook's vignette uses)."""
    import bpy
    r = scene.render
    aspect = r.resolution_y / r.resolution_x
    k = 1.0 / math.sqrt(1.0 + aspect * aspect)
    t = fl._new(nt, 'Texture', NODE + 'circle', x, y)
    tex = bpy.data.textures.get(fl.PREFIX + 'circle') or bpy.data.textures.new(fl.PREFIX + 'circle', 'BLEND')
    tex.progression = 'SPHERICAL'
    t.texture = tex
    fl._set(t, (k, k * aspect, 1.0), 'Scale')
    dist = fl._math(nt, NODE + 'r', 'SUBTRACT', 1.0, t.outputs['Value'], x=x + 180, y=y)
    return fl._math(nt, NODE + 'r2', 'POWER', dist, 2.0, x=x + 360, y=y)


def _wide(fl, nt, name, src, px, x, y):
    """A wide Gaussian blur whose cost does not grow with its size."""
    out = fl._blur(nt, name, src, max(px, 1.0), x, y)
    fl._prop(out.node, 'FAST_GAUSS', 'filter_type')
    return out


def _layer(scene, p, gain):
    """The compositor layer of the camera. Returns what it built. Order: glare (linear) -> filmlook's glass,
    softness and vignette -> the sensor's noise on filmlook's grain generator -> the exposure node -> contrast ->
    roll-off to white -> sharpening -> saturation."""
    fl = _filmlook()
    r = scene.render
    scale = r.resolution_x * r.resolution_percentage / 100.0 / 3840.0
    noisy = bool(p['noise'] or p['floor'])
    soft = p['soft'] * scale
    fl.lens(scene, grain=0.05 if noisy else 0.0, grain_size=p['grain_px'], chroma=p['chroma'], halation=0.0, softness=soft if soft >= 1.25 else 0.0,
            chromatic=p['fringe'] / 550.0, distortion=0.0, vignette=p['vignette'])
    nt, out, _ = fl._tree(scene)
    entry, end = nt.nodes[fl.PREFIX + 'lens_in'], nt.nodes[fl.PREFIX + 'lens_out']
    made = dict(glare=False, corner=False, noise=False, lift=False, shoulder=False, sharpen=False)
    x0, y0 = entry.location[0], -1700.0

    # glare, in front of everything filmlook made
    if p['veil'] or p['bloom']:
        targets = [link.to_socket for link in entry.outputs[0].links]
        cur = entry.outputs[0]
        if p['bloom']:
            near = _wide(fl, nt, NODE + 'bloom_blur', cur, 14.0 * scale, x0, y0)
            cur = fl._mix(nt, NODE + 'bloom', 'MIX', cur, near, fac=p['bloom'], x=x0 + 180, y=y0)
        if p['veil']:
            far = _wide(fl, nt, NODE + 'veil_blur', entry.outputs[0], 300.0 * scale, x0, y0 - 200)
            cur = fl._mix(nt, NODE + 'veil', 'MIX', cur, far, fac=p['veil'], x=x0 + 360, y=y0)
        for t in targets:
            nt.links.new(cur, t)
        made['glare'] = True

    grain = nt.nodes.get(fl.PREFIX + 'lens_grain') if noisy else None
    cur = grain.inputs[1].links[0].from_socket if grain is not None else end.inputs[0].links[0].from_socket      # the picture the lens formed
    x = end.location[0]

    # softer corners
    if p['corner']:
        r2 = _radial(fl, nt, scene, x, y0 - 420)
        blurred = fl._blur(nt, NODE + 'corner_blur', cur, max(math.hypot(p['soft'], p['corner']) * scale, 1.0), x, y0 - 220)
        mix = fl._new(nt, 'MixRGB', NODE + 'corner', x + 540, y0)
        mix.blend_type = 'MIX'
        nt.links.new(r2, mix.inputs[0])
        nt.links.new(cur, mix.inputs[1])
        nt.links.new(blurred, mix.inputs[2])
        cur = mix.outputs[0]
        made['corner'] = True
        x += 720

    # the sensor's noise: filmlook's generator, another law (filmlook multiplies the picture, so its black has none)
    if grain is not None:
        field = nt.nodes[fl.PREFIX + 'lens_noise_gain'].inputs[1].links[0].from_socket
        px = p['grain_px'] * scale
        std = 0.2887 * math.sqrt(1 - 2 * p['chroma'] + 2 * p['chroma'] ** 2) * fl._blur_ratio(px)
        lum = fl._new(nt, 'RGBToBW', NODE + 'noise_lum', x, y0)
        nt.links.new(cur, lum.inputs[0])
        var = fl._math(nt, NODE + 'noise_var', 'MULTIPLY_ADD', lum.outputs[0], p['noise'] ** 2 * 0.18 * gain, (p['floor'] * gain) ** 2, x=x + 180, y=y0)
        var = fl._math(nt, NODE + 'noise_pos', 'MAXIMUM', var, 0.0, x=x + 340, y=y0)
        sig = fl._math(nt, NODE + 'noise_sigma', 'SQRT', var, x=x + 500, y=y0)
        sig = fl._math(nt, NODE + 'noise_unit', 'MULTIPLY', sig, 1.0 / std, x=x + 660, y=y0)
        zero = fl._mix(nt, NODE + 'noise_zero', 'SUBTRACT', field, 0.5, x=x + 180, y=y0 - 200)
        amp = fl._mix(nt, NODE + 'noise_amp', 'MULTIPLY', zero, sig, x=x + 820, y=y0 - 200)
        cur = fl._mix(nt, NODE + 'noise', 'ADD', cur, amp, x=x + 1000, y=y0)
        for name in ('lens_grain', 'lens_noise_one', 'lens_noise_gain'):
            nt.nodes.remove(nt.nodes[fl.PREFIX + name])
        made['noise'] = True
        x += 1180

    g = fl._new(nt, 'Exposure', GAIN, x, y0)                # the exposure of each frame: 0 until expose() keys it
    fl._set(g, 0.0, 'Exposure')
    nt.links.new(cur, g.inputs[0])
    cur = g.outputs[0]
    x += 180
    if p['contrast'] != 1:                                  # around mid-grey: 0.18 (x / 0.18)^c
        c = fl._new(nt, 'Gamma', NODE + 'contrast', x, y0)
        fl._set(c, float(p['contrast']), 'Gamma')
        nt.links.new(cur, c.inputs[0])
        cur = fl._mix(nt, NODE + 'contrast_pivot', 'MULTIPLY', c.outputs[0], 0.18 ** (1.0 - p['contrast']), x=x + 180, y=y0)
        x += 360
    if p.get('lift'):                                       # the shadows raised: 2 ^ (lift (1 - Y / 0.18)^2) below mid-grey
        bw = fl._new(nt, 'RGBToBW', NODE + 'lift_lum', x, y0 + 220)
        nt.links.new(cur, bw.inputs[0])
        t = fl._math(nt, NODE + 'lift_under', 'MULTIPLY_ADD', bw.outputs[0], -1.0 / 0.18, 1.0, x=x + 160, y=y0 + 220)
        t.node.use_clamp = True
        t = fl._math(nt, NODE + 'lift_stops', 'MULTIPLY', fl._math(nt, NODE + 'lift_sq', 'MULTIPLY', t, t, x=x + 320, y=y0 + 220), float(p['lift']), x=x + 480, y=y0 + 220)
        cur = fl._mix(nt, NODE + 'lift', 'MULTIPLY', cur, fl._math(nt, NODE + 'lift_gain', 'POWER', 2.0, t, x=x + 640, y=y0 + 220), x=x + 800, y=y0)
        made['lift'] = True
        x += 980
    k = float(p['shoulder'])
    use = bool(k) and scene.view_settings.view_transform == 'Standard'       # another view transform has a shoulder of its own
    if use:                                                 # towards white the picture loses its colour: a channel that clips alone would turn the sky cyan
        bw = fl._new(nt, 'RGBToBW', NODE + 'clip_lum', x, y0 + 220)
        nt.links.new(cur, bw.inputs[0])
        t = fl._math(nt, NODE + 'clip_near', 'MULTIPLY_ADD', bw.outputs[0], 1.0 / (1.6 - k), -k / (1.6 - k), x=x + 160, y=y0 + 220)
        t.node.use_clamp = True
        s = fl._math(nt, NODE + 'clip_ease', 'MULTIPLY', fl._math(nt, NODE + 'clip_sq', 'MULTIPLY', t, t, x=x + 320, y=y0 + 300),
                     fl._math(nt, NODE + 'clip_32', 'MULTIPLY_ADD', t, -2.0, 3.0, x=x + 320, y=y0 + 140), x=x + 480, y=y0 + 220)      # t t (3 - 2 t)
        grey = fl._new(nt, 'MixRGB', NODE + 'clip_grey', x + 800, y0)
        grey.blend_type = 'MIX'
        nt.links.new(fl._math(nt, NODE + 'clip_share', 'MULTIPLY', s, 0.6, x=x + 640, y=y0 + 220), grey.inputs[0])
        nt.links.new(cur, grey.inputs[1])
        nt.links.new(bw.outputs[0], grey.inputs[2])
        cur = grey.outputs[0]
        x += 980
    sep = fl._new(nt, 'SeparateColor', NODE + 'split', x, y0)
    join = fl._new(nt, 'CombineColor', NODE + 'join', x + 820, y0)
    nt.links.new(cur, sep.inputs[0])
    for i, ch in enumerate('rgb'):
        v = sep.outputs[i]
        if use:                                             # min(x, k + (1 - k) tanh((x - k) / (1 - k))): unchanged below k, never above 1
            t = fl._math(nt, NODE + 'clip_%s_t' % ch, 'MULTIPLY_ADD', v, 1.0 / (1.0 - k), -k / (1.0 - k), x=x + 180, y=y0 - 160 * i)
            t = fl._math(nt, NODE + 'clip_%s_h' % ch, 'TANH', t, x=x + 340, y=y0 - 160 * i)
            t = fl._math(nt, NODE + 'clip_%s_y' % ch, 'MULTIPLY_ADD', t, 1.0 - k, k, x=x + 500, y=y0 - 160 * i)
            v = fl._math(nt, NODE + 'clip_%s' % ch, 'MINIMUM', v, t, x=x + 660, y=y0 - 160 * i)
        v = fl._math(nt, NODE + 'floor_%s' % ch, 'MAXIMUM', v, 0.0, x=x + 740, y=y0 - 160 * i)     # noise under black is cut off
        nt.links.new(v, join.inputs[i])
    nt.links.new(sep.outputs[3], join.inputs[3])
    cur = join.outputs[0]
    made['shoulder'] = use
    x += 1000
    if p['sharpen']:                                        # on the encoded picture, where a camera sharpens
        a = fl._new(nt, 'Gamma', NODE + 'sharp_in', x, y0)
        fl._set(a, 1 / 2.2, 'Gamma')
        nt.links.new(cur, a.inputs[0])
        f = fl._new(nt, 'Filter', NODE + 'sharp', x + 180, y0)
        fl._prop(f, 'SHARPEN', 'filter_type')
        if not fl._set(f, min(1.0, 0.35 * p['sharpen']), 'Fac', 'Factor'):
            f.inputs[0].default_value = min(1.0, 0.35 * p['sharpen'])
        nt.links.new(a.outputs[0], f.inputs['Image'])
        b = fl._new(nt, 'Gamma', NODE + 'sharp_out', x + 360, y0)
        fl._set(b, 2.2, 'Gamma')
        nt.links.new(f.outputs[0], b.inputs[0])
        pos = fl._new(nt, 'SeparateColor', NODE + 'sharp_split', x + 540, y0)      # a halo may dip under black
        back = fl._new(nt, 'CombineColor', NODE + 'sharp_join', x + 900, y0)
        nt.links.new(b.outputs[0], pos.inputs[0])
        for i, ch in enumerate('rgb'):
            nt.links.new(fl._math(nt, NODE + 'sharp_%s' % ch, 'MAXIMUM', pos.outputs[i], 0.0, x=x + 720, y=y0 - 160 * i), back.inputs[i])
        nt.links.new(pos.outputs[3], back.inputs[3])
        cur = back.outputs[0]
        made['sharpen'] = True
        x += 1080
    if p['saturation'] != 1:
        n = fl._new(nt, 'HueSat', NODE + 'sat', x, y0)
        fl._set(n, float(p['saturation']), 'Saturation')
        nt.links.new(cur, n.inputs['Image'])
        cur = n.outputs[0]
        x += 200
    end.location = (x, end.location[1])
    out.location = (x + 80, out.location[1])
    nt.links.new(cur, end.inputs[0])
    made['nodes'] = sum(1 for n in nt.nodes if n.name.startswith(fl.PREFIX + 'lens'))
    return made


def apply(scene, camera=None, kind='action', lens_mm=None, fov_deg=None, correct=None, bend=None, light=None, nd=0.0, shutter=None,
          roll=False, focus_m=None, exposure=None, process=None, view='Standard', layer=True, protect=(), **more):
    """Make CAMERA (default: the scene's) a camera of this KIND for the shot that is set up. Call it in
    shot_<id>.py after the camera is placed and the light is set; calling it again replaces what it made.

    lens_mm     focal length at the centre for a 36 mm frame (default: the kind's); or
    fov_deg     how many degrees the picture is wide (this sets lens_mm)
    correct     how much of the bend is taken out, 0..1 (1 = straight lines, an ordinary perspective camera)
    bend        the lens's own projection: equidistant (most small lenses), equisolid, stereographic
    light       the light of the shot, for the exposure time: a word of LIGHT (sun, day, cloud, overcast, shade,
                dull, dusk, interior, room, street, night) or an exposure value; None = a guess from the lamps
    nd          stops of a neutral filter (a longer time, more motion blur, in daylight)
    shutter     None: the camera's own rule sets the exposure time from the light. A number: the share of the
                frame interval the shutter is open, for a shot whose contract names one (the lock sets that value
                anyway). 'keep': what the file has stays. With a number or 'keep' the gain, and so the noise, is
                that of the base sensitivity unless `light` is given too.
    roll        rolling shutter: True (the kind's read-out time) or milliseconds for the whole frame
    focus_m     focus distance (default: the hyperfocal distance)
    exposure    values of the response that differ from the kind's (see KINDS)
    process     values of the processing that differ; False = neutral processing with an exposure node
    view        the view transform this camera writes its picture with ('Standard': a small camera's own picture is
                a plain video picture; None leaves the scene's, and then the roll-off to white is left to it)
    layer       False: no compositor nodes (a run whose look comes after the farm leaves them out anyway)
    protect     groups a decision before this call fixed, which this call then leaves alone: camera, shutter,
                aperture, focus
    Other values of the kind by name (sensor_mm, fnumber, shutter_s, readout_ms).
    Returns the record (also kept in the file as the scene property c2v_camlike): what was set, and `say`."""
    camera = camera or scene.camera
    if camera is None or camera.type != 'CAMERA':
        raise ValueError('camlike.apply: no camera')
    bad = sorted(set(protect) - set(GROUPS))
    if bad:
        raise ValueError('camlike.apply: protect names groups (%s), not %s' % (', '.join(GROUPS), ', '.join(bad)))
    p = preset(kind, lens_mm=lens_mm, correct=correct, bend=bend, exposure=exposure, process=process, **more)
    if fov_deg:
        p['lens_mm'] = lens_for(float(fov_deg), p['bend'], p['correct'])
    r = scene.render
    old = _record(scene) or {}
    rec = dict(kind=kind, camera=camera.name, fps=r.fps / r.fps_base, skipped=[])
    for name, groups, piece in (('lens', ('camera',), lambda: _lens(scene, camera, p, rec)),
                                ('focus', ('aperture', 'focus'), lambda: _focus(camera, p, rec, focus_m)),
                                ('shutter', ('shutter',), lambda: _shutter(scene, p, rec, light, shutter, roll, nd, camera))):
        held = [g for g in groups if g in protect]
        if held:                                            # an earlier decision: what the file has stays, and the record keeps saying it
            rec['skipped'].append('%s: %s is protected' % (name, ' and '.join(held)))
            for k in ((name, 'roll') if name == 'shutter' else (name,)):
                if old.get(k) is not None:
                    rec[k] = old[k]
        else:
            piece()
    if view:
        vs = scene.view_settings
        vs.view_transform = view
        try:
            vs.look = 'None'
        except TypeError:
            pass
    rec['view'] = scene.view_settings.view_transform
    rec['exposure'] = dict(p['exposure'], stops=list(p['exposure']['stops']),
                           meter=list(p['exposure']['meter']) if isinstance(p['exposure']['meter'], (list, tuple)) else p['exposure']['meter'])
    rec['process'] = p['process']
    gain = float((rec.get('shutter') or {}).get('gain', 1.0))
    _unkey(scene)
    rec['layer'] = _layer(scene, p['process'], gain) if layer else None
    if not layer and scene.use_nodes and scene.node_tree:    # no layer asked: none stays from a call before
        fl = _filmlook()
        fl._clear(*fl._tree(scene)[:2], 'lens')
    scene[PROP] = json.dumps(rec, sort_keys=True)
    lens, sh = rec.get('lens'), rec.get('shutter')
    rec['say'] = 'camera %s as %s: %s' % (camera.name, kind, '; '.join(x for x in (
        lens and '%s lens, %g mm at the centre, %.0f degrees across and %.0f corner to corner%s' % (
            'bent' if lens['type'] == 'PANO' else 'straight', lens['lens_mm'], lens['hfov_deg'], lens['dfov_deg'],
            ' (fit within %.3f degrees)' % lens['fit_error_deg'] if lens['type'] == 'PANO' else ''),
        rec.get('focus') and 'focus fixed at %.2f m, f/%.1f, sharp from %.2f m' % (rec['focus']['focus_m'], rec['focus']['fstop'], rec['focus']['sharp_from_m']),
        sh and ('shutter %.3f of the frame interval%s (%s; light %s, %s), gain %.1f%s' % (
            sh['shutter'], ', 1/%.0f s' % (1 / sh['time_s']) if sh.get('time_s') else '',
            {'light': "the camera's rule", 'given': 'as given', 'kept': 'as the file had it'}[sh['by']], sh.get('light') or 'EV %g' % sh['ev'], sh['light_by'],
            sh.get('gain', 1.0), ', rolling shutter %g ms' % rec['roll']['readout_ms'] if (rec.get('roll') or {}).get('on') else '')),
        'layer of %d nodes' % rec['layer']['nodes'] if rec['layer'] else 'no layer',
        'exposure not keyed yet: camlike.expose(scene) keys it, or the look after the farm meters the frames') if x)) + (
            '. Left alone: ' + '; '.join(rec['skipped']) if rec['skipped'] else '')
    return rec


def _unkey(scene):
    """Take the exposure keys off (the curve is found by the node's name, so it would move a new layer too)."""
    nt = scene.node_tree if scene.use_nodes else None
    bag = _fcurves(nt) if nt else None
    for fc in [fc for fc in (bag or []) if fc.data_path == 'nodes["%s"].inputs[1].default_value' % GAIN]:
        bag.remove(fc)


def _gain_node(scene):
    nt = scene.node_tree if scene.use_nodes else None
    return (nt, nt.nodes.get(GAIN)) if nt else (None, None)


def camera_ev(scene):
    """Exposure of the displayed frame in stops, including this kit's camera layer when in use."""
    _, gain = _gain_node(scene)
    active = gain and not gain.mute and scene.render.use_compositing
    return scene.view_settings.exposure + (gain.inputs[1].default_value if active else 0)


def keyed(scene):
    """The exposure keys of the camera's layer: [(frame, stops)], empty when it is not keyed."""
    nt, node = _gain_node(scene)
    if node is None:
        return []
    path = 'nodes["%s"].inputs[1].default_value' % node.name
    for fc in (_fcurves(nt) or []):
        if fc.data_path == path:
            return [(kp.co[0], kp.co[1]) for kp in fc.keyframe_points]
    return []


def _key(scene, frames, values):
    """Plain keys on the exposure node, one per frame, straight lines between them."""
    nt, node = _gain_node(scene)
    sock = node.inputs[1]
    path = 'nodes["%s"].inputs[1].default_value' % node.name
    bag = _fcurves(nt)
    for fc in [fc for fc in (bag or []) if fc.data_path == path]:
        bag.remove(fc)
    sock.default_value = float(values[0])
    sock.keyframe_insert('default_value', frame=frames[0])
    fc = next(fc for fc in _fcurves(nt) if fc.data_path == path)
    if len(frames) > 1:
        fc.keyframe_points.add(len(frames) - 1)
        co = np.empty(2 * len(frames), np.float32)
        co[0::2], co[1::2] = frames, values
        fc.keyframe_points.foreach_set('co', co)
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
    fc.update()


def _small_render(scene, frame, tmp):
    """A small scene-linear render of one frame, without the compositor and without motion blur: what the sensor is shown."""
    import bpy
    scene.frame_set(frame)
    scene.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp, check_existing=False)
    w, h = img.size
    buf = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    try:
        os.unlink(tmp)
    except OSError:
        pass
    return buf.reshape(h, w, 4)[::-1, :, :3]


def _read_picture(path):
    """A picture file as display values 0..1, top row first (the reel's frames)."""
    import bpy
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = 'Non-Color'              # the stored values, not Blender's conversion of them
    w, h = img.size
    buf = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape(h, w, 4)[::-1, :, :3]


def reel_luminance(folder):
    """The luminance of the frames of a reel (the lock's low-resolution film of a long shot: FOLDER/reel.json and
    FOLDER/reel/fNNNN.jpg), as small metering pictures: {frame: picture}. The reel is a display picture; it is read
    back through the plain video curve, which is right for a camera of this file (view Standard) and only roughly
    right under another view transform."""
    info = json.loads(open(os.path.join(str(folder), 'reel.json')).read())
    out = {}
    for f in info['frames']:
        d = _read_picture(os.path.join(str(folder), 'reel', 'f%04d.jpg' % int(f)))
        lin = np.where(d <= 0.04045, d / 12.92, ((d + 0.055) / 1.055) ** 2.4)
        out[int(f)] = small(lin)
    return out


def expose(scene, every=None, most=None, width=96, samples=8, reel=None, handle=0, start=None, wanted=None, refine=0.25, fill_s=0.0,
           budget_s=BUDGET_S, preview_s=PREVIEW_S):
    """Before the farm: let the exposure follow the picture, and key it into the file.
    The shot is metered on small renders of every EVERY-th frame (default: four a second; at most MOST renders,
    default 8 in a preview build and 64 in the build that saves the file), or on the reel of the lock (REEL: the
    folder that holds reel.json), or on values you give (WANTED: {frame: stops the camera would rest at}). The
    camera's response (respond) runs over them and the exposure node of the layer gets one key per frame.
    Where two neighbouring renders differ by more than REFINE stops the frame between them is metered too, down to
    single frames and with at most as many renders again: a change of light is keyed where it happens (0: never).
    FILL_S: seconds spent after that on the frames still unmetered, evenly over the shot (the build that saves the
    file gives FILL_S of this module): when all are metered the keys are the camera's own history, frame by frame.
    All the renders together end within BUDGET_S seconds in the build that saves the file and PREVIEW_S in a
    preview: the two ends of the shot are metered and timed, then a grid of one reading in COARSEST_S seconds of
    film (or as fine as fits, when that does not), then finer grids down to EVERY while they fit, then the
    refinement and the filling in what is left. The record says what the grid became and what was not metered.
    handle: extra frames before the first and after the last frame that are metered too. start: the exposure the
    camera has when the shot begins (default: at rest on the first frame).
    Returns dict(frames, metered, stops_min, stops_max, seconds, wanted: [[frame, stops the meter asked for]], say).
    Needs apply() first, with its layer."""
    import bpy
    rec = _record(scene)
    nt, node = _gain_node(scene)
    if rec is None or node is None:
        raise ValueError('camlike.expose: this scene has no camera layer; call camlike.apply(scene, camera, kind) first')
    ex = rec['exposure']
    t0 = time.time()
    f0, f1 = scene.frame_start - int(handle), scene.frame_end + int(handle)
    r, c = scene.render, scene.cycles
    fps = r.fps / r.fps_base
    vexp = float(scene.view_settings.exposure)
    by, refined, filled, cost, cut = 'given', 0, 0, [], []
    if wanted is None and reel is not None:
        cur = dict(keyed(scene))
        at = lambda f: np.interp(f, sorted(cur), [cur[k] for k in sorted(cur)]) if cur else 0.0     # noqa: E731
        # the reel shows the picture with the exposure the file had: what the meter still wants comes on top of that
        wanted = {f: settle(y, ex['meter'], ex['target'], 1.0, ex['bias'], ex.get('burn'), ex.get('guard', 1.5)) + float(at(f)) for f, y in reel_luminance(reel).items()}
        by = 'reel'
    if wanted is None:
        by = 'renders'
        saving = '--save' in sys.argv or '--preview' not in sys.argv
        budget = float(budget_s if saving else preview_s)
        most = int(most or (64 if saving else 8))
        every = int(every or max(1, round(fps / 4.0)))
        asked = every = max(every, int(math.ceil((scene.frame_end - scene.frame_start + 1) / float(most))))
        # Handles may extend the sample grid but must not shift it off frame one.
        ends = {f0, f1, scene.frame_start, scene.frame_end}
        grid = lambda step: sorted(ends | set(range(scene.frame_start, f1 + 1, step)) | set(range(scene.frame_start, f0 - 1, -step)))    # noqa: E731
        img = r.image_settings
        keep = [(o, k, getattr(o, k)) for o, k in ((r, 'resolution_percentage'), (r, 'filepath'), (r, 'use_compositing'), (r, 'use_sequencer'),
                                                    (r, 'use_motion_blur'), (r, 'use_border'), (r, 'use_persistent_data'), (c, 'samples'), (c, 'use_denoising'),
                                                    (c, 'use_adaptive_sampling'), (c, 'time_limit'), (img, 'file_format'), (img, 'color_mode'),
                                                    (img, 'color_depth'))]
        frame, sub = scene.frame_current, scene.frame_subframe
        tmp = os.path.join(bpy.app.tempdir, 'camlike_meter_%d.exr' % os.getpid())
        try:
            try:
                import cuda_setup
                cuda_setup.enable_cuda(scene)
            except Exception:
                pass
            r.resolution_percentage = max(1, int(round(100.0 * width / r.resolution_x)))
            r.use_compositing = r.use_sequencer = r.use_motion_blur = r.use_border = False
            r.use_persistent_data = True                    # the scene stays on the device from one small render to the next
            c.samples, c.use_denoising, c.use_adaptive_sampling, c.time_limit = int(samples), False, False, 0
            img.file_format, img.color_mode, img.color_depth = 'OPEN_EXR', 'RGB', '32'
            wanted = {}

            def meter(f):
                t = time.time()
                wanted[f] = settle(small(_small_render(scene, f, tmp) * np.float32(2.0 ** vexp)), ex['meter'], ex['target'], 1.0, ex['bias'],
                                   ex.get('burn'), ex.get('guard', 1.5))
                cost.append(time.time() - t)

            # What one more reading costs: the first pays for the scene's loading, the later ones for a change of frame.
            each = lambda: sum(cost[1:]) / len(cost[1:]) if len(cost) > 1 else cost[0]                     # noqa: E731
            # One more reading is started only when the slowest one so far would still end inside the budget, with
            # the way back to the frame the scene was on: that is a change of frame too.
            room = lambda n=1, share=1.0: time.time() - t0 + each() + (n * each() if n > 1 else max(cost[1:] or cost)) <= budget * share    # noqa: E731

            def level(step, share=1.0):
                """Meter the grid of this step if all of it fits; False when it did not fit or the clock ended it."""
                need = [f for f in grid(step) if f not in wanted]
                if not room(len(need), share):
                    return False
                for f in need:
                    if not room():
                        return False
                    meter(f)
                return True

            for f in sorted(ends, key=lambda f: (f != scene.frame_start, -f)):      # the two ends whatever they cost: they time a reading
                meter(f)
            top = every
            while top * 2 <= COARSEST_S * fps:
                top *= 2
            if level(top):
                every = top
                while every > asked and level(every // 2, 1.0 - KEPT):              # finer while it fits and leaves time for the changes
                    every //= 2
                if every > asked:
                    cut.append('grid')
            else:
                # Not even one reading in COARSEST_S of film fits: as many as fit, evenly over the shot.
                fit = int(max(0.0, budget - (time.time() - t0) - each()) / max(each(), 1e-6))
                every = max(top + 1, int(math.ceil((f1 - f0) / float(fit + 1))))
                for f in [f for f in grid(every) if f not in wanted]:
                    if not room():
                        break
                    meter(f)
                cut.append('grid')
            frames = [f for f in grid(every) if f in wanted]
            # A reading is held until the next one, so on a coarse grid a change of light is keyed up to a grid step
            # late. Between two readings that differ, the camera saw the change on some frame: find it by halving.
            left = len(frames) if refine else 0
            while left > 0:
                at = sorted(wanted)
                gaps = [(a, b) for a, b in zip(at, at[1:]) if b - a > 1 and abs(wanted[b] - wanted[a]) > refine][:left]
                if not gaps:
                    break
                for a, b in gaps:
                    if not room():
                        left = 0
                        cut.append('refinement')
                        break
                    meter((a + b) // 2)
                left -= len(gaps)
            refined = len(wanted) - len(frames)
            # With time left, the other frames too, the middles of the grid first so that a budget that runs out
            # leaves the shot evenly metered: with every frame metered no reading is held at all.
            t1, n0 = time.time(), scene.frame_start
            for f in sorted((f for f in range(f0, f1 + 1) if f not in wanted), key=lambda f: (abs((f - n0) % every - every // 2), (f - n0) % every, f)):
                if time.time() - t1 > fill_s:
                    break
                if not room():
                    cut.append('filling')
                    break
                meter(f)
            filled = len(wanted) - len(frames) - refined
        finally:
            for o, k, v in keep:
                setattr(o, k, v)
            scene.frame_set(frame, subframe=sub)
    got = sorted((int(f), float(v)) for f, v in wanted.items())
    if not got:
        raise ValueError('camlike.expose: nothing was metered')
    frames = list(range(f0, f1 + 1))
    if by == 'renders':
        # A future render must not affect the picture before a lighting change.
        at, values = map(np.asarray, zip(*got))
        wish = values[np.searchsorted(at, frames, side='right') - 1]
    else:
        wish = np.interp(frames, [f for f, _ in got], [v for _, v in got])
    stops = follow(frames, wish, ex, fps, scene.frame_start, start)
    values = [stops[f] for f in frames]
    _key(scene, frames, values)
    out = dict(by=by, frames=[f0, f1], metered=len(got), every=int(every) if by == 'renders' else None,
               refined=refined if by == 'renders' else None, filled=filled if by == 'renders' else None, stops_min=round(min(values), 3),
               stops_max=round(max(values), 3), stops_first=round(values[0], 3), stops_last=round(values[-1], 3),
               largest_step=round(float(np.abs(np.diff(values)).max()) if len(values) > 1 else 0.0, 4), seconds=round(time.time() - t0, 1))
    more = ''
    if by == 'renders':
        # What the time allowed: the grid it became, how late a change of light can be keyed, what stayed unmetered.
        pairs = list(zip(got, got[1:]))
        out.update(asked=int(asked), widest=max([q[0] - p[0] for p, q in pairs] or [0]),
                   late=max([q[0] - p[0] - 1 for p, q in pairs if abs(q[1] - p[1]) > (refine or 0.25)] or [0]), unmetered=len(frames) - len(got),
                   budget_s=budget, first_s=round(cost[0], 3), each_s=round(each(), 3), cut=cut)
        more = ('. Metering: %.0f s of %.0f allowed (the first render %.1f s, then %.2f s each); one reading in %d frames (%.2f s of film; asked: %d)%s, %d more '
                'where the light changed, %d filled; %d frames not metered, at most %d frames between two readings, a change of light keyed at most %d frames late%s'
                % (out['seconds'], budget, cost[0], each(), every, every / fps, asked, ', coarser than one in %.0f s because that did not fit' % COARSEST_S
                   if every > COARSEST_S * fps and every > asked else '', refined, filled, out['unmetered'], out['widest'], out['late'],
                   '; the time ended the ' + ' and the '.join(cut) if cut else ''))
    # Which exposure the delivered film has: a camera pass after the farm (lookfarm) meters every rendered frame, which
    # the farm renders without this layer, and runs the response over those: it does not read these keys.
    out['film'] = 'a camera pass after the farm meters every rendered frame and replaces these keys; without that pass these keys are the film\'s exposure'
    rec['keyed'] = dict(out)
    rec.pop('say', None)
    scene[PROP] = json.dumps(rec, sort_keys=True)
    out['wanted'] = [[f, round(v, 3)] for f, v in got]     # what the meter asked for, frame by frame: for whoever looks into it
    out['say'] = ('exposure keyed on frames %d to %d from %d metered %s in %.0f s: between %+.2f and %+.2f stops against the scene as lit, at most '
                  '%.3f stops from one frame to the next' % (f0, f1, len(got), by, out['seconds'], out['stops_min'], out['stops_max'], out['largest_step'])) + more
    print('CAMLIKE expose: %s. Of the film: %s.' % (out['say'], out['film']), flush=True)
    return out


def to_view(scene, camera, point):
    """Where a world point lands in the picture of CAMERA: (x, y, z) as bpy_extras' world_to_camera_view gives them
    (x and y from 0 to 1, from the lower left; z the distance in front of the camera), also for a bent lens of
    this file, which that function does not know."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    cd = camera.data
    if cd.type != 'PANO' or not cd.get('camlike_lens'):
        return world_to_camera_view(scene, camera, Vector(point))
    lens = json.loads(cd['camlike_lens'])
    co = camera.matrix_world.normalized().inverted() @ Vector(point)
    across = math.hypot(co.x, co.y)
    theta = math.atan2(across, -co.z)
    r = float(poly_radius(theta, lens['k'], math.hypot(lens['width_mm'], lens['height_mm']) / 2.0))
    ux, uy = (co.x / across, co.y / across) if across > 1e-12 else (0.0, 0.0)
    # Cycles shifts a bent lens's picture by the lens shift in parts of the picture's own width and height
    return Vector((0.5 + r * ux / lens['width_mm'] - cd.shift_x, 0.5 + r * uy / lens['height_mm'] - cd.shift_y, -co.z))


def ray(scene, camera, x, y):
    """The other way round: the ray of a place of the picture (x and y from 0 to 1, from the lower left), as
    (origin, direction) in the world. For a bent lens of this file and for a straight one (Camera.view_frame gives
    the straight lens's frame also for a bent lens: a ray through it leaves the picture's place near the edges)."""
    from mathutils import Vector
    cd = camera.data
    mw = camera.matrix_world.normalized()
    if cd.type != 'PANO' or not cd.get('camlike_lens'):
        tr, br, bl, tl = [Vector(v) for v in cd.view_frame(scene=scene)]
        d = bl + (br - bl) * x + (tl - bl) * y
    else:
        lens = json.loads(cd['camlike_lens'])
        k = lens['k']
        mx, my = (x + cd.shift_x - 0.5) * lens['width_mm'], (y + cd.shift_y - 0.5) * lens['height_mm']
        r = math.hypot(mx, my)
        theta = -(k[0] + k[1] * r + k[2] * r ** 2 + k[3] * r ** 3 + k[4] * r ** 4)
        d = Vector((math.sin(theta) * mx / r, math.sin(theta) * my / r, -math.cos(theta))) if r > 1e-12 else Vector((0.0, 0.0, -1.0))
    return mw.translation.copy(), (mw.to_3x3() @ d).normalized()


# ---------------------------------------------------------------- a pane in front of the lens
def pane(scene, camera=None, distance=None, tilt_deg=0.0, dust=0.3, smear=0.25, film=0.03, arcs=(), wipe=0.85, seed=0, size=None, name='CAMPANE'):
    """A pane of glass in front of the lens with dirt on it: dust, smears and the arcs a wiping blade leaves. The dirt
    scatters the light that falls on it and the light behind it, so it lights up against the sun or a bright sky
    and vanishes against the dark; clean glass is not there at all (water on a pane is another kit's).

    distance    metres from the camera to the pane along the view (default: 6 cm, or just beyond the camera's near
                clipping distance where that is farther: a pane nearer than that is not rendered at all);
                tilt_deg leans it back (a sloping front window)
    dust        how much of the pane carries specks, 0..1; smear: strength of the greasy streaks; film: an even haze
    arcs        wiped arcs, each (pivot_x, pivot_y, radius_inner, radius_outer, angle_from_deg, angle_to_deg) in the
                pane's own measure: x across and y up from its centre, in parts of its width; angles counter-
                clockwise from the pane's right, from < to, within -180..180. Inside an arc WIPE of the dirt is
                gone, fine streaks follow the blade, and a ridge of dirt lies along its outer edge and its ends.
    size        (width, height) in metres; default: large enough for the camera's field of view
    The pane is a child of the camera, seen by the camera only (it throws no shadow and lights nothing).
    Calling it again replaces it. Returns dict(object, width_m, height_m, say)."""
    import bpy
    camera = camera or scene.camera
    if distance is None:
        distance = max(0.06, float(camera.data.clip_start) * 1.2)
    old = bpy.data.objects.get(name)
    if old is not None:
        if not old.get('c2v_before_lens') or old.parent != camera:
            raise ValueError('camlike.pane: object name already in use: ' + name)
        bpy.data.objects.remove(old, do_unlink=True)
    for blocks in (bpy.data.meshes, bpy.data.materials):   # what the pane before left behind
        b = blocks.get(name)
        if b is not None and b.users == 0:
            blocks.remove(b)
    rec = _record(scene) or {}
    half = math.radians(min((rec.get('lens') or {}).get('dfov_deg', 100.0), 150.0)) / 2.0
    r = scene.render
    if size is None:                                        # the corner of the picture, and a fifth more
        reach = distance * math.tan(min(half, math.radians(75.0))) * 1.2
        aspect = r.resolution_y / r.resolution_x
        size = (2 * reach / math.sqrt(1 + aspect * aspect), 2 * reach * aspect / math.sqrt(1 + aspect * aspect) / max(math.cos(math.radians(tilt_deg)), 0.3))
    w, h = float(size[0]), float(size[1])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    uv = mesh.uv_layers.new(name='UVMap')
    for i, co in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = co
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    ob.parent = camera
    ob.location = (0.0, 0.0, -float(distance))
    ob.rotation_euler = (math.radians(tilt_deg), 0.0, 0.0)
    for k in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter', 'visible_shadow'):
        setattr(ob, k, False)
    ob['c2v_before_lens'] = 1                               # part of the camera: the count of what a camera sees (idpass.py) leaves it out

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = lambda kind, **props: _shader_node(nt, kind, **props)        # noqa: E731
    L = nt.links.new
    tc = N('ShaderNodeTexCoord')
    sep = N('ShaderNodeSeparateXYZ')
    L(tc.outputs['UV'], sep.inputs[0])
    px = _smath(nt, 'SUBTRACT', sep.outputs[0], 0.5)                 # across, in parts of the width
    py = _smath(nt, 'MULTIPLY', _smath(nt, 'SUBTRACT', sep.outputs[1], 0.5), h / w)
    pos = N('ShaderNodeCombineXYZ')
    L(px, pos.inputs[0])
    L(py, pos.inputs[1])
    pos.inputs[2].default_value = float(seed) * 1.37

    # dust: one speck in a share of the cells of a fine pattern
    vor = N('ShaderNodeTexVoronoi', feature='F1')
    vor.inputs['Scale'].default_value = 60.0                        # that close to the lens a speck is out of focus: only marks of some size show
    L(pos.outputs[0], vor.inputs['Vector'])
    pick = _smath(nt, 'LESS_THAN', N('ShaderNodeSeparateColor', link=(vor.outputs['Color'], 0)).outputs[0], float(dust))
    speck = _smath(nt, 'MULTIPLY', pick, _ramp(nt, vor.outputs['Distance'], 0.32, 0.08))
    # smears: a noise drawn out along one direction
    mp = N('ShaderNodeMapping')
    mp.inputs['Rotation'].default_value = (0.0, 0.0, 0.5 + 0.9 * math.sin(seed * 2.1))
    mp.inputs['Scale'].default_value = (2.5, 26.0, 1.0)
    L(pos.outputs[0], mp.inputs['Vector'])
    noi = N('ShaderNodeTexNoise')
    noi.inputs['Scale'].default_value = 1.6
    noi.inputs['Detail'].default_value = 5.0
    L(mp.outputs[0], noi.inputs['Vector'])
    streak = _smath(nt, 'MULTIPLY', _ramp(nt, noi.outputs['Fac'], 0.52, 0.78), float(smear))
    dirt = _smath(nt, 'ADD', _smath(nt, 'ADD', _smath(nt, 'MULTIPLY', speck, 0.9), streak), float(film))

    for i, arc in enumerate(arcs):
        ax, ay, r0, r1, a0, a1 = [float(v) for v in arc]
        dx, dy = _smath(nt, 'SUBTRACT', px, ax), _smath(nt, 'SUBTRACT', py, ay)
        rad = _smath(nt, 'SQRT', _smath(nt, 'ADD', _smath(nt, 'MULTIPLY', dx, dx), _smath(nt, 'MULTIPLY', dy, dy)))
        ang = _smath(nt, 'DEGREES', _smath(nt, 'ARCTAN2', dy, dx))
        e, ea = 0.012, 2.0
        in_r = _smath(nt, 'MULTIPLY', _ramp(nt, rad, r0 - e, r0 + e), _ramp(nt, rad, r1 + e, r1 - e))
        in_a = _smath(nt, 'MULTIPLY', _ramp(nt, ang, a0 - ea, a0 + ea), _ramp(nt, ang, a1 + ea, a1 - ea))
        wiped = _smath(nt, 'MULTIPLY', in_r, in_a)
        ridge_r = _smath(nt, 'MULTIPLY', _ramp(nt, _smath(nt, 'ABSOLUTE', _smath(nt, 'SUBTRACT', rad, r1)), 0.012, 0.0), in_a)
        ridge_a = _smath(nt, 'MULTIPLY', _ramp(nt, _smath(nt, 'ABSOLUTE', _smath(nt, 'SUBTRACT', ang, a1)), 1.6, 0.0), in_r)
        ring = N('ShaderNodeTexNoise', noise_dimensions='1D')         # fine streaks along the blade's path: a noise of the radius only
        ring.inputs['Scale'].default_value = 260.0
        L(_smath(nt, 'ADD', rad, 3.1 * i + seed), ring.inputs['W'])
        blade = _smath(nt, 'MULTIPLY', _smath(nt, 'MULTIPLY', _ramp(nt, ring.outputs['Fac'], 0.5, 0.75), wiped), 0.18 * (float(smear) + float(film) + 0.2))
        dirt = _smath(nt, 'MULTIPLY', dirt, _smath(nt, 'SUBTRACT', 1.0, _smath(nt, 'MULTIPLY', wiped, float(wipe))))
        dirt = _smath(nt, 'ADD', dirt, _smath(nt, 'ADD', blade, _smath(nt, 'MULTIPLY', _smath(nt, 'MAXIMUM', ridge_r, ridge_a), 0.45)))
    amount = _smath(nt, 'MINIMUM', _smath(nt, 'MAXIMUM', dirt, 0.0), 0.9)

    clear = N('ShaderNodeBsdfTransparent')
    wide = N('ShaderNodeBsdfTranslucent')                            # dust: the light that falls on the far side comes through, spread wide
    wide.inputs['Color'].default_value = (0.85, 0.82, 0.76, 1.0)
    near = N('ShaderNodeBsdfRefraction')                             # grease: what lies behind is smeared, a glow round bright things
    near.inputs['IOR'].default_value = 1.05                          # (an index of exactly 1 has no microfacet refraction)
    near.inputs['Roughness'].default_value = 0.32
    both = N('ShaderNodeMixShader')
    both.inputs[0].default_value = 0.6
    L(wide.outputs[0], both.inputs[1])
    L(near.outputs[0], both.inputs[2])
    mix = N('ShaderNodeMixShader')
    L(amount, mix.inputs[0])
    L(clear.outputs[0], mix.inputs[1])
    L(both.outputs[0], mix.inputs[2])
    out = N('ShaderNodeOutputMaterial')
    L(mix.outputs[0], out.inputs['Surface'])
    mesh.materials.append(mat)
    scene.cycles.transparent_max_bounces = max(scene.cycles.transparent_max_bounces, 12)      # the pane takes one from every ray of the camera
    across = math.radians((rec.get('lens') or {}).get('hfov_deg', 2 * math.degrees(math.atan(camera.data.sensor_width / 2 / camera.data.lens)))) / 2.0
    seen = min(0.5, distance * math.tan(min(across, math.radians(80.0))) / w)       # how far from the pane's centre the picture's edge lies
    got = dict(object=ob.name, width_m=round(w, 3), height_m=round(h, 3), distance_m=float(distance), arcs=len(arcs), picture_x=round(seen, 3))
    got['say'] = ('pane %s, %.2f x %.2f m, %.2f m in front of %s: dust %.2f, smear %.2f, film %.2f, %d wiped arcs. The picture shows the pane from '
                  'x = %.2f to %.2f (parts of its width). It is out of focus that close: marks are soft; look at a frame against the light and one '
                  'against the dark.' % (ob.name, w, h, distance, camera.name, dust, smear, film, len(arcs), -seen, seen))
    return got


def _shader_node(nt, kind, link=None, **props):
    n = nt.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    if link is not None:
        nt.links.new(link[0], n.inputs[link[1]])
    return n


def _smath(nt, op, a, b=None):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _ramp(nt, value, at0, at1):
    """0 where VALUE is at AT0, 1 where it is at AT1, smooth between and held outside (AT0 may be the larger)."""
    n = nt.nodes.new('ShaderNodeMapRange')
    n.interpolation_type = 'SMOOTHSTEP'
    n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = min(at0, at1), max(at0, at1)
    n.inputs['To Min'].default_value, n.inputs['To Max'].default_value = (0.0, 1.0) if at0 <= at1 else (1.0, 0.0)
    nt.links.new(value, n.inputs['Value'])
    return n.outputs['Result']


# ---------------------------------------------------------------- the contract (called by kit/build.py and kit/shotcheck.py)
def _row(con, sid):
    return next((s for s in (con or {}).get('shots', []) if isinstance(s, dict) and str(s.get('id', '')).upper() == str(sid).upper()), {})


def _bound(con, camera):
    """The groups of this camera that a data channel of the contract drives (a scene led by data, kit/channels.py):
    this file leaves them as the data set them. The pose is never touched here."""
    out = []
    block = (con or {}).get('data')
    for ch in (block.get('channels') if isinstance(block, dict) else None) or []:
        if not isinstance(ch, dict) or str(ch.get('to') or '') not in (camera.name, 'cameras:' + camera.data.name):
            continue
        path = str(ch.get('path') or '')
        path = path[5:] if path.startswith('data.') else path
        for g in (('focus', 'aperture') if path.startswith('dof.') else ('camera',) if path in ('lens', 'sensor_width', 'sensor_height', 'type') else ()):
            if g not in out:
                out.append(g)
    return out


def preview_lens(scene, con, sid):
    """Set and DP proposals need the intended field of view before a shot module exists."""
    row, camera = _row(con, sid), scene.camera
    if camera is None or 'camera' in _bound(con, camera):
        return None
    p = preset(row['camera_kind'], lens_mm=row.get('lens_mm'))
    rec = dict(kind=p['kind'], by='preview')
    _lens(scene, camera, p, rec)
    return rec


def from_contract(scene, con, sid):
    """build.py, after the shot's own files: a shot whose contract names a camera (`camera_kind`) gets it, unless
    its files called apply() themselves. The contract's own lens and shutter of the shot are kept: `lens_mm` is
    the focal length at the centre, `shutter` the shutter; without a `shutter` the camera's own rule sets it, also
    where the scene's look switched a general motion blur on. In the build that saves the file the exposure is
    keyed too, if nobody keyed it. Returns what the build report keeps."""
    row = _row(con, sid)
    kind = row.get('camera_kind')
    if not kind:
        return None
    rec, by = _record(scene), 'shot files'
    if rec is None:
        by = 'contract'
        kw = dict(protect=_bound(con, scene.camera)) if scene.camera is not None else {}
        if row.get('lens_mm'):
            kw['lens_mm'] = float(row['lens_mm'])
        sh = row.get('shutter')
        if isinstance(sh, (int, float)) and not isinstance(sh, bool):
            kw['shutter'] = float(sh)
        rec = apply(scene, scene.camera, kind, **kw)
    elif isinstance(row.get('shutter'), (int, float)) and not isinstance(row['shutter'], bool) and rec.get('shutter'):
        # An authored camera was built without knowing the eventual window. Set it once with
        # the contract window, preserving the author's requested scan time and exposure keys.
        sh, roll = rec['shutter'], rec.get('roll') or {}
        light = (sh.get('light') or sh['ev']) if sh.get('light_by') == 'given' else None
        _shutter(scene, preset(rec['kind'], fnumber=sh.get('fnumber')), rec, light, float(row['shutter']),
                 roll.get('requested_ms', roll.get('readout_ms', 0)), sh['nd'])
        nt, node = _gain_node(scene)
        var = nt.nodes.get(NODE + 'noise_var') if node is not None else None
        if var is not None:
            gain = rec['shutter']['gain']
            var.inputs[1].default_value = rec['process']['noise'] ** 2 * .18 * gain
            var.inputs[2].default_value = (rec['process']['floor'] * gain) ** 2
        scene[PROP] = json.dumps(rec, sort_keys=True)
    out = dict(kind=rec.get('kind'), by=by, lens=rec.get('lens'), shutter=rec.get('shutter'), roll=rec.get('roll'), keyed=rec.get('keyed'),
               skipped=rec.get('skipped') or [])
    if '--save' in sys.argv and rec.get('layer') and not keyed(scene):
        try:
            out['keyed'] = {k: v for k, v in expose(scene, most=scene.frame_end - scene.frame_start + 1, handle=int(row.get('handle') or 0), fill_s=FILL_S, budget_s=BUDGET_S).items()
                            if k != 'say'}
        except Exception as e:                              # the shot goes on with a fixed exposure
            out['keyed'] = dict(error=repr(e)[:300])
    return out


def check(scene, camera, shot):
    """shotcheck.py, at the lock: what the saved file carries of the camera the contract names. `ok` is the rule
    camera_kind_ok: the file's record names that kind, and the camera has the lens, the fixed focus and the layer
    the record describes."""
    want = shot.get('camera_kind')
    rec = _record(scene)
    out = dict(want=want, kind=(rec or {}).get('kind'), ok=False)
    if rec is None or camera is None:
        out['why'] = 'the file carries no camera record'
        return out
    cd = camera.data
    lens, focus = rec.get('lens') or {}, rec.get('focus') or {}
    nt, node = _gain_node(scene)
    keys = keyed(scene)
    out.update(lens=lens, focus=focus, shutter=rec.get('shutter'), roll=rec.get('roll'), layer=bool(node is not None),
               exposure_keys=len(keys), exposure_stops=[round(min(v for _, v in keys), 3), round(max(v for _, v in keys), 3)] if keys else None)
    problems = []
    if rec.get('kind') != want:
        problems.append('the file is filmed as %s' % rec.get('kind'))
    if lens and cd.type != lens.get('type'):
        problems.append('the camera is %s, the record says %s' % (cd.type, lens.get('type')))
    if lens:
        width, height = _frame_mm(cd, scene.render)
        if abs(cd.lens * 36 / width - lens['lens_mm']) > .001:
            problems.append('the centre focal length changed')
        if lens.get('type') == 'PANO':
            fit = lens_fit(lens['lens_mm'] * width / 36, lens['bend'], lens['correct'], width, height)
            coeffs = [getattr(cd, 'fisheye_polynomial_k%d' % i) for i in range(5)]
            if (cd.panorama_type != 'FISHEYE_LENS_POLYNOMIAL'
                    or not np.allclose(coeffs, fit['k'], rtol=0.002, atol=1e-9)
                    or abs(cd.fisheye_fov - fit['fov']) > .001):
                problems.append('the projection changed')
    if focus and (not cd.dof.use_dof or abs(cd.dof.aperture_fstop - focus.get('fstop', 0)) > 0.05
                  or cd.dof.focus_object is not None or abs(cd.dof.focus_distance - focus['focus_m']) > .001):
        problems.append('the fixed focus is gone')
    if focus:
        # Test ordinary animated DOF controls between the three pose samples without evaluating the whole scene.
        held = {'dof.focus_distance': (focus['focus_m'], .001), 'dof.aperture_fstop': (focus['fstop'], .05),
                'dof.use_dof': (1, 0)}
        for curve in _fcurves(cd) or []:
            if curve.mute or curve.data_path not in held:
                continue
            expected, tolerance = held[curve.data_path]
            if any(not abs(curve.evaluate(f) - expected) <= tolerance for f in range(scene.frame_start, scene.frame_end + 1)):
                problems.append('animated ' + curve.data_path + ' changed the fixed focus')
    if rec.get('layer'):
        if (not scene.render.use_compositing or node is None or node.mute or not node.inputs[0].is_linked
                or not node.outputs[0].is_linked):
            problems.append('the exposure layer is missing or disabled')
        if not set(range(scene.frame_start, scene.frame_end + 1)).issubset(f for f, v in keys if math.isfinite(v)):
            problems.append('missing exposure keys')
        if node is not None:
            path = 'nodes["%s"].inputs[1].default_value' % node.name
            if any(fc.mute or any(k.interpolation != 'LINEAR' for k in fc.keyframe_points)
                   for fc in (_fcurves(nt) or []) if fc.data_path == path):
                problems.append('the exposure curve is muted or not linear')
    out['ok'] = not problems
    if problems:
        out['why'] = '; '.join(problems)
    return out
