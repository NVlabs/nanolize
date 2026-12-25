# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Both packages in one process: compose (review/F) and figure_kit (review/G) each brought a reach check of the operate kit.

The layout probe of compose asks the kit for `feasible(sites, **reach)`, a function of ~/kit/operate/__init__.py. The figure
plan loads ~/kit/operate/feasible.py, and Python then gives the name `operate.feasible` to that module. A hand-over that is
tried again after its figure plan was read (the lead's second try, in the same scheduler) asked the module for the reach
and was refused as "invalid ('module' object is not callable)". The probe gives the same rows before and after the figure
plan was loaded, and the figure plan's own check still answers. Neither Blender nor a session is needed."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import tree
from kit import compose_feasible as probe

card = (tree / 'kit/cards/compose.md').read_text().split('## Layout')[1]
clamp, _ = json.JSONDecoder().raw_decode(card[card.index('{"owner": "ARM"'):])
arm = dict(clamp, kit='operate', parts_m=dict(pin=[.2, .45, .4, .02]), holds=['pin'],
           reach=dict(side='R', stature_m=1.72, wrists_m=dict(pin=[.2, .35, .4])))


def rows():
    regions, note = [dict(id='ARM', brief='Make the clamp.'), dict(id='JIG', brief='Make the supports.')], {}
    bad = probe.check(dict(layout=[arm]), regions, note, operator_enabled=True)
    assert bad is None, bad
    return note['layout'][0]['checks']


before = rows()
assert [r['kind'] for r in before].count('reach') == 2, before
from kit.operate.feasible import feasible           # what the figure plan of a hand-over loads (kit/people/routing.py)
assert rows() == before
fit = feasible(dict(side='R', statures=[1.6, 1.8],
                    holds=[dict(name='a', center=[.08, .41, .38], radius=.03), dict(name='b', center=[.38, .41, .38], radius=.03)]))
assert set(fit) >= {'ok', 'why', 'samples'}, fit
print('seam_reach: the layout probe of compose gives the same %d rows before and after the figure plan was loaded; '
      'the figure plan answers ok=%s' % (len(before), fit['ok']))
