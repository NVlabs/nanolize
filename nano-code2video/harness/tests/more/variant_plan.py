# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""variant.py without a render: what a request means for a finished run, what is refused, the folder it makes, the
job it would submit, what is left to do, and the film and the side by side from frames that are already there.

A run is made up from the scheduler's own lock tasks (not carried out: a small file stands where each shot's file
would be): S1 locked, S2 locked and finished by a look pass, so that a setting has to repeat two steps for S2.

1. The run is read: frames in film order, the protection list of each shot, the names its contract calls targets.
2. A view: one task per shot from the film's file, the targets as accent, every frame; --frames and --shots pick
   frames by their place in the film; --res another size of the same shape. Refused: a size of another shape, a shot
   or a frame the film does not have, a name that is no name, a view together with a setting, nothing asked.
3. A setting: the lock's own command with --set added and nothing else changed, the look pass repeated on its
   result, the comparison with the film's file with the shot's protection list at the end (at another size the
   comparison is told to save the file at that size). Refused: a setting or value the contract does not have, a
   scene without settings.
4. A scene with data: a setting that does not change the data builds on the film's bytes and has the data program
   run beside them for the comparison; one that says `data: true` runs the program in the task's copy first.
5. The folder: nothing but RUN/variants/NAME is written; the pin holds; asked again the same it is left alone, asked
   otherwise under the same name it is refused; --beside is added to what is there (the film must be cut for it).
   The look the film got after its farm (config film_look) is the variant's too, as keys of its own config, once
   the film has it; --look none leaves it out; a film that gets another look is another film (`stale`).
6. The job: the resources of a kind of node, the install, the folder; an unknown kind is refused.
7. What is left: after a preemption the queue is found and nothing is added to it; frames with a receipt are not
   asked for again; files that changed stop the farm. A scene whose config changed is another scene: `stale`.
8. The film and the three layouts of the side by side from frames that are there: frames in film order, the film's
   sound cut to them, each file read back; in halves and wipe each side shows the picture it should; another width
   is another file. What is recorded is `done` while the scene's sound is the sound the film was cut from.
9. The config key `variants`: every entry on its own, a wrong one said and left out, the folders handed to the pool."""
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403
import c2vtree  # noqa: E402,F401
import numpy as np  # noqa: E402
import master  # noqa: E402
import variant  # noqa: E402
import siteconf  # noqa: E402

V = variant
SETTINGS = {'weather': {'default': 'rain', 'values': ['rain', 'dry'], 'what': 'rain or none'}, 'night': {'default': False, 'data': True}}
s = module()
scene(s, two=True)
con = json.loads((s.HAND / 'contracts.json').read_text())
con['shots'][0]['targets'] = [dict(part='BOX_test', mode='direct'), dict(box=[0, 0, 1, 1])]
con['shots'][1]['protect'] = ['aperture']
con['settings'] = SETTINGS
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)
W, H = 256, 144


def refused(fn, word):
    try:
        fn()
    except V.Refuse as e:
        assert word in str(e), (word, str(e))
        return
    raise AssertionError('not refused: ' + word)


def carried_out(d, name, body=b'blend'):
    """Stand where a task's result would be: a generation with a file of that name."""
    shutil.copytree(d / 'inputs', d / 'gen')
    (d / 'work').unlink()
    (d / 'work').symlink_to('gen')
    (d / 'gen' / 'out' / name).write_bytes(body * 300)
    return d / 'work' / 'out' / name


def group(sid, blend, frames):
    return dict(sid=sid, blend=str(blend), expect_s=5.0, frames=frames, length=frames, pick=None, version=sid + 'a',
                sha256=hashlib.sha256(Path(blend).read_bytes()).hexdigest())


m1 = deliver(s)
b1 = carried_out(s.lock('S1a', 'S1', [m1], 'wide'), 'scene_s1.blend', b'one')
lock2 = s.lock('S2a', 'S2', [], 'wide')
carried_out(lock2, 'scene_s2.blend', b'two')
spec = dict(ambient=0.35, size='wide', protect=['camera', 'shutter', 'focus', 'aperture'])
fin = s.code_task('lk_S2_dim', [], "cd ~/work && mkdir -p out && blender -b --disable-autoexec src/scene_s2.blend -t 8 --python-exit-code 1 "
                  "-P ~/kit/lookpass.py -- '%s' out/scene_s2.blend S2 %d %d > out/log.txt 2>&1" % (json.dumps(spec), W, H),
                  minutes=10, excl=True, ro=['%s:src' % (lock2 / 'work' / 'out')])
b2 = carried_out(fin, 'scene_s2.blend', b'fin')
(run / 'farm' / 'out').mkdir(parents=True)
write(run / 'farm' / 'plan.json', dict(groups=[group('S1', b1, 9), group('S2', b2, 12)], created=time.time()))

# 1
src = V.source(run)
assert src['frames'] == 21 and src['res'] == [W, H] and [(x['sid'], x['first'], x['last']) for x in src['shots']] == [('S1', 1, 9), ('S2', 10, 21)]
assert src['shots'][0]['protect'] == ['camera', 'shutter', 'focus'] and src['shots'][1]['protect'] == ['camera', 'shutter', 'focus', 'aperture']
assert src['shots'][0]['targets'] == ['BOX_test'] and src['shots'][1]['targets'] == []
refused(lambda: V.source(root / 'nothing'), 'not a scene run')


def plan(name, *args):
    return V.resolve(run, name, V.parse(list(args))[0])


# 2
p = plan('mesh', '--view', 'mesh', '--style', 'solid')
assert p['frames'] == 21 and p['whole'] and p['resolution'] == [W, H] and p['films'] == [['film_144p.mp4', None, 18]] and p['settings'] is None
assert p['same_install'] is True and p['warnings'] == []                  # the install that pinned the run plans its variant
r1, r2 = p['shots']
assert r1['frames'] == list(range(1, 10)) and r1['film'] == list(range(1, 10)) and r2['frames'] == list(range(1, 13)) and r2['film'] == list(range(10, 22))
mk, = r1['make']
assert mk['task'] == 'mk_S1' and mk['kind'] == 'view' and mk['spec'] == dict(style='solid', accent=['BOX_test']) and mk['ro'] == ['%s:src' % b1.parent]
assert mk['excl'] and mk['minutes'] == V.VIEW_MIN + 1 and p['look'] is None        # its minutes count from the start on a node; no look after this farm
assert "blender -b --disable-autoexec src/scene_s1.blend -t 8 --python-exit-code 1 -P meshview.py -- out/scene_s1.blend '{" in mk['cmd'], mk['cmd']
assert r1['source_sha256'] == hashlib.sha256(b1.read_bytes()).hexdigest() and r2['source_blend'] == str(b2) and r2['make'][0]['spec']['accent'] == []
p = plan('part', '--view', 'mesh', '--frames', '5:14', '--accent', 'none', '--res', '128', '72')
assert [(r['sid'], r['frames'], r['film']) for r in p['shots']] == [('S1', [5, 6, 7, 8, 9], [5, 6, 7, 8, 9]), ('S2', [1, 2, 3, 4, 5], [10, 11, 12, 13, 14])]
assert not p['whole'] and p['frames'] == 10 and p['resolution'] == [128, 72] and p['shots'][0]['make'][0]['spec'] == dict(accent=[], res=[128, 72], check=[7, 8], frames=[5, 9])
p = plan('one', '--view', 'mesh', '--shots', 's2', '--frames', '1:12')
assert [(r['sid'], r['frames']) for r in p['shots']] == [('S2', [1, 2, 3])]
assert V.film_names([3840, 2160]) == [['film_4k.mp4', None, 16], ['film_1080.mp4', 1920, 20]] and V.film_names([1920, 1080]) == [['film_1080.mp4', None, 18]]
for args, word in ((['--view', 'mesh', '--res', '100', '100'], 'another shape'), (['--view', 'mesh', '--shots', 'S9'], 'no shot S9'),
                   (['--view', 'mesh', '--frames', '30:40'], 'the film has 21 frames'), (['--view', 'oil'], 'no view'),
                   (['--view', 'mesh', '--set', 'weather=dry'], 'two variants'), ([], 'say what to make'), (['--frames', '3:1'], 'FIRST:LAST'),
                   (['--view', 'mesh', '--colour', 'red'], 'unknown argument'), (['--view'], 'needs a value'),
                   (['--view', 'mesh', '--style', 'soild'], '--style takes'), (['--view', 'mesh', '--samples', '0'], '--samples takes'),
                   (['--set', 'weather=dry', '--samples', '8'], 'view options')):
    refused(lambda: plan('x', *args), word)
refused(lambda: plan('no/name', '--view', 'mesh'), "a variant's name")
assert plan('quick', '--view', 'mesh', '--blur', 'off', '--samples', '24')['shots'][0]['make'][0]['spec'] == dict(blur='off', samples=24, accent=['BOX_test'])
whole_plan = lib.read_json(run / 'farm' / 'plan.json')                     # a run that rendered only chosen frames: the same frames, and no film beside them
write(run / 'farm' / 'plan.json', dict(groups=[dict(group('S1', b1, 3), pick=[1, 5, 9], length=9), group('S2', b2, 12)], created=time.time()))
p = plan('strip', '--view', 'mesh', '--frames', '2:5')
assert [(r['sid'], r['frames'], r['film'], r['shot_frames']) for r in p['shots']] == [('S1', [5, 9], [2, 3], 9), ('S2', [1, 2], [4, 5], 12)], p['shots']
assert p['strip'] and 'only chosen frames' in p['warnings'][0] and plan('strip', '--view', 'mesh')['frames'] == 15
refused(lambda: V.beside_check(run, plan('strip', '--view', 'mesh'), 'film'), 'no film to stand beside')
write(run / 'farm' / 'plan.json', whole_plan)
assert not plan('mesh', '--view', 'mesh')['strip']

# 3
p = plan('dry', '--set', 'weather=dry')
assert p['settings'] == dict(given=dict(weather='dry'), items=['weather=dry'], data=False, data_names=[], same_as_film=[]) and p['mode'] == 'set'
one, = p['shots'][0]['make']
assert one['kind'] == 'lock' and one['of'] == 'lock_S1a' and one['seed'] == str(run / 's' / 'lock_S1a' / 'inputs' / 'out') and one['data'] is None
assert '-P out/build.py -- --shot S1 --save --set weather=dry > out/build.log 2>&1 && blender' in one['cmd'], one['cmd']
assert one['cmd'].endswith("-P samecam.py -- film/scene_s1.blend '{\"protect\": [\"camera\", \"shutter\", \"focus\"]}' out/samecam.json >> out/samecam.log 2>&1")
assert one['ro'] == ['%s:film' % b1.parent] and one['excl'] and one['gpus'] == 1 and (Path(one['seed']) / 'shot_s1.py').exists()
again, look = p['shots'][1]['make']
assert again['kind'] == 'lock' and 'samecam' not in again['cmd'] and '--shot S2 --save --set weather=dry >' in again['cmd'] and again['ro'] == []
assert look['kind'] == 'finish' and look['src'] == 'mk_S2' and look['of'] == 'lk_S2_dim' and look['ro'] == ['%s:film' % b2.parent]
assert look['cmd'].startswith(lib.read_json(run / 'tasks' / 'lk_S2_dim.json')['cmd'] + ' && blender') and '"aperture"' in look['cmd'].split('samecam.py')[1]
p = plan('small', '--set', 'weather=dry', '--set', 'night=on', '--res', '128', '72')
assert p['settings']['given'] == dict(weather='dry', night=True) and p['settings']['items'] == ['night=true', 'weather=dry'] and p['settings']['data']
assert p['settings']['data_names'] == ['night']
film_lock = lib.read_json(run / 'tasks' / 'lock_S1a.json')['cmd']            # at another size the shot is built and checked as the film's was,
small = p['shots'][0]['make'][0]['cmd']                                        # and the file is given the size once it is known to be the same shot
assert small.startswith(film_lock.replace('--shot S1 --save >', '--shot S1 --save --set night=true --set weather=dry >') + ' && blender'), small
assert small.endswith("""-P samecam.py -- film/scene_s1.blend '{"protect": ["camera", "shutter", "focus"], "resize": [128, 72]}' out/samecam.json >> out/samecam.log 2>&1""")
again, look = p['shots'][1]['make']
assert 'resize' not in again['cmd'] and look['cmd'].startswith(lib.read_json(run / 'tasks' / 'lk_S2_dim.json')['cmd'] + ' && blender') and '"resize": [128, 72]' in look['cmd']
assert plan('same', '--set', 'weather=rain')['settings']['same_as_film'] == ['weather']
for args, word in ((['--set', 'weather=snow'], 'has no value'), (['--set', 'fog=1'], "no setting 'fog'"), (['--set', 'weather'], 'NAME=VALUE')):
    refused(lambda: plan('x', *args), word)
refused(lambda: V.lock_command('cd ~/work && blender -P out/build.py -- --save --shot S1 > x', 'S1', ['--set', 'a=b']), 'was not started the way')
assert V.lock_command('x -P out/build.py -- --shot S1 --save > y', 'S1', ['--set', 'a=b c']) == "x -P out/build.py -- --shot S1 --save --set 'a=b c' > y"
write(s.HAND / 'contracts.json', {k: x for k, x in con.items() if k != 'settings'})
refused(lambda: plan('dry', '--set', 'weather=dry'), 'declares no settings')
assert plan('mesh', '--view', 'mesh')['frames'] == 21                 # a view needs none
write(s.HAND / 'contracts.json', con)

# 4
data = root / 'data'
data.mkdir()
for n, body in (('channels.npz', b'c' * 99), ('events.jsonl', b'{"t": 0}\n')):
    (data / n).write_bytes(body)
write(data / 'META.json', dict(program='simulate.py', rate=480.0))
(root / 'simulate.py').write_text('print("data")\n')
cmd = lib.read_json(run / 'tasks' / 'lock_S1a.json')['cmd']
bd = carried_out(s.code_task('lock_S1d', lib.files_of(s.SET) + [(data, 'out/data'), (root / 'simulate.py', 'out/simulate.py')], cmd, minutes=8, excl=True),
                 'scene_s1.blend', b'dat')
write(run / 'farm' / 'plan.json', dict(groups=[group('S1', bd, 9)], created=time.time()))
one, = plan('dry', '--set', 'weather=dry')['shots'][0]['make']
assert V.DATA_PY.endswith('~/blender/4.5/python/bin/python3.11') and 'OPENBLAS_NUM_THREADS=1' in V.DATA_PY     # started as the data lane starts it
assert one['cmd'].startswith('cd ~/work && rm -rf again && mkdir again && cp -r out again/out && rm -rf again/out/data && (cd again && %s out/simulate.py --set weather=dry '
                             '> ../out/data_again.log 2>&1) && cd ~/work && blender' % V.DATA_PY), one['cmd']
assert one['data'] == dict(program='simulate.py', changed_by_setting=False, film={n: hashlib.sha256((data / n).read_bytes()).hexdigest() for n in V.DATA_FILES})
one, = plan('night', '--set', 'night=true')['shots'][0]['make']
assert one['cmd'].startswith('cd ~/work && %s out/simulate.py --set night=true > out/data_again.log 2>&1 && cd ~/work && blender' % V.DATA_PY) and one['data']['changed_by_setting']
write(data / 'META.json', dict(program='sim.py'))
bn = carried_out(s.code_task('lock_S1n', lib.files_of(s.SET) + [(data, 'out/data')], cmd, minutes=8, excl=True), 'scene_s1.blend', b'non')
write(run / 'farm' / 'plan.json', dict(groups=[group('S1', bn, 9)], created=time.time()))
refused(lambda: plan('dry', '--set', 'weather=dry'), 'names no program')
write(run / 'farm' / 'plan.json', dict(groups=[group('S1', b1, 9), group('S2', b2, 12)], created=time.time()))


RED, BLUE = '0xC02020', '0x2030C0'


def frames(folder, ids, colour, size='%dx%d' % (W, H)):
    folder.mkdir(parents=True, exist_ok=True)
    for i in ids:
        subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=%s:s=%s' % (colour, size), '-frames:v', '1', str(folder / ('%04d.png' % i))], check=True)


# the film as it was cut: its frames in order (film/seq), which is what a side by side stands beside
ids = [1000 + f for f in range(1, 10)] + [2000 + f for f in range(1, 13)]
refused(lambda: V.beside_check(run, plan('mesh', '--view', 'mesh'), 'film'), 'is not cut')
frames(run / 'farm' / 'out', ids, RED)
(run / 'film' / 'seq').mkdir(parents=True)
for k, i in enumerate(ids, 1):
    (run / 'film' / 'seq' / ('%06d.png' % k)).symlink_to(run / 'farm' / 'out' / ('%04d.png' % i))


# 5
def listing():
    return sorted((str(p.relative_to(run)), p.stat().st_mtime_ns if p.is_file() else 0) for p in run.rglob('*') if 'variants' not in p.parts)


before = listing()
ask, _ = V.parse(['--view', 'mesh', '--frames', '5:14'])
v, p, what = V.create(run, 'mesh', ask)
assert v == run / 'variants' / 'mesh' and what == 'made' and listing() == before
lib.release.verify(v)
assert lib.read_json(v / 'sched.json') == dict(script='variant.py') and lib.read_json(v / 'config.json') == dict(variant='mesh', src=str(run))
assert lib.read_json(v / 'plan.json') == p and lib.read_json(v / 'ask.json')['frames'] == [5, 14] and lib.read_json(v / 'ask.json')['by'] == 'operator'
assert (v / 'farm' / 'open').exists() and not (v / 'farm' / 'ready').exists() and (v / 'q' / 'todo').is_dir() and not list((v / 'farm' / 'todo').iterdir())
assert V.create(run, 'mesh', ask)[2] == 'as it was'
refused(lambda: V.create(run, 'mesh', V.parse(['--view', 'mesh'])[0]), 'asked for otherwise')
refused(lambda: V.create(run, 'mesh', V.parse(['--beside', 'nobody'])[0]), 'no variant nobody')
(v / 'stop.flag').write_text('1')
assert V.create(run, 'mesh', V.parse(['--beside', 'film', '--layout', 'halves'])[0])[2] == 'added 1 side by side' and not (v / 'stop.flag').exists()
assert lib.read_json(v / 'ask.json')['beside'] == [dict(of='film', layout='halves', width=1920)] and V.create(run, 'mesh', V.parse(['--beside', 'film', '--layout', 'halves'])[0])[2] == 'as it was'
# the look after the farm
conf0 = lib.read_json(run / 'config.json')
write(run / 'config.json', dict(conf0, film_look=dict(grain=0.2), film_look_jobs=4))
pg = plan('graded', '--view', 'mesh')
assert pg['look'] is None and any('did not get it' in w for w in pg['warnings']), pg['warnings']       # asked for, and the film itself has none
write(run / 'farm' / 'look.json', dict(state='applied', pass_key='k1', look_id='abc'))
vg, pg, _ = V.create(run, 'graded', V.parse(['--view', 'mesh'])[0])
assert pg['look'] == dict(film_look=dict(grain=0.2), film_look_jobs=4) and lib.read_json(vg / 'config.json') == dict(variant='graded', src=str(run), **pg['look'])
assert pg['shots'][0]['make'][0]['spec']['post'] == 'off' and 'the film\'s look after the farm' in V.describe(pg, {})   # lens and film come from the pass
pn = plan('ungraded', '--view', 'mesh', '--look', 'none')
assert pn['look'] is None and any('--look none' in w for w in pn['warnings']) and 'post' not in pn['shots'][0]['make'][0]['spec']
write(run / 'farm' / 'camera.inputs.json', dict(stems=['S1_f0001']))      # the film's pass was a small camera's (camera_kind, lookfarm.py)
pc = plan('meshcam', '--view', 'mesh')              # that camera meters the picture it is given: a mesh view keeps the farm's picture by itself
assert pc['look'] is None and any('small camera' in w for w in pc['warnings']) and 'post' not in pc['shots'][0]['make'][0]['spec'], pc['warnings']
assert V.film_look(V.source(run), dict(mode='set'))[0] == pg['look']      # a shot built again with a setting is filmed by that camera again
(run / 'farm' / 'camera.inputs.json').unlink()
refused(lambda: V.create(run, 'graded', V.parse(['--view', 'mesh', '--look', 'none'])[0]), 'asked for otherwise')
write(run / 'farm' / 'look.json', dict(state='applied', pass_key='k2', look_id='abd'))      # the film got another look: another film
assert V.left(vg)['state'].startswith('stale: ') and 'the look the film got' in V.left(vg)['state'] and V.changed(pg) == ['look']
refused(lambda: V.create(run, 'graded', V.parse(['--view', 'mesh'])[0]), 'not what this variant was planned on')
(run / 'farm' / 'look.json').unlink()
write(run / 'config.json', conf0)
assert V.changed(p) == [] and plan('mesh', '--view', 'mesh')['same_install'] is True

# 6
job = V.job(v)
assert job[:4] == ['sbatch', '--parsable', '-A', siteconf.site().account] and '--gres=gpu:4' in job and job[job.index('-t') + 1] == '120' and job[-3:] == [str(c2vtree.find('variant_job.sh', tree)), str(v), '120']
assert '--export=ALL,PILOT_HOME=%s' % tree in job and job[job.index('-o') + 1] == str(v / 'log' / 'node-%j.log')
cpu = V.job(v, gpu=False, minutes=500)
assert not any('gres' in x for x in cpu) and cpu[-1] == '90' and any(x.startswith('--export=ALL,PILOT_HOME=') and 'PILOT_MAXCPU=30' in x for x in cpu), cpu
assert V.job(v, kind='gpu8', minutes=30)[-1] == '30' and 'PILOT_FARM_ONLY=1' in V.job(v, kind='farm4')[-4]
refused(lambda: V.job(v, kind='huge'), 'no kind of node')
text = (c2vtree.find('variant_job.sh', tree)).read_text()
assert 'export PILOT_FAKE=1' in text and 'agent.py" "$V" "$MIN"' in text

# 7
state = V.left(v)
assert state['frames'] == 10 and state['rendered'] == 0 and state['to_render'] == 10 and state['tasks'] == dict(mk_S1='not started', mk_S2='not started')
assert state['state'] == 'to be made' and tuple(state['first_missing'][0]) == ('S1', 5)
made = dict(files={'S1': dict(blend=str(b1), sha256='a' * 64, frame_s=2.0), 'S2': dict(blend=str(b2), sha256='b' * 64, frame_s=110.0)})
said = []
groups = V.farm_queue(v, p, made, log=lambda *a: said.append(a))
assert [(g['sid'], g['frames'], g['pick'], g['expect_s'], g['length']) for g in groups] == [('S1', 5, [5, 6, 7, 8, 9], 2.0, 9), ('S2', 5, [1, 2, 3, 4, 5], 110.0, 12)]
chunks = {n.name: json.loads(n.read_text()) for n in (v / 'farm' / 'todo').iterdir()}
assert sorted(f for c in chunks.values() for f in c['frames']) == [1005, 1006, 1007, 1008, 1009, 2001, 2002, 2003, 2004, 2005]
assert sorted(len(c['frames']) for c in chunks.values()) == [1, 2, 2, 5], chunks      # about four minutes of a GPU each: 24 light frames at most, two heavy ones
assert (v / 'farm' / 'ready').exists() and lib.read_json(v / 'farm' / 'plan.json')['groups'] == groups and said == []
first = sorted(chunks)
(v / 'farm' / 'todo' / first[0]).rename(v / 'farm' / 'done' / first[0])               # a worker took one chunk and published its frames
for f in chunks[first[0]]['frames']:
    write(v / 'farm' / 'out' / ('%04d.json' % f), dict(frame=f))
assert V.farm_queue(v, p, made, log=lambda *a: said.append(a)) == groups and said and 'picking up' in said[0][0]
assert sorted(n.name for n in (v / 'farm' / 'todo').iterdir()) == first[1:]            # nothing was added: no frame is asked for twice
state = V.left(v)
assert state['rendered'] == len(chunks[first[0]]['frames']) and state['to_render'] == 10 - state['rendered']
other = dict(files=dict(made['files'], S1=dict(made['files']['S1'], sha256='c' * 64)))
try:
    V.farm_queue(v, p, other)
    raise AssertionError('a changed file went into the farm')
except RuntimeError as e:
    assert 'other files' in str(e)
write(run / 'config.json', dict(lib.read_json(run / 'config.json'), kit=str(kit())))
vk, pk, _ = V.create(run, 'kitted', V.parse(['--view', 'mesh'])[0])
assert lib.read_json(vk / 'config.json')['kit'] == str(kit())
assert pk['same_install'] is False and 'not the one the scene was made with' in pk['warnings'][0] and 'NOTE: this install' in V.describe(pk, {})     # the config is not the pinned one any more
skip = ('config.json', 'farm/look.json')            # this test's own edits of the scene
assert [x for x in listing() if x[0] not in skip] == [x for x in before if x[0] not in skip]
state = V.left(v)                                    # the scene is on another kit now: what was planned on the old one is not continued
assert state['state'].startswith('stale: ') and 'the scene\'s config' in state['state'], state['state']
refused(lambda: V.create(run, 'mesh', ask), 'not what this variant was planned on')

# 8
v2, p2, _ = V.create(run, 'show', V.parse(['--view', 'mesh', '--frames', '4:15', '--beside', 'film', '--layout', 'halves'])[0])
frames(v2 / 'farm' / 'out', [1000 + f for f in range(4, 10)] + [2000 + f for f in range(1, 7)], BLUE)
(run / 'sound').mkdir(exist_ok=True)
t = np.arange(21 * master.PER_FRAME) / master.RATE
tone = (9000 * np.sin(2 * np.pi * 220 * t) * (1 + np.arange(len(t)) // master.PER_FRAME) / 21).astype(np.float32)       # louder with every frame
master.save_wav(run / 'sound' / 'ambience.wav', np.stack([tone, tone], 1))
film = V.stage_film(lib, v2, p2, {}, kit())
assert film['frames'] == 12 and list(film['files']) == ['film_144p.mp4'] and film['files']['film_144p.mp4']['check']['frames'] == 12, film
assert film['sound']['ok'] and film['sound']['pieces'] == 1 and lib.read_json(v2 / 'film' / 'frames.json') == list(range(4, 16))
assert film['sound']['from'] == {'sound/ambience.wav': V.digest(run / 'sound' / 'ambience.wav')} and 'mixed' not in film['sound']
cut = master.read_wav(v2 / 'film' / 'sound.wav')
whole = master.read_wav(run / 'sound' / 'ambience.wav')
assert len(cut) == 12 * master.PER_FRAME and np.array_equal(cut, whole[3 * master.PER_FRAME:15 * master.PER_FRAME])
assert (v2 / 'film' / 'seq' / '000001.png').resolve() == v2 / 'farm' / 'out' / '1004.png' and (v2 / 'film' / 'seq' / '000012.png').resolve() == v2 / 'farm' / 'out' / '2006.png'


def pixel(path, frame, x, w):
    raw = subprocess.run([ff, '-v', 'error', '-i', str(path), '-vf', 'select=eq(n\\,%d),crop=2:2:%d:10' % (frame, x), '-frames:v', '1', '-f', 'rawvideo',
                          '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    return 'red' if raw[0] > raw[2] else 'blue'


V.WIPE_S = 0.5                                       # the border crosses and returns in twelve frames
for layout, width, size in (('pair', 256, [512, 144]), ('halves', 256, [256, 144]), ('wipe', 256, [256, 144]), ('pair', 128, [256, 72])):
    rec = V.stage_beside(lib, v2, p2, dict(of='film', layout=layout, width=width))
    out = v2 / rec['file']
    assert rec['file'] == 'beside_film_%s_w%d.mp4' % (layout, width) and rec['size'] == size and rec['frames'] == 12 and rec['check']['frames'] == 12 and rec['check']['size'] == size, rec
    assert rec['check']['pairs'] == 12 * master.PER_FRAME and (rec['left'], rec['right']) == ('the film', 'show')
    if layout in ('pair', 'halves'):
        assert pixel(out, 3, size[0] // 4, size[0]) == 'red' and pixel(out, 3, 3 * size[0] // 4, size[0]) == 'blue', layout
    else:                                            # the variant is right of the border: nearly everything at first, a sliver half way
        assert pixel(out, 0, 128, 256) == 'blue' and pixel(out, 6, 128, 256) == 'red' and pixel(out, 6, 250, 256) == 'blue' and pixel(out, 0, 4, 256) == 'red'
v3, p3, _ = V.create(run, 'tail', V.parse(['--view', 'mesh', '--shots', 'S2', '--beside', 'show'])[0])
frames(v3 / 'farm' / 'out', [1000 + f for f in range(1, 13)], '0x20C020', '128x72')      # S2 is the first shot of this variant's own farm
p3 = dict(p3, resolution=[128, 72])
V.stage_film(lib, v3, p3, {}, kit())
write(v2 / 'stage' / '3-film.json', film)            # as the scheduler of `show` records its film: `tail` stands beside it
rec = V.stage_beside(lib, v3, p3, dict(of='show', layout='pair', width=1920))
assert rec['frames'] == 6 and rec['size'] == [256, 72] and rec['left'] == 'show' and rec['file'] == 'beside_show_pair.mp4', rec     # the six frames the two have in common
assert rec['film_frames'] == list(range(10, 16)) and rec['other_id'] == V.pictures_id([v2 / 'film' / 'seq' / ('%06d.png' % i) for i in range(7, 13)])
# what `show` has recorded is done while it is still what was made, from what it was made from
half = V.stage_beside(lib, v2, p2, dict(of='film', layout='halves', width=1920))
assert half['file'] == 'beside_film_halves.mp4' and half['size'] == [256, 144], half
write(v2 / 'stage' / '4-beside-film-halves.json', half)
(v2 / 'stop.flag').write_text('1')
assert V.left(v2)['state'] == 'done' and V.left(v2)['beside'] == ['beside_film_halves.mp4'], V.left(v2)
sound = (run / 'sound' / 'ambience.wav').read_bytes()
master.save_wav(run / 'sound' / 'ambience.wav', np.stack([tone, tone], 1) * 0.5)        # the scene's sound was made again
assert V.left(v2)['state'] == 'broken: the sound of the scene is not the sound this film was cut from (sound/ambience.wav)', V.left(v2)['state']
(run / 'sound' / 'ambience.wav').write_bytes(sound)
assert V.left(v2)['state'] == 'done'
r = V.record(v2, p2, lib.read_json(v2 / 'ask.json'), film=film, beside=[rec])
assert r['frames'] == 12 and r['of_film_frames'] == 21 and not r['whole_film'] and r['made'] == 'mesh view' and r['release']['same_install'] is False, r
assert r['release']['scene'] == (run / 'release.sha256').read_text().strip() and r['release']['variant'] == (v2 / 'release.sha256').read_text().strip() and r['warnings']
assert lib.read_json(v2 / 'variant.json')['shots'][0]['source']['sha256'] == hashlib.sha256(b1.read_bytes()).hexdigest()

# 9
said = []
(root / 'runs.txt').write_text(str(run) + '\n')
entries = [['auto', '--view', 'mesh', '--beside', 'film'], 'autodry --set weather=dry --frames 1:6', ['oil', '--view', 'oil'], ['auto', '--beside', 'film', '--layout', 'wipe'],
           ['autodry', '--set', 'weather=rain']]
out = V.after_film(run, entries, log=lambda *a: said.append(' '.join(map(str, a))))
assert out == [run / 'variants' / 'auto', run / 'variants' / 'autodry'], out
assert [b['layout'] for b in lib.read_json(out[0] / 'ask.json')['beside']] == ['pair', 'wipe'] and lib.read_json(out[1] / 'ask.json')['by'] == 'config'
assert sum('LEFT OUT' in x for x in said) == 2 and any("variant ['oil'" in x and 'no view' in x for x in said) and any('asked for otherwise' in x for x in said), said
assert (root / 'runs.txt').read_text().split('\n')[:4] == [str(run), str(out[0]), str(out[1]), '']
V.after_film(run, entries, log=lambda *a: None)
assert (root / 'runs.txt').read_text().count('variants') == 2
assert V.after_film(run, None) == [] and V.after_film(run, []) == []
(root / 'runs.txt').unlink()
said = []
V.after_film(run, [['alone', '--view', 'mesh']], log=lambda *a: said.append(' '.join(map(str, a))))
assert any('no pool to hand it to' in x and 'variant_job.sh' in x for x in said), said

# 10. what a build with other settings did not do that the film's did; who is told of the settings; what a shot protects
film_rep = dict(base=dict(ok=True), packages=[dict(id='AA', status='loaded'), dict(id='BB', status='missing, stand-ins kept')], shot=dict(ok=True),
                look=dict(ok=True), surface=None, shots=[dict(id='S1', ok=True)])
assert V.build_faults(film_rep, film_rep) == [] and V.build_faults({}, film_rep) == []
now = dict(film_rep, packages=[dict(id='AA', status='error, stand-ins kept', error='Traceback\nKeyError: tide'), dict(id='BB', status='missing, stand-ins kept')],
           shot=dict(ok=False, error='Traceback\nNameError: shutters'))
got = V.build_faults(film_rep, now)
assert len(got) == 2 and 'region AA' in got[0] and 'KeyError: tide' in got[0] and 'module of the shot' in got[1] and 'NameError: shutters' in got[1], got
hand = s.HAND / 'contracts.json'
kept_contract = hand.read_text()
write(hand, dict(json.loads(kept_contract), settings=dict(weather=['rain', 'dry'])))
ON = dict(settings=True)
for name in ('LEAD.md', 'SOLO.md', 'TAKESOLO.md', 'LEAD_TAKE.md'):     # whoever writes the contract, also a role another package adds
    assert 'settings' in V.settings_note(name, hand, ON) and 'This scene has settings' not in V.settings_note(name, hand, ON), name
for name in ('SHOT.md', 'MOTION.md', 'SIM.md', 'BUILDER.md', 'A_ROLE_OF_TOMORROW.md'):          # whoever writes code or a program for the scene
    assert 'This scene has settings' in V.settings_note(name, hand, ON), name
assert V.settings_note('SIM.md', hand, dict(ON, solo_role='SIM.md')) == V.settings_note('LEAD.md', hand, ON)
for name in ('CRITIC.md', 'SOUND.md', 'SOUND_FOLLOW.md', 'HERO.md', 'EDITOR.md'):
    assert V.settings_note(name, hand, ON) == '', name
assert all(V.settings_note(name, hand, {}) == '' for name in ('LEAD.md', 'TAKESOLO.md', 'SIM.md', 'SHOT.md'))      # off: nobody is told anything
hand.write_text(kept_contract)
assert V.protectable('camera') and V.protectable('scene.render.fps') and not V.protectable('the weather') and not V.protectable(7)
# the build script a scene is given: the kit's; with settings the one that knows --set and its module. Where another
# part of the harness made the scene's build script (a scene led by data), that one: as it is, or beside the other
K = Path(kit())
other = root / 'made_build.py'
other.write_text('# the build script of the kit with a tail\n')
assert V.given(K, {}) == V.given(K, {}, K / 'build.py') == [(K / 'build.py', 'out/build.py')]
assert V.given(K, dict(data=True), other) == [(other, 'out/build.py')]
with_set = V.given(K, ON)
assert [rel for _, rel in with_set] == ['out/build.py', 'out/settings.py'] and with_set[0][0].parent.name == 'sets'
assert V.given(K, ON, K / 'build.py') == with_set and V.given(K, ON, other) == with_set + [(other, 'out/build_base.py')]
print('ok')
