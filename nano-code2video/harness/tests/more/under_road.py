# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What grows beside a road that is a hole in the ground it was given (kit/flora/under.py), on a CPU, no render.

The land of a course comes without its road: under the road the grid of a Ground finds no ground. The road climbs
(8 in 100) across a hillside (5 in 100), and the grid has the cell a kilometre by 60 m takes by itself (0.45 m).

1. Every instance stands on the ground within the stated tolerance, also in the cell beside the road and at both
   ends of the climb, where the ground is metres from its mean height. Beside the road the ground does not look
   like a cliff: its slope is the hillside's, it is no hollow, and no water is expected to stand there. Plants grow
   beside the road at the ends of the climb as thickly as in its middle, and none on the road.
2. One Blender, two scenes: after a factory reset, and after the objects were removed, the same calls build the
   same thing again (what the module remembers of the first scene is gone with it)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

script = str(tree / 'tests' / 'more' / '_under_road_scene.py')
k = kit()


def run(mode, tag):
    out = root / tag
    out.mkdir(exist_ok=True)
    blend(script, k, mode, out)
    return json.loads((out / (mode + '.json')).read_text())


def check(r):
    for f in r['fields']:
        assert f['n'] > 500, f
        assert f['dev'] <= r['tolerance'], (f['layer'], 'stands %.3f m off the ground (beside the road %.3f m)' % (f['dev'], f['dev_beside']))
        assert f['on_road'] == 0, (f['layer'], 'on the road', f['on_road'])
        if f['layer'] == 'grass':
            assert f['middle'] > 50 and f['ends'] >= 0.6 * f['middle'], ('thin beside the road where it climbs', f['ends'], f['middle'])
    for b in r['beside']:
        assert abs(b['height'] - b['true']) <= r['tolerance'], b
        assert b['slope'] < 12.0, ('the ground beside the road is taken for a cliff', b)
        assert abs(b['hollow']) < 0.05 and abs(b['basin']) < 0.15 and b['wetpot'] < 0.3, ('the ground beside the road is taken for a hollow or a hump', b)


# ---------------------------------------------------------------- 1. beside a road that climbs
r = run('road', 'r')
check(r)
print('beside a climbing road: %d instances, worst %.3f m off the ground (tolerance %.2f, cell %.2f m), slope there %.1f deg'
      % (sum(f['n'] for f in r['fields']), max(f['dev'] for f in r['fields']), r['tolerance'], r['cell'], max(b['slope'] for b in r['beside'])))

# ---------------------------------------------------------------- 2. a second scene in the same Blender
a = run('again', 'a')
check(a['second'])
assert a['first']['hash'] == a['second']['hash'] == r['hash'], 'a second scene in the same Blender is not the first one again'
assert a['made_again'] == [3, True, True], a['made_again']
print('a second scene in the same Blender: the same %d instances' % sum(f['n'] for f in a['second']['fields']))
