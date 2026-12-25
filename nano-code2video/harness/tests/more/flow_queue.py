# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A lock's pull queue, with one fake render. Exercise loss, a late duplicate and a partial walk."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

tree = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(tree), str(tree / 'kit')]
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import flow
import fq
import lockqueue as q
import reel

tmp = tempfile.TemporaryDirectory()
run = Path(tmp.name)
(run / 'q').mkdir()
work = run / 'attempt'
out = work / 'out'
out.mkdir(parents=True)
claim = run / 'claim'
claim.touch()
end = time.time() + 600
(work / 'DEADLINE').write_text(str(end))
farm = flow.prepare(run, dict(name='lock_S1', proof='S1', deadline=end, question='one'), work, claim)
scene = SimpleNamespace(camera=SimpleNamespace(name='CAM'))
blend = out / 'scene_s1.blend'
blend.write_bytes(b'frozen')
check = dict(blend_sha256=reel.digest(blend), timing=dict(est_frame_s=1.0))


def controller(first=False):
    bpy = SimpleNamespace(context=SimpleNamespace(scene=scene), data=SimpleNamespace(filepath=str(blend)))
    with patch.dict(os.environ, BOX_PROOF=str(farm)), patch.dict(sys.modules, bpy=bpy):
        return q.Controller(out, 'S1', check if first else None)


def refuses(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('invalid proof accepted')


c = controller(True)
helper = q.Queue(farm, 'helper')
job = dict(kind='still', frame=2, pct=50)
base = fq.chunk_name(0, 1, 1)
spec = dict(frames=[1], pin=c.pin, job=job, stop=end)
(helper.todo / base).write_text(json.dumps(spec))
lost = helper.claim()
old = time.time() - fq.DEAD_AFTER - 1
os.utime(helper.claimed / (base + '@helper'), (old, old))
# A lost worker gives up only this ticket. The local controller can still do the work.
chunk = c.q.claim()
assert chunk and chunk.frames == [1] and not chunk.dup
os.utime(helper.claimed / (base + '@lock'), (old, old))
assert not helper.requeue_dead(), 'the controller is not a worker with a missing heartbeat'
copy = helper.take_slow()
assert copy.dup


def draw(job, folder):
    (folder / 'picture.png').write_bytes(b'image')
    return dict(seconds=.5)


with patch.object(c.renderer, 'run', draw):
    c.renderer.publish(c.q, chunk)
    c.renderer.publish(helper, copy)
dst = helper.out / '0001'
assert q.read(dst / 'receipt.json')['wid'] == 'lock'
refuses(lambda: q.receipt(c.q, 1, job, dict(c.pin, shot='other')))
refuses(lambda: q.receipt(c.q, 1, dict(job, pct=100), c.pin))
(dst / 'picture.png').write_bytes(b'changed')
refuses(lambda: q.receipt(c.q, 1, job, c.pin, out / 'still.png'))
print('a lost ticket returns, a copy cannot overwrite it, another version, scale or changed file cannot join')

# Two ranges of a walk. The first comes back, the second cannot fit. No time is spent
# waiting for the missing receipt. Even if it comes in late, its number is never reused.
c.number = 1
now = time.time()
clock = [now]


def walk(job, folder):
    points = [[0, 0, f] for f in range(job['frame'], job['last'] + 1)]
    clock[0] += 2
    return dict(seconds=2, paths={'the camera': points, "the camera's aim": points})


with patch.object(c, 'devices', lambda: 2), patch.object(c.renderer, 'run', walk), patch.object(time, 'time', lambda: clock[0]):
    got = c.paths([], 24, now + 1)
    assert [p[2] for p in got['the camera']] == list(range(1, 13)), got
    c.save()
    second = controller()
    assert second.number == 3 and len(second.rows) == 1
    assert second.batch([dict(kind='reel', frame=2, samples=8)], 3, clock[0] + 2) is None
    assert second.number == 4
# A warm helper can finish one frame but must not set the price of the whole reel.
marker = c.q.farm / 'present/helper'
marker.write_text(str(now + 180))
heartbeat = c.q.workers / 'helper.hb'
heartbeat.touch()
c.probes(10, 2)
assert c.devices() == 2 and c.devices(now + 300) == 1
marker.write_text(str(end))
assert c.devices(now + 300) == 2
heartbeat.unlink()
assert c.devices() == 1
# The last rendered frames are dearer than the probes. Protect the movie reserve.
second.spent = [15] * 8
with patch.object(second.renderer, 'run', side_effect=AssertionError('started a late frame')):
    assert second.batch([dict(kind='reel', frame=3, samples=8)], 2, time.time() + 10) is None
blend.write_bytes(b'another file')
refuses(controller)
print('an interrupted walk keeps a prefix and spends no ticket twice, a changed scene cannot have a reel')

# The last whole pass covers the shot even when the next step no longer fits.
assert not reel.choose(240, 24, 30, 6, 5, every=4)['fits']
assert reel.choose(240, 24, 30, 6, 5, every=4, devices=16)['every'] == 4
print('flow_queue ok')
