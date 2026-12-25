# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The count of what a camera sees (kit/idpass.py) looks through an object its maker marked as clear (the object
property `c2v_clear`, or a layer of water on a pane): the things behind it get the pixels, and the result says
which clear things the view passes through and over what share of the picture. Without a mark a pane is a surface
like any other and the result is what it always was. In Blender on a CPU, small pictures (the checks are in
_idpass_clear_blend.py): a shop window with things behind it, and a tank with a thing inside.

    python idpass_clear.py TREE        exit 0 = pass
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
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_idpass_clear_blend.py'),
                    '--', str(tree), tmp.name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
assert p.returncode == 0 and 'IDPASS CLEAR OK' in p.stdout, p.stdout[-3000:]
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok')))
print('idpass_clear: ok')
