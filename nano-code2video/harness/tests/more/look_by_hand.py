# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The pass after the farm, stopped and taken up again. The frames are a loom's: coloured threads and a bright shuttle
that crosses them, written here as the farm writes them (EXR, picture, receipt); no Blender scene.

1. The clock is made for the CPU node the pool orders: its cores, and less than its life.
2. A pass that its clock stopped is tried once more with the whole clock. The second try takes over the pictures the
   first one finished, makes the others, and the result is, picture for picture, that of a pass nobody stopped. A
   picture that is not whole, or that was made from other light, is made again.
   So is one made under another colour configuration. A pass whose node ended with too little time left is tried again
   like one that its clock stopped; one that no node ever took is not.
3. By hand, in the folder of a variant (which has no contract of its own): the look of the variant's config without
   naming it, the pictures of the failed tasks taken over, also of one that had other frames to finish; the scheduler
   then finds its pass done and hands out nothing. While a task of the run is still at work nothing is touched.
4. The same after the pass of a small camera failed: only the frames that pass was asked for, whatever came since.
5. A run that does not say how large its pictures are is refused before any work.

    python look_by_hand.py TREE        exit 0 = pass       (Blender's Python; no Blender, no GPU)
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403
import c2vtree  # noqa: E402,F401

import numpy as np            # noqa: E402
import OpenImageIO as oiio    # noqa: E402
import deliver as dl          # noqa: E402
import evidence               # noqa: E402
import lookfarm               # noqa: E402
sys.path.insert(0, str(tree / 'kit' / 'lensfilm'))
import lensfilm as lf         # noqa: E402

RES, N, H = [192, 108], 12, 2
LOOK = dict(name='loom', grain=dict(amount=0.2), vignette=dict(amount=0.3), scatter=dict(amount=0.05, radius=[2.0, 6.0, 12.0]))
said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))     # noqa: E731


def publish(farm, f, light=3.0):
    """One frame of the shot as a farm worker publishes it."""
    fid = 1000 + f
    a = np.zeros((RES[1], RES[0], 3), np.float32)
    a[:, ::6] = (.35, .08, .05)
    a[:, 3::6] = (.05, .10, .30)
    x = int((f + H) / (N + 2 * H) * (RES[0] - 24))
    a[50:58, x:x + 20] = light
    (farm / 'exr').mkdir(parents=True, exist_ok=True)
    (farm / 'out').mkdir(exist_ok=True)
    spec = oiio.ImageSpec(RES[0], RES[1], 3, oiio.HALF)
    spec.attribute('compression', 'zip')
    o = oiio.ImageOutput.create(str(farm / 'exr' / ('%04d.exr' % fid)))
    o.open(str(farm / 'exr' / ('%04d.exr' % fid)), spec)
    o.write_image(a)
    o.close()
    png = farm / 'out' / ('%04d.png' % fid)
    lf.write_png(png, lf.to8(np.clip(a, 0, 1)))
    write(png.with_suffix('.json'), dict(frame=fid, shot='S1', f=f, size=RES, sha256=evidence.digest(png), blend_sha256='b' * 64))


def farm_of(folder):
    """The farm of a run, its frames rendered once for all of them."""
    farm, made = folder / 'farm', root / 'rendered'
    if not made.exists():
        for f in range(1, N + 1):
            publish(made, f)
        write(made / 'exr' / 'S1.json', dict(shot='S1', view=dict(view_transform='Standard', display='sRGB', look='None', exposure=0.0, gamma=1.0), seed=7))
        write(made / 'plan.json', dict(groups=[dict(sid='S1', frames=N, length=N, pick=None, handle=H, sha256='b' * 64)]))
    shutil.copytree(made, farm)
    return farm


def node(stop=None, seconds=None):
    """The node agent for one code task: its work folder is an attempt-* folder of the task, the mounts are views in it. STOP(out): what is
    left of it when its clock ended it."""
    def wait(names):
        for n in names:
            d = run / 's' / n
            if lib.read_json(run / 'q' / 'done' / (n + '.json')) is not None:
                continue
            t = lib.read_json(run / 'tasks' / (n + '.json'))
            work = d / ('attempt-%s' % n[-3:])
            shutil.copytree(d / 'inputs', work)
            home = root / ('home-' + n)
            home.mkdir(exist_ok=True)
            for name, to in (('kit', tree / 'kit'), ('blender', Path.home() / 'blender'), ('work', work)):
                (home / name).unlink(missing_ok=True)
                (home / name).symlink_to(to)
            for ro in t['ro']:
                src, rel = ro.split(':')
                (work / rel).symlink_to(src)
            p = subprocess.run(['bash', '-c', t['cmd']], env=dict(os.environ, HOME=str(home)), capture_output=True, text=True, timeout=300)
            rc = p.returncode
            if stop:
                stop(work / 'out')
                rc = 124
            now = time.time()
            with open(d / 'log' / 'passes.jsonl', 'a') as fh:
                fh.write('{"work": "%s", "suffix": ""}\n' % work.name)
            if rc == 0:
                (d / 'work').unlink()
                (d / 'work').symlink_to(work.name)
            record(d, rc, start=now - (seconds or 60 * t['minutes']), end=now)
        return lib.wait(names)
    return wait


def stopped(out):
    """The clock ended the pass: five frames were done, the sixth lies there cut short, and there is no report."""
    for p in list(out.glob('*.json')) + list(out.glob('*.npz')) + list((out / 'frames').glob('*.json')):
        p.unlink()
    for f in range(7, N + 1):
        for p in (out / 'frames').glob('*%04d*' % (1000 + f)):
            p.unlink()
    (out / 'frames' / '1006.png').write_bytes((out / 'frames' / '1006.png').read_bytes()[:900])


def pictures(folder):
    return {p.name: p.read_bytes() for p in sorted(Path(folder).glob('*.png')) if not p.name.startswith('.')}


# ---------------------------------------------------------------- 1. the clock
import siteconf  # noqa: E402
request, life = siteconf.site().kinds['cpu']        # the order of the pool's CPU node is the site's (site file: slurm.kinds.cpu)
order = re.search(r'(?:^|\s)(?:-c\s*|--cpus-per-task[= ])(\d+)(?:\s|$)', request)
assert order, 'the request for the CPU node names no number of cores: %s' % request
cores = int(order.group(1))
UHD = [3840, 2160]
assert lookfarm.minutes(240, UHD, {}) == lookfarm.minutes(240, UHD, dict(film_look_jobs=cores)) > lookfarm.minutes(240, UHD, dict(film_look_jobs=2 * cores)) - 1
assert lookfarm.minutes(240, UHD, {}) >= 1.5 * 240 * 30 / cores / 60, 'more jobs than the node has cores do not make the pass shorter'
assert lookfarm.minutes(20000, UHD, {}) <= life - 30 and lookfarm.minutes(3, RES, {}) == 15 and lookfarm.minutes(3, RES, dict(film_look_min=7)) == 7

# ---------------------------------------------------------------- 2. stopped by its clock, and tried once more
whole = farm_of(root / 'whole')
lf.run(root / 'whole', lf.load_look(lf.json.dumps(LOOK)), 2, out=root / 'whole' / 'made', reports=root / 'whole' / 'reports')
want = pictures(root / 'whole' / 'made')
assert len(want) == N and not list((root / 'whole' / 'made').glob('.*')), 'the kit alone leaves nothing but its pictures and receipts'
farm = farm_of(run)
cfg = dict(res=RES, frames=N, film_look=LOOK, film_look_jobs=2)
first = node(stopped)
turns = []


def both(names):
    turns.append(list(names))
    return (first if len(turns) == 1 else node(seconds=5))(names)


rec = lookfarm.apply(run, farm, cfg, RES, wait=both, log=note)
assert rec['state'] == 'applied' and len(turns) == 2 and rec['task'] == turns[1][0] == turns[0][0] + 'r', (rec, turns, said)
assert pictures(farm / 'out') == want, 'the pictures of a pass nobody stopped'
one, two = [lib.read_json(run / 'tasks' / (t[0] + '.json')) for t in turns]
assert two['minutes'] == one['minutes'] and two['cmd'] == one['cmd'] and two['ro'] == one['ro'] + ['%s:before' % (run / 's' / one['name'])], (one, two)
rep = lib.read_json(run / 's' / two['name'] / 'work' / 'out' / 'lensfilm_run.json')
assert rep['frames'] == N and rep['taken'] == 5, 'five whole pictures taken over, the broken one made again: %s' % rep.get('taken')
assert '12 of 12 frames' in (run / 's' / two['name'] / 'work' / 'out' / 'log.txt').read_text()

lost = dict(task=one['name'], lost=True)
assert dl._no_second(lost, 0, 1, None, 'before') is None and dl._no_second(lost, 0, 1, None), 'its node ended: there is something to go on from'
assert dl._no_second(dict(task='look_nobody_took', lost=True), 0, 1, None, 'before')
job = (str(farm / 'exr' / '1001.exr'), 'x', LOOK, {}, None, None, 7, 1)
keys = {lf._asked(job)}
(root / 'other.ocio').write_text('ocio_profile_version: 2\n')
os.environ['OCIO'] = str(root / 'other.ocio')
assert lf._asked(job) not in keys, 'a picture made under another colour configuration is not the same picture'
del os.environ['OCIO']

# ---------------------------------------------------------------- 3. by hand, in the folder of a variant
v = run / 'variants' / 'low'
vfarm = farm_of(v)
write(v / 'plan.json', dict(resolution=RES))
write(v / 'ask.json', dict(name='low'))                 # what variant.py leaves in the folder of a variant: lookfarm tells one by it (_variant)
write(v / 'config.json', dict(variant='low', src=str(run), film_look=LOOK, film_look_jobs=2))
ident = lookfarm._ident(lf.json.dumps(LOOK, sort_keys=True), ['%04d' % (1000 + f) for f in range(1, N + 1)], lib.read_json(vfarm / 'plan.json'))
failed = v / 's' / 'look_of_fewer_frames' / 'attempt-x' / 'out'          # (an extra frame came since: the pass has another name now)
shutil.copytree(next((run / 's' / one['name']).glob('attempt-*')) / 'out', failed)


def hand(folder, *more, ok=True):
    p = subprocess.run([sys.executable, '-B', str(c2vtree.find('lookfarm.py', tree)), 'apply', str(folder), '--jobs', '2', *more], capture_output=True, text=True, timeout=300)
    assert (p.returncode == 0) == ok, p.stdout[-1500:] + p.stderr[-2500:]
    return p.stdout + p.stderr


busy = v / 'q' / 'run' / 'c_look_of_fewer_frames.json@n1'
busy.parent.mkdir(parents=True)
busy.write_text('{}')
before = pictures(vfarm / 'out')
assert 'has not ended yet' in hand(v, ok=False) and pictures(vfarm / 'out') == before and not list(vfarm.glob('byhand_*'))
write(v / 'q' / 'done' / 'look_of_fewer_frames.json', dict(rc=1))        # it failed, and its claim was left behind
publish(vfarm, 4, light=.2)                              # this frame was rendered again since: what the task made of it no longer counts
hand(v)
got = lib.read_json(vfarm / 'look.json')
assert got['state'] == 'applied' and got['task'] == 'by hand' and got['look'] == 'in config.json' and not got['neutral'], got
mine = pictures(vfarm / 'out')
assert {k for k in want if mine[k] != want[k]} == {'1004.png'} and sorted(mine) == sorted(want)
assert lib.read_json(vfarm / ('byhand_' + ident) / 'lensfilm_run.json')['taken'] == 4, 'the pictures of the failed task are not made again'


def nothing(*a, **k):
    raise AssertionError('no further task: the pass is done')


again = lookfarm.apply(v, vfarm, lib.read_json(v / 'config.json'), RES, task=nothing, wait=nothing, log=note)
assert again['state'] == 'applied' and again['id'] == got['id'] and pictures(vfarm / 'out') == mine

# ---------------------------------------------------------------- 4. the pass of a small camera, by hand
c = root / 'phone'
cfarm = farm_of(c)
conf = dict(res=RES, film_look='none', film_look_camera='phone', film_look_jobs=2)
write(c / 'config.json', conf)
lib.C.RUN, lib.C.S, lib.C.Q = c, c / 's', c / 'q'
for d in ('q/done', 'q/run', 'q/todo', 's', 'tasks', 'lease'):
    (c / d).mkdir(parents=True, exist_ok=True)
pin(c)


def broken(names):
    for n in names:
        write(c / 'q/done' / (n + '.json'), dict(name=n, rc=1, question=lib.read_json(c / 'tasks' / (n + '.json'))['question'], start=time.time() - 5, end=time.time()))
    return lib.wait(names)


try:
    lookfarm.apply(c, cfarm, conf, RES, wait=broken, log=note)
    raise AssertionError('a camera pass that failed lets no film be made')
except RuntimeError as e:
    assert 'A resume reuses ended tasks' in str(e) and 'lookfarm.py apply %s' % c in str(e) and '--look' not in str(e), str(e)
for f in (0, N + 1):                                     # extra frames of the shot that came after the pass was asked for
    publish(cfarm, f)
hand(c)
rec = lib.read_json(cfarm / 'look.json')
assert rec['state'] == 'applied' and rec['frames'] == N and rec['id'] == lookfarm._ident(lookfarm.camera(None, conf), ['%04d' % (1000 + f) for f in range(1, N + 1)],
                                                                                     lib.read_json(cfarm / 'plan.json')), rec
assert lookfarm.aside(cfarm, log=note) == 2, 'the extra frames wait for the pass of later frames, as after a pass that went well'

# ---------------------------------------------------------------- 5. no size, no work
u = run / 'variants' / 'unsized'
farm_of(u)
write(u / 'config.json', dict(film_look='none'))
out = hand(u, ok=False)
assert 'does not say the size of its frames' in out and 'Traceback' not in out and not list((u / 'farm').glob('byhand_*')), out[-800:]
print('look by hand: a stopped pass goes on where it stopped (5 of %d pictures taken over), and by hand it is done in a variant and after a camera pass' % N)
