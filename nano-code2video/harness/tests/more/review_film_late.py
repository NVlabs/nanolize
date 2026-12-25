# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A required scene that is over its time. While a scheduler works on it the film waits (and says so once in the
pool's alarm log): a film that stopped would not come back when the scene ends. Without a scheduler it is LATE and
the film stops to wait. A scene that was released a moment ago is not taken for one without a scheduler."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _film import *
import time as real


class Clock:
    """The film's clock: the test moves it on and acts between two looks of the driver."""
    skew, steps = 0.0, None

    def time(self):
        return real.time() + self.skew

    def sleep(self, _):
        self.steps.pop(0)()

    def __getattr__(self, k):
        return getattr(real, k)


f, show, sc = film_run([[8], [8], [8]])
f.time = clock = Clock()
names = ['A', 'B', 'C']
(root / 'runs.txt').write_text(''.join(str(root / n) + '\n' for n in names))
for n in names:
    (root / n / 'lease').mkdir()
beat = lambda n, age=0.0, name='hb': write(root / n / 'lease' / name, dict(t=clock.time() - age, term=1))
alarms = lambda: [x for x in (root / 'alarm.log').read_text().split('\n') if 'over its time' in x] if (root / 'alarm.log').exists() else []

# ---- 1. late with a scheduler at work: the film waits and says so once, then takes the scene when it ends
(root / 'B' / 'stop.flag').unlink()
write(run / 'scene_clock.json', dict(B=clock.time() - 1000))        # the limit of this film is one minute
beat('B')
looks = []
clock.steps = [lambda: (looks.append(len(alarms())), beat('B')),
               lambda: (looks.append(len(alarms())), (root / 'B' / 'stop.flag').touch())]
res = f.stage_scenes(show)
assert looks == [1, 1] and res['scenes']['B']['state'] == 'done' and not clock.steps, (looks, res)
assert alarms()[0].split()[2:5] == ['run', 'scene', 'B'], alarms()

# ---- the unit: what counts as a scheduler at work
now = clock.time()
assert not f.in_work(root / 'C', now, now), 'a scene no scheduler ever worked on'
beat('B', 1000)
assert not f.in_work(root / 'B', now, now - 1000) and f.in_work(root / 'B', now, now - 100), 'silent for long; released a moment ago'
beat('B', 20, 'hb.gone')
assert f.in_work(root / 'B', now, now - 1000), 'its node left in order a moment ago: another one takes it'
(root / 'B' / 'lease' / 'hb.gone').unlink()

# ---- 2. late and no scheduler for long: the film stops to wait, as before
(root / 'B' / 'stop.flag').unlink()
beat('B', 1000)
clock.skew += 400                                    # the driver's own start is not the excuse
clock.steps = [lambda: setattr(clock, 'skew', clock.skew + 400)]
try:
    f.stage_scenes(show)
except f.ScenesBlocked as exc:
    assert exc.scenes == {'B': 'LATE'} and not clock.steps, exc.scenes
else:
    raise AssertionError('a late scene without a scheduler passed')

# ---- 3. a scene that waited is released while the film watches: the pool needs a moment to start its scheduler
(root / 'C' / 'stop.flag').unlink()
write(root / 'B' / 'blocked.json', dict(state='WAITING', stage='4-shots', reason='test'))
clock.steps = [lambda: (setattr(clock, 'skew', clock.skew + 400), beat('C')),                      # B waits, C in work (and late)
               lambda: ((root / 'B' / 'blocked.json').unlink(), (root / 'C' / 'stop.flag').touch()),   # B released, C ends
               lambda: (setattr(clock, 'skew', clock.skew + 400), beat('B')),                     # B's scheduler is back
               lambda: (root / 'B' / 'stop.flag').touch()]
res = f.stage_scenes(show)
assert not clock.steps and all(res['scenes'][n]['state'] == 'done' for n in names), res
print('review_film_late ok')
