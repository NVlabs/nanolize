"""Cinema documentary re-edit & sound design without BGM or synthetic speech.

Input 1 is the stereo, scoreless production bed, with untrimmed original
stems for the recut. Input 2 is NASA speech and PAO audio (or verified
pre-decoded 48 kHz float32 cache). Produces three sample-locked 24-bit
48 kHz FLAC deliverables:
  - <cut>.mix.flac     : Mastered cinema documentary stereo mix (-19.0 LUFS, <= -1.5 dBTP)
  - <cut>.effects.flac : Sculpted stereo effects/ambience bed (unducked for reference/remix)
  - <cut>.archive.flac : Restored archival NASA speech stem (mono, hum-free, Quindar-intact)
"""
import argparse
from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, minimum_filter1d

from edit import ROOT, baseline, cuts
from radio import BED, RATE, SOURCES, SPF, print_edl
from switches import warp

OUT = ROOT / 'out/refine'
F = SPF
TARGET_LUFS = -19.0
TRUE_PEAK_CEIL_DB = -2.00


def db(x):
    return 20.0 * np.log10(np.maximum(np.abs(x), 1.0e-12))


def gain(d):
    return 10.0 ** (np.asarray(d, dtype=np.float64) / 20.0)


def rms(a):
    return float(np.sqrt(np.mean(np.square(a, dtype=np.float64))))


def checksum(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def envelope(x, points):
    """Piecewise-linear gain in dB, on the source frame clock."""
    t, d = zip(*points)
    g = gain(np.interp(np.arange(len(x)), (np.asarray(t) - 1) * F, d)).astype(np.float32)
    x *= g[:, None] if x.ndim == 2 else g
    return x


def edges(x, count):
    a = np.linspace(0, 1, min(count, len(x) // 2), dtype=np.float32)
    w = np.sin(0.5 * np.pi * a) ** 2
    if x.ndim == 2:
        w = w[:, None]
    if len(w):
        x[:len(w)] *= w
        x[-len(w):] *= w[::-1]
    return x


def join(a, b, n):
    """Equal-power overlap of n samples. Only used for room tone."""
    n = min(n, len(a) // 2, len(b) // 2)
    if n <= 0:
        return np.concatenate((a, b))
    w = np.linspace(0, np.pi * 0.5, n, dtype=np.float32)[:, None]
    return np.concatenate((a[:-n], a[-n:] * np.cos(w) + b[:n] * np.sin(w), b[n:]))


def room(frames, *fragments):
    """Extend existing, event-free texture using unequal staggered rolls."""
    x = fragments[0].copy()
    i = 1
    while len(x) < frames * F:
        block = fragments[i % len(fragments)]
        assert len(block) > 2 * F
        a = (i * 4159) % (len(block) // 5)
        b = len(block) - (i * 2341) % (len(block) // 8)
        x = join(x, block[a:b], min(11520, len(block) // 5))
        i += 1
    return x[:frames * F]


def section(x, a, b):
    assert 1 <= a <= b <= len(x) // F, (a, b, len(x) // F)
    return x[(a - 1) * F:b * F].copy()


def level(x, profile, thresholds=(-8.0, 8.0), rate=1.0):
    """Gently rebalance the distance envelope without changing transients."""
    n = len(x) // F
    y = x.reshape(n, F, 2)
    power = (y * y).mean(axis=(1, 2))
    smooth = np.convolve(np.pad(power, (1, 1), mode='edge'), (0.18, 0.64, 0.18), 'valid')
    t, d = zip(*profile)
    corr = np.clip((np.interp(1 + np.arange(n), t, d) - 10 * np.log10(smooth + 1.0e-10)) * rate, *thresholds)
    return envelope(x, [(i + 1.5, u) for i, u in enumerate(corr)])


# ---------------------------------------------------------------------------
# Precision Zero-Phase DSP Primitives (float64 internal, 48 kHz)
# ---------------------------------------------------------------------------

def zp_butter(x, kind, fc, order=2, sr=RATE):
    """Zero-phase Butterworth filter (order*2 effective poles, -6 dB at fc)."""
    sos = signal.butter(order, fc, btype=kind, fs=sr, output='sos')
    if len(x) <= 3 * (2 * len(sos) + 1):
        return x.astype(np.float64, copy=True)
    return signal.sosfiltfilt(sos, x.astype(np.float64, copy=False), axis=0)


def rb_peaking_sos(freq, q, gain_db, sr=RATE):
    """RBJ Audio EQ Cookbook peaking filter as single-section SOS."""
    if abs(gain_db) < 1e-4 or freq <= 1.0 or freq >= sr * 0.49:
        return np.array([[1.0, 0.0, 0.0, 1.0, 0.0, 0.0]])
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * freq / sr
    alpha = np.sin(w0) / (2.0 * q)
    c = np.cos(w0)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * c
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * c
    a2 = 1.0 - alpha / A
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]])


def rb_lowshelf_sos(freq, slope_s, gain_db, sr=RATE):
    """RBJ low-shelf filter as single-section SOS."""
    if abs(gain_db) < 1e-4:
        return np.array([[1.0, 0.0, 0.0, 1.0, 0.0, 0.0]])
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * freq / sr
    c, s = np.cos(w0), np.sin(w0)
    alpha = (s / 2.0) * np.sqrt((A + 1.0 / A) * (1.0 / slope_s - 1.0) + 2.0)
    sq = 2.0 * np.sqrt(A) * alpha
    b0 = A * ((A + 1.0) - (A - 1.0) * c + sq)
    b1 = 2.0 * A * ((A - 1.0) - (A + 1.0) * c)
    b2 = A * ((A + 1.0) - (A - 1.0) * c - sq)
    a0 = (A + 1.0) + (A - 1.0) * c + sq
    a1 = -2.0 * ((A - 1.0) + (A + 1.0) * c)
    a2 = (A + 1.0) + (A - 1.0) * c - sq
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]])


def zp_bell(x, freq, q, gain_db, sr=RATE):
    """Zero-phase symmetric peaking EQ (exact gain_db total -> half per pass)."""
    if abs(gain_db) < 1e-4:
        return x.astype(np.float64, copy=False)
    sos = rb_peaking_sos(freq, q, gain_db * 0.5, sr)
    return signal.sosfiltfilt(sos, x.astype(np.float64, copy=False), axis=0)


def zp_lowshelf(x, freq, gain_db, slope_s=0.72, sr=RATE):
    """Zero-phase symmetric low-shelf EQ (exact gain_db total -> half per pass)."""
    if abs(gain_db) < 1e-4:
        return x.astype(np.float64, copy=False)
    sos = rb_lowshelf_sos(freq, slope_s, gain_db * 0.5, sr)
    return signal.sosfiltfilt(sos, x.astype(np.float64, copy=False), axis=0)


def smooth_hann(x, ms, sr=RATE):
    n = max(1, int(round(ms * sr / 1000.0)))
    w = np.hanning(2 * n + 3)[1:-1]
    w /= w.sum()
    return signal.oaconvolve(np.pad(x.astype(np.float64), n, mode='edge'), w, mode='valid')


def smooth_ramp(n, t_start_s, t_end_s, ramp_in_s, ramp_out_s, sr=RATE):
    """Smooth raised-cosine plateau [0..1] over [t_start_s, t_end_s]."""
    w = np.zeros(n, dtype=np.float64)
    a = max(0, int(round(t_start_s * sr)))
    b = min(n, int(round(t_end_s * sr)))
    if b <= a:
        return w
    w[a:b] = 1.0
    ri = min(int(round(ramp_in_s * sr)), (b - a) // 2)
    ro = min(int(round(ramp_out_s * sr)), (b - a) // 2)
    if ri > 0:
        w[a:a + ri] = np.sin(np.linspace(0.0, np.pi * 0.5, ri)) ** 2
    if ro > 0:
        w[b - ro:b] = np.cos(np.linspace(0.0, np.pi * 0.5, ro)) ** 2
    return w


def k_weight_filter(sr=RATE):
    """ITU-R BS.1770-4 K-weighting biquad cascade at 48 kHz."""
    b1 = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285])
    a1 = np.array([1.0, -1.69065929318241, 0.73248077421585])
    b2 = np.array([1.0, -2.0, 1.0])
    a2 = np.array([1.0, -1.99004745483398, 0.99007225036621])
    return np.vstack([signal.tf2sos(b1, a1), signal.tf2sos(b2, a2)])


def integrated_lufs(x, sr=RATE):
    """Exact ITU-R BS.1770-4 gated integrated loudness (stereo or mono)."""
    arr = x[:, None] if x.ndim == 1 else x
    y = signal.sosfilt(k_weight_filter(sr), arr.astype(np.float64), axis=0)
    win = int(round(0.400 * sr))
    hop = int(round(0.100 * sr))
    pwr = np.sum(y * y, axis=1)
    cs = np.concatenate([[0.0], np.cumsum(pwr)])
    starts = np.arange(0, max(1, len(pwr) - win + 1), hop)
    z = (cs[starts + win] - cs[starts]) / win
    lk = -0.691 + 10.0 * np.log10(np.maximum(z, 1e-12))
    # Stage 1 absolute gate: -70 LUFS
    m1 = lk > -70.0
    if not np.any(m1):
        return -120.0
    gamma_r = -0.691 + 10.0 * np.log10(np.mean(z[m1])) - 10.0
    # Stage 2 relative gate: -10 LU below ungated mean
    m2 = m1 & (lk > gamma_r)
    if not np.any(m2):
        return float(-0.691 + 10.0 * np.log10(np.mean(z[m1])))
    return float(-0.691 + 10.0 * np.log10(np.mean(z[m2])))


def synth_j2_chamber(ref_clip, frames, seed=11071969):
    """Replace short 1.25s chamber loop with seamless non-repeating noise matched
    to the exact Welch PSD of the real S-IVB J-2 recording (D.S1 frames 1..30),
    sculpted for vacuum hull-conducted vibration (zero looping, zero airy hiss).
    """
    n = frames * F
    rng = np.random.default_rng(seed)
    ref = ref_clip.astype(np.float64)
    # Match stereo Welch magnitude spectrum independently with high inter-channel coherence
    nperseg = 4096
    f_psd, p_l = signal.welch(ref[:, 0], fs=RATE, nperseg=nperseg)
    _, p_r = signal.welch(ref[:, 1], fs=RATE, nperseg=nperseg)
    p_mid = 0.5 * (p_l + p_r)
    # Generate coherent + tiny stereo decorrelated noise in frequency domain
    nfft = 1 << (n - 1).bit_length()
    freqs = np.fft.rfftfreq(nfft, d=1.0 / RATE)
    mag = np.sqrt(np.maximum(np.interp(freqs, f_psd, p_mid), 1e-18))
    # Smoothly roll off high-frequency air rattle above 260 Hz for true vacuum conduction
    vac_shape = 1.0 / np.sqrt(1.0 + (freqs / 240.0) ** 4)
    vac_shape *= 1.0 / np.sqrt(1.0 + (26.0 / np.maximum(freqs, 1.0)) ** 6)
    # Retain very subtle structural shimmer 240-900 Hz at -14 dB
    vac_shape = np.maximum(vac_shape, 0.20 / np.sqrt(1.0 + (freqs / 850.0) ** 4))
    mag *= vac_shape

    # Common mono hull core (92%) + tiny stereo variation (8%) for L/R corr ~0.96
    ph_common = rng.uniform(0.0, 2.0 * np.pi, len(freqs))
    ph_l = ph_common + rng.normal(0.0, 0.22, len(freqs))
    ph_r = ph_common + rng.normal(0.0, 0.22, len(freqs))
    xl = np.fft.irfft(mag * np.exp(1j * ph_l), n=nfft)[:n]
    xr = np.fft.irfft(mag * np.exp(1j * ph_r), n=nfft)[:n]
    out = np.stack([xl, xr], axis=1)
    # Match exact broadband RMS of source D.S1 chamber
    target_rms = rms(ref)
    cur_rms = rms(out)
    if cur_rms > 1e-12:
        out *= target_rms / cur_rms
    return out.astype(np.float32)


def load_plate(p, stems=None):
    if checksum(p) != BED:
        raise ValueError('The stereo stem has changed')
    x, s = sf.read(p, dtype='float32', always_2d=True)
    old = baseline()
    assert s == RATE and x.shape == (F * old.n, 2)
    rolls = {}
    for c in old:
        rolls.setdefault(c.key, []).append(section(x, c.f, c.g))
    for k, r in rolls.items():
        if len(r) > 1:
            for u in r:
                edges(u, 178)
    out = {k: np.concatenate(r) for k, r in rolls.items()}
    if stems is not None:
        index = json.loads((ROOT / 'reference/sound.json').read_text())
        for k in ('LB', 'D', 'H', 'J'):
            sp = stems / k / 'ambience.wav'
            entry = index[k]
            assert checksum(sp) == entry['sha256'], sp
            a, hz = sf.read(sp, dtype='float32', always_2d=True)
            assert hz == RATE and a.shape == (entry['pairs'], 2)
            pad = entry['frames'] * F - len(a)
            assert abs(pad) < 25
            if pad > 0:
                a = np.pad(a, ((0, pad), (0, 0)))
            if k == 'J':
                for i, (lo, hi) in enumerate([(1, 211), (212, 281), (282, 334), (335, 431),
                                              (432, 501), (648, 863)], 1):
                    out[f'J.S{i}'] = section(a, lo, hi)
                continue
            offsets = list(entry['offsets'].values()) + [entry['frames']]
            for j, (lo, hi) in enumerate(zip(offsets, offsets[1:]), 1):
                out[f'{k}.S{j}'] = section(a, lo + 1, hi)
    return out


def splice(*pieces):
    """A short taper on internal edits. Keep the exact sample addresses."""
    return np.concatenate([edges(x.copy(), round(0.0035 * RATE)) for x in pieces])


def panel(r):
    """Preserve DSKY attacks, releases, finger rubs and their pitches."""
    a = room(323, section(r, 1, 37), section(r, 78, 101), section(r, 83, 109))
    for f in (41, 47, 53, 59, 65, 118):
        at = round((warp('I.S2', f) - 1) * F)
        x = section(r, f - 2, f + 3)
        start = at - 2 * F
        w = edges(np.ones((len(x), 1), 'f'), int(0.020 * RATE))
        old = a[start:start + len(w)]
        old[:] = np.sqrt(1.0 - w) * old + np.sqrt(w) * x
    return a


def distant(rolls):
    lag = 1 + 1000 / 343 * 24
    near = level(rolls['LC.S4'].copy(), [(1, -24.2), (32, -23.9), (61, -23.7)], rate=0.86)
    far = level(rolls['LC.S5'].copy(), [(1, -25.5), (20, -24.4), (36, -21.4), (52, -20.1),
                                        (79, -20.6), (105, -19.4)], (-9, 7), 0.85)
    crane = level(rolls['LC.S2'].copy(), [(1, -25.2), (62, -24.1)], rate=0.65)
    x = room(218, crane, section(near, 2, 60), section(far, 40, 98), section(near, 4, 58),
             section(crane, 5, 59), section(far, 56, 90))
    level(x, [(1, -26.5), (lag - 16, -26.0), (lag, -25), (lag + 12, -22.4), (145, -21.7),
              (186, -21.2), (218, -21.8)], (-6, 6), 0.81)
    return x, far


def design(rolls):
    """One continuous edit by sound perspective. All indices inclusive."""
    src = {k: v.copy() for k, v in rolls.items()}
    s = lambda k, a, b: section(rolls[k], a, b)
    src['LC.Lift'], src['LC.S5'] = distant(rolls)
    envelope(src['LC.S3'], [(1, 0), (56, -0.6), (62, -2.0)])
    air = [s('D.S3', 2, 33), s('D.S6', 9, 60), s('D.S4', 41, 69), s('D.S1', 48, 69)]
    src['D.Parking'] = room(144, *air)

    # Non-repeating Welch-PSD-matched vacuum hull-conducted J-2 chamber texture
    j2_ref = s('D.S1', 1, 30)
    thrust = synth_j2_chamber(j2_ref, 221, seed=1101)
    envelope(thrust, [(1, -38.0), (4, -15.0), (12, -5.4), (221, -5.4)])
    src['D.Cover'], src['D.Port'] = thrust[:118 * F], thrust[118 * F:]

    airbed = room(234, *air[::-1])
    vib = synth_j2_chamber(j2_ref, 234, seed=1102)
    weight = np.interp(np.arange(len(vib)), np.array([0, 23, 27, 35, 119, 125, 144, 177, 197]) * F,
                       [1.0, 1.0, 0.62, 0.0, 0.0, 0.05, 0.41, 0.91, 1.0])
    src['D.Stage'] = src['D.Aft'] = (airbed * np.sqrt(1.0 - weight[:, None] ** 2) + vib * weight[:, None]).astype('f')
    envelope(src['D.Stage'], [(1, -5.4), (25, -5.4), (35, 0.0), (119, 0.0), (177, -3.7), (234, -3.7)])

    rise = synth_j2_chamber(j2_ref, 156, seed=1103)
    airbed = room(156, *air[::-1])
    weight = np.interp(np.arange(len(rise)), np.array([45, 51, 70, 105, 121]) * F, [0.0, 0.07, 0.48, 0.94, 1.0])
    src['D.Ignition'] = (airbed * np.sqrt(1.0 - weight[:, None] ** 2) + rise * weight[:, None]).astype('f')
    src['D.Dawn'] = synth_j2_chamber(j2_ref, 214, seed=1104)

    d = lambda a, b: s('D.S2', a, b)
    x = splice(d(1, 49), room(30, d(27, 49), d(14, 33)), d(58, 63),
               room(93, d(34, 55), d(18, 32), d(29, 44)), d(63, 70),
               d(93, 105), s('D.S3', 3, 7))
    assert len(x) == 204 * F
    src['D.S2'], src['D.Arm'] = x[:105 * F], x[105 * F:]

    def check(n, f):
        return splice(room(f - 8, *air), s('D.S3', 41, 57), room(n - f - 9, *air[1:]))

    src['D.Turn'] = check(238, 225)
    src['D.S3'] = check(124, 98)
    assert len(src['D.S5']) == 185 * F, 'Untrimmed D stem required'
    src['D.Extract'] = room(182, *air[::-1])
    src['D.S6'] = room(71, s('D.S6', 9, 61), *air)
    src['E.Brake'] = s('E.S4', 6, 69) * gain(-2.7)
    src['F.S1'] = room(119, s('F.S1', 1, 88), s('F.S1', 32, 74), s('F.S3', 32, 86))
    src['F.Clear'] = s('F.S2', 1, 70)
    cabin = [s('F.S3', 33, 87), s('F.S2', 54, 69), s('F.S4', 58, 99), s('F.S1', 46, 86)]
    src['F.Window'] = room(144, *cabin)
    src['F.Inverted'] = room(204, *cabin[::-1]) * gain(-2.5)
    src['F.Goodbye'] = room(144, *cabin[2:], *cabin[:2]) * gain(-3.6)
    run = room(268, *cabin[:3], *cabin[::-1])
    src['F.Depart'] = envelope(run, [(1, -3.0), (35, -4.0), (156, -5.2), (247, -8.0), (268, -12.0)])
    src['G.S3'] = splice(s('G.S3', 1, 36), s('G.S3', 41, 64), s('G.S3', 37, 70))
    src['H.S2'] = splice(s('H.S2', 1, 60), s('H.S2', 17, 26))
    src['H.Card'] = room(116, s('H.S1', 4, 49), s('H.S2', 15, 56))
    low = [s('I.S3', 15, 78), s('I.S1', 80, 116), s('I.S5', 87, 136)]
    src['I.S1'] = splice(rolls['I.S1'], s('I.S1', 85, 101))
    src['I.S2'] = panel(rolls['I.S2'])
    src['I.S3'] = room(229, rolls['I.S3'], *low[::-1])
    src['I.West'] = room(156, s('I.S5', 105, 172), *low)
    src['I.DAC'] = room(240, s('I.S5', 104, 132), s('I.S6', 35, 127), *low)
    lead = room(1014 + 36, s('I.S6', 1, 144), s('I.S5', 107, 172), s('I.S6', 28, 151),
                s('I.S3', 20, 90), s('I.S6', 57, 140))
    j = rolls['J.S1'].copy()
    level(lead, [(1, -26.8), (470, -26.5), (850, -25.6), (1014, -24.8)], rate=0.42)
    envelope(j, [(1, -3.0), (110, -2.3), (205, -2.0)])
    src['I.S6'] = join(lead, j, 36 * F)
    for k in ('I.Track', 'I.Cross'):
        src[k] = src['I.S6']
    envelope(src['J.S2'], [(1, -1.6), (60, -1.8), (67, -1.8), (68, 0.6), (70, 0.8)])
    envelope(src['J.S3'], [(1, 0.5), (18, 0), (52, 0.4), (53, 0.6)])
    level(src['J.S4'][:17 * F], [(1, -24.9), (17, -25.7)], rate=0.75)
    src['J.S5'] = splice(s('J.S5', 1, 17), s('J.S5', 26, 70), s('J.S5', 55, 62))
    envelope(src['J.S5'], [(1, -6.4), (10, -6.4), (23, -7.0), (34, -6.2), (67, -8.4)])
    silence = [s('J.S6', 9, 158), s('J.S6', 38, 180)]
    src['J.Probe'] = room(160, *silence)
    src['J.Bell'] = room(173, *silence[::-1])
    src['J.S6'] = room(312, *silence)
    envelope(src['J.Probe'], [(1, 6.0), (35, 3.0), (130, 1.8)])
    envelope(src['J.S6'], [(1, 0.0), (250, -1.0), (298, -3.0), (312, -60.0)])
    src['T.S1'] = np.zeros((260 * F, 2), 'f')
    return src


def edit_bed(name, film, src):
    x = np.empty((film.n * F, 2), 'f')
    group = {
        'G': -5.6, 'I': -4.1, 'J': -4.2, 'E': -5.0, 'LB': -2.5, 'LC': -0.55, 'LD': -2.5, 'LE': -1.5
    }
    skip = set()
    for c in film:
        k = c.key
        out = x[(c.f - 1) * F:c.g * F]
        if k == 'T.S1':
            out[:] = 0.0
            continue
        clip = src[k]
        if k == 'I.S5':
            out[:] = section(clip, c.a, c.b)
        elif k in ('I.Track', 'I.Cross', 'I.S6', 'G.S3', 'D.Stage', 'D.Aft'):
            out[:] = section(clip, c.a, c.b)
            if c.a != 1:
                skip.add(c.f)
        elif k == 'LC.Lift' and len(clip) != len(out):
            out[:] = section(clip, c.a, c.b)
        elif len(clip) == len(out):
            out[:] = clip
        elif name == 'liftoff':
            ratio = Fraction(c.n, len(clip) // F)
            out[:] = signal.resample_poly(clip, ratio.numerator, ratio.denominator, axis=0)[:len(out)]
        else:
            raise AssertionError((c, len(clip)))
        out *= float(gain(group.get(k.split('.')[0], 0)))
        if k in ('D.Arm', 'D.Port') or (name == 'apollo11' and k in
                                        ('LB.S2', 'LB.S3', 'LB.S4', 'LB.S5', 'LB.S6')):
            skip.add(c.f)
    # Continuous C1-smooth mirrored-handle crossfade at shot cuts (exact zero step-discontinuity!)
    h_xf = round(0.008 * RATE)  # 8 ms half-window (16 ms total smooth blend)
    u = np.linspace(0.0, 1.0, 2 * h_xf, dtype=np.float64)
    w_in = (0.5 * (1.0 - np.cos(np.pi * u)))[:, None]
    w_out = 1.0 - w_in
    for c in film:
        if c.f in skip or c.key == 'T.S1':
            continue
        i = (c.f - 1) * F
        if i >= h_xf and i + h_xf <= len(x):
            L = x[i - h_xf:i].astype(np.float64)
            R = x[i:i + h_xf].astype(np.float64)
            L_ext = np.concatenate((L, L[::-1]), axis=0)
            R_ext = np.concatenate((R[::-1], R), axis=0)
            x[i - h_xf:i + h_xf] = (L_ext * w_out + R_ext * w_in).astype(np.float32)
    return edges(x, round(RATE * 0.068))


def decode(folder, cache, needed):
    cache.mkdir(parents=True, exist_ok=True)
    clips = {}
    for key, limit in needed.items():
        url, sha = SOURCES[key]
        path = cache / (sha[:12] + '.f32')
        n = round((limit + 0.25) * RATE)
        if not path.exists() or path.stat().st_size // 4 < n:
            if folder is None:
                raise FileNotFoundError(f'Missing decoded cache {path} and no archive MP3 folder provided')
            src = folder / (key + '.mp3')
            if not src.is_file():
                raise FileNotFoundError(f'{src} required from {url}')
            if checksum(src) != sha:
                raise ValueError('Archive input changed ' + url)
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-i', str(src),
                            '-map', '0:a:0', '-t', str(limit + 0.50), '-ac', '1', '-ar', str(RATE),
                            '-f', 'f32le', '-y', str(path)], check=True)
        clips[key] = np.memmap(path, dtype='<f4', mode='r')
        assert len(clips[key]) >= n
    return clips


# ---------------------------------------------------------------------------
# Part B1: Archival NASA Voice Restoration & Perspective Conditioning
# ---------------------------------------------------------------------------

# Empirically measured drifted 60 Hz mains hum & harmonics per source/take range
# (1969 NASA analog tape transport speed drift: 59.45–60.32 Hz)
def hum_notches_for_take(source, a_sec):
    if source == 'ag0000000ag':
        return [(60.32, 24.0, -22.0), (120.63, 30.0, -11.0), (180.95, 36.0, -5.5)]
    if source == 'separation':
        return [(60.25, 24.0, -24.0), (120.48, 30.0, -11.0), (180.72, 36.0, -5.5)]
    if source == 'prePDI':
        return [(60.20, 24.0, -22.0), (120.40, 30.0, -10.0), (180.60, 36.0, -4.0)]
    if source == 'paoloop':
        return [(60.20, 24.0, -22.0), (120.40, 30.0, -10.0), (180.60, 36.0, -5.5)]
    if source in ('day4', 'day5'):
        return [(59.65, 24.0, -12.0), (119.25, 30.0, -7.5)]
    if source == 'day1':
        if a_sec < 120.0:
            return [(59.60, 24.0, -12.0), (119.20, 30.0, -6.0)]
        if a_sec < 128.0:
            return [(59.45, 24.0, -12.0), (118.35, 30.0, -7.0)]
        if a_sec < 145.0:
            return [(59.45, 24.0, -10.0), (118.80, 30.0, -7.5)]
        if a_sec < 300.0:
            return [(59.50, 24.0, -14.0), (118.95, 30.0, -9.0), (178.40, 36.0, -4.5)]
        return [(60.20, 24.0, -18.0), (120.40, 30.0, -8.0), (180.65, 36.0, -4.5)]
    return [(60.0, 24.0, -16.0), (120.0, 30.0, -8.0)]


def quindar_mask(x, sr=RATE):
    """Detect iconic Apollo 2525 Hz / 2475 Hz Quindar tones (0=speech, 1=Quindar).
    Used to protect Quindar bursts from dynamic harshness EQ and exclude them from ducking.
    """
    n = len(x)
    q_band = zp_butter(zp_butter(x, 'high', 2425.0, 2, sr), 'low', 2575.0, 2, sr)
    s_band = zp_butter(zp_butter(x, 'high', 260.0, 2, sr), 'low', 3400.0, 2, sr)
    hop = int(0.010 * sr)
    win = int(0.080 * sr)
    qp = np.concatenate([[0.0], np.cumsum(q_band * q_band)])
    sp = np.concatenate([[0.0], np.cumsum(s_band * s_band)])
    idx = np.arange(0, n, hop)
    lo = np.maximum(0, idx - win // 2)
    hi = np.minimum(n, idx + win // 2)
    q_e = (qp[hi] - qp[lo]) / np.maximum(hi - lo, 1)
    s_e = (sp[hi] - sp[lo]) / np.maximum(hi - lo, 1)
    ratio = q_e / np.maximum(s_e, 1e-12)
    # Quindar burst typically concentrates >45% of voice-band energy in 2425..2575 Hz
    m = np.clip((ratio - 0.38) / 0.28, 0.0, 1.0)
    m[q_e < 1e-6] = 0.0
    m = maximum_filter1d(m, size=5)
    m = gaussian_filter1d(m, sigma=2.0)
    return np.interp(np.arange(n), idx, m)


def restore_take_audio(raw_clip, a_sec, b_sec, source, sr=RATE):
    """Restore one archival NASA take using 1.0s padding handles so zero-phase
    filters have zero boundary artifacts. Strictly preserves Quindar tones.
    """
    a_idx = round(a_sec * sr)
    b_idx = round(b_sec * sr)
    pad = sr  # 1.0 second handle on each side
    lo = max(0, a_idx - pad)
    hi = min(len(raw_clip), b_idx + pad)
    y = raw_clip[lo:hi].astype(np.float64)
    if len(y) < 128:
        return y[a_idx - lo:b_idx - lo]

    # 1. Zero-phase 6-pole Butterworth HPF @ 145 Hz:
    #    crushes 60 Hz hum by ~46 dB + eliminates low-frequency rumble while keeping male voice warmth
    y = zp_butter(y, 'high', 145.0, order=3, sr=sr)

    # 2. Source/take-specific drifted mains hum notches (60.x, 120.x, 180.x Hz)
    for freq, q, g_db in hum_notches_for_take(source, a_sec):
        y = zp_bell(y, freq, q, g_db, sr=sr)

    # 3. Gentle high-frequency bandwidth hygiene (completely spares 2475/2525 Hz Quindars)
    lpf_hz = 4400.0 if source in ('separation', 'prePDI') else 5100.0
    y = zp_butter(y, 'low', lpf_hz, order=2, sr=sr)

    # 4. Gentle dynamic harshness controller (1.5-2.35 kHz, max -2.5 dB, Quindar-protected!)
    qm = quindar_mask(y, sr=sr)
    harsh_band = zp_butter(zp_butter(y, 'high', 1500.0, 2, sr), 'low', 2350.0, 2, sr)
    body_band = zp_butter(zp_butter(y, 'high', 300.0, 2, sr), 'low', 1050.0, 2, sr)
    hop = 240  # 5 ms
    win = 1200  # 25 ms
    hp_cs = np.concatenate([[0.0], np.cumsum(harsh_band * harsh_band)])
    bp_cs = np.concatenate([[0.0], np.cumsum(body_band * body_band)])
    idx = np.arange(0, len(y), hop)
    s0 = np.maximum(0, idx - win // 2)
    s1 = np.minimum(len(y), idx + win // 2)
    h_db = 10.0 * np.log10(np.maximum((hp_cs[s1] - hp_cs[s0]) / np.maximum(s1 - s0, 1), 1e-12))
    b_db = 10.0 * np.log10(np.maximum((bp_cs[s1] - bp_cs[s0]) / np.maximum(s1 - s0, 1), 1e-12))
    excess = np.maximum(0.0, (h_db - b_db) - (-3.5))
    cut_db = np.minimum(2.5, excess * 0.35)
    cut_db = gaussian_filter1d(cut_db, sigma=4.0)
    cut_full = np.interp(np.arange(len(y)), idx, cut_db) * (1.0 - qm)
    # Apply dynamic attenuation smoothly to harsh band only
    y = y + harsh_band * (10.0 ** (-cut_full / 20.0) - 1.0)

    return y[a_idx - lo:b_idx - lo]


# Speaker perspective role per cue index (1-based from subs.SPEECH, excluding DSE silent cards)
# Ground: PAO (Launch Control / Public Affairs) & HOUSTON (Mission Control CAPCOM)
# Spacecraft: COLUMBIA (CSM) & EAGLE / TRANQUILITY BASE (LM)
# Overlap: dual-speaker overlapping lines -> neutral centered
SPEAKER_ROLE_BY_TEXT = {
    # Launch PAO (Jack King)
    'Guidance is internal.': 'pao',
    'Twelve, eleven, ten, nine.': 'pao',
    'Ignition sequence start.': 'pao',
    'Zero. All engines running.': 'pao',
    'Liftoff. We have a liftoff.': 'pao',
    'Thirty-two minutes past the hour.': 'pao',
    'Liftoff on Apollo 11.': 'pao',
    "We're awaiting confirmation|of separation.": 'pao',
    'Cutoff.': 'pao',
    # Houston CAPCOM
    'Roger, we copy.': 'houston',
    'Roger, roll.': 'houston',
    'Roger, we confirm skirt sep.': 'houston',
    'Roger, tower.': 'houston',
    'Apollo 11, this is Houston.': 'houston',
    'You are confirmed Go for orbit.': 'houston',
    'Apollo 11, this is Houston.|Radio check, over.': 'houston',
    'Loud and clear now, Mike.': 'houston',
    'And we understand|that you are docked.': 'houston',
    "Roger, you're Go for LM ejection.": 'houston',
    'Roger, copy cryo press light.': 'houston',
    "Eleven, this is Houston.|You're Go for LOI, over.": 'houston',
    'Roger. How does it look, Neil?': 'houston',
    'Rog.': 'houston',
    'Looking good to us, over.': 'houston',
    "Roger, we got you.|We're Go on that alarm.": 'houston',
    'Roger, copy.': 'houston',
    'Roger, 1201 alarm.': 'houston',
    "We're Go. Same type. We're Go.": 'houston',
    'Roger, 1202. We copy it.': 'houston',
    'Sixty seconds.': 'houston',
    'We copy you down, Eagle.': 'houston',
    'Roger, Twan… Tranquility.|We copy you on the ground.': 'houston',
    'You got a bunch of guys|about to turn blue.': 'houston',
    "We're breathing again.|Thanks a lot.": 'houston',
    # Columbia (CSM — Armstrong/Collins/Aldrin ascent & Collins solo orbit)
    'Inboard cutoff.': 'columbia',
    'Staging.': 'columbia',
    'And ignition.': 'columbia',
    'We got skirt sep.': 'columbia',
    "Tower's gone.": 'columbia',
    'Yeah, they finally gave me|a window to look out.': 'columbia',
    'Staging and ignition.': 'columbia',
    '…Ignition.': 'columbia',
    "That's affirmative.": 'columbia',
    'Thank you.': 'columbia',
    'Houston, we are Sep.': 'columbia',
    'We have a cryo press light.': 'columbia',
    '…Roger, Go for LOI.': 'columbia',
    "I think you've got a fine looking|flying machine there, Eagle,": 'columbia',
    "despite the fact you're upside down.": 'columbia',
    'There you go. One minute till TIG.': 'columbia',
    'You guys take care.': 'columbia',
    'Thrusting.': 'columbia',
    'Eagle, this is Columbia.': 'columbia',
    'They just gave you a Go|for powered descent.': 'columbia',
    # Overlaps -> neutral centered
    '– Roger, we got a roll program.|– Tower cleared.': 'overlap',
    "– That's affirmative.|– Program alarm.": 'overlap',
    '– Copy.|– Program alarm.': 'overlap',
    '– Thirty seconds.|– …forward just…': 'overlap',
}


def cue_role(en_text):
    if en_text in SPEAKER_ROLE_BY_TEXT:
        return SPEAKER_ROLE_BY_TEXT[en_text]
    return 'eagle'


def apply_speaker_perspective(voice_mono, cues, sr=RATE):
    """Subtle Ground (PAO/Houston) vs Spacecraft (Columbia/Eagle) acoustic differentiation.
    Direct voice remains firmly centered (mono-compatible). Spacecraft lines get a
    whisper-subtle (-22.5 dB) tight metal-cabin early-reflection sheen on the stereo Side
    channel only (cancels identically in mono sum (L+R)/2!).
    """
    n = len(voice_mono)
    qm = quindar_mask(voice_mono, sr=sr)

    # Pre-compute the 4 subtle tonal EQ flavors cleanly on the restored voice
    v_pao = zp_bell(zp_bell(voice_mono, 420.0, 1.10, -1.0, sr), 1800.0, 1.10, +1.3, sr)
    v_hou = zp_bell(zp_bell(zp_bell(voice_mono, 320.0, 1.00, +1.0, sr), 520.0, 1.20, -1.0, sr), 1850.0, 1.25, +1.5, sr)
    v_col = zp_butter(zp_bell(zp_bell(voice_mono, 470.0, 1.15, -0.8, sr), 1650.0, 1.30, +1.2, sr), 'low', 3600.0, 1, sr)
    v_eag = zp_butter(zp_bell(zp_bell(voice_mono, 570.0, 1.25, -1.4, sr), 1480.0, 1.15, +1.5, sr), 'low', 3300.0, 1, sr)

    w_pao = np.zeros(n, dtype=np.float64)
    w_hou = np.zeros(n, dtype=np.float64)
    w_col = np.zeros(n, dtype=np.float64)
    w_eag = np.zeros(n, dtype=np.float64)

    for c in cues:
        if c['source'] == 'DSE transcript':
            continue
        role = cue_role(c['en'])
        if role == 'overlap':
            continue
        a = max(0, c['start'] - int(0.06 * sr))
        b = min(n, c['end'] + int(0.06 * sr))
        if role == 'pao':
            w_pao[a:b] = 1.0
        elif role == 'houston':
            w_hou[a:b] = 1.0
        elif role == 'columbia':
            w_col[a:b] = 1.0
        elif role == 'eagle':
            w_eag[a:b] = 1.0

    # Smooth 45 ms transitions and normalize weights + bypass during Quindar bursts
    w_pao = smooth_hann(w_pao, 45.0, sr) * (1.0 - qm)
    w_hou = smooth_hann(w_hou, 45.0, sr) * (1.0 - qm)
    w_col = smooth_hann(w_col, 45.0, sr) * (1.0 - qm)
    w_eag = smooth_hann(w_eag, 45.0, sr) * (1.0 - qm)
    w_sum = w_pao + w_hou + w_col + w_eag
    scale = np.where(w_sum > 1.0, 1.0 / np.maximum(w_sum, 1e-9), 1.0)
    w_pao *= scale
    w_hou *= scale
    w_col *= scale
    w_eag *= scale
    w_flat = np.clip(1.0 - (w_pao + w_hou + w_col + w_eag), 0.0, 1.0)

    out_mono = w_flat * voice_mono + w_pao * v_pao + w_hou * v_hou + w_col * v_col + w_eag * v_eag

    # Whisper-subtle tight spacecraft cabin early reflections on Side channel ONLY (-22.5 dB)
    craft_w = np.clip(w_col * 0.8 + w_eag * 1.0, 0.0, 1.0)
    craft_band = zp_butter(zp_butter(out_mono * craft_w, 'high', 520.0, 2, sr), 'low', 2400.0, 2, sr)
    side = np.zeros(n, dtype=np.float64)
    # Alternating polarity short metallic capsule taps (3.1, 5.7, 8.8, 11.9 ms)
    for ms, amp in [(3.1, +0.42), (5.7, -0.35), (8.8, +0.26), (11.9, -0.20)]:
        d = int(round(ms * sr / 1000.0))
        if d < n:
            side[d:] += craft_band[:-d] * amp
    side *= float(gain(-22.5))
    return out_mono, side


# Take-level voice trims & local peak control
VOICE_TAKE_TRIMS_DB = {
    'Guidance and start sequence': +1.5,
    'Zero and release': +2.2,
    'Liftoff': +1.2,
    'Tower clearance': +1.6,
    'S-IVB restart call': +0.8,
    'S-IVB restart cutoff': +1.4,
    'LOI readback': +1.6,
    'Air to ground decision': +1.5,
    'Second 1202': +1.2,
    'Last 1202, LPD 35 and 33 degrees': +0.7,
    '400 feet': +0.9,
    '220 feet, forward speed and descent': +1.1,
}

# Smooth local spot rides (start_s, end_s, gain_db, ramp_in_s, ramp_out_s) for hot peaks / quiet words
VOICE_SPOT_RIDES = [
    (3.85, 5.62, +1.4, 0.05, 0.09),      # "Guidance is internal." clear opening
    (65.31, 65.68, -1.2, 0.035, 0.09),   # "Staging." hot transient
    (67.62, 68.03, -1.0, 0.035, 0.09),   # "And ignition." hot transient
    (106.17, 106.50, -1.8, 0.035, 0.09), # "...Ignition." peak control
    (118.14, 118.49, -1.0, 0.035, 0.09), # "Cutoff." peak control
    (224.91, 225.12, -0.6, 0.035, 0.09), # "Thrusting." peak control
]


def build_voice_stem(name, n_samples, clips, edl, cues):
    """Assemble and restore the archival NASA voice track, preserving exact sample addresses."""
    voice = np.zeros(n_samples, dtype=np.float64)
    meters = []

    # Map cues by take window so active-frame leveling focuses strictly on spoken words
    for t in edl:
        a_restored = restore_take_audio(clips[t.source], t.a, t.b, t.source, sr=RATE)
        # Measure active speech frames (50 ms) inside cue spans belonging to this take
        take_cues = [c for c in cues if c['source'] == t.source and c['start'] >= t.start - 2000 and c['end'] <= t.end + 2000]
        frame_levels = []
        if take_cues:
            for c in take_cues:
                s0 = max(0, c['start'] - t.start)
                s1 = min(len(a_restored), c['end'] - t.start)
                seg = a_restored[s0:s1]
                nf = len(seg) // 2400
                if nf > 0:
                    frms = seg[:nf * 2400].reshape(nf, 2400)
                    frame_levels.append(db(np.sqrt(np.mean(frms * frms, axis=1))))
        if frame_levels:
            lv = np.concatenate(frame_levels)
            # Focus on active speech within 14 dB of peak frame
            active = lv[lv > np.max(lv) - 14.0]
            reference = float(np.percentile(active if len(active) else lv, 82))
        else:
            nf = len(a_restored) // 2400
            frms = a_restored[:nf * 2400].reshape(nf, 2400)
            lv = db(np.sqrt(np.mean(frms * frms, axis=1)))
            reference = float(np.percentile(lv, 86))

        extra_trim = VOICE_TAKE_TRIMS_DB.get(t.note, 0.0) if name == 'apollo11' else 0.0
        target_lvl = t.level + extra_trim
        # Allow clean headroom (cap peak at -4.5 dBFS before master trim, avoid over-crushing one-word takes)
        adj = min(target_lvl - reference, -4.5 - float(db(np.max(np.abs(a_restored)))))
        a = a_restored * float(gain(adj))
        a = edges(a.astype(np.float32), round(RATE * t.fade)).astype(np.float64)
        assert t.end <= len(voice) and len(a) == t.end - t.start
        voice[t.start:t.end] = a
        meters.append(dict(**asdict(t), reference_dbfs=reference, gain_db=float(adj),
                           peak_dbfs=float(db(np.max(np.abs(a))))))

    if name == 'apollo11':
        for t0, t1, g_db, ri, ro in VOICE_SPOT_RIDES:
            w = smooth_ramp(n_samples, t0, t1, ri, ro, RATE)
            voice *= 10.0 ** (w * g_db / 20.0)

    voice_mono, voice_side = apply_speaker_perspective(voice, cues, sr=RATE)
    return voice_mono, voice_side, meters


# ---------------------------------------------------------------------------
# Part B2: Theatrical Cinema Sound Design on Effects Bed
# ---------------------------------------------------------------------------

def octave_down_sub(mono_sig, sr=RATE):
    """Phase-locked octave-down sub-harmonic (27–58 Hz) derived from F-1 engine band (56–112 Hz).
    Tracks the real Saturn V rumble envelope and pressure fluctuations organically with zero drone.
    """
    band = zp_butter(zp_butter(mono_sig, 'high', 56.0, 2, sr), 'low', 112.0, 2, sr)
    analytic = signal.hilbert(band)
    env = np.abs(analytic)
    phase = np.unwrap(np.angle(analytic))
    sub = env * np.cos(0.5 * phase)
    sub = zp_butter(zp_butter(sub, 'high', 26.0, 2, sr), 'low', 62.0, 2, sr)
    s_ref = np.std(band)
    s_sub = np.std(sub)
    if s_sub > 1e-12:
        sub *= (s_ref / s_sub)
    return sub


def saturn_nwave_crackle(mono_sig, sr=RATE, seed=19690716):
    """Physically grounded supersonic Saturn V N-wave acoustic crackle triggered
    on the bed's own steepest pressure rises (70–900 Hz gradient peaks).
    Produces authentic positive pressure-derivative skewness characteristic of F-1 shockwaves.
    """
    rng = np.random.default_rng(seed)
    n = len(mono_sig)
    core = zp_butter(zp_butter(mono_sig, 'high', 70.0, 2, sr), 'low', 900.0, 2, sr)
    grad = np.gradient(core)
    std = float(np.std(grad))
    if std < 1e-12:
        return np.zeros((n, 2), dtype=np.float64)
    grad /= std
    peaks, props = signal.find_peaks(grad, height=1.85, distance=72)
    if len(peaks) == 0:
        return np.zeros((n, 2), dtype=np.float64)

    # Local envelope gate so crackle only fires when F-1 engines are roaring
    env = np.sqrt(smooth_hann(mono_sig * mono_sig, 35.0, sr))
    env_norm = np.clip(env / (np.percentile(env, 95) + 1e-9), 0.0, 1.2)

    sizes = rng.integers(0, 3, size=len(peaks))
    pans = rng.uniform(-0.55, 0.55, size=len(peaks))
    u = np.arange(480, dtype=np.float64) / sr
    out = np.zeros((n, 2), dtype=np.float64)
    for i, tau in enumerate((0.00045, 0.00085, 0.00150)):
        # Asymmetric Friedlander / N-wave pressure pulse: fast rise, sharp decay, rarefaction tail
        k = (1.0 - u / tau) * np.exp(-u / tau) * (1.0 - np.exp(-u / 5.5e-5))
        k /= np.max(np.abs(k)) + 1e-12
        sel = sizes == i
        if not np.any(sel):
            continue
        hit = np.zeros((n, 2), dtype=np.float64)
        p_idx = peaks[sel]
        amp = (props['peak_heights'][sel] ** 1.25) * env_norm[p_idx]
        hit[p_idx, 0] = amp * np.sqrt(0.5 * (1.0 - pans[sel]))
        hit[p_idx, 1] = amp * np.sqrt(0.5 * (1.0 + pans[sel]))
        out += signal.oaconvolve(hit, k[:, None], axes=0)[:n]
    return zp_butter(out, 'high', 850.0, 2, sr)


def swept_lowpass(x, fc_per_sample, sr=RATE):
    """Smooth time-varying low-pass filter using 10 log-spaced crossfaded filter taps."""
    grid = np.geomspace(550.0, 9500.0, 10)
    pos = np.interp(np.log(np.clip(fc_per_sample, 550.0, 9500.0)), np.log(grid), np.arange(10))
    acc = np.zeros_like(x, dtype=np.float64)
    for i, f in enumerate(grid):
        w = np.clip(1.0 - np.abs(pos - i), 0.0, 1.0)
        if np.max(w) > 1e-4:
            acc += zp_butter(x, 'low', f, 2, sr) * w[:, None]
    return acc


def pyro_thump(n_samples, at_s, peak_db=-13.0, sr=RATE):
    """Subtle hull-conducted mechanical pyro-bolt / stage-separation transient (<140 Hz)."""
    out = np.zeros((n_samples, 2), dtype=np.float64)
    idx = int(round(at_s * sr))
    dur = int(round(0.32 * sr))
    if idx < 0 or idx + dur >= n_samples:
        return out
    t = np.arange(dur, dtype=np.float64) / sr
    # Damped structural 38 Hz + 56 Hz + crisp 95 Hz mechanical impulse
    sig = (0.65 * np.sin(2 * np.pi * 38.0 * t) * np.exp(-t / 0.11) +
           0.40 * np.sin(2 * np.pi * 56.0 * t) * np.exp(-t / 0.075) +
           0.35 * np.sin(2 * np.pi * 96.0 * t) * np.exp(-t / 0.025))
    sig *= 1.0 - np.exp(-t / 0.0025)
    sig = zp_butter(sig, 'low', 145.0, 2, sr)
    sig *= float(gain(peak_db)) / (np.max(np.abs(sig)) + 1e-12)
    out[idx:idx + dur, 0] = sig
    out[idx:idx + dur, 1] = sig
    return out


def sculpt_cinema_bed(name, bed_in, film, sr=RATE):
    """Transform the stereo effects stem into theatrical cinema documentary sound design:
      1. Visceral Saturn V launch sub-bass (28-80 Hz), N-wave crackle, Max-Q buffet & air absorption
      2. Unmistakable space vacuum contrast (hull-conducted J-2 rumble, pyro-bolt thumps, quiet coasts)
      3. Immersive LM/CSM cabin presence (fan notch, subtle width, 1202 tension focus, clean engine-stop drop)
    """
    bed = bed_in.astype(np.float64, copy=True)
    n = len(bed)

    # Global clean subsonic HPF @ 22 Hz (6-pole zero-phase)
    bed = zp_butter(bed, 'high', 22.0, order=3, sr=sr)

    if name != 'apollo11':
        # Apply focused launch polish for liftoff or cabin polish for landing90
        if name == 'liftoff':
            mono = bed.mean(axis=1)
            sub = octave_down_sub(mono, sr)
            bed = zp_lowshelf(bed, 105.0, +4.2, sr=sr)
            bed = zp_bell(bed, 38.0, 1.05, +1.8, sr=sr)
            bed = zp_bell(bed, 170.0, 1.0, -2.0, sr=sr)
            bed += (0.34 * sub)[:, None]
            mid = bed.mean(axis=1)
            side = 0.5 * (bed[:, 0] - bed[:, 1])
            side = zp_butter(side, 'high', 80.0, 2, sr)
            bed = np.stack([mid + side, mid - side], axis=1)
        return bed

    # --- 1. VISCERAL SATURN V LAUNCH & ASCENT (0:11.5 – 0:58.54) ---
    s_l0, s_l1 = int(round(10.5 * sr)), int(round(60.0 * sr))
    l_seg = bed[s_l0:s_l1].copy()
    ln = len(l_seg)
    t_l = np.arange(ln, dtype=np.float64) / sr + 10.5

    # Active launch window (fade in during ignition 11.5->15.5s, fade out cleanly at MECO 57.5->58.6s)
    w_launch = smooth_ramp(ln, 1.0, 48.0, 3.8, 1.2, sr)  # relative to 10.5s -> 11.5s..58.5s
    # Core heavy liftoff sub/crackle focus (14s..45s)
    w_pad_tower = smooth_ramp(ln, 3.5, 35.5, 2.5, 4.5, sr)

    # 1a. Sculpted Saturn V low-end & mud carve
    l_eq = zp_lowshelf(l_seg, 106.0, +3.9, slope_s=0.72, sr=sr)
    l_eq = zp_bell(l_eq, 38.0, 1.05, +1.8, sr=sr)
    l_eq = zp_bell(l_eq, 68.0, 1.00, +0.9, sr=sr)
    l_eq = zp_bell(l_eq, 170.0, 1.00, -2.4, sr=sr)

    # 1b. Organic phase-locked octave-down sub-harmonic (27-58 Hz, mono-coherent!)
    sub_l = octave_down_sub(l_seg.mean(axis=1), sr)
    l_eq += (0.34 * sub_l * w_pad_tower)[:, None]

    # 1c. Physically grounded Saturn V N-wave supersonic crackle + air-absorption distance sweep
    crk_raw = saturn_nwave_crackle(l_seg.mean(axis=1), sr)
    # Distance-mapped air absorption LPF corner (Hz): Pad 8.5k -> Tower 5.2k -> T+20 4.0k -> Max-Q 2.2k -> High alt 750Hz
    fc_pts_t = [10.5, 16.0, 29.3, 37.0, 43.9, 46.9, 49.8, 52.7, 55.6, 58.5, 60.0]
    fc_pts_hz = [8500, 8500, 8200, 5200, 4000, 3100, 2200, 1500, 950, 680, 650]
    fc_curve = np.interp(t_l, fc_pts_t, fc_pts_hz)
    crk_swept = swept_lowpass(crk_raw, fc_curve, sr)
    # Scale crackle cleanly to authentic documentary level (-39..-41 dBFS in 3-6 kHz during liftoff!)
    ref_slice = slice(int(12.0 * sr), int(30.0 * sr))  # 22.5..40.5s liftoff core
    crk_36 = zp_butter(zp_butter(crk_swept[ref_slice].mean(axis=1), 'high', 3000.0, 2, sr), 'low', 6000.0, 2, sr)
    cur_crk_rms = rms(crk_36)
    target_crk_rms = float(gain(-40.5))
    crk_gain = min(target_crk_rms / max(cur_crk_rms, 1e-9), 0.35)
    # Also boost existing natural crackle transients (3.4-7.5 kHz) on pad/tower
    hi_band = zp_butter(zp_butter(l_seg, 'high', 3400.0, 2, sr), 'low', 7500.0, 2, sr)
    p_fast = smooth_hann(np.mean(hi_band * hi_band, axis=1), 3.0, sr)
    p_slow = smooth_hann(np.mean(hi_band * hi_band, axis=1), 65.0, sr)
    ratio_db = 10.0 * np.log10(np.maximum(p_fast, 1e-12) / np.maximum(p_slow, 1e-12))
    tr_boost = np.clip((ratio_db - 2.5) / 6.0, 0.0, 1.0) * w_pad_tower
    hi_accent = zp_bell(l_seg, 4700.0, 1.10, +2.6, sr) - l_seg
    l_eq += (crk_gain * crk_swept * w_launch[:, None]) + hi_accent * tr_boost[:, None]

    # 1d. Distance-level contour & Max-Q aerodynamic buffet (0:46.9 – 0:58.5)
    # Prevents the abrupt 20 dB drop through Max-Q while preserving natural ascent arc
    ascent_t = [10.5, 14.5, 22.0, 37.0, 43.9, 46.9, 49.8, 52.7, 55.6, 58.3, 58.65, 60.0]
    ascent_db = [0.0, +1.2, +1.6, +1.5, +1.2, +2.4, +4.6, +6.2, +5.0, +1.5, 0.0, 0.0]
    ascent_g = gain(np.interp(t_l, ascent_t, ascent_db))
    l_eq *= ascent_g[:, None]

    # Organic Max-Q aerodynamic low-end buffet (5–8 Hz modulation on 35–150 Hz band during 49.8..55.6 s)
    rng_mq = np.random.default_rng(19690717)
    mq_w = smooth_ramp(ln, 49.8 - 10.5, 55.8 - 10.5, 1.2, 1.2, sr)
    mq_mod = zp_butter(zp_butter(rng_mq.standard_normal(ln), 'high', 4.5, 2, sr), 'low', 8.5, 2, sr)
    mq_mod = mq_mod / (np.std(mq_mod) + 1e-12) * 0.28 * mq_w
    l_sub_mq = zp_butter(zp_butter(l_eq, 'high', 32.0, 2, sr), 'low', 155.0, 2, sr)
    l_eq += l_sub_mq * mq_mod[:, None]

    # 1e. Soft analog-style saturation safety on launch peaks only (>0.65) for visceral density
    l_eq = l_eq / (1.0 + np.power(np.abs(l_eq) / 0.85, 4.0)) ** 0.25

    # Blend sculpted launch seamlessly back into bed
    bed[s_l0:s_l1] = bed[s_l0:s_l1] * (1.0 - w_launch[:, None]) + l_eq * w_launch[:, None]

    # Stereo launch bass coherence (Side HPF @ 80 Hz -> lock sub correlation >0.97) + gentle >1kHz width
    mid_l = bed[s_l0:s_l1].mean(axis=1)
    side_l = 0.5 * (bed[s_l0:s_l1, 0] - bed[s_l0:s_l1, 1])
    side_l = zp_butter(side_l, 'high', 80.0, 2, sr)
    side_hi = zp_butter(side_l, 'high', 1000.0, 2, sr)
    side_l += side_hi * (float(gain(0.65)) - 1.0) * w_launch
    bed[s_l0:s_l1, 0] = mid_l + side_l
    bed[s_l0:s_l1, 1] = mid_l - side_l

    # --- 2. STAGING & SPACE VACUUM CONTRAST (0:58.54 – 3:52.00) ---
    # 2a. Lift sparse staging telemetry gently (58.54..76.1s) + hull-conducted pyro-bolt thumps!
    w_stage = smooth_ramp(n, 58.6, 76.0, 0.4, 0.6, sr)
    bed *= 10.0 ** (w_stage * 5.5 / 20.0)[:, None]
    # Exact stage separation frames: LE.S2 f58 (timeline f1569 = 65.333s), D.Aft f186 (timeline f2234 = 93.042s)
    bed += pyro_thump(n, 65.333, peak_db=-13.5, sr=sr)
    bed += pyro_thump(n, 93.042, peak_db=-14.5, sr=sr)

    # 2b. Vacuum hull-conducted S-IVB / TLI sculpture (76.1..119.4s):
    #     deep structure-borne vibration + subtle 46/87 Hz hull modes, tame TLI level (-2.8 dB)
    #     so Saturn V liftoff towers >= +3.5 LU over orbital burns!
    s_v0, s_v1 = int(round(75.0 * sr)), int(round(121.0 * sr))
    v_seg = bed[s_v0:s_v1].copy()
    v_hull = zp_butter(zp_butter(v_seg, 'high', 26.0, 2, sr), 'low', 250.0, 2, sr)
    v_hull = zp_bell(v_hull, 46.0, 4.5, +2.4, sr=sr)
    v_hull = zp_bell(v_hull, 87.0, 4.5, +2.0, sr=sr)
    v_mid = zp_butter(zp_butter(v_seg, 'high', 250.0, 2, sr), 'low', 950.0, 2, sr) * float(gain(-11.0))
    v_sculpt = v_hull + v_mid
    w_vac = smooth_ramp(len(v_seg), 1.1, 44.5, 0.8, 0.8, sr)
    bed[s_v0:s_v1] = v_seg * (1.0 - w_vac[:, None]) + v_sculpt * w_vac[:, None]

    # Tame TLI burn bed (-2.6 dB) and stark orbital coast periods (-2.2 dB) for genuine vacuum awe
    bed *= 10.0 ** (smooth_ramp(n, 103.5, 119.2, 1.2, 0.8, sr) * (-2.6) / 20.0)[:, None]
    bed *= 10.0 ** (smooth_ramp(n, 124.5, 137.5, 0.6, 0.6, sr) * (-2.2) / 20.0)[:, None]
    bed *= 10.0 ** (smooth_ramp(n, 201.5, 206.5, 0.4, 0.4, sr) * (-2.2) / 20.0)[:, None]

    # Docking latch mechanical conduction clarity (keep crisp below 950 Hz, avoid metallic hiss)
    s_dk0, s_dk1 = int(round(145.0 * sr)), int(round(154.0 * sr))
    bed[s_dk0:s_dk1] = zp_butter(bed[s_dk0:s_dk1], 'low', 1200.0, 2, sr)

    # --- 3. LM / CSM CABIN INTERIOR IMMERSION (3:52.00 – 6:50.83) ---
    s_c0, s_c1 = int(round(231.5 * sr)), int(round(411.0 * sr))
    c_seg = bed[s_c0:s_c1].copy()
    cn = len(c_seg)
    t_c = np.arange(cn, dtype=np.float64) / sr + 231.5
    w_cab = smooth_ramp(cn, 0.5, 179.0, 0.6, 0.4, sr)

    # 3a. Clean cabin HPF @ 32 Hz + surgical notch on measured 748.5 Hz fan whine (-4.5 dB, Q=10)
    c_eq = zp_butter(c_seg, 'high', 32.0, 2, sr)
    c_eq = zp_bell(c_eq, 748.5, 10.0, -4.5, sr=sr)

    # 3b. Subtle 1202/1201 alarm tension focus (NO fabricated siren! Dynamic space narrowing + low-end focus)
    alarm_w = (smooth_ramp(cn, 245.0 - 231.5, 261.5 - 231.5, 0.25, 1.8, sr) +
               smooth_ramp(cn, 265.0 - 231.5, 270.0 - 231.5, 0.20, 1.2, sr) +
               smooth_ramp(cn, 272.3 - 231.5, 277.8 - 231.5, 0.20, 1.8, sr))
    alarm_w = np.clip(alarm_w, 0.0, 1.0)
    c_lo = zp_butter(c_eq, 'low', 110.0, 2, sr)
    # Progressive DPS descent weight ramp across final 90s (320.8..377.72s), then razor-clean cutoff at 377.75s!
    dps_ramp_db = np.interp(t_c, [231.5, 320.8, 355.0, 376.5, 377.72, 377.80, 411.0],
                                 [0.0,   0.0,   +2.2,  +3.8,  +3.8,   0.0,    0.0])
    lo_total_db = dps_ramp_db + alarm_w * 2.2
    c_eq = c_eq + c_lo * (10.0 ** (lo_total_db / 20.0) - 1.0)[:, None]

    # 3c. Enveloping intimate LM cabin stereo presence (80 Hz mono bass lock, +1.3 dB Side 400-3500 Hz,
    #     tight -21 dB cabin early reflections on Side, subtly tightened during 1202 alarms!)
    mid_c = c_eq.mean(axis=1)
    side_c = 0.5 * (c_eq[:, 0] - c_eq[:, 1])
    side_c = zp_butter(side_c, 'high', 80.0, 2, sr)
    side_pres = zp_butter(zp_butter(side_c, 'high', 400.0, 2, sr), 'low', 3500.0, 2, sr)
    # Slight cabin focus narrowing (-3 dB) during alarms, warm open width otherwise
    side_gain = 10.0 ** ((1.3 - 3.0 * alarm_w) / 20.0)
    side_c = side_c + side_pres * (side_gain - 1.0)
    # Tiny tight metal-cabin early reflection sheen on Side (drops naturally after engine stop)
    cab_ref = zp_butter(zp_butter(mid_c, 'high', 350.0, 2, sr), 'low', 2800.0, 2, sr)
    er = np.zeros(cn, dtype=np.float64)
    for ms, amp in [(3.4, +0.36), (6.1, -0.30), (9.2, +0.24), (12.4, -0.18)]:
        d = int(round(ms * sr / 1000.0))
        if d < cn:
            er[d:] += cab_ref[:-d] * amp
    side_c += er * float(gain(-21.5)) * (1.0 - 0.5 * alarm_w)
    c_out = np.stack([mid_c + side_c, mid_c - side_c], axis=1)

    bed[s_c0:s_c1] = c_seg * (1.0 - w_cab[:, None]) + c_out * w_cab[:, None]

    # Keep end title T.S1 strictly zero
    title_start = (film.first('T.S1') - 1) * F
    bed[title_start:] = 0.0
    return bed


# ---------------------------------------------------------------------------
# Part B3: Frequency-Aware Multiband Sidechain Ducking
# ---------------------------------------------------------------------------

def split_unity_bands(x, cutoffs=(115.0, 260.0, 1100.0, 3500.0), sr=RATE):
    """Exact unity-sum zero-phase complementary band split (sum(bands) == x)."""
    rem = x.astype(np.float64, copy=True)
    bands = []
    for fc in cutoffs:
        lo = zp_butter(rem, 'low', fc, order=2, sr=sr)
        bands.append(lo)
        rem = rem - lo
    bands.append(rem)
    return bands


def multiband_duck(name, bed, voice_mono, edl, cues, sr=RATE):
    """Frequency-aware sidechain ducking of the effects bed:
      - Band 0 (<115 Hz)      : 0.0 dB ducking (Saturn V sub-bass stays seismic!)
      - Band 1 (115–260 Hz)   : gentle 1.0–2.5 dB
      - Band 2 (260–1100 Hz)  : dynamic speech-pocket carve (up to 9.5 dB launch / 7.5 dB cabin)
      - Band 3 (1100–3500 Hz) : dynamic consonant/presence carve (up to 10.5 dB launch / 8.0 dB cabin)
      - Band 4 (>3500 Hz)     : gentle 0.5–3.0 dB (preserves launch crackle air)
    Side channel ducks at 55% of Mid depth so the stereo field stays alive around centered voices.
    """
    n = len(bed)
    bed_bands = split_unity_bands(bed, sr=sr)
    voice_bands = split_unity_bands(voice_mono, sr=sr)

    # Compute continuous speech-band detector envelope (320-2100 Hz, Quindar-excluded!)
    qm = quindar_mask(voice_mono, sr=sr)
    v_det = zp_butter(zp_butter(voice_mono, 'high', 320.0, 2, sr), 'low', 2100.0, 2, sr)
    hop = 240  # 5 ms
    win = 1200  # 25 ms
    vp = np.concatenate([[0.0], np.cumsum(v_det * v_det)])
    idx = np.arange(0, n, hop)
    s0 = np.maximum(0, idx - win // 2)
    s1 = np.minimum(n, idx + win // 2)
    v_rms_db = 10.0 * np.log10(np.maximum((vp[s1] - vp[s0]) / np.maximum(s1 - s0, 1), 1e-12))
    # Map -39..-25 dBFS -> 0..1 activity, suppress Quindar-only bursts
    q_sub = qm[idx]
    act = np.clip((v_rms_db - (-39.0)) / 14.0, 0.0, 1.0) * (1.0 - 0.85 * np.clip((q_sub - 0.55) / 0.25, 0.0, 1.0))
    # 30 ms look-ahead (6 hops) + 180 ms hold (36 hops) + smooth attack/release
    act = np.roll(act, -6)
    act[-6:] = 0.0
    act = maximum_filter1d(act, size=36)
    act = gaussian_filter1d(act, sigma=10.0)
    act_full = np.interp(np.arange(n), idx, act)

    # Base gentle take presence envelope (for smooth transition in/out of radio takes)
    take_env = np.zeros(n, dtype=np.float64)
    for t in edl:
        lo = max(0, t.start - int(0.28 * sr))
        hi = min(n, t.end + int(0.42 * sr))
        amt = np.ones(hi - lo, dtype=np.float64)
        l_n, r_n = t.start - lo, hi - t.end
        if l_n > 0:
            amt[:l_n] *= np.sin(np.linspace(0.0, np.pi * 0.5, l_n)) ** 2
        if r_n > 0:
            amt[-r_n:] *= np.cos(np.linspace(0.0, np.pi * 0.5, r_n)) ** 2
        take_env[lo:hi] = np.maximum(take_env[lo:hi], amt)

    # Release all ducking cleanly at LM engine stop (377.75 -> 378.50s) so quiet Tranquility Base breathes!
    post_stop_release = np.ones(n, dtype=np.float64)
    if name == 'apollo11':
        i0, i1 = int(round(377.75 * sr)), int(round(378.55 * sr))
        post_stop_release[i0:i1] = np.cos(np.linspace(0.0, np.pi * 0.5, i1 - i0)) ** 2
        post_stop_release[i1:] = 0.0

    # Target voice-to-bed clearance (dB) and max band depth per sonic zone
    want_snr = (-99.0, 6.0, 16.5, 18.0, 9.0)
    max_depth = {
        'launch': (0.0, 3.0, 14.5, 15.5, 3.5),
        'vacuum': (0.0, 1.5, 8.0,  9.0,  1.0),
        'cabin':  (0.0, 2.5, 10.5, 11.5, 2.5),
    }

    def zone_of(sample_pos):
        if name == 'liftoff':
            return 'launch'
        if name == 'landing90':
            return 'cabin'
        sec = sample_pos / sr
        if sec < 58.6:
            return 'launch'
        if sec < 232.0:
            return 'vacuum'
        return 'cabin'

    out = np.zeros_like(bed, dtype=np.float64)
    for bi, (b_bed, b_voice) in enumerate(zip(bed_bands, voice_bands)):
        if bi == 0:
            # Band 0 (<115 Hz): ZERO ducking — preserve 100% of Saturn V seismic sub-bass!
            out += b_bed
            continue

        mid = b_bed.mean(axis=1)
        side = 0.5 * (b_bed[:, 0] - b_bed[:, 1])

        # Compute exact phrase-calibrated required ducking curve
        g_phrase = np.zeros(n, dtype=np.float64)
        for c in cues:
            if c['source'] == 'DSE transcript':
                continue
            s_a, s_b = c['start'], c['end']
            if s_b <= s_a or s_b > n:
                continue
            zn = zone_of(s_a)
            cap = max_depth[zn][bi]
            if cap <= 0.0:
                continue
            v_lev = 10.0 * np.log10(float(np.mean(b_voice[s_a:s_b] ** 2)) + 1e-12)
            b_lev = 10.0 * np.log10(float(np.mean(mid[s_a:s_b] ** 2)) + 1e-12)
            need = float(np.clip(want_snr[bi] - (v_lev - b_lev), 0.0, cap))
            # Add small safety floor during active speech in launch/cabin
            if bi in (2, 3) and zn in ('launch', 'cabin'):
                need = max(need, min(cap, 3.5 if zn == 'launch' else 2.5))
            p0 = max(0, s_a - int(0.095 * sr))
            p1 = min(n, s_b + int(0.260 * sr))
            g_phrase[p0:p1] = np.maximum(g_phrase[p0:p1], need)

        # Combine with gentle speech-activity detector so un-captioned brief syllables/breaths never clash
        base_floor = np.zeros(n, dtype=np.float64)
        for t in edl:
            zn = zone_of(t.start)
            fl = 0.55 * max_depth[zn][bi] if bi in (2, 3) else 0.35 * max_depth[zn][bi]
            base_floor[t.start:t.end] = np.maximum(base_floor[t.start:t.end], fl)

        g_total = np.maximum(g_phrase, base_floor * act_full)
        # Keep smooth base duck across entire take in speech bands so gaps & transitions never jump
        if bi in (2, 3):
            take_base = np.zeros(n, dtype=np.float64)
            for t in edl:
                zn = zone_of(t.start)
                d_b = 6.5 if zn == 'launch' else (4.5 if zn == 'cabin' else 3.0)
                lo_t = max(0, t.start - int(0.28 * sr))
                hi_t = min(n, t.end + int(0.42 * sr))
                seg_w = np.ones(hi_t - lo_t, dtype=np.float64) * d_b
                l_n, r_n = t.start - lo_t, hi_t - t.end
                if l_n > 0:
                    seg_w[:l_n] *= np.sin(np.linspace(0.0, np.pi * 0.5, l_n)) ** 2
                if r_n > 0:
                    seg_w[-r_n:] *= np.cos(np.linspace(0.0, np.pi * 0.5, r_n)) ** 2
                take_base[lo_t:hi_t] = np.maximum(take_base[lo_t:hi_t], seg_w)
            g_total = np.maximum(g_total, take_base)
        g_total *= post_stop_release
        g_total = smooth_hann(g_total, 75.0, sr)

        mid_d = mid * (10.0 ** (-g_total / 20.0))
        side_d = side * (10.0 ** (-g_total * 0.55 / 20.0))
        out += np.stack([mid_d + side_d, mid_d - side_d], axis=1)

    return out


# ---------------------------------------------------------------------------
# Part B4: Cinema Mastering & 4x True-Peak Look-Ahead Safety Limiting
# ---------------------------------------------------------------------------

def true_peak_limiter_gain(x, ceil_db=TRUE_PEAK_CEIL_DB, sr=RATE):
    """Two-stage linked 4x oversampled look-ahead true-peak limiter.
    Returns sample-accurate scalar gain envelope G (<= 1.0) to apply identically
    to mix, bed, and archive so stems remain phase- and level-coherent.
    """
    n = len(x)
    G = np.ones(n, dtype=np.float64)
    # Process in 20-second overlapping chunks to keep RAM tiny (<400 MB) while exact
    chunk = 20 * sr
    pad = int(0.25 * sr)
    for ms, top_db in ((55.0, ceil_db + 0.9), (4.5, ceil_db)):
        ceil_lin = 10.0 ** (top_db / 20.0)
        tp = np.zeros(n, dtype=np.float64)
        for start in range(0, n, chunk):
            end = min(n, start + chunk)
            lo = max(0, start - pad)
            hi = min(n, end + pad)
            seg = x[lo:hi] * G[lo:hi, None]
            up = signal.resample_poly(seg, 4, 1, axis=0)
            pk = np.max(np.abs(up).reshape(hi - lo, 4, 2), axis=(1, 2))
            tp[start:end] = pk[start - lo:end - lo]
        g_raw = np.minimum(1.0, ceil_lin / np.maximum(tp, 1e-12))
        win = 2 * int(round(ms * sr / 1000.0)) + 1
        g_min = minimum_filter1d(g_raw, size=win)
        G *= smooth_hann(g_min, ms, sr)
    return G


def write_flac(dest, x, active_end=None, dither=True):
    """Write 24-bit lossless FLAC with subtle TPDF dither on active picture only."""
    arr = x.astype(np.float64, copy=True)
    if active_end is not None and active_end < len(arr):
        arr[active_end:] = 0.0
    if dither:
        rng = np.random.default_rng(20260720)
        lsb = 1.0 / (2 ** 23)
        end = active_end if active_end is not None else len(arr)
        d = (rng.uniform(-1.0, 1.0, arr[:end].shape) + rng.uniform(-1.0, 1.0, arr[:end].shape)) * 0.5 * lsb
        arr[:end] += d
    assert np.isfinite(arr).all()
    peak = float(db(np.max(np.abs(arr))))
    assert peak < -0.01, (dest, peak)
    sf.write(dest, arr, RATE, subtype='PCM_24', format='FLAC')
    info = sf.info(dest)
    assert info.frames == len(arr) and info.samplerate == 48000
    return dict(file=dest.name, sha256=checksum(dest), samples=len(arr),
                channels=info.channels, peak_dbfs=round(peak, 4), rms_dbfs=round(float(db(rms(arr))), 4))


def load_cues_for_cut(name, film):
    """Load exact speech cue timing from subs.spot() without circular dependency issues."""
    import subs
    return [dict(start=c.start, end=c.end, en=c.en, source=c.source) for c in subs.spot(name, film)]


def master_cut(name, film, bed_raw, clips, edl):
    """Full documentary sound design + restoration + multiband ducking + cinema master."""
    n_samples = film.n * F
    cues = load_cues_for_cut(name, film)

    # 1. Voice restoration & subtle Ground vs Spacecraft acoustic perspective
    voice_mono, voice_side, reported = build_voice_stem(name, n_samples, clips, edl, cues)
    voice_stereo = np.stack([voice_mono + voice_side, voice_mono - voice_side], axis=1)

    # 2. Theatrical cinema bed sculpting (Saturn V sub/crackle, vacuum contrast, LM cabin)
    bed_sculpted = sculpt_cinema_bed(name, bed_raw, film, sr=RATE)

    # 3. Frequency-aware multiband sidechain ducking
    bed_ducked = multiband_duck(name, bed_sculpted, voice_mono, edl, cues, sr=RATE)

    # 4. Sum & global bass coherence (22 Hz HPF + mono-below-85 Hz Side HPF)
    mix = bed_ducked + voice_stereo
    mid = mix.mean(axis=1)
    side = 0.5 * (mix[:, 0] - mix[:, 1])
    side = zp_butter(side, 'high', 85.0, 2, RATE)
    mix = np.stack([mid + side, mid - side], axis=1)
    mix = zp_butter(mix, 'high', 22.0, order=3, sr=RATE)

    # 5. Static master gain calibration to exact TARGET_LUFS (-19.0 LUFS for apollo11)
    cur_lufs = integrated_lufs(mix, RATE)
    target = TARGET_LUFS if name == 'apollo11' else (-18.5 if name == 'liftoff' else -19.5)
    trim_db = float(np.clip(target - cur_lufs, -4.0, +6.0))
    trim_lin = float(gain(trim_db))

    mix *= trim_lin
    bed_sculpted *= trim_lin
    voice_out = voice_mono * trim_lin

    # 6. Linked 4x true-peak look-ahead safety limiter (<= -1.75 dBTP, minimal GR)
    lim_g = true_peak_limiter_gain(mix, ceil_db=TRUE_PEAK_CEIL_DB, sr=RATE)
    max_gr_db = float(db(np.min(lim_g)))
    mix *= lim_g[:, None]
    voice_out *= lim_g
    # Keep unducked sculpted bed safely below 0 dBFS too
    bed_peak = float(np.max(np.abs(bed_sculpted)))
    if bed_peak > 0.90:
        bed_sculpted *= 0.90 / bed_peak

    # Preserve exact silent end title T.S1 (520,000 trailing zero samples on apollo11)
    active_end = None
    if name == 'apollo11':
        active_end = (film.first('T.S1') - 1) * F
        mix[active_end:] = 0.0
        bed_sculpted[active_end:] = 0.0
        voice_out[active_end:] = 0.0

    final_lufs = integrated_lufs(mix, RATE)
    meta = dict(
        pre_trim_lufs=round(cur_lufs, 3),
        master_trim_db=round(trim_db, 3),
        max_limiter_gr_db=round(max_gr_db, 3),
        post_master_lufs=round(final_lufs, 3),
        true_peak_ceil_db=TRUE_PEAK_CEIL_DB,
    )
    return mix, bed_sculpted, voice_out, reported, meta, active_end


def main():
    p = argparse.ArgumentParser()
    p.add_argument('archive', nargs='?', type=Path, default=None,
                   help='Optional NASA MP3 folder from radio.SOURCES (falls back to verified .f32 cache)')
    p.add_argument('--stem', type=Path, default=ROOT / 'out/audio/ambience.wav')
    p.add_argument('--stems', type=Path, default=ROOT / 'out/audio/stems')
    p.add_argument('--out', type=Path, default=OUT / 'audio')
    p.add_argument('--cache', type=Path, default=OUT / 'cache/radio')
    p.add_argument('--only', type=str, default=None, help='Optional single cut name (e.g., apollo11)')
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    x = design(load_plate(args.stem, args.stems))
    cuts_by_name = cuts()
    (OUT / 'edit').mkdir(parents=True, exist_ok=True)
    scripts = {k: print_edl(k, v, OUT / 'edit') for k, v in cuts_by_name.items()}
    files = decode(args.archive, args.cache, {k: max(t.b for edl in scripts.values() for t in edl
                                                     if k == t.source) for k in SOURCES})

    run_cuts = {args.only: cuts_by_name[args.only]} if args.only else cuts_by_name
    for name, film in run_cuts.items():
        bed = edit_bed(name, film, x)
        m, e_out, v_out, reported, meta, active_end = master_cut(name, film, bed, files, scripts[name])
        tracks = []
        for key, arr in [('mix', m), ('effects', e_out), ('archive', v_out)]:
            record = write_flac(args.out / f'{name}.{key}.flac', arr, active_end=active_end)
            print(name, key, record, flush=True)
            tracks.append(record)
        print(name, 'MASTER:', meta, flush=True)
        (args.out / (name + '.json')).write_text(
            json.dumps(dict(tracks=tracks, master=meta, edl=reported), indent=2, ensure_ascii=False) + '\n'
        )

    if not args.only:
        # Verify landing90 voice is the exact same restored archival take (within master trim ratio)
        a = sf.read(args.out / 'apollo11.archive.flac', dtype='float32')[0]
        b = sf.read(args.out / 'landing90.archive.flac', dtype='float32')[0]
        i = (cuts_by_name['apollo11'].first('I.S6') - 1) * F
        corr = float(np.dot(a[i:i + len(b)], b) / (np.linalg.norm(a[i:i + len(b)]) * np.linalg.norm(b) + 1e-12))
        assert corr > 0.99999, corr
        print('ARCHIVAL TAKE COHERENT', len(b), 'samples, corr=', round(corr, 7))


if __name__ == '__main__':
    main()
