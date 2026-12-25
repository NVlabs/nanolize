# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film that stopped to wait for scenes says so like a scene does (marker with stage, reason and ways to go on,
one line in the pool's alarm log), and it goes on by itself when the scene it waited for is released with gate.py
or taken back with redo.py. Before, the scene ended and the film was never cut until somebody released it too."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _film import *
import gate

f, show, sc = film_run([[8], [8]])
lib.init = lambda *args: None
A, B = root / 'A', root / 'B'
(root / 'runs.txt').write_text(''.join(str(p) + '\n' for p in (run, A, B)))
waits = lambda: lib.read_json(run / 'blocked.json')

# ---- 1. one scene waits: the film's marker and alarm line
(B / 'stop.flag').unlink()
gate.block(B, '4-shots', 'shot S1 needs 2 successful authors, 1 delivered', ['python3 gate.py B --resume'])
assert f.main() == 2
m = waits()
assert (m['state'], m['stage'], m['reason'], m['scenes'], m['kind'], m['run']) == ('WAITING_FOR_SCENES', '2-scenes', 'B HELD', ['B'], 'ScenesBlocked', 'run'), m
assert len(m['resume']) == 2 and str(B) in m['resume'][0] and 'gate.py' in m['resume'][0] and '--resume' in m['resume'][1], m['resume']
lines = [x for x in (root / 'alarm.log').read_text().split('\n') if ' run BLOCKED ' in x]
assert len(lines) == 1 and '2-scenes: B HELD | resume: scene B waits itself' in lines[0], lines
assert f.main() == 2 and waits()['at'] == m['at'], 'a film that waits is not started again without a release'

# ---- 2. the scene is released: the film goes with it
was = gate.resume(B)
assert was['released'] == ['run'] and was['stage'] == '4-shots', was
assert waits() is None and lib.read_json(run / 'previous-block.json')['scenes'] == ['B']
assert gate.resume(B) is None and gate.release_waiters(A) == []

# ---- 3. two scenes wait: the one released last takes the film with it
(A / 'stop.flag').unlink()
for d in (A, B):
    gate.block(d, '4-shots', 'no valid ballot for S1', ['-'])
assert f.main() == 2 and waits()['scenes'] == ['A', 'B'] and waits()['reason'] == 'A HELD, B HELD', waits()
assert gate.resume(A)['released'] == [] and waits() is not None
(A / 'stop.flag').touch()
assert gate.resume(B)['released'] == ['run'] and waits() is None
(B / 'stop.flag').touch()

# ---- 4. a scene failed and is taken back with redo.py: the film goes with it
(B / 'failed.flag').write_text('no shot could be made')
(B / 'stop.flag').unlink()
assert f.main() == 2 and waits()['reason'] == 'B FAILED' and 'redo.py' in waits()['resume'][0], waits()
(B / 'q').mkdir(exist_ok=True)
write(B / 'stage/5-fix.json', dict(_start=1.0, _end=2.0))
p = subprocess.run([sys.executable, str(tree / 'redo.py'), str(B), '--from', '6-farm', '--film', str(run)], capture_output=True, text=True)
assert p.returncode == 0 and 'film run had stopped to wait for this scene' in p.stdout, p.stdout + p.stderr
assert waits() is None and not (B / 'failed.flag').exists() and not (B / 'stage/6-farm.json').exists()

# ---- 5. a refusal that names no scene keeps the film waiting for a person
(B / 'failed.flag').write_text('again')
assert f.main() == 2
(B / 'failed.flag').unlink()
m = dict(waits(), scenes=[])
write(run / 'blocked.json', m)
assert gate.release_waiters(B) == [] and waits() is not None
print('review_film_release ok')
