# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The contract block `data` in the scheduler, without a scene: what norm_contracts keeps, refuses and drops, what a
hand-over takes and refuses, the build.py of a data-led scene, the texts, the values the config may have, and the
answers of the hooks that hold a lock and a finish to the chosen data (simlane.py). No Blender, no session.

First with a config that has no `data` (the block is dropped with one line, nothing of the package shows), then
with `"data": true`."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import fixture
import simlane

BLOCK = dict(rate=120, what='A weight on a string swings.', events=['pass: the lowest point'], channels=[
    dict(name='bob', kind='pose', to='RIG_bob', what='the weight'),
    dict(name='arm', kind='value', to='RIG_arm', path='rotation_euler', index=1, what='the string'),
    dict(name='swing', kind='free', what='the angle')])


def contract(block=BLOCK, shots=None, **more):
    shots = shots or [dict(id='S1', frames=9, size='wide', intent='a', subject=[0, 0, 1]), dict(id='S2', frames=9, size='medium', intent='b'),
                      dict(id='S3', frames=9, size='close', intent='c')]
    con = dict(title='t', fps=24, hero='BOX', shots=shots, **more)
    if block is not None:
        con['data'] = block
    return con


def norm(s, con):
    write(root / 'c.json', con)
    return s.norm_contracts(root / 'c.json')


def refused(s, con, text):
    try:
        norm(s, con)
    except ValueError as e:
        assert text in str(e), (text, str(e))
        return str(e)
    raise AssertionError('not refused: ' + text)


def lines(text):
    p = run / 'sched.log'
    return [ln for ln in p.read_text().splitlines() if text in ln] if p.exists() else []


# ---------------------------------------------------------------- without `data` in the config
s = module()
assert s.CFG['data'] is False and (s.CFG['sim_min'], s.CFG['sim_cands'], s.CFG['sim_run_min']) == (40, 1, 6) and not s.SIM.on()
for _ in range(3):
    c = norm(s, contract())
    assert 'data' not in c and not [x for x in c['shots'] if 'data' in x], c
assert len(lines('the contract has a block "data" but the config does not ask for one')) == 1, 'one line, however often the contract is read'
assert norm(s, contract(None)) == c, 'a contract without the block is the same contract'
assert 'data.md' not in s.cards_list() and s.SIM.build() == s.KITX / 'build.py' and s.SIM.fills() == {} and simlane.agents(lib.KIT) == ''
assert s.SIM.seed([1, 2]) == [1, 2] and s.SIM.choose() == {} and s.SIM.result() == {} and s.SIM.solo() == {} and s.SIM.hold('3-look') is None
assert s.SIM.place(s.SET, 'out/base.py') == s.SET / 'base.py' and simlane.files(s.SET) == [] and simlane.pinned(run) is None
assert not (run / 'data').exists(), 'nothing is written into a run without data'
tagged = []
for p in sorted((tree / 'roles').glob('*.md')) + [tree / 'SCENE.md']:
    text = p.read_text()
    n = text.count('<!--DATA-->')
    assert n == text.count('<!--/DATA-->') == len(re.findall(r'(?m)^<!--DATA-->\n', text)) == len(re.findall(r'(?m)^<!--/DATA-->\n', text)), p.name
    if n:
        tagged.append(p.name)
assert len(tagged) == 13 and 'OWNER.md' in tagged, tagged       # the repair author also has to preserve the chosen data
for name in ('LEAD.md', 'BUILDER.md', 'SHOT.md', 'FIX.md', 'SOLO.md', 'OWNER.md'):
    raw = (tree / 'roles' / name).read_text()
    block = re.search(r'<!--DATA-->\n(.*?)<!--/DATA-->\n', raw, re.S)
    off = s.variants(raw)
    assert block[1] not in off and '@DATA_EXTRA@' not in off and '@DATA_PY@' not in off, name
    assert lib.cut(raw, 'DATA', False) == raw.replace(block[0], ''), name
print('without `data`: the block is dropped with one line; no card, no text, the kit\'s own build.py, nothing written', flush=True)
# a scene that continues a data-led one is refused, whatever its own config says
src = root / 'delivered'
(src / 'hand').mkdir(parents=True)
write(src / 'hand/contracts.json', dict(shots=[], data=dict(rate=1)))
s.CFG['adopt'] = str(src)
try:
    s.SIM.startup()
    raise AssertionError('continuing a data-led scene was not refused')
except ValueError as e:
    assert 'continuing or revising such a scene is not in this version' in str(e), e
s.CFG['adopt'] = None

# ---------------------------------------------------------------- with "data": true
write(run / 'config.json', dict(lib.read_json(run / 'config.json'), data=True))
lib.C.CFG = None
(run / 'release.sha256').unlink(missing_ok=True)
fixture.pin(run)
s = module()
assert s.SIM.on() and s.CFG['data'] is True
c = norm(s, contract())
assert c['data'] == dict(program='simulate.py', rate=120.0, what='A weight on a string swings.', events=['pass: the lowest point'], no_noise=True, handle=0,
                         channels=[dict(name='bob', kind='pose', what='the weight', to='RIG_bob'),
                                   dict(name='arm', kind='value', what='the string', to='RIG_arm', path='rotation_euler', index=1),
                                   dict(name='swing', kind='free', what='the angle')]), c['data']
assert [x.get('data') for x in c['shots']] == [True, True, True] and [x['frames'] for x in c['shots']] == [9, 9, 9]
again = norm(s, c)
assert again['data'] == c['data'] and [x.get('data') for x in again['shots']] == [True, True, True], 'the block in its one form comes back unchanged'
some = contract()
some['shots'][1]['data'] = True
assert [x.get('data') for x in norm(s, some)['shots']] == [None, True, None], 'only the flagged shot is led'
extra = contract(dict(BLOCK, colour='red', no_noise='bound', channels=[dict(BLOCK['channels'][0], weight=3)] + BLOCK['channels'][1:]))
got = norm(s, extra)['data']
assert 'colour' not in got and 'weight' not in got['channels'][0] and got['no_noise'] == 'bound', got
s.CFG['handle'] = 8
assert norm(s, contract())['data']['handle'] == 8 and s.SIM.fills()['DATA_EXTRA'] == 8
own = contract()
own['shots'][0]['handle'] = 12
assert norm(s, own)['data']['handle'] == 12, 'a shot\'s own handle counts'
s.CFG['handle'] = 0
ch = BLOCK['channels']
cases = [
    (contract(None), 'the contract has no block "data"'),
    (contract(dict(BLOCK, program='sim.py')), 'data.program must be "simulate.py"'),
    (contract(dict(BLOCK, rate=0)), 'data.rate must be the steps per second'),
    (contract(dict(BLOCK, channels=[])), 'data.channels must be a list with at least one channel'),
    (contract(dict(BLOCK, channels=[dict(ch[0], kind='spin')])), 'kind is one of pose, value, free'),
    (contract(dict(BLOCK, channels=[dict(name='bob', kind='pose')])), 'needs "to"'),
    (contract(dict(BLOCK, channels=[dict(name='arm', kind='value', to='RIG_arm')])), 'needs "path"'),
    (contract(dict(BLOCK, channels=[ch[0], dict(ch[1], name='bob')])), 'two channels are named bob'),
    (contract(dict(BLOCK, channels=[ch[0], dict(ch[0], name='bob2')])), 'drives what another channel drives already'),
    (contract(dict(BLOCK, channels=[dict(ch[0], name='2bob')])), 'name must be a letter'),
    (contract(dict(BLOCK, no_noise='maybe')), 'data.no_noise is true, false or "bound"'),
    (contract(shots=[dict(id='S1', frames=9, data='yes')]), '"data" is true (this shot is led by the data) or absent'),
    (contract(shots=[dict(id='S1', frames=1200)]), 'shot S1 asks for 1200 frames: a shot has at most 999'),
    (contract(shots=[dict(id='S1', frames=24)]), 'shot S1 asks for 24 frames and this run gives it 9'),
    (contract(shots=[dict(id='S%d' % i, frames=9, data=(i == 4)) for i in (1, 2, 3, 4)]), 'shot S4 is led by the data but is not among the shots this run keeps'),
    (contract(shots=[dict(id='S%d' % i, frames=9) for i in (1, 2, 3, 4)]), 'the contract has 4 shots and this run keeps 3'),
]
for con, text in cases:
    refused(s, con, text)
    assert s.ok_json(s.norm_contracts)(root / 'c.json') is False
assert len(lines('data: the contract is refused:')) == len(cases), 'each refusal is in the log once'
print('with `data`: the block in one form, led shots marked, the handle set, unknown fields dropped; %d wrong contracts refused with a sentence' % len(cases), flush=True)

# the build.py of the scene, the card, the texts
kit_build = (s.KITX / 'build.py').read_text()
b = s.SIM.build()
assert b == run / 'data/build.py' and b.read_text() == kit_build[:-len('main()\n')] + simlane.TAIL and lib.compiles(b)
stamp = b.stat().st_mtime_ns
assert s.SIM.build() == b and b.stat().st_mtime_ns == stamp, 'written once'
assert '`data.md`: motion that comes from a simulation the team writes, and stays exactly that' in s.cards_list()
for text in (s.role('LEAD.md', LEAD_MIN=30), s.role('SIM.md', SIM_MIN=40, TAG='a', SIM_RUN_S=160), s.scene()):
    assert not re.findall(r'@[A-Z][A-Z0-9_]*@|<!--/?[A-Z]+-->', text), re.findall(r'@[A-Z][A-Z0-9_]*@|<!--/?[A-Z]+-->', text)
assert '**Motion from a simulation.**' in s.role('LEAD.md', LEAD_MIN=30) and '"handle": 0,' in s.role('LEAD.md', LEAD_MIN=30)
assert simlane.agents(lib.KIT) == (tree / 'kit/AGENTS_DATA.md').read_text() and len(simlane.agents(lib.KIT)) > 100

# the values the config may have
good = dict(s.CFG)
for key, value, text in (('sim_cands', 3, '"sim_cands" is 1 or 2'), ('sim_cands', True, '"sim_cands" is 1 or 2'), ('sim_min', 0, 'are minutes, above 0'),
                         ('sim_run_min', 'six', 'are minutes, above 0'), ('adopt', str(root / 'nowhere'), 'is for a scene of its own in this version'),
                         ('shared', [], 'is for a scene of its own in this version'), ('solo_role', 'GRAPHIC.md', 'another role than SOLO.md')):
    s.CFG[key] = value
    try:
        s.SIM.startup()
        raise AssertionError('%s = %r was not refused' % (key, value))
    except ValueError as e:
        assert text in str(e), (key, str(e))
    s.CFG.clear()
    s.CFG.update(good)
old = root / 'oldkit'
shutil.copytree(s.KITX, old, ignore=shutil.ignore_patterns('*.npy', 'channels.py', '__pycache__'))
kitx, s.KITX = s.KITX, old
try:
    s.SIM.startup()
    raise AssertionError('a kit without channels.py was not refused')
except ValueError as e:
    assert 'needs a kit with channels.py' in str(e), e
s.KITX = kitx
s.SIM.startup()
print('the build.py of a data-led scene is the kit\'s with the binding after it; card and texts are there; wrong config values stop the scene at its start', flush=True)

# ---------------------------------------------------------------- the hand-over of a lead (the stand-in lead of kit/fake.py)
home = root / 'leadhome'
(home / 'work').mkdir(parents=True)
(home / 'work/ROLE').write_text('lead\n')
out = home / 'work/out'
prompt = s.scene() + s.role('LEAD.md', LEAD_MIN=30)
p = subprocess.run([sys.executable, str(tree / 'kit/fake.py')], input=prompt, env=dict(os.environ, HOME=str(home), PILOT_FAKE_SLEEP='0'),
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
assert p.returncode == 0 and (out / 'data/META.json').exists() and (out / 'simulate.py').exists(), p.stdout[-2000:]
assert lib.read_json(out / 'data/META.json')['provisional'] is True and 'RIG_bob' in (out / 'base.py').read_text()
bad = s.hand_over(out, {})
assert bad and 'contracts' in bad and bad['contracts'] is False, ('a contract whose lengths the run would change is no contract', bad)
con = lib.read_json(out / 'contracts.json')
for x in con['shots']:
    x['frames'] = 9
write(out / 'contracts.json', con)
s.CFG['handle'] = 8                                   # the farm may add 8 frames at both ends: the data does not reach that far
bad = s.hand_over(out, {})
assert bad and 'the data must cover' in bad['data'] and '8 frames of handle' in bad['data'] and not (s.HAND / 'data').exists(), bad
s.CFG['handle'] = 0
p = subprocess.run([sys.executable, str(out / 'simulate.py')], cwd=str(home / 'work'), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
assert p.returncode == 0, p.stdout[-2000:]
note = {}
assert s.hand_over(out, note) is None, note
pin = simlane.pinmap(s.HAND)
assert len(pin) == 6 and simlane.whole(pin) and 'data/rig_pivot.json' in pin and pin == simlane.pinmap(out) == note['data']['pin'] and note['data']['provisional'] is True and note['data']['rate'] == 120, note
assert note['data']['covers'][0] < 0 < 27 / 24 < note['data']['covers'][1], note['data']
ch = simlane.channels()                               # where a shot lies on the scene's clock, for a module that reads the data itself
assert ch.shot(s.HAND, 's2') == dict(id='S2', frames=9, before=9, led=True, fps=24.0, handle=0), ch.shot(s.HAND, 's2')
P = ch.plan(s.HAND)
assert P['frames'] == 27 and P['t0'] == -1 / 24 and abs(P['covers'][1] - 28 / 24) < 1e-12 and [r['before'] for r in P['shots']] == [0, 9, 18], P
D = ch.load(s.HAND / 'data')
assert D.t0 == P['t0'] and D.n == P['steps'] and D.covers(*P['covers']) and D.events('pass') and abs(D.frame('swing', 1.0) - 0.5) < 1e-9, (D.t0, D.n)
assert (s.HAND / 'build.py').read_text() == b.read_text() and lib.read_json(s.HAND / 'contracts.json')['data']['channels'][0]['to'] == 'RIG_bob'
rels = [rel for _, rel in lib.files_of(s.HAND)]
assert {'out/data/channels.npz', 'out/data/events.jsonl', 'out/data/META.json', 'out/simulate.py', 'out/build.py', 'out/base.py'} <= set(rels) and len(rels) == len(set(rels)), rels
keep = (out / 'data/META.json').read_bytes()
(out / 'data/META.json').unlink()
bad = s.hand_over(out, {})
assert bad and 'is missing' in bad['data'] and not (s.HAND / 'data').exists() and not (s.HAND / 'simulate.py').exists(), bad
(out / 'data/META.json').write_bytes(keep)
(out / 'data/events.jsonl').write_text('{"t": 0.5, "kind": "pass"}\n')
bad = s.hand_over(out, {})
assert bad and 'META.json does not name the digests of the files beside it' in bad['data'], bad
subprocess.run([sys.executable, str(out / 'simulate.py')], cwd=str(home / 'work'), check=True, stdout=subprocess.DEVNULL)
assert s.hand_over(out, note) is None and simlane.pinmap(s.HAND) == pin, 'the program gives the same bytes again'
print('hand-over: the program, the first data and the scene\'s build.py come into hand/; missing data, data for other lengths and changed files are refused', flush=True)

# ---------------------------------------------------------------- the hooks that hold the scene to the chosen version
assert s.SIM.active()
for _, rel in lib.files_of(s.HAND):
    shutil.copyfile(s.HAND / rel.split('/', 1)[1], s.SIM.place(s.SET, rel))
assert simlane.pinmap(s.SET) == pin and (s.SET / 'data').is_dir()
try:
    s.SIM.hold('3-look')
    raise AssertionError('a data-led scene without a chosen version went on')
except s.Refused as e:
    assert 'no version of the data was chosen' in str(e), e
write(run / 'data/choice.json', dict(chosen='sim_a', provisional=False, pin=pin))
assert s.SIM.hold('3-look') is None and simlane.pinned(run) == pin
rules = dict.fromkeys(simlane.RULES, True)


def entry(chk):
    e = dict(name='S1a', valid=True, dir=str(s.SET))
    s.SIM.eligible(e, chk)
    return e


assert entry(dict(rules=rules, data=dict(pin=pin, why=[])))['valid'] is True
assert 'did not hold the file to the data' in entry(dict(rules=rules))['why']
e = entry(dict(rules=dict(rules, data_noise_ok=False), data=dict(pin=pin, why=['the camera is shaken by noise'])))
assert e['valid'] is False and e['why'] == 'data rules failed: the camera is shaken by noise', e
assert 'another version of the data' in entry(dict(rules=rules, data=dict(pin=dict(pin, **{'simulate.py': '0' * 64}))))['why']
assert entry(None)['valid'] is False
dead = dict(name='S1a', valid=False, why='lock task or proof verification failed')
s.SIM.eligible(dead, None)
assert dead['why'] == 'lock task or proof verification failed', 'a lock that failed keeps its own reason'
# a finish
assert simlane.finish_ok(dict(data=dict(pin=pin, rules=rules)), s.SET) is True
assert simlane.finish_ok({}, s.SET) is False and simlane.finish_ok(dict(data=dict(pin=pin, rules=dict(rules, data_match_ok=False))), s.SET) is False
assert simlane.finish_ok(dict(data=dict(pin=dict(pin, **{'data/META.json': '1' * 64}), rules=rules)), s.SET) is False
plain = root / 'plainlock'
plain.mkdir()
write(plain / 'contracts.json', dict(shots=[]))
assert simlane.finish_ok({}, plain) is True, 'a finish of a scene without data is not asked anything'
# the stage record and the choice must agree; a changed file stops the scene
write(run / 'stage/2-build.json', dict(data=dict(pin=dict(pin, **{'simulate.py': '2' * 64}))))
try:
    s.SIM.hold('4-shots')
    raise AssertionError('a changed record of the choice was not noticed')
except s.Refused as e:
    assert 'the record of the data that was chosen changed' in str(e), e
write(run / 'stage/2-build.json', dict(data=dict(pin=pin)))
with (s.SET / 'data/events.jsonl').open('a') as f:
    f.write('\n')
for call, text in ((lambda: s.SIM.hold('4-shots'), 'the data of this scene changed after it was chosen (set/data or set/simulate.py, found at 4-shots)'),
                   (lambda: s.SIM.gate([], dict(shots={})), 'the data of this scene changed after it was chosen (set/data or set/simulate.py)')):
    try:
        call()
        raise AssertionError('changed data was not noticed')
    except s.Refused as e:
        assert text in str(e), e
print('a lock with a failed data rule or another version is no candidate; a finish that moved a bound thing does not stand; changed data stops the scene')
print('data_contract ok')
