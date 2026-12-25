# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A small scene whose motion comes from data, for the tests of the proof package (proof_picture.py, proof_run.py).

A camera sits on a mount that stands on two springs: bumps make the mount bounce and pitch. Beside it a weight
swings on an arm. A program (PROGRAM, written to out/simulate.py) integrates the three with a fixed step and
writes the data folder with numpy alone; the scene file gets the mount's place and the arm's angle keyed from that
data, at every quarter of a frame. The floor is strewn with boxes that give light themselves, so that a picture of
four samples on a CPU has texture everywhere and no noise worth the name.

    build(blender, python, folder, shot, shake=False)   folder/out: simulate.py, data/, contracts.json, scene_<shot>.blend
    render(blender, blend, pattern, first, last)        the frames of the saved file as PNG files (pattern % frame)
    finished_run(blender, python, run, ffmpeg)          a whole run folder with both shots, their frames, a film and the pinned data

Two shots share the data on the scene's clock: S1 (24 frames) and S2 (48 frames, so 24 frames come before it).
shake=True adds what the data does not give: the camera itself, a child of the mount, turns a little at random
at every frame (0.012 rad, twice what the data does), keyed after the data was bound; shake=0.0005 is a tremble of
a tenth of the data's motion. pane=True hangs a clear pane before the lens, a child of the camera, marked as
the camera's kit marks its own (`c2v_before_lens`). Nothing here is about any film."""
import json
import subprocess
import sys
from pathlib import Path

SHOTS = [dict(id='S1', frames=24, size='wide', intent='the mount takes the first bump'),
         dict(id='S2', frames=48, size='wide', intent='three more bumps', targets=[dict(part='BOB', what='the weight on its arm')])]
DATA = dict(program='simulate.py', rate=480.0, what='a camera mount on two springs and a weight on an arm, moved by bumps',
            channels=[dict(name='cam', kind='pose', to='MOUNT', what='place and pitch of the mount'),
                      dict(name='swing', kind='value', to='ARM', path='rotation_euler', index=1, what='angle of the arm'),
                      dict(name='load', kind='free', what='force in the bounce spring')],
            events=dict(bump='the floor kicks the mount'), no_noise=True)
PROOFS = dict(ranges=[dict(channel='cam', index=2, measure='range', between=[0.01, 0.2], unit='m', what='how far the mount bounces'),
                      dict(channel='swing', measure='absmax', between=[0.05, 0.6], unit='rad'),
                      dict(channel='load', band=[2, 5], between=[20.0, 600.0], unit='N', what='the spring works near its own frequency')],
              telemetry=dict(channels=['cam[2]', 'cam[3]', 'swing', 'load'], gauges=['swing'], events=['bump'], window=2.0, title='mount and weight'))

PROGRAM = r'''"""A camera mount on two springs and a weight on an arm. Fixed step, no chance in it. Writes out/data."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

RATE, FPS, T0, SECONDS = 480.0, 24, -0.1, 3.3            # the data begins a tenth of a second before the scene
BUMPS = ((0.30, 0.9), (1.20, -0.7), (1.90, 1.0), (2.50, -0.8))      # (second of the scene, kick in m/s)
PROOF = dict(seconds=SECONDS, rates=(240, 480, 960),
             ringdown=[dict(change=dict(bumps=((0.30, 0.9),)), channel='cam[2]', start=0.45, expect=dict(hz=(2.9, 3.1), zeta=(0.07, 0.09)))],
             cause=[dict(change=dict(bumps=BUMPS[:1]), at=1.20 - T0, moves=['cam', 'swing', 'load'], what='the bumps after the first taken away'),
                    dict(change=dict(bumps=None), rest=['cam', 'load'], what='no bump at all')],
             ranges=[dict(channel='cam', index=2, measure='range', between=(0.01, 0.2), unit='m')])


def make(rate=RATE, **ch):
    bumps = ch.get('bumps', BUMPS) or ()
    wz, zz, wa, za, wt, zt = 2 * np.pi * 3.0, 0.08, 2 * np.pi * 4.0, 0.06, 2 * np.pi * 1.2, 0.02
    s = dict(z=0.0, vz=0.0, a=0.0, va=0.0, th=0.25, vth=0.0)

    def step(s, dt, t):                                  # t counts from the start of the run: the scene's second is T0 + t
        kick = sum(k for at, k in bumps if at - T0 - 1e-9 <= t < at - T0 - 1e-9 + dt)
        s['vz'] += 0.6 * kick
        s['va'] += 0.3 * kick
        s['vth'] += 0.5 * kick
        s['vz'] += (-2 * zz * wz * s['vz'] - wz * wz * s['z']) * dt
        s['z'] += s['vz'] * dt
        s['va'] += (-2 * za * wa * s['va'] - wa * wa * s['a']) * dt
        s['a'] += s['va'] * dt
        s['vth'] += (-2 * zt * wt * s['vth'] - wt * wt * np.sin(s['th'])) * dt
        s['th'] += s['vth'] * dt

    def read(s):
        return dict(cam=(0.0, -6.0, 1.6 + s['z'], 1.1 + s['a'], 0.0, 0.0), swing=s['th'], load=40.0 * wz * wz * s['z'])
    return s, step, read


def main(out='out/data'):
    s, step, read = make()
    rows, dt = [], 1.0 / RATE
    for i in range(int(round(SECONDS * RATE))):
        rows.append(read(s))
        step(s, dt, i * dt)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    ch = {k: np.array([r[k] for r in rows], np.float64) for k in rows[0]}
    with open(out / 'channels.npz', 'wb') as f:          # (a real scene writes this with kit/channels.py save())
        np.savez(f, rate=np.float64(RATE), t0=np.float64(T0), **{'c_' + k: v for k, v in ch.items()})
    (out / 'events.jsonl').write_text(''.join(json.dumps(dict(t=at, kind='bump', strength=abs(k))) + '\n' for at, k in BUMPS))
    sha = {n: hashlib.sha256((out / n).read_bytes()).hexdigest() for n in ('channels.npz', 'events.jsonl')}
    meta = dict(rate=RATE, t0=T0, covers=[T0, T0 + (len(rows) - 1) / RATE], seconds=SECONDS, fps=FPS, frames=72, program='simulate.py', seed=None,
                channels=dict(cam=dict(shape=list(ch['cam'].shape), unit='m, rad', what='place and pitch of the mount'),
                              swing=dict(shape=list(ch['swing'].shape), unit='rad', what='angle of the arm'),
                              load=dict(shape=list(ch['load'].shape), unit='N', what='force in the bounce spring')),
                sha256=sha, provisional=False)
    (out / 'META.json').write_text(json.dumps(meta, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    main(*sys.argv[1:2])
'''

BUILDER = r'''import json, sys
from pathlib import Path
import bpy, bmesh
import numpy as np
from mathutils import Vector

folder, sid, before, frames, shake, pane = Path(sys.argv[-6]), sys.argv[-5], int(sys.argv[-4]), int(sys.argv[-3]), float(sys.argv[-2]), sys.argv[-1] == 'pane'
z = np.load(folder / 'data' / 'channels.npz')
rate, t0, cam, swing = float(z['rate']), float(z['t0']), z['c_cam'], z['c_swing']
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
rng = np.random.default_rng(11)


def glow(name, v):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e, o = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial')
    e.inputs['Color'].default_value = (v, v, v, 1.0)
    nt.links.new(e.outputs['Emission'], o.inputs['Surface'])
    return m


def boxes(name, mat, places):
    bm = bmesh.new()
    for x, y, zc, s in places:
        got = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector((s, s, s * 0.6)), verts=got['verts'])
        bmesh.ops.translate(bm, vec=Vector((x, y, zc)), verts=got['verts'])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    sc.collection.objects.link(ob)
    return ob


floor = boxes('FLOOR_ground', glow('ground', 0.18), [(0.0, 4.0, -15.0, 50.0)])       # a slab whose top is the floor
for i, v in enumerate((0.02, 0.07, 0.35, 0.6, 0.95)):
    n = 220
    boxes('FLOOR_boxes%d' % i, glow('tone%d' % i, v),
          [(x, y, 0.5 * 0.6 * s, s) for x, y, s in zip(rng.uniform(-9, 9, n), rng.uniform(-5, 16, n), rng.uniform(0.12, 0.45, n))])
mount = bpy.data.objects.new('MOUNT', None)
sc.collection.objects.link(mount)
camd = bpy.data.cameras.new('CAM_' + sid)
camd.lens, camd.sensor_width = 30.0, 36.0
camo = bpy.data.objects.new('CAM_' + sid, camd)
sc.collection.objects.link(camo)
camo.parent = mount
sc.camera = camo
arm = bpy.data.objects.new('ARM', None)
arm.location = (1.1, -2.2, 1.9)
sc.collection.objects.link(arm)
bob = boxes('BOB_weight', glow('bob', 0.8), [(0.0, 0.0, -1.2, 0.5)] + [(dx, 0.0, -1.2 + dz, 0.16) for dx in (-0.3, 0.3) for dz in (-0.25, 0.25)])
bob2 = boxes('BOB_marks', glow('bobdark', 0.03), [(dx, -0.26, -1.2 + dz, 0.12) for dx in (-0.12, 0.12) for dz in (-0.1, 0.1)])
bob.parent = bob2.parent = arm
r = sc.render
r.engine = 'CYCLES'
r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = 320, 180, 100, 24
r.use_motion_blur = False
r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGB'
sc.cycles.device, sc.cycles.samples, sc.cycles.use_adaptive_sampling, sc.cycles.use_denoising = 'CPU', 4, False, False
sc.cycles.max_bounces = 0
sc.world = bpy.data.worlds.new('W')
sc.view_settings.view_transform = 'Standard'
sc.frame_start, sc.frame_end = 1, frames


def at(a, t):
    x = min(max((t - t0) * rate, 0.0), len(a) - 1.0)
    i = min(int(x), len(a) - 2)
    return a[i] * (1 - (x - i)) + a[i + 1] * (x - i)


# the data, keyed at every quarter of a frame: frame f of this shot is the scene's second (before + f - 1) / 24
for q in range(-4, 4 * (frames + 1) + 1):
    f = 1 + q / 4.0
    t = (before + f - 1) / 24.0
    c = at(cam, t)
    mount.location, mount.rotation_euler = c[:3], c[3:6]
    arm.rotation_euler[1] = float(at(swing, t))
    mount.keyframe_insert('location', frame=f)
    mount.keyframe_insert('rotation_euler', frame=f)
    arm.keyframe_insert('rotation_euler', index=1, frame=f)
if shake:                                              # what the data does not give: the camera turns by itself
    noise = np.random.default_rng(5).normal(0.0, shake, (frames + 3, 2))
    for f in range(0, frames + 2):
        camo.rotation_euler = (float(noise[f, 0]), 0.0, float(noise[f, 1]))
        camo.keyframe_insert('rotation_euler', frame=f)
if pane:                                               # a clear pane before the lens, carried by the camera, as the camera's kit makes one
    me = bpy.data.meshes.new('PANE')
    me.from_pydata([(-0.2, -0.2, 0), (0.2, -0.2, 0), (0.2, 0.2, 0), (-0.2, 0.2, 0)], [], [(0, 1, 2, 3)])
    po = bpy.data.objects.new('PANE', me)
    pm = bpy.data.materials.new('PANE')
    pm.use_nodes = True
    pm.node_tree.nodes.clear()
    tr, mo = pm.node_tree.nodes.new('ShaderNodeBsdfTransparent'), pm.node_tree.nodes.new('ShaderNodeOutputMaterial')
    mix = pm.node_tree.nodes.new('ShaderNodeMixShader')            # dirt on it: the output is not one clear shader
    mix.inputs[0].default_value = 0.0
    pm.node_tree.links.new(tr.outputs[0], mix.inputs[1])
    pm.node_tree.links.new(mix.outputs[0], mo.inputs['Surface'])
    me.materials.append(pm)
    sc.collection.objects.link(po)
    po.parent, po.location = camo, (0.0, 0.0, -0.06)
    po['c2v_before_lens'] = 1
for idb in (mount, arm, camo):
    ad = idb.animation_data
    if ad is None or ad.action is None:
        continue
    curves = []
    slot = getattr(ad, 'action_slot', None)
    if slot is not None and hasattr(ad.action, 'layers'):
        for layer in ad.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(slot)
                if bag is not None:
                    curves += list(bag.fcurves)
    else:
        curves = list(ad.action.fcurves)
    for fc in curves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
bpy.ops.wm.save_as_mainfile(filepath=str(folder / ('scene_%s.blend' % sid.lower())))
print('BUILT', sid, len(bpy.data.objects), 'objects')
'''

RENDER = r'''import sys
import bpy
pattern, a, b = sys.argv[-3], int(sys.argv[-2]), int(sys.argv[-1])
sc = bpy.context.scene
sc.render.use_persistent_data = True
sc.cycles.use_animated_seed = True
for f in range(a, b + 1):
    sc.frame_set(f)
    sc.render.filepath = pattern % f
    bpy.ops.render.render(write_still=True)
print('RENDERED', a, b)
'''


def contract():
    return dict(title='mount', fps=24, resolution=[320, 180], hero=None, shots=[dict(s) for s in SHOTS], data=json.loads(json.dumps(DATA)),
                proof=json.loads(json.dumps(PROOFS)))


def blender(exe, script, *args, blend=None, timeout=600):
    p = subprocess.run([exe, '-b', '--disable-autoexec'] + ([str(blend)] if blend else ['--factory-startup']) + ['-t', '8', '--python-exit-code', '1',
                       '-P', str(script), '--'] + [str(a) for a in args], capture_output=True, text=True, timeout=timeout)
    assert p.returncode == 0, (p.stdout + p.stderr)[-2500:]
    return p.stdout


def build(exe, python, folder, shot, shake=False, data_from=None, pane=False):
    """folder/out with the program, its data (run here, or copied from data_from), the contract and the saved shot."""
    import shutil
    out = Path(folder) / 'out'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'simulate.py').write_text(PROGRAM)
    if data_from:
        shutil.copytree(data_from, out / 'data')
    else:
        p = subprocess.run([python, 'out/simulate.py'], cwd=str(folder), capture_output=True, text=True, timeout=300)
        assert p.returncode == 0 and (out / 'data' / 'channels.npz').is_file(), p.stdout + p.stderr
    (out / 'contracts.json').write_text(json.dumps(contract(), indent=1))
    (out / '_build.py').write_text(BUILDER)
    before = sum(s['frames'] for s in SHOTS[:[s['id'] for s in SHOTS].index(shot)])
    frames = next(s['frames'] for s in SHOTS if s['id'] == shot)
    blender(exe, out / '_build.py', out, shot, before, frames, 0.012 if shake is True else float(shake or 0.0), 'pane' if pane else 'none')
    (out / '_build.py').unlink()
    return out


def render(exe, blend, pattern, first, last):
    script = Path(blend).parent / '_render.py'
    script.write_text(RENDER)
    blender(exe, script, pattern, first, last, blend=blend, timeout=900)
    script.unlink()


def finished_run(exe, python, run, ffmpeg):
    """A run folder as a finished scene with data leaves it: a lock folder for each of the two shots (the saved
    file, the data, the program, a check.json with the three data rules), the farm's frames of both and their
    plan, a film of the 72 frames with a tone, the chosen data in set/ and hand/, its pinned map in
    data/choice.json and in the record of stage 2. Returns {"contract", "locks", "groups", "pin", "film_record"}."""
    import hashlib
    import shutil
    run = Path(run)
    for d in ('hand', 'set', 'stage', 'film', 'data', 'farm/out', 's'):
        (run / d).mkdir(parents=True, exist_ok=True)
    put = lambda path, obj: Path(path).write_text(json.dumps(obj, indent=1) + '\n')      # noqa: E731
    con = contract()
    locks, groups = {}, []
    for gi, (sid, ver) in enumerate((('S1', 'S1a'), ('S2', 'S2b')), 1):
        out = build(exe, python, run / 's' / ('lock_' + ver) / 'work', sid, data_from=locks['S1'] / 'data' if locks else None)
        (out / 'check').mkdir()
        put(out / 'check' / 'check.json', dict(shot=sid, errors=[], rules=dict(not_black=True, data_match_ok=True, data_noise_ok=True, data_sampling_ok=True)))
        n = next(x['frames'] for x in SHOTS if x['id'] == sid)
        blend = out / ('scene_%s.blend' % sid.lower())
        render(exe, blend, str(run / 'farm' / 'out' / ('%d%%03d.png' % gi)), 1, n)       # the farm's names: 1000 * (place in the plan) + frame
        sha = hashlib.sha256(blend.read_bytes()).hexdigest()
        groups.append(dict(sid=sid, frames=n, length=n, blend=str(blend), version=ver, sha256=sha))
        for f in range(1, n + 1):
            fid = gi * 1000 + f
            frame = run / 'farm' / 'out' / ('%04d.png' % fid)
            put(frame.with_suffix('.json'), dict(frame=fid, shot=sid, f=f, blend_sha256=sha,
                                                 size=con['resolution'], sha256=hashlib.sha256(frame.read_bytes()).hexdigest()))
        locks[sid] = out
    put(run / 'farm' / 'plan.json', dict(groups=groups))
    for d in (run / 'set', run / 'hand'):
        shutil.copytree(locks['S1'] / 'data', d / 'data')
        shutil.copyfile(locks['S1'] / 'simulate.py', d / 'simulate.py')
        put(d / 'contracts.json', con)
    sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()               # noqa: E731
    pin = {'data/' + n: sha(run / 'set' / 'data' / n) for n in ('channels.npz', 'events.jsonl', 'META.json')}
    pin['simulate.py'] = sha(run / 'set' / 'simulate.py')
    put(run / 'data' / 'choice.json', dict(chosen='lead', provisional=False, pin=pin))
    put(run / 'stage' / '2-build.json', dict(data=dict(pin=pin), _start=1.0, _end=2.0))
    for out in locks.values():                             # as the lock of a data-led shot does: the pin it was made with, in check.json
        chk = json.loads((out / 'check' / 'check.json').read_text())
        put(out / 'check' / 'check.json', dict(chk, data=dict(pin=pin, led=True, program='simulate.py')))
    seq = str(run / 'farm' / 'out' / '%04d.png')
    subprocess.run([ffmpeg, '-nostdin', '-v', 'error', '-y', '-framerate', '24', '-start_number', '1001', '-i', seq, '-framerate', '24',
                    '-start_number', '2001', '-i', seq, '-f', 'lavfi', '-i', 'sine=frequency=330:duration=3', '-filter_complex',
                    '[0:v][1:v]concat=n=2:v=1:a=0[v]', '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest',
                    '-threads', '1', str(run / 'film' / 'film_1080.mp4')], check=True, timeout=300)
    film_rec = dict(files={'film_1080.mp4': dict(rc=0)}, frames=72, _start=1.0, _end=2.0)
    put(run / 'stage' / '7-film.json', film_rec)
    return dict(contract=con, locks=locks, groups=groups, pin=pin, film_record=film_rec)


if __name__ == '__main__':                              # python _proof_scene.py BLENDER FOLDER [shake]: build S2 and render it, to look at
    exe, folder = sys.argv[1], Path(sys.argv[2])
    o = build(exe, sys.executable, folder, 'S2', shake=len(sys.argv) > 3)
    (folder / 'frames').mkdir(exist_ok=True)
    render(exe, o / 'scene_s2.blend', str(folder / 'frames' / '%04d.png'), 1, 48)
