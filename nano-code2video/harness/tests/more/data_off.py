# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A scene whose config has no `data` is the scene it was before motion could come from data, on a CPU with stand-in
sessions.

The same stand-in scene is made three times: twice by this tree and once by a copy of it from which the package is
taken away: kit/channels.py, the card, the role of the simulation session and the addition to AGENTS.md are gone,
the parts tagged DATA are cut out of the role texts and SCENE.md, and simlane.py is a stand-in that answers at
every place the scheduler calls it with what the scheduler did there before (the kit's build.py, the list as it
is, nothing); any other call into it fails the scene. A run without the key therefore reads no file of the package.

Compared are the task list, every task as it was handed out (kind, clock, command, files with their digests, the
whole prompt), the stage records, the farm plan, the frames and the record files. Two runs of one tree differ in
times and nothing else; what differs between them is measured first and the copy may differ from this tree in
exactly those places.

When the job shows the tree this one was cut from at ~/work/master (BOX_RO="<that tree>:master" before sbatch
tests/ck.sh), a fourth run is made by that tree's own scheduler and driver and compared the same way."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from _revise import tree, root, rj, snapshot, leaves, differ, beyond
import c2vtree  # noqa: E402

STANDIN = '''"""Stand-in of a test: the package is not there. Each answer is what the scheduler did at this place before."""
from pathlib import Path


def files(folder, rel='out'):
    return []


def agents(kit):
    return ''


def finish_ok(rep, lock_out):
    return True


class Sim:
    def __init__(self, ns):
        self.ns = ns

    def on(self):
        return False

    def hides(self, card):
        return False

    def fills(self):
        return {}

    def build(self):
        return self.ns['KITX'] / 'build.py'

    def seed(self, hand):
        return hand

    def place(self, dst, rel):
        return Path(dst) / Path(rel).name

    def choose(self):
        return {}

    result = solo = choose

    def contract(self, raw, taken, con):
        assert not (isinstance(raw, dict) and raw.get('data')), 'a contract with the block in a scene without the package'

    def startup(self, *a):
        return None

    take = start = hold = eligible = gate = startup

    def __getattr__(self, name):
        raise AssertionError('simlane.Sim.%s was used by a scene without `data`' % name)
'''
base = root('data_off')
bare = base / 'tree-without'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
for rel in ('kit/channels.py', 'kit/cards/data.md', 'kit/AGENTS_DATA.md', 'roles/SIM.md'):
    assert (bare / rel).is_file(), rel
    (bare / rel).unlink()
cut = []
for p in sorted((bare / 'roles').glob('*.md')) + [bare / 'SCENE.md']:
    text = p.read_text()
    new = re.sub(r'<!--DATA-->\n?(.*?)<!--/DATA-->\n?', '', text, flags=re.S)
    assert '<!--DATA-->' not in new and '<!--/DATA-->' not in new, p.name
    if new != text:
        p.write_text(new)
        cut.append(p.name)
assert len(cut) == 13 and 'OWNER.md' in cut, cut               # the repair author's reminder goes with the other twelve
c2vtree.find('simlane.py', bare).write_text(STANDIN)
CONFIG = dict(farm_frames=None)                      # the whole stand-in scene, with every frame and the film


def make(t, name):
    run = base / name
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(CONFIG))
    for k in ('KILL', 'PLUG', 'DATA_CASE'):
        env.pop(k, None)
    p = subprocess.run([sys.executable, '-Bu', str(t / 'tests/more/_scene.py'), str(t), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and (run / 'stage/7-film.json').exists(), (name, p.stdout[-3000:])
    return run


one, two, three = make(tree, 'one'), make(tree, 'two'), make(bare, 'bare')
a, b, c = snapshot(one, tree), snapshot(two, tree), snapshot(three, bare)
noise = differ(a, b)
n = len(dict(leaves(a)))
assert len(a['tasks']) > 60 and len(a['prompts']) > 40 and n > 3000, (len(a['tasks']), len(a['prompts']), n)
assert len(noise) < n / 5, 'two runs of the same tree differ in %d of %d places: nothing can be told from that' % (len(noise), n)
loud = sorted(k for k in noise if k[0] == 'prompts' or k[-1] in ('cmd', 'kind', 'ngpu'))
assert not loud, 'two runs of the same tree differ in what was asked: %s' % loud[:8]
extra = beyond(a, c, noise)
assert not extra, 'a scene without `data` differs with and without the package in %d places, the first: %s' % (len(extra), extra[:8])
assert a['prompts'] == c['prompts'] and sorted(a['tasks']) == sorted(c['tasks'])
runs = [one, two, three]
master = Path.home() / 'work' / 'master'
if (master / 'sched.py').is_file():
    four = make(master, 'master')
    d = snapshot(four, master)
    extra = beyond(a, d, noise)
    assert not extra, 'a scene without `data` differs from the same scene of the tree at %s in %d places, the first: %s' % (master, len(extra), extra[:8])
    assert a['prompts'] == d['prompts'] and sorted(a['tasks']) == sorted(d['tasks'])
    runs.append(four)
    print('compared with the tree at ~/work/master (%s simlane.py): the same tasks, prompts, files, records and frames'
          % ('it has a' if c2vtree.has('simlane.py', master) else 'it has no'), flush=True)
sys.path.insert(0, str(tree))
import camkind  # noqa: E402
with camkind.build(tree / 'kit', False) as plain:     # what a run without `camera_kind` is handed: the kit's script without the camera's sections
    handed = plain.read_bytes()
for run in runs:
    assert not (run / 'data').exists() and not (run / 'hand/data').exists() and not (run / 'set/data').exists() and not (run / 'hand/simulate.py').exists()
    assert not list((run / 'tasks').glob('sim*.json')) and 'data' not in rj(run / 'hand/contracts.json') and 'data' not in rj(run / 'stage/2-build.json')
    assert (run / 'hand/build.py').read_bytes() == handed
    assert 'simulation' not in (run / 'sched.log').read_text()
    assert not [p for p in (run / 's').glob('*/PROMPT.md') if 'data.md' in p.read_text() or 'simulate.py' in p.read_text()]
print('data_off ok: %d tasks, %d prompts and %d compared values; %d differ between two runs of this tree (times), none more without the package' % (
    len(a['tasks']), len(a['prompts']), n, len(noise)))
