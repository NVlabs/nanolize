# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/operate in Blender, on the CPU: the figure is built, keyed from a plan, saved, and opened again as the farm
opens it.

1. The figure builds with every head cover and hand cover, at two sizes of person, without a hole or a stray number.
2. The keys in the file reproduce the series they were written from (curves read at the steps' own times), and the
   bones stand where the solver put them at whole and at fractional frames.
3. The gloves, measured in the file against the stand's own meshes (the ring, the knob) where they are at that
   frame, while the rim turns through its range and the trunk is pushed about: every finger's pad within 0.5 mm
   of what it holds, no point of a glove deeper in it than 1.5 mm (0.8 mm of that is the press the grip asks
   for); with `press` on, no deeper than 0.4 mm.
4. The saved file: no physics modifier, no rigid body, no driver, no curve modifier, no handler, no script text; the
   same motion steps on every part; opened with scripts off and without the kit, the gloves, the suit and a label's
   patch are where they were.
5. The hooks: the flat places for labels are objects with a UV map that only bones and a shrinkwrap move; the
   material slots are named and `dress` puts another material in one; the attributes the materials read are on
   the meshes; a full helmet with a visor and a yoke with its tethers build.
"""
import sys

import numpy as np

from _body_util import blender, values, work  # noqa: E402

BUILD = r'''
import operate
from operate import look, build, body as B
st = look.stand(detail=0.5, seconds=4.0, turn=45.0, press=False)
fig, m = st["fig"], st["motion"]
scene = bpy.context.scene
print("READBACK", fig.readback())
worst = 0.0
for i in (0, 37, 291, 333, 480, 611, 720, 960):
    f = float(fig.frame_of(i))
    scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
    bpy.context.view_layer.update()
    for b in ("hand.R", "hand.L", "index.3.R", "thumb.2.L", "head", "forearm.L", "spine"):
        worst = max(worst, float(np.abs(np.array(fig.root.pose.bones[b].matrix) - m.D[b][i] @ fig.rest[b]).max()))
print("BONES", worst)
things = {st["rim"]: st["things"]["ring"], st["lever"]: [st["things"]["knob"], st["things"]["shaft"]]}
r = fig.check(m, 40, meshes=things)
print("CHECK", r["R"]["gap"], r["R"]["inside"], r["L"]["gap"], r["L"]["inside"], r["R"]["steps"], r["L"]["steps"])
fig.press("R", st["things"]["ring"]); fig.press("L", st["things"]["ring"]); fig.press("R", st["things"]["knob"]); fig.press("R", st["things"]["shaft"])
r = fig.check(m, 40, meshes=things)
print("PRESSED", r["R"]["gap"], r["R"]["inside"], r["L"]["gap"], r["L"]["inside"])
hard = ("CLOTH", "SOFT_BODY", "COLLISION", "FLUID", "DYNAMIC_PAINT", "PARTICLE_SYSTEM", "PARTICLE_INSTANCE", "OCEAN", "EXPLODE")
phys = [md.type for o in bpy.data.objects for md in o.modifiers if md.type in hard]
blocks = [x for c in (bpy.data.objects, bpy.data.meshes, bpy.data.shape_keys, bpy.data.materials, bpy.data.armatures, bpy.data.node_groups,
                      bpy.data.worlds, bpy.data.scenes) for x in c]
drivers = sum(len(x.animation_data.drivers) for x in blocks if x.animation_data)
curves = [fc for x in blocks if x.animation_data and x.animation_data.action for fc in (build._curves(x) or [])]
print("FILE", len(phys), sum(1 for o in bpy.data.objects if o.rigid_body), drivers, sum(len(fc.modifiers) for fc in curves),
      len(bpy.app.handlers.frame_change_pre) + len(bpy.app.handlers.frame_change_post), len(bpy.data.texts), len(curves))
every = list(fig.parts.values()) + list(fig.patches.values())
print("STEPS", len({o.cycles.motion_steps for o in [fig.root] + every}), int(all(o.cycles.use_deform_motion for o in every)))
names = {k: o.name for k, o in fig.parts.items()}
names["patch"] = fig.patches["cuff_R"].name
print("PARTS", len(names) - 1, len(fig.root.data.bones))
print("PATCHES", len(fig.patches), int(all(len(o.data.uv_layers) == 1 and [md.type for md in o.modifiers] == ["ARMATURE", "SHRINKWRAP"]
                                           for o in fig.patches.values())))
slots = fig.materials
other = bpy.data.materials.new("another cloth")
old = fig.dress("cloth", other)
print("SLOTS", int(all(k in slots for k in ("cloth", "glove", "helmet.paint", "helmet.trim", "helmet.liner", "harness.webbing", "label", "patch"))),
      int(fig.parts["suit"].data.materials[0] == other and fig.materials["cloth"] == other and old == slots["cloth"]))
fig.dress("cloth", old)
has = lambda k, names_: all(n in fig.parts[k].data.attributes for n in names_)
print("ATTRS", int(has("suit", ("rest", "sd", "su", "sm", "qa", "qb", "qm", "panel", "rub"))
                   and has("glove.R", ("rest", "sd", "su", "sm", "palm", "pad", "fork", "wear", "quilt", "qu", "qm")) and has("helmet", ("rest", "across", "low"))))
where = {}
for f in (7.0, 30.4, 61.75):
    scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
    dg = bpy.context.evaluated_depsgraph_get()
    for k in ("glove.R", "glove.L", "suit", "patch"):
        ev = bpy.data.objects[names[k]].evaluated_get(dg)
        me = ev.to_mesh()
        where["%s %g" % (names[k], f)] = build._co(me)[::101]
        ev.to_mesh_clear()
np.savez(sys.argv[-1] + ".npz", **where)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
# the other covers and another person
a = operate.figure("B", head="cap", hands="mittens", harness=False, detail=0.4, stature=1.62, build=0.8, seed=3)
b = operate.figure("C", head="hood", detail=0.4, stature=1.92, build=-0.8)
ok = 1
for fg in (a, b):
    for o in fg.parts.values():
        co = build._co(o.data)
        ok &= int(np.isfinite(co).all() and len(co) > 200 and len(o.vertex_groups) > 0)
print("COVERS", ok, sorted(a.parts), sorted(b.parts), a.body.cover, round(a.body.L1 / b.body.L1, 3))
d = operate.figure("D", form="full", yoke=True, leather=True, worn=0.9, patches=["collar_back"], detail=0.4)
ok = 1
for o in list(d.parts.values()) + list(d.patches.values()):
    co = build._co(o.data)
    ok &= int(np.isfinite(co).all() and len(co) > 20)
print("FORMS", ok, int("yoke" in d.parts), len(d.patches), int("helmet.visor" in d.materials and "yoke.tether" in d.materials))
'''

REOPEN = r'''
assert "operate" not in sys.modules and not bpy.app.autoexec_fail
want = np.load(sys.argv[-1] + ".npz")
scene = bpy.context.scene
worst = 0.0
for key in want.files:
    name, f = key.rsplit(" ", 1)
    f = float(f)
    scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
    dg = bpy.context.evaluated_depsgraph_get()
    ev = bpy.data.objects[name].evaluated_get(dg)
    me = ev.to_mesh()
    a = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", a)
    ev.to_mesh_clear()
    worst = max(worst, float(np.abs(a.reshape(-1, 3)[::101] - want[key]).max()))
moved = float(np.abs(want[[k for k in want.files if "glove.R" in k][0]] - want[[k for k in want.files if "glove.R" in k][-1]]).max())
print("REOPENED", worst, moved, bpy.app.autoexec_fail)
'''

out = blender(BUILD, work / "operator.blend", timeout=1500)
print("\n".join(ln for ln in out.splitlines() if ln.startswith("OPERATE ")))
assert values(out, "READBACK")[0] < 1e-5, values(out, "READBACK")
assert values(out, "BONES")[0] < 2e-5, values(out, "BONES")
gr, ir, gl, il, nr, nl = values(out, "CHECK")
assert nr >= 20 and nl >= 30, (nr, nl)
assert max(gr, gl) < 0.0005 and max(ir, il) < 0.0015, "gloves on the rim without press: gap %.2f / %.2f mm, inside %.2f / %.2f mm" % (gr * 1e3, gl * 1e3, ir * 1e3, il * 1e3)
pg, pi_, pg2, pi2 = values(out, "PRESSED")
assert max(pg, pg2) < 0.0005 and max(pi_, pi2) < 0.0004, "gloves on the rim with press: gap %.2f / %.2f mm, inside %.2f / %.2f mm" % (pg * 1e3, pg2 * 1e3, pi_ * 1e3, pi2 * 1e3)
f = values(out, "FILE")
assert f[:6] == [0, 0, 0, 0, 0, 0] and f[6] > 100, "the file carries something that needs Python or a simulation: %s" % f
assert values(out, "STEPS") == [1, 1], "the parts do not share their motion steps"
assert values(out, "PARTS") == [6, 45]
assert values(out, "PATCHES") == [8, 1], "the places for labels: %s" % values(out, "PATCHES")
assert values(out, "SLOTS") == [1, 1], "the material slots: %s" % values(out, "SLOTS")
assert values(out, "ATTRS") == [1], "an attribute that a material reads is not on its mesh"
assert values(out, "FORMS") == [1, 1, 1, 1], "the full helmet, the yoke or the choice of patches: %s" % values(out, "FORMS")
cov = [ln for ln in out.splitlines() if ln.startswith("COVERS")][0]
assert cov.startswith("COVERS 1 ") and "'cap'" in cov and "'hood'" not in cov.split("]")[0] and "mittens" in cov, cov
out2 = blender(REOPEN, work / "operator.blend", src=work / "operator.blend")
worst, moved, fail = [ln for ln in out2.splitlines() if ln.startswith("REOPENED")][0].split()[1:]
assert float(worst) < 2e-5 and float(moved) > 0.02 and fail == "False", (worst, moved, fail)
print("operator_build: keys reproduce the series to %.1e, bones to %.1e; gloves %.2f mm from the rim at most, %.2f mm inside it "
      "(%.2f with press); the saved file plays without Python (%.1e m)" % (values(out, "READBACK")[0], values(out, "BONES")[0],
                                                                         max(gr, gl) * 1e3, max(ir, il) * 1e3, max(pi_, pi2) * 1e3, float(worst)))
