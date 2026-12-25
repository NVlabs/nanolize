# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The metering of a build (kit/camlike.py expose() on small renders) is bounded by time, not by a count that grows
with the shot: a small render of a heavy animated scene costs the scene's whole change of frame. A take of 960
frames whose light changes on one frame: as a light scene it is metered four times a second as before; with a
change of frame that is slow on purpose the metering ends inside its budget, the grid is what the time allows and
the exposure follows the change to within what the record says; the build that saves and a preview each have their
own budget. In Blender on a CPU, small pictures (the checks are in _cam_budget_blend.py).

    python cam_budget.py TREE        exit 0 = pass
"""
import shutil
import subprocess
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
blender = shutil.which('blender')
assert blender, 'blender is on PATH in the test sandbox'
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_cam_budget_blend.py'),
                    '--', str(tree)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
assert p.returncode == 0 and 'CAM BUDGET OK' in p.stdout, p.stdout[-4000:]
lines = [line for line in p.stdout.split('\n') if line.startswith('CAMLIKE expose')]
assert len(lines) == 5 and all('Metering:' in line and 'replaces these keys' in line for line in lines), lines
assert 'coarser than one in 2 s because that did not fit' in lines[3] and 'coarser' not in lines[0], lines
print('\n'.join(line for line in p.stdout.split('\n') if line.endswith(' ok') or line.startswith('CAMLIKE expose')))
print('cam_budget: ok')
