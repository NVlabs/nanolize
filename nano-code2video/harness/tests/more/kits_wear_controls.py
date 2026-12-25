# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/fitout/wear.py: what a review found stays repaired. Two Blender runs on the CPU, no model, no network.

  controls (nothing rendered but the questions the module asks Cycles itself):
  nought leaves what is there, and a call that cannot be built leaves the material and the groups as they were;
  thrift goes in and out without a trace; options a kind does not have are refused; a plain plastic of another
  package keeps its class whatever the order of calls, and a metal is seen behind the module's own nodes; the
  digest sees a connected number; every seed reaches its effect, and a seed as long as a date is folded so that
  a pattern of a millimetre survives it; Blender's own collections of objects are taken; one effect is taken
  out by its full name; the zones and the runs of age() are fixed to the object; a repair for one of two things
  that share a mesh leaves the other alone; a tape has its kind's width and says when it found no surface;
  an effect that would make a material too big for Cycles (it would render black) is refused with a sentence
  and the material keeps what it had; a pane that would be too big is not made.

  seen (small renders, 64 pixels, compared number by number):
  a footprint dirties its place and nothing a pace away; dried runs hang under a sloping seam and nowhere
  above it; a crack given through the middle of a solid pane shows; water on a pane and a blade over it leave
  less of the dry dirt of its outer face, not more.
"""
import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import blend, root, tree

HEAD = r'''
import json
import math
import sys
import time
import bpy
sys.path.insert(0, sys.argv[-2])
from fitout import wear
bpy.ops.wm.read_factory_settings(use_empty=True)
failed, told, T0 = [], {}, time.time()


def check(ok, text):
    if not ok:
        failed.append(text)
'''

TAIL = r'''

try:
    main()
except Exception:
    import traceback
    failed.append('broke off: ' + ' / '.join(traceback.format_exc().strip().splitlines()[-3:]))
told['seconds'] = round(time.time() - T0, 1)
print('FINDINGS ' + json.dumps(dict(failed=failed, told=told)), flush=True)
'''


def program(name, body):
    path = root / name
    path.write_text(HEAD + 'def main():\n' + textwrap.indent(body, '    ') + TAIL)
    return path


def findings(path):
    log = blend(path, tree / 'kit', root / path.stem)
    line = [x for x in log.splitlines() if x.startswith('FINDINGS ')]
    assert line, log[-3000:]
    found = json.loads(line[-1][9:])
    print(path.stem, found['told'], flush=True)
    return found, log

STATE = r'''
def state(m):
    return (wear.signature(m), {n.as_pointer() for n in m.node_tree.nodes}, len(m.node_tree.links))
'''

controls = program('wear_controls.py', STATE + r'''


m = wear.material('enamel')
wear.age(m)
before = state(m)
wear.dust(m, 0)
check(state(m) == before, 'zero dust erased existing wear')
wear.age(m, years=0)
check(state(m) == before, 'zero age changed a used panel')
old_groups = {g.as_pointer() for g in bpy.data.node_groups}
try:
    wear.age(m, years=12, zones=[([(x * .01, 0, 0) for x in range(33)], .5)])
except ValueError:
    check(state(m) == before, 'a zone that cannot be built removed a layer')
    check({g.as_pointer() for g in bpy.data.node_groups} == old_groups, 'a layer that failed left its group')
else:
    check(False, 'a zone of 33 points was taken')
wear.remove(m)
before = state(m)
for i in range(3):
    wear.thrift(m)
    wear.thrift(m, False)
check(state(m) == before, 'thrift left nodes behind')

for kind, options in (('glass', dict(age=1, dust=1)), ('clearplastic', dict(typo=True)),
                      ('carbon', dict(finish='matte')), ('carbon', dict(weave='twil')),
                      ('foam', dict(face='CUT')), ('enamel', dict(texture='pitted'))):
    try:
        wear.material(kind, **options)
    except ValueError:
        continue
    check(False, 'ignored options for ' + kind)

# a plain plastic of another package: its class is read behind the module's own nodes
m = bpy.data.materials.new('PN_112233')
m.use_nodes = True
m['pn_of'] = 'plain'
place = [(0, 0, 0)]
wear.touch(m, place)
check(wear.kind_of(m)['cls'] == 'plastic', 'a touch changed the class of a plastic')
wear.age(m)
first = wear.signature(m)
check('fade' in [l['effect'] for l in wear.layers(m)], 'a touch kept the fading off')
wear.remove(m)
wear.age(m)
wear.touch(m, place)
check(first == wear.signature(m), 'age and touch depend on their order')
wear.remove(m)
p = wear.craft.principled(m)
p.inputs['Metallic'].default_value = .8
wear.dust(m)
check(wear.kind_of(m)['cls'] == 'metal', 'a metal was lost behind the dust')
wear.remove(m)
v = m.node_tree.nodes.new('ShaderNodeValue')
m.node_tree.links.new(v.outputs[0], p.inputs['Metallic'])
old = wear.signature(m)
v.outputs[0].default_value = 1.0
check(old != wear.signature(m), 'the digest does not see a connected Value')
m.node_tree.nodes.remove(v)


# the seed must reach a group's output, not only change a number
def reaches_output(sock):
    return any(l.to_node.type == 'GROUP_OUTPUT' or
               any(reaches_output(s) for s in l.to_node.outputs) for l in sock.links)


for fn, args in ((wear.swing, ((0, 0, 0), .12)), (wear.scribe, ((0, 0, 0), (.1, 0, 0))), (wear.sink, (place,))):
    ng = fn(m, *args)[0].node_tree
    gi = next(n for n in ng.nodes if n.type == 'GROUP_INPUT')
    check(reaches_output(gi.outputs['Seed']), fn.__name__ + ' ignores its seed')
wear.remove(m)

# a seed like a date: what it moves the patterns by stays below a metre (a float keeps seven digits)
BIG = 20261221
for fn, args in ((wear.scratches, ()), (wear.dust, ()), (wear.touch, (place,))):
    ng = fn(m, *args, seed=BIG)[0].node_tree
    gi = next(n for n in ng.nodes if n.type == 'GROUP_INPUT')
    for l in gi.outputs['Seed'].links:
        n = l.to_node
        k = [s.default_value for s in n.inputs if not s.is_linked] if n.type == 'MATH' and n.operation == 'MULTIPLY' else []
        check(bool(k) and abs(k[0] * BIG) <= 1.0001, '%s: a long seed goes into the pattern as it is (%s)' % (fn.__name__, n.type))
wear.remove(m)

bpy.ops.mesh.primitive_cube_add()
panel = bpy.context.object
panel.data.materials.append(wear.material('abs'))
for batch in (bpy.data.objects, bpy.context.scene.objects, bpy.context.scene.collection.objects):
    wear.age(batch)
    check(len(wear.layers(panel.active_material)) == 6, 'a collection of objects of Blender was not taken')
    wear.remove(panel)
try:
    wear.age(42)
except (ValueError, TypeError):
    pass
else:
    check(False, 'age() took a number for a thing')
wear.touch(panel, place, 'hand')
foot = wear.touch(panel, place, 'foot')[0]
check(wear.remove(panel, foot.name) == 1 and len(wear.layers(panel.active_material)) == 1, 'one touch of two was not taken out alone')
wear.remove(panel)
wear.age(panel, zones=[(place, 0)])
for n in panel.active_material.node_tree.nodes:
    if n.name.startswith('WEAR:'):
        check(any(t.type == 'TEX_COORD' and t.object == panel for t in n.node_tree.nodes), n.name + ': zone not fixed to the object')
wear.remove(panel)

# two objects with one mesh, and so with the same slots
for op in ('newer', 'mismatch', 'clear'):
    for slots in (0, 2):
        if op == 'newer' and not slots:
            continue
        bpy.ops.mesh.primitive_cube_add()
        a = bpy.context.object
        for _ in range(slots):
            a.data.materials.append(wear.material('abs'))
        b = a.copy()
        bpy.context.scene.collection.objects.link(b)
        old = [slot.material for slot in b.material_slots]
        if op == 'newer':
            wear.newer([a])
        elif op == 'mismatch':
            wear.mismatch([a], share=1, finishes=('zinc',))
        else:
            wear.clear(a)
        check(a.active_material is not None and a.active_material not in old, op + ' missed its thing')
        check([slot.material for slot in b.material_slots] == old, op + ' changed the other thing (%d slots)' % slots)
        if slots:
            check(a.data == b.data, op + ' copied the mesh though it had slots')
            if op == 'mismatch':
                check(a.material_slots[1].material == old[1], 'mismatch changed the second slot')
# a thing that bends is left alone and said; its neighbour that keeps its shape is aged
bpy.ops.mesh.primitive_cube_add(location=(12, 0, 0))
still = bpy.context.object
still.data.materials.append(wear.material('abs'))
bpy.ops.mesh.primitive_cube_add(location=(15, 0, 0))
bent = bpy.context.object
bent.data.materials.append(wear.material('abs'))
bent.modifiers.new('rig', 'ARMATURE')
wear.age([still, bent])
check(len(wear.layers(still.active_material)) == 6 and not wear.layers(bent.active_material), 'a thing that bends was aged, or its neighbour was not')
wear.touch([bent], [(15, 0, 1)], 'hand')
check(not wear.layers(bent.active_material), 'a touch was laid on a thing that bends')

# the mirror of a pane of one sheet: white, and by Fresnel's law (a square root in it), not the short form
sheet = wear.clear(None, 'glass', age=0.0, thin=True)
gloss = [n for n in sheet.node_tree.nodes if n.type == 'BSDF_GLOSSY']
check(any(tuple(round(c, 3) for c in n.inputs['Color'].default_value[:3]) == (1.0, 1.0, 1.0) for n in gloss), 'the mirror of a pane is grey')
check(any(n.type == 'MATH' and n.operation == 'SQRT' for n in sheet.node_tree.nodes), 'the mirror of a pane is not by Fresnel')

for width in (None, .034):
    opts = {} if width is None else dict(width=width)
    tape = wear.tape((0, 0, 2), (.1, 0, 2), kind='electrical', onto=[panel], **opts)
    ys = [v.co.y for v in tape.data.vertices]
    check(abs(max(ys) - min(ys) - (width or .019)) < 1e-6, 'wrong tape width')

''')

sure = program('wear_sure.py', STATE + r'''
# ---- too big for Cycles: the call that would do it is refused, and the material keeps what it had
bpy.ops.mesh.primitive_cube_add(location=(5, 0, 0))
sb = bpy.context.object
sm = wear.material('flock', 'sure_m')
sb.data.materials.append(sm)
t0 = time.time()
one = wear.too_big([sm])
t1 = time.time()
wear.too_big([sm])
told['check_s'] = [round(t1 - t0, 2), round(time.time() - t1, 2)]     # the first asks about the one that is too big on purpose too
wear.age(sb, 10)
calls = [lambda: wear.swing(sb, (5, 0, 1), .12), lambda: wear.scribe(sb, (5, 0, 1), (5.1, 0, 1)), lambda: wear.sink(sb, [(5, 0, 1)]),
         lambda: wear.heat(sb, [((4.9, 0, 1), (5.1, 0, 1))]), lambda: wear.residue(sb, (5, .5, 1), (.08, .05, .01)),
         lambda: wear.mould_line(sb, (5, 0, 0), (1, 0, 0))]
calls += [lambda j=j: wear.touch(sb, [((5 + .05 * j - .3, 0, 1), .03)], ('hand', 'tool', 'foot')[j % 3], .5, seed=j) for j in range(9)]
said, went, t0 = '', 0, time.time()
for call in calls:
    before = state(sm)
    try:
        call()
        went += 1
    except ValueError as e:
        said = str(e)
        break
told['sure'] = dict(layers=len(wear.layers(sm)), went=went, seconds=round(time.time() - t0, 1), said=said[:200])
check(one == [] and 'too big for Cycles' in said and 'BLACK' in said, 'no effect was refused on a material with %d effects' % len(wear.layers(sm)))
check(state(sm) == before, 'a refused effect changed the material')
check(wear.too_big([sm]) == [], 'the material is too big after a refusal')
check(not [x.name for x in bpy.data.materials if x.name.startswith('sure_m.')], 'a refused effect left its trial copy')
if said:
    wear.CHECK = False                                  # the same call without asking: now the material is black
    last = call()[0]
    check(wear.too_big([sm]) == [sm.name], 'too_big() does not name what the call refused')
    last.inputs['Amount'].default_value = 0.0           # turned to nought (as a keyed amount is at a shot's start)
    check(wear.too_big([sm]) == [sm.name], 'an effect turned to nought hides a material that is too big')
    wear.remove(sb, last.name)
    wear.CHECK = True
    wear.thrift(sb)                                     # the plain twin goes on only where the material still fits
    told['thrift_on'] = sm.node_tree.nodes.get('WEAR_thrift') is not None
    check(wear.too_big([sm]) == [], 'thrift made a material too big')

# age() on a material that has much on it already: what it leaves is never black
bpy.ops.mesh.primitive_cube_add(location=(5, 5, 0))
ab = bpy.context.object
am = wear.material('flock', 'full_m')
ab.data.materials.append(am)
wear.CHECK = False
for call in (lambda: wear.swing(ab, (5, 5, 1), .12), lambda: wear.scribe(ab, (5, 5, 1), (5.1, 5, 1)), lambda: wear.sink(ab, [(5, 5, 1)]),
             lambda: wear.heat(ab, [((4.9, 5, 1), (5.1, 5, 1))]), lambda: wear.residue(ab, (5, 5.5, 1), (.08, .05, .01)),
             lambda: wear.mould_line(ab, (5, 5, 0), (1, 0, 0))):
    call()
for j in range(2):
    wear.touch(ab, [((5 + .05 * j - .1, 5, 1), .03)], ('hand', 'tool')[j], .5, seed=j)
wear.CHECK = True
fits_before = wear.too_big([am]) == []
wear.age(ab, 10)
told['full'] = dict(fits_before=fits_before, layers=[l['effect'] for l in wear.layers(am)])
check(fits_before, 'the material with eight effects that this check starts from does not fit')
check(wear.too_big([am]) == [], 'age() left a material that renders black')
check('dust' in told['full']['layers'], 'age() took more off than the least seen')

# a pane with a crack of 129 points: not made if it would be black
bpy.ops.mesh.primitive_cube_add(location=(8, 0, 0))
pb = bpy.context.object
pb.scale = (.4, .003, .3)
path = [(8 - .4 + .8 * j / 128, 0, .04 * math.sin(j)) for j in range(129)]
count = len(bpy.data.materials)
try:
    wear.clear(pb, 'plastic', age=.85, inside=(8, -5, 0), cracks=[path], frit=.02, sweeps=[dict(pivot=(8, 0, -.3), reach=(.1, .65))])
except ValueError as e:
    told['pane'] = str(e)[:200]
    check('too big for Cycles' in str(e) and '129' in str(e), 'the refusal of a pane does not say why')
    check(len(bpy.data.materials) == count and not len(pb.material_slots), 'a refused pane left its material')
else:
    told['pane'] = 'made'
    check(wear.too_big([pb.active_material]) == [], 'a pane that renders black was made')
few = wear.clear(pb, 'plastic', age=.85, inside=(8, -5, 0), cracks=[path[::16]], frit=.02, sweeps=[dict(pivot=(8, 0, -.3), reach=(.1, .65))])
check(wear.too_big([few]) == [], 'a pane with a crack of 9 points is too big')
''')

seen = program('wear_seen.py', r'''
import numpy as np
from mathutils import Vector
OUT = sys.argv[-1] + '.exr'
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.use_adaptive_sampling, sc.cycles.seed = 'CPU', 24, False, False, 3
sc.render.resolution_x = sc.render.resolution_y = 64
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format, sc.render.image_settings.color_depth = 'OPEN_EXR', '32'
world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
sc.world = world
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
cam.data.type = 'ORTHO'
sc.collection.objects.link(cam)
sc.camera = cam
bpy.ops.object.light_add(type='AREA', location=(0, 2.5, 2.5))
lamp = bpy.context.object
lamp.data.size, lamp.data.energy = 1.5, 3000.0
lamp.rotation_euler = (Vector((0, 0, 0)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()


def view(loc, rot, scale, sky, lit):
    cam.location, cam.rotation_euler, cam.data.ortho_scale = loc, rot, scale
    world.node_tree.nodes['Background'].inputs[1].default_value = sky
    lamp.hide_render = not lit


def shot():
    sc.render.filepath = OUT
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(OUT)
    px = np.empty(64 * 64 * 4, dtype='f4')
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(64, 64, 4)[:, :, :3]              # row 0 is the lowest


ax = (np.arange(64) + .5) / 64.0 - .5                   # the middle of each pixel, in shares of the frame
X, Y = np.meshgrid(ax, ax)

# ---- a footprint dirties its place and nothing a pace away (floor of 2 m seen from above)
bpy.ops.mesh.primitive_plane_add(size=2.0)
floor = bpy.context.object
floor.data.materials.append(wear.material('powdercoat', color=(.7, .7, .7)))
view((0, 0, 3), (0, 0, 0), 2.0, 1.0, False)
a = shot()
wear.touch([floor], [((0, 0, 0), .05)], 'foot', 1.0)        # at the full amount: there the dirt went far (the review's case)
d = np.abs(shot() - a).max(axis=2)
r = np.hypot(X * 2, Y * 2)
told['foot'] = dict(near=float(d[r < .06].mean()), mid=float(d[(r > .25) & (r < .5)].max()), far=float(d[r > .6].max()))
check(told['foot']['near'] > .01, 'a footprint does not show in its place')
check(told['foot']['far'] < .004, 'a footprint dirties the floor 60 cm away')
floor.hide_render = True

# ---- dust on a flocked top: it stays a black top (an even pale film made it mid grey)
bpy.ops.mesh.primitive_plane_add(size=2.0)
top = bpy.context.object
top.data.materials.append(wear.material('flock'))
a = float(shot().mean())
wear.dust([top], .7)
b = float(shot().mean())
told['dust'] = dict(plain=a, dusty=b)
check(b - a < .04, 'dust turns a flocked top grey')
top.hide_render = True

# ---- dried runs hang under a sloping seam, none above it (wall of 2 m seen from the front)
bpy.ops.mesh.primitive_plane_add(size=2.0, rotation=(math.pi / 2, 0, 0))
wall = bpy.context.object
wall.data.materials.append(wear.material('powdercoat', color=(.7, .7, .7)))
view((0, -3, 0), (math.pi / 2, 0, 0), 2.0, 1.0, False)
a = shot()
wear.runs([wall], .9, seed=1, where=[((-.6, 0, .5), (.6, 0, -.1))], length=.3)
d = np.abs(shot() - a).max(axis=2)
x, z = X * 2, Y * 2
seam = .5 - (x + .6) * .5
on = np.abs(x) < .5
told['runs'] = dict(above=float(d[on & (z > seam + .05)].max()), below=float(d[on & (z < seam - .02) & (z > seam - .2)].mean()),
                    low_end_above=float(d[(x > .2) & (x < .5) & (z > seam + .05) & (z < seam + .5)].max()))
check(told['runs']['below'] > .002, 'no runs under the seam')
check(told['runs']['above'] < .004, 'runs hang in the air above a sloping seam')
wall.hide_render = True

# ---- a pane of 6 mm with a crack given through its middle: the crack shows (lit from behind, dark beyond)
bpy.ops.mesh.primitive_cube_add(size=1.0)
pane = bpy.context.object
pane.scale = (.8, .006, .5)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
view((0, -3, .05), (math.pi / 2, 0, 0), .2, .02, True)
wear.clear(pane, 'glass', age=0.0, inside=(0, -5, 0), thin=False)
a = shot()
wear.clear(pane, 'glass', age=0.0, inside=(0, -5, 0), thin=False, cracks=[[(-.3, 0, -.1), (0, 0, .05), (.3, 0, -.05)]])
d = np.abs(shot() - a).max(axis=2)
told['crack'] = dict(pixels=int((d > .01).sum()), most=float(d.max()))
check(told['crack']['pixels'] >= 12, 'a crack through the middle of a solid pane does not show')

# ---- water on the pane and a blade over it: less of the outer face's dry dirt, not more
view((0, -3, 0), (math.pi / 2, 0, 0), .5, .02, True)
wear.clear(pane, 'glass', age=0.0, inside=(0, -5, 0), thin=False)
a = shot()
wear.clear(pane, 'glass', age=.8, seed=2, inside=(0, -5, 0), thin=False)
dry = float(np.clip(shot() - a, 0, None).mean())
def water(wet, swept):                                  # the two inputs a package that puts water on the pane sets
    for name, v in (('WEAR_IN_wet', wet), ('WEAR_IN_swept', swept)):
        n = pane.active_material.node_tree.nodes[name]
        (n.inputs[0] if len(n.inputs) else n.outputs[0]).default_value = v


water(1.0, 0.0)
wet = float(np.clip(shot() - a, 0, None).mean())
water(1.0, 1.0)
swept = float(np.clip(shot() - a, 0, None).mean())
told['water'] = dict(dry=dry, wet=wet, swept=swept)
check(dry > 1e-4, 'an aged pane shows nothing against the light')
check(wet < dry and swept < wet and swept < .75 * dry, 'water and a blade leave the dirt of the outer face (%.5f dry, %.5f wet, %.5f swept)' % (dry, wet, swept))
''')

failed = []                                             # all three runs first, then the verdict: one says what the others found
found, log = findings(controls)
failed += found['failed']
if 'it bends (armature)' not in log:
    failed.append('a thing that bends is not said to be left alone')
if log.count('tape missed every surface') != 2:
    failed.append('a tape that finds no surface does not say so')
for path in (sure, seen):
    failed += findings(path)[0]['failed']
assert not failed, failed
print('PASS')
