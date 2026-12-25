#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Evidence for motion that comes from data: tests of the program that made the data, and the picture checked
against the data.

A film that says "everything moves because of a simulation" is asked three things:
  1. Is the program a simulation, or a filter over noise?   ringdown, sweep, step_response, converge, cause, repeat,
                                                            no_hidden_noise, ranges
  2. Does the picture move as the data says?                picture (the command `frames`)
  3. Can a viewer see it?                                   the telemetry film, kit/telemetry.py

    import sys; sys.path.insert(0, "/home/c2v/kit"); import proofs
    proofs.converge(make, rates=(240, 480, 960), seconds=8)        # each routine returns its table and keeps it
    proofs.cause(make, dict(push=None), dict(at=1.0, moves=['x'], still=['lamp']))
    proofs.report('out')                                           # out/PROOF.md, out/proof.json, out/proof/*.png

    python3 proofs.py run   out/simulate.py [--out out] [--data out/data]  everything the program declares (PROOF), and the report
    python3 proofs.py noise out/simulate.py                                where the program draws random numbers
    python3 proofs.py frames RUN_OR_FOLDER --shot S1 [--channel cam] [--box x0,y0,x1,y1 ...] [--out DIR] [--burst N]
    python3 proofs.py all   SPEC.json OUT                                  the proof run of a scene (proofrun.py writes SPEC.json)

The routines know nothing of the subject. They see a program through one small protocol (card proof.md):

    def make(rate=480.0, **changes):        in the program (out/simulate.py): one fresh simulation
        return state, step, read            step(state, dt, t) advances it; read(state) -> {channel: number or tuple}

`changes` are the things a test may alter, by the names the program gives them: a number replaces a parameter
(mass=2.0), None takes a thing away (bump=None), a function of the time in seconds replaces an input
(push=lambda t: ...). A program that does not step in Python may give `run(rate=480.0, seconds=10.0, **changes)
-> {channel: values}` instead. Either is turned into the same thing by runner(); every routine below takes the
function, the module, or the path of the program.

Needs numpy and the standard library. Pictures are read with ffmpeg, and the place the data predicts for a point
of the picture comes from Blender (kit/prooftrack.py); neither is needed by the tests of a program.

Seconds are the scene's clock wherever a shot is meant: second 0 is the start of frame 1 of the first shot, and
frame f of a shot with N frames of earlier shots before it is the moment (N + f - 1) / fps. A test of the program
alone counts from the start of its own run.
"""
import ast
import hashlib
import inspect
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import telemetry  # noqa: E402  (the drawing, the PNG files and the reader of the data folder)

load = telemetry.load
num = telemetry.num
RESULTS = []                                               # what the routines of this process found, in order: report() writes them
SAME, GAIN, LATE, ADDED = 0.9, (0.9, 1.1), 0.5, 0.1       # the same motion (correlation); the sizes and the lag (frames) that still count as the data's; what a file may add, as a share
FOLLOWS, PARTLY = 0.8, 0.5                                 # a correlation from which a picture "follows" the data, and "in part"
CAM_SHARE, CAM_FLOOR, CAM_PLACE = 0.02, 2e-5, 1e-4         # what may be left of the camera's fast motion: of the data's own; of the frame's width; in m
PROGRAM = 'simulate.py'                                    # the program's name where META.json does not give it
PINNED = ('data/channels.npz', 'data/events.jsonl', 'data/META.json')      # what a scene pins beside the program itself
MEANING = ('A difference that shrinks as the step rate goes up is the error of the integration: the program '
           'integrates something, and the finest run says how far the working rate is from it. A difference that '
           'does not shrink means the result hangs on the step itself (numbers drawn once per step, events that '
           'snap to steps, an integration at the edge of stability): the data is then one of many answers.')


def _keep(res, keep):
    if keep:
        RESULTS.append(res)
    return res


def reset():
    del RESULTS[:]


# ---------------------------------------------------------------- a program, as the routines see it
class Run(dict):
    """The channels of one run, {name: values (N,) or (N, k)}, with .rate, .n, .t and .events."""

    def __init__(self, channels, rate, events=()):
        super().__init__({k: np.asarray(v, np.float64) for k, v in channels.items()})
        self.rate = float(rate)
        self.events = list(events)

    @property
    def n(self):
        return max([len(v) for v in self.values()] or [0])

    @property
    def t(self):
        return np.arange(self.n) / self.rate


_LOADED = []


def load_program(path):
    """The program at a path as a module (its folder is put on the module path: it may import its neighbours)."""
    import importlib.util
    path = os.path.abspath(str(path))
    if os.path.dirname(path) not in sys.path:
        sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location('c2v_program_%d' % len(_LOADED), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _LOADED.append(mod)
    return mod


def runner(program, seconds=None):
    """What every routine here calls: go(rate=None, seconds=None, **changes) -> Run; without a rate it runs at
    go.rate, the rate the program itself works at (its RATE, else the default of its own `rate`; 480 where it
    names none). program: the function `make`
    (it returns state, step, read), a whole-run function (any function that has a parameter `seconds`), a module
    that has `run` or `make`, or the path of such a program. seconds: how long a run is when the caller does not
    say (else the module's PROOF["seconds"], its SECONDS, or 10)."""
    if getattr(program, '_c2v_runner', False):
        if seconds is None:
            return program
        fn, whole, default, clock = program._fn, program._whole, float(seconds), program.rate
    else:
        mod = load_program(program) if isinstance(program, (str, Path)) else program
        default = None
        if not callable(mod):
            # A program may import channels.run for its own loop.
            fn = getattr(mod, 'make', None) or getattr(mod, 'run', None)
            if fn is None:
                raise ValueError('the program has neither make(rate=..., **changes) nor run(rate=..., seconds=..., **changes)')
            declared = getattr(mod, 'PROOF', None)
            default = (declared.get('seconds') if isinstance(declared, dict) else None) or getattr(mod, 'SECONDS', None)
        else:
            fn = mod
        params = inspect.signature(fn).parameters
        whole = 'seconds' in params
        clock = getattr(mod, 'RATE', None)                 # the program's own clock: a test that names no rate runs at it
        if clock is None and 'rate' in params and params['rate'].default is not inspect.Parameter.empty:
            clock = params['rate'].default
        try:
            clock = float(clock)
        except (TypeError, ValueError, OverflowError):
            clock = None
        if clock is None or not np.isfinite(clock) or clock <= 0:
            clock = 480.0
        default = float(seconds if seconds is not None else default or 10.0)

    def go(rate=None, seconds=None, **changes):
        rate = go.rate if rate is None else rate
        secs = default if seconds is None else float(seconds)
        if whole:
            got = fn(rate=rate, seconds=secs, **changes)
            got, ev = (got[0], got[1]) if isinstance(got, tuple) else (got, ())
            return Run(got, rate, ev)
        state, step, read = fn(rate=rate, **changes)
        try:                                               # the data card's record(state, t), also where its t has a default, or a read(state)
            inspect.signature(read).bind(state, 0.0)
            timed = True
        except (TypeError, ValueError):
            timed = False
        dt, rows = 1.0 / rate, []
        for i in range(int(round(secs * rate))):           # row i is the state at the moment i / rate, before its step
            # it may return the same dictionary every time, and arrays of the state that the step changes in place: a copy of every value
            rows.append({k: np.array(v, dtype=np.float64) for k, v in (read(state, i * dt) if timed else read(state)).items()})
            new = step(state, dt, i * dt)
            if new is not None:                            # as kit/channels.py run has it: a step may return the new state
                state = new
        return Run({k: np.array([r[k] for r in rows], np.float64) for k in (rows[0] if rows else {})}, rate)
    go._c2v_runner, go._fn, go._whole, go.seconds, go.rate = True, fn, whole, default, float(clock)
    return go


_SPEC = re.compile(r'\s*([^\[\]]+?)\s*(?:\[(\d+)\])?\s*')


def _col(run, spec):
    """One curve of a run: 'x', or 'body[2]' for the third column of a channel of several (without a choice: the first)."""
    m = _SPEC.fullmatch(str(spec))
    if not m or m[1] not in run:
        raise KeyError('no channel %r (there are: %s)' % (spec, ', '.join(sorted(run))))
    a = np.asarray(run[m[1]], np.float64)
    if a.ndim == 1:
        return m[1], a
    k = int(m[2] or 0)
    return '%s[%d]' % (m[1], k), a[:, k]


def _cols(run, spec=None):
    """Every curve of a run, or of one channel of it: [(label, values)]."""
    out = []
    for name in ([spec] if spec else list(run)):
        m = _SPEC.fullmatch(str(name))
        if not m or m[1] not in run:
            raise KeyError('no channel %r (there are: %s)' % (name, ', '.join(sorted(run))))
        a = np.asarray(run[m[1]], np.float64)
        if a.ndim == 1:
            out.append((m[1], a))
        elif m[2] is not None:
            out.append(('%s[%s]' % (m[1], m[2]), a[:, int(m[2])]))
        else:
            out += [('%s[%d]' % (m[1], k), a[:, k]) for k in range(a.shape[1])]
    return out


def _thin(x, y, most=1500):
    """A curve for a plot: no more points than a plot can show."""
    k = max(1, len(y) // most)
    return np.asarray(x)[::k], np.asarray(y)[::k]


def _within(v, pair):
    return v is not None and pair is not None and pair[0] <= v <= pair[1]


# ---------------------------------------------------------------- signals
def _extremes(y, dt):
    """The turning points of a curve: [(seconds, value)], each placed between samples by a parabola."""
    s = np.sign(np.diff(y))
    i = np.where(s != 0, np.arange(len(s)), 0)
    np.maximum.accumulate(i, out=i)
    s = s[i]                                               # a flat stretch counts with the slope before it
    out = []
    for k in np.where(s[:-1] * s[1:] < 0)[0] + 1:
        p, q, r = y[k - 1], y[k], y[k + 1]
        den = p - 2 * q + r
        o = 0.0 if den == 0 else 0.5 * (p - r) / den
        out.append(((k + o) * dt, q - 0.25 * (p - r) * o))
    return out


def ringdown(x, rate, start=None, name=None, expect=None, keep=True):
    """Frequency and damping ratio of a decaying oscillation: x after the kick, `rate` samples a second
    (start: seconds to leave out at the beginning).

    Two readings that do not share their method: a fit (each sample from the two before it, an eighth of a period
    apart: the two roots of that rule are the decay and the frequency of one mode, exactly, whatever the phase and
    the rest level), and the logarithmic decrement (the ratio of each swing to the next, and the time between
    them). Returned: hz (the frequency the system would have without damping), hz_damped, zeta (the damping
    ratio), decay (1/s), r2 (the share of the signal the one mode explains), decrement {hz, zeta, swings, spread}.

    On a signal that is not one mode (two resonances, a spring that stiffens, noise) the fit still returns the
    strongest pair of roots, but it leaves a part unexplained and the decrement changes from swing to swing:
    `one_mode` is then False and `says` gives both numbers. A signal that creeps back without a swing has
    `oscillates` False and a zeta of 1 or more. expect: {"hz": (lo, hi), "zeta": (lo, hi)} sets `ok`.

    The fit is exact on what a program computes. It is not a tool for measured signals: with noise of 1 % of the
    first swing added, it read the damping ratio 7 to 10 % too high (0.0538 for 0.05) and called the signal
    "not one mode"."""
    x = np.asarray(x, np.float64).ravel()
    if start:
        x = x[int(round(start * rate)):]
    n, dt = len(x), 1.0 / rate
    res = dict(kind='ringdown', name=name or 'signal', title='Ring-down of %s' % (name or 'the signal'), samples=n, rate=float(rate),
               oscillates=False, one_mode=False, hz=None, zeta=None, expect=expect)
    if n < 16 or float(np.ptp(x)) == 0.0:
        res.update(ok=False, says='Nothing swings in this signal: it is %s.' % ('too short' if n < 16 else 'constant'))
        return _keep(res, keep)
    y = x - float(x[-max(1, n // 20):].mean())             # about the level it ends at
    spec = np.abs(np.fft.rfft(y * np.hanning(2 * n)[n:]))  # a window that falls from 1 to 0: a ring-down is loudest where it begins
    period = n / float(int(np.argmax(spec[1:])) + 1)       # samples of the strongest swing
    alive = int(np.where(np.abs(y) >= np.abs(y).max() / np.e)[0][-1]) + 1      # samples until it has fallen to 1/e for good
    # the step of the fit: an eighth of a swing, and no longer than a quarter of the time the signal lives (a heavily
    # damped swing, or a creep without one, is over before a step that long has passed twice)
    m = int(max(1, min(round(period / 8.0), round(alive / 4.0), (n - 4) // 3)))
    A = np.stack([x[m:n - m], x[:n - 2 * m], np.ones(n - 2 * m)], axis=1)
    a1, a2, _ = np.linalg.lstsq(A, x[2 * m:], rcond=None)[0]
    t = np.arange(n) * dt
    disc = a1 * a1 + 4 * a2
    if disc < 0:                                           # two roots r * exp(+-i * theta): a swing
        r = np.sqrt(-a2)
        sigma, wd = -np.log(r) / (m * dt), np.arccos(np.clip(a1 / (2 * r), -1, 1)) / (m * dt)
        wn = float(np.hypot(sigma, wd))
        e = np.exp(np.clip(-sigma * t, -700, 700))
        B = np.stack([e * np.cos(wd * t), e * np.sin(wd * t), np.ones(n)], axis=1)
        res.update(oscillates=True, hz=wn / (2 * np.pi), hz_damped=float(wd / (2 * np.pi)), zeta=float(sigma / wn), decay=float(sigma))
    else:
        z = np.array([(a1 + np.sqrt(disc)) / 2, (a1 - np.sqrt(disc)) / 2])
        if np.any(z <= 0):
            res.update(ok=False, says='No decaying swing was found in this signal (the fit has a root that is not a decay).')
            return _keep(res, keep)
        s1, s2 = -np.log(z) / (m * dt)
        B = np.stack([np.exp(np.clip(-s1 * t, -700, 700)), np.exp(np.clip(-s2 * t, -700, 700)), np.ones(n)], axis=1)
        if s1 > 0 and s2 > 0:
            wn = float(np.sqrt(s1 * s2))
            res.update(hz=wn / (2 * np.pi), hz_damped=0.0, zeta=float((s1 + s2) / (2 * wn)), decay=float(min(s1, s2)))
    coef = np.linalg.lstsq(B, x, rcond=None)[0]
    fit, rest = B @ coef, float(coef[2])
    ss = float(((x - rest) ** 2).sum())
    res['r2'] = float(1 - ((x - fit) ** 2).sum() / ss) if ss > 0 else 0.0
    res['rest'] = rest
    # the decrement: turning points that alternate, down to a fiftieth of the first
    turns = []
    for tt, v in _extremes(x - rest, dt):
        if turns and v * turns[-1][1] >= 0:
            continue
        if turns and abs(v) < 0.02 * abs(turns[0][1]):
            break
        turns.append((tt, v))
    dec = dict(swings=len(turns), hz=None, zeta=None, spread=None)
    if len(turns) >= 2:
        d = np.log(np.abs([v for _, v in turns[:-1]]) / np.abs([v for _, v in turns[1:]]))
        delta, half = float(np.median(d)), float(np.median(np.diff([tt for tt, _ in turns])))
        zl = delta / np.sqrt(np.pi ** 2 + delta ** 2)
        dec.update(zeta=float(zl), hz=float(0.5 / half / np.sqrt(max(1 - zl * zl, 1e-12))),
                   spread=float(np.std(d) / abs(np.mean(d))) if len(d) >= 3 and np.mean(d) != 0 else None)
    res['decrement'] = dec
    z = res['zeta']
    agree = dec['zeta'] is None or z is None or abs(dec['zeta'] - z) <= max(0.3 * abs(z), 0.01)
    res['one_mode'] = bool(res['oscillates'] and res['r2'] >= 0.98 and (dec['spread'] is None or dec['spread'] <= 0.25) and agree)
    if res['oscillates'] and res['one_mode']:
        res['says'] = ('One decaying oscillation: %s Hz, damping ratio %s by the fit (it explains %.1f %% of the signal); %s Hz and %s by the '
                       'decrement over %d swings.' % (num(res['hz']), num(z), 100 * res['r2'], num(dec['hz']), num(dec['zeta']), dec['swings']))
    elif res['oscillates']:
        res['says'] = ('Not one decaying oscillation: the strongest mode is %s Hz with damping ratio %s, but it leaves %.1f %% of the signal '
                       'unexplained, and the decrement gives %s Hz and %s%s. The numbers describe the strongest mode at best.'
                       % (num(res['hz']), num(z), 100 * (1 - res['r2']), num(dec['hz']), num(dec['zeta']),
                          '' if dec['spread'] is None else ', changing by %.0f %% from swing to swing' % (100 * dec['spread'])))
    elif z is not None:
        res['says'] = 'The signal returns to rest without a swing: damping ratio %s (1 or more is no oscillation), slowest decay %s per second.' % (num(z), num(res['decay']))
    else:
        res['says'] = 'The signal does not decay: it is not a ring-down.'
    res['ok'] = bool(res['one_mode'])
    if expect:
        res['ok'] = bool(res['oscillates'] and all(_within(res.get(k), expect[k]) for k in ('hz', 'zeta') if expect.get(k)))
        if res['ok'] and not res['one_mode']:              # met by numbers the sentence itself calls unreliable: for a reader, not a verdict
            res['ok'] = None
        res['says'] += ' Expected: %s.' % ', '.join('%s between %s and %s' % (k, num(expect[k][0]), num(expect[k][1])) for k in ('hz', 'zeta') if expect.get(k))
    if res['oscillates'] and sigma <= 0:
        res.update(ok=False, says='The oscillation does not decay (damping ratio %s).' % num(z))
    tx, ty = _thin(t, x)
    res['_plots'] = [('ringdown', 'plot', dict(series=[dict(x=tx, y=ty, name=res['name']), dict(x=tx, y=_thin(t, fit)[1], name='one mode')],
                                               title=res['title'], xlabel='seconds'))]
    return _keep(res, keep)


def spectrum(x, rate, seconds=None):
    """Welch's power spectrum with numpy alone: (frequencies in Hz, power per Hz). Windows of `seconds` (default an
    eighth of the signal, 256 samples at least) that overlap by half, each with its mean taken out and a Hann
    window over it. The density times the spacing of the frequencies, summed, is the variance of the signal."""
    x = np.asarray(x, np.float64).ravel()
    n = len(x)
    L = min(n, int(round(seconds * rate)) if seconds else max(256, n // 8))
    if L < 4:
        raise ValueError('a signal of %d samples has no spectrum' % n)
    w = np.hanning(L)
    acc, k = 0.0, 0
    for i in range(0, n - L + 1, max(1, L // 2)):
        s = x[i:i + L]
        acc, k = acc + np.abs(np.fft.rfft((s - s.mean()) * w)) ** 2, k + 1
    p = acc / (k * rate * (w ** 2).sum())
    p[1:(-1 if L % 2 == 0 else None)] *= 2                 # one side carries the power of both
    return np.fft.rfftfreq(L, 1.0 / rate), p


def bands(x, rate, edges):
    """How the variance of a signal is shared between frequency bands. edges: [(lo, hi), ...] in Hz. Returns
    [{"lo", "hi", "rms", "share"}, ...]: the root mean square of the part of the signal in the band, and its share
    of the whole variance."""
    x = np.asarray(x, np.float64).ravel()
    n = len(x)
    X = np.abs(np.fft.rfft(x - x.mean())) ** 2 / (n * n)
    X[1:(-1 if n % 2 == 0 else None)] *= 2
    f = np.fft.rfftfreq(n, 1.0 / rate)
    total = float(X.sum())
    out = []
    for lo, hi in edges:
        p = float(X[(f >= lo) & (f < hi)].sum())
        out.append(dict(lo=float(lo), hi=float(hi), rms=float(np.sqrt(p)), share=p / total if total > 0 else 0.0))
    return out


# ---------------------------------------------------------------- tests that drive the program
def _peaks(f, g, prominence=1.25):
    """The resonances in a gain curve: places higher than both neighbours and at least `prominence` times the
    higher of the two valleys beside them. Each is placed between the measured frequencies by a parabola."""
    out = []
    for i in range(1, len(g) - 1):
        if not (g[i] > g[i - 1] and g[i] >= g[i + 1]):
            continue
        left = right = g[i]
        for j in range(i - 1, -1, -1):
            if g[j] > g[i]:
                break
            left = min(left, g[j])
        for j in range(i + 1, len(g)):
            if g[j] > g[i]:
                break
            right = min(right, g[j])
        if g[i] < prominence * max(left, right):
            continue
        lf, lg = np.log(f[i - 1:i + 2]), np.log(np.maximum(g[i - 1:i + 2], 1e-300))
        c = np.polyfit(lf, lg, 2)
        top = -c[1] / (2 * c[0]) if c[0] < 0 else lf[1]
        top = min(max(top, lf[0]), lf[2])
        peak = dict(hz=float(np.exp(top)), gain=float(np.exp(np.polyval(c, top))))
        half, cross = peak['gain'] / np.sqrt(2), []
        for step in (-1, 1):                               # the width at 0.707 of the height gives the damping of a lone resonance
            j = i
            while 0 <= j + step < len(g) and g[j + step] >= half:
                j += step
            k = j + step
            if 0 <= k < len(g) and g[k] < half <= g[j]:
                u = (np.log(half) - np.log(g[k])) / (np.log(g[j]) - np.log(g[k]))
                cross.append(float(np.exp(np.log(f[k]) + u * (np.log(f[j]) - np.log(f[k])))))
        if len(cross) == 2:
            peak['zeta_by_width'] = abs(cross[1] - cross[0]) / (2 * peak['hz'])
        out.append(peak)
    return out


def sweep(program, f0, f1, input=None, output=None, amp=1.0, offset=0.0, n=24, refine=6, rate=None, cycles=10, settle=None, changes=None,
          name=None, expect=None, keep=True):
    """The gain of the channel `output` for the input `input`, against frequency: at each of n frequencies from f0
    to f1 Hz (evenly spaced in the logarithm, then `refine` more around each peak) the program runs with the
    input offset + amp * sin(2 pi f t); after `settle` seconds (default 3, or ten periods if that is longer; give
    five decay times of the least damped mode) a sine of that frequency is fitted to the output over `cycles`
    periods. Per frequency: gain (output amplitude / amp), phase in degrees, and `follows`, the share of the
    output's motion that is at the driven frequency (near 1 for a linear system; low when the output does
    something else than answer the input). `peaks`: the resonances, each with hz, gain and, where both flanks
    were measured, the damping ratio its width gives. expect: {"peaks": n} or {"hz": [(lo, hi), ...]} sets `ok`."""
    go = runner(program)
    rate = go.rate if rate is None else rate               # the program's own rate where none is named
    label = [str(output)]

    def one(f):
        hold = float(settle) if settle is not None else max(3.0, 10.0 / f)
        ncyc = max(int(cycles), int(np.ceil(f)))           # a second of measuring at least
        w = 2 * np.pi * f
        r = go(rate=rate, seconds=hold + ncyc / f, **dict(changes or {}, **{input: (lambda t, w=w: offset + amp * np.sin(w * t))}))
        label[0], y = _col(r, output)
        i0 = int(round(hold * rate))
        y = y[i0:i0 + int(round(ncyc / f * rate))]
        t = (i0 + np.arange(len(y))) / rate
        B = np.stack([np.sin(w * t), np.cos(w * t), np.ones(len(y))], axis=1)
        a, b, c = np.linalg.lstsq(B, y, rcond=None)[0]
        var = float(((y - y.mean()) ** 2).mean())
        left = float(((y - B @ np.array([a, b, c])) ** 2).mean())
        return dict(hz=float(f), gain=float(np.hypot(a, b) / amp), phase=float(np.degrees(np.arctan2(b, a))),
                    follows=float(max(0.0, 1 - left / var)) if var > 0 else 0.0)
    rows = [one(f) for f in np.geomspace(f0, f1, int(n))]
    for _ in range(1 if refine else 0):
        f, g = np.array([r['hz'] for r in rows]), np.array([r['gain'] for r in rows])
        more = []
        for p in _peaks(f, g):
            i = int(np.argmin(np.abs(f - p['hz'])))
            more += list(np.geomspace(f[max(i - 1, 0)], f[min(i + 1, len(f) - 1)], int(refine) + 2)[1:-1])
        rows = sorted(rows + [one(x) for x in more if np.min(np.abs(f - x)) > 1e-9 * x], key=lambda r: r['hz'])
    f, g = np.array([r['hz'] for r in rows]), np.array([r['gain'] for r in rows])
    peaks = _peaks(f, g)
    follows = float(np.median([r['follows'] for r in rows]))
    res = dict(kind='sweep', name=name or '%s to %s' % (input, label[0]), title='Sweep: %s driven, %s read' % (input, label[0]), input=input,
               output=label[0], amp=amp, rate=float(rate), rows=rows, peaks=peaks, follows=follows, expect=expect,
               table=dict(cols=[('hz', 'Hz'), ('gain', 'gain'), ('phase', 'phase, degrees'), ('follows', 'share at the driven frequency')], rows=rows))
    if follows < 0.5:
        res['says'] = ('%s does not answer %s: over the sweep a median of %.0f %% of its motion is at the driven frequency. What moves it is '
                       'something else than this input.' % (label[0], input, 100 * follows))
    else:
        res['says'] = '%s answers %s (a median of %.0f %% of its motion is at the driven frequency). ' % (label[0], input, 100 * follows) + (
            'Resonances: %s.' % '; '.join('%s Hz, gain %s%s' % (num(p['hz'], 3), num(p['gain'], 3), ', damping ratio about %s by its width'
                                                                % num(p['zeta_by_width'], 2) if p.get('zeta_by_width') else '') for p in peaks)
            if peaks else 'No resonance between %s and %s Hz: the gain has no peak.' % (num(f0), num(f1)))
    res['ok'] = bool(follows >= 0.5)
    if expect:
        if expect.get('peaks') is not None:
            res['ok'] = res['ok'] and len(peaks) == int(expect['peaks'])
        if expect.get('hz'):
            res['ok'] = res['ok'] and len(peaks) == len(expect['hz']) and all(_within(p['hz'], e) for p, e in zip(peaks, expect['hz']))
        res['says'] += ' Expected: %s.' % ', '.join((['%d peaks' % expect['peaks']] if expect.get('peaks') is not None else [])
                                                    + ['a peak between %s and %s Hz' % (num(a), num(b)) for a, b in expect.get('hz') or []])
    res['_plots'] = [('sweep', 'plot', dict(series=[dict(x=f, y=g, name='gain'), dict(x=f, y=g, dots=True)], title=res['title'], xlabel='Hz',
                                            ylabel='output / input', logx=True, logy=True, vlines=[(p['hz'], num(p['hz'], 3) + ' Hz') for p in peaks]))]
    return _keep(res, keep)


def step_response(program, input=None, output=None, step=1.0, at=1.0, base=0.0, seconds=None, rate=None, changes=None, name=None, keep=True):
    """What the channel `output` does when the input `input` jumps from base to base + step at the moment `at`. The
    program runs twice, with and without the jump, and the answer is the difference of the two runs, so that
    whatever else moves the output is left out. Returned: delay (seconds from the jump to the first difference;
    `before` is True when the output differs before the jump, which no cause explains), gain (the change that
    stays, per unit of step), rise (seconds from 10 to 90 % of it), overshoot (share), settle (seconds until it
    stays within 2 %), and where it swings the ring-down of the answer (`hz`, `zeta`)."""
    go = runner(program, seconds)
    rate = go.rate if rate is None else rate
    a = go(rate=rate, **dict(changes or {}, **{input: (lambda t: base)}))
    b = go(rate=rate, **dict(changes or {}, **{input: (lambda t: base + (step if t >= at - 1e-9 else 0.0))}))
    label, ya = _col(a, output)
    y = _col(b, output)[1] - ya
    t = np.arange(len(y)) / rate
    i0 = int(round(at * rate))
    scale = max(float(np.ptp(ya)), float(np.max(np.abs(y))), 1e-300)
    moved = np.where(np.abs(y) > 1e-9 * scale)[0]
    res = dict(kind='step', name=name or '%s to %s' % (input, label), title='Step: %s jumps by %s at %s s, %s read' % (input, num(step), num(at), label),
               input=input, output=label, step=step, at=at, rate=float(rate), before=bool(len(moved) and moved[0] / rate < at - 1e-9),
               delay=float(moved[0] / rate - at) if len(moved) else None)
    tail = y[i0:]
    if not len(moved) or len(tail) < 16:
        res.update(ok=False, says='%s does not answer a jump of %s: the two runs are the same.' % (label, input))
        return _keep(res, keep)
    final = float(tail[-max(1, len(tail) // 10):].mean())
    peak = float(tail[int(np.argmax(np.abs(tail)))])
    res.update(final=final, gain=final / step, peak=peak)
    if abs(final) > 1e-9 * scale:
        u = tail / final
        up = [np.where(u >= q)[0] for q in (0.1, 0.9)]
        res['rise'] = float((up[1][0] - up[0][0]) / rate) if len(up[0]) and len(up[1]) else None
        res['overshoot'] = float(max(0.0, u.max() - 1.0))
        out = np.where(np.abs(u - 1) > 0.02)[0]
        res['settle'] = float((out[-1] + 1) / rate) if len(out) else 0.0
    rd = ringdown(tail, rate, keep=False)
    if rd.get('oscillates') and rd.get('one_mode'):
        res.update(hz=rd['hz'], zeta=rd['zeta'])
    res['ok'] = not res['before']
    res['says'] = ('%s answers %.3g s after the jump%s: it changes by %s per unit of step%s%s.' % (
        label, res['delay'], ' (and differs before it, which the jump cannot explain)' if res['before'] else '', num(res['gain']),
        ', rises in %s s, overshoots by %.0f %% and stays within 2 %% after %s s' % (num(res.get('rise')), 100 * res.get('overshoot', 0), num(res.get('settle')))
        if res.get('rise') is not None else '', '; it swings at %s Hz with damping ratio %s' % (num(res['hz']), num(res['zeta'])) if res.get('hz') else ''))
    tx, ty = _thin(t, y)
    res['_plots'] = [('step', 'plot', dict(series=[dict(x=tx, y=ty, name=label)], title=res['title'], xlabel='seconds', vlines=[(at, 'jump')],
                                           hlines=[(final, 'stays')]))]
    return _keep(res, keep)


def _comparable(a, b):
    """Require like channels over the same interval, allowing rounding onto different step grids."""
    if not a or set(a) != set(b):
        raise ValueError('empty or different channel sets: %s and %s' % (sorted(a), sorted(b)))
    # One step of the coarser run may lie between the two ends: a program that records round(seconds * rate) + 1
    # rows, as kit/channels.py run does, ends a step of each rate after `seconds`.
    if (a.rate == b.rate and a.n != b.n) or abs(a.n / a.rate - b.n / b.rate) > 1.0 / min(a.rate, b.rate) + 1e-9:
        raise ValueError('the runs cover different lengths: %g s and %g s' % (a.n / a.rate, b.n / b.rate))
    for name in a:
        if a[name].shape[1:] != b[name].shape[1:]:
            raise ValueError('different components of %s' % name)
    for r in (a, b):
        n = r.n
        for name, v in r.items():
            if not v.size or v.ndim not in (1, 2) or len(v) != n or not np.isfinite(v).all():
                raise ValueError('invalid values or length for %s at %g steps per second' % (name, r.rate))


FAST_TOL = 0.05                                            # a difference between step rates that does not shrink may be this share of the channel's own fast part
AT_MOMENTS = 0.002                                         # ... or sit at single moments: fewer than one moment in 500 hold nine tenths of it


def _fast_part(y, rate):
    """What of a curve is faster than about a second: the curve less its mean over the second around each moment
    (the moments that have a whole second around them; a curve shorter than two seconds: less its mean)."""
    y = np.asarray(y, np.float64)
    w = int(round(rate)) | 1
    if len(y) < 2 * w:
        return y - y.mean() if len(y) else y
    c = np.concatenate([[0.0], np.cumsum(y)])
    return y[w // 2:len(y) - w // 2] - (c[w:] - c[:-w]) / w


def _moments(d):
    """The share of a curve's moments that hold nine tenths of its square sum: next to nothing for what happens at
    single moments (a switch that falls a step later), about 0.4 for a draw at every step."""
    e = np.sort(np.asarray(d, np.float64) ** 2)[::-1]
    tot = float(e.sum())
    if not len(e) or tot <= 0:
        return 0.0
    return float(int(np.searchsorted(np.cumsum(e), 0.9 * tot)) + 1) / len(e)


def converge(program, rates=None, seconds=None, rate=None, tol=0.02, stat_tol=0.1, changes=None, keep=True):
    """The same run at several step rates. Every curve of every rate is compared with the run at the finest rate, at
    its own moments: the largest and the root-mean-square difference in the channel's own unit, and the largest
    as a share of the channel's range. `rate` is the rate the scene works at (default: the middle one). Verdict
    per curve, for that rate:
      converges            the difference is within `tol` (2 %, root mean square) of its range of the finest run,
                           and its fast part (what is faster than about a second) either shrinks as the rate goes
                           up, as the error of an integration does (to a half or less from 240 to 480 against
                           960), or is under FAST_TOL (5 %) of the channel's
                           own fast part. Something drawn anew at every step and added to a channel does
                           neither, however large the channel's range is
      converging           outside the 2 % but within a quarter of the range, and the difference shrinks as the
                           rate goes up: the working rate is coarse for this channel (a report, not held against
                           the program: forces and accelerations of an honest program read so)
      differs at moments   nine tenths of the fast difference sit in fewer than one moment in 500 (AT_MOMENTS):
                           a switch or a contact that falls a step earlier or later reads so (a report)
      statistics only      the curves part (a system that amplifies small differences: contacts, tumbling), but
                           how much the channel moves agrees within `stat_tol` (10 %)
      depends on the step  none of these
      same at every rate   no difference at all: the step is not in it (an input, a constant)"""
    go = runner(program, seconds)
    if rates is None:                                 # half, once and twice the rate the scene works at (the program's own where none is named)
        rates = (0.5 * float(rate or go.rate), float(rate or go.rate), 2.0 * float(rate or go.rate))
    rs = sorted({float(r) for r in rates})
    if len(rs) < 2:
        raise ValueError('convergence needs two step rates at least')
    fine = rs[-1]
    work = float(rate) if rate else rs[:-1][len(rs[:-1]) // 2] if len(rs) > 2 else rs[0]
    if work not in rs[:-1]:
        raise ValueError('the working rate %g is not one of the rates below the finest' % work)
    coarse = [r for r in rs if r < work]
    # The error of an integration goes with the step: from the coarser rate to the working one its difference from the
    # finest run falls to `first` (a third for 240, 480, 960) or lower. Numbers drawn at every step leave it as it
    # is; drawn numbers that go through the dynamics leave about three quarters. Half as much again is the limit.
    lim = min(0.9, 1.5 * (1 / work - 1 / fine) / (1 / coarse[-1] - 1 / fine)) if coarse else None
    runs = {r: go(rate=r, **(changes or {})) for r in rs}
    for r in rs[:-1]:
        _comparable(runs[fine], runs[r])
    rows = []
    for label, f in _cols(runs[fine]):
        span, sd = float(np.ptp(f)), float(np.std(f))
        row = dict(channel=label, range=span, by_rate={})
        for r in rs[:-1]:
            c = _col(runs[r], label)[1]
            k = min(len(c), int((len(f) - 1) * r / fine) + 1)
            d = c[:k] - telemetry.sample(f, np.arange(k) * (fine / r))
            big = float(np.max(np.abs(d))) if k else 0.0
            rms = float(np.sqrt((d ** 2).mean())) if k else 0.0
            quick = _fast_part(d, r)
            row['by_rate']['%g' % r] = dict(max=big, rms=rms, rms_fast=float(np.sqrt((quick ** 2).mean())) if k else 0.0, moments=_moments(quick),
                                            rms_share=rms / span if span > 0 else (0.0 if rms == 0 else float('inf')),
                                            share=big / span if span > 0 else (0.0 if big == 0 else float('inf')),
                                            spread=abs(float(np.std(c[:k])) / sd - 1) if sd > 0 else 0.0)
        w = row['by_rate']['%g' % work]
        c = row['by_rate']['%g' % coarse[-1]] if coarse else None
        own = float(np.sqrt((_fast_part(f, fine) ** 2).mean())) if len(f) else 0.0       # the channel's own fast part
        small = w['rms_fast'] <= max(FAST_TOL * own, 1e-9 * max(span, float(np.max(np.abs(f))) if len(f) else 0.0, 1e-300))      # the second: roundoff
        fast_ok = small or bool(c and w['rms_fast'] <= lim * c['rms_fast'])        # an integration's error shrinks; a draw at every step does not
        row.update(max=w['max'], rms=w['rms'], rms_share=w['rms_share'], share=w['share'], fast=own, rms_fast=w['rms_fast'], moments=w['moments'],
                   verdict='same at every rate' if all(v['max'] == 0 for v in row['by_rate'].values()) else 'converges' if w['rms_share'] <= tol and fast_ok
                   else 'converging' if fast_ok and c and w['rms'] <= lim * c['rms'] and w['rms_share'] <= 0.25
                   else 'differs at moments' if w['moments'] <= AT_MOMENTS and w['rms_share'] <= 0.25
                   else 'statistics only' if w['spread'] <= stat_tol else 'depends on the step')
        for r in rs[:-1]:
            row['share_%g' % r] = row['by_rate']['%g' % r]['share']
        rows.append(row)
    good = [r for r in rows if r['verdict'] in ('converges', 'same at every rate')]
    still = [r for r in rows if r['verdict'] == 'converging']
    once = [r for r in rows if r['verdict'] == 'differs at moments']
    bad = [r for r in rows if r not in good and r not in still and r not in once]
    res = dict(kind='converge', name='step rate', title='Step rate: %s against %g steps a second' % (', '.join('%g' % r for r in rs[:-1]), fine),
               rates=rs, rate=work, fine=fine, tol=tol, shrink=lim, rows=rows, ok=False if bad else True if not still and not once else None,
               table=dict(cols=[('channel', 'channel'), ('range', 'range')] + [('share_%g' % r, 'largest difference at %g, share of range' % r) for r in rs[:-1]]
                          + [('max', 'largest at %g, in its unit' % work), ('rms', 'rms at %g' % work), ('rms_share', 'rms share of range'),
                              ('fast', 'the channel\'s fast part, rms'), ('rms_fast', 'fast part of the difference, rms'), ('verdict', 'verdict')], rows=rows))
    res['says'] = ('Run at %g steps a second, %d of %d curves are within %g %% (rms) of their range of the run at %g, with a fast part that shrinks '
                   'with the step or is small against the channel\'s own%s%s. %s' % (
        work, len(good), len(rows), 100 * tol, fine,
        '' if not still else '; %d more are still converging at this rate (the difference shrinks as the rate goes up; a report): %s' % (
            len(still), ', '.join('%s (%.1f %% rms)' % (r['channel'], 100 * r['rms_share']) for r in still[:6]) + (' ...' if len(still) > 6 else ''))
        + ('' if not once else '; %d differ at single moments only (a switch or a contact that falls a step earlier or later reads so; a report): %s' % (
            len(once), ', '.join(r['channel'] for r in once[:6]) + (' ...' if len(once) > 6 else ''))),
        '' if not bad else '; NOT: ' + ', '.join('%s (%s: %s rms, of it %s faster than a second where the channel\'s own fast part is %s)' % (
            r['channel'], r['verdict'], num(r['rms']), num(r['rms_fast']), num(r['fast'])) for r in bad[:8])
        + (' and %d more' % (len(bad) - 8) if len(bad) > 8 else ''), MEANING))
    top = sorted(rows, key=lambda r: -r['share'] if np.isfinite(r['share']) else -1e9)[:12]
    res['_plots'] = [('converge', 'bars', dict(labels=[r['channel'] for r in top], title='Largest difference from the run at %g steps a second' % fine,
                                               groups={'%g' % r: [min(x['share_%g' % r], 9.99) for x in top] for r in rs[:-1]},
                                               unit='share of the range', limit=(tol, 'tolerance')))]
    return _keep(res, keep)


def cause(program, change, expect=None, rate=None, seconds=None, base=None, tol=1e-9, rest_share=0.01, name=None, keep=True):
    """Run twice, the second time with one thing changed (`change`: {"bump": None}, {"mass": 2.0}, {"push": 0.0}),
    and say where and when the channels differ. `base`: changes both runs get.
    expect: {"at": the moment of the change in seconds (from when it can matter),
             "within": seconds after `at` by which a channel under `moves` must have answered (a system with a
                       known delay states it; without it any later answer counts, and its delay is in the table),
             "moves": channels that must differ from then on,
             "still": channels that must not differ at all,
             "rest":  channels that must stand still in the changed run (for a run with every input held)}
    Per channel: the first moment of difference, the largest difference and its share of the channel's range, and
    a verdict. A difference before `at` is an effect before its cause, whatever the channel. A channel under
    `moves` that does not differ is not moved by the thing; a channel under `rest` that still moves has no cause
    among the inputs. Channels the expectation does not name are listed without a verdict."""
    go = runner(program, seconds)
    rate = go.rate if rate is None else rate
    expect = dict(expect or {})
    a = go(rate=rate, **dict(base or {}))
    b = go(rate=rate, **dict(base or {}, **change))
    _comparable(a, b)
    at, within = expect.get('at'), expect.get('within')
    want = {}
    for key in ('moves', 'still', 'rest'):
        for ch in expect.get(key) or []:
            want[str(ch)] = key
    rows = []
    for spec in list(a) + [k for k in want if k not in a]:
        try:
            pa, pb = _cols(a, spec), _cols(b, spec)
        except KeyError:
            rows.append(dict(channel=spec, expected=want.get(spec, ''), verdict='no such channel', ok=False))
            continue
        first, big, share, when, still = None, 0.0, 0.0, None, True
        for (_, ya), (_, yb) in zip(pa, pb):
            k = min(len(ya), len(yb))
            d = np.abs(yb[:k] - ya[:k])
            span = float(np.ptp(ya))
            hit = np.where(d > tol * max(span, 1e-300))[0]
            if len(hit):
                first = hit[0] / rate if first is None else min(first, hit[0] / rate)
                if d.max() / max(span, 1e-300) >= share:
                    big, share, when = float(d.max()), float(d.max() / max(span, 1e-300)), float(np.argmax(d) / rate)
            if float(np.ptp(yb)) > rest_share * span:
                still = False
        exp = want.get(spec, '')
        early = first is not None and at is not None and first < at - 1e-9
        if early and exp != 'still':
            verdict, ok = 'differs before the change, at %s s' % num(first), False
        elif exp == 'moves' and first is not None and at is not None and within is not None and first > at + float(within) + 1e-9:
            verdict, ok = 'answers only at %s s, later than the %s s stated' % (num(first), num(within)), False
        elif exp == 'moves':
            verdict, ok = ('follows the change', True) if first is not None else ('does not answer the change', False)
        elif exp == 'still':
            verdict, ok = ('unchanged, as stated', True) if first is None else ('differs, though it should not care', False)
        elif exp == 'rest':
            verdict, ok = ('at rest', True) if still else ('moves although the stated cause is gone', False)     # something else moves it: a controller in the loop counts
        else:
            verdict, ok = ('differs' if first is not None else 'unchanged'), None
        rows.append(dict(channel=spec, first=first, delay=None if first is None or at is None else first - at, max=big, share=share, at_max=when,
                         expected=exp, verdict=verdict, ok=ok))
    what = name or ', '.join('%s %s' % (k, 'taken away' if v is None else 'a function of time' if callable(v) else 'set to %s' % (v,)) for k, v in change.items())
    named = [r for r in rows if r['ok'] is not None]
    bad = [r for r in rows if r['ok'] is False]
    res = dict(kind='cause', name=what, title='Cause and effect: %s' % what, change={k: (None if v is None else 'function' if callable(v) else v)
                                                                                 for k, v in change.items()},
               at=at, rate=float(rate), rows=rows, ok=not bad,
               table=dict(cols=[('channel', 'channel'), ('first', 'first difference, s'), ('delay', 'after the change, s'), ('max', 'largest difference'), ('share', 'share of its range'),
                                ('at_max', 'at, s'), ('expected', 'expected'), ('verdict', 'verdict')], rows=rows))
    res['says'] = ('With %s%s: %d of %d channels differ%s. %s' % (
        what, '' if at is None else ' (from %s s on)' % num(at), sum(1 for r in rows if r.get('first') is not None), len(rows),
        '' if not named else '; of the %d the expectation names, %d are as expected' % (len(named), len(named) - len(bad)),
        'Against the expectation: ' + '; '.join('%s %s' % (r['channel'], r['verdict']) for r in bad[:8]) + '.' if bad else
        'A difference should begin at the change and not before it, in the channels the thing can reach and in no other.'))
    pick = [r for r in rows if r.get('first') is not None and r['expected'] != 'still'] or [r for r in rows if r.get('first') is not None]
    if pick:
        best = max(pick, key=lambda r: r['share'])
        ya, yb = max(zip(_cols(a, best['channel']), _cols(b, best['channel'])), key=lambda p: float(np.max(np.abs(p[1][1][:len(p[0][1])] - p[0][1][:len(p[1][1])]))))
        res['_plots'] = [('cause', 'plot', dict(series=[dict(x=_thin(a.t, ya[1])[0], y=_thin(a.t, ya[1])[1], name=ya[0] + ', as it is'),
                                                        dict(x=_thin(b.t, yb[1])[0], y=_thin(b.t, yb[1])[1], name='with the change')],
                                                title=res['title'][:70], xlabel='seconds', vlines=[(at, 'change')] if at is not None else []))]
    return _keep(res, keep)


def repeat(program, rate=None, seconds=None, changes=None, keep=True):
    """Run the program twice with nothing changed. The two runs of a deterministic program are the same numbers; a
    difference is motion without a cause, and it means that something in the program is drawn anew at every run."""
    go = runner(program, seconds)
    rate = go.rate if rate is None else rate
    a, b = go(rate=rate, **(changes or {})), go(rate=rate, **(changes or {}))
    try:
        _comparable(a, b)
    except ValueError as exc:
        return _keep(dict(kind='repeat', name='two runs', title='The same run twice', rate=float(rate),
                          rows=[], ok=False, says=str(exc)), keep)
    rows = []
    for label, ya in _cols(a):
        yb = _col(b, label)[1]
        k = min(len(ya), len(yb))
        d = float(np.max(np.abs(ya[:k] - yb[:k]))) if k else 0.0
        rows.append(dict(channel=label, max=d, share=d / max(float(np.ptp(ya)), 1e-300), same=bool(d == 0 and len(ya) == len(yb))))
    bad = [r for r in rows if not r['same']]
    res = dict(kind='repeat', name='two runs', title='The same run twice', rate=float(rate), rows=rows, ok=not bad and bool(rows),
               table=dict(cols=[('channel', 'channel'), ('max', 'largest difference'), ('share', 'share of its range'), ('same', 'the same')], rows=rows))
    res['says'] = ('Two runs give the same numbers in all %d curves.' % len(rows) if not bad else
                   'Two runs with nothing changed differ in %d of %d curves (%s): motion without a cause. Something in the program is drawn anew at '
                   'every run (see the list of random sources).' % (len(bad), len(rows), ', '.join('%s by %.1f %% of its range' % (r['channel'], 100 * r['share'])
                                                                                                 for r in bad[:6])))
    return _keep(res, keep)


# ---------------------------------------------------------------- reading the program
_GENERATORS = ('default_rng', 'RandomState', 'Random', 'SystemRandom', 'Generator', 'seed', 'PCG64', 'MT19937', 'SeedSequence', 'Philox', 'SFC64')
_NOISY = re.compile(r'(noise|perlin|simplex|fbm|turbul|jitter|tremble|wobble|shake)', re.I)
_CLOCKS = ('time.time', 'time.time_ns', 'time.perf_counter', 'time.monotonic', 'datetime.now', 'datetime.datetime.now', 'datetime.utcnow',
           'datetime.datetime.utcnow', 'os.getpid', 'os.urandom', 'os.getrandom')
_MUTATORS = ('append', 'extend', 'insert', 'update', 'add', 'setdefault', 'put', 'fill')


def no_hidden_noise(program_text, channels=None, name=None, keep=True):
    """Where a program draws random numbers or calls a noise function, each with its line: calls of `random` and
    `numpy.random` (and of generators made from them, with the seed each was given), functions whose name says
    noise, readings of the clock or of the process number (a seed that changes), the salted `hash`. Then, by
    following plain assignments in the file, which names the drawn numbers reach (`feeds`) and which named
    entries of dictionaries (`entries`: where a program builds its channels, the channel names are among them);
    channels: names to look for among those (`reaches`).

    A report, not a verdict. Noise that shapes an input of the dynamics (a rough ground, gusts) is honest when
    the outputs follow from it through the steps: cause() and sweep() show that. Noise added to a channel after
    the dynamics is not a simulation. The following of names is coarse (by name, the whole file, no order): it
    lists too much rather than too little, and it does not see through a call into another file."""
    res = dict(kind='noise', name=name or 'program', title='Random sources in the program', sources=[], feeds=[], entries=[], reaches=[], ok=None)
    try:
        tree = ast.parse(program_text)
    except SyntaxError as e:
        res.update(error='the program does not parse: %s' % e, says='The program could not be read: %s.' % e)
        return _keep(res, keep)
    lines = program_text.split('\n')
    alias = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                alias[n.asname or n.name.split('.')[0]] = n.name if n.asname else n.name.split('.')[0]
        elif isinstance(node, ast.ImportFrom) and node.module:
            for n in node.names:
                alias[n.asname or n.name] = node.module + '.' + n.name

    def dotted(node):
        if isinstance(node, ast.Name):
            return alias.get(node.id, node.id)
        if isinstance(node, ast.Call):
            # np.random.default_rng(seed).normal(...)
            d = dotted(node.func)
            if d and d.startswith(('numpy.random.', 'random.')) and d.split('.')[-1] in _GENERATORS:
                return d + '()'
        if isinstance(node, ast.Attribute):
            base = dotted(node.value)
            return base + '.' + node.attr if base else None
        return None

    def target_names(node):
        if isinstance(node, ast.Name):
            return [node.id]
        if isinstance(node, (ast.Tuple, ast.List)):
            return [x for e in node.elts for x in target_names(e)]
        if isinstance(node, ast.Starred):
            return target_names(node.value)
        if isinstance(node, ast.Attribute):
            return [d for d in (dotted(node),) if d] + target_names(node.value)
        if isinstance(node, ast.Subscript):
            return target_names(node.value)
        return []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, (ast.Name, ast.Attribute)):
            d = dotted(node.value)
            if d and d.startswith(('numpy.random.', 'random.', 'secrets.', 'uuid.')):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        alias[target.id] = d
    gens = set()
    for node in ast.walk(tree):                            # generators kept under a name: rng = np.random.default_rng(7)
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            d = dotted(node.value.func) or ''
            if d.split('.')[-1] in _GENERATORS and ('random' in d.split('.')[:-1] or d.startswith('random.')) and d.split('.')[-1] != 'seed':
                gens.update(x for t in node.targets for x in target_names(t))
    source_calls = {}

    def classify(call):
        d = dotted(call.func)
        if not d:
            return None
        parts = d.split('.')
        if d.startswith(('numpy.random.', 'random.', 'secrets.', 'uuid.')) or '.random.' in d:
            if parts[-1] in _GENERATORS:
                arg = call.args[0] if call.args else next((k.value for k in call.keywords if k.arg in ('seed', 'x', 'a')), None)
                seed = ('no seed: another sequence at every run' if arg is None else 'the fixed seed %r' % (arg.value,)
                        if isinstance(arg, ast.Constant) and arg.value is not None else 'no seed: another sequence at every run'
                        if isinstance(arg, ast.Constant) else 'a seed computed from `%s`' % ast.unparse(arg))
                return 'generator', seed
            return 'draw', None
        if any(d.startswith(g + '.') for g in gens):
            return 'draw', None
        if d in _CLOCKS:
            return 'clock', None
        if d == 'hash':
            return 'salted hash', None
        if _NOISY.search(parts[-1]):
            return 'noise function', None
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            got = classify(node)
            if got:
                source_calls[id(node)] = got
                res['sources'].append(dict(line=node.lineno, kind=got[0], call=dotted(node.func), seed=got[1],
                                           text=lines[node.lineno - 1].strip()[:160] if 0 < node.lineno <= len(lines) else ''))
    res['sources'].sort(key=lambda s: s['line'])

    def uses(node):
        """(names an expression reads, whether it holds a draw itself)."""
        names, drawn = set(), False
        for n in ast.walk(node):
            if isinstance(n, ast.Name):
                names.add(n.id)
            elif isinstance(n, ast.Attribute):
                d = dotted(n)
                if d:
                    names.add(d)
            if isinstance(n, ast.Call) and source_calls.get(id(n), ('',))[0] in ('draw', 'noise function', 'clock', 'salted hash'):
                drawn = True
        return names, drawn
    flows = []                                             # (names written, names read, a draw inside)
    funcs = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            flows.append(([x for t in node.targets for x in target_names(t)],) + uses(node.value))
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)) and node.value is not None:
            flows.append((target_names(node.target),) + uses(node.value))
        elif isinstance(node, (ast.For, ast.comprehension)):
            flows.append((target_names(node.target),) + uses(node.iter))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in _MUTATORS:
            got = [uses(a) for a in list(node.args) + [k.value for k in node.keywords]]
            flows.append((target_names(node.func.value), set().union(*[g[0] for g in got]) if got else set(), any(g[1] for g in got)))
        elif isinstance(node, (ast.FunctionDef, ast.Lambda)):
            rets = [n.value for n in ast.walk(node) if isinstance(n, ast.Return) and n.value is not None] if isinstance(node, ast.FunctionDef) else [node.body]
            got = [uses(r) for r in rets]
            if isinstance(node, ast.FunctionDef):
                funcs[node.name] = (set().union(*[g[0] for g in got]) if got else set(), any(g[1] for g in got))
    for fname, (names, drawn) in funcs.items():
        flows.append(([fname], names, drawn))
    fed = set()
    for _ in range(60):
        size = len(fed)
        for written, read, drawn in flows:
            if drawn or read & fed:
                fed.update(written)
        if len(fed) == size:
            break
    res['feeds'] = sorted(fed - gens)
    entries = {}
    for node in ast.walk(tree):
        pairs = []
        if isinstance(node, ast.Dict):
            pairs = [(k.value, v) for k, v in zip(node.keys, node.values) if isinstance(k, ast.Constant) and isinstance(k.value, str)]
        elif isinstance(node, ast.Call) and dotted(node.func) == 'dict':
            pairs = [(k.arg, k.value) for k in node.keywords if k.arg]
        elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant) and isinstance(t.slice.value, str)
                                                  for t in node.targets):
            pairs = [(t.slice.value, node.value) for t in node.targets if isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant)
                     and isinstance(t.slice.value, str)]
        for key, value in pairs:
            names, drawn = uses(value)
            if drawn or names & fed:
                entries.setdefault(key, getattr(value, 'lineno', node.lineno))
    res['entries'] = [dict(name=k, line=v) for k, v in sorted(entries.items(), key=lambda kv: kv[1])]
    res['reaches'] = sorted(c for c in (channels or []) if c in entries or re.sub(r'^c_', '', c) in entries or 'c_' + c in entries)
    res['table'] = dict(cols=[('line', 'line'), ('kind', 'kind'), ('call', 'call'), ('seed', 'seed'), ('text', 'the line')], rows=res['sources'])
    mods = sorted({a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} |
                  {n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module})
    res['imports'] = mods
    limit = ('This is a reading of the text of one file (%d lines)%s: it knows a source by the name it is called by. A generator reached '
             'another way, a hash of the step number or a table of drawn numbers does not show here; whether a channel carries something '
             'that is not the dynamics is for the tests of cause and effect (the same run with one cause taken away changes nothing before '
             'it, and what follows it dies away) and of the step rates.' % (
                 len(lines), '; it imports %s, which were not read' % ', '.join(mods) if mods else ''))
    if not res['sources']:
        res['says'] = 'In the text of this file no call was found that is named like a random draw, a noise function or a clock. ' + limit
    else:
        kinds = {}
        for s in res['sources']:
            kinds[s['kind']] = kinds.get(s['kind'], 0) + 1
        unseeded = [s for s in res['sources'] if s['seed'] and s['seed'].startswith('no seed')]
        res['says'] = ('%d places in the text of the program are named like a source of chance (%s; lines %s)%s. Every name downstream of them by '
                       'the assignments of the file (more than what they shape) includes these named entries: %s%s. Noise that shapes an input of '
                       'the dynamics is honest when the outputs follow from it through the steps (the cause test and the sweep show that); noise '
                       'added to a channel after the dynamics is not a simulation. Read the lines. ' % (
                           len(res['sources']), ', '.join('%d %s' % (v, k) for k, v in sorted(kinds.items())),
                           ', '.join(str(s['line']) for s in res['sources'][:12]) + (' ...' if len(res['sources']) > 12 else ''),
                           '; %d generator(s) without a fixed seed' % len(unseeded) if unseeded else '',
                           ', '.join('%s (line %d)' % (e['name'], e['line']) for e in res['entries'][:16]) or 'none that this reading can follow',
                           '' if not channels else '; of the channels of the data: %s' % (', '.join(res['reaches']) or 'none by name')))
        res['says'] += limit
    return _keep(res, keep)


# ---------------------------------------------------------------- the data against stated ranges
_MEASURES = {'rms': lambda v: float(np.sqrt((v ** 2).mean())), 'spread': lambda v: float(np.std(v)), 'absmax': lambda v: float(np.max(np.abs(v))),
             'max': lambda v: float(np.max(v)), 'min': lambda v: float(np.min(v)), 'mean': lambda v: float(np.mean(v)),
             'range': lambda v: float(np.ptp(v)), 'p95': lambda v: float(np.percentile(np.abs(v), 95)), 'p99': lambda v: float(np.percentile(np.abs(v), 99))}
_ORDER = {'value': 0, 'speed': 1, 'rate': 1, 'd1': 1, 'acceleration': 2, 'd2': 2}


def ranges(D, table, name=None, keep=True):
    """Channels against the sanity ranges a scene states, with the measured value beside each. D: the data (a
    folder, or anything with .rate and D[name]: a Run, the object channels.load gives). table: rows like
      {"channel": "body", "index": 2, "of": "acceleration", "measure": "rms", "between": [1, 6], "unit": "m/s2",
       "what": "vertical acceleration of the body"}
    index: a column of a channel of several, or a list of columns whose length is taken (a speed from three
    components). of: `value` (default), `speed` (the first rate of change per second) or `acceleration` (the
    second). measure: rms (default), spread (about the mean), absmax, max, min, mean, range, p95, p99. band:
    [lo, hi] in Hz measures the rms of that part only. between: [lowest, highest], either may be null."""
    D = load(D) if isinstance(D, (str, Path)) else D
    rate = float(D.rate)
    rows = []
    for spec in table or []:
        row = dict(channel=str(spec.get('channel')), index=spec.get('index'), of=spec.get('of') or 'value', measure=spec.get('measure') or 'rms',
                   band=spec.get('band'), unit=spec.get('unit') or '', what=spec.get('what') or '', value=None, ok=False)
        lo, hi = (list(spec.get('between') or [spec.get('min'), spec.get('max')]) + [None, None])[:2]
        row.update(lowest=lo, highest=hi)
        try:
            a = np.asarray(D[row['channel']], np.float64)
            idx = row['index']
            if a.ndim > 1:
                a = a[:, list(idx)] if isinstance(idx, (list, tuple)) else a[:, int(idx or 0)]
            for _ in range(_ORDER[row['of']]):
                a = np.gradient(a, axis=0) * rate
            if a.ndim > 1:
                a = np.linalg.norm(a, axis=1)
            if row['band']:
                v = bands(a, rate, [tuple(row['band'])])[0]['rms']
            else:
                v = _MEASURES[row['measure']](a)
            row.update(value=v, ok=bool((lo is None or v >= lo) and (hi is None or v <= hi)))
            row['verdict'] = 'inside' if row['ok'] else 'below' if lo is not None and v < lo else 'above'
        except (KeyError, IndexError, TypeError, ValueError) as e:
            row['verdict'] = 'not measured: %s' % repr(e)[:120]
        row['stated'] = '%s to %s' % ('-' if lo is None else num(lo), '-' if hi is None else num(hi))
        row['measured'] = '%s%s of the %s' % (row['measure'] if not row['band'] else 'rms from %s to %s Hz' % tuple(num(x) for x in row['band']),
                                             '', row['of'])
        rows.append(row)
    bad = [r for r in rows if not r['ok']]
    res = dict(kind='ranges', name=name or 'stated ranges', title='The data against the %s' % (name or 'ranges the scene states'), rows=rows, ok=not bad,
               table=dict(cols=[('channel', 'channel'), ('index', 'column'), ('measured', 'what is measured'), ('value', 'value'), ('unit', 'unit'),
                                ('stated', 'stated'), ('verdict', 'verdict'), ('what', 'what it is')], rows=rows))
    res['says'] = ('%d of %d stated ranges hold.' % (len(rows) - len(bad), len(rows)) if rows else 'The scene states no range.') + (
        ' Outside: ' + '; '.join('%s %s is %s %s (stated %s)' % (r['channel'], r['measured'], num(r['value']), r['unit'], r['stated']) for r in bad[:8]) + '.'
        if bad else '')
    return _keep(res, keep)


# ---------------------------------------------------------------- the picture against the data
def shift(a, b, refine=2):
    """How far the content of a picture moved from a to b, by phase correlation: (dx, dy, peak) in pixels, x to the
    right and y down, and how alike the two are once the move is taken out (their correlation, pixel by pixel:
    near 1: the same picture moved; near 0: they are not). a, b: grey pictures of one size. The place between
    pixels comes from a parabola through the peak of the phase correlation; then b is moved back by what was
    found and what is left is measured again, `refine` times, which removes the error of the parabola. Moves up
    to half the picture are found."""
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    h, w = a.shape
    win = np.outer(np.hanning(h), np.hanning(w))
    aw = (a - a.mean()) * win
    A = np.fft.rfft2(aw)
    b = b - b.mean()

    def est(bb):
        x = np.fft.rfft2(bb * win) * np.conj(A)
        c = np.fft.irfft2(x / np.maximum(np.abs(x), 1e-12), s=(h, w))
        iy, ix = np.unravel_index(int(np.argmax(c)), c.shape)

        def sub(v, i, n):
            p, q, s = v[(i - 1) % n], v[i], v[(i + 1) % n]
            d = p - 2 * q + s
            return 0.0 if abs(d) < 1e-12 else 0.5 * (p - s) / d
        dy, dx = iy + sub(c[:, ix], iy, h), ix + sub(c[iy, :], ix, w)
        return (dx - w if dx > w / 2 else dx), (dy - h if dy > h / 2 else dy), float(c[iy, ix])
    F = np.fft.rfft2(b)
    ky, kx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :]
    back = lambda: np.fft.irfft2(F * np.exp(2j * np.pi * (kx * dx + ky * dy)), s=(h, w))      # b moved back (what leaves at one edge comes in at the other, where the window is dark)
    dx, dy, _ = est(b)
    for _ in range(int(refine or 0)):
        ex, ey, _ = est(back())
        dx, dy = dx + ex, dy + ey
    bw = back() * win
    den = float(np.sqrt((aw * aw).sum() * (bw * bw).sum()))
    return float(dx), float(dy), (float((aw * bw).sum() / den) if den > 0 else 0.0)


def read_gray(path, width=960, ffmpeg=None):
    """A picture file as grey floats 0..1, reduced to `width` across when it is wider. With ffmpeg: anything it
    reads. Without: the PNG files telemetry.read_png() reads, at their own size."""
    ff = telemetry.find_ffmpeg(ffmpeg)
    if ff:
        p = subprocess.run([ff, '-nostdin', '-v', 'error', '-threads', '1', '-i', str(path), '-vf', "scale='min(%d,iw)':-2:flags=area" % int(width),
                            '-frames:v', '1', '-pix_fmt', 'gray', '-f', 'image2pipe', '-c:v', 'pgm', '-'], capture_output=True, timeout=180)
        m = re.match(rb'P5\s+(\d+)\s+(\d+)\s+(\d+)\s', p.stdout)
        if p.returncode or not m:
            raise ValueError('cannot read %s: %s' % (os.path.basename(str(path)), p.stderr.decode('utf-8', 'replace')[-160:]))
        w, h = int(m[1]), int(m[2])
        return np.frombuffer(p.stdout, np.uint8, w * h, m.end()).reshape(h, w).astype(np.float32) / 255.0
    a = telemetry.read_png(path).astype(np.float32) / 255.0
    return a[:, :, 0] if a.shape[2] < 3 else a[:, :, :3] @ np.array([.2126, .7152, .0722], np.float32)


def _box_px(box, w, h):
    x0, y0, x1, y1 = [float(v) for v in box]
    x0, x1 = sorted((int(round(x0 * w)), int(round(x1 * w))))
    y0, y1 = sorted((int(round(y0 * h)), int(round(y1 * h))))
    x0, y0 = max(0, min(x0, w - 16)), max(0, min(y0, h - 16))
    return x0, y0, max(x0 + 16, min(x1, w)), max(y0 + 16, min(y1, h))


_MEASURE = {}


def _measure_part(part):
    files, boxes, width, ff = _MEASURE['files'], _MEASURE['boxes'], _MEASURE['width'], _MEASURE['ff']
    lo, hi = part
    out, prev = [], None
    for i in range(lo, hi + 1):
        cur = read_gray(files[i], width, ff)
        if prev is not None:
            row = []
            for box in boxes:
                x0, y0, x1, y1 = _box_px(box, cur.shape[1], cur.shape[0])
                row.append(shift(prev[y0:y1, x0:x1], cur[y0:y1, x0:x1]) if prev.shape == cur.shape else (np.nan, np.nan, 0.0))
            out.append(row)
        prev = cur
    return lo, out, (prev.shape[1], prev.shape[0])


def measure(files, boxes, width=960, jobs=None, ffmpeg=None):
    """How each region moves from each picture to the next. files: the pictures in order; boxes: [x0, y0, x1, y1]
    in shares of the frame from the top left. Returns (moves (pictures - 1, regions, 3): dx, dy, peak in pixels of
    the pictures as read; their size)."""
    n = len(files)
    _MEASURE.update(files=list(files), boxes=list(boxes), width=width, ff=telemetry.find_ffmpeg(ffmpeg))
    jobs = max(1, min(int(jobs or len(os.sched_getaffinity(0)) or 1), max(1, (n - 1) // 4)))
    cuts = np.linspace(0, n - 1, jobs + 1).astype(int)
    parts = [(int(a), int(b)) for a, b in zip(cuts[:-1], cuts[1:]) if b > a]
    if len(parts) > 1:
        import multiprocessing
        with multiprocessing.get_context('fork').Pool(len(parts)) as pool:
            got = pool.map(_measure_part, parts)
    else:
        got = [_measure_part(p) for p in parts]
    out = np.full((max(n - 1, 0), len(boxes), 3), np.nan)
    size = None
    for lo, rows, size in got:
        if rows:
            out[lo:lo + len(rows)] = np.array(rows, np.float64).reshape(len(rows), len(boxes), 3)
    return out, size


def _corr(a, b):
    a, b = a - a.mean(), b - b.mean()
    den = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / den) if den > 0 else 0.0


def compare(measured, predicted, max_lag=3, floor=0.02):
    """Two series of moves, (n, 2) each: dx, dy from one picture to the next, as measured in the picture and as
    predicted. A row with a missing number is left out. Returns:
      corr      the correlation at lag 0 over both axes (the mean taken out of each), when either predicted axis
                moves above `floor` px: a motion across the predicted one counts against it
      agreement the same without leave for another size, 2 a.b / (a.a + b.b): 1 only for the same motion, of the
                same size, at the same time
      gain      measured / predicted by least squares at lag 0 (1: the same size of motion)
      left      rms of measured - predicted at lag 0, px a step (both axes together, nothing scaled)
      lag       the lag, in steps, at which the correlation is highest (positive: the picture comes later), with
                `lag_fine` between steps and `corr_at_lag`
      scale     measured / predicted by least squares at that lag (1: the same size of motion)
      rms_measured, rms_predicted, rms_left (what of the measured motion the scaled prediction does not explain)
    A prediction that does not move gives corr None: there is nothing to compare."""
    m, p = np.asarray(measured, np.float64).reshape(-1, 2), np.asarray(predicted, np.float64).reshape(-1, 2)
    n = min(len(m), len(p))
    m, p = m[:n], p[:n]

    def at(lag):
        a, b = (m[lag:], p[:n - lag]) if lag >= 0 else (m[:n + lag], p[-lag:])
        ok = np.isfinite(a).all(axis=1) & np.isfinite(b).all(axis=1)
        return a[ok], b[ok]
    a, b = at(0)
    res = dict(n=int(len(a)), corr=None, agreement=None, gain=None, left=None, lag=0, lag_fine=0.0, corr_at_lag=None, scale=None,
               rms_measured=float(np.sqrt((a ** 2).mean())) if len(a) else None, rms_predicted=float(np.sqrt((b ** 2).mean())) if len(b) else None,
               rms_left=None, axes={})
    if len(a) < 6:
        return res
    use = [k for k in (0, 1) if np.std(b[:, k]) >= floor]
    for k, ax in enumerate('xy'):
        res['axes'][ax] = dict(corr=_corr(a[:, k], b[:, k]) if k in use else None, rms_measured=float(np.std(a[:, k])), rms_predicted=float(np.std(b[:, k])))
    if not use:
        return res

    def joined(lag):
        a, b = at(lag)
        if len(a) < 6:
            return None, None
        # Motion on a predicted still axis is evidence too.
        return (a - a.mean(axis=0)).ravel(), (b - b.mean(axis=0)).ravel()
    ma, pb = joined(0)
    res['agreement'] = float(2 * (ma * pb).sum() / ((ma * ma).sum() + (pb * pb).sum()))
    res['gain'] = float((ma * pb).sum() / (pb * pb).sum()) if (pb * pb).sum() > 0 else None
    res['left'] = float(np.sqrt(((ma - pb) ** 2).reshape(-1, 2).sum(axis=1).mean()))
    cs = {}
    for lag in range(-int(max_lag), int(max_lag) + 1):
        ja, jb = joined(lag)
        if ja is not None:
            cs[lag] = _corr(ja, jb)
    best = max(cs, key=lambda k: (cs[k], -abs(k)))
    fine = float(best)
    if best - 1 in cs and best + 1 in cs:
        den = cs[best - 1] - 2 * cs[best] + cs[best + 1]
        fine = best + (0.5 * (cs[best - 1] - cs[best + 1]) / den if den < 0 else 0.0)
    ja, jb = joined(best)
    scale = float((ja * jb).sum() / (jb * jb).sum()) if (jb * jb).sum() > 0 else None
    res.update(corr=cs.get(0), lag=int(best), lag_fine=float(fine), corr_at_lag=cs[best], scale=scale,
               rms_left=float(np.sqrt(((ja - (scale or 0.0) * jb) ** 2).mean())))
    return res


def added(measured, data, file, floor=0.02):
    """What the file's path adds to the data's from frame to frame, and how much of that the picture shows. All three
    are series of moves, (n, 2). None where the two paths are one (they differ by less than `floor` px rms) or too
    little is known. Else rms (of file - data, px a step, both axes together, the mean taken out), data (the same
    of the data's own moves), shown (the share of the addition that is in the picture: least squares of picture -
    data on file - data; 1 = all of it) and corr (of those two)."""
    m, d, f = (np.asarray(x, np.float64).reshape(-1, 2) for x in (measured, data, file))
    n = min(len(m), len(d), len(f))
    ok = np.isfinite(m[:n]).all(axis=1) & np.isfinite(d[:n]).all(axis=1) & np.isfinite(f[:n]).all(axis=1)
    if ok.sum() < 6:
        return None
    m, d, f = m[:n][ok], d[:n][ok], f[:n][ok]
    e, r, d = f - d, m - d, d - d.mean(axis=0)
    e, r = e - e.mean(axis=0), r - r.mean(axis=0)
    rms = float(np.sqrt((e ** 2).sum(axis=1).mean()))
    if rms < floor:
        return None
    return dict(rms=rms, data=float(np.sqrt((d ** 2).sum(axis=1).mean())), shown=float((r * e).sum() / (e * e).sum()), corr=_corr(r.ravel(), e.ravel()))


def spans(frames):
    """Frame numbers as the stretches they form: [[first, last], ...]."""
    out = []
    for f in sorted(int(x) for x in frames):
        if out and f == out[-1][1] + 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    return out


def _fast(steps, window=25):
    """What of a series of steps is faster than a move: each step less what the `window` steps around it give for
    it, by their median (a move that starts or stops at once leaves nothing) or by a parabola through them (a move
    that speeds up or slows down leaves nothing), whichever comes nearer. A tremble stays nearly whole; with a
    window of one second, what is slower than about half a hertz counts as a move."""
    x = np.asarray(steps, np.float64)
    out, h, n = np.full(x.shape, np.nan), window // 2, len(x)
    for i in range(n):
        lo, hi = max(0, i - h), min(n, i + h + 1)
        seg = x[lo:hi]
        ok = np.isfinite(seg).all(axis=1)
        if ok.sum() < 5 or not np.isfinite(x[i]).all():
            continue
        a = x[i] - np.median(seg[ok], axis=0)
        b = x[i] - np.linalg.lstsq(np.vander((np.arange(lo, hi)[ok] - i).astype(np.float64), 3), seg[ok], rcond=None)[0][-1]
        out[i] = a if (a ** 2).sum() <= (b ** 2).sum() else b
    return out


def _rms2(x):
    x = np.asarray(x, np.float64)
    x = x[np.isfinite(x).all(axis=1)]
    return float(np.sqrt((x ** 2).sum(axis=1).mean())) if len(x) else None


def camera_alone(track):
    """Is the camera of the saved file moved by the data alone? kit/prooftrack.py follows 25 points that stand still
    far away, the camera's place and, where the track has it, how the camera is turned (`turn`: a roll about the
    line of sight leaves the middle of the far points where it is), twice: as the file has them and as the bound
    channels alone give them. Their
    steps from frame to frame are compared, without any picture: what the file has beyond the data (`left`, the
    fast part of the difference: a steady move beside the data is not counted) against what the data gives itself.
    More than CAM_SHARE of the data's own fast motion (and more than CAM_FLOOR of the frame's width, or CAM_PLACE
    metres, or CAM_FLOOR radians of turning): something that is not a bound channel turns or carries the camera. That is against a contract whose
    data block says no_noise true (the default); with "bound" or false it is said and not held against the shot.
    None where the track has no camera part."""
    cam = track.get('camera')
    if not isinstance(cam, dict):
        return None
    wide = float(track['size'][0])
    window = 2 * int(round(float(track.get('fps') or 24.0) / 2)) + 1          # about one second of steps
    apart = np.diff(np.asarray(track['frames'], np.float64)) != 1      # blocks of frames of a long shot: no step across a gap

    def steps(key, what, dim):
        a = np.array([[np.nan] * dim if q is None else q for q in cam[key][what]], np.float64).reshape(-1, dim)
        if what == 'turn':                                 # the turn from one frame to the next, as its rotation less the one that turns nothing:
            r = a.reshape(-1, 3, 3)                        # the length of these nine numbers is 2 sin(angle / 2), the angle in radians where it is small
            d = ((r[:-1].transpose(0, 2, 1) @ r[1:] - np.eye(3)) / np.sqrt(2.0)).reshape(-1, 9)
        else:
            d = a[1:] - a[:-1]
        d[apart[:len(d)]] = np.nan
        return d
    out = dict(n=0, ok=None, no_noise=track.get('no_noise', True))
    worst = 0.0
    measures = [('far', 2, CAM_FLOOR * wide, 'px'), ('place', 3, CAM_PLACE, 'm')]
    if all(isinstance(cam.get(key), dict) and cam[key].get('turn') for key in ('file', 'data')):      # a track made before the tracker wrote it has none
        measures.append(('turn', 9, CAM_FLOOR, 'rad'))
    for what, dim, floor, unit in measures:
        f, d = steps('file', what, dim), steps('data', what, dim)
        n = int((np.isfinite(f).all(axis=1) & np.isfinite(d).all(axis=1)).sum())
        gap = f - d
        row = dict(unit=unit, n=n, file=_rms2(f), data=_rms2(d), gap=_rms2(gap), left=_rms2(_fast(gap, window)), data_fast=_rms2(_fast(d, window)))
        row['may'] = max(floor, CAM_SHARE * (row['data_fast'] or 0.0))
        row['over'] = bool(n >= 6 and row['left'] is not None and row['left'] > row['may'])
        if n >= 6 and row['left'] is not None:
            worst = max(worst, row['left'] / row['may'])
        out[what] = row
        out['n'] = max(out['n'], n)
    over = [w for w, _, _, _ in measures if out[w]['over']]
    out['times'] = worst
    if out['n'] < 6:
        out.update(verdict='nothing to compare', says='The camera by itself: too few frames have a place from the data to compare.')
        return out
    f, pl = out['far'], out['place']
    numbers = ('between frames the file turns it by %s px and the data alone by %s px; of the difference %s px is faster than a move (%s px may be). '
               'Its place: %s m a frame in the file, %s m from the data alone, %s m of the difference is fast (%s m may be)' % (
                   num(f['file'], 3), num(f['data'], 3), num(f['left'], 3), num(f['may'], 3), num(pl['file'], 3), num(pl['data'], 3), num(pl['left'], 3), num(pl['may'], 3)))
    if 'turn' in out:
        tn = out['turn']
        numbers += ('. Its turn, a roll about the line of sight included: %s rad a frame in the file, %s rad from the data alone, %s rad of the '
                    'difference is fast (%s rad may be)' % (num(tn['file'], 3), num(tn['data'], 3), num(tn['left'], 3), num(tn['may'], 3)))
    steady = [w for w, _, _, _ in measures if out[w]['n'] >= 6 and (out[w]['gap'] or 0.0) > out[w]['may']]
    if not over and steady:                                # no tremble, but not the data alone either: said, for a reader
        out.update(verdict='moved by the data and by a steady move beside it',
                   says='The camera by itself: nothing faster than a move is added to the data, but the file moves it steadily beside the '
                        'data (a pan or a travel that no channel gives; the whole difference is %s px and %s m a frame): %s.' % (
                            num(f['gap'], 3), num(pl['gap'], 3), numbers))
    elif not over:
        out.update(verdict='moved by the data alone', says='The camera by itself is moved by the data alone: %s.' % numbers)
    elif out['no_noise'] is True:
        out.update(ok=False, verdict='moved by something else',
                   says='THE CAMERA IS MOVED BY SOMETHING THAT IS NOT THE DATA (%.1f times what may be): %s. A bound channel does not do this: '
                        'a key, a constraint or a parent of the camera does.' % (worst, numbers))
    else:
        out.update(verdict='moved by something else as well',
                   says='The camera is moved by something beside the data as well, which this contract allows (no_noise: %s): %s.' % (
                       json.dumps(out['no_noise']), numbers))
    return out


def camera_result(cam, shot=None):
    """The camera of a shot by itself as a result of its own: the saved file against the data alone, exact, with no
    picture and no lens in it. As expected: moved by the data alone. Not as expected: something else turns or
    carries it where the contract says no_noise. A report: the contract leaves the camera free, or the file moves
    it steadily beside the data (no tremble, but not the data alone). No verdict where too few frames have a
    place from the data."""
    names = dict(far='points far away on the screen, px a frame', place='the camera\'s place, m a frame',
                 turn='the camera\'s turn with its roll, rad a frame')
    rows = [dict(what=names[w], **{k: cam[w].get(k) for k in ('n', 'file', 'data', 'gap', 'left', 'may')}) for w in names if isinstance(cam.get(w), dict)]
    ok = True if cam.get('verdict') == 'moved by the data alone' else cam.get('ok')
    return dict(kind='camera', title='The camera against the data%s' % (': ' + str(shot) if shot else ''), shot=shot, ok=ok, verdict=cam.get('verdict'),
                open=cam.get('verdict') == 'nothing to compare', times=cam.get('times'), says=cam.get('says'), rows=rows,
                table=dict(cols=[('what', 'what'), ('n', 'steps'), ('file', 'in the file'), ('data', 'from the data alone'), ('gap', 'difference'),
                                 ('left', 'of it faster than a move'), ('may', 'may be')], rows=rows))


def picture(pictures, track, width=960, jobs=None, ffmpeg=None, max_lag=3, name=None, keep=True):
    """Does the picture move as the data says? pictures: {frame number: file}, rendered frames of the shot that
    follow each other (the farm's frames, or a burst; a reel of every 24th frame shows nothing of a movement that
    turns several times a second, so frames that are not neighbours are not compared at all); track: what
    kit/prooftrack.py wrote for the same shot: for each region of
    the frame the path on the screen that the data predicts (`data`: only the bound channels move, everything
    else is held) and the path the saved file gives (`file`: everything in it moves).

    In each region the move of the picture from frame to frame is measured (shift) and compared with both paths
    (compare), on both axes, at the frames' own moments and at the data's own size. Verdict per region, the first
    that applies:
      nothing to compare        neither path moves here by 0.02 px a frame
      moved, and not by the data  (below)
      moved by something else   the file's path is not the data's here (they differ by ADDED, a tenth, of the
                                data's own motion or more), or the picture agrees with the file and not with the
                                data: the file moves this region with something that is not a bound channel (a
                                tremble on top of the data shows this way, however small against it; so does
                                anything a session animated by hand)
      the data's motion at another time   the picture agrees with the data once it is moved by LATE (half a frame)
                                or more, and clearly better than where it is: the picture is early or late
      the data's motion at another size   the same motion (correlation of SAME, 0.9, or more) but not of the
                                data's size: outside GAIN (0.9 to 1.1 times)
      goes with the data        agreement at lag 0 of SAME (0.9) or more, at the data's size. No more is said: a
                                picture shows that two motions are alike, not that nothing was added
      follows in part           less than that, and a correlation of PARTLY (0.5) or more once the best lag and
                                size are allowed: not confirmed (a motion that neither path gives, of about half
                                the data's own or more, ends here or below)
      moved, and not by the data  the data moves nothing in this region and the file does (a camera or a thing
                                that no channel leads): a report, since the data claims nothing here
      does not follow           it follows neither: the region changes in a way a shift does not describe (things
                                cross it, it turns, it blurs), or the measurement failed; no evidence either way
    The shot: not as expected when a region is; as expected when at least half of the regions that the data moves
    follow it; else no verdict (too little of what the data moves could be confirmed), and the result carries
    `open`: a verdict was due and could not be given, which the report says as loudly as a failure.

    The camera is compared by itself as well, without the picture (camera_alone: the file against the data alone,
    exact): a camera that something else turns or carries makes the whole result False, whatever the regions say.
    Where the track says the lens bends lines (`lens: bent`) the regions are not judged (`not_checked`): they
    were predicted through a plain lens, and the camera's comparison stands alone."""
    frames = [int(f) for f in track['frames']]
    pic = {int(k): v for k, v in pictures.items()}
    have = [f for f in frames if f in pic]
    res = dict(kind='picture', name=name or track.get('shot') or 'shot', title='The picture against the data%s' % (': ' + str(track['shot']) if track.get('shot') else ''),
               shot=track.get('shot'), channels=track.get('channels'), frames=len(have), rows=[], ok=None)
    pairs = [i for i in range(len(have) - 1) if have[i + 1] - have[i] == 1]
    step = 1
    cam = camera_alone(track)                              # the camera by itself, the file against the data alone: exact, no picture in it
    if cam:
        res['camera'] = cam
    bent = track.get('lens') == 'bent'
    if len(pairs) < 8:
        res.update(ok=False if cam and cam['ok'] is False else None, open=not (cam and cam['ok'] is False), says=(('' if not cam else cam['says'] + ' ') +
                                 '%d rendered frames of the %d the prediction covers were found, %d of them neighbours: too few to compare. '
                                  'Motion is measured between frames that follow each other; frames further apart (a sampled reel) are not used.'
                                  % (len(have), len(frames), len(pairs))))
        return _keep(res, keep)
    moves, size = measure([pic[f] for f in have], [r['box'] for r in track['regions']], width, jobs, ffmpeg)
    k = size[0] / float(track['size'][0])                  # the pictures as read are smaller than the frame the paths are counted in
    where = {f: i for i, f in enumerate(frames)}
    slots = have[pairs[-1]] - have[pairs[0]] + 1           # a pair's place on an even grid of frames: a gap in the frames stays a gap
    res.update(step=step, pairs=len(pairs), size=list(size))
    for ri, reg in enumerate(track['regions']):
        meas = np.full((slots, 2), np.nan)
        pred = {key: np.full((slots, 2), np.nan) for key in ('data', 'file')}
        for i in pairs:
            s = have[i] - have[pairs[0]]
            meas[s] = moves[i, ri, :2]
            for key in pred:
                p0, p1 = reg[key][where[have[i]]], reg[key][where[have[i + 1]]]
                if p0 is not None and p1 is not None:
                    pred[key][s] = (np.array(p1, np.float64) - np.array(p0, np.float64)) * k
        cd, cf = compare(meas, pred['data'], max_lag), compare(meas, pred['file'], max_lag)
        add = added(meas, pred['data'], pred['file'])
        peak = float(np.nanmedian(moves[pairs, ri, 2])) if pairs else 0.0
        a, af, gain, late = cd.get('agreement'), cf.get('agreement'), cd.get('gain'), cd.get('lag_fine') or 0.0
        if a is None and af is None:
            verdict, ok = 'nothing to compare', None
        elif a is None:                                    # the data moves nothing here: a camera or a thing it does not lead; said, not held against the film
            verdict, ok = ('moved, and not by the data', None) if af >= FOLLOWS else ('does not follow', None)
        elif (add and add['rms'] >= ADDED * add['data']) or (af is not None and af >= FOLLOWS > a):
            verdict, ok = 'moved by something else', False
        elif cd['corr_at_lag'] >= FOLLOWS and abs(late) >= LATE and (a < FOLLOWS or cd['corr_at_lag'] - cd['corr'] >= 0.02):
            verdict, ok = "the data's motion at another time", False
        elif cd['corr'] >= SAME and not GAIN[0] <= gain <= GAIN[1]:
            verdict, ok = "the data's motion at another size", False
        elif a >= SAME and GAIN[0] <= gain <= GAIN[1]:
            verdict, ok = 'goes with the data', True
        elif cd['corr_at_lag'] >= PARTLY:
            verdict, ok = 'follows in part', None
        else:
            verdict, ok = 'does not follow', None
        things = reg.get('things') or {}
        res['rows'].append(dict(region=ri + 1, box=[round(float(v), 3) for v in reg['box']], what=reg.get('what') or '',
                                things=', '.join(sorted(things, key=lambda k: -things[k]))[:60],
                                peak=peak, corr=cd.get('corr'), agreement=a, gain=gain, corr_at_lag=cd.get('corr_at_lag'),
                                lag=cd.get('lag_fine'), lag_frames=None if cd.get('lag_fine') is None else cd['lag_fine'] * step,
                                scale=cd.get('scale'), corr_file=cf.get('corr'), agreement_file=af, added=add and add['rms'], shown=add and add['shown'],
                                rms_measured=cd.get('rms_measured'), rms_predicted=cd.get('rms_predicted'),
                                rms_left=cd.get('left'), verdict=verdict, ok=ok, _meas=meas, _pred=pred['data']))
    rows = res['rows']
    led = [r for r in rows if r['agreement'] is not None]  # the regions in which the data moves the picture
    yes, other = [r for r in rows if r['ok']], [r for r in rows if r['ok'] is False]
    part = [r for r in rows if r['verdict'] == 'follows in part']
    free = [r for r in rows if r['verdict'] == 'moved, and not by the data']
    res['ok'] = False if other else True if yes and 2 * len(yes) >= len(led) else None
    res['led'] = len(led)
    if bent:                                               # the regions were predicted through a plain lens: where they are and how large their motion is are not right
        for r in rows:
            r['ok'] = None
        res.update(ok=None, not_checked=True)
    if cam and cam['ok'] is False:                         # whatever the regions say: something that is not the data moves the camera
        res['ok'] = False
    res['open'] = res['ok'] is None and not bent           # a led shot is owed a verdict on its picture, and none could be given
    res['table'] = dict(cols=[('region', 'region'), ('what', 'region of'), ('things', 'what is there'), ('agreement', 'agreement with the data'),
                              ('corr', 'correlation'), ('gain', 'size (1 = the data\'s)'), ('lag_frames', 'lag, frames'),
                              ('added', 'the file adds, px a step'), ('shown', 'of it in the picture'), ('agreement_file', 'agreement with the file'),
                              ('rms_measured', 'measured, px a step'), ('rms_predicted', 'predicted'), ('rms_left', 'left over'), ('peak', 'alike after the move'),
                              ('verdict', 'verdict')], rows=rows)
    wrong = {}
    for r in other:
        wrong.setdefault(r['verdict'], []).append(r)
    told = lambda v, rs: ('%d are moved by something else (the file adds %s px a step to the data\'s %s)' % (
        len(rs), num(max((r['added'] or 0) for r in rs), 3), num(max((r['rms_predicted'] or 0) for r in rs), 3)) if v == 'moved by something else' else
        '%d show the data\'s motion at another time (%s frames)' % (len(rs), '; '.join(num(r['lag_frames'], 2) for r in rs[:4])) if v.endswith('time') else
        '%d show the data\'s motion at another size (%s times)' % (len(rs), '; '.join(num(r['gain'], 3) for r in rs[:4])))
    rest = len(rows) - len(yes) - len(other) - len(part) - len(free)
    res['says'] = ('%d pairs of neighbouring frames, %d regions, the data moves the picture in %d of them: %d go with the data%s%s%s%s%s.%s A region that '
                   'follows the file and not the data is moved by something the channels do not give.' % (
                       len(pairs), len(rows), len(led), len(yes),
                       ' (agreement %s, lag %s frames, size %s)' % ('; '.join(num(r['agreement'], 3) for r in yes[:4]), '; '.join(num(r['lag_frames'], 2) for r in yes[:4]),
                                                                  '; '.join(num(r['gain'], 3) for r in yes[:4])) if yes else '',
                       ', %d follow it in part (best correlation %s)' % (len(part), '; '.join(num(r['corr_at_lag'], 2) for r in part[:4])) if part else '',
                       ''.join(', ' + told(v, rs) for v, rs in wrong.items()),
                       ', %d move as the file says where the data moves nothing (a camera or a thing that no channel leads)' % len(free) if free else '',
                       ', %d give no evidence either way' % rest if rest else '',
                       '' if res['ok'] is not None or not led else ' Fewer than half of the regions the data moves could be confirmed: no verdict for the shot.'))
    res['says'] += (' "Goes with the data" is all a picture can say: alike in time and size to within what the measurement holds; that nothing was '
                    'added is said by the camera compared by itself and by the file\'s paths, not by the picture.')
    if bent:
        res['says'] = ('The picture part was NOT CHECKED: the lens of this camera bends lines and the regions are predicted through a plain lens, so where a '
                       'region is and how large its motion is are not right (the table is for a reader). The camera compared by itself stands alone.')
    if cam:
        res['says'] = cam['says'] + ' ' + res['says']
    res['_plots'] = []
    for r in (yes[:2] + other[:2]) or rows[:2]:                # the axis along which more happens
        moves_ = [max(float(np.nanstd(r['_pred'][:, ax])) if np.isfinite(r['_pred'][:, ax]).any() else 0.0,
                      float(np.nanstd(r['_meas'][:, ax])) if np.isfinite(r['_meas'][:, ax]).any() else 0.0) for ax in (0, 1)]
        ax = int(np.argmax(moves_))
        if moves_[ax] >= 0.02:
            lab = ('across', 'down')[ax]
            res['_plots'].append(('picture_r%d_%s' % (r['region'], lab), 'plot', dict(
                series=[dict(y=r['_pred'][:, ax], name='the data predicts'), dict(y=r['_meas'][:, ax], name='the picture')],
                title='Region %d, %s: %s' % (r['region'], lab, r['verdict']), xlabel='pairs of frames', ylabel='pixels a step')))
    return _keep(res, keep)


# ---------------------------------------------------------------- the character of the picture's motion
# Once a second: what is faster is the fast part of a motion (a tremble), the rest the slow part (a move). It is the
# split this package uses everywhere (the camera by itself, the step rates); no film gave it, and a caller may give another.
CUTOFF = 1.0


def octaves(cutoff, fps):
    """The bands of the table where the caller gives none: octaves from the cut-off up to half the pictures a
    second, the fastest swing a row of pictures can show (1-2, 2-4, 4-8 and above 8 at 24 or 30 pictures). They
    are taken from no film; a film that wants others states them (bands=[(lo, hi), ..., (lo, None)])."""
    out, lo = [], float(cutoff)
    while 2 * lo < float(fps) / 2.0:
        out.append((lo, 2 * lo))
        lo *= 2
    return tuple(out + [(lo, None)])


def _slow_fast(p, fps, cutoff):
    """One coordinate of a track as (slow, fast): the fitted line is taken out, then a plain transform without
    padding or window; what lies under `cutoff` a second is the slow part, the rest the fast part."""
    n = len(p)
    x = np.arange(n, dtype=np.float64)
    y = p - np.polyval(np.polyfit(x, p, 1), x)
    F = np.fft.rfft(y)
    F[np.fft.rfftfreq(n, 1.0 / fps) >= cutoff] = 0
    slow = np.fft.irfft(F, n)
    return slow, y - slow


def _kurtosis(v):
    m = v - v.mean()
    s2 = float((m ** 2).mean())
    return float((m ** 4).mean() / s2 ** 2) if s2 > 0 else None


def _autocorr(v, lag):
    """The likeness of a curve to itself `lag` frames later (-1..1); a lag between two frames by a straight line."""
    v = v - v.mean()
    d = float((v * v).sum())
    if d <= 0 or lag + 1 >= len(v):
        return None
    r = lambda k: float((v[:len(v) - k] * v[k:]).sum() / d)
    k = int(np.floor(lag))
    return r(k) * (1 - (lag - k)) + r(k + 1) * (lag - k)


def _axis(p, fps, cutoff, bands):
    """What one coordinate of a track (pixels, one value a frame) does: a dictionary of plain numbers. A coordinate
    that does not move at all has sizes of nothing and no shares, likeness or kurtosis."""
    if float(np.ptp(p)) < 1e-9:
        return dict(fast_rms=0.0, fast_p99=0.0, fast_max=0.0, share=[None] * len(bands), strongest_hz=None, autocorr_0p1=None, autocorr_0p2=None,
                    kurtosis=None, slow_rms=0.0, slow_range=0.0, range=0.0, step_rms=0.0, step_max=0.0)
    slow, fast = _slow_fast(p, fps, cutoff)
    steps = np.diff(p)
    P = np.abs(np.fft.rfft(fast * np.hanning(len(fast)))) ** 2
    f = np.fft.rfftfreq(len(fast), 1.0 / fps)
    total = float(P[f >= cutoff].sum())
    share = [float(P[(f >= lo) & ((f < hi) if hi else True)].sum() / total) if total > 0 else None for lo, hi in bands]
    top = float(f[int(np.argmax(np.where(f >= cutoff, P, 0)))]) if total > 0 else None
    return dict(fast_rms=float(np.sqrt((fast ** 2).mean())), fast_p99=float(np.percentile(np.abs(fast), 99)), fast_max=float(np.abs(fast).max()),
                share=share, strongest_hz=top, autocorr_0p1=_autocorr(fast, 0.1 * fps), autocorr_0p2=_autocorr(fast, 0.2 * fps),
                kurtosis=_kurtosis(fast), slow_rms=float(np.sqrt((slow ** 2).mean())), slow_range=float(slow.max() - slow.min()),
                range=float((slow + fast).max() - (slow + fast).min()), step_rms=float(np.sqrt((steps ** 2).mean())), step_max=float(np.abs(steps).max()))


def band_names(bands):
    return ['%s to %s' % (num(lo), num(hi)) if hi else 'above %s' % num(lo) for lo, hi in bands]


def resample_track(track, fps, to_fps):
    """The same track at another number of pictures a second: a film at 24 is compared with one at 30 after both
    are brought to one rate, before any difference is taken. The places between two frames are those of the
    smoothest curve through all of them (its transform, read at the new moments), not a straight line from frame
    to frame: a straight line takes several per cent off a swing of a few times a second."""
    track = np.asarray(track, np.float64)
    n = len(track)
    m = int(np.floor((n - 1) * float(to_fps) / float(fps) + 1e-9)) + 1
    pos = np.arange(m) * float(fps) / float(to_fps)        # the new moments, counted in old frames
    ramp = lambda x: track[0] + np.outer(x / (n - 1.0), track[-1] - track[0])      # taken out first, so that the ends meet
    F = np.fft.rfft(track - ramp(np.arange(n, dtype=np.float64)), axis=0) / n
    k = np.arange(len(F))
    w = np.full(len(F), 2.0)
    w[0] = 1.0
    if n % 2 == 0:
        w[-1] = 1.0
    out = np.empty((m, track.shape[1]))
    for a in range(0, m, 512):                             # in parts: a long take would make a large table
        E = np.exp(2j * np.pi * np.outer(pos[a:a + 512], k) / n) * w
        out[a:a + 512] = (E @ F).real
    return out + ramp(pos)


def character(track, fps, cutoff=CUTOFF, height=None, name=None, steps=False, bands=None, keep=True):
    """How a point of the picture moves, as a viewer's eye judges it. track: (N, 2) places of the point in pixels,
    one row a frame, across (to the right) and down; steps=True: (N, 2) steps from one frame to the next instead.
    The track may be predicted (camera_track: from the data through the camera, before anything is rendered) or
    measured on frames (the tracker here). height: the lines of the picture, to give sizes as shares of it too.

    The table, across and up-down: the swing faster than `cutoff` a second as RMS, 99th percentile and largest;
    the share of its power in bands (`bands`: [(lo, hi), ..., (lo, None)] a second; default: octaves from the
    cut-off up to half the pictures a second); its strongest frequency; its likeness to itself after 0.1 and 0.2 s (a
    swing that rings shows a negative value after half its period and a positive one after a whole); kurtosis
    (3 for an even tremble, more where single hits stand out); the range of the slow part and of all of it;
    the step from frame to frame; and the swing, the lowest band and the kurtosis for each half of the take
    (one event can make a figure of the whole). Beside the table: the line the motion lies along, how far the
    two coordinates go together, the largest single step and when.

    A description, not a verdict: `ok` is None and nothing in the proof passes or fails on it. Under two periods
    of the cut-off (2 s) nothing is said."""
    p = np.asarray(track, np.float64)
    if p.ndim != 2 or p.shape[1] != 2:
        raise ValueError('a track is (N, 2): across and down, one row a frame; got %s' % (p.shape,))
    if steps:
        p = np.vstack([np.zeros((1, 2)), np.cumsum(p, axis=0)])
    fps = float(fps)
    bands = tuple((float(lo), None if hi is None else float(hi)) for lo, hi in bands) if bands else octaves(cutoff, fps)
    res = dict(kind='character', name=name or 'a point', title='The character of the motion in the picture: %s' % (name or 'a point'), ok=None,
               fps=fps, frames=len(p), seconds=len(p) / fps, cutoff=float(cutoff), height=height, bands=band_names(bands), rows=[])
    if len(p) < 2 * fps / cutoff + 2 or not np.isfinite(p).all():
        res['says'] = ('Nothing is said: the track has %d frames%s; a swing slower than %s a second cannot be told from a faster one in less than %.1f s.'
                       % (len(p), '' if np.isfinite(p).all() else ' and gaps', num(cutoff), 2 / cutoff))
        return _keep(res, keep)
    ax = [_axis(p[:, i], fps, cutoff, bands) for i in (0, 1)]
    st = np.diff(p, axis=0)
    fast = np.stack([_slow_fast(p[:, i], fps, cutoff)[1] for i in (0, 1)], axis=1)
    cov = np.cov(fast.T)
    w, v = np.linalg.eigh(cov)
    main = v[:, int(np.argmax(w))]
    off = round(float(np.degrees(np.arctan2(abs(main[0]), abs(main[1])))), 6)     # 0: straight up and down; 90: straight across
    cs = float(np.corrcoef(st[:, 0], st[:, 1])[0, 1]) if st[:, 0].std() > 0 and st[:, 1].std() > 0 else None
    big = int(np.argmax(np.hypot(st[:, 0], st[:, 1])))
    half = len(p) // 2
    halves = [[_axis(q[:, i], fps, cutoff, bands) for i in (0, 1)] for q in (p[:half], p[half:])] if half >= 2 * fps / cutoff + 2 else None
    res.update(across=ax[0], updown=ax[1], direction_deg=off, corr_steps=cs, one_line=float(w.max() / w.sum()) if w.sum() > 0 else None,
               slant=None if cs is None or abs(cs) < 0.2 else ('up goes with right' if cs < 0 else 'up goes with left'),
               largest_step=dict(px=float(np.hypot(*st[big])), at_s=(big + 1) / fps, across=float(st[big, 0]), down=float(st[big, 1])),
               halves=None if halves is None else [dict(across=h[0], updown=h[1]) for h in halves])

    def row(what, key, unit='px', pick=None, of=ax):
        get = pick or (lambda a: a[key])
        res['rows'].append(dict(measure=what, across=get(of[0]), updown=get(of[1]), unit=unit))
    row('swing faster than %s a second, RMS' % num(cutoff), 'fast_rms')
    row('swing, 99th percentile', 'fast_p99')
    row('swing, largest', 'fast_max')
    if height:
        row('swing, RMS, share of the picture height', None, '%', lambda a: 100.0 * a['fast_rms'] / float(height))
    for i, b in enumerate(res['bands']):
        row('share of the swing\'s power, %s a second' % b, None, '%', lambda a, i=i: None if a['share'][i] is None else 100.0 * a['share'][i])
    row('strongest frequency', 'strongest_hz', 'a second')
    row('likeness to itself after 0.1 s', 'autocorr_0p1', '')
    row('likeness to itself after 0.2 s', 'autocorr_0p2', '')
    row('kurtosis of the swing', 'kurtosis', '')
    row('slow part, range', 'slow_range')
    row('all of it, range', 'range')
    row('step between two frames, RMS', 'step_rms')
    row('step between two frames, largest', 'step_max')
    for k, h in enumerate(halves or []):
        which = ('first', 'second')[k]
        row('%s half: swing, RMS' % which, 'fast_rms', of=h)
        row('%s half: share of power, %s a second' % (which, res['bands'][0]), None, '%', lambda a: None if a['share'][0] is None else 100.0 * a['share'][0], of=h)
        row('%s half: kurtosis' % which, 'kurtosis', '', of=h)
    res['table'] = dict(cols=[('measure', 'measure'), ('across', 'across'), ('updown', 'up-down'), ('unit', 'unit')], rows=res['rows'])
    lead = 1 if ax[1]['fast_rms'] >= ax[0]['fast_rms'] else 0                    # the coordinate in which more happens speaks in the sentence
    way, a = ('across', 'up-down')[lead], ax[lead]
    most = int(np.argmax([s or 0 for s in a['share']]))
    res['says'] = ('%d frames at %s a second (%.1f s). Faster than %s a second the point swings %s px RMS up-down and %s across%s; most of the %s '
                   'power (%.0f %%) lies at %s a second. Its line lies %.0f degrees off the vertical%s, and %.0f %% of the swing is along it. After 0.1 s the '
                   '%s swing is like itself by %s, after 0.2 s by %s; kurtosis %s. The slow part stays within %s px up-down and %s across. Largest '
                   'step between two frames: %s px at %.2f s. This describes a motion; the proof does not judge by it.' % (
                       len(p), num(fps), len(p) / fps, num(cutoff), num(ax[1]['fast_rms'], 3), num(ax[0]['fast_rms'], 3),
                       ' (%.2f %% and %.2f %% of the picture height)' % (100 * ax[1]['fast_rms'] / height, 100 * ax[0]['fast_rms'] / height) if height else '',
                       way, 100 * (a['share'][most] or 0), res['bands'][most], off, ' (%s)' % res['slant'] if res['slant'] else '',
                       100 * (res['one_line'] or 0), way, num(a['autocorr_0p1'], 2), num(a['autocorr_0p2'], 2), num(a['kurtosis'], 3),
                       num(ax[1]['slow_range'], 3), num(ax[0]['slow_range'], 3), num(res['largest_step']['px'], 3), res['largest_step']['at_s']))
    t = np.arange(len(p)) / fps
    res['_plots'] = [('character_%s' % re.sub(r'[^A-Za-z0-9]+', '_', res['name'])[:24], 'plot', dict(
        series=[dict(x=t, y=fast[:, 1], name='up-down (down is positive)'), dict(x=t, y=fast[:, 0], name='across')],
        title='The swing faster than %s a second: %s' % (num(cutoff), res['name']), xlabel='seconds', ylabel='pixels'))]
    return _keep(res, keep)


def _apart(a, b, kind):
    """Plain words on two numbers of one measure. kind: size (a ratio counts), share (points count), plain (the difference)."""
    if a is None or b is None:
        return 'one of the two has no value'
    if kind == 'size':
        if max(abs(a), abs(b)) < 1e-9:
            return 'both nothing'
        if abs(b) < 1e-9:
            return 'only the first has any'
        if abs(a) < 1e-9:
            return 'only the second has any'
        r = a / b
        return 'about the same' if 0.85 <= r <= 1.18 else 'the first is %s times the second' % num(r, 2)
    d = a - b
    if kind == 'share':
        return 'about the same' if abs(d) < 5 else 'the first has %s points %s' % (num(abs(d), 2), 'more' if d > 0 else 'fewer')
    return 'about the same' if abs(d) < 0.15 * max(1.0, abs(b)) else 'the first is %s by %s' % ('higher' if d > 0 else 'lower', num(abs(d), 2))


def compare_character(a, b, names=None, keep=True):
    """Two characters beside each other (the results of character()), with plain words on what differs. Sizes
    are compared as shares of the picture height where both give one (two films need not have the same number of
    lines), else in pixels. Never a pass or a fail: the other film is another film, on another day."""
    na, nb = names or (a.get('name') or 'the first', b.get('name') or 'the second')
    res = dict(kind='compare_character', name='%s / %s' % (na, nb), title='The motion in the picture: %s beside %s' % (na, nb), ok=None, rows=[],
               first=na, second=nb)
    if not a.get('rows') or not b.get('rows'):
        res['says'] = 'Nothing to set beside each other: %s.' % (a.get('says') if not a.get('rows') else b.get('says'))
        return _keep(res, keep)
    rel = bool(a.get('height') and b.get('height'))
    ka, kb = (100.0 / a['height'], 100.0 / b['height']) if rel else (1.0, 1.0)
    unit = '% of the height' if rel else 'px'
    notes = []

    def row(what, va, vb, kind, u):
        res['rows'].append(dict(measure=what, a=va, b=vb, unit=u, words=_apart(va, vb, kind)))
        return res['rows'][-1]
    same_rate = abs(a['fps'] - b['fps']) < 1e-6
    for axis, lab in (('updown', 'up-down'), ('across', 'across')):
        x, y = a[axis], b[axis]
        row('swing %s, RMS' % lab, x['fast_rms'] * ka, y['fast_rms'] * kb, 'size', unit)
        row('swing %s, 99th percentile' % lab, x['fast_p99'] * ka, y['fast_p99'] * kb, 'size', unit)
        for i, band in enumerate(a['bands']):
            if i < len(b['bands']) and band == b['bands'][i]:
                row('power %s, %s a second' % (lab, band), None if x['share'][i] is None else 100 * x['share'][i],
                    None if y['share'][i] is None else 100 * y['share'][i], 'share', '%')
        row('likeness to itself after 0.1 s, %s' % lab, x['autocorr_0p1'], y['autocorr_0p1'], 'plain', '')
        row('likeness to itself after 0.2 s, %s' % lab, x['autocorr_0p2'], y['autocorr_0p2'], 'plain', '')
        row('kurtosis, %s' % lab, x['kurtosis'], y['kurtosis'], 'plain', '')
        row('slow part %s, range' % lab, x['slow_range'] * ka, y['slow_range'] * kb, 'size', unit)
        if same_rate:
            row('largest step between two frames, %s' % lab, x['step_max'] * ka, y['step_max'] * kb, 'size', unit)
    row('line of the motion, degrees off the vertical', a['direction_deg'], b['direction_deg'], 'plain', 'degrees')
    row('across and up-down steps going together', a['corr_steps'], b['corr_steps'], 'plain', '')
    if not same_rate:
        notes.append('The two were sampled at %s and %s pictures a second: steps between frames are left out, and the bands above %s a second exist in one '
                     'only. Bring both to one rate first (resample_track, or sample the data at the other rate).' % (
                         num(a['fps']), num(b['fps']), num(min(a['fps'], b['fps']) / 2)))
    if abs(a['seconds'] - b['seconds']) > 0.25 * max(a['seconds'], b['seconds']):
        notes.append('One lasts %.1f s, the other %.1f s: ranges, the largest step and the kurtosis grow with the length, since one or two events make them.'
                     % (a['seconds'], b['seconds']))
    both = [r for r in res['rows'] if r['a'] is not None and r['b'] is not None]      # a measure one of the two lacks is neither the same nor different
    if len(both) < len(res['rows']):
        notes.append('%d more measures have no value in one of the two and are not counted.' % (len(res['rows']) - len(both)))
    differ = [r for r in both if r['words'] not in ('about the same', 'both nothing')]
    res['table'] = dict(cols=[('measure', 'measure'), ('a', na), ('b', nb), ('unit', 'unit'), ('words', 'in words')], rows=res['rows'])
    res['says'] = ('%s beside %s, %d measures: %d about the same, %d differ%s. %sTwo films differ; this says where, not which is right.' % (
        na, nb, len(both), len(both) - len(differ), len(differ),
        ' (%s)' % '; '.join('%s: %s' % (r['measure'], r['words']) for r in differ[:6]) if differ else '', ' '.join(notes) + ' ' if notes else ''))
    return _keep(res, keep)


def _rotations(pose):
    """The turn of every pose as a matrix (N, 3, 3). A pose is a place and XYZ Euler angles in radians as Blender
    has them (N, 6), or a place and a quaternion w x y z (N, 7)."""
    p = np.asarray(pose, np.float64)
    if p.shape[1] >= 7:
        q = p[:, 3:7] / np.linalg.norm(p[:, 3:7], axis=1)[:, None]
        w, x, y, z = q.T
        rows = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    else:
        ca, sa, cb, sb, cc, sc = np.cos(p[:, 3]), np.sin(p[:, 3]), np.cos(p[:, 4]), np.sin(p[:, 4]), np.cos(p[:, 5]), np.sin(p[:, 5])
        rows = [[cb * cc, sa * sb * cc - ca * sc, ca * sb * cc + sa * sc],
                [cb * sc, sa * sb * sc + ca * cc, ca * sb * sc - sa * cc],
                [-sb, sa * cb, ca * cb]]
    return np.stack([np.stack(r, axis=-1) for r in rows], axis=-2)


def camera_track(D, camera, fov, points=None, size=(1920, 1080), fps=24.0, frames=None, frames_before=0, seconds=None, rate=None, carrier=None,
                 rest='mean'):
    """Where points land in the picture of a camera whose pose is a channel of the data, with numpy alone: before
    anything is built or rendered. Returns {"fps", "size", "t", "points": [{"name", "track" (N, 2) pixels across
    and down, "at"}]}.

    camera: a pose channel (place, then XYZ Euler angles or a quaternion), the pose of a camera as Blender has
    one: it looks along its own -Z, +Y is up in the picture. fov: degrees the picture covers across.
    carrier: a pose channel of the thing the points are fixed to (a cabin, a deck, a table); then the camera's
    motion against that thing is what shows. Without it the points are fixed to the world.
    points: each (x, y, depth): the pixel where the point is seen when the camera is at rest and how far along
    the view it lies in metres ("far", or None: so far that only the camera's turning moves it); or
    ("at", X, Y, Z): the point's own coordinates in the carrier (or the world). Default: the middle, far.
    rest: `mean` (the middle pose of the window) or `first`.
    The window: frames=(a, b) of a shot with `frames_before` frames before it, or seconds=(a, b) of the scene's
    clock, or all the data; sampled `rate` times a second (default: fps), at instants, not over an open shutter."""
    D = load(D) if isinstance(D, (str, Path)) else D
    fps = float(fps)
    rate = float(rate or fps)
    if frames:
        a, b = float(telemetry.moment(frames[0], fps, frames_before)), float(telemetry.moment(frames[1], fps, frames_before))
    else:
        a, b = seconds or (float(D.t0), float(D.end))
    t = a + np.arange(int(np.floor((b - a) * rate + 1e-9)) + 1) / rate
    cam = np.asarray(D.at(camera, t), np.float64)
    if cam.ndim != 2 or cam.shape[1] < 6:
        raise ValueError('%s is not a pose channel (a place and three angles, or a place and a quaternion): its shape is %s' % (camera, cam.shape))
    R, T = _rotations(cam), cam[:, :3]
    if carrier:
        host = np.asarray(D.at(carrier, t), np.float64)
        Rc = _rotations(host)
        R, T = np.einsum('nji,njk->nik', Rc, R), np.einsum('nji,nj->ni', Rc, T - host[:, :3])
    if rest == 'first':
        R0, T0 = R[0], T[0]
    else:
        u, _, vt = np.linalg.svd(R.mean(axis=0))
        R0, T0 = u @ np.diag([1, 1, np.linalg.det(u @ vt)]) @ vt, T.mean(axis=0)
    W, H = float(size[0]), float(size[1])
    f = (W / 2.0) / np.tan(np.radians(float(fov)) / 2.0)
    out = dict(fps=rate, size=[int(W), int(H)], t=t, focal_px=float(f), points=[])
    for k, pt in enumerate(points or [(W / 2.0, H / 2.0, None)]):
        if isinstance(pt, dict):
            name, pt = pt.get('name'), pt.get('at') and ('at',) + tuple(pt['at']) or (pt['x'], pt['y'], pt.get('depth'))
        else:
            name = None
        if pt[0] == 'at':
            P, far = np.array(pt[1:4], np.float64), False
            name = name or 'the point at %s' % ', '.join(num(v) for v in P)
        else:
            x, y, d = float(pt[0]), float(pt[1]), pt[2]
            far = d is None or (isinstance(d, str) and d.strip().lower() in ('far', 'inf')) or (not isinstance(d, str) and not np.isfinite(float(d)))
            ray = np.array([(x - W / 2.0) / f, -(y - H / 2.0) / f, -1.0])
            P = R0 @ ray if far else R0 @ (ray * float(d)) + T0
            name = name or 'the point seen at %s, %s, %s' % (num(x), num(y), 'far' if far else '%s m' % num(float(d)))
        q = np.einsum('nji,nj->ni', R, (P[None, :] if far else P[None, :] - T))             # the point in the camera's own frame at every instant
        with np.errstate(divide='ignore', invalid='ignore'):
            px = np.stack([W / 2.0 + f * q[:, 0] / -q[:, 2], H / 2.0 - f * q[:, 1] / -q[:, 2]], axis=1)
        px[q[:, 2] >= 0] = np.nan                                                          # behind the camera
        out['points'].append(dict(name=name, track=px, far=bool(far)))
    return out


def reference_tracks(where, say=None):
    """The measured film of a reference pack, as tracks: [{"name", "track", "fps", "height", "file"}]. The pack
    keeps, under clip/measure/, one array shift_<region>.npy per tracked region: (N, 2) steps across and up-down
    from each frame to the next, in the tracker's own sign: place(frame i) - place(frame i + 1), down counted
    positive; and a file measure.json beside them that states `fps` and `height` of that film. Without that
    statement nothing is read (no rate is assumed for footage) and `say` is told.
    They are summed here into places across and down. `where`: the pack, its clip folder, the measure folder,
    or a run (its ref/)."""
    where = Path(where)
    for d in (where, where / 'measure', where / 'clip' / 'measure', where / 'ref' / 'clip' / 'measure'):
        files = sorted(d.glob('shift_*.npy')) if d.is_dir() else []
        if files:
            said = _json(d / 'measure.json') or {}
            if not said.get('fps') or not said.get('height'):
                if say:
                    say('the measured film in %s is not set beside: measure.json there does not state fps and height' % d)
                return []
            out = []
            for p in files:
                s = np.load(p, allow_pickle=False)
                if s.ndim == 2 and s.shape[1] == 2 and len(s) > 8:
                    out.append(dict(name=p.stem[6:].replace('_', ' '), file=str(p), fps=float(said['fps']),
                                    height=int(said['height']), track=np.vstack([np.zeros((1, 2)), -np.cumsum(s.astype(np.float64), axis=0)])))
            return out
    return []


def longest_run(steps):
    """The longest stretch of a list of steps without a gap: (first index, the steps of it)."""
    ok = np.isfinite(np.asarray(steps, np.float64)).all(axis=1)
    best, start = (0, 0), None
    for i, v in enumerate(list(ok) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start > best[1] - best[0]:
                best = (start, i)
            start = None
    return best[0], np.asarray(steps, np.float64)[best[0]:best[1]]


def picture_character(res, fps, shot=None, reference=None, cutoff=CUTOFF, bands=None, keep=True):
    """The character of a shot's motion from its picture check (picture / frames_check): for the region that
    follows the data best, the track the data predicts and the track measured on the frames, each described and
    the two set beside each other; and, where a measured reference film is given (reference_tracks), the measured
    track beside each of its regions at the reference's rate. Returns the list of results."""
    rows = [r for r in res.get('rows') or [] if r.get('corr') is not None and r.get('_meas') is not None]
    if not rows:
        return []
    r = max(rows, key=lambda r: r['corr'])
    i0, meas = longest_run(np.where(np.isfinite(r['_pred']), r['_meas'], np.nan))
    pred = np.asarray(r['_pred'], np.float64)[i0:i0 + len(meas)]
    height = (res.get('size') or [None, None])[1]
    rate = float(fps) / float(res.get('step') or 1)
    label = '%sregion %s (%s)' % ('%s, ' % shot if shot else '', r['region'], r.get('what') or 'grid')
    out = [character(pred, rate, cutoff=cutoff, bands=bands, height=height, name='%s, as the data predicts' % label, steps=True, keep=keep),
           character(meas, rate, cutoff=cutoff, bands=bands, height=height, name='%s, measured on the frames' % label, steps=True, keep=keep)]
    out.append(compare_character(out[0], out[1], names=('the data predicts', 'measured'), keep=keep))
    track = np.vstack([np.zeros((1, 2)), np.cumsum(meas, axis=0)])
    for ref in reference or []:
        mine = character(resample_track(track, rate, ref['fps']), ref['fps'], cutoff=cutoff, bands=bands, height=height,
                         name='%s, measured, at %s a second' % (label, num(ref['fps'])), keep=False)
        theirs = character(ref['track'], ref['fps'], cutoff=cutoff, bands=bands, height=ref['height'], name='the reference film, %s' % ref['name'], keep=keep)
        out += [theirs, compare_character(mine, theirs, names=('this shot', 'the reference film, %s' % ref['name']), keep=keep)]
    return out


def character_of_data(data, camera, fov, points=None, carrier=None, size=(1920, 1080), fps=24.0, frames=None, frames_before=0, seconds=None, rate=None,
                      reference=None, cutoff=CUTOFF, bands=None, keep=True):
    """The character of what a camera channel does to the picture, from the data alone (camera_track, then
    character for every point); with a reference (a pack or its measure folder) each point is also set beside
    the reference's regions, sampled at the reference's rate. Returns the list of results."""
    refs = reference_tracks(reference, say=lambda line: print(line, file=sys.stderr)) if reference else []
    out = []
    tr = camera_track(data, camera, fov, points, size=size, fps=fps, frames=frames, frames_before=frames_before, seconds=seconds, rate=rate, carrier=carrier)
    for p in tr['points']:
        out.append(character(p['track'], tr['fps'], cutoff=cutoff, bands=bands, height=size[1], name=p['name'], keep=keep))
    for ref in refs:
        theirs = character(ref['track'], ref['fps'], cutoff=cutoff, bands=bands, height=ref['height'], name='the reference film, %s' % ref['name'], keep=keep)
        out.append(theirs)
        at = camera_track(data, camera, fov, points, size=size, fps=fps, frames=frames, frames_before=frames_before, seconds=seconds, rate=ref['fps'],
                          carrier=carrier)
        for p in at['points']:
            mine = character(p['track'], ref['fps'], cutoff=cutoff, bands=bands, height=size[1], name=p['name'], keep=False)
            out.append(compare_character(mine, theirs, names=(p['name'], theirs['name']), keep=keep))
    return out


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def bytes_used(data, program=None, names=()):
    """The SHA-256 of the files a proof reads, by the names a scene pins them under: data/channels.npz,
    data/events.jsonl, data/META.json and the program; and of every other file the pin names (`names`: what
    another package keeps beside the data travels under the same pin), counted from the folder above the data."""
    out = {}
    for name in PINNED:
        p = Path(data) / name.split('/', 1)[1] if data else None
        if p and p.is_file():
            out[name] = digest(p)
    if program and Path(program).is_file():
        out[Path(program).name] = digest(program)
    for name in names or ():
        p = Path(data).parent / str(name) if data else None
        if p and name not in out and '..' not in Path(str(name)).parts and not os.path.isabs(str(name)) and p.is_file():
            out[str(name)] = digest(p)
    return out


def pinned(run):
    """Only the chosen version counts. A broken choice cannot fall back to another candidate."""
    for rel in ('data/choice.json', 'stage/2-build.json', 'stage/1-solo.json'):
        path = Path(run) / rel
        if not path.is_file():
            continue
        record = _json(path)
        if rel != 'data/choice.json':
            record = record.get('data') if isinstance(record, dict) else None
            if record is None:
                continue
        pin = record.get('pin') if isinstance(record, dict) else None
        return dict(map=pin if isinstance(pin, dict) else {}, record=rel)
    return None


def locate(where, shot=None):
    """What belongs to one shot, found in a run folder or in the folder of a locked version: {"shot", "blend",
    "lock" (the folder the version was locked in), "contract", "data", "program", "pictures": {frame: file},
    "kind", "film", "film_start", "frames", "frames_before", "fps", "note"}.

    Pictures are frames that follow each other, or none: a run with a farm gives the farm's frames of the shot
    (kind `farm`); else a burst a lock left (check/burst_fNNN.png: `burst`); else a reel that holds every frame
    (`reel`). A reel of every Nth frame is not used, and `note` says so. The program's name is the one META.json
    gives. frames_before: the frames of the shots before this one in the contract (the scene's clock runs through
    them); film_start: the picture of the run's film at which the shot begins. What is not there is None."""
    where = Path(where)
    out = dict(shot=shot, blend=None, lock=None, contract=None, data=None, program=None, pictures={}, kind=None, film=None, film_start=0,
               frames=None, frames_before=0, fps=24.0, note=None)
    plan = _json(where / 'farm' / 'plan.json')
    folder = None
    if isinstance(plan, dict) and plan.get('groups'):
        gi = next((i for i, g in enumerate(plan['groups']) if shot is None or str(g.get('sid')).upper() == str(shot).upper()), None)
        if gi is None:
            raise ValueError('the farm plan of %s has no shot %s' % (where, shot))
        g = plan['groups'][gi]
        if not g.get('blend'):
            raise ValueError('no saved file in the farm plan for shot %s' % g['sid'])
        folder = Path(g['blend']).parent
        out['farm_source'] = dict(offset=(gi + 1) * 1000, blend_sha256=g.get('sha256', g.get('blend_sha256')),
                                  frames=g.get('pick') or list(range(1, int(g['frames']) + 1)))
        out.update(shot=g['sid'], blend=g['blend'], frames=int(g.get('length') or g['frames']), contract=str(where / 'hand' / 'contracts.json'),
                   film_start=sum(int(x['frames']) for x in plan['groups'][:gi]))
        for f in (g.get('pick') or range(1, int(g['frames']) + 1)):
            p = where / 'farm' / 'out' / ('%04d.png' % ((gi + 1) * 1000 + f))
            if p.is_file():
                out['pictures'][int(f)] = str(p)
        out['kind'] = 'farm' if out['pictures'] else None
        film = [p for p in (where / 'film' / 'film_1080.mp4', where / 'film' / 'film_4k.mp4') if p.is_file()]
        out['film'] = str(film[0]) if film and not any(x.get('pick') for x in plan['groups']) else None
        lockdir = where / 's' / ('lock_%s' % g.get('version')) / 'work' / 'out'
    else:
        lockdir = None
        for st in ('5b-look', '5-fix', '5-revise', '1-solo'):      # a run that is locked and not rendered: the versions that would go to the farm
            rec = _json(where / 'stage' / (st + '.json')) or {}
            shots = (rec.get('final') or {}).get('shots') if st == '1-solo' else rec.get('shots')
            if isinstance(shots, dict) and shots:
                sid = next((k for k in shots if shot is None or k.upper() == str(shot).upper()), None)
                if sid and isinstance(shots[sid], dict) and shots[sid].get('blend'):
                    folder = Path(shots[sid]['blend']).parent
                    out.update(shot=sid, blend=shots[sid]['blend'], contract=str(where / 'hand' / 'contracts.json'))
                    lockdir = Path(shots[sid].get('dir') or folder)
                    break
        if folder is None:
            # Before the fix stage, the elected lock is in the separate locked table.
            rec = _json(where / 'stage/4-shots.json') or {}
            for sid, election in (rec.get('shots') or {}).items():
                if shot is not None and sid.upper() != str(shot).upper():
                    continue
                entry = rec.get('locked', {}).get(sid, {}).get(election.get('winner')) or {}
                if entry.get('valid') and entry.get('blend'):
                    folder = Path(entry['blend']).parent
                    out.update(shot=sid, blend=entry['blend'], contract=str(where / 'hand/contracts.json'))
                    lockdir = Path(entry.get('dir') or folder)
                    break
        if folder is None:                                 # the folder of a locked version itself: its out folder, its work folder or the session folder
            folder = next((d for d in (where, where / 'out', where / 'work' / 'out') if list(d.glob('scene_*.blend'))), None)
            if folder is None:
                raise ValueError('%s is neither a run with a farm plan or locked shots nor the folder of a locked version' % where)
            blends = sorted(folder.glob('scene_%s.blend' % (str(shot).lower() if shot else '*')))
            if not blends:
                raise ValueError('no scene_%s.blend in %s' % (str(shot).lower() if shot else '*', folder))
            out.update(shot=shot or blends[0].stem[6:].upper(), blend=str(blends[0]), contract=str(folder / 'contracts.json'))
            lockdir = folder
    places = [Path(d) for d in dict.fromkeys(str(d) for d in (lockdir, folder) if d)]
    out['lock'] = next((str(d) for d in places if (d / 'check' / 'check.json').is_file()), None)
    if not out['pictures']:
        for d in places:
            if d.resolve() != folder.resolve():
                out['note'] = 'the lock pictures precede the selected finish, so they cannot verify this file'
                continue
            got = {int(m[1]): str(p) for p in sorted((d / 'check').glob('burst_f*.png')) for m in [re.search(r'burst_f(\d+)\.png$', p.name)] if m}
            if len(got) >= 9:
                out.update(pictures=got, kind='burst')
                break
            reel = _json(d / 'check' / 'reel.json')
            if isinstance(reel, dict) and reel.get('frames'):
                if int(reel.get('every') or 1) > 1:
                    out['note'] = ('the lock has a reel of every %dth frame: it is not used, a movement between its frames cannot be measured on it'
                                   % int(reel['every']))
                    continue
                listed = {int(f): str(d / 'check' / 'reel' / ('f%04d.jpg' % int(f))) for f in reel['frames']}
                said = reel.get('sha256') if isinstance(reel.get('sha256'), dict) else None
                if not said:                               # a reel names the bytes of its files (reel.json "sha256"): one that does not is not evidence
                    out['note'] = 'the lock\'s reel.json names no SHA-256 of its frames: the reel is not read'
                    continue
                got = {f: p for f, p in listed.items() if os.path.isfile(p) and said.get('reel/' + os.path.basename(p)) == digest(p)}
                if len(got) < len(listed):                 # a frame that is missing or is not those bytes is not read, and that is said
                    out['note'] = ('%d of the %d frames the reel lists are missing or are not the bytes its reel.json names: they are left out'
                                   % (len(listed) - len(got), len(listed)))
                if got:
                    out.update(pictures=got, kind='reel')
                    break
    # the data: a run keeps the version it chose in set/ (and hands the same out in hand/); a lock folder has its own copy
    own = [where / 'set', where / 'hand'] if (where / 'hand' / 'contracts.json').is_file() else []
    for d in own + places + [where / 'set' / 'out']:
        if (Path(d) / 'data' / 'channels.npz').is_file():
            out['data'] = str(Path(d) / 'data')
            meta = _json(Path(d) / 'data' / 'META.json') or {}
            prog = Path(d) / os.path.basename(str(meta.get('program') or PROGRAM))
            out['program'] = str(prog) if prog.is_file() else None
            break
    if out['contract'] and not Path(out['contract']).is_file():
        out['contract'] = str(folder / 'contracts.json') if (folder / 'contracts.json').is_file() else None
    con = (_json(out['contract']) or {}) if out['contract'] else {}
    out['fps'] = float(con.get('fps') or 24)
    before = 0
    for s in con.get('shots') or []:
        if str(s.get('id')).upper() == str(out['shot']).upper():
            out['frames'] = out['frames'] or int(s['frames'])
            out['frames_before'] = before
            break
        before += int(s.get('frames') or 0)
    return out


def find_blender(given=None):
    import shutil
    for p in (given, shutil.which('blender'), os.path.expanduser('~/blender/blender')):
        if p and os.path.isfile(p):
            return p
    return None


def predict(blend, data, contract, shot, out, frames=None, boxes=None, channels=None, blender=None, seconds=900, log=print, frames_before=None,
            burst=None):
    """Run kit/prooftrack.py on a saved shot: where the data puts the regions of the frame on the screen. Returns
    the track it wrote (also in the file `out`). burst: {"dir", "frames": (first, last), "width", "samples",
    "seconds"} has it render those frames too, small and on the CPU (the track then has `burst`)."""
    exe = find_blender(blender)
    if not exe:
        raise RuntimeError('no blender to read the saved shot with')
    cmd = [exe, '-b', '--disable-autoexec', str(blend), '-t', str(len(os.sched_getaffinity(0)) or 1), '--python-exit-code', '1',
           '-P', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'prooftrack.py'),
           '--', '--data', str(data), '--contract', str(contract), '--shot', str(shot), '--out', str(out), '--seconds', str(int(seconds))]
    if frames:
        cmd += ['--frames', ','.join(str(int(f)) for f in frames)]
    if frames_before is not None:
        cmd += ['--frames-before', str(int(frames_before))]
    if boxes:
        cmd += ['--boxes', json.dumps(boxes)]
    if channels:
        cmd += ['--channels', ','.join(channels)]
    more = 0
    if burst:
        more = int(burst.get('seconds', 600))
        cmd += ['--burst', str(burst['dir']), '--burst-frames', '%d:%d' % tuple(burst['frames']), '--burst-width', str(int(burst.get('width', 640))),
                '--burst-samples', str(int(burst.get('samples', 16))), '--burst-seconds', str(more)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=2 * seconds + 2 * more + 600)
    if p.returncode or not os.path.isfile(str(out)):
        raise RuntimeError('prooftrack failed (exit %s): %s' % (p.returncode, (p.stdout + p.stderr)[-600:]))
    for line in p.stdout.split('\n'):
        if line.startswith('PROOFTRACK'):
            log(line)
    return json.loads(Path(out).read_text())


def choose_frames(have, most=1000, block=120):
    """Which frames of a shot the picture check reads: all of them up to `most` (a shot has at most 999, so by
    default every frame is read: a disturbance between sampled blocks would go unseen); of a longer list, blocks
    of `block` frames in a row, spread over its whole length (the check compares each frame with the next), and
    the result says that it was sampled."""
    have = sorted(int(f) for f in have)
    if len(have) <= most:
        return have
    n = max(1, most // block)
    starts = np.linspace(0, len(have) - block, n).astype(int)
    return sorted({have[i] for s in starts for i in range(s, s + block)})


def busiest(D, names, frames, frames_before=0, fps=24.0, count=48):
    """The `count` frames in a row of a shot in which the named channels move most: (first, last). Each channel's
    step from frame to frame counts as a share of what it spans over the shot, so that no unit outweighs another.
    Where the data says nothing (no such channels, a shot it does not cover) the middle of the shot."""
    frames, count = int(frames), int(max(2, min(count, frames)))
    mid = (max(1, (1 + frames) // 2 - count // 2), max(1, (1 + frames) // 2 - count // 2) + count - 1)
    t = telemetry.moment(np.arange(1, frames + 1), fps, frames_before)
    if not names or not telemetry.holds(D, t):
        return mid
    act = np.zeros(frames - 1)
    for name in names:
        if name in D:
            v = np.asarray(D.at(name, t), np.float64).reshape(frames, -1)
            span = np.ptp(v, axis=0)
            act += (np.abs(np.diff(v, axis=0)) / np.where(span > 0, span, np.inf)).sum(axis=1)
    if not act.any():
        return mid
    sums = np.convolve(act, np.ones(count - 1), mode='valid')
    a = int(np.argmax(sums)) + 1
    return a, a + count - 1


def _check_farm(source, shot, blend, pictures, use, size):
    """Recheck the selected frames against the planned file and their farm receipts in the reader."""
    if not source or not source.get('blend_sha256') or digest(blend) != source['blend_sha256']:
        raise ValueError('missing or changed farm blend digest for %s' % shot)
    if set(pictures) != set(source['frames']):
        raise ValueError('incomplete farm frames for %s' % shot)
    for f in use:
        path = Path(pictures[f])
        rec = _json(path.with_suffix('.json')) or {}
        if (not isinstance(rec, dict) or rec.get('shot') != shot or rec.get('f') != f
                or rec.get('frame') != source['offset'] + f or rec.get('blend_sha256') != source['blend_sha256']
                or (size and rec.get('size') != size) or path.is_symlink() or digest(path) != rec.get('sha256')):
            raise ValueError('invalid farm receipt for %s frame %d' % (shot, f))


def frames_check(where, shot=None, out=None, channels=None, boxes=None, width=960, jobs=None, blender=None, ffmpeg=None, most=1000, log=print, keep=True,
                 burst=48, burst_width=640, burst_samples=16, burst_seconds=600):
    """The picture of one shot against its data, from a run folder or the folder of a locked version (locate).
    Where the shot has no rendered frames that follow each other, `burst` frames of it are rendered here (small,
    few samples, on the CPU: kit/prooftrack.py), where the bound channels move most; burst=0: never."""
    loc = locate(where, shot)
    for k in ('blend', 'data', 'contract'):
        if not loc[k]:
            raise ValueError('%s: no %s for shot %s' % (where, {'blend': 'saved shot file', 'data': 'data folder', 'contract': 'contract'}[k], loc['shot']))
    out = Path(out or 'proof_frames_%s' % loc['shot'])
    out.mkdir(parents=True, exist_ok=True)
    pics, kind, ask = dict(loc['pictures']), loc['kind'], None
    if not pics and burst and loc['frames']:
        con = _json(loc['contract']) or {}
        names = channels or [c.get('name') for c in (con.get('data') or {}).get('channels') or [] if isinstance(c, dict) and c.get('kind') != 'free']
        a, b = busiest(load(loc['data']), names, loc['frames'], loc['frames_before'], loc['fps'], burst)
        ask = dict(dir=str(out / 'burst'), frames=(a, b), width=burst_width, samples=burst_samples, seconds=burst_seconds)
        use = list(range(a, b + 1))
    elif not pics:
        raise ValueError('%s: no rendered frames of shot %s that follow each other%s' % (where, loc['shot'], '; ' + loc['note'] if loc['note'] else ''))
    else:
        use = choose_frames(pics, most)
    track = predict(loc['blend'], loc['data'], loc['contract'], loc['shot'], out / 'track.json', frames=use, boxes=boxes, channels=channels,
                    blender=blender, log=log, frames_before=loc['frames_before'], burst=ask)
    if ask:
        made = track.get('burst') or {}
        pics = {int(f): os.path.join(made.get('dir') or ask['dir'], '%04d.png' % int(f)) for f in made.get('frames') or []}
        kind = 'burst rendered for this check: %s, %s samples' % ('x'.join(str(v) for v in made.get('size') or []), made.get('samples'))
    if kind == 'farm':
        _check_farm(loc.get('farm_source'), loc['shot'], loc['blend'], pics, use, (_json(loc['contract']) or {}).get('resolution'))
    res = picture(pics, track, width=width, jobs=jobs, ffmpeg=ffmpeg, keep=keep)
    res['pictures'] = dict(kind=kind, frames=len(use), of=len(pics), spans=spans(use), shot_frames=loc['frames'], note=loc['note'],
                           error=(track.get('burst') or {}).get('error'))
    res['track'] = dict(notes=track.get('notes'), channels=track.get('channels'), file=str(out / 'track.json'), frames_before=track.get('frames_before'),
                        exposure_middle=track.get('exposure_middle'))
    _picture_words(res)
    return res


def _followed(track, use):
    """The frames of `use` that the tracker really followed: it stops when its clock runs out (the track then ends
    early), and a frame the data does not cover has no place from the data. A track that names no frames, or has
    no camera part, is taken at its word."""
    if not isinstance(track.get('frames'), list):
        return list(use)
    place = ((track.get('camera') or {}).get('data') or {}).get('place') if isinstance(track.get('camera'), dict) else None
    got = {int(f) for i, f in enumerate(track['frames']) if not isinstance(place, list) or (i < len(place) and place[i] is not None)}
    return [f for f in use if int(f) in got]


def _picture_words(res):
    """Say in the result's sentence which pictures were read and what the prediction left out."""
    pc, tr = res.get('pictures') or {}, res.get('track') or {}
    ch = tr.get('channels') or {}
    total = max(int(pc.get('shot_frames') or 0), int(pc.get('of') or 0), int(pc.get('frames') or 0))
    where = ', '.join('%d to %d' % (a, b) if b > a else '%d' % a for a, b in (pc.get('spans') or [])[:12])
    whole = bool(pc.get('frames')) and pc.get('frames') >= total
    res['coverage'] = dict(frames=pc.get('frames'), of=total, spans=pc.get('spans'), whole=whole)
    count = ('all %d frames of the shot' % total if whole else
             '%s of the shot\'s %d frames (%s): SAMPLED, nothing is said of the other frames' % (pc.get('frames'), total, where or 'none'))
    res['says'] = ('Pictures: %s; %s. Channels set from the data: %s%s. ' % (
        pc.get('kind') or 'none', count, ', '.join(ch.get('applied') or []) or 'none',
        '; held: ' + ', '.join(ch['held']) if ch.get('held') else '') + (res.get('says') or '')
        + ''.join(' Note: %s.' % n for n in (tr.get('notes') or [])[:4]) + (' Note: %s.' % pc['note'] if pc.get('note') else '')
        + (' The burst failed: %s.' % pc['error'] if pc.get('error') else ''))


# ---------------------------------------------------------------- the report
def _json(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def _plain(v):
    """A result as JSON can hold it: no arrays, no functions, nothing whose name begins with an underscore."""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items() if not str(k).startswith('_')}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, np.ndarray):
        return _plain(v.tolist())
    if isinstance(v, (np.floating, float)):
        return float(v) if np.isfinite(v) else None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if callable(v):
        return 'function'
    return v


def _cell(v):
    if v is None:
        return ''
    if isinstance(v, bool):
        return 'yes' if v else 'no'
    if isinstance(v, (float, np.floating)):
        return num(v)
    if isinstance(v, (list, tuple)):
        return ' '.join(_cell(x) for x in v)
    return str(v).replace('|', '/').replace('\n', ' ')


def _short(text, most=400):
    """A sentence or two for the table at the top of the report: the text up to its last whole sentence within `most` letters."""
    if len(text) <= most:
        return text
    cut = text[:most]
    end = max(cut.rfind('. '), cut.rfind(': '))
    return cut[:end + 1] if end > most // 3 else cut.rstrip() + ' ...'


def table_md(cols, rows, most=60):
    lines = ['| ' + ' | '.join(h for _, h in cols) + ' |', '|' + '---|' * len(cols)]
    for r in rows[:most]:
        lines.append('| ' + ' | '.join(_cell(r.get(k)) for k, _ in cols) + ' |')
    if len(rows) > most:
        lines.append('\n(%d more rows in proof.json)' % (len(rows) - most))
    return '\n'.join(lines)


def report(folder, results=None, title=None, intro=None):
    """Write the findings: FOLDER/PROOF.md (one section per test: what it says in a sentence, its table, its plot),
    FOLDER/proof.json (every table, as numbers) and FOLDER/proof/*.png. results: what to write (default: all that
    the routines of this process have found so far). Returns {"ok", "tests", "failed", "files"}; ok is None when
    no test gave a verdict."""
    results = list(RESULTS if results is None else results)
    folder = Path(folder)
    (folder / 'proof').mkdir(parents=True, exist_ok=True)
    verdict = lambda r: ('as expected' if r.get('ok') is True else 'did not run' if r.get('error') and r.get('ok') is False else
                         'not as expected' if r.get('ok') is False else 'NO VERDICT' if r.get('open') else 'not checked' if r.get('not_checked') else 'a report')
    md = ['# %s' % (title or 'Proof: the motion and its data'), '']
    if intro:
        md += [intro, '']
    md += ['| test | result | what it says |', '|---|---|---|']
    for r in results:
        md.append('| %s | %s | %s |' % (_cell(r.get('title') or r.get('kind')), verdict(r), _short(_cell(r.get('error') or r.get('says') or ''))))
    files = []
    for i, r in enumerate(results, 1):
        md += ['', '## %d. %s' % (i, r.get('title') or r.get('kind')), '', str(r.get('error') and 'This test did not run: %s' % r['error'] or r.get('says') or ''), '']
        for name, kind, kw in r.get('_plots') or []:
            try:
                img = telemetry.plot(**kw) if kind == 'plot' else telemetry.bars(**kw)
                fn = '%02d_%s.png' % (i, re.sub(r'[^A-Za-z0-9_]+', '_', name))
                telemetry.write_png(str(folder / 'proof' / fn), img)
                files.append('proof/' + fn)
                r.setdefault('plots', []).append('proof/' + fn)
                md += ['![%s](proof/%s)' % (name, fn), '']
            except Exception as e:                         # a plot that cannot be drawn does not take the table with it
                md += ['(the plot %s could not be drawn: %s)' % (name, repr(e)[:200]), '']
        t = r.get('table')
        if t and t.get('rows'):
            md += [table_md(t['cols'], t['rows']), '']
        for k in ('film', 'beside'):
            if r.get(k):
                md += ['`%s`' % r[k], '']
    failed = [r.get('title') or r.get('kind') for r in results if r.get('ok') is False]
    not_run = [r.get('title') or r.get('kind') for r in results if r.get('ok') is False and r.get('error')]      # counted among the failed: missing evidence is not a clean report
    judged = [r for r in results if r.get('ok') is not None]
    owed = [r.get('title') or r.get('kind') for r in results if r.get('ok') is None and r.get('open')]       # a verdict was due and could not be given
    out = dict(title=title or 'Proof', created=time.time(), ok=None if not judged else not failed, tests=len(results), failed=failed, not_run=not_run,
               open=owed,
               results=[_plain({k: v for k, v in r.items() if k != 'table'}) for r in results])
    (folder / 'PROOF.md').write_text('\n'.join(md) + '\n')
    tmp = folder / ('proof.json.tmp%d' % os.getpid())
    tmp.write_text(json.dumps(out, indent=1) + '\n')
    os.replace(tmp, folder / 'proof.json')
    return dict(ok=out['ok'], tests=len(results), failed=failed, not_run=not_run, open=owed, files=['PROOF.md', 'proof.json'] + files)


# ---------------------------------------------------------------- a program checks itself
def check_program(program, out=None, data=None, seconds=None, rates=None, rate=None, log=print, keep=True):
    """Everything that can be said of a program without a person: its random sources, two runs, the step rates, and
    what the program itself declares in a dictionary PROOF (all of it optional):

        PROOF = dict(seconds=8.0, rates=(240, 480, 960),
                     ringdown=[dict(change=dict(push=0.0, x0=0.05), channel='x', expect=dict(hz=(1.9, 2.1), zeta=(0.04, 0.06)))],
                     sweep=[dict(input='push', output='x', f0=0.5, f1=8.0, amp=1.0, expect=dict(peaks=1))],
                     step=[dict(input='push', output='x', step=1.0, at=1.0)],
                     cause=[dict(change=dict(bump=None), at=2.0, moves=['x'], still=['lamp'])],
                     ranges=[dict(channel='x', measure='absmax', between=(0, 0.3), unit='m')])

    program: the path of the program. With `out` the report is written there (PROOF.md, proof.json, proof/). data: the
    data folder the ranges are measured on (default: a fresh run at the working rate). Returns the results."""
    found = []

    def run(fn, *a, **kw):
        try:
            found.append(fn(*a, keep=False, **kw))
        except Exception as e:                             # one test that breaks does not take the others with it
            found.append(dict(kind=getattr(fn, '__name__', 'test'), title='%s %s' % (getattr(fn, '__name__', 'test'), kw.get('name') or ''),
                              ok=False, error=repr(e)[:400]))
        log('proof: %-9s %s' % (found[-1].get('kind'), (found[-1].get('error') or found[-1].get('says') or '')[:200]))
    path = Path(program)
    text = path.read_text()
    names = None
    if data and (Path(data) / 'channels.npz').is_file():
        saved = load(data)
        names = saved.names
        if rate is None:                                   # the clock the saved data was made at is the one to test
            rate = saved.rate
    run(no_hidden_noise, text, channels=names)
    try:
        mod = load_program(path)
        go = runner(mod, seconds)
    except Exception as e:
        found.append(dict(kind='protocol', title='The program as the tests see it', ok=False,
                          error='the program cannot be driven: %s. It needs make(rate=..., **changes) -> (state, step, read), see the card proof.md' % repr(e)[:300]))
        log('proof: protocol', found[-1]['error'])
        mod, go = None, None
    decl = getattr(mod, 'PROOF', None) if mod else None
    decl = decl if isinstance(decl, dict) else {}
    if go:
        work = float(rate or go.rate)
        rs = tuple(rates or decl.get('rates') or (work / 2, work, work * 2))
        run(repeat, go, rate=work)
        # Always compare the clock the scene used. converge diagnoses a missing finer reference.
        if work not in [float(r) for r in rs]:
            rs += (work,)
        run(converge, go, rates=rs, rate=work)
        for d in decl.get('ringdown') or []:
            try:
                r = go(rate=work, seconds=d.get('seconds'), **(d.get('change') or {}))
                label, y = _col(r, d['channel'])
                found.append(ringdown(y, work, start=d.get('start'), name=label, expect=d.get('expect'), keep=False))
            except Exception as e:
                found.append(dict(kind='ringdown', title='Ring-down of %s' % d.get('channel'), ok=False, error=repr(e)[:400]))
            log('proof: ringdown  %s' % (found[-1].get('error') or found[-1].get('says') or '')[:200])
        for d in decl.get('sweep') or []:
            run(sweep, go, d['f0'], d['f1'], **{k: v for k, v in d.items() if k not in ('f0', 'f1')}, rate=work)
        for d in decl.get('step') or []:
            run(step_response, go, **d, rate=work)
        for d in decl.get('cause') or []:
            run(cause, go, d.get('change') or {}, {k: d[k] for k in ('at', 'moves', 'still', 'rest') if k in d}, rate=work, base=d.get('base'),
                seconds=d.get('seconds'), name=d.get('what'))
        if decl.get('ranges'):
            try:
                D = load(data) if names is not None else None
                if D is None:
                    D = go(rate=work)
                found.append(ranges(D, decl['ranges'], name='ranges the program states', keep=False))
            except Exception as e:
                found.append(dict(kind='ranges', title='The data against the ranges the program states', ok=False, error=repr(e)[:400]))
            log('proof: ranges    %s' % (found[-1].get('error') or found[-1].get('says') or '')[:200])
    if keep:
        RESULTS.extend(found)
    if out:
        report(out, found, title='Proof of %s' % path.name,
               intro='What `%s` is, measured by `kit/proofs.py` on the program itself. A test "as expected" met what the program or the scene stated; '
                     '"a report" has no stated expectation and is for a reader.' % path.name)
    return found


# ---------------------------------------------------------------- the proof run of a scene
def _beside(folder):
    """The SHA-256 of what a program keeps in its data folder beside the three files every version has (a table, a
    ground, the file of another package), by name: the files that make a version as the kit names them
    (kit/channels.py names(): a file of another name is not carried and not compared), every file where the kit
    has no such list. NOTES.md is not the program's: the data lane puts it there after its runs."""
    mod = telemetry.reader()
    if mod is not None and hasattr(mod, 'names'):
        found = list(mod.names(folder))
    else:
        found = sorted(q.name for q in Path(folder).iterdir() if q.is_file())
    return {n: digest(Path(folder) / n) for n in found if 'data/' + n not in PINNED and n != 'NOTES.md' and (Path(folder) / n).is_file()}


def _same_data(a, b, pinned=None):
    """Two data folders: are they the same numbers, and are the other files a program keeps beside them the same
    bytes? pinned: the names a run pins (data/NAME, ...) where b is the data of a film: a file that only b has and
    that the pin does not name is not of the version (a shot's build left it there) and is not held against it.
    Returns (same, [(channel, largest difference)])."""
    A, B = load(a), load(b)
    rows = []
    for key in ('rate', 't0'):
        d = abs(getattr(A, key) - getattr(B, key))
        rows.append(dict(channel='(%s)' % key, max=d, same=d == 0))
    for name in sorted(set(A.names) | set(B.names)):
        if name not in A or name not in B or A[name].shape != B[name].shape:
            rows.append(dict(channel=name, max=None, same=False))
        else:
            d = float(np.max(np.abs(A[name] - B[name]))) if A[name].size else 0.0
            rows.append(dict(channel=name, max=d, same=d == 0))
    ev = [json.dumps(e, sort_keys=True) for e in A.events()] == [json.dumps(e, sort_keys=True) for e in B.events()]
    rows.append(dict(channel='(events)', max=None, same=ev))
    left, right = _beside(a), _beside(b)
    for name in sorted(set(left) | set(right)):
        if name in left or pinned is None or 'data/' + name in pinned:
            rows.append(dict(channel=name, max=None, same=left.get(name) == right.get(name)))
    return all(r['same'] for r in rows), rows


def _program_folder(folder, work, contract=None):
    """A copy of the folder a program lies in, without its data, as work/out: the program, its neighbours of any kind
    (a table of any suffix, a module in a sub-folder) and the scene's contract. Scene files and pictures are no
    input of a simulation and stay where they are."""
    import shutil
    out = Path(work) / 'out'
    out.mkdir(parents=True, exist_ok=True)
    skip = ('.blend', '.blend1', '.exr', '.png', '.jpg', '.jpeg', '.mp4', '.mov', '.wav')
    for q in sorted(Path(folder).iterdir()):
        if q.name in ('data', '__pycache__') or q.name.startswith('.') or q.suffix.lower() in skip:
            continue
        if q.is_file() and q.stat().st_size < 64e6:
            shutil.copyfile(q, out / q.name)
        elif q.is_dir() and any(q.glob('*.py')) and sum(f.stat().st_size for f in q.rglob('*') if f.is_file()) < 64e6:
            shutil.copytree(q, out / q.name, ignore=shutil.ignore_patterns('__pycache__'), dirs_exist_ok=True)      # a module in a sub-folder
    if contract and os.path.isfile(str(contract)) and not (out / 'contracts.json').exists():
        shutil.copyfile(str(contract), out / 'contracts.json')       # a program may plan its run from the contract beside it
    return out


def lane_run(folder, scratch, name=PROGRAM, timeout=900, contract=None):
    """The data lane's own run of a program, where the kit has it (kit/channels.py run_program: twice, each time from
    the folder above out/, the kit on the path, one thread; the two results must be the same bytes and fit the
    contract beside the program), in a copy under `scratch`. Returns (the lane's record, the data folder, what it
    said), or None where the kit has no such function."""
    mod = telemetry.reader()
    fn = getattr(mod, 'run_program', None) if mod is not None else None
    if fn is None:
        return None
    out = _program_folder(folder, scratch, contract)
    said = []
    rec = fn(str(out / name), int(timeout), lambda *a: said.append(' '.join(str(x) for x in a)))
    return rec, out / 'data', said


def run_program(folder, scratch, name=PROGRAM, timeout=900, contract=None):
    """Run the program the way a scene does (`python3 out/simulate.py` from the folder above out/, with its
    neighbours and the scene's contract beside it, the kit on the path, one thread) in a copy under `scratch`,
    and return the data folder it wrote. (Where the kit has the data lane, lane_run is used first: its own function.)"""
    work = Path(scratch)
    _program_folder(folder, work, contract)
    kit = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    env['PYTHONPATH'] = kit + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    p = subprocess.run([sys.executable, 'out/' + name], cwd=str(work), capture_output=True, text=True, timeout=timeout, env=env)
    if p.returncode or not (work / 'out' / 'data' / 'channels.npz').is_file():
        raise RuntimeError('`python3 out/%s` gave no data (exit %s): %s' % (name, p.returncode, (p.stdout + p.stderr)[-400:]))
    return work / 'out' / 'data'


def _bytes_result(used, pin, meta):
    """Which bytes a proof read, against what the run pinned and against what META.json says of its own files."""
    want = (pin or {}).get('map') or {}
    said = (meta or {}).get('sha256') or {}
    rows = []
    expected = set(PINNED) | {PROGRAM}
    for name in sorted(set(used) | set(want) | expected):
        got, pinned_ = used.get(name), want.get(name)
        rows.append(dict(file=name, sha256=got, pinned=pinned_, short=(got or '')[:16] or 'missing',
                         state='not pinned' if pinned_ is None else 'missing' if got is None else 'the pinned bytes' if got == pinned_ else 'NOT the pinned bytes',
                         meta=None if name.split('/')[-1] not in said else said[name.split('/')[-1]] == got))
    bad = [r for r in rows if r['state'] != 'the pinned bytes']      # also a file of the four that the pin does not name: a pin of a part proves nothing
    stale = [r['file'] for r in rows if r['meta'] is False]
    res = dict(kind='bytes', title='The bytes this proof read', rows=rows, pinned=pin is not None and expected <= set(want), record=(pin or {}).get('record'),
               ok=None if pin is None else not (bad or stale),
               table=dict(cols=[('file', 'file'), ('short', 'SHA-256 (first 16 of 64)'), ('state', 'against the run\'s pinned map'),
                                ('meta', 'as META.json says')], rows=rows))
    res['says'] = ('This proof read %d file(s); their SHA-256 are in proof.json. ' % len(used) + (
        'The run pins no data (no chosen map in the run\'s records): there is nothing to hold these bytes against.' if pin is None else
        'The run pins its data in %s: %s.' % (res['record'], 'all %d files are the pinned bytes' % len(rows) if not bad else
                                              'NOT what was read: ' + ', '.join('%s (%s)' % (r['file'], r['state']) for r in bad)
                                              + '. Everything below speaks of the bytes that were read, not of the pinned ones'))
        + (' META.json does not describe the file(s) beside it: %s.' % ', '.join(stale) if stale else ''))
    return res


def _lock_result(shots, at, pin=None):
    """What each shot's lock said about its data: the three rules a data-led shot adds to check/check.json, each of
    which must be the literal true for every led shot, and the lock's own pin (`data.pin` of check.json), which
    must be the run's where the run pins its data: a lock made of another version of the data says nothing here."""
    keys = ('data_match_ok', 'data_noise_ok', 'data_sampling_ok')
    want = (pin or {}).get('map') or None
    rows = []
    for s in shots:
        chk = _json(at(s.get('check'))) if s.get('check') else None
        rep = chk.get('report', chk) if isinstance(chk, dict) else {}
        rules = rep.get('rules') if isinstance(rep.get('rules'), dict) else rep
        own = (rep.get('data') or {}).get('pin') if isinstance(rep, dict) and isinstance(rep.get('data'), dict) else None
        rows.append(dict(shot=s['id'], **{k: (rules.get(k) if isinstance(rules, dict) else None) for k in keys},
                         # (as the data lane admits a lock, simlane.within: every file the run pins, with its bytes; a file more that
                         # a shot's own build left in its folder is not of the version and not held against it)
                         pin=None if not want else 'none' if not isinstance(own, dict) else 'the run\'s' if all(own.get(k) == v for k, v in want.items()) else 'ANOTHER',
                         found='yes' if isinstance(chk, dict) else 'no check.json'))
    led = [r for s, r in zip(shots, rows) if s.get('led') is not False]
    missing = ['%s %s' % (r['shot'], k) for r in led for k in keys if r[k] is not True]
    missing += ['%s pin (%s)' % (r['shot'], r['pin']) for r in led if r['pin'] in ('none', 'ANOTHER')]
    seen = [r[k] for r in led for k in keys if r[k] is not None]
    res = dict(kind='lock', title='What the lock said about the data', rows=rows, ok=None if not led else not missing,
               table=dict(cols=[('shot', 'shot'), ('data_match_ok', 'the file reproduces the data'), ('data_noise_ok', 'no noise on what is bound'),
                                ('data_sampling_ok', 'sampled finely enough for the shutter'), ('pin', 'the lock\'s pin'), ('found', 'check.json')], rows=rows))
    res['says'] = ('No shot of this run is led by data.' if not led else
                   'The locks of %d led shot(s) carry %d of %d data rule results%s: %s.' % (
                       len(led), len(seen), 3 * len(led), ', and each lock\'s pin is held against the run\'s' if want else '',
                       'all hold' if not missing else 'failed or missing: ' + ', '.join(missing)))
    return res



def _pictures_of(s, at):
    """The rendered frames a shot of the list names: {frame: file}. Either a plain map, or {"pattern": "frames/%04d.png",
    "offset": 1000, "frames": [1, 2, ...]} (the file of frame f is pattern % (offset + f))."""
    pc = s.get('pictures') or {}
    if 'pattern' in pc:
        got = {int(f): at(pc['pattern'] % (int(pc.get('offset', 0)) + int(f))) for f in pc.get('frames') or []}
    else:
        got = {int(k): at(v) for k, v in pc.items()}
    return {f: p for f, p in got.items() if p and os.path.isfile(p)}


def all_of(spec_path, out, log=print):
    """The proof run of a scene, from the list proofrun.py wrote (SPEC.json; paths in it count from its folder):
    which bytes were read and whether they are the ones the run pinned, what the locks said about the data, the
    program twice (the same data, and the data the film was made from), the step rates and what the program
    declares, the ranges the contract states, the picture of each shot against the data, the telemetry film of
    each shot, alone and beside the scene's film. Each part that cannot run says why and the others go on.
    Writes OUT/PROOF.md, proof.json, proof/*.png, telemetry_<shot>/telemetry.mp4 and beside.mp4. Returns 0."""
    import shutil
    spec_path = Path(spec_path).resolve()
    base, out = spec_path.parent, Path(out)
    out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(spec_path.read_text())
    at = lambda p: None if not p else str(p if os.path.isabs(str(p)) else base / p)
    found, t0 = [], time.time()

    def part(kind, title, fn):
        try:
            r = fn()
        except Exception as e:
            import traceback
            traceback.print_exc()
            r = dict(kind=kind, title=title, ok=False, error=repr(e)[:500])
        for x in (r if isinstance(r, list) else [r]):
            found.append(x)
            log('proof: %-9s %s' % (x.get('kind'), (x.get('error') or x.get('says') or '')[:240]))
    contract = _json(at(spec.get('contract'))) or {}
    data, prog = at(spec.get('data')), at(spec.get('program'))
    shots = spec.get('shots') or []
    fps = float(spec.get('fps', 24))
    try:
        refs = reference_tracks(at(spec['reference']), say=lambda line: log('proof: ' + line)) if spec.get('reference') else []
    except (OSError, ValueError):
        refs = []
    have = bool(data and os.path.isfile(os.path.join(data, 'channels.npz')))
    # before anything is read: which bytes these are
    named = tuple((spec.get('pinned') or {}).get('map') or ())
    part('bytes', 'The bytes this proof read', lambda: _bytes_result(bytes_used(data, prog, named) if have else {}, spec.get('pinned'),
                                                                       _json(os.path.join(data, 'META.json')) if have else None))
    try:
        D = load(data) if have else None
    except Exception as exc:
        D = None
        found.append(dict(kind='data', title='The data of the scene', ok=False, error=repr(exc)[:500]))
    if not have:
        found.append(dict(kind='data', title='The data of the scene', ok=False, error='no data folder was found for this run'))
    if shots:
        part('lock', 'What the lock said about the data', lambda: _lock_result(shots, at, spec.get('pinned')))
    scratch = out / 'runs'
    if prog and os.path.isfile(prog) and spec.get('program_tests', True):
        name = os.path.basename(prog)

        def twice():
            folder, limit, con = os.path.dirname(prog), spec.get('program_s', 900), at(spec.get('contract'))
            if spec.get('program_ref'):                    # the read-only pack the scene's run of the program had beside out/, as ref/:
                for letter in ('a', 'b'):                  # both runs here get the same one, where the program is run from
                    (scratch / letter).mkdir(parents=True, exist_ok=True)
                    ref = scratch / letter / 'ref'
                    if ref.is_symlink():
                        ref.unlink()
                    if not ref.exists():
                        ref.symlink_to(at(spec['program_ref']), target_is_directory=True)
            cols = [('channel', 'channel'), ('max', 'largest difference'), ('same', 'the same')]
            try:
                lane, plain = lane_run(folder, scratch / 'a', name, limit, contract=con), ''
            except Exception as e:                         # a folder the lane's function cannot take (no lane made it): said, and run the plain way
                lane, plain = None, 'The data lane\'s function could not take this program (%s). ' % repr(e)[:200]
            if lane is not None:                           # the data lane's own function: the scene's way, not a second way of this package
                rec, a, said = lane
                if len(rec.get('seconds') or []) < 2 or rec.get('deterministic') is None:
                    raise RuntimeError('the data lane\'s run of the program (kit/channels.py run_program) did not finish two runs: %s'
                                       % '; '.join(rec.get('problems') or said)[-400:])
                same = exact = bool(rec['deterministic'])
                more = [q for q in rec.get('problems') or [] if 'different bytes' not in q]
                rows = [dict(channel='(every file of the data folder, by its SHA-256)', max=None, same=same)]
                res = [dict(kind='program', title='The program run twice, as the scene runs it', ok=same, rows=rows, same_bytes=exact,
                            how='kit/channels.py run_program', lane=dict(ok=rec.get('ok'), problems=rec.get('problems'), seconds=rec.get('seconds')),
                            table=dict(cols=cols, rows=rows),
                            says='`out/%s` was run as the data lane runs it (kit/channels.py run_program: twice, each time from the folder above '
                                 'out/, the kit on the path, one thread, %s s for a run): the two runs wrote %s.%s' % (
                                     name, limit, 'the same bytes' if same else 'DIFFERENT bytes',
                                     ' The lane\'s own check of what was written adds: %s.' % '; '.join(more)[:400] if more else ''))]
                if not (a / 'channels.npz').is_file():     # the lane's function takes away a result it does not accept: one plain run for the comparison below
                    a = run_program(folder, scratch / 'b', name, limit, contract=con)
            else:
                a = run_program(folder, scratch / 'a', name, limit, contract=con)
                b = run_program(folder, scratch / 'b', name, limit, contract=con)
                same, rows = _same_data(a, b)
                exact = bytes_used(a) == bytes_used(b)
                res = [dict(kind='program', title='The program run twice, as the scene runs it', ok=same, rows=rows, same_bytes=exact,
                            how='python3 out/' + name, table=dict(cols=cols, rows=rows),
                            says=plain + '`python3 out/%s`, run twice, wrote %s.' % (name, ('the same data both times' + (', byte for byte' if exact else
                                                                             ' (the same numbers; the files differ in their bytes)')) if same else
                                                                             'different data: %s' % ', '.join(r['channel'] for r in rows if not r['same'])[:200]))]
            if D is not None:
                same, rows = _same_data(a, data, named if spec.get('pinned') else None)      # with every file the program keeps beside its channels
                exact = bytes_used(a) == bytes_used(data)
                prov = bool(D.meta.get('provisional'))
                res.append(dict(kind='program', title='The data the film was made from against the program', ok=None if prov else same, rows=rows,
                                same_bytes=exact, table=dict(cols=cols, rows=rows),
                                says=(('The data of the film is what the program gives' + (', byte for byte.' if exact else
                                       ' (the same numbers; the files differ in their bytes).')) if same else
                                      'The data of the film is not what the program gives now: %s.' % ', '.join(r['channel'] for r in rows if not r['same'])[:200])
                                + (' The data of the film is marked provisional: it is a first plain version, not the program\'s.' if prov else '')))
            return res
        part('program', 'The program run twice', twice)
        part('protocol', 'The tests of the program', lambda: check_program(
            scratch / 'a' / 'out' / name if (scratch / 'a' / 'out' / name).is_file() else prog, data=data if D is not None else None,
            seconds=spec.get('seconds'), rates=spec.get('rates'), rate=D.rate if D is not None else None, log=lambda *a: None, keep=False))
    elif spec.get('program_tests', True):
        found.append(dict(kind='program', title='The program', ok=False, error='the run has no program beside its data: only the data itself is checked'))
    table = (contract.get('proof') or {}).get('ranges') if isinstance(contract.get('proof'), dict) else None
    if D is not None and table:
        part('ranges', 'Stated ranges', lambda: ranges(D, table, name='ranges the contract states', keep=False))
    bound = [c.get('name') for c in (contract.get('data') or {}).get('channels') or [] if isinstance(c, dict) and c.get('kind') != 'free']
    for s in shots if spec.get('picture', True) else []:
        sid, pics = s['id'], _pictures_of(s, at)
        if s.get('led') is False:                          # the contract marks the shots the data leads, and this is not one
            found.append(dict(kind='picture', title='The picture against the data: %s' % sid, ok=None,
                              says='The contract does not mark this shot as led by the data: its picture is not held against it.'))
            continue
        pairs = sum(1 for f in pics if f + 1 in pics)
        ask = None
        if pairs < 8 and int(spec.get('burst', 0)) > 0 and s.get('blend') and D is not None:
            a, b = busiest(D, bound, s['frames'], s.get('frames_before', 0), fps, int(spec['burst']))
            ask = dict(dir=str(out / ('burst_%s' % sid)), frames=(a, b), width=int(spec.get('burst_width', 640)), samples=int(spec.get('burst_samples', 16)),
                       seconds=int(spec.get('burst_s', 600)))
        if D is not None and s.get('blend') and (pairs >= 8 or ask):
            def pict(s=s, sid=sid, pics=pics, ask=ask):
                use = list(range(ask['frames'][0], ask['frames'][1] + 1)) if ask else choose_frames(pics, int(spec.get('most_frames', 1000)), int(spec.get('block', 120)))
                track = predict(at(s['blend']), data, at(spec['contract']), sid, out / ('track_%s.json' % sid), frames=use, blender=spec.get('blender'),
                                seconds=int(spec.get('track_s', 900)), log=log, frames_before=s.get('frames_before', 0), burst=ask)
                kind = s.get('kind')
                if ask:
                    made = track.get('burst') or {}
                    pics = {int(f): os.path.join(made.get('dir') or ask['dir'], '%04d.png' % int(f)) for f in made.get('frames') or []}
                    kind = 'a burst rendered for this check: %s, %s samples' % ('x'.join(str(v) for v in made.get('size') or []), made.get('samples'))
                if kind == 'farm':
                    _check_farm(s.get('farm_source'), sid, at(s['blend']), pics, use, contract.get('resolution'))
                r = picture(pics, track, width=int(spec.get('width', 960)), jobs=spec.get('jobs'), ffmpeg=spec.get('ffmpeg'), keep=False)
                seen = _followed(track, use)               # not the frames that were asked for: the ones the tracker got to before its clock ran out
                r['pictures'] = dict(kind=kind, frames=len(seen), asked=len(use), of=len(pics), spans=spans(seen), shot_frames=s.get('frames'), note=s.get('note'),
                                     error=(track.get('burst') or {}).get('error'))
                r['track'] = dict(notes=track.get('notes'), channels=track.get('channels'), file='track_%s.json' % sid,
                                  frames_before=track.get('frames_before'), exposure_middle=track.get('exposure_middle'))
                _picture_words(r)
                if ask and not spec.get('keep_burst'):
                    shutil.rmtree(ask['dir'], ignore_errors=True)
                return r
            part('picture', 'The picture against the data: %s' % sid, pict)
            if found and found[-1].get('kind') == 'picture' and isinstance(found[-1].get('camera'), dict):
                found.insert(len(found) - 1, camera_result(found[-1]['camera'], sid))      # a row of its own: it needs no picture and no lens
            if found and found[-1].get('kind') == 'picture' and found[-1].get('rows') and not found[-1].get('not_checked') and spec.get('character', True):
                # how the picture moves, as a description: what the data predicts, what the frames show, and a reference film beside it
                part('character', 'The character of the motion in the picture: %s' % sid,
                     lambda r=found[-1], sid=sid: picture_character(r, fps, shot=sid, reference=refs, keep=False))
        elif D is not None:
            found.append(dict(kind='picture', title='The picture against the data: %s' % sid, ok=False,
                              error='no %s for this shot%s' % ('saved shot file' if not s.get('blend') else 'rendered frames that follow each other',
                                                               '; ' + s['note'] if s.get('note') else '')))
    film_file = at(spec.get('film'))
    if D is not None and shots and spec.get('telemetry', True):
        ready = at(spec.get('film_ready'))
        limit = time.time() + float(spec.get('film_wait_s', 0))
        while film_file and ready and not os.path.exists(ready) and time.time() < limit:      # the scene's film is being made beside this task
            time.sleep(5)
        usable = bool(film_file and os.path.isfile(film_file) and (not ready or os.path.exists(ready)))
        for s in [s for s in shots if s.get('led') is not False]:
            def tele(s=s):
                r = telemetry.film(D, (1, int(s['frames'])), out / ('telemetry_%s' % s['id']), contract=at(spec.get('contract')), fps=fps,
                                   beside=film_file if usable else None, film_start=int(s.get('film_start', 0)), jobs=spec.get('jobs'),
                                   ffmpeg=spec.get('ffmpeg'), log=log, frames_before=int(s.get('frames_before', 0)))
                for f in (out / ('telemetry_%s' % s['id'])).glob('[0-9]*.png'):      # the pictures are in the film; a thousand of them are not kept twice
                    f.unlink()
                return dict(kind='telemetry', title='The telemetry film: %s' % s['id'], ok=None if not r.get('error') else False, error=r.get('error'),
                            film=os.path.relpath(r['file'], out) if r.get('file') else None, beside=os.path.relpath(r['beside'], out) if r.get('beside') else None,
                            rows=r.get('rows'), left_out=r.get('left_out'), frames=r.get('frames'), seconds=r.get('seconds'), covered=r.get('covered'),
                            says='%d frames (%.3f s to %.3f s of the scene), the channels %s%s%s%s.' % (
                                r['frames'][1] - r['frames'][0] + 1, r['seconds_of'][0], r['seconds_of'][1], ', '.join(r.get('rows') or []),
                                '; beside the film in beside.mp4' if r.get('beside') else
                                '; the scene\'s film was not there to put it beside' if film_file and not usable else
                                '; ' + str(spec['film_note']) if spec.get('film_note') else '',
                                '; left out for want of room: %s' % ', '.join(r['left_out']) if r.get('left_out') else '',
                                '' if r.get('covered') else '; the data does not cover the whole shot (it holds %.3f s to %.3f s)' % tuple(r['data_covers'])))
            part('telemetry', 'The telemetry film: %s' % s['id'], tele)
    shutil.rmtree(scratch, ignore_errors=True)
    left = [words for key, words in (('program_tests', 'the runs and the tests of the program'), ('picture', 'the picture against the data'),
                                     ('telemetry', 'the telemetry film')) if spec.get(key) is False]
    rep = report(out, found, title='Proof of %s' % (spec.get('run') or 'the scene'),
                 intro='Made by `kit/proofs.py all` for the run `%s`: what could be checked without a person. "as expected" means a stated expectation was '
                       'met; "not as expected" that it was not; "did not run" that the evidence is missing (it counts against the run like a failed '
                       'expectation); "NO VERDICT" that a check which owes a verdict could not give one (the picture of a shot the data moves, with too '
                       'little confirmed): what it was to show is then NOT shown; "not checked" that the lens of the shot bends lines, so that its picture '
                       'part says nothing and the row of the camera stands alone; "a report" is for a reader to judge.%s%s' % (
                           spec.get('run') or '', ' Left out on request: %s.' % '; '.join(left) if left else '',
                           ' ' + str(spec['release_note']) if spec.get('release_note') else ''))
    done = dict(rep, seconds=round(time.time() - t0, 1), run=spec.get('run'), shots=[s['id'] for s in shots],
                bytes=bytes_used(data, prog, named) if have else {})
    (out / 'done.json').write_text(json.dumps(done, indent=1) + '\n')
    log('proof: %d tests, %s%s; %.0f s' % (rep['tests'], 'nothing against' if not rep['failed'] else 'not as expected: ' + '; '.join(rep['failed']),
                                         '; NO VERDICT: ' + '; '.join(rep['open']) if rep.get('open') else '', done['seconds']))
    return 0


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog='proofs.py', description='Tests of a simulation program and of the picture against its data.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('run', help='everything a program declares, and the report')
    a.add_argument('program')
    a.add_argument('--out')
    a.add_argument('--data')
    a.add_argument('--seconds', type=float)
    a = sub.add_parser('noise', help='where a program draws random numbers')
    a.add_argument('program')
    a = sub.add_parser('frames', help='the picture of a shot against its data')
    a.add_argument('where')
    a.add_argument('--shot')
    a.add_argument('--channel', action='append')
    a.add_argument('--box', action='append', help='x0,y0,x1,y1 in shares of the frame from the top left; may be given several times')
    a.add_argument('--out')
    a.add_argument('--width', type=int, default=960)
    a.add_argument('--jobs', type=int)
    a.add_argument('--blender')
    a.add_argument('--ffmpeg')
    a.add_argument('--burst', type=int, default=48, help='frames to render where the shot has no rendered frames that follow each other; 0: never')
    a = sub.add_parser('character', help='how a camera channel of the data moves the picture, before anything is rendered')
    a.add_argument('data', help='the data folder (out/data)')
    a.add_argument('--camera', required=True, help='the pose channel of the camera')
    a.add_argument('--fov', type=float, required=True, help='degrees the picture covers across')
    a.add_argument('--points', nargs='*', default=[], help='x,y,depth: the pixel where a point is seen at rest and its metres along the view (or far); '
                                                          'at:X,Y,Z: its own coordinates')
    a.add_argument('--carrier', help='the pose channel of the thing the points are fixed to (default: the world)')
    a.add_argument('--size', default='1920x1080')
    a.add_argument('--fps', type=float, default=24.0)
    a.add_argument('--frames', help='A:B, frames of a shot')
    a.add_argument('--frames-before', type=int, default=0)
    a.add_argument('--seconds', help='A:B, seconds of the scene (default: all the data)')
    a.add_argument('--rate', type=float, help='pictures a second to sample at (default: --fps)')
    a.add_argument('--reference', help='a reference pack, or its folder of measures, to set beside')
    a.add_argument('--cutoff', type=float, default=CUTOFF, help='times a second: what is faster is the fast part of the motion (default 1)')
    a.add_argument('--bands', help='lo:hi,lo:hi,...,lo: the bands of the fast part, a second (default: octaves from the cut-off up to half the pictures a second)')
    a.add_argument('--out', help='a folder for PROOF.md, proof.json and the plots')
    a = sub.add_parser('all', help='the proof run of a scene')
    a.add_argument('spec')
    a.add_argument('out')
    o = ap.parse_args(argv)
    if o.cmd == 'run':
        out = o.out or os.path.dirname(os.path.abspath(o.program))
        found = check_program(o.program, out, data=o.data, seconds=o.seconds)
        bad = [r for r in found if r.get('ok') is False]
        print('proof: %d tests, %d not as expected; %s' % (len(found), len(bad), os.path.join(out, 'PROOF.md')))
        return 1 if bad else 0
    if o.cmd == 'noise':
        r = no_hidden_noise(Path(o.program).read_text())
        for s in r['sources']:
            print('%5d  %-14s %-28s %s' % (s['line'], s['kind'], s['call'], s['seed'] or ''))
        print(r['says'])
        return 0
    if o.cmd == 'frames':
        chans = [c for v in o.channel or [] for c in v.split(',') if c]
        boxes = [[float(x) for x in b.split(',')] for b in o.box or []]
        r = frames_check(o.where, o.shot, out=o.out, channels=chans or None, boxes=boxes or None, width=o.width, jobs=o.jobs, blender=o.blender, ffmpeg=o.ffmpeg,
                         burst=o.burst)
        out = Path(o.out or 'proof_frames_%s' % r.get('shot'))
        report(out, [r], title='The picture of %s against its data' % r.get('shot'))
        print(table_md(r['table']['cols'], r['rows']) if r.get('rows') else '')
        print(r['says'])
        return 0
    if o.cmd == 'character':
        pts = []
        for p in o.points:
            v = p.split(':', 1)[1].split(',') if p.startswith('at:') else p.split(',')
            pts.append(('at',) + tuple(float(x) for x in v[:3]) if p.startswith('at:') else
                       (float(v[0]), float(v[1]), None if len(v) < 3 or v[2].strip().lower() in ('far', 'inf', '') else float(v[2])))
        pair = lambda s: tuple(float(x) for x in s.split(':')) if s else None
        found = character_of_data(o.data, o.camera, o.fov, pts or None, carrier=o.carrier, size=tuple(int(x) for x in o.size.lower().split('x')), fps=o.fps,
                                  frames=pair(o.frames), frames_before=o.frames_before, seconds=pair(o.seconds), rate=o.rate, reference=o.reference,
                                  cutoff=o.cutoff, bands=[tuple(float(x) if x.strip() else None for x in (b.split(':') + [''])[:2])
                                                          for b in o.bands.split(',')] if o.bands else None, keep=False)
        for r in found:
            print('## %s\n\n%s\n' % (r['title'], r['says']))
            if r.get('rows'):
                print(table_md(r['table']['cols'], r['rows']) + '\n')
        if o.out:
            report(o.out, found, title='The character of the motion in the picture', intro='A description of a motion: the proof does not judge by it.')
        return 0
    return all_of(o.spec, o.out)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
