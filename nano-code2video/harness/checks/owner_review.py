# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Name the cause of each finding on an elected lock and freeze the question for later locks."""
import json
import re
from collections import defaultdict
from pathlib import Path

import closure
import lib
import owner
import owner_views
import pilots
import take


def findings(ns, r, lock):
    """Exactly the evidence that reaches review_text, keeping separate witnesses separate."""
    win = lock['name']
    c = next(x for x in r['candidates'] if x['name'] == win)
    for i, text in enumerate(c.get('rules_failed') or []):
        yield 'rule%d' % i, 'Failed rule ' + text, {}
    for key, prefix, model in [('checklist', 'ck_', 'codex'), ('checklist_claude', 'ckf_', 'claude')]:
        a = c.get(key) or {}
        who = dict(seats=[dict(name=prefix + win, model=model)])
        for i, x in enumerate(a.get('issues') or []):
            yield prefix + str(i), '%s Suggested change: %s' % (x['issue'], x['fix']), who
        for q in ns['QUESTIONS']:
            if a.get(q) == 'no':
                yield prefix + q, 'Answered no to ' + q, who
        if a.get('photo_or_render') == 'render':
            yield prefix + 'render', 'Called the middle frame a render. ' + a['why'], dict(who, frames=[(lock['frames'] + 1) // 2] * 2)
    for it in ns['preferred'](r, win):
        view = take.view_key(it['judge'], it['view'], lock, lock)
        path = ns['view_file'](lock['dir'], view, lock['frames'])
        yield it['judge'], 'Preferred the other version. ' + it['answer']['reason'], dict(
            seats=[dict(name=it['judge'], model=it['model'])], view=str(path.relative_to(Path(lock['dir']) / 'check')))


def critic(run, sid, packages):
    """The first critic saw a preliminary set. Preserve the attribution without treating it as current."""
    notes = (lib.answer('crit_' + sid) or {}).get('notes') or []
    for i, row in enumerate(notes if isinstance(notes, list) else []):
        if not isinstance(row, dict) or not isinstance(row.get('problems'), list):
            continue
        pid = str(row.get('package', '')).upper()
        for j, problem in enumerate(row['problems']):
            named = pid in packages
            it = closure.add(run, 'critic', sid, '%d_%d' % (i, j), str(problem), version='round1',
                             owner='package:' + pid if named else 'plan', owner_reason='the earlier critic named ' + pid)
            closure.settle(run, it['id'], 'note' if named else 'left', 'owner',
                           'earlier set, see the notes before round two' if named else 'unknown package on the earlier set')


def collect(ns, sh, locks, regions):
    """Take the list once. A late answer may reach the ledger but cannot generate another round."""
    run = ns['RUN']
    ns['REAL'].elected(sh)
    closure.take_in(run)
    todo = []
    for sid, lock in sorted(locks.items()):
        critic(run, sid, {r['id'] for r in regions})
        for key, text, fields in findings(ns, sh['shots'][sid], lock):
            closure.add(run, 'election', sid, key, text, version=lock['name'], **fields)
        closure.follow(run, sid, lock['name'])
        closure.rules(run, sid, 'owner')
        for it in closure.open_items(run, sid):
            if it.get('version') not in (None, lock['name']):
                continue
            if it['source'] == 'close':
                state = pilots.read(pilots.state_file(run, sid, lock['name'])) or {}
                for e in state.get('elements') or []:
                    if e['k'] == it['id'].split(':', 2)[-1]:
                        it['seats'] = [dict(name=j['name'], model=j['family']) for j in e.get('judges', [])]
                        it['part'] = e.get('part')
                        # The whole panel sees the recheck. Only named rejections count as render calls.
                        it['calls'] = []
                        for j in it['seats']:
                            answer = lib.answer(j['name']) or {}
                            if answer.get('accept') == 'fail' and re.search(r'\brender(?:ed|ing)?\b', answer.get('reason', ''), re.I):
                                it['calls'].append(j['name'])
                        if it.get('provisional') and it['part']:
                            it.pop('owner', None)
                            owner.assign(run, [it])
            todo.append(it)
    return todo


def question(ns, shot, lock, regions, data, items, prefix):
    sid = shot['id']
    pics, ids, text = closure.evidence_of(items, lock['dir'])
    views = []
    for key, item in zip(ids, items):
        if item.get('part'):
            views.append('The plan names part %s for finding %s.' % (item['part'], key))
    # Use the names in the lock both in the prompt and for the files the seat opens.
    ck = Path(lock['dir']) / 'check'
    pics = [(p, p.name if name in ('SHOT.png', 'MID.jpg') else name) for p, name in pics]
    for view in list(lock['check']['proofs']) + (['reel/sheet.jpg', 'reel/pair.jpg'] if lock.get('reel') else []):
        if not re.fullmatch(r'crop_[clrbs]\.png|proof_f\d{3,}\.png|strip\.png|mid_small\.jpg|reel/(?:sheet|pair)\.jpg', view):
            continue
        if view == 'mid_small.jpg':
            continue
        place = owner_views.locate(ns['RUN'], {}, lock, view)
        name = Path(view).name
        if view != 'strip.png':
            pics.append((ck / view, name))
        title = view if name == view else '%s (file %s)' % (view, name)
        views.append('%s shows frames %s%s' % (title, place['frames'], ', pixels ' + json.dumps(place['pixels'], sort_keys=True)
                                             if place.get('pixels') else ''))
    views.append('mid_small.jpg shows frame %d' % ((lock['frames'] + 1) // 2))
    sources = dict(packages=regions, data=data, modules=sorted(p.name for p in ck.parent.glob('*.py')),
                   shared=[Path(p).name for p in ns['CFG'].get('shared') or []], preliminary=[dict(owner=i['owner'], problem=i['text'])
                   for i in closure.items(ns['RUN'], sid, source='critic')])
    prompt = ns['jprompt']('OWNER.md', SHOT=sid, CONTRACT=json.dumps(shot, sort_keys=True),
                           SOURCES=json.dumps(sources, sort_keys=True), VIEWS='\n'.join(views), ITEMS=text)
    return (prefix + sid, prompt, pics, 'owner_schema.json', closure.seat_model(ns['CFG'])), ids


def destination(value, packages, pixels):
    """The answer can choose one or two existing ids. Never take an arbitrary name for a session or file."""
    if value in ('shot', 'simulation', 'shared', 'plan'):
        return value
    if value == 'pixels':
        top = max(pixels.values(), default=0)
        ids = [p for p, n in pixels.items() if n == top and n > 0]
        if len(ids) == 1 and ids[0] in packages:
            return 'package:' + ids[0]
        raise ValueError('no unique package fills the crop')
    if isinstance(value, str) and value.startswith('package:'):
        ids = value[8:].split('+')
        if 1 <= len(ids) <= 2 and len(ids) == len(set(ids)) and set(ids) <= packages:
            return 'package:' + '+'.join(sorted(ids))
    raise ValueError('unknown owner or package outside this shot')


def point(run, it, n, lock, packages, seat, row):
    """An explicit attribution or evidence window in the ledger takes precedence over a guess."""
    p = dict(n=n, id=it['id'], shot=it['shot'], version=it.get('version'), text=it['text'], owner='plan',
             why='no unique answer for this finding', seats=it.get('seats') or [dict(name=seat[0], model=seat[-1])])
    value = it.get('owner') if not it.get('provisional') else None
    if row:
        p.update({k: row[k] for k in ('why', 'severity', 'question', 'element', 'method', 'render')})
        if it.get('severity') in owner.LEVELS:
            p['severity'] = it['severity']
        if it.get('question'):
            p['question'] = it['question']
        try:
            if row['view'] == 'none':
                raise ValueError('the seat could not see this fault')
            p['place'] = owner_views.locate(run, it, lock, it.get('view') or row['view'])
        except ValueError as e:
            p['blocked'] = str(e)
        if value:
            p['why'] = it.get('owner_reason') or 'named in the ledger'
        else:
            value = row['owner']
    else:
        p['blocked'] = p['why']
        value = value or it.get('owner') or 'plan'
    try:
        p['owner'] = destination(value, packages, p.get('place', {}).get('pixels', {}))
    except ValueError as e:
        p.update(blocked=str(e), why=str(e))
    if it['source'] == 'real' and it.get('level') == 'address':
        p['repeated'] = True
    if 'calls' in it:
        p['calls'] = it['calls']
    return p


def route(ns, locks, regions, contracts, items, ask, prefix='ownerroute_'):
    groups, tasks = {}, []
    for shot in contracts['shots']:
        sid = shot['id']
        todo = [i for i in items if i['shot'] == sid]
        if not todo:
            continue
        here = [r for r in regions if r['id'] not in owner.outside(regions, sid)]
        task, ids = question(ns, shot, locks[sid], here, contracts.get('data'), todo, prefix)
        tasks.append(task)
        groups[sid] = task, ids, {r['id'] for r in here}
    got = ask(tasks)
    out = []
    for n, it in enumerate(items, 1):
        sid = it['shot']
        task, ids, packages = groups[sid]
        rows = [r for r in (got.get(task[0]) or {}).get('routes', []) if ids.get(r['id']) == it['id']]
        out.append(point(ns['RUN'], it, n, locks[sid], packages, task, rows[0] if len(rows) == 1 else None))
    return out


METHODS = {
    'variants': 'Build distinct shapes with different proportions and histories (real.md 2).',
    'edges': 'Model thickness and worn or bevelled edges that catch light in silhouette (real.md 3).',
    'layers': 'Separate the base material, exposed wear and deposits in use (real.md 4).',
    'contact': 'Build the support, compression and sag where surfaces meet (real.md 5).',
    'simulation': 'Settle or drape under gravity and bake the resulting shape (sim.md).',
}


def escalation(points, trials):
    """Count a witness once on a version. A checklist and its explanation can describe the same flaw."""
    calls = defaultdict(set)
    def key(p):
        element = ' '.join(p.get('element', '').casefold().split())
        if element in ('', 'unknown'):
            return None
        return (p['owner'], p['shot'] if p['owner'] == 'shot' else None, element)

    for p in points:
        k = key(p)
        if p.get('repeated'):
            calls[k].update(('first', 'second'))
        elif p.get('render') == 'yes':
            calls[k].update(p.get('calls', [s['name'] for s in p['seats'] if not s['name'].startswith(('ownerroute_', 'ownerlate_'))]))
        for t in trials:
            for v in t.get('checks', {}).get(p['id'], {}).get('votes', []):
                if (v.get('answer') or {}).get('render') == 'yes':
                    calls[k].add((t['round'], v['seat']))
    second = dict(variants='layers', edges='layers', layers='edges', contact='simulation', simulation='contact')
    return {p['id']: 'Reviewers have called %s a render twice. Change the method. %s Already tried that? %s'
            % (p['element'], METHODS[p['method']], METHODS[second[p['method']]])
            for p in points if key(p) and len(calls[key(p)]) >= 2}
