# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Replace only the GPU preview of a stand-in lock. Use the real temporal check and receipts."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import numpy as np

import c2vtree  # noqa: E402  (the install root is c2vtree.ROOT; lib.py is in one of its folders)
import lib
import evidence
tree = c2vtree.ROOT
sys.path.insert(0, str(tree / 'kit'))
import reel
import telemetry

if os.environ.get('REVISE_PLUG'):
    import _revise_plug


def preview(name, task, w):
    cmd = task['cmd']
    spec = json.loads(shlex.split(cmd.split(' -- ')[1])[0])
    sid, n = spec['shot'], spec['frames']
    source = Path(task['ro'][0].split(':')[0]) / ('scene_' + sid.lower() + '.blend')
    assert 'src/' + source.name in cmd
    dest = w / 'out/time'
    (dest / 'frames').mkdir(parents=True)
    frames = list(range(1, n + 1))
    mid = max(3, min(n - 2, spec['center']))
    pair = list(range(mid - 2, mid + 3))
    paths, stops = {}, {}
    for f in frames:
        # Two halves of a wall. The light should come on at f5. An unwanted pulse at f7 affects
        # both halves equally. Only candidate a is late, by two frames.
        dim = 80 + int(name.endswith('b'))
        rgb = np.full((72, 128, 3), dim, np.uint8)
        if sid == 'S1' and f >= (7 if name in ('time_S1a', 'time_lk_S1_dim') else 5):
            rgb[:, :64] = 160
        pulse = sid == 'S1' and f == 7 and name in ('time_S1a', 'time_S1b')
        if pulse:
            rgb += 45
        stops[f] = float(pulse)
        paths[f] = dest / 'frames' / ('f%04d.png' % f)
        telemetry.write_png(paths[f], rgb)
    size = reel.make_sheet(dest / 'pair.png', [paths[f] for f in pair] * 2, pair * 2, [128, 72], len(pair), lib.FF)
    lib.write_json(dest / 'preview.json', dict(shot=sid, length=n, fps=24, samples=8, size=[128, 72],
                   frames=frames, exposure=stops, pair_size=size, pair=pair,
                   sha256={'pair.png': evidence.digest(dest / 'pair.png')}, source_sha256=evidence.digest(source),
                   provisional=spec.get('provisional', False), shutter=0, camera=None, look_id=None, limitations=['stand-in']))


def task_done(name, task, w, role):
    if os.environ.get('REVISE_PLUG'):
        _revise_plug.task_done(name, task, w, role)
    if '--keep-blends' in task.get('cmd', ''):
        for s in lib.read_json(w / 'out/contracts.json')['shots']:
            path = w / 'out' / ('scene_%s.blend' % s['id'].lower())
            if not path.exists():
                path.write_bytes(name.encode().ljust(2000, b'x'))
    if not name.startswith('time_'):
        return
    if name == 'time_farm':
        (w / 'frames').symlink_to(task['ro'][0].split(':')[0])
        mode = 'farm'
    else:
        preview(name, task, w)
        mode = 'preview'
    assert 'timeaudit.py ' + mode in task['cmd']
    subprocess.run([sys.executable, '-B', str(tree / 'kit/timeaudit.py'), mode], cwd=w, timeout=60, check=True)
