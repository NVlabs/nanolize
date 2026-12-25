# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A late leading handle must not change motion compression on the first frame."""
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'kit'))
import camlike

a = np.tile([.6, .035], (8, 4))
thumbs = {'before': a, 'first': a[:, ::-1], 'second': a.copy()}
camlike._meter_file = lambda job: thumbs[job[0]]
cam = camlike.after('security')
own = [(1, 'first'), (2, 'second')]
normal = camlike.prepare(cam, own)
extra = camlike.prepare(cam, [(0, 'before')] + own)
assert normal['motion'][2] > .9 and cam['process']['compress'] > 0
for f in (1, 2):
    assert normal['stops'][f] == extra['stops'][f]
    assert normal['motion'][f] == extra['motion'][f], (f, normal['motion'], extra['motion'])
print('same compression at the cut with or without a leading handle')
