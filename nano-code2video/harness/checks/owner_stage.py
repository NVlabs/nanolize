# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The election stays on record. Only verified edits to the owning packages can move the set on."""
import shutil
import tempfile
import time
from functools import partial
from pathlib import Path

import closure
import evidence
import lib
import owner
import owner_guard
import owner_review
import owner_views
import pilots
import qcact


STAGE = '4-owner'


def receipt(record):
    return lib.fingerprint({k: v for k, v in record.items() if k not in ('receipt', '_start', '_end')})


def once(path, depends, make):
    """Freeze the questions and completed rounds. Never publish from an edited partial stage."""
    key = lib.fingerprint(depends)
    if path.exists():
        record = lib.read_json(path) or {}
        if record.get('input') != key or record.get('receipt') != receipt(record):
            raise lib.QuestionChanged('changed owner decision or inputs: ' + path.name)
        return record['result']
    record = dict(input=key, result=make())
    lib.guard()
    lib.write_json(path, dict(record, receipt=receipt(record)))
    return record['result']


def dependency(lock):
    files = evidence.read(Path(lock['dir']).parents[1] / 'attachments.json')
    files.pop('out/PLANREVIEW.md', None)
    return lib.fingerprint(files)


def updated(r, e, trials, sid):
    """The comparison to the other candidate belongs to the earlier set."""
    info = next(t['locks'][sid] for t in reversed(trials) if t['kept'] and sid in t['locks'])
    c = dict(name=e['name'], valid=True, proof=e['proof'], checklist=info['checklist'], checklist_claude=info['checklist_claude'],
             **{k: e['check'].get(k) for k in ('rules_failed', 'timing', 'moving', 'visible')})
    return dict(r, candidates=[c], winner=e['name'], items=[])


NO_REPORT = 'no composition report by the deadline'


def composition(locks):
    """Say so when the assembled scene refused a trial lock (config compose). None without it."""
    fatal = ['%s (%s)' % (sid, ', '.join(row['compose']['fatal'])) for sid, row in sorted(locks.items())
             if (row.get('compose') or {}).get('fatal')]
    if fatal:
        return 'fatal composition findings in the trial lock of ' + ', '.join(fatal)
    late = [sid for sid, row in sorted(locks.items()) if row.get('why') == NO_REPORT]
    if late:
        return 'no composition report for the trial lock of %s by the deadline' % ', '.join(late)


class Owner:
    def __init__(self, ns):
        self.ns, self.run, self.cfg, self.set = ns, ns['RUN'], ns['CFG'], ns['SET']
        self.folder = self.run / 'owner'
        self.path = self.run / 'stage' / (STAGE + '.json')

    def require(self, ok, what):
        if not ok:
            raise self.ns['Refused'](what)

    def modules(self, sid):
        return self.ns['shot_modules'](self.sh['shots'][sid]['winner'], sid)

    def want(self, sid, folder=None):
        return owner.dependencies(self.ns['lock_files'](sid, self.modules(sid), folder=folder))

    def done(self, name):
        rec = qcact.wait_done(name, self.until)
        if not rec or not rec.get('end') or rec['end'] > self.until:
            lib.C.ENDS[0] += 1
            lib.C.ENDS[1] += 1
            return False
        pilots.checked_task(self.run, name)
        lib.wait([name])                            # already done, count it in the stage totals
        return True

    def ask(self, jobs):
        """Use the normal delivery and ballot checks. A late vote cannot change a verdict on replay."""
        sent, got = [], {}
        for job in jobs:
            name, prompt, pics, schema, model = job
            if time.time() >= self.until:
                if not (self.run / 'tasks' / (name + '.json')).exists():
                    continue
            else:
                # A restart between writing the journal and queueing the seat must queue it.
                try:
                    lib.judge(name, prompt, pics, schema, minutes=self.cfg['judge_min'], model=model,
                              advisory=True, submit_before=self.until)
                except (lib.NoHome, lib.StartBusy) as e:
                    lib.log('no seat for', name, str(e))
                    continue
            sent.append(job)
        for job in sent:
            if self.done(job[0]):
                got[job[0]] = lib.ballot(*job)
        return got

    def request(self, name, ids, todo, affected, trials, change):
        """Only the elected shot files go to the author. Nothing from another package comes back."""
        # A joint repair needs the union of the files handed to its locks.
        files = list(dict.fromkeys(f for sid in affected for f in self.ns['lock_files'](sid, self.modules(sid))))
        lines = ['# Shots to test together', ', '.join(affected)]
        for sid in affected:
            ck = Path(self.current[sid]['dir']) / 'check'
            files += [(ck / f, 'proof/%s/%s' % (sid, f)) for f in ('strip.png', 'mid_small.jpg')]
        for pid in ids:
            tag = self.sh.get('accepted', {}).get(pid, '').split('_')
            suffix = tag[-1] if len(tag) == 3 else ''
            for filename in (pid + '.md', '%s_r2%s.md' % (pid, suffix)):
                p = self.run / 'reports' / filename
                if p.is_file():
                    files.append((p, 'reports/' + filename))
            p = self.run / 'notes' / (pid + '.md')
            if p.is_file():
                files.append((p, 'reports/' + pid + '_critic.md'))
        for trial in trials:
            for old, info in trial['authors'].items():
                if set(info['packages']) & set(ids) and info.get('report'):
                    files.append((self.ns['S'] / old / 'work/out/OWNERNOTES.md', 'reports/' + old + '.md'))
        shown = {}
        for p in todo:
            key = lib.fingerprint(p['place'])
            if key not in shown:
                view = owner_views.picture(p['place'], self.original[p['shot']], self.folder / ('view%d.png' % p['n']))
                shown[key] = 'proof/finding%d%s' % (p['n'], view.suffix)
                files.append((view, shown[key]))
            lines += ['', '## ' + shown[key], owner.note(p, trials, change)]
        orders = self.folder / (name + '.md')
        orders.write_text('\n'.join(lines) + '\n')
        files.append((orders, 'ORDERS.md'))
        minutes = self.cfg['r2_min']
        ns = self.ns                                # written as the other modules write it: tests/more/ref_first.py reads this line
        text = ns['scene']() + ns['role']('OWNER.md', PACKAGES=', '.join(ids), MINUTES=minutes,
                                          MODULES=', '.join('region_%s.py' % pid.lower() for pid in ids))
        d = ns['session'](name, text, 'owner ' + ' '.join(ids), files=files)
        ns['prod'](name, d, minutes, plain=True, bounded=True, submit_before=self.until)

    def changed(self, name, ids):
        """An admitted author may replace or add only compiling modules with the requested stems."""
        def inspect(out):
            changes = {}
            for pid in ids:
                paths = self.ns['mods_of'](out, pid.lower())
                if not paths or any(p.is_symlink() or not lib.compiles(p) for p in paths):
                    return None
                original = {p.name for p in self.ns['mods_of'](self.set, pid.lower())}
                if not original <= {p.name for p in paths} or not (out / ('region_%s.py' % pid.lower())).is_file():
                    return None
                for p in paths:
                    old = self.set / p.name
                    if not old.is_file() or evidence.digest(old) != evidence.digest(p):
                        changes[p.name] = evidence.digest(p)
            return changes
        return evidence.admit(self.ns['S'] / name, inspect)

    def writers(self, rnd, trials, todo):
        authors, change = {}, owner_review.escalation(self.points, trials)
        for ids, group in owner.orders(todo, self.floor):
            name = 'owner%d_%s' % (rnd, '_'.join(ids))
            row = authors[name] = dict(packages=ids, orders=[p['id'] for p in group])
            shots = sorted(s for s in self.current if set(ids) - owner.outside(self.regions, s))
            bad = [owner_guard.refusal(self.current[s], self.current[s], []) for s in shots]
            if any(bad):
                row['why'] = next(x for x in bad if x)
                continue
            if time.time() >= self.until:
                if not (self.run / 'tasks' / (name + '.json')).exists():
                    row['why'] = 'out of time'
                continue
            try:
                self.request(name, ids, group, shots, trials, change)
            except (lib.NoHome, lib.StartBusy, ValueError) as e:
                row['why'] = str(e) or 'out of time'
        for name, row in authors.items():
            if 'why' in row:
                continue
            if not self.done(name):
                row['why'] = 'no publication by the deadline'
                continue
            edits = self.changed(name, row['packages'])
            report = self.ns['S'] / name / 'work/out/OWNERNOTES.md'
            if edits is None:
                row['why'] = 'no valid publication of the requested modules'
                continue
            if report.is_file() and not report.is_symlink():
                row['report'] = evidence.digest(report)
            if not edits:
                row['why'] = 'no module changed'
            else:
                row['edits'] = edits
        return authors

    def apply(self, authors, target):
        lib.guard()
        for name, row in authors.items():
            if row.get('edits'):
                self.require(self.changed(name, row['packages']) == row['edits'], 'changed package publication ' + name)
                for filename in row['edits']:
                    lib.copy_into(self.ns['S'] / name / 'work/out' / filename, target / filename)

    def relock(self, rnd, trial, folder):
        """One lock per changed projection, even when two edits affect it. Never replace an elected file."""
        locked = {}
        for sid, before in sorted(self.current.items()):
            dep = self.want(sid, folder)
            if dep == dependency(before):
                continue
            name = self.original[sid]['name'] + 'owner%d' % rnd
            row = trial['locks'][sid] = dict(name=name, dependency=dep)
            if time.time() >= self.until:
                # A completed lock from before a restart can still count.
                if not (self.run / 'tasks' / ('lock_' + name + '.json')).exists():
                    row['why'] = 'out of time'
                continue
            try:
                self.ns['lock'](name, sid, self.modules(sid), self.shots[sid]['size'], folder=folder, submit_before=self.until)
            except lib.StartBusy:
                row['why'] = 'out of time'
        edited = {p: name for name, a in trial['authors'].items() if a.get('edits') for p in a['packages']}
        made = []
        for sid, row in trial['locks'].items():
            if row.get('why') or not self.done('lock_' + row['name']):
                row['why'] = 'no lock by the deadline'
                continue
            inside = set(edited) - owner.outside(self.regions, sid)
            made.append((sid, row['name'], self.current[sid]['name'], {p: edited[p] for p in sorted(inside)}))
        # With compose a lock is no evidence without the measurement of its assembled scene. The trial is
        # measured against the lock it was built from, once its own task has ended, before locked() reads it.
        late = self.ns['COMPOSE'].trials(made, self.done, self.until)
        for sid, row in trial['locks'].items():
            if row.get('why'):
                continue
            if sid in late:
                row['why'] = NO_REPORT
                continue
            e = self.ns['locked'](row['name'], sid)
            if 'compose' in e:
                row['compose'] = e['compose']
            needed = set(edited) - owner.outside(self.regions, sid)
            why = owner_guard.refusal(self.current[sid], e, needed) or self.ns['fix_refusal'](self.current[sid], e)
            if why:
                row['why'] = why
                continue
            self.require(dependency(e) == row['dependency'], 'different inputs to the trial lock of ' + sid)
            row['proof'] = e['proof']
            locked[sid] = e
        return locked

    def trial(self, rnd, trials, todo, kept):
        authors = self.writers(rnd, trials, todo)
        t = dict(round=rnd, authors=authors, locks={}, checks={}, kept=False)
        writers = [a for a in authors.values() if a.get('edits')]
        if not writers:
            return dict(t, why='no edits')
        with tempfile.TemporaryDirectory(dir=self.folder) as tmp:
            folder = Path(tmp) / 'set'
            shutil.copytree(self.set, folder)
            self.apply(authors, folder)
            after = self.relock(rnd, t, folder)
        if not after or len(after) != len(t['locks']):
            return dict(t, why=composition(t['locks']) or 'a dependent shot did not lock cleanly')
        requested = {fid for a in writers for fid in a['orders']}
        check = [p for p in self.points if p['id'] in requested | kept and p['shot'] in after]
        # Check the full new shots at the same time. The shot fixer must not get stale preferences.
        fresh = [(name, text + '\nJudge this version on its own.\n', pics, schema, model)
                 for sid, e in after.items() for name, text, pics, schema, model in self.ns['check_seats'](self.shots[sid], e)]
        answers = {}
        def ask(jobs):
            answers.update(self.ask(jobs + fresh))
            return answers
        t['checks'] = owner_views.checks(self.folder, rnd, check, self.original, after, self.ns['jprompt'], ask)
        for sid, e in after.items():
            t['locks'][sid].update(checklist=answers.get('ck_' + e['name']), checklist_claude=answers.get('ckf_' + e['name']))
        cured = {fid for fid, x in t['checks'].items() if x['outcome'] == 'cured'}
        if any(x['outcome'] in ('worse', 'unverified') for x in t['checks'].values()):
            return dict(t, why='a fault worsened or could not be checked')
        if kept & t['checks'].keys() - cured:
            return dict(t, why='an earlier cure did not hold')
        if not all(set(a['orders']) & cured for a in writers):
            return dict(t, why='a changed package had no confirmed cure')
        return dict(t, kept=True, why='the locks held and each author cleared a finding')

    def close(self, locks):
        # The pilot's clock runs from the oldest look in the batch. A new lock needs its own batch.
        remaining = self.until - time.time()
        if remaining <= 0 or not locks:
            return
        cfg = dict(self.cfg, pilot_close_wait_min=min(self.cfg.get('pilot_close_wait_min', 10), remaining / 60))
        batch = [(self.shots[sid], e['dir']) for sid, e in locks.items()]
        self.ns['aside'](pilots.close_look, self.run, batch, self.regions, cfg, log=lib.log,
                         task=partial(self.ns['code_task'], submit_before=self.until),
                         ask=partial(lib.judge, advisory=True, submit_before=self.until),
                         sleep=lambda n: time.sleep(min(n, max(0, self.until - time.time()))))

    def collect(self):
        self.close(self.original)
        return owner_review.collect(self.ns, self.sh, self.original, self.regions)

    def fresh(self, trials, con):
        """New findings on the last lock get an owner but can never start another package session."""
        todo = []
        for sid, e in self.current.items():
            if e['name'] == self.original[sid]['name']:
                continue
            r = updated(self.sh['shots'][sid], e, trials, sid)
            for key, text, fields in owner_review.findings(self.ns, r, e):
                todo.append(closure.add(self.run, 'relock', sid, key, text, version=e['name'], **fields))
        return owner_review.route(self.ns, self.current, self.regions, con, todo, self.ask, prefix='ownerlate_')

    def record(self, trials, kept, late):
        change = owner_review.escalation(self.points + late, trials)
        shot_notes, handoff = {}, {}
        for p in self.points + late:
            fid, sid, who = p['id'], p['shot'], p['owner']
            checks = [dict(t['checks'][fid], round=t['round'], kept=t['kept']) for t in trials if fid in t['checks']]
            orders = [(name, a) for t in trials for name, a in t['authors'].items() if fid in a['orders']]
            state, why = 'left', p.get('blocked')
            if fid in kept:
                state, why = 'repair', 'confirmed on ' + self.current[sid]['name']
            elif not why and who == 'shot' and self.cfg['fix_min'] > 0:
                state, why = 'note', 'in the review for the shot author'
                shot_notes.setdefault(sid, []).append(owner.note(p, trials, change))
            elif not why:
                if not owner.packages(p):
                    why = {'simulation': 'the chosen simulation and its bindings are fixed since stage 2',
                           'shared': 'a common module or a pass over the set needs its own author',
                           'plan': 'the lead must resolve the contract before another build',
                           'shot': 'shot fixes are off'}[who]
                elif fid.startswith('relock:'):
                    why = 'a new finding on the last lock cannot start another round'
                elif owner.LEVELS.index(p['severity']) < owner.LEVELS.index(self.floor):
                    why = 'below the severity floor ' + self.floor
                elif time.time() >= self.until:
                    why = 'the owner clock expired'
                elif checks and checks[-1]['outcome'] != 'cured':
                    why = checks[-1]['reason']
                elif orders:
                    why = orders[-1][1].get('why') or trials[-1]['why']
                else:
                    why = 'no repair round available'
            fields = dict(owner=who, provisional=False, owner_reason=p['why'], owner_checks=checks,
                          owner_orders=[n for n, _ in orders], owner_result='cured' if fid in kept else
                          checks[-1]['outcome'] if checks and checks[-1]['outcome'] != 'cured' else 'unverified')
            for key in ('severity', 'element', 'question', 'seats'):
                if key in p:
                    fields[key] = p[key]
            if p.get('place'):
                fields['owner_view'] = p['place']
            if fid in change:
                fields['method_note'] = change[fid]
            if who in ('simulation', 'shared', 'plan'):
                handoff.setdefault(who, []).append(owner.note(p, trials, change) + '\n' + p['why'] + '\nLeft because ' + why + '.')
            # A later report with the same id on another lock must stay open for its own review.
            closure._settle(self.run, fid, state, 'owner', why, dict(versions={fid: p['version']}), **fields)
        for who, rows in handoff.items():
            (self.folder / (who + '.md')).write_text('# For the %s owner\n\n%s\n' % (who, '\n\n'.join(rows)))
        return shot_notes

    def stage(self):
        ns = self.ns
        ns['reset_set'](STAGE)
        ns['SIM'].hold(STAGE)
        self.regions = evidence.read(self.set / 'regions.json')
        con = evidence.read(ns['HAND'] / 'contracts.json')
        self.shots = {s['id']: s for s in con['shots']}
        self.original = {sid: ns['locked'](row['winner'], sid) for sid, row in self.sh['shots'].items() if row['winner']}
        self.current = dict(self.original)
        for sid, e in self.original.items():
            candidates = self.sh['shots'][sid]['candidates']
            self.require(e['valid'] and self.want(sid) == dependency(e) and
                         any(c['name'] == e['name'] and c['valid'] and c['proof'] == e['proof'] for c in candidates),
                         'lost elected evidence or changed set for ' + sid)
        self.floor = self.cfg.get('owner_floor', 'major')
        clocks = [evidence.read(self.run / 'tasks' / ('lock_' + e['name'] + '.json'))['minutes'] for e in self.original.values()]
        start = lib.read_stamp(self.path.with_name('.4-owner.start'))
        self.until = start + 60 * owner.minutes(self.cfg, clocks)
        seed = dict(until=self.until, rounds=self.cfg['owner_rounds'], floor=self.floor,
                    elections={s: row['receipt'] for s, row in self.sh['shots'].items()})
        items = once(self.folder / 'input.json', seed, self.collect)
        self.points = once(self.folder / 'routes.json', items, lambda: owner_review.route(
            ns, self.original, self.regions, con, items, self.ask))
        # Make ownership visible in the live ledger before any author starts.
        with closure.ledger(self.run) as d:
            by_id = {p['id']: p for p in self.points}
            for it in d['items']:
                p = by_id.get(it['id'])
                if p and it['state'] == 'open' and it.get('version') == p['version']:
                    it.update(owner=p['owner'], provisional=False, owner_reason=p['why'])
        trials, kept = [], set()
        for rnd in range(1, self.cfg['owner_rounds'] + 1):
            todo = [p for p in self.points if p['id'] not in kept]
            if not any(owner.orders(todo, self.floor)):
                break
            path = self.folder / ('round%d.json' % rnd)
            t = once(path, [self.points, trials], lambda: self.trial(rnd, trials, todo, kept))
            trials.append(t)
            lib.log(STAGE, 'round', rnd, list(t['authors']), 'locks', sorted(t['locks']), t['why'])
            if t['kept']:
                self.apply(t['authors'], self.set)
                kept.update(fid for fid, x in t['checks'].items() if x['outcome'] == 'cured')
                for sid, row in t['locks'].items():
                    self.current[sid] = self.verify(sid, row)
            if not t['checks'] or any(c['outcome'] == 'unverified' for c in t['checks'].values()):
                break
        self.close({s: e for s, e in self.current.items() if e['name'] != self.original[s]['name']})
        late = once(self.folder / 'last.json', trials, lambda: self.fresh(trials, con))
        notes = self.record(trials, kept, late)
        shots = {}
        for sid, e in self.current.items():
            original = e['name'] == self.original[sid]['name']
            current = [p for p in (self.points if original else late) if p['shot'] == sid]
            reviewed = [p for p in current if p['id'].startswith(('election:', 'relock:'))]
            others = [p['owner'] + ' — ' + p['text'] for p in reviewed if p['owner'] != 'shot' and not p.get('blocked')]
            # Close and photographic reviews have separate paths to the shot author. Don't send the same
            # work twice when another owner took every finding. A fresh lock gets its own close look.
            external = []
            for source in ('close', 'real'):
                points = [p for p in current if p['id'].startswith(source + ':')]
                if points and all(p['owner'] != 'shot' and not p.get('blocked') for p in points):
                    external.append(source)
            shots[sid] = dict(name=e['name'], proof=e['proof'], election=self.sh['shots'][sid]['receipt'],
                              dependency=dependency(e), notes=notes.get(sid, []), external=external,
                              elsewhere=others, all_elsewhere=bool(others) and len(others) == len(reviewed))
        out = dict(shots=shots, trials=trials, until=self.until, floor=self.floor, rounds=self.cfg['owner_rounds'])
        return dict(out, receipt=receipt(out))

    def verify(self, sid, row):
        e = self.ns['locked'](row['name'], sid)
        self.require(e['valid'] and e['proof'] == row['proof'] and dependency(e) == row['dependency'] == self.want(sid),
                     'changed lock or package inputs for ' + sid)
        return e

    def after(self, sh):
        """A separate record names the input to stage 5. Leave the original election untouched."""
        self.sh = sh
        if not owner.on(self.cfg):
            self.require(not self.path.exists() and not self.path.with_name('.4-owner.start').exists(),
                         'the scene has an owner stage but owner_rounds is off')
            return sh
        self.require(self.path.exists() or not (self.run / 'stage/5-fix.json').exists(),
                     'owner work needs the election before shot fixes')
        for sid, row in sh['shots'].items():
            self.require(row.get('receipt') == receipt(row), 'changed election for ' + sid)
        result = self.ns['stage'](STAGE, self.stage)
        self.require(result and result.get('receipt') == receipt(result), 'changed owner record')
        self.result = result
        shots = dict(sh['shots'])
        for sid, row in result['shots'].items():
            r = shots[sid]
            name = row['name']
            self.require(row['election'] == r['receipt'] and owner.source(name, sid) == r['winner'], 'changed election for ' + sid)
            e = self.verify(sid, row)
            if name != r['winner']:
                shots[sid] = updated(r, e, result['trials'], sid)
        return dict(sh, shots=shots, owner=result['receipt'], _end=result['_end'])

    def covered(self, sid, source):
        return owner.on(self.cfg) and source in self.result['shots'][sid]['external']

    def review(self, sid, text, found):
        if owner.on(self.cfg):
            row = self.result['shots'][sid]
            if row['elsewhere']:
                text += ('\n## Findings assigned elsewhere\n\nLeave these to their owners. Do not hide them or rebuild them in the shot.\n\n'
                         + '\n'.join(row['elsewhere']) + '\n')
                if row['all_elsewhere']:
                    found = False
            if row['notes']:
                return text + '\n## Findings for the shot author\n\n' + '\n\n'.join(row['notes']) + '\n', True
        return text, found

    def baseline(self, sid, f, r, elected):
        if not owner.on(self.cfg):
            return elected
        row = self.result['shots'][sid]
        self.require(f.get('owner') == self.result['receipt'] and row['election'] == r['receipt']
                     and owner.source(row['name'], sid) == r['winner'], 'lost owner decision for ' + sid)
        return self.verify(sid, row)

    def final(self, sid, lock):
        """A successful downstream fix must be based on the same promoted set."""
        if owner.on(self.cfg):
            modules = self.ns['shot_modules'](lock['name'], sid)
            self.require(dependency(lock) == owner.dependencies(self.ns['lock_files'](sid, modules)),
                         'changed package inputs to the final fix of ' + sid)
