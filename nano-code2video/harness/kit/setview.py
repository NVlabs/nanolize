# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The set as one shot's camera sees it: a full-size picture of the middle frame, what each package shows in it,
and 1:1 crops of the places where each package fills the frame.

  blender -b --disable-autoexec out/scene_s2.blend -t 8 -P ~/kit/setview.py -- S2 RES_X RES_Y [SECONDS=45] [CROPS=2] [FRAME]

Runs on the saved set (base + packages + finish + look, no shot package). Writes into out/views/:
  S2.png            the middle frame at full size (time limited to SECONDS)
  S2_small.jpg      the same, 1600 wide
  <PKG>_S2_1.png .. 960 x 960 crops at 1:1 where that package covers most pixels (at most CROPS per package)
  S2.json           per package: share of the frame, visible pieces, the box its pixels lie in, its crops
With FRAME, the same files for that frame go into out/views/at/ and the middle frame stays where it was.
"""
import json
import sys

# Only source is release-pinned. Do not read or write adjacent timestamp caches.
sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, '/home/c2v/kit')
import cuda_setup  # noqa: E402
import idpass  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:]
SID, RX, RY = args[0].upper(), int(args[1]), int(args[2])
SECONDS = float(args[3]) if len(args) > 3 else 45.0
NCROP = int(args[4]) if len(args) > 4 else 2
OUT = Path(bpy.data.filepath).parent
V = OUT / 'views'
if len(args) > 5:
    V = V / 'at'
V.mkdir(parents=True, exist_ok=True)
con = json.loads((OUT / 'contracts.json').read_text())
shot = [s for s in con['shots'] if str(s['id']).upper() == SID][0]
N = int(shot['frames'])
FRAME = int(args[5]) if len(args) > 5 else (1 + N) // 2
if not 1 <= FRAME <= N:
    raise ValueError('frame outside shot ' + SID)
PKG = [str(r['id']).upper() for r in json.loads((OUT / 'regions.json').read_text())]
sc = bpy.context.scene
r, c = sc.render, sc.cycles
R = dict(shot=SID, frame=FRAME, gpu=cuda_setup.enable_cuda(sc), packages={})
cam = bpy.data.objects.get('CAM_' + SID)
if (not cam or sc.camera != cam or (sc.frame_start,sc.frame_end) != (1,N)
        or Path(bpy.data.filepath).name != 'scene_%s.blend' % SID.lower()):
    raise RuntimeError('wrong saved setup for ' + SID)
sc.frame_set(FRAME)
if sc.camera != cam:
    raise RuntimeError('active camera changed in ' + SID)
r.resolution_x, r.resolution_y, r.resolution_percentage = RX, RY, 100
r.compositor_device = 'CPU'
r.use_border = False
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.image_settings.color_depth = '8'
r.image_settings.compression = 15
c.samples = 2048
c.time_limit = SECONDS
if hasattr(c, 'denoising_use_gpu'):
    c.denoising_use_gpu = True
sc.update_tag()
pic = V / (SID + '.png')
r.filepath = str(pic)
t = time.time()
bpy.ops.render.render(write_still=True)
R['render_s'] = round(time.time() - t, 1)
y = idpass.luma(idpass.load(pic))
R['picture'] = dict(mean=float(y.mean()), std=float(y.std()), black=float((y < .02).mean()), white=float((y > .98).mean()))
idpass.scale_file(pic, V / (SID + '_small.jpg'), min(1600, RX))

# what the camera sees of each package
names = ['other'] + PKG


def package(o):
    u = o.name.upper()
    for i, k in enumerate(PKG, 1):
        if u.startswith(k + '_'):
            return i
    return 0


volumes = {}
if 'medium' in con:
    from medium import visibility
    volumes = visibility.packages(sc, V, package)
idpass.prepare(sc, medium='medium' in con)
res, pmap = idpass.count(sc, V / (SID + '_id.exr'), names, package, RX, RY)
R['visible'] = res
size = min(960, RX, RY)
blk = max(8, size // 15)                                   # the frame in blocks; a crop is 15 x 15 blocks
hb, wb = RY // blk, RX // blk
win = size // blk
for i, k in enumerate(names):
    if i == 0:
        continue
    m = (pmap == i)
    if i in volumes:
        visibility.include(res['by_package'][k], m, volumes[i])
    n = int(m.sum())
    e = dict(pixel_share=n / m.size, pieces_ge_64px=res['by_package'][k]['pieces_ge_64px'], crops=[])
    if 'clear_share' in res['by_package'][k]:           # its clear things the view passes through: no surface in the map, but seen
        e['clear_share'] = res['by_package'][k]['clear_share']
    R['packages'][k] = e
    if n < 400 * (RX * RY) / (3840 * 2160):
        continue
    ys, xs = np.nonzero(m)
    e['box'] = [int(np.percentile(xs, 2)), int(np.percentile(ys, 2)), int(np.percentile(xs, 98)), int(np.percentile(ys, 98))]
    g = m[:hb * blk, :wb * blk].reshape(hb, blk, wb, blk).sum(axis=(1, 3)).astype(np.float64)
    ii = np.zeros((hb + 1, wb + 1))
    ii[1:, 1:] = g.cumsum(0).cumsum(1)
    wy, wx = min(win, hb), min(win, wb)
    sums = ii[wy:, wx:] - ii[:-wy, wx:] - ii[wy:, :-wx] + ii[:-wy, :-wx]          # pixels of the package in each window
    best = None
    for j in range(NCROP):
        by, bx = np.unravel_index(int(sums.argmax()), sums.shape)
        v = float(sums[by, bx])
        # A confirmed volume may clear must_see yet fill less than 2% of even the best crop.
        first_volume = j == 0 and res['by_package'][k].get('volume_share', 0) > 0
        if v <= 0 or (best is not None and v < .15 * best) or (v < .02 * size * size and not first_volume):
            break
        best = best or v
        x0, y0 = int(min(bx * blk, RX - size)), int(min(by * blk, RY - size))
        name = '%s_%s_%d.png' % (k, SID, j + 1)
        idpass.crop_file(pic, V / name, [x0, y0, x0 + size, y0 + size])
        e['crops'].append(dict(file=name, box=[x0, y0, x0 + size, y0 + size], share_of_crop=v / (size * size)))
        sums[max(0, by - win * 2 // 3):by + win * 2 // 3 + 1, max(0, bx - win * 2 // 3):bx + win * 2 // 3 + 1] = -1    # not the same place twice
if con.get('texture_check') is True:
    import texturecheck
    R['texture_check'] = texturecheck.report(pmap, names, pic)
if con.get('texel_check') is True:                 # last, as this pass changes the materials
    import texels
    R['texels'] = texels.report(sc, V / (SID + '_texels.exr'), names, pmap)
(V / (SID + '.json')).write_text(json.dumps(R, indent=1))
print('SETVIEW DONE', SID, 'render', R['render_s'], 's; packages in view:', sum(1 for e in R['packages'].values() if e['crops']), flush=True)
import os  # noqa: E402
os._exit(0)
