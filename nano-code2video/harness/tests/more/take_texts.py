# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The texts of a long take, and the texts of every other scene byte for byte as before. No Blender, no session.

1. Before. Sixteen texts (lead, solo, shot author, fix session, and the judges of motion, of a pair, of the
   checklist and of a fix) of the default scene (three shots of 120 frames) and of a scene whose lead plans one
   shot of 96 frames have the size and the SHA-256 they had before take.py existed. The table was made on the
   base of this package (commit 0aba9d2) with dev/astra/path_take/work/out/recipes/prompts.py; a change to a
   role text that is meant for every scene changes it on purpose.
2. A scene that is one long take (one shot of 960 frames): the lead, the solo session (roles/TAKESOLO.md), the
   shot's author and the fix session are told the real numbers (the length, the threshold, the limit of 999, the
   places of the lock) and how to plan and look at such a shot (`events`, the reel, kit/track.py); no tag and no
   name is left in a text; a fixed shot list of three long shots says its own length. In a scene with a long and
   a short shot the short shot's author and fix session get the text of a short shot.
3. The judges of two long takes: the sheet of the reel in place of the strip (motion judges, judges of a fix, the
   checklist), the middle still above the sheet for the pair judges (one picture a side, as before), each with
   its own text; the text names the frames from the admitted reel of each side, says when the two were rendered
   differently or differ in length, and says that a sheet cannot show whether motion is smooth. Seat names are
   the ones a short shot has. A long take against a version without a reel is judged the old way.
4. The stand-in session (kit/fake.py) reads the shape of the shot list from the prompt of a run with long takes
   and writes it (one shot of 960 frames with its moments; three of 240), and writes what it always wrote for
   every other prompt.
"""
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
import lib  # noqa: E402
import take  # noqa: E402

reel = take.reel
tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
LEFT = re.compile(r'@[A-Z_0-9]+@|<!--/?[A-Z]+-->')
GOLDEN = """
fixed lead 19581 98998565bd8a0cd2bd607bd19e7eb6241c2620952e3a94c39d159c8d436f283e
fixed solo 16037 2a32655f6194683e503e3888a526e0cab7e381c8d82aba1a094c0aef07669248
fixed shot 17247 f3df6353a16a8ed20e5da16c1d4e4c6e7a0eeb4346718a2bf50ee3908cfecd6a
fixed fix 13987 c57411e4a8bb1c7c441513f209b79265c53cade2271609f22e096bb417dbacf4
fixed MOTION 1463 9c7b6f14c138646f3f542a40199730771f79a42b10015733d336fbd2fd7be038
fixed PAIR 1706 ba18172dacdbbcbab8e0caa73cc102eee79df5639be56ab25275e372c0cc693e
fixed CHECK 3191 ef1866329685acce9a62becbc409abb08625d4aae75441c014ff96adc331bd8d
fixed FIXJ 954 50f1379e43a2ff9406f3268f9599d7de6b408bfdad2d6406403a8bbf9d00c117
free96 lead 20152 79722ff3d872dbfc92d5dfa99a24960e2b2ed693abe5ab903145297149ca900a
free96 solo 16037 8d80035e59b14c928b56b0213d31eb5cad761282f10f27c821d49a0b572fef07
free96 shot 17245 d5dd1c358e55d9ed344c28efaa58c888cb67332df932e8fa8788a3465981c3b9
free96 fix 13987 0f03f104c4870784e768491a2ddfa1e275037ecbbb971d17cdf349712b7002b5
free96 MOTION 1461 52dbac71e7b4af5e64afde050ca45f8f754cc3c019187f6ddd299e35c943d82d
free96 PAIR 1706 7256e255fdf304a7d4a9fb0f8d3d3f9b3728e8b8ad7ecbf2b6550e0e438d7ae3
free96 CHECK 3188 c3b4fcf19fb0a2bc73b14bba8690ad6f49b499ab88d23eefa7bca95242afed1c
free96 FIXJ 954 f4857e628d5e66d259aef9d36a08974bcb0b42368af9748a6c984e62ac54d02e
"""


def load(name, cfg):
    """The scheduler of a run with this config (nothing but the config is in the run)."""
    run = root / name
    lib.C.RUN = run
    lib.write_json(run / 'config.json', cfg)
    sys.argv = ['sched.py', str(run)]
    spec = importlib.util.spec_from_file_location('take_texts_' + name, tree / 'sched.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, run


def authors(s, run, n, shots, sid='S1', hand=None):
    """The four texts of the sessions, made the way the stages make them."""
    out = dict(lead=s.scene() + s.role('LEAD.md', LEAD_MIN=17),
               solo=s.scene(False) + s.role(take.solo_role('SOLO.md', s.LONG), SOLO_MIN=110, BUDGETS=s.budgets_text(), HANDLE=0))
    lib.write_json(run / 'hand/contracts.json', dict(dict(shots=shots, fps=24, resolution=[3840, 2160]), **(hand or {})))
    out['shot'] = s.scene() + s.role('SHOT.md', SID=sid, LSID=sid.lower(), CAND='a', DIRECTION=s.CANDS[0][1], BUDGET=80, NCAND_WORD='Two', FRAMES=n,
                                     MIDF=(n + 1) // 2, HANDLE=0, SHOT_MIN=22, R2_MIN=16, SIZE='wide', FSTOP=2.8, MOVES='- a cube rises')
    out['fix'] = s.scene() + s.role('FIX.md', SID=sid, LSID=sid.lower(), FIX_MIN=10, MIDF=(n + 1) // 2, HANDLE=0, FIX_KEEP=.9)
    return out


def judges(s, n, a, b, tag='mj'):
    """The four judge texts of two versions, each through the view and the template the stages choose."""
    out = {}
    for title, key in (('MOTION', 'strip'), ('PAIR', 'f2'), ('CHECK', 'strip'), ('FIXJ', 'f2')):
        vk = take.view_key('pj' if title == 'PAIR' else tag, key, a, b)
        out[title] = s.jprompt(take.template(title + '.md', vk), VIEW=s.lock_view(n, vk, a, b), INTENT='light',
                               FRAMES=', '.join(s.frame_text(n, k) for k in ('f1', 'f2', 'f3')))
    return out


# ---------------------------------------------------------------- 1. every other scene: byte for byte as before
golden = {tuple(line.split()[:2]): (int(line.split()[2]), line.split()[3]) for line in GOLDEN.strip().splitlines()}
wrong = []
for name, cfg, n in (('fixed', {}, 120), ('free96', dict(free_shots=True, min_shots=1, max_shots=1, frames_min=96, frames_max=96, frames_total=96), 96)):
    s, run = load(name, cfg)
    assert s.LONG is False
    shots = [dict(id='S%d' % (i + 1), frames=n, size=size, intent='light', moves=['a cube rises']) for i, size in enumerate(['wide', 'medium', 'close'][:1 if cfg else 3])]
    texts = authors(s, run, n, shots)
    v = dict(frames=n, check=dict(shutter=dict(proofs='off'), proofs={'strip.png': dict(frames=[1, round(1 + (n - 1) / 3), round(1 + 2 * (n - 1) / 3), n])}))
    texts.update(judges(s, n, v, v))
    for key, value in texts.items():
        assert not LEFT.search(value), (name, key, LEFT.findall(value))
        got = (len(value.encode()), hashlib.sha256(value.encode()).hexdigest())
        if got != golden[(name, key)]:
            wrong.append('%s %s: %d bytes %s, before %d bytes %s' % ((name, key) + got + golden[(name, key)]))
            (Path.cwd() / ('take_texts.%s.%s.txt' % (name, key))).write_text(value)        # for a diff against the base
    if name == 'fixed':
        short_fixed = texts
assert not wrong, 'texts of a scene without a long take have changed:\n' + '\n'.join(wrong)
assert len(golden) == 16

# ---------------------------------------------------------------- 2. one long take
ONE = dict(max_shots=1, min_shots=1, frames_min=960, frames_max=960, frames_total=960)
s, run = load('one', ONE)
assert s.LONG is True and take.solo_role('SOLO.md', True) == 'TAKESOLO.md' and take.solo_role('GRAPHIC.md', True) == 'GRAPHIC.md'
assert take.solo_role('SOLO.md', False) == 'SOLO.md'
shot = dict(id='S1', frames=960, size='wide', intent='a load crosses the yard', moves=['the load swings'])
long = authors(s, run, 960, [shot], hand=dict(take={'from': 240}))
for key, value in long.items():
    assert not LEFT.search(value), (key, LEFT.findall(value))
    (Path.cwd() / ('take_texts.one.%s.txt' % key)).write_text(value)           # to be read by a person
    assert 'A long shot. A shot of 240 frames or more is a long take: 10 seconds or more without a cut. This scene is one shot, `S1`' in value, key
    assert '-P ~/kit/reel.py -- --shot S1 [--minutes 3] [--every K]' in value and 'one long shot' in value, key
for key in ('lead', 'solo'):
    v = long[key]
    assert 'Plan one shot, `S1`, each with its own length: `frames` from 960 to 960 (24 per second), all shots together at most 960 frames' in v, key
    assert 'A shot of 240 frames or more is a **long take**: 10 seconds or more without a' in v and '"events"' in v, key
    assert 'Three shots' not in v, key
assert 'a shot has 999 frames at most' in long['lead'] and 'Something new every four to five seconds' in long['lead']
assert '"frames": 960, "size": "wide"' in long['solo'] and '~/kit/track.py -- S1' in long['solo']
v = long['shot']
assert '## This shot is a long take' in v and '960 frames, 40 seconds, without a cut' in v
assert 'camera is checked at 9 places (frames 1, 120, 240, 360, 480, 600, 720, 840, 960)' in v
assert '-P ~/kit/reel.py -- --shot S1 --minutes 3' in v and '-P ~/kit/track.py -- S1' in v and 'The reel samples the shot' in v
assert 'Start from the `events` of your shot' in v and 'One continuous movement' in v
v = long['fix']
assert 'This shot is a long take: 960 frames, 40 seconds, without a cut.' in v and '`strip.png`, 9 sharp frames along the shot in rows of three' in v
assert '(frames 1, 120, 240, 360, 480, 600, 720, 840, 960, each with its number in the corner)' in v and '`reel_sheet.jpg`' in v
assert 'A change to a long take must hold from its first frame to its last' in v and '-P ~/kit/reel.py -- --shot S1 --minutes 3' in v
for key in ('shot', 'fix'):                         # the same texts with extra frames for the cut: still whole
    more = s.role({'shot': 'SHOT.md', 'fix': 'FIX.md'}[key], SID='S1', LSID='s1', CAND='a', DIRECTION='x', BUDGET=80, NCAND_WORD='Two', FRAMES=960,
                  MIDF=480, HANDLE=12, SHOT_MIN=22, R2_MIN=16, SIZE='wide', FSTOP=2.8, MOVES='- x', FIX_MIN=10, FIX_KEEP=.9)
    assert not LEFT.search(more) and 'long take' in more, key
# the language of the words that are shown (words_language) reaches the solo text of a long take as it reaches SOLO.md
sw, runw = load('onewords', dict(ONE, words_language='English'))
said = 'Every word a viewer can read in this film is in English: signs, labels, papers, screens, any lettering.\n'
with_words = authors(sw, runw, 960, [shot], hand=dict(take={'from': 240}))
assert with_words['solo'].count(said) == 1 and with_words['solo'].replace(said, '', 1) == long['solo'] and 'English' not in long['solo']
assert 'is in English' in with_words['lead'] and 'English' not in long['lead']
lib.C.RUN = run
# the sentences that are true of a short shot only are not said about a long one
assert 'strip of four frames' not in long['shot'] and 'the other two shots' not in long['shot'] and 'four frames of the' not in long['fix']
assert 'strip of four frames' in short_fixed['shot'] and 'the other two shots' in short_fixed['shot'] and 'four frames of the' in short_fixed['fix']

# three long shots in a fixed shot list
s3, run3 = load('three', dict(frames=240))
assert s3.LONG is True and s3.FREE is False
three = authors(s3, run3, 240, [dict(id='S%d' % i, frames=240, size=z, intent='light') for i, z in ((1, 'wide'), (2, 'medium'), (3, 'close'))],
                hand=dict(take={'from': 240}))
assert all(not LEFT.search(v) for v in three.values())
assert 'Three shots, `S1`, `S2`, `S3`, of 240 frames each (24 per second' in three['lead'] and 'is a **long take**' in three['lead']
assert 'Three shots, `S1`, `S2`, `S3`, of 240 frames each (24 per second)' in three['solo'] and 'three shots' in three['lead']
assert 'camera is checked at 5 places (frames 1, 60, 120, 180, 240)' in three['shot'] and '240 frames, 10 seconds, without a cut' in three['shot']
assert 'This scene is one shot' not in three['lead']

# a long and a short shot in one scene
sm, runm = load('mixed', dict(max_shots=2, min_shots=1, frames_min=48, frames_max=960, frames_total=1056))
both = [shot, dict(id='S2', frames=96, size='close', intent='the hook', moves=['the hook turns'])]
kw = dict(LSID='s2', CAND='a', DIRECTION='x', BUDGET=80, NCAND_WORD='Two', MIDF=48, HANDLE=0, SHOT_MIN=22, R2_MIN=16, SIZE='close', FSTOP=1.8, MOVES='- x',
          FIX_MIN=10, FIX_KEEP=.9)
got = {}
for hand in (dict(take={'from': 240}), {}):
    lib.write_json(runm / 'hand/contracts.json', dict(dict(shots=both, fps=24, resolution=[3840, 2160]), **hand))
    got[bool(hand)] = [sm.role('SHOT.md', SID='S2', FRAMES=96, **kw), sm.role('FIX.md', SID='S2', **kw), sm.role('SHOT.md', SID='S1', FRAMES=960, **kw),
                       sm.role('FIX.md', SID='S1', **kw)]
assert got[True][:2] == got[False][:2], 'the short shot of a scene with a long take must get the text of a short shot'
assert all('long take' not in t for t in got[True][:2] + got[False]) and all('is a long take' in t for t in got[True][2:])
assert 'Plan 1 to 2 shots, `S1`, `S2`, ... in film order, each with its own length: `frames` from 48 to 960' in sm.role('LEAD.md', LEAD_MIN=17)

# ---------------------------------------------------------------- 3. the judges
def version(name, n, every, x=150, proofs='off', shutter=0.5, samples=32, with_reel=True):
    """The record of a lock (sched.locked) with the files its views name."""
    d = root / 'v' / name
    (d / 'check/reel').mkdir(parents=True)
    for k in [k for k, _ in s.VIEWS] + ['strip', 'take', 'takemid']:
        s.view_file(d, k, n).touch()
    frames = reel.reel_frames(n, every)
    sheets = reel.sheets_of(frames, 3840, 2160, 480, True)
    e = dict(valid=True, name=name, dir=str(d), blend='file', frames=n,
             check=dict(rules_failed=[], shutter=dict(proofs=proofs), proofs=dict({'strip.png': dict(frames=reel.grid(n))},
                                                                              **{'crop_%s.png' % k: dict(box=[x, 200, x + 960, 1160]) for k in 'clrsb'})))
    if with_reel:
        e['reel'] = dict(every=every, frames=len(frames), size=[480, 270], samples=samples, shutter=shutter, sheet=sheets['sheet.jpg'], pair=sheets['pair.jpg'])
    return e


lib.C.RUN = run
lib.write_json(run / 'hand/contracts.json', dict(shots=[shot], fps=24, resolution=[3840, 2160], take={'from': 240}))
a, b, c = version('S1a', 960, 4), version('S1b', 960, 8, x=300, samples=16), version('S1c', 960, 4, with_reel=False)
assert take.view_key('mj', 'strip', a, b) == 'take' and take.view_key('fj', 'strip', a, b) == 'take' and take.view_key('ck', 'strip', a, a) == 'take'
assert take.view_key('pj', 'f2', a, b) == 'takemid' and take.view_key('pj12', 'f2', a, b) == 'takemid' and take.view_key('fj', 'f2', a, b) == 'f2'
assert [take.view_key('pj', k, a, b) for k in ('f1', 'f3', 'cc', 'cs')] == ['f1', 'f3', 'cc', 'cs']
assert take.view_key('mj', 'strip', a, c) == 'strip' and take.view_key('pj', 'f2', c, a) == 'f2' and take.more_keys(a, c) == [] and take.more_keys(a, b) == ['strip']
assert [take.template(t, 'take') for t in ('MOTION.md', 'FIXJ.md', 'CHECK.md', 'PAIR.md')] == ['TAKE.md', 'TAKEFIX.md', 'TAKECHECK.md', 'PAIR.md']
assert take.template('PAIR.md', 'takemid') == 'PAIR.md' and take.template('MOTION.md', 'strip') == 'MOTION.md' and take.template('CHECK.md', 'f2') == 'CHECK.md'
assert take.pic_name('take', 'strip.png') == 'sheet.jpg' and take.pic_name('strip', 'strip.png') == 'strip.png'
sheet = ', '.join(map(str, a['reel']['sheet']['frames']))
assert a['reel']['sheet']['frames'][0] == 1 and a['reel']['sheet']['frames'][-1] == 960 and len(a['reel']['sheet']['frames']) == 12

sent = {}
s.hand = lambda seat, later=None: sent.update({seat[0]: seat})
pj = s.compare('pj', 'S1', a, b, [k for k, _ in s.VIEWS], 'PAIR.md', 'pair_schema.json', codex=2)
mj = s.compare('mj', 'S1', a, b, ['strip'], 'MOTION.md', 'better_schema.json', codex=2)
fj = s.compare('fj', 'S1', a, b, ['f1', 'f2', 'f3'] + take.more_keys(a, b), 'FIXJ.md', 'better_schema.json')
names = [x[0] for x in pj + mj + fj]
assert sorted(sent) == sorted(names) and 'mj_S1_strip_0' in sent and 'pj_S1_f2_1' in sent and 'fj_S1_strip_0' in sent, sorted(sent)
assert sorted(set(x[6] for x in mj)) == ['strip'] and sorted(set(x[6] for x in fj)) == ['f1', 'f2', 'f3', 'strip']      # the view keeps its name
for nm, prompt, pics, schema, model, flip, key in pj + mj + fj:
    assert not LEFT.search(prompt), (nm, LEFT.findall(prompt))
    assert len(pics) == 2 and [p[1][:4] for p in pics] == ['LEFT', 'RIGH'], pics            # one picture a side, as for a short shot
    files = [str(Path(p[0]).relative_to(root / 'v')) for p in pics]
    first, second = ('S1b', 'S1a') if flip else ('S1a', 'S1b')
    if nm.startswith('mj') or (nm.startswith('fj') and key == 'strip'):
        assert files == [first + '/check/reel/sheet.jpg', second + '/check/reel/sheet.jpg'], (nm, files)
        assert 'The shot is one long take' in prompt and 'The shot runs for 960 frames at 24 fps (40 seconds).' in prompt, prompt
        assert 'cannot show whether the motion between two of them is smooth' in prompt and 'do not judge from them whether the movement itself is smooth' in prompt
        mine, other = ('RIGHT', 'LEFT') if flip else ('LEFT', 'RIGHT')
        assert '%s shows frames %s of 960 (every 4th frame was rendered, at 32 samples, with the motion blur of the film)' % (mine, sheet) in prompt, prompt
        assert '%s shows frames ' % other in prompt and '(every 8th frame was rendered, at 16 samples, with the motion blur of the film)' in prompt
        assert 'each is 400 x 225 pixels' in prompt and 'four frames' not in prompt, prompt
    elif nm.startswith('pj') and key == 'f2':
        assert files == [first + '/check/reel/pair.jpg', second + '/check/reel/pair.jpg'], (nm, files)
        assert 'Each picture has two parts. On top is the middle frame of the version (frame 480), rendered at 3840 x 2160 and saved 1600 pixels wide.' in prompt
        assert 'before any reduction to fit this message' in prompt
        assert 'The large frame is rendered without motion blur; the film will have it.' in prompt and 'Answer more_things and finer_detail from the large frame alone.' in prompt
        assert 'cannot show whether the motion between two of them is smooth' in prompt
    else:                                           # every other view of a long take is the view of a short shot
        assert 'reel' not in files[0] and 'long take' not in prompt, (nm, files)
assert sent['pj_S1_f1_0'][1] == s.jprompt('PAIR.md', VIEW=s.lock_view(960, 'f1', a, b))
# the checklist of one version: four pictures as before, the sheet in the strip's place
seats = s.check_seats(shot, a)
assert [x[0] for x in seats] == ['ck_S1a', 'ckf_S1a'] and seats[0][3] == 'check_schema.json', [x[0] for x in seats]
ck = seats[0]
assert [p[1] for p in ck[2]] == ['frame1.png', 'frame2.jpg', 'frame3.png', 'sheet.jpg'] and str(ck[2][3][0]).endswith('S1a/check/reel/sheet.jpg'), ck[2]
assert not LEFT.search(ck[1]) and 'The fourth picture is a sheet of small frames of the whole of it.' in ck[1]
assert 'The sheet shows small frames taken along its whole length' in ck[1] and 'frames %s of 960 (every 4th frame was rendered' % sheet in ck[1], ck[1]
assert 'LEFT' not in s.lock_view(960, 'take', a, a) and 'cannot show whether' in ck[1] and 'name it with its frame numbers' in ck[1]
old = s.check_seats(shot, c)[0]
assert [p[1] for p in old[2]] == ['frame1.png', 'frame2.jpg', 'frame3.png', 'strip.png'] and 'two-row strip' in old[1] and 'long take' not in old[1]
s.CFG['outcome_notes'] = True
purpose = s.check_seats(dict(shot, moves=['the lid swings shut'], events=[dict(frame=724, what='latch engages')]), a)[0]
assert purpose[2] == ck[2] and purpose[3] == 'outcome_schema.json' and not LEFT.search(purpose[1])
assert 'the lid swings shut' in purpose[1] and 'latch engages' in purpose[1] and 'The sheet shows small frames' in purpose[1]
assert 'between two of them is smooth' in purpose[1] and 'unseen' in purpose[1] and 'something_moves' not in purpose[1]
del s.CFG['outcome_notes']
# a long take against a version without a reel, two that differ in length, a file without motion blur
sent.clear()
for seat in s.compare('mj', 'S1', a, c, ['strip'], 'MOTION.md', 'better_schema.json', codex=2) + s.compare('pj', 'S1', c, a, ['f2'], 'PAIR.md', 'pair_schema.json'):
    assert 'reel' not in str(seat[2][0][0]) and 'long take' not in seat[1], seat[:2]
d, e = version('S1d', 480, 4, proofs='as_file', shutter=0), version('S1e', 960, 4)
text = s.lock_view(960, 'take', e, d)
assert 'LEFT runs for 960 frames at 24 fps (40 seconds), RIGHT for 480 frames at 24 fps (20 seconds).' in text, text
assert 'without motion blur, like the film)' in text and 'with the motion blur of the film)' in text
text = s.lock_view(960, 'takemid', e, d)
assert 'LEFT frame 480, RIGHT frame 240' in text and 'The large frame of LEFT is rendered without motion blur; in the film it will have it.' in text, text
assert 'Both show frames' in s.lock_view(960, 'take', a, dict(a)) and 'Both show frames' in s.lock_view(960, 'takemid', a, dict(a))

# ---------------------------------------------------------------- 4. the stand-in session
def fake(name, role, prompt):
    home = root / 'home' / name
    (home / 'work').mkdir(parents=True)
    (home / 'work/ROLE').write_text(role)
    p = subprocess.run([sys.executable, str(tree / 'kit/fake.py')], input=prompt, capture_output=True, text=True, timeout=120,
                       env=dict(os.environ, HOME=str(home), PILOT_FAKE_SLEEP='0'))
    assert p.returncode == 0, p.stdout + p.stderr
    out = home / 'work/out'
    return json.loads((out / 'contracts.json').read_text())['shots'], (out / 'base.py').read_text(), out


shots, base, out = fake('one', 'lead', long['lead'])
assert [(x['id'], x['frames']) for x in shots] == [('S1', 960)] and [e['frame'] for e in shots[0]['events']] == [1, 480, 960], shots
assert "FRAMES = {'S1': 960}" in base and "CAMS = {k: CAMS[k] for k in ['S1']}" in base and all(set(r['seen']) == {'S1'} for r in json.loads((out / 'regions.json').read_text()))
shots, base, out = fake('solo', 'solo', long['solo'])
assert [(x['id'], x['frames']) for x in shots] == [('S1', 960)] and sorted(p.name for p in out.glob('shot_*.py')) == ['shot_s1.py'], shots
shots, base, out = fake('three', 'lead', three['lead'])
assert [(x['id'], x['frames']) for x in shots] == [('S1', 240), ('S2', 240), ('S3', 240)] and all('events' in x for x in shots), shots
shots, base, out = fake('mixed', 'lead', sm.scene() + sm.role('LEAD.md', LEAD_MIN=17))
assert [(x['id'], x['frames']) for x in shots] == [('S1', 960)], shots             # one shot of the longest length the lead may give
s96, run96 = load('free96b', dict(free_shots=True, min_shots=1, max_shots=1, frames_min=96, frames_max=96, frames_total=96))
shots, base, out = fake('free', 'lead', s96.scene() + s96.role('LEAD.md', LEAD_MIN=17))
assert [x['frames'] for x in shots] == [18, 24, 12, 10] and not any('events' in x for x in shots) and 'FRAMES = {"S1": 18, "S2": 24, "S3": 12, "S4": 10}' in base, shots
shots, base, out = fake('fixed', 'solo', short_fixed['solo'])
assert [x['frames'] for x in shots] == [120, 120, 120] and not any('events' in x for x in shots) and '#FREE#' in base, shots
assert sorted(p.name for p in out.glob('shot_*.py')) == ['shot_s1.py', 'shot_s2.py', 'shot_s3.py']
# The solo text of a long take stands in for roles/SOLO.md: a tagged part that any package puts into SOLO.md (its
# switch for a solo session) must be in roles/TAKESOLO.md too, or a long take runs without it and nobody is told.
import re  # noqa: E402


def tagged(name):
    return {m.group(1): m.group(2) for m in re.finditer(r'<!--([A-Z0-9_]+)-->(.*?)<!--/\1-->', (tree / 'roles' / name).read_text(), re.S)}


short_tags, long_tags = tagged('SOLO.md'), tagged('TAKESOLO.md')
missing = sorted(set(short_tags) - set(long_tags))
assert not missing, 'roles/TAKESOLO.md lacks tagged parts of roles/SOLO.md: %s. Put each into TAKESOLO.md too (same tag).' % ', '.join(missing)
other = sorted(k for k in short_tags if short_tags[k] != long_tags[k])
print('tags of SOLO.md, all in TAKESOLO.md: %s; worded differently there: %s' % (', '.join(sorted(short_tags)), ', '.join(other) or 'none'), flush=True)
print('take_texts ok')
