# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A photographed surface can keep both sides of its patch from the source to the picture: the fetch records the
two sides the source gives (tools/library_fetch.py, `extent_m`), and `assets.shaped(mat)` lays one copy of the
picture out over scale_m across and scale_m * aspect up, on a flat projection and on all three sides of the box
projection (kit/assets.py). pbr() alone lays a patch of 1 x 2 m out as 1 x 1 m, as it did. In Blender on a CPU,
small pictures of a made-up texture set with a square pattern (the checks are in _surface_patch_blend.py): a
floor and a block.

    python surface_patch.py TREE        exit 0 = pass
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'tools'))
sys.dont_write_bytecode = True
import library_fetch as lf  # noqa: E402

assert lf.patch_m(dict(source='Poly Haven', dims_mm=[1000, 2000])) == [1.0, 2.0]
assert lf.patch_m(dict(source='ambientCG', dims_cm=[395, 25, None])) == [3.95, 0.25]
for rec in (dict(source='Poly Haven'), dict(source='Poly Haven', dims_mm=[1000]), dict(source='ambientCG', dims_cm=[120, None, None]),
            dict(source='ambientCG', dims_cm=[0, 0, 0]), dict(source='ambientCG', dims_cm=None)):
    assert lf.patch_m(rec) is None, rec
print('the fetch keeps both sides where the source gives both ok')

blender = shutil.which('blender')
assert blender, 'blender is on PATH in the test sandbox'
tmp = tempfile.TemporaryDirectory()
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_surface_patch_blend.py'),
                    '--', str(tree), tmp.name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
assert p.returncode == 0 and 'SURFACE PATCH OK' in p.stdout, p.stdout[-3000:]
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok')))
print('surface_patch: ok')
