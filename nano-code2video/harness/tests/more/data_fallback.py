# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A data-led scene when things go wrong, on a CPU with stand-in sessions (_scene.py, the faults of _data_scene.py).

1. Two simulation sessions, the first one's program depends on the clock: the second is taken (the first that passes
   in the declared order, no judge). In the same scene a lock whose curves are not the data and a lock built from
   another version are no candidates, and a finish that moved what the data drives is rejected: the shot stays as
   locked. The scene ends.
2. No usable program arrives (one hands in other data than its program gives, the other's program fails): the
   scene waits at stage 2 with a sentence that names both causes and the key `sim_fallback`; with that key set
   the lead's provisional data stays, the scene goes on to the end, and the log, the stage record and the event
   say so.
3. One session that hands in no program, and a lead whose own program depends on the clock: the provisional data
   stays and the record says it cannot be made again.
4. A session that hands in the lead's program unchanged is not taken: its data still says provisional.
5. A lead that hands in the block without data: the hand-over is refused and the second lead is asked.
6. No version of a shot keeps to the data: the scene waits at stage 4 and the sentence names what the lock said."""
import json
import os
import signal
import subprocess
import sys

from _revise import tree, here, root, rj, events

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import gate  # noqa: E402
import lib  # noqa: E402
import simlane  # noqa: E402

base = root('data_fallback')


def core(pin):
    """A version without the notes the scheduler adds to the chosen folder."""
    return {k: v for k, v in pin.items() if k != 'data/NOTES.md'}


def scene(name, case, config=None, kill=None, waits=None):
    run = base / name
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_data_scene.py'), CONFIG=json.dumps(dict(data=True, **(config or {}))), DATA_CASE=case)
    env.pop('KILL', None)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=700)
    if kill:
        assert p.returncode == -signal.SIGKILL and 'KILL' in p.stdout, (name, p.returncode, p.stdout[-4000:])
    elif waits:
        mark = rj(run / 'blocked.json')
        assert p.returncode == 2 and mark and all(x in mark['reason'] for x in waits), (name, p.returncode, mark, p.stdout[-3000:])
    else:
        assert p.returncode == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists(), (name, p.returncode, p.stdout[-4000:])
    assert not (run / 'failed.flag').exists(), name
    return run


def names(run):
    return sorted(p.stem for p in (run / 'tasks').glob('sim*.json'))


def why(choice, name):
    return next(r for r in choice['candidates'] if r['name'] == name).get('why') or ''


# ---------------------------------------------------------------- 1. the second candidate; locks and a finish that break the rules
run = scene('second', 'a_clock S1a_match S1b_pin dim_moved', dict(sim_cands=2, min_shot_authors=1))
assert names(run) == ['sim_a', 'sim_b', 'simrun_a', 'simrun_b', 'simrun_lead'], names(run)
choice = rj(run / 'stage/2-build.json')['data']
chosen = simlane.pinmap(run / 'data/chosen')
assert choice['chosen'] == 'sim_b' and choice['provisional'] is False and choice['pin'] == chosen and core(chosen) == simlane.pinmap(run / 's/simrun_b/work/out'), choice
assert chosen['data/NOTES.md'] == simlane.sha(run / 's/sim_b/work/out/SIM_NOTES.md'), 'the notes of the session whose program was taken travel with the data'
assert [r['ok'] for r in choice['candidates']] == [False, True] and 'two runs of simulate.py gave different bytes' in why(choice, 'sim_a'), choice['candidates']
log = (run / 'sched.log').read_text()
assert 'data: sim_a is not used: the program is not usable: two runs' in log and 'data: the simulation of sim_b is in use' in log
shots = rj(run / 'stage/4-shots.json')['shots']
valid = {c['name']: c['valid'] for sid in shots for c in shots[sid]['candidates']}
assert valid == dict(S1a=False, S1b=False, S1c=True, S2a=True, S2b=True, S2c=True) and shots['S1']['winner'] == 'S1c', (valid, shots['S1']['winner'])
assert 'lock S1a is no candidate: data rules failed: channel bob (RIG_bob): its curves are not the data' in log
assert 'lock S1b is no candidate: the lock was built from another version of the data than the chosen one' in log
fin = rj(run / 'stage/5b-look.json')
for sid in ('S1', 'S2'):
    assert fin['look'][sid]['winner'] == 'asis' and fin['look'][sid]['finishes']['dim']['usable'] is False and not fin['shots'][sid].get('look'), fin['look'][sid]
    assert fin['shots'][sid]['blend'].endswith('lock_%s/work/out/scene_%s.blend' % (fin['shots'][sid]['version'], sid.lower()))
assert [g['blend'] for g in rj(run / 'farm/plan.json')['groups']] == [fin['shots'][sid]['blend'] for sid in ('S1', 'S2')]
print('two candidates, the first depends on the clock: sim_b is taken; S1a (curves are not the data) and S1b (another version) are no '
      'candidates, S1c is elected; the finish that moved a bound thing is rejected and the shots stay as locked', flush=True)

# ---------------------------------------------------------------- 2. no usable program: the scene waits; told so, it goes on with the first data
run = scene('none', 'a_stale b_bad', dict(sim_cands=2), waits=['no usable simulation arrived: the scene waits', 'Causes: sim_a: run again, the program does not give the bytes',
                                                               'sim_b: the program is not usable', '"sim_fallback": true', 'one run may take 160 s'])
mark = rj(run / 'blocked.json')
assert mark['stage'] == '2-build' and not (run / 'data/choice.json').exists() and not (run / 'stage/2-build.json').exists(), mark
assert 'data: THE SCENE WAITS: no usable simulation arrived (sim_a: run again' in (run / 'sched.log').read_text()
assert '"sim_fallback": true' in mark['reason'][:300], 'the key is in what an alarm line shows of the sentence'
print('no usable program: the scene waits at stage 2 with a sentence that names the cause and the key: %s' % mark['reason'][:200], flush=True)
cfg = dict(rj(run / 'config.json'), sim_fallback=True)       # the person in charge lets the first version be filmed
lib.write_json(run / 'config.json', cfg)
(run / 'release.sha256').unlink()
lib.release.pin(run, cfg, 'sched.py')
assert gate.resume(run)
run = scene('none', 'a_stale b_bad')
choice, seed = rj(run / 'stage/2-build.json')['data'], simlane.pinmap(run / 'data/seed')
assert choice['chosen'] == 'provisional' and choice['provisional'] is True and choice['pin'] == seed and choice['lead']['reproduced'] is True, choice
assert 'does not give the bytes that were handed in (' in why(choice, 'sim_a') and 'data/channels.npz' in why(choice, 'sim_a'), why(choice, 'sim_a')
assert 'the program is not usable: run 1 of simulate.py failed' in why(choice, 'sim_b') and 'the fault the test put in' in why(choice, 'sim_b'), why(choice, 'sim_b')
log = (run / 'sched.log').read_text()
assert 'data: NO USABLE SIMULATION ARRIVED. The lead\'s first, provisional data stays in use for the whole scene; the lead\'s own program gives it again' in log
ev = events(run, 'data')
assert len(ev) == 1 and ev[0]['provisional'] is True and ev[0]['chosen'] == 'provisional', ev
assert simlane.pinmap(run / 'hand') == seed == simlane.pinmap(run / 'set') and rj(run / 'set/data/META.json')['provisional'] is True
fin = rj(run / 'stage/5b-look.json')['shots']
assert all(rj(os.path.join(f['dir'], 'check/check.json'))['data']['pin'] == seed for f in fin.values()) and (run / 'stage/7-film.json').exists()
print('no usable program: the provisional data stays, the scene ends with it; log, stage record and event say so', flush=True)

# ---------------------------------------------------------------- 3. no program, and a first version that cannot be made again
run = scene('lead', 'a_none lead_clock', dict(sim_fallback=True), kill='before_3-look')
choice = rj(run / 'stage/2-build.json')['data']
assert names(run) == ['sim_a', 'simrun_lead'] and choice['provisional'] is True and choice['pin'] == simlane.pinmap(run / 'data/seed'), (names(run), choice)
assert why(choice, 'sim_a') == 'it left no out/simulate.py that compiles' and choice['lead']['reproduced'] is False and 'different bytes' in choice['lead']['why'], choice
assert 'the lead\'s own program does NOT give it again' in (run / 'sched.log').read_text()
print('no program and a lead whose program depends on the clock: the provisional data stays and the record says it cannot be made again', flush=True)

# ---------------------------------------------------------------- 4. the lead's program handed in unchanged
run = scene('unchanged', 'a_provisional', dict(sim_cands=2), kill='before_3-look')
choice = rj(run / 'stage/2-build.json')['data']
assert choice['chosen'] == 'sim_b' and 'its data still says provisional' in why(choice, 'sim_a'), choice
print('a session that hands in the provisional program is not taken; the next one is', flush=True)

# ---------------------------------------------------------------- 5. a block without data: the second lead
run = scene('nodata', 'lead_nodata', kill='w01')
tries = rj(run / 'stage/1-lead.json')['tries']
assert [x['name'] for x in tries] == ['lead', 'lead2'] and tries[1]['missing'] is None, tries
assert 'is missing' in tries[0]['missing']['data'] and simlane.whole(simlane.pinmap(run / 'hand')), tries[0]
print('a lead that hands in the block without data: the hand-over is refused (%s) and the second lead is asked' % tries[0]['missing']['data'])

# ---------------------------------------------------------------- 6. no version of a shot keeps to the data: the wait names the cause
run = scene('nolock', 'S1a_match S1b_match S1c_match', waits=['shot S1 needs 2 successful authors, got []',
                                                              'No candidate: S1a: data rules failed: channel bob (RIG_bob): its curves are not the data'])
assert rj(run / 'blocked.json')['stage'] == '4-shots', rj(run / 'blocked.json')
print('no version of a shot keeps to the data: the scene waits at stage 4 and the sentence names the cause', flush=True)
print('data_fallback ok')
