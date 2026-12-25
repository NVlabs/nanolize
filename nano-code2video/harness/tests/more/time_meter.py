# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Temporal QC on a small lamp, a moving pendulum and two lights fading against one another."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit' / 'qc'))
import temporal
import telemetry

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
N, W, H = 72, 256, 144
rng = np.random.default_rng(7)
x, y = np.meshgrid(np.arange(W), np.arange(H))
files = {}
bad = {}


def pictures(i):
    # A gentle pan in a light that fades slowly, with a swinging dark bob and grain.
    t = (i - 1) * 2 * np.pi / 48
    lamp = np.exp(-((x - 38 - i / 2)**2 + (y - 42)**2) / 960)
    light = 80 + 45 * lamp + i * .33 + 12 * np.sin((x - i + y) / 23)
    bob = (x - 145 - 38 * np.sin(t))**2 + (y - 88 + 8 * np.sin(t)**2)**2 < 10**2
    light[bob] -= 55
    clean = np.round(light[:, :, None] + rng.normal(0, 1.5, (H, W, 3))).astype(np.uint8)
    fault = clean.copy()
    if i == 8:
        fault += 30
    if 17 <= i <= 25 or 51 <= i <= 59:
        # Equal opposite errors, each invisible to a test of the mean of the picture.
        sign = 1 if i % 2 else -1
        fault[24:48, 32:64] = clean[24:48, 32:64].astype(int) + sign * 20
        fault[24:48, 192:224] = clean[24:48, 192:224].astype(int) - sign * 20
    if i == 37:
        # The two halves of one region step in opposite directions. Their mean stays the same.
        fault[96:120, 64:80] += 30
        fault[96:120, 80:96] -= 30
    if i >= 66:
        fault[96:120, 0:32] += 30
    return clean, fault


for i in range(1, N + 1):
    clean, fault = pictures(i)
    files[i] = root / ('clean%d.png' % i)
    telemetry.write_png(files[i], clean)
    if np.array_equal(clean, fault):
        bad[i] = files[i]
    else:
        bad[i] = root / ('fault%d.png' % i)
        telemetry.write_png(bad[i], fault)

print('in', root)
seen = []
ok = temporal.scan(files, N, root / 'ok', observe=lambda i, rgb: seen.append((i, rgb.shape)))
assert seen == [(i, (H, W, 3)) for i in range(1, N + 1)]
assert not ok['findings'], ok['findings']
assert ok['coverage']['status'] == 'complete' and ok['coverage']['pairs'] == N - 1 and ok['coverage']['triples'] == N - 2
assert ok['timeline'][0]['d_ev'] is None and ok['timeline'][1]['d_ev'] is not None

report = temporal.scan(bad, N, root / 'fault')
json.dumps(report, allow_nan=False)
findings = report['findings']
for f in findings:
    print(f['kind'], f['frames'], f['where'], f['measure'], f['strip'])
    assert (root / 'fault' / f['strip']).stat().st_size > 1000
assert (root / 'fault' / report['xt']).stat().st_size > 1000
pumps = [f for f in findings if f['kind'] == 'pump']
assert len(pumps) == 1 and pumps[0]['frames'] == [8, 8] and pumps[0]['view'] == [7, 8, 9], pumps
assert report['timeline'][7]['d_ev'] > .5 and report['timeline'][8]['d_ev'] < -.5
flicker = [f for f in findings if f['kind'] == 'flicker']
assert [f['frames'] for f in flicker] == [[17, 25]] * 2 + [[51, 59]] * 2
for t in (21, 55):
    places = [f['where'] for f in flicker if t in f['at']]
    assert len(places) == 2 and any(p[2] < .5 for p in places) and any(p[0] > .5 for p in places)
assert [f['frames'] for f in findings if f['kind'] == 'pop'] == [[37, 37], [66, 66]]

# The true exposure setting is independent of the level of the picture. It can overshoot and return after
# a brief hold, even where something moving in the frame cancels the change of the level.
camera = {i: .25 if 10 <= i <= 12 else 0 for i in files}
got = temporal.scan(files, N, root / 'camera', exposure=camera)
assert got['timeline'][9]['d_camera_ev'] == .25 and got['timeline'][12]['d_camera_ev'] == -.25
assert len(got['findings']) == 1 and got['findings'][0]['measure']['source'] == 'camera_ev'
assert got['findings'][0]['view'] == [9, 10, 13] and got['findings'][0]['frames'] == [10, 12]

# A pump must not hide a simultaneous fault in one place. At the end a pop has no frame after it.
also = dict(files)
also[8] = root / 'double.png'
both = telemetry.read_png(bad[8])
both[24:48, 192:224] -= 80
telemetry.write_png(also[8], both)
also[N] = root / 'last.png'
last = telemetry.read_png(files[N])
last[24:48, 192:224] += 50
telemetry.write_png(also[N], last)
got = temporal.scan(also, N, root / 'double', exposure={i: .5 if i == 8 else 0 for i in files})
assert [(f['kind'], f['peak']) for f in got['findings']] == [('pump', 8), ('pop', 8), ('pop', N)], got['findings']
assert got['findings'][-1]['view'] == [N - 2, N - 1, N]

# Neither a hole nor a cut makes neighbours. Keep the actual numbers of what was seen.
some = {i: bad[i] for i in [1, 2, 4, 5, 7, 8, 9, 10, 11]}
some[4] = root / 'broken.png'
some[4].write_bytes(files[4].read_bytes()[:-16])
got = temporal.scan(some, 12, root / 'partial', cuts=[8, 9])
c = got['coverage']
print(c)
assert c['status'] == 'partial' and c['observed'] == 8 and c['pairs'] == 3 and c['triples'] == 1
assert c['missing'] == [[3, 4], [6, 6], [12, 12]] and c['unreadable'] == [[4, 4]]
assert not got['findings'] and [r['frame'] for r in got['timeline'] if r['d_ev'] is not None] == [2, 10, 11]
empty = temporal.scan({}, 12, root / 'empty')
assert empty['coverage']['status'] == 'not observed' and empty['xt'] is None and empty['timeline'] == []

# The shortest preview can have grain and camera travel but no fourth frame to measure either against.
short = {}
for i in range(1, 11):
    short[i] = root / ('short%d.png' % i)
    rgb = 80 + 35 * np.sin((x - 4 * i) / 11)
    rgb = np.rint(rgb[:, :, None] + rng.normal(0, 5, (H, W, 3)))
    if i >= 4:
        rgb[24:48, 192:224] += [32, -12, 8, -10, 30, -12, 8][i - 4]
    telemetry.write_png(short[i], rgb)
got = temporal.scan(short, 10, root / 'short', cuts=[4])
assert [(f['kind'], f['frames']) for f in got['findings']] == [('flicker', [5, 9])], got['findings']
# A light held for two frames at a time has no single-frame excursions. The strip must show the return.
held = {}
for i in range(1, 17):
    held[i] = root / ('held%d.png' % i)
    rgb = np.full((H, W, 3), 80, np.uint8)
    if i in (3, 4, 7, 8, 11, 12):
        rgb[24:48, 32:64] += 20
    telemetry.write_png(held[i], rgb)
got = temporal.scan(held, 16, root / 'held')
f, = got['findings']
assert f['kind'] == 'flicker' and f['frames'] == [3, 12] and f['view'] == [2, 3, 5], f
print('time_meter ok')
