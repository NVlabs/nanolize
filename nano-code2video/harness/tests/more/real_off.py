# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run without `real_check` is the run it was before frames could be checked against real photographs.

The stand-in scene (two shots, three candidates each, a fix, a look pass, plan review and pilots as they are by
default) is made on a CPU with stand-in sessions, each time with the same reference pack given (a copy of the small
pack of tests/data/real, twenty-six pictures):
  one, two   by this tree, without the key. Two runs of one tree differ in times and nothing else; what differs
             between them is measured first, and the other runs may differ from `one` in exactly those places.
  bare       by a copy of this tree from which the package is taken away: realcheck.py, kit/photostats.py, the three
             judge texts with their schemas and the role note are deleted, and every line of sched.py and redo.py
             that names the package is cut out. Those lines stand on their own, so what is left still compiles, and
             a run of it reads and calls nothing of the package.
  off        by this tree with `real_check: "off"` written out.
  report     by this tree with `real_check: "report"`: the checks run beside the scene, and the scene makes the same
             tasks with the same prompts and the same choices; only the stage records gain a key `real`. This run is
             given an index (`real_index`) that calls twelve of the pictures photographs: nobody is asked which
             pictures are photographs, and the measure, which needs sixteen, says so once and is left out.
Compared are the task list, every task as it was handed out (kind, clock, command, files, the whole prompt), the
stage records, the farm plan, the frames and the record files; the choices of the scene are compared outright.
A run without the key has no task of the check, no folder RUN/real, no table, no key `real` in a stage record, no
word of the check in any prompt or input file, no extra read-only folder and no line of the check in its log.

When the job shows the install this tree was cut from at ~/work/master (BOX_RO="<install>:master" before
tools/job.sh tests/ck.sh), the same scene is made by that install's own scheduler and driver and compared the same way.
"""
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path

from _revise import tree, here, root, rj, snapshot, leaves, differ, beyond
import _real as R
import c2vtree  # noqa: E402

base = root('real_off')
pack = base / 'pack'
shutil.copytree(R.PACK, pack)
OURS = ('checks/realcheck.py', 'kit/photostats.py', 'judge/LINEUP.md', 'judge/lineup_schema.json', 'judge/TELLS.md', 'judge/tells_schema.json', 'judge/REALINDEX.md',
        'judge/realindex_schema.json', 'roles/REALCHECK.md')
HOOK = re.compile(r'\bREAL\.[a-z_]+\(|\brealcheck\b')
# one statement of the package on a line of its own: the import, the object, a call, a call whose answer is kept
ALONE = re.compile(r'\s*(import realcheck  # noqa: E402|(REAL = realcheck\.Real\(globals\(\)\)|[a-z_, ]+ [+]?= REAL\.[a-z_]+\(.*\)|res\.update\(REAL\.[a-z_]+\(.*\)\)|REAL\.[a-z_]+\(.*\))\s*(#.*)?)')

# the tree without the package: its files deleted, its lines cut out of the two shared programs
bare = base / 'tree-without'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
for rel in OURS:
    assert (bare / rel).is_file(), rel
    (bare / rel).unlink()
cut = {}
for rel in ('sched.py', 'redo.py'):
    lines = (bare / rel).read_text().split('\n')
    cut[rel] = [x for x in lines if HOOK.search(x)]
    (bare / rel).write_text('\n'.join(x for x in lines if not HOOK.search(x)))
    py_compile.compile(str(bare / rel), cfile=str(base / (rel + 'c')), doraise=True)
code = [x for x in cut['sched.py'] if not x.lstrip().startswith('#')]
assert len(code) == 16 and len(cut['sched.py']) == 17 and len(cut['redo.py']) == 1, (len(code), cut)
# (each of those lines is one statement of the package and nothing else: no line of another package goes with it)
assert all(ALONE.fullmatch(x) for x in code), [x for x in code if not ALONE.fullmatch(x)]
left = [rel for rel in ('sched.py', 'redo.py', 'lib.py', 'agent.py', 'evidence.py', 'ask.py') if 'realcheck' in c2vtree.find(rel, bare).read_text() or 'photostats' in c2vtree.find(rel, bare).read_text()]
assert not left, 'the package is named outside its own lines: %s' % left


def make(t, name, config=None, plug=False):
    run = base / name
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(dict(config or {}, ref=str(pack))))
    for k in ('KILL', 'PLUG'):
        env.pop(k, None)
    if plug:
        env['PLUG'] = str(here / '_real_scene.py')
    p = subprocess.run([sys.executable, '-Bu', str(t / 'tests/more/_scene.py'), str(t), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), (name, p.stdout[-3000:])
    return run


def untouched(run, name):
    """Nothing of the check in a run that does not ask for it."""
    assert not (run / 'real').exists() and not (run / 'reports' / 'real.json').exists(), name
    assert not [p.name for p in (run / 'tasks').glob('zr_*')] and not [p.name for p in (run / 's').glob('zr_*')], name
    for p in (run / 'stage').glob('*.json'):
        assert 'real' not in rj(p), (name, p.name)
    for p in (run / 'tasks').glob('*.json'):
        assert 'realcheck' not in p.read_text(), (name, p.name)
    words = re.compile(r'realcheck|photostats|against real photographs', re.I)
    for d in (run / 's').iterdir():
        for f in [d / 'PROMPT.md'] + sorted((d / 'inputs').rglob('*') if (d / 'inputs').is_dir() else []):
            if f.is_file() and f.suffix.lower() in ('.md', '.txt', '.json', '.py', ''):
                found = words.search(f.read_text(errors='replace'))
                assert not found, (name, str(f.relative_to(run)), found.group(0))
    assert 'real check' not in (run / 'sched.log').read_text(), name


one, two, three, four = make(tree, 'one'), make(tree, 'two'), make(bare, 'bare'), make(tree, 'off', dict(real_check='off'))
a, b, c, d = snapshot(one, tree), snapshot(two, tree), snapshot(three, bare), snapshot(four, tree)
noise = differ(a, b)
n = len(dict(leaves(a)))
assert len(a['tasks']) > 60 and len(a['prompts']) > 40 and n > 3000, (len(a['tasks']), len(a['prompts']), n)
assert len(noise) < n / 5, 'two runs of the same tree differ in %d of %d places: nothing can be told from that' % (len(noise), n)
loud = sorted(k for k in noise if k[0] == 'prompts' or k[-1] in ('cmd', 'kind', 'ngpu'))
assert not loud, 'two runs of the same tree differ in what was asked: %s' % loud[:8]
assert a['files']['config']['ref'] == str(pack) and rj(one / 'stage/0-ref.json')['given'] == str(pack), 'the scene was not given the pack'
extra = beyond(a, c, noise)
assert not extra, 'a run without `real_check` differs with and without the package in %d places, the first: %s' % (len(extra), extra[:8])
extra = [k for k in beyond(a, d, noise) if k != ('files', 'config', 'real_check')]
assert not extra, 'a run with `real_check: "off"` differs from a run without the key in %d places, the first: %s' % (len(extra), extra[:8])
assert R.picks(one) == R.picks(two) == R.picks(three) == R.picks(four), 'the choices differ'
runs = [('one', one), ('two', two), ('bare', three), ('off', four)]

# the install this tree was cut from, when the job shows it: the same scene by its scheduler and its own driver
master = Path.home() / 'work' / 'master'
if (master / 'sched.py').is_file():
    assert not c2vtree.has('realcheck.py', master), 'the install at ~/work/master has the package already'
    five = make(master, 'master')
    extra = beyond(a, snapshot(five, master), noise)
    assert not extra, 'a run without `real_check` differs from the same run of the install at %s in %d places, the first: %s' % (master, len(extra), extra[:8])
    assert R.picks(five) == R.picks(one), 'the choices differ from those of the install'
    runs.append(('master', five))
    print('compared with the install at ~/work/master: the same tasks, prompts, records and frames', flush=True)
for name, run in runs:
    untouched(run, name)

# report: the checks run beside the same scene; the run is given its index, with too few photographs for the measure
given = base / 'index.json'
given.write_text(json.dumps(dict(version=1, pictures={p.name: dict(photo=p.name in R.PHOTOS[:12], kinds=R.KINDS.get(p.stem[6:], ['drawing']), boxes=[])
                                                      for p in sorted((pack / 'img').iterdir())})))
six = make(tree, 'report', dict(real_check='report', real_index=str(given)), plug=True)
e = snapshot(six, tree)
seats = R.judges(e['tasks'])
assert len(seats) > 100 and 'zr_ref' in e['tasks'] and (six / 'reports' / 'real.json').is_file(), len(seats)
index, table = rj(six / 'real' / 'index.json'), rj(six / 'reports' / 'real.json')
assert (index['source'], index['asked'], index['given']) == ('pack', 0, str(given)) and sorted(k for k, v in index['pictures'].items() if v['photo']) == R.PHOTOS[:12], index
assert not [k for k in e['tasks'] if k.startswith(('zr_ix_', 'zr_m_'))] and not (six / 'real' / 'pub' / 'REFERENCE.json').exists(), 'the index was asked for, or a frame was measured against twelve photographs'
lines = [x for x in (six / 'sched.log').read_text().splitlines() if '] real check:' in x]
assert sum('12 photographs of the pack are large enough to be measured, fewer than 16: the measure says nothing' in x for x in lines) == 1 and not [x for x in lines if 'left out' in x], lines
assert len(table['checks']) >= 11 and all(o['measure'] is None and o['complete'] and o['rate'] == .667 and set(o['crops'][0]['photographs']) <= set(R.PHOTOS[:12])
                                          for o in table['checks'].values()), sorted(table['checks'])
mine = lambda k: k.startswith('zr_')
assert sorted(k for k in e['tasks'] if not mine(k)) == sorted(a['tasks']), 'a run that reports makes other tasks than a run without the check'
assert {k: v for k, v in e['prompts'].items() if not mine(k)} == a['prompts'], 'a run that reports changes the prompt of a session of the scene'
assert R.picks(six) == R.picks(one), 'a run that reports makes other choices'
for k in ('tasks', 'prompts'):
    e[k] = {name: v for name, v in e[k].items() if not mine(name)}
e['files'] = {k: v for k, v in e['files'].items() if not mine(k.split('/')[0])}
gained = sorted(st for st in e['stage'] if 'real' in e['stage'][st])
assert gained == ['3-look', '4-shots', '5-fix', '5b-look'] and all(e['stage'][st]['real']['mode'] == 'report' for st in gained), gained
for st in gained:
    del e['stage'][st]['real']
extra = [k for k in beyond(a, e, noise) if k not in (('files', 'config', 'real_check'), ('files', 'config', 'real_index'))]
where = sorted({k[:3] for k in extra})
print('report: %d seats of the check beside the scene; apart from them and the key `real` of four stage records the run differs from a run without the check in %d places: %s'
      % (len(seats), len(extra), where[:12]), flush=True)
told = [d.name for d in (six / 's').iterdir() if not mine(d.name) and (d / 'PROMPT.md').exists() and re.search(r'realcheck|real photographs', (d / 'PROMPT.md').read_text(), re.I)]
assert not told and not [p.name for p in (six / 'tasks').glob('*.json') if not mine(p.stem) and ':realcheck' in p.read_text()], told
# what was asked of every session and every render task of the scene, and what the scene made, is the same
asked = ('kind', 'cmd', 'ngpu', 'minutes', 'ro', 'images', 'schema', 'files', 'kit', 'role')
bad = [k for k in extra if k[0] == 'prompts' or (k[0] == 'tasks' and k[2] in asked) or (k[0] == 'files' and (k[1] in ('frames', 'modules', 'farm/plan.json', 'hand/contracts.json',
                                                                                                                 'set/contracts.json') or '/inputs/' in k[1]))]
assert not bad, bad[:8]
print('real_off ok: %d tasks, %d prompts and %d compared values; %d differ between two runs of this tree (times), none more without the package, with the key "off"%s; '
      '16 lines of sched.py and 1 of redo.py are the package' % (len(a['tasks']), len(a['prompts']), n, len(noise), ' or by the install it was cut from' if len(runs) == 5 else ''))
