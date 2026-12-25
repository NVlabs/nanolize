# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""All packages marked. One survivor, no survivor, and identical evidence. None needs a judge."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def task_done(name, task, work, role):
    if name == 'lead':
        path = work / 'out/contracts.json'
        con = json.loads(path.read_text())
        con['shots'][1]['targets'] = [dict(part='CC_top', risk='other', moving=True)]
        path.write_text(json.dumps(con))
    if name == 'r2_bb_a':                           # delivered working code after the node's deadline
        task['deadline'] = task['born']
        # Like a node that resets a clock on claim, change the claim too. Only its owner may publish.
        claim, = (Path(task['dir']).parents[1] / 'q/run').glob('*_' + name + '.json@*')
        claim.write_text(json.dumps(task))
    if name == 'r2_bb_c':
        (work / 'out/region_bb.py').write_text('def build(:')
    if name == 'r2_cc_a':
        return 124
    if name == 'r2set_cc_b':
        (work / 'out/strips/S2.jpg').unlink()
    if name == 'r2set_cc_c':                       # the guard compares only middle frames
        for path in (work / 'out/views').glob('S*.json'):
            view = json.loads(path.read_text())
            for row in (view['visible']['by_package']['CC'], view['packages']['CC']):
                row.update(pieces_ge_64px=0, pixel_share=0)
            path.write_text(json.dumps(view))


if __name__ == '__main__':
    from _revise import tree, rj, tasks
    cfg = dict(hard_versions=3, fable=True, pilots='off', plan_review='off', shot_cands=1,
               surface=0, motion=0, look_pass=False, qc=False, control_share=0)
    env = dict(os.environ, CASE='identical', CONFIG=json.dumps(cfg), PLUG=str(Path(__file__).resolve()))
    env.pop('KILL', None)
    with tempfile.TemporaryDirectory(prefix='versions-fallback-') as tmp:
        run = Path(tmp) / 'run'
        p = subprocess.run([sys.executable, '-Bu', str(tree / 'tests/more/_scene.py'), str(tree), str(run)],
                           env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
        assert p.returncode == 0, p.stdout[-3000:]
        sh = rj(run / 'stage/4-shots.json')
        assert sh['accepted'] == dict(AA='r2_aa_a', BB='r2_bb_b'), sh['accepted']
        assert not [n for n in tasks(run) if n.startswith('hj_') or n in ('r2set', 'r2set_bb_a', 'r2set_bb_c', 'r2set_cc_a')]
        assert {pid: v['outcome'] for pid, v in sh['versions'].items()} == dict(AA='identical', BB='only_version', CC='no_version')
        for pid, rows in sh['round2'].items():
            for tag, row in rows.items():
                job = rj(run / 'tasks' / (row['session'] + '.json'))
                assert row['model'] == job['kind'] == ('claude' if tag == 'b' else 'codex')
                assert job['minutes'] == cfg.get('r2_min', 16)
        bb, cc = sh['round2']['BB'], sh['round2']['CC']
        assert bb['a']['rc'] == 0 and bb['a']['end'] > bb['a']['deadline'] and 'after its deadline' in bb['a']['why']
        assert 'invalid region' in bb['c']['why'] and 'timed out' in cc['a']['why']
        assert 'no complete report' in cc['b']['why'] and 'cameras see less' in cc['c']['why']
        for folder in ('set', 'live2'):
            assert (run / folder / 'region_cc.py').read_bytes() == (run / 'set_r1/region_cc.py').read_bytes()
        print('Mixed authors. Identical AA kept a, BB kept b alone, CC reverted to round one. No package judges.')
