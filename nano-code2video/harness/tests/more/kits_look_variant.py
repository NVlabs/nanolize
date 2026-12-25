# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The pass after the farm made by hand in the folder of a variant (`lookfarm.py apply RUN/variants/NAME`), which is
the command a failed pass advises. A variant has no contract and no `res` in its config: the size of its frames is in
its own plan.json, and it may be smaller than the scene it was made from.

The farm here is written by the test (three small EXR frames of a grey ramp that brightens, their pictures and
receipts), so nothing is rendered.

1. In a variant whose frames are smaller than the scene's, the hand pass finishes every frame, checks them with the
   variant's own size and puts them into farm/out; the farm's pictures go to farm/plain.
2. A variant whose plan names no size is refused before a picture is made, with the file that should say it.
3. A scene run (a contract with a resolution) is finished by the same command as before.

    python kits_look_variant.py TREE        exit 0 = pass       (Blender's Python; no Blender, no GPU)
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *      # noqa: E402,F401,F403  (root, tree, write, lib)

import numpy as np            # noqa: E402
import OpenImageIO as oiio    # noqa: E402
import evidence               # noqa: E402
sys.path.insert(0, str(tree / 'kit' / 'lensfilm'))
import lensfilm as lf         # noqa: E402

RES, N, SHA = [64, 36], 3, 'a' * 64            # the variant's frames; the scene it was made from has 128 x 72


def farm_of(folder):
    """A closed farm of one shot in FOLDER: EXR frames, the farm's own pictures and their receipts."""
    farm = folder / 'farm'
    for d in ('out', 'exr'):
        (farm / d).mkdir(parents=True)
    write(farm / 'plan.json', dict(groups=[dict(sid='S1', frames=N, length=N, pick=None, sha256=SHA)], look_after=True))
    write(farm / 'exr' / 'S1.json', dict(shot='S1', view={}, seed=7))
    ramp = np.linspace(0.02, 0.9, RES[0], dtype=np.float32)[None, :, None] * np.ones((RES[1], 1, 3), np.float32)
    for f in range(1, N + 1):
        st, lin = '%04d' % (1000 + f), ramp * (0.5 + 0.25 * f)
        spec = oiio.ImageSpec(RES[0], RES[1], 3, oiio.HALF)
        buf = oiio.ImageBuf(spec)
        buf.set_pixels(oiio.ROI(0, RES[0], 0, RES[1]), np.ascontiguousarray(lin))
        assert buf.write(str(farm / 'exr' / (st + '.exr'))), buf.geterror()
        lf.write_png(farm / 'out' / (st + '.png'), np.clip(lin * 255.0, 0, 255).astype(np.uint8))
        write(farm / 'out' / (st + '.json'), dict(frame=1000 + f, shot='S1', f=f, blend_sha256=SHA, size=RES,
                                                 sha256=evidence.digest(farm / 'out' / (st + '.png'))))
    return farm


def apply(folder):
    return subprocess.run([sys.executable, '-B', str(tree / 'lanework' / 'lookfarm.py'), 'apply', str(folder), '--look', 'none', '--jobs', '2'],
                          capture_output=True, text=True, timeout=300)


def pictures(folder):
    return {p.name: p.read_bytes() for p in sorted(Path(folder).glob('*.png')) if not p.name.startswith('.')}


def variant(name, plan):
    v = root / 'scene' / 'variants' / name
    v.mkdir(parents=True)
    write(v / 'config.json', dict(variant=name, src=str(tree), film_look='none'))
    write(v / 'ask.json', dict(name=name, run=str(root / 'scene'), mode='set', set=['weather=dry'], res=None))
    write(v / 'plan.json', dict(name=name, run=str(root / 'scene'), **plan))
    return v, farm_of(v)


# the scene the variants were made from is larger: its size must never be taken for theirs
write(root / 'scene' / 'config.json', dict(res=[128, 72], frames=N))
(root / 'scene' / 'hand').mkdir(parents=True)
write(root / 'scene' / 'hand' / 'contracts.json', dict(resolution=[128, 72], shots=[dict(id='S1', frames=N)]))

# ---------------------------------------------------------------- 1. a variant: its own size, from its own plan
v, farm = variant('dry', dict(resolution=RES, source_resolution=[128, 72]))
mine = pictures(farm / 'out')
p = apply(v)
assert p.returncode == 0, p.stdout[-1500:] + p.stderr[-2500:]
rec = lib.read_json(farm / 'look.json')
assert rec['state'] == 'applied' and rec['task'] == 'by hand' and rec['frames'] == N and rec['neutral'] is True, rec
assert pictures(farm / 'plain') == mine, 'the farm\'s own pictures are kept, in farm/plain'
done = pictures(farm / 'out')
assert sorted(done) == sorted(mine) and all(done[n] != mine[n] for n in mine), 'farm/out holds the finished pictures'
evidence.farm(farm / 'out', lib.read_json(farm / 'plan.json')['groups'], RES)
assert all(lib.read_json(farm / 'out' / (Path(n).stem + '.json'))['look_id'] == rec['look_id'] for n in done)
print('by hand in a variant: %d frames of %s finished and checked with the variant\'s own size' % (N, RES))

# ---------------------------------------------------------------- 2. no size in the variant's plan: refused before any work
w, farm2 = variant('bare', dict(source_resolution=[128, 72]))
before = pictures(farm2 / 'out')
p = apply(w)
assert p.returncode != 0 and 'plan.json' in p.stderr and 'nothing was done' in p.stderr and 'Traceback' not in p.stderr, p.stderr[-1500:]
assert pictures(farm2 / 'out') == before and not (farm2 / 'look.json').exists() and not list(farm2.glob('byhand_*')), sorted(q.name for q in farm2.iterdir())
print('by hand in a variant without a size: refused before a picture was made')

# ---------------------------------------------------------------- 3. a scene run: as before
s = root / 'kettle'
s.mkdir()
write(s / 'config.json', dict(frames=N, film_look='none'))
(s / 'hand').mkdir()
write(s / 'hand' / 'contracts.json', dict(resolution=RES, shots=[dict(id='S1', frames=N)]))
farm3 = farm_of(s)
p = apply(s)
assert p.returncode == 0, p.stdout[-1500:] + p.stderr[-2500:]
assert lib.read_json(farm3 / 'look.json')['state'] == 'applied' and pictures(farm3 / 'out') == done, 'a scene run: the same pictures from the same frames'
print('by hand in a scene run: as before')
