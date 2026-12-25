# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A camera of kit/camlike.py that moves inside one exposure (a mount keyed several times a frame, a hard hit)
shows that movement in the picture: the renderer is told to read the camera often enough. At Cycles' default it
reads a camera at shutter open, centre and close only, and whatever happens between them is not in the frame.
In Blender on a CPU, small pictures (the checks are in _cam_inframe_blend.py).

    python cam_inframe.py TREE        exit 0 = pass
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
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_cam_inframe_blend.py'),
                    '--', str(tree), tmp.name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
assert p.returncode == 0 and 'CAM INFRAME OK' in p.stdout, p.stdout[-3000:]
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok') or line.startswith('edge ')))
print('cam_inframe: ok')
