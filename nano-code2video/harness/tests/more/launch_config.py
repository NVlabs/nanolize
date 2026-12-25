# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The reference of the settings (docs/CONFIG.md) agrees with the programs, it can be refreshed after a merge without
losing what was written by hand, and a run cannot be made with a config key that no program reads.

When part 1 fails after a merge that added settings:  python3 configref.py --update  in the install, then write the
meaning of the rows that say "(not described yet)" and set their "since"."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import configref
import c2vtree

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
env = {k: v for k, v in os.environ.items() if not k.startswith('PILOT_')}
env['PYTHONDONTWRITEBYTECODE'] = '1'


def run(*cmd, ok=True, cwd=None):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=env, cwd=cwd, timeout=300)
    assert (p.returncode == 0) == ok, '%s\nrc %s\n%s\n%s' % (' '.join(map(str, cmd)), p.returncode, p.stdout[-3000:], p.stderr[-3000:])
    return p.stdout + p.stderr


# ---------------------------------------------------------------- 1. the reference agrees with the programs
out = subprocess.run([sys.executable, str(tree / 'configref.py')], capture_output=True, text=True, env=env)
assert out.returncode == 0, ('docs/CONFIG.md does not agree with the programs. Refresh it: python3 configref.py --update, then write the '
                             'meaning of the new rows.\n' + out.stdout[-4000:] + out.stderr[-2000:])
found = configref.scan(tree)
kinds = {k for k, _ in found}
assert kinds == {'config', 'env', 'option'} and len(found) > 150, (kinds, len(found))
for key in ('dp', 'shot_cands', 'reuse_set', 'plan_review', 'pilots', 'scene_runs', 'min_shot_authors', 'kit'):
    assert ('config', key) in found, key
for key in ('PILOT_HOME', 'PILOT_FAKE', 'SUPPLY_DRY', 'SUPPLY_STAMP', 'BOX_KIT', 'C2V_TREE'):
    assert ('env', key) in found, key
for key in ('--farm-gpus', '--sess-kind', '--no-notify', '--poll'):
    assert ('option', key) in found, key
rows = configref.rows_of((tree / 'docs' / 'CONFIG.md').read_text())
assert set(rows) == set(found)
# a switch that an optional kit declares is read by a name that stands in the kit's kit.json, not in a program
for kj in sorted((tree / 'kit').glob('*/kit.json')):
    for g in json.loads(kj.read_text()).get('gives') or []:
        needs = g.get('needs') or []
        for n in [needs] if isinstance(needs, str) else needs:
            assert ('config', n) in found and 'kits.py' in found[('config', n)]['files'], (kj, n)

# ---------------------------------------------------------------- 2. a merge adds settings: found, refreshed, nothing by hand lost
copy = root / 'copy'
(copy / 'docs').mkdir(parents=True)
(copy / 'tools').mkdir()
took = []
for d in c2vtree.folders(tree):                                 # the root and the group folders of the install, laid out as there
    (copy / d.relative_to(tree)).mkdir(exist_ok=True)
    for p in list(d.glob('*.py')) + list(d.glob('*.sh')):
        shutil.copyfile(p, copy / p.relative_to(tree))
        took.append(str(p.relative_to(tree)))
assert {'sched.py', 'configref.py', 'pool/mkrun.py', 'common/lib.py', 'drivers/film.py', 'node/head.sh'} <= set(took), 'the copy lost programs: %s' % sorted(took)
for p in (tree / 'tools').glob('*.sh'):
    shutil.copyfile(p, copy / 'tools' / p.name)
for p in (tree / 'kit').glob('*/kit.json'):                     # the switches the optional kits declare
    (copy / 'kit' / p.parent.name).mkdir(parents=True)
    shutil.copyfile(p, copy / 'kit' / p.parent.name / 'kit.json')
shutil.copyfile(tree / 'docs' / 'CONFIG.md', copy / 'docs' / 'CONFIG.md')
written = configref.rows_of((copy / 'docs' / 'CONFIG.md').read_text())
run(sys.executable, copy / 'configref.py', '--update')         # "read by" and sections up to date; nothing else may change
before = (copy / 'docs' / 'CONFIG.md').read_text()
now = configref.rows_of(before)
assert set(now) == set(written) and all((now[k]['default'], now[k]['meaning'], now[k]['since']) == (written[k]['default'], written[k]['meaning'], written[k]['since'])
                                        for k in written), 'a refresh of a reference that passes the check changes no default, meaning or "since"'
said = run(sys.executable, copy / 'configref.py')
assert 'out of date' not in said, said[-600:]
(copy / 'newpkg.py').write_text(
    'import os\nimport lib\nCFG = {}\n\n\ndef f(cfg):\n    a = cfg.get("brand_new_key", 3)\n    b = lib.cfg("brand_new_shared", "x")\n'
    '    c = CFG["brand_new_must"]\n    return a, b, c, os.environ.get("PILOT_BRAND_NEW", "7")\n')
(copy / 'sched.py').write_text((copy / 'sched.py').read_text().replace('CFG = dict(', 'CFG = dict(brand_new_scene=[1, 2], ', 1))
said = run(sys.executable, copy / 'configref.py', ok=False)
for key in ('brand_new_key', 'brand_new_shared', 'brand_new_must', 'brand_new_scene', 'PILOT_BRAND_NEW'):
    assert 'not in the reference: ' in said and '`%s`' % key in said, (key, said[-1500:])
assert (copy / 'docs' / 'CONFIG.md').read_text() == before, 'a check writes nothing'
run(sys.executable, copy / 'configref.py', '--update')
said = run(sys.executable, copy / 'configref.py')
assert '0 differences, 5 without a meaning yet' in said, said[-600:]
after = (copy / 'docs' / 'CONFIG.md').read_text()
new_rows, old_rows = configref.rows_of(after), configref.rows_of(before)
assert set(new_rows) - set(old_rows) == {('config', 'brand_new_key'), ('config', 'brand_new_shared'), ('config', 'brand_new_must'),
                                         ('config', 'brand_new_scene'), ('env', 'PILOT_BRAND_NEW')}
assert all(new_rows[k] == old_rows[k] for k in old_rows), 'a refresh keeps every row that was there, word for word'
assert new_rows[('config', 'brand_new_scene')]['default'] == '[1, 2]' and new_rows[('config', 'brand_new_key')]['default'] == '3', new_rows[('config', 'brand_new_scene')]
assert new_rows[('config', 'brand_new_key')]['meaning'] == configref.NOT_YET
run(sys.executable, copy / 'configref.py', '--update')
assert (copy / 'docs' / 'CONFIG.md').read_text() == after, 'a second refresh changes nothing'
# a default changes in the code: the check says so, the refresh takes it over and keeps the meaning
(copy / 'newpkg.py').write_text((copy / 'newpkg.py').read_text().replace('"brand_new_key", 3', '"brand_new_key", 4'))
said = run(sys.executable, copy / 'configref.py', ok=False)
assert 'default of `brand_new_key` differs' in said, said[-600:]
doc = (copy / 'docs' / 'CONFIG.md').read_text()
line = next(ln for ln in doc.splitlines() if ln.startswith('| `brand_new_key` |'))
(copy / 'docs' / 'CONFIG.md').write_text(doc.replace(line, line.replace(configref.NOT_YET, 'a meaning written by hand')))
run(sys.executable, copy / 'configref.py', '--update')
r = configref.rows_of((copy / 'docs' / 'CONFIG.md').read_text())[('config', 'brand_new_key')]
assert r['default'] == '4' and r['meaning'] == 'a meaning written by hand', r
# the settings go away again: the check says so, and the refresh gives back the file as it was
os.rename(copy / 'newpkg.py', root / 'newpkg.py.aside')
(copy / 'sched.py').write_text((copy / 'sched.py').read_text().replace('CFG = dict(brand_new_scene=[1, 2], ', 'CFG = dict(', 1))
said = run(sys.executable, copy / 'configref.py', ok=False)
assert said.count('in the reference but read nowhere') == 5, said[-1200:]
run(sys.executable, copy / 'configref.py', '--update')
assert (copy / 'docs' / 'CONFIG.md').read_text() == before, 'the reference is a function of the programs and of what was written by hand'

# ---------------------------------------------------------------- 3. a run with a key that nothing reads is not made
pool = root / 'pool'
pool.mkdir()
said = run(sys.executable, c2vtree.find('mkrun.py', tree), pool, 'bad', '--no-auth', '--hi', '1', '--med', '1', '--config',
           json.dumps(dict(plan_reveiw='off', dp=2, scene_cfg=dict(shot_cand=3, dp=1))), ok=False)
assert 'plan_reveiw' in said and 'scene_cfg.shot_cand' in said and 'docs/CONFIG.md' in said and ' dp' not in said.split('reads:')[1], said
assert not (pool / 'bad').exists() and not (pool / 'runs.txt').exists(), 'nothing is made of a refused run'
run(sys.executable, c2vtree.find('mkrun.py', tree), pool, 'notobject', '--no-auth', '--config', '[1]', ok=False)
cfg = dict(plan_review='report', dp=2, reuse_set=True)
said = run(sys.executable, c2vtree.find('mkrun.py', tree), pool, 'good', '--no-auth', '--hi', '2', '--med', '3', '--config', json.dumps(cfg))
assert json.loads((pool / 'good' / 'config.json').read_text()) == cfg, 'config.json holds what the run sets, and no copied default'
assert (pool / 'good' / 'release.sha256').exists() and (pool / 'runs.txt').read_text() == str(pool / 'good') + '\n'
import homes
assert homes.left(pool / 'good', 'hi') == 2 and homes.left(pool / 'good', 'med') == 3
assert not list((pool / 'good').rglob('auth.json')), 'no login in a run made with --no-auth'
run(sys.executable, c2vtree.find('mkrun.py', tree), pool, 'through', '--no-auth', '--hi', '1', '--med', '1', '--hold', '--allow-unknown', '--config', '{"plan_reveiw": "off"}')
assert (pool / 'through' / 'config.json').exists() and 'through' not in (pool / 'runs.txt').read_text()

# ---------------------------------------------------------------- 4. the trial configs name only settings that are read
known = configref.known(tree)
configs = sorted((tree / 'trials').glob('short_*.json')) + [tree / 'trials' / 'dry.json']
assert len(configs) >= 3
for p in configs:
    c = json.loads(p.read_text())
    assert isinstance(c, dict) and not set(c) - known, (p.name, sorted(set(c) - known))
    if isinstance(c.get('scene'), str):
        assert c['scene'].startswith('@INSTALL@/'), p.name
        assert (tree / c['scene'][len('@INSTALL@/'):]).is_file(), (p.name, c['scene'])
print('launch_config: %d settings, reference agrees; refresh, refusal and trial configs checked' % len(found))
