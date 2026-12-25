# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Inside Blender, for cam_presets.py: what kit/camlike.py sets on a camera and what it leaves alone. CPU, small pictures.

    blender -b --factory-startup -P _cam_blend.py -- TREE WORKDIR
Every check is an assert; the last line printed is `CAM BLEND OK`."""
import json
import math
import os
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

tree, work = sys.argv[sys.argv.index('--') + 1:][:2]
sys.path.insert(0, os.path.join(tree, 'kit'))
import camlike as cl  # noqa: E402
import cammount  # noqa: E402
import idpass  # noqa: E402
import tremble  # noqa: E402

W, H, FPS, N = 192, 108, 24, 48
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
r, c = sc.render, sc.cycles
r.engine = 'CYCLES'
c.device = 'CPU'
c.samples = 2
c.use_denoising = False
r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
r.fps, r.fps_base = FPS, 1.0
sc.frame_start, sc.frame_end = 1, N
world = bpy.data.worlds.new('w')
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs[0].default_value = (1, 1, 1, 1)
bg.inputs[1].default_value = 0.0
sc.world = world
cam = bpy.data.objects.new('CAM_S1', bpy.data.cameras.new('CAM_S1'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (0.0, 0.0, 1.5)
cam.rotation_euler = (math.radians(90), 0.0, 0.0)                 # looks along +Y, up is +Z
cam.keyframe_insert('location', frame=1)                          # a move of its own, which nothing here may touch
cam.location.x = 0.4
cam.keyframe_insert('location', frame=N)
sc.frame_set(1)
bpy.context.view_layer.update()


def pose():
    out = []
    for f in (1, N // 2, N):
        sc.frame_set(f)
        out.append([round(v, 6) for row in cam.matrix_world for v in row])
    sc.frame_set(1)
    return out, sorted((fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in (cl._fcurves(cam) or []))


def optics():
    """What the lock protects under camera, shutter, aperture and focus."""
    d = cam.data
    return dict(type=d.type, lens=round(d.lens, 5), pano=d.panorama_type, fov=round(d.fisheye_fov, 6), k=[round(getattr(d, 'fisheye_polynomial_k%d' % i), 9) for i in range(5)],
                dof=[bool(d.dof.use_dof), round(d.dof.aperture_fstop, 5), round(d.dof.focus_distance, 5)],
                shutter=[bool(r.use_motion_blur), round(r.motion_blur_shutter, 6), r.motion_blur_position, c.rolling_shutter_type,
                         round(c.rolling_shutter_duration, 6) if c.rolling_shutter_type != 'NONE' else None])      # the line time counts only while it rolls


def layer():
    return sorted(n.name for n in sc.node_tree.nodes if n.name.startswith('FILM_lens')) if sc.use_nodes and sc.node_tree else []


def picture(path):
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    buf = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape(h, w, 4)[::-1, :, :3]


def render(name, frame=1, comp=True):
    keep = r.use_compositing, r.use_motion_blur
    r.use_compositing = comp
    r.use_motion_blur = False
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'PNG', 'RGB', '8'
    sc.frame_set(frame)
    r.filepath = os.path.join(work, name)
    bpy.ops.render.render(write_still=True)
    r.use_compositing, r.use_motion_blur = keep
    return picture(r.filepath)


POSE = pose()

# ---------------------------------------------------------------- every kind sets what it says
for kind, k in cl.KINDS.items():
    rec = cl.apply(sc, cam, kind, light='overcast')
    d = cam.data
    assert json.loads(sc[cl.PROP])['kind'] == kind and d['camlike'] == kind and rec['camera'] == 'CAM_S1'
    assert abs(d.lens - k['lens_mm']) < 1e-4 and rec['lens']['lens_mm'] == k['lens_mm'], (kind, d.lens)
    if k['correct'] >= 0.999:
        assert d.type == 'PERSP' and rec['lens']['type'] == 'PERSP' and abs(rec['lens']['hfov_deg'] - 2 * math.degrees(math.atan(18.0 / k['lens_mm']))) < 0.02
    else:
        fit = cl.lens_fit(k['lens_mm'], k['bend'], k['correct'], 36.0, 36.0 * H / W)
        assert d.type == 'PANO' and d.panorama_type == 'FISHEYE_LENS_POLYNOMIAL' and rec['lens']['type'] == 'PANO', kind
        assert all(abs(getattr(d, 'fisheye_polynomial_k%d' % i) - fit['k'][i]) < 1e-7 for i in range(5)) and d.fisheye_polynomial_k1 < 0, kind
        assert d.fisheye_fov >= math.radians(rec['lens']['dfov_deg']) and rec['lens']['hfov_deg'] == fit['hfov_deg'] > 100 and rec['lens']['fit_error_deg'] < 0.05
    n = k['fnumber'] * 36.0 / k['sensor_mm']
    hyper = (k['lens_mm'] ** 2 / (n * 0.030) + k['lens_mm']) / 1000.0
    assert d.dof.use_dof and d.dof.focus_object is None and abs(d.dof.aperture_fstop - n) < 1e-4 and abs(d.dof.focus_distance - hyper) < 1e-4, (kind, 'deep, fixed focus')
    assert n >= 6 and 0.1 < rec['focus']['sharp_from_m'] < 0.6 * hyper + 0.01 and rec['focus']['sharp_to_m'] is None, (kind, rec['focus'])
    rule = cl.shutter_rule(kind, 'overcast', FPS)
    assert r.use_motion_blur and abs(r.motion_blur_shutter - rule['shutter']) < 1e-5 and r.motion_blur_position == 'CENTER', (kind, r.motion_blur_shutter)
    assert c.rolling_shutter_type == 'NONE' and rec['roll'] is None and rec['shutter']['by'] == 'light' and rec['shutter']['light_by'] == 'given'
    assert abs(rec['shutter']['time_s'] - rule['time_s']) < 1e-6 and rec['shutter']['gain'] == rule['gain']
    names = layer()
    assert cl.GAIN in names and 'FILM_lens_in' in names and 'FILM_lens_out' in names and rec['layer']['nodes'] == len(names) > 20, (kind, len(names))
    assert sc.node_tree.nodes[cl.GAIN].inputs[1].default_value == 0.0 and cl.keyed(sc) == [] and sc.view_settings.view_transform == 'Standard'
    assert rec['exposure']['tau_bright'] == k['exposure']['tau_bright'] and rec['process'] == k['process']
    assert pose() == POSE, (kind, 'the camera was moved')
    assert kind in rec['say'] and 'CAM_S1' in rec['say']
print('kinds ok')

# a second call replaces the first; nothing is left double
cl.apply(sc, cam, 'action', light='overcast')
first = layer()
cl.apply(sc, cam, 'action', light='overcast')
assert layer() == first and len([n for n in sc.node_tree.nodes if n.name.startswith(cl.GAIN)]) == 1
ACTION = optics()

# ---------------------------------------------------------------- each piece can be given
rec = cl.apply(sc, cam, 'action', fov_deg=140, correct=0.0, light='day', roll=True, process=dict(noise=0.0, floor=0.0), exposure=dict(stops=(-1.0, 1.0)))
assert abs(rec['lens']['hfov_deg'] - 140) < 0.05 and abs(cam.data.lens - 36.0 / math.radians(140)) < 0.01, rec['lens']
rule = cl.shutter_rule('action', 'day', FPS)
read = 0.016 * FPS
assert c.rolling_shutter_type == 'TOP' and abs(r.motion_blur_shutter - (rule['shutter'] + read)) < 1e-5, 'the read-out comes on top of the exposure time'
assert abs(c.rolling_shutter_duration - rule['shutter'] / (rule['shutter'] + read)) < 1e-4 and rec['roll']['on'] and rec['roll']['readout_ms'] == 16.0
assert rec['exposure']['stops'] == [-1.0, 1.0] and not [n for n in layer() if 'noise' in n], 'no noise asked, no noise nodes'
rec = cl.apply(sc, cam, 'action', shutter=0.5)                    # a shutter the contract names: kept to the digit
assert r.use_motion_blur and r.motion_blur_shutter == 0.5 and rec['shutter']['by'] == 'given' and rec['shutter']['gain'] == 1.0 and c.rolling_shutter_type == 'NONE'
rec = cl.apply(sc, cam, 'action', shutter=0.5, roll=20)
assert r.motion_blur_shutter == 0.5 and c.rolling_shutter_type == 'TOP' and abs(c.rolling_shutter_duration - (0.5 - 0.020 * FPS) / 0.5) < 1e-4
r.use_motion_blur = False
rec = cl.apply(sc, cam, 'action', shutter='keep')
assert r.use_motion_blur is False and rec['shutter']['by'] == 'kept'
rec = cl.apply(sc, cam, 'action', light='overcast', process=False)
assert cl.GAIN in layer() and len(layer()) < len(first) and not [n for n in layer() if 'noise' in n or 'sharp' in n or 'veil' in n or 'bloom' in n]
rec = cl.apply(sc, cam, 'action', light='overcast', layer=False)
assert layer() == [] and rec['layer'] is None, 'no layer asked: none left from the call before either'
rec = cl.apply(sc, cam, 'action', light='overcast', view=None, focus_m=0.3)
assert abs(cam.data.dof.focus_distance - 0.3) < 1e-6 and rec['focus']['sharp_to_m'] is not None and rec['focus']['sharp_from_m'] < 0.3
for bad in (dict(kind='film'), dict(kind='action', protect=('lens',)), dict(kind='action', exposure=dict(speed=1))):
    try:
        cl.apply(sc, cam, **bad)
        raise SystemExit('apply took %r' % (bad,))
    except ValueError:
        pass
assert pose() == POSE
print('pieces ok')

# ---------------------------------------------------------------- what an earlier decision fixed is left alone
cl.apply(sc, cam, 'action', light='overcast')
assert optics() == ACTION, (optics(), ACTION)
cam.data.dof.focus_distance = 3.3
cam.data.keyframe_insert('dof.focus_distance', frame=1)           # a value some other program drives
held = optics()
rec = cl.apply(sc, cam, 'dash', light='night', roll=True, protect=('camera', 'shutter', 'aperture', 'focus'))
assert optics() == held and len(rec['skipped']) == 3 and rec['kind'] == 'dash', rec['skipped']
assert rec['lens']['lens_mm'] == 16.0 and rec['shutter']['light'] == 'overcast' and rec['process'] == cl.KINDS['dash']['process'], 'the record keeps saying what the file has'
assert [fc.data_path for fc in cl._fcurves(cam.data)] == ['dof.focus_distance']
rec = cl.apply(sc, cam, 'dash', light='night', protect=('shutter',))
assert optics()['shutter'] == held['shutter'] and optics()['lens'] == 17.0 and rec['focus']['pulls_removed'] == 1
assert not list(cl._fcurves(cam.data) or []), 'a small camera does not pull focus'
assert pose() == POSE
print('protect ok')

# ---------------------------------------------------------------- the true projection of a bent lens
cl.apply(sc, cam, 'action', light='overcast', process=False)
cam.data.dof.use_dof = False
mat = bpy.data.materials.new('glow')
mat.use_nodes = True
mat.node_tree.nodes.clear()
em = mat.node_tree.nodes.new('ShaderNodeEmission')
em.inputs['Strength'].default_value = 50.0
mo = mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
mat.node_tree.links.new(em.outputs[0], mo.inputs['Surface'])
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, segments=24, ring_count=12)
ball = bpy.context.object
ball.data.materials.append(mat)
sc.frame_set(1)
seen = []
for name, p in (('axis', (0.0, 4.0, 1.5)), ('right', (2.6, 3.0, 1.5)), ('up-left', (-2.0, 3.0, 2.9)), ('low-right', (3.4, 2.6, 0.3)), ('edge', (3.84, 3.0, 1.5))):
    ball.location = p
    bpy.context.view_layer.update()
    y = render('ball.png', 1, comp=False).sum(2)
    ys, xs = np.nonzero(y > 0.5 * y.max())
    assert len(xs) >= 3, (name, 'the ball is not in the picture')
    got = ((xs.mean() + 0.5) / W, 1 - (ys.mean() + 0.5) / H)
    v = cl.to_view(sc, cam, p)
    old = world_to_camera_view(sc, cam, Vector(p))
    assert abs(got[0] - v.x) * W < 1.6 and abs(got[1] - v.y) * H < 1.6, (name, got, tuple(v))
    assert abs(v.z - old.z) < 1e-6
    seen.append((name, abs(v.x - old.x) * W))
assert seen[0][1] < 0.01 and seen[-1][1] > 15, ('where a straight lens would put the same points', seen)
assert tuple(world_to_camera_view(sc, cam, Vector((3.84, 3.0, 1.5))))[0] > 1.0 > cl.to_view(sc, cam, (3.84, 3.0, 1.5)).x, 'in the picture, where a straight lens would not have it'
# The lens-shift coordinates of a polynomial camera differ from the perspective convention.
cam.data.shift_x, cam.data.shift_y = .15, -.10
ball.location = (0, 4, 1.5)
bpy.context.view_layer.update()
y = render('shift.png', 1, comp=False).sum(2)
ys, xs = np.nonzero(y > .5 * y.max())
v = cl.to_view(sc, cam, ball.location)
assert len(xs) > 2 and abs(xs.mean() + .5 - v.x * W) < 1.6 and abs(ys.mean() + .5 - (1 - v.y) * H) < 1.6
cam.data.shift_x = cam.data.shift_y = 0.
bpy.data.objects.remove(ball, do_unlink=True)
cl.apply(sc, cam, 'phone', light='overcast', process=False)
assert tuple(cl.to_view(sc, cam, (1.0, 4.0, 2.0))) == tuple(world_to_camera_view(sc, cam, Vector((1.0, 4.0, 2.0)))), 'a straight lens: the usual projection'
assert abs(tremble.frame_angle(cam) - 36.0 / 26.0) < 1e-6
cl.apply(sc, cam, 'action', light='overcast')
assert abs(tremble.frame_angle(cam) - 36.0 / 16.0) < 1e-6, 'a tremble on a bent lens is sized by its focal length at the centre'
aim = bpy.data.objects.new('aim', None)
sc.collection.objects.link(aim)
con = cam.constraints.new('TRACK_TO')
con.target = aim
tr = tremble.bake(cam, 8, seed=1, location=False, peak_px=5, samples=True)
assert 'lens shift' in tr['how']
keys = {fc.data_path: fc for fc in cl._fcurves(cam.data) if fc.data_path in ('shift_x', 'shift_y')}
peak = max(math.hypot(W * keys['shift_x'].evaluate(t), H * keys['shift_y'].evaluate(t)) for t in tr['samples']['frame'])
assert abs(peak - 5) < .01, peak
tremble.clear(cam)
cam.constraints.remove(con)
# a tremble on the bent lens, measured back from the file in a camera person's units; taken off again, the camera is where it was
tremble.bake(cam, N, seed=5, preset='ground', strength=8.0)
m = cammount.of_file(sc, cam)
assert m['source'] == dict(kind='file', camera='CAM_S1', carrier=None, frames=[1, N], sub=4, lens_mm=16.0), m['source']
assert m['samples'] == 4 * (N - 1) + 1 and m['rate'] == 4.0 * FPS and abs(m['deg_per_width'] - math.degrees(36.0 / 16.0)) < 1e-6
assert 0.05 < m['updown']['fast_rms_deg'] < 1.5 and 0.02 < m['across']['fast_rms_deg'] < 1.5 and 'roll' in m, (m['updown'], m['across'])
assert abs(m['updown']['fast_rms_height'] - m['updown']['fast_rms_deg'] / (m['deg_per_width'] * H / W)) < 1e-4 and 'degrees RMS' in m['say']
tremble.clear(cam)
assert pose() == POSE and cammount.of_file(sc, cam)['updown']['fast_rms_deg'] < 1e-6, 'without the tremble the camera does not turn'
print('projection ok')

# ---------------------------------------------------------------- the exposure follows the picture, as plain keys
bg.inputs[1].default_value = 0.02                                 # a dark place, then from frame 9 a bright one
bg.inputs[1].keyframe_insert('default_value', frame=8)
bg.inputs[1].default_value = 1.44
bg.inputs[1].keyframe_insert('default_value', frame=9)
for fc in cl._fcurves(world.node_tree):
    for kp in fc.keyframe_points:
        kp.interpolation = 'CONSTANT'
cl.apply(sc, cam, 'action', light='overcast')
before = (optics(), r.resolution_percentage, c.samples, r.use_compositing, r.use_motion_blur, r.filepath, r.image_settings.file_format, sc.frame_current,
          r.use_persistent_data, c.use_denoising)
got = cl.expose(sc, every=4, width=48, samples=1)
assert (optics(), r.resolution_percentage, c.samples, r.use_compositing, r.use_motion_blur, r.filepath, r.image_settings.file_format, sc.frame_current,
        r.use_persistent_data, c.use_denoising) == before, 'metering left a render setting changed'
assert pose() == POSE
keys = cl.keyed(sc)
assert got['by'] == 'renders' and got['metered'] == 13 + got['refined'] and 0 <= got['refined'] <= 13 and got['frames'] == [1, N] and len(keys) == N and [k[0] for k in keys] == list(range(1, N + 1))
st = dict(keys)
ex = cl.KINDS['action']['exposure']
assert st[1] == 3.0 and st[N] <= -2.8 and all(st[f + 1] <= st[f] for f in range(1, N)), ('dark, then bright: the exposure comes down', st[1], st[N])
assert max(st[f] - st[f + 1] for f in range(1, N)) <= 6.0 * (1 - math.exp(-1 / (FPS * ex['tau_bright']))) + ex['step'] + 1e-6
fcs = [fc for fc in cl._fcurves(sc.node_tree) if fc.data_path == 'nodes["%s"].inputs[1].default_value' % cl.GAIN]
assert len(fcs) == 1 and len(fcs[0].modifiers) == 0 and fcs[0].driver is None and all(kp.interpolation == 'LINEAR' for kp in fcs[0].keyframe_points)
assert not (sc.node_tree.animation_data.drivers or []) and json.loads(sc[cl.PROP])['keyed']['metered'] == got['metered']
assert pose() == POSE, 'the keys are on the layer, not on the camera'
given = cl.expose(sc, wanted={1: 2.0, 24: -1.0, N: -1.0}, start=0.0)
st = dict(cl.keyed(sc))
assert given['by'] == 'given' and st[1] == 0.0 and st[2] > 0.0 and st[N] < -0.8 and len(cl.keyed(sc)) == N, 'given values, and the exposure the shot starts with'
cl.apply(sc, cam, 'action', light='overcast')
assert cl.keyed(sc) == [], 'a camera that is set up again starts without the keys of the one before'
try:
    bpy.context.scene.use_nodes = False
    cl.expose(sc)
    raise SystemExit('expose ran without a layer')
except ValueError:
    sc.use_nodes = True
cl.expose(sc, every=4, width=48, samples=1)


# the same from the lock's reel (check/reel.json, check/reel/fNNNN.jpg). The reel shows the picture as the file exposes
# it, so what its meter still wants comes on top of the keys the file has.
def reel(name, frames):
    """A stand-in of the lock's reel of this shot: small JPEG frames rendered with the layer, and reel.json."""
    folder = os.path.join(work, name)
    os.makedirs(os.path.join(folder, 'reel'))
    keep = r.use_motion_blur, r.image_settings.file_format
    r.use_motion_blur = False
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.quality = 'JPEG', 'RGB', 90
    for f in frames:
        sc.frame_set(f)
        r.filepath = os.path.join(folder, 'reel', 'f%04d.jpg' % f)
        bpy.ops.render.render(write_still=True)
    r.use_motion_blur, r.image_settings.file_format = keep
    with open(os.path.join(folder, 'reel.json'), 'w') as fh:
        json.dump(dict(frames=frames, every=4, size=[W, H]), fh)
    return folder


at_rest = dict(cl.keyed(sc))
FR = sorted(set(list(range(1, N + 1, 4)) + [N]))
again = cl.expose(sc, reel=reel('check1', FR))
st = dict(cl.keyed(sc))
print('reel of the exposed file: frame 1 %+.2f (was %+.2f), frame %d %+.2f (was %+.2f)' % (st[1], at_rest[1], N, st[N], at_rest[N]), flush=True)
assert again['by'] == 'reel' and again['metered'] == len(FR) and again['every'] is None and len(st) == N, again
assert abs(st[1] - at_rest[1]) < 0.8 and abs(st[N] - at_rest[N]) < 0.8, 'a reel of a file whose exposure follows asks for about the same again'
cl.expose(sc, wanted={1: 0.0, N: 0.0}, start=0.0)                 # the file as lit, without an exposure of its own
assert max(abs(v) for v in dict(cl.keyed(sc)).values()) < 1e-6
flat = cl.expose(sc, reel=reel('check2', FR))
st = dict(cl.keyed(sc))
print('reel of the file as lit: frame 1 %+.2f, frame %d %+.2f' % (st[1], N, st[N]), flush=True)
assert flat['by'] == 'reel' and st[1] > 1.5 and st[N] < -1.5, 'a reel of the file as lit: up in the dark, down in the bright'
assert json.loads(sc[cl.PROP])['keyed']['by'] == 'reel' and pose() == POSE
cl.expose(sc, every=4, width=48, samples=1)

# a pane in front of the lens: the camera's, seen by the camera only, and no surface for the count of what is seen
p = cl.pane(sc, cam, dust=0.4, smear=0.3, arcs=[(0.0, -0.45, 0.15, 0.6, 20, 160)], seed=3)
p = cl.pane(sc, cam, dust=0.4, smear=0.3, arcs=[(0.0, -0.45, 0.15, 0.6, 20, 160)], seed=3)
ob = bpy.data.objects[p['object']]
assert [o.name for o in bpy.data.objects if o.name.startswith('CAMPANE')] == ['CAMPANE'] and ob.parent == cam and ob.get('c2v_before_lens') == 1
assert not (ob.visible_shadow or ob.visible_diffuse or ob.visible_glossy or ob.visible_transmission) and ob.visible_camera
assert pose() == POSE and optics() == before[0]
far = render('pane.png', N)
assert far.mean() > 0.05, 'the picture through the pane is not black'

# ---------------------------------------------------------------- the file, saved and opened again without Python
path = os.path.join(work, 'cam.blend')
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
sc = bpy.context.scene
cam, r, c = sc.camera, sc.render, sc.cycles
assert len(cl.keyed(sc)) == N and optics() == before[0]
chk = cl.check(sc, cam, dict(camera_kind='action'))
assert chk['ok'] is True and chk['exposure_keys'] == N and chk['layer'] and chk['lens']['type'] == 'PANO', chk
bad = cl.check(sc, cam, dict(camera_kind='dash'))
assert bad['ok'] is False and 'action' in bad['why']
st = dict(cl.keyed(sc))
dark, bright = render('f02.png', 2), render('f48.png', N)        # 0.02 at +3 stops and 1.44 at about -3: nearly the same picture
lin = lambda d: float(np.where(d <= 0.04045, d / 12.92, ((d + 0.055) / 1.055) ** 2.4).mean())      # noqa: E731
assert 0.4 < lin(bright) / lin(dark) < 2.5, ('the keyed exposure is in the render', lin(dark), lin(bright), st[2], st[N])
plain = lin(render('f48_plain.png', N, comp=False)) / max(lin(render('f02_plain.png', 2, comp=False)), 1e-9)
assert plain > 20, ('without the layer the two frames are far apart', plain)
cam.data.dof.use_dof = False
assert cl.check(sc, cam, dict(camera_kind='action'))['ok'] is False
cam.data.dof.use_dof = True

# what the farm's look path does with such a file: the whole layer goes, the record goes into the shot's JSON
sys.path.insert(0, tree)
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lookfarm  # noqa: E402
farm = os.path.join(work, 'farm')
os.makedirs(farm)
shot = lookfarm.open_shot(sc, farm, 'S1')
assert shot['lens_nodes_left'] == 0 and shot['lens_nodes_removed'] > 20 and layer() == [] and shot['camlike']['kind'] == 'action', shot
assert json.load(open(os.path.join(farm, 'exr', 'S1.json')))['camlike']['exposure']['tau_bright'] == 0.35
sys.path.insert(0, os.path.join(tree, 'kit', 'lensfilm'))
import lensfilm  # noqa: E402
assert lensfilm.camera_of(lensfilm.load_look(None), shot)['kind'] == 'action'

# the count of what a camera sees leaves the pane out
idpass.prepare(sc)
assert bpy.data.objects['CAMPANE'].hide_render is True
print('CAM BLEND OK')
