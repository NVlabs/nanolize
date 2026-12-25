# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Less of a package was asked for in round 2 (lessnote.py and the round-2 guard, sched.seen_less), bare.

- the guard refuses a package that was emptied, as it did;
- it does not when the package's own notes (`RUN/notes/<ID>.md`) begin with the line `less: <ID>`: what was read
  is kept, with `asked: less` and what the guard would have said, and the session's text says so;
- a hint for another package, or a line `less:` below a reviewer's text, changes nothing;
- off: without the line the guard's answer comes back as it was given (the same objects) and the text gets nothing.

    python lessnote_round2.py TREE        exit 0 = pass
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

import re

import lessnote

s = module()
s.CFG.update(r2_keep=.8, r2_guard='both')
views = lambda n, share: {'S1': dict(packages=dict(CRATES=dict(pieces_ge_64px=n, pixel_share=share)))}     # noqa: E731
was, emptied, kept = views(100, .05), views(10, .004), views(96, .05)      # crates on a quay
refuse, ev = s.seen_less(was, emptied, 'CRATES')
assert refuse and ev['fell'] == ['pieces', 'share']
notes = root / 'notes'
notes.mkdir()
p = notes / 'CRATES.md'
assert lessnote.of_file(p) == [] and lessnote.round2(p, 'CRATES', refuse, ev) == (refuse, ev) and lessnote.r2_fill(p, 'CRATES') == {}
critic = '## From a reviewer who looked at shot S1 (wide) at full size\n\nProblems in your package:\n- none named\n\n'
p.write_text(critic)
assert lessnote.round2(p, 'CRATES', refuse, ev) == (refuse, ev) and lessnote.round2(p, 'CRATES', refuse, ev)[1] is ev
p.write_text(critic + 'less: CRATES\n')
assert lessnote.of_file(p) == [] and lessnote.round2(p, 'CRATES', refuse, ev)[0] is True, 'a hint below a text is text'
p.write_text('less: NETS\n\n' + critic)
assert lessnote.round2(p, 'CRATES', refuse, ev) == (refuse, ev) and lessnote.r2_fill(p, 'CRATES') == {}
p.write_text('\nless: nets, crates\n\nThe owner: half as many crates, the quay must read as empty.\n\n' + critic)
assert lessnote.of_file(p) == ['NETS', 'CRATES']
got, rec = lessnote.round2(p, 'CRATES', refuse, ev)
assert got is False and rec == dict(ev, asked='less', guard_would_refuse=True) and 'asked' not in ev
got, rec = lessnote.round2(p, 'CRATES', *s.seen_less(was, kept, 'CRATES'))
assert got is False and rec['guard_would_refuse'] is False and rec['asked'] == 'less'
fill = lessnote.r2_fill(p, 'CRATES')
assert list(fill) == ['R2_RULE'] and 'less of your package' in fill['R2_RULE'] and 'both the number' in s.r2_rule()
assert (tree / 'roles/R2.md').read_text().count('@R2_RULE@') == 1

# ---------------------------------------------------------------- the wiring (two calls in sched.py)
src = (tree / 'sched.py').read_text()
assert "refuse, ev = lessnote.round2(NOTES / (pid + '.md'), pid, *seen_less(vj, rep['views'], pid))" in src
assert "**lessnote.r2_fill(NOTES / (pid + '.md'), pid)" in src and len(re.findall(r'\blessnote\.[a-z0-9_]+\(', src)) == 2
print('lessnote_round2: ok')
