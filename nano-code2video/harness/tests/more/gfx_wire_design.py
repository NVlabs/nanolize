# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Graphics on the picture, wired into the scene scheduler: the director's trigger in a shot's row, the design
session beside the farm, the print task, the blind keep vote, the printed frames in the clip.

Fake scenes (see _gfx_scene.py): the scheduler of the tree runs for real, the lanes' tasks have stand-ins that leave
files in the form of the real tools. What happens when something is missing, late or fails is in gfx_wire_plain.py.
"""
import os
import shutil
from pathlib import Path

from _gfx_runs import INFO, SAYS, STANDIN_SAYS, WHOLE, rd, scene, sha, twins

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lanerun

ON = dict(WHOLE, design='onpicture')
VOTES = {'gk_S2_%d_%d' % (v, j) for v in (0, 1) for j in (0, 1)}
LANE = ('gfx_', 'gfxp_', 'gk_', 'need_', 'ppl_', 'arc_', 'design')

# the scene without the lanes, every frame rendered: the task list every other scene here is compared with
base = scene('base', dict(cfg=WHOLE))
T0 = base.names()
assert len(T0) > 60 and not [t for t in T0 if t.startswith(LANE)] and not (base.run / 'lanes').exists() and not base.book()
farm0 = [os.path.realpath(base.run / 'farm/out' / ('%04d.png' % (1000 * g + f))) for g in (1, 2) for f in range(1, 13)]
assert base.seq() == farm0, 'the clip of the plain scene is not cut from the farm\'s frames'
assert all('info' not in s for s in base.contract()['shots'])


def farm_of(s):
    return [os.path.realpath(s.run / 'farm/out' / Path(x).name) for x in farm0]


def plain(s, sid, why, extra):
    """The scene went on with its plain frames, and the record says why."""
    e = s.rec()['design']['shots'][sid]
    assert e['state'] == 'plain' and why in e['why'], e
    got = s.names() - T0
    assert got - twins(got) == extra and T0 <= s.names(), (sorted(got), sorted(T0 - s.names()))
    assert s.seq() == farm_of(s) and rd(s.run / 'lanes/kept.json') == {} and lanerun.clip(s.run, sid, 2000, 12) == {}
    lic = rd(s.run / 'lanes/LICENCES.json')
    assert lic['graphics'] == {} and lic['release_ok'], lic
    return e


# 1. the director named S2: one design session, one print task, four judges; the graphics win and go into the clip
ask = dict(cfg=ON, shots=dict(S2=dict(info=INFO)))
k = scene('kept', ask, kill='before_7-film')         # ... and the scheduler dies just before it writes down the clip
assert 'KILL before 7-film.json' in k.out
k = scene('kept', ask)                               # started again: nobody is asked twice, the decision stands
got = k.names() - T0
assert got - twins(got) == {'gfx_S2', 'gfxp_S2'} | VOTES and T0 <= k.names(), sorted(got)
rows = {s['id']: s for s in k.contract()['shots']}
assert rows['S2']['info'] == dict(form='onpicture', says=SAYS, source='director') and 'info' not in rows['S1'], rows
e = k.rec()['design']['shots']['S2']
assert e['state'] == 'kept' and e['votes']['understands'] == dict(plain=0, graphics=4, tie=0) and e['votes']['fits'] == dict(plain=0, graphics=0, tie=4), e
kept = rd(k.run / 'lanes/kept.json')
assert list(kept) == ['S2'] and kept['S2']['says'] == SAYS and kept['S2']['source'] == 'director'
frames = k.run / 's/gfxp_S2/work/out/frames'
want = farm_of(k)[:12] + [str((frames / ('%04d.png' % (2000 + f))).resolve()) for f in range(1, 13)]
assert k.seq() == want, 'the clip does not take the printed frames of S2 and the plain frames of S1'
for p in sorted((k.run / 'farm/out').glob('*.png')):                  # the farm's frames are as the farm left them
    assert sha(p) == rd(p.with_suffix('.json'))['sha256'] == sha(base.run / 'farm/out' / p.name), p
assert sha(frames / '2005.png') != sha(k.run / 'farm/out/2005.png') and sha(frames / '2001.png') == sha(k.run / 'farm/out/2001.png')
lic = rd(k.run / 'lanes/LICENCES.json')
assert lic['release_ok'] and lic['graphics']['S2']['says'] == SAYS and lic['graphics']['S2']['asked_by'] == 'director', lic
b = k.book()
assert b['gfx_S2']['kind'] == 'codex' and b['gfx_S2']['ngpu'] == 0 and [x.split(':')[-1] for x in b['gfx_S2']['ro']] == ['src'], b['gfx_S2']
assert b['gfxp_S2']['kind'] == 'cmd' and b['gfxp_S2']['ngpu'] == 0 and [x.split(':')[-1] for x in b['gfxp_S2']['ro']] == ['src', 'plates'], b['gfxp_S2']
assert all(k.task(n)['ngpu'] == 0 for n in got), 'a task of the lane asked for a GPU'
text = k.prompt('gfx_S2')
assert SAYS in text and 'The director asked that it carry' in text and 'onpic.py' in text and 'S2.json' in text
lead = k.by_role('lead')
assert lead and all('## Design lane and people' in k.prompt(n) and 'onpic.py' in k.prompt(n) and 'seq.py' not in k.prompt(n) for n in lead)
judge = k.prompt('gk_S2_0_0')
assert 'Design lane' not in judge and 'understands' in judge and 'LEFT' in judge, judge[-600:]
assert 'Design lane' not in ''.join(base.prompt(n) for n in base.by_role('lead'))
# the film driver takes the printed frames of that shot, and only while they are what the vote saw
c = lanerun.clip(k.run, 'S2', 2000, 12)
assert c == dict(dir=kept['S2']['dir'], graphics=dict(says=SAYS, asked_by='director')) and Path(c['dir']).resolve() == frames.resolve(), c
assert lanerun.clip(k.run, 'S1', 1000, 12) == {} and lanerun.clip(base.run, 'S2', 2000, 12) == {}
spoiled = frames / '2006.png'
keep = spoiled.read_bytes()
spoiled.write_bytes(keep + b'x')
assert lanerun.clip(k.run, 'S2', 2000, 12) == {}, 'a printed frame that changed after the vote went into the film'
spoiled.write_bytes(keep)
assert lanerun.clip(k.run, 'S2', 2000, 12) == c
print('kept: +%d tasks, votes %s' % (len(got), e['votes']['understands']), flush=True)

# 2. the graphics explain more and fit the film less: the keep rule leaves the plain frames
u = scene('ugly', dict(ask, play={'gk_': 'ugly'}))
e = plain(u, 'S2', 'keep rule', {'gfx_S2', 'gfxp_S2'} | VOTES)
assert e['votes']['understands']['graphics'] == 4 and e['votes']['fits']['plain'] == 4, e['votes']
# ... and so do graphics that do not make the viewer understand more
u = scene('unclear', dict(ask, play={'gk_': 'unclear'}))
e = plain(u, 'S2', 'keep rule', {'gfx_S2', 'gfxp_S2'} | VOTES)
assert e['votes']['understands'] == dict(plain=0, graphics=0, tie=4), e['votes']

shutil.rmtree(base.run.parent, ignore_errors=True)
print('gfx_wire_design ok: kept (through a kill and a restart), not kept by the keep rule in two ways')
