# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A workbench and a planting bench receive different lists. The three stand-in builders answer theirs."""
import json
import shutil
from pathlib import Path

from _revise import tree, root, rj
from _sound import scene
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import scout
from kit import stock

temp = root('scout')
library = temp / 'library'
installed = Path.home() / 'assets'
items = rj(installed / 'index.json')['items']
# The catalogue id can be the only place that names the thing. Its group is a different word.
press = dict(title='Tools', brief='Workshop', inventory=[dict(thing='drill press')])
entries, why = scout.catalogue(installed)
assert not why and scout.choose(press, entries, installed)[0][0]['id'] == 'drill_press_01'
press.update(title='AA', brief='XYZ')
assert scout.choose(press, entries, installed)[0][0]['id'] == 'drill_press_01'
rows = []
for word in ('wood', 'fern', 'lamp'):
    item = next(it for it in items if word in it['tags'] and it['kind'] == ('pbr' if word == 'wood' else 'model'))
    path = Path('thumbs') / item['kind'] / (item['id'] + '.jpg')
    (library / path.parent).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(installed / path, library / path)
    for rel in item['files'].values():
        (library / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(installed / rel, library / rel)
    rows.append(dict(item, group=word, tags=[word]))
(library / 'index.json').write_text(json.dumps(dict(items=[rows[0], dict(rows[0], licence='unclear')])))
assert not scout.catalogue(library)[0]
assert not stock.by_file(library, [rows[0], dict(rows[0], id='different')])[library / rows[0]['files']['color']]
bad = dict(rows[0], id='bad', source='Poly Haven', url='https://polyhaven.com/a/bad', licence='CC0 1.0 or pay')
rows += [bad, dict(bad, id='wood', licence='CC0 1.0', url='https://example.net/a/wood')]
(library / 'index.json').write_text(json.dumps(dict(items=rows)))
cfg = dict(assets=True, asset_scout=True, assets_dir=str(library))
assert not any(stock.allowed(x) for x in rows[-2:]) and not stock.allowed(dict(rows[0], id='different'))
for width, why, measured in [(None, 'unknown', False), (1, 'estimate', False), (1, 'unspecified', False), (1, 'source', True)]:
    size = stock.scale(dict(kind='pbr', size_m=width, size_from=why if why in ('source', 'estimate') else None,
                            resolution=[1024, 2048]))
    assert size == dict(size_m=width, size_from=why, measured=measured, extent_m=None), size
assert stock.describe(dict(rows[0], extent_m=[2, 1]))['extent_m'] == [2, 1]
assert stock.describe(rows[1])['size_from'] == 'geometry'

bench = dict(id='BENCH', title='Workbench', brief='Wood', inventory=[dict(thing='lamps')])
beds = dict(id='BED', title='Plants', brief='Ferns', inventory=[])
empty = dict(id='MIST', title='XYZ', brief='XYZ', inventory=[])
# A brief mentions a lamp from another package and its tags describe a setting. Neither is a request.
cogs = dict(id='CLOCK', title='Arms', brief='Do not build lamps or ferns.', inventory=[dict(thing='gears')])
fixture, why = scout.catalogue(library)
tagged = [(it, names, tags | {'arm', 'gear'}, desc) for it, names, tags, desc in fixture]
assert not scout.choose(cogs, tagged, library)
offers = scout.prepare(temp, [bench, beds, empty], cfg)
ids = lambda r: [e['id'] for e in rj(offers[r][0][0])['candidates']]
assert set(ids('BENCH')) == {rows[0]['id'], rows[2]['id']} and ids('BED') == [rows[1]['id']]
(library / rows[0]['files']['color']).unlink()
assert [r['id'] for r, _ in scout.choose(bench, fixture, library)] == [rows[2]['id']]
assert not ids('MIST') and 'No match' in scout.note(offers['MIST'])
assert 'could not be read' in scout.note(scout.prepare(temp, [beds], dict(cfg, assets_dir=str(temp)))['BED'])
for key in (False, 0, 'off', 'false', None):
    try:
        scout.prepare(temp, [bench], dict(cfg, assets=key))
        raise AssertionError('scout ran without permission')
    except ValueError as e:
        assert 'needs assets' in str(e)

# A real scheduler and the stand-in authors. Stop at the first lighting trial, after the build stage.
run = temp / 'scene'
scene(tree, run, cfg, driver=False, kill='set_L1')
record = rj(run / 'stage/2-build.json')
assert set(record['asset_scout']) == {'AA', 'BB', 'CC'}
for name, pid in record['names'].items():
    folder = run / 's' / name
    prompt = (folder / 'PROMPT.md').read_text()
    entry, = rj(folder / 'inputs/scout/list.json')['candidates']
    assert entry['id'] == rows[2]['id'] and entry['id'] in prompt and 'choices.json' in prompt
    assert entry['licence'] == 'CC0 1.0' and entry['size_m'] and entry['url']
    assert (folder / 'inputs' / entry['thumbnail']).read_bytes() == (library / 'thumbs/model' / (entry['id'] + '.jpg')).read_bytes()
    answer, = record['asset_scout'][pid]['candidates']
    assert answer.pop('decision').startswith('not used because ') and answer == entry
assert not (run / 's/L1/inputs/scout').exists()
# A blank reason, a missing answer, a lost session and an unoffered id are distinct from use.
one = run / 's/w01'
for answer, state in [('used', 'used'), ('not used because   ', 'unanswered'), (None, 'unanswered')]:
    (one / 'work/out/choices.json').write_text(json.dumps({entry['id']: answer, 'stray': 'used'}))
    row = scout.collect(offers, {'w01': one}, record['modules'])['asset_scout']['AA']
    assert row['candidates'][0]['decision'] == state and row['unexpected_ids'] == ['stray']
assert scout.collect(offers, {'w01': one}, {'AA': 'failed'})['asset_scout']['AA']['candidates'][0]['decision'] == 'unanswered'
print('Each builder received its own list and thumbnails. All three declined every item. Missing replies stayed unanswered.')
