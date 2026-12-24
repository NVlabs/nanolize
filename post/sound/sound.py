"""Onboard rally sound for the 40-second rally shot.

The engine, drivetrain, tyres and wiper follow the simulated vehicle channels.
Roadside reflections and transient sounds use the timing in events.jsonl.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import soundcheck

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("channels", type=Path, help="Vehicle simulation channels.npz")
cli.add_argument("output", type=Path, help="Project output directory")
cli.add_argument("--weather", choices=("rainy", "dry", "sunny"), default="rainy")
args = cli.parse_args()
mix_settings = {"weather": "rain" if args.weather == "rainy" else "dry"}
if not args.channels.is_file():
    cli.error(f"Missing channels file {args.channels}")
folder = args.output / "sound"
if folder.exists():
    cli.error(f"{folder} already exists. Choose an output directory without a sound folder.")

R = 48000
# The final mix uses one calibration for all three skies. Determine master
# gain with the rain stems, then switch the weather-dependent stems at mixdown.
PIC = {"frames": 960, "settings": {"weather": "rain"}, "targets": {"lufs": -18}}
N = int(PIC['frames']) * 2000
TS = np.arange(N) / R
FREQ = np.fft.rfftfreq(N, 1.0 / R)
LEFT, RIGHT = (0, 2), (1, 3)                    # wheels: FL, FR, RL, RR


# ------------------------------------------------------------------ helpers
def rng(*key):
    h = hashlib.sha256(repr(key).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], 'little'))


def curve(freq, lo=None, hi=None, n=2):
    h = np.ones(len(freq))
    if lo:
        h *= 1.0 / np.sqrt(1.0 + (lo / np.maximum(freq, 1e-6)) ** (2 * n))
    if hi:
        h *= 1.0 / np.sqrt(1.0 + (freq / hi) ** (2 * n))
    return h


def band(x, lo=None, hi=None, n=2):
    return np.fft.irfft(np.fft.rfft(x) * curve(FREQ, lo, hi, n), N)


def noise(key, lo=None, hi=None, n=2):
    y = band(rng('noise', key).standard_normal(N), lo, hi, n)
    return y / y.std()


def crackle(key, lo, hi, power=3.0):
    """Noise with heavy tails (grit, patter): seldom large values."""
    x = rng('crackle', key).standard_normal(N)
    y = band(np.sign(x) * np.abs(x) ** power, lo, hi)
    return np.clip(y / y.std(), -6.0, 6.0)


def gnoise(g, length, lo=None, hi=None, n=2):
    """A short piece of band noise for a grain (unit level)."""
    m = length + 2048
    x = g.standard_normal(m)
    y = np.fft.irfft(np.fft.rfft(x) * curve(np.fft.rfftfreq(m, 1.0 / R), lo, hi, n), m)[1024:1024 + length]
    return y / max(y.std(), 1e-12)


def hilb(y):
    """The envelope of a short piece: the size of its analytic signal."""
    n = len(y)
    m = n + 2048 + (n % 2)
    Y = np.fft.fft(np.concatenate([y, np.zeros(m - n)]))
    h = np.zeros(m)
    h[0] = h[m // 2] = 1.0
    h[1:m // 2] = 2.0
    return np.abs(np.fft.ifft(Y * h))[:n]


def even(y, seconds=0.003):
    """A piece of noise at an even level: divided by its own envelope (smoothed over `seconds`), so that the decay
    laid on it afterwards is that decay and nothing in it starts a second time. One channel comes back at unit
    level; two channels keep their balance and have unit level together."""
    e = calm(hilb(y) if y.ndim == 1 else np.sqrt(hilb(y[:, 0]) ** 2 + hilb(y[:, 1]) ** 2), seconds)
    return y / e if y.ndim == 1 else y / e[:, None]


def calm(e, seconds):
    """An envelope smoothed over `seconds`, never under a tenth of its middle value, as the divisor for unit level."""
    k = max(3, int(seconds * R))
    ker = np.hanning(k + 2)[1:-1]
    ker /= ker.sum()
    e = np.convolve(np.pad(e, (k // 2, k - 1 - k // 2), mode='edge'), ker, mode='valid')
    return np.maximum(e, 0.1 * np.median(e)) / np.sqrt(2.0)


def bite(length):
    """The first milliseconds of a start, twice as large and gone after five: what comes after it is no second start."""
    n = np.arange(length) / R
    return (1.0 - np.exp(-n / .0003)) * (1.0 + 1.2 * np.exp(-n / .0025))


def env(length, attack, decay):
    n = np.arange(length) / R
    return (1.0 - np.exp(-n / attack)) * np.exp(-n / decay)


def modes(g, length, spec):
    """Damped modes that start at phase zero. spec: [(lowest, highest, decay seconds, amplitude)], the frequency
    of each drawn from the grain's own seed."""
    n = np.arange(length) / R
    y = np.zeros(length)
    for lo, hi, dec, a in spec:
        f = g.uniform(lo, hi)
        y += a * np.sin(2 * np.pi * f * n) * np.exp(-n / dec)
    return y


def pan(side):
    a = (float(np.clip(side, -1, 1)) + 1.0) * np.pi / 4
    return np.cos(a), np.sin(a)


def put(buf, t, grain, side, own=0.0, g=None):
    """Add a grain (one channel) at the pair round(48000 t), from its side."""
    i = int(round(R * t))
    if i >= N or i < 0:
        return
    k = min(len(grain), N - i)
    grain = grain * np.minimum(1.0, (len(grain) - np.arange(len(grain))) / (0.15 * len(grain)))    # no grain ends on a step
    l, r = pan(side)
    buf[i:i + k, 0] += l * grain[:k]
    buf[i:i + k, 1] += r * grain[:k]


FADE = np.minimum(1.0, TS / 0.4) * np.minimum(1.0, (N / R - TS) / 0.6)
FADE = np.clip(FADE, 0.0, 1.0)

# ------------------------------------------------------------------ the data
Z = np.load(args.channels, allow_pickle=False)
RATE = float(Z['rate'])
T0 = float(Z['t0'])
CH = {k[2:]: np.asarray(Z[k], float) for k in sorted(Z.files) if k.startswith('c_')}
TC = T0 + np.arange(len(CH['speed'])) / RATE


def up(c):
    """A channel (or a row computed from one) at every sample."""
    c = np.asarray(c, float)
    if c.ndim == 1:
        return np.interp(TS, TC, c)
    return np.stack([np.interp(TS, TC, c[:, j]) for j in range(c.shape[1])], axis=1)


def box(c, seconds):
    """A moving mean over a channel at its own rate."""
    k = max(1, int(round(seconds * RATE)))
    if k == 1:
        return np.asarray(c, float)
    ker = np.ones(k) / k
    c = np.asarray(c, float)
    if c.ndim == 1:
        return np.convolve(np.pad(c, (k // 2, k - 1 - k // 2), mode='edge'), ker, mode='valid')
    return np.stack([box(c[:, j], seconds) for j in range(c.shape[1])], axis=1)


def ddt(c):
    return np.gradient(np.asarray(c, float), axis=0) * RATE


EVENTS = []
for _i, _line in enumerate((HERE / 'events.jsonl').read_text(encoding='utf-8').splitlines()):
    if _line.strip():
        _e = json.loads(_line)
        _e['_key'] = _e.get('id', _i)
        EVENTS.append(_e)


def events(kind):
    return [e for e in EVENTS if e.get('kind') == kind and 0 <= float(e['t']) < N / R]


SPEED = up(CH['speed'])
SP = SPEED / 34.0
TORQUE = up(box(CH['torque'], 0.012))
LOADPOS = np.clip(TORQUE / 415.0, 0.0, 1.0)
LOADNEG = np.clip(-TORQUE / 45.0, 0.0, 1.0)
THR = up(box(CH['throttle'], 0.03))
WLOAD = up(box(CH['load'], 0.01))                                   # N on each tyre
SIDELOAD = np.stack([np.sqrt(np.clip((WLOAD[:, LEFT[0]] + WLOAD[:, LEFT[1]]) / 6600.0, 0, 3)),
                     np.sqrt(np.clip((WLOAD[:, RIGHT[0]] + WLOAD[:, RIGHT[1]]) / 6600.0, 0, 3))], axis=1)
KIND_W = {0: 0.0, 2: 0.22, 5: 0.8, 6: 1.0, 13: 0.15, 16: 0.75}      # asphalt, patch, dirt, mud, standing water, leaves
_kw = np.vectorize(lambda v: KIND_W.get(int(round(v)), 0.3))(CH['tyre_kind'])
LOOSE = up(box(_kw, 0.03))                                          # how loose the ground under each tyre is
WASH = up(CH['wash'])


def lifts():
    """1 while the car stands on the road. Between each event `light` and the `land` after it: the share of the
    car's weight that its four tyres carry (smoothed over 30 ms), to the power 1.5; back at 1 on the landing."""
    total = CH['load'].sum(axis=1)
    contact = np.clip(box(total, 0.03) / float(np.median(total)), 0.0, 1.0) ** 1.5
    win = np.zeros(len(TC))
    lands = sorted(float(e['t']) for e in events('land'))
    for e in events('light'):
        t1 = float(e['t'])
        t2 = min([t for t in lands if t > t1] or [t1 + 0.3])
        win = np.maximum(win, np.clip((TC - (t1 - 0.06)) / 0.06, 0, 1) * np.clip((t2 + 0.04 - TC) / 0.04, 0, 1))
    return up(1.0 - win * (1.0 - contact))


LIFT = lifts()

TRACKS = []


def track(name, what, x, level_db, kind, src, **more):
    x = np.asarray(x, float)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    if kind == 'continuous':                                        # a long wave reaches both microphones alike:
        mid, side = 0.5 * (x[:, 0] + x[:, 1]), 0.5 * (x[:, 0] - x[:, 1])
        side = np.fft.irfft(np.fft.rfft(side) * curve(FREQ, lo=500.0, n=2), N)    # what differs between them is the short waves
        x = np.stack([mid + side, mid - side], axis=1)
    c = 0.2                                                         # the camera's two microphones sit close together:
    x = np.stack([x[:, 0] + c * x[:, 1], x[:, 1] + c * x[:, 0]], axis=1) / np.sqrt(1 + c * c)   # each hears the other side too
    TRACKS.append(dict(name=name, what=what, x=x * FADE[:, None], level=level_db, kind=kind, src=src, more=more))


# ================================================================== continuous tracks
def engine():
    fr = up(box(CH['revs'], 0.008)) / 60.0                          # turns a second
    ph = 2 * np.pi * np.cumsum(fr) / R
    bright = 0.3 + 0.7 * LOADPOS
    level = (0.2 + 0.8 * LOADPOS ** 0.9 + 0.08 * LOADNEG) * (fr / 100.0) ** 0.8
    g = rng('engine')

    def shell(f):
        """What the block, the bulkhead and the cabin do to a partial at f Hz: fixed resonances the partials slide through."""
        h = 0.22
        for f0, w, a in [(140, 55, 1.0), (330, 85, 0.85), (620, 130, 0.6), (1100, 220, 0.4), (2100, 420, 0.22)]:
            h = h + a / (1.0 + ((f - f0) / w) ** 2)
        return h / np.sqrt(1.0 + (f / 1800.0) ** 2)

    even = {2: 1.0, 4: .7, 6: .5, 8: .35, 10: .25, 12: .18}
    odd = {1: .3, 3: .25, 5: .18, 7: .14, 9: .1, 11: .08}
    half = {0.5: .12, 1.5: .1, 2.5: .08, 3.5: .07}
    out = np.zeros((N, 2))
    for k in [0.5 * j for j in range(1, 25)]:
        a = even.get(k, odd.get(k, half.get(k, 0.05)))
        amp = a * shell(k * fr) * bright ** (k / 5.0)
        p0 = g.uniform(0, 2 * np.pi)
        for c in range(2):
            out[:, c] += amp * np.sin(k * ph + p0 + g.uniform(-0.35, 0.35))
    uneven = 1.0 + 0.1 * noise('engine uneven', 12, 70)             # no two firings are quite alike
    mech = (0.5 + 0.5 * np.cos(2 * ph)) ** 2
    both = noise('engine mech', 350, 3200)
    for c in range(2):
        out[:, c] = out[:, c] * uneven + 0.9 * (0.5 * both + 0.85 * noise(('engine mech', c), 350, 3200)) * mech * bright ** 1.4
    out *= level[:, None]
    return out * (0.5586 / np.sqrt(np.mean(out ** 2)))


def exhaust():
    fr = up(box(CH['revs'], 0.008)) / 60.0
    ph = 2 * np.pi * np.cumsum(fr) / R
    level = (0.1 + 0.9 * LOADPOS) * (fr / 100.0) ** 0.5
    over = LOADNEG * np.clip((fr - 70.0) / 30.0, 0, 1)             # the overrun: fuel burning in the pipe
    g = rng('exhaust')
    out = np.zeros((N, 2))
    pulse = np.clip(np.sin(2 * ph + 0.7), 0, 1) ** 3
    slow = np.clip(np.sin(ph + 0.2), 0, 1) ** 6
    parts = [(0.5, .4), (1, .55), (1.5, .3), (2, 1.0), (3, .12), (4, .16)]
    p0 = [g.uniform(0, 2 * np.pi) for _ in parts]
    both = noise('exhaust pulse', 50, 520)
    for c in range(2):
        tone = np.zeros(N)
        for (k, a), q in zip(parts, p0):
            tone += a * np.sin(k * ph + q + g.uniform(-0.4, 0.4))
        out[:, c] = (0.6 * tone + 1.3 * (0.8 * both + 0.6 * noise(('exhaust pulse', c), 50, 520)) * pulse) * level \
            + 1.1 * noise(('exhaust burble', c), 70, 900) * slow * over
    g2 = rng('exhaust pops')                                        # unburnt fuel going off in the pipe when the driver lifts:
    k = int(16 * N / R)                                             # at uneven intervals, never on the throttle, no two alike
    tp = np.sort(g2.uniform(0, N / R, k))
    ov = np.interp(tp, TS[::96], over[::96])
    keep = g2.uniform(0, 1, k) < 0.9 * ov
    for j in np.flatnonzero(keep).tolist():
        gg = rng('pop', j)
        L = int(0.09 * R)
        y = gnoise(gg, L, gg.uniform(70, 160), gg.uniform(700, 1800)) * env(L, .0004, gg.uniform(.006, .02)) \
            + 0.8 * modes(gg, L, [(60, 130, gg.uniform(.02, .04), 1.0)])
        y *= 1.2 * ov[j] * gg.uniform(0.5, 1.4) * np.minimum(1.0, (L - np.arange(L)) / (0.15 * L))
        i = int(tp[j] * R)
        m = min(L, N - i)
        out[i:i + m, 0] += y[:m] * gg.uniform(0.8, 1.0)
        out[i:i + m, 1] += y[:m] * gg.uniform(0.8, 1.0)
    return out


def whine():
    f = 22.6 * up(box(CH['speed'], 0.01))
    ph = 2 * np.pi * np.cumsum(f) / R
    level = (0.18 + 0.82 * np.abs(np.clip(TORQUE / 415.0, -0.4, 1.0)) ** 0.7) * np.clip(SP, 0, 1.2) ** 0.6
    shaft = ph / 11.0                                               # the shaft the pinion sits on: eleven teeth a turn
    wob = 1.0 + 0.18 * np.sin(shaft)
    mesh = 2 * np.pi * np.cumsum(17.0 * up(box(CH['revs'], 0.008)) / 60.0) / R    # the engaged pair: seventeen teeth on the input shaft
    out = np.zeros((N, 2))
    for c, off in enumerate((0.0, 0.9)):
        out[:, c] = (np.sin(ph + off) + 0.33 * np.sin(2 * ph + 1.3 * off + 0.4) + 0.12 * np.sin(3 * ph + off)) * wob * level \
            + 0.4 * np.sin(mesh + 0.7 * off) * level
    return out


def tyre_roar():
    out = np.zeros((N, 2))
    for c in range(2):
        low = noise(('roar low', c), 28, 190)
        mid = noise(('roar mid', c), 190, 950)
        out[:, c] = (low + 0.7 * mid * np.clip(SP, 0, 1.3)) * np.clip(SP, 0, 1.3) ** 1.5 * SIDELOAD[:, c] * LIFT
    return out


def wet_hiss():
    out = np.zeros((N, 2))
    hard = 1.0 - 0.6 * np.clip(LOOSE, 0, 1)
    for c, ws in enumerate((LEFT, RIGHT)):
        h = 0.5 * (hard[:, ws[0]] + hard[:, ws[1]])
        out[:, c] = noise(('wet hiss', c), 1300, 4200) * np.clip(SP, 0, 1.3) ** 2 * LIFT * SIDELOAD[:, c] * h
    return out


def dry_tread():
    out = np.zeros((N, 2))
    for c in range(2):
        out[:, c] = noise(('dry tread', c), 500, 2600) * np.clip(SP, 0, 1.3) ** 1.7 * SIDELOAD[:, c]
    return out


def puddle_spray():
    w = up(box(np.sqrt(np.clip(CH['tyre_water'] / 0.02, 0, 3)), 0.03))
    out = np.zeros((N, 2))
    for c, ws in enumerate((LEFT, RIGHT)):
        out[:, c] = noise(('puddle', c), 380, 3800) * (w[:, ws[0]] + w[:, ws[1]]) * np.clip(SP, 0, 1.3)
    return out


def loose_ground():
    out = np.zeros((N, 2))
    for c, ws in enumerate((LEFT, RIGHT)):
        w = LOOSE[:, ws[0]] + LOOSE[:, ws[1]]
        out[:, c] = (crackle(('loose patter', c), 700, 3800) * 0.8 + noise(('loose low', c), 90, 650)) * w \
            * np.clip(SP, 0, 1.3) ** 0.8
    return out


def wind():
    drift = up(box(CH['drift'], 0.05))
    out = np.zeros((N, 2))
    for c, sgn in enumerate((-1.0, 1.0)):
        out[:, c] = (noise(('wind', c), 60, 520, 1) * np.clip(SP, 0, 1.3) ** 2
                     + 0.22 * noise(('wind seal', c), 1500, 4200) * np.clip(SP, 0, 1.3) ** 3) * (1.0 + 2.0 * sgn * drift)
    return out


def rain():
    """Single drops on the glass in front and on the roof overhead: a count of ticks whose rate follows the speed."""
    out = np.zeros((N, 2))
    spd = CH['speed'] / 34.0
    classes = [('glass a', 520.0, 0.3, (-0.75, 0.85), True), ('glass b', 300.0, 0.3, (-0.75, 0.85), True),
               ('roof a', 330.0, 0.55, (-1.0, 1.0), False), ('roof b', 210.0, 0.55, (-1.0, 1.0), False)]
    for name, top, rest, span, glass in classes:
        g = rng('rain', name)
        k = int(top * 1.35 * N / R)
        t = np.sort(g.uniform(0, N / R, k))
        rate = (rest + (1 - rest) * np.interp(t, TC, spd)) / 1.35
        keep = g.uniform(0, 1, k) < rate
        amp = np.minimum(np.exp(g.normal(0, 0.7, k)), 3.5)             # a drop is only so big
        side = g.uniform(span[0], span[1], k)
        if glass:
            amp = amp * (1.0 - 0.85 * np.interp(t, TC, CH['wash']))
        t, amp, side = t[keep], amp[keep], side[keep]
        i = np.minimum((t * R).astype(int), N - 1)
        a = (side + 1) * np.pi / 4
        kl = 700
        n = np.arange(kl) / R
        if name == 'glass a':
            ker = gnoise(g, kl, 2600, 9500) * np.exp(-n / 0.0011)
        elif name == 'glass b':
            ker = gnoise(g, kl, 1500, 6000) * np.exp(-n / 0.0022) + 0.6 * np.sin(2 * np.pi * 3150 * n) * np.exp(-n / 0.0016)
        elif name == 'roof a':
            ker = 0.8 * np.sin(2 * np.pi * 540 * n) * np.exp(-n / 0.004) + 0.5 * np.sin(2 * np.pi * 1330 * n) * np.exp(-n / 0.0025) \
                + 0.5 * gnoise(g, kl, 400, 2400) * np.exp(-n / 0.002)
        else:
            ker = 0.8 * np.sin(2 * np.pi * 770 * n) * np.exp(-n / 0.0035) + 0.6 * gnoise(g, kl, 600, 3000) * np.exp(-n / 0.0018)
        kf = np.fft.rfft(ker, N)
        for c, w in enumerate((np.cos(a), np.sin(a))):
            train = np.zeros(N)
            np.add.at(train, i, amp * w)
            out[:, c] += np.fft.irfft(np.fft.rfft(train) * kf, N)
    return out / 3.0


def suspension():
    v = ddt(box(CH['susp'], 0.004))
    acc = ddt(v)
    va = up(np.abs(v))
    au = up(acc)
    out = np.zeros((N, 2))
    for c, ws in enumerate((LEFT, RIGHT)):
        body = band(au[:, ws[0]] + 0.8 * au[:, ws[1]], 22, 210) / 14.0
        hiss = noise(('damper', c), 130, 800) * (va[:, ws[0]] + va[:, ws[1]]) / 0.5
        out[:, c] = body + 0.5 * hiss
    return out


def rattle():
    acc = CH['seat_acc']
    quick = acc - box(acc, 0.08)
    e = up(np.sqrt((quick ** 2).sum(axis=1))) / 5.0
    hold = up(np.sqrt((acc ** 2).sum(axis=1))) / 12.0
    lvl = np.clip(e, 0, 2.5) ** 1.4 + 0.25 * np.clip(hold, 0, 2)
    thud = band(up(quick[:, 2]), 24, 190) / 4.0
    out = np.zeros((N, 2))
    for c, f in enumerate((277.0, 343.0)):
        buzz = np.sin(2 * np.pi * f * TS) * np.clip(np.sin(2 * np.pi * (f / 6.0) * TS + c), 0, 1) ** 2
        out[:, c] = (crackle(('rattle', c), 1200, 5200, 2.5) + 0.5 * buzz) * lvl + 0.6 * thud
    return out


def brakes():
    b = up(box(CH['brake'], 0.03))
    wheel = 2 * np.pi * np.cumsum(SPEED / (2 * np.pi * 0.31)) / R   # the turning of a wheel of 0.31 m
    judder = 1.0 + 0.3 * np.sin(wheel) + 0.15 * np.sin(8 * wheel)
    out = np.zeros((N, 2))
    common = noise('brake common', 450, 3600)
    low = noise('brake low', 120, 420)
    for c in range(2):
        out[:, c] = (0.7 * common + 0.5 * noise(('brake', c), 700, 5000) + 0.6 * low) * b ** 1.2 * np.clip(SP, 0, 1.3) ** 0.7 * judder
    return out


def slide():
    d = up(box(CH['drift'], 0.03))
    lv = np.clip((np.abs(d) - 0.02) / 0.12, 0, 1.3) * np.clip(SPEED / 24.0, 0, 1.3)
    sgn = np.clip(d / 0.05, -1, 1)
    grip = 1.0 - 0.5 * np.clip(LOOSE.mean(axis=1), 0, 1)
    out = np.zeros((N, 2))
    for c, s in enumerate((1.0, -1.0)):
        out[:, c] = (noise(('slide', c), 330, 2300) * grip + 0.6 * noise(('slide low', c), 90, 420)) * lv * (1.0 + 0.35 * s * sgn)
    return out


def wiper():
    v = up(np.abs(ddt(box(CH['wiper'], 0.006)))) / 4.83
    pos = up(CH['wiper']) / 1.257
    a = (np.clip(0.75 * pos, -1, 1) + 1) * np.pi / 4
    rub = noise('wiper rub', 480, 2600) * np.clip(v, 0, 1.4) ** 1.3
    link = (np.sin(2 * np.pi * 103.0 * TS) + 0.4 * np.sin(2 * np.pi * 206.0 * TS + 0.8)) * np.clip(v, 0, 1.4) * 0.35
    wet = 1.0 + 0.8 * WASH                                          # the blade pushes a sheet of water at the ford
    drag = 2.4 * noise('wiper drag', 170, 800) * np.clip(v, 0, 1.4) ** 1.3 * WASH    # and drags low and thick through the dirty
    return np.stack([(rub * np.cos(a) + 0.6 * link) * wet + drag * np.cos(a),       # sheet, less with every sweep as it clears
                     (rub * np.sin(a) + 0.6 * link) * wet + drag * np.sin(a)], axis=1)


def hands():
    """The gloves working the rim and the column turning under them, left of the camera."""
    rate = ddt(box(CH['steer'], 0.006))
    r = up(np.abs(rate))
    knock = band(up(ddt(rate)), 30, 220) / 60.0
    rub = crackle('glove rub', 600, 3200, 2.0) * np.clip(r / 3.0, 0, 2.5) ** 1.2 + 0.5 * noise('column', 150, 600) * np.clip(r / 3.0, 0, 2.5)
    l, rr = pan(-0.45)
    return np.stack([l * (rub + 0.5 * knock), rr * (rub + 0.5 * knock)], axis=1)


def driver():
    """The driver rocking in the seat: belts, seat shell and the helmet against the headrest, left of the camera."""
    head = box(CH['head'], 0.006)
    v = ddt(head)
    lin = up(np.sqrt((v[:, :3] ** 2).sum(axis=1)))
    rot = up(np.sqrt((v[:, 3:] ** 2).sum(axis=1)))
    lvl = np.clip(lin / 0.12, 0, 3) ** 1.3 + np.clip(rot / 1.2, 0, 3) ** 1.3
    creak = crackle('belt creak', 300, 1900, 2.5) * lvl + 0.6 * noise('seat shell', 80, 320) * lvl
    l, r = pan(-0.6)
    return np.stack([l * creak, r * creak], axis=1)


def turbo():
    """The turbocharger: its whistle rises with the boost that follows the throttle, and the dump valve chatters when
    the driver lifts off with the boost up."""
    thr = box(CH['throttle'], 0.02)
    rv = CH['revs'] / 7000.0
    ua, da = 1 - np.exp(-1 / (RATE * 0.35)), 1 - np.exp(-1 / (RATE * 0.12))
    boost, x = np.zeros(len(thr)), 0.0
    for i, (a, r) in enumerate(zip(thr.tolist(), rv.tolist())):
        want = a * min(1.0, r / 0.6)
        x += (want - x) * (ua if want > x else da)
        boost[i] = x
    lift = np.clip(-ddt(thr), 0, None) / 8.0
    before = np.concatenate([np.full(48, boost[0]), boost[:-48]])  # the boost a tenth of a second earlier
    dump, y, dec = np.zeros(len(thr)), 0.0, np.exp(-1 / (RATE * 0.12))
    for i, (l, b) in enumerate(zip(lift.tolist(), before.tolist())):
        y = max(y * dec, min(1.5, 1.5 * l * b))
        dump[i] = y
    b, d = up(boost), up(box(dump, 0.008))
    ph = 2 * np.pi * np.cumsum(2500.0 + 5500.0 * b) / R
    flutter = 0.55 + 0.45 * np.sin(2 * np.pi * 27.0 * TS)
    out = np.zeros((N, 2))
    for c in range(2):
        out[:, c] = 0.22 * (np.sin(ph + 0.6 * c) + 0.5 * noise(('turbo air', c), 3000, 9000)) * b ** 2 \
            + noise(('dump valve', c), 1200, 7500) * d * flutter
    return out


def mount():
    ang = box(CH['mount'][:, 3:6], 0.004)
    w = ddt(ang)
    al = ddt(w)
    au = up(al)
    wa = up(np.sqrt((w ** 2).sum(axis=1)))
    thud = band(au[:, 0] + au[:, 1] + au[:, 2], 20, 170) / 25.0
    creak = crackle('mount creak', 650, 2800, 2.5) * np.clip(wa / 0.6, 0, 2.5) ** 1.5
    return np.stack([thud + 0.5 * creak, thud + 0.42 * creak], axis=1)


def water_sheet():
    w = WASH ** 0.8
    out = np.zeros((N, 2))
    for c in range(2):
        out[:, c] = (noise(('sheet', c), 260, 5200) + 0.5 * noise(('sheet low', c), 70, 300)) * w
    return out


# ================================================================== tracks made from events
def cabin(buf, name):
    """A hit as it sounds inside the stripped shell: the direct sound first and unchanged, then the panels and the
    glass a few milliseconds later and a short ring. Each track has its own seeded response for each microphone."""
    length = int(0.16 * R)
    n = np.arange(length) / R
    out = np.zeros_like(buf)
    for c in range(2):
        g = rng('cabin', name, c)
        ir = np.zeros(length)
        ir[0] = 1.0
        for _ in range(5):
            ir[int(g.uniform(0.0015, 0.011) * R)] += g.uniform(0.15, 0.35) * (1.0 if g.uniform() < 0.5 else -1.0)
        tail = gnoise(g, length, 120, 3800) * np.exp(-n / 0.03) * np.clip((n - 0.004) / 0.004, 0, 1)
        ir += 0.02 * tail * np.minimum(1.0, (length - np.arange(length)) / (0.2 * length))
        y = np.fft.irfft(np.fft.rfft(buf[:, c]) * np.fft.rfft(ir, N), N)
        over = np.convolve(buf[N - length:, c], ir)[length:]        # what would run past the end does not come round to the start
        y[:len(over)] -= over
        out[:, c] = y
    return out


ROOM = int(0.16 * R)
ROOMS = {}


def steady(u, side, name, seconds=0.003):
    """A steady piece of noise (ROOM samples longer than what is wanted) as it sounds from its side inside the shell:
    through a response built as `cabin` builds one (seeded by `name`), with the shell already full at the first sample, and
    then at an even level as the two microphones hear it together. A decay laid on this afterwards is that decay:
    the shell's answer is in the colour of the noise and starts nothing a second time."""
    if name not in ROOMS:
        irs = []
        n = np.arange(ROOM) / R
        for c in range(2):
            g = rng('cabin', name, c)
            ir = np.zeros(ROOM)
            ir[0] = 1.0
            for _ in range(5):
                ir[int(g.uniform(0.0015, 0.011) * R)] += g.uniform(0.15, 0.35) * (1.0 if g.uniform() < 0.5 else -1.0)
            tail = gnoise(g, ROOM, 120, 3800) * np.exp(-n / 0.03) * np.clip((n - 0.004) / 0.004, 0, 1)
            irs.append(ir + 0.02 * tail * np.minimum(1.0, (ROOM - np.arange(ROOM)) / (0.2 * ROOM)))
        ROOMS[name] = irs
    m = len(u) + ROOM
    U = np.fft.rfft(u, m)
    v = np.stack([w * np.fft.irfft(U * np.fft.rfft(ir, m), m)[ROOM:len(u)] for w, ir in zip(pan(side), ROOMS[name])], axis=1)
    c = 0.2                                                         # the share each microphone hears of the other side (see track)
    e = np.sqrt((hilb(v[:, 0] + c * v[:, 1]) ** 2 + hilb(v[:, 1] + c * v[:, 0]) ** 2) / (1 + c * c))
    return v / calm(e, seconds)[:, None]


def put2(buf, t, y):
    """Add a grain of two channels at the pair round(48000 t)."""
    i = int(round(R * t))
    if i >= N or i < 0:
        return
    k = min(len(y), N - i)
    y = y * np.minimum(1.0, (len(y) - np.arange(len(y))) / (0.15 * len(y)))[:, None]
    buf[i:i + k] += y[:k]


def ev_track(kind, maker, room=True):
    buf = np.zeros((N, 2))
    for e in events(kind):
        maker(buf, e, rng(kind, e['_key']))
    return cabin(buf, kind + maker.__name__) if room else buf


def wipe_grain(buf, e, g):
    L = int(0.09 * R)
    y = modes(g, L, [(150, 260, g.uniform(.012, .02), 1.0), (380, 640, g.uniform(.008, .014), 0.7)]) \
        + 0.8 * gnoise(g, L, g.uniform(500, 900), g.uniform(2400, 4200)) * env(L, .0002, g.uniform(.005, .009))
    y *= env(L, .0002, .05)
    put(buf, e['t'], y * (0.6 + e.get('strength', 0.4)), e.get('side', 0.0))


def shift_grain(buf, e, g):
    up_ = bool(e.get('up'))
    s = float(e.get('side', 0.0))
    L = int(0.03 * R)
    click = gnoise(g, L, g.uniform(2200, 3200), g.uniform(7000, 10000)) * env(L, .00012, g.uniform(.001, .0016)) \
        + modes(g, L, [(2100, 3600, g.uniform(.002, .004), 0.7)])
    put(buf, e['t'], 1.0 * click, np.clip(4.0 * s, -0.8, 0.8))
    L = int(0.28 * R)
    clunk = modes(g, L, [(85, 150, g.uniform(.03, .05), 1.0), (560, 1150, g.uniform(.01, .02), 0.6), (1500, 2400, .006, 0.3)]) \
        + 0.7 * gnoise(g, L, 180, g.uniform(1300, 2200)) * env(L, .0003, g.uniform(.014, .024))
    if up_:                                                         # the cut of the ignition and the charge coming back
        clunk += 0.9 * gnoise(g, L, 60, 480) * env(L, .004, g.uniform(.05, .07))
    else:                                                           # the blip that meets the lower gear
        clunk += 0.6 * gnoise(g, L, 200, 1500) * env(L, .01, g.uniform(.06, .09))
    put(buf, e['t'] + 0.004, 0.75 * clunk * env(L, .0003, .2) * (0.5 + e.get('strength', 0.7)), 1.5 * s)


def bump_grain(buf, e, g):
    L = int(0.3 * R)
    y = modes(g, L, [(52, 96, g.uniform(.035, .055), 1.0), (105, 175, g.uniform(.02, .03), 0.6), (240, 420, .01, 0.3)]) \
        + 0.9 * gnoise(g, L, 80, g.uniform(500, 900)) * env(L, .0003, g.uniform(.014, .022))
    put(buf, e['t'], y * env(L, .0003, .2) * (0.4 + e.get('strength', 0.5)), e.get('side', 0.0) + g.uniform(-.1, .1))


def land_grain(buf, e, g):
    L = int(0.8 * R)
    y = modes(g, L, [(36, 54, g.uniform(.1, .14), 1.0), (68, 112, g.uniform(.06, .08), 0.8), (150, 260, .03, 0.4)]) \
        + 1.0 * gnoise(g, L, 60, 950) * env(L, .0003, g.uniform(.03, .045)) \
        + 0.7 * gnoise(g, L, 300, 2200) * env(L, .0002, .008) \
        + 0.3 * gnoise(g, L, 1500, 5200) * env(L, .003, g.uniform(.08, .11))
    put(buf, e['t'], y * env(L, .0003, .5) * (0.45 + e.get('strength', 0.5)), e.get('side', 0.0))


def light_grain(buf, e, g):
    L = int(0.12 * R)
    y = modes(g, L, [(170, 300, g.uniform(.01, .015), 1.0), (420, 700, .006, 0.5)]) \
        + 0.6 * gnoise(g, L, 250, 1800) * env(L, .0002, .004)
    put(buf, e['t'], y * (0.4 + 0.6 * e.get('strength', 0.5)), -0.25)
    put(buf, e['t'] + g.uniform(.03, .045), 0.6 * modes(g, L, [(180, 320, .012, 1.0)]) * (0.4 + 0.6 * e.get('strength', 0.5)), 0.3)


def pass_grain(buf, e, g):
    s = float(e.get('side', 0.0))
    L = int(0.2 * R)
    n = np.maximum(np.arange(-ROOM, L), 0) / R                      # the noise begins before the grain, steady
    if e.get('sound', True) and abs(s) > 0.1:
        hi = gnoise(g, L + ROOM, g.uniform(240, 520), g.uniform(1600, 3600))
        dh = np.exp(-n / g.uniform(.03, .055))
        lo = gnoise(g, L + ROOM, 90, 300)
        dl = np.exp(-n / g.uniform(.04, .06))
        fall = np.sqrt(dh ** 2 + 0.25 * dl ** 2)                    # one smooth decay after the attack
        put2(buf, e['t'], steady((hi * dh + 0.5 * lo * dl) / fall, s, 'pass') * (fall[ROOM:] * bite(L))[:, None])
    else:                                                           # the road itself changes: a low breath of pressure
        y = steady(gnoise(g, L + ROOM, g.uniform(70, 130), g.uniform(420, 700)), s, 'pass')
        put2(buf, e['t'], 0.5 * y * (np.exp(-n[ROOM:] / g.uniform(.035, .06)) * bite(L))[:, None])


def mud_grain(buf, e, g):
    L = int(0.1 * R)
    first = even(gnoise(g, L, 90, 1000)) * env(L, .0003, .016) + modes(g, L, [(70, 130, .03, 0.8)])
    put(buf, e['t'], first, 0.0)
    L3 = int(0.86 * R)                                              # what is thrown up after the entry: clods of different
    n = np.arange(L3) / R                                           # colour from both arches in a fine spray, at one level
    tex = np.zeros((L3, 2))                                         # that tapers from the entry on
    for _ in range(int(g.integers(16, 24))):
        dt = 0.03 + g.exponential(0.22)
        L2 = int(0.07 * R)
        y = gnoise(g, L2, g.uniform(140, 420), g.uniform(800, 2600)) * env(L2, .003, g.uniform(.012, .03)) * g.uniform(.5, 1.0)
        l, r = pan(g.uniform(-.8, .8))
        if dt > 0.78:
            continue
        i = int(dt * R)
        tex[i:i + L2, 0] += l * y
        tex[i:i + L2, 1] += r * y
    for c in range(2):
        tex[:, c] += 0.3 * gnoise(g, L3, 160, 2200)
    tex = even(tex, 0.006) * (0.4 * np.exp(-n / 0.26) * np.minimum(1.0, (L3 - np.arange(L3)) / (0.15 * L3)))[:, None]
    i = int(round(R * e['t']))
    k = min(L3, N - i)
    buf[i:i + k] += tex[:k]


CLOSE = ('spruce', 'tunnel', 'walls', 'junction', 'post', 'blocks', 'gate', 'birches', 'hollow')


def beat_grain(buf, e, g):
    """A beat of the picture: the surroundings change, and the car's own noise comes back differently."""
    words = str(e.get('what', '')).lower()
    near = min(1.0, sum(w in words for w in CLOSE) / 2.0)           # how close the beat's own words put the roadside
    L = int(0.3 * R)
    n = np.maximum(np.arange(-ROOM, L), 0) / R
    hi = gnoise(g, L + ROOM, g.uniform(300, 600), g.uniform(1300, 2000) * (1.0 + near))
    dh = np.exp(-n / (g.uniform(.035, .055) * (1.0 + 0.8 * near)))
    lo = gnoise(g, L + ROOM, 80, 320)
    dl = np.exp(-n / g.uniform(.05, .08))
    fall = np.sqrt(dh ** 2 + 0.49 * dl ** 2)
    y = steady((hi * dh + 0.7 * lo * dl) / fall, float(e.get('side', 0.0)), 'beat') * (fall[ROOM:] * bite(L))[:, None]
    put2(buf, e['t'], y * (0.5 + float(e.get('strength', 0.5))))


def stagger(evs):
    """Two events in the same 10 ms: the earlier in the list 6 ms early, the later 6 ms late, so each has its start."""
    out = []
    for i, e in enumerate(evs):
        dt = 0.0
        for j, o in enumerate(evs):
            if i != j and abs(o['t'] - e['t']) < 0.010:
                dt = -0.006 if i < j else 0.006
        out.append(dt)
    return out


def slap(g, length, lo, hi):
    """The first 2 ms of a wheel meeting the water (or the edge of a hollow): a burst of fixed energy."""
    n = np.arange(length) / R
    y = gnoise(g, length, lo, hi) * (n < 0.002) * (1 - np.exp(-n / .00008))
    return y / np.sqrt(np.mean(y[:96] ** 2))


def wheel_hits(name, grain):
    buf = np.zeros((N, 2))
    evs = events('splash')
    for e, dt in zip(evs, stagger(evs)):
        g = rng(name, e['_key'])
        y = grain(g) * float(e.get('strength', 0.5)) * (1.06 if dt < 0 else 1.0)
        y = y * np.minimum(1.0, (len(y) - np.arange(len(y))) / (0.15 * len(y)))
        i = 48 * int(round(1000.0 * (e['t'] + dt)))                 # on the millisecond: at most half a millisecond off
        k = min(len(y), N - i)
        l, r = pan(1.5 * float(e.get('side', 0.0)))
        buf[i:i + k, 0] += l * y[:k]
        buf[i:i + k, 1] += r * y[:k]
    return buf


def splash_grain(g):
    L = int(0.6 * R)
    return 1.6 * slap(g, L, g.uniform(250, 450), g.uniform(2600, 4200)) \
        + 0.3 * gnoise(g, L, g.uniform(450, 800), g.uniform(5000, 8000)) * env(L, .03, g.uniform(.11, .16)) \
        + 0.2 * modes(g, L, [(60, 115, g.uniform(.03, .045), 1.0)])


def hollow_grain(g):
    L = int(0.25 * R)
    return 1.5 * slap(g, L, 90, g.uniform(600, 1000)) + 0.3 * modes(g, L, [(58, 112, g.uniform(.025, .04), 1.0)]) \
        + 0.15 * gnoise(g, L, 100, 700) * env(L, .001, g.uniform(.012, .02))


def wash_grain(buf, e, g):
    L = int(1.6 * R)
    both = 1.0 * gnoise(g, L, 140, 4200) * env(L, .0003, .03) + 0.9 * modes(g, L, [(44, 70, .15, 1.0), (85, 130, .08, 0.6)])
    i = int(round(R * e['t']))
    k = min(L, N - i)
    for c in range(2):
        y = both + 0.8 * gnoise(g, L, 250, 3000) * env(L, .02, .3) + 0.35 * gnoise(g, L, 2000, 9000) * env(L, .03, .45)
        y = y * np.minimum(1.0, (L - np.arange(L)) / (0.15 * L))
        buf[i:i + k, c] += 0.75 * y[:k]


def ford_dry_grain(buf, e, g):
    L = int(0.08 * R)
    put(buf, e['t'], gnoise(g, L, 150, 1800) * env(L, .0003, .012), 0.0)
    for _ in range(int(g.integers(22, 30))):
        dt = 0.02 + g.exponential(0.18)
        if dt > 0.7:
            continue
        L2 = int(0.04 * R)
        y = gnoise(g, L2, g.uniform(500, 1400), g.uniform(2500, 6000)) * env(L2, .0002, g.uniform(.002, .008))
        put(buf, e['t'] + dt, y * g.uniform(.2, .7) * np.exp(-dt / 0.4), g.uniform(-.8, .8))


# ================================================================== the list, the levels, the mix
RAIN = {'weather': ['rain']}
DRY = {'weather': ['dry']}

track('engine', 'the four-cylinder engine in front of the bulkhead; pitch from revs, level and brightness from torque',
      engine(), -7.0, 'continuous', ['revs', 'torque'], line=dict(channel='revs', hz_per_unit=1.0 / 30.0, harmonics=3))
track('exhaust', 'the exhaust under the floor and behind: firing pulses on load, burble on the overrun',
      exhaust(), -10.5, 'continuous', ['torque', 'revs'])
track('transmission_whine', 'straight-cut gears whining under the cabin: the final drive follows the road speed through every change, the engaged pair steps with the revs; level from torque',
      whine(), -18.0, 'continuous', ['speed', 'torque', 'revs'], line=dict(channel='speed', hz_per_unit=22.6, harmonics=2))
track('turbo', 'the turbocharger whistling as the boost follows the throttle, and its dump valve chattering when the driver lifts',
      turbo(), -17.0, 'continuous', ['throttle'])
track('tyre_roar', 'the four tyres rolling on the road, through the floor; level from speed and from the load on each side',
      tyre_roar(), -14.5, 'continuous', ['speed', 'load'])
track('wet_tyre_hiss', 'tyres cutting the film of water on wet asphalt, left and right wheel arches',
      wet_hiss(), -19.0, 'continuous', ['speed', 'load'], when=RAIN)
track('dry_tread', 'tread noise of the tyres on dry asphalt, left and right wheel arches',
      dry_tread(), -19.0, 'continuous', ['speed', 'load'], when=DRY)
track('puddle_spray', 'standing water thrown into the wheel arch while a tyre runs through it',
      puddle_spray(), -11.0, 'continuous', ['tyre_water', 'speed'], when=RAIN)
track('loose_ground', 'mud, dirt, leaves and patches under the tyres, pattering against the floor',
      loose_ground(), -15.0, 'continuous', ['tyre_kind', 'speed'])
track('wind', 'air over the shell, the pillars and the door seals', wind(), -19.0, 'continuous', ['speed'])
track('rain_on_glass_and_roof', 'single raindrops ticking on the windscreen in front and the roof overhead; their rate follows the speed',
      rain(), -11.5, 'continuous', ['speed'], when=RAIN)
track('suspension', 'the dampers and springs working and the body booming with them, left and right',
      suspension(), -14.5, 'continuous', ['susp'])
track('cabin_rattle', 'loose things, panels and the cage buzzing with the acceleration at the seat',
      rattle(), -20.0, 'continuous', ['seat_acc'])
track('brakes', 'pads on the discs, front left and right', brakes(), -15.0, 'continuous', ['brake', 'speed'])
track('tyre_slide', 'tyres scrubbing sideways when the car drifts', slide(), -14.0, 'continuous', ['drift', 'speed'])
track('wiper_blade', 'the wiper blade rubbing across the wet glass and its linkage, from where the blade is',
      wiper(), -22.0, 'continuous', ['wiper'], when=RAIN)
track('hands_on_wheel', 'the gloves rubbing on the rim and the steering column turning, left of the camera; level from how fast the wheel is turned',
      hands(), -23.0, 'continuous', ['steer'])
track('driver_in_seat', 'belts, seat shell and helmet as the driver is rocked in the seat, left of the camera; level from how fast the head moves',
      driver(), -34.0, 'continuous', ['head'])
track('camera_mount', 'the soft mount of the camera swinging on its joint: the microphone hears its own arm thud and creak',
      mount(), -15.0, 'continuous', ['mount'])
track('water_sheet', 'the sheet of dirty water running off the windscreen and roof after the ford',
      water_sheet(), -13.0, 'continuous', ['wash'], when=RAIN)

track('wiper_turn', 'the wiper blade flopping over at the end of each stroke, right and left of the glass',
      ev_track('wipe', wipe_grain), -9.5, 'events', ['wipe'], when=RAIN)
track('gear_change', 'the plate behind the rim clicking under the index finger and the dog box engaging the next gear',
      ev_track('shift', shift_grain), -8.0, 'events', ['shift'])
track('bump', 'a tyre and its damper taking a bump in the road', ev_track('bump', bump_grain), -7.0, 'events', ['bump'])
track('landing', 'the car coming down on its springs after a brow: bump stops, shell and everything loose',
      ev_track('land', land_grain), -5.0, 'events', ['land'], tail_s=0.9)
track('wheels_hang', 'the dampers topping out as the car goes light over a brow',
      ev_track('light', light_grain), -8.0, 'events', ['light'])
track('splash', 'a wheel hitting standing water: the slap and the spray into the arch, on the side of that wheel',
      wheel_hits('splash', splash_grain), -8.0, 'events', ['splash'], tail_s=0.7, when=RAIN)
track('dry_hollow', 'a wheel dropping into the dry hollow where the puddle would stand',
      wheel_hits('hollow', hollow_grain), -6.0, 'events', ['splash'], when=DRY)
track('ford_wash', 'the sheet of dirty water from the ford slamming over the bonnet onto the windscreen',
      ev_track('wash', wash_grain), -4.5, 'events', ['wash'], tail_s=1.7, when=RAIN)
track('ford_grit', 'grit and stones thrown under the car in the dry bed of the ford',
      ev_track('wash', ford_dry_grain), -10.0, 'events', ['wash'], tail_s=0.9, when=DRY)
track('passing', 'the car\'s own noise thrown back by what it passes close by (posts, blocks, tape, walls), from that side',
      ev_track('pass', pass_grain, room=False), -13.7, 'events', ['pass'])
track('mud_thrown', 'clods of mud and wet leaves thrown up into the wheel arches',
      ev_track('mud', mud_grain), -12.0, 'events', ['mud'], tail_s=0.95)
track('surroundings', 'the place around the car changing at each beat of the picture (a junction opening, trees closing in, a brow, stone walls, the open): the car\'s own noise coming back differently from the roadside, all round',
      ev_track('beat', beat_grain, room=False), -17.0, 'events', ['beat'])

SETTINGS = PIC.get('settings') if isinstance(PIC.get('settings'), dict) else {}
TARGET = float((PIC.get('targets') or {}).get('lufs', -18.0))


def belongs(t):
    return soundcheck.belongs(dict(when=t['more'].get('when')), SETTINGS)


mix = np.zeros((N, 2))
for t in TRACKS:
    if belongs(t):
        mix += 10 ** (t['level'] / 20.0) * t['x']
now = soundcheck.loudness(soundcheck.Sound(mix).weighted())
master = 10 ** ((TARGET - now) / 20.0)              # the scene's target
out = []
_pk = np.abs(mix).max(axis=1) * master
_i = int(_pk.argmax())
print('mix before master %.2f LUFS, master %.2f dB, peak after %.2f dB at %.3f s, %d pairs over the ceiling in %s' % (
    now, 20 * np.log10(master), 20 * np.log10(_pk.max()), _i / R, int((_pk > 10 ** (-3 / 20.0)).sum()),
    sorted(set((np.flatnonzero(_pk > 10 ** (-3 / 20.0)) // R).tolist()))))
del mix, _pk
for t in TRACKS:
    x = t.pop('x')                                                  # one track at a time: the memory is given back
    pk = float(np.abs(x).max())
    if pk <= 0:
        raise SystemExit('track %s is silent' % t['name'])
    row = dict(name=t['name'], what=t['what'], samples=x / pk * 0.9, kind=t['kind'],
               gain=float(10 ** (t['level'] / 20.0) * master * pk / 0.9))
    del x
    row['from'] = t['src']
    row.update(t['more'])
    out.append(row)
soundcheck.deliver(folder, out, PIC, settings=mix_settings, limiter={'ceiling_db': -3.0, 'release_s': 0.12})
