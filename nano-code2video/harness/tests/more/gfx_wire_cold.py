# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Graphics on the picture, wired into the scene scheduler: the cold read of the plan as the occasion for the
director's question (judge/INFONEED.md), asked once for each shot the reader could not follow and the director did
not name; default answer no.

Fake scenes (see _gfx_scene.py). The list of what the reader could not tell is written by the test where the
scheduler reads it (RUN/plan/untold.json), in the form the plan's cold read writes it (animatic.decide) and at the
time that list is there: when the stage of the shots ends.
"""
import os
import shutil
from pathlib import Path

from _gfx_runs import INFO, STANDIN_SAYS, WHOLE, rd, scene, twins

ON = dict(WHOLE, design='onpicture')
VOTES = {'gk_S2_%d_%d' % (v, j) for v in (0, 1) for j in (0, 1)}
base = scene('base', dict(cfg=WHOLE))
T0 = base.names()


def farm_of(s):
    return [os.path.realpath(s.run / 'farm/out' / ('%04d.png' % (1000 * g + f))) for g in (1, 2) for f in range(1, 13)]


# the cold read could not tell something in S1 and in S2, and the director named neither: the question is asked
# for both; the answer is yes for S1 and no for S2
cold = dict(cfg=ON, untold=[dict(shot='S1 the wide', kind='place', what='where the relay stands', reader='r1'),
                            dict(shot='S2', kind='thing', what='which lamp is meant', reader='r2'),
                            dict(shot='S7', kind='thing', what='a shot that does not exist', reader='r2')],
            play={'need_S1': 'label', 'need_S2': 'no'})
c = scene('coldread', cold)
got = c.names() - T0
want = {'need_S1', 'need_S2', 'gfx_S1', 'gfxp_S1'} | {v.replace('S2', 'S1') for v in VOTES}
assert got - twins(got) == want and T0 <= c.names(), sorted(got)
r = c.rec()['design']
assert r['asked']['S1']['answer']['need'] == 'label' and r['asked']['S2']['answer']['need'] == 'no' and sorted(r['asked']) == ['S1', 'S2'], r['asked']
assert r['shots']['S1']['trigger'] == dict(form='onpicture', says=STANDIN_SAYS, source='coldread') and r['shots']['S1']['state'] == 'kept' and 'S2' not in r['shots']
need = c.prompt('need_S1')
assert 'place: where the relay stands' in need and 'which lamp is meant' not in need and 'shot S1' in need, need[:600]
assert 'could not tell' in c.prompt('gfx_S1') and STANDIN_SAYS in c.prompt('gfx_S1')
first_finish = min(c.task(t)['born'] for t in c.names() if t.startswith('lk_'))
assert c.task('need_S1')['born'] < first_finish, 'the question was not asked when the shots were chosen'
assert c.seq()[:12] == [str((c.run / 's/gfxp_S1/work/out/frames' / ('%04d.png' % (1000 + f))).resolve()) for f in range(1, 13)] and c.seq()[12:] == farm_of(c)[12:]
lic = rd(c.run / 'lanes/LICENCES.json')
assert lic['graphics']['S1']['asked_by'] == 'coldread', lic
# a shot the director has already answered for is not asked about again
both = scene('coldnamed', dict(cold, shots=dict(S1=dict(info=INFO))))
got = both.names() - T0
assert 'need_S1' not in got and 'need_S2' in got and both.rec()['design']['shots']['S1']['trigger']['source'] == 'director', sorted(got)
# a film that permits graphics, a cold read that found nothing: nobody is asked
quiet = scene('quiet', dict(cfg=ON, untold=[]))
assert quiet.names() == T0 and not (quiet.run / 'lanes').exists(), quiet.rec()
shutil.rmtree(base.run.parent, ignore_errors=True)
print('gfx_wire_cold ok: the question for two shots (yes for one, no for the other), not for a shot the director named, not without a finding')
