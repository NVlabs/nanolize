# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The contract and receipts of a simulated medium. Plain Python in both the scheduler and Blender.

A cache entry is named by the digest of its manifest. That binds the solver request, every frame of
measurements and every file the shot will use. File names come from the clock, never from a task's output.
"""
import json
import math
import re
from pathlib import Path

if __package__ == 'medium':
    import reel
else:
    from .. import reel


def require(ok, why):
    if not ok:
        raise ValueError(why)


def numbers(a, n):
    return isinstance(a, list) and len(a) == n and all(type(x) in (float, int) and math.isfinite(x) for x in a)


def box(b):
    require(isinstance(b, list) and len(b) == 2 and all(numbers(p, 3) for p in b)
            and all(l < h for l, h in zip(*b)), 'expected a box [[xmin,ymin,zmin],[xmax,ymax,zmax]] in metres')
    sides = [h - l for l, h in zip(*b)]
    require(numbers(sides, 3), 'non-finite box extent')
    return sides


def coarse(spec):
    # Half the linear sampling (one eighth the cells). For a spray of grains, thin the sample instead.
    if spec['regime'] == 'grains':
        return dict(spec, count=max(1, spec['count'] // 2))
    return dict(spec, resolution=spec['resolution'] // 2)


def entry(raw, shot, handle, regions):
    """Check before committing any machine work. Only solver inputs go into spec."""
    require(isinstance(raw, dict), 'each medium must be an object')
    x = raw.copy()
    kind = x.get('regime')
    require(kind in ('gas', 'liquid', 'grains'), 'regime must be gas, liquid or grains')
    part = x.get('part')
    # Leave room in a Blender name for the frame number of a liquid mesh.
    require(isinstance(part, str) and re.fullmatch('[A-Z0-9]+_[A-Za-z0-9_]+', part) and len(part) <= 48 and
            part.split('_')[0] in regions, 'part must be a package ID and a unique suffix, e.g. POT_mist (48 characters max)')
    require(isinstance(x.get('what'), str) and x['what'].strip(), 'say what drives the medium and how it should read in what')
    require(shot is not None and x.get('shot') == shot['id'], 'shot must name the matching shot')
    require(part.split('_')[0] != shot['id'], 'the package prefix cannot also be the shot ID')
    n = shot['frames']
    for key in ('emit', 'window'):
        interval = x.get(key)
        require(numbers(interval, 2) and all(type(f) is int for f in interval) and interval[0] <= interval[1],
                key + ' must be [first frame, last frame]')
    require(1 <= x['window'][0] < x['window'][1] <= n, 'window must cover at least two frames inside the shot')
    require(1 - reel.LIMIT <= x['emit'][0] <= n and x['emit'][1] <= n + handle,
            'emit must begin by the shot end, with at most one maximum shot of warm-up, and end by the last handle')
    for key in ('source', 'velocity', 'color'):
        require(numbers(x.get(key), 3), key + ' needs three finite numbers')
    require(all(0 <= v <= 1 for v in x['color']), 'color must be linear RGB from 0 to 1')
    sides = box(x.get('box'))
    require(isinstance(x.get('strikes'), list), 'strikes must list the obstacles, [] for open space')
    for wall in x['strikes']:
        require(isinstance(wall, dict) and set(wall) == {'name', 'box'} and isinstance(wall['name'], str)
                and wall['name'].strip(), 'give each obstacle a name and box')
        box(wall['box'])
    tests = x.get('expect')
    require(isinstance(tests, dict) and set(tests) == {'reach_m', 'peak_m_s', 'loss'},
            'expect needs reach_m, peak_m_s and loss ranges')
    for k, pair in tests.items():
        require(numbers(pair, 2) and 0 <= pair[0] <= pair[1] and (k != 'loss' or pair[1] <= 1),
                'expect.' + k + ' must be [min, max] (loss is a fraction)')

    def number(k, lo=0, hi=math.inf, integer=False, positive=False):
        value = x.get(k)
        require(numbers([value], 1) and (not integer or type(value) is int) and lo <= value <= hi
                and (not positive or value > 0), '%s must be %s in %s%s, %s]' % (
                    k, 'an integer' if integer else 'a number', '(' if positive else '[', lo, hi))

    number('radius', positive=True)
    if kind != 'liquid':
        number('lifetime_s', positive=True)
    if kind == 'grains':
        number('count', 2, integer=True)
        number('seed', integer=True)
        number('spread_m_s')
        number('grain_m', positive=True)
        number('gravity', positive=True)
        margin = x['grain_m']
        # float32 triples in the cache and a shape per frame in the saved file.
        require(12 * x['count'] * (n + 2 * handle) <= 512e6, 'grain positions alone exceed the 512 MB data allowance')
    else:
        # Blender 4.5 fluid RNA minima, also on the half resolution grid. The allowance for the largest
        # grid is 512 MB for a float32 velocity field, its centred copy and density (28 bytes per cell).
        number('resolution', 12, 10000, integer=True)
        require(x['resolution']**3 * 28 <= 512e6, 'the longest side exceeds the 512 MB cubic field allowance')
        require(all(abs(v) <= 1000 for v in x['velocity']), 'velocity exceeds the Blender flow limits')
        margin = max(sides) / coarse(x)['resolution']
        require(min(sides) >= 6 * margin, 'the preview needs six cells on the shortest side')
        require(2 * x['radius'] >= 3 * margin, 'the preview needs at least three cells across the source')
        if kind == 'gas':
            number('density', positive=True)
            number('temperature', -10, 10)
            number('fuel', 0, 10)
            x.setdefault('vorticity', 0)
            number('vorticity', 0, 4)
            require(1 <= round(x['lifetime_s'] * 24) <= 10000, 'gas lifetime must give 1 to 10000 dissolve frames')
            if x['fuel']:
                require(numbers(x.get('emission'), 3) and min(x['emission']) >= 0 and max(x['emission']) > 0,
                        'a burning gas needs emission RGB per unit flame')
    r = x['radius'] + margin
    require(all(l + r <= p <= h - r for p, l, h in zip(x['source'], *x['box'])),
            'leave one preview cell or grain radius around the source inside the box')
    for wall in x['strikes']:
        pad = margin if kind == 'grains' else 0
        distance = math.hypot(*(max(l - pad - p, p - h - pad, 0) for p, l, h in zip(x['source'], *wall['box'])))
        require(distance >= x['radius'], 'source overlaps ' + wall['name'])
    fields = ['shot', 'part', 'what', 'window', 'expect', 'color']
    if kind == 'gas':
        fields += ['density'] + (['emission'] if x['fuel'] else [])
    item = {k: x.pop(k) for k in fields}
    common = {'regime', 'source', 'velocity', 'box', 'radius', 'emit', 'strikes'}
    keys = dict(grains={'count', 'grain_m', 'spread_m_s', 'gravity', 'seed', 'lifetime_s'},
                liquid={'resolution'}, gas={'resolution', 'temperature', 'fuel', 'lifetime_s', 'vorticity'})
    require(set(x) == common | keys[kind], 'unexpected fields for %s: %s' % (kind, sorted(set(x) - common - keys[kind])))
    item['spec'] = dict(x, first=1 - handle, last=n + handle, fps=24)
    return item


def pins(items, sid):
    return {e['part']: e['pin'] for e in items if e['shot'] == sid}


def files(spec):
    if spec['regime'] == 'grains':
        return ['grains.npz']
    suffix = 'vdb' if spec['regime'] == 'gas' else 'npz'
    return ['f%04d.%s' % (i + 1, suffix) for i in range(spec['last'] - spec['first'] + 1)]


def measure(spec, rows):
    require([e['frame'] for e in rows] == list(range(spec['first'], spec['last'] + 1)), 'incomplete frame measurements')
    for k in ('reach_m', 'peak_m_s', 'amount'):
        vals = [e[k] for e in rows]
        require(numbers(vals, len(rows)) and min(vals) >= 0, 'bad measurement of ' + k)
    peak = max(e['amount'] for e in rows)
    require(peak > 0, 'nothing was emitted in the baked interval')
    return dict(reach_m=max(e['reach_m'] for e in rows), peak_m_s=max(e['peak_m_s'] for e in rows),
                loss=1 - rows[-1]['amount'] / peak)


def mismatch(got, expect):
    return ['%s measured %.5g outside %s' % (k, got[k], bounds) for k, bounds in expect.items()
            if not bounds[0] <= got[k] <= bounds[1]]


def verify(folder, pin, spec=None, full=True):
    """Check the manifest against the pin even on a cheap open. With full, also read every byte it binds."""
    folder = Path(folder)
    require(bool(re.fullmatch('[a-f0-9]{64}', pin)), 'invalid medium pin')
    p = folder / 'manifest.json'
    require(not folder.is_symlink() and not p.is_symlink() and p.is_file() and reel.digest(p) == pin,
            'changed medium manifest ' + str(p))
    doc = json.loads(p.read_text())
    if spec is not None:
        require(doc['spec'] == spec, 'different solver request for ' + pin)
    names = files(doc['spec'])
    require(sorted(doc['files']) == names, 'incomplete medium cache ' + pin)
    for name in names:
        path = folder / name
        require(not path.is_symlink() and path.is_file() and path.stat().st_size > 0 and
                (not full or reel.digest(path) == doc['files'][name]), 'missing or changed medium file ' + str(path))
    require(doc['measured'] == measure(doc['spec'], doc['frames']), 'inconsistent medium measurements')
    return doc
