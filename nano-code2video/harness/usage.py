#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the sessions of a run or a film used: Codex tokens and Fable cost, kept work and void work listed apart.

    python3 usage.py RUN [RUN ...] [--film FILMRUN] [--out FILE.json] [--procs N] [--prices JSON]

--film FILMRUN   the film's own run and every scene run its config names
--procs N        read with N processes (default 1; give more only on a compute node: a film is tens of GB of logs)
--prices JSON    {"input": $, "cached_input": $, "output": $} per million Codex tokens: adds a dollar column
Read-only; it writes only --out.

Where the numbers come from
  Codex   one "token_usage_record" line per request in the session's own record, home/sessions/*/*/*/rollout-*.jsonl
          (`usage`: input, of which cached, output, of which reasoning; `response_id` names the request, and a
          request named twice counts once). Every request the service answered has one, also the request that
          shortens a long history (compaction) and the last request of a session that was stopped. The
          "token_count" lines of the same file, which this tool read before, leave those out: they are still read,
          printed next to the requests, and used alone for a record file that has no "token_usage_record" lines.
          Each thread's records also carry the thread's own running total; a thread whose requests do not add up
          to it is said. The "turn.completed" lines of log/events*.jsonl miss every turn that was cut by a clock or
          a refusal: on the film of 2026-12-19 they showed 9 % less. input includes the cached part.
  Fable   the "result" line of each invocation in log/events*.jsonl: total_cost_usd as the CLI computed it, and its
          tokens. An invocation that was cut has no result line: it is counted as "cut" and its cost is not known.

Kept and void. Work is void when nothing of it is in the film:
  redo-<time>      the pass of a run that `redo.py` took back (each redo folder is listed by its name);
  replaced         a session folder that was set aside because its question changed (s/NAME.old<time>);
  no result        a session that ended without a result (failed, lost, refused);
  earlier try      inside a session that has a result: the tries that died, the attempts on a node that stopped, and
                   a later pass that failed (the pass before it stands).
Everything else is kept: for a session with several passes, every pass its result was built on (log/passes.jsonl,
written by the node agent, names the work copy of each invocation; for sessions older than that file the last
passes of the last attempt are taken, as the session's record counts them).
Standard library only."""
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

F = ('input_tokens', 'cached_input_tokens', 'cache_write_input_tokens', 'output_tokens', 'reasoning_output_tokens')
CF = ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens')


def rj(p, default=None):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return default


def add(a, b):
    for i in range(len(a)):
        a[i] += b[i]


HEAD = re.compile(rb'^\{"timestamp":"[^"]*",(?:"ordinal":\d+,)?"type":"([a-z_]+)"')


def requests(path, seen=None):
    """One Codex record file, read once. seen: the response ids counted so far (the files of one session share it).
      n, tokens            the requests and their tokens: by the "token_usage_record" lines when the file has them
                           (source 'records'), else by its "token_count" lines (source 'counts'); None: no request
      counts_n, counts     what the "token_count" lines alone show
      left_n, left         the requests of this file that its "token_count" lines do not show, and their tokens
      compact_n, compact   the requests that were followed by a shortened history (compaction)
      repeated             records left out because their response id was counted before
      threads, threads_off threads with records; those whose requests do not add up to the thread's own total"""
    rn, rec, cn, cnt, last = 0, [0] * 5, 0, [0] * 5, None
    fn, frec = 0, [0] * 5                                # the records of this file, also those counted before in another
    kn, comp, before, repeated, threads = 0, [0] * 5, None, 0, {}
    seen = set() if seen is None else seen
    here = set()
    try:
        with open(path, 'rb') as fh:
            for line in fh:
                m = HEAD.match(line[:160])
                kind = m.group(1) if m else None
                if kind == b'compacted':
                    if before is not None:                # the request just before it made the shorter history
                        kn += 1
                        add(comp, before)
                        before = None
                    continue
                if kind == b'token_usage_record' or (kind is None and b'"token_usage_record"' in line):
                    try:
                        x = json.loads(line)
                    except ValueError:
                        continue
                    p = x.get('payload') if isinstance(x, dict) and x.get('type') == 'token_usage_record' else None
                    u = p.get('usage') if isinstance(p, dict) else None
                    if not isinstance(u, dict):
                        continue
                    v = [u.get(k, 0) or 0 for k in F]
                    rid = p.get('response_id')
                    if rid is not None and rid in here:
                        continue                          # written twice into this file
                    th = threads.setdefault(p.get('thread_id'), [[0] * 5, None])
                    add(th[0], v)
                    t = p.get('thread_token_usage')
                    if isinstance(t, dict):
                        th[1] = [t.get(k, 0) or 0 for k in F]
                    fn += 1
                    add(frec, v)
                    before = v
                    if rid is not None:
                        here.add(rid)
                        if rid in seen:
                            repeated += 1                 # the same request in another file of this session
                            continue
                        seen.add(rid)
                    rn += 1
                    add(rec, v)
                    continue
                if kind not in (None, b'event_msg') or b'"token_count"' not in line:
                    continue
                try:
                    p = json.loads(line).get('payload') or {}
                except (ValueError, AttributeError):
                    continue
                if not isinstance(p, dict) or p.get('type') != 'token_count':
                    continue
                info = p.get('info') or {}
                t = info.get('total_token_usage')
                if isinstance(t, dict):
                    cur = [t.get(k, 0) or 0 for k in F]
                    if cur == last:
                        continue                          # the same request reported twice
                    last = cur
                lu = info.get('last_token_usage')
                if isinstance(lu, dict):
                    cn += 1
                    add(cnt, [lu.get(k, 0) or 0 for k in F])
                    before = None                         # an ordinary request: its count line follows its record
    except OSError:
        pass
    off = sum(1 for tot, own in threads.values() if own is not None and tot != own)
    by_records = fn > 0 and frec[0] >= cnt[0]            # records that show less than the counts do are not trusted
    return dict(n=rn if by_records else cn, tokens=rec if by_records else cnt, source='records' if by_records else 'counts' if cn else None,
                counts_n=cn, counts=cnt, left_n=max(0, fn - cn) if by_records else 0,
                left=[max(0, a - b) for a, b in zip(frec, cnt)] if by_records else [0] * 5,
                compact_n=kn if by_records else 0, compact=comp if by_records else [0] * 5,
                repeated=repeated, threads=len(threads), threads_off=off)


def rollout(path):
    """(requests, tokens over the requests) of one Codex record file."""
    r = requests(path)
    return r['n'], r['tokens']


def session_requests(d):
    """What every invocation of the Codex session in folder d used, by its requests (all its record files; a request
    counts once): dict(requests, input, cached, output, reasoning, source, left_out, compactions, files), or None
    when the session left no record file. left_out: requests the "token_count" lines do not show. The node agent
    keeps this in the session's result (agent.py), and report.py reads it there."""
    rolls = sorted(glob.glob(os.path.join(str(d), 'home', 'sessions', '*', '*', '*', 'rollout-*.jsonl')), key=os.path.basename)
    if not rolls:
        return None
    seen, n, tot, left, comp, src = set(), 0, [0] * 5, 0, 0, set()
    for f in rolls:
        r = requests(f, seen)
        n += r['n']
        add(tot, r['tokens'])
        left += r['left_n']
        comp += r['compact_n']
        if r['source']:
            src.add(r['source'])
    return dict(requests=n, input=tot[0], cached=tot[1], output=tot[3], reasoning=tot[4], source='+'.join(sorted(src)) or None,
                left_out=left, compactions=comp, files=len(rolls))


def events(path):
    """One invocation's event file: (Codex tokens of finished turns, turns, Fable result or None, kind seen)."""
    ev, turns, res, kind = [0] * 5, 0, None, None
    try:
        with open(path, 'rb') as fh:
            for line in fh:
                if kind is None:
                    kind = 'codex' if (b'thread.started' in line or b'turn.started' in line) else 'claude' if b'"type":"system"' in line else None
                if b'"turn.completed"' in line:
                    try:
                        x = json.loads(line).get('usage') or {}
                    except ValueError:
                        continue
                    add(ev, [x.get(k, 0) or 0 for k in F])
                    turns += 1
                elif b'"type":"result"' in line or b'"type": "result"' in line:
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    if r.get('type') == 'result':
                        u = r.get('usage') if isinstance(r.get('usage'), dict) else {}
                        res = dict(cost=float(r.get('total_cost_usd') or 0), tokens=[u.get(k, 0) or 0 for k in CF])
    except OSError:
        pass
    return ev, turns, res, kind


def index(name):
    m = re.match(r'events(?:\.(\d+))?\.jsonl$', name)
    return int(m.group(1) or 0) if m else None


def kept_invocations(d, rec, idx):
    """Of the invocations idx (numbers of log/events[.N].jsonl) of a session with a result: those its result was built on."""
    attempt = int(rec.get('attempt', 0))
    passes = []
    try:
        for line in open(os.path.join(d, 'log', 'passes.jsonl')):
            try:
                passes.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    gen = rec.get('generation')
    if passes and gen:
        by_work = {p.get('work'): p for p in passes}
        chain, w = set(), gen
        while w and w in by_work and w not in chain:
            chain.add(w)
            w = by_work[w].get('previous')
        keep = set()
        for p in passes:
            if p.get('work') in chain:
                s = p.get('suffix') or ''
                keep.add(int(s[1:]) if s else 0)
        return keep & set(idx)
    mine = sorted(i for i in idx if i // 10 == attempt)
    n = len(rec.get('passes') or [1])
    keep = mine[-n:]
    if rec.get('topup_rc') is not None and keep:
        keep = keep[:-1]                                  # the last pass failed: the one before it stands
    return set(keep)


def scan(job):
    run, bucket, d, done = job
    name = os.path.basename(d)
    logs = {}
    for f in glob.glob(os.path.join(d, 'log', 'events*.jsonl')):
        i = index(os.path.basename(f))
        if i is not None:
            logs[i] = f
    rolls = sorted(glob.glob(os.path.join(d, 'home', 'sessions', '*', '*', '*', 'rollout-*.jsonl')), key=os.path.basename)
    if not logs and not rolls:
        return None
    rec = rj(done) if done else None
    if rec is None:
        rec = rj(os.path.join(d, 'log', 'exit.json')) or {}
    idx = sorted(logs)
    ok = bucket == 'kept' and rec.get('rc') == 0 and not rec.get('lost') and not rec.get('is_error')
    keep = kept_invocations(d, rec, idx) if ok else set()
    why = bucket if bucket != 'kept' else 'no result'
    row = dict(run=run, name=name, kind=rec.get('kind'), buckets={}, old=[0] * 5, turns=0, cut=0, unsure=False,
               counts=[0, [0] * 5], left=[0, [0] * 5], compact=[0, [0] * 5], repeated=0, threads_off=0)
    seen = set()

    def read(f):
        r = requests(f, seen)
        row['counts'][0] += r['counts_n']
        add(row['counts'][1], r['counts'])
        row['left'][0] += r['left_n']
        add(row['left'][1], r['left'])
        row['compact'][0] += r['compact_n']
        add(row['compact'][1], r['compact'])
        row['repeated'] += r['repeated']
        row['threads_off'] += r['threads_off']
        return r['n'], r['tokens']

    def put(b, **kw):
        x = row['buckets'].setdefault(b, dict(inv=0, req=0, codex=[0] * 5, cost=0.0, claude=[0] * 4))
        x['inv'] += kw.get('inv', 0)
        x['req'] += kw.get('req', 0)
        add(x['codex'], kw.get('codex', [0] * 5))
        x['cost'] += kw.get('cost', 0.0)
        add(x['claude'], kw.get('claude', [0] * 4))
    which = {}
    for i in idx:
        ev, turns, res, kind = events(logs[i])
        row['kind'] = row['kind'] or kind
        add(row['old'], ev)
        row['turns'] += turns
        which[i] = 'kept' if i in keep else (why if not ok else 'earlier try')
        if (row['kind'] or kind) == 'claude':
            if res is None:
                row['cut'] += 1
                put(which[i], inv=1)
            else:
                put(which[i], inv=1, cost=res['cost'], claude=res['tokens'])
        else:
            put(which[i], inv=1)
    if rolls:
        row['kind'] = row['kind'] or 'codex'
        if len(rolls) == len(idx):                        # one record file per invocation, in the same order
            for i, f in zip(idx, rolls):
                n, tot = read(f)
                put(which[i], req=n, codex=tot)
        else:
            states = set(which.values()) or {'kept' if ok else why}
            row['unsure'] = len(states) > 1               # cannot tell which record belongs to which invocation
            b = 'kept' if ok else why
            for f in rolls:
                n, tot = read(f)
                put(b, req=n, codex=tot)
    return row


def jobs_of(run):
    run = Path(run)
    out = []
    for base, bucket, done in [(run / 's', 'kept', run / 'q' / 'done')] + [(p / 's', p.name, p / 'done') for p in sorted(run.glob('redo-*'))]:
        try:
            names = sorted(e.name for e in os.scandir(base) if e.is_dir())
        except OSError:
            continue
        for n in names:
            b = 'replaced' if bucket == 'kept' and re.search(r'\.old\d+$', n) else bucket
            out.append((run.name, b, str(base / n), str(done / (n + '.json')) if b != 'replaced' else None))
    return out


def total(rows, prices=None):
    """{run: {kind: {bucket: numbers}}} and the same over all runs under 'ALL'."""
    out = {}
    for r in rows:
        for scope in (r['run'], 'ALL'):
            for b, x in r['buckets'].items():
                t = out.setdefault(scope, {}).setdefault(r['kind'] or '?', {}).setdefault(
                    b, dict(sessions=0, inv=0, req=0, codex=[0] * 5, cost=0.0, claude=[0] * 4))
                t['sessions'] += 1
                t['inv'] += x['inv']
                t['req'] += x['req']
                add(t['codex'], x['codex'])
                t['cost'] += x['cost']
                add(t['claude'], x['claude'])
    if prices:
        for scope in out.values():
            for b in scope.get('codex', {}).values():
                c = b['codex']
                b['usd'] = round(((c[0] - c[1]) * prices.get('input', 0) + c[1] * prices.get('cached_input', 0) + c[3] * prices.get('output', 0)) / 1e6, 2)
    return out


def order(buckets):
    return sorted(buckets, key=lambda b: (b != 'kept', b))


def show(tot, rows):
    M = 1e6
    for scope in [s for s in tot if s != 'ALL'] + ['ALL']:
        print('== %s' % ('all runs' if scope == 'ALL' else scope))
        for b in order(tot[scope].get('codex', {})):
            x = tot[scope]['codex'][b]
            c = x['codex']
            print('  codex  %-18s sessions %5d  requests %7d  input %9.2f M (cached %9.2f M)  output %7.2f M (reasoning %6.2f M)%s' % (
                b, x['sessions'], x['req'], c[0] / M, c[1] / M, c[3] / M, c[4] / M, '  $%.2f' % x['usd'] if 'usd' in x else ''))
        for b in order(tot[scope].get('claude', {})):
            x = tot[scope]['claude'][b]
            c = x['claude']
            print('  fable  %-18s sessions %5d  passes %5d  cost $%9.2f  input %8.2f M (cache write %7.2f M, read %7.2f M)  output %6.2f M' % (
                b, x['sessions'], x['inv'], x['cost'], (c[0] + c[1] + c[2]) / M, c[1] / M, c[2] / M, c[3] / M))
    cod = [r for r in rows if r['kind'] == 'codex']
    req = sum(x['codex'][0] for r in cod for x in r['buckets'].values())
    old = sum(r['old'][0] for r in cod)
    print('codex input by the finished turns of the event files: %.2f M; by the requests: %.2f M (%+.1f %%)' % (
        old / M, req / M, 100.0 * (req - old) / old if old else 0.0))
    cnt = sum(r['counts'][1][0] for r in cod)
    all_n = sum(x['req'] for r in cod for x in r['buckets'].values())
    left_n, left = sum(r['left'][0] for r in cod), sum(r['left'][1][0] for r in cod)
    comp_n, comp = sum(r['compact'][0] for r in cod), sum(r['compact'][1][0] for r in cod)
    if left_n or left:
        print('codex requests that the token_count lines leave out: %d of %d, input %.2f M (%+.2f %% on what those lines show); '
              'of them %d shortened a history (compaction), input %.2f M' % (left_n, all_n, left / M, 100.0 * left / cnt if cnt else 0.0, comp_n, comp / M))
    off = sum(r['threads_off'] for r in cod)
    if off:
        print('codex threads whose requests do not add up to the thread\'s own total: %d' % off)
    rep = sum(r['repeated'] for r in cod)
    if rep:
        print('codex requests found in two record files of one session (counted once): %d' % rep)
    cut = sum(r['cut'] for r in rows)
    if cut:
        print('fable invocations that were cut (no result line, cost not known): %d' % cut)
    unsure = sum(1 for r in rows if r['unsure'])
    if unsure:
        print('codex sessions whose record files could not be matched to their invocations (counted by the session\'s result): %d' % unsure)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)

    def opt(name, default=None):
        if name in a:
            v = a[a.index(name) + 1]
            del a[a.index(name):a.index(name) + 2]
            return v
        return default
    film, out, procs, prices = opt('--film'), opt('--out'), int(opt('--procs', '1')), opt('--prices')
    runs = [Path(x).resolve() for x in a]
    if film:
        film = Path(film).resolve()
        runs = [film] + [film.parent / n for n in (rj(film / 'config.json') or {}).get('scene_runs') or []] + runs
    runs = [r for r in dict.fromkeys(runs) if (r / 's').is_dir()]
    if not runs:
        sys.exit('no run folder given')
    t = time.time()
    jobs = [j for r in runs for j in jobs_of(r)]
    print('%d runs, %d session folders' % (len(runs), len(jobs)), flush=True)
    if procs > 1:
        from multiprocessing import Pool
        with Pool(procs) as pool:
            rows = [r for r in pool.imap_unordered(scan, jobs, chunksize=8) if r]
    else:
        rows = [r for r in map(scan, jobs) if r]
    tot = total(rows, json.loads(prices) if prices else None)
    show(tot, rows)
    print('read in %d s' % (time.time() - t))
    if out:
        tmp = out + '.tmp'
        with open(tmp, 'w') as f:
            json.dump(dict(made=time.strftime('%Y-%m-%d %H:%M:%S'), runs=[str(r) for r in runs], codex_fields=F, claude_fields=CF,
                           totals=tot, sessions=rows), f, separators=(',', ':'))
        os.replace(tmp, out)


if __name__ == '__main__':
    main()
