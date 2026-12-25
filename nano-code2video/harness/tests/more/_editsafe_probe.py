# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Run by editsafe_off.py in a fresh interpreter, on a tree with or without editsafe. Writes down everything a
driver hands out and decides. Not a test itself.

    python3 _editsafe_probe.py TREE OUT.json WORK film|scene

WORK is the folder the run is made in. It must not exist: the test gives every probe the same path, one after
the other, so that what is fingerprinted with a path in it can be compared between two probes.

film    a film without spare frames and without readings, through film.main(): showrunner, two scenes in a wave,
        an editor, the cut with its masters and its judges; stand-in sessions.
scene   what a scene driver (sched.py) hands on of a contract, what it tells a lead, the one session of a solo
        scene, a shot's author and a fix, and its row for a version that was never locked."""
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

out_file, work, what = sys.argv.pop(2), sys.argv.pop(2), sys.argv.pop(2)


_Temp = tempfile.TemporaryDirectory


class Fixed:
    """Stands in for the temporary folder of the fixture: the first one that is asked for. A later one, which a part
    of the harness makes for itself (camkind.build: the kit's build script without the camera's sections), is a real one."""

    def __new__(cls, *a, **k):
        return _Temp(*a, **k) if os.path.exists(work) else super().__new__(cls)

    def __init__(self, *a, **k):
        os.makedirs(work)
        self.name = work

    def cleanup(self):
        pass


tempfile.TemporaryDirectory = Fixed
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
said = lambda rec: lambda *a: rec['log'].append(re.sub(r'[0-9][0-9.e+-]*', '#', ' '.join(str(x) for x in a)))      # what is said, not how long it took
rd = lambda name, a, b: dict(run=name, **{'from': a, 'to': b})


def digest(path):
    path = Path(path)
    if path.is_dir():
        return {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(path.rglob('*')) if p.is_file()}
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


if what == 'film':
    from _film import *  # noqa: E402,F401,F403

    f, _, _ = film_run([[48, 36], [36, 48]], cfg=dict(tempo=120, music_seconds=20, editor=True, wave=1, plan_review='off', cut_judges=2))
    (run / 'stage' / '1-show.json').unlink()         # the showrunner's stage runs too
    f.KIT = root / 'no_kit'
    lib.init = lambda *a: None
    rec = dict(cfg=dict(f.CFG), sessions=[], tasks=[], judges=[], log=[], sleeps={})
    f.log = said(rec)
    part = lambda c, a, b: dict(clip=c, **{'from': a, 'to': b})

    def session(name, text, role, files=(), **kw):
        d = run / 's' / name
        out = d / 'work' / 'out'
        out.mkdir(parents=True)
        rec['sessions'].append(dict(name=name, role=role, text=text, files=[[rel, digest(src)] for src, rel in files], kw=kw))
        if role == 'showrunner':
            (out / 'BIBLE.md').write_text('One evening, two rooms.\n')
            for i in (1, 2):
                (out / ('scene_%d.md' % i)).write_text('"Room %d"\n\n' % i + 'A room with a table, a lamp and a clock over the door; dust in the light. ' * 4 + '\n')
            (out / 'shared.py').write_text('LAMP = (1.0, 0.8, 0.6)\n')
            write(out / 'film.json', dict(title='Two rooms', scenes=[dict(id='A', file='scene_1.md', title='Room 1'), dict(id='B', file='scene_2.md', title='Room 2')]))
            write(out / 'timeline.json', dict(runs=[dict(name='wall clock', order='up')]))      # a showrunner who writes runs nobody asked for: not read
        else:
            write(out / 'edit.json', dict(clips=[part('A.S1', 1, 48), part('B.S1', 1, 36), part('A.S2', 1, 36), part('B.S2', 1, 48)], note='a shot of B first'))
        return d

    f.new_session = session
    f.submit = lambda name, d, **kw: rec['tasks'].append([name, kw])
    f.wait = lambda names: {n: dict(rc=0) for n in names}
    f.code_task = lambda name, files, cmd, **kw: rec['tasks'].append([name, cmd, kw]) or run / 's' / name
    f.evidence.admit = lambda d, *a: True
    f.judge = lambda name, prompt, pics, schema, **kw: rec['judges'].append([name, prompt, [n for _, n in pics], schema, kw])
    f.judged = lambda rows, **kw: {r[0]: None for r in rows}
    for n in ('A', 'B'):                             # the scene runs as mkrun.py leaves them: pinned, no scene text yet, not started
        con = lib.read_json(root / n / 'hand' / 'contracts.json')
        for k, s in enumerate(con['shots']):         # contracts that register readings although no key asks for them: not read
            s['readings'] = [rd('wall clock', 10 * k, 10 * k + 5)]
        write(root / n / 'hand' / 'contracts.json', dict(con, runs=[dict(name='wall clock', order='up')]))
        write(root / n / 'config.json', {})
        (root / n / 'stop.flag').unlink()
    listed = lambda: [Path(x).name for x in (root / 'runs.txt').read_text().split()] if (root / 'runs.txt').exists() else []
    order = []

    def step(_):
        who = sys._getframe(1).f_globals.get('__name__', '?')       # who waits
        rec['sleeps'][who] = rec['sleeps'].get(who, 0) + 1
        for n in listed():
            if n not in order:
                order.append(n)
                (root / n / 'stop.flag').touch()

    f.time.sleep = step
    rec['rc'] = f.main()
    rec['order'] = order
    rec['scene configs'] = {n: lib.read_json(root / n / 'config.json') for n in ('A', 'B')}
    rec['scene texts'] = [(run / 'scenes' / ('%d.md' % i)).read_text() for i in (1, 2)]
    rec['stages'] = {p.name: {k: v for k, v in lib.read_json(p).items() if k not in ('_start', '_end')} for p in sorted((run / 'stage').glob('*.json'))}
    rec['left behind'] = sorted(str(p.relative_to(run)) for p in run.rglob('*') if p.is_file() and 'film/seq' not in str(p) and '/pics/' not in str(p))
    rec['files'] = {rel: digest(run / rel) for rel in rec['left behind'] if rel != 'release.sha256'}      # that one is the tree itself
else:
    from fixture import *  # noqa: E402,F401,F403

    s = module()
    rec = dict(log=[])
    s.log = said(rec)
    shots = scene(s)
    lead = root / 'lead'
    lead.mkdir()
    (lead / 'base.py').write_text('def build_base(): pass\n')
    write(lead / 'contracts.json', dict(shots=[dict(id='S1', size='wide', readings=[rd('wall clock', 0, 5)]), dict(id='S2', size='medium', readings=[rd('wall clock', 2, 7)]),
                                               dict(id='S3', size='close')], runs=[dict(name='wall clock', order='up')]))
    rec['contract'] = s.norm_contracts(lead / 'contracts.json')
    rec['hand over'] = s.hand_over(lead, {}, need_regions=False)
    rec['handed'] = digest(s.HAND)
    rec['roles'] = {
        'LEAD.md': s.role('LEAD.md', LEAD_MIN=5),
        'SOLO.md': s.role('SOLO.md', SOLO_MIN=20, BUDGETS='wide 5 s', HANDLE=0),
        'SHOT.md': s.role('SHOT.md', SID='S1', LSID='s1', CAND='a', DIRECTION='slow', BUDGET=5, NCAND_WORD='Two', FRAMES=9, MIDF=5, HANDLE=0, SHOT_MIN=5,
                          R2_MIN=4, SIZE='wide', FSTOP=2.8, MOVES='- a cube rises'),
        'FIX.md': s.role('FIX.md', SID='S1', LSID='s1', FIX_MIN=3, MIDF=5, HANDLE=0, FIX_KEEP=2)}
    m = deliver(s)
    m.with_name('shot_s1_readings.py').write_text('READINGS = [{"run": "wall clock", "from": 99, "to": 99}]\n')
    rec['modules'] = [p.name for p in s.shot_modules('S1a', 'S1')]
    rec['locked'] = s.locked('S1a', 'S1')
    rec['left behind'] = sorted(str(p.relative_to(run)) for p in run.rglob('*') if p.is_file())
text = json.dumps(rec, sort_keys=True, indent=1, default=str).replace(str(tree), '<TREE>')
Path(out_file).write_text(text)
print('probe ok')
