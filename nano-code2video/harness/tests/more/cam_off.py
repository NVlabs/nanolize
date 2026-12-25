# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run without `camera_kind` is the run it was before a shot could be filmed by a small camera, on a CPU with
stand-in sessions; and a run with the key asks for the camera in the right places and adds no task.

The same stand-in scene is made three times: twice by this tree and once by a copy of it from which the package is
taken away: kit/camlike.py, kit/cammount.py and the card are gone, and camkind.py is a stand-in that answers "off"
and fails on anything else. A run without the key therefore reads no file of the package, or the copy would fail.
Compared are the task list, every task as it was handed out (kind, clock, command, files, the whole prompt), the
stage records, the farm plan, the frames and the record files; two runs of one tree differ in times and nothing
else, and the copy may differ from this tree in exactly those places.

When the job shows the install this tree was cut from at ~/work/master (BOX_RO="<install>:master"), a fourth run is
made by that install's own scheduler and driver and compared without exceptions for kit programs or question hashes.

Then the key: with a kind's name every shot of the contract is filmed by it, its aperture is protected, the lead,
the lighting session and the sessions of each shot are told, and the card is listed; with "lead" only the lead is
told, because the stand-in lead names no camera. The task list is the one of the run without the key."""
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from _revise import tree, root, rj, sha, tasks, snapshot, leaves, differ, beyond

sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import camkind  # noqa: E402

base = root('cam_off')
bare = base / 'tree-without'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
for rel in ('kit/camlike.py', 'kit/cammount.py', 'kit/cards/camlike.md'):
    assert (bare / rel).is_file(), rel
    (bare / rel).unlink()
with camkind.build(tree / 'kit', False) as script:
    shutil.copyfile(script, bare / 'kit/build.py')
c2vtree.find('camkind.py', bare).write_text('''"""Stand-in of a test: the package is not there."""
from contextlib import contextmanager
CARD = 'camlike.md'


@contextmanager
def build(kit, enabled):
    assert not enabled
    yield kit / 'build.py'


def mode(cfg):
    assert not (cfg or {}).get('camera_kind')
    return None


def hidden(card, cfg):
    return False


def shot_row(raw, row, cfg):
    return None


def note(role, contract, kw=None, cfg=None):
    return ''


def __getattr__(name):
    raise AssertionError('camkind.%s was used by a run without a small camera' % name)
''')
CONFIG = dict(farm_frames=None)                      # the whole stand-in scene, with every frame and the film


def make(t, name, **more):
    run = base / name
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(dict(CONFIG, **more)))
    for k in ('KILL', 'PLUG'):
        env.pop(k, None)
    p = subprocess.run([sys.executable, '-Bu', str(t / 'tests/more/_scene.py'), str(t), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and (run / 'stage/7-film.json').exists(), (name, p.stdout[-3000:])
    return run


def plain(name):
    """A task's name without the fingerprint a few names end in (it follows the text the task is about)."""
    return re.sub(r'_[0-9a-f]{8}$', '', name)


def named(run):
    return sorted(plain(t) for t in tasks(run))


def prompts(run):
    return {plain(p.parent.name): p.read_text() for p in sorted((run / 's').glob('*/PROMPT.md'))}


one, two, three = make(tree, 'one'), make(tree, 'two'), make(bare, 'bare')
a, b, c = snapshot(one, tree), snapshot(two, tree), snapshot(three, bare)
noise = differ(a, b)
n = len(dict(leaves(a)))
assert len(a['tasks']) > 60 and len(a['prompts']) > 40 and n > 3000, (len(a['tasks']), len(a['prompts']), n)
assert len(noise) < n / 5, 'two runs of the same tree differ in %d of %d places: nothing can be told from that' % (len(noise), n)
loud = sorted(k for k in noise if k[0] == 'prompts' or k[-1] in ('cmd', 'kind', 'ngpu'))
assert not loud, 'two runs of the same tree differ in what was asked: %s' % loud[:8]
extra = beyond(a, c, noise)
assert not extra, 'a run without `camera_kind` differs with and without the package in %d places, the first: %s' % (len(extra), extra[:8])
assert a['prompts'] == c['prompts'] and sorted(a['tasks']) == sorted(c['tasks'])
off = prompts(one)
for word in ('camlike', 'camera_kind', 'small camera', 'cammount'):
    assert not [k for k, v in off.items() if word in v], 'a run without the key speaks of %r' % word
assert all('camera_kind' not in s and 'aperture' not in (s.get('protect') or []) for s in rj(one / 'hand/contracts.json')['shots'])
master = Path.home() / 'work' / 'master'
if (master / 'sched.py').is_file():
    four = make(master, 'master')
    d = snapshot(four, master)
    extra = beyond(a, d, noise)
    assert not extra, 'a run without `camera_kind` differs from the same run of the install at %s in %d places, the first: %s' % (master, len(extra), extra[:40])
    assert a['prompts'] == d['prompts'] and sorted(a['tasks']) == sorted(d['tasks'])
    print('compared with the install at ~/work/master: the same tasks, prompts, records and frames, the programs handed out and the fingerprints of what was asked included', flush=True)

# ---------------------------------------------------------------- the key
on = make(tree, 'on', camera_kind='action')
shots = rj(on / 'hand/contracts.json')['shots']
assert shots and all(s.get('camera_kind') == 'action' and 'aperture' in s['protect'] for s in shots), shots
assert all(s.get('camera_kind') == 'action' for s in rj(on / 'set/contracts.json')['shots']), 'the build and the lock do not get the contract field'
assert named(on) == named(one), 'a small camera adds or drops a task: %s' % sorted(set(named(on)) ^ set(named(one)))
told = prompts(on)
assert set(told) == set(off)
lead = [k for k, v in told.items() if 'This scene is filmed by a small camera' in v]
shot = [k for k, v in told.items() if 'This shot is filmed by a small camera' in v]
light = [k for k, v in told.items() if 'Shots filmed by a small camera' in v]
assert lead and len(shot) >= len(shots) and light and not set(lead) & set(shot), (lead, shot, light)
for k in shot:
    sid = next(s['id'] for s in shots if '`shot_%s.py`' % s['id'].lower() in told[k].split('This shot is filmed by a small camera')[1])
    assert '"camera_kind": "action"' in told[k] and 'camlike.apply(scene, scene.camera, "action", ...)' in told[k] and sid
changed = [k for k in told if told[k] != off[k]]
assert all('cards/camlike.md' in told[k] for k in lead + shot + light)
listed = [k for k in told if '`camlike.md`' in told[k]]
assert listed and set(lead + shot + light) <= set(changed), 'the card is listed where the cards are listed, and who is told is told'
WORDS = ('camlike', 'camera_kind', 'aperture', 'small camera')
odd = []
for k in changed:                                    # every place where a prompt differs is a place that now speaks of the camera; nothing else moved
    x, y = off[k].split('\n'), told[k].split('\n')
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        if op != 'equal' and not any(w in line for line in y[j1:j2] for w in WORDS):
            odd.append((k, op, x[i1:i2][:2], y[j1:j2][:2]))
assert not odd, 'prompts of a run with the key differ in %d places that do not speak of the camera, the first: %s' % (len(odd), odd[:3])
looks = [t for t in (json.dumps(rj(p)) for p in sorted((on / 'tasks').glob('*.json'))) if 'lookpass.py' in t]
assert all('aperture' in t for t in looks), 'a finish of a shot with a small camera may open its stop'
print('with camera_kind=action: %d prompts differ, %d of them told (%d lead, %d shot, %d scene), %d finishes, all with the aperture protected'
      % (len(changed), len(lead + shot + light), len(lead), len(shot), len(light), len(looks)), flush=True)

asked = make(tree, 'asked', camera_kind='lead')
assert all('camera_kind' not in s for s in rj(asked / 'hand/contracts.json')['shots']), 'a shot got a camera the lead did not name'
told = prompts(asked)
assert [k for k, v in told.items() if 'A shot may be filmed by a small camera' in v] == lead
assert not [k for k, v in told.items() if 'This shot is filmed by a small camera' in v or 'Shots filmed by a small camera' in v]
assert named(asked) == named(one)

# what the scheduler keeps of a lead's own words
s = dict(camera_kind='lead')
for raw, want in ((dict(camera_kind='Dash'), 'dash'), (dict(camera_kind=' phone '), 'phone'), (dict(camera_kind='film'), None), (dict(camera_kind=7), None),
                  (dict(), None), (dict(camera_kind='none'), None)):
    row = dict(id='S1')
    camkind.shot_row(raw, row, s)
    assert row.get('camera_kind') == want and (row.get('protect') == ['aperture']) == bool(want), (raw, row)
    assert row.get('lens_mm') == (float(camkind.LENS[want]) if want else None), 'a shot without a lens gets the lens of its camera'
row = dict(id='S1', protect=['camera.data.shift_x', 'aperture'], lens_mm=24.0)
camkind.shot_row(dict(camera_kind='none'), row, dict(camera_kind='security'))
assert 'camera_kind' not in row and row['protect'] == ['camera.data.shift_x', 'aperture'], 'a shot the lead takes out stays a film camera'
camkind.shot_row(dict(), row, dict(camera_kind='security'))
assert row['camera_kind'] == 'security' and row['protect'] == ['camera.data.shift_x', 'aperture'] and row['lens_mm'] == 24.0, 'the lead\'s lens stays'
row = dict(id='S1')
camkind.shot_row(dict(camera_kind='action'), row, {})
assert row == dict(id='S1') and camkind.note('LEAD.md', {}, {}, {}) == '' and not camkind.hidden('lens.md', {}) and camkind.hidden('camlike.md', {})
assert camkind.mode(dict(camera_kind='lead')) == 'lead' and camkind.mode({}) is None and not camkind.hidden('camlike.md', dict(camera_kind='lead'))
for bad in ('film', 'Action', 3, True, ['action']):
    try:
        camkind.mode(dict(camera_kind=bad))
        raise SystemExit('the config took camera_kind = %r' % (bad,))
    except ValueError:
        pass
print('cam_off ok: %d tasks, %d prompts and %d compared values; %d differ between two runs of this tree (times), none more without the package; '
      'with the key %d prompts change' % (len(a['tasks']), len(a['prompts']), n, len(noise), len(changed)))
