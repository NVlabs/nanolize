# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Two builds of the same code are the same scene, also where the code seeds its random numbers with hash() of a name
or walks a set of names (kit/samehash.py). Real Blender on a CPU, no model, no GPU. The subject is a loom: its
threads are seeded by their names, and its parts are placed in the order of a set.

1. Two builds of one shot, the build of every shot in a Blender of its own (--preview), and two builds of the hero
   mode's close shot: the same objects, in the same order, at the same places. The code sees a fixed salt, the paths Blender's Python always had and the options
   as they were given; nothing of the restart is left in its environment.
2. A build that fails still ends with an error, and a scene with settings still takes its `--set`.
3. A Python that keeps its salt all the same starts no third process: it says so and builds."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *  # noqa: E402,F401,F403
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _variant_util import blender, give_settings  # noqa: E402

s = module()
scene(s, True)
d = s.SET
(d / 'region_box.py').write_text("""
import bpy, json, os, random, sys
def build():
    parts = {'BOX_reed', 'BOX_heddle', 'BOX_shuttle', 'BOX_beam', 'BOX_treadle', 'BOX_batten', 'BOX_shed', 'BOX_warp'}
    for i, name in enumerate(parts):                # a set of names: its order is the order of their hashes
        rng = random.Random(hash(name))             # and a seed made from a name
        bpy.ops.mesh.primitive_cube_add(size=0.1, location=(rng.uniform(-1, 1), i * 0.1, rng.uniform(0, 1)))
        bpy.context.object.name = name
    seen = dict(made=[[o.name] + [round(x, 5) for x in o.location] for o in bpy.data.objects if o.name.startswith('BOX_')],
                salt=sys.flags.hash_randomization, path=[p for p in sys.path if 'blender' in p], options=sys.argv[sys.argv.index('--') + 1:],
                left=sorted(k for k in os.environ if k.startswith('C2V_SAMEHASH')))
    with open(os.path.join(os.environ['LOOM'], '%d.json' % os.getpid()), 'w') as f:
        json.dump(seen, f)
""")
(root / 'path.py').write_text("import sys, json\nprint('PATH ' + json.dumps([p for p in sys.path if 'blender' in p]))\n")
usual = json.loads(blender('--factory-startup', '-P', root / 'path.py').split('PATH ')[1].splitlines()[0])


def built(*args, script='build.py', ok=True, env=None):
    """What the builds that this command started saw, and what it printed."""
    folder = Path(tempfile.mkdtemp(dir=root))
    os.environ.update(LOOM=str(folder), **(env or {}))
    log = blender('--factory-startup', '-P', d / script, '--', *args, ok=ok, cwd=d.parent)
    for k in env or {}:
        os.environ.pop(k)
    return [json.loads(p.read_text()) for p in sorted(folder.glob('*.json'))], log


# ---------------------------------------------------------------- 1. the same scene
(one,), log = built('--shot', 'S1', '--no-shot', '--save')
(two,), _ = built('--shot', 'S1', '--no-shot', '--save')
assert len(one['made']) == 8 and one['made'] == two['made'], ('two builds of the same code are two scenes', one['made'][:3], two['made'][:3])
assert one['salt'] == 0 and one['options'] == ['--shot', 'S1', '--no-shot', '--save'] and one['left'] == [] and one['path'][-len(usual):] == usual, (one, usual)
assert log.count('BUILD base ok') <= 1 and (d / 'scene_s1.blend').exists(), log[-1500:]
every, log = built('--preview', '--width', 64, '--samples', 1, '--children', 2)
assert len(every) == 2 and all(x['made'] == one['made'] and x['salt'] == 0 for x in every), every
hero = root / 'close/out'
hero.mkdir(parents=True)
for p in (tree / 'hero/herobuild.py', tree / 'kit/samehash.py'):
    shutil.copyfile(p, hero / p.name)
(hero / 'cuda_setup.py').write_text('def enable_cuda(scene):\n    pass\n')
(hero / 'hero.py').write_text((d / 'region_box.py').read_text() + '    bpy.ops.object.camera_add()\n    bpy.context.object.name = "CAM"\n')
near = [built(script=hero / 'herobuild.py')[0][0] for _ in range(2)]
assert near[0]['made'] == near[1]['made'] == one['made'] and near[0]['salt'] == 0, near
print('a loom of 8 parts, seeded by their names: the same in two builds, in the Blenders of the preview and in the hero build', flush=True)

# ---------------------------------------------------------------- 3. a Python that keeps its salt
(kept,), log = built('--shot', 'S1', '--no-shot', env=dict(C2V_SAMEHASH='1'))
assert kept['salt'] == 1 and 'keeps its own salt for hash()' in log and kept['left'] == [], (kept, log[-800:])

# ---------------------------------------------------------------- 2. errors and settings
give_settings(d, kit())
write(d / 'contracts.json', dict(lib.read_json(d / 'contracts.json'), settings=dict(hour=15)))
(again,), log = built('--shot', 'S1', '--no-shot', '--set', 'hour=12')
assert again['made'] == one['made'] and again['salt'] == 0 and lib.read_json(d / 'preview/build_report.json')['settings']['given'] == {'hour': 12}, log[-800:]
built('--no-such-option', ok=False)
k = kit()                                           # a run's own kit from before there was a samehash.py: the build goes on, and says so
text = (k / 'build.py').read_text()
(k / 'build.py').write_text(text.replace('import samehash  # noqa: E402\nsamehash.start()', 'pass'))
(k / 'samehash.py').rename(k / 'samehash.aside')
(old,), log = built('--shot', 'S1', '--no-shot', '--set', 'hour=12')
assert old['salt'] == 1 and 'BUILD note: the kit has no samehash.py' in log, (old['salt'], log[-800:])
print('same_hash ok')
