# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The proof package as the scheduler calls it (the hooks in sched.py, proofrun.py), in whole stand-in scenes
(_scene.py: no model, no Blender, no GPU).

    python proof_hooks.py TREE        exit 0 = pass

1. The key absent (the default): no task `proof_scene`, no folder RUN/proof, the card proof.md in no prompt, the
   word "proof run" nowhere in the scheduler's log, and no field `proof` in the contract that is handed on.
2. `proof: true` in a scene whose contract has no block `data`: the same tasks with the same command lines and
   the same stage records as without the key; the prompts differ by one line, the card proof.md in the list of
   cards, and by nothing else; no task and no folder (there is nothing to prove).
3. `proof: true` in a scene with `data`: the same tasks and one more, `proof_scene`: a CPU task with the farm's
   frames and the shots' folders read-only, handed out before the film is made. The film stage
   ends as without it; the report is in RUN/proof and RUN/proof/state.json says `done`. The optional contract
   field `proof` is handed on with its known keys only. A second start of the scheduler hands out nothing new and
   sets nothing aside.
4. `data` in the contract and no key: nothing of the proof (no card, no task): the key alone switches it on.
5. The small functions: on(), card_on(), contract()."""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403  (root, lib)

import c2vtree             # noqa: E402
import proofrun            # noqa: E402

here = Path(__file__).resolve().parent
CARD = '  - `proof.md`:'


def scene(tag, config=None, data=False, field=False):
    """One whole stand-in scene (or, on a folder that exists, a second start of its scheduler)."""
    r = root / ('scene_' + tag)
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_proof_plug.py'), CONFIG=json.dumps(config or {}))
    for k, v in (('KILL', None), ('PROOF_DATA', '1' if data else None), ('PROOF_FIELD', '1' if field else None)):
        env.pop(k, None)
        if v:
            env[k] = v
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(r)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=800)
    tasks, prompts = {}, {}
    for j in sorted((r / 'tasks').glob('*.json')):
        q = lib.read_json(j)
        tasks[j.stem] = (q.get('kind'), q.get('ngpu'), q.get('cmd'))
        f = r / 's' / j.stem / 'PROMPT.md'
        prompts[j.stem] = f.read_text() if f.exists() else None
    stages = {q.stem: lib.read_json(q) for q in sorted((r / 'stage').glob('*.json'))}
    return dict(run=r, rc=p.returncode, out=p.stdout, tasks=tasks, prompts=prompts, stages=stages)


def without_card(text):
    """A prompt without what `proof` adds to the scene's text: the card's line and, on the joined tree (the table of
    cards and libraries in sched.py), the card's library in the line that names the libraries of the kit."""
    return None if text is None else ''.join(line for line in text.splitlines(True) if not line.startswith(CARD)).replace(', `proofs.py`', '')


def film_record(s):
    """The record of the film stage without its times, the run's own folder written as RUN."""
    rec = {k: v for k, v in (s['stages'].get('7-film') or {}).items() if k not in ('_start', '_end')}
    return json.loads(json.dumps(rec).replace(str(s['run']), 'RUN'))


def plain(d):
    """Tasks or prompts by their names without the digest some names end in (a reader of the plan is named after
    its question, and the question holds the contract)."""
    return {re.sub(r'_[0-9a-f]{8}$', '', k): v for k, v in d.items()}


def differ(x, y):
    return {k: (x.get(k), y.get(k)) for k in sorted(set(x) | set(y)) if x.get(k) != y.get(k)}


# ---------------------------------------------------------------- 1. the key absent
a = scene('absent')
assert a['rc'] == 0 and '7-film' in a['stages'], a['out'][-2500:]
assert 'proof' not in (lib.read_json(a['run'] / 'config.json') or {})
assert 'proof_scene' not in a['tasks'] and not list(a['run'].glob('proof*')) and 'proof run' not in a['out']
assert not any(p and 'proof.md' in p for p in a['prompts'].values()), 'the card is in no prompt'
assert 'proof' not in lib.read_json(a['run'] / 'hand' / 'contracts.json') and 'data' not in lib.read_json(a['run'] / 'hand' / 'contracts.json')
listed = [n for n, p in a['prompts'].items() if p and '  - `motion.md`:' in p]
assert len(listed) >= 6, 'the sessions that get the list of cards: %s' % listed

# ---------------------------------------------------------------- 2. the key on, a scene without data
b = scene('nodata', dict(proof=True))
assert b['rc'] == 0 and (lib.read_json(b['run'] / 'config.json') or {}).get('proof') is True, b['out'][-2500:]
assert b['tasks'] == a['tasks'], sorted(set(a['tasks']) ^ set(b['tasks'])) or [k for k in a['tasks'] if a['tasks'][k] != b['tasks'][k]][:5]
assert sorted(b['stages']) == sorted(a['stages']), (sorted(a['stages']), sorted(b['stages']))
assert film_record(b) == film_record(a), differ(film_record(a), film_record(b))
with_card = [n for n, p in b['prompts'].items() if p and CARD in p]
assert with_card == listed, (with_card, listed)
for n in a['prompts']:
    assert without_card(b['prompts'][n]) == a['prompts'][n], 'the prompt of %s differs by more than the card\'s line' % n
    if n in listed:
        assert b['prompts'][n].count(CARD) == 1 and len(b['prompts'][n].splitlines()) == len(a['prompts'][n].splitlines()) + 1
assert not list(b['run'].glob('proof*')) and 'nothing to prove' in b['out'] and 'proof' not in lib.read_json(b['run'] / 'hand' / 'contracts.json')
line = next(x for x in b['prompts'][listed[0]].splitlines() if x.startswith(CARD))
print('on, no data: the same %d tasks; %d prompts get one line more: %s' % (len(b['tasks']), len(listed), line.strip()))

# ---------------------------------------------------------------- 3. the key on, a scene with data
def made_up_block():
    """Parts 3 and 4: scenes whose contract gets a made-up block `data` (the plug puts it in). In a tree with the data
    lane that block is the lane's own, with its program and its data, so these scenes are for a tree without it."""
    c = scene('data', dict(proof=True), data=True, field=True)
    assert c['rc'] == 0 and '7-film' in c['stages'], c['out'][-2500:]
    assert sorted(plain(c['tasks'])) == sorted(list(plain(a['tasks'])) + ['proof_scene']), sorted(set(plain(a['tasks'])) ^ set(plain(c['tasks'])))
    assert {k: v for k, v in plain(c['tasks']).items() if k != 'proof_scene'} == plain(a['tasks']), differ(plain(a['tasks']), plain(c['tasks']))
    t = lib.read_json(c['run'] / 'tasks' / 'proof_scene.json')
    assert t['kind'] == 'cmd' and t['ngpu'] == 0 and t['minutes'] == 60 and 'kit/proofs.py all SPEC.json out' in t['cmd'], t
    names = sorted(r.split(':')[1] for r in t['ro'])
    assert 'frames' in names and all(Path(r.split(':')[0]).is_dir() for r in t['ro']), t['ro']
    spec = lib.read_json(c['run'] / 'proof' / 'SPEC.json')
    assert [s['id'] for s in spec['shots']] == ['S1', 'S2'] and spec['run'] == 'scene_data' and spec['contract'] == 'contracts.json'
    assert 'film' not in spec and 'chosen frames only' in spec['film_note'], 'the stand-in farm renders three frames a shot: its film is not put beside the telemetry'
    assert all(s.get('blend') and s['led'] is True for s in spec['shots']) and spec['shots'][1]['frames_before'] == spec['shots'][0]['frames'], spec['shots']
    state = lib.read_json(c['run'] / 'proof' / 'state.json')
    assert state['state'] == 'done' and state['ok'] is True and state['tests'] == 2, state
    assert (c['run'] / 'proof' / 'PROOF.md').read_text().startswith('# Proof of scene_data') and (c['run'] / 'proof' / 'proof' / '01_stand_in.png').is_file()
    assert sorted(p.name for p in (c['run'] / 'proof').iterdir()) == ['PROOF.md', 'SPEC.json', 'done.json', 'proof', 'proof.json', 'proof.log', 'state.json']
    assert film_record(c) == film_record(a), differ(film_record(a), film_record(c))      # the record of the film stage is as without the proof
    assert c['out'].index('proof run: handed out') < c['out'].index('proof run: done')
    hand = lib.read_json(c['run'] / 'hand' / 'contracts.json')
    assert hand['proof'] == dict(ranges=[dict(channel='x', measure='absmax', between=[0, 1], unit='m')], telemetry=dict(channels=['x'], window=4)), hand['proof']
    assert hand['data']['program'] == 'simulate.py'
    n_tasks = len(c['tasks'])
    c2 = scene('data', dict(proof=True), data=True, field=True)                    # the scheduler is started again on the finished run
    assert c2['rc'] == 0 and len(c2['tasks']) == n_tasks and not list(c2['run'].glob('proof-before-*')), c2['out'][-1500:]
    assert lib.read_json(c2['run'] / 'proof' / 'state.json') == state and lib.read_json(c2['run'] / 'proof' / 'SPEC.json') == spec
    assert 'not started' not in c2['out'] and 'not read' not in c2['out'], c2['out'][-1500:]
    print('on, data: %d tasks and proof_scene (read-only: %s); state %s; a second start hands out nothing new' % (len(a['tasks']), ', '.join(names), state['state']))

    # ---------------------------------------------------------------- 4. data and no key
    d = scene('dataonly', None, data=True)
    assert d['rc'] == 0 and plain(d['tasks']) == plain(a['tasks']) and not list(d['run'].glob('proof*')) and 'proof run' not in d['out']
    assert not any(p and 'proof.md' in p for p in d['prompts'].values())
    other = [n for n in plain(a['prompts']) if plain(a['prompts'])[n] != plain(d['prompts']).get(n)]
    assert all(n.startswith('plan_read') for n in other), other       # only a reader that is shown the contract itself sees the block


if c2vtree.has('simlane.py'):
    print('this tree has the data lane: the scenes with a made-up block `data` are left out, proof_data.py runs the lane\'s own scene')
else:
    made_up_block()


# ---------------------------------------------------------------- 5. the small functions
assert proofrun.on(None) is False and proofrun.on({}) is False and proofrun.on(dict(proof=0)) is False and proofrun.on(dict(proof=True)) is True
assert proofrun.card_on('motion.md', {}) and proofrun.card_on('motion.md', dict(proof=True))
assert not proofrun.card_on('proof.md', {}) and not proofrun.card_on('proof.md', None) and proofrun.card_on('proof.md', dict(proof=True))
assert proofrun.card_on('proof.md', {}, led=True) and not proofrun.card_on('proof.md', {}, led=False) and proofrun.card_on('data.md', {}, led=False)
con = dict(title='t', shots=[])
assert proofrun.contract(dict(shots=[]), con) is con and con == dict(title='t', shots=[])
assert proofrun.contract(dict(proof='yes'), con) == dict(title='t', shots=[]) and proofrun.contract(dict(proof=dict(ranges=[], telemetry={})), con) == dict(title='t', shots=[])
got = proofrun.contract(dict(proof=dict(ranges=[dict(channel='a', index=[0, 1], of='speed', band=[1, 4], min=0, max=2, what='w', x=1)],
                                        telemetry=dict(channels='a', gauges=['g'], events=['e'], window=6, title='T', place='right', x=1))), dict(shots=[]))
assert got['proof'] == dict(ranges=[dict(channel='a', index=[0, 1], of='speed', band=[1, 4], min=0, max=2, what='w')],
                            telemetry=dict(channels=['a'], gauges=['g'], events=['e'], window=6, title='T', place='right')), got
card = (tree / 'kit' / 'cards' / 'proof.md').read_text()
assert card.startswith('# proof.md: ') and len(card.splitlines()) <= 80 and 'does not judge by it' in card and 'character' in card, 'the card is short'
for f in ('kit/proofs.py', 'kit/telemetry.py', 'kit/prooftrack.py', 'kit/cards/proof.md', 'drivers/proofrun.py', 'docs/PROOF.md', 'tools/proofrun_job.sh'):
    found = re.findall(r'\b(rally|cars?|rain|gravel|tyres?|tires?|wheels?)\b', (tree / f).read_text().lower())      # the package knows nothing of any film's subject
    assert not found, (f, found)
print('PASS')
