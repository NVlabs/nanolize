# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-ins for a scene whose motion comes from data, in the fake scene (PLUG of _scene.py). Used by data_scene.py.

task_done() is called when a task of the fake scene has been carried out, before its result is published:
  lead, solo      the driver has cut the stand-in contract to two shots of 12 frames (for a solo session this file
                  does it): the first program is run again, so that its data is the data of the contract handed in
  simrun_*        the scheduler's own run of a program is carried out for real: the task's command line, with the
                  kit of the tree (plain Python and numpy; no Blender)
  lock_*          the lock's report gets what kit/shotcheck.py adds for a data-led scene (the three rules and the
                  version of the data the file was built from); the Blender side is tested in data_lock.py
  lk_*            the finish's report gets what kit/lookpass.py adds
Nothing is done in a run whose config has no `data`.
DATA_CASE (environment, words separated by spaces) asks for faults:
  a_clock         the program of sim_a depends on the clock: two runs give different bytes
  a_stale         sim_a hands in other data than its program gives
  a_none          sim_a hands in no program
  a_provisional   sim_a hands in the lead's program unchanged
  b_bad           the program of sim_b raises
  lead_clock      the lead's own program depends on the clock (the fallback cannot be made again)
  lead_nodata     the first lead hands in a contract with the block but no data (the second lead is asked)
  S1a_match       the lock of version S1a finds a bound curve that is not the data
  S1b_pin         the lock of version S1b says it was built from another version of the data
  dim_moved       the finish `dim` of every shot moved something the data drives
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import c2vtree  # noqa: E402  (the install root is c2vtree.ROOT; lib.py is in one of its folders)
import lib
import simlane

TREE = c2vtree.ROOT
CASE = (os.environ.get('DATA_CASE') or '').split()
CLOCK = 'import time\nA0 = A0 + (time.time() % 1) * 1e-3          # (a fault put in by the test: the clock)\n'


def read(p):
    return json.loads(Path(p).read_text())


def write(p, obj):
    Path(p).write_text(json.dumps(obj))


def program(w):
    """Run out/simulate.py the way its author would: from the folder above out/."""
    p = subprocess.run([sys.executable, '-B', str(w / 'out/simulate.py')], cwd=str(w), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert p.returncode == 0, p.stdout[-2000:]


def faulty(path, text):
    """The same program with a fault put in after its constants."""
    head, tail = path.read_text().split('\n\n\nclass State', 1)
    path.write_text(head + '\n' + text + '\n\nclass State' + tail)


def carry_out(t, w):
    """A code task's own command line, in a home of its own that has the tree's kit and the node's Blender Python."""
    home = w.parent / ('home-' + w.name)
    home.mkdir(exist_ok=True)
    for name, to in (('work', w), ('kit', TREE / 'kit'), ('blender', Path.home() / 'blender')):
        if not (home / name).is_symlink():
            (home / name).symlink_to(to)
    subprocess.run(['bash', '-c', t['cmd']], env=dict(os.environ, HOME=str(home)), cwd=str(w), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def task_done(name, t, w, role):
    out = w / 'out'
    if not lib.cfg('data'):
        return
    if role[0] == 'solo':                              # two shots of 12 frames, as the driver does for a lead
        c = read(out / 'contracts.json')
        c['shots'] = c['shots'][:2]
        for s in c['shots']:
            s['frames'] = 12
        write(out / 'contracts.json', c)
    if role[0] in ('lead', 'solo'):
        if 'lead_clock' in CASE:
            faulty(out / 'simulate.py', CLOCK)
        program(w)
        if 'lead_nodata' in CASE and name == 'lead':
            shutil.rmtree(out / 'data')
    elif role[0] == 'sim':
        tag = role[1]
        if tag == 'a' and 'a_clock' in CASE:
            faulty(out / 'simulate.py', CLOCK)
            program(w)
        if tag == 'a' and 'a_stale' in CASE:           # the data of another program than the one handed in
            faulty(out / 'simulate.py', 'A0 = 0.4\n')
        if tag == 'a' and 'a_none' in CASE:
            (out / 'simulate.py').unlink()
        if tag == 'a' and 'a_provisional' in CASE:
            shutil.copyfile(w.parent / 'inputs/out/simulate.py', out / 'simulate.py')
            program(w)
        if tag == 'b' and 'b_bad' in CASE:
            faulty(out / 'simulate.py', 'raise RuntimeError("the fault the test put in")\n')
    elif name.startswith('simrun_'):
        carry_out(t, w)
    elif name.startswith('lock_'):
        version = name[5:]
        chk = read(out / 'check/check.json')
        rules = dict.fromkeys(simlane.RULES, True)
        rep = dict(pin=simlane.pinmap(out), program='simulate.py', channels={}, why=[], led=True)
        if version + '_match' in CASE:
            rules['data_match_ok'] = False
            rep['why'] = ['channel bob (RIG_bob): its curves are not the data: the largest difference is 530 times the tolerance']
        if version + '_pin' in CASE:
            rep['pin'] = dict(rep['pin'], **{'data/events.jsonl': '0' * 64})
        chk['rules'].update(rules)
        chk['rules_failed'] = sorted(k for k, v in chk['rules'].items() if v is not True)
        chk['data'] = rep
        write(out / 'check/check.json', chk)
    elif name.startswith('lk_'):
        sid, tag = name.split('_')[1:3]
        base = Path(lib.C.SUB[name]['ro'][0].split(':')[0])
        p = out / ('scene_%s.blend.json' % sid.lower())
        rep = read(p)
        rules = dict.fromkeys(simlane.RULES, True)
        if tag + '_moved' in CASE:
            rules['data_match_ok'] = False
        rep['data'] = dict(pin=simlane.pinmap(base), rules=rules, why=[])
        write(p, rep)
