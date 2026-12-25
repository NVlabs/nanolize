# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Drive the scheduler and node on a private queue and a clock the test moves."""
import os
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *
import hold

(root / 'runs.txt').write_text(str(run) + '\n')
lib.pace = lambda: None
clock = [float(int(time.time()))]
time.time = lambda: clock[0]
agent = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
with patch.object(sys, 'argv', ['agent.py', str(root), '120']), patch.dict(os.environ, PILOT_NODE_NAME='test-1',
        PILOT_FAKE='1', PILOT_TEST_GPUS='1', PILOT_FARM_ONLY='', SUPPLY_DRY='1'):
    src = c2vtree.find('agent.py', tree).read_text().split('signal.signal(signal.SIGTERM')[0]
    exec(compile(src, str(c2vtree.find('agent.py', tree)), 'exec'), agent)
agent['command'] = lambda t, d, w: (['true'], 'cmd' if t['kind'] == 'cmd' else 'session')


def session(name, minutes, **kw):
    d = lib.new_session(name, 'Make ' + name, 'author', pool=None, warm=False)
    return lib.submit(name, d, minutes=minutes, **kw)


def advance(seconds):
    clock[0] += seconds
    return clock[0]
