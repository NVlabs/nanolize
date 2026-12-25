# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""How kit/closeup reaches a session (kits.py and its one call in the scheduler's role texts).

1. The scheduler's own role(): with a contract that tags nothing, every role text is byte for byte what it is with
   the note switched off; with a hand tagged in one package of one shot, only that package's builders, that shot's
   shot, fix and revise sessions and the motion sessions are pointed to the kit's README, and nobody else's text changes.
2. kits.note alone: what the kit offers follows the kind of the tag and the run's `assets` switch; a tag of a kind
   no kit is for, a broken declaration, a missing contract or README all give an empty note, never an error.
3. A whole stand-in scene (see _scene.py): the tree as it is and a copy without kit/closeup hand out the same
   sessions with the same prompts and the same tasks with the same commands.
4. One list: the kit's README does not carry a copy of the facts a hand is checked against (judge/close/hand.json).
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403  (a private run: tree, root, run, write, module)

import c2vtree             # noqa: E402
import kits                # noqa: E402

s = module('sched')
ROLES = sorted(p.name for p in (tree / 'roles').glob('*.md'))
assert {'BUILDER.md', 'R2.md', 'SHOT.md', 'FIX.md', 'MOTION.md', 'LEAD.md'} <= set(ROLES)
assert set(kits.SCOPE) <= set(ROLES), 'a role named in kits.SCOPE does not exist'
plain = dict(shots=[dict(id='S1', frames=9, size='wide', intent='sky', moves=[], must_see=['AA']),
                    dict(id='S2', frames=12, size='close', intent='the knob is turned', moves=[], must_see=['BB'])],
             resolution=[256, 144], fps=24, hero='BB', title='t')
tagged = json.loads(json.dumps(plain))
tagged['shots'][1]['targets'] = [dict(part='BB_hand', risk='hand', what='the right hand on the knob', mode='direct'),
                                 dict(part='AA_lamp', mode='direct'),
                                 dict(box=[.2, .2, .6, .8], risk='text', what='the dial')]
CASES = [('BB', 'S2'), ('AA', 'S2'), ('BB', 'S1'), ('AA', 'S1')]


def texts(contract, on=True):
    """Every role text for every package and shot, as the scheduler makes them."""
    write(s.HAND / 'contracts.json', contract)
    keep = s.kits.note
    if not on:
        s.kits.note = lambda *a, **k: ''
    try:
        with open(os.devnull, 'w') as null:             # unfilled placeholders are logged; they are the same in both
            old, sys.stdout = sys.stdout, null
            try:
                return {(r, pid, sid): s.role(r, ID=pid, LID=pid.lower(), SID=sid, LSID=sid.lower()) for r in ROLES for pid, sid in CASES}
            finally:
                sys.stdout = old
    finally:
        s.kits.note = keep


s.CFG['assets'] = s.CFG['closeup_hand'] = True         # the hand itself is offered only where both are on
base = texts(plain, on=False)
assert texts(plain) == base, 'a contract without a tag changed a role text'
assert texts(tagged, on=False) == base
got = texts(tagged)
told = {k for k in got if got[k] != base[k]}
want = ({('BUILDER.md', 'BB', sid) for sid in ('S1', 'S2')} | {('R2.md', 'BB', sid) for sid in ('S1', 'S2')} |
        {(r, pid, 'S2') for r in ('SHOT.md', 'FIX.md', 'REVISE.md') for pid in ('AA', 'BB')} | {('MOTION.md', pid, sid) for pid, sid in CASES})
assert told == want, (sorted(told - want), sorted(want - told))
for k in told:
    note = kits.note(k[0], s.KITX, tagged, dict(ID=k[1], SID=k[2]), s.CFG)
    assert note and note in got[k] and got[k].replace(note, '') == base[k], k
    assert '`~/kit/closeup/README.md`' in note and 'the right hand on the knob (`hand`, shot S2)' in note, note
    assert 'the dial' not in note and 'AA_lamp' not in note, 'only what a kit is for is named'
    assert note.count('\n- ') == 2 and 'one rigged hand' in note and 'contact locking' in note and 'performance layers' not in note, note
print('role texts: unchanged without a tag; with a hand tagged in BB of S2, %d of %d texts name the kit' % (len(told), len(got)))

# ---- the note alone
K = tree / 'kit'
hand = dict(shots=[dict(id='S1', targets=[dict(part='BB_hand', risk='Hand ')])])
ON = dict(assets=True, closeup_hand=True)
for cfg in (dict(assets=False, closeup_hand=True), dict(assets=True), dict(assets=True, closeup_hand=False), {}):
    n = kits.note('SHOT.md', K, hand, dict(SID='S1'), cfg)
    assert 'one rigged hand' not in n and n.count('\n- ') == 1 and 'contact locking' in n, (cfg, n)
assert 'one rigged hand' in kits.note('SHOT.md', K, hand, dict(SID='S1'), ON)
assert 'contact locking' in kits.note('SHOT.md', K, hand, dict(SID='s1'), None)
body = dict(shots=[dict(id='S1', targets=[dict(box=[0, 0, 1, 1], risk='body', what='the cook at the stove')])])
n = kits.note('FIX.md', K, body, dict(SID='S1'), ON)
assert 'performance layers' in n and 'contact locking' in n and 'one rigged hand' not in n and 'the cook at the stove' in n, n
assert kits.note('BUILDER.md', K, body, dict(ID='BB'), ON) == '', 'a box belongs to no package'
touch = dict(shots=[dict(id='S1', targets=[dict(part='BBX_cup', risk='contact')])])
assert kits.note('BUILDER.md', K, touch, dict(ID='BB'), {}) == '' and 'contact locking' in kits.note('BUILDER.md', K, touch, dict(ID='BBX'), {})
for con in (dict(shots=[dict(id='S1', targets=[dict(part='BB_sign', risk='text')])]), dict(shots=[dict(id='S1')]), dict(shots='x'), {},
            root / 'no_such_contract.json'):
    for r in ROLES:
        assert kits.note(r, K, con, dict(ID='BB', SID='S1'), ON) == '', (r, con)
assert all(kits.note(r, K, hand, dict(ID='BB', SID='S1'), ON) == '' for r in ROLES if r not in kits.SCOPE)
broken = root / 'kitb'
for name, text in (('a', '{not json'), ('b', json.dumps(dict(gives=[dict(line='x')]))), ('c', json.dumps(dict(gives=[{'for': ['hand'], 'line': 'x'}])))):
    (broken / name).mkdir(parents=True)
    (broken / name / 'kit.json').write_text(text)                  # c is well formed but has no README
assert kits.declared(broken) == [] and kits.note('SHOT.md', broken, hand, dict(SID='S1'), {}) == ''
assert kits.note('SHOT.md', root / 'no_kit', hand, dict(SID='S1'), {}) == ''
d = kits.declared(K)
assert [k['name'] for k in d] == ['closeup', 'operate'] and {x for g in d[0]['gives'] for x in g['for']} == {'hand', 'body', 'contact'}
lists = {p.stem for p in (tree / 'judge' / 'close').glob('*.json')}
assert {'hand', 'body', 'contact'} <= lists, 'a kind the kit is for has no list of facts: ' + str(lists)
print('note: follows the kind of the tag and the assets switch; empty for anything else')

# ---- one list of facts for a hand: the harness's; the kit's README refers to it and has no copy
facts = json.loads((tree / 'judge' / 'close' / 'hand.json').read_text())['items']
readme = ' '.join((K / 'closeup' / 'README.md').read_text().split())
assert len(facts) >= 5 and not [f['id'] for f in facts if ' '.join(f['text'].split())[:60] in readme], 'the README copies the list'
assert '`risk`' in readme and "harness's list of facts" in readme

# ---- a whole stand-in scene with the kit and without it
bare = root / 'bare'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('.git', '__pycache__', 'data', 'closeup'))
assert not (bare / 'kit' / 'closeup').exists() and c2vtree.has('kits.py', bare)


def scene(src, dst):
    env = dict(os.environ, CASE='healthy')
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(tree / 'tests' / 'more' / '_scene.py'), str(src), str(dst)], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    assert p.returncode == 0 and (dst / 'stop.flag').exists() and not (dst / 'blocked.json').exists(), p.stdout[-3000:]

    def same(text):
        return text.replace(str(dst), 'RUN').replace(str(src), 'TREE')
    prompts = {d.name: same((d / 'PROMPT.md').read_text()) for d in sorted((dst / 's').iterdir()) if (d / 'PROMPT.md').exists()}
    tasks = {}
    for f in sorted((dst / 'tasks').glob('*.json')):
        t = json.loads(f.read_text())
        tasks[f.stem] = same(json.dumps({k: t.get(k) for k in ('kind', 'cmd', 'ngpu', 'minutes', 'ro', 'model')}, sort_keys=True))
    return prompts, tasks


p1, t1 = scene(tree, root / 'with_kit')
p2, t2 = scene(bare, root / 'without_kit')
assert sorted(p1) == sorted(p2) and len(p1) > 15, (sorted(set(p1) ^ set(p2)), len(p1))
assert not [n for n in p1 if p1[n] != p2[n]], [n for n in p1 if p1[n] != p2[n]][:5]
assert sorted(t1) == sorted(t2) and not [n for n in t1 if t1[n] != t2[n]], ([n for n in t1 if t1[n] != t2.get(n)][:5], sorted(set(t1) ^ set(t2))[:5])
assert not [n for n in p1 if 'closeup' in p1[n]]
print('stand-in scene: %d sessions and %d tasks, the same prompts and commands with the kit and without it' % (len(p1), len(t1)))
