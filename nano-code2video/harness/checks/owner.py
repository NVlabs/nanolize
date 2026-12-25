# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One bounded repair of the assembled set after the election, when owner_rounds is positive.

Package visibility helps a reviewer name the cause. It cannot prove that a lock is independent of a package.
Only an explicit scope that the build enforces can do that. By default every shot gets the whole set.
"""
import math
import re
from pathlib import Path

import lib


LEVELS = ('minor', 'major', 'critical')


def on(cfg):
    return bool(cfg.get('owner_rounds', 0)) and cfg.get('mode', 'team') == 'team' and not cfg.get('adopt')


def validate(cfg):
    n = cfg.get('owner_rounds', 0)
    if type(n) is not int or n < 0:
        raise ValueError('owner_rounds must be a nonnegative integer')
    if cfg.get('owner_floor', 'major') not in LEVELS:
        raise ValueError('owner_floor must be minor, major or critical')
    v = cfg.get('owner_wait_min')
    if v is not None and (type(v) not in (int, float) or v < 0 or not math.isfinite(v * 60)):
        raise ValueError('owner_wait_min must be finite nonnegative minutes')


def scope(raw, region, cfg):
    if on(cfg) and 'only_shots' in raw:
        region['only_shots'] = raw['only_shots']


def scopes(regions, shots, script):
    """Check the kept shots. The lead can have named a shot that did not survive normalisation."""
    ids = {s['id'] for s in shots}
    for r in regions:
        if 'only_shots' not in r:
            continue
        names = r['only_shots']
        if (not isinstance(names, list) or not names or not all(isinstance(n, str) and n in ids for n in names)
                or len(set(names)) != len(names)):
            return '%s only_shots must list distinct shot ids from %s' % (r['id'], sorted(ids))
        for s in shots:
            pid = r['id']
            parts = [str(t.get('part') or '').split('_')[0].upper() for t in s.get('targets') or []]
            if s['id'] not in names and (pid in s['must_see'] or pid in parts):
                return '%s only_shots excludes %s which requires that package' % (pid, s['id'])
        if '# BEGIN OWNER' not in script.read_text():
            return 'this kit cannot enforce only_shots'


def outside(regions, sid):
    return {r['id'] for r in regions if 'only_shots' in r and sid not in r['only_shots']}


def project(files, regions, sid):
    """Withhold the excluded source and its helpers even from dynamic imports in other modules."""
    skip = {k.lower() for k in outside(regions, sid)}
    if not skip:
        return files
    def keep(rel):
        m = re.fullmatch(r'out/region_([a-z0-9]+)(?:_.*)?\.py', str(rel))
        return not m or m[1] not in skip
    return [(p, rel) for p, rel in files if keep(rel)]


def dependencies(files):
    """Use the same projection and last writer at each destination as the task journal. The plan reader's
    advice may arrive between the lock and the fix. It is a note for authors, never a module."""
    return lib.fingerprint(lib.question('', 'code', [(p, rel) for p, rel in files if rel != 'out/PLANREVIEW.md'])[1])


def source(name, sid):
    """A re-lock uses the shot author's original modules. The new name belongs to the lock alone."""
    m = re.fullmatch('(' + re.escape(sid) + r'[abc])owner[1-9][0-9]*', name)
    return m[1] if m else name


def assign(run, items):
    """Give even a late flag a destination. Until the review can place it the lead owns the diagnosis."""
    regions = None
    for it in items:
        if it.get('owner'):
            continue
        if regions is None:
            regions = lib.read_json(Path(run) / 'hand/regions.json') or []
        packages = {r['id'] for r in regions}
        part = str(it.get('part') or it.get('package') or '').split('_')[0].upper()
        if part in packages:
            value, why = 'package:' + part, 'the finding names a part of this package'
        elif it.get('source') == 'review' and it['id'].split(':', 2)[-1].startswith('motion'):
            value, why = 'simulation', 'the shot author identified a change to fixed data'
        else:
            value, why = 'plan', 'the lead must place this finding before anyone changes the scene'
        it.update(owner=value, owner_reason=why, provisional=True)


def minutes(cfg, locks=()):
    """One routing seat per shot in parallel. Each round waits for its slowest author, lock and seat."""
    if cfg.get('owner_wait_min') is not None:
        return cfg['owner_wait_min']
    longest = max(locks, default=cfg['lock_min'])
    if cfg.get('compose'):                          # a trial lock is measured before it counts (compose.py): one more lock clock
        longest += cfg['lock_min']
    return cfg['judge_min'] + cfg['owner_rounds'] * (cfg['r2_min'] + longest + cfg['judge_min'])


def packages(point):
    value = point['owner']
    return set(value[8:].split('+')) if value.startswith('package:') else set()


def orders(points, floor):
    """One writer for each module, including when two requests for pairs overlap."""
    groups = []
    for p in points:
        ids = packages(p)
        if not ids or p.get('blocked') or LEVELS.index(p['severity']) < LEVELS.index(floor):
            continue
        group, keep = [p], []
        for writers, todo in groups:
            if ids & writers:
                ids |= writers
                group += todo
            else:
                keep.append((writers, todo))
        groups = keep + [(ids, group)]
    for ids, group in groups:
        yield sorted(ids), sorted(group, key=lambda p: (-LEVELS.index(p['severity']), p['n']))


def note(point, trials, change):
    lines = ['%s (%s, %s)' % (point['id'], point.get('severity', 'unrated'), point['owner']), point['text']]
    if point.get('place'):
        place = point['place']
        lines.append('Frames %s%s. %s' % (place['frames'], ' at pixel box %s' % place['box'] if 'box' in place else '',
                                          point['question']))
        if 'strip' in place:
            lines.append('Also check the motion in the strip at frames %s.' % place['strip']['frames'])
    for trial in trials:
        check = trial.get('checks', {}).get(point['id'])
        if check:
            lines.append('Round %d, %s. %s' % (trial['round'], check['outcome'], check['reason']))
    if point['id'] in change:
        lines.append(change[point['id']])
    return '\n'.join(lines)
