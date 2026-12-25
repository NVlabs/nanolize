# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The repair of a hot master (master_peak "fix") on real encodes of harsh sounds: what it may cost, and that it says so.

An encoder's peaks do not move with the track dB for dB. A review ran eleven sounds of ten seconds through six bit
rates: a mix of twelve tracks that was under the ceiling as made came back from the encoder 4 dB over it, was
lowered by that excess, and went out 4.3 dB under the ceiling and 4.5 LU quieter than it was made, with a last line
that said nothing; other sounds were still over after the two tries, at a track lowered further and further.
What must hold for every master, whatever the encoder does:

    a master that is under the ceiling as first encoded is not touched;
    each repair lowers the sound by the measured excess and a tenth of a dB, and no more;
    a new file that peaks no lower than the master did is not taken (this encoder answers some lower tracks with
    a higher peak): the master never goes out peaking higher than its first encode, nor quieter for nothing;
    the sound is never lowered by more than master_peak_most_db in all (3 dB), the gain before the encode included;
    a master that was lowered says by how much, with its loudness and that of the sound as made, in the record and
    in the last line; one that is still over goes out as it is, with its sentence;
    the picture is the same packets, the sound as long, the track file as it was made.

The sounds are the review's kinds (struck notes, twelve tracks summed, one channel only, a clipped square), ten
seconds each, small pictures; the encodes are real. No session, no Blender."""
from _film import *

import deliver
import masterpeak as mp

said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))      # noqa: E731
FRAMES = 240                                         # ten seconds
N = FRAMES * 2000
CEILING, MOST = -1.0, 3.0
work = root / 'pics'
work.mkdir()
subprocess.run([ff, '-v', 'error', '-y', '-threads', '1', '-f', 'lavfi', '-i', 'testsrc2=s=256x144:r=24', '-frames:v', str(FRAMES), str(work / '%06d.png')], check=True)
t = np.arange(N) / 48000.0
rng = np.random.default_rng(11)


def two(x, peak=32000.0):
    x = np.asarray(x, float)
    x = np.stack([x, x], axis=1) if x.ndim == 1 else x
    return np.rint(x * (peak / np.abs(x).max()))


def lowpass(x, n):
    c = np.cumsum(np.concatenate([[0.0], x]))
    return (c[n:] - c[:-n]) / n


def twelve():
    """Twelve tracks of different kinds, as a scene's sound is (beds, struck things, moving things), through a
    limiter of the simplest kind."""
    tr = [.5 * np.sin(2 * np.pi * 55 * t) * (1 + .3 * np.sin(2 * np.pi * .2 * t)) + .2 * np.sin(2 * np.pi * 110 * t + 1),
          .25 * sum(np.sin(2 * np.pi * f * t + i) for i, f in enumerate((220, 277.18, 329.63))) * np.minimum(1, t / 3),
          1.5 * lowpass(rng.standard_normal(N + 199), 200),
          .4 * (rng.standard_normal(N) - np.roll(rng.standard_normal(N), 1)) * (np.sin(2 * np.pi * 1.3 * t) > .6),
          .9 * np.sin(2 * np.pi * 80 * t) * np.exp(-((t * 2) % 1.0) * 14),
          .8 * sum(np.sin(2 * np.pi * f * t) for f in (523, 1307, 2411, 3890)) / 4 * np.exp(-((t / 3) % 1.0) * 9),
          .15 * np.sin(2 * np.pi * 7900 * t) * np.exp(-((t * 3) % 1.0) * 8),
          .3 * sum(np.sin(2 * np.pi * 140 * k * t) / k * np.exp(-((140 * k - 700) / 400.0) ** 2) for k in range(1, 30)),
          .5 * np.sin(2 * np.pi * 31 * t),
          .6 * np.sin(2 * np.pi * 1500 * t) * np.exp(-((t * 4) % 1.0) * 120),
          .5 * rng.standard_normal(N) * ((t / 5) % 1.0) ** 3,
          .5 * np.sin(2 * np.pi * 880 * t + 3 * np.sin(2 * np.pi * 220 * t)) * np.exp(-((t / 2.5) % 1.0) * 5)]
    left = sum(x * (.5 + .5 * np.cos(i)) for i, x in enumerate(tr))
    right = sum(x * (.5 + .5 * np.sin(i)) for i, x in enumerate(tr))
    x = np.stack([left, right], axis=1)
    return np.tanh(x / np.abs(x).max() * 2.2)


env = np.exp(-((t * 4) % 1.0) * 6)
notes = np.clip(2.5 * env * (np.sin(2 * np.pi * 220 * t) + .6 * np.sin(2 * np.pi * 1760 * t + 1) + .4 * np.sin(2 * np.pi * 5273 * t)), -1, 1)
mix12 = twelve()
CASES = [                                            # (name, the sound as made, bit rate, config beyond "fix")
    ('twelve_m3_192k', two(mix12, 32768 * 10 ** (-3.0 / 20)), '192k', {}),      # under the ceiling as made; the review's overshoot
    ('twelve_m02_192k', two(mix12, 32768 * 10 ** (-0.2 / 20)), '192k', {}),
    ('twelve_m02_64k', two(mix12, 32768 * 10 ** (-0.2 / 20)), '64k', {}),
    ('notes_192k', two(notes), '192k', {}),                                    # the review: still over after two tries
    ('notes_m2_256k', two(notes, 32768 * 10 ** (-2.0 / 20)), '256k', {}),       # under the ceiling as made
    ('left_only_64k', np.stack([two(notes)[:, 0], np.zeros(N)], axis=1), '64k', {}),
    ('square_192k', two(np.clip(8 * np.sin(2 * np.pi * 110 * t), -1, 1)), '192k', {}),      # far over the ceiling as made
    ('quiet_192k', two(np.sin(2 * np.pi * 330 * t), 32768 * 10 ** (-12.0 / 20)), '192k', {}),
    ('twelve_m3_192k_none', two(mix12, 32768 * 10 ** (-3.0 / 20)), '192k', dict(master_peak_most_db=0)),      # nothing may be lowered
    ('twelve_m3_192k_wide', two(mix12, 32768 * 10 ** (-3.0 / 20)), '192k', dict(master_peak_most_db=12)),     # the review's run: no bound to speak of
]


def last_line(d):
    out = []
    assert deliver.last(0, lambda *a: out.append(' '.join(str(x) for x in a)), where=d) == 0
    return out


rows, touched, lowered, over_end, not_taken = [], 0, 0, 0, 0
for name, sound, rate, more in CASES:
    d = root / name
    d.mkdir()
    track, dest = d / 'sound.wav', d / 'film.mp4'
    master.save_wav(track, sound)
    made, seen = track.read_bytes(), {}
    as_made = mp.numbers(master.read_wav(track) / 32768.0, 48000)
    most = float(more.get('master_peak_most_db', MOST))

    def one():
        rec = master.encode(ff, work / '%06d.png', track, dest, FRAMES, 30, audio_rate=rate)
        if rec['rc'] == 0:
            chk = master.check(ff, dest, FRAMES, sound=True, size=[256, 144], source_peak=float(np.abs(sound).max()))
            rec['check'] = {a: chk.get(a) for a in ('frames', 'pairs', 'colour', 'size', 'peak_db')}
            if not chk['ok']:
                rec.update(rc=1, error='; '.join(chk['problems']))
            seen.update(first=mp.measure(dest, ff), picture=mp.picture_hash(dest, ff), sha=hashlib.sha256(dest.read_bytes()).hexdigest())
        return rec

    said.clear()
    rec = deliver.master(dest, one, track, FRAMES, rate, dict(dict(master_peak='fix'), **more), log=note, where=d)
    assert rec['rc'] == 0 and 'error' not in rec['peak'], rec
    p, r = rec['peak'], deliver.read(d)
    tr, steps = p['track'], p.get('fixed') or []
    fit_gain = min(0.0, max(CEILING - as_made['true_peak_db_raw'], -most))
    assert tr['as_made_db'] == as_made['true_peak_db'] and tr['as_made_lufs'] == as_made['lufs'], (name, tr, as_made)
    # 1. a master that is under the ceiling as first encoded is not touched
    if seen['first']['true_peak_db_raw'] <= CEILING:
        assert not steps and hashlib.sha256(dest.read_bytes()).hexdigest() == seen['sha'] and p['over'] is False, (name, p)
        assert abs(tr['gain_db'] - fit_gain) < 0.002, (name, tr, fit_gain)
    else:
        touched += 1
    # 2. each repair lowers by the measured excess and a tenth, and no more, and the master peaks lower after it;
    #    a new file that peaks no lower is not taken (the master and the gain stay as they were) and ends the repair
    done, refused = [x for x in steps if 'failed' not in x], [x for x in steps if 'failed' in x]
    for x in done:
        assert 0 < x['lowered_by_db'] <= x['before']['true_peak_db'] - CEILING + 0.1 + 0.011 and x['after']['true_peak_db_raw'] < x['before']['true_peak_db_raw'], (name, x)
        assert x['picture'] == dict(copied=True, packets=FRAMES, sha256=seen['picture'][0]), (name, x)
    assert len(refused) <= 1 and (not refused or (steps[-1] is refused[0] and 'no lower than before' in refused[0]['failed'])), (name, steps)
    assert len(steps) <= 2 and abs(tr['gain_db'] - (fit_gain - sum(x['lowered_by_db'] for x in done))) < 0.02, (name, tr, fit_gain, steps)
    # the master that goes out never peaks higher than its first encode did, and is that encode to the byte when nothing was taken
    assert p['true_peak_db_raw'] <= seen['first']['true_peak_db_raw'], (name, p, seen['first'])
    assert done or hashlib.sha256(dest.read_bytes()).hexdigest() == seen['sha'], name
    not_taken += len(refused)
    # 3. never lowered by more than the bound in all, in the gain and in the loudness that went out
    assert tr['gain_db'] >= -most - 0.001, (name, tr)
    # (the loudness against the first encode, which has the same codec in it: it went down by the repairs and nothing else)
    assert p['lufs'] >= as_made['lufs'] - most - 1.0 and abs((seen['first']['lufs'] - p['lufs']) - sum(x['lowered_by_db'] for x in done)) < 0.4, (
        name, p['lufs'], seen['first']['lufs'], as_made['lufs'], tr)
    # 4. what it cost is said, and only then; a master still over goes out with its sentence
    want = []
    if tr['gain_db'] < 0:
        lowered += 1
        want.append('level film.mp4')
        what = r['lacks']['level film.mp4']['what']
        assert what == 'film.mp4 is %.2f dB quieter than its sound was made, to keep the ceiling of -1.0 dBTP: it has %s LUFS, the sound as made %s LUFS' % (
            -tr['gain_db'], p['lufs'], as_made['lufs']), (name, what)
        g = json.loads((d / 'sound.gain.json').read_text())
        assert g['gain_db'] == tr['gain_db'] and g == r['gain'], (name, g)
    else:
        assert not (d / 'sound.gain.json').exists() and 'gain' not in r, name
    if p['over']:
        over_end += 1
        want.append('master film.mp4')
        why = r['lacks']['master film.mp4']['why']
        assert p['true_peak_db_raw'] > CEILING and (why.startswith('the repair failed: encoded again ') if refused else why.startswith('not lowered further: its sound is ')
                                                    if p.get('stopped') else why == 'still over after %d repairs (master_peak_tries)' % len(steps)), (name, why)
        assert not p.get('stopped') or tr['gain_db'] <= -most + 0.05, (name, tr, p['stopped'])
    else:
        assert p['true_peak_db_raw'] <= CEILING, (name, p)
    line = last_line(d)
    assert sorted(r['lacks']) == want and len(line) == (1 if want else 0) and all(r['lacks'][k]['what'] in line[0] for k in want), (name, r['lacks'], line)
    # 5. the picture is the same packets, the sound as long, the track file as it was made, nothing left beside
    now = mp.measure(dest, ff)
    assert mp.picture_hash(dest, ff) == seen['picture'] and now['pairs'] == N == seen['first']['pairs'] and now['true_peak_db'] == p['true_peak_db'], (name, now)
    assert track.read_bytes() == made and not list(d.glob('.*')), name
    rows.append((name, as_made['true_peak_db'], as_made['lufs'], seen['first']['true_peak_db'], [x['lowered_by_db'] for x in done], p['true_peak_db'], p['lufs'],
                 tr['gain_db'], ('over' if p['over'] else 'under') + (' (a new file that peaked no lower was not taken)' if refused else '')))
    print('%-22s as made %+.2f dBTP %s LUFS; first encode %+.2f dBTP; lowered %s; out %+.2f dBTP %s LUFS at %.2f dB: %s' % rows[-1], flush=True)

by = {x[0]: x for x in rows}
# the sound that was quiet from the start: nothing done, nothing said
assert by['quiet_192k'][4] == [] and by['quiet_192k'][7] == 0.0
# nothing may be lowered: the master is the first encode, whatever it reads
assert by['twelve_m3_192k_none'][7] == 0.0 and by['twelve_m3_192k_none'][4] == []
# the clipped square is over the ceiling as made by more than the bound: it is brought down by the bound and no further
assert by['square_192k'][7] == -MOST or by['square_192k'][1] - CEILING <= MOST, by['square_192k']
# with the bound the review's overshoot costs at most 3 dB; without one it costs what the first reading said
assert by['twelve_m3_192k'][7] >= -MOST and by['twelve_m3_192k'][6] >= by['twelve_m3_192k_wide'][6] - 0.01, (by['twelve_m3_192k'], by['twelve_m3_192k_wide'])
assert touched >= 3, 'the sounds no longer make this encoder overshoot: the test holds nothing (%d of %d first encodes were over)' % (touched, len(rows))
print('deliver_encodes ok: %d masters, %d first encodes over the ceiling, %d went out lower (none by more than its bound, each said), %d still over (each said), '
      '%d new files that peaked no lower not taken' % (len(rows), touched, lowered, over_end, not_taken))
