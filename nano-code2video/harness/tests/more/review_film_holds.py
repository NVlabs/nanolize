# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A scene's clock in its film stands still through a hold on either account and through the scene's own wait for
a person. Before, only holds on the Codex account were taken off: a film whose Claude sessions were held for a
while (the login, the account) found its scenes LATE."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _film import *
import c2vtree  # noqa: E402,F401
import time
import hold

f, show, sc = film_run([[8], [8]])
(root / 'runs.txt').write_text(''.join(str(root / n) + '\n' for n in 'AB'))
(root / 'holds').mkdir()
now = float(int(time.time()))
ends = []


def watch(stand_still):
    """B is in work for 1000 s (the limit of this film is one minute) and no scheduler is seen on it: does the
    film take it for LATE?"""
    for p in list((root / 'holds').iterdir()) + [root / 'B' / 'waited.jsonl']:
        p.unlink(missing_ok=True)
    stand_still()
    hold._cache.clear()
    (root / 'B' / 'stop.flag').unlink(missing_ok=True)
    (run / 'stage/2-scenes.json').unlink(missing_ok=True)
    write(run / 'scene_clock.json', dict(B=now - 1000))
    f.time.sleep = lambda s: (ends.append(1), (root / 'B' / 'stop.flag').touch())
    try:
        return f.stage_scenes(show)['scenes']['B']['state']
    except f.ScenesBlocked as exc:
        return str(exc)


held = lambda kind, a, b: (root / 'holds' / ('%s-%d-%d.json' % (kind, now - a, now - b))).write_text('{}')
assert watch(lambda: None) == 'B LATE', 'the fixture: without a hold it is late'
assert watch(lambda: held('claude', 990, 10)) == 'done', 'a hold on the Claude account counted against the scene'
assert watch(lambda: held('codex', 990, 10)) == 'done'
assert watch(lambda: (root / 'B' / 'waited.jsonl').write_text(json.dumps({'from': now - 990, 'to': now - 10}) + '\n')) == 'done', \
    'the time the scene waited for a person counted against it'
assert watch(lambda: (held('codex', 990, 500), held('claude', 700, 10))) == 'done', 'two holds that follow each other'
assert watch(lambda: (held('codex', 900, 300), held('claude', 800, 200))) == 'B LATE', 'two holds at once are not twice the time: 700 s of 1000 stood still'

# the unit: time that is held twice counts once
for p in list((root / 'holds').iterdir()):
    p.unlink()
held('codex', 900, 300), held('claude', 600, 100)
hold._cache.clear()
assert abs(hold.shift(root, None, now - 2000) - 800) < 5 and abs(hold.shift(root, 'codex', now - 2000) - 600) < 5
print('review_film_holds ok')
