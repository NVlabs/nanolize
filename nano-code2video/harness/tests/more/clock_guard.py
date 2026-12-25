# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Supply reads the install once per listing and checks each run against its own pin."""
import os
import sys
from pathlib import Path
from unittest.mock import patch

os.environ['SUPPLY_DRY'] = '1'
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *
import release
import supply

# A small private install. Change a role between listings with size and time kept.
release.ROOT = root / 'install'
for name in ('tools', 'kit', 'roles', 'judge', 'hero'):
    (release.ROOT / name).mkdir(parents=True)
(release.ROOT / 'drivers').mkdir()
for script in ('sched.py', 'drivers/film.py'):
    (release.ROOT / script).write_text('pass')
role = release.ROOT / 'roles/player.md'
role.write_text('bow')
release.LOADED = release.programs()
custom = root / 'custom'
custom.mkdir()
(custom / 'note').write_text('quiet')
pool = supply.Pool(root / 'quartet')
runs = [pool.dir / name for name in ('opening', 'rehearsal', 'encore')]
for r in runs:
    (r / 'q').mkdir(parents=True)
    cfg = dict(kit=str(custom)) if r == runs[1] else {}
    write(r / 'config.json', cfg)
    write(r / 'sched.json', dict(script='sched.py'))
    release.pin(r, cfg)
(pool.dir / 'runs.txt').write_text(''.join(str(r) + '\n' for r in runs))

with patch.object(release, 'programs', wraps=release.programs) as scans:
    assert pool.runs() == runs
    assert scans.call_count == 1, 'one listing read the whole install %d times' % scans.call_count
    (custom / 'note').write_text('loud')
    write(runs[2] / 'sched.json', dict(script='film.py'))
    assert pool.runs() == runs[:1], 'a changed kit or driver was accepted'
    stamp = role.stat()
    role.write_text('tap')
    os.utime(role, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert not pool.runs(), 'the next listing accepted a changed role'
    assert scans.call_count == 3
