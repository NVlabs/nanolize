# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film whose scenes start in waves, and one scene of the first wave stops to wait (gate.py): the other scenes
stay in work, the scenes of the later waves are still registered, and the film stops to wait only when nothing
else is left to go on. A clock that redo.py --film starts again while the driver runs is kept."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _film import *
import time

f, show, sc = film_run([[8], [8], [8]], cfg=dict(wave=1))
names = ['A', 'B', 'C']
for n in names:
    (root / n / 'stop.flag').unlink()                # not made yet
listed = lambda: [Path(x).name for x in (root / 'runs.txt').read_text().split()] if (root / 'runs.txt').exists() else []
t_redo = time.time() + 7.0
seen = []


def step(_):
    """What happens between two looks of the driver."""
    k = len(seen)
    seen.append(listed())
    if k == 0:
        assert seen[0] == ['A'], seen
        write(root / 'A' / 'blocked.json', dict(state='WAITING', stage='4-shots', reason='shot S1 needs 2 successful authors'))
    elif k == 1:
        assert seen[1] == ['A', 'B'], 'the scene of the next wave was not registered while A waits: %s' % seen
        clock = lib.read_json(run / 'scene_clock.json')
        clock['A'] = t_redo                          # as redo.py --film writes it
        write(run / 'scene_clock.json', clock)
        (root / 'B' / 'stop.flag').touch()
    elif k == 2:
        assert seen[2] == ['A', 'B', 'C'], seen
        (root / 'C' / 'stop.flag').touch()
    elif k == 3:                                     # B and C are done, A still waits: the driver must have stopped by now
        raise AssertionError('the film went on waiting with nothing left to do')


f.time.sleep = step
try:
    f.stage_scenes(show)
except f.ScenesBlocked as exc:
    assert len(seen) == 3, 'the film left when A stopped to wait; registered by then: %s' % seen[-1]
    assert exc.scenes == {'A': 'HELD'} and str(exc) == 'A HELD', (exc, exc.scenes)
else:
    raise AssertionError('a film with a scene that waits was taken as complete')
assert lib.read_json(run / 'scene_clock.json')['A'] == t_redo, 'the clock redo.py wrote was overwritten by the driver'

# The scene is released and ends: the same stage, started again, is complete.
(root / 'A' / 'blocked.json').unlink()
(root / 'A' / 'stop.flag').touch()
seen.clear()
res = f.stage_scenes(show)
assert {n: res['scenes'][n]['state'] for n in names} == {n: 'done' for n in names} and not seen, res

# A scene whose run was never made stops the film at once, as before.
(root / 'B' / 'config.json').rename(root / 'B' / 'config.aside')
try:
    f.stage_scenes(show)
except f.ScenesBlocked as exc:
    assert exc.scenes == {'B': 'MISSING'}, exc.scenes
else:
    raise AssertionError('a missing scene run passed')
print('review_film_wait ok')
