# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A redo starts the shot authors from set_r1. A restart replays the input of that pass."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

s, redo = module(), module('redo')
s.CFG.update(pool=None, plan_review='off')
write(s.HAND / 'regions.json', [dict(id='LOOM', title='Loom', brief='Weave a cloth.', moving=['heddles'],
                                    box=[], seen={}, inventory=[], disorder=[])])
write(s.HAND / 'contracts.json', dict(shots=[dict(id='S1', frames=9, size='close')]))
name = 'region_loom.py'
old, fixed = '# old spacing\n', '# corrected spacing\n'
(s.SET / name).write_text(old)
s.reset_set('3-look')
write(run / 'stage/3-look.json', dict(_start=1, _end=2))
shutil.copytree(s.SET, run / 'set_r1')
write(run / 'stage/.4-shots.start', 3)
s.reset_set('4-shots')
(s.SET / name).write_text('# partial overlay\n')
(run / 'failed.flag').touch()
(run / 'set_r1' / name).write_text(fixed)

sys.argv = ['redo.py', str(run), '--from', '4-shots', '--dry']
redo.main()
snap = run / 'stage/.4-shots.input' / name
assert snap.read_text() == old and not list(run.glob('redo-*'))
sys.argv.pop()
ready = []
rename = os.rename


def move(src, dst):
    rename(src, dst)
    if src == run / 'failed.flag':                  # a pool node can start the scheduler from here on
        ready.append((s.SET / name).exists() and (s.SET / name).read_text() == fixed)


with patch.object(redo.os, 'rename', move):
    redo.main()
assert (s.SET / name).read_text() == fixed


class HandedOut(Exception):
    pass


# Run the actual hand-out up to the first round-two session, without starting it.
s.set_report = lambda d: dict(rep=True, out=d, views={})
with patch.object(s, 'prod', side_effect=HandedOut):
    try:
        s.stage('4-shots', lambda: s.stage_shots(dict(view_task='views', loaded=dict(LOOM='loaded'))))
    except HandedOut:
        pass
got = (s.S / 'r2_loom' / 'inputs/out' / name).read_text()
assert got == fixed, 'round two got the stale shot input after redo: ' + got
assert (s.LIVE2 / name).read_text() == fixed and ready == [True]
assert (run / 'stage/.3-look.input' / name).read_text() == old
assert [p.read_text() for p in run.glob('redo-*/stage/.4-shots.input/' + name)] == [old]

(s.SET / name).write_text('# another partial overlay\n')
s.reset_set('4-shots')
assert (s.SET / name).read_text() == snap.read_text() == fixed
print('redo_input ok: round two and its replay got the corrected set')
