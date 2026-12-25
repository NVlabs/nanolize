# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A revision whose note asked for less of a package is not thrown away for showing less of it (lessnote.py).

A note can ask that a thing be made smaller, hidden or taken out of the picture. Measured against the delivered
shot such a revision newly fails `must_see` for that package and shows fewer pieces, and the gates of a revision
rejected it before any judge saw it. The line `less: ID` in the note's first lines names the package; the words of
the note never do.

Three runs continue the same delivered scene (the stand-in scene: packages AA, BB, CC). In each the lock of the one
revision of S2 no longer shows BB (the delivered lock: 12 pieces, 7 of them BB's).
  asked    the note carries `less: BB`: the two `must_see` rules are released, BB's pieces are left out of both
           counts, the revision goes to the vote and is kept; the record says what was released and left out, and
           the session was told.
  off      the same lock, the same words, no hint: rejected for the rules, as before, and nothing in the record or
           the session's text speaks of it.
  other    the note carries `less: BB` and the revision also lost most of AA: BB is forgiven, the loss of AA is
           not, and the revision is rejected by the keep rule on the pieces that were not named.
"""
from _revise import root, scene, delivered, continued, rj

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lessnote

base = root('lessnote_revise')
src = delivered(base)


def by(aa, bb, cc):
    return dict(pieces_ge_64px=aa + bb + cc, by_package={k: dict(pieces_ge_64px=v) for k, v in (('AA', aa), ('BB', bb), ('CC', cc))})


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]
    return rj(run / 'stage/5-revise.json'), rj(run / 'revise.json')


def cand(r, name):
    return next(c for c in r['candidates'] if c['name'] == name)


def plug(after):
    gone = dict(must_see=dict(AA=.1, BB=0.0, CC=.1), visible=after)
    return dict(rules={'lock_S2rva': ['must_see_ok']}, check={'lock_S2dl': dict(visible=by(3, 7, 2)), 'lock_S2rva': gone})


WORDS = 'Take the second box out of the picture; the others stay where they are.'
RULES = ['must_see:BB', 'must_see_ok']

# ---------------------------------------------------------------- asked
run = base / 'asked'
rc, out = scene(run, continued(run, src), notes=dict(S2='less: BB\n\n' + WORDS), votes={'*': ['after', 'tie']}, more=plug(by(3, 0, 2)))
st, rec = ended(run, rc, out)
r2 = st['revise']['S2']
c = cand(r2, 'S2rva')
assert r2['state'] == 'revised' and c['result'] == 'kept' and c['freed'] == RULES, r2
assert c['less'] == dict(parts=['BB'], pieces_left_out=[7, 0], pieces_counted=[5, 5]), c
assert r2['hints']['less'] == ['BB'] and cand(rec['shots']['S2'], 'S2rva')['freed'] == RULES, r2['hints']
told = (run / 's/S2rva/PROMPT.md').read_text()
assert 'asked that less of BB be seen' in told and 'less: BB' not in told
print('asked: a revision that took out what the note named goes to the vote and is kept', flush=True)

# ---------------------------------------------------------------- off
run = base / 'off'
rc, out = scene(run, continued(run, src), notes=dict(S2=WORDS), votes={'*': ['after', 'tie']}, more=plug(by(3, 0, 2)))
st, rec = ended(run, rc, out)
r2 = st['revise']['S2']
c = cand(r2, 'S2rva')
assert r2['state'] == 'kept as delivered' and c['result'] == 'rejected: newly failed rules %s' % RULES and 'freed' not in c and 'less' not in c, r2
assert 'less' not in r2['hints'] and 'less' not in cand(rec['shots']['S2'], 'S2rva') and 'less' not in rec['shots']['S2']['hints']
plain = (run / 's/S2rva/PROMPT.md').read_text()
assert 'asked that less' not in plain and told.replace(lessnote.words(dict(less=['BB'])), '') == plain, 'the hint changed more of the text than its sentence'
print('off: without the hint the same revision is rejected as before, and the text of its session is the same but for one sentence', flush=True)

# ---------------------------------------------------------------- other
run = base / 'other'
rc, out = scene(run, continued(run, src), notes=dict(S2='less: BB\n\n' + WORDS), votes={'*': ['after', 'tie']}, more=plug(by(1, 0, 2)))
st, rec = ended(run, rc, out)
r2 = st['revise']['S2']
c = cand(r2, 'S2rva')
assert r2['state'] == 'kept as delivered' and c['freed'] == RULES, r2
assert c['result'] == 'rejected: fewer things in the frame (3 visible pieces, delivered 5)' and c['less']['pieces_counted'] == [5, 3], c
print('other: what is lost of a package the note did not name still stops the revision', flush=True)
print('PASS')
