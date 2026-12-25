# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The owner of a pile of boxes gets the assembled scene. Only S1 gets a new lock.
Interrupt the stage after it replaces the module, then use the normal finish and farm."""
import signal
from pathlib import Path

from _revise import SMALL, continued, frames, rj, root, scene, sha, tasks
import c2vtree  # noqa: E402,F401
import adopt  # noqa: E402

base = root('owner_round')
run = base / 'scene'
conf = dict(SMALL, owner_rounds=1, shot_cands=1, fix_min=0)
rc, log = scene(run, conf, kill='owner1_CC')
assert rc == -signal.SIGKILL and 'KILL owner1_CC' in log, (rc, log[-1500:])
pending = next(i for i in rj(run / 'findings.json')['items'] if i['id'] == 'election:S1:ck_0')
assert pending['state'] == 'open' and pending['owner'] == 'package:CC' and not pending['provisional']
rc, log = scene(run, resume=True, kill='before_4-owner')
assert rc == -signal.SIGKILL and 'KILL before 4-owner.json' in log, (rc, log[-1500:])
first = run / 'stage/.4-owner.input'
file = 'region_cc.py'
old, new = sha(first / file), sha(run / 'set' / file)
assert old != new and 'Round corners' in (run / 'set' / file).read_text()
assert not (run / 'stage/4-owner.json').exists()
before = {p.name: sha(p) for p in (run / 'tasks').glob('*.json')}
rc, log = scene(run, resume=True)
assert rc == 0 and (run / 'stop.flag').exists(), (rc, log[-1800:])
assert all(sha(run / 'tasks' / n) == h for n, h in before.items())
assert sha(run / 'set' / file) == new
assert all(sha(p) == sha(run / 'set' / p.name) for p in first.glob('*.py') if p.name != file)
assert sorted(n for n in tasks(run) if n.startswith('lock_')) == ['lock_S1a', 'lock_S1aowner1', 'lock_S2a']
assert len(frames(run)) == 24
record = rj(run / 'stage/4-owner.json')
prev = rj(run / 'stage/4-shots.json')['shots']
assert prev['S1']['winner'] == 'S1a' and prev['S2']['winner'] == 'S2a'
assert [record['shots'][sid]['name'] for sid in ('S1', 'S2')] == ['S1aowner1', 'S2a']
assert record['shots']['S2']['proof'] == prev['S2']['candidates'][0]['proof']
t, = record['trials']
assert t['kept'] and set(t['locks']) == {'S1'} and set(t['authors']) == {'owner1_CC'}
assert t['authors']['owner1_CC']['edits'] == {file: new}
given = rj(run / 's/owner1_CC/attachments.json')
assert {'reports/CC.md', 'out/shot_s1.py', 'out/look.py', 'out/region_aa.py', 'out/region_bb.py',
        'out/region_cc.py', 'proof/S1/strip.png', 'ORDERS.md'} <= set(given)
assert given['out/region_cc.py'] == old
assert 'out/region_cc.py' not in rj(run / 's/lock_S2a/attachments.json')
assert rj(run / 's/lock_S1aowner1/attachments.json')['out/region_cc.py'] == new
assert rj(run / 's/lock_S1a/attachments.json')['out/region_cc.py'] == old
items = rj(run / 'findings.json')['items']
assert items and all(i.get('owner') and i['state'] != 'open' for i in items)
issue = next(i for i in items if i['id'] == 'election:S1:ck_0')
assert issue['owner'] == 'package:CC' and issue['owner_result'] == 'cured' and issue['state'] == 'repair'
place = issue['owner_view']
assert place['box'] == [56, 0, 128, 72] and place['frames'] == [6] and place['pixels']['CC'] == 2592
vote, = issue['owner_checks'][0]['votes']
assert vote['seat'] == 'ck_S1a' and vote['model'] == 'codex' and vote['answer']['outcome'] == 'cured'
assert issue['question'] in (run / 's' / vote['name'] / 'PROMPT.md').read_text()
assert issue['question'] in (run / 's/owner1_CC/work/ORDERS.md').read_text()
assert 'method_note' not in issue                   # the same voice sent several notes
for sid, f in rj(run / 'stage/5-fix.json')['shots'].items():
    assert f['owner'] == record['receipt'] and f['election'] == prev[sid]['receipt']
    assert f['version'] == record['shots'][sid]['name'] and not f['fixed']
delivered = adopt.delivered(run)['shots']
assert delivered[0]['version'] == 'S1aowner1' and Path(delivered[0]['modules']) == run / 's/S1a/work/out'
print('owner_round CC repaired, S1a locked again, S2a unchanged, restart and finish delivered all 24 frames', run)

# A later revision of S2 inherits the same scope, including the files its author can import.
revision = base / 'later'
rc, log = scene(revision, continued(revision, run), notes=dict(S2='candidates: 1\n\nRaise the exposure.\n'),
                votes={'S2rva': ['after', 'tie']})
assert rc == 0 and (revision / 'stop.flag').exists(), log[-2000:]
assert sha(revision / 'set' / file) == new and 'only_shots' in (revision / 'set/build.py').read_text()
for name in ('lock_S2dl', 'S2rva', 'lock_S2rva'):
    assert 'out/' + file not in rj(revision / 's' / name / 'attachments.json')
assert rj(revision / 'stage/5-revise.json')['shots']['S1']['version'] == 'S1aowner1'
print('owner_round later continuation preserved the repaired shot and the scope of its package')

# A replay still checks the saved proof against the module inputs.
with (run / 'set' / file).open('a') as f:
    f.write('\n# changed after the decision\n')
rc, log = scene(run, resume=True)
assert rc != 0 and 'changed lock or package inputs for S1' in log, (rc, log[-1600:])
print('owner_round changed set refused on replay')
