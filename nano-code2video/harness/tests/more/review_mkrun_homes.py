# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The homes mkrun.py gives a run by default cover what a scene of the default shape takes: one pass and one redo
from the shot stage, with the advisory seats. The numbers are measured (scenes lb_a, show_watchmaker and
show_fishmarket of pool p1, 2026-12-18: 3 shots, 2 candidates, 13-14 packages, the same defaults for the judges):

  one pass            hi 40-43   med 82-88   (pj 48, fj 12-18, mj 6, lj 6, ck 6, hj 4)
  redo from 4-shots   hi 21      med 82      (round two 12, shot authors 6, fixes 3; every judge but the look's)
  advisory, per pass of the shot stages: shadow judges up to 48 (one per Codex seat of the shot vote, when the
  shots have cards), close looks 18 to 36 (3 Codex judges an element, about 2 elements a shot, one or both
  candidates), control twins about 7 (5 % of the pair seats)

With 50 and 130 the homes of the production pool ran out in a redo, and the judges' pool in the first pass once the
advisory seats were on."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401

pool = root / 'pool'
pool.mkdir()
p = subprocess.run([sys.executable, str(c2vtree.find('mkrun.py', tree)), str(pool), 'scene', '--no-auth', '--hold'], capture_output=True, text=True)
assert p.returncode == 0, p.stdout + p.stderr
import homes
hi, med = (homes.left(pool / 'scene', k) for k in ('hi', 'med'))      # the number a pool may use, made in advance or not (homes.py)
need_hi = 43 + 21
binding = 88 + 82
advisory = 2 * (48 + 36 + 7)
assert hi >= need_hi, 'homes/hi: %d by default, a pass and a redo take %d' % (hi, need_hi)
assert med >= binding + advisory, 'homes/med: %d by default, a pass and a redo take %d for the seats that count and up to %d for advisory ones' % (med, binding, advisory)
assert med - advisory >= binding + lib.HOME_RESERVE
print('review_mkrun_homes ok: hi %d (need %d), med %d (need %d + %d)' % (hi, need_hi, med, binding, advisory))
