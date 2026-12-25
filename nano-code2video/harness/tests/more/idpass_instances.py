# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The count of what a camera sees (kit/idpass.py) counts an instance for the object of the scene that places it:
a collection instance, Geometry Nodes instances of an object or a collection, nested instances and particles,
also when the source is outside the scene or is placed by two owners. The known answer is the same wall built of
real copies: both counts must agree to the pixel. And a clear thing that a probe is asked about itself is found
(kit/pilots/probe.py), with the things behind another clear thing as before. In Blender on a CPU, small pictures
(the checks are in _idpass_instances_blend.py): a workshop wall with pegs, nails, hooks, a rack and shavings; a
display case with a label on its pane.

    python idpass_instances.py TREE        exit 0 = pass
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
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_idpass_instances_blend.py'),
                    '--', str(tree), tmp.name, blender], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
assert p.returncode == 0 and 'IDPASS INSTANCES OK' in p.stdout, p.stdout[-3000:]
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok')))
print('idpass_instances: ok')
