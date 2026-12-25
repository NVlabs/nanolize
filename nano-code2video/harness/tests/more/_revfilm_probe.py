# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Run by revfilm_off.py in a fresh interpreter: a film that is not a revision, from the showrunner to the cut,
with stand-in sessions. Writes down everything the film driver hands out and decides. Not a test itself.

    python3 _revfilm_probe.py TREE OUT.json ['{"more": "settings of the film"}']

A key `_showrunner` among them is no setting: its entries go into the film.json the stand-in showrunner writes."""
import json
import re
import sys
from pathlib import Path
out_file = sys.argv.pop(2)
more = json.loads(sys.argv.pop(2)) if len(sys.argv) > 2 else {}
planned = more.pop('_showrunner', {})                 # not a setting of the film: more keys the stand-in showrunner writes into film.json
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _film import *  # noqa: E402,F401,F403

f, _, _ = film_run([[48, 36], [36, 48]], cfg=dict(dict(tempo=120, music_seconds=20, editor=True, wave=1, plan_review='off', cut_judges=2), **more))
f.KIT = root / 'no_kit'
rec = dict(cfg=f.CFG, sessions=[], tasks=[], judges=[], log=[])
f.log = lambda *a: rec['log'].append(re.sub(r'[0-9][0-9.e+-]*', '#', ' '.join(str(x) for x in a)))      # what is said, not how long it took
part = lambda c, a, b: dict(clip=c, **{'from': a, 'to': b})


def digest(path):
    path = Path(path)
    if path.is_dir():
        return {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(path.rglob('*')) if p.is_file()}
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def session(name, text, role, files=(), **kw):
    d = run / 's' / name
    out = d / 'work' / 'out'
    out.mkdir(parents=True)
    rec['sessions'].append(dict(name=name, role=role, text=text, files=[[rel, digest(src)] for src, rel in files], kw=kw))
    if role == 'showrunner':
        (out / 'BIBLE.md').write_text('One evening, two rooms.\n')
        for i in (1, 2):
            (out / ('scene_%d.md' % i)).write_text('"Room %d"\n\n' % i + 'A room with a table, a lamp and a window; dust in the light. ' * 4 + '\n')
        (out / 'shared.py').write_text('LAMP = (1.0, 0.8, 0.6)\n')
        write(out / 'film.json', dict(dict(title='Two rooms', scenes=[dict(id='A', file='scene_1.md', title='Room 1'), dict(id='B', file='scene_2.md', title='Room 2')]), **planned))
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

rec['music'] = f.stage_music()
show = f.stage_show()
rec['show'] = show
rec['scene texts'] = [(run / 'scenes' / ('%d.md' % i)).read_text() for i in (1, 2)]
for n in ('A', 'B'):                                 # the scene runs as mkrun.py leaves them: pinned, no scene text yet, not started
    write(root / n / 'config.json', {})
    (root / n / 'stop.flag').unlink()
listed = lambda: [Path(x).name for x in (root / 'runs.txt').read_text().split()] if (root / 'runs.txt').exists() else []
order = []


def step(_):
    for n in listed():
        if n not in order:
            order.append(n)
            (root / n / 'stop.flag').touch()


f.time.sleep = step
sc = f.stage_scenes(show)
rec['scenes'] = {n: {k: v for k, v in r.items() if k != 'minutes'} for n, r in sc['scenes'].items()}
rec['order'] = order
rec['scene configs'] = {n: lib.read_json(root / n / 'config.json') for n in ('A', 'B')}
ed = f.stage_edit(show, sc)
rec['edit'] = {k: v for k, v in ed.items() if k != 'slate'}
res = f.stage_cut(show, sc, ed)
f.check_sources(show, sc)
f.check_cut(show, res['parts'])
rec['cut'] = dict(parts=res['parts'], frames=res['frames'], on_beat=res.get('on_beat'), files=sorted(res['files']), encode_failed=res['encode_failed'],
                  checks={k: v.get('check') for k, v in res['files'].items()}, cut_by=res['cut_by'], continuity=res.get('continuity'))
rec['left behind'] = sorted(str(p.relative_to(run)) for p in run.rglob('*') if p.is_file() and 'film/seq' not in str(p) and '/pics/' not in str(p))
text = json.dumps(rec, sort_keys=True, indent=1, default=str).replace(str(root), '<ROOT>').replace(str(tree), '<TREE>')
Path(out_file).write_text(text)
print('probe ok')
