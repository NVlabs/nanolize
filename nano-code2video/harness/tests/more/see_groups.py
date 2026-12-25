# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A part does not explain the whole (qcsort.py): the quality check gathers the flashes of one place into one finding,
and a planned moment explains the flashes it covers and no other. A ferry at night: a signal lamp blinks at a planned
moment, and the same corner of the picture flashes three more times later in the shot. The gathered finding is made by
the kit's own test from small pictures; the rest is plain records. No Blender."""
import copy
import sys
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(tree), str(tree / 'kit' / 'qc')]
import qc  # noqa: E402
import qc_picture as pic  # noqa: E402
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import qcsort  # noqa: E402

EXP, NOT = 'explained', 'unexplained'
BLINK, LATER = [60, 66, 72], [120, 170, 215]                      # where each flash begins; the one at 170 lasts two frames


def pictures(flashes, n=240):
    """A still picture with a little noise; a block in one corner is brighter at the frames named (from 1)."""
    rng = np.random.default_rng(3)
    base = np.repeat((90 + 40 * np.sin(np.arange(192) / 7.0)[None, :] + 25 * np.cos(np.arange(108) / 5.0)[:, None])[:, :, None], 3, 2)
    feats, prev = [], None
    for f in range(1, n + 1):
        a = base + rng.normal(0, .6, base.shape)
        if f in flashes:
            a[12:60, 20:90] += 45
        a = np.clip(a, 0, 255).astype(np.uint8)
        got = pic.features(a, prev)
        feat, prev = got if isinstance(got, tuple) else (got, a)
        feats.append(feat)
    return feats


T = dict(getattr(qc, 'T', None) or getattr(qc, 'DEFAULTS', None) or qc.THRESHOLDS)
film = pictures([], 24) + pictures(BLINK + LATER + [171])                # the shot is the second of its film
found, _ = qc.picture_pass(film, [dict(id='S1', first=0, frames=24), dict(id='S2', first=24, frames=240)], T, None)
groups = [f for f in found if f['kind'] == 'flicker' and f['shot'] == 'S2']
assert len(groups) == 1 and groups[0]['shot_frames'] == [60, 215] and groups[0]['frames'] == [84, 239], [(f['kind'], f.get('shot_frames')) for f in found]
lamp = dict(frame=60, what='the signal lamp is blinking', span=[60, 72])


def sort(f, events, margin=2):
    return qcsort.sort([copy.deepcopy(f)], qcsort.planned(dict(fps=24, shots=[dict(id='S1', frames=24), dict(id='S2', frames=240, events=events)])), margin)[0]


f = sort(groups[0], [lamp])
assert f['verdict'] == NOT, 'one planned blinking cleared the three flashes after it'
assert qcsort.places(groups[0], (60, 215)) == [float(t) for t in BLINK + LATER], groups[0]
assert f['shot_frames'] == [120, 215] and f['frames'] == [144, 239] and [p['at'] for p in f['planned']] == BLINK, f
assert '3 of these 6 places are not planned (frames 120, 170, 215)' in qcsort.sentence(f), qcsort.sentence(f)
print('six flashes in one finding, three of them planned: the finding keeps the other three, under their own frames')
assert sort(groups[0], [dict(lamp, span=[58, 216])])['verdict'] == EXP, 'a blinking that lasts explains all it covers'
f = sort(groups[0], [dict(frame=66, what='the signal lamp is blinking')])
assert f['verdict'] == NOT and [p['at'] for p in f['planned']] == BLINK and f['shot_frames'] == [120, 215], ('a blinking planned at one frame explains its own passage', f)
for events in ([dict(frame=60, what='the strobe starts')], [dict(frame=63, what='the signal lamp is blinking')], [dict(frame=60, what='the signal lamp is blinking'), dict(frame=66, what='a flash of the lamp')]):
    f = sort(groups[0], events)
    assert f['verdict'] == NOT and [p['at'] for p in f['planned']] == BLINK, ('a flicker whose words say flash too, or with a flash in it, explains its whole passage', f)
f = sort(groups[0], [dict(frame=t, what='a flash of the lamp') for t in BLINK + LATER])
assert f['verdict'] == EXP and f['rule'] == 'flash', f
f = sort(groups[0], [dict(frame=66, what='a flash of the lamp')])
assert f['verdict'] == NOT and [p['at'] for p in f['planned']] == [66] and f['shot_frames'] == [60, 215], 'one flash is one flash'
assert sort(groups[0], [dict(frame=66, what='the gangway is lowered')])['verdict'] == NOT
print('each place by a moment of its own, or all by one that lasts')

# what does not say where its members are, or only lists some, needs a plan for all of its frames
loose = dict(kind='flicker', severity='review', shot='S2', shot_frames=[60, 215], frames=[84, 239], why='x')
some = dict(loose, at=[84 + k for k in range(16)], measure=dict(flashes=40))
steps = dict(loose, kind='periodic_step')
assert sort(dict(loose, shot_frames=[60, 72], frames=[84, 96]), [dict(frame=66, what='the signal lamp is blinking')])['verdict'] == EXP, 'one short passage'
for g in (loose, some, steps):
    assert sort(g, [lamp])['verdict'] == NOT and sort(g, [dict(lamp, span=[58, 214])])['verdict'] == EXP, g
beat = dict(steps, shot_frames=[59, 180], frames=[83, 204], at=[84, 124, 164, 204], measure=dict(events=4))
f = sort(beat, [dict(frame=60, what='the door opens'), dict(frame=100, what='the door shuts')])
assert f['verdict'] == NOT and f['shot_frames'] == [140, 180] and len(f['planned']) == 2, f
f = sort(beat, [dict(frame=59, what='the boat drifts past the pier', span=[59, 180])])
assert f['verdict'] == NOT and len(f['planned']) == 1 and f['shot_frames'] == [100, 180], ('one event, however long, is one step', f)
two = [dict(kind='flicker', severity='review', shot='S2', shot_frames=[48, 150], frames=[72, 174], at=[72, 120, 174], why='x', measure=dict(events=3)),
       dict(kind='flash', severity='review', shot='S2', shot_frames=[50, 50], frames=[74, 74], why='x')]
qcsort.sort(two, qcsort.planned(dict(fps=24, shots=[dict(id='S1', frames=24), dict(id='S2', frames=240, events=[dict(frame=50, what='a flash of the lamp')])])), 2)
assert two[1]['verdict'] == EXP and two[0]['verdict'] == NOT, 'a gathered finding does not take the plan from the flash that was planned'
# one lamp that blinks is no reason for a second one that flickers beside it at other frames
left = dict(kind='flicker', severity='review', shot='S2', shot_frames=[60, 72], frames=[84, 96], at=[84, 90, 96], why='x', measure=dict(flashes=3))
right, blink = dict(left, shot_frames=[61, 73], frames=[85, 97], at=[85, 91, 97]), dict(frame=60, what='the signal lamp is blinking')
for events, want in (([blink], [EXP, NOT]), ([blink, dict(blink, frame=61)], [EXP, EXP]), ([dict(blink, span=[58, 80])], [EXP, EXP])):
    got = qcsort.sort([dict(left), dict(right)], qcsort.planned(dict(fps=24, shots=[dict(id='S1', frames=24), dict(id='S2', frames=240, events=events)])), 2)
    assert [f['verdict'] for f in got] == want, (events, [f['verdict'] for f in got])
# a preview of every fourth frame: its pictures are four frames apart (and qcact.py allows three frames more)
reel = dict(loose, shot_frames=[57, 213], frames=[15, 54], at=[15, 16, 30, 54], every=4, files=['f0057.jpg', 'f0213.jpg'], measure=dict(events=4))
f = sort(reel, [lamp], 5)
assert f['shot_frames'] == [117, 213] and f['frames'] == [30, 54] and f['files'] == ['f0117.jpg', 'f0213.jpg'], f
farm = dict(groups[0], film_frames=[560, 715], farm=[2060, 2215], pics=dict(dir='x', fmt='%04d.png', a=2060, b=2215, lo=2001, hi=2240), files=['2060.png', '2215.png'])
f = sort(farm, [lamp])
assert f['film_frames'] == [620, 715] and f['farm'] == [2120, 2215] and (f['pics']['a'], f['pics']['b'], f['pics']['lo']) == (2120, 2215, 2001) and f['files'] == ['2120.png', '2215.png'], f
print('without its members a plan has to cover the finding; the pictures of what is left are the ones a seat is shown')

# a cut explains that the sound changes, not that it is gone
jump = lambda db, after: dict(kind='sound_jump', severity='review', shot='S2', shot_frames=[1.0, 1.0], at_cut=True, why='x', measure=dict(db=db, after_dbfs=after))      # noqa: E731
assert sort(jump(-18, -40), [])['verdict'] == EXP and sort(jump(30, -20), [])['verdict'] == EXP
assert sort(jump(-60, -96), [])['verdict'] == NOT and sort(jump(-60, -96), [dict(frame=1, what='the engine is heard no more', sound=True)])['verdict'] == NOT
assert sort(jump(-60, -96), [dict(frame=1, what='it all falls silent')])['rule'] == 'silence'
print('see_groups: ok')
