# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A result that is not there yet is not a rejected one. evidence.admit is asked every few seconds by stages that
wait for a task (the readers of a plan, for one); while the task still ran, every such look wrote "rejecting
evidence NAME ... No such file ... q/done/NAME.json" to the run's log: 120 lines for a reader of ten minutes.
Now a task without a record of its end gives None and no line. Whatever is wrong with a task that has ended is
still refused, and still said."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import evidence

lines = []
lib.log = lambda *a: lines.append(' '.join(str(x) for x in a))
d = run / 's' / 'reader'
(d / 'gen' / 'out').mkdir(parents=True)
(d / 'work').symlink_to('gen')
write(run / 'tasks' / 'reader.json', dict(name='reader', kind='codex', dir=str(d), question='q'))

# ---- it still runs: asked five times, nothing admitted, nothing logged
assert [evidence.admit(d) for _ in range(5)] == [None] * 5
assert not lines, 'a task that still runs was logged as rejected evidence %d times: %s' % (len(lines), lines[0])

# ---- it has ended, and badly: refused, and the log says so, every time it is asked
write(run / 'q/done' / 'reader.json', dict(name='reader', rc=9, kind='codex', question='q', generation='gen'))
assert evidence.admit(d) is None and len(lines) == 1 and lines[0].startswith('rejecting evidence reader'), lines
write(run / 'q/done' / 'reader.json', dict(name='reader', rc=0, kind='codex', question='q', generation='gen', lost=True))
assert evidence.admit(d) is None and len(lines) == 2
# a record that cannot be read, and a record of a task whose request is gone, are refused as before
(run / 'q/done' / 'reader.json').write_text('{half')
assert evidence.admit(d) is None and len(lines) == 3
write(run / 'q/done' / 'reader.json', dict(name='reader', rc=0, kind='codex', question='q', generation='gen'))
(run / 'tasks' / 'reader.json').unlink()
assert evidence.admit(d) is None and len(lines) == 4 and 'rejecting evidence reader' in lines[3], lines
print('start_evidence ok')
