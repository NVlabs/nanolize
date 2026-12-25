# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One still, alone. Before showing a shot, ask the same question of known photographs and renders."""
import subprocess
from collections import Counter
from pathlib import Path

import ask
import lib
import pilots
from fileio import read_json as read, sha256_file, write_json_sorted as write

SCHEMA = 'floor_schema.json'
TRUTHS = ('photo', 'render')


def picture(src, dst, size):
    """One display finish for all seats. Only controls may lose the edges to match the film's aspect."""
    from realcheck import jpeg
    w, h = size
    jpeg(src, dst, 'scale=%d:%d:force_original_aspect_ratio=increase:flags=area,crop=%d:%d,setsar=1' % (w, h, w, h))
    raw = dst.read_bytes()
    if ask.size_of(raw) != (w, h) or len(raw) > ask.MAX_BYTES:
        raise ValueError('the picture cannot be sent as made: ' + str(src))
    return ask.sha(raw)


def controls(manifest, folder, res, max_px):
    """Use supplied ground truth, never the guesses of a reference indexer."""
    from realcheck import picture_size, THUMB
    path = Path(manifest)
    rows = read(path)
    if not path.is_absolute() or not isinstance(rows, list):
        raise ValueError('expected an absolute path to a list of controls')
    # Three of each is the smallest balanced test where a perfect split under random labelling
    # has chance at most .05 (the level of kit/photostats.py): 1 / C(6,3). No fitted pass mark.
    counts = Counter()
    scale = min(1, min(max_px, THUMB) / max(res))
    tests = []
    for row in rows:
        if (not isinstance(row, dict) or row.get('truth') not in TRUTHS or
                not all(isinstance(row.get(k), str) and row[k].strip() for k in ('file', 'source'))):
            raise ValueError('each control needs file, source and truth (photo or render)')
        src = path.parent / row['file']
        size = picture_size(src) if src.is_file() else None
        if not size:
            raise ValueError('missing or unreadable control: ' + str(src))
        scale = min(scale, size[0] / res[0], size[1] / res[1])
        counts[row['truth']] += 1
        tests.append(dict(file=str(src), source=row['source'], truth=row['truth'], original=sha256_file(src)))
    if min(counts[t] for t in TRUTHS) < 3:
        raise ValueError('need at least three photographs and three known renders')
    size = [round(n * scale) for n in res]
    if min(size) < 1:
        raise ValueError('no common picture size')
    for i, row in enumerate(tests):
        row['image'] = 'control%d.jpg' % i
        row['digest'] = picture(row['file'], folder / row['image'], size)
    if len({r['digest'] for r in tests}) != len(tests):
        raise ValueError('duplicate pictures in the controls')
    return sorted(tests, key=lambda r: r['digest']), size


def response(answer):
    """A refusal has to identify evidence. Silence or a self-contradictory answer is no observation."""
    if not answer or (answer['impression'] == 'render') != bool(answer['faults']):
        return 'unseen'
    return answer['impression']


def grade(tests, model):
    counts = {k: Counter(response(t['answers'].get(model)) for t in tests if t['truth'] == k) for k in TRUTHS}
    photos, renders = counts['photo'], counts['render']
    n = photos['photo'] + photos['render']
    m = renders['render'] + renders['photo']
    return dict(photos=n, false_refusals=photos['render'], false_refusal_rate=photos['render'] / n if n else None,
                renders=m, missed_renders=renders['photo'], miss_rate=renders['photo'] / m if m else None,
                unseen={k: v['unseen'] for k, v in counts.items()},
                usable=n + m == len(tests) and not photos['render'] and not renders['photo'])


def ask_all(folder, rows, models, minutes):
    """All the pictures of a batch in parallel. Nobody gets another picture or learns the class."""
    prompt = (lib.JUDGE / 'FLOOR.md').read_text()
    seats = []
    for r in rows:
        r['answers'] = {}
        r['tasks'] = {}
        for model in models:
            name = r['name'] + '_' + model
            pics = [(folder / r['image'], 'picture.jpg')]
            try:
                lib.judge(name, prompt, pics, SCHEMA, minutes, model, advisory=True)
            except lib.NoHome as exc:
                r.setdefault('skipped', {})[model] = str(exc)
                continue
            r['tasks'][model] = name
            seats.append((name, prompt, pics, SCHEMA, model))
    got = lib.judged(seats, again=False)
    for r in rows:
        r['answers'] = {m: got.get(n) for m, n in r['tasks'].items()}


def calibrate(cfg, folder):
    # Keep the answer key and the photographs as they were on first hand-out, even on a restart mid-batch.
    plan = folder / 'plan.json'
    if not plan.exists():
        tests, size = controls(cfg['photo_floor'], folder, cfg['res'], int(cfg.get('judge_max_px', ask.MAX_PX)))
        write(plan, dict(controls=tests, size=size))
    saved = read(plan)
    tests, size = saved['controls'], saved['size']
    for r in tests:
        if sha256_file(folder / r['image']) != r['digest']:
            raise lib.QuestionChanged('changed photo control: ' + r['image'])
    for i, r in enumerate(tests):
        r['name'] = 'photo_c%d' % i
    models = sorted(set(pilots.sat(cfg).values()))
    ask_all(folder, tests, models, cfg['judge_min'])
    return dict(controls=tests, size=size, families={m: grade(tests, m) for m in models})


def verdict(row, models):
    """Only agreement of every calibrated family answers the question. Count an absent seat too."""
    votes = {response(row['answers'].get(m)) for m in models}
    return votes.pop() if len(votes) == 1 else 'unseen'


def check_saved(run, folder, record):
    """Check the journal and the inputs on a restart. A late answer cannot change a saved decision."""
    if not record:
        raise lib.QuestionChanged('lost the photo record')
    prompt = (lib.JUDGE / 'FLOOR.md').read_text()
    tests, checks = record.get('controls', []), record['checks']
    models = []
    if tests:
        plan = read(folder / 'plan.json')
        if not plan or plan['size'] != record['size'] or len(plan['controls']) != len(tests) or any(
                any(t.get(k) != v for k, v in row.items()) for t, row in zip(tests, plan['controls'])):
            raise lib.QuestionChanged('changed photo controls')
        for m, g in record['families'].items():
            if g != grade(tests, m):
                raise lib.QuestionChanged('changed control results: ' + m)
            if g['usable']:
                models.append(m)
    for row in tests + list(checks.values()):
        if 'same' in row:
            other = checks[row['same']]
            if any(other[k] != row[k] for k in ('shot', 'digest', 'answers')):
                raise lib.QuestionChanged('changed duplicate picture: ' + row['name'])
        if 'verdict' in row and row['verdict'] != (verdict(row, models) if row.get('answers') else 'unseen'):
            raise lib.QuestionChanged('changed photographic verdict: ' + row['name'])
        for model, name in row.get('tasks', {}).items():
            pics = [(folder / row['image'], 'picture.jpg')]
            if pilots.checked_ballot(run, name, prompt, pics, SCHEMA, model) != row['answers'][model]:
                raise lib.QuestionChanged('changed photo answer: ' + name)


class Floor:
    """The report belongs to the locks. A redo from 4-shots takes the whole folder away."""
    def __init__(self, run, cfg):
        self.run, self.cfg = run, cfg
        self.folder = run / 'photofloor'
        self.path = self.folder / 'report.json'
        self.record = None
        self.on = cfg.get('mode', 'team') == 'team' and not cfg.get('adopt') and cfg.get('photo_floor') not in (None, '', False)

    def start(self):
        if self.record is not None:
            return
        if self.path.exists():
            self.record = read(self.path)
            check_saved(self.run, self.folder, self.record)
            return
        try:
            self.record = calibrate(self.cfg, self.folder)
        except (OSError, ValueError, TypeError, subprocess.SubprocessError) as e:
            self.record = dict(error=str(e), families={})
        self.record['checks'] = {}
        write(self.path, self.record)
        lib.log('photo controls', self.record.get('error') or self.record['families'])

    def check(self, shots, versions):
        """The middle proof of each new version, including a selected finish when present."""
        if not self.on:
            return {}
        self.start()
        models = [m for m, g in self.record['families'].items() if g['usable']]
        checks = self.record['checks']
        pending, current = [], {}
        for s in shots:
            sid = s['id']
            v = versions.get(sid)
            if not v or not v.get('dir'):
                continue
            tag = v.get('version') or v['name']
            finish = v.get('look')
            key = tag + ('_finish' if finish else '')
            mid = (1 + s['frames']) // 2
            src = (Path(v['blend']).parent / 'check/mid.png' if finish else
                   Path(v['dir']) / 'check' / ('proof_f%03d.png' % mid))
            current[sid] = key
            if key in checks:
                if (checks[key].get('original') and sha256_file(src) != checks[key]['original']) or checks[key]['finish'] != finish:
                    raise lib.QuestionChanged('changed proof at the photo seat: ' + key)
                continue
            row = checks[key] = dict(shot=sid, version=tag, frame=mid, frames=s['frames'], finish=finish,
                                     proof=str(src), verdict='unseen', name='photo_' + key, image=key + '.jpg')
            if not models:
                row['why'] = self.record.get('error') or 'no family passed the controls'
                continue
            try:
                row['original'] = sha256_file(src)
                row['digest'] = picture(src, self.folder / row['image'], self.record['size'])
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                row['why'] = str(e)
                continue
            if any(r['digest'] == row['digest'] for r in self.record['controls']):
                row['why'] = 'the picture was used as a control'
                continue
            # A new lock can show exactly the same picture. Never turn that into a second finding.
            same = next((k for k, r in checks.items() if r is not row and r['shot'] == sid and r.get('digest') == row['digest']), None)
            if same:
                row.update(same=same, answers=checks[same]['answers'], verdict=checks[same]['verdict'])
            else:
                pending.append(row)
        if pending:
            ask_all(self.folder, pending, models, self.cfg['judge_min'])
            for r in pending:
                r['verdict'] = verdict(r, models)
        self.record['selected'] = current
        write(self.path, self.record)
        rows = {sid: checks[key] for sid, key in current.items()}
        lib.log('photo seat', {sid: (r['version'], r['finish'], r['verdict']) for sid, r in rows.items()})
        return rows

    def finished(self, fx):
        if self.on:
            shots = read(self.run / 'hand/contracts.json')['shots']
            self.check(shots, fx['shots'])
        return fx
