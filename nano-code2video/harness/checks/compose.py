# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Optional composition checks for one scene. The scheduler owns the contract, lineage and ledger.
Blender measures geometry in kit/compose_scan.py. No scene code is executed in this process.
"""
import json
import math
import re
from pathlib import Path

import compose_report as report
import closure
import evidence
import kits
import lib

BLENDER = 'cd ~/work && OPENBLAS_NUM_THREADS=1 blender -b --factory-startup --disable-autoexec -t 8 --python-exit-code 1'

ROLES = {'LEAD', 'SOLO', 'TAKESOLO', 'BUILDER', 'LIGHT', 'DP', 'INTEG', 'R2', 'SURFACE', 'MOTION', 'SHOT', 'FIX', 'SIM', 'SOUND', 'SOUND_FOLLOW', 'REVISE',
         'OWNER'}                                   # the author of a package after the election (owner_stage.py) keeps the relations as round 2 does
PLANNERS = {'LEAD', 'SOLO', 'TAKESOLO'}
LAYERS = {'integration', 'look', 'cams', 'motion', 'surface', 'shot', 'fix', 'finish'}


def words(x):
    return isinstance(x, str) and x.strip()


def window(r, raw, shot):
    if 'event' in r:
        if not words(r['event']) or 'window' in r:
            raise ValueError('give either a named event or a window')
        matches = [e['frame'] for s in raw['shots'] if s.get('id') == shot['id']
                   for e in s.get('events', []) if e.get('what') == r['event']]
        if len(matches) != 1:
            raise ValueError('name one event in the shot by its exact "what"')
        r['window'] = matches * 2
        del r['event']
    f = r.get('window')
    if not (isinstance(f, list) and len(f) == 2 and all(type(x) is int for x in f)
            and 1 <= f[0] <= f[1] <= shot['frames']):
        raise ValueError('give [first, last] within frames 1..%d of %s' % (shot['frames'], shot['id']))


def contract(raw, con, regions):
    """Resolve events against the lead's shot and validate against the lengths the scheduler will actually use."""
    block = raw.get('compose', {})
    if not isinstance(block, dict) or set(block) - {'relations', 'fatal', 'layout'}:
        raise ValueError('compose takes relations, fatal and layout')
    for key in block:
        if not isinstance(block[key], list):
            raise ValueError('compose.%s must be a list' % key)
    if not all(words(k) and re.fullmatch(r'[a-z][a-z0-9_]*', k) for k in block.get('fatal', [])):
        raise ValueError('compose.fatal needs warning kinds (lower case, digits and underscores)')
    seen = set()
    by_id = {s['id']: s for s in con['shots']}
    owners = {p['id'] for p in regions} | LAYERS | {'base'}
    for i, r in enumerate(block.get('relations', [])):
        try:
            for k in ('id', 'a', 'b', 'source', 'shot'):
                if not words(r.get(k)):
                    raise ValueError('needs ' + k)
            if r['id'] in seen:
                raise ValueError('duplicate id')
            seen.add(r['id'])
            if r['shot'] not in by_id or r['a'] == r['b']:
                raise ValueError('name one kept shot and two different parts')
            window(r, raw, by_id[r['shot']])
            movers = r['move_by']
            if not (isinstance(movers, list) and len(movers) == 2 and
                    all(isinstance(v, list) and all(m in owners for m in v) for v in movers)):
                raise ValueError('move_by needs two lists of package or layer names')
            if r['kind'] not in ('clear', 'touch', 'slide'):
                raise ValueError('kind must be clear, touch or slide')
            limits = ['gap_mm']
            if r['kind'] != 'clear':
                limits.append('depth_mm')
            if r['kind'] == 'slide':
                if r['window'][0] == r['window'][1]:
                    raise ValueError('slide needs at least two frames to measure travel')
                limits.append('slide_mm')
                v = r.get('vertices')
                if not (isinstance(v, list) and len(v) == 2 and all(type(x) is int and x >= 0 for x in v)):
                    raise ValueError('slide needs two fixed vertex indices')
            extra = set(r) - {'id', 'a', 'b', 'kind', 'source', 'shot', 'window', 'event', 'move_by'} - set(limits)
            if r['kind'] == 'slide':
                extra.discard('vertices')
            if extra:
                raise ValueError('unknown fields %s' % sorted(extra))
            for k in limits:
                x = r.get(k)
                if type(x) not in (int, float) or not math.isfinite(x) or x < 0:
                    raise ValueError('%s must be a nonnegative number in millimetres' % k)
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError) as e:
            raise ValueError('compose.relations[%d] is invalid (%s)' % (i, e)) from e
    return block


class Scene:
    def __init__(self, ns):
        self.ns = ns
        self.cfg, self.run = ns['CFG'], ns['RUN']
        self.on = self.cfg.get('compose', False)
        self.root = self.run / 'compose'

    def startup(self):
        if type(self.on) is not bool:
            raise ValueError('compose must be true or false')
        if self.on:
            kit = self.ns['KITX']
            if not all((kit / f).is_file() for f in ('compose_warn.py', 'compose_geometry.py', 'compose_scan.py',
                                                      'compose_feasible.py', 'cards/compose.md')):
                raise ValueError('compose needs the composition checks and card of the kit')

    def plan(self, path, con, regions, note):
        if not self.on:
            return
        from kit import compose_feasible
        try:
            block = contract(json.loads(Path(path).read_text()), con, regions)
        except ValueError as e:
            return dict(compose=str(e))
        bad = compose_feasible.check(block, regions, note, operator_enabled=kits._set(self.cfg.get('operator_kit')), kit=self.ns['KITX'])
        if bad:
            return dict(layout=bad)
        con['compose'] = block

    def note(self, name):
        role = Path(name).stem
        solo = self.on and self.cfg['mode'] == 'solo' and name == self.cfg.get('solo_role')
        if not self.on or role not in ROLES and not solo:
            return ''
        text = '\n\n## Assembled scene\n\nRead `~/kit/cards/compose.md`. '
        if role in PLANNERS or solo:
            text += ('Write the `compose` block of `contracts.json`. Name the actual parts that must meet, slide or stay clear, '
                     'and the source of each limit. Try the layout before handing it over. Move what makes the action impossible '
                     'or mark the affected package high risk with a reason.\n')
        else:
            text += ('Keep the named parts and the action in `contracts.json`. Do not hide a clash, clip the motion, '
                     'switch off a check or loosen a limit to pass.\n')
        return text + ('Report every unresolved conflict, omission and check you could not make in `out/LIMITS.md`, '
                       'one line each, e.g. `LIMIT dropped S1 3-5 the latch could not turn`. '
                       'Use * for all shots or the whole shot. In build code call `compose_warn.warn` at the failure. '
                       'These go to the findings ledger. Kinds the contract names as fatal block the lock.\n')

    def path(self, tag, sid):
        area = 'sets' if tag in ('integration', 'look', 'cams') else 'shots'
        return self.root / area / tag / (sid + '.json')

    def truncates(self, sid, frames):
        con = evidence.read(self.ns['HAND'] / 'contracts.json')
        for rule in con['compose'].get('relations', []):
            if rule['shot'] == sid and rule['window'][1] > frames:
                return 'would remove part of the window for relation ' + rule['id']

    def sessions(self):
        """Only completed sessions can leave a report. A losing author's warning is recorded under its own name."""
        if not self.on:
            return
        shots = {s['id']: s['frames'] for s in lib.read_json(self.ns['HAND'] / 'contracts.json')['shots']}
        for path in sorted(self.ns['S'].glob('*/work/out/LIMITS.md')):
            d = path.parents[2]
            what = (d / 'inputs/ROLE').read_text().split() if (d / 'inputs/ROLE').is_file() else []
            if not what:
                continue
            area = 'sets' if what[0] in ('lead', 'builder', 'lighting', 'integrator', 'sim', 'camera') or d.name == 'snd' else 'shots'
            dest = self.root / area / 'limits' / (d.name + '.json')
            if dest.exists() or not evidence.admit(d):
                continue
            owner = what[1] if what[0] in ('builder', 'round2', 'shot', 'fix', 'revise') else what[0]
            if what[0] == 'owner' and what[1:]:      # a package's author after the election: its package, or the pair it wrote as one
                owner = '+'.join(what[1:])
            lengths = shots
            if what[0] == 'revise':
                con = evidence.read(d / 'inputs/out/contracts.json')
                lengths = {s['id']: s['frames'] for s in con['shots']}
            rows = report.limits(path, owner, lengths)
            report.publish(self.run, 'session', d.name, rows)
            lib.write_json(dest, rows)

    def declared(self, members, sid):
        rows = []
        for name in members:
            for area in ('sets', 'shots'):
                path = self.root / area / 'limits' / (name + '.json')
                if path.exists():
                    rows.extend(dict(r, session=name) for r in evidence.read(path) if r['shot'] in (sid, None))
        return rows

    def preview(self, d, result, shots):
        """A trial that loses can still tell us about a kit failure. The blockout deliberately has no packages."""
        if self.on and result['rep'] and not d.name.startswith('previs_'):
            rows = [r for s in shots for r in report.warnings(result['rep'], s['id'])]
            report.publish(self.run, 'kit', d.name, rows)

    def save(self, tag, shots):
        """For a set with no preview of its own, save each shot on a CPU without taking a rendering slot."""
        if not self.on:
            return {}
        dirs = {}
        for shot in shots:
            sid = shot['id']
            cmd = BLENDER + ' -P out/build.py -P ~/kit/compose_scan.py -- --shot %s --no-shot > out/build.log 2>&1' % sid
            dirs[sid] = self.ns['code_task']('compose_save_%s_%s' % (tag, sid), lib.files_of(self.ns['SET']), cmd,
                                             minutes=self.cfg['set_min'], ngpu=0, excl=True)
        return dirs

    def baseline(self, d, sid):
        if not evidence.admit(d):
            return None
        out = d / 'work/out'
        rep = lib.read_json(out / 'preview/build_report.json') or {}
        report.publish(self.run, 'kit', d.name, report.warnings(rep, sid))
        return out / ('scene_%s.blend' % sid.lower())

    def begin(self, tag, stage, sid, folder, previous=None, members=None, baseline=None, assembled=True, needs_before=False,
              submit_before=None):
        """A version is compared to its own predecessor. Sibling candidates never become each other's baseline."""
        prior = evidence.read(self.path(previous, sid)) if previous else {}
        # Read the immutable input of the build, even if a module rewrote its working copy.
        build = (self.run / prior['blend']).parents[2] if stage == 'finish' else folder.parents[1]
        contract_path = build / 'inputs/out/contracts.json' if assembled else self.ns['HAND'] / 'contracts.json'
        con = evidence.read(contract_path)
        if con['compose'] != evidence.read(self.ns['HAND'] / 'contracts.json')['compose']:
            raise self.ns['Refused']('composition contract changed at %s %s' % (tag, sid))
        n = next(s['frames'] for s in con['shots'] if s['id'] == sid)
        block = con['compose']
        # Keep every selected contributor. Merely accepting a second round of the same package
        # does not establish that its author's unresolved problem has been cured.
        sources = sorted(set(prior.get('members', [])) | set((members or {}).values()))
        blend = folder / ('scene_%s.blend' % sid.lower())
        if previous and prior.get('sha256'):
            baseline = self.run / prior['blend']
        rep = lib.read_json(folder / 'preview/build_report.json') if assembled else {}
        warnings = prior['warnings'] if stage == 'finish' else report.warnings(rep, sid)
        path = self.path(tag, sid)
        data = dict(version=tag, stage=stage, shot=sid, previous=previous, members=sources, build=folder.parents[1].name,
                    editors=sorted(members or {}), blend=str(blend.relative_to(self.run)), warnings=warnings, shards=[])
        job = (path, data, n, block, prior)
        if not assembled or not blend.is_file():
            return job
        if ((previous or needs_before) and not baseline) or (baseline and not baseline.is_file()):
            data['no_baseline'] = True
            warnings.append(dict(owner=stage, shot=sid, kind='unobserved', text='No saved assembly for comparison.'))
            baseline = None
        data['sha256'] = evidence.digest(blend)
        ro = [str(folder) + ':after']
        args = 'after/' + blend.name
        if baseline:
            data['before_sha256'] = evidence.digest(baseline)
            if previous and data['before_sha256'] != prior.get('sha256'):
                raise self.ns['Refused']('composition baseline changed: %s %s' % (previous, sid))
            ro.append(str(baseline.parent) + ':before')
            args += ' before/' + baseline.name
            if previous and prior['coverage']['requested'] != n:
                args += ' %d' % prior['coverage']['requested']
        # Bound the number of simultaneous reads of the same large scene. Avoid splitting subsecond shots.
        count = min(8, math.ceil(n / con['fps']))
        for i in range(count):
            lo, hi = 1 + i * n // count, (i + 1) * n // count
            name = 'compose_%s_%s_%d' % (tag, sid, lo)
            files = [(contract_path, 'out/contracts.json')]
            active = [m for m in prior.get('active', ()) if lo <= m['frame'] <= hi]
            if active:
                a = path.parent / ('%s_%d_active.json' % (sid, lo))
                lib.write_json(a, active)
                files.append((a, 'out/active.json'))
            cmd = BLENDER + ' -P ~/kit/compose_scan.py -- %s %d %d %s > out/scan.log 2>&1' % (sid, lo, hi, args)
            # A stage with a clock of its own starts no shard after it (lib.StartBusy). A shard in the journal is replayed.
            clock = {} if submit_before is None else dict(submit_before=submit_before)
            self.ns['code_task'](name, files, cmd, minutes=self.cfg['lock_min'], ngpu=0, excl=True, ro=ro, **clock)
            data['shards'].append(dict(name=name, first=lo, last=hi))
        return job

    def end(self, jobs, waited=False):
        """Wait for the whole batch. Missing or incomplete shards are findings, never evidence of zero faults.
        waited: the caller has waited for every shard by its own clock."""
        if not jobs:
            return {}
        if not waited:
            self.ns['wait']([r['name'] for _, data, *_ in jobs for r in data['shards']])
        self.sessions()
        packages = {r['id'] for r in evidence.read(self.ns['HAND'] / 'regions.json')}
        result = {}
        for path, data, n, block, prior in jobs:
            sid, tag = data['shot'], data['version']
            parts = []
            for r in data['shards']:
                d = self.ns['S'] / r['name']
                shard = evidence.admit(d, lambda out: report.valid(evidence.read(out / 'check/compose.json'), sid,
                                                                    r['first'], r['last'], block))
                r['observed'] = bool(shard)
                if shard:
                    r['sha256'] = evidence.digest(d / 'work/out/check/compose.json')
                    parts.append(shard)
            data.update(report.combine(sid, n, block, data['stage'], parts, packages, prior.get('active', []), data['editors']))
            # A placement edit without permission belongs to the merge that made it. A later camera-only
            # change does not excuse it. Geometric residuals are measured anew, so a real cure can clear them.
            data['unauthorised'] = prior.get('unauthorised', []) + [m for m in data['findings'] if m['kind'] == 'moved']
            data['limits'] = self.declared(data['members'], sid)
            issues = data['findings'] + data['warnings'] + data['limits'] + data['unauthorised']
            kinds = {r['kind'] for r in issues}
            kinds.update('new_crossing' if m['baseline_mm'] == 0 else 'deeper_crossing' for m in data['active'])
            if any('deeper_mm' in m for m in data['active']):
                kinds.add('deeper_crossing')
            # Gaps in a delta cannot be recovered by comparing two later, identical poses.
            data['missed'] = list(prior.get('missed', []))
            if data.get('no_baseline') or any(m['kind'] == 'unobserved' and not m.get('relation') for m in data['findings']):
                data['missed'].append(tag)
            if data['missed']:
                kinds.add('unobserved')
            data['complete'] = 'unobserved' not in kinds
            data['fatal'] = sorted(kinds & set(block.get('fatal', ())))
            carried = list(prior.get('unauthorised', []))
            if prior.get('missed'):
                carried.append(dict(owner='compose', shot=sid, kind='unobserved',
                                    text='Incomplete earlier comparisons: ' + ', '.join(prior['missed'])))
            report.publish(self.run, 'compose', tag, data['findings'] + carried)
            if data['stage'] != 'finish':
                report.publish(self.run, 'kit', data['build'], data['warnings'])
            lib.write_json(path, data)
            result[sid] = dict(version=tag, coverage=data['coverage'], complete=data['complete'], fatal=data['fatal'],
                               findings=len(data['findings']), warnings=len(data['warnings']), limits=len(data['limits']))
            self.ns['log']('composition', tag, sid, result[sid])
        return result

    def integration(self, shots, builders, changed, names, integrated):
        if not self.on:
            return {}
        current = self.save('integration', shots) if changed else builders
        self.ns['wait'](sorted({d.name for d in [*builders.values(), *current.values()]}))
        members = {'base': evidence.read(self.run / 'stage/1-lead.json')['session'], **names}
        if integrated:
            members['integration'] = 'integ'
        if not self.ns['SOUND'].on():
            members['sound'] = 'snd'
        sim = self.ns['SIM'].result()
        if sim.get('data', {}).get('chosen'):
            members['data'] = sim['data']['chosen']
        jobs = []
        for s in shots:
            sid = s['id']
            d, first = current[sid], builders[sid]
            baseline = self.baseline(first, sid) if changed else None
            jobs.append(self.begin('integration', 'integration', sid, d / 'work/out', members=members, baseline=baseline,
                                   assembled=bool(evidence.admit(d)), needs_before=bool(changed)))
        return dict(compose=self.end(jobs))

    def selected(self, tag, stage, shots, out, previous, members):
        if not self.on:
            return {}
        jobs = []
        for s in shots:
            sid = s['id']
            chosen = members if stage != 'cams' else ({'cams': s['camera_by']} if s.get('camera_by') else {})
            jobs.append(self.begin(tag, stage, sid, out, previous[sid]['version'], chosen))
        return self.end(jobs)

    def look(self, shots, res, initial, use):
        if not self.on:
            return
        winner = res['winner']
        before = evidence.read(self.run / 'stage/2-build.json')['compose']
        members = {'look': winner} if winner else {}
        result = self.selected('look', 'look', shots, initial['out'], before, members)
        if use is not initial:
            updated = evidence.read(self.ns['HAND'] / 'contracts.json')['shots']
            result = self.selected('cams', 'cams', updated, use['out'], result, {})
        res['compose'] = result
        # redo.py starts the shots from this set. Keep what the selected set and the trials reported.
        lib.write_json(self.root / 'sets/before_shots.json', closure.load(self.run))

    def layers(self, shots, res, tasks, final):
        if not self.on:
            return
        winners = [(k, e['winner']) for k, e in res['layers'].items() if e.get('winner')]
        for kind, name in winners:
            # The actual build applies surface before motion. The second comparison must include both.
            out = final['out'] if name == winners[-1][1] else tasks[name] / 'work/out'
            res['compose'] = self.selected(kind, kind, shots, out, res['compose'], {kind: name})

    def locks(self, versions, selected=None, baselines=None):
        """versions: [(shot, version, version before this fix or None)]. Run all shots and all their shards together."""
        if not self.on:
            return
        if baselines:
            self.ns['wait']([d.name for d in baselines.values()])
        jobs = []
        for sid, name, base in versions:
            d = self.ns['S'] / ('lock_' + name)
            if not evidence.admit(d):
                continue
            prev = 'lock_' + base if base else selected[sid]['version'] if selected else None
            actor = 'fix' if base else 'shot'
            member = 'solo' if self.cfg['mode'] == 'solo' else name
            baseline = self.baseline(baselines[sid], sid) if baselines else None
            jobs.append(self.begin('lock_' + name, actor, sid, d / 'work/out', prev, {'shot': member},
                                   baseline=baseline, needs_before=bool(baselines)))
        self.end(jobs)
        self.sessions()

    def trials(self, versions, done, until):
        """versions: [(shot, version, the lock it was built from, {package: the session that edited it})].
        An owner trial has the shot modules of that lock on a set with edited packages (owner_stage.py). It is
        compared to that lock, and the editors are the packages, as in round 2. The stage's clock bounds the
        measurement: done(task) says whether a shard ended in time. A late shard leaves no report at all,
        so that a later answer cannot change what the lock was. Returns the shots without a report in time."""
        late = set()
        if not self.on:
            return late
        jobs = []
        for sid, name, base, members in versions:
            d = self.ns['S'] / ('lock_' + name)
            if not evidence.admit(d):
                continue
            try:
                jobs.append(self.begin('lock_' + name, 'owner', sid, d / 'work/out', 'lock_' + base, members, submit_before=until))
            except lib.StartBusy:
                late.add(sid)
        ready = []
        for job in jobs:
            # Ask for every shard of every shot. Each is counted once, in time or not.
            if all([done(r['name']) for r in job[1]['shards']]):
                ready.append(job)
            else:
                late.add(job[1]['shot'])
        self.end(ready, waited=True)
        self.sessions()
        return late

    def eligible(self, entry, sid):
        if not self.on or not entry['valid']:
            return
        path = self.path('lock_' + entry['name'], sid)
        r = lib.read_json(path) or {}
        if (not r or r.get('shot') != sid or r.get('sha256') != entry['check']['blend_sha256']
                or r.get('version') != 'lock_' + entry['name'] or not self.proofs(r)):
            entry.update(valid=False, why='no composition report for this locked file')
            return
        entry['compose'] = dict(report=str(path.relative_to(self.run)), complete=r['complete'], fatal=r['fatal'])
        entry['proof'] = lib.fingerprint([entry['proof'], lib.fingerprint(r)])
        if r['fatal']:
            entry.update(valid=False, why='fatal composition findings: ' + ', '.join(r['fatal']))

    def proofs(self, data):
        for shard in data['shards']:
            if shard['observed']:
                path = self.ns['S'] / shard['name'] / 'work/out/check/compose.json'
                if not path.is_file() or evidence.digest(path) != shard['sha256']:
                    return False
        return True

    def because(self, candidates):
        if not self.on:
            return ''
        rejected = ['%s: %s' % (e['name'], e['why']) for e in candidates if not e['valid'] and
                    (e.get('compose', {}).get('fatal') or 'composition' in e.get('why', ''))]
        return ' (%s, see %s)' % (', '.join(rejected), self.root / 'shots') if rejected else ''

    def finishes(self, fx, res):
        if not self.on:
            return
        jobs = []
        for sid, f in res['shots'].items():
            if f.get('look'):
                jobs.append(self.begin('finish', 'finish', sid, Path(f['blend']).parent, 'lock_' + f['version']))
        for sid, row in self.end(jobs).items():
            res['look'][sid]['compose'] = row
            if row['fatal']:
                res['look'][sid].update(winner='asis', why='fatal composition findings: ' + ', '.join(row['fatal']))
                res['shots'][sid] = dict(fx['shots'][sid])
            else:
                res['shots'][sid]['compose_finish'] = evidence.digest(self.path('finish', sid))

    def revision_finish(self, sid, task, f):
        if not self.on:
            return True
        tag = 'finish_' + f['version']
        out = self.ns['S'] / task / 'work/out'
        job = self.begin(tag, 'finish', sid, out, 'lock_' + f['version'])
        if self.end([job])[sid]['fatal']:
            return False
        f['compose_finish'] = evidence.digest(self.path(tag, sid))
        return True

    def gate(self, fx):
        """The lock report is part of its proof. Check the additional report on a retained finish too."""
        if not self.on:
            return
        for sid, f in fx['shots'].items():
            if not f.get('look') or f.get('adopted'):
                continue
            tag = 'finish_' + f['version'] if f.get('revised') else 'finish'
            path = self.path(tag, sid)
            if not path.is_file() or f.get('compose_finish') != evidence.digest(path) or not self.proofs(evidence.read(path)):
                raise self.ns['Refused']('changed composition report on the finish of ' + sid)

    def delivery(self, fx):
        """The final pictures can be from a finish, while the kit warnings still belong to its lock."""
        if not self.on:
            return
        self.sessions()
        scopes = {}
        for sid, f in fx['shots'].items():
            if f.get('adopted'):
                continue
            lock = version = 'lock_' + f['version']
            if f.get('compose_finish'):
                version = 'finish_' + f['version'] if f.get('revised') else 'finish'
            data = evidence.read(self.path(version, sid))
            scopes[sid] = dict(kit=[lock], compose=[version], session=data['members'])
        lib.write_json(self.root / 'shots/delivery.json', scopes)

    def notice(self, closed):
        if not self.on or not closed or not closed.get('left'):
            return closed
        current = report.delivered(self.run, closure.items(self.run, state='left'))
        ids = {it['id'] for it in current}
        return dict(closed, left=[it for it in closed['left'] if it['id'] in ids])
