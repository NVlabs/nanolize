# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Boundary and geometry checks on panels. No render, network or model."""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import root, tree, blend

# Keep the memory limit in a separate process. A full-area outline need not allocate a 4x4 sample
# grid, as two or three 64-bit arrays, for the whole image. Compare coverage with the original.
raster = r"""
import numpy as np, resource, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from fitout import panels as p
used = int(Path('/proc/self/status').read_text().split('VmSize:')[1].split()[0]) * 1024
limit = used + 256 * 1024**2
resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
cov = p._fill(p._loop(p._rrect(1, 1, 2047, 2047, 100)), 2048, 2048)
assert cov.sum() == 4177174.5
"""
r = subprocess.run([sys.executable, '-B', '-c', raster, str(tree / 'kit')], capture_output=True, text=True, timeout=20)
failures = [] if not r.returncode else ['raster memory: ' + r.stderr.splitlines()[-1]]

script = root / 'checks.py'
script.write_text(r"""
import sys, json, bpy, math
import numpy as np
sys.path.insert(0, sys.argv[-2])
from fitout import panels as p
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.fps = 24
s.frame_end = 4
failed = []


def test(f):
    try:
        f()
    except Exception as e:
        failed.append(f.__name__ + ': ' + repr(e))


def refused(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('accepted')


# The three checks below were written by the reviewer to refuse a read-out at once. A set is built before its shot's
# frames are known (the scene still says 1 to 250 then), so the refusal comes where the frames are named
# (frames= or shot=); with no frames named only what the data covers is baked, the rest is dark, read_back
# refuses it, and stale() names it for the scene the file is saved with.
@test
def before_data():
    refused(lambda: p.display('matrix', ([4, 7], 24, 5), frames=(1, 4)))
    d = p.display('matrix', ([4, 7], 24, 5))
    refused(lambda: p.read_back(d, 1))
    assert p.read_back(d, 121).strip() == '4' and len(p.stale(s)) == 1, p.stale(s)
    bpy.data.objects.remove(d)


@test
def short_tail():
    refused(lambda: p.display('seg7', ([4, 7], 24), frames=(1, 4)))
    d = p.display('seg7', ([4, 7], 24), refresh_hz=0)
    refused(lambda: p.read_back(d, 3))
    assert p.read_back(d, 2).strip() == '7' and 'frame 3 has no data' in p.stale(s)[0], p.stale(s)
    bpy.data.objects.remove(d)


@test
def half_step():
    refused(lambda: p.display('matrix', ([1, 2], 12), refresh_hz=0, frames=(1, 4)))
    d = p.display('matrix', ([1, 2], 12), refresh_hz=0)
    refused(lambda: p.read_back(d, 4))
    bpy.data.objects.remove(d)
    # Negative pre-roll and endpoints that land on two real samples remain valid.
    d = p.display('matrix', (np.arange(7), 24, -1/24), frames=(0, 6), refresh_hz=0)
    assert [int(p.read_back(d, f)) for f in range(7)] == list(range(7))


@test
def bad_input():
    for x in [np.nan, np.inf, ([1, 2, float('nan'), 4], 24), ([1, 2], float('inf'))]:
        refused(lambda: p.display('matrix', x))


@test
def exact_threshold():
    for fps in (24, 30):
        v = np.ones(20000)
        v[::480//fps] = 0
        o = p.lamp()
        p.drive(o, (v, 480), above=0, shutter=0, frames=(1, 960), fps=fps)
        wrong = [i for i in range(1, 961) if p.read_back(o, i)]
        assert not wrong, (fps, len(wrong), wrong[:3])
    # A real fractional step is still interpolated.
    o = p.lamp()
    p.drive(o, ([0, 1, 2], 12), lo=0, hi=2, shutter=0)
    assert p.read_back(o, 2) == .25


@test
def mixed_format():
    d = p.display('lcd', {'n': 2., 'p': 12.34}, fmt=['N {n:d} P {p:.2f}', '{p:03d}/{p:.2f}'])
    assert [v.rstrip() for v in p.read_back(d, 1).splitlines()] == ['N 2 P 12.34', '012/12.34'], p.read_back(d, 1)
    d = p.display('matrix', -12.34, fmt='{0:d} {0:.2f}', cells=10)
    assert p.read_back(d, 1) == '-12 -12.34'


@test
def placard_default():
    for kw in [{}, {'stamped': {}}]:
        ob = p.placard(['ROOM 4'], seen_m=2, **kw)
        assert len(ob.children) == 4


@test
def named_formatter():
    d = p.display('matrix', {'p': 12.34, 'n': 2}, fmt=lambda n, p: '%d %.2f' % (n, p))
    assert p.read_back(d, 1).strip() == '2 12.34'


@test
def mixed_sources():
    class Data:
        t0, rate = 0, 24
        def __getitem__(self, name):
            assert name == 'pressure'
            return np.full(4, 100.)
    d = p.display('screen', [2, 'pressure'], data=Data())
    got = p.read_back(d, 1)
    assert float(got['pressure']) == 100 and float(got['CH 1']) == 2, got


@test
def screen_capacity():
    refused(lambda: p.display('screen', [1, 2, 3, 4, 5, 6]))


@test
def label_order():
    def ink(warm):
        p._faces.clear()
        if warm:
            p.face_of('sans').need(''.join(chr(i) for i in range(33, 127)))
        ob = p.label('STATION 1')
        return next(n.image.name for n in ob.active_material.node_tree.nodes if n.type == 'TEX_IMAGE')
    assert ink(False) == ink(True)


@test
def stencil_lines():
    ob = p.stencil('AA\nBB', cap_mm=8, seen_m=4, overspray=0)
    im = next(n.image for n in ob.active_material.node_tree.nodes if n.type == 'TEX_IMAGE')
    w, h = im.size
    pixels = np.empty(w*h*4, np.float32)
    im.pixels.foreach_get(pixels)
    mask = pixels.reshape(h, w, 4)[:, :, 0]
    assert (mask[h//2:] > .5).sum() > 250 and (mask[:h//2] > .5).sum() > 250


@test
def ink_across_tape():
    for overrun in [False, True]:
        ob = p.handwriting('PUMP 2 U/S', tape_mm=(70, 19), seen_m=1, overrun=overrun)
        assert bool(len(ob.children)) == overrun


@test
def panel_resolution():
    plate = p.panel([dict(kind='toggle', at=(0, 0), legend='PUMP')], seen_m=.1, wiring=False)
    assert p.note_of(p._child(plate, 'legend00'))['ppmm'] > 74.6


@test
def paint_color():
    p.panel([dict(kind='toggle', at=(0, 0))], finish=[.2, .3, .4])


@test
def autosize():
    plate = p.panel([dict(kind='toggle', at=(0, 0), legend='ISOLATE DISCHARGE')], title='ELECTRICAL SAFETY')
    width = p.note_of(plate)['size_mm'][0]
    for part in ('title', 'legend00'):
        o = p._child(plate, part)
        assert abs(o.location.x) * 2000 + p.note_of(o)['size_mm'][0] <= width, width


@test
def blink():
    for fps in (24, 30):
        o = p.lamp()
        p.drive(o, 1, shutter=.5, blink_hz=16 * fps, fps=fps, frames=(1, 960))
        assert all(abs(p.read_back(o, f) - .5) < .0001 for f in (1, 13, 500, 960))


@test
def screen_fits():
    d = p.display('screen', 1234567)
    assert p.read_back(d, 1)['CH 1'] == '1234567.00'
    for cell in p._cells(d):
        x, y, w, h = cell['pno']
        assert x >= 0 and y >= 0 and x+w <= 320 and y+h <= 240, list(cell['pno'])


@test
def physical_page():
    d = p.display('screen', 6, size_mm=(100, 30))
    s.frame_set(1)
    for ob in p._cells(d):
        _, y, _, h = ob['pno']
        target = (y + h / 2) * 30 / 240 - 15
        assert abs(1000 * ob.location.y - target) < .001, (ob.name, ob.location.y * 1000, target)
        assert abs(ob.dimensions.y * 1000 - h * 30 / 240) < .001


@test
def screen_names():
    d = p.display('screen', {'x': 2}, page=[dict(kind='value', ch='x', at=(i*80, 10)) for i in range(3)])
    readings = p.read_back(d, 1)
    assert list(readings.values()) == ['2', '2', '2'], readings


@test
def no_blank_tile():
    # The 5x7 table includes a full block. Inter in this library does not.
    if p.face_of('sans-bold').m.missing('█'):
        refused(lambda: p.display('screen', 1, page=[dict(kind='digits', ch=0, fmt='1█2', at=(8, 12))]))


@test
def mechanical_refresh():
    for kind, kw in [('gauge', dict(response_hz=None)), ('counter', {}), ('clock', {})]:
        d = p.display(kind, ([1, 2, 3, 4], 24), refresh_hz=1, seen_m=4, **kw)
        assert p.read_back(d, 1) == p.read_back(d, 4), (kind, p.read_back(d, 4))


@test
def latched_exposure():
    # A half-frame shutter opens 1/96 s before the centre and closes 1/96 s after it.
    # At 4 Hz a tick is exactly on f7. At 5 Hz a tick precedes f6 by 1/120 s.
    for hz, f, expected in ((4, 7, .5), (5, 6, .9)):
        d = p.display('seg7', (np.arange(12), 24), fmt='{:d}', digits=2, shutter=.5,
                      frames=(1, 12), refresh_hz=hz, seen_m=4)
        ob = p._cells(d)[-1]
        s.frame_set(f)
        now, other, mix, on = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())['pnv']
        assert now != other and abs(mix - expected) < 1e-6, (f, mix)


@test
def clock_carry():
    d = p.display('clock', start='11:59:59', tick=False, frames=(1, 25), seen_m=5)
    assert [p.read_back(d, f) for f in (12, 13, 14, 25)] == ['11:59:59', '00:00:00', '00:00:00', '00:00:00'], p.read_back(d, 13)


@test
def counter_carry():
    d = p.display('counter', ([0., 29.5, 99.5, 9999.5], 24), digits=5, seen_m=3)
    got = [p.read_back(d, f) for f in range(1, 5)]
    assert got == ['00000', '00030', '00100', '10000'], got


@test
def switch_steps():
    ob = p.toggle()
    p.set_state(ob, 'up', frame=6, move_frames=0)
    assert [p.read_back(ob, f) for f in (1, 5.9, 6)] == ['down', 'down', 'up']
    p.set_state(ob, 'down', frame=12)
    assert p.read_back(ob, 5.9) == 'down'
    try:
        p.set_state(ob, 'up', frame=8)
    except ValueError:
        pass
    assert p.read_back(ob, 12) == 'down'


@test
def broken_neighbour():
    class Broken:
        def screw(**kw):
            raise RuntimeError('broken screw')
    sys.modules['fitout.parts'] = Broken
    try:
        p.panel([dict(kind='toggle', at=(0, 0))])
    except RuntimeError as e:
        assert 'broken screw' in str(e)
    else:
        raise AssertionError('silent substitution')
    finally:
        del sys.modules['fitout.parts']


@test
def a_changed_font_is_refused():
    # The library's font files are pinned: a file that differs under the same name would set other letters in a rebuild.
    import os, shutil, tempfile
    rel, tmp = p.FACES['sans'], tempfile.mkdtemp()
    os.makedirs(os.path.dirname(os.path.join(tmp, rel)))
    shutil.copy(os.path.join(p.ASSETS, rel), os.path.join(tmp, rel))
    with open(os.path.join(tmp, rel), 'ab') as f:
        f.write(b'\0')
    was, p.ASSETS = p.ASSETS, tmp
    try:
        p.face_of('sans')
    except ValueError as e:
        assert 'not the one this kit was made with' in str(e), e
    else:
        raise AssertionError('a font file that differs from the pinned one was taken')
    finally:
        p.ASSETS = was
        shutil.rmtree(tmp)


@test
def screws_made_here_are_announced():
    # Where parts.py is not in the kit the panel makes simple screws of its own: it says so in a line and in its note.
    import contextlib, io
    kept = {k: sys.modules.pop(k) for k in ('fitout.parts', 'parts') if k in sys.modules}
    was, p.PARTS_PY = getattr(p, 'PARTS_PY', None), '/nowhere/parts.py'
    p._faces.pop('partslib', None)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            plate = p.panel([dict(kind='toggle', at=(0, 0))], wiring=False)
    finally:
        p.PARTS_PY = was
        p._faces.pop('partslib', None)
        sys.modules.update(kept)
    said = [l for l in out.getvalue().splitlines() if l.startswith('PANELS:') and 'parts.py' in l]
    assert len(said) == 1, out.getvalue()
    assert p.note_of(plate).get('screws_from') == 'panels', p.note_of(plate)


@test
def pointer_matches_ticks():
    plate = p.panel([dict(kind='rotary', at=(0, 0), positions=('OFF', 'A', 'B'), state='A', turn_deg=30)], wiring=False)
    s.frame_set(1)
    line = p._child(plate, 'line').matrix_world.translation.xy.normalized()
    mark = p._child(plate, 'tick00_A').matrix_world.translation.xy.normalized()
    assert (line-mark).length < .001, (tuple(line), tuple(mark))


@test
def rotated_hole():
    plate = p.panel([dict(kind='slider', at=(0, 0), turn_deg=90, travel_mm=100)])
    assert p.note_of(plate)['size_mm'][0] > 108, p.note_of(plate)['size_mm']
    assert abs(p._child(plate, 'body00').rotation_euler.z - math.pi/2) < .001


@test
def push_ink():
    cap = p._child(p.push(text='STOP'), 'cap')
    ink = next(o for o in cap.children if p.note_of(o).get('text') == 'STOP')
    # At 4 mm from the axis there is lettering on the outer two characters.
    # Intersect the actual surfaces along z at a radius where the cap rises above its centre.
    s.frame_set(1)
    from mathutils import Vector
    for x in (-.004, .004):
        def height(o):
            hit, point, _, _ = o.ray_cast(o.matrix_world.inverted() @ Vector((x, 0, .02)), (0, 0, -1))
            assert hit, o.name
            return (o.matrix_world @ point).z
        assert height(ink) > height(cap), (x, height(ink), height(cap))


with open(sys.argv[-1], 'w') as f:
    json.dump(failed, f)
""")
result = root / 'result.json'
blend(script, tree / 'kit', result)
failures += json.loads(result.read_text())
assert not failures, '\n'.join(failures)
print('PASS')
