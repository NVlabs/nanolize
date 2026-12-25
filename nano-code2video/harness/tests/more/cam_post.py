# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""After the farm a shot that is filmed by a small camera (kit/camlike.py) gets that camera's exposure, metered on
its scene-linear frames, and that camera's processing; every other shot, and every look that names no camera, is
finished exactly as before and keeps its look id.

    python cam_post.py TREE        exit 0 = pass          (run with Blender's Python: numpy, OpenImageIO, PyOpenColorIO)
"""
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
for p in (tree, tree / 'kit', tree / 'kit' / 'lensfilm'):
    sys.path.insert(0, str(p))
import lensfilm as lf  # noqa: E402
import camlike as cl  # noqa: E402
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lookfarm  # noqa: E402
import OpenImageIO as oiio  # noqa: E402

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
W, H, FPS = 160, 90, 24.0
VIEW = dict(display='sRGB', view_transform='Standard', look='None', exposure=0.0, gamma=1.0)
rng = np.random.default_rng(3)
DARK, BRIGHT = 0.02, 1.5            # a shed and the day outside: six stops apart


def frame(level, f):
    """A scene-linear frame: a field at LEVEL with a little structure, and a thin bright line that moves with F."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a = np.empty((H, W, 3), np.float32)
    a[:] = level * (0.7 + 0.6 * xx / W)[:, :, None] * np.array([1.0, 0.95, 0.85], np.float32)
    a[:, (7 * f) % W] *= 3.0
    return a


def write_exr(path, a):
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], 3, oiio.HALF)
    spec.attribute('compression', 'zip')
    buf = oiio.ImageBuf(spec)
    buf.set_pixels(oiio.ROI(0, a.shape[1], 0, a.shape[0]), a)
    assert buf.write(str(path)), buf.geterror()


def record(kind, **over):
    """What camlike.apply() leaves in a shot's file, as far as the pass reads it."""
    p = cl.preset(kind, **over)
    return dict(kind=kind, fps=FPS, exposure=dict(p['exposure'], stops=list(p['exposure']['stops'])), process=p['process'], shutter=dict(gain=1.0))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---- the farm's folders: shot S1 (a camera in its file) dark, bright for two seconds, dark; shot S2 (no camera)
N = 96
level = lambda f: BRIGHT if 25 <= f <= 72 else DARK              # noqa: E731
farm = root / 'run' / 'farm'
exr, out = farm / 'exr', farm / 'out'
exr.mkdir(parents=True)
out.mkdir()
plan = dict(groups=[dict(sid='S1', frames=N, sha256='a'), dict(sid='S2', frames=3, sha256='b')])
(farm / 'plan.json').write_text(json.dumps(plan))
for f in range(1, N + 1):
    write_exr(exr / ('%04d.exr' % (1000 + f)), frame(level(f), f))
for f in range(1, 4):
    write_exr(exr / ('%04d.exr' % (2000 + f)), frame(0.3, f))
(exr / 'S1.json').write_text(json.dumps(dict(shot='S1', view=VIEW, seed=5, camlike=record('action'))))
(exr / 'S2.json').write_text(json.dumps(dict(shot='S2', view=VIEW, seed=6)))

# ---- a look without a camera is the look it was: the same object, the same id, the same record key
plain = lf.load_look(None)
assert 'camera' not in plain and set(plain) == set(lf.PARAMS) and lf.look_id(plain) == lf.look_id(lf.load_look('{}')) == lf.look_id(lf.load_look({'camera': None}))
named = lf.load_look('{"camera": "dash"}')
assert named['camera'] == 'dash' and lf.is_neutral(named) and lf.look_id(named) != lf.look_id(plain)
assert lf.camera_of(plain, dict(shot='S2')) is None and lf.camera_of(plain, json.loads((exr / 'S1.json').read_text()))['kind'] == 'action'
assert lf.camera_of(named, dict(shot='S2'))['kind'] == 'dash' and lf.camera_of(lf.load_look({'camera': 'off'}), json.loads((exr / 'S1.json').read_text())) is None
text = json.dumps(dict(vignette=dict(amount=0.2)), sort_keys=True)
assert lookfarm.camera(text, {}) is text and lookfarm.camera(None, dict(film_look='none')) is None, 'without the key the look text is untouched'
assert json.loads(lookfarm.camera(text, dict(film_look_camera='phone'))) == dict(vignette=dict(amount=0.2), camera='phone')
assert json.loads(lookfarm.camera(None, dict(film_look_camera='off'))) == dict(camera='off')
assert lookfarm._key(lookfarm.camera(text, {}), plan) == lookfarm._key(text, plan) != lookfarm._key(lookfarm.camera(text, dict(film_look_camera='off')), plan)

# ---- the whole pass
done = {r['shot']: r for r in lf.run(root / 'run', plain, jobs=2, out=root / 'full', reports=root / 'full')}
s1, s2 = done['S1'], done['S2']
assert s2['neutral'] is True and 'camera' not in s2 and all('stops' not in r for r in s2['frames'])
for f in range(1, 4):                                             # the shot without a camera: the display transform and nothing else
    want = lf.to8(lf.display(lf.read_exr(exr / ('%04d.exr' % (2000 + f))), VIEW))
    assert np.array_equal(lf.read_png(root / 'full' / ('%04d.png' % (2000 + f))), want), 'a shot without a camera was changed'
assert s1['neutral'] is False and s1['camera']['kind'] == 'action' and s1['camera']['by'] == 'shot' and s1['camera']['frames'] == N
stops = {r['frame'] - 1000: r['stops'] for r in s1['frames']}
ex = cl.KINDS['action']['exposure']
assert len(stops) == N and stops[1] == 3.0 == stops[25], 'in the dark the camera is at the end of its range, and it has not moved on the first bright frame'
assert all(stops[f + 1] <= stops[f] for f in range(25, 72)) and all(stops[f + 1] >= stops[f] for f in range(73, N)), 'the exposure follows the picture'
t63 = next(f for f in range(26, 73) if stops[f] <= 3.0 - 6.0 * (1 - math.exp(-1)) + 1e-9) - 25
assert abs(t63 / FPS - ex['tau_bright']) <= 1.5 / FPS, ('time constant after the farm', t63 / FPS)
assert abs(stops[72] - math.log2(0.18 / float(cl.small(frame(BRIGHT, 72)).mean()))) < 0.25, ('at rest on the bright picture', stops[72])
assert abs(stops[73] - stops[72]) <= ex['step'] and stops[N] > stops[72] + 2.5 and stops[N] <= 3.0, 'back in the dark it opens again, more slowly'
assert s1['camera']['largest_step'] <= 6.0 * (1 - math.exp(-1 / (FPS * ex['tau_bright']))) + ex['step'] + 1e-6, 'no step a camera would not show'
mean = {r['frame'] - 1000: r['mean'] for r in s1['frames']}
assert mean[26] > 0.93, ('the first bright frames are white: the camera is still open for the dark', mean[26])
assert 0.3 < mean[70] < 0.62 and mean[70] < mean[34] < mean[26], 'then the picture comes down to a normal exposure'
assert 0.2 < mean[10] < 0.55 and mean[10] > 2 * float(lf.to8(lf.display(frame(DARK, 10), VIEW)).mean()) / 255, 'the dark part is lifted'
assert mean[74] < 0.05 and mean[N] > 4 * mean[74], 'after the bright part the dark is first black, then lifted again'

# ---- frames that are finished later get the exposure of the whole shot, and the same bytes
later = {r['shot']: r for r in lf.run(root / 'run', plain, jobs=1, out=root / 'part', reports=root / 'part', only=['1030', '1031', '1080'])}['S1']
assert [r['frame'] for r in later['frames']] == [1030, 1031, 1080] and [r['stops'] for r in later['frames']] == [stops[30], stops[31], stops[80]]
for n in ('1030', '1031', '1080'):
    assert sha(root / 'part' / (n + '.png')) == sha(root / 'full' / (n + '.png')), 'a frame finished later differs from the same frame of the pass'
rec = json.loads((root / 'full' / '1030.json').read_text())
assert rec['look_id'] == lf.look_id(plain) and rec['shot'] == 'S1' and rec['f'] == 30

# ---- extra frames before the shot (handle) do not change the shot's own frames
for f in (-1, 0):
    write_exr(exr / ('%04d.exr' % (1000 + f)), frame(BRIGHT, f))
(out / '0999.json').write_text(json.dumps(dict(frame=999, shot='S1', f=-1)))
(out / '1000.json').write_text(json.dumps(dict(frame=1000, shot='S1', f=0)))
for f in range(1, N + 1):
    (out / ('%04d.json' % (1000 + f))).write_text(json.dumps(dict(frame=1000 + f, shot='S1', f=f)))
for f in range(1, 4):
    (out / ('%04d.json' % (2000 + f))).write_text(json.dumps(dict(frame=2000 + f, shot='S2', f=f)))
more = {r['shot']: r for r in lf.run(root / 'run', plain, jobs=2, out=root / 'more', reports=root / 'more')}['S1']
got = {r['frame'] - 1000: r['stops'] for r in more['frames']}
assert len(got) == N + 2 and all(got[f] == stops[f] for f in range(1, N + 1)), 'extra frames changed the exposure of the shot'
assert got[0] <= got[1] and got[-1] <= got[0] and more['camera']['anchor'] == 1, 'before the shot the camera comes from the bright picture it was shown'

# ---- the config can switch the camera off, or name one for every shot
off = {r['shot']: r for r in lf.run(root / 'run', lf.load_look({'camera': 'off'}), jobs=1, out=root / 'off', reports=root / 'off', only=['1030'])}['S1']
assert off['neutral'] is True and 'camera' not in off
assert np.array_equal(lf.read_png(root / 'off' / '1030.png'), lf.to8(lf.display(lf.read_exr(exr / '1030.exr'), VIEW)))
every = {r['shot']: r for r in lf.run(root / 'run', lf.load_look({'camera': 'security'}), jobs=1, out=root / 'every', reports=root / 'every',
                                      only=['1030', '2002'])}
assert every['S1']['camera']['kind'] == 'security' and every['S1']['camera']['by'] == 'look' and every['S2']['camera']['kind'] == 'security'

# ---- one frame, piece by piece
lin = frame(0.18, 3)
quiet = dict(cl.after(dict(kind='action', process=dict.fromkeys(cl.KINDS['action']['process'], 0.0)), None))
quiet['process'].update(grain_px=1.0, saturation=1.0, contrast=1.0)
for st in (-2.0, 0.0, 1.5):                                       # the exposure is a gain on the light, before the display transform
    a = cl.finish(lin, quiet, st, VIEW, seed=1, frame=1).astype(np.int16)
    b = lf.to8(lf.display(lin * np.float32(2.0 ** st), VIEW)).astype(np.int16)
    assert np.abs(a - b).max() <= 1, ('exposure alone', st, int(np.abs(a - b).max()))
assert np.array_equal(cl.finish(lin, quiet, 0.5, VIEW, seed=1, frame=1), cl.finish(lin, quiet, 0.5, VIEW, seed=1, frame=1))
cam = cl.after('action', None)
one, two = cl.finish(lin, cam, 0.0, VIEW, seed=9, frame=4), cl.finish(lin, cam, 0.0, VIEW, seed=9, frame=4)
assert np.array_equal(one, two) and not np.array_equal(one, cl.finish(lin, cam, 0.0, VIEW, seed=9, frame=5)), 'the same frame is the same picture, another frame has other noise'


def only(**kw):
    c = json.loads(json.dumps(quiet))
    c['process'].update(kw)
    return c


def flat(level):
    return np.full((H, W, 3), level, np.float32)


def noise_at(level, gain=1.0, stops=0.0):
    """Noise of a flat field, in scene-linear terms relative to its level: read back through the display curve."""
    c = dict(only(noise=0.012, floor=0.001), gain=gain)
    d = cl.finish(flat(level), c, stops, VIEW, seed=2, frame=1).astype(np.float64) / 255.0
    back = np.where(d <= 0.04045, d / 12.92, ((d + 0.055) / 1.055) ** 2.4)[:, :, 1]
    return float(back.std() / max(back.mean(), 1e-9))


assert noise_at(0.01) > 2.5 * noise_at(0.18) > 0, ('noise grows in the shadows', noise_at(0.01), noise_at(0.18))
assert noise_at(0.01, gain=8.0) > 2.0 * noise_at(0.01), 'noise grows with the gain of a dim scene'
assert abs(noise_at(0.18) - 0.012) < 0.006, ('the stated noise at mid-grey', noise_at(0.18))
assert abs(noise_at(0.02, stops=3.0) - noise_at(0.02)) < 0.25 * noise_at(0.02), 'the exposure lifts the noise with the picture'
black = cl.finish(flat(0.0), only(noise=0.012, floor=0.002), 3.0, VIEW, seed=2, frame=1)
assert black.mean() > 1.0 and black.min() == 0, 'black is lifted by its noise, not by an offset'
hi = [float(cl.finish(flat(v), only(shoulder=0.72), 0.0, VIEW, seed=2, frame=1).mean()) for v in (0.3, 0.6, 0.72, 0.9, 1.1, 4.0, 40.0)]
lo = [float(cl.finish(flat(v), quiet, 0.0, VIEW, seed=2, frame=1).mean()) for v in (0.3, 0.6, 0.72, 0.9, 1.1, 4.0, 40.0)]
assert hi[:3] == lo[:3] and all(a <= b + 1e-9 for a, b in zip(hi, hi[1:])) and hi[3] < lo[3] and hi[4] < 253 and lo[4] == 255 and hi[-1] >= 254, (
    'under the shoulder nothing changes, over it the picture rolls off to white instead of clipping', hi, lo)
sky = np.empty((H, W, 3), np.float32)
sky[:] = (0.9, 1.6, 3.0)                                          # a bright blue: clipped channel by channel it would turn cyan
d = cl.finish(sky, only(shoulder=0.72), 0.0, VIEW, seed=2, frame=1).astype(np.float64).mean((0, 1))
assert d.min() > 250, ('a bright colour goes to white, not to the colour of the channels that clip first', d)
lamp = flat(0.02)
lamp[40:50, 75:85] = 60.0
g = cl.finish(lamp, only(bloom=0.05, veil=0.035), 0.0, VIEW, seed=2, frame=1).astype(np.float64)
p0 = cl.finish(lamp, quiet, 0.0, VIEW, seed=2, frame=1).astype(np.float64)
assert g[45, 95].mean() > p0[45, 95].mean() + 3 and g[45, 110].mean() > p0[45, 110].mean() + 3, 'light spreads round a lamp and lifts the dark beside it'
edge = flat(0.1)
edge[:, W // 2:] = 0.5
sh = cl.finish(edge, only(sharpen=0.6), 0.0, VIEW, seed=2, frame=1).astype(np.float64)[:, :, 1].mean(0)
p1 = cl.finish(edge, quiet, 0.0, VIEW, seed=2, frame=1).astype(np.float64)[:, :, 1].mean(0)
assert sh[W // 2 - 1] < p1[W // 2 - 1] - 2 and sh[W // 2] > p1[W // 2] + 2 and abs(sh[10] - p1[10]) < 1, 'a halo on both sides of an edge'
col = np.empty((H, W, 3), np.float32)
col[:] = (0.3, 0.15, 0.1)
sat = cl.finish(col, only(saturation=1.3), 0.0, VIEW, seed=2, frame=1).astype(np.float64).mean((0, 1))
p2 = cl.finish(col, quiet, 0.0, VIEW, seed=2, frame=1).astype(np.float64).mean((0, 1))
assert sat[0] - sat[2] > p2[0] - p2[2] + 4
vig = cl.finish(flat(0.18), only(vignette=0.3), 0.0, VIEW, seed=2, frame=1).astype(np.float64)[:, :, 1]
assert vig[H // 2, W // 2] > vig[1, 1] + 10
still = cl.finish(lin, only(compress=20.0), 0.0, VIEW, seed=2, frame=1, motion=0.0)      # lengths are for a picture 3840 wide: this one is small
moved = cl.finish(lin, only(compress=20.0), 0.0, VIEW, seed=2, frame=1, motion=1.0)
assert np.array_equal(still, cl.finish(lin, quiet, 0.0, VIEW, seed=2, frame=1)) and np.abs(np.diff(moved.astype(np.float64), axis=1)).mean() < \
    0.8 * np.abs(np.diff(still.astype(np.float64), axis=1)).mean(), 'a picture that moves as a whole is softer, a still one is not'
def linear(level, **process):
    d = cl.finish(flat(level), only(**process) if process else quiet, 0.0, VIEW, seed=2, frame=1).astype(np.float64).mean() / 255.0
    return d / 12.92 if d <= 0.04045 else ((d + 0.055) / 1.055) ** 2.4


# the shadows raised: the deepest by the stops asked, less toward mid-grey, nothing from mid-grey on, and never out of order
up = [linear(v, lift=1.0) / linear(v) for v in (0.004, 0.02, 0.09, 0.18, 0.5)]
assert 1.8 < up[0] <= 2.05 and up[0] > up[1] > up[2] > 1.05 and abs(up[3] - 1) < 0.03 and abs(up[4] - 1) < 0.02, up
ramp = [linear(v, lift=1.0) for v in np.linspace(0.002, 0.2, 40)]
assert all(b >= a for a, b in zip(ramp, ramp[1:])), 'a darker thing stays the darker one'
agx = cl.finish(flat(2.0), only(shoulder=0.72), 0.0, dict(VIEW, view_transform='AgX'), seed=2, frame=1)
assert np.array_equal(agx, cl.finish(flat(2.0), quiet, 0.0, dict(VIEW, view_transform='AgX'), seed=2, frame=1)), 'under another view transform the roll-off is left to it'
print('cam_post: ok')
