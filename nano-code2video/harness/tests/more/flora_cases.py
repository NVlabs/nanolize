# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Extra tree cases. Blender gets a clean data set for each group, no render."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import blend, kit, root

failed = []
script = Path(__file__).with_name('_flora_cases.py')
for case in ('pine', 'paint', 'pivot', 'cache', 'library', 'motion', 'fields'):
    try:
        out = blend(script, case, kit(), root / 'tree.blend')
        assert 'PASS ' + case in out, out[-1000:]
        print(case, 'passed')
    except AssertionError as e:
        print(case, 'failed', e)
        failed.append(case)
assert not failed, failed
