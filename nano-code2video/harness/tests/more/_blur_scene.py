# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The stand-in scene of _scene.py with two more things a render task can leave.

    python _blur_scene.py TREE RUN            environment: LOSE="task task ...", BLUR=1

_scene.py is run unchanged; only its stand-in for a render task is wrapped.
LOSE   for each task named, the view of the last shot is taken away after the task has written its results, which
       is what a set preview that lost one of its Blender children leaves.
BLUR   every lock reports what kit/shotcheck.py reports for a shot that got the default motion blur: the file has
       it, the time test ran with it, the proof stills are without it.
Everything else (sessions, judges, the farm) is _scene.py's.
"""
import os
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
text = (here / '_scene.py').read_text()
mark = 'lib.submit, lib.write_json = consume, publish'
assert text.count(mark) == 1, 'the stand-in scene changed its last step'
head, tail = text.split(mark)
ns = dict(__name__='__main__', __file__=str(here / '_scene.py'))
exec(compile(head, str(here / '_scene.py'), 'exec'), ns)
lose = set((os.environ.get('LOSE') or '').split())
real = ns['command']


def command(name, out):
    real(name, out)
    if name in lose:
        views = sorted((out / 'views').glob('S[0-9].json'))
        views[-1].rename(views[-1].with_suffix('.lost'))
    if os.environ.get('BLUR') and name.startswith('lock_'):
        lib, state = ns['lib'], dict(shutter=0.5, position='CENTER')
        chk = lib.read_json(out / 'check/check.json')
        chk['shutter'] = dict(why='default', want=0.5, changed=True, before=dict(state, on=False), now=dict(state, on=True), proofs='off', notes={})
        chk['timing']['motion_blur'] = True
        ns['write'](out / 'check/check.json', chk)


ns['command'] = command
exec(compile('\n' * head.count('\n') + mark + tail, str(here / '_scene.py'), 'exec'), ns)
