# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The test routines of kit/proofs.py on systems whose answers are known in closed form, and on a deliberate fake.

    python proof_program.py TREE        exit 0 = pass        (numpy only: no Blender, no ffmpeg)

  a mass on a spring and a damper (2 Hz, damping ratio 0.05)
      ring-down: frequency and damping ratio within 2 %, by the fit and by the decrement
      step rate: converges at 480 steps a second, and the difference halves when the rate doubles
      a force taken away: the difference begins at the moment the force would have come, not before, and a
      channel the force cannot reach does not move
      a jump of the force: gain 1/k, the overshoot of that damping
  two coupled masses (modes at 1.5 Hz and 3 Hz): two peaks in the sweep, each within 3 %
  a fake (white noise through a filter): no_hidden_noise lists the generator and the draw with their lines and
      names the channel they reach; cause() shows a channel that moves with every input held; two runs differ;
      with a fixed seed the runs agree but the step rates do not, and the sweep finds no answer to the input
  a signal of two modes: ringdown() says that it is not one mode
  spectrum (Welch) and bands hold the variance; ranges measure what a table states
  report() writes PROOF.md, proof.json and plots that open as PNG files of the stated size
  a program file with a PROOF dictionary: `proofs.py run` and `proofs.py noise` from the command line
The systems are springs: nothing here is about any film."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit'))
import proofs  # noqa: E402
import telemetry  # noqa: E402

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
TAU = 2 * np.pi
F0, ZETA = 2.0, 0.05


def near(got, want, share):
    return got is not None and abs(got - want) <= share * abs(want)


# ---------------------------------------------------------------- a mass on a spring and a damper
def spring(rate=480.0, **ch):
    """x'' = (push(t) - c x' - k x) / m. A push of 0.4 N comes at 1.5 s and stays. `lamp` blinks by itself."""
    p = dict(mass=1.0, stiffness=(TAU * F0) ** 2, zeta=ZETA, x0=0.0)
    p.update({k: v for k, v in ch.items() if k in p and v is not None})
    push = ch.get('push', lambda t: 0.4 if t >= 1.5 - 1e-9 else 0.0)
    if push is None:
        push = lambda t: 0.0                               # the thing taken away
    elif not callable(push):
        push = (lambda v: lambda t: v)(float(push))
    c = 2 * p['zeta'] * np.sqrt(p['stiffness'] * p['mass'])
    s = dict(x=p['x0'], v=0.0, t=0.0)

    def step(s, dt, t):
        s['v'] += (push(t) - c * s['v'] - p['stiffness'] * s['x']) / p['mass'] * dt
        s['x'] += s['v'] * dt
        s['t'] = t + dt

    def read(s):
        return dict(x=s['x'], v=s['v'], lamp=float(np.sin(0.5 * s['t'])))
    return s, step, read


proofs.reset()
r = proofs.runner(spring)(rate=480.0, seconds=8.0, push=None, x0=0.05)
assert r.n == 3840 and r.rate == 480.0 and set(r) == {'x', 'v', 'lamp'}
rd = proofs.ringdown(r['x'], 480.0, name='x', expect=dict(hz=(1.96, 2.04), zeta=(0.049, 0.051)))
assert rd['oscillates'] and rd['one_mode'] and rd['ok'], rd['says']
assert near(rd['hz'], F0, 0.02) and near(rd['zeta'], ZETA, 0.02), (rd['hz'], rd['zeta'])
assert near(rd['decrement']['hz'], F0, 0.02) and near(rd['decrement']['zeta'], ZETA, 0.02), rd['decrement']
assert rd['r2'] > 0.999 and 'One decaying oscillation' in rd['says']
print('ring-down: %.4f Hz, damping ratio %.5f (fit); %.4f Hz, %.5f (decrement over %d swings)' % (
    rd['hz'], rd['zeta'], rd['decrement']['hz'], rd['decrement']['zeta'], rd['decrement']['swings']))
# heavier damping, and none of the expected numbers: the routine says so
r2 = proofs.runner(spring)(rate=480.0, seconds=6.0, push=None, x0=0.05, zeta=0.3)
rd2 = proofs.ringdown(r2['x'], 480.0, expect=dict(zeta=(0.04, 0.06)), keep=False)
assert near(rd2['zeta'], 0.3, 0.03) and rd2['ok'] is False
# no swing at all: more than critical damping
r3 = proofs.runner(spring)(rate=480.0, seconds=6.0, push=None, x0=0.05, zeta=1.6)
rd3 = proofs.ringdown(r3['x'], 480.0, keep=False)
assert not rd3['oscillates'] and rd3['zeta'] is not None and rd3['zeta'] >= 1.0 and 'without a swing' in rd3['says'], rd3['says']
# two modes in one signal: not one mode, and the sentence gives both readings
t = np.arange(0, 8, 1 / 480.0)
two = np.exp(-0.4 * t) * np.cos(TAU * 2.0 * t) + 0.8 * np.exp(-0.5 * t) * np.cos(TAU * 3.1 * t)
rd4 = proofs.ringdown(two, 480.0, keep=False)
assert rd4['one_mode'] is False and rd4['ok'] is False and 'Not one decaying oscillation' in rd4['says'], rd4['says']
assert proofs.ringdown(np.ones(100), 480.0, keep=False)['ok'] is False

# step rate
cv = proofs.converge(spring, rates=(240, 480, 960), seconds=6.0)
rows = {x['channel']: x for x in cv['rows']}
assert cv['ok'] and cv['rate'] == 480.0 and cv['fine'] == 960.0, cv['says']
assert rows['x']['verdict'] == 'converges' and rows['v']['verdict'] == 'converges' and rows['lamp']['verdict'] in ('converges', 'same at every rate')
assert 0 < rows['x']['share_480'] < 0.02 and 1.6 < rows['x']['share_240'] / rows['x']['share_480'] < 3.5, rows['x']
assert rows['x']['max'] > 0 and rows['x']['rms'] <= rows['x']['max'] and 'integration' in cv['says']
print('step rate: x differs from the run at 960 by %.3f %% of its range at 480 and %.3f %% at 240' % (100 * rows['x']['share_480'], 100 * rows['x']['share_240']))

# a force taken away
ca = proofs.cause(spring, dict(push=None), dict(at=1.5, moves=['x', 'v'], still=['lamp']), seconds=4.0)
rows = {x['channel']: x for x in ca['rows']}
assert ca['ok'], ca['says']
assert 0 <= rows['x']['first'] - 1.5 <= 2 / 480.0 and 0 <= rows['v']['first'] - 1.5 <= 2 / 480.0, (rows['x']['first'], rows['v']['first'])
assert rows['lamp']['first'] is None and rows['lamp']['verdict'] == 'unchanged, as stated' and rows['x']['verdict'] == 'follows the change'
print('cause: the push taken away; x first differs at %.4f s, v at %.4f s, the lamp never' % (rows['x']['first'], rows['v']['first']))
# the wrong expectations are found wrong: the change said to come later than it does, a channel said to answer that cannot
bad = proofs.cause(spring, dict(push=None), dict(at=2.5, moves=['lamp'], still=['x']), seconds=4.0, keep=False)
rows = {x['channel']: x for x in bad['rows']}
assert bad['ok'] is False and rows['v']['verdict'].startswith('differs before the change') and rows['lamp']['verdict'] == 'does not answer the change'
assert rows['x']['verdict'] == 'differs, though it should not care'
# every input held: nothing moves
rest = proofs.cause(spring, dict(push=None), dict(rest=['x', 'v']), seconds=3.0, keep=False)
assert rest['ok'] and all(x['verdict'] == 'at rest' for x in rest['rows'] if x['channel'] in ('x', 'v'))

# a jump of the force
st = proofs.step_response(spring, input='push', output='x', step=1.0, at=1.0, seconds=9.0)
assert st['ok'] and not st['before'] and 0 <= st['delay'] <= 2 / 480.0
assert near(st['gain'], 1 / (TAU * F0) ** 2, 0.02) and near(st['overshoot'], np.exp(-np.pi * ZETA / np.sqrt(1 - ZETA ** 2)), 0.05), (st['gain'], st['overshoot'])
assert near(st.get('hz'), F0, 0.02) and near(st.get('zeta'), ZETA, 0.05), (st.get('hz'), st.get('zeta'))
rep = proofs.repeat(spring, seconds=2.0)
assert rep['ok'] and all(x['same'] for x in rep['rows'])


# ---------------------------------------------------------------- two coupled masses
F1, F2 = 1.5, 3.0


def pair(rate=480.0, **ch):
    """wall - k - m - kc - m - k - wall: the masses swing together at F1 and against each other at F2."""
    k, kc, c = (TAU * F1) ** 2, ((TAU * F2) ** 2 - (TAU * F1) ** 2) / 2, 2 * 0.03 * TAU * F1
    push = ch.get('push') or (lambda t: 0.0)
    s = dict(x1=0.0, v1=0.0, x2=0.0, v2=0.0)

    def step(s, dt, t):
        a1 = push(t) - c * s['v1'] - k * s['x1'] - kc * (s['x1'] - s['x2'])
        a2 = -c * s['v2'] - k * s['x2'] - kc * (s['x2'] - s['x1'])
        s['v1'] += a1 * dt
        s['v2'] += a2 * dt
        s['x1'] += s['v1'] * dt
        s['x2'] += s['v2'] * dt

    def read(s):
        return dict(x1=s['x1'], x2=s['x2'])
    return s, step, read


sw = proofs.sweep(pair, 0.8, 5.0, input='push', output='x1', n=24, refine=6, settle=18.0, expect=dict(peaks=2))
assert sw['ok'] and len(sw['peaks']) == 2, sw['says']
assert near(sw['peaks'][0]['hz'], F1, 0.03) and near(sw['peaks'][1]['hz'], F2, 0.03), sw['peaks']
assert sw['follows'] > 0.95 and sw['peaks'][0]['gain'] > 5 * sw['rows'][0]['gain']
print('sweep: peaks at %.3f Hz and %.3f Hz (%d frequencies; %.0f %% of the motion at the driven frequency)' % (
    sw['peaks'][0]['hz'], sw['peaks'][1]['hz'], len(sw['rows']), 100 * sw['follows']))
one = proofs.sweep(spring, 0.7, 6.0, input='push', output='x', n=20, settle=9.0, expect=dict(hz=[(1.94, 2.06)]), keep=False)
assert one['ok'] and len(one['peaks']) == 1 and near(one['peaks'][0].get('zeta_by_width'), ZETA, 0.25), one['peaks']

# ---------------------------------------------------------------- a fake: white noise through a filter
FAKE = '''import numpy as np


def make(rate=480.0, seed=None, **changes):
    rng = np.random.default_rng(seed)
    push = changes.get('push') or (lambda t: 0.0)
    s = dict(y=0.0, x=0.0)

    def step(s, dt, t):
        wobble = rng.normal()
        s['y'] += (wobble - s['y']) * min(1.0, 12.0 * dt)
        s['x'] = 0.02 * s['y']

    def read(s):
        out = dict(lamp=1.0)
        out['x'] = s['x']
        return out
    return s, step, read
'''
(root / 'fake').mkdir()
(root / 'fake' / 'simulate.py').write_text(FAKE)
fake = proofs.load_program(root / 'fake' / 'simulate.py')
nz = proofs.no_hidden_noise(FAKE, channels=['x', 'lamp'])
kinds = {(s['kind'], s['line']) for s in nz['sources']}
assert ('generator', 5) in kinds and ('draw', 10) in kinds, nz['sources']
assert nz['ok'] is None and nz['reaches'] == ['x'] and 'x' in [e['name'] for e in nz['entries']] and 'lamp' not in [e['name'] for e in nz['entries']]
gen = [s for s in nz['sources'] if s['kind'] == 'generator'][0]
assert 'seed' in gen['seed'] and 'default_rng' in gen['call'] and 'rng' not in nz['feeds'] and 'wobble' in nz['feeds']
print('noise: %s' % '; '.join('line %d %s %s' % (s['line'], s['kind'], s['call']) for s in nz['sources']))
assert proofs.no_hidden_noise('x = 1\n', keep=False)['sources'] == []
more = proofs.no_hidden_noise('import random, time\nfrom numpy.random import default_rng\na = random.random()\nb = default_rng()\nc = time.time()\n'
                              'd = hash("x")\ne = fbm_noise(3)\ng = np.random.default_rng(7)\n', keep=False)
assert [(s['line'], s['kind']) for s in more['sources']] == [(3, 'draw'), (4, 'generator'), (5, 'clock'), (6, 'salted hash'), (7, 'noise function'), (8, 'generator')]
assert more['sources'][1]['seed'].startswith('no seed') and '7' in more['sources'][5]['seed']
moved = proofs.cause(fake.make, dict(push=None), dict(rest=['x', 'lamp']), seconds=3.0, base=dict(seed=7))
rows = {x['channel']: x for x in moved['rows']}
assert moved['ok'] is False and rows['x']['verdict'] == 'moves although the stated cause is gone' and rows['lamp']['verdict'] == 'at rest', moved['says']
twice = proofs.repeat(fake.make, seconds=2.0)
assert twice['ok'] is False and 'motion without a cause' in twice['says']
seeded = proofs.repeat(fake.make, seconds=2.0, changes=dict(seed=7), keep=False)
assert seeded['ok'] is True
cvf = proofs.converge(fake.make, rates=(240, 480, 960), seconds=6.0, changes=dict(seed=7), keep=False)
rows = {x['channel']: x for x in cvf['rows']}
assert cvf['ok'] is False and rows['x']['verdict'] in ('statistics only', 'depends on the step') and rows['x']['share_480'] > 0.2, rows['x']
swf = proofs.sweep(fake.make, 1.0, 6.0, input='push', output='x', n=8, refine=0, settle=1.0, changes=dict(seed=7), keep=False)
assert swf['ok'] is False and swf['follows'] < 0.5 and 'does not answer' in swf['says'], swf['says']
print('fake: with every input held x %s; two runs differ; at a fixed seed the step rates give: %s' % (
    [x['verdict'] for x in moved['rows'] if x['channel'] == 'x'][0], rows['x']['verdict']))

# ---------------------------------------------------------------- spectrum, bands, ranges
t = np.arange(0, 20, 1 / 480.0)
sig = 0.3 * np.sin(TAU * 5.0 * t) + 0.1 * np.sin(TAU * 40.0 * t)
f, p = proofs.spectrum(sig, 480.0)
assert abs(f[int(np.argmax(p))] - 5.0) <= (f[1] - f[0]) and near(float(p.sum() * (f[1] - f[0])), float(np.var(sig)), 0.05)
noise = np.random.default_rng(3).normal(0, 2.0, 96000)
f, p = proofs.spectrum(noise, 480.0, seconds=2.0)
assert near(float(p.sum() * (f[1] - f[0])), 4.0, 0.05) and near(float(np.median(p)), 4.0 / 240.0, 0.15)
b = proofs.bands(sig, 480.0, [(0, 20), (20, 240.1)])
assert near(b[0]['rms'], 0.3 / np.sqrt(2), 0.01) and near(b[1]['rms'], 0.1 / np.sqrt(2), 0.01) and near(b[0]['share'] + b[1]['share'], 1.0, 0.001)
run = proofs.Run(dict(x=sig, body=np.stack([sig, 2 * sig, 0 * sig], axis=1)), 480.0)
rg = proofs.ranges(run, [dict(channel='x', measure='absmax', between=[0.3, 0.45], unit='m', what='how far it swings'),
                         dict(channel='x', band=[20, 100], between=[0.06, 0.08]),
                         dict(channel='x', of='speed', measure='rms', between=[None, 1.0]),
                         dict(channel='body', index=[0, 1], measure='max', min=0.5),
                         dict(channel='nothing', between=[0, 1])])
v = [x['verdict'] for x in rg['rows']]
assert v[:4] == ['inside', 'inside', 'above', 'inside'] and v[4].startswith('not measured') and rg['ok'] is False, v
assert near(rg['rows'][2]['value'], float(np.sqrt(((0.3 * TAU * 5) ** 2 + (0.1 * TAU * 40) ** 2) / 2)), 0.06)       # differences of neighbours read 40 Hz a little low

# ---------------------------------------------------------------- the report
out = root / 'report'
got = proofs.report(out)
assert got['ok'] is False and got['tests'] == len(proofs.RESULTS) and 'PROOF.md' in got['files'], got
md = (out / 'PROOF.md').read_text()
js = json.loads((out / 'proof.json').read_text())
assert md.count('\n## ') == got['tests'] and '| channel |' in md and 'Ring-down of x' in md and 'moves although the stated cause is gone' in md
assert js['tests'] == got['tests'] and js['ok'] is False and any(r['kind'] == 'converge' and r['rows'] for r in js['results'])
plots = sorted((out / 'proof').glob('*.png'))
assert len(plots) >= 5 and all(('proof/' + p.name) in md for p in plots), [p.name for p in plots]
for p in plots:
    img = telemetry.read_png(p)
    assert img.shape[1] == 720 and img.shape[2] == 3 and 120 <= img.shape[0] <= 900 and img.std() > 5, (p.name, img.shape)
    assert p.read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
ring = telemetry.read_png([p for p in plots if 'ringdown' in p.name][0])
assert ring.shape == (380, 720, 3)

# ---------------------------------------------------------------- a program that declares its own proof
PROGRAM = '''"""A mass on a spring and a damper, pushed once."""
import numpy as np

RATE = 480.0
PROOF = dict(seconds=6.0, rates=(240, 480, 960),
             ringdown=[dict(change=dict(push=None, x0=0.05), channel='x', expect=dict(hz=(1.96, 2.04), zeta=(0.049, 0.051)))],
             sweep=[dict(input='push', output='x', f0=0.7, f1=6.0, n=16, settle=9.0, expect=dict(peaks=1))],
             step=[dict(input='push', output='x', step=1.0, at=1.0)],
             cause=[dict(change=dict(push=None), at=1.5, moves=['x'], still=['lamp'], what='the push taken away')],
             ranges=[dict(channel='x', measure='absmax', between=(0.0, 0.002), unit='m')])


def make(rate=RATE, **ch):
    k, m, x0 = (2 * np.pi * 2.0) ** 2, 1.0, ch.get('x0') or 0.0
    c = 2 * 0.05 * np.sqrt(k * m)
    push = ch.get('push', lambda t: 0.4 if t >= 1.5 - 1e-9 else 0.0)
    if push is None:
        push = lambda t: 0.0
    s = dict(x=x0, v=0.0, t=0.0)

    def step(s, dt, t):
        s['v'] += (push(t) - c * s['v'] - k * s['x']) / m * dt
        s['x'] += s['v'] * dt
        s['t'] = t + dt

    def read(s):
        return dict(x=s['x'], lamp=float(np.sin(0.5 * s['t'])))
    return s, step, read
'''
(root / 'prog' / 'out').mkdir(parents=True)
(root / 'prog' / 'out' / 'simulate.py').write_text(PROGRAM)
p = subprocess.run([sys.executable, str(tree / 'kit' / 'proofs.py'), 'run', 'out/simulate.py'], cwd=root / 'prog', capture_output=True, text=True, timeout=600)
assert p.returncode == 1 and 'not as expected' in p.stdout, p.stdout[-800:] + p.stderr[-800:]      # the stated range is too narrow: one test is not as expected
js = json.loads((root / 'prog' / 'out' / 'proof.json').read_text())
by = {}
for r in js['results']:
    by.setdefault(r['kind'], []).append(r)
assert [k for k in ('noise', 'repeat', 'converge', 'ringdown', 'sweep', 'step', 'cause', 'ranges') if k not in by] == [], sorted(by)
assert js['failed'] == ['The data against the ranges the program states'] and by['ranges'][0]['rows'][0]['verdict'] == 'above'
assert by['ringdown'][0]['ok'] and by['sweep'][0]['ok'] and by['cause'][0]['ok'] and by['converge'][0]['ok'] and by['repeat'][0]['ok']
assert (root / 'prog' / 'out' / 'PROOF.md').is_file() and len(list((root / 'prog' / 'out' / 'proof').glob('*.png'))) >= 5
p = subprocess.run([sys.executable, str(tree / 'kit' / 'proofs.py'), 'noise', str(root / 'fake' / 'simulate.py')], capture_output=True, text=True, timeout=120)
assert p.returncode == 0 and 'default_rng' in p.stdout and '    5  generator' in p.stdout and '   10  draw' in p.stdout, p.stdout
# a program that cannot be driven is said, not raised
(root / 'prog' / 'out' / 'broken.py').write_text('X = 1\n')
found = proofs.check_program(root / 'prog' / 'out' / 'broken.py', log=lambda *a: None, keep=False)
assert [r['kind'] for r in found] == ['noise', 'protocol'] and 'make(rate=' in found[1]['error']
# a whole-run program: run(rate, seconds, **changes) -> {channel: values}
def whole(rate=192.0, seconds=4.0, gain=1.0, **ch):
    tt = np.arange(int(round(seconds * rate))) / rate
    return dict(y=gain * np.sin(tt))
assert proofs.runner(whole)().rate == 192, 'a test that names no rate runs at the program\'s own'
assert proofs.converge(whole, keep=False)['fine'] == 384
assert proofs.converge(whole, rate=144, keep=False)['fine'] == 288
assert proofs.runner(lambda rate, seconds=1.0: dict(y=np.zeros(int(round(seconds * rate)))))().rate == 480, 'a program that names no rate'
w = proofs.converge(whole, rates=(120, 240, 480), seconds=4.0, keep=False)
assert w['ok'] and w['rows'][0]['verdict'] in ('converges', 'same at every rate')
c2 = proofs.cause(whole, dict(gain=2.0), dict(at=0.0, moves=['y']), seconds=2.0, keep=False)
assert c2['ok'] and c2['rows'][0]['first'] is not None
print('proof_program ok: %d results in the report, %d plots' % (got['tests'], len(plots)))
