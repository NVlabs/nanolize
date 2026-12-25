# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Try the lead's layout before handing it to builders. Also run by the lead with Blender's Python:

    python ~/kit/compose_feasible.py out/contracts.json out/regions.json

Use the declared proxy dimensions only. Neither the lead's code nor an import named by a contract
may run in the scheduler. A kit offers feasible(sites, **reach), yielding the place, the distance
and its lower and upper bounds in metres. The shared clearance tests use the very same sites.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

if __package__:
    from . import closeup, operate
    from .operate.forms import to_segment
else:
    import closeup, operate
    from operate.forms import to_segment


KITS = {'closeup': closeup, 'operate': operate}


def _kit(name, kit, operator_enabled):
    if name not in KITS:
        raise ValueError('unknown layout kit %r' % name)
    if name == 'operate' and not operator_enabled:
        raise ValueError('operate was not offered in this run')
    # A different kit may be mounted for sessions. Never approve a plan against another solver.
    here = Path(__file__).resolve().parent
    if kit and Path(kit).resolve() != here:
        for f in ('compose_feasible.py', name + '/__init__.py', 'operate/body.py', 'operate/forms.py'):
            if (here / f).read_bytes() != (Path(kit) / f).read_bytes():
                raise ValueError('the mounted kit and the scheduler disagree on ' + f)
    return KITS[name]


def _measure(item, kit):
    parts = item['parts_m']
    if not isinstance(parts, dict) or not parts:
        raise ValueError('parts_m needs named balls')
    for name, ball in parts.items():
        if not (isinstance(name, str) and name.strip() and isinstance(ball, list) and len(ball) == 4 and
                all(type(x) in (float, int) and math.isfinite(x) for x in ball) and ball[3] >= 0):
            raise ValueError('parts_m needs [x, y, z, radius] in metres for %r' % name)
    order = item['holds']
    if not (isinstance(order, list) and order and all(k in parts for k in order)):
        raise ValueError('holds must name parts_m in the order of the holds')
    width = item['width_m']
    if not (type(width) in (float, int) and math.isfinite(width) and width > 0):
        raise ValueError('width_m must be the positive width of the moving end')

    checks = []

    def test(kind, where, distance, least, most=None, points=()):
        # Allow for rounding the coordinates and the limit. For example, two positions at 0.30
        # and 0.25 m are 50 mm apart, though their difference falls just short in binary.
        distance, least = float(distance), float(least)
        if most is not None and distance > most:
            bound = float(most)
            miss = distance - bound
        else:
            bound = least
            miss = max(0., least - distance)
        if miss <= math.ulp(bound) + sum(math.ulp(x) for p in points for x in p):
            miss = 0.
        row = dict(kind=kind, where=where, mm=1000 * distance, min_mm=1000 * least, short_mm=1000 * miss)
        if most is not None:
            row['max_mm'] = 1000 * float(most)
        if not all(math.isfinite(v) for k, v in row.items() if k.endswith('mm')):
            raise ValueError('non-finite distance at ' + where)
        checks.append(row)

    sites = {k: parts[k] for k in order}
    reach = getattr(kit, 'layout_reach', None) or kit.feasible      # operate: its `feasible` may be the figure plan's module by now
    for row in reach(sites, **item['reach']):
        test('reach', *row)
    for a, p in sites.items():
        for b, q in parts.items():
            if a != b and (b not in sites or a < b):
                test('clearance', a + ' and ' + b, math.dist(p[:3], q[:3]), math.fsum([p[3], q[3], width]), points=(p, q))

    for a, b in zip(order, order[1:]):
        others = [k for k in parts if k not in (a, b)]
        p, q = np.array(parts[a][:3], dtype=float), np.array(parts[b][:3], dtype=float)
        length = math.dist(p, q)
        if not others or not length:
            continue
        centres = np.array([parts[k][:3] for k in others], dtype=float)
        # A unit segment keeps even tiny movements clear of the helper's zero-length guard.
        d, _ = to_segment((centres - p) / length, np.zeros(3), (q - p) / length)
        for name, gap in zip(others, d * length):
            test('path', '%s to %s past %s' % (a, b, name), gap, width / 2 + parts[name][3], points=(p, q, parts[name]))
    return checks


def check(block, regions, note, operator_enabled=False, kit=None):
    """Return the reason to give the lead another try, or None. Mark acknowledged risks in the
    owner's brief. Malformed data never count as an acknowledged risk."""
    layout = block.get('layout', [])
    if not isinstance(layout, list):
        return 'compose.layout must be a list'
    if not layout:
        return None
    owners = {r['id']: r for r in regions}
    reports = note['layout'] = []
    bad = []
    for i, item in enumerate(layout):
        try:
            owner = item['owner']
            if owner not in owners:
                raise ValueError('unknown package %r' % owner)
            for field in ['source'] + (['high_risk'] if 'high_risk' in item else []):
                if not (isinstance(item[field], str) and item[field].strip()):
                    raise ValueError('give a reason in ' + field)
            provider = _kit(item['kit'], kit, operator_enabled)
            checks = _measure(item, provider)
        except (KeyError, TypeError, ValueError, ArithmeticError, OSError) as e:
            return 'compose.layout[%d] is invalid (%s)' % (i, e)
        reason = item.get('high_risk')
        reports.append(dict(owner=owner, kit=item['kit'], checks=checks, high_risk=reason))
        faults = ['%s %s short by %.6g mm' % (r['kind'], r['where'], r['short_mm']) for r in checks if r['short_mm']]
        if reason:
            r = owners[owner]
            r['high_risk'] = True
            r['brief'] = r.get('brief', '') + '\n\nHIGH RISK layout. ' + ' '.join([reason] + faults)
        elif faults:
            bad.append('%s layout[%d] %s' % (owner, i, ', '.join(faults)))
    if bad:
        return 'Move the parts or give a high_risk reason. ' + ' '.join(bad)


if __name__ == '__main__':
    contract, regions = (json.loads(Path(p).read_text()) for p in sys.argv[1:])
    note = {}
    bad = check(contract['compose'], regions, note, operator_enabled=True)
    print(json.dumps(note, indent=1))
    if bad:
        sys.exit(bad)
