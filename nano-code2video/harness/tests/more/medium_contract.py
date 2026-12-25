# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Read the example as the scheduler does. Keep solver work apart from the look and check the units."""
import json
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
from kit import medium

card = (tree / 'kit/cards/medium.md').read_text()
x, = json.loads(card.split('```json')[1].split('```')[0])['medium']
shot = dict(id='S1', frames=26)


def item(**changes):
    return medium.entry(dict(x, **changes), shot, 2, ['POT'])


e = item()
s = e['spec']
assert (s['fps'], s['first'], s['last']) == (24, -1, 28)
assert item(what='Another angle', density=2, color=[.3, .4, .8])['spec'] == s
assert item(velocity=[1, 0, 1])['spec'] != s
assert medium.coarse(s)['resolution'] * 2 == s['resolution']
assert medium.files(s)[-1] == 'f0030.vdb'
assert item(emit=[-5, 8])['spec']['first'] == -1

bad = [dict(radius=0), dict(radius=.0001), dict(emit=[20, 30]), dict(window=[7, 7]), dict(vorticity=-1),
       dict(velocity=[0, float('nan'), 0]), dict(temperature=11), dict(fuel=1), dict(heat=5),
       dict(source=[0, 0, .36]), dict(part='POT/steam'), dict(lifetime_s=-1), dict(shot='S2'),
       dict(expect=dict(x['expect'], loss=[.5, 1.1]))]
for change in bad:
    try:
        item(**change)
        raise AssertionError(change)
    except ValueError:
        pass

rows = [dict(frame=i, peak_m_s=1 if i != -1 else 3, amount=2 if i != 28 else .5,
             reach_m=.6 if i == 18 else .2) for i in range(-1, 29)]
got = medium.measure(s, rows)
assert got == dict(reach_m=.6, peak_m_s=3, loss=.75)
assert medium.mismatch(got, dict(reach_m=[.6, .6], peak_m_s=[1, 3], loss=[.75, 1])) == []
for wrong in [rows[:-1], rows[::-1], [dict(r, amount=0) for r in rows]]:
    try:
        medium.measure(s, wrong)
        raise AssertionError('accepted missing or empty data')
    except ValueError:
        pass
print('medium card, preflight, units and ranges passed')
