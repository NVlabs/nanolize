# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run whose config has `assets` gives its sessions and code tasks leave to take from the library of external
material: the node sets C2V_ASSETS_ALLOWED=1 in their environment and the sandbox passes it on (agent.py `leaves`
and `launch`, box.sh). A run without the key gets nothing, also on a node that has the variable itself. A library of
the kit that would reach for photographed material unasked reads that variable (kit/flora/trees.py, GRANT).
1. `leaves`: {} without a config, without the key, with the key off, with a config that cannot be read.
2. A code task that prints the variable, started by the node's own `launch`: nothing for the run as it is, `1`
   once its config has `assets`. (The sandbox itself is not in a test's view of the machine: the task's command runs
   without it here, in the environment `launch` made, and box.sh is read for the name it passes on.)"""
import os
import sys
os.environ['PILOT_NODE_NAME'] = 'nodeA-101'
for k in ('PILOT_NO_HOST', 'PILOT_FARM_ONLY', 'PILOT_FAKE'):
    os.environ.pop(k, None)
os.environ['C2V_ASSETS_ALLOWED'] = '1'                # what the node itself has is not what a task gets
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time
import hold

lib.pace = lambda: None
(root / 'runs.txt').write_text(str(run) + '\n')
old = sys.argv
sys.argv = ['agent.py', str(root), '10']
ag = {'__file__': str(tree / 'node' / 'agent.py'), '__name__': 'agent_head'}
exec(compile((tree / 'node' / 'agent.py').read_text().split('signal.signal(signal.SIGTERM')[0], str(tree / 'node' / 'agent.py'), 'exec'), ag)
sys.argv = old
ag['T_END'], ag['GPUS'] = time.time() + 7200, []
GRANT = 'C2V_ASSETS_ALLOWED'
trees = tree / 'kit' / 'flora' / 'trees.py'
if trees.is_file():                                  # the name is the one the kit's library asks for
    assert "GRANT = '%s'" % GRANT in trees.read_text(), 'kit/flora/trees.py asks for another variable than the node sets'

# ---- 1. what a run gives leave for
leaves = ag['leaves']
other = root / 'other'
other.mkdir()
assert leaves(other) == {}, 'a run without a config'
for cfg in ({}, dict(assets=False), dict(assets=None), dict(assets=0), dict(kit_cards='all')):
    write(other / 'config.json', cfg)
    assert leaves(other) == {}, cfg
(other / 'config.json').write_text('{"assets": tr')
assert leaves(other) == {}, 'a config that cannot be read'
(other / 'config.json').write_text('[1, 2]')
assert leaves(other) == {}, 'a config that is no object'
write(other / 'config.json', dict(assets=True))
assert leaves(other) == {GRANT: '1'}, leaves(other)


# ---- 2. the task itself
passed = [ln for ln in (tree / 'node' / 'box.sh').read_text().splitlines() if ln.startswith('for v in ') and ln.rstrip().endswith('; do')]
assert len(passed) == 1 and GRANT in passed[0].replace(';', ' ').split(), 'box.sh clears the environment and does not pass %s on' % GRANT
ag['command'] = lambda task, d, work: (['bash', '-c', task['cmd']], 'cmd')      # the command without the sandbox around it


def printed(name):
    """One code task that prints the variable, started by the node's own launch: its line."""
    lib.code_task(name, [], 'echo "leave=[${%s:-}]"' % GRANT, ngpu=0, minutes=2)
    hold._cache.clear()
    ag['claim']()
    mine = [r for r in ag['running'].values() if r['task']['name'] == name]
    assert len(mine) == 1, 'the node did not start %s: todo %s' % (name, sorted(os.listdir(run / 'q/todo')))
    rc = mine[0]['proc'].wait(timeout=110)
    for f in mine[0]['fh']:
        f.close()
    out = (run / 's' / name / 'log' / 'out.txt').read_text()
    assert rc == 0 and 'leave=[' in out, (name, rc, out[-800:])
    return [ln for ln in out.splitlines() if ln.startswith('leave=[')][-1]


assert leaves(run) == {}
got = printed('leave_off')
assert got == 'leave=[]', 'a task of a run without `assets` has the leave: %s' % got
cfg = dict(lib.read_json(run / 'config.json'), assets=True)
write(run / 'config.json', cfg)
(run / 'release.sha256').unlink()
pin(run)
got = printed('leave_on')
assert got == 'leave=[1]', 'a task of a run with `assets` does not have the leave: %s' % got
print('assets_leave ok: a run with `assets` hands %s=1 to its tasks through the node and the sandbox, a run without it nothing' % GRANT)
