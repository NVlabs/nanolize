# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A scene whose motion comes from data and whose film is asked for a proof (`data` and `proof`) tells the sessions
that write the simulation program to give it `make(rate=480.0, **changes)`, the one function the proof drives the
program through, and names the command that runs the proof's tests (roles/SIM.md, SOLO.md, TAKESOLO.md, the
lead's first version in LEAD.md; sched.py tag PROOF). In the pilot no role text named it, no author wrote it, and
the proof's tests of the step rate and of cause and effect were missing. No session, no Blender: the scheduler is
loaded and its texts are read.

1. `data` and `proof`: each of the four texts names the function once and the command once, and points to the
   card; no marker is left.
2. `data` without `proof`: none of the four names it, and each is the text with `proof` less exactly that part.
   `proof` without `data`: nothing of it either (the lead, the solo texts).
3. Every data-led scene: the simulation's author is told to look at its reel as a stranger would, because the
   data cannot change afterwards.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
PROBE = '''
import json, os, runpy, sys
from pathlib import Path
src, run = Path(sys.argv[1]), Path(sys.argv[2])
os.environ.update(PILOT_FAKE='1', PILOT_FAKE_SLEEP='0', PILOT_NODE_NAME='n1')
sys.path.insert(0, str(src))
sys.argv = [str(src / 'sched.py'), str(run)]
ns = runpy.run_path(str(src / 'sched.py'))
role, C = ns['role'], ns['CFG']
solo = dict(SOLO_MIN=C['solo_min'], BUDGETS=ns['budgets_text'](), HANDLE=ns['handle_of'](dict(frames=ns['FMAX'])))
name = ns['take'].solo_role(C.get('solo_role') or 'SOLO.md', ns['LONG'])        # as stage_solo asks: TAKESOLO.md where a shot can be a long take
out = {'lead': role('LEAD.md', LEAD_MIN=C['lead_min']), ('takesolo' if name == 'TAKESOLO.md' else 'solo'): role(name, **solo)}
if C.get('data'):
    out['sim'] = role('SIM.md', SIM_MIN=C['sim_min'], TAG='a', SIM_RUN_S=60)
print('PROBE ' + json.dumps(out))
'''
tmp = Path(tempfile.mkdtemp(prefix='make_named-'))
(tmp / 'probe.py').write_text(PROBE)
count = [0]


def texts(config):
    count[0] += 1
    run = tmp / ('run%d' % count[0])
    run.mkdir()
    (run / 'config.json').write_text(json.dumps(config))
    p = subprocess.run([sys.executable, '-Bu', str(tmp / 'probe.py'), str(tree), str(run)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=300, env=dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'))
    line = [ln for ln in p.stdout.splitlines() if ln.startswith('PROBE ')]
    assert p.returncode == 0 and len(line) == 1, (config, p.stdout[-3000:])
    return json.loads(line[0][6:])


MAKE, RUN, CARD = 'make(rate=480.0, **changes)', '~/kit/proofs.py run out/simulate.py', '`~/kit/cards/proof.md`'
LONG = dict(min_shots=1, max_shots=1, frames_min=240, frames_max=240, frames_total=240)       # a run of one long take: its solo text is TAKESOLO.md
both, long = texts(dict(data=True, proof=True)), texts(dict(LONG, data=True, proof=True))
data, long_data = texts(dict(data=True)), texts(dict(LONG, data=True))
proof, long_proof = texts(dict(proof=True)), texts(dict(LONG, proof=True))
plain, long_plain = texts(dict()), texts(dict(LONG))
assert sorted(long) == ['lead', 'sim', 'takesolo'] and sorted(long_plain) == ['lead', 'takesolo'], (sorted(long), sorted(long_plain))
for d, more in ((both, long), (data, long_data), (proof, long_proof), (plain, long_plain)):
    d['takesolo'] = more['takesolo']

# ---- 1. data and proof
assert sorted(both) == ['lead', 'sim', 'solo', 'takesolo'], sorted(both)
for k, t in both.items():
    assert t.count(MAKE) == 1 and t.count(RUN) == 1 and CARD in t, '%s: the function %d times, the command %d times' % (k, t.count(MAKE), t.count(RUN))
    assert '`state`' in t and '`step`' in t and '`record`' in t, k
    assert '<!--' not in t and '@DATA_PY@' not in t, '%s: a marker or a placeholder is left' % k
    line = [ln for ln in t.splitlines() if RUN in ln][0]
    assert 'python' in line, 'the command does not name the Python it runs with: ' + line

# ---- 2. off means as before
for k, t in data.items():
    assert MAKE not in t and 'proofs.py' not in t and '<!--' not in t, '%s names the proof without the key' % k
    a = both[k].index('This film is asked to show that its motion is a simulation') if k in ('sim', 'lead') else both[k].index('  - `' + MAKE)
    head = both[k][:both[k].rindex('\n', 0, a) + 1]
    assert data[k].startswith(head), '%s: the text before the part differs' % k
    rest = data[k][len(head):]
    assert both[k].endswith(rest) and len(both[k]) - len(head) - len(rest) < 1200, '%s: the text with `proof` is not the other one plus one part' % k
for k in ('lead', 'solo', 'takesolo'):
    assert proof[k] == plain[k] or MAKE not in proof[k], k
    assert MAKE not in proof[k] and MAKE not in plain[k], '%s names the function in a scene without data' % k

# ---- 3. the reel is looked at as a stranger would, in every data-led scene
for d in (both, data):
    t = ' '.join(d['sim'].split())
    assert 'look at your reel as a stranger would' in t and 'every event the contract names must be readable in the frame' in t
    assert 'The data cannot change after this stage' in t and 'which events stay small in the frame and why' in t
print('make_named: with data and proof the simulation, solo, long-take solo and lead texts name make() and the command once; '
      'without proof or without data none does')
