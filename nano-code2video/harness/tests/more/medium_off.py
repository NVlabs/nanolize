# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Compare a whole stand-in film with an omitted switch, explicit false and a tree without the package.
MEDIUM_BASE_TREE may name the unmodified checkout, to compare against that exact version too.
"""
import os
import re
import shutil
import tempfile
from pathlib import Path

from _revise import SMALL, beyond, differ, leaves, scene, snapshot, tree


def make(base, tag, src, **cfg):
    run = base / tag
    rc, out = scene(run, dict(SMALL, **cfg), by=src)
    assert rc == 0 and (run / 'stage/7-film.json').is_file(), out[-2500:]
    assert not (run / 'medium').exists() and not (run / 'bakes').exists()
    a = snapshot(run, src)
    assert not any(name.startswith('medium_') for name in a['tasks'])
    assert not any('medium.md' in text or 'Baked media' in text for text in a['prompts'].values())
    assert 'medium' not in a['files']['hand/contracts.json']
    assert 'medium' not in a['stage']['1-lead']['note']
    a['files']['config'].pop('medium', None)
    return a


with tempfile.TemporaryDirectory() as temp:
    base = Path(temp)
    bare = base / 'without'
    shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    shutil.rmtree(bare / 'kit/medium')
    for p in [bare / 'kit/cards/medium.md', bare / 'judge/MEDIUM.md', *bare.glob('judge/medium_*.json')]:
        p.unlink()
    p = bare / 'SCENE.md'
    p.write_text(re.sub(r'<!--MEDIUM-->\n.*?<!--/MEDIUM-->\n', '', p.read_text(), flags=re.S))
    a = make(base, 'one', tree)
    b = make(base, 'two', tree)
    noise = differ(a, b)
    count = len(dict(leaves(a)))
    assert len(noise) < count / 5 and len(a['tasks']) > 40
    assert not any(k[0] == 'prompts' or k[-1] in ('cmd', 'kind', 'ngpu') for k in noise)
    cases = [('disabled', tree, dict(medium=False)), ('bare', bare, {})]
    if os.environ.get('MEDIUM_BASE_TREE'):
        cases.append(('original', Path(os.environ['MEDIUM_BASE_TREE']), {}))
    for tag, src, cfg in cases:
        c = make(base, tag, src, **cfg)
        assert a['prompts'] == c['prompts'] and set(a['tasks']) == set(c['tasks'])
        extra = beyond(a, c, noise)
        assert not extra, (tag, extra[:8])
        print(tag, len(a['tasks']), 'tasks,', len(a['prompts']), 'prompts,', count, 'values match')
