# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The thresholds of the preview's check (qcact.EARLY), measured on a reel that a real Blender renders on a CPU as
kit/reel.py renders one: every fourth frame of a take of 96 frames and its last frame, 480 x 270, Cycles at 16
samples without a denoiser, with motion blur, JPEG quality 90.

The take is a keeper's room: boards on the floor, a rough wall, the camera travels slowly, a box crosses the floor
under the lamp. Five reels of it:

  clean     as rendered
  flash     the lamp is eight times as bright in one frame of the reel (frame 41)
  step      the lamp loses three quarters of its light at frame 61 and stays so
  black     one frame of the reel is black (frame 21)
  frozen    from frame 45 on the take is one picture

The kit's own thresholds are made for the farm's clean frames; what they say of the clean reel is printed. With
qcact.EARLY the clean reel has no finding, and each planted fault is found at its frames. The kit's step test
does not speak in a reel whose camera travels (the picture moves too far from one frame of the reel to the next):
the lamp that goes down is listed as two flashes that mirror each other, the frames before it up and the frames
after it down, and qcsort.mirror makes the one step of them, as qcact does for a preview. Sorted, a planned lamp
at frame 61 (or between two frames of the reel, at 59) explains that step, one at frame 50 does not.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import qcact   # noqa: E402
import qcsort  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix='qcact_early-'))
ff = str(Path.home() / 'bin/ffmpeg')
N, K = 96, 4
FRAMES = list(range(1, N + 1, K)) + [N]

(tmp / 'render.py').write_text('''
import bpy, math, sys
out = sys.argv[sys.argv.index('--') + 1]
N, K = %d, %d
bpy.ops.wm.read_factory_settings(use_empty=False)            # the cube, the camera and the lamp of a new file
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
sc = bpy.context.scene
r = sc.render
r.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 16
sc.cycles.use_denoising = False
r.resolution_x, r.resolution_y, r.resolution_percentage = 480, 270, 100
r.use_motion_blur = True
r.image_settings.file_format = 'JPEG'
r.image_settings.color_mode = 'RGB'
r.image_settings.quality = 90
r.use_persistent_data = True
sc.frame_start, sc.frame_end = 1, N


def surface(name, kind, scale, colours=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree.nodes.new(kind)
    t.inputs['Scale'].default_value = scale
    for k, v in (colours or {}).items():
        t.inputs[k].default_value = v
    m.node_tree.links.new(t.outputs['Color'], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    return m


bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -1))
bpy.context.object.data.materials.append(surface('boards', 'ShaderNodeTexChecker', 24, dict(Color1=(.5, .35, .2, 1), Color2=(.25, .18, .1, 1))))
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 8, 0), rotation=(math.pi / 2, 0, 0))
bpy.context.object.data.materials.append(surface('wall', 'ShaderNodeTexNoise', 3))
box, cam, lamp = bpy.data.objects['Cube'], bpy.data.objects['Camera'], bpy.data.objects['Light']
x0 = cam.location.x
for frame, x, dx in ((1, -3.0, 0.0), (N, 3.0, 1.0)):
    box.location.x = x
    box.keyframe_insert('location', index=0, frame=frame)
    cam.location.x = x0 + dx
    cam.keyframe_insert('location', index=0, frame=frame)
energy = lamp.data.energy


def render(f, path):
    sc.frame_set(f)
    r.filepath = path
    assert 'FINISHED' in bpy.ops.render.render(write_still=True)


frames = list(range(1, N + 1, K)) + [N]
for f in frames:
    render(f, '%%s/clean/f%%04d.jpg' %% (out, f))
lamp.data.energy = 8 * energy
render(41, out + '/flash_f0041.jpg')
lamp.data.energy = energy / 4
for f in frames:
    if f >= 61:
        render(f, '%%s/dim/f%%04d.jpg' %% (out, f))
''' % (N, K))
p = subprocess.run(['blender', '-b', '--factory-startup', '-t', '8', '--python-exit-code', '1', '-P', str(tmp / 'render.py'), '--', str(tmp)],
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
assert p.returncode == 0 and sorted(q.name for q in (tmp / 'clean').glob('*.jpg')) == ['f%04d.jpg' % f for f in FRAMES], p.stdout[-3000:]


def reel(name, change):
    d = tmp / name
    shutil.copytree(tmp / 'clean', d)
    change(d)
    return d


def black(d):
    subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=black:s=480x270', '-frames:v', '1', '-q:v', '3', str(d / 'f0021.jpg')], check=True)


def freeze(d):
    for f in FRAMES:
        if f > 45:
            shutil.copyfile(d / 'f0045.jpg', d / ('f%04d.jpg' % f))


reels = dict(clean=tmp / 'clean',
             flash=reel('flash', lambda d: shutil.copyfile(tmp / 'flash_f0041.jpg', d / 'f0041.jpg')),
             step=reel('step', lambda d: [shutil.copyfile(q, d / q.name) for q in (tmp / 'dim').glob('*.jpg')]),
             black=reel('black', black), frozen=reel('frozen', freeze))


def check(name, sets):
    out = tmp / ('qc_%s_%s' % (name, 'early' if sets else 'plain'))
    flags = [x for k, v in sorted(sets.items()) for x in ('--set', '%s=%r' % (k, float(v)))]
    q = subprocess.run([sys.executable, str(tree / 'kit/qc/qc.py'), 'shot', str(reels[name] / 'f[0-9]*.jpg'), str(out), '--name', 'S1', '--picture-only', '--no-sheet', *flags],
                       capture_output=True, text=True, timeout=300)
    rep = json.loads((out / 'qc.json').read_text()) if (out / 'qc.json').is_file() else None
    assert rep is not None, q.stderr[-1500:] + q.stdout[-1500:]
    found = []
    for f in rep['findings']:
        if f['severity'] == 'review' or f['kind'] == 'hold':          # what qcact reads of a preview
            a, b = (int(Path(n).stem[1:]) for n in f['files'])
            found.append(dict(f, shot='S1', shot_frames=[a, b]))
    return found


def show(found):
    return [(f['kind'], f['shot_frames'], {k: v for k, v in (f.get('measure') or {}).items() if k in ('z', 'codes', 'tiles', 'run', 'mean')}) for f in found]


plain = {name: check(name, {}) for name in reels}
early = {name: check(name, qcact.EARLY) for name in reels}
for name in reels:
    print('%-7s kit\'s own thresholds: %s' % (name, show(plain[name])))
    print('%-7s qcact.EARLY:          %s' % (name, show(early[name])), flush=True)
kinds = lambda found, a, b: sorted(f['kind'] for f in found if f['shot_frames'] == [a, b])     # noqa: E731
assert early['clean'] == [], 'the clean reel must have no finding'
assert set(kinds(early['flash'], 41, 41)) & {'flash', 'colour_flash'} and all(f['shot_frames'] == [41, 41] for f in early['flash']), show(early['flash'])
pair = sorted((f['shot_frames'], f['kind'], f['measure']['codes'] > 0) for f in early['step'])
assert pair == [([53, 57], 'flash', True), ([61, 65], 'flash', False)], show(early['step'])       # what the kit says of a step in a reel that moves
early['step'] = qcsort.mirror(early['step'], K)
assert kinds(early['step'], 57, 61) == ['step'] and len(early['step']) == 1 and abs(early['step'][0]['measure']['codes']) > 30, show(early['step'])
for name in ('clean', 'flash', 'black', 'frozen'):
    assert show(qcsort.mirror(early[name], K)) == show(early[name]), name       # nothing else is touched
assert 'black_frame' in kinds(early['black'], 21, 21), show(early['black'])
assert [(f['kind'], f['shot_frames']) for f in early['frozen']] == [('hold', [45, 96])], show(early['frozen'])
print('measured: with qcact.EARLY the clean reel has no finding (the kit\'s own thresholds give %d); a flash, a step, a black frame and a '
      'frozen passage are each found at their frames' % len(plain['clean']))

# the same findings against a plan, with the margin a reel of every fourth frame gets (qcact: qc_margin + every - 1)
margin = qcsort.MARGIN + K - 1
for frame, verdict in ((61, 'explained'), (59, 'explained'), (50, 'unexplained')):
    con = dict(shots=[dict(id='S1', frames=N, events=[dict(frame=frame, what='the keeper turns the lamp down')])])
    f, = qcsort.sort([dict(x) for x in early['step']], qcsort.planned(con), margin)
    assert f['verdict'] == verdict, (frame, f)
con = dict(shots=[dict(id='S1', frames=N, events=[dict(frame=41, what='lightning outside the window')])])
assert all(f['verdict'] == 'explained' for f in qcsort.sort([dict(x) for x in early['flash']], qcsort.planned(con), margin))
con = dict(shots=[dict(id='S1', frames=N, events=[dict(frame=45, what='the keeper stops and everything stands still', shows='hold', span=[45, N])])])
assert all(f['verdict'] == 'explained' for f in qcsort.sort([dict(x) for x in early['frozen']], qcsort.planned(con), margin))
print('sorted: a planned lamp at the step (or between two frames of the reel) explains it, one ten frames away does not; planned lightning and a planned standstill explain theirs')
print('PASS')
