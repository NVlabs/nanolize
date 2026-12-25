# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""camkind.py: the scheduler's side of a shot that is filmed by a small camera (kit/camlike.py).

Config `camera_kind`. Absent: none of this exists; a `camera_kind` in a lead's contract is dropped, no text is
added to any role and the card is not listed. Else one of:

    "lead"      the lead may give a shot `"camera_kind"`: action, broadcast, dash, phone or security
    a kind      every shot is filmed with that kind; the lead may give a shot another kind, or "none" (a film camera)

What follows from `camera_kind` in a shot's entry of the normalised contract (hand/contracts.json):

    kit/build.py       makes the shot's camera that kind after the shot's own files (camlike.from_contract) and, in
                       the build that saves the file, keys its exposure along the shot
    kit/shotcheck.py   the lock adds the rule `camera_kind_ok` (camlike.check)
    the shot's protect gets `aperture`: no finish opens the stop of a camera whose focus is fixed
    the shot's `lens_mm` is the kind's own where the lead named none (the focal length at the centre of the picture)
    kit/lookpass.py    a finish leaves the camera's own lens and sensor layer in place (any file that has one)
    lookfarm.py        with `film_look` on, the pass after the farm finishes the shot as that camera
                       (config `film_look_camera` can switch that off or name one camera for every shot)

sched.py calls this file in one line each: mode() at its start, shot_row() in norm_contracts, hidden() in
cards_list, note() in role. No function here stops a scene after its start; without the key each returns at once.
"""
import json
import tempfile
from contextlib import contextmanager
from pathlib import Path

import runnames

KINDS = ('action', 'broadcast', 'dash', 'phone', 'security')     # the kinds of kit/camlike.py (tests/more/cam_presets.py holds the two together)
CARD = 'camlike.md'
ABOUT = dict(action='a small camera on a helmet, a chest, a pole or a bracket: very wide, straight lines bow',
             dash='a camera behind a front window or on a console that records all day: wide, bowed, cheap',
             phone='a phone held in a hand: a moderate wide angle with straight lines, heavy processing',
             security='a fixed camera under a ceiling or on a wall: wide and bowed, slow, soft and noisy',
             broadcast='a shoulder or tripod camera of a news or sports crew: a zoom with straight lines')
LENS = dict(action=16, dash=17, phone=26, security=15, broadcast=35)      # the kind's own focal length at the centre, 36 mm frame
SHOT_ROLES = runnames.SHOT_ROLES
LEAD_ROLES = runnames.CAMERA_LEADS
SCENE_ROLES = ('LIGHT.md', 'DP.md')


def mode(cfg):
    """None (the key is absent), 'lead', or the kind every shot gets. Another value is an error of the config: the
    scheduler calls this once at its start, so it stops there and not after the lead's session."""
    v = (cfg or {}).get('camera_kind')
    if v is None or v is False or v == '':
        return None
    if v == 'lead' or v in KINDS:
        return v
    raise ValueError('config: "camera_kind" is "lead" or one of %s; got %r' % (', '.join(KINDS), v))


def on(cfg):
    try:
        return mode(cfg) is not None
    except ValueError:
        return False


def look_camera(cfg):
    """Config `film_look_camera`, which is read only with `film_look`: the value as the pass after the farm gets it
    (lookfarm.camera), or None where it means nothing. A value that pass would refuse is an error of the config:
    the scheduler calls this at its start when the key is there, so the scene stops there and not after the farm,
    where a pass that fails leaves the film to be made from the farm's own pictures, which carry no exposure of
    the camera. The names inside `exposure` and `process` are the kit's (camlike.KINDS) and are not looked at here."""
    cfg = cfg or {}
    v, look = cfg.get('film_look_camera'), cfg.get('film_look')
    if isinstance(look, str):
        look = look.strip()
    if v is None or v == '' or look is None or look is False or look == '':
        return None
    if v is False:                                        # lookfarm.camera and camlike.after read false as "off"
        v = 'off'
    if v == 'off' and on(cfg):
        # Under film_look the farm leaves a camera's layer out of the render and the pass is that camera: "off"
        # would deliver every shot with a camera kind as lit, stops away from what its lock approved.
        raise ValueError('config: "film_look_camera": "off" cannot go with "camera_kind": with "film_look" the pass after the farm is the '
                         'camera of such a shot, and without it the shot has no exposure at all; take "film_look_camera" out, or "camera_kind"')
    if isinstance(v, str) and (v in ('off', 'shot') or v in KINDS):
        return v
    if (isinstance(v, dict) and set(v) <= {'kind', 'exposure', 'process', 'gain', 'fps'} and (v.get('kind') is None or v.get('kind') in KINDS)
            and all(v.get(k) is None or isinstance(v[k], dict) for k in ('exposure', 'process'))
            and all(v.get(k) is None or (isinstance(v[k], (int, float)) and not isinstance(v[k], bool) and v[k] > 0) for k in ('gain', 'fps'))):
        return v
    raise ValueError('config: "film_look_camera" is "off", "shot", one of %s, or an object {"kind": one of them, "exposure": {...}, "process": {...}, '
                     '"gain": a number}; got %r' % (', '.join(KINDS), v))


def hidden(card, cfg):
    """Is this card left out of the list every session gets? Only the camera's own, in a run without the key."""
    return card == CARD and not on(cfg)


@contextmanager
def build(kit, enabled, versions=False, owner=False, compose=False, keep_blends=False):
    """A handout is part of a paid session's question. Leave out inactive sections byte for byte.
    # OLD: keeps a line of the original where the new section replaces it. Custom kits need no marks."""
    src = Path(kit) / 'build.py'
    omit = set()
    if not enabled:
        omit.add(b'CAMERA')
    if not versions:
        omit.add(b'VERSIONS')
    if not owner:
        omit.add(b'OWNER')
    if not compose:
        omit.add(b'COMPOSE')
    if not keep_blends:
        omit.add(b'TIME')
    out, inside, blocks = [], None, {}
    for line in src.read_bytes().splitlines(keepends=True):
        mark = line.strip()
        if not inside and mark.startswith(b'# BEGIN ') and mark[8:] in omit:
            inside = mark[8:]
            blocks[inside] = blocks.get(inside, 0) + 1
        elif inside and mark == b'# END ' + inside:
            inside = None
        elif not inside:
            out.append(line)
        elif mark.startswith(b'# OLD: '):
            out.append(line.replace(b'# OLD: ', b'', 1))
    if not blocks:
        yield src
        return
    if inside or any(n != 2 for key, n in blocks.items() if key != b'COMPOSE'):
        raise ValueError('Incomplete build sections in ' + str(src))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'build.py'
        path.write_bytes(b''.join(out))
        yield path


def shot_row(raw, row, cfg):
    """norm_contracts: the camera of one shot, from the lead's entry RAW into the kept entry ROW."""
    if not on(cfg):
        return
    m = mode(cfg)
    v = raw.get('camera_kind')
    v = v.strip().lower() if isinstance(v, str) else None
    kind = v if v in KINDS else None if v == 'none' else (m if m != 'lead' else None)
    if kind:
        row['camera_kind'] = kind
        if 'aperture' not in (row.get('protect') or []):       # a fixed, deep focus: no finish opens the stop
            row['protect'] = list(row.get('protect') or []) + ['aperture']
        if row.get('lens_mm') is None:                         # no lens named: the kind's own, so that whoever reads the contract plans with it
            row['lens_mm'] = float(LENS[kind])


def kinds_of(contract):
    """{shot id: kind} of a normalised contract (a path or the object); {} where it cannot be read."""
    try:
        con = contract if isinstance(contract, dict) else json.loads(Path(contract).read_text())
        return {str(s['id']).upper(): s['camera_kind'] for s in con.get('shots') or [] if isinstance(s, dict) and s.get('camera_kind') in KINDS}
    except Exception:
        return {}


def _lead(m):
    kinds = '; '.join('`"%s"` (%s; %d mm)' % (k, ABOUT[k], LENS[k]) for k in KINDS)
    if m == 'lead':
        head = ('**A shot may be filmed by a small camera.** A shot\'s entry in `contracts.json` may carry `"camera_kind"`: %s. '
                'Use it where the story says who or what holds the camera; every other shot is filmed by a film camera, as always.' % kinds)
    else:
        head = ('**This scene is filmed by a small camera.** Every shot is filmed as `"%s"` (%s) unless its entry in `contracts.json` '
                'carries another `"camera_kind"`, or `"none"` for a film camera. The kinds: %s.' % (m, ABOUT[m], kinds))
    return ('\n\n%s Such a shot gets that kind\'s lens, a fixed deep focus, an exposure time that follows the light, an exposure that '
            'follows the picture a little late, and that sensor\'s noise and processing (`~/kit/camlike.py`; read `~/kit/cards/%s` '
            'before you decide). For such a shot `lens_mm` is the focal length at the centre of the picture: the number in brackets is '
            'the kind\'s own. These lenses are short, and a bent one shows still more at its edges than a straight lens of the same '
            'number (110 degrees across against 97 at 16 mm): put such a camera where it would be fixed or held, an arm\'s length to a '
            'few metres from its subject. Its stop is fixed: no later stage makes its focus shallow.\n' % (head, CARD))


def _shot(sid, kind):
    return ('\n\n**This shot is filmed by a small camera**: `"camera_kind": "%s"` in its contract entry (%s). `build.py` makes the '
            'shot\'s camera that kind after your shot module has run: the kind\'s lens at the contract\'s `lens_mm` (the kind\'s own '
            '%d mm where the contract names none), a fixed deep focus, the exposure time the kind takes in this light (a `shutter` in '
            'the contract wins), its lens and sensor layer in the compositor, and, in the build that saves the file, an exposure that '
            'follows the picture along the shot. Where you want to say more (the light, a rolling shutter, '
            'another value of the kind), call `camlike.apply(scene, scene.camera, "%s", ...)` in `shot_%s.py` yourself, after '
            'the camera and the light are set: the contract shutter still wins. Set the lens before baking tremble. Add glass separately with `camlike.pane(scene)`. Do not pull focus, do not open the stop and do not add '
            '`filmlook.lens()`, grain or a vignette of your own in this shot: the camera has them, and a second layer is what gives a '
            'render away. A bent lens shows more than the numbers say: frame with a preview. The lock adds the rule `camera_kind_ok`. '
            'Read `~/kit/cards/%s` first.\n' % (kind, ABOUT[kind], LENS[kind], kind, sid.lower(), CARD))


def _scene(role, kinds):
    which = ', '.join('%s (%s)' % kv for kv in sorted(kinds.items()))
    if role == 'DP.md':
        return ('\n\n**Shots filmed by a small camera**: %s. The build gives each of them that kind\'s lens after your camera setup: '
                '`lens_mm` of the contract is its focal length at the centre, and a kind that bends straight lines (action, dash, '
                'security) shows more across than a straight lens of that number (110 degrees against 97 at 16 mm), with what is '
                'near the edge smaller. Place those cameras where such a camera would be fixed or held, an arm\'s length to a few '
                'metres from the subject, and leave their focus alone. (`~/kit/cards/%s`)\n' % (which, CARD))
    return ('\n\n**Shots filmed by a small camera**: %s. After `look.apply()` the build gives each of them that camera '
            '(`~/kit/camlike.py`): its own lens and sensor layer takes the place of `filmlook.lens()` in that shot, its fixed focus and '
            'its shutter the place of yours. The camera keeps your light and defaults to the Standard view without a look. Light '
            'those shots for the contrast between their parts, not for an overall level, and expect shadows that are lifted and noisy '
            'rather than black. (`~/kit/cards/%s`)\n' % (which, CARD))


def note(role, contract, kw=None, cfg=None):
    """The text after a role's text ('' for nearly everybody): for the lead how to ask for such a camera; for the
    session of a shot that has one, what the build does and what is left to it; for the sessions that light or
    frame the whole scene, which shots have one. CONTRACT: the hand-over contract (a path or the object)."""
    try:
        if not on(cfg):
            return ''
        if role in LEAD_ROLES:
            return _lead(mode(cfg))
        kinds = kinds_of(contract) if role in SHOT_ROLES + SCENE_ROLES else {}
        if not kinds:
            return ''
        if role in SCENE_ROLES:
            return _scene(role, kinds)
        sid = str((kw or {}).get('SID') or '').upper()
        return _shot(sid, kinds[sid]) if sid in kinds else ''
    except Exception:
        return ''
