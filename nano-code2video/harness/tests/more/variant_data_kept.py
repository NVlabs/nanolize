# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A setting the film's config asks for keeps what the lead's contract says about the data (`"data": true`: this
setting changes the simulation, so a variant with another value gets data of its own) where the config's entry
does not name that key (variant.settings_contract). In the pilot the config's entry replaced the lead's whole
entry, the flag fell back to false without a note, and a variant was built on the film's data. A config that
names `data`, true or false, wins as before. No session, no Blender.
"""
import json
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
import variant                                      # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix='variant_data_kept-'))
VALUES = ['heavy', 'light']
ks = variant.kit_settings()


def joined(lead, asked):
    """The settings block the scene hands on, and the note, for a lead's entry of `load` and the config's."""
    hand = tmp / 'contracts.json'
    hand.write_text(json.dumps(dict(shots=[dict(id='S1', frames=48)], settings=dict(load=lead))))
    cc, note = {}, {}
    variant.settings_contract(hand, cc, note, dict(load=asked))
    return cc['settings']['load'], note.get('settings', '')


LEAD = dict(default='heavy', values=VALUES, what='the weight on the rope', data=True)
KEPT = 'the contract says it does ("data": true): kept'

# the config does not name the key: the lead's word stays, and the note says so
for asked in (dict(default='heavy', values=VALUES), VALUES, dict(values=VALUES, what='how much hangs on the rope')):
    row, note = joined(LEAD, asked)
    assert row['data'] is True and 'setting load: ' in note and KEPT in note, (asked, row, note)
    assert row['values'] == VALUES and row['default'] == 'heavy' and row['what'], row
    assert ks.norm(dict(load=row))[0]['load']['data'] is True, 'the flag does not last through the next reader'
row, note = joined(LEAD, dict(default='light', values=['light', 'heavy', 'none']))      # declared otherwise: taken as asked, and the flag kept
assert row['data'] is True and row['default'] == 'light' and row['values'] == ['light', 'heavy', 'none'], row
assert 'declared otherwise than the film asks: taken as asked' in note and KEPT in note, note

# the config names it: it wins, both ways, and nothing is said to be kept
row, note = joined(LEAD, dict(default='heavy', values=VALUES, data=False))
assert row['data'] is False and 'kept' not in note, (row, note)
row, note = joined(dict(LEAD, data=False), dict(default='heavy', values=VALUES, data=True))
assert row['data'] is True and 'kept' not in note, (row, note)

# a lead that did not say it, and a config that does not: as before, no data of its own and no note
plain = {k: v for k, v in LEAD.items() if k != 'data'}
row, note = joined(plain, dict(default='heavy', values=VALUES))
assert row['data'] is False and note == '', (row, note)
row, note = joined(dict(LEAD, data='yes'), dict(default='heavy', values=VALUES))        # only true is true
assert row['data'] is False and 'kept' not in note, (row, note)
print('variant_data_kept: a setting the film asks for keeps the contract\'s "data": true where the config does not name the key, '
      'with a note; a config that names it wins')
