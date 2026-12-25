# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A simulation may name its table region_taps. Only the modules arrive through live/."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import lib, module, run, tree, write

write(run / 'config.json', dict(data=True, fable=False, surface=1, motion=1))
s = module()
sys.path.insert(0, str(tree / 'kit'))
import channels
import numpy as np

write(s.HAND / 'regions.json', [])
write(s.HAND / 'contracts.json', dict(shots=[dict(id='S1', frames=9, size='wide', moves=[])]))
(s.SET / 'region_keys.py').write_text('def build(): pass\n')
channels.save(s.SET / 'data', 120, dict(x=np.zeros(56)), frames=9, t0=-1 / 24)
channels.extra(s.SET / 'data', 'region_taps.json', dict(t=[0, .25]), 'the instants of contact')
want = {rel: p.read_bytes() for p, rel in lib.files_of(s.SET) if rel.startswith('out/data/')}
assert sorted(k for k in want if 'taps' in k) == ['out/data/region_taps.about.json', 'out/data/region_taps.json'], want

# Stop after handing out the shots and both whole-set passes.
class Handed(Exception):
    pass


seen = set()

def session(name, prompt, role, files=(), **kw):
    got = {rel: p.read_bytes() for p, rel in files}
    assert 'out/region_keys.py' not in got and (s.LIVE2 / 'region_keys.py').exists()
    assert want.items() <= got.items(), '%s lost %s' % (role, sorted(want.keys() - got.keys()))
    seen.add(role.split()[0])
    if len(seen) == 3:
        raise Handed
    (s.S / name / 'work/out').mkdir(parents=True)
    return s.S / name


s.session = session
s.prod = s.keep_views = s.reset_set = s.SIM.hold = lambda *a, **kw: None
s.set_report = lambda d: dict(rep=True, views={}, out=d)
s.scene = s.role = lambda *a, **kw: ''
try:
    s.stage_shots(dict(view_task='view'))
except Handed:
    pass
assert seen == {'surface', 'motion', 'shot'}
print('live_data ok')
