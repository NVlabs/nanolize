# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""tools/library_fetch.py without the network: a made-up sheet of cut-outs and a made-up model, laid down as a
download would leave them, go through the tool's converting and indexing into an empty library.

1. A line of a list is read into its fields; a name that could leave the folder is refused.
2. The atlas: `cards.json` has the three cut-outs that were painted, each rectangle within a pixel of the painted
   one, in reading order, sized from the sheet's width, the pivot on the lower side under the painted stalk.
3. The model: one collection, three things each standing on its origin (the source had the origins in the
   middle), real sizes, lighter levels for the thing that is heavy enough, the picture packed into the file. The
   makers' own lighter version of a thing (`..._lod1` beside it) is that thing's level and no thing, and one that
   is no lighter is left out. The handles of the source's rig (the shape of a bone, a word in a `wdg_...`
   collection) are not things of the model, and a material that no face uses or that only a fake user keeps
   does not stay in the file (its missing picture would otherwise be a picture the model lacks). A second
   model holds a shrub (a stem, twigs and eighty leaf cards) and a lamp (a ball, knobs and four panes of glass
   as thin as paper): at the lighter levels of the shrub leaf cards are gone and the stem and every twig are
   there; the lamp, which has see-through parts but is no foliage, keeps every part at every level, its panes
   with their surface. When a collapse does take a part away (here one that is made to), the part is put back
   as it was and nothing else changes.
4. The index names both with counts, sheets and thumbnails; nothing of the library's index is written half.
5. A second run converts nothing; a changed description is taken over without converting.
6. The kit loads both from that library (the checks of library_models on these two items).
7. A texture set keeps its opacity map only where it is meant to be see-through (a decal, or when the list says
   so); an item whose record is removed leaves the index and its sheet goes with it; with origin=keep a model's
   things keep the origin their maker gave them.
8. An index with nothing new draws no sheet; the step `sheets` draws them all again, and the note under the
   models is broken into lines that fit the sheet.
"""
import json
import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *  # noqa: E402,F401,F403

sys.path.insert(0, str(tree / 'tools'))
sys.dont_write_bytecode = True                           # the tree is not ours to write into
import library_fetch as lf  # noqa: E402

py = sys.executable
tool = str(tree / 'tools' / 'library_fetch.py')
libdir, raw = root / 'lib', root / 'raw'

# ---------------------------------------------------------------- 1. a line of a list
it = lf.parse_item('ph:fern_02 group=dead_wood res=4k pivot=left desc=four low rosettes, res=2k is not read here')
assert (it['src'], it['sid'], it['id'], it['key']) == ('ph', 'fern_02', 'fern_02', 'ph_fern_02')
assert it['group'] == 'dead wood' and it['res'] == '4k' and it['pivot'] == 'left' and it['desc'] == 'four low rosettes, res=2k is not read here'
assert lf.parse_item('acg:LeafSet010')['id'] == 'acg_leafset010' and lf.parse_item('# a comment') is None and lf.parse_item('  ') is None
for bad in ('xx:fern', 'ph:../../etc', 'ph:a/b', 'ph:'):
    try:
        lf.parse_item(bad)
    except ValueError:
        continue
    raise AssertionError('%r was taken for an item' % bad)
print('list: fields are read, names that are not plain are refused')


# ---------------------------------------------------------------- the made-up downloads
def png(path, rows, channels):
    """Write 8-bit rows (bytes per row: width * channels) as a PNG; no library is needed for it."""
    h, w = len(rows), len(rows[0]) // channels

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    body = b''.join(b'\x00' + bytes(r) for r in rows)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, {1: 0, 3: 2}[channels], 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(body, 6)) + chunk(b'IEND', b''))


W, H = 256, 128
BLOBS = [(20, 12, 90, 60), (150, 20, 230, 58), (40, 76, 200, 116)]         # x0, y0, x1, y1 (from the top), each with a stalk below
opa = [bytearray(W) for _ in range(H)]
col = [bytearray(W * 3) for _ in range(H)]
for x0, y0, x1, y1 in BLOBS:
    for y in range(y0, y1):
        for x in range(x0, x1):
            opa[y][x] = 255
            col[y][3 * x:3 * x + 3] = bytes((40, 120 + (x % 60), 30))
    sx = x0 + (x1 - x0) // 4                                               # the stalk: 4 pixels wide, 6 long, left of the middle
    for y in range(y1, y1 + 6):
        for x in range(sx, sx + 4):
            opa[y][x] = 255
            col[y][3 * x:3 * x + 3] = bytes((90, 70, 30))
src = raw / 'acg_TestLeaves' / 'src' / '2K-JPG'
src.mkdir(parents=True)
png(src / 'TestLeaves_Color.png', col, 3)
png(src / 'TestLeaves_Opacity.png', opa, 1)
(raw / 'acg_TestLeaves' / 'item.json').write_text(json.dumps(dict(
    src='acg', sid='TestLeaves', key='acg_TestLeaves', id='acg_testleaves', kind='atlas', res='2k', source='ambientCG',
    url='https://ambientcg.com/a/TestLeaves', licence='CC0 1.0', author='test', name='Test Leaves', fetched='2026-12-21',
    src_tags=['leaf', 'test'], src_desc='', src_category='Leaf Set', data_type='Atlas', dims_cm=[64, 32, 0], got={}, packs=['src/2K-JPG'])))

msrc = raw / 'ph_test_crate' / 'src'
msrc.mkdir(parents=True)
png(msrc / 'crate_diff.png', [bytearray(bytes((150, 110, 60)) * 16) for _ in range(16)], 3)
(root / 'make.py').write_text('''
import bpy, sys
out, pic = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
col = bpy.data.collections.new('test_crate')
bpy.context.scene.collection.children.link(col)
mat = bpy.data.materials.new('crate')
mat.use_nodes = True
tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
tex.image = bpy.data.images.load(pic)
mat.node_tree.links.new(tex.outputs[0], mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
# c comes with its makers' lighter version beside it; the one beside b is no lighter than b
for name, size, cuts, x in (('test_crate_a', 1.0, 16, 0.0), ('test_crate_b', 0.5, 1, 3.0), ('test_crate_c', 0.25, 4, 12.0),
                            ('test_crate_c_lod1', 0.25, 1, 14.0), ('test_crate_b_lod1', 0.5, 1, 16.0)):
    bpy.ops.mesh.primitive_cube_add(size=size, location=(x, 0.0, 5.0))      # origins in the middle, high above the floor
    ob = bpy.context.object
    ob.name = name
    if cuts > 1:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.subdivide(number_cuts=cuts)
        bpy.ops.object.mode_set(mode='OBJECT')
    ob.data.materials.append(mat)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)
# a rig beside the crates, as the makers' files have one: a bone drawn with a mesh, and a word cut as a mesh
arm = bpy.data.armatures.new('rig')
rig = bpy.data.objects.new('rig_test_crate', arm)
col.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
bone = arm.edit_bones.new('lid')
bone.head, bone.tail = (0.0, 0.0, 0.0), (0.0, 0.0, 1.0)
bpy.ops.object.mode_set(mode='OBJECT')
wdg = bpy.data.collections.new('wdg_widgets')
col.children.link(wdg)
for name, where, x in (('wdg_words', wdg, 6.0), ('lid_handle', col, 9.0)):
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(x, 0.0, 0.0))
    ob = bpy.context.object
    ob.name = name
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    where.objects.link(ob)
bpy.context.view_layer.update()
rig.pose.bones['lid'].custom_shape = bpy.data.objects['lid_handle']
# what makers leave behind: a trial material in a slot no face uses, its picture not there; a material that only
# a fake user keeps; a script
trial = bpy.data.materials.new('trial')
trial.use_nodes = True
lost = bpy.data.images.new('lost', 8, 8)
lost.source = 'FILE'
lost.filepath = '//not/there/lost.png'
trial.node_tree.nodes.new('ShaderNodeTexImage').image = lost
bpy.data.objects['test_crate_a'].data.materials.append(trial)
bpy.data.materials.new('kept').use_fake_user = True
bpy.data.texts.new('makers_script.py').write('raise SystemExit(3)')
bpy.ops.wm.save_as_mainfile(filepath=out)
''')
blend(str(root / 'make.py'), msrc / 'test_crate.blend', msrc / 'crate_diff.png')
(raw / 'ph_test_crate' / 'item.json').write_text(json.dumps(dict(
    src='ph', sid='test_crate', key='ph_test_crate', id='test_crate', kind='model', res='2k', source='Poly Haven',
    url='https://polyhaven.com/a/test_crate', licence='CC0 1.0', author='test', name='Test Crate', fetched='2026-12-21',
    src_tags=['crate', 'test'], src_desc='Free (CC0) crate for a test', src_category='Containers/Crates', dims_mm=None, polycount=0,
    got=dict(blend='src/test_crate.blend'))))

ssrc = raw / 'ph_test_shrub' / 'src'
ssrc.mkdir(parents=True)
png(ssrc / 'leaf_diff.png', [bytearray(bytes((60, 120, 40)) * 16) for _ in range(16)], 3)
(root / 'make2.py').write_text('''
import bpy, math, sys
out, pic = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
col = bpy.data.collections.new('test_shrub')
bpy.context.scene.collection.children.link(col)
img = bpy.data.images.load(pic)


def material(name, see_through=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    nt.links.new(tex.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    if see_through == 'picture':                         # a leaf: cut out by its picture
        nt.links.new(tex.outputs['Alpha'], nt.nodes['Principled BSDF'].inputs['Alpha'])
    elif see_through == 'glass':
        nt.nodes.new('ShaderNodeBsdfTransparent')
    return mat


def thing(name, mats, parts):
    """One object of loose parts, each (card, box, ball or pane; size; cuts; place; material slot)."""
    made = []
    for kind, size, cuts, at, slot in parts:
        if kind == 'card':
            bpy.ops.mesh.primitive_plane_add(size=size, location=at, rotation=(0.6, 0.0, 7.0 * at[0]))
        elif kind == 'ball':
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=cuts, radius=size, location=at)
        else:
            bpy.ops.mesh.primitive_cube_add(size=size, location=at)
        ob = bpy.context.object
        if kind == 'pane':                               # a thousandth of its width thick
            ob.scale = (1.0, 0.001, 1.0)
        if kind in ('card', 'box') and cuts:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.subdivide(number_cuts=cuts)
            bpy.ops.object.mode_set(mode='OBJECT')
        for m in mats:
            ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index', [slot] * len(ob.data.polygons))
        made.append(ob)
    for ob in made:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = made[0]
    bpy.ops.object.join()
    ob = made[0]
    ob.name = name
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)
    ob.select_set(False)


ring = lambda i, r, z: (r * math.cos(2.4 * i), r * math.sin(2.4 * i), z)
thing('test_shrub_bush', [material('bark'), material('leaf', 'picture')],
      [('box', 0.2, 6, (0.0, 0.0, 0.1), 0)] + [('box', 0.04, 4, ring(i, 0.2, 0.3 + 0.1 * i), 0) for i in range(5)]
      + [('card', 0.08, 3, ring(i, 0.3 + 0.002 * i, 0.3 + 0.008 * i), 1) for i in range(80)])
thing('test_shrub_lamp', [material('metal'), material('glass', 'glass')],
      [('ball', 0.15, 5, (5.0, 0.0, 0.15), 0)] + [('box', 0.04, 0, (5.0 + 0.1 * (i % 5) - 0.2, 0.1 * (i // 5) - 0.1, 0.4), 0) for i in range(15)]
      + [('pane', 0.2, 0, (4.6 + 0.25 * i, 0.0, 0.6), 1) for i in range(4)])
bpy.ops.wm.save_as_mainfile(filepath=out)
''')
blend(str(root / 'make2.py'), ssrc / 'test_shrub.blend', ssrc / 'leaf_diff.png')
(raw / 'ph_test_shrub' / 'item.json').write_text(json.dumps(dict(
    src='ph', sid='test_shrub', key='ph_test_shrub', id='test_shrub', kind='model', res='2k', source='Poly Haven',
    url='https://polyhaven.com/a/test_shrub', licence='CC0 1.0', author='test', name='Test Shrub', fetched='2026-12-21',
    src_tags=['shrub', 'test'], src_desc='Free (CC0) shrub for a test', src_category='Plants/Shrubs', dims_mm=None, polycount=0,
    got=dict(blend='src/test_shrub.blend'))))

libdir.mkdir()
(libdir / 'index.json').write_text(json.dumps(dict(made='test', counts={}, sheets={}, items=[])))
(root / 'list.txt').write_text('acg:TestLeaves group=leaf card=leaf\nph:test_crate group=crate\nph:test_shrub group=shrub\n')


def tool_run(*more):
    p = subprocess.run([py, '-I', tool, str(libdir), '--list', str(root / 'list.txt'), '--work', str(raw), '--steps', 'convert,index', '--threads', '4', *more],
                       cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
    logs = ''.join('\n--- %s\n%s' % (q.name, q.read_text()[-1500:]) for q in sorted((raw / 'logs').glob('*.log'))) if p.returncode else ''
    assert p.returncode == 0, p.stdout[-2000:] + logs
    return p.stdout


first = tool_run()
assert all('convert %s ok' % k in first for k in ('acg_TestLeaves', 'ph_test_crate', 'ph_test_shrub')), first + ''.join(q.read_text()[-1500:] for q in (raw / 'logs').glob('*.log'))
idx = json.loads((libdir / 'index.json').read_text())
items = {it['id']: it for it in idx['items']}

# ---------------------------------------------------------------- 2. the atlas
a = items['acg_testleaves']
cards = json.loads((libdir / a['files']['cards']).read_text())
assert [c['name'] for c in cards] == ['leaf_01', 'leaf_02', 'leaf_03'], cards
for c, (x0, y0, x1, y1) in zip(cards, BLOBS):
    want = [x0 / W, 1 - (y1 + 6) / H, x1 / W, 1 - y0 / H]                  # v runs upwards; the stalk is part of the cut-out
    assert all(abs(p - q) <= 1.01 / min(W, H) for p, q in zip(c['uv'], want)), (c, want)
    assert c['side'] == 'bottom' and abs(c['pivot'][1] - c['uv'][1]) < 1e-6
    stalk = (x0 + (x1 - x0) // 4 + 2) / W
    assert abs(c['pivot'][0] - stalk) <= 2.01 / W, (c['pivot'], stalk)     # under the stalk, not under the middle
    assert abs(c['size_m'][0] - (c['uv'][2] - c['uv'][0]) * 0.64) < 1e-3 and abs(c['size_m'][1] - (c['uv'][3] - c['uv'][1]) * 0.32) < 1e-3
assert a['cards'] == 3 and a['size_m'] == 0.64 and a['size_from'] == 'source' and a['group'] == 'leaf'
for key in ('color', 'opacity', 'cards', 'cards_picture'):
    assert (libdir / a['files'][key]).stat().st_size > 0
print('atlas: three cut-outs found where they were painted, pivots under the stalks, sizes from the sheet')

# ---------------------------------------------------------------- 3. the model
m = items['test_crate']
assert [p['name'] for p in m['pieces']] == ['test_crate_a', 'test_crate_b', 'test_crate_c'], m['pieces']
big, small, third = m['pieces']
assert all(abs(v - 1.0) < 1e-3 for v in big['size_m']) and all(abs(v - 0.5) < 1e-3 for v in small['size_m']) and all(abs(v - 0.25) < 1e-3 for v in third['size_m'])
assert big['below_m'] == 0 and small['below_m'] == 0 and third['below_m'] == 0 and big['origin'] == 'ground'
assert len(big['tris']) == 3 and big['tris'][0] > 3000 and big['tris'][1] < 0.4 * big['tris'][0] and big['tris'][2] < big['tris'][1]
assert small['tris'] == [12] and third['tris'] == [300, 12], (small, third)       # the makers' lighter version is the level
assert m['lods'] == 3 and m['tris'] == big['tris'][0] + 12 + 300
assert m['missing'] == [] and m['desc'] == 'crate for a test' and m['desc_from'] == 'source' and m['licence'] == 'CC0 1.0'
assert m['materials'] == ['crate'], m['materials']       # not the trial in the unused slot, not the one a fake user kept
assert (libdir / m['files']['blend']).stat().st_size > 10000
print('model: three things on their origins, sizes %s, %s and %s m, levels of %s and %s triangles; the rig\'s handles stay out'
      % (big['size_m'], small['size_m'], third['size_m'], big['tris'], third['tris']))

# the shrub and the lamp: what a lighter level may lose is leaf cards, and only where there are many
(root / 'parts.py').write_text('''
import bpy, bmesh, json, sys
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index('--') + 1], load_ui=False, use_scripts=False)
out = {}
for me in bpy.data.meshes:                               # the loose parts of every level, counted by their material
    bm = bmesh.new()
    bm.from_mesh(me)
    seen, count = set(), {}
    for f in bm.faces:
        if f.index in seen:
            continue
        seen.add(f.index)
        stack, mats = [f], set()
        while stack:
            g = stack.pop()
            mats.add(me.materials[g.material_index].name)
            for e in g.edges:
                for q in e.link_faces:
                    if q.index not in seen:
                        seen.add(q.index)
                        stack.append(q)
        key = '+'.join(sorted(mats))
        count[key] = count.get(key, 0) + 1
    out[me.name] = count
    out[me.name + ' m2'] = {m.name: round(sum(f.calc_area() for f in bm.faces if f.material_index == i), 4) for i, m in enumerate(me.materials)}
    bm.free()
print('PARTS ' + json.dumps(out))
''')
sh = items['test_shrub']
assert [p['name'] for p in sh['pieces']] == ['test_shrub_bush', 'test_shrub_lamp'] and sh['materials'] == ['bark', 'glass', 'leaf', 'metal'], sh
bush, lamp = sh['pieces']
assert len(bush['tris']) == 3 and len(lamp['tris']) == 3 and bush['tris'][1] < 0.4 * bush['tris'][0] and lamp['tris'][2] < 0.15 * lamp['tris'][0], sh['pieces']
found = [ln for ln in blend(str(root / 'parts.py'), libdir / sh['files']['blend']).splitlines() if ln.startswith('PARTS ')]
parts = json.loads(found[-1][6:])
levels = [parts['test_shrub_bush_LOD%d' % k] for k in range(3)]
assert [q['bark'] for q in levels] == [6, 6, 6], levels                    # the stem and the five twigs
assert levels[0]['leaf'] == 80 > levels[1]['leaf'] > levels[2]['leaf'] >= 4 and all(set(q) == {'bark', 'leaf'} for q in levels), levels
assert [parts['test_shrub_lamp_LOD%d' % k] for k in range(3)] == [dict(metal=16, glass=4)] * 3, parts
glass = [parts['test_shrub_lamp_LOD%d m2' % k]['glass'] for k in range(3)]
assert abs(glass[0] - 4 * 2 * 0.2 * 0.2) < 0.01 and all(abs(g - glass[0]) < 0.02 * glass[0] for g in glass), glass
(root / 'putback.py').write_text('''
import bpy, json, sys
import numpy as np
sys.dont_write_bytecode = True
tools, src = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, tools)
import library_fetch as lf
bpy.ops.wm.open_mainfile(filepath=src, load_ui=False, use_scripts=False)
me = bpy.data.objects['test_shrub_lamp'].data
parts = lf._parts(me)
part, area, card = parts[:3]
victim = int(np.argmax(card))                            # the first pane of glass


def folding(m, ratio, name):                             # a collapse that takes this pane away and leaves the rest
    ids = np.zeros(len(m.polygons), np.int32)
    m.attributes[lf.PART].data.foreach_get('value', ids)
    out = lf._without(m, np.nonzero(ids == victim)[0])
    bpy.data.meshes.remove(m)
    out.name = name
    return out


lf._collapse = folding
new = lf._solid(me, 'lighter', 0.5, parts)
again = lf._parts(new)
print('PUTBACK ' + json.dumps(dict(faces=[len(me.polygons), len(new.polygons)], parts=[len(area), len(again[1])], marked=lf.PART in new.attributes,
                                   glass=[round(float(area[card].sum()), 5), round(float(again[1][again[2]].sum()), 5)])))
''')
out = blend(str(root / 'putback.py'), tree / 'tools', ssrc / 'test_shrub.blend')
back = json.loads([ln for ln in out.splitlines() if ln.startswith('PUTBACK ')][-1][8:])
assert '1 of 20 parts put back whole' in out and back['faces'][0] == back['faces'][1] and back['parts'] == [20, 20], (back, out[-600:])
assert back['glass'][0] == back['glass'][1] and back['marked'] is False, back
print('levels: the shrub keeps its stem and twigs and %s of its leaf cards; the lamp keeps its 20 parts and the surface of its panes; '
      'a part that a collapse takes away is put back whole' % [q['leaf'] for q in levels])

# ---------------------------------------------------------------- 4. the index
assert idx['counts'] == dict(model=2, atlas=1) and idx['sheets']['model'] == ['sheets/model_01.jpg'] and idx['sheets']['atlas'] == ['sheets/atlas_01.jpg']
for rel in ('sheets/model_01.jpg', 'sheets/atlas_01.jpg', 'thumbs/model/test_crate.jpg', 'thumbs/model/test_shrub.jpg', 'thumbs/atlas/acg_testleaves.jpg',
            '_meta/model/test_crate.json', '_meta/atlas/acg_testleaves.json'):
    assert (libdir / rel).stat().st_size > 500, rel
left = [str(q.relative_to(libdir)) for q in libdir.rglob('*') if q.name.startswith('.') or q.name.endswith('.tmp')]
assert not left, left
print('index: the three items, counts, sheets and thumbnails; no temporary file is left')

# ---------------------------------------------------------------- 5. again, and other words
stamp = (libdir / m['files']['blend']).stat().st_mtime_ns
again = tool_run()
assert 'convert acg_TestLeaves there' in again and 'convert ph_test_crate there' in again, again
(root / 'list.txt').write_text('acg:TestLeaves group=leaf card=leaf\nph:test_crate group=wooden_box tags=pine,nailed desc=two plain wooden boxes, one half the size of the other\n')
third = tool_run()
assert 'convert ph_test_crate described' in third and 'convert acg_TestLeaves there' in third, third
m2 = {it['id']: it for it in json.loads((libdir / 'index.json').read_text())['items']}['test_crate']
assert m2['desc'] == 'two plain wooden boxes, one half the size of the other' and m2['desc_from'] == 'picture' and m2['group'] == 'wooden box'
assert 'pine' in m2['tags'] and 'box' in m2['tags'] and 'crate' in m2['tags']
assert (libdir / m['files']['blend']).stat().st_mtime_ns == stamp and m2['pieces'] == m['pieces']
print('again: nothing is converted twice; a new description is taken over without converting')

# ---------------------------------------------------------------- 6. the kit loads them
os.environ['C2V_ASSETS'] = str(libdir)
p = subprocess.run(['blender', '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(tree / 'tests' / 'more' / '_library_scene.py'),
                    '--', 'build', str(tree / 'kit'), str(root / 'scene.blend'), 'test_crate', 'acg_testleaves'],
                   cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
line = [ln for ln in p.stdout.splitlines() if ln.startswith('RESULT ')]
assert p.returncode == 0 and line, p.stdout[-3000:]
b = json.loads(line[-1][7:])
for k in ('found', 'shared', 'new_objects', 'nothing_new', 'in_scene', 'homes', 'only', 'lod_same_material', 'lod_nothing_new'):
    assert b[k] is True, (k, b)
assert b['pieces'] == 3 and b['atlas_once'] is True and b['card_uv'] is True
print('kit: the model and the atlas of the new library load, shared between calls')

# ---------------------------------------------------------------- 7. opacity only where it is meant; taking out
import shutil  # noqa: E402

for sid in ('TestPaint', 'TestStain', 'TestNet'):
    d = raw / ('acg_' + sid) / 'src' / '2K-JPG'
    d.mkdir(parents=True)
    png(d / (sid + '_Color.png'), col, 3)
    png(d / (sid + '_Opacity.png'), opa, 1)
    (raw / ('acg_' + sid) / 'item.json').write_text(json.dumps(dict(
        src='acg', sid=sid, key='acg_' + sid, id='acg_' + sid.lower(), kind='pbr', res='2k', source='ambientCG',
        url='https://ambientcg.com/a/' + sid, licence='CC0 1.0', author='test', name=sid, fetched='2026-12-21',
        src_tags=['test'], src_desc='', src_category='Test', data_type='Material', dims_cm=[120, 60, 0] if sid == 'TestNet' else [0, 0, 0],
        got={}, packs=['src/2K-JPG'])))
shutil.rmtree(libdir / 'atlas' / 'acg_testleaves')
(libdir / 'thumbs' / 'atlas' / 'acg_testleaves.jpg').unlink()
(libdir / '_meta' / 'atlas' / 'acg_testleaves.json').unlink()
(root / 'list.txt').write_text('acg:TestPaint group=metal_painted\nacg:TestStain group=decal_stain size=0.5\nacg:TestNet group=fabric opacity=yes\n')
last = tool_run()
idx3 = json.loads((libdir / 'index.json').read_text())
got = {it['id']: it for it in idx3['items']}
assert idx3['counts'] == dict(pbr=3, model=2) and 'acg_testleaves' not in got and 'INDEX drops acg_testleaves' in (raw / 'logs' / '_index.log').read_text(), idx3['counts']
assert 'atlas' not in idx3['sheets'] and not (libdir / 'sheets' / 'atlas_01.jpg').exists() and (libdir / 'sheets' / 'model_01.jpg').exists()
assert sorted(got['acg_testpaint']['files']) == ['color'] and sorted(got['acg_teststain']['files']) == ['color', 'opacity'], got['acg_testpaint']['files']
assert sorted(got['acg_testnet']['files']) == ['color', 'opacity'] and got['acg_teststain']['size_m'] == 0.5 and got['acg_teststain']['size_from'] == 'estimate'
assert sorted(q.name for q in (libdir / 'pbr' / 'acg_testpaint').iterdir()) == ['color.png'] and (libdir / 'sheets' / 'pbr_01.jpg').exists()
print('opacity: kept for the decal and where the list asks, left out of the painted metal; a removed item leaves the index with its sheet')
assert got['acg_testnet'].get('extent_m') == [1.2, 0.6] and got['acg_testnet']['size_m'] == 1.2 and 'extent_m' not in got['acg_teststain'], got['acg_testnet']
(root / 'list.txt').write_text('ph:test_crate group=crate origin=keep\n')
tool_run('--redo')
kept = {it['id']: it for it in json.loads((libdir / 'index.json').read_text())['items']}['test_crate']['pieces']
assert [(q['origin'], q['below_m']) for q in kept] == [('inside', 0.5), ('inside', 0.25), ('inside', 0.125)], kept
print('origin: with origin=keep the maker\'s point in the middle of each box stays, and the index says so')


# ---------------------------------------------------------------- 8. the sheets again
def jpeg_size(path):
    """Width and height of a JPEG, read from its frame header."""
    b = path.read_bytes()
    i = 2
    while i < len(b):
        marker, n = b[i + 1], struct.unpack('>H', b[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack('>HH', b[i + 5:i + 9])
            return w, h
        i += 2 + n
    raise ValueError(path)


before = {n: (libdir / 'sheets' / n).stat().st_mtime_ns for n in ('model_01.jpg', 'pbr_01.jpg')}
quiet = tool_run()
assert 'sheets redrawn: []' in quiet and all((libdir / 'sheets' / n).stat().st_mtime_ns == t for n, t in before.items()), quiet
drawn = tool_run('--steps', 'sheets')
assert "sheets redrawn: ['model', 'pbr']" in drawn and all((libdir / 'sheets' / n).stat().st_mtime_ns > t for n, t in before.items()), drawn
w, h = jpeg_size(libdir / 'sheets' / 'model_01.jpg')     # one row of pictures of 380, three lines of words, and the note
assert w == 4 * 388 + 8 and h > 380 + 58 + 16 + 2 + 16, (w, h)
print('sheets: an index with nothing new draws none; the step sheets draws them again, the note under the models on more than one line')
print('library_fetch: ok')
