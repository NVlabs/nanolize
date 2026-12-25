# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A panel in a saved file (kit/fitout/panels.py): the farm opens it with scripts off and has nothing but the file.

A small panel is built: a plate with a toggle, a rocker, a push button, a breaker, a rotary switch, a knob, a
slider, a key switch, a guarded switch, two sockets, three lamps (one follows a channel and blinks), a
seven-segment read-out and a needle gauge sunk into the plate, legends, a group line, screws and the wiring
behind. A switch is thrown by a key on frame 6. The file is saved and opened in another Blender with scripts
off, in a folder where neither the kit nor the library can be reached, and nothing of panels is imported:
- the file refers to no other file: no library, no font, no picture that is not packed; every picture has its
  pixels; there is no text block, no driver, no script node;
- the plate has its holes: the area of its face is the rectangle less one hole for every control and screw;
- the keys do their work in Blender's own evaluation: the thrown switch's lever stands on the other side after
  frame 6, the blinking lamp's light is 0 and 1 on the frames the channel says, the read-out's cells hold other
  glyphs on a frame where the data is other;
- a tiny render on the CPU (96 x 54, the read-out alone in the frame) shows red light on a frame, the same
  picture on a frame where the data is the same, and another picture on a frame where it is not."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

MAKE = root / 'pn_panel.py'
MAKE.write_text(r'''
import bpy, sys, json, math
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0] + '/fitout')
import numpy as np
import panels
s = bpy.context.scene
s.frame_start, s.frame_end, s.render.fps = 1, 12, 24
flow = (np.repeat(np.array([12.3, 12.3, 12.3, 47.8, 47.8, 47.8, 47.8, 47.8, 3.1, 3.1, 3.1, 3.1, 3.1]), 1), 24.0)
fault = (np.array([0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1], float), 24.0)
L = [dict(kind='display', show='seg7', channels=flow, fmt='{:5.1f}', digits=4, refresh_hz=0, seen_m=2.0, at=(-60, 40), legend='FLOW'),
     dict(kind='display', show='gauge', channels=flow, lo=0, hi=50, response_hz=None, seen_m=2.0, at=(50, 40), legend='PRESS'),
     dict(kind='lamp', color='green', state='on', at=(-90, 0), legend='RUN'),
     dict(kind='lamp', color='red', at=(-70, 0), legend='FAULT'),
     dict(kind='lamp', color='amber', lens='flat', at=(-50, 0), legend='STBY'),
     dict(kind='toggle', state='down', at=(-25, 0), legend='1', ends=('ON', 'OFF')),
     dict(kind='rocker', at=(0, 0), legend='LIGHT'),
     dict(kind='push', color='red', text='STOP', at=(25, 0), legend='STOP'),
     dict(kind='breaker', rating='10', state='tripped', at=(50, 0), legend='PUMP'),
     dict(kind='rotary', positions=('OFF', 'MAN', 'AUTO'), state='MAN', at=(-80, -45), legend='MODE'),
     dict(kind='knob', state=0.25, at=(-40, -45), legend='GAIN', scale=True),
     dict(kind='key', at=(0, -45), legend='LOCK'),
     dict(kind='guarded', at=(30, -42), legend='DUMP'),
     dict(kind='socket', style='banana', at=(60, -45), legend='V+'),
     dict(kind='socket', style='bnc', at=(80, -45), legend='SIG'),
     dict(kind='slider', state=0.4, travel_mm=45, at=(100, -10), legend='TRIM'),
     dict(kind='label', text='UNIT 2', at=(0, 62), cap_mm=3.0, seen_m=2.0)]
P = panels.panel(L, size_mm=(240, 160), title='PUMP STATION', groups=[dict(text='STATUS', items=[2, 3, 4])], name='PANEL', seed=2)
names = list(P['pn_items'])
ob = lambda i: bpy.data.objects[names[i]]
panels.drive(ob(3), fault, blink_hz=6.0, shutter=0.0)
panels.set_state(ob(5), 'up', frame=6)
note = panels.note_of(P)
cuts = [list(bpy.data.objects[n]['pn_cut']) for n in names if 'pn_cut' in bpy.data.objects[n].keys()]
hole = sum(math.pi * c[0] ** 2 / 4 if len(c) == 1 else c[0] * c[1] - (4 - math.pi) * 0.8 ** 2 for c in cuts) + note['screws'] * math.pi * 2.1 ** 2
out = dict(note=note, names=names, hole_mm2=hole, cuts=len(cuts),
           states={names[i]: panels.read_back(ob(i), 3) for i in (5, 6, 7, 8, 9, 11, 12)}, knob=panels.read_back(ob(10), 3), slider=panels.read_back(ob(15), 3),
           toggle=[panels.read_back(ob(5), f) for f in (1, 3, 4, 6, 9)], lamp=[panels.read_back(ob(3), f) for f in range(1, 13)],
           seg=[panels.read_back(ob(0), f) for f in range(1, 13)], parts_lib=panels._parts_lib() is not None)
# the camera for the tiny render: the read-out alone
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
s.collection.objects.link(cam)
cam.location, cam.rotation_euler, cam.data.lens = (-0.06, 0.04, 0.11), (0, 0, 0), 50
s.camera = cam
w = bpy.data.worlds.new('w')
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[1].default_value = 0.2
s.world = w
bpy.ops.wm.save_as_mainfile(filepath=a[1])
json.dump(out, open(a[2], 'w'))
print('PANEL MADE')
''')

CHECK = root / 'empty' / 'pn_check.py'
CHECK.parent.mkdir()
CHECK.write_text(r'''
import bpy, sys, json, math, os
a = sys.argv[sys.argv.index('--') + 1:]
import numpy as np
assert not any('fitout' in p or p.rstrip('/').endswith('kit') for p in sys.path), sys.path
assert 'panels' not in sys.modules
s = bpy.context.scene
out = dict(libraries=len(bpy.data.libraries), texts=len(bpy.data.texts), fonts=[f.filepath for f in bpy.data.fonts],
           unpacked=[i.name for i in bpy.data.images if i.type == 'IMAGE' and i.packed_file is None],
           paths=[i.filepath for i in bpy.data.images if i.type == 'IMAGE' and i.filepath and os.path.exists(bpy.path.abspath(i.filepath))],
           images=len([i for i in bpy.data.images if i.type == 'IMAGE']))
empty = []
for i in bpy.data.images:
    if i.type == 'IMAGE':
        px = np.empty(i.size[0] * i.size[1] * 4, np.float32)
        i.pixels.foreach_get(px)
        if not i.has_data or i.size[0] < 2 or px.max() <= 0:
            empty.append(i.name)
out['empty'] = empty
ids = list(bpy.data.objects) + list(bpy.data.materials) + list(bpy.data.meshes) + list(bpy.data.curves) + [m.node_tree for m in bpy.data.materials if m.node_tree]
out['drivers'] = sum(len(i.animation_data.drivers) for i in ids if i.animation_data)
out['script_nodes'] = sum(1 for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes if n.type == 'SCRIPT')
out['autoexec'] = bpy.context.preferences.filepaths.use_scripts_auto_execute
plate = [o for o in bpy.data.objects if o.get('pn_part') == 'plate' and o.parent and o.parent.name == 'PANEL'][0]
out['face_mm2'] = sum(p.area for p in plate.data.polygons if p.normal.z > 0.99 and abs(p.center.z) < 1e-6) * 1e6
names = json.load(open(a[0]))['names']
from mathutils import Vector
# A few missed holes fit inside the tolerance on total area. Check the actual
# plate for an opening at each cut and solid material just outside the cut.
def solid(x, y):
    return plate.ray_cast(Vector((x, y, .01)), Vector((0, 0, -1)))[0]

for name in names:
    item = bpy.data.objects[name]
    if 'pn_cut' in item:
        x, y, _ = item.location
        assert not solid(x, y), ('missing cut for', name)
        assert solid(x + item['pn_cut'][0] * .0005 + .0005, y), ('open rim for', name)
for screw in plate.parent.children:
    if screw.get('pn_part', '').startswith('screw'):
        x, y, _ = screw.location
        assert not solid(x, y) and solid(x + .0026, y), ('wrong screw hole', screw.name)
lever = [o for o in bpy.data.objects[names[5]].children_recursive if o.get('pn_part') == 'lever'][0]
glow = [o for o in bpy.data.objects[names[3]].children_recursive if o.get('pn_part') == 'glow'][0]
cells = sorted([o for o in bpy.data.objects[names[0]].children if 'pn_cell' in o.keys()], key=lambda o: o['pn_cell'])
ev = dict(lever=[], lamp=[], cells=[])
for f in range(1, 13):
    s.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    ev['lever'].append(float(lever.evaluated_get(dg).rotation_euler[0]))
    ev['lamp'].append(float(glow.evaluated_get(dg)['pnv'][3]))
    ev['cells'].append([int(round(c.evaluated_get(dg)['pnv'][0])) for c in cells])
out['ev'] = ev
# a tiny render of the read-out on three frames
s.render.engine = 'CYCLES'
s.cycles.device = 'CPU'
s.cycles.samples, s.cycles.use_denoising, s.cycles.use_adaptive_sampling = 12, False, False
s.cycles.max_bounces = 3
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 96, 54, 100
s.render.image_settings.file_format = 'PNG'
s.view_settings.view_transform = 'Standard'
pics = {}
for f in (2, 3, 5):
    s.frame_set(f)
    s.render.filepath = a[1] + '_%d.png' % f
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(s.render.filepath)
    px = np.empty(96 * 54 * 4, np.float32)
    img.pixels.foreach_get(px)
    pics[f] = px.reshape(54, 96, 4)[..., :3]
red = lambda p: int(((p[..., 0] > 0.5) & (p[..., 1] < 0.35)).sum())
out['render'] = dict(red=[red(pics[f]) for f in (2, 3, 5)], same=float(np.abs(pics[2] - pics[3]).mean()), other=float(np.abs(pics[2] - pics[5]).mean()),
                     mean=float(pics[2].mean()))
json.dump(out, open(a[2], 'w'))
print('PANEL CHECKED')
''')

log = blend(MAKE, tree / 'kit', root / 'panel.blend', root / 'panel.json')
assert 'PANEL MADE' in log, log[-3000:]
E = json.loads((root / 'panel.json').read_text())
n = E['note']
assert n['items'] == 17 and E['cuts'] == 16 and n['holes'] == 16 + n['screws'] and n['screws'] in (4, 6), n
assert E['states'] == {E['names'][5]: 'down', E['names'][6]: 'off', E['names'][7]: 'out', E['names'][8]: 'tripped', E['names'][9]: 'MAN',
                       E['names'][11]: 'off', E['names'][12]: 'safe'}, E['states']
assert abs(E['knob'] - 0.25) < 1e-4 and abs(E['slider'] - 0.4) < 1e-4, (E['knob'], E['slider'])
assert E['toggle'] == ['down', 'down', 'down', 'up', 'up'], ('a switch thrown by a key on frame 6', E['toggle'])
want_lamp = [1.0 if (f - 1) >= 4 and int((f - 1) / 24.0 * 12 + 1e-6) % 2 == 0 else 0.0 for f in range(1, 13)]
assert E['lamp'] == want_lamp, ('a lamp that blinks six times a second while its channel is on', E['lamp'], want_lamp)
assert E['seg'][:3] == [' 12.3'] * 3 and E['seg'][3:8] == [' 47.8'] * 5 and E['seg'][8:] == ['  3.1'] * 4, E['seg']
print('panel: %d things, %d holes, %d screws (from parts: %s), plate %d triangles' % (n['items'], n['holes'], n['screws'], E['parts_lib'], n['tris']), flush=True)

log = blend(CHECK, root / 'panel.json', root / 'tiny', root / 'check.json', src=str(root / 'panel.blend'), cwd=root / 'empty')
assert 'PANEL CHECKED' in log, log[-3000:]
C = json.loads((root / 'check.json').read_text())
assert C['libraries'] == 0 and C['texts'] == 0 and C['drivers'] == 0 and C['script_nodes'] == 0, C
assert all(f in ('', '<builtin>') for f in C['fonts']), ('the file refers to a font file', C['fonts'])
assert C['images'] > 20 and not C['unpacked'] and not C['empty'] and not C['paths'], ('every picture is in the file and has its pixels', C['unpacked'], C['empty'], C['paths'])
face = 240.0 * 160.0 - E['hole_mm2']
assert abs(C['face_mm2'] - face) < 0.012 * 240.0 * 160.0, ('the face of the plate is the rectangle less its holes', C['face_mm2'], face)
ev = C['ev']
assert ev['lever'][0] > 0.2 and ev['lever'][2] > 0.2 and ev['lever'][5] < -0.2 and ev['lever'][11] < -0.2, ('the thrown lever', ev['lever'])
assert ev['lamp'] == want_lamp, ('the blinking lamp in the evaluated scene', ev['lamp'])
assert ev['cells'][1] == ev['cells'][2] and ev['cells'][2] != ev['cells'][4] and ev['cells'][4] != ev['cells'][9], ev['cells']
r = C['render']
assert min(r['red']) >= 12, ('the read-out gives red light in the tiny render', r)
assert r['same'] < 0.004 and r['other'] > 4 * r['same'] + 0.004, ('the same data gives the same picture, other data another', r)
print('opened with scripts off and nothing else in reach: %d pictures packed, no drivers; evaluated lever %.2f -> %.2f; tiny render red pixels %s, '
      'difference same data %.4f, other data %.4f' % (C['images'], ev['lever'][0], ev['lever'][-1], r['red'], r['same'], r['other']), flush=True)
print('PASS')
