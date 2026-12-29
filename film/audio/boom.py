"""Near-field pressure wave at an exterior camera moving with the aircraft."""

import numpy as np
from scipy import ndimage, signal

RATE = 48_000


def _pressure_decay(x):
    # Attenuate isolated turbulent lobes behind the front. Share the gain
    # across both channels so that the stereo image stays in place.
    y = x.copy()
    for _ in range(10):
        power = np.mean(y * y, axis=1)
        energy = np.cumsum(np.r_[0.0, power])
        average = (energy[96:] - energy[:-96]) / 96.0
        wet = np.arange(422, len(average))
        fast = average[wet]
        slow = (energy[wet] - energy[np.maximum(0, wet - 960)]) / 960.0
        gain = np.ones(len(power))
        gain[wet + 48] = np.minimum(
            1, np.sqrt(3.24 * np.maximum(slow, 2e-7) / np.maximum(1e-8, fast))
        )
        if gain.min() > 0.998:
            break
        gain = ndimage.minimum_filter1d(gain, 121)
        for width in [101, 109, 97]:
            gain = ndimage.uniform_filter1d(gain, width)
        y *= gain[:, None]
    return y


def near_field():
    """Return a 1.5 s stereo impulse for placement 84 samples into frame 817."""
    rng = np.random.default_rng(12506)
    t = np.arange(72000) / RATE

    def gate(x, start, end):
        u = np.clip((x - start) / (end - start), 0.0, 1.0)
        return u * u * (3 - 2 * u)

    def filt(x, f, kind="bandpass"):
        return signal.sosfilt(signal.butter(2, f, kind, fs=RATE, output="sos"), x)

    # A cluster of compression fronts with a single leading edge.
    # Each tuple gives onset and width in ms, then relative pressure.
    edges = [
        (0, 0.71, 1.0),
        (1.33, 0.48, -0.18),
        (2.18, 0.41, 0.28),
        (4.43, 1.63, -0.09),
        (6.51, 0.65, 0.20),
        (9.28, 2.8, -0.16),
    ]
    front = sum(a * gate(t * 1000, x, x + w) for x, w, a in edges)
    front -= front[-1] * (
        1.63 * (1 - np.exp(-t / 0.071))
        + 0.31 * gate(t, 0.056, 0.148)
        - 0.94 * gate(t, 0.148 * 0.77, 0.215)
    )
    pressure = filt(front, [25, 12200])

    def eddy(lo, hi, smooth):
        # Equal energy per octave in the passband, with local RMS smoothing.
        n = RATE + len(t)
        f = np.maximum(1.0, np.fft.rfftfreq(n, 1 / RATE))
        a = (1 + (lo / f) ** 10) * (1 + (f / hi) ** 8)
        u = np.fft.irfft(np.fft.rfft(rng.normal(size=n)) / np.sqrt(f * a), n)
        u = u[RATE // 2 : -RATE // 2]
        return u / np.sqrt(
            0.26 * np.mean(u * u)
            + 0.74 * ndimage.uniform_filter1d(u * u, round(smooth * RATE), mode="reflect")
        )

    def cloud(center, width):
        return 1 / np.cosh((t - center) / width)

    # Both channels share the low-frequency load.
    lf = eddy(32, 104, 0.083)
    drive = (1 - np.exp(-t / 0.003)) * (0.78 * np.exp(-t / 0.176) + 0.32 * np.exp(-t / 0.355))
    drive *= (
        1
        + 0.085 * cloud(0.076, 0.021)
        - 0.16 * cloud(0.147, 0.035)
        + 0.17 * cloud(0.232, 0.048)
        + 0.17 * cloud(0.396, 0.065)
        + 0.19 * cloud(0.65, 0.105)
    )
    low = filt(np.tanh(lf * 0.82) * drive, 26, "highpass")

    def layer(lo, hi, rise, decay, blur, spread):
        env = gate(t, 0, rise) * np.exp(-t / decay)
        mid, side = eddy(lo, hi, blur), eddy(lo, hi, blur)
        angle = spread * (0.14 + 0.86 * gate(t, 0.001, 0.126))
        mid *= np.cos(angle)
        side *= np.sin(angle)
        return np.stack((mid + side, mid - side), axis=1) * env[:, None]

    wake = layer(117, 422, 0.00175, 0.134, 0.035, 0.44) * 0.25 * 0.64
    wake += layer(358, 1790, 0.00081, 0.064, 0.019, 0.60) * (0.25 * 0.76)
    wake += layer(1520, 6200, 0.00033, 0.019, 0.009, 0.69) * 0.081 * 2.14
    broad = filt(pressure, 670, "highpass")
    scatter = 0.053 * np.column_stack([broad - np.roll(broad, 4), np.roll(broad, 3) - broad])
    diffuse = (low * 0.77 + 0.93 * pressure)[:, None] + wake + scatter
    hp = signal.butter(2, 20, fs=RATE, btype="highpass", output="sos")
    y = signal.sosfilt(hp, diffuse, axis=0)
    y *= gate(t, 0, 0.00022)[:, None] * (1 - gate(t, 1.01, 1.48))[:, None]
    y *= -0.60179735432516268
    y *= (
        1
        + 0.075 * (1 - np.exp(-t / 0.007)) ** 2 * np.exp(-t / 0.15)
        + 0.053 * np.exp(-(((t - 0.024) / 0.010) ** 2))
    )[:, None]
    return _pressure_decay(y)
