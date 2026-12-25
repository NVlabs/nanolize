# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The count of what a camera sees (kit/idpass.py) credits a package's clear things where the view meets them,
also behind another package's clear thing, and also when there are more clear things than it reports by name:
`clear_share` is what must_see and the set view read. In Blender on a CPU, small pictures (the checks are in
_idpass_layers_blend.py): a fridge with a glass door and bottles of clear glass behind it; a curtain of 40 beads.

    python idpass_layers.py TREE        exit 0 = pass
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
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_idpass_layers_blend.py'),
                    '--', str(tree), tmp.name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
assert p.returncode == 0 and 'IDPASS LAYERS OK' in p.stdout, p.stdout[-3000:]
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok')))
print('idpass_layers: ok')
