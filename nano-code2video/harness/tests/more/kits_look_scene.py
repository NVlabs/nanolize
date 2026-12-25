# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The look after the farm in a whole stand-in scene (_scene.py; lookfarm.py and its lines in sched.py).

1. Off. A scene without the key and a scene with `film_look: null` hand out the same tasks with the same prompts and
   commands, write the same stage records (the same keys in every stage, no `look` in the film stage's) and leave the same
   files in farm/out, the encode's input; nothing of the path exists (farm/exr, farm/plain, farm/look.json).
2. On, without room: with `film_look: "none"` and a margin no file system has, the scene waits before the farm opens
   (exit 2, RUN/blocked.json at stage 6-farm with the ways on); no farm was opened.
3. On, and the pass cannot run: after `--resume` with the margin taken away the stand-in farm renders its PNGs
   (no EXR, as a farm worker of an older install would): the pass fails, the film stage ends all the same from the
   farm's own pictures, the same tasks as in 1 were handed out, and the record of stage 7-film says what happened.

    python kits_look_scene.py TREE        exit 0 = pass
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import gate  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='kits_look_scene-'))
WRAP = '''
import json
import runpy
import sys
tree, run, here, extra = sys.argv[1:5]
sys.argv = [here + '/_scene.py', tree, run] + sys.argv[5:]
sys.path.insert(0, tree)
import c2vtree
import lib
real = lib.write_json
def write(p, obj):
    if str(p).endswith('/config.json') and isinstance(obj, dict) and 'mode' in obj:
        obj = dict(obj, **json.loads(extra))
    return real(p, obj)
lib.write_json = write
runpy.run_path(here + '/_scene.py', run_name='__main__')
'''


def read(p):
    return json.loads(Path(p).read_text())


def scene(tag, extra, *args):
    r = root / tag
    env = dict(os.environ, CASE='healthy')
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', '-c', WRAP, str(tree), str(r), str(here), json.dumps(extra), *args], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=800)
    tasks = {}
    for j in sorted((r / 'tasks').glob('*.json')):
        d, q = r / 's' / j.stem, read(j)
        tasks[j.stem] = (q.get('kind'), q.get('ngpu'), q.get('cmd'), hashlib.sha256((d / 'PROMPT.md').read_bytes()).hexdigest() if (d / 'PROMPT.md').exists() else None)
    stages = {q.stem: read(q) for q in sorted((r / 'stage').glob('*.json'))}
    out = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((r / 'farm' / 'out').glob('*'))} if (r / 'farm' / 'out').is_dir() else {}
    return r, p.returncode, p.stdout, tasks, stages, out


def film(stages, r, drop=()):
    """The record of the film stage without its clock, with the run's own folder named RUN."""
    rec = {k: v for k, v in stages['7-film'].items() if k not in ('_start', '_end') + tuple(drop)}
    return json.loads(json.dumps(rec).replace(str(r), 'RUN'))


def nothing(r):
    return not (r / 'farm' / 'exr').exists() and not (r / 'farm' / 'plain').exists() and not (r / 'farm' / 'look.json').exists()


# ---------------------------------------------------------------- 1. off
r0, rc0, out0, tasks0, stages0, farm0 = scene('absent', {})
r1, rc1, out1, tasks1, stages1, farm1 = scene('null', dict(film_look=None))
assert 'film_look' not in read(r0 / 'config.json') and read(r1 / 'config.json')['film_look'] is None
assert rc0 == rc1 == 0 and '7-film' in stages0, (rc0, rc1, sorted(stages0), out0[-2500:])
assert tasks0 == tasks1, sorted(set(tasks0) ^ set(tasks1)) or [k for k in tasks0 if tasks0[k] != tasks1[k]][:5]
assert {k: sorted(v) for k, v in stages0.items()} == {k: sorted(v) for k, v in stages1.items()}, 'the same stage records'
assert 'look' not in stages0['7-film'] and 'look' not in stages1['7-film']
assert film(stages0, r0) == film(stages1, r1), (film(stages0, r0), film(stages1, r1))
assert farm0 and farm0 == farm1 and nothing(r0) and nothing(r1), 'the same files go to the encode, and nothing of the path exists'
assert 'look after the farm' not in out0 + out1
print('off: %d tasks, the same with film_look: null; %d files in farm/out, the same bytes; no farm/exr' % (len(tasks0), len(farm0)))

# ---------------------------------------------------------------- 2. on, without room
r2, rc2, out2, tasks2, stages2, farm2 = scene('on', dict(film_look='none', film_look_margin_gb=1e12))
m = gate.waiting(r2)
assert rc2 == gate.EXIT and m and m['stage'] == '6-farm' and m['kind'] == 'Refused' and 'look after the farm needs' in m['reason'], (rc2, m, out2[-2500:])
assert '"film_look": null' in m['resume'][0] and '--resume' in m['resume'][0], m['resume']
assert '6-farm' not in stages2 and not (r2 / 'farm' / 'open').exists() and not farm2 and not (r2 / 'failed.flag').exists(), 'the farm did not open'
print('on, no room: the scene waits before the farm:', m['reason'][:110])

# ---------------------------------------------------------------- 3. on, the pass cannot run
cfg = read(r2 / 'config.json')
cfg['film_look_margin_gb'] = 0
(r2 / 'config.json').write_text(json.dumps(cfg))
r2, rc2, out2, tasks2, stages2, farm2 = scene('on', {}, '--resume')
assert rc2 == 0 and '7-film' in stages2, (rc2, sorted(stages2), out2[-3000:])
look = stages2['7-film']['look']
assert look['state'] == 'failed' and 'have no EXR' in look['error'] and look['key'] == 'none' and look['exr_files'] == 0, look
assert tasks2 == tasks0, sorted(set(tasks2) ^ set(tasks0)) or [k for k in tasks2 if tasks2[k] != tasks0[k]][:5]
assert farm2 == farm0 and not (r2 / 'farm' / 'plain').exists(), 'the film was made from the pictures the farm wrote'
assert film(stages2, r2, drop=('look',)) == film(stages0, r0), (film(stages2, r2), film(stages0, r0))
assert read(r2 / 'farm' / 'look.json')['state'] == 'failed' and 'FAILED, the film is made from the farm\'s own pictures' in out2
print('on, no EXR: the pass failed, the film stage ended from the farm\'s pictures, and its record says:', look['error'][:90])
print('PASS')
