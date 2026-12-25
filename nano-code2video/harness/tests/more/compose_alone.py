# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`compose` without `owner_rounds`: the scene is what it was before an owner's trial lock could be measured (see
_owner_compose.alone for what is compared, and with which tree)."""
from _owner_compose import QUIET, alone, rj


def check(run, snap):
    assert not (run / 'owner').exists() and '4-owner' not in snap['stage']
    for sid in ('S1', 'S2'):
        win = rj(run / 'stage/4-shots.json')['shots'][sid]['winner']
        r = rj(run / 'compose/shots' / ('lock_' + win) / (sid + '.json'))
        assert r['stage'] == 'shot' and r['editors'] == ['shot'] and r['complete'] and not r['fatal'], r


alone('compose_alone', dict(QUIET, compose=True), check)
