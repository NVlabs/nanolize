# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Collect the ballots of finished scenes for tests/more/votes_replay.py.

    python3 -B votes_collect.py POOL OUT.json.gz RUN [RUN ...]     on a compute node: it reads many small files

For each scene: every seat of the contests that the rules of spare.py touch (lighting, cameras, the election of
each shot with its checklists, the fix, the finishes), with the choices its judge made and the relative timing.
Only equality matters for comments. The exported file uses local labels for them and for films and runs.
The source runs are read-only. A destination ending in .json still gives an uncompressed fixture.
"""
import gzip
import json
import re
import sys
from pathlib import Path

SEAT = re.compile(r'^(lj|cj|fj|lv|pj\d*|mj\d*|ckf?|hj)_')
CHOICES = ('better', 'better_frame', 'more_things', 'finer_detail', 'more_real')


def rj(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def slim(ans):
    """Keep choices and the remark for labelling at export. None for no answer."""
    if not isinstance(ans, dict) or not ans:
        return None
    out = {k: ans[k] for k in CHOICES if ans.get(k) in ('L', 'R', 'tie')}
    if ans.get('reason'):
        out['reason'] = str(ans['reason'])
    return out or None


def slim_check(ck):
    if not isinstance(ck, dict) or not ck:
        return None
    out = {k: v for k, v in ck.items() if v in ('yes', 'no', 'unseen', 'photo', 'render')}
    out['why'] = str(ck.get('why', ''))
    out['issues'] = [dict(issue=str(x.get('issue', '')), fix=str(x.get('fix', ''))) for x in (ck.get('issues') if isinstance(ck.get('issues'), list) else [])
                     if isinstance(x, dict)]
    return out


def seat_answer(run, name):
    """The answer the scene used for a seat whose record keeps only totals: the seat's own, or its second asking's."""
    again = run / 's' / (name + 'r')
    return slim(rj((again if again.is_dir() else run / 's' / name) / 'work' / 'answer.json'))


def _read_scene(run):
    cfg = rj(run / 'config.json', {})
    look, shots, fix, fin = [rj(run / 'stage' / (t + '.json'), {}) for t in ('3-look', '4-shots', '5-fix', '5b-look')]
    out = dict(run=run.name, cfg={k: cfg.get(k) for k in ('frame_first', 'shot_cands', 'fable', 'pair_judges', 'motion_judges', 'cam_judges',
                                                          'look_judges', 'gate', 'look_variants', 'dp', 'fix_min', 'look_pass')},
               stages={t: [d.get('_start'), d.get('_end')] for t, d in (('3-look', look), ('4-shots', shots), ('5-fix', fix), ('5b-look', fin))})
    out['light'] = dict(valid=look.get('valid'), winner=look.get('winner'), votes=look.get('votes'),
                        seats=[dict(name=i['judge'], model=i['model'], shot=i['shot'], flip=i['flip'], answer=slim(i.get('answer'))) for i in look.get('items') or []])
    cams = {}
    for sid, c in ((look.get('cams') or {}).get('shots') or {}).items():
        names, seats, order = c['candidates'], [], {}
        for r in c.get('reasons') or []:
            i, j = names.index(r['a']), names.index(r['b'])
            m = order[(i, j)] = order.get((i, j), -1) + 1
            seats.append(dict(name='cj_%s_%d%d_0_%d' % (sid, i, j, m), a=r['a'], b=r['b'], model=r['model'], flip=r['flip'], answer=slim(r.get('answer'))))
        cams[sid] = dict(candidates=names, winner=c.get('winner'), seats=seats)
    out['cams'] = dict(shots=cams, dropped=bool((look.get('cams') or {}).get('dropped')))
    out['shots'] = {}
    for sid, r in (shots.get('shots') or {}).items():
        out['shots'][sid] = dict(
            winner=r.get('winner'), rule=r.get('rule'),
            candidates=[dict(name=c['name'], valid=c.get('valid'), fallback=c.get('fallback', False), rules_failed=c.get('rules_failed'),
                             checklist=slim_check(c.get('checklist')), checklist_claude=slim_check(c.get('checklist_claude'))) for c in r.get('candidates') or []],
            seats=[dict(name=i['judge'], model=i['model'], view=i['view'], kind=i['kind'], flip=i['flip'], a=i.get('a'), b=i.get('b'), answer=slim(i.get('answer')))
                   for i in r.get('items') or []])
    out['fix'] = {}
    for sid, f in (fix.get('shots') or {}).items():
        e = dict(version=f.get('version'), fixed=f.get('fixed'), fix=f.get('fix'), votes=f.get('fix_votes'), seats=[])
        if f.get('fix_votes') is not None:
            for vi, key in enumerate(('f1', 'f2', 'f3')):
                for j in range(3):
                    name = 'fj_%s_%s_%d' % (sid, key, j)
                    done = rj(run / 'q' / 'done' / (name + '.json'))
                    if done is None:
                        continue
                    e['seats'].append(dict(name=name, model=done.get('kind'), view=key, flip=(vi + j) % 2 == 1, answer=seat_answer(run, name)))
        out['fix'][sid] = e
    out['finish'] = {}
    for sid, lk in (fin.get('look') or {}).items():
        e = dict(winner=lk.get('winner'), finishes={})
        for v, rec in (lk.get('finishes') or {}).items():
            seats = []
            for vi in range(3):
                for m in range(3):
                    name = 'lv_%s_%s_%d_%d' % (sid, v, vi, m)
                    done = rj(run / 'q' / 'done' / (name + '.json'))
                    if done is None:
                        continue
                    seats.append(dict(name=name, model=done.get('kind'), view=vi, flip=(vi + m) % 2 == 1, answer=seat_answer(run, name)))
            e['finishes'][v] = dict(usable=rec.get('usable'), better=rec.get('better'), more_real=rec.get('more_real'), score=rec.get('score'),
                                    why=rec.get('why'), seats=seats)
        out['finish'][sid] = e
    times = {}
    for p in sorted((run / 'q' / 'done').glob('*.json')):
        if SEAT.match(p.stem):
            d = rj(p, {})
            times[p.stem] = [d.get('kind'), round(float(d.get('start') or 0), 1), round(float(d.get('end') or 0), 1)]
    out['times'] = times
    return out


def public_ballots(scenes):
    """Relabel in input order. Keep group membership, ties, durations and missing-time markers."""
    films, runs, remarks = {}, {}, {}

    def label_text(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key in ('reason', 'why', 'issue', 'fix', 'rule') and isinstance(value, str):
                    obj[key] = remarks.setdefault(value, 'text%05d' % (len(remarks) + 1))
                else:
                    label_text(value)
        elif isinstance(obj, list):
            for value in obj:
                label_text(value)

    for scene in scenes:
        name = scene['run']
        film = films.setdefault(name.partition('_')[0], 'film%d' % (len(films) + 1))
        scene['run'] = runs.setdefault(name, '%s_%03d' % (film, len(runs) + 1))
        # Stage rows hold [start, end], seat rows [model, start, end]. Each scene is replayed alone.
        rows = [*scene['stages'].values(), *scene['times'].values()]
        stamps = [(row, i) for row in rows for i in (-2, -1) if row[i]]
        if stamps:
            first = min(row[i] for row, i in stamps)
            for row, i in stamps:
                row[i] = (row[i] - first) + 946684800  # 2000-01-01 UTC
        label_text(scene)
    return {'scenes': scenes}


def write_ballots(dst, scenes):
    data = json.dumps(public_ballots(scenes), separators=(',', ':')).encode()
    if dst.suffix == '.gz':
        with dst.open('wb') as f, gzip.GzipFile(filename='', fileobj=f, mode='wb', mtime=0) as out:
            out.write(data)
    else:
        dst.write_bytes(data)


if __name__ == '__main__':
    pool, dst = Path(sys.argv[1]), Path(sys.argv[2])
    scenes = [_read_scene(pool / name) for name in sys.argv[3:]]
    write_ballots(dst, scenes)
    for scene in scenes:
        print(scene['run'], len(scene['shots']), 'shots', len(scene['times']), 'seats', flush=True)
    print('written', dst, dst.stat().st_size, 'bytes')
