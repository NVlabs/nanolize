# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The kinds of kit/camlike.py set on a camera what they say, each piece can be given, what an earlier decision
fixed is left alone, a bent lens is projected where the render puts it, the exposure is in the file as plain keys
that a render without Python follows, and the camera's own position and move are never touched. In Blender on a
CPU, small pictures (the checks are in _cam_blend.py). The scheduler's list of kinds is the kit's.

    python cam_presets.py TREE        exit 0 = pass
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(tree / 'kit'))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import camkind  # noqa: E402
import camlike  # noqa: E402

assert tuple(sorted(camlike.KINDS)) == camkind.KINDS, 'the scheduler and the kit name other kinds'
assert {k: v['lens_mm'] for k, v in camlike.KINDS.items()} == camkind.LENS, 'the lead is told another focal length than the kit sets'
assert set(camkind.ABOUT) == set(camkind.KINDS) and (tree / 'kit' / 'cards' / camkind.CARD).is_file()

blender = shutil.which('blender')
assert blender, 'blender is on PATH in the test sandbox'
tmp = tempfile.TemporaryDirectory()
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_cam_blend.py'),
                    '--', str(tree), tmp.name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
assert p.returncode == 0 and 'CAM BLEND OK' in p.stdout, p.stdout[-3000:]
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok') or line.startswith('reel of')))     # what the checks said, without the renders' own lines
print('cam_presets: ok')
