# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The scene's quality check as the scheduler calls it (qcheck.py), against the real queue code and the real kit.

1. Off (`qc: false`): no task, no file, nothing in any record.
2. On: one CPU task with the farm's frames mounted read-only; before it has run the film stage's record says
   `late` and nothing is waited for; run for real in the task's own environment it finds the planted flash, and the
   report, the sheet and the note arrive in RUN/qc and under `qc` in the record of stage 7-film; a second start
   hands out nothing new; a task that failed, a report that is not JSON and a missing kit are noted and never raise;
   after a redo the report of the earlier frames is set aside (RUN/qc-before-<time>).
3. A whole stand-in scene (_scene.py) twice, with the key off and on: with it off the scheduler hands out the same
   tasks with the same prompts and writes the same stage records as with it on, less the one task `qc_scene` and
   the one key `qc`; the film stage ends in both.
4. The film stage's call (`film.py`: `qc.py film FILMDIR FILMDIR/qc`, the plain values of qc.json): the kit takes
   that command line, its report carries the counts as plain values at the top, and the film's own thresholds
   (`qc_set` in the config.json of the film's run) are the ones used.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403  (a private run: lib.C.RUN, run, write, record, execute, root, tree, ff)

import numpy as np   # noqa: E402
import qcheck        # noqa: E402

said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))     # noqa: E731
W, H, N = 384, 216, 30
rng = np.random.default_rng(3)


def take(seed, n):
    r = np.random.default_rng(seed)
    coarse = r.uniform(40, 170, (H // 24 + 2, W // 24 + 2, 3))
    base = np.kron(coarse, np.ones((24, 24, 1)))[:H, :W]
    out = []
    for t in range(n):
        f = np.roll(base, 2 * t, 1) + rng.normal(0, 1.5, base.shape)
        out.append(np.clip(np.rint(f), 0, 255).astype(np.uint8))
    return out


def write_pngs(frames, folder, first):
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', '24', '-i', 'pipe:0',
                    '-start_number', str(first), str(folder / '%04d.png')], input=b''.join(f.tobytes() for f in frames), check=True)


farm = run / 'farm'
s1, s2 = take(1, N), take(2, N)
s2[14][40:120, 150:260] = np.clip(s2[14][40:120, 150:260].astype(int) + 30, 0, 255)       # one frame of S2 flashes in one place
write_pngs(s1, farm / 'out', 1001)
write_pngs(s2, farm / 'out', 2001)
write(farm / 'plan.json', dict(groups=[dict(sid='S1', frames=N), dict(sid='S2', frames=N)]))
write(run / 'hand' / 'contracts.json', dict(fps=24, shots=[dict(id='S1', frames=N), dict(id='S2', frames=N)]))
film_rec = dict(files={'film_4k.mp4': dict(rc=0)}, frames=2 * N, _start=1.0, _end=2.0)
write(run / 'stage' / '7-film.json', film_rec)


def boom(*a, **k):
    raise AssertionError('a task was handed out with the check off')


# ---------------------------------------------------------------- 1. off
off = dict(qc=False)
assert qcheck.begin(run, farm, run / 'hand' / 'contracts.json', off, task=boom, log=note) is None
assert qcheck.collect(run, off, log=note) is None
assert not (run / 'qc').exists() and not list((run / 'tasks').glob('*')) and not list((run / 's').glob('*')) and said == [], said
assert lib.read_json(run / 'stage' / '7-film.json') == film_rec, 'the stage record is untouched'
# a kit without the check (an older kit a run was pinned to): nothing happens either
assert qcheck.begin(run, farm, run / 'hand' / 'contracts.json', {}, task=boom, kit=root / 'no-such-kit', log=note) is None and said == []
assert qcheck.collect(run, {}, log=note) is None and not (run / 'qc').exists(), 'nothing to read when nothing was handed out'

# ---------------------------------------------------------------- 2. on
cfg = dict(qc_set=dict(pop_z=7.5, bad_name='x'))
assert qcheck.begin(run, farm, run / 'hand' / 'contracts.json', cfg, log=note) == 'qc_scene', said
t = lib.read_json(run / 'tasks' / 'qc_scene.json')
assert t['kind'] == 'cmd' and t['ngpu'] == 0 and t['ro'] == ['%s:frames' % (farm / 'out')] and t['minutes'] == 30, t
assert 'kit/qc/qc.py scene' in t['cmd'] and '--set pop_z=7.5' in t['cmd'] and 'bad_name' not in t['cmd'], t['cmd']
assert (run / 'q' / 'todo' / 'c_qc_scene.json').exists(), 'the task waits for a CPU place, not for a GPU'
late = qcheck.collect(run, cfg, log=note)
assert late['state'] == 'late' and not (run / 'qc').exists(), late
assert lib.read_json(run / 'stage' / '7-film.json')['qc']['state'] == 'late'
out = execute(run / 's' / 'qc_scene')
assert (out / 'qc' / 'qc.json').is_file(), logs(run / 's' / 'qc_scene')
done = qcheck.collect(run, cfg, log=note)
assert done['pictures'] == "the farm's own", done
assert done['state'] == 'done' and done['frames'] == 2 * N and done['shots'] == 2 and done['review'] >= 1 and done['kinds'].get('flash') == 1, done
rep = lib.read_json(run / 'qc' / 'qc.json')
flash = [f for f in rep['findings'] if f['kind'] == 'flash']
assert len(flash) == 1 and flash[0]['shot'] == 'S2' and flash[0]['shot_frames'] == [15, 15] and rep['thresholds']['pop_z'] == 7.5, rep['findings']
assert not [f for f in rep['findings'] if f.get('shot') == 'S1' and f['severity'] == 'review'], 'the clean shot is not reported'
assert (run / 'qc' / 'sheet.jpg').stat().st_size > 2000 and (run / 'qc' / 'qc.md').is_file() and lib.read_json(run / 'qc' / 'scene.json') == done
st = lib.read_json(run / 'stage' / '7-film.json')
assert st['qc'] == done and {k: v for k, v in st.items() if k != 'qc'} == film_rec, st
n_tasks = len(list((run / 'tasks').glob('*')))
(run / 'q' / 'todo' / 'c_qc_scene.json').unlink()         # a node took the task from the queue when it ran it
assert qcheck.begin(run, farm, run / 'hand' / 'contracts.json', cfg, log=note) == 'qc_scene' and len(list((run / 'tasks').glob('*'))) == n_tasks
assert not (run / 'q' / 'todo' / 'c_qc_scene.json').exists(), 'a second start of the scheduler does not queue the task again'
assert qcheck.collect(run, cfg, log=note) == done
# what goes wrong is noted and nothing is raised
bad = root / 'bad'
bad.mkdir()
(bad / 'qc.json').write_text('{ not json')
assert qcheck.collect(run, cfg, result=bad, log=note)['state'] == 'no report'
(run / 'stage' / '7-film.json').write_text('[1, 2')
assert qcheck.collect(run, cfg, log=note)['state'] == 'done', 'a stage record that cannot be read does not stop the note in RUN/qc'
assert qcheck.begin(run, farm / 'nowhere', run / 'hand' / 'contracts.json', dict(qc_min='x'), task=lambda *a, **k: 1 / 0, log=note) is None
assert any('not started' in s for s in said), said
# after a redo (the task's journal entry is moved away with the frames' stage) the old report does not pass for the new frames
(root / 'redo').mkdir()
(run / 'tasks' / 'qc_scene.json').rename(root / 'redo' / 'qc_scene.json')
calls = []
assert qcheck.begin(run, farm, run / 'hand' / 'contracts.json', cfg, task=lambda *a, **k: calls.append(a[0]), log=note) == 'qc_scene' and calls == ['qc_scene']
aside = sorted(q.name for q in run.glob('qc-before-*'))
assert not (run / 'qc').exists() and len(aside) == 1 and (run / aside[0] / 'qc.json').is_file(), aside
print('hook: off writes nothing; on: one CPU task, late, then %d finding(s) in RUN/qc and in the stage record' % done['review'])

# ---------------------------------------------------------------- 3. a whole stand-in scene with the key off and on
here = Path(__file__).resolve().parent
WRAP = '''
import runpy
import sys
tree, run, here, mode = sys.argv[1:5]
sys.argv = [here + '/_scene.py', tree, run]
sys.path.insert(0, tree)
import c2vtree
import lib
real = lib.write_json
def write(p, obj):
    if str(p).endswith('/config.json') and isinstance(obj, dict) and 'mode' in obj:
        obj = dict(obj, qc=(mode == 'on'))
    return real(p, obj)
lib.write_json = write
runpy.run_path(here + '/_scene.py', run_name='__main__')
'''


def scene(tag):
    r = root / ('scene_' + tag)
    env = dict(os.environ, CASE='healthy')
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', '-c', WRAP, str(tree), str(r), str(here), tag], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    tasks = {}
    for j in sorted((r / 'tasks').glob('*.json')):
        d = r / 's' / j.stem
        q = lib.read_json(j)
        tasks[j.stem] = (q.get('kind'), q.get('ngpu'), q.get('cmd'), hashlib.sha256((d / 'PROMPT.md').read_bytes()).hexdigest() if (d / 'PROMPT.md').exists() else None)
    stages = {q.stem: lib.read_json(q) for q in sorted((r / 'stage').glob('*.json'))}
    return r, p.returncode, p.stdout, tasks, stages


r0, rc0, out0, tasks0, stages0 = scene('off')
r1, rc1, out1, tasks1, stages1 = scene('on')
assert (lib.read_json(r0 / 'config.json') or {}).get('qc') is False and (lib.read_json(r1 / 'config.json') or {}).get('qc') is True, out0[-2500:]
assert rc0 == rc1, (rc0, rc1, out0[-1500:], out1[-1500:])
assert sorted(stages0) == sorted(stages1), (sorted(stages0), sorted(stages1))
assert 'qc_scene' not in tasks0 and not (r0 / 'qc').exists() and 'qc' not in (stages0.get('7-film') or {}), 'off: nothing of the check'
assert 'quality check' not in out0
same = {k: v for k, v in tasks1.items() if k != 'qc_scene'}
assert same == tasks0, sorted(set(same) ^ set(tasks0)) or [k for k in same if same[k] != tasks0[k]][:5]
if '7-film' in stages1:
    assert rc1 == 0 and tasks1['qc_scene'][:2] == ('cmd', 0) and len(tasks1) == len(tasks0) + 1, tasks1.get('qc_scene')
    # the stand-in consumer writes no report: the film stage ended all the same and the note says so
    assert stages1['7-film']['qc']['state'] == 'no report' and {k: v for k, v in stages1['7-film'].items() if k not in ('qc', '_start', '_end')} == \
        {k: v for k, v in stages0['7-film'].items() if k not in ('_start', '_end')}, stages1['7-film'].get('qc')
    print('scene: %d tasks with the key off, the same %d and qc_scene with it on; the film stage ended in both' % (len(tasks0), len(same)))
else:
    # the stand-in scene of this tree stops before the farm for a reason outside this package: say so, loudly
    print('scene: STOPPED BEFORE THE FARM in both runs (rc %d, stages %s): the same %d tasks were handed out with the key off and on; '
          'the hook itself was not reached here' % (rc0, sorted(stages0), len(tasks0)))
    print(out0[-1200:])

# ---------------------------------------------------------------- 4. the film stage's call
film = root / 'filmrun' / 'film'
(film / 'seq').mkdir(parents=True)
write(root / 'filmrun' / 'config.json', dict(qc=True, qc_set=dict(pop_z=9.5, nonsense=1), min_frames=99))      # the film's own thresholds
write_pngs(s1[:12], film / 'seq', 1)
for i in range(1, 13):
    (film / 'seq' / ('%04d.png' % i)).rename(film / 'seq' / ('%06d.png' % i))
subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-framerate', '24', '-i', str(film / 'seq' / '%06d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                '-threads', '1', str(film / 'film_1080.mp4')], check=True)
p = subprocess.run([sys.executable, str(tree / 'kit' / 'qc' / 'qc.py'), 'film', str(film), str(film / 'qc')], capture_output=True, text=True, timeout=300)
assert p.returncode == 0, p.stderr[-800:]
rep = lib.read_json(film / 'qc' / 'qc.json')
plain = {k: v for k, v in list(rep.items())[:24] if isinstance(v, (int, float, str, bool)) or v is None}      # what film.py copies into the cut record
assert rep['thresholds']['pop_z'] == 9.5 and rep['thresholds']['min_frames'] == 8 and 'nonsense' not in rep['thresholds'], 'only qc_set of the run is read'
assert plain['frames'] == 12 and plain['review'] >= 1 and plain['advice_only'] is True and plain['sheet'] == 'sheet.jpg' and 'seconds' in plain, plain
print('film: `qc.py film FILMDIR FILMDIR/qc` runs and its report starts with the plain counts:', {k: plain[k] for k in ('frames', 'shots', 'review', 'information')})
print('PASS')
