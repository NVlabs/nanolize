# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sound of a cut: the ambience joined at the cuts without a hole or a bump, the report of the level at each
cut, the film's own fades, the mix under music with its default level."""
from _film import *

R = master.RATE


def seg(key, start_s, len_s):
    return (key, int(round(start_s * R)), int(round(len_s * R)))


def old_join(segs, tracks):
    """What the driver did before: every part ramped to digital silence over 15 ms at both ends."""
    out = []
    for key, a, n in segs:
        s = tracks[key][a:a + n].copy()
        m = min(720, n // 2)
        ramp = np.linspace(0, 1, m, dtype=np.float32)[:, None]
        s[:m] *= ramp
        s[-m:] *= ramp[::-1]
        out.append(s)
    return np.concatenate(out)


def lowest(a, at, half=0.05):
    """The quietest 5 ms within 50 ms of a cut, in dB."""
    w = R // 200
    return min(master.db(master.rms(a[q:q + w])) for q in range(at - int(half * R), at + int(half * R), w))

A, B = noise(10, -20, seed=1), noise(10, -20, seed=2)
tracks = dict(A=A, B=B)

# 1. two parts that continue each other in one track are the track itself: nothing is done at such a cut
segs = [seg('A', 2, 2), seg('A', 4, 3)]
amb, cuts = master.ambience(segs, tracks, fade_in=0, fade_out=0)
assert len(amb) == 5 * R and np.array_equal(amb, A[2 * R:7 * R]) and cuts[0]['joined'] and abs(cuts[0]['step_db']) < 1
assert lowest(old_join(segs, tracks), 2 * R) < -30      # the old way dug a hole into a sound that had no cut in it

# 2. two different sounds of the same level: crossed with equal power, no hole and no bump
segs = [seg('A', 2, 3), seg('B', 5, 3)]
amb, cuts = master.ambience(segs, tracks, fade_in=0, fade_out=0)
c = cuts[0]
assert len(amb) == 6 * R and not c['joined'] and c['crossed_ms'] == 60.0 and abs(c['alike']) < .2, c
assert abs(c['step_db']) < 1 and c['lowest_db'] > -23 and lowest(amb, 3 * R) > -24, c
assert lowest(old_join(segs, tracks), 3 * R) < -30
assert master.db(master.rms(amb[3 * R - 720:3 * R + 720])) < -18.5        # no bump either: near the level of both sides
assert np.array_equal(amb[:3 * R - 1440], A[2 * R:5 * R - 1440]) and np.array_equal(amb[3 * R + 1440:], B[5 * R + 1440:8 * R])   # away from the cut: untouched

# 3. the same bed on both sides (two scenes of one place): crossed with equal gain, so that the bed does not swell
bed = noise(10, -20, seed=7)
tracks2 = dict(A=bed + noise(10, -40, seed=8), B=bed + noise(10, -40, seed=9))
amb, cuts = master.ambience([seg('A', 0, 3), seg('B', 3, 3)], tracks2, fade_in=0, fade_out=0)
assert cuts[0]['alike'] > .9 and abs(master.db(master.rms(amb[3 * R - 720:3 * R + 720])) - master.db(master.rms(bed[3 * R - 720:3 * R + 720]))) < .5, cuts[0]

# 4. the report: a quiet scene against a loud one is a step, and a track that fades out by itself is a hole the report shows
tracks3 = dict(A=noise(10, -40, seed=3), B=noise(10, -20, seed=4), F=noise(10, -20, seed=5))
tracks3['F'][-int(.6 * R):] *= np.linspace(1, 0, int(.6 * R), dtype=np.float32)[:, None]      # a scene track with its own fade-out
amb, cuts = master.ambience([seg('A', 0, 2), seg('B', 0, 2), seg('F', 8, 2), seg('B', 4, 2)], tracks3, fade_in=0, fade_out=0)
assert 18 < cuts[0]['step_db'] < 22, cuts[0]
assert cuts[2]['before_db'] < -27 and cuts[2]['step_db'] > 7, cuts[2]
assert [c['cut'] for c in cuts] == [1, 2, 3] and all(k in cuts[0] for k in ('at_pair', 'before_db', 'after_db', 'step_db', 'lowest_db'))

# 5. the crossing uses what the tracks hold beyond the part: at the very start of a track there is nothing before it
amb, cuts = master.ambience([seg('A', 0, 2), seg('B', 0, 2)], tracks, fade_in=0, fade_out=0)
assert len(amb) == 4 * R and lowest(amb, 2 * R) > -30, cuts
# a part outside its track (extra frames before a scene's first picture) is silence there, not an error; a missing track is silent
amb, cuts = master.ambience([(('A'), -R, 2 * R), seg('nothing', 0, 1), seg('B', 9.5, 1)], dict(tracks, nothing=np.zeros((0, 2), np.float32)), fade_in=0, fade_out=0)
assert len(amb) == 4 * R and not amb[:R - 1440].any() and amb[R + 1440:2 * R - 1440].any() and not amb[2 * R + 1440:3 * R - 1440].any()
# very short parts: the crossing never takes more than half a part
amb, cuts = master.ambience([seg('A', 0, .02), seg('B', 0, .02), seg('A', 5, 1)], tracks, fade_in=0, fade_out=0)
assert len(amb) == int(1.04 * R) and cuts[0]['crossed_ms'] <= 20.0
# a length of 0 switches the crossing off: a plain join
amb, cuts = master.ambience([seg('A', 2, 3), seg('B', 5, 3)], tracks, xfade_ms=0, fade_in=0, fade_out=0)
assert np.array_equal(amb, np.concatenate([A[2 * R:5 * R], B[5 * R:8 * R]])) and 'crossed_ms' not in cuts[0]

# 6. the film's own fades: once, at its two ends
amb, _ = master.ambience([seg('A', 2, 3), seg('B', 5, 3)], tracks)
assert master.db(master.rms(amb[:480])) < -50 and master.db(master.rms(amb[-480:])) < -50
assert abs(master.db(master.rms(amb[R:2 * R])) + 20) < 1

# 7. the mix: no level given is -14 dB, the music is the length of the picture, peaks are held
amb = noise(4, -26, seed=1)
music = noise(6, -20, seed=2)
mixed, info = master.mix(amb, music, None)
assert info['ambience_db'] == -14.0 and info['film_ends_inside_music'] and len(mixed) == len(amb)
assert np.allclose(mixed[:R] - music[:R], amb[:R] * 10 ** (-14 / 20), atol=1e-2)
assert master.db(master.rms(mixed[-480:])) < master.db(master.rms(mixed[R:2 * R])) - 15       # the music fades where the film ends inside it
mixed, info = master.mix(amb, music, -6)
assert info['ambience_db'] == -6.0 and np.allclose(mixed[:R] - music[:R], amb[:R] * 10 ** (-6 / 20), atol=1e-2)
mixed, info = master.mix(amb, music[:2 * R], None)
assert info['music_short_by_s'] == 2.0 and not info['film_ends_inside_music'] and np.allclose(mixed[3 * R:], amb[3 * R:] * 10 ** (-14 / 20), atol=1e-2)
mixed, info = master.mix(noise(2, -3, seed=5), noise(2, -3, seed=6), 0)
assert info['gain'] < 1 and np.abs(mixed).max() <= 32000.5
print('ok')
