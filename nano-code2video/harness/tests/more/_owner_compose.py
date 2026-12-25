# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Helpers of the tests of `compose` and `owner_rounds` together (owner_compose.py) and of each alone
(owner_alone.py, compose_alone.py)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _revise import SMALL, beyond, differ, here, rj, sha, snapshot, text, tree

PLUG = here / '_owner_compose_plug.py'
QUIET = dict(SMALL, pilots='off', plan_review='off')


def scene(run, cfg, play=None, source=tree, timeout=700):
    """One whole stand-in scene by the scheduler and driver of `source`, with the stand-ins of this tree's plug."""
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(cfg), PLUG=str(PLUG))
    for k in ('KILL', 'OWNER_COMPOSE', 'OWNER_PLAY'):
        env.pop(k, None)
    if play:
        env['OWNER_COMPOSE'] = play
    p = subprocess.run([sys.executable, '-Bu', str(Path(source) / 'tests/more/_scene.py'), str(source), str(run)], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    return p.returncode, p.stdout


def whole(run, source):
    """Everything a run wrote that is compared: its tasks, prompts, inputs and stage records (_revise.snapshot),
    every prompt byte for byte, and the records of the owner stage, of compose and the ledger."""
    snap = snapshot(run, source)
    snap['prompt_bytes'] = {p.parent.name: sha(p) for p in sorted((run / 's').glob('*/PROMPT.md'))}
    records = sorted(run.glob('owner/*.json')) + sorted(run.glob('compose/**/*.json')) + [run / 'findings.json']
    snap['records'] = {str(p.relative_to(run)): json.loads(text(p.read_text(), run, source)) for p in records if p.is_file()}
    return snap


def alone(label, cfg, check):
    """A scene with one of the two switches, twice by this tree and once by the tree it was cut from, when the job
    shows that tree at ~/work/master (BOX_RO="<that tree>:master" before sbatch): nothing may differ beyond what
    differs between two runs of one tree. check(run, snap): what this switch must have done in every run."""
    base = Path.home() / 'work' / 'master'
    with tempfile.TemporaryDirectory(prefix=label + '-') as tmp:
        run = Path(tmp) / 'run'                     # one path for every run: a question can hold a mount

        def make(source):
            if run.exists():
                shutil.rmtree(run)
            rc, log = scene(run, cfg, source=source, timeout=420)
            assert rc == 0 and (run / 'stop.flag').exists(), (label, str(source), log[-3000:])
            snap = whole(run, source)
            check(run, snap)
            return snap

        a, b = make(tree), make(tree)
        noise = differ(a, b)
        assert not [k for k in noise if k[0] in ('prompts', 'prompt_bytes') or k[-1] in ('kind', 'cmd', 'ngpu', 'minutes')], sorted(noise)[:10]
        if not (base / 'sched.py').is_file():
            print('%s: no tree to compare with at %s: two runs of this tree agree on %d tasks and %d prompts'
                  % (label, base, len(a['tasks']), len(a['prompt_bytes'])))
            return
        c = make(base)
        assert a['tasks'].keys() == c['tasks'].keys(), (label, sorted(a['tasks'].keys() ^ c['tasks'].keys()))
        assert a['prompt_bytes'] == c['prompt_bytes'], (label, [n for n in a['prompt_bytes'] if a['prompt_bytes'][n] != c['prompt_bytes'].get(n)])
        assert a['records'].keys() == c['records'].keys(), (label, sorted(a['records'].keys() ^ c['records'].keys()))
        extra = beyond(a, c, noise)
        assert not extra, (label, extra[:12])
        print('%s: this tree and the tree at %s agree on %d tasks, %d byte-equal prompts, %d input files, %d stage records and %d other records'
              % (label, base, len(a['tasks']), len(a['prompt_bytes']), len(a['files']), len(a['stage']), len(a['records'])))
