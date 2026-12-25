# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What was measured in each version and what is still wrong. One row per finding in the ledger."""
import math
import re
from collections import Counter, defaultdict

import closure
import lib


def limits(path, owner, shots):
    """Read the fixed hand-in lines. A malformed report is itself visible to the next stage."""
    rows = []
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError('expected a regular file')
        lines = path.read_text().splitlines()
    except (OSError, ValueError) as e:
        return [dict(owner=owner, kind='unobserved', shot=None, frames=None, text='Cannot read LIMITS.md: ' + str(e))]
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            prefix, key, sid, interval, text = line.split(maxsplit=4)
            if prefix != 'LIMIT' or not re.fullmatch('[a-z][a-z0-9_]*', key) or (sid != '*' and sid not in shots):
                raise ValueError()
            frames = None
            if interval != '*':
                lo, hi = map(int, interval.split('-'))
                if not (sid != '*' and 1 <= lo <= hi <= shots[sid]):
                    raise ValueError()
                frames = [lo, hi]
            rows.append(dict(owner=owner, kind=key, shot=None if sid == '*' else sid, frames=frames, text=text))
        except ValueError:
            rows.append(dict(owner=owner, kind='unobserved', shot=None, frames=None,
                             text='Cannot read LIMITS.md line %d: %s' % (i, line)))
    return rows


def warnings(rep, sid):
    """The isolated preview's warnings cover several shots. The lock has only its own."""
    found = []
    try:
        count = 0
        for package, rows in rep['warnings'].items():
            for w in rows:
                count += 1
                if w['package'] != package or not re.fullmatch('[a-z][a-z0-9_]*', w['kind']) or not w['text']:
                    raise ValueError()
                if w['shot'] in (sid, None):
                    found.append(dict(w, owner=package, shot=sid))
        if count != rep['warning_count']:
            raise ValueError()
    except (KeyError, AttributeError, TypeError, ValueError):
        found.append(dict(owner='base', shot=sid, kind='unobserved', text='The build did not account for its warnings.'))
    return found


def publish(run, source, version, rows):
    """Repeated readings of the same version have the same ids. Preserve both sides and exact frame runs."""
    items = []
    for r in rows:
        data = dict(r)
        sid, text, frames = data.pop('shot'), data.pop('text'), data.pop('frames', None)
        key = '%s:%s:%s' % (version, r['kind'], lib.fingerprint(r)[:16])
        items.append(dict(source=source, shot=sid, key=key, text='%s (%s, %s) %s' % (version, r['owner'], r['kind'], text),
                          frames=frames, version=version, **data))
    closure.add_many(run, items)


def current(run, sid, name, items):
    """A losing candidate's findings stay in the ledger but do not describe the winner's pictures."""
    version = 'lock_' + name
    checked = lib.read_json(run / 'compose/shots' / version / (sid + '.json'))
    if not checked:
        return items
    active = {'kit': [checked['build']], 'compose': [version], 'session': checked['members']}
    return [it for it in items if it['source'] not in active or it['version'] in active[it['source']]]


def delivered(run, items):
    """Which observations describe the cut? The ledger itself keeps the full comparison history."""
    shots = lib.read_json(run / 'compose/shots/delivery.json')
    if shots is None:
        return items
    result = []
    for it in items:
        kind, sid = it['source'], it['shot']
        if kind not in ('kit', 'session', 'compose') or it.get('owner') == 'sound':
            result.append(it)
            continue
        choices = [shots[sid]] if sid in shots else shots.values() if sid is None else []
        if any(it['version'] in scope[kind] for scope in choices):
            result.append(it)
    return result


def runs(frames):
    spans = []
    for f in sorted(set(frames)):
        if spans and spans[-1][-1] + 1 == f:
            spans[-1][1] = f
        else:
            spans.append([f, f])
    return spans


def valid(shard, sid, lo, hi, block):
    """Reject an empty, truncated or misaddressed result even when its process exited successfully."""
    frames = list(range(lo, hi + 1))
    if ((shard['shot'], shard['first'], shard['last']) != (sid, lo, hi)
            or [row['frame'] for row in shard['rows']] != frames
            or not all(isinstance(shard[k], dict) for k in ('fingerprints', 'changed'))):
        raise ValueError('wrong composition report or frame coverage')
    rules = {r['id']: r for r in block.get('relations', []) if r['shot'] == sid}
    prints = shard['fingerprints']
    for stamp in prints.values():
        if not all(re.fullmatch('[0-9a-f]{64}', stamp[k]) for k in ('geometry', 'animation')):
            raise ValueError('incomplete fingerprint')
    for r in shard['rows']:
        if not all(type(r[k]) is int and r[k] >= 0 for k in ('objects', 'before_objects', 'bounds', 'measured', 'before_measured', 'changed')):
            raise ValueError('missing frame counts')
        if r['objects'] > len(prints) or r['bounds'] > r['measured'] + len(r['unobserved']):
            raise ValueError('incomplete object or pair counts')
        seen = set()
        for m in r['unobserved']:
            if not isinstance(m['pair'], list) or not m['why']:
                raise ValueError('incomplete measurement error')
        for m in r['crossings'] + r['relations'] + ([r['nearest']] if 'nearest' in r else []):
            if (not all(0 <= m[k] < math.inf for k in ('depth_mm', 'epsilon_mm'))
                    or len(set(m['pair'])) != 2 or any(k not in prints for k in m['pair'])):
                raise ValueError('incomplete pair measurement')
        for m in r['crossings']:
            if m['kind'] not in ('new_crossing', 'deeper_crossing') or not (0 <= m['baseline_mm'] < m['depth_mm'] < math.inf
                                                                            and 0 <= m['before_mm'] < math.inf):
                raise ValueError('incomplete crossing')
            if 'deeper_mm' in m and not 0 < m['deeper_mm'] < m['depth_mm']:
                raise ValueError('invalid earlier depth')
        if 'nearest' in r and not 0 <= r['nearest']['gap_mm'] < math.inf:
            raise ValueError('invalid gap')
        for m in r['relations']:
            rule = rules[m['id']]
            if (m['id'] in seen or not rule['window'][0] <= r['frame'] <= rule['window'][1]
                    or set(m['pair']) != {rule['a'], rule['b']} or not 0 <= m['gap_mm'] < math.inf
                    or not set(m['moved']) <= set(m['pair']) or not all(0 <= x < math.inf for x in m['moved'].values())
                    or not set(m['failed']) <= {'slide', 'clearance', 'penetration', 'lost_contact'}):
                raise ValueError('incomplete relation measurement')
            seen.add(m['id'])
            if rule['kind'] == 'slide' and not any(e.get('id') == m['id'] for e in r['unobserved']):
                if not 0 <= m['slide_mm'] < math.inf:
                    raise ValueError('incomplete slide')
    # The full fingerprints stay in the shard's proof file, which is pinned by its digest.
    return dict(rows=shard['rows'], changed=shard['changed'])


def combine(sid, n, block, stage, shards, packages, pending=(), editors=()):
    """Do not average away a one-frame failure. Keep the worst measurement and all the affected intervals."""
    rules = {r['id']: r for r in block.get('relations', []) if r['shot'] == sid}
    active, changed, groups, coverage, observed = [], {}, {}, Counter(), defaultdict(set)
    seen, unavailable, nearest = set(), set(), None
    for shard in shards:
        for name, items in shard['changed'].items():
            changed.setdefault(name, set()).update(items)
        for row in shard['rows']:
            f = row['frame']
            seen.add(f)
            if 'nearest' in row and (not nearest or row['nearest']['gap_mm'] < nearest['gap_mm']):
                nearest = dict(row['nearest'], frame=f)
            coverage.update({k: row[k] for k in ('objects', 'before_objects', 'bounds', 'measured', 'before_measured', 'changed')})
            for m in row['crossings']:
                keep = dict(frame=f, pair=m['pair'], baseline_mm=m['baseline_mm'])
                active.append(keep)
                groups.setdefault((m['kind'], tuple(m['pair']), None), []).append((f, m))
                if 'deeper_mm' in m:
                    keep['deeper_mm'] = m['deeper_mm']
                    deeper = dict(m, baseline_mm=m['deeper_mm'], kind='deeper_crossing')
                    groups.setdefault(('deeper_crossing', tuple(m['pair']), None), []).append((f, deeper))
            for m in row['relations']:
                rid = m['id']
                rule = rules[rid]
                observed[rid].add(f)
                for k in m['failed']:
                    groups.setdefault((k, tuple(m['pair']), rid), []).append((f, m))
                for name, can in zip((rule['a'], rule['b']), rule['move_by']):
                    owner = name.partition('_')[0]
                    # Round 2 and an owner round (after the election) are edits by the packages' own authors.
                    actor = owner if stage in ('round2', 'owner') and owner in editors else stage
                    if name in m['moved'] and actor not in can:
                        groups.setdefault(('moved', (name,), rid), []).append((f, dict(m, move_mm=m['moved'][name])))
            for m in row['unobserved']:
                if m.get('only') != 'slide':
                    unavailable.add((f, tuple(m['pair'])))
                groups.setdefault(('unobserved', tuple(m['pair']), m.get('id')), []).append((f, m))
    missed = set(range(1, n + 1)) - seen
    # A missing measurement cannot cure a known crossing. Keep it on the next comparison.
    active.extend(p for p in pending if p['frame'] in missed or (p['frame'], tuple(p['pair'])) in unavailable)
    if missed:
        gaps = groups.setdefault(('unobserved', (), None), [])
        gaps.extend((f, dict(why='The shard did not return a complete report.')) for f in sorted(missed))
    for rid, r in rules.items():
        lo, hi = r['window']
        key = 'unobserved', tuple(sorted((r['a'], r['b']))), rid
        failed = {f for f, _ in groups.get(key, [])}
        observed[rid] -= failed
        for f in sorted(set(range(lo, hi + 1)) - observed[rid] - failed):
            groups.setdefault(key, []).append((f, dict(why='No measurement for relation ' + rid)))
    findings = []
    for (kind, pair, rid), rows in groups.items():
        field = {'moved': 'move_mm', 'slide': 'slide_mm', 'clearance': 'gap_mm', 'lost_contact': 'gap_mm'}.get(kind, 'depth_mm')
        if kind == 'clearance':
            frame, m = min(rows, key=lambda x: x[1]['gap_mm'] - x[1]['depth_mm'])
        else:
            frame, m = max(rows, key=lambda x: x[1].get(field, 0))
        owners = list(dict.fromkeys(k.partition('_')[0] for k in pair if k.partition('_')[0] in packages))
        label = ' and '.join(pair) or sid
        spans = runs([f for f, _ in rows])
        data = dict(kind=kind, shot=sid, owner=owners[0] if owners else stage, owners=owners, pair=list(pair),
                    frames=[spans[0][0], spans[-1][1]], intervals=spans, worst_frame=frame, measurement=m)
        if rid:
            data['relation'] = rid
        if kind == 'unobserved':
            text = m['why']
        elif kind == 'moved':
            data.update(amount=m[field], unit='mm')
            text = 'The placement changed by up to %.6g mm in %s outside move_by.' % (m[field], stage)
        else:
            value = m[field]
            data.update(amount=value, unit='mm')
            text = '%s %.6g mm at frame %d' % (field[:-3], value, frame)
            if kind == 'clearance' and m['depth_mm']:
                text += ' (penetration %.6g mm)' % m['depth_mm']
            if m.get('before') and field in m['before']:
                text += ' (previous %.6g mm)' % m['before'][field]
            if 'before_mm' in m:
                text += ' (previous %.6g mm, baseline %.6g mm)' % (m['before_mm'], m['baseline_mm'])
                if not m.get('worsened'):
                    text += ', outstanding from an earlier merge'
            if rid:
                text += ', limit %.6g mm (%s)' % (rules[rid][field], rules[rid]['source'])
        findings.append(dict(data, text=label + ' — ' + text))
    return dict(coverage=dict(coverage, frames=runs(seen), requested=n, relations={k: len(v) for k, v in observed.items()}),
                nearest=nearest,
                changed={k: sorted(v) for k, v in sorted(changed.items())}, active=active, findings=findings)
