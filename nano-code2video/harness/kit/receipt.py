# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The receipt of a step that stops: what stopped, at which limit, what it measured against what it was allowed.

A task of the harness is a chain of steps (a build, a check, a reel, a proof). When one of them stops because a
limit cannot be met (the time it has left, a size, a count), it knows three things that nobody can read out of a
return code: which step it was, which limit, and the two numbers. It says them here, in one small file in the work
folder of the task, beside what it prints:

    out/failed.json     {"step": "reel", "limit": "clock", "measured": 31.0, "allowed": 12.4, "unit": "minutes",
                         "said": "REEL ERROR: the reel does not fit its time: ..."}

    step       the step that stopped, a word (check, reel, ...)
    limit      the limit it stopped at, a word. `clock`: the machine time the task had; the work is not at fault, and
               the same task with more time, or a cheaper picture, can end well
    measured   what the step needs or found, and `allowed` what it had or may have, both in `unit`
    said       the sentence the step printed

The node copies the receipt into the record of the task's end (agent.py, failure.py), which is where the scheduler
reads why a task failed. A receipt explains a failure. It admits nothing: a task that failed has no result whatever
its receipt says, and a task that ended well has none.

Plain Python, no Blender: the kit writes with failed(), the node reads with read(), from this one file.
"""
import json
import math
import re
from pathlib import Path

FILE = 'failed.json'
WORD = re.compile(r'[a-z][a-z0-9_]{0,23}\Z')
SAID = 600                 # characters of the sentence that are kept


def _number(x):
    try:
        return round(float(x), 3) if type(x) in (int, float) and math.isfinite(x) else None
    except OverflowError:                               # a whole number too large for a float
        return None


def clean(d):
    """The receipt in d as far as it is one: two words, two numbers or none, a unit, one line of text. None for
    anything else. Both sides go through this, so a file somebody else wrote there is taken by the same rule."""
    if not isinstance(d, dict) or not all(isinstance(d.get(k), str) and WORD.match(d[k]) for k in ('step', 'limit')):
        return None
    unit = d.get('unit') if isinstance(d.get('unit'), str) else ''
    said = d.get('said') if isinstance(d.get('said'), str) else ''
    return dict(step=d['step'], limit=d['limit'], measured=_number(d.get('measured')), allowed=_number(d.get('allowed')),
                unit=unit[:16], said=' '.join(said.split())[:SAID])


def failed(out, step, limit, measured=None, allowed=None, unit='', said=''):
    """Called by a step that stops at a limit, right before it exits with an error: out is the task's out/ folder.
    A step that cannot write there stops as it would have without a receipt."""
    rec = clean(dict(step=step, limit=limit, measured=measured, allowed=allowed, unit=unit, said=said))
    try:
        if rec is None:
            raise ValueError('step and limit are words')
        tmp = Path(out) / ('.' + FILE + '.tmp')
        tmp.write_text(json.dumps(rec))
        tmp.replace(Path(out) / FILE)
    except (OSError, ValueError) as e:
        print('receipt.py: no receipt written (%s)' % e, flush=True)
    return rec


def read(out):
    """The receipt in a task's out/ folder, or None. The file is not trusted: a small regular file, read once."""
    p = Path(out) / FILE
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 4096:
            return None
        return clean(json.loads(p.read_text()))
    except (OSError, ValueError, RecursionError):       # unreadable, no JSON, or brackets nested a thousand deep
        return None
