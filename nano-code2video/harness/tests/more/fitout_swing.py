# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""fitout.parts, lines that move: a hanging cable, a coiled lead to a thing that moves by itself and the free tail of
a strap swing with a keyed, shaking parent. Their held ends stay where they are held at every frame and between
frames, no stored shape bends tighter than the line may (or the frame is named), shapes stored twice per frame move
inside the frame, and the saved file moves the same with scripts switched off and holds no driver and no text."""
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _fitout_util import blender, rows, work  # noqa: E402

BODY = r'''
import time
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 96
cab = bpy.data.objects.new('cab', None)
head = bpy.data.objects.new('head', None)
for o in (cab, head):
    sc.collection.objects.link(o)
head.parent = cab
for h in range(2, 2 * 97):                                           # keys on the frames and half way between them
    f = h / 2.0
    t = (f - 1) / 24.0
    hit = .022 * math.exp(-((t - 1.5) / .02) ** 2) - .015 * math.exp(-((t - 3.0) / .025) ** 2)   # two hard knocks
    cab.location = (.003 * math.sin(2 * math.pi * 5.0 * t) + hit, .002 * math.sin(2 * math.pi * 8.3 * t), .004 * math.sin(2 * math.pi * 3.7 * t) + .5 * hit)
    cab.rotation_euler = (.012 * math.sin(2 * math.pi * 2.1 * t), .015 * math.sin(2 * math.pi * 3.1 * t), 0)
    cab.keyframe_insert('location', frame=f)
    cab.keyframe_insert('rotation_euler', frame=f)
    head.location = (.3 + .012 * math.sin(2 * math.pi * 1.3 * t), .2, .5 + .010 * math.sin(2 * math.pi * 2.2 * t))
    head.keyframe_insert('location', frame=f)
sc.frame_set(1)
hang = parts.cable([(0, 0, .5), (0, 0, .2)], .005, ends=('gland', 'plug'), end_normals=((0, 0, -1), None), slack=.03, name='hang')
lead = parts.cable([(0, .2, .3), tuple(head.matrix_world.translation)], .005, kind='curly', ends=('plug', 'plug'), slack=.10, rmin=.008, name='lead')
tail = parts.strap([((.2, 0, .5), (0, 1, 0)), (.2, .03, .25)], .05, ends=('sewn', 'cut'), bar=.02, slack=.01, name='tail')
half = parts.cable([(.4, 0, .5), (.4, 0, .25)], .005, ends=('gland', 'plug'), end_normals=((0, 0, -1), None), slack=.03, name='half')
for o in (hang, lead, tail, half):
    o.parent = cab
rest = {o.name: float(parts._circumradius(np.array(json.loads(o['fit_path']))).min()) for o in (hang, lead, tail, half)}
t0 = time.time()
res = parts.swing([hang, lead, tail], frames=(1, 96), every=2, loose={hang.name: 'end', tail.name: 'end'}, follow={lead.name: head})
res += parts.swing(half, frames=(30, 50), every=.5, loose='end')
print('TIMES swing', time.time() - t0)
for o, r in zip((hang, lead, tail, half), res):
    print('SWING', o.name, r['keys'], r['bend'], r['rmin'], rest[o.name], r['bend_frame'], r['eased'], r['travel'], r['megabytes'], len(o.data.vertices),
          len(o.data.shape_keys.key_blocks))
try:
    parts.swing(hang)
    print('TWICE no')
except ValueError:
    print('TWICE refused')
# a region asks before the shot has keyed anything it knows of; the shot answers
late = parts.cable([(.6, 0, .5), (.6, 0, .2)], .005, ends=('gland', 'plug'), end_normals=((0, 0, -1), None), slack=.03, name='late')
late.parent = cab
asked = parts.swing(late, loose='end', later=True)
print('LATER', len(asked), int(late.data.shape_keys is None), int('fit_swing_ask' in late))
done = parts.settle(frames=(1, 96))
print('SETTLE', len(done), done[0]['keys'], len(late.data.shape_keys.key_blocks), len(parts.settle(frames=(1, 96))))
bench = bpy.data.objects.new('bench', None)                          # a thing that never moves, and a line on it
sc.collection.objects.link(bench)
still = parts.cable([(1, 0, .5), (1, 0, .2)], .005, slack=.03, name='still')
still.parent = bench
r = parts.swing(still, frames=(1, 96), loose='end')[0]
print('STILL', r['keys'], int(still.data.shape_keys is None))
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
'''

CHECK = r'''
sc = bpy.context.scene
cab, head = bpy.data.objects['cab'], bpy.data.objects['head']
drivers = sum(len(b.animation_data.drivers) for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.shape_keys, bpy.data.materials, bpy.data.node_groups)
              for b in coll if b.animation_data)
mods = sum(len(o.modifiers) for o in bpy.data.objects)
print('FILE', bpy.app.autoexec_fail, int(bpy.context.preferences.filepaths.use_scripts_auto_execute), len(bpy.data.texts), drivers, mods)


def local(o, f, frame_of):
    """The line's points at frame f (which may lie between two frames), as the thing `frame_of` sees them."""
    sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
    Mi = np.linalg.inv(np.array(frame_of.matrix_world))
    return co(o) @ Mi[:3, :3].T + Mi[:3, 3]


for name in ('hang', 'lead', 'tail', 'half', 'late'):
    o = bpy.data.objects[name]
    P = np.array(json.loads(o['fit_path']))
    V0 = local(o, 1, cab)
    start = np.linalg.norm(V0 - P[0], axis=1) < .008                 # what lies at the held start
    endp = np.linalg.norm(V0 - P[-1], axis=1) < .008                 # and at the far end
    H0 = local(o, 1, head)
    worst_start = worst_end = moved = 0.0
    for f in [1 + .5 * i for i in range(0, 191, 3)]:
        V = local(o, f, cab)
        worst_start = max(worst_start, float(np.linalg.norm(V[start] - V0[start], axis=1).max()))
        moved = max(moved, float(np.linalg.norm(V - V0, axis=1).max()))
        if name == 'lead':
            worst_end = max(worst_end, float(np.linalg.norm(local(o, f, head)[endp] - H0[endp], axis=1).max()))
    print('HELD', name, int(start.sum()), int(endp.sum()), worst_start, worst_end, moved)
h = bpy.data.objects['half']
a, m, b = local(h, 40, cab), local(h, 40.5, cab), local(h, 41, cab)
print('INSIDE', float(np.linalg.norm(m - (a + b) / 2, axis=1).max()), float(np.linalg.norm(b - a, axis=1).max()))
'''

blend = work / "swing.blend"
out = blender(BODY, blend)
seconds = float(rows(out, "TIMES swing")[0][0])
keys_want = {"hang": 49, "lead": 49, "tail": 49, "half": 41}
named = [line for line in out.splitlines() if line.startswith("FITOUT WARNING")]
total_mb = 0.0
for name, keys, bend, rmin, rest, frame, eased, travel, mb, verts, blocks in rows(out, "SWING "):
    assert int(keys) >= keys_want[name] and int(blocks) == int(keys) + 1, "%s stores %s shapes in %s blocks" % (name, keys, blocks)
    allowed = min(float(rmin), float(rest))
    told = any((" %s bends to a radius" % name) in line and ("frame %.2f" % float(frame)) in line for line in named)
    assert float(bend) >= .95 * allowed or told, "%s bends to %.1f mm at frame %s (allowed %.1f) and no line says so" % (
        name, float(bend) * 1000, frame, allowed * 1000)
    if name == "tail":                                               # webbing must keep it outright
        assert float(bend) >= .95 * allowed, "%s bends to %.1f mm at frame %s, allowed %.1f" % (name, float(bend) * 1000, frame, allowed * 1000)
    assert .002 < float(travel) < .30, "%s travels %.1f mm" % (name, float(travel) * 1000)
    assert abs(float(mb) - int(keys) * int(verts) * 12 / 1e6) < .02, (name, mb)
    total_mb += float(mb)
assert rows(out, "TWICE ")[0][0] == "refused", "a line that has its shapes took a second swing"
assert rows(out, "LATER ")[0] == ["0", "1", "1"], "swing(later=True) made something: %s" % rows(out, "LATER ")[0]
n_done, keys_late, blocks_late, again = map(int, rows(out, "SETTLE ")[0])
assert n_done == 1 and keys_late >= 49 and blocks_late == keys_late + 1 and again == 0, "settle: %s" % rows(out, "SETTLE ")[0]
# a line on a thing that does not move must not be given keys: a check for motion would take them for movement
assert rows(out, "STILL ")[0] == ["0", "1"], "a line fixed to nothing that moves got shapes: %s" % rows(out, "STILL ")[0]
assert any(line.startswith("FITOUT WARNING  still is fixed to nothing that moves") for line in named), "the still line was not named"

out2 = blender(CHECK, src=blend)
fail, auto, texts, drivers, mods = rows(out2, "FILE ")[0]
assert (auto, texts, drivers, mods) == ("0", "0", "0", "0"), "the saved file leans on scripts: %s" % rows(out2, "FILE ")[0]
most = 0.0
for name, n_start, n_end, w_start, w_end, moved in rows(out2, "HELD "):
    assert int(n_start) > 0, "%s has nothing at its start" % name
    assert float(w_start) < .0005, "%s: its held start moves %.2f mm against what carries it" % (name, float(w_start) * 1000)
    assert float(moved) > .002, "%s does not move in the saved file (%.2f mm)" % (name, float(moved) * 1000)
    if name == "lead":
        assert int(n_end) > 0 and float(w_end) < .002, "the lead's end leaves the thing it follows by %.2f mm" % (float(w_end) * 1000)
    most = max(most, float(moved))
mid, step = map(float, rows(out2, "INSIDE ")[0])
assert step > 1e-4, "the line stored twice per frame stands still over the knock"
print("fitout_swing ok: 4 lines over 96 frames in %.1f s, %.1f MB of shapes, held ends within 0.5 mm, the followed end within 2 mm, "
      "largest swing %.0f mm; between two frames the half-frame shape is %.2f mm off the straight line (%d bends named)"
      % (seconds, total_mb, most * 1000, mid * 1000, len(named)))
