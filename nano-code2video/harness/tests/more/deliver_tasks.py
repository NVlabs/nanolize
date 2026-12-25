# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A finishing code task that fails (deliver.finish): the second try, the reason, the record, the bounds.

The fault as it happened: the print of a caption ended after 8.5 s with exit 1. Its command sends all it says into
out/print.log, so the task's own log was empty; `work` still pointed to the inputs, so the path the scene's record
named held no log; the log in the folder of the attempt held two start-up lines; nobody tried again and nobody was
told. Here the same shape is made by hand (no scheduler, no Blender): the journal and the folders are the real ones
(lib.code_task), a node's part is played by `carry`."""
import shutil
import time

from _film import *

import deliver
import evidence

lib.pace = lambda: None
said = []
note = lambda *a: said.append(' '.join(str(x) for x in a))      # noqa: E731
src = root / 'src'
src.mkdir()
(src / 'S2.json').write_text('{"shot": "S2"}')
(src / 'fonts').mkdir()
(src / 'fonts' / 'a.ttf').write_bytes(b'font')
CMD = 'cd ~/work && tool track src/scene_s2.blend > out/print.log 2>&1 && tool all >> out/print.log 2>&1'
STARTUP = 'Blender 4.5 (stand-in)\nRead blend: "/home/c2v/work/src/scene_s2.blend"\n'


def hand_out(name):
    return lib.code_task(name, [(src / 'S2.json', 'out/onpicture/S2.json'), (src / 'fonts', 'out/onpicture/fonts')], CMD, ngpu=0, minutes=20,
                         ro=['%s:src' % src])


def carry(name, rc, text=None, seconds=8.5, **more):
    """What a node leaves of a code task (agent.py): a fresh copy of the inputs as the attempt, the task's own output
    (empty: the command keeps its words in a file of its own), the pass in passes.jsonl, the record of the end, and
    `work` pointed at the attempt only when it ended well."""
    d = run / 's' / name
    t = lib.read_json(run / 'tasks' / (name + '.json'))
    if more.get('lost'):                             # no node took it: the scheduler's own record (lib.wait), and no attempt
        return write(run / 'q' / 'done' / (name + '.json'), dict(name=name, question=t['question'], rc=-9, lost=True, start=None, end=2000.0))
    a = d / ('attempt-%04d' % len(list(d.glob('attempt-*'))))
    shutil.copytree(d / 'inputs', a)
    (d / 'log' / 'out.txt').write_text('')
    with open(d / 'log' / 'passes.jsonl', 'a') as f:
        f.write(json.dumps(dict(work=a.name)) + '\n')
    if text is not None:
        (a / 'out' / 'print.log').write_text(text)
    rec = dict(name=name, question=t['question'], node='n1', gpus=[], rc=rc, start=1000.0, end=1000.0 + seconds, kind='cmd', tries=1, attempt=0, **more)
    if rc == 0:
        (a / 'out' / 'frames.json').write_text('{"frames": 12}')
        rec['generation'] = a.name
        (d / 'work').unlink()
        (d / 'work').symlink_to(a.name)
    write(run / 'q' / 'done' / (name + '.json'), rec)


def look(key, out):
    return json.loads((out / 'frames.json').read_text())


def tasks():
    return sorted(p.stem for p in (run / 'tasks').glob('*.json'))


about = lambda key: dict(what='the print of the graphics', shot=key, lacks='shot %s goes out without its caption' % key)      # noqa: E731
rec_file = run / 'film' / 'delivery.json'

# 0. a task that ends well: its result, and nothing else (no task, no file, no line)
hand_out('gfxp_S1')
carry('gfxp_S1', 0)
got = deliver.finish({}, dict(S1='gfxp_S1'), lambda names: 1 / 0, about, inspect=look, log=note)
assert got == dict(S1=('gfxp_S1', dict(frames=12), '')) and tasks() == ['gfxp_S1'] and not rec_file.exists() and not said, (got, said)

# 1. the fault as it happened, then a second try that works
d = hand_out('gfxp_S2')
carry('gfxp_S2', 1, STARTUP)
assert os.readlink(d / 'work') == 'inputs' and not (d / 'work' / 'out' / 'print.log').exists() and (d / 'log' / 'out.txt').read_text() == ''
waited = []


def node(rc, text=None):
    def wait(names):
        waited.append(list(names))
        for n in names:
            if not (run / 'q' / 'done' / (n + '.json')).exists():      # (started again, the task has ended: the wait returns at once)
                carry(n, rc, text)
    return wait


got = deliver.finish({}, dict(S2='gfxp_S2'), node(0), about, inspect=look, log=note)
assert got['S2'] == ('gfxp_S2r', dict(frames=12), '') and waited == [['gfxp_S2r']], (got, waited)
a, b = lib.read_json(run / 'tasks' / 'gfxp_S2.json'), lib.read_json(run / 'tasks' / 'gfxp_S2r.json')
assert all(a[k] == b[k] for k in ('cmd', 'ro', 'ngpu', 'kind', 'grace')) and b['name'] == 'gfxp_S2r', b
assert a['minutes'] == 20 and b['minutes'] == 19.9, 'the second try gets the minutes the first one left (8.5 s of 20 min were used): %r' % b['minutes']
assert lib.read_json(run / 's/gfxp_S2r/attachments.json') == lib.read_json(run / 's/gfxp_S2/attachments.json')
assert (run / 's/gfxp_S2r/inputs/out/onpicture/fonts/a.ttf').read_bytes() == b'font'
r = lib.read_json(rec_file)
t = r['tasks']['gfxp_S2']
assert t['state'] == 'repaired' and t['counts'] == 'gfxp_S2r' and t['shot'] == 'S2' and len(t['tries']) == 2 and r['lacks'] == {}, r
first = t['tries'][0]
assert first['rc'] == 1 and first['seconds'] == 8.5 and 'Read blend' in first['said'] and first['log'] == 's/gfxp_S2/attempt-0000/out/print.log', first
assert r['retry'] == dict(allowed=1, made=1) and any('tried once more as gfxp_S2r' in x for x in said), (r['retry'], said)
# ... started again (a new scheduler finds both tasks in the journal): the same answer, nothing handed out twice
before, waited[:] = tasks(), []
again = deliver.finish({}, dict(S2='gfxp_S2'), node(0), about, inspect=look, log=note)
assert again == got and tasks() == before and lib.read_json(rec_file)['tasks'] == r['tasks'] and waited == [['gfxp_S2r']], again
assert len(list((run / 's/gfxp_S2r').glob('attempt-*'))) == 1
print('once: the second try %s counts; the first said: %s' % (got['S2'][0], first['said']), flush=True)

# 2. it fails twice: nothing counts, the reason of each try and what the film goes without are written down
hand_out('gfxp_S3')
carry('gfxp_S3', 1, STARTUP + 'the tracker ended with exit 1 and wrote no track; its last words:\nthe shot has no camera the spec can follow\n')
got = deliver.finish({}, dict(S3='gfxp_S3'), node(1, 'Traceback (most recent call last):\nValueError: no such anchor\n'), about, inspect=look, log=note)
name, left, why = got['S3']
assert name == 'gfxp_S3r' and left is None, got
assert 'exit 1 after 8.5 s' in why and 'no camera the spec can follow' in why and 'tried again as gfxp_S3r' in why and 'no such anchor' in why, why
assert 's/gfxp_S3r/attempt-0000/out/print.log' in why, why
r = lib.read_json(rec_file)
assert r['tasks']['gfxp_S3']['state'] == 'failed' and r['tasks']['gfxp_S3']['counts'] is None and len(r['tasks']['gfxp_S3']['tries']) == 2
assert r['lacks']['gfxp_S3'] == dict(what='shot S3 goes out without its caption', why=why, task='gfxp_S3', shot='S3'), r['lacks']
assert r['tasks']['gfxp_S2']['state'] == 'repaired' and r['retry'] == dict(allowed=1, made=2), r
lines, _ = deliver.lines()
assert len(lines) == 1 and lines[0].startswith('shot S3 goes out without its caption [exit 1 after 8.5 s'), lines
out = []
assert deliver.last(0, lambda *a: out.append(' '.join(str(x) for x in a))) == 0
assert len(out) == 1 and out[0].startswith('THIS SCENE LACKS 1 THING IT WAS ASKED TO CARRY: (1) shot S3 goes out without its caption') and str(rec_file) in out[0], out
print('twice:', why, flush=True)

# 3. the bounds: no second try for a task no node ran, for one that used up its time, after the caller's own time,
#    or with finish_retry 0; each is said
for sid, kw, cfg, until, want in (('S4', dict(lost=True), {}, None, 'a second try would wait for the same nodes'),
                                  ('S5', dict(seconds=1200.0), {}, None, 'used up its whole time'),
                                  ('S6', {}, {}, time.time() - 1, 'no time was left'),
                                  ('S7', {}, dict(finish_retry=0), None, 'finish_retry is 0')):
    hand_out('gfxp_' + sid)
    carry('gfxp_' + sid, 1, STARTUP, **kw)
    before = tasks()
    name, left, why = deliver.finish(cfg, {sid: 'gfxp_' + sid}, lambda names: 1 / 0, about, inspect=look, until=until, log=note)[sid]
    assert name == 'gfxp_' + sid and left is None and want in why and tasks() == before, (sid, why)
    row = lib.read_json(rec_file)['tasks']['gfxp_' + sid]
    assert row['state'] == 'failed' and len(row['tries']) == 1 and want in row['second_try'], row
assert lib.read_json(rec_file)['retry'] == dict(allowed=0, made=2)      # (the bound of the last call; what was spent stays)
# a task that has not ended is not a failure to try again: the caller says "not in time" in its own words
hand_out('gfxp_S8')
name, left, why = deliver.finish({}, dict(S8='gfxp_S8'), lambda names: 1 / 0, lambda k: dict(what='the print'), inspect=look, log=note)['S8']
assert left is None and 'had not ended' in why and 'gfxp_S8r' not in tasks(), why
assert lib.read_json(rec_file)['tasks']['gfxp_S8']['tries'] == [dict(task='gfxp_S8', pending=True)]
carry('gfxp_S8', 0)                                  # ... it ends well after all: a later start takes it, and what was written of it goes
assert deliver.finish({}, dict(S8='gfxp_S8'), lambda names: 1 / 0, lambda k: dict(what='the print'), inspect=look, log=note)['S8'][1] == dict(frames=12)
assert 'gfxp_S8' not in lib.read_json(rec_file)['tasks']
# a task that ends well and leaves the wrong thing is tried again too, and the refusal is the reason
hand_out('gfxp_S9')
carry('gfxp_S9', 0)
(run / 's/gfxp_S9/attempt-0000/out/frames.json').write_text('not json')
name, left, why = deliver.finish({}, dict(S9='gfxp_S9'), node(0), about, inspect=look, log=note)['S9']
assert name == 'gfxp_S9r' and left == dict(frames=12), (name, left, why)
row = lib.read_json(rec_file)['tasks']['gfxp_S9']
assert row['state'] == 'repaired' and row['tries'][0]['rc'] == 0 and 'refused' in row['tries'][0], row
# without an inspection a task counts by its exit code, and the caller's own records are used (the film look)
hand_out('look_abc')
carry('look_abc', 3, 'look: unknown key\n')
name, left, why = deliver.finish({}, {0: 'look_abc'}, node(0), lambda k: dict(what='the film look'), recs={'look_abc': dict(rc=3)}, log=note)[0]
assert name == 'look_abcr' and left and left['rc'] == 0 and why == '', (name, left, why)

# 4. a loss that is no task's, and its end
deliver.lack('film look', 'the film look was not applied', 'no EXR frames')
assert lib.read_json(rec_file)['lacks']['film look'] == dict(what='the film look was not applied', why='no EXR frames')
deliver.have('film look')
assert 'film look' not in lib.read_json(rec_file)['lacks']
assert evidence.admit(run / 's/gfxp_S2r', lambda o: True) and not evidence.admit(run / 's/gfxp_S2', lambda o: True)

# 5. a second try that an earlier start handed out and that ended well counts whatever the clock says now: a start that
#    comes after the caller's wait has passed reads the same answer, hands out nothing and writes no loss
def replay(until, cfg=None):
    before = tasks()
    got = deliver.finish(cfg or {}, {'S2': 'gfxp_S2'}, node(0), about, inspect=look, log=note, until=until)['S2']
    assert before == tasks()
    return got


a, b, c = replay(time.time() + 30), replay(time.time() - 1), replay(time.time() + 30)
assert a == b == c and a[0] == 'gfxp_S2r' and a[1], 'a start after the wait lost an answer that was there: %r' % ((a, b, c),)
row = deliver.read()['tasks']['gfxp_S2']
assert row['state'] == 'repaired' and len(row['tries']) == 2 and 'gfxp_S2' not in deliver.read()['lacks'], row
assert replay(None, dict(finish_retry=0)) == a, 'second tries switched off since: the answer that is there still counts'
assert deliver.retries(dict(finish_retry=3)) == 1 and deliver.retries(dict(finish_retry=0)) == 0 and deliver.retries({}) == 1      # once more is once
print('deliver_tasks ok: once, twice, four bounds, a refusal, a task counted by its exit, a loss without a task, a second try read after the wait')
