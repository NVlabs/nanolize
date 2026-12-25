# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Does a further pass of a session fit the time its task has left? Asked by the node agent when a session has handed
in and may be given another pass (agent.reap), and when the pass is told its clock.

A session that hands in before its deadline can get a further pass on the same files (task field `topup`: the rest
of its time for a session that stopped early, or a review of its own result in a run without a deadline, config
`nolimit`). The agent used to start one whenever more than seven minutes were left, a review pass was told that
there is no deadline, and the session was stopped at the hard end of its task all the same. A pass that is stopped
is thrown away whole (the hand-in before it stands), and the stage waits for it meanwhile.

What is measured here is the session's own hand-in window: how long it took, in the pass that has just ended, from
its last change of a delivered module to its hand-in. That is the time its check of the picture and its hand-in
cost on this scene, on this machine. A further pass is admitted when, with that window kept free at the end, more
working time is left than the floor the agent always asked for; and the pass is told the true clock and when to stop
changing things. A pass that fits is started as before. One that is not admitted costs nothing: the hand-in is
released to the next stage at once, and the record of the task says why (`topup_skipped`).

Environment `PILOT_PASS_FIT=0` gives the node the rule and the review note as they were."""
import os
from pathlib import Path

ON = os.environ.get('PILOT_PASS_FIT', '1') == '1'
FLOOR = 420.0       # seconds of working time under which no further pass is started: the agent's rule as it was
STOP = 180.0        # the least time before the end at which a pass is told to stop changing things: the three minutes
                    # the agent's note for a session that stopped early has always named

REVIEW_NOTE = ('NOTE: you have already worked on this task and handed in; your files are in ~/work as you left them. '
               'This is review pass %d of at most %d. Whatever the task below says about time, this pass has %d minutes: '
               '`timeleft` shows what is left, and when it is over the session is stopped. A pass that is stopped is '
               'thrown away whole and your earlier hand-in stands, so end this pass yourself: when `timeleft` shows '
               'under %d minutes, stop changing things, put the files in a working state and hand in (that is how long '
               'your last pass took from its last change to its hand-in, or three minutes if that is more). First copy '
               'what works to a safe place (for example `cp -r ~/work/out /tmp/out_safe`). Then look at your result as '
               'a stranger would, on pictures: the whole frame first, then 1:1 crops, then what moves. Write down the '
               'three weakest things you see, the ones that would give the picture away on a cinema screen, and deal '
               'with as many as the time allows, the worst first: change it, check it on a picture, keep the change '
               'only if the picture is better. If, after looking honestly, nothing is weak any more, say so in your '
               'notes and hand in again without changes. The task follows.\n\n')


def window(work, start, now, first=True):
    """Seconds from the last change of a module the session delivers (work/out/*.py) in the pass that began at
    `start` to `now`, the end of that pass. Its own files only: a link to a module of somebody else says nothing
    of this session. A further pass (first=False) that changed no module looked, checked and handed in: the whole
    of it is its window. 0.0 where nothing is measured (the session delivers no module, its first pass changed
    none of those it was given, the folder cannot be read): the rule is then the floor alone, as before."""
    own, last = False, None
    try:
        for p in (Path(work) / 'out').glob('*.py'):
            if p.is_file() and not p.is_symlink():
                own, m = True, p.stat().st_mtime
                if m >= start:
                    last = max(last or 0.0, m)
    except OSError:
        pass
    if last is None:
        return max(0.0, now - start) if own and not first else 0.0
    return max(0.0, now - last)


def fits(task, win, now):
    """(True, '') when a further pass fits, else (False, why). A pass must have more than FLOOR seconds to work in
    before its hand-in window begins."""
    left = task['deadline'] - now
    if not ON or left <= FLOOR:                     # (under the floor nothing was started before either: no word needed)
        return left > FLOOR, ''
    if left - win > FLOOR:
        return True, ''
    return False, ('%.0f min are left; the last pass took %.0f min from its last change to its hand-in, and a further pass '
                   'would have under %.0f min to work in before that' % (left / 60, win / 60, FLOOR / 60))


def stop_min(win):
    """The minutes before its end at which a pass is told to stop changing things."""
    return max(1, int(-(-max(win, STOP) // 60)))


def review_note(n, most, task, win, now, old):
    """The note a review pass of a run without a deadline starts with: `old` (the agent's text, which says that there
    is no deadline) with the switch off, else the true clock."""
    if not ON:
        return old % (n, most)
    return REVIEW_NOTE % (n, most, max(1, int((task['deadline'] - now) / 60)), stop_min(win))
