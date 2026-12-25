# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A workbench with two small impacts. The recordings here are numerical test vectors in WAV containers.
Check the licence boundary, the controlled substitution and the existing election and publication path.
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(tree), str(tree / 'kit'), str(Path(__file__).resolve().parent)]
import soundcheck as sc
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import soundlane
from kit import foley
from _sound import flip, prompt, rd, scene, sha, tasks


def refuses(word, fn, *args):
    try:
        fn(*args)
    except ValueError as e:
        assert word in str(e), e
    else:
        raise AssertionError('missing refusal: ' + word)


work = tempfile.TemporaryDirectory()
root = Path(work.name)
for value in (True, 'off', 0, [], 'relative/path'):
    lane = soundlane.Sound(dict(CFG=dict(sound='follow', sound_library=value), RUN=root, Refused=ValueError))
    refuses('sound_library requires', lane.start)
pack = root / 'takes'
manifest = pack / 'MANIFEST.json'
clip = pack / 'files/click.wav'
samples = np.random.default_rng(33).integers(-5000, 5000, (2400, 1))
sc.write_ints(clip, samples)
sc.write_ints(clip.with_name('unused.wav'), -samples)
row = dict(id='click_1', what='a dry impact on a workbench', file='files/click.wav',
           source_url='https://example.invalid/effects', verified='test only', licence='CC0',
           licence_quote='This numerical fixture stands in for a grant.', kind='sound', sha256=sha(clip),
           credit='bank fixture', bytes=clip.stat().st_size)
row['class'] = 'CC0'


def admit(*rows):
    manifest.write_text(json.dumps(dict(pack='test', items=rows)))
    return foley.catalogue(pack, 1 << 20)


for change, word in (({'class': 'CC-BY'}, 'only CC0'), (dict(kind='related'), 'only CC0'), (dict(recheck='unclear'), 're-checked'),
                     (dict(licence_quote=''), 'licence_quote'), (dict(file='../stray.wav'), 'relative WAV'), (dict(verified=' '), 'verified')):
    refuses(word, admit, dict(row, **change))
stereo = clip.with_name('stereo.wav')
sc.write_ints(stereo, sc.stereo(samples))
refuses('mono PCM', admit, dict(row, file='files/stereo.wav', bytes=stereo.stat().st_size, sha256=sha(stereo)))
refuses('two ids', admit, row, dict(row, id='other'))
refuses('used twice', admit, row, row)
duplicate = clip.with_name('longer.wav')
duplicate.write_bytes(clip.read_bytes() + bytes(16))
refuses('same PCM', admit, row, dict(row, id='longer', file='files/longer.wav', sha256=sha(duplicate), bytes=duplicate.stat().st_size))
index = admit(row)
refuses('smaller pack', foley.catalogue, pack, 1)
flip(clip)
refuses('content differs', admit, row)
refuses('recording changed', foley.freeze, pack, root / 'bad', index['sha256'])
flip(clip)
print('missing evidence, recheck, duplicate, traversal, excess bytes and changed recording refused')

pic = dict(pairs=48000, seconds=1, window_ms=20)
events = [dict(t=.25, kind='click', id='A'), dict(t=.75, kind='click', id='B')]
stem = root / 'control.wav'
q = np.zeros((48000, 2), int)
q[12000:12600] = samples[:600] * [1, 2]
q[36000:36600] = samples[:600] * [2, 1]
sc.write_ints(stem, q)
items = {row['id']: (row, clip)}


def trial(ids):
    track = {'kind': 'events', 'name': 'taps', 'from': ['click'], 'foley': ids, 'file': stem.name}
    return foley.replace(stem, track, events, pic, items, {}), track


refuses('unknown', trial, ['from_ref', None])
refuses('repeated', trial, ['click_1'] * 2)
refuses('one foley id', trial, ['click_1'])
assert trial([None, None])[0] is None and np.array_equal(sc.read_wav(stem)[0], q)
events[1]['t'] = .99
refuses('does not fit', trial, [None, 'click_1'])
events[1]['t'] = .75
pair, t = trial([None, 'click_1'])
after, _ = sc.read_wav(stem)
assert np.array_equal(after[:36000], q[:36000]) and not np.array_equal(after, q)
assert t['foley'][0] is None and (t['foley'][1]['pair'], t['foley'][1]['event']) == (36000, 'B')
assert np.array_equal(after[36000:38400], np.rint(samples * t['foley'][1]['gains']))
assert pair['recording']['rms_db'] == pair['synthesis']['rms_db']
assert pair['synthesis']['attack_share'] == 1 and 0 < pair['recording']['attack_share'] < 1
assert pair['synthesis']['bands'] != pair['recording']['bands']
assert pair['synthesis']['matched'] == pair['recording']['matched'] == 1
late = foley.measure(np.roll(q, 2400, axis=0), [(36000, 48000)], 960, [12000, 36000])
assert late['matched'] == 0 and late['worst_ms'] is None
early = q.copy()
early[33600:36000] = samples * [2, 1]
assert foley.measure(early, [(36000, 48000)], 960, [12000, 36000])['matched'] == 0
inactive = dict(tracks=[dict(t, when=dict(room=['a']))], settings=dict(room='b'), foley=dict(comparisons=[pair]))
assert foley.lines(inactive, 20) == []
print('one event unchanged, one placed and matched by channel, longer tail found', pair['recording'])

run = root / 'bench'
cfg = dict(mode='solo', look_pass=False, sound='follow', sound_library=str(pack), sound_judges=1)
res, log = scene(tree, run, cfg)
assert res['rc'] == 0, log[-3000:]
inp, out = run / 'soundlane/in', run / 'film/stems'
assert sha(inp / 'foley/files/click.wav') == row['sha256'] and not (inp / 'foley/files/unused.wav').exists()
assert rd(inp / 'picture.json')['foley'] == index and rd(inp / 'inputs.json')['foley/MANIFEST.json'] == sha(manifest)
assert 'Recorded effects are optional' in prompt(run, 'sndf_a') and 'No recorded or downloaded' not in prompt(run, 'sndf_a')
meta, report = rd(out / 'SOUND.json'), rd(out / 'check.json')
assert meta['foley']['sources'] == {'click_1': row}
hit, = [t for t in meta['tracks'] if 'foley' in t]
assert hit['foley'][0]['pair'] == 4000 and hit['foley'][1] is None
assert report['ok'] and report['sum']['ok'] and report['events']['tracks']['hit']['kinds']['hit']['matched'] == 2
assert np.array_equal(sc.mix_again(out), sc.read_wav(run / 'film/sound.wav')[0])
sentence, = report['foley']
assert 'matched channel energies' in sentence and sentence in prompt(run, 'sndj1_0') and 'click_1' not in prompt(run, 'sndj1_0')
assert rd(run / 'stage/7-film.json')['sound_follow']['files']['SOUND.json'] == sha(out / 'SOUND.json')
bad = root / 'unlisted'
sc.write_ints(bad / 'ambience.wav', q)
sc.write_ints(bad / 'stems/01_tap.wav', q)
sc.write_ints(bad / 'stems/02_extra.wav', q)
(bad / 'SOUND.json').write_text(json.dumps(dict(tracks=[dict(t, file='stems/01_tap.wav')])))
refuses('unlisted stem', foley.place, bad, inp, pic)

before = tasks(run)
pack.rename(root / 'removed')
res, log = scene(tree, run)
assert res['rc'] == 0 and tasks(run) == before, log[-3000:]
print('frozen one-shot, licence in the sealed stems, paired judge evidence, master sum and restart ok')
