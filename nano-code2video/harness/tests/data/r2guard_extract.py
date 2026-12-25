# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Small fixtures from the archived scenes: what the id pass saw of every round-2 package before and after, and what was decided."""
import glob, json, os, sys
out = {}
pools = {}
def views(folder):
    res = {}
    for p in sorted(glob.glob(folder + '/*.json')):
        try:
            v = json.load(open(p))
        except Exception:
            continue
        if isinstance(v, dict) and 'packages' in v and v.get('shot'):
            res[v['shot']] = {pid: [int(e.get('pieces_ge_64px', 0)), float(e.get('pixel_share', 0))] for pid, e in v['packages'].items()}
    return res
runs = sorted(set(glob.glob('*/stage/4-shots.json') + glob.glob('*/*/stage/4-shots.json')))
for f in runs:
    r = f[:-len('/stage/4-shots.json')]
    try:
        d = json.load(open(f)); lk = json.load(open(r + '/stage/3-look.json')); cfg = json.load(open(r + '/config.json'))
    except Exception as e:
        print('skip', r, repr(e)[:80]); continue
    v1 = views(r + '/views1')
    sets = {'a': views(r + '/s/r2set/work/out/views'), 'b': views(r + '/s/r2setb/work/out/views')}
    rows = []
    for pid, vv in (d.get('round2') or {}).items():
        for tag, e in vv.items():
            if not isinstance(e, dict) or 'usable' not in e or 'pieces' not in e:
                continue
            w = sets['b' if tag == 'b' else 'a']
            if not v1 or not w:
                continue
            rnd = lambda v: [v[0], float('%.7g' % v[1])]
            rows.append(dict(pid=pid, tag=tag, usable=e['usable'], why=e['why'], pieces=e['pieces'], pieces_before=e.get('pieces_before'),
                             before={s: rnd(v1[s].get(pid, [0, 0.0])) for s in v1}, after={s: rnd(w[s].get(pid, [0, 0.0])) for s in w}))
    if rows:
        # Keep scene grouping without publishing local pool or run names.
        group = pools.setdefault(r.split('/')[0], len(pools) + 1)
        out[f'group{group}/scene{len(out) + 1}'] = dict(r2_keep=cfg.get('r2_keep', 0.8), rows=rows)
    print(r, len(rows), 'rows; views1', len(v1), 'r2set', len(sets['a']), 'r2setb', len(sets['b']))
json.dump(out, open(sys.argv[1], 'w'), separators=(',', ':'))
print('scenes', len(out), 'rows', sum(len(v['rows']) for v in out.values()), 'bytes', os.path.getsize(sys.argv[1]))
