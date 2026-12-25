# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Independent versions of hard packages in round two (config hard_versions).

Use the same view of the same set for every version of a package. Ask both ways round, and check
the judges on an identical pair before accepting a change. The shot election is a separate decision.
"""
from itertools import combinations
import string

import evidence
import lib

# With the usual two families this is at most three primary authors per package. At the default
# 14 packages that adds at most 28 to the measured 43 production homes of one pass (mkrun.py).
MAX = 6


def number(cfg):
    n = cfg.get('hard_versions', 0)
    if type(n) is not int or not (n == 0 or 2 <= n <= MAX):
        raise ValueError('hard_versions must be 0 (off) or an integer from 2 to %d' % MAX)
    if n and cfg.get('hero_second', 'claude') not in ('codex', 'claude'):
        raise ValueError('hero_second must be codex or claude')
    return n


def on(cfg):
    return cfg.get('mode') == 'team' and not cfg.get('adopt') and number(cfg)


def authors(cfg):
    """Keep the configured second author. From the third seat on, prefer the less represented family."""
    seats = []
    for tag in string.ascii_lowercase[:number(cfg)]:
        model = 'codex'
        if cfg['fable']:
            if tag == 'b':
                model = cfg['hero_second']
            elif seats.count('claude') < seats.count('codex'):
                model = 'claude'
        seats.append(lib.seat(model, author=True))
    return list(zip(string.ascii_lowercase, seats))


def judges(cfg):
    """Both orders in each family that can judge. With no Codex there is just one family."""
    return list(dict.fromkeys(lib.seat(m) for m in (['codex', 'claude'] if cfg['fable'] else ['codex'])))


def words(text, cfg):
    """Cut both versions of the team table and the lead's instructions before filling them."""
    n = on(cfg)
    text = lib.cut(lib.cut(text, 'VERSIONS', bool(n)), 'TWOVERSIONS', not n)
    if n and '@HARD_N@' in text:
        pairs = n * (n - 1) // 2
        text = text.replace('@R2_MIN@', str(cfg['r2_min']))
        text = text.replace('@HARD_N@', str(n)).replace('@HARD_PAIRS@', str(pairs))
        text = text.replace('@HARD_SEATS@', str((2 * pairs + 1) * len(judges(cfg))))
    return text


def plan(cfg, con, regs):
    """The first tagged target of a package names its shot and moment. The hero needs no tag."""
    n = number(cfg)
    if not n:
        return {}
    shots, hero = con['shots'], con.get('hero')
    regions = {r['id']: r for r in regs}
    marked, unknown = {}, []
    for shot in shots:
        for target in shot.get('targets', []):
            if not (target.get('risk') and target.get('part')):
                continue
            pid = target['part'].split('_')[0].upper()
            if pid in regions:
                marked.setdefault(pid, (shot, target))
            else:
                unknown.append(dict(shot=shot['id'], part=target['part']))
    if hero and hero not in marked:
        close = [s for s in shots if s['size'] == 'close']
        names = [s for s in shots if hero in s['must_see']]
        shot = next((s for s in close if s in names), (names[-1:] or close or shots[-1:])[0])
        marked[hero] = (shot, {})

    packages = {}
    for pid, (shot, t) in marked.items():
        frames = shot['frames']
        frame = sum(t.get('window', [1, frames])) // 2
        moving = t.get('moving', bool(regions[pid]['moving']))
        strip = evidence.strip_frames(frames, frame) if moving and frames > 1 else []
        packages[pid] = dict(shot=shot['id'], frame=frame, strip=strip, target=t, title=regions[pid]['title'])
    k = len(packages)
    pairs = k * n * (n - 1) // 2
    families = judges(cfg)
    cost = dict(authors=k*n, r2_min=cfg['r2_min'], trials_max=k*n, set_min=cfg['set_min'],
                pairs_max=pairs, controls_max=k*len(families), judges_max=(2*pairs+k)*len(families), judge_min=cfg['judge_min'])
    return dict(packages=packages, authors=dict(authors(cfg)), judges=families, cost=cost, unknown=unknown)


def brief(pid, package, n):
    t = package['target']
    text = lib.cut((lib.ROLES / 'VERSION.md').read_text(), 'STRIP', bool(package['strip']))
    return lib.fill(text, ID=pid, LID=pid.lower(), SID=package['shot'], FRAME=package['frame'], COUNT=n,
                    STRIP=', '.join(map(str, package['strip'])), SUBJECT=t.get('what') or t.get('part') or package['title'], CAND='@CAND@')


def failure(rec):
    """A failed attempt can still have a perfectly good module in its folder."""
    if rec.get('lost'):
        return rec.get('error') or 'task lost or never started before its deadline'
    if rec.get('rc') == 124:
        return 'task timed out'
    if rec.get('rc') != 0 or rec.get('is_error'):
        return 'task failed (rc %s)%s' % (rec.get('rc'), ': ' + str(rec['error'])[:300] if rec.get('error') else '')
    if rec.get('deadline') and rec.get('handed', rec['end']) > rec['deadline']:
        return 'version arrived after its deadline'


def start(ns, marked, r2, records, rows):
    """Launch the trials together, before waiting on any of them. Neighbours stay at round one."""
    trials = {}
    for nm, (pid, tag, model) in r2.items():
        if pid not in marked:
            continue
        rec, pkg = records[nm], marked[pid]
        row = rows.setdefault(pid, {})[tag] = dict(session=nm, model=model, rc=rec.get('rc'), usable=False)
        if rec.get('deadline'):
            row.update(deadline=rec['deadline'], end=rec['end'])
            if 'handed' in rec:
                row['handed'] = rec['handed']
        why = failure(rec)
        folder = ns['S'] / nm
        if not why and not evidence.admit(folder):
            why = 'no admitted session output'
        out = folder / 'work/out'
        lid = pid.lower()
        if not why and not lib.compiles(out / ('region_%s.py' % lid)):
            why = 'missing or invalid region_%s.py' % lid
        if why:
            row['why'] = why
            continue
        files = [(p, 'out/' + p.name) for p in ns['mods_of'](out, lid) if lib.compiles(p)]
        name = row['trial'] = 'r2set_%s_%s' % (lid, tag)
        opts = dict(version=(pkg['shot'], pkg['frame']), strips=bool(pkg['strip']))
        d = ns['set_task'](name, extra=files, **opts)
        trials[name] = (d, opts, pid, tag)
    return trials


def missing(rep, lk, accepted=()):
    """A package can fail to load even when the build completes with stand-ins."""
    needed = {pid for pid, status in lk['loaded'].items() if status == 'loaded'}
    return sorted(p for p in needed.union(accepted) if rep['loaded'].get(p) != 'loaded')


def inspect(ns, trials, rows, usable, lk):
    """Only complete trials of the same set, under the usual load and visibility guard."""
    results = lib.wait(list(trials))
    pics = {}
    for name, (d, opts, pid, tag) in trials.items():
        row = rows[pid][tag]
        why = failure(results[name])
        if why:
            row['why'] = 'trial ' + why
            continue
        rep = ns['set_report'](d, **opts)
        if not rep['rep']:
            row['why'] = 'trial gave no complete report or pictures'
            continue
        spoil = ns['SIM'].spoiled(rep['rep'])
        if spoil:
            row['why'] = spoil
            continue
        lost = missing(rep, lk)
        lost += [k for k in ('look', 'cams', 'finish') if (ns['SET'] / (k + '.py')).exists() and not (rep['rep'].get(k) or {}).get('ok')]
        if lost:
            row['why'] = 'failed to load in trial: ' + ', '.join(lost)
            continue
        ok, why, ev = usable(rep, pid)
        row.update(usable=ok, why=why, seen=ev, pieces=ns['pieces'](rep['views'], pid), pieces_before=lk['pieces'].get(pid))
        if not ok:
            continue
        note = ns['S'] / row['session'] / 'work/out/R2NOTES.md'
        if note.is_file():
            lib.copy_into(note, ns['RUN'] / 'reports' / ('%s_r2%s.md' % (pid, tag)))
        sid, frame = opts['version']
        folder = rep['out'] / 'views'
        if frame != rep['views'][sid]['frame']:
            folder = folder / 'at'
        crops = rep['at']['packages'][pid]['crops'][:2]
        row['boxes'] = [c['box'] for c in crops]
        if crops:
            paths = [folder / c['file'] for c in crops]
            if opts['strips']:
                paths.append(rep['out'] / 'strips' / (sid + '.jpg'))
            pics[pid, tag] = paths
    return pics


SCHEMA = 'real_schema.json'
QUESTIONS = ('more_real', 'finer_detail')


def ask(ns, pid, pkg, rows, pics, seats):
    """One bundle per side. Reverse the whole bundle. Include one real, blind control per family."""
    tags = sorted(t for t, row in rows.items() if row['usable'])
    holder = tags[0] if tags else None
    vote = dict(package=pid, **pkg, winner=holder, pairs=[], controls=[])
    if len(tags) < 2:
        vote.update(outcome='only_version' if tags else 'no_version', why='usable versions: %d' % len(tags))
        return vote
    shown = [t for t in tags if (pid, t) in pics]
    vote['without_crops'] = [t for t in tags if t not in shown]
    if len(shown) < 2 or holder not in shown:
        vote.update(outcome='no_comparison', why='no pair of crops against version ' + holder)
        return vote
    n = min(len(rows[t]['boxes']) for t in shown)
    vote['crops_per_side'] = n
    motion = ''
    if pkg['strip']:
        motion = ('After its crops each side has a strip of frames %s, left to right at 24 fps. Count the motion in more_real. '
                  'Watch for sliding contacts, jumps and changes of shape.' % ', '.join(map(str, pkg['strip'])))
    subject = pkg['title']
    if pkg['target'].get('what'):
        subject += ' (' + pkg['target']['what'] + ')'
    prompt = ns['jprompt']('VERSION.md', SUBJECT=subject, SID=pkg['shot'], FRAME=pkg['frame'],
                           CROPS='one crop' if n == 1 else 'two crops', MOTION=motion)
    models = judges(ns['CFG'])

    def bundle(tag, side):
        paths = pics[pid, tag]
        out = [(p, '%s_%d.png' % (side, i)) for i, p in enumerate(paths[:n], 1)]
        if motion:
            out.append((paths[-1], side + '_strip.jpg'))
        return out

    def send(key, index, model, a, b, flip=False):
        name = 'hj_%s_%s_%d' % (pid.lower(), key, index)
        pictures = bundle(b if flip else a, 'LEFT') + bundle(a if flip else b, 'RIGHT')
        # These controls must reach real judges. judge() would manufacture a tie for the identical pair
        # and add random report-only twins for some of the other seats. Both would spoil the experiment.
        lib._ask(name, prompt, pictures, SCHEMA, ns['CFG']['judge_min'], model)
        seats.append((name, prompt, pictures, SCHEMA, model))
        return dict(judge=name, model=model, flip=flip)

    for a, b in combinations(shown, 2):
        pair = dict(a=a, b=b, items=[])
        vote['pairs'].append(pair)
        if all(lib._same([left, right], SCHEMA) for left, right in zip(bundle(a, 'LEFT'), bundle(b, 'RIGHT'))):
            pair['outcome'] = 'identical'
            continue
        for m, model in enumerate(models):
            for side in (0, 1):
                pair['items'].append(send(a+b, 2*m+side, model, a, b, bool(side)))
    if any(p['items'] for p in vote['pairs']):
        for i, model in enumerate(models):
            vote['controls'].append(send('control', i, model, holder, holder))
    else:
        vote.update(outcome='identical', why='the compared pictures do not differ')
    return vote


def decide(vote, got):
    """Realism first, detail to break a tie. A missing order never turns a side preference into a win."""
    if 'outcome' in vote:
        return
    score = {}
    for p in vote['pairs']:
        a, b = p['a'], p['b']
        score.setdefault(a, 0)
        score.setdefault(b, 0)
        items = p['items']
        if not items:
            continue
        for item in items:
            item['answer'] = got.get(item['judge'])
        rows = []
        for i in range(0, len(items), 2):
            both = items[i:i+2]
            if all(x['answer'] for x in both):
                rows.extend(both)
        if not rows:
            p['outcome'] = 'no_ballot'
            continue
        p['votes'] = {q: lib.votes_for([(r['answer'][q], r['flip']) for r in rows]) for q in QUESTIONS}
        va, vb = (tuple(p['votes'][q][i] for q in QUESTIONS) for i in (0, 1))
        p.update(outcome='vote', winner=a if va > vb else b if va < vb else None)
        score[a] += (va > vb) - (va < vb)
        score[b] += (vb > va) - (vb < va)
    vote['score'] = score
    for item in vote['controls']:
        item['answer'] = got.get(item['judge'])
    if any(x['answer'] and any(x['answer'][q] != 'tie' for q in QUESTIONS) for x in vote['controls']):
        vote.update(outcome='noisy_control', why='a judge picked a side on identical pictures')
    elif not all(x['answer'] for x in vote['controls']):
        vote.update(outcome='missing_control', why='a control was not answered')
    elif any(p['outcome'] == 'no_ballot' for p in vote['pairs']):
        vote.update(outcome='no_ballot', why='a pair had no family with answers in both orders')
    else:
        win = max(score, key=score.get)              # tags in order, the first stays on equal scores
        vote.update(outcome='vote', winner=win, why='most wins less losses, in version order on a tie')


def choose(ns, marked, trials, res, usable, lk):
    rows = res['round2']
    pics = inspect(ns, trials, rows, usable, lk)
    seats, accepted = [], {}
    votes = res['versions'] = {p: ask(ns, p, pkg, rows[p], pics, seats) for p, pkg in marked.items()}
    got = lib.judged(seats, again=False) if seats else {}
    for pid, vote in votes.items():
        decide(vote, got)
        if vote['winner']:
            accepted[pid] = rows[pid][vote['winner']]['session']
        if pid == res['hero']['package']:
            res['hero'].update({k: vote[k] for k in ('winner', 'outcome', 'why')})
        lib.log('versions', pid, vote['winner'], vote['outcome'], vote['why'])
    return accepted
