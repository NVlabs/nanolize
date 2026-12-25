# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Only the fix and what depends on it run again. The old election and its evidence still count."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from _revise import delivered, events, here, rj, tasks, tree, tree_print
import c2vtree  # noqa: E402,F401

import lib


def redo(*args, ok=True):
    p = subprocess.run([sys.executable, tree / 'redo.py', run, '--from', '5-fix', *args], text=True, capture_output=True)
    assert (p.returncode == 0) == ok, p.stdout + p.stderr
    return p.stdout + p.stderr


with tempfile.TemporaryDirectory() as name:
    run = delivered(Path(name))
    stage = run / 'stage'
    poll = stage / '4-shots.json'
    election = rj(poll)
    winner = election['shots']['S1']['winner']
    assert winner and rj(stage / '5-fix.json')['shots']['S1']['fixed']
    kept = {n: rj(run / 'tasks' / (n + '.json')) for n in tasks(run)}
    kept = {n: t for n, t in kept.items() if t['born'] <= election['_end']}
    assert 'lock_' + winner in kept and 'S1fix' not in kept
    assert '--by' in redo(ok=False)
    by = ['--by', 'the editor']
    # A lost election, a changed set and a changed proof each stop the redo before anything moves.
    election['shots']['S1']['rule'] += ' amended'
    lib.write_json(poll, election)
    assert 'changed shot election' in redo(*by, ok=False)
    election['shots']['S1']['rule'] = election['shots']['S1']['rule'].removesuffix(' amended')
    lib.write_json(poll, election)
    for p in [run / 'set/base.py', run / 's' / ('lock_' + winner) / 'work/out/check/strip.png']:
        old = p.read_bytes()
        p.write_bytes(old + b' ')
        redo(*by, ok=False)
        p.write_bytes(old)
    # A reading can arrive after this lock, in time for the fix. Only the registered note can differ.
    state = rj(run / 'plan/state.json')
    version = 'v1_claude'
    next_note = run / 'plan' / ('PLANREVIEW.%s.md' % version)
    next_note.write_text('A late reading of the plan.')
    (run / 'set/PLANREVIEW.md').write_bytes(next_note.read_bytes())
    (run / 'hand/PLANREVIEW.md').write_bytes(next_note.read_bytes())
    assert 'inputs of the elected lock changed' in redo(*by, ok=False)
    state['stages']['5-fix']['version'] = version
    lib.write_json(run / 'plan/state.json', state)
    before = tree_print(run / 'set')
    # Old fix and finish results must leave, even when their names will be used again.
    for rel in ['pilots/S1/S1fix/fix.md', 'real/shots/fix_S1/plan.json', 'qcact/early.json',
                'closure/S1/round2.json', 's/S1fix2/.made', 'dailies/6-fix-S1/old.jpg']:
        p = run / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('old')
    lib.write_json(run / 'pilots/S1/chosen.json', dict(tag='S1fix'))
    redo(*by, '--dry')
    assert not list(run.glob('redo-*')) and (run / 'stop.flag').is_file()
    assert (stage / '7-film.json').exists()
    redo(*by)
    saved, = run.glob('redo-*')
    decision = rj(saved / 'decision.json')
    assert decision['by'] == 'the editor' and decision['shots']['S1']['version'] == winner
    assert any(e['who'] == decision['by'] for e in events(run, 'hand'))
    assert (saved / 's/S1fix2/.made').exists() and not (run / 's/S1fix2').exists()
    assert (saved / 'pilots/S1/S1fix/fix.md').is_file() and rj(run / 'pilots/S1/chosen.json')['tag'] == winner
    assert not (run / 'real/shots/fix_S1').exists() and not (run / 'qcact').exists()
    assert not (run / 'closure').exists() and not (run / 'dailies/6-fix-S1').exists()
    assert (saved / 'stage/5-fix.json').exists() and (saved / 'stage/5b-look.json').exists()
    assert (saved / 'stage/6-farm.json').exists() and (saved / 'stage/7-film.json').exists()
    assert not (run / 'stop.flag').exists() and set(tasks(run)) == set(kept)
    assert rj(poll) == election and tree_print(run / 'set') == before
    p = subprocess.run([sys.executable, here / '_scene.py', tree, run], capture_output=True, text=True,
                       env=dict(os.environ, CASE='healthy'))
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-2000:]
    assert all(rj(run / 'tasks' / (n + '.json')) == t for n, t in kept.items())
    assert rj(poll) == election and (stage / '7-film.json').exists()
    assert rj(stage / '5-fix.json')['shots']['S1']['fixed']
    assert rj(run / 'tasks/S1fix.json')['born'] > rj(saved / 'tasks/S1fix.json')['born']
    print('redo_fix ok, kept %d earlier tasks and fixed %s again' % (len(kept), winner))
