# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two redos of one run within the same second. The folder of a redo is named by the second: the second redo moved
its things into the folder of the first, wrote over its flags and stopped halfway at the first folder that was
already there, leaving a run that was neither before nor after. Each redo has its own folder now."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time as real
import records

redo = module('redo')


class Clock:                                        # both redos happen in the same second
    def strftime(self, fmt, *a):
        return '1220-101500' if fmt == '%m%d-%H%M%S' else real.strftime(fmt, *a)

    def __getattr__(self, k):
        return getattr(real, k)


redo.time = Clock()
write(run / 'stage/5-fix.json', dict(_start=1.0, _end=2.0))


def again(what):
    (run / 'farm').mkdir()
    (run / 'farm' / 'plan.json').write_text(what)
    (run / 'failed.flag').write_text(what)
    sys.argv = ['redo.py', str(run), '--from', '6-farm']
    redo.main()


again('first')
try:
    again('second')
except OSError as exc:
    raise AssertionError('the second redo stopped halfway in the folder of the first: %r; left in the run: %s'
                         % (exc, sorted(p.name for p in run.iterdir() if p.name in ('farm', 'failed.flag'))))
got = sorted(p.name for p in run.glob('redo-*'))
assert got == ['redo-1220-101500', 'redo-1220-101500-2'], got
assert [(run / n / 'farm/plan.json').read_text() for n in got] == ['first', 'second'] == [(run / n / 'failed.flag').read_text() for n in got]
assert not (run / 'farm').exists() and not (run / 'failed.flag').exists()
records._pass.clear()
assert records.pass_no(run) == 3, 'each redo is one more pass of the run'
print('review_redo_twice ok')
