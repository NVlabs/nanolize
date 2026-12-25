# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One rule says whether a chunk of frames fits the time its taker has left (farmfit.py), and the queue, the render
worker's claim, the node agent and the supply's count of capacity all go by it. The subject is a farm of two shots:
a dear one (two frames a chunk, 300 s a frame) and a cheap one (2 s a frame). No Blender, no session.

  1  the queue of a worker whose node ends in 400 s takes the cheap shot's chunks, though the dear shot has more
     work; when only dear chunks wait it takes none, moves none, and says that it was for lack of time
  2  no chunk that waits is read; the price of now counts before the name; a slow chunk gets no second worker
     that cannot finish what is left of it; a worker that has a shot open takes a chunk of it when one frame fits
     (tests/more/fit_worker.py: it renders the frames that fit and gives the rest back)
  3  the node agent starts no worker for a farm whose chunks do not fit its end, however often it looks, goes on
     to the next farm of the pool that has one that fits, and still returns the chunks of dead workers
  4  the supply does not count a node that ends before it could do the cheapest waiting chunk
  5  the rule itself, with the numbers the worker went by before"""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ.update(PILOT_FAKE='1', PILOT_TEST_GPUS='2', PILOT_NODE_NAME='gpuA-901', PILOT_NO_HOST='1', SUPPLY_DRY='1')
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time
import fq
import supply

T0 = time.time()


def mkfarm(run, dear=3, cheap=2):
    """An open farm: `dear` chunks of shot 0 (2 frames at 300 s) and `cheap` chunks of shot 1 (2 frames at 2 s)."""
    farm = run / 'farm'
    for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs', 'late'):
        (farm / d).mkdir(parents=True, exist_ok=True)
    ci = 0
    for gi, (n, s) in enumerate(((dear, 300.0), (cheap, 2.0))):
        for k in range(n):
            ids = [(gi + 1) * 1000 + 2 * k + 1, (gi + 1) * 1000 + 2 * k + 2]
            write(farm / 'todo' / fq.chunk_name(gi, ci, s * 2), dict(frames=ids, group=[gi, 'S%d' % (gi + 1)]))
            ci += 1
    write(farm / 'plan.json', dict(groups=[dict(sid='S1', frames=2 * dear, expect_s=300.0), dict(sid='S2', frames=2 * cheap, expect_s=2.0)]))
    write(farm / 'open', T0)
    return farm


def names(d):
    return sorted(n for n in os.listdir(d) if n.endswith('.json') or '@' in n)


# ---------------------------------------------------------------- 1. a worker's queue takes what fits its node's end
farm = mkfarm(root / 'solo')
q = fq.Queue(farm, 'w1')
q.lease = time.time() + 400                         # a dear chunk asks for 600 * 1.3 + 60 = 840 s, a cheap one for 65.2 s
got = [q.claim(), q.claim()]
assert [c.group for c in got] == [1, 1], 'the cheap shot is taken, the dear one does not fit: %r' % got
assert q.claim() is None and q.nofit, 'three dear chunks wait and none fits'
assert len(names(farm / 'todo')) == 3 and len(names(farm / 'claimed')) == 2, 'a chunk that does not fit is not claimed and given back: it is not touched'
free = fq.Queue(farm, 'w2')                         # a queue without a lease takes anything, as before
assert free.claim().group == 0 and not free.nofit

# ---------------------------------------------------------------- 2. the cost of now: a half-done chunk, a price, a slow chunk
left = names(farm / 'todo')
half = lib.read_json(farm / 'todo' / left[-1])['frames']
write(farm / 'out' / ('%04d.json' % half[0]), {})   # one of its two frames is published: 300 s are left of it
q.lease = time.time() + 500
assert q.claim() is None and q.nofit, 'a worker that would have to open the scene asks for a whole chunk, and reads none to find out'
assert q.cost(left[-1]) == 300.0, 'what is left of a chunk (asked of one that somebody holds, for a second worker)'
write(farm / 'price.json', dict(at=time.time(), groups=[dict(sid='S1', frame_s=100.0, chunks=[0, 3], per=2), dict(sid='S2', frame_s=2.0, chunks=[3, 2], per=2)]))
assert q.bound(left[0]) == 200.0 and q.least() == 200.0 and q.takeable(time.time() + 500), 'the frames came back cheaper than planned: 2 * 100 s'
c = q.claim()
assert c is not None and c.base == left[0], 'at the price of now the chunk fits'
slow = farm / 'claimed' / (c.base + '@w1')
(farm / 'workers' / 'w1.hb').touch()                # its worker is alive, and far behind
os.utime(slow, (time.time() - 3000, time.time() - 3000))
late = fq.Queue(farm, 'w3')
late.lease = time.time() + 200
assert late.claim() is None, 'no copy of a slow chunk for a worker that could not finish it'
late.lease = time.time() + 400
copy = late.take_slow()
assert copy is not None and copy.dup and copy.base == c.base, 'with the time for it, the second worker is there as before'
# a worker that has the dear shot open takes a chunk of it for the frames that fit (one frame at 100 s asks for 190 s,
# the chunk of two for 320 s); one that would have to open the scene first asks for the whole chunk
farm2 = mkfarm(root / 'open', dear=2, cheap=0)
write(farm2 / 'price.json', dict(at=time.time(), groups=[dict(sid='S1', frame_s=100.0, chunks=[0, 2], per=2)]))
one = fq.Queue(farm2, 'w4')
one.lease = time.time() + 250
assert one.claim() is None and one.nofit and not one.takeable(one.lease), 'no shot open: the whole chunk must fit'
assert one.claim(prefer_group=1) is None and one.nofit, 'another shot open: the same'
c = one.claim(prefer_group=0)
assert c is not None and c.group == 0 and len(c.frames) == 2 and not one.nofit, 'its own shot open: one frame fits, the chunk is taken'
one.lease = time.time() + 150
assert one.claim(prefer_group=0) is None and one.nofit, 'not even one frame fits'
# the last chunk of a shot is its short one, and the price book says how short: 3 frames in chunks of 2 leave one
farm3 = mkfarm(root / 'tail', dear=2, cheap=0)
write(farm3 / 'price.json', dict(at=time.time(), groups=[dict(sid='S1', frame_s=100.0, frames=3, chunks=[0, 2], per=2)]))
tail = fq.Queue(farm3, 'w5')
tail.lease = time.time() + 250
last = names(farm3 / 'todo')[-1]
assert tail.bound(names(farm3 / 'todo')[0]) == 200.0 and tail.bound(last) == 100.0 and tail.least() == 100.0, 'the last chunk of 3 frames in chunks of 2 has one'
assert tail.takeable(tail.lease), 'a node with 250 s is started for it'
c = tail.claim()
assert c is not None and c.base == last and not tail.nofit, 'it is the one that fits, and no chunk was read to find out'
assert tail.claim() is None and tail.nofit and not tail.takeable(tail.lease), 'the chunk of two before it does not fit'

# ---------------------------------------------------------------- 3. the node agent starts a worker only for work it can take
pool = root / 'pool'
(pool / 'nodes').mkdir(parents=True)


def mkrun(name):
    r = pool / name
    for d in ('q/todo', 'q/run', 'q/done', 'q/agents', 'stage', 'lease'):
        (r / d).mkdir(parents=True)
    write(r / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
    write(r / 'sched.json', dict(script='sched.py'))
    lib.release.pin(r, lib.read_json(r / 'config.json'), 'sched.py')
    with open(pool / 'runs.txt', 'a') as f:
        f.write(str(r) + '\n')
    return r


r1 = mkrun('s1')
f1 = mkfarm(r1, dear=3, cheap=0)
old = sys.argv
sys.argv = ['agent.py', str(pool), '10']            # a node of ten minutes: T_END is 510 s away, a dear chunk asks for 840
ag = {'__file__': str(tree / 'node' / 'agent.py'), '__name__': 'agent_head'}
exec(compile((tree / 'node' / 'agent.py').read_text().split('signal.signal(signal.SIGTERM')[0], str(tree / 'node' / 'agent.py'), 'exec'), ag)
sys.argv = old
assert ag['GPUS'] == [0, 1] and 400 < ag['T_END'] - time.time() < 520
said = []
ag['log'] = lambda *a: said.append(' '.join(str(x) for x in a))
ag['FARM_ONLY'] = True                              # (a frames-only node keeps no GPU back for sessions)
ag['BW'] = '/bin/true'                              # the worker's stand-in ends at once with rc 0, as one that finds nothing to take does
for _ in range(6):                                  # the node's loop comes round six times
    ag['farm_workers']()
    time.sleep(0.3)
starts = [x for x in said if 'farm worker' in x and 'started' in x]
assert not starts and ag['farm_with_work']() is None, 'frames wait that this node cannot finish: no worker is started for them (%d starts)' % len(starts)
assert len(names(f1 / 'todo')) == 3 and not names(f1 / 'claimed')
r2 = mkrun('s2')
f2 = mkfarm(r2, dear=0, cheap=1)                    # another farm of the pool has a chunk that fits: the node goes there
assert ag['farm_with_work']() == f2
ag['farm_workers']()
assert sum(1 for x in said if 'started for s2' in x) == 2, said
time.sleep(0.5)
ag['farm_workers']()                                # (the stand-ins have ended)
for n in names(f2 / 'todo'):                        # a worker of a node that was killed held the last cheap chunk: it comes back, and it fits
    os.rename(f2 / 'todo' / n, f2 / 'claimed' / (n + '@gone-1'))
    os.utime(f2 / 'claimed' / (n + '@gone-1'), (time.time() - 600, time.time() - 600))
assert ag['farm_with_work']() == f2 and len(names(f2 / 'todo')) == 1, 'the chunks of dead workers are returned by a node that looks for work, as before'
n = names(f1 / 'todo')[0]                           # ... also in a farm whose waiting chunks do not fit this node: other nodes take them
os.rename(f1 / 'todo' / n, f1 / 'claimed' / (n + '@gone-2'))
os.utime(f1 / 'claimed' / (n + '@gone-2'), (time.time() - 600, time.time() - 600))
for x in names(f2 / 'todo'):
    os.rename(f2 / 'todo' / x, f2 / 'done' / x)
assert ag['farm_with_work']() is None and len(names(f1 / 'todo')) == 3 and not names(f1 / 'claimed')
for w in ag['workers'].values():
    w['proc'].wait()

# ---------------------------------------------------------------- 4. the supply counts a node only while a waiting chunk fits it
supply.nap = lambda s: None
clock = [time.time()]
supply.now = lambda: clock[0]
sp = root / 'p4'
(sp / 'nodes').mkdir(parents=True)
P = supply.Pool(sp)
r = sp / 'scene'
for d in ('q/todo', 'q/run', 'q/done', 'stage'):
    (r / d).mkdir(parents=True)
write(r / 'stage' / '1-lead.json', {})
write(r / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
write(r / 'sched.json', dict(script='sched.py'))
lib.release.pin(r, lib.read_json(r / 'config.json'))
(sp / 'runs.txt').write_text(str(r) + '\n')
mkfarm(r, dear=3, cheap=0)
write(r / 'farm' / 'open', clock[0])
write(r / 'farm_need.json', dict(frames=6, gpu_hours=0.5, opened=clock[0], remaining_gpu_hours=0.5))
write(sp / 'nodes' / 'h-11.json', dict(gpus=0, end=clock[0] + 36000, t=clock[0]))                       # a host for the schedulers
write(sp / 'nodes' / 'h-21.json', dict(gpus=4, end=clock[0] + 600, farm_only=True, workers=[], sessions={}, t=clock[0]))    # ends in 10 min: a dear chunk asks for 14
write(sp / 'nodes' / 'h-22.json', dict(gpus=2, end=clock[0] + 3600, farm_only=True, workers=[], sessions={}, t=clock[0]))
a = supply.options(['--no-cpu', '--no-notify', '--poll', '30'])
assert supply.step(P, a, {})
view = lib.read_json(sp / 'supply.dry.view.json')
span = a['farm_minutes'] * 60
assert abs(view['farm_have'] - 2 * min(1.0, 3600 / span)) < 1e-6, 'the node that can take no chunk any more is no capacity: %r' % view
assert supply.farm_least(P) == (600.0, 600.0), 'a farm without prices: a frame is not known apart from its chunk'
n21 = lib.read_json(sp / 'nodes' / 'h-21.json')
assert supply.render_gpus(n21, clock[0]) == 4 and supply.render_gpus(n21, clock[0], (600.0, 600.0)) == 0 and supply.render_gpus(n21, clock[0], (300.0, 300.0)) == 4
# a GPU with a worker counts while one frame fits (its worker has the shot open), an empty one while a whole chunk does
busy = dict(n21, workers=['0', '1'])
assert supply.render_gpus(busy, clock[0], (600.0, 300.0)) == 2 and supply.render_gpus(busy, clock[0], (600.0, 500.0)) == 0
sess = dict(gpus=8, end=clock[0] + 600, workers=['0'], sessions={'1': ['a'], '2': []})
assert supply.render_gpus(sess, clock[0]) == 1 + (8 - 1 - 1 - 2) and supply.render_gpus(sess, clock[0], (600.0, 300.0)) == 1
write(r / 'farm' / 'price.json', dict(at=clock[0], groups=[dict(sid='S1', frame_s=100.0, chunks=[0, 3], per=2)]))
assert supply.farm_least(P) == (200.0, 100.0)
(r / 'farm' / 'todo' / 'notes.json').write_text('{}')            # a file that is no chunk: the question does not fail on it
write(r / 'farm' / 'price.json', dict(at=clock[0] + 1, groups=[dict(sid='S1', frame_s=100.0, chunks=[None, 3], per=2)]))
assert supply.farm_least(P) is None or supply.farm_least(P) == (200.0, 100.0), 'a price book that cannot be read stops no node and no supply'
write(r / 'farm' / 'price.json', dict(at=clock[0] + 2, groups=[dict(sid='S1', frame_s=100.0)]))
assert fq.Queue(r / 'farm', 'x').least() == 600.0, 'a priced shot without a layout: the name, and not less than one frame'

# ---------------------------------------------------------------- 5. the rule
import farmfit
assert farmfit.need(600) == 600 * 1.3 + 60 and farmfit.need(0) == 60
for e, end, now in ((600, 1000, 160), (600, 1000, 160.5), (0, 60, 0), (2.5, 100, 36.75), (2.5, 100, 36.8)):
    assert farmfit.fits(e, end, now) == (not now + e * 1.3 + 60 > end), 'the worker\'s rule as it was: %r' % ((e, end, now),)
assert farmfit.fits(600, 1000, 160) and not farmfit.fits(600, 1000, 161)
print('ok')
