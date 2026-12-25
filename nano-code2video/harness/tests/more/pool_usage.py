# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a film used: Codex tokens by the requests of the sessions' own records, Fable cost by pass; work that is in
the film and work that is not are listed apart."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import usage

DATA = tree / 'tests' / 'data' / 'pool'
tmp = tempfile.TemporaryDirectory()
pool = Path(tmp.name) / 'pool'
film, scene = pool / 'film', pool / 'sc1'
OK, HUNG, NO = 'codex_ok.jsonl', 'codex_hung.jsonl', 'codex_refused.jsonl'
answer = json.dumps(dict(better='L', reason='The left frame is sharper.'))
whole = (DATA / 'claude_inline.jsonl').read_text().replace('@ANSWER@', answer)
CL, CUT, ERR = whole, '\n'.join(whole.split('\n')[:2]) + '\n', (DATA / 'claude_refused.jsonl').read_text()


def session(base, name, logs, rollouts=0, done=None, passes=None, where='q/done'):
    """A session folder as a node leaves it: logs = [text of events.jsonl, of events.1.jsonl, ...]."""
    d = base / 's' / name
    (d / 'log').mkdir(parents=True)
    for i, text in enumerate(logs):
        (d / 'log' / ('events%s.jsonl' % ('.%d' % i if i else ''))).write_text(text if '\n' in text else (DATA / text).read_text())
    for i in range(rollouts):
        f = d / 'home/sessions/2026/12/19' / ('rollout-2026-12-19T10-%02d-00-0000.jsonl' % (5 * i))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text((DATA / 'rollout.jsonl').read_text())
    if done is not None:
        (base / where).mkdir(parents=True, exist_ok=True)
        (base / where / (name + '.json')).write_text(json.dumps(dict(name=name, **done)))
    if passes:
        (d / 'log/passes.jsonl').write_text(''.join(json.dumps(dict(suffix=s, work=w, previous=p)) + '\n' for s, w, p in passes))


(film / 's').mkdir(parents=True)
(film / 'config.json').write_text(json.dumps(dict(scene_runs=['sc1', 'not-made-yet'])))
session(scene, 'A', [OK], 1, dict(rc=0, kind='codex'))                                    # one invocation, in the film
session(scene, 'B', [NO], 1, dict(rc=1, kind='codex'))                                    # refused: nothing of it is in the film
session(scene, 'C', [HUNG, OK], 2, dict(rc=0, kind='codex', tries=2))                     # its first try died
session(scene, 'J', [HUNG, OK], 1, dict(rc=0, kind='codex', tries=2))                     # ... and left no record file
session(scene, 'D', [CL, CL, ERR], 0, dict(rc=0, kind='claude', generation='attempt-b', topup_rc=1, passes=[1, 2, 3]),
        passes=[('', 'attempt-a', None), ('.1', 'attempt-b', 'attempt-a'), ('.2', 'attempt-c', 'attempt-b')])      # three passes, the last failed
session(scene, 'E', [CUT, CL], 0, dict(rc=0, kind='claude', tries=2))                     # a judge whose first try was cut
session(scene, 'F.old1766000000', [OK], 1)                                                # set aside: its question changed
session(scene / 'redo-1219-200000', 'G', [OK], 1, dict(rc=0, kind='codex'), where='done')  # the pass that redo.py took back
session(film, 'H', [CL], 0, dict(rc=0, kind='claude'))
(scene / 's/I/log').mkdir(parents=True)                                                    # never started

assert usage.rollout(DATA / 'rollout.jsonl') == (2, [3500, 1200, 0, 130, 60]), 'a request reported twice counts once'
assert usage.events(DATA / OK) == ([12000, 8000, 0, 300, 120], 1, None, 'codex') and usage.events(DATA / HUNG)[:2] == ([0] * 5, 0)
out = Path(tmp.name) / 'usage.json'
p = subprocess.run([sys.executable, str(tree / 'usage.py'), '--film', str(film), '--out', str(out), '--prices',
                    '{"input": 10, "cached_input": 1, "output": 100}'], capture_output=True, text=True)
assert p.returncode == 0, p.stdout + p.stderr
res = json.loads(out.read_text())
assert [Path(r).name for r in res['runs']] == ['film', 'sc1'] and len(res['sessions']) == 9, res['runs']
cod, cla = res['totals']['ALL']['codex'], res['totals']['ALL']['claude']
one = [3500, 1200, 0, 130, 60]
times = lambda n: [n * x for x in one]
assert sorted(cod) == ['earlier try', 'kept', 'no result', 'redo-1219-200000', 'replaced'], sorted(cod)
assert (cod['kept']['sessions'], cod['kept']['inv'], cod['kept']['req'], cod['kept']['codex']) == (3, 3, 6, times(3)), cod['kept']
assert (cod['earlier try']['sessions'], cod['earlier try']['inv'], cod['earlier try']['req'], cod['earlier try']['codex']) == (2, 2, 2, one)
for b in ('no result', 'redo-1219-200000', 'replaced'):
    assert (cod[b]['sessions'], cod[b]['inv'], cod[b]['req'], cod[b]['codex']) == (1, 1, 2, one), (b, cod[b])
assert cod['kept']['usd'] == 0.11 and cod['replaced']['usd'] == 0.04
assert sorted(cla) == ['earlier try', 'kept']
assert (cla['kept']['sessions'], cla['kept']['inv'], cla['kept']['claude']) == (3, 4, [8, 33200, 0, 840]) and abs(cla['kept']['cost'] - 0.296) < 1e-9, cla['kept']
assert (cla['earlier try']['sessions'], cla['earlier try']['inv'], cla['earlier try']['cost']) == (2, 2, 0.0), cla['earlier try']
rows = {r['name']: r for r in res['sessions']}
assert sorted(rows['D']['buckets']) == ['earlier try', 'kept'] and rows['D']['buckets']['kept']['inv'] == 2, 'the passes its result was built on'
assert rows['E']['cut'] == 1 and rows['J']['unsure'] and not rows['C']['unsure'] and 'I' not in rows
assert res['totals']['sc1']['codex']['kept']['req'] == 6 and sorted(res['totals']['film']) == ['claude']
assert 'codex input by the finished turns of the event files: 0.06 M; by the requests: 0.02 M' in p.stdout, p.stdout
assert 'fable invocations that were cut (no result line, cost not known): 1' in p.stdout
assert 'could not be matched to their invocations (counted by the session\'s result): 1' in p.stdout
assert 'redo-1219-200000' in p.stdout and 'no result' in p.stdout and 'replaced' in p.stdout
# one run alone, without a film
p = subprocess.run([sys.executable, str(tree / 'usage.py'), str(scene)], capture_output=True, text=True)
assert p.returncode == 0 and p.stdout.startswith('1 runs, 9 session folders') and '== sc1' in p.stdout, p.stdout + p.stderr
print('pool_usage ok')
