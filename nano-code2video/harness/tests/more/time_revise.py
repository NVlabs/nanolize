# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A revision can add temporal review to a scene delivered without a phase table."""
import json
import os
import signal
import subprocess
import sys

from _revise import tree, here, root, delivered, continued, rj, tasks

base = root('time_revise')
source = delivered(base)
run = base / 'revision'
cfg = continued(run, source, time_preview_min=1)
answers = dict(notes=dict(S1='Lift the light on the left.'), votes={'*': ['after', 'tie']})
assert all('processes' not in s for s in rj(source / 'hand/contracts.json')['shots'])


def start(kill=''):
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_time_plug.py'), CONFIG=json.dumps(cfg),
               REVISE_PLUG=json.dumps(answers), KILL=kill)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=350)
    assert p.returncode == (-signal.SIGKILL if kill else 0), p.stdout[-3000:]


start('before_5-revise')
start()
evidence = rj(run / 'stage/5-revise.json')['shots']['S1']['time']
assert set(evidence) == {'S1dl', 'S1rva'} and all('preview' in r and 'phases' not in r for r in evidence.values())
seats = [n for n in tasks(run) if n.startswith('rja_S1_')]
assert seats and all((run / 's' / n / 'work/LEFT_TIME.png').exists() for n in seats)
assert not any(n.startswith('phases_') for n in tasks(run))
farm = rj(run / 'stage/7-film.json')['time']['shots']
assert [farm[s]['coverage']['observed'] for s in ('S1', 'S2')] == [12, 12]
print('The revision restarted on the same strips and checked the revised and retained farm pictures')
