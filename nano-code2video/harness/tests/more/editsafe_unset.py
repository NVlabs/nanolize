# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Spare frames that arrive late in a film that has no `edit_wait_min`: the film does not wait for them and does
not fix their count, and it must not throw a valid edit away for them either.

As it happened to two films: the scenes ended, the film took its list of sources, and while it looked the farm of
the last scene went on publishing spare frames. The editor was given a list with more of them than the film had
taken a moment before; the edit was valid and used nothing that changed afterwards; the film stopped ("edit
sources changed"), and a plain resume stopped again, because still more had arrived by then. Each time somebody
moved the edit aside by hand and a second editor was paid.

Here: two scenes of two shots, two spare frames asked at each end of every shot, the film of a kettle that is
filled and boils (the subject says nothing to the program).
  A  ended long ago; the spare frames of its second shot were never rendered
  B  has just ended: the spare frames of its second shot come while the film works, one pair after the film took
     its list (so the editor sees one at each end and uses it), the other pair after the film is made
The film must deliver with one editor session, and its cut is the editor's: the shots are what the editor was
given, only the list the film took a moment earlier is another one. Started again as a new driver after more
spare frames have come (B's other pair, and A's missing ones after all), it is not stopped by pictures its edit
does not use: the list the edit was made on is read from disk. A spare frame the edit does use, taken away, still
stops the film, and the stop names the shot and both counts; so does a frame of a shot's own that was rendered
again. On the tree before this the first assertion fails: the film stops at once."""
from _editsafe import *

logged, seen = [], []
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(editor=True, cut_judges=0, plan_review='off'), handle=2)
f.log = lambda *a: logged.append(' '.join(str(x) for x in a))
cut_of_editor = [part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S1', -1, 38), part('B.S2', 0, 49)]
stand_in(f, [dict(clips=cut_of_editor, note='the last two shots a little longer')], seen)
A, B = root / 'A', root / 'B'
never = take(A, spare_ids(1, 36, 2))
outer = take(B, [1999, 2050])                        # of B.S2: the outer pair comes after the film is made,
late = [take(B, [2000, 2049])]                       # the inner one after the film took its list and before the editor is given the shots
looks, real = [], f.clips_of


def clips_of(show, sc):                              # a look at the sources takes minutes in a real film: the farm goes on meanwhile
    out = real(show, sc)
    looks.append([c.get('handle') for c in out])
    if late:
        put(late.pop(0))
    return out


f.clips_of = clips_of
rc = f.main()
assert rc == 0, 'the film stopped: %s (the spare frames it saw at each look: %s)' % (reason(), looks)
assert looks[:3] == [[2, 0, 2, 0], [2, 0, 2, 1], [2, 0, 2, 1]], looks      # what the film took, what the editor was given, what is there after the edit
assert len(seen) == 1 and seen[0]['role'] == 'editor'
cut = lib.read_json(run / 'stage' / '3-cut.json')
assert [part(p['clip'], p['from'], p['to']) for p in cut['parts']] == cut_of_editor and cut['cut_by'] == 'editor' and not cut['encode_failed'], cut['parts']
ed = lib.read_json(run / 'stage' / '3-edit.json')
kept = sorted(p.name for p in (run / 'sources').iterdir())
assert kept == ['edit-%s.json' % ed['slate'][:16]], kept            # the list the edit was made on, and nothing else: nobody waited, nothing was counted
assert [c.get('handle') for c in lib.read_json(run / 'sources' / kept[0])['clips']] == [2, 0, 2, 1]
said = [x for x in logged if x.startswith('sources:')]
assert len(said) == 1 and 'kept as made' in said[0] and 'no difference in the shots since the edit' in said[0], said
assert 'spare' not in cut and 'source_slate' not in cut and not (run / 'blocked.json').exists()

# a new driver, after more spare frames have come: the list of the edit is read from disk, and the film is not stopped
put(outer)
put(never)
f.editsafe.LISTS.clear()
n = len(looks)
assert f.main() == 0 and not (run / 'blocked.json').exists() and len(seen) == 1, reason()
said = [x for x in logged if x.startswith('sources:')]
assert looks[n] == [2, 2, 2, 2] and len(said) == 2 and 'kept as made' in said[1], (looks[n:], said)
assert 'scene A shot S2 (`A.S2`): spare frames (`handle`) 0 then, 2 now; scene B shot S2 (`B.S2`): spare frames (`handle`) 1 then, 2 now' in said[1], said[1]
assert lib.read_json(run / 'stage' / '3-cut.json')['receipt'] == cut['receipt']      # nothing was cut again

# a spare frame the edit uses is gone: that is a change of what it uses, and the film stops and says which
gone = take(B, [999, 1038])
f.editsafe.LISTS.clear()
assert f.main() == 2 and len(seen) == 1
why = reason()
assert why == 'edit sources changed: scene B shot S1 (`B.S1`): spare frames (`handle`) 2 when the edit was made, 1 now', why
put(gone)
f.editsafe.LISTS.clear()
sys.argv.append('--resume')
assert f.main() == 0 and len(seen) == 1 and not (run / 'blocked.json').exists(), reason()

# a frame of a shot's own is rendered again: the edit is not the edit of these pictures, and the film stops
p = B / 'farm' / 'out' / '1005.png'
other = (B / 'farm' / 'out' / '1006.png').read_bytes()
p.write_bytes(other)
write(p.with_suffix('.json'), dict(lib.read_json(p.with_suffix('.json')), sha256=hashlib.sha256(other).hexdigest()))
f.editsafe.LISTS.clear()
assert f.main() == 2 and len(seen) == 1
why = reason()
assert why.startswith('edit sources changed: scene B shot S1 (`B.S1`): the fingerprint of the scene\'s rendered frames (`delivery`) ') and 'handle' not in why, why      # (B.S2 has more spare frames than the edit saw, and that is not what stops it)
print('ok: the film saw %s spare frames at its first three looks, kept its edit and delivered %d frames' % (looks[:3], cut['frames']))
