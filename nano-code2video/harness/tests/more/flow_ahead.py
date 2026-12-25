# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Farm two elected shots during a fix round. Real locks, queue workers and election checks.
Stand-in authors and votes. A winning fix, a losing fix, a damaged EXR and an interrupted import.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import deliver, execute, kit, lib, module, pin, record, run, scene, tree, write
from _flow import wait
import ahead
import evidence


cfg = dict(lib.read_json(run / 'config.json'), lock_queue=True, pilots='off', min_shot_authors=1,
           farm_frames=[1, 4, 8], frames=21, fix_min=5, film_look='none', film_look_jobs=1, film_look_margin_gb=0)
write(run / 'config.json', cfg)
(run / 'release.sha256').unlink()
pin(run)
s = module()
shots = scene(s, two=True)
final = run / 'farm'
book = dict(shots={})
originals = {}


def capped(name, files, cmd, **kw):
    cmd = cmd.replace('-t 8', '-t 2').replace('144 wide >>', '144 wide 16 >>')
    return lib.code_task(name, files, cmd, **kw)


s.code_task = capped


def tile(color):
    return """import bpy
def apply():
    ob = bpy.data.objects['BOX_test']
    sc = bpy.context.scene
    for frame, x in ((1, -.6), (sc.frame_end, .6)):
        ob.location.x = x
        ob.keyframe_insert('location', frame=frame)
    ob.active_material.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = %r
""" % (color,)


for shot in shots:
    sid = shot['id']
    name = sid + 'a'
    mod = deliver(s, name, sid, role='shot %s a' % sid)
    mod.write_text(tile((1., 1., 1., 1.)))
    record(s.S / name)
    (lib.C.Q / 'todo' / ('g_' + name + '.json')).unlink()
    lock = s.lock(name, sid, [mod], shot['size'])
    wait([lock.name])
    info = originals[sid] = s.locked(name, sid)
    assert info['valid'], info
    choice = dict(winner=name, candidates=[info])
    book['shots'][sid] = dict(choice, receipt=lib.fingerprint(choice))

write(run / 'stage/4-shots.json', book)
with patch.dict(s.CFG, farm_hold=True):
    assert not ahead.start(vars(s), shots, book, originals)
write(run / 'farm_hold.json', dict(go=True))
assert not ahead.start(vars(s), shots, book, originals)
(run / 'farm_hold.json').unlink()
assert not ahead.current(run), 'a hold was bypassed'

# Both shots of 9 and 12 frames can be replaced, with one extra frame at each end.
guard = s.lookfarm.guard
with patch.dict(s.CFG, farm_frames=[], handle=1), patch.object(s.lookfarm, 'guard', lambda *a, **kw: guard(*a, free=0, **kw)):
    try:
        ahead.start(vars(s), shots, book, originals)
    except s.Refused as exc:
        assert '46 frames (4 of them extra frames of the shots)' in str(exc), exc
    else:
        raise AssertionError('early farm opened without room for a replacement')
assert not ahead.current(run)


def worker(farm, name):
    setup = 'import sys; sys.path.insert(0, %r); import cuda_setup' % str(kit())
    cmd = ['blender', '-b', '--factory-startup', '-t', '2', '--python-exit-code', '1', '--python-expr', setup,
           '-P', tree / 'node' / 'pworker.py', '--', '--farm', farm, '--wid', name,
           '--deadline', str(time.time() + 600), '--idle', '1']
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=240)
    assert result.returncode == 0 and not list((farm / 'todo').glob('*.json')), result.stdout[-1800:]


def session(name, text, role, files):
    return lib.new_session(name, text, role, files=files, pool=None, warm=False)


def submitted(name, d, minutes):
    lib.submit(name, d, minutes=minutes)


def standins(names, **kw):
    if names and names[0].startswith('lock_'):
        for name in names:
            wait([name])
    elif names:
        assert names == ['S1fix', 'S2fix']
        farm = ahead.current(run)
        assert farm and not (final / 'open').exists()
        assert not ahead.ready(run, time.time() + 900)       # waiting sessions have priority
        for name in names:
            (s.Q / 'todo' / ('g_' + name + '.json')).rename(s.Q / 'run' / (name + '@author'))
        assert ahead.ready(run, time.time() + 900) == farm
        assert ahead.start(vars(s), shots, book, originals) == farm
        worker(farm, 'early')
        assert len(list((farm / 'out').glob('*.json'))) == 6 and not (final / 'open').exists()
        assert not (run / 'farm_need.json').exists()
        assert not any((s.Q / 'done' / (name + '.json')).exists() for name in names)
        print('six elected frames are back while both repairs are still running', flush=True)
        for name in names:
            d = s.S / name
            shutil.copytree(d / 'inputs', d / 'gen')
            (d / 'work').unlink()
            (d / 'work').symlink_to('gen')
            (d / 'gen/out' / ('shot_' + name[:2].lower() + '.py')).write_text(tile((.1, .1, 1., 1.)))
            record(d)
            (s.Q / 'run' / (name + '@author')).unlink()
    return lib.wait(names, **kw)


s.session, s.prod, s.wait = session, submitted, standins
s.review_text = lambda sid, rec, win: ('Change the color of the moving tile.', True)
s.compare = lambda tag, sid, *args, **kw: [(sid, '', [], '', 'codex', False, 'f1')]
s.judged = lambda *args, **kw: dict(S1=dict(better='R'), S2=dict(better='L'))
fx = s.stage_fix(book)
assert fx['shots']['S1']['version'] == 'S1fix' and fx['shots']['S2']['version'] == 'S2a', fx
write(run / 'stage/5-fix.json', fx)
src = ahead.current(run)
assert not ahead.active(src)
assert lib.read_json(src / 'plan.json')['look_after'] is True
bad = src / 'exr/2004.exr'
raw = bad.read_bytes()
bad.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))      # same size, PNG and receipt intact


def interrupted(path, data):
    if path == final / 'plan.json' and 'chunks' in data:
        raise InterruptedError
    write(path, data)


s.write_json = interrupted
try:
    s.stage_farm(fx)
except InterruptedError:
    pass
else:
    raise AssertionError('missing interruption')
assert not (final / 'open').exists()
assert lib.read_json(final / 'promoted.json')['frames'] == [2001, 2008]
assert sorted(p.name for p in (final / 'exr').iterdir()) == ['2001.exr', '2008.exr', 'S2.json']

# The shot's settings are part of the evidence too. A change from linear rendering
# to ordinary rendering, a missing view, a link and a changed seed all leave work.
trial = run / 'trial'
ahead.directories(trial)
plan = dict(lib.read_json(final / 'plan.json'), resolution=cfg['res'], look_after=True)
assert not ahead.promote(src, trial, dict(plan, look_after=False))
view = src / 'exr/S2.json'
saved = view.rename(view.with_suffix('.saved'))
assert not ahead.promote(src, trial, plan)
view.symlink_to(saved.name)
assert not ahead.promote(src, trial, plan)
view.unlink()
original = lib.read_json(saved)
write(view, dict(original, seed=original['seed'] ^ 1))
assert not ahead.promote(src, trial, plan)
saved.replace(view)
assert not list((trial / 'out').iterdir()) and not list((trial / 'exr').iterdir())


def opened(path, data):
    write(path, data)
    if path == final / 'open':
        pending = sorted(fid for p in (final / 'todo').glob('*.json') for fid in lib.read_json(p)['frames'])
        assert pending == [1001, 1004, 1008, 2004], pending
        worker(final, 'final')


s.write_json = opened
farm = s.stage_farm(fx)
assert farm['frames'] == 6 and farm['workers'] == 2
assert all(r['frames'] == 3 for r in farm['price']['by_shot'].values())
assert not (final / 'out/1001.png').samefile(src / 'out/1001.png')
assert (final / 'out/2001.png').samefile(src / 'out/2001.png')
assert list((final / 'stale').glob('import-*/exr/S2.json'))
assert (final / 'exr/S2.json').samefile(view)
assert not (final / 'exr/2004.exr').samefile(bad)
assert not (final / 'exr/1001.exr').samefile(src / 'exr/1001.exr')
for name in ('2001.exr', '2008.exr'):
    assert (final / 'exr' / name).samefile(src / 'exr' / name)
for i, sid in enumerate(('S1', 'S2'), 1):
    row = fx['shots'][sid]
    for f in cfg['farm_frames']:
        assert lib.read_json(final / 'out' / ('%04d.json' % (1000*i + f)))['blend_sha256'] == evidence.digest(Path(row['blend']))


def finish(names):
    for name in names:
        execute(s.S / name)
    return lib.wait(names)


look = s.lookfarm.apply(run, final, cfg, cfg['res'], wait=finish)
assert look['state'] == 'applied' and look['frames'] == 6 and look['neutral'], look
evidence.farm(final / 'out', plan['groups'], cfg['res'])
sample = Path(tempfile.mkdtemp(prefix='flow_ahead-'))
for folder, name in ((src, 'before'), (final, 'after')):
    shutil.copyfile(folder / 'out/1004.png', sample / (name + '.png'))
print('flow_ahead ok, two elected frames kept, three replaced, one damaged EXR remade, neutral look applied, pictures', sample)
