# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/channels.py: the data folder (save, load, the same bytes twice, the clock), the fixed-step loop, thinning, the
contract block, the program runner, and, inside Blender on the CPU, baking, readback, binding a shot and the three
rules of the lock (_data_blend.py). No model session, no GPU, nothing rendered."""
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import channels  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix='data_channels.'))


def refused(fn, *a, word='', **kw):
    try:
        fn(*a, **kw)
    except (ValueError, FloatingPointError) as e:
        assert word in str(e), (word, str(e))
        return str(e)
    raise AssertionError('not refused: %r' % (a,))


# ------------------------------------------------------------------ the fixed-step loop: a damped pendulum
class S:
    a, w = 0.6, 0.0


def step(s, dt, t):                                  # semi-implicit Euler: the speed first, then the angle with the new speed
    s.w += (-49.0 * math.sin(s.a) - 0.3 * s.w) * dt
    s.a += s.w * dt


def record(s, t):
    return dict(angle=s.a, bob=(math.sin(s.a), 0.0, 2 - math.cos(s.a), 0.0, -s.a, 0.0))


ch = channels.run(step, S(), 480, 5.0, record, t0=-0.5)
assert ch['angle'].shape == (2401,) and ch['bob'].shape == (2401, 6) and ch['angle'][0] == 0.6, ch['angle'].shape
assert abs(ch['angle']).max() <= 0.6 + 1e-9 and abs(ch['angle'][-1]) < 0.6 * math.exp(-0.15 * 5) + 0.02       # it rings down, it does not grow
fine = channels.run(step, S(), 960, 5.0, record, t0=-0.5)
# a record() that returns a channel less at its first step, or at a later one: the sentence says the rule and names the channel
late = refused(channels.run, step, S(), 480, 0.1, lambda s, t: record(s, t) if t > -0.5 else {'angle': record(s, t)['angle']}, t0=-0.5, word='bob')
assert 'every channel the contract names' in late and 'step 1 returns bob, which step 0 did not' in late, late
gone = refused(channels.run, step, S(), 480, 0.1, lambda s, t: record(s, t) if t <= -0.5 else {'angle': record(s, t)['angle']}, t0=-0.5, word='bob')
assert 'step 1 lacks bob' in gone, gone
assert 'returned nothing' in refused(channels.run, step, S(), 480, 0.1, lambda s, t: None, t0=-0.5)
assert abs(fine['angle'][::2] - ch['angle']).max() < 0.02, abs(fine['angle'][::2] - ch['angle']).max()         # twice the rate: the same motion


def blow(s, dt, t):
    s.a = s.a * 1e200 if t > 0 else s.a


refused(channels.run, blow, S(), 480, 1.0, lambda s, t: dict(angle=s.a), t0=-0.5, word='not a number from step')

# ------------------------------------------------------------------ the folder: the same bytes twice, the clock
events = [dict(t=1.5, kind='pass', side=-1), dict(t=0.25, kind='pass', side=1, strength=np.float64(0.5)), dict(t=1.5, kind='tick', id=3)]
meta = dict(program='simulate.py', seed=7, channels=dict(angle=dict(unit='rad', what='the angle of the pendulum')), note='free')
m1 = channels.save(tmp / 'a', 480, ch, events, meta, fps=24, frames=96, t0=-0.5)
m2 = channels.save(tmp / 'b', 480.0, dict(ch), list(events), dict(meta), fps=24, frames=96, t0=-0.5)
assert m1 == m2 and all((tmp / 'a' / f).read_bytes() == (tmp / 'b' / f).read_bytes() for f in ('channels.npz', 'events.jsonl', 'META.json'))
assert m1['covers'] == [-0.5, 4.5] and m1['t0'] == -0.5 and m1['frames'] == 96 and m1['seconds'] == 4.0 and m1['provisional'] is False, m1
assert m1['channels']['bob']['shape'] == [2401, 6] and m1['channels']['angle']['unit'] == 'rad' and m1['note'] == 'free', m1
assert m1['sha256'] == channels.digests(tmp / 'a') and len(m1['sha256']['channels.npz']) == 64
D = channels.load(tmp / 'a')
assert D.rate == 480.0 and D.t0 == -0.5 and D.n == 2401 and D.names == ['angle', 'bob'] and D.intact() and abs(D.end - 4.5) < 1e-12
assert (D['bob'] == ch['bob']).all() and D['bob'].dtype == np.float64 and abs(D.t[1] - (-0.5 + 1 / 480)) < 1e-12
assert [e['kind'] for e in D.events()] == ['pass', 'pass', 'tick'] and D.events('tick') == [dict(t=1.5, kind='tick', id=3)], D.events()
assert D.events('pass')[0] == dict(t=0.25, kind='pass', side=1, strength=0.5)
with np.load(tmp / 'a' / 'channels.npz', allow_pickle=False) as z:      # plain numpy reads it
    assert sorted(z.files) == ['c_angle', 'c_bob', 'rate', 't0'] and float(z['rate']) == 480.0
assert D.at('angle', -0.5) == 0.6 and abs(D.at('angle', 1 / 960 - 0.5) - (ch['angle'][0] + ch['angle'][1]) / 2) < 1e-12
assert D.at('bob', [0.0, 1.0]).shape == (2, 6) and abs(D.frame('angle', 1) - D.at('angle', 0.0)) < 1e-15
assert abs(D.frame('angle', 13.5, frames_before=24) - D.at('angle', (24 + 12.5) / 24)) < 1e-15
refused(D.at, 'angle', 4.6, word='outside what the data covers')
refused(D.at, 'angle', -0.6, word='outside what the data covers')
assert D.covers(-0.5, 4.5) and not D.covers(-0.51, 4.5) and not D.covers(0, 4.6)
assert len(channels.resample(ch['angle'], 480, 24, -0.5)) == 121
(tmp / 'a' / 'events.jsonl').write_text('{"t": 9, "kind": "x"}\n')
assert not channels.load(tmp / 'a').intact()
refused(channels.save, tmp / 'c', 480, dict(angle=ch['angle'], bob=ch['bob'][:10]), word='rows')
refused(channels.save, tmp / 'c', 480, {'1x': ch['angle']}, word='not a channel name')
refused(channels.save, tmp / 'c', 480, dict(a=np.array([1.0, float('nan'), 2.0])), word='not a number at step 1')
refused(channels.save, tmp / 'c', 480, dict(a=ch['angle']), [dict(kind='x')], word='"t"')
assert channels.pinmap(tmp) == {}
print('folder, clock and loop ok')

# ------------------------------------------------------------------ rotations and thinning
q = np.array([[1.0, 0, 0, 0], [-0.9, -0.1, 0, 0], [0.8, 0.2, 0, 0], [-2.0, 0, 0, 0]])
qc = channels.quat_continuous(q)
assert (qc[:, 0] > 0).all() and np.allclose(np.linalg.norm(qc, axis=1), 1)
loc, rot = channels.pose_parts(np.array([[0, 0, 0, 3.1, 0, 0], [0, 0, 0, -3.1, 0, 0]]))
assert abs(rot[1, 0] - (2 * math.pi - 3.1)) < 1e-12                      # 179 degrees on to 181, not back through 0
refused(channels.pose_parts, np.zeros((4, 5)), word='pose channel')
t = np.arange(2400) / 480.0
ramp = 0.3 * t
assert channels.thin(ramp, 480, 20) == 5 and channels.thin(ramp, 480, 3) == 3 and channels.thin(ramp, 480, 1) == 1
assert channels.thin(ramp, 480, 20, shutter=0.25) == 2 and channels.thin(ramp, 48, 20) == 1
pulse = ramp.copy()
pulse[777] += 0.5
assert channels.thin(pulse, 480, 20) == 1
assert list(channels.kept(11, 4)) == [0, 4, 8, 10]
assert channels.thin(np.sin(t), 4800, 1) == 3
refused(channels.thin, pulse, 4800, 1, word='finer than a file can key')
assert np.allclose(channels.tolerance(np.stack([t, 0 * t + 1000.0], axis=1)), [1e-4 * t.max(), 4e-3])
print('rotations and thinning ok')

# ------------------------------------------------------------------ what the shutter needs (numpy only)
tt = -0.1 + np.arange(1100) / 480.0
ex = channels.exposure(0.4 * tt, 480, -0.1, range(1, 25))
assert ex == dict(steps=1, frame=1.0, busy=[]), ex                        # an even travel: three moments are enough
shake = 0.4 * tt + 0.02 * np.sin(2 * math.pi * 100 * tt)                  # 100 times a second: two turns inside half a frame
ex = channels.exposure(shake, 480, -0.1, range(1, 25))
assert ex['steps'] >= 3 and len(ex['busy']) == 24, ex
ex = channels.exposure(shake, 480, -0.1, range(1, 25), shutter=0.5, position='START')
assert ex['steps'] >= 3, ex
print('exposure ok: 100 Hz needs motion_steps', ex['steps'])

# ------------------------------------------------------------------ the contract block
RAW = dict(rate=480, what='a pendulum', channels=[dict(name='bob', kind='pose', to='RIG_bob', what='the bob'),
                                                  dict(name='glow', kind='value', to='PEN_lamp', path='data.energy'),
                                                  dict(name='turn', kind='value', to='RIG_bob', path='rotation_euler', index=1, bone='x'),
                                                  dict(name='level', kind='free', junk=1)], events=['pass: the bob goes through the lowest point'])
SHOTS = [dict(id='S1', frames=48), dict(id='S2', frames=24), dict(id='S3', frames=24)]
blk, led = channels.block(RAW, SHOTS, handle=4)
assert led == dict(S1=True, S2=True, S3=True) and blk['program'] == 'simulate.py' and blk['rate'] == 480.0 and blk['no_noise'] is True and blk['handle'] == 4
assert blk['channels'][3] == dict(name='level', kind='free', what='') and blk['channels'][2]['index'] == 1 and blk['channels'][2]['bone'] == 'x', blk
assert channels.block(blk, SHOTS) == (blk, led)                           # its own result comes back unchanged
_, led = channels.block(RAW, [SHOTS[0], dict(SHOTS[1], data=True), dict(SHOTS[2], data=False)])
assert led == dict(S1=False, S2=True, S3=False), led
for change, word in ((dict(program='sim.py'), 'simulate.py'), (dict(rate=True), 'data.rate'), (dict(rate=0), 'data.rate'), (dict(channels=[]), 'data.channels'),
                     (dict(no_noise='yes'), 'no_noise'), (dict(channels=[dict(name='a b', kind='free')]), 'channels[0].name'),
                     (dict(channels=[dict(name='a', kind='spin')]), 'kind is one of'), (dict(channels=[dict(name='a', kind='pose')]), 'needs "to"'),
                     (dict(channels=[dict(name='a', kind='value', to='X')]), 'needs "path"'),
                     (dict(channels=[dict(name='a', kind='value', to='X', path='p', index=-1)]), 'index'),
                     (dict(channels=[dict(name='a', kind='free'), dict(name='a', kind='free')]), 'two channels'),
                     (dict(channels=[dict(name='a', kind='pose', to='X'), dict(name='b', kind='pose', to='X')]), 'drives what another')):
    refused(channels.block, dict(RAW, **change), SHOTS, word=word)
refused(channels.block, None, SHOTS, word='no block "data"')
refused(channels.block, RAW, [dict(SHOTS[0], data=dict(start=2))], word='shot S1')
assert channels.cover([dict(frames=48, data=False), dict(frames=24, data=True), dict(frames=24, data=False)], 4) == ((48 - 4 - 1) / 24.0, (72 + 4 + 1) / 24.0)
assert channels.cover([dict(frames=96, data=True)]) == (-1 / 24.0, 97 / 24.0)
print('contract block ok')

# ------------------------------------------------------------------ plan, verify and the program runner
out = tmp / 'run' / 'out'
out.mkdir(parents=True)
(out / 'contracts.json').write_text(json.dumps(dict(fps=24, shots=[dict(id='S1', frames=96)], data=dict(
    rate=480, channels=[dict(name='bob', kind='pose', to='RIG_bob'), dict(name='angle', kind='free')]))))
P = channels.plan(out)
assert P['t0'] == -20 / 480 and P['steps'] == 20 + 97 * 20 + 1 and P['frames'] == 96 and P['handle'] == 0 and P['shots'] == [dict(id='S1', frames=96, before=0, led=True)], P
PROGRAM = '''import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
import channels
class S: a, w = 0.6, 0.0
def step(s, dt, t):
    s.w += (-49.0 * math.sin(s.a) - 0.3 * s.w) * dt
    s.a += s.w * dt
def record(s, t):
    return dict(angle=s.a, bob=(math.sin(s.a), 0.0, 2 - math.cos(s.a), 0.0, -s.a, 0.0))
P = channels.plan(HERE)
ch = channels.run(step, S(), P['rate'], P['seconds'], record, t0=P['t0'])
EXTRA
channels.save(os.path.join(HERE, 'data'), P['rate'], ch, [dict(t=0.5, kind='pass')], dict(program='simulate.py', seed=1), fps=P['fps'], frames=P['frames'], t0=P['t0'], provisional=PROV)
'''
(out / 'simulate.py').write_text(PROGRAM.replace('EXTRA', '').replace('PROV', 'True'))
res = channels.run_program(str(out / 'simulate.py'))
assert res['ok'] and res['deterministic'] and res['provisional'] is True and res['pin'] == channels.pinmap(out) and len(res['pin']) == 4, res
assert json.loads((out / 'data_check.json').read_text()) == res and channels.check(str(out)) == []
first = dict(res['pin'])
assert channels.verify(channels.load(out / 'data'), *channels._contract(out)) == []
(out / 'simulate.py').write_text(PROGRAM.replace('EXTRA', 'import time; ch["angle"][5] += time.time() % 1e-3').replace('PROV', 'False'))
res = channels.run_program(str(out / 'simulate.py'))
assert not res['ok'] and res['deterministic'] is False and 'different bytes' in res['problems'][0], res
(out / 'simulate.py').write_text(PROGRAM.replace('EXTRA', 'raise SystemExit("no ground")').replace('PROV', 'False'))
kept_before = channels.digests(out / 'data')
res = channels.run_program(str(out / 'simulate.py'))
assert not res['ok'] and 'no ground' in res['problems'][0] and channels.digests(out / 'data') == kept_before, res      # what was there is there again
(out / 'simulate.py').write_text(PROGRAM.replace('EXTRA', 'ch["angle"] = ch["angle"][:500]; ch["bob"] = ch["bob"][:500, :5]').replace('PROV', 'False'))
res = channels.run_program(str(out / 'simulate.py'))
assert not res['ok'] and any('must be (N, 6) or (N, 7)' in p for p in res['problems']) and any('must cover' in p for p in res['problems']), res
(out / 'simulate.py').write_text(PROGRAM.replace('EXTRA', '').replace('PROV', 'False'))
res = channels.run_program(str(out / 'simulate.py'))
assert res['ok'] and res['provisional'] is False and res['pin'] != first and res['pin']['data/channels.npz'] == first['data/channels.npz'], res
p = subprocess.run([sys.executable, str(tree / 'kit' / 'channels.py'), 'check', str(out)], capture_output=True, text=True)
assert p.returncode == 0 and 'DATA: ok' in p.stdout, p.stdout + p.stderr
p = subprocess.run([sys.executable, str(tree / 'kit' / 'channels.py'), 'show', str(out / 'data')], capture_output=True, text=True)
assert p.returncode == 0 and 'bob' in p.stdout and 'events: pass 1' in p.stdout, p.stdout + p.stderr
print('plan, verify and the runner ok')

# ------------------------------------------------------------------ inside Blender
(tmp / 'blend').mkdir()
p = subprocess.run(['blender', '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_data_blend.py'),
                    '--', str(tree / 'kit'), str(tmp / 'blend')], capture_output=True, text=True, timeout=800)
lines = [x for x in p.stdout.splitlines() if x.startswith('BLEND')]
print('\n'.join(lines))
assert p.returncode == 0 and lines and lines[-1] == 'BLEND OK', p.stdout[-3000:] + p.stderr[-3000:]
print('data_channels ok')
