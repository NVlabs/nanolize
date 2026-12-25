# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The word `hold` in the film's wave.txt registers no scene: a pause to read a plan before its scenes start. A
number in the file lifts it (and is the wave from then on), the driver says each change once, and what the file
may say is read as documented: a number below one is one, anything else is the configured wave."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _film import *
import time as real


class Clock:
    """The film's clock: the test acts between two looks of the driver."""
    steps = None

    def sleep(self, _):
        self.steps.pop(0)()

    def __getattr__(self, k):
        return getattr(real, k)


f, show, sc = film_run([[8], [8], [8]])
f.time = clock = Clock()
wave = run / 'wave.txt'

# ---- the unit: what the file may say
for text, want in (('hold', f.HOLD), (' HOLD\n', f.HOLD), ('3', 3), ('0', 1), ('-2', 1), ('later', 0), ('', 0)):
    wave.write_text(text)
    assert f.wave_now() == want, (text, f.wave_now(), want)
wave.unlink()
assert f.wave_now() == 0, 'no file: the configured wave (all at once)'

# ---- the driver: held from before the first look, then one scene at a time
listed = lambda: [x for x in (root / 'runs.txt').read_text().split('\n') if x.strip()] if (root / 'runs.txt').exists() else []
said = lambda word: sum(1 for x in (run / 'sched.log').read_text().split('\n') if word in x)
wave.write_text('hold\n')
looks = []
clock.steps = [lambda: looks.append(len(listed())),                                  # held: nothing is registered
               lambda: (looks.append(len(listed())), wave.write_text('1\n')),        # still held; then one at a time
               lambda: looks.append(len(listed())),                                  # the first scene (it has ended already)
               lambda: (looks.append(len(listed())), wave.write_text('hold\n')),     # the second; then held again
               lambda: looks.append(len(listed())),                                  # held: the third waits
               lambda: (looks.append(len(listed())), wave.unlink()),                 # the file moved away: the configured wave
               lambda: looks.append(len(listed()))]                                  # the third scene
res = f.stage_scenes(show)
assert looks == [0, 0, 1, 2, 2, 2, 3] and not clock.steps, looks
assert len(listed()) == 3 and all(v['state'] == 'done' for v in res['scenes'].values()), (listed(), res)
assert said('wave.txt says hold') == 2 and said('the hold in wave.txt is lifted') == 2, (run / 'sched.log').read_text()[-1500:]
print('film_wave_hold ok')
