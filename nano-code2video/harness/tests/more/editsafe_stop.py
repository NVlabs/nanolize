# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film that stops because its sources changed names what changed, and a plain resume goes on.

1. The stop. A frame of scene B is rendered again between the film's look at its sources and its editor's: the
   edit was made on another list than the film took. The film stops ("edit sources changed") and the reason names
   the scene, the shot, the field and both values.
2. Resume, the sources stand still now: the edit is the edit of these sources, and the film goes on with it
   without a second editor.
3. An older list whose used ranges are unchanged. A spare frame that the edit does not use disappears: the film,
   started again, keeps the edit and says so.
4. An older list in which a used range changed. A spare frame that the edit uses disappears: the edit is set
   aside (stage record, session, edit folder in redo-<time>/), a second editor makes it again, the film delivers.
   The driver is killed right after that second edit and started again as a new process: the list the edit was
   made on is on disk, so the edit is not made a third time.
5. After the film was cut, a frame is rendered again: the film stops with the reason and moves nothing; the cut's
   own check names what changed too."""
from _editsafe import *
import hashlib

logged, seen = [], []
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(editor=True, cut_judges=0, plan_review='off', edit_wait_min=30), handle=2)
f.log = lambda *a: logged.append(' '.join(str(x) for x in a))
first = dict(clips=[part('A.S1', -1, 50), part('A.S2', 1, 36), part('B.S1', 1, 36), part('B.S2', 1, 48)], note='the first shot with its spare frames')
second = dict(clips=[part('A.S1', -1, 50), part('A.S2', 1, 36), part('B.S1', 1, 36), part('B.S2', 1, 48)], note='the same again')
stand_in(f, [first, second], seen)
es = getattr(f, 'editsafe', None)                    # (a tree before this has none: the first assertion fails there, on the reason of the stop)
A, B = root / 'A', root / 'B'
other = pictures(1)[0]


def again(d, fid):
    """A picture of a scene is rendered again: other bytes, with their receipt."""
    p = d / 'farm' / 'out' / ('%04d.png' % fid)
    assert p.read_bytes() != other
    p.write_bytes(other)
    rec = lib.read_json(p.with_suffix('.json'))
    write(p.with_suffix('.json'), dict(rec, sha256=hashlib.sha256(other).hexdigest()))


looks, real, hold = [], f.clips_of, [True]


def clips_of(show, sc):
    out = real(show, sc)
    looks.append(out)
    if len(looks) == 1:
        again(B, 1005)                               # between the film's look and its editor's
    return out


def cut_later(show, sc, ed):                         # the film is not cut while the test goes on with the edit
    if hold[0]:
        raise f.ScenesBlocked('the cut is held back by the test')
    return real_cut(show, sc, ed)


real_cut, f.clips_of, f.stage_cut = f.stage_cut, clips_of, cut_later

# ---- 1. the stop names its reason
assert f.main() == 2
why = reason()
old, new = looks[0][2]['pictures']['5'], looks[1][2]['pictures']['5']
assert old != new and len(old) == 64
assert why.startswith('edit sources changed: scene B shot S1 (`B.S1`): `frame 5` %s... in the list '
                      'the film took, %s... in the list the edit was made on a moment later' % (old[:12], new[:12])), why
assert 'B.S2' not in why
assert 'an edit whose every range is unchanged in it is kept' in why and lib.read_json(run / 'blocked.json')['stage'] == '3-edit'
assert len(seen) == 1 and (run / 'stage' / '3-edit.json').exists() and not (run / 'stop.flag').exists()
ed1 = lib.read_json(run / 'stage' / '3-edit.json')
assert es.list_of(run, ed1['slate']) == looks[1] and lib.read_json(es.list_path(run, ed1['slate']))['clips'] == looks[1]      # the list of the edit is on disk

# ---- 2. resume: the sources stand still, the film goes on with the edit it has
sys.argv.append('--resume')
assert f.main() == 2 and reason() == 'the cut is held back by the test' and lib.read_json(run / 'blocked.json')['stage'] == '3-cut', reason()
assert len(seen) == 1 and lib.read_json(run / 'stage' / '3-edit.json') == ed1 and not list(run.glob('redo-*'))
assert lib.read_json(run / 'previous-block.json')['reason'] == why

# ---- 3. a spare frame the edit does not use is gone: the edit is kept
gone = take(B, [2000 + 48 + 2])                      # the outer spare frame after B.S2
n = len(logged)
assert f.main() == 2 and reason() == 'the cut is held back by the test', reason()
assert looks[-1][3]['handle'] == 1 and looks[1][3]['handle'] == 2
kept = [x for x in logged[n:] if 'kept as made' in x]
assert len(kept) == 1 and 'scene B shot S2 (`B.S2`): spare frames (`handle`) 2 then, 1 now' in kept[0], logged[n:]
assert len(seen) == 1 and lib.read_json(run / 'stage' / '3-edit.json') == ed1 and not list(run.glob('redo-*'))

# ---- 4. a spare frame the edit uses is gone: the edit is made again
take(A, [1000])                                      # frame 0 of A.S1, which the edit plays
n = len(logged)
hold[0] = False


class Killed(BaseException):                        # as a signal ends the driver: no handler of the film catches it
    pass


def dies(*a):
    raise Killed()


made, es.edit_made = es.edit_made, dies              # the driver dies right after the second edit, before anything else is done with it
try:
    f.main()
except Killed:
    pass
else:
    raise AssertionError('the driver went on')
es.edit_made = made
ed2 = lib.read_json(run / 'stage' / '3-edit.json')
assert len(seen) == 2 and ed2['ok'] and es.list_path(run, ed2['slate']).is_file()      # the list an edit is made on is written down when it is taken
es.LISTS.clear()                                     # a new process remembers nothing
es.HOME[0] = None
take(B, [1000 - 1])                                  # meanwhile a spare frame that the new edit does not use is gone: the edit is kept, by the list on disk
assert f.main() == 0, reason()
moved = sorted(run.glob('redo-*'))
assert len(moved) == 1 and lib.read_json(moved[0] / 'stage' / '3-edit.json') == ed1 and (moved[0] / 's' / 'edit' / 'work' / 'out' / 'edit.json').is_file() \
    and (moved[0] / 'edit' / 'CLIPS.md').is_file(), [str(p.relative_to(run)) for p in moved[0].rglob('*')][:20]
said = [x for x in logged[n:] if 'the edit is made again' in x]
assert len(said) == 1 and 'scene A shot S1 (`A.S1`): spare frames (`handle`) 2 when the edit was made, 0 now' in said[0], logged[n:]
assert len(seen) == 2 and seen[1]['name'] == 'edit' and len([x for x in logged[n:] if 'kept as made' in x]) == 1, logged[n:]
assert lib.read_json(run / 'stage' / '3-edit.json') == ed2
assert ed2['ok'] and ed2['slate'] != ed1['slate'] and ed2['edl'][0] == part('A.S1', 1, 48), ed2['edl']      # the second cut, held to what the shot has now
cut = lib.read_json(run / 'stage' / '3-cut.json')
assert cut['frames'] == 48 + 36 + 36 + 48 and cut['cut_by'] == 'editor' and (run / 'stop.flag').exists()
import records
told = [e for e in records.read(run) if e.get('ev') == 'stage' and e.get('what') == 'again']
assert len(told) == 1 and told[0]['stage'] == '3-edit' and told[0]['into'] == moved[0].name and 'spare frames' in told[0]['why'], told      # the film's record says so
assert f.main() == 0 and len(seen) == 2 and len(list(run.glob('redo-*'))) == 1      # started again: nothing more happens

# ---- 5. after the cut: stopped with the reason, nothing moved
again(A, 1010)
n = len(looks)
assert f.main() == 2
why = reason()
a, b = looks[n - 1][0]['pictures']['10'], looks[-1][0]['pictures']['10']
assert why.startswith('edit sources changed: scene A shot S1 (`A.S1`): `frame 10` %s... when the edit '
                      'was made, %s... now' % (a[:12], b[:12])) and 'The film was already cut' in why, why
assert len(seen) == 2 and len(list(run.glob('redo-*'))) == 1 and lib.read_json(run / 'stage' / '3-edit.json') == ed2
try:                                                 # a film without an editor meets the cut's own check
    es.cut_made(run, cut, 'the request of other sources', f.slate(show, looks[-1]), None, f.ScenesBlocked)
except f.ScenesBlocked as exc:
    assert str(exc).startswith('cut sources changed: scene A shot S1 (`A.S1`): `frame 10` %s... when '
                               'the cut was made, %s... now' % (a[:12], b[:12])), str(exc)
else:
    raise AssertionError('a cut of other sources passed')
print('ok:', why[:150])
