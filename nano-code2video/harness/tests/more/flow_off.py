# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The absent and the false switch give the same texts, lock and journal. No Blender or session."""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import deliver, lib, module, run, write

s = module()
con = dict(shots=[dict(id='S1', frames=24, size='wide')], fps=24, resolution=s.CFG['res'], take={'from': 24})
for d in (s.SET, s.HAND):
    write(d / 'contracts.json', con)
mod = deliver(s)


def request():
    prompt = s.scene() + s.role('FIX.md', SID='S1', LSID='s1', FIX_MIN=10, MIDF=12, HANDLE=0, FIX_KEEP=.9)
    s.lock('S1a', 'S1', [mod], 'wide')
    j = lib.read_json(run / 'tasks/lock_S1a.json')
    assert j['excl'] and j['clock'] == 'start' and j['ngpu'] == 1 and 'proof' not in j
    assert (run / 'q/todo/g_lock_S1a.json').is_file() and not (run / 'q/proofs').exists()
    return prompt, j


text, first = request()
s.CFG['lock_queue'] = False
assert request() == (text, first)
assert sorted(p.stem for p in (run / 'tasks').glob('*.json')) == ['S1a', 'lock_S1a']
print('off', hashlib.sha256(text.encode()).hexdigest(), first['question'], hashlib.sha256(first['cmd'].encode()).hexdigest())
# Digests recorded by this test on base-f6. Includes the command, input attachment order and roles.
# The question was recorded again for v0.1.0, when the sandbox home was renamed to /home/c2v: the files a lock reads
# name that home. The tree before the rename gives 9793caba...; that tree with the rename alone, and this one, give the
# digest below. The text and the command (printed above) are the same in all three.
assert hashlib.sha256(text.encode()).hexdigest() == 'e7e75cfdb0a6077ebb86bb6c3b35eafc97e191b3eed048ed55c3e61eb8d5e82d'
assert first['question'] == '2a5511b01ae8761a92752cb95f03201047711b5ff733e5d50bd35f02131743d4'
