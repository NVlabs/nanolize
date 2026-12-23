"""The empty ring. Render a very quiet camera-interior stem for scene E.

Run with Blender's standalone Python. Writes ambience.wav beside this file and
prints the measurement tables. The score and all exterior sound are absent
from this stem. All signals, including the floor, are made here.
"""
from pathlib import Path
from tempfile import NamedTemporaryFile
import wave

import numpy as np

OUT = Path(__file__).resolve().parent
WAV = OUT / "ambience.wav"
RATE = 48_000
SPF = RATE // 24
# The audio order specifies exactly 17.583 s. Keep cuts on the 24 fps clock.
N = 17_583 * RATE // 1000
EDGES = (0, 106 * SPF, 193 * SPF, 263 * SPF, N)
SHOTS = tuple(zip(EDGES, EDGES[1:]))
HALF = RATE // 40                    # 25 ms on each side of an edit
HANDLE = RATE // 2                   # preroll and postroll on every source
SEED = 19690716


def db(value):
    return 20 * np.log10(np.maximum(value, 1e-15))


def gain(dbfs):
    return 10.0 ** (dbfs / 20.0)


def rms(x):
    return np.sqrt(np.mean(np.square(x)))


def unit(x):
    return x / rms(x)


def eased(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


def drift(rng, t, interval):
    """Smoothly interpolate irregularly spaced control points in [-1, 1]."""
    count = int(2 * (t[-1] - t[0]) / interval) + 4
    times = t[0] - 1.6 * interval + np.cumsum(interval * rng.uniform(.55, 1.45, count))
    values = rng.uniform(-1, 1, count)
    i = np.searchsorted(times, t) - 1
    u = eased((t - times[i]) / (times[i + 1] - times[i]))
    return (1 - u) * values[i] + u * values[i + 1]


def noise(rng, n, *bands):
    """Independent long noise with smooth overlapping resonances.

    Each triple holds centre Hz, sigma in octaves and relative pressure gain.
    Padding and handles keep the FFT boundary out of the edit.
    """
    length = 1 << (n - 1).bit_length()
    f = np.fft.rfftfreq(length, 1 / RATE)
    octaves = np.log2(np.maximum(f, 1))
    shape = np.zeros_like(f)
    for hz, width, level in bands:
        shape += level * np.exp(-.5 * ((octaves - np.log2(hz)) / width)**2)
    shape[f < 20] = 0
    spec = rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))
    return unit(np.fft.irfft(spec * shape, n=length)[:n])


def lowpass(x, hz):
    """Zero-phase Gaussian filter on mono or stereo sources with handles."""
    n = 1 << (len(x) - 1).bit_length()
    f = np.fft.rfftfreq(n, 1 / RATE)
    weight = np.exp(-.5 * (f / hz)**2)
    if x.ndim == 2:
        weight = weight[:, None]
    return np.fft.irfft(np.fft.rfft(x, n, axis=0) * weight, n, axis=0)[:len(x)]


def pickup(rng, signal, pan, direct, *bands):
    """Shared dry vibration plus a diffuse return from the two case walls."""
    n = len(signal)
    dry = np.sqrt(direct) * unit(signal)
    diffuse = np.sqrt(1 - direct)
    return np.column_stack([
        np.sqrt(1 + side * pan) * (dry + diffuse * noise(rng, n, *bands))
        for side in (-1, 1)
    ])


def floor(rng, t, shot):
    # Dark, diffuse self-noise at the internal pickup. Very little top at 40 fps.
    colour = (1., .76, 1.13, .45)[shot]
    bands = ((206 * colour, .86, 1), (770 * colour, .91, .39),
             (2850 * colour, .66, .065))
    x = pickup(rng, noise(rng, len(t), *bands), 0, .24, *bands)
    return x * gain(.9 * drift(rng, t, .53))[:, None]


def contacts(rng, n, speed, rate, hz, decay, pan, diffuse, density=None,
             *, rise=9, spread_db=3):
    """Individually excite short-lived modes of a bolted part.

    The time constants, arrival rates and frequencies refer to capture time.
    The rough component dies away under the same envelope as each contact.
    """
    dt = speed / RATE
    pitch = np.array([hz, hz * rng.uniform(1.4, 1.73), hz * rng.uniform(2.2, 2.7)])
    taps = np.zeros(n)
    power = np.zeros(n)
    u = np.arange(round(9 * decay / dt)) * dt
    pos = rng.uniform(0, 1) / rate
    while pos < n * dt:
        i = int(pos / dt)
        # Each ball or seat loads the housing a little differently.
        life = decay * rng.uniform(.79, 1.17)
        amp = gain(rng.uniform(-spread_db, spread_db)) * rng.choice((-1, 1))
        strength = np.array([1., rng.uniform(-.66, .66), rng.uniform(-.32, .32)])
        w = 2 * np.pi * pitch * rng.uniform(.971, 1.029, 3)
        age = u[:n-i] / life
        env = amp * (1 - np.exp(-rise * age))**2 * np.exp(-age)
        wavelet = np.zeros_like(age)
        for freq, weight in zip(w, strength):
            wavelet += weight * np.sin(freq * u[:len(age)])
        taps[i:i+len(age)] += wavelet * env
        power[i:i+len(age)] += env**2
        spacing = rng.uniform(.18, 1.82) / rate
        pos += spacing if density is None else spacing / density[i]

    spread = np.sqrt(power)
    bands = ((speed * hz * 1.14, .52, 1), (speed * hz * 2.04, .44, .25))
    return np.column_stack([
        np.sqrt(1 + side * pan) * (
            np.sqrt(1 - diffuse) * unit(taps)
            + np.sqrt(diffuse) * unit(spread * noise(rng, n, *bands))
        ) for side in (-1, 1)
    ])


# Times in seconds from each camera's in-point. Small changes of load as the
# operator recentres the image. The two axes do not respond quite together.
CORRECTIONS = (
    ((.23, .31, .97), (1.32, .20, .54), (2.21, .29, .78), (3.77, .32, .49)),
    ((.52, .42, .55), (2.14, .31, .66), (3.19, .26, .38)),
    ((-.05, .26, .71), (.86, .34, .92), (2.09, .24, .62)),
)


def load(t, shot):
    return sum(a * np.exp(-.5 * ((t - centre) / width)**2)
               for centre, width, a in CORRECTIONS[shot])


def advance(rng, t):
    """Stock moves behind the closed shutter. Modulate existing roughness only.

    Each pull has a different width, force and small slack at the guide.
    Projected frame period applies to both 24 fps and overcranked stock.
    """
    frame = t * 24
    index = np.floor(frame).astype(int)
    phase = frame - index
    index -= index[0]
    count = index[-1] + 1
    centre = rng.uniform(.46, .54, count)[index]
    width = rng.uniform(.13, .20, count)[index]
    pressure = rng.uniform(.5, 1., count)[index]
    return pressure * eased(1 - np.abs(phase - centre) / width)


def gate(rng, t, shot):
    """The run of stock inside the gate, with irregular fine contacts."""
    pan = (0., -.31, .32)[shot]
    colour = (.92, .71, 1.05)[shot]
    bands = ((370 * colour, .55, 1), (920 * colour, .42, .46),
             (2020 * colour, .43, .125), (3500 * colour, .32, .038))
    slide = pickup(rng, noise(rng, len(t), *bands), pan, (.58, .43, .65)[shot], *bands)
    # The guide and plate mask almost all the crisp edge of the perforations.
    grain = contacts(rng, len(t), 1, 231, 495 * colour, .0046, pan, .37)
    pressure = 1.63 * drift(rng, t, .32) + 1.1 * drift(rng, t, .027)
    pull = advance(rng, t)
    # The case carries the low vibration through the exposure. The upper
    # frequencies come mainly from sliding contact during the advance.
    body = lowpass(slide, 1150 * colour)
    rub = body * (1 + .33 * pull[:, None])
    rub += (slide - body) * (.55 + .69 * pull[:, None])
    return (rub + (.36 + .91 * pull[:, None]) * grain) * gain(pressure)[:, None]


def tilt(rng, t, shot):
    """Slow rolling load under the long barrel, faint texture on the race."""
    pan = (.39, -.32, -.41)[shot]
    colour = (1., .77, 1.09)[shot]
    bands = ((132 * colour, .48, 1), (236 * colour, .32, .58),
             (525 * colour, .36, .18))
    roll = pickup(rng, noise(rng, len(t), *bands), pan, (.64, .47, .68)[shot], *bands)
    fine = contacts(rng, len(t), 1, 68, 268 * colour, .012, pan, .28)
    effort = load(t - .066, shot)
    level = 5.9 * effort + 1.7 * drift(rng, t, .13)
    return (roll + (.24 + .43 * effort[:, None]) * fine) * gain(level)[:, None]


def drive(rng, t, shot):
    """Azimuth drive under torque. Keep the windings buried in bearing noise."""
    pan = (-.34, .35, -.04)[shot]
    hz = (98., 84., 113.)[shot]
    effort = load(t, shot)
    drift_hz = .027 * drift(rng, t, .29) + .009 * drift(rng, t, .041)
    speed = 1 + .098 * effort + drift_hz
    phase = np.cumsum(2 * np.pi * hz / RATE * speed)
    windings = np.zeros_like(t)
    for ratio, weight in ((1., 1.), (1.019, .63), (2.003, .38), (2.96, .13)):
        angle = phase * ratio + rng.uniform(-np.pi, np.pi)
        windings += weight * np.sin(angle) * gain(2.5 * drift(rng, t, .18))
    body = ((hz, .37, 1), (1.78 * hz, .34, .51), (3.6 * hz, .48, .18))
    signal = noise(rng, len(t), *body) + .41 * unit(windings)
    x = pickup(rng, signal, pan, (.63, .51, .70)[shot], *body)
    return x * gain(4.7 * effort + 1.8 * drift(rng, t, .44))[:, None]


def pedestal(rng, t, shot):
    """Far end of the mechanical path. Only the slow flexure reaches the head."""
    hz = (73., 58., 83.)[shot]
    bands = ((hz, .46, 1), (1.81 * hz, .36, .34))
    x = pickup(rng, noise(rng, len(t), *bands), (-.19, 0, .2)[shot], .43, *bands)
    return x * gain(2.1 * drift(rng, t, .62) + drift(rng, t, .15))[:, None]


def onboard(rate, hz, decay, pan, diffuse, plate=False):
    # At this mount all that survives is conducted through the metal. Nothing
    # follows the moving skirt once it clears, and there is no release cue.
    def transmit(rng, t, shot):
        speed = 24 / 40
        clock = speed * t
        # As the support settles, residual contacts become more widely
        # spaced and soften under less load. The camera keeps running.
        if plate:
            x = contacts(rng, len(t), speed, rate, hz, decay, pan, diffuse)
            x *= (1 + .52 * advance(rng, t))[:, None]
        else:
            # The mounting takes up the load more slowly and spreads the
            # force of each contact before it reaches the case.
            density = 1 - .68 * eased((clock - .72) / 1.36)
            x = contacts(rng, len(t), speed, rate, hz, decay, pan, diffuse,
                         density, rise=4, spread_db=2)
            x *= (.34 + .66 * density)[:, None]
        return x * gain(1.6 * drift(rng, clock, .24))[:, None]
    return transmit


def case_bass(x, hz):
    """Long waves move both sides of the housing together.

    Take a smooth low-pass out of the difference channel. The sum stays
    intact. Filter on the source handles before setting level or cutting.
    """
    side = (x[:, 0] - x[:, 1]) * .5
    shared = lowpass(side, hz)
    x[:, 0] -= shared
    x[:, 1] += shared


def render():
    layers = {}
    angle = np.pi / 2 * eased((np.arange(2 * HALF) + .5) / (2 * HALF))
    for shot, (a, b) in enumerate(SHOTS):
        n = b - a
        t = np.arange(-HANDLE, n + HANDLE) / RATE
        live = slice(HANDLE, HANDLE + n)
        left = HALF if a else 0
        right = HALF if b < N else 0
        w = np.ones(n + left + right)
        if left:
            w[:2 * HALF] = np.sin(angle)
        if right:
            w[-2 * HALF:] = np.cos(angle)

        def add(name, index, target, source, *, shared_hz=108):
            rng = np.random.default_rng([SEED, shot, index])
            x = source(rng, t, shot)
            if shared_hz:
                case_bass(x, shared_hz)
            x *= gain(target) / rms(x[live])
            if name not in layers:
                layers[name] = np.zeros((N, 2))
            layers[name][a-left:b+right] += w[:, None] * x[HANDLE-left:HANDLE+n+right]

        add("Pickup floor", 0, (-76, -81, -76, -88.5)[shot], floor, shared_hz=None)
        if shot < 3:
            add("Film gate", 1, (-58.7, -63.8, -53.6)[shot], gate)
            add("Tilt bearing", 2, (-52.4, -60.7, -55.2)[shot], tilt)
            add("Tracking drive", 3, (-55.3, -57.7, -56.2)[shot], drive)
            add("Pedestal", 4, (-61.5, -66.9, -62.4)[shot], pedestal)
        else:
            # The plate sits between the two sides of the fixed camera.
            # Keep its main mode centred and let the finer returns spread.
            add("Plate in case", 5, -67.9, onboard(120, 280, .0047, 0., .66, plate=True),
                shared_hz=250)
            add("Left lug", 6, -71.8, onboard(12, 193, .0189, -.37, .34))
            add("Bracket foot", 7, -74.4, onboard(8, 151, .0221, .40, .38))
            add("Thrust frame", 8, -79.4, onboard(5.5, 105, .032, -.19, .51))

    return layers


def encode(mix):
    # TPDF dither for the low-level contacts and the floor, in integer units.
    rng = np.random.default_rng([SEED, 30])
    dither = rng.random(mix.shape) - rng.random(mix.shape)
    q = np.rint(mix * 32768 + dither)
    if not np.all(np.isfinite(q)) or np.max(np.abs(q)) >= gain(-3) * 32768:
        raise ValueError("Mix outside headroom")
    return q.astype("<i2")


def write_pcm(pcm):
    # Keep the current master intact until the replacement has been read back.
    with NamedTemporaryFile(dir=OUT, suffix=".wav", delete=False) as f:
        tmp = Path(f.name)
        with wave.open(f, "wb") as out:
            out.setparams((2, 2, RATE, N, "NONE", "not compressed"))
            out.writeframes(pcm.tobytes())
    try:
        with wave.open(str(tmp), "rb") as src:
            assert src.getparams()[:4] == (2, 2, RATE, N)
            data = np.frombuffer(src.readframes(N), dtype="<i2").reshape(N, 2)
        assert np.array_equal(data, pcm)
        tmp.chmod(0o644)
        tmp.replace(WAV)
        return data.astype(np.float64) / 32768.
    finally:
        tmp.unlink(missing_ok=True)


def spectrum(x):
    """Energy split using all PCM samples, summed over L and R.

    Pad to whole seconds so 200 and 2000 Hz fall exactly on frequency bins.
    DC and Nyquist have no negative-frequency counterpart.
    """
    seconds = (len(x) + RATE - 1) // RATE
    fft = np.fft.rfft(x, n=seconds * RATE, axis=0)
    power = (np.abs(fft)**2).sum(axis=1)
    power[[0, -1]] /= 2
    groups = np.split(power, [200 * seconds, 2000 * seconds + 1])
    return 100 * np.array([g.sum() for g in groups]) / power.sum()


def peak(x):
    return np.abs(x).max()


def report(audio, layers):
    """Print the tables for SOUNDNOTES.md from the verified PCM and its stems."""
    print(f"{len(audio):,} stereo sample frames ({audio.size:,} channel samples), "
          f"{len(audio)/RATE:.3f} s at {RATE:,} Hz, 16-bit PCM.")
    print("Peak and RMS use dBFS. Peak takes the larger absolute channel value."
          " RMS combines the squares of both channels.\n")
    print("| Section | Peak | RMS | L/R correlation | <200 Hz | 200–2,000 Hz | >2,000 Hz |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    sections = [("All", audio)] + [
        (f"S{i}", audio[a:b]) for i, (a, b) in enumerate(SHOTS, 1)
    ]
    for label, x in sections:
        shares = " | ".join(f"{v:.3f}%" for v in spectrum(x))
        corr = np.corrcoef(x.T)[0, 1]
        print(f"| {label} | {db(peak(x)):.2f} | {db(rms(x)):.2f} | {corr:.4f} | {shares} |")

    mono = audio.mean(axis=1)
    first = db(rms(audio[:2*HALF]))
    last = db(rms(audio[-2*HALF:]))
    ten_ms = RATE // 100
    power = (audio**2).mean(axis=1)
    energy = np.cumsum(np.r_[0, power])
    quietest = (energy[ten_ms:] - energy[:-ten_ms]).min() / ten_ms
    print(f"\nAveraging L and R gives {db(rms(mono)):.2f} dBFS RMS "
          f"({db(rms(mono)/rms(audio)):+.2f} dB). The quietest sliding 10 ms "
          f"measures {db(np.sqrt(quietest)):.2f} dBFS RMS. "
          f"The first and last 50 ms measure {first:.2f} and {last:.2f} dBFS RMS.\n")

    print("### RMS by source\n")
    print("Measured after the edit crossfades, before summing and dithering. "
          "The very low readings on the opposite side of the S3/S4 cut "
          "come from the 25 ms overlap on each side. A dash means absent.\n")
    print("| Source | S1 | S2 | S3 | S4 |")
    print("|---|---:|---:|---:|---:|")
    for name, x in layers.items():
        levels = [rms(x[a:b]) for a, b in SHOTS]
        values = " | ".join(f"{db(v):.2f}" if v > 0 else "—" for v in levels)
        print(f"| {name} | {values} |")

    print("\n### Cut checks\n")
    print("The 50 ms equal-power crossfades are centred on these zero-based "
          "sample positions. Steps are absolute differences between consecutive "
          "samples in the same channel. One count is 1/32,768 full scale.\n")
    print("| Cut | Sample | Time (s) | At cut L / R (counts) | Max within ±100 ms L / R (counts) | Worst step (dBFS) |")
    print("|---|---:|---:|---:|---:|---:|")
    for i, p in enumerate(EDGES[1:-1], 1):
        delta = np.abs(audio[p] - audio[p-1]) * 32768
        block = audio[p-RATE//10:p+RATE//10+1]
        high = np.abs(np.diff(block, axis=0)).max(axis=0)
        print(f"| S{i} → S{i+1} | {p:,} | {p/RATE:.6f} | "
              f"{delta[0]:.0f} / {delta[1]:.0f} | {high[0]*32768:.0f} / {high[1]*32768:.0f} "
              f"| {db(high.max()):.2f} |")

    print("\n### Cues left to the score\n")
    print("| Picture event | Onset (s) | Peak ±100 ms | RMS ±100 ms | RMS ±500 ms |")
    print("|---|---:|---:|---:|---:|")
    for f, name in [(72, "Centre cutoff"), (142, "First separation"), (282, "Skirt release")]:
        p = (f - 1) * SPF
        near = audio[p-RATE//10:p+RATE//10]
        around = audio[p-RATE//2:p+RATE//2]
        print(f"| E{f} · {name} | {p/RATE:.6f} | {db(peak(near)):.2f} | "
              f"{db(rms(near)):.2f} | {db(rms(around)):.2f} |")

    print("\n### Per second\n")
    print("| Time (s) | Peak | RMS |")
    print("|---|---:|---:|")
    for a in range(0, N, RATE):
        b = min(a + RATE, N)
        x = audio[a:b]
        print(f"| {a/RATE:g}–{b/RATE:g} | {db(peak(x)):.2f} | {db(rms(x)):.2f} |")


def main():
    layers = render()
    audio = write_pcm(encode(sum(layers.values())))
    report(audio, layers)


if __name__ == "__main__":
    main()
