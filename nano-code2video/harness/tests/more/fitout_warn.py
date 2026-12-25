# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""fitout.parts says so when it could not do what was asked, and does it where it can: fasten() on a sheet that
stands up finds its face (and prints FITOUT WARNING naming `face` when it puts nothing on a panel); a line led
straight through a thing it was to avoid goes round it, also round an outside corner between two clips, and where
it cannot (it starts inside) prints FITOUT WARNING. From the review of 06a95c6 (reviewer: fable), with the cases
of the repair added."""
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from _fitout_util import blender, rows  # noqa: E402

BODY = r'''
import io, contextlib
def said(f):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = f()
    return r, buf.getvalue()

def cube(name, size, at):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name, o.scale, o.location = name, size, at
    bpy.context.view_layer.update()
    return o

wallp = cube('wall_panel', (.004, .30, .20), (0, 0, .5))            # stands up: its faces look along its own X
r, out = said(lambda: parts.fasten(wallp, 'edge', size='M5', head='button', spacing=.07))
print('FASTEN default', r['fit_count'], int('FITOUT WARNING' in out), int('face' in out))
r, out = said(lambda: parts.fasten(wallp, 'edge', size='M5', head='button', spacing=.07, face='+X'))
print('FASTEN facex', r['fit_count'], int('FITOUT WARNING' in out), 0)
cube('wall', (.04, 1, 1), (2.022, 0, .5))                            # a wall that touches the +X face of a second standing panel
wp2 = cube('wall_panel2', (.004, .30, .20), (2.0, 0, .5))
r, out = said(lambda: parts.fasten(wp2, 'edge', size='M5', head='button', spacing=.07))
print('FASTEN walled', r['fit_count'], int('FITOUT WARNING' in out), int('face=-X' in out))
cube('wall3', (.04, 1, 1), (-2.026, 0, .5))                          # and one 4 mm behind the -X face of a third
wp3 = cube('wall_panel3', (.004, .30, .20), (-2.0, 0, .5))
r, out = said(lambda: parts.fasten(wp3, 'edge', size='M5', head='button', spacing=.07))
print('FASTEN gap', r['fit_count'], int('FITOUT WARNING' in out), int('face=+X' in out))
lid = cube('lid', (.30, .20, .004), (1, 0, .5))
r, out = said(lambda: parts.fasten(lid, 'corners'))
print('FASTEN lid', r['fit_count'], int('FITOUT WARNING' in out), 0)

def depth(ob, box):
    """How deep the line's centre goes into a box (m)."""
    P = np.array(json.loads(ob['fit_path']))
    Mi = np.array(box.matrix_world.inverted())
    Q = P @ Mi[:3, :3].T + Mi[:3, 3]
    ins = np.all(np.abs(Q) < .5, axis=1)
    if not ins.any():
        return 0.0
    return float(((.5 - np.abs(Q[ins])) * np.array(box.scale)).min(axis=1).max())

big = cube('big', (.3, .3, .3), (.5, 0, .4))
for name, z, slack in (('through', .4, .03), ('offcentre', .52, .03), ('under', .4, .25), ('beside', .75, .03)):
    c, out = said(lambda: parts.cable([(0, 0, z), (1, 0, z)], .006, slack=slack, avoid=[big], name=name))
    print('AVOID', name, depth(c, big), int('FITOUT WARNING' in out and 'inside' in out))
    print('LENGTH', name, c['fit_length'], int('led_round' in out))
block = cube('block', (1, 1, 1), (3, 0, .5))                         # two P-clips on the two faces of an outside corner
c, out = said(lambda: parts.cable([via('p', (3.5, .25, .5), (1, 0, 0)), via('p', (3.25, .5, .5), (0, 1, 0))], .006, avoid=[block], name='corner'))
print('AVOID', 'corner', depth(c, block), int('FITOUT WARNING' in out and 'inside' in out))
print('LENGTH', 'corner', c['fit_length'], int('led_round' in out))
c, out = said(lambda: parts.cable([(3, 0, .5), (3.2, 0, .5)], .006, avoid=[block], name='within'))   # no way round: it starts inside
print('AVOID', 'within', depth(c, block), int('FITOUT WARNING' in out and 'inside' in out))
slab = cube('slab', (.3, .3, .3), (6, 0, .15))                       # a thing on a floor: the way round does not go under the floor
c, out = said(lambda: parts.cable([(5.5, 0, .1), (6.5, 0, .1)], .006, avoid=[slab], floor=0.0, name='onfloor'))
print('AVOID', 'onfloor', depth(c, slab), int('FITOUT WARNING' in out and 'inside' in out))
print('LOWEST', np.array(json.loads(c['fit_path']))[:, 2].min())
print('LENGTH', 'onfloor', c['fit_length'], int('led_round' in out))
'''

out = blender(BODY)
got = {r[0]: (int(r[1]), int(r[2]), int(r[3])) for r in rows(out, "FASTEN ")}
n, warned, names_face = got["default"]
assert n > 0 or (warned and names_face), "fasten() put nothing on a standing panel and did not say so"
assert got["facex"][0] >= 8 and not got["facex"][1], "fasten(face='+X') on a standing panel: %s" % (got["facex"],)
assert got["lid"][0] == 4 and not got["lid"][1], "fasten() on a lying panel: %s" % (got["lid"],)
av = {r[0]: (float(r[1]), int(r[2])) for r in rows(out, "AVOID ")}
for name, (deep, warned) in av.items():
    assert deep <= .004 or warned, "the cable `%s` runs %.0f mm inside the thing it was to avoid and nothing was said" % (name, deep * 1000)
    assert not (deep == 0.0 and warned), "the cable `%s` is outside the thing and a warning was printed" % name
ln = {r[0]: (float(r[1]), int(r[2])) for r in rows(out, "LENGTH ")}
for name in ("through", "offcentre", "corner", "onfloor"):
    assert av[name][0] <= .001 and not av[name][1] and ln[name][1], "the line `%s` was not led round the thing: %s %s" % (name, av[name], ln[name])
assert ln["through"][0] < 1.25 and ln["corner"][0] < .75, "the way round is too long: %s" % (ln,)
assert not ln["under"][1] and not ln["beside"][1], "a line that was outside was led round: %s" % (ln,)
assert av["within"][0] > .004 and av["within"][1], "a line that starts inside a thing must say so: %s" % (av["within"],)
assert float(rows(out, "LOWEST ")[0][0]) > 0.0, "the way round a thing on the floor goes under the floor"
assert n > 0, "fasten() without `face` put nothing on a sheet that stands up"
assert got["gap"][0] >= 8 and got["gap"][2] == 1, "fasten() on a sheet with a wall behind its -X face must take +X: %s" % (got["gap"],)
assert got["walled"][0] >= 8 and got["walled"][2] == 1, "fasten() on a sheet that stands against a wall must take the face that shows: %s" % (got["walled"],)
print("fitout_warn ok: fasten %s; avoid %s; lengths %s" % (got, av, ln))
