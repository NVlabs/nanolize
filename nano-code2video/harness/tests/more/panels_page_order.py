# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A page of a screen is painted in the order it is written (kit/fitout/panels.py).

A screen's page may put a figure on a field that follows a channel: a large white digit on a band that comes on
with a warning. Both are cells that give light, and until this test every cell of a page lay in one plane: the
render took the digit and the band half each, and the digit was a pale shape in its field. So a page is written
back to front: the cells of an item lie in front of the cells of every item written before it, all of them in
front of the standing picture, and none further out than a tenth of a millimetre (the cover glass is nearer than
that to nothing). The read-out must still read back as its channel."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

MAKE = root / 'pn_order.py'
MAKE.write_text(r'''
import bpy, sys, json
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0] + '/fitout')
import numpy as np
import panels
s = bpy.context.scene
s.frame_start, s.frame_end, s.render.fps = 1, 4, 24
v = (np.full(48, 7.0), 24.0, 0.0)
page = [dict(kind='box', box=(0, 0, 320, 12), color='grey'),
        dict(kind='band', ch='g', name='field', above=1.0, text='', box=(96, 24, 128, 160), color='blue'),
        dict(kind='digits', ch='g', name='g', fmt='{:.0f}', width=1, at=(160, 20), size=130, align='center'),
        dict(kind='lamp', ch='g', name='dot', above=1.0, at=(150, 90), size=20, color='red'),
        dict(kind='bar', ch='g', name='bar', lo=0, hi=10, box=(10, 200, 300, 14), n=10)]
d = panels.display('screen', {'g': v}, page=page, refresh_hz=0, name='T_order')
bpy.context.view_layer.update()
inv = d.matrix_world.inverted()
z = lambda ob: float((inv @ ob.matrix_world).translation.z)
out = dict(z={n: sorted(z(c) for c in panels._cells(d, n)) for n in ('field', 'g', 'dot', 'bar')},
           page=z(panels._child(d, 'page')), read=panels.read_back(d, 2))
json.dump(out, open(a[1], 'w'))
print('ORDER MADE')
''')

log = blend(MAKE, tree / 'kit', root / 'order.json')
assert 'ORDER MADE' in log, log[-3000:]
E = json.loads((root / 'order.json').read_text())
z = E['z']
assert E['read'] == {'field': True, 'g': '7', 'dot': True, 'bar': 7}, E['read']
assert E['page'] < z['field'][0], ('the cells lie in front of the standing picture', E['page'], z['field'])
for back, front in (('field', 'g'), ('g', 'dot'), ('dot', 'bar')):
    assert z[back][-1] + 2e-6 < z[front][0], ('an item written later lies in front: %s then %s' % (back, front), z[back], z[front])
assert z['bar'][-1] - E['page'] < 1e-4, ('no cell stands further out than a tenth of a millimetre', z['bar'][-1] - E['page'])
print('a page of four items: steps of %.1f um between them, the last %.1f um in front of the picture' % (
    (z['g'][0] - z['field'][0]) * 1e6, (z['bar'][-1] - E['page']) * 1e6), flush=True)
print('PASS')
