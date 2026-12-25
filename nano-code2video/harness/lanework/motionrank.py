# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Review the reproducible simulations on the lead's blockout before Sim.keep fixes the data."""
import json
import math
import random

import evidence
import lib


def validate(cfg, con=None):
    on, rows = cfg.get('motion_review', False), cfg.get('motion_holdout', [])
    if type(on) is not bool or (on and not cfg.get('data')):
        raise ValueError('motion_review must be true or false and needs data when on')
    if not isinstance(rows, list) or (rows and not on):
        raise ValueError('motion_holdout is a list of validation measurements for motion_review')
    for i, row in enumerate(rows):
        label = 'motion_holdout[%d]' % i
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) or not row[k].strip()
                                            for k in ('source', 'shot', 'channel', 'unit')):
            raise ValueError(label + ' needs a source, shot, channel and unit')
        a, j, values, tol = row.get('first'), row.get('component', 0), row.get('values'), row.get('tolerance')
        if type(a) is not int or a < 1 or type(j) is not int or j < 0:
            raise ValueError(label + ' needs first (frame, from 1) and component (from 0)')
        if not isinstance(values, list) or not values or any(type(x) not in (int, float) or not math.isfinite(x)
                                                            for x in values + [tol]) or tol < 0:
            raise ValueError(label + ' needs consecutive finite values and a nonnegative tolerance')
        if con:
            shots = {s['id']: s['frames'] for s in con['shots'] if s.get('data')}
            if row['channel'] not in {c['name'] for c in con['data']['channels']} or a + len(values) - 1 > shots.get(row['shot'], 0):
                raise ValueError(label + ' must cover a declared channel inside one led shot')


def compare(timeline, row, sources):
    """Only independent measurements count. Never promote a fitted signal to evidence by omitting its source."""
    if not isinstance(sources, list) or any(not isinstance(x, str) or not x.strip() for x in sources):
        raise ValueError('missing fit_sources in META.json')
    if row['source'].strip().casefold() in {x.strip().casefold() for x in sources}:
        raise ValueError('a motion_holdout source was also used for fitting')
    key = row['channel'], row.get('component', 0)
    c = next((c for c in timeline['columns'] if (c['channel'], c['component']) == key), None)
    if not c or c['unit'] != row['unit']:
        raise ValueError('no matching component and unit for %s[%d] (%s)' % (*key, row['unit']))
    first, values, tol = row['first'], row['values'], row['tolerance']
    got = c['values'][first - 1:first - 1 + len(values)]
    if len(got) != len(values):
        raise ValueError('validation window outside the measured frames')
    errors = [abs(x - y) for x, y in zip(got, values)]
    # The uncertainty of a difference includes both measured endpoints.
    reversed_at = [first + i for i in range(1, len(values)) if abs(values[i] - values[i - 1]) > 2 * tol
                   and (values[i] - values[i - 1]) * (got[i] - got[i - 1]) < 0]
    return dict(source=row['source'], channel=key[0], component=key[1], unit=row['unit'], tolerance=tol,
                frames=[first, first + len(got) - 1], worst=max(errors), misses=[first + i for i, e in enumerate(errors) if e > tol],
                reversed_at=reversed_at)


def table(t):
    """Every declared component, even one which has not moved or has no visible object yet."""
    lines = []
    for c in t['columns']:
        v, dirs = c['values'], c['directions']
        # A fast oscillator can have nearly a thousand changes. Say how many are shown.
        changes = ' '.join('%d:%s' % (f, {-1: '-', 0: '=', 1: '+'}[d]) for f, d in dirs[:20])
        lines.append('%s[%d] %s   %.5g to %.5g   span %.5g   peak %.5g/s   %s%s' % (
            c['channel'], c['component'], c['unit'], v[0], v[-1], c['extent'], c['peak_rate'], changes,
            ' (first 20 of %d)' % len(dirs) if len(dirs) > 20 else ''))
    return '\n'.join(lines)


def draft(sim, row, source, sid):
    files = sim.plain() + [(source / rel, 'out/' + rel) for rel in row['pin']]
    name = 'draft_%s_%s' % (row['name'], sid)
    cmd = ('cd ~/work && blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py '
           '-P ~/kit/motiondraft.py -- --shot %s%s > out/draft.log 2>&1' % (sid, ' --save' if sim.ns['TIME'].minutes() else ''))
    return sim.ns['code_task'](name, files, cmd, minutes=sim.cfg['set_min'])


def inspect(out, shot, pin):
    t = lib.read_json(out / 'check/timeline.json')
    evidence.require(t['shot'] == shot['id'] and t['frames'] == shot['frames'] and t['pin'] == pin, 'wrong motion draft')
    evidence.require(t['columns'] and all(len(c['values']) == t['frames'] for c in t['columns']), 'incomplete timeline')
    evidence.picture(out / 'check/motion.png', t['size'])
    return t


def inputs(sim, con):
    authors = ['solo'] if sim.cfg['mode'] == 'solo' else sim.cands()
    # The later camera election can legitimately replace the lens and zone.
    shots = [{k: v for k, v in s.items() if k not in ('lens_mm', 'camera_by', 'camera_zone')} for s in con['shots']]
    minutes = sim.ns['TIME'].minutes()                # without `time_preview_min` the question is the one of before
    return lib.fingerprint([sim.ns['SCENE_TEXT'], authors, sim.cfg.get('motion_holdout', [])] + ([minutes] if minutes else []) +
                           [con['data'], con['fps'], shots])


def verify(sim, choice):
    review = choice.get('review')
    if review or sim.cfg.get('motion_review'):
        con = lib.read_json(sim.ns['HAND'] / 'contracts.json')
        if not sim.cfg.get('motion_review') or not review or review.get('inputs') != inputs(sim, con):
            raise lib.QuestionChanged('motion review switched or its targets changed after the data was chosen')
        if review['chosen'] != choice['chosen']:
            raise lib.QuestionChanged('the motion review and the choice disagree')
        if review.get('order'):
            win = next((r for r in choice['candidates'] if r['name'] == review['order'][0]), {})
            if win.get('name') != choice['chosen'] or not win.get('ok') or any(
                    choice['pin'].get(k) != v for k, v in win['pin'].items()):
                raise lib.QuestionChanged('the simulation in use differs from the one that won')
            # Recheck the drafts once on a scheduler restart. Later calls guard the data pins repeatedly.
            mark = lib.fingerprint(review)
            if sim.ns['TIME'].minutes() and getattr(sim, 'checked_motion', None) != mark:
                for shots in review['drafts'].values():
                    for r in shots.values():
                        d = sim.ns['S'] / r['task']
                        receipt = lib.read_json(sim.run / 'q/done' / (d.name + '.json')) or {}
                        if not r.get('proof') or receipt.get('proof_files') != r['proof'] or not evidence.admit(d):
                            raise lib.QuestionChanged('changed motion draft: ' + d.name)
                        sim.ns['TIME'].verify(r.get('delivery'))
                sim.checked_motion = mark


def rank(sim, candidates, runs):
    """One blind seat. No quality decision by order, by a missing vote or by a missing picture."""
    cfg, ns = sim.cfg, sim.ns
    con = lib.read_json(ns['HAND'] / 'contracts.json')
    validate(cfg, con)                            # the config may have changed since handover
    rows = [r for r in candidates if r['ok']]
    if not rows:
        return None, dict(review=dict(inputs=inputs(sim, con), chosen='solo' if cfg['mode'] == 'solo' else 'provisional',
                                      why='no reproducible candidate to review'))
    random.Random(cfg['seed']).shuffle(rows)
    names = dict(zip('AB', rows))
    shots = {s['id']: s for s in con['shots'] if s.get('data')}
    work = {(letter, sid): draft(sim, row, runs[row['name']] / 'work/out', sid)
            for letter, row in names.items() for sid in shots}
    ns['wait']([d.name for d in work.values()])
    time = ns['TIME']
    time.proposals((shots[sid], d / 'work/out') for (_, sid), d in work.items())
    pictures, lines, drafts = [], [], {}
    for letter, row in names.items():
        records = drafts[letter] = {}
        sources = lib.read_json(runs[row['name']] / 'work/out/data/META.json').get('fit_sources')
        lines.append('Candidate %s' % letter)
        for sid, shot in shots.items():
            d = work[letter, sid]
            t = evidence.admit(d, lambda out: inspect(out, shot, row['pin']))
            if not t:
                sim.refuse('motion review: no verified film-rate draft from %s, see out/draft.log' % d.name)
            try:
                tests = [compare(t, x, sources) for x in cfg.get('motion_holdout', []) if x['shot'] == sid]
            except ValueError as e:
                sim.refuse('motion review: %s cannot be validated: %s' % (row['name'], e))
            records[sid] = dict(task=d.name, frames=t['frames'], shown=t['shown'], validation=tests, **(dict(fit_sources=sources) if time.minutes() else {}),
                                proof=lib.read_json(sim.run / 'q/done' / (d.name + '.json'))['proof_files'])
            pic = '%s_%s.png' % (letter, sid)
            pictures.append((d / 'work/out/check/motion.png', pic))
            lines.append('%s   %d frames at %g fps, shutter %g intervals. Unbound: %s. Binding errors: %s.' %
                         (pic, t['frames'], t['fps'], t['shutter'], t['waiting'], t['errors']))
            if time.minutes():
                rec = time.blockout(sid, d)
                records[sid]['delivery'] = rec
                if rec and rec.get('preview'):
                    pair = '%s_%s_pair.png' % (letter, sid)
                    pictures.append((time.folder(rec) / 'pair.png', pair))
                    lines.append('%s shows sharp frames above the same frames with provisional shutter and look. '
                                 'Consider what reads there. %s' % (pair, json.dumps(rec['preview'])))
                else:
                    lines.append('No provisional delivery strip for this shot.')
            lines.append(table(t))
            lines.append('Reported events (%d, first 30 shown): %s' % (len(t['events']), json.dumps(t['events'][:30])))
            lines.append('Independent checks: %s' % json.dumps(tests))
    prompt = ns['jprompt']('SIMRANK.md', BRIEF=ns['SCENE_TEXT'], DATA=json.dumps(con['data']),
                           SHOTS=json.dumps(list(shots.values())), TABLE='\n'.join(lines))
    seat = ('rank_motion', prompt, pictures, 'simrank_schema.json', 'codex')
    ns['judge'](*seat[:4], minutes=cfg['judge_min'], model=seat[4])
    answer = ns['judged']([seat], minutes=cfg['judge_min'])[seat[0]]
    order = (answer or {}).get('ranking', [])
    if (sorted(r['candidate'] for r in order) != sorted(names)
            or any(r['shot'] not in shots or not 1 <= r['frame'] <= shots[r['shot']]['frames']
                   or time.minutes() and not r['observation'].strip() for r in order)
            or answer['decision'] != 'choose' or time.minutes() and not answer['reason'].strip()):
        sim.refuse('motion review: no complete observed ranking to freeze. See rank_motion and its drafts. %s' %
                   ((answer or {}).get('reason') or 'No ballot.'))
    ranked = [names[r['candidate']]['name'] for r in order]
    lib.log('motion review:', ranked, answer['reason'])
    return names[order[0]['candidate']], dict(review=dict(inputs=inputs(sim, con), chosen=ranked[0], order=ranked,
                                                         drafts=drafts, answer=answer))
