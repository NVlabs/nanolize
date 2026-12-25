# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""How kit/operate reaches a session (its kit.json, read by kits.py).

1. Off unless the run sets `operator_kit`: with the switch off, every note is byte for byte what a tree without the
   kit gives, and what the reader of before the kit (kept as tests/more/_kits_f6.py) gives on such a tree, for every
   role, tagged contract and other switch; so is the lead's text. Off is: absent, false, 0, and
   any text that is not on, true, yes or 1 ("off", "false", "no", "0", "").
2. With it on, the sessions of a shot whose contract tags a body, a hand or a contact and says in the element's
   `what` that the figure is clothed or gloved are pointed to the kit's README; an element that does not say so,
   and one of another kind, are not. The lead is told how to tag.
3. The switch is a known config key with a row in docs/CONFIG.md (mkrun.py refuses unknown keys), default off.
4. Nothing in the kit names a vehicle.
5. A declaration that does not say `"offer_version": 2` is read as before the kit: its `says` and `lead` mean nothing,
   its switches are on for any value that is not empty. One that does is read strictly.
6. A declaration that cannot be read for a moment is read again, so the text does not change; one that stays
   unreadable is left out, and stderr names it. The contract keeps the lead's `targets` for a kit that is on.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import configref   # noqa: E402
import kits        # noqa: E402

import importlib.util   # noqa: E402
_spec = importlib.util.spec_from_file_location('kits_f6', tree / 'tests' / 'more' / '_kits_f6.py')
before = importlib.util.module_from_spec(_spec)             # the reader as it was before this kit, kept as a file
_spec.loader.exec_module(before)

K = tree / 'kit'
tmp = Path(tempfile.mkdtemp())
bare = tmp / 'kit'
bare.mkdir()
for p in K.glob('*/kit.json'):
    if p.parent.name != 'operate':
        shutil.copytree(p.parent, bare / p.parent.name, ignore=shutil.ignore_patterns('*.npz', '*.py', '__pycache__'))


def con(risk, what, part='BB_hand'):
    return dict(shots=[dict(id='S1', targets=[dict(part=part, risk=risk, what=what)]), dict(id='S2', targets=[dict(part='AA', mode='direct')])])


gloved = con('hand', 'the gloved right hand on the rim')
suited = con('body', 'the operator in his suit and helmet, seen from behind')
contact = con('contact', 'gloves closed round the lever')
bare_hand = con('hand', 'the right hand on the knob')
pursuit = con('body', 'a dog in pursuit of a capsule')
face = con('face', 'the gloved figure turns round')
ROLES = sorted(p.name for p in (tree / 'roles').glob('*.md'))
CFGS = [None, {}, dict(assets=True), dict(assets=True, closeup_hand=True), dict(operator_kit=False), dict(operator_kit=0, assets=True),
        dict(operator_kit='off'), dict(operator_kit='false', assets=True), dict(operator_kit='0'), dict(operator_kit='no'),
        dict(operator_kit=''), dict(operator_kit=None), dict(operator_kit='OFF ', assets=True, closeup_hand=True), dict(operator_kit=2)]
n = 0
for c in (gloved, suited, contact, bare_hand, pursuit, face, dict(shots=[])):
    for r in ROLES:
        for cfg in CFGS:
            kw = dict(ID='BB', SID='S1')
            assert kits.note(r, K, c, kw, cfg) == kits.note(r, bare, c, kw, cfg), (r, cfg)
            assert kits.note(r, K, c, kw, cfg) == before.note(r, bare, c, kw, cfg), ('not what the reader of before gives', r, cfg)
            assert 'operate' not in kits.note(r, K, c, kw, cfg)
            n += 1
ON = dict(operator_kit=True)
for c in (gloved, suited, contact):
    for r in ('SHOT.md', 'FIX.md', 'REVISE.md', 'MOTION.md', 'BUILDER.md', 'R2.md'):
        t = kits.note(r, K, c, dict(ID='BB', SID='S1'), ON)
        assert '`~/kit/operate/README.md`' in t and 'two-bone' in t and 'closeup_hand' not in t, (r, t)
        assert kits.note(r, K, c, dict(ID='BB', SID='S1'), dict(ON, assets=True)).count('~/kit/operate/README.md') == 1
    assert kits.note('SHOT.md', K, c, dict(SID='S2'), ON) == '', 'a shot without the element is told nothing'
    assert kits.note('BUILDER.md', K, c, dict(ID='AA'), ON) == '', 'another package is told nothing'
for c in (bare_hand, pursuit, face):
    for r in ROLES:
        if r not in ('LEAD.md', 'SOLO.md', 'TAKESOLO.md'):      # (the sessions that write the contract get the kit's paragraph)
            assert 'operate' not in kits.note(r, K, c, dict(ID='BB', SID='S1'), ON), (r, c)
both = con('hand', 'the gloved right hand on the rim')
both['shots'][0]['targets'].append(dict(part='BB_hand2', risk='hand', what='a bare hand on the table'))
t = kits.note('SHOT.md', K, both, dict(SID='S1'), ON)
mine = t[t.index('`~/kit/operate/`') - 400:t.index('`~/kit/operate/`')]
assert 'gloved right hand' in mine and 'bare hand' not in mine, 'the kit is offered for the element that says it is gloved, not for the other'
for on in (True, 1, 'on', 'true', ' Yes ', '1'):
    assert kits.note('SHOT.md', K, gloved, dict(SID='S1'), dict(operator_kit=on)) == kits.note('SHOT.md', K, gloved, dict(SID='S1'), ON) != '', on
    assert kits.keeps_targets(K, dict(operator_kit=on))
for off in (None, {}, dict(operator_kit='off'), dict(operator_kit=0), dict(assets=True, closeup_hand=True)):
    assert not kits.keeps_targets(K, off) and not kits.keeps_targets(bare, dict(operator_kit=True)), off
nowhat = dict(shots=[dict(id='S1', targets=[dict(part='BB_glove', risk='hand')])])
assert 'operate' not in kits.note('SHOT.md', K, nowhat, dict(SID='S1'), ON), 'an element that does not say what it is is not taken for a gloved one by its name'

# ---- a declaration of before: `says` and `lead` are its own notes, any value switches
old = tmp / 'old'
(old / 'local').mkdir(parents=True)
(old / 'local' / 'README.md').write_text('about this kit')
(old / 'local' / 'kit.json').write_text(json.dumps(dict(gives=[{'for': ['hand'], 'needs': 'local_kit', 'line': 'a local tip', 'says': ['coat']}],
                                                        lead=dict(needs='local_kit', line='never shown'))))
assert kits.note('LEAD.md', old, gloved, {}, dict(local_kit=True)) == ''
assert 'a local tip' in kits.note('SHOT.md', old, gloved, dict(SID='S1'), dict(local_kit='off')), 'the old reading: any value that is not empty'
assert kits.note('SHOT.md', old, gloved, dict(SID='S1'), {}) == '' and not kits.keeps_targets(old, dict(local_kit=True))
assert all('version' not in k and 'lead' not in k and all('says' not in g for g in k['gives']) for k in kits.declared(old))
for cfg in (None, {}, dict(local_kit=True), dict(local_kit='off'), dict(local_kit=0), dict(assets=True, local_kit=1)):
    for r in ROLES:
        for c in (gloved, bare_hand, face):
            assert kits.note(r, old, c, dict(ID='BB', SID='S1'), cfg) == before.note(r, old, c, dict(ID='BB', SID='S1'), cfg), (r, cfg)
assert kits.declared(bare) == before.declared(bare), 'the kits of before are declared as before'

# ---- a read that fails
import contextlib   # noqa: E402
import io           # noqa: E402
real, fails = Path.read_text, []


def flaky(self, *a, **kw):
    if self.name == 'kit.json' and self.parent.name == 'operate' and fails and fails[0] > 0:
        fails[0] -= 1
        raise OSError(5, 'Input/output error')
    return real(self, *a, **kw)


want = kits.note('SHOT.md', K, gloved, dict(SID='S1'), ON)
Path.read_text = flaky
try:
    fails[:] = [2]
    assert kits.note('SHOT.md', K, gloved, dict(SID='S1'), ON) == want and fails == [0], 'read again after a fault'
    fails[:] = [99]
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        assert 'operate' not in kits.note('SHOT.md', K, gloved, dict(SID='S1'), ON)
    assert 'operate/kit.json cannot be read' in err.getvalue(), err.getvalue()
finally:
    Path.read_text = real
lead = kits.note('LEAD.md', K, gloved, {}, ON)
assert '~/kit/operate/README.md' in lead and '`risk`' in lead and 'gloved' in lead and lead == kits.lead(K, ON)
assert kits.note('LEAD.md', K, gloved, {}, {}) == '' and kits.lead(K, None) == '' and kits.lead(bare, ON) == ''
for solo in ('SOLO.md', 'TAKESOLO.md'):                 # the one session of a solo run writes the contract: it is told as the lead is
    assert kits.note(solo, K, gloved, {}, ON) == lead and kits.note(solo, K, gloved, {}, {}) == '' and kits.note(solo, K, gloved, {}, dict(operator_kit='off')) == ''
d = [k for k in kits.declared(K) if k['name'] == 'operate']
assert d and {x for g in d[0]['gives'] for x in g['for']} == {'body', 'hand', 'contact'} and all(g.get('needs') == 'operator_kit' for g in d[0]['gives'])
assert d[0]['lead']['needs'] == 'operator_kit' and d[0]['version'] == 2
assert len(lead) < 1000, 'the lead reads this in every run that has the switch on: keep it short (%d)' % len(lead)
lists = {p.stem for p in (tree / 'judge' / 'close').glob('*.json')}
assert {'hand', 'body', 'contact'} <= lists

# ---- the switch is known and described
assert 'operator_kit' in configref.known(), 'mkrun.py would refuse the key'
row = [ln for ln in (tree / 'docs' / 'CONFIG.md').read_text().splitlines() if ln.startswith('| `operator_kit` |')]
assert len(row) == 1 and '| `off` |' in row[0] and 'kit/operate/kit.json' in row[0] and 'not described yet' not in row[0], row
p = subprocess.run([sys.executable, str(tree / 'configref.py')], cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
assert p.returncode == 0, p.stdout[-2000:]

# ---- general words only
words = re.compile(r'\b(car|cars|rally|racing|race|driver|drivers|steer|steering|wheel|wheels|pedal|pedals|brake|brakes|braking|gearshift|gear|cockpit|truck|vehicle|vehicles|automobile|motorsport)\b', re.I)
for f in sorted((K / 'operate').glob('*')):
    if f.suffix in ('.py', '.md', '.json'):
        hit = sorted(set(m.group(0).lower() for m in words.finditer(f.read_text())))
        assert not hit, '%s names %s' % (f.name, hit)
assert not (K / 'cards' / 'operate.md').exists(), 'a card in kit/cards would be listed to every session'
shutil.rmtree(tmp)
print('operator_wire: %d notes unchanged with the switch off; with it on, shot, fix, revise, motion and builder sessions of a '
      'gloved or suited element are pointed to kit/operate, the lead is told how to tag; the key is known and described' % n)
