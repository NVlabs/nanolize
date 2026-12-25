# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""PLUG of _scene.py for sound_again.py: _sound_plug.py, and what AGAIN_CASE (environment) asks for:
  look      a stand-in for the look pass that runs between the farm's close and the film (lookfarm.apply, config
            film_look). As the real one it hands out one CPU task and waits for it with the `wait` the scheduler
            passed. The task ends LOOK_PASS_S seconds later. The sound's author, held back until then (SOUND_PLUG
            hold), hands in just as the pass begins: in time, were anybody looking.
  quiet     the program of the sound's author is a hundred times too quiet (gains 0.008 and 0.006 for 0.8 and 0.6)
  inputs    after the program was run twice and before its result is measured, one event more is written into the
            frozen inputs (RUN/soundlane/in/events.jsonl); the list of their hashes is left as it was
"""
import json
import os
import runpy
import subprocess
import sys
import time
from pathlib import Path

import lib
import lookfarm

here = Path(__file__).resolve().parent
base = runpy.run_path(str(here / '_sound_plug.py'))     # puts its own lib.submit in place (the hold)
CASE = os.environ.get('AGAIN_CASE', '')


def task_done(name, t, w, role):
    p = w / 'out' / 'sound.py'
    if CASE == 'quiet' and name.startswith('sndf_') and p.is_file():
        s = p.read_text()
        assert 'gain=0.8' in s and "'gain': 0.6 / len(kinds)" in s
        p.write_text(s.replace('gain=0.8', 'gain=0.008').replace("'gain': 0.6 / len(kinds)", "'gain': 0.006 / len(kinds)"))
    base['task_done'](name, t, w, role)
    if CASE == 'inputs' and name == 'sndgen_a1':
        with open(lib.C.RUN / 'soundlane' / 'in' / 'events.jsonl', 'a') as f:
            f.write('{"t": 0.4, "kind": "hit", "shot": "S1", "frame": 10, "what": "an event nobody froze", "side": 1.0}\n')
_held, ARGS = lib.submit, {}


def submit(name, d, *a, **kw):
    ARGS[name] = (d, a, dict(kw))
    return _held(name, d, *a, **kw)


lib.submit = submit                                     # _scene.py takes its `submit` after this file was read


def apply(run, farm, cfg, res, task=None, wait=None, log=print, refuse=None):     # (refuse: the small camera's, since its second hand-over)
    run = Path(run)
    if (run / 'look_pass.json').exists():                 # a later start: the pass was made
        return None
    base['OPT']['hold'] = ['lookpass']
    for name, (d, a, kw) in list(ARGS.items()):         # the author hands in now: lib.submit is _scene.py's consumer here
        if name.startswith('sndf_'):
            lib.submit(name, d, *a, **kw)
    t0 = time.time()
    task('lookpass', [], 'true', ngpu=0, minutes=5)       # held: nobody carries it out
    done = lib.C.Q / 'done' / 'lookpass.json'
    rec = dict(name='lookpass', question=lib.C.SUB['lookpass']['question'], rc=0, start=t0, end=t0 + float(os.environ['LOOK_PASS_S']))
    subprocess.Popen([sys.executable, '-c', 'import os, sys, time; time.sleep(float(sys.argv[1])); open(sys.argv[2] + ".tmp", "w").write(sys.argv[3]); '
                      'os.replace(sys.argv[2] + ".tmp", sys.argv[2])', os.environ['LOOK_PASS_S'], str(done), json.dumps(rec)])
    (wait or lib.wait)(['lookpass'])
    (run / 'look_pass.json').write_text(json.dumps(dict(began=t0, ended=time.time(), handed_in=(lib.read_json(lib.C.Q / 'done' / 'sndf_a.json') or {}).get('end'))))
    log('stand-in look pass: %.0f s' % (time.time() - t0))
    return None


if CASE == 'look':
    lookfarm.apply = apply                              # sched.py imports the same module
