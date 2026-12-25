# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Pull queue on a shared filesystem. Standard library only, so it runs inside Blender's Python.

Layout of a farm directory:
  todo/     g05_c0123_e0180.json        one chunk of frames that nobody holds (e = expected seconds at the plan's price,
                                        whole seconds: a name, not a price; see Queue.price)
  late/     h05_c0456_e0090.json        the extra frames of a shot ("handles"): taken only when no frame of a shot
                                        waits here or in another farm of the pool; never returned to todo/
  handles/  g05.json                    how the extra frames of a shot ended (written by the worker that did them)
  price.json                            what a frame of each shot costs now, and the order chunks are taken in (farmprice.py)
  claimed/  g05_c0123_e0180.json@WID    held by worker WID (mtime = time of the claim)
  done/     g05_c0123_e0180.json        every frame of the chunk is published
  dups/     g05_c0123_e0180.json        a second worker has taken a copy of a slow chunk
  workers/  WID.hb                      touched every 15 s while the worker's wrapper is alive
  out/      0001.png 0001.jpg 0001.json published frames; the .json is written last and means "done"
  records/  WID.jsonl                   one line per rendered frame (timings, checks)
  bad/      NODE-gpuN-JOB.json          a worker that failed its health check or produced a rejected frame

A claim is one atomic rename, so two workers can never hold the same chunk. Frames are published one
by one, so a chunk that comes back to the queue only costs the frames that were not finished.

What happens to a chunk is written to the film's event file (records.py; `redo.py` moves the farm folder away, not
that file): taken (with the time since which it waited), done (with the seconds it was held), back (why)."""
import json
import os
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import farmfit  # noqa: E402
import farmprice  # noqa: E402
try:
    import records
except Exception:                                    # the queue works without its record
    records = None

DEAD_AFTER = 90.0      # seconds without a heartbeat before a worker's chunks go back to the queue
SLOW_FACTOR = 2.0      # a chunk held longer than this times its expected duration gets a second worker
SLOW_GRACE = 45.0
MIN_MEAN, MIN_STD = 0.004, 0.002       # a frame darker or flatter than this is rejected (fractions of full scale)


def fits(seconds, deadline):
    """The worker leaves the farm's usual margin for a slow render and for giving work back."""
    return farmfit.fits(seconds, deadline, time.time())     # the one rule of the farm (farmfit.py)


def chunk_name(group_index, chunk_index, expect_s, late=False):
    return f'{"h" if late else "g"}{group_index:02d}_c{chunk_index:04d}_e{int(round(expect_s)):05d}.json'


def parse(name):
    """g05_c0123_e0180.json[@WID] -> (group, chunk, expect_s, base name, owner or None); h05_... is a chunk of extra frames"""
    base, _, owner = name.partition('@')
    g, c, e = base[:-5].split('_')
    return int(g[1:]), int(c[1:]), float(e[1:]), base, owner or None


def is_late(name):
    return name.startswith('h')


def handle_verdict(edge, step):
    """May an extra frame be shown? edge: how much the picture changes between the two frames of the shot at that end;
    step: how much between the extra frame and the frame before it, towards the shot (both: mean change of the
    thumbnail, as in the farm's records). Returns None, or why not: 'held' when the shot moves at its end and the
    picture stops beyond it (an animation that is only defined inside the shot holds its last value: an editor who
    lengthened the shot into such frames would get a freeze), 'jump' when the picture changes six times as much as
    at the end of the shot and by more than 1 % of full scale (something is switched on or off outside the shot)."""
    if edge >= 2e-4 and step < 0.05 * edge:
        return 'held'
    if step > 0.01 and step > 6 * edge:
        return 'jump'
    return None


class Chunk:
    def __init__(self, base, frames, group, expect_s, dup=False, owner=None, named_s=None):
        self.base, self.frames, self.group, self.expect_s, self.dup, self.owner = base, frames, group, expect_s, dup, owner
        self.named_s, self.late = expect_s if named_s is None else named_s, is_late(base)

    def __repr__(self):
        return f'<{self.base} frames {self.frames[0]}-{self.frames[-1]} dup={self.dup}>'


class Queue:
    def __init__(self, farm, wid):
        self.farm = Path(farm)
        self.wid = wid
        self.todo, self.claimed, self.done_dir = self.farm / 'todo', self.farm / 'claimed', self.farm / 'done'
        self.dups, self.workers, self.out = self.farm / 'dups', self.farm / 'workers', self.farm / 'out'
        self.late = self.farm / 'late'
        self._price = (None, {}, {}, 'name')         # (file time, {group: s per frame}, {group: (first chunk, chunks, frames per chunk)}, order)
        self._tail = {}                              # {group: frames of its last chunk}, where the price book gives the shot's frames
        self.lease = None                            # when the holder of this queue ends: it claims only what fits (farmfit.py); None: anything
        self.nofit = False                           # the last claim left chunks waiting because none of them fits the lease

    # ---- the price of now (farm/price.json, rewritten by the scheduler while frames come back)
    def price(self):
        """({group: seconds per frame}, {group: (first chunk, chunks, frames per chunk)}, order). A farm without
        price.json has none: then a chunk costs what its name says and chunks are taken by name, as before."""
        try:
            stamp = (self.farm / 'price.json').stat().st_mtime_ns
        except OSError:
            return {}, {}, 'name'
        if stamp != self._price[0]:
            rec = farmprice.read(self.farm)
            spans = {i: (int(g['chunks'][0]), int(g['chunks'][1]), max(1, int(g.get('per') or 1))) for i, g in enumerate(rec.get('groups') or [])
                     if isinstance(g, dict) and isinstance(g.get('chunks'), list) and len(g['chunks']) == 2}
            self._tail = {}
            for i, (_, count, per) in spans.items():
                try:
                    self._tail[i] = min(per, max(1, int(rec['groups'][i]['frames']) - per * (count - 1)))
                except (KeyError, TypeError, ValueError):
                    pass
            self._price = (stamp, farmprice.prices(self.farm, rec), spans, rec.get('order') or 'name')
        return self._price[1:]

    # ---- does a chunk fit the time its taker has left (farmfit.py: one rule for the worker, the node and the supply)
    def bound(self, name, book=None):
        """Seconds a waiting chunk costs, without reading it: a whole chunk of its shot at the price of now (the last
        chunk of a shot: the frames the price book leaves for it), or what its name says in a farm without prices
        (and for a priced shot whose layout the price book does not give: the name, and not less than one frame).
        book: self.price(), for a caller that asks for many chunks."""
        g, c, e, _, _ = parse(name)
        price, spans, _ = book or self.price()
        if g in price and g in spans:
            first, count, per = spans[g]
            return price[g] * (self._tail.get(g, per) if c == first + count - 1 else per)
        return max(e, price[g]) if g in price else e

    def cost(self, name, folder=None):
        """Seconds a chunk still costs: its frames that are not published, at the price of now (of a chunk that
        somebody holds, part may be done). None when it cannot be read."""
        g, _, e, _, _ = parse(name)
        try:
            frames = json.loads(((folder or self.todo) / name).read_text())['frames']
        except (OSError, ValueError, KeyError):
            return None
        per_frame = self.price()[0].get(g, e / max(1, len(frames)))
        return per_frame * sum(1 for f in frames if not self.published(f))

    def fits(self, name, end, now, folder=None, book=None, open_group=None):
        """Does this chunk fit a taker that ends at `end`? A worker that has the chunk's shot open (open_group) asks
        for one frame of it: it renders the frames that fit and gives the rest back (frames are published one by
        one), so the last minutes of a node are not lost to a chunk of several frames. A taker that would have to
        open the scene first asks for the whole chunk, by `bound`: no chunk that waits is read, however many wait.
        Of a chunk that somebody holds (folder: claimed/, for a second worker) what is left of it is asked."""
        g = parse(name)[0]
        book = book or self.price()
        if g == open_group and g in book[0]:
            return farmfit.fits(book[0][g], end, now)
        if folder is None:
            return farmfit.fits(self.bound(name, book), end, now)
        cost = self.cost(name, folder)
        return cost is not None and farmfit.fits(cost, end, now)

    def least(self, frame=False):
        """Seconds of the cheapest chunk that waits in todo/ (by `bound`: no chunk is read), None when none waits or
        the farm cannot be read. frame=True: of the cheapest frame among them (the price of its shot; the whole
        chunk where the farm has no price): what a worker that has the shot open asks for. Asked every second by
        every node: it must not raise, whatever lies in the folder."""
        out = None
        try:
            book = self.price()
            for n in os.listdir(self.todo):
                if not n.endswith('.json'):
                    continue
                try:
                    b = book[0].get(parse(n)[0], self.bound(n, book)) if frame else self.bound(n, book)
                except (ValueError, IndexError):     # not the name of a chunk
                    continue
                out = b if out is None or b < out else out
        except Exception:
            return None
        return out

    def takeable(self, end, now=None):
        """True when a chunk waits that a taker ending at `end` has the time for, the whole of it: what a node asks
        before it starts a worker (the worker would have to open the scene first)."""
        least = self.least()
        return least is not None and farmfit.fits(least, end, time.time() if now is None else now)

    def _home(self, base):
        """Where a chunk that is given back belongs: extra frames never enter todo/, where a node would take them
        for frames of a shot."""
        return self.late if is_late(base) else self.todo

    def note(self, what, base, **kw):
        if records is not None:
            if self.farm.name.startswith('ahead-'):
                kw['ahead'] = self.farm.name
            records.event(self.farm.parent, 'chunk', what=what, chunk=base[:-5] if base.endswith('.json') else base, by=self.wid, **kw)

    # ---- frames
    def published(self, f):
        return (self.out / f'{f:04d}.json').exists()

    # ---- housekeeping that every worker does for the others
    def _alive(self, owner, now):
        try:
            return now - (self.workers / f'{owner}.hb').stat().st_mtime < DEAD_AFTER
        except OSError:
            return False

    def requeue_dead(self):
        now = time.time()
        back = []
        for name in os.listdir(self.claimed):
            _, _, _, base, owner = parse(name)
            if owner == self.wid or self._alive(owner, now):
                continue
            try:
                if now - (self.claimed / name).stat().st_mtime < DEAD_AFTER:
                    continue  # just claimed; the heartbeat file may not be visible yet
                os.rename(self.claimed / name, self._home(base) / base)
                back.append(name)
                self.note('back', base, why='its worker %s is gone' % owner)
            except OSError:
                pass
        return back

    def requeue_own(self):
        """Called when a worker process starts: chunks left by an earlier process with the same id."""
        back = []
        for name in os.listdir(self.claimed):
            _, _, _, base, owner = parse(name)
            if owner == self.wid:
                try:
                    os.rename(self.claimed / name, self._home(base) / base)
                    back.append(base)
                    self.note('back', base, why='its worker started again')
                except OSError:
                    pass
        return back

    # ---- claim
    def _read(self, path, base, group, expect_s, **kw):
        """The chunk with its frames, at the price of now: frames times seconds per frame, exactly. The name keeps
        the plan's price in whole seconds (a one-frame tail at 0.3 s a frame is named e00000)."""
        frames = json.loads(Path(path).read_text())['frames']
        per_frame = self.price()[0].get(group)
        return Chunk(base, frames, group, expect_s if per_frame is None else per_frame * len(frames), named_s=expect_s, **kw)

    def _order(self, group, names):
        """The chunks of one shot in the order they are taken: by name, or the first half spread over the shot
        (farmprice.taken)."""
        _, spans, order = self.price()
        if order != 'spread' or group not in spans:
            return names
        first, count, _ = spans[group]
        place = {rank: i for i, rank in enumerate(farmprice.taken(count, order))}
        return sorted(names, key=lambda ne: (place.get(parse(ne[0])[1] - first, count), ne[0]))

    def claim(self, prefer_group=None, only_group=False):
        """Take one chunk. Prefer the group this worker has already built; otherwise the group with the
        most remaining work per worker already on it. Returns None when there is nothing to take."""
        self.requeue_dead()
        self.nofit = False
        for _ in range(8):
            names = sorted(n for n in os.listdir(self.todo) if n.endswith('.json'))
            if names and self.lease is not None:     # only what fits the time left, whichever shot it belongs to
                now, book = time.time(), self.price()
                names = [n for n in names if self.fits(n, self.lease, now, book=book, open_group=prefer_group)]
                self.nofit = not names
            if not names:
                break
            groups = {}
            for n in names:
                g, _, e, _, _ = parse(n)
                groups.setdefault(g, []).append((n, e))
            if prefer_group in groups:
                order = [prefer_group]
            elif only_group:
                return None
            else:
                held = {}
                for n in os.listdir(self.claimed):
                    if not is_late(n):
                        g = parse(n)[0]
                        held[g] = held.get(g, 0) + 1
                price, spans, _ = self.price()
                if all(g in price and g in spans for g in groups):   # the work left at the price of now
                    work = {g: len(groups[g]) * spans[g][2] * price[g] for g in groups}
                else:                                                 # ... or as the names say
                    work = {g: sum(e for _, e in groups[g]) for g in groups}
                order = sorted(groups, key=lambda g: -work[g] / (1 + held.get(g, 0)))
            for g in order[:3]:
                for n, e in self._order(g, groups[g]):
                    dst = self.claimed / f'{n}@{self.wid}'
                    try:
                        os.rename(self.todo / n, dst)
                    except OSError:
                        continue  # somebody else got it
                    try:
                        waited_since = dst.stat().st_mtime      # when it was written to the queue, or last came back to it
                    except OSError:
                        waited_since = None
                    os.utime(dst)
                    chunk = self._read(dst, n, g, e)
                    self.note('taken', n, queued=waited_since, frames=len(chunk.frames), expect=e)
                    return chunk
            if only_group:
                return None
        return None if only_group else self.take_slow()

    def take_slow(self):
        """Nothing left in todo: take a copy of a chunk that is far behind its expected time."""
        now = time.time()
        price = self.price()[0]
        for name in sorted(os.listdir(self.claimed)):
            g, _, e, base, owner = parse(name)
            if owner == self.wid or is_late(base):   # extra frames get no second worker
                continue
            try:
                age = now - (self.claimed / name).stat().st_mtime
            except OSError:
                continue
            if age < SLOW_FACTOR * e + SLOW_GRACE:
                continue
            if self.lease is not None and not self.fits(name, self.lease, now, self.claimed):
                continue
            if g in price:
                # Behind the time of its name; is it behind the price of now too? The higher of the two decides, so
                # that a shot that turned out dearer than planned does not get second workers for every chunk.
                try:
                    n = len(json.loads((self.claimed / name).read_text())['frames'])
                except (OSError, ValueError, KeyError):
                    continue
                if age < SLOW_FACTOR * price[g] * n + SLOW_GRACE:
                    continue
            try:
                fd = os.open(self.dups / base, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, json.dumps({'by': self.wid, 'owner': owner, 'age': age, 'at': now}).encode())
                os.close(fd)
            except OSError:
                continue  # already has a second worker
            try:
                chunk = self._read(self.claimed / name, base, g, e, dup=True, owner=owner)
            except OSError:
                continue
            self.note('taken', base, copy_of=owner, held=age, frames=len(chunk.frames), expect=e)
            return chunk
        return None

    # ---- extra frames ("handles"): best effort, behind every frame of a shot
    def waiting_elsewhere(self, urgent=None):
        """Does another farm of this pool have frames of a shot waiting? (The runs of a pool are listed in its
        runs.txt; a run on its own has no such file.)"""
        run = self.farm.parent
        try:
            others = [Path(x) for x in (run.parent / 'runs.txt').read_text().split() if x]
        except OSError:
            return False
        for other in others:
            f = other / 'farm'
            try:
                if other.resolve() == run.resolve() or (other / 'stop.flag').exists() or (other / 'failed.flag').exists():
                    continue
                if urgent and not (other / 'blocked.json').exists() and urgent(other):
                    return True
                if (f / 'open').exists() and not (f / 'closed').exists() and any(n.endswith('.json') for n in os.listdir(f / 'todo')):
                    return True
            except OSError:
                continue
        return False

    def body_waiting(self):
        try:
            return any(n.endswith('.json') for n in os.listdir(self.todo))
        except OSError:
            return False

    def claim_late(self, prefer_group=None, ready=None):
        """Take the extra frames of one shot, or None. Only when no chunk of a shot waits in this farm or in another
        farm of the pool, and only for a shot that `ready(group)` allows (its own frames at both ends are there)."""
        try:
            names = sorted(n for n in os.listdir(self.late) if n.endswith('.json'))
        except OSError:
            return None
        if not names or self.body_waiting() or self.waiting_elsewhere():
            return None
        names.sort(key=lambda n: (parse(n)[0] != prefer_group, n))
        for n in names:
            g, _, e, _, _ = parse(n)
            if ready is not None and not ready(g):
                continue
            dst = self.claimed / f'{n}@{self.wid}'
            try:
                os.rename(self.late / n, dst)
            except OSError:
                continue
            os.utime(dst)
            chunk = self._read(dst, n, g, e)
            self.note('taken', n, frames=len(chunk.frames), expect=e, extra=True)
            return chunk
        return None

    def handle_note(self, group, **note):
        """How the extra frames of a shot ended: farm/handles/gNN.json."""
        d = self.farm / 'handles'
        d.mkdir(exist_ok=True)
        tmp = d / f'.g{group:02d}.{self.wid}'
        tmp.write_text(json.dumps(dict(note, group=group, wid=self.wid, at=time.time())))
        os.replace(tmp, d / f'g{group:02d}.json')

    # ---- give back / finish
    def release(self, chunk):
        if chunk.dup:
            return
        try:
            os.rename(self.claimed / f'{chunk.base}@{self.wid}', self._home(chunk.base) / chunk.base)
            self.note('back', chunk.base, why='given back by its worker')
        except OSError:
            pass

    def finish(self, chunk):
        owner = chunk.owner if chunk.dup else self.wid
        src = self.claimed / f'{chunk.base}@{owner}'
        try:
            held = time.time() - src.stat().st_mtime
        except OSError:
            held = None
        try:
            os.rename(src, self.done_dir / chunk.base)
            self.note('done', chunk.base, seconds=held, copy=bool(chunk.dup))
        except OSError:
            pass  # the other copy finished first, or the chunk was re-queued and finished elsewhere

    # ---- a ceiling on how many workers render at once
    def take_slot(self, cap):
        """A slot is a file slots/NN that names its holder. Returns the slot number, or None when all
        `cap` slots belong to workers that are alive."""
        now = time.time()
        for i in range(cap):
            path = self.farm / 'slots' / f'{i:02d}'
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, self.wid.encode())
                os.close(fd)
                return i
            except FileExistsError:
                pass
            try:
                owner = path.read_text().strip()
                if owner == self.wid:
                    return i
                if not owner or self._alive(owner, now) or now - path.stat().st_mtime < DEAD_AFTER:
                    continue
                tmp = path.with_name(f'.{i:02d}.{self.wid}')   # the holder is gone: replace it, then confirm
                tmp.write_text(self.wid)
                os.replace(tmp, path)
                time.sleep(1 + random.random())
                if path.read_text().strip() == self.wid:
                    return i
            except OSError:
                continue
        return None

    def all_done(self):
        return not os.listdir(self.todo) and not os.listdir(self.claimed)


def handles(farm, plan=None):
    """The extra frames of each shot as they are now: {sid: {'asked': H, 'have': as many as are there on both sides,
    counted from the shot outwards, 'frames': extra pictures there in all, 'ended': why the worker stopped, if it
    did}}. A shot that was planned with fewer than were asked for (its pictures would have met a neighbour's) also
    has 'planned'; with none planned it is listed as ended "no handle". A shot nobody asked extra frames for is
    not listed."""
    farm = Path(farm)
    if plan is None:
        try:
            plan = json.loads((farm / 'plan.json').read_text())
        except (OSError, ValueError):
            return {}
    out = {}
    for gi, g in enumerate(plan.get('groups') or []):
        planned = int(g.get('handle') or 0)
        asked = int(g.get('handle_asked') or planned)
        if not asked:
            continue
        base, n = (gi + 1) * 1000, int(g['frames'])
        there = [(farm / 'out' / ('%04d.json' % fid)).exists() for fid in farmprice.handle_ids(base, n, planned)]
        have = 0
        while have < planned and there[2 * have] and there[2 * have + 1]:
            have += 1
        rec = dict(asked=asked, have=have, frames=sum(there))
        if planned != asked:
            rec['planned'] = planned
        if not planned:
            rec['ended'] = 'no handle: no picture numbers free between this shot and the shots beside it'
        try:
            note = json.loads((farm / 'handles' / ('g%02d.json' % gi)).read_text())
            rec['ended'] = note.get('why')
        except (OSError, ValueError, AttributeError):
            pass
        out[g['sid']] = rec
    return out
