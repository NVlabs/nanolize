# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A scene that continues a delivered one, and words that a lane printed on a shot of the delivered film. On a CPU
with stand-in sessions (see _revise.py). The delivered scene has two shots; its S2 (a harbour at dusk) carries a
caption that a blind vote kept, and the revision has a note for S1 only.

1. The revision asks S2 for the words it carried and names nothing else of it: no session, no lock, no print and no
   vote is made for S2, and the film of the continued scene plays the frames the delivered film played, byte for
   byte, from a copy in the run that is checked against the run's own plain frames.
2. Asked for other words, S2 is designed again as before (the delivered print is not taken).
3. The rule alone: a print over other plain frames, of another length, or with a changed picture is not taken.
The delivered run has the same bytes and times afterwards."""
import json
import shutil

from _revise import tree, root, scene, delivered, continued, tree_print, rj, sha, tasks

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lanerun
import lib

SAYS = 'Whitby harbour, 4 March'
base = root('revise_print')
src = delivered(base)

# the delivered print of S2, as the design lane leaves one: other pictures under the same numbers, each with a
# receipt that names its plain frame, the index the film reads, and the lane's record of the print
printed = src / 'lanes' / 'printed' / 'S2'
printed.mkdir(parents=True)
for f in range(2001, 2013):
    plate = src / 'farm/out' / ('%04d.png' % f)
    (printed / plate.name).write_bytes(plate.read_bytes() + b'words %d' % f)
    lib.write_json(printed / ('%04d.json' % f), dict(sha256=sha(printed / plate.name), plate_sha256=rj(plate.with_suffix('.json'))['sha256']))
lib.write_json(src / 'lanes' / 'kept.json', dict(S2=dict(dir=str(printed), says=SAYS, source='director')))
lib.write_json(src / 'lanes' / 'record.json', dict(design=dict(done=1.0, shots=dict(S2=dict(state='kept', trigger=dict(form='onpicture', says=SAYS, source='director'),
                                                                                     print=dict(dir=str(printed), fonts=['Label'], texts=[SAYS], task='gfxp_S2'))))))
before = tree_print(src)
NOTE = 'The shot is too dark: lift it by a third of a stop.\n'


def start(name, says):
    run = base / name
    cfg = continued(run, src, design='onpicture', design_info=[dict(form='onpicture', shot='S2', says=says, **{'from': 'director'})])
    rc, out = scene(run, cfg, notes=dict(S1=NOTE), votes={'*': ['after', 'tie']})
    return run, rc, out


# ---------------------------------------------------------------- 1. the same words on an untouched shot
run, rc, out = start('same', SAYS)
assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]
names = tasks(run)
assert not [n for n in names if 'S2' in n], 'a shot the revision did not name was worked on: %s' % [n for n in names if 'S2' in n]
assert [n for n in names if n.startswith('S1rv')], names
row = rj(run / 'lanes/record.json')['design']['shots']['S2']
mine = run / 'lanes' / 'delivered' / 'S2'
assert row['state'] == 'kept' and row['delivered'] == str(printed) and row['print']['dir'] == str(mine) and row['print']['fonts'] == ['Label'], row
assert rj(run / 'lanes/kept.json') == dict(S2=dict(dir=str(mine), says=SAYS, source='director'))
for f in range(2001, 2013):
    assert (mine / ('%04d.png' % f)).read_bytes() == (printed / ('%04d.png' % f)).read_bytes(), f
got = lanerun.checked_clip(run, 'S2', 2000, 12)
assert got == dict(dir=str(mine), graphics=dict(says=SAYS, asked_by='director')), got
assert rj(run / 'stage/5-revise.json')['revise']['S2']['why'] == 'no note', 'S2 was locked for its graphics'
assert 'carries "%s" as delivered: its 12 printed frames are taken over' % SAYS in (run / 'sched.log').read_text()
assert rj(run / 'lanes/LICENCES.json')['graphics']['S2']['says'] == SAYS
print('the same words on an untouched shot: no task for S2, and the film reads the 12 frames the delivered film played', flush=True)

# ---------------------------------------------------------------- 2. other words: designed again, as before
other, rc, out = start('other', 'Whitby harbour, 5 March')
names = tasks(other)
assert 'gfx_S2' in names and 'lock_S2dl' in names, names
assert not (other / 'lanes' / 'delivered').exists() and 'delivered' not in (rj(other / 'lanes/record.json')['design']['shots'].get('S2') or {})
print('other words on that shot: a design session is started for it, as before', flush=True)

# ---------------------------------------------------------------- 3. the rule alone
cfg = dict(adopt=str(src))
assert lanerun.delivered_print(run, cfg, 'S2', 2000, 12, SAYS)['dir'] == str(mine)
assert lanerun.delivered_print(run, cfg, 'S2', 2000, 12, SAYS + '.') == {} and lanerun.delivered_print(run, cfg, 'S1', 1000, 12, SAYS) == {}
assert lanerun.delivered_print(run, cfg, 'S2', 2000, 13, SAYS) == {}, 'a print of another length'
assert lanerun.delivered_print(run, dict(adopt=str(base / 'nowhere')), 'S2', 2000, 12, SAYS) == {}
twin = base / 'twin'                                 # the same run with another plain frame under one number
shutil.copytree(run / 'farm/out', twin / 'farm/out')
lib.write_json(twin / 'farm/out/2007.json', dict(rj(twin / 'farm/out/2007.json'), sha256='0' * 64))
assert lanerun.delivered_print(twin, cfg, 'S2', 2000, 12, SAYS) == {} and not (twin / 'lanes').exists(), 'a print over another plain frame'
assert tree_print(src) == before, 'the delivered run was changed'
print('revise_print ok')
