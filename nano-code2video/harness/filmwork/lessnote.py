# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""lessnote.py: a change that was asked for is not a loss.

Two guards stop a version that shows less than the one before it: the gates of a revision (a `must_see` part that
is no longer seen, fewer visible pieces than `fix_keep` allows) and the round-2 guard of a package (sched.seen_less:
fewer pieces and a smaller share of the frames). They are there for a session that empties the picture by
mistake. They cannot tell that from a note that asked for exactly this: a thing made smaller, hidden or taken away.
The words of a note never decide such a thing here; a hint does, as `unlock` does for the camera. The line

    less: ID, ID

names the packages of which less is to be seen: among the first lines of a revision's note (`RUN/notes/<SHOT>.md`,
read by revise.one_part), and at the top of a package's round-2 notes (`RUN/notes/<ID>.md`, above the reviewers'
text that the run appends). For the packages it names, and for no other, the guards keep quiet, and the record
says that they did:

    revision   `must_see:<ID>` of a named package is released (and `must_see_ok` when every part the revision does
               not show is a named one); the pieces of the named packages are left out of both counts of the keep
               rule. The record of the candidate carries `freed` and `less`, and the session is told.
    round 2    the version of a package whose own notes ask for less of it is not refused by the guard; what was
               read is recorded as before, with `asked: less` and what the guard would have said, and a session
               that starts after the line was written is told.

What is lost of any other package still stops the version, and whether the smaller picture is the right one is
what the judges of the change decide. Without the line nothing in this file does anything: the same prompts, the
same decisions, the same records."""
import re
from pathlib import Path

FLOOR = .001                                         # a part counts as seen from this share of the picture (sched.new_failures)


def ids(val):
    """The value of a line `less:` as package ids in the contract's spelling; None when it is not a list of ids."""
    ws = [w.strip() for w in re.split(r'[,;]', str(val)) if w.strip()]
    if not ws or not all(re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}', w) for w in ws):
        return None
    return [re.sub(r'[^A-Z0-9]', '', w.upper()) for w in ws]


# ---------------------------------------------------------------- a revision (revise.py)
def released(rule, note, after):
    """Does the note's `less` release this newly failed rule of the delivered shot? `after`: the revision's check."""
    less = note.get('less') or []
    if not less:
        return False
    if rule.startswith('must_see:'):
        return rule.split(':', 1)[1] in less
    if rule == 'must_see_ok':
        gone = [k for k, v in ((after or {}).get('must_see') or {}).items() if not v >= FLOOR]
        return bool(gone) and all(k in less for k in gone)
    return False


def pieces(cand, n0, n1, before, after, note):
    """The visible pieces the keep rule compares (delivered, revision), without those of the packages the note asks
    less of; the candidate's record gets what was left out. Without the hint: the two numbers as they came."""
    less = note.get('less') or []
    if not less:
        return n0, n1

    def named(check):
        by = ((check or {}).get('visible') or {}).get('by_package') or {}
        return sum(int((by.get(k) or {}).get('pieces_ge_64px') or 0) for k in less)
    m0, m1 = min(n0, named(before)), min(n1, named(after))
    cand['less'] = dict(parts=less, pieces_left_out=[m0, m1], pieces_counted=[n0 - m0, n1 - m1])
    return n0 - m0, n1 - m1


def words(note):
    """What the session of a revision is told about its gates when its note carries the hint; '' without."""
    less = note.get('less') or []
    if not less:
        return ''
    return ('. By its line `less` the writer also asked that less of %s be seen: the visible pieces of %s are not '
            'counted in the rule against emptying the frame (below), and a `must_see` rule that fails only for %s does '
            'not count against your revision; anything else that disappears still does'
            % (', '.join(less), 'that package' if len(less) == 1 else 'those packages', 'it' if len(less) == 1 else 'them'))


# ---------------------------------------------------------------- round 2 of a package (sched.py)
LINE = re.compile(r'^\s*less\s*:\s*(.*?)\s*$', re.I)


def of_file(path):
    """The packages the first lines of a notes file ask less of: its leading lines `less: ...`, up to the first
    line that is anything else. [] for a file without them, or without the file."""
    try:
        lines = Path(path).read_text(errors='replace').split('\n')
    except OSError:
        return []
    out = []
    for ln in lines:
        if not ln.strip():
            continue
        m = LINE.match(ln)
        got = ids(m[1]) if m else None
        if got is None:
            break
        out += [k for k in got if k not in out]
    return out


def round2(path, pid, refuse, ev):
    """seen_less()'s (refuse, what was read) for a package whose own notes ask for less of it: not refused."""
    if pid not in of_file(path):
        return refuse, ev
    return False, dict(ev, asked='less', guard_would_refuse=bool(refuse))


def r2_fill(path, pid):
    """The words of the round-2 text about the guard, for a package whose notes ask for less of it; {} without."""
    if pid not in of_file(path):
        return {}
    return dict(R2_RULE=' (the first line of your notes asks that less of your package be seen, so a version of '
                        'which the cameras see less is not dropped for that)')
