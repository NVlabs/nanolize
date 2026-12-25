# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Type on things (kit/fitout/panels.py): sharp enough for where the camera goes, never mirrored or stretched,
the same every time it is built.

A label that turns soft in a close-up, a word seen in a mirror, or a sticker stretched to fit its rectangle
says "rendered" at once; and a build that gives other pictures on its second run cannot be repeated on the farm.
In Blender, on a CPU:
- every kind of type (silk-screened, embossed tape, printed strip, engraved, placard, sticker, stencil,
  handwriting) is made for a camera that comes as near as 30 cm and for one that stays 5 m away. Its picture
  must have at least the texels the rule `panels.ppmm` asks for (two for every pixel of a 3840 frame at that
  distance, and never fewer than 24 in the height of a capital), unless its longest side is at the 8192 cap;
- the picture has the proportions of the thing it lies on (within one texel), so nothing is stretched;
- the letter F, made in five kinds, has its ink where an F has it (left and top) in the picture as the camera
  sees it: the mesh's own coordinates are followed from the picture to the surface, so a flipped picture or a
  flipped surface both fail;
- words the font cannot set are refused with a sentence instead of being set as empty boxes;
- `panels.legends` gives the asked number of plausible legends, the same for the same seed;
- two builds in two Blender processes give the same picture names (they are named by their content), the same
  notes and the same keys of a read-out; the same label made twice in one build shares one picture."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

MAKE = root / 'pn_type.py'
MAKE.write_text(r'''
import bpy, sys, json, hashlib
a = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, a[0] + '/fitout')
import numpy as np
import panels
s = bpy.context.scene
s.frame_start, s.frame_end, s.render.fps = 1, 12, 24
out = {'things': [], 'F': {}}


def picture(ob):
    """The largest picture a thing's materials use (its sheet of type)."""
    imgs = [n.image for o in [ob] + list(ob.children) if o.data for m in o.data.materials for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]
    return max(imgs, key=lambda i: i.size[0] * i.size[1])


def facts(name, ob, seen):
    n = panels.note_of(ob)
    img = picture(ob)
    out['things'].append(dict(name=name, seen=seen, cap=n.get('cap_mm'), size=n['size_mm'], ppmm=n['ppmm'], px=list(img.size), image=img.name,
                              rule=panels.ppmm(n['cap_mm'], seen), packed=img.packed_file is not None))


def seen_as(ob):
    """The ink of a thing as an array the way a camera in front of it sees it: row 0 at the top, column 0 at the
    left. Read through the mesh's own coordinates: where the picture's (u, v) lies on the surface."""
    img = picture(ob)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    me = [o for o in [ob] + list(ob.children) if o.data and any(n.type == 'TEX_IMAGE' and n.image == img for m in o.data.materials for n in m.node_tree.nodes)][0].data
    uv = me.uv_layers[0].data
    top = [p for p in me.polygons if p.normal.z > 0.9]
    pts = [(me.vertices[me.loops[li].vertex_index].co, uv[li].uv) for p in top for li in p.loop_indices]
    xs, ys = np.array([c.x for c, _ in pts]), np.array([c.y for c, _ in pts])
    us, vs = np.array([u.x for _, u in pts]), np.array([u.y for _, u in pts])
    du = np.corrcoef(xs, us)[0, 1]                    # +1: u grows to the right of the surface
    dv = np.corrcoef(ys, vs)[0, 1]                    # +1: v grows upwards on the surface
    arr = px[::-1] if dv > 0 else px                   # the picture's row 0 is its bottom row
    arr = arr if du > 0 else arr[:, ::-1]
    return arr, float(du), float(dv)


def ink_of(kind, arr):
    if kind in ('silk', 'engrave', 'stencil'):
        return arr[..., 0] * (arr[..., 3] if kind == 'engrave' else 1.0) if kind != 'engrave' else arr[..., 3]
    if kind == 'embossed':
        return arr[..., 0]
    return 1.0 - arr[..., :3].mean(axis=2)             # dark type on a light strip


kinds = {
    'silk': lambda t, sm, **k: panels.label(t, cap_mm=2.5, seen_m=sm, wear=0.0, **k),
    'embossed': lambda t, sm, **k: panels.label(t, kind='embossed', cap_mm=3.4, seen_m=sm, **k),
    'strip': lambda t, sm, **k: panels.label(t, kind='strip', cap_mm=3.0, seen_m=sm, **k),
    'engrave': lambda t, sm, **k: panels.engrave(t, cap_mm=3.0, seen_m=sm, wear=0.0, **k),
    'stencil': lambda t, sm, **k: panels.stencil(t, cap_mm=20.0, seen_m=sm, overspray=0.0, **k),
}
x = 0.0
for kind, make in kinds.items():
    for seen in (0.3, 5.0):
        x += 0.1
        facts(kind, make('VALVE 3', seen, at=(x, 0, 0), name='T_%s_%s' % (kind, seen)), seen)
    arr, du, dv = seen_as(make('F', 1.0, at=(x, 0.2, 0), name='T_F_' + kind))
    ink = ink_of(kind, arr)
    ink = ink - np.median(ink)
    ink = np.clip(ink, 0, None)
    h, w = ink.shape
    out['F'][kind] = dict(left=float(ink[:, :w // 2].sum()), right=float(ink[:, w // 2:].sum()), top=float(ink[:h // 2].sum()), bottom=float(ink[h // 2:].sum()),
                          du=du, dv=dv)
for seen in (0.3, 5.0):
    facts('placard', panels.placard(['MOTOR UNIT', 'TYPE KR-12'], stamped={'SER': '004417'}, seen_m=seen, at=(0, 0.4, 0), name='T_plac_%s' % seen), seen)
    facts('sticker', panels.sticker(['ISOLATE BEFORE', 'OPENING'], header='CAUTION', symbol='voltage', code='bar', seen_m=seen, at=(0.2, 0.4, 0),
                                    name='T_stick_%s' % seen), seen)
    facts('handwriting', panels.handwriting('PUMP 2 U/S', seen_m=seen, at=(0.4, 0.4, 0), name='T_hand_%s' % seen), seen)

n0 = len(bpy.data.images)
one = panels.label('FEED PUMP 2', cap_mm=2.5, seen_m=1.0, seed=4, at=(0, 0.6, 0))
n1 = len(bpy.data.images)
two = panels.label('FEED PUMP 2', cap_mm=2.5, seen_m=1.0, seed=4, at=(0.1, 0.6, 0))
out['shared'] = dict(new_first=n1 - n0, new_second=len(bpy.data.images) - n1, same=picture(one).name == picture(two).name)
try:
    panels.label('\u6f22\u5b57 12', cap_mm=3.0)
    out['refused'] = None
except ValueError as e:
    out['refused'] = str(e)
out['legends'] = [panels.legends(['pump', 'pressure', 'valve', 'discharge'], 12, seed=3), panels.legends(['pump', 'pressure', 'valve', 'discharge'], 12, seed=3),
                  panels.legends(['pump', 'pressure', 'valve', 'discharge'], 12, seed=4)]
out['fonts'] = [f.filepath for f in bpy.data.fonts]

# a read-out's keys, for the comparison of two builds
v = np.round(50 + 40 * np.sin(np.arange(60) * 0.37), 1)
d = panels.display('seg7', (v, 24.0), fmt='{:5.1f}', digits=5, refresh_hz=0, seen_m=2.0, at=(0, 0.8, 0), name='T_seg')
g = panels.display('gauge', (v, 24.0), lo=0, hi=100, seen_m=2.0, at=(0.2, 0.8, 0), name='T_gauge')
keys = hashlib.sha1()
for ob in sorted(bpy.data.objects, key=lambda o: o.name):
    ad = ob.animation_data
    if ad and ad.action:
        for layer in ad.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                for fc in (bag.fcurves if bag else []):
                    keys.update(('%s %s %d ' % (ob.name, fc.data_path, fc.array_index)).encode())
                    keys.update(np.array([c for k in fc.keyframe_points for c in k.co], np.float32).round(5).tobytes())
out['digest'] = dict(images=sorted(i.name for i in bpy.data.images if i.name.startswith('PN_')), keys=keys.hexdigest(),
                     materials=sorted(m.name for m in bpy.data.materials if m.name.startswith('PN_')),
                     notes=sorted(o['pn'] for o in bpy.data.objects if 'pn' in o.keys()),
                     meshes=sorted((m.name.split('.')[0], len(m.vertices)) for m in bpy.data.meshes))
json.dump(out, open(a[1], 'w'))
print('TYPE MADE')
''')

log = blend(MAKE, tree / 'kit', root / 'type1.json')
assert 'TYPE MADE' in log, log[-3000:]
E = json.loads((root / 'type1.json').read_text())
for t in E['things']:
    longest = max(t['size'])
    floor = min(t['rule'], 8192.0 / longest)
    assert t['ppmm'] >= floor - 2e-3, ('the picture has fewer texels a millimetre than the rule asks', t)
    assert t['cap'] * t['ppmm'] >= 24 - 0.05 or t['ppmm'] >= 8192.0 / longest - 2e-3, ('a capital has fewer than 24 texels', t)
    need = [t['size'][0] * t['ppmm'], t['size'][1] * t['ppmm']]
    assert t['px'][0] >= need[0] - 1.5 and t['px'][1] >= need[1] - 1.5, ('the picture is smaller than its size times its texels a millimetre', t, need)
    assert abs(t['px'][0] / t['px'][1] - t['size'][0] / t['size'][1]) < 2.5 / min(t['px']) * max(t['px'][0] / t['px'][1], 1), ('the picture is stretched on its surface', t)
    assert t['packed'], ('the picture is not in the file', t)
near = {t['name']: t for t in E['things'] if t['seen'] == 0.3}
far = {t['name']: t for t in E['things'] if t['seen'] == 5.0}
assert all(near[k]['px'][0] > far[k]['px'][0] for k in near), ('a label for a near camera is finer than one for a far camera', near, far)
assert abs(near['silk']['ppmm'] - 2.0 * 3840 * 35 / (36 * 0.3 * 1000)) < 1e-3, near['silk']
for kind, q in E['F'].items():
    assert q['left'] > 1.25 * q['right'] and q['top'] > 1.1 * q['bottom'], ('an F has its ink on the left and at the top; this one is mirrored or upside down', kind, q)
assert E['shared'] == dict(new_first=1, new_second=0, same=True), ('the same label made twice shares one picture', E['shared'])
assert E['refused'] and 'has no' in E['refused'], ('a word the font cannot set must be refused', E['refused'])
L = E['legends']
filler = ('LOREM', 'IPSUM', 'TEXT', 'LABEL', 'SAMPLE', 'PLACEHOLDER')
assert L[0] == L[1] and L[0] != L[2] and len(L[0]) == 12 and len(set(L[0])) == 12, ('twelve legends, the same for the same seed', L)
assert all(s.strip() and not any(w in s.upper() for w in filler) for s in L[0] + L[2]), ('no legend is filler', L)
assert sum(any(w in s for w in ('PUMP', 'PRESS', 'VLV', 'DISCH', 'VALVE')) for s in L[0]) >= 3, ('the legends use the trade\'s words', L[0])
assert all(f in ('', '<builtin>') for f in E['fonts']), ('the file keeps no path to a font', E['fonts'])
print('texels per millimetre at 30 cm / 5 m:', {k: (round(near[k]['ppmm'], 1), round(far[k]['ppmm'], 1)) for k in near}, flush=True)

log = blend(MAKE, tree / 'kit', root / 'type2.json')
assert 'TYPE MADE' in log, log[-3000:]
E2 = json.loads((root / 'type2.json').read_text())
for k in E['digest']:
    assert E['digest'][k] == E2['digest'][k], ('two builds differ in their ' + k, [x for x in E['digest'][k] if x not in E2['digest'][k]][:4] if isinstance(E['digest'][k], list) else (E['digest'][k], E2['digest'][k]))
print('two builds: %d pictures, %d materials, %d notes and the keys of two read-outs are the same' % (
    len(E['digest']['images']), len(E['digest']['materials']), len(E['digest']['notes'])), flush=True)
print('PASS')
