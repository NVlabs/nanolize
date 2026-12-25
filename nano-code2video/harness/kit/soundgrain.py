# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Very many small impacts as sound, without a loop over them. numpy and the standard library only.

A simulation that knows every stone on a floor, every hailstone on a roof, every spark of a cut, every drop on a
pane, cannot write them as events: there are 10^5 to 10^6 of them. It writes a table into the scene's data folder:

    data/<name>.npy          a float array (rows, columns), one row an impact, in order of time
    data/<name>.about.json   {"file": "<name>.npy", "columns": ["t", "u", "v", "size", "speed", "again"], "what": "...",
                              "units": ["s", "1", "1", "mm", "m/s", "1"], "clock": {"column": "t"}, ...}

or, where one row is many arrays of one number each (an archive: one array per column, each as long as `t`):

    data/<name>.npz          arrays t, u, v, ... of one length, and whatever else the simulation keeps (other rows)
    data/<name>.about.json   {"file": "<name>.npz", "columns": {"t": ["t"], "u": ["u"], ..., "gusts": ["t", "until", ...]}, ...}

This is the data folder's rule for extra files (`channels.extra` / `channels.about` write the small JSON; the name
is `<owner>_<what>`). A folder that is not held to that rule may also say it as `<name>.json` with a list
`columns` beside `<name>.npy`. `t`, seconds on the scene's clock, is the one column every table has; the others
are the simulation's own.

    import soundgrain
    col, meta = soundgrain.table('in/data', 'floor')         # col['t'], col['size'], ...: one float array per column
    gusts, _ = soundgrain.table('in/data', 'floor', 'gusts') # another array of an archive, by its own columns
    amp = 0.004 * col['size'] ** 1.5 * col['speed']          # an impact's energy goes with its mass and its speed squared
    amp = amp * numpy.where(col['again'] > 0, 0.4, 1.0)      # ... and with whatever else the table knows (a second bounce)
    x = soundgrain.impacts(n, col['t'], amp, pitch=4000 / col['size'], side=2 * col['u'] - 1, seed=7)     # (n, 2)

How it is done (`scatter`): every impact is one short grain out of a bank of shapes; `impacts` makes a bank of
pitches x variants, an impact takes the pitch class nearest to its own and a variant by its own time (so one impact
more or less changes no other). All impacts of one shape in one block of time are laid as weighted pulses on the
sample grid (the fraction of a sample is kept by sharing the weight between two samples; left and right by the
impact's side, constant power) and convolved with the shape in one transform; the blocks are added up. The work
goes with the number of shapes and blocks, not with the number of impacts. Every shape has energy 1, so the energy
of the sound in a stretch of time is the sum of gain squared of the impacts in it, as long as they are many (a
little less for the highest pitches: a pulse shared between two samples is duller than one that sits on a sample).
"""
import json
from pathlib import Path
import zipfile

import numpy as np

RATE = 48000


def names(x):
    return isinstance(x, list) and bool(x) and all(isinstance(c, str) for c in x)


def shapes(path):
    """The shape of every array of an archive, from the heads of its members: nothing is unpacked."""
    out = {}
    with zipfile.ZipFile(str(path)) as z:
        for member in z.namelist():
            with z.open(member) as f:
                version = np.lib.format.read_magic(f)
                read = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
                out[member[:-4] if member.endswith('.npy') else member] = tuple(read(f)[0])
    return out


def listed(folder, p, meta):
    """What one small JSON says of a table: (name, row) or None. `columns` of the row: the names of what one
    impact has; `arrays`: {name: columns} of what else an archive holds."""
    about = p.name.endswith('.about.json')
    stem = p.name[:-len('.about.json')] if about else p.stem
    file = meta.get('file') if about else meta.get('table', stem + '.npy')
    cols = meta.get('columns')
    if not (isinstance(file, str) and Path(file).name == file and (folder / file).is_file()):
        return None
    if file.endswith('.npy') and names(cols) and 't' in cols:
        shape = np.load(str(folder / file), allow_pickle=False, mmap_mode='r').shape
        if len(shape) == 2 and shape[1] == len(cols):
            return stem, dict(meta, file=file, columns=list(cols), rows=int(shape[0]))
    if file.endswith('.npz') and about and isinstance(cols, dict) and names(cols.get('t')):
        have = shapes(folder / file)
        if len(have.get('t', ())) == 1:                 # one impact: one number of every array as long as `t`
            row = [k for k in cols if have.get(k) == have['t']]
            return stem, dict(meta, file=file, columns=row, rows=int(have['t'][0]),
                              arrays={k: list(v) for k, v in cols.items() if k not in row and k in have and names(v)})
    return None


def tables(folder):
    """The tables of impacts in a data folder: {name: what its small JSON says, with `file`, `columns` (what one
    impact has), `rows`, and `arrays` for what else an archive holds}. A JSON file is a table's when it names the
    columns, `t` among them, and the array file lies beside it with that many columns."""
    out, folder = {}, Path(folder)
    for p in sorted(folder.glob('*.json')):
        try:
            meta = json.loads(p.read_text())
            got = listed(folder, p, meta) if isinstance(meta, dict) else None
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            continue
        if got and got[0] not in out:
            out[got[0]] = got[1]
    return out


def table(folder, name, array=None, columns=None):
    """One table: ({column: float array}, what its small JSON says). `columns`: only these. `array`: another
    array of an archive instead of the impacts (its columns as its JSON names them, or the array whole under its
    own name where they do not fit)."""
    meta = tables(folder).get(name)
    if meta is None:
        raise ValueError('no table %r in %s (a table is an array file <name>.npy or <name>.npz with <name>.about.json beside it that names its columns, `t` among them)'
                         % (name, folder))
    path = str(Path(folder) / meta['file'])
    want = [c for c in meta['columns'] if columns is None or c in columns]
    if meta['file'].endswith('.npy'):
        if array is not None:
            raise ValueError('table %s is one array; it has no array %r' % (name, array))
        a = np.load(path, allow_pickle=False, mmap_mode='r')    # read through the system's cache, a column at a time
        return {c: np.asarray(a[:, meta['columns'].index(c)], float) for c in want}, meta
    with np.load(path, allow_pickle=False) as z:
        if array is None:
            return {c: np.asarray(z[c], float) for c in want}, meta
        if array not in meta['arrays']:
            raise ValueError('table %s has no array %r (it has: %s)' % (name, array, ', '.join(meta['arrays']) or 'none'))
        a, cols = np.asarray(z[array]), meta['arrays'][array]
        if a.ndim == 2 and a.shape[1] == len(cols):
            return {c: np.asarray(a[:, i], float) for i, c in enumerate(cols)}, meta
        return {array: a}, meta


def bank(freqs, variants=4, seed=0, rate=RATE):
    """Grain shapes, (len(freqs) x variants, length), each with energy 1: a tick with a pitch. Three partials that
    die away within a few periods (the higher, the sooner); a variant has other partials and phases. The shape of
    pitch i and variant v is row i * variants + v."""
    freqs = np.asarray(freqs, float)
    tau = np.clip(3.0 / freqs, 0.0015, 0.02)             # seconds in which the first partial falls to 1/e
    length = int(rate * 6 * tau.max()) + 1
    t = np.arange(length) / rate
    rng = np.random.default_rng(seed)
    out = np.zeros((len(freqs) * variants, length))
    for i, f in enumerate(freqs):
        for v in range(variants):
            ratio = np.array([1.0, 1.5 + 0.3 * rng.random(), 2.3 + 0.5 * rng.random()])
            g = np.zeros(length)
            for k, level in enumerate((1.0, 0.5, 0.3)):
                fk = min(f * ratio[k], 0.45 * rate)
                g += level * np.exp(-t * (1 + k) / tau[i]) * np.sin(2 * np.pi * fk * t + 2 * np.pi * rng.random())
            g *= 1 - np.exp(-t / 0.0002)                 # no step at the first sample
            g[t > 6 * tau[i]] = 0.0
            out[i * variants + v] = g / np.sqrt((g * g).sum())
    return out


def scatter(n, t, gain, shape, shapes, side=None, rate=RATE, size=1 << 15):
    """The sum of len(t) grains as (n, 2) samples: impact i is `gain[i]` times the shape `shapes[shape[i]]`, starting
    at second `t[i]`, at `side[i]` between left (-1) and right (+1). No loop over the impacts: one transform for
    each shape that sounds in each block of `size` samples. Impacts outside the sound, and ones whose time or gain
    is no number, are left out."""
    t, gain = np.asarray(t, float), np.broadcast_to(np.asarray(gain, float), np.shape(t))
    shape = np.broadcast_to(np.asarray(shape), t.shape)
    shapes = np.atleast_2d(np.asarray(shapes, float))
    kinds, length = shapes.shape
    hop = size - length - 1                             # a block: its pulses and the tail of its last grain fit one transform
    if hop < length:
        raise ValueError('a grain of %d samples is too long for blocks of %d' % (length, size))
    ok = np.isfinite(t) & np.isfinite(gain) & (gain != 0) & (t >= 0) & (t * rate < n - 1) & (shape >= 0) & (shape < kinds)
    pos = t[ok] * rate
    first = np.floor(pos).astype(np.int64)
    frac = pos - first
    ang = (np.clip(np.broadcast_to(np.asarray(side, float), t.shape)[ok], -1, 1) + 1) * (np.pi / 4) if side is not None else np.full(len(pos), np.pi / 4)
    left, right = gain[ok] * np.cos(ang), gain[ok] * np.sin(ang)
    spectra = np.fft.rfft(shapes, size, axis=1)
    out = np.zeros((n + size, 2))
    block, kind = first // hop, shape[ok].astype(np.int64)
    order = np.lexsort((kind, block))
    key = block[order] * kinds + kind[order]
    starts = np.flatnonzero(np.r_[True, key[1:] != key[:-1]]) if len(key) else np.zeros(0, int)
    ends = np.r_[starts[1:], len(key)]
    acc, now = np.zeros((2, size // 2 + 1), complex), -1

    def flush():
        if now >= 0:
            out[now * hop:now * hop + size] += np.fft.irfft(acc, size, axis=1).T
            acc[:] = 0

    for a, b in zip(starts, ends):                      # one turn for each shape that sounds in a block, never one for an impact
        j = order[a:b]
        blk, k = divmod(int(key[a]), kinds)
        if blk != now:
            flush()
            now = blk
        rel = first[j] - blk * hop
        for c, g in enumerate((left[j], right[j])):
            pulses = np.bincount(rel, g * (1 - frac[j]), size) + np.bincount(rel + 1, g * frac[j], size)
            acc[c] += np.fft.rfft(pulses) * spectra[k]
    flush()
    return out[:n]


def variant_of(t, variants):
    """A number 0..variants-1 for each impact from its own time: the same whatever else is in the table."""
    q = np.floor(np.nan_to_num(np.asarray(t, float)) * 1e6).astype(np.int64)
    return ((q * 2654435761) % (1 << 32) >> 13) % variants


def impacts(n, t, gain, pitch=None, side=None, seed=0, lo=250.0, hi=8000.0, classes=24, variants=4, rate=RATE):
    """The sound of the impacts at the seconds `t`, (n, 2): each a tick of level `gain` (the amplitude of a grain
    of energy 1), at the pitch `pitch` in Hz (taken to the nearest of `classes` pitches between `lo` and `hi`, a
    twelfth of a decade apart by default; None: the middle one) and at `side` (-1 left, +1 right; None: the middle)."""
    freqs = lo * (hi / lo) ** (np.arange(classes) / max(classes - 1, 1))
    t = np.asarray(t, float)
    if pitch is None:
        c = np.full(t.shape, classes // 2)
    else:
        p = np.nan_to_num(np.broadcast_to(np.asarray(pitch, float), t.shape), nan=lo, posinf=hi, neginf=lo)
        c = np.clip(np.rint(np.log(np.maximum(p, 1e-9) / lo) / np.log(hi / lo) * (classes - 1)), 0, classes - 1).astype(np.int64)
    return scatter(n, t, gain, c * variants + variant_of(t, variants), bank(freqs, variants, seed, rate), side, rate)
