# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Warnings from a small assembly. Run its build unchanged with and without the contract field.
The cable goes through the box, the planner cannot reach a wheel and the latch module raises.
Even the planner that was never baked and the scatter report with its log off must say what went wrong.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import blend, module, scene, write  # noqa: E402

s = module()
shots = scene(s, two=True)
d = s.SET
write(d / 'regions.json', [dict(id='BOX'), dict(id='LATCH')])
with (d / 'region_box.py').open('a') as f:
    f.write("""
    from compose_warn import warn
    warn('short', 'The lid has too little play.', where='BOX_test', frames=[3, 4], amount=1.25, unit='mm')
    from fitout import parts
    bpy.context.view_layer.update()
    parts.cable([(0, 0, 0), (.2, 0, 0)], .006, avoid=[bpy.data.objects['BOX_test']], name='BOX_line')
    from flora import scatter
    assert scatter.report([], gpu_gb=0, say=False)['warnings']
    import operate
    wheel = operate.rim('wheel', (0, 2, .42), (0, -1, .35), .175, .016)
    plan = operate.Plan(operate.Body(), 24, steps=8)
    plan.hold('R', wheel, clock=3)
    plan.hold('L', wheel, clock=9)
    assert plan.solve(strict=False).beyond
""")
(d / 'region_latch.py').write_text("""
from compose_warn import warn
warn('layout', 'The latch is under the lid.')
def build():
    raise ValueError('no room for the latch')
""")
for name in ('finish', 'motion', 'shot_s1'):
    (d / (name + '.py')).write_text("""
from compose_warn import warn
def %s():
    warn('part', 'A piece was left out of %s.')
""" % ('finish' if name == 'finish' else 'apply', name))


def build(*args):
    log = blend(d / 'build.py', *args)
    report = json.loads((d / 'preview/build_report.json').read_text())
    assert report['packages'][0]['status'] == 'loaded', (log[-2400:], report)
    assert report['packages'][1]['status'].startswith('error,'), report
    if '--preview' not in args:
        assert 'FITOUT WARNING' in log and 'SCATTER warning' not in log, log[-1200:]
    return report


off = build('--shot', 'S1')
assert 'warnings' not in off and 'warning_count' not in off
contract = json.loads((d / 'contracts.json').read_text())
write(d / 'contracts.json', dict(contract, compose={}))
one = build('--shot', 'S1')
w = one['warnings']
assert one['warning_count'] == sum(map(len, w.values()))
assert set(w) == {'BOX', 'LATCH', 'finish', 'motion', 'shot_s1'}, w
assert w['BOX'][0] == dict(package='BOX', shot='S1', kind='short', where='BOX_test', frames=[3, 4],
                            amount=1.25, unit='mm', text='The lid has too little play.'), w
assert {'operate_beyond', 'fitout', 'scatter'} <= {r['kind'] for r in w['BOX']}, w
assert [r['kind'] for r in w['LATCH']] == ['layout', 'dropped'] and 'no room for the latch' in w['LATCH'][1]['text'], w
assert all(r['shot'] == 'S1' and r['package'] == k for k, rows in w.items() for r in rows)
print('one shot, %d warnings kept with their packages, none off' % one['warning_count'])

both = build('--preview', '--views', '--children', 1, '--width', 96, '--samples', 1, '--seconds', 1)
assert both['per_shot']
assert both['warning_count'] == 2 * (one['warning_count'] - 1)
for sid in ('S1', 'S2'):
    assert (d / ('scene_%s.blend' % sid.lower())).is_file()
    rows = {k: [row['kind'] for row in rr if row['shot'] == sid] for k, rr in both['warnings'].items()}
    assert rows == {k: [row['kind'] for row in rr] for k, rr in w.items() if k != 'shot_s1'}, rows
print('both isolated builds and their warnings kept, no shot module in a set preview')

# A missing module is different from asking for a partial build.
write(d / 'regions.json', [dict(id='BOX'), dict(id='LATCH'), dict(id='PIN')])
missing = build('--shot', 'S1')['warnings']['PIN']
assert len(missing) == 1 and missing[0]['kind'] == 'dropped' and 'stand-ins' in missing[0]['text']
assert 'PIN' not in build('--shot', 'S1', '--only', 'BOX,LATCH')['warnings']
