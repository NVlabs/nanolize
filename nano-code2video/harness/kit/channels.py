# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Motion that comes from data: a simulation the team wrote, a measurement, a table. Blender 4.5. numpy at import,
`bpy` only inside the functions that touch a scene, so a program without Blender can use the first half.

    import sys; sys.path.insert(0, "/home/c2v/kit"); import channels
    D = channels.load('out/data')                    # D.rate, D.t, D.n, D.names, D['bob'], D.events('bounce'), D.meta
    v = D.at('bob', 1.25)                            # at scene second 1.25 (between two steps: a straight line)
    v = D.frame('bob', 30.5, frames_before=96)       # the value at frame 30.5 of a shot with 96 frames of shots before it

One clock, the scene's: second 0 is the start of frame 1 of the first shot. A shot with B frames of earlier shots
before it shows its frame f (fractional allowed) at t = (B + f - 1) / fps. Events carry `t` on the same clock. The
data covers one frame more than the farm can render at both ends (and the handle, where the scene has one), so
`t0` is normally negative. Reading outside what the data covers is an error, never an extrapolation.

The data folder (interface 1 of the design: what a simulation program leaves and everybody else reads):
    channels.npz   `rate` (steps per second), `t0` (seconds at index 0) and one array `c_<name>` per channel, float64,
                   shape (N,) or (N, k); row i is the value at t0 + i / rate
    events.jsonl   one JSON object per line, sorted by time: {"t": seconds, "kind": "<word>", ...}
    META.json      rate, t0, covers [first second, last second], seconds, fps, frames, program, seed, channels {name:
                   shape, unit, what}, the sha256 of the two files above, provisional (true: a first plain version,
                   not yet simulated)
save() writes the same bytes for the same numbers (numpy.savez does not: it stamps the time of day), so two runs of
a deterministic program give two folders with the same digests.

Writing it (a program that runs without Blender; see cards/data.md):
    P = channels.plan(HERE)                          # from the contract beside the program: rate, t0, seconds, fps, frames
    ch = channels.run(step, state, P['rate'], P['seconds'], record, t0=P['t0'])    # step(state, dt, t), record(state, t) -> dict
    channels.save(HERE + '/data', P['rate'], ch, events, meta=dict(program='simulate.py', seed=7), fps=P['fps'],
                  frames=P['frames'], t0=P['t0'])

In a scene (plain keyframes at the step times, between frames too; nothing in the file needs Python afterwards),
for a thing of your own that no channel of the contract is bound to; as written for the first shot, with
frames_before=B in every call for a later one, and fps= where the scene does not run at 24:
    channels.bake(obj, 'location', D['bob'][:, :3], D.rate, t0=D.t0)        # an object, a pose bone, a shape key ('value'), a node
    channels.bake(cam.data, 'lens', D['zoom'], D.rate, t0=D.t0)             # socket ('default_value'), camera or light data
    channels.bake_pose(obj, loc, rot, D.rate, t0=D.t0)                      # location and rotation (three Euler angles or w x y z)
    worst = channels.readback(obj, 'location', D['bob'][:, :3], D.rate, t0=D.t0)    # the largest difference file - data
Step i lands on frame first_frame + (t0 + i / rate) * fps - frames_before (frames_before: the frames of the shots
before this one; 0 for the first shot and for a file that is not a shot of a scene).

A scene whose contract has the block `data` needs none of these calls: build.py binds every channel the contract
binds (bind_shot) and the lock checks the result (lock). What the block may say: block().

Command line (plain python with numpy, e.g. ~/blender/4.5/python/bin/python3.11):
    channels.py show [FOLDER]            what a data folder holds
    channels.py check [OUT]              OUT/contracts.json against OUT/data: says what a hand-over would refuse
    channels.py run [OUT/simulate.py [SECONDS [MB]]]  runs the program twice, compares the bytes, checks the result against the
                                         contract next to it, writes OUT/data_check.json; exit 0 only when all is well
    blender -b out/scene_s1.blend --python-exit-code 1 -P ~/kit/channels.py -- rules S1
                                         the three rules of the lock on a saved shot file, with the reason of each failure
"""
import hashlib
import json
import os
import re
import sys
import zipfile

import numpy as np

FILES = ('channels.npz', 'events.jsonl')
KINDS = ('pose', 'value', 'free')
NAME = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,31}')
PROGRAM = 'simulate.py'       # the one name of the program that writes the data (the kit has a sim.py: another thing)
PINNED = ('data/channels.npz', 'data/events.jsonl', 'data/META.json', PROGRAM)     # what every version of the data has
STANDARD = FILES + ('META.json',)
EXTRA = re.compile(r'[a-z][a-z0-9]{1,15}_[a-z0-9_]{1,40}\.(?:npz|npy|json|jsonl)')   # an extra file of a simulation: <owner>_<what>.<ext>
ABOUT = '.about.json'         # beside every extra file <stem>.<ext>: <stem>.about.json (what, clock, columns, units, sha256, bytes)
NOTES = 'NOTES.md'            # the notes of the simulation's author: the scheduler puts them into the chosen folder
RULES = ('data_match_ok', 'data_noise_ok', 'data_sampling_ok')            # what the lock adds for a data-led scene
# A curve counts as the data when it is nowhere further from it than this, per component: a ten-thousandth of what
# the component spans, or what single precision loses (an F-curve stores float32), whichever is larger.
TOL_SPAN, TOL_ABS = 1e-4, 4e-6
SHUTTER_KEYS = 3              # thinning leaves at least this many keys in a shutter interval (two straight pieces)
MAX_STEPS = 7                 # Cycles: an object is sampled at 2 ** motion_steps + 1 moments of the shutter interval
# The renderer joins those moments by straight pieces. A channel is seen well enough when the straight pieces stay
# within a quarter of what it travels during the exposure; travel under a thousandth of its range is not looked at.
SHARE, FLOOR = 0.25, 1e-3
RIDE_M, RIDE_RAD, RIDE_FRAMES = 1e-4, 1e-4, 12   # a thing that rides the data: 0.1 mm and 0.1 mrad from its place (more far from the origin, where float32 has less); frames played to measure it
MARGIN = 1                    # frames beyond both ends of a shot (and its handle) that the data covers and the file keys
MIN_GAP = 0.0125              # frames: Blender merges keys nearer to each other than a hundredth of a frame
GEOMETRY = ('MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'CURVES', 'POINTCLOUD', 'VOLUME')
MARKS = ('tremble_rot', 'tremble_quat', 'tremble_loc', 'tremble_shift')    # what kit/tremble.py leaves on what it shook


# ------------------------------------------------------------------ the folder
def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for part in iter(lambda: f.read(1 << 20), b''):
            h.update(part)
    return h.hexdigest()


def digests(folder):
    """The sha256 of the two data files of a folder ({} where one is missing): what a lock records and a gate compares."""
    try:
        return {name: digest(os.path.join(str(folder), name)) for name in FILES}
    except OSError:
        return {}


def names(folder, strict=False):
    """The files of a data folder that make its version, sorted: the standard files that are there, the extra files
    of the simulation (<owner>_<what>.npz|npy|json|jsonl) with the .about.json of each, and NOTES.md. A sub-folder,
    a link or a file of another name is not one of them; strict: it is a ValueError that names it."""
    try:
        found = sorted(os.listdir(str(folder)))
    except OSError:
        return []
    got, odd = [], []
    for n in found:
        p = os.path.join(str(folder), n)
        known = n in STANDARD or n == NOTES or EXTRA.fullmatch(n) or (n.endswith(ABOUT) and EXTRA.fullmatch(n[:-len(ABOUT)] + '.npz'))
        (got if known and os.path.isfile(p) and not os.path.islink(p) else odd).append(n)
    if strict and odd:
        raise ValueError('the data folder holds %s: beside the three standard files it takes extra files named <owner>_<what>.npz, .npy, '
                         '.json or .jsonl (lower case), each with its <owner>_<what>.about.json (channels.extra writes both)' % ', '.join(odd[:4]))
    return got


def pinmap(out):
    """The version of the data in a folder `out`: {relative name: sha256} of the program and of every file of
    out/data that names() lists (the three standard files, the extra files and their about files, the notes).
    A file that is missing is missing from the map: a version is whole when the four names of PINNED are in it."""
    got = {}
    for name in ['data/' + n for n in names(os.path.join(str(out), 'data'))] + [PROGRAM]:
        p = os.path.join(str(out), name)
        if os.path.isfile(p) and not os.path.islink(p):
            got[name] = digest(p)
    return got


def size(folder):
    """The bytes of the files of a data folder that travel with it (names())."""
    return sum(os.path.getsize(os.path.join(str(folder), n)) for n in names(folder))


def _about_wrong(a, name):
    """What is wrong with the about of an extra file (a sentence), or None."""
    if not isinstance(a, dict):
        return 'it is not a JSON object'
    if a.get('file') != name:
        return '"file" must be %r' % name
    if not isinstance(a.get('what'), str) or not a['what'].strip():
        return '"what" must say in a sentence what the file holds'
    c = a.get('clock')
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and np.isfinite(v)
    if c is not None and not (isinstance(c, dict) and ((num(c.get('rate')) and c['rate'] > 0 and num(c.get('t0')) and 'column' not in c)
                                                        or (isinstance(c.get('column'), str) and c['column'] and 'rate' not in c))):
        return '"clock" is {"rate": steps per second, "t0": seconds} (row i is at t0 + i / rate on the scene\'s clock), {"column": name} ' \
               '(every row carries its own second) or null (no series in time)'
    for k in ('columns', 'units'):
        if not isinstance(a.get(k), (dict, list)) or (name.endswith(('.npz', '.npy')) and not a[k]):
            return '"%s" must name the %s of the file (for an .npz {array: [one per column]}, else a list)' % (k, k)
    if 'fixed' in a and type(a['fixed']) is not bool:
        return '"fixed" is true or false'
    return None


def extras(folder, deep=True):
    """The extra files of a data folder: {file name: its about (the JSON beside it)}. ValueError for a file without its
    about, an about without its file, two files of one stem, an about that does not say what it must, or (deep)
    whose sha256 and bytes are not the file's."""
    folder, out, stems = str(folder), {}, {}
    listed = names(folder)
    for n in listed:
        if EXTRA.fullmatch(n):
            stem = n.rsplit('.', 1)[0]
            if stem in stems:
                raise ValueError('%s and %s: one extra file per stem (the about of both would be %s)' % (stems[stem], n, stem + ABOUT))
            stems[stem] = n
    for n in listed:
        if n.endswith(ABOUT) and n[:-len(ABOUT)] not in stems:
            raise ValueError('%s describes no file of the folder' % n)
    for stem, n in sorted(stems.items()):
        try:
            with open(os.path.join(folder, stem + ABOUT)) as f:
                a = json.load(f)
        except (OSError, ValueError):
            raise ValueError('%s has no %s beside it (channels.extra writes both, channels.about the second)' % (n, stem + ABOUT))
        bad = _about_wrong(a, n)
        if not bad and deep and (a.get('bytes') != os.path.getsize(os.path.join(folder, n)) or a.get('sha256') != digest(os.path.join(folder, n))):
            bad = 'its "sha256" and "bytes" are not those of %s (write the about after the file: channels.about)' % n
        if bad:
            raise ValueError('%s: %s' % (stem + ABOUT, bad))
        out[n] = a
    return out


def about(folder, name, what, clock=None, columns=None, units=None, fixed=False):
    """Describe an extra file that lies in the data folder already (a package's own writer made it): writes
    <stem>.about.json with the file's sha256 and bytes, `what` (a sentence), `clock`, `columns`, `units` (see
    extra()) and `fixed`. Returns the about. The file's writer must give the same bytes for the same simulation."""
    folder = str(folder)
    if not EXTRA.fullmatch(str(name)):
        raise ValueError('channels.about: %r is not the name of an extra file: <owner>_<what>.npz, .npy, .json or .jsonl, lower case, '
                         'owner 2 to 16 letters or digits, what 1 to 40 letters, digits or _' % (name,))
    p = os.path.join(folder, name)
    a = dict(file=name, sha256=digest(p), bytes=os.path.getsize(p), what=str(what), clock=_plain(clock),
             columns=_plain(columns if columns is not None else []), units=_plain(units if units is not None else []), fixed=bool(fixed))
    bad = _about_wrong(a, name)
    if bad:
        raise ValueError('channels.about %s: %s' % (name, bad))
    with open(os.path.join(folder, name.rsplit('.', 1)[0] + ABOUT), 'w') as f:
        f.write(json.dumps(a, indent=1, sort_keys=True) + '\n')
    return a


def extra(folder, name, content, what, clock=None, columns=None, units=None, fixed=False):
    """Write an extra file of the simulation into the data folder, with its about, the same bytes for the same
    content: it is compared between the scheduler's two runs, pinned and carried with the folder like the standard
    files. name: <owner>_<what>.<ext>. content by ext: npz {array name: array} (stored, fixed date, the dtypes as
    given), npy an array, json any JSON value (keys sorted), jsonl a list of objects.
    clock: {"rate": R, "t0": T} (row i of every array is second T + i / R of the scene's clock), {"column": "t"}
    (every row carries its second in that column or field) or None (no series in time).
    columns, units: for npz {array name: [one name per column]} and the same shape with units ("s", "m", "rad",
    "1"); for npy the two lists; for json and jsonl the names of the fields (default: the keys) and their units.
    fixed: the file is the lead's to decide (the ground a simulation runs on): a simulation session's program must
    write the same bytes. Returns the about."""
    folder, name = str(folder), str(name)
    if not EXTRA.fullmatch(name):
        about(folder, name, what)                    # raises with the rule of the names
    os.makedirs(folder, exist_ok=True)
    p, ext = os.path.join(folder, name), name.rsplit('.', 1)[1]
    if ext == 'npz':
        if not isinstance(content, dict) or not content:
            raise ValueError('channels.extra %s: the content of an .npz is {array name: array}' % name)
        _write_npz(p, [(str(k), np.ascontiguousarray(v)) for k, v in content.items()])
    elif ext == 'npy':
        with open(p + '.tmp', 'wb') as f:
            np.lib.format.write_array(f, np.ascontiguousarray(content), allow_pickle=False)
        os.replace(p + '.tmp', p)
    else:
        rows = _plain(content)
        if ext == 'jsonl' and not (isinstance(rows, list) and all(isinstance(r, dict) for r in rows)):
            raise ValueError('channels.extra %s: the content of a .jsonl is a list of objects' % name)
        if columns is None:
            columns = sorted(rows) if isinstance(rows, dict) else sorted({k for r in rows for k in r}) if ext == 'jsonl' else []
        with open(p + '.tmp', 'w') as f:
            f.write(''.join(json.dumps(r, sort_keys=True) + '\n' for r in rows) if ext == 'jsonl' else json.dumps(rows, indent=1, sort_keys=True) + '\n')
        os.replace(p + '.tmp', p)
    return about(folder, name, what, clock, columns, units, fixed)


def _plain(v):
    """A value as JSON takes it (numpy numbers and arrays become plain ones)."""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [_plain(x) for x in v]
    if isinstance(v, np.generic):
        return v.item()
    return v


def _write_npz(path, items):
    """An archive numpy.load reads, the same bytes for the same arrays: stored, not compressed, with a fixed date."""
    tmp = path + '.tmp'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_STORED) as z:
        for name, a in items:
            info = zipfile.ZipInfo(name + '.npy', date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            with z.open(info, 'w', force_zip64=a.nbytes >= 1 << 31) as f:
                np.lib.format.write_array(f, a, allow_pickle=False)
    os.replace(tmp, path)


def save(folder, rate, channels, events=(), meta=None, seconds=None, fps=24, frames=None, provisional=False, t0=0.0):
    """Write a data folder. channels: {name: array (N,) or (N, k)}, all of one length, row i at t0 + i / rate.
    events: dicts with `t` (seconds on the scene's clock) and `kind`. meta: what else META.json should say; `program`,
    `seed` and `channels` ({name: {unit, what}}) are the usual ones. seconds, frames: the length of the scene's
    shots (default: what the data covers after second 0). t0: the second of row 0. provisional: a first plain version that a simulation will replace. Returns META as written."""
    folder, rate, t0 = str(folder), float(rate), float(t0)
    if not (rate > 0 and np.isfinite(rate) and np.isfinite(t0)):
        raise ValueError('channels.save: rate %r, t0 %r' % (rate, t0))
    arrs, n = {}, None
    for name, v in channels.items():
        a = np.ascontiguousarray(v, dtype=np.float64)
        if not NAME.fullmatch(str(name)):
            raise ValueError('channels.save: %r is not a channel name (a letter, then letters, digits, _; at most 32)' % (name,))
        if a.ndim not in (1, 2) or len(a) < 2:
            raise ValueError('channels.save: channel %s has shape %s; a channel is (N,) or (N, k) with N of 2 or more' % (name, a.shape))
        if n is not None and len(a) != n:
            raise ValueError('channels.save: channel %s has %d rows, the others %d' % (name, len(a), n))
        if not np.isfinite(a).all():
            i = int(np.argwhere(~np.isfinite(a.reshape(len(a), -1)).all(axis=1))[0][0])
            raise ValueError('channels.save: channel %s is not a number at step %d (%.4f s): the simulation left its range' % (name, i, t0 + i / rate))
        n, arrs[str(name)] = len(a), a
    if not arrs:
        raise ValueError('channels.save: no channel')
    rows = []
    for e in events:
        e = _plain(dict(e))
        if not isinstance(e.get('t'), (int, float)) or isinstance(e.get('t'), bool) or not np.isfinite(e['t']) or not isinstance(e.get('kind'), str):
            raise ValueError('channels.save: an event needs "t" (seconds) and "kind" (a word): %r' % (e,))
        rows.append(dict([('t', float(e['t'])), ('kind', e['kind'])] + sorted((k, v) for k, v in e.items() if k not in ('t', 'kind'))))
    rows.sort(key=lambda e: e['t'])                  # stable: events of one moment stay in the order they were given
    os.makedirs(folder, exist_ok=True)
    _write_npz(os.path.join(folder, FILES[0]), [('rate', np.array(rate)), ('t0', np.array(t0))] + [('c_' + k, a) for k, a in arrs.items()])
    with open(os.path.join(folder, FILES[1]), 'w') as f:
        f.write(''.join(json.dumps(e) + '\n' for e in rows))
    info = _plain(dict(meta or {}))
    notes = info.pop('channels', None) or {}
    last = t0 + (n - 1) / rate
    if seconds is None:
        seconds = frames / float(fps) if frames else max(last, 0.0)
    if frames is None:
        frames = int(round(seconds * fps))
    out = dict(info, rate=rate, t0=t0, covers=[t0, last], steps=n, seconds=float(seconds), fps=fps, frames=int(frames), program=str(info.get('program', PROGRAM)),
               seed=info.get('seed', 0), events=len(rows), provisional=bool(provisional), sha256=digests(folder),
               channels={k: dict(shape=list(a.shape), unit=str((notes.get(k) or {}).get('unit', '')), what=str((notes.get(k) or {}).get('what', '')))
                         for k, a in arrs.items()})
    with open(os.path.join(folder, 'META.json'), 'w') as f:
        f.write(json.dumps(out, indent=1, sort_keys=True) + '\n')
    return out


def at(values, rate, seconds, t0=0.0):
    """The value of a channel at `seconds` on the scene's clock: a straight line between two steps. seconds: a number
    or an array; a channel (N, k) gives k values for each. Only floating-point roundoff at the ends is allowed."""
    v = np.asarray(values, dtype=np.float64)
    x = (np.asarray(seconds, dtype=np.float64) - t0) * rate
    eps = max(1e-9, 16 * np.finfo(float).eps * max(len(v), abs(t0 * rate)))
    if x.size and (not np.isfinite(x).all() or x.min() < -eps or x.max() > len(v) - 1 + eps):
        raise ValueError('channels: %.4f s is outside what the data covers (%.4f s to %.4f s)' % (
            t0 + (x.min() if x.min() < -eps else x.max()) / rate, t0, t0 + (len(v) - 1) / rate))
    x = np.clip(x, 0, len(v) - 1)
    i = np.minimum(x.astype(np.int64), max(0, len(v) - 2))
    f = x - i
    if v.ndim == 2:
        f = f[..., None]
    out = v[i] * (1 - f) + v[np.minimum(i + 1, len(v) - 1)] * f
    return float(out) if out.ndim == 0 else out


def resample(values, rate, new_rate, t0=0.0):
    """A channel at another rate (straight lines between steps): for a program that wants it per frame or per sample."""
    v = np.asarray(values, dtype=np.float64)
    n = int(np.floor((len(v) - 1) / float(rate) * new_rate + 1e-9)) + 1
    return at(v, rate, t0 + np.arange(n) / float(new_rate), t0)


class Data:
    """A data folder in memory (load)."""

    def __init__(self, folder, rate, t0, arrays, events, meta):
        self.folder, self.rate, self.t0, self.meta = folder, rate, t0, meta
        self._a, self._e = arrays, events
        self.names = list(arrays)
        self.n = len(next(iter(arrays.values()))) if arrays else 0

    @property
    def t(self):
        """The time of every step, seconds."""
        return self.t0 + np.arange(self.n) / self.rate

    @property
    def end(self):
        """The time of the last step, seconds."""
        return self.t0 + (self.n - 1) / self.rate

    def __getitem__(self, name):
        return self._a[name]

    def __contains__(self, name):
        return name in self._a

    def events(self, kind=None):
        """The events in order of time; with `kind`, those of that kind."""
        return [dict(e) for e in self._e if kind is None or e.get('kind') == kind]

    def at(self, name, seconds):
        return at(self._a[name], self.rate, seconds, self.t0)

    def frame(self, name, f, fps=24, frames_before=0):
        """The value at frame f (it may be fractional) of a shot that has `frames_before` frames of earlier shots before it."""
        return at(self._a[name], self.rate, (frames_before + np.asarray(f, dtype=np.float64) - 1) / float(fps), self.t0)

    def covers(self, a, b):
        """Does the data reach from second a to second b?"""
        eps = max(1e-9, 16 * np.finfo(float).eps * max(self.n, abs(self.t0 * self.rate))) / self.rate
        return self.t0 <= a + eps and self.end >= b - eps

    def digests(self):
        return digests(self.folder)

    def extras(self):
        """The extra files of the folder: {file name: its about} (extras())."""
        return extras(self.folder)

    def intact(self):
        """Are the files the ones META.json describes?"""
        return bool(self.meta.get('sha256')) and self.meta['sha256'] == digests(self.folder)


def load(folder='out/data'):
    """Read a data folder. Raises OSError / ValueError with a plain sentence where it is missing or not one."""
    folder = str(folder)
    p = os.path.join(folder, FILES[0])
    if not os.path.isfile(p):
        raise FileNotFoundError('no data here: %s is missing' % p)
    with np.load(p, allow_pickle=False) as z:
        if 'rate' not in z.files or 't0' not in z.files:
            raise ValueError('%s has no `rate` and `t0`: not a data folder' % p)
        rate, t0 = float(z['rate']), float(z['t0'])
        arrays = {k[2:]: np.asarray(z[k], dtype=np.float64) for k in z.files if k.startswith('c_')}
    if not arrays or len({len(a) for a in arrays.values()}) != 1 or not rate > 0:
        raise ValueError('%s: no channels, channels of different lengths, or no rate' % p)
    if not np.isfinite([rate, t0]).all():
        raise ValueError('%s: invalid clock' % p)
    for name, a in arrays.items():
        if not NAME.fullmatch(name) or a.ndim not in (1, 2) or len(a) < 2 or not a.size or not np.isfinite(a).all():
            raise ValueError('%s: invalid channel %r of shape %s' % (p, name, a.shape))
    events, meta = [], {}
    pe, pm = os.path.join(folder, FILES[1]), os.path.join(folder, 'META.json')
    if os.path.isfile(pe):
        with open(pe) as f:
            events = [json.loads(line) for line in f if line.strip()]
    if os.path.isfile(pm):
        with open(pm) as f:
            meta = json.load(f)
    return Data(folder, rate, t0, arrays, events, meta if isinstance(meta, dict) else {})


# ------------------------------------------------------------------ the fixed-step loop
def run(step, state, rate, seconds, record, t0=0.0):
    """A simulation at a fixed step. `step(state, dt, t)` advances the state by dt = 1 / rate from time t (it may
    return the new state; None means it changed the one it was given). `record(state, t)` returns what to keep of
    that moment: {channel: a number or a short sequence}. Returns {channel: array}, N = round(seconds * rate) + 1
    rows, row i at t0 + i / rate, row 0 before the first step. The arrays are made once; nothing is allocated per
    step here. A value that is not a number stops the run and says where: the step is too long for the stiffest
    spring, or something that should be clamped is not."""
    rate = float(rate)
    dt, n, out = 1.0 / rate, int(round(seconds * rate)) + 1, None
    for i in range(n):
        t = t0 + i * dt
        row = record(state, t)
        if not isinstance(row, dict) or not row:
            raise ValueError('channels.run: record(state, t) returns {channel: value} with every channel the contract names, at every '
                             'step from the first; at step %d it returned %s' % (i, 'nothing' if not row else type(row).__name__))
        if out is not None and row.keys() != out.keys():
            lacks, adds = sorted(set(out) - set(row), key=str), sorted(set(row) - set(out), key=str)
            raise ValueError('channels.run: record(state, t) returns every channel the contract names at every step, the first '
                             'included; step %d %s' % (i, ' and '.join(x for x in (
                                 'lacks %s' % ', '.join(map(str, lacks)) if lacks else '',
                                 'returns %s, which step 0 did not' % ', '.join(map(str, adds)) if adds else '') if x)))
        if out is None:
            out = {k: np.empty((n,) + np.shape(v), dtype=np.float64) for k, v in row.items()}
        for k, v in row.items():
            if np.shape(v) != out[k].shape[1:]:
                raise ValueError('channels.run: channel %s changed shape at step %d' % (k, i))
            out[k][i] = v
        if i + 1 < n:
            new = step(state, dt, t)
            if new is not None:
                state = new
    for k, a in out.items():
        bad = ~np.isfinite(a.reshape(n, -1)).all(axis=1)
        if bad.any():
            i = int(np.argmax(bad))
            raise FloatingPointError('channels.run: channel %s is not a number from step %d (%.4f s) on' % (k, i, t0 + i * dt))
    return out


# ------------------------------------------------------------------ rotations, tolerance, thinning
def quat_continuous(q):
    """Quaternions (N, 4: w x y z) of length one, each on the same side as the one before it: q and -q turn a thing the
    same way, but a curve that jumps from one to the other spins it between two keys."""
    q = np.array(q, dtype=np.float64)
    q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-300)
    flip = np.cumprod(np.where((q[1:] * q[:-1]).sum(axis=1) < 0, -1.0, 1.0))
    q[1:] *= flip[:, None]
    return q


def pose_parts(values):
    """A pose channel as it is keyed: (location (N, 3), rotation (N, 3) or (N, 4)). Three angles use
    XYZ Euler order for a contract pose, radians, and are unwrapped (no jump by a whole turn); four numbers are a
    quaternion w x y z, made continuous (quat_continuous). The lock reads the data through the same function."""
    v = np.asarray(values, dtype=np.float64)
    if v.ndim != 2 or v.shape[1] not in (6, 7):
        raise ValueError('a pose channel is (N, 6): x y z and three Euler angles, or (N, 7): x y z and a quaternion w x y z; got %s' % (v.shape,))
    return v[:, :3], (np.unwrap(v[:, 3:], axis=0) if v.shape[1] == 6 else quat_continuous(v[:, 3:]))


def tolerance(values):
    """How far a curve may be from these values and still be them, per component (see TOL_SPAN, TOL_ABS)."""
    v = np.asarray(values, dtype=np.float64).reshape(len(values), -1)
    return np.maximum(TOL_SPAN * (v.max(axis=0) - v.min(axis=0)), TOL_ABS * np.maximum(1.0, np.abs(v).max(axis=0)))


def allowance(values):
    """How far a key may be from the value it holds and still be that value: what single precision loses there (four
    of its steps: an F-curve stores float32) and a millionth. Local and physical: a micrometre near the origin, half
    a millimetre at 2 km, whatever the channel spans elsewhere."""
    v = np.abs(np.asarray(values, dtype=np.float64))
    return 1e-6 + 4.0 * np.spacing(v.astype(np.float32)).astype(np.float64)


def kept(n, every):
    """The steps a thinned curve keeps: every `every`-th and the last."""
    idx = np.arange(0, n, max(1, int(every)))
    return idx if idx[-1] == n - 1 else np.append(idx, n - 1)


def thin(values, rate, every=1, fps=24, shutter=0.5, frames=None, position="CENTER"):
    """The largest thinning up to `every` that is safe for these values: at least SHUTTER_KEYS keys fall in a shutter
    interval (`shutter` frames long), and the straight lines through the kept steps stay within tolerance() of
    every step that was dropped (a pulse of one step is never dropped: it is checked, not assumed). 1 means: keep
    every step. Data finer than a file can hold (steps nearer than MIN_GAP frames: above 1920 steps a second at
    24 fps) is thinned to that whatever `every` says, and a ValueError says so where that would lose something."""
    v = np.asarray(values, dtype=np.float64).reshape(len(values), -1)
    least = max(1, int(np.ceil(MIN_GAP * float(rate) / float(fps) - 1e-9)))
    k = max(least, min(int(every), int(float(rate) * float(shutter or 0.5) / float(fps) / (SHUTTER_KEYS - 1))))
    tol, x = tolerance(v), np.arange(len(v))
    while k > 1:
        idx = kept(len(v), k)
        if frames is not None and shutter > 0:
            # At a non-integral phase two intervals need not contain three keys.
            lo = dict(CENTER=-0.5, START=0.0, END=-1.0)[position] * shutter
            start = np.arange(np.ceil(frames[0] - lo), np.floor(frames[-1] - lo - shutter) + 1) + lo
            knots = frames[idx].astype(np.float32).astype(float)
            count = np.searchsorted(knots, start + shutter, 'right') - np.searchsorted(knots, start, 'left')
            if np.any(count < SHUTTER_KEYS):
                if k == least:
                    raise ValueError('channels: data finer than a file can key would lose shutter samples')
                k -= 1
                continue
        if all(np.abs(np.interp(x, idx, v[idx, c]) - v[:, c]).max() <= tol[c] for c in range(v.shape[1])):
            break
        if k == least:
            raise ValueError('channels: %g steps a second is finer than a file can key at %g fps, and keeping every %d-th step '
                             'would lose what the data does between them: lower the rate of the data' % (rate, fps, least))
        k -= 1
    return k


# ------------------------------------------------------------------ curves in a file (Blender)
def _bag(idb):
    """The F-curves of a datablock: those of its own slot of its action (an object and its data may share one action
    with a slot each). None where it has none."""
    ad = getattr(idb, 'animation_data', None)
    if ad is None or ad.action is None:
        return None
    slot = getattr(ad, 'action_slot', None)
    if slot is None or not hasattr(ad.action, 'layers'):
        return ad.action.fcurves
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            if bag is not None:
                return bag.fcurves
    return None


def _full(owner, path):
    """(the datablock whose action animates owner.path, the data path from that datablock)."""
    idb = owner.id_data
    if owner == idb:
        return idb, path
    base = owner.path_from_id()
    return idb, base + path if path.startswith('[') else base + '.' + path


def _width(owner, path):
    """How many components owner.path has; 0 for a single number."""
    v = owner.path_resolve(path)
    return len(v) if hasattr(v, '__len__') and not isinstance(v, str) else 0


def _find(owner, path, index):
    idb, full = _full(owner, path)
    bag = _bag(idb)
    return bag.find(full, index=max(0, index)) if bag is not None else None


def _curve(owner, path, index):
    """The F-curve of owner.path[index], empty; made where there is none (Blender makes action, slot and layer)."""
    fc = _find(owner, path, index)
    if fc is None:
        if not owner.keyframe_insert(path, index=index, frame=0.0):
            raise RuntimeError('channels: %s.%s cannot be keyed' % (getattr(owner, 'name', owner), path))
        fc = _find(owner, path, index)
        if fc is None:
            raise RuntimeError('channels: the curve of %s.%s was made but is not in its slot' % (getattr(owner, 'name', owner), path))
    return fc


def _write(fc, x, y):
    """Replace the keys of a curve by (x, y), straight lines between them, in bulk: no Python call per key. Beyond
    its ends the curve is level; nothing reads it there (the data covers what is rendered)."""
    import bpy
    pts = fc.keyframe_points
    pts.clear()
    pts.add(len(x))
    co = np.empty(2 * len(x), dtype=np.float32)
    co[0::2], co[1::2] = x, y
    pts.foreach_set('co', co)
    lin = bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items['LINEAR'].value
    pts.foreach_set('interpolation', np.full(len(x), lin, dtype=np.int32))
    for m in list(fc.modifiers):                     # a curve that is the data carries nothing that changes it
        fc.modifiers.remove(m)
    fc.extrapolation, fc.mute = 'CONSTANT', False
    fc.update()
    if len(fc.keyframe_points) != len(x):            # Blender merged keys that were too near each other
        raise RuntimeError('channels: %d of %d keys were left on %s[%d]: steps too near each other for a file' % (
            len(fc.keyframe_points), len(x), fc.data_path, fc.array_index))


def _plan(values, rate, index, width, first_frame, fps, t0, frames, frames_before=0):
    """Which columns go to which components, the frame of every step, and the steps a frame window needs."""
    v = np.asarray(values, dtype=np.float64)
    cols = v.reshape(len(v), -1)
    if index is None:
        idxs = list(range(cols.shape[1])) if width else [-1]
    else:
        idxs = [int(index)] if isinstance(index, (int, np.integer)) else [int(i) for i in index]
    if len(idxs) != cols.shape[1] or (width == 0 and idxs not in ([-1], [0])) or (width and not all(0 <= i < width for i in idxs)):
        raise ValueError('channels: %d column(s) of data for component(s) %s of a property with %s' % (
            cols.shape[1], idxs, '%d components' % width if width else 'one number'))
    x = float(first_frame) + (float(t0) + np.arange(len(cols)) / float(rate)) * float(fps) - float(frames_before)
    a, b = 0, len(cols)
    if frames is not None:                           # the steps inside the window and one more on each side
        a = max(0, int(np.searchsorted(x, frames[0], 'right')) - 1)
        b = min(len(cols), int(np.searchsorted(x, frames[1], 'left')) + 1)
        if b - a < 2:
            raise ValueError('channels: the data has no two steps in frames %s to %s' % (frames[0], frames[1]))
    return cols, [-1 if not width else i for i in idxs], x, a, b


def _shutter():
    import bpy
    r = bpy.context.scene.render
    return min(0.5, float(r.motion_blur_shutter)) if r.use_motion_blur and r.motion_blur_shutter > 0 else 0.5


def _keys(x32):
    if len(x32) > 1 and not (np.diff(x32) > 0).all():
        raise ValueError('channels: two steps fall on one frame position (single precision): thin with `every`, or lower the rate')
    return x32


def bake(owner, path, values, rate, index=None, first_frame=1, fps=24, t0=0.0, every=1, frames_before=0, frames=None):
    """Key owner.path from data: one key per step, at the step's time (fractional frames), straight lines between.
    owner: an object, a pose bone, a shape key (path 'value'), a node socket (path 'default_value'), camera or
    light data, a modifier: anything Blender can key. values: (N,) for one number, (N, k) for k components;
    index: the component for (N,), or the components the columns go to (default: the first k). Step i lands on
    frame first_frame + (t0 + i / rate) * fps - frames_before. every: keep only every n-th step where that is
    safe (thin). frames: (first, last) keys only this window of frames (a long scene, one shot of it). Keys that
    were on the curve are replaced. Returns dict(keys, every, curves, frames [first key, last key], steps [a, b])."""
    cols, idxs, x, a, b = _plan(values, rate, index, _width(owner, path), first_frame, fps, t0, frames, frames_before)
    every = thin(cols[a:b], rate, every, fps, _shutter(), x[a:b], _shutter_state()['position'])
    idx = a + kept(b - a, every)
    x32 = _keys(x[idx].astype(np.float32))
    for c, i in enumerate(idxs):
        _write(_curve(owner, path, i), x32, cols[idx, c])
    return dict(keys=len(idx), every=every, curves=len(idxs), frames=[float(x32[0]), float(x32[-1])], steps=[int(a), int(b)])


def _rotation(obj, rot):
    """The rotation property a pose channel keys, and the mode it needs (set here)."""
    if rot.shape[1] == 4:
        obj.rotation_mode = 'QUATERNION'
        return 'rotation_quaternion'
    if obj.rotation_mode in ('QUATERNION', 'AXIS_ANGLE'):
        obj.rotation_mode = 'XYZ'
    return 'rotation_euler'


def bake_pose(obj, loc, rot, rate, first_frame=1, fps=24, t0=0.0, every=1, frames_before=0, frames=None):
    """Key the location (N, 3) and the rotation (N, 3: Euler angles in the object's own order, radians; N, 4: a
    quaternion w x y z) of an object or a pose bone from data. Either may be None. The rotation is unwrapped or
    made continuous first (pose_parts does the same), and the object's rotation_mode is set to match. Both are
    thinned alike. Other arguments and the result as bake()."""
    parts = []
    if loc is not None:
        parts.append(('location', np.asarray(loc, dtype=np.float64)))
    if rot is not None:
        rot = np.asarray(rot, dtype=np.float64)
        rot = np.unwrap(rot, axis=0) if rot.shape[1] == 3 else quat_continuous(rot)
        parts.append((_rotation(obj, rot), rot))
    both = np.hstack([p for _, p in parts])
    _, _, x, a, b = _plan(both, rate, None, both.shape[1], first_frame, fps, t0, frames, frames_before)
    every = thin(both[a:b], rate, every, fps, _shutter(), x[a:b], _shutter_state()['position'])
    idx = a + kept(b - a, every)
    x32, n = _keys(x[idx].astype(np.float32)), 0
    for path, p in parts:
        for i in range(p.shape[1]):
            _write(_curve(obj, path, i), x32, p[idx, i])
            n += 1
    return dict(keys=len(idx), every=every, curves=n, frames=[float(x32[0]), float(x32[-1])], steps=[int(a), int(b)])


def _differences(owner, path, values, rate, index=None, first_frame=1, fps=24, t0=0.0, frames_before=0, frames=None):
    """Per component: the largest difference between the curve in the file and the data over the steps of a frame
    window (inf where a curve is missing or switched off), how many keys the curve has, and the largest difference
    in units of allowance() at the step where it is."""
    cols, idxs, x, a, b = _plan(values, rate, index, _width(owner, path), first_frame, fps, t0, frames, frames_before)
    xs = [float(v) for v in x[a:b].astype(np.float32)]
    worst, keys, over = np.full(len(idxs), np.inf), [], np.full(len(idxs), np.inf)
    for c, i in enumerate(idxs):
        fc = _find(owner, path, i)
        if fc is None or fc.mute:
            keys.append(0)
            continue
        got = np.array([fc.evaluate(f) for f in xs])
        worst[c] = float(np.abs(got - cols[a:b, c]).max())
        over[c] = float((np.abs(got - cols[a:b, c]) / allowance(cols[a:b, c])).max())
        keys.append(len(fc.keyframe_points))
    return worst, keys, over


def readback(owner, path, values, rate, index=None, first_frame=1, fps=24, t0=0.0, frames_before=0, frames=None):
    """The largest difference between the curves of owner.path in the file and the data, read at every step time
    (between frames too), with whatever modifiers the curves carry. inf: a curve is missing. Arguments as bake().
    A curve that bake() wrote with every=1 differs by what single precision loses, far inside tolerance()."""
    return float(_differences(owner, path, values, rate, index, first_frame, fps, t0, frames_before, frames)[0].max())


# ------------------------------------------------------------------ the contract block
def block(raw, shots, handle=0):
    """The block `data` of a contract, checked and in one form; a ValueError says in one sentence what is wrong.
    raw: what the lead wrote (or this function's own result: it comes back unchanged). shots: the contract's shots in
    order, each a dict with `id`, `frames` and what the lead wrote under `data`. Returns (block, {shot id: led?}).

      program    "simulate.py": the one name the program that writes the data may have (default; nothing else is taken)
      rate       steps per second of the data
      what       one paragraph: what is simulated and what it drives
      channels   a list of {name, kind, what, ...}:
                   kind `pose`   location and rotation of `to`; the channel is (N, 6) or (N, 7), see pose_parts()
                   kind `value`  one animated property: `path` from `to`, e.g. "rotation_euler" with "index": 1,
                                 "data.lens", "data.energy", "data.shape_keys.key_blocks[\\"open\\"].value",
                                 "modifiers[\\"Nodes\\"][\\"Socket_2\\"]"; the channel is (N,) with `index` or for a
                                 single number, (N, k) for the first k components or for the list `index`
                   kind `free`   bound to nothing in the scene: for sound, for proofs, for other programs
                 `to` names an object; "materials:Glass", "worlds:Sky", "lights:Key" name another datablock (then
                 `path` starts there, e.g. "node_tree.nodes[\\"Mix\\"].inputs[0].default_value"); with
                 "bone": "arm.L" the channel drives that pose bone of the armature `to`.
      events     the kinds of events the program writes, with what each means (text for people)
      no_noise   true (default): nothing bound, nothing that carries it, and the camera may be shaken by noise;
                 "bound": the same without the camera (a hand-held camera that watches the experiment); false: no rule
      handle     frames beyond both ends of the led shots that the data must cover (the scheduler sets it)
      rides      what must move with the data without being bound itself, the camera first of all: a list of
                 {"object": a name, or "camera" (the camera of the shot), "on": a pose channel (or the object one
                 drives), "offset": [x, y, z, rx, ry, rz] with "within": [metres, degrees] (optional: where it
                 sits on what it rides, and how far from there a shot may place it), "shots": [ids] (optional)}.
                 The lock holds each to it: it hangs on what the channel drives by plain parenting, nothing of
                 its own moves it, and the file shows it where the data puts it. Absent: the cameras the lead's
                 rig hung on a bound thing ride it (note_rides); an empty list: nothing rides.
    A shot is led by the data when its entry says "data": true; where no shot says so, every shot is. All shots
    share one clock (see the head of this file), so a motion goes on across a cut."""
    if not isinstance(raw, dict):
        raise ValueError('the contract has no block "data" (an object with "rate" and "channels")')
    if not isinstance(raw.get('channels'), list) or not raw['channels']:
        raise ValueError('data.channels must be a list with at least one channel')
    try:
        rate = float(raw.get('rate'))
    except (TypeError, ValueError):
        rate = 0.0
    if isinstance(raw.get('rate'), bool) or not 1.0 <= rate <= 1e5:
        raise ValueError('data.rate must be the steps per second of the data, a number from 1 to 100000; got %r' % (raw.get('rate'),))
    if raw.get('program', PROGRAM) != PROGRAM:
        raise ValueError('data.program must be "%s" (the kit has modules named sim.py, channels.py, build.py ...: a program '
                         'of such a name would be loaded in their place); got %r' % (PROGRAM, raw.get('program')))
    out, seen, bound = [], set(), set()
    for n, c in enumerate(raw['channels']):
        if not isinstance(c, dict) or not isinstance(c.get('name'), str) or not NAME.fullmatch(c['name']):
            raise ValueError('data.channels[%d].name must be a letter, then letters, digits or _ (at most 32); got %r' % (
                n, c.get('name') if isinstance(c, dict) else c))
        name, kind = str(c['name']), c.get('kind')
        if name in seen:
            raise ValueError('data.channels: two channels are named %s' % name)
        if kind not in KINDS:
            raise ValueError('data.channels[%d] (%s): kind is one of %s; got %r' % (n, name, ', '.join(KINDS), kind))
        seen.add(name)
        e = dict(name=name, kind=kind, what=str(c.get('what', '')))
        if kind != 'free':
            if not isinstance(c.get('to'), str) or not c['to'].strip():
                raise ValueError('data.channels[%d] (%s, %s) needs "to": the name of the object it drives' % (n, name, kind))
            e['to'] = c['to'].strip()
            if c.get('bone'):
                e['bone'] = str(c['bone'])
        if kind == 'value':
            if not isinstance(c.get('path'), str) or not c['path'].strip():
                raise ValueError('data.channels[%d] (%s, value) needs "path": the property it drives, e.g. "rotation_euler" with "index": 1' % (n, name))
            e['path'], i = c['path'].strip(), c.get('index')
            if i is not None:
                ok = (isinstance(i, int) and not isinstance(i, bool) and i >= 0) or (
                    isinstance(i, list) and i and all(isinstance(k, int) and not isinstance(k, bool) and k >= 0 for k in i) and len(set(i)) == len(i))
                if not ok:
                    raise ValueError('data.channels[%d] (%s): index is a component number or a list of different ones; got %r' % (n, name, i))
                e['index'] = i
        if kind != 'free':
            paths = ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle') if kind == 'pose' else (e['path'],)
            components = e.get('index', 0) if kind == 'value' else None
            for path in paths:
                for j in components if isinstance(components, list) else [components]:
                    key = (e['to'], e.get('bone'), path)
                    if any(k == key and (i is None or j is None or i == j) for k, i in bound):
                        raise ValueError('data.channels[%d] (%s) drives what another channel drives already (%s)' % (n, name, e['to']))
                    bound.add((key, j))
        out.append(e)
    noise = raw.get('no_noise', True)
    if type(noise) is not bool and noise != 'bound':
        raise ValueError('data.no_noise is true, false or "bound"; got %r' % (noise,))
    ev = raw.get('events') or []
    if not isinstance(ev, (list, str)):
        raise ValueError('data.events must be text or a list of texts')
    try:
        handle = max(0, int(raw.get('handle', handle) or 0))
    except (TypeError, ValueError):
        raise ValueError('data.handle is a number of frames; got %r' % (raw.get('handle'),))
    blk = dict(program=PROGRAM, rate=rate, what=str(raw.get('what', '')), channels=out,
               events=[str(x) for x in ([ev] if isinstance(ev, str) else ev) if str(x).strip()], no_noise=noise, handle=handle)
    if raw.get('rides') is not None:                # what moves with the data without being bound itself: the camera first of all
        if not isinstance(raw['rides'], list):
            raise ValueError('data.rides is a list of {"object": name or "camera", "on": a pose channel}; got %r' % (raw['rides'],))
        poses = {c['name'] for c in out if c['kind'] == 'pose'}
        by_to = {c['to']: c['name'] for c in out if c['kind'] == 'pose' and not c.get('bone')}
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and np.isfinite(v)
        blk['rides'] = []
        for n, r in enumerate(raw['rides']):
            if not isinstance(r, dict) or not isinstance(r.get('object'), str) or not r['object'].strip() or not isinstance(r.get('on'), str):
                raise ValueError('data.rides[%d] needs "object" (an object of the file, or "camera": the camera of the shot) and "on" '
                                 '(the pose channel it rides); got %r' % (n, r))
            on = r['on'] if r['on'] in poses else by_to.get(r['on'])
            if on is None:
                raise ValueError('data.rides[%d]: "on" names a pose channel of the block, or the object one drives; got %r' % (n, r['on']))
            e = dict(object=r['object'].strip(), on=on)
            if r.get('offset') is not None:
                lim = r.get('within', [0.001, 0.1])
                if not (isinstance(r['offset'], list) and len(r['offset']) == 6 and all(num(v) for v in r['offset'])):
                    raise ValueError('data.rides[%d].offset is x y z (metres) and three Euler angles XYZ (radians) in the frame of what it rides; got %r' % (n, r['offset']))
                if not (isinstance(lim, list) and len(lim) == 2 and all(num(v) and v >= 0 for v in lim)):
                    raise ValueError('data.rides[%d].within is [metres, degrees]: how far from the offset a shot may place it; got %r' % (n, lim))
                e.update(offset=[float(v) for v in r['offset']], within=[float(v) for v in lim])
            elif r.get('within') is not None:
                raise ValueError('data.rides[%d]: "within" needs an "offset" to be within' % n)
            if r.get('shots') is not None:
                if not (isinstance(r['shots'], list) and r['shots'] and all(isinstance(x, str) for x in r['shots'])):
                    raise ValueError('data.rides[%d].shots is a list of shot ids; got %r' % (n, r['shots']))
                e['shots'] = [str(x) for x in r['shots']]
            blk['rides'].append(e)
    for s in shots:
        if s.get('data') is not None and type(s['data']) is not bool:
            raise ValueError('shot %s: "data" is true (this shot is led by the data) or absent; got %r' % (s.get('id'), s.get('data')))
    named = any(s.get('data') is True for s in shots)
    return blk, {s['id']: bool(s.get('data') is True or not named) for s in shots}


def cover(shots, handle=0, fps=24):
    """The stretch of the scene's clock the data must cover, (first second, last second): the led shots, the handle
    the farm may add at both ends, and MARGIN frame more at each side for the shutter. shots: dicts with `frames`
    and `data` (led?), in the contract's order."""
    before, led = 0, []
    for s in shots:
        if s.get('data'):
            led.append((before, before + int(s['frames'])))
        before += int(s['frames'])
    if not led:
        raise ValueError('no shot of the contract is led by the data')
    return (led[0][0] - handle - MARGIN) / float(fps), (led[-1][1] + handle + MARGIN) / float(fps)


def _contract(out):
    """The block and the shots of OUT/contracts.json in one form: (block, [dict(id, frames, data: led?)], fps)."""
    with open(os.path.join(str(out), 'contracts.json')) as f:
        con = json.load(f)
    if not isinstance(con, dict) or not isinstance(con.get('shots'), list) or not con['shots']:
        raise ValueError('contracts.json has no list "shots"')
    blk, led = block(con.get('data'), con['shots'])
    return blk, [dict(id=s['id'], frames=int(s['frames']), data=led[s['id']]) for s in con['shots']], float(con.get('fps', 24))


def plan(out):
    """What a simulation program needs to know of the contract beside it (`out`: the folder of contracts.json):
    dict(rate, fps, frames: of all shots together, handle, t0: the second of the first step, seconds: from the first
    step to the last, steps, covers [first second, last second], shots [dict(id, frames, before, led)]). Run from
    t0 for `seconds` and the data covers every moment the farm can render, the shutter of its outermost frames
    included. Second 0 is the start of frame 1 of the first shot; a shot's frame f is second (before + f - 1) / fps."""
    blk, shots, fps = _contract(out)
    a, b = cover(shots, blk['handle'], fps)
    k0, k1 = int(np.floor(a * blk['rate'] + 1e-9)), int(np.ceil(b * blk['rate'] - 1e-9))
    rows, before = [], 0
    for s in shots:
        rows.append(dict(id=s['id'], frames=s['frames'], before=before, led=bool(s['data'])))
        before += s['frames']
    return dict(rate=blk['rate'], fps=fps, frames=before, handle=blk['handle'], t0=k0 / blk['rate'], seconds=(k1 - k0) / blk['rate'],
                steps=k1 - k0 + 1, covers=[a, b], shots=rows)


def shot(out, sid):
    """Where one shot lies on the scene's clock, for a module that reads the data for its own part (`out`: the
    folder of contracts.json): dict(id, frames, before, led, fps, handle). `before` is what D.frame() and bake()
    take as frames_before; an event at second t happens at the shot's frame t * fps - before + 1."""
    P = plan(out)
    for row in P['shots']:
        if row['id'].upper() == str(sid).upper():
            return dict(row, fps=P['fps'], handle=P['handle'])
    raise ValueError('contracts.json has no shot %s' % sid)


def verify(D, blk, shots, fps=24):
    """What is wrong with a data folder for this contract: a list of plain sentences, empty when it can be used.
    blk, shots: as block() gives them (shots with `data`: led?). Checked: the rate, every channel of the block is
    there with the shape of its kind, every number is finite, the files are those META.json names, the program's
    name, the events, and that the data covers the led shots with handle and margin (cover)."""
    bad = []
    if abs(D.rate - blk['rate']) > 1e-9 * blk['rate']:
        bad.append('the data has %g steps per second, the contract says %g' % (D.rate, blk['rate']))
    for c in blk['channels']:
        if c['name'] not in D:
            bad.append('channel %s of the contract is not in the data' % c['name'])
            continue
        a = D[c['name']]
        if not np.isfinite(a).all():
            bad.append('channel %s has values that are not numbers' % c['name'])
        if c['kind'] == 'pose' and (a.ndim != 2 or a.shape[1] not in (6, 7)):
            bad.append('channel %s is a pose and must be (N, 6) or (N, 7); it is %s' % (c['name'], list(a.shape)))
        if c['kind'] == 'value':
            i = c.get('index')
            want = len(i) if isinstance(i, list) else 1 if i is not None else None
            have = 1 if a.ndim == 1 else a.shape[1]
            if want is not None and have != want:
                bad.append('channel %s drives %d component(s) and must have as many columns; it is %s' % (c['name'], want, list(a.shape)))
    if not D.intact():
        bad.append('META.json does not name the digests of the files beside it (write the folder with channels.save)')
    try:                                             # nothing a program leaves in the folder is dropped silently
        names(D.folder, strict=True)
        extras(D.folder)
    except ValueError as e:
        bad.append(str(e))
    frames = sum(int(s['frames']) for s in shots)
    for key, want in dict(fps=fps, frames=frames, rate=D.rate, t0=D.t0, steps=D.n, events=len(D.events())).items():
        if D.meta.get(key) != want:
            bad.append('META.json %s is %r, expected %r' % (key, D.meta.get(key), want))
    if type(D.meta.get('provisional')) is not bool:
        bad.append('META.json needs a boolean provisional flag')
    if D.meta.get('program') != PROGRAM:
        bad.append('META.json names the program %r; it must be %s' % (D.meta.get('program'), PROGRAM))
    last = None
    for e in D.events():
        if not isinstance(e, dict) or not isinstance(e.get('t'), (int, float)) or not isinstance(e.get('kind'), str) or (last is not None and e['t'] < last):
            bad.append('events.jsonl: every event needs "t" and "kind", in order of time; see %r' % (e,))
            break
        last = e['t']
    a, b = cover(shots, int(blk.get('handle') or 0), fps)
    if not D.covers(a, b):
        bad.append('the data must cover %.4f s to %.4f s (the led shots%s and one frame more at each end, for the shutter); it covers %.4f s to %.4f s' % (
            a, b, ', %d frames of handle' % blk['handle'] if blk.get('handle') else '', D.t0, D.end))
    return bad


# ------------------------------------------------------------------ binding a shot (Blender)
def _split(path):
    """A path from an object as (path of the thing that owns the property, the property, a component or None)."""
    m = re.fullmatch(r'(.*[^\]"\'])\[(\d+)\]', path)
    index = None
    if m:                                            # "location[2]": a component written into the path
        path, index = m.group(1), int(m.group(2))
    if path.endswith(('"]', "']")):                  # a custom property: modifiers["Nodes"]["Socket_2"]
        i = path.rfind('[')
        return path[:i].rstrip('.'), path[i:], index
    i = path.rfind('.')
    if i > path.rfind(']'):
        return path[:i], path[i + 1:], index
    return '', path, index


def target(ch):
    """The thing in the open file that a channel of the contract drives: (owner, property or None for a pose,
    components or None). A LookupError says what is not there."""
    import bpy
    to = ch['to']
    if ':' in to:
        kind, name = to.split(':', 1)
        coll = getattr(bpy.data, kind, None)
        idb = coll.get(name) if hasattr(coll, 'get') else None
    else:
        idb = bpy.data.objects.get(to)
    if idb is None:
        raise LookupError('%s: nothing of that name in the file' % to)
    owner = idb
    if ch.get('bone'):
        owner = idb.pose.bones.get(ch['bone']) if getattr(idb, 'pose', None) else None
        if owner is None:
            raise LookupError('%s has no pose bone %s' % (to, ch['bone']))
    if ch['kind'] == 'pose':
        if not hasattr(owner, 'rotation_mode'):
            raise LookupError('%s has no location and rotation: a pose drives an object or a bone' % to)
        return owner, None, None
    head, prop, index = _split(ch['path'])
    try:
        owner = owner.path_resolve(head) if head else owner
        owner.path_resolve(prop)
    except (ValueError, AttributeError, TypeError) as e:
        raise LookupError('%s has no %s (%s)' % (to, ch['path'], str(e)[:80]))
    return owner, prop, ch.get('index', index)


def _mapping(con, sid):
    """How one shot lies on the scene's clock: None where the shot is not led by the data."""
    import bpy
    before, shot = 0, None
    for s in con['shots']:
        if str(s['id']).upper() == str(sid).upper():
            shot = s
            break
        before += int(s['frames'])
    if shot is None:
        raise ValueError('data: no shot %s in the contract' % sid)
    if not block(con['data'], con['shots'])[1][shot['id']]:
        return None
    r = bpy.context.scene.render
    h, n = int(con['data'].get('handle') or 0), int(shot['frames'])
    return dict(fps=r.fps / r.fps_base, before=before, handle=h, frames=n, window=(1 - h - MARGIN, n + h + MARGIN))


def _parts(ch, D, owner, prop, index):
    """A channel as the pieces it is keyed and read back in: [(owner, path, values, index)]. Changes nothing."""
    if ch['kind'] == 'pose':
        loc, rot = pose_parts(D[ch['name']])
        return [(owner, 'location', loc, None), (owner, 'rotation_quaternion' if rot.shape[1] == 4 else 'rotation_euler', rot, None)]
    return [(owner, prop, D[ch['name']], index)]


def _hangs(owner):
    """The rendered things whose place follows from this owner by parenting or by an armature: what the renderer
    samples inside the shutter when the owner moves. Empty for a property that is not a place (a lens, a node)."""
    import bpy
    idb = owner.id_data
    if isinstance(idb, bpy.types.Key):
        return [o for o in bpy.data.objects if getattr(o.data, 'shape_keys', None) == idb and not o.hide_render]
    if not isinstance(idb, bpy.types.Object):
        return []
    obs = [idb] + list(idb.children_recursive)
    if owner != idb:                                 # a pose bone: what the armature deforms
        obs += [o for o in bpy.data.objects if any(m.type == 'ARMATURE' and m.object == idb for m in o.modifiers)]
    cam = bpy.context.scene.camera
    return [o for o in dict.fromkeys(obs) if (o.type in GEOMETRY and not o.hide_render) or o == cam]


def _steps(o):
    return int(o.cycles.motion_steps) if o.cycles.use_motion_blur else 0


def exposure(values, rate, t0, frames, fps=24.0, frames_before=0, shutter=0.5, position='CENTER'):
    """What it takes to see a channel inside the exposures of these frames of a shot. The renderer samples a thing
    at 2 ** steps + 1 moments of the shutter interval and joins them by straight pieces; this returns the smallest
    `steps` (1 to MAX_STEPS; MAX_STEPS + 1: not even that) for which the pieces stay within SHARE of what the channel
    travels in the interval (travel under FLOOR of its range over these frames is not looked at), the frame that
    needs it, and the frames that need more than one step. numpy only: dict(steps, frame, busy)."""
    v = np.asarray(values, dtype=np.float64).reshape(len(values), -1)
    f = np.asarray(frames, dtype=np.float64)
    if not shutter:
        return dict(steps=1, frame=float(f[0]), busy=[])
    lo = dict(CENTER=-0.5, START=0.0, END=-1.0).get(position, -0.5) * shutter
    first = (frames_before + f + lo - 1.0) / float(fps)
    duration = shutter / float(fps)
    width = duration * rate
    n = int(np.ceil(width)) + 2
    # The error between two piecewise-linear curves is largest at a knot of
    # either one. At the renderer's own knots the error is zero. Check the
    # simulation knots, including shutter endpoints, in bounded batches.
    begin = max(0, int(np.floor((first.min() - t0) * rate)))
    end = int(np.ceil((first.max() + duration - t0) * rate)) + 1
    span = np.ptp(v[begin:end], axis=0)
    per = np.full(len(f), MAX_STEPS + 1, dtype=int)
    batch = max(1, 250000 // (max(n, 129) * v.shape[1]))
    for start in range(0, len(f), batch):
        left = first[start:start + batch, None]
        row = (left - t0) * rate
        times = np.clip((np.floor(row) + np.arange(n) - row) / width, 0, 1)
        ref = at(v, rate, left + duration * times, t0)
        limit = np.maximum(SHARE * np.ptp(ref, axis=1), FLOOR * span)
        limit += 1e-12 * np.maximum(1, np.max(np.abs(ref), axis=1))
        pending = np.arange(len(row))
        for s in range(1, MAX_STEPS + 1):
            intervals = 1 << s
            grid = np.arange(intervals + 1) / intervals
            knots = at(v, rate, left[pending] + duration * grid, t0)
            k = times[pending] * intervals
            j = np.minimum(k.astype(int), intervals - 1)
            weight = (k - j)[..., None]
            which = np.arange(len(pending))[:, None]
            approx = knots[which, j] * (1 - weight) + knots[which, j+1] * weight
            ok = (np.abs(ref[pending] - approx).max(axis=1) <= limit[pending]).all(axis=1)
            per[start + pending[ok]] = s
            pending = pending[~ok]
            if not len(pending):
                break
    return dict(steps=int(per.max()), frame=float(f[int(np.argmax(per))]), busy=[float(x) for x in f[per > 1]])


def _shutter_state():
    import bpy
    sc = bpy.context.scene
    opt = sc.render if hasattr(sc.render, 'motion_blur_position') else sc.cycles
    return dict(on=bool(sc.render.use_motion_blur) and sc.render.motion_blur_shutter > 0, shutter=float(sc.render.motion_blur_shutter),
                position=str(opt.motion_blur_position))


def _exposed(ch, D, m, owner, prop, index):
    """exposure() of one bound channel over the frames of a shot and its handle, by the shutter the file has."""
    st = _shutter_state()
    frames = np.arange(1 - m['handle'], m['frames'] + m['handle'] + 1)
    parts = []
    for _, path, values, _ in _parts(ch, D, owner, prop, index):
        cols = np.asarray(values, dtype=np.float64).reshape(D.n, -1)
        parts.append(cols)
        if path == 'rotation_euler':
            # A line in angle space can trace a full circle in one exposure.
            parts.extend([np.cos(cols), np.sin(cols)])
    cols = np.hstack(parts)
    return exposure(cols, D.rate, D.t0, frames, m['fps'], m['before'], st['shutter'], st['position'])


def bind_shot(con, sid, folder, before=None):
    """What build.py does for a shot of a scene whose contract has `data`: key every bound channel from the data
    folder onto the open scene, for the shot's frames, its handle and MARGIN frame more. Called twice: after
    base.setup_shot(), so that the shot's own module sees the motion (before=None), and at the end of the set-up
    with the first call's result (before=...): it binds what was not there the first time and gives the renderer
    the motion steps a fast channel needs (never fewer than an object has). A bound curve that a module changed in
    between is left as it is: the lock reports it. Returns a dict for the build report; nothing is raised."""
    import bpy
    rep = before or dict(led=False, bound={}, waiting={}, errors={})
    try:
        m = _mapping(con, sid)
        rep['led'] = m is not None
        if m is None:
            return rep
        D = load(folder)
        rep.update(frames_before=m['before'], rate=D.rate, provisional=bool(D.meta.get('provisional')),
                   pin=pinmap(os.path.dirname(os.path.abspath(str(folder)))))
        rep['waiting'] = {}
        for ch in con['data']['channels']:
            if ch['kind'] == 'free' or ch['name'] in rep['bound']:
                continue
            try:
                owner, prop, index = target(ch)
                if ch['kind'] == 'pose':
                    owner.rotation_mode = 'QUATERNION' if D[ch['name']].shape[1] == 7 else 'XYZ'
                got = [bake(o, path, values, D.rate, idx, 1, m['fps'], D.t0, 1, m['before'], m['window'])
                       for o, path, values, idx in _parts(ch, D, owner, prop, index)]
                rep['bound'][ch['name']] = dict(to=ch['to'], keys=got[0]['keys'], frames=got[0]['frames'])
                rep['errors'].pop(ch['name'], None)
            except LookupError as e:
                rep['waiting'][ch['name']] = str(e)
            except Exception as e:
                rep['errors'][ch['name']] = '%s: %s' % (type(e).__name__, str(e)[:300])
        sc = bpy.context.scene
        if before is not None and _shutter_state()['on']:
            rep['steps'] = {}
            for ch in con['data']['channels']:
                if ch['name'] in rep['bound']:
                    owner, prop, index = target(ch)
                    hang = _hangs(owner)
                    need = min(MAX_STEPS, _exposed(ch, D, m, owner, prop, index)['steps']) if hang else 1
                    raised = [o.name for o in hang if o.cycles.use_motion_blur and o.cycles.motion_steps < need]
                    for o in hang:
                        if o.name in raised:
                            o.cycles.motion_steps = need
                    if need > 1:
                        rep['steps'][ch['name']] = dict(steps=need, raised=raised)
        if before is None:
            note_rides(con, sid)                         # before the shot's module: what the rig hung on the data
        if before is not None:                           # said at every build, so that nobody learns it only from the lock
            rep['noise'] = _noisy(con['data'], [target(ch)[0] for ch in con['data']['channels'] if ch['name'] in rep['bound']])
            chs = {c['name']: c for c in con['data']['channels'] if c['kind'] != 'free'}
            rep['rides'] = [w for r in _rides_of(con['data'], sid, sc) for w in _ride(r, sc, chs)[1]]
        sc.frame_set(sc.frame_current, subframe=sc.frame_subframe)      # the scene stands where the data puts it
    except Exception as e:
        rep['errors']['data'] = '%s: %s' % (type(e).__name__, str(e)[:300])
    say = 'BUILD data %s: %d channel(s) bound%s' % (sid, len(rep['bound']), ' (provisional data)' if rep.get('provisional') else '')
    if before is not None:
        for name, why in sorted(rep['waiting'].items()):
            say += '\nBUILD data: channel %s is NOT bound: %s' % (name, why)
        for name, st in sorted(rep.get('steps', {}).items()):
            say += '\nBUILD data: channel %s turns inside the exposure: motion_steps %d%s' % (
                name, st['steps'], ' (raised on %d object(s))' % len(st['raised']) if st['raised'] else '')
        for why in rep.get('noise', []):
            say += '\nBUILD data: THE LOCK WILL REFUSE THIS SHOT (data_noise_ok): %s' % why
        for why in rep.get('rides', []):
            say += '\nBUILD data: THE LOCK WILL REFUSE THIS SHOT (data_match_ok): %s' % why
    for name, why in sorted(rep['errors'].items()):
        say += '\nBUILD data: %s FAILED: %s' % (name, why)
    if rep['led']:
        print(say)
    return rep


def around(setup_shot, here):
    """build.py's setup_shot with the data bound around it: once right after base.setup_shot(), so that the shot's
    module sees the motion, and once at the end (bind_shot). The scheduler adds the call to the build.py of a
    data-led scene; `here` is the folder of that build.py. The shot's entry of the build report gets `data`."""
    def run(rep, base, sid, with_module):
        try:
            with open(os.path.join(here, 'contracts.json')) as f:
                con = json.load(f)
        except (OSError, ValueError):
            con = {}
        if not isinstance(con, dict) or not con.get('data'):
            return setup_shot(rep, base, sid, with_module)
        folder, first, got = os.path.join(here, 'data'), base.setup_shot, {}

        def early(s):
            first(s)
            got['rep'] = bind_shot(con, sid, folder)
        base.setup_shot = early
        try:
            ok = setup_shot(rep, base, sid, with_module)
        finally:
            base.setup_shot = first
        late = bind_shot(con, sid, folder, before=got.get('rep'))
        if rep.get('shots'):
            rep['shots'][-1]['data'] = late
        return ok
    return run


def told(here, argv=None):
    """After main() of a data-led scene's build.py. A preview of the whole set (--preview without --shot) sets every
    shot up in a process of its own, whose lines go to out/build_<SHOT>.log: what bind_shot said there of the lock
    is said once more here, on the output the caller reads. Every other build has printed it already."""
    argv = sys.argv if argv is None else argv
    if '--preview' not in argv or '--shot' in argv:
        return
    try:
        with open(os.path.join(str(here), 'preview', 'build_report.json')) as f:
            shots = json.load(f).get('shots') or []
    except (OSError, ValueError, AttributeError):
        return
    for e in shots:
        d = e.get('data') if isinstance(e, dict) else None
        if not isinstance(d, dict) or not d.get('led'):
            continue
        for name, why in sorted((d.get('waiting') or {}).items()):
            print('BUILD data %s: channel %s is NOT bound: %s' % (e.get('id'), name, why))
        for why in d.get('noise') or []:
            print('BUILD data %s: THE LOCK WILL REFUSE THIS SHOT (data_noise_ok): %s' % (e.get('id'), why))
        for why in d.get('rides') or []:
            print('BUILD data %s: THE LOCK WILL REFUSE THIS SHOT (data_match_ok): %s' % (e.get('id'), why))
        for name, why in sorted((d.get('errors') or {}).items()):
            print('BUILD data %s: %s FAILED: %s' % (e.get('id'), name, why))


# ------------------------------------------------------------------ the rules of the lock (Blender)
def _shaken(idb):
    """Why a datablock counts as shaken by noise: plain reasons, none when it is not."""
    out = []
    try:
        if any(k in idb.keys() for k in MARKS):
            out.append('%s carries a tremble (kit/tremble.py)' % idb.name)
    except (AttributeError, TypeError):
        pass
    for fc in _bag(idb) or []:
        if any(mod.type == 'NOISE' and not mod.mute for mod in fc.modifiers):
            out.append('%s: a noise modifier on %s[%d]' % (idb.name, fc.data_path, fc.array_index))
    return out


def _carriers(ob):
    """An object, what carries it (its parents), and the data of each: what moves it."""
    out = []
    while ob is not None:
        out.append(ob)
        if getattr(ob, 'data', None) is not None:
            out.append(ob.data)
        ob = ob.parent
    return out


def _noisy(blk, owners):
    """Why the rule data_noise_ok fails on the open file (plain sentences; none when it holds): what the bound
    owners, what carries them and, unless the block leaves it out, the camera carry of noise."""
    import bpy
    rule, cam = blk.get('no_noise', True), bpy.context.scene.camera
    if not rule:
        return []
    watch = _carriers(cam) if cam is not None and rule is True else []
    for owner in owners:
        watch += _carriers(owner.id_data) if isinstance(owner.id_data, bpy.types.Object) else [owner.id_data]
    return [w for idb in dict.fromkeys(watch) for w in _shaken(idb)]


def _key_frames(owner, path):
    """The frames of the keys of the first curve owner.path has (None: it has none)."""
    for i in range(max(1, _width(owner, path))):
        fc = _find(owner, path, i)
        if fc is not None:
            co = np.empty(2 * len(fc.keyframe_points), dtype=np.float32)
            fc.keyframe_points.foreach_get('co', co)
            return co[0::2].astype(np.float64)
    return None


def _inspect(owner, path, values, idx, rate, t0, m, bad):
    """Step-time comparisons alone miss extra knots, interpolation, and overrides of an action."""
    import bpy
    cols, ids, x, a, b = _plan(values, rate, idx, _width(owner, path), 1, m['fps'], t0, m['window'], m['before'])
    times = x[a:b].astype(np.float32)
    idb, full = _full(owner, path)
    ad = idb.animation_data
    if ad and any(fc.data_path == full and fc.array_index in [max(0, i) for i in ids] for fc in ad.drivers):
        bad.append('a driver overrides ' + full)
    if ad and ad.use_nla:
        for track in ad.nla_tracks:
            if track.mute:
                continue
            for strip in track.strips:
                if strip.mute or not strip.action:
                    continue
                slot = getattr(strip, 'action_slot', None)
                curves = strip.action.fcurves if slot is None else [
                    fc for layer in strip.action.layers for part in layer.strips
                    if part.channelbag(slot) for fc in part.channelbag(slot).fcurves]
                if any(fc.data_path == full and fc.array_index in [max(0, i) for i in ids] for fc in curves):
                    bad.append('an NLA strip can override ' + full)
    if path == 'rotation_euler' and owner.rotation_mode in ('QUATERNION', 'AXIS_ANGLE'):
        bad.append('rotation_euler is inactive')
    if path in ('rotation_quaternion', 'rotation_axis_angle') and owner.rotation_mode != path[9:].upper():
        bad.append(path + ' is inactive')
    if isinstance(owner, bpy.types.Object) and path == 'location' and any(owner.delta_location[i] for i in ids):
        bad.append('its delta location offsets the data')
    frames = []
    for c, i in enumerate(ids):
        fc = _find(owner, path, i)
        if fc is None or not fc.keyframe_points:
            frames.append(np.empty(0))
            continue
        points = fc.keyframe_points
        co = np.empty(2 * len(points), dtype=np.float32)
        points.foreach_get('co', co)
        tx, y = co[::2], co[1::2]
        frames.append(tx.astype(np.float64))
        linear = bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items['LINEAR'].value
        interpolation = np.empty(len(points), dtype=np.int32)
        points.foreach_get('interpolation', interpolation)
        if (fc.group and fc.group.mute) or fc.modifiers or np.any(interpolation != linear):
            bad.append(full + ' must play as unmodified linear keys')
        inside = (tx >= times[0]) & (tx <= times[-1])
        expected = np.interp(tx[inside], times, cols[a:b, c])
        if not np.isfinite(co).all() or np.any(np.abs(y[inside] - expected) > allowance(expected)):
            bad.append(full + ' contains keys that are not the data')
    return frames


def _np4(m):
    return np.array([[float(v) for v in row] for row in m], dtype=np.float64)


def _far(A, B):
    """How far two 4x4 placements are apart: (metres, radians), whatever their scale."""
    def parts(M):
        n = np.linalg.norm(M[:3, :3], axis=0)
        return M[:3, 3], M[:3, :3] / np.where(n > 0, n, 1.0)
    (ta, Ra), (tb, Rb) = parts(A), parts(B)
    return float(np.linalg.norm(ta - tb)), float(np.arccos(np.clip((np.trace(Ra.T @ Rb) - 1.0) / 2.0, -1.0, 1.0)))


def _placed(row, scale=(1.0, 1.0, 1.0)):
    """The 4x4 of a pose row (x y z and three Euler angles XYZ, or a quaternion w x y z) with a scale."""
    from mathutils import Euler, Quaternion
    R = (Euler([float(v) for v in row[3:6]], 'XYZ') if len(row) == 6 else Quaternion([float(v) for v in row[3:7]]).normalized()).to_matrix()
    M = np.eye(4)
    M[:3, :3] = _np4(R) @ np.diag([float(v) for v in scale])
    M[:3, 3] = row[:3]
    return M


def _chain(ob, owner):
    """The objects from `ob` up to the one that hangs directly on `owner` (an object or a pose bone), `owner` itself
    left out; None: `ob` does not hang on it."""
    idb, out, o = owner.id_data, [], ob
    while o is not None:
        if o == idb and owner == idb:
            return out
        if owner != idb and o.parent == idb and o.parent_type == 'BONE' and o.parent_bone == owner.name:
            return out + [o]
        out.append(o)
        o = o.parent
    return None


def _own_motion(o):
    """Why an object's own place is not left alone (sentences): a constraint that is switched on, a driver, keys that move it."""
    out, paths = [], ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale', 'delta_')
    held = sorted({c.type for c in o.constraints if not c.mute and c.influence > 0})
    if held:
        out.append('%s carries a constraint (%s)' % (o.name, ', '.join(held)))
    ad = o.animation_data
    if ad and any(fc.data_path.startswith(paths) for fc in ad.drivers):
        out.append('%s has a driver on its place' % o.name)
    moving = set()
    for fc in _bag(o) or []:
        if fc.data_path.startswith(paths) and not fc.mute:
            co = np.zeros(2 * len(fc.keyframe_points), dtype=np.float32)
            fc.keyframe_points.foreach_get('co', co)
            if len(fc.modifiers) or (len(co) and np.ptp(co[1::2]) > 1e-6):
                moving.add(fc.data_path)
    if moving:
        out.append('%s is keyed itself (%s)' % (o.name, ', '.join(sorted(moving))))
    return out


def _carried_by(ob, owners):
    """The pose channel whose owner an object hangs on (or is), nearest first; None."""
    best = None
    for name, owner in owners.items():
        c = _chain(ob, owner)
        if c is not None and (best is None or len(c) < best[0]):
            best = (len(c), name)
    return best[1] if best else None


def note_rides(con, sid=None):
    """Called by the build before a camera module of the set and before a shot's module run: which cameras of the
    rig hang on (or are) something a pose channel drives. Written into the scene (custom property `data_rides`,
    JSON): a camera keeps the carrier it was first seen on, and a camera the rig mounts later (the shot's setup
    comes after the camera module) is added. With `sid` (before the shot's module) the carrier of the shot's
    camera is kept too (`data_ride_<SID>`), so that the shot stays on it under another camera or another name.
    Where the contract has no `rides` of its own the lock holds the shot's camera to these."""
    import bpy
    sc = bpy.context.scene
    if con['data'].get('rides') is not None:
        return
    owners = {}
    for ch in con['data']['channels']:
        if ch['kind'] == 'pose':
            try:
                owners[ch['name']] = target(ch)[0]
            except LookupError:
                pass
    try:                                             # what an earlier call wrote stays, also for a camera taken off since
        got = [r for r in json.loads(sc.get('data_rides') or '[]') if isinstance(r, dict) and isinstance(r.get('on'), str)]
    except (TypeError, ValueError):
        got = []
    known = {r.get('object'): r['on'] for r in got}
    for o in bpy.data.objects:
        if o.type == 'CAMERA' and o.name not in known:
            name = _carried_by(o, owners)
            if name:
                got.append(dict(object=o.name, on=name))
                known[o.name] = name
    sc['data_rides'] = json.dumps(got)
    if sid is not None and sc.camera and sc.camera.name in known:
        sc['data_ride_' + str(sid).upper()] = known[sc.camera.name]


def before_cams(optional, here):
    """build.py's optional() with the riders written down before the camera module of the set runs (note_rides)."""
    def run(rep, key, *a, **kw):
        if key == 'cams':
            try:
                with open(os.path.join(here, 'contracts.json')) as f:
                    con = json.load(f)
                if isinstance(con, dict) and con.get('data'):
                    note_rides(con)
            except Exception as e:
                print('BUILD data: what rides the data could not be written down: %s' % str(e)[:200])
        return optional(rep, key, *a, **kw)
    return run


def _rides_of(blk, sid, sc):
    """The entries of `rides` that hold for this shot in the open file: the contract's own; without one, what
    note_rides wrote down for the camera this shot is seen through."""
    got = blk.get('rides')
    if got is not None:
        return [r for r in got if not r.get('shots') or str(sid).upper() in [str(x).upper() for x in r['shots']]]
    on = sc.get('data_ride_' + str(sid).upper())     # the carrier of this shot's camera before its module ran: a camera
    if isinstance(on, str) and on:                   # renamed or put in its place since has to ride it too
        return [dict(object='camera', on=on)]
    try:
        got = json.loads(sc.get('data_rides') or '[]')
    except (TypeError, ValueError):
        got = []
    cam = sc.camera.name if sc.camera else None
    return [r for r in got if isinstance(r, dict) and r.get('object') == cam and isinstance(r.get('on'), str)]


def _ride(r, sc, chs, measure=None):
    """One entry of `rides` on the open file: (its report, why it does not ride: sentences). Without `measure` only
    how it hangs is looked at (the build says it early); with it (dict D, m, st, busy) the file is played at up to
    RIDE_FRAMES frames and the busiest ones, at the frame and at both ends of its exposure, and two things are
    measured: the rider's place seen from what it rides stays what it was at the first moment (and is the declared
    offset, where there is one), and what it rides is where its channel puts it."""
    import bpy
    ob = sc.camera if r['object'] == 'camera' else bpy.data.objects.get(r['object'])
    e = dict(object=ob.name if ob else r['object'], on=r['on'], ok=False)
    ch = chs.get(r['on'])
    if ob is None or ch is None:
        return e, ['%s is to ride channel %s: %s' % (e['object'], r['on'], 'it is not in the file' if ob is None else 'the block has no such bound channel')]
    try:
        owner = target(ch)[0]
    except LookupError as x:
        return e, ['%s is to ride channel %s, which is bound to nothing: %s' % (ob.name, r['on'], x)]
    chain = _chain(ob, owner)
    if chain is None:
        return e, ['%s does not hang on %s any more (channel %s): it was taken off what the data drives' % (ob.name, ch['to'], r['on'])]
    why = ['%s rides channel %s, but %s: that moves it away from the data' % (ob.name, r['on'], w) for o in chain for w in _own_motion(o)]
    if measure is None or why:
        e['ok'] = not why
        return e, why
    D, m, st = measure['D'], measure['m'], measure['st']
    n = m['frames']
    frames = sorted({int(round(x)) for x in np.linspace(1, n, min(n, RIDE_FRAMES))} | {int(f) for f in list(measure.get('busy') or [])[:4] if 1 <= f <= n})
    lo = dict(CENTER=-0.5, START=0.0, END=-1.0).get(st['position'], -0.5) * st['shutter']
    moments = sorted({float(f + d) for f in frames for d in ((0.0, lo, lo + st['shutter']) if st['on'] else (0.0,))})
    idb, keep = owner.id_data, (sc.frame_current, sc.frame_subframe)
    by_data = owner == idb and (idb.parent is None or idb.parent_type == 'OBJECT') and not measure.get('fine')      # thinned curves: the keys are measured, not the play
    if by_data:
        # Interpolate exactly the rotations that _parts baked, including quaternion sign continuity.
        pose = np.column_stack(pose_parts(D[r['on']]))
    first, worst = None, dict(rel=(0.0, 0.0, None), data=(0.0, 0.0, None))
    try:
        for x in moments:
            f = int(np.floor(x))
            sc.frame_set(f, subframe=float(x - f))
            dg = bpy.context.evaluated_depsgraph_get()
            oe = idb.evaluated_get(dg)
            Wo = _np4(oe.matrix_world) if owner == idb else _np4(oe.matrix_world) @ _np4(oe.pose.bones[owner.name].matrix)
            Wb = _np4(ob.evaluated_get(dg).matrix_world)
            now, slack = dict(rel=np.linalg.inv(Wo) @ Wb), (0.0, 0.0)
            if by_data:
                t = (m['before'] + x - 1.0) / m['fps']
                row = at(pose, D.rate, t, D.t0)
                # Compare the origins directly. Wo @ inverse(expected) rotates the entire
                # journey by the tiny angular rounding error of this subframe.
                expected = _placed(row, oe.scale)
                if idb.parent is not None:
                    expected = _np4(oe.parent.matrix_world) @ _np4(oe.matrix_parent_inverse) @ expected
                now['data'] = Wo
                try:                                 # a file keeps time in single precision: how far the data moves in what that loses
                    late = t + 8.0 * float(np.spacing(np.float32(abs(x) + 1.0))) / m['fps']
                    slack = _far(_placed(row), _placed(at(pose, D.rate, late, D.t0)))
                except Exception:
                    pass
            reach = RIDE_M + 4e-7 * float(max(np.abs(Wo[:3, 3]).max(), np.abs(Wb[:3, 3]).max()))
            if first is None:
                first = now
            for k, M in now.items():                 # in units of what is allowed here: RIDE_M stands for the reach of this moment
                dm, dr = _far(M, expected if k == 'data' else first[k])
                sm, sr = slack if k == 'data' else (0.0, 0.0)
                dm, dr = dm * RIDE_M / (reach + sm), max(0.0, dr - sr)
                if dm > worst[k][0] or dr > worst[k][1]:
                    worst[k] = (max(dm, worst[k][0]), max(dr, worst[k][1]), x)
    except np.linalg.LinAlgError:
        why.append('%s rides channel %s but its place cannot be measured (a scale of zero)' % (ob.name, r['on']))
    finally:
        sc.frame_set(keep[0], subframe=keep[1])
    e.update(frames=len(frames), moments=len(moments), off_m=round(worst['rel'][0], 7), off_rad=round(worst['rel'][1], 7),
             carrier_off_m=round(worst['data'][0], 7) if by_data else None, carrier_off_rad=round(worst['data'][1], 7) if by_data else None)
    if worst['rel'][0] > RIDE_M or worst['rel'][1] > RIDE_RAD:
        why.append('%s does not stay where it sits on %s (channel %s): by frame %g it has moved %.4g m and %.4g rad against it (allowed: %g m, %g rad)'
                   % (ob.name, ch['to'], r['on'], worst['rel'][2], worst['rel'][0], worst['rel'][1], RIDE_M, RIDE_RAD))
    if worst['data'][0] > RIDE_M or worst['data'][1] > RIDE_RAD:
        why.append('%s (channel %s) is not where the data puts it as the file plays: off by %.4g m and %.4g rad at frame %g (allowed: %g m, %g rad)'
                   % (ch['to'], r['on'], worst['data'][0], worst['data'][1], worst['data'][2], RIDE_M, RIDE_RAD))
    if r.get('offset') is not None and first is not None:
        dm, dr = _far(first['rel'], _placed(np.array(r['offset'], dtype=np.float64)))
        lim = r.get('within') or [0.001, 0.1]
        e.update(offset_off_m=round(dm, 6), offset_off_deg=round(float(np.degrees(dr)), 4))
        if dm > lim[0] + RIDE_M or np.degrees(dr) > lim[1] + np.degrees(RIDE_RAD):
            why.append('%s sits %.4g m and %.4g degrees from the place the contract gives it on %s (rides: offset, within %g m and %g degrees)'
                       % (ob.name, dm, np.degrees(dr), ch['to'], lim[0], lim[1]))
    e['ok'] = not why
    return e, why


def lock(con, sid, folder, rules=None):
    """The rules of a data-led shot, measured on the open file (the one the farm will render). Nothing is rendered
    and nothing in the file is changed. A candidate that fails one of them is not eligible.
      data_match_ok      every bound channel's curves are the data: read at every step time of the shot's frames
                         and handle (between frames too), no difference above tolerance(); the bound thing has the
                         rotation mode of its data, no animated delta transform and (a pose) no constraint of its
                         own that is switched on; time is not remapped; and at
                         the first, middle and last frame the bound property holds what the data says as the file
                         plays (a driver, a second layer of animation or a value Blender clamps would show here)
      data_noise_ok      nothing bound, nothing that carries it, and the camera has a noise modifier on a curve or
                         a tremble of kit/tremble.py (the block's no_noise: true; "bound": without the camera;
                         false: not looked at)
      data_sampling_ok   where a channel turns inside an exposure (exposure(): more than one motion step needed)
                         the file has at least SHUTTER_KEYS keys in that shutter interval and every rendered thing
                         that hangs on it has motion blur on with at least that many motion_steps
    `rules` (a dict) gets the three verdicts; the return value is the report for check.json: `pin` (the version of
    the data beside the file, pinmap), per channel what was measured, and `why` (a plain sentence for every failure).
                         and every entry of the block's `rides` (or, without one, every camera the lead's rig
                         hung on a bound thing: note_rides) still hangs on what the data drives, by plain
                         parenting, with nothing of its own that moves it, and is in the file where the data and
                         its fixed offset put it, at frames and inside the exposure (_ride: RIDE_M, RIDE_RAD)
    What this cannot see: motion that reaches a bound thing through a parent or a constraint of another object
    (unless that thing is named in `rides`)."""
    import bpy
    rules = {} if rules is None else rules
    rules.update(dict.fromkeys(RULES, False))
    blk, sc = block(con['data'], con['shots'])[0], bpy.context.scene
    rep = dict(pin=pinmap(os.path.dirname(os.path.abspath(str(folder)))), program=blk['program'], channels={}, why=[])
    m = _mapping(con, sid)
    rep['led'] = m is not None
    if m is None:                                    # a shot of the scene that the data does not lead: nothing to hold it to
        rules.update(dict.fromkeys(RULES, True))
        return rep
    D = load(folder)
    st, noise_rule = _shutter_state(), blk.get('no_noise', True)
    first, last = 1 - m['handle'], m['frames'] + m['handle']
    rep.update(frames_before=m['before'], handle=m['handle'], rate=D.rate, provisional=bool(D.meta.get('provisional')), shutter=st,
               no_noise=noise_rule)
    fine = D.rate / m['fps'] * MIN_GAP > 1.0         # more steps in a frame than a file can key: the curve is thinned
    rep['tolerance'] = ('%g of a component\'s span, at least %g (the data is finer than a file can key)' % (TOL_SPAN, TOL_ABS) if fine else
                        'at every step 4 single-precision steps of the value and 1e-6: 1 micrometre near 0, 0.5 mm at 2 km')
    match, sampling, busiest = [], [], {}
    if abs(m['fps'] - float(con.get('fps', 24))) > 1e-6:
        match.append('the file runs at %g fps, the contract at %g' % (m['fps'], con.get('fps', 24)))
    if sc.render.frame_map_old != sc.render.frame_map_new:
        match.append('the file remaps time (frame_map_old %d, frame_map_new %d): its frames are not the scene\'s clock' % (
            sc.render.frame_map_old, sc.render.frame_map_new))
    if not D.covers((m['before'] + first - 1 - MARGIN) / m['fps'], (m['before'] + last + MARGIN) / m['fps']):
        rep['why'] = match + ['the data (%.4f s to %.4f s) does not cover this shot with its handle and one frame more at each end' % (D.t0, D.end)]
        return rep
    chs, bound = {c['name']: c for c in blk['channels'] if c['kind'] != 'free'}, {}
    for name, ch in chs.items():
        try:
            bound[name] = target(ch)
        except LookupError as e:
            rep['channels'][name] = dict(ok=False, to=ch['to'])
            match.append('channel %s is bound to nothing: %s' % (name, e))
    spots, stand = sorted({1, (1 + m['frames']) // 2, m['frames']}), {}
    keep = (sc.frame_current, sc.frame_subframe)
    for f in spots:                                  # as the file plays: what the bound properties hold at three frames
        sc.frame_set(f)
        for name, (owner, prop, index) in bound.items():
            for o, path, values, idx in _parts(chs[name], D, owner, prop, index):
                cols, idxs, _, _, _ = _plan(values, D.rate, idx, _width(o, path), 1, m['fps'], D.t0, None, m['before'])
                now = o.path_resolve(path)
                now = np.array([float(now)] if idxs == [-1] else [float(now[i]) for i in idxs])
                over = float(np.max(np.abs(now - at(cols, D.rate, (m['before'] + f - 1) / m['fps'], D.t0)) / tolerance(cols)))
                if over > stand.get(name, (0.0, f))[0]:
                    stand[name] = (over, f)
    sc.frame_set(keep[0], subframe=keep[1])
    for name, (owner, prop, index) in bound.items():
        ch, bad, worst, kx = chs[name], [], 0.0, []
        e = dict(to=ch['to'], kind=ch['kind'])
        for o, path, values, idx in _parts(ch, D, owner, prop, index):
            diff, keys, over = _differences(o, path, values, D.rate, idx, 1, m['fps'], D.t0, m['before'], m['window'])
            worst = max(worst, float(np.max(diff / tolerance(values))) if fine else float(np.max(over)))
            e['keys'] = min(keys + [e.get('keys', keys[0])])
            if not np.isfinite(diff).all():
                bad.append('%s has no curve, or the curve is switched off' % path)
            kx.extend(_inspect(o, path, values, idx, D.rate, D.t0, m, bad))
        if ch['kind'] == 'pose':
            quat = D[name].shape[1] == 7
            if owner.rotation_mode != ('QUATERNION' if quat else 'XYZ'):
                bad.append('its rotation mode is %s, the data is %s' % (owner.rotation_mode, 'a quaternion' if quat else 'three Euler angles'))
            deltas = sorted({fc.data_path for fc in (_bag(owner.id_data) or []) if fc.data_path.startswith('delta_')}) if owner == owner.id_data else []
            if deltas:
                bad.append('its delta transform is animated (%s): that moves it away from the data' % ', '.join(deltas))
            held = sorted({c.type for c in getattr(owner, 'constraints', []) if not c.mute and c.influence > 0})
            if held:                                 # the keys are the data's, what is rendered is the constraint's
                bad.append('it carries a constraint (%s): that moves it away from the data' % ', '.join(held))
        if not bad and worst > 1.0:
            bad.append('its curves are not the data: the largest difference is %.3g times what is allowed (%s)' % (worst, rep['tolerance']))
        if not bad and stand.get(name, (0.0, 0))[0] > 1.0:
            bad.append('at frame %d the file does not hold what the data says (a driver, a second layer of animation, a value '
                       'Blender clamps): off by %.3g times the tolerance' % (stand[name][1], stand[name][0]))
        e.update(ok=not bad, worst_over_tolerance=round(worst, 4) if np.isfinite(worst) else None)
        if bad:
            match.append('channel %s (%s): %s' % (name, ch['to'], '; '.join(bad)))
        hang = _hangs(owner)
        if st['on'] and hang:
            ex = _exposed(ch, D, m, owner, prop, index)
            have, need = min(_steps(o) for o in hang), ex['steps']
            if isinstance(owner.id_data, bpy.types.Key) and any(not o.cycles.use_deform_motion for o in hang):
                sampling.append('channel %s drives shape keys with deformation motion disabled' % name)
            if need > MAX_STEPS:
                sampling.append('channel %s turns too fast for the maximum motion_steps' % name)
            elif have == 0 and need == 1 and np.ptp(D[name], axis=0).any():
                sampling.append('channel %s moves with object motion blur disabled' % name)
            e.update(steps_needed=ex['steps'], steps=have, frame=ex['frame'])
            busiest[name] = ex['busy']
            if ex['steps'] > 1:
                lo = dict(CENTER=-0.5, START=0.0, END=-1.0).get(st['position'], -0.5) * st['shutter']
                busy = np.array(ex['busy'])
                inside = np.min([np.searchsorted(x, busy + lo + st['shutter'], 'right') - np.searchsorted(x, busy + lo, 'left')
                                 for x in kx], axis=0)
                e['keys_in_shutter'] = int(inside.min())
                if inside.min() < min(SHUTTER_KEYS, int(D.rate * st['shutter'] / m['fps']) + 1):
                    sampling.append('channel %s turns inside the exposure of frame %g but the file has only %d key(s) in that shutter interval' % (
                        name, busy[int(np.argmin(inside))], int(inside.min())))
                if have < need:
                    low = sorted(o.name for o in hang if _steps(o) < need)
                    sampling.append('channel %s turns inside the exposure of frame %g: the renderer needs motion_steps %d to see it, %s%s has %s' % (
                        name, ex['frame'], need, ', '.join(low[:4]), ' and %d more' % (len(low) - 4) if len(low) > 4 else '',
                        'motion blur off' if have == 0 else have))
        rep['channels'][name] = e
    rep['rides'] = []
    for r in _rides_of(blk, sid, sc):                # what must move with the data without being bound itself: the camera first of all
        e, why = _ride(r, sc, chs, measure=dict(D=D, m=m, st=st, busy=busiest.get(r['on'], []), fine=fine))
        rep['rides'].append(e)
        match += why
    noise = _noisy(blk, [owner for owner, _, _ in bound.values()])
    rep['why'] = match + noise + sampling
    rules.update(data_match_ok=not match, data_noise_ok=not noise, data_sampling_ok=not sampling)
    return rep


# ------------------------------------------------------------------ command line
def check(out='out', say=print):
    """OUT/contracts.json against OUT/data, as a hand-over checks them: the problems, as plain sentences."""
    try:
        blk, shots, fps = _contract(out)
        D = load(os.path.join(out, 'data'))
    except (OSError, ValueError, KeyError, TypeError) as e:
        return [str(e)]
    say('DATA %s: %d steps at %g per second, %.4f s to %.4f s, %d channel(s), %d event(s)%s' % (
        os.path.join(out, 'data'), D.n, D.rate, D.t0, D.end, len(D.names), len(D.events()), ', provisional' if D.meta.get('provisional') else ''))
    return verify(D, blk, shots, fps)


def run_program(program='out/' + PROGRAM, timeout=240, say=print, mb=None):
    """Run a simulation program the way the scheduler does: twice, each time from the folder above OUT, with the old
    data out of the way; the two results must be the same bytes; the result must fit the contract beside the
    program. Writes OUT/data_check.json (ok, problems, deterministic, seconds, provisional, pin: the version that
    was made) and returns it. Where the program fails, the data that was there before is put back."""
    import shutil
    import subprocess
    import time
    out = os.path.dirname(os.path.abspath(program))
    data, old, one = os.path.join(out, 'data'), os.path.join(out, '.data_before'), os.path.join(out, '.data_first')
    res = dict(ok=False, program=os.path.basename(program), problems=[], deterministic=None, seconds=[], provisional=None, pin={})
    for d in (old, one):
        shutil.rmtree(d, ignore_errors=True)
    if os.path.isdir(data):
        os.rename(data, old)
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    env['PYTHONPATH'] = os.path.dirname(os.path.abspath(__file__)) + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    got = []
    inputs = [os.path.join(out, name) for name in (PROGRAM, 'contracts.json')]
    original = {p: digest(p) for p in inputs if os.path.isfile(p)}
    if res['program'] != PROGRAM:
        res['problems'].append('the program must be named %s; this is %s' % (PROGRAM, res['program']))
    for k in (1, 2) if not res['problems'] else ():
        t = time.time()
        try:
            p = subprocess.run([sys.executable, os.path.abspath(program)], cwd=os.path.dirname(out), env=env, timeout=timeout,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            tail, rc = p.stdout[-1500:], p.returncode
        except subprocess.TimeoutExpired:
            tail, rc = '', 'no end after %d s' % timeout
        res['seconds'].append(round(time.time() - t, 1))
        if rc != 0:
            res['problems'].append('run %d of %s failed (%s): %s' % (k, res['program'], rc, tail.strip()[-600:]))
            break
        if any(not os.path.isfile(p) or digest(p) != original.get(p) for p in inputs):
            res['problems'].append('simulate.py changed its program or contracts.json')
            break
        got.append(pinmap(out))
        if any(f not in got[-1] for f in PINNED):
            res['problems'].append('run %d of %s did not write %s' % (k, res['program'], ', '.join('out/' + f for f in PINNED[:3] if f not in got[-1])))
            break
        if k == 1:
            os.rename(data, one)
    if len(got) == 2 and not res['problems']:
        res['deterministic'] = got[0] == got[1]
        if not res['deterministic']:
            res['problems'].append('two runs of %s gave different bytes (%s): something in it depends on the clock, on a random number '
                                   'without a seed, or on the order of a set (numpy.savez puts the time of day into its archive: write extra '
                                   'files with channels.extra)' % (res['program'], ', '.join(sorted(k for k in set(got[0]) | set(got[1]) if got[0].get(k) != got[1].get(k)))))
        res['problems'] += check(out, say)
        res['pin'], res['bytes'] = got[1], size(data)
        if mb and res['bytes'] > float(mb) * (1 << 20):
            res['problems'].append('out/data is %.0f MB; the folder travels to every session of the scene and may be at most %g MB (config sim_data_mb)'
                                   % (res['bytes'] / float(1 << 20), float(mb)))
        try:
            res['provisional'] = bool(load(data).meta.get('provisional'))
        except (OSError, ValueError):
            pass
    shutil.rmtree(one, ignore_errors=True)
    res['ok'] = not res['problems']
    if not res['ok']:                                # restore the old folder on validation failure too
        shutil.rmtree(data, ignore_errors=True)
        if os.path.isdir(old):
            os.rename(old, data)
    shutil.rmtree(old, ignore_errors=True)
    with open(os.path.join(out, 'data_check.json'), 'w') as f:
        f.write(json.dumps(res, indent=1) + '\n')
    for line in res['problems']:
        say('DATA problem: ' + line)
    say('DATA %s: %s' % (res['program'], 'ok, two runs gave the same bytes (%s s each, limit %s s)%s' % (
        res['seconds'][-1], timeout, '; it says provisional' if res['provisional'] else '') if res['ok'] else 'NOT usable'))
    return res


def show(folder='out/data', say=print):
    D = load(folder)
    say('%s: %d steps at %g per second, %.4f s to %.4f s%s%s' % (folder, D.n, D.rate, D.t0, D.end, ', provisional' if D.meta.get('provisional') else '',
                                                                 '' if D.intact() else ', META.json does not match the files'))
    for name in D.names:
        a = D[name].reshape(D.n, -1)
        note = (D.meta.get('channels') or {}).get(name) or {}
        say('  %-16s %-10s min %s max %s  %s %s' % (name, list(D[name].shape), np.round(a.min(axis=0), 4).tolist(), np.round(a.max(axis=0), 4).tolist(),
                                                   note.get('unit', ''), note.get('what', '')))
    kinds = {}
    for e in D.events():
        kinds[e['kind']] = kinds.get(e['kind'], 0) + 1
    say('  events: %s' % (', '.join('%s %d' % kv for kv in sorted(kinds.items())) or 'none'))
    for name, a in sorted(extras(folder).items()):
        say('  extra %-24s %9.1f MB  clock %s%s  %s' % (name, a['bytes'] / float(1 << 20), json.dumps(a.get('clock')), ', fixed' if a.get('fixed') else '', a['what']))
    if os.path.isfile(os.path.join(str(folder), NOTES)):
        say('  %s: the notes of whoever wrote the simulation' % NOTES)


def main(argv):
    cmd, rest = (argv[0] if argv else 'show'), argv[1:]
    if cmd == 'show':
        show(rest[0] if rest else 'out/data')
        return 0
    if cmd == 'check':
        bad = check(rest[0] if rest else 'out')
        for line in bad:
            print('DATA problem: ' + line)
        print('DATA: ' + ('ok' if not bad else 'NOT usable'))
        return 1 if bad else 0
    if cmd == 'run':
        return 0 if run_program(rest[0] if rest else 'out/' + PROGRAM, int(rest[1]) if len(rest) > 1 else 240,
                                mb=float(rest[2]) if len(rest) > 2 else None)['ok'] else 1
    if cmd == 'rules':                               # inside Blender, on a saved shot file: what the lock will say
        import bpy
        out = rest[1] if len(rest) > 1 else os.path.dirname(bpy.data.filepath)
        with open(os.path.join(out, 'contracts.json')) as f:
            con = json.load(f)
        rules = {}
        rep = lock(con, rest[0].upper(), os.path.join(out, 'data'), rules)
        for line in rep['why']:
            print('DATA rule: ' + line)
        print('DATA rules %s: %s' % (rest[0].upper(), ', '.join('%s %s' % (k, 'ok' if v else 'FAILED') for k, v in sorted(rules.items()))))
        return 0 if all(rules.values()) else 1
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]))
