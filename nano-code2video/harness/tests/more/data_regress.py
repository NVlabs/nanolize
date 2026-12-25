# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Negative tests for admission, replay and file playback. Run with a harness tree argument."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import numpy as np

failed = []


def check(ok, what):
    print('PASS' if ok else 'FAIL', what, flush=True)
    if not ok:
        failed.append(what)


def rejects(fn, error=ValueError):
    try:
        fn()
    except error:
        return True
    return False


def scheduler_tests():
    tree = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(tree / 'tests/core'))
    import fixture as f
    from fixture import lib, run, write
    import c2vtree
    import simlane
    import adopt
    s = f.module()
    s.CFG.update(must_cards=['motion.md', 'data.md'])
    check('data.md' not in s.scene() and 'motion.md' in s.scene(), 'mandatory cards filter while off')
    (s.SET / 'data').mkdir()
    (s.SET / 'data/channels.npz').write_bytes(b'private')
    check(not lib.files_of(s.SET), 'private folder stays private while off')
    write(run / 'config.json', dict(lib.read_json(run / 'config.json'), data=True))
    lib.C.CFG = None
    (run / 'release.sha256').unlink(missing_ok=True)
    f.pin(run)
    s = f.module()
    c = simlane.channels()
    shots = [dict(id='S1', frames=9, data=True)]
    block = dict(rate=120, channels=[dict(name='a', kind='free')])
    con = dict(fps=24, shots=shots, data=block)
    for length in ['1200', 9.5]:
        write(f.root / 'bad.json', dict(con, shots=[dict(id='S1', frames=length)]))
        check(rejects(lambda: s.norm_contracts(f.root / 'bad.json')), 'refuse frames=%r' % length)
    for b in (dict(block, no_noise=1), dict(block, program=False), dict(block, channels=[dict(name=None, kind='free')]),
              dict(block, channels=[dict(name='pose', kind='pose', to='Arm'),
                                    dict(name='x', kind='value', to='Arm', path='location', index=0)])):
        check(rejects(lambda: c.block(b, shots)), 'bad block %s' % b)
    for row in ({}, dict(a=4.0)):
        check(rejects(lambda: c.run(lambda *_: None, {}, 10, 1, lambda _, t: row if t else dict(a=[1., 2.]))),
              'refuse changed sample %r' % row)
    peak = np.zeros(561)
    peak[242] = 1
    check(c.exposure(peak, 1920, -1/24, [3], shutter=2)['steps'] > c.MAX_STEPS,
          'native peak cannot be approximated at seven motion steps')
    out = f.root / 'out'
    c.save(out / 'data', 120, dict(a=np.zeros(56)), frames=19, fps=30, t0=-1/24)
    D = c.load(out / 'data')
    check(c.verify(D, block, shots, fps=24), 'metadata matches scene clock')
    check(not D.covers(D.t0, D.end + .4/120) and rejects(lambda: D.at('a', D.end + .4/120)), 'sub-step gap at end')
    write(out / 'contracts.json', con)
    (out / 'simulate.py').write_text("import channels\nchannels.save('out/data',120,{'wrong':[1,2]})\n")
    keep = c.digests(out / 'data')
    bad = c.run_program(str(out / 'simulate.py'))
    check(not bad['ok'] and bad['deterministic'] and c.digests(out / 'data') == keep, 'rejected double run restores previous data')
    c.save(out / 'data', 120, dict(a=np.zeros(56)), frames=9, t0=-1/24)
    check(bool(s.SIM.take(out, con, {})), 'lead must mark provisional')
    c.save(out / 'data', 120, dict(a=np.zeros(56)), frames=9, t0=-1/24, provisional=True)
    (out / 'simulate.py').write_text('''import channels, json
from pathlib import Path
p = Path('out/contracts.json')
con = json.loads(p.read_text())
con['data']['channels'] = [dict(name='wrong', kind='free')]
p.write_text(json.dumps(con))
channels.save('out/data', 120, dict(wrong=[1]*56), frames=9, t0=-1/24)
''')
    check(not c.run_program(str(out / 'simulate.py'))['ok'], 'refuse rewriting the input contract')
    write(out / 'contracts.json', con)
    c.save(out / 'data', 120, dict(a=np.zeros(56)), frames=9, t0=-1/24, provisional=True)
    note = {}
    assert not s.SIM.take(out, con, note)
    for dst in (s.HAND, s.SET):
        write(dst / 'contracts.json', con)
    shutil.copytree(s.HAND, s.SET, dirs_exist_ok=True)
    for name, driver, cfg in [('continued', 'sched.py', dict(adopt=str(run))),
                              ('child', 'sched.py', dict(data=True, shared=[])),
                              ('film', 'film.py', dict(scene_cfg=dict(data=True), scene_runs=['child'], film_text='A'))]:
        subprocess.run([sys.executable, tree / 'pool' / 'mkrun.py', f.root, name, '--hold', '--no-auth', '--hi', '1', '--med', '0',
                        '--script', driver, '--config', json.dumps(cfg)], check=True)
        if name == 'film':
            # An unguarded film would start the showrunner. Test the preflight without dispatching any tasks.
            program = '''import sys, runpy
from pathlib import Path
sys.argv = sys.argv[1:]
sys.path.insert(0, str(Path(sys.argv[0]).parent))
g = runpy.run_path(sys.argv[0])['main']
def stop(*args, **kw):
    raise SystemExit(42)
g.__globals__['lib'].stage = stop
sys.exit(g())
'''
            args = [sys.executable, '-c', program, c2vtree.find(driver, tree), f.root / name]
        else:
            args = [sys.executable, c2vtree.find(driver, tree), f.root / name]
        res = subprocess.run(args, capture_output=True, timeout=30)
        flag = f.root / name / 'failed.flag'
        check(res.returncode == 1 and flag.exists() and 'data' in flag.read_text() and not list((f.root / name / 'tasks').glob('*.json')),
              'visible startup refusal for ' + name)
    check(rejects(lambda: adopt.config_for(run), adopt.Problem), 'refuse continuation before creating it')
    pin = c.pinmap(s.HAND)
    choice = dict(chosen='provisional', provisional=True, candidates=[], lead=dict(reproduced=True), pin=pin)
    if 'motion' in note['data']:
        choice['motion'] = note['data']['motion']
    shutil.copytree(s.HAND, run / 'data/chosen')
    write(run / 'data/choice.json', choice)
    s.SIM.choose()
    s.SIM.choose()
    check(sum(e['ev'] == 'data' for e in lib.records.read(run)) == 1 and 'NO USABLE SIMULATION' in (run / 'sched.log').read_text(),
          'one fallback event on replay of committed choice')
    write(run / 'stage/2-build.json', dict(data=choice))
    write(s.SET / 'contracts.json', dict(con, shots=[dict(id='S1', frames=9)]))
    check(rejects(lambda: s.SIM.hold('3-look'), s.Refused), 'contract change triggers hold')
    write(s.SET / 'contracts.json', con)
    (s.SET / 'data/events.jsonl').write_bytes(b'x')
    check(rejects(lambda: s.reset_set('3-look'), s.Refused) and not (run / 'stage/.3-look.input').exists(),
          'corrupt snapshot not committed')
    (s.SET / 'data/events.jsonl').write_bytes(b'')
    s.reset_set('3-look')
    check(c.pinmap(s.SET) == pin, 'repair survives resume')
    (s.SET / 'data/events.jsonl').write_bytes(b'')
    assert c.pinmap(s.SET) == pin
    s.SIM.gate([], {})
    (s.HAND / 'data/events.jsonl').write_bytes(b'x')
    check(rejects(lambda: s.SIM.gate([], {}), s.Refused), 'farm checks hand')
    (s.HAND / 'data/events.jsonl').write_bytes(b'')
    write(s.HAND / 'contracts.json', dict(shots=shots))
    check(rejects(lambda: s.SIM.gate([], {}), s.Refused), 'missing block cannot disable gate')
    write(s.HAND / 'contracts.json', con)
    s.CFG['data'] = False
    check(rejects(lambda: s.SIM.gate([], {}), lib.QuestionChanged), 'switch off after stage 2')
    s.CFG['data'] = True
    write(run / 'tasks/simrun_a.json', dict(question='answered'))
    s.wait = lambda _: None
    s.SIM.lead = s.S / 'simrun_lead'
    s.SIM.verdict = lambda *a, **kw: dict(ok=False, why='missing')
    s.SIM.keep = lambda *a: {}
    check(rejects(s.SIM.decide, lib.QuestionChanged), 'missing input of answered simrun')
    output = f.blend(Path(__file__).resolve(), tree / 'kit', 'blender_test')
    print(output)
    check('playback tests passed' in output, 'Blender playback')


def playback():
    sys.path.insert(0, sys.argv[-2])
    import bpy
    import channels as c
    tmp = tempfile.TemporaryDirectory()
    folder = Path(tmp.name) / 'data'
    v = np.zeros(281)
    v[63] = 1
    def new(channel, x, shutter=.5, flags=True, prepare=None):
        nonlocal ob, con
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = 'CYCLES'
        sc.render.use_motion_blur = True
        sc.render.motion_blur_shutter = shutter
        sc.render.fps = 24
        bpy.ops.mesh.primitive_cube_add()
        ob = bpy.context.object
        if prepare:
            prepare()
        shots = [dict(id='S1', frames=12)]
        if flags:
            shots[0]['data'] = True
        con = dict(fps=24, shots=shots, data=dict(rate=480, channels=[dict(name='a', to=ob.name, **channel)]))
        if flags:
            con['data']['program'] = 'simulate.py'
        c.save(folder, 480, dict(a=x), frames=12, t0=-1/24)
        first = c.bind_shot(con, 'S1', folder)
        final = c.bind_shot(con, 'S1', folder, first)
        assert not final['errors'] and not final['waiting'], final
        return final
    def rule(key='data_match_ok'):
        rules = {}
        rep = c.lock(con, 'S1', folder, rules)
        print(rep['why'])
        return rules[key]
    ob = con = None
    loc = dict(kind='value', path='location', index=0)
    check(new(loc, v, flags=False)['led'] and rule(), 'default program and flags on raw preview')
    new(loc, v * 0)
    assert rule()
    ob.driver_add('location', 0).driver.expression = '10 if frame==3 else 0'
    check(not rule(), 'driver between spots')
    new(loc, v * 0)
    c._find(ob, 'location', 0).keyframe_points.insert(3.025, 10)
    check(not rule(), 'extra knot between step times')
    new(loc, v * 0, shutter=2)
    c._find(ob, 'location', 0).keyframe_points[5].co.y += 10
    check(not rule(), 'first wide exposure')
    new(loc, np.arange(len(v))*4.)
    c._find(ob, 'location', 0).keyframe_points[60].co.y += .09
    check(not rule(), 'long span cannot hide a 9 cm edit')
    new(dict(kind='pose'), np.zeros((len(v), 6)))
    ob.rotation_mode = 'ZYX'
    check(not rule(), 'XYZ pose order')
    new(dict(kind='value', path='rotation_euler', index=0), v)
    ob.rotation_mode = 'QUATERNION'
    check(not rule(), 'inactive Euler property')
    new(loc, v * 0)
    ob.delta_location.x = 1
    check(not rule(), 'delta offset')
    def sparse():
        for f in (1, 12):
            ob.keyframe_insert('location', index=0, frame=f)
    new(dict(loc, index=1), v, prepare=sparse)
    check(rule('data_sampling_ok'), 'fast Y independent of sparse X')
    def shape():
        ob.shape_key_add(name='Basis')
        ob.shape_key_add(name='open').data[0].co.x += 3
        ob.cycles.use_deform_motion = False
    new(dict(kind='value', path='data.shape_keys.key_blocks["open"].value'), v, prepare=shape)
    check(not rule('data_sampling_ok'), 'deformation blur disabled')
    new(loc, np.arange(len(v)) / 480)
    ob.cycles.use_motion_blur = False
    check(not rule('data_sampling_ok'), 'object blur disabled')
    new(dict(kind='value', path='rotation_euler', index=2), (np.arange(281)/20 - 1)*8*np.pi)
    check(ob.cycles.motion_steps > 1 and rule('data_sampling_ok'), 'angular speed on a linear Euler curve')
    ob.cycles.motion_steps = 1
    check(not rule('data_sampling_ok'), 'reject two rotations per shutter at one step')
    got = c.bake(ob, 'location', np.arange(281) / 480, 480, index=0, first_frame=.01, every=20)
    keys = c._key_frames(ob, 'location')
    check(sum((keys >= 2.75) & (keys <= 3.25)) >= 3, 'offset thinning keeps three shutter keys')
    if not failed:
        print('playback tests passed')


if sys.argv[-1] == 'blender_test':
    playback()
else:
    scheduler_tests()
    assert not failed, failed
    print('data_regress ok')
