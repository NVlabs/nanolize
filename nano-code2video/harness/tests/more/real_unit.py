# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The pieces of the check against real photographs (realcheck.py), each on its own, without a scene.

The hooks work here over a run folder of the test; the seats they ask are kept and answered by the test (nothing is
carried out, no session exists), the pack is the small one of tests/data/real. Shown:
  off                 every hook gives back what it was given: no file, no seat, no line in the log
  nothing to check    no pack, seven pictures, an index with seven photographs: said once, nothing asked
  the index           a pack that brings img/REAL.json, or a run given `real_index`, is not asked; else the pictures
                      are sorted in questions of eight, by both families, each once
  a check             what our cuts show is asked first; then, per cut, a line-up with exactly one of ours at the
                      letter written down, the tells with ours named, and for a share of the cuts a control with
                      four photographs and nothing of ours; every picture of a question has one size and the sender
                      reduces none; the draw depends on the run and the seed and on nothing else
  the count           the rate, the controls, the tells most named, seats that never answer or were never asked
  the cost            the seats of a scene of one shot with three candidates and a pack of 170 pictures: under 150
  the way out         the text of a check, the items in the shape of the run's ledger, a delivery made once and
                      made again when the file it went to is gone
  the ledger          where the harness keeps a ledger of findings (closure.py): what gave the elected version away
                      is put into it through its `add` alone, open, with the pictures a triage seat is shown, when
                      the elected versions are taken (before any review is written). In a run whose ledger does not
                      act the section is in REVIEW.md as well; in a run whose ledger acts nothing of the check is
                      added to REVIEW.md. A finding that a seat has settled is not opened again by a restart.
                      Played with a stand-in, and with the real closure.py when this tree has one or the job shows
                      one at ~/work/closure
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import c2vtree  # noqa: E402
import ask  # noqa: E402
import configref  # noqa: E402
import lib  # noqa: E402
import realcheck  # noqa: E402
from _real import PACK, PHOTOS, sorted_as  # noqa: E402

if (Path.home() / 'bin' / 'ffmpeg').is_file():
    lib.FF = str(Path.home() / 'bin' / 'ffmpeg')
ask.FF = lib.FF
realcheck.closure = None                            # sections 1 to 7: a harness without a ledger of findings (section 8 has one)
base = Path(tempfile.mkdtemp(prefix='real_unit-'))
asked, answers, started, said, homeless, SENT = {}, {}, {}, [], [], {}


# ---------------------------------------------------------------- the stand-ins: seats are written down, not carried out
def judge(name, prompt, pictures, schema, minutes=6, model='codex', advisory=False):
    assert advisory is True, 'a seat of the real check that could take a home from a seat that counts: ' + name
    if any(name.startswith(h) for h in homeless):
        raise lib.NoHome(name)
    assert name not in asked, 'asked twice: ' + name
    assert all(Path(p).is_file() for p, _ in pictures), name
    asked[name] = dict(prompt=prompt, pictures=[(Path(p), n) for p, n in pictures], schema=schema, model=model)
    lib.C.SUB[name] = dict(born=time.time(), hard=time.time() + 600)


def ballot(name, prompt, pictures, schema, model):
    q = asked[name]
    assert (prompt, [(Path(p), n) for p, n in pictures], schema, model) == (q['prompt'], q['pictures'], q['schema'], q['model']), 'read as another question: ' + name
    return answers[name]


def code_task(name, files, cmd, ngpu=1, minutes=10.0, excl=False, ro=None, kit=None):
    assert name not in started and ngpu == 0, name
    started[name] = dict(files=[(str(a), b) for a, b in files], cmd=cmd, ro=ro)
    lib.C.SUB[name] = dict(born=time.time(), hard=time.time() + 600)


lib.judge, lib.ballot, lib.code_task = judge, ballot, code_task


def world(name, cfg, ref=PACK, sub='a'):
    """A new run folder and the hooks over it."""
    run = base / sub / name
    (run / 'q' / 'done').mkdir(parents=True)
    (run / 'tasks').mkdir()
    lib.C.RUN, lib.C.S, lib.C.Q, lib.C.SUB, lib.C.CFG = run, run / 's', run / 'q', {}, dict(cfg)
    asked.clear(), answers.clear(), started.clear()
    del said[:], homeless[:]
    return realcheck.Real(dict(CFG=dict(cfg), RUN=run, REF=Path(ref), NOTES=run / 'notes', ROLES=tree / 'roles',
                               log=lambda *a: said.append(' '.join(str(x) for x in a))))


def answer(name, a):
    assert lib.valid_answer(a, json.loads((tree / 'judge' / asked[name]['schema']).read_text())), (name, a)
    answers[name] = a
    (lib.C.Q / 'done' / (name + '.json')).write_text(json.dumps(dict(rc=0)))


def sent(name):
    """One question as the sender would put it into a message: its pictures under their names; none may be reduced.
    Returns the sizes of the pictures."""
    q = asked[name]
    d = base / 'sent' / lib.C.RUN.parent.name / name
    if d not in SENT:
        d.mkdir(parents=True)
        names = [n for _, n in q['pictures']]
        for src, n in q['pictures']:
            shutil.copyfile(src, d / n)
        text = lib.judge_text(q['prompt'], names, q['model'])
        assert '@' not in text and text.endswith(q['prompt']) and (q['model'] == 'codex') == (text == q['prompt']), name
        _, receipt = ask.first_message(text, d, names)
        assert not any(p['reduced'] for p in receipt['pictures']) and all(p['media_type'] == 'image/jpeg' for p in receipt['pictures']), (name, receipt)
        SENT[d] = [tuple(p['size']) for p in receipt['pictures']]
    return SENT[d]


def ff(*args):
    subprocess.run([lib.FF, '-nostdin', '-v', 'error', '-y'] + [str(a) for a in args], check=True, timeout=120)


def ours(folder, side=400):
    """A frame of ours and four square cuts of it with their boxes, as a lock leaves them."""
    folder.mkdir(parents=True, exist_ok=True)
    frame = folder / 'proof_f006.png'
    ff('-f', 'lavfi', '-i', 'testsrc2=s=960x540', '-frames:v', '1', frame)
    crops = []
    for i, k in enumerate('sclr'):
        x, y = 40 + 150 * i, 20 + 30 * i
        ff('-i', frame, '-vf', 'crop=%d:%d:%d:%d' % (side, side, x, y), '-frames:v', '1', folder / ('crop_%s.png' % k))
        crops.append(dict(k=k, file=folder / ('crop_%s.png' % k), box=[x, y, x + side, y + side]))
    return frame, crops


def indexed(real):
    """The index of the small pack, asked and answered."""
    real.index()
    plan = realcheck.read(real.root / 'index' / 'plan.json')
    for b in plan['batches']:
        answer(b['name'], dict(pictures=[sorted_as(i, n) for i, n in enumerate(b['names'])]))
    real.poll()
    return plan


SHOWN = [('no', ['hall', 'floor']), ('yes', ['workshop', 'machine']), ('yes', ['forest floor']), ('no', ['space station'])]
WALL = dict(where='centre', on='the wall behind the boxes', what='one flat colour from end to end, no patch lighter or darker than the next', ref='REF1',
            instead='REF1, left: the wall is stained, with patches of other paint', kind='surface')
FLOOR = dict(where='bottom', on='the floor under the boxes', what='the boxes do not darken the floor they stand on', ref='REF2',
             instead='REF2, bottom: a dark line where each thing meets the floor', kind='light')
EDGES = dict(where='top', on='the edges of the boxes', what='every edge is a straight line without thickness', ref='none',
             instead='edges worn round, chipped at the corners', kind='geometry')
EMPTY = dict(where='everywhere', on='the picture', what='None.', ref='none', instead='nothing', kind='lens')
TELLS = [dict(tells=[WALL, FLOOR], passes='no'), dict(tells=[WALL, EDGES, EMPTY], passes='no'), dict(tells=[FLOOR], passes='almost')]


def drawn(real, key, frame, crops, cuts, tells=True, stage='lock', name='S1a'):
    """One check up to its draw: begun, the sorting seat asked and answered, the photographs drawn."""
    assert real.begin(stage, 'S1', name, frame, crops, cuts, tells=tells, still=True, frame_no=6, size=(960, 540)) == key
    d = real.folder(key)
    before = len(asked)
    real.poll()
    real.poll()
    sort = 'zr_%s_s' % key
    assert len(asked) == before + 1 and sort in asked and not (d / 'tasks.json').exists(), 'the photographs were drawn before our cuts were sorted'
    n = len(asked[sort]['pictures'])
    answer(sort, dict(pictures=[dict(name='P%d' % (i + 1), camera=SHOWN[i][0], kinds=SHOWN[i][1], boxes=[]) for i in range(n)]))
    real.poll()
    return realcheck.read(d / 'plan.json'), realcheck.read(d / 'tasks.json')


def reply(real, key, groups, leave=()):
    """The seats of a check answered: of three judges two pick out ours and one takes all four for photographs (in the
    second cut that one picks a photograph); in a control the first picks B; the tells of TELLS."""
    for name in sorted(n for n in asked if n.startswith('zr_%s_' % key) and n[-3] in 'lct' and n not in leave and n not in answers):
        kind, ci, j = name[-3], int(name[-2]) - 1, int(name[-1])
        g = groups[ci]
        if kind == 'l':
            wrong = next(x for x in 'ABCD' if x != g['ours'])
            answer(name, dict(pick=g['ours'] if j < 2 else wrong if ci == 1 else 'none', sure='fairly', seen='the wall is one flat colour'))
        elif kind == 'c':
            answer(name, dict(pick='B' if j == 0 else 'none', sure='guess', seen='B is the cleanest of the four'))
        else:
            answer(name, TELLS[j % 3])
    real.poll()
    return realcheck.read(real.folder(key) / 'out.json')


def plain(obj, run):
    return json.loads(json.dumps(obj).replace(str(run), 'RUN'))


# ---------------------------------------------------------------- 1. off
class Continued:
    def on(self):
        return True


for cfg in ({}, dict(real_check='off'), dict(real_check='yes')):
    real = world('off', cfg, sub='off%d' % len(cfg) + str(cfg.get('real_check')))
    kw = dict(ro=['x:y'])
    assert real.mode() == 'off' and real.index() is None and real.poll() is None and real.role_note('SHOT.md', dict(SID='S1')) == '' and real.task_kw(kw) is kw
    assert real.look(dict(views={'S1': {}}, out=str(base))) == {} and real.locks([], {}) is None and real.beside([]) is None
    assert real.review('S1', 'S1a', 'text', False) == ('text', False) and real.fixed(dict(shots={})) == {} and real.finished(dict(shots={})) == {}
    assert real.elected(dict(shots=dict(S1=dict(winner='S1a')))) is None
    assert real.record('lock') == {} and real.end() is None and real.notes() == [] and not real.active()
    assert not asked and not started and not said and sorted(p.name for p in lib.C.RUN.iterdir()) == ['q', 'tasks'], (cfg, said, sorted(lib.C.RUN.iterdir()))
real = world('continued', dict(real_check='notes'))
real.g['REVISE'] = Continued()
assert real.mode() == 'off' and real.mode() == 'off' and real.index() is None and said == ['real check: a continued scene is not checked'] and not (lib.C.RUN / 'real').exists()

# ---------------------------------------------------------------- 2. nothing to check against: said once
few = base / 'few'
(few / 'img').mkdir(parents=True)
for n in PHOTOS[:7]:
    shutil.copyfile(PACK / 'img' / n, few / 'img' / n)
frame, crops = ours(base / 'ours')
for name, ref, words in (('nopack', base / 'nowhere', 'has 0 pictures, fewer than 8'), ('few', few, 'has 7 pictures, fewer than 8')):
    real = world(name, dict(real_check='notes'), ref=ref)
    for _ in range(3):
        real.index()
        real.poll()
        assert real.look(dict(views={'S1': {}}, out=str(base))) == {} and real.review('S1', 'S1a', 'text', False) == ('text', False)
        assert real.role_note('SHOT.md', dict(SID='S1')) == '' and real.task_kw(dict(a=1)) == dict(a=1) and real.fixed(dict(shots={})) == {}
    assert said == ['real check: the reference pack %s: nothing is checked' % words] and not asked and not started and not real.active(), said
    assert sorted(p.name for p in real.root.iterdir()) == ['skip.json']
own = base / 'own'
shutil.copytree(PACK, own)
brought = dict(version=1, pictures={p.name: dict(photo=p.name in PHOTOS[:7], kinds=['place'], boxes=[]) for p in realcheck.pack_pictures(own / 'img')})
(own / 'img' / 'REAL.json').write_text(json.dumps(brought))
real = world('sevenphotos', dict(real_check='report'), ref=own)
for _ in range(3):
    real.index()
    real.poll()
assert len(said) == 2 and '(pack): 7 photographs among 26 pictures' in said[0] and said[1] == \
    'real check: the reference pack has 7 photographs that are known to be photographs, fewer than 8: nothing is checked', said
assert not asked and not started and not real.active() and real.the_index() is None

# ---------------------------------------------------------------- 3. the index
# a pack that brings its own, and a run that is given one: used as they are, nobody is asked
brought['pictures'] = {n: dict(photo=n in PHOTOS, camera='yes' if n in PHOTOS else 'no', kinds=['place', 'floor'],
                               boxes=[dict(kind='floor', box=[0, 500, 1000, 1000])] if n == 'photo_hall.jpg' else []) for n in brought['pictures']}
(own / 'img' / 'REAL.json').write_text(json.dumps(brought))
real = world('brought', dict(real_check='report'), ref=own)
real.index()
real.poll()
ix = realcheck.read(real.root / 'index.json')
assert not asked and ix['source'] == 'pack' and ix['asked'] == 0 and ix['given'] == str(own / 'img' / 'REAL.json') and len(ix['pictures']) == 26, ix
assert sorted(n for n, e in ix['pictures'].items() if e['photo']) == PHOTOS and ix['pictures']['photo_hall.jpg']['boxes'] == [dict(kind='floor', box=[0, 500, 1000, 1000])]
assert ix['pictures']['photo_hall.jpg']['size'] == [576, 432] and ix['pictures']['strip_three_places.jpg']['size'] == [960, 432]
assert realcheck.read(real.root / 'pub' / 'REAL.json') == ix and real.active()
# (the photographs are measured once, by a CPU task that sees the pack's pictures and the index)
assert list(started) == ['zr_ref'] and started['zr_ref']['ro'] == ['%s:img' % (own / 'img')] and started['zr_ref']['files'] == [(str(real.root / 'index.json'), 'index.json')]
assert '~/kit/photostats.py --reference img --photos index.json --out out/REFERENCE.json' in started['zr_ref']['cmd']
kept = real.root / 'pub' / 'REAL.json'
given = base / 'given.json'
other = json.loads(kept.read_text())
other['pictures']['photo_beach.jpg']['photo'] = False
other['pictures']['photo_beach.jpg']['camera'] = 'partly'
given.write_text(json.dumps(other))
real = world('given', dict(real_check='report', real_index=str(given)), ref=own)
real.index()
gx = realcheck.read(real.root / 'index.json')
assert not asked and gx['given'] == str(given) and sorted(n for n, e in gx['pictures'].items() if e['photo']) == [n for n in PHOTOS if n != 'photo_beach.jpg']
assert {n: e for n, e in gx['pictures'].items() if n != 'photo_beach.jpg'} == {n: e for n, e in ix['pictures'].items() if n != 'photo_beach.jpg'}, 'an index written by a run is not read back as it was'

# asked: questions of eight, the two families in turn, each once; the pictures as they are sent
real = world('run', dict(real_check='notes', seed=3, fable=True))
plan = indexed(real)
IX = ['zr_ix_00', 'zr_ix_01', 'zr_ix_02', 'zr_ix_03']
assert [(b['name'], b['model'], len(b['names'])) for b in plan['batches']] == list(zip(IX, ['codex', 'claude', 'codex', 'claude'], [8, 8, 8, 2])) and not plan['left_out']
assert [n for b in plan['batches'] for n in b['names']] == sorted(['chart_room_plan.png', 'strip_three_places.jpg'] + PHOTOS)
assert asked['zr_ix_00']['prompt'].startswith('8 pictures follow, named P1 to P8. They were collected as reference material')
assert asked['zr_ix_03']['prompt'].startswith('2 pictures follow, named P1 to P2. ') and realcheck.index_text(1).startswith('One picture follows, named P1. ')
for name in IX:
    sizes = sent(name)
    assert [n for _, n in asked[name]['pictures']] == ['P%d.jpg' % (i + 1) for i in range(len(sizes))] and all(max(s) <= realcheck.THUMB for s in sizes), sizes
assert sent('zr_ix_03')[-1][0] == realcheck.THUMB and sent('zr_ix_00')[1] == (576, 432), 'the strip of three photographs is not brought down to %d, or a photograph is' % realcheck.THUMB
ix = realcheck.read(real.root / 'index.json')
assert ix['source'] == 'judges' and (ix['asked'], ix['answered']) == (4, 4) and len(ix['pictures']) == 26 and sorted(n for n, e in ix['pictures'].items() if e['photo']) == PHOTOS
assert ix['pictures']['strip_three_places.jpg']['camera'] == 'partly' and ix['pictures']['chart_room_plan.png']['camera'] == 'no'
assert ix['pictures']['photo_hall.jpg'] == dict(photo=True, camera='yes', kinds=['hall', 'floor', 'window'], boxes=[dict(kind='floor', box=[0, 500, 1000, 1000])],
                                                size=[576, 432], by='zr_ix_01')
for _ in range(3):
    real.index()
    real.poll()
assert sorted(asked) == IX and list(started) == ['zr_ref'] and sum('index of the reference pictures (judges): 24 photographs among 26' in s for s in said) == 1

# ---------------------------------------------------------------- 4. a check: what is asked, and with which pictures
run = lib.C.RUN
plan, got = drawn(real, 'lock_S1a', frame, crops, 4)
sort = asked['zr_lock_S1a_s']
assert sort['prompt'].startswith('4 pictures follow, named P1 to P4. ') and ' Use these words where one fits: ' in sort['prompt'] and sort['schema'] == 'realindex_schema.json'
words = sort['prompt'].split(' Use these words where one fits: ')[1].split('.')[0].split(', ')
assert len(words) == 40 and set(words) < {k for n in PHOTOS for k in ix['pictures'][n]['kinds']} and words[:6] == ['floor', 'forest floor', 'hall', 'tree', 'tree trunk', 'workshop'], words
# (the seat that sorts our cuts is not told that they are renders: its "taken by a camera?" is a first blind look)
assert 'render' not in sort['prompt'].split('Reply with JSON')[0].replace('3D render, a game', '') and sent('zr_lock_S1a_s') == [(400, 400)] * 4
assert [c['k'] for c in plan['crops']] == list('sclr') and plan['seed'] == real.seed('lock_S1a') and [c['place'] for c in plan['crops']] == ['left', 'centre', 'centre', 'right']
groups, tasks = got['groups'], got['tasks']
names = {k: sorted(t['name'] for t in tasks if t['kind'] == k) for k in ('lineup', 'tells', 'control')}
assert [len(names[k]) for k in ('lineup', 'tells', 'control')] == [12, 12, 3] and sorted(asked) == sorted(IX + ['zr_lock_S1a_s'] + [t['name'] for t in tasks])
assert [g['crop'] for g in groups] == list('sclr') and [g['matched'] for g in groups] == [True, True, True, False], [(g['crop'], g['matched'], g['refs']) for g in groups]
assert {r['name'] for r in groups[0]['refs'][:2]} == {'photo_hall.jpg', 'photo_hangar.jpg'} and {r['name'] for r in groups[1]['refs'][:2]} == {'photo_carpentry.jpg', 'photo_workshop.jpg'}
assert {r['name'] for r in groups[2]['refs'][:2]} == {'photo_forest_slope.jpg', 'photo_autumn_ground.jpg'} and groups[0]['kind'] == 'hall, floor' and groups[3]['kind'] == ''
use = {}
for g in groups:
    assert len(g['refs']) == 4 and len({r['name'] for r in g['refs']}) == 4 and all(r['name'] in PHOTOS for r in g['refs']), g
    assert sorted(g['order']) == [0, 1, 2, 3] and g['ours'] == 'ABCD'[g['order'].index(0)] and g['side'] % 8 == 0 and realcheck.LEAST <= g['side'] <= 400, g
    for r in g['refs']:
        use[r['name']] = use.get(r['name'], 0) + 1
assert len(use) >= 10 and max(use.values()) <= 3, 'the same few photographs are shown beside every cut: %s' % use
controls = [g for g in groups if g.get('control')]
assert len(controls) == 1 and sorted(controls[0]['control']) == [1, 2, 3, 4]
pics = real.folder('lock_S1a') / 'pics'
for ci, g in enumerate(groups):
    k, text = g['crop'], asked['zr_lock_S1a_l%d0' % (ci + 1)]['prompt']
    for j in range(3):
        q = asked['zr_lock_S1a_l%d%d' % (ci + 1, j)]
        assert [n for _, n in q['pictures']] == ['A.jpg', 'B.jpg', 'C.jpg', 'D.jpg'] and q['schema'] == 'lineup_schema.json' and q['prompt'] == text
        files = [p.name for p, _ in q['pictures']]
        assert files.count(k + '_ours.jpg') == 1 and files.index(k + '_ours.jpg') == 'ABCD'.index(g['ours']), 'not exactly one of ours at its letter: %s' % files
        assert sorted(files) == sorted([k + '_ours.jpg', k + '_r1.jpg', k + '_r2.jpg', k + '_r3.jpg']) and all(p.parent == pics for p, _ in q['pictures'])
        assert [files[i] for i in range(4)] == [k + ('_ours.jpg' if o == 0 else '_r%d.jpg' % o) for o in g['order']]
        assert set(sent('zr_lock_S1a_l%d%d' % (ci + 1, j))) == {(g['side'], g['side'])}, 'the pictures of one line-up differ in size'
        t = asked['zr_lock_S1a_t%d%d' % (ci + 1, j)]
        assert [(p.name, n) for p, n in t['pictures']] == [(k + '_ours.jpg', 'OURS.jpg'), (k + '_r1.jpg', 'REF1.jpg'), (k + '_r2.jpg', 'REF2.jpg'), (k + '_r3.jpg', 'REF3.jpg')]
        assert t['schema'] == 'tells_schema.json' and 'OURS is a still that was rendered without motion blur on purpose' in t['prompt'] and 'quick preview' not in t['prompt']
    assert {asked['zr_lock_S1a_l%d%d' % (ci + 1, j)]['model'] for j in range(3)} == {'codex', 'claude'} == {asked['zr_lock_S1a_t%d%d' % (ci + 1, j)]['model'] for j in range(3)}
    same = 'each shows the same kind of thing (%s), in different places' % g['kind']
    assert (same in text) == g['matched'] and ('they come from the same subject but need not show the same thing' in text) != g['matched'], text[:200]
    assert set(sent('zr_lock_S1a_t%d0' % (ci + 1))) == {(g['side'], g['side'])}
ci = [g['crop'] for g in groups].index(controls[0]['crop'])
for j in range(3):
    q = asked['zr_lock_S1a_c%d%d' % (ci + 1, j)]
    files = [p.name for p, _ in q['pictures']]
    assert [n for _, n in q['pictures']] == ['A.jpg', 'B.jpg', 'C.jpg', 'D.jpg'] and files == ['%s_r%d.jpg' % (controls[0]['crop'], o) for o in controls[0]['control']], files
    assert not any('ours' in f for f in files) and q['prompt'] == asked['zr_lock_S1a_l%d0' % (ci + 1)]['prompt'] and q['schema'] == 'lineup_schema.json'
    assert set(sent('zr_lock_S1a_c%d%d' % (ci + 1, j))) == {(controls[0]['side'], controls[0]['side'])}
assert 'zr_m_lock_S1a' not in started and list(started) == ['zr_ref'], 'a frame is measured before the photographs are'
first = plain(dict(groups=groups, tasks=tasks), run)

# the same run and seed draw the same; another seed, another share of controls and one family draw otherwise
again = world('run', dict(real_check='notes', seed=3, fable=True), sub='b')
indexed(again)
_, got2 = drawn(again, 'lock_S1a', frame, crops, 4)
assert plain(dict(groups=got2['groups'], tasks=got2['tasks']), lib.C.RUN) == first, 'the same run and seed draw other photographs or letters'
other = world('run', dict(real_check='notes', seed=4, fable=False, real_controls=.5, real_seats=2), sub='c')
indexed(other)
assert [b['model'] for b in realcheck.read(other.root / 'index' / 'plan.json')['batches']] == ['codex'] * 4
_, got3 = drawn(other, 'lock_S1a', frame, crops, 4)
assert [(g['ours'], g['order'], [r['name'] for r in g['refs']]) for g in got3['groups']] != [(g['ours'], g['order'], [r['name'] for r in g['refs']]) for g in groups]
assert len([g for g in got3['groups'] if g.get('control')]) == 2 and {t['model'] for t in got3['tasks']} == {'codex'}
assert {k: sum(1 for t in got3['tasks'] if t['kind'] == k) for k in ('lineup', 'tells', 'control')} == dict(lineup=8, tells=8, control=4)
none = world('run', dict(real_check='notes', seed=3, fable=True, real_controls=0), sub='d')
indexed(none)
_, got4 = drawn(none, 'lock_S1a', frame, crops, 4)
assert not [t for t in got4['tasks'] if t['kind'] == 'control'] and len(got4['tasks']) == 24

# ---------------------------------------------------------------- 5. the count, the cost, the way out
real = world('run', dict(real_check='notes', seed=3, fable=True), sub='e')
indexed(real)
run = lib.C.RUN
plan, got = drawn(real, 'lock_S1a', frame, crops, 4)
groups = got['groups']
half = reply(real, 'lock_S1a', groups, leave=[t['name'] for t in got['tasks'] if t['name'][-1] != '0'])
assert not half['complete'] and half['seats'] == dict(asked=27, answered=9, void=0, unasked=0) and half['lineup'] == dict(asked=12, answered=4, found=4, wrong=0, none=0) and half['rate'] == 1.0
o = reply(real, 'lock_S1a', groups)
assert o['complete'] and o['seats'] == dict(asked=27, answered=27, void=0, unasked=0), o['seats']
assert o['lineup'] == dict(asked=12, answered=12, found=8, wrong=1, none=3) and o['rate'] == .667 and o['control'] == dict(asked=3, answered=3, picked=1, none=2), (o['lineup'], o['control'])
assert o['first_glance'] == dict(shown=4, photograph=2) and o['passes'] == dict(yes=0, almost=4, no=8) and o['tells_asked'] == 12 and o['all_tells'] == 20 and o['measure'] is None
assert [(t['on'], t['seats'], t['kind'], t['file']) for t in o['tells']] == [
    (WALL['on'], 8, 'surface', groups[0]['refs'][0]['name']), (FLOOR['on'], 8, 'light', groups[0]['refs'][1]['name']), (EDGES['on'], 4, 'geometry', None)], o['tells']
assert o['tells'][0]['instead'] == 'left: the wall is stained, with patches of other paint' and o['matched'] is False and [c['matched'] for c in o['crops']] == [True, True, True, False]
text = realcheck.check_text(o)
for part in ('## Against real photographs: shot S1 (version S1a), frame 6\n',
             'Open these photographs beside your cut before you change anything (the judges saw them beside it): cut "s": %s.\n'
             % ', '.join('`ref/img/%s`' % r['name'] for r in groups[0]['refs'][:3]),
             'Line-up (a cut of this frame among three real photographs, the judge not told which): 8 of 12 judges picked out the render, 1 picked a photograph; '
             'shown four photographs, 1 of 3 still picked one.\n',
             '1. [surface; 8 of 12 judges; cut "s" at the left of the frame, at its centre] the wall behind the boxes: one flat colour from end to end, no patch lighter '
             'or darker than the next. The photograph `ref/img/%s` shows instead: left: the wall is stained, with patches of other paint.' % groups[0]['refs'][0]['name'],
             '2. [light; 8 of 12 judges; cut "s" at the left of the frame, at its bottom] the floor under the boxes: the boxes do not darken the floor they stand on. '
             'The photograph `ref/img/%s`' % groups[0]['refs'][1]['name'],
             '3. [geometry; 4 of 12 judges; cut "s" at the left of the frame, at its top] the edges of the boxes: every edge is a straight line without thickness. '
             'A camera would show: edges worn round, chipped at the corners.'):
    assert part in text, (part, text)
assert 'REF' not in text and '@' not in text and 'None.' not in text and 'Measured' not in text and realcheck.check_text(o, package='AA') == ''
with_measure = dict(o, measure=dict(photographs=12, sentences=['More edges are razor sharp.'], together=[]))
assert 'Measured on the whole frame against the 12 photographs of the pack (kit/photostats.py):\n- More edges are razor sharp.\n' in realcheck.check_text(with_measure)
assert 'no number lies outside what they span' in realcheck.check_text(dict(o, measure=dict(photographs=12, sentences=[], together=[])))
items = real.items(with_measure)
assert [i['id'] for i in items] == ['real:S1:lock_S1a:1', 'real:S1:lock_S1a:2', 'real:S1:lock_S1a:3', 'real:S1:lock_S1a:m1']
assert all(set(i) == {'id', 'source', 'shot', 'frames', 'text', 'level', 'state', 'by', 'why', 'version', 'at', 'pictures', 'fact'} and i['source'] == 'real' and i['state'] == 'note'
           and i['shot'] == 'S1' and i['frames'] == [6, 6] and i['version'] == 'S1a' for i in items), items
assert [(i['level'], i['by']) for i in items] == [('address', 'real_check')] * 3 + [('report', 'photostats')]
assert items[0]['text'] == ('Beside real photographs of the same kind of thing this gives the frame away as a render [surface]: the wall behind the boxes (at the left of the frame, '
                            'at the centre of that cut): one flat colour from end to end, no patch lighter or darker than the next. The photograph `ref/img/%s` shows instead: '
                            'left: the wall is stained, with patches of other paint.' % groups[0]['refs'][0]['name']), items[0]['text']
assert items[2]['text'].endswith('A camera would show: edges worn round, chipped at the corners.') and items[3]['text'] == 'Measured on the whole frame against the photographs of the reference pack: More edges are razor sharp.'
# (the pictures of a finding: our cut and the photograph that shows it right, the very files the judges were sent)
pics = real.folder('lock_S1a') / 'pics'
assert [i['pictures'] for i in items] == [[str(pics / 's_ours.jpg'), str(pics / 's_r1.jpg')], [str(pics / 's_ours.jpg'), str(pics / 's_r2.jpg')], [str(pics / 's_ours.jpg')], []]
assert all(Path(f).is_file() for i in items for f in i['pictures']) and 'the second a real photograph' in items[0]['fact'] and 'The picture of this finding' in items[2]['fact'] and items[3]['fact'] == ''

# the fix session's review: the text is frozen when it is first asked for, a tell that two judges named may open the session
assert real.review('S1', 'S1a', 'REVIEW\n', False) == ('REVIEW\n' + text, True) and real.review('S1', None, 'REVIEW\n', False) == ('REVIEW\n', False)
answers['zr_lock_S1a_l10'] = dict(pick='none', sure='guess', seen='x')
real.poll()
assert realcheck.read(real.folder('lock_S1a') / 'out.json')['lineup']['found'] == 7 and real.review('S1', 'S1a', '', False) == (text, True), 'the review text changed after it was given'
assert real.review('S1', 'S1zz', 'REVIEW\n', False) == ('REVIEW\n', False), 'a version that was never checked'
assert [i['id'] for i in real.notes()] == ['real:S1:lock_S1a:1', 'real:S1:lock_S1a:2', 'real:S1:lock_S1a:3'] and \
    list(realcheck.read(real.root / 'shots' / 'notes.json')['handed']) == ['lock_S1a:review']
real.g['CFG']['real_check'] = 'report'
assert real.review('S1', 'S1a', 'REVIEW\n', False) == ('REVIEW\n', False) and real.role_note('SHOT.md', dict(SID='S1')) == '' and real.task_kw(dict(a=1)) == dict(a=1)
real.g['CFG']['real_check'] = 'notes'
for role, word in (('BUILDER.md', 'REAL.json'), ('R2.md', '~/work/out/notes/BB.md'), ('SHOT.md', '~/work/realcheck/S1.md'), ('FIX.md', '~/work/REVIEW.md')):
    note = real.role_note(role, dict(SID='S1', ID='BB'))
    assert note.startswith('\n\n**') and word in note and '@' not in note and '~/kit/photostats.py PICTURE' in note and '==' not in note, (role, note)
assert real.role_note('LEAD.md', {}) == '' and real.task_kw(dict(ro=['a:b'], x=1)) == dict(ro=['a:b', '%s:realcheck' % (real.root / 'pub')], x=1)

# a seat that never answers ends as void when its time is long over; a seat no home was free for stays unasked, said once
plan2, got2 = drawn(real, 'fix_S1', frame, crops, 2, tells=False, stage='fix', name='S1')
assert len(got2['tasks']) == 9 and not [t for t in got2['tasks'] if t['kind'] == 'tells']
lost = 'zr_fix_S1_l21'
o2 = reply(real, 'fix_S1', got2['groups'], leave=[lost])
assert not o2['complete'] and o2['seats'] == dict(asked=9, answered=8, void=0, unasked=0)
lib.C.SUB[lost]['hard'] = time.time() - realcheck.LOST - 5
real.poll()
o2 = realcheck.read(real.folder('fix_S1') / 'out.json')
assert o2['complete'] and o2['seats'] == dict(asked=9, answered=8, void=1, unasked=0) and o2['lineup'] == dict(asked=6, answered=5, found=3, wrong=1, none=1), o2
homeless.append('zr_finish_S1_t')
plan3, got3 = drawn(real, 'finish_S1', frame, crops, 4, stage='finish', name='S1')
o3 = reply(real, 'finish_S1', got3['groups'])
real.poll()
assert not o3['complete'] and o3['seats'] == dict(asked=15, answered=15, void=0, unasked=12) and o3['tells_asked'] == 0 and o3['rate'] == .667, o3['seats']
assert sum('no prepared home is free for seats that decide nothing' in s for s in said) == 1
assert real.record('lock') == dict(real=dict(mode='notes', checks=dict(lock_S1a=dict(shot='S1', version='S1a', rate=.583, lineup=dict(asked=12, answered=12, found=7, wrong=1, none=4),
                                                                                control=dict(asked=3, answered=3, picked=1, none=2), tells=3, complete=True))))
assert sorted(real.record('lock', 'fix', 'finish')['real']['checks']) == ['finish_S1', 'fix_S1', 'lock_S1a'] and real.record('look') == {}
table = realcheck.read(run / 'reports' / 'real.json')
assert table['mode'] == 'notes' and table['index'] == dict(source='judges', pictures=26, photographs=24, asked=4, answered=4) and sorted(table['checks']) == ['finish_S1', 'fix_S1', 'lock_S1a']
assert table['totals']['lineup'] == dict(asked=30, answered=29, found=18, wrong=3, none=8) and table['totals']['rate'] == round(18 / 29., 3), table['totals']
assert table['totals']['control'] == dict(asked=9, answered=9, picked=3, none=6) and table['totals']['control_rate'] == .333 and table['notes'] == ['lock_S1a:review']

# the cost of a scene of one shot with three candidates: the set view and the finish in full, each version and an
# accepted fix on half the cuts (the fix without the tells), and a pack of 170 pictures sorted eight a question
_, lock2 = drawn(real, 'lock_S1b', frame, crops, 2, name='S1b')
seats = dict(full=1 + len(got['tasks']), lock=1 + len(lock2['tasks']), fix=1 + len(got2['tasks']))
calls = seats['full'] + 3 * seats['lock'] + seats['fix'] + seats['full'] + -(-170 // realcheck.BATCH)
assert seats == dict(full=28, lock=16, fix=10) and calls == 136 < 150, (seats, calls)

# the one way out: a delivery is made once; when the file it was added to is gone (a redo moved the notes), it is made again
note = run / 'notes' / 'AA.md'
assert real.hand_on(note, 'HEAD of a note\nbody\n\n', items[:2], 'lock_S1a:notes:AA', append=True) and not real.hand_on(note, 'HEAD of a note\nbody\n\n', items[:2], 'lock_S1a:notes:AA', append=True)
assert note.read_text() == 'HEAD of a note\nbody\n\n' and len(real.notes()) == 3
note.write_text('what a critic wrote\n')
assert real.hand_on(note, 'HEAD of a note\nbody\n\n', items[:2], 'lock_S1a:notes:AA', append=True) and note.read_text() == 'what a critic wrote\nHEAD of a note\nbody\n\n'
assert real.hand_on(run / 'real' / 'pub' / 'S1.md', 'text', [items[3]], 'lock_S1a:shot') and not real.hand_on(run / 'real' / 'pub' / 'S1.md', 'other', [], 'lock_S1a:shot')
assert [i['id'] for i in real.notes()][-1] == 'real:S1:lock_S1a:m1' and len(real.notes()) == 4 and (run / 'real' / 'pub' / 'S1.md').read_text() == 'text'

# ---------------------------------------------------------------- 6. the set view: which cuts, and to whom the notes go
views = base / 'set' / 'views'
views.mkdir(parents=True)
shutil.copyfile(frame, views / 'S1.png')
packs = {}
for pid, share, cuts in (('AA', .2, (0, 1)), ('BB', .5, (2,)), ('CC', .3, (3,))):
    packs[pid] = dict(pixel_share=share, crops=[])
    for i, c in enumerate(cuts):
        shutil.copyfile(crops[c]['file'], views / ('%s_S1_%d.png' % (pid, i)))
        packs[pid]['crops'].append(dict(file='%s_S1_%d.png' % (pid, i), box=crops[c]['box']))
real = world('run', dict(real_check='notes', seed=3, fable=True, real_crops=4), sub='f')
indexed(real)
run = lib.C.RUN
assert real.look(dict(out=str(base / 'set'), views=dict(S1=dict(frame=6, packages=packs), S9=dict(frame=1, packages={})))) == dict(real=dict(mode='notes', checks=dict(look_S1=dict(asked=False))))
plan = realcheck.read(real.folder('look_S1') / 'plan.json')
assert [(c['k'], c['package']) for c in plan['crops']] == [('BB1', 'BB'), ('CC1', 'CC'), ('AA1', 'AA'), ('AA2', 'AA')] and plan['group'] == 'look' and plan['tells'], plan['crops']
assert real.folder('look_S1') == run / 'real' / 'set' / 'look_S1' and real.folder('lock_S1a') == run / 'real' / 'shots' / 'lock_S1a'
answer('zr_look_S1_s', dict(pictures=[dict(name='P%d' % (i + 1), camera=SHOWN[i][0], kinds=SHOWN[i][1], boxes=[]) for i in range(4)]))
real.poll()
got = realcheck.read(real.folder('look_S1') / 'tasks.json')
assert 'OURS is a quick preview of a set that is still being built' in asked['zr_look_S1_t10']['prompt'] and len(got['tasks']) == 27
assert not (run / 'notes').exists() and not list((real.root / 'pub').glob('*.md'))
o = reply(real, 'look_S1', got['groups'])
for _ in range(3):
    real.poll()
aa, bb = (run / 'notes' / 'AA.md').read_text(), (run / 'notes' / 'BB.md').read_text()
assert aa.count('## Against real photographs: shot S1, frame 6') == 1 == bb.count('## Against real photographs: shot S1, frame 6') and (run / 'notes' / 'CC.md').is_file()
# (each package is told what the judges of its own cuts said, counted among them: BB has one cut, AA two, CC the cut where one judge picked a photograph)
assert 'cut "BB1"' in bb and 'cut "AA' not in bb and 'cut "AA1"' in aa and 'cut "BB1"' not in aa and 'Measured' not in aa, (aa, bb)
assert '[surface; 2 of 3 judges; cut "BB1"' in bb and 'that shows package BB among three real photographs of the same kind of thing, the judge not told which): 2 of 3 judges picked out the render;' in bb, bb
assert '[surface; 4 of 6 judges; cut "AA1"' in aa and 'that shows package AA among three real photographs, the judge not told which): 4 of 6 judges picked out the render;' in aa, aa
assert '2 of 3 judges picked out the render, 1 picked a photograph; shown four photographs (in this frame as a whole), 1 of 3 still picked one.' in (run / 'notes' / 'CC.md').read_text()
whole = (real.root / 'pub' / 'S1.md').read_text()
assert whole == realcheck.check_text(o) and 'cut "BB1"' in whole and sorted(realcheck.read(real.root / 'set' / 'notes.json')['handed']) == [
    'look_S1:notes:AA', 'look_S1:notes:BB', 'look_S1:notes:CC', 'look_S1:shot']
assert all(i['source'] == 'real' and i['frames'] == [6, 6] for i in real.notes()) and len(real.notes()) == 3
(run / 'notes' / 'AA.md').unlink()
real.poll()
assert (run / 'notes' / 'AA.md').read_text() == aa and (run / 'notes' / 'BB.md').read_text() == bb, 'a note that a redo moved away is not written again, or one that is there is written twice'

# ---------------------------------------------------------------- 7. the small tools
V = realcheck.valid_index
assert V('x') is None and V(dict(photo=True))['camera'] == 'yes' and V(dict(camera='maybe')) == dict(photo=False, camera='no', kinds=[], boxes=[]) and not V(dict(camera='partly'))['photo']
e = V(dict(camera='yes', kinds=['Brick  Wall', ' ', 'a', 'b', 'c', 'd'], boxes=[dict(kind='Brick wall', x0=0, y0=100, x1=600, y1=900), dict(kind='thin', x0=0, y0=0, x1=50, y1=900),
                                                                               dict(kind='y', box=[100, 100, 900, 900]), dict(kind='beyond', x0=0, y0=0, x1=1001, y1=500), 'junk',
                                                                               dict(kind='real', x0=0.5, y0=0, x1=900, y1=900)]))
assert e == dict(photo=True, camera='yes', kinds=['brick wall', 'a', 'b', 'c'], boxes=[dict(kind='brick wall', box=[0, 100, 600, 900]), dict(kind='y', box=[100, 100, 900, 900])]), e
hall = dict(kinds=['hall', 'floor', 'window'], boxes=[dict(kind='floor', box=[0, 500, 1000, 1000])])
L = realcheck.likeness
assert L(['hall', 'floor'], hall) == (2.0, None, 'hall') and L(['forest floor'], hall) == (.95, [0, 500, 1000, 1000], 'forest floor') and L(['stone walls'], dict(kinds=['wall'])) == (1.0, None, 'stone walls')
assert L(['a thing'], dict(kinds=['sky'])) == (0.0, None, None) and L(['x', 'hall'], dict(kinds=['hall'])) == (1.75, None, 'hall') and L([], hall) == (0.0, None, None)
assert realcheck.words_of('Stone walls') == {'stone', 'wall'} and realcheck.cell([0, 0, 10, 10], (90, 90)) == 'top left' and realcheck.cell(None, (1, 1)) == ''
assert realcheck.ref_square((640, 480), None, 384) == (80, 0, 480) and realcheck.ref_square((640, 480), [0, 500, 1000, 1000], 384) == (128, 96, 384)
assert realcheck.ref_square((640, 480), [0, 0, 1000, 1000], 100) == (80, 0, 480) and realcheck.picture_size(PACK / 'img' / 'chart_room_plan.png') == (576, 432)
assert realcheck.picture_size(base / 'nothing.jpg') is None and [p.name for p in realcheck.pack_pictures(PACK / 'img')][0] == 'chart_room_plan.png' and realcheck.pack_pictures(base / 'nowhere') == []
T = lambda seat, crop, where, on, kind, rank=0: dict(seat=seat, rank=rank, crop=crop, where=where, on=on, what='what ' + seat, instead='i', ref='REF1', kind=kind, file='f.jpg', part='')
a, b = T('s1', 's', 'centre', 'the wall behind the boxes', 'surface'), T('s2', 's', 'left', 'the back wall', 'surface', 1)
c, d = T('s3', 's', 'bottom', 'the floor', 'surface'), T('s4', 'c', 'top', 'a wall', 'surface')
assert realcheck.same_tell(a, b) and not realcheck.same_tell(a, c) and realcheck.same_tell(a, d) and not realcheck.same_tell(a, dict(d, kind='light'))
assert realcheck.same_tell(a, dict(c, where='centre')) and realcheck.same_tell(a, dict(b, kind='wear', where='everywhere')) and not realcheck.same_tell(a, dict(b, kind='wear'))
top = realcheck.top_tells([c, d, b, a, T('s1', 's', 'top', 'the lamp', 'light', 3)], most=2)
assert [(t['seat'], t['seats'], t['also']) for t in top] == [('s1', 3, ['what s4']), ('s3', 1, [])], top
for name, good, bad in (('lineup_schema.json', dict(pick='none', sure='guess', seen='x'), dict(pick='E', sure='guess', seen='x')),
                        ('tells_schema.json', dict(tells=[], passes='yes'), dict(tells=[dict(WALL, kind='style')], passes='no')),
                        ('realindex_schema.json', dict(pictures=[dict(name='P1', camera='no', kinds=[], boxes=[])]), dict(pictures=[dict(name='P1', camera='yes', kinds=[])]))):
    schema = json.loads((tree / 'judge' / name).read_text())
    assert lib.valid_answer(good, schema) and not lib.valid_answer(bad, schema), name
# ---------------------------------------------------------------- 8. the ledger of findings
class Ledger:
    """A stand-in for closure.py: what this package calls of it (mode, add), kept as the ledger keeps it, and the
    settle and items of the ledger for the test itself."""

    def __init__(self, how):
        self.how, self.rows, self.calls = how, {}, 0

    def mode(self, cfg):
        return self.how

    def add(self, run, source, shot, key, text, level='report', frames=None, version=None, **more):
        fid = '%s:%s:%s' % (source, shot, key)
        self.calls += 1
        it = self.rows.setdefault(fid, dict(id=fid, state='open', by=None, why=None))
        it.update(source=source, shot=shot, text=text, level=level, frames=frames, version=version, **more)
        return dict(it)

    def settle(self, run, fid, state, by, why, **more):
        self.calls += 1
        self.rows[fid].update(state=state, by=by, why=why, **more)
        return dict(self.rows[fid])

    def items(self, run, shot=None, state=None, source=None):
        return [dict(x) for x in self.rows.values() if (shot is None or x['shot'] == shot) and (state is None or x['state'] == state)]


def checked(sub, cfg):
    """A run whose version S1a has been checked in full (the answers of TELLS), the elected versions not yet taken."""
    real = world('run', dict(dict(real_check='notes', seed=3, fable=True), **cfg), sub=sub)
    indexed(real)
    _, got = drawn(real, 'lock_S1a', frame, crops, 4)
    o = reply(real, 'lock_S1a', got['groups'])
    assert o['complete'] and not (real.folder('lock_S1a') / 'review.json').exists() and not real.notes()
    return real, o


SH = dict(shots=dict(S1=dict(winner='S1a'), S2=dict(winner=None)))
IDS = ['real:S1:lock_S1a:1', 'real:S1:lock_S1a:2', 'real:S1:lock_S1a:3']
real_closure = next((f for f in (c2vtree.find('closure.py'), Path.home() / 'work' / 'closure' / 'closure.py') if f.is_file()), None)
books = [('a stand-in', Ledger)]
if real_closure:                                    # the ledger itself: its own add, settle, items and what its triage seat would be sent
    spec = importlib.util.spec_from_file_location('closure_of_the_harness', real_closure)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    books.append(('closure.py', lambda how: module))
for n, (which, make) in enumerate(books):
    # a run whose ledger does not act: the section goes into REVIEW.md as in a harness without a ledger, and the ledger has the findings too
    book = realcheck.closure = make('off')
    real, o = checked('g%d' % n, dict(closure='off'))
    run = lib.C.RUN
    text = realcheck.check_text(o)
    assert not real.by_ledger() and real.elected(SH) is None and realcheck.read(real.folder('lock_S1a') / 'review.json')['route'] == 'review'
    rows = sorted(book.items(run, 'S1'), key=lambda x: x['id'])
    assert [x['id'] for x in rows] == IDS and all(x['state'] == 'open' and x['by'] is None and x['source'] == 'real' and x['version'] == 'S1a' and x['frames'] == [6, 6] for x in rows), rows
    assert [x['level'] for x in rows] == ['address'] * 3 and rows[0]['text'].startswith('Beside real photographs of the same kind of thing') and len(rows[0]['pictures']) == 2
    assert real.review('S1', 'S1a', 'REVIEW\n', False) == ('REVIEW\n' + text, True) and real.role_note('FIX.md', dict(SID='S1')).startswith('\n\n**Against real photographs.**')
    again = realcheck.Real(real.g)                 # a restart: the same review, nothing new in the ledger
    assert again.elected(SH) is None and again.review('S1', 'S1a', 'REVIEW\n', False) == ('REVIEW\n' + text, True)
    assert sorted(book.items(run, 'S1'), key=lambda x: x['id']) == rows, 'a restart changed the ledger'
    assert not [x for x in said if 'left out' in x or 'ledger' in x], said

    # a run whose ledger acts: the findings are in it, open, with their pictures, when the elected versions are taken; REVIEW.md gains nothing
    book = realcheck.closure = make('act')
    real, o = checked('h%d' % n, dict(closure='act'))
    run = lib.C.RUN
    assert real.by_ledger() and real.elected(SH) is None and realcheck.read(real.folder('lock_S1a') / 'review.json')['route'] == 'ledger'
    rows = sorted(book.items(run, 'S1'), key=lambda x: x['id'])
    assert [x['id'] for x in rows] == IDS and all(x['state'] == 'open' and x['by'] is None and x['version'] == 'S1a' for x in rows), rows
    assert all(len(x['pictures']) in (1, 2) and all(Path(f).is_file() and Path(f).suffix == '.jpg' for f in x['pictures']) and x['fact'] for x in rows), rows
    assert real.review('S1', 'S1a', 'REVIEW\n', False) == ('REVIEW\n', False), 'by the ledger and into REVIEW.md as well'
    assert real.role_note('FIX.md', dict(SID='S1')) == '' and real.role_note('SHOT.md', dict(SID='S1')) != '', 'the fix session is told of a section that is not written'
    assert (real.folder('lock_S1a') / 'review.md').read_text() == realcheck.check_text(o) and [i['state'] for i in real.notes()] == ['open'] * 3
    assert sum('is in the ledger of findings (closure "act")' in x for x in said) == 1 and not [x for x in said if 'left out' in x], said
    # the triage seat settles one; a restart takes the elected versions again and opens nothing a seat has settled
    book.settle(run, IDS[0], 'note', 'triage_S1', 'a viewer would see a fault', note='The wall behind the boxes is one flat colour.')
    book.settle(run, IDS[1], 'dismissed', 'triage_S1', 'a viewer would not see it')
    again = realcheck.Real(real.g)
    assert again.elected(SH) is None and again.review('S1', 'S1a', 'REVIEW\n', False) == ('REVIEW\n', False)
    after = {x['id']: (x['state'], x['by']) for x in book.items(run, 'S1')}
    assert after == {IDS[0]: ('note', 'triage_S1'), IDS[1]: ('dismissed', 'triage_S1'), IDS[2]: ('open', None)}, after
    if which == 'closure.py':                       # what the triage seat of the shot would be sent for the finding that is still open
        lock = run / 's' / 'lock_S1a' / 'work' / 'out'
        (lock / 'check').mkdir(parents=True)
        shutil.copyfile(Path(rows[2]['pictures'][0]), lock / 'check' / 'mid_small.jpg')
        todo = module.open_items(run, 'S1')
        shown, ids, words = module.evidence_of(todo, lock)
        assert [x['id'] for x in todo] == [IDS[2]] and ids == {'F1': IDS[2]} and [name for _, name in shown] == ['MID.jpg', 'F1.jpg'], (ids, shown)
        assert 'F1 (F1.jpg). Beside real photographs of the same kind of thing this gives the frame away as a render [geometry]: the edges of the boxes' in words and '(frame 6)' in words
        assert words.endswith('The picture of this finding is a square cut of the frame, as judges saw it beside real photographs.'), words
        question = module.question(words, shown, 'a room with boxes.')
        assert '@' not in question and words in question
        tally = module.tally(run)
        assert tally['items'] == 3 and tally['by_source'] == dict(real=dict(note=1, dismissed=1, open=1)), tally
        print('with the ledger of %s: a triage seat would read\n%s' % (real_closure, words), flush=True)
# Give each witness the same cut when a set author can still act, even with shot fixes disabled.
if real_closure:
    realcheck.closure = module
    real, o = checked('owner', dict(owner_rounds=1, fix_min=0))
    real.elected(SH)
    rows = module.items(lib.C.RUN, 'S1', source='real')
    tasks = {t['name']: t for t in realcheck.read(real.folder('lock_S1a') / 'tasks.json')['tasks']}
    assert len(rows) > len(IDS) and {x['view'] for x in rows} == {'crop_%s.png' % k for k in 'sclr'}, rows
    for x in rows:
        assert x['frames'] == [6, 6] and x['seats']
        for seat in x['seats']:
            task = tasks[seat['name']]
            assert task['kind'] == 'tells' and task['model'] == seat['model'] and x['view'] == 'crop_%s.png' % task['crop']
realcheck.closure = None

assert {'real_check', 'real_seats', 'real_crops', 'real_controls', 'real_index'} <= configref.known(tree) and 'real_wait_min' not in configref.known(tree)
print('real_unit ok: off touches nothing; no pack, 7 pictures and 7 photographs are said once; an index brought or given is not asked; 26 pictures sorted in 4 questions; '
      'a check of 4 cuts asks 1 + 12 + 12 + 3 seats, one of ours per line-up, none in a control, one size per question, nothing reduced; '
      '%d judge calls for one shot with three candidates and a pack of 170 pictures; the ledger of findings: %s' % (calls, ' and '.join(w for w, _ in books)))
