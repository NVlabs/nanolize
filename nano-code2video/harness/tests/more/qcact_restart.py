# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A late preview must not change a review after its fix session answered."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
tests = tree / 'tests/more'
tmp = tempfile.TemporaryDirectory()
place = Path(tmp.name) / 'late'


def scene(**args):
    cfg = dict(qc_act='act', qc_early_wait_min=0, qc_wait_min=.2, qc_again_min=1)
    if (tree / 'drivers' / 'take.py').exists():                  # a tree with the long take: only a long take's lock has a reel (as in qcact_run.py)
        cfg['take_from'] = 12
    env = dict(os.environ, PLUG=str(tests / '_qcact_plug.py'), CASE='healthy', CONFIG=json.dumps(cfg), **args)
    p = subprocess.run([sys.executable, '-Bu', str(tests / '_scene.py'), str(tree), str(place)], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=500)
    print('exit', p.returncode, p.stdout[-1050:], flush=True)
    return p.returncode


assert scene(KILL='S1fix', QCACT_HELD='qc_early') == -9
prior = (place / 'q/done/S1fix.json').read_bytes()
held = place / 'q/run/c_qc_early.json@n9'
held.rename(place / 'q/todo/c_qc_early.json')
review = (place / 'reviews/S1.md').read_bytes()
assert b'quality check of the preview' not in review
assert scene() == 0 and (place / 'stage/7-film.json').exists()
assert (place / 'q/done/qc_early.json').exists()
assert prior == (place / 'q/done/S1fix.json').read_bytes() and review == (place / 'reviews/S1.md').read_bytes()
stamp = json.loads((place / 'q/done/qc_scene2.json').read_text())
assert 'qc_files' in stamp
report = place / 's/qc_scene2/work/out/qc/qc.json'
report.write_text(json.dumps(dict(frames=24,review=0,findings=[])))
assert scene() == 2
assert 'changed QC output' in (place / 'blocked.json').read_text()
print('PASS')
