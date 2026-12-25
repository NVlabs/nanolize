# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for the sound that is made after the picture, in the fake scene (PLUG of _scene.py). Used by sound_*.py.

The two code tasks of the late sound are carried out for real, the way the sandbox of a node would: `sndgen_*` runs
the handed-in program twice with kit/soundcheck.py, `sndchk_*` measures what it wrote, read-only, at ~/work/sound.
The sessions themselves are kit/fake.py's (roles soundfollow and soundfix; PILOT_FAKE_SOUND asks it for a fault).

SOUND_PLUG={json} asks for more:
  "hold": ["sndf_a"]       tasks whose names start so are handed out and never carried out (a session that hangs)
  "drop": ["sndf_b"]       sessions whose names start so hand in nothing
  "edit": "stem"           between the two code tasks one sample of the first track is changed
  "judge": {"1": {"pick": "b1", "repair": ["..."]}, "2": {"pick": "b1"}}
                           what the judge seats of a round answer: the take they pick (the seat sees it under a
                           number of its own) and, where given, their notes
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import c2vtree  # noqa: E402  (the install root is c2vtree.ROOT; lib.py is in one of its folders)
import lib
from _sound import flip

TREE = c2vtree.ROOT
OPT = json.loads(os.environ.get('SOUND_PLUG') or '{}')
_submit = lib.submit


def submit(name, d, *a, **kw):
    """lib.submit; a task that is to hang leaves the queue again before anybody takes it."""
    t = _submit(name, d, *a, **kw)
    if any(name.startswith(h) for h in OPT.get('hold', [])):
        for pre in ('g_', 'c_'):
            p = lib.C.Q / 'todo' / (pre + name + '.json')
            if p.exists():
                (lib.C.RUN / 'held').mkdir(exist_ok=True)
                os.rename(p, lib.C.RUN / 'held' / p.name)
    return t


lib.submit = submit                                 # _scene.py takes its `submit` after this file was read


def home_of(w):
    """A home as the sandbox gives it: ~/work, ~/kit and the Blender Python under its usual path."""
    home = Path(tempfile.mkdtemp(prefix='soundhome-'))
    (home / 'work').symlink_to(w)
    (home / 'kit').symlink_to(TREE / 'kit')
    py = home / 'blender/4.5/python/bin/python3.11'
    py.parent.mkdir(parents=True)
    py.write_text('#!/bin/bash\nexec %s "$@"\n' % sys.executable)
    py.chmod(0o755)
    return home


def judge_answer(name, w):
    """A judge seat of the late sound answers what the test asks for (the stand-in picks its first candidate)."""
    want = (OPT.get('judge') or {}).get(name[4:5])
    seat = lib.read_json(lib.C.RUN / 'soundlane' / 'seats' / (name + '.json'))
    if not want or not seat:
        return
    a = lib.read_json(w / 'answer.json')
    a['pick'] = seat['order'].index(want['pick']) + 1 if want.get('pick') in seat['order'] else 3
    if 'repair' in want:
        a['repair'] = list(want['repair'])
    (w / 'answer.json').write_text(json.dumps(a))


def task_done(name, t, w, role):
    out = w / 'out'
    if name.startswith('sndj'):
        judge_answer(name, w)
    if any(name.startswith(h) for h in OPT.get('drop', [])):
        for p in out.glob('*.py'):
            p.unlink()
    if not name.startswith(('sndgen_', 'sndchk_')):
        return
    for p in list(out.iterdir()):                   # what _scene.py left there in the place of a render task
        if p.suffix != '.py' or name.startswith('sndchk_'):
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    links = []
    for spec in t.get('ro') or []:                  # the read-only views of the task
        src, rel = spec.rsplit(':', 1)
        (w / rel).symlink_to(src)
        links.append(w / rel)
        if OPT.get('edit') == 'stem':
            flip(sorted((Path(src) / 'stems').glob('*.wav'))[0])
    home = home_of(w)
    r = subprocess.run(['bash', '-c', t['cmd']], env=dict(os.environ, HOME=str(home)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    print('sound plug:', name, 'ended with', r.returncode, r.stdout[-300:], flush=True)
    for p in links:
        p.unlink()
    shutil.rmtree(home)
