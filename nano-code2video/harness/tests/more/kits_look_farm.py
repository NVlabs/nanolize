# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The look after the farm, on the CPU: what the farm worker writes with the key off and on, and the pass that
finishes the EXR frames before the film (lookfarm.py, the hunks in pworker.py, kit/lensfilm run).

1. Off. The real worker renders a small Blender scene whose compositor has the kit's lens layer, once in a run
   without the key and once with `film_look: null`: the same PNG (every chunk of the file but the date and the render
   times that Blender stamps into each render, so the same compressed picture data) and no farm/exr.
2. On (`film_look: "none"`). Each frame also has farm/exr/NNNN.exr (RGB, half float, ZIP, light above white kept),
   published before the frame's receipt; farm/exr/S1.json holds the scene's view settings and a seed; the lens
   layer was left out, so the PNG differs from the one of 1, and it is still a picture the farm's check admits.
   A lens layer that somebody rewired cannot be taken out: that shot is rendered as it is and the record says so.
3. The pass, run for real as the code task it is: the finished pictures are admitted like the farm's own and go
   to farm/out, the farm's pictures to farm/plain (same bytes), and with the neutral look a finished picture is
   the farm's own picture to within two 8-bit steps: the EXR is scene-linear and nothing but the display transform
   was applied. A second start hands out nothing. The record names look, frames, seconds and bytes.
4. A look with an unknown parameter: the pass fails, farm/out is as it was, the record says so, nothing raises.
5. A look of the film's own (grain, fall-off): a new task; the pictures of the look before go to farm/was/<id>.
6. `restore` puts the farm's pictures back (same bytes); a look taken off by hand stays off at the next start;
   `apply` by hand finishes the same EXR frames again.
7. The guard: the scene waits when the run's file system has less free than the estimate plus the margin.
8. A shot with extra frames ("handles", frames before its first and after its last one under the shot's own numbers).
   The worker writes their EXR like any frame's; the guard counts them (from the open plan, and before the plan from
   the config's and each shot's `handle`, cut to what the picture numbers leave room for). The pass finishes the
   extra frames that are there when it is handed out, one side only among them; a frame the farm publishes while
   the pass runs fails nothing, and afterwards it gets the same look from one more task (`more`), its own picture
   kept in farm/plain. An extra frame rendered when farm/out holds finished pictures is judged against the farm's
   own pictures of its shot. One that no node finishes in time is set aside, never shown beside finished pictures,
   and a later start finishes it.

    python kits_look_farm.py TREE        exit 0 = pass       (Blender's Python; Blender on PATH; no GPU)
"""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403  (a private run: lib.C.RUN, run, write, record, execute, blend, kit, root, tree)

import numpy as np            # noqa: E402
import OpenImageIO as oiio    # noqa: E402
import evidence               # noqa: E402
import farmprice              # noqa: E402
import fq                     # noqa: E402
import lookfarm               # noqa: E402
import qcheck                 # noqa: E402
sys.path.insert(0, str(tree / 'kit' / 'lensfilm'))
import lensfilm as lf         # noqa: E402

HARNESS = Path.home() / 'work' / 'harness'          # the install of the sandbox: the same tree, its render set-up falls back to the CPU
RES, N = [96, 54], 3
said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))     # noqa: E731

# ---------------------------------------------------------------- a shot file with the kit's lens layer
script = root / 'make.py'
script.write_text('''
import bpy, sys
out, kitdir, out2, out3 = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, kitdir)
import filmlook
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 4
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = %d, %d, 100
sc.frame_start, sc.frame_end = 1, %d
sc.render.dither_intensity = 0.0
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'
cube = bpy.data.objects['Cube']
cube.keyframe_insert('location', frame=1)
cube.location.x += 1.5
cube.keyframe_insert('location', frame=%d)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0.0, 0.0, 1.8))
lamp = bpy.context.object
mat = bpy.data.materials.new('glow')
mat.use_nodes = True
bsdf = mat.node_tree.nodes['Principled BSDF']
bsdf.inputs['Emission Color'].default_value = (1.0, 0.7, 0.4, 1.0)
bsdf.inputs['Emission Strength'].default_value = 60.0
lamp.data.materials.append(mat)
print('LENS', filmlook.lens(sc))
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
sc.node_tree.nodes['FILM_lens_in'].name = 'MY_in'      # the same shot after somebody rewired its lens layer: the entry has another name
bpy.ops.wm.save_as_mainfile(filepath=out2, copy=True)
sc.node_tree.nodes['MY_in'].name = 'FILM_lens_in'      # the first shot again, moving at one speed before, through and after the shot
cube.animation_data_clear()
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
for frame, x in ((-10, -1.0), (30, 3.0)):
    cube.location.x = x
    cube.keyframe_insert('location', index=0, frame=frame)
bpy.ops.wm.save_as_mainfile(filepath=out3, copy=True)
''' % (RES[0], RES[1], N, N))
shot, shot2, shot3 = root / 'shot.blend', root / 'shot2.blend', root / 'shot3.blend'
blend(script, shot, kit(), shot2, shot3)
assert shot.stat().st_size > 1000
sha = evidence.digest(shot)
groups = [dict(sid='S1', blend=str(shot), expect_s=5.0, frames=N, length=N, pick=None, version='S1a', sha256=sha)]
IDS = [1000 + f for f in range(1, N + 1)]


def farm_run(r, plan=None, **cfg):
    """A run folder with an open farm of one chunk, pinned to the sandbox's install as a real run is."""
    for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs', 'late'):
        (r / 'farm' / d).mkdir(parents=True, exist_ok=True)
    write(r / 'config.json', dict(res=RES, frames=N, **cfg))
    write(r / 'sched.json', dict(script='sched.py'))
    write(r / 'farm' / 'plan.json', dict(groups=plan or groups, created=time.time(), chunks=1, lost=[]))
    (r / 'farm' / 'todo' / fq.chunk_name(0, 0, 15.0)).write_text(json.dumps(dict(frames=IDS, group=[0, 'S1'])))
    write(r / 'farm' / 'open', time.time())
    return r


def worker(r, wid='w1'):
    """The real worker of the sandbox's install on this farm. The run is pinned to that install while it renders
    (a run of the fixture is pinned to the tree, whose render set-up has no CPU fallback) and as before afterwards."""
    pin = r / 'release.sha256'
    before = pin.read_text() if pin.exists() else None
    subprocess.run([sys.executable, '-B', '-c', 'import json, sys\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1])\nimport c2vtree, release\n'
                    'r = Path(sys.argv[2])\n(r / "release.sha256").write_text(release.identity(json.loads((r / "config.json").read_text()), "sched.py") + "\\n")',
                    str(HARNESS), str(r)], check=True)
    try:
        return render(r, wid)
    finally:
        if before is not None:
            pin.write_text(before)


def render(r, wid):
    p = subprocess.run(['blender', '-b', '--factory-startup', '-t', '2', '-P', str(HARNESS / 'node' / 'pworker.py'), '--', '--farm', str(r / 'farm'),
                        '--wid', wid, '--deadline', str(time.time() + 900), '--idle', '1'], capture_output=True, text=True, timeout=600)
    assert p.returncode == 0, (p.stdout[-2500:], p.stderr[-1500:])
    return p.stdout


def files(folder, ext):
    return {p.name: p.read_bytes() for p in sorted(Path(folder).glob('*' + ext)) if not p.name.startswith('.')}


def chunks(data):
    """The chunks of a PNG without the text Blender stamps into every render (its date and its render times)."""
    out, i = [], 8
    while i + 8 <= len(data):
        n, kind = struct.unpack('>I4s', data[i:i + 8])
        body = data[i + 8:i + 8 + n]
        key = body.split(b'\0')[0] if kind == b'tEXt' else b''
        if not (key in (b'Date', b'RenderTime', b'Time') or key.startswith(b'cycles.')):
            out.append((kind, body))
        i += 12 + n
    return out


def pixels(data_or_path):
    if isinstance(data_or_path, bytes):
        tmp = root / 'pixels.png'
        tmp.write_bytes(data_or_path)
        data_or_path = tmp
    return lf.read_png(data_or_path).astype(np.int16)


# ---------------------------------------------------------------- 1. off
a, b = farm_run(root / 'a'), farm_run(root / 'b', film_look=None)
worker(a)
worker(b)
pa, pb = files(a / 'farm' / 'out', '.png'), files(b / 'farm' / 'out', '.png')
assert sorted(pa) == sorted(pb) == ['%04d.png' % i for i in IDS], (sorted(pa), sorted(pb))
assert all(np.array_equal(pixels(pa[n]), pixels(pb[n])) for n in pa), 'with the key off the worker renders the picture it renders without the key'
assert all(chunks(pa[n]) == chunks(pb[n]) and len(chunks(pa[n])) >= 3 for n in pa), 'and writes the same file, but for the date and render time Blender stamps into it'
ra, rb = [{k: json.loads(v) for k, v in files(x / 'farm' / 'out', '.json').items()} for x in (a, b)]
drop = ('render_s', 'begin', 'sha256')           # how long a render took and when it began, and the digest of a file that carries a date
assert set(ra) == {'%04d.json' % i for i in IDS} and all({k: v for k, v in ra[n].items() if k not in drop} == {k: v for k, v in rb[n].items() if k not in drop} for n in ra)
assert not (a / 'farm' / 'exr').exists() and not (b / 'farm' / 'exr').exists(), 'off: nothing under farm/exr'
assert all('exr_bytes' not in json.loads(line) for line in (b / 'farm' / 'records' / 'w1.jsonl').read_text().splitlines())
print('off: %d frames, the same picture data without the key and with film_look: null; no farm/exr' % len(pa))

# ---------------------------------------------------------------- 2. on
farm = run / 'farm'
cfg = dict(res=RES, frames=N, film_look='none', film_look_jobs=2)
farm_run(run, film_look='none', film_look_jobs=2)
worker(run)
mine = files(farm / 'out', '.png')
lens = [float(np.abs(pixels(mine[n]) - pixels(pa[n])).mean()) for n in pa]
assert sorted(mine) == sorted(pa) and min(lens) > 0.5, 'on: the scene\'s lens layer is left out of the farm\'s picture (%s)' % lens
evidence.farm(farm / 'out', groups, RES)                       # still pictures the farm's own check admits
shotrec = json.loads((farm / 'exr' / 'S1.json').read_text())
assert shotrec['shot'] == 'S1' and shotrec['lens_nodes_removed'] > 5 and shotrec['lens_nodes_left'] == 0 and isinstance(shotrec['seed'], int), shotrec
assert shotrec['view'] == dict(display='sRGB', view_transform='AgX', look='AgX - Medium High Contrast', exposure=0.0, gamma=1.0,
                               use_curve_mapping=False, use_white_balance=False), shotrec['view']
sizes = {}
for i in IDS:
    e = farm / 'exr' / ('%04d.exr' % i)
    inp = oiio.ImageInput.open(str(e))
    spec = inp.spec()
    inp.close()
    assert (spec.width, spec.height, spec.nchannels) == (RES[0], RES[1], 3) and spec.format == oiio.HALF and str(spec.getattribute('compression')).startswith('zip'), \
        (spec.width, spec.height, spec.nchannels, str(spec.format), spec.getattribute('compression'))
    lin = lf.read_exr(e)
    assert lin.max() > 2.0, 'the EXR is scene-linear: the lamp is far above white (%.2f)' % lin.max()
    assert e.stat().st_mtime_ns <= (farm / 'out' / ('%04d.json' % i)).stat().st_mtime_ns, 'the EXR is there before the receipt says done'
    spec = oiio.ImageInput.open(str(farm / 'out' / ('%04d.png' % i))).spec()
    assert spec.format == oiio.UINT8 and spec.nchannels == 3, 'the picture is the 8-bit RGB PNG it was before'
    sizes[i] = e.stat().st_size
recs = [json.loads(line) for line in (farm / 'records' / 'w1.jsonl').read_text().splitlines()]
assert {r['frame']: r['exr_bytes'] for r in recs if r.get('published')} == sizes, 'the worker\'s record has the size of each EXR'
assert not [p for p in (farm / 'exr').iterdir() if p.name.startswith('.')]
print('on: %d EXR frames (half float, zip, %d bytes), S1.json, %d lens nodes left out' % (len(sizes), sum(sizes.values()), shotrec['lens_nodes_removed']))
# a lens layer that was rewired cannot be taken out: the shot is rendered as it is, the farm goes on, and it is said
keep, groups[0] = dict(groups[0]), dict(groups[0], blend=str(shot2), sha256=evidence.digest(shot2))
c = farm_run(root / 'c', film_look='none')
worker(c)
groups[0] = keep
left = json.loads((c / 'farm' / 'exr' / 'S1.json').read_text())
assert left['lens_nodes_removed'] == 0 and left['lens_nodes_left'] > 5 and len(files(c / 'farm' / 'exr', '.exr')) == N, left
assert all(np.array_equal(pixels(v), pixels(pa[n])) for n, v in files(c / 'farm' / 'out', '.png').items()), 'the picture with its own lens layer, as without the key'
assert lookfarm.warnings(c / 'farm') and 'S1 kept its own lens layer' in lookfarm.warnings(c / 'farm')[0] and lookfarm.warnings(farm) == []

# ---------------------------------------------------------------- 3. the pass


def carried(ok=True, before=None):
    """What a node does between the hand-out and the wait: run the task for real (BEFORE: what happens first)."""
    def wait(names):
        for n in names:
            if lib.read_json(run / 'q' / 'done' / (n + '.json')) is None:
                if before:
                    before()
                execute(run / 's' / n, ok=ok)
        return lib.wait(names)
    return wait


rec = lookfarm.apply(run, farm, cfg, RES, wait=carried(), log=note)
assert rec and rec['state'] == 'applied' and rec['neutral'] is True and rec['look'] == 'none' and rec['frames'] == N and rec['warnings'] == [], (rec, said)
assert rec['shots'][0]['shot'] == 'S1' and (rec['shots'][0]['first'], rec['shots'][0]['last'], rec['shots'][0]['frames']) == (IDS[0], IDS[-1], N), rec['shots']
assert rec['exr_files'] == N and rec['exr_bytes'] == sum(sizes.values()) and rec['finished_bytes'] > 0 and rec['pass_s'] >= 0 and rec['cpu_s_per_frame'] > 0, rec
assert lib.read_json(farm / 'look.json') == rec and rec['farm_pictures'] == str(farm / 'plain')
task = lib.read_json(run / 'tasks' / (rec['task'] + '.json'))
assert task['kind'] == 'cmd' and task['ngpu'] == 0 and task['minutes'] == 15 and '--look none --jobs 2' in task['cmd'], task
assert sorted(task['ro']) == sorted(['%s:exr' % (farm / 'exr'), '%s:frames' % (farm / 'out')]), task['ro']
assert files(farm / 'plain', '.png') == mine and len(files(farm / 'plain', '.json')) == N, 'the farm\'s pictures are kept, byte for byte'
done = files(farm / 'out', '.png')
evidence.farm(farm / 'out', groups, RES)
worst = 0
for n in mine:
    d = np.abs(pixels(done[n]) - pixels(mine[n]))
    worst = max(worst, int(d.max()))
    assert d.max() <= 2 and (d > 1).mean() < 0.005, 'neutral look = the farm\'s own picture (%s: max %d, over one step %.4f)' % (n, d.max(), (d > 1).mean())
    r = json.loads((farm / 'out' / n.replace('.png', '.json')).read_text())
    assert r['sha256'] == hashlib.sha256(done[n]).hexdigest() and r['look_id'] == rec['look_id'] and r['blend_sha256'] == sha and 'render_s' in r, r
tasks = sorted(p.name for p in (run / 'tasks').iterdir())
assert lookfarm.apply(run, farm, cfg, RES, wait=carried(), log=note) == rec and sorted(p.name for p in (run / 'tasks').iterdir()) == tasks, 'a restart applies nothing again'
write(run / 'stage' / '7-film.json', dict(frames=N, _start=1.0, _end=2.0))
noted = lookfarm.note(run, farm, cfg, log=note)
assert lib.read_json(run / 'stage' / '7-film.json') == dict(frames=N, _start=1.0, _end=2.0, look=noted) and noted['state'] == 'applied' and noted['key'] == 'none'
assert 'film look %s' % rec['look_id'] in qcheck.collect(run, cfg, result=root / 'no_report', log=note)['pictures'], 'the quality check says which pictures it read'
print('pass: neutral look on %d frames, at most %d codes from the farm\'s own pictures; %.1f s of one core a frame here' % (N, worst, rec['cpu_s_per_frame']))

# ---------------------------------------------------------------- 4. a look that cannot be applied
bad = root / 'bad_look.json'
bad.write_text(json.dumps(dict(grian=dict(amount=0.1))))
fail = lookfarm.apply(run, farm, dict(cfg, film_look=str(bad)), RES, wait=carried(ok=False), log=note)
assert fail['state'] == 'failed' and 'grian' in fail['error'] and fail['look'] == str(bad) and fail['exr_files'] == N, fail
assert files(farm / 'out', '.png') == done and files(farm / 'plain', '.png') == mine, 'a pass that fails changes no picture'
assert any('FAILED' in s for s in said), said
gone = lookfarm.apply(run, farm, dict(cfg, film_look=str(root / 'no_such_look.json')), RES, wait=carried(), log=note)
assert gone['state'] == 'failed' and files(farm / 'out', '.png') == done, gone

# ---------------------------------------------------------------- 5. a look of the film's own
own = root / 'look.json'
own.write_text(json.dumps(dict(name='test', grain=dict(amount=0.25), vignette=dict(amount=0.5))))
rec2 = lookfarm.apply(run, farm, dict(cfg, film_look=str(own)), RES, wait=carried(), log=note)
assert rec2['state'] == 'applied' and rec2['neutral'] is False and rec2['look'] == str(own) and rec2['task'] != rec['task'] and rec2['look_id'] != rec['look_id'], rec2
graded = files(farm / 'out', '.png')
assert all(graded[n] != done[n] for n in done) and files(farm / 'plain', '.png') == mine
evidence.farm(farm / 'out', groups, RES)
corner = np.mean([pixels(graded[n])[:6, :6].mean() - pixels(done[n])[:6, :6].mean() for n in done])
assert corner < -2, 'the fall-off of the look darkens the corner (%.1f codes)' % corner
inline = lookfarm.apply(run, farm, dict(cfg, film_look=json.loads(own.read_text())), RES, wait=carried(), log=note)
assert inline['state'] == 'applied' and inline['id'] == rec2['id'] and files(farm / 'out', '.png') == graded, 'the same look given in config.json is the same pass'

# ---------------------------------------------------------------- 6. taken off and applied by hand
assert lookfarm.restore(farm, log=note) == N
assert files(farm / 'out', '.png') == mine and not files(farm / 'plain', '.png'), 'restore: the farm\'s own pictures are back'
evidence.farm(farm / 'out', groups, RES)
assert files(farm / 'was' / rec2['id'], '.png') == graded and lib.read_json(farm / 'look.json')['state'] == 'restored'
assert lookfarm.apply(run, farm, dict(cfg, film_look=str(own)), RES, wait=carried(), log=note)['state'] == 'restored', 'a look taken off by hand stays off'
assert files(farm / 'out', '.png') == mine
write(run / 'hand' / 'contracts.json', dict(resolution=RES, shots=[dict(id='S1', frames=N)]))
p = subprocess.run([sys.executable, '-B', str(tree / 'lanework' / 'lookfarm.py'), 'apply', str(run), '--look', 'none', '--jobs', '2'], capture_output=True, text=True, timeout=300)
assert p.returncode == 0, p.stdout[-1500:] + p.stderr[-1500:]
hand = lib.read_json(farm / 'look.json')
assert hand['state'] == 'applied' and hand['task'] == 'by hand' and hand['neutral'] is True and files(farm / 'plain', '.png') == mine, hand
assert all(np.array_equal(pixels(v), pixels(done[n])) for n, v in files(farm / 'out', '.png').items()), 'by hand: the same pictures as the scheduler\'s pass'
p = subprocess.run([sys.executable, '-B', str(tree / 'lanework' / 'lookfarm.py'), 'status', str(run)], capture_output=True, text=True, timeout=60)
assert p.returncode == 0 and json.loads(p.stdout)['exr_files'] == N and json.loads(p.stdout)['key'] == 'none', p.stdout[-800:]
print('look: a failed pass changes nothing; a look of the film\'s own, restore, and apply by hand keep every earlier picture')

# ---------------------------------------------------------------- 7. the guard


class Refused(RuntimeError):
    def __init__(self, reason, resume=()):
        super().__init__(reason)
        self.resume = list(resume)


g = root / 'g'
(g / 'hand').mkdir(parents=True)
write(g / 'hand' / 'contracts.json', dict(shots=[dict(id='S1', frames=240), dict(id='S2', frames=480)]))
args = (g, g / 'farm', g / 'hand' / 'contracts.json', [3840, 2160])
GB = 2 ** 30
need = 720 * 3840 * 2160 * 7.0
assert lookfarm.guard(*args, dict(), Refused, free=0) is None and lookfarm.guard(*args, dict(film_look=''), Refused, free=0) is None, 'off: no guard'
est = lookfarm.guard(*args, dict(film_look='none'), Refused, free=need + 11 * GB, log=note)
assert est['frames'] == 720 and est['need_bytes'] == int(need) and est['margin_bytes'] == 10 * GB, est
now = dict(stage='5-fix')
try:
    lookfarm.guard(*args, dict(film_look='none'), Refused, now, free=need + 9 * GB, log=note)
    raise AssertionError('the guard let a farm open without room for its EXR frames')
except Refused as e:
    assert now['stage'] == '6-farm' and '720 frames' in str(e) and '--resume' in e.resume[0] and '"film_look": null' in e.resume[0], (str(e), e.resume)
assert lookfarm.guard(*args, dict(film_look='none', film_look_margin_gb=1, film_look_px_bytes=3.5), Refused, free=need / 2 + 2 * GB, log=note)['need_bytes'] == int(need / 2)
assert lookfarm.guard(*args, dict(film_look='none', farm_frames=[1, 6, 12]), Refused, free=11 * GB, log=note)['frames'] == 6, 'chosen frames only'
assert lookfarm.guard(run, farm, run / 'hand' / 'contracts.json', RES, cfg, Refused, free=11 * GB, log=note)['frames'] == N, 'an open farm: its own plan'
(g / 'stage').mkdir()
write(g / 'stage' / '6-farm.json', dict(frames=720))
assert lookfarm.guard(*args, dict(film_look='none'), Refused, free=0) is None, 'a farm that is done needs no room'
assert lookfarm.minutes(720, [3840, 2160], dict()) > 40 and lookfarm.minutes(3, RES, dict()) == 15 and lookfarm.minutes(3, RES, dict(film_look_min=7)) == 7
print('guard: waits under the estimate plus the margin (720 4K frames: %.1f GB + 10 GB)' % (need / GB))

# ---------------------------------------------------------------- 8. the extra frames of a shot ("handles")
H = 2
hgroups = [dict(groups[0], blend=str(shot3), sha256=evidence.digest(shot3), handle=H)]
hcfg = dict(res=RES, frames=N, film_look=str(own), film_look_jobs=2, handle=H)
hrun = farm_run(root / 'h', plan=hgroups, film_look=str(own), film_look_jobs=2, handle=H)
hfarm = hrun / 'farm'
OWN3, EXTRA = ['%04d' % x for x in IDS], ['%04d' % x for x in farmprice.handle_ids(1000, N, H)]          # 1000, 1004, 0999, 1005
late = lambda k, ids: (hfarm / 'late' / fq.chunk_name(0, k, 15.0, late=True)).write_text(json.dumps(dict(frames=ids, group=[0, 'S1'], handle=H)))   # noqa: E731
late(1, [int(x) for x in EXTRA[:3]])
log1 = worker(hrun)
got = lookfarm._receipts(hfarm / 'out')
assert sorted(got) == sorted(OWN3 + EXTRA[:3]) and all(bool(r.get('handle')) == (st in EXTRA) for st, r in got.items()), (sorted(got), log1[-3000:])
assert sorted(p.stem for p in (hfarm / 'exr').glob('*.exr')) == sorted(got), 'an extra frame has its EXR under its own shot\'s number'
assert lookfarm.guard(hrun, hfarm, hrun / 'hand' / 'contracts.json', RES, hcfg, Refused, free=11 * GB, log=note)['frames'] == N + 2 * H, 'an open farm: its plan with the extra frames'
held = root / 'held'
held.mkdir()
for ext in ('.png', '.json'):                              # 0999 is not there yet when the pass is handed out ...
    os.replace(hfarm / 'out' / ('0999' + ext), held / ('0999' + ext))
plain = files(hfarm / 'out', '.png')


def arrives(st):
    def come():                                            # ... and the farm publishes it while the pass runs
        for ext in ('.png', '.json'):
            shutil.copyfile(held / (st + ext), hfarm / 'out' / (st + ext))
    return come


def looked(folder, rec):
    return sorted(st for st, r in lookfarm._receipts(folder).items() if r.get('look_id') == rec['look_id'])


hrec = lookfarm.apply(hrun, hfarm, hcfg, RES, wait=carried(before=arrives('0999')), log=note)
assert hrec['state'] == 'applied' and hrec['frames'] == 5 and (hrec['shots'][0]['first'], hrec['shots'][0]['last']) == (1000, 1004), (hrec, said[-3:])
evidence.farm(hfarm / 'out', hgroups, RES)
assert looked(hfarm / 'out', hrec) == sorted(OWN3 + EXTRA[:2]) and sorted(lookfarm._receipts(hfarm / 'out')) == sorted(OWN3 + EXTRA[:3]), \
    'the pass finishes the frames that were there when it was handed out, one extra frame on one side only among them; a frame that comes meanwhile fails nothing'
assert files(hfarm / 'plain', '.png') == plain
before = sorted(p.name for p in (run / 'tasks').iterdir())
hrec2 = lookfarm.more(hrun, hfarm, hcfg, RES, wait=carried(), log=note)
top = [n for n in sorted(p.name for p in (run / 'tasks').iterdir()) if n not in before]
assert hrec2['state'] == 'applied' and hrec2['frames'] == 6 and [v['state'] for v in hrec2['later'].values()] == ['applied'] and len(top) == 1, hrec2
job = lib.read_json(run / 'tasks' / top[0])
assert '--frames frames.json' in job['cmd'] and job['ro'] == ['%s:exr' % (hfarm / 'exr'), '%s:frames' % (hfarm / 'plain')], job
assert looked(hfarm / 'out', hrec) == sorted(OWN3 + EXTRA[:3]) == sorted(lookfarm._receipts(hfarm / 'out')), 'the frame that came later has the same look'
assert files(hfarm / 'plain', '.png') == dict(plain, **{'0999.png': (held / '0999.png').read_bytes()}), 'and the farm\'s own picture of it is kept'
corner = pixels(hfarm / 'out' / '0999.png')[:6, :6].mean() - pixels(held / '0999.png')[:6, :6].mean()
assert corner < -2, 'the fall-off of the look is on the extra frame (%.1f codes)' % corner
assert lookfarm.more(hrun, hfarm, hcfg, RES, wait=carried(), log=note) == hrec2 and len(list((run / 'tasks').iterdir())) == len(before) + 1, 'nothing new: no task'

late(2, [int(EXTRA[3])])                                    # the last extra frame is rendered when farm/out holds finished pictures
log2 = worker(hrun, 'w2')
recs = {w: [json.loads(x) for x in (hfarm / 'records' / (w + '.jsonl')).read_text().splitlines()] for w in ('w1', 'w2')}
first = [r for r in recs['w1'] if r.get('frame') == 1004 and r.get('published')]
last = [r for r in recs['w2'] if r.get('frame') == 1005 and r.get('published')]
assert first and last and last[0]['edge'] == first[0]['edge'], ('an extra frame is judged against the farm\'s own pictures of its shot, not the finished ones', recs['w2'], log2[-2000:])
assert fq.handles(hfarm)['S1']['have'] == H and looked(hfarm / 'out', hrec) == sorted(OWN3 + EXTRA[:3])
nobody = lambda names: {n: dict(rc=-9, lost=True) for n in names}     # noqa: E731  (no node ran the task in time)
lost = lookfarm.more(hrun, hfarm, hcfg, RES, wait=nobody, log=note)
assert lost['state'] == 'applied' and lost['frames'] == 6 and sorted(v['state'] for v in lost['later'].values()) == ['applied', 'failed'], lost
assert sorted(lookfarm._receipts(hfarm / 'out')) == sorted(OWN3 + EXTRA[:3]) == looked(hfarm / 'out', hrec) and (hfarm / 'plain' / '1005.png').is_file(), \
    'an extra frame that could not be finished is set aside: farm/out never holds two kinds of picture'
assert fq.handles(hfarm)['S1']['have'] == 1 and lookfarm.more(hrun, hfarm, hcfg, RES, wait=nobody, log=note) == lost
told = json.loads((hrun / 'film' / 'delivery.json').read_text())['lacks']         # the scene's record says what stays out of the film
assert 'extra frames of the shots did not get the film look' in told['film look of later frames']['what'], told
hnote = lookfarm.note(hrun, hfarm, hcfg, log=note)
p = subprocess.run([sys.executable, '-B', str(tree / 'lanework' / 'lookfarm.py'), 'status', str(hrun)], capture_output=True, text=True, timeout=60)
assert hnote['waiting'] == 1 and p.returncode == 0 and json.loads(p.stdout)['waiting_in_plain'] == ['1005'] and json.loads(p.stdout)['not_finished_in_out'] == [], (hnote, p.stdout[-800:])
whole = lookfarm.apply(hrun, hfarm, hcfg, RES, wait=carried(), log=note)          # a later start of the scheduler, with a node
assert whole['frames'] == 7 and looked(hfarm / 'out', hrec) == sorted(OWN3 + EXTRA) and fq.handles(hfarm)['S1']['have'] == H, whole
assert sorted(v['state'] for v in whole['later'].values()) == ['applied', 'applied'] and lookfarm.note(hrun, hfarm, hcfg, log=note)['waiting'] == 0
assert 'film look of later frames' not in json.loads((hrun / 'film' / 'delivery.json').read_text())['lacks'], 'finished by a later start: the sentence goes'

g2 = root / 'g2'
(g2 / 'hand').mkdir(parents=True)
write(g2 / 'hand' / 'contracts.json', dict(shots=[dict(id='S1', frames=240), dict(id='S2', frames=995, handle=20), dict(id='S3', frames=100, handle=0)]))
args2 = (g2, g2 / 'farm', g2 / 'hand' / 'contracts.json', [1920, 1080])
est = lookfarm.guard(*args2, dict(film_look='none', handle=12), Refused, free=1000 * GB, log=note)
assert (est['frames'], est['extra_frames']) == (1335 + 2 * (12 + 4), 2 * (12 + 4)), ('the config\'s handle, a shot\'s own, and only what its numbers leave room for', est)
assert lookfarm.guard(*args2, dict(film_look='none'), Refused, free=1000 * GB, log=note)['frames'] == 1335 + 2 * 4
assert lookfarm.guard(*args2, dict(film_look='none', handle=12, farm_frames=[1, 6]), Refused, free=1000 * GB, log=note)['extra_frames'] == 0
print('extra frames: EXR and look like any frame; one that comes during or after the pass, or not at all, fails nothing and is never shown without the look')
print('PASS')
