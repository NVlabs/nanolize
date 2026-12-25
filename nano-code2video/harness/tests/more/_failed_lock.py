# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A code task through the node's real claim and publication, without its main loop."""
import os
import sys
import time
from unittest.mock import patch
from fixture import lib, run, tree
import c2vtree  # noqa: E402

agent = dict(__file__=str(c2vtree.find('agent.py', tree)), __name__='test_agent')
with patch.object(sys, 'argv', ['agent.py', str(run), '90']), patch.dict(os.environ, PILOT_FAKE='1', PILOT_TEST_GPUS='0'):
    exec(c2vtree.find('agent.py', tree).read_text().split('signal.signal(signal.SIGTERM, stop_now)')[0], agent)


def finish(d, command):
    task = lib.read_json(run / 'tasks' / (d.name + '.json'))
    path = run / 'q/todo' / (('g_' if task['ngpu'] else 'c_') + d.name + '.json')
    claim = path.name + '@test'
    path.rename(run / 'q/run' / claim)
    (d / 'log').mkdir(exist_ok=True)
    work = agent['fresh_work'](d)
    now = time.time()
    (work / 'DEADLINE').write_text(str(int(now + task['minutes'] * 60)))
    rc = command(work)
    attempt = dict(task=task, run=run, file=claim, work=work, first=now, start=now, gpus=[], tries=0)
    agent['finish']((str(run), d.name), attempt, rc, {})
    done = lib.read_json(run / 'q/done' / (d.name + '.json'))
    assert done == lib.read_json(d / 'log/exit.json') and done['rc'] == rc
    assert 'generation' not in done and os.readlink(d / 'work') == 'inputs'
    return work, done
