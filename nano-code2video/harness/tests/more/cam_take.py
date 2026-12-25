# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The exposure of a take filmed by a small camera is one history, however the farm delivers the take.

A take of 48 frames (dark, bright, dark; something moves in every frame) is finished after the farm
(kit/lensfilm run, kit/camlike.py) in one pass: that is the reference. Then the same take is finished
  1. as its chunks of eight frames arrive, in another order, one pass after each arrival: a frame is finished only
     when every frame from the shot's first to it has been metered; the others are held back and said; at the end
     every picture is the reference's, byte for byte;
  2. again after a chunk was rendered a second time (other noise in its frames): the first metering stands, so
     every other frame is the same file and the chunk's own frames keep their exposure;
  3. after a restart: a pass that was stopped half way and is run again, and a pass without the ledger where every
     EXR is still there, give the same files;
  4. with a hole: a later chunk without the one before it is never given another exposure (nothing is finished, the
     pass counts as failed for the scheduler and says why);
  5. through the scheduler's own path (lookfarm.apply with the pass run as the code task it is): the ledger is kept
     beside the EXR frames; extra frames that come after the pass, when the EXR of the shot's first chunk is gone,
     get the exposure of the same history: the same files as in a pass that had everything at once.
A shot without a camera has no ledger and is finished as before.

    python cam_take.py TREE        exit 0 = pass          (Blender's Python: numpy, OpenImageIO; no Blender, no GPU)
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
for p in (tree, tree / 'kit', tree / 'kit' / 'lensfilm'):
    sys.path.insert(0, str(p))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lensfilm as lf  # noqa: E402
import camlike as cl  # noqa: E402
import lib  # noqa: E402
import lookfarm  # noqa: E402
import OpenImageIO as oiio  # noqa: E402

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
W, H, FPS, N, CHUNK = 160, 90, 24.0, 48, 8
RES = [W, H]
VIEW = dict(display='sRGB', view_transform='Standard', look='None', exposure=0.0, gamma=1.0)
PLAIN = lf.load_look(None)
level = lambda f: 1.5 if 13 <= f <= 30 else 0.02                 # noqa: E731


def frame(f, again=False):
    """A scene-linear frame of the take: a field at the level of its moment, and a bright line that moves with F.
    AGAIN: the same frame rendered a second time (other noise)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a = np.empty((H, W, 3), np.float32)
    a[:] = level(f) * (0.7 + 0.6 * xx / W)[:, :, None] * np.array([1.0, 0.95, 0.85], np.float32)
    a[:, (7 * f) % W] *= 3.0
    if again:
        a *= (1.0 + 0.03 * np.random.default_rng(1000 + f).standard_normal((H, W, 1))).astype(np.float32)
    return a


def write_exr(path, a):
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], 3, oiio.HALF)
    spec.attribute('compression', 'zip')
    buf = oiio.ImageBuf(spec)
    buf.set_pixels(oiio.ROI(0, a.shape[1], 0, a.shape[0]), a)
    assert buf.write(str(path)), buf.geterror()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def record(kind):
    p = cl.preset(kind)
    return dict(kind=kind, fps=FPS, exposure=dict(p['exposure'], stops=list(p['exposure']['stops'])), process=p['process'], shutter=dict(gain=1.0))


def farm_of(name):
    """An empty farm folder of the take (and of a short shot without a camera)."""
    farm = root / name / 'farm'
    for d in ('exr', 'out'):
        (farm / d).mkdir(parents=True)
    (farm / 'plan.json').write_text(json.dumps(dict(groups=[dict(sid='S1', frames=N, sha256='a'), dict(sid='S2', frames=2, sha256='b')])))
    (farm / 'exr' / 'S1.json').write_text(json.dumps(dict(shot='S1', view=VIEW, seed=5, camlike=record('dash'))))
    (farm / 'exr' / 'S2.json').write_text(json.dumps(dict(shot='S2', view=VIEW, seed=6)))
    return farm


def publish(farm, frames, sid='S1', base=1000, again=False, handle=False):
    """What the farm's worker leaves for these frames: the EXR, its own picture and the receipt."""
    for f in frames:
        st = '%04d' % (base + f)
        a = frame(f, again)
        write_exr(farm / 'exr' / (st + '.exr'), a)
        lf.write_png(farm / 'out' / (st + '.png'), lf.to8(lf.display(a, VIEW)))
        rec = dict(frame=base + f, shot=sid, f=f, blend_sha256='a' if sid == 'S1' else 'b', size=RES, sha256=sha(farm / 'out' / (st + '.png')))
        (farm / 'out' / (st + '.json')).write_text(json.dumps(dict(rec, handle=True) if handle else rec))


def run_pass(farm, out, only=None, reports=None, receipts=None):
    """One pass as the scheduler's task runs it: its reports go to their own folder, the ledger is then kept beside the EXR."""
    reports = reports or out
    done = {r['shot']: r for r in lf.run(farm.parent, PLAIN, jobs=2, out=out, reports=reports, only=only, receipts=receipts)}
    lookfarm._meters(farm, reports)
    return done


def stems(frames):
    return ['%04d' % (1000 + f) for f in frames]


# ---------------------------------------------------------------- the reference: everything at once
A = farm_of('a')
publish(A, range(1, N + 1))
publish(A, (1, 2), 'S2', 2000)
ref = run_pass(A, root / 'a' / 'full')
s1 = ref['S1']
assert len(s1['frames']) == N and not s1['missing'] and s1['held'] == [] and s1['camera']['metered'] == N and s1['camera']['ledger'] == 'none', s1['camera']
STOPS = {r['frame'] - 1000: r['stops'] for r in s1['frames']}
SHA = {r['frame'] - 1000: r['sha256'] for r in s1['frames']}
assert max(STOPS.values()) - min(STOPS.values()) > 3.0, 'the take must make the exposure move'
assert (A / 'exr' / 'S1.meter.npz').is_file() and not (A / 'exr' / 'S2.meter.npz').exists(), 'a ledger for the camera\'s shot, none for the other'
assert 'camera' not in ref['S2'] and 'held' not in ref['S2']
book, why = cl.ledger_read(A / 'exr' / 'S1.meter.npz', cl.ledger_key(cl.after(None, record('dash')), 0.0, 'a'))
assert why is None and sorted(book) == list(range(1, N + 1)) and all(b[1] is not None for b in book.values()), why
assert cl.ledger_read(A / 'exr' / 'S1.meter.npz', cl.ledger_key(cl.after(None, record('dash')), 0.0, 'another file'))[0] == {}

# ---------------------------------------------------------------- 1. the chunks arrive in another order
B = farm_of('b')
publish(B, (1, 2), 'S2', 2000)
order, there, finished = [2, 0, 4, 1, 5, 3], set(), set()
for k, ci in enumerate(order):
    chunk = range(ci * CHUNK + 1, (ci + 1) * CHUNK + 1)
    publish(B, chunk)
    there |= set(chunk)
    todo = sorted(there - finished)
    got = run_pass(B, root / 'b' / 'frames', only=stems(todo), reports=root / 'b' / ('pass%d' % k))['S1']
    whole = 0
    while whole + 1 in there:
        whole += 1
    now = {r['frame'] - 1000 for r in got['frames']}
    assert now == {f for f in todo if f <= whole}, ('finished', sorted(now), 'the line is whole up to', whole)
    assert got['held'] == [f for f in todo if f > whole] and sorted(got['missing']) == [1000 + f for f in got['held']], (got['held'], got['missing'])
    assert all(r['stops'] == STOPS[r['frame'] - 1000] for r in got['frames']), 'a frame got another exposure than in the pass over everything'
    finished |= now
assert finished == set(range(1, N + 1))
for f in range(1, N + 1):
    assert sha(root / 'b' / 'frames' / ('%04d.png' % (1000 + f))) == SHA[f], 'frame %d differs from the pass over everything' % f
first = json.loads((root / 'b' / 'pass0' / 'lensfilm_run.json').read_text())
assert first['frames'] == 0 and first['missing'] == CHUNK and first['shots'][0]['held'] == list(range(17, 25)), first['shots'][0]
try:
    lookfarm._report(root / 'b' / 'pass0', stems(range(17, 25)))
    raise AssertionError('a pass that held frames back counts as done')
except RuntimeError as e:
    assert 'held back' in str(e), e

# ---------------------------------------------------------------- 2. a chunk is rendered again
publish(B, range(9, 17), again=True)
assert not np.array_equal(lf.read_exr(B / 'exr' / '1010.exr'), lf.read_exr(A / 'exr' / '1010.exr'))
again = run_pass(B, root / 'b' / 'again')['S1']
assert again['camera']['metered'] == 0 and again['camera']['known_before'] == N and again['camera']['ledger'] == 'read', again['camera']
assert all(r['stops'] == STOPS[r['frame'] - 1000] for r in again['frames']), 'a chunk rendered again moved the exposure'
same = {f for f in range(1, N + 1) if sha(root / 'b' / 'again' / ('%04d.png' % (1000 + f))) == SHA[f]}
assert same >= {f for f in range(1, N + 1) if not 9 <= f <= 16}, ('a frame outside the chunk that was rendered again is another file', sorted(same))
# the chunk's dark frames show their new pixels (its frames just after the light came on are burnt out white either way)
assert not same & set(range(9, 13)), ('the chunk that was rendered again still shows its old pixels', sorted(same))
C = farm_of('c')                                                    # the same without a ledger: the new pixels are metered, the history may move
publish(C, range(1, N + 1))
publish(C, range(9, 17), again=True)
fresh = {r['frame'] - 1000: r['stops'] for r in run_pass(C, root / 'c' / 'full')['S1']['frames']}
print('a chunk rendered again: with the ledger 0 of %d frames change their exposure; metered afresh %d do' % (N, sum(fresh[f] != STOPS[f] for f in fresh)))

# ---------------------------------------------------------------- 3. a restart
half = run_pass(A, root / 'a' / 'restart', only=stems(range(1, 21)))['S1']
assert len(half['frames']) == 20 and half['camera']['metered'] == 0
(root / 'a' / 'restart' / '1020.png').unlink()                     # stopped while it wrote
rest = run_pass(A, root / 'a' / 'restart')['S1']
assert all(sha(root / 'a' / 'restart' / ('%04d.png' % (1000 + f))) == SHA[f] for f in range(1, N + 1)), 'a pass run again gives other files'
(A / 'exr' / 'S1.meter.npz').unlink()
bare = run_pass(A, root / 'a' / 'bare')['S1']
assert bare['camera']['metered'] == N and all(sha(root / 'a' / 'bare' / ('%04d.png' % (1000 + f))) == SHA[f] for f in range(1, N + 1)), \
    'the same EXR frames metered again give other files'
(A / 'exr' / 'S1.meter.npz').write_bytes(b'not a ledger')
torn = run_pass(A, root / 'a' / 'torn', only=stems((30, 31)))['S1']
assert torn['camera']['ledger'].startswith('unreadable') and [r['stops'] for r in torn['frames']] == [STOPS[30], STOPS[31]], torn['camera']

# ---------------------------------------------------------------- 4. a hole
D = farm_of('d')
publish(D, list(range(9, 17)) + list(range(25, 33)))
hole = run_pass(D, root / 'd' / 'frames')['S1']
assert hole['frames'] == [] and hole['held'] == list(range(9, 17)) + list(range(25, 33)) and hole['camera']['frames'] == 0, hole['camera']
publish(D, range(1, 9))
part = run_pass(D, root / 'd' / 'frames')['S1']
assert [r['frame'] - 1000 for r in part['frames']] == list(range(1, 17)) and part['held'] == list(range(25, 33))
assert all(sha(root / 'd' / 'frames' / ('%04d.png' % (1000 + f))) == SHA[f] for f in range(1, 17))

# ---------------------------------------------------------------- 5. the scheduler's path, and frames that come after the pass
E = farm_of('e')
run = E.parent
publish(E, range(1, N + 1))
publish(E, (1, 2), 'S2', 2000)
lib.C.S = root / 'tasks'
TASKS, DONE, said = {}, {}, []


def task(name, files, cmd, ngpu=0, minutes=0, ro=()):
    """A node's side of a code task: the files in its work folder, the read-only folders, the kit and Blender's Python."""
    if name in TASKS:
        return
    d = lib.C.S / name
    (d / 'work').mkdir(parents=True)
    for src, rel in files:
        shutil.copyfile(src, d / 'work' / rel)
    for pair in ro:
        path, rel = pair.split(':')
        (d / 'work' / rel).symlink_to(path)
    (d / 'kit').symlink_to(tree / 'kit')
    (d / 'blender').symlink_to(Path.home() / 'blender')
    TASKS[name] = (d, cmd)


def wait(names):
    for n in names:
        if n not in DONE:
            d, cmd = TASKS[n]
            p = subprocess.run(['bash', '-c', cmd], env=dict(os.environ, HOME=str(d)), capture_output=True, text=True, timeout=600)
            DONE[n] = dict(rc=p.returncode)
    return {n: DONE[n] for n in names}


def finish(cfg, tasks, wait, about, inspect=None, recs=None, **kw):
    """deliver.finish for the node of this test, which keeps no journal and no queue: the folder the task wrote is
    looked at as the door looks at it, and there is no second try."""
    out = {}
    for key, name in tasks.items():
        done = (recs or {}).get(name) or wait([name])[name]
        got = inspect(key, lib.C.S / name / 'work' / 'out') if done.get('rc') == 0 else None
        out[key] = (name, got, '' if got is not None else 'exit %s' % done.get('rc'))
    return out


import deliver
deliver.finish = finish
cfg = dict(film_look='none', film_look_jobs=2)
rec = lookfarm.apply(run, E, cfg, RES, task=task, wait=wait, log=lambda *a: said.append(' '.join(str(x) for x in a)))
assert rec and rec['state'] == 'applied' and rec['frames'] == N + 2, (rec, said)
assert (E / 'exr' / 'S1.meter.npz').is_file(), 'the ledger is kept beside the EXR frames'
assert all(sha(E / 'out' / ('%04d.png' % (1000 + f))) == SHA[f] for f in range(1, N + 1)), 'the task\'s pictures are not the reference\'s'
F = farm_of('f')                                                    # a farm that had the extra frames from the start
publish(F, range(1, N + 1))
publish(F, (N + 1, N + 2), handle=True)
whole = {r['frame'] - 1000: r for r in run_pass(F, root / 'f' / 'full')['S1']['frames']}
assert len(whole) == N + 2 and all(whole[f]['sha256'] == SHA[f] for f in range(1, N + 1)), 'extra frames changed the shot\'s own frames'
for f in range(1, CHUNK + 1):                                       # the EXR of the first chunk is gone; then two extra frames arrive
    (E / 'exr' / ('%04d.exr' % (1000 + f))).unlink()
publish(E, (N + 1, N + 2), handle=True)
rec2 = lookfarm.apply(run, E, cfg, RES, task=task, wait=wait, log=lambda *a: said.append(' '.join(str(x) for x in a)))
later = [v for v in (rec2.get('later') or {}).values()]
assert rec2['state'] == 'applied' and len(later) == 1 and later[0]['state'] == 'applied' and later[0]['frames'] == 2, (rec2.get('later'), said[-3:])
for f in (N + 1, N + 2):
    assert sha(E / 'out' / ('%04d.png' % (1000 + f))) == whole[f]['sha256'], 'frame %d that came late is not the frame of the pass that had everything' % f
G = farm_of('g')                                                    # the same late frames where no ledger was kept: never another exposure
publish(G, range(CHUNK + 1, N + 3))
none = run_pass(G, root / 'g' / 'frames', only=stems((N + 1, N + 2)))['S1']
assert none['frames'] == [] and none['held'] == [N + 1, N + 2], none
print('cam_take ok: %d frames, exposure from %+.2f to %+.2f stops; chunks in the order %s, a chunk rendered again, a restart, a hole and late frames '
      'all give the files of the pass over everything' % (N, min(STOPS.values()), max(STOPS.values()), order))
