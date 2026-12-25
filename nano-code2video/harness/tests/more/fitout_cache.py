# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Failed builds and cached data must not change what the next region gets."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _fitout_util import blender

out = blender(r'''
import assets
failures = []
for i in range(2):
    try:
        parts.bolt(material='no_such_metal')
        failures.append('reused a failed mesh')
    except KeyError:
        pass
m = parts.material('zinc', 'yellow')
n = parts.material('zinc_yellow')
if m == n or (m['fit_kind'], n['fit_kind']) != ('zinc','zinc_yellow'):
    failures.append('material aliases')
a = parts.clip('base', seed=0)
b = parts.clip('base', seed=6)
got = co(b)
bpy.ops.wm.read_factory_settings(use_empty=True)
if not np.array_equal(got, co(parts.clip('base', seed=6))):
    failures.append('a different clip seed changed this tail')

# A missing optional API is fine. A present loader failing midway must be reported.
if hasattr(assets, 'model'):
    del assets.model
assert not parts.stock('bottle', scan=True).get('fit_scan')
calls = []
def model(k, collection):
    calls.append(k)
    if len(calls) == 1:
        return [parts.stock('handle', collection=collection)]
    raise RuntimeError('fixture failure')
assets.model = model
if not parts.stock('bottle',scan=True).get('fit_scan'):
    failures.append('available scan ignored')
try:
    parts.stock('torch',scan=True)
    failures.append('loader error swallowed')
except RuntimeError as e:
    assert str(e) == 'fixture failure'
assert len(calls) == 2 and not failures, failures
print('CACHE_OK')
''')
assert 'CACHE_OK' in out
print('fitout_cache ok')
