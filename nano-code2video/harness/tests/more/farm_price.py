# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The price of a farm's frames and the queue of extra frames, on small folders: no scheduler, no Blender.

1. Where a price comes from, which frames may be averaged, what is left of a frame in flight.
2. A one-frame tail at 0.3 s a frame is named e00000 (the name holds whole seconds); with farm/price.json the chunk
   costs 0.3 s, exactly, and a slow chunk is measured against the price of now.
3. The order chunks are taken in: by name without price.json (as before), the first half spread with it.
4. Extra frames ("handles"): never in todo/, taken only when no frame of a shot waits here or in another farm of
   the pool, given back to late/, never given a second worker; which pictures they are and that the pictures of
   neighbouring shots cannot share a number; when a frame is not shown.
5. The scheduler's book of a running farm, from receipts and claims on disk, and the two files written from it.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import farmprice as fp  # noqa: E402
import fq  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='farm_price-'))


def write(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj))


def farm_dir(name):
    f = root / name / 'run' / 'farm'
    for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'out', 'late'):
        (f / d).mkdir(parents=True)
    return f


def age(p, seconds):
    t = time.time() - seconds
    os.utime(p, (t, t))


# ---------------------------------------------------------------- 1. prices
assert fp.opening(41.5, 300, 300) == (41.5, 'measured') and fp.opening(None, 120, 300) == (120.0, 'estimate')
assert fp.opening(0, 'x', 300) == (300.0, 'budget') and fp.opening(float('nan'), None, None) == (60.0, 'budget')
# a still rendered without the file's motion blur is a floor: it stands behind a frame rendered as the farm renders
assert fp.opening(None, 120, 300, 41.5) == (41.5, 'still') and fp.opening(50, 120, 300, 41.5) == (50.0, 'measured')
assert fp.opening(None, 120, 300, 0) == (120.0, 'estimate') and fp.SOURCES.index('measured') < fp.SOURCES.index('still') < fp.SOURCES.index('estimate')
# the lock's frame rendered once more with the blur, only to be timed: before the still, behind a frame of the finish stage
assert fp.opening(None, 120, 300, 41.5, 55) == (55.0, 'timed') and fp.opening(60, 120, 300, 41.5, 55) == (60.0, 'measured')
assert fp.opening(None, 120, 300, 41.5, None) == (41.5, 'still') and fp.SOURCES.index('measured') < fp.SOURCES.index('timed') < fp.SOURCES.index('still')
# of frames begun together the quick ones are back first: only what was begun before the earliest frame still out counts
back = [(0, 10.0), (0, 11.0), (12, 9.0), (30, 4.0), (31, 5.0)]
assert fp.cohort(back, []) == [10.0, 11.0, 9.0, 4.0, 5.0] and fp.cohort(back, [30, 40]) == [10.0, 11.0, 9.0] and fp.cohort(back, [0]) == []
opened = [(40.0, 'measured'), (40.0, 'measured'), (300.0, 'budget')]
now, ratio = fp.revise(opened, [[20.0] * 4, [20.0] * 3, []])                 # 7 frames: too few for the scene's ratio
assert ratio is None and now == [(20.0, 'calibrated', 4), (40.0, 'measured', 3), (300.0, 'budget', 0)], now
now, ratio = fp.revise(opened, [[20.0] * 5, [20.0] * 3, []])                 # 8 frames at half the price
assert ratio == .5 and now == [(20.0, 'calibrated', 5), (20.0, 'scene', 3), (150.0, 'scene', 0)], now
now, ratio = fp.revise(opened, [[1.0] * 8, [], []])                          # a ratio of 1/40 is a fault, not a price
assert ratio is None and [x[1] for x in now] == ['calibrated', 'measured', 'budget'], now
assert fp.remaining(40.0, 3, [], 100.0) == 120.0
assert fp.remaining(40.0, 3, [90.0, 50.0, 0.0], 100.0) == 120.0 + 30.0 + 10.0 + 10.0     # 10 s in, 50 s in (floor), 100 s in (floor)
assert abs(fp.error([(10, 60.0, 30.0), (10, 20.0, 30.0)]) - (10 * 30 + 10 * 10) / 600) < 1e-12
print('prices: measured before estimate before budget; cohort; shot and scene calibration; frames in flight', flush=True)

# ---------------------------------------------------------------- 2. exact seconds
farm = farm_dir('exact')
name = fq.chunk_name(0, 7, .3 * 1)
assert name == 'g00_c0007_e00000.json', name
write(farm / 'todo' / name, dict(frames=[1049], group=[0, 'S1']))
write(farm / 'todo' / fq.chunk_name(1, 8, 2 * 10), dict(frames=[2001, 2002], group=[1, 'S2']))
q = fq.Queue(farm, 'w1')
(farm / 'workers/w1.hb').touch()
c = q.claim(prefer_group=0)
assert c.base == name and c.expect_s == 0 and c.named_s == 0 and not c.late, vars(c)          # without price.json: as before
q.release(c)
rec = dict(at=time.time(), order='name', left_gpu_s=0, handle_left_gpu_s=0, ratio=None, groups=[
    dict(sid='S1', frame_s=.3, source='measured', open_s=.3, open_source='measured', plan_s=.3, frames=49, published=0, used=0, chunks=[0, 8], per=7),
    dict(sid='S2', frame_s=60.0, source='calibrated', open_s=10.0, open_source='measured', plan_s=10, frames=2, published=0, used=4, chunks=[8, 1], per=2)])
write(farm / 'price.json', rec)
c = q.claim(prefer_group=0)
assert c.base == name and abs(c.expect_s - .3) < 1e-12 and c.named_s == 0, vars(c)            # frames times the price of now
q.finish(c)
assert fp.prices(farm) == {0: .3, 1: 60.0} and q.price()[2] == 'name'
c = q.claim(prefer_group=1)
assert c.expect_s == 120.0 and c.named_s == 20.0, vars(c)
other = fq.Queue(farm, 'w2')
(farm / 'workers/w2.hb').touch()
age(farm / 'claimed' / (c.base + '@w1'), 100)                                                 # 100 s old: over 2 x 20 + 45 by its name,
assert other.take_slow() is None and not os.listdir(farm / 'dups')                            # under 2 x 120 + 45 at the price of now
(farm / 'price.json').rename(farm / 'price.off')
d = other.take_slow()                                                                          # without price.json: as before
assert d is not None and d.dup and d.base == c.base and os.listdir(farm / 'dups') == [c.base]
(farm / 'price.off').rename(farm / 'price.json')
assert abs(fp.left_s(farm, dict(groups=[dict(frames=49, expect_s=.3), dict(frames=2, expect_s=10)]), done={'1001.json', '2002.json'})
           - (48 * .3 + 1 * 60.0)) < 1e-9
print('a tail of one frame at 0.3 s: named e00000, costs 0.3 s with price.json; slow chunks are judged at the price of now', flush=True)

# ---------------------------------------------------------------- 3. the order chunks are taken in
for count in list(range(0, 40)) + [64, 97, 200]:
    order = fp.taken(count)
    assert sorted(order) == list(range(count)) and fp.taken(count, 'name') == list(range(count)), count
    if count:
        half = (count + 1) // 2
        # every second chunk first, in an order that reaches over the whole shot at once; then the others as numbered
        assert order[0] == 0 and sorted(order[:half]) == list(range(0, count, 2)) and order[half:] == list(range(1, count, 2)), (count, order)
        if count >= 8:
            first = sorted(set(order[:4]) | {0, count - 1})
            assert max(b - a for a, b in zip(first, first[1:])) <= count // 2 + 1, (count, first)
assert fp.taken(8) == [0, 4, 2, 6, 1, 3, 5, 7] and fp.taken(5) == [0, 4, 2, 1, 3], (fp.taken(8), fp.taken(5))


def take_all(farm, wid='w1'):
    q, out = fq.Queue(farm, wid), []
    (farm / 'workers' / (wid + '.hb')).touch()
    while True:
        c = q.claim(prefer_group=0)
        if c is None:
            return out
        out.append(fq.parse(c.base)[1])
        q.finish(c)


for order, want in ((None, list(range(3, 11))), ('name', list(range(3, 11))), ('spread', [3 + r for r in fp.taken(8)])):
    farm = farm_dir('order-%s' % order)
    for k in range(8):
        write(farm / 'todo' / fq.chunk_name(0, 3 + k, 10), dict(frames=[1001 + 2 * k, 1002 + 2 * k], group=[0, 'S1']))
    if order:
        write(farm / 'price.json', dict(order=order, groups=[dict(sid='S1', frame_s=5.0, chunks=[3, 8], per=2)]))
    assert take_all(farm) == want, (order, want)
print('chunks: by name without price.json, the first half spread over the shot with it', flush=True)

# ---------------------------------------------------------------- 4. extra frames
assert fp.handle_ids(2000, 12, 2) == [2000, 2013, 1999, 2014] and fp.handle_ids(1000, 5, 0) == []
assert fp.fit_handles([12, 12], [2, 0]) == [2, 0] and fp.fit_handles([990, 12], [48, 48]) == [9, 1] and fp.fit_handles([999, 999], [4, 4]) == [0, 0]
assert fp.fit_handles([10, 10], [99, None]) == [fp.MAX_HANDLE, 0]
import random  # noqa: E402
rnd = random.Random(7)
for _ in range(300):                                 # no picture number is used twice, whatever is asked
    frames = [rnd.choice([1, 2, 12, 240, 500, 951, 990, 998, 999]) for _ in range(rnd.randint(1, 9))]
    got = fp.fit_handles(frames, [rnd.randint(0, 60) for _ in frames])
    ids = [x for i, (n, h) in enumerate(zip(frames, got)) for x in list(range((i + 1) * 1000 + 1, (i + 1) * 1000 + n + 1)) + fp.handle_ids((i + 1) * 1000, n, h)]
    assert len(ids) == len(set(ids)) and min(ids) > 0, (frames, got)
# a long shot beside another (found in review: 977 frames and 12 extra reach picture 1989, where the 12 of the next
# shot would begin): the next shot gets the 11 that are free; the plan says what was asked and what was planned
assert fp.fit_handles([976, 100], [12, 12]) == [12, 12] and fp.fit_handles([977, 100], [12, 12]) == [12, 11]
assert fp.fit_handles([987, 100], [12, 12]) == [12, 1] and fp.fit_handles([995, 100, 100], [12, 12, 12]) == [4, 1, 12]
long = [dict(sid='S1', frames=977, length=977), dict(sid='S2', frames=100, length=100), dict(sid='S3', frames=999, length=999),
        dict(sid='S4', frames=10, length=10)]
assert fp.plan_handles(long, [12, 12, 12, 0]) == [('S2', 12, 11), ('S3', 12, 0)]
assert long == [dict(sid='S1', frames=977, length=977, handle=12), dict(sid='S2', frames=100, length=100, handle=11, handle_asked=12),
                dict(sid='S3', frames=999, length=999, handle_asked=12), dict(sid='S4', frames=10, length=10)], long
own = fp.own_handles(long)
assert [len(x) for x in own] == [24, 22, 0, 0] and max(own[0]) == 1989 and min(own[1]) == 1990 and own[0] == set(fp.handle_ids(1000, 977, 12))
plain = [dict(sid='S1', frames=12, length=12), dict(sid='S2', frames=12, length=12)]
assert fp.plan_handles(plain, [0, None]) == [] and plain == [dict(sid='S1', frames=12, length=12), dict(sid='S2', frames=12, length=12)]
# a plan that was not written by plan_handles (by hand, by another program) and asks for pictures a neighbour owns:
# the worker goes by own_handles, where every picture has one owner
wild = [dict(sid='S1', frames=977, handle=12), dict(sid='S2', frames=100, handle=600), dict(sid='S3', frames=50, handle=3, pick=[1, 25, 50])]
own = fp.own_handles(wild)
assert 1989 in own[0] and 1989 not in own[1] and len(own[1]) == 2 * 11 and own[2] == set(), [len(x) for x in own]
assert fp.own_handles([dict(sid='S1', frames='x', handle=2)]) == [set()]
for case in ([977, 100], [999, 999, 999], [951, 951, 951, 12]):
    sets = fp.own_handles([dict(sid='S', frames=n, handle=48) for n in case])
    body = [set(range((i + 1) * 1000 + 1, (i + 1) * 1000 + n + 1)) for i, n in enumerate(case)]
    every = [x for part in sets + body for x in part]
    assert len(every) == len(set(every)), case
lf = farm_dir('long')
write(lf / 'plan.json', dict(groups=long))
assert fq.handles(lf) == dict(S1=dict(asked=12, have=0, frames=0), S2=dict(asked=12, have=0, frames=0, planned=11),
                              S3=dict(asked=12, have=0, frames=0, planned=0, ended='no handle: no picture numbers free between this shot and the shots beside it')), fq.handles(lf)
assert fq.handle_verdict(.004, .0041) is None and fq.handle_verdict(0.0, 0.0) is None     # goes on; a still shot stays still
assert fq.handle_verdict(.004, .0001) == 'held' and fq.handle_verdict(.004, 0.0) == 'held'
assert fq.handle_verdict(.001, .02) == 'jump' and fq.handle_verdict(.004, .02) is None and fq.handle_verdict(0.0, .005) is None

pool = root / 'pool'
farm = pool / 'A' / 'farm'
far = pool / 'B' / 'farm'
for f in (farm, far):
    for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'out', 'late'):
        (f / d).mkdir(parents=True)
(pool / 'runs.txt').write_text('%s\n%s\n' % (pool / 'A', pool / 'B'))
plan = dict(groups=[dict(sid='S1', frames=12, expect_s=5, handle=2), dict(sid='S2', frames=12, expect_s=5)])
write(farm / 'plan.json', plan)
write(farm / 'todo' / fq.chunk_name(0, 0, 60), dict(frames=list(range(1001, 1013)), group=[0, 'S1']))
late = fq.chunk_name(0, 9, 20, late=True)
assert late == 'h00_c0009_e00020.json' and fq.is_late(late) and not fq.is_late('g00_c0009_e00020.json')
write(farm / 'late' / late, dict(frames=fp.handle_ids(1000, 12, 2), group=[0, 'S1'], handle=2))
q = fq.Queue(farm, 'w1')
(farm / 'workers/w1.hb').touch()
assert q.claim_late() is None                        # a frame of a shot waits here
body = q.claim()
assert body.base.startswith('g00') and not body.late and q.claim() is None       # the extra frames are never handed out as frames of a shot
assert q.claim_late(ready=lambda g: False) is None   # its own frames at the two ends are not there yet
write(far / 'todo' / fq.chunk_name(0, 0, 60), dict(frames=[1001], group=[0, 'S1']))
(far / 'open').write_text('1')
assert q.waiting_elsewhere() and q.claim_late() is None                          # a frame of a shot waits in another farm of the pool
(far / 'closed').write_text('1')
assert not q.waiting_elsewhere()
(far / 'closed').unlink()
(pool / 'B' / 'stop.flag').write_text('')
assert not q.waiting_elsewhere()
c = q.claim_late(prefer_group=0, ready=lambda g: g == 0)
assert c is not None and c.late and c.frames == [1000, 1013, 999, 1014] and c.group == 0 and c.expect_s == 20, vars(c)
age(farm / 'claimed' / (late + '@w1'), 4000)
assert fq.Queue(farm, 'w2').take_slow() is None and not os.listdir(farm / 'dups')            # no second worker for extra frames
q.release(c)
assert os.listdir(farm / 'late') == [late] and not os.listdir(farm / 'todo')                  # given back to late/, never to todo/
c = q.claim_late()
(farm / 'workers/w1.hb').unlink()                    # its worker dies
age(farm / 'claimed' / (late + '@w1'), 200)
age(farm / 'claimed' / (body.base + '@w1'), 200)
(farm / 'workers/w2.hb').touch()
back = fq.Queue(farm, 'w2').requeue_dead()
assert sorted(os.listdir(farm / 'late')) == [late] and os.listdir(farm / 'todo') == [body.base] and len(back) == 2, back
assert fq.handles(farm) == {'S1': dict(asked=2, have=0, frames=0)}
for fid in (1000, 1013, 1014):                       # one each side, and the second only after the shot
    write(farm / 'out' / ('%04d.json' % fid), dict(frame=fid))
fq.Queue(farm, 'w2').handle_note(0, sid='S1', asked=2, why='held at frame -1')
assert fq.handles(farm, plan) == {'S1': dict(asked=2, have=1, frames=3, ended='held at frame -1')}, fq.handles(farm, plan)
print('extra frames: behind every frame of a shot here and in the pool, back to late/, no second worker, numbers never shared', flush=True)

# ---------------------------------------------------------------- 5. the scheduler's book
farm = farm_dir('book')
groups = [dict(sid='S1', frames=16, expect_s=300.0, handle=1), dict(sid='S2', frames=16, expect_s=300.0), dict(sid='S3', frames=4, expect_s=300.0)]
layout = [(0, 8, 2), (8, 8, 2), (16, 2, 2)]
book = fp.Book(farm, groups, [(40.0, 'measured'), (40.0, 'measured'), (300.0, 'budget')], layout)
t0 = time.time() - 500
rec = book.look(t0)
assert [g['source'] for g in rec['groups']] == ['measured', 'measured', 'budget'] and rec['order'] == 'spread'
assert rec['left_gpu_s'] == 16 * 40 + 16 * 40 + 4 * 300 and rec['handle_left_gpu_s'] == 2 * 40
assert [g.get('handle') for g in rec['groups']] == [1, None, None] and rec['groups'][0]['chunks'] == [0, 8] and rec['groups'][0]['per'] == 2


def receipt(fid, begin, cost, stamp=True):
    r = dict(frame=fid, render_s=cost)
    if stamp:
        r['begin'] = begin
    write(farm / 'out' / ('%04d.json' % fid), r)
    if not stamp:                                    # a receipt of an older worker: the file's own time less the render
        os.utime(farm / 'out' / ('%04d.json' % fid), (begin + cost, begin + cost))


def claimed(name, frames, at):
    write(farm / 'claimed' / name, dict(frames=frames))
    os.utime(farm / 'claimed' / name, (at, at))


# S1: four workers begin together at t0; the two quick chunks (frames 1-2 and 5-6, 20 s a frame) are back, the dear
# ones (60 s a frame) have one frame back each and render their second
for fid, begin, cost in ((1001, 0, 20), (1002, 20, 20), (1005, 0, 20), (1006, 20, 20), (1003, 0, 60), (1007, 0, 60)):
    receipt(fid, t0 + begin, cost, stamp=fid != 1005)
claimed('g00_c0001_e00600.json@a', [1003, 1004], t0)
claimed('g00_c0003_e00600.json@b', [1007, 1008], t0)
claimed('g00_c0004_e00600.json@c', [1009, 1010], t0 + 40)     # the two quick workers went on at t0 + 40
claimed('g00_c0005_e00600.json@d', [1011, 1012], t0 + 40)
claimed('g00_c0007_e00600.json@e', [1015, 1016], t0 - 5000)   # a worker that hangs: not a dear frame
write(farm / 'out' / '1000.json', dict(frame=1000, render_s=33.0, begin=t0, handle=True))       # an extra frame
write(farm / 'out' / '1099.json', dict(frame=1099, render_s=1.0, begin=t0))                     # nobody's picture
rec = book.look(t0 + 70)
g = rec['groups'][0]
# the frames in flight were begun at t0 + 60 (after the first frame of their chunk) and t0 + 40: the frames begun
# before t0 + 40 are all back, the dear ones too -> (20 + 20 + 20 + 20 + 60 + 60) / 6; the mean of all would be the same
# here, the mean of the first to come back (four at 20 s) would be half the price
assert g['published'] == 6 and g['used'] == 6 and g['source'] == 'calibrated' and abs(g['frame_s'] - 200 / 6) < 1e-3, g
assert g['flying'] == 4 and g['handle_published'] == 1, g
want = 200 / 6
left = want * (10 - 4) + 2 * max(want - 10, .25 * want) + 2 * max(want - 30, .25 * want)
assert abs(rec['left_gpu_s'] - (left + 16 * 40 + 4 * 300)) < .2, (rec['left_gpu_s'], left)
assert rec['handle_left_gpu_s'] == round(want * 1, 1) and rec['ratio'] is None, rec
# 30 s later the quick workers' frames (begun at t0 + 40, 20 s) are back and the dear ones still render: frames begun
# after t0 + 60 would be the quick ones only, they do not count
for fid, begin in ((1009, 40), (1011, 40), (1010, 60), (1012, 60)):
    receipt(fid, t0 + begin, 20)
(farm / 'claimed' / 'g00_c0004_e00600.json@c').unlink()
(farm / 'claimed' / 'g00_c0005_e00600.json@d').unlink()
rec = book.look(t0 + 100)
g = rec['groups'][0]
assert g['published'] == 10 and g['used'] == 8 and abs(g['frame_s'] - 240 / 8) < 1e-3 and g['flying'] == 2, g
assert abs(rec['ratio'] - 240 / 320) < 1e-3 and [x['source'] for x in rec['groups']] == ['calibrated', 'scene', 'scene'], rec
assert abs(rec['groups'][1]['frame_s'] - 30.0) < 1e-3 and abs(rec['groups'][2]['frame_s'] - 225.0) < 1e-3
need = fp.need(rec, groups, t0)
assert need['frames'] == 36 and need['opened'] == t0 and abs(need['gpu_hours'] - (32 * 40 + 4 * 300) / 3600) < 1e-9
assert abs(need['plan_gpu_hours'] - 36 * 300 / 3600) < 1e-9 and abs(need['now_gpu_hours'] - (32 * 30 + 4 * 225) / 3600) < 1e-6
assert need['remaining_frames'] == 26 and abs(need['remaining_gpu_hours'] - rec['left_gpu_s'] / 3600) < 1e-9
assert need['remaining_gpu_hours'] < need['now_gpu_hours'] and need['source'] == dict(calibrated=16, scene=20), need['source']
assert need['handle_frames'] == 2 and abs(need['handle_gpu_hours'] - 2 * 40 / 3600) < 1e-9 and need['handle_remaining_gpu_hours'] > 0
assert set(need['by_shot']) == {'S1', 'S2', 'S3'} and need['by_shot']['S1']['source'] == 'calibrated' and need['updated'] == rec['at']
# receipts without a render time (they count as published, they price nothing) and a broken one (read again next time)
write(farm / 'out' / '2001.json', dict(frame=2001))
(farm / 'out' / '2002.json').write_text('{')
rec = book.look(t0 + 101)
assert rec['groups'][1]['published'] == 1 and rec['groups'][1]['used'] == 0, rec['groups'][1]
write(farm / 'out' / '2002.json', dict(frame=2002, render_s=30.0, begin=t0))
assert book.look(t0 + 102)['groups'][1]['published'] == 2
assert fp.read(root / 'nowhere') == {} and fp.prices(root / 'nowhere') == {}
print('the book of a running farm: frames begun together, frames in flight, the scene ratio, the need file', flush=True)
print('farm_price PASS')
