# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Seeding a run from a delivered scene (adopt.py), on a CPU with a stand-in scene (see _revise.py).

A delivered scene is taken over by hand (`python3 adopt.py RUN`): the contract, the set, the delivered version of
each shot and every frame are copied, with a record that lists their digests, and the delivered run is not touched
(every file of it has the same bytes and the same time of change afterwards). A second call copies nothing and
changes nothing; a call after an interruption copies what is missing; a frame that was changed in the run is not
repaired silently. What cannot be continued is refused with the reason. Then the note parser and the rules of
revise.py, which need no scene."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from _revise import tree, root, delivered, tree_print, rj, sha, frames
import c2vtree  # noqa: E402,F401

import adopt
import revise
import configref

base = root('revise_seed')
src = delivered(base)
before = tree_print(src)
final = rj(src / 'stage/5b-look.json')
assert final and all(f.get('version') for f in final['shots'].values()), 'the delivered scene names no final versions'


def call(*args):
    p = subprocess.run([sys.executable, '-B', str(c2vtree.find('adopt.py', tree))] + [str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
    return p.returncode, p.stdout


def new_run(name, **cfg):
    run = base / name
    run.mkdir()
    (run / 'config.json').write_text(json.dumps(dict(dict(adopt=str(src), res=[128, 72]), **cfg)))
    return run


# ---- the config of a run that continues the scene
rc, out = call('--config', src, json.dumps(dict(fix_cands=2)))
assert rc == 0, out
cfg = json.loads(out.strip().splitlines()[-1])
assert cfg['adopt'] == str(src) and cfg['fix_cands'] == 2 and 'kit' not in cfg and cfg['res'] == [128, 72], cfg
known = configref.known()
assert all(k in known for k in cfg) and {'adopt', 'fix_cands', 'fix_cands_max', 'revise_min', 'revise_close'} <= set(known), sorted(set(cfg) - set(known))

# ---- the seed
run = new_run('run')
rc, out = call(run)
assert rc == 0, out
rec = rj(run / 'adopt/record.json')
con, old = rj(run / 'hand/contracts.json'), rj(src / 'hand/contracts.json')
assert rec['from'] == str(src) and rec['stage'] == '5b-look' and rec['resolution'] == [128, 72] and sorted(rec['shots']) == ['S1', 'S2'], rec
assert [s['id'] for s in con['shots']] == ['S1', 'S2'] and rj(run / 'set/contracts.json') == con
for s, o in zip(con['shots'], old['shots']):
    f, e = final['shots'][s['id']], rec['shots'][s['id']]
    assert s['delivered']['version'] == f['version'] == e['version'] and s['delivered']['look'] == f.get('look') == e['look'], (s['delivered'], f)
    assert {k: v for k, v in s.items() if k not in ('delivered', 'protect')} == {k: v for k, v in o.items() if k != 'protect'}, 'the contract of %s changed' % s['id']
    mods = {p.name: sha(p) for p in (src / 's' / f['version'] / 'work/out').glob('shot_%s*.py' % s['id'].lower())}
    assert mods and e['modules'] == mods == {p.name: sha(p) for p in (run / 'adopt/shots' / s['id']).iterdir()}, (s['id'], mods, e['modules'])
    assert e['frames'] == 12 and e['copied'] == 12 and e['look_spec'] == f.get('look_spec'), e
assert any(e['look'] for e in rec['shots'].values()), 'no delivered shot has a finish: the test would not see it carried over'
# every file of the hand-over and the set, with this install's build.py
import camkind  # noqa: E402
with camkind.build(tree / 'kit', False) as plain:      # (a scene without `camera_kind` is handed the kit's script without the camera's sections: camkind.build)
    build_sha = sha(plain)
for sub in ('hand', 'set'):
    names = sorted(p.name for p in (src / sub).iterdir() if p.is_file() and not p.name.startswith('.'))
    assert sorted(p.name for p in (run / sub).iterdir()) == names, sub
    for n in names:
        want = build_sha if n == 'build.py' else None if n == 'contracts.json' else sha(src / sub / n)
        assert want is None or sha(run / sub / n) == want == rec['files']['%s/%s' % (sub, n)], (sub, n)
assert sha(run / 'sound/ambience.wav') == sha(src / 'sound/ambience.wav')
# the frames: the delivered pictures, with receipts in this install's form
assert frames(run) == frames(src) and len(frames(run)) == 24
for name, digest in frames(run).items():
    r = rj(run / 'farm/out' / name.replace('.png', '.json'))
    fid = int(name[:4])
    assert (r['frame'], r['shot'], r['f'], r['sha256'], r['size']) == (fid, 'S%d' % (fid // 1000), fid % 1000, digest, [128, 72]), r
    assert r['adopted_from'] == str(src / 'farm/out' / name) and 'render_s' not in r and not (run / 'farm/out' / name).is_symlink(), r
    assert os.stat(run / 'farm/out' / name).st_ino != os.stat(src / 'farm/out' / name).st_ino, 'a frame is a hard link to the delivered one'
for sid, e in rec['shots'].items():
    gi = e['gi']
    assert e['frames_sha256'] == adopt.frames_print([((gi + 1) * 1000 + f, sha(src / 'farm/out' / ('%04d.png' % ((gi + 1) * 1000 + f)))) for f in range(1, 13)])
for st in adopt.STAGES:
    m = rj(run / 'stage' / (st + '.json'))
    assert m['adopted'] is True and m['source'] == str(src) and m['_end'] >= m['_start'], m
assert not (run / 'stage/4-shots.json').exists() and not (run / 'stage/6-farm.json').exists()
assert tree_print(src) == before, 'the delivered run was changed by the seed'
rc, out = call(run, '--check')
assert rc == 0, out

# ---- a second call copies nothing and changes nothing
mine = tree_print(run)
rc, out = call(run)
assert rc == 0, out
again = tree_print(run)
same = lambda a, b: {k: v[:2] for k, v in a.items()} == {k: v[:2] for k, v in b.items()}
changed = sorted(k for k in mine if k.startswith('farm/') and mine[k] != again.get(k))
assert same({k: v for k, v in mine.items() if k != 'adopt/record.json'}, {k: v for k, v in again.items() if k != 'adopt/record.json'}) and not changed, changed[:5]
rec2 = rj(run / 'adopt/record.json')
assert all(e['copied'] == 0 for e in rec2['shots'].values()) and rec2['at'] == rec['at']
assert {s: (e['frames_sha256'], e['modules']) for s, e in rec2['shots'].items()} == {s: (e['frames_sha256'], e['modules']) for s, e in rec['shots'].items()}

# ---- interrupted: what is missing is copied, nothing else
for n in ('1003', '2011'):
    (run / 'farm/out' / (n + '.png')).unlink()
    (run / 'farm/out' / (n + '.json')).unlink()
(run / 'farm/out/2012.json').unlink()                # a picture whose receipt was not written yet
(run / 'farm/out/2012.png').rename(run / 'farm/2012.png.aside')
(run / 'adopt/record.json').rename(run / 'adopt/record.aside')
rc, out = call(run)
assert rc == 0, out
rec3 = rj(run / 'adopt/record.json')
assert [rec3['shots'][s]['copied'] for s in ('S1', 'S2')] == [1, 2] and frames(run) == frames(src), rec3['shots']
assert tree_print(src) == before

# ---- a frame that was changed in the run is not repaired, and not passed
p = run / 'farm/out/1005.png'
p.write_bytes(p.read_bytes()[:-1] + bytes([p.read_bytes()[-1] ^ 1]))
rc, out = call(run, '--check')
assert rc == 1 and 'frames of S1' in out and 'frames of S2' not in out, out
assert adopt.frames_ok(run, 'S2') and not adopt.frames_ok(run, 'S1')
shutil.copyfile(src / 'farm/out/1005.png', p)
(run / 'adopt/shots/S2/shot_s2.py').write_text('def apply():\n    pass\n')
assert adopt.modules(run, 'S1') == run / 'adopt/shots/S1' and adopt.modules(run, 'S2') is None
rc, out = call(run, '--check')
assert rc == 1 and 'modules of S2' in out, out

# ---- what cannot be continued, and why
def refused(name, word, make=None, **cfg):
    r = new_run(name, **cfg)
    if make:
        make(r)
    rc, out = call(r)
    assert rc == 1 and word in out, (name, out)
    assert not (r / 'adopt/record.json').exists(), name


def copy_of(name):
    c = base / ('copy-' + name)
    shutil.copytree(src, c, symlinks=True)
    return c


refused('look', 'film_look', film_look='none')
c = copy_of('open')
# a delivered run that was moved since it was made: its records name the old place, the folders are found inside it
lock = Path(final['shots']['S1']['dir'])
assert adopt.within(src, lock) == lock and adopt.within(c, Path('/nowhere/film') / src.name / lock.relative_to(src)) == c / lock.relative_to(src)
assert adopt.within(c, '/nowhere/film/x/s/lock_none/work/out') == Path('/nowhere/film/x/s/lock_none/work/out')
(c / 'farm/closed').unlink()
refused('notclosed', 'not closed', make=lambda r: (r / 'config.json').write_text(json.dumps(dict(adopt=str(c), res=[128, 72]))))
c2 = copy_of('partial')
plan = rj(c2 / 'farm/plan.json')
plan['groups'][0]['pick'] = [1, 6, 12]
(c2 / 'farm/plan.json').write_text(json.dumps(plan))
refused('partial', 'in part only', make=lambda r: (r / 'config.json').write_text(json.dumps(dict(adopt=str(c2), res=[128, 72]))))
c3 = copy_of('lacks')
(c3 / 'farm/out/2004.png').unlink()
refused('lacks', 'lacks frame', make=lambda r: (r / 'config.json').write_text(json.dumps(dict(adopt=str(c3), res=[128, 72]))))
refused('nowhere', 'no such run', make=lambda r: (r / 'config.json').write_text(json.dumps(dict(adopt=str(base / 'none')))))
refused('size', 'configured for', res=[64, 36])
refused('nosize', 'names no frame size: set `res` to [128, 72]', make=lambda r: (r / 'config.json').write_text(json.dumps(dict(adopt=str(src)))))
assert tree_print(src) == before, 'the delivered run was changed'

# ---- graphics on the picture: the director's wish for a shot of the scene is written on that shot, as a lead would
run2 = new_run('info', design_info=[dict(form='onpicture', shot='B.S2', says='which box is the relay', **{'from': 'director'}),
                                    dict(form='onpicture', shot='S9', says='a shot this scene does not have'),
                                    dict(form='sequence', says='a whole scene, not a shot')])
rc, out = call(run2)
assert rc == 0, out
rows = {s['id']: s.get('info') for s in rj(run2 / 'hand/contracts.json')['shots']}
assert rows == dict(S1=None, S2=dict(form='onpicture', says='which box is the relay', **{'from': 'director'})) and rj(run2 / 'adopt/record.json')['info'] == ['S2'], rows

# ---- the note
P = revise.parse
n = P('candidates: 2\nstage: motion\nrisk: hand, contact\npart: bb\n\nThe hand on the lever does not close around it.\nIt slides.\n')
assert (n['candidates'], n['stage'], n['risk'], n['part'], n['unlock'], n['read']) == (2, 'motion', ['hand', 'contact'], 'BB', [], []), n
assert n['text'] == 'The hand on the lever does not close around it.\nIt slides.'
n = P('Make the engines glow more.')
assert (n['candidates'], n['stage'], n['risk'], n['unlock'], n['text']) == (1, 'fix', [], [], 'Make the engines glow more.'), n
assert P('x', default=2)['candidates'] == 2 and P('candidates: 9\nx')['candidates'] == 3 and 'ceiling' in P('candidates: 9\nx')['read'][0]
assert P('candidates: 5\nx', ceiling=5)['candidates'] == 3, 'more candidates than there are letters'
n = P('candidates: 0\n\nwords on this shot')
assert n['candidates'] == 0 and n['text'] == 'words on this shot' and not n['read']
n = P('candidates: 2\n')
assert n['candidates'] == 0 and 'no text' in n['read'][0], n
n = P('Stage: the stage light is too hard on the face.\ncandidates: 2')              # looks like a hint, is the text
assert n['stage'] == 'fix' and n['candidates'] == 1 and n['text'].startswith('Stage: the stage light') and 'read as text' in n['read'][0], n
n = P('STAGE: Shot\nUnlock: camera\n\nPush in slower and hold the motion blur as it is; open the aperture for a shallower depth of field.')
assert n['stage'] == 'shot' and n['unlock'] == ['camera'] and n['mentions'] == ['shutter', 'aperture'], n      # unlocked by the line and by nothing else
# The words of a note unlock nothing: only the line `unlock` does. What the text speaks of is kept for the record.
for text, unlock, mentions in (('Push the camera in a little closer.', [], ['camera']), ('The figure should walk towards the camera.', [], ['camera']),
                               ('unlock: camera\n\nPush the camera in a little closer.', ['camera'], []),
                               ("The hand slides. Don't change the framing. More motion blur on the lever.", [], ['camera', 'shutter']),
                               ('unlock: focus, aperture\n\nOpen the aperture a stop, same focus.', ['aperture', 'focus'], []),
                               ('Rack the focus from the hand to the dial, and add a little camera shake.', [], ['camera', 'focus']),
                               ('The focused light on the lever is too hard.', [], []), ('unlock: shutter\n\nKeep the shutter.', ['shutter'], []),
                               ('The cameraman in the picture should wave.', [], []), ('Refocus on the pilot.', [], [])):
    got = P(text)
    assert (got['unlock'], got['mentions']) == (unlock, mentions), (text, got)
assert not hasattr(revise, 'named_groups'), 'the text of a note is read for what it unlocks'
# the hint `people`: free text on one line; a note that is only this line asks for just that
n = P('candidates: 2\npeople: two porters cross the yard, far back\n\nThe yard is empty.')
assert (n['people'], n['candidates'], n['text'], n['read']) == ('two porters cross the yard, far back', 2, 'The yard is empty.', []), n
n = P('People:   a keeper waits   at the gate\n')
assert n['people'] == n['text'] == 'a keeper waits at the gate' and n['candidates'] == 1 and not n['read'], n
assert P('The people in the yard are stiff.')['people'] is None and P('x')['people'] is None
n = P('people:\n\nx')
assert n['people'] is None and 'read as text' in n['read'][0] and n['text'].startswith('people:'), n

# the fallback parts of a note file: each after a line `--- fallback ---`, a note of its own with its own first lines
n = P('candidates: 2\n\nLift the exposure.\nA little.\n\n--- fallback ---\nunlock: camera\nstage: motion\n\nPush the camera in instead.\n'
      '----  Fallback  ----\n\n--- fallback ---\npeople: a keeper at the gate\n')
assert (n['text'], n['candidates'], n['unlock']) == ('Lift the exposure.\nA little.', 2, []) and n['read'] == ['the fallback part 2 asks for no session: it is left out'], n
a, b = n['fallbacks']
assert (a['text'], a['candidates'], a['unlock'], a['stage'], a['mentions']) == ('Push the camera in instead.', 1, ['camera'], 'motion', []), a
assert (b['text'], b['people'], b['candidates'], b['stage']) == ('a keeper at the gate', 'a keeper at the gate', 1, 'fix') and 'fallbacks' not in a, b
assert P('x')['fallbacks'] == [] and P('the line --- fallback --- inside a sentence')['fallbacks'] == [] and P('x\n--- fallback ---\ny', default=2)['fallbacks'][0]['candidates'] == 2
assert P('--- fallback ---\nonly a fallback')['candidates'] == 0, 'a file that begins with the line has no note of its own'

# ---- what a revision may not change, measured on the two locks
a = dict(camera_path=[dict(frame=1, location=[0, 0, 1], lens=50.0, in_zone=True)], shutter=dict(now=0.5, why='contract'), dof=dict(use=True, fstop=2.8, focus=4.0))
C = revise.changed
assert C(a, json.loads(json.dumps(a)), revise.GROUPS) == [] and C({}, {}, revise.GROUPS) == [] and C(None, None, revise.GROUPS) == []
b = json.loads(json.dumps(a))
b['camera_path'][0]['location'] = [0, 0.2, 1]
assert C(a, b, revise.GROUPS) == ['camera'] and C(a, b, ['shutter', 'focus']) == []
b = json.loads(json.dumps(a))
b['camera_path'][0]['in_zone'] = False              # not a value of the camera
b['shutter']['now'], b['dof']['fstop'], b['dof']['focus'] = 0.25, 2.0, 3.0
assert C(a, b, revise.GROUPS) == ['shutter', 'aperture', 'focus'] and C(a, b, ['camera']) == []
assert C(a, dict(a, dof=dict(use=False, fstop=2.8, focus=9)), ['focus']) == ['focus'] and C(dict(a, dof={}), dict(a, dof=dict(use=False, focus=3)), ['focus']) == []


# ---- the keep rule
class Count(list):
    seats = same = 0


def cnt(first, second, ties, same=0):
    c = Count([first, second, ties])
    c.seats, c.same = first + second + ties, same
    return c


empty = lambda v: not sum(v) or (v.seats > v.same and sum(v) <= v.same)
V = lambda a, f: revise.verdict(cnt(*a), cnt(*f), empty)
assert V((1, 4, 1), (2, 2, 2)) == (True, 'passes the keep rule')
assert V((0, 3, 3), (0, 0, 6))[0] and V((1, 2, 3), (1, 4, 1))[0]
assert not V((3, 3, 0), (0, 6, 0))[0] and 'does what the note asks' in V((3, 3, 0), (0, 6, 0))[1]       # must win the first question
assert not V((4, 1, 1), (0, 6, 0))[0]
assert not V((0, 6, 0), (3, 2, 1))[0] and 'fits the film less' in V((0, 6, 0), (3, 2, 1))[1]           # must not lose the second
assert not V((0, 0, 0), (0, 0, 0))[0] and 'no valid ballot' in V((0, 0, 0), (0, 0, 0))[1]
assert not V((0, 0, 6, 6), (0, 0, 6, 6))[0] and 'same pictures' in V((0, 0, 6, 6), (0, 0, 6, 6))[1]
B = lambda rows: revise.best([(n, cnt(*a), cnt(*f)) for n, a, f in rows])
assert B([]) is None and B([('a', (1, 3, 2), (0, 0, 6))]) == 'a'
assert B([('a', (1, 3, 2), (0, 3, 3)), ('b', (0, 5, 1), (2, 2, 2))]) == 'b'                              # the larger margin on what the note asks
assert B([('a', (1, 4, 1), (1, 1, 4)), ('b', (0, 3, 3), (0, 3, 3))]) == 'b'                              # then on how it fits
assert B([('a', (1, 4, 1), (1, 2, 3)), ('b', (0, 3, 3), (0, 1, 5))]) == 'a'                              # then the earlier one
print('revise_seed ok: a delivered scene of 2 shots and 24 frames taken over, twice and after an interruption; the delivered run unchanged')
