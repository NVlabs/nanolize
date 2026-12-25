# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A vent blows dark smoke across a light panel. Use the scheduler journal, CPU tasks, stand-in seat,
real build, lock, finish and worker. A refusal must preclude the full bake. Replaying it costs no solves.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import (blend, capped_lock, deliver, execute, kit, lib, module, record, root, run, scene, tree, write)
import c2vtree  # noqa: E402
import adopt
import evidence
import fq
import mediumlane
import pilots

s = module()
s.CFG.update(medium=True, handle=2, medium_repairs=0)      # the repair rounds have their own test (medium_repair.py)
s.KITX = kit()
s.MEDIUM.startup()
lib.pace = lambda: None
for i in range(5):
    (run / 'homes/med' / str(i)).mkdir(parents=True)
done = []
wait, submit = lib.wait, s.code_task


def small(name, files, cmd, **kw):
    return submit(name, files, cmd.replace('-t 8', '-t 3'), **kw)


def consume(names, **kw):
    for name in names:
        if name in done:
            continue
        d = run / 's' / name
        t = lib.read_json(run / 'tasks' / (name + '.json'))
        assert t['ngpu'] == 0
        if t['kind'] == 'cmd':
            assert t['clock'] == 'start' and t['ro'] == [str(run / 'medium') + ':medium']
            out = execute(d)
            record(d, proof_files=lib.release.proof_files(out))
        else:
            assert t['images'] == ['FLOW.png']
            shutil.copytree(d / 'inputs', d / 'gen')
            (d / 'work').unlink()
            (d / 'work').symlink_to('gen')
            subprocess.run([sys.executable, '-B', kit() / 'fake.py'], check=True, input=(d / 'PROMPT.md').read_text(),
                           text=True, env=dict(os.environ, HOME=str(d)))
            record(d)
        done.append(name)
    return wait(names, **kw)


s.wait = lib.wait = consume
s.code_task = small
lead = root / 'lead'
lead.mkdir()
shots = scene(s)
shutil.copyfile(s.SET / 'base.py', lead / 'base.py')
write(lead / 'regions.json', [dict(id='BOX', brief='A panel'), dict(id='AIR', brief='A vent')])
shots[0].update(must_see=['AIR'], handle=2)
x = dict(shot='S1', part='AIR_mist', regime='gas', window=[2, 8], what='stand-in: refuse',
         box=[[-.7, -.7, .5], [.7, .7, 1.9]], source=[-.25, 0, 1.2], radius=.22, emit=[-1, 4], strikes=[],
         resolution=24, velocity=[.85, 0, 0], color=[.03, .04, .06], density=12, lifetime_s=2,
         temperature=0, fuel=0, expect=dict(peak_m_s=[.01, 3], reach_m=[.1, 2], loss=[0, 1]))
declaration = dict(shots=shots, medium=[x])


def hand():
    write(lead / 'contracts.json', declaration)
    note = {}
    bad = s.hand_over(lead, note)
    return bad, note


x['resolution'] = 10
assert 'resolution' in hand()[0]['medium'] and not done
x['resolution'] = 24
assert 'puff stops short' in hand()[0]['medium']
assert len(done) == 2 and done[0].startswith('medium_try') and done[1].startswith('medium_seat'), done
x['what'] = 'A vent blows across a light panel'
x['expect']['reach_m'] = [3, 4]
assert 'reach_m measured' in hand()[0]['medium']
assert len(done) == 4 and done[-1].startswith('medium_bake'), done
x['expect']['reach_m'] = [.1, 2]
bad, note = hand()
assert not bad and hand() == (None, note) and len(done) == 5, (bad, note, done)
assert len(list((run / 'medium').iterdir())) == 1
write(run / 'stage/1-lead.json', dict(note=note))
con = lib.read_json(s.HAND / 'contracts.json')
pin = con['medium'][0]['pin']
assert con['shots'][0]['targets'] == [dict(part='AIR_mist', risk='medium', window=[2, 8], mode='volume', what=x['what'])]
shutil.copytree(s.HAND, s.SET, dirs_exist_ok=True)
assert 'medium.md' in s.scene() and 'Baked media' in s.scene(planning=True)
assert pin == note['medium']['bakes'][0]['final']['pin']
print('preflight, refused coarse motion, final measurement failure and replay passed', done, flush=True)

# An isolated set preview and the lock both read the scheduler's folder through the task mount.
(s.SET / 'medium.py').write_text("raise ImportError('local helper shadows the kit')\n")
d = s.code_task('preview', lib.files_of(s.SET),
                'cd ~/work && blender -b --factory-startup -t 2 --python-exit-code 1 -P out/build.py '
                '-- --preview --samples 2 --width 256 --children 1 > out/build.log 2>&1')
preview = lib.read_json(execute(d) / 'preview/build_report.json')
assert preview['shots'][0]['medium'] == dict(AIR_mist=pin), preview
(s.SET / 'medium.py').unlink()
lock = capped_lock(s, [deliver(s)])
v = s.locked('S1a', 'S1')
ck = lib.read_json(lock / 'work/out/check/check.json')
assert v['valid'] and ck['medium'] == dict(AIR_mist=pin) and ck['rules']['must_see_ok'], (v, ck)
assert ck['visible']['by_package']['AIR']['volume_share'] > .001
src = Path(v['blend'])
state = pilots.close_begin(run, 'S1', src.parent, con['shots'][0], [], dict(medium=True, pilot_probe_gpu=0),
                           task=s.code_task)
probe = execute(run / 's' / state['probe'])
report = lib.read_json(probe / 'probe/probe.json')
assert report['targets']['0']['seen'] and not report['errors'], report
assert report['elements']['t0']['burst_frames'] == [4, 5, 6, 7] and report['elements']['t0']['status'] == 'measured'
print('saved VDB probe', [x['tiles'] for x in report['targets']['0']['samples']], flush=True)
cmd = ("cd ~/work && blender -b --disable-autoexec src/scene_s1.blend -t 2 --python-exit-code 1 -P ~/kit/lookpass.py "
       "-- '{}' out/scene_s1.blend S1 256 144 > out/build.log 2>&1")
d = s.code_task('finish', [], cmd, ro=['%s:src' % src.parent])
finish = execute(d)
rep = evidence.finish(finish, src, {}, 256, 144)
assert rep['medium'] == ck['medium']
fx = dict(shots=dict(S1=dict(dir=str(src.parent), blend=str(finish / src.name), look='fill')))
s.MEDIUM.gate(con['shots'], fx)
for n in (1, 3):
    path = run / 'medium' / pin / ('f%04d.vdb' % n)
    data = path.read_bytes()
    path.write_bytes(data[:-4])
    try:
        s.MEDIUM.gate(con['shots'], fx)
    except s.Refused as err:
        assert path.name in str(err)
    else:
        raise AssertionError('farm accepted a changed bake')
    path.write_bytes(data)
continued = root / 'continue'
receipt = mediumlane.adopt(run, continued, s.CFG, con, {}, adopt.copy)
write(continued / 'adopt/record.json', receipt)
mediumlane.accepted(continued, con['medium'])
# An adopted shot with no new winner keeps the delivered frames. Its fresh reference lock has no finish report.
s.MEDIUM.gate(con['shots'], dict(shots=dict(S1=dict(adopted=True, dir=str(src.parent), blend=str(src), look='fill'))))
print('preview, lock, must_see, finish, corruption checks and continued scene passed', flush=True)

# Break the fake sandbox mount. The real farm worker must resolve the sequence at the run, in queue order.
(lock / 'work/medium').unlink()
farm = run / 'farm'
for sub in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs', 'late'):
    (farm / sub).mkdir(parents=True, exist_ok=True)
g = dict(sid='S1', frames=9, length=9, version='S1a', blend=fx['shots']['S1']['blend'],
         sha256=rep['blend_sha256'], expect_s=1)
write(farm / 'plan.json', dict(groups=[g], created=time.time(), chunks=1, lost=[]))
order = [1009, 1002, 1006, 1001, 1003, 1008, 1007, 1005, 1004]
write(farm / 'todo' / fq.chunk_name(0, 0, 9.), dict(frames=order, group=[0, 'S1']))
write(farm / 'open', time.time())
home = Path.home() / 'work/harness'
if not (home / 'node' / 'pworker.py').is_file():
    home = tree
# The worker install carries the test-only CPU adapter.
subprocess.run([sys.executable, '-B', '-c', 'import sys,json\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1])\nimport c2vtree\n'
                'import release\nr=Path(sys.argv[2])\n(r/"release.sha256").write_text(release.identity(json.loads('
                '(r/"config.json").read_text()), "sched.py")+"\\n")', str(home), str(run)], check=True)
blend(home / 'node' / 'pworker.py', '--farm', farm, '--wid', 'mist', '--idle', '.01', '--deadline', time.time() + 300)
evidence.farm(farm / 'out', [g], [256, 144])
records = [json.loads(line) for line in (farm / 'records/mist.jsonl').read_text().splitlines()]
assert [r['frame'] for r in records if r.get('published')] == order
# The published frames must also show the gas. A worker that does not find the sequence publishes the same nine
# frames with an empty volume (seen in review: this test passed with the worker of the tree before this package).
# Smoke that travels makes the first and the last frame differ; the numbers are the kit's own (the change of a
# tile that counts in kit/medium/visibility.py, the share of the picture that must move in kit/shotcheck.py).
look = root / 'look.py'
look.write_text("""
import sys
sys.path.insert(0, sys.argv[-3])
import idpass
from medium import visibility
a, b = (idpass.load(p)[:, :, :3] for p in sys.argv[-2:])
moved = float((abs(a - b).max(axis=2) > visibility.DELTA).mean())
assert moved >= .003, 'the farm frames show no gas in motion: %.4f of the picture changed' % moved
print('FARM GAS', round(moved, 4))
""")
moved = blend(look, kit(), farm / 'out/1001.png', farm / 'out/1009.png').split('FARM GAS')[1].split()[0]
print('worker read the cache with scripts off and the lock mount gone', order, 'share of the picture the gas changed between the first and last frame', moved)
