"""Sound of Insert 1 (the navigator's chart): 112 frames at 24 fps, 48 kHz stereo 16 bit, numpy only.
Flight-deck air behind the lining (the hiss of E, muffled), a faint 103 Hz hum, the stopwatch ticking five
times a second, and the dry scratch of graphite that runs while the pencil line grows (frames 12 to 112).
Quiet: the film's music plays over it. Writes ambience.wav."""
import os, wave
import numpy as np

SR = 48000; FPS = 24; FRAMES = 112
N = int(round(FRAMES / FPS * SR))
t = np.arange(N) / SR
rng = np.random.default_rng(1973)


def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    w = 1 / (1 + (lo / np.maximum(f, 1e-6)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * w, len(x))


def chan(seed):
    r = np.random.default_rng(seed)
    air = band(r.standard_normal(N), 180, 2600) * 0.9                      # air over the skin, behind the lining
    rumble = band(r.standard_normal(N), 30, 140) * 1.6
    slow = 1 + 0.12 * np.sin(2 * np.pi * 0.31 * t + seed) + 0.06 * np.sin(2 * np.pi * 0.83 * t + 2 * seed)
    return (air * 0.030 + rumble * 0.030) * slow


L = chan(11); R = chan(23)
hum = 0.010 * np.sin(2 * np.pi * 103 * t) + 0.004 * np.sin(2 * np.pi * 206 * t + 0.7)
L += hum; R += hum * 0.9

# the stopwatch: five beats a second, a tiny click with a metallic ring, a little left of centre
tick = np.zeros(N)
k = np.arange(int(0.012 * SR)) / SR
click = (np.sin(2 * np.pi * 4300 * k) * 0.6 + np.sin(2 * np.pi * 6900 * k) * 0.4) * np.exp(-k * 520)
for i in range(int(FRAMES / FPS * 5) + 1):
    s = int(i * SR / 5 + 0.004 * SR * rng.standard_normal() * 0.1)
    e = min(N, s + len(click))
    if 0 <= s < N:
        tick[s:e] += click[:e - s] * (0.9 if i % 2 == 0 else 0.7)
L += tick * 0.020; R += tick * 0.012

# graphite on paper: band-limited noise with tooth, from the entry tick (frame 12) on; it stops when the line has turned south
scr = band(rng.standard_normal(N), 1500, 7000)
tooth = 0.55 + 0.45 * np.abs(band(rng.standard_normal(N), 6, 40)) / 0.02
tooth = np.clip(tooth, 0.3, 1.6)
env = np.clip((t - 11 / FPS) / 0.12, 0, 1) * np.clip((FRAMES / FPS - 0.05 - t) / 0.18, 0, 1)
pan = np.clip((t * FPS - 12) / 100.0, 0, 1)                                   # the tip travels left to right
scr = scr * tooth * env * 0.016
L += scr * (1 - 0.6 * pan); R += scr * (0.4 + 0.6 * pan)

st = np.stack([L, R], 1)
fade = np.clip(t / 0.02, 0, 1) * np.clip((t[-1] - t) / 0.02, 0, 1)            # 20 ms, so the plain cut does not click
st *= fade[:, None]
peak = np.abs(st).max()
limit = 10 ** (-12 / 20)                                                      # peaks at -12 dBFS: well below -3
st = st / peak * limit
pcm = np.round(st * 32767).astype('<i2')
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ambience.wav')
with wave.open(out, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print('wrote', out, 'samples', N, 'seconds', N / SR, 'peak dBFS', round(20 * np.log10(np.abs(pcm).max() / 32768), 2))
