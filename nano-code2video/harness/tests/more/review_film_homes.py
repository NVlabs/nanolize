# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film driver whose own sessions (the showrunner, the editor, the judges of the cut) find no prepared home left
stops and waits like a scene, and morehomes.py lets it go on. Before, the film failed."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _film import *
import c2vtree  # noqa: E402,F401
import gate

f, show, sc = film_run([[8], [8]])
lib.init = lambda *args: None
(root / 'runs.txt').write_text(''.join(str(p) + '\n' for p in (run, root / 'A', root / 'B')))
(run / 'homes/med').mkdir(parents=True)


def no_home(show):
    raise lib.NoHome('no CODEX_HOME left in pool med')


real, f.stage_scenes = f.stage_scenes, no_home
rc = f.main()
m = gate.waiting(run)
assert rc == 2 and m and not (run / 'failed.flag').exists(), 'a film without a home left failed instead of waiting: rc %s, %s' % (
    rc, (run / 'failed.flag').read_text() if (run / 'failed.flag').exists() else m)
assert (m['state'], m['stage'], m['kind'], m['reason']) == ('WAITING', '2-scenes', 'NoHome', 'no CODEX_HOME left in pool med') and 'morehomes.py' in m['resume'][0], m
assert f.main() == 2, 'it waits until it is released'
p = subprocess.run([sys.executable, str(c2vtree.find('morehomes.py', tree)), str(run), '--med', '4', '--no-auth', '--resume'], capture_output=True, text=True)
assert p.returncode == 0 and 'homes/med 0 -> 4' in p.stdout and gate.waiting(run) is None, p.stdout + p.stderr
f.stage_scenes = real
f.stage_cut = lambda show, sc, ed: dict(parts=f.clips_of(show, sc))
assert f.main() == 0 and (run / 'stop.flag').exists(), 'released, the film goes on to its end'
print('review_film_homes ok')
