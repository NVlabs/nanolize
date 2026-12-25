# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the frames of a farm cost. Standard library only: the render worker reads the prices inside Blender's Python.

The plan of a farm (farm/plan.json) and its chunks are laid out as they always were. The price is kept beside them:

  RUN/farm_forecast.json   before the farm opens: the GPU hours the run will ask for and about when (sched.forecast):
      gpu_hours, at (when the farm is expected to open), measured, frames, stage (the stage that wrote it), source
      ({where the price comes from: frames priced that way}, and under "at" how the opening time was made:
      limits, measured or now; see opens_in), at_from, by_shot, handle_gpu_hours, written
  RUN/farm_need.json       from the opening on, every minute (see `need`): frames, gpu_hours (the whole farm at its
      opening price), opened, remaining_gpu_hours and remaining_frames (what has not come back, at the price of
      now), now_gpu_hours, plan_gpu_hours, handle_frames, handle_gpu_hours, handle_remaining_gpu_hours, source,
      ratio, by_shot, updated
  RUN/farm/price.json      the same per shot, for the workers and for the node supply:
      {"at": time, "order": "spread", "left_gpu_s": s, "handle_left_gpu_s": s, "ratio": real/priced or null,
       "groups": [{"sid": "S1", "frame_s": seconds per frame now, "source": where that number comes from,
                   "open_s": the price at the opening, "open_source": ..., "plan_s": expect_s of the plan,
                   "frames": n, "published": n, "used": frames the price was read from, "flying": frames being
                   rendered (counted in left_gpu_s with what is left of their price), "chunks": [first, count],
                   "per": frames per chunk, "handle": extra frames each side or 0, "handle_published": n}, ...]}

Where a price comes from, the best first:
  calibrated  the mean render time of the shot's own frames that came back (see `cohort`)
  scene       the shot's opening price times real/priced of the frames of the scene that came back
  measured    the render time of the middle frame of the very file the farm renders, as the farm renders it: the
              finish report when a finish won, else the frame of the file as it is that the finish stage rendered
              for its comparison, else the lock check's middle still where that was rendered as the file is saved
  timed       the lock check's middle frame rendered once more with the motion blur the file is saved with, only to
              be timed (`farm_frame` of check.json), where the stills the judges see were rendered without it
  still       the time of that sharp still, where the lock has no timed frame (it was short of time, or is a lock
              of before): a floor, the farm's frame costs this or more
  estimate    the lock check's extrapolation from 16 and 48 samples, capped at the size budget (expect_s of the plan)
  budget      the size budget
"""
import json
import math
import os
import time
from pathlib import Path

SOURCES = ('calibrated', 'scene', 'measured', 'timed', 'still', 'estimate', 'budget')
K_SHOT = 4              # frames of a shot that must have come back before their mean is the shot's price
K_SCENE = 8             # frames of the scene that must have come back before their ratio is used for the other shots
RATIO = (0.25, 4.0)     # a scene's ratio outside this is a measuring fault, not a price
IN_FLIGHT = 0.25        # a frame being rendered still costs at least this share of its price, however long it has run
MAX_HANDLE = 48


def good(x):
    """A positive finite number, or None."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and x > 0 else None


def opening(measured=None, estimate=None, budget=None, still=None, timed=None):
    """(seconds per frame, source) before a frame of the farm has come back."""
    for value, source in ((measured, 'measured'), (timed, 'timed'), (still, 'still'), (estimate, 'estimate'), (budget, 'budget')):
        if good(value) is not None:
            return good(value), source
    return 60.0, 'budget'


def cohort(published, flying):
    """The render times that may be averaged. published: [(begin, render_s)] of the frames of one shot that came back;
    flying: the times at which the frames of that shot still being rendered were begun. Of frames begun together the
    quick ones come back first, so the mean of what has come back runs low: by 30 % on a farm of 63 workers in the
    archive. Counted are the frames begun before the earliest one that is still out; of those, every one has come
    back, the dear ones too."""
    first = min(flying) if flying else math.inf
    return [float(r) for b, r in published if b < first and good(r) is not None]


def revise(opened, seen):
    """opened: [(seconds, source)] per shot at the opening; seen: [[render_s, ...]] per shot (see cohort).
    Returns ([(seconds, source, frames used)], ratio or None)."""
    n = sum(len(v) for v in seen)
    ratio = None
    if n >= K_SCENE:
        priced = sum(p * len(v) for (p, _), v in zip(opened, seen))
        if priced > 0:
            ratio = sum(sum(v) for v in seen) / priced
            if not RATIO[0] <= ratio <= RATIO[1]:
                ratio = None
    out = []
    for (p, source), v in zip(opened, seen):
        if len(v) >= K_SHOT:
            out.append((sum(v) / len(v), 'calibrated', len(v)))
        elif ratio is not None and p > 0:         # (a shot with no price has no frame to render: sched.farm_book, 'adopted')
            out.append((p * ratio, 'scene', len(v)))
        else:
            out.append((p, source, len(v)))
    return out, ratio


def remaining(price, waiting, flying, now):
    """GPU seconds one shot still asks for. waiting: its frames that nobody has begun; flying: the times at which
    the frames being rendered were begun. A frame being rendered is counted with what is left of its price, and never
    below IN_FLIGHT of it: counted in full, the frames in flight overstate the rest of a farm by 13 % at half time
    and by 29 % at three quarters (archive, 27 farms); with this rule the rest is off by 3 to 4 %."""
    return price * waiting + sum(max(price - (now - b), IN_FLIGHT * price) for b in flying)


def opens_in(fix_s, finish, locks, shares, allow=480.0):
    """(seconds from the end of the shot stage to the opening of the farm, how that was made). Between the two lie
    the fix stage (the fix sessions, then a lock check of every fixed shot) and, with `finish`, the finish stage
    (renders of the same kind, then judges). fix_s: the time limit of a fix session; locks: the seconds this run's
    own lock checks took so far, from the moment they were handed out; shares: the share of its time limit that
    each shot author's session of this run used.

    'measured': the fix sessions at the authors' middle share of their limit (between a half and the whole of it),
    plus the slowest lock check (a stage waits for its last task), plus for the finish a lock check of middle
    length. 'limits': nothing was measured, each stage is given `allow` seconds over its sessions, as it was before.
    Over the 20 archived farms with real sessions the limits said the farm would open 3.2 minutes later than it did
    on average (up to 11; more than 2 minutes late for 13); measured, 0.9 minutes earlier on average (between 4.2
    early and 5.3 late; more than 2 minutes late for 4). An order that is early costs idle GPU minutes, one that
    is late costs the wait in the queue, so the measured share is not rounded up."""
    locks = sorted(float(x) for x in locks if good(x) is not None)
    if not locks:
        return float(fix_s) + allow * (2 if finish else 1), 'limits'
    share = sorted(min(1.0, max(0.5, float(x))) for x in shares if good(x) is not None)
    return float(fix_s) * (share[len(share) // 2] if share else 1.0) + locks[-1] + (locks[len(locks) // 2] if finish else 0.0), 'measured'


def finish_in(finish, locks, allow=480.0):
    """(seconds from the end of the fix stage to the opening of the farm, how that was made): see opens_in."""
    locks = sorted(float(x) for x in locks if good(x) is not None)
    if not finish:
        return 0.0, 'now'
    return (locks[len(locks) // 2], 'measured') if locks else (allow, 'limits')


def error(rows):
    """Frame-weighted absolute error of prices. rows: [(frames, price, real seconds per frame)]."""
    real = sum(n * a for n, _, a in rows)
    return sum(n * abs(p - a) for n, p, a in rows) / real if real else None


def chunk_frames(expect_s):
    """The frames of one chunk of a shot whose frame is priced at expect_s seconds: about 200 seconds of one GPU,
    two frames at least and eight at most. The scene's farm, the price of a long take and the relook cut by it."""
    return int(max(2, min(8, round(200 / max(expect_s, 1)))))


def spread(rank, count):
    """The place of chunk `rank` of `count` in the order in which a shot's chunks are taken: the bits of the rank
    read backwards, so that the first chunks taken lie evenly over the shot (0, 1/2, 1/4, 3/4, 1/8, ...). Frames
    taken from one end say little about the other end: over the archive the first tenth of a shot missed the cost
    of the rest by 7.4 %, a tenth spread over the shot by 0.6 %."""
    bits = max(1, (max(count, 1) - 1).bit_length())
    return int(format(rank & ((1 << bits) - 1), '0%db' % bits)[::-1], 2)


def taken(count, order='spread'):
    """The chunks of one shot (0 .. count-1) in the order they are taken. 'name': as they are numbered. 'spread': the
    first half spread over the shot (see `spread`), the other half as numbered. The first half prices the shot;
    the second half keeps the last chunks out next to each other, so that they cost about the same and end together:
    in the model of the archive a farm whose chunks are all spread ends 1.1 % later than by name (the last chunks
    out are then of any cost; any random order does the same), this order 0.4 % (as much as by name backwards)."""
    ranks = list(range(max(0, int(count))))
    if order != 'spread':
        return ranks
    first = sorted(ranks, key=lambda r: spread(r, count))
    half = (len(ranks) + 1) // 2
    return first[:half] + sorted(first[half:])


def handle_ids(base, frames, handle):
    """The pictures of the extra frames of one shot, the nearest first and the two ends in turn: frame 0, frame N+1,
    frame -1, frame N+2, ... Only as many count as are there on both sides."""
    out = []
    for k in range(1, handle + 1):
        out += [base + 1 - k, base + frames + k]
    return out


def fit_handles(frames, asked):
    """The extra frames each shot can have, so that the pictures of neighbouring shots never share a number: shot i
    owns (i+1)*1000 + f, its extra frames reach down to 1-H and up to N+H, and the next shot begins 1000 higher.
    frames: [N per shot]; asked: [H per shot]. A shot that has no room gets fewer, or none: a shot of 977 frames
    with 12 extra frames each side ends at picture 1989, so the shot after it can have 11 before its first frame
    (1990 .. 2000), not 12. For neighbours: frames + H + H of the next <= 1000."""
    out = []
    for i, (n, h) in enumerate(zip(frames, asked)):
        h = max(0, min(int(h or 0), MAX_HANDLE, 999 - int(n)))          # its own tail stays below the next thousand
        if i:                                                           # its head stays above the tail of the shot before
            h = max(0, min(h, 1000 - int(frames[i - 1]) - out[i - 1]))
        out.append(h)
    return out


def plan_handles(groups, asked):
    """Write the extra frames each shot gets into the groups of a plan: `handle` for a shot that gets some, and
    `handle_asked` beside it for a shot that gets fewer than were asked for (with no `handle` at all: a shot that
    has none, and the plan says that it was asked). Returns [(shot id, asked, got)] of the shots that got fewer.
    This is the only place a plan's `handle` is written, so no plan asks for a picture another shot owns."""
    asked = [max(0, min(int(a or 0), MAX_HANDLE)) for a in asked]
    short = []
    for g, a, h in zip(groups, asked, fit_handles([int(g.get('length') or g['frames']) for g in groups], asked)):
        if h:
            g['handle'] = h
        if h < a:
            g['handle_asked'] = a
            short.append((g['sid'], a, h))
    return short


def own_handles(groups):
    """Per group of a plan, the pictures that are its extra frames and nobody else's, whatever the plan says: its
    `handle` cut down by the rule of fit_handles. The render worker publishes an extra frame only under one of
    these numbers, so a plan or a chunk that was written by hand cannot make it overwrite another shot's picture."""
    try:
        frames = [int(g['frames']) for g in groups]
        fit = fit_handles(frames, [0 if g.get('pick') else g.get('handle') for g in groups])
    except (TypeError, ValueError, KeyError):
        return [set() for _ in groups]
    return [set(handle_ids((i + 1) * 1000, n, h)) for i, (n, h) in enumerate(zip(frames, fit))]


def read(farm):
    """farm/price.json, or {}."""
    try:
        rec = json.loads((Path(farm) / 'price.json').read_text())
        return rec if isinstance(rec, dict) else {}
    except (OSError, ValueError):
        return {}


def prices(farm, rec=None):
    """{group index: seconds per frame now} for the groups that have a price."""
    rec = read(farm) if rec is None else rec
    out = {}
    for i, g in enumerate(rec.get('groups') or []):
        if isinstance(g, dict) and good(g.get('frame_s')) is not None:
            out[i] = good(g['frame_s'])
    return out


def left_s(farm, plan=None, done=None):
    """GPU seconds of the frames of the shots that have not come back, at the price of now (the plan's price for a
    farm without price.json). For the node supply. plan: farm/plan.json if already read; done: the names in farm/out."""
    farm = Path(farm)
    if plan is None:
        try:
            plan = json.loads((farm / 'plan.json').read_text())
        except (OSError, ValueError):
            return 0.0
    if done is None:
        try:
            done = {x for x in os.listdir(farm / 'out') if x.endswith('.json') and not x.startswith('.')}
        except OSError:
            done = set()
    price, total = prices(farm), 0.0
    for gi, g in enumerate(plan.get('groups') or []):
        try:
            ids = g.get('pick') or range(1, int(g.get('frames') or 0) + 1)
            cost = price.get(gi, float(g.get('expect_s') or 0))
            total += cost * sum(1 for i in ids if '%04d.json' % ((gi + 1) * 1000 + int(i)) not in done)
        except (TypeError, ValueError, AttributeError):
            pass
    return total


class Book:
    """What the scheduler has seen of a farm that runs, kept from one look to the next: each look reads only the
    receipts that are new."""

    def __init__(self, farm, groups, opened, layout=None, order='spread', slow=(2.0, 45.0)):
        """groups: the groups of the plan; opened: [(seconds, source)] per group; layout: [(first chunk, chunks,
        frames per chunk)] per group."""
        self.farm, self.groups, self.opened = Path(farm), groups, [(float(p), s) for p, s in opened]
        self.layout, self.order, self.slow = layout or [None] * len(groups), order, slow
        self.owner, self.extra = {}, {}
        for gi, g in enumerate(groups):
            base = (gi + 1) * 1000
            for f in g.get('pick') or range(1, int(g['frames']) + 1):
                self.owner[base + int(f)] = gi
            for fid in handle_ids(base, int(g['frames']), int(g.get('handle') or 0)):
                self.extra[fid] = gi
        self.read, self.rows, self.done, self.came = set(), [[] for _ in groups], [0] * len(groups), [0] * len(groups)
        self.end, self.flying = {}, [[] for _ in groups]     # picture: when it came back; per shot: begin of each frame in flight
        self.now = [(p, s, 0) for p, s in self.opened]
        self.ratio = None

    def look(self, now=None):
        """Read what is new and price again. Returns the record for farm/price.json."""
        now = time.time() if now is None else now
        try:
            names = [x for x in os.listdir(self.farm / 'out') if x.endswith('.json') and not x.startswith('.') and x not in self.read]
        except OSError:
            names = []
        for x in names:
            try:
                fid = int(x[:-5])
                rec = json.loads((self.farm / 'out' / x).read_text())
            except (OSError, ValueError):
                continue                             # being written, or no receipt: looked at again next time
            self.read.add(x)
            if fid in self.owner:
                gi = self.owner[fid]
                self.done[gi] += 1
                cost = good(rec.get('render_s')) if isinstance(rec, dict) else None
                if cost is not None:
                    begin = good(rec.get('begin'))
                    if begin is None:                # a receipt without it: the file's own time less the render
                        try:
                            begin = (self.farm / 'out' / x).stat().st_mtime - cost
                        except OSError:
                            continue
                    self.rows[gi].append((begin, cost))
                    self.end[fid] = begin + cost
            elif fid in self.extra:
                self.came[self.extra[fid]] += 1
        flying = [[] for _ in self.groups]
        try:
            held = os.listdir(self.farm / 'claimed')
        except OSError:
            held = []
        for name in held:
            try:
                base = name.partition('@')[0]
                g, _, e = base[:-5].split('_')
                gi, named = int(g[1:]), float(e[1:])
                if g[0] != 'g' or not 0 <= gi < len(self.groups):
                    continue                         # extra frames are no part of the price of the shot
                age = now - (self.farm / 'claimed' / name).stat().st_mtime
            except (OSError, ValueError, IndexError):
                continue
            per = (self.layout[gi] or (0, 0, 1))[2]
            if age > self.slow[0] * max(named, per * self.now[gi][0]) + self.slow[1]:
                continue                             # far behind its time: a worker that hangs is not a dear frame
            try:
                ids = [int(f) for f in json.loads((self.farm / 'claimed' / name).read_text())['frames']]
            except (OSError, ValueError, KeyError, TypeError):
                continue                             # finished or given back since the listing
            back = [self.end[f] for f in ids if f in self.end]
            if len(back) < len(ids):                 # the frame it renders now was begun when the one before came back
                flying[gi].append(max([now - age] + back))
        self.flying = flying
        self.now, self.ratio = revise(self.opened, [cohort(r, f) for r, f in zip(self.rows, flying)])
        return self.record(now)

    def record(self, now=None):
        now = time.time() if now is None else now
        rows, left, hleft = [], 0.0, 0.0
        for gi, g in enumerate(self.groups):
            p, source, used = self.now[gi]
            n = len(g.get('pick') or ()) or int(g['frames'])
            h = int(g.get('handle') or 0)
            out = max(0, n - self.done[gi])
            fly = self.flying[gi][:out]
            left += remaining(p, out - len(fly), fly, now)
            hleft += p * max(0, 2 * h - self.came[gi])
            row = dict(sid=g['sid'], frame_s=round(p, 3), source=source, open_s=round(self.opened[gi][0], 3), open_source=self.opened[gi][1],
                       plan_s=g.get('expect_s'), frames=n, published=self.done[gi], used=used, flying=len(fly))
            if self.layout[gi]:
                row.update(chunks=list(self.layout[gi][:2]), per=self.layout[gi][2])
            if h:
                row.update(handle=h, handle_published=self.came[gi])
            rows.append(row)
        return dict(at=now, order=self.order, left_gpu_s=round(left, 1), handle_left_gpu_s=round(hleft, 1),
                    ratio=None if self.ratio is None else round(self.ratio, 4), groups=rows)


def need(rec, plan_groups, opened_at):
    """RUN/farm_need.json from a price record: the whole farm at its opening price and at the price of now, what is
    left, the extra frames apart, and how many frames stand on which source."""
    groups = rec['groups']
    sources = {}
    for g in groups:
        sources[g['source']] = sources.get(g['source'], 0) + g['frames']
    return dict(frames=sum(g['frames'] for g in groups),
                gpu_hours=sum(g['open_s'] * g['frames'] for g in groups) / 3600,
                opened=opened_at,
                plan_gpu_hours=sum(float(p.get('expect_s') or 0) * (len(p.get('pick') or ()) or int(p['frames'])) for p in plan_groups) / 3600,
                now_gpu_hours=sum(g['frame_s'] * g['frames'] for g in groups) / 3600,
                remaining_gpu_hours=rec['left_gpu_s'] / 3600, remaining_frames=sum(g['frames'] - g['published'] for g in groups),
                handle_frames=sum(2 * g.get('handle', 0) for g in groups),
                handle_gpu_hours=sum(2 * g.get('handle', 0) * g['open_s'] for g in groups) / 3600,
                handle_remaining_gpu_hours=rec['handle_left_gpu_s'] / 3600, source=sources, ratio=rec.get('ratio'), updated=rec['at'],
                by_shot={g['sid']: dict(frame_s=g['frame_s'], source=g['source'], open_s=g['open_s'], open_source=g['open_source'],
                                        plan_s=g.get('plan_s'), frames=g['frames'], published=g['published']) for g in groups})
