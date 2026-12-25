# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`owner_rounds` without `compose`: the scene of the owner tests is what it was before the owner stage learned to
have its trial lock measured (see _owner_compose.alone for what is compared, and with which tree)."""
from _owner_compose import QUIET, alone, rj


def check(run, snap):
    assert not (run / 'compose').exists() and not any(n.startswith('compose_') for n in snap['tasks'])
    t, = rj(run / 'stage/4-owner.json')['trials']
    assert t['kept'] and set(t['locks']) == {'S1'} and 'compose' not in t['locks']['S1'], t
    assert 'Assembled scene' not in (run / 's/owner1_CC/PROMPT.md').read_text()


alone('owner_alone', dict(QUIET, owner_rounds=1, shot_cands=1), check)
