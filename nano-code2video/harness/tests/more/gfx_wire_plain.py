# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Graphics on the picture, wired into the scene scheduler: whenever a design session fails, leaves nothing usable or
is late, or the print does not pass, the scene goes on with its plain frames and the record says why; a film that
permits graphics and is asked for none gets not one task more. A print that fails is made once more (deliver.py:
the task gfxp_S2r); tests/more/deliver_print.py looks at that second try.

Fake scenes (see _gfx_scene.py). Every scene here must end well.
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


ask = dict(cfg=ON, shots=dict(S2=dict(info=INFO)))      # the director named S2
# the design session leaves no spec or exits with an error; the print does not pass or fails
plain(scene('nospec', dict(ask, play={'gfx_S2': 'empty'})), 'S2', 'left no spec', {'gfx_S2'})
plain(scene('badprint', dict(ask, play={'gfxp_S2': 'bad'})), 'S2', 'were not printed', {'gfx_S2', 'gfxp_S2', 'gfxp_S2r'})
plain(scene('failed', dict(ask, play={'gfx_S2': 'fail'})), 'S2', 'failed or left no spec', {'gfx_S2'})
plain(scene('printfails', dict(ask, play={'gfxp_S2': 'fail'})), 'S2', 'were not printed', {'gfx_S2', 'gfxp_S2', 'gfxp_S2r'})

# the design session never comes back: the scene waits for it no longer than its budget, and goes on
late = scene('late', dict(ask, cfg=dict(ON, gfx_wait_min=0.1), play={'gfx_S2': 'never'}))
plain(late, 'S2', 'not finished in time', {'gfx_S2'})
assert late.secs < base.secs + 120, (late.secs, base.secs)      # the session's own clock would be 20 minutes
print('plain in five ways; a session that never ends cost %.0f s more than the plain scene' % (late.secs - base.secs), flush=True)

# the film permits graphics and nobody asks: not one task more, nothing decided, nothing written
p = scene('permitted', dict(cfg=ON))
assert p.names() == T0 and p.seq() == farm_of(p) and not p.book(), sorted(p.names() ^ T0)
assert not (p.run / 'lanes').exists(), sorted(x.name for x in (p.run / 'lanes').iterdir())
assert all('nothing was named for this scene' in p.prompt(n) for n in p.by_role('lead'))
# ... and a film that does not permit them ignores what a contract asks
off = scene('refused', dict(cfg=WHOLE, shots=dict(S2=dict(info=INFO))))
assert off.names() == T0 and not (off.run / 'lanes').exists() and all('info' not in s for s in off.contract()['shots'])

shutil.rmtree(base.run.parent, ignore_errors=True)
print('gfx_wire_plain ok: plain after five kinds of failure, nothing for a film that asks nothing or permits nothing')
