# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The one more render of a doubtful frame (kit/qc/again.py), with a real Blender on a CPU, after the real farm worker.

Two small shots of 8 frames (a lamp room: a cube that travels under a lamp) are rendered by one farm worker
(pworker.py of the sandbox's copy of the harness, whose kit falls back to the CPU; see tests/ck.sh). Then:

1. The settings: the lines of again.py between "as the farm's worker" and "end" are lines of pworker.open_group(),
   in the same order, so a frame rendered again is the frame the farm would render.
2. A frame of the farm that was rendered soundly, rendered again: the same picture comes back, pixel for pixel
   (the receipt's `against` says so), with a receipt in the farm's form. The two files are not the same bytes (a
   PNG carries the time it was rendered), which is why the pictures are compared and not the files.
3. The whole path of qcact.py with that render: frame 1003 of the farm is damaged after the fact (a block of it
   is white, as a tile that went wrong, with a receipt that fits), frame 2005 is sound; the check doubts both.
   Rendered again, 1003 comes back as another picture, which is the farm's first sound render of it, and is
   exchanged; 2005 comes back the same and is not touched. The farm's own evidence check holds before and after.
4. A file that is not the file of the plan is refused; a frame that renders black is rejected and leaves no
   receipt.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
harness = Path.home() / 'work' / 'harness'
assert (harness / 'node' / 'pworker.py').exists(), 'this test runs in the sandbox of tests/ck.sh'
assert (harness / 'node' / 'pworker.py').read_text() == (tree / 'node' / 'pworker.py').read_text() and (harness / 'kit/qc/again.py').read_text() == (tree / 'kit/qc/again.py').read_text()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence  # noqa: E402
import farmprice as fp  # noqa: E402
import fq  # noqa: E402
import lib  # noqa: E402
import qcact  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix='qcact_again-'))
run = tmp / 'run'
farm = run / 'farm'
N, RES = 8, [64, 36]
for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs', 'late'):
    (farm / d).mkdir(parents=True)
said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))     # noqa: E731


def write(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj))


def read(p):
    return json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pixels(p):
    return subprocess.run([str(Path.home() / 'bin/ffmpeg'), '-nostdin', '-v', 'error', '-i', str(p), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-threads', '1', '-'],
                          check=True, stdout=subprocess.PIPE).stdout


def blender(*args):
    p = subprocess.run(['blender', '-b', '--factory-startup', '-t', '4', '--python-exit-code', '1', *args], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=800)
    return p.returncode, p.stdout


# ---------------------------------------------------------------- 1. the settings are the farm worker's
def between(text, a, b):
    return [ln.strip() for ln in text.split(a, 1)[1].split(b, 1)[0].splitlines() if ln.strip()]


mine = between((tree / 'kit/qc/again.py').read_text(), '# as the farm\'s worker\n', '# end\n')
theirs = between((c2vtree.find('pworker.py', tree)).read_text(), 'def open_group(gi):', 'STATE.update(')
at = [theirs.index(ln) for ln in mine]                 # every line is there ...
assert len(mine) >= 9 and at == sorted(at), (mine, at)    # ... in the worker's order
settings = [ln for ln in theirs if ln.startswith('r.') and '=' in ln]
assert settings == mine, 'pworker.open_group() sets something that kit/qc/again.py does not: %s' % [ln for ln in settings if ln not in mine]
print('settings: the %d render settings of pworker.open_group() are the ones of kit/qc/again.py' % len(mine))

# ---------------------------------------------------------------- the farm: two shots, rendered by the real worker
(tmp / 'setup.py').write_text('''
import bpy, sys
out = sys.argv[sys.argv.index('--') + 1]
def shot(name, keys, dark=None):
    bpy.ops.wm.read_factory_settings(use_empty=False)            # the cube, the camera and the lamp of a new file
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 4
    sc.cycles.use_denoising = False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = %d, %d, 100
    sc.frame_start, sc.frame_end = 1, %d
    cube = bpy.data.objects['Cube']
    for frame, x in keys:
        cube.location.x = x
        cube.keyframe_insert('location', index=0, frame=frame)
    if dark:                                                     # nothing is lit and nothing is seen at this frame
        sc.world = None
        for o in bpy.data.objects:
            if o.type != 'CAMERA':
                for frame, hidden in ((dark - 1, False), (dark, True), (dark + 1, False)):
                    o.hide_render = hidden
                    o.keyframe_insert('hide_render', frame=frame)
    bpy.ops.wm.save_as_mainfile(filepath=out + '/' + name)
shot('scene_s1.blend', [(1, -1.6), (%d, 1.2)])
shot('scene_s2.blend', [(1, 1.4), (%d, -1.0)])
shot('scene_s3.blend', [(1, 0.0), (%d, 0.5)], dark=2)
''' % (RES[0], RES[1], N, N, N, N))
rc, out = blender('-P', str(tmp / 'setup.py'), '--', str(tmp))
assert rc == 0, out[-3000:]
groups, ci = [], 0
for gi, sid in enumerate(('S1', 'S2')):
    blend = tmp / ('scene_%s.blend' % sid.lower())
    groups.append(dict(sid=sid, blend=str(blend), expect_s=1.0, frames=N, length=N, pick=None, version=sid + 'a', sha256=sha(blend)))
    for k in range(0, N, 4):
        write(farm / 'todo' / fq.chunk_name(gi, ci, 4), dict(frames=[(gi + 1) * 1000 + f for f in range(k + 1, k + 5)], group=[gi, sid]))
        ci += 1
write(farm / 'plan.json', dict(groups=groups, created=time.time(), chunks=ci, lost=[]))
book = fp.Book(farm, groups, [(1.0, 'measured')] * 2, [(0, 2, 4), (2, 2, 4)])
write(farm / 'price.json', book.look())
write(farm / 'open', time.time())
write(run / 'config.json', dict(res=RES, frames=N))
write(run / 'sched.json', dict(script='sched.py'))
pin = subprocess.run([sys.executable, '-B', '-c', 'import sys, json\nfrom pathlib import Path\nsys.path.insert(0, sys.argv[1])\nimport c2vtree\nimport release\n'
                      'release.pin(Path(sys.argv[2]), json.loads(Path(sys.argv[2], "config.json").read_text()), "sched.py")',
                      str(harness), str(run)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
assert pin.returncode == 0, pin.stdout[-2000:]
(farm / 'workers/w1.hb').touch()
t0 = time.time()
rc, out = blender('-P', str(c2vtree.find('pworker.py', harness)), '--', '--farm', str(farm), '--wid', 'w1', '--deadline', str(time.time() + 600), '--idle', '4')
assert rc == 0 and 'nothing to do' in out, out[-4000:]
evidence.farm(farm / 'out', groups, RES)
first = {k: sha(farm / 'out' / ('%04d.png' % k)) for k in (1003, 2005, 2006)}
print('farm: the worker rendered %d frames in %.0f s' % (2 * N, time.time() - t0), flush=True)


# ---------------------------------------------------------------- 2. a sound frame rendered again is the same picture
def again(spec, name):
    write(tmp / name / 'spec.json', spec)
    return blender('-P', str(harness / 'kit/qc/again.py'), '--', str(tmp / name / 'spec.json'), str(tmp / name / 'frames'))


rc, out = again(dict(size=RES, frames=str(farm / 'out'), groups=[dict(index=0, sid='S1', blend=groups[0]['blend'], sha256=groups[0]['sha256'], frames=[3]),
                                       dict(index=1, sid='S2', blend=groups[1]['blend'], sha256=groups[1]['sha256'], frames=[5, 6])]), 'a')
assert rc == 0, out[-3000:]
for k, f, gi in ((1003, 3, 0), (2005, 5, 1), (2006, 6, 1)):
    rec, old = read(tmp / 'a' / 'frames' / ('%04d.json' % k)), read(farm / 'out' / ('%04d.json' % k))
    png = tmp / 'a' / 'frames' / ('%04d.png' % k)
    assert (rec['frame'], rec['shot'], rec['f'], rec['size'], rec['blend_sha256'], rec['qc_again']) == (k, groups[gi]['sid'], f, RES, groups[gi]['sha256'], True), rec
    assert rec['sha256'] == sha(png) and old['sha256'] == first[k], rec
    assert rec['against'] == dict(equal=True, mean=0.0, max=0.0, tile=0.0) and pixels(png) == pixels(farm / 'out' / ('%04d.png' % k)), \
        'frame %d rendered again is not the farm\'s picture: %s' % (k, rec['against'])
    assert rec['render_s'] > 0 and abs(rec['mean'] - old['mean']) < 1e-6 and qcact.same_picture(rec, old), (rec, old)
    same_file = rec['sha256'] == old['sha256']
listing = read(tmp / 'a' / 'frames' / 'again.json')
assert [x['frame'] for x in listing['frames']] == [1003, 2005, 2006] and listing['samples'] == 4 and not list((tmp / 'a' / 'frames').glob('part_*')), listing
print('again: three sound frames of two shots came back pixel for pixel as the farm rendered them (the files themselves are %s)' % ('the same bytes' if same_file else 'not the same bytes'))

# ---------------------------------------------------------------- 3. the whole path: a damaged frame is exchanged, a sound one is not
(tmp / 'damage.py').write_text('''
import bpy, sys
import numpy as np
src = sys.argv[sys.argv.index('--') + 1]
im = bpy.data.images.load(src)
w, h = im.size
px = np.empty(w * h * 4, np.float32)
im.pixels.foreach_get(px)
px = px.reshape(h, w, 4)
px[4:20, 8:40, :3] = 1.0                                          # a block of the picture went white
im.pixels.foreach_set(px.ravel())
im.filepath_raw, im.file_format = src, 'PNG'
im.save()
''')
sound = pixels(farm / 'out' / '1003.png')
rc, out = blender('-P', str(tmp / 'damage.py'), '--', str(farm / 'out' / '1003.png'))
assert rc == 0 and sha(farm / 'out' / '1003.png') != first[1003], out[-2000:]
write(farm / 'out' / '1003.json', dict(read(farm / 'out' / '1003.json'), sha256=sha(farm / 'out' / '1003.png')))
bad = sha(farm / 'out' / '1003.png')
evidence.farm(farm / 'out', groups, RES)                # the farm's check cannot see it: the receipt fits the picture
run2 = tmp / 'run2'                                    # the scheduler's side is a run of this tree (the farm above is pinned to the sandbox's copy, which its worker loads)
for d in ('q/done', 'q/run', 'q/todo', 's', 'tasks', 'stage', 'hand', 'lease'):
    (run2 / d).mkdir(parents=True, exist_ok=True)
write(run2 / 'config.json', dict(res=RES, frames=N))
write(run2 / 'sched.json', dict(script='sched.py'))
lib.release.pin(run2, read(run2 / 'config.json'), 'sched.py')
lib.C.RUN, lib.C.S, lib.C.Q = run2, run2 / 's', run2 / 'q'
lib.WARM = tmp / 'warm'
lib.WARM.mkdir()


class Off:
    @staticmethod
    def on(*a):
        return False


def consumer(name, files, cmd, **kw):
    """lib.code_task, and the task is carried out at once as a node would: its inputs, its mounts, its command (the
    Blender of the sandbox for `blender`, the sandbox's copy of the kit for ~/kit)."""
    d = lib.code_task(name, files, cmd, **kw)
    if (run2 / 'q' / 'done' / (name + '.json')).exists():
        return d
    assert name == qcact.AGAIN and kw['ngpu'] == 1, (name, kw)
    shutil.copytree(d / 'inputs', d / 'gen')
    (d / 'work').unlink()
    (d / 'work').symlink_to('gen')
    assert kw['ro'][-1] == '%s:frames' % (farm / 'out'), kw['ro']
    for ro in kw['ro']:
        path, rel = ro.split(':')
        (d / 'work' / rel).symlink_to(path)
    (d / 'kit').symlink_to(harness / 'kit')
    p = subprocess.run(['bash', '-c', cmd.replace(' -t 12 ', ' -t 4 ')], env=dict(__import__('os').environ, HOME=str(d)), capture_output=True, text=True, timeout=600)
    write(run2 / 'q' / 'done' / (name + '.json'), dict(name=name, rc=p.returncode, kind='cmd', generation='gen',
                                                              question=read(run2 / 'tasks' / (name + '.json'))['question']))
    assert p.returncode == 0, p.stderr[-800:] + (d / 'work/out/again.log').read_text()[-2500:]
    return d


QC = qcact.Scene(dict(RUN=run2, FARM=farm, HAND=run2 / 'hand', S=run2 / 's', CFG=dict(qc_act='act'), RX=RES[0], RY=RES[1], code_task=consumer, stage=None, log=note,
                      farm_evidence=lambda g: evidence.farm(farm / 'out', g, RES), REVISE=Off, LANES=Off))
found = [dict(id='Q001', kind='flash', verdict='unexplained', farm=[1003, 1003], shot='S1', shot_frames=[3, 3], **{'class': 'content'}),
         dict(id='Q002', kind='flash', verdict='unexplained', farm=[2005, 2005], shot='S2', shot_frames=[5, 5], **{'class': 'content'})]
rec = dict(left=[], spent=dict(frames_again=0))
assert QC.again(found, read(farm / 'plan.json'), qcact.settings(dict(qc_act='act')), rec) is True, (rec, said)
a = rec['again']
assert a['exchanged'] == [1003] and [(x['frame'], x['state']) for x in a['frames']] == [(1003, 'exchanged'), (2005, 'the same picture came back')] and rec['left'] == [], (rec, said)
row = a['frames'][0]
assert row['against']['equal'] is False and row['against']['tile'] > 20 and a['frames'][1]['against']['equal'] is True, a['frames']
assert sha(farm / 'out' / '1003.png') == row['now'] != bad and row['was'] == bad and pixels(farm / 'out' / '1003.png') == sound, 'the frame in the farm is the sound picture again'
assert sha(farm / 'qc-before' / '1003.png') == bad and read(farm / 'qc-before' / '1003.json')['sha256'] == bad, 'the damaged one is kept beside it'
assert read(farm / 'out' / '1003.json')['qc_again'] is True and sha(farm / 'out' / '2005.png') == first[2005] and not (farm / 'qc-before' / '2005.png').exists()
assert 'the same picture came back' in found[1]['again'] and 'again' not in found[0], found
evidence.farm(farm / 'out', groups, RES)
t = read(run2 / 'tasks' / 'qc_again.json')
assert t['ngpu'] == 1 and '--factory-startup' in t['cmd'] and '--python-exit-code 1' in t['cmd'], t
print('path: the damaged frame 1003 was rendered again and exchanged for the sound picture; frame 2005 came back the same and stayed')

# ---------------------------------------------------------------- 4. what is refused
rc, out = again(dict(size=RES, groups=[dict(index=0, sid='S1', blend=groups[0]['blend'], sha256='0' * 64, frames=[3])]), 'b')
assert rc != 0 and 'farm file changed: S1' in out and not list((tmp / 'b' / 'frames').glob('*.json')), out[-1500:]
dark = tmp / 'scene_s3.blend'
rc, out = again(dict(size=RES, groups=[dict(index=2, sid='S3', blend=str(dark), sha256=sha(dark), frames=[2, 3])]), 'c')
assert rc == 0, out[-3000:]
rows = {x['frame']: x for x in read(tmp / 'c' / 'frames' / 'again.json')['frames']}
assert 'black' in rows[3002].get('rejected', '') and not (tmp / 'c' / 'frames' / '3002.json').exists() and not (tmp / 'c' / 'frames' / '3002.png').exists(), rows
assert 'rejected' not in rows[3003] and (tmp / 'c' / 'frames' / '3003.json').exists(), rows
rc, out = again(dict(size=[RES[0] * 2, RES[1] * 2], groups=[dict(index=0, sid='S1', blend=groups[0]['blend'], sha256=groups[0]['sha256'], frames=[4])]), 'd')
assert rc == 0 and read(tmp / 'd' / 'frames' / 'again.json')['frames'][0].get('rejected') == 'wrong size' and not (tmp / 'd' / 'frames' / '1004.json').exists(), out[-1500:]
print('refused: a file that is not the plan\'s; a black frame and a frame of another size leave no receipt')
print('PASS')
