# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The tracks against the mix and against each other (kit/soundcheck.py): the sum sample by sample with and without
the limiter, what makes a sound unusable, what is only reported about a track, the targets, two runs of a program,
and the receipts.

    python sound_sum.py TREE        exit 0 = pass
The example is a crane: a motor, a chain, the wind in the jib.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import soundcheck as sc  # noqa: E402

bad = []
FRAMES = 144                                             # six seconds
N = FRAMES * sc.PER_FRAME
T = np.arange(N) / sc.RATE
tmp = Path(tempfile.mkdtemp())
(tmp / 'in').mkdir()
PIC = tmp / 'in' / 'picture.json'
PIC.write_text(json.dumps(dict(frames=FRAMES)))


def true(name, cond, note=''):
    print('%-74s %s %s' % (name, 'ok' if cond else 'FAIL', str(note)[:300]))
    if not cond:
        bad.append(name)


def noise(seed, level=.1):
    return np.random.default_rng(seed).standard_normal(N) * level


def crane(g=1.0):
    """Three tracks that have nothing in common; g scales their gains."""
    motor = .2 * np.sin(2 * np.pi * 97 * T) * (.6 + .4 * np.sin(2 * np.pi * .3 * T))
    chain = np.column_stack((noise(1, .05), noise(2, .05)))
    wind = np.convolve(noise(3, .3), np.ones(64) / 64, 'same')
    return [dict(name='motor', what='the hoist motor', kind='continuous', samples=motor, gain=.8 * g, **{'from': ['speed']}),
            dict(name='chain', what='the chain over the sheave', kind='continuous', samples=chain, gain=.5 * g),
            dict(name='wind', what='wind in the jib', kind='continuous', samples=wind, gain=1.0 * g)]


def fresh(tracks=None, **kw):
    out = tmp / 'out'
    if out.exists():
        shutil.rmtree(out)
    meta = sc.deliver(out, tracks or crane(), picture=PIC, inputs=tmp / 'none.json', **kw)
    return out, meta


def check(out):
    return sc.check(out, frames=FRAMES)


def said(rep, text, where='findings'):
    return any(text in line for line in rep[where])


def rewrite(out, change):
    meta = json.loads((out / 'SOUND.json').read_text())
    change(meta)
    (out / 'SOUND.json').write_text(json.dumps(meta))


print('--- the sum')
out, meta = fresh()
rep = check(out)
true('what deliver writes passes: every sample the same', rep['ok'] and rep['sum']['ok'] and rep['sum']['differ'] == 0 and not rep['failures'], rep['failures'])
true('SOUND.json has the agreed shape', meta['version'] == 1 and meta['program'] == 'sound.py' and meta['limiter'] is None
     and [sorted(t) for t in meta['tracks']][0] == ['file', 'from', 'gain', 'kind', 'name', 'peak_db', 'what'] and meta['tracks'][0]['file'] == 'stems/01_motor.wav')
true('nothing to say about three honest tracks', not rep['findings'], rep['findings'])
q, _ = sc.read_wav(out / 'ambience.wav')
q = q.copy()
q[100000, 1] += 1
sc.write_ints(out / 'ambience.wav', q)
rep = check(out)
true('one sample one step off is found, with its place', not rep['ok'] and rep['sum']['differ'] == 1 and abs(rep['sum']['first_at_s'] - 100000 / 48000) < 1e-4
     and said(rep, 'is not the sum of the tracks', 'failures'), rep['failures'])
out, _ = fresh()
rewrite(out, lambda m: m['tracks'][1].update(gain=.6))
true('another gain than the one used is found', said(check(out), 'is not the sum of the tracks', 'failures'))
out, _ = fresh()
tracks = crane()
floats = sum(t['gain'] * sc.stereo(np.asarray(t['samples'])) for t in tracks)
sc.save(out / 'ambience.wav', floats)                    # mixed before the tracks were rounded: not the same samples
rep = check(out)
true('a mix made before the tracks were rounded is not the sum', rep['sum']['differ'] > 1000 and rep['sum']['worst_steps'] <= 4 and not rep['ok'], rep['sum'])

print('--- the limiter')
try:
    fresh(crane(4.0))
    true('a sum that leaves 16 bit is an error, not a clipped file', False)
except ValueError as e:
    true('a sum that leaves 16 bit is an error, not a clipped file', 'leaves 16 bit' in str(e), e)
out, meta = fresh(crane(4.0), limiter=dict(ceiling_db=-3, release_s=.12))
rep = check(out)
q, _ = sc.read_wav(out / 'ambience.wav')
true('through the declared limiter the sum is the mix', rep['ok'] and rep['sum']['ok'] and rep['sum']['limiter']['name'] == 'follower', rep['failures'])
true('the limited mix stays at its ceiling', np.abs(q.astype(int)).max() <= round(sc.steps(-3)) and np.abs(q.astype(int)).max() > 20000, np.abs(q.astype(int)).max())
rewrite(out, lambda m: m.update(limiter=None))
rep = check(out)
true('the same mix without the declaration fails', not rep['ok'] and said(rep, 'leaves 16 bit', 'failures'), rep['failures'])
rewrite(out, lambda m: m.update(limiter=dict(name='soft knee', ceiling=20000, release_s=.1)))
rep = check(out)
true('a limiter the check does not know cannot pass', not rep['ok'] and said(rep, 'cannot build again', 'failures') and rep['sum']['checked'] is False, rep['failures'])
x = np.random.default_rng(5).standard_normal((3000, 2)) * 20000
env, e, a = [], 0.0, math.exp(-1 / (48000 * .01))
for l, r in np.abs(x).tolist():                          # the rule as CHANGES.md writes it
    e = max(l, r, e * a)
    env.append(e)
ref = x * np.minimum(1.0, 15000 / np.array(env))[:, None]
true('limit() is the rule as written', np.abs(sc.limit(x, 15000, .01) - ref).max() < 1e-9 and np.abs(ref).max() <= 15000 + 1e-9)

print('--- the mix again at another level, from the stored tracks')
out, meta = fresh()
before = sc.payload(out)
q, _ = sc.read_wav(out / 'ambience.wav')
true('mix_again at 0 dB gives the samples of the mix', np.array_equal(sc.mix_again(out), q))
low = sc.mix_again(out, -3.0, tmp / 'lower.wav')
want = np.rint(sum(t['gain'] * sc.stereo(sc.read_wav(out / t['file'])[0]) for t in meta['tracks']) * 10 ** (-3 / 20))
true('at -3 dB: the sum of the stored tracks times the gain, rounded once', np.array_equal(low, want) and np.array_equal(sc.read_wav(tmp / 'lower.wav')[0], low)
     and low.dtype == np.dtype('<i2'))
m0, m1 = sc.measure(q / sc.FULL), sc.measure(low / sc.FULL)
true('measure() reads it 3 dB lower: loudness, peak and true peak', abs(m0['lufs'] - m1['lufs'] - 3) < .01 and abs(m0['true_peak_db'] - m1['true_peak_db'] - 3) < .02
     and abs(m0['peak_db'] - m1['peak_db'] - 3) < .02 and m0['true_peak_db'] >= m0['peak_db'], (m0, m1))
true('measure() of silence and of nothing has no numbers', sc.measure(np.zeros((48000, 2))) == dict(peak_db=None, true_peak_db=None, lufs=None, lra=None)
     and sc.measure(np.zeros((0, 2)))['lufs'] is None)
true('measure() takes one channel too', abs(sc.measure(.1 * np.sin(2 * np.pi * 1000 * T))['lufs'] - (-23.0 + 0.0)) < .1,
     sc.measure(.1 * np.sin(2 * np.pi * 1000 * T)))
true('nothing in the folder was touched', sc.payload(out) == before)
flat = tmp / 'flat'
flat.mkdir()
for f in [out / 'SOUND.json'] + sorted((out / 'stems').glob('*.wav')):
    shutil.copyfile(f, flat / f.name)
true('the same from a folder with the tracks beside SOUND.json', np.array_equal(sc.mix_again(flat, -3.0), low))
out, _ = fresh(crane(4.0), limiter=dict(ceiling_db=-3, release_s=.12))
true('through the declared limiter the mix comes again too', np.array_equal(sc.mix_again(out), sc.read_wav(out / 'ambience.wav')[0]))
for what, change, word in (('a level that leaves 16 bit', None, 'leaves 16 bit'), ('an unknown limiter', lambda m: m.update(limiter=dict(name='soft knee', ceiling=9, release_s=1)), 'cannot be built again'),
                           ('a track that is gone', lambda m: m.update(limiter=None) or m['tracks'][0].update(file='stems/09_gone.wav'), '09_gone.wav')):
    try:
        if change:
            rewrite(out, change)
        sc.mix_again(out, 12.0 if change is None else 0.0)
        true('mix_again refuses ' + what, False)
    except ValueError as e:
        true('mix_again refuses ' + what, word in str(e), e)

print('--- what makes it unusable')
out, _ = fresh()
(out / 'stems' / '02_chain.wav').unlink()
rep = check(out)
true('a listed track that is missing', not rep['ok'] and said(rep, 'stems/02_chain.wav is missing', 'failures') and 'sum' not in rep, rep['failures'])
out, _ = fresh()
sc.save(out / 'stems' / '03_wind.wav', noise(3)[:-2000])
true('a track of another length', said(check(out), 'as long as the mix', 'failures'))
out, _ = fresh()
(out / 'SOUND.json').unlink()
true('no SOUND.json', said(check(out), 'no SOUND.json', 'failures'))
out, _ = fresh()
sc.save(out / 'ambience.wav', noise(9)[:, None])
true('a mix with one channel', said(check(out), '1 channels', 'failures'))
out, _ = fresh()
raw = (out / 'ambience.wav').read_bytes()
(out / 'ambience.wav').write_bytes(raw[:len(raw) // 2])
true('a mix cut short behind its header', not check(out)['ok'], check(out)['failures'])

print('--- what is reported about the tracks')
tracks = crane()
tracks += [dict(name='nothing', what='a track with no sound', kind='continuous', samples=np.zeros(N)),
           dict(name='whisper', what='far too quiet', kind='continuous', samples=noise(11, .15), gain=.00002),
           dict(name='chain again', what='the chain, halved', kind='continuous', samples=np.asarray(tracks[1]['samples']) * .5),
           dict(name='chain turned', what='the chain, turned over and late', kind='continuous', samples=-np.roll(np.asarray(tracks[1]['samples']), 240, axis=0)),
           dict(name='loop', what='two seconds of shingle, three times', kind='continuous', samples=np.tile(noise(12, .05)[:96000], 3)),
           dict(name='belt', what='a belt that slaps once a turn', kind='continuous', samples=np.tile(noise(13, .05)[:48000], 6), period_s=1.0),
           dict(name='one side', what='a mono file', kind='continuous', samples=noise(14, .02))]
out, _ = fresh(tracks)
sc.save(out / 'stems' / '99_left_over.wav', noise(15))
rep = check(out)
by = {t['name']: t for t in rep['tracks']}
true('the sum still holds with ten tracks', rep['ok'] and rep['sum']['ok'], rep['failures'])
true('a silent track is said', by['nothing']['silent'] and said(rep, 'track nothing is silent'))
true('a track nobody can hear is said, with how far under', not by['whisper']['heard'] and by['whisper']['loudest']['under_mix_db'] > 60 and said(rep, 'nobody can hear track whisper'))
true('a halved copy is said', said(rep, 'track chain again is the same sound as track chain (alike 1.00)'), rep['copies'])
turned = [c for c in rep['copies'] if c['b'] == 'chain turned' and c['a'] == 'chain']
true('a copy turned over and 5 ms late is said', bool(turned) and turned[0]['alike'] < -.95 and abs(abs(turned[0]['lag_ms']) - 5.0) < .2, rep['copies'])
true('a loop is said, with its lag', by['loop']['repeat']['loop'] and abs(by['loop']['repeat']['lag_s'] - 2.0) < .001 and said(rep, 'track loop comes again after 2.000 s'))
true('a hum is no loop, noise is no loop', not by['motor']['repeat']['loop'] and not by['wind']['repeat']['loop'], (by['motor']['repeat'], by['wind']['repeat']))
true('a declared period is no loop', not by['belt']['repeat']['loop'] and not said(rep, 'track belt comes again'), by['belt']['repeat'])
true('a file that is not in the list is said', said(rep, 'stems/99_left_over.wav is not in SOUND.json'))
true('counts: ten tracks, eight heard, one with a named cause', rep['counts']['tracks'] == 10 and rep['counts']['heard'] == 8 and rep['counts']['without_a_named_cause'] == 9, rep['counts'])
rewrite(out, lambda m: m['tracks'][0].update(peak_db=-1.0))
true('a peak that SOUND.json states wrongly is said', said(check(out), 'says the peak of track motor is -1.0 dB'))

print('--- targets')
out, _ = fresh()
rep = sc.check(out, frames=FRAMES, targets=dict(lufs=-16, lufs_tol=1, peak_db=-30, lra=[10, 20], tracks_min=12))
true('every missed target is a sentence and a row', rep['ok'] and len(rep['targets']) == 4 and not any(r['ok'] for r in rep['targets'].values())
     and said(rep, 'LUFS; the target is -16 within 1') and said(rep, 'the target is -30 or under') and said(rep, 'the target is 10 to 20')
     and said(rep, '3 tracks can be heard; the target is 12 or more'), rep['findings'])
m = rep['mix']
rep = sc.check(out, frames=FRAMES, targets=dict(lufs=m['lufs'], peak_db=m['true_peak_db'], lra=[0, 20], tracks_min=3))
true('targets that are met say nothing', not rep['findings'] and all(r['ok'] for r in rep['targets'].values()), rep['findings'])

print('--- two runs of a program, and the receipts')
PROGRAM = '''
import json, os, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, %r)
import soundcheck
n = %d
t = np.arange(n) / 48000
seed = %s
tracks = [dict(name='motor', what='the hoist motor', kind='continuous', samples=.2 * np.sin(2 * np.pi * 97 * t)),
          dict(name='chain', what='the chain', kind='continuous', samples=np.random.default_rng(seed).standard_normal(n) * .05, gain=.5)]
%s
soundcheck.deliver('out', tracks)
'''
work = tmp / 'work'
(work / 'out').mkdir(parents=True)
(work / 'in').mkdir()
(work / 'in' / 'picture.json').write_text(json.dumps(dict(frames=FRAMES, targets=dict(tracks_min=5))))
(work / 'in' / 'inputs.json').write_text(json.dumps({'picture.json': 'abc'}))
py, tool = sys.executable, str(tree / 'kit' / 'soundcheck.py')
env = dict(os.environ, OPENBLAS_NUM_THREADS='1')


def run_twice(seed, extra=''):
    (work / 'out' / 'sound.py').write_text(PROGRAM % (str(tree / 'kit'), N, seed, extra))
    r = subprocess.run([py, tool, 'twice', 'out/sound.py'], cwd=work, env=env, capture_output=True, text=True)
    return r, json.loads((work / 'out' / 'check' / 'receipt.json').read_text())


sc.save(work / 'out' / 'stems' / '07_stale.wav', noise(20))
r, rec = run_twice('4')
true('a program with a fixed seed writes the same bytes twice', r.returncode == 0 and rec['ran'] and rec['repeatable'] and not rec['differ'], r.stdout + r.stderr)
true('the receipt names the mix, SOUND.json and the tracks of this run only', sorted(rec['files']) == ['SOUND.json', 'ambience.wav', 'stems/01_motor.wav', 'stems/02_chain.wav']
     and rec['files']['ambience.wav'] == sc.sha(work / 'out' / 'ambience.wav') and list(rec['program']) == ['sound.py'], rec)
true('SOUND.json carries the list of what was read', json.loads((work / 'out' / 'SOUND.json').read_text())['inputs'] == {'picture.json': 'abc'})
shutil.copyfile(work / 'out' / 'check' / 'receipt.json', work / 'gen_receipt.json')
r = subprocess.run([py, tool, 'out', '--receipt', 'gen_receipt.json', '--seal', 'check/receipt.json', '--json', 'check.json'], cwd=work, env=env, capture_output=True, text=True)
rep, seal = json.loads((work / 'check.json').read_text()), json.loads((work / 'check' / 'receipt.json').read_text())
true('the check from the command line: a report, a sealed receipt, exit 0', r.returncode == 0 and rep['ok'] and seal['ok'] and seal['check'] == sc.sha(work / 'check.json')
     and seal['files'] == rec['files'] and seal['gen_receipt'] == sc.sha(work / 'gen_receipt.json') and seal['inputs'] == sc.sha(work / 'in' / 'inputs.json'), r.stdout + r.stderr)
true('it took the length and the targets from the picture file', rep['format']['want_samples'] == N and rep['targets']['tracks_min']['got'] == 2 and 'cannot be used as it is: 0' in r.stdout, r.stdout)
q, _ = sc.read_wav(work / 'out' / 'stems' / '02_chain.wav')
q = q.copy()
q[5, 0] += 4                                             # at its gain of a half: two steps of the mix
sc.write_ints(work / 'out' / 'stems' / '02_chain.wav', q)
r = subprocess.run([py, tool, 'out', '--receipt', 'gen_receipt.json', '--seal', 'check/receipt.json', '--json', 'check.json'], cwd=work, env=env, capture_output=True, text=True)
rep = json.loads((work / 'check.json').read_text())
true('a track changed after the two runs: not the files that were written, and not the sum', r.returncode == 0 and not rep['ok']
     and said(rep, 'not the ones the two runs of the program wrote: stems/02_chain.wav', 'failures') and said(rep, 'is not the sum', 'failures'), rep['failures'])
r, rec = run_twice('int.from_bytes(os.urandom(4), "little")')
true('a program that draws from the clock or the system is caught', r.returncode == 0 and rec['ran'] and not rec['repeatable'] and 'stems/02_chain.wav' in rec['differ'] and 'ambience.wav' in rec['differ'], rec)
r, rec = run_twice('4', 'rng = np.random.default_rng(9)\nfor name in {"hook", "trolley", "cab", "jib", "ballast"}:\n'
                        '    tracks.append(dict(name=name, what=name, kind="continuous", samples=rng.standard_normal(n) * .02))')
true('a program that takes its order from a set is caught: each run orders it another way', rec['ran'] and not rec['repeatable'] and rec['differ'], rec)
r, rec = run_twice('4', 'raise SystemExit("no data")')
true('a program that fails leaves a receipt that says so', r.returncode == 0 and not rec['ran'] and not rec['repeatable'] and 'no data' in rec['error'], rec)
r, rec = run_twice('4', 'import atexit; atexit.register(lambda: os.symlink("/etc/hostname", "out/stems/09_link.wav"))')
true('a link among the tracks is refused', not rec['repeatable'] and 'not a plain file' in rec.get('error', ''), rec)

print('--- tracks that belong to a setting')


def weather(**kw):
    """The crane in two weathers: the motor always, hail on the cab roof only in hail, dust under the tracks only when dry."""
    hail = np.column_stack((noise(11, .04), noise(12, .04)))
    dust = np.convolve(noise(13, .2), np.ones(32) / 32, 'same')
    return [dict(crane()[0], line=dict(channel='speed', hz_per_unit=97.0, harmonics=2)),
            dict(dict(name='hail', what='hail on the cab roof', kind='continuous', samples=hail, gain=.7, when=dict(weather=['hail', 'storm'])), **kw),
            dict(name='dust', what='dust under the tracks', kind='continuous', samples=dust, gain=.9, when=dict(weather=['dry']))]


def stored(out, name):
    return sc.stereo(sc.read_wav(Path(out) / name)[0]).astype(float)


def row(rep, name):
    return next(t for t in rep['tracks'] if t['name'] == name)


plain_meta = fresh()[1]
plain_rep = sc.check(tmp / 'out', frames=FRAMES)
true('a sound without tags says nothing of settings: SOUND.json, the report and its tracks are as before', 'settings' not in plain_meta
     and not any('when' in t or 'line' in t for t in plain_meta['tracks']) and 'settings' not in plain_rep
     and not any('in_mix' in t or 'when' in t or 'line' in t for t in plain_rep['tracks']), plain_meta)
PIC.write_text(json.dumps(dict(frames=FRAMES, settings=dict(weather='dry', hour=14))))
out, meta = fresh(weather())
rep = sc.check(out, frames=FRAMES)
motor, hail, dust = (stored(out, 'stems/%s.wav' % n) for n in ('01_motor', '02_hail', '03_dust'))
dry, wet = np.rint(.8 * motor + .9 * dust), np.rint(.8 * motor + .7 * hail)
mixq = sc.read_wav(out / 'ambience.wav')[0]
true('the mix is for the values the film is made with: the motor and the dust, no hail; all three tracks are written', meta['settings'] == dict(weather='dry', hour=14)
     and np.array_equal(mixq, dry) and sorted(f.name for f in (out / 'stems').iterdir()) == ['01_motor.wav', '02_hail.wav', '03_dust.wav'], meta.get('settings'))
true('the check: usable, the mix is the sum of the tracks that belong', rep['ok'] and rep['sum']['ok'] and rep['sum']['differ'] == 0
     and rep['settings'] == dict(weather='dry', hour=14), (rep['failures'], rep.get('sum')))
true('the track that does not belong is measured and not judged: no sentence on it, not counted as heard', row(rep, 'hail')['in_mix'] is False
     and row(rep, 'hail')['when'] == dict(weather=['hail', 'storm']) and row(rep, 'dust')['in_mix'] is True and 'in_mix' not in row(rep, 'motor')
     and not said(rep, 'hail') and rep['counts']['tracks'] == 3 and rep['counts']['heard'] == 2, (rep['findings'], rep['counts']))
true('the pitch a track says it follows goes through to the list and the report', meta['tracks'][0]['line'] == dict(channel='speed', hz_per_unit=97.0, harmonics=2)
     and row(rep, 'motor')['line'] == meta['tracks'][0]['line'])
before = sc.sha(out / 'ambience.wav'), sc.sha(out / 'SOUND.json')
got = sc.mix_again(out, settings=dict(weather='hail'))
true('one call makes the mix for another weather from the stored tracks: the motor and the hail', np.array_equal(got, wet) and not np.array_equal(got, mixq)
     and np.array_equal(sc.mix_again(out), mixq) and np.array_equal(sc.mix_again(out, settings=dict(weather='storm')), wet))
true('a value no track is tagged for leaves what is always there; nothing in the folder is changed', np.array_equal(sc.mix_again(out, settings=dict(weather='snow')), np.rint(.8 * motor))
     and (sc.sha(out / 'ambience.wav'), sc.sha(out / 'SOUND.json')) == before)
half = sc.mix_again(out, -6.0, tmp / 'wet_low.wav', dict(weather='hail'))
true('at another level too, written where asked', np.array_equal(sc.read_wav(tmp / 'wet_low.wav')[0], half) and np.abs(half.astype(int) - np.rint(wet * 10 ** (-6 / 20))).max() <= 1)
true('a mute list leaves tracks out by name or by file, whatever their tags: without the dust the film\'s mix is the motor alone',
     np.array_equal(sc.mix_again(out, mute=['dust']), np.rint(.8 * motor)) and np.array_equal(sc.mix_again(out, settings=dict(weather='hail'), mute=['02_hail.wav']), np.rint(.8 * motor)))
new = sc.remix(out, tmp / 'wet', dict(weather='hail'))
rep2 = sc.check(tmp / 'wet', frames=FRAMES)
true('a folder for the other weather: the same tracks, its own mix and list, and the check holds for it', new['settings'] == dict(weather='hail', hour=14)
     and new['remix_of'] == before[1] and rep2['ok'] and rep2['sum']['ok'] and rep2['sum']['differ'] == 0 and row(rep2, 'hail')['in_mix'] is True
     and row(rep2, 'dust')['in_mix'] is False and np.array_equal(sc.read_wav(tmp / 'wet/ambience.wav')[0], wet)
     and all(sc.sha(tmp / 'wet' / t['file']) == sc.sha(out / t['file']) for t in meta['tracks']), (rep2['failures'], rep2.get('sum')))
q = sc.read_wav(tmp / 'wet/stems/03_dust.wav')[0].copy()
q[100] += 50
sc.write_ints(tmp / 'wet/stems/03_dust.wav', q)
rep3 = sc.check(tmp / 'wet', frames=FRAMES)
q = sc.read_wav(tmp / 'wet/stems/02_hail.wav')[0].copy()
q[100] += 50
sc.write_ints(tmp / 'wet/stems/02_hail.wav', q)
rep4 = sc.check(tmp / 'wet', frames=FRAMES)
true('the sum is over the tracks that belong: a changed track outside the mix does not break it, one inside does', rep3['ok'] and rep3['sum']['ok']
     and not rep4['ok'] and said(rep4, 'is not the sum', 'failures'), (rep3['failures'], rep4['failures']))
out, meta = fresh(weather(), settings=dict(weather='storm'))
true('a program may name the values itself', meta['settings'] == dict(weather='storm') and np.array_equal(sc.read_wav(out / 'ambience.wav')[0], wet))
PIC.write_text(json.dumps(dict(frames=FRAMES)))
out, meta = fresh(weather())
rep = sc.check(out, frames=FRAMES)
true('tags in a scene that has no settings: the tagged tracks are left out, the sum holds, and the check says so', meta['settings'] == {}
     and np.array_equal(sc.read_wav(out / 'ambience.wav')[0], np.rint(.8 * motor)) and rep['ok'] and rep['sum']['ok']
     and said(rep, "track hail is tagged for the setting 'weather', which this sound says nothing about") and said(rep, 'track dust is tagged'), rep['findings'])
out, meta = fresh(weather(when='hail'), settings=dict(weather='dry'))
rep = sc.check(out, frames=FRAMES)
true('a "when" that names no settings counts as always there, in the mix and in the check, and is said', rep['ok'] and rep['sum']['ok']
     and np.array_equal(sc.read_wav(out / 'ambience.wav')[0], np.rint(.8 * motor + .7 * hail + .9 * dust)) and said(rep, 'has a "when" that is no object'), rep['findings'])
try:
    fresh(weather()[1:], settings=dict(weather='snow'))
    err = None
except ValueError as e:
    err = str(e)
true('a mix that no track belongs to is an error, not silence', err is not None and 'no track belongs to the settings {"weather": "snow"}' in err, err)
true('belongs: every setting a track names has to have one of its values', sc.belongs(dict(when=dict(weather=['hail'], hour=[14, 15])), dict(weather='hail', hour=14))
     and not sc.belongs(dict(when=dict(weather=['hail'], hour=[14, 15])), dict(weather='hail', hour=9)) and sc.belongs(dict(when=dict(weather='hail')), dict(weather='hail'))
     and not sc.belongs(dict(when=dict(weather=['hail'])), None) and sc.belongs(dict(), None) and sc.belongs(dict(when={}), dict(weather='dry')))

print('FAILED: %s' % bad if bad else 'all ok')
sys.exit(1 if bad else 0)
