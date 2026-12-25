# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for the check against real photographs in the fake scene (PLUG of _scene.py). Used by real_*.py only.

When this file is loaded, lib.code_task is wrapped: the first measure task of realcheck.py (zr_ref, zr_m_*) makes the
scene's stand-in for render tasks pass those tasks on to measure() below, which carries them out as a node would (the
read-only folders at their places in the work folder, the task's own command line, the real kit/photostats.py).
task_done() is called when a task of the fake scene has been carried out, before its result is published:
  zr_ix_*     which pictures of the small pack are photographs of what, read from their file names
  zr_KEY_s    what our cuts show: a floor with boxes; the first cut does not pass for a photograph at first sight
  zr_KEY_l*   a line-up: the first two judges pick out ours, the third takes all four for photographs
  zr_KEY_c*   a control (four photographs): the first judge picks B, the others none
  zr_KEY_t*   the tells: three judges, two things that two of them name each, one that one names
With REAL_LEDGER=act in the environment realcheck.py is given a stand-in for the run's ledger of findings (closure.py)
that says it acts: what is added is kept in RUN/ledger_standin.json with the moment it first came.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

import __main__ as scene
import c2vtree  # noqa: E402  (the install root is c2vtree.ROOT; lib.py is in one of its folders)
import lib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _real import sorted_as  # noqa: E402

TREE = c2vtree.ROOT
# Every Codex seat of the check takes a prepared home of the judges' pool, and its seats leave the last twenty to the
# seats that count (lib.judge, advisory). The fake scene prepares 280 and uses most of them itself: a new run gets
# 500 more here (a scene of this size with the check takes about 265, and one test makes stages 4 to 5b twice), as a
# production scene with the check on must be given more (mkrun.py --med).
if not (scene.run / 'homes').exists():
    for i in range(500):
        (scene.run / 'homes' / 'med' / ('r%03d' % i)).mkdir(parents=True)
WALL = dict(where='centre', on='the wall behind the boxes', what='one flat colour from end to end, no patch lighter or darker than the next', ref='REF1',
            instead='REF1, left: the wall is stained, with patches of other paint', kind='surface')
FLOOR = dict(where='bottom', on='the floor under the boxes', what='the boxes do not darken the floor they stand on', ref='REF2',
             instead='REF2, bottom: a dark line where each thing meets the floor', kind='light')
EDGES = dict(where='top', on='the edges of the boxes', what='every edge is a straight line without thickness', ref='none',
             instead='edges worn round, chipped at the corners', kind='geometry')
TELLS = [dict(tells=[WALL, FLOOR], passes='no'), dict(tells=[WALL, EDGES], passes='no'), dict(tells=[FLOOR], passes='almost')]


def read(p):
    return json.loads(Path(p).read_text())


def write(p, obj):
    Path(p).write_text(json.dumps(obj))


def measure(name, out):
    t, w, made = lib.C.SUB[name], out.parent, []
    for spec in t.get('ro') or []:
        src, _, rel = spec.partition(':')
        if not (w / rel).exists():
            (w / rel).symlink_to(src)
            made.append(w / rel)
    cmd = (t['cmd'].replace('cd ~/work', 'cd ' + shlex.quote(str(w))).replace('~/blender/4.5/python/bin/python3.11', shlex.quote(sys.executable) + ' -B')
           .replace('~/kit/', str(TREE / 'kit') + '/'))
    subprocess.run(['bash', '-c', cmd], env=dict(os.environ, FFMPEG=lib.FF, OPENBLAS_NUM_THREADS='1'), timeout=600)
    for p in made:
        p.unlink()


class Ledger:
    """What realcheck.py calls of closure.py (mode, add), kept in a file of the run."""
    file = scene.run / 'ledger_standin.json'

    def mode(self, cfg):
        return os.environ['REAL_LEDGER']

    def change(self, fid, **new):
        rows = read(self.file) if self.file.exists() else {}
        rows.setdefault(fid, dict(id=fid, state='open', by=None, why=None, first=time.time())).update(new)
        write(self.file, rows)

    def add(self, run, source, shot, key, text, level='report', frames=None, version=None, **more):
        self.change('%s:%s:%s' % (source, shot, key), source=source, shot=shot, text=text, level=level, frames=frames, version=version, **more)


if os.environ.get('REAL_LEDGER'):
    import realcheck
    realcheck.closure = Ledger()

_code_task = lib.code_task


def code_task(name, files, cmd, **kw):
    if name.startswith('zr_') and not getattr(scene, 'real_measure', False):
        inner, scene.real_measure = scene.command, True
        scene.command = lambda n, out: measure(n, out) if n.startswith('zr_') else inner(n, out)
    return _code_task(name, files, cmd, **kw)


lib.code_task = code_task


def task_done(name, t, w, role):
    run = lib.C.RUN
    seat = re.fullmatch(r'zr_(.+)_([lct])(\d)(\d)', name)
    if name.startswith('zr_ix_'):
        names = next(b['names'] for b in read(run / 'real/index/plan.json')['batches'] if b['name'] == name)
        write(w / 'answer.json', dict(pictures=[sorted_as(i, n) for i, n in enumerate(names)]))
    elif name.startswith('zr_') and name.endswith('_s'):
        n = len(list(w.glob('P*.jpg')))
        write(w / 'answer.json', dict(pictures=[dict(name='P%d' % (i + 1), camera='no' if i == 0 else 'yes', kinds=['floor', 'box'], boxes=[]) for i in range(n)]))
    elif seat:
        key, kind, j = seat[1], seat[2], int(seat[4])
        drawn = read(run / 'real' / ('set' if key.startswith('look_') else 'shots') / key / 'tasks.json')
        task = next(x for x in drawn['tasks'] if x['name'] == name)
        group = next(g for g in drawn['groups'] if g['crop'] == task['crop'])
        if kind == 'l':
            write(w / 'answer.json', dict(pick=group['ours'] if j < 2 else 'none', sure='fairly', seen='the wall is one flat colour'))
        elif kind == 'c':
            write(w / 'answer.json', dict(pick='B' if j == 0 else 'none', sure='guess', seen='B is the cleanest of the four'))
        else:
            write(w / 'answer.json', TELLS[j % 3])
