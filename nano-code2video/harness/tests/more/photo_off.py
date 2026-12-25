# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The two shots, tasks, prompts as bytes, stage records and farm with the switches absent and off.
Set PHOTO_BASE to an unpacked git archive of base-int to compare to it too."""
import os
from pathlib import Path

from _revise import tree, root, scene, snapshot, differ, beyond

base = root('photo-off')
off = dict(photo_floor='', outcome_notes=False, frame_tiles=False)


def make(t, name, switches):
    run = base / 'run'
    code, output = scene(run, dict(surface=0, motion=0, shot_cands=2, fable=True, **switches), by=t)
    assert not code and (run / 'stage/7-film.json').exists(), output[-3000:]
    got = snapshot(run, t)
    assert not (run / 'photofloor').exists() and not list((run / 's').glob('photo_*'))
    assert not (run / 'tiles').exists()
    assert set(got['tasks']) == set(got['prompts'])
    for n in got['tasks']:
        got['prompts'][n] = (run / 's' / n / 'PROMPT.md').read_bytes()
    for k, v in switches.items():
        assert got['files']['config'].pop(k) == v
    run.rename(base / name)
    return got


a, b = make(tree, 'absent', {}), make(tree, 'again', {})
noise = differ(a, b)
assert not [k for k in noise if k[0] == 'prompts' or k[-1] in ('cmd', 'kind', 'ngpu')]
for t, name, switches in [(tree, 'off', off)] + ([(Path(os.environ['PHOTO_BASE']), 'base', {})] if os.environ.get('PHOTO_BASE') else []):
    c = make(t, name, switches)
    extra = beyond(a, c, noise)
    assert not extra, (name, extra[:20])
    assert a['prompts'] == c['prompts']
    print(name, len(c['tasks']), 'tasks and prompts, no extra differences in records, inputs or frames')
