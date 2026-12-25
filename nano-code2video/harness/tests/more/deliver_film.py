# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film of many scenes: each of its three masters is measured after the encode and kept under the ceiling (config
master_peak in the film's config), the check of the finished film names a master that is over it, and the film's
last line names what the film and its scenes go without.

The fault as it happened: the mix of a film peaked at -0.2 dBFS, its masters came back from the encoder over full
scale, the read-back said 0.0 dBFS; and a scene had lost a caption, which the film never heard of. The same film is
made here small (film.make_cut for real, the static ffmpeg, the real check of finished films).

    python deliver_film.py TREE        exit 0 = pass
"""
from _film import *

import deliver
import evidence
import masterpeak as mp

said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))      # noqa: E731
OFF_KEYS = {'rc', 'seconds', 'mb', 'error', 'check', 'sha256'}
MIXED, QUIET = ['film_1080.mp4', 'film_4k.mp4'], 'film_1080_no_music.mp4'


def notes(frames):
    """Struck notes, clipped a little, at full scale: music that the encoder gives back louder than it got it."""
    k = np.arange(frames * 2000) / 48000.0
    env = np.exp(-((k * 4) % 1.0) * 6)
    x = np.clip(2.5 * env * (np.sin(2 * np.pi * 220 * k) + .6 * np.sin(2 * np.pi * 1760 * k + 1) + .4 * np.sin(2 * np.pi * 5273 * k)), -1, 1)
    return np.stack([x, x], axis=1) * (32000.0 / np.abs(x).max())


def last_line(scenes=()):
    out = []
    assert deliver.last(0, lambda *a: out.append(' '.join(str(x) for x in a)), where=film, scenes=scenes, what='film') == 0
    return out


def mode(value):
    """The film's config says how its masters are treated (the film driver reads it at its start, the check of the
    finished film from the file)."""
    cfg = json.loads((run / 'config.json').read_text())
    cfg.update(master_peak=value, master_peak_most_db=12)      # (room to lower: the bound has its own test, deliver_encodes)
    write(run / 'config.json', cfg)
    f.CFG.update(master_peak=value, master_peak_most_db=12)


def cut():
    said.clear()
    res, _ = f.make_cut(show, sc)
    assert set(res['files']) == set(MIXED + [QUIET]) and res['encode_failed'] == [] and res['sound']['music'], res
    assert res.get('qc') and res['qc']['report'], res.get('qc')
    return res, json.loads(Path(res['qc']['report']).read_text())


song = root / 'song.wav'
master.save_wav(song, np.rint(notes(100)))
f, show, sc = film_run([[24, 24], [24]], cfg=dict(music=str(song)))
f.log, f.KIT = note, tree / 'kit'                  # the film driver's own check of the cut, with the kit of this tree
film = run / 'film'
scenes = [f.POOL / n for n in f.CFG['scene_runs']]

# ---------------------------------------------------------------- 1. off: as before, and the fault is in the masters
res, q = cut()
assert all(set(res['files'][n]) == OFF_KEYS and res['files'][n]['rc'] == 0 for n in res['files']), res['files']
assert not (film / 'delivery.json').exists() and not [x for x in said if x.startswith(('delivery', 'THIS'))] and last_line(scenes) == []
mix = master.read_wav(film / 'mix.wav')
assert abs(mp.db(float(np.abs(mix).max()) / 32768.0) + 0.21) < 0.02
for n in MIXED:
    m = mp.measure(film / n, ff)
    assert res['files'][n]['check']['peak_db'] == 0.0 and m['sample_peak_db'] > 0.0 and m['true_peak_db'] > 0.0, (n, res['files'][n]['check'], m)
print('the fault: mix at -0.21 dBFS; %s read back as %.1f dBFS; measured: sample peak %+.2f dBFS, true peak %+.2f dBTP, %s LUFS' % (
    n, res['files'][n]['check']['peak_db'], m['sample_peak_db'], m['true_peak_db'], m['lufs']), flush=True)
assert 'ceiling_dbtp' not in q['thresholds'] and not [x for x in q['findings'] if x['kind'] == 'sound_true_peak']
assert all('true_peak_dbtp' not in (x.get('sound') or {}) for x in q['masters']), q['masters']

# ---------------------------------------------------------------- 2. report: every size is measured; the two that are over are named
mode('report')
res, q = cut()
for n in res['files']:
    v = res['files'][n]
    assert v['rc'] == 0 and set(v) == OFF_KEYS | {'peak'} and v['sha256'] == evidence.digest(film / n) and v['peak']['over'] is (n in MIXED), (n, v)
r = deliver.read(film)
assert sorted(r['lacks']) == ['master ' + n for n in MIXED] and sorted(r['masters']) == sorted(res['files']) and 'scenes' not in r, r['lacks']
assert np.array_equal(master.read_wav(film / 'mix.wav'), mix), 'report changes no file'
line = last_line(scenes)
assert len(line) == 1 and line[0].startswith('THIS FILM LACKS 2 THINGS IT WAS ASKED TO CARRY: (1) film_1080.mp4 is over the ceiling') and '(2) film_4k.mp4' in line[0], line
# the check of the finished film: the ceiling is the film's own, and each master over it is a finding of its own kind
assert q['thresholds']['ceiling_dbtp'] == -1.0
tp = {x['master']: x for x in q['findings'] if x['kind'] == 'sound_true_peak'}
assert sorted(tp) == MIXED, sorted(tp)
for x in q['masters']:
    assert abs(x['sound']['true_peak_dbtp'] - res['files'][x['file']]['peak']['true_peak_db']) <= 0.02, (x['file'], x['sound'], res['files'][x['file']]['peak'])
assert abs(tp['film_4k.mp4']['measure']['over_db'] - (res['files']['film_4k.mp4']['peak']['true_peak_db'] + 1.0)) <= 0.02
assert ', true peak ' in (Path(res['qc']['report']).parent / 'qc.md').read_text()
print('report:', line[0][:230], flush=True)
# a scene of this film lost a caption (its own record says so), and its own clip was over the ceiling too: the film's
# last line names the caption; the clip is the scene's matter (the film is cut from the scene's frames, not its clip)
deliver.lack('graphics S2', 'shot S2 goes out without the graphics it was asked to carry ("which mast carries the lamp")',
             'the graphics were not printed: exit 1 after 8.5 s: the shot has no camera the spec can follow', where=scenes[0] / 'film', shot='S2', task='gfxp_S2')
deliver.lack('master film_4k.mp4', 'film_4k.mp4 is over the ceiling', 'not repaired', where=scenes[0] / 'film', master=True)
line = last_line(scenes)
assert len(line) == 1 and line[0].startswith('THIS FILM LACKS 3 THINGS') and '(3) scene A: shot S2 goes out without the graphics it was asked to carry' in line[0], line
assert 'no camera the spec can follow' in line[0] and 'scene A: film_4k' not in line[0] and str(film / 'delivery.json') in line[0]
theirs = deliver.read(film)['scenes']
assert list(theirs) == ['A'] and len(theirs['A']) == 1 and theirs['A'][0].startswith('shot S2 goes out without'), theirs
rep = module('report')
first = rep.delivery_lines(deliver.read(film))
assert first[0] == 'LACKS 3 THINGS IT WAS ASKED TO CARRY:' and first[3].startswith('  - scene A: shot S2 goes out') and len([x for x in first if x.startswith('master ')]) == 3, first
(run / 'report.json').write_text(json.dumps(dict(sessions=[], stages={}, delivery=deliver.read(film))))      # as report.py writes it
(root / 'runs.txt').write_text(run.name + '\n')      # ... and the report of the pool names them run by run
pr = subprocess.run([sys.executable, '-B', str(tree / 'poolreport.py'), str(root)], capture_output=True, text=True, timeout=120)
told = [x for x in pr.stdout.splitlines() if x.startswith('LACKS ')]
assert pr.returncode == 0 and len(told) == 3 and told[2].startswith('LACKS %s: scene A: shot S2 goes out without' % run.name), (pr.stdout[-1500:], pr.stderr[-1500:])
assert len(json.loads((root / 'pool_report.json').read_text())['runs'][0]['lacks']) == 3
(run / 'report.json').unlink()

# ---------------------------------------------------------------- 3. fix: every size ends under the ceiling
mode('fix')
res, q = cut()
for n in res['files']:
    v = res['files'][n]
    assert v['rc'] == 0 and v['peak']['over'] is False and v['peak']['true_peak_db'] <= -1.0 and v['sha256'] == evidence.digest(film / n), (n, v)
    assert v['check']['pairs'] == 72 * 2000 == pairs_in(film / n) and v['check']['frames'] == 72
    assert master.check(ff, film / n, 72, sound=True, size=[256, 144] if n == 'film_4k.mp4' else [1920, 1080], source_peak=32000.0)['ok'], n
big, small, quiet = (res['files'][n]['peak'] for n in ('film_4k.mp4', 'film_1080.mp4', QUIET))
assert 1 <= len(big['fixed']) <= 2 and all(x['picture']['copied'] and x['picture']['packets'] == 72 for x in big['fixed']), big
assert small['track']['gain_db'] <= big['track']['gain_db'] < -1.0 and big['track']['file'] == 'mix.wav', (big['track'], small['track'])
assert 'fixed' not in quiet and quiet['track'] == dict(file='ambience.wav', as_made_db=quiet['track']['as_made_db'], as_made_lufs=quiet['track']['as_made_lufs'], gain_db=0.0), quiet
# the mix on disk is the mix as it was made again (it was lowered only while the masters were encoded from it: plain
# gain, tests/more/deliver_master.py); the masters are lower by the number in the record
assert np.array_equal(master.read_wav(film / 'mix.wav'), mix) and small['track']['gain_db'] < 0
r = deliver.read(film)
LEVELS = ['level ' + n for n in MIXED]             # the two masters with music are quieter than the mix was made, and say so
assert sorted(r['lacks']) == LEVELS and sorted(r['masters']) == sorted(res['files']) and any('its sound is encoded again' in x for x in said), (r['lacks'], said)
assert all('quieter than its sound was made' in r['lacks'][k]['what'] and 'LUFS' in r['lacks'][k]['what'] for k in LEVELS), r['lacks']
assert not [x for x in q['findings'] if x['kind'] == 'sound_true_peak'] and q['thresholds']['ceiling_dbtp'] == -1.0
line = last_line(scenes)                             # the masters are in order now; the scene's lost caption is still said
assert len(line) == 1 and line[0].startswith('THIS FILM LACKS 3 THINGS IT WAS ASKED TO CARRY: (1) film_1080.mp4 is ') and '(3) scene A: shot S2 goes out' in line[0], line
print('fix: 4k %s after %d repair(s), 1080 %s, no music %s; mix at %s dB' % (big['true_peak_db'], len(big['fixed']), small['true_peak_db'], quiet['true_peak_db'],
                                                                           small['track']['gain_db']), flush=True)
# cut again (a restart of the stage, or tools/recut.py): the mix is made anew and fitted anew, the record is replaced
res2, _ = cut()
assert all(res2['files'][n]['peak']['over'] is False for n in res2['files']) and res2['files']['film_4k.mp4']['peak']['track'] == big['track'], res2['files']
assert sorted(deliver.read(film)['lacks']) == LEVELS and sorted(deliver.read(film)['masters']) == sorted(res2['files'])
# the scene is made good (a later start of it printed the caption): the film says nothing more of it, in the line and in the record
deliver.have('graphics S2', where=scenes[0] / 'film')
line = last_line(scenes)
assert len(line) == 1 and 'LACKS 2 THINGS' in line[0] and 'scene A' not in line[0] and deliver.read(film)['scenes'] == {}, line
assert rep.delivery_lines(deliver.read(film))[3].startswith('master '), rep.delivery_lines(deliver.read(film))
print('deliver_film ok: off as before; report names two of three masters and the check of the film names them too; fix leaves all three under the ceiling; '
      'the film\'s last line names its scene\'s lost caption')
