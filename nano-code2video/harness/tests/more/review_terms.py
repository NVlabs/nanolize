# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The node agent gives a run up when its scheduler was started twelve times without getting anywhere. Starts that a
person asked for (a run that stopped to wait and was released, a run taken back with redo.py) and the hand-overs of
a long run from node to node are not that: before, the twelfth such start failed a healthy run."""
import os
import sys
os.environ['PILOT_NODE_NAME'] = 'nodeA-101'
for k in ('PILOT_NO_HOST', 'PILOT_FARM_ONLY'):
    os.environ.pop(k, None)
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import time

(root / 'runs.txt').write_text(str(run) + '\n')
old = sys.argv
sys.argv = ['agent.py', str(root), '10']
ns = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}      # the agent's functions without its main loop
exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ns)
sys.argv = old
ns['T_END'] = time.time() + 7200
started = []


class Sub:
    DEVNULL, STDOUT = subprocess.DEVNULL, subprocess.STDOUT

    class Popen:
        def __init__(self, cmd, **kw):
            started.append(int(cmd[cmd.index('--term') + 1]))

        def poll(self):
            return 0


ns['subprocess'] = Sub
lease = run / 'lease'


def terms(ages):
    """Term files 1..n, each as old as given (seconds)."""
    for p in list(lease.glob('term-*')) + [run / 'failed.flag']:
        p.unlink(missing_ok=True)
    now = time.time()
    for i, age in enumerate(ages, 1):
        p = lease / ('term-%06d' % i)
        p.write_text('nodeB-7')
        os.utime(p, (now - age, now - age))
    started.clear()


def stamp(p, age):
    os.utime(p, (time.time() - age,) * 2)


# ---- 1. a scheduler that dies at every start: given up at the twelfth, as before
terms([1800 - 100 * i for i in range(12)])
ns['host']()
assert not started and (run / 'failed.flag').read_text() == 'the scheduler was started 12 times'
assert 'was started 12 times: giving up' in (root / 'alarm.log').read_text()

# ---- 2. eleven starts, then the run stopped to wait and a person released it: the count starts again
terms([3600 - 100 * i for i in range(12)])
write(run / 'previous-block.json', dict(state='WAITING', stage='4-shots', reason='test'))
stamp(run / 'previous-block.json', 300)             # the stop: after every one of these terms
ns['host']()
assert started == [13] and not (run / 'failed.flag').exists(), 'a run released by hand was failed for its earlier starts'
ns['host']()                                        # the term just made is one that is starting
assert started == [13]

# ---- 3. the same after redo.py
(run / 'previous-block.json').unlink()
terms([3600 - 100 * i for i in range(12)])
(run / 'redo-1220-101500').mkdir()
stamp(run / 'redo-1220-101500', 300)
ns['host']()
assert started == [13] and not (run / 'failed.flag').exists()
(run / 'redo-1220-101500').rmdir()

# ---- 4. a long run handed from node to node: twelve terms over two days are not a scheduler that dies
terms([48 * 3600 - 4 * 3600 * i for i in range(12)])
ns['host']()
assert started == [13] and not (run / 'failed.flag').exists(), 'a long run was failed for its hand-overs'

# ---- 5. released, and then it dies at every start: given up again
terms([1800 - 100 * i for i in range(12)])
write(run / 'previous-block.json', dict(state='WAITING'))
stamp(run / 'previous-block.json', 4000)
ns['host']()
assert not started and (run / 'failed.flag').exists()
print('review_terms ok')
