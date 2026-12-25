# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The scene's quality check, read in time and acted on (qcact.py, config qc_act), against the real queue code and
the real kit. A private run; every task is carried out on the spot by this file (the kit for the checks, a stand-in
for the one render), or held back to play a check that is late.

1. Off (no key, "off", or "act" with `qc: false`): nothing is handed out, written or changed.
2. The preview of a long take (the lock's reel, every 4th frame, small and noisy) at the start of the fix stage:
   late: nothing is waited for beyond the bound and the fix goes on; then: a flash that no event explains is in
   the notes of the fix session (act) and in the ledger, a flash at a planned flash is not; "report" writes it
   down and gives the fix session nothing.
3. The farm's frames before the scene's film (row 51 of the list: the check came after the scene had ended and
   nothing acted on it): a check that is late and a check that is lost end as `left` with the reason, and the note
   of the film stage says so; a late check that has come by the time the film is made is read after all (sorted
   and listed, nothing rendered, nobody asked). Then the check is read in time: a step at a planned switch and a
   flash at a planned flash are explained, a flash that nothing plans and a black frame are not, each with shot,
   frames and a crop.
4. With "act" the two doubtful frames are rendered again, once: the one that comes back as another picture is
   exchanged (the first render kept) and the second look finds nothing there; the one that comes back the same
   stays a finding. The farm's own evidence check holds throughout. A restart after the exchange renders nothing
   again and ends the same; an exchange that a stop interrupted is finished; the bound `qc_again` is kept.
5. The seat: one question for each shot and kind, its answer taken for all of them, the bound `qc_judge` kept.
6. The ledger: a finding of an earlier look that is gone after the frames were made again is closed; where
   closure.py is in the install, its add() and settle() are the writer.
"""
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403  (a private run: lib.C.RUN, run, write, record, execute, root, tree, ff)

import numpy as np   # noqa: E402
import evidence      # noqa: E402
import qcact         # noqa: E402
import qcheck        # noqa: E402

said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))     # noqa: E731
W, H, N = 384, 216, 60
rng = np.random.default_rng(7)


def field(seed, w=W + 400, h=H + 200):
    r = np.random.default_rng(seed)
    coarse = r.uniform(40, 170, (h // 40 + 2, w // 40 + 2, 3))
    img = np.kron(coarse, np.ones((40, 40, 1)))[:h, :w]
    for _ in range(3):
        img = (img + np.roll(img, 9, 0) + np.roll(img, -9, 0) + np.roll(img, 9, 1) + np.roll(img, -9, 1)) / 5.0
    for _ in range(60):
        x, y, a, b = r.integers(0, w - 30), r.integers(0, h - 30), r.integers(6, 30), r.integers(6, 30)
        img[y:y + b, x:x + a] += r.uniform(-45, 45, 3)
    return np.clip(img, 5, 250)


def take(seed, n, noise=1.5, speed=4):
    base, out = field(seed), []
    for t in range(n):
        f = base[60:60 + H, 100:100 + W].copy()
        f[150:162, 20 + speed * t:32 + speed * t] = (210, 190, 60)         # a small thing that crosses the picture
        f += rng.normal(0, noise, f.shape)
        out.append(np.clip(np.rint(f), 0, 255).astype(np.uint8))
    return out


def lift(img, box, by):
    y0, y1, x0, x1 = box
    img[y0:y1, x0:x1] = np.clip(img[y0:y1, x0:x1].astype(int) + by, 0, 255)


def write_frames(frames, pattern, first=1, step=1, size=(W, H), quality=None):
    Path(pattern).parent.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(frames):                   # one call each: the names may skip numbers (a reel)
        subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-i', 'pipe:0', '-frames:v', '1',
                        '-vf', 'scale=%d:%d' % size, *(['-q:v', str(quality)] if quality else []), '-threads', '1', str(pattern) % (first + i * step)],
                       input=f.tobytes(), check=True)


class Off:
    @staticmethod
    def on(*a):
        return False


def stage(name, fn):                                  # as lib.stage keeps a stage: made once, then read
    p = run / 'stage' / (name + '.json')
    if p.exists():
        return lib.read_json(p)
    res = fn()
    write(p, res)
    return res


HOLD, FAIL, RENDER = set(), set(), {}


def consumer(name, files, cmd, **kw):
    """lib.code_task, and then the task is carried out at once: the kit for a check, RENDER for the render."""
    d = lib.code_task(name, files, cmd, **kw)
    if (run / 'q' / 'done' / (name + '.json')).exists() or name in HOLD:
        return d
    if name in FAIL:
        record(d, 1)
    elif name == qcact.AGAIN:
        shutil.copytree(d / 'inputs', d / 'gen')
        (d / 'work').unlink()
        (d / 'work').symlink_to('gen')
        spec = lib.read_json(d / 'gen' / 'spec.json')
        for g in spec['groups']:
            for f in g['frames']:
                fid = (g['index'] + 1) * 1000 + f
                if fid in RENDER:
                    dst = d / 'gen' / 'out' / 'frames' / ('%04d.png' % fid)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(RENDER[fid], dst)
                    write(dst.with_suffix('.json'), dict(frame=fid, shot=g['sid'], f=f, sha256=evidence.digest(dst), size=spec['size'], blend_sha256=g['sha256'], qc_again=True))
        record(d)
    else:
        execute(d)
    return d


def redo(*names, farm_again=False):
    """What redo.py does with a stage that is made again: its record and the journal of its tasks are moved away.
    farm_again: as `redo.py --from 6-farm`, which with closure.py in the install also puts the ledger back as it was
    before the farm (closure.py keeps what a seat said of an item as long as its version is the same; before this
    farm was read there was no ledger here). Without closure.py the ledger stays: this package's own writer lets the
    latest look say what an item is."""
    (run / 'stage' / '6b-qc.json').unlink(missing_ok=True)
    if farm_again:
        try:
            import closure  # noqa: F401
            (run / 'findings.json').unlink(missing_ok=True)
        except ImportError:
            pass
    k = len(list(root.glob('redo*')))
    for n in names:
        for src in (run / 'tasks' / (n + '.json'), run / 'q' / 'done' / (n + '.json'), run / 's' / n, run / 'q' / 'todo' / ('c_%s.json' % n), run / 'q' / 'todo' / ('g_%s.json' % n)):
            if src.exists():
                (root / ('redo%d' % k) / src.parent.name).mkdir(parents=True, exist_ok=True)
                src.rename(root / ('redo%d' % k) / src.parent.name / src.name)


farm = run / 'farm'
CFG = dict(judge_min=1)
QC = qcact.Scene(dict(RUN=run, FARM=farm, HAND=run / 'hand', S=run / 's', CFG=CFG, RX=W, RY=H, code_task=consumer, stage=stage, log=note,
                      farm_evidence=lambda groups: evidence.farm(farm / 'out', groups, [W, H]), REVISE=Off, LANES=Off))


def config(**kw):
    CFG.clear()
    CFG.update(judge_min=1, **kw)


# ---------------------------------------------------------------- the scene: two shots on a farm, a contract with events
s1, s2 = take(5, N), take(6, N)
clean_15 = s1[14].copy()
lift(s1[14], (40, 80, 200, 260), 14)                  # S1 frame 15: one frame flashes in one place, nothing is planned there
for t in range(40, N):
    lift(s1[t], (100, 150, 60, 130), 9)               # S1 from frame 41: a level steps and stays: the lamp
lift(s2[27], (40, 80, 200, 260), 14)                  # S2 frame 28: a flash that is planned
s2[19][:] = 0                                         # S2 frame 20: a black frame
write_frames(s1, farm / 'out' / '%04d.png', 1001)
write_frames(s2, farm / 'out' / '%04d.png', 2001)
groups = []
for gi, sid in enumerate(('S1', 'S2')):
    blend = root / 'locks' / sid / ('scene_%s.blend' % sid.lower())
    blend.parent.mkdir(parents=True)
    blend.write_bytes(sid.encode() * 500)
    groups.append(dict(sid=sid, frames=N, blend=str(blend), sha256=evidence.digest(blend), version=sid + 'b'))
    for f in range(1, N + 1):
        p = farm / 'out' / ('%04d.png' % ((gi + 1) * 1000 + f))
        write(p.with_suffix('.json'), dict(frame=(gi + 1) * 1000 + f, shot=sid, f=f, sha256=evidence.digest(p), size=[W, H], blend_sha256=groups[-1]['sha256']))
write(farm / 'plan.json', dict(groups=groups))
evidence.farm(farm / 'out', groups, [W, H])
contract = dict(fps=24, shots=[
    dict(id='S1', frames=N, title='the lamp room', intent='the keeper lights the lamp', events=[dict(frame=41, what='the lamp comes on')]),
    dict(id='S2', frames=N, title='the gallery', intent='the far light is seen from the gallery', events=[dict(frame=28, what='the beam of the far light passes', shows='flash')])])
write(run / 'hand' / 'contracts.json', contract)
film_rec = dict(files={'film_4k.mp4': dict(rc=0)}, frames=2 * N, _start=1.0, _end=2.0)
write(run / 'stage' / '7-film.json', film_rec)
first_sha = {k: evidence.digest(farm / 'out' / ('%04d.png' % k)) for k in (1015, 2020)}


def boom(*a, **k):
    raise AssertionError('a task was handed out with qc_act off')


# ---------------------------------------------------------------- 1. off
for off in (dict(), dict(qc_act='off'), dict(qc_act='act', qc=False), dict(qc_act='nonsense')):
    config(**off)
    QC.ns['code_task'] = boom
    assert qcact.mode(CFG) == 'off' and QC.farm() == {} and QC.recover() is None
    QC.early(contract['shots'], {})
    assert QC.fix_notes('S1', 'REVIEW', False) == ('REVIEW', False) and QC.fix_notes('S1', 'REVIEW', True) == ('REVIEW', True)
    assert qcact.film(dict(CFG=CFG), dict(qc=dict(rc=0)), {}) == {}
QC.ns['code_task'] = consumer
assert not (run / 'qcact').exists() and not (run / 'findings.json').exists() and not list((run / 'tasks').glob('*')) and said == [], said
assert lib.read_json(run / 'stage' / '7-film.json') == film_rec and not (run / 'stage' / '6b-qc.json').exists()
print('off: no task, no file, no record, whatever else the config says')

# ---------------------------------------------------------------- 2. the preview of a long take, in the fix stage
LONG, EVERY = 160, 4
reels = {}
for sid, seed, at in (('S1', 11, 10), ('S2', 12, 5)):
    full = take(seed, LONG // EVERY, noise=6.0, speed=6)          # the reel's own frames: every 4th, few samples
    lift(full[at], (40, 110, 150, 260), 40)                       # one reel frame flashes in one place
    lock = root / 'locks' / ('lock_%sb' % sid) / 'work' / 'out'
    write_frames(full, lock / 'check' / 'reel' / 'f%04d.jpg', 1, EVERY, size=(480, 270), quality=3)
    names = sorted(p.name for p in (lock / 'check' / 'reel').glob('f*.jpg'))
    shutil.copyfile(lock / 'check' / 'reel' / names[0], lock / 'check' / 'reel' / 'sheet.jpg')      # a sheet beside the frames is not a frame
    write(lock / 'check' / 'reel.json', dict(frames=[1 + EVERY * i for i in range(len(names))], every=EVERY, size=[480, 270], shot=sid, length=LONG))
    reels[sid] = dict(dir=str(lock), valid=True)
long = dict(fps=24, shots=[dict(id='S1', frames=LONG, events=[dict(frame=120, what='the lamp comes on')]),
                           dict(id='S2', frames=LONG, events=[dict(frame=20, what='the beam of the far light passes', shows='flash')]),
                           dict(id='S3', frames=24)])
write(run / 'hand' / 'contracts.json', long)
elected = dict(reels, S3=dict(dir=str(root / 'locks' / 'none'), valid=True))
config(qc_act='act', qc_early_wait_min=0.02)
HOLD.add('qc_early')
t0 = time.time()
QC.early(long['shots'], elected)
assert time.time() - t0 < 30 and QC.fix_notes('S1', 'R', False) == ('R', False), 'a check of the previews that is late is not waited for beyond its bound'
e = lib.read_json(run / 'qcact' / 'early.json')
assert e['shots'] == {} and len(e['left']) == 2 and 'had not ended' in e['left'][0]['why'] and 'qc_early_wait_min' in e['left'][0]['why'], e
t = lib.read_json(run / 'tasks' / 'qc_early.json')
assert t['kind'] == 'cmd' and t['ngpu'] == 0 and sorted(t['ro']) == sorted('%s:reel_%s' % (Path(reels[s]['dir']) / 'check' / 'reel', s) for s in ('S1', 'S2')), t
assert '"reel_$s/f[0-9]*.jpg"' in t['cmd'] and '--set pop_tiles=6.0' in t['cmd'] and 'S3' not in t['cmd'], t['cmd']
HOLD.clear()
config(qc_act='report', qc_early_wait_min=2)
QC.early(long['shots'], elected)
e = lib.read_json(run / 'qcact' / 'early.json')
assert QC.notes == {} and e['left'] == [] and sorted(e['shots']) == ['S1', 'S2'], e
u = e['shots']['S1']['unexplained']
assert [(x['kind'], x['frames']) for x in u] == [('flash', [41, 41])] and e['shots']['S1']['version'] == 'lock_S1b' and e['shots']['S1']['every'] == 4, u
assert e['shots']['S2']['unexplained'] == [] and e['shots']['S2']['explained'] == dict(count=1, by_rule=dict(flash=1), by_kind=dict(flash=1)), e['shots']['S2']
book = lib.read_json(run / 'findings.json')
assert book['version'] == 1 and [(i['id'], i['source'], i['level'], i['state'], i['version'], i['frames']) for i in book['items']] == [
    ('qc:S1:reel_flash_41-41', 'qc', 'report', 'open', 'lock_S1b', [41, 41])], book
config(qc_act='act', qc_early_wait_min=2)
n_tasks = len(list((run / 'tasks').glob('*')))
QC.early(long['shots'], elected)
text, opened = QC.fix_notes('S1', 'REVIEW\n', False)
assert opened and text.startswith('REVIEW\n\n\n## The quality check of the preview') and 'every 4th frame' in text and 'shot S1, frame 41: flash' in text, text
assert 'Place in the frame:' in text and 'the lamp comes on' not in text, 'the event eighty frames away is not named'
assert QC.fix_notes('S2', 'R', False) == ('R', False) and QC.fix_notes('S3', 'R', False) == ('R', False)
book = lib.read_json(run / 'findings.json')
assert [(i['level'], i['state']) for i in book['items']] == [('address', 'note')] and len(list((run / 'tasks').glob('*'))) == n_tasks, 'the same finding, now a note; no second task'
print('preview: late is left with its reason; a flash that nothing plans is a note for the fix session, a planned one is not:', u[0]['text'][:80])
write(run / 'hand' / 'contracts.json', contract)
(run / 'findings.json').unlink()

# ---------------------------------------------------------------- 3. the farm's frames: late, lost, read
config(qc_act='report', qc_wait_min=0.03, qc_judge=0)
HOLD.add('qc_scene')
assert qcheck.begin(run, farm, run / 'hand' / 'contracts.json', CFG, task=consumer, log=note) == 'qc_scene'
t0 = time.time()
kw = QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
assert time.time() - t0 < 30 and r['state'] == 'left' and r['passes'] == 0 and 'had not ended' in r['left'][0]['why'] and 'qc_wait_min' in r['left'][0]['why'], r
n = qcheck.collect(run, CFG, log=note, **kw)
assert n['state'] == 'late' and n['act']['state'] == 'left' and n['act']['left'] == r['left'] and lib.read_json(run / 'stage' / '7-film.json')['qc'] == n, n
assert not (run / 'findings.json').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), 'a late check stops nothing'
assert QC.late(kw) == kw and QC.late({}) == {} and not (run / 'qcact' / 'farm').exists(), 'no report yet: nothing to read'
HOLD.clear()
execute(run / 's' / 'qc_scene')                       # ... and then the check comes after all, while the film is made
kw2 = QC.late(kw)
la = kw2['more']['act']['late']
assert kw2['task'] == 'qc_scene' and la['explained'] == dict(count=2, by_rule=dict(switch=1, flash=1), by_kind=dict(step=1, flash=1)), la
assert sorted((u['kind'], u['shot'], tuple(u['frames'])) for u in la['unexplained']) == [('black_frame', 'S2', (20, 20)), ('flash', 'S1', (15, 15))], la
assert all(Path(u['crop']).is_file() for u in la['unexplained']) and 'after the scene\'s film' in la['why'] and lib.read_json(run / 'qcact' / 'farm' / 'late.json') == la
n = qcheck.collect(run, CFG, log=note, **kw2)
assert n['state'] == 'done' and n['act']['state'] == 'left' and n['act']['left'] == r['left'] and n['act']['late'] == la and lib.read_json(run / 'stage' / '7-film.json')['qc'] == n, n
assert lib.read_json(run / 'stage' / '6b-qc.json') == r, 'the record of the stage stays as it was made'
book = lib.read_json(run / 'findings.json')
assert sorted((i['id'], i['level'], i['state']) for i in book['items']) == [('qc:S1:farm_flash_15-15', 'report', 'open'), ('qc:S2:farm_black_frame_20-20', 'report', 'open')], book
stamp = [(run / n_).stat().st_mtime_ns for n_ in ('qcact/farm/late.json', 'findings.json')]
assert QC.late(kw)['more']['act']['late'] == la and [(run / n_).stat().st_mtime_ns for n_ in ('qcact/farm/late.json', 'findings.json')] == stamp, 'read again at a later start: the same, nothing written'
assert sorted(q.stem for q in (run / 'tasks').glob('*.json')) == ['qc_early', 'qc_scene'] and not (farm / 'qc-before').exists(), 'no render, no seat, no second look'
(run / 'findings.json').unlink()
shutil.rmtree(run / 'qcact' / 'farm')
shutil.rmtree(run / 'qc')                             # the noted report: the next check below starts from a run without one
redo('qc_scene')
FAIL.add('qc_scene')
qcheck.begin(run, farm, run / 'hand' / 'contracts.json', CFG, task=consumer, log=note)
kw = QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
assert r['state'] == 'left' and 'ended without a report (rc 1)' in r['left'][0]['why'], r
assert qcheck.collect(run, CFG, log=note, **kw)['state'] == 'no report'
FAIL.clear()
redo('qc_scene')
config(qc_act='report', qc_wait_min=3, qc_judge=0)
qcheck.begin(run, farm, run / 'hand' / 'contracts.json', CFG, task=consumer, log=note)
kw = QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
assert r['state'] == 'done' and r['passes'] == 1 and r['left'] == [] and 'again' not in r and r['spent']['frames_again'] == 0, r
assert r['explained'] == dict(count=2, by_rule=dict(switch=1, flash=1), by_kind=dict(step=1, flash=1)), r['explained']
un = {(u['kind'], u['shot'], tuple(u['frames'])): u for u in r['unexplained']}
assert sorted(un) == [('black_frame', 'S2', (20, 20)), ('flash', 'S1', (15, 15))], sorted(un)
for u in un.values():
    assert Path(u['crop']).is_file() and Path(u['crop']).stat().st_size > 200 and u['text'].startswith('shot %s, frame %d' % (u['shot'], u['frames'][0])), u
assert un[('flash', 'S1', (15, 15))]['class'] == 'content' and un[('black_frame', 'S2', (20, 20))]['class'] == 'render'
n = qcheck.collect(run, CFG, log=note, **kw)
assert n['state'] == 'done' and n['task'] == 'qc_scene' and n['act']['unexplained'] == r['unexplained'] and n['act']['record'].endswith('6b-qc.json'), n
assert {k: v for k, v in lib.read_json(run / 'stage' / '7-film.json').items() if k != 'qc'} == film_rec
book = lib.read_json(run / 'findings.json')
assert sorted((i['id'], i['level'], i['state']) for i in book['items']) == [('qc:S1:farm_flash_15-15', 'report', 'open'), ('qc:S2:farm_black_frame_20-20', 'report', 'open')], book
assert all(evidence.digest(farm / 'out' / ('%04d.png' % k)) == v for k, v in first_sha.items()) and not (farm / 'qc-before').exists(), 'report changes no frame'
print('farm: late and lost are left with their reasons and stop nothing (a late report that came after all is read after the film); read: 2 explained, 2 not, each with shot, frames and a crop')

# ---------------------------------------------------------------- 4. act: the doubtful frames are rendered again, once
write_frames([clean_15], root / 'render' / '%04d.png', 1015)          # the render gives S1 frame 15 without the fault ...
RENDER.update({1015: root / 'render' / '1015.png', 2020: farm / 'out' / '2020.png'})          # ... and S2 frame 20 as it was
redo()
config(qc_act='act', qc_wait_min=3, qc_judge=0, qc_again=1)
kw = QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
assert r['again']['asked'] == [1015, 2020] and r['again']['exchanged'] == [1015] and r['spent']['frames_again'] == 1, r['again']
assert any('qc_again (1 frames)' in x['why'] and '[2020]' in x['what'] for x in r['left']), r['left']
spec = lib.read_json(run / 's' / 'qc_again' / 'inputs' / 'spec.json')
assert spec == dict(size=[W, H], frames='frames', groups=[dict(index=0, sid='S1', blend='blend_0/scene_s1.blend', sha256=groups[0]['sha256'], frames=[15])]), spec
# made again from the first renders, with room for both frames
redo('qc_again', 'qc_scene2')
for name in ('1015.png', '1015.json'):
    shutil.copyfile(farm / 'qc-before' / name, farm / 'out' / name)
shutil.rmtree(farm / 'qc-before')
(run / 'findings.json').unlink()
config(qc_act='act', qc_wait_min=3, qc_judge=0)
kw = QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
t = lib.read_json(run / 'tasks' / 'qc_again.json')
assert t['kind'] == 'cmd' and t['ngpu'] == 1 and t['minutes'] == 20 and 'kit/qc/again.py -- spec.json out/frames' in t['cmd'], t
assert t['ro'] == ['%s:blend_0' % (root / 'locks' / 'S1'), '%s:blend_1' % (root / 'locks' / 'S2'), '%s:frames' % (farm / 'out')], t['ro']
# which picture is "the same": two renders are never the same file (a PNG carries its date), so the render says how the pictures differ
assert qcact.same_picture(dict(sha256='a'), dict(sha256='a')) and not qcact.same_picture(dict(sha256='a'), dict(sha256='b'))
assert qcact.same_picture(dict(sha256='a', against=dict(equal=True, mean=0.0, max=0.0, tile=0.0)), dict(sha256='b'))
assert qcact.same_picture(dict(sha256='a', against=dict(equal=False, mean=.02, max=3.0, tile=.4)), dict(sha256='b')), 'another machine: a few pixels differ a little'
assert not qcact.same_picture(dict(sha256='a', against=dict(equal=False, mean=.02, max=40.0, tile=2.5)), dict(sha256='b')), 'one block of the picture differs'
assert not qcact.same_picture(dict(sha256='a', against=None), dict(sha256='b')) and not qcact.same_picture(dict(sha256='a', against=dict(equal=False)), dict(sha256='b'))
a = r['again']
assert a['state'] == 'done' and a['exchanged'] == [1015] and a['repaired'] == [1015] and [(x['frame'], x['state']) for x in a['frames']] == [
    (1015, 'exchanged'), (2020, 'the same picture came back')], a
assert r['state'] == 'done' and r['passes'] == 2 and r['report_task'] == 'qc_scene2' and r['left'] == [] and r['spent']['frames_again'] == 2, r
assert r['explained']['count'] == 2 and [(u['kind'], u['shot'], u['frames']) for u in r['unexplained']] == [('black_frame', 'S2', [20, 20])], r['unexplained']
assert 'the same picture came back' in r['unexplained'][0]['again'], r['unexplained'][0]
now = evidence.digest(farm / 'out' / '1015.png')
assert now == evidence.digest(root / 'render' / '1015.png') != first_sha[1015] and evidence.digest(farm / 'qc-before' / '1015.png') == first_sha[1015]
assert lib.read_json(farm / 'out' / '1015.json')['sha256'] == now and lib.read_json(farm / 'qc-before' / '1015.json')['sha256'] == first_sha[1015]
assert evidence.digest(farm / 'out' / '2020.png') == first_sha[2020] and not (farm / 'qc-before' / '2020.png').exists(), 'the frame that came back the same is not touched'
assert not (run / 'qcact' / 'farm' / 'install.json').exists() and evidence.farm(farm / 'out', groups, [W, H]), 'the farm passes its own check with the exchanged frame'
n = qcheck.collect(run, CFG, log=note, **kw)
assert n['task'] == 'qc_scene2' and n['state'] == 'done' and n['kinds'].get('flash') == 1 and lib.read_json(run / 'qc' / 'qc.json')['review'] == n['review'], n
book = {i['id']: i for i in lib.read_json(run / 'findings.json')['items']}
assert {k: (v['level'], v['state']) for k, v in book.items()} == {'qc:S1:farm_flash_15-15': ('address', 'repair'), 'qc:S2:farm_black_frame_20-20': ('address', 'open')}, book
assert book['qc:S1:farm_flash_15-15']['version'] == 'S1b' and 'rendered again once' in book['qc:S1:farm_flash_15-15']['why']
print('act: frame 1015 rendered again and exchanged (the second look finds nothing there), frame 2020 came back the same and stays a finding')

# a restart after the exchange: nothing is rendered again, nothing is exchanged again, the same record
tasks = sorted(p.name for p in (run / 'tasks').glob('*'))
(run / 'stage' / '6b-qc.json').unlink()
QC.farm()
r2 = lib.read_json(run / 'stage' / '6b-qc.json')
same = lambda x: {k: v for k, v in x.items() if k not in ('spent', 'reports')}     # noqa: E731
assert same(r2) == same(r) and sorted(p.name for p in (run / 'tasks').glob('*')) == tasks and evidence.digest(farm / 'out' / '1015.png') == now, (same(r2), same(r))
assert evidence.digest(farm / 'qc-before' / '1015.png') == first_sha[1015], 'the first render is still the one that is kept'

# an exchange that a stop interrupted: the picture is in place, its receipt is not yet
write_frames([s1[20]], root / 'render' / '%04d.png', 1016)
new = root / 'render' / '1016.png'
write(new.with_suffix('.json'), dict(frame=1016, shot='S1', f=16, sha256=evidence.digest(new), size=[W, H], blend_sha256=groups[0]['sha256'], qc_again=True))
old16 = evidence.digest(farm / 'out' / '1016.png')
journal = dict(frames=[dict(id=1016, png=str(new), json=str(new.with_suffix('.json')), sha256=evidence.digest(new), was=old16)])
write(run / 'qcact' / 'farm' / 'install.json', journal)
for ext in ('.png', '.json'):
    shutil.copyfile(farm / 'out' / ('1016' + ext), farm / 'qc-before' / ('1016' + ext))
shutil.copyfile(new, farm / 'out' / '1016.png')                       # ... and here the scheduler was stopped
try:
    evidence.farm(farm / 'out', groups, [W, H])
    raise AssertionError('the half exchange should not pass the farm\'s check')
except ValueError:
    pass
QC.recover()
assert evidence.farm(farm / 'out', groups, [W, H]) and not (run / 'qcact' / 'farm' / 'install.json').exists() and lib.read_json(farm / 'out' / '1016.json')['sha256'] == evidence.digest(new)
assert evidence.digest(farm / 'qc-before' / '1016.png') == old16, 'the first render is kept, not the half-exchanged one'
# the same stop, and the new render is gone: the first render stands again
write(run / 'qcact' / 'farm' / 'install.json', dict(frames=[dict(id=1017, png=str(root / 'gone.png'), json=str(root / 'gone.json'), sha256='0' * 64, was=evidence.digest(farm / 'out' / '1017.png'))]))
QC.recover()
assert evidence.farm(farm / 'out', groups, [W, H]) and not (run / 'qcact' / 'farm' / 'install.json').exists()
print('restart: after the exchange nothing is rendered or exchanged again; a half exchange is finished before the farm is read')

# ---------------------------------------------------------------- 5. the seat
asked, answers = [], {}


def judge(name, prompt, pictures, schema, minutes=6, model='codex', advisory=False):
    assert advisory and schema == 'qcread_schema.json' and [n for _, n in pictures] == ['BEFORE.png', 'AT.png', 'AFTER.png'] and all(Path(p).stat().st_size > 500 for p, _ in pictures)
    asked.append((name, prompt))
    lib.C.SUB[name] = dict(hard=time.time())
    write(run / 'q' / 'done' / (name + '.json'), dict(name=name, rc=0))
    return run / 's' / name


lib.judge, lib.ballot = judge, lambda name, prompt, pictures, schema, model: answers.get(name)
for name in ('1015.png', '1015.json', '1016.png', '1016.json'):       # the first renders again: the flash of S1 is back
    shutil.copyfile(farm / 'qc-before' / name, farm / 'out' / name)
redo('qc_scene', 'qc_scene2', 'qc_again')
(run / 'findings.json').unlink()
config(qc_act='report', qc_wait_min=3, qc_judge=2)
answers.update(qcj_f_S1_flash=dict(verdict='planned', reason='the lamp is lit by a match that flares'), qcj_f_S2_black_frame=dict(verdict='fault', reason='x'))
qcheck.begin(run, farm, run / 'hand' / 'contracts.json', CFG, task=consumer, log=note)
QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
assert [a[0] for a in asked] == ['qcj_f_S1_flash'], 'one seat: the flash; a black frame is a render fault and no seat is asked about it'
p = asked[0][1]
assert '(kind: flash)' in p and 'FINDING: shot S1, frame 15: flash.' in p and 'planned, frame 41: the lamp comes on' in p and 'intent: the keeper lights the lamp' in p, p
assert 'the only finding of this kind' in p and '@' not in p, p
assert r['judge'] == dict(asked=1, planned=1, fault=0, cannot_tell=0, no_answer=0, not_asked=[]) and r['spent']['judge_seats'] == 1, r['judge']
assert r['explained'] == dict(count=3, by_rule=dict(switch=1, flash=1, seat=1), by_kind=dict(step=1, flash=2)), r['explained']
assert [(u['kind'], u['shot']) for u in r['unexplained']] == [('black_frame', 'S2')]
book = {i['id']: i for i in lib.read_json(run / 'findings.json')['items']}
assert (book['qc:S1:farm_flash_15-15']['state'], book['qc:S1:farm_flash_15-15']['by'], book['qc:S1:farm_flash_15-15']['why']) == (
    'explained', 'qcj_f_S1_flash', 'the lamp is lit by a match that flares'), book
# the seat says fault; and no seat when the bound is 0 ... a second flash in the same shot costs no second seat
redo(farm_again=True)
del asked[:]
answers['qcj_f_S1_flash'] = dict(verdict='fault', reason='a block of the picture is brighter for one frame')
QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
u = next(u for u in r['unexplained'] if u['kind'] == 'flash')
assert r['judge']['fault'] == 1 and u['seat'] == dict(name='qcj_f_S1_flash', verdict='fault', reason='a block of the picture is brighter for one frame'), u
it = {i['id']: i for i in lib.read_json(run / 'findings.json')['items']}['qc:S1:farm_flash_15-15']
assert it['state'] == 'left' and it['by'] == 'qcj_f_S1_flash' and 'reads it as a fault (a block of the picture' in it['why'], it      # judged, and nothing follows the farm
redo(farm_again=True)
del asked[:]
answers.clear()
QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
assert r['judge']['no_answer'] == 1 and next(u for u in r['unexplained'] if u['kind'] == 'flash')['seat']['verdict'] == 'no answer', r['judge']
it = {i['id']: i for i in lib.read_json(run / 'findings.json')['items']}['qc:S1:farm_flash_15-15']
assert (it['state'], it['by'], it['why']) == ('open', None, None) and it['fact'] == 'no planned moment explains it' and Path(it['pictures'][0]).is_file(), it      # nobody judged it: it is open for whoever closes the scene
redo()
del asked[:]
config(qc_act='report', qc_wait_min=3, qc_judge=0)
QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
assert asked == [] and r['judge']['asked'] == 0 and r['judge']['not_asked'] == ['S1 flash'] and len(r['unexplained']) == 2, r['judge']
assert not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists()
print('seat: one question for a shot and kind, planned / fault / no answer each written down, none asked beyond the bound')

# ---------------------------------------------------------------- 6. the ledger after the frames were made again, and with closure.py
write_frames([clean_15], farm / 'out' / '%04d.png', 1015)             # as after a redo of the farm: frame 1015 is another render, without the flash
write(farm / 'out' / '1015.json', dict(frame=1015, shot='S1', f=15, sha256=evidence.digest(farm / 'out' / '1015.png'), size=[W, H], blend_sha256=groups[0]['sha256']))
redo('qc_scene')
qcheck.begin(run, farm, run / 'hand' / 'contracts.json', CFG, task=consumer, log=note)
QC.farm()
r = lib.read_json(run / 'stage' / '6b-qc.json')
book = {i['id']: i for i in lib.read_json(run / 'findings.json')['items']}
assert [u['kind'] for u in r['unexplained']] == ['black_frame'], r['unexplained']
assert book['qc:S1:farm_flash_15-15']['state'] == 'repair' and 'made again since' in book['qc:S1:farm_flash_15-15']['why'], book
assert book['qc:S2:farm_black_frame_20-20']['state'] == 'open', book
calls = []
stub = types.ModuleType('closure')                                    # the ledger's owner (closure.py), where the install has it: its two functions are the writer
stub.add = lambda run_, source, shot, key, text, **kw: calls.append(('add', source, shot, key, kw['level'], kw['frames'], kw['version']))
stub.settle = lambda run_, fid, state, by, why: calls.append(('settle', fid, state, by))
sys.modules['closure'] = stub
before = (run / 'findings.json').read_bytes()
f = dict(kind='flash', shot='S1', shot_frames=[15, 15], why='one frame is brighter in one place')
qcact.ledger(run, [qcact.item('qc', f, 'address', 'left', 'qcj_f_S1_flash', 'a fault', 'S1b', 'farm_'),
                   qcact.item('qc', dict(f, shot_frames=[30, 30]), 'report', 'open', 'qcsort', 'nothing explains it', 'S1b', 'farm_')], note)
assert calls == [('add', 'qc', 'S1', 'farm_flash_15-15', 'address', [15, 15], 'S1b'), ('settle', 'qc:S1:farm_flash_15-15', 'left', 'qcj_f_S1_flash'),
                 ('add', 'qc', 'S1', 'farm_flash_30-30', 'report', [30, 30], 'S1b')], calls
assert (run / 'findings.json').read_bytes() == before, 'with closure.py in the install nothing is written beside it'
del sys.modules['closure']
print('ledger: a finding that is gone after the frames were made again is closed; with closure.py its add() and settle() are the writer')
print('PASS')
