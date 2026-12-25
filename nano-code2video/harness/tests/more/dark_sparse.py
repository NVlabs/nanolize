# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A few bright things on black are a picture: a title card does not fail the lock's rule `not_black`.

The rule asked every still for a mean above 0.02 of full scale. White lettering on a black card covers two or
three per cent of the picture and stays under that mean however bright it is, so no version of such a shot could be
locked. The rule now also takes a still as lit when it is not flat and its light sits where a properly exposed
picture's does (kit/dark.py: `sparse`, level() at GREY or above). A dim picture is still refused.

1. A real lock (Blender on a CPU, the small scene of the core tests): a black card with one line of white
   lettering. Its stills have a mean under 0.02; the rule holds, the record says each still was read as sparse,
   and the lock is valid evidence.
2. The reading itself, on pictures as arrays through the lock's own statistics (the source of picture_stats): a
   card with lettering and a single small caption are sparse; a black picture, a flat grey one, a picture that is
   dim all over, and one whose few lit parts are dim too are dark, as before; an ordinary picture is lit, and its
   lock record has no note.

    python dark_sparse.py TREE [FOLDER]       exit 0 = pass; FOLDER: the card's middle still is copied there
"""
import ast
import sys
from pathlib import Path

import numpy as np

KEEP = sys.argv[2] if len(sys.argv) > 2 else None     # a folder to keep the card's middle still in, for a person to look at
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

# 1. the lock of a title card
s = module()
s.CFG.update(budget=dict(wide=5, medium=5, close=5))
scene(s)
mod = deliver(s)
mod.write_text('''import bpy
def apply():
    sc = bpy.context.scene
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
    bpy.data.objects['BOX_test'].hide_render = True
    cu = bpy.data.curves.new('TITLE', 'FONT')
    cu.body, cu.align_x, cu.align_y, cu.size = 'A LOOM AT NIGHT', 'CENTER', 'CENTER', .18
    ob = bpy.data.objects.new('TITLE', cu)
    sc.collection.objects.link(ob)
    mat = bpy.data.materials.new('ink')
    mat.use_nodes = True
    node = mat.node_tree.nodes['Principled BSDF']
    node.inputs['Base Color'].default_value = (0, 0, 0, 1)
    node.inputs['Emission Color'].default_value = (1, 1, 1, 1)
    node.inputs['Emission Strength'].default_value = .8
    cu.materials.append(mat)
''')
d = capped_lock(s, [mod])
ck = d / 'work/out/check'
chk = lib.read_json(ck / 'check.json')
names = ['proof_f001.png', 'proof_f005.png', 'proof_f009.png']
for name in names:
    st = chk['proofs'][name]
    assert st['mean'] < .02 and st['std'] > .01 and st['black'] > .9, (name, st)
assert chk['rules']['not_black'] is True and 'not_black' not in chk['rules_failed'], ('the lock refuses a title card', chk['rules_failed'], chk['proofs'][names[1]])
assert chk['dark'] == dict(stills=dict.fromkeys(names, 'sparse'), seen=3, of=3), chk['dark']
assert s.locked('S1a', 'S1')['valid'], 'the evidence check refuses the lock'
if KEEP:
    shutil.copyfile(ck / names[1], Path(KEEP) / 'title_card.png')
print('a title card (mean %.4f, spread %.3f): not_black holds, read as sparse ok' % (chk['proofs'][names[1]]['mean'], chk['proofs'][names[1]]['std']))

# 2. the reading
sys.path.insert(0, str(tree / 'kit'))
import dark
src = (tree / 'kit' / 'shotcheck.py').read_text()
fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'picture_stats']
ns = dict(luma=lambda a: a, load=lambda a: a)
exec(compile(ast.Module(body=fn, type_ignores=[]), 'picture_stats', 'exec'), ns)
stats = lambda y: ns['picture_stats'](y.astype(np.float32), 1.0)      # noqa: E731
H, W = 270, 480
rng = np.random.default_rng(5)
card = np.zeros((H, W))
for row in range(6):                                # six lines of strokes: about 2.5 % of the card at 0.6
    for x in range(120, 360, 4):
        card[90 + row * 16:90 + row * 16 + 5, x:x + 2] = .6
caption = np.zeros((H, W))
caption[240:246, 180:300:2] = .9                    # one small line at the bottom: 0.3 % of the picture
dim = rng.random((H, W)) * .03                      # dim all over
ember = np.zeros((H, W))
ember[:, :W // 2] = .035                            # half of the picture barely above black
room = .25 + .5 * rng.random((H, W))
got = {k: dark.how(stats(y)) for k, y in dict(card=card, caption=caption, black=np.zeros((H, W)), grey=np.full((H, W), .4), dim=dim, ember=ember, room=room).items()}
assert got == dict(card='sparse', caption='sparse', black='dark', grey='dark', dim='dark', ember='dark', room='lit'), got
assert stats(card)['mean'] < .02 and stats(caption)['mean'] < .004 and stats(ember)['std'] > .01
assert abs(dark.level(stats(card)) - .6) < .01 and dark.level(stats(ember)) < .04 and dark.level(stats(np.zeros((H, W)))) == 0.0
shot = dict(id='S1', frames=9)
assert dark.verdict(shot, [(1, 'a', stats(room)), (5, 'b', stats(room))]) == (True, None)
assert dark.verdict(shot, [(1, 'a', stats(room)), (5, 'b', stats(dim))]) == (False, None)
assert dark.verdict(shot, [(1, 'a', stats(card)), (5, 'b', stats(ember))])[0] is False
print('lettering and a caption are sparse; black, flat, dim and dimly lit parts are dark; an ordinary picture is lit, without a note ok')
print('dark_sparse: ok')
