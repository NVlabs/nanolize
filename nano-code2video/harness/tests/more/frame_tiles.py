# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Every pixel once, no scaling. Distinguish a silent reader from a clean tile."""
import os
import signal
import subprocess
import sys
from unittest.mock import patch

import numpy as np

from _revise import root, rj, scene, events
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import ask
import frametiles as tiles
from kit import reel

base = root('tile')
w, h = 1931, 981
pixels = np.random.default_rng(1).integers(0, 256, (h, w, 3), dtype=np.uint8)
src = base / 'original.png'
reel.write_picture(src, pixels, ask.ffmpeg())
cover = np.zeros((h, w), dtype=int)
boxes = list(tiles.boxes(w, h))
assert len(boxes) == 6 and len(list(tiles.boxes(3840, 2160))) == 12
for i, box in enumerate(boxes):
    x, y, r, b = box
    cover[y:b, x:r] += 1
    dst = base / ('part%d.png' % i)
    digest = tiles.cut(src, dst, box)
    raw = reel.read_rgb(dst, (r-x, b-y), ask.ffmpeg())
    assert np.array_equal(raw, pixels[y:b, x:r])
    _, receipt = ask.first_message('test', base, [dst.name])
    sent = receipt['pictures'][0]
    assert sent['sent_sha256'] == digest and not sent['reduced']
assert np.all(cover == 1)
print('All', w*h, 'pixels once, six lossless tiles, none reduced')

where = base / 'team'
cfg = dict(frame_tiles=True, shot_cands=1, surface=0, motion=0, look_pass=False, pilots='off', plan_review='off')
with patch.dict(os.environ, SIZE='1152x648'):
    rc, out = scene(where, cfg, kill='S1fix')
    assert rc == -signal.SIGKILL, out[-2500:]
    rc, out = scene(where, cfg)
    assert not rc and (where / 'farm/closed').exists(), out[-2500:]
assert len([e for e in events(where, 'out') if e['task'].startswith('tile_')]) == 4
report = rj(where / 'tiles/report.json')
for sid, row in report.items():
    assert row['seen'] == row['pixels'] == 1152*648 and len(row['tiles']) == 2
    assert row['version'] == rj(where / 'stage/4-shots.json')['shots'][sid]['winner']
    text = (where / 's' / (sid + 'fix') / 'inputs/REVIEW.md').read_text()
    assert '576 x 648 at (576, 0)' in text and 'gap under base' in text
    row['tiles'][0]['answer'] = None
    assert 'No reading' in tiles.review(row) and row['seen'] * 2 == row['pixels']
    row['tiles'][1]['answer']['view'] = 'unseen'
    assert 'contact' not in tiles.review(row) and row['seen'] == 0

# A limit that would force a reduction leaves a gap. No call should be made.
sid = 'S1'
folder = base / 'limit'
folder.mkdir()
row = report[sid]
v = dict(name=row['version'], dir=where / 's' / ('lock_' + row['version']) / 'work/out')
with patch.object(tiles.lib, 'judge', side_effect=AssertionError), patch.object(tiles.lib, 'log'):
    notes = tiles.check(folder, dict(cfg, res=[1152, 648], fable=True, judge_max_px=512),
                        [dict(id=sid, frames=12)], {sid: v})
assert 'No reading' in notes[sid] and rj(folder / 'tiles/report.json')[sid]['seen'] == 0
subprocess.run([sys.executable, tiles.lib.V2 / 'redo.py', where, '--from', '4-shots'], check=True)
assert not (where / 'tiles').exists() and not list((where / 'tasks').glob('tile_*.json'))
print('Four seats once after a restart. Two reviews name the gap. Missing, unseen and oversize tiles leave holes.')
