# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A note may give its shot another length (the line `frames: N`): the scene level, on a CPU with stand-in sessions
(see _revise.py). First the rules by themselves: which lengths a note can ask for, how the camera of two versions
of different length is compared, and how the scene's sound is laid against the new lengths. Then three runs that
continue the same delivered scene of two shots of 12 frames.
  longer   S1 has a note of the stage `motion` with `frames: 20`. Its revision is built from a contract that gives S1
           20 frames, locked at 20 (the delivered version at 12), compared with the delivered shot by judges who are
           told that the two differ in length, kept, and rendered as 20 frames. The run's contract says 20 from then
           on, the delivered contract stays beside it, the scene's sound is 8 frames longer with S2's sound in its new
           place, S2 is the delivered shot frame for frame, and the adoption check finds nothing wrong.
  notkept  the same note, and the judges prefer the delivered shot: everything stays at the delivered length, and
           the record says that another length was asked.
  refused  the line `frames` in a note that is a correction (no stage): refused with the reason, and the note is
           worked at the delivered length."""
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

from _revise import tree, root, scene, delivered, continued, tree_print, rj, tasks, sha, frames
import c2vtree  # noqa: E402,F401

import adopt
import revise

# ---------------------------------------------------------------- the rules
assert revise.length_rule(20, 12, 'motion') is None and revise.length_rule(36, 12, 'shot') is None and revise.length_rule(12, 40, 'shot') is None
assert 'only a note of the stage' in revise.length_rule(20, 12, 'fix')
assert '12 to 36 frames' in revise.length_rule(37, 12, 'motion') and '12 to 36 frames' in revise.length_rule(11, 12, 'shot')
assert revise.length_rule(48, 12, 'motion', dict(revise_length_max=4)) is None and '12 to 900' in revise.length_rule(901, 600, 'shot')
n = revise.one_part('stage: shot\nframes: 280\nunlock: camera\n\nHold the aircraft and the Sun in one frame for much longer.')
assert n['frames'] == 280 and n['stage'] == 'shot' and n['unlock'] == ['camera'] and not n['read'], n
assert revise.one_part('The shot is too dark.')['frames'] is None
bad = revise.one_part('frames: long\n\nHold it.')
assert bad['frames'] is None and 'read as text' in bad['read'][0], bad

path = lambda rows: dict(camera_path=[dict(frame=f, location=at, lens=50.0) for f, at in rows])
a = path([(1, [0, 0, 0]), (6, [1, 0, 0]), (12, [2, 0, 0])])
same_ends = path([(1, [0, 0, 0]), (10, [.9, 0, 0]), (20, [2, 0, 0])])
other_end = path([(1, [0, 0, 0]), (10, [1, 0, 0]), (20, [3, 0, 0])])
assert revise.changed(a, same_ends, ['camera']) == ['camera'], 'two versions of one length are compared frame by frame'
assert revise.changed(a, same_ends, ['camera'], resized=True) == [], 'a camera that begins and ends where it did holds in a version of another length'
assert revise.changed(a, other_end, ['camera'], resized=True) == ['camera'] and revise.changed(a, other_end, [], resized=True) == []

# the sound: three shots of 12, 12 and 6 frames at 48 kHz (2000 samples a frame), each sample its own number
tmp = root('revise_length_sound')
rate, per = 48000, 2000
track = (np.arange(30 * per) % 20000 - 10000).astype('<i2')
stereo = np.stack([track, -track], axis=1)
with wave.open(str(tmp / 'old.wav'), 'wb') as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(rate)
    w.writeframes(stereo.tobytes())


def read(p):
    with wave.open(str(p), 'rb') as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').reshape(-1, 2)


revise.relay_sound(tmp / 'old.wav', tmp / 'same.wav', [(12, 12), (12, 12), (6, 6)])
assert np.array_equal(read(tmp / 'same.wav'), stereo), 'a track whose shots keep their lengths is changed'
revise.relay_sound(tmp / 'old.wav', tmp / 'long.wav', [(12, 20), (12, 12), (6, 6)])
got = read(tmp / 'long.wav')
assert len(got) == 38 * per and np.array_equal(got[:12 * per], stereo[:12 * per]), 'the longer shot does not begin with its own sound'
assert np.array_equal(got[20 * per:], stereo[12 * per:]), 'the shots after a longer one do not keep their sound'
ext = got[12 * per:20 * per]
assert np.abs(ext).max() > 1000 and np.array_equal(ext[-1], stereo[12 * per - 1]) and np.array_equal(ext[0], stereo[12 * per - 1]), 'the added time is silent, or jumps'
assert np.abs(np.diff(got[:, 0].astype(np.int32))[12 * per - 2:20 * per + 2]).max() <= np.abs(np.diff(stereo[:, 0].astype(np.int32))).max(), 'a jump in the added time'
revise.relay_sound(tmp / 'old.wav', tmp / 'short.wav', [(12, 12), (12, 6), (6, 6)])
got = read(tmp / 'short.wav')
assert len(got) == 24 * per and np.array_equal(got[:12 * per], stereo[:12 * per]) and np.array_equal(got[18 * per:], stereo[24 * per:]), 'a shorter shot moved another shot\'s sound'
assert np.array_equal(got[12 * per:18 * per - 480], stereo[12 * per:18 * per - 480]) and np.array_equal(got[18 * per - 1], stereo[24 * per - 1]), 'the cut end is not joined'
print('rules: lengths a note can ask, the camera of versions of different length, the sound laid against new lengths', flush=True)

# ---------------------------------------------------------------- the runs
base = root('revise_length')
src = delivered(base)
before = tree_print(src)
was = frames(src)
NOTE = 'stage: motion\nframes: 20\n\nThe cube is gone before it is seen: let it go on rising for eight more frames.\n'


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-5000:]
    return rj(run / 'stage/5-revise.json'), rj(run / 'farm/plan.json'), rj(run / 'revise.json')


def lengths(p):
    return {s['id']: s['frames'] for s in rj(p)['shots']}


def cand(r, name):
    return next(c for c in r['candidates'] if c['name'] == name)


def samples(p):
    with wave.open(str(p), 'rb') as w:
        return w.getnframes(), w.getframerate(), w.readframes(w.getnframes())


# ---- longer: the revision of 20 frames is kept
run = base / 'longer'
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE), votes={'S1rva': ['after', 'tie']})
st, plan, rec = ended(run, rc, out)
r1, f1 = st['revise']['S1'], st['shots']['S1']
assert r1['state'] == 'revised' and r1['version'] == 'S1rva' and r1['frames'] == 20 and f1['frames'] == 20 and r1['hints']['frames'] == 20, (r1, f1)
assert r1['length'] == dict(delivered=12, asked=20, now=20) and cand(r1, 'S1rva')['frames'] == 20, r1['length']
assert st['revise']['S2']['state'] == 'kept as delivered' and 'frames' not in st['shots']['S2'] and st['revise']['S2']['frames'] == 12
# the revision was built from a contract of its own and locked at 20 frames; the delivered version at its 12
assert lengths(run / 'revise/S1/contracts_20.json') == dict(S1=20, S2=12)
for task, n, mid in (('S1rva', 20, 10), ('lock_S1rva', 20, 10), ('lock_S1dl', 12, 6)):
    got = lengths(next((run / 's' / task).glob('work*/out/contracts.json')))
    assert got == dict(S1=n, S2=12), (task, got)
    if task.startswith('lock_'):
        ck = next((run / 's' / task).glob('work*/out/check'))
        assert (ck / ('proof_f%03d.png' % n)).is_file() and rj(ck / 'check.json')['as_delivered']['frames'] == [1, n], (task, sorted(p.name for p in ck.iterdir()))
p = (run / 's/S1rva/PROMPT.md').read_text()
assert 'The shot gets a new length' in p and 'delivered with 12 frames; the note gives it 20' in p and '--frame 10 ' in p, p[-3000:]
assert 'The camera holds in this revision although the length changes' in p and 'keeps its frame rate and its place' in p and 'keeps its length' not in p, p[-3000:]
names = tasks(run)
q = (run / 's' / next(x for x in names if x.startswith('rja_S1_f3_')) / 'PROMPT.md').read_text()
assert 'differ in length' in q and 'last frame of its own version' in q and ('LEFT frame 12, RIGHT frame 20' in q or 'LEFT frame 20, RIGHT frame 12' in q), q[-1500:]
q = (run / 's' / next(x for x in names if x.startswith('rja_S1_strip_')) / 'PROMPT.md').read_text()
assert 'differ in length' in q and '1, 5, 8, 12' in q and '1, 7, 14, 20' in q, q[-1500:]
assert {'mv_S1dl', 'mv_S1rva'} <= set(names), 'a note about movement gets its motion view at any length'
# the run's contract says the new length now; the delivered one stays beside it; adopt/lengths.json says what differs
assert lengths(run / 'hand/contracts.json') == lengths(run / 'set/contracts.json') == dict(S1=20, S2=12)
assert lengths(run / 'adopt/delivered/contracts.json') == dict(S1=12, S2=12) and not (run / 'hand/contracts.delivered.json').exists()
moved = rj(run / 'adopt/lengths.json')
assert moved['shots'] == dict(S1=[12, 20]) and set(moved['files']) == {'hand/contracts.json', 'set/contracts.json', 'sound/ambience.wav'}, moved
assert adopt.check(run, log=lambda *a: None) == [], adopt.check(run)
# the farm: S1 is rendered as 20 frames, the delivered frames of S1 are set aside whole, S2 is the delivered shot frame for frame
g1, g2 = plan['groups']
assert (g1['sid'], g1['frames'], g1['length'], g1.get('adopted')) == ('S1', 20, 20, None) and g2['adopted'] and g2['frames'] == 12, (g1, g2)
now, away = frames(run), frames(run, 'delivered')
assert sorted(k for k in now if k[0] == '1') == ['%04d.png' % (1000 + k) for k in range(1, 21)], sorted(now)
assert {k: v for k, v in now.items() if k[0] == '2'} == {k: v for k, v in was.items() if k[0] == '2'}, 'the delivered frames of S2 changed'
assert away == {k: v for k, v in was.items() if k[0] == '1'} and not set(now.values()) & set(away.values()), 'the delivered frames of S1 are not set aside whole'
assert rj(run / 'stage/6-farm.json')['frames'] == 32 and rj(run / 'stage/7-film.json')['frames'] == 32, rj(run / 'stage/7-film.json')
assert rec['shots']['S1']['rendered'] == 20 and rec['shots']['S1']['length']['now'] == 20, rec['shots']['S1']
pair = rec['shots']['S1']['pair']['frames']
assert Path(pair['before']) == run / 'farm/delivered/1006.png' and Path(pair['after']) == run / 'farm/out/1010.png' and all(Path(x).is_file() for x in pair.values()), pair
# the sound: 8 frames longer, S2's sound where S2 plays now, the delivered track beside it
n0, rate, old = samples(src / 'sound/ambience.wav')
n1, _r, new = samples(run / 'sound/ambience.wav')
per = rate // 24
assert sha(run / 'adopt/delivered/ambience.wav') == sha(src / 'sound/ambience.wav') and sorted(x.name for x in (run / 'sound').iterdir()) == sorted(x.name for x in (src / 'sound').iterdir()) and n1 == n0 + 8 * per, (n0, n1)
width = len(old) // n0
assert new[:12 * per * width] == old[:12 * per * width] and new[20 * per * width:] == old[12 * per * width:], 'the sound of the scene does not follow the new length'
assert tree_print(src) == before, 'the delivered run was changed'
print('longer: S1 revised at 20 frames (delivered 12): built, locked, judged and rendered at 20; contract, farm and sound follow; S2 untouched', flush=True)

# ---- the same run started again: nothing is made twice, the lengths are read back
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE), votes={'S1rva': ['after', 'tie']}, resume=True)
assert rc == 0 and lengths(run / 'hand/contracts.json') == dict(S1=20, S2=12) and frames(run) == now, out[-3000:]
assert adopt.check(run, log=lambda *a: None) == []

# ---- killed just before the farm's record is written, seeded again by hand (which lays the delivered contract and
# track back), then started again: the lengths are laid on the run once more and the scene ends as the first run did
run = base / 'killed'
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE), votes={'S1rva': ['after', 'tie']}, kill='before_6-farm')
assert rc == -9 and lengths(run / 'hand/contracts.json') == dict(S1=20, S2=12) and not (run / 'stage/6-farm.json').exists(), out[-2000:]
p = subprocess.run([sys.executable, '-B', str(c2vtree.find('adopt.py', tree)), str(run)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
assert p.returncode == 0 and adopt.check(run, log=lambda *a: None) == [], (p.stdout[-2000:], adopt.check(run))
rc, out = scene(run, resume=True)
st, plan, rec = ended(run, rc, out)
assert st['shots']['S1']['frames'] == 20 and plan['groups'][0]['frames'] == 20 and rj(run / 'stage/7-film.json')['frames'] == 32, plan['groups'][0]
assert lengths(run / 'hand/contracts.json') == lengths(run / 'set/contracts.json') == dict(S1=20, S2=12) and sha(run / 'sound/ambience.wav') == sha(base / 'longer' / 'sound/ambience.wav')
assert sorted(frames(run)) == sorted(now) and adopt.check(run, log=lambda *a: None) == [], adopt.check(run)
print('killed: a run killed before its farm record, seeded again and restarted ends with the new length, its contract and its sound', flush=True)

# ---- again: the run with the longer shot is a delivered scene itself and is continued (a revision of a revision):
# its S1 is 20 frames long as delivered, a note makes it 28, and every length and the sound start from that run
src2, before2 = base / 'longer', tree_print(base / 'longer')
run = base / 'again'
rc, out = scene(run, continued(run, src2), notes=dict(S1='stage: motion\nframes: 28\n\nHold the cube at the top for eight more frames before it falls.\n'), votes={'S1rva': ['after', 'tie']})
st, plan, rec = ended(run, rc, out)
r1 = st['revise']['S1']
assert r1['state'] == 'revised' and r1['length'] == dict(delivered=20, asked=28, now=28), r1
assert lengths(run / 'revise/S1/contracts_28.json') == dict(S1=28, S2=12) and lengths(run / 'adopt/delivered/contracts.json') == dict(S1=20, S2=12)
assert lengths(run / 'hand/contracts.json') == dict(S1=28, S2=12) and rj(run / 'adopt/lengths.json')['shots'] == dict(S1=[20, 28])
assert [(g['sid'], g['frames']) for g in plan['groups']] == [('S1', 28), ('S2', 12)] and rj(run / 'stage/7-film.json')['frames'] == 40
assert {k: v for k, v in frames(run).items() if k[0] == '2'} == {k: v for k, v in was.items() if k[0] == '2'}, 'S2 is not the first delivery\'s shot, frame for frame'
n2, _r, new2 = samples(run / 'sound/ambience.wav')
assert n2 == n0 + 16 * per and new2[:20 * per * width] == new[:20 * per * width] and new2[28 * per * width:] == old[12 * per * width:], 'the sound does not start from the first revision\'s track'
assert adopt.check(run, log=lambda *a: None) == [] and tree_print(src2) == before2, 'the first revision was changed'
print('again: the revision of 20 frames, continued itself, gets 28 frames; lengths and sound start from the first revision', flush=True)

# ---- notkept: the judges prefer the delivered shot
run = base / 'notkept'
rc, out = scene(run, continued(run, src), notes=dict(S1=NOTE), votes={'S1rva': ['before', 'tie']})
st, plan, rec = ended(run, rc, out)
r1 = st['revise']['S1']
assert r1['state'] == 'kept as delivered' and r1['frames'] == 12 and 'frames' not in st['shots']['S1'], r1
assert r1['length'] == dict(delivered=12, asked=20, now=12, why='no version of another length is kept: the delivered length stands'), r1['length']
assert cand(r1, 'S1rva')['frames'] == 20 and 'does what the note asks' in cand(r1, 'S1rva')['result'], r1['candidates']
assert lengths(run / 'hand/contracts.json') == lengths(run / 'set/contracts.json') == dict(S1=12, S2=12) and not (run / 'adopt/lengths.json').exists()
assert frames(run) == was and all(g.get('adopted') and g['frames'] == 12 for g in plan['groups']), 'a shot whose new length was not kept is not the delivered shot'
assert sha(run / 'sound/ambience.wav') == sha(src / 'sound/ambience.wav') and adopt.check(run, log=lambda *a: None) == []
print('notkept: the delivered shot stays at 12 frames; the record says that 20 were asked', flush=True)

# ---- refused: `frames` in a correction
run = base / 'refused'
rc, out = scene(run, continued(run, src), notes=dict(S1='frames: 20\n\nThe cube is too dark: lift it by a third of a stop.'), votes={'S1rva': ['after', 'tie']})
st, plan, rec = ended(run, rc, out)
r1 = st['revise']['S1']
assert r1['state'] == 'revised' and r1['frames'] == 12 and 'frames' not in st['shots']['S1'] and 'frames' not in cand(r1, 'S1rva'), r1
assert any('the line `frames: 20` is refused' in x and 'only a note of the stage' in x for x in r1['read']), r1['read']
assert r1['length']['now'] == 12 and lengths(run / 'hand/contracts.json') == dict(S1=12, S2=12) and plan['groups'][0]['frames'] == 12
p = (run / 's/S1rva/PROMPT.md').read_text()
assert 'The shot gets a new length' not in p and 'keeps its length, its frame rate' in p, p[-2500:]
assert tree_print(src) == before, 'the delivered run was changed'
print('refused: a correction cannot change the length; said in the record, the note is worked at 12 frames', flush=True)
print('revise_length ok')
