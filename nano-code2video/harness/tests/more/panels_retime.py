# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A read-out that panels bakes again for another shutter and other frames a second (kit/fitout/panels.py, settle):
one of lit cells (seven segments, a dot matrix, a character LCD, an LED bar, a screen, a clock with digits) is
keyed again where it stands, so what was written on its parts stays, and it then shows on every frame, and holds
in every cell at every quarter of a frame, what the same read-out made new for the scene shows; a needle gauge is
replaced by a new one as before, and a mark an author hung on it hangs on the new one. The channels change twice
in a frame, so that a change falls inside the open shutter. Blender on the CPU, nothing rendered."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _fitout_util import blender

out = blender(r'''
from fitout import panels
s, obs = bpy.context.scene, bpy.data.objects
N = 30
s.render.engine = 'CYCLES'
s.frame_start, s.frame_end, s.render.fps = 1, N, 24
s.render.use_motion_blur = False
rng = np.random.default_rng(7)
a = np.repeat(np.round(rng.uniform(-50, 150, 2 * N + 24), 1), 10)
b = np.repeat(np.round(rng.uniform(0, 100, 2 * N + 24), 1), 10)
src = dict(a=(a, 480, -1 / 24), b=(b, 480, -1 / 24))
kw = dict(frames=(1, N), seen_m=2.0)
page = [dict(kind='text', text='UNIT 2', at=(8, 6), size=9),
        dict(kind='digits', ch='a', fmt='{:6.1f}', at=(312, 30), size=40, align='right'),
        dict(kind='value', ch='b', fmt='{:5.1f}', label='LEVEL', unit='%', at=(8, 100), size=16),
        dict(kind='bar', ch='b', name='b.bar', lo=0, hi=100, box=(8, 150, 300, 10), n=20),
        dict(kind='lamps', ch='b', name='b.lamps', lo=0, hi=100, box=(8, 170, 120, 9), n=8),
        dict(kind='lamp', ch='a', name='a.lamp', above=20.0, at=(200, 170), size=9, label='RUN'),
        dict(kind='band', ch='a', name='a.band', below=20.0, text='LOW', box=(0, 200, 320, 40), blink_hz=6)]
def make(p):
    D = {}
    D['seg'] = panels.display('seg7', src['a'], fmt='{:6.1f}', digits=6, refresh_hz=480, name=p + 'seg', **kw)
    D['matrix'] = panels.display('matrix', src['a'], fmt='P{:+07.1f}', cells=8, refresh_hz=480, at=(0, 0.1, 0), name=p + 'matrix', **kw)
    D['lcd'] = panels.display('lcd', {'a': src['a'], 'b': src['b']}, fmt=['A {a:9.2f}', 'B {b:9.0f} %'], refresh_hz=480, at=(0.1, 0.1, 0), name=p + 'lcd', **kw)
    D['bar'] = panels.display('bar', src['b'], lo=0, hi=100, segments=10, at=(0.2, 0.1, 0), name=p + 'bar', **kw)
    D['screen'] = panels.display('screen', src, page=page, refresh_hz=0, at=(0, 0.2, 0), name=p + 'screen', **kw)
    D['clock'] = panels.display('clock', style='digits', start='23:59:58', at=(0.3, 0.3, 0), name=p + 'clock', **kw)
    D['gauge'] = panels.display('gauge', src['b'], lo=10, hi=90, response_hz=None, at=(0.1, 0.2, 0), name=p + 'gauge', **kw)
    return D
LIT = ('seg', 'matrix', 'lcd', 'bar', 'screen', 'clock')
def val(cell, i, x):
    fc = panels._find_curve(cell, '["pnv"]', i)
    return float(fc.evaluate(x)) if fc is not None else float(cell['pnv'][i])
def cells(root):
    return sorted(panels._cells(root), key=lambda c: c['pn_part'])
old = make('T_')
for k in LIT:
    assert cells(old[k]), k
    for c in cells(old[k]):
        c['written'] = 7.0
hung = parts.mark('legend', 'N', name='hung')
hung.parent = old['gauge']
assert not panels.stale(s), panels.stale(s)
s.render.use_motion_blur, s.render.motion_blur_shutter, s.render.fps = True, 0.5, 25
assert len(panels.stale(s)) >= len(old), panels.stale(s)
left = panels.settle(s)
bad = ['still stale: %s' % line for line in left]
new = make('F_')
for k in old:
    was, now = obs['T_' + k], new[k]
    for f in range(1, N + 1):
        if panels.read_back(was, f) != panels.read_back(now, f):
            bad.append('%s shows %r on frame %d; made new it shows %r' % (k, panels.read_back(was, f), f, panels.read_back(now, f)))
            break
    if k not in LIT:
        continue
    A, B = cells(was), cells(now)
    if [c['pn_part'] for c in A] != [c['pn_part'] for c in B]:
        bad.append('%s has other cells than one made new' % k)
        continue
    if not all(c.get('written') == 7.0 for c in A):
        bad.append('%s lost what was written on its cells' % k)
    worst = max(abs(val(x, i, t) - val(y, i, t)) for x, y in zip(A, B) for i in range(4) for t in np.arange(0, N + 1.01, 0.25))
    if worst > 1e-6:
        bad.append('%s: a cell is keyed %g away from one made new' % (k, worst))
if obs['hung'].parent != obs['T_gauge']:
    bad.append('the mark hung on the gauge is on %r' % (obs['hung'].parent.name if obs['hung'].parent else None))
for line in bad:
    print('RETIME BAD', line)
assert not bad, bad
print('RETIME OK', len(old))
''')
assert 'RETIME OK 7' in out, out[-2000:]
print('panels_retime ok')
