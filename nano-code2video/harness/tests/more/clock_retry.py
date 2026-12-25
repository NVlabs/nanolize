# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Replay while the node puts a claim back. An attempt that ran must never become a fresh attempt."""
from _clock import *
import fcntl

journal = session('viola', 15)
todo = run / 'q/todo/g_viola.json'
claim = run / 'q/run/g_viola.json@another'
todo.rename(claim)
returned = dict(journal, attempt=1, remaining_s=600)
listing = os.listdir


def hand_back(folder):
    # Like agent.owned_claim, return the task only while holding the journal lock.
    if Path(folder) == claim.parent and claim.exists():
        with (run / 'tasks/viola.json').open() as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return listing(folder)
            write(todo, returned)
            claim.unlink()
    return listing(folder)


with patch.object(os, 'listdir', hand_back):
    assert session('viola', 15) == journal
hand_back(claim.parent)
assert lib.read_json(todo) == returned, 'replay reset a returned session to its original clock'
print('The journal and the returned clock agreed through replay.')
