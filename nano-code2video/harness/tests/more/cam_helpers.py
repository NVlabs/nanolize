# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The kit's helpers that say where a thing is in the picture know a bent lens: `kit/track.py`, `kit/onpicture/track.py`,
the box of `kit/closeup/look.py` and the figure height of `kit/people/figures.py` ask kit/camlike.py for the true
projection when the camera has one of its bent lenses, and a target 4 % from a corner is then where a render has it
(the straight formula has it more than ten pixels of 320 away). With a straight lens they give what they gave, and
the camera kit is not loaded. In Blender on a CPU, one small picture (the checks are in _cam_helpers_blend.py).

    python cam_helpers.py TREE        exit 0 = pass
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
blender = shutil.which('blender')
assert blender, 'blender is on PATH in the test sandbox'
tmp = tempfile.TemporaryDirectory()
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_cam_helpers_blend.py'),
                    '--', str(tree), tmp.name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
assert p.returncode == 0 and 'CAM HELPERS OK' in p.stdout, p.stdout[-3000:]
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok')))
print('cam_helpers: ok')
