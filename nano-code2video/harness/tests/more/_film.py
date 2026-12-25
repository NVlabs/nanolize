# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Shared by the film tests: a small fake film (scene runs with rendered pictures and sound, as the farm leaves
them), synthetic sound, and the fixtures of archived films in tests/data/films/. Not a test itself."""
import hashlib
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403

import numpy as np  # noqa: E402
import beats as beatlib  # noqa: E402
import master  # noqa: E402
import timeline as timelib  # noqa: E402

DATA = tree / 'tests' / 'data' / 'films'
ARCHIVED = ['ccd', 'elev', 'f3a', 'f3b', 'film1']


def archived(name):
    return json.loads((DATA / (name + '.json')).read_text())


def clips_from(fx):
    """The rendered shots of an archived film as film.clips_of gives them (no pictures: id, frames, offset)."""
    out = []
    for k, sc in enumerate(fx['scenes']):
        offs, off = {}, 0
        for s in sc['shots']:
            offs.setdefault(s['id'], off)
            off += s['frames']
        for gi, g in enumerate(sc['groups']):
            out.append(dict(id='%s.%s' % (chr(65 + k), g['sid']), scene=sc['run'], frames=g['frames'], offset=offs[g['sid']], base=(gi + 1) * 1000))
    return out


def pictures(n, size='256x144'):
    """n small pictures that all differ (a test pattern that moves), as PNG bytes."""
    d = root / 'pics'
    d.mkdir(exist_ok=True)
    subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=%s:r=24' % size, '-frames:v', str(n), str(d / '%04d.png')], check=True)
    return [(d / ('%04d.png' % i)).read_bytes() for i in range(1, n + 1)]


def noise(seconds, level_db=-20.0, seed=1):
    rng = np.random.default_rng(seed)
    return (rng.standard_normal((int(round(seconds * 48000)), 2)) * 32768 * 10 ** (level_db / 20)).astype(np.float32)


def clicks(path, tempo, seconds, first=0.0, loud_from=None, swing=None):
    """A click track: a short tick on every beat, a low thump on the first beat of each bar of four. loud_from:
    the second at which it gets louder and a bass note comes in. swing: a function of the beat number that
    gives its time (music whose tempo is not even). Returns the times of the beats."""
    n = int(seconds * 48000)
    a = np.zeros(n, np.float32)
    t = np.arange(4800) / 48000.0
    tick = np.sin(2 * np.pi * 1500 * t[:1440]) * np.exp(-t[:1440] * 120)
    thump = np.sin(2 * np.pi * 70 * t) * np.exp(-t * 30)
    times, i = [], 0
    while True:
        at = swing(i) if swing else first + i * 60.0 / tempo
        if at >= seconds - .2:
            break
        k = int(round(at * 48000))
        gain = 1.0 if (loud_from is None or at >= loud_from) else .12
        a[k:k + len(tick)] += .5 * gain * tick[:max(0, n - k)]
        if i % 4 == 0:
            a[k:k + len(thump)] += .6 * gain * thump[:max(0, n - k)]
        times.append(at)
        i += 1
    if loud_from is not None:                       # a bass note under the loud part
        k = int(loud_from * 48000)
        a[k:] += .25 * np.sin(2 * np.pi * 55 * np.arange(n - k) / 48000.0)
    master.save_wav(path, np.stack([a, a], axis=1) * 20000)
    return times


def film_run(shots, cfg=None, levels=None, handle=0, prefix=''):
    """A film of len(shots) scenes; shots[i] is the list of the frame counts of scene i's shots. Returns
    (the film module, show, sc). Scene i's ambience is steady noise at levels[i] dB. handle: extra pictures
    rendered before and after every shot. prefix: for the names of the scene runs of a second film in one test."""
    names = [prefix + chr(65 + i) for i in range(len(shots))]
    write(run / 'config.json', dict(dict(scene_runs=names, scene_max_min=1, fable=False), **(cfg or {})))
    f = module('film')
    show = dict(scenes=[{} for _ in names], titles=['scene ' + n for n in names])
    write(run / 'stage/1-show.json', show)
    (run / 'shared').mkdir(exist_ok=True)
    (run / 'shared' / 'BIBLE.md').write_text('A test film.\n')
    pics = pictures(max(sum(s) for s in shots) + 2 * handle * max(len(s) for s in shots) + 4)
    for i, name in enumerate(names, 1):
        d = root / name
        write(d / 'config.json', dict(scene=str(run / ('scenes/%d.md' % i))))
        pin(d)
        total = sum(shots[i - 1])
        write(d / 'hand/contracts.json', dict(shots=[dict(id='S%d' % (j + 1), frames=n, size='wide', title='shot', intent='test') for j, n in enumerate(shots[i - 1])],
                                              resolution=[256, 144]))
        write(d / 'stage/6-farm.json', dict(frames=total))
        write(d / 'stage/7-film.json', dict(frames=total))
        write(d / 'farm/plan.json', dict(groups=[dict(dict(sid='S%d' % (j + 1), frames=n), **(dict(handle=handle) if handle else {})) for j, n in enumerate(shots[i - 1])]))
        (d / 'farm/out').mkdir(exist_ok=True)
        (d / 'farm/closed').touch()
        (d / 'stop.flag').touch()
        p = 0
        for j, n in enumerate(shots[i - 1]):
            for k in range(1 - handle, n + handle + 1):
                fid = (j + 1) * 1000 + k
                (d / 'farm/out' / ('%04d.png' % fid)).write_bytes(pics[p])
                write(d / 'farm/out' / ('%04d.json' % fid), dict(frame=fid, shot='S%d' % (j + 1), f=k, size=[256, 144], sha256=hashlib.sha256(pics[p]).hexdigest()))
                p += 1
        (d / 'sound').mkdir(exist_ok=True)
        master.save_wav(d / 'sound' / 'ambience.wav', noise(total / 24.0, (levels or [-20.0] * len(names))[i - 1], seed=i))
    sc = dict(scenes={n: dict(state='done', ok=True) for n in names})
    return f, show, sc


def pairs_in(path):
    """The sample pairs of a file's sound, decoded."""
    p = subprocess.run([ff, '-v', 'error', '-i', str(path), '-map', '0:a:0', '-f', 's16le', '-ac', '2', '-ar', '48000', '-'], capture_output=True)
    return len(p.stdout) // 4
