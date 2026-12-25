# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""An unseen package still matters. Only an explicit exclusion removes its code from a shot."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403
import owner  # noqa: E402

s = module()
shots = scene(s, two=True)
for shot in shots:
    shot.update(must_see=['BOX'])
extra = dict(id='ZZ', brief='A stud', only_shots=['S1'])
regs = [dict(id='BOX', brief='A box', seen={'S1': 'no'}), extra, dict(id='ZZZ', brief='A light')]
kit_build = s.KIT / 'build.py'
assert owner.scopes(regs, shots, kit_build) is None
for ids in ['S1', [], ['S3'], ['S1', 'S1'], [3]]:
    assert owner.scopes([dict(extra, only_shots=ids)], shots, kit_build)
assert owner.scopes(regs, [shots[0], dict(shots[1], must_see=['ZZ'])], kit_build)
assert owner.scopes(regs, [shots[0], dict(shots[1], targets=[dict(part='ZZ_pin')])], kit_build)
for d in (s.HAND, s.SET):
    write(d / 'regions.json', regs)
assert 'only_shots' not in s.norm_regions(s.SET / 'regions.json')[1]
with s.build_files() as files:
    assert b'only_shots' not in files[0][0].read_bytes()
s.CFG.update(owner_rounds=1)
with s.build_files() as files:
    assert b'only_shots' in files[0][0].read_bytes()
assert s.norm_regions(s.SET / 'regions.json')[1]['only_shots'] == ['S1']
for stem in ('zz', 'zz_pins', 'zzz', 'zzz_base'):
    (s.SET / ('region_%s.py' % stem)).write_text('pass\n')


def keys():
    return [owner.dependencies(s.lock_files(sh['id'], [])) for sh in shots]


a, b = keys()
(s.SET / 'region_zz_pins.py').write_text('size = 2\n')
c, d = keys()
assert a != c and b == d
for path in ['region_box.py', 'region_zzz_base.py', 'base.py', 'contracts.json']:
    with (s.SET / path).open('a') as f:
        f.write('\n')
    e, f = keys()
    assert e != c and f != d, path
    c, d = e, f
assert all(owner.source('S1bowner12', sid) == want for sid, want in [('S1', 'S1b'), ('S10', 'S1bowner12')])
for cfg in [dict(owner_rounds=True), dict(owner_rounds=-1), dict(owner_rounds=1.5), dict(owner_floor='all'),
            dict(owner_wait_min=True), dict(owner_wait_min=-1), dict(owner_wait_min=float('nan')), dict(owner_wait_min=float('inf'))]:
    try:
        owner.validate(cfg)
        raise AssertionError(cfg)
    except ValueError:
        pass
print('only the one scoped helper changed one lock. All shared inputs changed both.')

# A fully occupied start slot cannot keep an owner waiting after the stage clock.
from unittest.mock import patch
import lib
with patch.object(lib.hold, 'starts_dir', return_value=s.RUN), patch.object(lib.time, 'time', return_value=100):
    lib.pace()
    with patch.object(lib.time, 'sleep', side_effect=AssertionError('waited beyond the deadline')):
        try:
            lib.pace(until=100)
            raise AssertionError('took a busy slot')
        except lib.StartBusy:
            pass
