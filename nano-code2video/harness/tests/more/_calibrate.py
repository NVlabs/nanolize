#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Where the defaults of the pool package come from. Not a test (the test job skips files that start with "_"):
it reads archived pools, read-only, on a compute node, and prints two tables.

    python3 _calibrate.py TREE OUT.json POOL [POOL ...]        env CAL_WORKERS (default 8)

1. The same picture twice (ask.difference, ask.same). Every judge seat of the archive that compared two pictures
   LEFT.* and RIGHT.* and left an answer: the difference of its pair, and whether a judge who had the pictures
   chose a side. For a grid of limits: pairs marked, films they come from, answers, answers that chose a side.
2. Sessions that end without work (hold.worked, hold.streak). Every invocation of every Codex and Claude session:
   when it ended and whether its model did anything. For a grid of (tasks in a row, minutes): how often the rule
   would have opened a hold, and whether the account's own refusals were near.
"""
import collections
import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TREE = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(TREE))
import c2vtree  # noqa: E402
import ask  # noqa: E402
import hold  # noqa: E402
import lib  # noqa: E402

OUT, POOLS = Path(sys.argv[2]), [Path(p).resolve() for p in sys.argv[3:]]
WORKERS = int(os.environ.get('CAL_WORKERS', '8'))


def rj(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


def sessions(pool):
    """(run name, bucket, session folder) for the runs a pool lists, their redo folders included."""
    out = []
    try:
        runs = [Path(x) for x in (pool / 'runs.txt').read_text().split() if x]
    except OSError:
        runs = []
    for run in dict.fromkeys(runs):
        for base, bucket in [(run, '')] + [(p, p.name) for p in sorted(run.glob('redo-*'))]:
            try:
                out += [(run.name, bucket, Path(e.path)) for e in os.scandir(base / 's') if e.is_dir()]
            except OSError:
                pass
    return out


def film(pool, run):
    return pool.name + ':' + run.split('_')[0]


def delivered(d, kind, pics, ans):
    """Did this judge have the pictures when it answered? Codex: they were attached to its message. Claude (these
    archives: with the Read tool): the scheduler's own rule, lib.claude_saw, on the events of the try that counted."""
    if kind != 'claude':
        return True
    rec = rj(d / 'log' / 'exit.json') or {}
    i = 10 * int(rec.get('attempt', 0) or 0) + int(rec.get('tries', 1) or 1) - 1
    try:
        return bool(lib.claude_saw(d / 'log' / ('events%s.jsonl' % ('.%d' % i if i else '')), pics, ans))
    except Exception:
        return False


def seat(job):
    pool, run, bucket, d = job
    w = d / 'work'
    try:
        names = os.listdir(w)
    except OSError:
        return None
    pics = sorted(n for n in names if n.startswith(('LEFT.', 'RIGHT.')))
    if len(pics) != 2 or 'answer.json' not in names:
        return None
    ans = rj(w / 'answer.json')
    if not isinstance(ans, dict):
        return None
    choices = {k: v for k, v in ans.items() if v in ('L', 'R', 'tie')}
    if not choices:
        return None
    kind = (rj(d / 'log' / 'exit.json') or {}).get('kind') or 'codex'
    try:
        key = tuple(sorted(hashlib.sha256(str((w / n).stat().st_size).encode() + (w / n).open('rb').read(65536)).hexdigest() for n in pics))
    except OSError:
        return None
    return dict(film=film(pool, run), run=run, name=d.name, kind=kind, key='|'.join(key), a=str(w / pics[0]), b=str(w / pics[1]),
                side=any(v != 'tie' for v in choices.values()), delivered=delivered(d, kind, pics, ans))


def measure(group):
    m = ask.difference(group[0]['a'], group[0]['b'])
    return None if m is None else dict(mean=m[0], peak=m[1], share=m[2], film=group[0]['film'], run=group[0]['run'], ext=Path(group[0]['a']).suffix,
                                       seats=[(s['kind'], s['side'], s['delivered'], s['name']) for s in group])


def ending(job):
    pool, run, bucket, d = job
    out = []
    try:
        logs = [n for n in os.listdir(d / 'log') if n.startswith('events') and n.endswith('.jsonl')]
    except OSError:
        return out
    for n in logs:
        p = d / 'log' / n
        try:
            st = p.stat()
            head = p.open('rb').read(400)
        except OSError:
            continue
        kind = 'codex' if (b'thread.started' in head or b'turn.started' in head) else 'claude' if b'"type":"system"' in head else None
        if kind is None:
            kind = (rj(d / 'log' / 'exit.json') or {}).get('kind')
        if kind not in hold.KINDS:
            continue
        out.append((st.st_mtime, pool.name, kind, bool(hold.worked(kind, p)), '%s/%s/%s' % (run, bucket, d.name),
                    bool(kind == 'codex' and hold.refused_in_events(p))))
    return out


def main():
    t0 = time.time()
    jobs = [(pool, run, bucket, d) for pool in POOLS for run, bucket, d in sessions(pool)]
    print('session folders', len(jobs), flush=True)
    with ThreadPoolExecutor(WORKERS) as ex:
        seats = [s for s in ex.map(seat, jobs) if s]
        groups = collections.defaultdict(list)
        for s in seats:
            groups[s['key']].append(s)
        pairs = [m for m in ex.map(measure, groups.values()) if m]
        ends = sorted(e for es in ex.map(ending, jobs) for e in es)
    print('pair seats', len(seats), 'pairs', len(groups), 'measured', len(pairs), 'endings', len(ends), 'in %d s' % (time.time() - t0), flush=True)

    print('\n== 1. the same picture twice: limits (mean under, peak at most) -> pairs marked, films, answers of judges who had the pictures, of those a side chosen')
    table = []
    for mean in (0.05, 0.10, 0.25, 1.0):
        for peak in (0, 1, 2, 3, 4, 8, 16, 255):
            got = [p for p in pairs if p['mean'] < mean and p['peak'] <= peak]
            ans = [s for p in got for s in p['seats'] if s[2]]
            row = dict(mean=mean, peak=peak, pairs=len(got), films=sorted({p['film'] for p in got}))
            for kind in hold.KINDS:
                row[kind] = [sum(1 for s in ans if s[0] == kind), sum(1 for s in ans if s[0] == kind and s[1])]
            table.append(row)
            print('mean<%.2f peak<=%-3d pairs %4d  films %d %-28s  codex answers %4d, a side chosen %3d;  claude answers %4d, a side chosen %3d' % (
                mean, peak, row['pairs'], len(row['films']), ','.join(row['films'])[:28], row['codex'][0], row['codex'][1], row['claude'][0], row['claude'][1]))
    seats_all = [s for p in pairs for s in p['seats']]
    print('all pairs %d in %d films; pairs with a peak of 0: %d; seats %d, of them Claude seats that answered before they had the pictures: %d' % (
        len(pairs), len({p['film'] for p in pairs}), sum(1 for p in pairs if p['peak'] == 0), len(seats_all),
        sum(1 for s in seats_all if s[0] == 'claude' and not s[2])))

    print('\n== 2. sessions that end without work: (tasks in a row, minutes) -> holds the rule would have opened')
    refusals = [e[0] for e in ends if e[5]]
    sim = []
    for kind in hold.KINDS:
        for pool in POOLS:
            es = [e for e in ends if e[2] == kind and e[1] == pool.name]
            quiet = sum(1 for e in es if not e[3])
            print('%s %s: %d endings, %d without work (%.1f %%), %d with the account\'s refusal in words' % (
                pool.name, kind, len(es), quiet, 100.0 * quiet / max(1, len(es)), sum(1 for e in es if e[5])))
            for need in (3, 4, 5, 6, 8, 10):
                for minutes in (5, 10, 20):
                    lines, hits, held = [], [], False
                    for t, _, _, ok, name, _ in es:
                        if ok:
                            held = False
                            if lines and lines[-1].split(None, 3)[2] == 'Q':
                                lines.append('%.1f x W %s' % (t, name))
                            continue
                        lines.append('%.1f x Q %s' % (t, name))
                        lines = lines[-400:]
                        if not held and len(hold.streak(lines, t, need, minutes)) >= need:
                            held = True                 # one hold until a session works again
                            hits.append(t)
                    near = sum(1 for t in hits if any(abs(t - r) < 1800 for r in refusals))
                    when = collections.Counter(time.strftime('%m-%d %H:%M', time.localtime(t)) for t in hits)
                    sim.append(dict(pool=pool.name, kind=kind, need=need, minutes=minutes, holds=len(hits), near_refusal=near, when=dict(when)))
                    if minutes == 10 or need == 6:
                        print('  %2d in a row within %2d min: %3d holds, %3d of them within 30 min of a refusal in words; at %s' % (
                            need, minutes, len(hits), near, ' '.join('%s (%d)' % kv for kv in sorted(when.items()))))
    OUT.write_text(json.dumps(dict(made=time.strftime('%F %T'), pools=[str(p) for p in POOLS], pairs=pairs, table=table, streaks=sim,
                                   endings=len(ends)), separators=(',', ':')))
    print('written', OUT, 'in %d s' % (time.time() - t0))


if __name__ == '__main__':
    main()
