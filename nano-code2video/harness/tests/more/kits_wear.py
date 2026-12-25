# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Materials and age for a place that is used (kit/fitout/wear.py). In Blender, on a CPU; the only renders are the
few pixels with which too_big() asks Cycles whether a material fits.

A material, an effect of age or a pane is a node tree that a scene's code builds and the farm renders with Python
off, so what can be checked without a picture is checked here:

  the same call gives the same tree: every kind of material, age(), a pane, and the meshes of the repairs have the
      same digest for the same seed and another one for another seed;
  amount 0 is none of it: every effect called with 0 leaves the material's tree as it was, and age(years=0) too;
  every effect comes out alone: with all of them on a material, taking one out leaves the others where they
      were, and putting it back gives the tree there was (the order of calls does not matter); taking all out
      gives the tree of the material before anything was done;
  where something is handled there is no dust, whichever of touch() and dust() was called first;
  nothing comes from outside: no image, no library, no text block and no script node in the file, and the
      module opens no file;
  no surface returns more light than falls on it: no emission, no shader added to another, no background; the
      colour that reaches every Principled BSDF passes a clamp; every colour typed into a shader is at most 1;
  thrift (a plain surface for every ray but the camera's) goes in once, age goes under it, it comes out and
      the material is as it was, and the kit's other tools still find the real surface;
  the saved file needs no Python: opened with scripts off and without the module, it has the same trees (count
      of nodes and links by material), no driver, and every group node has its group; with the module, the same
      digests as when it was saved.

  a material that is too big for Cycles is named by too_big(), one that fits is not, and every kind of material
      with age() and three kinds of use on it fits: this test fails when one of them would render black;
  a material that other things carry too shows an effect only on the objects of the call (a gate on the
      effect's Mask), a second call for the others keeps the first, a call for all of them needs no gate;
  a call that places something is refused with a sentence when its objects do not move as one;
  what is lit is not aged, type on a plate takes dust and no chips, and the glass in front of a read-out
      takes the layer for glass and gives its own surface back when the layer is removed.

What the pictures must show (the look of each material, whether age looks sprayed on, the streak of a wiped
pane) is not tested here: see kit/fitout/CARD_wear.md for the renders."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

SRC = (tree / 'kit' / 'fitout' / 'wear.py').read_text()
for word in ('images.load', 'libraries.load', 'urllib', 'subprocess', 'requests', 'open('):
    assert word not in SRC, ('the module reads nothing from outside', word)
assert not re.search(r'\b(car|cars|rally|co-driver|windscreen|windshield)\b', SRC, re.I), 'the module names no film'

COMMON = r'''
import bpy, sys, json, hashlib
a = sys.argv[sys.argv.index('--') + 1:]


def count(mat):
    """Nodes and links of a material's tree and of every group in it."""
    seen, n, l = set(), 0, 0
    todo = [mat.node_tree]
    while todo:
        nt = todo.pop()
        if nt is None or nt.name in seen:
            continue
        seen.add(nt.name)
        n, l = n + len(nt.nodes), l + len(nt.links)
        todo += [x.node_tree for x in nt.nodes if x.type == 'GROUP']
    return [n, l]


def drivers():
    blocks = list(bpy.data.materials) + list(bpy.data.node_groups) + list(bpy.data.objects) + list(bpy.data.meshes) + \
        [m.node_tree for m in bpy.data.materials if m.node_tree]
    return sum(len(b.animation_data.drivers) for b in blocks if b.animation_data)
'''

MAKE = root / 'wear_make.py'
MAKE.write_text(COMMON + r'''
sys.path.insert(0, a[0])
from fitout import wear
bpy.ops.wm.read_factory_settings(use_empty=True)
wear.CHECK = False      # hundreds of calls here: the asking of Cycles at a call is tested in kits_wear_controls
out = {}
sig = wear.signature


def box(name, loc, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, (.3, .2, .1)
    o.data.materials.append(mat)
    return o


# ---- the same call, the same tree
same, other = [], []
for kind in wear.kinds():
    x, y, z = (wear.material(kind, '%s_%d' % (kind, k), seed=s) for k, s in enumerate((3, 3, 4)))
    same.append(sig(x) == sig(y))
    other.append(sig(x) != sig(z))
out['kinds'] = dict(n=len(wear.kinds()), same=all(same), other=all(other), names=wear.kinds())
variants = [('carbon', dict(finish='dry')), ('anodised', dict(finish='machined', color='blue')), ('steel', dict(finish='heat')),
            ('rubber', dict(state='cracked')), ('nylon', dict(mapping='uv', uv_m=.2, direction_deg=30)),
            ('glassfibre', dict(layers=3))]
out['variants'] = all(sig(wear.material(k, **o)) == sig(wear.material(k, **o)) != sig(wear.material(k)) for k, o in variants)
# thrift: a plain answer for every ray but the camera's; in, in again, and out
m = wear.material('powdercoat', 'thrifty', seed=1)
s0 = sig(m)
has = lambda mat: sorted(n.name for n in mat.node_tree.nodes if n.name.startswith('WEAR_thrift'))
t = dict(before=has(m), first=wear.craft.principled(m).name, direct=m.node_tree.nodes['Material Output'].inputs['Surface'].links[0].from_node.type)
wear.thrift(m)
s1 = sig(m)
t.update(on=has(m), differs=s1 != s0)
wear.thrift(m)
t.update(once=has(m), same=sig(m) == s1, n=len(m.node_tree.nodes))
wear.dust(m, .4)
t['aged_under_it'] = [d['effect'] for d in wear.layers(m)] == ['dust'] and m.node_tree.nodes['Material Output'].inputs['Surface'].links[0].from_node.name == 'WEAR_thrift'
wear.remove(m)
wear.thrift(m, False)
t.update(off=has(m), back=sig(m) == s0)
foreign = bpy.data.materials.new('foreign_paint')
foreign.use_nodes = True
f0 = sig(foreign)
wear.edges(foreign, .5)
wear.thrift(foreign)
t.update(foreign=has(foreign), still_first=wear.craft.principled(foreign).name)
wear.thrift(foreign, False)
wear.remove(foreign)
t['foreign_back'] = sig(foreign) == f0
out['thrift'] = t
hint = bpy.data.materials.new('PN_0a1b2c')
hint.use_nodes = True
hint['pn_of'] = 'cover'
own = bpy.data.materials.new('thing')
own.use_nodes = True
own['wear_class'] = 'leather'
out['hints'] = [wear.kind_of(hint)['cls'], len(wear.dust(hint, .5)), wear.kind_of(own)['cls']]
try:
    wear.material('steel', finish='bare', colour_typo=1)
    out['unknown_option'] = False
except ValueError:
    out['unknown_option'] = True
# a zone corrects an effect by place, is held at the effect's own range, and goes when the effect goes
zb = box('zoned', (3, 3, 0), wear.material('powdercoat', 'zoned_m'))
zm = zb.material_slots[0].material


def held(mat):
    g = [n for n in mat.node_tree.nodes if n.name.startswith('WEAR:edges')][0].node_tree
    return len([n for n in g.nodes if n.type == 'MATH' and n.operation == 'MULTIPLY' and n.use_clamp])


z0 = sig(zm)
wear.edges([zb], .5)
z1, h1 = sig(zm), held(zm)
wear.edges([zb], .5, zones=[([(3, 3, 0)], 2.0)])
z2, h2 = sig(zm), held(zm)
wear.remove([zb])
out['zones'] = dict(changes=z2 != z1, held=h2 - h1, back=sig(zm) == z0)
# more effects on one material than were ever rendered together: said, not hidden
many = box('many', (4, 4, 0), wear.material('abs', 'many_m'))
wear.age([many], 10)
for k in range(13):
    wear.touch([many], [((4, 4, .05), .03)], 'hand', .5, seed=k)
out['many'] = [len(wear.layers(many.material_slots[0].material)), wear._MOST]
wear.remove([many])

# ---- one material on two things: an effect is for the objects of its call
sm = wear.material('powdercoat', 'shared_m')
s1, s2 = box('sh1', (7, 5, 0), sm), box('sh2', (8, 5, 0), sm)
n1 = wear.edges([s1], .5)
keys = [k for k in s1.keys() if k.startswith('wear_')]
gates = [n for n in sm.node_tree.nodes if n.name.startswith('WEAR_only')]
first = dict(keys=len(keys), other=len([k for k in s2.keys() if k.startswith('wear_')]), gates=len(gates),
             fed=n1[0].inputs['Mask'].is_linked, name=bool(gates and keys) and gates[0].attribute_name == keys[0])
wear.edges([s2], .3)
two = len(wear.layers(sm))
wear.edges([s1, s2], .4)
both = [len(wear.layers(sm)), len([n for n in sm.node_tree.nodes if n.name.startswith('WEAR_only')])]
wear.remove(sm)
out['shared'] = dict(first=first, two=two, both=both, clean=len([n for n in sm.node_tree.nodes if n.name.startswith('WEAR')]))

# ---- things that do not move as one: a call that places something is refused
dm = wear.material('abs', 'moving_m')
d1, d2 = box('mv1', (9, 5, 0), dm), box('mv2', (10, 5, 0), dm)
d1.keyframe_insert('location', frame=1)
try:
    wear.touch([d1, d2], [((9, 5, .05), .03)], 'hand', .5)
    refused = ''
except ValueError as e:
    refused = str(e)
out['refused'] = dict(said='do not move together' in refused and 'mv1' in refused and 'mv2' in refused,
                      world=len(wear.touch([d1, d2], [((9, 5, .05), .03)], 'hand', .5, space='world')),
                      unplaced=len(wear.edges([d1, d2], .4)), each=len(wear.touch([d1], [((9, 5, .05), .03)], 'hand', .5)))
wear.remove([d1, d2])

# ---- what is lit, type on a plate, the glass in front of a read-out
lit = bpy.data.materials.new('lit_m')
lit.use_nodes = True
wear.craft.principled(lit).inputs['Emission Color'].default_value = (.1, .9, .3, 1.0)
wear.craft.principled(lit).inputs['Emission Strength'].default_value = 2.0
page, ink, cov = (bpy.data.materials.new('PN_' + k) for k in ('page', 'ink', 'cover'))
for m, k in ((page, 'page'), (ink, 'ink'), (cov, 'cover')):
    m.use_nodes = True
    m['pn_of'] = k
cov.node_tree.nodes.clear()
c_out, c_own = cov.node_tree.nodes.new('ShaderNodeOutputMaterial'), cov.node_tree.nodes.new('ShaderNodeBsdfTransparent')
cov.node_tree.links.new(c_own.outputs[0], c_out.inputs['Surface'])
four = [box('lit%d' % i, (11 + i, 5, 0), m) for i, m in enumerate((lit, page, ink, cov))]
wear.age(four, 10)
out['lit'] = dict(cls=[wear.kind_of(m)['cls'] for m in (lit, page, ink, cov)],
                  layers=[[d['effect'] for d in wear.layers(m)] for m in (lit, page, ink, cov)])
wear.remove(four)
out['lit']['back'] = c_out.inputs['Surface'].links[0].from_node == c_own and not wear.layers(cov)
page2 = bpy.data.materials.new('PN_page2')              # a picture that its package calls 'clear' to have it left alone
page2.use_nodes = True
page2['pn_of'], page2['wear_class'] = 'page', 'clear'
p2 = box('lit4', (15, 5, 0), page2)
wear.age([p2], 10)
wear.on_clear([p2], .8)
out['lit']['called_clear'] = [wear.kind_of(page2)['cls'], [d['effect'] for d in wear.layers(page2)]]
for o in four + [p2]:                                   # they go again: below, nothing in the file may emit
    bpy.data.objects.remove(o)
for m in (lit, page, ink, cov, page2):
    bpy.data.materials.remove(m)
mg = wear._marks_group()
out['marks'] = dict(tilt='Tilt' in [it.name for it in mg.interface.items_tree], grid=not any(n.type == 'TEX_VORONOI' for n in mg.nodes))

# ---- six things of six classes, and every effect
KINDS = ('powdercoat', 'anodised', 'flock', 'abs', 'rubber', 'nylon')


def things(tag, x):
    return [box('%s_%s' % (tag, k), (x, i * .5, 0), wear.material(k, '%s_%s' % (tag, k), seed=2)) for i, k in enumerate(KINDS)]


objs = things('A', 0.0)
mats = [o.material_slots[0].material for o in objs]
before = [sig(m) for m in mats]
EFFECTS = dict(
    fade=lambda am, o=objs: wear.fade(o, am, seed=1),
    scratches=lambda am, o=objs: wear.scratches(o, am, seed=2),
    edges=lambda am, o=objs: wear.edges(o, am, seed=3),
    grime=lambda am, o=objs: wear.grime(o, am, seed=4, floor=-.05),
    runs=lambda am, o=objs: wear.runs(o, am, seed=5),
    dust=lambda am, o=objs: wear.dust(o, am, seed=6),
    touch=lambda am, o=objs: wear.touch(o, [((0, 0, .05), .06), ((0, 1.0, .05), (0, 1.5, .05), .04)], 'hand', am, seed=7),
    swing=lambda am, o=objs: wear.swing(o, (0, .5, .05), .08, 10.0, 100.0, amount=am, seed=8),
    heat=lambda am, o=objs: wear.heat(o, [((-.1, 0, .05), (.1, 0, .05))], amount=am, seed=9),
    mould_line=lambda am, o=objs: wear.mould_line(o, (0, 0, 0), (1, 0, 0), amount=am, seed=10),
    sink=lambda am, o=objs: wear.sink(o, [(0, .5, .05)], amount=am, seed=11),
    scribe=lambda am, o=objs: wear.scribe(o, (-.1, 1.0, .05), (.1, 1.0, .05), amount=am, seed=12),
    residue=lambda am, o=objs: wear.residue(o, (0, 1.5, .05), (.08, .05, .01), amount=am, seed=13))
zero = {}
for name, fn in EFFECTS.items():
    got = fn(0.0)
    zero[name] = (not got) and [sig(m) for m in mats] == before
out['zero'] = zero
out['zero_age'] = (wear.age(objs, years=0.0) is not None) and [sig(m) for m in mats] == before
alone = {}
for name, fn in EFFECTS.items():
    made = fn(.5)
    changed = sum(1 for m, b in zip(mats, before) if sig(m) != b)
    took = wear.remove(objs, name)
    alone[name] = dict(made=len(made), changed=changed, took=took, back=[sig(m) for m in mats] == before)
out['alone'] = alone

# ---- all of them at once; each out and in again
for name, fn in EFFECTS.items():
    fn(.5)
full = [sig(m) for m in mats]
order = [[d['effect'] for d in wear.layers(m)] for m in mats]
out['order'] = order[0]
out['order_same'] = all(o == sorted(o, key=lambda e: wear._RANK[e]) for o in order)
each = {}
for name, fn in EFFECTS.items():
    wear.remove(objs, name)
    gone = all(name not in [d['effect'] for d in wear.layers(m)] for m in mats)
    rest = all(len(wear.layers(m)) == len(o) - o.count(name) for m, o in zip(mats, order))
    differs = sum(1 for m, f in zip(mats, full) if sig(m) != f)
    fn(.5)
    each[name] = dict(gone=gone, rest=rest, differs=differs, back=[sig(m) for m in mats] == full)
out['each'] = each
EFFECTS['dust'](.5)                                    # a second call replaces the first: still one layer of dust
out['once'] = [sig(m) for m in mats] == full
out['removed_all'] = wear.remove(objs)
out['clean'] = [sig(m) for m in mats] == before and all(not wear.layers(m) for m in mats)

# ---- age in one line: the same for the same seed, the order of calls does not matter, hands keep dust off
B1 = things('B', 2.0)
spot = [((2.0, 0, .05), .06)]
ms = lambda objs: [sig(o.material_slots[0].material) for o in objs]
used = wear.age(B1, years=6, care='working', seed=5, floor=-.05)
wear.touch(B1, spot, 'hand', .6, seed=1)
first = ms(B1)
wear.remove(B1)
wear.touch(B1, spot, 'hand', .6, seed=1)                # the other way round
wear.age(B1, years=6, care='working', seed=5, floor=-.05)
second = ms(B1)
wear.age(B1, years=6, care='working', seed=6, floor=-.05)
third = ms(B1)
wear.age(B1, years=6, care='working', seed=5, floor=-.05)
out['age'] = dict(used={k: round(v, 3) for k, v in used.items()}, order_free=first == second, other_seed=third != first,
                  again=ms(B1) == first, layers=[d['effect'] for d in wear.layers(B1[0].material_slots[0].material)])
m0 = B1[0].material_slots[0].material
dn = m0.node_tree.nodes['WEAR:dust']
out['clear_linked'] = dn.inputs['Clear'].is_linked and dn.inputs['Clear'].links[0].from_socket.name == 'Handled'
wear.remove(B1, 'touch')
out['clear_unlinked'] = not m0.node_tree.nodes['WEAR:dust'].inputs['Clear'].is_linked
cares = {c: wear.age(things('E' + c, 4.0), years=10, care=c) for c in ('kept', 'working', 'neglected', 'abused')}
out['cares'] = dict(dial=all(0.0 <= v <= 1.0 for u in cares.values() for v in u.values()),
                    kept_cleaner=cares['kept']['dust'] < cares['working']['dust'] < cares['neglected']['dust'],
                    abused_harder=cares['abused']['scratches'] > cares['working']['scratches'] > cares['kept']['scratches'])
grow = [wear.age(things('F%d' % y, 6.0), years=y)['edges'] for y in (1, 5, 20)]
out['grows'] = grow[0] < grow[1] < grow[2]

# ---- a pane
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 3, 1), rotation=(1.5708, 0, 0))
thin = bpy.context.object
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(2, 3, 1))
solid = bpy.context.object
solid.scale = (1.0, .006, .6)
kw = dict(age=.7, inside=(0, 0, 1), sweeps=[dict(pivot=(0, 3, .4), reach=(.1, .7))], tint_band=.1, cracks=[[(-.2, 3, .8), (0, 3, 1.1)]])
g1, g2, g3 = wear.clear(thin, 'glass', seed=1, **kw), wear.clear(thin, 'glass', seed=1, **kw), wear.clear(thin, 'glass', seed=2, **kw)
p1 = wear.clear(solid, 'plastic', age=.5, seed=1, frit=.02)
new = wear.clear(None, 'glass', age=0.0)
names = lambda m: sorted(n.name for n in m.node_tree.nodes if n.name.startswith('WEAR_IN_'))
out['pane'] = dict(same=sig(g1) == sig(g2), other=sig(g1) != sig(g3), on_pane=thin.material_slots[0].material == g3,
                   inputs=[names(m) for m in (g1, p1, new)], cls=wear.kind_of(p1)['cls'],
                   aged_differs=sig(new) != sig(wear.clear(None, 'glass', age=.5)),
                   skipped_by_age=not wear.dust([thin, solid], .5))
kw2 = dict(kw, sweeps=[dict(pivot=(0, 3, .4), reach=(.1, .7), angles=(10, 100))])
gm = wear.clear(thin, 'glass', seed=1, mist=.5, **kw2)
ws = wear.wet_state(thin, 1.0, frame=1)
out['pane2'] = dict(mist=sig(gm) != sig(g1), wet=[m.name for m in ws] == [gm.name] and gm.node_tree.nodes['WEAR_IN_wet'].inputs[0].default_value == 1.0,
                    keyed=gm.node_tree.animation_data is not None and gm.node_tree.animation_data.action is not None)
wear.wet_state(thin, 0.0, frame=1)          # the key holds what the file is saved with

# ---- repairs: small meshes, the same for the same seed
def shape(o):
    return hashlib.sha256(repr([tuple(round(c, 6) for c in v.co) for v in o.data.vertices]).encode()).hexdigest()[:16]


rep = {}
onto = [objs[0]]
for name, fn in (('tape', lambda s: wear.tape((-.1, 0, .0501), (.1, .02, .0501), onto=onto, kind='cloth', seed=s)),
                 ('tape_wrap', lambda s: wear.tape_wrap((0, 0, .5), (0, 0, 1), .02, kind='electrical', seed=s)),
                 ('witness', lambda s: wear.witness((0, .5, .0501), (1, 0, 0), onto=onto, seed=s)),
                 ('sealant', lambda s: wear.sealant([(-.1, 1.0, .05), (0, 1.02, .05), (.1, 1.0, .05)], onto=onto, seed=s)),
                 ('tie', lambda s: wear.tie((0, 0, .7), (0, 0, 1), .01, seed=s))):
    x, y, z = fn(1), fn(1), fn(2)
    rep[name] = dict(verts=len(x.data.vertices), same=shape(x) == shape(y), other=shape(x) != shape(z),
                     material=bool(x.material_slots and x.material_slots[0].material))
out['repairs'] = rep
panels = things('G', 8.0)
wear.age(panels, years=12)
wear.newer(panels[:1], keep=.1, seed=1)
lay = lambda o: {d['effect']: round(d['amount'], 3) for d in wear.layers(o.material_slots[0].material)}
out['newer'] = dict(new=lay(panels[0]), old=lay(panels[1]), own_material=panels[0].material_slots[0].material.users == 1)
screws = things('H', 10.0)
for o in screws:
    o.material_slots[0].material = screws[1].material_slots[0].material
changed = wear.mismatch(screws, share=.5, seed=2)
out['mismatch'] = dict(changed=len(changed), kinds=len({o.material_slots[0].material.name for o in screws}))

# ---- nothing from outside, nothing that adds light
BAD = {'EMISSION', 'ADD_SHADER', 'BACKGROUND', 'TEX_IMAGE', 'TEX_ENVIRONMENT', 'SCRIPT', 'TEX_IES', 'ATTRIBUTE'}
SHADERS = {'BSDF_PRINCIPLED', 'BSDF_DIFFUSE', 'BSDF_GLOSSY', 'BSDF_TRANSPARENT', 'BSDF_TRANSLUCENT', 'BSDF_HAIR', 'BSDF_SHEEN'}
bad, bright, unclamped, emits = [], [], [], []
trees = {m.node_tree.name + '@' + m.name: m.node_tree for m in bpy.data.materials if m.node_tree}
trees.update({g.name: g for g in bpy.data.node_groups})
for name, nt in trees.items():
    for n in nt.nodes:
        if n.type in BAD:
            bad.append((name, n.type))
        if n.type not in SHADERS:
            continue
        for s in n.inputs:
            if s.type == 'RGBA' and not s.is_linked and 'Emission' not in s.name and max(s.default_value[:3]) > 1.0:
                bright.append((name, n.name, s.name))
        if n.type == 'BSDF_PRINCIPLED':
            e = n.inputs['Emission Strength']
            if e.is_linked or e.default_value != 0.0:
                emits.append((name, n.name))
            c = n.inputs['Base Color']
            if c.is_linked:
                src = c.links[0].from_node
                ok = (src.type == 'MIX' and src.clamp_result) or (src.type == 'GROUP' and src.name.startswith('WEAR:'))
                if not ok:
                    unclamped.append((name, n.name, src.type))
out['light'] = dict(trees=len(trees), bad=bad, bright=bright, unclamped=unclamped, emits=emits)
# inside every effect the colour that leaves passes a clamp as well
loose = []
for g in bpy.data.node_groups:
    go = [n for n in g.nodes if n.type == 'GROUP_OUTPUT']
    if go and 'Base Color' in go[0].inputs and 'Amount' in [s.name for s in g.interface.items_tree]:
        s = go[0].inputs['Base Color']
        if not (s.is_linked and s.links[0].from_node.type == 'MIX' and s.links[0].from_node.clamp_result):
            loose.append(g.name)
out['light']['loose'] = loose
out['outside'] = dict(images=len(bpy.data.images), libraries=len(bpy.data.libraries), texts=len(bpy.data.texts), drivers=drivers())

# ---- save; what the file must still hold when it is opened without the module
wear.age(objs, years=8, seed=3)
wear.touch(objs, spot, 'hand', .5)
out['saved'] = {m.name: dict(count=count(m), sig=sig(m), layers=[d['effect'] for d in wear.layers(m)])
                for m in bpy.data.materials if m.users and m.node_tree}
bpy.ops.wm.save_as_mainfile(filepath=a[1])
json.dump(out, open(a[2], 'w'))
print('WEAR MADE')
''')


FIT = root / 'wear_fit.py'
FIT.write_text(COMMON + r"""
sys.path.insert(0, a[0])
from fitout import wear

out = {}
out['black'] = wear.too_big()                           # the materials of the saved file, as a build would ask
wear.CHECK = False                                      # what follows asks once for all of them


def box(name, loc, mat):
    bpy.ops.mesh.primitive_cube_add(size=.1, location=loc)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    return o


# ---- a material that does not fit into Cycles is named; one that fits is not; every kind with age and use fits
big = bpy.data.materials.new('too_big_m')
big.use_nodes = True
Bb, tot = wear._B(big.node_tree), 0.0
tex = [Bb.noise(Bb.geo().outputs['Position'], 2.0 + k, 0.0) for k in range(300)]
for t in tex:
    tot = Bb.add(tot, t)
for t in tex:
    tot = Bb.add(tot, Bb.mul(tot, t))
Bb.put(wear.craft.principled(big).inputs['Roughness'], tot)
fits = wear.material('abs', 'fits_m')
fb = box('fits', (6, 5, 0), fits)
wear.age([fb], 10)
wear.touch([fb], [((6, 5, .05), .03)], 'hand', .5)
out['too_big'] = wear.too_big([big, fits])
used = []
for k in wear.kinds():
    if k in ('glass', 'clearplastic'):
        continue
    ub = box('used_' + k, (20, 5, 0), wear.material(k, 'used_' + k))
    wear.age([ub], 10)
    for how, at in (('hand', (20.02, 5, .05)), ('tool', (19.97, 5.02, .05)), ('foot', (20, 4.97, .05))):
        wear.touch([ub], [(at, .03)], how, .5)
    used.append(ub)
out['every_kind_used'] = wear.too_big([o.material_slots[0].material for o in used])
out['too_big_left'] = [x.name for x in list(bpy.data.scenes) + list(bpy.data.materials) + list(bpy.data.worlds) + list(bpy.data.meshes)
                       if x.name.startswith('WEAR_check')]
for o in used + [fb]:
    m = o.material_slots[0].material
    wear.remove([o])
    bpy.data.objects.remove(o)
    bpy.data.materials.remove(m)
bpy.data.materials.remove(big)

json.dump(out, open(a[1], 'w'))
print('WEAR FITS')
""")

OPEN = root / 'wear_open.py'
OPEN.write_text(COMMON + r'''
assert 'fitout' not in sys.modules and 'fitout.wear' not in sys.modules
out = dict(autoexec=bool(bpy.app.autoexec_fail), drivers=drivers(), texts=len(bpy.data.texts), images=len(bpy.data.images),
           counts={m.name: count(m) for m in bpy.data.materials if m.users and m.node_tree},
           empty_groups=[n.name for g in list(bpy.data.node_groups) + [m.node_tree for m in bpy.data.materials if m.node_tree]
                         for n in g.nodes if n.type == 'GROUP' and n.node_tree is None],
           scripts=bpy.app.autoexec_fail_message)
sys.path.insert(0, a[0])
from fitout import wear                                 # only to compare the digests with those of the saved trees
out['sigs'] = {m.name: wear.signature(m) for m in bpy.data.materials if m.users and m.node_tree}
json.dump(out, open(a[1], 'w'))
print('WEAR OPENED')
''')

log = blend(MAKE, tree / 'kit', root / 'wear.blend', root / 'wear.json')
assert 'WEAR MADE' in log, log[-3000:]
E = json.loads((root / 'wear.json').read_text())

k = E['kinds']
assert k['n'] >= 18 and k['same'] and k['other'], ('every kind: the same seed the same tree, another seed another', k)
for need in ('flock', 'suede', 'carbon', 'glassfibre', 'anodised', 'steel', 'powdercoat', 'enamel', 'abs', 'polycarbonate',
             'softtouch', 'rubber', 'foam', 'aramid', 'nylon', 'leather', 'clearplastic', 'glass'):
    assert need in k['names'], need
assert E['variants'] and E['unknown_option'], ('options change the tree; an unknown option is refused', E['variants'], E['unknown_option'])

assert E['hints'] == ['clear', 0, 'leather'], ('a material can say what it is', E['hints'])
Z = E['zones']
assert Z['changes'] and Z['held'] >= 1 and Z['back'], ('a zone changes the effect, is held at amount 1 and goes with it', Z)
assert E['many'][0] > E['many'][1] and 'more than every kind was seen to take' in log, ('too many effects on a material are said', E['many'])
S2 = E['shared']
assert S2['first'] == dict(keys=1, other=0, gates=1, fed=True, name=True) and S2['two'] == 2 and S2['both'] == [1, 0] and S2['clean'] == 0, \
    ('a shared material: an effect is for the objects of its call', S2)
R2 = E['refused']
assert R2['said'] and R2['world'] == 1 and R2['unplaced'] == 1 and R2['each'] == 1, ('things that do not move as one', R2)
L2 = E['lit']
assert L2['cls'] == ['lit', 'lit', 'ink', 'clear'] and L2['layers'][0] == [] and L2['layers'][1] == [] and L2['layers'][3] == ['cover'] and L2['back'], L2
assert 'dust' in L2['layers'][2] and 'scratches' not in L2['layers'][2] and 'edges' not in L2['layers'][2], ('type takes dust, no chips', L2)
assert L2['called_clear'] == ['clear', []], ('a picture is left alone even when its package calls it clear', L2['called_clear'])
assert E['marks'] == dict(tilt=True, grid=True), ('marks lie on a grid and give their slope', E['marks'])
P2 = E['pane2']
assert P2['mist'] and P2['wet'] and P2['keyed'], ('mist changes a pane; its wet state is set and keyed', P2)
T = E['thrift']
names = ['WEAR_thrift', 'WEAR_thrift_path', 'WEAR_thrift_twin']
assert not T['before'] and T['on'] == names and T['once'] == names and T['foreign'] == names and not T['off'], ('thrift goes in once and comes out', T)
assert T['differs'] and T['same'] and T['aged_under_it'] and T['back'] and T['direct'] == 'BSDF_PRINCIPLED' and T['foreign_back'], T
assert T['first'] == 'Principled BSDF' and T['still_first'] == 'Principled BSDF', ('the kit still finds the real surface', T)
assert all(E['zero'].values()) and E['zero_age'], ('amount 0 leaves the tree as it was', E['zero'], E['zero_age'])
for name, r in E['alone'].items():
    assert r['made'] >= 1 and r['changed'] >= 1 and r['took'] == r['made'] and r['back'], ('an effect goes in and comes out', name, r)
assert E['order_same'], ('the effects lie in the order of their rank, whatever the order of calls', E['order'])
for name, r in E['each'].items():
    assert r['gone'] and r['rest'] and r['differs'] >= 1 and r['back'], ('each effect comes out alone and goes back in', name, r)
assert E['once'], 'a second call of an effect replaces the first'
assert E['removed_all'] >= 13 and E['clean'], ('all out: the material as it was', E['removed_all'])

A = E['age']
assert set(A['used']) == {'fade', 'scratches', 'edges', 'grime', 'runs', 'dust'} and all(0 < v < 1 for v in A['used'].values()), A
assert A['order_free'] and A['other_seed'] and A['again'], ('age: the order of calls does not matter; another seed is another place', A)
assert A['layers'][-1] == 'dust' and 'touch' in A['layers'], A
assert E['clear_linked'] and E['clear_unlinked'], 'what is handled keeps the dust off, until the touch is taken out'
assert all(E['cares'].values()) and E['grows'], ('care and years are a dial', E['cares'])

P = E['pane']
assert P['same'] and P['other'] and P['on_pane'] and P['aged_differs'] and P['skipped_by_age'] and P['cls'] == 'clear', P
assert all(x == ['WEAR_IN_swept', 'WEAR_IN_wet'] for x in P['inputs']), ('the inputs for water on the outer face', P['inputs'])

for name, r in E['repairs'].items():
    assert r['verts'] >= 8 and r['same'] and r['other'] and r['material'], ('a repair is a small mesh, the same for the same seed', name, r)
N = E['newer']
assert N['own_material'] and all(N['new'][e] < N['old'][e] for e in ('dust', 'scratches', 'edges')), ('a newer panel among older ones', N)
assert E['mismatch']['changed'] >= 1 and E['mismatch']['kinds'] >= 2, E['mismatch']

L = E['light']
assert L['trees'] > 50 and not L['bad'] and not L['bright'] and not L['unclamped'] and not L['emits'] and not L['loose'], \
    ('nothing emits, nothing is added, every colour passes a clamp', L)
assert E['outside'] == dict(images=0, libraries=0, texts=0, drivers=0), ('nothing from outside the file', E['outside'])

log = blend(FIT, tree / 'kit', root / 'wear_fit.json', src=root / 'wear.blend')
assert 'WEAR FITS' in log, log[-3000:]
F = json.loads((root / 'wear_fit.json').read_text())
assert F['too_big'] == ['too_big_m'] and not F['too_big_left'], ('a material too big for Cycles is named, one that fits is not', F['too_big'], F['too_big_left'])
assert F['every_kind_used'] == [] and F['black'] == [], ('a material of this file would render black', F['every_kind_used'], F['black'])
assert 'renders black' in log, 'the material that is too big is said in the log too'

log = blend(OPEN, tree / 'kit', root / 'wear_open.json', src=root / 'wear.blend')
assert 'WEAR OPENED' in log, log[-3000:]
O = json.loads((root / 'wear_open.json').read_text())
S = E['saved']
assert not O['autoexec'] and O['drivers'] == 0 and O['texts'] == 0 and O['images'] == 0 and not O['empty_groups'], \
    ('the saved file asks for no script and has no driver', O['scripts'], O['drivers'], O['empty_groups'])
assert len(S) > 30 and set(O['counts']) == set(S), (len(S), sorted(set(O['counts']) ^ set(S))[:6])
diff = [n for n in S if O['counts'][n] != S[n]['count'] or O['sigs'][n] != S[n]['sig']]
assert not diff, ('the trees of the saved file are those that were built', diff[:6])
print('%d kinds, %d effects, %d trees checked; file of %d materials opened with scripts off; age at 6 years working: %s'
      % (k['n'], len(E['alone']), L['trees'], len(S), A['used']), flush=True)
print('PASS')
