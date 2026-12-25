# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The joined scene of all_joined.py, built up one package at a time: where does it break when it breaks?

Five scenes side by side, each one long take of 240 frames led by data with a go-ahead before the farm, and each
with the keys of one more package than the one before: data; + the late sound; + the proof; + closure acting;
+ the quality check acting (all_joined.py has the rest). Each must end well with its film. The runs are kept in
~/work/joined/ladder_<name>/run and a short form of every record is printed, whatever the outcome."""
import concurrent.futures

from _joined import Checks, RUNGS, config, ended, make, summary

ck = Checks()
names = [n for n, _ in RUNGS[:-1]]
with concurrent.futures.ThreadPoolExecutor(len(names)) as pool:      # (each scene is a process of its own; the threads only wait)
    got = dict(zip(names, pool.map(lambda n: make('ladder_' + n, config(n)), names)))
for n in names:
    run, starts = got[n]
    print('==== up to %s\n%s' % (n, '\n'.join(summary(run, starts))), flush=True)
for n in names:
    run, starts = got[n]
    ck.true('the scene with the keys up to `%s` ended well, with its film' % n, ended(run, starts), summary(run, starts)[:4])
ck.end('all_ladder: the long take led by data ends well with each package added: %s' % ', '.join(names))
