# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""courseuse.py: what the scene scheduler does for a scene that travels along a route (kit/course.py).

A scene asks for it by naming the card in its config: `must_cards: ["course.md"]`, or by listing the card with
`kit_cards` (sched.py, the table of cards): the route is on where the card is. Without that nothing here does
anything: the card is not listed to the sessions (so their prompts are, byte for byte, those of a kit without it),
and a `course.json` that a lead happens to write is left where it is, as before.

sched.py calls four functions, one line each:

    courseuse.listed(name, CFG, KITX)            cards_list: is this card shown to the sessions of this scene?
    courseuse.hand(out, HAND, CFG, KITX, picked) hand_over: the route the lead (or the solo session) wrote as
                                                 `out/course.json` goes into the hand-over, so that the base, every
                                                 builder, the light, the shots and the sound load the same bytes
                                                 (beside `base.py`, in `out/`); -> None, or
                                                 {'course.json': why it cannot be handed over} (the lead tries again)
    courseuse.live(HAND, folder, CFG, KITX)      the same route beside the builders' modules where other sessions
                                                 run them (`out/live`): a module there that opens the route beside
                                                 itself finds the hand-over's bytes
    courseuse.sound_files(files, HAND, CFG, KITX) the sound session's files: the route of the hand-over, never a
                                                 newer copy of a shared one (a route that changed since the
                                                 hand-over stops the scene with QuestionChanged, as a changed
                                                 question does everywhere else)

The route may also come from outside, as one of the scene's `shared` files named course.json (a film's showrunner
writes it once for all its scenes); then the lead must leave it as it is.
"""
import json
from pathlib import Path

import evidence
import lib

CARD, NAME = 'course.md', 'course.json'


def on(cfg, kitx):
    """The route is on where the course's card is: named in `must_cards`, or listed by `kit_cards` (the key of the
    scheduler's table of cards: "all", or a list that names the card with or without ".md")."""
    cards = cfg.get('kit_cards')
    listed = cards == 'all' or (isinstance(cards, list) and any(n in (CARD, CARD[:-3]) for n in cards))
    return (CARD in (cfg.get('must_cards') or []) or listed) and (Path(kitx) / 'course.py').is_file()


def listed(name, cfg, kitx):
    """Every card of the kit is listed to every scene, except this one: it is for scenes that ask for it."""
    return name != CARD or not (Path(kitx) / 'course.py').is_file() or on(cfg, kitx)


def _plain(p):
    """Is this a regular file that holds one JSON object?"""
    if p.is_symlink() or not p.is_file():
        return False
    try:
        return isinstance(json.loads(p.read_text()), dict)
    except (OSError, ValueError):
        return False


def _shared(cfg):
    return [Path(p) for p in (cfg.get('shared') or []) if Path(p).name == NAME]


def hand(out, hand_dir, cfg, kitx, picked):
    if not on(cfg, kitx):
        return None
    out, dst = Path(out), Path(hand_dir) / NAME
    dst.unlink(missing_ok=True)                     # a second lead may have written a base with no route at all
    src, shared = out / NAME, _shared(cfg)
    if (shared or src.exists()) and any(p and Path(p).parent != out for p in picked):
        # an earlier version of the base that still built is kept without the route it was written for
        return {NAME: 'the base is an earlier version that built, and no route was kept with it'}
    if shared:
        if len(shared) != 1 or not _plain(shared[0]):
            return {NAME: 'the shared route must be one JSON object in a regular file'}
        if src.is_file() and not src.is_symlink() and evidence.digest(src) != evidence.digest(shared[0]):
            return {NAME: 'the route was given to this scene from outside and has been changed: leave it as it is'}
    if src.exists() or src.is_symlink():
        if not _plain(src):
            return {NAME: 'out/course.json must be one JSON object in a regular file'}
        lib.copy_into(src, dst)
    return None


def live(hand_dir, folder, cfg, kitx):
    """The route of the hand-over, beside the builders' modules that the light, the layers and the shots run from
    `out/live`. The card tells a module to load the route from the folder of `base.py`; one that looks beside
    itself would find nothing in that folder, and its region would be missing from every shot."""
    src, dst = Path(hand_dir) / NAME, Path(folder) / NAME
    if on(cfg, kitx) and src.is_file() and not (dst.is_file() and evidence.digest(dst) == evidence.digest(src)):
        lib.copy_into(src, dst)


def sound_files(files, hand_dir, cfg, kitx):
    if not on(cfg, kitx):
        return files
    route = Path(hand_dir) / NAME
    for p in _shared(cfg):                          # the picture was built on the route of the hand-over: the sound hears that one
        if not route.is_file() or not p.is_file() or evidence.digest(p) != evidence.digest(route):
            raise lib.QuestionChanged('the shared course.json changed since the hand-over')
    files = [(p, rel) for p, rel in files if Path(p).name != NAME]
    if route.is_file():
        files.append((route, 'out/' + NAME))
    return files
