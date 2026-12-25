# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What holds a bound thing other than its keys, through the real build and lock (kit/shotcheck.py). Real Blender on a
CPU (the fixture of tests/core), no model, no GPU.

The set: S1 (9 frames) is seen by CAM_S1, which base.py parents to RIG_cam; the channel `cam` (a pose) drives RIG_cam.
S2 (9 frames) is seen by CAM_S2, which the channel `cam2` (a pose) drives itself. `arm` drives RIG_arm.
1. a shot module that leaves everything alone: a candidate, and the camera of S1 is where its carrier's data puts it;
2. a Copy Location constraint on the bound carrier: its keys are still the data, the file renders something else:
   no candidate, with the reason;
3. a Track To constraint on the bound camera: the same;
4. the camera of S1 rides the data (the lead's rig parents it to a bound thing, so the build wrote it down and
   the lock holds it there without a word in the contract): a Track To on it, taking it off its carrier, or keys
   that move it make the version no candidate, each with its reason; a new fixed place on the carrier is fine;
5. a constraint on the bound carrier that is switched off: the data rules hold;
6. the preview of the set through a camera proposal that trembles the cameras (what stage 3 runs, and what the
   author of the proposal runs): the line "THE LOCK WILL REFUSE THIS SHOT" is on the output of that command, not
   only in out/build_S1.log, and the scheduler's question about that report (SIM.spoiled) names the reason; the
   same for a proposal that takes the camera of S1 off its carrier, as roles/DP.md once told every proposal to;
7. the contract names the rider itself (`rides`, with the place it sits and how far a shot may move it): a version
   that moves it further is no candidate.
Every failure is listed; the test fails when there is one."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403
import fixture  # noqa: E402
import simlane  # noqa: E402

bad = []


def check(ok, what):
    print(('ok    ' if ok else 'FAILED') + ' ' + what, flush=True)
    if not ok:
        bad.append(what)


write(run / 'config.json', dict(lib.read_json(run / 'config.json'), data=True))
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
    sun = bpy.data.objects.new('KEY', bpy.data.lights.new('KEY', 'SUN'))
    sun.data.energy = 3.0
    sc.collection.objects.link(sun)
def setup_shot(sid):"""
base = (s.SET / 'base.py').read_text()
assert base.count('def setup_shot(sid):') == 1 and base.count("{'S1':9,'S2':12}[sid]") == 1
base = base.replace("{'S1':9,'S2':12}[sid]", '9')
(s.SET / 'base.py').write_text(base.replace('def setup_shot(sid):', RIG.lstrip('\n'), 1))
(s.SET / 'simulate.py').write_text('''"""An arm that swings, a carrier that drives along x and bobs, a camera that slides."""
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
                cam=(2.0 * s.t, 0.0, 0.3 * math.sin(6.0 * s.t), 0.0, 0.0, 0.0),
                cam2=(0.5 * math.sin(3.0 * s.t), 0.0, 5.0, 0.0, 0.0, 0.2 * s.t), level=s.a)


if __name__ == '__main__':
    P = channels.plan(HERE)
    ch = channels.run(step, State(), P['rate'], P['seconds'], record, t0=P['t0'])
    channels.save(os.path.join(HERE, 'data'), P['rate'], ch, [dict(t=0.125, kind='tick')], fps=P['fps'], frames=P['frames'], t0=P['t0'],
                  meta=dict(program='simulate.py'))
''' % str(K))
raw = dict(title='t', fps=24, shots=[dict(id='S1', frames=9, size='wide', intent='sky', subject=[0, 0, 0]), dict(id='S2', frames=9, size='wide', intent='land')],
           data=dict(rate=96, what='An arm swings; the camera of S1 rides a carrier; the camera of S2 is driven itself.', events=['tick: a mark'], channels=[
               dict(name='arm', kind='pose', to='RIG_arm', what='the arm'),
               dict(name='cam', kind='pose', to='RIG_cam', what='what carries the camera of S1'),
               dict(name='cam2', kind='pose', to='CAM_S2', what='the camera of S2'),
               dict(name='level', kind='free', what='the angle')]))
write(root / 'lead.json', raw)
con = dict(s.norm_contracts(root / 'lead.json'), **s.build_keys())
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)
p = subprocess.run([sys.executable, str(s.SET / 'simulate.py')], cwd=str(run), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
assert p.returncode == 0 and (s.SET / 'data/META.json').exists(), p.stdout[-2000:]
s.KITX = K
(s.SET / 'build.py').write_text(s.SIM.build().read_text().replace('/home/c2v/kit', str(K)))
pin = simlane.pinmap(s.SET)
for name in simlane.PINNED:
    lib.copy_into(s.SET / name, s.HAND / name)
write(run / 'data/choice.json', dict(chosen='sim_a', provisional=False, pin=pin))
assert len(pin) == 4 and s.SIM.active() and s.SIM.hold('4-shots') is None
sys.path.insert(0, str(K))
import channels  # noqa: E402
D = channels.load(s.SET / 'data')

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


def locked(name, sid, text):
    """The version through the real build and lock: (the scheduler's entry, the data rules, why, the lock's folder)."""
    m = deliver2(name, sid, text)
    real = s.code_task

    def cap(n, files, cmd, **kw):
        return real(n, files, cmd.replace('144 wide >>', '144 wide 64 >>'), **kw)
    s.code_task = cap
    try:
        d = s.lock(name, sid, [m], 'wide')
    finally:
        s.code_task = real
    execute(d)
    out = d / 'work/out'
    chk = lib.read_json(out / 'check/check.json')
    return s.locked(name, sid), {k: chk['rules'].get(k) for k in simlane.RULES}, (chk.get('data') or {}).get('why') or [], out


def world(out, sid, name, frames):
    """Where an object is in a saved shot file as it plays: {frame: location of matrix_world}."""
    script = root / 'world.py'
    script.write_text("""
import bpy, sys, json
name, frames = sys.argv[sys.argv.index('--') + 1], json.loads(sys.argv[sys.argv.index('--') + 2])
ob, sc, got = bpy.data.objects[name], bpy.context.scene, {}
for f in frames:
    sc.frame_set(int(f))
    bpy.context.view_layer.update()
    got[str(f)] = [round(x, 4) for x in ob.matrix_world.translation]
print('WORLD ' + json.dumps(got))
""")
    text = blend(script, name, json.dumps(frames), src=out / ('scene_%s.blend' % sid.lower()))
    return json.loads([ln for ln in text.splitlines() if ln.startswith('WORLD ')][-1][6:])


ALL = dict.fromkeys(simlane.RULES, True)

# ---------------------------------------------------------------- 1. left alone
v, rules, why, out = locked('S1a', 'S1', HEAD)
w = world(out, 'S1', 'RIG_cam', [1, 5, 9])
there = all(abs(w[str(f)][i] - float(D.frame('cam', f, frames_before=0)[i])) < 1e-3 for f in (1, 5, 9) for i in range(3))
check(v['valid'] and rules == ALL and there, '1. a version that leaves the bound things alone is a candidate and the carrier is where the data puts it: %s %s' % (rules, w))
rides = (lib.read_json(out / 'check/check.json').get('data') or {}).get('rides') or []
check(len(rides) == 1 and rides[0].get('object') == 'CAM_S1' and rides[0].get('on') == 'cam' and rides[0].get('ok') is True and rides[0].get('moments', 0) >= 9
      and rides[0].get('off_m', 1) < 1e-4 and rides[0].get('carrier_off_m', 1) < 1e-4,
      '1. the lock measured the camera that rides: on its carrier, and the carrier where the data puts it, at frames and inside the exposure: %s' % rides)

# ---------------------------------------------------------------- 2. a constraint on the bound carrier
v, rules, why, out = locked('S1b', 'S1', HEAD + """    c = bpy.data.objects['RIG_cam'].constraints.new('COPY_LOCATION')
    c.target = bpy.data.objects['BOX_test']
""")
w = world(out, 'S1', 'RIG_cam', [1, 5, 9])
moved = any(abs(w[str(f)][i] - float(D.frame('cam', f, frames_before=0)[i])) > 0.05 for f in (1, 5, 9) for i in range(3))
check(moved, '2. with a Copy Location constraint the bound carrier is not where the data puts it: %s' % w)
check(not v['valid'] and rules['data_match_ok'] is False and any('RIG_cam' in x and 'constraint (COPY_LOCATION)' in x for x in why),
      '2. such a version is no candidate and the lock says why: valid %s, %s, %s' % (v['valid'], rules, why))

# ---------------------------------------------------------------- 3. a constraint on the bound camera
v, rules, why, out = locked('S2a', 'S2', HEAD + """    cam = bpy.data.objects['CAM_S2']
    c = cam.constraints.new('TRACK_TO')
    c.target = box
    c.track_axis, c.up_axis = 'TRACK_NEGATIVE_Z', 'UP_Y'
""")
check(not v['valid'] and rules['data_match_ok'] is False and any('CAM_S2' in x and 'constraint (TRACK_TO)' in x for x in why),
      '3. a Track To on the bound camera: no candidate, with the reason: valid %s, %s, %s' % (v['valid'], rules, why))

# ---------------------------------------------------------------- 4. a constraint on the camera that only rides
v, rules, why, out = locked('S1c', 'S1', HEAD + """    cam = bpy.data.objects['CAM_S1']
    c = cam.constraints.new('TRACK_TO')
    c.target = arm
    c.track_axis, c.up_axis = 'TRACK_NEGATIVE_Z', 'UP_Y'
""")
check(not v['valid'] and rules['data_match_ok'] is False and any('CAM_S1 rides channel cam' in x and 'constraint (TRACK_TO)' in x for x in why),
      '4. a Track To on the camera that rides: no candidate, with the reason: valid %s, %s, %s' % (v['valid'], rules, why))
v, rules, why, out = locked('S1e', 'S1', HEAD + """    bpy.data.objects['CAM_S1'].parent = None
""")
check(not v['valid'] and rules['data_match_ok'] is False and any('CAM_S1 does not hang on RIG_cam any more' in x for x in why),
      '4. the camera taken off its carrier by a shot module: no candidate, with the reason: valid %s, %s, %s' % (v['valid'], rules, why))
v, rules, why, out = locked('S1f', 'S1', HEAD + """    cam = bpy.data.objects['CAM_S1']
    cam.keyframe_insert('location', frame=1)
    cam.location.x += 0.5
    cam.keyframe_insert('location', frame=9)
""")
check(not v['valid'] and rules['data_match_ok'] is False and any('CAM_S1 is keyed itself (location)' in x for x in why),
      '4. keys that move the camera on its carrier: no candidate, with the reason: valid %s, %s, %s' % (v['valid'], rules, why))
v, rules, why, out = locked('S1g', 'S1', HEAD + """    cam = bpy.data.objects['CAM_S1']
    cam.location.x += 0.2
    cam.data.lens = 35.0
""")
check(v['valid'] and rules == ALL, '4. another fixed place on the carrier and another lens: a candidate: %s %s' % (rules, why))

# ---------------------------------------------------------------- 5. a constraint that is switched off
v, rules, why, out = locked('S1d', 'S1', HEAD + """    c = bpy.data.objects['RIG_cam'].constraints.new('COPY_LOCATION')
    c.target = bpy.data.objects['BOX_test']
    c.mute = True
""")
check(rules == ALL, '5. a constraint on the bound carrier that is switched off: the data rules hold: %s %s' % (rules, why))

# ---------------------------------------------------------------- 6. the preview of a camera proposal that trembles
cams = root / 'cams_shake.py'
cams.write_text("""
import bpy, sys
sys.path.insert(0, '/home/c2v/kit')
import tremble
def apply(only=None):
    for name, n in (('CAM_S1', 9), ('CAM_S2', 9)):
        tremble.bake(bpy.data.objects[name], frames=n, seed=4, preset='handheld')
""".replace('/home/c2v/kit', str(K)))
still = root / 'cams_still.py'
still.write_text("""
import bpy
def apply(only=None):
    bpy.data.objects['CAM_S1'].data.lens = 40.0
""")
cmd = 'cd ~/work && blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py -- --no-look --preview --width 256 --samples 8 > out/build.log 2>&1'
ask = getattr(s.SIM, 'spoiled', None)
out = execute(s.code_task('cam_c1', s.files_of(s.SET) + [(cams, 'out/cams.py')], cmd, minutes=8))
rep, log = lib.read_json(out / 'preview/build_report.json') or {}, (out / 'build.log').read_text()
noise = {e.get('id'): (e.get('data') or {}).get('noise') for e in rep.get('shots', [])}
check(bool(noise.get('S1')) and bool(noise.get('S2')), '6. the report of the preview has the noise of both shots: %s' % noise)
lines = [ln for ln in log.splitlines() if 'THE LOCK WILL REFUSE THIS SHOT' in ln]
check(any(ln.startswith('BUILD data S1:') and 'CAM_S1 carries a tremble' in ln for ln in lines) and any(ln.startswith('BUILD data S2:') for ln in lines),
      '6. the output of the preview command says that the lock will refuse S1 and S2: %s' % lines[:3])
check(ask is not None and 'the lock would refuse shot S1 (CAM_S1 carries a tremble' in str(ask(rep, 'S1')) and 'shot S2' in str(ask(rep, 'S2')),
      '6. the scheduler\'s question about this report names the reason: %s' % (ask(rep, 'S1') if ask else 'simlane.Sim has no such question'))
out = execute(s.code_task('cam_c2', s.files_of(s.SET) + [(still, 'out/cams.py')], cmd, minutes=8))
rep, log = lib.read_json(out / 'preview/build_report.json') or {}, (out / 'build.log').read_text()
check((rep.get('cams') or {}).get('ok') is True and 'THE LOCK WILL REFUSE' not in log and (ask is None or (ask(rep, 'S1') is None and ask(rep) is None)),
      '6. a proposal that shakes nothing: no such line, and nothing against it')
off = root / 'cams_off.py'
off.write_text("""
import bpy
def apply(only=None):
    cam = bpy.data.objects['CAM_S1']
    cam.animation_data_clear()
    cam.parent = None
    cam.location = (0.0, -6.0, 2.0)
""")
out = execute(s.code_task('cam_c3', s.files_of(s.SET) + [(off, 'out/cams.py')], cmd, minutes=8))
rep, log = lib.read_json(out / 'preview/build_report.json') or {}, (out / 'build.log').read_text()
lines = [ln for ln in log.splitlines() if 'THE LOCK WILL REFUSE THIS SHOT (data_match_ok)' in ln]
check(any(ln.startswith('BUILD data S1:') and 'CAM_S1 does not hang on RIG_cam any more' in ln for ln in lines)
      and ask is not None and 'CAM_S1 does not hang on RIG_cam any more' in str(ask(rep, 'S1')) and ask(rep, 'S2') is None,
      '6. a proposal that takes the camera of S1 off its carrier: the preview says so and it is no candidate for S1: %s' % (lines[:2] or log[-600:]))

# ---------------------------------------------------------------- 7. the contract names the rider and its place
raw['data']['rides'] = [dict(object='CAM_S1', on='RIG_cam', offset=[0.0, 0.0, 5.0, 0.0, 0.0, 0.0], within=[0.1, 180.0])]
write(root / 'lead.json', raw)
con = dict(s.norm_contracts(root / 'lead.json'), **s.build_keys())
check(con['data'].get('rides') == [dict(object='CAM_S1', on='cam', offset=[0.0, 0.0, 5.0, 0.0, 0.0, 0.0], within=[0.1, 180.0])], '7. the contract keeps the rider, under the name of its channel: %s' % con['data'].get('rides'))
for bad_rides, text in (([dict(object='CAM_S1', on='nothing')], '"on" names a pose channel'), ([dict(object='', on='cam')], 'needs "object"'),
                        ([dict(object='CAM_S1', on='cam', within=[1, 1])], '"within" needs an "offset"'), ('camera', 'is a list')):
    write(root / 'bad.json', dict(raw, data=dict(raw['data'], rides=bad_rides)))
    try:
        s.norm_contracts(root / 'bad.json')
        check(False, '7. a wrong rides entry is refused: %r' % (bad_rides,))
    except ValueError as e:
        check(text in str(e), '7. a wrong rides entry is refused with a sentence: %s' % e)
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)
write(run / 'data/choice.json', dict(chosen='sim_a', provisional=False, pin=pin))
v, rules, why, out = locked('S1h', 'S1', HEAD + """    bpy.data.objects['CAM_S1'].location.x += 0.05
""")
check(v['valid'] and rules == ALL, '7. the rider placed 5 cm from its place, 10 cm allowed: a candidate: %s %s' % (rules, why))
v, rules, why, out = locked('S1i', 'S1', HEAD + """    bpy.data.objects['CAM_S1'].location.x += 0.5
""")
check(not v['valid'] and rules['data_match_ok'] is False and any('CAM_S1 sits 0.5 m' in x and 'within 0.1 m' in x for x in why),
      '7. the rider placed 50 cm from its place: no candidate, with the reason: valid %s, %s, %s' % (v['valid'], rules, why))

if bad:
    print('%d FAILED:' % len(bad), *bad, sep='\n  ')
    sys.exit(1)
print('a constraint on a bound thing makes the version no candidate; a preview of the whole set says on its own output what the lock will refuse')
