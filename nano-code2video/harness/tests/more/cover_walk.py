# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A lock's walk through every frame of a long take says how far it came, and the scheduler reads that (take.note,
looked.py). The subject is a loom whose shuttle is followed over 960 frames.

A walk that reached every frame and found nothing leaves the record of its lock as it always was. A walk that its
clock stopped after 21 of 960 frames and found nothing used to leave the same record: "nothing found" for a take
of which 2 % was looked at. Now the record carries `walk_cover` (looked 21 of 960, partial) and the log says which
frames nobody looked at. A walk that failed, or reached no frame, is `not observed`. No Blender, no session.

    python3 cover_walk.py TREE
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

import take  # noqa: E402

out = root / 'lock'
write(out / 'check' / 'reel.json', dict(every=24, frames=list(range(1, 961, 24)), size=[480, 270], samples=16, shutter='on',
                                        sheets={'sheet.jpg': dict(tile=[4, 4]), 'pair.jpg': dict(top=0)}))
said = []
lib.log = lambda *a: said.append(' '.join(str(x) for x in a))


def lock(walk):
    e = dict(name='lock_S1a', valid=True, frames=960, check=dict(take=dict(walk=walk)))
    del said[:]
    take.note(e, out)
    return e


# every frame, nothing found: the record and the log are what they were
e = lock(dict(frames=960, of=960, seconds=41.0, things=['S1_shuttle'], found=[], more=0))
assert 'walk_cover' not in e and 'walk' not in e and not said, (e, said)
# every frame, a place found: as before
e = lock(dict(frames=960, of=960, seconds=41.0, things=['S1_shuttle'], found=[dict(frame=500, what='pop', thing='S1_shuttle')], more=0))
assert e['walk'][0]['frame'] == 500 and 'walk_cover' not in e and len(said) == 1, (e, said)
# the clock stopped it after 21 frames and it found nothing: that is no "nothing found" for the take
e = lock(dict(frames=21, of=960, seconds=98.7, things=['S1_shuttle'], found=[], more=0))
assert e.get('walk_cover') == dict(looked=21, of=960, status='partial', why='its time ran out'), e
assert len(said) == 1 and '21 of 960 frames' in said[0] and 'frames 22 to 960 were not looked at' in said[0], said
import looked  # noqa: E402
assert not looked.complete(e['walk_cover']) and looked.observed(e['walk_cover'])
# no frame reached, and a walk that failed: not observed
e = lock(dict(frames=0, of=960, seconds=0.0, things=[], found=[], more=0))
assert e['walk_cover']['status'] == 'not observed' and not looked.observed(e['walk_cover']), e
e = lock(dict(error='the camera has no path'))
assert e['walk_cover'] == dict(looked=0, of=960, status='not observed', why='the camera has no path') and 'frames 1 to 960' in said[0], (e, said)
# a lock that made no walk (a short shot) has nothing to say
e = dict(name='lock_S2a', valid=True, frames=96, check={})
take.note(e, out)
assert 'walk_cover' not in e and 'reel' not in e
print('cover_walk: a walk of 21 of 960 frames is partial and says which frames nobody looked at; a full walk leaves its record as it was')
