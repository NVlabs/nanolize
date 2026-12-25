# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The card of kit/operate (its README) as a session follows it, in Blender on the CPU.

1. The example of the card runs as it stands: nothing in it needs another kit or a file that is not there.
2. What it builds is the package's by the rule of the shot check: every object in the collection named after the
   package, every name beginning with the package's letters and an underscore (a figure named otherwise is
   counted as nobody's and fails `must_see`).
3. The thing the hands hold moves with the target (`fig.carry`): the mesh is where the target is at whole and
   fractional frames, and measured against it the gloves are on it at every closed step.
4. A thing that is not where the plan has it is found: with the mesh 0.2 m away the same check reports the
   distance, with `meshes=` and without (then against the meshes given to `press`), and says in capitals
   that the meshes are not the plan's shapes; a held target without a mesh in `meshes` is refused by name.
5. A later module gets the figure again: `operate.attach` returns the one that was built, `fig.shot(frames_before=B)`
   puts its motion and the carried mesh on the shot's clock (B frames earlier, the bones where the solver has
   them); with nothing left in memory `operate.attach` makes the figure again from the file, and a bake
   through it reads back.
"""
from _body_util import blender, tree, values

out = blender(r"""
os.environ["HOME"] = %r                                   # the card says ~/kit: a session has the kit there
card = open(%r).read()
example = card.split("```python\n", 1)[1].split("```", 1)[0]
exec(compile(example, "kit/operate/README.md", "exec"))
names = [o.name for o in coll.objects]
print("NAMES", len(names), int(all(n.upper().startswith("OP_") for n in names)),
      int(all(o.name in coll.objects for o in list(fig.parts.values()) + list(fig.patches.values()) + [fig.root, rim_mesh])),
      int(fig.parts["glove.R"].name == "OP_worker.glove.R"))
print("ON", found["R"]["steps"], found["L"]["steps"], max(found["R"]["gap"], found["L"]["gap"]), max(found["R"]["inside"], found["L"]["inside"]))
worst = 0.0
for i in (0, 30, 47, 90, 120):
    f = float(fig.frame_of(i))
    bpy.context.scene.frame_set(int(np.floor(f)), subframe=f - np.floor(f))
    bpy.context.view_layer.update()
    worst = max(worst, float(np.abs(np.array(rim_mesh.matrix_world) - ring.M(i)).max()))
print("CARRY", worst)
rim_mesh.animation_data_clear()                           # the thing is not where the plan has it
rim_mesh.matrix_world = Matrix(ring.first().tolist()) @ Matrix.Translation((0.0, 0.0, 0.2))
bpy.context.view_layer.update()
away = fig.check(motion, steps=[30, 90], meshes={ring: rim_mesh})
ideal = fig.check(motion, steps=[30, 90])
print("AWAY", away["R"]["gap"], ideal["R"]["gap"], int("press" in ideal["R"]["against"]), int("THE MESHES ARE NOT THE PLAN'S SHAPES" in fig.lines[-1]))
try:
    fig.check(motion, steps=[30], meshes={})
    print("UNNAMED", 0)
except ValueError as e:
    print("UNNAMED", int("no mesh was given for rim" in str(e)))
again = operate.attach("OP_worker")
f0 = float(fig.frame_of(60))
fig.carry(rim_mesh, ring)
fig.shot(frames_before=48)
f1 = float(fig.frame_of(60))
bpy.context.scene.frame_set(int(np.floor(f1)), subframe=f1 - np.floor(f1))
bpy.context.view_layer.update()
b = "hand.R"
print("SHOT", int(again is fig), f0 - f1, np.abs(np.array(fig.root.pose.bones[b].matrix) - motion.D[b][60] @ fig.rest[b]).max(),
      np.abs(np.array(rim_mesh.matrix_world) - ring.M(60)).max())
from operate import build
build.FIGURES.clear()
fresh = operate.attach("OP_worker")
fresh.bake(motion, fps=24, frames_before=0)
f2 = float(fresh.frame_of(60))
bpy.context.scene.frame_set(int(np.floor(f2)), subframe=f2 - np.floor(f2))
bpy.context.view_layer.update()
print("FRESH", int(fresh is not fig), int(sorted(fresh.parts) == sorted(fig.parts)), int(fresh.pressed["R"] == [rim_mesh]), fresh.readback(),
      np.abs(np.array(fresh.root.pose.bones[b].matrix) - motion.D[b][60] @ fresh.rest[b]).max(), f2)
""" % (str(tree), str(tree / "kit" / "operate" / "README.md")))
for ln in out.splitlines():
    if ln.startswith(("NAMES", "ON", "CARRY", "AWAY", "UNNAMED", "SHOT", "FRESH", "OPERATE check", "OPERATE carry")):
        print(ln)
n, mine, inside, glove = values(out, "NAMES")
assert n >= 8 and mine == 1 and inside == 1 and glove == 1, (n, mine, inside, glove)
nr, nl, gap, deep = values(out, "ON")
assert nr >= 10 and nl >= 10 and gap < 0.0005 and deep < 0.0005, (nr, nl, gap, deep)
assert values(out, "CARRY")[0] < 2e-5
away, ideal, said, loud = values(out, "AWAY")
assert away > 0.1 and ideal > 0.1 and said == 1 and loud == 1, (away, ideal, said, loud)
assert values(out, "UNNAMED") == [1]
same, moved, bone, mesh = values(out, "SHOT")
assert same == 1 and abs(moved - 48.0) < 1e-6 and bone < 2e-5 and mesh < 2e-5, (same, moved, bone, mesh)
new, parts, pressed, back, bone, f2 = values(out, "FRESH")
assert new == 1 and parts == 1 and pressed == 1 and back < 1e-5 and bone < 2e-5 and abs(f2 - 13.0) < 1e-6, (new, parts, pressed, back, bone, f2)
print("operator_card: the card's example runs; %d objects, all the package's; gloves %.2f mm off and %.2f mm in the scene's rim "
      "while it turns; with the rim 0.2 m away the check reports %.1f mm with meshes= and %.1f mm without; attach and shot hold"
      % (n, gap * 1e3, deep * 1e3, away * 1e3, ideal * 1e3))
