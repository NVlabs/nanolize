# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A proof whose tests could not all give a verdict is not taken as given (proofrun.said, proofrun._note). The
scene is a crane that lifts a load by its data; the proof has fifteen tests.

The proof's report already lists under `open` the tests that were owed a verdict and got none (too few frames in
the time, no picture to compare), and the log names them. But the scene's last line (the delivery record) read
only `ok`, which is true as soon as one test was judged and none failed: a proof with thirteen tests as expected
and two that saw nothing took the scene's warning back, as if all fifteen had passed. Now such a proof leaves its
line in the delivery record and the line names the tests. A proof that came out as expected with nothing open
takes the line back as before, and one that failed says what it said. No session, no Blender.

    python3 cover_proof.py TREE
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

import deliver  # noqa: E402
import proofrun  # noqa: E402

src = root / 'proof_task' / 'out'
(run / 'film').mkdir()


def told(**done):
    write(src / 'done.json', dict(dict(tests=15, failed=[], open=[], seconds=40.0, bytes=1000), **done))
    note = proofrun._note(run, src, dict(rc=0), log=lambda *a: None)
    return note, deliver.read(run / 'film')['lacks'].get('proof')


# thirteen tests as expected, two that were owed a verdict and could give none
note, row = told(ok=True, open=['camera against data', 'picture against data'])
assert note['state'] == 'done' and note['ok'] is True and note['open'] == ['camera against data', 'picture against data'], note
assert row and row['what'] == 'the proof that was asked for gave no verdict on 2 of its 15 tests' and row['why'] == 'camera against data; picture against data', row
# the same proof read again with every test judged: the line is taken back
note, row = told(ok=True)
assert row is None, row
# a proof that failed says what it said, also with a test open beside it
note, row = told(ok=False, failed=['repeat'], open=['picture against data'])
assert row == dict(what='the proof that was asked for did not come out as expected', why='repeat'), row
# no test judged at all (ok: null) was never a proof as expected
note, row = told(ok=None, open=['picture against data'])
assert row and row['what'] == 'the proof that was asked for did not come out as expected', row
# the sentence alone
assert proofrun.said(dict(ok=True, tests=3)) == (None, None)
print('cover_proof: a proof with two tests that could give no verdict keeps its line in the delivery record, and the line names them')
