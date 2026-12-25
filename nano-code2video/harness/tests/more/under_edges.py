# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Multi-region ground, coverage in the saved ID pass and one production-sized layer (CPU)."""
import sys
from pathlib import Path

script = Path(__file__).with_name('_under_edges.py').resolve()
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import blend, kit, root

log = blend(script, kit(), root)
for line in log.splitlines():
    if line.startswith('EDGE '):
        print(line)
assert 'EDGE all passed' in log, log[-1200:]
