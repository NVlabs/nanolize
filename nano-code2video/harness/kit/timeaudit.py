# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Measure the pictures of one lock or the admitted pictures of a whole farm.

    python3 ~/kit/timeaudit.py preview       after timepreview.py, in the same task
    python3 ~/kit/timeaudit.py farm          with farm/out mounted at frames

Use the shot's own frame numbers throughout, even on a farm that rendered only selected frames.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import reel
import phasecheck
from qc import temporal


def read(path):
    return json.loads(Path(path).read_text())


def audit(shot, n, files, exposure, out):
    cuts = shot.get('cuts', []) + [e['frame'] for e in shot.get('events', []) if 'cut' in e.get('shows', [])]
    check = phasecheck.Check(shot)
    report = temporal.scan(files, n, out, exposure=exposure, cuts=cuts, observe=check.observe)
    check.finish(report, files, out)
    report['shot'] = shot['id']
    (out / 'audit.json').write_text(json.dumps(report, indent=1, allow_nan=False) + '\n')
    print(shot['id'], report['coverage'], len(report['findings']), 'findings')


def preview(shots, out):
    rep = read(out / 'preview.json')
    files = {f: out / 'frames' / ('f%04d.png' % f) for f in rep['frames']}
    shot = shots[rep['shot']]
    if rep.get('provisional'):
        shot = dict(shot, processes=[])            # a set without its shot module need not perform the action yet
    audit(shot, rep['length'], files, rep['exposure'], out)


def settings(sid):
    """Total exposure in the post pass, only for a frame that still has the same pixels."""
    p = Path(sid + '.lensfilm.json')
    if not p.is_file():
        return {}
    rep = read(p)
    return {(r['file'], r['sha256']): rep['view']['exposure'] + r.get('stops', rep['look']['exposure'])
            for r in rep['frames']}


def farm(shots, out):
    want = dict(read('frame_manifest.json'))
    for i, g in enumerate(read('plan.json')['groups'], 1):
        sid = g['sid']
        files, exposure, meter = {}, {}, settings(sid)
        for f in g.get('pick') or range(1, g['frames'] + 1):
            p = Path('frames') / ('%04d.png' % (i * 1000 + f))
            digest = want.get(p.with_suffix('.json').name)
            if p.is_file() and digest and reel.digest(p) == digest:
                files[f] = p
                receipt = read(p.with_suffix('.json'))
                if receipt.get('sha256') == digest:
                    exposure[f] = meter.get((p.name, digest), receipt.get('camera_ev') if 'look_id' not in receipt else None)
        audit(shots[sid], g.get('length') or g['frames'], files, exposure, out / sid)


if __name__ == '__main__':
    action = dict(preview=preview, farm=farm)[sys.argv[1]]
    action({s['id']: s for s in read('contracts.json')['shots']}, Path('out/time'))
