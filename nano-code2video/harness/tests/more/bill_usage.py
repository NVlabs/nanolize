# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Every request of a Codex session is counted once: the request that shortens a history, the last request of a
session that was stopped, a request written twice. The run report and the usage tool read with one reader, and a
turn that was cut off is in both."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import usage

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
F = ('input_tokens', 'cached_input_tokens', 'cache_write_input_tokens', 'output_tokens', 'reasoning_output_tokens')


def use(i, c, o, r=0):
    return dict(input_tokens=i, cached_input_tokens=c, cache_write_input_tokens=0, output_tokens=o, reasoning_output_tokens=r, total_tokens=i + o)


class Thread:
    """The lines a Codex session writes into its record file, as the archive shows them."""

    def __init__(self, tid='t1'):
        self.tid, self.lines, self.n, self.total, self.shown = tid, [], 0, [0] * 5, [0] * 5
        self.put('session_meta', dict(id=tid))

    def put(self, kind, payload, raw=None):
        self.n += 1
        self.lines.append(raw or json.dumps(dict(timestamp='2026-12-19T10:00:%02d.000Z' % (self.n % 60), ordinal=self.n, type=kind, payload=payload),
                                            separators=(',', ':')))

    def request(self, rid, i, c, o, r=0, count=True, own=None):
        """One request: its record and, for an ordinary request, the count line after it."""
        u = use(i, c, o, r)
        for k, key in enumerate(F):
            self.total[k] += u[key]
        own = own or dict(zip(F, self.total), total_tokens=self.total[0] + self.total[3])
        self.put('token_usage_record', dict(thread_id=self.tid, turn_id='u', session_id=self.tid, response_id=rid, model='m', usage=u,
                                            turn_token_usage=u, thread_token_usage=own))
        if count:
            for k, key in enumerate(F):
                self.shown[k] += u[key]
            self.count(u)

    def count(self, last):
        self.put('event_msg', dict(type='token_count', info=dict(total_token_usage=dict(zip(F, self.shown)), last_token_usage=last)))

    def compaction(self, rid, i, c, o):
        self.request(rid, i, c, o, count=False)
        self.put('compacted', dict(message='', replacement_history=[dict(type='message', text='"type":"token_usage_record" ' * 40)]))
        self.count(use(0, 0, 0))                    # as the archive has it: nothing new, the total as before

    def write(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(self.lines) + '\n')
        return path


# ---------------------------------------------------------------- 1. one record file: ordinary requests, a compaction, a stopped tail
t = Thread()
t.request('r1', 1000, 200, 50, 20)
t.request('r2', 2500, 1000, 80, 40)
t.compaction('r3', 9000, 8000, 300)
t.request('r4', 700, 400, 30, 10)
t.put('response_item', dict(type='message', text='a tool printed "token_count" and "token_usage_record" and "type":"compacted"'))
t.request('r5', 900, 600, 40, 5, count=False)       # the session was stopped before its count line
a = t.write(root / 'a.jsonl')
r = usage.requests(a)
assert (r['n'], r['tokens'], r['source']) == (5, [14100, 10200, 0, 500, 75], 'records'), r
assert (r['counts_n'], r['counts']) == (3, [4200, 1600, 0, 160, 70]), 'what the count lines alone show: the old number'
assert (r['compact_n'], r['compact']) == (1, [9000, 8000, 0, 300, 0]) and (r['left_n'], r['left']) == (2, [9900, 8600, 0, 340, 5]), r
assert (r['repeated'], r['threads'], r['threads_off']) == (0, 1, 0), r
assert usage.rollout(a) == (5, [14100, 10200, 0, 500, 75])

# ---------------------------------------------------------------- 2. a request written twice counts once, in a file and over the files of a session
t = Thread()
t.request('r1', 1000, 200, 50, 20)
t.lines.append(t.lines[-2])                          # the same record again
t.request('r2', 500, 100, 10)
b = t.write(root / 'b.jsonl')
r = usage.requests(b)
assert (r['n'], r['tokens'], r['threads_off'], r['repeated']) == (2, [1500, 300, 0, 60, 20], 0, 0), r
seen = set()
first, again = usage.requests(a, seen), usage.requests(a, seen)
assert first['n'] == 5 and (again['n'], again['repeated'], again['tokens'], again['left_n']) == (0, 5, [0] * 5, 2) and again['source'] == 'records', again
sess = root / 'run' / 's' / 'W'
t = Thread('t2')
t.request('r1', 1000, 200, 50, 20)                   # a later invocation whose file repeats a request of the first
t.request('r9', 300, 100, 10)
for i, src in enumerate((a.read_text(), '\n'.join(t.lines) + '\n')):
    f = sess / 'home/sessions/2026/12/19' / ('rollout-2026-12-19T10-%02d-00-x.jsonl' % i)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(src)
got = usage.session_requests(sess)
assert got == dict(requests=6, input=14400, cached=10300, output=510, reasoning=75, source='records', left_out=2, compactions=1, files=2), got
assert usage.session_requests(root / 'nothing') is None

# ---------------------------------------------------------------- 3. a thread whose requests do not add up to its own total is said
t = Thread()
t.request('r1', 1000, 200, 50)
t.request('r2', 500, 100, 10, own=dict(zip(F, [9999, 300, 0, 60, 0])))
assert usage.requests(t.write(root / 'c.jsonl'))['threads_off'] == 1

# ---------------------------------------------------------------- 4. files without records, and records that show less than the counts
old = tree / 'tests' / 'data' / 'pool' / 'rollout.jsonl'
r = usage.requests(old)
assert (r['n'], r['tokens'], r['source'], r['threads']) == (2, [3500, 1200, 0, 130, 60], 'counts', 0), r
t = Thread()
t.request('r1', 1000, 200, 50)
t.shown = [5000, 0, 0, 0, 0]
t.count(use(4000, 0, 0))                             # a request the count lines show and no record does
r = usage.requests(t.write(root / 'd.jsonl'))
assert (r['n'], r['tokens'][0], r['source']) == (2, 5000, 'counts'), r
plain = root / 'e.jsonl'                             # another order of the keys: read all the same
plain.write_text(json.dumps(dict(type='token_usage_record', payload=dict(response_id='x', thread_id='t', usage=use(70, 10, 5),
                                                                         thread_token_usage=use(70, 10, 5)))) + '\n' + 'not json\n')
r = usage.requests(plain)
assert (r['n'], r['tokens'], r['threads_off']) == (1, [70, 10, 0, 5, 0], 0), r
assert usage.requests(root / 'missing.jsonl')['source'] is None

# ---------------------------------------------------------------- 5. the usage tool and the run report on one small run
run = root / 'run'
turn = lambda i, c, o, r=0: json.dumps(dict(type='turn.completed', usage=dict(input_tokens=i, cached_input_tokens=c, output_tokens=o, reasoning_output_tokens=r)))
START = json.dumps(dict(type='thread.started', thread_id='t')) + '\n' + json.dumps(dict(type='turn.started')) + '\n'


def session(name, events, done, files=()):
    d = run / 's' / name
    (d / 'log').mkdir(parents=True, exist_ok=True)
    (d / 'log' / 'events.jsonl').write_text(START + ''.join(e + '\n' for e in events))
    for i, th in enumerate(files):
        th.write(d / 'home/sessions/2026/12/19' / ('rollout-2026-12-19T11-%02d-00-x.jsonl' % i))
    (run / 'q' / 'done').mkdir(parents=True, exist_ok=True)
    (run / 'q' / 'done' / (name + '.json')).write_text(json.dumps(dict(name=name, kind='codex', rc=0, start=100.0, end=160.0, **done)))


import shutil
shutil.rmtree(sess)
t = Thread('cut')                                    # its second turn was cut by the clock: two more requests, no turn line
t.request('c1', 4000, 1000, 100, 30)
t.request('c2', 6000, 5000, 200, 60)
t.request('c3', 7000, 6000, 150, 20)
session('S1a', [turn(4000, 1000, 100, 30)], {}, [t])
t = Thread('comp')                                   # a compaction inside a turn that ended: the turn line has it, the counts do not
t.request('k1', 1000, 0, 10)
t.compaction('k2', 9000, 8000, 300)
t.request('k3', 800, 400, 20)
session('w01', [turn(10800, 8400, 330)], {}, [t])
session('lead', [turn(500, 100, 20)], dict(requests=dict(requests=4, input=2222, cached=1111, output=99, reasoning=9, source='records', left_out=1,
                                                         compactions=1, files=1)))     # kept by the node agent: no record file is opened
session('S2a', [turn(300, 100, 10)], {})             # an old run whose record files are gone: the turns are all there is
p = subprocess.run([sys.executable, str(tree / 'usage.py'), str(run)], capture_output=True, text=True)
assert p.returncode == 0, p.stdout + p.stderr
assert 'requests       6  input      0.03 M' in p.stdout, p.stdout
assert 'codex requests that the token_count lines leave out: 1 of 6, input 0.01 M' in p.stdout and 'of them 1 shortened a history' in p.stdout, p.stdout
assert 'do not add up' not in p.stdout and 'counted once' not in p.stdout

p = subprocess.run([sys.executable, str(tree / 'report.py'), str(run)], capture_output=True, text=True)
assert p.returncode == 0, p.stdout + p.stderr
rep = json.loads((run / 'report.json').read_text())
rows = {e['name']: e for e in rep['sessions']}
assert (rows['S1a']['input'], rows['S1a']['cached'], rows['S1a']['output'], rows['S1a']['reasoning']) == (17000, 12000, 450, 110), rows['S1a']
assert rows['S1a']['by_turns'] == dict(input=4000, cached=1000, output=100, reasoning=30) and rows['S1a']['source'] == 'requests'
assert (rows['S1a']['turns'], rows['S1a']['requests'], rows['S1a']['left_out']) == (1, 3, 0)
assert (rows['w01']['input'], rows['w01']['requests'], rows['w01']['left_out'], rows['w01']['compactions']) == (10800, 3, 1, 1), rows['w01']
assert (rows['lead']['input'], rows['lead']['requests'], rows['lead']['source']) == (2222, 4, 'requests'), 'what the node agent kept is used as it is'
assert (rows['S2a']['input'], rows['S2a']['source']) == (300, 'turns') and 'requests' not in rows['S2a']
ct = rep['codex_tokens']
assert (ct['input'], ct['by_turns']['input'], ct['requests'], ct['left_out'], ct['compactions'], ct['sessions_by_turns_only']) == \
    (17000 + 10800 + 2222 + 300, 4000 + 10800 + 500 + 300, 10, 2, 2, 1), ct
assert rep['roles']['shot']['input'] == 17300 and rep['roles']['builder']['input'] == 10800 and rep['roles']['lead']['input'] == 2222
assert 'codex tokens of 1 sessions are counted by the turns that ended' in p.stdout, p.stdout
assert 'codex input by the requests: 0.03 M in 10 requests (2 of them not in the token_count lines, 2 compactions)' in p.stdout, p.stdout
# the reading of before, on request; written somewhere else, the run's own report stays
mine = (run / 'report.json').read_text()
p = subprocess.run([sys.executable, str(tree / 'report.py'), str(run), '--turns', '--out', str(root / 'turns.json')], capture_output=True, text=True)
assert p.returncode == 0, p.stdout + p.stderr
assert (run / 'report.json').read_text() == mine
rep = json.loads((root / 'turns.json').read_text())
rows = {e['name']: e for e in rep['sessions']}
assert all(e['source'] == 'turns' for e in rows.values()) and rows['S1a']['input'] == 4000 and rows['lead']['input'] == 500
assert 'codex tokens of all sessions are counted by the turns that ended' in p.stdout

# ---------------------------------------------------------------- 6. the node agent keeps the requests in the result of a session that ends
pool = root / 'pool'
pool.mkdir()
old_argv = sys.argv
sys.argv = ['agent.py', str(pool), '10']
ag = {'__file__': str(tree / 'node' / 'agent.py'), '__name__': 'agent_head'}
exec(compile((tree / 'node' / 'agent.py').read_text().split('signal.signal(signal.SIGTERM')[0], str(tree / 'node' / 'agent.py'), 'exec'), ag)
sys.argv = old_argv
ag['FAKE'] = True
d = run / 's' / 'S1a'
(d / 'log' / 'stderr.txt').write_text('')
extra = ag['after_session'](dict(task=dict(kind='codex', name='S1a', dir=str(d)), suffix=''))
assert extra['requests'] == dict(requests=3, input=17000, cached=12000, output=450, reasoning=110, source='records', left_out=0, compactions=0, files=1), extra
d = run / 's' / 'S2a'
(d / 'log' / 'stderr.txt').write_text('')
assert 'requests' not in ag['after_session'](dict(task=dict(kind='codex', name='S2a', dir=str(d)), suffix='')), 'no record file: nothing is kept'
src = (tree / 'report.py').read_text()
assert 'import usage' in src and 'token_usage_record' not in src and 'last_token_usage' not in src and src.count("'turn.completed'") == 1, \
    'one reader of the requests, in usage.py'
print('bill_usage ok')
