# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""With owner_rounds omitted or zero, compare two complete scenes made by the stand-ins.
Set OWNER_BEFORE to a checkout from before the change to include its own scheduler and stand-ins."""
import os
import tempfile
from pathlib import Path

from _revise import SMALL, beyond, differ, scene, sha, snapshot, tree


def make(folder, name, source, **settings):
    run = folder / name
    rc, log = scene(run, dict(SMALL, **settings), by=source)
    assert rc == 0 and (run / 'stop.flag').exists(), (name, log[-3000:])
    assert not (run / 'findings.json').exists() and not (run / 'owner').exists(), name
    result = snapshot(run, source)
    assert set(result['stage']) == {'1-lead', '2-build', '3-look', '4-shots', '5-fix', '5b-look', '6-farm', '7-film'}
    assert {'S1fix', 'S2fix'} <= result['tasks'].keys() and len(result['files']['frames']) == 24
    result['prompts'] = {p.parent.name: sha(p) for p in (run / 's').glob('*/PROMPT.md')}
    if settings:
        assert result['files']['config'].pop('owner_rounds') == 0
    return result


def shape(value):
    """Include even an empty list or object added to a record."""
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [shape(v) for v in value]
    return type(value)


with tempfile.TemporaryDirectory(prefix='owner_off-') as temp:
    folder = Path(temp)
    first = make(folder, 'absent', tree)
    # The clock and attempt names differ even between two runs of the same tree.
    repeated = make(folder, 'repeated', tree)
    noise = differ(first, repeated)
    assert not [k for k in noise if k[0] == 'prompts' or k[-1] in ('cmd', 'kind', 'minutes', 'ngpu')]
    runs = [('zero', tree, dict(owner_rounds=0))]
    if os.environ.get('OWNER_BEFORE'):
        runs.append(('before', Path(os.environ['OWNER_BEFORE']).resolve(), {}))
    for name, source, settings in runs:
        other = make(folder, name, source, **settings)
        assert first['prompts'] == other['prompts'], name
        assert shape(first) == shape(other), name
        extra = beyond(first, other, noise)
        assert not extra, (name, extra[:10])
        print('owner_off %s matched the absent key on %d tasks, %d byte-equal prompts, %d stages and 24 frames'
              % (name, len(first['tasks']), len(first['prompts']), len(first['stage'])))
