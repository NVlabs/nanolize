# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Read-outs that follow data (kit/fitout/panels.py): what the file shows is what the data says, on every frame.

A scene gives a read-out a channel of numbers; panels writes keys into the file and the farm renders the file
with Python off. So the test is about the file: for every kind of read-out (seven segments as LED and as liquid
crystal, a dot matrix, a character LCD of two rows fed by two named channels, an LED bar, a colour screen with
figures, a labelled value, a bar, a row of lamps, a lamp and a blinking warning band, a needle gauge, a counter
of number drums, a clock with hands and one with digits) and for a lamp, a switch and a knob that follow a
channel, `panels.read_back` is asked what is shown on each of thirty frames of a shot that has forty-eight
frames of earlier shots before it, and the answer is held against the channel worked out here, without panels:
the value at (48 + f - 1) / 24 seconds, taken at the read-out's last refresh, formatted, right-aligned, and
replaced by dashes where it is longer than its field. The channel changes after the first frame and again on
the last, goes below zero and beyond the field. Then the file is saved, opened in a new Blender with scripts
off, and every answer must be the same again; and there Blender's own evaluation of the scene (what a render
uses) must give the same glyph numbers and the same needle angle, with no script at all."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

COMMON = r'''
import bpy, sys, json, math
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0] + '/fitout')
import numpy as np
import panels
FB, FPS, N, RATE, T0 = 48, 24.0, 30, 120.0, 2.0
KINDS = ['seg', 'seg_int', 'seg_lcd', 'seg_latch', 'matrix', 'lcd', 'bar', 'screen', 'gauge', 'counter', 'clock', 'clock_digits', 'lamp', 'knob', 'toggle']


def read_all(objs):
    got = {}
    for k in KINDS:
        got[k] = [panels.read_back(objs[k], f) for f in range(1, N + 1)]
    return got
'''

MAKE = root / 'pn_make.py'
MAKE.write_text(COMMON + r'''
s = bpy.context.scene
s.frame_start, s.frame_end, s.render.fps = 1, N, 24
# one value per frame, each held for the five samples of its frame; hundredths that never end in 0 or 5, so that
# no value sits on the edge of a rounding
A = [-12.34, -3.21, 0.46, 0.46, 0.46, 7.92, 99.87, 1234.56, 123456.78, -99999.94]
rng = np.random.default_rng(7)
while len(A) < N - 2:
    A.append((int(rng.integers(-5000, 15000)) * 10 + int(rng.choice([1, 2, 3, 4, 6, 7, 8, 9]))) / 1000.0 * 10)
A = [round(v, 2) for v in A] + [41.27, 41.38]
B = [round((int(rng.integers(0, 1000)) * 10 + int(rng.choice([1, 2, 3, 4, 6, 7, 8, 9]))) / 100.0, 2) for _ in range(N)]
B[0], B[1], B[-2], B[-1] = 3.21, 97.64, 55.13, 12.87
C = [4126.3 + 0.7 * i + (0.04 if i % 2 else 0.01) for i in range(N)]
C[3], C[4] = -1.26, 99999.84
ch = {k: np.repeat(np.array(v), 5) for k, v in (('a', A), ('b', B), ('c', C))}
for k in ch:
    ch[k] = np.concatenate([ch[k], ch[k][-1:]])
src = {k: (v, RATE, T0) for k, v in ch.items()}
kw = dict(frames=(1, N), fps=FPS, frames_before=FB, first_frame=1, seen_m=2.0)
D = {}
D['seg'] = panels.display('seg7', src['a'], fmt='{:6.1f}', digits=6, refresh_hz=0, name='T_seg', **kw)
D['seg_int'] = panels.display('seg7', src['b'], fmt='{:d}', digits=3, color='green', refresh_hz=0, at=(0.1, 0, 0), name='T_seg_int', **kw)
D['seg_lcd'] = panels.display('seg7', src['a'], fmt='{:6.1f}', digits=6, tech='lcd', refresh_hz=0, response_s=0, at=(0.2, 0, 0), name='T_seg_lcd', **kw)
D['seg_latch'] = panels.display('seg7', src['b'], fmt='{:5.1f}', digits=4, at=(0.3, 0, 0), name='T_seg_latch', **kw)        # its own habit: 5 a second
D['matrix'] = panels.display('matrix', src['a'], fmt='P{:+07.1f}', cells=8, refresh_hz=0, at=(0, 0.1, 0), name='T_matrix', **kw)
D['lcd'] = panels.display('lcd', {'a': src['a'], 'b': src['b']}, fmt=['A {a:9.2f}', 'B {b:9.0f} %'], refresh_hz=0, response_s=0, at=(0.1, 0.1, 0), name='T_lcd', **kw)
D['bar'] = panels.display('bar', src['b'], lo=0, hi=100, segments=10, at=(0.2, 0.1, 0), name='T_bar', **kw)
page = [dict(kind='text', text='UNIT 2', at=(8, 6), size=9),
        dict(kind='digits', ch='a', fmt='{:6.1f}', at=(312, 30), size=40, align='right'),
        dict(kind='value', ch='b', fmt='{:5.1f}', label='LEVEL', unit='%', at=(8, 100), size=16),
        dict(kind='bar', ch='b', name='b.bar', lo=0, hi=100, box=(8, 150, 300, 10), n=20),
        dict(kind='lamps', ch='b', name='b.lamps', lo=0, hi=100, box=(8, 170, 120, 9), n=8),
        dict(kind='lamp', ch='a', name='a.lamp', above=20.0, at=(200, 170), size=9, label='RUN'),
        dict(kind='band', ch='a', name='a.band', below=20.0, text='LOW', box=(0, 200, 320, 40), blink_hz=6)]
D['screen'] = panels.display('screen', src, page=page, refresh_hz=0, at=(0, 0.2, 0), name='T_screen', **kw)
D['gauge'] = panels.display('gauge', src['b'], lo=10, hi=90, response_hz=None, at=(0.1, 0.2, 0), name='T_gauge', **kw)
D['counter'] = panels.display('counter', src['c'], digits=5, decimals=1, at=(0.2, 0.2, 0), name='T_counter', **kw)
D['clock'] = panels.display('clock', start='23:59:58', at=(0.3, 0.2, 0), name='T_clock', **kw)
D['clock_digits'] = panels.display('clock', style='digits', start='23:59:58', at=(0.3, 0.3, 0), name='T_clock_digits', **kw)
D['lamp'] = panels.lamp('red', at=(0, 0.3, 0), name='T_lamp')
D['knob'] = panels.knob(at=(0.1, 0.3, 0), name='T_knob')
D['toggle'] = panels.toggle(at=(0.2, 0.3, 0), name='T_toggle')
dk = dict(frames=(1, N), fps=FPS, frames_before=FB, shutter=0.0)
panels.drive(D['lamp'], src['a'], above=20.0, **dk)
panels.drive(D['knob'], src['b'], lo=0, hi=100, **dk)
panels.drive(D['toggle'], src['b'], above=50.0, **dk)
# a gauge whose needle has mass: it lags and settles
step = (np.concatenate([np.full(60, 20.0), np.full(600, 80.0)]), RATE, T0)
lag = panels.display('gauge', step, lo=0, hi=100, response_hz=4.0, zeta=0.7, at=(0.3, 0.1, 0), name='T_lag', **kw)
out = dict(A=A, B=B, C=C, got=read_all(D), lag=[panels.read_back(lag, f) for f in range(1, N + 1)],
           notes={k: panels.note_of(v) for k, v in D.items()})
bpy.ops.wm.save_as_mainfile(filepath=a[1])
json.dump(out, open(a[2], 'w'))
print('PANELS MADE')
''')

AGAIN = root / 'pn_again.py'
AGAIN.write_text(COMMON + r'''
s = bpy.context.scene
objs = {k: bpy.data.objects['T_' + k] for k in KINDS}
out = dict(got=read_all(objs), autoexec=bool(bpy.app.autoexec_fail) or bpy.context.preferences.filepaths.use_scripts_auto_execute,
           drivers=sum(len(ad.drivers) for ad in (o.animation_data for o in bpy.data.objects) if ad), texts=len(bpy.data.texts))
# what a render would use: Blender's own evaluation at a frame, read without panels
raw = {'seg': [], 'gauge': [], 'matrix': []}
cells = sorted([o for o in objs['seg'].children if 'pn_cell' in o.keys()], key=lambda o: o['pn_cell'])
mcells = sorted([o for o in objs['matrix'].children if 'pn_cell' in o.keys()], key=lambda o: o['pn_cell'])
needle = [o for o in objs['gauge'].children if o.get('pn_part') == 'needle'][0]
for f in range(1, N + 1):
    s.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    raw['seg'].append([int(round(o.evaluated_get(dg)['pnv'][0])) for o in cells])
    raw['matrix'].append([int(round(o.evaluated_get(dg)['pnv'][0])) for o in mcells])
    raw['gauge'].append(float(needle.evaluated_get(dg).rotation_euler[2]))
out['raw'] = raw
json.dump(out, open(a[1], 'w'))
print('PANELS READ AGAIN')
''')

log = blend(MAKE, tree / 'kit', root / 'pn.blend', root / 'pn.json')
assert 'PANELS MADE' in log, log[-3000:]
E = json.loads((root / 'pn.json').read_text())
A, B, C, G = E['A'], E['B'], E['C'], E['got']
N = 30
SEG = ' 0123456789-_=AbCcdEFGHhIJLnoPrtUuy\u00b0:'


def seg(s, digits):
    cells = len(s) - s.count('.')
    return '-' * digits if cells > digits else ' ' * (digits - cells) + s


def field(s, cells, right=True):
    return '-' * cells if len(s) > cells else s.rjust(cells) if right else s.ljust(cells)


def latched(v, f, hz):
    """The value of frame f's last refresh: refreshes fall on whole multiples of 1 / hz seconds of the film."""
    t = int((48 + f - 1) / 24.0 * hz + 1e-6) / hz
    i = int(round((t - 2.0) * 24.0 - 0.4999))          # the frame whose value holds at that second
    return v[max(0, i)]


bad = []
for f in range(1, N + 1):
    a, b, c = A[f - 1], B[f - 1], C[f - 1]
    want = {
        'seg': seg('{:6.1f}'.format(a), 6),
        'seg_int': seg('{:d}'.format(int(b + 0.5)), 3),
        'seg_lcd': seg('{:6.1f}'.format(a), 6),
        'seg_latch': seg('{:5.1f}'.format(latched(B, f, 5.0)), 4),
        'matrix': field('P{:+07.1f}'.format(a), 8),
        'lcd': field('A {:9.2f}'.format(a), 16, False) + '\n' + field('B {:9.0f} %'.format(b), 16, False),
        'bar': int(min(1.0, max(0.0, b / 100.0)) * 10 + 0.5),
        'counter': (lambda d: d[:4] + '.' + d[4:])('%05d' % (int(__import__('math').floor(c * 10 + 0.5)) % 100000)),
        'lamp': 1.0 if a > 20.0 else 0.0,
    }
    for k, w in want.items():
        if G[k][f - 1] != w:
            bad.append((f, k, G[k][f - 1], w))
    sc = G['screen'][f - 1]
    wsc = {'a': field('{:6.1f}'.format(a), 6), 'b': field('{:5.1f}'.format(b), 5), 'b.bar': int(b / 100.0 * 20 + 0.5), 'b.lamps': int(b / 100.0 * 8 + 0.5),
           'a.lamp': a > 20.0, 'a.band': a < 20.0 and int((48 + f - 1) / 24.0 * 12 + 1e-6) % 2 == 0}
    if sc != wsc:
        bad.append((f, 'screen', sc, wsc))
    g = min(max((b - 10) / 80.0, -0.03), 1.03) * 80.0 + 10
    if abs(G['gauge'][f - 1] - g) > 0.02:
        bad.append((f, 'gauge', G['gauge'][f - 1], g))
    if abs(G['knob'][f - 1] - b / 100.0) > 1e-3:
        bad.append((f, 'knob', G['knob'][f - 1], b / 100.0))
    sec = 86398 + (48 + f - 1) // 24                    # the film's second, from 23:59:58
    hms = lambda s, h12: '%02d:%02d:%02d' % ((s // 3600) % (12 if h12 else 24), s // 60 % 60, s % 60)
    if G['clock_digits'][f - 1] != hms(sec % 86400, False):
        bad.append((f, 'clock_digits', G['clock_digits'][f - 1], hms(sec % 86400, False)))
    frac = ((48 + f - 1) % 24) / 24.0
    hand = sec + (1 if frac >= 0.97 else 0)             # the hand reaches the next second a moment before it
    if G['clock'][f - 1] != hms(hand % 86400, True):
        bad.append((f, 'clock', G['clock'][f - 1], hms(hand % 86400, True)))
    # a switch has moved by the third frame after its channel crossed
    if f >= 3 and len({B[j] > 50.0 for j in (f - 3, f - 2, f - 1)}) == 1 and G['toggle'][f - 1] != ('up' if b > 50.0 else 'down'):
        bad.append((f, 'toggle', G['toggle'][f - 1], b))
assert not bad, ('what is shown is not what the data says', len(bad), bad[:12])
assert G['seg'][0] != G['seg'][1] and G['seg'][-1] != G['seg'][-2], ('the data changes after the first frame and on the last', G['seg'][:2], G['seg'][-2:])
assert G['seg'][8] == '------' and G['seg'][9] == '------' and G['seg'][0] == '  -12.3', ('overflow shows dashes, a negative number its sign', G['seg'][:10])
lag = E['lag']
# the channel steps from 20 to 80 at 2.5 s, which is frame 13: the needle is still near 20 there, on its way a frame
# later, a little beyond 80 after that (it has mass and little damping), and at rest on 80 at the end
assert abs(lag[11] - 20.0) < 0.01 and lag[12] < 30.0 and lag[12] < lag[13] < lag[14] and lag[13] < 60.0, ('a needle with mass lags', lag)
assert 80.5 < max(lag) < 84.0 and abs(lag[-1] - 80.0) < 0.05, ('a needle with mass goes a little too far and settles', lag)
print('made: 15 things read back on 30 frames; needle with mass, frames 12 to 20:', [round(v, 1) for v in lag[11:20]], flush=True)

log = blend(AGAIN, tree / 'kit', root / 'pn2.json', src=str(root / 'pn.blend'))
assert 'PANELS READ AGAIN' in log, log[-3000:]
R = json.loads((root / 'pn2.json').read_text())
assert R['got'] == G, ('the saved file reads back as it did when it was made', [k for k in G if R['got'][k] != G[k]])
assert not R['autoexec'] and R['drivers'] == 0 and R['texts'] == 0, ('the file needs no script', R['autoexec'], R['drivers'], R['texts'])
for f in range(1, N + 1):
    s = ''.join(SEG[c % 64] + ('.' if c >= 64 else '') for c in R['raw']['seg'][f - 1])
    assert s == G['seg'][f - 1], ('the evaluated scene holds the glyphs', f, s, G['seg'][f - 1])
    m = ''.join(chr(c + 32) for c in R['raw']['matrix'][f - 1])
    assert m == G['matrix'][f - 1], ('the evaluated scene holds the characters', f, m, G['matrix'][f - 1])
    import math
    g = 10 + (225.0 - math.degrees(R['raw']['gauge'][f - 1])) / 270.0 * 80.0
    assert abs(g - G['gauge'][f - 1]) < 1e-3, ('the evaluated scene holds the needle', f, g, G['gauge'][f - 1])
print('saved, opened with scripts off: the same on every frame; Blender\'s own evaluation gives the same glyphs and needle', flush=True)
print('PASS')
