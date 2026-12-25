# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a comparison of two cameras must not miss, and what a mesh view must not leave as it was. (Started from the
probes of the review of the first version, which read a sample of the frames and the frames only.)

The comparison (kit/samecam.py), on a take of 960 frames:
  every_frame, frame_2   every frame is read: a camera that is elsewhere at one frame of 960 is found
  between_frames         a key between two frames moves the camera while the shutter is open and leaves it where it
                         was at every frame: found, because the moments of the exposure are read too
  large_offset           a sixty-fourth of a metre is found twenty kilometres from the origin (an absolute tolerance)
  aspect, clip, panorama, blur
                         the shape of a pixel, the clipping, the numbers of a bent lens, an object taken out of the
                         motion blur
  quick, rig             the camera is read in a scene of its own (a take of a heavy set is not stepped through
                         frame by frame), and reads there what it reads in its scene, also when it hangs on a rig
                         that moves and looks at a target that moves
  marker, moving_world   where a marker changes the camera or the world is animated, the whole scene is read
  stretch                a part of the shot: its frames and no others

The view (kit/meshview.py):
  instance               a mesh without a material that is in the scene only as a copy of a collection is drawn as a
                         mesh, not by the renderer's default surface
  distortion             a lens distortion node that is connected to nothing does not keep the compositor on
  lens                   one that the picture passes through stays, and nothing else of the compositor
  two_outputs            two Composite outputs: the view is refused with the reason, and made with --post off
  bent_lens              what is in the frame of a camera with a bent lens (`camlike_lens`) is asked of the kit's
                         camlike.py where the kit has one; without the module, and for any other camera, as before"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *  # noqa: E402,F401,F403
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _variant_util import blender  # noqa: E402

script = root / 'probes.py'
script.write_text('''
from pathlib import Path
import bpy, sys, json
sys.path.insert(0, sys.argv[-2])
import samecam
d = Path(sys.argv[-1])
s = bpy.context.scene
s.frame_end = 960
s.render.use_motion_blur = True
c = s.camera
c.location = (0, 0, 8)
c.rotation_euler = (0, 0, 0)
g = ['camera', 'shutter']
changes = {}
def before():
    global baseline
    baseline = samecam.read(s, g)
    return baseline
def detected():
    return bool(samecam.differ(baseline, samecam.read(s, g), 1e-6))
def how(reading, word):
    return reading.get('how', word).startswith(word)
def keys(ob, index, pairs):
    for f, v in pairs:
        ob.location[index] = v
        ob.keyframe_insert('location', index=index, frame=f)

first = before()
changes['every_frame'] = len(first['frames']) == 960
changes['quick'] = how(first, 'the camera alone')
keys(c, 0, [(1, 0), (2, 1), (3, 0)])
changes['frame_2'] = detected()
c.animation_data_clear()
c.location.x = 0
s.frame_end = 12
before()
keys(c, 0, [(4, 0), (5, 0), (5.25, 1), (6, 0), (7, 0)])
changes['between_frames'] = detected()
c.animation_data_clear()
c.location.x = 20000
s.frame_end = 2
before()
c.location.x += .015625
changes['large_offset'] = detected()
c.location.x = 0
before()
s.render.pixel_aspect_x = 2
changes['aspect'] = detected()
s.render.pixel_aspect_x = 1
ob = s.objects['Cube']
ob.cycles.use_motion_blur = False
changes['blur'] = detected()
ob.cycles.use_motion_blur = True
c.data.clip_start = 15
changes['clip'] = detected()
c.data.clip_start = .1
c.data.type = 'PANO'
c.data.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'
before()
c.data.fisheye_polynomial_k1 += .04
changes['panorama'] = detected()
c.data.type = 'PERSP'

s.frame_end = 60
rig = bpy.data.objects.new('Rig', None)
aim = bpy.data.objects.new('Aim', None)
for o in (rig, aim):
    s.collection.objects.link(o)
keys(rig, 0, [(1, 0), (60, 30)])
keys(aim, 1, [(1, -5), (60, 5)])
c.parent = rig
c.constraints.new('TRACK_TO').target = aim
quick = samecam.read(s, g)
most = getattr(samecam, 'PROBES', None)
samecam.PROBES = 10 ** 6                            # no shot has more frames: the whole scene at every frame
slow = samecam.read(s, g)
if most is not None:
    samecam.PROBES = most
moved = quick['frames'][1]['camera'] != quick['frames'][60]['camera']
changes['rig'] = moved and len(quick['frames']) == 60 and quick['frames'] == slow['frames']
changes['rig_quick'] = how(quick, 'the camera alone') and how(slow, 'the whole scene')
try:
    changes['stretch'] = sorted(samecam.read(s, g, frames=[10, 20])['frames']) == list(range(10, 21))
except TypeError:
    changes['stretch'] = False
m = s.timeline_markers.new('cut', frame=30)
m.camera = c
changes['marker'] = how(samecam.read(s, g), 'the whole scene')
s.timeline_markers.remove(m)
s.world.node_tree.nodes['Background'].inputs[1].keyframe_insert('default_value', frame=1)
changes['moving_world'] = how(samecam.read(s, g), 'the whole scene')
(d / 'checks.json').write_text(json.dumps(changes))

c.data.type = 'ORTHO'
s.render.resolution_x, s.render.resolution_y = 160, 90
s.render.resolution_percentage = 100
ob.data.materials.clear()
coll = bpy.data.collections.new('Source')
coll.objects.link(ob)
for col in list(ob.users_collection):
    if col != coll:
        col.objects.unlink(ob)
ref = bpy.data.objects.new('Instance', None)
s.collection.objects.link(ref)
ref.instance_type = 'COLLECTION'
ref.instance_collection = coll
s.use_nodes = True
nt = s.node_tree
lens = nt.nodes.new('CompositorNodeLensdist')
lens.inputs['Distortion'].default_value = .7
s.render.use_compositing = True
bpy.ops.wm.save_as_mainfile(filepath=str(d / 'src.blend'))
layers = next(n for n in nt.nodes if n.bl_idname == 'CompositorNodeRLayers')
comp = next(n for n in nt.nodes if n.bl_idname == 'CompositorNodeComposite')
glare = nt.nodes.new('CompositorNodeGlare')         # something else of the film's finish: it is not part of a mesh view
nt.links.new(layers.outputs['Image'], glare.inputs['Image'])
nt.links.new(glare.outputs['Image'], lens.inputs['Image'])
nt.links.new(lens.outputs['Image'], comp.inputs['Image'])
bpy.ops.wm.save_as_mainfile(filepath=str(d / 'lens.blend'))
nt.nodes.new('CompositorNodeComposite')
bpy.ops.wm.save_as_mainfile(filepath=str(d / 'two.blend'))
# a panoramic camera straight above the cube, eight metres up; then the same with the mark of a bent lens on it
for con in list(c.constraints):
    c.constraints.remove(con)
c.parent = None
c.animation_data_clear()
c.location = (0, 0, 8)
c.rotation_euler = (0, 0, 0)
c.data.shift_x = c.data.shift_y = 0
ob.parent = None
ob.animation_data_clear()
ob.location = (0, 0, 0)
ref.location = (0, 0, 0)
c.data.type = 'PANO'
bpy.ops.wm.save_as_mainfile(filepath=str(d / 'pano.blend'))
c.data['camlike_lens'] = json.dumps(dict(k=[0.0, 1.0, 0.0, 0.0, 0.0], width_mm=36.0, height_mm=20.25))
bpy.ops.wm.save_as_mainfile(filepath=str(d / 'bent.blend'))
''')
blender('--factory-startup', '-P', script, '--', kit(), root)


def view(name, spec, ok=True):
    dest = root / (name + '_mesh.blend')
    log = blender('--disable-autoexec', root / (name + '.blend'), '-P', kit() / 'meshview.py', '--', dest, spec, ok=ok)
    return dest, lib.read_json(Path(str(dest) + '.json')), log


look = root / 'look.py'
look.write_text('''
import bpy, sys, json
s = bpy.context.scene
vis = [o.object for o in bpy.context.evaluated_depsgraph_get().object_instances if o.show_self and o.object.type == 'MESH']
mat = bpy.data.objects['Cube'].active_material
nt = s.node_tree
comp = [n for n in nt.nodes if n.bl_idname == 'CompositorNodeComposite']
path, cur = [], comp[0]
while cur is not None:
    path.append(cur.bl_idname)
    link = next((i.links[0] for i in cur.inputs if i.is_linked), None)
    cur = link.from_node if link else None
with open(sys.argv[-1], 'w') as fp:
    json.dump(dict(instance=len(vis) == 1 and mat is not None and mat.get('MV_kind') == 'MV_solid', compositing=s.render.use_compositing, path=path), fp)
''')


def inside(dest):
    out = Path(str(dest) + '.look.json')
    blender('--disable-autoexec', dest, '-P', look, '--', out)
    return lib.read_json(out)


checks = dict(lib.read_json(root / 'checks.json'))
dest, rep, _ = view('src', '{"check":[]}')
got = inside(dest)
checks['instance'] = got['instance'] and rep.get('without_material') == 1
checks['distortion'] = not got['compositing'] and rep['compositor'] == 'off'
dest, rep, _ = view('lens', '{"check":[]}')
got = inside(dest)
checks['lens'] = (got['compositing'] and rep['compositor'] == 'lens distortion only'
                  and got['path'] == ['CompositorNodeComposite', 'CompositorNodeLensdist', 'CompositorNodeRLayers'])
dest, rep, log = view('two', '{"check":[]}', ok=False)
refused = not dest.exists() and any('Composite outputs' in e for e in (rep or {}).get('errors') or [])
dest, rep, _ = view('two', '{"check":[],"post":"off"}')
checks['two_outputs'] = refused and not inside(dest)['compositing'] and rep['compositor'] == 'off'
# A stand-in for the kit's camlike.py that sees nothing in the picture: the view of the camera with the bent lens asks
# it (nothing in the frame: the fade range is the fallback, 1 to 105), the view of the plain panoramic camera does not,
# and with the module gone the bent one is drawn by the straight formula as before.
empty = (1.0, 105.0)
standin = kit() / 'camlike.py'
had = standin.read_text() if standin.exists() else None
standin.write_text('from mathutils import Vector\ndef to_view(scene, camera, point):\n    return Vector((9.0, 9.0, 1.0))\n')
spec = '{"check":[],"post":"off"}'
asked = view('bent', spec)[1]
plain = view('pano', spec)[1]
standin.unlink()
alone = view('bent', spec)[1]
if had is not None:
    standin.write_text(had)
fade = lambda rep: (rep['near'], rep['far'])
checks['bent_lens'] = fade(asked) == empty and fade(plain) != empty and fade(alone) == fade(plain)
print(checks, fade(asked), fade(plain), fade(alone))
assert all(checks.values()), {k: v for k, v in checks.items() if not v}
print('ok')
