# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""failure.py: why a task failed, kept where the scheduler reads it.

A node publishes the folder a task worked in only when the task ended well (agent.publish points `work` at the
attempt then). After a failure `work` still shows the inputs, and all the task said of its end lies in the folder
of the attempt: the log of its build, and the receipt of the step that stopped (kit/receipt.py). That is right for
results, since a failed output is never one. It was wrong for the diagnosis, which read `work` too and so found
nothing: a lock that had ended on its clock was told to the operator as a shot without successful authors.

So the record of a task that failed (RUN/q/done/NAME.json, and log/exit.json in its folder) says two things more:

    "failed_in": "attempt-ab12cd34"      the folder of the attempt, which stays where it is
    "failure": {"step": "reel", "limit": "clock", "measured": 31.0, "allowed": 12.4, "unit": "minutes", "said": "..."}
                                         the receipt of the step that stopped, when it left one; the node's own
                                         (step "task") when `timeout` ended the command at the task's clock

  record()   the node, at the end of a task that did not end well: these two keys
  out()      the out/ folder the last attempt of a task wrote into: `work` after success, the attempt after a
             failure. For a record from before the receipt, the attempt is the last row of log/passes.jsonl
  of()       the typed receipt in a record, or None
  build_log() the build log a message names for a task: the failed attempt's, where the task failed
  locks()    the gate of the shots: which versions have an author who delivered and a lock that failed, with the
             step that did not end and what each lock said last, for the sentence of the wait

Nothing here admits anything: a task with a receipt has failed. The receipt and the attempt's log only choose the
sentence a person reads and the locks that `take.py RUN --locks` puts aside to be run again.
"""
import importlib.util
import json
import sys
from pathlib import Path

import c2vtree

HERE = c2vtree.ROOT
CLOCK_RCS = (124, 137)     # `timeout` ended the command at the task's hard limit (and its kill ten seconds later)


def kit(name):
    """A module of the kit, loaded by its path (the kit is not on the scheduler's path, and its files switch
    Python's byte-code cache off for themselves: that stays theirs)."""
    keep = sys.pycache_prefix, sys.dont_write_bytecode
    spec = importlib.util.spec_from_file_location('c2v_kit_' + name, HERE / 'kit' / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.pycache_prefix, sys.dont_write_bytecode = keep
    return mod


receipt = kit('receipt')


def record(work, rc, task):
    """agent.publish, for a task that did not end well: what its record says beside the return code."""
    out = dict(failed_in=Path(work).name)
    try:
        got = receipt.read(Path(work) / 'out')
    except Exception:                                   # whatever lies there: the record of the task's end is written
        got = None
    if got is None and rc in CLOCK_RCS:
        got = receipt.clean(dict(step='task', limit='clock', allowed=task.get('minutes'), unit='minutes',
                                 said='the task was stopped at the end of its clock'))
    if got:
        out['failure'] = got
    return out


def of(done):
    """The receipt in the record of a task's end; None for a task that ended well or left none."""
    return receipt.clean(done.get('failure')) if isinstance(done, dict) and done.get('rc') != 0 else None


def out(d, done):
    """The out/ folder that the last attempt of the task in d wrote into."""
    d = Path(d)
    if isinstance(done, dict) and done.get('rc') != 0:
        name = done.get('failed_in')
        if name is None:                                # a record from before the receipt: the task's own list of its passes
            try:
                rows = [json.loads(x) for x in (d / 'log' / 'passes.jsonl').read_text().splitlines() if x.strip()]
                name = rows[-1].get('work') if rows and isinstance(rows[-1], dict) else None
            except (OSError, ValueError):
                name = None
        if isinstance(name, str) and name.startswith('attempt-') and Path(name).name == name \
                and (d / name).is_dir() and not (d / name).is_symlink():
            return d / name / 'out'
    return d / 'work' / 'out'


def build_log(shown):
    """The build log a person is sent to. shown: the out/ folder that the task's `work` shows (RUN/s/NAME/work/out),
    as a message used to name it. After a failure `work` shows the inputs, which have no log: then it is the log of
    the attempt that failed (out). A task that ended well, or has not ended, keeps the path it had."""
    import lib
    d = Path(shown).parents[1]
    return out(d, lib.read_json(d.parents[1] / 'q' / 'done' / (d.name + '.json'), None)) / 'build.log'


def lock_step(out, got):
    """The step of a lock that did not end: the one its receipt names, else by what the attempt left behind (the
    build saves the shot's file last, the check writes check.json last, the reel of a long take follows them)."""
    if got and got['step'] != 'task':
        return got['step']
    if not list(Path(out).glob('scene_*.blend')):
        return 'build'
    return 'reel' if (Path(out) / 'check' / 'check.json').is_file() else 'check'


def locks(run, candidates):
    """(words, ways) for the sentence of a shot that has too few usable versions: the versions whose lock task
    failed although their author delivered, each with the step that did not end, how the task ended and what it
    said last (deliver.reason reads the attempt's log), and the way on when a machine clock ended one. ('', [])
    when no lock task failed."""
    import deliver
    import lib
    run, said, clock = Path(run), [], False
    for c in candidates:
        if not isinstance(c, dict) or c.get('valid') or not c.get('name'):
            continue
        task = 'lock_' + c['name']
        done = lib.read_json(run / 'q' / 'done' / (task + '.json'), None)
        if not isinstance(done, dict) or done.get('rc') == 0:
            continue
        got = of(done)
        clock = clock or bool(got and got['limit'] == 'clock') or done.get('rc') in CLOCK_RCS
        how = deliver.reason(task, done)
        if got and got['said']:                         # the step's own sentence before the tail of a log
            how['said'] = got['said'][:deliver.TAIL]
        step = '' if done.get('lost') else 'in its %s, ' % lock_step(out(run / 's' / task, done), got)
        said.append('%s: %s%s%s' % (c['name'], step, deliver.words(how), ' (%s)' % how['log'] if how.get('log') else ''))
    if not said:
        return '', []
    ways = ['to repeat only the locks that a machine clock ended: raise "lock_min" in %s, then python3 %s %s --locks (it puts '
            'these locks aside; no author is asked again), then python3 %s %s --resume'
            % (run / 'config.json', HERE / 'drivers' / 'take.py', run, HERE / 'gate.py', run)] if clock else []
    return ('. The author delivered and the lock failed for %s' % '; '.join(said[:4])), ways
