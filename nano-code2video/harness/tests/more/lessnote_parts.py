# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A loss that a revision's note asked for (lessnote.py, the hint `less: ID, ID`), bare: the parts and their wiring.

- the hint is read as the other hints of a revision's note are, per part of the note; a note without it is the
  dict it always was, and a line `less:` that is no list of ids is text;
- for the named packages a revision's `must_see` rules are released and their pieces are left out of the keep rule;
  what is lost of another package still counts;
- off: without the hint every function returns what it was given, and the session's text gets nothing.

    python lessnote_parts.py TREE        exit 0 = pass
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import *

import re

import c2vtree
import lessnote
import revise

# ---------------------------------------------------------------- the hint
assert lessnote.ids('CRATES, shelf_2; Lamp') == ['CRATES', 'SHELF2', 'LAMP']
assert lessnote.ids('') is None and lessnote.ids('the lamp should be dimmer') is None and lessnote.ids('A, 9b') is None
n = revise.one_part('less: crates\nunlock: focus\n\nTake the crates off the quay; the nets stay.')
assert n['less'] == ['CRATES'] and n['unlock'] == ['focus'] and n['text'].startswith('Take the crates') and not n['read'], n
plain = revise.one_part('unlock: focus\n\nTake the crates off the quay; the nets stay.')
assert sorted(plain) == sorted('text candidates stage risk part unlock people frames mentions read'.split()), sorted(plain)
assert {k: v for k, v in n.items() if k != 'less'} == plain, 'the hint changed something else of the note'
t = revise.one_part('less: the lamp should be dimmer\nand warmer.')
assert 'less' not in t and t['text'].startswith('less: the lamp') and 'read as text' in t['read'][0], t
two = revise.parse('Dim the lamp.\n\n--- fallback ---\nless: LAMP\n\nTake the lamp away.')
assert 'less' not in two and two['fallbacks'][0]['less'] == ['LAMP'], two

# ---------------------------------------------------------------- a revision's gates
note, none = dict(less=['CRATES']), dict(unlock=['camera'], stage='fix')
gone = dict(must_see=dict(CRATES=0.0, NETS=.02))
assert lessnote.released('must_see:CRATES', note, gone) and lessnote.released('must_see_ok', note, gone)
assert not lessnote.released('must_see:NETS', note, gone) and not lessnote.released('motion_ok', note, gone) and not lessnote.released('not_black', note, gone)
assert not lessnote.released('must_see_ok', note, dict(must_see=dict(CRATES=0.0, NETS=0.0))), 'a part that was not named is gone too'
assert not lessnote.released('must_see_ok', note, dict(must_see=dict(CRATES=.2, NETS=.2)))
assert not any(lessnote.released(r, none, gone) for r in ('must_see:CRATES', 'must_see_ok'))


def check(total, **by):
    return dict(visible=dict(pieces_ge_64px=total, by_package={k: dict(pieces_ge_64px=v) for k, v in by.items()}))


cand = {}
before = check(100, CRATES=30, NETS=50, QUAY=20)
assert lessnote.pieces(cand, 100, 71, before, check(71, CRATES=2, NETS=49, QUAY=20), note) == (70, 69)     # the crates went: 69 of 70 others stay
assert cand['less'] == dict(parts=['CRATES'], pieces_left_out=[30, 2], pieces_counted=[70, 69])
assert lessnote.pieces({}, 100, 42, before, check(42, CRATES=2, NETS=20, QUAY=20), note) == (70, 40)        # the nets went too: that still shows
cand = {}
assert lessnote.pieces(cand, 100, 71, before, check(71, CRATES=2), none) == (100, 71) and cand == {}
assert lessnote.pieces({}, 12, 5, dict(visible=dict(pieces_ge_64px=12)), None, note) == (12, 5)             # a check without the count by package
assert lessnote.words(none) == '' and 'CRATES' in lessnote.words(note) and lessnote.words(note).startswith('. By its line `less`')

# ---------------------------------------------------------------- the wiring (four calls in revise.py)
src = c2vtree.find('revise.py').read_text()
for line in ("released(r, note) or lessnote.released(r, note, post[name]['check'])", "n0, n1 = lessnote.pieces(cand, n0, n1, pre['check'], post[name]['check'], note)",
             "+ lessnote.words(note)", "got = lessnote.ids(val)"):
    assert line in src, line
assert len(re.findall(r'\blessnote\.[a-z0-9_]+\(', src)) == 4
print('lessnote_parts: ok')
