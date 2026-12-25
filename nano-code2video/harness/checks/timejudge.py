# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Opt-in evidence in time. Render the admitted file, then read the same measures on the farm pictures."""
import json
import math
from pathlib import Path
import shlex

import c2vtree
import evidence
import lib
import lookfarm
import qcheck
import runnames

HERE = c2vtree.ROOT
AUDIT = runnames.SANDBOX_PY + ' ~/kit/timeaudit.py'
STRIPS = """
The last two pictures belong to the same sides in the same order, LEFT_TIME and RIGHT_TIME.
Each shows consecutive frames with the frame numbers. Above is a sharp diagnostic. Below is the
same moment through the saved shutter and requested camera and film settings. Judge what survives
there, including motion that blurs, vanishes or jumps. Use the first two pictures for detail.
This is a small, low-sample preview before any later finish. A meter can change with the frame
size and history, grain with the raster. Do not credit or penalize unobserved intervals.
"""


def missing(n):
    return dict(coverage=dict(expected=n, observed=0, status='not observed', missing=[[1, n]]),
                findings=[], why='No verified temporal evidence. Check the task log.')


def summary(folder, sid, n):
    r = lib.read_json(folder / 'audit.json')
    evidence.require(r['shot'] == sid and r['coverage']['expected'] == n and
                     r['coverage']['observed'] == len(r['timeline']), 'wrong temporal coverage')
    return {k: v for k, v in r.items() if k not in ('timeline', 'process_timeline')}


def inspect(out, sid, e):
    folder = out / 'time'
    p = lib.read_json(folder / 'preview.json')
    r = summary(folder, sid, e['frames'])
    evidence.require(p['source_sha256'] == evidence.digest(Path(e['blend'])) and p['shot'] == sid and
                     p['length'] == e['frames'] and p['pair'] and set(p['pair']) <= set(p['frames']) and
                     p['sha256']['pair.png'] == evidence.digest(folder / 'pair.png'), 'wrong preview')
    evidence.picture(folder / 'pair.png', p['pair_size'])
    r['preview'] = {k: p[k] for k in ('pair', 'shutter', 'look_id', 'camera', 'size', 'samples', 'limitations', 'source_sha256')}
    return r


def admitted(d, check):
    def sealed(out):
        rec = lib.read_json(d.parents[1] / 'q/done' / (d.name + '.json'))
        evidence.require(rec.get('qc_files'), 'no receipt for the timeline')
        return check(out)
    return qcheck.admitted(d, sealed)


class Scene:
    def __init__(self, ns):
        self.ns, self.cfg, self.run = ns, ns['CFG'], ns['RUN']
        self.contract = ns['HAND'] / 'contracts.json'
        self.cache, self.pending, self.sets = {}, {}, {}

    def minutes(self):
        return self.cfg.get('time_preview_min', 0)

    def validate(self):
        t = self.minutes()
        if type(t) not in (int, float) or t < 0 or not math.isfinite(t * 60):
            raise ValueError('time_preview_min must be a finite number of minutes, zero or more')
        if t:
            import take
            if t > take.NODE_MIN - take.NODE_SPARE:
                raise ValueError('time_preview_min must fit a node (%d minutes at most)' % (take.NODE_MIN - take.NODE_SPARE))

        stage = self.run / 'stage'
        # An adopted contract comes from another run, which may predate this review.
        if (stage / '0-adopt.json').is_file():
            return
        if any((stage / (name + '.json')).is_file() for name in ('1-lead', '1-solo')):
            shots = (lib.read_json(self.contract) or {}).get('shots', [])
            if any(('processes' in s) != bool(t) for s in shots):
                raise ValueError('time_preview_min was switched after the contract was made')

    def register(self, taken, shots):
        if self.minutes():
            from kit import phasecheck
            for raw, s in zip(taken, shots):
                if 'processes' not in raw:
                    raise ValueError('%s needs processes, [] when there is none' % s['id'])
                s['processes'] = phasecheck.declarations(raw, s['frames'])

    def begin(self, sid, e):
        b, n = Path(e['blend']), e['frames']
        shots = lib.read_json(self.contract)['shots']
        i, shot = next((i, s) for i, s in enumerate(shots, 1) if s['id'] == sid)
        center = next((v['frame'] for v in shot.get('events', []) if 1 <= v.get('frame', 0) <= n), (1 + n) // 2)
        # Show a phase boundary, or the middle of the only phase, where the plan gives one.
        for row in shot.get('processes', []):
            times = [p['frames'] for p in row['phases']]
            center = min(n, times[1][0] if len(times) > 1 else sum(times[0]) // 2)
            break
        times = [f for row in shot.get('processes', []) for p in row['phases'] for f in p['frames']]
        times += [v['frame'] for v in shot.get('events', []) if 1 <= v.get('frame', 0) <= n]
        files = [(self.contract, 'contracts.json')]
        look = None
        if lookfarm.on(self.cfg):
            text, _ = lookfarm._look_text(lookfarm.spec(self.cfg), self.run)
            look = json.loads(lookfarm.camera(text, self.cfg) or '{}')
            files += [(c2vtree.find('lookfarm.py'), 'lookfarm.py'), (c2vtree.find('fileio.py'), 'fileio.py')]      # the line's lookfarm.py reads through fileio.py (the tidy)
        spec = dict(shot=sid, frames=n, base=1000 * i, run=self.run.name, center=center, moments=times, look=look, minutes=self.minutes())
        if e.get('provisional'):
            spec['provisional'] = True
        cmd = ('cd ~/work && mkdir -p out && blender -b --disable-autoexec src/%s -t 8 --python-exit-code 1 '
               '-P ~/kit/timepreview.py -- %s > out/time.log 2>&1 && %s preview >> out/time.log 2>&1'
               % (b.name, shlex.quote(json.dumps(spec)), AUDIT))
        return self.ns['code_task']('time_' + e['name'], files, cmd, minutes=self.minutes(), excl=True, ro=['%s:src' % b.parent])

    def keep(self):
        if not self.minutes():
            return ''
        return ' --keep-blends' if b'--keep-blends' in (self.ns['KITX'] / 'build.py').read_bytes() else ' --save'

    def proposals(self, rows):
        if not self.minutes():
            return
        versions = []
        for shot, out in rows:
            sid = shot['id']
            b = out / ('scene_%s.blend' % sid.lower())
            if b.is_file():
                source = out.parent.parent.name
                name = source if source.startswith('draft_') else source + '_' + sid
                e = dict(name=name, blend=b, frames=shot['frames'], provisional=True)
                self.sets[out, sid] = e
                versions.append((sid, e))
        self.ready(versions)

    def blockout(self, sid, d):
        e = self.sets.get((d / 'work/out', sid))
        return self.cache.get(e['name']) if e else None

    def early(self, sid, pics, prompt):
        if not self.minutes():
            return prompt, pics
        a, b = (self.sets.get((Path(p).parent.parent, sid)) for p, _ in pics)
        if not (a and b):
            return prompt + '\nOnly diagnostic views are available before shot work.\n', pics
        note = ('\nThis set is provisional. The shot author can still change the lens, motion and shutter. '
                'A camera may lack its exposure keys at this stage.\n')
        return self.pair(prompt + note, pics, a, b, False)

    def ready(self, versions):
        """Launch the batch before waiting. A later comparison can involve a lock from a previous stage."""
        if not self.minutes():
            return
        todo = {}
        for sid, e in versions:
            if e['name'] not in self.cache and e['name'] not in todo:
                todo[e['name']] = self.begin(sid, e), sid, e
        if not todo:
            return
        self.ns['wait']([d.name for d, _, _ in todo.values()])
        for name, (d, sid, e) in todo.items():
            r = admitted(d, lambda out: inspect(out, sid, e)) or missing(e['frames'])
            if 'preview' in r:
                r['proof'] = lib.read_json(self.run / 'q/done' / (d.name + '.json'))['qc_files']
            self.cache[name] = dict(r, task=d.name)
            self.ask(name, sid, self.cache[name], d / 'work/out/time')
            lib.log(d.name, r['coverage'], len(r['findings']), 'findings')

    def ask(self, name, sid, r, folder, farm=False):
        phases = r.get('phases')
        if not phases:
            return
        pics = [(folder / p['strip'], p['strip']) for p in phases if p['shown']]
        if not pics:
            r['seat'] = 'not observed'
            return
        views = 'xt.jpg shows three scan lines with time down. Red marks missing frames.'
        pics.append((folder / 'xt.jpg', 'xt.jpg'))
        if not farm:
            pics.append((folder / 'pair.png', 'pair.png'))
            views += ' In pair.png the top row is sharp and the bottom shows the delivery settings.'
        shots = lib.read_json(self.contract)['shots']
        plan = next(s['processes'] for s in shots if s['id'] == sid)
        prompt = self.ns['jprompt']('PROCESS.md', SHOT=sid, BRIEF=self.ns['SCENE_TEXT'], PLAN=json.dumps(plan),
            SOURCE='farm pictures' if farm else 'small delivery previews before any later finish', VIEWS=views,
            TABLE='\n'.join('Phase ' + json.dumps(p) for p in phases))
        seat = ('phases_' + name, prompt, pics, 'process_schema.json', 'codex')
        self.ns['hand'](seat)
        self.pending[seat[0]] = (seat, r)

    def settle(self):
        if not self.pending:
            return
        got = self.ns['judged']([seat for seat, r in self.pending.values()], minutes=self.cfg['judge_min'])
        for name, (seat, r) in self.pending.items():
            rows = (got.get(name) or {}).get('phases', [])
            by = {row['id']: row for row in rows}
            r['seat'] = name
            if len(by) != len(rows) or set(by) != {p['id'] for p in r['phases']}:
                r['seat_error'] = 'no complete phase ballot'
                continue
            for p in r['phases']:
                row = by[p['id']]
                if row['frame'] in p['shown'] and row['note'].strip():
                    p['judge'] = row
                else:
                    p['judge'] = dict(verdict='not observed', frame=0, note='No observation at a shown frame.')
        self.pending.clear()

    def prefer(self, a, b):
        # Only agreement on a complete success against a visible, measured failure can decide a comparison.
        def score(e):
            rows = self.cache.get(e['name'], {}).get('phases') or []
            if rows and all(p['program'] == 'within' and p.get('judge', {}).get('verdict') == 'pass' for p in rows):
                return 1
            if any(p['program'] == 'outside' and p.get('judge', {}).get('verdict') == 'fail' for p in rows):
                return -1
            return 0
        if self.minutes():
            self.settle()
            left, right = score(a), score(b)
            if abs(left - right) == 2:
                return a if left > right else b

    def records(self, r, versions):
        if self.minutes():
            r.setdefault('time', {}).update({e['name']: self.cache[e['name']] for e in versions})

    def verify(self, r):
        if r and 'preview' in r:
            d = self.run / 's' / r['task']
            receipt = lib.read_json(self.run / 'q/done' / (d.name + '.json')) or {}
            if receipt.get('qc_files') != r.get('proof') or not admitted(d, lambda out: True):
                raise lib.QuestionChanged('changed preview evidence: ' + d.name)

    def gate(self, *records):
        if self.minutes():
            seen = set()
            shots = {s['id']: s for s in lib.read_json(self.contract)['shots']}
            for record in records:
                for row in [record, *record.get('shots', {}).values()]:
                    for r in row.get('time', {}).values():
                        key = r['task'], r.get('proof')
                        if key not in seen:
                            self.verify(r)
                            # Revisions may retime a shot. They still report against its original phase bands.
                            if 'preview' in r:
                                path = self.run / 's' / r['task'] / 'inputs/contracts.json'
                                plan = next(s for s in lib.read_json(path)['shots'] if s['id'] == r['shot'])
                                now = shots.get(r['shot'], {})
                                if any(plan.get(k) != now.get(k) for k in ('processes', 'cuts', 'events')):
                                    raise lib.QuestionChanged('changed temporal plan for ' + r['shot'])
                            seen.add(key)

    def folder(self, r):
        return self.run / 's' / r['task'] / 'work/out/time'

    def pair(self, prompt, pics, first, second, flip):
        if not self.minutes():
            return prompt, pics
        rows = [self.cache[e['name']] for e in ((second, first) if flip else (first, second))]
        if not all('preview' in r for r in rows):
            return prompt + '\nNo matched delivery strips. Treat the pictures as diagnostics only.\n', pics
        return prompt + STRIPS, pics + [(self.folder(r) / 'pair.png', side + '_TIME.png')
                                         for r, side in zip(rows, ('LEFT', 'RIGHT'))]

    def checklist(self, e, prompt, pics):
        if not self.minutes():
            return prompt
        r = self.cache[e['name']]
        if 'preview' not in r:
            return prompt + '\nThe delivery preview was not observed.\n'
        folder = self.folder(r)
        pics.append((folder / 'pair.png', 'time.png'))
        if r['xt']:
            pics.append((folder / r['xt'], 'xt.jpg'))
        return (prompt + '\nIn time.png the sharp strip is above the delivery preview of the same frames. '
                'Use the lower row for the effect of the shutter and look. xt.jpg samples three horizontal '
                'lines over time. Check for discontinuity, flicker and pumping. Red rows are missing. '
                'The evidence covers only these times and settings.\n' + json.dumps([r['preview'], r['coverage']]))

    def notes(self, sid, record, win, text, found):
        if not self.minutes():
            return text, found, []
        r = record['time'][win]
        folder = self.folder(r)
        self.settle()
        if self.cache[win] != r:
            raise lib.QuestionChanged('changed preview of ' + win)
        text += ('\n## Time in %s\n\nCoverage in local frames %s\n' % (sid, json.dumps(r['coverage'])))
        if 'preview' not in r:
            return text + r['why'] + '\n', found, []
        text += ('\nIn proof/time/ see pair.png (sharp above delivery), xt.jpg (time down) and audit.json. '
                 'Inspect each change in its crop. A planned event can explain that change only where and '
                 'while it happens. Fix unintended changes, keeping deliberate ones. These low-sample '
                 'previews can show noise.\n\n')
        for item in r['findings']:
            text += '- %s at f%d to f%d, %s. %s\n' % (item['kind'], *item['frames'], item['strip'], item['why'])
        for p in r.get('phases', []):
            j = p.get('judge') or {}
            text += '- %s f%d to f%d. %d of %d frames in range. Program %s. Judge %s. %s\n' % (
                p['id'], *p['frames'], p['within'], p['duration'], p['program'], j.get('verdict', 'not observed'), j.get('note', ''))
            found |= p['program'] == 'outside' or j.get('verdict') == 'fail'
        files = [(p, 'proof/time/' + p.name) for p in sorted(folder.iterdir()) if p.is_file()]
        return text, found or bool(r['findings']), files

    def finishes(self, fx, tasks, admitted, res):
        """Preview each finish under its own settings. Compare it with the verified original lock."""
        if not self.minutes():
            return {}
        ns, rows = self.ns, {}
        for (sid, v), d in tasks.items():
            if v == 'asis' or ((sid, 'asis') in tasks and not admitted(sid, 'asis')) or not admitted(sid, v):
                continue
            f = fx['shots'][sid]
            b, n = Path(f['blend']), ns['nframes'](sid)
            rows[sid, v] = dict(name=d.name, frames=n, blend=d / 'work/out' / b.name)
            rows[sid, 'asis'] = dict(name=f['version'], frames=n, blend=b)
        self.ready([(s, e) for (s, _), e in rows.items()])
        self.records(res, rows.values())
        return rows

    def film(self, cut, farm):
        """Start after the look and QC exchanges. The scan and encode can run together."""
        if not self.minutes():
            return cut(farm)
        root = self.ns['FARM']
        name = 'time_farm'
        groups = lib.read_json(root / 'plan.json')['groups']
        files = [(self.contract, 'contracts.json'), (root / 'plan.json', 'plan.json'),
                 (qcheck._frame_manifest(root, name), 'frame_manifest.json')]
        look = lib.read_json(root / 'look.json') or {}
        if look.get('state') == 'applied' and look.get('task'):
            for g in groups:
                p = self.run / 's' / look['task'] / 'work/out' / (g['sid'] + '.lensfilm.json')
                if p.is_file():
                    files.append((p, p.name))
        cmd = 'cd ~/work && mkdir -p out && %s farm > out/time.log 2>&1' % AUDIT
        d = self.ns['code_task'](name, files, cmd, minutes=self.cfg.get('qc_min', 30), ngpu=0, ro=['%s:frames' % (root / 'out')])
        result = cut(farm)
        self.ns['wait']([name])
        lengths = {g['sid']: g.get('length') or g['frames'] for g in groups}
        def reports(out):
            return {sid: summary(out / 'time' / sid, sid, n) for sid, n in lengths.items()}
        got = admitted(d, reports) or {sid: missing(n) for sid, n in lengths.items()}
        result['time'] = dict(folder='s/time_farm/work/out/time', shots=got)
        for sid, r in got.items():
            lib.log('time on farm', sid, r['coverage'], len(r['findings']), 'findings')
            self.ask('farm_' + sid, sid, r, d / 'work/out/time' / sid, farm=True)
        self.settle()
        return result
