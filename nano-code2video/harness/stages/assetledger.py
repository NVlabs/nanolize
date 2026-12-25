# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Join a farm receipt's shot and blend_sha256 to the library report of that very file."""
from pathlib import Path

import materialbank
from fileio import read_json, write_json_sorted


def keys(cfg):
    if materialbank.enabled(cfg):
        return dict(asset_ledger=True)
    if cfg.get('asset_ledger', False) is not True:
        return {}
    if cfg.get('assets') is not True:
        raise ValueError('asset_ledger needs assets: true')
    return dict(asset_ledger=True)


def publish(farm, groups, fx):
    """After the farm checks, including a restart. An earlier version's sources cannot speak for a finish."""
    shots = {}
    for group in groups:
        sid = group['sid']
        elected = fx['shots'][sid]
        row = shots[sid] = dict(version=group['version'], blend_sha256=group['sha256'])
        if group.get('adopted'):
            row['unresolved'] = ['adopted frames: consult the source scene']
            continue
        path = Path(group['blend'])
        if elected.get('look'):
            path = Path(str(path) + '.json')
        else:
            path = path.parent / 'check/check.json'
        proof = read_json(path, {})
        if proof.get('blend_sha256') == row['blend_sha256'] and proof.get('asset_ledger'):
            row.update(proof['asset_ledger'])
        else:
            row['unresolved'] = ['no library report matching the elected file']
    write_json_sorted(farm / 'ASSETS.json', dict(shots=shots))


def include(run):
    """The film already gathers each scene's lanes/LICENCES.json. Include the shot evidence even with no lanes."""
    path = run / 'lanes/LICENCES.json'
    out = read_json(path) if path.exists() else dict(scene=run.name)
    if not isinstance(out, dict):
        raise ValueError('cannot add the library report to an unreadable licence record')

    def issues(shots):
        return ['library %s: %s' % (sid, msg) for sid, row in shots.items() for msg in row['unresolved']]

    # A replay can pick another finish. Replace only the review points of this report.
    old = issues(out.get('library', {}))
    why = [w for w in out.get('before_release', []) if w not in old]
    out['library'] = read_json(run / 'farm/ASSETS.json')['shots']
    why += issues(out['library'])
    out.update(before_release=why, release_ok=not why)
    write_json_sorted(path, out)
