# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The render worker at the end of its node's life, with a real Blender on a CPU (the sandbox's copy of the harness,
as tests/more/farm_worker.py runs it). One shot; a chunk of one frame and a chunk of four thousand; a frame is priced
at 120 s, so one frame asks for 216 s of the node's time (farmfit.py) and the long chunk for far more.

  1  a worker whose node ends in 300 s takes the short chunk, then, with the shot open, the long one: it renders
     the frames that fit, asks before each, gives the rest back and leaves with exit code 0. The frames it did
     are published with their receipts, and the chunk waits in the queue with the rest
  2  a second worker with as little time has no shot open: the chunk that waits does not fit it, it claims
     nothing, says so and leaves; the queue is as it was

Optional second argument: the copy of the harness to run (default ~/work/harness)."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
harness = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path.home() / 'work' / 'harness'
assert (harness / 'node' / 'pworker.py').exists(), 'this test runs in the sandbox of tests/ck.sh'
assert len(sys.argv) > 2 or ((harness / 'node' / 'pworker.py').read_text() == (tree / 'node' / 'pworker.py').read_text() and (harness / 'common' / 'fq.py').read_text() == (tree / 'common' / 'fq.py').read_text())
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import fq  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix='fit_worker-'))
run = tmp / 'run'
farm = run / 'farm'
N, RES, PRICE = 4001, [64, 36], 120.0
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
bpy.ops.wm.read_factory_settings(use_empty=False)                # the cube, the camera and the lamp of a new file: a shuttle
sc = bpy.context.scene                                           # that crosses the picture once in the shot
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 4
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = %d, %d, 100
sc.frame_start, sc.frame_end = 1, %d
cube = bpy.data.objects['Cube']
for frame, x in ((1, -4.0), (%d, 4.0)):
    cube.location.x = x
    cube.keyframe_insert('location', index=0, frame=frame)
bpy.ops.wm.save_as_mainfile(filepath=out + '/scene_s1.blend')
''' % (RES[0], RES[1], N, N))
rc, out = blender('-P', str(tmp / 'setup.py'), '--', str(tmp))
assert rc == 0, out[-3000:]

blend = tmp / 'scene_s1.blend'
groups = [dict(sid='S1', blend=str(blend), expect_s=PRICE, frames=N, length=N, pick=None, version='S1a',
               sha256=hashlib.sha256(blend.read_bytes()).hexdigest(), handle=0)]
long, short = fq.chunk_name(0, 0, PRICE * (N - 1)), fq.chunk_name(0, 1, PRICE)       # the short chunk is the shot's last: the price book says so
write(farm / 'todo' / short, dict(frames=[1001], group=[0, 'S1']))
write(farm / 'todo' / long, dict(frames=list(range(1002, 1001 + N)), group=[0, 'S1']))
write(farm / 'plan.json', dict(groups=groups, created=time.time(), chunks=2, lost=[]))
write(farm / 'price.json', dict(at=time.time(), order='name', groups=[dict(sid='S1', frame_s=PRICE, source='measured', frames=N, chunks=[0, 2], per=N - 1)]))
write(farm / 'open', time.time())
write(run / 'config.json', dict(res=RES, frames=N))
write(run / 'sched.json', dict(script='sched.py'))
pin = subprocess.run([sys.executable, '-B', '-c', 'import sys, json\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1])\nimport c2vtree, release\n'
                      'release.pin(Path(sys.argv[2]), json.loads(Path(sys.argv[2], "config.json").read_text()), "sched.py")',
                      str(harness), str(run)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
assert pin.returncode == 0, pin.stdout[-2000:]

# ---------------------------------------------------------------- 1. the frames that fit, and the rest given back
(farm / 'workers/w1.hb').touch()
t0 = time.time()
rc, out = blender('-P', str(harness / 'node' / 'pworker.py'), '--', '--farm', str(farm), '--wid', 'w1', '--deadline', str(t0 + 300), '--idle', '4')
(tmp / 'worker1.log').write_text(out)
took = time.time() - t0
assert rc == 0, out[-4000:]
done = sorted(int(p.name[:4]) for p in (farm / 'out').glob('*.json'))
assert done and done[0] == 1001 and os.listdir(farm / 'done') == [short], 'the chunk of one frame fits and is done: %r\n%s' % (done[:3], out[-3000:])
assert 1 < len(done) < N, 'with the shot open the worker took the long chunk for the frames that fit: %d frames\n%s' % (len(done), out[-3000:])
assert done == list(range(1001, 1001 + len(done))), 'the frames it did are the first of the chunk, each published'
assert os.listdir(farm / 'todo') == [long] and os.listdir(farm / 'claimed') == [], 'the rest waits in the queue, held by nobody'
assert 'not enough time left for frame %d' % (1001 + len(done)) in out and 'given back' in out, out[-3000:]
assert took < 300 - 216 + 30, 'it left when a further frame would not fit (%.0f s), not at the end of the node' % took
for fid in (done[0], done[-1]):
    rec = read(farm / 'out' / ('%04d.json' % fid))
    assert rec['frame'] == fid and rec['sha256'] == hashlib.sha256((farm / 'out' / ('%04d.png' % fid)).read_bytes()).hexdigest(), rec
print('worker 1 rendered %d frames in %.0f s and gave the rest back' % (len(done), took), flush=True)

# ---------------------------------------------------------------- 2. a worker that would have to open the scene asks for the chunk
(farm / 'workers/w2.hb').touch()
t1 = time.time()
rc, out = blender('-P', str(harness / 'node' / 'pworker.py'), '--', '--farm', str(farm), '--wid', 'w2', '--deadline', str(t1 + 300), '--idle', '4')
(tmp / 'worker2.log').write_text(out)
assert rc == 0 and 'not enough time left for any chunk that waits' in out, out[-3000:]
assert os.listdir(farm / 'todo') == [long] and os.listdir(farm / 'claimed') == [] and len(list((farm / 'out').glob('*.json'))) == len(done)
back = [json.loads(x) for x in (run / 'events.jsonl').read_text().split('\n') if x] if (run / 'events.jsonl').exists() else []
back = [e for e in back if e.get('ev') == 'chunk' and e.get('what') == 'back']
assert len(back) == 1, 'one chunk went back once, for a reason: nothing was taken and returned in vain: %r' % back
print('ok')
