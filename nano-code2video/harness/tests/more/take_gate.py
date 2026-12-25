# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The go-ahead before the farm (config farm_hold), and a scene with long takes from its hand-over to its film.
No model, no Blender, no GPU.

1. take.hold on a run folder made by hand, with the marker written and taken away by gate.py's own functions as the
   scheduler does it:
   - off: the reels of the versions that go on reach RUN/dailies, nothing else happens;
   - on: the scene stops once, in the form of the other gates (WAITING, stage 6-farm, kind FarmHold), with a
     reason that names the reel to watch, the stills of a short shot, the frames and the GPU hours, and with
     exactly two ways on (gate.py --resume, redo.py --from 4-shots); RUN/farm_hold.json says what was asked;
   - after gate.py --resume the farm may open, and a later stop and resume for another reason does not ask again;
   - the go-ahead belongs to what was shown: another winner, another file, stages that ended at another time, or a
     reel in dailies/ that was changed meanwhile, ask again; a marker from before the question, or for another
     selection, is no go-ahead;
   - a question that is open is answered even when the key was switched off meanwhile; a scene whose farm has
     begun is past this point; a solo run is told that it can only be resumed.
2. A whole scene on a CPU with stand-in sessions (_scene.py; _take_plug.py stands in for the lock of a long take):
   two shots of 12 frames, long takes from 12 frames on, farm_hold on. The lead, the authors and the fix sessions
   get the texts of a long take, the lock's command has the reel and its clock the time for it, the judges get
   the sheets (checklist, motion, fix) and the pair picture, the fix session finds the sheets among its proofs.
   The scene stops before the farm (exit code 2), orders no farm (no forecast, no farm folder), and waits with
   the marker; started again without --resume it still waits; after `gate.py RUN --resume` (the real program) it
   renders, with the price of the long take in the farm's plan, and ends well. redo.py --from 6-farm and
   --from 4-shots each make it ask again (the second with new shots, new reels in dailies/ and another selection).
3. The same scene without farm_hold runs through in one go, with its reels in dailies/ and a forecast.
4. A scene without a long take and with farm_hold stops the same way and names the stills to look at.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence  # noqa: E402
import gate  # noqa: E402
import lib  # noqa: E402
import take  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='take_gate-'))
read = lambda p: json.loads(Path(p).read_text())


# ---------------------------------------------------------------- 1. take.hold
class Refused(RuntimeError):
    def __init__(self, reason, resume=()):
        super().__init__(reason)
        self.resume = list(resume)


SHOTS = [dict(id='S1', frames=960), dict(id='S2', frames=96)]
ROWS = [('S1', 960, 40.0, 'timed', 0), ('S2', 96, 30.0, 'measured', 0)]
ON, OFF = dict(farm_hold=True), dict(farm_hold=False)
said = []


def new(name):
    run = root / name
    for d in ('stage', 'hand'):
        (run / d).mkdir(parents=True)
    lib.write_json(run / 'stage/4-shots.json', dict(_end=100.0))
    return run


def version(run, name, reel=True):
    """The lock folder of one version; a long take's has a reel."""
    d = run / 's' / ('lock_' + name) / 'out'
    (d / 'check').mkdir(parents=True)
    (d / 'scene.blend').write_bytes(b'x' * 10)
    (d / 'check/check.json').write_text(json.dumps(dict(shot=name)))
    if reel:
        (d / 'check/reel.json').write_text(json.dumps(dict(reel=name)))
        (d / 'check/reel.mp4').write_bytes(b'the film of ' + name.encode())
    return dict(dir=str(d), version=name, blend=str(d / 'scene.blend'))


def start(run, fx, cfg=ON, hashes=None, mode='team'):
    """One start of the scheduler up to the farm. None when the farm may open; else the marker the scene waits with."""
    now = dict(stage='5b-look')
    try:
        take.hold(run, SHOTS, fx, dict(cfg, mode=mode), Refused, now, lambda: hashes or dict(S1='h1', S2='h2'), lambda: ROWS,
                  lambda *a: said.append(' '.join(map(str, a))), tree)
    except Refused as e:
        assert now['stage'] == '6-farm' and e.only is True
        gate.block(run, now['stage'], e, e.resume, kind=type(e).__name__, **getattr(e, 'marker', {}))
        return gate.waiting(run)
    return None


run = new('off')
fx = dict(shots=dict(S1=version(run, 'S1a'), S2=version(run, 'S2b', reel=False)))
assert start(run, fx, OFF) is None and (run / 'dailies/reel_S1.mp4').read_bytes() == b'the film of S1a'
assert sorted(p.name for p in (run / 'dailies').iterdir()) == ['reel_S1.mp4'] and not (run / take.HOLD).exists() and not take.held(run, OFF)

run = new('on')
fx = dict(shots=dict(S1=version(run, 'S1a'), S2=version(run, 'S2b', reel=False)))
assert take.held(run, ON)                             # from the start of the run: no forecast is written for a farm nobody has said go to
m = start(run, fx)
rec = read(run / take.HOLD)
assert m['state'] == 'WAITING' and m['stage'] == '6-farm' and m['kind'] == 'FarmHold' and m['selection'] == rec['for'] and m['run'] == 'on', m
assert m['reason'] == ('farm_hold: the farm waits for a go-ahead. Watch %s (shot S1, version S1a, 960 frames). Look at the stills in %s (shot S2). '
                       'The farm would render 1056 frames in about 11.5 GPU hours (S1: 40.0 s a frame, timed, S2: 30.0 s a frame, measured).'
                       % (run / 'dailies/reel_S1.mp4', run / 'dailies/5-shot-S2')), m['reason']
assert len(m['resume']) == 2 and 'python3 %s %s --resume' % (tree / 'gate.py', run) in m['resume'][0] and 'to render what was shown' in m['resume'][0], m['resume']
assert 'python3 %s %s --from 4-shots' % (tree / 'redo.py', run) in m['resume'][1] and 'to make the shots again' in m['resume'][1], m['resume']
assert rec['go'] is None and rec['gpu_hours'] == 11.47 and rec['dailies'] == {'reel_S1.mp4': evidence.digest(run / 'dailies/reel_S1.mp4')}, rec
assert [(r['shot'], r['version'], r['frames'], r['blend'], r['reel']) for r in rec['shots']] == [('S1', 'S1a', 960, 'h1', True), ('S2', 'S2b', 96, 'h2', False)], rec['shots']
assert take.held(run, ON) and 'BLOCKED 6-farm: farm_hold: the farm waits' in (run / 'alarm.log').read_text()
# the question stands until it is answered: asked once, whatever starts the scheduler meanwhile
assert start(run, fx)['selection'] == rec['for'] and read(run / take.HOLD)['asked'] == rec['asked']
# a marker from before the question, or for another selection, is no go-ahead
lib.write_json(run / gate.PREVIOUS, dict(kind='FarmHold', selection=rec['for'], at=rec['asked'] - 5))
(run / gate.MARKER).unlink()
assert start(run, fx) is not None and read(run / take.HOLD)['go'] is None
lib.write_json(run / gate.PREVIOUS, dict(kind='FarmHold', selection='another', at=time.time() + 5))
(run / gate.MARKER).unlink()
assert start(run, fx) is not None
lib.write_json(run / gate.PREVIOUS, dict(kind='Refused', selection=rec['for'], at=time.time() + 5))
(run / gate.MARKER).unlink()
assert start(run, fx) is not None and read(run / take.HOLD)['go'] is None
# the go-ahead: gate.py --resume moves the marker away, and the scheduler that starts then goes on
assert gate.resume(run)['kind'] == 'FarmHold' and not (run / gate.MARKER).exists()
assert start(run, fx) is None and not (run / gate.MARKER).exists()
rec = read(run / take.HOLD)
assert rec['go'] and rec['waited_s'] >= 0 and not take.held(run, ON) and any('go-ahead given for this selection' in x for x in said), (rec, said)
# a second resume does not stop again: the scene stops later for another reason and goes on
gate.block(run, '6-farm', 'incomplete farm', ['when the cause is repaired: ...'], kind='Refused')
gate.resume(run)
assert start(run, fx) is None and read(run / take.HOLD)['go'] == rec['go']
assert start(run, fx, OFF) is None
# another winner, another file, the same stages ended again: another selection, and the old go-ahead is worth nothing
for what, kw in (('another winner', dict(fx=dict(shots=dict(fx['shots'], S1=version(run, 'S1b'))))), ('another file', dict(fx=fx, hashes=dict(S1='h9', S2='h2'))),
                 ('made again', dict(fx=fx))):
    if what == 'made again':
        lib.write_json(run / 'stage/4-shots.json', dict(_end=200.0))
    before = read(run / take.HOLD)
    m = start(run, **kw)
    now = read(run / take.HOLD)
    assert m and m['kind'] == 'FarmHold' and now['for'] != before['for'] and now['go'] is None and m['selection'] == now['for'], (what, m)
    assert take.held(run, ON), what
    gate.resume(run)
    assert start(run, **kw) is None and read(run / take.HOLD)['go'], what
assert (run / 'dailies/reel_S1.mp4').read_bytes() == b'the film of S1a'
# a reel in dailies/ that is not the one that was shown: put back, and asked again
run = new('swap')
fx = dict(shots=dict(S1=version(run, 'S1a'), S2=version(run, 'S2b', reel=False)))
first = start(run, fx)
(run / 'dailies/reel_S1.mp4').write_bytes(b'another film')
gate.resume(run)
m = start(run, fx)
assert m and m['reason'].endswith('A reel in dailies/ was not the one of this selection: it has been put back, watch it again.'), m
assert (run / 'dailies/reel_S1.mp4').read_bytes() == b'the film of S1a' and read(run / take.HOLD)['asked'] >= read(run / gate.PREVIOUS)['at']
gate.resume(run)
assert start(run, fx) is None
# a question that is open is answered even when the key was switched off meanwhile; a farm that has begun is past it
run = new('open')
fx = dict(shots=dict(S1=version(run, 'S1a'), S2=version(run, 'S2b', reel=False)))
assert start(run, fx) and start(run, fx, OFF) is not None
gate.resume(run)
assert start(run, fx, OFF) is None and read(run / take.HOLD)['go']
run = new('begun')
fx = dict(shots=dict(S1=version(run, 'S1a'), S2=version(run, 'S2b', reel=False)))
(run / 'farm').mkdir()
(run / 'farm/open').write_text('')
assert start(run, fx) is None and not (run / take.HOLD).exists()
run = new('solo')
fx = dict(shots=dict(S1=version(run, 'S1a'), S2=version(run, 'S2b', reel=False)))
m = start(run, fx, mode='solo')
assert len(m['resume']) == 2 and '--resume' in m['resume'][0] and m['resume'][1].startswith('a solo run has no stage to make the shots again from'), m['resume']
print('take.hold ok', flush=True)


# ---------------------------------------------------------------- 2. a whole scene with long takes that waits before its farm
def scene(run, *args, cfg=None):
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_take_plug.py'), CONFIG=json.dumps(cfg or {}))
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)] + list(args), env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return p.returncode, p.stdout


def program(name, *args):
    p = subprocess.run([sys.executable, '-B', str(tree / name)] + [str(a) for a in args], capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout


def prompt(run, name):
    return (run / 's' / name / 'PROMPT.md').read_text()


def waits(run, out, shots=('S1', 'S2')):
    """The scene has stopped before its farm and has ordered nothing."""
    m, rec = read(run / 'blocked.json'), read(run / take.HOLD)
    assert m['state'] == 'WAITING' and m['stage'] == '6-farm' and m['kind'] == 'FarmHold' and m['selection'] == rec['for'] and rec['go'] is None, (m, out[-2000:])
    assert len(m['resume']) == 2 and 'gate.py' in m['resume'][0] and '--resume' in m['resume'][0] and 'redo.py' in m['resume'][1] and '--from 4-shots' in m['resume'][1], m['resume']
    assert not (run / 'farm').exists() and not (run / 'stage/6-farm.json').exists() and not (run / 'farm_forecast.json').exists(), sorted(p.name for p in run.iterdir())
    assert not (run / 'stop.flag').exists() and not (run / 'failed.flag').exists()
    assert sorted(r['shot'] for r in rec['shots']) == list(shots)
    return m, rec


run = root / 'held'
t0 = time.time()
rc, out = scene(run, cfg=dict(take_from=12, farm_hold=True))
assert rc == 2, out[-4000:]
print('the scene up to its farm: %.0f s' % (time.time() - t0), flush=True)
m, rec = waits(run, out)
con = read(run / 'hand/contracts.json')
assert con['take'] == {'from': 12} and [(s['id'], s['frames']) for s in con['shots']] == [('S1', 12), ('S2', 12)] and all(len(s['events']) == 3 for s in con['shots']), con
fx = read(run / 'stage/5b-look.json')
for sid in ('S1', 'S2'):
    f = fx['shots'][sid]
    assert f['reel']['frames'] == 12
    for c in read(run / 'stage/4-shots.json')['shots'][sid]['candidates']:
        if c['valid']:
            assert c['reel']['frames'] == 12 and (Path(c['dir']) / 'check/reel.json').is_file()
    assert '%s (shot %s, version %s, 12 frames)' % (run / 'dailies' / ('reel_%s.mp4' % sid), sid, f['version']) in m['reason'], m['reason']
    source = Path(f['dir']) / 'check/reel.mp4'
    if f.get('look'):
        name = 'reel_look_' + sid
        movie = run / 's' / name / 'work/out/check/reel.mp4'
        assert movie.is_file() and movie.read_bytes() != source.read_bytes(), 'missing reel of elected finish'
        task = read(run / 'tasks' / (name + '.json'))
        assert task['ro'][0] == str(Path(f['blend']).parent) + ':src' and 'src/' + Path(f['blend']).name in task['cmd']
        assert f['finish_reel'] == evidence.digest(movie)
        source = movie
    assert (run / 'dailies' / ('reel_%s.mp4' % sid)).read_bytes() == source.read_bytes()
    assert rec['dailies']['reel_%s.mp4' % sid] == evidence.digest(source)
assert 'Look at the stills' not in m['reason'] and 'The farm would render 6 frames' in m['reason'], m['reason']       # (the fake scene renders three chosen frames a shot)
# the texts of a long take reached the sessions
assert 'is a **long take**' in prompt(run, 'lead') and 'Plan 2 shots, `S1`, `S2`, ... in film order' in prompt(run, 'lead')
author = prompt(run, 'S1a')
assert '## This shot is a long take' in author and 'camera is checked at 5 places (frames 1, 3, 6, 9, 12)' in author and 'strip of four frames' not in author
fixes = sorted(p.name for p in (run / 's').glob('S?fix'))
assert fixes, sorted(p.name for p in (run / 's').iterdir())[:40]
assert 'This shot is a long take: 12 frames, 0.5 seconds, without a cut.' in prompt(run, fixes[0])
assert 'proof/reel_sheet.jpg' in ' '.join(str(p) for p in (run / 's' / fixes[0]).rglob('reel_sheet.jpg')), 'the fix session did not get the sheet of the reel'
# the lock: the reel in its command, the time for it on its clock
lock = read(run / 'tasks/lock_S1a.json')
assert lock['cmd'].endswith('-P ~/kit/reel.py -- --shot S1 --task >> out/build.log 2>&1') and lock['minutes'] == 16 + 12 + 1, (lock['cmd'], lock['minutes'])
assert read(Path(fx['shots']['S1']['dir']) / 'check/check.json')['take']['mean_s'] == 4.0
# the judges: the sheet for the checklist, the motion judges and the judges of a fix, the pair picture for the pair judges
names = sorted(p.stem for p in (run / 'tasks').glob('*.json'))
mj, pj2, pj1, ck, fj = ([n for n in names if n.startswith(a) and b in n] for a, b in (('mj', '_strip_'), ('pj', '_f2_'), ('pj', '_f1_'), ('ck', '_S'), ('fj', '_strip_')))
assert mj and pj2 and pj1 and ck and fj, (mj, pj2, pj1, ck, fj)
for n in mj + fj:
    text = prompt(run, n)
    assert 'The shot is one long take' in text and 'The shot runs for 12 frames at 24 fps (0.5 seconds).' in text and 'every frame was rendered' in text, (n, text)
    assert 'cannot show whether the motion between two of them is smooth' in text, n
    assert list((run / 's' / n).rglob('LEFT.jpg')) and list((run / 's' / n).rglob('RIGHT.jpg')) and not list((run / 's' / n).rglob('LEFT.png')), n
for n in pj2:
    text = prompt(run, n)
    assert 'Each picture has two parts. On top is the middle frame of the version (frame 6)' in text and 'Under it are small frames of the same version' in text, (n, text)
for n in pj1:
    assert 'two parts' not in prompt(run, n) and 'long take' not in prompt(run, n), n
for n in ck:
    text = prompt(run, n)
    assert 'The fourth picture is a sheet of small frames of the whole of it.' in text and 'frames 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 of 12' in text, (n, text)
    assert list((run / 's' / n).rglob('sheet.jpg')) and not list((run / 's' / n).rglob('strip.png')), n
log = (run / 'sched.log').read_text()
assert 'farm price of the long take S1:' in log and 'the mean of 3 frames timed at the lock (2, 4, 6 s)' in log and 'WAITING at stage 6-farm' in log, log[-2000:]

# started again without a resume: it still waits, and nothing is asked twice
tasks = len(names)
rc, out = scene(run)
assert rc == 2 and 'scene waits' in out and read(run / take.HOLD)['asked'] == rec['asked'] and len(list((run / 'tasks').glob('*.json'))) == tasks, out[-2000:]
# the go-ahead with the real program, then the scheduler as a node of the pool starts it
said = program('gate.py', run, '--resume')
assert 'previous-block.json' in said and not (run / 'blocked.json').exists() and read(run / 'previous-block.json')['kind'] == 'FarmHold', said
rc, out = scene(run)
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists() and not (run / 'failed.flag').exists(), out[-4000:]
go = read(run / take.HOLD)
assert go['go'] and go['for'] == rec['for'] and go['asked'] == rec['asked'] and 'farm_hold: go-ahead given for this selection' in (run / 'sched.log').read_text()
plan = read(run / 'farm/plan.json')
for g in plan['groups']:
    f = fx['shots'][g['sid']]
    assert g['version'] == f['version'] and g['expect_s'] == (1.0 if f.get('look') else 4.0), (g, f.get('look'))     # the mean of 2, 4, 6 s; times 1 / 4 where a finish of 1 s won
assert (run / 'stage/7-film.json').exists() and (run / 'farm_forecast.json').exists() and len(list((run / 'farm/out').glob('*.png'))) == 6
print('the scene waited before its farm, was let go and ended well', flush=True)

# redo.py --from 6-farm: the farm is asked for again; this time the scheduler's own --resume answers
time.sleep(1.1)                                     # (the folder of a redo is named by the second)
program('redo.py', run, '--from', '6-farm')
assert not (run / take.HOLD).exists() and list(run.glob('redo-*/farm_hold.json')) and (run / 'dailies/reel_S1.mp4').exists()
rc, out = scene(run)
assert rc == 2, out[-4000:]
m2, rec2 = waits(run, out)
assert rec2['for'] == rec['for'] and rec2['asked'] > go['go'], 'the same versions, asked again after the redo'
rc, out = scene(run, '--resume')
assert rc == 0 and read(run / take.HOLD)['go'] and (run / 'stage/7-film.json').exists(), out[-4000:]
# redo.py --from 4-shots: the shots are made again; the reels that were shown go away with them, the new ones are shown
time.sleep(1.1)
program('redo.py', run, '--from', '4-shots')
assert not (run / take.HOLD).exists() and not list((run / 'dailies').glob('reel_*.mp4')) and len(list(run.glob('redo-*/dailies/reel_S?.mp4'))) == 2
rc, out = scene(run)
assert rc == 2, out[-4000:]
m3, rec3 = waits(run, out)
assert rec3['for'] != rec['for'] and len(list((run / 'dailies').glob('reel_S?.mp4'))) == 2, 'new shots are another selection'
program('gate.py', run, '--resume')
rc, out = scene(run)
assert rc == 0 and read(run / take.HOLD)['for'] == rec3['for'] and read(run / take.HOLD)['go'], out[-4000:]
print('two redos, each asked again', flush=True)

# ---------------------------------------------------------------- 3. the same scene without farm_hold
run = root / 'free'
rc, out = scene(run, cfg=dict(take_from=12))
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists() and not (run / take.HOLD).exists(), out[-4000:]
assert len(list((run / 'dailies').glob('reel_S?.mp4'))) == 2 and (run / 'farm_forecast.json').exists() and (run / 'stage/7-film.json').exists()
fx = read(run / 'stage/5b-look.json')
assert all(g['expect_s'] == (1.0 if fx['shots'][g['sid']].get('look') else 4.0) for g in read(run / 'farm/plan.json')['groups'])

# ---------------------------------------------------------------- 4. a scene without a long take, with farm_hold
run = root / 'short'
rc, out = scene(run, cfg=dict(farm_hold=True))
assert rc == 2, out[-4000:]
m, rec = waits(run, out)
assert 'take' not in read(run / 'hand/contracts.json') and 'Watch' not in m['reason'] and rec['dailies'] == {}, m['reason']
for sid, f in read(run / 'stage/5b-look.json')['shots'].items():
    folder = '6-look-' if f.get('look') else '6-fix-' if f.get('fixed') else '5-shot-'
    assert str(run / 'dailies' / (folder + sid)) in m['reason'], m['reason']
assert 'long take' not in prompt(run, 'lead') and 'reel' not in read(run / 'tasks/lock_S1a.json')['cmd'] and not list((run / 'dailies').glob('reel_*'))
name, sha = next(iter(rec['stills'].items()))
picture = run / 'dailies' / name
picture.write_bytes(b'another picture')
program('gate.py', run, '--resume')
rc, out = scene(run)
assert rc == 2 and evidence.digest(picture) == sha, out[-2000:]
assert read(run / take.HOLD)['request'] != rec['request']
program('gate.py', run, '--resume')
rc, out = scene(run)
assert rc == 0 and (run / 'stop.flag').exists() and (run / 'stage/7-film.json').exists(), out[-4000:]
print('take_gate ok')
