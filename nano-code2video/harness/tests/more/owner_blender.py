# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The stud left of the box belongs to S1 alone. Real builds, proofs and ID pixels on the CPU."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403
import evidence  # noqa: E402

s = module()
shots = scene(s, two=True)
for folder in (s.HAND, s.SET):
    write(folder / 'regions.json', [dict(id='BOX'), dict(id='STUD', only_shots=['S1'])])
with (s.SET / 'base.py').open('a') as f:
    f.write("""
original = build_base
def build_base():
    original()
    group = bpy.data.collections.new('PROXY_STUD')
    bpy.context.scene.collection.children.link(group)
    bpy.ops.mesh.primitive_cube_add(size=.4, location=(-1.4, 0, 0))
    group.objects.link(bpy.context.object)
""")
(s.SET / 'region_stud.py').write_text("""
import bpy
def build():
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.15, location=(-1.4, 0, 0))
    bpy.context.object.name = 'STUD_ball'
    bpy.context.object.data.materials.append(bpy.data.materials['bright'])
""")

# The whole set still loads in a set preview. An author's workspace has both modules even for S2.
build = s.SET / 'build.py'
blend(build, '--shot', 'S2', '--no-shot')
assert lib.read_json(s.SET / 'preview/build_report.json')['packages'][1]['status'] == 'loaded'
for shot in shots:
    sid = shot['id']
    out = root / sid
    shutil.copytree(s.SET, out)
    (out / ('shot_%s.py' % sid.lower())).write_text('def apply(): pass\n')
    blend(out / 'build.py', '--shot', sid, '--save')
    saved = out / ('scene_%s.blend' % sid.lower())
    blend(kit() / 'shotcheck.py', sid, 10, 256, 144, 'wide', 64, '--owner', src=saved)
    rep, check = evidence.lock(out, sid, shot['frames'], 256, 144, True)
    stud = rep['packages'][1]
    assert stud['status'] == ('loaded' if sid == 'S1' else 'outside shot') and stud['standins_removed'] == 1, stud
    assert check['timing']['samples'] == 64
    vis = check['visible']
    crops = vis['crops']
    assert set(crops) == {'crop_%s.png' % k for k in 'clrsb'}
    assert all(set(row) <= {'BOX', 'STUD'} and row['BOX'] > 0 for row in crops.values()), crops
    # The whole stud fits in the left crop and none of it in the centre or right.
    n = round(vis['by_package']['STUD']['pixel_share'] * 256 * 144)
    assert (n > 0) == (sid == 'S1') and crops['crop_l.png'].get('STUD', 0) == n, crops
    assert all('STUD' not in crops['crop_%s.png' % k] for k in 'crb'), crops
    print(sid, stud['status'], 'left crop', crops['crop_l.png'])
