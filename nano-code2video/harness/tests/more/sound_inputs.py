# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the sound made after the picture is made from, and how it is decided (soundlane.py), piece by piece and
without a scheduler: the events a contract keeps, the events on the scene's clock, the data and its pin, the stills
from a reel, the first close of the farm, the one decision and what is published.

    python sound_inputs.py TREE        exit 0 = pass
The example is a pinball table: a ball, flippers, bumpers.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
sys.path.insert(0, str(tree / 'kit'))
import lib  # noqa: E402
import soundcheck as sc  # noqa: E402
import soundlane  # noqa: E402
from _sound import end, rd, sha, true  # noqa: E402

FF = str(Path.home() / 'bin/ffmpeg')
root = Path(tempfile.mkdtemp(prefix='sound_inputs-'))
said = []


def lane(name, **cfg):
    """A lane of its own run folder, with what it reads of the scheduler."""
    run = root / name
    for d in ('hand', 'set', 'farm', 'stage', 'tasks'):
        (run / d).mkdir(parents=True)
    conf = dict(dict(sound='follow', sound_min=20, nolimit=False, review_passes=2, mode='team'), **cfg)
    ns = dict(CFG=conf, RUN=run, HAND=run / 'hand', SET=run / 'set', FARM=run / 'farm', FF=FF, log=lambda *a: said.append(' '.join(map(str, a))),
              read_json=lambda p: json.loads(Path(p).read_text()))
    return soundlane.Sound(ns), run


def jpg(path, tone=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FF, '-v', 'error', '-y', '-threads', '1', '-f', 'lavfi', '-i', 'testsrc=s=128x72,hue=h=%d' % (40 * tone), '-frames:v', '1', str(path)], check=True)


def size(path):
    """Width x height of a picture, as ffmpeg names it."""
    probe = subprocess.run([FF, '-hide_banner', '-i', str(path)], capture_output=True, text=True).stderr
    return next((w for w in probe.replace(',', ' ').split() if 'x' in w and w.replace('x', '').isdigit()), None)


print('--- the events a contract keeps')
S, run = lane('keep')
raw = [dict(id='S1', events=[dict(frame=40, what=' the ball hits a bumper ', kind='bumper', side=-0.5, strength=0.8, id='b1'),
                             dict(frame=0, what='before the shot'), dict(frame=97, what='after the shot'), 'a word', dict(frame=12, what=''),
                             dict(frame=50, what='a flipper', kind=7, side=3, strength=-1), dict(frame=True, what='no number')]),
       dict(id='S2', events='none'), dict(id='S3', events=[])]
con = dict(shots=[dict(id='S1', frames=96), dict(id='S2', frames=48), dict(id='S3', frames=24)])
S.keep_events(raw, con)
true('an event with a frame inside the shot and a text is kept, with kind, side, strength and id', con['shots'][0]['events'] == [
    dict(frame=40, what='the ball hits a bumper', id='b1', kind='bumper', side=-0.5, strength=0.8), dict(frame=50, what='a flipper')], con['shots'][0])
true('a shot that gave none has none; one that said [] says []', 'events' not in con['shots'][1] and con['shots'][2]['events'] == [], con['shots'])
con = dict(shots=[dict(id='S1', frames=96, events=[dict(frame=40, what='the ball hits a bumper', id='E7')])])
S.keep_events(raw, con)
true('where the pilots kept the list their way, kind, side and strength are added to their rows', con['shots'][0]['events'] == [
    dict(frame=40, what='the ball hits a bumper', id='E7', kind='bumper', side=-0.5, strength=0.8)], con['shots'][0])
off, _ = lane('keepoff', sound='ambience')
con = dict(shots=[dict(id='S1', frames=96)])
off.keep_events(raw, con)
true('with "ambience" the contract is left as it is', con == dict(shots=[dict(id='S1', frames=96)]) and not off.on() and S.on())

print('--- config that cannot be meant')
ok = dict(sound_min=20)
true('the defaults pass', soundlane.bad_config(ok) is None and soundlane.bad_config(dict(ok, sound_cands=3, sound_wait_min=0, sound_targets=dict(
    lufs=-16, lufs_tol=1, peak_db=-3, lra=[3, 8], tracks_min=12))) is None)
for bad, word in ((dict(sound_cands=0), 'sound_cands'), (dict(sound_cands=True), 'sound_cands'), (dict(sound_wait_min=float('nan')), 'sound_wait_min'),
                  (dict(sound_min=0), 'sound_min'), (dict(sound_targets=[1]), 'sound_targets may hold'), (dict(sound_targets=dict(lra=[8, 3])), 'lra'),
                  (dict(sound_targets=dict(lufs_tol=-1)), 'lufs_tol'), (dict(sound_targets=dict(peak_db=float('inf'))), 'peak_db')):
    true('refused: %s' % bad, word in (soundlane.bad_config(dict(ok, **bad)) or ''), soundlane.bad_config(dict(ok, **bad)))
true('the targets as the session is told them', soundlane.targets_text(dict(lufs=-16, lufs_tol=1, peak_db=-3, lra=[3, 8], tracks_min=12)).endswith(
    'integrated loudness -16 LUFS within 1; true peak -3 dB or under; loudness range 3 to 8 LU; 12 tracks or more that can be heard.')
    and soundlane.targets_text({}) == 'This scene sets no targets of its own.')

print('--- the events on the scene\'s clock')
S, run = lane('events')
shots = [dict(id='S1', frames=73, frames_before=0, dir=None), dict(id='S2', frames=96, frames_before=73, dir=str(run / 'lockS2'))]
con = dict(shots=[dict(id='S1', frames=73, events=[dict(frame=73, what='the ball drops', kind='drop', strength=0.4)]),
                  dict(id='S2', frames=96, events=[dict(frame=1, what='a bumper', kind='bumper', side=0.7, id='b1'), dict(frame=25, what='a bell')])])
dst = run / 'in1'
dst.mkdir()
got = S.events(dst, con, shots)
rows = [json.loads(x) for x in (dst / 'events.jsonl').read_text().splitlines()]
true('frame f of a shot with B frames before it is at (B + f - 1) / 24 s', [(r['t'], r['kind'], r['shot'], r['frame']) for r in rows] == [
    (3.0, 'drop', 'S1', 73), (round(73 / 24, 6), 'bumper', 'S2', 1), (round(97 / 24, 6), 'event', 'S2', 25)]
     and rows[1]['side'] == 0.7 and rows[1]['id'] == 'b1' and rows[0]['strength'] == 0.4, rows)
true('an event of the second shot starts on its first pair of samples', round(48000 * rows[1]['t']) == 146000)
true('what was found is said', got == dict(source='contract', count=3, kinds=dict(bumper=1, drop=1, event=1)), got)
(run / 'lockS2').mkdir()
(run / 'lockS2/contracts.json').write_text(json.dumps(dict(shots=[dict(id='S2', frames=96, events=[dict(frame=9, what='a bumper', kind='bumper')])])))
dst = run / 'in2'
dst.mkdir()
S.events(dst, con, shots)
rows = [json.loads(x) for x in (dst / 'events.jsonl').read_text().splitlines()]
true('events written into the handed contract after a version was made are not that version\'s: its own are used',
     [(r['shot'], r['frame']) for r in rows] == [('S1', 73), ('S2', 9)] and any('not the ones its elected version was made with' in x for x in said), rows)
dst = run / 'in3'
(dst / 'data').mkdir(parents=True)
(dst / 'data/events.jsonl').write_text('{"t": -0.02, "kind": "launch"}\n{"t": 1.25, "kind": "bumper", "side": -1, "until": 1.5}\nnot json\n')
bumpers = dict(shots=[dict(id='S1', frames=73, events=[dict(frame=5, what='a bumper', kind='bumper')]), dict(id='S2', frames=96)])
got = S.events(dst, bumpers, [dict(s, dir=None) for s in shots])
true('where the scene has data, the data\'s events are the ones: the contract names no kind the data does not have', got == dict(source='data', count=2, kinds=dict(bumper=1, launch=1))
     and (dst / 'events.jsonl').read_bytes() == (dst / 'data/events.jsonl').read_bytes(), got)
got = S.events(dst, con, shots)
lines = (dst / 'events.jsonl').read_text().splitlines()
true('what the picture shows and the data does not know stays: the contract\'s events of other kinds follow the data\'s rows, every row says where it is from, and that is said',
     got == dict(source='data and contract', count=3, kinds=dict(bumper=1, drop=1, launch=1), from_contract=1)
     and [json.loads(x) for x in lines[:2]] == [dict(t=-0.02, kind='launch', source='data'), dict(t=1.25, kind='bumper', side=-1, until=1.5, source='data')]
     and lines[2] == 'not json' and len(lines) == 4
     and json.loads(lines[3]) == dict(t=3.0, kind='drop', shot='S1', frame=73, what='the ball drops', strength=0.4, source='contract'), (got, lines))
dst = run / 'in4'
dst.mkdir()
got = S.events(dst, dict(shots=[dict(id='S1', frames=73), dict(id='S2', frames=96)]), [dict(s, dir=None) for s in shots])
true('a scene without events has an empty list, and that is said', got == dict(source='none', count=0, kinds={}) and (dst / 'events.jsonl').read_text() == '', got)

print('--- the data and its pin')


def data_at(base, seed=1):
    (base / 'data').mkdir(parents=True, exist_ok=True)
    np.savez(base / 'data/channels.npz', rate=np.float64(480), t0=np.float64(-0.125), c_ball=np.random.default_rng(seed).standard_normal((300, 3)))
    (base / 'data/events.jsonl').write_text('{"t": 0.5, "kind": "bumper"}\n')
    (base / 'data/META.json').write_text(json.dumps(dict(rate=480, t0=-0.125, program='simulate.py', provisional=False, channels=dict(ball=dict(shape=[300, 3])))))
    (base / 'simulate.py').write_text('# the table\n')
    return {n: sha(base / n) for n in ('data/channels.npz', 'data/events.jsonl', 'data/META.json', 'simulate.py')}


S, run = lane('data')
shots = [dict(id='S1', frames=24, frames_before=0, dir=str(run / 'lockS1')), dict(id='S2', frames=24, frames_before=24, dir=str(run / 'lockS2'))]
(run / 'lockS1').mkdir()
true('a scene without data', S.data(run / 'd0', shots) == dict(state='absent'))
pin = data_at(run / 'lockS2')
got = S.data(run / 'd1', shots)
true('data in the folder of an elected version, nothing pinned: taken, and said to be not pinned', got['state'] == 'not pinned' and got['where'] == 'S2'
     and got['program'] == 'simulate.py' and got['meta']['t0'] == -0.125 and {n: sha(run / 'd1' / n) for n in pin} == pin, got)
(run / 'data').mkdir()
(run / 'data/choice.json').write_text(json.dumps(dict(chosen='w3', pin=pin)))
true('the pin of RUN/data/choice.json: the same version is taken as pinned', S.pin() == pin and S.data(run / 'd2', shots)['state'] == 'pinned'
     and (run / 'd2/simulate.py').is_file())
(run / 'stage/2-build.json').write_text(json.dumps(dict(data=dict(pin=dict(pin, **{'data/channels.npz': 'f' * 64}), chosen='w1'))))
got = S.data(run / 'd3', shots)
true('the pin of the stage record comes first; another version than the pinned one is left out', S.pin()['data/channels.npz'] == 'f' * 64
     and got['state'] == 'rejected' and got['differs'] == ['data/channels.npz'] and not (run / 'd3').exists()
     and any('is not the version this scene chose' in x for x in said), got)
(run / 'stage/2-build.json').unlink()
(run / 'lockS2/simulate.py').unlink()
true('a version without its program is not the pinned one', S.data(run / 'd4', shots)['differs'] == ['simulate.py'])
S2, run2 = lane('dataset')
pin2 = data_at(run2 / 'set', seed=2)
(run2 / 'stage/1-solo.json').write_text(json.dumps(dict(data=dict(pin=pin2))))
got = S2.data(run2 / 'd', [dict(id='S1', frames=24, frames_before=0, dir=None)])
true('no version folder has it: the set\'s data, held against the solo stage\'s pin', got['state'] == 'pinned' and got['where'] == 'the set'
     and sha(run2 / 'd/data/channels.npz') == pin2['data/channels.npz'], got)
d = sc.read_data(run2 / 'd/data')
true('the check reads those channels on the scene\'s clock', d['rate'] == 480 and d['t0'] == -0.125 and d['channels']['ball'].shape == (300, 3))


def pane_at(base, fill=0.0):
    """A table of impacts beside the data (kit/soundgrain.py), and a file that is nothing the sound knows."""
    np.save(base / 'data/roof.npy', np.full((5, 3), fill, np.float32))
    (base / 'data/roof.json').write_text(json.dumps(dict(columns=['t', 'u', 'size'], rows=5, what='hail on the roof')))
    (base / 'data/notes.txt').write_text('beside the data\n')


ROOF = dict(name='roof', file='data/roof.npy', columns=['t', 'u', 'size'], rows=5, what='hail on the roof')
S3, run3 = lane('datatable')
pin3 = data_at(run3 / 'set', seed=3)
pane_at(run3 / 'set')
one = [dict(id='S1', frames=24, frames_before=0, dir=None)]
got = S3.data(run3 / 'd1', one)
true('the whole data folder goes to the sound, with its tables of impacts listed', got['state'] == 'not pinned' and got['tables'] == [ROOF]
     and got['files'] == ['data/META.json', 'data/channels.npz', 'data/events.jsonl', 'data/notes.txt', 'data/roof.json', 'data/roof.npy', 'simulate.py']
     and sha(run3 / 'd1/data/roof.npy') == sha(run3 / 'set/data/roof.npy'), got)
(run3 / 'stage/1-solo.json').write_text(json.dumps(dict(data=dict(pin=pin3))))
got = S3.data(run3 / 'd2', one)
true('a pin that does not name them: they lie beside the chosen version, are left out, and that is said', got['state'] == 'pinned' and 'tables' not in got
     and 'files' not in got and got['not_pinned'] == ['data/notes.txt', 'data/roof.json', 'data/roof.npy'] and not (run3 / 'd2/data/roof.npy').exists()
     and (run3 / 'd2/data/channels.npz').is_file() and any('its pin does not name' in x for x in said), got)
(run3 / 'stage/1-solo.json').write_text(json.dumps(dict(data=dict(pin=dict(pin3, **{n: sha(run3 / 'set' / n) for n in ('data/roof.npy', 'data/roof.json')})))))
got = S3.data(run3 / 'd3', one)
true('a pin that names them: they are of the chosen version', got['state'] == 'pinned' and got['tables'] == [ROOF] and got['not_pinned'] == ['data/notes.txt']
     and 'data/roof.npy' in got['files'] and 'data/notes.txt' not in got['files'], got)
pane_at(run3 / 'set', fill=1.0)
got = S3.data(run3 / 'd4', one)
true('... and another table than the pinned one is another version', got['state'] == 'rejected' and got['differs'] == ['data/roof.npy'] and not (run3 / 'd4').exists(), got)
true('as the author is told the tables', soundlane.tables_text([ROOF]) == '`roof` (`in/data/roof.npy`, 5 rows; columns t, u, size: hail on the roof)', soundlane.tables_text([ROOF]))

print('--- a large file of the chosen version')
most, soundlane.DATA_MOST = soundlane.DATA_MOST, 10000        # the limit of one file, small here so that the test needs no large one
try:
    for name, mb, pinned in (('large1', 0.02, True), ('large2', 0.011, True), ('large3', 0.02, False)):
        S4, run4 = lane(name, sim_data_mb=mb)
        pin4 = data_at(run4 / 'set', seed=4)
        np.save(run4 / 'set/data/roof.npy', np.zeros((1000, 3), np.float32))         # 12 kB: over the limit of one file
        if pinned:
            (run4 / 'stage/1-solo.json').write_text(json.dumps(dict(data=dict(pin=dict(pin4, **{'data/roof.npy': sha(run4 / 'set/data/roof.npy')})))))
        got = S4.data(run4 / 'd', one)
        if name == 'large1':
            true('a file of the pin that the data lane may hold goes to the sound, though it is over the limit of one file', got['state'] == 'pinned'
                 and 'too_large' not in got and sha(run4 / 'd/data/roof.npy') == sha(run4 / 'set/data/roof.npy'), got)
        else:
            true('%s: it is left out, and that is said' % ('a file over what the data lane may hold' if pinned else 'no pin: the limit of one file holds'),
                 got['state'] == ('pinned' if pinned else 'not pinned') and got['too_large'] == ['data/roof.npy'] and not (run4 / 'd/data/roof.npy').exists()
                 and (run4 / 'd/data/channels.npz').is_file() and any('oversized data files are left out' in x for x in said), got)
finally:
    soundlane.DATA_MOST = most

print('--- stills from a reel')
S, run = lane('stills')
lock = run / 'lock'
frames = [1, 13, 25, 37, 49, 61, 73, 85, 96]
for f in frames:
    jpg(lock / 'check/reel' / ('f%04d.jpg' % f), f)
jpg(lock / 'check/reel/part1.jpg', 3)
jpg(lock / 'check/reel/part2.jpg', 4)
jpg(lock / 'check/reel/sheet.jpg', 5)
jpg(lock / 'check/mid_small.jpg', 6)
(lock / 'check/strip.png').write_bytes((lock / 'check/mid_small.jpg').read_bytes())
names = ['reel/f%04d.jpg' % f for f in frames] + ['reel/part1.jpg', 'reel/part2.jpg', 'reel/sheet.jpg']
reel = dict(frames=frames, every=12, sha256={n: sha(lock / 'check' / n) for n in names},
            sheets={'sheet.jpg': dict(frames=frames), 'part1.jpg': dict(frames=frames[:5]), 'part2.jpg': dict(frames=frames[5:])})
(lock / 'check/reel.json').write_text(json.dumps(reel))
shot = dict(id='S2', frames=96, frames_before=73, dir=str(lock))
(run / 'a').mkdir()
got = S.stills(run / 'a', shot)
true('the reel\'s own sheets for sessions are taken as they are, with the frames and seconds they show', [g['file'] for g in got] == [
    'stills/S2_part1.jpg', 'stills/S2_part2.jpg'] and got[0]['frames'] == frames[:5] and got[1]['seconds'][0] == round((73 + 61 - 1) / 24, 3)
     and sha(run / 'a/stills/S2_part1.jpg') == reel['sha256']['reel/part1.jpg'], got)
jpg(lock / 'check/reel/part2.jpg', 9)                    # changed after the reel was recorded
(run / 'b').mkdir()
got = S.stills(run / 'b', shot)
true('a sheet that is not the one the reel recorded is left out', [g['file'] for g in got] == ['stills/S2_part1.jpg'], got)
(lock / 'check/reel.json').write_text(json.dumps(dict(reel, sheets={})))
jpg(lock / 'check/reel/f0037.jpg', 11)                   # one frame changed after the reel was recorded
(run / 'c').mkdir()
got = S.stills(run / 'c', shot)
true('a reel without sheets: one sheet of four frames for every two seconds, from the frames that are the recorded ones',
     [g['file'] for g in got] == ['stills/S2_sheet_01.jpg', 'stills/S2_sheet_02.jpg'] and got[0]['frames'] == [1, 13, 25, 25] and got[1]['frames'] == [49, 61, 73, 85]
     and got[0]['seconds'] == [round((73 + f - 1) / 24, 3) for f in got[0]['frames']] and not any(37 in g['frames'] for g in got), got)
true('a sheet is two by two pictures, 480 wide each', size(run / 'c/stills/S2_sheet_01.jpg') == '960x540', size(run / 'c/stills/S2_sheet_01.jpg'))
(lock / 'check/reel.json').unlink()
(run / 'd').mkdir()
got = S.stills(run / 'd', shot)
true('no reel: the lock\'s own stills, said to carry no frame numbers', [g['file'] for g in got] == ['stills/S2_strip.png', 'stills/S2_mid_small.jpg']
     and 'no frame numbers' in got[0]['what'], got)
(run / 'e').mkdir()
true('a shot without a version has no stills', S.stills(run / 'e', dict(shot, dir=None)) == [])

print('--- the first close of the farm, and the one decision')
S, run = lane('decide', sound_wait_min=10)
true('while the farm is open there is no moment the film stops waiting', S.cutoff() is None and S.closed_at() is None and S.in_time('sndf_a', 20))
(run / 'farm/closed').write_text('5000.0')
true('the first close is written down', S.closed() == 5000.0 and S.cutoff() == 5600.0)
(run / 'farm/closed').write_text('6800.0')              # the farm stage was entered again and closed a second time
S_again = soundlane.Sound(S.ns)                          # ... in a new process
true('a second close changes nothing, in a new process either', S_again.closed() == 5000.0 and S_again.cutoff() == 5600.0 and S.closed() == 5000.0)
true('a session that could not end before the film stops waiting is not started', not S.in_time('sndf_a', 20))
(run / 'tasks/sndfix_a.json').write_text('{}')
true('... but one that was started before a restart is gone on with', S.in_time('sndfix_a', 20))


def result(S, cand, n, usable=True, findings=0, ended=5100.0):
    r = dict(cand=cand, n=n, usable=usable, state='measured' if usable else 'no program', session='x', failures=[] if usable else ['no program'],
             findings=['f'] * findings, numbers={}, ended=ended, gen='/g', check='/c', check_sha='0', files={'ambience.wav': '0'})
    S.results[(cand, n)] = r


def decided(name, rows, **cfg):
    S, run = lane(name, **cfg)
    (run / 'farm/closed').write_text('5000.0')
    S.closed()
    for row in rows:
        result(S, *row)
    S.decide('test')
    return S, rd(run / 'soundlane/decision.json')


_, dec = decided('rank1', [('a', 1, True, 2), ('a', 2, True, 0), ('b', 1, True, 1)], sound_wait_min=10)
true('the usable take with the fewest findings is taken', (dec['take']['cand'], dec['take']['n']) == ('a', 2) and len(dec['attempts']) == 3, dec)
_, dec = decided('rank2', [('b', 1, True, 1), ('a', 1, True, 1), ('a', 2, True, 1)], sound_wait_min=10)
true('level: the repair before the first pass, then the earlier letter', (dec['take']['cand'], dec['take']['n']) == ('a', 2), dec['take'])
_, dec = decided('rank3', [('a', 1, True, 3), ('a', 2, False, 0)], sound_wait_min=10)
true('a repair that cannot be used leaves the first pass standing', (dec['take']['cand'], dec['take']['n']) == ('a', 1), dec['take'])
_, dec = decided('late', [('a', 1, True, 0, 5601.0), ('b', 1, False, 0, 5100.0)], sound_wait_min=10)
true('a take measured after the film stopped waiting is not taken, and the record says so', dec['take'] is None
     and dec['reason'] == 'a1: measured after the film had stopped waiting; b1: no program' and dec['cutoff'] == 5600.0, dec)
S, dec = decided('once', [('a', 1, True, 5)], sound_wait_min=10)
before = (S.home() / 'decision.json').read_bytes()
result(S, 'b', 1, True, 0)
S.decide('a better take came later')
true('a decision is written once: what comes later changes nothing', (S.home() / 'decision.json').read_bytes() == before and dec['take']['cand'] == 'a')
S, dec = decided('none', [], sound_wait_min=10)
true('nothing in time: no take, with the reason', dec['take'] is None and dec['reason'] == 'no sound session ended in time')

print('--- what is published is what was measured')
S, run = lane('publish')
work = run / 'gen'
(run / 'soundlane/in').mkdir(parents=True)
inp = run / 'soundlane/in'
(inp / 'picture.json').write_text(json.dumps(dict(frames=24, targets={})))
(inp / 'contracts.json').write_text('{}')
(run / 'hand/contracts.json').write_text('{}')
(inp / 'inputs.json').write_text(json.dumps({f.name: sha(f) for f in inp.iterdir()}))
t = np.arange(48000) / 48000
sc.deliver(work, [dict(name='ball', what='the ball on the table', kind='continuous', samples=.1 * np.sin(2 * np.pi * 300 * t))],
           picture=run / 'soundlane/in/picture.json', inputs=run / 'soundlane/in/inputs.json')
(work / 'sound.py').write_text('# the program\n')
(run / 'chk').mkdir()
(run / 'chk/check.json').write_text(json.dumps(dict(ok=True)))
files = sc.payload(work)
take = dict(cand='a', n=1, state='measured', usable=True, session='sndf_a', failures=[], findings=[], numbers={}, ended=1.0, gen=str(work),
            check=str(run / 'chk/check.json'), check_sha=sha(run / 'chk/check.json'), files=files, program={'sound.py': sha(work / 'sound.py')})
soundlane.write(run / 'soundlane/decision.json', dict(decided=2.0, why='test', first_close=None, cutoff=None, wait_min=20, take=take, reason=None, attempts=[], inputs=sha(inp / 'inputs.json')))
(run / 'sound').mkdir()
(run / 'sound/ambience.wav').write_bytes(b'an older sound')
note = S.publish(run / 'film', 25)
true('a sound made for another length is not cut in, and the older sound goes out of the way', note['state'] == 'silence'
     and note['reason'] == 'the sound was made for 24 frames, the film has 25' and not (run / 'sound').exists()
     and len(list((run / 'soundlane').glob('before-*/ambience.wav'))) == 1, note)
note = S.publish(run / 'film', 24)
true('the decided take goes to RUN/sound and film/stems, hashes computed again', note['state'] == 'published' and note['files'] == dict(files, **{'check.json': take['check_sha']})
     and all(sha(run / 'sound' / k) == v for k, v in note['files'].items()) and (run / 'sound/sound.py').is_file() and (run / 'sound/inputs.json').is_file()
     and sorted(p.name for p in (run / 'film/stems').iterdir()) == ['01_ball.wav', 'SOUND.json', 'ambience.wav', 'check.json'], note)
stamp = (run / 'sound/ambience.wav').stat().st_mtime_ns
note = S.publish(run / 'film', 24)
true('published again (a restart): the same files stay where they are', note['state'] == 'published' and (run / 'sound/ambience.wav').stat().st_mtime_ns == stamp
     and not list(run.glob('sound.new*')))
(run / 'chk/check.json').write_text(json.dumps(dict(ok=True, edited=True)))
(run / 'sound/SOUND.json').write_text('{}')
note = S.publish(run / 'film', 24)
true('a report changed after it was sealed: nothing is published, and what lay in RUN/sound is taken away', note['state'] == 'silence'
     and 'not the ones that were measured: check.json' in note['reason'] and not (run / 'sound').exists() and not (run / 'film/stems').exists(), note)

S, run = lane('named', sound_wait_min=10)
(run / 'farm/closed').write_text('5000.0')
S.closed()
for cand, findings, faults in (('a', 1, dict(events_unheard=2, hits_wrong_side=0, loops=0)), ('b', 2, dict(events_unheard=0, hits_wrong_side=3, loops=0)),
                               ('c', 5, dict(events_unheard=0, hits_wrong_side=0, loops=0))):
    result(S, cand, 1, True, findings)
    S.results[(cand, 1)]['numbers'] = dict(faults=faults)
S.decide('test')
dec = rd(run / 'soundlane/decision.json')
true('what a listener hears at once goes before the number of sentences: no event without its sound, no hit from the wrong side, though five findings',
     (dec['take']['cand'], dec['take']['n']) == ('c', 1) and dec['attempts'][0]['numbers']['faults']['events_unheard'] == 2
     and soundlane.rank(S.results[('a', 1)]) > soundlane.rank(S.results[('b', 1)]) > soundlane.rank(S.results[('c', 1)]), dec['take'])

print('--- a result that ended in time, and when its record arrived')
S, run = lane('grace', sound_wait_min=10)
(run / 'farm/closed').write_text('5000.0')
S.closed()
for cand, findings, ended, seen in (('a', 3, 5590.0, 5650.0),      # ended in time, its record arrived 50 s after the film stopped waiting
                                    ('b', 0, 5590.0, 5700.0),      # ... 100 s after: only a scheduler started again long after would see it
                                    ('c', 1, 5601.0, 5602.0)):     # ended a second late
    result(S, cand, 1, True, findings, ended)
    S.results[(cand, 1)]['seen'] = seen
S.decide('test')
dec = rd(run / 'soundlane/decision.json')
true('in time: the check ended before the film stopped waiting and its record arrived within the grace; a better one that came later is not taken',
     (dec['take']['cand'], dec['take']['n']) == ('a', 1) and dec['cutoff'] == 5600.0, dec['take'])
true('the grace is 90 s and never more than half the wait', S.grace() == 90 and lane('grace1', sound_wait_min=1)[0].grace() == 30
     and lane('grace0', sound_wait_min=0)[0].grace() == 0)
_, dec = decided('seenless', [('a', 1, True, 0, 5100.0)], sound_wait_min=10)
true('a result of the version before this rule (no stamp of its arrival) counts by its end alone', dec['take']['cand'] == 'a')

print('--- a start slot is tried, never waited for')
os.environ.pop('PILOT_STARTS', None)
S, run = lane('slot')
lib.C.RUN = run
with patch('time.time', return_value=7000.0):
    got = [lib.slot(), lib.slot()]
with patch('time.time', return_value=7000.8):
    got.append(lib.slot())
true('one start in a slot of time: a second try in the same slot is refused at once, the next slot is free', got == [True, False, True], got)
calls = []
with patch('time.time', return_value=7000.8):                        # that slot was taken just now
    r = S.hand_out('sndf_x', lambda: calls.append(lib.C.paced) or run)
true('a session and no slot: come again (WAIT), nothing was made', r is soundlane.WAIT and not calls and 'sndf_x' not in S.seats)
with patch('time.time', return_value=7002.0):
    r = S.hand_out('sndf_x', lambda: calls.append(lib.C.paced) or run)
true('with a slot it is made once, and submit() takes no second slot for this start only', r == run and calls == [True] and lib.C.paced is False
     and S.hand_out('sndf_x', None) == run)
with patch('time.time', return_value=7002.0):                        # ... and that one is taken now
    r = S.hand_out('sndgen_x1', lambda: calls.append(lib.C.paced) or run, session=False)
    (run / 'tasks/sndf_y.json').write_text('{}')
    r2 = S.hand_out('sndf_y', lambda: calls.append(lib.C.paced) or run)
true('a code task needs no slot; a session that is in the journal (a restart) is not held up by one', r == run and r2 == run and calls == [True, False, False], calls)


def no_home():
    raise lib.NoHome('none left')


with patch.object(lib, 'slot', lambda: True):
    true('no session home: said, None, and tried again at the next step', S.hand_out('sndf_z', no_home) is None and 'sndf_z' not in S.seats
         and lib.C.paced is False and any('no session home for sndf_z' in x for x in said))

print('--- a scene with settings, and recorded sound of the real thing')
block = dict(weather=dict(default='dry', values=['dry', 'hail']), hour=[14, 9], season='autumn')
true('the values a film is made with: the default of each setting', soundlane.setting_values(block) == dict(weather='dry', hour=14, season='autumn')
     and soundlane.setting_values(None) == {} and soundlane.setting_values([1]) == {})
true('as the author is told them', soundlane.settings_text(block) == '`weather` ("dry", "hail"; the film: "dry"); `hour` (14, 9; the film: 14); `season` (any value; the film: "autumn")',
     soundlane.settings_text(block))
ref = root / 'refpack'
(ref / 'sound').mkdir(parents=True)
sc.save(ref / 'sound/table.wav', .1 * np.sin(2 * np.pi * 440 * np.arange(4800) / 48000))
(ref / 'bell.wav').write_bytes((ref / 'sound/table.wav').read_bytes())
(ref / 'notes.txt').write_text('not a sound')
con = dict(shots=[dict(id='S1', frames=24, events=[dict(frame=3, what='a bumper', kind='bumper')])], settings=block)


def frozen(name, con, **more):
    """A lane whose inputs are frozen from this contract; returns it, its picture file and its author's text."""
    S, run = lane(name)
    S.ns.update(dict(scene=lambda team: '', timeline=lambda shots: ('S1: frames 1 to 24', 1.0),
                     role=lambda name, **kw: lib.fill((tree / 'roles' / name).read_text(), **kw)), **more)
    S.fx = dict(shots={})
    (run / 'hand/contracts.json').write_text(json.dumps(con))
    if more.get('REF'):
        data_at(run / 'set')
    if name == 'tables':
        pane_at(run / 'set')
    return S, rd(S.inputs() / 'picture.json'), S.text()


S, pic, text = frozen('settings', con, REF=ref)
inp = S.inputs()
true('the frozen inputs say which values this film has, and hold the recordings', pic['settings'] == dict(weather='dry', hour=14, season='autumn')
     and pic['recorded'] == ['ref/table.wav', 'ref/bell.wav'] and sha(inp / 'ref/table.wav') == sha(ref / 'sound/table.wav')
     and rd(inp / 'inputs.json')['ref/bell.wav'] == sha(ref / 'bell.wav') and pic['data']['state'] == 'not pinned', pic)
true('the author of such a scene is told to tag tracks, to say what a pitch follows, and of the recordings',
     '`weather` ("dry", "hail"; the film: "dry")' in text and '"when"' in text and '"line"' in text and 'recorded sound of the real thing' in text
     and 'SOUNDSET' not in text and 'SOUNDDATA' not in text and 'SOUNDREF' not in text and 'tables' not in pic['data'] and 'files' not in pic['data']
     and 'Very many small impacts' not in text and 'SOUNDTABLE' not in text, text[-3000:])
S4, pic4, text4 = frozen('tables', con, REF=ref)
true('a scene whose data has a table of impacts: listed in the picture file, frozen with the rest, and the author is told how to make sound of it',
     pic4['data']['tables'] == [ROOF] and 'data/roof.npy' in pic4['data']['files'] and '`roof` (`in/data/roof.npy`, 5 rows; columns t, u, size: hail on the roof)' in text4
     and 'soundgrain.impacts' in text4 and 'SOUNDTABLE' not in text4 and '@TABLES@' not in text4
     and rd(S4.inputs() / 'inputs.json')['data/roof.npy'] == sha(S4.inputs() / 'data/roof.npy'), pic4['data'])
S2, pic2, text2 = frozen('nosettings', dict(shots=con['shots']))
true('a scene without settings, data or recordings: no such key in its picture file, no such paragraph in its text', 'settings' not in pic2 and 'recorded' not in pic2
     and sorted(pic2) == sorted(k for k in pic if k not in ('settings', 'recorded')) and not any(w in text2 for w in ('"when"', '"line"', 'recorded sound of the real thing', 'SOUNDSET', 'SOUNDDATA', 'SOUNDREF', 'SOUNDTABLE', 'soundgrain'))
     and len(text2) < len(text), sorted(pic2))

print('--- judges: who is counted')
S, run = lane('panel', sound_judges=3, sound_wait_min=10, judge_min=1)
lib.C.RUN = run
ends, answers = {}, {}
S.question = lambda rnd, takes, order: 'the question'
S.pictures = lambda takes, order: [(run / 'x.png', 'C1_mix.png')]
S.done = lambda name: dict(end=ends[name]) if name in ends else None
rows = [dict(cand='a', n=1, findings=['f', 'g'], usable=True), dict(cand='b', n=1, findings=['f'], usable=True)]
seats = lambda res: {n: v['state'] for n, v in res['seats'].items()}
with patch.object(lib, 'judge', lambda name, *a, **kw: run), patch.object(lib, 'ballot', lambda name, *a: answers.get(name)):
    with patch.object(lib, 'slot', lambda: False):
        true('no start slot: the seats are asked at a later step', S.panel(1, rows) is None and not S.seats)
    with patch.object(lib, 'slot', lambda: True):
        true('while a seat is out the round stays open, and nothing is written', S.panel(1, rows) is None and sorted(S.seats) == ['sndj1_0', 'sndj1_1', 'sndj1_2']
             and not (S.home() / 'panel1.json').exists())
        ends.update(sndj1_0=100.0, sndj1_1=100.0, sndj1_2=100.0)
        answers.update(sndj1_0=dict(pick=1, repair=['n1', ' ']), sndj1_1=dict(pick=1, repair=['n2']), sndj1_2=dict(pick=2, repair=['n1', 'n2']))
        one = S.panel(1, rows)
        true('each seat has its own order; a pick is the take behind its number; the notes go to the take they were written for',
             [one['seats'][n]['order'] for n in sorted(one['seats'])] == [['a1', 'b1'], ['b1', 'a1'], ['a1', 'b1']] and one['votes'] == dict(a1=1, b1=2)
             and one['pick'] == 'b1' and one['notes'] == dict(a1=['n1'], b1=['n2', 'n1']) and set(seats(one).values()) == {'answered'}, one)
        answers.clear()
        true('a round that is closed is read from its file: later answers change nothing', S.panel(1, rows) == rd(S.home() / 'panel1.json') == one)
        ends.update(sndj2_0=100.0, sndj2_1=100.0, sndj2_2=100.0)
        answers.update(sndj2_0=dict(pick=1), sndj2_1=dict(pick=1), sndj2_2=dict(pick=3))
        two = S.panel(2, rows)
        true('a draw goes to the take the check has less to say about; a pick of a number that is not there is not counted', two['votes'] == dict(a1=1, b1=1)
             and two['pick'] == 'b1' and seats(two)['sndj2_2'] == 'picked a candidate that is not there', two)
        true('round 3 is handed out', S.panel(3, rows) is None)
        (run / 'farm/closed').write_text(repr(time.time() - 590))    # the film stops waiting in ten seconds
        S.closed()
        cut = S.cutoff()
        ends.update(sndj3_0=cut - 1, sndj3_1=cut + 1)
        answers.update(sndj3_0=dict(pick=1), sndj3_1=dict(pick=2))
        true('at the last moment a seat is still out: the round is not closed by a step', S.panel(3, rows) is None)
        three = S.panel(3, rows, final=True)
        true('when the film stops waiting: the answer in time counts, the late one and the missing one are left out and named', three['votes'] == dict(a1=1, b1=0)
             and three['pick'] == 'a1' and seats(three) == dict(sndj3_0='answered', sndj3_1='answered after the film had stopped waiting: left out',
                                                                 sndj3_2='had not answered when the film stopped waiting: left out'), three)
        four = S.panel(4, rows)
        true('a seat that could not answer before the film stops waiting is not asked, and the round closes without a pick', four['pick'] is None
             and set(seats(four).values()) == {'not asked: it could not have answered before the film stops waiting'} and 'sndj4_0' not in S.seats, four)
        five = S.panel(5, rows, final=True)
        true('nobody is asked once the film has stopped waiting', set(seats(five).values()) == {'not asked: the film had stopped waiting'} and five['pick'] is None, five)

S, run = lane('judged', sound_judges=2)
S.home().mkdir()
mk = lambda c, n, f: dict(cand=c, n=n, usable=True, findings=['f'] * f, sheets={'mix.png': '0'}, state='measured')
a1, b1, b2 = mk('a', 1, 0), mk('b', 1, 2), mk('b', 2, 1)
S.results = {('a', 1): a1, ('b', 1): b1, ('b', 2): b2}
soundlane.write(S.home() / 'panel1.json', dict(round=1, pick='b1', votes=dict(a1=0, b1=2), notes=dict(a1=[], b1=['n']), seats={}))
soundlane.write(S.home() / 'panel2.json', dict(round=2, pick='b1', votes=dict(b1=2, b2=0), notes={}, seats={}))
take, note = S.judged([a1, b1, b2])
true('the judges\' second round decides between the two versions, whatever the check counts', take is b1 and note['seats'] == 2
     and note['how'] == 'judges chose the candidate, and then between its first version and its repair' and note['round2']['votes'] == dict(b1=2, b2=0), note)
(S.home() / 'panel2.json').unlink()
take, note = S.judged([a1, b1, b2])
true('without a second round in time the check decides between the two versions of the candidate the judges chose', take is b2
     and 'between its two versions the check decided' in note['how'] and note['round2']['pick'] is None
     and set(v['state'] for v in note['round2']['seats'].values()) == {'not asked: the film had stopped waiting'}, note)
take, note = S.judged([a1, b1])
true('a repair that does not count leaves the judges\' candidate with its first version', take is b1 and note['how'] == 'judges chose the candidate; it has one version that counts', note['how'])
take, note = S.judged([a1])
true('a candidate without a version in time: the check decides among the others, and the record says so', take is a1 and 'has no version that was measured in time' in note['how'], note['how'])
(S.home() / 'panel1.json').unlink()
(S.home() / 'panel2.json').unlink()
take, note = S.judged([a1, b1, b2])
true('no judgement at all: the check decides as without judges', take is a1 and note['how'] == 'no judgement that could be counted in time: the check decided alone'
     and note['round1']['pick'] is None, note)
S, run = lane('judgefail', sound_judges=2, sound_wait_min=10)
S.ns['Refused'] = type('Refused', (Exception,), {})
(run / 'farm/closed').write_text('5000.0')
S.closed()
result(S, 'a', 1, True, 1)
result(S, 'b', 1, True, 0)


def fails(good):
    raise RuntimeError('a seat file that cannot be read')


S.judged = fails
S.decide('test')
dec = rd(run / 'soundlane/decision.json')
true('a judging that fails costs the film nothing: the sound the check chose is decided, and the record says what happened', dec['take']['cand'] == 'b'
     and dec['judged']['how'].startswith('the judging failed (RuntimeError(') and dec['judged']['seats'] == 2, dec.get('judged'))
true('sound_judges: a whole number from 0 to 6', soundlane.bad_config(dict(ok, sound_judges=6)) is None and 'sound_judges' in soundlane.bad_config(dict(ok, sound_judges=7))
     and 'sound_judges' in soundlane.bad_config(dict(ok, sound_judges=1.5)) and lane('j0')[0].judges() == 0 and lane('j2', sound_judges=2)[0].judges() == 2
     and lane('j2off', sound_judges=2, sound='ambience')[0].judges() == 0)

print('--- the note for the scene\'s last line, where the scheduler has the module for it')


class Notes:
    def __init__(self):
        self.calls = []

    def lack(self, key, sentence, why=None):
        self.calls.append(('lack', key, sentence, why))

    def have(self, key):
        self.calls.append(('have', key))


class Broken:
    def lack(self, *a):
        raise RuntimeError('no room')


S.ns['deliver'] = notes = Notes()
S.tell(dict(state='silence', reason='a1: no program'))
S.tell(dict(state='published', reason=None))
true('silence is noted with its reason, a published sound takes the note back',
     notes.calls == [('lack', 'sound', 'the scene goes out silent: its sound was not made', 'a1: no program'), ('have', 'sound')], notes.calls)
S.ns['deliver'] = Broken()
S.tell(dict(state='silence', reason='x'))
S.tell(dict(state='published', reason=None))
del S.ns['deliver']
S.tell(dict(state='silence', reason='x'))
true('a note that fails, a module without the call and no module at all: nothing stops', True)

print('--- a step that the file system fails')
S, _ = lane('slip')
S.ns['Refused'] = type('Refused', (Exception,), {})
calls = []


def twice_not():
    calls.append(1)
    if len(calls) < 3:
        raise OSError(5, 'Input/output error')
    return 'through'


got = [S.guarded(twice_not) for _ in range(3)]
true('two failures of the file system in a row: the step is tried again and goes through, the lane lives', got == [None, None, 'through'] and S.broken is None and S.slips == 0, (got, S.broken))


def never():
    raise OSError(5, 'Input/output error')


got = [S.guarded(never) is None and S.broken for _ in range(3)]
true('the third failure in a row ends the lane, with the reason', got[:2] == [None, None] and 'the late sound stopped' in (got[2] or '') and 'Input/output error' in got[2], got)
S, _ = lane('slip2')
S.ns['Refused'] = type('Refused', (Exception,), {})
S.guarded(lambda: 1 / 0)
true('an error that is no failure of the file system ends it at once', bool(S.broken) and 'ZeroDivisionError' in S.broken, S.broken)

print('--- the film carries the mix the check passed, or the scene stops')
import master  # noqa: E402
S, run = lane('infilm')
S.ns['Refused'] = type('Refused', (Exception,), {})
film = run / 'film'
film.mkdir()
rng = np.random.default_rng(5)


def bursts(starts, n=96000):
    env = np.zeros(n)
    for a in starts:
        env[a:a + 9600] = np.exp(-np.arange(9600) / 2400.0)
    return np.rint(rng.standard_normal((n, 2)) * env[:, None] * 6000)


mixed, other = bursts((4800, 30000, 52000, 80000)), bursts((16000, 42000, 66000))
for name, a in (('mix.wav', mixed), ('film/sound.wav', mixed), ('film/same.wav', mixed), ('film/lower.wav', np.rint(mixed * 0.5)), ('film/other.wav', other),
                ('film/faint.wav', np.rint(mixed * 0.01)), ('film/short.wav', mixed[:90000])):
    master.save_wav(run / name, a)                       # (sound files stand for the masters: the check decodes whatever sound a file holds)


def carried(files, track='film/sound.wav'):
    res = dict(files={f: dict(rc=0) for f in files}, sound_follow=dict(state='published'))
    try:
        S.in_film(res, run / 'mix.wav', run / track, film, FF)
        return res['sound_follow']['in_film'], None
    except S.ns['Refused'] as e:
        return res['sound_follow'].get('in_film'), str(e)


rows, why = carried(['same.wav', 'lower.wav'])
true('the WAV under the picture is the mix, a master holds it, and one encoded 6 dB lower holds it too: the numbers are in the record', why is None and rows['track']['same']
     and rows['same.wav']['ok'] and abs(rows['same.wav']['level_db']) < 0.1 and rows['same.wav']['with_mix'] > 0.99 and rows['same.wav']['pairs'] == 96000
     and rows['lower.wav']['ok'] and abs(rows['lower.wav']['level_db'] + 6.02) < 0.1, (rows, why))
got = [carried([n])[1] or '' for n in ('other.wav', 'faint.wav', 'short.wav')]
true('a master with another sound, one that is 40 dB under the mix and one that is shorter: each stops the scene and says which file',
     all('the film does not carry the sound the check passed' in w and 'decoded from %s is not the mix' % n in w for w, n in zip(got, ('other.wav', 'faint.wav', 'short.wav'))), got)
rows, why = carried(['same.wav'], 'film/other.wav')
true('a WAV under the picture that is not the mix stops it too', 'other.wav is not the mix sample for sample' in (why or '') and rows['track']['same'] is False, why)
end()
