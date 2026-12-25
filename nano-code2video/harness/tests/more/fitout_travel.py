# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""fitout.parts, a followed line in a place that itself moves: the trolley of an overhead crane travels 20 m in 96
frames and trembles all the way, its pendant control nods under it; a cable goes from a connector and a P-clip on
the trolley to a plug on the pendant with `follow=`. The line must live on the trolley: its fixed end, its clip and
its following end stay on their fixings within a millimetre at every frame and at every quarter frame between
(what the blur of a frame sees), and it still swings. One line is made before anything is keyed and carried out by
settle(), as a region does it; one is made after. A cable that hangs free on the trolley hangs as the same cable on
a bench that shakes alike and goes nowhere: a steady travel is no load. From the review of 06a95c6 (reviewer:
fable, B1)."""
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _fitout_util import blender, rows  # noqa: E402

BODY = r'''
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 96
trolley = bpy.data.objects.new('trolley', None)
pendant = bpy.data.objects.new('pendant', None)
bench = bpy.data.objects.new('bench', None)                           # shakes as the carrier does, and goes nowhere
for o in (trolley, pendant, bench):
    sc.collection.objects.link(o)
pendant.parent = trolley
pendant.location = (.55, 0, .62)
sc.frame_set(1)
bpy.context.view_layer.update()

def make(name, y):
    return parts.cable([(0, y, .5), via('p', (.2, y, .45), (0, 0, 1)), (.55, y, .62)], .006, ends=('connector', 'plug'),
                       end_normals=((1, 0, 0), None), slack=(.03, .3), follow=pendant, frames=(1, 96), name=name)

def marks(ob):
    """The vertices at the line's two ends, as the carrier and the followed thing see them now."""
    V, P = co(ob), np.array(json.loads(ob['fit_path']))
    W = np.array(ob.matrix_world)
    ends = [P[0] @ W[:3, :3].T + W[:3, 3], P[-1] @ W[:3, :3].T + W[:3, 3]]
    idx = [np.argsort(np.linalg.norm(V - e, axis=1))[:12] for e in ends]
    mid = np.argsort(np.linalg.norm(V - (P[len(P) * 2 // 3] @ W[:3, :3].T + W[:3, 3]), axis=1))[:12]
    return idx + [mid], [local(trolley, V[idx[0]]), local(pendant, V[idx[1]]), local(trolley, V[mid])]

def local(o, X):
    Mi = np.array(o.matrix_world.inverted())
    return X @ Mi[:3, :3].T + Mi[:3, 3]

early = make('early', -.2)                                            # a region: nothing is keyed yet
print('EARLY', int(early.data.shape_keys is None), int('fit_swing_ask' in early), int(early.parent == trolley))
ref = {'early': marks(early)}
for q in range(4, 4 * 96 + 1):                                        # keys on the frames and on every quarter between them
    f = q / 4.0
    t = (f - 1) / 24.0
    trolley.location = (20.0 * (f - 1) / 95.0 + .003 * math.sin(2 * math.pi * 9.0 * t), .002 * math.sin(2 * math.pi * 6.1 * t + 1),
                    .003 * math.sin(2 * math.pi * 4.3 * t + 2))
    trolley.rotation_euler = (.006 * math.sin(2 * math.pi * 3.1 * t), .008 * math.sin(2 * math.pi * 2.3 * t), .2 * t / 4.0)
    trolley.keyframe_insert('location', frame=f)
    trolley.keyframe_insert('rotation_euler', frame=f)
    bench.location = (.003 * math.sin(2 * math.pi * 9.0 * t), trolley.location[1], trolley.location[2])
    bench.rotation_euler = trolley.rotation_euler
    bench.keyframe_insert('location', frame=f)
    bench.keyframe_insert('rotation_euler', frame=f)
    pendant.location = (.55, .010 * math.sin(2 * math.pi * 1.1 * t), .62 + .020 * math.sin(2 * math.pi * .7 * t))
    pendant.rotation_euler = (0, .10 * math.sin(2 * math.pi * .7 * t), 0)
    pendant.keyframe_insert('location', frame=f)
    pendant.keyframe_insert('rotation_euler', frame=f)
sc.frame_set(1)
late = make('late', .2)                                               # the shot: the motion is keyed
free = []                                                             # a cable that hangs free, on the carrier and on the bench
for on in (trolley, bench):
    hang = parts.cable([(0, .5, .5), (0, .5, .2)], .005, ends=('gland', 'plug'), end_normals=((0, 0, -1), None), slack=.03, name='hang_' + on.name)
    parts._child(hang, on)
    parts.swing(hang, frames=(1, 96), loose='end')
    tip = np.argsort(co(hang)[:, 2])[:12]
    free.append((hang, on, tip, local(on, co(hang)[tip]), []))
ref['late'] = marks(late)
done = parts.settle(frames=(1, 96))
print('SETTLE', len(done), done[0]['keys'] if done else 0)
for ob in (early, late):
    info = json.loads(ob['fit_follow'])
    print('LINE', ob.name, int(ob.parent == trolley), info.get('base'), len(ob.data.shape_keys.key_blocks) if ob.data.shape_keys else 0,
          json.loads(ob['fit_swing'])['megabytes'], json.loads(ob['fit_swing'])['seconds'])
worst = {n: [0.0, 0.0, 0.0, 0.0, 0.0] for n in ref}
for q in range(4, 4 * 96 + 1):
    f = q / 4.0
    sc.frame_set(int(f), subframe=f - int(f))
    for ob in (early, late):
        (i0, i1, im), (r0, r1, rm) = ref[ob.name]
        V = co(ob)
        w = worst[ob.name]
        e = float(np.linalg.norm(local(pendant, V[i1]) - r1, axis=1).max())
        w[0] = max(w[0], float(np.linalg.norm(local(trolley, V[i0]) - r0, axis=1).max()))
        w[1 if q % 4 == 0 else 2] = max(w[1 if q % 4 == 0 else 2], e)
        d = local(trolley, V[im]) - rm
        w[3] = max(w[3], float(np.linalg.norm(d, axis=1).max()))
    for hang, on, tip, tip0, lag in free:                            # where its end hangs, as what carries it sees it
        lag.append(np.mean(local(on, co(hang)[tip]) - tip0, axis=0))
for n, w in worst.items():
    print('HELD', n, *w[:4])
a, b = np.array(free[0][4]), np.array(free[1][4])
half = len(a) // 2                                                    # the second half: a steady travel has long been taken up
print('DRAG', float(np.linalg.norm(a[half:].mean(0) - b[half:].mean(0))), float(np.linalg.norm(a, axis=1).max()),
      float(np.linalg.norm(b[half:].mean(0))))
for name, s in (('trolley', a), ('bench', b)):
    print('SERIES', name, ' '.join('%.1f,%.1f,%.1f' % tuple(1000 * x) for x in s[::24]))
print('FAR', float(np.linalg.norm(trolley.matrix_world.translation)), len(bpy.data.texts), sum(len(o.animation_data.drivers) for o in bpy.data.objects if o.animation_data))
'''

out = blender(BODY)
print('\n'.join(l for l in out.splitlines() if l.startswith(('SERIES', 'DRAG', 'HELD', 'FITOUT WARNING'))))
assert rows(out, "EARLY ")[0] == ["1", "1", "1"], "a followed line made before the motion is keyed must store nothing, ask, and be on its carrier: %s" % rows(out, "EARLY ")
assert int(rows(out, "SETTLE ")[0][0]) == 1 and int(rows(out, "SETTLE ")[0][1]) >= 96, "settle() did not carry out the followed line: %s" % rows(out, "SETTLE ")
for name, on_cab, base, blocks, mb, sec in rows(out, "LINE "):
    assert on_cab == "1" and base == "trolley" and int(blocks) >= 97, "the line `%s` does not live on its carrier: %s" % (name, (on_cab, base, blocks))
held = {r[0]: [float(x) for x in r[1:]] for r in rows(out, "HELD ")}
for name, (start, end_whole, end_between, swing) in held.items():
    assert start < .001, "`%s`: the fixed end leaves its place on the carrier by %.2f mm" % (name, start * 1000)
    assert end_whole < .001, "`%s`: the following end is %.2f mm off its place at a whole frame" % (name, end_whole * 1000)
    assert end_between < .001, "`%s`: the following end is %.2f mm off its place between two frames" % (name, end_between * 1000)
    assert swing > .0005, "`%s` does not move on its carrier (%.2f mm)" % (name, swing * 1000)
drag, sway, off = [float(x) for x in rows(out, "DRAG ")[0]]
assert drag < .005, "a cable that hangs free hangs %.1f mm from where it hangs on a bench that shakes alike and does not travel" % (drag * 1000)
assert sway > .0005, "the hanging cable does not swing in a place that trembles (%.2f mm)" % (sway * 1000)
far = rows(out, "FAR ")[0]
assert float(far[0]) > 19.9 and far[1:] == ["0", "0"], far
lines = {r[0]: r for r in rows(out, "LINE ")}
print("fitout_travel ok: two followed lines on a carrier that travels 20 m and trembles: fixed end %.3f mm, following end %.2f mm at whole "
      "frames and %.2f mm between, swing %.1f mm; a free cable hangs %.2f mm from where it hangs without the travel (and on average %.1f mm from "
      "where it was built, with or without); %s shapes, %s MB, %s s (the line made before the keys: %s shapes)"
      % (max(h[0] for h in held.values()) * 1000, max(h[1] for h in held.values()) * 1000, max(h[2] for h in held.values()) * 1000,
         held["late"][3] * 1000, drag * 1000, off * 1000, lines["late"][3], lines["late"][4], lines["late"][5], lines["early"][3]))
