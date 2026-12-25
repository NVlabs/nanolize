# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A revision whose note unlocked the camera is not thrown away by the rules that describe the delivered camera.

The contract of a delivered shot says where its camera stood (a zone, a lens) and what had to be seen. A note that
unlocks the camera asks for another camera, and one that also opens the shot at the stage `shot` asks for another
picture: measured against the old contract such a revision newly fails exactly those rules. Seen on a real film:
both versions of a shot staged again as the note asked were rejected for `camera_zone_ok`, `lens_ok` and a
`must_see` part before any judge saw them.

Four runs continue the same delivered scene; in each the lock of the one revision of S2 fails rules that the
delivered version passes (the lock itself stays valid).
  free    the note unlocks the camera; the lock fails the zone and the lens: the revision goes to the vote and is
          kept, and the record names the two rules that were released.
  held    the same lock, the note does not unlock the camera: rejected for both rules, as before.
  motion  the camera is unlocked at the stage `motion` and the lock also fails what must be seen: the zone is
          released, the content is not, and the revision is rejected for it.
  shot    the camera is unlocked at the stage `shot`: the zone, the lens, the subject and what must be seen are
          released, the revision goes to the vote and is kept.
"""
import json
from pathlib import Path

from _revise import root, scene, delivered, continued, rj

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import revise

# the rule itself
cam, shot = dict(unlock=['camera'], stage='motion'), dict(unlock=['camera', 'focus'], stage='shot')
assert revise.released('camera_zone_ok', cam) and revise.released('lens_ok', cam)
assert not revise.released('must_see_ok', cam) and not revise.released('must_see:GLASS', cam) and not revise.released('subject_in_frame_ok', cam)
assert all(revise.released(r, shot) for r in ('camera_zone_ok', 'lens_ok', 'must_see_ok', 'must_see:GLASS', 'subject_in_frame_ok'))
assert not revise.released('motion_ok', shot) and not revise.released('dof_ok', shot) and not revise.released('not_black', shot)
assert not any(revise.released(r, dict(unlock=[], stage='shot')) for r in ('camera_zone_ok', 'lens_ok', 'must_see:GLASS'))
assert not revise.released('camera_zone_ok', dict(unlock=['focus'], stage='shot'))

base = root('revise_released')
src = delivered(base)


def ended(run, rc, out):
    assert rc == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() and not (run / 'blocked.json').exists(), out[-4000:]
    return rj(run / 'stage/5-revise.json'), rj(run / 'revise.json')


def cand(r, name):
    return next(c for c in r['candidates'] if c['name'] == name)


ZONE = ['camera_zone_ok', 'lens_ok']

# ---------------------------------------------------------------- free: the camera is unlocked
run = base / 'free'
rc, out = scene(run, continued(run, src), notes=dict(S2='unlock: camera\n\nPush the camera in a little closer.'), votes={'*': ['after', 'tie']},
                more=dict(rules={'lock_S2rva': ZONE}))
st, rec = ended(run, rc, out)
r2 = st['revise']['S2']
c = cand(r2, 'S2rva')
assert r2['state'] == 'revised' and c['result'] == 'kept' and c['freed'] == ZONE, r2
assert cand(rec['shots']['S2'], 'S2rva')['freed'] == ZONE, rec['shots']['S2']
print('free: the zone and the lens of the delivered camera do not reject a revision whose note unlocked the camera', flush=True)

# ---------------------------------------------------------------- held: the camera is not unlocked
run = base / 'held'
rc, out = scene(run, continued(run, src), notes=dict(S2='The box should stand a little closer to us.'), votes={'*': ['after', 'tie']},
                more=dict(rules={'lock_S2rva': ZONE}))
st, rec = ended(run, rc, out)
r2 = st['revise']['S2']
c = cand(r2, 'S2rva')
assert r2['state'] == 'kept as delivered' and c['result'] == 'rejected: newly failed rules %s' % ZONE and 'freed' not in c, r2
print('held: without the line unlock the same rules reject the revision', flush=True)

# ---------------------------------------------------------------- motion: the camera is free, the content is not
run = base / 'motion'
rc, out = scene(run, continued(run, src), notes=dict(S2='stage: motion\nunlock: camera\n\nLet the camera drift past the box.'), votes={'*': ['after', 'tie']},
                more=dict(rules={'lock_S2rva': ['camera_zone_ok', 'must_see_ok']}))
st, rec = ended(run, rc, out)
r2 = st['revise']['S2']
c = cand(r2, 'S2rva')
assert r2['state'] == 'kept as delivered' and c['freed'] == ['camera_zone_ok'] and c['result'] == "rejected: newly failed rules ['must_see_ok']", r2
print('motion: an unlocked camera releases the zone, not what must be seen', flush=True)

# ---------------------------------------------------------------- shot: staged again with a free camera
run = base / 'shot'
ALL = ['camera_zone_ok', 'lens_ok', 'must_see_ok', 'subject_in_frame_ok']
rc, out = scene(run, continued(run, src), notes=dict(S2='stage: shot\nunlock: camera\n\nShow the box from the other side, close.'), votes={'*': ['after', 'tie']},
                more=dict(rules={'lock_S2rva': ALL}))
st, rec = ended(run, rc, out)
r2 = st['revise']['S2']
c = cand(r2, 'S2rva')
assert r2['state'] == 'revised' and c['result'] == 'kept' and c['freed'] == ALL, r2
print('shot: a shot staged again with a free camera is judged, not rejected by the rules of the delivered picture', flush=True)
print('PASS')
