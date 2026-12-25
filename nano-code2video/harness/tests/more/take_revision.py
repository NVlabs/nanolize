# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Re-lock a revised shot as its length crosses the long-take threshold in both directions."""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from _revise import delivered, continued, rj, tree

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    src = delivered(root, config=dict(take_from=16))
    plug = root / 'plug.py'
    plug.write_text("""import runpy
from pathlib import Path
import c2vtree
import lib
here = c2vtree.ROOT / 'tests/more'
revision = runpy.run_path(str(here / '_revise_plug.py'))
movie = runpy.run_path(str(here / '_take_plug.py'))
def task_done(*args):
    revision['task_done'](*args)
    movie['task_done'](*args)
    # _scene omits camera_path entirely for short locks. Supply the same camera as the
    # long stand-in, so the actual protected-camera check can compare both endpoints.
    name, task, w, role = args
    if name.startswith('lock_'):
        path = w / 'out/check/check.json'
        check = lib.read_json(path)
        if 'camera_path' not in check:
            check['camera_path'] = [dict(frame=f, location=[0.0, -14.0, 2.0], lens=28.0)
                                    for f in check['as_delivered']['frames']]
            lib.write_json(path, check)
""")
    for n in (20, 12):
        run = root / str(n)
        note = 'stage: motion\nframes: %d\n\nRetiming the rise. Keep the camera fixed.\n' % n
        env = dict(os.environ, PLUG=str(plug), CONFIG=json.dumps(continued(run, src, take_from=16)),
                   REVISE_PLUG=json.dumps(dict(notes=dict(S1=note), votes={'*': ['after', 'tie']})))
        cmd = [sys.executable, '-Bu', tree / 'tests/more/_scene.py', tree, run]
        p = subprocess.run(cmd, env=dict(env, KILL='lock_S1rva'), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=600)
        assert p.returncode == -signal.SIGKILL, p.stdout[-2400:]
        receipts = {file: file.read_bytes() for file in (run / 'q/done').glob('*.json')}
        p = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
        assert p.returncode == 0, p.stdout[-2400:]
        assert receipts and all(file.read_bytes() == data for file, data in receipts.items())
        con = rj(run / 'hand/contracts.json')
        assert con['shots'][0]['frames'] == n and rj(run / 'set/contracts.json') == con
        assert con.get('take') == ({'from': 16} if n == 20 else None), con
        for name, expected in [('S1dl', n == 12), ('S1rva', n == 20)]:
            assert ('reel.py' in rj(run / 'tasks' / ('lock_' + name + '.json'))['cmd']) == expected
        assert (run / 'dailies/reel_S1.mp4').exists() == (n == 20)
        assert 'four frames spread evenly' not in (run / 's/rja_S1_strip_0/PROMPT.md').read_text()
        if n == 12:
            assert (run / 's/S1rva/inputs/proof/reel_sheet.jpg').is_file()
        print('revised length', n, 'ok', flush=True)
        src = run
