# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Real Blender, two threads per process. One take goes through the old lock, a lock with a second
device (a real pworker on the CPU) and a lock with no helper. The worker gets only a saved file.
Compare every decoded picture, the movie and both reports, including what the walk found.
"""
import hashlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import deliver, ff, kit, lib, logs, module, pin, record, run, scene, tree, write
import c2vtree  # noqa: E402
import evidence
import flow
import pilots
import simlane
import take


# Three tiles cross the screen. A channel gives the middle one its position at subframes and the
# others ride it. The lock needs two different pictures of frame 6, a grid still and a full one.
write(run / 'config.json', dict(lib.read_json(run / 'config.json'), data=True, frames=24, take_from=24, lock_queue=True))
(run / 'release.sha256').unlink()
pin(run)
s = module()
scene(s)
base = s.SET / 'base.py'
base.write_text(base.read_text().replace("'S1':9", "'S1':24"))
shot = dict(id='S1', size='wide', frames=24, subject=[0, 0, 0], data=True, targets=[dict(part='BOX_', mode='direct', window=[5, 7])])
con = dict(shots=[shot], fps=24, resolution=s.CFG['res'], take={'from': 24}, shutter=.5,
           data=dict(rate=96, channels=[dict(name='slide', kind='pose', to='BOX_test')]))
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)
(s.SET / 'simulate.py').write_text("""
import sys
sys.path.insert(0, %r)
import channels
p = channels.plan('.')
poses = [(2 * (p['t0'] + i / p['rate']) - 1, 0, 0, 0, 0, 0) for i in range(p['steps'])]
channels.save('data', p['rate'], dict(slide=poses), t0=p['t0'], frames=p['frames'])
""" % str(kit()))
subprocess.run([sys.executable, 'simulate.py'], cwd=s.SET, check=True)
(s.SET / 'build.py').write_text(s.SIM.build().read_text().replace('/home/c2v/kit', str(kit())))
for name in simlane.PINNED:
    lib.copy_into(s.SET / name, s.HAND / name)
write(run / 'data/choice.json', dict(chosen='sim_a', pin=simlane.pinmap(s.SET)))
s.SIM.hold('4-shots')

SHOT = """
import bpy
import os
def apply():
    assert 'BOX_PROOF' not in os.environ
    sc = bpy.context.scene
    sc.cycles.seed = 777
    sc.cycles.use_animated_seed = True
    sc.cycles.use_adaptive_sampling = False
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.08, .25, .48, 1)
    box = bpy.data.objects['BOX_test']
    for y in (-.7, .7):
        tile = box.copy()
        tile.animation_data_clear()
        sc.collection.objects.link(tile)
        tile.parent = box
        tile.location = (0, y, 0)
        tile.scale = (.5, .3, .5)
    for f, value in [(1, -2), (12, -.5), (24, -1)]:
        sc.view_settings.exposure = value
        sc.view_settings.keyframe_insert(data_path='exposure', frame=f)
    # An abrupt step at the middle of the walk. Measure the path across the join.
    marker = bpy.data.objects.new('S1_marker', None)
    sc.collection.objects.link(marker)
    for f in range(1, 25):
        marker.location.x = 1 if f == 12 else 0
        marker.keyframe_insert('location', index=0, frame=f)
    sc.frame_set(1)
"""


def capped(name, files, cmd, **kw):
    cmd = cmd.replace('-t 8', '-t 2').replace('144 wide >>', '144 wide 64 >>').replace('--task', '--task --samples 16')
    return lib.code_task(name, files, cmd, **kw)


s.code_task = capped


def execute(d, task, helper, screen=None):
    """The private attempt and the two views of the queue the node gives the task and the worker."""
    work = Path(shutil.copytree(d / 'inputs', d / 'gen'))
    (d / 'work').unlink()
    (d / 'work').symlink_to(work.name)
    (d / 'kit').symlink_to(kit())
    (d / 'blender').symlink_to(Path.home() / 'blender')
    end = time.time() + 600
    task = dict(task, deadline=end, hard=end + task['grace'])
    (work / 'DEADLINE').write_text(str(end))
    env = dict(os.environ, HOME=str(d))
    claim = run / 'q/run' / ('g_' + d.name + '.json@node')
    (run / 'q/todo' / ('g_' + d.name + '.json')).unlink()
    write(claim, task)
    farm = None
    if task.get('proof'):
        farm = flow.prepare(run, task, work, claim)
        for name in ('fq.py', 'farmprice.py'):
            (farm / name).symlink_to(tree / 'common' / name)
        env['BOX_PROOF'] = str(farm)

    processes = []
    try:
        with (d / 'controller.log').open('w') as out, (d / 'worker.log').open('w') as log:
            cmd = flow.command(['env'], task) if farm else ['bash', '-c', task['cmd']]
            processes.append(subprocess.Popen(cmd, cwd=work, env=env, stdout=out,
                                              stderr=subprocess.STDOUT, start_new_session=True))
            if helper:
                (farm / 'workers/w1.hb').touch()
                # The same release as the controller. Only cuda_setup comes from the CPU test kit.
                setup = 'import sys; sys.path.insert(0, %r); import cuda_setup' % str(kit())
                setup += "\nimport time, os\nwhile not os.path.isfile(%r) and time.time() < %r: time.sleep(.01)" % (
                    str(farm / 'queue/open'), end)
                args = ['blender', '-b', '--factory-startup', '-t', '2', '--python-exit-code', '1', '--python-expr', setup,
                        '-P', tree / 'node' / 'pworker.py', '--', '--farm', farm, '--wid', 'w1', '--deadline', str(end), '--idle', '5']
                processes.append(subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, start_new_session=True))
            if screen:
                while processes[0].poll() is None and time.time() < end:
                    screen.poll({})
                    time.sleep(.1)
                assert processes[0].returncode and not (work / 'out/check/reel').exists(), logs(d)
                return farm
            for proc in processes:
                assert proc.wait(timeout=end - time.time()) == 0, logs(d) + (d / 'controller.log').read_text()[-1000:] + (d / 'worker.log').read_text()[-2000:]
    finally:
        for proc in processes:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    flow.close(farm)
    claim.unlink()
    record(d, proof_files=lib.release.proof_files(work / 'out'))
    return farm


def pixels(path):
    # Blender stamps the date and render time in a PNG. Compare every RGB value, including in all
    # 24 frames of the film. The admission check verifies file hashes against each run's own bytes.
    return subprocess.check_output([ff, '-nostdin', '-v', 'error', '-xerror', '-threads', '1', '-i', path,
                                    '-threads', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], timeout=30)


def lock(name, queued, helper=False):
    s.CFG['lock_queue'] = queued
    m = deliver(s, name)
    m.write_text(SHOT)
    record(s.S / name)
    d = s.lock(name, 'S1', [m], 'wide')
    task = lib.read_json(run / 'tasks' / (d.name + '.json'))
    assert task.get('proof') == ('S1' if queued else None)
    farm = execute(d, task, helper)
    out = d / 'work/out'
    ck = out / 'check'
    _, chk = evidence.lock(out, 'S1', 24, 256, 144, True)
    v = s.locked(name, 'S1')
    assert v['valid'] and v['check'] == chk and v['proof'] == s.proof_id(out), v
    assert chk['data']['channels']['slide']['keys'] > 24 and chk['data']['pin'] == simlane.pinmap(s.SET)
    assert chk['timing']['motion_blur'] and chk['shutter']['proofs'] == 'off' and chk['timing']['samples'] == 64
    t = chk['take']
    assert t['more'] == [6] and t['walk']['frames'] == 24
    assert [(x['frame'], x['what']) for x in t['walk']['found'] if x['thing'] == 'S1_marker'] == [(12, 'pop'), (13, 'pop')], t
    movie = lib.read_json(ck / 'reel.json')
    assert movie['clock'] == 'task' and movie['samples'] == 16 and movie['cut_short'] == []
    assert movie['frames'] == take.reel.reel_frames(24, 2) and movie['shutter'] == .5
    if farm:
        rows = [lib.read_json(p) for p in (farm / 'queue/out').glob('*/receipt.json')]
        counts = Counter(r['job']['kind'] for r in rows)
        owners = Counter(r['wid'] for r in rows)
        print(name, counts, owners, flush=True)
        assert counts['still'] == 6 and counts['timed'] == 3 and counts['reel'] == len(movie['frames']) and counts['walk']
        ledger = out / 'lock_receipts.json'
        assert lib.read_json(ledger)['receipts'] == sorted(rows, key=lambda r: r['ticket'])
        assert all(r['pin']['blend_sha256'] == chk['blend_sha256'] for r in rows)
        content = ledger.read_bytes()
        ledger.unlink()
        assert not s.locked(name, 'S1')['valid']
        ledger.write_bytes(content)
        # The node sees an already incomplete ledger. Its digest is right but the evidence is not.
        done = run / 'q/done' / (d.name + '.json')
        rec = lib.read_json(done)
        original = lib.read_json(ledger)
        for kind in ('still', 'timed', 'reel', 'walk'):
            rows = original['receipts'].copy()
            rows.pop(next(i for i, r in enumerate(rows) if r['job']['kind'] == kind))
            write(ledger, dict(original, receipts=rows))
            write(done, dict(rec, proof_files=lib.release.proof_files(out)))
            assert not s.locked(name, 'S1')['valid']
        ledger.write_bytes(content)
        write(done, rec)
        if helper:
            assert counts['walk'] >= 2, counts
        assert bool(owners['w1']) == helper, (d / 'worker.log').read_text()[-1500:]
    pictures = {p.relative_to(ck): pixels(p) for p in ck.rglob('*') if p.suffix in ('.png', '.jpg', '.mp4')}
    assert len(pictures[Path('reel.mp4')]) == 24 * 256 * 144 * 3
    assert pictures[Path('proof_f001.png')] != pictures[Path('proof_f024.png')]

    # Drop only the measurements of elapsed time, prices derived from them and the independently
    # saved blend's digest. The timings themselves must pass take.admit above, including the mean.
    for key in ('first_render_s', 's16', 's48', 'per_sample_s', 'fixed_s', 'samples_within_budget', 'time_limit_s', 'est_frame_s'):
        del chk['timing'][key]
    del chk['mid_frame_s'], chk['blend_sha256'], chk['farm_frame']['seconds']
    for row in chk['proofs'].values():
        row.pop('seconds', None)
    for row in t['timed']:
        del row['seconds']
    del t['walk']['seconds'], t['min_s'], t['mean_s'], t['max_s']
    del movie['seconds_per_frame'], movie['minutes'], movie['wall_s'], movie['chose']
    movie['needs'] = sorted(movie['needs'])
    for key in ('first_s', 'frame_s', 'fixed_s', 'per_sample_s'):
        del movie['test'][key]
    # The JPEG comments also carry the source path, date and render times. Compare the
    # compressed scan from the start-of-scan marker onward after checking each whole file.
    for fname, digest in movie['sha256'].items():
        assert evidence.digest(ck / fname) == digest
        if fname.startswith('reel/f'):
            data = (ck / fname).read_bytes()
            movie['sha256'][fname] = hashlib.sha256(data[data.index(b'\xff\xda'):]).hexdigest()
    return task['cmd'], chk, movie, pictures


command, check, reel, reference = lock('S1a', False)
for name, helper in [('S1b', True), ('S1c', False)]:
    cmd, chk, movie, images = lock(name, True, helper)
    assert cmd == command and images.keys() == reference.keys()
    assert all(images[k] == reference[k] for k in images), [str(k) for k in images if images[k] != reference[k]]
    assert chk == check, {k: (check.get(k), chk.get(k)) for k in check.keys() | chk.keys() if check.get(k) != chk.get(k)}
    assert movie == reel, {k: (reel.get(k), movie.get(k)) for k in reel.keys() | movie.keys() if reel.get(k) != movie.get(k)}
    print(name, 'same %d images and film, same verdicts, walk and reel manifest' % (len(images) - 1), flush=True)
# A real queued repair with a stand-in for the independent target probe. Before any
# reel the existing closure rule can refuse a target that has disappeared. It cannot
# choose the proposed version or publish partial evidence at the candidate's path.
s.CFG.update(closure='act', closure_wait_min=1, pilot_close_auto=False, pilot_probe_gpu=0, reel_min=3)
pre = s.locked('S1a', 'S1')
book = pilots.load(run)
book['looks']['S1a'] = dict(shot='S1', targets={'0': dict(part='BOX_', mode='direct', status='measured', seen=True)})
pilots.write(pilots.state_file(run, 'S1', 'S1a'), dict(sid='S1', tag='S1a', stage='done', elements=[]))
pilots.save(run, book)
pilots.choose(run, 'S1', 'S1a')
m = deliver(s, 'S1fix')
m.write_text(SHOT + '\n    # change proposed by the repair session\n')
record(s.S / 'S1fix')
repairs = flow.Repairs(vars(s))
repairs.submit('S1fix', 'S1', [m], 'wide', pre)
task = lib.C.SUB['lock_S1fix']
assert task['against'] == dict(versions={'S1a': pre['proof']}, keep=s.CFG['fix_keep'], drop=s.CFG.get('closure_drop', 2))
for key in ('keep', 'drop'):
    changed = dict(task, against=dict(task['against'], **{key: None}))
    assert lib.task_question(s.S / task['name'], 'cmd', changed) != task['question']


def missing(name, files, cmd, **kw):
    assert name.startswith('pilot_probe_S1fix_proof-')
    assert not evidence.admit(s.S / 'lock_S1fix') and pilots.chosen(run, 'S1') == 'S1a'
    d = lib.code_task(name, files, cmd, **kw)
    work = Path(shutil.copytree(d / 'inputs', d / 'gen'))
    (d / 'work').unlink()
    (d / 'work').symlink_to(work.name)
    probe = work / 'out/probe/probe.json'
    write(probe, dict(targets={'0': dict(status='measured', seen=False)}))
    record(d, probe_sha256=evidence.digest(probe))
    return d


s.code_task = missing
farm = execute(s.S / 'lock_S1fix', task, False, repairs)
reason = lib.read_json(farm / 'workers/review.json')['refused']
assert 'was visible' in reason, reason
assert pilots.chosen(run, 'S1') == 'S1a' and not evidence.admit(s.S / 'lock_S1fix')
flow.close(farm)
print('repair stopped by the close look before its first reel frame, election unchanged')
sample = Path(tempfile.mkdtemp(prefix='flow_lock-')) / 'pair.jpg'
shutil.copyfile(s.S / 'lock_S1b/work/out/check/reel/pair.jpg', sample)
print('flow_lock ok, joined picture', sample)
