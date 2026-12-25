# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A saved shot can pass the lock even when a package or a pass failed to load."""
from pathlib import Path

import evidence
import variant


def refusal(before, after, packages):
    """Why a repair cannot use this build. Pass the same lock twice to check the author's starting set."""
    from owner import outside

    for lock in (before, after):
        if not lock.get('valid') or lock.get('fallback'):
            return lock.get('why') or 'no admitted lock for the composed shot'
    try:
        out = Path(after['dir'])
        old, new = (evidence.read(Path(lock['dir']) / 'preview/build_report.json') for lock in (before, after))
        faults = variant.build_faults(old, new)
        if faults:
            return faults[0]
        for key in ('regions_error', 'contracts_error'):
            if new.get(key):
                return '%s in the build: %s' % (key, new[key])
        sid = after['check']['shot']
        if sid != before['check']['shot'] or [s['id'] for s in new['shots'] if s['ok'] is True] != [sid]:
            return 'the build did not set up the same shot'
        regions = evidence.read(out / 'regions.json')
        ids = [r['id'] for r in regions]
        if [p['id'] for p in new['packages']] != ids:
            return 'the build did not report the packages of regions.json in order'
        excluded = outside(regions, sid)
        missing = set(packages) - (set(ids) - excluded)
        if missing:
            return 'edited packages absent from %s: %s' % (sid, sorted(missing))
        for row in new['packages']:
            expected = 'outside shot' if row['id'] in excluded else 'loaded'
            if row.get('status') != expected or row.get('error'):
                return 'region %s: expected %s, got %s' % (row['id'], expected, row.get('status'))
        for key in ('finish', 'surface', 'motion', 'look', 'cams'):
            if new.get(key) is not None or (out / (key + '.py')).is_file():
                if (new.get(key) or {}).get('ok') is not True:
                    return '%s.py did not load' % key
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return 'cannot verify the composed build: %s' % exc
    return None
