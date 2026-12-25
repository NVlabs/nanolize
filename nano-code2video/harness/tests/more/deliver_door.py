# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The door other modules use to say what a scene goes without (deliver.told, deliver.lack, deliver.have).

A proof that is late or failed, a variant that could not be made, findings a settlement leaves open, a check that
ended unread: each belongs to a module of its own, and each is one call at that module's place in the scheduler.
What the door must hold for a caller that is not this module: a key and a sentence are enough, nothing to say
leaves no file, saying it again replaces, taking it back removes only that row, a key or a value of the caller's
own kind is kept as text, a tool outside the scheduler names the folder, a film carries its scenes' rows, and a
record that cannot be read is never passed over in silence. No session, no Blender, no encode."""
from unittest.mock import patch

from _film import *

import deliver

out = []


def last(where=None, scenes=(), what='scene'):
    out.clear()
    assert deliver.last(0, lambda *a: out.append(' '.join(str(x) for x in a)), where=where, scenes=scenes, what=what) == 0
    return list(out)


rec = run / 'film' / 'delivery.json'
# nothing to say: no file and no line
assert deliver.told('proof') is None and deliver.have('variant night') is None and not rec.exists() and last() == []

# four modules, each in one call, with what they have at hand
deliver.told('proof', 'the proof that was asked for is not there', 'late: its task had not ended when the scene did')
deliver.told('variant night', 'the variant night that was asked for was not made', ValueError('no setting named light'))
deliver.told(('closure', 3), '3 findings of the checks stay open', 'S1 flicker: no round was left', items=[dict(id='f1', picture=Path('/x/y.png'))])
deliver.lack('qc', None, 'the check of the frames had not ended')        # (no sentence through lack: the key stands for it)
r = deliver.read()
assert sorted(r['lacks']) == ["('closure', 3)", 'proof', 'qc', 'variant night'], sorted(r['lacks'])
assert r['lacks']['variant night']['why'] == 'no setting named light' and r['lacks']['qc']['what'] == 'qc', r['lacks']
assert json.loads(rec.read_text())['lacks']["('closure', 3)"]['items'] == [dict(id='f1', picture='/x/y.png')]
line = last()
assert len(line) == 1 and line[0].startswith('THIS SCENE LACKS 4 THINGS IT WAS ASKED TO CARRY: (1) 3 findings of the checks stay open [S1 flicker'), line
assert all(x in line[0] for x in ('the proof that was asked for is not there [late:', 'the variant night that was asked for was not made [no setting', str(rec))), line
print(line[0][:200], flush=True)

# said again: it replaces; taken back: only that row goes
deliver.told('proof', 'the proof that was asked for failed 2 of its 9 tests', 'not as expected: a; b')
r = deliver.read()
assert len(r['lacks']) == 4 and r['lacks']['proof']['what'].endswith('2 of its 9 tests') and r['lacks']['proof']['why'] == 'not as expected: a; b'
for key in ('proof', 'qc', ('closure', 3)):
    assert deliver.told(key) is None
assert sorted(deliver.read()['lacks']) == ['variant night'] and 'LACKS 1 THING IT WAS' in last()[0]

# a tool outside the scheduler (no run of its own) names the folder
other = root / 'other' / 'film'
with patch.object(lib.C, 'RUN', None):
    deliver.told('proof', 'the proof came after the scene and failed', 'x', where=other)
    assert deliver.read(other)['lacks']['proof']['why'] == 'x'
    assert deliver.told('proof', where=other) is None and deliver.read(other)['lacks'] == {}
    deliver.told('proof', 'the proof that was asked for is not there', where=other)
# a film says what its scenes go without, whoever wrote the row
line = last(where=root / 'thefilm', scenes=[root / 'other'], what='film')
assert len(line) == 1 and 'THIS FILM LACKS 1 THING' in line[0] and 'scene other: the proof that was asked for is not there' in line[0], line

# a record that cannot be read is not passed over: the caller hears of it, and the record is left as it is
(other / 'delivery.json').write_text('{')
for call in (lambda: deliver.told('proof', 'x', where=other), lambda: deliver.told('proof', where=other)):
    try:
        call()
        raise AssertionError('a damaged record was passed over')
    except deliver.RecordError:
        pass
assert (other / 'delivery.json').read_text() == '{'
print('deliver_door ok: one call says a loss or takes it back, from the scheduler or from a tool, and a film carries it')
