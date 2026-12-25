# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The farm of a scene that continues a delivered one, on a CPU with stand-in sessions (see _revise.py).

The plan keeps one group per shot, so that the pictures keep their numbers and the film is cut as always; only a
shot whose revision is kept has chunks, a price and frames to render. A delivered frame is admitted because it is
the picture the adoption record lists, and for no other reason: a frame that was changed, a frame exchanged
together with its receipt, a frame rendered here in the place of a delivered one, a delivered frame in the place of
a rendered one and a plan that was rewritten to fit are each refused. In the scheduler a refused frame does not
fail the scene: it waits, says how to go on, and goes on when the frame is copied again from the delivered scene."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from _revise import tree, root, scene, delivered, continued, tree_print, rj, sha, frames

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import farmprice
import gate

base = root('revise_farm')
src = delivered(base)
before = tree_print(src)
NOTE = dict(S1='Lift the exposure a little.')
VOTES = {'*': ['after', 'tie']}

run = base / 'run'
rc, out = scene(run, continued(run, src), notes=NOTE, votes=VOTES)
assert rc == 0 and (run / 'stage/7-film.json').exists(), out[-3000:]
plan = rj(run / 'farm/plan.json')
groups = plan['groups']
assert [bool(g.get('adopted')) for g in groups] == [False, True], groups
# what the queue, the price and the node supply see of it: the revised shot's frames and nothing else
todo = [json.loads(p.read_text()) for p in sorted((run / 'farm/todo').glob('*.json'))]
assert sorted(f for c in todo for f in c['frames']) == list(range(1001, 1013)) and all(c['group'] == [0, 'S1'] for c in todo), todo
price = rj(run / 'farm/price.json')
assert price['groups'][1]['chunks'][1] == 0 and price['groups'][1]['open_s'] == 0 and price['groups'][1]['published'] == 12, price['groups'][1]
assert price['groups'][0]['chunks'] == [0, len(todo)] and price['left_gpu_s'] == 0
assert farmprice.left_s(run / 'farm', plan, done=set()) == groups[0]['expect_s'] * 12, 'frames of a shot that is not rendered were counted as work'


def check(folder=None, groups=groups):
    try:
        evidence.farm(Path(folder or run / 'farm/out'), groups, [128, 72])
        return None
    except (ValueError, OSError) as e:           # a receipt that is gone is an error of the file system, not of the evidence
        return str(e)


assert check() is None


def trial(name):
    d = base / name
    shutil.copytree(run / 'farm/out', d)
    return d


def flip(p):
    raw = p.read_bytes()
    p.write_bytes(raw[:-20] + bytes([raw[-20] ^ 1]) + raw[-19:])


d = trial('changed')                                 # a delivered frame was changed
flip(d / '2007.png')
assert 'bad farm evidence' in check(d) and '2007' in check(d), check(d)
d = trial('exchanged')                               # ... and its receipt was written to fit
shutil.copyfile(d / '2003.png', d / '2007.png')
r = rj(d / '2007.json')
r['sha256'] = sha(d / '2007.png')
(d / '2007.json').write_text(json.dumps(r))
assert 'not the delivered frames of the adoption record' in check(d), check(d)
d = trial('rendered')                                # a frame rendered here in the place of a delivered one
r = rj(d / '2007.json')
r.pop('adopted_from')
(d / '2007.json').write_text(json.dumps(r))
assert 'taken over from a delivered scene or rendered here' in check(d), check(d)
d = trial('posing')                                  # a delivered frame in the place of one that was to be rendered
for ext in ('png', 'json'):
    shutil.copyfile(run / 'farm/delivered' / ('1004.' + ext), d / ('1004.' + ext))
# (its receipt names the file it was rendered from, or says that nobody here rendered it: either is enough)
assert ('bad farm evidence' in check(d) or 'taken over from a delivered scene or rendered here' in check(d)) and '1004' in check(d), check(d)
g = json.loads(json.dumps(groups))                   # the plan says the shot was adopted, the frames were rendered here
g[0]['adopted'] = dict(frames_sha256='0' * 64, source=str(src))
assert check(groups=g) is not None
d = trial('gone')
(d / '2012.json').unlink()
assert check(d) is not None


# ---- in the scheduler: the scene waits, says how to go on, and goes on when the frame is copied again
def waits(r, rc, out, word):
    b = rj(r / 'blocked.json')
    assert rc == gate.EXIT and b and b['stage'] == '6-farm' and word in b['reason'], (rc, b, out[-2500:])
    assert not (r / 'failed.flag').exists() and not (r / 'stage/7-film.json').exists()
    return b


r2 = base / 'changed-run'
rc, out = scene(r2, continued(r2, src), notes=NOTE, votes=VOTES, kill='before_6-farm')
assert rc == -9 and (r2 / 'farm/closed').exists() and not (r2 / 'stage/6-farm.json').exists(), out[-2000:]
flip(r2 / 'farm/out/2007.png')
rc, out = scene(r2)
b = waits(r2, rc, out, 'bad farm evidence')
assert any('adopt.py' in w for w in b['resume']), b['resume']
aside = r2 / 'aside'
aside.mkdir()
for ext in ('png', 'json'):
    (r2 / 'farm/out' / ('2007.' + ext)).rename(aside / ('2007.' + ext))
p = subprocess.run([sys.executable, '-B', str(c2vtree.find('adopt.py', tree)), str(r2)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
assert p.returncode == 0 and sha(r2 / 'farm/out/2007.png') == sha(src / 'farm/out/2007.png'), p.stdout
assert sorted(frames(r2, 'delivered')) == ['%04d.png' % f for f in range(1001, 1013)], 'the seed touched the frames that were set aside'
rc, out = scene(r2, resume=True)
assert rc == 0 and (r2 / 'stage/7-film.json').exists() and not (r2 / 'blocked.json').exists(), out[-3000:]

r3 = base / 'exchanged-run'                          # before the farm opens: the picture and its receipt exchanged
rc, out = scene(r3, continued(r3, src), notes=NOTE, votes=VOTES, kill='before_5-revise')
assert rc == -9 and not (r3 / 'farm/open').exists(), out[-2000:]
shutil.copyfile(r3 / 'farm/out/2003.png', r3 / 'farm/out/2007.png')
r = rj(r3 / 'farm/out/2007.json')
r['sha256'] = sha(r3 / 'farm/out/2007.png')
(r3 / 'farm/out/2007.json').write_text(json.dumps(r))
rc, out = scene(r3)
waits(r3, rc, out, 'not the delivered frames of the adoption record')
assert not (r3 / 'farm/closed').exists()

r4 = base / 'plan-run'                               # the plan rewritten to fit other frames
rc, out = scene(r4, continued(r4, src), notes=NOTE, votes=VOTES, kill='before_6-farm')
assert rc == -9, out[-2000:]
p4 = rj(r4 / 'farm/plan.json')
p4['groups'][1]['adopted']['frames_sha256'] = '0' * 64
(r4 / 'farm/plan.json').write_text(json.dumps(p4))
rc, out = scene(r4)
waits(r4, rc, out, 'farm plan changed')
assert tree_print(src) == before, 'the delivered run was changed'
print('revise_farm ok: the plan holds only the revised shot; five kinds of wrong frame refused; the scene waits and goes on after the frame is copied again')
