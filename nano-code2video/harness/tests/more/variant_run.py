# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Variants made to their end on a CPU: the scheduler of a variant (variant.py --term) with its real tasks, the real
farm worker, the film and the side by side. No GPU, no session.

The finished scene is made first: one shot of 26 frames at 256 x 144 whose camera travels, built and locked by the
scene scheduler's own lock, its frames rendered by the farm worker, a sound track beside it. Its contract has four
settings: `weather` (rain: six small boxes; dry: none), `view` (a setting that does what none may: it lifts the
camera), `gusts` (it changes the scene's data and says so) and `tide` (it changes the data and does not say so).

Tasks are carried out the way a node does it (a new copy of the task's files, its read-only folders, the command
with that copy as ~/work, the result published by the node agent's own function), one after the other in this
process; the frames by the worker of the sandbox's copy of the harness, whose kit renders on a CPU (tests/ck.sh).

1. mesh  `--view mesh --style solid --beside film --layout halves`. The node is taken away while the farm renders,
         after the first chunk. Started again, the variant makes nothing a second time (the task of the first stage
         is not asked again, the frames that were there keep their files) and renders what was missing. The film
         has the scene's sound; the side by side shows the film left and the view right; the view lies on the film
         (the things are at the same place in the frame). Nothing in the run's own folders has changed.
2. dry   `--set weather=dry --frames 5:12 --res 128 72 --beside mesh`. The shot is built again by the lock's own
         command with --set, compared with the film's file and saved at the smaller size; the data program, run
         again with the setting, gives the film's bytes; the frames show no rain; the side by side of two variants
         has the frames they have in common.
3. gusty `--set gusts=strong --frames 1:2`. The data program runs first; the shot is built on other data than the
         film's and the record says so. The node of its first task goes away: the task is asked again under
         another name, once.
4. high  `--set view=high`: refused when the file is compared with the film's; failed.flag names the camera and
         nothing is rendered.
5. tide  `--set tide=high`: refused: the data program gives other data and the setting does not say so.
6. crowd `--set crowd=full`: the region's module raises with that value (the film's build loaded it): refused, the
         region and its error are in failed.flag, and nothing is rendered. A build reports such a failure and goes
         on; the film's author saw it, a variant has nobody.
7. quiet `--set quiet=yes`: the data program ends well with that value and writes nothing: refused (the film's own
         data does not stand in for what the program did not write).
8. hour  `--set hour=dusk`: declared, and nothing reads it: refused before the farm, not rendered as the film again.
A variant that failed stays failed: asked again, the program says so and ends with 1."""
import contextlib
import hashlib
import io
import itertools
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

real_tree = Path(sys.argv[1]).resolve()
harness = Path.home() / 'work' / 'harness'
assert (harness / 'node' / 'pworker.py').exists(), 'this test runs in the sandbox of tests/ck.sh'
for n in ('drivers/variant.py', 'node/pworker.py', 'node/agent.py', 'kit/meshview.py', 'kit/samecam.py', 'kit/sets/settings.py', 'kit/sets/build.py', 'kit/build.py'):
    assert (harness / n).read_text() == (real_tree / n).read_text(), n
# One install for this test, its tasks and the worker (a variant is pinned to its install): the sandbox's copy.
sys.argv[1] = str(harness)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403
import c2vtree  # noqa: E402,F401
import numpy as np  # noqa: E402
import fq  # noqa: E402
import master  # noqa: E402
import variant as V  # noqa: E402
import siteconf  # noqa: E402
from _variant_util import give_settings  # noqa: E402

N, W, H = 26, 256, 144
lib._beat = lambda: None                            # one process: no heartbeat thread
s = module()
scene(s)
give_settings(s.SET, kit())                         # a scene with config `settings`: the build script that knows --set, and settings.py
(s.SET / 'base.py').write_text('''
import bpy
import settings
N = %d
def build_base():
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = %d, %d
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 2
    sc.cycles.use_denoising = False
    sc.world = bpy.data.worlds.new('sky')
    sc.world.use_nodes = True
    sc.view_settings.view_transform = 'Standard'
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 0, 0, 1)
    cam = bpy.data.objects.new('CAM_S1', bpy.data.cameras.new('CAM_S1'))
    sc.collection.objects.link(cam)
    for f, x in ((1, -0.5), (N, 0.5)):              # the camera travels; a setting that lifts it is no setting
        cam.location = (x, 0, 5.5 if settings.get('view') == 'high' else 5)
        cam.keyframe_insert('location', frame=f)
def setup_shot(sid):
    sc = bpy.context.scene
    sc.camera = bpy.data.objects['CAM_' + sid]
    sc.frame_start, sc.frame_end = 1, N
    sc.frame_set(1)
''' % (N, W, H))
(s.SET / 'region_box.py').write_text('''
import bpy
import settings
def build():
    mat = bpy.data.materials.new('bright')
    mat.use_nodes = True
    node = mat.node_tree.nodes['Principled BSDF']
    node.inputs['Emission Color'].default_value = (1, 1, 1, 1)
    node.inputs['Emission Strength'].default_value = 1
    bpy.ops.mesh.primitive_cube_add(size=0.8)
    bpy.context.object.name = 'BOX_test'
    bpy.context.object.data.materials.append(mat)
    if settings.get('crowd') == 'full':
        raise RuntimeError('the crowd is not in this scene')
    if settings.get('weather') == 'rain':           # six drops in a row beside the box
        for i in range(6):
            bpy.ops.mesh.primitive_cube_add(size=0.16, location=(-1.0 + 0.4 * i, 0.75, 0))
            bpy.context.object.name = 'BOX_drop%d' % i
            bpy.context.object.data.materials.append(mat)
''')
con = json.loads((s.HAND / 'contracts.json').read_text())
con['shots'][0].update(frames=N, targets=[dict(part='BOX_test', mode='direct')])
con['settings'] = V.kit_settings().norm({'weather': ['rain', 'dry'], 'view': ['level', 'high'], 'tide': ['low', 'high'],
                                         'crowd': ['none', 'full'], 'hour': ['noon', 'dusk'], 'quiet': ['no', 'yes'],
                                         'gusts': dict(default='light', values=['light', 'strong'], data=True)})[0]
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)

# the scene's data and the program that writes it (the bytes are what matters here, not what is in them)
stage = root / 'stage' / 'out'
stage.mkdir(parents=True)
write(stage / 'contracts.json', con)
(stage / 'simulate.py').write_text('''
import json, os
import settings
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
os.makedirs(out, exist_ok=True)
gust = 3.0 if settings.get('gusts') == 'strong' else 1.0
tide = 2.0 if settings.get('tide') == 'high' else 0.0        # it changes the data, and its entry does not say so
settings.get('weather')                                      # read, and nothing of the data depends on it
if settings.get('quiet') == 'yes':                           # it ends well and writes nothing
    raise SystemExit(0)
with open(os.path.join(out, 'channels.npz'), 'wb') as f:
    f.write(json.dumps([round(gust * i + tide, 3) for i in range(480)]).encode())
with open(os.path.join(out, 'events.jsonl'), 'w') as f:
    f.write(json.dumps(dict(t=0.5, kind='gust', strength=gust)) + '\\n')
with open(os.path.join(out, 'META.json'), 'w') as f:
    json.dump(dict(program='simulate.py', rate=480.0, t0=0.0), f)
''')
shutil.copyfile(s.SET / 'settings.py', stage / 'settings.py')      # the data program imports the file the scene was given, beside it
subprocess.run([sys.executable, '-B', 'out/simulate.py'], cwd=stage.parent, check=True)
film_data = {n: hashlib.sha256((stage / 'data' / n).read_bytes()).hexdigest() for n in V.DATA_FILES}

lock = capped_lock(s, [deliver(s), stage / 'data', stage / 'simulate.py'])
blend = lock / 'work' / 'out' / 'scene_s1.blend'
built = lib.read_json(lock / 'work' / 'out' / 'preview' / 'build_report.json')['settings']
assert built['values'] == dict(weather='rain', view='level', tide='low', gusts='light', crowd='none', hour='noon', quiet='no'), built
assert built['given'] == {} and built['unread'] == ['gusts', 'hour', 'quiet', 'tide'], built
print('the scene is locked', flush=True)


def worker(farm, wid):
    """The farm worker of the sandbox's harness, until the queue is empty."""
    (farm / 'workers' / (wid + '.hb')).touch()
    p = subprocess.run(['blender', '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', '-P', str(c2vtree.find('pworker.py', harness)), '--',
                        '--farm', str(farm), '--wid', wid, '--deadline', str(time.time() + 700), '--idle', '2'],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
    assert p.returncode == 0, p.stdout[-3000:]
    return p.stdout


farm = run / 'farm'
for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs'):
    (farm / d).mkdir(parents=True)
group = dict(sid='S1', blend=str(blend), expect_s=1.0, frames=N, length=N, pick=None, version='S1a', sha256=hashlib.sha256(blend.read_bytes()).hexdigest())
write(farm / 'plan.json', dict(groups=[group], created=time.time(), chunks=1, lost=[]))
write(farm / 'todo' / fq.chunk_name(0, 0, N), dict(frames=[1000 + f for f in range(1, N + 1)], group=[0, 'S1']))
write(farm / 'open', time.time())
worker(farm, 'film')
assert len(list((farm / 'out').glob('*.json'))) == N
(run / 'sound').mkdir()
t = np.arange(N * master.PER_FRAME) / master.RATE
tone = (9000 * np.sin(2 * np.pi * 220 * t) * (1 + np.arange(len(t)) // master.PER_FRAME) / N).astype(np.float32)       # louder with every frame
master.save_wav(run / 'sound' / 'ambience.wav', np.stack([tone, tone], 1))
(run / 'film' / 'seq').mkdir(parents=True)          # the film as it was cut: what stands beside a variant
for k in range(1, N + 1):
    (run / 'film' / 'seq' / ('%06d.png' % k)).symlink_to(farm / 'out' / ('%04d.png' % (1000 + k)))
print('the film\'s frames are rendered', flush=True)


def listing():
    return sorted((str(p.relative_to(run)), p.stat().st_mtime_ns if p.is_file() else 0) for p in run.rglob('*') if 'variants' not in p.parts)


before = listing()

# ---------------------------------------------------------------- a node, in this process
agent = dict(__file__=str(c2vtree.find('agent.py', harness)), __name__='test_agent')
with patch.object(sys, 'argv', [str(c2vtree.find('agent.py', harness)), str(run), '90']):
    exec(compile((c2vtree.find('agent.py', harness)).read_text().split('signal.signal(signal.SIGTERM, stop_now)')[0], str(c2vtree.find('agent.py', harness)), 'exec'), agent)
submit, real_queue, wid = lib.submit, V.farm_queue, itertools.count(1)
LOSE, STOP = set(), []


class Preempted(BaseException):
    """The node is taken away."""


def consume(*args, **kw):
    """lib.submit, and then the task is carried out on the spot the way a node of the pool does it."""
    t = submit(*args, **kw)
    v, name, d = lib.C.RUN, t['name'], Path(t['dir'])
    path = v / 'q/todo' / (('g_' if t['ngpu'] else 'c_') + name + '.json')
    if not path.exists():
        return t                                    # done before this start of the scheduler
    assert t['kind'] == 'cmd', t                    # a variant starts no session
    claim = path.name + '@n1'
    path.rename(v / 'q/run' / claim)
    begun = time.time()
    if name in LOSE:                                # the node went away with too little time left to try again (agent.requeue)
        (v / 'q/run' / claim).unlink()
        write(v / 'q/done' / (name + '.json'), dict(name=name, question=t['question'], node='n1', gpus=[], rc=-15, lost=True, start=None,
                                                    end=time.time(), kind='cmd', error='the node went away'))
        return t
    w = agent['fresh_work'](d)
    home = d / ('home-' + w.name)
    home.mkdir()
    (home / 'work').symlink_to(w)
    (home / 'kit').symlink_to(kit())
    for k in ('blender', 'bin'):
        (home / k).symlink_to(Path.home() / k)
    for ro in t.get('ro') or []:
        src, rel = ro.split(':')
        (w / rel).symlink_to(src)
    p = subprocess.run(['bash', '-c', t['cmd']], env=dict(os.environ, HOME=str(home)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    with contextlib.redirect_stdout(io.StringIO()):
        agent['finish']((str(v), name), dict(task=t, run=v, file=claim, work=w, first=begun, start=begun, gpus=[], tries=0), p.returncode, {})
    return t


def queue_and_worker(v, plan, made, log=print):
    """The variant's queue, and at once a worker on it. With STOP: after the first chunk the node is taken away."""
    groups = real_queue(v, plan, made, log)
    vfarm = Path(v) / 'farm'
    if STOP:
        STOP.clear()
        waiting = sorted((vfarm / 'todo').iterdir())
        assert len(waiting) == 2, waiting
        held = root / 'held'
        held.mkdir()
        waiting[1].rename(held / waiting[1].name)
        worker(vfarm, 'w%d' % next(wid))
        (held / waiting[1].name).rename(waiting[1])
        raise Preempted()
    worker(vfarm, 'w%d' % next(wid))
    return groups


lib.submit, V.farm_queue = consume, queue_and_worker


def ask(name, *args):
    """variant.py RUN NAME ... as a person types it: the folder, and what was printed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = V.main([str(run), name] + list(args))
    assert rc == 0, out.getvalue()
    return run / 'variants' / name, out.getvalue()


def make(v):
    """A node hosts the scheduler of the variant until it ends."""
    rc = V.host(v, None)
    return rc, lib.read_json(v / 'variant.json')


def pixels(path, size=None):
    raw = subprocess.run([ff, '-v', 'error', '-i', str(path)] + (['-vf', 'scale=%d:%d' % tuple(size)] if size else []) +
                         ['-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    w, h = size or (W, H)
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.int32)


def box(a, film=True):
    """Where the things are in a picture, [x0, x1, y0, y1], and how many pixels they take: what is not the red sky
    of a rendered frame, or not the dark ground of a mesh view."""
    m = a[:, :, 1] > 128 if film else a.max(axis=2) > 100
    ys, xs = np.nonzero(m)
    return [int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())], int(m.sum())


# ---------------------------------------------------------------- 1. the mesh view, with the node taken away once
v, said = ask('mesh', '--view', 'mesh', '--style', 'solid', '--beside', 'film', '--layout', 'halves')
assert 'variant_job.sh' in said and 'sbatch --parsable -A %s' % siteconf.site().account in said and 'mk_S1 (view, 1 GPU' in said, said
assert lib.read_json(v / 'plan.json')['shots'][0]['make'][0]['spec'] == dict(style='solid', accent=['BOX_test'])
STOP.append(1)
try:
    make(v)
    raise AssertionError('the node stayed')
except Preempted:
    pass
state = V.left(v)
assert state['stages'] == ['1-make'] and state['tasks'] == dict(mk_S1='done') and state['rendered'] == 24 and state['to_render'] == 2 and state['state'] == 'to be made', state
first = {p.name: p.stat().st_mtime_ns for p in (v / 'farm' / 'out').iterdir()}
tasks_then = sorted(p.name for p in (v / 'tasks').iterdir())
view_file = Path(lib.read_json(v / 'stage' / '1-make.json')['files']['S1']['blend'])
view_then = view_file.stat().st_mtime_ns
rc, rec = make(v)                                    # the job is submitted again
assert rc == 0 and (v / 'stop.flag').exists() and not (v / 'failed.flag').exists()
assert sorted(p.name for p in (v / 'tasks').iterdir()) == tasks_then == ['mk_S1.json'] and view_file.stat().st_mtime_ns == view_then
assert all((v / 'farm' / 'out' / n).stat().st_mtime_ns == t for n, t in first.items()) and len(first) == 48       # no frame was rendered twice
second = [json.loads(x) for x in (v / 'farm' / 'records' / 'w2.jsonl').read_text().splitlines()]
assert sorted(x['frame'] for x in second if x.get('published')) == [1025, 1026] and len(second) == 2, second
assert V.left(v)['state'] == 'done' and V.left(v)['to_render'] == 0 and V.left(v)['beside'] == ['beside_film_halves.mp4']
shot = rec['shots'][0]
assert shot['camera']['same'] and shot['camera']['frames'] == N and shot['source']['sha256'] == group['sha256'] and shot['drawn']['accent'] == ['BOX_test'], shot
assert shot['sha256'] == hashlib.sha256(view_file.read_bytes()).hexdigest() and rec['release']['same_install'] is True and rec['whole_film']
assert rec['farm']['frames'] == N and rec['farm']['seconds_per_frame']['S1']['frames'] == N and rec['farm']['seconds_per_frame']['S1']['render_s'] > 0, rec['farm']
film = rec['film']['files']['film_144p.mp4']
assert film['check']['frames'] == N and film['check']['pairs'] == N * master.PER_FRAME and film['check']['size'] == [W, H] and rec['film']['sound']['ok'], rec['film']
assert np.array_equal(master.read_wav(v / 'film' / 'sound.wav'), master.read_wav(run / 'sound' / 'ambience.wav'))
side = rec['beside'][0]
assert side['file'] == 'beside_film_halves.mp4' and side['frames'] == N and side['size'] == [W, H] and (side['left'], side['right']) == ('the film', 'mesh'), side
for f in (1, 13, N):                                 # the view lies on the film
    a, b = pixels(farm / 'out' / ('%04d.png' % (1000 + f))), pixels(v / 'farm' / 'out' / ('%04d.png' % (1000 + f)))
    (fa, na), (fb, nb) = box(a), box(b, film=False)
    assert max(abs(x - y) for x, y in zip(fa, fb)) <= 3 and na > 2000 and nb > 300, (f, fa, fb, na, nb)
    assert a[2, 2, 0] > 200 and a[2, 2, 1] < 60 and b[2, 2].max() < 100, (a[2, 2], b[2, 2])       # the film's red sky, the view's dark ground
half = subprocess.run([ff, '-v', 'error', '-i', str(v / 'beside_film_halves.mp4'), '-vf', 'select=eq(n\\,12)', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                      capture_output=True, check=True).stdout
half = np.frombuffer(half, np.uint8).reshape(H, W, 3)
assert half[4, 20, 0] > 180 and half[4, 20, 2] < 80 and half[4, W - 20].max() < 105, (half[4, 20], half[4, W - 20])   # left the film, right the view
assert listing() == before                           # nothing of the run was touched
_, said = ask('mesh', '--status')
assert json.loads(said)['state'] == 'done'
print('1. the mesh view is made', flush=True)

# ---------------------------------------------------------------- 2. one setting changed, a part of the film, smaller
v2, said = ask('dry', '--set', 'weather=dry', '--frames', '5:12', '--res', '128', '72', '--beside', 'mesh')
rc, rec = make(v2)
assert rc == 0 and (v2 / 'stop.flag').exists(), (v2 / 'failed.flag').read_text() if (v2 / 'failed.flag').exists() else rc
shot = rec['shots'][0]
assert rec['made'] == dict(settings=dict(weather='dry')) and rec['frames'] == 8 and not rec['whole_film'] and rec['resolution'] == [128, 72]
assert shot['settings']['values']['weather'] == 'dry' and shot['settings']['given'] == dict(weather='dry') and 'weather' not in shot['settings']['unread'], shot['settings']
assert shot['camera']['same'] and shot['camera']['resized'] == [128, 72] and shot['camera']['groups'] == ['camera', 'shutter', 'focus'], shot['camera']
assert shot['data']['film'] == film_data == shot['data']['built_on'] == shot['data']['program_again'], shot['data']
assert shot['sha256'] == hashlib.sha256(Path(shot['blend']).read_bytes()).hexdigest() != group['sha256']
assert sorted(p.name for p in (v2 / 'farm' / 'out').glob('*.png')) == ['%04d.png' % (1000 + f) for f in range(5, 13)]
assert lib.read_json(v2 / 'film' / 'frames.json') == list(range(5, 13)) and rec['film']['files']['film_72p.mp4']['check']['size'] == [128, 72]
whole = master.read_wav(run / 'sound' / 'ambience.wav')
assert np.array_equal(master.read_wav(v2 / 'film' / 'sound.wav'), whole[4 * master.PER_FRAME:12 * master.PER_FRAME])
wet, dry = pixels(farm / 'out' / '1008.png', [128, 72]), pixels(v2 / 'farm' / 'out' / '1008.png', [128, 72])
(fw, nw), (fd, nd) = box(wet), box(dry)
assert nw > nd + 40 and fd[2] > fw[2] + 4 and abs(fd[3] - fw[3]) <= 2, (fw, nw, fd, nd)      # the drops are gone, the box is where it was
side = rec['beside'][0]
assert side['file'] == 'beside_mesh_pair.mp4' and side['frames'] == 8 and side['size'] == [256, 72] and (side['left'], side['right']) == ('mesh', 'dry'), side
assert rec['notes'] == [] and listing() == before
print('2. the dry version is made', flush=True)

# ---------------------------------------------------------------- 3. a setting that changes the data; a task lost with its node
v3, _ = ask('gusty', '--set', 'gusts=strong', '--frames', '1:2')
LOSE.add('mk_S1')
rc, rec = make(v3)
assert rc == 0, (v3 / 'failed.flag').read_text() if (v3 / 'failed.flag').exists() else rc
assert sorted(p.name for p in (v3 / 'tasks').iterdir()) == ['mk_S1.json', 'mk_S1r1.json'] and rec['shots'][0]['task'] == 'mk_S1r1'
data = rec['shots'][0]['data']
assert data['film'] == film_data and data['built_on'] != film_data and data['same_as_film'] is False and 'program_again' not in data, data
assert rec['shots'][0]['settings']['unread'] == ['gusts', 'hour', 'quiet', 'tide'], rec['shots'][0]['settings']      # the build read the weather and the view; the gusts only the program
assert rec['notes'] == ["S1: nothing in the build read gusts: it reaches the shot only through the scene's data"], rec['notes']
assert listing() == before
print('3. the version with other data is made', flush=True)

# ---------------------------------------------------------------- 4. and 5. what is refused
LOSE.clear()
for name, setting, words in (('high', 'view=high', ('camera', 'not the film')), ('tide', 'tide=high', ('gives other data', '"data": true'))):
    vx, _ = ask(name, '--set', setting)
    rc = V.host(vx, None)
    flag = (vx / 'failed.flag').read_text()
    assert rc == 1 and not (vx / 'stop.flag').exists() and all(w in flag for w in words), flag
    state = V.left(vx)
    assert state['state'].startswith('failed') and state['rendered'] == 0 and not list((vx / 'farm' / 'todo').iterdir()) and state['films'] == [], state
    out = io.StringIO()                             # asked again: it failed, and the program says so with its exit status
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = V.main([str(run), name, '--set', setting])
    assert rc == 1 and 'nothing to start: failed' in out.getvalue(), (rc, out.getvalue())
assert listing() == before
print('4. 5. a lifted camera and data changed in silence are refused', flush=True)

# ---------------------------------------------------------------- 6. to 8. what must not reach the farm
for name, setting, words in (('crowd', 'crowd=full', ('a part of the scene is not built', 'region BOX', 'the crowd is not in this scene')),
                             ('quiet', 'quiet=yes', ('wrote no data',)),
                             ('hour', 'hour=dusk', ('would be the film again', 'hour'))):
    vx, _ = ask(name, '--set', setting, '--frames', '1:2')
    rc = V.host(vx, None)
    flag = (vx / 'failed.flag').read_text() if (vx / 'failed.flag').exists() else ''
    assert rc == 1 and not (vx / 'stop.flag').exists() and all(w in flag for w in words), (name, rc, flag)
    state = V.left(vx)
    assert state['rendered'] == 0 and not list((vx / 'farm' / 'todo').iterdir()) and not (vx / 'farm' / 'ready').exists(), state
assert listing() == before
print('6. to 8. a region that fails, a data program that writes nothing, a setting nothing reads: refused', flush=True)
print('ok')
