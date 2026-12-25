# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""redo.py --from 4-shots and the pilots' looks at the shots. pilots.py keeps what it found on a shot's locked
version in RUN/pilots/<shot>/ under the name of the lock session, and gives the frozen text to the shot's review.
The shot's new version has the same lock session name: left in place, the notes on the old pictures went into the
review of the new ones, and the new version was never looked at."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time
import pilots

shot = dict(id='S1', frames=24)
lock_out = run / 's' / 'lock_S1a' / 'gen' / 'out'
(lock_out / 'check').mkdir(parents=True)
st = dict(sid='S1', tag='S1a', lock=str(lock_out), frames=24, elements=[], targets=[], stage='done', at=1.0)
write(pilots.state_file(run, 'S1', 'S1a'), st)       # one look for each version of a shot: RUN/pilots/<shot>/<version>/
pilots.state_file(run, 'S1', 'S1a').with_name('fix.md').write_text('- the box is cut off at the left edge (old pictures)\n')
quiet = lambda *a: None
assert pilots.close_look(run, [(shot, lock_out)], [], {}, log=quiet, sleep=quiet) == {'S1': '- the box is cut off at the left edge (old pictures)\n'}, \
    'the fixture: a look that is done gives its frozen text to the review'

write(run / 'stage/3-look.json', dict(_start=1.0, _end=2.0))
(run / 'set_r1').mkdir()
(run / 'set_r1' / 'base.py').write_text('# the set as the look stage left it\n')
(run / 'failed.flag').write_text('no shot could be made')
p = subprocess.run([sys.executable, str(tree / 'redo.py'), str(run), '--from', '4-shots'], capture_output=True, text=True)
assert p.returncode == 0, p.stdout + p.stderr
got = pilots.close_look(run, [(shot, lock_out)], [], {}, log=quiet, sleep=quiet)       # the new version has nothing to look at
assert got == {}, 'the text about the old pictures still goes into the review of the new version: %s' % got
moved = sorted(run.glob('redo-*'))
assert len(moved) == 1 and (moved[0] / 'pilots/S1/S1a/fix.md').is_file() and not (run / 'pilots').exists(), p.stdout
assert pilots.load(run)['chosen'] == {}, 'the record still names the version that was moved away as the shot\'s'

# a redo of the farm keeps the shots, and what was found on them
time.sleep(1.1)                                      # the folder of a redo is named by the second
write(pilots.state_file(run, 'S1', 'S1a'), st)
write(run / 'stage/5-fix.json', dict(_start=3.0, _end=4.0))
(run / 'failed.flag').write_text('farm')
p = subprocess.run([sys.executable, str(tree / 'redo.py'), str(run), '--from', '6-farm'], capture_output=True, text=True)
assert p.returncode == 0 and pilots.read(pilots.state_file(run, 'S1', 'S1a')) == st, p.stdout + p.stderr
print('review_redo_pilots ok')
