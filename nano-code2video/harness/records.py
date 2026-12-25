#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a film keeps of its own making.

One file per film, FILM/events.jsonl, one JSON object per line, only ever appended to. FILM is the run folder of the
film driver that names this run among its scene_runs; a run that belongs to no film keeps its own file. `redo.py`
moves stage files, task files and session folders away; it never touches this file, so the history of a film
survives every redo. Each line carries the time `t`, the kind `ev`, the run, and `pass`: 1 plus the number of redos
the run had when the line was written.

  ev        written by                 what
  out       lib.submit                 a task was handed out; `asked` is the moment before the wait for a start slot
  start     agent.launch               a node started it (`try`, `attempt`, `topup`)
  handin    agent.reap                 a session ended a pass with a result (every pass, also the last)
  retry     agent.reap                 a session that died at once is tried again
  refused   agent.reap                 the account refused it; it went back to the queue
  requeue   agent.requeue              it went back to the queue (the node stopped, or was lost)
  end       agent.publish, requeue     its record was written (`rc`, seconds, `lost`)
  lost      lib.wait                   the scheduler gave it up: its time ran out with nobody running it
  stage     lib.stage                  a stage started, ended (`why`: all in, or clock: how many tasks ended by
                                       their clock) or stopped with an error
  identical lib.judged                 a pair of pictures was not sent to a judge (ask.py)
  chunk     fq.py                      a farm chunk was taken (`queued`: since when it waited), done, or went back
  forecast  sched.forecast             the farm was forecast before it opened: `stage` that wrote it, `gpu_hours`, `at`,
                                       `frames`, `source` (what the price and the opening time are made of)
  price     sched.stage_farm           the open farm was priced: `what` (open, resumed; again when the price moved),
                                       `gpu_hours` at the opening price, `source`, and for again `now_gpu_hours`,
                                       `remaining_gpu_hours`, `ratio` (docs/FARM.md)
  workers   agent.heartbeat            once a minute: the farm workers a node has alive for this run
  hold      hold.py                    a hold on a kind of session opened or closed (also in POOL/events.jsonl)
  hand      records.manual             something done by hand: stop, restart, redo, a hold opened or lifted
  block     gate.block                 a run stopped to wait (RUN/blocked.json): `stage`, `kind`, `reason`, `since`
  resume    gate.resume                its marker was taken away and it goes on: `stage`, `waited_s`

Cost: one small append per event, no scheduler request. Growth is bounded: a line is at most a few hundred bytes,
and when a file passes PILOT_EVENTS_MAX_MB (default 200) only stage, hold, hand, block and resume lines are still written.

GPU use per process: `ProcSampler`, used by the node agent once a minute, writes POOL/usage/procs/NODE.csv
(time, GPU, owner, pid, GPU %, memory %, MB): one `nvidia-smi pmon` sample, each process attributed to the session or
farm worker it descends from. The file stops growing at PILOT_PROCS_MAX_MB (default 16).

    python3 records.py RUN note "what was done by hand"     a dated line in the film's events and in RUN/sched.log
    python3 records.py RUN summary                          what the film's event file holds
    python3 records.py RUN tail [N]                         its last lines
Standard library only (it is imported inside Blender's Python by the farm workers)."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

MAX_BYTES = float(os.environ.get('PILOT_EVENTS_MAX_MB', '200')) * 1e6
PROCS_MAX = float(os.environ.get('PILOT_PROCS_MAX_MB', '16')) * 1e6
ALWAYS = ('stage', 'hold', 'hand', 'block', 'resume')      # written even when the file is over its size
_film, _pass, _size = {}, {}, {}


import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
from fileio import read_json_p as rj


def film_of(run):
    """The folder whose events.jsonl records this run: the film that names it among its scene runs, else the run."""
    run = Path(run)
    now = time.time()
    c = _film.get(str(run))
    if c and (c[0] != run or now - c[1] < 600):     # a film found stays; "no film" is looked up again after ten minutes
        return c[0]
    out = run
    try:
        for e in os.scandir(run.parent):
            if e.name == run.name or e.name.startswith('.') or not e.is_dir():
                continue
            cfg = rj(Path(e.path) / 'config.json')
            if isinstance(cfg, dict) and run.name in (cfg.get('scene_runs') or []):
                out = Path(e.path)
                break
    except OSError:
        pass
    _film[str(run)] = (out, now)
    return out


def path(run):
    """The event file of a run's film; made if it is not there (a farm worker's sandbox binds it)."""
    p = film_of(run) / 'events.jsonl'
    try:
        os.close(os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644))
    except OSError:
        pass
    return p


def pass_no(run):
    """1 plus the redos this run has had (each leaves a folder redo-<time>)."""
    run = Path(run)
    now = time.time()
    c = _pass.get(str(run))
    if c and now - c[1] < 30:
        return c[0]
    try:
        n = 1 + sum(1 for e in os.scandir(run) if e.name.startswith('redo-') and e.is_dir())
    except OSError:
        n = 1
    _pass[str(run)] = (n, now)
    return n


def _full(p):
    now = time.time()
    c = _size.get(str(p))
    if not c or now - c[1] > 60:
        try:
            c = (os.stat(p).st_size > MAX_BYTES, now)
        except OSError:
            c = (False, now)
        _size[str(p)] = c
    return c[0]


def _line(rec):
    for k, v in list(rec.items()):
        if isinstance(v, str) and len(v) > 300:
            rec[k] = v[:300]
        elif isinstance(v, float):
            rec[k] = round(v, 2)
    return (json.dumps(rec, ensure_ascii=False, separators=(',', ':'), default=str) + '\n').encode()


def _append(p, data):
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)                          # one write of one short line: lines of many writers do not mix
    finally:
        os.close(fd)


def event(run, ev, **kw):
    """Append one line to the film's event file. Never raises: a record must not stop the work it records."""
    try:
        run = Path(run)
        p = film_of(run) / 'events.jsonl'
        if ev not in ALWAYS and _full(p):
            return False
        rec = dict(t=round(time.time(), 2), ev=ev, run=run.name)
        rec['pass'] = pass_no(run)
        rec.update(kw)
        _append(p, _line(rec))
        return True
    except Exception:
        return False


def live_runs(pool):
    import idle
    return idle.listed(pool, own=False, live=True)


def pool_event(pool, ev, **kw):
    """Something that concerns every run of a pool (a hold, an action by hand on the pool): one line in
    POOL/events.jsonl and one in the event file of every film that is being made."""
    try:
        pool = Path(pool)
        rec = dict(t=round(time.time(), 2), ev=ev, pool=pool.name)
        rec.update(kw)
        data = _line(rec)
        _append(pool / 'events.jsonl', data)
        seen = set()
        for r in live_runs(pool):
            f = film_of(r)
            if f not in seen:
                seen.add(f)
                _append(f / 'events.jsonl', data)
        return True
    except Exception:
        return False


def manual(run, text, who=None):
    """Something done by hand to a run: a dated line in its sched.log (and in its film's), and a `hand` event."""
    run = Path(run)
    who = who or os.environ.get('USER') or 'by-hand'
    line = '%s BY HAND (%s): %s\n' % (time.strftime('%F %T'), who, ' '.join(str(text).split()))
    for d in dict.fromkeys([run, film_of(run)]):
        try:
            with open(d / 'sched.log', 'a') as f:
                f.write(line)
        except OSError:
            pass
    return event(run, 'hand', what=' '.join(str(text).split()), who=who)


# ---------------------------------------------------------------- GPU use per process
def parse_pmon(text):
    """`nvidia-smi pmon -c 1` -> [(gpu, pid, sm %, mem %, fb MB, command)]. The columns are read from the header, so
    drivers that add columns are understood; '-' is 0."""
    cols, out = None, []
    for line in text.split('\n'):
        w = line.split()
        if not w:
            continue
        if w[0] == '#':
            if cols is None and 'pid' in w:
                cols = w[1:]
            continue
        if cols is None or len(w) < len(cols) or not w[cols.index('pid')].isdigit():
            continue

        def num(name):
            try:
                return int(float(w[cols.index(name)]))
            except (ValueError, IndexError):
                return 0
        out.append((num('gpu'), int(w[cols.index('pid')]), num('sm'), num('mem'), num('fb'), w[cols.index('command')] if 'command' in cols else ''))
    return out


def parent(pid):
    try:
        s = Path('/proc/%d/stat' % pid).read_text()
        return int(s[s.rindex(')') + 2:].split()[1])
    except (OSError, ValueError, IndexError):
        return 0


def owner(pid, roots, parent_of=parent):
    """The label of the root process (a session, a farm worker) that pid descends from, or '?'."""
    for _ in range(40):
        if pid in roots:
            return roots[pid]
        if pid <= 1:
            break
        pid = parent_of(pid)
    return '?'


class ProcSampler:
    """One `nvidia-smi pmon` sample per tick, without waiting for it: a tick writes what the sample started by the
    tick before has returned, then starts the next one."""

    CMD = ['nvidia-smi', 'pmon', '-c', '1', '-s', 'um']

    def __init__(self, out):
        self.out, self.proc, self.roots, self.off = Path(out), None, {}, False

    def tick(self, roots):
        rows = []
        if self.proc is not None and self.proc.poll() is not None:
            try:
                text = self.proc.stdout.read().decode('utf-8', 'replace')
                self.proc.stdout.close()
            except (OSError, ValueError):
                text = ''
            self.proc = None
            t = time.strftime('%F %T')
            for gpu, pid, sm, mem, fb, cmd in parse_pmon(text):
                rows.append('%s,%d,%s,%d,%d,%d,%d,%s' % (t, gpu, owner(pid, self.roots), pid, sm, mem, fb, cmd))
            if rows and not self.off:
                try:
                    if self.out.exists() and self.out.stat().st_size > PROCS_MAX:
                        self.off = True                  # the file has reached its size: no more samples from this node
                    else:
                        with open(self.out, 'a') as f:
                            f.write('\n'.join(rows) + '\n')
                except OSError:
                    pass
        if self.proc is None and not self.off:
            self.roots = dict(roots)
            try:
                self.proc = subprocess.Popen(self.CMD, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            except OSError:
                self.off = True
        return rows

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.kill()
            except OSError:
                pass


# ---------------------------------------------------------------- reading
def read(run):
    out = []
    try:
        with open(film_of(run) / 'events.jsonl', errors='replace') as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def summary(run):
    """What the event file of a run's film holds: counts, the wait for a start slot, why stages ended, holds, hands."""
    evs = read(run)
    counts, waits, by_pass = {}, [], {}
    for e in evs:
        counts[e.get('ev')] = counts.get(e.get('ev'), 0) + 1
        by_pass[e.get('pass', 0)] = by_pass.get(e.get('pass', 0), 0) + 1
        if e.get('ev') == 'out' and e.get('paced') is not None:
            waits.append(float(e['paced']))
    waits.sort()
    return dict(file=str(film_of(run) / 'events.jsonl'), lines=len(evs), counts=counts, by_pass=by_pass,
                first=evs[0]['t'] if evs else None, last=evs[-1]['t'] if evs else None,
                pace_wait_s=dict(n=len(waits), median=waits[len(waits) // 2] if waits else None, p90=waits[int(len(waits) * .9)] if waits else None,
                                 max=waits[-1] if waits else None, total_min=round(sum(waits) / 60, 1)),
                stages=[dict(run=e.get('run'), stage=e.get('stage'), what=e.get('what'), why=e.get('why'), t=e.get('t')) for e in evs if e.get('ev') == 'stage' and e.get('what') != 'start'],
                holds=[e for e in evs if e.get('ev') == 'hold'], hands=[e for e in evs if e.get('ev') == 'hand'])


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    run, what = Path(sys.argv[1]).resolve(), sys.argv[2]
    if what == 'note' and len(sys.argv) > 3:
        print('noted' if manual(run, ' '.join(sys.argv[3:])) else 'the line is in sched.log; the event file could not be written')
    elif what == 'summary':
        print(json.dumps(summary(run), indent=1, ensure_ascii=False))
    elif what == 'tail':
        n = int(sys.argv[3]) if len(sys.argv) > 3 else 20
        for e in read(run)[-n:]:
            print(time.strftime('%m-%d %H:%M:%S', time.localtime(e.get('t', 0))), json.dumps({k: v for k, v in e.items() if k != 't'}, ensure_ascii=False))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
