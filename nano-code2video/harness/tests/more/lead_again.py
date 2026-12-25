# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""When the first lead's hand-over is refused, the second lead session is told why (sched.py `stage_lead`,
`LEAD_AGAIN`). In the pilot the retry got the identical text, made the same contract, and two refusals ended the
run. The first lead's text is what it always was. No session, no Blender: the scheduler is loaded, the session
starter and the hand-over are replaced, and the two texts are read.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
WHY = 'data: the contract is refused: shot S1 asks for 960 frames\nand this run gives it 240'
PROBE = '''
import json, os, runpy, sys, types
from pathlib import Path
src, run, why = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
os.environ.update(PILOT_FAKE='1', PILOT_FAKE_SLEEP='0', PILOT_NODE_NAME='n1')
sys.path.insert(0, str(src))
sys.argv = [str(src / 'sched.py'), str(run)]
ns = runpy.run_path(str(src / 'sched.py'))
g = ns['stage_lead'].__globals__
plain = g['scene'](planning=True) + g['role']('LEAD.md', LEAD_MIN=g['CFG']['lead_min'])
texts, said = {}, []


def session(name, text, role, files=(), **kw):
    texts[name] = text
    d = run / 's' / name
    (d / 'work' / 'out').mkdir(parents=True, exist_ok=True)
    return d


g.update(session=session, prod=lambda *a, **k: None, wait=lambda names: {n: dict(rc=0) for n in names},
         log=lambda *a, **k: said.append(' '.join(str(x) for x in a)), evidence=types.SimpleNamespace(admit=lambda d: True))
g['take'].said = lambda check, out, note: why      # the hand-over of both tries is refused with this sentence
try:
    g['stage_lead']()
    end = 'returned'
except RuntimeError as e:
    end = str(e)
print('PROBE ' + json.dumps(dict(plain=plain, texts=texts, end=end, said=said)))
'''
tmp = Path(tempfile.mkdtemp(prefix='lead_again-'))
(tmp / 'probe.py').write_text(PROBE)
run = tmp / 'run'
run.mkdir()
(run / 'config.json').write_text(json.dumps(dict(must_cards=['light.md'])))
p = subprocess.run([sys.executable, '-Bu', str(tmp / 'probe.py'), str(tree), str(run), WHY], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                   text=True, timeout=300, env=dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'))
line = [ln for ln in p.stdout.splitlines() if ln.startswith('PROBE ')]
assert p.returncode == 0 and len(line) == 1, p.stdout[-3000:]
d = json.loads(line[0][6:])
texts = d['texts']
assert sorted(texts) == ['lead', 'lead2'], sorted(texts)
assert texts['lead'] == d['plain'], 'the first lead\'s text is not the scene\'s text and its role, byte for byte'
assert texts['lead2'].startswith(d['plain']) and texts['lead2'] != d['plain'], 'the second lead got the first one\'s text'
more = texts['lead2'][len(d['plain']):]
flat = ' '.join(WHY.split())
assert 'the first contract was refused: **%s**' % flat in more and more.count(flat) == 1 and 'second try' in more, more
assert len(more) < 600 and '@' not in more and '<!--' not in more, more
assert 'two lead sessions left no usable' in d['end'], d['end']
assert sum('left nothing usable' in s for s in d['said']) == 2, d['said']
print('lead_again: the first lead\'s text is unchanged; the second one ends with the sentence the first contract was refused with')
