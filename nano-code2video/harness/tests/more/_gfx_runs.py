# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Shared by the gfx_wire_* tests: fake scenes with the lanes (see _gfx_scene.py) and what they left behind."""
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='gfx_wire-'))
sys.path.insert(0, str(tree))
WHOLE = dict(farm_frames=None)                      # every frame of every shot is rendered, so that the clip is cut
SAYS = 'which of the two masts carries the relay lamp'
INFO = {'form': 'onpicture', 'says': SAYS, 'from': 'director'}
STANDIN_SAYS = 'The lamp on the left mast is the relay'       # what the stand-ins of _gfx_scene.py write


def rd(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Scene:
    def __init__(self, run, res, out, secs):
        self.run, self.res, self.out, self.secs = run, res, out, secs

    def tasks(self):
        return {p.stem for p in (self.run / 'tasks').glob('*.json')}

    def names(self):
        """The task names, with the hash cut off those that are named after their own question (the readers of the
        plan: their text holds the contract, so a contract with a trigger gives the same reader another name)."""
        return {re.sub(r'_[0-9a-f]{8}$', '', n) for n in self.tasks()}

    def task(self, name):
        return rd(self.run / 'tasks' / (name + '.json'))

    def rec(self):
        return rd(self.run / 'lanes' / 'record.json', {}) or {}

    def book(self):
        return {b['name']: b for b in rd(self.run / 'standin.json', []) or []}

    def seq(self):
        """Where the frames of the clip come from, in order."""
        return [os.path.realpath(p) for p in sorted((self.run / 'film' / 'seq').glob('*.png'))]

    def prompt(self, name):
        return (self.run / 's' / name / 'PROMPT.md').read_text()

    def by_role(self, role):
        """The names of the sessions with this role."""
        return sorted(p.parent.parent.name for p in (self.run / 's').glob('*/inputs/ROLE') if p.read_text().split()[:1] == [role])

    def contract(self):
        return rd(self.run / 'hand' / 'contracts.json')


def scene(name, gfx=None, expect=0, kill=None):
    """Run (or start again) the fake scene `name` with what GFX asks. expect: the exit it must have (None: any)."""
    run = root / name
    env = dict(os.environ, CASE='healthy', GFX=json.dumps(gfx or {}))
    env.pop('KILL', None)
    if kill:
        env['KILL'], expect = kill, -signal.SIGKILL
    t0 = time.time()
    p = subprocess.run([sys.executable, '-Bu', str(here / '_gfx_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=800)
    line = [x for x in p.stdout.splitlines() if x.startswith('RESULT ')]
    res = json.loads(line[-1][7:]) if line else {}
    errs = (run / 'standin_errors.txt').read_text() if (run / 'standin_errors.txt').exists() else ''
    assert not errs, 'the stand-ins of %s failed:\n%s\n%s' % (name, errs[-3000:], p.stdout[-1500:])
    if expect is not None:
        assert p.returncode == expect, '%s: exit %s, expected %s\n%s' % (name, p.returncode, expect, p.stdout[-4000:])
    if expect == 0:
        assert res.get('rc') == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), p.stdout[-3000:]
    return Scene(run, res, p.stdout, time.time() - t0)


def twins(names):
    """Control twins of pair seats (lib._control): asked for a small share of the seats, counted in no decision."""
    return {n for n in names if n.endswith('k') and n[:-1] in names}
