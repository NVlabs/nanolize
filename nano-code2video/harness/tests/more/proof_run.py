# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The proof run of a scene on a made-up finished run (proofrun.py, kit/proofs.py `all`), with Blender on the CPU.

    python proof_run.py TREE        exit 0 = pass

The run (tests/more/_proof_scene.py): two shots that share one data folder on the scene's clock, S1 (24 frames) and
S2 (48 frames); each has a lock folder with its saved file, the data, the program and a check.json that carries
the three data rules; the farm's frames of both (72 pictures, rendered here, small); a film of them with a tone;
the chosen data in RUN/set and RUN/hand, and its pinned map in RUN/data/choice.json and in the record of stage 2.

1. The operator's command, `proofrun.py RUN --no-box`: RUN/proof has PROOF.md, proof.json, the plots, the track of
   each shot and the telemetry of each shot, alone and beside the film with the film's sound. The report says that
   the bytes read are the pinned ones, that the locks' data rules hold, that the program gives the same data twice
   and the data of the film, that the step rates converge, that the mount rings at the frequency and damping the
   program states, that a bump taken away changes the data from its moment on, that the stated ranges hold, and
   that the picture of both shots follows the data. The telemetry of S2 begins at the scene's second 1 (24 frames
   of S1 come before it) and stands beside the film from its 25th picture on.
2. A pinned map that names other bytes: the report says "NOT the pinned bytes" and counts it as not as expected.
3. A run that is locked and not rendered (no farm): the picture check renders its own burst of frames.
4. Inside a scene (config `proof`): off, or a contract without `data`: no task, no file. On: one CPU task with the
   run's folders read-only; while it runs the note says `late`; carried out in the task's own environment its
   report arrives in RUN/proof; an earlier report is set aside; a second start hands out nothing new;
   `proofrun.py RUN --collect` copies a report that came late.
Nothing here is about any film."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403  (a private run: lib.C.RUN, run, write, record, kit, root, tree, ff)
import c2vtree  # noqa: E402,F401

sys.path.insert(0, str(tree / 'kit'))
sys.path.insert(0, str(tree / 'tests' / 'more'))
import _proof_scene as ps  # noqa: E402
import proofrun            # noqa: E402
import proofs              # noqa: E402
import telemetry           # noqa: E402

exe = proofs.find_blender()
assert exe, 'no blender on this node'
py = sys.executable
said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))     # noqa: E731
t_all = time.time()

# ---------------------------------------------------------------- the made-up run
made = ps.finished_run(exe, py, run, ff)
con, locks, groups, pin, film_rec, farm = made['contract'], made['locks'], made['groups'], made['pin'], made['film_record'], run / 'farm'
assert len(list((farm / 'out').glob('1*.png'))) == 24 and len(list((farm / 'out').glob('2*.png'))) == 48
assert proofs.bytes_used(run / 'set' / 'data', run / 'set' / 'simulate.py') == pin      # the names and digests a scene pins its data under
assert sorted(pin) == ['data/META.json', 'data/channels.npz', 'data/events.jsonl', 'simulate.py']
print('the run: two locks, 72 frames and a film made in %.0f s' % (time.time() - t_all))


def count(path):
    p = subprocess.run([ff, '-v', 'error', '-i', str(path), '-map', '0:v:0', '-vf', 'scale=16:16', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                       capture_output=True, timeout=600)
    assert p.returncode == 0 and len(p.stdout) % 256 == 0, p.stderr[-300:]
    return len(p.stdout) // 256


def operator(*args, out=None):
    p = subprocess.run([py, str(c2vtree.find('proofrun.py', tree)), *[str(a) for a in args], '--no-box', '--minutes', '12'] + (['--out', str(out)] if out else []),
                       capture_output=True, text=True, timeout=800)
    return p.returncode, p.stdout + p.stderr


# ---------------------------------------------------------------- 1. the operator's command
t0 = time.time()
rc, text = operator(run)
out = run / 'proof'
assert rc == 0 and (out / 'PROOF.md').is_file(), text[-2500:] + (out / 'work' / 'out' / 'proof.log').read_text()[-3000:] if (out / 'work').exists() else text[-2500:]
rep, done, state = (json.loads((out / n).read_text()) for n in ('proof.json', 'done.json', 'state.json'))
md = (out / 'PROOF.md').read_text()
res = rep['results']
for r in res:
    print('  %-10s %-16s %s' % (r['kind'], {True: 'as expected', False: 'NOT AS EXPECTED', None: 'a report'}[r.get('ok')], (r.get('error') or r['title'])[:110]))
by = {}
for r in res:
    by.setdefault(r['kind'], []).append(r)
one = lambda kind, word='': next(r for r in by[kind] if word in r['title'])      # noqa: E731
assert not any(r.get('error') for r in res), [(r['title'], r['error']) for r in res if r.get('error')]
assert done['failed'] == [] and done['ok'] is True and state['state'] == 'done' and state['ok'] is True and done['shots'] == ['S1', 'S2'], done['failed']
assert done['bytes'] == pin and state['bytes'] == pin                                          # which bytes it used, in the summary too
b = one('bytes')
assert b['ok'] is True and b['record'] == 'data/choice.json' and all(r['state'] == 'the pinned bytes' and r['sha256'] == pin[r['file']] for r in b['rows'])
assert len(b['rows']) == 4 and 'all 4 files are the pinned bytes' in b['says'] and 'the pinned bytes' in md
lk = one('lock')
assert lk['ok'] is True and [r['shot'] for r in lk['rows']] == ['S1', 'S2'] and all(r['data_match_ok'] is True for r in lk['rows']), lk
assert one('program', 'twice')['ok'] is True and one('program', 'film was made from')['ok'] is True
rd = one('ringdown')
assert rd['ok'] is True and 2.9 < rd['hz'] < 3.1 and 0.07 < rd['zeta'] < 0.09, (rd['hz'], rd['zeta'])
cv = one('converge')
assert cv['ok'] is True and cv['rate'] == 480.0, cv['says']
causes = by['cause']
assert len(causes) == 2 and all(c['ok'] is True for c in causes), [c['says'] for c in causes]
first = {r['channel']: r['first'] for r in causes[0]['rows']}
assert all(0 <= first[k] - 1.3 <= 2 / 480.0 for k in ('cam', 'swing', 'load')), first       # 1.2 s of the scene is 1.3 s of the run (t0 = -0.1)
assert len(by['ranges']) == 2 and all(r['ok'] is True for r in by['ranges']), [r['says'] for r in by['ranges']]
assert any(len(r['rows']) == 3 for r in by['ranges']), 'the three ranges the contract states were measured'
pics = by['picture']
assert [p['shot'] for p in pics] == ['S1', 'S2'] and all(p['ok'] is True for p in pics), [p['says'] for p in pics]
assert pics[0]['pairs'] == 23 and pics[1]['pairs'] == 47 and pics[0]['pictures']['kind'] == 'farm' and pics[1]['track']['frames_before'] == 24
for p in pics:
    v = [r['verdict'] for r in p['rows']]
    assert v.count('goes with the data') >= 8 and 'moved by something else' not in v, (p['shot'], v)
tele = by['telemetry']
assert [t['title'][-2:] for t in tele] == ['S1', 'S2'] and all(t['covered'] is True and t['film'] and t['beside'] for t in tele), tele
assert tele[0]['rows'] + (tele[0]['left_out'] or []) == ['cam[2]', 'cam[3]', 'swing', 'load'] and len(tele[0]['rows']) >= 3 and '1.000 s to 2.958 s' in tele[1]['says'] and '0.000 s to 0.958 s' in tele[0]['says'], tele[1]['says']
for sid, n in (('S1', 24), ('S2', 48)):
    d = out / ('telemetry_' + sid)
    assert count(d / 'telemetry.mp4') == n and count(d / 'beside.mp4') == n and not list(d.glob('[0-9]*.png')), sid
    assert telemetry.probe(ff, d / 'telemetry.mp4') == (1920, 480, False) and telemetry.probe(ff, d / 'beside.mp4')[2] is True, 'the film\'s sound is kept'
    assert json.loads((out / ('track_%s.json' % sid)).read_text())['shot'] == sid
bw, bh, _ = telemetry.probe(ff, out / 'telemetry_S2' / 'beside.mp4')
assert bw == 1920 and bh > 480, (bw, bh)


def top_of(path, k, w, h):
    """Picture k of a film, its upper part scaled to the film's own small size, grey."""
    raw = subprocess.run([ff, '-v', 'error', '-i', str(path), '-vf', 'select=eq(n\\,%d),crop=iw:%d:0:0,scale=320:180' % (k, h), '-frames:v', '1',
                          '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, timeout=120).stdout
    return np.frombuffer(raw, np.uint8).astype(float)


import numpy as np  # noqa: E402
joined = top_of(out / 'telemetry_S2' / 'beside.mp4', 0, bw, bh - 480)                     # its first picture is the film's 25th
d24, d0 = np.abs(joined - top_of(run / 'film' / 'film_1080.mp4', 24, 320, 180)).mean(), np.abs(joined - top_of(run / 'film' / 'film_1080.mp4', 0, 320, 180)).mean()
assert d24 < d0 and d24 < 12, (d24, d0)
assert len(list((out / 'proof').glob('*.png'))) >= 6 and all(telemetry.read_png(p).shape[2] == 3 for p in (out / 'proof').glob('*.png'))
assert not (out / 'work').exists() and not (out / 'box').exists() and '| test | result | what it says |' in md and '## 1. The bytes this proof read' in md
print('operator: %d tests, none against, in %.0f s (the task itself %.0f s); picture S2: correlation %s' % (
    done['tests'], time.time() - t0, done['seconds'], ', '.join('%.3f' % r['corr'] for r in pics[1]['rows'][:5])))
if os.environ.get('PROOF_KEEP'):                           # a copy to look at, when the test is run by hand
    shutil.copytree(out, os.environ['PROOF_KEEP'])

# ---------------------------------------------------------------- 2. other bytes than the pinned ones
write(run / 'data' / 'choice.json', dict(chosen='lead', provisional=False, pin=dict(pin, **{'simulate.py': '0' * 64})))
rc, text = operator(run, '--no-program', '--no-picture', '--no-telemetry', out=root / 'tamper')
rep2 = json.loads((root / 'tamper' / 'proof.json').read_text())
b2 = next(r for r in rep2['results'] if r['kind'] == 'bytes')
assert rc == 0 and b2['ok'] is False and 'NOT what was read: simulate.py (NOT the pinned bytes)' in b2['says'], b2['says']
# the locks were made of the bytes the run pinned before: their pin is no longer the run's, and that is said too
assert rep2['failed'] == ['The bytes this proof read', 'What the lock said about the data'], rep2['failed']
assert 'NOT the pinned bytes' in (root / 'tamper' / 'PROOF.md').read_text() and 'pin (ANOTHER)' in (root / 'tamper' / 'PROOF.md').read_text()
assert [r['kind'] for r in rep2['results']] == ['bytes', 'lock', 'ranges'], [r['kind'] for r in rep2['results']]
write(run / 'data' / 'choice.json', dict(chosen='lead', provisional=False, pin=pin))
# a run without the scheduler's file: the record of stage 2 has the same map
(run / 'data' / 'choice.json').rename(root / 'choice.json')
assert proofs.pinned(run) == dict(map=pin, record='stage/2-build.json')
(root / 'choice.json').rename(run / 'data' / 'choice.json')
print('tampered pin: %s' % b2['says'][-90:])

# ---------------------------------------------------------------- 3. locked, not rendered: a burst
run2 = root / 'run2'
for d in ('hand', 'set', 'stage'):
    (run2 / d).mkdir(parents=True)
shutil.copytree(run / 'set' / 'data', run2 / 'set' / 'data')
shutil.copyfile(run / 'set' / 'simulate.py', run2 / 'set' / 'simulate.py')
write(run2 / 'hand' / 'contracts.json', con)
write(run2 / 'config.json', dict(mode='team'))
write(run2 / 'stage' / '5-fix.json', dict(shots={sid: dict(version=g['version'], blend=g['blend'], dir=str(locks[sid])) for sid, g in zip(('S1', 'S2'), groups)}))
rc, text = operator(run2, '--shot', 'S2', '--no-program', '--no-telemetry', '--burst', '24')
rep3 = json.loads((run2 / 'proof' / 'proof.json').read_text())
p3 = next(r for r in rep3['results'] if r['kind'] == 'picture')
assert rc == 0 and p3['ok'] is True and p3['pairs'] == 23 and 'burst' in p3['pictures']['kind'] and p3['track']['frames_before'] == 24, (text[-800:], p3.get('says'))
assert next(r for r in rep3['results'] if r['kind'] == 'bytes')['ok'] is None and not list((run2 / 'proof').glob('burst_*'))      # nothing is pinned there
print('locked run: %s' % p3['says'][:150])

# ---------------------------------------------------------------- 4. inside a scene
def boom(*a, **k):
    raise AssertionError('a task was handed out with the proof off')


before = sorted(p.name for p in run.iterdir())
assert proofrun.begin(run, farm, run / 'hand' / 'contracts.json', dict(proof=False), task=boom, log=note) is None
assert proofrun.begin(run, farm, run / 'hand' / 'contracts.json', {}, task=boom, log=note) is None and proofrun.collect(run, {}, log=note) is None
assert said == [] and sorted(p.name for p in run.iterdir()) == before and not list((run / 'tasks').glob('*')), said
plain = root / 'plain.json'
write(plain, {k: v for k, v in con.items() if k != 'data'})
assert proofrun.begin(run, farm, plain, dict(proof=True), task=boom, log=note) is None and 'no block `data`' in said[-1], said
assert proofrun.collect(run, dict(proof=True), log=note) is None                              # nothing was handed out: nothing to note
cfg = dict(proof=True, proof_min=20)
assert proofrun.begin(run, farm, run / 'hand' / 'contracts.json', cfg, log=note) == 'proof_scene', said
t = lib.read_json(run / 'tasks' / 'proof_scene.json')
assert t['kind'] == 'cmd' and t['ngpu'] == 0 and t['minutes'] == 20 and 'kit/proofs.py all SPEC.json out' in t['cmd'], t
mounts = dict(r.split(':')[::-1] for r in t['ro'])
assert {k: mounts[k] for k in ('frames', 'film', 'stage', 'data_from')} == {k: str(v.resolve()) for k, v in dict(
    frames=farm / 'out', film=run / 'film', stage=run / 'stage', data_from=run / 'set').items()}, mounts
assert (run / 'q' / 'todo' / 'c_proof_scene.json').exists(), 'the task waits for a CPU place'
aside = sorted(p.name for p in run.glob('proof-before-*'))
assert len(aside) == 1 and (run / aside[0] / 'PROOF.md').is_file() and not (run / 'proof' / 'PROOF.md').exists(), 'the operator\'s earlier report is set aside'
spec = lib.read_json(run / 'proof' / 'SPEC.json')
assert spec['film_wait_s'] == 600 and spec['film_ready'] == 'stage/7-film.json' and spec['film'] == 'film/film_1080.mp4' and spec['pinned']['map'] == pin
assert [(s['id'], s['frames_before'], s['film_start'], s['led']) for s in spec['shots']] == [('S1', 0, 0, True), ('S2', 24, 24, True)], spec['shots']
late = proofrun.collect(run, cfg, log=note)
assert late['state'] == 'late' and lib.read_json(run / 'proof' / 'state.json')['state'] == 'late' and not (run / 'proof' / 'PROOF.md').exists(), late
assert lib.read_json(run / 'stage' / '7-film.json') == film_rec, 'the record of the film stage is not touched'
d = run / 's' / 'proof_scene'
env = dict(os.environ, HOME=str(d), PATH=str(Path.home() / 'bin') + ':' + os.environ['PATH'])
for k in ('kit', 'blender'):
    (d / k).symlink_to(kit() if k == 'kit' else Path.home() / k)
if (d / 'inputs').exists():
    shutil.copytree(d / 'inputs', d / 'gen')
    (d / 'work').unlink()
    (d / 'work').symlink_to('gen')
for ro in t['ro']:
    path, rel = ro.split(':')
    (d / 'work' / rel).symlink_to(path)
t0 = time.time()
p = subprocess.run(['bash', '-c', t['cmd']], env=env, capture_output=True, text=True, timeout=800)
record(d, p.returncode)
assert p.returncode == 0 and (d / 'work' / 'out' / 'done.json').is_file(), p.stderr[-800:] + (d / 'work' / 'out' / 'proof.log').read_text()[-2500:]
got = proofrun.collect(run, cfg, log=note)
assert got['state'] == 'done' and got['ok'] is True and got['failed'] == [] and got['bytes'] == pin and got['tests'] == done['tests'], got
assert (run / 'proof' / 'PROOF.md').is_file() and (run / 'proof' / 'telemetry_S2' / 'beside.mp4').is_file() and (run / 'proof' / 'track_S1.json').is_file()
assert lib.read_json(run / 'proof' / 'state.json') == got and lib.read_json(run / 'stage' / '7-film.json') == film_rec
n_tasks = len(list((run / 'tasks').glob('*')))
(run / 'q' / 'todo' / 'c_proof_scene.json').unlink()      # a node took the task from the queue when it ran it
assert proofrun.begin(run, farm, run / 'hand' / 'contracts.json', cfg, log=note) == 'proof_scene' and len(list((run / 'tasks').glob('*'))) == n_tasks, said[-1]
assert not (run / 'q' / 'todo' / 'c_proof_scene.json').exists() and len(list(run.glob('proof-before-*'))) == 1, 'a second start hands out nothing new'
assert proofrun.collect(run, cfg, log=note) == got
# what goes wrong is noted and nothing is raised
assert proofrun.begin(run, farm, run / 'hand' / 'contracts.json', dict(proof=True, proof_min='x'), task=lambda *a, **k: 1 / 0, log=note) is None
assert 'not started' in said[-1], said[-1]
bad = root / 'bad'
bad.mkdir()
(bad / 'done.json').write_text('{ not json')
assert proofrun.collect(run, cfg, result=bad, log=note)['state'] == 'no report'
# a report that came after the scene had ended: the operator copies it
shutil.rmtree(run / 'proof')
p = subprocess.run([py, str(c2vtree.find('proofrun.py', tree)), str(run), '--collect'], capture_output=True, text=True, timeout=120)
assert p.returncode == 0 and (run / 'proof' / 'PROOF.md').is_file() and lib.read_json(run / 'proof' / 'state.json')['state'] == 'done', p.stdout + p.stderr
# an answer of another attempt is not this one's: the command says so in its own words, in a process of its own
d_task = run / 's' / 'proof_scene'
was = (d_task / 'work').readlink()
(d_task / 'other').mkdir()
(d_task / 'work').unlink()
(d_task / 'work').symlink_to('other')
p = subprocess.run([py, str(c2vtree.find('proofrun.py', tree)), str(run), '--collect'], capture_output=True, text=True, timeout=120)
st = lib.read_json(run / 'proof' / 'state.json')
assert p.returncode == 1 and st['state'] == 'invalid' and 'no admitted proof generation' in st['error'], (p.stdout + p.stderr, st)
assert 'rejecting evidence proof_scene' in p.stdout and 'TypeError' not in p.stdout + p.stderr, p.stdout + p.stderr       # the reason, not an error of the program
(d_task / 'work').unlink()
(d_task / 'work').symlink_to(was)
print('scene: off writes nothing; on: one CPU task, late, then the report in RUN/proof (%d tests, %.0f s in the task\'s environment)' % (got['tests'], time.time() - t0))
print('PASS %.0f s' % (time.time() - t_all))
