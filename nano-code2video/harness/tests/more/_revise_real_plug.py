# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Plug of _scene.py for _revise_real.py: the notes and the judges' answers as _revise_plug.py gives them, and the
locks and finishes carried out for real: the task's own command line, with Blender on the CPU of this node, in
the place of the stand-in's files. Sessions, judges and the farm stay stand-ins.

REAL = {json}: threads (for Blender), samples (the lock's cap on the samples of its renders), log (a file that gets
one line per real task)."""
import json
import os
import re
import runpy
import subprocess
import sys
import time
from pathlib import Path

base = runpy.run_path(str(Path(__file__).with_name('_revise_plug.py')))
REAL = json.loads(os.environ.get('REAL') or '{}')
HOME = Path.home()


def real(name, task, work):
    out = work / 'out'
    aside = work / 'standin'
    aside.mkdir(exist_ok=True)
    for p in list(out.glob('scene_*.blend')) + list(out.glob('*.blend.json')) + [out / n for n in ('check', 'preview', 'views', 'strips', 'setstats.json')]:
        if p.exists():
            p.rename(aside / p.name)
    home = Path(task['dir']) / ('real-home-' + work.name)
    home.mkdir()
    (home / 'work').symlink_to(work)
    for k in ('kit', 'blender', 'bin', 'assets', '.cache'):
        if (HOME / k).exists():
            (home / k).symlink_to(HOME / k)
    for ro in task.get('ro') or []:
        path, rel = ro.rsplit(':', 1)
        if not (work / rel).exists():
            (work / rel).symlink_to(path)
    cmd = task['cmd'].replace(' -t 8 ', ' -t %d ' % int(REAL.get('threads', 16)))
    cmd = re.sub(r'(\d+ \d+ (?:wide|medium|close)) >>', r'\1 %d >>' % int(REAL.get('samples', 16)), cmd)
    t0 = time.time()
    p = subprocess.run(['bash', '-c', cmd], env=dict(os.environ, HOME=str(home), PATH='%s:%s' % (HOME / 'blender', os.environ['PATH'])),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=3600)
    line = dict(task=name, rc=p.returncode, seconds=round(time.time() - t0, 1), files=sorted(x.name for x in out.iterdir())[:60])
    if p.returncode:
        line['tail'] = (p.stdout[-600:] + ''.join(x.read_text(errors='replace')[-1500:] for x in out.glob('*.log')))[-2500:]
    if REAL.get('log'):
        with open(REAL['log'], 'a') as f:
            f.write(json.dumps(line) + '\n')
    print('REAL', json.dumps(line)[:400], flush=True)


def task_done(name, task, work, role):
    work = Path(work)
    if task.get('kind') == 'cmd' and name.startswith(('lock_', 'lk_')):
        real(name, task, work)
        return                                       # its report is what Blender wrote: nothing of the stand-in's is laid over it
    base['task_done'](name, task, work, role)
