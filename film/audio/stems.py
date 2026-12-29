"""Instrument air, condensation and the overhead pass."""

import numpy as np
from scipy import signal

SR = 44_100
FPS = 24


def _pcm16(samples):
    """Keep the 16-bit rounding of the individual stems before mixing."""
    if not np.isfinite(samples).all() or np.abs(samples).max() >= 1:
        raise ValueError("Invalid stereo stem level")
    return (samples * 32767).round().astype(np.int16).astype(np.float32) / 32768


def meter_air():
    """Generate 28 frames of instrument noise directly at 48 kHz."""
    rng = np.random.default_rng(19730630)
    rate = 48_000
    n = 56_000
    t = np.arange(n) / rate

    def noise(lo, hi):
        sos = signal.butter(3, [lo, hi], fs=rate, btype="bandpass", output="sos")
        a = signal.sosfilt(sos, rng.normal(0, 1, n + rate))[rate:]
        return a / a.std()

    def layer(lo, hi, amp, width):
        mid = noise(lo, hi)
        return amp * np.array(
            [(1 - width**2) ** 0.5 * mid + width * noise(lo, hi) for _ in range(2)]
        )

    x = (
        layer(41, 139, 0.028, 0.22)
        + layer(134, 506, 0.014, 0.48)
        + layer(500, 2100, 0.008, 0.75)
        + layer(2100, 5750, 0.003, 0.76)
    )
    x *= 1 + 0.027 * noise(0.54, 2)
    fade = np.clip(np.minimum(t, t[-1] - t) / 0.010, 0, 1)
    return _pcm16((x * fade).T)


def _resample(x, frames):
    """The pressure and flight stems were designed at 44.1 kHz."""
    samples = signal.resample_poly(x.T, 160, 147, axis=0)[: frames * 2000]
    return _pcm16(samples)


def _bed(frames, seed):
    t = np.arange(round(frames * SR / FPS)) / SR
    rng = np.random.default_rng(seed)

    def noise(lo, hi, skew=0):
        # Pink noise between the band edges. Skew adds jet crackle.
        q = np.maximum(np.fft.rfftfreq(t.size, 1 / SR), 1)
        g = q**-0.5 / np.sqrt((1 + (max(lo, 16) / q) ** 8) * (1 + (q / hi) ** 8))
        x = np.fft.irfft(g * np.fft.rfft(rng.standard_normal(t.size)), t.size)
        if skew:
            x = np.expm1(skew * x / x.std())
        return (x - x.mean()) / (x.std() + 1e-12)

    def layer(lo, hi, amp, width, skew=0):
        mid, side = noise(lo, hi, skew), noise(lo, hi)
        angle = np.asarray(width) * np.pi / 4
        mid, side = np.cos(angle) * mid, np.sin(angle) * side
        return amp * np.stack([mid + side, mid - side])

    return t, 1 + t * FPS, layer


def _hit(f, at, fall, rise=0.06):
    return np.clip((f - at) / rise, 0, 1) * np.exp(-np.maximum(f - at, 0) / fall)


def _crack(f, at, ms):
    u = np.maximum(f - at, 0) * 1000 / FPS / ms
    sos = signal.butter(2, [20, 6500], "bandpass", fs=SR, output="sos")
    return signal.sosfilt(sos, (f >= at) * (1 - u) * np.exp(-u))


def _drop(f, at, hi, lo, fall):
    d = np.maximum(f - at, 0)
    phase = lo * d + (hi - lo) * fall / 2 * (1 - np.exp(-2 * d / fall))
    return _hit(f, at, fall) * np.sin(2 * np.pi / FPS * phase)


def _soft(x):
    return 0.85 * np.tanh(x / 0.85)


def condensation():
    """Return the level reference and a separate air-only stem.

    The burst sets the gain for the full mix. Keep its normalization when
    separating out the approach and vapour for the near-field sound.
    """
    frames, burst, clear = 84, 30, 54
    _, f, layer = _bed(frames, 2)
    load = np.clip((f - 1) / (burst - 6), 0, 1) ** 2
    duck = np.interp(f, [burst - 6, burst - 1, burst, clear], [1, 0.12, 0.12, 0.4])
    life = np.clip((clear - f) / (clear - burst), 0, 1)
    x = layer(170, 2600, (0.035 + 0.04 * load) * duck, 0.5)
    x += layer(1800, 7000, 0.03 * load * duck * (f < burst), 0.3)
    approach = x.copy()

    x += 1.1 * _crack(f, burst, 2) + 0.5 * _drop(f, burst, 105, 30, 4.5)
    x += layer(80, 2400, 0.28 * _hit(f, burst, 3), 0.45, skew=0.3)
    x += layer(1500, 8000, 0.18 * _hit(f, burst, 1.2, rise=0.04), 0.7)
    before_vapour = x.copy()

    # A bright hiss widens as the cone opens, then vanishes.
    x += layer(2600, 9500, 0.085 * life**1.6 * np.clip((f - burst) / 1.5, 0, 1), 1 - 0.7 * life)
    edge = np.clip(np.minimum((f - 1) / 4, (frames + 1 - f) / 8), 0, 1)
    window = np.sin(np.pi / 2 * edge) ** 2
    full = _soft(x) * window
    factor = 0.75 / np.abs(full).max()
    air = _soft(approach + (x - before_vapour)) * window
    return _resample(full * factor, frames), _resample(air * factor, frames)


def _flyby(x, t, r, lag, fall=1):
    # Limit Doppler shift to keep a single audible pass.
    c = max(340, np.abs(np.gradient(r, t)).max() / 0.6)
    hear = t + (r - r.min()) / c + lag / FPS
    te = np.interp(t, hear, t) + np.minimum(t - hear[0], 0) + np.maximum(t - hear[-1], 0)
    gain = r.min() / np.interp(te, t, r)
    return gain**fall * np.stack([np.interp(te, t, ch, period=t.size / SR) for ch in x])


def overhead():
    """Synthesize the move through the hatch and the receding aircraft."""
    frames, nearest, speed, miss, contact, entry = 123, 94, 300, 36.1, 97, 85
    t, f, layer = _bed(frames, 3)

    def ramp(a, b):
        return 0.5 - 0.5 * np.cos(np.pi * np.clip((f - a) / (b - a), 0, 1))

    slow = np.clip((contact - entry) / 10, 1, 1.5)
    outside = ramp(55, 61)
    air = 1 - 0.7 * ramp(64, entry) * (1 - 0.4 * ramp(contact + 4, contact + 22))
    r = np.hypot(speed * (f - nearest) / FPS, miss)
    ambience = (
        layer(45, 420, 0.07 * np.sqrt(1 - outside), 0.25)
        + layer(900, 4200, 0.012 * np.sqrt(1 - outside), 0.6)
        + layer(180, 3200, 0.05 * np.sqrt(outside) * air, 0.9)
    )
    leave = layer(250, 5000, 0.08 * _hit(f, 54, 9, rise=4), 0.8) + layer(
        60, 900, 0.07 * _hit(f, 56, np.clip((entry - 58) / 3, 15, 24), rise=2), 0.5
    )
    lag = contact - nearest
    whoosh = _flyby(layer(70, 1400, 0.18, 0.3, skew=0.4), t, r, lag) + _flyby(
        layer(1200, 6000, 0.11, 0.2 + 0.7 * r.min() / r), t, r, lag, fall=1.8
    )
    pan = np.pi / 4 * (1 - 0.6 * ramp(contact, contact + 6 * slow))
    whoosh *= (
        (f >= contact)
        * (0.3 + 0.7 * ramp(contact, contact + 3 * slow))
        * np.sqrt(2)
        * np.stack([np.cos(pan), np.sin(pan)])
    )
    rumble = signal.sosfiltfilt(signal.butter(2, 300, fs=SR, output="sos"), whoosh)
    whoosh += ramp(contact + 2, contact + 14 * slow) * (rumble - whoosh)
    flypast = (
        whoosh
        + 1.2 * _crack(f, contact, 2.5)
        + layer(2000, 5000, 0.2 * _hit(f, contact, 0.5, rise=0.02), 0.6)
        + 0.45 * _drop(f, contact, 90, 45, 2.5)
        + layer(40, 300, 0.08 * _hit(f, contact + 2, 10 * slow, rise=5), 0.5)
    )
    ride = 0.7 + 0.3 * _hit(f, contact - 0.1, 3)
    x = _soft(ambience + leave + flypast) * ride * ramp(1, 5) * (1 - ramp(frames - 9, frames + 1))
    return _resample(0.75 * x / np.abs(x).max(), frames)
