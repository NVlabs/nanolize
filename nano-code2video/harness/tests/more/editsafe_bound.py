# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The film waits for spare frames a bounded time, and then goes on with what is there.

1. A scene has ended, a worker stays on its farm and never finishes the spare frames: one shot has one of its
   two at each end, the other none. With `edit_wait_min: 2` the film waits two minutes of a pretended clock,
   fixes the counts at what is there (1 and 0), tells its editor so, delivers, and says in its records that the
   time was up and which shots were still in work. The driver is killed during the wait and started again: it
   goes on counting from the first time it asked, it does not wait the whole time again.
2. The pictures arrive after all: they are not counted, and the film, started again, is not stopped.
3. `edit_wait_min: 0` waits for nothing; a scene that asks for no spare frames (`handle` 0 or none) is not waited
   for and leaves no record; a record that cannot be written stops nothing; a scene whose farm is made again is
   settled again.
4. The age at which a worker counts as gone is the farm queue's own."""
from _editsafe import *
import os
import time

logged, seen = [], []
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(editor=True, cut_judges=0, plan_review='off', edit_wait_min=2), handle=2)
f.log = lambda *a: logged.append(' '.join(str(x) for x in a))
stand_in(f, [dict(clips=[part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S1', -5, 60), part('B.S2', -5, 60)], note='as long as they go')], seen)
es = f.editsafe
B = root / 'B'
outer = take(B, [1000 - 1, 1000 + 36 + 2])          # shot 1 keeps the spare frame next to each of its ends
rest = take(B, spare_ids(1, 48, 2))                  # shot 2 has none
(B / 'farm' / 'workers').mkdir()
hb = B / 'farm' / 'workers' / 'w1.hb'
hb.touch()


class Killed(BaseException):                        # as a signal ends the driver: no handler of the film catches it
    pass


class Clock:
    """Pretended time: a sleep takes no time and moves the clock; the worker on B's farm stays alive."""
    def __init__(self):
        self.t, self.sleeps, self.kill_at = float(int(time.time())), [], None

    def time(self):
        return self.t

    def sleep(self, s):
        if self.kill_at is not None and len(self.sleeps) >= self.kill_at:
            raise Killed()
        self.sleeps.append(s)
        self.t += s
        os.utime(hb, (self.t, self.t))

    def strftime(self, *a):
        return time.strftime(*a)


clock = es.time = Clock()
os.utime(hb, (clock.t, clock.t))
assert es.spare_open(B) == ['S1', 'S2'] and es.spare_open(root / 'A') == []

# ---- 1. the bound, over a restart of the driver
clock.kill_at = 3
try:
    f.main()
except Killed:
    pass
else:
    raise AssertionError('the film did not wait')
rec = lib.read_json(run / 'sources' / 'spare.json')
assert rec['bound_min'] == 2 and 'ended' not in rec['scenes']['B'] and rec['scenes']['B']['since'] == clock.t - 45, rec
assert rec['scenes']['A']['state'] == 'closed' and rec['scenes']['A']['shots'] == dict(S1=2, S2=2)      # A was settled at the first look
assert not (run / 'stage' / '3-edit.json').exists() and not seen
clock.kill_at = None
rc = f.main()
assert rc == 0, reason()
assert clock.sleeps == [15.0] * 8, clock.sleeps                            # three before the kill, five after: 120 s in all
rec = lib.read_json(run / 'sources' / 'spare.json')
b = rec['scenes']['B']
assert b['state'] == 'bound' and b['open'] == ['S1', 'S2'] and b['waited_s'] == 120.0 and b['shots'] == dict(S1=1, S2=0) and b['asked'] == dict(S1=2, S2=2), b
assert any('the time was up' in x and "'B': ['S1', 'S2']" in x for x in logged), logged
doc = (run / 'edit' / 'CLIPS.md').read_text()
assert '| `B.S1` |' in doc and '1 before frame 1 and 1 after the last' in doc
cut = lib.read_json(run / 'stage' / '3-cut.json')
assert [(p['clip'], p['from'], p['to']) for p in cut['parts']] == [('A.S1', 1, 48), ('A.S2', 1, 36), ('B.S1', 0, 37), ('B.S2', 1, 48)], cut['parts']
assert cut['spare'] == dict(bound_min=2, scenes=dict(A=dict(state='closed', waited_s=0.0, open=[], counted=dict(S1=2, S2=2), asked=dict(S1=2, S2=2)),
                                                      B=dict(state='bound', waited_s=120.0, open=['S1', 'S2'], counted=dict(S1=1, S2=0), asked=dict(S1=2, S2=2)))), cut['spare']
assert len(seen) == 1 and (run / 'stop.flag').exists()

# ---- 2. what comes later is not counted, and stops nothing
put(outer)
put(rest)
assert [c.get('handle') for c in f.clips_of(show, sc)] == [2, 2, 1, 0]
assert f.main() == 0 and not (run / 'blocked.json').exists() and len(seen) == 1 and len(clock.sleeps) == 8, reason()

# ---- 3. no wait asked; nothing to wait for; a farm that was made again
gone = take(B, spare_ids(1, 48, 2))
said = []
one = dict(scenes=dict(B=dict(ok=True)))
rec = es.settle(root / 'film0', root, ['B'], one, dict(edit_wait_min=0), lambda *a: said.append(a))
assert rec['scenes']['B']['state'] == 'bound' and rec['scenes']['B']['waited_s'] == 0.0 and rec['scenes']['B']['open'] == ['S2'] and rec['scenes']['B']['shots'] == dict(S1=2, S2=0) and len(clock.sleeps) == 8, rec
write(root / 'C' / 'farm' / 'plan.json', dict(groups=[dict(sid='S1', frames=10), dict(sid='S2', frames=10, handle=0)]))
assert es.scene_key(root / 'C') is None and es.spare_open(root / 'C') == []
assert es.settle(root / 'film1', root, ['C'], dict(scenes=dict(C=dict(ok=True))), {}, lambda *a: said.append(a)) is None
assert not (root / 'film1').exists() and len(said) == 1                     # only the film that had something to count said so
sp = es.spare(root / 'film1', root)
assert es.count(sp, 'C', 'S1', 0) == 0 and es.count(sp, 'B', 'S1', 2) == 2      # a film that fixed nothing counts what is there
assert not (root / 'film1').exists()
(root / 'film2').mkdir()
(root / 'film2' / 'sources').write_text('in the way')
try:
    es.settle(root / 'film2', root, ['B'], one, dict(edit_wait_min=2), lambda *a: said.append(a))
except OSError:
    assert len(clock.sleeps) == 8
else:
    raise AssertionError('the editor could start without a durable count')
key = es.scene_key(B)
write(B / 'stage' / '6-farm.json', dict(frames=84, _start=1.0, _end=2.0))   # the farm of B is made again: its record is another one
assert es.scene_key(B) != key
sp = es.spare(run, root)
assert es.count(sp, 'B', 'S1', 2) == 2 and es.count(sp, 'A', 'S1', 5) == 2  # B's old count holds no longer; A's does
clock.t += 1000
os.utime(hb, (clock.t, clock.t))
before = len(clock.sleeps)
rec = es.settle(run, root, ['A', 'B'], sc, dict(edit_wait_min=1), lambda *a: None)
assert rec['scenes']['B']['key'] == es.scene_key(B) and rec['scenes']['B']['state'] == 'bound' and rec['scenes']['B']['waited_s'] == 60.0, rec['scenes']['B']
assert len(clock.sleeps) - before == 4 and rec['scenes']['B']['shots'] == dict(S1=2, S2=0) and rec['scenes']['A']['shots'] == dict(S1=2, S2=2)
hb.unlink()                                          # the worker has left: nobody will render what is missing
assert es.spare_open(B) == []
put(gone)

# ---- 4. one age for a worker that is gone
import fq  # noqa: E402
assert es.DEAD_AFTER == fq.DEAD_AFTER
print('ok: waited %d s in %d steps over a restart, counted %s' % (sum(clock.sleeps[:8]), 8, b['shots']))
