# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The lead tries a clamp that must change holds. Neither Blender nor a session is needed."""
import json
import math
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import module, root, tree, write, lib, run
from kit import compose_feasible as probe


card = (tree / 'kit/cards/compose.md').read_text().split('## Layout')[1]
clamp, _ = json.JSONDecoder().raw_decode(card[card.index('{"owner": "ARM"'):])
regions = [dict(id='ARM', brief='Make the clamp.'), dict(id='JIG', brief='Make the supports.')]
for off in ({}, dict(layout=[])):
    r, note = deepcopy(regions), {}
    assert probe.check(off, r, note) is None and r == regions and note == {}


def try_layout(item, **kw):
    r, note = deepcopy(regions), {}
    result = probe.check(dict(layout=[item]), r, note, **kw)
    checks = note['layout'][0]['checks'] if note.get('layout') else []
    return result, checks, r


def miss(item, kind, mm):
    result, checks, r = try_layout(item)
    assert result and kind in result and r == regions, (result, checks)
    failures = [q for q in checks if q['short_mm']]
    assert len(failures) == 1 and failures[0]['kind'] == kind and math.isclose(failures[0]['short_mm'], mm), failures


bad, checks, r = try_layout(clamp)
assert bad is None and r == regions and len(checks) == 6, (bad, checks)
for x, mm in ((.6, 100), (.04, 60)):
    miss(dict(clamp, holds=['pin'], parts_m=dict(pin=[x, 0, 0, .01])), 'reach', mm)
miss(dict(clamp, reach=dict(root_m=[0, 0, 0], links_m=[.1]),
          holds=['pin'], parts_m=dict(pin=[.25, 0, 0, .01])), 'reach', 150)
near = deepcopy(clamp)
near['parts_m']['JIG_right'][0] = -.05
miss(near, 'clearance', 10)
blocked = deepcopy(clamp)
blocked['parts_m']['JIG_stop'] = [.02, .275, 0, .03]
miss(blocked, 'path', 25)                       # only in transit, away from the midpoint
touch = deepcopy(clamp)
touch['parts_m']['JIG_stop'][1] = .25
assert try_layout(touch)[0] is None            # equality at 50 mm of centre distance

# A bad declaration cannot be waved through by marking the package.
for change in (dict(kit='../session'), dict(owner='MISSING'), dict(width_m=True), dict(source=' '),
               dict(reach={}), dict(holds=['typo']), dict(parts_m={'JIG_left': [0, 0, 0, float('nan')]})):
    assert 'invalid' in try_layout(dict(clamp, high_risk='acknowledged', **change))[0], change
assert 'invalid' in try_layout(clamp, kit=root / 'another_kit')[0]

# The seated kit uses its own arm solver. A plausible wrist alone cannot reach a distant hold.
arm = dict(clamp, kit='operate', parts_m=dict(pin=[.2, .45, .4, .02]), holds=['pin'],
           reach=dict(side='R', stature_m=1.72, wrists_m=dict(pin=[.2, .35, .4])))
assert 'not offered' in try_layout(arm)[0]
assert try_layout(arm, operator_enabled=True)[0] is None
arm['parts_m']['pin'][1] = 2
assert 'from wrist to pin' in try_layout(arm, operator_enabled=True)[0]
arm['reach']['wrists_m']['pin'][1] = 1.9
assert 'wrist at pin' in try_layout(arm, operator_enabled=True)[0]

out = root / 'lead'
out.mkdir()
(out / 'base.py').write_text('def build_base(): pass\n')
write(out / 'regions.json', regions)
con = dict(shots=[dict(id='S1')], compose=dict(layout=[blocked]))
write(out / 'contracts.json', con)
cli = subprocess.run([sys.executable, tree / 'kit/compose_feasible.py', out / 'contracts.json', out / 'regions.json'],
                     capture_output=True, text=True)
assert cli.returncode == 1 and 'JIG_stop short by 25 mm' in cli.stderr, cli
assert json.loads(cli.stdout)['layout'][0]['checks'] == try_layout(blocked)[1]

# The scheduler itself repeats the check at hand-over. An acknowledged risk goes to the builder
# in the package's brief, even when the advisory plan review and pilots are off.
write(run / 'config.json', dict(compose=True, pilots='off', plan_review='off'))
s = module()
reason = s.hand_over(out, {})
assert reason and 'JIG_stop short by 25 mm' in str(reason), reason
blocked['high_risk'] = 'Try the raised way past the stop.'
write(out / 'contracts.json', con)
note = {}
assert s.hand_over(out, note) is None, note
assert note['layout'][0]['high_risk'] == blocked['high_risk']
handed = lib.read_json(s.HAND / 'contracts.json')
assert handed['compose']['layout'] == [blocked]
arm, jig = lib.read_json(s.HAND / 'regions.json')
brief = s.builder_fill(arm, handed)['BRIEF']
assert arm['high_risk'] and 'JIG_stop short by 25 mm' in brief and blocked['high_risk'] in brief, arm
assert 'high_risk' not in jig and jig['brief'] == regions[1]['brief']
con['compose']['layout'] = [clamp]
write(out / 'contracts.json', con)
assert s.hand_over(out, {}) is None and lib.read_json(s.HAND / 'regions.json')[0]['brief'] == regions[0]['brief']
print('The clamp misses a hold, lacks room or has no free direct path. The seated kit tests both arm and hand reach.')
