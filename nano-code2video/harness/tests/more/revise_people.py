# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A note that asks for people moved by motion capture (the hint `people`), on a CPU.

1. The kit itself, with the three test clips (tests/data/gfx/mocap, baked here): a revision's modules place people
   in their own shot from a literal block; the block is read as data; the command the scheduler runs as the gate
   (the lane's own check, lanerun.people_check_cmd) is run on the saved shot as its task would run it, and the gate
   reads the report: figures inside the kit's limits pass, a figure too near the camera fails, a shot without a
   figure fails, a block that is built by code is not read.
2. The scene, with stand-in sessions (see _revise.py), four runs that continue one delivered scene:
   asked    `people` is on and the library is there. Three sessions work on the note of S1: one revision passes the
            people check and is kept, with its block in the record and in the lane's record; one fails the check and
            one hands in no block: both are thrown away before any judge is asked, and the scene ends well. The note
            of S2 has no hint: no check, no word about people in its session's text.
   refused  `people` is off: the hint is refused in the record with the reason, the session is told so, no check is
            run, and the revision is voted on as any other.
   nolib    `people` is on and the library is not there: refused, with that reason.
   plain    notes without the hint, by this tree twice and by a copy of it from which the people part is taken away
            (the two parts of the role text are cut out, and every people function of revise.py fails when called):
            the same tasks, prompts and records, value for value."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from _revise import tree, root, scene, delivered, continued, tree_print, rj, tasks, snapshot, leaves, differ, beyond
from _gfx import blend, data, py, read, run as sh, write

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lanerun
import lib
import revise

base = root('revise_people')

# ---------------------------------------------------------------- 1. the kit, with the three test clips
ASSETS = base / 'assets'
LIB = ASSETS / 'mocap'
shutil.copytree(data / 'mocap', LIB)
out = sh([py, tree / 'kit' / 'people' / 'library.py', 'bake', LIB], timeout=800)
assert (LIB / 'actions.json').is_file() and (LIB / 'MANIFEST.json').is_file() and len(read(LIB / 'actions.json')['actions']) == 4, out[-1500:]
assert len(list((LIB / 'bvh').glob('*.bvh'))) == 3

home = base / 'home'                                 # what a task sees: ~/kit, ~/assets, ~/work/src (the saved shot), ~/work/out
for sub in ('work/src', 'work/out'):
    (home / sub).mkdir(parents=True)
(home / 'kit').symlink_to(tree / 'kit')
(home / 'assets').symlink_to(ASSETS)
ENV = dict(os.environ, HOME=str(home), PYTHONDONTWRITEBYTECODE='1')


def bash(cmd, ok=True):
    p = subprocess.run(['bash', '-c', cmd], env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=840)
    assert (p.returncode == 0) == ok, 'exit %d from %s\n%s' % (p.returncode, cmd[:300], p.stdout[-3000:])
    return p.stdout


W, H = 1920, 1080
SET = r'''
import bpy, sys
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = %d, %d, 100
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 48
grey = bpy.data.materials.new('grey'); grey.use_nodes = True
bpy.ops.mesh.primitive_plane_add(size=160, location=(0, 0, 0)); ground = bpy.context.object; ground.name = 'GROUND'; ground.data.materials.append(grey)
sun = bpy.data.objects.new('SUN', bpy.data.lights.new('SUN', 'SUN')); sc.collection.objects.link(sun)
sun.rotation_euler = Vector((0.3, 0.8, -0.52)).to_track_quat('-Z', 'Y').to_euler()
rcv = bpy.data.collections.new('RCV_SUN')                     # the sun lights chosen receivers only
rcv.objects.link(ground)
sun.light_linking.receiver_collection = rcv
cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50
cam.location = (0, -55, 7)
cam.rotation_euler = Vector((0, 55, -6)).to_track_quat('-Z', 'Y').to_euler()
bpy.ops.wm.save_as_mainfile(filepath=out)
''' % (W, H)
blend(SET, base / 'set.blend')
# The shot module of a revision, as roles/REVISE.md asks for it: the figures are placed from the shot, by the block
# that is a literal of the shot's helper module. (A stand-in for build.py: the set is opened, the shot applied, saved.)
SHOT = '''
import os, sys
sys.path.insert(0, os.path.expanduser('~/kit/people'))
sys.path.insert(0, os.path.expanduser('~/work/out'))
import bpy, people
from shot_s1_people import PEOPLE
rep = people.add(PEOPLE, shot='S1')
print('PLACED', len(rep['figures']))
bpy.ops.wm.save_as_mainfile(filepath=os.path.expanduser('~/work/src/scene_s1.blend'))
'''
mod, main = home / 'work/out/shot_s1_people.py', home / 'work/out/shot_s1.py'
main.write_text(SHOT)
write(home / 'work/out/contracts.json', dict(scene='yard', shots=[dict(id='S1', frames=48)]))       # the delivered contract: no people in it
CHECK = lanerun.people_check_cmd('scene_s1.blend', 'S1')
assert CHECK.startswith('cd ~/work && blender -b src/scene_s1.blend ') and '-P ~/kit/people/people.py -- check out/contracts.json --shot S1 ' in CHECK


def revision(block_text):
    """Build and save the shot with this helper module, run the gate's command, and return what the gate reads."""
    mod.write_text(block_text)
    for p in (home / 'work/out/people.json', home / 'work/src/scene_s1.blend'):
        if p.exists():
            p.unlink()
    bash('cd ~/work && blender -b --disable-autoexec -t 4 --python-exit-code 1 %s -P out/shot_s1.py > out/build.log 2>&1' % (base / 'set.blend'))
    bash(CHECK)                                      # ends well when the report was written, whatever it found
    return read(home / 'work/out/people.json'), revise.people_block(revise.people_literal([main, mod]), 'S1')


GOOD = dict(library='~/assets/mocap', seed=5, ground=0.0, collection='PEOPLE',
            roles=[dict(id='passer', count=3, tags=['walk'], paths=[[[-6, 2], [6, 2]], [[-5, -3], [0, -3], [4, -6]]]),
                   dict(id='keeper', count=1, tags=['stand'], spots=[[2, 5, 0, -55]], shots=['S1', 'S2']),
                   dict(id='later', count=2, tags=['walk'], shots=['S9'], paths=[[[0, 0], [5, 5]]])])
rep, block = revision('"""The people of S1."""\nPEOPLE = %r\n' % GOOD)
ok, said, n, bad = revise.people_verdict(rep, block)
assert ok and n == 4 and not bad and said == '4 figures, no problem', (said, rep.get('problems'))
assert [r['name'] for r in rep['figures']] == ['PEOPLE_keeper_00', 'PEOPLE_passer_00', 'PEOPLE_passer_01', 'PEOPLE_passer_02'] and rep['linked_lamps'] == ['SUN'], rep
# the block of the record: as the lane keeps a contract's block, every role in this shot and no other
assert block['library'] == '~/assets/mocap' and [(r['id'], r['shots']) for r in block['roles']] == [('passer', ['S1']), ('keeper', ['S1'])], block
assert block['seed'] == 5 and block['roles'][0]['paths'] == GOOD['roles'][0]['paths'] and json.loads(json.dumps(block)) == block
# a figure 30 m from the camera is taller than the kit's limit at this frame size: the check finds it, the gate fails
NEAR = dict(GOOD, roles=[dict(id='keeper', count=1, tags=['stand'], spots=[[0, -25, 0, -55]])])
rep, block = revision('PEOPLE = %r\n' % NEAR)
ok, said, n, bad = revise.people_verdict(rep, block)
assert not ok and n == 1 and len(bad) == 1 and 'px tall in the picture' in bad[0] and said.startswith('the people check found 1 problem in it (PEOPLE_keeper_00 is'), (said, rep)
# a block that is built by code is not read (it is data for the record, never run), and the gate says so
rep, block = revision('SPOTS = [[2, 5, 0, -55]]\nPEOPLE = dict(library="~/assets/mocap", ground=0.0, roles=[dict(id="keeper", count=1, tags=["stand"], spots=SPOTS)])\n')
assert block is None and len(rep['figures']) == 1 and not rep['problems'], rep
ok, said, n, bad = revise.people_verdict(rep, block)
assert not ok and n == 1 and 'no people block that can be read' in said, said
# a saved shot without a figure of the kit, and a check that left no report
shutil.copy(base / 'set.blend', home / 'work/src/scene_s1.blend')
(home / 'work/out/people.json').unlink()
bash(CHECK)
rep = read(home / 'work/out/people.json')
assert rep['figures'] == [] and revise.people_verdict(rep, revise.people_block(GOOD, 'S1'))[:2] == (False, 'the note asks for people and its saved shot has no figure of the people kit')
assert revise.people_verdict(None, revise.people_block(GOOD, 'S1'))[:2] == (False, 'the people check did not run on it')
assert revise.people_block(dict(roles=[dict(id='later', paths=[[[0, 0], [5, 5]]], shots=['S9'])]), 'S1') is None and revise.people_block('x', 'S1') is None
assert revise.people_literal([home / 'work/out/none.py']) is None
print('the kit: 4 figures from a literal block of the shot pass the gate; a figure too near, a block built by code, no figure and no report fail it', flush=True)

# ---------------------------------------------------------------- 2. the scene
src = delivered(base)
before = tree_print(src)
ASK = 'two porters cross the yard, far back'
NOTE = 'candidates: 3\npeople: %s\n\nThe yard is empty: two porters should cross it behind the cube.\n' % ASK
MARK, NOMARK = '**People by motion capture.**', '**No people by motion capture in this scene.**'


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]
    film = rj(run / 'stage/7-film.json')
    assert film['frames'] == 24 and not film.get('partial') and all(v['rc'] == 0 for v in film['files'].values()), film
    return rj(run / 'stage/5-revise.json'), rj(run / 'revise.json')


def cand(r, name):
    return next(c for c in r['candidates'] if c['name'] == name)


prompt = lambda run, name: (run / 's' / name / 'PROMPT.md').read_text()

# asked: the lane is on and the library is there
run = base / 'asked'
rc, out = scene(run, continued(run, src, people=True, people_brief='porters in the yard', assets_dir=str(ASSETS)), notes=dict(S1=NOTE, S2='The box is too plain.'),
                votes={'*': ['after', 'tie']}, more=dict(people={'ppl_S1rvb': 'problems'}, noblock=['S1rvc']))
st, rec = ended(run, rc, out)
names = tasks(run)
r1, r2 = st['revise']['S1'], st['revise']['S2']
assert [n for n in names if n.startswith('ppl_')] == ['ppl_S1rva', 'ppl_S1rvb', 'ppl_S1rvc'], names           # one check per revision of the shot whose note asked
t = rj(run / 'tasks/ppl_S1rva.json')
assert t['cmd'] == CHECK and t['kind'] == 'cmd' and not t.get('ngpu') and any(str(x) == '%s:src' % (run / 's/lock_S1rva/work/out') for x in t['ro']), t
a, b, c = (cand(r1, n) for n in ('S1rva', 'S1rvb', 'S1rvc'))
assert r1['state'] == 'revised' and r1['version'] == 'S1rva' and a['result'] == 'kept' and a['people']['figures'] == 2 and a['people']['roles'] == ['porter'], (r1['state'], a)
assert b['result'].startswith('rejected: the people check found 1 problem in it (PEOPLE_porter_00 is 300 px tall') and b['people']['problems'], b
assert c['result'].startswith('rejected: it hands in no people block that can be read') and c['people'] == dict(task='ppl_S1rvc', figures=2, problems=[], roles=[]), c
assert 'shot_s1_people.py' in a['modules'] and 'shot_s1_people.py' not in c['modules'], (a['modules'], c['modules'])
assert not [n for n in names if n.startswith(('rjb_', 'rjc_'))] and [n for n in names if n.startswith('rja_')], names       # a failed gate: no judge is asked
ppl = r1['people']
assert (ppl['asked'], ppl['state'], ppl['version'], ppl['task'], ppl['figures']) == (ASK, 'on', 'S1rva', 'ppl_S1rva', 2) and r1['hints']['people'] == ASK and r1['read'] == [], r1
assert ppl['block']['library'] == '~/assets/mocap' and [(r['id'], r['count'], r['shots']) for r in ppl['block']['roles']] == [('porter', 2, ['S1'])], ppl['block']
assert rec['shots']['S1']['people'] == ppl and rec['revised'] == ['S1', 'S2'], rec['revised']
for name in ('S1rva', 'S1rvb', 'S1rvc'):
    p = prompt(run, name)
    assert MARK in p and NOMARK not in p and 'The note asks for this: %s.' % ASK in p and '`shot_s1_people.py`' in p and '`~/kit/people/CARD.md`' in p, name
    assert 'people.add(PEOPLE, shot="S1")' in p and '-P ~/kit/people/people.py -- check out/contracts.json --shot S1' in p, name
    assert 'the check of the people kit finds a problem' in p, name
# the shot whose note has no hint: no check, no word of the revision's people part, nothing about people in its record
assert 'people' not in r2 and 'people' not in r2['hints'] and r2['state'] == 'revised', r2
p = prompt(run, 'S2rva')
assert MARK not in p and NOMARK not in p and 'the check of the people kit' not in p and 'shot_s2_people' not in p
assert not (run / 's/S2rva/work/out/shot_s2_people.py').exists() and (run / 's/S1rva/work/out/shot_s1_people.py').exists()
# the contract is the delivered scene's and was not written to; the lane's record has the shot's row, and the licence record counts from it
assert 'people' not in rj(run / 'hand/contracts.json') and not [n for n in names if n == 'ppl_S1']
row = rj(run / 'lanes/record.json')['people']
assert row['shots'] == dict(S1=dict(task='ppl_S1rva', state='ok', figures=2, problems=[], version='S1rva', block=ppl['block'], revision=True)), row
assert 'no people' not in str(row.get('state')), row
lic = rj(run / 'lanes/LICENCES.json')
assert lic and lic['people']['figures'] == 2 and lic['people']['library']['clips'] == len(read(LIB / 'MANIFEST.json')['items']) and not lic['people']['problems'], lic
assert tree_print(src) == before, 'the delivered run was changed'
print('asked: S1rva kept with 2 figures and its block on record; S1rvb fails the people check, S1rvc hands in no block; S2 (no hint) untouched by it', flush=True)

# refused: `people` is off in the scene's config; nolib: it is on and the library is not there
for name, cfg, why in (('refused', dict(), 'the config of this scene does not have `people` on'),
                       ('nolib', dict(people=True, assets_dir=str(base / 'no-assets')), 'the motion-capture library is not in place (~/assets/mocap: MANIFEST.json, actions.json missing)')):
    run = base / name
    rc, out = scene(run, continued(run, src, **cfg), notes=dict(S1=NOTE.replace('candidates: 3', 'candidates: 1')), votes={'*': ['after', 'tie']})
    st, rec = ended(run, rc, out)
    r1 = st['revise']['S1']
    assert r1['people'] == dict(asked=ASK, state='refused', why=why) and r1['hints']['people'] == ASK, r1.get('people')
    assert r1['read'] == ['the hint `people` is refused: ' + why] and 'note of S1: the hint `people` is refused' in (run / 'sched.log').read_text(), r1['read']
    assert not [n for n in tasks(run) if n.startswith('ppl_')], tasks(run)
    p = prompt(run, 'S1rva')
    assert NOMARK in p and MARK not in p and 'It cannot be given here:\n%s.' % why in p and 'The note asks for this: %s.' % ASK in p, p[-3000:]
    assert 'the check of the people kit' not in p and not (run / 's/S1rva/work/out/shot_s1_people.py').exists()
    a = cand(r1, 'S1rva')                            # the revision is a revision like any other: voted on, and kept by these votes
    assert a['result'] == 'kept' and 'people' not in a and r1['state'] == 'revised', a
    assert not rj(run / 'lanes/record.json', {}).get('people', {}).get('shots'), rj(run / 'lanes/record.json')
    print('%s: the hint is refused (%s), the session is told, no check, the revision is voted on' % (name, why), flush=True)

# plain: notes without the hint. A copy of this tree without the people part makes the same run.
bare = base / 'tree-without'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
role = (bare / 'roles/REVISE.md').read_text()
assert role.count('<!--RPEOPLE-->') == 2 and role.count('<!--RNOPEOPLE-->') == 1
(bare / 'roles/REVISE.md').write_text(lib.cut(lib.cut(role, 'RPEOPLE', keep=False), 'RNOPEOPLE', keep=False))
assert 'eople' not in (bare / 'roles/REVISE.md').read_text(), 'the role text speaks of people outside the two parts'
with c2vtree.find('revise.py', bare).open('a') as f:
    f.write('''

def _gone(*a, **kw):
    raise AssertionError('the people part of revise.py was used for a note without the hint `people`')


people_literal = people_block = people_verdict = _gone
for _name in ('people_of', 'people_task', 'people_gate', 'people_record'):
    setattr(Revise, _name, _gone)
''')
PLAIN = dict(S1='candidates: 2\n\nThe shot is too dark: lift it by a third of a stop.\n', S2='stage: motion\n\nThe box should turn faster, towards the camera.\n')
snaps = []
for name, by in (('plain', None), ('plain2', None), ('plain-without', bare)):
    run = base / name
    rc, out = scene(run, continued(run, src), notes=PLAIN, votes={'S1rva': ['after', 'tie'], 'S1rvb': ['after', 'before'], 'S2rva': ['after', 'tie']}, by=by)
    st, rec = ended(run, rc, out)
    assert rec['revised'] == ['S1', 'S2'] and st['revise']['S1']['version'] == 'S1rva' and not [n for n in tasks(run) if n.startswith('ppl_')], (name, rec['revised'])
    assert not any('people' in e or 'people' in e['hints'] for e in rec['shots'].values()) and not (run / 'lanes').exists(), name
    snaps.append(snapshot(run, by or tree))
a, b, c = snaps
noise = differ(a, b)
n = len(dict(leaves(a)))
assert len(a['tasks']) > 25 and len(a['prompts']) > 20 and n > 1000 and len(noise) < n / 5, (len(a['tasks']), len(a['prompts']), n, len(noise))
assert a['prompts'] == b['prompts'] == c['prompts'] and sorted(a['tasks']) == sorted(c['tasks']), 'a note without the hint is asked something else'
extra = beyond(a, c, noise)
assert not extra, 'a note without the hint `people`: the run differs with and without the people part in %d places, the first: %s' % (len(extra), extra[:8])
assert tree_print(src) == before, 'the delivered run was changed'
print('revise_people ok: the gate on the real kit; asked, refused twice; without the hint %d tasks, %d prompts and %d values are the same without the people part'
      % (len(a['tasks']), len(a['prompts']), n))
