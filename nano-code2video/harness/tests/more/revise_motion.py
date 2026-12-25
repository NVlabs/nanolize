# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A note about movement is judged on movement, and a change between the stills is put before judges: on a CPU with
stand-in sessions (see _revise.py).

A still cannot show a tremble, and the lock's strip of four moments cannot either: judges of those views answer
"tie", and a revision that does exactly what its note asks was thrown away for it. Four runs continue the same
delivered scene of two shots.
  tremble  S1 has a note of the stage `motion` that unlocks the camera, S2 a note for a correction. Every judge of a
           still or a strip answers "tie". For S1 a burst of consecutive frames of both versions is rendered and
           measured (the stand-in revision jumps about a pixel from frame to frame, the delivered version does not),
           and the judges of that view, who answer from the measured numbers in their question, find the movement:
           the revision is kept, and the record says which views were shown, what was measured in both versions and
           which view the votes came from. S2 gets no burst and no motion view, and its ties keep it as delivered.
  none     the same note, and the revision moves no more than the delivered version: the motion judges tie as well,
           and the delivered shot stays. A movement that cannot be seen is still no reason to keep a revision.
  lost     the burst of the revision fails: the vote goes on with the stills alone, the record says that no motion
           view was shown and why, and the ties keep the delivered shot.
  between  a revision whose three stills are the delivered version's own pictures and which differs from it only
           between them: the frame where the two differ most is shown as a fourth still, and the record carries the
           measured difference at every moment."""
import re
import sys
from pathlib import Path

from _revise import tree, root, scene, delivered, continued, tree_print, rj, tasks

base = root('revise_motion')
src = delivered(base)
before = tree_print(src)
NOTE = 'stage: motion\nunlock: camera\n\nThe aircraft is in the air: let the camera tremble slightly, as on a chase plane.\n'
TIES = {'*': ['tie', 'tie']}


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]
    return rj(run / 'stage/5-revise.json'), rj(run / 'revise.json')


def cand(r, name):
    return next(c for c in r['candidates'] if c['name'] == name)


def seats(names, view, letter='a', sid='S1'):
    return [n for n in names if re.fullmatch(r'rj%s_%s_%s_[0-9]' % (letter, sid, view), n)]


# ---------------------------------------------------------------- tremble: the stills tie, the motion view decides
run = base / 'tremble'
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE, S2='The box is too plain.'), votes=TIES, more=dict(by_numbers=True))
st, rec = ended(run, rc, out)
names = tasks(run)
assert {'mv_S1dl', 'mv_S1rva'} <= set(names) and not [n for n in names if n.startswith('mv_S2')], names
assert len(seats(names, 'motion')) == 2 and not seats(names, 'motion', sid='S2') and len(seats(names, '(f[123]|strip)')) == 8, names
r1, r2 = st['revise']['S1'], st['revise']['S2']
a = cand(r1, 'S1rva')
assert r1['state'] == 'revised' and a['result'] == 'kept', (r1['why'], a)
assert a['views'] == ['f1', 'f2', 'f3', 'strip', 'motion'], a['views']
assert a['votes']['asked'] == dict(delivered=0, revision=2, tie=8) and a['votes']['fits'] == dict(delivered=0, revision=0, tie=10), a['votes']
assert a['asked_by_view']['motion'] == dict(delivered=0, revision=2, tie=0) and a['asked_by_view']['strip'] == dict(delivered=0, revision=0, tie=2), a['asked_by_view']
m = a['motion']
assert m['tasks'] == ['mv_S1dl', 'mv_S1rva'] and m['delivered'] == r1['delivered']['motion'], m
seen = 128 / 1000.0                                  # a thousandth of the stand-in frame's width
assert m['revision']['middle']['rms'] > 3 * seen > 3 * m['delivered']['most']['rms'] and m['revision']['middle']['reversals_per_s'] > 12, m
assert m['revision']['shot_frames'] == m['delivered']['shot_frames'] and m['revision']['measured'] >= 8 and m['revision']['seen_px'] == seen, m
assert m['revision']['above_seen'] == m['revision']['measured'] and m['delivered']['above_seen'] == 0, m      # the whole picture jumps, or none of it
assert not any('cannot be judged' in str(x) for x in a['reasons']) and sum('px rms' in str(x) for x in a['reasons']) == 2, a['reasons']
q = (run / 's' / seats(names, 'motion')[0] / 'PROMPT.md').read_text()
assert 'It is a motion view of one version' in q and 'Measured in LEFT: ' in q and 'Measured in RIGHT: ' in q and 'the region in the middle of them' in q, q
assert 'let the camera tremble slightly' in q and 'Both show frame' not in q, q
p = (run / 's/S1rva/PROMPT.md').read_text()
assert 'Movement is measured, and it must be seen' in p and 'kit/burst.py -- S1 128 72' in p and 'other judges see the movement' in p, p[-2500:]
b = cand(r2, 'S2rva')                                # a correction: no burst, the four views, and its ties keep the delivered shot
assert r2['state'] == 'kept as delivered' and b['views'] == ['f1', 'f2', 'f3', 'strip'] and 'motion' not in b and 'motion' not in r2['delivered'], (r2, b)
p2 = (run / 's/S2rva/PROMPT.md').read_text()
assert 'Movement is measured' not in p2 and 'other judges see the movement' not in p2 and 'if that is where the two versions differ most. A change must be seen' in p2, p2[-2500:]
assert set(b['differs']) == {'f1', 'f2', 'f3', 'q5', 'q8'} and all(v > 1 for v in b['differs'].values()), b['differs']
assert rec['revised'] == ['S1'], rec['revised']
print('tremble: the stills tie; a burst of both versions is measured (%.2f px rms against %.2f), the motion judges find it, the revision is kept'
      % (m['revision']['most']['rms'], m['delivered']['most']['rms']), flush=True)

# ---------------------------------------------------------------- none: a revision that moves no more than the delivered version
run = base / 'none'
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE), votes=TIES, more=dict(by_numbers=True, burst={'mv_S1rva': 'steady'}))
st, rec = ended(run, rc, out)
r1 = st['revise']['S1']
a = cand(r1, 'S1rva')
assert r1['state'] == 'kept as delivered' and 'do not find that it does what the note asks' in a['result'] and a['views'][-1] == 'motion', (r1, a)
assert a['votes']['asked'] == dict(delivered=0, revision=0, tie=10) and a['motion']['revision']['most']['rms'] < seen, a
assert rec['revised'] == []
print('none: the revision does not tremble (%.3f px rms): the motion judges tie as well, the delivered shot stays' % a['motion']['revision']['most']['rms'], flush=True)

# ---------------------------------------------------------------- machine: the whole shot says what a burst cannot
run = base / 'machine'
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE), votes=TIES, more=dict(by_numbers=True, whole={'mv_S1rva': 'sine'}))
st, rec = ended(run, rc, out)
r1 = st['revise']['S1']
a = cand(r1, 'S1rva')
w = a['motion']['whole']
assert w['delivered'] == 'not measured over the whole shot' and 'a regular vibration, as a machine makes' in w['revision'], w
assert a['motion']['revision']['whole']['kind'] == 'regular' and 'trace' not in a['motion']['revision']['whole'] and 'whole' not in a['motion']['delivered'], a['motion']
asked = [(run / 's' / n / 'PROMPT.md').read_text() for n in seats(tasks(run), 'motion')]
assert len(asked) == 2 and all('over every frame of the shot' in q and 'not measured over the whole shot' in q and w['revision'] in q for q in asked), asked[0][-1800:]
assert all(('RIGHT, ' + w['revision']) in q or ('LEFT, ' + w['revision']) in q for q in asked)
print('machine: the judges of the motion view read what the movement is over the whole shot, and the record keeps it', flush=True)

# ---------------------------------------------------------------- lost: no burst, the stills alone
run = base / 'lost'
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE), votes=TIES, more=dict(by_numbers=True, burst={'mv_S1rva': 'crash'}))
st, rec = ended(run, rc, out)
r1 = st['revise']['S1']
a = cand(r1, 'S1rva')
assert r1['state'] == 'kept as delivered' and a['views'] == ['f1', 'f2', 'f3', 'strip'] and not seats(tasks(run), 'motion'), (r1, a)
assert a['motion']['shown'] is False and 'mv_S1rva' in a['motion']['why'] and a['votes']['asked'] == dict(delivered=0, revision=0, tie=8), a
print('lost: the burst of the revision left no view: judged on the stills alone, on record, the delivered shot stays', flush=True)

# ---------------------------------------------------------------- between: the versions differ only between the stills
run = base / 'between'
rc, out = scene(run, continued(run, src), notes=dict(S1='The flame should show as the engines pass.'), votes={'*': ['after', 'tie']}, more=dict(between=['lock_S1rva']))
st, rec = ended(run, rc, out)
names, r1 = tasks(run), st['revise']['S1']
a = cand(r1, 'S1rva')
far = [v for v in a['views'] if v.startswith('q')]
assert far == ['q8'] and a['views'] == ['f1', 'f2', 'f3', 'strip', 'q8'], a['views']      # frame 5 is next to the middle frame 6: not a still of its own
d = a['differs']
assert d['f1'] == d['f2'] == d['f3'] == 0 and d[far[0]] == max(d.values()) > 1, d
assert len(seats(names, far[0])) == 2 and not seats(names, 'motion'), names
q = (run / 's' / seats(names, far[0])[0] / 'PROMPT.md').read_text()
assert 'Both show frame %d of the 12 of the shot, rendered at 32 x 18.' % int(far[0][1:]) in q, q
# the three stills are the same pictures (nobody is asked), the strip and the fourth still carry the vote
assert a['votes']['asked'] == dict(delivered=0, revision=4, tie=6) and a['votes']['identical'] == 6 and a['result'] == 'kept', a
assert a['asked_by_view'][far[0]] == dict(delivered=0, revision=2, tie=0) and a['asked_by_view']['f2'] == dict(delivered=0, revision=0, tie=2), a['asked_by_view']
print('between: the stills are the same pictures; frame %s, where the versions differ most, is shown as a fourth still and votes' % far[0][1:], flush=True)

assert tree_print(src) == before, 'the delivered run was changed'
print('revise_motion ok')
