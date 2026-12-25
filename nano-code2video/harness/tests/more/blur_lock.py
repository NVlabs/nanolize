# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The motion blur of a shot is decided at the lock, and the number of children of a set preview is a setting.
Real Blender on a CPU (the fixture of tests/core), no model, no GPU.

1. What the scheduler hands on: `shutter` and `preview_children` of the config reach contracts.json (0.5 and nothing
   by default; `shutter: 0` writes nothing at all), a shot keeps its own `shutter`, a wrong value stops at once.
2. The lock, on a shot in which a box crosses the frame:
   default    the file leaves motion blur off: the lock switches it on at 0.5, centred; the build report, the lock
              report and the saved file say so, the time test ran with it, the evidence is admitted
   author     the shot module switched it on with its own values: they stay, to the last digit
   contract   `"shutter": X` in the shot's entry holds whatever the author set: 0.25 where the author set none and
              where the author set 0.3 (the record keeps the author's values under `before`); 0 switches an
              author's off and leaves a file without motion blur as authored
   none       no rule (config `shutter: 0`): the file is left as authored and nothing is written into it
   The stills: every proof of a lock is rendered without motion blur and the record says so (`proofs`: off where
   the file has it, as_file where it has none); the proof of the blurred shot equals the proof of the same shot
   without, while the frame of the saved file as the farm renders it (the finish's own render) is blurred, and by
   more at the longer shutter. The stills of build.py are without it too.
   A second decision on a locked file returns the first; under another contract it starts again from the file as
   authored, so the rule's own blur is never taken for the author's.
3. The finish after the lock leaves the shutter alone.
4. A lock report that contradicts the contract is not admitted.
5. A set preview reads `preview_children` from the contract; `--children` wins; a wrong number stops the build.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

s = module()

# ---------------------------------------------------------------- 1. what the scheduler hands on
assert s.build_keys() == {'shutter': 0.5}, s.build_keys()
s.CFG.update(shutter=0, preview_children=2)
assert s.build_keys() == {'preview_children': 2}
s.CFG.update(shutter=0.25, preview_children=4)
assert s.build_keys() == {'shutter': 0.25}
for bad in (dict(shutter=True), dict(shutter=3), dict(shutter='0.5'), dict(preview_children=0), dict(preview_children=2.5),
            dict(preview_children=True)):
    keep = dict(s.CFG)
    s.CFG.update(bad)
    try:
        s.build_keys()
    except ValueError:
        pass
    else:
        raise AssertionError('accepted %r' % bad)
    s.CFG.clear()
    s.CFG.update(keep)
s.CFG.pop('shutter')
s.CFG.pop('preview_children')
lead = root / 'lead'
lead.mkdir()
(lead / 'base.py').write_text('def build_base(): pass\n')
write(lead / 'contracts.json', dict(shots=[dict(id='S1', size='wide', shutter=0), dict(id='S2', size='medium', shutter=0.25),
                                           dict(id='S3', size='close', shutter=True), dict(id='S4', shutter=7), dict(id='S5')]))
s.CFG['max_shots'] = 5
con = s.norm_contracts(lead / 'contracts.json')
assert [x.get('shutter') for x in con['shots']] == [0.0, 0.25, None, None, None], con['shots']
assert 'shutter' not in con and 'preview_children' not in con
assert s.hand_over(lead, {}, need_regions=False) is None
handed = lib.read_json(s.HAND / 'contracts.json')
assert handed['shutter'] == 0.5 and 'preview_children' not in handed, handed
s.CFG.update(shutter=0)
assert s.hand_over(lead, {}, need_regions=False) is None
assert json.dumps(lib.read_json(s.HAND / 'contracts.json'), sort_keys=True) == json.dumps(dict(con, hero=None), sort_keys=True), \
    'shutter 0 must hand on the contract as before'
s.CFG.pop('shutter')
s.CFG['max_shots'] = 3
# What a judge of the lock's stills is told, from the records of the two locks.
on, off = dict(check=dict(shutter=dict(proofs='off'))), dict(check=dict(shutter=dict(proofs='as_file')))
assert s.blur_note(on, on) == ' The pictures are rendered without motion blur; the film will have it.'
assert s.blur_note(on, off).endswith('in the film LEFT will have it and RIGHT will not.')
assert s.blur_note(off, on).endswith('in the film RIGHT will have it and LEFT will not.')
assert s.blur_note(off, off) == '' and s.blur_note(dict(check=None), dict()) == ''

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
OWN = MOVE + """    sc = bpy.context.scene
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.3
    sc.render.motion_blur_position = 'START'
"""
STATE = root / 'state.py'
STATE.write_text("""
import bpy, json
sc = bpy.context.scene
print('STATE ' + json.dumps([bool(sc.render.use_motion_blur), round(sc.render.motion_blur_shutter, 4), sc.render.motion_blur_position,
                             'c2v_shutter' in sc.keys()]))
""")


def state(blend_file):
    out = blend(STATE, src=blend_file)
    return json.loads([line for line in out.splitlines() if line.startswith('STATE ')][-1][6:])


def locked(name, module_text, top=None, own=None):
    """Lock one version of S1 under a contract with this default and this shutter of the shot."""
    con = dict(shots=[dict(shots[0], **({} if own is None else {'shutter': own}))], resolution=[256, 144], fps=24, **({} if top is None else {'shutter': top}))
    for d in (s.HAND, s.SET):
        write(d / 'contracts.json', con)
    m = deliver(s, name)
    m.write_text(module_text)
    record(s.S / name, kind='codex')
    d = capped_lock(s, [m], name)
    v = s.locked(name, 'S1')
    out = d / 'work/out'
    return v, lib.read_json(out / 'check/check.json'), lib.read_json(out / 'preview/build_report.json'), out


def pixels(p):
    return subprocess.check_output([ff, '-v', 'error', '-i', str(p), '-f', 'rawvideo', '-pix_fmt', 'gray', '-threads', '1', '-'])


def differ(a, b):
    """Mean difference of two pictures, in levels of 255."""
    x, y = pixels(a), pixels(b)
    assert len(x) == len(y) and x
    return sum(abs(p - q) for p, q in zip(x, y)) / len(x)


v, chk, rep, out_default = locked('S1a', MOVE, top=0.5)
blur = chk['shutter']
assert v['valid'], logs(s.S / 'lock_S1a')
assert blur['why'] == 'default' and blur['want'] == 0.5 and blur['changed'] is True, blur
assert blur['before']['on'] is False and blur['now'] == dict(on=True, shutter=0.5, position='CENTER'), blur
assert blur.get('again') is True, 'the lock should find the decision of the build in the file'
assert blur['proofs'] == 'off' and chk['timing']['motion_blur'] is True, (blur, chk['timing'])
# the stills are sharp, so the lock timed the frame once more as the file is saved (no file of it, no rule about it)
assert chk['farm_frame']['by'] == 'frame' and chk['farm_frame']['seconds'] > 0 and not chk['errors'], chk.get('farm_frame')
assert rep['shots'][0]['shutter']['why'] == 'default' and rep['shots'][0]['shutter']['changed'] is True, rep['shots']
assert state(out_default / 'scene_s1.blend') == [True, 0.5, 'CENTER', True]
assert blur['notes']['objects_off'] == 0 and blur['notes']['camera_off'] is False, blur['notes']

v, chk, rep, out_author = locked('S1b', OWN, top=0.5)
blur = chk['shutter']
assert v['valid'] and blur['why'] == 'author' and blur['changed'] is False and blur['proofs'] == 'off', blur
assert abs(blur['now']['shutter'] - 0.3) < 1e-5 and blur['now']['position'] == 'START', blur
st = state(out_author / 'scene_s1.blend')
assert st[0] is True and abs(st[1] - 0.3) < 1e-4 and st[2:] == ['START', False], st

v, chk, rep, out_forced = locked('S1c', OWN, top=0.5, own=0)     # the contract names none: the author's is switched off
blur = chk['shutter']
assert v['valid'] and blur['why'] == 'contract' and blur['want'] == 0 and blur['changed'] is True and blur['proofs'] == 'as_file', blur
assert blur['before']['on'] is True and abs(blur['before']['shutter'] - 0.3) < 1e-5 and blur['before']['position'] == 'START', blur
assert blur['now']['on'] is False and chk['timing']['motion_blur'] is False, (blur, chk['timing'])
assert state(out_forced / 'scene_s1.blend')[0] is False

v, chk, rep, out_over = locked('S1g', OWN, top=0.5, own=0.25)    # the contract names a shutter: it replaces the author's
blur = chk['shutter']
assert v['valid'] and blur['why'] == 'contract' and blur['changed'] is True and blur['now'] == dict(on=True, shutter=0.25, position='CENTER'), blur
assert blur['before']['on'] is True and abs(blur['before']['shutter'] - 0.3) < 1e-5 and blur['before']['position'] == 'START', blur
assert state(out_over / 'scene_s1.blend') == [True, 0.25, 'CENTER', True]

v, chk, rep, out_off = locked('S1f', MOVE, top=0.5, own=0)
blur = chk['shutter']
assert v['valid'] and blur['why'] == 'contract' and blur['want'] == 0 and blur['changed'] is False and blur['now']['on'] is False, blur
assert state(out_off / 'scene_s1.blend') == [False, 0.5, 'CENTER', False], 'a shot whose contract says none must stay as authored'

v, chk, rep, out_quarter = locked('S1d', MOVE, top=0.5, own=0.25)
blur = chk['shutter']
assert v['valid'] and blur['why'] == 'contract' and blur['now'] == dict(on=True, shutter=0.25, position='CENTER'), blur

v, chk, rep, out_none = locked('S1e', MOVE)
blur = chk['shutter']
assert v['valid'] and blur['why'] == 'none' and blur['changed'] is False and blur['now']['on'] is False and blur['proofs'] == 'as_file', blur
assert rep['shots'][0]['shutter']['why'] == 'none' and chk['timing']['motion_blur'] is False
assert chk['farm_frame'] == dict(seconds=chk['mid_frame_s'], by='still'), chk.get('farm_frame')     # no blur: the still is the farm's frame
assert state(out_none / 'scene_s1.blend') == [False, 0.5, 'CENTER', False], 'a file without a rule must stay as authored'

# The stills of every lock are without motion blur: the proof of the blurred shot is the proof of the shot without.
mid = 'check/proof_f005.png'
for name, out in (('default', out_default), ('author', out_author), ('contract 0.25', out_quarter), ('contract 0', out_off)):
    for pic in (mid, 'check/proof_f001.png', 'check/small_f004.png', 'check/crop_c.png'):
        assert differ(out / pic, out_none / pic) < 0.05, ('a blurred still in the lock of', name, pic, differ(out / pic, out_none / pic))


# The frame as the farm renders it: the finish script on the locked file, with a finish that changes nothing.
def farm_frame(out, tag):
    fin = root / ('asis_' + tag) / 'scene_s1.blend'
    blend(kit() / 'lookpass.py', json.dumps(dict(size='wide', protect=['camera', 'shutter', 'focus'])), fin, 'S1', 256, 144,
          src=out / 'scene_s1.blend')
    rep = lib.read_json(str(fin) + '.json')
    assert rep['optics_verified'] is True and rep['optics_changed'] == {} and not rep['errors'], rep
    return fin.parent / 'check/mid.png'


d_half, d_quarter = differ(farm_frame(out_default, 'half'), out_default / mid), differ(farm_frame(out_quarter, 'quarter'), out_quarter / mid)
assert d_half > 0.5 and d_half > d_quarter > 0.1, (d_half, d_quarter)
assert differ(farm_frame(out_none, 'none'), out_none / mid) < 0.05, 'a file without motion blur: the still is the frame'


# build.py's own stills of the shot: the scene has the blur (the report says so), the picture has not.
def preview(name, top):
    con = dict(shots=[shots[0]], resolution=[256, 144], fps=24, **({} if top is None else {'shutter': top}))
    for d in (s.HAND, s.SET):
        write(d / 'contracts.json', con)
    m = deliver(s, name)
    m.write_text(MOVE)
    d = s.code_task('pv_' + name, s.files_of(s.SET) + [(m, 'out/' + m.name)],
                    'cd ~/work && blender -b --factory-startup -t 2 --python-exit-code 1 -P out/build.py -- --shot S1 --preview --width 256 '
                    '--samples 64 > out/build.log 2>&1')
    out = execute(d)
    return out, lib.read_json(out / 'preview/build_report.json')['shots'][0]['shutter']


pv_blur, rec_blur = preview('S1p', 0.5)
pv_none, rec_none = preview('S1q', None)
assert rec_blur['why'] == 'default' and rec_blur['now']['on'] is True and rec_none['why'] == 'none' and rec_none['now']['on'] is False
for f in (1, 5, 9):
    assert differ(pv_blur / ('preview/S1_f%03d.png' % f), pv_none / ('preview/S1_f%03d.png' % f)) < 0.05, 'a blurred still of build.py'

# A second decision on the locked file.
AGAIN = root / 'again.py'
AGAIN.write_text("""
import bpy, json, sys
sys.path.insert(0, %r)
import shutter
print('DECIDE ' + json.dumps(shutter.decide(bpy.context.scene, json.loads(sys.argv[sys.argv.index('--') + 1]), 'S1')))
""" % str(kit()))


def again(blend_file, con):
    out = blend(AGAIN, json.dumps(con), src=blend_file)
    return json.loads([line for line in out.splitlines() if line.startswith('DECIDE ')][-1][7:])


one = dict(shots[0])
got = again(out_default / 'scene_s1.blend', dict(shots=[one], shutter=0.5))
assert got.get('again') is True and got['why'] == 'default' and got['before']['on'] is False and got['now']['on'] is True, got
got = again(out_default / 'scene_s1.blend', dict(shots=[one]))
assert 'again' not in got and got['why'] == 'none' and got['changed'] is False and got['now'] == dict(on=False, shutter=0.5, position='CENTER'), got
got = again(out_default / 'scene_s1.blend', dict(shots=[dict(one, shutter=1.0)], shutter=0.5))
assert got['why'] == 'contract' and got['before']['on'] is False and got['now'] == dict(on=True, shutter=1.0, position='CENTER'), got
got = again(out_author / 'scene_s1.blend', dict(shots=[one], shutter=0.5))
assert got['why'] == 'author' and got['changed'] is False and abs(got['now']['shutter'] - 0.3) < 1e-5, got
got = again(out_author / 'scene_s1.blend', dict(shots=[dict(one, shutter=1.0)], shutter=0.5))
assert got['why'] == 'contract' and got['changed'] is True and got['now'] == dict(on=True, shutter=1.0, position='CENTER'), got
assert got['before']['on'] is True and abs(got['before']['shutter'] - 0.3) < 1e-5 and got['before']['position'] == 'START', got
got = again(out_forced / 'scene_s1.blend', dict(shots=[one], shutter=0.5))      # the contract no longer names none: the author's is back
assert got['why'] == 'author' and got['changed'] is False and got['now']['on'] is True and abs(got['now']['shutter'] - 0.3) < 1e-5, got

# ---------------------------------------------------------------- 3. the finish leaves it alone
fin = root / 'fin/scene_s1.blend'
blend(kit() / 'lookpass.py', json.dumps(dict(ambient=.35, lens=True, protect=['camera', 'shutter', 'focus'])), fin, 'S1', 256, 144,
      src=out_default / 'scene_s1.blend')
look = lib.read_json(str(fin) + '.json')
assert look['optics_verified'] is True and look['optics_changed'] == {} and not look['errors'], look
assert any('shutter' in x for x in look['look']['skipped']), look['look']
assert state(fin) == [True, 0.5, 'CENTER', True]

# ---------------------------------------------------------------- 4. a report that contradicts the contract
def tampered(src, change, contract=None, whole=None):
    d = root / ('tamper%d' % len(list(root.glob('tamper*'))))
    shutil.copytree(src, d)
    chk = lib.read_json(d / 'check/check.json')
    change(chk['shutter'])
    if whole:
        whole(chk)
    write(d / 'check/check.json', chk)
    if contract:
        con = lib.read_json(d / 'contracts.json')
        contract(con)
        write(d / 'contracts.json', con)
    try:
        s.evidence.lock(d, 'S1', 9, 256, 144, True)
    except ValueError as exc:
        return str(exc)
    return None


assert tampered(out_default, lambda b: None) is None, 'an untouched copy must pass'
assert 'default motion blur' in tampered(out_default, lambda b: b['now'].update(on=False))
assert 'default motion blur' in tampered(out_none, lambda b: None, lambda c: c.update(shutter=0.5))
assert 'differs from the contract' in tampered(out_quarter, lambda b: b['now'].update(shutter=0.5))
assert 'differs from the contract' in tampered(out_default, lambda b: None, lambda c: c['shots'][0].update(shutter=0))
assert 'without a rule' in tampered(out_none, lambda b: b.update(changed=True))
assert "author's shutter" in tampered(out_none, lambda b: b.update(why='author'))
assert "author's shutter" in tampered(out_author, lambda b: b.update(changed=True))
assert tampered(out_author, lambda b: None) is None and tampered(out_forced, lambda b: None) is None and tampered(out_over, lambda b: None) is None
assert 'differs from the contract' in tampered(out_author, lambda b: None, lambda c: c['shots'][0].update(shutter=0.25)), \
    'the contract comes before the author'
assert 'invalid shutter report' in tampered(out_none, lambda b: b.update(why='because'))
assert 'proofs and file disagree' in tampered(out_default, lambda b: b.update(proofs='as_file'))
assert 'proofs and file disagree' in tampered(out_none, lambda b: b.pop('proofs'))
assert 'time test' in tampered(out_default, lambda b: None, whole=lambda k: k['timing'].update(motion_blur=False))

# ---------------------------------------------------------------- 5. the children of a set preview
shots = scene(s, True)
for d in (s.HAND, s.SET):
    c = lib.read_json(d / 'contracts.json')
    c['preview_children'] = 1
    write(d / 'contracts.json', c)
d = s.set_task('one')
execute(d)
assert s.set_report(d)['rep'], logs(d)
c['preview_children'] = 0
write(s.SET / 'contracts.json', c)
d = s.set_task('zero')
execute(d, ok=False)
assert 'preview children' in logs(d), logs(d)
real = s.code_task
s.code_task = lambda n, files, cmd, **kw: real(n, files, cmd.replace('--preview', '--preview --children 2'), **kw)
d = s.set_task('flag')
s.code_task = real
execute(d)
assert s.set_report(d)['rep'], logs(d)
print('blur_lock ok: the frame of the farm against the still of the lock, mean difference: shutter 0.5 %.2f, 0.25 %.2f' % (d_half, d_quarter))
