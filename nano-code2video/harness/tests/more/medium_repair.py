# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A medium whose coarse motion is refused goes to a small author session before the plan is thrown away.
Use the scheduler journal, CPU solves, the stand-in seat and the stand-in repair session. The seat refuses
"stand-in: refuse" always and "stand-in: repair" until it has eddies. The session adds some each round.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import execute, kit, lib, module, record, root, run, scene, write

s = module()
s.CFG.update(medium=True, handle=2)
s.KITX = kit()
for wrong in (-1, 1.5, True, '2'):
    s.CFG['medium_repairs'] = wrong
    try:
        s.MEDIUM.startup()
    except ValueError as err:
        assert 'medium_repairs' in str(err)
    else:
        raise AssertionError('startup took medium_repairs %r' % wrong)
s.CFG['medium_repairs'] = 0
s.MEDIUM.startup()
lib.pace = lambda: None
for pool in ('med', 'hi'):
    for i in range(12):
        (run / 'homes' / pool / str(i)).mkdir(parents=True)
done = []
wait, submit = lib.wait, s.code_task


def small(name, files, cmd, **kw):
    return submit(name, files, cmd.replace('-t 8', '-t 3'), **kw)


def consume(names, **kw):
    for name in names:
        if name in done:
            continue
        d = run / 's' / name
        t = lib.read_json(run / 'tasks' / (name + '.json'))
        assert t['ngpu'] == 0
        if t['kind'] == 'cmd':
            out = execute(d)
            record(d, proof_files=lib.release.proof_files(out))
        else:
            shutil.copytree(d / 'inputs', d / 'gen')
            (d / 'work').unlink()
            (d / 'work').symlink_to('gen')
            subprocess.run([sys.executable, '-B', kit() / 'fake.py'], check=True, input=(d / 'PROMPT.md').read_text(),
                           text=True, env=dict(os.environ, HOME=str(d)))
            record(d)
        done.append(name)
    return wait(names, **kw)


s.wait = lib.wait = consume
s.code_task = small
lead = root / 'lead'
lead.mkdir()
shots = scene(s)
shutil.copyfile(s.SET / 'base.py', lead / 'base.py')
write(lead / 'regions.json', [dict(id='BOX', brief='A panel'), dict(id='AIR', brief='A vent')])
shots[0].update(must_see=['AIR'], handle=2)
x = dict(shot='S1', part='AIR_mist', regime='gas', window=[2, 8], what='A vent blows across a panel (stand-in: refuse)',
         box=[[-.7, -.7, .5], [.7, .7, 1.9]], source=[-.25, 0, 1.2], radius=.22, emit=[-1, 4], strikes=[],
         resolution=24, velocity=[.85, 0, 0], color=[.03, .04, .06], density=12, lifetime_s=2,
         temperature=0, fuel=0, expect=dict(peak_m_s=[.01, 3], reach_m=[.1, 2], loss=[0, 1]))
y = dict(x, part='AIR_haze', what='A second vent (stand-in: pass)', velocity=[.8, 0, 0])
declaration = dict(shots=shots, medium=[x])


def hand():
    """What a hand-over says, its note and the tasks it newly ran."""
    write(lead / 'contracts.json', declaration)
    note, before = {}, len(done)
    bad = s.hand_over(lead, note)
    return bad, note, done[before:]


def kinds(names):
    return sorted(name[:10] for name in names)


# No rounds: the refusal of today, word for word, and no session.
bad, note, new = hand()
assert bad['medium'].startswith('coarse motion refused. S1 AIR_mist, The puff stops short.'), bad
assert kinds(new) == ['medium_sea', 'medium_try'] and 'repairs' not in note['medium']['bakes'][0], (new, note)
first = note['medium']['bakes'][0]

# A hand-in that widens a declared range is not taken. Nothing changed, so no further round is asked.
s.CFG['medium_repairs'] = 2
s.MEDIUM.startup()
x['what'] += ' (stand-in: loosen)'
bad, note, new = hand()
row, = note['medium']['bakes']
assert bad['medium'].startswith('coarse motion refused after 1 repair round. S1 AIR_mist, The puff stops short.'), bad
assert kinds(new) == ['medium_fix', 'medium_sea'] and len(row['repairs']) == 1, (new, row)
assert 'cannot change' in row['repairs'][0]['not_taken'] and row['seat'] == row['repairs'][0]['seat'], row
assert row['trial'] == first['trial']
print('no rounds and a changed range passed', kinds(done), flush=True)

# Never accepted: two rounds, each version solved and seen once, the last one's reason refuses the plan.
x['what'] = 'A vent blows across a panel (stand-in: refuse)'
bad, note, new = hand()
row, = note['medium']['bakes']
assert bad['medium'].startswith('coarse motion refused after 2 repair rounds. S1 AIR_mist, The puff stops short.'), bad
assert kinds(new) == ['medium_fix'] * 2 + ['medium_sea'] * 2 + ['medium_try'] * 2, new
assert [r['round'] for r in row['repairs']] == [1, 2] and not any('not_taken' in r for r in row['repairs']), row
assert row['repairs'][0]['seat'] == first['seat'] and len({row['seat']} | {r['seat'] for r in row['repairs']}) == 3, row
assert all(r['answer']['bake'] == 'change' and r['answer']['reason'] == 'The puff stops short.' for r in row['repairs'])
assert [r['entry'].get('vorticity') for r in row['repairs']] == [None, .05]
assert not any(name.startswith('medium_bake') for name in done)
d = run / 's' / row['repairs'][1]['session']
text, task = (d / 'PROMPT.md').read_text(), lib.read_json(run / 'tasks' / (d.name + '.json'))
assert text.startswith(s.scene(planning=True) + '# Your role: repair the declared medium `AIR_mist` of shot S1')
assert 'repair round 2 of at most 2' in text and text.count('The puff stops short.') == 2 and '@' not in text.split('# Your role')[1]
assert (d / 'inputs/ROLE').read_text() == 'mediumfix S1 AIR_mist\n' and task['minutes'] == s.CFG['lead_min']
assert task['ro'] == [str(run / 'medium') + ':medium'] and 'nolimit' not in task and 'topup' not in task
assert sorted(str(p.relative_to(d / 'inputs')) for p in (d / 'inputs').rglob('*') if p.is_file() and p.suffix in ('.png', '.json', '.py')) == [
    'FLOW.png', 'out/medium.json', 'plan/base.py', 'plan/contracts.json', 'plan/regions.json']
assert lib.read_json(d / 'inputs/out/medium.json') == row['repairs'][1]['entry']
assert (d / 'inputs/FLOW.png').read_bytes() == (run / 's' / row['repairs'][1]['trial']['task'] / 'work/out/check/strip.png').read_bytes()
print('two rounds without an accepted version passed', kinds(new), flush=True)

# Refused once, repaired, accepted. The medium beside it is solved and seen once.
x['what'] = 'A vent blows across a panel (stand-in: repair)'
declaration['medium'] = [x, y]
bad, note, new = hand()
mist, haze = note['medium']['bakes']
assert bad is None and kinds(new) == ['medium_bak'] * 2 + ['medium_fix'] + ['medium_sea'] * 3 + ['medium_try'], (bad, new)
assert [name for name in new if name.startswith('medium_try')] == [haze['trial']['task']], new
assert 'repairs' not in haze and len(mist['repairs']) == 1 and mist['repairs'][0]['round'] == 1, note
assert mist['repairs'][0]['answer']['bake'] == 'change' and mist['answer']['bake'] == 'accept' and not mist['outside']
con = lib.read_json(s.HAND / 'contracts.json')
assert [e['spec']['vorticity'] for e in con['medium']] == [.05, 0] and x.get('vorticity') is None
assert [e['pin'] for e in con['medium']] == [mist['final']['pin'], haze['final']['pin']]
assert note['medium']['contract'] == lib.fingerprint(con['medium'])
assert lib.read_json(run / 'bakes' / (mist['final']['task'] + '.json'))['spec']['vorticity'] == .05
assert con['shots'][0]['targets'][0] == dict(part='AIR_mist', risk='medium', window=[2, 8], mode='volume', what=x['what'])
count = len(done)
assert hand()[:2] == (None, note) and len(done) == count
print('one round to an accepted version and its replay passed', kinds(new), flush=True)

# Switched off, the lane starts nothing and writes nothing.
s.CFG['medium'] = False
bad, note, new = hand()
assert bad is None and not new and 'medium' not in note and 'medium' not in lib.read_json(s.HAND / 'contracts.json')
print('medium off passed', flush=True)
