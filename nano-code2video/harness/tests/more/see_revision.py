# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The comparison of a new drum pattern can answer one question and leave the other open."""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import module, lib
import revise

s = module()
rev = revise.Revise(vars(s))
seats = [('first', '', [], 'revisej_schema.json', 'codex', False, 'f1'),
         ('second', '', [], 'revisej_schema.json', 'codex', True, 'strip')]
blank = dict(asked='cannot tell', fits='cannot tell', reason='the movement is not shown')
got = dict(first=dict(blank, asked='R'), second=blank)
a, b = rev.counts(seats, got)
assert revise.verdict(a, b, s.empty)[0] is None, 'a revision passed with no observation of how it fits'
assert 'fits' in revise.verdict(a, b, s.empty)[1]
assert lib.valid_answer(blank, lib.read_json(lib.JUDGE / 'revisej_schema.json'))
cov = revise.observations(seats, got)
assert cov['fits']['status'] == 'not observed' and cov['asked']['views']['f1'] == 1
assert cov['asked']['views']['strip'] == 0 and cov['asked']['cannot_tell'] == 1
assert cov['fits']['cannot_tell'] == 2 and cov['asked']['observed'] == 1
got['second'] = dict(blank, fits='tie')
a, b = rev.counts(seats, got)
assert revise.verdict(a, b, s.empty)[0] is True
got['first'] = dict(blank, asked='tie', fits='tie', identical=True)
assert revise.observations(seats, got)['asked']['status'] == 'not observed'
assert revise.verdict(*rev.counts(seats, got), s.empty)[0] is None

with patch.object(lib, 'wait'), patch.object(lib, 'judge') as ask, patch.object(lib, 'ballot', return_value=blank) as read:
    got = lib.judged([seats[0][:5]])
    assert read.call_count == 2 and ask.call_count == 1 and got['first'] == blank
with patch.object(lib, 'wait'), patch.object(lib, 'judge') as ask, patch.object(lib, 'ballot', return_value=dict(blank, fits='tie')):
    got = lib.judged([seats[0][:5]])
    assert not ask.called and got['first']['fits'] == 'tie'
print('see_revision ok')
