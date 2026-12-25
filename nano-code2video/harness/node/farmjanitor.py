#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Return the chunks of dead render workers to the queue, for every open farm of a pool.

    python3 node/farmjanitor.py POOL [--every 60] [--once]

Workers do this for each other when they claim a chunk. When the last workers of a farm die together (their node
is killed or preempted) while the queue is empty, nobody is left to do it: the chunks stay claimed, no node sees
work, and the run waits for ever (found by the fault test of 2026-12-19: 28 of 47 frames, no workers, two idle
nodes). One light process per pool on the login node closes that gap for schedulers and nodes that are already
running; newer schedulers do the same themselves. Stops when POOL/janitor.stop exists or every run has ended."""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent           # the install root
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401
import release  # noqa: E402
from fq import Queue  # noqa: E402

POOL = Path(sys.argv[1]).resolve()
EVERY = int(sys.argv[sys.argv.index('--every') + 1]) if '--every' in sys.argv else 60
ONCE = '--once' in sys.argv


def runs():
    try:
        return [Path(x) for x in (POOL / 'runs.txt').read_text().split() if x]
    except OSError:
        return []


def sweep():
    alive = 0
    for run in runs():
        if (run / 'stop.flag').exists() or (run / 'failed.flag').exists():
            continue
        alive += 1
        try:
            release.verify(run)
        except release.Mismatch as exc:
            print('ALARM', exc, flush=True)
            continue
        farm = run / 'farm'
        try:
            if not (farm / 'open').exists() or (farm / 'closed').exists():
                continue
            back = Queue(farm, 'janitor').requeue_dead()
        except OSError:
            continue
        if back:
            print(time.strftime('%H:%M:%S'), run.name, 'chunks of dead workers back in the queue:', back, flush=True)
    return alive


while True:
    n = sweep()
    if ONCE or n == 0 or (POOL / 'janitor.stop').exists():
        break
    time.sleep(EVERY)
