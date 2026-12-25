# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The render worker with extra frames ("handles"), with a real Blender on a CPU: three small shots of 8 frames, each
with `handle: 2`, one worker (the sandbox's copy of the harness, whose kit falls back to the CPU; see tests/ck.sh).

  S1  a cube that travels through the shot and beyond it (keys before frame 1 and after frame 8): its four extra
      frames (0, 9, -1, 10) are rendered after every frame of a shot and published
  S2  the same travel with keys on frames 1 and 8 only: beyond the shot everything stands still, the first extra
      frame is refused before it is rendered ("held")
  S3  nothing moves, and a lit floor appears outside the shot: frame 0 is rendered and not published ("jump")

S1's chunk of extra frames also lists two pictures that are not its own (a frame beyond its handle, and the number
of S2's frame 0): the worker leaves them out.

The shots' own 24 frames carry the receipts the scheduler checks, now with the time they were begun; the refusals
blame nobody; and the scheduler's price book reads the render times of this farm from the receipts."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
harness = Path.home() / 'work' / 'harness'
assert (harness / 'node' / 'pworker.py').exists(), 'this test runs in the sandbox of tests/ck.sh'
assert (harness / 'node' / 'pworker.py').read_text() == (tree / 'node' / 'pworker.py').read_text() and (harness / 'common' / 'fq.py').read_text() == (tree / 'common' / 'fq.py').read_text()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import farmprice as fp  # noqa: E402
import fq  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix='farm_worker-'))
run = tmp / 'run'
farm = run / 'farm'
N, H, RES = 8, 2, [64, 36]
for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs', 'late'):
    (farm / d).mkdir(parents=True)


def write(p, obj):
    Path(p).write_text(json.dumps(obj))


def read(p):
    return json.loads(Path(p).read_text())


def blender(*args):
    p = subprocess.run(['blender', '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', *args], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=800)
    return p.returncode, p.stdout


(tmp / 'setup.py').write_text('''
import bpy, sys
out = sys.argv[sys.argv.index('--') + 1]
def shot(name, keys, floor=False):
    bpy.ops.wm.read_factory_settings(use_empty=False)            # the cube, the camera and the lamp of a new file
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 4
    sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = %d, %d, 100
    sc.frame_start, sc.frame_end = 1, %d
    cube = bpy.data.objects['Cube']
    for frame, x in keys:
        cube.location.x = x
        cube.keyframe_insert('location', index=0, frame=frame)
    if floor:                                                    # a lit floor that is there before and after the shot only
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -1))
        o = bpy.context.object
        m = bpy.data.materials.new('lit')
        m.use_nodes = True
        e = m.node_tree.nodes.new('ShaderNodeEmission')
        e.inputs['Strength'].default_value = 3
        m.node_tree.links.new(e.outputs[0], m.node_tree.nodes['Material Output'].inputs['Surface'])
        o.data.materials.append(m)
        for frame, hidden in ((0, False), (1, True), (%d, True), (%d, False)):
            o.hide_render = hidden
            o.keyframe_insert('hide_render', frame=frame)
    bpy.ops.wm.save_as_mainfile(filepath=out + '/' + name)
shot('scene_s1.blend', [(-10, -4.0), (30, 4.0)])                 # 0.2 a frame, before, through and after the shot
shot('scene_s2.blend', [(1, -1.8), (%d, -0.4)])                  # the same speed, inside the shot only
shot('scene_s3.blend', [], floor=True)
''' % (RES[0], RES[1], N, N, N + 1, N))
rc, out = blender('-P', str(tmp / 'setup.py'), '--', str(tmp))
assert rc == 0, out[-3000:]

groups, ci = [], 0
for gi, sid in enumerate(('S1', 'S2', 'S3')):
    blend = tmp / ('scene_%s.blend' % sid.lower())
    groups.append(dict(sid=sid, blend=str(blend), expect_s=1.0, frames=N, length=N, pick=None, version=sid + 'a',
                       sha256=hashlib.sha256(blend.read_bytes()).hexdigest(), handle=H))
    for k in range(0, N, 4):
        write(farm / 'todo' / fq.chunk_name(gi, ci, 4), dict(frames=[(gi + 1) * 1000 + f for f in range(k + 1, k + 5)], group=[gi, sid]))
        ci += 1
assert fp.fit_handles([N] * 3, [H] * 3) == [H] * 3
write(farm / 'plan.json', dict(groups=groups, created=time.time(), chunks=ci, lost=[]))
for gi, g in enumerate(groups):
    ids = fp.handle_ids((gi + 1) * 1000, N, H)
    if gi == 0:                                       # a chunk that was written by hand: a frame beyond the handle, and
        ids = ids + [1011, 2000]                      # the picture number of S2's frame 0 (which S2 will not deliver)
    write(farm / 'late' / fq.chunk_name(gi, ci + gi, len(ids), late=True), dict(frames=ids, group=[gi, g['sid']], handle=H))
book = fp.Book(farm, groups, [(1.0, 'measured')] * 3, [(0, 2, 4), (2, 2, 4), (4, 2, 4)])
write(farm / 'price.json', book.look())
write(farm / 'open', time.time())
write(run / 'config.json', dict(res=RES, frames=N))
write(run / 'sched.json', dict(script='sched.py'))
pin = subprocess.run([sys.executable, '-B', '-c', 'import sys, json\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1])\nimport c2vtree, release\n'
                      'release.pin(Path(sys.argv[2]), json.loads(Path(sys.argv[2], "config.json").read_text()), "sched.py")',
                      str(harness), str(run)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
assert pin.returncode == 0, pin.stdout[-2000:]

(farm / 'workers/w1.hb').touch()
t0 = time.time()
rc, out = blender('-P', str(harness / 'node' / 'pworker.py'), '--', '--farm', str(farm), '--wid', 'w1', '--deadline', str(time.time() + 780), '--idle', '4')
(tmp / 'worker.log').write_text(out)
assert rc == 0 and 'nothing to do' in out, out[-4000:]
print('the worker rendered what there was in %.0f s and left with exit code 0' % (time.time() - t0), flush=True)

# ---- the shots' own frames: all there, with the receipt the scheduler checks, and when each was begun
for gi, g in enumerate(groups):
    for f in range(1, N + 1):
        fid = (gi + 1) * 1000 + f
        rec = read(farm / 'out' / ('%04d.json' % fid))
        png = farm / 'out' / ('%04d.png' % fid)
        assert (rec['frame'], rec['shot'], rec['f']) == (fid, g['sid'], f) and rec['blend_sha256'] == g['sha256'] and rec['size'] == RES, rec
        assert rec['sha256'] == hashlib.sha256(png.read_bytes()).hexdigest() and 'handle' not in rec, rec
        assert t0 <= rec['begin'] <= time.time() and rec['render_s'] > 0, rec
assert sorted(os.listdir(farm / 'todo')) == [] and os.listdir(farm / 'claimed') == [] and os.listdir(farm / 'late') == [], out[-3000:]
assert len([n for n in os.listdir(farm / 'done') if not fq.is_late(n)]) == 6 and len([n for n in os.listdir(farm / 'done') if fq.is_late(n)]) == 3
assert os.listdir(farm / 'bad') == [] and os.listdir(farm / 'dups') == []

# ---- the extra frames
names = sorted(p.name for p in (farm / 'out').glob('*.png'))
extra = [n for n in names if int(n[:4]) % 1000 == 0 or int(n[:4]) % 1000 > N]
assert extra == ['0999.png', '1000.png', '1009.png', '1010.png'] and len(names) == 3 * N + 4, extra
for fid, f in ((999, -1), (1000, 0), (1009, 9), (1010, 10)):
    rec = read(farm / 'out' / ('%04d.json' % fid))
    assert (rec['frame'], rec['shot'], rec['f'], rec.get('handle')) == (fid, 'S1', f, True) and rec['size'] == RES, rec
# a picture that is not an extra frame of the chunk's own shot is never rendered, whatever the chunk lists
assert not (farm / 'out/1011.png').exists() and not (farm / 'out/2000.png').exists(), names
assert 'picture 1011 is not an extra frame of S1' in out and 'picture 2000 is not an extra frame of S1' in out, out[-3000:]
got = fq.handles(farm)
assert got == dict(S1=dict(asked=H, have=H, frames=4, ended=None), S2=dict(asked=H, have=0, frames=0, ended='held at frame 0'),
                   S3=dict(asked=H, have=0, frames=0, ended='jump at frame 0')), got
notes = [read(farm / 'handles' / ('g%02d.json' % gi)) for gi in range(3)]
assert notes[0]['moves'] == {'-1': 1, '1': 1} and notes[1]['moves'] == {'-1': 1, '1': 1} and notes[2]['moves'] == {'-1': 0, '1': 0}, notes
assert min(notes[0]['edge'].values()) >= 2e-4 and min(notes[1]['edge'].values()) >= 2e-4 and max(notes[2]['edge'].values()) < 2e-4, notes
recs = [json.loads(x) for x in (farm / 'records/w1.jsonl').read_text().splitlines()]
assert not [r for r in recs if r.get('rejected')], [r for r in recs if r.get('rejected')]
refused = sorted((r['shot'], r['f'], r['refused'], r.get('kind')) for r in recs if r.get('refused'))
assert refused == [('S2', 0, 'held', 'handle'), ('S3', 0, 'jump', 'frame')], refused       # S2: asked, not rendered; S3: rendered, not shown
jump = [r for r in recs if r.get('refused') == 'jump'][0]
assert jump['step'] > .01 and jump['step'] > 6 * jump['edge'] and not (farm / 'out/3000.png').exists(), jump
went_on = [r for r in recs if r.get('handle') and r.get('published')]
assert len(went_on) == 4 and all(fq.handle_verdict(r['edge'], r['step']) is None for r in went_on), went_on
first_extra = min(r['begin'] for r in went_on)
assert all(r['publish_at'] <= first_extra for r in recs if r.get('published') and not r.get('handle') and r['shot'] == 'S1')
order = [r['frame'] for r in went_on]
assert order == [1000, 1009, 999, 1010], order        # from the shot outwards, the two ends in turn
print('S1: four extra frames after its own; S2: held, not rendered; S3: jump, rendered and not shown; no GPU blamed', flush=True)

# ---- what the scheduler reads from this farm
rec = book.look()
assert [g['published'] for g in rec['groups']] == [N] * 3 and [g['source'] for g in rec['groups']] == ['calibrated'] * 3, rec
assert [g['handle_published'] for g in rec['groups']] == [4, 0, 0] and [g['flying'] for g in rec['groups']] == [0, 0, 0], rec
assert all(g['used'] == N and 0 < g['frame_s'] < 60 for g in rec['groups']) and rec['left_gpu_s'] == 0, rec
need = fp.need(rec, groups, read(farm / 'open'))
assert need['remaining_gpu_hours'] == 0 and need['handle_frames'] == 12 and need['source'] == dict(calibrated=3 * N), need
print('farm_worker PASS')
