# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The proof run in a scene, where a report could speak for another question (review of 035aea5, B2, M2, M3, M4).

    python proof_replay.py TREE        exit 0 = pass        (the scheduler's own functions on a made-up run; no session, no Blender)

1. `proof` off: the prompts of a team scene and of a solo scene are byte for byte what they are without the card,
   also when `must_cards` names proof.md; a card of that name in another kit, which is not this package's, stays.
2. The task gets the run's kit. A task that is still in the queue when the scene has ended is `not started`, and
   the note says which command makes the report.
3. Only a published answer of the task as it was asked is read: not a work folder before its end, not a summary
   that disagrees with its report, not after the data changed, not another generation, not after the contract
   changed (then the old report is set aside and nothing says `done`).
4. A redo from the farm takes the proof away with the farm it spoke of."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *
import proofrun

s = module()
s.CFG.pop('proof', None)
s.CFG['must_cards'] = ['motion.md']
team, solo = s.scene(), s.scene(False)                     # what a scene without this package asks: no such card is in its kit
assert 'motion.md' in team and 'proof.md' not in team and 'proof.md' not in solo
s.CFG.update(proof=False, must_cards=['motion.md', 'proof.md'])
assert s.scene() == team and s.scene(False) == solo, 'off: the prompts differ'
s.CFG.pop('proof')
assert s.scene() == team and s.scene(False) == solo, 'absent: the prompts differ'
s.CFG.update(proof=True)
assert s.scene().count('`~/kit/cards/proof.md`') == 1 and len(s.scene()) > len(team)       # on: the card every session must read is named
s.CFG.update(proof=False)
other = root / 'other'
(other / 'cards').mkdir(parents=True)
(other / 'cards/proof.md').write_text('# Card: provenance of an exhibit')
s.KITX = other
assert 'provenance of an exhibit' in s.scene()

cfg = dict(proof=True, kit=str(kit()))
# Pin this fixture's own override as a production run would.
write(run / 'config.json', cfg)
(run / 'release.sha256').unlink()
pin(run)
hand = run / 'hand/contracts.json'
write(hand, dict(data=dict(channels=[]), shots=[dict(id='S1', frames=12)]))
write(run / 'stage/5-fix.json', dict(_end=1., shots=dict(S1=dict(blend=str(run / 'set/scene_s1.blend')))))
data = run / 'set/data'
data.mkdir()
channels = data / 'channels.npz'
channels.write_bytes(b'first')
(data / 'events.jsonl').write_text('')
write(data / 'META.json', dict(program='simulate.py'))
prog = run / 'set/simulate.py'
prog.write_text('pass\n')
used = proofrun._proofs(cfg).bytes_used(data, prog)
write(run / 'stage/6-farm.json', dict(_end=2.))
begin = lambda: proofrun.begin(run, run / 'farm', hand, cfg)
assert begin() == 'proof_scene'
j = run / 'tasks/proof_scene.json'
t = lib.read_json(j)
assert t.get('kit') == cfg['kit']
todo = run / 'q/todo/c_proof_scene.json'
todo.unlink()  # died between journaling and queueing
assert begin() == 'proof_scene' and todo.is_file()
(run / 'stop.flag').touch()
assert proofrun.collect(run, cfg)['state'] == 'not started'
(run / 'stop.flag').unlink()
todo.unlink()
d = run / 's/proof_scene'
shutil.copytree(d / 'inputs', d / 'gen')
(d / 'work').unlink()
(d / 'work').symlink_to('gen')
out = d / 'gen/out'
(out / 'PROOF.md').write_text('old')
write(out / 'proof.json', dict(ok=True, tests=1, failed=[], results=[]))
write(out / 'done.json', dict(ok=True, tests=1, failed=[], bytes=used))
assert proofrun.collect(run, cfg)['state'] == 'late'  # work link visible before publication of q/done
record(d)
assert proofrun.collect(run, cfg)['state'] == 'done'
write(out / 'done.json', dict(ok=True, tests=0, failed=[]))
assert proofrun.collect(run, cfg)['state'] == 'invalid'
write(out / 'done.json', dict(ok=True, tests=1, failed=[], bytes=used))
assert proofrun.collect(run, cfg)['state'] == 'done'
channels.write_bytes(b'second')
assert proofrun.collect(run, cfg)['state'] == 'invalid'
channels.write_bytes(b'first')
assert proofrun.collect(run, cfg)['state'] == 'done'
write(run / 'q/done/proof_scene.json', dict(record(d), generation='other'))
assert proofrun.collect(run, cfg)['state'] == 'invalid'
record(d)
assert proofrun.collect(run, cfg)['state'] == 'done'
write(hand, dict(data=dict(channels=[]), shots=[], proof=dict(ranges=[dict(channel='x', min=1)])))
assert begin() is None
assert proofrun.collect(run, cfg)['state'] == 'invalid'
assert not todo.exists() and not (run / 'proof/PROOF.md').exists()
assert proofrun.main([str(run), '--collect']) != 0
assert lib.read_json(j) == t
(run / 'stop.flag').touch()
import shutil                                        # the film alone is cut again: the proof spoke of the old cut and goes with it, a long take's reel stays
again = run.parent / (run.name + '-film')
shutil.copytree(run, again, symlinks=True)
(again / 'dailies').mkdir(exist_ok=True)
(again / 'dailies/reel_S1.mp4').write_bytes(b'reel')
subprocess.run([sys.executable, tree / 'redo.py', again, '--from', '7-film'], check=True)
assert not (again / 'proof').exists() and list(again.glob('redo-*/proof/state.json')) and not (again / 'tasks/proof_scene.json').exists()
assert list(again.glob('redo-*/tasks/proof_scene.json')) and (again / 'dailies/reel_S1.mp4').exists() and not list(again.glob('redo-*/dailies/*'))
subprocess.run([sys.executable, tree / 'redo.py', run, '--from', '6-farm'], check=True)
assert not (run / 'proof').exists() and list(run.glob('redo-*/proof/state.json'))
print('PASS')
