# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The cards and kit libraries that came with the packages are named only where a key of the run asks for them
(sched.py, the table KIT_NEW). No session, no Blender: the scheduler is loaded and its scene text is read.

1. A run with none of the keys lists exactly the cards the kit had before the packages and names the six
   libraries it always named. Where the job shows the tree this one was cut from at ~/work/master
   (BOX_RO="<that tree>:master" before tools/job.sh tests/ck.sh), the scene's text for a team and for a solo session is
   byte for byte what that tree's scheduler writes.
2. `kit_cards`: "all" lists the cards of the kits without a switch of their own and names their libraries; a list
   lists those it names, with or without ".md"; a name that is no such card stops the scheduler at its start.
3. A package's own switch lists its card and names its libraries: data (and with it the proof's), proof,
   camera_kind, operator_kit, figure_kit; and nothing else of the list or the line changes with it. `settings` changes neither: its module is handed to the
   scene as out/settings.py, and no file of that name lies in the kit.
4. `must_cards` goes through the same filter: a card that is not listed is not named as one to read first.
5. No card is outside the table: every card of kit/cards that the kit did not have before is a row of KIT_NEW,
   every row's card and libraries exist, every card fragment beside a kit's modules (CARD_*.md) is named by the
   card of its folder, and the cards import each module of flora and fitout in one way.
6. The key has its row in docs/CONFIG.md and mkrun.py knows it.
7. Core and optional: no core program (the scheduler, the film driver and the modules of what every film can use)
   loads an optional library of the kit (course, paving, wet, flora, fitout, the operate kit, the small camera's
   modules, the asset library), itself or through any program of the tree it imports. Read from the source alone.
"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import configref   # noqa: E402
import c2vtree     # noqa: E402

K = tree / 'kit'
BEFORE = ['assets.md', 'blackhole.md', 'density.md', 'food.md', 'frame.md', 'lens.md', 'lensfilm.md', 'light.md', 'motion.md', 'qc.md',
          'real.md', 'sim.md', 'sky.md']             # the cards of the kit before the packages
SIX = ['assets.py', 'craft.py', 'filmlook.py', 'lensing.py', 'sim.py', 'sky.py']
PROBE = '''
import json, os, runpy, sys
from pathlib import Path
src, run = Path(sys.argv[1]), Path(sys.argv[2])
os.environ.update(PILOT_FAKE='1', PILOT_FAKE_SLEEP='0', PILOT_NODE_NAME='n1')
sys.path.insert(0, str(src))
sys.argv = [str(src / 'sched.py'), str(run)]
ns = runpy.run_path(str(src / 'sched.py'))
print('PROBE ' + json.dumps(dict(cards=ns['cards_list'](), team=ns['scene'](), solo=ns['scene'](False),
                                 shot=ns['variants']((src / 'roles' / 'SHOT.md').read_text()))))
'''
tmp = Path(tempfile.mkdtemp(prefix='kit_cards-'))
(tmp / 'probe.py').write_text(PROBE)
count = [0]


def start(config, by=tree):
    """The scheduler of a tree, loaded on a new run folder with this config: (exit code, output)."""
    count[0] += 1
    run = tmp / ('run%d' % count[0])
    run.mkdir()
    (run / 'config.json').write_text(json.dumps(config))
    p = subprocess.run([sys.executable, '-Bu', str(tmp / 'probe.py'), str(by), str(run)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=300, env=dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'))
    return p.returncode, p.stdout


def texts(config, by=tree):
    rc, out = start(config, by)
    line = [ln for ln in out.splitlines() if ln.startswith('PROBE ')]
    assert rc == 0 and len(line) == 1, (config, out[-3000:])
    d = json.loads(line[0][6:])
    d['names'] = re.findall(r'^  - `([^`]+)`: ', d['cards'], re.M)
    m = re.search(r'The libraries in `~/kit/` that go with them \((.*?)\) are small', d['team'])
    assert m and d['cards'] in d['team'] and d['cards'] in d['solo'], 'the scene text has no card list or no library line'
    d['libs'] = re.findall(r'`([^`]+)`', m.group(1))
    return d


# ---- the table, as it stands in sched.py
src = (tree / 'sched.py').read_text()
node = [n for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) == 'KIT_NEW']
assert len(node) == 1, 'sched.py has no table KIT_NEW'
TABLE = ast.literal_eval(node[0].value)
BY_KEY = {}
for card, key, libs in TABLE:
    BY_KEY.setdefault(key, []).append((card, libs))
KITS = [c for c, _ in BY_KEY['kit_cards']]
assert set(KITS) == {'course.md', 'paving.md', 'wet.md', 'nature.md', 'fitout.md'}, KITS

# ---- 5. no card is outside the table; what the table names exists; the fragments; one way to import a module
there = sorted(p.name for p in (K / 'cards').glob('*.md'))
new = [c for c in there if c not in BEFORE]
assert set(BEFORE) <= set(there), 'a card the kit had is gone: %s' % sorted(set(BEFORE) - set(there))
assert sorted(new) == sorted(c for c, _, _ in TABLE if c), 'a card of kit/cards that is in every prompt and in no row of KIT_NEW, or a row without its card: %s' % \
    sorted(set(new) ^ {c for c, _, _ in TABLE if c})
for card, key, libs in TABLE:
    for x in libs:
        assert (K / x.rstrip('/')).exists() and x.endswith('/') == (K / x.rstrip('/')).is_dir(), 'KIT_NEW names %s, which is not in the kit' % x
for folder, card in (('flora', 'nature.md'), ('fitout', 'fitout.md')):
    text = (K / 'cards' / card).read_text()
    frags = sorted(p.name for p in (K / folder).glob('CARD_*.md'))
    assert frags, folder
    for f in frags:
        assert '~/kit/%s/%s' % (folder, f) in text, '%s does not point to %s' % (card, f)
    for p in [K / 'cards' / card] + [K / folder / f for f in frags]:
        t = p.read_text()
        assert 'kit/%s"' % folder not in t, '%s puts kit/%s itself on the path: its modules are imported as `from %s import ...`' % (p.name, folder, folder)
        assert re.search(r'sys\.path\.insert\(0, "/home/c2v/kit"\); from %s import ' % folder, t), '%s does not show the import' % p.name
for p in list((K / 'flora').glob('*.py')) + list((K / 'fitout').glob('*.py')):
    assert 'kit/%s"' % p.parent.name not in p.read_text(), '%s shows another way to import it than its card' % p.name

# ---- 1. no key: the list and the line of every scene before the packages
off = texts({})
assert off['names'] == BEFORE, off['names']
assert off['libs'] == SIX, off['libs']
for cfg in (dict(kit_cards=[]), dict(kit_cards=None), dict(kit_cards=False), dict(data=False, proof=False, operator_kit=False),
            dict(operator_kit='off'), dict(operator_kit='false')):
    t = texts(cfg)
    assert (t['team'], t['solo']) == (off['team'], off['solo']), cfg
master = Path.home() / 'work' / 'master'
with_master = (master / 'sched.py').is_file()
if with_master:
    was = texts({}, by=master)
    for k in ('cards', 'team', 'solo'):
        assert was[k] == off[k], 'without a key the %s differs from the tree this one was cut from' % k

# ---- 2. kit_cards
every = texts(dict(kit_cards='all'))
assert every['names'] == sorted(BEFORE + KITS), every['names']
assert every['libs'] == SIX + [x for c, libs in BY_KEY['kit_cards'] for x in libs], every['libs']
some = texts(dict(kit_cards=['wet', 'course.md']))
assert some['names'] == sorted(BEFORE + ['wet.md', 'course.md']) and some['libs'] == SIX + ['course.py', 'wet.py'], (some['names'], some['libs'])
# the shot author is told where the fields are culled only where the card of the fields is listed
FIELDS = '**Scattered fields.**'
assert FIELDS in every['shot'] and FIELDS in texts(dict(kit_cards=['nature']))['shot']
assert FIELDS not in off['shot'] and FIELDS not in some['shot'] and not any('NATURE-->' in t['shot'] for t in (off, some, every))
# that a call which plays the shot through stays in is said where a card of such a call is listed (and for a long take), nowhere else
LONGCALL = '**A part that runs long stays in.**'
assert LONGCALL in every['shot'] and LONGCALL in some['shot'] and LONGCALL in texts(dict(kit_cards=['nature']))['shot']
assert LONGCALL not in off['shot'] and LONGCALL not in texts(dict(kit_cards=['course']))['shot'] and not any('LONGCALL-->' in t['shot'] for t in (off, some, every))
for bad in ('wet.md', ['moss.md'], ['wet.md', 'data.md'], [3], True, dict(wet=True)):
    rc, out = start(dict(kit_cards=bad))
    assert rc != 0 and '"kit_cards" is "all" or a list of' in out, (bad, out[-800:])

# ---- 3. a package's own switch
for key, value in (('data', True), ('proof', True), ('camera_kind', 'lead'), ('operator_kit', True), ('compose', True), ('figure_kit', True), ('medium', True)):
    t = texts({key: value})
    rows = BY_KEY[key] + (BY_KEY['proof'] if key == 'data' else [])      # a scene led by data is also shown how its motion is proved (proofrun.card_on)
    cards = [c for c, _ in rows if c]
    assert t['names'] == sorted(BEFORE + cards), (key, t['names'])
    assert t['libs'] == SIX + [x for _, libs in rows for x in libs], (key, t['libs'])
    assert not set(t['names']) & set(KITS), key
t = texts(dict(settings=True))
assert (t['names'], t['libs']) == (BEFORE, SIX) and not (K / 'settings.py').exists(), (t['names'], t['libs'])
both = texts(dict(compose=True, data=True, kit_cards='all', camera_kind='dash', proof=True, operator_kit=True, figure_kit=True, medium=True, settings=True))
assert both['names'] == sorted(BEFORE + [c for c, _, _ in TABLE if c]), both['names']
assert both['libs'] == SIX + [x for _, _, libs in TABLE for x in libs], both['libs']

# ---- 4. must_cards
m = texts(dict(must_cards=['sky.md', 'wet.md', 'data.md']))
line = re.search(r'every session reads these before it starts, whatever its role: (.*?)\.\*\*', m['team']).group(1)
assert line == '`~/kit/cards/sky.md`', line
m = texts(dict(must_cards=['sky.md', 'wet.md', 'data.md'], kit_cards=['wet'], data=True))
line = re.search(r'every session reads these before it starts, whatever its role: (.*?)\.\*\*', m['team']).group(1)
assert line == '`~/kit/cards/sky.md`, `~/kit/cards/wet.md`, `~/kit/cards/data.md`', line

# the course's card is on by either key, and the shared route with it (courseuse.py): one rule for the card and the route
import courseuse   # noqa: E402
m = texts(dict(must_cards=['course.md']))
line = re.search(r'every session reads these before it starts, whatever its role: (.*?)\.\*\*', m['team']).group(1)
assert line == '`~/kit/cards/course.md`' and m['names'] == sorted(BEFORE + ['course.md']) and m['libs'] == SIX + ['course.py'], (line, m['names'], m['libs'])
for cfg, want in ((dict(must_cards=['course.md']), True), (dict(kit_cards='all'), True), (dict(kit_cards=['course']), True), (dict(kit_cards=['wet.md']), False),
                  (dict(must_cards=['sky.md']), False), ({}, False)):
    assert courseuse.on(cfg, K) is want, cfg
# ---- 7. core and optional
CORE = ['sched.py', 'lib.py', 'take.py', 'simlane.py', 'soundlane.py', 'proofrun.py', 'closure.py', 'qcact.py', 'deliver.py', 'film.py'] \
    + sorted(p.name for d in c2vtree.folders(tree) for p in d.glob('variant*.py'))
assert 'variant.py' in CORE, CORE                 # the search finds the driver in its folder
OPTIONAL = {'course', 'paving', 'wet', 'flora', 'trees', 'under', 'scatter', 'wind', 'fitout', 'parts', 'panels', 'wear', 'operate', 'camlike',
            'cammount', 'assets'}                    # the modules and folders of ~/kit that a run has only when it asks for them
LOADERS = ('import_module', '__import__', 'spec_from_file_location', 'run_path', 'run_module')


def loads(path):
    """What a program loads, anywhere in it: the modules it imports, and the names in the paths it loads by hand."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names |= {x.name.split('.')[0] for x in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            top = node.module.split('.')[0]
            names.add(top)
            if top in OPTIONAL:                      # from flora import trees
                names |= {x.name for x in node.names}
        elif isinstance(node, ast.Call) and (node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', '')) in LOADERS:
            for arg in node.args:
                for c in ast.walk(arg):
                    if isinstance(c, ast.Constant) and isinstance(c.value, str):
                        names |= {Path(part).stem for part in re.split(r'[/.]', c.value[:-3] if c.value.endswith('.py') else c.value) if part}
    return names


reached, todo, needs = {}, list(CORE), []
assert all(c2vtree.has(n) for n in CORE), [n for n in CORE if not c2vtree.has(n)]
while todo:
    n = todo.pop()
    if n in reached or not c2vtree.has(n):
        continue
    reached[n] = loads(c2vtree.find(n))
    needs += ['%s loads %s' % (n, x) for x in sorted(reached[n] & OPTIONAL)]
    todo += [x + '.py' for x in reached[n]]
assert not needs, 'a core program needs an optional library of the kit: %s' % '; '.join(needs)
assert all((K / x).exists() or (K / (x + '.py')).exists() or (K / 'flora' / (x + '.py')).exists() or (K / 'fitout' / (x + '.py')).exists()
           for x in OPTIONAL), 'a name of OPTIONAL is no module or folder of the kit any more'

# ---- 6. the key is known and described
assert 'kit_cards' in configref.known(), 'mkrun.py would refuse the key'
row = [ln for ln in (tree / 'docs' / 'CONFIG.md').read_text().splitlines() if ln.startswith('| `kit_cards` |')]
assert len(row) == 1 and '| `(none)` |' in row[0] and 'not described yet' not in row[0] and all(c in row[0] for c in KITS), row
print('kit_cards: without a key the %d cards and six libraries of before%s; "all" and a list name the kits\' cards and libraries; '
      'data, proof, camera_kind, operator_kit, figure_kit and medium each name their own, settings none; must_cards is filtered; %d starts of the scheduler; '
      'none of the %d programs the core reaches loads an optional library'
      % (len(BEFORE), ' (byte-equal scene text to the tree at ~/work/master)' if with_master else ' (no tree at ~/work/master to compare with)', count[0],
         len(reached)))
