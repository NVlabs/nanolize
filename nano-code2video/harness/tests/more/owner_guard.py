# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A change to a loom must keep its cloth, all passes and the other packages of this shot."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import c2vtree  # noqa: E402,F401
from lib import write_json  # noqa: E402
from owner_guard import refusal  # noqa: E402


def lock(root, name, report):
    out = Path(root) / name
    write_json(out / 'regions.json', [dict(id='LOOM'), dict(id='CLOTH'), dict(id='SIGN', only_shots=['S2'])])
    write_json(out / 'preview/build_report.json', report)
    return dict(name=name, dir=str(out), valid=True, check=dict(shot='S1'))


with tempfile.TemporaryDirectory() as root:
    loom, cloth, sign = dict(id='LOOM', status='loaded'), dict(id='CLOTH', status='loaded'), dict(id='SIGN', status='outside shot')
    good = dict(base=dict(ok=True), shots=[dict(id='S1', ok=True)], shot=dict(ok=True), packages=[loom, cloth, sign],
                finish=None, surface=dict(ok=True), motion=dict(ok=True), look=dict(ok=True), cams=None)
    a = lock(root, 'S1a', good)
    b = lock(root, 'S1aowner1', good)
    assert refusal(a, a, []) is None and refusal(a, b, ['LOOM']) is None
    assert 'SIGN' in refusal(a, b, ['SIGN']) and 'lost lock' in refusal(a, dict(b, valid=False, why='lost lock'), [])
    for bad, reason in [
            (dict(packages=[loom, dict(cloth, status='error, stand-ins kept', error='Traceback\nKeyError: beam'), sign]), 'KeyError: beam'),
            (dict(packages=[dict(loom, status='missing, stand-ins kept'), cloth, sign]), 'LOOM'),
            (dict(packages=[loom, sign]), 'regions.json'),
            (dict(packages=[loom, loom, sign]), 'regions.json'),
            (dict(packages=[loom, cloth, dict(sign, status='loaded')]), 'SIGN'),
            (dict(surface=None), 'surface.py'),
            (dict(motion=dict(ok=False, error='no shuttle')), 'no shuttle'),
            (dict(cams=dict(ok=False)), 'cams.py'),
            (dict(regions_error='no list'), 'no list'),
            (dict(contracts_error='no contract'), 'no contract'),
            (dict(shots=[dict(id='S2', ok=True)]), 'same shot')]:
        b = lock(root, 'S1aowner1', dict(good, **bad))
        why = refusal(a, b, ['LOOM'])
        assert why and reason in why, (bad, why)
        if 'surface' not in bad:
            assert refusal(b, b, []), bad
    b = lock(root, 'S1aowner1', good)
    (Path(b['dir']) / 'finish.py').write_text('def finish(): pass\n')
    assert 'finish.py' in refusal(b, b, [])
    (Path(b['dir']) / 'preview/build_report.json').unlink()
    assert 'build_report.json' in refusal(a, b, [])
print('Owner repairs require the assembled set at handover and after the lock.')
