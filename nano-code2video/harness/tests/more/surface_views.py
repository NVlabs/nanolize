# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The measured set goes to the right builder, with the file named in its prompt."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def task_done(name, task, work, role):
    # Play the render task of a set view. The pictures here only test transport.
    for path in (work / 'out/views').glob('*.json'):
        view = json.loads(path.read_text())
        findings = view['texture_check'] = {k: dict(measured_px=0, reason='too narrow') for k in view['packages']}
        image = 'AA_%s_texture_1.png' % view['shot']
        source = view['packages']['AA']['crops'][0]
        shutil.copyfile(path.parent / source['file'], path.parent / image)
        findings['AA'] = dict(pixels=5100, measured_px=4096, bare_px=0, tiled_px=4096,
                              findings=[dict(kind='tiling', file=image, box=source['box'])])
        view['texels'] = dict(by_package=dict(AA=[dict(material='Oak', status='observed', findings=['magnified'])]))
        path.write_text(json.dumps(view))


if __name__ == '__main__':
    from _revise import tree, root, rj
    import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
    import surfaceview

    run = root('surface_views') / 'run'
    try:
        surfaceview.keys(dict(texel_check=True, assets='off'))
        raise AssertionError('ambiguous grant')
    except ValueError:
        pass
    missing = dict(material='Thread', status='not observed', findings=['no measured size'])
    tip = surfaceview.notes('BB', dict(S1=dict(texels=dict(by_package=dict(BB=[missing])))), dict(texel_check=True))
    assert 'no measured size' in '\n'.join(tip) and 'density not observed' in '\n'.join(tip)
    config = dict(texture_check=True, texel_check=True)
    env = dict(os.environ, PLUG=str(Path(__file__).resolve()), CASE='healthy', KILL='r2_bb_a', CONFIG=json.dumps(config))
    p = subprocess.run([sys.executable, '-Bu', str(tree / 'tests/more/_scene.py'), str(tree), str(run)],
                       env=env, capture_output=True, text=True, timeout=300)
    assert p.returncode == -9 and 'KILL r2_bb_a' in p.stdout, (p.stdout[-1500:], p.stderr[-1500:])
    contract = rj(run / 'hand/contracts.json')
    a, b = run / 's/r2_aa', run / 's/r2_bb_a'
    aa, bb = [(d / 'PROMPT.md').read_text() for d in (a, b)]
    assert contract['texture_check'] and 'sampled 4096 of 5100' in aa
    assert contract['texel_check'] and 'Oak (magnified)' in aa and 'texels.by_package.AA' in aa
    assert 'Oak (magnified)' not in bb and 'density not observed' in bb
    assert 'texture not observed (too narrow)' in bb
    for sid in ('S1', 'S2'):
        name = 'views/AA_%s_texture_1.png' % sid
        assert name in aa and (a / 'inputs' / name).is_file()
        assert name not in bb and not (b / 'inputs' / name).exists()
    assert surfaceview.keys(dict(texture_check='off', texel_check='false')) == {}
    print('The measurement and its crop reached AA, BB received the reason for no measurement.')
