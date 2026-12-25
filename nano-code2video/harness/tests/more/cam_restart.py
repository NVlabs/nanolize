# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Kill a solo scheduler after the PNG move, before its receipt. Stand-in renderer and real local post."""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path


tree = Path(sys.argv[1]).resolve()
cfg = dict(mode='solo', camera_kind='action', film_look='none', film_look_camera='phone', plan_review='off',
           pilots='off', farm_frames=None, max_shots=1, min_shots=1, free_shots=True)
with tempfile.TemporaryDirectory() as tmp:
    run = Path(tmp) / 'solo'
    for expected in (-signal.SIGKILL, 0):
        p = subprocess.run([sys.executable, tree / 'tests/more/_scene.py', tree, run, '--resume'],
                           env=dict(os.environ, CONFIG=json.dumps(cfg), PLUG=str(Path(__file__).resolve().with_name('_cam_swap.py')), KILL_SWAP='1' if expected else ''),
                           text=True, capture_output=True, timeout=180)
        assert p.returncode == expected, (p.stdout + p.stderr)[-1200:]
        current = json.loads((run / 'farm/look.json').read_text())
        assert current['state'] == ('swapping' if expected else 'applied')
    assert (run / 'stage/7-film.json').exists()
    subprocess.run([sys.executable, tree / 'redo.py', run, '--from', '6-farm', '--dry'], check=True)
