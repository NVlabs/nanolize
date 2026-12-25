# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The glove on a lever and on a ring that is not the plan's, measured on the meshes that render (Blender, CPU).

1. On the stand the right hand holds the lever's knob from 1.6 s: against knob and shaft together no point of
   the glove is deeper than a millimetre in either (the shaft ran through the thumb, 6.9 mm deep, which is its
   axis), and the thumb lies on one of them.
2. `fig.check(motion)` without meshes measures against the meshes given to `press` and says so.
3. A ring whose tube is thinner than the plan's leaves the glove floating, and the check says it: a gap of
   millimetres and the line in capitals (measured against the plan's formula it was 0.04 mm).
4. The places for labels are built hidden from the render and shown by `fig.label`; `detail` per part builds.
"""
from _body_util import blender, values

out = blender(r"""
from operate import build, look
import operate
st = look.stand(detail={"suit": 0.3, "gloves": 0.4, "head": 0.3})
fig, m, th = st['fig'], st['motion'], st['things']
hold = [i for i in (400, 440, 480, 520, 560) if m.drive['hold.R'][i] >= 1.0]
both = fig.check(m, hold, meshes={st['rim']: th['ring'], st['lever']: [th['knob'], th['shaft']]})['R']
print("LEVER", len(hold), both['steps'], both['gap'], both['thumb'], both['inside'])
shaft = fig.check(m, hold, meshes={st['rim']: th['ring'], st['lever']: th['shaft']})['R']
print("SHAFT", shaft['inside'])
dflt = fig.check(m, hold)['R']
print("DEFAULT", dflt['inside'], int(dflt['against'] == 'the meshes given to press'))
bpy.context.scene.frame_set(1)
bpy.ops.mesh.primitive_torus_add(major_radius=look.RIM_R, minor_radius=0.011, major_segments=120, minor_segments=32)
thin = bpy.context.object
thin.matrix_world = Matrix(st['rim'].first().tolist())
bpy.context.view_layer.update()
t = fig.check(m, [0], meshes={st['rim']: thin})
print("THIN", t['R']['gap'], t['L']['gap'], int(any("THE MESHES ARE NOT THE PLAN'S SHAPES" in ln for ln in fig.lines[-2:])))
same = fig.check(m, [0], meshes={st['rim']: th['ring']})
print("SAME", same['R']['gap'], int(any("THE MESHES ARE NOT" in ln for ln in fig.lines[-2:])))
print("POINTS", len(fig.parts['suit'].data.vertices), len(fig.parts['glove.R'].data.vertices))
hidden = all(o.hide_render for o in fig.patches.values())
word = bpy.data.materials.new("OP.word")
shown = fig.label("back", word)
print("LABEL", len(fig.patches), int(hidden), int(not shown.hide_render and shown.data.materials[0] == word and fig.materials["patch.back"] == word))
""")
for line in out.splitlines():
    if line.startswith(('LEVER', 'SHAFT', 'DEFAULT', 'THIN', 'SAME', 'POINTS', 'LABEL', 'OPERATE check', 'OPERATE grip right hand, ball', 'OPERATE travel')):
        print(line)
asked, n, gap, thumb, inside = values(out, 'LEVER')
assert asked >= 3 and n == asked and gap < 0.001 and thumb < 0.0015 and inside < 0.001, (asked, n, gap, thumb, inside)
assert values(out, 'SHAFT')[0] < 0.001, values(out, 'SHAFT')
inside, said = values(out, 'DEFAULT')
assert inside < 0.001 and said == 1, (inside, said)
r, l, loud = values(out, 'THIN')
assert r > 0.003 and l > 0.003 and loud == 1, (r, l, loud)
gap, loud = values(out, 'SAME')
assert gap < 0.0005 and loud == 0, (gap, loud)
suit, glove = values(out, 'POINTS')
assert glove > 0 and suit > 0
count, hidden, shown = values(out, 'LABEL')
assert count >= 6 and hidden == 1 and shown == 1, (count, hidden, shown)
print("operator_lever: on the knob the glove is at most %.2f mm in knob and shaft, the thumb %.2f mm from them; a ring of 11 mm "
      "under a plan of 16 mm shows as %.1f mm of air" % (inside * 1e3, thumb * 1e3, r * 1e3))
