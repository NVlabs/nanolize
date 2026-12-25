# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The probe on a small scene, on the CPU: where an element is, whether named targets can be seen."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
tmp = Path(tempfile.mkdtemp())
(tmp / 'setup.py').write_text('''
import bpy, sys
sc = bpy.context.scene
for o in list(sc.objects):
    bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 8
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 360, 100
sc.frame_start, sc.frame_end = 1, 12
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
sc.collection.objects.link(cam)
cam.location, cam.rotation_euler = (0, -8, 0), (1.5707963, 0, 0)
sc.camera = cam
def cube(name, loc, size):
    bpy.ops.mesh.primitive_cube_add(size=size, location=loc)
    o = bpy.context.object
    o.name = name
    return o
h = cube('HERO_Hand left', (-1.5, 0, 0), 1.0)
cube('HERO_Sleeve', (1.5, 0, 0), 1.0)
cube('WALL_Clock', (0, 3, 1.5), .5)
cube('WALL_Gone', (0, -20, 0), .5)
lamp = cube('GLOW_Lamp', (0, 0, -1.0), .6)
m = bpy.data.materials.new('glow')
m.use_nodes = True
e = m.node_tree.nodes.new('ShaderNodeEmission')
e.inputs['Strength'].default_value = 5
m.node_tree.links.new(e.outputs[0], m.node_tree.nodes['Material Output'].inputs['Surface'])
lamp.data.materials.append(m)
h.keyframe_insert('location', frame=1)
h.location.x = -30
h.keyframe_insert('location', frame=12)
sc.world = bpy.data.worlds.new('w')
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--') + 1])
''')


def blender(*args):
    p = subprocess.run(['blender', '-b', *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    assert p.returncode == 0, p.stdout[-3000:]
    return p.stdout


blender('--factory-startup', '-t', '2', '--python-exit-code', '1', '-P', str(tmp / 'setup.py'), '--', str(tmp / 'scene_s1.blend'))
spec = dict(width=480, proofs=[1, 6, 12], optical=True, tile_delta=.04,
            elements=[dict(k='t0', part='HERO_', words=['hand', 'hands'], frames=None), dict(k='late', part='HERO_Hand', words=None, frames=[10, 12]),
                      dict(k='none', part='NOPE_', words=None, frames=None)],
            targets=[dict(i=0, part='WALL_Clock', mode='direct', via=None, window=None, min_px=None),
                     dict(i=1, part='WALL_Gone', mode='direct', via=None, window=None, min_px=None),
                     dict(i=2, part='HERO_Hand', mode='small', via=None, window=[1, 2], min_px=100),
                     dict(i=3, part='GLOW_Lamp', mode='volume', via=None, window=[1, 3], min_px=None),
                     dict(i=4, part='WALL_Gone', mode='reflection', via='WALL_Clock', window=[1, 1], min_px=None)])
(tmp / 'spec.json').write_text(json.dumps(spec))
log = blender(str(tmp / 'scene_s1.blend'), '-t', '2', '--python-exit-code', '1', '-P', str(tree / 'kit' / 'pilots' / 'probe.py'), '--',
              str(tmp / 'spec.json'), str(tmp / 'out'))
r = json.loads((tmp / 'out' / 'probe.json').read_text())
assert not r['errors'], r['errors']
e = r['elements']['t0']
assert e['status'] == 'measured' and e['objects'] == 1 and e['frame'] == 1, e          # of the package, only the object that is a hand
x0, y0, x1, y1 = e['box']
assert abs(x0 - .153) < .03 and abs(x1 - .326) < .03 and abs(y0 - .346) < .04 and abs(y1 - .654) < .04, e['box']
assert abs(e['share'] - (x1 - x0) * (y1 - y0)) < .01 and e['samples'][-1]['share'] == 0
late = r['elements']['late']
assert late['status'] == 'measured' and late['frame'] == 12 and late['share'] == 0 and late['box'] is None, 'gone from the frame by then, and it says so'
assert r['elements']['none']['status'] == 'failed' and 'NOPE_' in r['elements']['none']['error']
t = r['targets']
assert t['0']['seen'] is True and len(t['0']['samples']) == 3 and t['0']['threshold'] == dict(share=.001), t['0']
assert t['1']['status'] == 'measured' and t['1']['seen'] is False and t['1']['samples'][0]['share'] == 0
assert t['2']['seen'] is True and t['2']['samples'][0]['px_uhd'] > 100000 and t['2']['threshold'] == dict(px_uhd=100)
assert t['3']['status'] == 'measured' and t['3']['seen'] is True and t['3']['samples'][0]['tiles'] >= 3, t['3']
assert t['4']['status'] == 'measured' and t['4']['seen'] is False and t['4']['samples'][0]['tiles'] == 0, t['4']
# without the with-and-without render, such targets are "not measured": never "not seen"
spec['optical'] = False
(tmp / 'spec.json').write_text(json.dumps(spec))
blender(str(tmp / 'scene_s1.blend'), '-t', '2', '--python-exit-code', '1', '-P', str(tree / 'kit' / 'pilots' / 'probe.py'), '--',
        str(tmp / 'spec.json'), str(tmp / 'out2'))
r = json.loads((tmp / 'out2' / 'probe.json').read_text())
assert r['targets']['3']['status'] == 'not measured' and 'seen' not in r['targets']['3'] and r['targets']['0']['seen'] is True
print('probe: element box', [round(v, 3) for v in e['box']], 'share %.3f' % e['share'])
