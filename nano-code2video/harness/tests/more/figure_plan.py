# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Ask through the lead and the revision path. Unsupported work is refused before a candidate is built."""
import json
import os
import runpy
import shutil
import subprocess
import sys

from _gfx import blend, data, py, read, root, run, tree, write

home = root / 'home'
out = home / 'work/out'
out.mkdir(parents=True)
(home / 'kit').symlink_to(tree / 'kit')
assets = home / 'assets'
lib = shutil.copytree(data / 'mocap', assets / 'mocap')
shutil.copytree(data.parent / 'closeup', assets / 'closeup')
run([py, tree / 'kit/people/library.py', 'bake', lib])
scene = root / 'scene'
write(scene / 'config.json', dict(people=True, people_brief='A guide in a yard', assets=True,
                                  figure_kit=True, operator_kit=True, assets_dir=str(assets), frames=24))
os.environ.update(PILOT_FAKE='1', PILOT_FAKE_SLEEP='0', PILOT_NODE_NAME='n1')
sys.argv = [str(tree / 'sched.py'), str(scene)]
ns = runpy.run_path(sys.argv[0])
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import figureplan, lanes, lib as harness, revise
harness.C.RUN = scene


def fake(role, prompt):
    (home / 'work/ROLE').write_text(role)
    subprocess.run([py, tree / 'kit/fake.py'], env=dict(os.environ, HOME=str(home)), input=prompt,
                   text=True, cwd=home / 'work', timeout=60, check=True)


lead = ns['scene'](planning=True) + ns['role']('LEAD.md', LEAD_MIN=17)
assert 'Plan each human figure' in lead and 'figure.md' in lead and 'People in the distance' not in lead
assert '600 px' in lanes.show_tail(dict(people=True, scene_cfg=dict(figure_kit=True)))
fake('lead', lead)
assert ns['hand_over'](out, {}) is None
hand = ns['HAND'] / 'contracts.json'
assert read(hand)['people']['roles'][0]['stack'] == 'crowd'
assert 'motion' in (ns['HAND'] / 'LICENCES.md').read_text()
path = out / 'contracts.json'
raw = read(path)
q = dict(action='wait', px=490, visible=['hands'], wear='jacket', build=.2, at=3)
role = dict(id='guide', figure=q, spots=[[0, 0]], shots=['S1'])
raw['people']['roles'] = [role]
raw['shots'][0].update(handle=2)


def check(why=None):
    write(path, raw)
    bad = ns['hand_over'](out, {})
    if why:
        assert why in bad['figures'], (why, bad)
    else:
        assert not bad, bad


check()
assert read(hand)['people']['roles'][0]['stack'] == 'dressed'
ns['CFG']['figure_kit'] = False
check('needs figure_kit')
ns['CFG']['figure_kit'] = True
for k, v, why in [('at', 1, 'handle'), ('at', 200, 'ends'), ('action', 'missing', 'no capture'),
                  ('visible', ['face'], 'face'), ('px', 900, 'above')]:
    role['figure'] = dict(q, **{k:v})
    check(why)
role.pop('figure')
check('action')
role.update(figure=q, shots=['S9'])
check('shots')
role.update(shots=['S1'])
ns['CFG']['assets'] = False
check('needs assets')
ns['CFG']['assets'] = True
seat = dict(action='operate', px=900, visible=['hands'], view='back',
            layout=dict(side='R', statures=[1.6, 1.8],
                        holds=[dict(name='knob', center=[.08,.41,.38], radius=.03)]))
grip = dict(part='BB_hand', risk='hand', what='the gloved grip')
raw['shots'][0]['targets'] = [grip]
check('operator plan')
raw.update(figures={'XX':seat})
check('package id')
raw.update(figures={'AA':seat})
check('operator plan')
raw['shots'][0]['targets'].append(dict(part='PEOPLE_guide_00', risk='body', what='the clothed guide'))
raw.update(figures={'BB':seat})
check()
assert len(read(hand)['figures']['BB']['plan']['samples']) == 2
# A custom kit must answer the same question in the session as it does here.
custom = root / 'custom'
(custom / 'people').mkdir(parents=True)
(custom / 'people/routing.py').symlink_to(tree / 'kit/people/routing.py')
(custom / 'operate').mkdir()
for name in ('__init__', 'body', 'plan'):
    (custom / 'operate' / (name + '.py')).symlink_to(tree / 'kit/operate' / (name + '.py'))
(custom / 'operate/feasible.py').write_text('raise AssertionError()')
try:
    figureplan._sources(custom, ns['CFG'], seated=True)
except ValueError as exc:
    assert 'different figure planners' in str(exc)
else:
    assert False
seat['layout']['holds'][0]['center'][1] = 1.6
check('outside the kit')

# A note reuses the delivered actor's clothes and build. Keep the old id, try a longer version too.
request = dict(id='guide', action='wait', px=430, visible=['cloth'], at=5)
shot = read(hand)['shots'][0]
def ask(query, n=26):
    note = revise.one_part('people: ' + json.dumps(query))
    return ns['REVISE'].people_of(dict(note, length=n), shot)

for bad in (dict(visible=['face']), dict(action='missing'), dict(at=2), dict(px=601)):
    assert ask(dict(request, **bad))['state'] == 'refused'
assert ask(request, 400)['state'] == 'refused'
only = revise.one_part('people: ' + json.dumps(dict(request, visible=['face'])))
ppl = {}
ns['REVISE'].part('S1', 1, only, shot, shot, ppl)
assert ppl[('S1', 1)]['state'] == 'refused' and only['candidates'] == 0
pp = ask(request)
assert pp['state'] == 'on' and pp['plan']['stack'] == 'dressed', pp
assert pp['request']['figure']['wear'] == 'jacket' and pp['request']['figure']['build'] == .2
text = ns['role']('REVISE.md', SID='S1', FIGURE_REQUEST=json.dumps(pp['request']), FIGURE_KIND=pp['plan']['kind'])
assert 'Recorded figure for this revision' in text and 'far and the middle distance only' not in text
(out / 'shot_s1.py').write_text('def apply(): pass\n')
fake('revise S1 a', text)
people = revise.people_block(revise.people_literal([out / 'shot_s1_people.py']), 'S1')
assert people['roles'][0]['figure'] == pp['request']['figure']
# Run both stand-ins in Blender on the local assets. The lead places one walker,
# then the revision adds the requested observer. Use the actual report at the gate.
build = r"""
import bpy, os, sys, json
os.environ['HOME'] = sys.argv[-1]
os.environ['C2V_ASSETS_ALLOWED'] = '1'
sys.path.insert(0, os.path.expanduser('~/work/out'))
import base, shot_s1
bpy.ops.wm.read_factory_settings(use_empty=True)
base.build_base()
import people
assert len(people.people_of()) == 1
base.setup_shot('S2')
assert not people.people_of()
base.setup_shot('S1')
assert len(people.people_of()) == 1
shot_s1.apply()
rep, bad = people.check()
assert not bad, bad
with open(os.path.expanduser('~/work/report.json'), 'w') as f:
    json.dump(rep, f)
"""
blend(build, home)
rep = read(home / 'work/report.json')
assert len(rep['figures']) == 2
saved = next(f for f in rep['figures'] if f['role'] == 'guide')
assert not figureplan.changed(pp, people, rep)
# The same check in a lead's contract must notice the guide's absence or a stale bystander.
agreed = dict(people=dict(roles=[dict(pp['request'], shots=['S1'], stack='dressed')]))
assert not figureplan.missing(agreed, 'S1', rep)
assert not figureplan.missing(agreed, 'S2', {})
assert figureplan.missing(agreed, 'S1', {})
assert figureplan.missing(agreed, 'S1', dict(figures=[dict(saved, role='bystander')]))
assert figureplan.missing(agreed, 'S1', dict(figures=[dict(saved, action='walk_a')]))
extra = dict(people, roles=people['roles'] + [dict(id='bystander')])
assert figureplan.changed(pp, extra, rep)
for fault in (dict(role='bystander'), dict(in_frame=False), dict(action='walk_a'), dict(stack='crowd')):
    assert figureplan.changed(pp, people, dict(figures=[dict(saved, **fault)]))
print('Lead, seated plan, revision, kept clothes, handles and wrong bystander checked.')
