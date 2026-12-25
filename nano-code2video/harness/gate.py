# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""One way for a run to stop and wait.

A scene stops and waits when one of its gates refuses to go on: a shot without enough successful authors, a shot
whose evidence is gone or was changed, a contest without one valid ballot, a cached answer whose question changed.
Waiting is not failing. Nothing is written off, no failed.flag is written, and the run goes on from where it stopped.

    RUN/blocked.json    {"state": "WAITING", "stage": "4-shots", "reason": "shot S2 needs 2 successful authors, ...",
                         "at": 1766200000.0, "since": 1766200000.0, "resume": ["...", "..."], "kind": "Refused",
                         "run": "ccd_3"}
    POOL/alarm.log      2026-12-20 12:00:00 ccd_3 BLOCKED 4-shots: shot S2 needs ... | resume: ...

state    WAITING for a scene. The film driver writes the same file in its own run with WAITING_FOR_SCENES and
         `scenes`, the names of the scene runs it waits for. When such a scene is released here or taken back by
         redo.py, and no other scene of that list still waits or has failed, the film's marker is moved as well.
stage    the stage that was running when the gate refused
reason   the refusal, in the gate's words
at       when this marker was written (seconds); since: when the same refusal was first written, if it came back
         after a resume
resume   how to go on, the likeliest way first; plain sentences with the commands in them
kind     the name of the refusal in the code
The line in alarm.log goes to the pool the run belongs to (the folder above it when that has a runs.txt, else the
run itself), in the format of the pool's other alarms. The film's record (events.jsonl, see records.py) gets one
line `block` when the marker is written and one line `resume` when it is taken away, by whichever way.

The scheduler leaves with exit code 2. A failure leaves with 1, a good end with 0, a release that does not match
with 78 and without a marker (a process that runs other code than the run was pinned to writes nothing into it; the
pool's agent raises that alarm). While the marker is there, the pool starts no scheduler for the run and the film
driver counts the scene as held.

    python3 gate.py RUN              show the marker of a run that waits
    python3 gate.py RUN --resume     move the marker to RUN/previous-block.json: a node of the pool starts the
                                     scheduler again by itself (nothing runs in this shell)
    python3 sched.py RUN --resume    the same, and the scheduler runs in this process (for a run without a pool)
redo.py moves the marker with the other end flags when it takes a run back to an earlier stage.

The time a run waits does not count against its tasks. A task that sat in the queue when the run stopped keeps the
time it had left: every wait that is over is a line in RUN/waited.jsonl, and hold.shift adds the waits (with the
holds on the accounts) to the deadlines of the run's tasks. Without that such a task was reported lost at the moment
the run was released.
"""
import json
import os
import sys
import time
from pathlib import Path

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)

EXIT = 2
MARKER, PREVIOUS = 'blocked.json', 'previous-block.json'
WAITED = 'waited.jsonl'                 # the waits of a run that are over, one line each: {"from": ..., "to": ...}


def note(run, ev, **kw):
    """One line in the film's record. A record that cannot be written never matters to the run."""
    try:
        import records
        records.event(run, ev, **kw)
    except Exception:
        pass


def pool_of(run):
    run = Path(run)
    return run.parent if (run.parent / 'runs.txt').is_file() else run


from fileio import read_json_dict as read


def waiting(run):
    """The marker of a run that waits, or None."""
    return read(Path(run) / MARKER)


def waits(run):
    """When this run stood still to wait: [(start, end or None)], the waits that are over (RUN/waited.jsonl) and the
    one that is open now (the marker). The clocks of the run's tasks stand still for that time: hold.shift adds it
    to their deadlines on both sides, the scheduler's and the node's, like a hold on an account."""
    run, out = Path(run), []
    try:
        for line in (run / WAITED).read_text().split('\n'):
            try:
                rec = json.loads(line)
                out.append((float(rec['from']), float(rec['to'])))
            except (ValueError, KeyError, TypeError):
                pass
    except OSError:
        pass
    try:
        out.append((float((waiting(run) or {})['at']), None))
    except (KeyError, TypeError, ValueError):
        pass
    return out


def wait_over(run, rec, by=None):
    """Write down that the wait with the marker `rec` is over now. Called before the marker is moved, so that no
    reader finds the run with neither; a wait that is written twice counts once."""
    try:
        line = {'from': float(rec['at']), 'to': time.time(), 'stage': rec.get('stage'), 'by': by}
        with open(Path(run) / WAITED, 'a') as f:
            f.write(json.dumps(line) + '\n')
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        pass


def block(run, stage, reason, resume, state='WAITING', kind=None, **more):
    """Write the marker and the alarm line; returns the exit code of a run that waits. more: further fields of the
    marker (the film's `scenes`)."""
    run, now = Path(run), time.time()
    reason = ' '.join(str(reason).split())
    old = read(run / PREVIOUS) or {}
    same = (old.get('stage'), old.get('reason')) == (stage, reason)
    rec = dict(state=state, stage=stage, reason=reason, at=now, since=(old.get('since') or old.get('at') or now) if same else now,
               resume=[str(x) for x in resume], run=run.name)
    if kind:
        rec['kind'] = kind
    rec.update((k, v) for k, v in more.items() if k not in rec)
    tmp = run / ('.%s.%d' % (MARKER, os.getpid()))
    tmp.write_text(json.dumps(rec, indent=1))
    os.replace(tmp, run / MARKER)                    # whole or not at all
    try:
        with open(pool_of(run) / 'alarm.log', 'a') as f:
            f.write('%s %s BLOCKED %s: %s | resume: %s\n' % (time.strftime('%F %T'), run.name, stage, reason[:300],
                                                            rec['resume'][0] if rec['resume'] else '-'))
    except OSError:
        pass
    note(run, 'block', stage=stage, state=state, kind=kind, reason=reason[:300], since=rec['since'])
    return EXIT


def resume(run):
    """Take the marker away so that the run goes on. Returns what it said (and under `released` the films that go on
    with it), or None when the run was not waiting."""
    run = Path(run)
    rec = waiting(run)
    wait_over(run, rec)
    try:
        os.replace(run / MARKER, run / PREVIOUS)
    except FileNotFoundError:
        return None
    rec = rec or {}
    try:
        waited = round(time.time() - float(rec.get('at')), 1)
    except (TypeError, ValueError):
        waited = None
    note(run, 'resume', stage=rec.get('stage'), kind=rec.get('kind'), waited_s=waited)
    return dict(rec, released=release_waiters(run))


def release_waiters(run):
    """This run goes on (released here, or taken back by redo.py): a film of its pool that stopped to wait for it
    goes on as well, unless another scene it waits for still waits or has failed. Without this the scene ends and
    the film is never cut until somebody remembers to release it too. Returns the names of the films released."""
    run, freed = Path(run), []
    pool = pool_of(run)
    try:
        listed = [Path(x.strip()) for x in (pool / 'runs.txt').read_text().split('\n') if x.strip()]
    except OSError:
        return freed
    for film in listed:
        rec = waiting(film) or {}
        scenes = rec.get('scenes')
        if film == run or not isinstance(scenes, list) or run.name not in scenes:
            continue
        if any((pool / str(n) / f).exists() for n in scenes if n != run.name for f in (MARKER, 'failed.flag')):
            continue                                 # the scene that is released last takes the film with it
        wait_over(film, rec, by=run.name)
        try:
            os.replace(film / MARKER, film / PREVIOUS)
        except OSError:
            continue
        freed.append(film.name)
        note(film, 'resume', state=rec.get('state'), kind=rec.get('kind'), released_with=run.name)
    return freed


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    target = Path(sys.argv[1]).resolve()
    if not (target / 'stage').is_dir():
        sys.exit('%s is not a run folder' % target)
    marker = waiting(target)
    if marker is None:
        print('%s does not wait (no %s)' % (target.name, MARKER))
    elif '--resume' in sys.argv[2:]:
        was = resume(target) or {}
        print('%s: the marker is now %s; a node of the pool starts the scheduler again' % (target.name, PREVIOUS))
        for name in was.get('released') or []:
            print('%s had stopped to wait for it: its marker is moved too, a node of the pool starts its driver' % name)
    else:
        print(json.dumps(marker, indent=1))
