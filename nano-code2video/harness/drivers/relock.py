# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The named form of take.py RUN --locks. Keep the old question until the scheduler asks it again."""
import argparse
import fcntl
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import failure
import gate
import lib
import records
import take


def repeat(run, name, minutes, by, dry):
    if not by.strip() or not by.isprintable():
        raise ValueError('--by needs the name of the person who decided')
    if Path(name).name != name or not name.startswith(('lock_', 'reel_look_')):
        raise ValueError('--only needs one task name, such as lock_S1a')
    marker = gate.waiting(run) or {}
    stage = marker.get('stage')
    finish = name.startswith('reel_look_')
    stages = ('5b-look', '5-revise') if finish else ('1-solo', '4-shots', '5-revise')
    if (marker.get('state') != 'WAITING' or stage not in stages or marker.get('kind') not in ('LockClock', 'Refused')
            or any((run / n).exists() for n in ('stop.flag', 'failed.flag', 'farm/open', 'stage/%s.json' % stage))):
        raise ValueError('the scene must be waiting in the unfinished stage of ' + name)

    d = run / 's' / name
    journal, end = (run / part / (name + '.json') for part in ('tasks', 'q/done'))
    task, done = lib.read_json(journal), lib.read_json(end)
    if not task or not done or task['name'] != name or done['name'] != name or Path(task['dir']) != d:
        raise ValueError('missing or wrong task or result for ' + name)
    lib.release.verify_task(run, task)
    start = lib.read_json(run / 'stage' / ('.%s.start' % stage))
    if not take.good(start) or not start <= task['born'] <= marker['at']:
        raise ValueError('%s does not belong to stage %s' % (name, stage))
    if (task['kind'] != 'cmd' or done['kind'] != 'cmd' or not task.get('excl') or task.get('clock') != 'start'
            or done.get('lost') or 'generation' in done or not failure.of(done) or not take.ran_out(run, None, name)):
        raise ValueError('no failed machine clock receipt for ' + name)
    if (os.readlink(d / 'work') != 'inputs' or failure.out(d, done).parent.name != done.get('failed_in')
            or not task['question'] == done['question'] == lib.task_question(d, 'cmd', task)):
        raise ValueError('changed attempt or task question for ' + name)
    if any(p.name.partition('@')[0].endswith('_' + name + '.json') for sub in ('todo', 'run')
           for p in (run / 'q' / sub).iterdir()):
        raise ValueError('still in the queue: ' + name)

    cfg = lib.read_json(run / 'config.json')
    cap = take.NODE_MIN - take.NODE_SPARE
    if finish:
        cap = take.reel.REEL_MIN[1] + 1
    elif any('--set' in str(v) for v in (cfg.get('variants') or [])):
        cap -= take.VARIANT_MORE                           # variant.remake adds time to the journalled lock
    old = task['minutes']
    if not take.good(minutes) or not old < minutes <= cap:
        raise ValueError('give this task more than %g minutes and at most %g' % (old, cap))
    what = 'repeat only %s, from %g to %g minutes, by %s' % (name, old, minutes, by)
    print(what + (' (dry run)' if dry else ''))
    if dry:
        return

    # Keep the same queue allowance and grace. The node starts this clock at claim. Neither the
    # session nor its command is replaced. Only lib.submit can requeue it after checking both.
    now = time.time()
    delay = now - task['born'] + 60 * (minutes - old)
    retry = dict(task, minutes=minutes, born=now, deadline=task['deadline'] + delay, hard=task['hard'] + delay,
                 attempt=done.get('attempt', 0) + 1)
    dst = Path(tempfile.mkdtemp(prefix='relock-' + time.strftime('%m%d-%H%M%S-'), dir=run))
    shutil.copyfile(journal, dst / 'task.json')
    lib.write_json(dst / 'decision.json', dict(by=by, at=now, stage=stage, task=name, question=task['question'],
                                               was=old, minutes=minutes, failure=done['failure']))
    lib.write_json(journal, retry)
    try:
        end.rename(dst / 'done.json')                      # the last step before the wait can end
    except OSError:
        os.replace(dst / 'task.json', journal)
        raise
    records.manual(run, what + ', saved in ' + dst.name, who=by)
    gate.resume(run)
    print('saved the old task and result in %s, released the scene' % dst)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('run', type=Path)
    p.add_argument('--locks', action='store_true', required=True)
    p.add_argument('--only', required=True)
    p.add_argument('--minutes', required=True, type=float, help='new total minutes for this task')
    p.add_argument('--by', required=True)
    p.add_argument('--dry', action='store_true')
    a = p.parse_args()
    run = a.run.resolve()
    try:
        # Two operators selecting a lock in the same wait may release it only once.
        path = run / gate.MARKER
        with path.open() as fp:
            fcntl.flock(fp, fcntl.LOCK_EX)
            if not os.path.samestat(os.fstat(fp.fileno()), path.stat()):
                p.error('the wait changed')
            repeat(run, a.only, a.minutes, a.by.strip(), a.dry)
    except (OSError, ValueError, KeyError, TypeError, lib.QuestionChanged) as e:
        p.error(str(e))
