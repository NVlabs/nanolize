# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The example of the data card is a whole program, and it gives the lead's example contract what that asks for
(kit/cards/data.md, roles/LEAD.md, kit/channels.py, kit/proofs.py). No Blender, no model: numpy and the fixture.

1. The program printed on the card, written as out/simulate.py beside a contracts.json whose block `data` is the
   example of the lead's text, runs twice to the same bytes and passes the check of a hand-over: every channel
   the contract names is in the data.
2. The examples of the one-session texts name the same channels as the lead's.
3. The program has the function the proof drives: make(rate, **changes) gives a state, step and record, and a
   changed start gives another curve.
Every failure is listed; the test fails when there is one."""
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
import fixture as f  # noqa: E402
from fixture import lib, run, write  # noqa: E402
import simlane  # noqa: E402

bad = []


def check(ok, what):
    print(('ok    ' if ok else 'FAILED') + ' ' + what, flush=True)
    if not ok:
        bad.append(what)


ROOT = Path(__file__).resolve().parents[2]
write(run / 'config.json', dict(lib.read_json(run / 'config.json'), data=True))
lib.C.CFG = None
(run / 'release.sha256').unlink(missing_ok=True)
f.pin(run)
f.module()
c = simlane.channels()

lead = (ROOT / 'roles' / 'LEAD.md').read_text()
m = re.search(r'^ *("data": \{"rate".*?"events": \[[^\n]*\]\})\s*$', lead, re.S | re.M)
block = json.loads('{' + m.group(1).replace('@DATA_EXTRA@', '0') + '}')['data'] if m else {}
names = [ch['name'] for ch in block.get('channels', [])]
check(names == ['bob', 'arm', 'pull'], "the lead's example block is read from its text: channels %s" % names)

card = (ROOT / 'kit' / 'cards' / 'data.md').read_text()
a, b = card.index('    import math, os, sys'), card.index('**How it is run')
program = '\n'.join(line[4:] for line in card[a:b].rstrip().split('\n')) + '\n'
program = program.replace('"/home/c2v/kit"', repr(str(ROOT / 'kit')))

out = run / 'cardwork' / 'out'
out.mkdir(parents=True, exist_ok=True)
write(out / 'contracts.json', dict(fps=24, shots=[dict(id='S1', frames=48, data=True)], data=block))
(out / 'simulate.py').write_text(program)
res = c.run_program(str(out / 'simulate.py'))
check(res['ok'] and not res['problems'] and res['deterministic'],
      "the card's program beside the lead's example contract is usable: %s" % (res['problems'] or 'no problem'))
D = c.load(str(out / 'data'))
check(all(n in D for n in names) and abs(D.rate - block['rate']) < 1e-9,
      'every channel of the contract is in the data, at the rate of the contract (%g a second, %d rows)' % (D.rate, D.n))

for name in ('SOLO.md', 'TAKESOLO.md'):
    text = (ROOT / 'roles' / name).read_text()
    i = text.find('"data": {"rate"')
    part = text[i:i + 700] if i >= 0 else ''
    check(i >= 0 and all('"name": "%s"' % n in part for n in names), '%s names the same channels in its example' % name)

spec = importlib.util.spec_from_file_location('card_program', out / 'simulate.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
s, step, record = mod.make(480.0)
s2, step2, record2 = mod.make(480.0, angle=0.2)
for k in range(480):
    step(s, 1 / 480.0, k / 480.0)
    step2(s2, 1 / 480.0, k / 480.0)
one, two = record(s, 1.0), record2(s2, 1.0)
check(sorted(one) == sorted(names) and abs(one['arm'] - two['arm']) > 1e-3 and s is not mod.make()[0],
      'make gives a new state with the step and record of the run; a changed start gives another curve (%.3f, %.3f)' % (one['arm'], two['arm']))
proofs = ROOT / 'kit' / 'proofs.py'
if proofs.is_file():
    import subprocess
    p = subprocess.run([sys.executable, str(proofs), 'run', str(out / 'simulate.py')], cwd=str(out.parent), text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    print(p.stdout[-1500:], flush=True)
    check('has neither make' not in p.stdout, 'the tests of the proof find the function they drive (exit %s)' % p.returncode)

print()
if bad:
    print('data card example: %d FAILED' % len(bad))
    for x in bad:
        print('  ' + x)
    sys.exit(1)
print('data card example: all passed')
