# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A data-led scene written by one session (mode solo), on a CPU with the stand-in session (_scene.py, _data_scene.py).

1. The session writes the block, the rig, the program and its data. The scheduler runs the program again in a clean
   folder (simrun_solo, no GPU) and uses that run's data; the stage record names the version, the locks carry it and
   the farm is planned from them.
2. A program that does not give its data again: the data the session left stays in use, and the log and the record
   say so."""
import json
import os
import subprocess
import sys

from _revise import tree, here, root, rj

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import gate  # noqa: E402
import lib  # noqa: E402
import simlane  # noqa: E402

base = root('data_solo')


def core(pin):
    """A version without the notes the scheduler adds to the chosen folder."""
    return {k: v for k, v in pin.items() if k != 'data/NOTES.md'}


def scene(name, case='', waits=None):
    run = base / name
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_data_scene.py'), CONFIG=json.dumps(dict(data=True, mode='solo')), DATA_CASE=case)
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=700)
    if waits:
        mark = rj(run / 'blocked.json')
        assert p.returncode == 2 and mark and all(x in mark['reason'] for x in waits), (name, p.returncode, mark, p.stdout[-3000:])
        return run
    assert p.returncode == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists() and not (run / 'failed.flag').exists(), (name, p.stdout[-4000:])
    return run


run = scene('solo')
tasks = sorted(p.stem for p in (run / 'tasks').glob('*.json'))
assert 'solo' in tasks and [n for n in tasks if n.startswith('sim')] == ['simrun_solo'] and 'lock_S1s' in tasks and 'lock_S2s' in tasks, tasks
t = rj(run / 'tasks/simrun_solo.json')
assert t['kind'] == 'cmd' and t['ngpu'] == 0 and 'channels.py run out/simulate.py' in t['cmd'], t
rec = rj(run / 'stage/1-solo.json')
choice, pin = rec['data'], simlane.pinmap(run / 'data/chosen')
assert choice['chosen'] == 'solo' and choice['reproduced'] is True and choice['pin'] == pin and core(pin) == simlane.pinmap(run / 's/simrun_solo/work/out'), choice
assert pin == simlane.pinmap(run / 'hand') == simlane.pinmap(run / 'set') and core(pin) == simlane.pinmap(run / 's/solo/work/out') and simlane.whole(pin)
assert 'data/rig_pivot.json' in pin and 'data/swing_passes.npz' in pin and choice['provisional'] is False, sorted(pin)
assert pin.get('data/NOTES.md') == simlane.sha(run / 's/solo/work/out/SIM_NOTES.md'), 'the notes of the one session travel with its data'
prompt = (run / 's/solo/PROMPT.md').read_text()
assert '**Motion from a simulation.**' in prompt and '"handle": 0}`' in prompt and '`data.md`' in prompt
assert 'whatever the numbers elsewhere in this text say: 2 shots, each of 12 frames, at most 24 frames in all.**' in prompt, 'the role names the lengths this run takes'
assert 'kit_channels' in (run / 's/solo/inputs/out/build.py').read_text() and (run / 's/lock_S1s/inputs/out/build.py').read_text().endswith(simlane.TAIL)
con = rj(run / 'hand/contracts.json')
assert con['data']['program'] == 'simulate.py' and all(s.get('data') is True for s in con['shots']) and len(con['shots']) == 2
for sid, f in rec['final']['shots'].items():
    assert simlane.within(pin, rj(os.path.join(f['dir'], 'check/check.json'))['data']['pin']) and simlane.within(pin, simlane.pinmap(f['dir'])), sid
assert 'data: the program of the solo session gives the same bytes again' in (run / 'sched.log').read_text()
assert (run / 'farm/plan.json').exists() and (run / 'stage/7-film.json').exists()
print('solo: the program of the session was run again by simrun_solo and that data is in hand/, set/ and both locks', flush=True)

run = scene('again', 'lead_clock', waits=['the program of the solo session does not give its data again', '"sim_fallback": true'])
assert not (run / 'data/choice.json').exists() and not (run / 'stage/1-solo.json').exists()
print('solo, a program that depends on the clock: the scene waits: %s' % rj(run / 'blocked.json')['reason'][:160], flush=True)
cfg = dict(rj(run / 'config.json'), sim_fallback=True)
lib.write_json(run / 'config.json', cfg)
(run / 'release.sha256').unlink()
lib.release.pin(run, cfg, 'sched.py')
assert gate.resume(run)
run = scene('again', 'lead_clock')
choice = rj(run / 'stage/1-solo.json')['data']
assert choice['reproduced'] is False and 'different bytes' in choice['lead']['why'] and core(choice['pin']) == simlane.pinmap(run / 's/solo/work/out'), choice
assert simlane.pinmap(run / 'set') == choice['pin'] != simlane.pinmap(run / 's/simrun_solo/work/out')
log = (run / 'sched.log').read_text()
assert 'data: THE PROGRAM OF THE SOLO SESSION DOES NOT GIVE ITS DATA AGAIN' in log and 'The data the session left stays in use' in log
print('solo, told to go on (sim_fallback): the data the session left stays, and the log and the record say so')
print('data_solo ok')
