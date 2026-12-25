# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The first camera pass survives an interruption with exactly its original inputs, and a failed one stops the scene."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *

s = module()
sys.path[:0] = [str(tree / 'kit'), str(tree / 'kit/lensfilm')]
import lensfilm
import lookfarm
import numpy as np
import OpenImageIO as oiio
import evidence

oiio.attribute('threads', 1)
farm = run / 'farm'
for sub in ('out', 'exr'):
    (farm / sub).mkdir(parents=True, exist_ok=True)
cfg = dict(film_look='none', film_look_jobs=1)
res = [256, 144]
write(farm / 'plan.json', dict(groups=[dict(sha256='xx', sid='S1', frames=3)]))
sidecar = farm / 'exr/S1.json'
write(sidecar, dict(shot='S1', view=lensfilm.VIEW, camlike=dict(fps=24, kind='action')))


def frame(f):
    st = str(1000 + f)
    a = np.zeros((144, 256, 3), np.float32)
    a[:, 128:] = .25
    a[:, :128] = .1
    buf = oiio.ImageBuf(oiio.ImageSpec(256, 144, 3, oiio.HALF))
    buf.set_pixels(oiio.ROI(0, 256, 0, 144), a)
    assert buf.write(str(farm / 'exr' / (st + '.exr')))
    png = farm / 'out' / (st + '.png')
    lensfilm.write_png(png, np.uint8(a * 255))
    write(png.with_suffix('.json'), dict(frame=1000 + f, shot='S1', f=f, blend_sha256='xx', size=res, sha256=evidence.digest(png)))


ran = []


def wait(names):
    for n in names:
        if not (run / 'q/done' / (n + '.json')).exists():
            ran.append(n)
            execute(run / 's' / n)
    return lib.wait(names)


def stop(names):
    assert wait(names)[names[0]]['rc'] == 0
    raise KeyboardInterrupt()


def changed(settings):
    try:
        lookfarm.apply(run, farm, settings, res, wait=wait)
    except lib.QuestionChanged:
        return
    raise AssertionError('changed camera input accepted')


def fail(names):
    return {names[0]: dict(rc=1)}


for f in (1, 2, 3):
    frame(f)
# a pass that fails stops the scene: the film is not made from frames no camera finished, and the next start tries again
before = evidence.digest(farm / 'out/1001.png')
try:
    lookfarm.apply(run, farm, cfg, res, wait=fail)
    raise AssertionError('a film without its camera was let through')
except RuntimeError as e:
    assert 'no camera finished' in str(e), e
assert lib.read_json(farm / 'look.json')['state'] == 'failed' and evidence.digest(farm / 'out/1001.png') == before


class Waits(RuntimeError):
    pass


try:                                                      # the scheduler passes its own error: the scene waits, it has not failed
    lookfarm.apply(run, farm, cfg, res, wait=fail, refuse=Waits)
    raise AssertionError('a film without its camera was let through')
except Waits as e:
    assert 'no camera finished' in str(e), e
try:
    lookfarm.apply(run, farm, cfg, res, wait=stop)
except KeyboardInterrupt:
    pass
assert len(ran) == 1
for src in (sidecar, farm / 'exr/1001.exr'):
    original = src.read_bytes()
    src.write_bytes(original + b' ')
    changed(cfg)
    src.write_bytes(original)
changed(dict(cfg, film_look_camera='dash'))
changed(dict(cfg, film_look_jobs=2))
frame(0)
rec = lookfarm.apply(run, farm, cfg, res, wait=wait)
assert rec['state'] == 'applied' and rec['frames'] == 3 and len(ran) == 1
changed(dict(cfg, film_look_camera='phone'))
original_replace = os.replace


def interrupt(src, dst, *args, **kw):
    result = original_replace(src, dst, *args, **kw)
    if Path(dst) == farm / 'out/1000.png':
        raise KeyboardInterrupt()
    return result


os.replace = interrupt
try:
    lookfarm.more(run, farm, cfg, res, wait=wait)
    raise AssertionError('never reached the late swap')
except KeyboardInterrupt:
    pass
finally:
    os.replace = original_replace
rec = lookfarm.apply(run, farm, cfg, res, wait=wait)
assert lib.read_json(farm / 'out/1000.json')['sha256'] == evidence.digest(farm / 'out/1000.png')
assert rec['frames'] == 4 and len(ran) == 2 and rec['later'][ran[-1]]['frames'] == 1
print('first three answered once, fourth frame finished separately')
