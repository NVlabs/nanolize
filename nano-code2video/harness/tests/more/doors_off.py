# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""With no request to intervene, compare the whole stand-in scene and a normal shot redo.
DOORS_BEFORE may point at an archive of the release before these commands were added.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import _revise
from _revise import beyond, delivered, differ, snapshot, tree


def sample(base, code):
    run = delivered(base)
    result = snapshot(run, code)
    assert 'second' not in result['stage']['5-fix'] and 'bringin' not in result['stage']['3-look']
    assert not any((run / n).exists() for n in ('second.json', 'omissions', 's/set_bringin', 's/simrun_bringin'))
    subprocess.run([sys.executable, code / 'redo.py', run, '--from', '4-shots', '--dry'], check=True)
    assert snapshot(run, code) == result and not list(run.glob('redo-*'))
    prompts = {p.name: (p / 'PROMPT.md').read_bytes() for p in (run / 's').iterdir() if (p / 'PROMPT.md').is_file()}
    subprocess.run([sys.executable, code / 'redo.py', run, '--from', '4-shots'], check=True)
    kept, = run.glob('redo-*')
    assert not (kept / 'decision.json').exists() and not (kept / 'CHANGES.json').exists()
    assert (kept / 'stage/.4-shots.input').exists() and not (run / 'stage/.4-shots.input').exists()
    assert set(p.name for p in (run / 'stage').glob('*.json')) == {'1-lead.json', '2-build.json', '3-look.json'}
    result['redo'] = snapshot(run, code)
    return result, prompts


with tempfile.TemporaryDirectory() as name:
    root = Path(name)
    a, prompts = sample(root / 'one', tree)
    assert len(prompts) > 40 and len(a['files']['frames']) == 24
    if os.environ.get('DOORS_BEFORE'):
        other = Path(os.environ['DOORS_BEFORE']).resolve()
    else:
        # The scheduler on its own. Any call to a new command now fails.
        other = root / 'without'
        shutil.copytree(tree, other, ignore=shutil.ignore_patterns('.git', '__pycache__', 'tests'))
        for name in ('bringin.py', 'drivers/relock.py'):
            (other / name).unlink(missing_ok=True)       # a tree that holds only some of these commands is compared the same way
        (other / 'drivers' / 'second.py').write_text('')
    b, again = sample(root / 'two', tree)
    _revise.tree = other
    c, old = sample(root / 'old', other)
    assert prompts == again == old
    noise = differ(a, b)
    # Questions can hash a mounted run path or a file with times (the farm plan).
    assert all(k[-1] not in ('cmd', 'kind', 'ngpu') for k in noise)
    assert all('prompts' not in k for k in noise)
    extra = beyond(a, c, noise)
    assert not extra, extra[:10]
    print('Matched', other, 'on', len(prompts), 'byte-equal prompts, tasks, records, frames and shot redo')
    print('doors_off ok')
