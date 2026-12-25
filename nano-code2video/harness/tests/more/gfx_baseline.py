# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film that turns no lane on gets exactly the prompts and the scene list of a tree without the lanes.

The same probe runs twice in fresh interpreters: on this tree, and on a copy from which every file of the
lanes is taken away (the four kit folders, the lane section, the two lane roles). With the default config both
must give the same scene text, card list, role texts and scene kinds, byte for byte; if a film without a switch
read any lane file, the copy would differ or fail. Then the switch functions themselves: empty for no key,
empty for a permitted film whose contracts carry no trigger, something only when film and trigger both say so.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from _gfx import root, tree, write, read

LANE_FILES = ('kit/graphic', 'kit/onpicture', 'kit/archive', 'kit/people', 'kit/DESIGN_LANE.md', 'roles/GRAPHIC_ONPIC.md', 'roles/GRAPHIC_SEQ.md',
              'roles/ARCHIVE.md', 'judge/INFOKEEP.md', 'judge/INFONEED.md', 'judge/infokeep_schema.json', 'judge/infoneed_schema.json', 'docs/LANES.md')
MARKS = ('kit/graphic', 'kit/onpicture', 'kit/archive', 'kit/people', 'DESIGN_LANE', 'ARCHIVE.md', 'Design lane and people', 'onpic.py', 'seq.py')
PROBE = r'''
import json, sys
from pathlib import Path
tree, out = Path(sys.argv[1]).resolve(), sys.argv[2]
sys.path.insert(0, str(tree / 'tests' / 'core'))
sys.argv = [sys.argv[0], str(tree)]
from fixture import *
import c2vtree  # noqa: E402
rec = {}


def role_text(m, p):
    t = m.variants(p.read_text())
    if p.name == 'REVISE.md':                        # its part on people by motion capture is kept only for a note whose request was taken (revise.py)
        t = lib.cut(lib.cut(t, 'RPEOPLE', keep=False), 'RNOPEOPLE', keep=False)
    return t


s = module()
rec['scene team'] = s.scene(True)
rec['scene solo'] = s.scene(False)
rec['cards'] = s.cards_list()
for p in sorted(s.ROLES.glob('*.md')):
    if p.name not in ('GRAPHIC_ONPIC.md', 'GRAPHIC_SEQ.md', 'ARCHIVE.md'):
        rec['scene role ' + p.name] = role_text(s, p)
show = root / 'show'
show.mkdir()
rows = [dict(file='scene_1.md', title='one', seconds=12, kind='graphic', info=dict(form='sequence', says='how the relay passes the signal on'),
             people='two walkers cross the yard', archive=['a1']),
        dict(file='scene_2.md', title='two', seconds=12, kind='set', info=[dict(form='onpicture', shot='the wide', says='which mast is the relay')])]
write(show / 'film.json', dict(scenes=rows))
for i in (1, 2):
    (show / ('scene_%d.md' % i)).write_text('A scene text that is long enough to count as a scene. ' * 6)
write(run / 'config.json', dict(scene_runs=['A', 'B'], free=True))
f = module('film')
got, fj = f.scene_list(show)
rec['film scenes'] = got
rec['film graphic'] = [f.CFG.get('graphic'), f.CFG.get('graphic_cfg')]
for p in sorted(f.ROLES.glob('*.md')):
    if p.name not in ('GRAPHIC_ONPIC.md', 'GRAPHIC_SEQ.md', 'ARCHIVE.md'):
        rec['film role ' + p.name] = role_text(f, p)
Path(out).write_text(json.dumps(rec, sort_keys=True))
'''
probe = root / 'probe.py'
probe.write_text(PROBE)
bare = root / 'bare'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
for rel in LANE_FILES:
    p = bare / rel
    assert (tree / rel).exists(), 'the tree has no %s' % rel
    shutil.rmtree(p) if p.is_dir() else p.unlink()
res = {}
for name, t in (('with', tree), ('bare', bare)):
    out = root / (name + '.json')
    p = subprocess.run([sys.executable, str(probe), str(t), str(out)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
    assert p.returncode == 0 and out.is_file(), '%s tree: the probe failed\n%s' % (name, p.stdout[-2500:])
    res[name] = read(out)
a, b = res['with'], res['bare']
assert sorted(a) == sorted(b) and len(a) > 20, (sorted(set(a) ^ set(b)), len(a))
diff = [k for k in a if a[k] != b[k]]
assert not diff, 'a film without a switch is not the same with and without the lane files: %s' % diff
for k, v in a.items():
    text = json.dumps(v)
    hit = [m for m in MARKS if m in text]
    assert not hit, 'lane text %s in "%s" of a film that turned nothing on' % (hit, k)
assert [g['kind'] for g in a['film scenes']] == ['set', 'set'] and a['film graphic'] == [False, {}], a['film scenes']
assert all(set(g) == {'file', 'title', 'seconds', 'kind'} for g in a['film scenes']), a['film scenes']

sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lanes  # noqa: E402
shots = [dict(id='S1'), dict(id='S2', info=dict(form='onpicture', says='which mast is the relay'))]
graphic = dict(kind='graphic', info=dict(form='sequence', says='how the relay passes the signal on'), people='two walkers', archive=['a1'])
for cfg in ({}, dict(design='off'), dict(design=None, archive=False, people=False), dict(graphic=True)):
    assert lanes.state(cfg) == dict(design='off', archive=False, people=False)
    assert lanes.scene_tail(cfg) == '' and lanes.show_tail(cfg) == '' and not lanes.any_on(cfg)
    assert lanes.film_updates(cfg) == {} and lanes.scene_updates(cfg, graphic) == {} and lanes.needs(cfg, root) == []
    assert lanes.triggers(cfg, shots[1]) == [] and lanes.refused(cfg, shots) == [('S2', 'the film does not permit the form onpicture (design: off)')]
    for args in (('GRAPHIC.md', cfg, 'onpicture'), ('GRAPHIC.md', cfg, 'sequence'), ('GRAPHIC.md', cfg, 'built'), ('ARCHIVE.md', cfg)):
        try:
            lanes.role(*args)
            raise AssertionError('%s was read by a film that did not turn its lane on' % args[0])
        except ValueError as exc:
            assert 'read only when' in str(exc), exc
# a film that permits everything, a scene that asks for nothing: nothing starts, nothing is passed on
full = dict(design='full', archive=True, people=True)
assert lanes.triggers(full, dict(id='S2', info={})) == [] and lanes.scene_updates(full, dict(kind='set')) == {}
assert lanes.scene_updates(full, dict(kind='graphic')) == {}, 'a graphic scene without the information it carries started a design'
# film and trigger together: the trigger counts, for that shot only (the tasks it starts: gfx_wire_design.py)
t = [lanes.triggers(dict(design='onpicture'), x) for x in shots]
assert t[0] == [] and t[1] == [dict(form='onpicture', says='which mast is the relay', source='director')], t
assert lanes.scene_updates(dict(design='onpicture'), graphic) == {}, 'a sequence was allowed in a film that permits only graphics on the picture'
u = lanes.scene_updates(full, graphic)
assert u['mode'] == 'solo' and u['solo_role'] == 'GRAPHIC_SEQ.md' and u['design_seq'] and u['people'] and u['archive_items'] == ['a1']
assert lanes.film_updates(full) == dict(graphic=True) and lanes.film_updates(dict(design='onpicture')) == {}
# the keep rule: wins "understands more" and does not lose "fits the film"
assert lanes.keep((5, 1), (3, 3)) and lanes.keep((6, 0), (4, 2)) and not lanes.keep((5, 1), (2, 4)) and not lanes.keep((3, 3), (6, 0))
# a misspelt switch is an error, not "off"
for bad in (dict(design='on'), dict(design=True), dict(archive='yes')):
    try:
        lanes.state(bad)
        raise AssertionError('accepted %s' % bad)
    except ValueError:
        pass
# the texts of the lanes: each level shows its own parts and no other
on, fu, ar, pe = (lanes.scene_tail(c) for c in (dict(design='onpicture'), dict(design='full'), dict(archive=True), dict(people=True)))
assert on.lstrip().startswith('## Design lane and people') and 'onpic.py' in on and 'seq.py' not in on and 'blendcheck.py' not in on and 'people.py' not in on
assert 'onpic.py' in fu and 'seq.py' in fu and 'blendcheck.py' in ar and 'onpic.py' not in ar and 'people.py' in pe and 'onpic.py' not in pe
assert all('<!--' not in x for x in (on, fu, ar, pe))
g1, g2 = lanes.role('GRAPHIC.md', dict(design='onpicture'), 'onpicture'), lanes.role('GRAPHIC.md', dict(design='full'), 'sequence')
assert 'onpic.py' in g1 and 'seq.py' not in g1 and 'seq.py' in g2 and 'onpic.py' not in g2 and '<!--' not in g1 + g2
try:
    lanes.role('GRAPHIC.md', dict(design='onpicture'), 'sequence')
    raise AssertionError('a sequence role was read in a film that permits only graphics on the picture')
except ValueError:
    pass
# the Blender route of a design sequence is the role as it was before the lanes, to the byte
import hashlib  # noqa: E402
g3 = lanes.role('GRAPHIC.md', dict(design='full', design_route='blender'), 'built')
assert hashlib.sha256(g3.encode()).hexdigest() == 'd8862fba2d24c173b091613abe185f936a9e65064796f82721e34cf71d2ab770', 'the built route changed'
raw = (tree / 'roles' / 'GRAPHIC.md').read_text()     # the file: that role and one marked line, kept only in a film that names the language of its words (lib.words)
plain = lanes._cut(raw, 'WORDSTYLE', False)         # the two marked lines on the words a film shows: their language, the scheme they are set by
assert raw.count('<!--WORDS-->\n') == 1 and raw.count('<!--WORDSTYLE-->\n') == 1 and lanes._cut(plain, 'WORDS', False) == g3, 'roles/GRAPHIC.md is the old role and nothing else'
assert lanes.role('GRAPHIC.md', dict(design='full', design_route='blender', words_language='English'), 'built') == lanes._cut(plain, 'WORDS', True).replace('@WORDS_LANGUAGE@', 'English') != g3
# ... and a film with the older key `graphic: true` still gets exactly that text for a scene its driver made a graphic scene
assert lanes.role('GRAPHIC.md', dict(graphic=True, mode='solo', solo_role='GRAPHIC.md'), 'built') == g3
# a trigger that went through a contract (where "from" is stored as "source") keeps who asked
kept = lanes.triggers(dict(design='onpicture'), dict(id='S2', info=dict(form='onpicture', says='which mast is the relay', **{'from': 'coldread'})))
assert kept[0]['source'] == 'coldread' and lanes.triggers(dict(design='onpicture'), dict(id='S2', info=kept)) == kept
u = lanes.scene_updates(dict(design='full', design_route='blender'), graphic)
assert u['solo_role'] == 'GRAPHIC.md' and u['design_seq'] is False and u['design_route'] == 'blender'
assert 'archive.py' in lanes.role('ARCHIVE.md', dict(archive=True))
assert 'info' in lanes.show_tail(dict(design='onpicture')) and 'sequence' not in lanes.show_tail(dict(design='onpicture'))
# the lanes' cards are not in the folder whose every file is listed to every session
assert not [p.name for p in (tree / 'kit' / 'cards').glob('*.md') if p.name.lower() in ('graphic.md', 'onpicture.md', 'archive.md', 'people.md')]
for sub in ('graphic', 'onpicture', 'archive', 'people'):
    assert (tree / 'kit' / sub / 'CARD.md').is_file()
print('gfx_baseline ok: %d texts identical with and without the lane files' % len(a))
