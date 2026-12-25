# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`compose` and `owner_rounds` in one stand-in scene, with `lock_queue`: the owner's trial lock is measured.

In the real scene that showed the seam (three owner authors, one trial lock) nobody measured the trial lock, the
lock had "no composition report for this locked file", and no owner round could ever be kept. Here the author of CC
repairs the boxes of S1. The trial lock S1aowner1 is compared with the elected lock S1a it was built from, its
editors are the packages of the round, and a move of CC's own pile is CC's to make (kept). The fix of the shot author
is then compared with the owner's lock, the finish with the fix, and the delivery names the owner's session. In a
second scene the edit closes the declared gap between two piles: the lock is refused, the round is not kept and its
record says why; the film is delivered with the elected set."""
from pathlib import Path

from _owner_compose import PLUG, QUIET, scene
from _revise import frames, rj, root, sha, tasks, tree
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import compose_report  # noqa: E402

base = root('owner_compose')
conf = dict(QUIET, compose=True, owner_rounds=1, shot_cands=1, lock_queue=True)


def report(run, tag, sid='S1'):
    r = rj(run / 'compose/shots' / tag / (sid + '.json'))
    assert r and r['version'] == tag and r['shot'] == sid, (tag, sid, r)
    return r


def trial(run):
    t, = rj(run / 'stage/4-owner.json')['trials']
    assert t == rj(run / 'owner/round1.json')['result'] and set(t['authors']) == {'owner1_CC'} and set(t['locks']) == {'S1'}, t
    return t


# ---- the editors of an owner round are its packages, as in round 2
PAIR = ['AA_thing_00', 'CC_thing_00']
rule = dict(id='separate', shot='S1', kind='clear', window=[1, 1], a=PAIR[0], b=PAIR[1], move_by=[['AA'], ['CC']], gap_mm=0, source='test')


def moved(stage, editors, part):
    reading = dict(id='separate', pair=PAIR, failed=[], gap_mm=10, depth_mm=0, epsilon_mm=0, moved={part: 4.0})
    row = dict(frame=1, objects=2, before_objects=2, bounds=0, measured=1, before_measured=0, changed=1, unobserved=[],
               crossings=[], relations=[reading])
    out = compose_report.combine('S1', 1, dict(relations=[rule]), stage, [dict(rows=[row], changed={})], {'AA', 'BB', 'CC'}, [], editors)
    return [(f['kind'], f['owner']) for f in out['findings']]


assert moved('owner', ['CC'], PAIR[1]) == [] and moved('round2', ['CC'], PAIR[1]) == []
assert moved('owner', ['CC'], PAIR[0]) == [('moved', 'AA')]          # another package's part: nobody in this round may move it
assert moved('owner', ['BB'], PAIR[1]) == [('moved', 'CC')]
assert moved('shot', ['shot'], PAIR[1]) == [('moved', 'CC')] and moved('fix', ['CC'], PAIR[1]) == [('moved', 'CC')]
print('owner_compose: a package edited in an owner round may move its own part where the relation lets it, and no other')

# ---- a kept round: measured against the elected lock, then the fix, the finish and the delivery follow it
run = base / 'kept'
rc, log = scene(run, conf, 'kept')
assert rc == 0 and (run / 'stop.flag').exists(), log[-3500:]
t = trial(run)
assert t['kept'] and t['why'] == 'the locks held and each author cleared a finding', t
row = t['locks']['S1']
assert row['name'] == 'S1aowner1' and row['compose'] == dict(report='compose/shots/lock_S1aowner1/S1.json', complete=True, fatal=[]), row
old, new = report(run, 'lock_S1a'), report(run, 'lock_S1aowner1')
assert new['stage'] == 'owner' and new['previous'] == 'lock_S1a' and new['editors'] == ['CC'] and new['build'] == 'lock_S1aowner1', new
assert old['stage'] == 'shot' and old['editors'] == ['shot'] and old['previous'] == 'round2', old
assert set(new['members']) == set(old['members']) | {'owner1_CC'} and 'S1a' in new['members'], (old['members'], new['members'])
assert new['before_sha256'] == old['sha256'] and new['complete'] and not new['fatal'] and not new['findings'], new
assert new['coverage']['frames'] == [[1, 12]] and new['coverage']['relations'] == {'separate': 1}, new['coverage']
mine = [r for r in new['limits'] if r['session'] == 'owner1_CC']
assert [(r['owner'], r['kind'], r['shot'], r['frames']) for r in mine] == [('CC', 'thin', 'S1', [2, 3])], new['limits']
assert not any(r['session'] == 'owner1_CC' for r in old['limits'])
shards = [n for n in tasks(run) if n.startswith('compose_lock_S1aowner1_')]
assert shards == [r['name'] for r in new['shards']] and shards, shards
lock_end = rj(run / 'q/done/lock_S1aowner1.json')['end']
for name in shards:
    task = rj(run / 'tasks' / (name + '.json'))
    assert task['ngpu'] == 0 and task['born'] >= lock_end, (name, task['born'], lock_end)      # only once the queued lock has ended
    assert [Path(x.split(':')[0]).parents[1].name + ':' + x.split(':')[1] for x in task['ro'][:2]] == ['lock_S1aowner1:after', 'lock_S1a:before'], task['ro']
assert rj(run / 'tasks/lock_S1aowner1.json').get('proof') == 'S1'
assert not (run / 'compose/shots/lock_S2aowner1').exists() and report(run, 'lock_S2a', 'S2')['previous'] == 'round2'
prompt = (run / 's/owner1_CC/PROMPT.md').read_text()
assert '## Assembled scene' in prompt and 'compose.md' in prompt and 'out/LIMITS.md' in prompt
record = rj(run / 'stage/4-owner.json')
assert [record['shots'][sid]['name'] for sid in ('S1', 'S2')] == ['S1aowner1', 'S2a']
fix = rj(run / 'stage/5-fix.json')['shots']
assert all(f['owner'] == record['receipt'] for f in fix.values())
assert 'lock_S1fix' in tasks(run) and fix['S1']['fixed'] and fix['S1']['version'] == 'S1fix', fix['S1']
fixed = report(run, 'lock_S1fix')
assert fixed['stage'] == 'fix' and fixed['previous'] == 'lock_S1aowner1' and fixed['before_sha256'] == new['sha256'], fixed
assert 'owner1_CC' in fixed['members'] and 'S1fix' in fixed['members'] and fixed['complete'] and not fixed['fatal']
looks = rj(run / 'stage/5b-look.json')['shots']
delivery = rj(run / 'compose/shots/delivery.json')
assert delivery['S1']['kit'] == ['lock_S1fix'] and 'owner1_CC' in delivery['S1']['session'], delivery['S1']
assert 'owner1_CC' not in delivery['S2']['session'] and delivery['S2']['kit'] == ['lock_' + fix['S2']['version']], delivery['S2']
if looks['S1'].get('look'):
    finish = report(run, 'finish')
    assert finish['previous'] == 'lock_S1fix' and finish['complete'] and delivery['S1']['compose'] == ['finish'], finish
items = rj(run / 'findings.json')['items']
cut = compose_report.delivered(run, items)
assert any(i['source'] == 'session' and i['version'] == 'owner1_CC' and i['kind'] == 'thin' and i['owner'] == 'CC' for i in cut)
issue = next(i for i in items if i['id'] == 'election:S1:ck_0')
assert issue['owner'] == 'package:CC' and issue['owner_result'] == 'cured', issue
assert len(frames(run)) == 24
print('owner_compose kept: S1aowner1 measured against S1a with editors %s, then %s, %d frames delivered'
      % (new['editors'], ' <- '.join(['lock_S1fix', fixed['previous'], new['previous']]), len(frames(run))), run)

# ---- the edit closes a declared gap: the trial lock is refused for that, and the round says so
run = base / 'broken'
rc, log = scene(run, dict(conf, fix_min=0, look_pass=False), 'broken')
assert rc == 0 and (run / 'stop.flag').exists(), log[-3500:]
t = trial(run)
row = t['locks']['S1']
assert not t['kept'] and not t['checks'] and t['why'] == 'fatal composition findings in the trial lock of S1 (clearance)', t
assert row['why'] == 'fatal composition findings: clearance' and row['compose']['fatal'] == ['clearance'] and 'proof' not in row, row
bad = report(run, 'lock_S1aowner1')
assert bad['previous'] == 'lock_S1a' and bad['editors'] == ['CC'] and bad['fatal'] == ['clearance'], bad
found, = bad['findings']
assert found['kind'] == 'clearance' and found['relation'] == 'separate' and found['owners'] == ['AA', 'CC'] and found['amount'] == 0, found
start = run / 'stage/.4-owner.input'
assert {p.name: sha(p) for p in start.glob('*.py')} == {p.name: sha(p) for p in (run / 'set').glob('*.py')}
record = rj(run / 'stage/4-owner.json')
assert [record['shots'][sid]['name'] for sid in ('S1', 'S2')] == ['S1a', 'S2a']
fix = rj(run / 'stage/5-fix.json')['shots']
assert [fix[sid]['version'] for sid in ('S1', 'S2')] == ['S1a', 'S2a'] and all(f['owner'] == record['receipt'] for f in fix.values())
items = rj(run / 'findings.json')['items']
issue = next(i for i in items if i['id'] == 'election:S1:ck_0')
assert issue['owner'] == 'package:CC' and issue['owner_result'] == 'unverified', issue
assert t['why'] in [issue['why']] + [h.get('why') for h in issue.get('history', [])], issue
refused = [i for i in items if i['source'] == 'compose' and i['version'] == 'lock_S1aowner1']
assert [i['kind'] for i in refused] == ['clearance'] and not any(i in compose_report.delivered(run, items) for i in refused)
delivery = rj(run / 'compose/shots/delivery.json')
assert delivery['S1']['kit'] == ['lock_S1a'] and 'owner1_CC' not in delivery['S1']['session'], delivery['S1']
assert len(frames(run)) == 24
print('owner_compose broken: %s; the elected set stayed and %d frames were delivered' % (t['why'], len(frames(run))), run)
