"""Frame-accurate effects, score automation and stereo mastering."""

import numpy as np
from scipy import signal

from . import stems
from .boom import near_field

RATE = 48_000
FRAME = RATE // 24
PAIRS = 4778 * FRAME
IMPACT = (817 - 1) * FRAME
WINDOW = slice(IMPACT - 58000, IMPACT + 110000)


def _start(frame):
    return (frame - 1) * FRAME


def _envelope(n, positions, values):
    return np.interp(np.arange(n), positions, values)[:, None]


def _filter(x, frequency, kind):
    sos = signal.butter(2, frequency, kind, fs=RATE, output="sos")
    return signal.sosfiltfilt(sos, x, axis=0)


def _level(x, target, width, boost):
    """Follow a target RMS curve in dB, smoothing over width frames."""
    power = (x.reshape(-1, FRAME, 2) ** 2).mean((1, 2))
    padded = np.pad(power, width // 2, "edge")
    smooth = np.convolve(padded, np.ones(width) / width, "valid")
    gain = target - 10 * np.log10(smooth + 1e-12)
    centers = np.arange(len(gain)) * FRAME + FRAME / 2
    return x * 10 ** (_envelope(len(x), centers, np.minimum(gain, boost)) / 20)


def _flight_pass():
    # Mirror the preceding air over the hard edge at local frame 97.
    # Let the tail of the pass emerge from the reflection over 20 frames.
    flight = stems.overhead()
    c = _start(97)
    window = np.sin(np.pi / 2 * np.clip((np.arange(len(flight)) - c) / 40000, 0, 1))[:, None] ** 2
    reflected = np.concatenate([flight[:c], flight[c - 54000 : c][::-1]])
    a = reflected * (1 - window) + flight * window

    # The top end opens up as the camera clears the glass.
    low = _filter(a, 900, "low")
    a = low + (a - low) * _envelope(len(a), [_start(56), _start(60)], [0.3, 1])
    curve = np.interp(np.arange(1, 124), [1, 57, 84, 94, 97, 123], [-34, -31, -26, -21, -21, -34])
    return _level(a, curve, 9, 18) * _envelope(len(a), [0, 960, 245039, 245999], [0, 1, 1, 0])


def _master_gain(x):
    """BS.1770 integrated loudness at -16 LUFS with a -1.7 dBTP ceiling."""
    weighting = np.array(
        [
            [
                1.53512485958697,
                -2.69169618940638,
                1.19839281085285,
                1,
                -1.69065929318241,
                0.73248077421585,
            ],
            [1, -2, 1, 1, -1.99004745483398, 0.99007225036621],
        ]
    )
    # Gate 400 ms blocks at 100 ms intervals.
    weighted = signal.sosfilt(weighting, x, axis=0)[: PAIRS // 4800 * 4800]
    power = (weighted**2).reshape(-1, 4800, 2).mean(1).sum(1)
    blocks = np.convolve(power, np.ones(4) / 4, "valid")
    gated = blocks[blocks > 10**-6.9309]
    loudness = float(-0.691 + 10 * np.log10(gated[gated > 0.1 * gated.mean()].mean()))
    peak = float(max(np.abs(signal.resample_poly(ch, 4, 1)).max() for ch in x.T))
    return np.float32(min(10 ** ((-16 - loudness) / 20), 10 ** (-1.7 / 20) / peak))


def premix(music, bed):
    """Compute the full mix and the backing for the pressure event at the same gain."""
    if music.shape != (8974904, 2) or bed.shape != (8972000, 2):
        raise ValueError(
            f"Unexpected stereo lengths for score {music.shape} or ambience {bed.shape}"
        )
    frame = np.arange(PAIRS) / FRAME + 1

    def curve(frames, values):
        return np.interp(frame, frames, values)[:, None]

    def ride(frames, db):
        return 10 ** (curve(frames, db) / 20)

    fx = np.zeros((PAIRS, 2))

    def put(x, first_frame):
        i = _start(first_frame)
        fx[i : i + len(x)] += x

    # Raise the bed under the pressure front. Crossfade out of the
    # cabin ambience as the overhead pass takes over.
    fx[: len(bed)] = bed
    fx *= ride([752, 776, 831, 859], [-14, -8, -8, -14]) * curve(
        [2934.12, 2935.56, 3060, 3061.44], [1, 0, 0, 1]
    )

    # Shape the meter tick from the loudest high-frequency detail in its air.
    meter = stems.meter_air()
    put(2.2 * meter * _envelope(len(meter), [0, 960, 55039, 55999], [0, 1, 1, 0]), 776)
    tick = _filter(meter, 2000, "high")
    n = np.arange(4800)
    i = int(np.abs(tick[:-4800]).sum(1).argmax())
    tick = tick[i : i + 4800] * (np.minimum(n / 48, 1) * np.exp(-n / 400))[:, None]
    put(0.4 * tick / max(np.abs(tick).max(), 1e-9), 789)
    put(_flight_pass(), 2937)

    # Carry the closing scene's air under both cards. Fade to silence at frame 4776.
    air = _level(_filter(bed[_start(4120) : _start(4436)], 2000, "low"), -38, 49, 12)
    put(air * _envelope(len(air), [0, 48 * FRAME, 243 * FRAME, 313 * FRAME], [0, 1, 1, 0]), 4463)

    # Keep the supplied recording at its original speed from the first sample.
    score = np.zeros((PAIRS, 2))
    score[: len(music)] = music
    score[len(music) - 480 : len(music)] *= np.linspace(1, 0, 480)[:, None]
    score *= ride(
        [762, 776, 804, 815, 821, 849, 2994, 3030, 3033, 3060],
        [0, -2, -2.5, -4.5, -4.5, 0, 0, -3, -3, 0],
    )

    # The full pressure stem sets the static gain. Preserve a second sum with
    # only the airflow and vapour so the near-field impulse can be added once.
    full, vapour = stems.condensation()
    envelope = _envelope(len(full), [55600, 57520], [0, 1])
    burst = full * envelope
    backing = score[WINDOW] + fx[WINDOW]
    headroom = (1.5 - np.sign(burst) * backing) / np.maximum(np.abs(burst), 1e-4)
    gain = min(1.6, float(headroom.min()))
    backing = (score[WINDOW] + (fx[WINDOW] + gain * (vapour * envelope))).astype(np.float32)
    fx[WINDOW] += gain * burst
    out = (score + fx).astype(np.float32)
    master = _master_gain(out)
    out *= master
    backing *= master
    return out, backing


def _credit_air(y):
    """Fill the dip near 192 s with air from 195 to 196 s in this same mix."""
    a, center, b = 9187200, 9216240, 9235200
    lag = 172800

    def rms(i, j):
        return float(np.sqrt(np.mean(np.square(y[i:j].astype(np.float64)))))

    before = rms(9168000, a)
    after = rms(b, 9259200)
    if rms(9215040, 9217440) > 0.1 * before:
        return

    donor = y[a + lag : b + lag].astype(np.float64)
    ref = max(rms(a + lag, b + lag), 1e-9)
    g0 = min(max(before / ref, 0.5), 2.0)
    g1 = min(max(after / ref, 0.5), 2.0)
    n = np.arange(a, b, dtype=np.float64)
    u = np.where(n < center, (center - n) / (center - a), (n - center) / (b - center))
    dip = np.sin(0.5 * np.pi * u) ** 2
    weight = np.sqrt(np.clip(1.0 - dip**2, 0.0, 1.0))
    gain = g0 + (g1 - g0) * (n - a) / (b - a)
    y[a:b] = y[a:b].astype(np.float64) + donor * (weight * gain)[:, None]


def finish(printed, backing):
    """Master the two disjoint regions after the premix has passed through 24-bit PCM."""
    if printed.shape != (PAIRS, 2) or backing.shape != (168000, 2):
        raise ValueError("Invalid premix or pressure window length")
    y = np.array(printed, dtype=np.float32, copy=True)
    _credit_air(y)
    scene = backing.astype(np.float64)
    impulse = near_field()
    i = IMPACT - WINDOW.start + 84
    scene[i : i + len(impulse)] += impulse
    y[WINDOW] = scene
    return y
