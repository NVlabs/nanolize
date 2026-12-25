# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A second, informed attempt for a note whose revision is not kept, on a CPU with stand-in sessions (see _revise.py).

A note file may carry fallback parts, each after a line `--- fallback ---`: a note of its own with its own first
lines. With `revise_rounds` 2 or 3 a shot none of whose revisions is kept takes one more round from the next part,
from the delivered version again, told what the gates and the judges said against the revisions before.

  kept     the revision of S1 does not do what its note asks; the fallback's revision does and is kept. The other
           shot of the scene has a note without a fallback and is revised in the first round: it is not asked
           anything a second time.
  fails    the fallback's revision is not kept either, and `revise_rounds` 2 leaves the second fallback part
           untried: the delivered version stands, nothing of the shot is rendered, every round is on record.
  three    `revise_rounds` beyond the ceiling is 3: the third round's revision is kept, and it was told of both
           rounds before it.
  unlock   only the fallback part unlocks the camera: the revision of the first round that moved the camera is
           thrown away unseen, the one of the second round is compared and kept.
  finish   the revision kept in the first round cannot carry the delivered finish: it is not kept, and the
           fallback round follows.
  default  without `revise_rounds` the fallback part is not tried, the session of the note sees nothing of it, and
           what is asked is what a note file without the part asks.
  restart  the `kept` scene, killed in and around its second round: the same choices, tasks and frames."""
import json
import signal
from pathlib import Path

from _revise import tree, root, scene, delivered, continued, tree_print, rj, frames, tasks, events

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence

base = root('revise_rounds')
src = delivered(base)
before = tree_print(src)
was = frames(src)
final = rj(src / 'stage/5b-look.json')['shots']
LOOK = final['S1'].get('look')
assert LOOK, 'the delivered S1 has no finish: the test would not see it applied again'
MAIN, BACK, THIRD = 'The shot is too dark: lift it by a third of a stop.', 'Leave the exposure. Warm the light on the cube instead.', 'Only darken the wall behind the cube.'
NOTE = '%s\n\n--- fallback ---\n\n%s\n' % (MAIN, BACK)
NOTE3 = NOTE + '--- fallback ---\ncandidates: 2\n\n%s\n' % THIRD
PLAIN = 'The box is too plain.'


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]
    film = rj(run / 'stage/7-film.json')
    assert film['frames'] == 24 and not film.get('partial') and all(v['rc'] == 0 for v in film['files'].values()), film
    plan = rj(run / 'farm/plan.json')
    evidence.farm(run / 'farm/out', plan['groups'], [128, 72])
    return rj(run / 'stage/5-revise.json'), plan, rj(run / 'revise.json')


def cand(r, name):
    return next(c for c in r['candidates'] if c['name'] == name)


prompt = lambda run, name: (run / 's' / name / 'PROMPT.md').read_text()
page = lambda run, name: (run / 's' / name / 'work/NOTE.md').read_text()
seats = lambda names, tag, sid: [n for n in names if n.startswith('%s_%s_' % (tag, sid))]
MARK = '**This is attempt'

# ---------------------------------------------------------------- kept: the fallback's revision is kept
run = base / 'kept'
VOTES = {'S1rva': ['before', 'tie'], 'S1rv2a': ['after', 'tie'], 'S2rva': ['after', 'tie']}
rc, out = scene(run, continued(run, src, revise_rounds=2), notes=dict(S1=NOTE, S2=PLAIN), votes=VOTES)
st, plan, rec = ended(run, rc, out)
names = tasks(run)
r1, r2 = st['revise']['S1'], st['revise']['S2']
assert {'S1rva', 'lock_S1rva', 'S1rv2a', 'lock_S1rv2a', 'S2rva', 'lock_S2rva', 'lk_S1_' + LOOK} <= set(names) and seats(names, 'rja', 'S1') and seats(names, 'rj2a', 'S1'), names
assert not [n for n in names if n.startswith(('S2rv2', 'lock_S2rv2', 'rj2a_S2', 'S1rv3', 'lk_S1_%s_r' % LOOK))], names          # the other shot takes no second round
assert r1['state'] == 'revised' and r1['version'] == 'S1rv2a' and st['shots']['S1']['version'] == 'S1rv2a' and st['shots']['S1']['revised'], r1
assert [(c['name'], c['round']) for c in r1['candidates']] == [('S1rva', 1), ('S1rv2a', 2)] and cand(r1, 'S1rv2a')['result'] == 'kept', r1['candidates']
assert 'does what the note asks' in cand(r1, 'S1rva')['result'] and cand(r1, 'S1rva')['votes']['asked'] == dict(delivered=8, revision=0, tie=0)
one, two = r1['rounds']
assert (one['round'], one['part'], one['candidates'], one['kept']) == (1, 'note', ['S1rva'], None) and 'S1rva' in one['why'] and 'hints' not in one, one
assert (two['round'], two['part'], two['candidates'], two['kept']) == (2, 'fallback 1', ['S1rv2a'], 'S1rv2a') and two['hints']['candidates'] == 1 and two['read'] == [], two
assert two['holds'] == r1['holds'] == ['camera', 'shutter', 'focus'] and two['may_change'] == [] and r1['fallbacks'] == dict(parts=1, tried=1), (two, r1['fallbacks'])
assert rec['shots']['S1']['rounds'] == r1['rounds'] and rec['revised'] == ['S1', 'S2'] and rec['shots']['S1']['rendered'] == 12
# the shot without a fallback part: revised in the first round, with the record it always had
assert r2['state'] == 'revised' and r2['version'] == 'S2rva' and 'rounds' not in r2 and 'fallbacks' not in r2 and 'round' not in r2['candidates'][0], r2
# the first round saw the note and nothing of the fallback; the second saw the fallback first and what was said against the first
assert page(run, 'S1rva') == MAIN + '\n' and MARK not in prompt(run, 'S1rva') and 'attempt' not in prompt(run, 'S2rva')
text = page(run, 'S1rv2a')
assert text.startswith(BACK + '\n') and (run / 'revise/S1/NOTE2.md').read_text() == text, text
assert 'Earlier attempts at this shot' in text and 'Attempt 1 worked from this note:\n\n> ' + MAIN in text and '--- fallback' not in text, text
line = next(x for x in text.splitlines() if x.startswith('- S1rva: '))
assert 'the judges do not find that it does what the note asks (0 for the revision, 8 for the delivered version, 0 ties)' in line, line
assert 'Judges who preferred the delivered shot wrote: "' in line and len(line) < 1200, line
p = prompt(run, 'S1rv2a')
assert MARK + ' 2 at this shot.**' in p and 'under "Earlier attempts"' in p and 'revise session for `S1`' in p, p[-2500:]
assert BACK in prompt(run, seats(names, 'rj2a', 'S1')[0]) and MAIN not in prompt(run, seats(names, 'rj2a', 'S1')[0])      # the judges of a round get its note
assert MAIN in prompt(run, seats(names, 'rja', 'S1')[0]) and BACK not in prompt(run, seats(names, 'rja', 'S1')[0])
# from the delivered version again: the second round's session got the delivered shot, not the first revision
got = list((run / 's/S1rv2a/inputs').rglob('shot_s1.py'))
assert len(got) == 1 and got[0].read_bytes() == (run / 'adopt/shots/S1/shot_s1.py').read_bytes() and not list((run / 's/S1rv2a/inputs').rglob('shot_s1_revise.py')), got
g1, g2 = plan['groups']
assert (g1['sid'], g1['version'], g1.get('adopted')) == ('S1', 'S1rv2a', None) and (g2['sid'], g2['version'], g2.get('adopted')) == ('S2', 'S2rva', None), plan['groups']
assert Path(st['shots']['S1']['blend']).parent == run / 's' / ('lk_S1_' + LOOK) / 'work/out' and r1['finish']['ok'], st['shots']['S1']
ev = {e['shot']: e for e in events(run, 'revise')}
assert ev['S1']['rounds'] == 2 and ev['S1']['version'] == 'S1rv2a' and 'rounds' not in ev['S2'], ev
assert 'note of S1' not in (run / 'sched.log').read_text() and 'forecast at 0-adopt not written' not in (run / 'sched.log').read_text()
print('kept: S1rva is not what the note asks, the fallback round S1rv2a is kept (told why S1rva failed); S2 revised in the first round; %d tasks' % len(names), flush=True)


def picks(run):
    st, plan = rj(run / 'stage/5-revise.json'), rj(run / 'farm/plan.json')
    return dict(shots={s: (f['version'], f['revised'], f.get('look')) for s, f in st['shots'].items()},
                revise={s: (r['state'], [(c['name'], c.get('round'), c.get('result'), c.get('votes')) for c in r.get('candidates') or []],
                            [(e['round'], e['part'], e['candidates'], e['kept']) for e in r.get('rounds') or []], r.get('fallbacks')) for s, r in st['revise'].items()},
                plan=[(g['sid'], g['version'], bool(g.get('adopted'))) for g in plan['groups']], frames=frames(run), delivered=frames(run, 'delivered'), tasks=tasks(run),
                notes={p.name: p.read_text() for p in sorted((run / 'revise').glob('*/NOTE*.md'))}, record=rj(run / 'revise.json')['revised'])


want = picks(run)

# ---------------------------------------------------------------- fails: no round's revision is kept
run = base / 'fails'
rc, out = scene(run, continued(run, src, revise_rounds=2), notes=dict(S1=NOTE3), votes={'S1rva': ['before', 'tie'], 'S1rv2a': ['tie', 'tie']})
st, plan, rec = ended(run, rc, out)
names, r1 = tasks(run), st['revise']['S1']
assert r1['state'] == 'kept as delivered' and st['shots']['S1']['version'] == final['S1']['version'] and not st['shots']['S1']['revised'], r1
assert 'S1rva' in r1['why'] and 'S1rv2a' in r1['why'] and [e['kept'] for e in r1['rounds']] == [None, None] and 'S1rv2a' in r1['rounds'][1]['why'], r1
assert r1['fallbacks'] == dict(parts=2, tried=1, not_tried='`revise_rounds` is 2') and not [n for n in names if n.startswith(('S1rv3', 'lk_'))], (r1['fallbacks'], names)
assert all(g.get('adopted') for g in plan['groups']) and plan['chunks'] == 0 and frames(run) == was and rec['revised'] == [] and rec['shots']['S1']['rendered'] == 0
assert [(e['shot'], e['state'], e.get('rounds')) for e in events(run, 'revise') if e['shot'] == 'S1'] == [('S1', 'kept as delivered', 2)]
print('fails: neither round is kept, the second fallback part is not tried (`revise_rounds` 2): the delivered version stands, nothing rendered', flush=True)

# ---------------------------------------------------------------- three: the ceiling, and a third round that is told of both before it
run = base / 'three'
rc, out = scene(run, continued(run, src, revise_rounds=9), notes=dict(S1=NOTE3),
                votes={'S1rva': ['before', 'tie'], 'S1rv2a': ['tie', 'tie'], 'S1rv3a': ['after', 'after'], 'S1rv3b': ['after', 'tie']}, more=dict(fail=['lock_S1rv2a']))
st, plan, rec = ended(run, rc, out)
names, r1 = tasks(run), st['revise']['S1']
assert r1['state'] == 'revised' and r1['version'] == 'S1rv3a' and r1['fallbacks'] == dict(parts=2, tried=2) and not [n for n in names if n.startswith('S1rv4')], r1
assert [(e['part'], e['candidates'], e['kept']) for e in r1['rounds']] == [('note', ['S1rva'], None), ('fallback 1', ['S1rv2a'], None), ('fallback 2', ['S1rv3a', 'S1rv3b'], 'S1rv3a')]
assert 'newly failed rules' in cand(r1, 'S1rv2a')['result'] and not seats(names, 'rj2a', 'S1') and seats(names, 'rj3a', 'S1') and seats(names, 'rj3b', 'S1'), names
assert cand(r1, 'S1rv3b')['result'] == 'passes the keep rule; another candidate is kept' and r1['rounds'][2]['hints']['candidates'] == 2
text = page(run, 'S1rv3a')
assert text.startswith(THIRD + '\n') and 'Attempt 1 worked from this note:\n\n> ' + MAIN in text and 'Attempt 2 worked from this note:\n\n> ' + BACK.split('\n')[0] in text, text
assert '- S1rv2a: rejected: newly failed rules' in text and '- S1rva: the judges do not find' in text and page(run, 'S1rv3b') == text
assert MARK + ' 3 at this shot.**' in prompt(run, 'S1rv3a') and 'More than one session works on this note' in prompt(run, 'S1rv3b')
print('three: `revise_rounds` 9 is 3; the third round (two sessions) is told of both rounds before it, and S1rv3a is kept', flush=True)

# ---------------------------------------------------------------- unlock: only the fallback part unlocks the camera
run = base / 'unlock'
rc, out = scene(run, continued(run, src, revise_rounds=2), notes=dict(S1='Lift the exposure a little.\n--- fallback ---\nunlock: camera\n\nPush the camera in a little closer.\n'),
                votes={'*': ['after', 'tie']}, more=dict(camera={'lock_S1rva': [0, 1, 0], 'lock_S1rv2a': [0, 1, 0]}))
st, plan, rec = ended(run, rc, out)
names, r1 = tasks(run), st['revise']['S1']
assert 'does not unlock (camera)' in cand(r1, 'S1rva')['result'] and not seats(names, 'rja', 'S1') and cand(r1, 'S1rv2a')['result'] == 'kept' and r1['version'] == 'S1rv2a', r1
assert r1['may_change'] == [] and r1['hints']['unlock'] == [] and 'camera' in r1['holds'], r1                     # the note itself unlocks nothing, and says so
two = r1['rounds'][1]
assert two['may_change'] == ['camera'] and two['holds'] == ['shutter', 'focus'] and two['hints']['unlock'] == ['camera'] and two['read'] == [], two
assert 'none of them' in prompt(run, 'S1rva') and 'unlocked by name:\ncamera.' in prompt(run, 'S1rv2a')
assert '- S1rva: rejected: it changed what is protected and the note does not unlock (camera).' in page(run, 'S1rv2a'), page(run, 'S1rv2a')
print('unlock: the camera is unlocked by the fallback part only: S1rva thrown away for moving it, S1rv2a compared and kept', flush=True)

# ---------------------------------------------------------------- finish: a kept revision that cannot carry the delivered finish
run = base / 'finish'
rc, out = scene(run, continued(run, src, revise_rounds=2), notes=dict(S1=NOTE, S2=PLAIN), votes={'*': ['after', 'tie']}, more=dict(nofinish=['lk_S1_' + LOOK]))
st, plan, rec = ended(run, rc, out)
names, r1 = tasks(run), st['revise']['S1']
assert 'the delivered finish (%s) could not be applied' % LOOK in cand(r1, 'S1rva')['result'] and cand(r1, 'S1rv2a')['result'] == 'kept' and r1['version'] == 'S1rv2a', r1
assert r1['rounds'][0]['kept'] is None and 'could not be applied' in r1['rounds'][0]['why'] and r1['rounds'][1]['kept'] == 'S1rv2a', r1['rounds']
task = 'lk_S1_%s_r2' % LOOK
assert task in names and r1['finish'] == dict(look=LOOK, task=task, ok=True) and Path(st['shots']['S1']['blend']).parent == run / 's' / task / 'work/out', (names, r1['finish'])
assert 'could not be applied to it' in page(run, 'S1rv2a') and st['revise']['S2']['version'] == 'S2rva' and plan['groups'][0]['version'] == 'S1rv2a'
print('finish: S1rva wins its vote and cannot carry the finish; the fallback round follows and S1rv2a is kept with the finish', flush=True)

# ---------------------------------------------------------------- default: one round, as it was
run, bare = base / 'default', base / 'default-plain'
V1 = {'S1rva': ['before', 'tie'], 'S2rva': ['after', 'tie']}
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE, S2=PLAIN), votes=V1)
st, plan, rec = ended(run, rc, out)
rc, out = scene(bare, continued(bare, src), notes=dict(S1=MAIN + '\n', S2=PLAIN), votes=V1)
st0, plan0, rec0 = ended(bare, rc, out)
r1, r0 = st['revise']['S1'], st0['revise']['S1']
assert tasks(run) == tasks(bare) and not [n for n in tasks(run) if 'rv2' in n or n.startswith('rj2')], tasks(run)
assert r1['state'] == 'kept as delivered' and r1['fallbacks'] == dict(parts=1, tried=0, not_tried='`revise_rounds` is 1') and [e['part'] for e in r1['rounds']] == ['note'], r1
assert page(run, 'S1rva') == page(bare, 'S1rva') == MAIN + '\n' and not (run / 'revise/S1/NOTE2.md').exists()
same = lambda a, b: a.replace(str(run), 'RUN') == b.replace(str(bare), 'RUN')
for name in tasks(run):
    if (run / 's' / name / 'PROMPT.md').exists():
        assert same(prompt(run, name), prompt(bare, name)), 'a note with a fallback part that is not tried asks something else: %s' % name
plain = lambda r: {k: v for k, v in r.items() if k not in ('rounds', 'fallbacks', 'note', 'note_sha256', 'pair', 'delivered', 'candidates')}
assert plain(r1) == plain(r0) and [(c['name'], c['result'], c['votes']) for c in r1['candidates']] == [(c['name'], c['result'], c['votes']) for c in r0['candidates']]
assert st['revise']['S2'].keys() == st0['revise']['S2'].keys() and 'rounds' not in r0 and 'round' not in r0['candidates'][0] and r1['candidates'][0]['round'] == 1
print('default: without `revise_rounds` the fallback part is not tried and the run asks what a note without the part asks', flush=True)

# ---------------------------------------------------------------- restart: killed in and around the second round
run = base / 'killed'
cfg = continued(run, src, revise_rounds=2)
for k in ('S1rva', 'S1rv2a', 'lock_S1rv2a', 'before_5-revise'):
    rc, out = scene(run, cfg, notes=dict(S1=NOTE, S2=PLAIN), votes=VOTES, kill=k)
    assert rc == -signal.SIGKILL and 'KILL' in out, (k, rc, out[-3000:])
    assert not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), k
    if k == 'S1rv2a':                                # between the rounds: the first is decided, the note of the second is written
        assert (run / 'revise/S1/NOTE2.md').is_file() and 'lock_S1rv2a' not in tasks(run)
rc, out = scene(run, cfg, notes=dict(S1=NOTE, S2=PLAIN), votes=VOTES)
st, plan, rec = ended(run, rc, out)
got = picks(run)
for key in want:
    assert got[key] == want[key], (key, got[key], want[key])
assert tree_print(src) == before, 'the delivered run was changed'
print('revise_rounds ok: fallback kept, fallback fails, three rounds, unlock in the fallback only, a finish that fails, the default, and four kills (the same %d tasks)' % len(want['tasks']))
