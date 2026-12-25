#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""masterpeak.py: the sound of a master, measured after it was encoded.

A lossy encode changes the peaks of a sound: a mix that peaks at -0.2 dBFS can come back from the AAC encoder at
+0.4 dBFS, and a check that decodes to 16 bit integers reads 0.0 there, because that decode clips. This module
decodes the sound of a file as floating point, where nothing is clipped, and measures it:

    true_peak(samples, rate)    the largest magnitude the sound reaches, between its samples too, in dBTP
    loudness(samples, rate)     integrated loudness in LUFS (BS.1770-4); None where nothing passes the gates
    measure(file)               sample peak, true peak, loudness and the samples at full scale, overall and per channel
    resound(master, sound, dest, audio_rate)
                                the master again with another sound: the picture stream is copied, not encoded
    picture_hash(file)          what the picture stream of a file is, packet by packet (the same before and after resound)

    python3 filmwork/masterpeak.py FILE [FILE ...]       one JSON line per file (run it in a job: it decodes the whole sound)

The true-peak filter. Between two samples three more points are made (four to a sample, as BS.1770-4 annex 2 asks at
48 kHz), each by a windowed sinc of 49 taps: h_p[k] = sinc(k + p/4) * w(k + p/4) for k = -24..24 and p = 1, 2, 3, with
the Kaiser window w(t) = I0(8 * sqrt(1 - (t/25)^2)) / I0(8), each set of taps divided by its sum (so that a steady
level stays what it is). The sound counts as silent before its first and after its last sample, and the points there
are looked at too. The result is never under the peak of the samples themselves. It is an estimate: right to a few
hundredths of a dB up to about 0.4 of the rate (19 kHz at 48 kHz), and it can still miss a little of a peak that
lies between two of its own points (at most 0.7 dB at half the rate, 0.17 dB at a quarter of it). The check of
finished films has a copy of these taps (kit/qc/qc_sound.py: the kit also runs where the harness is not), and so
has the kit's measuring program for a scene's own sound where an install has one (kit/soundcheck.py);
tests/more/deliver_peak.py holds this module together with each of them that is in the tree.

Loudness. The K weighting of BS.1770-4 (a shelf of +4 dB above 1.7 kHz, then a high-pass at 38 Hz; the two filters
are made from the standard's own prototype, so they are its printed coefficients at 48 kHz and the same curve at any
other rate), blocks of 400 ms every 100 ms, the gate at -70 LUFS and the gate 10 LU under what passed the first.
Every channel counts once: right for one and two channels, not for a surround layout. Filtering uses blocks of roughly a million samples.
The decoded samples, power and cumulative sum still grow with duration. That is why this module does not
call the kit's meter (kit/soundcheck.py, which weights the whole sound in one transform) for a master: the two read
the same number, and on ten minutes of stereo a process reached 5.4 GB with the kit's meter and stayed under 1.2 GB
with this one.

numpy only. Decoding and encoding by the static ffmpeg the harness names (lib.FF) with one thread. No run folder is
read here and nothing is decided: deliver.py decides what a measure means for a film."""
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

OVER, HALF, BETA = 4, 24, 8.0                        # points to a sample, taps on each side of the middle one, the window
CLIP_LEVEL, CLIP_RUN = 0.999, 3                      # a sample at full scale; this many in a row are a clipped run (as kit/qc)
BLOCK = 1 << 20                                      # samples worked on at a time: an hour of sound is not held three times


def ffmpeg(ff=None):
    if ff:
        return str(ff)
    import lib
    return lib.FF


def db(v):
    """A magnitude (1.0 is full scale) in dB; minus infinity for nothing at all."""
    return float(20.0 * np.log10(v)) if v > 0 else float('-inf')


def taps(over=OVER, half=HALF, beta=BETA):
    """The taps that make the points between the samples: one set for each of the over - 1 places."""
    k = np.arange(-half, half + 1)
    out = []
    for p in range(1, over):
        t = k + p / over
        h = np.sinc(t) * np.i0(beta * np.sqrt(np.maximum(0.0, 1 - (t / (half + 1)) ** 2))) / np.i0(beta)
        out.append(h / h.sum())
    return out


def columns(samples):
    x = np.asarray(samples)
    return x[:, None] if x.ndim == 1 else x


def peak_at(samples, over=OVER, half=HALF):
    """(the largest magnitude of the sound, the points between its samples included; the sample it lies at or after)."""
    x = columns(samples)
    best, at = 0.0, 0
    if not x.size:
        return best, at
    hs = taps(over, half)
    n = x.shape[0]
    for c in range(x.shape[1]):
        for a in range(0, n, BLOCK):                 # with 2 * half samples of the neighbours, so that no point at a join
            lo, hi = max(0, a - 2 * half), min(n, a + BLOCK + 2 * half)      # is made from a sound that seems to stop there
            seg = np.ascontiguousarray(x[lo:hi, c], dtype=np.float64)
            m = np.abs(seg)
            i = int(m.argmax())
            if m[i] > best:
                best, at = float(m[i]), lo + i
            j0, cut = (2 * half if lo > 0 else 0), (2 * half if hi < n else 0)
            for h in hs:
                y = np.abs(np.convolve(seg, h))      # the whole of it: also the points before the first and after the last sample
                y = y[j0:len(y) - cut]
                i = int(y.argmax())
                if y[i] > best:
                    best, at = float(y[i]), lo + j0 + i - half
    return best, int(max(0, min(n - 1, at)))


def true_peak(samples, rate=48000):
    """The true peak of a sound in dBTP. samples: (n,) or (n, channels), 1.0 is full scale (more than 1.0 is kept as
    it is). The rate changes nothing in the arithmetic: four points to a sample at any rate. Silence: -inf."""
    return db(peak_at(samples)[0])


# ---------------------------------------------------------------- loudness
def k_curve(m, rate):
    """What the K weighting does to each bin of a transform of length m."""
    z = np.exp(-2j * np.pi * np.arange(m // 2 + 1) / m)                # one sample of delay, at each bin
    k = np.tan(np.pi * 1681.974450955533 / rate)                       # the shelf: +4 dB for the highs
    vh = 10 ** (3.999843853973347 / 20)
    vb, q = vh ** 0.4996667741545416, 0.7071752369554196
    a0 = 1 + k / q + k * k
    h = ((vh + vb * k / q + k * k) / a0 + 2 * (k * k - vh) / a0 * z + (vh - vb * k / q + k * k) / a0 * z * z) / \
        (1.0 + 2 * (k * k - 1) / a0 * z + (1 - k / q + k * k) / a0 * z * z)
    k, q = np.tan(np.pi * 38.13547087602444 / rate), 0.5003270373238773     # the high-pass
    a0 = 1 + k / q + k * k
    return h * (1.0 - 2.0 * z + z * z) / (1.0 + 2 * (k * k - 1) / a0 * z + (1 - k / q + k * k) / a0 * z * z)


def weighted_power(samples, rate):
    """The power of the K-weighted sound at each sample, the channels added. Worked on in blocks: each block is
    filtered together with the second of sound before it (the filters have long since rung out by then) and with a
    second of padding behind it, so the blocks join without a seam and the first one starts from rest."""
    x = columns(samples)
    n, lead = x.shape[0], int(rate)
    p = np.zeros(n)
    for a in range(0, n, BLOCK):
        lo, hi = max(0, a - lead), min(n, a + BLOCK)
        m = 1 << (hi - lo + lead - 1).bit_length()
        y = np.fft.irfft(np.fft.rfft(x[lo:hi].astype(np.float64), m, axis=0) * k_curve(m, rate)[:, None], m, axis=0)[a - lo:hi - lo]
        p[a:hi] = (y * y).sum(axis=1)
    return p


def lufs(z):
    return -0.691 + 10 * np.log10(np.maximum(z, 1e-15))


def loudness(samples, rate=48000):
    """Integrated loudness in LUFS (BS.1770-4, every channel counted once). None when the sound is shorter than one
    block of 400 ms or nothing passes the gates."""
    x = columns(samples)
    size, hop = int(round(.4 * rate)), int(round(.1 * rate))
    if x.shape[0] < size:
        return None
    c = np.concatenate([[0.0], np.cumsum(weighted_power(x, rate))])
    at = np.arange(0, x.shape[0] - size + 1, hop)
    z = (c[at + size] - c[at]) / size
    z = z[lufs(z) > -70.0]
    if not len(z):
        return None
    z = z[lufs(z) > lufs(z.mean()) - 10.0]
    return float(lufs(z.mean())) if len(z) else None


# ---------------------------------------------------------------- one sound, measured
def full_scale(col, level=CLIP_LEVEL, least=CLIP_RUN):
    """The samples of one channel at full scale: how many, in how many runs of `least` or more, the longest run."""
    idx = np.nonzero(np.abs(col) >= level)[0]
    if not len(idx):
        return dict(samples=0, runs=0, longest=0)
    brk = np.nonzero(np.diff(idx) > 1)[0]
    lengths = np.diff(np.concatenate([[-1], brk, [len(idx) - 1]]))
    return dict(samples=int(len(idx)), runs=int((lengths >= least).sum()), longest=int(lengths.max()))


def rounded(v, n=2):
    return None if v is None or not np.isfinite(v) else round(float(v), n)


def numbers(samples, rate):
    """What measure() says of a file, from samples: (n, channels) with 1.0 as full scale."""
    x = columns(samples)
    by, raw = [], 0.0
    for c in range(x.shape[1]):
        col = x[:, c]
        if not np.isfinite(col).all():
            raise ValueError('non-finite audio samples')
        tp, at = peak_at(col)
        raw = max(raw, tp)
        by.append(dict(sample_peak_db=rounded(db(float(np.abs(col).max()) if len(col) else 0.0)), true_peak_db=rounded(db(tp)),
                       true_peak_at_s=round(at / float(rate), 3), full_scale=full_scale(col)))
    peaks = [b['true_peak_db'] for b in by if b['true_peak_db'] is not None]
    loud = loudness(x, rate) if x.size else None
    return dict(rate=int(rate), channels=int(x.shape[1]), pairs=int(x.shape[0]), seconds=round(x.shape[0] / float(rate), 4),
                sample_peak_db=max([b['sample_peak_db'] for b in by if b['sample_peak_db'] is not None], default=None),
                true_peak_db=max(peaks, default=None), true_peak_db_raw=db(raw) if raw else None, lufs=rounded(loud),
                full_scale=dict(samples=sum(b['full_scale']['samples'] for b in by), runs=sum(b['full_scale']['runs'] for b in by),
                                longest=max([b['full_scale']['longest'] for b in by], default=0), level=CLIP_LEVEL, run=CLIP_RUN),
                by_channel=by)


def wav_floats(raw):
    """(samples (n, channels) float32, rate) of a WAV stream of 32 bit floats as ffmpeg writes it to a pipe (the
    sizes in its header may be unknown: the data runs to the end of the stream)."""
    if raw[:4] != b'RIFF' or raw[8:12] != b'WAVE':
        raise ValueError('not a WAV stream')
    pos, fmt = 12, None
    while pos + 8 <= len(raw):
        tag, size = raw[pos:pos + 4], struct.unpack('<I', raw[pos + 4:pos + 8])[0]
        body = pos + 8
        if tag == b'fmt ':
            kind, ch, rate, _, _, bits = struct.unpack('<HHIIHH', raw[body:body + 16])
            if kind == 0xFFFE:                           # the long form: the kind is the first two bytes of its sub-format
                kind = struct.unpack('<H', raw[body + 24:body + 26])[0]
            fmt = (kind, ch, rate, bits)
        elif tag == b'data':
            if fmt is None or fmt[0] != 3 or fmt[3] != 32 or not fmt[1]:
                raise ValueError('not 32 bit float sound: %s' % (fmt,))
            end = len(raw) if size in (0, 0xFFFFFFFF) or body + size > len(raw) else body + size
            n = (end - body) // (4 * fmt[1])
            return np.frombuffer(raw, '<f4', count=n * fmt[1], offset=body).reshape(n, fmt[1]), fmt[2]
        pos = body + size + (size & 1)
    raise ValueError('the WAV stream holds no sound')


def decode(path, ff=None, timeout=None):
    """The first sound stream of a file as floats at its own rate and with its own channels: (samples, rate).
    Nothing is clipped: a decoder that gives more than full scale is heard here as it is."""
    p = subprocess.run([ffmpeg(ff), '-nostdin', '-v', 'error', '-xerror', '-threads', '1', '-i', str(path), '-vn', '-map', '0:a:0',
                        '-c:a', 'pcm_f32le', '-f', 'wav', '-'], capture_output=True, timeout=timeout or 1800)
    if p.returncode or len(p.stdout) < 44:
        raise RuntimeError('the sound of %s could not be decoded: %s' % (Path(path).name, p.stderr.decode(errors='replace')[-300:].strip() or 'no sound stream'))
    x, rate = wav_floats(p.stdout)
    if not x.size or not rate:
        raise RuntimeError('empty sound stream in ' + Path(path).name)
    return x, rate


def measure(path, ff=None, timeout=None):
    """The sound of an encoded film (or of any file ffmpeg reads), decoded and measured: dict(file, rate, channels,
    pairs, seconds, sample_peak_db, true_peak_db, lufs, full_scale, by_channel). Peaks are None for silence.
    Raises RuntimeError when the file has no sound that can be decoded."""
    x, rate = decode(path, ff, timeout)
    return dict(numbers(x, rate), file=Path(path).name)


# ---------------------------------------------------------------- the sound of a master again
def resound(master, sound, dest, audio_rate, ff=None, timeout=None):
    """DEST: the picture stream of MASTER, copied packet by packet, with SOUND encoded the way the master's own
    sound was (AAC at `audio_rate`). Returns dict(rc, error); the caller proves the copy with picture_hash."""
    cmd = [ffmpeg(ff), '-y', '-nostdin', '-loglevel', 'error', '-threads', '1', '-i', str(master), '-i', str(sound), '-map', '0:v:0', '-map', '1:a:0',
           '-c:v', 'copy', '-c:a', 'aac', '-b:a', str(audio_rate), '-movflags', '+faststart', str(dest)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout or 1800)
        return dict(rc=p.returncode, error=p.stderr[-500:] if p.returncode else None)
    except subprocess.TimeoutExpired:
        return dict(rc=-1, error='ffmpeg did not end in time')


def picture_hash(path, ff=None, timeout=None):
    """(SHA-256 over the packets of the picture stream: each with its times, its size and the hash of its bytes; how
    many packets). Two files with the same value hold the same encoded pictures at the same times."""
    p = subprocess.run([ffmpeg(ff), '-nostdin', '-v', 'error', '-i', str(path), '-map', '0:v:0', '-c', 'copy', '-f', 'framehash', '-hash', 'sha256', '-'],
                       capture_output=True, text=True, timeout=timeout or 1800)
    rows = [line for line in p.stdout.splitlines() if line.strip() and not line.startswith('#')]
    # Timestamps are in stream ticks. Changing the time base can halve the duration with identical packet rows.
    headers = [line for line in p.stdout.splitlines()
               if line.startswith(('#tb ', '#sar ', '#extradata ', '#codec_id ', '#dimensions '))]
    if p.returncode or not rows:
        raise RuntimeError('the picture stream of %s could not be read: %s' % (Path(path).name, p.stderr[-300:].strip()))
    return hashlib.sha256('\n'.join(headers + rows).encode()).hexdigest(), len(rows)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # for ffmpeg(): the install root, c2vtree.py and the folders it answers for
    import c2vtree  # noqa: E402,F401
    for name in sys.argv[1:]:
        try:
            print(json.dumps(measure(name)), flush=True)
        except Exception as e:
            print(json.dumps(dict(file=name, error=str(e))), flush=True)
