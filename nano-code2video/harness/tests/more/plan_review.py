# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The plan review around the animatic: asked once, handed on per stage, repeated on a restart, never in the way.
The reader is a fake: no model is called."""
import json
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
import lib          # noqa: E402
import animatic     # noqa: E402

lib.FF = str(Path.home() / 'bin' / 'ffmpeg')
data, tmp = tree / 'tests' / 'data' / 'plan', Path(tempfile.mkdtemp())
schema = json.loads((tree / 'judge' / 'coldread_schema.json').read_text())
quiet = lambda *a: None


def scene(name, fixture='booth'):
    d = json.loads((data / (fixture + '.json')).read_text())
    run = tmp / name
    (run / 'hand').mkdir(parents=True)
    (run / 'hand' / 'contracts.json').write_text(json.dumps(d['contract']))
    (run / 'hand' / 'regions.json').write_text(json.dumps(d['regions']))
    return run, d['contract']


def reading(contract):
    ids = [s['id'] for s in contract['shots']]
    return dict(retelling='A machine runs, a reel ends, somebody is late.', about='A changeover that is nearly missed.',
                untold=[dict(shot=ids[0], kind='where we are', what='which room this is')],
                causes=[dict(event='the reel runs out', shot=ids[1], cause='nobody is seen starting it', clear='partly')],
                unprepared=[], unpaid=[dict(shot=ids[0], what='the second machine')],
                cuts=[dict(**{'from': ids[0], 'to': ids[1]}, verdict='too alike', why='same size on the same thing')],
                static=[], shots=[dict(shot=i, sees='boxes', does='shows the place', change='none') for i in ids],
                changes=[dict(what='show who starts the machine', why='the cause is missing')])


asked = []


def ask(name, prompt, pics, schema_name, minutes=6, model='codex'):
    assert schema_name == 'coldread_schema.json' and all(Path(p).is_file() for p, _ in pics)
    asked.append((name, prompt, [n for _, n in pics], model))


cfg = dict(fable=True, plan_reel=False)
run, contract = scene('one')
r = animatic.begin(run, run / 'hand', cfg, log=quiet, ask=ask)
assert len(r['readers']) == 1 and r['readers'][0].startswith('plan_read_claude_') and r['built']['shots'] == len(contract['shots']), r
reader = r['readers'][0]
name, prompt, pics, model = asked[0]
assert '@' not in prompt.replace('@ ', ''), 'unfilled placeholder'
assert pics[0] == 'STRIPS_01.png' and any(p.startswith('CUTS_') for p in pics) and model == 'claude'
assert all('### %s "' % s['id'] in prompt for s in contract['shots']) and 'never reads it' in prompt
assert lib.valid_answer(reading(contract), schema), 'the form accepts a full reading'
assert not lib.valid_answer(dict(reading(contract), about=''), schema)
animatic.begin(run, run / 'hand', cfg, log=quiet, ask=ask)
assert len(asked) == 1, 'a second start asks nobody again'
# before the reader answers, a stage gets the numbers alone; the decision is kept for that stage
got = {}
assert animatic.collect(run, run / 'hand', '2-build', cfg, log=quiet, answer=got.get)
first = (run / 'hand' / 'PLANREVIEW.md').read_text()
assert 'no reading yet' in first and '## Shot by shot' in first and 'advice' in first
got[reader] = dict(reading(contract), about='')        # a malformed answer is no answer
assert animatic.collect(run, run / 'hand', '2b', cfg, log=quiet, answer=got.get)
assert (run / 'hand' / 'PLANREVIEW.md').read_text() == first
got[reader] = reading(contract)
assert animatic.collect(run, run / 'hand', '3-look', cfg, log=quiet, answer=got.get)
second = (run / 'hand' / 'PLANREVIEW.md').read_text()
assert 'A changeover that is nearly missed.' in second and 'could not tell' in second and 'too alike' in second
assert json.loads((run / 'plan' / 'untold.json').read_text())[0]['kind'] == 'where we are'
# a restart of an earlier stage hands its sessions the file they had, not the newer one
assert animatic.collect(run, run / 'hand', '2-build', cfg, log=quiet, answer=got.get)
assert (run / 'hand' / 'PLANREVIEW.md').read_text() == first
assert animatic.collect(run, run / 'hand', '3-look', cfg, log=quiet, answer=lambda n: None)
assert (run / 'hand' / 'PLANREVIEW.md').read_text() == second
(run / 'set').mkdir()
assert animatic.collect(run, [run / 'hand', run / 'set', run / 'nowhere'], '3-look', cfg, log=quiet, answer=got.get)
assert (run / 'set' / 'PLANREVIEW.md').read_text() == second and not (run / 'nowhere').exists()
stages = json.loads((run / 'plan' / 'state.json').read_text())['stages']
assert stages['2-build']['version'] == 'v0' and stages['3-look']['version'] == 'v1_claude', stages
# a plan that changes is a new question: the old review is put aside, never handed on as if it were about the new plan
changed = json.loads((run / 'hand' / 'contracts.json').read_text())
changed['shots'][0]['frames'] += 24
(run / 'hand' / 'contracts.json').write_text(json.dumps(changed))
r2 = animatic.begin(run, run / 'hand', cfg, log=quiet, ask=ask)
assert r2['readers'] != r['readers'] and len(asked) == 2 and list((run / 'plan').glob('state.*.json')), r2
assert animatic.collect(run, run / 'hand', '3-look', cfg, log=quiet, answer=got.get)
assert 'no reading yet' in (run / 'hand' / 'PLANREVIEW.md').read_text(), 'the reading of the old plan is not shown for the new one'
# off means off; a broken plan or a reader that cannot be asked costs nothing
run2, _ = scene('off')
assert animatic.begin(run2, run2 / 'hand', dict(plan_review='off'), log=quiet, ask=ask) == dict(mode='off')
assert not (run2 / 'plan').exists() and not animatic.collect(run2, run2 / 'hand', '2', dict(plan_review='off'), log=quiet)
run3 = tmp / 'empty'
(run3 / 'hand').mkdir(parents=True)
assert 'error' in animatic.begin(run3, run3 / 'hand', cfg, log=quiet, ask=ask) and not animatic.collect(run3, run3 / 'hand', '2', cfg, log=quiet)
(run3 / 'hand' / 'contracts.json').write_text('{"shots": [{"id": "S1", "frames": "many"}]}')
assert 'error' in animatic.begin(run3, run3 / 'hand', cfg, log=quiet, ask=ask)


def refuse(*a, **kw):
    raise RuntimeError('no judge today')


run4, _ = scene('refused')
r = animatic.begin(run4, run4 / 'hand', dict(cfg, plan_readers=['codex', 'claude']), log=quiet, ask=refuse)
assert r['readers'] == [] and animatic.collect(run4, run4 / 'hand', '2', cfg, log=quiet, answer=lambda n: None)
assert 'none was asked' in (run4 / 'hand' / 'PLANREVIEW.md').read_text()
# a film: built once, when every scene has its contract; the editor gets the file and the note
show = dict(title='Three scenes', scenes=[dict(title='one', seconds=12.0), dict(title='two', seconds=20.0), dict(title='three', seconds=9.5)])
runs = [scene('f_a', 'ccd_3')[0], scene('f_b', 'ccd_7')[0], tmp / 'f_c']
film, n = tmp / 'film', len(asked)
assert animatic.film_poll(film, show, runs, cfg, log=quiet, ask=ask) is None and len(asked) == n, 'waits for the last contract'
runs[2] = scene('f_c', 'ccd_8')[0]
built = animatic.film_poll(film, show, runs, cfg, log=quiet, ask=ask)
assert built['shots'] == 14 and asked[-1][0].startswith('plan_read_film_claude_') and 'B.S5 > C.S1' in asked[-1][1], built
assert animatic.film_poll(film, show, runs, cfg, log=quiet, ask=ask) == built and len(asked) == n + 1
files = animatic.film_collect(film, show, runs, cfg, log=quiet, answer=lambda nm: None, ask=ask)
assert files and files[0][1] == 'PLANREVIEW.md' and 'CLOSE FRAMINGS' in files[0][0].read_text()
assert 'PLANREVIEW.md' in animatic.note()
film2 = tmp / 'film2'
files = animatic.film_collect(film2, show, [runs[0], tmp / 'none', runs[2]], cfg, log=quiet, answer=lambda nm: None, ask=ask)
assert files and 'planned only' in files[0][0].read_text(), 'at the edit, the film is drawn with the contracts that exist'
assert animatic.film_collect(tmp / 'film3', show, [tmp / 'x', tmp / 'y', tmp / 'z'], cfg, log=quiet, ask=ask) == []
print('plan review: %d readers asked in all, none real' % len(asked))
