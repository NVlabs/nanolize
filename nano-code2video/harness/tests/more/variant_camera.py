# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/samecam.py: the comparison that refuses a version of a shot whose camera is not the film's.

A copy of the shot is the same shot. A copy whose camera stands a millimetre elsewhere, whose lens is
half a millimetre longer, whose shot is a frame shorter, or whose shutter is another, is refused: exit code 1 and
the difference named with its frame. Without `shutter` in the protection list the last one passes; the camera is
compared whatever the list says. A copy with other objects in it (what a setting changes) is still the same shot.

With `resize` a copy that is the same shot is saved again at that size; one that is not, or a size of another
shape, leaves the file as it was."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _variant_util import blender  # noqa: E402

here = Path(__file__).resolve().parent
k = kit()
src = root / 'cove.blend'
blender('--factory-startup', '-P', here / '_cove.py', '--', src, 'small', 8, 320, 180)
(root / 'copies.py').write_text(r'''
import bpy, sys
src, folder = sys.argv[sys.argv.index('--') + 1:]


def save(name, change):
    bpy.ops.wm.open_mainfile(filepath=src)
    sc = bpy.context.scene
    change(sc)
    bpy.ops.wm.save_as_mainfile(filepath='%s/%s.blend' % (folder, name), compress=True)


def moved(sc):
    sc.camera.delta_location.x = 0.001              # a millimetre, at every frame


def longer(sc):
    sc.frame_set(1)
    sc.camera.data.lens += 0.5
    sc.camera.data.keyframe_insert('lens', frame=1)


def shorter(sc):
    sc.frame_end = 7


def shutter(sc):
    sc.render.motion_blur_shutter = 0.25


def other_things(sc):
    bpy.data.objects.remove(bpy.data.objects['AA_buoy'])
    bpy.data.objects['AA_fogbank'].hide_render = True


for name, change in (('same', lambda sc: None), ('moved', moved), ('longer', longer), ('shorter', shorter), ('shutter', shutter),
                     ('other_things', other_things)):
    save(name, change)
''')
blender('--factory-startup', '-P', root / 'copies.py', '--', src, root)


def compare(name, protect=('camera', 'shutter', 'focus'), **more):
    rep = root / (name + '.json')
    rep.unlink(missing_ok=True)
    log = blender('--disable-autoexec', root / (name + '.blend'), '-P', k / 'samecam.py', '--', src, json.dumps(dict(protect=list(protect), **more)), rep, ok=None)
    r = json.loads(rep.read_text())
    assert ('SAMECAM same' in log) == r['same'] and ('SAMECAM DIFFERENT' in log) != r['same'], log[-800:]
    return r


r = compare('same')
assert r['same'] and r['frames'] == 8 and r['groups'] == ['camera', 'shutter', 'focus'] and r['problems'] == [], r
r = compare('moved')
# at each of the 8 frames the camera differs, and so does what the renderer reads of it during the exposure: 16 differences, the first 12 named
assert not r['same'] and r['problems'][0].startswith('frame 1: camera differs') and r['problems'][-1] == '... 16 differences in all', r
assert sum('camera differs' in p for p in r['problems']) >= 6 and any('exposure differs' in p for p in r['problems']), r['problems']
assert compare('moved', tolerance=0.01)['same']                  # a tolerance is the caller's to give; the default is a millionth
r = compare('longer')
assert not r['same'] and any('camera differs' in p for p in r['problems']), r
r = compare('longer', protect=[])                                 # the camera is compared whatever the list says
assert not r['same'] and r['groups'] == ['camera'], r
r = compare('shorter')
assert not r['same'] and r['problems'][0].startswith('frame range or rate'), r
r = compare('shutter')
assert not r['same'] and any('shutter differs' in p for p in r['problems']), r
assert compare('shutter', protect=['camera', 'focus'])['same']
assert compare('other_things')['same']
r = compare('same', protect=['camera', 'scene.render.fps', 'camera.data.clip_end'])
assert r['same'] and r['paths'] == ['scene.render.fps', 'camera.data.clip_end'], r
r = compare('same', protect=['camera', 'the weather'])
assert not r['same'] and 'not a protectable value' in r['problems'][0], r

# a version asked for at another size: the same shot is saved again at that size, a different one is left as it is
import hashlib  # noqa: E402
from _variant_util import inspect  # noqa: E402
before = {n: hashlib.sha256((root / (n + '.blend')).read_bytes()).hexdigest() for n in ('other_things', 'moved')}
r = compare('other_things', resize=[160, 90])
assert r['same'] and r['resized'] == [160, 90] and r['was'] == [320, 180], r
assert r['blend_sha256'] == hashlib.sha256((root / 'other_things.blend').read_bytes()).hexdigest() != before['other_things']
assert inspect(root / 'other_things.blend', root)['render']['size'] == [160, 90] and not (root / 'other_things.blend1').exists()
r = compare('moved', resize=[160, 90])
assert not r['same'] and 'resized' not in r and hashlib.sha256((root / 'moved.blend').read_bytes()).hexdigest() == before['moved']
r = compare('same', resize=[100, 100])
assert not r['same'] and 'another shape' in r['problems'][-1], r
print('ok')
