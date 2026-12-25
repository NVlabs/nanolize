# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""fitout.parts, lines: a cable, hose, loom or pipe goes through its clips and never through their solids, keeps
its least bend radius, and stays above a floor; a line whose end follows an object reaches both ends at every frame;
the file saved with it moves the same when opened with scripts switched off, and holds no driver and no text."""
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _fitout_util import blender, rows, work  # noqa: E402

BODY = r'''
def check(ob, floor=None):
    """Depth of the line's centre inside the solids of its own clips (0: outside), its tightest bend against the
    least allowed, its lowest point against the floor."""
    P = np.array(json.loads(ob['fit_path']))
    r = ob['fit_d'] / 2
    deep = 0.0
    for c in json.loads(ob['fit_clips']):
        Mi = np.linalg.inv(np.array(c['M']))
        Q = P @ Mi[:3, :3].T + Mi[:3, 3]
        lo, hi = np.array(c['lo']), np.array(c['hi'])
        inside = np.all((Q > lo) & (Q < hi), axis=1)
        if inside.any():
            deep = max(deep, float(np.min(np.concatenate([Q[inside] - lo, hi - Q[inside]], 1), axis=1).max()))
    R = parts._circumradius(P)
    low = float(P[:, 2].min() - r - floor) if floor is not None else 0.0
    V = co(ob)
    print('LINE', ob.name, len(json.loads(ob['fit_clips'])), deep, float(R.min()), ob['fit_rmin'], ob['fit_bend'], low,
          float(np.linalg.norm(V - P[0], axis=1).min()), float(np.linalg.norm(V - P[-1], axis=1).min()), 3 * ob['fit_d'], ob['fit_tris'], ob['fit_length'])

import time
W = (0, -1, 0)
t0 = time.time()
check(parts.cable([(0, .1, .5), via('p', (.2, .1, .5), W), via('saddle', (.4, .1, .45), W), via('base', (.6, .1, .5), W), (.8, .1, .4)], .006,
                  ends=('connector', 'plug'), end_normals=(None, W), name='cable_wall'))
check(parts.cable([(0, 0, .2), via('base', (.3, .1, 0)), via('p', (.5, -.1, 0)), (.8, 0, 0)], .005, 'red', ends=('gland', 'eye'),
                  end_normals=((0, 0, -1), (0, 0, 1)), floor=0.0, name='cable_floor'), 0.0)
check(parts.hose([(0, -.1, .1), via('p', (.2, .1, .3), W), via('p', (.5, .1, .3), W), (.85, -.02, .3)], .012, 'braid', ends=('banjo', 'fitting'),
                 end_normals=((0, 0, 1), (-1, 0, 0)), name='hose_braid'))
check(parts.hose([(0, 0, .05), (.4, .1, .05)], .016, 'rubber', slack=.12, floor=0.0, end_normals=((1, 0, 0), (-1, 0, 0)), name='hose_slack'), 0.0)
check(parts.loom([(0, .1, .3), via('p', (.15, .1, .4), W), via('saddle', (.4, .1, .4), W), via('base', (.6, .1, .3), W), (.6, .1, .15)], wires=9,
                 ends=('connector', 'gland'), end_normals=((0, 0, 1), (0, 0, 1)), name='loom'))
check(parts.loom([(0, 0, .3), via('tie', (.2, 0, .319), (0, 0, 1), tube=.038), via('tie', (.4, 0, .319), (0, 0, 1), tube=.038), (.6, 0, .2)], wires=5,
                 wrap='spiral', ends=(None, 'shrink'), name='loom_tied'))
check(parts.cable([(0, 0, .3), (.3, 0, .1)], .0045, kind='curly', slack=.3, ends=('plug', 'boot'), end_normals=((0, -1, 0), None), name='curly'))
check(parts.hose([(0, 0, .1), via('saddle', (.2, 0, 0)), via('saddle', (.4, 0, 0)), (.6, 0, .1)], .013, 'corrugated', floor=0.0, name='conduit'), 0.0)
print('TIMES lines', time.time() - t0)
p = parts.pipe([(0, 0, .05), (0, .1, .05), via('p', (.2, .1, .3), W), (.4, .1, .3)], .008)
print('PIPE', p['fit_tris'], float(parts._circumradius(np.array(json.loads(p['fit_path']))).min()), p['fit_bend'] if 'fit_bend' in p else -1)

# ---- a strap reaches the things it is fixed to
bar = parts.buckle('cam', .05, at=(0, 0, .3))
s = parts.strap([((-.3, 0, 0), (0, 0, 1))], .05, ends=('bracket', bar), name='strap')
V = co(s)
print('STRAP', float(np.linalg.norm(V - np.array([-.3, 0, 0]), axis=1).min()), float(np.linalg.norm(V - np.array([0, 0, .3]), axis=1).min()), s['fit_tris'])

# ---- an end that follows a moving thing, baked
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 24
box = bpy.data.objects.new('mover', None)
sc.collection.objects.link(box)
for f, x, z, rot in ((1, .50, .30, 0.0), (12, .58, .38, .5), (24, .45, .25, -.4)):
    box.location, box.rotation_euler = (x, 0, z), (0, rot, 0)
    box.keyframe_insert('location', frame=f)
    box.keyframe_insert('rotation_euler', frame=f)
sc.frame_set(1)
t0 = time.time()
# (plugged in under the thing, which moves and tilts: the face it is plugged into goes with it; the loop is in the last span)
fl = parts.cable([(0, .1 - parts.clip_height('p', .006), .4), via('p', (.2, .1, .4), W), (.50, 0, .30)], .006, ends=('connector', 'plug'),
                 end_normals=((1, 0, 0), (0, 0, -1)), slack=(.03, .5), follow=box, frames=(1, 24), every=1, lag=1.5, name='follower')
print('TIMES follow', time.time() - t0)
info = json.loads(fl['fit_follow'])
print('FOLLOW', info['frames'][0], info['frames'][1], info['taut'], len(fl.data.shape_keys.key_blocks), fl['fit_tris'], info['bend'], fl['fit_bend'], fl['fit_rmin'])
# ---- a cable too short for where its thing goes says so (frames at which it is pulled straight)
short = parts.cable([(0, .3, .4), via('p', (.2, .3, .4), W), (.50, .2, .30)], .006, end_dir=(1, 0, 0), slack=.02, follow=box, frames=(1, 24), every=1,
                    name='short')
print('SHORT', json.loads(short['fit_follow'])['taut'])
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
'''

CHECK = r'''
import json
fl, box = bpy.data.objects['follower'], bpy.data.objects['mover']
info = json.loads(fl['fit_follow'])
P0 = np.array(json.loads(fl['fit_path']))[0]
sc = bpy.context.scene
drivers = sum(len(b.animation_data.drivers) for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.shape_keys, bpy.data.materials, bpy.data.node_groups)
              for b in coll if b.animation_data)
mods = sum(len(o.modifiers) for o in bpy.data.objects if o.name == 'follower')
print('FILE', bpy.app.autoexec_fail, int(bpy.context.preferences.filepaths.use_scripts_auto_execute), len(bpy.data.texts), drivers, mods,
      len(bpy.app.handlers.frame_change_pre) + len(bpy.app.handlers.frame_change_post))
prev = None
for f in range(1, 25):
    sc.frame_set(f)
    V = co(fl)
    end = np.array(box.matrix_world @ Vector(info['end']))
    move = 0.0 if prev is None else float(np.abs(V - prev).max())
    prev = V
    print('FRAME', f, float(np.linalg.norm(V - P0, axis=1).min()), float(np.linalg.norm(V - end, axis=1).min()), move, float(V[:, 2].min()))
'''

blend = work / "follow.blend"
out = body_out = blender(BODY, blend)
for name, clips, deep, rmin_seen, rmin, bend, low, d0, d1, reach, tris, length in rows(out, "LINE "):
    assert float(deep) <= 5e-4, "%s runs %.2f mm deep inside one of its %s clips" % (name, float(deep) * 1000, clips)
    assert float(rmin_seen) >= .97 * float(rmin), "%s bends to %.1f mm, its least radius is %.1f mm" % (name, float(rmin_seen) * 1000, float(rmin) * 1000)
    assert abs(float(bend) - float(rmin_seen)) < 1e-3 or float(bend) >= 1e5, (name, bend, rmin_seen)
    assert float(low) >= -1e-4, "%s is %.2f mm under its floor" % (name, -float(low) * 1000)
    assert float(d0) <= float(reach) + .03 and float(d1) <= float(reach) + .03, "%s does not reach its ends (%s, %s)" % (name, d0, d1)
    assert 0 < int(tris) <= 60000 * max(1.0, float(length)), "%s costs %s triangles for %s m" % (name, tris, length)
assert len(rows(out, "LINE ")) == 8
ptris, pr, _ = rows(out, "PIPE ")[0]
assert 0 < int(ptris) < 12000 and float(pr) > .008, (ptris, pr)
a, b, stris = rows(out, "STRAP ")[0]
assert float(a) < .02 and float(b) < .05 and 0 < int(stris) < 20000, (a, b, stris)
fw = rows(out, "FOLLOW ")[0]
f0, f1, taut, keys, tris = map(int, fw[:5])
assert (f0, f1, taut) == (1, 24, 0) and keys == 25, (f0, f1, taut, keys)
bend, rest_bend, rmin = map(float, fw[5:8])
assert rest_bend >= .97 * rmin, "the followed cable bends to %.1f mm at rest, its least radius is %.1f mm" % (rest_bend * 1000, rmin * 1000)
assert bend >= .97 * rmin, "the followed cable bends to %.1f mm at some frame, its least radius is %.1f mm" % (bend * 1000, rmin * 1000)
assert int(rows(out, "SHORT ")[0][0]) > 0, "a cable pulled straight by the thing it follows is not reported"

out = blender(CHECK, src=blend)
fail, auto, texts, drivers, mods, handlers = rows(out, "FILE ")[0]
assert (auto, texts, drivers, mods) == ("0", "0", "0", "0"), "the saved file leans on scripts: %s" % rows(out, "FILE ")[0]
fr = rows(out, "FRAME ")
assert len(fr) == 24
moved = 0.0
for f, d0, d1, move, low in fr:
    assert float(d0) < .02, "frame %s: the fixed end is %.1f mm from its place" % (f, float(d0) * 1000)
    assert float(d1) < .02, "frame %s: the following end is %.1f mm from the thing it follows" % (f, float(d1) * 1000)
    moved = max(moved, float(move))
assert moved > .003, "the followed line does not move in the saved file (%.2f mm)" % (moved * 1000)
times = {k: float(v) for k, v in rows(body_out, "TIMES ")}
print("fitout_lines ok: 8 lines (%.1f s), a pipe, a strap, 24 followed frames (%.1f s, tightest bend %.1f mm of %.1f allowed); largest step %.1f mm"
      % (times["lines"], times["follow"], bend * 1000, rmin * 1000, moved * 1000))
