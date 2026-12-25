# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A scene whose motion comes from data, through the whole scheduler, on a CPU with stand-in sessions (_scene.py with
the stand-ins of _data_scene.py: the lead of kit/fake.py writes the block, a rig and a first plain version of a
pendulum; the simulation session writes the program with its dynamics; the scheduler's own runs of a program are
carried out for real).

1. To the end, with the default of one simulation session: the session runs beside the builders, its program is run
   again by a code task without a GPU and that run's data is taken; the stage record names the version; every
   session and lock of stage 2 was given the lead's first data, every one after it the chosen data; the build.py of
   the scene binds the data; the prompts, the list of cards and AGENTS.md say the other case of motion; the locks
   and the finishes carry the version and the farm is planned from them.
2. Killed six times and started again: no simulation session and no run of a program is made a second time, the
   same version is chosen, the same shots are elected.
3. redo.py --from 4-shots: the shots are made again with the data that stage 2 chose; --from 6-farm: the farm is
   planned again from the same locks and the same data.
4. The chosen data is changed behind the scheduler's back (hand/, set/, the folder of an elected lock): the scene
   stops and waits with a sentence that says where, and goes on when the bytes are back."""
import json
import os
import re
import signal
import subprocess
import sys
import time

from _revise import tree, here, root, rj, tasks, events

import gate  # noqa: E402
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import simlane  # noqa: E402

base = root('data_scene')
KINDS = dict(lead='LEAD.md', builder='BUILDER.md', round2='R2.md', shot='SHOT.md', fix='FIX.md', integrator='INTEG.md', motion='MOTION.md',
             lighting='LIGHT.md')


def scene(run, config=None, kill=None, case=''):
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_data_scene.py'), CONFIG=json.dumps(dict(data=True, **(config or {}))), DATA_CASE=case)
    env.pop('KILL', None)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=700)
    return p.returncode, p.stdout


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]


def journal(run):
    return {p.stem: rj(p) for p in (run / 'tasks').glob('*.json')}


def picks(run):
    st = lambda n: rj(run / 'stage' / (n + '.json'))
    return dict(look=st('3-look')['winner'], shots={sid: r['winner'] for sid, r in st('4-shots')['shots'].items()},
                fix={sid: f['version'] for sid, f in st('5-fix')['shots'].items()}, finish={sid: v['winner'] for sid, v in st('5b-look')['look'].items()})


def marker(path):
    """A line of the part of a text that only a data-led scene gets."""
    block = re.search(r'<!--DATA-->\n(.*?)<!--/DATA-->', path.read_text(), re.S)[1]
    return next(ln.strip() for ln in block.splitlines() if len(ln.strip()) > 30 and '@' not in ln)


def given(run):
    """{session or code task: the version of the data among the files it was given}, for those that were given data."""
    return {d.name: simlane.pinmap(d / 'inputs/out') for d in sorted((run / 's').iterdir()) if (d / 'inputs/out/data/channels.npz').exists()}


# ---------------------------------------------------------------- 1. to the end
run = base / 'on'
ended(run, *scene(run))
t = journal(run)
data_tasks = sorted(n for n in t if n.startswith('sim'))
assert data_tasks == ['sim_a', 'simrun_a', 'simrun_lead'], data_tasks
assert t['sim_a']['kind'] == 'codex' and t['sim_a']['ngpu'] == 1 and t['sim_a']['minutes'] == 40, t['sim_a']
assert all(t[n]['kind'] == 'cmd' and t[n]['ngpu'] == 0 and 'channels.py run out/simulate.py' in t[n]['cmd'] for n in ('simrun_a', 'simrun_lead'))
assert t['w01']['born'] <= t['sim_a']['born'] <= t['integ']['born'], 'the simulation session runs beside the builders'
lead, build = rj(run / 'stage/1-lead.json'), rj(run / 'stage/2-build.json')
first, choice = lead['note']['data'], build['data']
seed, chosen = simlane.pinmap(run / 'data/seed'), simlane.pinmap(run / 'data/chosen')
assert first['provisional'] is True and first['pin'] == seed and simlane.whole(seed) and len(seed) == 6, first
assert 'data/rig_pivot.json' in seed and 'data/rig_pivot.about.json' in seed, 'the extra file the lead fixed is part of the first version'
core = lambda pin: {k: v for k, v in pin.items() if k != 'data/NOTES.md'}
assert choice == rj(run / 'data/choice.json') and choice['chosen'] == 'sim_a' and choice['provisional'] is False and choice['pin'] == chosen, choice
assert choice['candidates'][0]['ok'] is True and choice['lead']['reproduced'] is True, choice
assert chosen != seed and chosen['data/channels.npz'] != seed['data/channels.npz'] and chosen['simulate.py'] != seed['simulate.py']
assert simlane.pinmap(run / 'hand') == chosen == simlane.pinmap(run / 'set') == simlane.pinned(run)
# what was taken is what the scheduler's own run made, and it is no longer provisional
assert simlane.pinmap(run / 's/simrun_a/work/out') == core(chosen) and rj(run / 'data/chosen/data/META.json')['provisional'] is False
# the extra files travel under the same pin: the one the lead fixed kept its bytes, the simulation's own came along,
# and the notes of the session whose program was taken are in the folder
assert chosen['data/rig_pivot.json'] == seed['data/rig_pivot.json'] and 'data/swing_passes.npz' in chosen and 'data/swing_passes.about.json' in chosen, sorted(chosen)
assert chosen['data/NOTES.md'] == simlane.sha(run / 's/sim_a/work/out/SIM_NOTES.md') and len(chosen) == 9, sorted(chosen)
for name in ('S1a', 'lock_S1a'):
    got = sorted(p.name for p in (run / 's' / name / 'inputs/out/data').iterdir())
    assert got == ['META.json', 'NOTES.md', 'channels.npz', 'events.jsonl', 'rig_pivot.about.json', 'rig_pivot.json', 'swing_passes.about.json',
                   'swing_passes.npz'], (name, got)
assert sorted(p.name for p in (run / 's/w01/inputs/out/data').iterdir()) == ['META.json', 'channels.npz', 'events.jsonl', 'rig_pivot.about.json',
                                                                               'rig_pivot.json'], 'a builder gets the lead\'s first version'

assert rj(run / 'data/seed/data/META.json')['provisional'] is True
ev = events(run, 'data')
assert len(ev) == 1 and ev[0]['chosen'] == 'sim_a' and ev[0]['provisional'] is False and ev[0]['pin'] == chosen, ev
log = (run / 'sched.log').read_text()
assert 'data: the simulation of sim_a is in use from here on' in log and 'NO USABLE SIMULATION' not in log
# who was given which version: stage 2 the lead's first data, everything after it the chosen data
got, end2 = given(run), build['_end']
early, late = sorted(n for n in got if t[n]['born'] < end2), sorted(n for n in got if t[n]['born'] >= end2)
assert {'previs_lead', 'w01', 'w02', 'w03', 'integ', 'sim_a'} <= set(early) and {'S1a', 'S2c', 'lock_S1a', 'S1fix', 'lock_S1fix'} <= set(late), (early, late)
assert all(got[n] == seed for n in early), [n for n in early if got[n] != seed]
assert all(got[n] == chosen for n in late), [n for n in late if got[n] != chosen]
assert not (run / 's/simrun_a/inputs/out/data').exists() and (run / 's/simrun_a/inputs/out/contracts.json').exists(), 'a program is run in a folder without data'
# the build.py of the scene: the kit's, with the binding after it
import camkind  # noqa: E402
with camkind.build(tree / 'kit', False) as plain:      # (a scene without `camera_kind` is handed the kit's script without the camera's sections: camkind.build)
    kit_build = plain.read_text()
mine = kit_build[:-len('main()\n')] + simlane.TAIL
builds = {d.name: (d / 'inputs/out/build.py').read_text() for d in (run / 's').iterdir() if (d / 'inputs/out/build.py').exists()}
assert len(builds) > 20 and all(v == mine for v in builds.values()) and (run / 'hand/build.py').read_text() == mine and 'bind_shot' in simlane.TAIL
# the texts
prompts = {d.name: (d / 'PROMPT.md').read_text() for d in (run / 's').iterdir() if (d / 'PROMPT.md').exists()}
roles = {d.name: (d / 'inputs/ROLE').read_text().split()[0] for d in (run / 's').iterdir() if (d / 'inputs/ROLE').exists()}
seen = set()
for name, kind in roles.items():
    if kind in KINDS:
        assert marker(tree / 'roles' / KINDS[kind]) in prompts[name], (name, kind, marker(tree / 'roles' / KINDS[kind]))
        seen.add(kind)
    if kind in KINDS or kind == 'sim':
        assert marker(tree / 'SCENE.md') in prompts[name] and '`data.md`' in prompts[name], name
assert seen == set(KINDS), sorted(set(KINDS) - seen)
assert '"data": {"rate": 240, "handle": 0,' in prompts['lead'] and 'out/simulate.py' in prompts['sim_a'] and "You have 40 minutes" in prompts["sim_a"]
more = (tree / 'kit/AGENTS_DATA.md').read_text()
agents = [(d / 'inputs/AGENTS.md').read_text() for d in (run / 's').iterdir() if (d / 'inputs/AGENTS.md').exists()]
assert len(agents) > 40 and all(a == (tree / 'kit/AGENTS.md').read_text() + more for a in agents)
# the contract in hand/: the block in one form, every shot led
con = rj(run / 'hand/contracts.json')
assert con['data']['program'] == 'simulate.py' and con['data']['rate'] == 120 and [c['name'] for c in con['data']['channels']] == ['bob', 'arm', 'swing'], con['data']
assert all(s.get('data') is True and s['frames'] == 12 for s in con['shots']) and con['data']['handle'] == 0
# the locks, the finishes and the farm
shots = rj(run / 'stage/4-shots.json')['shots']
for sid, r in shots.items():
    assert len(r['candidates']) == 3 and all(c['valid'] for c in r['candidates']), r['candidates']
fin = rj(run / 'stage/5b-look.json')
for sid, f in fin['shots'].items():
    chk = rj(os.path.join(f['dir'], 'check/check.json'))
    assert chk['data']['pin'] == chosen and all(chk['rules'][k] is True for k in simlane.RULES), (sid, chk.get('data'))
    assert f['look'] == 'dim' and rj(f['blend'] + '.json')['data']['pin'] == chosen, (sid, f.get('look'))
plan = rj(run / 'farm/plan.json')
assert [g['blend'] for g in plan['groups']] == [fin['shots'][sid]['blend'] for sid in ('S1', 'S2')] and (run / 'stage/7-film.json').exists()
want = picks(run)
print('to the end: %d tasks; sim_a beside the builders, its program run again by simrun_a and that data taken; %d sessions and tasks were given '
      'the first data, %d the chosen data; %d prompts say the other case of motion' % (len(t), len(early), len(late), len(seen)), flush=True)

# ---------------------------------------------------------------- 2. killed and started again
k = base / 'killed'
born = {}
for kill in ['sim_a', 'simrun_lead', 'simrun_a', 'before_2-build', 'before_4-shots', 'before_5b-look']:
    rc, out = scene(k, kill=kill)
    assert rc == -signal.SIGKILL and 'KILL' in out, (kill, rc, out[-3000:])
    assert not (k / 'failed.flag').exists() and not (k / 'blocked.json').exists(), kill
    for n, task in journal(k).items():
        if n.startswith('sim'):
            assert born.setdefault(n, task['born']) == task['born'], (kill, n, 'was handed out again')
    print('killed at', kill, 'with', sorted(born), flush=True)
ended(k, *scene(k))
tk = journal(k)
assert sorted(tk) == sorted(t), (sorted(set(tk) - set(t)), sorted(set(t) - set(tk)))
assert all(tk[n]['born'] == b for n, b in born.items()) and sorted(born) == data_tasks and not list((k / 's').glob('sim*.old*'))
assert rj(k / 'data/choice.json')['pin'] == chosen and rj(k / 'stage/2-build.json')['data']['pin'] == chosen, 'another version after the restarts'
assert simlane.pinmap(k / 'hand') == chosen == simlane.pinmap(k / 'set') and picks(k) == want, (picks(k), want)
gk = given(k)
assert sorted(gk) == sorted(got) and all(gk[n] == got[n] for n in got), [n for n in got if gk.get(n) != got[n]]
assert len(events(k, 'data')) == 1
print('six kills, seven starts: the same %d tasks, no simulation session and no run of a program made twice, the same version, the same picks' % len(tk), flush=True)

# ---------------------------------------------------------------- 3. redo --from 4-shots keeps the choice of stage 2
before = {n: (run / n).read_bytes() for n in ('data/choice.json', 'stage/2-build.json')}
p = subprocess.run([sys.executable, str(tree / 'redo.py'), str(run), '--from', '4-shots'], capture_output=True, text=True)
assert p.returncode == 0 and not (run / 'stage/4-shots.json').exists() and (run / 'stage/3-look.json').exists(), p.stdout + p.stderr
assert simlane.pinmap(run / 'set') == chosen, 'the set that was put back has the chosen data'
ended(run, *scene(run))
t2 = journal(run)
assert all((run / n).read_bytes() == raw for n, raw in before.items()) and all(t2[n]['born'] == t[n]['born'] for n in data_tasks)
assert t2['S1a']['born'] > t['S1a']['born'] and simlane.pinmap(run / 's/S1a/inputs/out') == chosen == simlane.pinmap(run / 's/lock_S1a/inputs/out')
assert picks(run) == want and len(events(run, 'data')) == 1
print('redo from 4-shots: the shots were made again with the data stage 2 chose; no simulation was run again', flush=True)
time.sleep(1.1)                                      # the folder of a redo is named by the second
p = subprocess.run([sys.executable, str(tree / 'redo.py'), str(run), '--from', '6-farm'], capture_output=True, text=True)
assert p.returncode == 0 and not (run / 'stage/6-farm.json').exists() and (run / 'stage/5b-look.json').exists(), p.stdout + p.stderr
ended(run, *scene(run))
assert all((run / n).read_bytes() == raw for n, raw in before.items()) and simlane.pinmap(run / 'set') == chosen and picks(run) == want
assert len(events(run, 'data')) == 1 and all(journal(run)[n]['born'] == t[n]['born'] for n in data_tasks)
print('redo from 6-farm: the farm was planned again from the same locks and the same data', flush=True)

# ---------------------------------------------------------------- 4. the chosen data is changed behind the scheduler's back
w = base / 'changed'


def waits(path, stage, text):
    """Change a file, start the scene: it waits with this sentence. Put the bytes back and let it go on."""
    raw = path.read_bytes()
    path.write_bytes(raw + b'\n')
    rc, out = scene(w)
    mark = rj(w / 'blocked.json')
    assert rc == 2 and mark and mark['stage'] == stage and text in mark['reason'] and not (w / 'failed.flag').exists(), (rc, mark, out[-2000:])
    path.write_bytes(raw)
    assert gate.resume(w)
    print('changed %s: the scene waits at %s: %s' % (os.path.relpath(path, w), stage, mark['reason']), flush=True)


rc, out = scene(w, kill='before_3-look')
assert rc == -signal.SIGKILL, out[-3000:]
waits(w / 'hand/data/events.jsonl', '3-look', 'the data of this scene changed after it was chosen (hand/data or hand/simulate.py, found at 3-look)')
rc, out = scene(w, kill='before_6-farm')
assert rc == -signal.SIGKILL, out[-3000:]
waits(w / 'set/simulate.py', '6-farm', 'the data of this scene changed after it was chosen (set/data or set/simulate.py)')
final = rj(w / 'stage/5b-look.json')['shots']['S1']
waits(w / 's' / os.path.relpath(final['dir'], w / 's') / 'data/channels.npz', '6-farm', 'shot S1 was locked with another version of the data than the chosen one')
ended(w, *scene(w))
assert picks(w) == want and rj(w / 'data/choice.json')['pin'] == chosen
print('data_scene ok')
