# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""People, archive material and 2D design sequences, wired into the scene scheduler and the film driver.

Fake scenes (see _gfx_scene.py) with stand-ins for the lanes' tasks, then the film driver's functions on small
folders. A finding of a check never stops the scene: it is written down and stands against a public release.
"""
import shutil
from pathlib import Path

from _gfx import flat_png, py, root as tmp, run as sh
from _gfx_runs import WHOLE, rd, scene, tree, twins

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lanerun

LANE = ('gfx_', 'gfxp_', 'gk_', 'need_', 'ppl_', 'arc_', 'design')
A = tree / 'kit' / 'archive' / 'archive.py'
pack = tmp / 'pack'
M = pack / 'MANIFEST.json'
(pack / 'files').mkdir(parents=True)
photo = flat_png(pack / 'files' / 'photo.png', (64, 36), '0x406080')
QUOTE = 'This image is in the public domain and may be used for any purpose without permission.'
sh([py, A, 'new', M, '--pack', 'test'])
sh([py, A, 'add', M, photo, '--id', 'photo', '--kind', 'event', '--what', 'the yard at dawn', '--class', 'PD', '--quote', QUOTE,
    '--source-url', 'https://example.org/item/1', '--licence', 'Public domain', '--licence-url', 'https://example.org/rights',
    '--verified', 'item page and rights page, read 2026-12-20'])
ASSETS = tree / 'tests' / 'data' / 'gfx'           # holds mocap/MANIFEST.json: the licence record of three test clips

base = scene('base', dict(cfg={}))
T0 = base.names()
assert not [t for t in T0 if t.startswith(LANE)] and not (base.run / 'lanes').exists() and not (base.run / 'hand/LICENCES.md').exists()

# 1. a scene with people and archive material: the checks run beside the farm on CPUs, every session can read the
# pack and is told what it may use; one shot loads a file that is not in the pack
BLOCK = dict(seed=3, roles=[dict(id='walkers', count=2, tags=['walk'], paths=[[[0, 0, 0], [6, 0, 0]]], shots=['S1']), dict(id='nobody')])
both = dict(cfg=dict(people=True, people_brief='two walkers cross the yard at dawn', archive=True, archive_items=['photo'], archive_pack=str(pack),
                     assets_dir=str(ASSETS)), people=BLOCK, play={'arc_S2': 'stranger'})
s = scene('yard', both)
got = s.names() - T0
assert got == {'ppl_S1', 'arc_S1', 'arc_S2'} and T0 <= s.names(), sorted(got)       # people only in the shot that has them
con = s.contract()
assert con['people']['library'] == '~/assets/mocap' and [r['id'] for r in con['people']['roles']] == ['walkers'], con.get('people')
assert 'people' not in base.contract()
text = (s.run / 'hand/LICENCES.md').read_text()
assert '`photo`' in text and 'Public domain' in text and 'mocap.cs.cmu.edu' in text and 'read again before a public release' in text, text
shown = [t for t in sorted(s.tasks()) if any(x.endswith(':ref/archive') for x in s.task(t).get('ro') or [])]
cmds = [t for t in sorted(s.tasks()) if s.task(t)['kind'] == 'cmd']
judges = [t for t in sorted(s.tasks()) if s.task(t).get('images')]
assert cmds and set(cmds) <= set(shown) and not set(judges) & set(shown) and set(s.by_role('lead')) <= set(shown), (len(cmds), len(shown), len(judges))
assert all(x.split(':')[0] == str(pack) for t in shown for x in s.task(t)['ro'] if x.endswith(':ref/archive'))
assert not [t for t in base.tasks() if any('archive' in x for x in base.task(t).get('ro') or [])]
lead = s.prompt(s.by_role('lead')[0])
assert 'two walkers cross the yard at dawn' in lead and '`photo`' in lead and 'people.py' in lead and 'blendcheck.py' in lead and 'onpic.py' not in lead
r = s.rec()
assert r['people']['shots'] == dict(S1=dict(task='ppl_S1', state='ok', figures=1, problems=[])), r['people']
assert r['archive']['shots']['S1'] == dict(task='arc_S1', state='ok', used=['photo'], strangers=[]), r['archive']
assert r['archive']['shots']['S2'] == dict(task='arc_S2', state='failed', used=['photo'], strangers=['/work/ref/img/found.png']), r['archive']
lic = rd(s.run / 'lanes/LICENCES.json')
assert not lic['release_ok'] and [i['id'] for i in lic['archive']['items']] == ['photo'] and lic['people']['figures'] == 1, lic
why = ' | '.join(lic['before_release'])
assert 'not an admitted item of the archive pack: S2: /work/ref/img/found.png' in why and 'motion capture: ' in why and 'mocap.cs.cmu.edu' in why, why
b = s.book()
assert all(b[n]['kind'] == 'cmd' and b[n]['ngpu'] == 0 for n in got), b
print('people and archive: +%d CPU tasks, %d of %d tasks read the pack, the scene ended well with a stranger on record' % (len(got), len(shown), len(s.tasks())), flush=True)

# 2. the people check finds a problem and one archive check does not run; the contract of another scene has no
# usable block: all go on
prob = scene('problems', dict(both, play={'ppl_S1': 'problems', 'arc_S1': 'crash'}))
r = prob.rec()
assert r['people']['shots']['S1']['state'] == 'failed' and 'stands 300 px tall' in r['people']['shots']['S1']['problems'][0], r['people']
lic = rd(prob.run / 'lanes/LICENCES.json')
assert lic['people']['problems'] == dict(S1=r['people']['shots']['S1']['problems'])
assert r['archive']['shots']['S1']['state'] == 'not checked' and r['archive']['shots']['S2']['state'] == 'ok', r['archive']       # a check that did not run
assert not lic['release_ok'] and 'shot S1 was not compared with the archive pack' in lic['before_release'], lic
told = rd(prob.run / 'film/delivery.json')          # ... it was tried once more, and the scene's own record and last line say what was not checked (deliver.py)
assert 'arc_S1r' in prob.tasks() and told['tasks']['arc_S1']['state'] == 'failed' and len(told['tasks']['arc_S1']['tries']) == 2, told
assert told['lacks']['archive check S1']['what'] == 'shot S1 was not compared with the archive pack' and list(told['lacks']) == ['archive check S1'], told['lacks']
assert 'THIS SCENE LACKS 1 THING IT WAS ASKED TO CARRY: (1) shot S1 was not compared with the archive pack' in prob.out
assert not (s.run / 'film/delivery.json').exists() and 'LACKS' not in s.out      # (the scene in which every check ran has no such record)
none = scene('noblock', dict(cfg=dict(people=True, people_brief='two walkers', assets_dir=str(ASSETS)), people=dict(roles=[dict(id='nobody')])))
assert none.names() == T0 and 'people' not in none.contract() and 'no people' in none.rec()['people']['state'], none.rec()
assert 'no usable "people" block' in (none.run / 'hand/LICENCES.md').read_text()
# ... and a scene that may show archive material while the film has no pack is told so, and nothing is compared
nopack = scene('nopack', dict(cfg=dict(archive=True, archive_items=['photo'])))
assert nopack.names() == T0 and 'no archive pack' in (nopack.run / 'hand/LICENCES.md').read_text() and 'no archive pack' in nopack.rec()['archive']['state']

# 3. a scene that is a 2D design sequence: one session, one CPU task, the clip; no set, no farm, no GPU
SEQ = dict(WHOLE, design='full', design_seq=True, mode='solo', solo_role='GRAPHIC_SEQ.md',
           design_info=[dict(form='sequence', says='how the relay passes the signal on', source='director')])
q = scene('sequence', dict(cfg=SEQ))
assert q.res['stages'] == ['1-design', '6-farm', '7-film'] and q.tasks() == {'design', 'design_frames'}, q.res
assert all(q.task(t)['ngpu'] == 0 for t in q.tasks()) and q.task('design_frames')['kind'] == 'cmd'
con, plan = q.contract(), rd(q.run / 'farm/plan.json')
assert [(x['id'], x['frames']) for x in con['shots']] == [(g['sid'], g['frames']) for g in plan['groups']] == [('S1', 10), ('S2', 8)]
assert plan['design'] and (q.run / 'farm/closed').is_file() and len(list((q.run / 'farm/out').glob('*.png'))) == 18
farm, film = rd(q.run / 'stage/6-farm.json'), rd(q.run / 'stage/7-film.json')
assert farm['frames'] == 18 and farm['lost_shots'] == [] and film['frames'] == 18, (farm, film)
assert len(q.seq()) == 18 and all(Path(x).parent == (q.run / 'farm/out').resolve() for x in q.seq())
text = q.prompt('design')
assert 'seq.py' in text and 'how the relay passes the signal on' in text and '2D design sequence' in text
again = scene('sequence', dict(cfg=SEQ))             # started again: nothing is made twice
assert again.tasks() == {'design', 'design_frames'} and again.res['stages'] == q.res['stages']
# ... and when the design fails, the scene is built in Blender as such a scene was before the lanes
f = scene('seqfails', dict(cfg=SEQ, play={'design': 'empty'}), expect=None)
note = [n for n in f.rec()['notes'] if n['where'] == 'design sequence']
assert note and 'built in Blender instead' in note[0]['what'] and 'solo' in f.tasks() and 'design_frames' not in f.tasks(), (f.rec(), sorted(f.tasks()))
assert 'it is a designed sequence, not a place' in f.prompt('solo') and '2D design sequence' not in f.prompt('solo')
lack = rd(f.run / 'film/delivery.json')['lacks']['design sequence']       # ... and the scene's record says that it is not the sequence that was asked for
assert lack['what'] == 'the scene was to be a 2D design sequence and is built in Blender instead' and lack['why'], lack
assert not (q.run / 'film/delivery.json').exists()
print('sequence: stages %s; after a failed design the scene went on as a built one (stand-in exit %s)' % (q.res['stages'], f.res.get('rc')), flush=True)

# 4. the film driver's side
assert lanerun.film_cfg({}) == {} and lanerun.film_row({}, dict(kind='graphic', info=dict(form='sequence', says='how the relay works'))) == {}
assert lanerun.scene_cfg({}, dict(kind='set', people='walkers', archive=['photo'])) == {} and lanerun.show_tail({}) == ''
assert lanerun.film_start(tmp / 'film0', tmp / 'ref0', 'text', {}) is None and lanerun.film_licences(tmp / 'film0', [], {}) is None
assert not (tmp / 'film0').exists() and not (tmp / 'ref0').exists()
on = dict(design='onpicture')
assert lanerun.film_cfg(on) == {} and lanerun.scene_cfg(on, dict(kind='set')) == dict(design='onpicture')
row = dict(file='scene_1.md', kind='set', info=[dict(form='onpicture', shot='the wide', says='which mast is the relay')], people='two walkers', archive=['photo'])
assert lanerun.film_row(on, row) == dict(info=[dict(form='onpicture', says='which mast is the relay', source='director', shot='the wide')])
u = lanerun.scene_cfg(dict(on, gfx_wait_min=5), row)
assert u['design'] == 'onpicture' and u['design_info'][0]['shot'] == 'the wide' and u['gfx_wait_min'] == 5 and 'people' not in u and 'archive' not in u, u
full = dict(design='full', archive=True, people=True)
assert lanerun.film_cfg(full) == dict(graphic=True, graphic_by_lane=True) and lanerun.film_cfg(dict(full, graphic=True)) == dict(graphic=True)
full.update(lanerun.film_cfg(full))
assert lanerun.film_row(full, dict(kind='graphic', file='scene_2.md')) == dict(kind='set'), 'a graphic scene nobody gave a reason for stayed one'
g = dict(kind='graphic', file='scene_2.md', info=dict(form='sequence', says='how the relay passes the signal on'))
assert 'kind' not in lanerun.film_row(full, g) and lanerun.scene_cfg(full, dict(g, **lanerun.film_row(full, g)))['design_seq'] is True
u = lanerun.scene_cfg(full, row, tmp / 'ref1')
assert u['people'] is True and u['people_brief'] == 'two walkers' and u['archive_items'] == ['photo'] and 'archive_pack' not in u, u
# a film whose rows are rebuilt from the file names still reads the lanes' keys of its own film.json
fj = dict(scenes=[dict(title='one'), dict(title='two', people='two walkers', archive=['photo'])])
assert lanerun.film_row(full, dict(file='scene_2.md', kind='set'), fj) == dict(archive=['photo'], people='two walkers')
assert lanerun.film_row(full, dict(file='scene_1.md', kind='set'), fj) == {}
bad = dict(design='on', people=True)
assert lanerun.film_cfg(bad) == {} and 'design' not in bad and 'people' not in bad and lanerun.show_tail(bad) == ''       # a misspelt switch: off, and said
# the archive pack of a film that was given one: checked, copied beside the reference pack, shown to the showrunner
fcfg = dict(archive=True, archive_pack=str(pack))
log = []
st = lanerun.film_start(tmp / 'film1', tmp / 'ref1', 'the film text', fcfg, lambda *a: log.append(' '.join(str(x) for x in a)))
assert st['ok'] and st['items'] == 1 and (tmp / 'ref1/archive/files/photo.png').is_file() and rd(tmp / 'film1/lanes/archive.json')['ok'], (st, log)
assert any('config error' in x for x in log) and any('archive pack ready: 1 items' in x for x in log), log
tail = lanerun.show_tail(fcfg, tmp / 'ref1')
assert '`photo`: the yard at dawn' in tail and '"archive": ["id", ...]' in tail and 'info' not in tail, tail
assert lanerun.scene_cfg(fcfg, dict(kind='set', archive=['photo']), tmp / 'ref1')['archive_pack'] == str(tmp / 'ref1/archive')
shutil.copyfile(M, tmp / 'broken.json')
(tmp / 'brokenpack').mkdir()
(tmp / 'brokenpack/MANIFEST.json').write_text((tmp / 'broken.json').read_text().replace('Public domain', ''))
st = lanerun.film_start(tmp / 'film2', tmp / 'ref2', 'the film text', dict(archive=True, archive_pack=str(tmp / 'brokenpack')), lambda *a: None)
assert st and not st['ok'] and not (tmp / 'ref2/archive').exists(), st
assert 'No archive pack could be made' in lanerun.show_tail(fcfg, tmp / 'ref2')
# the licence record of the film: every scene's record, and one sentence for each thing that stands against a release
out = lanerun.film_licences(tmp / 'film1', [s.run, base.run, q.run], fcfg, lambda *a: None)
assert not out['release_ok'] and any(x.startswith('yard: ') for x in out['before_release']) and out['scenes']['base'] is None and out['archive']['ok'], out
assert rd(tmp / 'film1/film/LICENCES.json') == out
clean = lanerun.film_licences(tmp / 'film3', [base.run], fcfg, lambda *a: None)
assert clean['release_ok'] and clean['before_release'] == []
shutil.rmtree(base.run.parent, ignore_errors=True)
print('gfx_wire_lanes ok')
