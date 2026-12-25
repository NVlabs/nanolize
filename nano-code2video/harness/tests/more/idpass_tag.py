# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Giving the objects their labels for a count (kit/idpass.py) does not make their geometry again: the label is a
property of the object, and the evaluated copy takes it with a tag of the object alone. A tag of everything runs
the modifiers of every relabelled object at every count. In Blender on a CPU, one small picture (the checks are in
_idpass_tag_blend.py): a block with a modifier is counted, then counted again under another label.

    python idpass_tag.py TREE        exit 0 = pass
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
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_idpass_tag_blend.py'),
                    '--', str(tree), tmp.name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
assert p.returncode == 0 and 'IDPASS TAG OK' in p.stdout, p.stdout[-3000:]
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok')))
print('idpass_tag: ok')
