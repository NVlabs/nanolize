# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The lock's box is given the code of the queue as single files (box.sh, BOX_PROOF): the box hides the install,
so they must import with nothing else of the harness beside them. fq.py asks farmfit.py since the farm has one
rule of fit; a box without that file ends every queued lock at `import lockqueue`. No Blender, no sandbox."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
binds = re.findall(r'--ro-bind "\$HERE/((?:\w+/)*([\w.]+))" "\$B/proof/\2"', (tree / 'node' / 'box.sh').read_text())
names = [n for _, n in binds]
assert 'fq.py' in names, names
assert sorted(names) == ['farmfit.py', 'farmprice.py', 'fq.py'], names      # the three files the box shows as ~/proof, wherever their source is
with tempfile.TemporaryDirectory(prefix='flow_box-') as d:
    for rel, n in binds:
        shutil.copyfile(tree / rel, Path(d) / n)
    # -I: no current folder and no PYTHONPATH: the standard library and the folder the box shows, as kit/lockqueue.py adds it
    p = subprocess.run([sys.executable, '-I', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import fq; fq.Queue; fq.fits(1.0, 0.0)', d],
                       capture_output=True, text=True, cwd=d)
    assert p.returncode == 0, 'the code of the queue does not import in the box of a lock: ' + p.stderr[-400:]
print('flow_box: %s import alone, as the box of a queued lock shows them' % ', '.join(names))
