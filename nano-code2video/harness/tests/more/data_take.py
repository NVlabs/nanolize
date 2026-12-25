# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One long take through the real build and lock (kit/shotcheck.py): real Blender on a CPU (the fixture of
tests/core), no model, no GPU. S1 is one shot of 960 frames (40 s at 24 frames a second) led by data at 480 steps
a second; its camera rides a carrier the data drives (the lead's rig parents it; the contract says nothing).
1. the program is run twice by the runner the scheduler's task uses (channels.run_program): the same bytes as the
   author's own run, 19,241 rows; with `sim_run_min` 45 the limit of one run is one number, 1330 s, in the role
   text of the simulation session, in the command of the scheduler's task and in that task's minutes;
2. a version that leaves the bound things alone: the three data rules hold; every step of the take is keyed (20
   keys a frame); the camera was measured on its carrier at frames and inside their exposures; the seconds the
   build and the lock took are printed;
3. a version that moves one key of the carrier by 5 mm at frame 300, 25 m along a path of 80 m: no candidate (the
   allowance is local, not a share of what the channel travels).
Every failure is listed; the test fails when there is one."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403
import fixture  # noqa: E402
import simlane  # noqa: E402

bad = []
N, RATE = 960, 480


def check(ok, what):
    print(('ok    ' if ok else 'FAILED') + ' ' + what, flush=True)
    if not ok:
        bad.append(what)


write(run / 'config.json', dict(lib.read_json(run / 'config.json'), data=True, frames=N, sim_run_min=45))
lib.C.CFG = None
(run / 'release.sha256').unlink(missing_ok=True)
fixture.pin(run)
s = module()
scene(s, two=True)
K = kit()

RIG = """
    arm = bpy.data.objects.new('RIG_arm', None)
    sc.collection.objects.link(arm)
    carrier = bpy.data.objects.new('RIG_cam', None)
    sc.collection.objects.link(carrier)
    bpy.data.objects['CAM_S1'].parent = carrier        # the camera of S1 rides on what the data drives
def setup_shot(sid):"""
base = (s.SET / 'base.py').read_text()
assert base.count('def setup_shot(sid):') == 1 and base.count("{'S1':9,'S2':12}[sid]") == 1
base = base.replace("{'S1':9,'S2':12}[sid]", str(N))
(s.SET / 'base.py').write_text(base.replace('def setup_shot(sid):', RIG.lstrip('\n'), 1))
(s.SET / 'simulate.py').write_text('''"""An arm that swings and a carrier that drives along x and bobs."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, %r)
import channels  # noqa: E402


class State:
    a = 0.0
    t = 0.0


def step(s, dt, t):
    s.a = 2.0 * (t + dt)
    s.t = t + dt


def record(s, t):
    return dict(arm=(0.6 * math.sin(s.a), 0.0, 0.5 + 0.2 * math.cos(s.a), 0.0, 0.4 * math.sin(s.a), 0.0),
                cam=(2.0 * s.t, 0.0, 0.3 * math.sin(6.0 * s.t), 0.0, 0.0, 0.0), level=s.a)


if __name__ == '__main__':
    P = channels.plan(HERE)
    ch = channels.run(step, State(), P['rate'], P['seconds'], record, t0=P['t0'])
    channels.save(os.path.join(HERE, 'data'), P['rate'], ch, [dict(t=0.125, kind='tick')], fps=P['fps'], frames=P['frames'], t0=P['t0'],
                  meta=dict(program='simulate.py'))
''' % str(K))
raw = dict(title='t', fps=24, shots=[dict(id='S1', frames=N, size='wide', intent='sky', subject=[0, 0, 0], data=True),
                                     dict(id='S2', frames=N, size='wide', intent='land')],
           data=dict(rate=RATE, what='An arm swings; the camera of the long take rides a carrier.', events=['tick: a mark'], channels=[
               dict(name='arm', kind='pose', to='RIG_arm', what='the arm'),
               dict(name='cam', kind='pose', to='RIG_cam', what='what carries the camera of S1'),
               dict(name='level', kind='free', what='the angle')]))
write(root / 'lead.json', raw)
con = dict(s.norm_contracts(root / 'lead.json'), **s.build_keys())
assert [(x['id'], x['frames'], x.get('data')) for x in con['shots']] == [('S1', N, True), ('S2', N, None)], con['shots']
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)
t0 = time.time()
p = subprocess.run([sys.executable, str(s.SET / 'simulate.py')], cwd=str(run), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
assert p.returncode == 0 and (s.SET / 'data/META.json').exists(), p.stdout[-2000:]
wrote = time.time() - t0
s.KITX = K
(s.SET / 'build.py').write_text(s.SIM.build().read_text().replace('/home/c2v/kit', str(K)))
pin = simlane.pinmap(s.SET)
for name in simlane.PINNED:
    lib.copy_into(s.SET / name, s.HAND / name)
write(run / 'data/choice.json', dict(chosen='sim_a', provisional=False, pin=pin))
assert len(pin) == 4 and s.SIM.active() and s.SIM.hold('4-shots') is None
sys.path.insert(0, str(K))
import channels  # noqa: E402

# ---------------------------------------------------------------- 1. the program, twice, and the limit of a run
meta = lib.read_json(s.SET / 'data/META.json')
check(meta['steps'] == (N + 2) * RATE // 24 + 1 == 19241 and meta['rate'] == RATE and meta['fps'] == 24 and meta['frames'] == 2 * N,
      '1. the data of the take: %s rows at %s steps a second, written in %.1f s' % (meta['steps'], meta['rate'], wrote))
again = root / 'again/out'
again.mkdir(parents=True)
shutil.copyfile(s.SET / 'simulate.py', again / 'simulate.py')
write(again / 'contracts.json', con)
t0 = time.time()
res = channels.run_program(str(again / 'simulate.py'), timeout=s.SIM.each(), say=lambda *a: None)
check(res['ok'] and res['deterministic'] and res['pin'] == pin, '1. run twice by the runner of the scheduler\'s task: the same bytes as the author\'s run (%.1f s for both): %s'
      % (time.time() - t0, res.get('problems')))
text = s.role('SIM.md', SIM_MIN=40, TAG='a', SIM_RUN_S=s.SIM.each())
check(s.SIM.each() == 1330 and ' run out/simulate.py 1330 512 ' in s.SIM.cmd() and s.SIM.kw()['minutes'] == 45
      and 'channels.py run out/simulate.py 1330\n' in text and 'within 1330 seconds' in text,
      '1. sim_run_min 45: one run may take 1330 s in the role text, in the command of the scheduler\'s task and in its minutes')

HEAD = """
import bpy
import channels
def apply():
    box, arm = bpy.data.objects['BOX_test'], bpy.data.objects['RIG_arm']
    box.parent = arm
"""


def deliver2(name, sid, text):
    lib.pace = lambda: None
    d = lib.new_session(name, 'Build', 'shot %s %s' % (sid, name[-1]), pool=None, warm=False)
    lib.submit(name, d)
    if (d / 'inputs').is_dir():
        shutil.copytree(d / 'inputs', d / 'gen')
        (d / 'work').unlink()
        (d / 'work').symlink_to('gen')
    m = d / 'work/out' / ('shot_' + sid.lower() + '.py')
    m.write_text(text)
    record(d, kind='codex')
    return m


def carry_out(d, seconds=400):
    """fixture.execute with the time a long take may need."""
    j = lib.read_json(run / 'tasks' / (d.name + '.json'))
    env = dict(os.environ, HOME=str(d), PATH=str(Path.home() / 'bin') + ':' + os.environ['PATH'])
    for k in ('kit', 'blender'):
        (d / k).symlink_to(kit() if k == 'kit' else Path.home() / k)
    if (d / 'inputs').exists():
        shutil.copytree(d / 'inputs', d / 'gen')
        (d / 'work').unlink()
        (d / 'work').symlink_to('gen')
    for ro in j.get('ro', []):
        path, rel = ro.split(':')
        (d / 'work' / rel).symlink_to(path)
    p = subprocess.run(['bash', '-c', j['cmd']], env=env, capture_output=True, text=True, timeout=seconds)
    record(d, p.returncode)
    assert p.returncode == 0, p.stderr[-2000:] + fixture.logs(d)
    return d / 'work/out'


def locked(name, sid, text):
    """The version through the real build and lock: (the scheduler's entry, the data rules, why, the check, seconds)."""
    m = deliver2(name, sid, text)
    real = s.code_task

    def cap(n, files, cmd, **kw):
        return real(n, files, cmd.replace('144 wide >>', '144 wide 64 >>'), **kw)
    s.code_task = cap
    try:
        d = s.lock(name, sid, [m], 'wide')
    finally:
        s.code_task = real
    t = time.time()
    out = carry_out(d)
    chk = lib.read_json(out / 'check/check.json')
    return s.locked(name, sid), {k: chk['rules'].get(k) for k in simlane.RULES}, (chk.get('data') or {}).get('why') or [], chk, time.time() - t


ALL = dict.fromkeys(simlane.RULES, True)

# ---------------------------------------------------------------- 2. the take as the build makes it
v, rules, why, chk, took = locked('S1a', 'S1', HEAD)
d = chk.get('data') or {}
check(rules == ALL and not why, '2. the take of %d frames as the build makes it: the three data rules hold (build and lock: %.0f s): %s %s' % (N, took, rules, why))
print('   the scheduler\'s entry: valid %s%s; rules that failed: %s' % (v['valid'], ' (%s)' % v.get('why') if v.get('why') else '', chk.get('rules_failed')), flush=True)
keys = {k: (e.get('keys'), e.get('worst_over_tolerance')) for k, e in (d.get('channels') or {}).items()}
check(all(n is not None and n >= N * RATE // 24 for n, _ in keys.values()) and set(keys) == {'arm', 'cam'},
      '2. every step of the take is keyed, %d keys a frame (keys, largest difference over what is allowed): %s; %s' % (RATE // 24, keys, d.get('tolerance')))
rides = d.get('rides') or []
check(len(rides) == 1 and rides[0].get('object') == 'CAM_S1' and rides[0].get('on') == 'cam' and rides[0].get('ok') is True and rides[0].get('moments', 0) >= 36,
      '2. the camera that rides was measured on its carrier, and the carrier against the data, as the file plays: %s' % rides)

# ---------------------------------------------------------------- 3. one key moved by 5 mm, far along the path
v, rules, why, chk, took = locked('S1b', 'S1', HEAD + """    fc = next(f for f in channels._bag(bpy.data.objects['RIG_cam']) if f.data_path == 'location' and f.array_index == 0)
    k = min(fc.keyframe_points, key=lambda p: abs(p.co.x - 300.0))
    k.co.y += 0.005
""")
check(not v['valid'] and rules['data_match_ok'] is False and any('RIG_cam' in x and 'not the data' in x for x in why),
      '3. one key of the carrier moved by 5 mm at frame 300 (25 m along 80 m): no candidate, with the reason (%.0f s): valid %s, %s, %s' % (took, v['valid'], rules, why))

if bad:
    print('%d FAILED:' % len(bad), *bad, sep='\n  ')
    sys.exit(1)
print('a take of 960 frames at 480 steps a second: the program gives the same bytes twice, the build keys every step, the lock holds it and its camera to the data')
