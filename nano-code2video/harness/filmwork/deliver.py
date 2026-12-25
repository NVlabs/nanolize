# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""deliver.py: the last steps of a scene and of a film do not fail in silence.

The steps after the farm (the print of graphics over the frames, the checks of the lanes, the painting of a design
sequence, the film look, the encodes) either were never waited for or kept the plain picture when they failed:
right for a film that must come out, but nobody was told, and a film went out without a line it was asked to carry.
Everything such a step needs is here, once:

    finish(cfg, tasks, wait, about, ...)   every finishing code task passes here after its caller has waited for it.
                                           A task that failed is given a second try (config `finish_retry`, default 1;
                                           0: none), a new task under the name NAME + "r" made from the first one's
                                           journal entry and its untouched inputs; why each try failed is read from
                                           what the task left (reason); and when no try counts, what the film now
                                           lacks is written down.
    master(path, one, track, ...)          every encode of a master passes here: a failed encode is made once more
                                           (the same key), and with config `master_peak` the sound of the encoded
                                           file is measured (masterpeak.py) and, with "fix", encoded again from a
                                           quieter track while it is over the ceiling: by the measured excess and
                                           a tenth of a dB each time, never more than master_peak_most_db in all
                                           (3 dB), and what it cost is said (`level <file>`).
    lack(key, what, why) / have(key)       a loss that is no task's (a session that failed, a look that was not applied);
                                           told(key, what, why) is both in one call (no sentence: it is there after all).
                                           This is the door for every other module that knows of something the scene
                                           was asked to carry and goes without: called in the scheduler's process it
                                           needs no more than the key and the sentence; a tool outside it names the
                                           folder (where=RUN / "film"). One process writes a record at a time.
    last(rc, log, scenes)                  the last line of the scene or the film: what it lacks, if anything.

The record is RUN/film/delivery.json (the film folder of a scene and of a film; a cut made elsewhere keeps it in
its own folder). It records failures, repairs and measured stages, including their request before work begins.

    tasks     {first task: {what, shot, state "repaired" | "failed", counts (the task whose result is used), tries
               [{task, rc, seconds, lost, said (the last lines of its error output), log, refused}], second_try (why
               none was made)}}
    lacks     {key: {what (a sentence), why, task, shot, master}}: what the film was asked to carry and does not
    masters   {file: the measure of the encoded master, and what "fix" did}
    gain      {track, gain_db, masters {file: gain_db}}: only when "fix" lowered the sound of a master (the same is
              in film/<track>.gain.json, beside the track and its stems)
    retry     {allowed, made}: the bound and what was spent
    master_request    identity of the sound and delivery policy at the start of a measured stage
    scenes    (a film) {scene run: its lacks}
    preflight (when requested) the checks waived at launch, apart from the losses

report.py copies it into report.json and names it in its first lines; poolreport.py names it per run.

Cost and bounds. There is one second try at most (finish_retry 1 or 0), and it gets the minutes the first try left
of the task's own (a minute at least): the two together cost no more than the one was allowed. Prints share the
graphics wait. Commands that no node ran in time or that used all of their time get no retry. With measurement off and nothing lost or failed, this
module adds no tasks or records. Sessions are not tried again here (the node agent does that for a session that fails
at once; a second design session is a model session, not a small bounded cost): their loss is written down.

Restarts. The second try is a journal task with a name that follows from the first, made from the first one's
immutable inputs: started again, the scheduler finds both in the journal and hands out nothing twice. The record is
keyed (a task, a lack, a master by name), so writing it again replaces and never adds."""
import json
import math
import os
import time
from pathlib import Path

import runnames
import lib

TAIL = 300                                           # characters of a task's last words that are kept
VERSION = 1


# ---------------------------------------------------------------- the record
from fileio import read_json as _read


def folder(where=None):
    return Path(where) if where else lib.C.RUN / 'film'


class RecordError(RuntimeError):
    """Delivery evidence is unreadable or could not be published."""


def read(where=None):
    path = folder(where) / 'delivery.json'
    try:
        r = json.loads(path.read_text())
    except FileNotFoundError:
        r = {}
    except (OSError, ValueError) as exc:
        raise RecordError('cannot read %s: %s' % (path, exc)) from exc
    if not isinstance(r, dict):
        raise RecordError('invalid record in ' + str(path))
    for k in ('tasks', 'lacks', 'masters'):
        if not isinstance(r.setdefault(k, {}), dict):
            raise RecordError('invalid %s in %s' % (k, path))
    return r


def _save(r, where=None):
    path = folder(where) / 'delivery.json'
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name('.delivery.%d.tmp' % os.getpid())
        # (default=str: a caller of the door may hand over a path or a number of its own kind; it is kept as text)
        tmp.write_text(json.dumps(dict(r, version=VERSION, at=round(time.time(), 1)), indent=1, sort_keys=True, default=str))
        os.replace(tmp, path)
    except (OSError, TypeError, ValueError) as exc:
        raise RecordError('cannot publish %s: %s' % (path, exc)) from exc


def lack(key, what, why=None, where=None, **more):
    """The film was asked to carry something and does not: one sentence under a key of its own, with the reason."""
    key = str(key)
    r = read(where)
    row = dict(what=str(what or key)[:400], **{k: v for k, v in more.items() if v is not None})
    if why:
        row['why'] = str(why)[:900]
    if r['lacks'].get(key) != row:
        r['lacks'][key] = row
        _save(r, where)
    return row


def have(key, where=None):
    """It is there after all (a later start made it): the sentence goes."""
    key = str(key)
    if not (folder(where) / 'delivery.json').is_file():
        return
    r = read(where)
    if key in r['lacks']:
        del r['lacks'][key]
        _save(r, where)


def told(key, what=None, why=None, where=None, **more):
    """lack and have in one call, for a module that looks at its own state at the scene's end: with a sentence the
    loss is written (again: it replaces), without one it is taken back. Returns the row, or None."""
    if what:
        return lack(key, what, why, where, **more)
    return have(key, where)


def retries(cfg):
    try:
        return min(1, max(0, int((cfg or {}).get('finish_retry', 1))))      # "once more": 0 or 1, whatever larger number is set
    except (TypeError, ValueError):
        return 1


# ---------------------------------------------------------------- why a task failed
def _tail(path):
    """The last lines of a log, on one line."""
    try:
        with open(path, 'rb') as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 4000))
            lines = [x.strip() for x in f.read().decode(errors='replace').splitlines() if x.strip()]
    except OSError:
        return ''
    return ' | '.join(lines[-6:])[-TAIL:]


def last_words(d):
    """(what a code task said last, the file it stands in). A task's command often sends its output into a file of
    its own under out/; that file lies in the folder of the attempt, and `work` does not point there after a failure
    (it points to the inputs until an attempt ends well): the attempt is found by the task's own record of its
    passes, else it is the newest attempt folder, else what `work` points to."""
    d = Path(d)
    places = []
    suffix = None
    try:
        rows = [json.loads(x) for x in (d / 'log' / 'passes.jsonl').read_text().splitlines() if x.strip()]
        if rows and isinstance(rows[-1], dict) and rows[-1].get('work'):
            places.append(d / rows[-1]['work'])
            suffix = rows[-1].get('suffix', '')
    except (OSError, ValueError):
        pass
    try:
        places += sorted((p for p in d.glob('attempt-*') if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
        places.append(d / os.readlink(d / 'work'))
    except OSError:
        pass
    for place in places[:1]:
        if place.name == 'inputs':
            continue
        try:
            logs = [p for p in list((place / 'out').glob('*.log')) + [place / 'out' / 'log.txt'] if p.is_file() and p.stat().st_size]
            logs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        except OSError:
            continue
        for p in logs:
            text = _tail(p)
            if text:
                return text, p
    if suffix is not None:                          # output of this invocation, even if an older attempt left a log
        path = d / 'log' / ('out%s.txt' % suffix)
        text = _tail(path)
        return (text, path) if text else ('', None)
    try:
        outs = sorted((p for p in (d / 'log').glob('out*.txt') if p.stat().st_size), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        outs = []
    for p in outs:                                   # what the command itself printed (nothing, when it sent all of it into a file)
        text = _tail(p)
        if text:
            return text, p
    return '', None


def reason(name, rec=None):
    """Why a task did not give what it was asked for, as far as its record and its logs say: dict(task, rc, seconds,
    lost, said, log). `said` is missing when it left no word anywhere."""
    rec = rec if isinstance(rec, dict) else (_read(lib.C.Q / 'done' / (name + '.json')) or {})
    out = dict(task=name, rc=rec.get('rc'))
    if rec.get('start') and rec.get('end'):
        out['seconds'] = round(float(rec['end']) - float(rec['start']), 1)
    if rec.get('lost'):
        out['lost'] = True
    text, path = last_words(lib.C.S / name)
    if not text and rec.get('error'):
        text = str(rec['error'])[-TAIL:]
    if text:
        out['said'] = text
    if path is not None:
        try:
            out['log'] = str(path.relative_to(lib.C.RUN))
        except ValueError:
            out['log'] = str(path)
    return out


def words(t):
    """One try in a few words."""
    if t.get('pending'):
        return 'it had not ended when its result was needed'
    if t.get('lost'):
        return 'no node ran it in time'
    if t.get('rc') == 0:
        head = 'it ended well and what it left was refused' + (' (%s)' % t['refused'] if t.get('refused') else '')
    else:
        head = 'exit %s' % t.get('rc')
    if t.get('seconds') is not None:
        head += ' after %s s' % t['seconds']
    return head + (': ' + t['said'] if t.get('said') else ', and it left no word in its log')


# ---------------------------------------------------------------- a second try
def checked_task(name):
    """The recorded question must still describe the seed, command and completion before a retry can use them."""
    t = _read(lib.C.RUN / 'tasks' / (name + '.json'))
    d = lib.C.S / name
    if not isinstance(t, dict) or t.get('kind') != 'cmd' or t.get('name') != name or t.get('dir') != str(d):
        raise lib.QuestionChanged('missing or changed task: ' + name)
    try:
        key = lib.task_question(d, 'cmd', t)
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise lib.QuestionChanged('cannot verify inputs: ' + name) from e
    if key != t.get('question'):
        raise lib.QuestionChanged('journal mismatch: ' + name)
    path = lib.C.Q / 'done' / (name + '.json')
    if path.exists() and (_read(path) or {}).get('question') != key:
        raise lib.QuestionChanged('completion mismatch: ' + name)
    return t


def retry_name(name, k=1):
    return name + ('r' if k == 1 else 'r%d' % k)


def handed_out(name):
    """This task is in the journal of the run: it was handed out by this or an earlier start."""
    return (lib.C.RUN / 'tasks' / (name + '.json')).is_file()


def minutes_left(name, t, whole=False):
    """What the first try left of the task's own minutes (a minute at least): the two tries together cost no more
    than the one was allowed. WHOLE: all of them again. A second try that is in the journal keeps the minutes it was
    handed out with."""
    prior = _read(lib.C.RUN / 'tasks' / (retry_name(name) + '.json'))
    if isinstance(prior, dict) and prior.get('minutes'):
        return float(prior['minutes'])
    most = float(t.get('minutes') or 10.0)
    if whole:
        return most
    done = _read(lib.C.Q / 'done' / (name + '.json')) or {}
    try:
        used = (float(done['end']) - float(done['start'])) / 60.0
    except (KeyError, TypeError, ValueError):
        return most
    return max(1.0, round(most - max(0.0, used), 1))


def again(name, k=1, before=None):
    """Hand out the task NAME once more, as a task of its own (NAME + "r"): the same command, mounts and kit, from
    the journal, the same input files, from the first task's seed, which nothing writes to after it is made, and
    the minutes the first try left. Returns the new name. Replay-safe as every task is (lib.submit): made again it
    is the same task. BEFORE: see finish()."""
    t = checked_task(name)
    d = Path(t['dir'])
    files = [(d / 'inputs' / rel, rel) for rel in (_read(d / 'attachments.json') or {})]
    new = retry_name(name, k)
    ro = list(t.get('ro') or []) + ['%s:%s' % (d, before)] if before else t.get('ro')
    lib.code_task(new, files, t['cmd'], ngpu=int(t.get('ngpu') or 0), minutes=minutes_left(name, t, bool(before)), excl=bool(t.get('excl')),
                  ro=ro, kit=Path(t['kit']) if t.get('kit') else None)
    return new


def _result(name, rec, inspect):
    """(what the task left, or None; the facts of this try)."""
    done = rec if isinstance(rec, dict) else _read(lib.C.Q / 'done' / (name + '.json'))
    if not isinstance(done, dict):
        return None, dict(task=name, pending=True)
    if checked_task(name)['question'] != done.get('question', lib.C.SUB.get(name, {}).get('question')):
        raise lib.QuestionChanged('wrong result: ' + name)
    refused = []
    if inspect is None:
        got = done if done.get('rc') == 0 and not done.get('lost') else None
    else:
        import evidence

        def see(out):
            try:
                return inspect(out)
            except Exception as e:                    # evidence.admit turns it into "no": keep the words
                refused.append((str(e) or repr(e))[:TAIL])
                raise
        got = evidence.admit(lib.C.S / name, see)
        got = None if got is None or got is False else got
    if got is not None:
        t = dict(task=name, rc=done.get('rc'))
        if done.get('start') and done.get('end'):
            t['seconds'] = round(float(done['end']) - float(done['start']), 1)
        return got, t
    t = reason(name, done)
    if refused:
        t['refused'] = refused[0]
    return None, t


def _no_second(t, k, most, until, before=None):
    """Why this failed try gets no second one (None: it gets one). BEFORE: see finish()."""
    if t.get('pending'):
        return 'it had not ended'
    if k >= most:
        return 'finish_retry is 0' if most == 0 else 'it was tried %d times' % (k + 1)
    if t.get('lost') and not (before and any((lib.C.S / t['task']).glob('attempt-*'))):       # (a node that ended under it left something to go on from)
        return 'a second try would wait for the same nodes'
    minutes = (_read(lib.C.RUN / 'tasks' / (t['task'] + '.json')) or {}).get('minutes')
    if not before and t.get('seconds') is not None and minutes and t['seconds'] >= 60 * float(minutes) - 2:
        return 'it used up its whole time (%s min), and a second try would have no more' % minutes
    if until is not None and time.time() >= until:
        return 'no time was left for it'
    return None


def finish(cfg, tasks, wait, about, inspect=None, until=None, recs=None, log=None, where=None, before=None):
    """The one place every finishing code task passes, after its caller has waited for it as long as it waits.

    tasks    {key: task name}
    wait     wait(names): waits for second tries as the caller waited for the first ones (it may return their records)
    about    about(key) -> dict(what=..., shot=..., lacks=...): the words for the record; `lacks` is the sentence for
             what the film goes without when no try counts (leave it out where the caller writes that down itself)
    inspect  inspect(key, out): the caller's look at what the task left (through evidence.admit: it may raise to say
             no); without it a task counts when it ended with exit 0
    until    no second try is handed out after this time
    recs     {name: done record} when the caller holds them (else they are read from the queue)
    before   for a task that goes on from what an earlier try of it finished: the name under which its second try sees
             the first one's folder (~/work/BEFORE, read-only). Such a second try has the whole clock again, and is
             made also when the first one used all of its own or its node ended: what that one finished is not made twice

    Returns {key: (the task whose result counts, or the last one tried; what it left, or None; why not, in words)}.
    A changed question or an unavailable delivery record stops replay. With nothing failed it reads the tasks' results and does nothing else."""
    log = log or lib.log
    most, recs = retries(cfg), dict(recs or {})
    cur, tries, out, none = dict(tasks), {key: [] for key in tasks}, {}, {}
    k = 0
    while True:
        new = {}
        for key, name in cur.items():
            try:
                got, t = _result(name, recs.get(name), (lambda o, key=key: inspect(key, o)) if inspect else None)
            except lib.QuestionChanged:
                raise
            except Exception as e:
                got, t = None, dict(task=name, rc=None, said='its result could not be read: ' + repr(e)[:200])
            tries[key].append(t)
            if got is not None:
                out[key] = (name, got)
                continue
            out[key] = (name, None)
            none[key] = _no_second(t, k, most, until, before)
            # a second try that an earlier start handed out is looked at whatever the clock or the config say now: its
            # answer is not thrown away because this start came late (nothing is waited for longer on its account,
            # and nothing new is handed out: lib.submit finds it in the journal)
            there = not t.get('pending') and handed_out(retry_name(tasks[key], k + 1))
            if none[key] is None or there:
                try:
                    new[key] = again(tasks[key], k + 1, before)
                    if none[key] is None:
                        log('delivery: %s failed (%s): tried once more as %s' % (name, words(t)[:TAIL], new[key]))
                    none.pop(key, None)
                except lib.QuestionChanged:
                    raise
                except Exception as e:
                    none[key] = 'it could not be made: ' + repr(e)[:200]
        if not new:
            break
        try:
            got = wait(list(new.values()))
            recs.update(got if isinstance(got, dict) else {})
        except lib.QuestionChanged:
            raise
        except Exception as e:
            log('delivery: waiting for', sorted(new.values()), 'failed:', repr(e)[:200])
        cur, k = new, k + 1
    res = {}
    failed = {key: v for key, v in tries.items() if len(v) > 1 or out[key][1] is None}
    for key, (name, got) in out.items():
        why = ''
        if got is None:
            why = words(tries[key][0])
            for t in tries[key][1:]:
                why += '; tried again as %s: %s' % (t['task'], words(t))
            if len(tries[key]) == 1 and none.get(key) and not tries[key][0].get('pending'):
                why += '; not tried again: ' + none[key]
            logs = [t['log'] for t in tries[key] if t.get('log')]
            if logs:
                why += ' (see %s)' % logs[-1]
        res[key] = (name, got, why)
    try:
        if failed or (folder(where) / 'delivery.json').is_file():
            _note(cfg, tasks, failed, res, none, about, where)
    except RecordError:
        raise
    except Exception as e:
        log('delivery: the record could not be written:', repr(e)[:200])
    return res


def _note(cfg, tasks, failed, res, none, about, where):
    r = read(where)
    was = json.dumps(r, sort_keys=True)
    for key in tasks:                                # a task that counts at its first try now (an earlier start did not wait
        if key not in failed and tasks[key] in r['tasks']:      # long enough for it): what was written of it then goes
            del r['tasks'][tasks[key]]
            r['lacks'].pop((about(key) or {}).get('key') or tasks[key], None)
    if not failed:
        if json.dumps(r, sort_keys=True) != was:
            _save(r, where)
        return
    for key, rows in failed.items():
        name, got, why = res[key]
        a = dict(about(key) or {})
        row = dict(what=a.get('what') or tasks[key], tries=rows, state='repaired' if got is not None else 'failed', counts=name if got is not None else None)
        if a.get('shot'):
            row['shot'] = a['shot']
        if len(rows) == 1 and none.get(key):
            row['second_try'] = 'none: ' + none[key]
        r['tasks'][tasks[key]] = row
        lkey = a.get('key') or tasks[key]
        if got is None and a.get('lacks'):
            r['lacks'][lkey] = {k: v for k, v in dict(what=str(a['lacks'])[:400], why=why[:900], task=tasks[key], shot=a.get('shot')).items() if v is not None}
        elif got is not None:
            r['lacks'].pop(lkey, None)
    count_retries(r, cfg)
    _save(r, where)


def count_retries(r, cfg):
    made = sum(max(0, len(t['tries']) - 1) for t in r['tasks'].values() if isinstance(t.get('tries'), list))
    r['retry'] = dict(allowed=retries(cfg), made=made)


def audio(cfg, where, name, what, fn):
    """Retry a local sound operation. Preserve the caller's fallback or fatal error on exhaustion."""
    tries = []
    for k in range(retries(cfg) + 1):
        start = time.time()
        try:
            result = fn()
        except lib.QuestionChanged:
            raise
        except Exception as exc:
            tries.append(dict(task=name, rc=getattr(exc, 'returncode', None), seconds=round(time.time() - start, 1),
                              said=repr(exc)[-TAIL:]))
            if k < retries(cfg):
                continue
            r = read(where)
            r['tasks'][name] = dict(what=name, state='failed', tries=tries, counts=None)
            if what:                                 # (None: the caller writes the loss down itself, under a key of its own)
                r['lacks'][name] = dict(what=what, why=tries[-1]['said'], task=name)
            count_retries(r, cfg)
            _save(r, where)
            raise
        if tries:
            tries.append(dict(task=name, rc=0, seconds=round(time.time() - start, 1)))
            r = read(where)
            r['tasks'][name] = dict(what=name, state='repaired', tries=tries, counts=name)
            r['lacks'].pop(name, None)
            count_retries(r, cfg)
            _save(r, where)
        else:
            have(name, where)
        return result


SILENT = 'the scene goes out silent: its sound was not made'
UNUSABLE = 'the scene goes out silent: its sound cannot be used'


def requested_sound(run, cfg):
    """This scene was to have sound of its own: a team has a sound task, the built-in solo and design roles ask
    their author for the track, and with sound "follow" the late sound (soundlane.py) makes it after the picture."""
    tasks = Path(run) / 'tasks'
    # (`sound` is the key of the `sound` package, which brings its row of docs/CONFIG.md; it is read here under a plain
    # name so that the reference of a tree without that package stays whole: configref.py goes by the name `cfg`)
    settings = cfg or {}
    return (settings.get('sound', 'ambience') == 'follow' or (tasks / 'snd.json').is_file() or (tasks / 'design.json').is_file() or
            ((tasks / 'solo.json').is_file() and (cfg.get('solo_role') or 'SOLO.md') in runnames.SOUND_SOLO_ROLES))


def scene_sound(cfg, path, seconds, check):
    """The scene's own track, looked at before the encode. A scene that was to have sound and has none that can be
    used is encoded silent, as before, and now says so: ONE row `sound` in its record, whoever writes it. The late
    sound writes that row with its own reason before this is called (soundlane.tell: lack('sound', SILENT, reason));
    a reason that is there is kept, a row that is missing is written here, and a scene that has its track takes
    the row back. A scene that was never to have sound gets no row."""
    if mode(cfg) != 'off':                           # a measured stage: this is the track the masters are made from (scene_stage)
        _SEEN[str(Path(lib.C.RUN).resolve())] = _own_sound(lib.C.RUN)
    info = {}

    def silent(what, why, **more):
        if not (read()['lacks'].get('sound') or {}).get('why'):      # the late sound's own reason stays; else this one
            lack('sound', what, why, **more)
        return info

    if not path.exists():                            # (nothing to read: nothing to try once more)
        info.update(ok=False, error='no ambience.wav')
        return silent(SILENT, info['error']) if requested_sound(lib.C.RUN, cfg) else info

    def inspect():
        info.clear()
        info.update(check(path, seconds))
        if not info['ok']:
            raise ValueError(info.get('error') or str(info))
        return info

    try:
        got = audio(cfg, None, 'check ambience', None, inspect)
    except ValueError:
        return silent(UNUSABLE, info.get('error') or 'its check says %s' % {k: v for k, v in sorted(info.items()) if k != 'ok'}, task='check ambience')
    have('sound')
    return got


# ---------------------------------------------------------------- the masters
_TRACKS = {}                                         # {track file: its sound as it was made, and the gain it has now}
_SAID = set()


def mode(cfg, log=None):
    m = (cfg or {}).get('master_peak', 'off')
    if m in (None, False, 'off'):
        return 'off'
    if m not in ('report', 'fix'):
        if str(m) not in _SAID:                      # a misspelt switch is off, and said: it must not look like a measured film
            _SAID.add(str(m))
            (log or lib.log)('config error: master_peak is %r, not "off", "report" or "fix": the masters are not measured' % (m,))
        return 'off'
    return m


def _stamp(path):
    st = os.stat(path)
    return (st.st_mtime_ns, st.st_size)


def _gain(track, st, to_db):
    """Write the track at this gain: always from the sound as it was made, so nothing is rounded twice."""
    import master
    import numpy as np
    st['gain_db'] = round(float(to_db), 3)
    if st['gain_db'] == 0.0:
        return _as_made(track, st)
    master.save_wav(track, np.rint(st['source'] * 10 ** (st['gain_db'] / 20.0)))
    st.update(stamp=_stamp(track), lowered=True)


def _as_made(track, st):
    """The track file as it was made, to the byte and with its time. A track is lowered only while a master is
    encoded from it: afterwards the file is the mix again (whoever holds the film's sound against the mix sample
    for sample, as the late sound does, finds it), and what the masters are lower by is a number in the record."""
    Path(track).write_bytes(st['bytes'])
    os.utime(track, ns=st['times'])
    st.update(stamp=_stamp(track), lowered=False)


def gain_file(track):
    """Where the gain of the masters is written: beside the track they were encoded from (film/sound.gain.json)."""
    return Path(track).with_suffix('.gain.json')


def _gain_note(track, st, where):
    """"fix" lowered the sound of the masters and left the track, its stems and every number of the sound's own check
    as they were made: the masters are the track times one number, and that number is written beside the track
    (and in the record, under `gain`) for whoever makes a mix again from the stems, so that it is not louder than
    the scene's own master. One number for the track: the lowest of its masters. No gain: no file."""
    path, gains = gain_file(track), dict(st.get('masters') or {})
    r = read(where) if (folder(where) / 'delivery.json').is_file() else None
    if not any(gains.values()):
        path.unlink(missing_ok=True)
        if r is not None and r.pop('gain', None) is not None:
            _save(r, where)
        return
    note = dict(track=Path(track).name, gain_db=min(gains.values()), masters=gains,
                what='the sound of each master is this track times 10 ** (gain_db / 20), rounded once (master_peak "fix"); the track, its stems '
                     'and the numbers of its check are as they were made: a mix made again from the stems takes gain_db to be no louder than the masters')
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(json.dumps(note, indent=1, sort_keys=True))
    os.replace(tmp, path)
    r = read(where) if r is None else r
    if r.get('gain') != note:
        r['gain'] = note
        _save(r, where)


def ceiling_db(cfg):
    ceiling = float(cfg.get('master_ceiling_dbtp', -1.0))
    if not math.isfinite(ceiling):
        raise ValueError('master_ceiling_dbtp must be finite')
    return ceiling


def most_db(cfg):
    """The most "fix" may lower the sound of a master, in dB: the gain before the encode and the repairs together.
    An encoder's peaks do not move with the track dB for dB (a track 4 dB lower can come back 8 dB lower, or no
    lower at all), so a repair that goes by one reading can cost far more loudness than the ceiling asks: past this
    bound the master goes out as it is, over the ceiling, with its sentence."""
    most = float(cfg.get('master_peak_most_db', 3.0))
    if not math.isfinite(most) or most < 0:
        raise ValueError('master_peak_most_db must be a number of dB, 0 or more')
    return most


def master_inputs(cfg, runs, film=False):
    """Bind a measured cut to the audio available at cut time, including music that arrived after planning."""
    import evidence
    m = mode(cfg)
    if m == 'off':
        return None
    paths = [Path(run) / 'sound/ambience.wav' for run in runs]
    if film and cfg.get('music'):
        paths.append(Path(cfg['music']))
    sources = [(str(p), evidence.digest(p) if p.is_file() else None) for p in paths]
    attempts = [min(2, max(0, int(cfg.get('master_peak_tries', 2)))), most_db(cfg)] if m == 'fix' else 0
    mix = [cfg.get('ambience_db'), cfg.get('ambience_xfade_ms'), cfg.get('ambience_cover', True)] if film else None
    return lib.fingerprint([m, ceiling_db(cfg), attempts, mix, sources])


def start_masters(run, key, cut=None):
    """Remember a measured request before work starts. Redo archives film/ with the outputs."""
    where = Path(run) / 'film'
    if key is None and not (where / 'delivery.json').exists():
        return
    r = read(where)
    identity = lib.fingerprint([key, cut]) if key is not None else None
    if 'master_request' in r:
        if r['master_request'] != identity:
            raise lib.QuestionChanged('sound or master settings changed during an unfinished stage')
    elif identity is not None:
        r['master_request'] = identity
        _save(r, where)


def end_masters(run):
    """The measured stage is complete: its own result binds its request from here on."""
    where = Path(run) / 'film'
    if (where / 'delivery.json').is_file():
        r = read(where)
        if 'master_request' in r:
            del r['master_request']
            _save(r, where)


def master_policy(cfg):
    """What is asked of the masters' peak: None when nothing is."""
    m = mode(cfg)
    if m == 'off':
        return None
    return [m, ceiling_db(cfg), [min(2, max(0, int(cfg.get('master_peak_tries', 2)))), most_db(cfg)] if m == 'fix' else 0]


_SEEN = {}                                           # {run: its own track as the film stage found it before the encode}


def _own_sound(run):
    import evidence
    p = Path(run) / 'sound' / 'ambience.wav'
    return evidence.digest(p) if p.is_file() else None


def scene_stage(stage, fn, cfg, run):
    """The scene's own film (7-film). With the masters not measured it is the stage as it was, to the field. A
    measured stage is bound to what was asked (mode, ceiling, repairs) before it begins and to the scene's track
    when it ends: an answer made under another request, or from another track, does not pass as this one's.
    The track is looked at when the stage ends and not before it begins, because the stage itself may publish it
    (the late sound, soundlane.settle, also another take than an earlier start published). What must not happen
    is a track that is another at the end than it was when the stage took it for the encode (scene_sound)."""
    policy, key = master_policy(cfg), str(Path(run).resolve())

    def bound():
        return None if policy is None else lib.fingerprint([policy, _own_sound(run)])

    def outputs(res):
        # A cached 7-film skips the encode, decode and follow comparison.
        import evidence
        folder = Path(run) / 'film'
        files = res.get('files') or {}
        if not files:
            raise lib.QuestionChanged('7-film has no masters')
        try:
            return {name: evidence.digest(folder / name) for name in ('sound.wav', *files)}
        except OSError as exc:
            raise lib.QuestionChanged('missing follow delivery: %s' % exc) from exc

    def published(res):
        return (res.get('sound_follow') or {}).get('state') == 'published'

    def make():
        if not cfg.get('farm_frames'):
            start_masters(run, None if policy is None else lib.fingerprint(policy))
        _SEEN.pop(key, None)
        res = fn()
        if policy is not None:
            if key in _SEEN and _SEEN[key] != _own_sound(run):
                raise lib.QuestionChanged('scene sound changed during encoding')
            res['master_inputs'] = bound()
        if published(res):
            res['follow_outputs'] = outputs(res)
        return res
    cached = (Path(run) / 'stage/7-film.json').exists()
    res = stage('7-film', make)
    if cached and published(res) and res.get('follow_outputs') != outputs(res):
        raise lib.QuestionChanged('the checked follow masters or film/sound.wav changed')
    if res.get('master_inputs') != bound():
        raise lib.QuestionChanged('changed 7-film sound or master settings')
    end_masters(run)
    return res


def fit(track, cfg, log=None):
    """Config master_peak "fix", before a track is encoded: its true peak is measured, and a track over the ceiling
    is written again at the plain gain that brings it to the ceiling (16 bit, the sound as it was made times the
    gain, rounded once), or as far towards it as the bound allows (most_db). A track at or under the ceiling is
    left as it is. Returns what it knows of the track. The track file must be the sound as it was made when this
    is called first (both callers make it anew at every start): a file that an earlier, killed start left lowered
    would be taken for the sound as made."""
    import master
    import masterpeak
    key = str(track)
    st = _TRACKS.get(key)
    if st is not None and st['stamp'] == _stamp(track):
        if st['gain_db'] and not st['lowered']:      # put back as made after the master before this one: lowered again for this one
            _gain(track, st, st['gain_db'])
        return st
    info = os.stat(track)
    src = master.read_wav(track)
    ceiling = ceiling_db(cfg)
    tp = masterpeak.true_peak(src / 32768.0)
    st = _TRACKS[key] = dict(source=src, bytes=Path(track).read_bytes(), times=(info.st_atime_ns, info.st_mtime_ns), lowered=False,
                             gain_db=0.0, stamp=_stamp(track), made_db=masterpeak.rounded(tp),
                             made_lufs=masterpeak.rounded(masterpeak.loudness(masterpeak.columns(src / 32768.0), 48000)) if len(src) else None)
    if tp > ceiling:
        most = most_db(cfg)
        _gain(track, st, max(ceiling - tp, -most))
        (log or lib.log)('delivery: %s peaks at %+.2f dBTP as it was made: written at %.2f dB to keep the ceiling of %.1f dBTP%s' % (
            Path(track).name, tp, st['gain_db'], ceiling,
            '' if ceiling - tp >= -most else ' as far as it may be lowered (master_peak_most_db %.1f)' % most))
    return st


def _short(m):
    return {k: m.get(k) for k in ('true_peak_db', 'true_peak_db_raw', 'sample_peak_db', 'lufs')}


def _second(path):
    """Where the master with its sound encoded again is written before it takes the master's place."""
    return path.with_name('.%s.resound%s' % (path.stem, path.suffix))


def _peak(path, rec, track, frames, rate, cfg, m, log):
    """Measure the encoded master; with "fix", while it is over the ceiling, lower the track by the excess and a
    tenth of a dB and encode the sound again (the picture stream is copied, and shown to be the same packets).
    The new file takes the master's place only when it is whole, as long, not silent and peaks lower than the
    master did: otherwise the master and its track's gain stay as they were, and the repair ends with its reason."""
    import master
    import masterpeak
    t0 = time.time()
    ceiling = ceiling_db(cfg)
    most = min(2, max(0, int(cfg.get('master_peak_tries', 2)))) if m == 'fix' else 0
    now = masterpeak.measure(path, lib.FF)
    out = dict(mode=m, ceiling_dbtp=ceiling)
    st = _TRACKS.get(str(track)) if m == 'fix' else None
    def peak(v):
        return v.get('true_peak_db_raw', v['true_peak_db'])

    def over(v):
        return peak(v) is not None and peak(v) > ceiling

    steps, bound, stopped = [], most_db(cfg) if m == 'fix' else 0.0, None
    while st is not None and over(now) and len(steps) < most:
        was = st['gain_db']
        if bound + was < 0.05:                       # (was is 0 or less: what the sound is lower by already)
            stopped = 'its sound is %.2f dB lower than it was made already, and is not lowered further (master_peak_most_db %.1f)' % (abs(was), bound)
            break
        by = min(peak(now) - ceiling + 0.1, bound + was)      # the measured excess and a tenth, and no more than the bound leaves
        step = dict(before=_short(now), lowered_by_db=round(by, 2))
        tmp = _second(path)
        # A file that replaces the original must already have its measurement and receipt.
        # Otherwise a second read that fails can strand a cached 3-cut with the first file's hash.
        try:
            _gain(track, st, was - by)
            r = masterpeak.resound(path, track, tmp, rate, lib.FF)
            if r['rc'] != 0:
                raise RuntimeError(r['error'] or 'ffmpeg ended with %s' % r['rc'])
            a = masterpeak.picture_hash(path, lib.FF)
            if a != masterpeak.picture_hash(tmp, lib.FF):
                raise RuntimeError('the picture stream of the new file is not that of the master')
            chk = master.check(lib.FF, tmp, frames, sound=True, decode=False, source_peak=1.0)
            if not chk['ok']:
                raise RuntimeError('; '.join(chk['problems']))
            candidate = masterpeak.measure(tmp, lib.FF)
            if peak(candidate) is None or any(candidate[k] != now[k] for k in ('pairs', 'channels', 'rate')):
                raise ValueError('the replacement sound is silent or has a different length or format')
            if peak(candidate) >= peak(now):         # (an encoder's peaks do not follow the track: a quieter master that peaks no lower is no repair)
                raise ValueError('encoded again %.2f dB lower its sound peaks at %+.2f dBTP, no lower than before (%+.2f dBTP): the master stays as it was'
                                 % (by, candidate['true_peak_db'], now['true_peak_db']))
            update = dict(mb=round(tmp.stat().st_size / 1e6, 1))
            if isinstance(rec.get('check'), dict):
                update['check'] = dict(rec['check'], pairs=chk.get('pairs'), peak_db=chk.get('peak_db'))
            if 'sha256' in rec:
                import evidence
                update['sha256'] = evidence.digest(tmp)
            os.replace(tmp, path)
        except Exception as e:
            _gain(track, st, was)
            tmp.unlink(missing_ok=True)
            step['failed'] = (str(e) or repr(e))[-TAIL:]
            steps.append(step)
            break
        rec.update(update)
        now = candidate
        step.update(gain_db=st['gain_db'], after=_short(now), picture=dict(copied=True, packets=a[1], sha256=a[0]))
        steps.append(step)
        log('delivery: %s was %+.2f dBTP, over the ceiling of %.1f: its sound is encoded again %.2f dB lower, now %+.2f dBTP; the picture stream is the same %d packets'
            % (path.name, step['before']['true_peak_db'], ceiling, by, now['true_peak_db'], a[1]))
    out.update({k: now.get(k) for k in ('true_peak_db', 'true_peak_db_raw', 'sample_peak_db', 'lufs', 'full_scale', 'by_channel', 'pairs', 'rate', 'channels')})
    if st is not None:
        out['track'] = dict(file=Path(track).name, as_made_db=st['made_db'], as_made_lufs=st.get('made_lufs'), gain_db=st['gain_db'])
    if steps:
        out['fixed'] = steps
    if stopped:
        out['stopped'] = stopped
    out.update(over=bool(over(now)), seconds=round(time.time() - t0, 1))
    return out


def master(path, one, track, frames, rate, cfg, log=None, where=None):
    """The one place every encode of a master passes. `one()` encodes the file and reads it back, and returns its
    record (rc 0: good). A failed try is made once more (config `finish_retry`). Config `master_peak`: "report"
    measures the sound of the encoded file and writes the numbers into the record under `peak`; "fix" also makes
    the track keep the ceiling before the encode (fit) and repairs a master that is over it after the encode.
    Off, and with nothing failed, this is `one()` and nothing else. track: the sound file the master is encoded
    from; frames: its pictures; rate: the bit rate of its sound, as the encode names it."""
    log = log or lib.log
    path, m = Path(path), mode(cfg, log)
    try:
        _second(path).unlink(missing_ok=True)        # (left by a start that was killed in the middle of a repair, in whatever mode this one runs)
    except OSError:
        pass
    if m == 'fix':
        try:
            fit(track, cfg, log)
        except Exception as e:
            _TRACKS.pop(str(track), None)
            log('delivery: the track %s could not be measured before the encode: %r' % (Path(track).name, e))
    rec = None
    try:
        rec = _master(path, one, track, frames, rate, cfg, log, where, m)
        return rec
    finally:
        st = _TRACKS.get(str(track)) if m == 'fix' else None
        if st is not None and st['lowered']:         # the masters are lower than the track by a number; the file is the track again
            try:
                _as_made(track, st)
            except OSError as e:
                log('delivery: the track %s could not be put back as it was made (it is %.2f dB lower): %r' % (Path(track).name, -st['gain_db'], e))
        if st is not None and rec is not None and rec.get('rc') == 0:
            st.setdefault('masters', {})[path.name] = st['gain_db']      # what this master's sound is lower by than the track
            try:
                _gain_note(track, st, where)
            except OSError as e:
                log('delivery: the gain of the masters could not be written beside %s: %r' % (Path(track).name, e))


def _no_encode(rec, k, most, frames):
    """Why a failed encode is not made once more (None: it is)."""
    if k >= most:
        return 'finish_retry is 0' if most == 0 else 'it was made %d times' % (k + 1)
    try:                                             # (master.encode gives an encoder 900 s and 2 s a frame, and ends it with -1)
        if rec.get('rc') == -1 and float(rec.get('seconds') or 0) >= 900 + 2 * int(frames) - 2:
            return 'it used up its whole time, and a second one would have no more'
    except (TypeError, ValueError):
        pass
    return None


def _master(path, one, track, frames, rate, cfg, log, where, m):
    rec, firsts, none = one(), [], None
    while rec.get('rc') != 0:
        none = _no_encode(rec, len(firsts), retries(cfg), frames)
        if none:
            break
        firsts.append(dict(task='encode of ' + path.name, rc=rec.get('rc'), seconds=rec.get('seconds'), said=str(rec.get('error') or '')[-TAIL:]))
        log('delivery: the encode of %s failed (%s): made once more' % (path.name, firsts[-1]['said'] or 'no word'))
        rec = one()
    key = 'master ' + path.name
    try:
        if firsts or rec.get('rc') != 0:             # (the record the caller gets is the encode's own, to the field, when nothing was made twice)
            if firsts:
                rec['retried'] = dict(tries=len(firsts) + 1, first=firsts[0])
            r = read(where)
            last = dict(task='encode of ' + path.name, rc=rec.get('rc'), seconds=rec.get('seconds'))
            if rec.get('rc') != 0:
                last['said'] = str(rec.get('error') or '')[-TAIL:]
            row = dict(what='the encode of ' + path.name, tries=firsts + [last], state='repaired' if rec.get('rc') == 0 else 'failed', counts=None)
            if not firsts and none:
                row['second_try'] = 'none: ' + none
            r['tasks']['encode of ' + path.name] = row
            count_retries(r, cfg)
            if rec.get('rc') != 0:                   # a master that is not there is said, whatever the bound on second tries is
                r['masters'].pop(path.name, None)
                r['lacks'][key] = dict(what='the encode of %s failed' % path.name, master=True,
                                       why=(last['said'] or 'no word') + ('; not made once more: ' + none if not firsts and none else ''))
            _save(r, where)
        elif (folder(where) / 'delivery.json').is_file():   # made well at once by this start: what an earlier start wrote
            r = read(where)                                  # of the failure of this encode goes
            if r['tasks'].pop('encode of ' + path.name, None) is not None:
                count_retries(r, cfg)
                _save(r, where)
        if rec.get('rc') == 0 and m == 'off':
            have(key, where)
        if rec.get('rc') == 0 and m != 'off':
            try:
                rec['peak'] = _peak(path, rec, track, frames, rate, cfg, m, log)
            except Exception as e:
                rec['peak'] = dict(mode=m, error=(str(e) or repr(e))[-TAIL:])
            p = rec['peak']
            r = read(where)
            r['masters'][path.name] = p
            if p.get('error'):
                r['lacks'][key] = dict(what='the sound of %s could not be measured after the encode' % path.name, why=p['error'], master=True)
            elif p['over']:
                failed = [s['failed'] for s in p.get('fixed') or [] if s.get('failed')]
                r['lacks'][key] = dict(master=True, what='%s is over the ceiling: its sound peaks at %+.2f dBTP, the ceiling is %.1f dBTP' % (
                    path.name, p['true_peak_db'], p['ceiling_dbtp']),
                    why=('the repair failed: ' + failed[0]) if failed else 'not repaired: master_peak is "report"' if m == 'report' else
                    'not repaired: the track could not be measured before the encode' if 'track' not in p else
                    ('not lowered further: ' + p['stopped']) if p.get('stopped') else
                    'still over after %d repairs (master_peak_tries)' % len(p.get('fixed') or []))
                log('delivery: %s' % r['lacks'][key]['what'], '(%s)' % r['lacks'][key]['why'])
            else:
                r['lacks'].pop(key, None)
            # what "fix" cost: a master that is quieter than its sound was made says so, with both loudnesses
            gain = float((p.get('track') or {}).get('gain_db') or 0.0)
            if gain < 0 and not p.get('error'):
                r['lacks']['level ' + path.name] = dict(master=True, what='%s is %.2f dB quieter than its sound was made, to keep the ceiling of %.1f dBTP: '
                                                        'it has %s LUFS, the sound as made %s LUFS' % (path.name, -gain, p['ceiling_dbtp'], p.get('lufs'), p['track'].get('as_made_lufs')))
            else:
                r['lacks'].pop('level ' + path.name, None)
            _save(r, where)
    except RecordError:
        raise
    except Exception as e:
        log('delivery: the record of %s could not be written: %r' % (path.name, e))
    return rec


# ---------------------------------------------------------------- the end
def lines(where=None, scenes=()):
    """What the film lacks, one sentence each: its own lacks, then those of its scenes (a scene's own clip being
    over the ceiling is the scene's matter: the film is cut from the scene's frames and its sound, not from its clip)."""
    def say(row):
        sentence = row['what'] + (' [%s]' % row['why'][:TAIL] if row.get('why') else '')
        return ' '.join(sentence.splitlines())
    r = read(where) if (folder(where) / 'delivery.json').is_file() else dict(lacks={})
    out = [say(row) for _, row in sorted(r['lacks'].items()) if isinstance(row, dict) and row.get('what')]
    theirs = {}
    for run in scenes:
        run = Path(run)
        mine = 'ambience of ' + run.name in r['lacks']     # (the film's own row for this scene's missing sound: said once)
        rows = [say(row) for key, row in sorted(read(run / 'film')['lacks'].items())
                if isinstance(row, dict) and row.get('what') and not row.get('master') and not (key == 'sound' and mine)] \
            if (run / 'film' / 'delivery.json').is_file() else []
        if rows:
            theirs[run.name] = rows
            out += ['scene %s: %s' % (run.name, x) for x in rows]
    return out, theirs


def last(rc, log=None, where=None, scenes=(), what='scene'):
    """The last line of a scene or of a film: what it was asked to carry and goes out without (nothing is printed
    when there is nothing to say). A film keeps its scenes' losses. An unpublished record prevents success."""
    log = log or lib.log
    try:
        said, theirs = lines(where, scenes)
        launch = folder(where).parent / 'preflight.json'
        if launch.is_file():
            import profiles
            r = read(where)
            r['preflight'] = json.loads(launch.read_text())
            _save(r, where)
            for line in profiles.lines(r['preflight']):
                log(line)
        if theirs or (folder(where) / 'delivery.json').is_file():
            r = read(where)
            if (r.get('scenes') or {}) != theirs:    # (a scene made good since the last cut: its sentences go)
                r['scenes'] = theirs
                _save(r, where)
        if said:
            text = '; '.join('(%d) %s' % (i, s) for i, s in enumerate(said, 1))
            log('THIS %s LACKS %d THING%s IT WAS ASKED TO CARRY: %s. See %s' % (what.upper(), len(said), '' if len(said) == 1 else 'S', text,
                                                                             folder(where) / 'delivery.json'))
    except Exception as e:
        log('DELIVERY INCOMPLETE: the last line could not be made:', repr(e)[:200])
        return rc or 1
    return rc
