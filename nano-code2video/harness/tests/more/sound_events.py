# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Sound against the events of the picture (kit/soundcheck.py): each event matched to one onset of the track that
is made from its kind, with the lag and its sign; events without an onset, onsets without an event, sound outside
the times the events allow, the same grain used twice, and a track's level against the data channel it follows.

    python sound_events.py TREE        exit 0 = pass
The example is a pinball table: bumpers that are hit (each hit has a side and a strength), a flipper that thumps,
a bell that rings for a while, and the ball that rolls as fast as the data says.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import soundcheck as sc  # noqa: E402

bad = []
FRAMES = 240                                             # ten seconds
N = FRAMES * sc.PER_FRAME
tmp = Path(tempfile.mkdtemp())
(tmp / 'in' / 'data').mkdir(parents=True)
PIC = tmp / 'in' / 'picture.json'
PIC.write_text(json.dumps(dict(frames=FRAMES)))


def true(name, cond, note=''):
    print('%-78s %s %s' % (name, 'ok' if cond else 'FAIL', str(note)[:400]))
    if not cond:
        bad.append(name)


def burst(seed, level, ms=60):
    """A grain of its own: noise that dies away."""
    n = int(ms * 48)
    return np.random.default_rng(seed).standard_normal(n) * level * np.exp(-np.arange(n) / (n / 5.0))


def lay(track, at_s, grain, side=0.0):
    """Put a grain into a stereo track at a time, more to one side."""
    i = int(round(at_s * 48000))
    track[i:i + len(grain), 0] += grain * (1 - side) / 2
    track[i:i + len(grain), 1] += grain * (1 + side) / 2


# the events the picture has: (time, side, strength), and how far off the sound of each is laid (None: no sound)
HITS = [(1.0, -.8, 1.0, 0.0), (2.0, .8, .2, .018), (3.0, -.8, .6, -.018), (4.0, .8, .5, .023), (5.0, 0.0, .7, None),
        (6.0, .8, .4, 0.0), (6.01, .8, .3, None), (7.0, -.8, .8, 0.0)]
events = [dict(t=t, kind='hit', side=side, strength=st, id='h%d' % i) for i, (t, side, st, _) in enumerate(HITS)]
events += [dict(t=1.5, kind='thump'), dict(t=8.2, kind='thump')]
events += [dict(t=2.5, kind='bell', until=3.4)]
events += [dict(t=9.0, kind='tilt')]                     # nothing is made from this kind
(tmp / 'in' / 'events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in sorted(events, key=lambda e: e['t'])) + 'not json\n{"kind": "hit"}\n')

hits = np.zeros((N, 2))
for i, (t, side, st, off) in enumerate(HITS):
    if off is not None:
        lay(hits, t + off, burst(100 + i, .04 + .2 * st), side)
lay(hits, 8.7, burst(200, .15))                            # a hit nobody ordered, far from every event
thump = np.zeros((N, 2))
for t in (1.5, 8.2):                                      # a low thump: 60 Hz dying away, starting at a crest
    n = 9600
    lay(thump, t, .5 * np.cos(2 * np.pi * 60 * np.arange(n) / 48000) * np.exp(-np.arange(n) / 2400.0))
bell = np.zeros((N, 2))
n = int(.9 * 48000)
lay(bell, 2.5, .3 * np.sin(2 * np.pi * 1320 * np.arange(n) / 48000) * np.minimum(1, np.arange(n) / 24.0))
bell[int(3.4 * 48000):] = 0
tick = np.zeros((N, 2))
same = burst(300, .2)
for t, _, _, _ in HITS[:4]:
    lay(tick, t, same)                                    # the same grain at every hit

# the data: the ball's speed, 480 steps a second, starting a quarter second before the picture
rate, t0 = 480.0, -0.25
tc = t0 + np.arange(int(10.5 * rate)) / rate
speed = 1.0 + np.sin(2 * np.pi * .23 * tc) * .9
np.savez(tmp / 'in' / 'data' / 'channels.npz', rate=rate, t0=t0, c_speed=speed, c_ball=np.column_stack((np.cumsum(speed) / rate, 0 * tc, 0 * tc)))
ts = np.arange(N) / 48000
roll = np.random.default_rng(9).standard_normal(N) * .08 * np.interp(ts, tc, speed)
fan = np.random.default_rng(10).standard_normal(N) * .03

TRACKS = [dict(name='bumpers', what='the bumpers as the ball hits them', kind='events', samples=hits, tail_s=.2, **{'from': ['hit']}),
          dict(name='flipper', what='the flipper against its stop', kind='events', samples=thump, tail_s=.3, **{'from': ['thump']}),
          dict(name='bell', what='the bell while a ramp is lit', kind='events', samples=bell, tail_s=.1, **{'from': ['bell']}),
          dict(name='ticks', what='a relay at every hit', kind='events', samples=tick, **{'from': ['hit', 'drain']}),
          dict(name='rolling', what='the ball on the wood', kind='continuous', samples=roll, **{'from': ['speed', 'ball']}),
          dict(name='fan', what='the fan of the cabinet', kind='continuous', samples=fan, **{'from': ['speed', 'lamp']})]
out = tmp / 'out'
sc.deliver(out, TRACKS, picture=PIC, inputs=tmp / 'none.json')


def run(**kw):
    return sc.check(out, frames=FRAMES, events=tmp / 'in' / 'events.jsonl', data=tmp / 'in' / 'data', **kw)


def said(rep, text):
    return any(text in line for line in rep['findings'])


rep = run()
ev = rep['events']
true('the sound can be used: events are numbers, not a verdict', rep['ok'] and not rep['failures'], rep['failures'])
b = ev['tracks']['bumpers']
k = b['kinds']['hit']
rows = {r['id']: r for r in k['rows']}
true('8 events of the kind, 5 matched: on time, 18 ms late, 18 ms early, the first of two that are 10 ms apart, on time',
     k['events'] == 8 and k['matched'] == 5 and [r['onset'] is not None for r in k['rows']] == [True, True, True, False, False, True, False, True], [(r['t'], r['lag_ms']) for r in k['rows']])
lags = [rows['h%d' % i]['lag_ms'] for i in (0, 1, 2, 5, 7)]
true('the lags carry their sign and are right to 2 ms', all(abs(l - w) <= 2.0 for l, w in zip(lags, (0, 18, -18, 0, 0))), lags)
true('the worst lag is named', abs(abs(k['lag_ms']['worst']) - 18) <= 2 and abs(k['lag_ms']['median']) <= 2, k['lag_ms'])
true('the events without an onset are listed: 23 ms late, missing, the second of two', k['missed'] == [4.0, 5.0, 6.01], k['missed'])
true('one onset is not used for two events', rows['h6']['onset'] is None and rows['h5']['onset'] is not None)
true('and it is said in a sentence', said(rep, 'track bumpers has no onset within 20 ms of 3 of the 8 events of kind \'hit\': at 4.000, 5.000, 6.010 s'), rep['findings'])
true('onsets without an event: the late one (inside what its event allows) and the stray one (outside)',
     b['extra_onsets'] == 2 and b['extra_outside'] == 1 and abs(b['first_outside'][0] - 8.7) < .003, b)
true('the stray hit is said, and its share of the energy is counted', said(rep, 'track bumpers starts 1 time where none of its events is: at 8.70') and .02 < b['energy_outside'] < .5, b['energy_outside'])
true('each hit is heard from its side', k['side_agrees'] == [5, 5], k['side_agrees'])
true('a stronger hit is a louder one', k['level_goes_with_strength'] is not None and k['level_goes_with_strength'] >= .7, k['level_goes_with_strength'])
true('grains of their own are not alike', b['grains']['grains'] == 5 and b['grains']['pairs_alike'] == 0, b['grains'])
f = ev['tracks']['flipper']
true('a low thump has one onset, on time, and nothing else', f['kinds']['thump']['matched'] == 2 and f['extra_outside'] == 0
     and all(abs(r['lag_ms']) <= 3 for r in f['kinds']['thump']['rows']), f)
bl = ev['tracks']['bell']
true('a sound that lasts as long as its event stays inside what the event allows', bl['kinds']['bell']['matched'] == 1 and bl['energy_outside'] < .001 and bl['extra_outside'] == 0, bl)
tk = ev['tracks']['ticks']
true('the same grain four times is found and said', tk['grains']['pairs_alike'] == 6 and tk['grains']['most_alike']['alike'] > .99 and said(rep, 'track ticks uses the same grain more than once: 6 pairs'), tk['grains'])
true('a kind a track names and the picture does not have is said', said(rep, "track ticks says it is made from events of kind 'drain'; there are none"))
true('a kind no track is made from is said', said(rep, "no track is made from the 1 event of kind 'tilt'") and ev['kinds']['tilt'] == dict(events=1, tracks=[]), ev['kinds'].get('tilt'))
true('the kinds know their tracks', ev['kinds']['hit']['tracks'] == ['bumpers', 'ticks'] and ev['kinds']['hit']['events'] == 8, ev['kinds']['hit'])
true('lines of the events file that are no events are left out', rep['counts']['events'] == 12, rep['counts'])
rep30 = run(window_ms=30.0)
true('with a window of 30 ms the hit that is 23 ms late is matched', rep30['events']['tracks']['bumpers']['kinds']['hit']['matched'] == 6
     and rep30['events']['tracks']['bumpers']['kinds']['hit']['missed'] == [5.0, 6.01])

print('--- a continuous track against its channel')
by = {t['name']: t for t in rep['tracks']}
fo = {r['channel']: r for r in by['rolling']['follows']}
true('the rolling goes with the speed', fo['speed']['found'] and fo['speed']['with_value'] > .9, fo)
true('a channel of three numbers is read too', fo['ball']['found'] and fo['ball']['with_change'] is not None and fo['ball']['with_change'] > .9, fo['ball'])
ff = {r['channel']: r for r in by['fan']['follows']}
true('a fan that runs evenly does not', abs(ff['speed']['with_value']) < .4, ff['speed'])
true('a channel the data does not have is said', not ff['lamp']['found'] and said(rep, "track fan says it follows the channel 'lamp', which the data does not have"))
true('the data clock starts before the picture: the first quarter second is not read as second 0', abs(fo['speed']['seconds'] - 10.0) <= .1, fo['speed'])

print('--- without events and without data the same tracks are measured and nothing is claimed')
shutil.rmtree(tmp / 'in' / 'data')
(tmp / 'in' / 'events.jsonl').unlink()
rep = run()
true('no events: every track made from events says so, nothing crashes', rep['ok'] and rep['events']['kinds']['hit']['events'] == 0
     and said(rep, "track bumpers says it is made from events of kind 'hit'; there are none") and 'follows' not in {t['name']: t for t in rep['tracks']}['rolling'], rep['findings'])

print('FAILED: %s' % bad if bad else 'all ok')
sys.exit(1 if bad else 0)
