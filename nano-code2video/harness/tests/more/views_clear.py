# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A package whose things are clear (a pane the camera looks through) is not "not visible": the set view
(kit/setview.py) records over what share of the frame the view passes through them, and the text round 2 gives
the package's author (sched.views_text) says so and counts the package as seen. A package without a clear thing
gets the record and the line it always got. In Blender on a CPU, one small picture: a room behind a pane.

    python views_clear.py TREE        exit 0 = pass
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

out = root / 'out'
out.mkdir()
write(out / 'contracts.json', dict(shots=[dict(id='S1', frames=9)]))
write(out / 'regions.json', [dict(id='PANE'), dict(id='ROOM'), dict(id='YARD')])
make = root / 'make.py'
make.write_text("""
import bpy, math
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine, sc.cycles.device = 'CYCLES', 'CPU'
sc.frame_start, sc.frame_end = 1, 9
cam = bpy.data.objects.new('CAM_S1', bpy.data.cameras.new('CAM_S1'))
sc.collection.objects.link(cam)
cam.rotation_euler = (math.radians(90), 0, 0)
sc.camera = cam
def box(name, at, size):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    ob = bpy.context.object
    ob.name, ob.scale = name, size
    return ob
box('PANE_glass', (0, 2, 0), (3, .01, 2))['c2v_clear'] = 1
box('ROOM_wall', (0, 6, 0), (12, .2, 8))
box('ROOM_table', (0, 4, -.6), (1, 1, .1))
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.rotation_euler = (math.radians(70), 0, 0)
sc.collection.objects.link(sun)
bpy.ops.wm.save_as_mainfile(filepath=%r)
""" % str(out / 'scene_s1.blend'))
blend(make)
p = subprocess.run(['blender', '-b', '--disable-autoexec', str(out / 'scene_s1.blend'), '-t', '2', '-P', str(kit() / 'setview.py'), '--', 'S1', '256', '144', '2', '1'],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
assert p.returncode == 0 and 'SETVIEW DONE' in p.stdout, p.stdout[-2000:]
view = lib.read_json(out / 'views/S1.json')
pk = view['packages']
assert pk['PANE']['pixel_share'] == 0 and not pk['PANE']['crops'] and pk['PANE'].get('clear_share', 0) > .9, pk['PANE']
assert pk['ROOM']['pixel_share'] > .9 and 'clear_share' not in pk['ROOM'] and set(pk['YARD']) == {'pixel_share', 'pieces_ge_64px', 'crops'}, pk
print('the set view records the share the view passes through ok')

s = module()
shots = [dict(id='S1', size='wide')]
text, seen = s.views_text('PANE', shots, dict(S1=view))
assert seen and 'looks through your clear things over %.1f %% of the frame' % (100 * pk['PANE']['clear_share']) in text and 'not visible' not in text, text
old = '- S1 (wide shot): not visible, or too small to matter (0.00 % of the frame). Whole frame: `views/S1_small.jpg`.'
assert s.views_text('YARD', shots, dict(S1=view)) == (old, False), 'a package that is not there keeps its line'
assert s.views_text('GONE', shots, dict(S1=view)) == (old, False) and s.views_text('PANE', shots, {}) == (old, False)
faint = dict(S1=dict(packages=dict(PANE=dict(pixel_share=0.0, pieces_ge_64px=0, crops=[], clear_share=.0004))))
assert s.views_text('PANE', shots, faint) == (old, False), 'a clear thing in a corner of the frame is still too small to matter'
text, seen = s.views_text('ROOM', shots, dict(S1=view))
assert seen == bool(pk['ROOM']['crops']) and ('your package covers' in text) == seen, text
print('round 2 tells the author of a clear package what the camera sees of it ok')
print('views_clear: ok')
