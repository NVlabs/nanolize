# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Event proof is at source scale through the action. A missing reading cannot pass a control."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(sys.argv[1]) / 'kit'))
from people import review
from telemetry import read_png, write_png


def refuses(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError('accepted missing or mismatched evidence')


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    frames, want = {}, {}
    # A bouncing ball. The event is off centre in time. Keep even the odd boundary pixels.
    for f in (23, 22, 24, 21):
        image = np.zeros((48, 72, 3), np.uint8)
        image[:, :, 0] = np.arange(72)
        image[:, :, 1] = np.arange(48)[:, None]
        y, x = np.ogrid[:48, :72]
        image[(x - f) ** 2 + (y - 34 + 4 * (f - 22) ** 2) ** 2 <= 9, 2] = 255
        write_png(root / ('ball%d.png' % f), image)
        frames[f] = root / ('ball%d.png' % f)
        want[f] = image[7:40, 9:50]

    def cut(files=frames, event=22, size=(72, 48), box=(9, 7, 50, 40)):
        return review.proof(root / 'read', files, event, size, box)

    refuses(lambda: cut({k: v for k, v in frames.items() if k != 23}))
    refuses(lambda: cut({**frames, 22: frames[24]}))
    refuses(lambda: cut({**frames, 22: root / 'missing.png'}))
    refuses(lambda: cut(event=24))
    refuses(lambda: cut(size=(144, 96)))
    refuses(lambda: cut(box=(-1, 7, 50, 40)))
    assert not (root / 'read').exists()
    cut()
    record = json.loads((root / 'read/view.json').read_text())
    assert record['event'] == 22 and record['frames'] == [21, 22, 23, 24]
    assert np.array_equal(read_png(root / 'read/event.png'), want[22])
    assert np.array_equal(read_png(root / 'read/strip.png'), np.hstack([want[k] for k in sorted(want)]))

cases = {'a': ('far', 'photo'), 'b': ('far', 'bad', 'support'), 'c': ('near', 'photo')}
items = ['support', 'dress']
first = {'a': dict(support='pass', dress='pass'), 'b': dict(support='fail', dress='pass')}
second = {'a': dict(dress='pass'), 'b': dict(support='pass', dress='fail'), 'c': dict(support='unseen')}
table = review.tally(cases, [first, second], items)
far = table['far']
assert far['photo']['pass'] == 1 and far['photo']['unseen'] == 1
assert far['bad']['fail'] == 2 and far['bad']['detected'] == 1 and far['bad']['pass_rate'] == 0
assert table['near']['photo']['pass_rate'] is None and table['near']['photo']['unseen'] == 2
refuses(lambda: review.tally(cases, [{'x': {}}], items))
refuses(lambda: review.tally(cases, [{'b': dict(support='no')}], items))
refuses(lambda: review.tally(cases, [first], ['dress']))
print('native event and motion strip, per-size reads with controls and abstentions OK')
