# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The rule of the close look that "judges of every family (at least two) reject it" counts families by the kind
of session that answered, not by the name of the seats (pilots.outcome, pilots.sat). The element is the hands of a
potter on the wheel.

A run with `no_codex` starts a Claude session on every seat, also on those named `codex` (lib.seat). The look then
has six judges of one family under two names, and two of three under each name used to make `address`: what a fix
must repair, by the agreement of two families that were one. Now the six are one family: four of six is a majority
that advises, the record says `one_family`, and `address` needs a second kind of session, as it does in a run that
has one name only. A run with both kinds of session decides what it did, and its record is what it was.
No session, no Blender.

    python3 cover_families.py TREE
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

import pilots  # noqa: E402

ids = [i['id'] for i in pilots.cards()['other']['items']]
ok = dict(accept='pass', reason='none', checks=[dict(id=i, verdict='pass', note='none') for i in ids])
bad = dict(accept='fail', reason='the thumb is fused with the clay', checks=[dict(id=i, verdict='fail' if i == ids[1] else 'pass', note='the thumb') for i in ids])
bad2 = dict(bad, checks=[dict(id=i, verdict='fail' if i == ids[2] else 'pass', note='the wrist') for i in ids])


def look(cfg, codex, claude):
    fams = pilots.families(cfg)
    e = dict(k='t0', kind='other', named='hand', what='the hands of the potter on the wheel', source='tag',
             judges=[dict(name='close_S1a_t0_%s%d' % (f, j), family=f) for f in fams for j in range(3)])
    got = {'close_S1a_t0_%s%d' % (f, j): a for f, row in (('codex', codex), ('claude', claude)) for j, a in enumerate(row)}
    more = [pilots.sat(cfg)] if hasattr(pilots, 'sat') else []           # (the tree before this rule: the names alone)
    return pilots.outcome(e, got, fams, *more)


both, one = dict(fable=True), dict(fable=True, no_codex=True)
# ---- two kinds of session: two of three in each reject it, and the fix must address it; the record is the one of before
r = look(both, [bad, bad, ok], [bad2, bad2, ok])
assert r['level'] == 'address' and 'one_family' not in r and r['votes']['codex']['majority_fail'] and r['votes']['claude']['majority_fail'], r
# ---- the same answers where every seat was a Claude session: one family, which advises
r = look(one, [bad, bad, ok], [bad2, bad2, ok])
assert r['level'] == 'advise' and r.get('one_family') == 'claude', (r['level'], r.get('one_family'))
assert sorted(r['votes']) == ['claude', 'codex'] and r['votes']['codex']['fail'] == 2, 'the votes stay written down by the names of the seats'
assert pilots.sat(one) == dict(codex='claude', claude='claude') and pilots.sat(both) == dict(codex='codex', claude='claude')
# two of three under one name and none under the other was "one family rejects it"; of six judges of one family it is no majority
r = look(one, [bad, bad2, ok], [ok, ok, ok])
assert r['level'] == 'none', r['level']
# ... unless two of them name the same line: that advises as it always did
r = look(one, [bad, bad, ok], [ok, ok, ok])
assert r['level'] == 'advise' and r['findings'], r
# ---- a run with one name only cannot make `address` either: the same rule as before
r = look(dict(fable=False), [bad, bad, bad], [])
assert r['level'] == 'advise' and 'one_family' not in r, r
# lib.seat with a config in hand says what the run's own config would
write(run / 'config.json', dict(lib.read_json(run / 'config.json'), no_codex=True))
lib.C.CFG = None
assert lib.seat('codex') == 'claude' and lib.seat('codex', film_cfg={}) == 'codex' and lib.seat('claude', film_cfg=one) == 'claude'
print('cover_families: six judges of one kind of session under two names are one family: they advise, and `address` needs a second family')
