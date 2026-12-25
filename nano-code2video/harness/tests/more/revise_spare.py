# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The extra frames of a delivered scene's shots (`handle`) in a run that continues it, on a CPU with stand-in
sessions (see _revise.py). The delivered scene has two extra frames on each side of both shots; the film that was
cut from it may play them. The run that continues the scene takes them over with the shots' own frames, each with
a receipt that names the file it came from, and its record says how many. A shot whose delivered frames stand has
them in the farm's plan (`handle`), so that the film counts them as it did, and nothing of them is queued; the
delivered extra frames of the shot that is rendered again leave farm/out with its delivered frames. The delivered
scene is not touched."""
import json
import shutil
from pathlib import Path

from _revise import tree, root, scene, delivered, continued, tree_print, rj, sha

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import farmprice

base = root('revise_spare')
src = delivered(base)
plan = rj(src / 'farm/plan.json')
for gi, g in enumerate(plan['groups']):              # as the farm leaves extra frames: pictures beside the shot's own, a receipt each, `handle` in the plan
    g['handle'] = 2
    for fid in farmprice.handle_ids((gi + 1) * 1000, 12, 2):
        shutil.copyfile(src / 'farm/out' / ('%04d.png' % ((gi + 1) * 1000 + 1)), src / 'farm/out' / ('%04d.png' % fid))
        with open(src / 'farm/out' / ('%04d.png' % fid), 'ab') as f:
            f.write(b'extra frame %d' % fid)         # (other bytes for each, so that one can be told from the next)
        rec = dict(rj(src / 'farm/out' / ('%04d.json' % ((gi + 1) * 1000 + 1))), frame=fid, f=fid - (gi + 1) * 1000, handle=True)
        rec['sha256'] = sha(src / 'farm/out' / ('%04d.png' % fid))
        (src / 'farm/out' / ('%04d.json' % fid)).write_text(json.dumps(rec))
(src / 'farm/out' / '2015.png').write_bytes((src / 'farm/out' / '2014.png').read_bytes())      # a third one after S2 and none before it: it does not count
(src / 'farm/plan.json').write_text(json.dumps(plan))
before = tree_print(src)

run = base / 'run'
rc, out = scene(run, continued(run, src), notes=dict(S1='Lift the exposure a little.'), votes={'*': ['after', 'tie']})
assert rc == 0 and (run / 'stage/7-film.json').exists(), out[-3000:]
rec = rj(run / 'adopt/record.json')
assert rec['shots']['S1'].get('handle') == 2 and rec['shots']['S2'].get('handle') == 2 and not any('handle' in x for x in rec['left']), (rec['shots']['S2'], rec['left'])
groups = rj(run / 'farm/plan.json')['groups']
assert [bool(g.get('adopted')) for g in groups] == [False, True] and groups[1].get('handle') == 2 and not groups[0].get('handle'), groups
# the shot whose delivered frames stand: its extra frames are the delivered pictures, with receipts, and nobody renders them
for fid in (1999, 2000, 2013, 2014):
    got = rj(run / 'farm/out' / ('%04d.json' % fid))
    assert got and got['adopted_from'] == str(src / 'farm/out' / ('%04d.png' % fid)) and got['f'] == fid - 2000 and got['shot'] == 'S2', got
    assert sha(run / 'farm/out' / ('%04d.png' % fid)) == got['sha256'] == sha(src / 'farm/out' / ('%04d.png' % fid))
assert not (run / 'farm/out' / '2015.png').exists()
late = [json.loads(p.read_text()) for d in ('late', 'stale', 'todo') for p in sorted((run / 'farm' / d).glob('*')) if p.is_file()]
assert not any(c.get('handle') for c in late), late
assert evidence.farm(run / 'farm/out', groups, [128, 72])
# the shot that was rendered again: its delivered extra frames left with its delivered frames
for fid in (999, 1000, 1013, 1014):
    assert not (run / 'farm/out' / ('%04d.png' % fid)).exists() and sha(run / 'farm/delivered' / ('%04d.png' % fid)) == sha(src / 'farm/out' / ('%04d.png' % fid)), fid
assert len(list((run / 'farm/out').glob('*.png'))) == 24 + 4, sorted(p.name for p in (run / 'farm/out').glob('*.png'))
assert tree_print(src) == before, 'the delivered scene was touched'
print('revise_spare ok')
