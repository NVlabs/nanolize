# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A scene that continues a delivered one and is revised from notes, on a CPU with stand-in sessions (see _revise.py).

Six runs continue the same delivered scene of two shots.
  one    S1 has a note for two sessions; S2 has none. One revision passes the keep rule and is kept, the other does what
         the note asks and fits the film less. S1 is rendered again with the delivered finish; S2 is not touched: no
         session, no lock, no render, its delivered frames stand, and the film is cut from both.
  none   both shots have notes and no revision is kept: one does not do what the note asks, one breaks a rule, one
         hands in the delivered shot unchanged, one only ties. The delivered frames stand everywhere, nothing is
         rendered, the film is cut, and the record says why for each.
  held   a revision that moved the camera is thrown away where the note does not unlock the camera (its words, which
         speak of the camera, unlock nothing and are on record), and compared where the line `unlock` names it; here
         the shot kept as delivered comes first in the plan, the rendered one second.
  close  a note that names a kind of element that easily goes wrong: the close look at the delivered version and at
         the revision, as a report and as a gate.
The delivered run has the same bytes and times afterwards."""
import json
import re
import sys
from pathlib import Path

from _revise import tree, root, scene, delivered, continued, tree_print, rj, sha, frames, tasks, events

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence

base = root('revise_scene')
src = delivered(base)
before = tree_print(src)
was = frames(src)
final = rj(src / 'stage/5b-look.json')['shots']
assert final['S1'].get('look'), 'the delivered S1 has no finish: the test would not see it applied again'


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]
    assert sorted(p.stem for p in (run / 'stage').glob('*.json')) == ['0-adopt', '1-lead', '2-build', '3-look', '5-revise', '6-farm', '7-film'], out[-2000:]
    film = rj(run / 'stage/7-film.json')
    assert film['frames'] == 24 and not film.get('partial') and all(v['rc'] == 0 for v in film['files'].values()), film
    plan = rj(run / 'farm/plan.json')
    evidence.farm(run / 'farm/out', plan['groups'], [128, 72])
    return rj(run / 'stage/5-revise.json'), plan, rj(run / 'revise.json')


def chunks(run):
    return sorted(json.loads(p.read_text())['group'][1] for p in (run / 'farm/todo').glob('*.json'))


def cand(r, name):
    return next(c for c in r['candidates'] if c['name'] == name)


# ---------------------------------------------------------------- one: a note, two sessions, one revision kept
run = base / 'one'
note = 'candidates: 2\n\nThe shot is too dark: lift it by a third of a stop.\n'
rc, out = scene(run, continued(run, src), notes=dict(S1=note), votes={'S1rva': ['after', 'tie'], 'S1rvb': ['after', 'before']})
st, plan, rec = ended(run, rc, out)
names = tasks(run)
assert {'lock_S1dl', 'S1rva', 'S1rvb', 'lock_S1rva', 'lock_S1rvb', 'lk_S1_%s' % final['S1']['look']} <= set(names), names
assert not [n for n in names if 'S2' in n], 'a shot without a note was worked on: %s' % [n for n in names if 'S2' in n]
seats = lambda letter: [n for n in names if re.fullmatch(r'rj%s_S1_(f[123]|strip)_[01]' % letter, n)]      # without the control twins (k) and seats asked again (r)
assert len(seats('a')) == 8 and len(seats('b')) == 8, names   # 4 views x 2 judges each
f1, f2, r1, r2 = st['shots']['S1'], st['shots']['S2'], st['revise']['S1'], st['revise']['S2']
assert f1['version'] == 'S1rva' and f1['revised'] and not f1['adopted'] and f1['look'] == final['S1']['look'] and f1['look_spec'] == final['S1']['look_spec'], f1
assert Path(f1['blend']).parent == run / 's' / ('lk_S1_%s' % f1['look']) / 'work/out' and f1['delivered'] == final['S1']['version'], f1
assert {k: v for k, v in f2.items() if k != 'protect'} == dict(version=final['S2']['version'], adopted=True, revised=False, fixed=False, look=final['S2'].get('look'),
                                                              look_spec=final['S2'].get('look_spec'), timing=final['S2'].get('timing')), f2
assert r1['state'] == 'revised' and r1['version'] == 'S1rva' and r2 == dict(state='kept as delivered', why='no note', version=final['S2']['version'], frames=12), (r1, r2)
a, b = cand(r1, 'S1rva'), cand(r1, 'S1rvb')
assert a['result'] == 'kept' and a['votes'] == dict(asked=dict(delivered=0, revision=8, tie=0), fits=dict(delivered=0, revision=0, tie=8)), a
assert b['passes'] is False and 'fits the film less' in b['result'] and b['votes']['fits'] == dict(delivered=8, revision=0, tie=0), b
assert a['modules'] == ['shot_s1.py', 'shot_s1_revise.py'] and len(a['reasons']) == 8, a           # a helper module of its own shot is taken
assert r1['finish'] == dict(look=final['S1']['look'], task='lk_S1_%s' % final['S1']['look'], ok=True) and r1['hints']['candidates'] == 2, r1
assert r1['holds'] == ['camera', 'shutter', 'focus'] and r1['may_change'] == [], r1
# the sessions got the note, the delivered shot and its proofs; the judges got the note
for name in ('S1rva', 'S1rvb'):
    d = run / 's' / name
    prompt = (d / 'PROMPT.md').read_text()
    assert 'revise session for `S1`' in prompt and 'camera, shutter, focus' in prompt and 'More than one session works on this note' in prompt, name
    w = d / 'work'
    assert (w / 'NOTE.md').read_text() == 'The shot is too dark: lift it by a third of a stop.\n' and (w / 'proof/strip.png').exists(), name
assert 'the smallest change' in (run / 's/S1rva/PROMPT.md').read_text() and 'serves the shot best' in (run / 's/S1rvb/PROMPT.md').read_text()
assert 'The shot is too dark: lift it by a third of a stop.' in (run / 's/rja_S1_strip_0/PROMPT.md').read_text()
# the farm: one group per shot; only the revised shot has chunks; the delivered frames of the other stand
g1, g2 = plan['groups']
assert (g1['sid'], g1['version'], g1.get('adopted'), g1['blend']) == ('S1', 'S1rva', None, f1['blend']) and g1['frames'] == 12, g1
arec = rj(run / 'adopt/record.json')
assert g2['adopted'] == dict(frames_sha256=arec['shots']['S2']['frames_sha256'], source=str(src)) and g2['expect_s'] == 0 and g2['version'] == final['S2']['version'], g2
assert set(chunks(run)) == {'S1'} and plan['chunks'] == len(chunks(run)) > 0, (chunks(run), plan['chunks'])
now, away = frames(run), frames(run, 'delivered')
assert sorted(now) == sorted(was) and {k: v for k, v in now.items() if k[0] == '2'} == {k: v for k, v in was.items() if k[0] == '2'}, 'the delivered frames of S2 changed'
assert all(now[k] != was[k] for k in now if k[0] == '1') and away == {k: v for k, v in was.items() if k[0] == '1'}, 'the delivered frames of S1 are not set aside whole'
assert all(rj(run / 'farm/out' / k.replace('png', 'json')).get('adopted_from') == str(src / 'farm/out' / k) for k in now if k[0] == '2')
assert not any(rj(run / 'farm/out' / k.replace('png', 'json')).get('adopted_from') for k in now if k[0] == '1')
farm = rj(run / 'stage/6-farm.json')
assert farm['frames'] == 24 and farm['chunks'] == plan['chunks'] and farm['price']['by_shot']['S2']['source'] == 'adopted', farm['price']
need = rj(run / 'farm_need.json')
assert need['by_shot']['S2']['open_s'] == 0 and need['by_shot']['S1']['open_s'] > 0 and need['plan_gpu_hours'] == g1['expect_s'] * 12 / 3600, need
# the record: what a later reader needs for a before/after pair
assert rec['revised'] == ['S1'] and rec['shots']['S1']['rendered'] == 12 and rec['shots']['S2']['rendered'] == 0 and rec['source'] == str(src), rec
pair = rec['shots']['S1']['pair']
for side in ('before', 'after'):
    assert all(Path(p).is_file() for p in pair[side].values()) and Path(pair['frames'][side]).is_file(), (side, pair)
assert Path(pair['frames']['before']) == run / 'farm/delivered/1006.png' and Path(pair['frames']['after']) == run / 'farm/out/1006.png', pair
assert sha(pair['before']['mid']) != sha(pair['after']['mid']) and 'lock_S1dl' in pair['before']['strip'] and 'lock_S1rva' in pair['after']['strip']
ev = events(run, 'revise')
assert [(e['shot'], e['state'], e['version']) for e in ev] == [('S1', 'revised', 'S1rva')], ev
assert tree_print(src) == before, 'the delivered run was changed'
print('one: S1 revised (S1rva kept, S1rvb fits the film less), S2 kept as delivered and not touched; %d tasks' % len(names), flush=True)

# ---------------------------------------------------------------- none: no revision is kept, for four different reasons
run = base / 'none'
LAST = 'If no version is closer to this than the delivered shot, the delivered shot stays.'
LONG = 'The box is too plain. ' + 'Give its lid a worn edge and a dent on the side that faces the lamp, no deeper than a thumb. ' * 18 + LAST      # longer than a page
rc, out = scene(run, continued(run, src, fix_cands=1), notes=dict(S1='candidates: 3\nstage: motion\n\nThe cube should rise faster.', S2=LONG),
                votes={'S1rva': ['before', 'tie'], 'S2rva': ['tie', 'after']}, more=dict(fail=['lock_S1rvb'], nochange=['S1rvc']))
st, plan, rec = ended(run, rc, out)
r1, r2 = st['revise']['S1'], st['revise']['S2']
assert r1['state'] == r2['state'] == 'kept as delivered' and not any(f['revised'] for f in st['shots'].values()), (r1, r2)
assert 'does what the note asks' in cand(r1, 'S1rva')['result'] and 'newly failed rules' in cand(r1, 'S1rvb')['result'], r1['candidates']
assert cand(r1, 'S1rvc')['result'] == 'no change delivered' and 'does what the note asks' in cand(r2, 'S2rva')['result'], (r1['candidates'], r2['candidates'])
assert all(c['name'] in r1['why'] for c in r1['candidates']) and r1['hints']['stage'] == 'motion' and r2['hints']['candidates'] == 1
assert 'The note is about how things move' in (run / 's/S1rva/PROMPT.md').read_text() and 'The note asks for a correction' not in (run / 's/S1rva/PROMPT.md').read_text()
assert 'The note asks for a correction' in (run / 's/S2rva/PROMPT.md').read_text() and 'More than one session' not in (run / 's/S2rva/PROMPT.md').read_text()
# a note longer than a page: its author and its judges read all of it, to its last sentence (the judges were given its first 1500 characters before)
assert len(LONG) > 1500 and (run / 's/S2rva/work/NOTE.md').read_text().rstrip().endswith(LAST) and LAST in (run / 's/rja_S2_strip_0/PROMPT.md').read_text()
names = tasks(run)
assert 'lock_S1rvc' not in names and not [n for n in names if n.startswith(('rjb_', 'rjc_', 'lk_'))], names      # no lock without a change, no vote after a gate, no finish
assert all(g.get('adopted') for g in plan['groups']) and plan['chunks'] == 0 and chunks(run) == [] and not (run / 'farm/delivered').exists(), plan
assert frames(run) == was and rj(run / 'stage/6-farm.json')['workers'] == 0
assert [st['shots'][s]['version'] for s in ('S1', 'S2')] == [final[s]['version'] for s in ('S1', 'S2')]
assert all(Path(st['shots'][s]['blend']).parent == run / 's' / ('lock_%sdl' % s) / 'work/out' for s in ('S1', 'S2'))      # locked here, for whoever works on it
assert rec['revised'] == [] and all(e['rendered'] == 0 for e in rec['shots'].values()) and Path(rec['shots']['S1']['pair']['frames']['before']).is_file()
assert sorted((e['shot'], e['state']) for e in events(run, 'revise')) == [('S1', 'kept as delivered'), ('S2', 'kept as delivered')]
assert rj(run / 'farm_forecast.json')['gpu_hours'] == 0, rj(run / 'farm_forecast.json')
print('none: no revision kept (not what the note asks, a rule broken, no change, a tie); nothing rendered, the film cut from the delivered frames', flush=True)

# ---------------------------------------------------------------- held: what was protected when the shot was delivered
run = base / 'held'
rc, out = scene(run, continued(run, src), notes=dict(S1='Lift the exposure a little; the cube should come towards the camera.', S2='candidates: 0\n\nwords on this shot'),
                votes={'*': ['after', 'tie']}, more=dict(camera={'lock_S1rva': [0, 1, 0]}))
st, plan, rec = ended(run, rc, out)
r1 = st['revise']['S1']
assert r1['state'] == 'kept as delivered' and 'protected' in cand(r1, 'S1rva')['result'] and '(camera)' in cand(r1, 'S1rva')['result'], r1
# the words of the note speak of the camera and unlock nothing: it holds, and the record and the log say what was read
assert r1['hints']['unlock'] == [] and r1['may_change'] == [] and 'camera' in r1['holds'], r1
assert len(r1['read']) == 1 and 'speaks of the camera' in r1['read'][0] and '`unlock: camera`' in r1['read'][0] and rec['shots']['S1']['read'] == r1['read'], r1['read']
assert 'note of S1: the text speaks of the camera' in (run / 'sched.log').read_text()
assert 'none of them' in (run / 's/S1rva/PROMPT.md').read_text() and 'The words of the note unlock nothing' in (run / 's/S1rva/PROMPT.md').read_text()
assert st['revise']['S2']['why'] == 'no session was asked for' and 'lock_S2dl' in tasks(run) and not [n for n in tasks(run) if n.startswith(('S2rv', 'rj'))], tasks(run)
run = base / 'named'
rc, out = scene(run, continued(run, src), notes=dict(S2='unlock: camera\n\nPush the camera in a little closer.'), votes={'*': ['after', 'tie']},
                more=dict(camera={'lock_S2rva': [0, 1, 0]}))
st, plan, rec = ended(run, rc, out)
r2 = st['revise']['S2']
assert r2['state'] == 'revised' and r2['may_change'] == ['camera'] and r2['holds'] == ['shutter', 'focus'] and cand(r2, 'S2rva')['result'] == 'kept', r2
assert r2['read'] == [] and 'unlocked by name:\ncamera.' in (run / 's/S2rva/PROMPT.md').read_text(), r2['read']
g1, g2 = plan['groups']
assert g1.get('adopted') and not g2.get('adopted') and set(chunks(run)) == {'S2'} and plan['chunks'] == len(chunks(run)), plan
names = sorted(p.name for p in (run / 'farm/todo').glob('*.json'))
assert all(n.startswith('g01_') for n in names) and names[0].startswith('g01_c0000_'), names        # the first group has no chunk: the numbering starts with the second
now = frames(run)
assert {k: v for k, v in now.items() if k[0] == '1'} == {k: v for k, v in was.items() if k[0] == '1'} and all(now[k] != was[k] for k in now if k[0] == '2')
assert frames(run, 'delivered') == {k: v for k, v in was.items() if k[0] == '2'}

# ---------------------------------------------------------------- close: a note about an element that easily goes wrong
# Both families look at the element in the delivered version and in the revision that would be kept. As a report the
# look is recorded and changes nothing; as a gate a revision in which every family rejects what it did not reject in
# the delivered version is not kept, and the next one that passes the keep rule is looked at.
NOTE = 'candidates: 2\nrisk: hand\n\nThe hand should close around the lever.\n'
for mode, kept, more in (('report', 'S1rva', dict(close=['S1rva'])), ('gate', 'S1rvb', dict(worse=['S1rva']))):
    run = base / ('close-' + mode)
    rc, out = scene(run, continued(run, src, revise_close=mode, assets=True, closeup_hand=True), notes=dict(S1=NOTE), votes={'*': ['after', 'tie']}, more=more)
    st, plan, rec = ended(run, rc, out)
    r1 = st['revise']['S1']
    names = tasks(run)
    assert st['close_delivered'] == ['S1'] and r1['hints']['risk'] == ['hand'] and r1['state'] == 'revised' and r1['version'] == kept, (mode, r1)
    assert [n for n in names if n.startswith('close_S1dl_t0_')] and [n for n in names if n.startswith('close_S1rva_t0_')], names
    a = cand(r1, 'S1rva')
    assert (run / 's/S1rva/work/NOTE.md').read_text().startswith('The hand should close around the lever.')
    assert '`~/kit/closeup/README.md`' in (run / 's/S1rva/PROMPT.md').read_text(), 'the session is not pointed to the kit for the element its note names'
    if mode == 'report':                             # the judges of the one family here reject the hand in the revision: recorded, and kept
        assert a['result'] == 'kept' and a['close'] == dict(delivered={'t0': 'none'}, revision={'t0': 'advise'}, worse=[]), a
        assert not [n for n in names if n.startswith('close_S1rvb_')], names        # only the one that would be kept is looked at
    else:
        b = cand(r1, 'S1rvb')
        assert 'the close look rejects' in a['result'] and a['passes'] and a['close']['worse'] == ['t0'] and b['result'] == 'kept', (a, b)
        assert b['close']['worse'] == [] and [n for n in names if n.startswith('close_S1rvb_t0_')] and plan['groups'][0]['version'] == 'S1rvb', (b, names)
assert tree_print(src) == before, 'the delivered run was changed'
print('revise_scene ok: kept shots untouched, noted shots revised, the keep rule both ways, no candidate passes, protected values held, the close look as report and as gate')
