# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Graphics on the picture: positions from the saved camera agree with rendered pixels, also behind the film
look's lens; a cue that cannot be read is refused; printing changes the plate only where the graphics are."""
import math
import shutil

import numpy as np

from _gfx import BROWSER, FONT, FONT_LICENCE, blend, flat_png, py, read, root, run, tree, write

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import gfxlib
import onpic

W, H, N = 960, 540, 60
MAKE = r'''
import bpy, sys, math
out, lens = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = %d, %d, 100
sc.frame_start, sc.frame_end = 1, %d
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'; sc.cycles.samples = 8; sc.cycles.use_denoising = False
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
cam = bpy.data.objects.new('CAM', bpy.data.cameras.new('CAM'))
sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 35; cam.data.shift_x = 0.05; cam.data.sensor_fit = 'AUTO'
cam.rotation_euler = (math.radians(90), 0, 0)
for f, x in ((1, -1.0), (%d, 1.0)):                      # the camera travels: every frame has another projection
    cam.location = (x, -10, 2); cam.keyframe_insert('location', frame=f)
for fc in cam.animation_data.action.fcurves:
    for k in fc.keyframe_points: k.interpolation = 'LINEAR'
glow = bpy.data.materials.new('glow'); glow.use_nodes = True
n = glow.node_tree.nodes['Principled BSDF']
n.inputs['Emission Color'].default_value = (1, 1, 1, 1); n.inputs['Emission Strength'].default_value = 30
dark = bpy.data.materials.new('dark'); dark.use_nodes = True
dark.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0, 0, 0, 1)
def ball(name, loc, r=0.12):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=32, ring_count=16)
    o = bpy.context.object; o.name = name; o.data.materials.append(glow); return o
ball('DOT', (1.5, 0, 1.0)); ball('EDGE', (3.2, 0, 4.2)); ball('LOW', (-2.6, 0, 0.2))
bpy.ops.mesh.primitive_plane_add(size=1.2, location=(1.5, -2, 1.0), rotation=(math.radians(90), 0, 0))
pane = bpy.context.object; pane.name = 'PANE'; pane.visible_camera = False      # stands in front, is not rendered: hides nothing
bpy.ops.mesh.primitive_cube_add(size=2.0, location=(1.5, -4, 30))
blk = bpy.context.object; blk.name = 'BLOCK'; blk.data.materials.append(dark)
blk.keyframe_insert('location', frame=40)
blk.location = (1.5, -4, 1.0); blk.keyframe_insert('location', frame=41)        # from frame 41 on it hides DOT
for fc in blk.animation_data.action.fcurves:
    for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
if lens == 'lens':                                         # the film look's own lens, stronger than a film would use
    sys.path.insert(0, sys.argv[sys.argv.index('--') + 3]); import filmlook
    filmlook.lens(sc, grain=0, halation=0, softness=0, chromatic=0, distortion=-0.05, vignette=0)
    assert sc.node_tree.nodes.get('FILM_lens_glass') is not None
    sc.render.compositor_device = 'CPU'
bpy.ops.wm.save_as_mainfile(filepath=out + '.blend')
for f in (1, 30):
    sc.frame_set(f); sc.render.filepath = out + '_%%04d.png' %% f
    bpy.ops.render.render(write_still=True)
''' % (W, H, N, N)
plain, bent = root / 'plain', root / 'bent'
blend(MAKE, plain, 'none', tree / 'kit')
blend(MAKE, bent, 'lens', tree / 'kit')
spec = dict(shot='S1', size=[W, H], frames=N, says='which light is the relay',
            anchors=dict(centre=dict(object='DOT', local=[0, 0, 0], ray=False), front=dict(object='DOT', local=[0, -0.12, 0]),
                         edge=dict(object='EDGE', local=[0, 0, 0], ray=False), low=dict(object='LOW', local=[0, 0, 0], ray=False),
                         gated=dict(object='DOT', local=[0, -0.12, 0], show=[[5, 10]]), unseen=dict(object='PANE', local=[0, 0, 0])))
sp = write(root / 'onp' / 'S1.json', spec)
O = tree / 'kit' / 'onpicture' / 'onpic.py'
out = run([py, O, 'track', str(plain) + '.blend', sp, root / 'onp' / 'S1.track.json'])
assert 'TRACK OK' in out, out
track_s = out.split('TRACK OK: ')[1].split(';')[0].strip()
tr = read(root / 'onp' / 'S1.track.json')
assert tr['size'] == [W, H] and tr['frames_n'] == N and 'lens' not in tr


def centroid(png, pt, r=40):
    """Centre of the bright pixels near a point (x, y from the upper left, pixel centres at .5)."""
    px = gfxlib.pixels(png, alpha=False).max(axis=2)
    x0, y0 = int(max(0, pt[0] - r)), int(max(0, pt[1] - r))
    part = px[y0:int(min(H, pt[1] + r)), x0:int(min(W, pt[0] + r))]
    ys, xs = np.nonzero(part > 0.5)
    assert len(xs) > 20, 'no bright disc near %s in %s' % (pt, png)
    return x0 + xs.mean() + .5, y0 + ys.mean() + .5


def off(png, pt):
    cx, cy = centroid(png, pt)
    return math.hypot(cx - pt[0], cy - pt[1])


A = lambda t, f, n: t['frames'][str(f)]['anchors'][n]            # noqa: E731
worst = 0.0
for f, name in ((1, 'centre'), (1, 'edge'), (1, 'low'), (30, 'centre'), (30, 'low')):
    a = A(tr, f, name)
    err = off('%s_%04d.png' % (plain, f), (a['x'], a['y']))
    worst = max(worst, err)
    assert err < 0.75, 'frame %d %s: the track is %.2f px from the rendered disc' % (f, name, err)
# negative control: the measure would see a wrong track (the position of another frame is more than 20 px away)
a1, a30 = A(tr, 1, 'centre'), A(tr, 30, 'centre')
assert math.hypot(a1['x'] - a30['x'], a1['y'] - a30['y']) > 20
# why a point is not usable, frame by frame
assert A(tr, 1, 'front')['visible'] and A(tr, 40, 'front')['visible'] and A(tr, 41, 'front')['reason'] == 'occluded by BLOCK'
assert not A(tr, 60, 'front')['visible'] and A(tr, 1, 'gated')['reason'] == 'gated' and A(tr, 7, 'gated')['visible']
assert A(tr, 1, 'unseen')['reason'] == 'hidden' and A(tr, 50, 'centre')['visible'], 'ray: false must skip the occlusion test'
# the bent picture: by default the track follows the lens node of the film look; "glass": false leaves it out and says so
assert 'lens distortion followed' in run([py, O, 'track', str(bent) + '.blend', sp, root / 'onp' / 'bent.track.json'])
tb = read(root / 'onp' / 'bent.track.json')
assert tb['lens']['undone'] and abs(tb['lens']['distortion'] + 0.05) < 1e-6 and tb['lens']['fit'], tb['lens']
lens_err, pin_err = 0.0, 0.0
for f, name in ((1, 'centre'), (1, 'edge'), (1, 'low'), (30, 'centre'), (30, 'low')):
    e = A(tb, f, name)
    assert e['pinhole'] == [A(tr, f, name)['x'], A(tr, f, name)['y']]
    cx, cy = centroid('%s_%04d.png' % (bent, f), (e['x'], e['y']))
    lens_err = max(lens_err, math.hypot(cx - e['x'], cy - e['y']))
    pin_err = max(pin_err, math.hypot(cx - e['pinhole'][0], cy - e['pinhole'][1]))
assert pin_err > 4.0, 'the test lens does not bend the picture enough to tell (%.2f px)' % pin_err
assert lens_err < 0.75, 'behind the lens the track is %.2f px off (the pinhole position: %.2f px)' % (lens_err, pin_err)
write(root / 'onp' / 'noglass.json', dict(spec, glass=False))
assert 'NOT followed' in run([py, O, 'track', str(bent) + '.blend', root / 'onp' / 'noglass.json', root / 'onp' / 'bent2.track.json'])
t2 = read(root / 'onp' / 'bent2.track.json')
assert not t2['lens']['undone'] and A(t2, 1, 'centre')['x'] == A(tr, 1, 'centre')['x']
# a spec for another frame size, or with an object that is not in the file, is refused, and the refusal says why:
# the print task keeps nothing but what this command prints, and a print that failed here used to leave no reason
write(root / 'onp' / 'bad.json', dict(spec, size=[W, H + 2]))
said = run([py, O, 'track', str(plain) + '.blend', root / 'onp' / 'bad.json', root / 'onp' / 'bad.track.json'], ok=False)
assert 'the tracker ended with exit 1 and wrote no track; its last words:' in said and 'the spec says' in said.split('its last words:')[1], said[-800:]
write(root / 'onp' / 'bad.json', dict(spec, anchors=dict(x=dict(object='NOT_THERE'))))
said = run([py, O, 'track', str(plain) + '.blend', root / 'onp' / 'bad.json', root / 'onp' / 'bad.track.json'], ok=False)
assert 'anchor objects that are not in the shot file: NOT_THERE' in said.split('its last words:')[1], said[-800:]

# layout: what is placed, and what is refused
(root / 'FACTS.md').write_text('The relay lamp stands 48 m above the yard on Signal Hill.\n')
(root / 'onp' / 'fonts').mkdir()
shutil.copyfile(FONT, root / 'onp' / 'fonts' / 'Label.ttf')
shutil.copyfile(FONT_LICENCE, root / 'onp' / 'fonts' / 'LICENCE.txt')
full = dict(spec, fonts=[dict(family='Label', file='fonts/Label.ttf', licence='fonts/LICENCE.txt')],
            timing=dict(fade_in=6, hold=20, fade_out=6),
            texts=[dict(id='lamp', text='Relay lamp, 48 m', basis='sourced', names=['relay lamp'], quote='The relay lamp stands 48 m above the yard'),
                   dict(id='place', text='Signal Hill', basis='sourced', names=['Signal Hill'], quote='above the yard on Signal Hill')],
            items=[dict(id='lamp', kind='label', anchor='front', text='lamp', font='Label', px=22, offset=[70, -60], show=[1, 60]),
                   dict(id='place', kind='caption', text='place', font='Label', px=22, at=[0.07, 0.84], show=[1, 50])])
write(sp, full)
out = run([py, O, 'layout', sp, root / 'onp' / 'S1.track.json', '--facts', root / 'FACTS.md'])
assert 'layout OK' in out and 'NOTE lamp: the point is occluded by BLOCK at frame 41: the cue runs 1 to 40' in out, out
lay = read(root / 'onp' / 'S1.layout.json')
lamp = [i for i in lay['items'] if i['id'] == 'lamp'][0]
assert (lamp['a'], lamp['b']) == (1, 40) and lamp['per']['1']['o'] < 0.1 and lamp['per']['20']['o'] == 1.0 and lamp['per']['40']['o'] < 0.1
tip, end = lamp['per']['22']['tip'], lamp['per']['22']['end']
assert abs(tip[0] - A(tr, 22, 'front')['x']) < 1e-6 and 5 < math.hypot(tip[0] - end[0], tip[1] - end[1]) < 14, 'the line must stop short of the point'
assert lamp['per']['10']['x'] == lamp['per']['30']['x'] and lamp['per']['10']['tip'] != lamp['per']['30']['tip'], 'words stand still, the line follows'


def refused(change, word):
    s2 = read(sp)
    change(s2)
    p2 = write(root / 'onp' / 'try.json', s2)
    o = run([py, O, 'layout', p2, root / 'onp' / 'S1.track.json', '--facts', root / 'FACTS.md'], ok=False)
    assert word in o, (word, o)


refused(lambda s: s.pop('timing'), 'reading its 13 characters needs 56 (fade in 12, settled 36')   # 40 visible frames are too few at the default timing
# more words stay longer: the lamp's 13 characters are settled for 26 frames (38 with the fades, and 40 are visible);
# a whole sentence in the caption's 50 frames is refused, with the frames it would need
LONG = 'The relay lamp stands 48 m above the yard on Signal Hill'
chars = len(''.join(LONG.split()))
assert chars == 45 and 6 + 2 * len('Relaylamp,48m') + 6 <= lamp['b'] - lamp['a'] + 1
refused(lambda s: s['texts'][1].update(text=LONG, names=['relay lamp', 'Signal Hill'], quote=LONG),
        'reading its 45 characters needs 102 (fade in 6, settled 90, fade out 6): give it more frames or fewer words')
refused(lambda s: s['items'][0].update(offset=[-40, 0]), 'over their own point')
refused(lambda s: s['items'][1].update(at=[0.0, 0.0]), 'leave the inner 90 %')
refused(lambda s: s['items'][0].update(px=6), 'type is not read')
refused(lambda s: s['texts'][0].update(text='Relay lamp, 84 m'), 'not in the quoted passage')
refused(lambda s: s['texts'][1].update(text='Signal Hall', names=['Signal Hall']), 'is not in the fact sheet')
refused(lambda s: s['texts'][0].update(text='Relay lamp \u4e2d 48 m'), 'empty boxes')
refused(lambda s: s['items'][0].update(anchor='unseen'), 'never visible')
refused(lambda s: s['items'][1].update(at=[lamp['per']['20']['x'] / W, lamp['per']['20']['y'] / H]), 'lie over each other')
refused(lambda s: s['fonts'][0].update(licence='fonts/none.txt'), 'no licence text')
refused(lambda s: s['items'][1].update(text='nothing'), 'goes through the fact check')

# print and verify, on 8-bit and 16-bit plates. The overlays are painted by the browser where there is one;
# otherwise the test writes them itself (ink in the words' rectangles) and says so.
on = onpic.shown(lay)
nm = onpic.names(sp)
if BROWSER:
    out = run([py, O, 'paint', sp, '--jobs', '2'])
    how = 'painted %d overlays with the browser' % len(on)
    alpha = gfxlib.pixels(nm['overlay'] / 'f_0022.png')[..., 3]
    v = lamp['per']['22']
    assert alpha[int(v['y']):int(v['y'] + lamp['h']), int(v['x']):int(v['x'] + lamp['w'])].max() > 0.9, 'the words were not painted'
    assert alpha[:40, :].max() == 0 and alpha.mean() < 0.05, 'the overlay is not transparent where nothing is drawn'
    ey, ex, ty, tx = int(v['end'][1]), int(v['end'][0]), int(v['tip'][1]), int(v['tip'][0])
    assert alpha[ey - 2:ey + 3, ex - 2:ex + 3].max() > 0.5, 'no line end where the layout puts it'
    assert alpha[ty - 2:ty + 3, tx - 2:tx + 3].max() == 0, 'the point itself must stay clear: the line stops short of it'
else:
    nm['overlay'].mkdir(exist_ok=True)
    for f in on:
        ov = np.zeros((H, W, 4), np.float32)
        for it in lay['items']:
            v = it['per'].get(str(f))
            if v and v['o'] > 0:
                ov[int(v['y']):int(v['y'] + it['h']), int(v['x']):int(v['x'] + it['w'])] = (0.9, 0.9, 0.85, v['o'])
        gfxlib.save_png(nm['overlay'] / ('f_%04d.png' % f), ov, 8)
    how = 'SKIPPED the painting: no headless browser on this machine; overlays written by the test'
info = gfxlib.png_info(nm['overlay'] / ('f_%04d.png' % on[len(on) // 2]))
assert info['size'] == [W, H] and info['alpha']
pick, at_full = onpic.sampled(lay)
F = [f for f in pick if f in at_full and str(f) in lamp['per']][0]      # a frame at full exposure whose pixels verify compares
for depth in (8, 16):
    plates, outd = root / ('plates%d' % depth), root / ('gfx%d' % depth)
    first = flat_png(plates / '1001.png', (W, H), '0x303840', depth)
    for f in range(1, N + 1):
        if f > 1:
            shutil.copyfile(first, plates / ('%04d.png' % (1000 + f)))
        write(plates / ('%04d.json' % (1000 + f)), dict(frame=1000 + f, shot='S1', f=f, size=[W, H], blend_sha256='b' * 64, sha256=gfxlib.digest(first)))
    args = [sp, '--plates', plates, '--base', '1000', '--out', outd]
    assert 'printed %d of %d frames' % (len(on), N) in run([py, O, 'print', *args])
    assert 'verify OK' in run([py, O, 'verify', *args])
    assert all(gfxlib.digest(p) == gfxlib.digest(first) for p in plates.glob('*.png')), 'a plate was changed'
    name = '%04d.png' % (1000 + F)
    assert gfxlib.png_info(outd / name)['depth'] == depth
    p, q = gfxlib.pixels(plates / name, False), gfxlib.pixels(outd / name, False)
    v = lamp['per'][str(F)]
    inside = np.abs(p - q)[int(v['y']):int(v['y'] + lamp['h']), int(v['x']):int(v['x'] + lamp['w'])].max()
    assert inside > 0.2 and np.abs(p - q)[:40, :].max() == 0 and np.abs(p - q)[:, -40:].max() == 0, inside
    rec = read(outd / '1055.json')                             # a frame without graphics is the plate, byte for byte
    assert not rec['printed'] and gfxlib.digest(outd / '1055.png') == gfxlib.digest(first) and rec['blend_sha256'] == 'b' * 64
    assert evidence.farm(outd, [dict(sid='S1', frames=N, sha256='b' * 64)], [W, H])      # the film takes them as it takes farm frames
    if depth == 8:
        # the pictures of the blind comparison, and the whole result as the scheduler admits it before it asks the judges
        assert 'pairs: frames' in run([py, O, 'verify', *args, '--pairs', root / 'job' / 'pairs', '--pairs-n', '2'])
        pj = read(root / 'job' / 'pairs' / 'pairs.json')
        assert len(pj['frames']) == 2 and all(r['f'] in at_full for r in pj['frames']) and pj['width'] == W and pj['fonts'], pj
        for r in pj['frames']:
            a, b = (gfxlib.digest(root / 'job' / 'pairs' / r[k]) for k in ('plain', 'gfx'))
            assert a != b, 'the two pictures of a pair are the same picture'
        (root / 'job' / 'onpicture').mkdir()
        shutil.copyfile(nm['layout'], root / 'job' / 'onpicture' / 'S1.layout.json')
        (root / 'job' / 'frames').symlink_to(outd)
        (root / 'farm8').mkdir()
        (root / 'farm8' / 'out').symlink_to(plates)
        import lanerun
        lane = lanerun.Lanes(dict(RX=W, RY=H, FARM=root / 'farm8'))
        got = lane.print_ok(root / 'job', 'S1', 0, dict(frames=N))
        assert got['frames'] == N and got['shown'] == len(on) and len(got['pairs']) == 2 and got['texts'] and got['fonts'], got
        try:
            lane.print_ok(root / 'job', 'S1', 0, dict(frames=N + 1))
            raise AssertionError('a print for another shot length was admitted')
        except ValueError:
            pass
        cmd = lanerun.print_cmd('S1', 'scene_s1.blend', 1000, True, 2)       # the command of the print task names these same steps
        assert 'onpic.py' in cmd and 'track src/scene_s1.blend' in cmd and ' all ' in cmd and '--plates plates --base 1000' in cmd and '--pairs out/pairs' in cmd, cmd
    # negative controls: a stain outside the graphics, and a frame on which nothing was printed
    keep = (outd / name).read_bytes()
    q2 = q.copy()
    q2[5:9, 5:9] = 1.0
    gfxlib.save_png(outd / name, q2, depth)
    write(outd / name.replace('.png', '.json'), dict(read(outd / name.replace('.png', '.json')), sha256=gfxlib.digest(outd / name)))
    assert 'changed outside the graphics' in run([py, O, 'verify', *args], ok=False)
    shutil.copyfile(plates / name, outd / name)
    write(outd / name.replace('.png', '.json'), dict(read(outd / name.replace('.png', '.json')), sha256=gfxlib.digest(outd / name)))
    assert 'nothing was printed' in run([py, O, 'verify', *args], ok=False)
    (outd / name).write_bytes(keep)
    assert 'does not match the files' in run([py, O, 'verify', *args], ok=False)       # a receipt that no longer fits
print('gfx_onpicture ok: track (%s) %.2f px from the rendered disc at %dx%d; behind the lens %.2f px (pinhole position %.2f px); %s'
      % (track_s, worst, W, H, lens_err, pin_err, how))
