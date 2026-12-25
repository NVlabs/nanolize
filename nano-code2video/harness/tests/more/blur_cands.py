# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The failure of one candidate removes that candidate, not the scene. Whole scenes on a CPU with stand-in sessions
(_scene.py through _blur_scene.py); no model, no Blender, no GPU.

1. The trial set of round 2 that shows version a of the hero loses the view of one shot: the scene ends as usual.
   The versions both trials carry are judged on the other trial and accepted; version a of the hero is not usable,
   version b is taken as the only one; the stage record names the lost trial.
2. Both trial sets are lost: no round-2 version is used, round one stays for every package, the scene ends as usual.
3. The selected set fails once: it is built a second time and the scene ends as usual.
4. The selected set fails twice: the scene stops and waits (exit 2, blocked.json), it does not fail.
5. drop_layers: passes that won and whose set cannot be verified are taken out of the set and of the live folder.
6. Locks whose stills are without the motion blur their files carry: the judges of those stills are told so, and
   the finish stage compares its finishes with a frame of the file rendered like a finish, not with the lock's
   stills. Without such locks (the scenes above) no judge is told anything and no such frame is rendered.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='blur_cands-'))


def scene(name, lose, blur=False):
    run = root / name
    env = dict(os.environ, LOSE=lose)
    for k in ('CASE', 'KILL', 'BLUR'):
        env.pop(k, None)
    if blur:
        env['BLUR'] = '1'
    p = subprocess.run([sys.executable, '-Bu', str(here / '_blur_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    return run, p.returncode, p.stdout


def read(p):
    return json.loads(Path(p).read_text())


# 1. one trial lost
run, rc, out = scene('one', 'r2set')
assert rc == 0, out[-3000:]
sh = read(run / 'stage/4-shots.json')
assert sh['trials_lost'] == ['r2set'], sh.get('trials_lost')
assert sh['accepted'] == dict(AA='r2_aa', BB='r2_bb_b', CC='r2_cc'), sh['accepted']
r2 = sh['round2']
assert r2['BB']['a']['usable'] is False and 'no complete report' in r2['BB']['a']['why'], r2['BB']
assert r2['BB']['b']['usable'] is True and r2['AA']['only']['usable'] is True and r2['CC']['only']['usable'] is True, r2
assert sh['hero']['winner'] == 'b' and sh['hero']['outcome'] == 'only_version', sh['hero']
assert not (run / 'failed.flag').exists() and (run / 'stage/7-film.json').exists()
SAID = 'rendered without motion blur'
assert not list((run / 'tasks').glob('lk_*_asis.json')) and 'asis' not in read(run / 'stage/5b-look.json')['look']['S1']
judges = [p for p in (run / 's').glob('*/PROMPT.md') if (p.parent / 'inputs/ROLE').read_text().split()[:1] == ['judge']]
assert len(judges) > 20 and not [p for p in judges if SAID in p.read_text()], 'a judge was told about motion blur that no file has'
print('one trial lost: the scene ends, the hero takes version b, the other packages are judged on the other trial')

# 2. both trials lost
run, rc, out = scene('both', 'r2set r2setb')
assert rc == 0, out[-3000:]
sh = read(run / 'stage/4-shots.json')
assert sh['trials_lost'] == ['r2set', 'r2setb'] and sh['accepted'] == {}, (sh.get('trials_lost'), sh['accepted'])
assert all(not v['usable'] for pid in sh['round2'].values() for v in pid.values()), sh['round2']
assert sh['hero']['winner'] is None and sh['hero']['outcome'] == 'no_version', sh['hero']
assert (run / 'stage/7-film.json').exists()
print('both trials lost: round one stays for every package and the scene ends')

# 3. the selected set fails once
run, rc, out = scene('again', 'r2selected')
assert rc == 0, out[-3000:]
assert (run / 'tasks/r2selected_again.json').exists() and (run / 'stage/7-film.json').exists()
assert 'could not be verified' in (run / 'sched.log').read_text() if (run / 'sched.log').exists() else True
print('the selected set failed once: built again, the scene ends')

# 4. the selected set fails twice
run, rc, out = scene('twice', 'r2selected r2selected_again')
assert rc == 2, (rc, out[-3000:])
mark = read(run / 'blocked.json')
assert mark['stage'] == '4-shots' and 'could not verify the selected set r2selected' in mark['reason'], mark
assert any('build.log' in w for w in mark['resume']) and any('redo.py' in w for w in mark['resume']), mark['resume']
assert not (run / 'failed.flag').exists() and not (run / 'stage/4-shots.json').exists()
print('the selected set failed twice: the scene waits with', mark['reason'])

# 5. passes that cannot be verified are taken out
sys.path.insert(0, str(tree / 'tests/core'))
sys.argv = [sys.argv[0], str(tree)]
import fixture  # noqa: E402

s = fixture.module()
s.LIVE2.mkdir(exist_ok=True)
for d in (s.SET, s.LIVE2):
    for n in ('surface.py', 'surface_help.py', 'motion.py', 'region_box.py'):
        (d / n).write_text('def apply(): pass\n')
(s.SET / 'LAYERS.md').write_text('notes\n')
table = dict(surface=dict(winner='sf1'), motion=dict(winner=None))
s.drop_layers(table, 'could not verify the selected set r2layered (built twice)')
assert table['surface'] == dict(winner=None, dropped='sf1', why_dropped='could not verify the selected set r2layered (built twice)'), table
assert table['motion'] == dict(winner=None)
for d in (s.SET, s.LIVE2):
    assert sorted(p.name for p in d.glob('*.py') if p.name != 'build.py') == ['motion.py', 'region_box.py'], sorted(p.name for p in d.iterdir())
assert not (s.SET / 'LAYERS.md').exists() and (fixture.run / 'rejected_LAYERS.md').exists()
assert sorted(p.name for p in fixture.run.glob('rejected_layer_*')) == ['rejected_layer_live_surface.py', 'rejected_layer_live_surface_help.py',
                                                                      'rejected_layer_surface.py', 'rejected_layer_surface_help.py']

# 6. stills without the blur of the file
run, rc, out = scene('stills', '', blur=True)
assert rc == 0, out[-3000:]
told = 'The pictures are rendered without motion blur; the film will have it.'
for pattern in ('pj*_S1_*', 'mj*_S1_*', 'ck_S1?', 'fj_S1_*'):
    prompts = [p.read_text() for p in (run / 's').glob(pattern + '/PROMPT.md')]
    assert prompts and all(told in t for t in prompts), (pattern, len(prompts))
assert not [p for p in (run / 's').glob('lv_*/PROMPT.md') if SAID in p.read_text()], 'the finish vote shows frames with their blur'
look = read(run / 'stage/5b-look.json')['look']
for sid in ('S1', 'S2'):
    assert look[sid]['asis'] == dict(task='lk_%s_asis' % sid, ok=True, mid_frame_s=1), look[sid]
    assert sorted(look[sid]['finishes']) == ['dim'] and look[sid]['finishes']['dim']['usable'], look[sid]
    lockdir = Path(read(run / 'stage/5-fix.json')['shots'][sid]['dir'])
    for name in ('mid_small.jpg', 'crop_c.png'):
        seat = run / 's' / ('lv_%s_dim_%d_0' % (sid, 0 if name.endswith('jpg') else 1)) / 'inputs'
        shown = {(seat / (side + Path(name).suffix)).read_bytes() for side in ('LEFT', 'RIGHT')}
        assert shown == {(run / 's' / ('lk_%s_%s' % (sid, v)) / 'work/out/check' / name).read_bytes() for v in ('asis', 'dim')}, (sid, name)
        assert (lockdir / 'check' / name).read_bytes() not in shown, 'a finish was compared with a still of the lock'
assert (run / 'stage/7-film.json').exists()
print('stills without the blur of the file: the judges are told, the finish is compared with a frame of the file as it is')
print('blur_cands ok')
