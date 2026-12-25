#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Numbers of a whole pool: every run in it, the nodes that served it and how busy their GPUs were.

    poolreport.py POOL [--refresh]     -> POOL/pool_report.json, and a readable summary on stdout

Reads each run's report.json (made by report.py; made here when it is missing, or for every run with --refresh),
POOL/supply.json (what was ordered and when it was first seen alive), POOL/usage/*.csv (one line per GPU every
10 s: utilisation and memory) and POOL/log/node-*.log. Standard library only and one thread: light enough for a
login node (the usage files are a few MB each), as long as the reports exist or the runs' results carry their
sessions' requests (runs of this install do). Making the report of a run older than that opens its sessions'
record files, gigabytes for a scene: do that in a job."""
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

POOL = Path(sys.argv[1]).resolve()
REFRESH = '--refresh' in sys.argv
HERE = Path(__file__).resolve().parent


import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
from fileio import read_json_p as rj


def minutes_of(st):
    return st.get('minutes', 0.0) if isinstance(st, dict) else float(st or 0.0)


def run_numbers(run):
    rep = run / 'report.json'
    if REFRESH or not rep.exists():
        subprocess.run([sys.executable, str(HERE / 'report.py'), str(run)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    d = rj(rep, {}) or {}
    ses = [s for s in d.get('sessions', []) if s.get('kind') in ('codex', 'claude')]
    farm = d.get('farm') or {}
    stages = {k: round(minutes_of(v), 1) for k, v in (d.get('stages') or {}).items()}
    e = dict(run=run.name, script=(rj(run / 'sched.json', {}) or {}).get('script'), stages=stages, total_min=round(sum(stages.values()), 1),
             state='failed' if (run / 'failed.flag').exists() else 'done' if (run / 'stop.flag').exists() else 'running',
             sessions=len(ses), codex=sum(1 for s in ses if s['kind'] == 'codex'), claude=sum(1 for s in ses if s['kind'] == 'claude'),
             session_min=round(sum(s.get('minutes') or 0 for s in ses), 1), peak=d.get('peak_sessions'),
             input_m=round(sum(s.get('input') or 0 for s in ses) / 1e6, 1), cached_m=round(sum(s.get('cached') or 0 for s in ses) / 1e6, 1),
             output_k=round(sum(s.get('output') or 0 for s in ses) / 1e3, 1), claude_cost_usd=round(d.get('claude_cost_usd') or 0, 2),
             tries=sum(max(0, (s.get('tries') or 1) - 1) for s in d.get('sessions', [])), terms=d.get('terms'),
             frames=farm.get('frames'), render_gpu_h=round(farm.get('render_gpu_h') or 0, 2), farm_min=round(farm.get('wall_min') or 0, 1),
             farm_workers=farm.get('workers'), duplicates=farm.get('duplicates'), home_change_mb=round((d.get('home') or {}).get('change_mb') or 0, 1))
    if d.get('findings'):                           # config closure: what the report-only checks found, and how many items stand (report.py)
        e['findings'] = dict({k: v for k, v in d['findings'].get('tally', {}).items() if isinstance(v, int)}, left_items=len(d['findings'].get('left') or []), **({'unreadable': d['findings']['unreadable']} if d['findings'].get('unreadable') else {}),
                             **({'spent': {k: v for k, v in d['findings']['spent'].items() if isinstance(v, (int, float))}} if d['findings'].get('spent') else {}))
    # A report taken during the run can predate a loss, or a retry that resolved it.
    delivery = rj(run / 'film/delivery.json') or d.get('delivery') or {}
    lacks = delivery.get('lacks') or {}
    theirs = delivery.get('scenes') or {}
    if lacks or theirs:
        e['lacks'] = [str(v.get('what')) for _, v in sorted(lacks.items()) if isinstance(v, dict)] + \
            ['scene %s: %s' % (n, x) for n, rows in sorted(theirs.items()) for x in rows]
    spans = [(s['start'], s['end']) for s in ses if s.get('start') and s.get('end')]
    return e, spans


def peak_of(spans):
    ev = sorted([(a, 1) for a, b in spans] + [(b, -1) for a, b in spans])
    n = best = 0
    for _, k in ev:
        n += k
        best = max(best, n)
    return best


def usage_numbers():
    """Per node: first and last sample, GPUs, mean utilisation, share of samples at 90 % or more."""
    out = {}
    for f in sorted((POOL / 'usage').glob('*.csv')):
        n = busy = 0
        tot = 0.0
        first = last = None
        gpus = set()
        with open(f, newline='') as fh:
            for row in csv.reader(fh):
                if len(row) < 3:
                    continue
                try:
                    u = float(row[2].strip().split()[0])
                except ValueError:
                    continue
                t = row[0].strip()
                first = first or t
                last = t
                gpus.add(row[1].strip())
                n += 1
                tot += u
                busy += u >= 90
        if not n:
            continue
        fmt = '%Y/%m/%d %H:%M:%S'
        life = (time.mktime(time.strptime(last[:19], fmt)) - time.mktime(time.strptime(first[:19], fmt))) / 3600
        out[f.stem] = dict(gpus=len(gpus), hours=round(life, 2), gpu_hours=round(life * len(gpus), 1), mean_util=round(tot / n, 1), share_busy=round(busy / n, 3))
    return out


def main():
    names = [Path(l.strip()).name for l in (POOL / 'runs.txt').read_text().splitlines() if l.strip()]
    runs, spans = [], []
    for nm in names:
        if not (POOL / nm / 'sched.json').exists():
            continue
        e, sp = run_numbers(POOL / nm)
        runs.append(e)
        spans += sp
    orders = []
    for o in rj(POOL / 'supply.json', []) or []:
        orders.append(dict(kind=o.get('kind'), gpus=o.get('gpus'), minutes=o.get('minutes'), asked=o.get('t'),
                           wait_min=round((o['seen'] - o['t']) / 60, 1) if o.get('seen') else None))
    use = usage_numbers()
    alloc = sum(u['gpu_hours'] for u in use.values())
    tot = dict(runs=len(runs), sessions=sum(r['sessions'] for r in runs), codex=sum(r['codex'] for r in runs), claude=sum(r['claude'] for r in runs),
               session_hours=round(sum(r['session_min'] for r in runs) / 60, 1), peak_sessions_pool=peak_of(spans),
               input_m=round(sum(r['input_m'] for r in runs), 1), cached_m=round(sum(r['cached_m'] for r in runs), 1),
               output_m=round(sum(r['output_k'] for r in runs) / 1e3, 2), claude_cost_usd=round(sum(r['claude_cost_usd'] for r in runs), 2),
               retries=sum(r['tries'] for r in runs), frames=sum(r['frames'] or 0 for r in runs),
               render_gpu_h=round(sum(r['render_gpu_h'] for r in runs), 1), gpu_hours_allocated=round(alloc, 1),
               mean_util=round(sum(u['mean_util'] * u['gpu_hours'] for u in use.values()) / alloc, 1) if alloc else None,
               gpu_nodes=len(use), orders=len(orders), orders_never_started=sum(1 for o in orders if o['wait_min'] is None),
               home_change_mb=round(sum(r['home_change_mb'] for r in runs), 1),
               span_h=round((max(b for a, b in spans) - min(a for a, b in spans)) / 3600, 2) if spans else None)
    res = dict(pool=POOL.name, made=time.strftime('%Y-%m-%d %H:%M'), totals=tot, runs=runs, orders=orders, nodes=use)
    (POOL / 'pool_report.json').write_text(json.dumps(res, indent=1))
    print('totals:', json.dumps(tot))
    print('%-16s %-10s %-8s %7s %5s %5s %8s %5s %8s %7s %6s %7s' % ('run', 'script', 'state', 'minutes', 'codex', 'fable', 'sess-min', 'peak', 'input M', 'frames', 'GPU h', 'fable $'))
    for r in runs:
        print('%-16s %-10s %-8s %7.1f %5d %5d %8.1f %5s %8.1f %7s %6.1f %7.2f' % (r['run'], (r['script'] or '')[:10], r['state'], r['total_min'], r['codex'], r['claude'],
                                                                                  r['session_min'], r['peak'], r['input_m'], r['frames'] or '-', r['render_gpu_h'], r['claude_cost_usd']))
    for r in runs:                                  # what a run goes without is said by name, not only counted
        for x in r.get('lacks') or []:
            print('LACKS', r['run'] + ':', x[:400])
    print('orders (kind, wait in minutes):', [(o['kind'], o['wait_min']) for o in orders])
    for k, u in use.items():
        print('node', k, u)


main()
