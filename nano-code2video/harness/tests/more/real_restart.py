# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The check against real photographs is replayed from its files: a scene that is killed seven times ends as the
scene that was never killed, and `redo.py --from 4-shots` takes the checks of the shots' versions back with their stages.

Two runs of the stand-in scene with `real_check: "notes"` (the small pack, the stand-ins of _real_scene.py), in two
folders of the same name, so that both draw with the same seed:
  straight   made in one go.
  killed     the scheduler is killed just after the first index question was answered, after half the seats of the
             first set view's check, after half the seats of the elected version's check (they are handed out
             beside the votes of stage 4), before the record of stage 4 is written, before the record of stage 5,
             after half the seats of a finish's check and before the film; each time it is started again.
Shown: no seat of the check is handed out twice (the journal entry of a seat that was out before a kill is the one
it has at the end, no session folder was made again), the index is written once, every check has the same plan,
the same photographs, letters and seats in both runs, and the counts, the texts that were delivered and the choices
of the scene are the same.
Then the killed run is taken back to the start of stage 4 (redo.py): the checks of the versions, their seats and
their notes are moved away with the stages; the index, the photographs' numbers and the set views' checks stay and
are not asked again; the scene, started again, checks the new versions, writes the review of the fix session and
the notes of the packages again and ends with the same table.
"""
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _real as R  # noqa: E402

base = Path(tempfile.mkdtemp(prefix='real_restart-'))
straight, killed = base / 'straight' / 'run', base / 'killed' / 'run'
straight.parent.mkdir()
killed.parent.mkdir()
CONFIG = dict(real_check='notes')


def mine(n):
    return n.startswith('zr_')


def plain(run, obj):
    """A record without the run's own path, without the name the node gave an attempt's folder (drawn by chance) and
    without the readings of a clock."""
    def walk(v):
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items() if k not in ('born', 'drawn', 'at', 'asked_at')}
        return [walk(x) for x in v] if isinstance(v, list) else v
    return walk(json.loads(re.sub(r'/attempt-[A-Za-z0-9_]+/', '/attempt/', json.dumps(obj).replace(str(run), 'RUN'))))


def text(run, rel):
    return (run / rel).read_text().replace(str(run), 'RUN')


def leaves(v, path=()):
    if isinstance(v, dict):
        for k in sorted(v):
            yield from leaves(v[k], path + (str(k),))
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from leaves(x, path + (i,))
    else:
        yield path, v


def other(a, b):
    """The first places where two records differ, with both values."""
    x, y = dict(leaves(a)), dict(leaves(b))
    return [(k, x.get(k), y.get(k)) for k in sorted(set(x) | set(y), key=str) if x.get(k) != y.get(k)][:6]


def said(run):
    return [x.split('] ', 1)[1] for x in (run / 'sched.log').read_text().splitlines() if '] real check:' in x]


rc, out = R.scene(tree, straight, CONFIG)
R.ended(straight, rc, out)
j0, c0 = R.tasks(straight), R.checks(straight)
win = R.stage(straight, '4-shots')['shots']['S1']['winner']


def middle(key):
    tasks = c0[key][1]['tasks']
    return tasks[len(tasks) // 2]['name']


points = ['zr_ix_00', middle('look_S1'), middle('lock_' + win), 'before_4-shots', 'before_5-fix', middle('finish_S1'), 'before_7-film']
born = {}
for point in points:
    rc, out = R.scene(tree, killed, CONFIG, kill=point)
    assert rc != 0 and 'KILL' in out and not (killed / 'stop.flag').exists() and not (killed / 'failed.flag').exists(), (point, rc, out[-2500:])
    now = {n: t['born'] for n, t in R.tasks(killed).items() if mine(n)}
    again = sorted(n for n, b in born.items() if now.get(n) != b)
    assert not again, 'after the restart that was killed at %s these seats of the check were handed out again: %s' % (point, again[:6])
    if mine(point) and point != 'zr_ix_00':        # killed in the middle of a check: some of its seats are out, the others are still to come
        key = re.fullmatch(r'zr_(.+)_[lct]\d\d', point).group(1)
        names = [t['name'] for t in c0[key][1]['tasks']]
        out_now = [n for n in names if n in now]
        assert point in now and 0 < len(out_now) < len(names), (point, len(out_now), len(names))
        print('killed at %s: %d of the %d seats of %s were out' % (point, len(out_now), len(names), key), flush=True)
    elif point == 'zr_ix_00':
        assert 'zr_ix_01' not in now and not (killed / 'real' / 'index.json').exists(), 'the index was complete at the first kill'
    born = now
rc, out = R.scene(tree, killed, CONFIG)
R.ended(killed, rc, out)
j1, c1 = R.tasks(killed), R.checks(killed)
assert not [x for x in said(killed) + said(straight) if 'no prepared home' in x], 'the test scene ran out of prepared homes'
assert sorted(j1) == sorted(j0), (sorted(set(j1) ^ set(j0))[:10])
assert all(j1[n]['born'] == b for n, b in born.items()) and len(born) > 80 and not list((killed / 's').glob('*.old*')), 'a seat of the check was handed out twice'
for run in (straight, killed):
    assert sum('index of the reference pictures (judges)' in x for x in said(run)) == 1 and not [x for x in said(run) if 'left out' in x], said(run)
assert sorted(c1) == sorted(c0) and len(c0) >= 11, sorted(c0)
for key in sorted(c0):
    assert plain(killed, c1[key]) == plain(straight, c0[key]), ('the check %s has another plan, other photographs or other seats after the kills' % key,
                                                                 other(plain(straight, c0[key]), plain(killed, c1[key])))
t0, t1 = R.read(straight / 'reports' / 'real.json'), R.read(killed / 'reports' / 'real.json')
assert plain(killed, t1) == plain(straight, t0), ('the table differs after the kills', other(plain(straight, t0), plain(killed, t1)))
assert t1['totals']['judge_calls'] == len(R.judges(j1)) and t1['totals']['rate'] == .667, t1['totals']
for rel in ['real/pub/S1.md', 'real/pub/S2.md', 'real/shots/lock_%s/review.md' % win, 'reviews/S1.md', 'reviews/S2.md', 'notes/AA.md', 'notes/BB.md', 'notes/CC.md']:
    assert text(killed, rel) == text(straight, rel) and 'real photographs' in text(killed, rel), 'another text was delivered after the kills: ' + rel
assert R.picks(killed) == R.picks(straight), 'the kills changed a choice of the scene'

# ---------------------------------------------------------------- redo from stage 4
run = killed
early = {n: t['born'] for n, t in j1.items() if n.startswith(('zr_ix_', 'zr_look_', 'zr_m_look')) or n == 'zr_ref'}
late = sorted(n for n in j1 if mine(n) and n not in early)
index, table, section = (run / 'real' / 'index.json').read_bytes(), t1, text(run, 'real/shots/lock_%s/review.md' % win)
assert len(early) > 20 and len(late) > 60, (len(early), len(late))
t_redo = time.time()
p = subprocess.run([sys.executable, '-B', str(tree / 'redo.py'), str(run), '--from', '4-shots'], capture_output=True, text=True, timeout=300)
assert p.returncode == 0, (p.stdout[-1500:], p.stderr[-1500:])
moved = sorted(run.glob('redo-*'))
assert len(moved) == 1 and (moved[0] / 'real' / 'shots' / ('lock_' + win) / 'review.md').is_file() and (moved[0] / 'real' / 'shots' / 'notes.json').is_file(), p.stdout
assert not (run / 'real' / 'shots').exists() and not (run / 'notes').exists() and not (run / 'reviews').exists() and not (run / 'reports' / 'real.json').exists()
assert (run / 'real' / 'index.json').read_bytes() == index and (run / 'real' / 'pub' / 'REFERENCE.json').is_file() and (run / 'real' / 'set' / 'notes.json').is_file()
left = R.tasks(run)
assert not [n for n in late if n in left] and all(n in left for n in early) and all((moved[0] / 's' / n).is_dir() for n in late if not n.startswith('zr_m_')), 'the seats of the versions were not moved with their stages'
rc, out = R.scene(tree, run, CONFIG)
R.ended(run, rc, out)
j2, c2, t2 = R.tasks(run), R.checks(run), R.read(run / 'reports' / 'real.json')
assert not [x for x in said(run) if 'no prepared home' in x or 'left out' in x], said(run)
assert sorted(j2) == sorted(j0), ('other tasks after the redo', sorted(set(j2) ^ set(j0))[:12])
again = sorted(n for n, b in early.items() if j2[n]['born'] != b)
assert not again, 'the index or the set views were asked again after the redo: %s' % again[:8]
assert all(j2[n]['born'] > t_redo for n in late) and not list((run / 's').glob('*.old*')), 'a check of a version was not made again'
assert sum('index of the reference pictures' in x for x in said(run)) == 1
assert sorted(c2) == sorted(c0), sorted(c2)
for key in sorted(c0):
    assert plain(run, c2[key]) == plain(run, c1[key]), ('the check %s drew otherwise after the redo' % key, other(plain(run, c1[key]), plain(run, c2[key])))
assert plain(run, t2) == plain(run, table), ('the table differs after the redo', other(plain(run, table), plain(run, t2)))
assert text(run, 'real/shots/lock_%s/review.md' % win) == section and text(run, 'reviews/S1.md').endswith(section), 'the review of the fix session was not written again'
assert (run / 's' / 'S1fix' / 'inputs' / 'REVIEW.md').read_text().replace(str(run), 'RUN').endswith(section)
for pid in ('AA', 'BB', 'CC'):
    note = text(run, 'notes/%s.md' % pid)
    assert note.count('## Against real photographs: shot S1,') == 1 and note.count('## Against real photographs: shot S2,') == 1, 'the notes of %s were not written again, or twice' % pid
assert R.picks(run) == R.picks(straight), 'the redo changed a choice of the scene'
print('real_restart ok: killed at %s and started again: the same %d tasks (%d seats of the check, none handed out twice), the same plans, counts, texts and choices; '
      'redo from 4-shots moved %d seats of the versions and kept %d of the index and the set views; made again, the same table' % (points, len(j1), len(R.judges(j1)), len(late), len(early)))
