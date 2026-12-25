# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A late second pass may lose. If it fails, the agent restores the on-time first pass and its clock."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]) / 'tests/core'))
from fixture import tree, run, lib
import c2vtree  # noqa: E402,F401
import versions

lib.pace = lambda: None
agent = dict(__file__=str(c2vtree.find('agent.py', tree)), __name__='stand_in')
with patch.dict(os.environ, PILOT_FAKE='1', PILOT_TEST_TOPUP='1'), patch.object(sys, 'argv', ['agent', str(run), '90']):
    exec((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], agent)
agent.update(command=lambda *args: (['stand-in'], 'command'), after_session=lambda r: {})

for tag, rc in [('a', 124), ('b', 0)]:
    name = 'r2_box_' + tag
    d = lib.new_session(name, 'Build it', 'round2 BOX ' + tag, pool=None, warm=False, agents=False)
    t = lib.submit(name, d, ngpu=0, minutes=16, topup=1, round2_version=True)
    path = run / 'q/todo' / ('c_' + name + '.json')
    claim = path.rename(run / 'q/run' / (path.name + '@node'))
    key = (str(run), name)
    with patch('subprocess.Popen') as start:
        child = start.return_value
        child.poll.return_value = 0
        agent['launch'](key, t, claim.name, [], run)
        first = agent['running'][key]['work']
        agent['reap']()
        agent['reap']()
        assert start.call_count == 2 and first != agent['running'][key]['work']
        child.poll.return_value = rc
        with patch('time.time', return_value=t['deadline'] + 1):
            agent['reap']()
    receipt = lib.read_json(run / 'q/done' / (name + '.json'))
    assert receipt['end'] > receipt['deadline'] and receipt['rc'] == 0
    if rc:
        assert receipt['generation'] == first.name and receipt['topup_rc'] == rc
        assert not versions.failure(receipt), versions.failure(receipt)
        assert receipt['handed'] <= receipt['deadline']
    else:
        assert receipt['generation'] != first.name and 'after its deadline' in versions.failure(receipt)
print('Failed top-up restored the first hand-in and its time. Successful but late version refused.')
