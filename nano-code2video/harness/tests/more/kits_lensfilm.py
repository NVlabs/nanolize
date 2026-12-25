# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The look after the farm changes nothing unless a film asks: without a look, and with the look "none", a frame is
the display transform of its EXR and nothing else (checked against two direct conversions of the same file: one by
OpenImageIO, one by Blender itself). A look touches only what it names, is the same for a given seed and frame, and
its three safeguards (detail floor, source limit, hue keeping) do what they say.

    python kits_lensfilm.py TREE        exit 0 = pass          (run with Blender's Python: numpy, OpenImageIO, PyOpenColorIO)
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit' / 'lensfilm'))
import lensfilm as lf  # noqa: E402
import OpenImageIO as oiio  # noqa: E402

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
W, H = 256, 144
rng = np.random.default_rng(11)
TOOL = [sys.executable, str(tree / 'kit' / 'lensfilm' / 'lensfilm.py')]


def scene(t=0):
    """A small scene-linear frame: tones, saturated colours (a blue field among them), fine detail, lamps far above
    white, two small lamps close together."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a = np.empty((H, W, 3), np.float32)
    a[:] = 0.02 + 0.5 * (xx / W)[:, :, None] * np.array([1.0, 0.9, 0.8], np.float32)
    a[20:70, 10:90] = (0.10, 0.06, 0.45)                         # blue, a little toward violet
    a[20:70, 100:150] = (0.5, 0.04, 0.03)                        # red
    a[80:130, 10:90] = (0.05, 0.35, 0.08)                        # green
    a[80:130, 100:150][::2, ::2] = 0.6                           # fine detail: single pixels
    a[80:130, 160:240][:, ::4] = 0.02                            # and thin lines
    a[30:36, 180:186] = 40.0                                     # a lamp
    a[100:102, 60 + t:62 + t] = 25.0                             # two small lamps, four pixels apart
    a[100:102, 66 + t:68 + t] = 25.0
    return a + rng.uniform(0, 0.002, a.shape).astype(np.float32)


def write_exr(path, a):
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], 3, oiio.HALF)
    spec.attribute('compression', 'zip')
    buf = oiio.ImageBuf(spec)
    buf.set_pixels(oiio.ROI(0, a.shape[1], 0, a.shape[0]), a)
    assert buf.write(str(path)), buf.geterror()


def tool(*argv):
    p = subprocess.run(TOOL + [str(a) for a in argv], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def png(path):
    return lf.read_png(path).astype(np.int16)


exr = root / 'exr'
exr.mkdir()
frames = {n: scene(n - 1) for n in (1, 2, 3)}
for n, a in frames.items():
    write_exr(exr / ('%04d.exr' % (1000 + n)), a)
frames = {n: lf.read_exr(exr / ('%04d.exr' % (1000 + n))) for n in frames}        # as stored (half float)
config = lf.ocio_config()
assert config, 'Blender\'s config.ocio was found beside this Python'
VIEWS = [dict(display='sRGB', view_transform='Standard', look='None', exposure=0.0, gamma=1.0),
         dict(display='sRGB', view_transform='AgX', look='None', exposure=0.5, gamma=1.0),
         dict(display='sRGB', view_transform='AgX', look='AgX - Medium High Contrast', exposure=-0.25, gamma=1.0)]

# ---------------------------------------------------------------- no look: the display transform and nothing else
lin = lf.read_exr(exr / '1001.exr')
assert lin.shape == (H, W, 3) and abs(float(lin[32, 182, 0]) - 40.0) < 0.1, 'the EXR holds scene-linear light above white'
for vi, view in enumerate(VIEWS):
    shot = root / ('shot%d.json' % vi)
    shot.write_text(json.dumps(dict(shot='S1', view=view, seed=5)))
    outs = []
    for name, extra in (('absent', []), ('none', ['--look', 'none']), ('object', ['--look', '{"look": "none"}'])):
        out = root / ('n%d_%s' % (vi, name))
        rc, text = tool('apply', exr, out, '--shot', shot, *extra)
        assert rc == 0, text
        rep = json.loads((out / 'lensfilm.json').read_text())
        assert rep['neutral'] is True and 'display transform only' in text and len(rep['frames']) == 3
        outs.append(out)
    for n in (1001, 1002, 1003):
        assert (outs[0] / ('%d.png' % n)).read_bytes() == (outs[1] / ('%d.png' % n)).read_bytes() == (outs[2] / ('%d.png' % n)).read_bytes()
    got = png(outs[0] / '1001.png')
    # direct conversion 1: OpenImageIO's own OpenColorIO path (looks are left to Blender, below)
    if view['look'] == 'None':
        src = oiio.ImageBuf(str(exr / '1001.exr'))
        if view['exposure']:
            src = oiio.ImageBufAlgo.mul(src, float(2.0 ** view['exposure']))
        d = oiio.ImageBufAlgo.ociodisplay(src, view['display'], view['view_transform'], fromspace='scene_linear', colorconfig=config)
        assert not d.has_error, d.geterror()
        want = np.clip(np.rint(np.clip(np.asarray(d.get_pixels(oiio.FLOAT))[:, :, :3], 0, 1) * 255.0), 0, 255).astype(np.int16)
        diff = np.abs(got - want)
        assert diff.max() <= 1, 'no look = the plain conversion (%s): differs by up to %d codes' % (view['view_transform'], diff.max())
        print('view', vi, view['view_transform'], 'against OpenImageIO: max', int(diff.max()), 'codes, different pixels', float((diff > 0).mean()))

# direct conversion 2: Blender saves the same EXR under the same view settings
blender = shutil.which('blender')
assert blender, 'blender is on PATH in the test sandbox'
script = root / 'direct.py'
script.write_text('''
import bpy, json, sys
exr, views, out = sys.argv[sys.argv.index('--') + 1:]
sc = bpy.context.scene
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.image_settings.color_depth = '8'
sc.render.image_settings.compression = 15
sc.render.dither_intensity = 0.0
for i, v in enumerate(json.loads(views)):
    sc.display_settings.display_device = v['display']
    sc.view_settings.view_transform = v['view_transform']
    sc.view_settings.look = v['look']
    sc.view_settings.exposure = v['exposure']
    sc.view_settings.gamma = v['gamma']
    im = bpy.data.images.load(exr, check_existing=False)
    im.save_render(out + '/blender%d.png' % i, scene=sc)
    bpy.data.images.remove(im)
''')
p = subprocess.run([blender, '-b', '--factory-startup', '-t', '2', '--python-exit-code', '1', '-P', str(script), '--',
                    str(exr / '1001.exr'), json.dumps(VIEWS), str(root)], capture_output=True, text=True)
assert p.returncode == 0, p.stdout[-1500:] + p.stderr[-1500:]
for vi, view in enumerate(VIEWS):
    got, want = png(root / ('n%d_none' % vi) / '1001.png'), png(root / ('blender%d.png' % vi))
    diff = np.abs(got - want)
    print('view', vi, view['view_transform'], view['look'], 'against Blender: max', int(diff.max()), 'codes, over 1 code', float((diff > 1).mean()))
    assert diff.max() <= 2 and (diff > 1).mean() < 0.001, 'no look = what Blender itself saves under %s / %s (max %d)' % (view['view_transform'], view['look'], diff.max())

view = VIEWS[2]
shot = root / 'shot2.json'
plain = png(root / 'n2_none' / '1001.png')


def finish(look, seed=5, frame=1001, a=None, view=view):
    return lf.finish(frames[1] if a is None else a, lf.load_look(look), view, seed, frame, config).astype(np.int16)


assert np.array_equal(finish(None), plain) and np.array_equal(finish('none', seed=9, frame=77), plain), 'no look does not depend on seed or frame'
assert lf.is_neutral(lf.load_look({'name': 'only a name', 'detail_floor': 0.9})), 'a look without amounts is neutral'

# ---------------------------------------------------------------- a look is data, and touches only what it names
rc, text = tool('apply', exr, root / 'bad', '--shot', shot, '--look', '{"halo": {"amount": 1}}')
assert rc != 0 and 'unknown look parameter' in text
rc, text = tool('apply', exr, root / 'bad', '--shot', shot, '--look', '{"grain": {"amont": 1}}')
assert rc != 0 and 'grain.amont' in text
rc, text = tool('params')
names = json.loads(text)
assert rc == 0 and set(names) == set(lf.PARAMS) and all(lf.is_neutral(lf.load_look({k: v['neutral']})) for k, v in names.items()), 'every default is neutral'
assert not any(w in json.dumps(lf.PARAMS).lower() + Path(lf.__file__).read_text().lower() for w in ('1973', 'kodak', 'eastman', 'fuji')), 'no built-in stock or period'

vig = finish({'vignette': {'amount': 0.5, 'power': 2}})
assert np.abs(vig[H // 2 - 6:H // 2 + 6, W // 2 - 6:W // 2 + 6] - plain[H // 2 - 6:H // 2 + 6, W // 2 - 6:W // 2 + 6]).max() <= 1, 'fall-off leaves the centre'
assert vig[:8, :8].mean() < plain[:8, :8].mean() - 5, 'and darkens the corner'
g1, g2, g3 = finish({'grain': {'amount': 0.15}}), finish({'grain': {'amount': 0.15}}), finish({'grain': {'amount': 0.15}}, seed=6)
g4 = finish({'grain': {'amount': 0.15}}, frame=1002)
assert np.array_equal(g1, g2) and not np.array_equal(g1, g3) and not np.array_equal(g1, g4), 'grain: fixed by seed and frame, different otherwise'
flat = (slice(22, 68), slice(12, 88))
blue_g, blue_p = g1[flat][:, :, 2], plain[flat][:, :, 2]
print('grain on the blue field: mean %.2f -> %.2f, spread %.2f -> %.2f' % (blue_p.mean(), blue_g.mean(), blue_p.std(), blue_g.std()))
assert abs(blue_g.mean() - blue_p.mean()) < 1.0 and blue_g.std() > blue_p.std() + 1.0, 'grain changes texture, not level'
ca, std = finish({'chromatic': {'red': 2.0, 'blue': -2.0}, 'reference_width': W}, view=VIEWS[0]), png(root / 'n0_none' / '1001.png')
assert np.array_equal(ca[:, :, 1], std[:, :, 1]) and not np.array_equal(ca[:, :, 0], std[:, :, 0]), 'lateral colour leaves green untouched'
hal = finish({'halation': {'amount': 0.6, 'radius': 6, 'knee': 1.0}, 'reference_width': W})
assert np.abs(hal[flat] - plain[flat]).max() <= 1, 'halation leaves what is far from a highlight'
ring = hal[24:42, 174:192] - plain[24:42, 174:192]
assert ring[:, :, 0].mean() > ring[:, :, 2].mean() + 3, 'and warms the surround of a lamp'

# ---------------------------------------------------------------- the safeguards
soft = {'blur': {'sigma': 2.0}, 'reference_width': W}
b = lf.detail_budget(lf.load_look(soft), W)
assert b['reduced'] and b['used_sigma_px'] < 0.8 and abs(b['contrast_at_quarter'] - 0.5) < 0.01, b
free = lf.detail_budget(lf.load_look(dict(soft, detail_floor=0.0)), W)
assert not free['reduced'] and free['used_sigma_px'] == 2.0
kept = lf.compare(plain.astype(np.uint8), finish(soft).astype(np.uint8))['detail_kept']
lost = lf.compare(plain.astype(np.uint8), finish(dict(soft, detail_floor=0.0)).astype(np.uint8))['detail_kept']
print('contrast of fine edges kept at 100 %%: %.2f with the floor, %.2f without' % (kept, lost))
assert kept > lost + 0.15 and kept > 0.4, 'the detail floor keeps fine detail: %.2f with it, %.2f without' % (kept, lost)

glow = {'scatter': {'amount': 0.5, 'radius': [3.0], 'weights': [1.0]}, 'halation': {'amount': 3.0, 'radius': 3.0, 'tint': [1, 1, 1]}, 'reference_width': W}
n_plain = lf.features_count(np.rint(plain.astype(np.float32) @ lf.LUMA).astype(np.uint8))
with_limit = finish(dict(glow, scatter=dict(glow['scatter'], limit=2.0), halation=dict(glow['halation'], limit=2.0)))
no_limit = finish(dict(glow, scatter=dict(glow['scatter'], limit=0), halation=dict(glow['halation'], limit=0)))
n_with = lf.features_count(np.rint(with_limit.astype(np.float32) @ lf.LUMA).astype(np.uint8))
n_without = lf.features_count(np.rint(no_limit.astype(np.float32) @ lf.LUMA).astype(np.uint8))
print('small bright features: plain', n_plain, 'with limit', n_with, 'without', n_without)
assert n_plain >= 3 and n_with == n_plain and n_without < n_plain, 'the source limit keeps small lamps apart'

tone = {'tone': {'contrast': 1.5, 'pivot': 0.18}}
keep = lf.compare(plain.astype(np.uint8), finish(dict(tone=dict(tone['tone'], hue_keep=1.0))).astype(np.uint8))['hue_shift_deg']
move = lf.compare(plain.astype(np.uint8), finish(dict(tone=dict(tone['tone'], hue_keep=0.0))).astype(np.uint8))['hue_shift_deg']
print('hue shift with hue_keep 1:', keep, ' with 0:', move)
assert 'blue' in keep and abs(keep['blue']) < 3.0 and abs(move['blue']) > abs(keep['blue']) + 1.0, 'a tone curve on luminance keeps the blues'

# ---------------------------------------------------------------- the farm layout, and the report with its advice
run = root / 'run'
(run / 'farm' / 'exr').mkdir(parents=True)
(run / 'farm' / 'plan.json').write_text(json.dumps(dict(groups=[dict(sid='S1', frames=3, sha256='abc')])))
for n in (1, 2, 3):
    shutil.copy(exr / ('%04d.exr' % (1000 + n)), run / 'farm' / 'exr' / ('%04d.exr' % (1000 + n)))
(run / 'farm' / 'exr' / 'S1.json').write_text(json.dumps(dict(shot='S1', view=view)))
look_file = root / 'look.json'
look_file.write_text(json.dumps(dict(soft, name='test look', grain={'amount': 0.1, 'chroma': 0.3}, halation={'amount': 0.4, 'radius': 5})))
rc, text = tool('run', run, '--look', look_file, '--jobs', '2', '--check-every', '1')
assert rc == 0, text
rep = json.loads((run / 'farm' / 'exr' / 'S1.lensfilm.json').read_text())
assert rep['neutral'] is False and rep['look']['name'] == 'test look' and rep['detail']['reduced'] and any('softness was reduced' in a for a in rep['advice']), rep.get('advice')
assert all('check' in f and f['check']['detail_kept'] is not None for f in rep['frames']) and rep['missing'] == []
for n in (1001, 1002, 1003):
    rec = json.loads((run / 'farm' / 'out' / ('%d.json' % n)).read_text())
    data = (run / 'farm' / 'out' / ('%d.png' % n)).read_bytes()
    assert rec['sha256'] == hashlib.sha256(data).hexdigest() and rec['shot'] == 'S1' and rec['f'] == n - 1000 and rec['size'] == [W, H] and rec['look_id'] == rep['look_id']
first = (run / 'farm' / 'out' / '1001.png').read_bytes()
rc, text = tool('run', run, '--look', look_file)
assert rc == 0 and (run / 'farm' / 'out' / '1001.png').read_bytes() == first, 'the same look, shot and frame give the same file, whatever the number of jobs'
rc, text = tool('run', run)
assert rc == 0 and np.array_equal(png(run / 'farm' / 'out' / '1001.png'), plain), 'a run without a look gets the plain conversion'
print('kits_lensfilm: all checks passed')
