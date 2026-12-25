# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Measure contact against a displaced object and at departures. Bake twice on the same figure."""
from _body_util import blender, values

probe = r'''
from operate import build, look, Plan, rim
# A scene material with the same name predates the figure.
old = bpy.data.materials.new("OP.cloth")
old.use_nodes = True
old.node_tree.nodes.new("ShaderNodeValue").name = "KEEP"
st = look.stand(detail=.4)
fig, m, ring, knob = st['fig'], st['motion'], st['things']['ring'], st['things']['knob']
sc = bpy.context.scene
print("PRESERVED", int("KEEP" in old.node_tree.nodes))
sc.frame_set(5, subframe=.5)
r = fig.check(m, [288, 600])['R']
print("LEAVING", r['steps'], r['gap'], sc.frame_current_final)
empty = fig.check(m, [320])['R']
print("NOHOLD", empty['steps'], int(empty['gap'] is None and empty['inside'] is None))
try:
    fig.check(m, [0, m.n + 1])
except IndexError:
    pass
else:
    raise AssertionError('bad sample index went unnoticed')
print("RESTORED", sc.frame_current_final, int(fig.parts['glove.R'].modifiers['round'].show_viewport))
ring.location.z = .4
# Let the old implementation run to show the false zero.
import inspect
maps = {st['rim']: ring, st['lever']: knob}
kw = dict(meshes=maps) if 'meshes' in inspect.signature(fig.check).parameters else {}
r = fig.check(m, [0], **kw)['R']
print("MOVED", r['gap'])
ring.location.z = 0
r = fig.check(m, [0, 480], **kw)['R']
print("SEATED", r['gap'], r['inside'])
p = Plan(fig.body, 120, steps=101, t0=-.25)
tg = rim('ring', look.RIM_C, look.RIM_AX, .175, .016, angle=.25*np.sin(2*np.pi*p.t))
p.hold('R', tg)
p.hold('L', tg)
normal = p.solve()
p.accel(np.tile([0., 0., -15.], (p.n, 1)))
fig.bake(p.solve(), fps=30, frames_before=12)
sc.frame_set(1)
fig.bake(normal, fps=30, frames_before=12)
sc.frame_set(1)
b = 'hand.R'
print('REBAKE', fig.frame_of(78), np.abs(np.array(fig.root.pose.bones[b].matrix) - normal.D[b][78] @ fig.rest[b]).max())
fig.bake(normal, fps=30, frames_before=12, every=16)
print('THIN', fig.readback())
fc = build._curves(fig.root).find('pose.bones["hand.R"].rotation_quaternion', index=1)
fc.keyframe_points[-1].co[1] += .5
fc.update()
print('FINAL', fig.readback())
# Which side of a closed mesh a point is on, where the nearest face cannot say it: a thin leaning post with
# flat ends, points in the plane of its upper end far beyond the rim, points in it, points beside it.
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ax = np.array([0., .1, .995]); ax /= np.linalg.norm(ax)
u = np.cross(ax, [1., 0., 0.]); u /= np.linalg.norm(u)
v = np.cross(ax, u)
c0, rad, h = np.array([.42, .43, .02]), .007, .24
ang = np.linspace(0, 2*np.pi, 16, endpoint=False)
V = [c0 + rad*(np.cos(a)*u + np.sin(a)*v) for a in ang] + [c0 + h*ax + rad*(np.cos(a)*u + np.sin(a)*v) for a in ang] + [c0, c0 + h*ax]
F = ([[k, (k+1) % 16, 16 + (k+1) % 16, 16 + k] for k in range(16)] + [[32, (k+1) % 16, k] for k in range(16)]
     + [[33, 16 + k, 16 + (k+1) % 16] for k in range(16)])
tree = BVHTree.FromPolygons([list(map(float, p)) for p in V], F)
rng = np.random.default_rng(3)
out_, in_ = [], []
for k in range(1500):
    a, rho = rng.uniform(0, 2*np.pi), rng.uniform(.012, .25)
    end = h if k % 2 else 0.
    out_.append(c0 + end*ax + rho*(np.cos(a)*u + np.sin(a)*v) + ax*rng.choice([0., 1e-7, -1e-7, 1e-4, -1e-4])*(1 if k % 2 else -1))
for k in range(300):
    a, rho = rng.uniform(0, 2*np.pi), rng.uniform(0, .005)
    in_.append(c0 + rng.uniform(.0005, h - .0005)*ax + rho*(np.cos(a)*u + np.sin(a)*v))
new, was = [0, 0], [0, 0]
for want, pts in ((1, out_), (-1, in_)):
    for p in pts:
        q = Vector(p)
        near, nrm, _, dist = tree.find_nearest(q)
        assert dist > 0
        w = want > 0
        was[0 if w else 1] += int(((q - near).dot(nrm) >= 0.0) != w)
        if hasattr(build, '_side'):
            new[0 if w else 1] += int((build._side(tree, q, near, nrm, dist) > 0) != w)
        else:
            new[0 if w else 1] += int(((q - near).dot(nrm) >= 0.0) != w)
print('SIDE', new[0], new[1], was[0], was[1], len(out_), len(in_))
'''
out = blender(probe)
for line in out.splitlines():
    if line.startswith(('PRESERVED', 'LEAVING', 'NOHOLD', 'RESTORED', 'MOVED', 'SEATED', 'REBAKE', 'THIN', 'FINAL', 'SIDE')):
        print(line)
n, gap, f = values(out, 'LEAVING')
assert n == 2 and gap < .001 and f == 5.5, (n, gap, f)
assert values(out, 'NOHOLD') == [0, 1]
assert values(out, 'RESTORED') == [5.5, 1]
assert values(out, 'MOVED')[0] > .2
assert max(values(out, 'SEATED')) < .001
assert values(out, 'PRESERVED') == [1]
f, error = values(out, 'REBAKE')
assert f == 1 and error < 2e-5
# every=16: the figure's own writer keeps exactly every 16th step, and what that costs is seen. With the data kit in
# the same tree the keys are written by channels.bake, which thins only as far as the lines between the kept keys
# stay within its tolerance of every step (channels.thin): asking for every 16th step then costs next to nothing.
from _body_util import tree  # noqa: E402
safe = (tree / 'kit' / 'channels.py').is_file() and 'def thin(' in (tree / 'kit' / 'channels.py').read_text()
assert (values(out, 'THIN')[0] < 1e-4) if safe else (values(out, 'THIN')[0] > .001), (safe, values(out, 'THIN'))
assert values(out, 'FINAL')[0] > .49
# no point beside the post is taken for one in it, and none in it for one beside it (the last two numbers of
# the line before the counts are what the nearest face's normal alone gets wrong)
side = values(out, 'SIDE')
assert side[0] == 0 and side[1] == 0, side
