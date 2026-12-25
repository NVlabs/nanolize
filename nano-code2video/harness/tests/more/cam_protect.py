# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A shot that the contract films with a small camera (`camera_kind`), through the lock and the finish.
Real Blender on a CPU (the fixture of tests/core), no model, no GPU.

1. What the scheduler hands on: without the config key the field is dropped; with it a shot keeps a valid kind
   and gets `aperture` among its protected values, so no finish is planned that only opens the stop.
2. The lock of a shot whose contract names a kind and whose module does not know about it: build.py makes the
   camera that kind and keys its exposure, the camera's own exposure time is the author's shutter, the lock adds
   the rule `camera_kind_ok`, the evidence is admitted. A subject 50 degrees off the axis is in the frame of the
   bent lens (a straight lens of that focal length would put it outside), and the lock says where.
3. A shot module that calls camlike itself (another field of view, a rolling shutter, its own exposure values):
   the build keeps the module's camera. A module that makes another kind than the contract names fails the rule.
   A `shutter` in the contract holds against the camera's rule.
4. After the lock: a finish (less sky light, more exposure, the film lens, an opened stop) leaves every protected
   value, the camera's layer and its exposure keys as they were. camlike on the locked file: expose() changes the
   keys and nothing else; apply() with the four groups protected changes neither lens nor focus nor shutter;
   apply() without protection does (the comparison can see a change).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

sys.path.insert(0, str(tree / 'kit'))
import camlike  # noqa: E402

s = module()

# ---------------------------------------------------------------- 1. what the scheduler hands on
lead = root / 'lead'
lead.mkdir()
(lead / 'base.py').write_text('def build_base(): pass\n')
write(lead / 'contracts.json', dict(shots=[dict(id='S1', size='wide', camera_kind='action'), dict(id='S2', size='medium', camera_kind=' Dash ', protect=['aperture']),
                                           dict(id='S3', size='close', camera_kind='pinhole'), dict(id='S4', camera_kind='none'), dict(id='S5')]))
s.CFG['max_shots'] = 5
con = s.norm_contracts(lead / 'contracts.json')
assert all('camera_kind' not in x for x in con['shots']), 'without the config key the field does not exist'
assert [x.get('protect') for x in con['shots']] == [None, ['aperture'], None, None, None], con['shots']
plain = s.finish_plan(con['shots'][0])
assert 'shallow' in plain and plain['shallow'].get('dof_stops'), plain
s.CFG['camera_kind'] = 'lead'
con = s.norm_contracts(lead / 'contracts.json')
assert [x.get('camera_kind') for x in con['shots']] == ['action', 'dash', None, None, None], con['shots']
assert [x.get('protect') for x in con['shots']] == [['aperture'], ['aperture'], None, None, None], con['shots']
assert s.protect_of(con['shots'][0]) == ['camera', 'shutter', 'focus', 'aperture'] and s.protect_of(con['shots'][4]) == ['camera', 'shutter', 'focus']
plan = s.finish_plan(con['shots'][0])
assert plan and 'shallow' not in plan and not any(v.get('dof_stops') and 'aperture' not in v['protect'] for v in plan.values()), plan
assert sorted(s.finish_plan(con['shots'][4])) == sorted(plain), 'a film camera keeps every finish'
s.CFG['camera_kind'] = 'security'
con = s.norm_contracts(lead / 'contracts.json')
assert [x.get('camera_kind') for x in con['shots']] == ['action', 'dash', 'security', None, 'security'], con['shots']
s.CFG['camera_kind'] = 'lead'
s.CFG['max_shots'] = 3

# ---------------------------------------------------------------- 2. the lock
shots = scene(s)
MOVE = """
import bpy
def apply():
    ob = bpy.data.objects['BOX_test']
    ob.location.x = -2.0
    ob.keyframe_insert('location', frame=1)
    ob.location.x = 2.0
    ob.keyframe_insert('location', frame=9)
"""
OWN = MOVE + """    import os, sys
    sys.path.insert(0, os.path.expanduser('~/kit'))
    import camlike
    sc = bpy.context.scene
    camlike.apply(sc, sc.camera, 'action', light='day', roll=True, fov_deg=120)
    camlike.expose(sc, wanted={1: 0.0, 5: 1.0, 9: 1.0})
"""
OTHER = MOVE + """    import os, sys
    sys.path.insert(0, os.path.expanduser('~/kit'))
    import camlike
    camlike.apply(bpy.context.scene, bpy.context.scene.camera, 'phone')
"""
STATE = root / 'state.py'
STATE.write_text("""
import bpy, json, sys
sys.path.insert(0, %r)
import camlike
sc = bpy.context.scene
cam = sc.camera
rows = []
for f in (1, 5, 9):
    sc.frame_set(f)
    g = bpy.context.evaluated_depsgraph_get()
    d = cam.evaluated_get(g).data
    rows.append(dict(camera=[[round(v, 6) for v in row] for row in cam.evaluated_get(g).matrix_world]
                     + [d.type, d.lens, d.shift_x, d.shift_y, d.sensor_width, d.sensor_height, d.fisheye_fov]
                     + [getattr(d, 'fisheye_polynomial_k%%d' %% i) for i in range(5)],
                     aperture=[bool(d.dof.use_dof), d.dof.aperture_fstop, d.dof.aperture_blades],
                     focus=[d.dof.focus_distance, d.dof.focus_object.name if d.dof.focus_object else None]))
r, c = sc.render, sc.cycles
nt = sc.node_tree if sc.use_nodes else None
print('STATE ' + json.dumps(dict(
    optics=rows, shutter=[bool(r.use_motion_blur), r.motion_blur_shutter, r.motion_blur_position, c.rolling_shutter_type, c.rolling_shutter_duration],
    keys=[[int(f), round(v, 5)] for f, v in camlike.keyed(sc)], nodes=sum(1 for n in nt.nodes if n.name.startswith('FILM_lens')) if nt else 0,
    kind=(camlike._record(sc) or {}).get('kind'), view=[sc.view_settings.view_transform, sc.view_settings.exposure])))
""" % str(kit()))
AFTER = root / 'after.py'
AFTER.write_text("""
import bpy, json, sys
sys.path.insert(0, %r)
import camlike
sc = bpy.context.scene
mode, out = sys.argv[sys.argv.index('--') + 1:][:2]
if mode == 'expose':
    got = camlike.expose(sc, wanted={1: 0.0, 9: 2.0}, start=1.0)
elif mode == 'held':
    got = camlike.apply(sc, sc.camera, 'security', light='night', roll=True, focus_m=0.4, fov_deg=90, protect=['camera', 'shutter', 'aperture', 'focus'])
else:
    got = camlike.apply(sc, sc.camera, 'security', light='night')
print('AFTER ' + json.dumps(dict(skipped=got.get('skipped'), say=got['say'])))
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
""" % str(kit()))


def tagged(out, tag):
    return json.loads([line for line in out.splitlines() if line.startswith(tag + ' ')][-1][len(tag) + 1:])


def state(blend_file):
    return tagged(blend(STATE, src=blend_file), 'STATE')


def after(mode, blend_file):
    out = root / ('after_' + mode) / 'scene_s1.blend'
    out.parent.mkdir()
    return tagged(blend(AFTER, mode, out, src=blend_file), 'AFTER'), out


def locked(name, module_text, kind='action', **own):
    """Lock one version of S1 under a contract that films it with this kind."""
    con = dict(shots=[dict(shots[0], camera_kind=kind, protect=['aperture'], **own)], resolution=[256, 144], fps=24, shutter=0.5)
    for d in (s.HAND, s.SET):
        write(d / 'contracts.json', con)
    m = deliver(s, name)
    m.write_text(module_text)
    record(s.S / name, kind='codex')
    d = capped_lock(s, [m], name)
    v = s.locked(name, 'S1')
    out = d / 'work/out'
    return v, lib.read_json(out / 'check/check.json'), lib.read_json(out / 'preview/build_report.json'), out


# The camera of the fixture is 5 m over the ground and looks straight down: this point is 50 degrees off its axis.
v, chk, rep, out_a = locked('S1a', MOVE, subject=[5.96, 0, 0])
assert v['valid'], logs(s.S / 'lock_S1a')
built, seen = rep['shots'][0]['camera_kind'], chk['camera_kind']
assert built.get('by') == 'contract' and built['kind'] == 'action' and not built['skipped'], built
assert built['keyed']['by'] == 'renders' and 3 <= built['keyed']['metered'] <= 9 and built['keyed']['frames'] == [1, 9], built['keyed']
assert chk['rules']['camera_kind_ok'] is True and 'camera_kind_ok' not in chk['rules_failed'] and not chk['errors'], (seen, chk['errors'])
assert seen['want'] == seen['kind'] == 'action' and seen['layer'] is True and seen['exposure_keys'] == 9, seen
assert seen['lens']['type'] == 'PANO' and seen['lens']['lens_mm'] == 16.0 and 105 < seen['lens']['hfov_deg'] < 115, seen['lens']
rule = camlike.shutter_rule('action', 'overcast', 24.0)              # the fixture has no lamp: the light is a guess, an overcast day
blur = chk['shutter']
assert blur['why'] == 'author' and blur['changed'] is False and blur['now']['on'] is True, blur
assert abs(blur['now']['shutter'] - rule['shutter']) < 1e-5 and rule['shutter'] < 0.05, (blur, rule)
assert rep['shots'][0]['shutter']['why'] == 'author' and built['shutter']['by'] == 'light' and built['shutter']['light_by'] == 'guess', built['shutter']
ndc = chk['camera_path'][0]['subject_ndc']
assert chk['rules']['subject_in_frame_ok'] is True and abs(ndc[0] - 0.9375) < 0.01 and abs(ndc[1] - 0.5) < 0.01, ndc
assert 0.5 + 5.96 / 5.0 * 16.0 / 36.0 > 1.0, 'a straight 16 mm lens would have the point outside the frame'
assert chk['rules']['lens_ok'] is True and chk['rules']['dof_ok'] is True and chk['dof']['use'] is True and chk['dof']['fstop'] > 11, chk['dof']
st_a = state(out_a / 'scene_s1.blend')
assert st_a['kind'] == 'action' and len(st_a['keys']) == 9 and st_a['nodes'] > 40 and st_a['view'][0] == 'Standard', st_a
assert st_a['shutter'][0] is True and abs(st_a['shutter'][1] - rule['shutter']) < 1e-5 and st_a['shutter'][3] == 'NONE', st_a['shutter']
assert st_a['optics'][0]['camera'][4] == 'PANO' and abs(st_a['optics'][0]['camera'][5] - 16.0) < 1e-5, st_a['optics'][0]

# ---------------------------------------------------------------- 3. the module's own camera, a wrong one, a contract shutter
v, chk, rep, out_b = locked('S1b', OWN)
assert v['valid'], logs(s.S / 'lock_S1b')
built, seen = rep['shots'][0]['camera_kind'], chk['camera_kind']
assert built.get('by') == 'shot files' and built['keyed']['by'] == 'given' and built['keyed']['metered'] == 3, built
assert chk['rules']['camera_kind_ok'] is True and seen['exposure_keys'] == 9 and abs(seen['lens']['hfov_deg'] - 120) < 0.5, seen
assert seen['exposure_stops'][0] == 0.0 and abs(seen['exposure_stops'][1] - 0.219) < 0.04, seen['exposure_stops']     # a darker picture is answered slowly
assert seen['roll']['on'] is True and seen['roll']['readout_ms'] == 16.0 and seen['shutter']['limit'] == 'short', seen
st_b = state(out_b / 'scene_s1.blend')
window = 1 / 2000.0 * 24 + 0.016 * 24                              # each line 1/2000 s in daylight, and the read-out of the frame on top
assert chk['shutter']['why'] == 'author' and abs(st_b['shutter'][1] - window) < 1e-5, (chk['shutter'], st_b['shutter'])
assert st_b['shutter'][3] == 'TOP' and abs(st_b['shutter'][4] - 0.012 / window) < 1e-4, st_b['shutter']

v, chk, rep, out_c = locked('S1c', OTHER)
assert not v['valid'], 'a different camera kind must not reach the election'
assert chk['rules']['camera_kind_ok'] is False and 'camera_kind_ok' in chk['rules_failed'], chk['rules']
assert chk['camera_kind']['kind'] == 'phone' and 'phone' in chk['camera_kind']['why'], chk['camera_kind']
assert rep['shots'][0]['camera_kind']['by'] == 'shot files'

v, chk, rep, out_d = locked('S1d', MOVE, shutter=0.25)
assert v['valid'], logs(s.S / 'lock_S1d')
blur = chk['shutter']
assert blur['why'] == 'contract' and blur['now'] == dict(on=True, shutter=0.25, position='CENTER'), blur
assert rep['shots'][0]['camera_kind']['shutter']['by'] == 'given' and chk['rules']['camera_kind_ok'] is True, rep['shots'][0]['camera_kind']

# ---------------------------------------------------------------- 4. after the lock
row = lib.read_json(out_a / 'contracts.json')['shots'][0]
prot = s.protect_of(row)
assert prot == ['camera', 'shutter', 'focus', 'aperture'], prot
fin = root / 'fin/scene_s1.blend'
blend(kit() / 'lookpass.py', json.dumps(dict(ambient=.35, exposure=.5, lens=True, dof_stops=1.0, size='wide', protect=prot)), fin, 'S1', 256, 144,
      src=out_a / 'scene_s1.blend')
look = lib.read_json(str(fin) + '.json')
assert look['optics_verified'] is True and look['optics_changed'] == {} and not look['errors'], look
skipped = look['look']['skipped']
assert any(x.startswith('lens: the shot is filmed by a small camera') for x in skipped) and any(x.startswith('dof_stops') for x in skipped), skipped
assert 'lens' not in look['look'] and 'dof' not in look['look'], look['look']
st_f = state(fin)
for k in ('optics', 'shutter', 'keys', 'nodes', 'kind'):
    assert st_f[k] == st_a[k], ('the finish changed', k, st_f[k], st_a[k])
assert abs(st_f['view'][1] - st_a['view'][1] - 0.5) < 1e-6, 'the finish adds its exposure to the view, not to the camera'
assert (fin.parent / 'check/mid.png').stat().st_size > 500

got, f_exp = after('expose', out_a / 'scene_s1.blend')
st = state(f_exp)
assert st['optics'] == st_a['optics'] and st['shutter'] == st_a['shutter'] and st['nodes'] == st_a['nodes'], 'expose() may change the keys only'
assert st['keys'] != st_a['keys'] and st['keys'][0] == [1, 1.0] and len(st['keys']) == 9, st['keys']
got, f_held = after('held', out_a / 'scene_s1.blend')
st = state(f_held)
assert len(got['skipped']) == 3 and 'Left alone' in got['say'], got
assert st['optics'] == st_a['optics'] and st['shutter'] == st_a['shutter'], 'apply() changed a protected value'
assert st['kind'] == 'security' and st['keys'] == [], st
got, f_free = after('free', out_a / 'scene_s1.blend')
st = state(f_free)
assert got['skipped'] == [] and st['optics'] != st_a['optics'] and st['shutter'] != st_a['shutter'], 'apply() without protection sets the camera'
assert abs(st['optics'][0]['camera'][5] - 15.0) < 1e-5 and st['optics'][0]['aperture'] != st_a['optics'][0]['aperture'], st['optics'][0]
print('cam_protect ok: shutter %.4f by the camera, subject at x = %.3f of the frame, exposure keys %s' % (rule['shutter'], ndc[0], st_a['keys'][::4]))
