# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The window of fine road follows the camera that was taken (course.window). course.mesh keys the window when
the ground is built; where a scene's motion is data, the ground's builder has an earlier motion than the one that
is taken, and nothing keyed the window again: the camera rode over the coarse twin wherever the two differ.

The subject: a towpath along a canal, 150 m, made fine for a walk from 10 m to 60 m. The walk that is taken
starts slower and ends 30 m further on. Checked in Blender (CPU, no render): with the first keys the pieces shown
are not those near the final camera; after `course.window` they are, at every frame looked at, for the fine piece
and its twin; calling it twice leaves one curve of each kind on a piece; the count of frames over road that was
not made fine is the one the pieces' spans give, and a path that lies wholly beyond the fine stretch shows the
usual grid everywhere and says so.

    python3 course_window.py TREE
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import blend, root, tree  # noqa: E402

PROG = r'''
import sys
args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import bpy
import numpy as np
import course

spec = {"seed": 5, "width": 2.0, "route": [{"straight": 150}], "ground": {"hills": 3, "far": 40},
        "sides": {"left": [{"verge": 1.0}], "right": [{"verge": 1.0}, {"bank": 1.2, "rise": 0.5}]}}
C = course.Course(spec)
first = [[1, 10.0], [48, 60.0]]                                  # the walk the ground's builder had
objs = course.mesh(C, far=40, piece=25, near=10, detail=dict(path=first, ahead=20, behind=5, grid=0.05))
near = [o for o in objs if o.get('window') == 'near']
far = {o.name: o for o in objs if o.get('window') == 'far'}
assert len(near) >= 2 and len(far) == len(near) and all(o.name + '_far' in far for o in near), (len(near), len(far))
sc = bpy.context.scene
LOOK = (1, 12, 25, 40, 48)


def cam(path, f):
    return float(np.interp(f, [q[0] for q in path], [q[1] for q in path]))


def close(path, f, o):
    return cam(path, f) + 20 > o['span'][0] and cam(path, f) - 5 < o['span'][1]


def fits(path):
    """At each frame looked at: is every fine piece rendered exactly when the camera of this path is near it, and its twin otherwise?"""
    out = []
    for f in LOOK:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        out.append(all((o.evaluated_get(dg).hide_render, far[o.name + '_far'].evaluated_get(dg).hide_render) == (not close(path, f, o), close(path, f, o))
                       for o in near))
    return out


assert all(fits(first)), fits(first)
final = [[1, 10.0], [20, 22.0], [48, 90.0]]                      # the walk that was taken: slower at first, 30 m further at the end
before = fits(final)
assert not all(before), 'the first keys already fit the final walk: this proves nothing'
res = course.window(bpy.data.objects, dict(path=final, ahead=20, behind=5))
after = fits(final)
assert all(after), after
expect = sum(1 for f in range(1, 49) if not any(close(final, f, o) for o in near))
assert res == dict(keyed=2 * len(near), frames=48, coarse=expect), (res, expect)
again = course.window(objs, dict(path=final, ahead=20, behind=5))
assert again == res and all(fits(final))
for o in near + list(far.values()):
    paths = sorted(fc.data_path for fc in course._curves(o))
    assert paths == ['hide_render', 'hide_viewport'], (o.name, paths)
beyond = [[1, 140.0], [48, 149.0]]                               # a walk wholly beyond what was made fine
res2 = course.window(objs, dict(path=beyond, ahead=20, behind=5))
assert res2['coarse'] == 48 and all(fits(beyond)), res2
sc.frame_set(24)
dg = bpy.context.evaluated_depsgraph_get()
assert all(o.evaluated_get(dg).hide_render for o in near) and not any(o.evaluated_get(dg).hide_render for o in far.values())
print('SAID %d fine pieces and their twins: with the builder\'s keys the pieces rendered fit the final walk at %d of %d frames looked at, after '
      'course.window at all of them; %d of 48 frames lie over road that was not made fine, as the spans say; a second call leaves one curve of each '
      'kind; a walk beyond the fine stretch shows the usual grid in all 48 frames' % (len(near), sum(before), len(LOOK), res['coarse']))
'''

prog = root / 'course_window_prog.py'
prog.write_text(PROG)
out = blend(str(prog), tree / 'kit')
said = [ln[5:] for ln in out.split('\n') if ln.startswith('SAID ')]
assert said and 'COURSE window:' in out, out[-1500:]
print('course window: ' + said[0])
print('PASS')
