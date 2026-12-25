# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A real lock. Only the added proof frames are exposed to black."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve()/'tests/core'))
from fixture import *
s=module()
s.CFG.update(reel_min=3,budget=dict(wide=5,medium=5,close=5))
scene(s)
for path in [s.SET/'contracts.json',s.HAND/'contracts.json']:
    c=lib.read_json(path)
    c.update(take={'from':12})
    c['shots'][0].update(frames=24,targets=[dict(part='BOX_',window=[17,17])])
    write(path,c)
base=s.SET/'base.py'
base.write_text(base.read_text().replace("'S1':9","'S1':24"))
mod=deliver(s)
mod.write_text('''import bpy
def apply():
    sc=bpy.context.scene
    for f in (1,5,6,7,16,17,18,24):
        sc.view_settings.exposure = -30 if f in (6,17) else 0
        sc.view_settings.keyframe_insert(data_path="exposure",frame=f)
    sc.frame_set(1)
''')
d=capped_lock(s,[mod])
out=d/'work/out'
ck=out/'check'
chk=lib.read_json(ck/'check.json')
for name in ('small_f006.png', 'proof_f017.png'):
    assert chk['proofs'][name]['mean'] < .02
for name in ('proof_f001.png', 'proof_f012.png', 'proof_f024.png'):
    assert chk['proofs'][name]['mean'] > .02
assert 'not_black' in chk['rules_failed'], chk['rules']
assert not s.locked('S1a', 'S1')['valid']
print('take_dark ok')
