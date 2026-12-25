# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sound under a variant that was built with another value of a setting.

A scene whose sound was delivered as tracks (RUN/sound/SOUND.json with `tracks`, each with `file` and, where it
belongs to a value of a setting, `when`) has the bell of a buoy that always sounds, surf that belongs to `weather: storm`
(the film) and gulls that belong to `weather: calm`. The film's mix is bell + surf.

1. `--set weather=calm`: the variant's own mix is made from the stored tracks by the sound package's
   soundcheck.remix into V/sound, it is bell + gulls to the sample, the sound under the variant's film is that
   mix, the record names the tracks and the files of the scene it was made from, and nothing in RUN/sound changed.
   A track of the scene that changes afterwards makes the variant `broken`, as a changed mix does.
2. `--view mesh`: the film's sound, and nothing is said.
3. `--set weather=storm` (the film's own value): the film's sound, and nothing is said.
4. A mix that cannot be made (a track is gone): the film's sound under the variant, and the record and its notes say
   so in capitals; the variant is not lost.
5. A scene whose tracks belong to no setting, and an install without soundcheck.py: the film's sound, with the
   reason in the record.
6. A setting that changes the scene's data: the mix is made for the values, and the record says that the tracks
   are those of the film's data.

The sound package's module is the tree's kit/soundcheck.py when it has one; else a stand-in with the same three
functions (belongs, remix, check), written here."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *  # noqa: E402,F401,F403
import numpy as np  # noqa: E402
import master  # noqa: E402
import variant as V  # noqa: E402


def _no_exit(code=0):
    raise AssertionError('the scheduler gave its run up (os._exit %s)' % code)


os._exit = _no_exit
N, P = 9, master.PER_FRAME

STAND_IN = r'''
import hashlib, json, shutil, wave
from pathlib import Path
import numpy as np
RATE, PER_FRAME = 48000, 2000
def _read(p):
    with wave.open(str(p), 'rb') as w:
        return np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels())
def _write(p, q):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(p), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(np.ascontiguousarray(q, '<i2').tobytes())
def belongs(track, settings):
    w = track.get('when')
    if not isinstance(w, dict) or not w:
        return True
    return all(k in (settings or {}) and settings[k] in (v if isinstance(v, list) else [v]) for k, v in w.items())
def remix(folder, dst, settings):
    folder, dst = Path(folder), Path(dst)
    meta = json.loads((folder / 'SOUND.json').read_text())
    values = dict(meta.get('settings') or {}, **settings)
    part = [t for t in meta['tracks'] if belongs(t, values)]
    if not part:
        raise ValueError('no track of SOUND.json belongs to the settings %s' % json.dumps(values, sort_keys=True))
    try:
        total = sum(float(t.get('gain', 1.0)) * _read(folder / t['file']).astype(float) for t in part)
    except OSError as e:
        raise ValueError('track cannot be read (%s)' % e)
    for t in meta['tracks']:
        (dst / t['file']).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(folder / t['file'], dst / t['file'])
    _write(dst / 'ambience.wav', np.rint(total))
    new = dict(meta, settings=values, remix_of=hashlib.sha256((folder / 'SOUND.json').read_bytes()).hexdigest())
    (dst / 'SOUND.json').write_text(json.dumps(new, indent=1) + '\n')
    return new
def check(out, frames=None, **kw):
    n = len(_read(Path(out) / 'ambience.wav'))
    bad = [] if frames is None or n == frames * PER_FRAME else ['the mix has %d pairs, the picture %d' % (n, frames * PER_FRAME)]
    return dict(ok=not bad, failures=bad)
'''

# ---------------------------------------------------------------- a finished scene, as far as a variant reads it
s = module()
scene(s)
con = lib.read_json(s.HAND / 'contracts.json')
con['settings'] = dict(weather=['storm', 'calm'], gusts=dict(default='light', values=['light', 'strong'], data=True))
for dest in (s.HAND, s.SET):
    write(dest / 'contracts.json', con)
lock = s.lock('S1a', 'S1', [deliver(s)], 'wide')
shutil.copytree(lock / 'inputs', lock / 'attempt')
(lock / 'work').unlink()
(lock / 'work').symlink_to('attempt')
blend = lock / 'work/out/scene_s1.blend'
blend.write_bytes(b'loft' * 400)
(run / 'farm/out').mkdir(parents=True)
write(run / 'farm/plan.json', dict(groups=[dict(sid='S1', blend=str(blend), frames=N, length=N, sha256=V.digest(blend), version='S1a')]))


def save(path, q):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(np.ascontiguousarray(q, '<i2').tobytes())


def ints(path):
    with wave.open(str(path), 'rb') as w:
        return np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()).astype(np.int64)


t = np.arange(N * P) / 48000.0
tone = lambda hz, level: np.repeat(np.rint(level * np.sin(2 * np.pi * hz * t))[:, None], 2, axis=1).astype('<i2')  # noqa: E731
bell, surf, gulls = tone(110, 5000), tone(1900, 3000), tone(330, 2000)
sound = run / 'sound'
TRACKS = [dict(file='stems/01_bell.wav', name='bell', what='the bell of the buoy', kind='continuous', gain=1.0, **{'from': ['sway']}),
          dict(file='stems/02_surf.wav', name='surf', what='surf on the rocks', kind='continuous', gain=1.0, when=dict(weather=['storm']), **{'from': []}),
          dict(file='stems/03_gulls.wav', name='gulls', what='gulls in still air', kind='continuous', gain=1.0, when=dict(weather=['calm']), **{'from': []})]


def scene_sound(tracks=TRACKS, settings=dict(weather='storm', gusts='light')):
    if sound.exists():
        shutil.rmtree(sound)
    for row, q in zip(TRACKS, (bell, surf, gulls)):
        save(sound / row['file'], q)
    save(sound / 'ambience.wav', bell + surf)
    meta = dict(version=1, program='sound.py', mix='ambience.wav', rate=48000, samples=N * P, seconds=N * P / 48000, inputs={}, limiter=None, tracks=tracks)
    if settings is not None:
        meta['settings'] = settings
    write(sound / 'SOUND.json', meta)


def frames(folder, ids, colour):
    folder.mkdir(parents=True, exist_ok=True)
    for i in ids:
        subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=%s:s=256x144' % colour, '-frames:v', '1', str(folder / ('%04d.png' % i))], check=True)


def listing():
    return {str(p.relative_to(sound)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(sound.rglob('*')) if p.is_file()}


def film_of(name, *args, kitdir=None):
    """The variant NAME asked for with these arguments, its frames as a farm would have left them, and its film."""
    ask = V.parse(list(args))[0]
    v, plan, _ = V.create(run, name, ask)
    frames(v / 'farm' / 'out', [1000 + f for f in range(1, N + 1)], '0x2030C0')
    film = V.stage_film(lib, v, plan, {}, kitdir or KIT)
    write(v / 'stage' / '3-film.json', film)
    rec = V.record(v, plan, dict(ask, name=name), film=film)
    return v, plan, film, rec


real = (tree / 'kit' / 'soundcheck.py').is_file()    # the sound package is in this tree: its own module makes the mix
KIT = root / 'soundkit'
KIT.mkdir()
(KIT / 'soundcheck.py').write_text((tree / 'kit' / 'soundcheck.py').read_text() if real else STAND_IN)
print('soundcheck.py:', 'the tree\'s own' if real else 'a stand-in with belongs, remix, check', flush=True)

# ---------------------------------------------------------------- 1. another value: its own mix
scene_sound()
before = listing()
v, plan, film, rec = film_of('calm', '--set', 'weather=calm')
mixed = film['sound']['mixed']
assert mixed['made'] and mixed['settings'] == dict(weather='calm', gusts='light') and mixed['tracks'] == ['stems/01_bell.wav', 'stems/03_gulls.wav'], mixed
assert np.array_equal(ints(v / 'sound' / 'ambience.wav'), bell.astype(np.int64) + gulls) and not np.array_equal(ints(v / 'sound' / 'ambience.wav'), ints(sound / 'ambience.wav'))
assert np.array_equal(master.read_wav(v / 'film' / 'sound.wav'), master.read_wav(v / 'sound' / 'ambience.wav'))      # the sound under the film is that mix
assert mixed['sha256'] == V.digest(v / 'sound' / 'ambience.wav') and lib.read_json(v / 'sound' / 'SOUND.json')['settings']['weather'] == 'calm'
assert film['sound']['ok'] and film['sound']['from'] == mixed['source'] == {'sound/' + n: d for n, d in before.items() if n != 'ambience.wav'}, film['sound']
assert film['files']['film_144p.mp4']['check']['frames'] == N and film['files']['film_144p.mp4']['check']['pairs'] == N * P
assert listing() == before                           # nothing of the scene's sound was touched
if not real:
    assert mixed['check'] == dict(ok=True, failures=[]) and not [x for x in rec['notes'] if x.startswith('sound')], (mixed, rec['notes'])
(v / 'stop.flag').write_text('1')
assert V.left(v)['state'] == 'done', V.left(v)
save(sound / 'stems/03_gulls.wav', gulls // 2)         # a track of the scene was made again: the variant is of the sound before
assert V.left(v)['state'] == 'broken: the sound of the scene is not the sound this film was cut from (sound/stems/03_gulls.wav)', V.left(v)['state']
print('1. a variant with another value has its own mix', flush=True)

# ---------------------------------------------------------------- 2. and 3. nothing to mix
scene_sound()
for name, args in (('mesh', ['--view', 'mesh']), ('storm', ['--set', 'weather=storm'])):
    v, plan, film, rec = film_of(name, *args)
    assert 'mixed' not in film['sound'] and film['sound']['from'] == {'sound/ambience.wav': V.digest(sound / 'ambience.wav')} and not (v / 'sound').exists(), film['sound']
    assert np.array_equal(master.read_wav(v / 'film' / 'sound.wav'), master.read_wav(sound / 'ambience.wav'))
    assert not [x for x in rec['notes'] if x.startswith('sound')], rec['notes']
print('2. 3. a view, and the film\'s own value: the film\'s sound', flush=True)

# ---------------------------------------------------------------- 4. a mix that cannot be made
(sound / 'stems/03_gulls.wav').unlink()
v, plan, film, rec = film_of('nogulls', '--set', 'weather=calm')
mixed = film['sound']['mixed']
assert mixed['made'] is False and mixed['failed'] and "THE SOUND IS THE FILM'S" in mixed['why'] and not (v / 'sound').exists(), mixed
assert np.array_equal(master.read_wav(v / 'film' / 'sound.wav'), master.read_wav(sound / 'ambience.wav')) and film['sound']['ok']
assert [x for x in rec['notes'] if x.startswith('sound: the sound of the scene could not be mixed')] and 'weather' in rec['notes'][-1], rec['notes']
print('4. a mix that cannot be made: the film\'s sound, said', flush=True)

# ---------------------------------------------------------------- 5. no track belongs to a setting; no module
scene_sound(tracks=[{k: x for k, x in row.items() if k != 'when'} for row in TRACKS], settings=None)
v, plan, film, rec = film_of('plain', '--set', 'weather=calm')
assert film['sound']['mixed'] == dict(made=False, why="no track of the scene's sound belongs to a setting: the sound is the film's"), film['sound']
assert film['sound']['from'] == {'sound/ambience.wav': V.digest(sound / 'ambience.wav')} and rec['notes'][-1].startswith('sound: no track'), (film['sound'], rec['notes'])
scene_sound()
if not real:
    empty = root / 'nokit'
    empty.mkdir()
    v, plan, film, rec = film_of('nomodule', '--set', 'weather=calm', kitdir=empty)
    assert film['sound']['mixed']['made'] is False and 'no kit/soundcheck.py' in film['sound']['mixed']['why'], film['sound']
    assert np.array_equal(master.read_wav(v / 'film' / 'sound.wav'), master.read_wav(sound / 'ambience.wav'))
write(sound / 'SOUND.json', dict(version=1, program='sound.py'))       # a sound that was not delivered as tracks: nothing to say
v, plan, film, rec = film_of('old', '--set', 'weather=calm')
assert 'mixed' not in film['sound'] and not [x for x in rec['notes'] if x.startswith('sound')], film['sound']
print('5. nothing to mix from: the film\'s sound, with the reason', flush=True)

# ---------------------------------------------------------------- 6. a setting that changes the data
scene_sound()
v, plan, film, rec = film_of('gusty', '--set', 'gusts=strong')
mixed = film['sound']['mixed']
assert mixed['made'] and mixed['settings'] == dict(weather='storm', gusts='strong') and mixed['tracks'] == ['stems/01_bell.wav', 'stems/02_surf.wav'], mixed
assert 'made for the data of the film' in mixed['data'] and 'gusts' in mixed['data'] and any(x == 'sound: ' + mixed['data'] for x in rec['notes']), (mixed, rec['notes'])
assert np.array_equal(ints(v / 'sound' / 'ambience.wav'), ints(sound / 'ambience.wav'))
print('6. other data: the tracks of the film\'s data, said', flush=True)
print('ok')
