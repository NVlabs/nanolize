# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A whole scene in one process on a CPU, with stand-in sessions and stand-in render tasks. For plumbing tests only.

    python _scene.py TREE RUN [--resume]          environment: CASE, KILL, CONFIG, PLUG

The scheduler of TREE runs here. Every task it hands out is carried out at once by a local consumer: a session by
kit/fake.py, a command by small files that pass the evidence checks, the farm by one small PNG per frame. No model,
no Blender, no GPU. A second call on the same RUN is a restart of the scheduler.

As in a real scene, the pictures of one render task differ from those of every other (each task has a tone of its
own, kept in RUN/warm/tones.json so that a restart gives a task the same pictures): two candidates, a fix and the
file before it, a finish and the file as it is are different pictures, and their judges are asked.

KILL=before_<stage>   this process is killed just before that stage's file is written
KILL=<task>           ... just after that task is published
CASE=healthy          (default) two shots, three authors per shot, round 2 with a hero, a fix, a look pass, the farm
CASE=nocrops          the round-2 views show no crop of the hero package
CASE=oneauthor        two of the three authors of S1 fail
CASE=reuse            `reuse_set` is on: a selected set that a trial has built already is not built again
CASE=identical        every render task leaves the same pictures: no pair of pictures differs anywhere
CASE=samehero         only the two round-2 trials leave the same pictures: the hero's crops do not differ
CONFIG={json}         keys added to the configuration of a new run
SIZE=WxH              the size of the stand-in pictures and of the run's frames (default 128x72)
PLUG=file.py          a test's own stand-ins: its function task_done(name, task, work, role) is called when a task has
                      been carried out and before its result is published (see _hooks_scene.py)
Prints one line `RESULT {json}` with the exit code of the scheduler.

Adapted from the driver of the second review of the eleven patches (fix/ver/V5_corebreak/work/out/probes/demo.py).
"""
import contextlib
import functools
import hashlib
import io
import json
import os
import re
import runpy
import shlex
import signal
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

src, run = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
case, kill = os.environ.get('CASE') or 'healthy', os.environ.get('KILL')
restart = run.exists()
run.mkdir(parents=True, exist_ok=True)
os.environ.update(PILOT_FAKE='1', PILOT_FAKE_SLEEP='0', PILOT_NODE_NAME='n1')
sys.path.insert(0, str(src))
import c2vtree  # noqa: E402
sys.argv = [str(src / 'sched.py'), str(run)] + sys.argv[3:]
import lib  # noqa: E402
import evidence  # noqa: E402

lib.FF = str(Path.home() / 'bin/ffmpeg')
lib.WARM = run / 'warm'
lib.WARM.mkdir(exist_ok=True)
lib.pace = lambda block=True, until=None: None
lib._beat = lambda: None                            # one synchronous process: no heartbeat thread
plug = runpy.run_path(os.environ['PLUG']) if os.environ.get('PLUG') else {}
W, H, N, MID = 128, 72, 12, 6
if os.environ.get('SIZE'):                          # another frame size for the stand-in pictures: SIZE=256x144
    W, H = (int(x) for x in os.environ['SIZE'].split('x'))
IDS = ['AA', 'BB', 'CC']                            # the packages of the stand-in lead; BB is its hero


@functools.lru_cache(None)
def img(w, h, fmt='png', tone=0):
    """A test picture. Tone 0 is the plain one; every other tone is clearly another picture (hue and brightness)."""
    look = ',hue=h=%d:b=%.1f' % (5 * (7 * tone % 72), .4 * (tone % 5 + 1)) if tone else ''
    return subprocess.check_output([lib.FF, '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=s=%dx%d%s' % (w, h, look), '-frames:v', '1',
                                    '-threads', '1', '-c:v', fmt, '-f', 'image2pipe', '-'])


def tone_of(name):
    """The tone of a render task's pictures: its own, and the same after a restart (below 360 tasks no two are equal)."""
    if case == 'identical':
        return 0
    if case == 'samehero' and name in ('r2set', 'r2setb'):
        name = 'r2set'
    book = run / 'warm/tones.json'
    tones = lib.read_json(book, {}) or {}
    if name not in tones:
        tones[name] = len(tones) + 1
        write(book, tones)
    return tones[name]


if not restart:
    for pool, n in (('hi', 45), ('med', 280)):
        for i in range(n):
            (run / 'homes' / pool / str(i)).mkdir(parents=True)
    lib.write_json(run / 'config.json', dict(
        mode='team', frames=N, max_shots=2, min_shots=2, frames_min=N, frames_max=N, shot_cands=3, dp=0, surface=1, motion=1,
        res=[W, H], view_s=1, fable=False, frame_first=True, look_pass=True, look_variants={'dim': {'ambient': .8}},
        farm_frames=[1, MID, N], budget=dict(wide=5, medium=5, close=5), reuse_set=case == 'reuse'))
    if os.environ.get('CONFIG'):
        lib.write_json(run / 'config.json', dict(lib.read_json(run / 'config.json'), **json.loads(os.environ['CONFIG'])))
    lib.write_json(run / 'sched.json', dict(script='sched.py'))
    lib.release.pin(run, lib.read_json(run / 'config.json'), 'sched.py')

# the functions of the node agent, without its main loop
agent = dict(__file__=str(c2vtree.find('agent.py', src)), __name__='test_agent')
with patch.object(sys, 'argv', [str(c2vtree.find('agent.py', src)), str(run), '90']):
    exec(compile(c2vtree.find('agent.py', src).read_text().split('signal.signal(signal.SIGTERM, stop_now)')[0], str(c2vtree.find('agent.py', src)), 'exec'), agent)
fake = compile((src / 'kit/fake.py').read_text(), 'fake.py', 'exec')
submit, write = lib.submit, lib.write_json


def command(name, out):
    """Small files in the place of a render task's results, as kit/build.py, kit/shotcheck.py and kit/lookpass.py
    leave them."""
    shots = lib.read_json(out / 'contracts.json', lib.read_json(run / 'hand/contracts.json'))['shots']
    pic = functools.partial(img, tone=tone_of(name))
    if name.startswith('lk_'):                      # one finish of a locked shot
        sid = name.split('_')[1]
        base = Path(lib.C.SUB[name]['ro'][0].split(':')[0])
        blend = out / ('scene_%s.blend' % sid.lower())
        blend.write_bytes(b'x' * 2000)
        spec = json.loads(shlex.split(lib.C.SUB[name]['cmd'].split(' -- ')[1])[0])
        own = next((s['frames'] for s in (lib.read_json(base / 'contracts.json', {}) or {}).get('shots', []) if s['id'] == sid), N)      # the length of the locked shot
        write(str(blend) + '.json', dict(mid_frame_s=1, errors=[], spec=spec, protect=spec['protect'], optics_verified=True, optics_frames=own,
                                         optics_changed={}, blend_sha256=evidence.digest(blend), source_sha256=evidence.digest(base / blend.name)))
        (out / 'check').mkdir()
        for k in 'cs':
            (out / 'check' / ('crop_%s.png' % k)).write_bytes(pic(H, H))
        (out / 'check/mid.png').write_bytes(pic(W, H))
        (out / 'check/mid_small.jpg').write_bytes(pic(W, H, 'mjpeg'))
        return
    rep = dict(base={'ok': True}, per_shot=True, renders=[s['id'] + '_f%03d.png' % MID for s in shots],
               shots=[dict(camera='CAM_' + s['id'], id=s['id'], ok=True, frames=[1, s['frames']]) for s in shots],
               look={'ok': True}, finish={'ok': True}, packages=[dict(id=k, status='loaded') for k in IDS])
    for kind in ('surface', 'motion', 'cams'):
        if (out / (kind + '.py')).exists():
            rep[kind] = {'ok': True}
    write(out / 'setstats.json', dict(total={'objects': 50}, packages=dict.fromkeys(IDS + ['other'], {})))
    rep['saved'] = 'scene_%s.blend' % shots[-1]['id'].lower()
    (out / rep['saved']).write_bytes(b'B' * 2000)
    cmd = lib.C.SUB[name]['cmd']
    version = re.search(r'--version ([A-Z0-9]+) (\d+)', cmd)
    for s in shots:
        sid = s['id']
        at = int(version[2]) if version and version[1] == sid else None
        if name.startswith('ly_') or (at and '--strips' in cmd):
            frames = evidence.strip_frames(N, at) if at else [1, MID, N]
            write(out / 'strips' / (sid + '.json'), dict(shot=sid, frames=frames, python_drivers=0, animated_objects=2, change_share=.2))
            (out / 'strips' / (sid + '.jpg')).write_bytes(pic(3 * W, H, 'mjpeg'))
            for v in (1, 2, 3):
                (out / 'strips' / ('%s_%d.png' % (sid, v))).write_bytes(pic(W, H))
        views = out / 'views'
        crops = {k: [] if (case == 'nocrops' and k == 'BB' and name.startswith('r2set')) else [dict(file='%s_%s_1.png' % (k, sid), box=[0, 0, H, H])]
                 for k in IDS}
        for frame in [MID] + ([at] if at and at != MID else []):
            if frame != MID:
                views = views / 'at'
            view = pic if frame == MID else functools.partial(img, tone=tone_of(name + ':at'))
            write(views / (sid + '.json'), dict(shot=sid, frame=frame, visible=dict(by_package={k: dict(pixel_share=.2, pieces_ge_64px=14) for k in IDS}),
                                               packages={k: dict(pixel_share=.2, pieces_ge_64px=14, crops=crops[k]) for k in IDS}))
            (views / (sid + '_small.jpg')).write_bytes(view(W, H, 'mjpeg'))
            (views / (sid + '.png')).write_bytes(view(W, H))
            for k in IDS:
                for c in crops[k]:
                    (views / c['file']).write_bytes(view(H, H))
        (out / 'preview').mkdir(exist_ok=True)
        (out / 'preview' / (sid + '_f%03d.png' % MID)).write_bytes(pic(960, 540) if name.startswith('previs') else pic(W, H))
    if name.startswith('lock_'):                    # one shot, saved and checked
        sid = re.search('S[1-9]', name)[0]
        blend = out / ('scene_%s.blend' % sid.lower())
        blend.write_bytes(b'x' * 1200)
        rep['shots'] = [x for x in rep['shots'] if x['id'] == sid]
        n = next(s['frames'] for s in shots if s['id'] == sid)       # the length the contract of this lock gives the shot (12 unless a revision changes it)
        mid, third = (1 + n) // 2, [max(2, round(1 + (n - 1) / 3)), min(n - 1, round(1 + 2 * (n - 1) / 3))]
        rep.update(saved=blend.name, shot=dict(camera='CAM_' + sid, ok=(out / ('shot_%s.py' % sid.lower())).exists(), frames=[1, n]))
        rules = dict.fromkeys(('not_black frames_ok fps_ok resolution_ok camera_ok no_python_drivers_ok time_ok dof_ok camera_zone_ok '
                               'subject_in_frame_ok lens_ok something_moves_ok must_see_ok motion_ok').split(), True)
        camera = {}
        kind = next(s.get('camera_kind') for s in shots if s['id'] == sid)
        if kind:
            rules['camera_kind_ok'] = True
            camera['camera_kind'] = dict(ok=True, layer=True, kind=kind)
            rep['shots'][0]['camera_kind'] = dict(kind=kind)
        proofs = {'proof_f%03d.png' % mid: dict(size=[W, H]), 'strip.png': dict(frames=[1, third[0], third[1], n])}
        for f in (1, n):
            proofs['proof_f%03d.png' % f] = dict(size=[W // 2, H // 2])
        for f in third:
            proofs['small_f%03d.png' % f] = dict(size=[W // 4, H // 4])
        for k in 'clrsb':
            proofs['crop_%s.png' % k] = dict(box=[0, 0, H, H])
        visible = dict(pieces_ge_64px=12)
        present = set(IDS)
        if '--owner' in lib.C.SUB[name]['cmd']:
            # The right-hand crop sees the boxes of CC in S1. A shot outside a package's
            # declared scope must not receive even its module.
            for pkg, r in zip(rep['packages'], lib.read_json(out / 'regions.json')):
                if r.get('only_shots') and sid not in r['only_shots']:
                    pkg['status'] = 'outside shot'
                    present.remove(r['id'])
                    assert not (out / ('region_%s.py' % r['id'].lower())).exists()
            proofs['crop_r.png']['box'] = [W - H, 0, W, H]
            visible['crops'] = {k: {'BB': H * H // 8} for k in proofs if k.startswith('crop_')}
            if sid == 'S1' and 'CC' in present:
                visible['crops']['crop_r.png']['CC'] = H * H // 2
        (out / 'check').mkdir(exist_ok=True)
        for k, v in proofs.items():
            (out / 'check' / k).write_bytes(pic(*v.get('size', [W // 2, H // 2] if k == 'strip.png' else [H, H])))
        (out / 'check/mid_small.jpg').write_bytes(pic(W, H, 'mjpeg'))
        timing = {'est_frame_s': 1}
        if lib.C.SUB[name].get('proof'):            # config lock_queue: every still of the lock has a receipt (kit/lockqueue.py), all from the lock itself
            timing['samples'] = 16
            pin = dict(shot=sid, blend_sha256=evidence.digest(blend), camera='CAM_' + sid)
            stills = sorted(k for k in proofs if k.startswith(('proof_f', 'small_f')))
            rows = [dict(ticket=i, job=dict(kind='still', frame=int(k[-7:-4]), pct=100 if k.startswith('proof_f') else 25), wid='lock', pin=pin,
                         seconds=1.0, sha256=evidence.digest(out / 'check' / k)) for i, k in enumerate(stills, 1)]
            write(out / 'lock_receipts.json', dict(pin=pin, issued=len(rows), calibration=timing, receipts=rows))
        write(out / 'check/check.json', dict(shot=sid, must_see={k: .1 for k in IDS if k in present}, visible=visible, errors=[], rules=rules,
                                             rules_failed=[], proofs=proofs, as_delivered=dict(frames=[1, n], camera='CAM_' + sid),
                                             timing=timing, blend_sha256=evidence.digest(blend),
                                             moving={'things': 4, 'pieces_ge_64px': 3}, **camera))
    write(out / 'preview/build_report.json', rep)


def consume(*args, **kw):
    """lib.submit, and then the task is done on the spot the way a node of the pool would do it."""
    t = submit(*args, **kw)
    name, d = t['name'], Path(t['dir'])
    path = run / 'q/todo' / (('g_' if t['ngpu'] else 'c_') + name + '.json')
    if not path.exists():
        return t
    claim = path.name + '@n1'
    path.rename(run / 'q/run' / claim)
    begun = lib.time.time()
    w, rc = agent['fresh_work'](d), 0
    role = (w / 'ROLE').read_text().split()
    if role[0] in ('builder', 'integrator', 'round2'):
        (d / 'draft').symlink_to(w.name)
    raw = (d / 'PROMPT.md').read_text()
    left = re.findall(r'@[A-Z][A-Z0-9_]*@|<!--/?[A-Z]+-->', raw)
    assert not left, (name, left)                   # no template mark reaches a session
    if t['kind'] == 'cmd':
        command(name, w / 'out')
    else:
        env = d / ('env-' + w.name)
        env.mkdir()
        (env / 'work').symlink_to(w)
        with patch.dict(os.environ, HOME=str(env)), patch('sys.stdin', io.StringIO(raw)), \
             patch('os.getpid', return_value=199), contextlib.redirect_stdout(io.StringIO()):
            exec(fake, {'__name__': '__main__'})
        if role[0] == 'lead':                       # two shots of N frames
            c = lib.read_json(w / 'out/contracts.json')
            c['shots'] = c['shots'][:2]
            for s in c['shots']:
                s['frames'] = N
            write(w / 'out/contracts.json', c)
        if role[0] == 'judge' and name.startswith(('lv_', 'fj_')):     # the fix and the finish win, whoever sits left
            vi, j = name.removesuffix('k').removesuffix('r').split('_')[-2:]      # also a seat asked again (r) and a control twin (k)
            a = lib.read_json(w / 'answer.json')
            for k in ('better', 'more_real'):
                if k in a:
                    view = 3 if vi == 'strip' else int(vi[1:]) - 1 if vi.startswith('f') else int(vi)      # strip: the fourth view of a fix, the reel of a long take
                    a[k] = 'L' if (view + int(j)) % 2 else 'R'
            write(w / 'answer.json', a)
        if case == 'oneauthor' and role[0] == 'shot' and name in ('S1b', 'S1c'):
            rc = 1                                  # the module is there and compiles, but its session failed
    if 'task_done' in plug:
        rc = plug['task_done'](name, t, w, role) or rc
    agent['finish']((str(run), name), dict(task=t, run=run, file=claim, work=w, first=begun, start=begun, gpus=[], tries=0), rc, {})
    if kill == name:
        print('KILL', name, 'after publication', flush=True)
        os.kill(os.getpid(), signal.SIGKILL)
    return t


def publish(p, obj):
    """lib.write_json, with the kill point before a stage file and the stand-in farm behind the farm's opening."""
    if kill == 'before_' + Path(p).stem and Path(p).parent == run / 'stage':
        print('KILL before', Path(p).name, flush=True)
        os.kill(os.getpid(), signal.SIGKILL)
    write(p, obj)
    if Path(p) == run / 'farm/open':
        for i, g in enumerate(lib.read_json(run / 'farm/plan.json')['groups'], 1):
            if g.get('adopted'):                    # a continued scene: the delivered frames of this shot are there, nobody renders it
                continue
            for n in g.get('pick') or range(1, g['frames'] + 1):
                base = run / 'farm/out' / ('%04d' % (1000 * i + n))
                base.with_suffix('.png').write_bytes(img(W, H))
                write(base.with_suffix('.json'), dict(frame=1000 * i + n, shot=g['sid'], f=n, sha256=hashlib.sha256(img(W, H)).hexdigest(),
                                                      size=[W, H], blend_sha256=g['sha256']))


lib.submit, lib.write_json = consume, publish
sched = runpy.run_path(str(src / 'sched.py'))
rc = sched['main']()
print('RESULT', json.dumps(dict(rc=rc, case=case, stages=sorted(p.stem for p in (run / 'stage').glob('*.json')),
                                tasks=len(list((run / 'tasks').glob('*.json'))))), flush=True)
sys.exit(rc)
