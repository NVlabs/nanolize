# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Replay of an archived pool against the supply's rules for ordering ahead of a farm. Reads only: the pool's ledger
(supply.json: when each order was sent, when its node first answered, when it was gone) and, of each run, its
farm_forecast.json, farm/open and farm/closed. Nothing is ordered and nothing is written but the result.

    python3 _replay_supply.py TREE POOL [OUT.json] [supply options, e.g. --patience 4 --lead 15 --farm-minutes 10]

What it shows, for every farm of the pool: when the first order for frames went out and how many GPUs of frames-only
nodes were up as the farm opened and 5, 10 and 20 minutes later (recorded); then, with the ledger as it stood at each
moment, which kind the rules would try first, with what lead, and when the first order would have gone out.
What it cannot show: what the queue would have done with orders sent at another time or in another shape. The line
"shifted" is the recorded orders moved earlier by the minutes gained, each with the wait it really had: a lower bound
on the gain when the queue was full (an earlier order waits in a fuller queue or a less full one, nobody knows), and
no statement at all about orders that never started."""
import json
import os
import sys
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
os.environ['SUPPLY_DRY'] = '1'                      # the stand-in cluster: this program must not be able to order
import supply  # noqa: E402

POOL = Path(sys.argv[2]).resolve()
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith('--') else None
a = supply.options([x for x in sys.argv[3:] if OUT is None or x != str(OUT)])
hm = lambda t: time.strftime('%d %H:%M:%S', time.localtime(t))      # noqa: E731


def rj(p):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return None


ledger = [j for j in rj(POOL / 'supply.json') or [] if isinstance(j, dict) and j.get('job')]
gpu_jobs = [j for j in ledger if j.get('gpus')]
farms = []
for line in (POOL / 'runs.txt').read_text().split('\n'):
    run = Path(line.strip())
    opened, fc = rj(run / 'farm' / 'open') if line.strip() else None, rj(run / 'farm_forecast.json') if line.strip() else None
    if isinstance(opened, (int, float)) and isinstance(fc, dict):
        closed = os.path.getmtime(run / 'farm' / 'closed') if (run / 'farm' / 'closed').exists() else None
        farms.append(dict(run=run.name, open=float(opened), at=float(fc['at']), written=os.path.getmtime(run / 'farm_forecast.json'),
                          gpu_hours=float(fc['gpu_hours']), closed=closed))
farms.sort(key=lambda f: f['open'])
phases = []                                         # farms whose times overlap share the orders: one phase
for f in farms:
    if phases and f['written'] < max(x['closed'] or x['open'] for x in phases[-1]):
        phases[-1].append(f)
    else:
        phases.append([f])


def up(jobs, t):
    """GPUs of these jobs whose node answered at the moment t."""
    return sum(j['gpus'] for j in jobs if j.get('seen') and j['seen'] <= t and (j.get('gone') or 1e18) > t)


def after(jobs, t):
    """Minutes after the moment t at which the first and the last of these jobs' nodes answered (0: before t)."""
    v = sorted(max(0.0, (j['seen'] - t) / 60) for j in jobs if j.get('seen'))
    return [round(v[0], 1), round(v[-1], 1)] if v else None


def first_order(f, t0):
    """The moment from t0 on at which the rules would send the first order for this forecast, the kind tried first,
    its lead and the words for it; the ledger is read as it stood at each moment."""
    want = min(a['farm_gpus'], -(-f['gpu_hours'] * 3600 // (a['farm_minutes'] * 60)))
    t = t0
    while t < f['open'] + 3600:
        d = supply.delivery(ledger, t, a)
        best = min(supply.step_of(k, d, a) for k in a['shapes'])
        kinds = [k for k in a['shapes'] if supply.step_of(k, d, a) == best]
        lead, why = supply.lead_of(kinds, d, want, a)
        if f['at'] - lead * 60 < t:
            return t, ' '.join(dict.fromkeys(kinds)), lead, why
        t += 30
    return None, None, None, None


res = []
print('pool %s: %d orders in the ledger, %d farms in %d phases; options: lead %g to %g min (%g without a measure), recent %g min, patience %g min, farm target %g min' % (
    POOL.name, len(ledger), len(farms), len(phases), a['lead_min'], a['lead_max'], a['lead'], a['recent'], a['patience'], a['farm_minutes']))
for ph in phases:
    t0, t1 = min(f['written'] for f in ph), max(f['closed'] or f['open'] for f in ph)
    orders = sorted((j for j in gpu_jobs if j['kind'].startswith('farm') and t0 - 60 <= j['t'] <= t1), key=lambda j: j['t'])
    sess = [j for j in gpu_jobs if not j['kind'].startswith('farm')]
    f0 = ph[0]
    rec_first = orders[0]['t'] if orders else None
    new_first, kind, lead, why = min((first_order(f, f['written']) for f in ph), key=lambda x: x[0] or 1e18)
    gain = (rec_first - new_first) / 60 if rec_first and new_first else None
    started = [j for j in orders if j.get('seen')]
    shifted = [dict(j, seen=j['seen'] - gain * 60, gone=(j.get('gone') or 1e18) - gain * 60) for j in started] if gain and gain > 0 else started
    leave = [j for j in sess if j.get('seen') and j['seen'] <= f0['open'] and (j.get('gone') or 1e18) > f0['open']
             and j['seen'] + j['minutes'] * 60 - 90 < f0['at'] + a['farm_minutes'] * 60]
    row = dict(farms=[f['run'] for f in ph], first_open=hm(f0['open']),
               forecast_written_min_before_open=round((f0['open'] - f0['written']) / 60, 1),
               forecast_at_minus_open_min=round((f0['at'] - f0['open']) / 60, 1),
               recorded=dict(first_order_min_before_open=round((f0['open'] - rec_first) / 60, 1) if rec_first else None,
                             orders=len(orders), started=len(started), never_started=len(orders) - len(started),
                             start_waits_min=[round((j['seen'] - j['t']) / 60, 1) for j in started],
                             farm_gpus_up={'at open': up(orders, f0['open']), '+5': up(orders, f0['open'] + 300), '+10': up(orders, f0['open'] + 600), '+20': up(orders, f0['open'] + 1200)},
                             first_and_last_node_up_min_after_open=after(started, f0['open']),
                             session_gpus_alive_at_open=up(sess, f0['open']),
                             session_gpus_on_nodes_ending_before_the_farm_target=sum(j['gpus'] for j in leave)),
               rules=dict(first_order_min_before_open=round((f0['open'] - new_first) / 60, 1) if new_first else None, tried_first=kind,
                          lead_min=round(lead, 1) if lead else None, why=why, minutes_gained=round(gain, 1) if gain is not None else None,
                          queue=[supply.told(k, supply.delivery(ledger, new_first, a)) for k in dict.fromkeys(a['shapes'])] if new_first else None),
               shifted=dict(farm_gpus_up={'at open': up(shifted, f0['open']), '+5': up(shifted, f0['open'] + 300), '+10': up(shifted, f0['open'] + 600), '+20': up(shifted, f0['open'] + 1200)},
                            first_and_last_node_up_min_after_open=after(shifted, f0['open'])),
               per_farm=[dict(run=f['run'], open=hm(f['open']), gpu_hours=round(f['gpu_hours'], 1),
                              farm_gpus_up_at_open=up(orders, f['open']), shifted_farm_gpus_up_at_open=up(shifted, f['open'])) for f in ph])
    res.append(row)
    print('\nphase %s .. %s: %s' % (hm(t0), hm(t1), ' '.join(row['farms'])))
    print('  forecast written %.1f min before the first farm opened; it said %.1f min later than the farm really opened' % (row['forecast_written_min_before_open'], row['forecast_at_minus_open_min']))
    r = row['recorded']
    print('  recorded: first order %s min before the opening; %d orders, %d started (waits %s min), %d never; frames-only GPUs up %s, first and last node %s min after the opening; session GPUs alive at the opening %d, of them %d on nodes that end before the farm target' % (
        r['first_order_min_before_open'], r['orders'], r['started'], r['start_waits_min'], r['never_started'], r['farm_gpus_up'], r['first_and_last_node_up_min_after_open'],
        r['session_gpus_alive_at_open'], r['session_gpus_on_nodes_ending_before_the_farm_target']))
    n = row['rules']
    print('  rules:    first order %s min before the opening (%s min sooner), %s first; %s' % (n['first_order_min_before_open'], n['minutes_gained'], n['tried_first'], n['why']))
    for line in n['queue'] or []:
        print('              ' + line)
    print('  shifted:  frames-only GPUs up %s, first and last node %s min after the opening' % (row['shifted']['farm_gpus_up'], row['shifted']['first_and_last_node_up_min_after_open']))
    for f in row['per_farm']:
        print('    %-8s opened %s, %.1f GPU hours: frames-only GPUs up at its opening %d recorded, %d shifted' % (f['run'], f['open'], f['gpu_hours'], f['farm_gpus_up_at_open'], f['shifted_farm_gpus_up_at_open']))
if OUT:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(pool=str(POOL), options={k: v for k, v in a.items() if isinstance(v, (int, float, str, bool))}, phases=res), indent=1))
    print('\nwritten', OUT)
