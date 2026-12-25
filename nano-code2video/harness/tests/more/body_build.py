# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""closeup.build in Blender: the hand is built for both sides with the contract's parameters, a grip is fitted to
a scene object and follows it, the skin does not enter the object in the evaluated scene, and the saved file
plays the same with scripts off."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _body_util import blender, values, work  # noqa: E402

BODY = r'''
from closeup import build, hand as H
scene = bpy.context.scene
for o in list(scene.objects): bpy.data.objects.remove(o)
rig = build.make("HandR", side="R", length=0.19, tone="tan", sleeve=dict(color=(0.3, 0.05, 0.05), cuff=0.03), texture=256)
left = build.make("HandL", side="L", tone=(0.5, 0.35, 0.25), texture=256)
left.place(H.rigid((0.5, 0, 0)), 1)
assert [m.type for m in rig.skin.modifiers] == ["ARMATURE", "CORRECTIVE_SMOOTH", "SUBSURF"]
assert rig.sleeve is not None and left.sleeve is None and rig.sleeve.parent_bone == "forearm"
assert len(rig.arm.data.bones) == 21 and len(rig.skin.vertex_groups) == 21
assert "cu_rest" in rig.skin.data.attributes and len(rig.skin.data.uv_layers) == 1
mat = rig.skin.data.materials[0]
assert any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes)
maps = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
assert len(maps) == 3 and all(i.packed_file is not None and i.size[0] == 256 for i in maps), "the skin maps must travel inside the file"
assert left.skin.data.materials[0] != mat, "each hand has its own skin"
try:
    build.make("X", tone="purple")
    raise SystemExit("an unknown tone must be refused")
except KeyError:
    pass
# the same asset at another size and side: the right hand is the mirror image, 0.19 m long
vr = np.array([v.co for v in rig.skin.data.vertices]); vl = np.array([v.co for v in left.skin.data.vertices])
print("T size", vr[:, 0].max() / vl[:, 0].max(), float(np.abs(vr[:, 1] / (0.19 / left.h.length) + vl[:, 1]).max()))

# a knob in the scene, on a panel; the hand takes it and turns it
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.012, depth=0.03)
knob = bpy.context.object; knob.name = "knob"
knob.rotation_mode = "QUATERNION"
knob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector((0, -1, 0)))
knob.location = (0, 0, 0.25)
bpy.context.view_layer.update()
shape = build.cylinder_of(knob, "Z")
print("T shape", shape.r, 2 * shape.h, *shape.a)
panel = H.Plane((0, 0.015, 0.25), (0, -1, 0))
fit = rig.grip("pinch", shape, toward=(0.25, -1, -0.25), frame=1, avoid=[panel])
print("T fit", fit.error * 1e3, fit.depth * 1e3, int(fit.limits_ok), len(fit.marks))
knob.keyframe_insert("rotation_quaternion", frame=1)
from mathutils import Quaternion
knob.rotation_quaternion = Quaternion((0, -1, 0), 0.5) @ knob.rotation_quaternion
knob.keyframe_insert("rotation_quaternion", frame=9)
moves = build.moves_of(knob, 1, 9)
fits, worst = rig.follow(fit, moves, 1)
print("T follow", len(fits), worst * 1e3)
rig.press(knob)
# the press works on the subdivided skin, and only on the skin the fit left at the knob
assert [m.type for m in rig.skin.modifiers] == ["ARMATURE", "CORRECTIVE_SMOOTH", "SUBSURF", "SHRINKWRAP"]
group = rig.skin.vertex_groups["press"]
inside = [v.index for v in rig.skin.data.vertices if any(g.group == group.index for g in v.groups)]
print("T group", len(inside), len(rig.skin.data.vertices))
# measured in the scene: the contact vertices are where the fit says, and no skin is inside the knob
scene.frame_set(9)
print("T scene", rig.contacts(fits[-1], 9) * 1e3)
def deepest(frame, with_press=True, flat=False):
    """Deepest point of the subdivided skin inside the knob (mm), or how many of its points lie on the knob."""
    scene.frame_set(frame)
    for m in rig.skin.modifiers:
        if m.type == "SHRINKWRAP": m.show_viewport = with_press
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    ev = rig.skin.evaluated_get(dg); me = ev.to_mesh()
    P = np.array([ev.matrix_world @ v.co for v in me.vertices]); ev.to_mesh_clear()
    d = build.cylinder_of(knob, "Z").sdf(P)
    return int((np.abs(d) < 3e-5).sum()) if flat else float(max(0.0, -d.min())) * 1e3
print("T depth", deepest(1, False), deepest(1), deepest(5), deepest(9))
print("T flat", deepest(1, False, True), deepest(1, True, True), deepest(9, True, True))
# quaternion keys stay on one side (no flips between frames)
flips = 0
for pb in rig.arm.pose.bones:
    last = None
    for f in range(1, 10):
        scene.frame_set(f)
        q = pb.rotation_quaternion.copy()
        if last is not None and last.dot(q) < 0.9: flips += 1
        last = q
print("T flips", flips)
# a flat hand wipes along a table: the whole hand travels, every contact stays on the surface
table = H.Plane((0.5, 0, 0.0), (0, 0, 1))
f2 = left.grip("flat", table, toward=(-0.25, -1, 0), frame=1)
mv = [H.rigid((0.01 * k, 0.004 * k, 0)) for k in range(1, 9)]
fl, w2 = left.follow(f2, mv, 1, move_root=True)
S = left.h.skin(left.h.matrices(fl[-1].pose, fl[-1].root))
print("T wipe", f2.error * 1e3, f2.depth * 1e3, w2 * 1e3, float(max(0, -table.sdf(S).min())) * 1e3, len(f2.marks))
# a tiny render proves that the materials compile and the frame is not black
scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.cycles.samples = 4
scene.render.resolution_x, scene.render.resolution_y = 96, 54
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scene.collection.objects.link(cam)
cam.location = (0.25, -0.55, 0.55); cam.rotation_euler = (Vector((0, 0, 0.25)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3; scene.collection.objects.link(sun)
sun.rotation_euler = (0.6, 0.2, 0.3)
scene.render.filepath = sys.argv[-1] + ".png"
scene.frame_set(1)
bpy.ops.render.render(write_still=True)
img = bpy.data.images.load(scene.render.filepath)
px = np.array(img.pixels[:]).reshape(-1, 4)
print("T render", float(px[:, :3].mean()), float((px[:, :3].max(axis=1) > 0.05).mean()))
keep = []
for f in (1, 5, 9):
    scene.frame_set(f)
    keep.append([np.array(rig.arm.matrix_world @ pb.matrix) for pb in rig.arm.pose.bones])
np.save(sys.argv[-1] + ".npy", np.array(keep))
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
'''
out = blender(BODY, work / "hand.blend", timeout=800)
size = values(out, "T size")
assert abs(size[0] - 0.19 / 0.1768) < 0.01 and size[1] < 1e-5, size
shape = values(out, "T shape")
assert abs(shape[0] - 0.012) < 1e-4 and abs(shape[1] - 0.03) < 1e-4 and abs(shape[3] + 1) < 1e-5, shape
fit = values(out, "T fit")
assert fit[0] < 0.3 and fit[1] < 1.0 and fit[2:] == [1, 2], fit
follow = values(out, "T follow")
assert follow[0] == 9 and follow[1] < 0.3, follow
assert values(out, "T scene")[0] < 0.6
depth = values(out, "T depth")
assert depth[0] > 0.8, "the pads must press into the knob before the press flattens them: %s mm" % depth
assert max(depth[1:]) < 0.05, "skin inside the knob in the evaluated scene: %s mm" % depth
group = values(out, "T group")
assert 4 <= group[0] < 0.2 * group[1], "the press must touch the skin at the knob and nothing else: %s" % group
flat = values(out, "T flat")
assert flat[1] >= flat[0] + 8 and flat[2] >= flat[0] + 8, "the pressed pads must lie flat on the knob: %s points" % flat
assert values(out, "T flips") == [0]
wipe = values(out, "T wipe")
assert wipe[0] < 0.3 and wipe[1] < 3.1 and wipe[2] < 0.3 and wipe[3] < 4.7 and wipe[4] >= 5, wipe
render = values(out, "T render")
assert render[0] > 0.01 and render[1] > 0.2, render
assert out.count("CLOSEUP grip") == 2 and out.count("CLOSEUP follow") == 2

CHECK = r'''
scene = bpy.context.scene
arm = bpy.data.objects["HandR"]
want = np.load(sys.argv[-1] + ".npy")
worst = 0.0
for i, f in enumerate((1, 5, 9)):
    scene.frame_set(f)
    got = np.array([np.array(arm.matrix_world @ pb.matrix) for pb in arm.pose.bones])
    worst = max(worst, float(np.abs(got - want[i]).max()))
print("T reopened", worst, int(bpy.app.autoexec_fail), len([d for o in bpy.data.objects if o.animation_data for d in o.animation_data.drivers]))
print("T handlers", len(bpy.app.handlers.frame_change_pre) + len(bpy.app.handlers.frame_change_post))
'''
out2 = blender(CHECK, work / "hand.blend", src=work / "hand.blend")
re = values(out2, "T reopened")
assert re[0] < 1e-5 and re[1:] == [0, 0], re
assert values(out2, "T handlers") == [0]
print("body_build: pinch %.2f mm, follow %.2f mm, pads %.2f mm into the knob before the press and %.3f mm after, %d points flat on it, wipe %.2f mm"
      % (fit[0], follow[1], depth[0], max(depth[1:]), flat[1], wipe[2]))
