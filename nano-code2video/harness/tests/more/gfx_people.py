# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Background people from motion capture: only licensed clips are baked; figures are built from a contract, all or
nothing; they are keyframes only, lit like the ground they stand on, different from each other, inside the kit's
size limit, and their feet do not slide. Each of these is also shown to fail when it should."""
import json
import shutil

from _gfx import blend, data, py, read, root, run, tree, write

LIB = root / 'mocap'
shutil.copytree(data / 'mocap', LIB)
L = tree / 'kit' / 'people' / 'library.py'
out = run([py, L, 'bake', LIB], timeout=800)
assert all(n in out for n in ('walk_a', 'walk_b', 'walk_load', 'wait')), out
idx = read(LIB / 'actions.json')['actions']
assert sorted(idx) == ['wait', 'walk_a', 'walk_b', 'walk_load'] and all(r['recheck'] and r['licence'] for r in idx.values()), idx
assert all(0.6 < idx[n]['speed'] < 2.2 and max(idx[n]['slide_after_mm']) < 20 for n in ('walk_a', 'walk_b', 'walk_load')), idx
out = run([py, L, 'check', LIB])
assert 'library OK' in out and out.count('WARNING') == 3, out            # three clips whose licence text must be read again
assert 'library FAIL' in run([py, L, 'check', LIB, '--release'], ok=False)
out = run([py, L, 'describe', LIB / 'bvh' / '35_01.bvh'])          # what a clip does, for choosing clips
assert '35_01.bvh:' in out and 'travel' in out, out
# a clip without a licence record is not baked
LIB2 = root / 'mocap2'
shutil.copytree(data / 'mocap', LIB2)
(LIB2 / 'bvh' / 'found.bvh').write_bytes((LIB2 / 'bvh' / '35_01.bvh').read_bytes() + b'\n')
write(LIB2 / 'recipes.json', dict(unit=None, joints=None, actions=dict(walk_x=dict(kind='walk', clip='bvh/found.bvh', tags=['walk']))))
assert 'not an admitted item' in run([py, L, 'bake', LIB2], ok=False)
assert not (LIB2 / 'actions' / 'walk_x.npz').exists()

W, H = 1920, 1080
SET = r'''
import bpy, sys, math
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = %d, %d, 100
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 48
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'; sc.cycles.samples = 24; sc.cycles.use_denoising = False
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
grey = bpy.data.materials.new('grey'); grey.use_nodes = True
grey.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.5, 0.5, 0.5, 1)
bpy.ops.mesh.primitive_plane_add(size=160, location=(0, 0, 0)); ground = bpy.context.object; ground.name = 'GROUND'; ground.data.materials.append(grey)
bpy.ops.mesh.primitive_cube_add(size=2, location=(-14, 9, 1)); wall = bpy.context.object; wall.name = 'WALL'; wall.data.materials.append(grey)
bpy.ops.mesh.primitive_plane_add(size=6, location=(30, 30, 0.4)); step = bpy.context.object; step.name = 'STEP'; step.data.materials.append(grey)
sun = bpy.data.objects.new('SUN', bpy.data.lights.new('SUN', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3.0
sun.rotation_euler = Vector((0.3, 0.8, -0.52)).to_track_quat('-Z', 'Y').to_euler()
rcv = bpy.data.collections.new('RCV_SUN')                     # the sun lights chosen receivers only, as a quarter of the archived sets do
for o in (ground, wall): rcv.objects.link(o)
sun.light_linking.receiver_collection = rcv
cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50
cam.location = (0, -55, 7)
cam.rotation_euler = Vector((0, 55, -6)).to_track_quat('-Z', 'Y').to_euler()
bpy.ops.wm.save_as_mainfile(filepath=out)
''' % (W, H)
blend(SET, root / 'set.blend')
contract = dict(scene='yard', people=dict(
    library=str(LIB), seed=5, ground=0.0, collection='PEOPLE',
    roles=[dict(id='passer', count=3, tags=['walk'], shots=['S1'], paths=[[[-6, 2], [6, 2]], [[-5, -3], [0, -3], [4, -6]]]),
           dict(id='keeper', count=1, tags=['stand'], spots=[[2, 5, 0, -55]]),
           dict(id='later', count=2, tags=['walk'], shots=['S9'], paths=[[[0, 0], [5, 5]]])]))
cp = write(root / 'contract.json', contract)
P = tree / 'kit' / 'people' / 'people.py'
out = blend(P, 'add', cp, '--shot', 'S1', '--save', root / 'added.blend', src=root / 'set.blend')
assert 'PEOPLE ADD OK: 4 figures' in out, out[-1500:]
out = blend(P, 'check', cp, '--shot', 'S1', '--out', root / 'rep.json', src=root / 'added.blend')
assert 'PEOPLE CHECK OK: 4 figures' in out, out[-1500:]
rep = read(root / 'rep.json')
assert rep['linked_lamps'] == ['SUN'] and rep['limit_px'] == [20.0, 125.0] and [r['name'] for r in rep['figures']] == \
    ['PEOPLE_keeper_00', 'PEOPLE_passer_00', 'PEOPLE_passer_01', 'PEOPLE_passer_02'], rep
walkers = [r for r in rep['figures'] if r['role'] == 'passer']
assert len({r['action'] for r in walkers}) == 3, 'three walkers must get three clips while the library has them'
for r in rep['figures']:
    assert r['ground'] == 'GROUND' and r['in_frame'] and all(20 <= v <= 125 for v in r['pixels'].values()), r
    assert abs(r['above_floor_mm']) < 1 and r['slide']['lowest_sole_mm'] > -15, r
slide = max(r['slide']['max_mm'] for r in walkers)
assert all(r['slide']['runs'] >= 2 and r['slide']['max_mm'] <= r['slide_limit_mm'] for r in walkers), [r['slide'] for r in walkers]
straight = [r['slide']['max_mm'] for r in walkers if r['name'] != 'PEOPLE_passer_01']          # passer_01 has the path with the corner
assert max(straight) <= 13 and slide <= 23, ('feet hold to 13 mm on a straight path and to about 20 mm through a bend of 6 m radius',
                                             [(r['name'], r['action'], r['slide']) for r in walkers])
assert all(25 < r['slide_limit_mm'] < 45 for r in walkers), 'three pixels of a 2160-line frame, at 75 to 85 px of 1080: about 3 cm'

CONTROLS = r'''
import bpy, sys, os, json, math
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
kit, contract, outdir = sys.argv[sys.argv.index('--') + 1:][:3]
sys.path.insert(0, os.path.join(kit, 'people')); import people, figures
block = json.load(open(contract))['people']
figures.use_library(block['library'])
sc = bpy.context.scene
W, H = sc.render.resolution_x, sc.render.resolution_y
num = {}
def problems():
    return people.check('S1')[1]
def has(word, who=''):
    bad = problems()
    assert any(word in b and who in b for b in bad), (word, who, bad)
def clean(what):
    bad = problems()
    assert not bad, (what, bad)
clean('as added')
arms = people.people_of(sc)
keeper = [a for a in arms if a['people_role'] == 'keeper'][0]
walker = [a for a in arms if a['people_role'] == 'passer'][0]
col = bpy.data.collections['PEOPLE']
rcv = bpy.data.collections['RCV_SUN']
bodies = [o for a in arms for o in figures.parts(a) if o.type == 'MESH']
assert len(bodies) == 4 and all(figures.receivers_of(o) == ['SUN'] for o in bodies) and not any(figures.drivers(figures.parts(a)) for a in arms)
num['triangles'] = [figures.stats(a) for a in arms]
assert all(3000 < n < 12000 for n in num['triangles']), num
# every motion is keyframes: nothing on a figure asks for Python or a solver at render time
for a in arms:
    assert a.animation_data.action and len(a.animation_data.action.fcurves) > 60 and not a.constraints
    assert not any(m.type not in ('ARMATURE', 'SUBSURF') for o in figures.parts(a) for m in getattr(o, 'modifiers', []))

def crop(name, centre, half=(0.06, 0.13)):
    """Render a small part of the frame around a point; returns a function that gives the pixels near a point."""
    u, v, _ = world_to_camera_view(sc, sc.camera, Vector(centre))
    x0, x1, y0, y1 = int((u - half[0]) * W), int((u + half[0]) * W), int((v - half[1]) * H), int((v + half[1]) * H)
    r = sc.render
    r.use_border, r.use_crop_to_border = True, True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0 + .01) / W, (x1 + .01) / W, (y0 + .01) / H, (y1 + .01) / H
    r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGB'
    r.filepath = os.path.join(outdir, name + '.png')
    bpy.ops.render.render(write_still=True)
    r.use_border = False
    img = bpy.data.images.load(r.filepath)
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[..., :3].max(axis=2)
    a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)        # the file holds sRGB values: back to light
    bpy.data.images.remove(img)
    def near(p, rad, hole=0):
        uu, vv, _ = world_to_camera_view(sc, sc.camera, Vector(p))
        cx, cy = int(uu * W) - x0, int(vv * H) - y0
        yy, xx = np.mgrid[0:h, 0:w]
        d = np.maximum(abs(xx - cx), abs(yy - cy))
        return a[(d <= rad) & (d >= hole)]
    return near

# 1. lamps. A figure that is missing from the receiver set of the sun is lit by bounced light only.
sc.frame_set(24)
ev = keeper.evaluated_get(bpy.context.evaluated_depsgraph_get())
chest = ev.matrix_world @ ((ev.pose.bones['chest'].head + ev.pose.bones['chest'].tail) / 2)
middle = ev.matrix_world @ ev.pose.bones['hips'].head
lit = float(crop('lit', middle)(chest, 3).mean())
kbody = [o for o in figures.parts(keeper) if o.type == 'MESH'][0]
rcv.objects.unlink(kbody)
has('not a receiver of SUN', 'PEOPLE_keeper_00')
unlit = float(crop('unlit', middle)(chest, 3).mean())
num['chest_lit'], num['chest_left_out'] = round(lit, 4), round(unlit, 4)
assert lit > 0.05 and lit > 3 * unlit, num
link = figures.link_lights(figures.parts(keeper))
assert link['like'] == 'GROUND' and link['collections'] == ['RCV_SUN'], link
clean('linked again')

# 2. a glowing prop: seen by the camera, but it must not light the set
glow = bpy.data.materials.new('lens'); glow.use_nodes = True
n = glow.node_tree.nodes['Principled BSDF']
n.inputs['Emission Color'].default_value = (1, 0.9, 0.7, 1); n.inputs['Emission Strength'].default_value = 200
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, segments=12, ring_count=8)
lamp = bpy.context.object; lamp.name = 'HEADLAMP'; lamp.data.materials.append(glow)
for c in list(lamp.users_collection): c.objects.unlink(lamp)
col.objects.link(lamp)
figures.hold(lamp, keeper, 'head', position=(0, -0.115, -0.10))
figures.link_lights(figures.parts(keeper))
has('glowing prop', 'HEADLAMP')
sun = bpy.data.objects['SUN']; sun.hide_render = True
sc.frame_set(24)
bpy.context.view_layer.update()
at = Vector(lamp.matrix_world.translation)
before = crop('glow_lights', middle)
seen0, spill0 = float(before(at, 2).max()), float(before(at, 14, 5).mean())
figures.camera_only(lamp)
after = crop('glow_camera_only', middle)
seen1, spill1 = float(after(at, 2).max()), float(after(at, 14, 5).mean())
sun.hide_render = False
num['prop_seen'], num['prop_spill'] = [round(seen0, 3), round(seen1, 3)], [round(spill0, 5), round(spill1, 5)]
assert seen0 > 0.5 and seen1 > 0.5 and spill0 > 0.002 and spill1 < spill0 / 20 and spill1 < 0.0003, num
clean('prop is camera-only')
bpy.data.objects.remove(lamp, do_unlink=True)
clean('prop taken off')

# 3. a walker whose path speed does not match his clip slides
extra = figures.figure('SLIDER', 'walk_b', seed=77, collection=col, frame_start=1, speed=1.0, phase=0.5)
extra['people_id'], extra['people_role'] = 'SLIDER', 'test'
true_speed = extra['crowd_speed']
extra['crowd_speed'] = true_speed * 1.35
figures.walk(extra, [(-8, 7), (8, 7)], 1, 48)
figures.link_lights(figures.parts(extra))
has('slide', 'SLIDER')
extra['crowd_speed'] = true_speed
figures.walk(extra, [(-8, 7), (8, 7)], 1, 48)
num['slide_right_speed_mm'] = figures.measure_slide(extra, 1, 48)['max_mm']
assert not any('SLIDER' in b and 'slide' in b for b in problems()), problems()
# 4. the wrong floor height
extra.location.z = 0.0
figures.walk(extra, [(-8, 7), (8, 7)], 1, 48, ground=0.12)
has('above the floor', 'SLIDER')
before_n = (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.armatures), len(bpy.data.actions))
figures.remove([extra])
assert (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.armatures), len(bpy.data.actions)) == tuple(v - d for v, d in zip(before_n, (2, 1, 1, 1)))
clean('extra figure removed')
# 4b. a bend drags planted feet, the more the tighter it is; the path records its tightest arc
bend = figures.figure('BEND', 'walk_a', seed=31, collection=col, frame_start=1, speed=1.0, phase=0.2)
corner = [(-14, 12), (0, 12), (0, 26)]
figures.walk(bend, corner, 1, 48, start=9.0)
wide, r_wide = figures.measure_slide(bend, 1, 48)['max_mm'], bend['people_turn_radius']
figures.walk(bend, corner, 1, 48, start=12.0, corner_radius=1.5)
tight, r_tight = figures.measure_slide(bend, 1, 48)['max_mm'], bend['people_turn_radius']
num['slide_bend_mm'] = {'6 m': wide, '1.5 m': tight}
assert abs(r_wide - 6.0) < 1e-6 and abs(r_tight - 1.5) < 1e-6 and wide <= 23 and tight > wide + 5, num
figures.remove([bend])
# 5. a twin: the same clip in step with another figure reads as a copy
twin = figures.figure('TWIN', walker['people_action'], seed=901, collection=col, frame_start=1, speed=1.0, phase=float(walker['people_phase']))
twin['people_id'], twin['people_role'] = 'TWIN', 'test'
figures.walk(twin, [(-8, 9), (8, 9)], 1, 48)
figures.link_lights(figures.parts(twin))
has('copies', 'TWIN')
figures.remove([twin])
clean('twin removed')
# 6. a driver is not allowed on a figure
fc = kbody.driver_add('location', 2); fc.driver.expression = 'frame / 100'
has('keyframes only', 'PEOPLE_keeper_00')
kbody.driver_remove('location', 2)
kbody.location.z = 0.0
clean('driver removed')
# 7. a contract that cannot be met leaves nothing behind
count = lambda: (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.armatures), len(bpy.data.actions), len(bpy.data.materials), len(rcv.objects))
n0 = count()
try:
    people.add(dict(block, roles=[dict(id='more', count=2, tags=['walk'], paths=[[[-3, 11], [3, 11]]]),
                                  dict(id='flyer', count=1, tags=['fly'], paths=[[[0, 0], [1, 1]]])]), 'S1')
    raise AssertionError('a role with unknown tags was built')
except KeyError as exc:
    assert 'fly' in str(exc)
assert count() == n0, (n0, count())
try:
    people.add(dict(block, roles=[dict(id='more', count=1, tags=['walk'], paths=[[[-3, 11], [3, 11]]]), dict(id='idle', count=1, tags=['stand'])]), 'S1')
    raise AssertionError('a role without paths or spots was built')
except ValueError:
    pass
assert count() == n0, (n0, count())
clean('after refused contracts')
# 8. "ground": "auto" finds the floor; a figure on another floor takes that floor's lamps (none here: it is not a receiver of the sun)
rep = people.add(dict(block, collection='PEOPLE', ground='auto', roles=[dict(id='stair', count=1, tags=['stand'], spots=[[30, 30, 0]])]), 'S1')
st = bpy.data.objects['PEOPLE_stair_00']
assert abs(st.location.z - 0.4) < 1e-4 and rep['figures'][0]['lit_like'] == 'STEP' and rep['figures'][0]['receiver_sets'] == [], rep
assert figures.receivers_of([o for o in figures.parts(st) if o.type == 'MESH'][0]) == []
clean('figure on the step')
figures.remove([st])
# 9. the size limit: the same people, a camera that is too close
cam = sc.camera
cam.location = (0, -12, 3)
has('px tall', 'PEOPLE_keeper_00')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, 'close.blend'), copy=True)
cam.location = (0, -55, 7)
clean('camera back')
print('PEOPLE NUMBERS ' + json.dumps(num))
'''
out = blend(CONTROLS, tree / 'kit', cp, root, src=root / 'added.blend', timeout=840)
num = json.loads([line for line in out.splitlines() if line.startswith('PEOPLE NUMBERS ')][-1][15:])
out = blend(P, 'check', cp, '--shot', 'S1', src=root / 'close.blend', ok=False)
assert 'PEOPLE CHECK FAIL' in out and 'px tall' in out and 'distant and middle-distance only' in out, out[-1500:]
px = sorted(v for r in rep['figures'] for v in r['pixels'].values())
print('gfx_people ok: 4 figures of %s triangles, %.0f to %.0f px tall at %dx%d (limit %s); worst foot slide of the walkers %.1f mm '
      '(in a bend of 6 m / 1.5 m radius: %s); chest lit %.3f, left out of the sun\'s receivers %.3f; glowing prop seen %s, its light on '
      'the figure %s' % (num['triangles'], px[0], px[-1], W, H, rep['limit_px'], slide, num['slide_bend_mm'], num['chest_lit'],
                         num['chest_left_out'], num['prop_seen'], num['prop_spill']))
