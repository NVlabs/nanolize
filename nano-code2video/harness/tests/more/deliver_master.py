# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The encode of a master passes one place (deliver.master): the sound of the encoded file is measured and kept
under the ceiling (config master_peak "report" | "fix"), and an encode that fails is made once more.

The fault as it happened: a mix whose samples peaked at -0.2 dBFS came back from the AAC encoder at +0.4 dBFS
(+0.6 dBTP). The check that reads a master back decodes its sound to 16 bit, where that reads 0.0 dBFS, so the
film went out over full scale and no record said so. Here a made-up track of struck notes does the same to a small
master, first through deliver.master alone, then in the scene scheduler's own film (sched.stage_film: the one long
take of one scene). The film of many scenes is in deliver_film.py.

    python deliver_master.py TREE        exit 0 = pass      (the static ffmpeg, one small picture size; no Blender)
"""
from _film import *

import deliver
import masterpeak as mp

said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))      # noqa: E731
OFF_KEYS = {'rc', 'seconds', 'mb', 'error', 'check'}             # the record of a master as it was before this module


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def notes(frames):
    """Struck notes, clipped a little, their samples just under full scale (as the film's mix leaves them): a sound
    the encoder gives back louder than it got it."""
    k = np.arange(frames * 2000) / 48000.0
    env = np.exp(-((k * 4) % 1.0) * 6)
    x = np.clip(2.5 * env * (np.sin(2 * np.pi * 220 * k) + .6 * np.sin(2 * np.pi * 1760 * k + 1) + .4 * np.sin(2 * np.pi * 5273 * k)), -1, 1)
    return np.stack([x, x], axis=1) * (32000.0 / np.abs(x).max())


def last_line(where=None):
    out = []
    assert deliver.last(0, lambda *a: out.append(' '.join(str(x) for x in a)), where=where) == 0
    return out


work = root / 'm'
work.mkdir()
pics = pictures(48)
for i, b in enumerate(pics, 1):
    (work / ('%06d.png' % i)).write_bytes(b)
made = notes(48)


def case(name, cfg, fail=0):
    """One master the way the scene and the film make it: `one` is the encode and the check that reads it back.
    fail: so many of its first tries end with exit 1. Returns (folder, record, what was seen on the way)."""
    d = root / name
    d.mkdir()
    track, dest = d / 'sound.wav', d / 'film.mp4'
    master.save_wav(track, made)
    seen = dict(calls=0, track=track.read_bytes(), samples=master.read_wav(track))

    def one():
        seen['calls'] += 1
        if seen['calls'] <= fail:
            return dict(rc=1, seconds=0.1, mb=None, error='the encoder was killed (made up)')
        seen['encoded'] = master.read_wav(track)
        rec = master.encode(ff, work / '%06d.png', track, dest, 48, 18, audio_rate='192k')
        if rec['rc'] == 0:
            chk = master.check(ff, dest, 48, sound=True, size=[256, 144], source_peak=32000.0)
            rec['check'] = {a: chk.get(a) for a in ('frames', 'pairs', 'colour', 'size', 'peak_db')}
            if not chk['ok']:
                rec.update(rc=1, error='; '.join(chk['problems']))
            seen.update(sha=sha(dest), picture=mp.picture_hash(dest, ff))
        return rec
    said.clear()
    rec = deliver.master(dest, one, track, 48, '192k', cfg, log=note, where=d)
    return d, rec, seen


def at_gain(samples, gain_db):
    """The track as deliver writes it: the sound as it was made times one number, rounded once. Nothing else."""
    return np.rint(samples * 10 ** (gain_db / 20.0))


# ---------------------------------------------------------------- 1. off: the encode and nothing else
for k, cfg in enumerate(({}, dict(master_peak='off'), dict(master_peak=None), dict(master_ceiling_dbtp=-3.0, master_peak_tries=5))):
    d, rec, seen = case('off%d' % k, cfg)
    assert set(rec) == OFF_KEYS and rec['rc'] == 0 and seen['calls'] == 1 and not said, (rec, said)
    assert sorted(p.name for p in d.iterdir()) == ['film.mp4', 'sound.wav'] and sha(d / 'film.mp4') == seen['sha'] and (d / 'sound.wav').read_bytes() == seen['track']
    assert last_line(d) == []
# ... and that master is the fault: the check that read it back says 0.0 dBFS, the sound in the file is over full scale
m = mp.measure(d / 'film.mp4', ff)
assert rec['check']['peak_db'] == 0.0 and m['sample_peak_db'] > 0.5 and m['true_peak_db'] > 1.0 and m['pairs'] == 96000, (rec['check'], m)
print('the fault: read back as %.1f dBFS; measured: sample peak %+.2f dBFS, true peak %+.2f dBTP, %s LUFS' % (
    rec['check']['peak_db'], m['sample_peak_db'], m['true_peak_db'], m['lufs']), flush=True)
# a value that is none of the three is off, and said once (it must not look like a film that was measured)
d, rec, seen = case('misspelt', dict(master_peak='on'))
assert set(rec) == OFF_KEYS and len(said) == 1 and 'config error: master_peak' in said[0] and sorted(p.name for p in d.iterdir()) == ['film.mp4', 'sound.wav'], said
d, rec, seen = case('misspelt2', dict(master_peak='on'))
assert set(rec) == OFF_KEYS and not said

# ---------------------------------------------------------------- 2. report: found, written down, nothing touched
d, rec, seen = case('report', dict(master_peak='report'))
p = rec['peak']
assert rec['rc'] == 0 and set(rec) == OFF_KEYS | {'peak'} and seen['calls'] == 1, rec
assert p['mode'] == 'report' and p['ceiling_dbtp'] == -1.0 and p['over'] is True and p['true_peak_db'] == m['true_peak_db'] and p['lufs'] == m['lufs'], p
assert 'fixed' not in p and 'track' not in p and len(p['by_channel']) == 2 and p['pairs'] == 96000
assert sha(d / 'film.mp4') == seen['sha'] and (d / 'sound.wav').read_bytes() == seen['track'], 'report changes no file'
assert not (d / 'sound.gain.json').exists() and 'gain' not in deliver.read(d)
r = deliver.read(d)
lack = r['lacks']['master film.mp4']
assert list(r['lacks']) == ['master film.mp4'] and lack['master'] is True and lack['why'] == 'not repaired: master_peak is "report"', r['lacks']
assert lack['what'] == 'film.mp4 is over the ceiling: its sound peaks at %+.2f dBTP, the ceiling is -1.0 dBTP' % p['true_peak_db'], lack
assert r['masters']['film.mp4']['true_peak_db'] == p['true_peak_db'] and r['masters']['film.mp4']['over'] is True
assert any('film.mp4 is over the ceiling' in x for x in said), said
line = last_line(d)
assert len(line) == 1 and line[0].startswith('THIS SCENE LACKS 1 THING IT WAS ASKED TO CARRY: (1) film.mp4 is over the ceiling: its sound peaks at +'), line
print('report:', line[0][:150], flush=True)
# a ceiling the master keeps: measured, and nothing to say
d, rec, seen = case('report_high', dict(master_peak='report', master_ceiling_dbtp=6))
assert rec['peak']['over'] is False and rec['peak']['ceiling_dbtp'] == 6.0 and deliver.read(d)['lacks'] == {} and last_line(d) == [] and not said, (rec['peak'], said)

# ---------------------------------------------------------------- 3. fix: under the ceiling, by plain gain, the picture stream untouched
d, rec, seen = case('fix', dict(master_peak='fix', master_peak_most_db=12))
p = rec['peak']
assert rec['rc'] == 0 and seen['calls'] == 1 and p['mode'] == 'fix' and p['over'] is False and p['true_peak_db'] <= -1.0, p
steps = p['fixed']
assert 1 <= len(steps) <= 2 and all('failed' not in x for x in steps), steps
first = steps[0]
assert first['before']['true_peak_db'] > -1.0 and abs(first['lowered_by_db'] - (first['before']['true_peak_db'] + 1.0 + 0.1)) < 0.011, first
# before the encode the track was brought to the ceiling (its own true peak was over it), then lowered once more for each repair
tp_made = mp.true_peak(seen['samples'] / 32768.0)
assert tp_made > 0.5 and p['track']['as_made_db'] == round(tp_made, 2) and p['track']['file'] == 'sound.wav', (tp_made, p['track'])
assert abs(p['track']['gain_db'] - ((-1.0 - tp_made) - sum(x['lowered_by_db'] for x in steps))) < 0.02, p['track']
assert np.array_equal(seen['encoded'], at_gain(seen['samples'], round(-1.0 - tp_made, 3))), 'what is encoded is the sound as it was made times one number'
assert (d / 'sound.wav').read_bytes() == seen['track'], 'after the master the track file is the track as it was made, to the byte'
# ... and what the master is lower by is written beside the track (for whoever mixes its stems again) and in the record
g = json.loads((d / 'sound.gain.json').read_text())
assert g == deliver.read(d)['gain'] and g['track'] == 'sound.wav' and g['gain_db'] == p['track']['gain_db'] < 0 and g['masters'] == {'film.mp4': p['track']['gain_db']}, g
# the picture: the same packets with the same times; the file as a whole is another (its sound is)
now = mp.picture_hash(d / 'film.mp4', ff)
assert now == seen['picture'] and now[1] == 48 and all(x['picture'] == dict(copied=True, packets=48, sha256=now[0]) for x in steps), (now, seen['picture'])
assert sha(d / 'film.mp4') != seen['sha'] and not list(d.glob('.*'))
chk = master.check(ff, d / 'film.mp4', 48, sound=True, size=[256, 144], source_peak=32000.0)
assert chk['ok'] and chk['pairs'] == 96000 == rec['check']['pairs'] == pairs_in(d / 'film.mp4') and rec['check']['peak_db'] == chk['peak_db'] < 0.0, (chk, rec['check'])
assert rec['mb'] == round((d / 'film.mp4').stat().st_size / 1e6, 1)
again = mp.measure(d / 'film.mp4', ff)
assert again['true_peak_db'] == p['true_peak_db'] and again['lufs'] == p['lufs'] == steps[-1]['after']['lufs']
lower = first['before']['lufs'] - steps[-1]['after']['lufs']
assert abs(lower - sum(x['lowered_by_db'] for x in steps)) < 0.4, (lower, steps)       # the loudness went down by the gain: nothing was squeezed
r = deliver.read(d)
assert list(r['lacks']) == ['level film.mp4'] and r['masters']['film.mp4']['fixed'] and any('its sound is encoded again' in x for x in said), (r['lacks'], said)
# what the repair cost is said: the master is quieter than its sound was made by the gain, with both loudnesses
level, made_lufs = r['lacks']['level film.mp4'], p['track']['as_made_lufs']
assert level == dict(master=True, what='film.mp4 is %.2f dB quieter than its sound was made, to keep the ceiling of -1.0 dBTP: it has %s LUFS, the sound as made %s LUFS'
                     % (-p['track']['gain_db'], p['lufs'], made_lufs)), level
assert abs((made_lufs - p['lufs']) + p['track']['gain_db']) < 0.4, (made_lufs, p['lufs'], p['track'])
line = last_line(d)
assert len(line) == 1 and line[0].startswith('THIS SCENE LACKS 1 THING IT WAS ASKED TO CARRY: (1) film.mp4 is ') and 'quieter than its sound was made' in line[0], line
print('fix: %s; track %s; %d repair(s): %s' % ({k: p[k] for k in ('true_peak_db', 'sample_peak_db', 'lufs')}, p['track'], len(steps),
                                              [(x['before']['true_peak_db'], x['lowered_by_db'], x['after']['true_peak_db']) for x in steps]), flush=True)
# another master from the same track (the film's second size): the track keeps the gain it has, and nothing is repaired twice
seen2 = dict(calls=0)


def small():
    seen2['calls'] += 1
    return master.encode(ff, work / '%06d.png', d / 'sound.wav', d / 'small.mp4', 48, 24, audio_rate='192k')


rec2 = deliver.master(d / 'small.mp4', small, d / 'sound.wav', 48, '192k', dict(master_peak='fix', master_peak_most_db=12), log=note, where=d)
assert rec2['peak']['over'] is False and 'fixed' not in rec2['peak'] and rec2['peak']['track'] == p['track'] and seen2['calls'] == 1, rec2['peak']
assert rec2['peak']['true_peak_db'] == p['true_peak_db'] and sorted(deliver.read(d)['masters']) == ['film.mp4', 'small.mp4']
g = json.loads((d / 'sound.gain.json').read_text())
assert g == deliver.read(d)['gain'] and g['masters'] == {'film.mp4': p['track']['gain_db'], 'small.mp4': p['track']['gain_db']} and g['gain_db'] == p['track']['gain_db'], g

# ---------------------------------------------------------------- 4. the bounds of the repair
# no repair allowed: the track is still brought to the ceiling before the encode; what the encode adds stays, and is said
d, rec, seen = case('fix0', dict(master_peak='fix', master_peak_tries=0, master_peak_most_db=12))
p = rec['peak']
assert p['over'] is True and 'fixed' not in p and abs(p['track']['gain_db'] - (-1.0 - tp_made)) < 0.011 and sha(d / 'film.mp4') == seen['sha'], p
assert deliver.read(d)['lacks']['master film.mp4']['why'] == 'still over after 0 repairs (master_peak_tries)' and len(last_line(d)) == 1
# the second encode of the sound fails: the master stays the file that was encoded, and its track the one it was encoded from
real = mp.resound
mp.resound = lambda *a, **k: dict(rc=1, error='No space left on device (made up)')
try:
    d, rec, seen = case('fix_fails', dict(master_peak='fix', master_peak_most_db=12))
finally:
    mp.resound = real
p = rec['peak']
assert rec['rc'] == 0 and p['over'] is True and len(p['fixed']) == 1 and 'No space left' in p['fixed'][0]['failed'] and sha(d / 'film.mp4') == seen['sha'], p
assert abs(p['track']['gain_db'] - (-1.0 - tp_made)) < 0.011 and np.array_equal(seen['encoded'], at_gain(seen['samples'], p['track']['gain_db']))
assert (d / 'sound.wav').read_bytes() == seen['track']
assert deliver.read(d)['lacks']['master film.mp4']['why'].startswith('the repair failed: No space left') and not list(d.glob('.*'))


# a second encode that does not copy the picture (made up: it encodes the picture again) is refused
def recoded(film, sound, dest, audio_rate, ff_=None, timeout=None):
    q = subprocess.run([ff, '-y', '-v', 'error', '-i', str(film), '-i', str(sound), '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'libx264', '-crf', '30',
                        '-c:a', 'aac', '-b:a', str(audio_rate), str(dest)])
    return dict(rc=q.returncode, error=None)


mp.resound = recoded
try:
    d, rec, seen = case('fix_recoded', dict(master_peak='fix', master_peak_most_db=12))
finally:
    mp.resound = real
p = rec['peak']
assert p['over'] is True and 'picture stream' in p['fixed'][0]['failed'] and sha(d / 'film.mp4') == seen['sha'] and not list(d.glob('.*')), p

# ---------------------------------------------------------------- 5. an encode that fails
d, rec, seen = case('again', {}, fail=1)                # once: made once more, and the record of the master says so
assert rec['rc'] == 0 and seen['calls'] == 2 and set(rec) == OFF_KEYS | {'retried'}, rec
assert rec['retried'] == dict(tries=2, first=dict(task='encode of film.mp4', rc=1, seconds=0.1, said='the encoder was killed (made up)')), rec['retried']
r = deliver.read(d)
row = r['tasks']['encode of film.mp4']
assert row['state'] == 'repaired' and len(row['tries']) == 2 and r['lacks'] == {} and last_line(d) == [] and any('made once more' in x for x in said), (row, said)
d, rec, seen = case('twice', {}, fail=2)                # twice: the stage fails as it did before (the caller raises), after one more try
assert rec['rc'] == 1 and seen['calls'] == 2 and rec['retried']['tries'] == 2 and deliver.read(d)['tasks']['encode of film.mp4']['state'] == 'failed', rec
d, rec, seen = case('never', dict(finish_retry=0), fail=1)        # the bound at 0: one encode, its record as before to the field,
r = deliver.read(d)                                               # and the master that is not there is said all the same
assert rec == dict(rc=1, seconds=0.1, mb=None, error='the encoder was killed (made up)') and seen['calls'] == 1 and not said, (rec, said)
assert r['tasks']['encode of film.mp4']['second_try'] == 'none: finish_retry is 0' and r['retry'] == dict(allowed=0, made=0), r
assert r['lacks']['master film.mp4']['what'] == 'the encode of film.mp4 failed' and 'not made once more: finish_retry is 0' in r['lacks']['master film.mp4']['why'], r
assert len(last_line(d)) == 1 and 'the encode of film.mp4 failed' in last_line(d)[0], last_line(d)
# an encoder that used up its whole time (master.encode: 900 s and 2 s a frame) is not given the same time once more
calls = []


def hung():
    calls.append(1)
    return dict(rc=-1, seconds=996.2, mb=None, error='the encoder did not end within 996 s')


(root / 'hung').mkdir()
said.clear()
rec = deliver.master(root / 'hung' / 'film.mp4', hung, root / 'hung' / 'sound.wav', 48, '192k', {}, log=note, where=root / 'hung')
r = deliver.read(root / 'hung')
assert rec['rc'] == -1 and len(calls) == 1 and 'retried' not in rec and not said, (rec, calls, said)
assert 'used up its whole time' in r['tasks']['encode of film.mp4']['second_try'] and 'used up its whole time' in r['lacks']['master film.mp4']['why'], r
d, rec, seen = case('again_fix', dict(master_peak='fix', master_peak_most_db=12), fail=1)
assert rec['rc'] == 0 and rec['retried']['tries'] == 2 and rec['peak']['over'] is False and seen['calls'] == 2, rec

# ---------------------------------------------------------------- 6. one long take in one scene: the scene scheduler's own film
write(run / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
s = module('sched')
write(s.HAND / 'contracts.json', dict(shots=[dict(id='S1', frames=48)], resolution=[256, 144], fps=24))
write(s.FARM / 'plan.json', dict(groups=[dict(sid='S1', frames=48)]))
(s.FARM / 'out').mkdir(parents=True, exist_ok=True)
(s.FARM / 'records').mkdir(exist_ok=True)
for k in range(1, 49):
    (s.FARM / 'out' / ('%04d.png' % (1000 + k))).write_bytes(pics[k - 1])
(run / 'sound').mkdir(exist_ok=True)
amb = run / 'sound' / 'ambience.wav'
master.save_wav(amb, made)
amb_bytes, amb_samples = amb.read_bytes(), master.read_wav(amb)
film = run / 'film'
NAMES = ('film_4k.mp4', 'film_1080.mp4')
s.log = note
# off: every file and every key of the result as before
said.clear()
res = s.stage_film({})
assert all(set(res['files'][n]) == OFF_KEYS and res['files'][n]['rc'] == 0 for n in NAMES) and set(res['files']) == set(NAMES), res['files']
assert sorted(p.name for p in film.iterdir()) == ['film_1080.mp4', 'film_4k.mp4', 'seq', 'sound.wav'] and not [x for x in said if 'delivery' in x], said
assert np.array_equal(master.read_wav(film / 'sound.wav'), amb_samples) and last_line() == []
assert all(res['files'][n]['check']['peak_db'] == 0.0 and mp.measure(film / n, ff)['true_peak_db'] > 1.0 for n in NAMES), 'the fault, in the scene\'s own film'
# report: both sizes are named, in the result of the stage and in the last line of the scene
s.CFG['master_peak'] = 'report'
res = s.stage_film({})
assert all(res['files'][n]['peak']['over'] is True and res['files'][n]['peak']['true_peak_db'] > 1.0 for n in NAMES), res['files']
assert sorted(deliver.read()['lacks']) == ['master film_1080.mp4', 'master film_4k.mp4'] and np.array_equal(master.read_wav(film / 'sound.wav'), amb_samples)
line = last_line()
assert len(line) == 1 and line[0].startswith('THIS SCENE LACKS 2 THINGS IT WAS ASKED TO CARRY: (1) film_1080.mp4 is over the ceiling') and '(2) film_4k.mp4 is over' in line[0], line
assert str(film / 'delivery.json') in line[0]
rep = module('report')
first_lines = rep.delivery_lines(deliver.read())
assert first_lines[0] == 'LACKS 2 THINGS IT WAS ASKED TO CARRY:' and 'film_1080.mp4 is over the ceiling' in first_lines[1], first_lines
# fix: both sizes end under the ceiling; the scene's own track (RUN/sound) is never written to
s.CFG['master_peak'] = 'fix'
s.CFG['master_peak_most_db'] = 12
said.clear()
res = s.stage_film({})
for n in NAMES:
    v = res['files'][n]
    assert v['rc'] == 0 and v['peak']['over'] is False and v['peak']['true_peak_db'] <= -1.0 and v['check']['pairs'] == 96000 == pairs_in(film / n), v
    assert master.check(ff, film / n, 48, sound=True, size=[256, 144] if n == 'film_4k.mp4' else [1920, 1080], source_peak=32000.0)['ok']
gain = res['files']['film_1080.mp4']['peak']['track']['gain_db']
assert res['files']['film_4k.mp4']['peak']['fixed'] and gain <= res['files']['film_4k.mp4']['peak']['track']['gain_db'] < -1.0, res['files']
# ... and the film's own copy of it is the scene's track sample for sample again when the masters are done (the late
# sound holds the two against each other): the masters are `gain` dB lower, and that number is in the record
assert amb.read_bytes() == amb_bytes and np.array_equal(master.read_wav(film / 'sound.wav'), amb_samples) and gain < 0
assert sorted(deliver.read()['lacks']) == ['level film_1080.mp4', 'level film_4k.mp4'] and sorted(deliver.read()['masters']) == sorted(NAMES)
line = last_line()
assert len(line) == 1 and line[0].startswith('THIS SCENE LACKS 2 THINGS IT WAS ASKED TO CARRY: (1) film_1080.mp4 is ') and line[0].count('quieter than its sound was made') == 2, line
g = json.loads((film / 'sound.gain.json').read_text())
assert g == deliver.read()['gain'] and g['gain_db'] == gain and g['masters'] == {n: res['files'][n]['peak']['track']['gain_db'] for n in NAMES}, g
lines = rep.delivery_lines(deliver.read())
assert len(lines) == 5 and lines[0] == 'LACKS 2 THINGS IT WAS ASKED TO CARRY:' and lines[4].startswith('master film_4k.mp4: true peak ') and 'its sound was encoded again' in lines[4], lines
print('scene:', lines, flush=True)
# a scene without sound: its masters are silent, which is under any ceiling
amb.rename(run / 'sound' / 'ambience.away.wav')
res = s.stage_film({})
assert all(res['files'][n]['rc'] == 0 and res['files'][n]['peak']['over'] is False and 'fixed' not in res['files'][n]['peak'] for n in NAMES), res['files']
# the seam of the late sound (soundlane.py of the `sound` package): it looks for a global `deliver` in the scheduler and
# calls lack('sound', sentence, reason) for a scene that goes out silent, have('sound') for one whose sound is published
d = vars(s).get('deliver')
assert d is not None and d.__file__ == deliver.__file__ and callable(d.lack) and callable(d.have)
SILENT = 'the scene goes out silent: its sound was not made'
assert deliver.read()['lacks'] == {} and last_line() == []
d.lack('sound', SILENT, 'no candidate passed its check within the wait')
assert deliver.read()['lacks'] == {'sound': dict(what=SILENT, why='no candidate passed its check within the wait')}
line = last_line()
assert len(line) == 1 and line[0].startswith('THIS SCENE LACKS 1 THING IT WAS ASKED TO CARRY: (1) %s [no candidate passed its check within the wait]. See ' % SILENT), line
d.lack('sound', SILENT, None)                        # no reason: the sentence alone
assert deliver.read()['lacks'] == {'sound': dict(what=SILENT)}
d.have('sound')
d.have('sound')
assert deliver.read()['lacks'] == {} and last_line() == []
print('deliver_master ok: off, report, fix (the picture stream untouched), the bounds of the repair, an encode that fails, the scene\'s own film')
