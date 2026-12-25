# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Words that are fixed on the screen do not need a camera the tracker can follow. The shot here (a loom, seen
through a panoramic lens that is none of the kit's) cannot be tracked: no point of the scene can be placed in its
picture. A caption names no point of the scene, so the two steps of the lane's print task (`onpic.py track`, then
`onpic.py all`) must pass on it and print the words; a label, whose line ends on a point of the scene, is still
refused, in a sentence that names its anchors and says what can be printed instead.

    python gfx_fixed.py TREE        exit 0 = pass       (Blender on PATH for the shot file; nothing is rendered)
"""
import shutil

from _gfx import BROWSER, FONT, FONT_LICENCE, blend, flat_png, py, read, root, run, tree, write

import gfxlib

W, H, N = 960, 540, 40
MAKE = r'''
import bpy, sys
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = %d, %d, 100
sc.frame_start, sc.frame_end = 1, %d
cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'PANO'
cam.data.panorama_type = 'FISHEYE_LENS_POLYNOMIAL'       # a lens of the shot's own: not one kit/camlike.py made
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 4, 0))
bpy.context.object.name = 'LOOM'
bpy.ops.wm.save_as_mainfile(filepath=out)
''' % (W, H, N)
shot = root / 'loom.blend'
blend(MAKE, shot)
O = tree / 'kit' / 'onpicture' / 'onpic.py'
(root / 'FACTS.md').write_text('The Jacquard loom of the Whitby mill weaves 60 picks a minute.\n')
(root / 'onp' / 'fonts').mkdir(parents=True)
shutil.copyfile(FONT, root / 'onp' / 'fonts' / 'Label.ttf')
shutil.copyfile(FONT_LICENCE, root / 'onp' / 'fonts' / 'LICENCE.txt')
caption = dict(shot='S1', size=[W, H], frames=N, says='where the loom stands', anchors={},
               fonts=[dict(family='Label', file='fonts/Label.ttf', licence='fonts/LICENCE.txt')], timing=dict(fade_in=6, hold=20, fade_out=6),
               texts=[dict(id='place', text='Whitby mill', basis='sourced', names=['Whitby mill'], quote='The Jacquard loom of the Whitby mill')],
               items=[dict(id='place', kind='caption', text='place', font='Label', px=22, at=[0.07, 0.84], show=[1, N])])

# ---- the first step of the print task: a spec without anchors passes on a camera that cannot be tracked
for name, spec in (('S1', caption), ('bare', {k: v for k, v in caption.items() if k != 'anchors'})):
    sp = write(root / 'onp' / (name + '.json'), spec)
    out = run([py, O, 'track', shot, sp, root / 'onp' / (name + '.track.json')])
    assert 'TRACK OK: %d frames, 0 anchors' % N in out and 'nothing to follow' in out, out
    tr = read(root / 'onp' / (name + '.track.json'))
    assert tr['size'] == [W, H] and tr['frames_n'] == N and len(tr['frames']) == N and all(f == dict(camera='CAM', anchors={}) for f in tr['frames'].values()), tr
sp = root / 'onp' / 'S1.json'

# ---- the second step: laid out, painted, printed over the farm's frames and verified
plates = root / 'plates'
first = flat_png(plates / '1001.png', (W, H), '0x303840')
for f in range(1, N + 1):
    if f > 1:
        shutil.copyfile(first, plates / ('%04d.png' % (1000 + f)))
    write(plates / ('%04d.json' % (1000 + f)), dict(frame=1000 + f, shot='S1', f=f, size=[W, H], blend_sha256='b' * 64, sha256=gfxlib.digest(first)))
if BROWSER:
    out = run([py, O, 'all', sp, root / 'onp' / 'S1.track.json', '--plates', plates, '--base', '1000', '--out', root / 'frames', '--facts', root / 'FACTS.md',
               '--pairs', root / 'pairs', '--pairs-n', '2'])
    assert 'layout OK' in out and 'verify OK' in out, out[-1500:]
    printed = [f for f in range(1, N + 1) if read(root / 'frames' / ('%04d.json' % (1000 + f)))['printed']]
    assert len(printed) >= 32 and gfxlib.digest(root / 'frames' / ('%04d.png' % (1000 + printed[len(printed) // 2]))) != gfxlib.digest(first), printed
    how = 'printed on %d of %d frames' % (len(printed), N)
else:
    out = run([py, O, 'layout', sp, root / 'onp' / 'S1.track.json', '--facts', root / 'FACTS.md'])
    assert 'layout OK' in out, out[-1500:]
    how = 'laid out (no headless browser on this machine: not painted)'

# ---- a point of the scene still needs a camera the tracker follows: refused, and the sentence says what is possible
label = dict(caption, anchors=dict(shuttle=dict(object='LOOM', local=[0, 0, 0])),
             items=[dict(id='place', kind='label', anchor='shuttle', text='place', font='Label', px=22, offset=[70, -60], show=[1, N])])
said = run([py, O, 'track', shot, write(root / 'onp' / 'label.json', label), root / 'onp' / 'label.track.json'], ok=False)
assert 'camera type PANO is not tracked' in said and 'shuttle' in said and 'need no anchor' in said and not (root / 'onp' / 'label.track.json').exists(), said[-800:]
print('gfx_fixed ok: a caption on a panoramic camera of the shot\'s own is tracked without anchors and %s; a label there is refused by name' % how)
