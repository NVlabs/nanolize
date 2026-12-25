# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A scene made by one session (mode "solo"): what the author's modules read travels to the lock. On a CPU with the
stand-in scene (_scene.py) and a stand-in author who keeps the words, the masks and the typeface of a title card
in folders beside its modules (_carry_plug.py).

1. The folders of the author's out/ are in the set with the modules, and every lock is given them under the same
   paths; the folders the kit's tools write, hidden folders and files in out/ itself are not taken; a folder with
   a link in it is left whole and named with the reason, in the set's record, in the stage's record and in the log.
2. An author who leaves modules only: the set has no record and is listed as it always was.
3. The rule alone (carry.py): a folder that would take the travelling files above the bound is left whole and named;
   a second call takes the same folders again; the folders passed over are the ones kit/build.py passes over when
   it builds in a fresh place."""
import json
import os
import subprocess
import sys

from _revise import tree, here, root, rj
import c2vtree  # noqa: E402,F401

import lib  # noqa: E402

base = root('solo_carry')


def scene(name, **env):
    run = base / name
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_carry_plug.py'), CONFIG=json.dumps(dict(mode='solo')), **env)
    env.pop('KILL', None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and not (run / 'blocked.json').exists() and not (run / 'failed.flag').exists(), (name, p.stdout[-4000:])
    return run


# ---------------------------------------------------------------- 1. the folders travel
run = scene('card')
out = run / 's/solo/work/out'
WANT = ['design/design.json', 'design/type/sizes.json', 'fonts/Face.ttf', 'masks/title.png']
locks = sorted(p.name for p in (run / 's').glob('lock_*s'))
assert len(locks) >= 2, locks
for name in locks:
    for rel in WANT:
        given = run / 's' / name / 'inputs/out' / rel
        assert given.is_file() and given.read_bytes() == (out / rel).read_bytes(), '%s was not given %s, which the author\'s modules read' % (name, rel)
    assert not (run / 's' / name / 'inputs/out/linked').exists() and not (run / 's' / name / 'inputs/out/preview/extra.png').exists()
import carry  # noqa: E402
rec = rj(run / 'set' / carry.NAME)
assert sorted(rec['files']) == WANT and [x['name'] for x in rec['left']] == ['linked'] and 'link' in rec['left'][0]['why'], rec
for rel in WANT:
    assert (run / 'set' / rel).read_bytes() == (out / rel).read_bytes(), rel
assert not any((run / 'set' / n).exists() for n in ('preview', 'check', '__pycache__', '.cache', 'notes.txt', 'linked')), sorted(p.name for p in (run / 'set').iterdir())
note = rj(run / 'stage/1-solo.json')['note']['carried']
assert note['files'] == WANT and note['left'] == rec['left'], note
log = (run / 'sched.log').read_text()
assert 'solo: 4 files in folders beside the modules travel with the set' in log and 'the folder linked (0.0 MB) is LEFT BEHIND' in log
print('solo: design/, fonts/ and masks/ of the author are in the set and in %d locks; the folder with a link is left and named' % len(locks), flush=True)

# ---------------------------------------------------------------- 2. modules only: as it always was
plain = scene('plain', CARRY='none')
assert not (plain / 'set' / carry.NAME).exists() and not [p for p in (plain / 'set').iterdir() if p.is_dir()]
assert 'carried' not in rj(plain / 'stage/1-solo.json')['note'] and 'travel with the set' not in (plain / 'sched.log').read_text()
assert all('/' not in rel.split('/', 1)[1] for _, rel in lib.files_of(plain / 'set')), 'a set without the record lists its own files only'
assert sorted(p.name for p in (plain / 'set').iterdir()) == sorted(p.name for p in (run / 'set').iterdir() if p.is_file() and p.name != carry.NAME)
print('solo, modules only: no record, the set and its list are as before', flush=True)

# ---------------------------------------------------------------- 3. the rule alone
src, dst, said = base / 'out', base / 'set', []
for rel, n in (('bake/cache.bin', 3 << 20), ('design/a.json', 10), ('zz/b.json', 10), ('views/v.png', 5), ('strips/s.png', 5), ('live/l.py', 5)):
    (src / rel).parent.mkdir(parents=True, exist_ok=True)
    (src / rel).write_bytes(b'\0' * n)
(dst / 'zz').mkdir(parents=True)                      # the set has a folder of that name already: it is not written into
got = carry.collect(src, dst, cap_mb=2, log=lambda *a: said.append(' '.join(map(str, a))))
assert sorted(got['files']) == ['design/a.json'] and got['bytes'] == 10, got
assert {x['name']: x['why'].split(',')[0][:40] for x in got['left']} == {'bake': 'with it the folders that travel would ha', 'zz': 'the set has something of that name'}, got['left']
assert 'sim_data_mb' in got['left'][0]['why'] and not (dst / 'bake').exists() and any('LEFT BEHIND' in s and 'bake' in s for s in said), (got, said)
assert carry.collect(src, dst, cap_mb=2, log=lambda *a: None) == got, 'a second call takes the same folders again'
assert [rel for _, rel in carry.files(dst)] == ['out/design/a.json'] and [rel for _, rel in lib.files_of(dst)] == ['out/' + carry.NAME, 'out/design/a.json']
assert carry.collect(src, base / 'set2', skip=('design',), cap_mb=0.000001, log=lambda *a: None)['files'] == {}, 'nothing fits: nothing is cut to fit'
assert repr(carry.SKIP_DIRS) in (tree / 'kit' / 'build.py').read_text(), 'carry.SKIP_DIRS is no longer the list of kit/build.py isolated()'
print('solo_carry ok')
