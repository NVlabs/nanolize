# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The close look with pictures of its own (config pilot_close_render), on a small scene, on the CPU: the real probe
(kit/pilots/probe.py in Blender) and the real pilots.py around it.

A shot of 12 frames whose lock has proof frames 1, 6 and 12. A dial is in the picture on frames 8 to 10 only, a hand
on the first frames only, a post stands at the edge of the frame, a sleeve is there throughout. Without the key
the dial is never looked at (it covers no pixel of a proof frame) and the post is judged outside its frames. With
it the probe finds each element inside its own frames, renders its place there at the size of the film, and the
judges get that picture."""
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(tree / 'kit' / 'animatic'))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lib       # noqa: E402
import pilots    # noqa: E402
import closure   # noqa: E402
import draw      # noqa: E402

FF = lib.FF = str(Path.home() / 'bin' / 'ffmpeg')
tmp = Path(tempfile.mkdtemp(prefix='closure_crops-'))
lib.C.S = tmp / 's'
rd = lambda p: json.loads(Path(p).read_text())
# the kit as a node has it; in the tests' sandbox (no GPU) with the sandbox's stand-in for cuda_setup.py, which renders on the CPU
kit = tmp / 'kit'
shutil.copytree(tree / 'kit', kit, ignore=shutil.ignore_patterns('*.npy'))
cpu = Path.home() / 'work/harness/kit/cuda_setup.py'
if cpu.is_file():
    shutil.copyfile(cpu, kit / 'cuda_setup.py')
(tmp / 'setup.py').write_text('''
import bpy, sys
sc = bpy.context.scene
for o in list(sc.objects):
    bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 8
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 360, 100
sc.frame_start, sc.frame_end = 1, 12
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
sc.collection.objects.link(cam)
cam.location, cam.rotation_euler = (0, -8, 0), (1.5707963, 0, 0)
sc.camera = cam
def cube(name, loc, size):
    bpy.ops.mesh.primitive_cube_add(size=size, location=loc)
    o = bpy.context.object
    o.name = name
    return o
h = cube('HERO_Hand left', (-1.5, 0, 0), 1.0)
h.keyframe_insert('location', frame=1)
h.location.x = -30
h.keyframe_insert('location', frame=12)
cube('HERO_Sleeve', (1.5, 0, 0), 1.0)
cube('EDGE_Post', (2.7, 0, -0.9), 1.0)
cube('WALL_Clock', (0, 3, 1.5), .5)
k = cube('KNOB_Dial', (20, 0, .9), .8)
for f, x in ((1, 20), (6, 20), (7, 20), (8, 0.0), (9, .4), (10, .8), (11, 20), (12, 20)):
    k.location.x = x
    k.keyframe_insert('location', frame=f)
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
sun.data.energy = 4
sun.rotation_euler = (1.0, 0, 0.4)
sc.collection.objects.link(sun)
sc.world = bpy.data.worlds.new('w')
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--') + 1])
''')


def blender(*args):
    p = subprocess.run(['blender', '-b', *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    assert p.returncode == 0, p.stdout[-3000:]
    return p.stdout


def mean(path, box=None):
    """The mean of the 8-bit values of a picture, or of a part of it ([x0, y0, x1, y1] in pixels)."""
    vf = ['-vf', 'crop=%d:%d:%d:%d' % (box[2] - box[0], box[3] - box[1], box[0], box[1])] if box else []
    p = subprocess.run([FF, '-nostdin', '-v', 'error', '-i', str(path)] + vf + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=120)
    assert p.returncode == 0 and p.stdout, p.stderr[-300:]
    return sum(p.stdout) / len(p.stdout)


def size(path):
    return struct.unpack('>II', Path(path).read_bytes()[16:24])


def lock(name):
    out = tmp / 's' / ('lock_' + name) / 'work' / 'out'
    (out / 'check').mkdir(parents=True)
    cv = draw.Canvas(640, 360, (40, 40, 40))
    cv.rect(100, 60, 540, 300, (200, 150, 120))
    for f in (1, 6, 12):
        cv.save(str(out / 'check' / ('proof_f%03d.png' % f)))
    cv.save(str(out / 'check' / 'strip.png'))
    (out / 'check' / 'check.json').write_text(json.dumps(dict(blend_sha256=name)))
    shutil.copyfile(tmp / 'scene_s1.blend', out / 'scene_s1.blend')
    return out


def probe_task(name, files, cmd, **kw):
    """The probe task as a node runs it: Blender on the lock's file with the spec pilots.py wrote."""
    made.append((name, rd(files[0][0]), kw['minutes']))
    blender('--disable-autoexec', str(Path(kw['ro'][0].split(':')[0]) / 'scene_s1.blend'), '-t', '2', '--python-exit-code', '1', '-P',
            str(kit / 'pilots' / 'probe.py'), '--', str(files[0][0]), str(lib.C.S / name / 'work' / 'out' / 'probe'))


def passes(nm):
    kind = {'t0': 'contact', 't1': 'hand', 't2': 'other', 't3': 'body', 't4': 'hand'}[nm.split('_')[2]]
    return dict(accept='pass', reason='none', checks=[dict(id=c['id'], verdict='pass', note='none') for c in pilots.cards()[kind]['items']])


def no_sleep(s):
    raise AssertionError('waited')


blender('--factory-startup', '-t', '2', '--python-exit-code', '1', '-P', str(tmp / 'setup.py'), '--', str(tmp / 'scene_s1.blend'))
raw = dict(id='S1', frames=12, targets=[
    dict(part='KNOB_', risk='contact', what='the dial of the stove', window=[8, 10]), dict(part='HERO_Hand', risk='hand', what='the left hand'),
    dict(part='EDGE_Post', risk='other', what='the post at the edge', window=[2, 3]), dict(part='HERO_Sleeve', risk='body', what='the sleeve'),
    dict(part='HERO_Hand', risk='hand', what='the hand as it leaves', window=[10, 12]), dict(part='WALL_Clock', mode='direct', what='the clock')])
shot = pilots.extend(dict(shots=[raw]), dict(shots=[dict(id='S1', frames=12)]))['shots'][0]
assert len(shot['targets']) == 6, pilots.DROPPED
made = []
look = lambda run, out, cfg: pilots.close_look(run, [(shot, out)], [], cfg, task=probe_task, ask=lambda *a, **k: None, answer=passes, finished=lambda n: True,
                                               sleep=no_sleep, log=print)
CFG = dict(fable=True, pilot_close_wait_min=0)

# ---------------------------------------------------------------- without the key: the lock's three proof frames
plain = tmp / 'plain'
plain.mkdir()
look(plain, lock('S1a'), CFG)
p0 = lib.C.S / 'pilot_probe_S1a' / 'work' / 'out' / 'probe'
r0 = rd(p0 / 'probe.json')
assert not r0['errors'] and 'gpu' not in r0 and sorted(q.name for q in p0.iterdir()) == ['probe.json'], (r0['errors'], sorted(q.name for q in p0.iterdir()))
assert sorted(made[0][1]) == ['elements', 'optical', 'proofs', 'targets', 'width'] and made[0][2] == 6
assert r0['elements']['t0']['frame'] in (6, 12) and r0['elements']['t0']['box'] is None and r0['elements']['t2']['frame'] == 1
un = closure.gaps(plain, 'S1', 'S1a')          # what the ledger will say was not verified: the dial and the leaving hand not seen, the post at another moment
assert sorted(un) == ['unverified:S1:close_t0', 'unverified:S1:close_t2', 'unverified:S1:close_t4'], sorted(un)
assert 'covers no pixel' in un['unverified:S1:close_t0']['why'] and 'judged on frame 1, outside the frames 2 to 3' in un['unverified:S1:close_t2']['why'], un

# ---------------------------------------------------------------- with it: every element inside its frames, at the film's size
run = tmp / 'render'
run.mkdir()
look(run, lock('S1b'), dict(CFG, pilot_close_render=True, pilot_render_min=5))
spec = made[1][1]
assert (spec['render'], spec['full'], spec['render_s'], made[1][2]) == (True, [6], 300, 11), (spec, made[1][2])
p1 = lib.C.S / 'pilot_probe_S1b' / 'work' / 'out' / 'probe'
r1 = rd(p1 / 'probe.json')
assert not r1['errors'] and r1['gpu'], r1['errors']
e = r1['elements']
assert e['t0']['frame'] in (8, 9, 10) and e['t0']['picture'] == 'look_t0.png' and e['t1']['frame'] == 1 and e['t1']['picture'] == 'look_t1.png', (e['t0'], e['t1'])
assert e['t2']['frame'] in (2, 3) and e['t2']['picture'] == 'look_t2.png' and e['t3']['frame'] == 6 and 'picture' not in e['t3'], (e['t2'], e['t3'])
assert e['t4']['status'] == 'measured' and e['t4']['box'] is None and 'picture' not in e['t4'] and not [k for k in e if 'render_error' in e[k]], e['t4']
assert r1['targets'] == r0['targets'], 'the targets are measured as without the key'
for k in ('t0', 't1', 't2'):
    pic, (x0, y0, x1, y1), b = p1 / e[k]['picture'], e[k]['rendered'], e[k]['box']
    assert size(pic) == (640, 360), size(pic)                                   # a whole frame of the film's size
    # what pilots.crop cuts for this box lies inside what was rendered
    cw, ch = max((b[2] - b[0]) * 1.5, .12), max((b[3] - b[1]) * 1.5, .12)
    cx, cy = max(0.0, min(1 - cw, (b[0] + b[2]) / 2 - cw / 2)), max(0.0, min(1 - ch, (b[1] + b[3]) / 2 - ch / 2))
    assert x0 <= cx + 1e-9 and y0 <= cy + 1e-9 and cx + cw <= x1 + 1e-9 and cy + ch <= y1 + 1e-9 and 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1, (k, b, e[k]['rendered'])
    inside = mean(pic, [int(b[0] * 640), int(b[1] * 360), max(int(b[2] * 640), int(b[0] * 640) + 2), max(int(b[3] * 360), int(b[1] * 360) + 2)])
    far = [0, 300, 60, 360] if x0 > .15 or y1 < .8 else [0, 0, 60, 60]          # a corner of the frame that is not in the rendered part
    assert inside > 8 and mean(pic, far) < 1, (k, inside, mean(pic, far), e[k]['rendered'])
assert abs(e['t2']['rendered'][2] - 1.0) < 1e-9, 'an element at the edge of the frame: its place is kept inside the frame'
recs = pilots.load(run)['looks']['S1b']['close']
assert [recs[k]['status'] for k in sorted(recs)] == ['examined'] * 4 + ['not examined'] and 'covers no pixel' in recs['t4']['error'], recs['t4']
assert recs['t0']['frame'] == e['t0']['frame'] and recs['t3']['frame'] == 6 and mean(recs['t0']['picture']) > 8 and mean(recs['t2']['picture']) > 8
found = closure.look_of(run, 'S1', 'S1b')
assert all(found['close:S1:' + k]['verified'] for k in ('t0', 't1', 't2', 't3'))
un = closure.gaps(run, 'S1', 'S1b')
assert sorted(un) == ['unverified:S1:close_t4'] and 'covers no pixel' in un['unverified:S1:close_t4']['why'], un

# ---------------------------------------------------------------- no time for the pictures: what the proof frames say stands
spec = dict(spec, render_s=.000001)
(tmp / 'spec.json').write_text(json.dumps(spec))
blender('--disable-autoexec', str(tmp / 'scene_s1.blend'), '-t', '2', '--python-exit-code', '1', '-P', str(kit / 'pilots' / 'probe.py'), '--', str(tmp / 'spec.json'), str(tmp / 'late'))
r2 = rd(tmp / 'late' / 'probe.json')
same = lambda a, b: {k: v for k, v in a.items() if k != 'render_error'} == b
assert all('render_error' in r2['elements'][k] and same(r2['elements'][k], r0['elements'][k]) for k in ('t0', 't1', 't2')), r2['elements']
assert not list((tmp / 'late').glob('look_*.png')) and same(r2['elements']['t3'], r1['elements']['t3'])
print('with pilot_close_render: dial on frame %d, hand on frame 1, post on frame %d, each rendered in its place at the size of the film; '
      'the sleeve from the lock\'s middle frame; without it 2 of 5 elements are seen inside their frames, with it 4' % (e['t0']['frame'], e['t2']['frame']))
