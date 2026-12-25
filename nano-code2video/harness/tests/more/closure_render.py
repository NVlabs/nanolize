# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The frames of the look at a finish, rendered: real Blender on a CPU (the fixture of tests/core), no model, no GPU.

The scheduler's own hook (sched.CLOSURE) starts the look at a finish, its task is run as a node runs it (the
command as it was written, the two folders as they are mounted, kit/closure_frames.py), and the look goes on with
what the task left. What must hold:

1. the task renders the frames the elements were judged on, from the file as it was and from the finished file,
   at the film's size whatever size the files were saved with, and the result is admitted as evidence;
2. like is compared with like: a finish that changes nothing gives, frame by frame, the picture of the file as it
   was, and the cut-outs of the two sides are the same; another frame is another picture;
3. a finish that darkens the picture gives another picture of the same frame;
4. the cut-outs the judges get are cut from those frames, and with every judge passing the look ends with nothing
   worse and both sides examined;
5. a finished file whose camera changes inside the shot is not rendered: the task fails, no judge is asked, and
   every element is told as not verified in that finish.
"""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

import closure  # noqa: E402
import pilots  # noqa: E402

s = module()
lib.pace = lambda: None
s.CFG.update(closure='act', closure_wait_min=5)
h = s.CLOSURE
RX, RY = s.RX, s.RY
write(s.HAND / 'contracts.json', dict(shots=[dict(id='S1', frames=12, size='close')], resolution=[RX, RY], fps=24))

# A shot of twelve frames: a bright box crosses the picture under a camera that looks down. The file is saved with
# another size than the film's. argv: the file, the exposure of the view, 1 for a second camera from frame 6 on.
MAKE = root / 'make.py'
MAKE.write_text("""
import bpy, sys
a = sys.argv[sys.argv.index('--') + 1:]
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
sc.render.engine = 'CYCLES'
sc.cycles.samples = 2
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 64, 64
sc.view_settings.view_transform = 'Standard'
sc.view_settings.exposure = float(a[1])
sc.world = bpy.data.worlds.new('sky')
sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0.2, 0.2, 0.2, 1)
cams = []
for name in ('CAM_A', 'CAM_B'):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    sc.collection.objects.link(cam)
    cam.location.z = 8
    cams.append(cam)
sc.camera = cams[0]
bpy.ops.mesh.primitive_cube_add(size=1.5)
box = bpy.context.object
mat = bpy.data.materials.new('bright')
mat.use_nodes = True
node = mat.node_tree.nodes['Principled BSDF']
node.inputs['Emission Color'].default_value = (1, 1, 1, 1)
node.inputs['Emission Strength'].default_value = 1
box.data.materials.append(mat)
sc.frame_start, sc.frame_end = 1, 12
box.location.x = -2.0
box.keyframe_insert('location', frame=1)
box.location.x = 2.0
box.keyframe_insert('location', frame=12)
if a[2] == '1':
    for frame, cam in ((1, cams[0]), (6, cams[1])):
        m = sc.timeline_markers.new('F%d' % frame, frame=frame)
        m.camera = cam
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=a[0])
""")


def folder(task):
    d = run / 's' / task / 'work/out'
    (d / 'check').mkdir(parents=True)
    return d


lock = folder('lock_S1a')                           # the delivered version: closure.tag_of reads the task's name
blend(MAKE, lock / 'scene_s1.blend', 0, 0)
fins = {}
for name, exposure, cut in (('same', 0, 0), ('dark', -2, 0), ('cut', 0, 1)):
    fins[name] = folder('lk_S1_' + name) / 'scene_s1.blend'
    if name == 'same':
        shutil.copyfile(lock / 'scene_s1.blend', fins[name])        # a finish that changes nothing
    else:
        blend(MAKE, fins[name], exposure, cut)

# What the look at the delivered version left: two elements, each judged by every judge on its own frame.
ELS = dict(t0=(3, [.05, .3, .45, .7], 'the box on the left'), t1=(9, [.55, .3, .95, .7], 'the box on the right'))
votes = {fam: dict(answered=3, fail=0) for fam in pilots.families(s.CFG)}
d = pilots.load(run)
d['looks']['S1a'] = dict(shot='S1', close={k: dict(what=what, kind='contact', named='contact', level='none', findings=[], status='examined',
                                                   frame=frame, votes=votes) for k, (frame, box, what) in ELS.items()})
pilots.write(pilots.state_file(run, 'S1', 'S1a'), dict(tag='S1a', sid='S1', frames=12, targets=[], elements=[
    dict(k=k, kind='contact', named='contact', source='tag', what=what, frame=frame, box=box, frames=None) for k, (frame, box, what) in sorted(ELS.items())]))
pilots.save(run, d)
before = dict(dir=str(lock), blend=str(lock / 'scene_s1.blend'))


def pixels(p):
    return subprocess.check_output([ff, '-v', 'error', '-i', str(p), '-f', 'rawvideo', '-pix_fmt', 'gray', '-threads', '1', '-'])


def differ(a, b):
    """Mean difference of two pictures, in levels of 255."""
    x, y = pixels(a), pixels(b)
    assert len(x) == len(y) and x, (a, b, len(x), len(y))
    return sum(abs(p - q) for p, q in zip(x, y)) / len(x)


def render(finish, ok=True):
    """The look at a finish of S1 up to its render task, and the task run as a node runs it. Returns the state,
    the folder of what the task left and what the two Blenders said."""
    st = h.finish_begin('S1', before, finish, str(fins[finish]))
    assert st['stage'] == 'rendering' and st['render'] == 'closer_S1a_' + finish and st['render_frames'] == [3, 9], st
    task = lib.read_json(run / 'tasks' / (st['render'] + '.json'))
    assert task['ro'] == ['%s:asis' % lock, '%s:finish' % fins[finish].parent] and task.get('excl') is True, task
    out = execute(s.S / st['render'], ok=ok)
    said = '\n'.join(p.read_text(errors='replace')[-1500:] for p in sorted(out.glob('log_*.txt')))
    return st, out, said


def step(finish, answer=None):
    """One step of the look; the judges are written down, not asked. Returns (what the step returned, the judges asked)."""
    asked = []
    with patch.object(pilots, 'asker', lambda: lambda name, question, pictures, schema, **kw: asked.append((name, pictures))), \
            patch.object(pilots, 'unasked', lambda name: False), patch.object(pilots, 'checked_ballot', lambda run, name, *a: answer):
        return h.finish_step('S1', finish), asked


# ---------------------------------------------------------------- 1, 2. a finish that changes nothing
st, out, said = render('same')
for side in ('asis', 'finish'):
    rep = lib.read_json(out / side / 'frames.json')
    assert rep['frames'] == [3, 9] and sorted(rep['seconds']) == ['3', '9'] and rep['gpu'], (side, rep)
    assert sorted(p.name for p in (out / side).glob('*.png')) == ['f0003.png', 'f0009.png'], (side, said)
assert h.frames_of(out, st) == dict(asis=str(out / 'asis'), finish=str(out / 'finish'))     # whole pictures of the film's size
for frame in (3, 9):
    same = differ(out / 'asis' / ('f%04d.png' % frame), out / 'finish' / ('f%04d.png' % frame))
    assert same < 0.05, ('the same file, rendered alike, must give the same picture', frame, same)
moved = differ(out / 'asis/f0003.png', out / 'asis/f0009.png')
assert moved > 1, ('frame 3 and frame 9 are the same picture: the frame was not set', moved)

# ---------------------------------------------------------------- 4. the look goes on with what the task left
done, asked = step('same')
st = closure.read(h.finish_file('S1', 'same'))
seats_each = len(pilots.families(s.CFG)) * int(s.CFG.get('pilot_close_judges', 3))
assert done is False and st['stage'] == 'asked', st
assert all(Path(st['pictures'][side]).samefile(out / side) for side in ('asis', 'finish')), st['pictures']
assert len(asked) == 2 * 2 * seats_each, [n for n, _ in asked]
assert sorted({n.split('_')[0] for n, _ in asked}) == ['closea', 'closef']
for e in st['elements']:
    assert not e.get('error') and len(e['judges']) == 2 * seats_each, e
    for field in ('picture', 'control'):
        assert Path(e[field]).is_file() and pixels(e[field]), (e['k'], field)
    assert differ(e['picture'], e['control']) < 0.05, ('the cut-outs of a finish that changes nothing differ', e['k'])
    for frame in (3, 9):                            # the cut-out is the element's box in its own frame, not in the other one
        pilots.crop(ff, out / 'finish' / ('f%04d.png' % frame), root / 'own.png', e['box'])
        apart = differ(root / 'own.png', e['picture'])
        assert (apart == 0) if frame == e['frame'] else (apart > 1), (e['k'], e['frame'], frame, apart)
done, _ = step('same', answer=dict(accept='pass', reason='none', checks=[]))
st = closure.read(h.finish_file('S1', 'same'))
assert done is True and st['stage'] == 'done' and st['worse'] == [] and st['open'] == 0, st
assert all(closure.seats(st[side][k]) == (seats_each, 0) for side in ('after', 'control') for k in ELS), (st['after'], st['control'])

# ---------------------------------------------------------------- 3. a finish that darkens the picture
st, out, said = render('dark')
for frame in (3, 9):
    dark = differ(out / 'asis' / ('f%04d.png' % frame), out / 'finish' / ('f%04d.png' % frame))
    assert dark > 5, ('a darker finish gives the same picture', frame, dark)

# ---------------------------------------------------------------- 5. a finished file that cannot be rendered
st, out, said = render('cut', ok=False)
assert 'camera changed at frame 9' in said, said[-1500:]
assert sorted(p.name for p in (out / 'asis').glob('*.png')) == ['f0003.png', 'f0009.png']       # the file as it was came first, and whole
done, asked = step('cut')
st = closure.read(h.finish_file('S1', 'cut'))
assert done is True and asked == [] and st['stage'] == 'done' and 'were not rendered' in st['why'], st
closure.finish_items(run, st)
left = {x['id']: (x['state'], x['by'], x['why'], x['version']) for x in closure.items(run, source='unverified')}
assert left == {'unverified:S1:finish_%s' % k: ('left', 'closure', st['why'], 'S1a+cut') for k in ELS}, left
assert closure.tally(run)['open'] == 0

print('PASS the look at a finish: frames 3 and 9 of both files at %dx%d, like with like (%.3f levels apart at most), '
      'a darker finish %.1f levels apart, a file that cannot be rendered is told' % (RX, RY, same, dark))
