# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The motion measure on made-up frames: stills, grain, a moving thing, a camera move, a hold, a broken frame."""
import json
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
tmp = Path(tempfile.mkdtemp())
frames = tmp / 'frames'
frames.mkdir()
rng = np.random.default_rng(7)
W, H, N = 480, 270, 12


def png(path, a):
    a = np.clip(a, 0, 255).astype(np.uint8)
    rgb = np.repeat(a[:, :, None], 3, axis=2)
    raw = b''.join(b'\x00' + rgb[y].tobytes() for y in range(a.shape[0]))
    chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', a.shape[1], a.shape[0], 8, 2, 0, 0, 0)) +
                     chunk(b'IDAT', zlib.compress(raw, 1)) + chunk(b'IEND', b''))


yy, xx = np.mgrid[0:H, 0:W]
scene = 110 + 60 * np.sin(xx / 17.0) * np.cos(yy / 23.0) + 25 * rng.standard_normal((H // 6 + 1, W // 6 + 1)).repeat(6, 0).repeat(6, 1)[:H, :W]
grain = lambda: 2.5 * rng.standard_normal((H, W))


def still(f):
    return scene


def grainy(f):
    return scene + grain()


def mover(f):
    a = scene + grain()
    a[60:200, 20 + 30 * f:140 + 30 * f] = 230        # a bright thing that crosses the frame
    return a


def pan(f):
    return np.roll(scene, 6 * f, axis=1) + grain()   # the whole picture slides: a camera move


shots = [('S1', still), ('S2', grainy), ('S3', mover), ('S4', pan), ('S5', grainy), ('S6', still), ('S7', mover)]
for gi, (sid, fn) in enumerate(shots):
    for f in range(1, N + 1):
        if sid == 'S7' and f == 2:
            (frames / ('%04d.png' % ((gi + 1) * 1000 + f))).write_bytes(b'not a picture')
            continue
        if sid == 'S6' and f > 1:
            continue                                  # a shot whose frames are missing
        png(frames / ('%04d.png' % ((gi + 1) * 1000 + f)), fn(f))
(tmp / 'plan.json').write_text(json.dumps(dict(groups=[dict(sid=s, frames=N) for s, _ in shots])))
(tmp / 'contracts.json').write_text(json.dumps(dict(shots=[dict(id=s, hold=(s == 'S5')) for s, _ in shots])))
ff = str(Path.home() / 'bin' / 'ffmpeg')
p = subprocess.run([sys.executable, str(tree / 'kit' / 'pilots' / 'motion.py'), str(frames), str(tmp / 'plan.json'), str(tmp / 'contracts.json'),
                    str(tmp / 'motion.json'), '--ffmpeg', ff, '--pairs', '6'], capture_output=True, text=True, timeout=600)
assert p.returncode == 0, p.stdout + p.stderr
m = json.loads((tmp / 'motion.json').read_text())
s = m['shots']
assert m['floor'] == .01 and len(s['S1']['pairs']) == 6 and s['S1']['pairs'][0]['frame'] == 1 and s['S1']['pairs'][-1]['frame'] == N - 1, 'pairs span the whole shot'
assert s['S1']['median'] == 0 and s['S1']['flag'] is True, s['S1']
assert s['S2']['median'] < .01 and s['S2']['flag'] is True, 'grain alone is not motion: %r' % s['S2']['median']
assert s['S3']['median'] > .01 and s['S3']['flag'] is False and s['S3']['median_shift'] < .005, s['S3']
assert s['S4']['median'] > .2 and s['S4']['flag'] is False, 'a camera move over a detailed picture is motion: %r' % s['S4']['median']
assert abs(s['S4']['median_shift'] - 6 / W) < .002 and s['S4']['median_local'] < .03, (s['S4']['median_shift'], s['S4']['median_local'])
assert s['S5']['low'] is True and s['S5']['hold'] is True and s['S5']['flag'] is False, 'a marked hold is exempt, and says so'
for k in ('S6', 'S7'):
    assert s[k]['status'] == 'failed' and s[k]['flag'] is None and s[k]['error'], 'a shot that cannot be measured is failed, not clean'
print('motion: still %.3f, grain %.3f, mover %.3f, pan %.3f (local %.3f)' % (s['S1']['median'], s['S2']['median'], s['S3']['median'],
                                                                          s['S4']['median'], s['S4']['median_local']))
