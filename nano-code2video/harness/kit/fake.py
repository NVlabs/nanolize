# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-in for a model session, for plumbing tests only (PILOT_FAKE=1): writes small valid files for its role."""
import json
import os
import random
import re
import sys
import time
import wave
from pathlib import Path

import numpy as np

W = Path.home() / 'work'
OUT = W / 'out'
OUT.mkdir(exist_ok=True)
role = (W / 'ROLE').read_text().split()
try:
    PROMPT = '' if sys.stdin.isatty() else sys.stdin.read()
except Exception:
    PROMPT = ''
FREE = 'The shot list is yours' in PROMPT           # the run lets the lead decide the shot list
# A run whose shots can be long takes says so to its lead and to its solo session, with its real numbers (roles/LEAD.md,
# roles/TAKESOLO.md). The stand-in then writes a shot list of that shape: TAKE, the frames of each shot. Without
# that sentence nothing here differs from before.
_P = ' '.join(PROMPT.split())
TAKE = None
if 'is a **long take**' in _P:
    _m = re.search(r'`frames` from (\d+) to (\d+) \(24 per second\), all shots together at most (\d+) frames', _P)
    _f = re.search(r'Three shots, `S1`, `S2`, `S3`, of (\d+) frames each', _P)
    if _m:
        _c = re.search(r'Plan (one|\d+)(?: to \d+)? shots?,', _P)
        _n = min(4, 1 if not _c or _c.group(1) == 'one' else int(_c.group(1)))
        TAKE = [max(int(_m.group(1)), min(int(_m.group(2)), int(_m.group(3)) // _n))] * _n
    elif _f:
        TAKE = [int(_f.group(1))] * 3
IDS = ['S1', 'S2', 'S3', 'S4'][:len(TAKE)] if TAKE else None


def last_frame():
    """The frame at which the stand-in's motion ends: 120, as always; in a scene with a long take, its last frame
    (from the shot list above, or from the contract the session was handed)."""
    if TAKE:
        return max(TAKE)
    try:
        con = json.loads((OUT / 'contracts.json').read_text())
        return max(int(s['frames']) for s in con['shots']) if con.get('take') else 120
    except (OSError, ValueError, KeyError, TypeError):
        return 120
READINGS = '## Readings that run' in PROMPT         # the run registers what its shots show of things that only run one way
INJECT = (W / 'INJECT').read_text().strip() if (W / 'INJECT').exists() else ''
if INJECT == 'die_once' and not (W / '.died').exists():      # fault injection: the first attempt dies at once
    (W / '.died').write_text('1')
    print('fake session dies (injected)')
    sys.exit(7)
_sleep = float(os.environ.get('PILOT_FAKE_SLEEP', '0') or 0)
if _sleep > 0 and role[0] not in ('judge', 'critic'):
    time.sleep(_sleep * random.Random(os.getpid()).uniform(.5, 1.0))

BASE = '''
import bpy, math
STALL = (0.0, 0.0, 0.0)
PK = {"AA": (-3, 0, 1), "BB": (0, 0, 1), "CC": (3, 0, 1)}
CAMS = {"S1": ((0, -14, 2.0), (0, -12, 2.0), 28), "S2": ((1, -7, 1.6), (-1, -7, 1.6), 50), "S3": ((0.5, -3.5, 1.2), (0.5, -3.3, 1.2), 85)}
FRAMES = {"S1": 120, "S2": 120, "S3": 120}
#FREE#


def _mat(name, col):
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*col, 1)
    return m


def build_base():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 64; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    sc.render.fps = 24
    sc.render.compositor_device = "CPU"
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("W"); w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.07, 0.12, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = w
    bpy.ops.mesh.primitive_plane_add(size=60); g = bpy.context.object; g.name = "BASE_ground"
    g.data.materials.append(_mat("BASE_ground", (0.2, 0.2, 0.22)))
    for k, p in PK.items():
        col = bpy.data.collections.new("PROXY_" + k); sc.collection.children.link(col)
        bpy.ops.mesh.primitive_cube_add(size=2, location=p); o = bpy.context.object; o.name = "PROXY_%s_box" % k
        for c in list(o.users_collection): c.objects.unlink(o)
        col.objects.link(o)
    for sid, (a, b, lens) in CAMS.items():
        cd = bpy.data.cameras.new("CAM_" + sid); cd.lens = lens; cd.sensor_width = 36
        cam = bpy.data.objects.new("CAM_" + sid, cd); sc.collection.objects.link(cam)
        cam.rotation_euler = (math.radians(86), 0, 0)
        cam.location = a; cam.keyframe_insert("location", frame=1)
        cam.location = b; cam.keyframe_insert("location", frame=FRAMES[sid])
    setup_shot("S1")


def setup_shot(sid):
    sc = bpy.context.scene
    sc.camera = bpy.data.objects["CAM_" + sid]
    sc.frame_start, sc.frame_end = 1, FRAMES[sid]
'''
if TAKE:
    BASE = BASE.replace('#FREE#', 'CAMS["S4"] = ((-2, -5, 1.0), (-1.6, -5, 1.0), 60)\nCAMS = {k: CAMS[k] for k in %r}\nFRAMES = %r' % (IDS, dict(zip(IDS, TAKE))))
elif FREE:
    BASE = BASE.replace('#FREE#', 'CAMS["S4"] = ((-2, -5, 1.0), (-1.6, -5, 1.0), 60)\nFRAMES = {"S1": 18, "S2": 24, "S3": 12, "S4": 10}')
# A scene whose motion comes from data (config `data`; kit/channels.py): the lead of such a scene also writes the
# block `data`, a rig and a first plain version of the program; the simulation session writes the real one. The
# stand-in is a weight on a string that is let go at second 0 and swings above the middle box.
DATA = '**Motion from a simulation.**' in PROMPT
RIG = '''    for name in ("RIG_bob", "RIG_arm"):               # what the channels of the contract's block `data` drive
        sc.collection.objects.link(bpy.data.objects.new(name, None))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, segments=16, ring_count=8)
    b = bpy.context.object; b.name = "BASE_bob"; b.parent = bpy.data.objects["RIG_bob"]
    b.data.materials.append(_mat("BASE_bob", (0.8, 0.5, 0.1)))
    setup_shot("S1")
'''
if DATA:
    BASE = BASE.replace('    setup_shot("S1")\n', RIG, 1)
SIMULATE = '''"""A weight on a string, let go at second 0 (@WHAT@)."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/home/c2v/kit")
import channels  # noqa: E402

L, H, A0 = 1.2, 3.4, 0.5              # the string (m), the height of its pivot (m), the angle it is let go from (rad)
G, C = 9.81, @C@                     # gravity (m/s2), damping (1/s)
PROVISIONAL = @PROV@


class State:
    a, w = A0, 0.0


def step(s, dt, t):                   # held until second 0; then the speed first and the angle with the new speed
    if t >= 0:
        s.w += (-G / L * math.sin(s.a) - C * s.w) * dt
        s.a += s.w * dt


def plain(s, dt, t):                  # a first plain version: a decaying swing written down, no dynamics
    u = max(t + dt, 0.0)
    s.a = A0 * math.exp(-0.5 * C * u) * math.cos(math.sqrt(G / L) * u)


def record(s, t):
    return dict(bob=(L * math.sin(s.a), 0.0, H - L * math.cos(s.a), 0.0, -s.a, 0.0), arm=s.a, swing=s.a)


if __name__ == '__main__':
    P = channels.plan(HERE)
    ch = channels.run(plain if PROVISIONAL else step, State(), P['rate'], P['seconds'], record, t0=P['t0'])
    a, events = ch['swing'], []
    for i in range(1, len(a)):            # the weight passes the lowest point: the moment between two steps
        if (a[i - 1] > 0) != (a[i] > 0):
            events.append(dict(t=P['t0'] + (i - 1 + a[i - 1] / (a[i - 1] - a[i])) / P['rate'], kind='pass', side=1 if a[i] > 0 else -1))
    channels.save(os.path.join(HERE, 'data'), P['rate'], ch, events, fps=P['fps'], frames=P['frames'], t0=P['t0'], provisional=PROVISIONAL,
                  meta=dict(program='simulate.py', seed=0, channels=dict(bob=dict(unit='m, rad', what='the weight'), arm=dict(unit='rad', what='the string'))))
    # extra files of the data folder: one the lead fixes for every version, one only the simulation writes
    channels.extra(os.path.join(HERE, 'data'), 'rig_pivot.json', dict(height=H, string=L), 'the pivot the weight hangs from and the length of its string',
                   units=dict(height='m', string='m'), fixed=True)
    if not PROVISIONAL:
        channels.extra(os.path.join(HERE, 'data'), 'swing_passes.npz', dict(passes=[[e['t'], e['side']] for e in events] or [[0.0, 0.0]]),
                       'every pass of the weight through its lowest point', clock=dict(column='t'),
                       columns=dict(passes=['t', 'side']), units=dict(passes=['s', '1']))
    print('simulate.py: %d steps at %g per second from %.3f s, %d passes%s' % (len(a), P['rate'], P['t0'], len(events), ', provisional' if PROVISIONAL else ''))
'''


def simulate(provisional, damping=0.35):
    """Write out/simulate.py and run it the way a session would, from ~/work: it leaves out/data/."""
    import subprocess
    code = SIMULATE.replace('meta=dict(program=', 'meta=dict(fit_sources=[], program=') if 'fit_sources' in PROMPT else SIMULATE
    (OUT / 'simulate.py').write_text(fill(code, PROV=provisional, C=damping, WHAT='a first plain version' if provisional else 'simulated'))
    p = subprocess.run([sys.executable, str(OUT / 'simulate.py')], cwd=str(W), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(p.stdout.strip()[-600:])
CAMS_PY = '''
import bpy

SHIFT = @SHIFT@


def apply(shots=None):
    for ob in bpy.data.objects:
        if not ob.name.startswith("CAM_"):
            continue
        sid = ob.name[4:]
        if shots is not None and sid not in shots:
            continue
        ad = ob.animation_data
        for fc in (ad.action.fcurves if ad and ad.action else []):
            if fc.data_path == "location":
                for kp in fc.keyframe_points:
                    kp.co[1] += SHIFT[fc.array_index]
                    kp.handle_left[1] += SHIFT[fc.array_index]
                    kp.handle_right[1] += SHIFT[fc.array_index]
                fc.update()
        ob.data.lens *= @LENS@
'''
REGION = '''
import bpy, random
import base


def build():
    rnd = random.Random(@SEED@)
    col = bpy.data.collections.new("@ID@"); bpy.context.scene.collection.children.link(col)
    x0, y0, z0 = base.PK["@ID@"]
    m = bpy.data.materials.new("@ID@_paint"); m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (rnd.random(), rnd.random(), rnd.random(), 1)
    e = bpy.data.materials.new("@ID@_EMIT_lamp"); e.use_nodes = True
    e.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, 0.7, 0.4, 1)
    e.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 8
    for i in range(14):
        bpy.ops.mesh.primitive_cube_add(size=0.3 + 0.4 * rnd.random(), location=(x0 + rnd.uniform(-1, 1), y0 + rnd.uniform(-1, 1), 0.2 + 1.6 * rnd.random()))
        o = bpy.context.object; o.name = "@ID@_thing_%02d" % i
        o.data.materials.append(e if i == 0 else m)
        for c in list(o.users_collection): c.objects.unlink(o)
        col.objects.link(o)
        if i == 1:
            o.keyframe_insert("location", frame=1); o.location.z += 0.6; o.keyframe_insert("location", frame=@LAST@)
    ld = bpy.data.lights.new("@ID@_LAMP_1", "POINT"); ld.energy = 300; ld.color = (1, 0.75, 0.5)
    lo = bpy.data.objects.new("@ID@_LAMP_1", ld); lo.location = (x0, y0 - 1.2, 2.4); col.objects.link(lo)
'''
LOOK = '''
import bpy


def apply():
    sc = bpy.context.scene
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = @SKY@
    sd = bpy.data.lights.new("LOOK_KEY", "SUN"); sd.energy = @SUN@; sd.color = (0.6, 0.7, 1.0)
    so = bpy.data.objects.new("LOOK_KEY", sd); so.rotation_euler = (0.9, 0.2, 0.6); sc.collection.objects.link(so)
    for o in bpy.data.objects:
        if o.type == "LIGHT" and "_LAMP_" in o.name:
            o.data.energy *= @LAMP@
'''
SURFACE_PY = '''
import bpy


def apply():
    n = 0
    for m in bpy.data.materials:
        if m.use_nodes and "Principled BSDF" in m.node_tree.nodes:
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Roughness"].default_value = @ROUGH@
            c = b.inputs["Base Color"].default_value
            b.inputs["Base Color"].default_value = (c[0] * @TINT@, c[1], c[2], 1)
            n += 1
    print("surface pass: materials reached", n)
'''
MOTION_PY = '''
import bpy, math


def apply():
    n = 0
    for i, o in enumerate(bpy.data.objects):
        if o.type != "MESH" or o.animation_data or n >= @COUNT@:
            continue
        z = o.location.z
        for f, dz in ((1, 0.0), (@FMAX@ // 2, @AMP@), (@FMAX@, 0.0)):
            o.location.z = z + dz
            o.keyframe_insert("location", index=2, frame=f)
        n += 1
    print("motion pass: objects reached", n)
'''
SHOT = '''
import bpy


def apply():
    sc = bpy.context.scene
    cam = sc.camera
    cam.data.lens *= @LENS@
    cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 6; cam.data.dof.aperture_fstop = 4
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.15, location=(cam.location.x + 0.4, cam.location.y + 2.0, 0.15))
    o = bpy.context.object; o.name = "@SID@_fg_ball"
    sc.view_settings.exposure = @EXP@
'''


def fill(t, **kw):
    for k, v in kw.items():
        t = t.replace('@%s@' % k, str(v))
    return t


RIGHT_PILE = 'the three piles with the square boxes on the right'
OTHER_PILES = 'without the right pile'

CAST = '**Recorded people in this scene.**' in PROMPT
WALK = dict(library='~/assets/mocap', roles=[dict(id='walker', shots=['S1'], paths=[[[-4, 20], [6, 20]]],
                                                figure=dict(action='walk_a', visible=[], px=190))])
if CAST:
    BASE += """    import os, sys
    sys.path.insert(0, os.path.expanduser("~/kit/people"))
    import people, figures
    figures.remove(people.people_of())
    people.add(%r, shot=sid)
""" % WALK


def lead_files():
    (OUT / 'base.py').write_text('this is not python (' if INJECT == 'bad_lead' else BASE)
    shots = [
        dict(id='S1', title='wide', frames=120, size='wide', lens_mm=28, subject=[0, 0, 1], camera_zone=[[-2, -16, 1], [2, -10, 3]], must_see=['AA', 'BB'], intent='the three boxes', moves=['a cube rises']),
        dict(id='S2', title='medium', frames=120, size='medium', lens_mm=50, subject=[0, 0, 1], camera_zone=[[-3, -9, 1], [3, -5, 2.5]], must_see=['BB'], intent='the middle box', moves=['a cube rises']),
        dict(id='S3', title='close', frames=120, size='close', lens_mm=85, subject=[0.5, 0, 1], camera_zone=[[-1, -5, 0.5], [2, -2, 2]], must_see=['BB'], intent='a detail', moves=['a cube rises'])]
    if FREE or TAKE:
        shots.append(dict(id='S4', title='side', frames=10, size='medium', lens_mm=60, subject=[-3, 0, 1], camera_zone=[[-4, -7, 0.5], [0, -3, 2]], must_see=['AA'], intent='the left box from the side', moves=['a cube rises']))
        for sh, n in zip(shots, TAKE or (18, 24, 12, 10)):
            sh['frames'] = n
    if TAKE:                                        # the shot list of a run with long takes: so many shots, each with its moments
        shots = shots[:len(TAKE)]
        for sh in shots:
            sh['events'] = [dict(frame=1, what='the camera starts to move in'), dict(frame=(1 + sh['frames']) // 2, what='a cube is half way up'),
                            dict(frame=sh['frames'], what='the camera arrives')]
    if role[1:] == ['follow']:      # config sound "follow": something to be heard in every shot
        for i, sh in enumerate(shots):
            heard = [dict(frame=3, what='a cube lands', kind='hit', side=round(-0.6 + 0.4 * i, 1), strength=round(0.3 + 0.2 * i, 1)),
                     dict(frame=9, what='a lamp clicks on')]
            sh['events'] = sorted((sh.get('events') or []) + heard, key=lambda e: e['frame'])     # (a long take keeps its moments beside them)
    if INJECT == 'tagged':
        # The optional fields the pilots read, for tests of what is done with their findings (closure.py). The words
        # "stand-in: ..." in a `what` tell the stand-in judges and the stand-in fix session below how to play:
        # S1: an element whose close look every stand-in judge rejects, a pile that is seen, a cube that never covers
        # the pixels asked for; S2: a cube that is seen until the stand-in fix session hides it.
        shots[0]['targets'] = [dict(part='BB_thing_00', risk='contact', what='the lamp cube on the middle pile (stand-in: refuse)'),
                               dict(part='BB_thing', mode='direct', what='the middle pile'),
                               dict(part='CC_thing_05', mode='small', min_px=4000000, what='one cube of the right pile')]
        if len(shots) > 1:                           # (a run of one long shot has no second shot)
            shots[1]['targets'] = [dict(part='BB_thing_02', mode='direct', what='a cube of the middle pile (stand-in: hide)')]
    if 'Mark any other package' in PROMPT:
        shots[0].setdefault('targets', []).append(dict(part='AA_thing', risk='contact', moving=False, window=[2, 4], what='the left pile'))
    if '## Plan events that have a shape in time' in PROMPT:
        for s in shots:
            s['processes'] = []
        shots[0]['processes'] = [dict(what='one half of the wall lights up', source='stand-in lighting plan',
            box=[0, 0, .5, 1], key=[.5, 0, 1, 1], threshold_ev=1, phases=[
                dict(phase='before', frames=[1, 4], extent=[0, .1], brightness=[-.2, .2], never='No flash.'),
                dict(phase='lit', frames=[5, 9], extent=[.9, 1], brightness=[1.25, 2.5], never='No second onset.')])]
    if READINGS:                                    # the run registers readings: a counter that every shot shows, five more in each
        for k, sh in enumerate(shots):
            a = 10 + 5 * k if not (INJECT == 'readings_back' and k == 1) else 2
            sh['readings'] = [dict(run='tally', shows='%d' % a, **{'from': a, 'to': a + 5})]
    scoped = 'Optional `only_shots`' in PROMPT
    if scoped:
        shots[0]['intent'] = RIGHT_PILE
        for shot in shots[1:]:
            shot['intent'] += ' ' + OTHER_PILES
    con = dict(title='test', fps=24, resolution=[3840, 2160], hero='BB', shots=shots)
    if '## Assembled scene' in PROMPT:
        con['compose'] = dict(relations=[dict(id='separate', a='AA_thing_00', b='CC_thing_00', kind='clear',
                                               gap_mm=0, source='the piles have separate footprints', shot='S1',
                                               window=[1, 1], move_by=[['AA'], ['CC']])])
    if '**Baked media.**' in PROMPT:
        con['medium'] = [dict(shot='S1', part='BB_vapour', regime='gas', what='A vent blows upwards (stand-in: pass)',
                              window=[1, 6], box=[[-1, -2, 1], [1, 0, 3]], source=[0, -1, 1.6], radius=.3,
                              emit=[1, 6], velocity=[0, 0, .5], strikes=[], lifetime_s=1, resolution=24,
                              temperature=.5, fuel=0, density=6, color=[.9, .9, 1],
                              expect=dict(reach_m=[.1, 3], peak_m_s=[0, 20], loss=[0, 1]))]
    if DATA:                                         # the block, with the handle the task names; the rig is in base.py
        import re
        con['data'] = dict(rate=120, what='A weight on a string is let go at second 0, swings above the middle box and comes to rest.',
                           handle=int((re.findall(r'"data": \{"rate": \d+, "handle": (\d+)', PROMPT) + re.findall(r'"handle": (\d+)\}`', PROMPT) + ['0'])[0]),
                           channels=[dict(name='bob', kind='pose', to='RIG_bob', what='the weight: place and rotation'),
                                     dict(name='arm', kind='value', to='RIG_arm', path='rotation_euler', index=1, what='the angle of the string, radians'),
                                     dict(name='swing', kind='free', what='the same angle, for the sound')],
                           events=['pass: the weight passes its lowest point'])
    if CAST:
        con['people'] = WALK
    (OUT / 'contracts.json').write_text(json.dumps(con))
    if DATA:                                         # a lead's first, plain version; the one session of a solo scene writes the simulation itself
        simulate(role[0] != 'solo')
    regions = [dict(id=k, title='box ' + k, box=[[-1, -1, 0], [1, 1, 2]], brief='A pile of things. ' * 5,
                    inventory=[dict(thing='cube', count=14), dict(thing='lamp', count=1)],
                    seen={k: v for k, v in dict(S1='far', S2='mid', S3='near').items() if not TAKE or k in IDS}, disorder=[dict(thing='a cube on its side', count=2)],
                    moving=['a cube rises'] if k == 'BB' else []) for k in ('AA', 'BB', 'CC')]
    if scoped:
        regions[-1].update(only_shots=['S1'], seen={'S1': 'far'})
    (OUT / 'regions.json').write_text(json.dumps(regions))
    (OUT / 'CONTRACT.md').write_text('Metres, Z up. Prefix names with the package id.\n')
    (OUT / 'SYNOPSIS.md').write_text('Three boxes at dusk.\n')


def state_readings(sid, told=True):
    """The statement of a shot's readings beside its module (shot_<sid>_readings.py): the literal the role text
    gives a shot's author (told), else what the contract registers for the shot."""
    import re
    m = re.search(r'^    READINGS = (\[.*\])$', PROMPT, re.M) if told else None
    literal = m.group(1) if m else None
    if literal is None and (OUT / 'contracts.json').exists():
        rows = next((x.get('readings') for x in json.loads((OUT / 'contracts.json').read_text())['shots'] if x['id'] == sid), None)
        literal = json.dumps([{k: r[k] for k in ('run', 'from', 'to')} for r in rows]) if rows else None
    if literal:
        if INJECT == 'readings_wrong':
            literal = json.dumps([dict(r, to=r['to'] + 3) for r in json.loads(literal)])
        (OUT / ('shot_%s_readings.py' % sid.lower())).write_text('READINGS = %s\n' % literal)


def builder_files(rid):
    if '**Library request.**' in PROMPT:
        (OUT / 'request.json').write_text(json.dumps(dict(kind='model', tags=['lamp'], fallback='build a lamp from primitives')))
    if (W / 'scout/list.json').is_file():
        items = json.loads((W / 'scout/list.json').read_text())['candidates']
        (OUT / 'choices.json').write_text(json.dumps({x['id']: 'not used because the boxes have plain faces' for x in items}))
    (OUT / ('region_%s.py' % rid.lower())).write_text(fill(REGION, ID=rid, SEED=sum(map(ord, rid)), LAST=last_frame()))
    (OUT / ('inventory_%s.json' % rid.lower())).write_text(json.dumps([dict(thing='cube', asked=14, built=14), dict(thing='lamp', asked=1, built=1)]))
    (OUT / 'REPORT.md').write_text('14 cubes, one lamp.\n')


def sound_file():
    con = json.loads((OUT / 'contracts.json').read_text())
    n = int(48000 * sum(s['frames'] for s in con['shots']) / 24)
    t = np.arange(n) / 48000
    a = 0.1 * np.sin(2 * np.pi * 110 * t) + 0.05 * np.random.default_rng(1).standard_normal(n)
    st = (np.stack([a, a], 1) * 32767).astype(np.int16)
    with wave.open(str(OUT / 'ambience.wav'), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(st.tobytes())
    (OUT / 'sound.py').write_text('# fake\n')


SOUND_PY = '''"""The stand-in's sound for a finished picture: a bed that lasts and one track of hits for every kind of event."""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.expanduser('~/kit'))
import soundcheck

os.chdir(Path(__file__).resolve().parent.parent)    # the folder that holds in/ and out/
LATE = @LATE@                                       # seconds every hit comes after its event
pic = json.loads(Path('in/picture.json').read_text())
n = pic['pairs']
rng = np.random.default_rng(@SEED@)
bed = 0.05 * np.sin(2 * np.pi * 110 * np.arange(n) / 48000.0) + 0.02 * rng.standard_normal(n)
tracks = [dict(name='bed', what='the room', kind='continuous', samples=bed, gain=0.8)]
events = [json.loads(x) for x in Path('in/events.jsonl').read_text().splitlines() if x.strip()]
kinds = sorted({e['kind'] for e in events})
for kind in kinds:
    x = np.zeros((n, 2))
    for e in events:
        a = int(round(48000 * (e['t'] + LATE)))
        m = min(2400, n - a)
        if e['kind'] == kind and a >= 0 and m > 0:
            side, level = float(e.get('side', 0.0)), 0.15 + 0.25 * float(e.get('strength', 0.5))
            grain = level * rng.standard_normal(m) * np.exp(-np.arange(m) / 400.0)
            x[a:a + m] += grain[:, None] * np.array([1 - side, 1 + side]) / 2
    tracks.append({'name': kind, 'what': 'one hit for each event of kind ' + kind, 'kind': 'events', 'from': [kind],
                   'samples': np.clip(x, -1, 1), 'gain': 0.6 / len(kinds), 'tail_s': 0.2})
@FOLEY@soundcheck.deliver('out', tracks)
'''


def sound_follow(cand, fix=False):
    """The program of the sound that is made after the picture (role soundfollow; soundfix is its one repair).
    PILOT_FAKE_SOUND asks for a fault: `late` (the hits of the first program come 50 ms after their events, the
    repair's are in time), `random` (no two runs write the same bytes)."""
    fault = os.environ.get('PILOT_FAKE_SOUND', '')
    seed = "int.from_bytes(os.urandom(4), 'little')" if fault == 'random' else sum(map(ord, cand))
    request = ''
    if (W / 'in/foley').is_dir():
        request = '''if kinds:
    ids = [r['id'] for r in pic['foley']['index']]
    kind = next((e['kind'] for e in events if 'side' in e), kinds[0])
    tracks[1 + kinds.index(kind)]['foley'] = [ids.pop(0) if ids else None for e in events if e['kind'] == kind]
'''
    (OUT / 'sound.py').write_text(fill(SOUND_PY, SEED=seed, LATE=0.05 if fault == 'late' and not fix else 0.0, FOLEY=request))
    (OUT / 'SOUNDNOTES.md').write_text('A bed and one track of hits for each kind of event.\n')


R2_MORE = '''
    for i in range(@N@):
        bpy.ops.mesh.primitive_cube_add(size=0.12 + 0.2 * rnd.random(), location=(x0 + rnd.uniform(-1.3, 1.3), y0 + rnd.uniform(-1.6, 1.0), 0.1 + 2.0 * rnd.random()))
        o = bpy.context.object; o.name = "@ID@_small_%02d" % i
        o.data.materials.append(m)
        o.rotation_euler = (rnd.random(), rnd.random(), rnd.random())
        for c in list(o.users_collection): c.objects.unlink(o)
        col.objects.link(o)
        if i % 4 == 0:
            o.keyframe_insert("rotation_euler", frame=1); o.rotation_euler.z += 1.5; o.keyframe_insert("rotation_euler", frame=@LAST@)
'''
kind = role[0]
if kind == 'lead':
    lead_files()
elif kind == 'builder':
    builder_files(role[1])
    if role[1] == 'AA' and '## Assembled scene' in PROMPT:
        (OUT / 'LIMITS.md').write_text('LIMIT dropped S1 1-1 The top cube has no label.\n')
elif kind == 'round2':
    rid, tag = role[1], role[2]
    p = OUT / ('region_%s.py' % rid.lower())
    count = 24 if tag == '-' else 24 + 12 * (ord(tag) - ord('a'))
    p.write_text(p.read_text() + fill(R2_MORE, ID=rid, N=count, LAST=last_frame()))
    (OUT / 'R2NOTES.md').write_text('More small cubes, some of them turning.\n')
elif kind == 'owner':
    if 'CC' in role[1:]:
        p = OUT / 'region_cc.py'
        p.write_text(p.read_text() + '''
    for obj in col.objects:
        if obj.type == 'MESH':
            bevel = obj.modifiers.new("Round corners", "BEVEL")
            bevel.width = min(obj.dimensions) / 20
            bevel.segments = 3
''')
        (OUT / 'OWNERNOTES.md').write_text('Bevelled the edges of the boxes in CC. Check the highlights on the right pile in S1.\n')
elif kind == 'hero':
    (OUT / 'hero.py').write_text('''
import bpy, math, random


def build():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 64; sc.cycles.use_denoising = True
    w = bpy.data.worlds.new("W"); w.use_nodes = True; sc.world = w
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    rnd = random.Random(%d)
    bpy.ops.mesh.primitive_plane_add(size=4)
    for i in range(12):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=0.05 + 0.05 * rnd.random(), location=(rnd.uniform(-.4, .4), rnd.uniform(-.4, .4), 0.08))
        o = bpy.context.object; o.name = "ball_%%02d" %% i
        if i < 4:
            o.keyframe_insert("location", frame=1); o.location.z += 0.2; o.keyframe_insert("location", frame=120)
    cd = bpy.data.cameras.new("CAM"); cam = bpy.data.objects.new("CAM", cd); sc.collection.objects.link(cam)
    cam.location = (0, -1.2, 1.0); cam.rotation_euler = (math.radians(50), 0, 0)
    ld = bpy.data.lights.new("key", "AREA"); ld.energy = 200; lo = bpy.data.objects.new("key", ld); lo.location = (0.5, -0.5, 1.5); sc.collection.objects.link(lo)
''' % sum(map(ord, role[1])))
    (OUT / 'NOTES.md').write_text('Balls on a plane.\n')
elif kind == 'solo':
    lead_files()
    for rid in ('AA', 'BB', 'CC'):
        builder_files(rid)
    (OUT / 'look.py').write_text(fill(LOOK, SKY='(0.08, 0.10, 0.14, 1)', SUN=1.2, LAMP=1))
    for sid in IDS or ('S1', 'S2', 'S3') + (('S4',) if FREE else ()):
        (OUT / ('shot_%s.py' % sid.lower())).write_text(fill(SHOT, SID=sid, LENS=1.0, EXP=0.0))
        if READINGS:
            state_readings(sid, told=False)
    sound_file()
    if DATA:
        (OUT / 'SIM_NOTES.md').write_text('A pendulum of 1.2 m, let go from 0.5 rad at second 0, semi-implicit Euler at the rate of the contract.\n')
elif kind == 'showrunner':
    n = int((W / 'N').read_text()) if (W / 'N').exists() else 2
    ex = (W / 'example_scene.md').read_text() if (W / 'example_scene.md').exists() else 'A place.\n'
    (OUT / 'BIBLE.md').write_text('A film of %d test scenes. The same boxes appear in every scene.\n' % n)
    (OUT / 'shared.py').write_text('PALETTE = dict(box=(0.6, 0.3, 0.2))\n')
    for i in range(1, n + 1):
        (OUT / ('scene_%d.md' % i)).write_text('"Test scene %d."\n\n' % i + ex)
    if 'You decide the structure' in PROMPT:         # a free film: one scene fewer than the runs that were made, with lengths
        n = max(1, n - 1)
        for i in range(1, n + 1):
            (OUT / ('scene_%d.md' % i)).write_text('"Test scene %d."\n\n' % i + ex + '\nLength: %d seconds\n' % (2 + i))
        (OUT / 'film.json').write_text(json.dumps(dict(title='test film', music_to=None, scenes=[
            dict(id=chr(64 + i), file='scene_%d.md' % i, title='scene %d' % i, seconds=2 + i, kind='set') for i in range(1, n + 1)])))
    else:
        (OUT / 'film.json').write_text(json.dumps(dict(title='test film', scenes=[dict(id=chr(64 + i), file='scene_%d.md' % i, title='scene %d' % i) for i in range(1, n + 1)])))
elif kind == 'editor':
    import re
    clips = re.findall(r'^\| `([A-Z]\.\w+)` \|[^|]*\|[^|]*\| (\d+) \|', (W / 'CLIPS.md').read_text(), re.M)
    cut = [dict(clip=c, **{'from': 3, 'to': int(n) - 2}) for c, n in clips]
    retry = 'A cut before yours was refused' in PROMPT and 'the cut plays a reading backwards' in PROMPT
    if not retry:
        cut = cut[1:2] + cut[:1] + cut[2:]           # swap the first two, to see that the order is followed (a second editor, told that this was refused, keeps the order)
    (OUT / 'edit.json').write_text(json.dumps(dict(clips=cut, note='stand-in cut')))
    (OUT / 'EDIT.md').write_text('Trimmed two frames at each end.\n' if retry else 'Trimmed two frames at each end, swapped the first two shots.\n')
elif kind == 'lighting':
    two = role[1] == 'L2'
    (OUT / 'look.py').write_text(fill(LOOK, SKY='(0.02, 0.03, 0.09, 1)' if two else '(0.08, 0.10, 0.14, 1)', SUN=0.4 if two else 1.2, LAMP=3 if two else 1))
    (OUT / 'LOOK.md').write_text('Cool sky, warm lamps.\n')
elif kind == 'integrator':
    (OUT / 'finish.py').write_text('def finish():\n    pass\n')
    (OUT / 'SET.md').write_text('Three piles of cubes.\n')
elif kind == 'shot':
    sid, cand = role[1], role[2]
    (OUT / ('shot_%s.py' % sid.lower())).write_text(fill(SHOT, SID=sid, LENS=dict(a=1.0, b=1.2).get(cand, 0.9), EXP=dict(a=0.0, b=0.5).get(cand, -0.3)))
    (OUT / 'SHOTNOTES.md').write_text('Slow push.\n')
    if 'The reading this shot shows' in PROMPT:
        state_readings(sid)
elif kind == 'fix':
    p = OUT / ('shot_%s.py' % role[1].lower())
    more = ''
    try:        # a target of this shot that says "stand-in: hide": the fix hides it, so that a look at the fix finds the shot worse
        mine = [s for s in json.loads((OUT / 'contracts.json').read_text())['shots'] if s['id'] == role[1]]
        for t in (mine[0].get('targets') or []) if mine else []:
            if 'stand-in: hide' in str(t.get('what')) and t.get('part'):
                more += '    for o in bpy.data.objects:\n        if o.name.startswith(%r):\n            o.hide_render = True\n' % t['part']
    except (OSError, ValueError, KeyError):
        pass
    p.write_text(p.read_text() + '    sc.view_settings.exposure += 0.3\n' + more)
    (OUT / 'FIXNOTES.md').write_text('Brighter.\n')
    if 'The reading this shot shows' in PROMPT and not (OUT / ('shot_%s_readings.py' % role[1].lower())).exists():
        state_readings(role[1])
elif kind == 'mediumfix':
    # The repair of one declared medium (roles/MEDIUM_FIX.md): a little more of eddies each round, which the stand-in
    # seat asks of an entry that says "stand-in: repair". One that says "stand-in: loosen" comes back with a wider
    # range as well, which is not a repair's to change.
    p = OUT / 'medium.json'
    e = json.loads(p.read_text())
    e['vorticity'] = round(e.get('vorticity', 0) + .05, 2)
    if 'stand-in: loosen' in e['what']:
        e['expect']['reach_m'] = [0, 100]
    p.write_text(json.dumps(e))
elif kind == 'revise':
    # a revision of a delivered shot: the shot's own apply() wrapped, and a helper module of the shot beside it
    sid, cand = role[1], (role[2] if len(role) > 2 else 'a')
    gain = dict(a=0.3, b=0.6).get(cand, 0.9)
    p = OUT / ('shot_%s.py' % sid.lower())
    (OUT / ('shot_%s_revise.py' % sid.lower())).write_text('GAIN = %r\n' % gain)
    p.write_text(p.read_text() + '\n\n_delivered_apply = apply\n\n\ndef apply(*a, **kw):\n    import bpy\n    import shot_%s_revise as rv\n'
                 '    out = _delivered_apply(*a, **kw)\n    bpy.context.scene.view_settings.exposure += rv.GAIN\n    return out\n' % sid.lower())
    (OUT / 'REVISENOTES.md').write_text('Brighter by %s stops, as the note asks.\n' % gain)
    planned = re.search(r'^    (clip|walk) role (\{.*\})$', PROMPT, re.M)
    if planned and '**Recorded figure for this revision.**' in PROMPT:
        person = json.loads(planned[2])
        person.update(dict(paths=[[[-4, 20], [6, 20]]]) if planned[1] == 'walk' else dict(spots=[[2, 20, 120]]))
        (OUT / ('shot_%s_people.py' % sid.lower())).write_text('PEOPLE = %r\n' % dict(roles=[person]))
        code = '    import os, sys, shot_%s_people as actors\n    sys.path.insert(0, os.path.expanduser("~/kit/people"))\n' % sid.lower()
        code += '    import people, figures\n    figures.remove([a for a in people.people_of() if a.get("people_role") == %r])\n' % person['id']
        code += '    people.add(actors.PEOPLE, shot=%r)\n' % sid
        p.write_text(p.read_text().removesuffix('    return out\n') + code + '    return out\n')
    elif '**People by motion capture.**' in PROMPT:    # the note asked for people: the block of this shot, a literal in a helper module
        (OUT / ('shot_%s_people.py' % sid.lower())).write_text('PEOPLE = %r\n' % dict(
            library='~/assets/mocap', seed=3, ground=0.0, roles=[dict(id='porter', count=2, tags=['walk'], paths=[[[-4, 2], [4, 2]], [[4, 5], [-4, 5]]])]))
elif kind == 'sound':
    sound_file()
elif kind in ('soundfollow', 'soundfix'):
    sound_follow(role[1], fix=kind == 'soundfix')
elif kind == 'sim':                                  # the simulation session: the program with its dynamics, run once, and its notes
    simulate(False, damping=0.35 if role[1] == 'a' else 0.5)
    (OUT / 'SIM_NOTES.md').write_text('A pendulum of 1.2 m, let go from 0.5 rad at second 0, semi-implicit Euler at the rate of the contract.\n')
elif kind == 'research':
    fname = dict(facts='FACTS.md', look='LOOK.md', cinema='CINEMA.md', meaning='MEANING.md')[role[1]]
    (OUT / fname).write_text('# %s\n\n' % role[1] + ''.join('- finding %d of the stand-in research session (%s), with a number: %d mm\n' % (i, role[1], 10 * i) for i in range(1, 30)))
    (OUT / 'img').mkdir(exist_ok=True)
    (OUT / 'img' / 'INDEX.md').write_text('No pictures: this is a stand-in session.\n')
elif kind == 'camera':
    k = int(role[1][1:])
    (OUT / 'cams.py').write_text(fill(CAMS_PY, SHIFT=repr([0.6 * k, -0.4 * k, 0.15 * k]), LENS=1.0 + 0.1 * k))
    (OUT / 'CAMNOTES.md').write_text('Moved every camera a little.\n')
elif kind == 'surface':
    k = int(role[1][2:])
    (OUT / 'surface.py').write_text(fill(SURFACE_PY, ROUGH=0.25 * k, TINT=1.0 + 0.3 * k))
    (OUT / 'SURFNOTES.md').write_text('Changed the roughness of every material.\n')
elif kind == 'motion':
    k = int(role[1][2:])
    (OUT / 'motion.py').write_text(fill(MOTION_PY, COUNT=6 * k, AMP=0.4 * k, FMAX=24))
    (OUT / 'MOTIONNOTES.md').write_text('A few cubes rise and fall.\n')
elif kind in ('judge', 'critic'):
    import re
    sch = json.loads((W / 'schema.json').read_text())
    rnd = random.Random(os.getpid())
    props = sch['properties']
    ans = {}
    if 'phases' in props:
        rows = [json.loads(line) for line in re.findall(r'^Phase (.*)$', PROMPT, re.M)]
        ans = dict(phases=[dict(id=r['id'], verdict={'within':'pass', 'outside':'fail'}.get(r['program'], 'not observed'),
                                frame=next(iter(r['outside'] or r['shown']), 0), note='stand-in: lighting ' + r['program']) for r in rows])
    elif 'impression' in props:                       # a photographic reading without a control script abstains
        ans = dict(impression='unseen', why='stand-in without a reading', faults=[])
    elif 'basis' in props and 'view' in props and 'issues' in props:
        ans = dict(view='seen', basis='stand-in boxes', issues=[dict(where='box on left', evidence='gap under base', outcome='contact')])
    elif 'intent_reads' in props:
        ans = {k: 'yes' for k in props}
        ans.update(action_reads='unseen', structure_holds='no', photo_or_render='render', why='a floating box',
                   issues=[dict(issue='middle frame at left, a gap under the top box', outcome='the upper box rests on the lower one')])
    elif 'notes' in props and 'one corresponding outcome' in PROMPT:
        ans = dict(first_impression='render', why='a floating box',
                   notes=[dict(package='AA', problems=['gap below the box at left'], do=['the box sits on the shelf'])])
    elif 'ranking' in props:
        # A motion seat prefers the simulation with fewer reversed steps against an independent measurement.
        blocks = re.split(r'^Candidate ([AB])$', PROMPT, flags=re.M)[1:]
        ranked = []
        for letter, text in zip(blocks[::2], blocks[1::2]):
            misses = sum(len(r['reversed_at']) for line in re.findall(r'^Independent checks: (.*)$', text, re.M) for r in json.loads(line))
            sid = re.search(r'^' + letter + r'_(\w+)\.png', text, re.M)[1]
            ranked.append((misses, dict(candidate=letter, shot=sid, frame=1, observation='stand-in: %d reversals' % misses)))
        ans = dict(ranking=[r for m, r in sorted(ranked, key=lambda x: x[0])], decision='choose', reason='stand-in: signed steps')
    elif 'You see all of LEFT first' in PROMPT:
        same = all(p.read_bytes() == (W / p.name.replace('LEFT_', 'RIGHT_')).read_bytes() for p in W.glob('LEFT_*'))
        ans = dict(more_real='tie' if same else rnd.choice(['L', 'R']), finer_detail='tie', reason='stand-in comparison')
    elif {'photo_or_render', 'issues'} <= set(props) and (RIGHT_PILE in PROMPT or OTHER_PILES in PROMPT):
        ans = dict.fromkeys(props, 'yes')
        ans.update(photo_or_render='photo', why='The boxes look solid.', things=['boxes'], issues=[])
        if RIGHT_PILE in PROMPT and 'Judge this version on its own.' not in PROMPT:
            issue = 'The razor-sharp edges of the boxes on the right give away the render.'
            ans.update(looks_photographic='no', photo_or_render='render', why=issue,
                       issues=[dict(issue=issue, fix='Try a narrow highlight along each edge.')])
    elif set(props) == {'routes'}:
        # Only the right pile belongs to the owner repair. Other notes stay with the shot author.
        ans['routes'] = []
        blocks = re.split(r'^(F\d+)\b', PROMPT, flags=re.M)[1:]
        for key, text in zip(blocks[::2], blocks[1::2]):
            if 'boxes on the right' in text or ('looks_photographic' in text and RIGHT_PILE in PROMPT):
                counts = re.search(r'crop_r\.png.*pixels (\{.*\})', PROMPT)
                counts = json.loads(counts[1]) if counts else {}
                # At reduced resolution the right crop may include much of the floor.
                owner = 'pixels' if counts.get('CC', 0) > max((n for k, n in counts.items() if k != 'CC'), default=0) else 'package:CC'
                ans['routes'].append(dict(id=key, owner=owner, why='The right pile has unbroken sharp edges.', severity='major',
                                          element='right pile', view='crop_r.png', question='Do the right boxes catch light on rounded edges?',
                                          render='yes', method='edges'))
            else:
                ans['routes'].append(dict(id=key, owner='shot', why='Check the framing.', severity='minor', element='unknown',
                                          view='mid_small.jpg', question='Is the subject clear?', render='no', method='variants'))
    elif set(props) == {'outcome', 'reason', 'render'}:
        ans = dict(outcome='cured', reason='The rounded corners of the right pile now catch the light.', render='no')
    elif set(props) == {'items'} and 'verdict' in ((props['items'].get('items') or {}).get('properties') or {}):
        # The triage seat of closure.py: one entry for each finding F1, F2, ... of its question. A finding whose text
        # says "stand-in: no fault" or "stand-in: cannot tell" gets that verdict, every other one is a fault. A
        # question that says "stand-in: silent" anywhere gets no answer (a seat that ends without one).
        blocks = re.split(r'^(F\d+)\b', PROMPT.split('The findings:')[-1], flags=re.M)[1:]
        ans['items'] = []
        for key, text in zip(blocks[::2], blocks[1::2]):
            verdict = 'no fault' if 'stand-in: no fault' in text else 'cannot tell' if 'stand-in: cannot tell' in text else 'fault'
            note = ('The thing %s is about looks wrong where the shot shows it: make it read as what the plan says.' % key if verdict == 'fault'
                    else 'Stand-in answer for %s: %s.' % (key, verdict))
            ans['items'].append(dict(id=key, verdict=verdict, note=note))
        if 'stand-in: silent' in PROMPT:
            ans = None
    elif {'asked', 'fits'} <= set(props) and 'stand-in: cannot tell' in PROMPT:
        ans = dict(asked='cannot tell', fits='cannot tell', reason='the view shows neither')
    elif set(props) == {'bake', 'reason'}:
        # "stand-in: refuse" is never accepted, "stand-in: repair" once a repair session has given it eddies
        bad = 'stand-in: refuse' in PROMPT or ('stand-in: repair' in PROMPT and re.search(r'"vorticity": 0[,\s]', PROMPT))
        ans = dict(bake='change' if bad else 'accept', reason='The puff stops short.' if bad else 'The puff travels up.')
    elif {'checks', 'accept'} <= set(props) and 'stand-in:' in PROMPT:
        # A close look (pilots.py) at an element that says how the stand-in judges it: "stand-in: refuse" is rejected
        # on its first line by every judge, any other "stand-in: ..." passes. Without those words the answer is the
        # general one below, as it always was (not in the form of the schema: recorded as "not examined").
        ids = [i for i in re.findall(r'^([a-z][a-z0-9_]*): ', PROMPT, re.M) if i != 'accept']
        bad = 'stand-in: refuse' in PROMPT
        ans = dict(accept='fail' if bad else 'pass', reason='the stand-in rejects it' if bad else 'none',
                   checks=[dict(id=i, verdict='fail' if bad and n == 0 else 'pass', note='stand-in fault' if bad and n == 0 else 'none')
                           for n, i in enumerate(ids)])
    else:
        seen = {'pick', 'repair', 'hits'} <= set(props)      # a judge of the late sound: the first candidate, one note
        for k, v in props.items():
            if seen:
                ans[k] = v['enum'][0] if 'enum' in v else ['track hit: let every hit start on its event'] if v['type'] == 'array' else 'fake'
            elif 'enum' in v:
                ans[k] = rnd.choice(v['enum'])
            elif v['type'] == 'array' and k == 'notes':
                ans[k] = [dict(package=pk, problems=['all cubes are the same'], do=['add 20 smaller cubes at random angles']) for pk in ('AA', 'BB')]
            elif v['type'] == 'array' and k == 'pictures':      # which pictures are photographs of what (realcheck.py): all of them, of boxes
                ans[k] = [dict(name=p.stem, camera='yes', kinds=['box', 'floor'], boxes=[]) for p in sorted(W.glob('P*.jpg'), key=lambda p: int(p.stem[1:]))]
            elif v['type'] == 'array' and k == 'tells':         # what gives a render away beside photographs (realcheck.py)
                ans[k] = [dict(where='centre', on='the cubes', what='all cubes are one size and one flat colour', ref='REF1',
                               instead='boxes of many sizes, dented and stained', kind='density')]
            elif v['type'] == 'array':
                ans[k] = [dict(issue='too dark on the left', fix='raise exposure by 0.3')] if k == 'issues' else ['box']
            else:
                ans[k] = 'fake'
        if 'planned' in (props.get('verdict') or {}).get('enum', []):
            # the seat that reads a finding of the quality check against the plan (judge/QCREAD.md): decided from the
            # question, so that a test knows the answer. Planned when the plan's text names the kind of the finding.
            kind = re.search(r'\(kind: ([a-z ]+)\)', PROMPT)
            plan = re.search(r'\nPLAN:\n(.*?)\nEND OF PLAN', PROMPT, re.S)
            ans['verdict'] = 'cannot tell' if not (kind and plan) else 'planned' if kind[1].split()[-1] in plan[1].lower() else 'fault'
            ans['reason'] = 'stand-in: the plan %s the word "%s"' % ('names' if ans['verdict'] == 'planned' else 'does not name', kind[1] if kind else '?')
    if ans is not None:
        (W / 'answer.json').write_text(json.dumps(ans))
print('fake session done:', role)
