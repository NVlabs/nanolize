# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""An edit that is made again keeps what did not change.

As it happened: an accepted edit was set aside because of its sources, a second editor was asked as if the film had never
been cut, chose another order, and a clock that ran forward in the first cut ran backwards in the second. No check could
tell: the first editor had written why the order mattered, and nobody handed that on.

1. A film of two scenes at a potter's wheel. After the edit one picture of a shot that it plays is rendered again. The
   next editor gets the earlier cut, what its editor wrote, and why it was set aside. A first cut that plays two shots
   that did not change the other way round is refused and the pair is named; the changed shot may go anywhere.
2. If the last editor turns them round again, that cut is taken (the film would have none otherwise) and its notes say so.
3. The first edit of a film gets nothing of this."""
from _editsafe import *
import hashlib

seen, logged = [], []
f, show, sc = film_run([[48, 36], [36, 48]], cfg=dict(editor=True, cut_judges=0, plan_review='off', edit_wait_min=0), handle=2)
f.log = lambda *a: logged.append(' '.join(str(x) for x in a))
A1, A2, B1, B2 = part('A.S1', 1, 48), part('A.S2', 1, 36), part('B.S1', 1, 36), part('B.S2', 1, 48)
first = dict(clips=[A1, B1, A2, B2], note='the jug only empties')
answers = [first, dict(clips=[A2, A1, B2, B1], note='a wide shot to close'), dict(clips=[A2, A1, B1, B2], note='kept')]
stand_in(f, answers, seen)
session = f.new_session


def with_words(name, text, role, files=(), **kw):
    d = session(name, text, role, files=files, **kw)
    seen[-1]['read'] = {rel: Path(src).read_text() for src, rel in files if rel.startswith('EARLIER')}
    (d / 'work/out/EDIT.md').write_text('The water in the jug sinks from B.S1 to B.S2: this order has to stay.\n')
    return d


f.new_session = with_words
hold, real_cut = [True], f.stage_cut


def cut_later(show, sc, ed):
    if hold[0]:
        raise f.ScenesBlocked('the cut is held back by the test')
    return real_cut(show, sc, ed)


f.stage_cut = cut_later
assert f.main() == 2 and reason() == 'the cut is held back by the test' and len(seen) == 1, reason()
assert not seen[0]['read'] and 'were cut before' not in seen[0]['text']                                  # 3. a first edit

# ---- 1. a picture that the edit plays is rendered again
other = pictures(1)[0]
p = root / 'A/farm/out/2010.png'
assert p.read_bytes() != other
p.write_bytes(other)
write(p.with_suffix('.json'), dict(lib.read_json(p.with_suffix('.json')), sha256=hashlib.sha256(other).hexdigest()))
sys.argv.append('--resume')
hold[0] = False
assert f.main() == 0, reason()
ed = lib.read_json(run / 'stage/3-edit.json')
order = lambda edl: [x['clip'] for x in edl]
assert seen[1].get('read'), 'the editor who replaces an accepted cut is not told that there was one (files: %s); the film plays %s, it played %s' % (
    seen[1]['files'], order(ed['edl']), order(first['clips']))
assert len(seen) == 3 and json.loads(seen[1]['read']['EARLIER.json']) == first and 'this order has to stay' in seen[1]['read']['EARLIER.md']
assert 'scene A shot S2 (`A.S2`): `frame 10`' in seen[1]['text'] and 'Keep its order and its ranges' in seen[1]['text']
assert [t['valid'] for t in ed['tries']] == [False, True] and '`B.S2` before `B.S1`' in ed['tries'][0]['notes'] and 'A.S' not in ed['tries'][0]['notes'], ed['tries']
assert '`B.S2` before `B.S1`' in seen[2]['text'] and order(ed['edl']) == ['A.S2', 'A.S1', 'B.S1', 'B.S2'], order(ed['edl'])
assert order(lib.read_json(run / 'stage/3-cut.json')['parts']) == ['A.S2', 'A.S1', 'B.S1', 'B.S2']
assert not (run / 'sources/again.json').exists()                          # the replacement stands: the next edit is not held to an old one

# ---- 2. the last editor's cut
es = f.editsafe
was = dict(cut=first['clips'], changed=['A.S2'])
got, notes = es.in_order(was, answers[1]['clips'], ['a note'], last=True)
assert got == answers[1]['clips'] and notes[0] == 'a note' and '`B.S2` before `B.S1`' in notes[1]
assert es.in_order(was, first['clips'], ['a note'], last=False) == (first['clips'], ['a note']) and es.in_order(was, None, 'why', last=False) == (None, 'why')
assert es.in_order(was, [B1, B2], [], last=False) == ([B1, B2], [])       # shots that are left out turn nothing round
print('ok: "%s", then %s' % (ed['tries'][0]['notes'][:40], order(ed['edl'])))
