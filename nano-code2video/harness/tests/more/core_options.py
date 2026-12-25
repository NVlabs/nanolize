# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two outcomes of the shot stage that are neither a vote nor a stop, on a CPU with stand-in sessions (see _scene.py).

1. Round-2 views without a crop of the hero: no judge is asked and the scene does not stop; version a stays and the
   outcome says no_comparison.
2. `reuse_set`: every round-2 version was accepted, so the selected set is file for file the set that the trial
   r2set built. Its report is used and the set is not built a second time; the scene ends as usual."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='core_options-'))


def scene(run, case):
    env = dict(os.environ, CASE=case)
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return p.returncode, p.stdout


def read(p):
    return json.loads(Path(p).read_text())


run = root / 'nocrops'
rc, out = scene(run, 'nocrops')
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists(), out[-3000:]
sh = read(run / 'stage/4-shots.json')
assert sh['hero']['winner'] == 'a' and sh['hero']['outcome'] == 'no_comparison' and sh['hero']['votes'] is None, sh['hero']
assert sh['hero']['crops'] == dict(a=0, b=0) and sh['accepted']['BB'] == 'r2_bb_a', (sh['hero'], sh['accepted'])
assert not list((run / 'tasks').glob('hj_*')), 'judges were asked about a comparison without pictures'
assert 'set_reused' not in sh and (run / 'tasks/r2selected.json').exists()
print('no pair of hero crops: version a kept, outcome no_comparison, no judge asked', flush=True)

run = root / 'reuse'
rc, out = scene(run, 'reuse')
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists(), out[-3000:]
sh = read(run / 'stage/4-shots.json')
assert sh['hero']['outcome'] == 'vote' and list((run / 'tasks').glob('hj_*')), sh['hero']
assert sh['set_reused'].get('r2selected') == 'r2set' and not (run / 'tasks/r2selected.json').exists(), sh.get('set_reused')
assert sorted(sh['accepted']) == ['AA', 'BB', 'CC'] and all(r['winner'] for r in sh['shots'].values()), sh['accepted']
assert len(list((run / 'views2').glob('S*.json'))) == 2 and len(list((run / 'farm/out').glob('*.png'))) == 6
print('the selected set was the set r2set had built: its report was used, no second build; reused:', sh['set_reused'])
