# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A part of the cut without sound of its own (a drawn sequence, a title, a scene whose track is missing) is no
hole in the film's ambience: the sound of the part before runs on under it, at the head of the film the sound
of the part after starts early; nothing else in the film changes, and a film without such a part is mixed as
before. Measured with the quality check's own sound measure (kit/qc/qc_sound.py), which named the defect."""
from _film import *

sys.path.insert(0, str(tree / 'kit' / 'qc'))
import qc  # noqa: E402
import qc_sound  # noqa: E402

R = master.RATE
H = int(master.XFADE_MS / 1000 * R / 2)             # half a crossing, in pairs


def seg(key, start_s, len_s):
    return (key, int(round(start_s * R)), int(round(len_s * R)))


def scene(seconds, level_db, seed, fade_in=0.4, fade_out=0.6):
    """A scene's track as scenes have delivered them: steady sound that fades in and out by itself at its ends."""
    a = noise(seconds, level_db, seed=seed)
    a[:int(fade_in * R)] *= np.linspace(0, 1, int(fade_in * R), dtype=np.float32)[:, None]
    a[-int(fade_out * R):] *= np.linspace(1, 0, int(fade_out * R), dtype=np.float32)[:, None]
    return a


def found(amb, at_s=None, within=0.35):
    """What the quality check says of this track: its jumps, drop-outs and silence; at_s: only those near a moment."""
    out, _ = qc_sound.analyse((amb / 32768.0).astype(np.float32), R, qc.DEFAULTS, frames=len(amb) // master.PER_FRAME, fps=24)
    out = [f for f in out if f['kind'] in ('sound_jump', 'sound_gap', 'sound_silent')]
    return [f for f in out if at_s is None or f['time'][0] - within <= at_s <= f['time'][1] + within]


def levels(amb, a_s, b_s, ms=100):
    w = R * ms // 1000
    return [master.db(master.rms(amb[q:q + w])) for q in range(int(a_s * R), int(b_s * R) - w + 1, w)]


def both(segs, tracks, **kw):
    """(the mix as it was, the mix with the parts without sound covered, its cuts, what was covered)."""
    kw = dict(dict(fade_in=0, fade_out=0), **kw)
    old, _ = master.ambience(segs, tracks, **kw)
    s2, t2, cov = master.cover(segs, tracks, **{k: v for k, v in kw.items() if k == 'xfade_ms'})
    new, cuts = master.ambience(s2, t2, **kw)
    assert len(new) == len(old)
    return old, new, cuts, cov

A, B, Z = noise(10, -20, seed=1), noise(10, -20, seed=2), np.zeros((10 * R, 2), np.float32)
tracks = dict(A=A, B=B, Z=Z, none=np.zeros((0, 2), np.float32))

# 1. nothing without sound, or nothing with it: the very objects come back, so the mix is what it was
segs = [seg('A', 2, 2), seg('A', 4, 3), seg('B', 5, 3)]
s2, t2, cov = master.cover(segs, tracks)
assert s2 is segs and t2 is tracks and cov == []
segs = [seg('Z', 0, 2), seg('none', 0, 2), seg('gone', 0, 1)]
s2, t2, cov = master.cover(segs, tracks)
assert s2 is segs and t2 is tracks and cov == []

# 2. a part without sound in the middle, and the track before it has more: that track runs on, sample for sample
segs = [seg('A', 2, 2), seg('Z', 0, 3), seg('B', 5, 3)]
old, new, cuts, cov = both(segs, tracks)
assert not old[2 * R + H:5 * R - H].any() and found(old, 2.0) and found(old, 5.0), 'the old mix has the hole, and the check names it'
assert cov == [dict(part=1, sound_of=0, side='before', how='runs on')], cov
assert cuts[0]['joined'] and not cuts[1]['joined'] and cuts[1]['crossed_ms'] == 60.0, cuts
assert np.array_equal(new[:5 * R - H], A[2 * R:7 * R - H]) and np.array_equal(new[5 * R + H:], old[5 * R + H:])
assert not found(new) and min(levels(new, 0, 8, 10)) > -24, (found(new), min(levels(new, 0, 8, 10)))
# a missing track is the same case, and so are two such parts in a row
old, new, cuts, cov = both([seg('A', 2, 2), seg('none', 0, 1), seg('gone', 0, 2), seg('B', 5, 3)], tracks)
assert [(c['part'], c['sound_of'], c['how']) for c in cov] == [(1, 0, 'runs on'), (2, 0, 'runs on')] and cuts[0]['joined'] and cuts[1]['joined']
assert np.array_equal(new[:5 * R - H], A[2 * R:7 * R - H]) and not found(new)

# 3. as in a real film: scene tracks that fade by themselves, and the scene before ends where the silent part
#    begins. Its track is made to run on: its own fade-out is left out, its last seconds repeat at its level
SA, SB = scene(6, -24, 3), scene(6, -22, 4)
tr = dict(SA=SA, SB=SB, Z=Z, X=noise(4, -24, seed=9))
segs = [seg('X', 0, 2), seg('SA', 0, 3), seg('SA', 3, 3), seg('Z', 0, 2), seg('Z', 2, 2), seg('SB', 0, 6), seg('X', 2, 2)]
old, new, cuts, cov = both(segs, tr)
assert found(old, 8.0) and found(old, 12.0) and any(f['measure'].get('from_silence') for f in found(old)), found(old)
assert [(c['part'], c['sound_of'], c['side'], c['how']) for c in cov] == [(3, 2, 'before', 'looped'), (4, 2, 'before', 'looped')], cov
assert [c['joined'] for c in cuts] == [False, True, True, True, False, False], cuts     # the lender stays joined to what came before it
assert all(abs(c['step_db']) < 2 and c['lowest_db'] > -28 for c in cuts[2:4]), cuts[2:4]       # the cut into the part: no step, no hole
assert not found(new, 8.0) and not found(new, 12.0) and not any(f['measure'].get('from_silence') for f in found(new)), found(new)
lv = levels(new, 2.5, 12.0)
assert max(lv) < -22.5 and min(lv) > -26.5, (min(lv), max(lv))                          # the level of the scene, from its start to the cut out
assert min(levels(new, 2.5, 12.0, 10)) > -29                                            # and no drop-out at a join of the repeat
assert np.array_equal(new[:7 * R], old[:7 * R]) and np.array_equal(new[12 * R + H:], old[12 * R + H:])    # nothing else is touched:
assert not np.array_equal(new[7 * R:8 * R], old[7 * R:8 * R])                           # only the lender's own fade-out is undone

# 4. the head of the film: the sound of the part after starts early. With a track that has the sound before
#    the part, that sound; with a scene that begins at its first picture, its first seconds repeat before it
old, new, cuts, cov = both([seg('Z', 0, 2), seg('A', 5, 3)], tracks)
assert cov == [dict(part=0, sound_of=1, side='after', how='runs on')] and np.array_equal(new, A[3 * R:8 * R]) and cuts[0]['joined']
old, new, cuts, cov = both([seg('Z', 0, 2), seg('Z', 2, 1), seg('SB', 0, 3), seg('SB', 3, 3), seg('X', 0, 2)], tr)
assert found(old, 3.0), found(old)
assert [(c['part'], c['sound_of'], c['side'], c['how']) for c in cov] == [(0, 2, 'after', 'looped'), (1, 2, 'after', 'looped')], cov
assert [c['joined'] for c in cuts] == [True, True, True, False] and not found(new, 3.0), (cuts, found(new))
lv = levels(new, 0, 8.3)
assert max(lv) < -20.5 and min(lv) > -24.5, (min(lv), max(lv))
assert np.array_equal(new[4 * R:], old[4 * R:]) and np.array_equal(new[4 * R:9 * R - H], SB[R:6 * R - H])      # the scene itself, after its own fade-in

# 5. a track that is silent under one of its own parts: its continuation is no sound, so it is repeated from the cut
T1 = A.copy()
T1[4 * R:6 * R] = 0
old, new, cuts, cov = both([seg('T1', 2, 2), seg('T1', 4, 2), seg('T1', 6, 2)], dict(T1=T1))
assert not old[4 * R - 2 * R + H:6 * R - 2 * R - H].any() and [(c['part'], c['how']) for c in cov] == [(1, 'looped')], cov
assert min(levels(new, 0, 6, 10)) > -25 and np.array_equal(new[:2 * R - 2 * H], A[2 * R:4 * R - 2 * H]) and np.array_equal(new[4 * R + H:], A[6 * R + H:8 * R])

# 6. the sound before is too short to be repeated: the sound after starts early instead; with nothing to
#    take the sound from on either side that can run, the part stays as it was and is not listed
tiny = noise(0.2, -20, seed=5)
old, new, cuts, cov = both([seg('t', 0, .2), seg('Z', 0, 2), seg('B', 3, 2)], dict(tracks, t=tiny))
assert cov == [dict(part=1, sound_of=2, side='after', how='runs on')] and np.array_equal(new[int(.2 * R) + H:], B[R + H:5 * R])
old, new, cuts, cov = both([seg('t', 0, .2), seg('Z', 0, 2)], dict(tracks, t=tiny))
assert cov == [] and np.array_equal(new, old)
# a crossing of length 0 (a film may ask for plain joins) and a long one work the same way
for ms in (0, 500):
    old, new, cuts, cov = both(segs, tr, xfade_ms=ms)
    assert len(cov) == 2 and min(levels(new, 2.5, 12.0)) > -27 and np.array_equal(new[:6 * R], old[:6 * R]), ms

# 7. the film driver: a title without sound at the head, a scene whose track is missing in the middle
f, show, sc = film_run([[48], [36, 36], [48], [36]])
f.log = lambda *a: print(*a)
f.KIT = root / 'no_kit'
master.save_wav(root / 'A' / 'sound' / 'ambience.wav', np.zeros((48 * master.PER_FRAME, 2), np.float32))    # a track, and digital silence
kept = (root / 'C' / 'sound' / 'ambience.wav').read_bytes()
(root / 'C' / 'sound' / 'ambience.wav').unlink()
res, _ = f.make_cut(show, sc, None, only='4k')
s = res['sound']
assert [p['clip'] for p in res['parts']] == ['A.S1', 'B.S1', 'B.S2', 'C.S1', 'D.S1'] and len(s['silent_scenes']) == 1 and s['silent_scenes'][0].endswith('/C/sound/ambience.wav'), s
assert s['covered'] == [dict(part=0, clip='A.S1', frames=48, sound_of='B.S1', side='after', how='looped'),
                        dict(part=3, clip='C.S1', frames=48, sound_of='B.S2', side='before', how='looped')], s['covered']
assert [c['joined'] for c in s['steps']] == [True, True, True, False], s['steps']
amb = master.read_wav(run / 'film' / 'ambience.wav')
assert len(amb) == 204 * master.PER_FRAME and res['files']['film_4k.mp4']['rc'] == 0 and res['files']['film_4k.mp4']['check']['pairs'] == len(amb)
assert not found(amb, 2.0) and not found(amb, 5.0) and not found(amb, 7.0) and min(levels(amb, .5, 7.8, 10)) > -26, found(amb)
with_cover = (run / 'film' / 'ambience.wav').read_bytes()
f.CFG['ambience_cover'] = False                      # switched off: the film as it was cut before, holes and all
res, _ = f.make_cut(show, sc, None, only='4k')
amb = master.read_wav(run / 'film' / 'ambience.wav')
assert res['sound']['covered'] == [] and not amb[:2 * R - H].any() and not amb[5 * R + H:7 * R - H].any() and found(amb, 2.0) and found(amb, 5.0)

# 8. a film in which every part has its sound comes out sample for sample as it did, with the setting on or off
master.save_wav(root / 'A' / 'sound' / 'ambience.wav', noise(2, -20, seed=1))
(root / 'C' / 'sound' / 'ambience.wav').write_bytes(kept)
res, _ = f.make_cut(show, sc, None, only='4k')
off = (run / 'film' / 'ambience.wav').read_bytes()
f.CFG['ambience_cover'] = True
res, _ = f.make_cut(show, sc, None, only='4k')
assert res['sound']['covered'] == [] and res['sound']['silent_scenes'] == [] and (run / 'film' / 'ambience.wav').read_bytes() == off != with_cover
segs = [seg('A', 2, 3), seg('B', 5, 3)]
assert np.array_equal(master.ambience(*master.cover(segs, tracks)[:2])[0], master.ambience(segs, tracks)[0])
print('ok')
