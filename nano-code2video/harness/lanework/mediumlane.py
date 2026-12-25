# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run's media. A lead declares a shot in metres. CPU tasks solve it, a seat sees the coarse motion,
and only a passing full bake goes to the builders. A refused medium first goes to a small author session
that may change its solver inputs. The journal reuses a solve after a scheduler restart.
The contract pins the cache read-only in a session and by the farm. Nothing here needs Blender or numpy.
"""
import json
import math
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

import evidence
import lib

CMD = ('cd ~/work && blender -b --factory-startup --disable-autoexec -t 8 --python-exit-code 1 '
       '-P ~/kit/medium/bake.py -- request.json > out/bake.log 2>&1')
FIXED = ('shot', 'part', 'what', 'window', 'expect')      # with the regime: what the plan relies on, not a repair's to change
TAIL = """# Load the kit before the shot is set up. A package may have a helper called medium.py too.
sys.path.insert(0, os.path.expanduser('~/kit'))
from medium import play as _play
sys.path.pop(0)
setup_shot = _play.around(setup_shot, HERE)

main()
"""


@contextmanager
def build(src, cfg):
    """Leave the kit script of a run that didn't ask alone. Keep main() last for simlane."""
    if not cfg.get('medium'):
        yield src
        return
    text = Path(src).read_text()
    save = 'bpy.ops.wm.save_as_mainfile(filepath=p, compress=True)'
    if not text.endswith('\n\nmain()\n') or text.count(save) != 1:
        raise ValueError('kit/build.py cannot be used with medium')
    # The one absolute sandbox path is good in every task. A path relative to a lock breaks in a finish.
    text = text.replace(save, save[:-1] + ', relative_remap=False)')
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / 'build.py'
        p.write_text(text[:-len('main()\n')] + TAIL)
        yield p


def accepted(run, items):
    """The contract still names precisely the bakes that passed at hand-over, even on a restart."""
    from kit import medium
    receipt = lib.read_json(run / 'adopt/record.json', {}) or {}
    if receipt:
        stamp = receipt.get('medium')
    else:
        lead = lib.read_json(run / 'stage/1-lead.json') or lib.read_json(run / 'stage/1-solo.json') or {}
        stamp = ((lead.get('note') or {}).get('medium') or {}).get('contract')
    medium.require(stamp == lib.fingerprint(items), 'medium contract changed since hand-over')
    seen = set()
    for e in items:
        pin = e['pin']
        if pin not in seen:
            medium.verify(run / 'medium' / pin, pin, e['spec'])
            seen.add(pin)


def adopt(src, run, cfg, con, files, copy):
    """A continued run owns its cache, even if the old run is taken away."""
    if 'medium' in con and not cfg.get('medium'):
        raise ValueError('the delivered scene uses medium, keep medium enabled')
    if not cfg.get('medium'):
        return {}
    from kit import medium
    if 'medium' in con:
        accepted(src, con['medium'])
    for e in con.setdefault('medium', []):
        for name in ['manifest.json'] + medium.files(e['spec']):
            rel = 'medium/%s/%s' % (e['pin'], name)
            if rel not in files:
                files[rel] = copy(src / rel, run / rel)
    return dict(medium=lib.fingerprint(con['medium']))


class Medium:
    def __init__(self, ns):
        self.ns, self.cfg = ns, ns['CFG']
        self.run = ns['RUN']
        self.store = self.run / 'medium'

    def startup(self):
        if type(self.cfg.get('medium', False)) is not bool:
            raise ValueError('medium must be true or false')
        if not self.cfg.get('medium') and self.store.exists():
            if 'medium' in (lib.read_json(self.ns['HAND'] / 'contracts.json') or {}):
                raise ValueError('medium was switched off after hand-over')
        if self.cfg.get('medium'):
            m = self.cfg.get('medium_bake_min', 30)
            if type(m) not in (float, int) or not math.isfinite(m) or m <= 0:
                raise ValueError('medium_bake_min must be positive')
            if not (self.ns['KITX'] / 'medium/bake.py').is_file():
                raise ValueError('this kit has no medium solver')
            n = self.cfg.get('medium_repairs', 2)
            if type(n) is not int or n < 0:
                raise ValueError('medium_repairs must be a whole number, 0 or more')

    def mount(self, kw):
        if self.cfg.get('medium'):
            self.store.mkdir(exist_ok=True)
            kw['ro'] = list(kw.get('ro') or []) + ['%s:medium' % self.store]
        return kw

    def solve(self, items, trial):
        """Ask once per distinct request. The final field is independent of the part name and appearance."""
        from kit import medium
        jobs, names = {}, []
        for e in items:
            req = dict(spec=e['spec'])
            if trial:
                req = dict(spec=medium.coarse(e['spec']),
                           preview={k: e[k] for k in ('window', 'color', 'density', 'emission') if k in e})
            name = ('medium_try_' if trial else 'medium_bake_') + lib.fingerprint(req)[:20]
            names.append(name)
            if name in jobs:
                continue
            path = self.run / 'bakes' / (name + '.json')
            lib.write_json(path, req)
            d = self.ns['code_task'](name, [(path, 'request.json')], CMD, ngpu=0, excl=True,
                                     minutes=self.cfg.get('medium_bake_min', 30))
            jobs[name] = d, req
        self.ns['wait'](list(jobs))
        results = {}
        for name, (d, req) in jobs.items():
            def inspect(out):
                folder = out / 'check'
                pin = evidence.digest(folder / 'manifest.json')
                doc = medium.verify(folder, pin, req['spec'])
                solver = 'grains.py' if req['spec']['regime'] == 'grains' else 'flow.py'
                medium.require(doc['solver_sha256'] == evidence.digest(self.ns['KITX'] / 'medium' / solver),
                               'bake used another solver')
                if trial:
                    pic = folder / 'strip.png'
                    evidence.picture(pic, doc['strip']['size'])
                    medium.require(evidence.digest(pic) == doc['strip']['sha256'], 'different motion strip')
                return folder, pin, doc
            found = evidence.admit(d, inspect)
            if not found:
                raise self.ns['Refused']('medium bake failed or evidence changed in %s, see out/bake.log' % name)
            folder, pin, doc = found
            info = {k: doc[k] for k in ('seconds', 'bytes', 'measured', 'solver_sha256', 'blender')}
            results[name] = folder, dict(info, task=name, pin=pin)
            if trial:
                results[name][1]['strip'] = doc['strip']
            elif not (self.store / pin).exists():
                # Publish a complete entry in one rename. No links back into a task's writable work folder.
                with tempfile.TemporaryDirectory(dir=self.store) as tmp:
                    for n in ['manifest.json'] + medium.files(req['spec']):
                        shutil.copyfile(folder / n, Path(tmp) / n)
                    medium.verify(tmp, pin, req['spec'])
                    Path(tmp).rename(self.store / pin)
            else:
                medium.verify(self.store / pin, pin, req['spec'])
        return [results[name] for name in names]

    def review(self, items, rows):
        from kit import medium
        seats = self.seats = {}
        for e, row, (folder, info) in zip(items, rows, self.solve(items, True)):
            fault = medium.mismatch(info['measured'], e['expect'])
            prompt = (lib.JUDGE / 'MEDIUM.md').read_text() + '\n' + json.dumps(
                dict(request=e, frames=info['strip']['frames'], coarse=info['measured'], outside=fault),
                ensure_ascii=False, indent=1)
            name = 'medium_seat_' + lib.fingerprint([prompt, info['strip']['sha256']])[:20]
            row.update(trial=info, seat=name)
            if name not in seats:
                seats[name] = (name, prompt, [(folder / 'strip.png', 'FLOW.png')], 'medium_schema.json', 'codex')
                self.ns['judge'](*seats[name][:4], minutes=self.cfg['judge_min'])
        answers = lib.judged(list(seats.values()), minutes=self.cfg['judge_min'])
        faults = []
        for row in rows:
            a = answers[row['seat']]
            row['answer'] = a
            if a is None:
                raise self.ns['Refused']('no decision on the coarse motion in ' + row['seat'])
            if a['bake'] != 'accept':
                faults.append('%s %s, %s. Coarse measurements %s' % (row['shot'], row['part'], a['reason'], row['trial']['measured']))
        return faults

    def repair(self, n, path, shots, ids, declared, items, rows):
        """One author session per refused medium, side by side. A valid hand-in replaces the declared entry.
        The session is named by its whole question: a replay of the hand-over finds it, another plan asks anew."""
        from kit import medium
        ns, asked = self.ns, {}
        # The plan as this hand-over took it. The scene text of a planner does not read the files of an earlier hand-over.
        plan = [(ns['HAND'] / 'base.py', 'plan/base.py'), (ns['HAND'] / 'regions.json', 'plan/regions.json'),
                (path, 'plan/contracts.json')]
        head, task = ns['scene'](planning=True), (lib.ROLES / 'MEDIUM_FIX.md').read_text()
        for i, row in enumerate(rows):
            if row['answer']['bake'] == 'accept':
                continue
            e, raw, past = items[i], declared[i], row.setdefault('repairs', [])
            given = self.run / 'bakes' / ('medium_entry_%s.json' % lib.fingerprint(raw)[:20])
            lib.write_json(given, raw)
            text = head + lib.fill(task, PART=e['part'], SHOT=e['shot'], ROUND=n, ROUNDS=self.cfg.get('medium_repairs', 2),
                                   MINUTES=self.cfg['lead_min'], BAKE_MIN=self.cfg.get('medium_bake_min', 30))
            text += '\n' + json.dumps(dict(
                entry=raw, reason=row['answer']['reason'], frames=row['trial']['strip']['frames'],
                coarse=row['trial']['measured'], expect=e['expect'],
                earlier=[dict({k: r[k] for k in ('entry', 'not_taken') if k in r}, reason=r['answer']['reason']) for r in past]),
                ensure_ascii=False, indent=1)
            role = 'mediumfix %s %s' % (e['shot'], e['part'])
            files = self.seats[row['seat']][2] + [(given, 'out/medium.json')] + plan
            name = 'medium_fix_' + lib.question(text, role, files)[0][:20]
            d = ns['session'](name, text, role, files=files, warm=False)
            ns['prod'](name, d, self.cfg['lead_min'], ngpu=0, plain=True, bounded=True)
            past.append(dict(round=n, session=name, entry=raw, **{k: row[k] for k in ('trial', 'seat', 'answer')}))
            asked[name] = i, d
        lib.log('medium: repair round', n, 'for', [rows[i]['part'] for i, _ in asked.values()])
        ns['wait'](list(asked))
        for i, d in asked.values():
            e, s = items[i], shots[items[i]['shot']]
            try:
                out = evidence.admit(d, lambda out: out)
                medium.require(out, 'the repair session failed')
                raw = json.loads((out / 'medium.json').read_text())
                new = medium.entry(raw, s, ns['handle_of'](s), ids)
                medium.require(all(new[k] == e[k] for k in FIXED) and new['spec']['regime'] == e['spec']['regime'],
                               'a repair cannot change regime, ' + ', '.join(FIXED))
                medium.require(new != e, 'the entry came back unchanged')
            except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as err:
                rows[i]['repairs'][-1]['not_taken'] = str(err)
                continue
            items[i], declared[i] = new, raw
        return any('not_taken' not in rows[i]['repairs'][-1] for i, _ in asked.values())

    def prepare(self, path, con, regions, note):
        """At hand-over, after shot lengths are known. Give actionable feedback to the second lead."""
        if not self.cfg.get('medium'):
            return
        from kit import medium
        shots = {s['id']: s for s in con['shots']}
        items = con['medium'] = []
        ids = {r['id'] for r in regions}
        try:
            declared = lib.read_json(path).get('medium', [])
            medium.require(isinstance(declared, list), 'medium must be a list')
            for x in declared:
                s = shots.get(x.get('shot')) if isinstance(x, dict) else None
                e = medium.entry(x, s, self.ns['handle_of'](s) if s else 0, ids)
                for other in items:
                    if other['shot'] == e['shot']:
                        a, b = e['part'].lower(), other['part'].lower()
                        medium.require(not (a.startswith(b) or b.startswith(a)), 'overlapping medium names in ' + e['shot'])
                items.append(e)
                target = dict(part=e['part'], risk='medium', window=e['window'], what=e['what'])
                if e['spec']['regime'] == 'gas':
                    target['mode'] = 'volume'
                s.setdefault('targets', []).append(target)
        except (ValueError, TypeError, KeyError, ArithmeticError) as err:
            return str(err)
        rows = [dict(shot=e['shot'], part=e['part']) for e in items]
        note['medium'] = dict(bakes=rows)
        if items:
            faults, n = self.review(items, rows), 0
            # A refused medium is a fault of a few solver inputs. Repair those before a whole plan is thrown away.
            while faults and n < self.cfg.get('medium_repairs', 2):
                n += 1
                if not self.repair(n, path, shots, ids, declared, items, rows):
                    break
                faults = self.review(items, rows)
            if faults:
                return 'coarse motion refused%s. ' % (' after %d repair round%s' % (n, 's'[n < 2:]) if n else '') + ' '.join(faults)
            for e, row, (_, info) in zip(items, rows, self.solve(items, False)):
                e['pin'] = info['pin']
                row['final'] = info
                row['outside'] = medium.mismatch(info['measured'], e['expect'])
                faults += [e['part'] + ' ' + why for why in row['outside']]
            if faults:
                return 'full bake outside declaration. ' + ' '.join(faults)
        note['medium']['contract'] = lib.fingerprint(items)

    def eligible(self, e, sid):
        if not self.cfg.get('medium') or not e['valid']:
            return
        from kit import medium
        items = lib.read_json(self.ns['HAND'] / 'contracts.json')['medium']
        got = lib.read_json(Path(e['dir']) / 'contracts.json', {}) or {}
        if got.get('medium') != items or e['check'].get('medium') != medium.pins(items, sid):
            e.update(valid=False, why='different or missing medium at lock')

    def gate(self, shots, fx):
        if not self.cfg.get('medium'):
            return
        from kit import medium
        try:
            items = lib.read_json(self.ns['HAND'] / 'contracts.json')['medium']
            accepted(self.run, items)
            medium.require(lib.read_json(self.ns['SET'] / 'contracts.json')['medium'] == items, 'set has different bakes')
            for s in shots:
                sid, h = s['id'], self.ns['handle_of'](s)
                f = fx['shots'].get(sid) or {}
                if not f.get('dir') or f.get('adopted'):
                    continue
                for e in items:
                    if e['shot'] == sid:
                        medium.require(e['spec']['first'] <= 1 - h and e['spec']['last'] >= s['frames'] + h,
                                       'bake does not cover the shot and its handles for ' + sid)
                pins = medium.pins(items, sid)
                lock = Path(f['dir'])
                medium.require(lib.read_json(lock / 'contracts.json')['medium'] == items and
                               lib.read_json(lock / 'check/check.json')['medium'] == pins, 'different medium at lock ' + sid)
                if f.get('look'):
                    medium.require(lib.read_json(str(f['blend']) + '.json')['medium'] == pins, 'different medium at finish ' + sid)
        except (OSError, ValueError, TypeError, KeyError) as err:
            raise self.ns['Refused']('medium at farm entry. %s' % err) from err
