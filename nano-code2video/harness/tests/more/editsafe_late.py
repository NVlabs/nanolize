# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Spare frames that arrive after their scene has ended, as it happened to a film of ten scenes: its scenes ended,
the film took its list of sources, and while it looked and while its editor worked the farms went on publishing
the spare frames of shots. The list before the edit was not the list the edit was made on, the film stopped
("edit sources changed"), and a plain resume stopped again, because more had arrived by then.

Here: two scenes of two shots, two spare frames asked at each end of every shot.
  A  ended long ago: the spare frames of its second shot were never rendered (their chunk still waits in
     farm/late, no worker is left on the farm) and never will be
  B  has just ended: a worker is still on its farm and renders the spare frames of its shots, one shot after the
     other; each look at the sources and each wait gives it the time for one more step
The film must deliver, with one editor session, and its cut may use the spare frames that came. On the tree before
this (0aba9d2) the film stops at its first look and again at the resume: the first assertion fails there.
Afterwards the spare frames of A's second shot turn up after all: the film, started again, is not stopped by
pictures it did not count."""
from _editsafe import *
import time

logged, seen = [], []
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(editor=True, cut_judges=0, plan_review='off', edit_wait_min=30), handle=2)
f.log = lambda *a: logged.append(' '.join(str(x) for x in a))
stand_in(f, [dict(clips=[part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S1', -1, 38), part('B.S2', 1, 48)], note='the third shot a little longer')], seen)
A, B = root / 'A', root / 'B'
never = take(A, spare_ids(1, 36, 2))
(A / 'farm' / 'late').mkdir()
(A / 'farm' / 'late' / 'h01_c0002.json').write_text('{}')
late = [take(B, spare_ids(0, 36, 2)), take(B, spare_ids(1, 48, 2))]
(B / 'farm' / 'workers').mkdir()
(B / 'farm' / 'handles').mkdir()
hb = B / 'farm' / 'workers' / 'w1.hb'
hb.touch()
steps = []


def farm_goes_on():
    """The next thing the farm of B does: the spare frames of one shot are published and their worker says how
    that ended; when both are done the worker leaves."""
    k = len(steps)
    if k < len(late):
        put(late[k])
        write(B / 'farm' / 'handles' / ('g%02d.json' % k), dict(sid='S%d' % (k + 1), asked=2, why='done', group=k, wid='w1', at=time.time()))
    elif k == len(late):
        hb.unlink()
    steps.append(k)


looks, real = [], f.clips_of


def clips_of(show, sc):                              # a look at the sources takes minutes in a real film: the farm goes on meanwhile
    out = real(show, sc)
    looks.append([c.get('handle') for c in out])
    farm_goes_on()
    return out


f.clips_of = clips_of
f.time.sleep = lambda s: farm_goes_on()              # and it goes on while somebody waits

rc = f.main()
assert rc == 0, 'the film stopped: %s (the spare frames it counted at each look: %s)' % (reason(), looks)
assert looks[0] == [2, 0, 2, 2] and all(x == looks[0] for x in looks) and len(looks) >= 3, looks      # before the edit, in the edit, in the cut: one list
assert len(seen) == 1 and seen[0]['role'] == 'editor'
assert '| `B.S1` |' in (run / 'edit' / 'CLIPS.md').read_text() and '2 before frame 1 and 2 after the last' in (run / 'edit' / 'CLIPS.md').read_text()
cut = lib.read_json(run / 'stage' / '3-cut.json')
assert [(p['clip'], p['from'], p['to']) for p in cut['parts']] == [('A.S1', 1, 48), ('A.S2', 1, 36), ('B.S1', -1, 38), ('B.S2', 1, 48)], cut['parts']
assert cut['frames'] == 172 and not cut['encode_failed'] and cut['cut_by'] == 'editor'
rec = lib.read_json(run / 'sources' / 'spare.json')
a, b = rec['scenes']['A'], rec['scenes']['B']
assert b['state'] == 'closed' and b['open'] == [] and b['shots'] == dict(S1=2, S2=2), b      # the film waited until B's worker had said how both shots ended
assert a['state'] == 'closed' and a['open'] == [] and a['shots'] == dict(S1=2, S2=0) and a['waited_s'] < 5, a      # nobody is left on A's farm: nothing to wait for
assert cut['spare']['scenes']['B'] == dict(state='closed', waited_s=b['waited_s'], open=[], counted=dict(S1=2, S2=2), asked=dict(S1=2, S2=2)), cut['spare']
assert cut['spare']['scenes']['A']['counted'] == dict(S1=2, S2=0) and cut['spare']['scenes']['A']['asked'] == dict(S1=2, S2=2)      # what was left open can be read off the record
assert any('the film waits for them' in x and 'B (S1 S2)' in x for x in logged), logged
assert not (run / 'blocked.json').exists() and (run / 'stop.flag').exists()

# pictures that come after the count was fixed are not counted, and a film that is started again is not stopped by them
put(never)
assert [c.get('handle') for c in real(show, sc)] == [2, 0, 2, 2]
n = len(looks)
assert f.main() == 0 and not (run / 'blocked.json').exists() and len(seen) == 1, reason()
assert all(x == [2, 0, 2, 2] for x in looks[n:])
print('ok: the film waited %.0f s of pretended farm work, counted %s, and delivered %d frames' % (b['waited_s'], looks[0], cut['frames']))
