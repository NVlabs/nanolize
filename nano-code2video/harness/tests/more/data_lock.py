# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A data-led shot through the real build, lock and finish. Real Blender on a CPU (the fixture of tests/core), no
model, no GPU. The example: an arm that swings (a pose channel on an empty that carries the box) and a sun whose
strength follows the data (a value channel on a light), written by a small simulate.py.

1. A shot that obeys: the scene's build.py (the kit's with the binding after it) keys both channels around the
   shot's set-up, the lock holds the saved file to the data (three rules true, the version of the data in
   check.json), the scheduler admits it as a candidate; `channels.py -- rules S1` says the same of the saved file.
2. A shot module that puts a noise modifier on a bound curve: the build says at once that the lock will refuse it,
   the lock's rule data_noise_ok fails, and the version is no candidate, with the reason.
3. A shot module that edits a key of a bound curve: data_match_ok fails, no candidate.
4. The finish: one that leaves the bound things alone is admitted with the data's version in its report; `ambient`,
   which dims every sun with its keys, moves the bound sun: the finish is not admitted and the lock stays."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403
import fixture  # noqa: E402
import evidence  # noqa: E402
import simlane  # noqa: E402

write(run / 'config.json', dict(lib.read_json(run / 'config.json'), data=True))
lib.C.CFG = None
(run / 'release.sha256').unlink(missing_ok=True)
fixture.pin(run)
s = module()
scene(s)
K = kit()

# ---------------------------------------------------------------- the set of a data-led scene
RIG = """
    arm = bpy.data.objects.new('RIG_arm', None)
    sc.collection.objects.link(arm)
    sun = bpy.data.objects.new('KEY', bpy.data.lights.new('KEY', 'SUN'))
    sun.data.energy = 3.0
    sc.collection.objects.link(sun)
def setup_shot(sid):"""
base = (s.SET / 'base.py').read_text()
assert base.count('def setup_shot(sid):') == 1
(s.SET / 'base.py').write_text(base.replace('def setup_shot(sid):', RIG.lstrip('\n'), 1))
(s.SET / 'simulate.py').write_text('''"""An arm that swings and a sun that follows it."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, %r)
import channels  # noqa: E402


class State:
    a = 0.0


def step(s, dt, t):
    s.a = 2.0 * (t + dt)


def record(s, t):
    return dict(arm=(0.6 * math.sin(s.a), 0.0, 0.5 + 0.2 * math.cos(s.a), 0.0, 0.4 * math.sin(s.a), 0.0), sun=3.0 + 2.0 * math.sin(s.a), level=s.a)


if __name__ == '__main__':
    P = channels.plan(HERE)
    ch = channels.run(step, State(), P['rate'], P['seconds'], record, t0=P['t0'])
    channels.save(os.path.join(HERE, 'data'), P['rate'], ch, [dict(t=0.125, kind='tick')], fps=P['fps'], frames=P['frames'], t0=P['t0'],
                  meta=dict(program='simulate.py', channels=dict(arm=dict(unit='m, rad', what='the arm'))))
''' % str(K))
raw = dict(title='t', fps=24, shots=[dict(id='S1', frames=9, size='wide', intent='sky', subject=[0, 0, 0])], data=dict(
    rate=96, what='An arm swings; the sun follows it.', events=['tick: a mark'], channels=[
        dict(name='arm', kind='pose', to='RIG_arm', what='the arm'),
        dict(name='sun', kind='value', to='lights:KEY', path='energy', what='the strength of the sun'),
        dict(name='level', kind='free', what='the angle')]))
write(root / 'lead.json', raw)
con = dict(s.norm_contracts(root / 'lead.json'), **s.build_keys())
assert con['data']['channels'][1] == dict(name='sun', kind='value', what='the strength of the sun', to='lights:KEY', path='energy') and con['shots'][0]['data'] is True
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)
p = subprocess.run([sys.executable, str(s.SET / 'simulate.py')], cwd=str(run), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
assert p.returncode == 0 and (s.SET / 'data/META.json').exists(), p.stdout[-2000:]
s.KITX = K                                           # the kit of the fixture (its Blender renders on the CPU)
(s.SET / 'build.py').write_text(s.SIM.build().read_text().replace('/home/c2v/kit', str(K)))
pin = simlane.pinmap(s.SET)
for name in simlane.PINNED:
    lib.copy_into(s.SET / name, s.HAND / name)
write(run / 'data/choice.json', dict(chosen='sim_a', provisional=False, pin=pin))
assert len(pin) == 4 and s.SIM.active() and s.SIM.hold('4-shots') is None

GOOD = """
import bpy
import channels
def apply():
    box, arm = bpy.data.objects['BOX_test'], bpy.data.objects['RIG_arm']
    box.parent = arm                                 # the box rides on what the data drives
"""
NOISE = GOOD + """    fc = [fc for fc in channels._bag(arm) if fc.data_path == 'location' and fc.array_index == 0][0]
    fc.modifiers.new('NOISE')
"""
EDITED = GOOD + """    fc = [fc for fc in channels._bag(arm) if fc.data_path == 'location' and fc.array_index == 0][0]
    fc.keyframe_points[len(fc.keyframe_points) // 2].co[1] += 0.5
    fc.update()
"""


def locked(name, module_text):
    m = deliver(s, name)
    m.write_text(module_text)
    record(s.S / name, kind='codex')
    d = capped_lock(s, [m], name)
    out = d / 'work/out'
    return s.locked(name, 'S1'), lib.read_json(out / 'check/check.json'), lib.read_json(out / 'preview/build_report.json'), out


def said(out, ok):
    """What `channels.py -- rules S1` says of a saved shot file."""
    text = blend(K / 'channels.py', 'rules', 'S1', src=out / 'scene_s1.blend', ok=ok)
    return [ln for ln in text.splitlines() if ln.startswith('DATA rule')]


# ---------------------------------------------------------------- 1. a shot that obeys
v, chk, rep, out = locked('S1a', GOOD)
assert v['valid'], (v.get('why'), chk.get('data'), logs(s.S / 'lock_S1a'))
assert all(chk['rules'][k] is True for k in simlane.RULES) and not [k for k in chk['rules_failed'] if k.startswith('data_')] and not chk['errors'], chk['rules']
assert chk['data']['pin'] == pin == simlane.pinmap(out) and {'arm', 'sun'} <= set(chk['data']['channels']) and chk['data']['why'] == [], chk['data']
bound = rep['shots'][0]['data']
assert bound['led'] is True and sorted(bound['bound']) == ['arm', 'sun'] and not bound['errors'] and not bound['waiting'] and bound['noise'] == [], bound
assert bound['pin'] == pin and bound['bound']['arm']['keys'] > 9, bound
log = (out / 'build.log').read_text()
assert 'BUILD data S1: 2 channel(s) bound' in log and 'THE LOCK WILL REFUSE' not in log, log[-1500:]
lines = said(out, True)
assert lines and lines[-1].startswith('DATA rules S1:') and 'FAILED' not in lines[-1] and lines[-1].count(' ok') == 3, lines
print('a shot that obeys: %d keys on the arm, three rules true, the version of the data in check.json, a candidate' % bound['bound']['arm']['keys'], flush=True)

# ---------------------------------------------------------------- 2. noise on a bound curve
v, chk, rep, bad = locked('S1b', NOISE)
assert chk['rules']['data_noise_ok'] is False and 'data_noise_ok' in chk['rules_failed'], chk['rules']
assert v['valid'] is False and v['why'].startswith('data rules failed:') and 'a noise modifier on location[0]' in v['why'], v
assert 'BUILD data: THE LOCK WILL REFUSE THIS SHOT (data_noise_ok): RIG_arm: a noise modifier on location[0]' in (bad / 'build.log').read_text()
lines = said(bad, False)
assert 'data_noise_ok FAILED' in lines[-1], lines
print('a noise modifier on a bound curve: the build says so, data_noise_ok fails, no candidate (%s)' % v['why'], flush=True)

# ---------------------------------------------------------------- 3. an edited key of a bound curve
v, chk, rep, bad = locked('S1c', EDITED)
assert chk['rules']['data_match_ok'] is False, chk['rules']
assert v['valid'] is False and v['why'].startswith('data rules failed:') and 'arm' in v['why'], v
print('an edited key of a bound curve: data_match_ok fails, no candidate (%s)' % v['why'], flush=True)

# ---------------------------------------------------------------- 4. the finish
source = out / 'scene_s1.blend'


def finish(name, spec):
    dest = root / name / 'scene_s1.blend'
    dest.parent.mkdir()
    blend(K / 'lookpass.py', json.dumps(spec), dest, 'S1', 256, 144, src=source)
    return dest.parent, lib.read_json(str(dest) + '.json')


folder, rep = finish('finish_exposure', dict(exposure=.3))
assert rep['data']['pin'] == pin and all(rep['data']['rules'][k] is True for k in simlane.RULES) and not rep['errors'], rep.get('data')
assert evidence.finish(folder, source, dict(exposure=.3), 256, 144)['data']['pin'] == pin
folder, rep = finish('finish_ambient', dict(ambient=.35))
assert rep['data']['rules']['data_match_ok'] is False and any('sun' in w for w in rep['data']['why']) and not rep['errors'], rep.get('data')
try:
    evidence.finish(folder, source, dict(ambient=.35), 256, 144)
    raise AssertionError('a finish that moved the bound sun was admitted')
except ValueError as e:
    assert str(e) == 'the finish moved what the data drives', e
assert s.locked('S1a', 'S1')['valid'], 'the lock stays'
print('the finish: one that leaves the bound things alone is admitted; `ambient` dims the bound sun and is not (%s)' % rep['data']['why'][0])
print('data_lock ok')
