# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run without `adopt` is the run it was before a scene could be continued, on a CPU with stand-in sessions.

The same stand-in scene is made three times: twice by this tree and once by a copy of it from which the package is
taken away: adopt.py, the revise role, its judge text and schema are gone, and revise.py is a stand-in whose only
answers are "no" (`on`, `stands`); any other call into it fails the scene. A run without the key therefore reads
no file of the package and calls nothing of it, or the copy would fail.

Compared are the task list, every task as it was handed out (kind, clock, command, files, the whole prompt), the
stage records, the farm plan, the frames and the record files. Two runs of one tree differ in times and nothing
else; whatever differs between them is measured first (the first two runs) and the copy may differ from this tree
in exactly those places. The choices of the scene are compared outright.

When the job shows the install this tree was cut from at ~/work/master (BOX_RO="<install>:master"), a fourth run is
made by that install's own scheduler and driver and compared the same way: byte for byte the same run. And when
that install can continue a delivered scene itself, a scene with notes that use nothing newer than it knows (no
fallback part, the default config) is continued by both and compared the same way: what a tree adds to the
revision of a scene changes nothing for a note that does not ask for it."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from _revise import tree, here, root, rj, sha, tasks, snapshot, leaves, differ, beyond, scene, delivered, continued
import c2vtree  # noqa: E402

base = root('revise_off')
bare = base / 'tree-without'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
for rel in ('drivers/adopt.py', 'roles/REVISE.md', 'judge/REVISEJ.md', 'judge/revisej_schema.json'):
    assert (bare / rel).is_file(), rel
    (bare / rel).unlink()
c2vtree.find('revise.py', bare).write_text('''"""Stand-in of a test: the package is not there."""


class Revise:
    def __init__(self, ns):
        pass

    def on(self):
        return False

    def stands(self, f):
        return False

    def __getattr__(self, name):
        raise AssertionError('revise.%s was used by a run that continues nothing' % name)
''')
CONFIG = dict(farm_frames=None)                      # the whole stand-in scene, with every frame and the film


def make(t, name):
    run = base / name
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(CONFIG))
    for k in ('KILL', 'PLUG'):
        env.pop(k, None)
    p = subprocess.run([sys.executable, '-Bu', str(t / 'tests/more/_scene.py'), str(t), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and (run / 'stage/7-film.json').exists(), (name, p.stdout[-3000:])
    return run


def picks(run):
    st = lambda n: rj(run / 'stage' / (n + '.json'))
    lk, sh, fx, fin = st('3-look'), st('4-shots'), st('5-fix'), st('5b-look')
    plan = rj(run / 'farm/plan.json')
    return dict(look=lk['winner'], accepted=sh['accepted'], hero=[sh['hero'].get('winner'), sh['hero'].get('outcome')],
                shots={sid: r['winner'] for sid, r in sh['shots'].items()}, fix={sid: [f['version'], f.get('fixed'), f.get('fix')] for sid, f in fx['shots'].items()},
                finish={sid: v['winner'] for sid, v in fin['look'].items()},
                farm=[[g['sid'], g['version'], os.path.relpath(g['blend'], run), g.get('pick'), sorted(g)] for g in plan['groups']], tasks=tasks(run))


one, two, three = make(tree, 'one'), make(tree, 'two'), make(bare, 'bare')
a, b, c = snapshot(one, tree), snapshot(two, tree), snapshot(three, bare)
noise = differ(a, b)
n = len(dict(leaves(a)))
assert len(a['tasks']) > 60 and len(a['prompts']) > 40 and n > 3000, (len(a['tasks']), len(a['prompts']), n)
assert len(noise) < n / 5, 'two runs of the same tree differ in %d of %d places: nothing can be told from that' % (len(noise), n)
# (the digest of a task's question covers the run's own paths: it differs between two runs and says nothing here; the
# prompt, the command and the files it is taken from are compared themselves)
loud = sorted(k for k in noise if k[0] == 'prompts' or k[-1] in ('cmd', 'kind', 'ngpu'))
assert not loud, 'two runs of the same tree differ in what was asked: %s' % loud[:8]
extra = beyond(a, c, noise)
assert not extra, 'a run without `adopt` differs with and without the package in %d places, the first: %s' % (len(extra), extra[:8])
assert picks(one) == picks(two) == picks(three), 'the choices differ'
assert any(v[1] for v in picks(one)['fix'].values()) and all('adopted' not in g[4] for g in picks(one)['farm'])
# The install this tree was cut from, when the job shows it (BOX_RO="<install>:master" before tools/job.sh tests/ck.sh): the
# same scene made by its scheduler and its own stand-in driver must be the same run, value for value.
master, runs = Path.home() / 'work' / 'master', [one, two, three]
if (master / 'sched.py').is_file():
    four = make(master, 'master')
    d = snapshot(four, master)
    extra = beyond(a, d, noise)
    assert not extra, 'a run without `adopt` differs from the same run of the install at %s in %d places, the first: %s' % (master, len(extra), extra[:8])
    assert picks(four) == picks(one), 'the choices differ from those of the install'
    runs.append(four)
    print('compared with the install at ~/work/master: the same tasks, prompts, records and frames', flush=True)
if c2vtree.has('revise.py', master) and (master / 'tests/more/_revise_plug.py').is_file():
    src = delivered(base)
    NOTES = dict(S1='candidates: 2\n\nThe shot is too dark: lift it by a third of a stop.\n', S2='stage: motion\n\nThe box should turn faster, towards the camera.\n')
    VOTES = {'S1rva': ['after', 'tie'], 'S1rvb': ['after', 'before'], 'S2rva': ['before', 'tie']}
    snaps = []
    for name, by in (('continued', None), ('continued2', None), ('continued-master', master)):
        r = base / name
        rc, out = scene(r, continued(r, src), notes=NOTES, votes=VOTES, by=by)
        assert rc == 0 and (r / 'stop.flag').exists() and (r / 'stage/7-film.json').exists() and rj(r / 'revise.json')['revised'] == ['S1'], (name, out[-3000:])
        snaps.append(snapshot(r, by or tree))
    x, y, z = snaps
    quiet = differ(x, y)
    m = len(dict(leaves(x)))
    assert len(x['tasks']) > 25 and m > 1000 and len(quiet) < m / 5, (len(x['tasks']), m, len(quiet))
    assert x['prompts'] == y['prompts'] == z['prompts'] and sorted(x['tasks']) == sorted(z['tasks']), 'a continued scene asks something else than the install at %s' % master
    extra = beyond(x, z, quiet)
    assert not extra, 'a continued scene differs from the same run of the install at %s in %d places, the first: %s' % (master, len(extra), extra[:8])
    print('a continued scene (two notes, one kept): the same %d tasks, prompts and %d values as the install at ~/work/master makes' % (len(x['tasks']), m), flush=True)
for run in runs:
    assert not (run / 'adopt').exists() and not (run / 'revise.json').exists() and not (run / 'farm/delivered').exists() and not (run / 'stage/0-adopt.json').exists()
    assert not [r for r in (rj(run / 'farm/out/1001.json'),) if 'adopted_from' in r]
print('revise_off ok: %d tasks, %d prompts and %d compared values; %d differ between two runs of this tree (times), none more without the package' % (
    len(a['tasks']), len(a['prompts']), n, len(noise)))
