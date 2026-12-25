# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a check looked at, out of what it should have looked at.

A check that is bounded (by a clock, by a number of pictures, by the seats that answered) returns the shape of a
pass when it found nothing, also where it did not look. This module gives such a result one form, so that the
program that reads it can tell "nothing found" from "not looked at":

    seen(looked, of)   ->  dict(looked, of, status)        status: 'complete', 'partial' or 'not observed'

`not observed` is a result of its own: it is no pass, no fail and no tie, and the rule that reads it treats it as
missing (asks again where it can, else says so and decides nothing on it). Plain Python, no Blender: the readers
are the scheduler's programs (take.py, revfilm.py, pilots.py, sched.py); a check inside the kit writes the two
numbers and the reader gives them their status here.
"""
COMPLETE, PARTIAL, NOT_OBSERVED = 'complete', 'partial', 'not observed'


def seen(looked, of, why=None):
    """The coverage of one result. looked: how many of the things the check was to look at (frames, shots, seats)
    it did look at; of: how many there were. why: what kept it from the rest, where the check knows."""
    looked, of = max(0, int(looked or 0)), max(0, int(of or 0))
    status = COMPLETE if looked >= of else PARTIAL if looked else NOT_OBSERVED      # nothing to look at is complete
    return dict(dict(looked=looked, of=of, status=status), **({'why': str(why)} if why and status != COMPLETE else {}))


def observed(c):
    """Did the check see anything at all? A record without coverage (an older one) is taken at its word."""
    return not isinstance(c, dict) or c.get('status') != NOT_OBSERVED


def complete(c):
    return not isinstance(c, dict) or c.get('status') == COMPLETE


def walk(w, frames=None):
    """The coverage of a lock's walk through every frame (kit/reel.walk writes `frames` of `of`, or `error`; frames:
    the length of the shot, for a walk that failed before it knew). None where the lock made no walk."""
    if not isinstance(w, dict) or not w:
        return None
    if w.get('error'):
        return dict(seen(0, w.get('of') or frames), status=NOT_OBSERVED, why=str(w['error']))
    return seen(w.get('frames'), w.get('of') or frames, 'its time ran out')


def void(answer):
    """A judge's answer by a card of items (judge/close_schema.json) that holds no observation: it gives items, and
    says "cannot tell" on every one of them. The judge did not see the thing it was asked about; its overall
    choice is then a guess about a picture that does not hold the answer, and counts for neither side."""
    checks = answer.get('checks') if isinstance(answer, dict) else None
    return bool(checks) and all(isinstance(c, dict) and c.get('verdict') == 'cannot tell' for c in checks)
