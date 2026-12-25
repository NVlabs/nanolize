#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Common parts of the version-2 schedulers: sched.py (one scene), film.py (several scenes), hero.py (an experiment).

A scheduler is a program, not an agent. It owns the task graph of one run folder, the hand-over of files between
stages, the clocks and the votes. It can be killed at any moment and started again, on any node:

  - every task it hands out is first written to RUN/tasks/NAME.json (the journal). When the scheduler is started
    again it walks through the same stage code; a task that is in the journal is not handed out a second time and
    keeps its deadline, a session folder that was completely made is not made again;
  - only one scheduler works on a run: the one that holds the newest term file in RUN/lease/ (created with O_EXCL).
    It writes RUN/lease/hb every few seconds. A node agent that finds the heartbeat stale creates the next term
    and starts a scheduler; the old one, if it is still alive, sees the newer term and stops.
Standard library only (the film stage of sched.py uses numpy)."""
import fcntl
import hashlib
import json
import os
import random
import re
import shutil
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import release  # noqa: E402
import hold  # noqa: E402  (a pool-wide hold while an account refuses work)
import ask  # noqa: E402  (how judges are asked: pictures inside the message, the same picture twice, controls)
import records  # noqa: E402  (the film's event file)
import homes  # noqa: E402  (session homes: prepared, or made from the run's seed when a session takes one)
import fileio  # noqa: E402
import siteconf  # noqa: E402  (this cluster's paths, read from the site file)

V2 = Path(__file__).resolve().parent.parent
KIT, ROLES, JUDGE = V2 / 'kit', V2 / 'roles', V2 / 'judge'
SITE = siteconf.site()
WARM = Path(SITE.gpu_cache) / 'ComputeCache'
FF = SITE.ffmpeg
ME = os.environ.get('PILOT_NODE_NAME') or '%s-%s' % (socket.gethostname(), os.environ.get('SLURM_JOB_ID', str(os.getpid())))
CLAUDE_READ = ('The pictures are files in the current folder: %s. Open each of them with your Read tool before you '
               'answer; you have no other tool and need none.\n\n')


class C:                                  # the run this process works on
    RUN = Q = S = None
    SUB = {}
    T0 = 0.0
    TERM = 0
    CFG = None                            # the run's config.json, read once (cfg)
    SAME = {}                             # judge seats that were not asked: both pictures are the same (judge)
    CTL = {}                              # control twins of judge seats, until their answers are written down
    ENDS = [0, 0]                         # tasks waited for since the stage started: all, and those ended by their clock


# ---------------------------------------------------------------- small tools
def log(*a):
    line = '%s [%5.1f min] %s' % (time.strftime('%H:%M:%S'), (time.time() - C.T0) / 60, ' '.join(str(x) for x in a))
    print(line, flush=True)
    try:
        with open(C.RUN / 'sched.log', 'a') as f:
            f.write(line + '\n')
    except OSError:
        pass


def write_json(path, obj):
    fileio.write_json(path, obj, indent=1, ensure_ascii=False)


def read_stamp(path):
    """A time written by write_json(path, time.time()). A stamp that a kill left empty counts from the file's own age."""
    try:
        return float(Path(path).read_text())
    except (OSError, ValueError):
        try:
            return Path(path).stat().st_mtime
        except OSError:
            return time.time()


def fresh(p, now=None, seconds=60):
    """True when the file was written within the last seconds. A file that has just been removed (a worker that
    leaves takes its heartbeat with it) is not fresh; it must never raise: a scheduler once died of that stat."""
    try:
        return (now or time.time()) - os.stat(p).st_mtime < seconds
    except OSError:
        return False


from fileio import read_json


def compiles(p):
    try:
        compile(Path(p).read_text(), str(p), 'exec')
        return True
    except Exception:
        return False


def fill(text, **kw):
    for k, v in kw.items():
        text = text.replace('@%s@' % k, str(v))
    keeps = {'@%s@' % k for k, v in kw.items() if v == '@%s@' % k}      # a name the caller fills later, per version: no warning
    left = sorted(set(re.findall(r'@[A-Z][A-Z_0-9]*@', text)) - keeps)
    if left:
        log('WARNING: placeholders not filled:', left)
    return text


def cut(text, tag, keep=True):
    """Text between <!--TAG--> and <!--/TAG-->: kept without the markers, or removed with them."""
    pat = re.compile(r'<!--%s-->\n?(.*?)<!--/%s-->\n?' % (tag, tag), re.S)
    return pat.sub((lambda m: m.group(1)) if keep else '', text)


_SAID = set()


def words_language(cfg):
    """The language of every word a film shows (laid on the picture, drawn in a sequence, readable in a set), when
    its config names one (`words_language`: a film setting, passed by the film driver to each of its scenes).
    None when it names none: then no text says anything about language. A value that is not the name of a
    language in a few plain words is not used, and said once."""
    raw = (cfg or {}).get('words_language')
    v = re.sub(r'\s+', ' ', str(raw or '')).strip()
    if re.fullmatch(r"[^\W\d_][\w '(),-]{1,39}", v):
        return v
    if raw and repr(raw) not in _SAID:
        _SAID.add(repr(raw))
        say = 'WARNING: config key "words_language" is not used: %s is not the name of a language' % repr(raw)[:80]
        log(say) if C.RUN else print(say, file=sys.stderr)      # a tool that reads a lane text has no run to log to
    return None


WORDS_STYLE_MAX = 2500     # characters of a film's scheme of words (the scheme a revision director wrote for a film of ten scenes had 1,734)


def words_style(cfg):
    """The scheme by which a film sets every word it lays on a picture or draws in a sequence (`words_style`: a
    film setting in free text, given with the film or written once by whoever plans its words, and passed by the
    film driver to each of its scenes): which typeface, how large, where, how words come and go. One paragraph
    of plain text, or None when the film has none: then no text says anything about it. A scheme longer than
    WORDS_STYLE_MAX characters is used up to its last whole sentence within them, and that is said once: a
    scheme that is left out makes every team choose alone, which costs the film more than its last sentences. A
    value that is no plain text (not a string, too short, too long without the end of a sentence, or with the
    marks and placeholders of the role texts in it) is not used, and said once."""
    raw = (cfg or {}).get('words_style')
    v = re.sub(r'\s+', ' ', raw).strip() if isinstance(raw, str) else ''
    cut = len(v) > WORDS_STYLE_MAX
    if cut:
        end = v.rfind('. ', 0, WORDS_STYLE_MAX)
        v = v[:end + 1] if end >= 20 else ''
    if 20 <= len(v) <= WORDS_STYLE_MAX and not re.search(r'<!--|-->|@[A-Z][A-Z_0-9]*@|[\x00-\x1f\x7f]', v):
        if cut and repr(raw) not in _SAID:
            _SAID.add(repr(raw))
            say = 'WARNING: config key "words_style" is longer than %d characters: it is used up to its last whole sentence within them' % WORDS_STYLE_MAX
            log(say) if C.RUN else print(say, file=sys.stderr)
        return v
    if raw and repr(raw) not in _SAID:
        _SAID.add(repr(raw))
        say = 'WARNING: config key "words_style" is not used: %s is not one paragraph of plain text (20 to %d characters)' % (repr(raw)[:80], WORDS_STYLE_MAX)
        log(say) if C.RUN else print(say, file=sys.stderr)
    return None


def words_beats(cfg):
    """Where the beats of the film's music fall in the shots of a scene, as one sentence for the sessions that
    time words ('' when the scene was given none). `words_beats` is written by the film driver where it knows
    the place of a scene's shots in the film: {shot id: {"beats": [frames of the shot], "bars": [those of them
    on which a bar begins]}}."""
    raw = (cfg or {}).get('words_beats')
    rows = []
    for sid, v in sorted(raw.items(), key=lambda kv: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', str(kv[0]))]) if isinstance(raw, dict) else []:
        try:
            beats, bars = sorted({int(x) for x in v['beats']}), {int(x) for x in v.get('bars') or []}
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        if beats and re.fullmatch(r'[A-Za-z0-9_.-]{1,24}', str(sid)):
            rows.append('%s: %s' % (sid, ', '.join(('[%d]' if b in bars else '%d') % b for b in beats[:400])))
    if not rows:
        return ''
    return (' In this scene the beats of the film\'s music fall on these frames of each shot as it plays in the film (a bar begins on the '
            'frames in brackets): ' + '; '.join(rows) + '.')


def words(text, cfg):
    """A role, lane or judge text with its lines on the words a film shows. The line on their language (between
    the marks WORDS) is kept, with the language filled in, when the config names one. The line on the scheme
    they are set by (between the marks WORDSTYLE) is kept, with the scheme filled in, when the film has one. A
    line whose setting is not there is cut with its marks, so that the text is then byte for byte what it is
    without the line."""
    lang = words_language(cfg)
    text = cut(text, 'WORDS', keep=bool(lang))
    if lang:
        text = text.replace('@WORDS_LANGUAGE@', lang)
    style = words_style(cfg)
    text = cut(text, 'WORDSTYLE', keep=bool(style))
    return text.replace('@WORDS_STYLE@', style + words_beats(cfg)) if style else text


def words_cfg(cfg, show=None):
    """What a film passes to each of its scenes about the words it shows: their language and the scheme they are
    set by, each only when the film has it ({} with neither). The scheme is the one given in the film's config,
    else the one its planner wrote (show: the record of the film's plan)."""
    lang = words_language(cfg)
    style = words_style(cfg) or words_style(show if isinstance(show, dict) else None)
    return dict(dict(words_language=lang) if lang else {}, **(dict(words_style=style) if style else {}))


def codex_off(film_cfg=None):
    """True when a run starts no Codex session at all (`no_codex`: true, a setting of a film or of a run; the film
    driver writes it into the config of each of its scenes). Every session that would be a Codex session is then
    a Claude session: the same folder, the same task, the same sandbox. It takes no prepared Codex home, a judge
    gets its pictures as a Claude judge does, and a production session gets the effort and the extra passes of a
    Claude one. The names of seats and the records of votes go on calling the seats of the first family `codex`;
    which kind of session answered is the `kind` of the task's own record, and that is what the reports and the
    bill read. film_cfg: a config to ask instead of this run's own."""
    return bool(cfg('no_codex', False) if film_cfg is None else film_cfg.get('no_codex', False))


def seat(model, author=False, film_cfg=None):
    """The kind of session that sits where a caller names `model` ('codex' or 'claude') in this run. author: the seat
    writes (a production session). `authors`: "claude" in the config gives every such seat to a Claude session and
    leaves the seats that judge and review to the families they had: the picture is written by one model and looked
    at by both. Without the key, and for every seat that does not write, the rule is the one of `no_codex` alone.
    film_cfg: a config to ask about `no_codex` instead of this run's own (a reader that holds one)."""
    if model != 'claude' and (codex_off(film_cfg) or (author and cfg('authors') == 'claude')):
        return 'claude'
    return model


def models_cfg(film_cfg):
    """What a film passes to each of its scenes about the kinds of session it uses ({} when it says nothing)."""
    return dict(no_codex=True) if codex_off(film_cfg or {}) else {}


def files_of(folder, rel='out'):
    import simlane                                  # a folder that holds motion data (FOLDER/data): its three files travel with it
    import carry                                    # a set with the folders a solo author's modules read (FOLDER/carried.json): they travel with it
    return ([(p, '%s/%s' % (rel, p.name)) for p in sorted(Path(folder).iterdir()) if p.is_file() and not p.name.startswith('.')]
            + simlane.files(folder, rel) + carry.files(folder, rel))


def copy_into(src, dst):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name('.%s.%d.tmp' % (dst.name, os.getpid()))
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def home_free_gb():
    try:
        st = os.statvfs(SITE.home)
        return st.f_bavail * st.f_frsize / 1e9
    except OSError:
        return None


# ---------------------------------------------------------------- the lease
def _terms():
    out = []
    for n in os.listdir(C.RUN / 'lease'):
        m = re.match(r'term-(\d+)$', n)
        if m:
            out.append(int(m.group(1)))
    return out


def own():
    try:
        return max(_terms() or [0]) <= C.TERM
    except OSError:
        log('cannot verify lease ownership')
        return False


def guard():
    release.verify(C.RUN)
    if not own():
        log('no confirmed ownership of this run (my term %d): stopping' % C.TERM)
        os._exit(0)


def _beat():
    while True:
        try:
            guard()
        except release.Mismatch as exc:
            print(exc, file=sys.stderr, flush=True)
            os._exit(78)
        try:
            write_json(C.RUN / 'lease' / 'hb', dict(t=time.time(), term=C.TERM, host=ME, pid=os.getpid()))
        except OSError:
            pass
        time.sleep(5)


def init(run, term=None):
    """Bind this process to a run folder and take (or confirm) the lease on it."""
    C.RUN = Path(run).resolve()
    release.verify(C.RUN)
    C.Q, C.S = C.RUN / 'q', C.RUN / 's'
    for d in (C.Q / 'todo', C.Q / 'run', C.Q / 'done', C.Q / 'agents', C.S, C.RUN / 'stage', C.RUN / 'tasks', C.RUN / 'lease',
              C.RUN / 'dailies'):
        d.mkdir(parents=True, exist_ok=True)
    t0 = C.RUN / 'T0'
    if not t0.exists():
        write_json(t0, time.time())                 # written whole or not at all
    C.T0 = read_stamp(t0)
    if term is None:
        while True:
            term = max(_terms() or [0]) + 1
            try:
                fd = os.open(C.RUN / 'lease' / ('term-%06d' % term), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, ME.encode())
                os.close(fd)
                break
            except FileExistsError:
                continue
    C.TERM = int(term)
    threading.Thread(target=_beat, daemon=True).start()
    hf = home_free_gb()
    if not (C.RUN / 'home_start').exists() and hf is not None:
        (C.RUN / 'home_start').write_text('%.4f' % hf)
    log('scheduler %s, term %d, pid %d, home free %s GB' % (ME, C.TERM, os.getpid(), None if hf is None else round(hf, 2)))


# ---------------------------------------------------------------- sessions and tasks
class NoHome(RuntimeError):
    """No prepared home is left for a session (morehomes.py adds some to a run), or the ones that are left are kept
    for the seats that count."""


HOME_RESERVE = 20       # prepared homes of the judges' pool that advisory seats and control twins leave (config: home_reserve)


def homes_left(pool):
    return homes.left(C.RUN, pool)


def take_home(pool):
    """A home for one session (homes.py): a prepared one, or one made now from the run's seed."""
    try:
        return homes.take(C.RUN, pool)
    except homes.NoneLeft:
        raise NoHome('no CODEX_HOME left in pool ' + pool)


class QuestionChanged(RuntimeError):
    """A logical seat already exists with other inputs. Do not overwrite it or reuse it."""


from fileio import fingerprint


def question(prompt, role, files):
    import evidence
    # Preserve order (including flipped pairs) and the final overlay at each destination.
    attached = {}
    for src, rel in files:
        p = Path(src)
        if p.is_dir():
            for f in sorted(p.rglob('*')):
                if f.is_file():
                    attached[str(Path(rel) / f.relative_to(p))] = evidence.digest(f)
        elif p.is_file():
            attached[str(rel)] = evidence.digest(p)
    return session_key(prompt, role, attached), attached


def session_key(prompt, role, attached):
    items = list(attached.items()) if role in ('judge', 'critic') else sorted(attached.items())
    return fingerprint([role, prompt, items])


def check_inputs(d, prompt, attached):
    import evidence
    if (d / 'PROMPT.md').read_bytes() != prompt.encode():
        raise QuestionChanged('prompt changed: ' + d.name)
    # Only an author may change their working copies. The seed must always match.
    folders = ['inputs']
    if (d / 'inputs/ROLE').read_text().strip() in ('code', 'judge', 'critic') and (d / 'work').resolve() != d / 'inputs':
        folders.append('work')
    for rel, expected in attached.items():
        for folder in folders:
            p = d / folder / rel
            if not p.is_file() or evidence.digest(p) != expected:
                raise QuestionChanged('attachment changed: %s/%s' % (d.name, rel))


def task_question(d, kind, opt):
    import evidence
    # Include the actual command, model, attachment order and read-only render inputs.
    prompt = (d / 'PROMPT.md').read_bytes().decode()
    role = (d / 'inputs/ROLE').read_text().rstrip('\n')
    attached = read_json(d / 'attachments.json')
    if not isinstance(attached, dict) or session_key(prompt, role, attached) != (d / '.made').read_text():
        raise QuestionChanged('session receipt changed: ' + d.name)
    check_inputs(d, prompt, attached)
    seed = {str(p.relative_to(d / 'inputs')): evidence.digest(p) for p in (d / 'inputs').rglob('*')
            if p.is_file() and str(p.relative_to(d / 'inputs')) not in attached}
    # max_px: the size the node reduces a judge's pictures to before it sends them (ask.first_message). Another limit is
    # another question: the judge would see other pictures.
    keys = ('cmd','model','images','schema','tools','effort','kit','ro','web','answer','topup','max_px')
    if opt.get('proof'):
        keys += ('proof',)
        if opt.get('against'):
            keys += ('against',)
    mounts = []
    if kind == 'cmd':
        for spec in opt.get('ro', []):
            src, _, rel = spec.partition(':')
            for path in sorted(Path(src).glob('*.blend')):
                if rel + '/' + path.name in opt['cmd']:
                    mounts.append((rel, path.name, evidence.digest(path)))
    direct = [(n, evidence.digest(d / 'work' / n)) for n in list(opt.get('images') or []) + [opt.get('schema')] if n]
    return fingerprint([seed, direct, (d / '.made').read_text(), kind,
                        {k:opt.get(k) for k in keys}, mounts])


def new_session(name, prompt, role, files=(), pool='hi', warm=True, agents=True, kit=None):
    """Make the folder of a session or code task. pool: the pool of prepared Codex homes to take one from; None for
    code tasks and for Claude sessions (their login copy is made by the node agent at launch). Made once: when the
    scheduler is restarted, a folder that was completed is returned as it is."""
    guard()
    if pool and codex_off():                        # this run starts no Codex session: no prepared home is taken
        pool = None
    d = C.S / name
    files = list(files)
    key, attached = question(prompt, role, files)
    if (d / '.made').exists():
        if (d / '.made').read_text() != key:
            raise QuestionChanged('session inputs changed: ' + name)
        check_inputs(d, prompt, attached)
        return d
    if d.exists():
        os.rename(d, C.S / ('%s.old%d' % (name, time.time_ns())))
    (d / 'work' / 'out').mkdir(parents=True)
    (d / 'cache').mkdir()
    (d / 'log').mkdir()
    if agents:
        text = ((kit or KIT) / 'AGENTS.md').read_text()
        import simlane
        text += simlane.agents(kit or KIT)          # a data-led scene: the other case of motion ('' for every other scene)
        (d / 'work' / 'AGENTS.md').write_text(text)
        (d / 'work' / 'CLAUDE.md').write_text(text)
    (d / 'PROMPT.md').write_text(prompt)
    (d / 'work' / 'ROLE').write_text(role + '\n')
    if pool:
        os.rename(take_home(pool), d / 'home')
    else:
        (d / 'home').mkdir()
    if warm:
        (d / 'cache' / 'nv').mkdir()
        shutil.copytree(WARM, d / 'cache' / 'nv' / 'ComputeCache')
    for src, rel in files:
        dst = d / 'work' / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if Path(src).is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        elif Path(src).exists():
            shutil.copyfile(src, dst)
    # One immutable seed per session. Only a successful attempt becomes its output.
    (d / 'work').rename(d / 'inputs')
    (d / 'work').symlink_to('inputs')
    check_inputs(d, prompt, attached)
    write_json(d / 'attachments.json', attached)
    marker = d / ('.made.%d.tmp' % os.getpid())
    marker.write_text(key)
    os.replace(marker, d / '.made')
    return d


def _queued(name):
    q = C.Q
    if (q / 'done' / (name + '.json')).exists():
        return True
    bases = ('g_%s.json' % name, 'c_%s.json' % name)
    if any((q / 'todo' / b).exists() for b in bases):
        return True
    try:
        for fn in os.listdir(q / 'run'):
            if fn.partition('@')[0] in bases or (fn.startswith('.take.') and fn.endswith(bases)):
                return True
    except OSError:
        return True
    return (q / 'done' / (name + '.json')).exists()      # it may have finished while we were looking


SUBMIT_GAP = float(os.environ.get('PILOT_SUBMIT_GAP', '0.7'))


class StartBusy(RuntimeError):
    """The start slot is taken. The caller will retry from its next poll."""


def pace(block=True, until=None):
    """Sessions are handed out at most one per SUBMIT_GAP seconds over all the runs of a pool, so that no stage can
    start a burst (465 judges handed out at once started 23 sessions a second on nodes whose own spacing failed, and
    432 of the starts were refused by the service and had to be tried again). A slot is taken by creating its file
    exclusively in POOL/starts, or in the folder that every pool of the same account shares (PILOT_STARTS,
    hold.starts_dir)."""
    d = hold.starts_dir(C.RUN.parent)
    try:
        d.mkdir(exist_ok=True)
    except OSError:
        return
    for _ in range(4000):
        n = int(time.time() / SUBMIT_GAP)
        try:
            os.close(os.open(d / ('s%d' % n), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            if not block or (until is not None and time.time() >= until):
                raise StartBusy()
            delay = SUBMIT_GAP * (0.25 + 0.5 * random.random())
            time.sleep(delay if until is None else min(delay, max(0, until - time.time())))
            continue
        except OSError:
            return
        for k in range(n - 170, n - 160):
            try:
                os.unlink(d / ('s%d' % k))
            except OSError:
                pass
        return


def slot():
    """One try at a start slot, without waiting (see pace): True when this caller has the slot of this moment, or
    when no slots can be kept at all; False when another start has it. For a caller that must not stand still (the
    late sound is moved on from the farm's poll loop): it sets C.paced while it hands its session out, and tries
    again at its next step when there was no slot."""
    d, n = hold.starts_dir(C.RUN.parent), int(time.time() / SUBMIT_GAP)
    try:
        d.mkdir(exist_ok=True)
        os.close(os.open(d / ('s%d' % n), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    except OSError:
        return True
    for k in range(n - 170, n - 160):               # as pace(): the slots of two minutes ago are taken away
        try:
            os.unlink(d / ('s%d' % k))
        except OSError:
            pass
    return True


def submit(name, d, kind='codex', ngpu=1, minutes=10.0, grace=75, clock=None, queue_min=40.0, defer_if_busy=False, submit_before=None, **kw):
    """Hand a task to the node agents. Replay-safe: a task already in the journal is not handed out again and keeps
    its deadline; if it is in the journal but nowhere in the queue (the scheduler died in between), it is queued.
    clock='start': the task's minutes count from the moment a node starts it, not from now (a task that wants a GPU
    of its own may have to queue; it may wait up to queue_min minutes). The node writes the new deadline into the
    task's file in q/run."""
    guard()
    # `review_effort`: the reasoning effort of a Claude session that judges or reviews (it answers by a schema: judges,
    # critics, readers, close looks). Without the key such a session runs at the CLI's default, as before; the effort
    # of the Codex seats that review is the one their prepared homes were made with (mkrun.py --med-effort).
    if kw.get('schema') and 'effort' not in kw and cfg('review_effort') and (kind == 'claude' or (kind == 'codex' and codex_off())):
        kw['effort'] = cfg('review_effort')
    if kind == 'codex' and codex_off():             # this run starts no Codex session (codex_off): a Claude session in its place
        kind = 'claude'
        if cfg('claude_effort') and 'effort' not in kw:
            kw['effort'] = cfg('claude_effort')
    j = C.RUN / 'tasks' / (name + '.json')
    t = read_json(j)
    key = task_question(d, kind, kw)
    if j.exists() and (not t or t.get('question') != key or task_question(d, t['kind'], t) != key):
        raise QuestionChanged('journal mismatch: ' + name)
    done = read_json(C.Q / 'done' / (name + '.json'))
    if done is not None and (not t or done.get('question') != key):
        raise QuestionChanged('completion mismatch: ' + name)
    if t is None:
        asked = time.time()
        if kind != 'cmd' and not getattr(C, 'paced', False):      # C.paced: the caller took its slot itself (slot())
            if defer_if_busy:
                pace(block=False)
            elif submit_before is not None:
                pace(until=submit_before)
            else:
                pace()
        now = time.time()
        if submit_before is not None and now >= submit_before:
            raise StartBusy()                       # preparing attachments or pacing used up the remaining time
        slack = queue_min * 60 if clock == 'start' else 0
        t = dict(name=name, dir=str(d), question=key, kind=kind, ngpu=ngpu, deadline=now + minutes * 60 + slack, hard=now + minutes * 60 + grace + slack,
                 minutes=minutes, grace=grace, born=now, **kw)
        # a Claude task that is one short call writes its prompt cache at the five-minute price (ask.short_call). The
        # mark is not part of the question: the request is the same, only what its cache write is billed at differs.
        if ask.short_call(t) and cfg('claude_cache_5m', True):
            t['cache_5m'] = True
        if clock:
            t['clock'] = clock
        write_json(j, t)
        records.event(C.RUN, 'out', task=name, kind=kind, ngpu=ngpu, minutes=minutes, asked=asked, paced=now - asked)
    C.SUB[name] = t
    # A node returning a claim takes this same lock. Replay must see the claim or the time it returned.
    with j.open() as journal:
        fcntl.flock(journal, fcntl.LOCK_EX)
        if _queued(name):
            return t
        fn = ('g_' if t['ngpu'] else 'c_') + name + '.json'
        tmp = C.Q / ('.' + fn)
        tmp.write_text(json.dumps(t))
        os.replace(tmp, C.Q / 'todo' / fn)
    return t


def _hard(n):
    """When a task must have ended: for a task whose clock starts on the node, what the node wrote."""
    t = C.SUB[n]
    if t.get('clock') == 'start':
        for pre in ('g_', 'c_'):
            for p in (C.Q / 'run').glob(pre + n + '.json@*'):
                r = read_json(p)
                if r and r.get('hard'):
                    return r['hard']
    # a hold on its account (hold.py) and the time this run stopped to wait (gate.py) do not count against its time
    return t['hard'] + hold.shift(C.RUN.parent, t.get('kind'), hold.born(t), run=C.RUN)


def finish_lost(n, now):
    """Publish a lost result atomically with respect to an agent finishing the task."""
    with (C.RUN / 'tasks' / (n + '.json')).open() as journal:
        fcntl.flock(journal, fcntl.LOCK_EX)
        rec = read_json(C.Q / 'done' / (n + '.json'))
        if rec is not None:
            if rec.get('question') != C.SUB[n]['question']:
                raise QuestionChanged('wrong result: ' + n)
            return rec
        for pre in ('g_', 'c_'):
            try:
                os.unlink(C.Q / 'todo' / (pre + n + '.json'))
            except OSError:
                pass
        rec = dict(name=n, question=C.SUB[n]['question'], rc=-9, lost=True, start=None, end=now)
        write_json(C.Q / 'done' / (n + '.json'), rec)
        log('LOST', n)
        records.event(C.RUN, 'lost', task=n)
        return rec


def wait(names, tick=None, every=30, progress=None):
    pending, out, last = set(names), {}, 0.0
    while pending:
        now = time.time()
        for n in list(pending):
            rec = read_json(C.Q / 'done' / (n + '.json'))
            if rec is not None:
                if rec.get('question') != C.SUB[n]['question']:
                    raise QuestionChanged('wrong result: ' + n)
                out[n] = rec
                pending.discard(n)
            elif now > _hard(n) + 180:                   # nobody ran it, or its node died with too little time left
                out[n] = finish_lost(n, now)
                pending.discard(n)
        if progress:
            progress(out)                               # work dependent on these results, with errors propagated
        if tick and now - last > every:
            last = now
            try:
                tick()
            except Exception as e:
                log('tick error', repr(e))
        if pending:
            time.sleep(2)
    C.ENDS[0] += len(out)                                # for the record of why a stage ended (stage)
    C.ENDS[1] += sum(1 for r in out.values() if r.get('lost') or r.get('rc') == 124)
    return out


def code_task(name, files, cmd, ngpu=1, minutes=10.0, excl=False, ro=None, kit=None, submit_before=None, proof=None, against=None, review=None):
    d = new_session(name, '', 'code', files=files, pool=None, kit=kit)
    kw = dict(cmd=cmd)
    if proof:
        kw['proof'] = proof
        if against:
            kw.update(against=against, review=review)   # the versions and rules enter the question, the clocks can change
    if submit_before is not None:
        kw['submit_before'] = submit_before
    if excl:
        kw['excl'] = True
    if ro:
        kw['ro'] = ro
    if kit:
        kw['kit'] = str(kit)
    submit(name, d, kind='cmd', ngpu=ngpu, minutes=minutes, grace=30, clock='start' if excl else None, **kw)
    return d


def cfg(key, default=None):
    """A key of this run's configuration. The options of the judge call are read here and not in each scheduler
    program, because every one of them asks its judges through judge()."""
    if C.CFG is None:
        C.CFG = read_json(C.RUN / 'config.json', {}) or {}
    v = C.CFG.get(key)
    return default if v is None else v


def judge_text(prompt, names, model):
    """The whole question of a judge session, as judge() writes it and ballot() checks it."""
    if model != 'claude':
        return prompt
    return (ask.INLINE_HEAD if cfg('judge_inline', True) else CLAUDE_READ) % ', '.join(names) + prompt


def _ask(name, prompt, pictures, schema, minutes, model, submit_before=None):
    files = [(src, n) for src, n in pictures] + [(JUDGE / schema, 'schema.json')]
    names = [n for _, n in pictures]
    if model == 'claude':
        d = new_session(name, judge_text(prompt, names, model), 'judge', files=files, pool=None, warm=False, agents=False)
        if cfg('judge_inline', True):               # the pictures are part of its first message; it has no tool at all (ask.py)
            submit(name, d, submit_before=submit_before, kind='claude', ngpu=0, minutes=minutes, grace=30, images=names, schema='schema.json', answer='answer.json',
                   tools='', max_px=int(cfg('judge_max_px', ask.MAX_PX)))
        else:                                       # the earlier way: it opens the files with a Read tool
            submit(name, d, submit_before=submit_before, kind='claude', ngpu=0, minutes=minutes, grace=30, schema='schema.json', answer='answer.json', tools='Read')
    else:
        d = new_session(name, prompt, 'judge', files=files, pool='med', warm=False, agents=False)
        submit(name, d, submit_before=submit_before, ngpu=0, minutes=minutes, grace=30, images=names, schema='schema.json', answer='answer.json')
    return d


_measured = {}


def _strips(pictures):
    return len(pictures) == 4 and [n for _, n in pictures[2:]] == ['LEFT_TIME.png', 'RIGHT_TIME.png']


def _same(pictures, schema):
    """The answer of a seat whose two pictures are the same picture (ask.py: mean and peak difference under the
    limits same_mean and same_peak of the configuration), or None: then the seat is asked. Only for questions whose
    schema can say "tie" on every choice. The measure is taken once for each pair of files."""
    if _strips(pictures):                           # no tie on identical stills when the two versions move differently
        a, b = _same(pictures[:2], schema), _same(pictures[2:], schema)
        return dict(a, strips=b['measure']) if a and b else None
    if len(pictures) != 2 or not cfg('same_pairs', True):
        return None
    if ask.tie_answer(read_json(JUDGE / schema), '') is None:
        return None
    import evidence
    a, b = Path(pictures[0][0]), Path(pictures[1][0])
    key = tuple(sorted((evidence.digest(a), evidence.digest(b))))
    if key not in _measured:
        ask.FF = FF
        _measured[key] = (0.0, 0, 0.0) if key[0] == key[1] else ask.difference(a, b)
    m = _measured[key]
    if not ask.same(m, cfg('same_mean', ask.SAME_MEAN), cfg('same_peak', ask.SAME_PEAK)):
        return None
    text = 'identical pictures, not sent to a judge: mean difference %.3f of 255, largest %d' % (m[0], m[1])
    return dict(ask.tie_answer(read_json(JUDGE / schema), text), identical=True, measure=dict(mean=round(m[0], 4), peak=m[1], share=round(m[2], 6)))


def _control(name, prompt, pictures, schema, minutes, model):
    """A control twin for a small share of the pair seats: the same question with one of the seat's pictures on both
    sides. Its answer is written down (judged) and counted in no decision."""
    share = float(cfg('control_share', ask.CONTROL_SHARE))
    if share <= 0 or (len(pictures) != 2 and not _strips(pictures)) or ask.tie_answer(read_json(JUDGE / schema), '') is None:
        return
    take, side = ask.is_control(name, share)
    if not take:
        return
    pics = []
    for i in range(0, len(pictures), 2):            # same side in the stills and any accompanying strips
        src, name_on_side = pictures[i + side]
        pics.extend((src, Path(n).stem + Path(name_on_side).suffix) for _, n in pictures[i:i + 2])
    try:
        if model != 'claude' and homes_left('med') < int(cfg('home_reserve', HOME_RESERVE)):
            return                                  # the prepared homes are for the seats that count
        _ask(name + 'k', prompt, pics, schema, minutes, model)
    except (NoHome, QuestionChanged, OSError) as exc:
        log('no control for', name, repr(exc)[:120])
        return
    C.CTL[name + 'k'] = dict(seat=name, prompt=prompt, pictures=pics, schema=schema, model=model, shows=pictures[side][1])


def judge(name, prompt, pictures, schema, minutes=6, model='codex', advisory=False, submit_before=None):
    """A fresh session that sees only its pictures. pictures: list of (source file, name inside the session).
    model 'codex': a Codex session with the pictures attached; 'claude': a Claude session with the pictures inside
    its first message. Returns the session folder, or None when nobody is asked because the two pictures of the
    pair are the same picture: judged() then gives that seat the answer of _same().
    advisory: a seat whose answer decides nothing (a pilot's shadow judge or close look, a reader of the plan). It
    raises NoHome instead of taking one of the last `home_reserve` prepared homes: a run whose homes run out waits
    for a person, and what does not count must not bring that about. It gets no control twin: the answer of a twin
    is written down by the judged() of its seat, and an advisory seat is read by its pilot, not by judged()."""
    model = seat(model)                             # a run without Codex sessions asks a Claude judge in every seat
    files = [(src, n) for src, n in pictures] + [(JUDGE / schema, 'schema.json')]
    if not pictures or any(not Path(p).is_file() for p,_ in files):
        raise QuestionChanged('missing judge input: ' + name)
    same = _same(pictures, schema)
    if same is not None:
        C.SAME[name] = dict(same, model=model)
        return None
    C.SAME.pop(name, None)                          # a seat of this name whose pictures were the same before is asked now
    if advisory and model != 'claude' and not (C.S / name / '.made').exists():      # asked already: it has its home
        left = homes_left('med')
        if left < int(cfg('home_reserve', HOME_RESERVE)):
            raise NoHome('%d prepared homes left in pool med, kept for the seats that count: %s is not asked' % (left, name))
    d = _ask(name, prompt, pictures, schema, minutes, model, submit_before)
    if not advisory:
        _control(name, prompt, pictures, schema, minutes, model)
    return d


def answer(name):
    import evidence
    a = evidence.admit(C.S / name, lambda out: read_json(out.parent / 'answer.json'))
    return a if isinstance(a, dict) else None


# Schemas here use only closed objects, arrays, strings and integer enums.
# UNSEEN finds wording that reads like "the pictures did not reach me". It is a note for the log and never a reason to
# drop a ballot (see wording() below): a judge who has seen the pictures may well write "no frame shows a splice".
# Whether the pictures arrived before the answer is decided from the session's own record, in ballot().
UNSEEN = re.compile(
    r"\b(?:^placeholder(?: answer| vote)?[.!;]?$|unseen (?:images?|pictures?)|"
    r"(?:no|(?:don't|do not|didn't|did not|cannot|can't|couldn't|could not) (?:have|get|gain))"
    r" (?:any )?(?:visual )?access to (?:any |the |either |both )?(?:images?|pictures?|frames?|files?|attachments?)|"
    r"(?:images?|pictures?|files?|frames?|attachments?|pngs?|jpe?gs?) (?:didn't|did not|failed to|wouldn't|won't|couldn't) (?:load|open|download|display|appear|come through)|"
    r"(?:only (?:see|saw|received|have) (?:the )?(?:text|file ?names?|paths?|prompts?)|"
    r"(?:unable to|can't|cannot|couldn't|could not) (?:see|view|access) (?:anything|either|both)(?:[.!?,]|$))|"
    r"(?:pending|awaiting) (?:images?|pictures?|reads?)|"
    r"(?:images?|pictures?|files?|frames?) (?:are |were |have |have been )?not (?:yet )?"
    r"(?:seen|read|viewed|evaluated|inspected|received|delivered|supplied|accessible|provided|available)|"
    r"(?:never|not|haven't|hadn't|have not|had not) (?:yet )?(?:seen|received|supplied|given|shown|viewed|provided|sent)"
    r" (?:any |the |either |both )?(?:images?|pictures?|frames?|files?)|"
    r"without (?:seeing|viewing|access to)|pending (?:a )?(?:read|view)|"
    r"(?:no|neither|missing|absent|unavailable|unreadable) (?:actual |visible |attached |input |provided |source |usable |accessible |left |right )*"
    # "No frame shows a splice" describes pictured content. "No frames" alone denies delivery.
    r"(?:images?|pictures?|attachments?|frames?(?! (?:shows?|depicts?|contains?) (?:a|an|the|any) )|photos?|visuals?|files?)|"
    r"(?:cannot|can't|can not|couldn't|could not|don't|do not|did not|didn't|haven't|have not|unable to|failed to)"
    r" (?:actually |yet |directly |been able to )?(?:see|read|view|open|inspect|access|load|receive|received|seen|have|compare|get)"
    r"(?: (?:the|either|both|any|of|actual|two|provided|attached|first|second|these|those|input|your|a|an))*"
    r" (?:left|right|sides?|images?|pictures?|files?|attachments?|photos?|frames?|visuals?|them)|"
    r"(?:images?|pictures?|files?|attachments?|photos?|frames?) (?:are |is |were |was |have been |has been )?"
    r"(?:missing|unavailable|absent|unreadable|inaccessible|not (?:available|provided|visible|attached|included|loaded|received|shown|accessible|delivered)|"
    r"(?:could not|cannot|can't) be (?:seen|opened|read|viewed)))\b", re.I)


def valid_answer(value, schema):
    kind = schema['type']
    if kind == 'object':
        return (isinstance(value, dict) and set(value) == set(schema['required']) and
                all(valid_answer(v, schema['properties'][k]) for k, v in value.items()))
    if kind == 'array':
        return isinstance(value, list) and all(valid_answer(x, schema['items']) for x in value)
    if kind == 'string':
        if not isinstance(value, str) or not value.strip():
            return False
    elif kind != 'integer' or type(value) is not int:
        return False
    return 'enum' not in schema or value in schema['enum']


def wording(value):
    """The phrases of an answer that read like a judge who did not get the pictures. For the log only."""
    found = []
    todo = [value]
    while todo:
        v = todo.pop()
        if isinstance(v, dict):
            todo += list(v.values())
        elif isinstance(v, list):
            todo += v
        elif isinstance(v, str):
            m = UNSEEN.search(' '.join(v.replace('’', "'").split()))
            if m:
                found.append(m.group(0))
    return found


def decodes_image(raw):
    import subprocess
    decoder = FF if Path(FF).is_file() else 'ffmpeg'
    try:
        p = subprocess.run([decoder, '-nostdin', '-v', 'error', '-xerror', '-threads', '1',
                            '-i', 'pipe:0', '-map', '0:v:0', '-frames:v', '1',
                            '-abort_on', 'empty_output_stream', '-f', 'null', '-'],
                           input=raw, capture_output=True, timeout=45)
        return p.returncode == 0 and not p.stderr
    except (OSError, subprocess.SubprocessError):
        return False


def claude_saw(path, files, ans):
    """Read results interleave with blocks of a single assistant message. Snapshot at its first block."""
    import base64
    reads, starts, seen, reading = {}, {}, set(), set()
    decision = final = None
    with path.open() as stream:
        for line in stream:
            event = json.loads(line)
            kind = event['type']
            if kind == 'result':
                if final or event.get('is_error') or event.get('structured_output') != ans:
                    return False
                final = decision
            if kind not in ('assistant', 'user'):
                continue
            msg = event['message']
            if kind == 'assistant':
                mid = msg['id']
                starts.setdefault(mid, seen.copy())
            for part in msg['content']:
                if not isinstance(part, dict):
                    continue
                if kind == 'assistant' and part['type'] == 'tool_use':
                    if part['name'] == 'Read':
                        reading.add(mid)
                        p = Path(part['input']['file_path'])
                        if p.parent in (Path('.'), Path('/home/c2v/work')):
                            reads[part['id']] = p.name
                    elif part['name'] == 'StructuredOutput':
                        decision = mid if part['input'] == ans else None
                if kind == 'user' and part['type'] == 'tool_result' and not part.get('is_error'):
                    name = reads.pop(part.get('tool_use_id'), None)
                    for item in part.get('content') or []:
                        if name and isinstance(item, dict) and item.get('type') == 'image':
                            src = item.get('source') or {}
                            if src.get('type') == 'base64' and src.get('media_type','').startswith('image/'):
                                raw = base64.b64decode(src['data'], validate=True)
                                if raw.startswith((b'\xff\xd8', b'\x89PNG', b'GIF8', b'RIFF')) and decodes_image(raw):
                                    seen.add(name)
    return bool(final and final == decision and final not in reading and set(files) <= starts[final])


def ballot(name, prompt, pictures, schema, model):
    model = seat(model)                             # as judge() asked it
    d = C.S / name
    ans = answer(name)
    rec = read_json(C.Q / 'done' / (name + '.json')) or {}
    files = [f for _,f in pictures]
    text = judge_text(prompt, files, model)
    key, inputs = question(text, 'judge', list(pictures) + [(JUDGE / schema, 'schema.json')])
    if (d / '.made').read_text() != key:
        raise QuestionChanged('ballot inputs changed: ' + name)
    check_inputs(d, text, inputs)
    try:
        if (not ans or not files or rec.get('kind') != model or rec.get('is_error')
                or not valid_answer(ans, read_json(JUDGE / schema))):
            return None
        if model == 'claude' and C.SUB[name].get('images'):      # its pictures were inside its one message (ask.py)
            if C.SUB[name]['images'] != files or not ask.delivered(d, rec, files, ans):
                return None
        elif model == 'claude':
            i = 10 * rec.get('attempt', 0) + rec.get('tries', 1) - 1
            trace = d / 'log' / ('events%s.jsonl' % ('.%d' % i if i else ''))
            if not claude_saw(trace, files, ans):
                return None
        elif C.SUB[name].get('images') != files:
            return None
        noted = wording(ans)
        if noted:                                  # the hard rule above has passed: the ballot counts, the wording is noted
            log('ballot kept, wording noted:', name, model, noted[:3])
        return ans
    except (KeyError, AttributeError, TypeError, ValueError, OSError):
        return None


def judged(names, again=True, **kw):
    """Wait for judge sessions; a judge that gave no answer is asked once more (same pictures, a fresh session).
    names: list of (name, prompt, pictures, schema, model). Returns {name: answer or None}.
    A seat that judge() did not ask, because its two pictures are the same picture, gets its answer here: a dict
    with identical=True and "tie" on every choice of the schema. It is an answer, not a missing ballot: it is not
    asked again, votes_for() counts it as a tie, and it is a vote for neither side."""
    same = {n[0]: C.SAME[n[0]] for n in names if n[0] in C.SAME}
    names = [n for n in names if n[0] not in same]
    mine = {n[0] for n in names}
    # The control twins of these seats are waited for with them. Not the twins of other seats (another contest, the
    # advisory seats of the pilots, which nobody passes through here): a vote that counts does not wait for those.
    twins = [k for k, c in C.CTL.items() if c['seat'] in mine]
    wait([n[0] for n in names] + twins)
    out, redo = {}, {}
    for n, prompt, pictures, schema, model in names:
        out[n] = ballot(n, prompt, pictures, schema, model)
        unseen = schema == 'revisej_schema.json' and out[n] and out[n].get('asked') == out[n].get('fits') == 'cannot tell'
        if again and (out[n] is None or unseen):
            try:
                judge(n + 'r', prompt, pictures, schema, model=model, **kw)
            except NoHome as exc:
                log('empty seat', n, exc)
                continue
            redo[n] = (prompt, pictures, schema, model)
    if redo:
        log('judges without an answer, asked again:', len(redo))
        again_twins = [k for k, c in C.CTL.items() if c['seat'][:-1] in redo and c['seat'].endswith('r')]
        wait([n + 'r' for n in redo] + again_twins)
        for n in redo:
            out[n] = ballot(n + 'r', *redo[n]) or out[n]
        twins += again_twins
    # the twins of other seats that have ended by now are written down too (without their seat's answer), not waited for
    _note_controls(twins + [k for k in list(C.CTL) if k not in twins and (C.Q / 'done' / (k + '.json')).exists()],
                   dict(out, **{n + 'r': out[n] for n in redo}))
    # RUN/reports/identical.json is a running record of the run, not the product of a stage: redo.py leaves it, so a
    # seat is written down once however often its stage is made again. A seat that is asked now (its pictures differ
    # after a redo) leaves the record.
    known = read_json(C.RUN / 'reports' / 'identical.json', {}) if (same or (C.RUN / 'reports' / 'identical.json').exists()) else {}
    known = known if isinstance(known, dict) else {}
    asked = [n[0] for n in names if n[0] in known]
    if same or asked:
        for n, a in same.items():
            if n not in known:
                records.event(C.RUN, 'identical', seat=n, mean=a['measure']['mean'], peak=a['measure']['peak'])
        write_json(C.RUN / 'reports' / 'identical.json', dict({k: v for k, v in known.items() if k not in asked}, **same))
    if same:
        log('pairs that are the same picture, not sent to a judge:', len(same), 'of', len(same) + len(names), 'seats')
    out.update(same)
    return out


def _note_controls(twins, out):
    """Write down what the control twins answered (RUN/reports/controls.jsonl). Report only: no caller sees them."""
    for k in twins:
        c = C.CTL.pop(k, None)
        if c is None:
            continue
        try:
            a = ballot(k, c['prompt'], c['pictures'], c['schema'], c['model'])
        except (QuestionChanged, OSError):
            a = None
        seat = out.get(c['seat'])
        line = dict(control=k, seat=c['seat'], model=c['model'], shows=c['shows'], t=time.time(),
                    answer={q: v for q, v in a.items() if v in ('L', 'R', 'tie')} if isinstance(a, dict) else None,
                    seat_answer={q: v for q, v in seat.items() if v in ('L', 'R', 'tie')} if isinstance(seat, dict) else None)
        try:
            (C.RUN / 'reports').mkdir(exist_ok=True)
            with open(C.RUN / 'reports' / 'controls.jsonl', 'a') as f:
                f.write(json.dumps(line) + '\n')
        except OSError:
            pass


RESEARCH = [
    ('facts', 'codex', 'FACTS.md',
     'the facts a careful viewer or an engineer would check. What the thing is; exact dimensions and proportions; '
     'materials, colours and markings; how it works and how it moves; the place, the date and the hour, the weather '
     'and the light at that hour; numbers with units. Prefer primary and official sources (the maker, the operator, '
     'space and aviation agencies, museums, standards, scientific papers) to retellings'),
    ('look', 'codex', 'LOOK.md',
     'what the real thing looks like, from photographs. Collect 15 to 30 reference photographs (the whole, the parts, '
     'the surfaces close up, the place around it, the light), look at each one, and write down what you see that a '
     'model builder would get wrong from memory: proportions, how parts join, where wear and dirt sit, colours as '
     'sRGB values read from the pictures, what is never tidy, what the background really contains'),
    ('cinema', 'claude', 'CINEMA.md',
     'how good films, documentaries and photographers have shown this subject or subjects like it. Which angles, '
     'lens lengths and camera heights make it read; which light and hour they chose; how shots are ordered and how '
     'long they last; what moves in the frame; what sound carries it. Describe ten to twenty specific shots worth '
     'learning from (the source, what is in the frame, why it works). These are for study: the film must not copy '
     'a shot, a design or a logo of another film, so say what belongs to the genre and what would be a copy'),
    ('meaning', 'claude', 'MEANING.md',
     'what gives the subject its meaning. The story around it; who made or used it and why; what was at stake; the '
     'moments and the small telling details that people who know it care about (a mark, a repair, a ritual, a '
     'number, an inscription); what an expert would smile at when seeing it done right. End with ten concrete '
     'details that would make the film richer and five common mistakes or cliches to avoid'),
]


def research(text, ref, minutes, fable=True, pool='hi', kit=None):
    """The reference pack of a film or a scene: four research sessions with access to the web, each with its own
    part, at the same time; what they leave is copied into the folder ref (one file each, pictures in ref/img)."""
    names = {}

    def start(nm, tag, model, fname, brief, mins):
        d = new_session(nm, fill((ROLES / 'RESEARCH.md').read_text(), SUBJECT=text, TAG=tag, FILE=fname, BRIEF=brief, REF_MIN=int(mins)),
                        'research ' + tag, pool=None if model == 'claude' else pool, warm=False, kit=kit)
        (d / 'work' / 'out' / 'img').mkdir(exist_ok=True)
        submit(nm, d, kind=model, ngpu=0, minutes=mins, web=True, topup=1)
        names[nm] = (tag, model, fname, d)
    for tag, model, fname, brief in RESEARCH:
        start('ref_' + tag, tag, 'codex' if (model == 'claude' and not fable) else model, fname, brief, minutes)
    recs = wait(list(names))
    import evidence
    again = {}
    for nm, (tag, model, fname, d) in list(names.items()):       # a part that left nothing gets one more session, of the other kind
        f = d / 'work' / 'out' / fname
        if not (evidence.admit(d) and f.is_file() and f.stat().st_size > 400):
            other = 'claude' if (model == 'codex' and fable) else 'codex'
            log('research part', tag, 'left no file (%s, rc %s): once more with %s' % (model, recs[nm].get('rc'), other))
            del names[nm]
            brief = [x[3] for x in RESEARCH if x[0] == tag][0]
            start('ref2_' + tag, tag, other, fname, brief, max(4, int(minutes * .6)))
            again['ref2_' + tag] = nm
    if again:
        recs.update(wait(list(again)))
    (ref / 'img').mkdir(parents=True, exist_ok=True)
    got, lines = {}, ['# Reference pack', '', 'Made by research sessions from the web. For looking at and building from; nothing here goes into the film.', '']
    for nm, (tag, model, fname, d) in names.items():
        out = d / 'work' / 'out'
        src = out / fname
        ok = bool(evidence.admit(d) and src.is_file() and src.stat().st_size > 400)
        if ok:
            shutil.copyfile(src, ref / fname)
        n = 0
        imgs = sorted((out / 'img').glob('*')) if ok else []
        for p in imgs:
            try:
                if p.name == 'INDEX.md':
                    shutil.copyfile(p, ref / 'img' / ('INDEX_%s.md' % tag))
                elif p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp') and 2000 < p.stat().st_size < 4e6 and n < 40:
                    shutil.copyfile(p, ref / 'img' / (p.name if p.name.startswith(tag + '_') else '%s_%s' % (tag, p.name)))
                    n += 1
            except OSError:
                pass
        got[tag] = dict(model=model, rc=recs[nm].get('rc'), file=ok, lines=len(src.read_text(errors='replace').split('\n')) if ok else 0, pictures=n)
        about = [x[3] for x in RESEARCH if x[0] == tag][0]
        lines.append('- `%s`: %s%s' % (fname, about.split('.')[0], '' if ok else ' (MISSING: this session left no file)'))
        if n:
            lines.append('  %d pictures `img/%s_*`, listed in `img/INDEX_%s.md`' % (n, tag, tag))
    (ref / 'README.md').write_text('\n'.join(lines) + '\n')
    log('research:', got)
    return got


def stage(name, fn):
    guard()
    p = C.RUN / 'stage' / (name + '.json')
    if p.exists():
        log('stage', name, 'already done')
        return read_json(p)
    t = time.time()
    first = C.RUN / 'stage' / ('.%s.start' % name)
    if first.exists():
        t = read_stamp(first)
        log('=== stage', name, 'continues (scheduler restarted)')
    else:
        write_json(first, t)
        log('=== stage', name, 'starts')
    C.ENDS[:] = [0, 0]
    records.event(C.RUN, 'stage', stage=name, what='start')
    try:
        res = fn() or {}
    except BaseException as exc:
        records.event(C.RUN, 'stage', stage=name, what='stopped', why=repr(exc), minutes=(time.time() - t) / 60)
        raise
    guard()
    res['_start'], res['_end'] = t, time.time()
    write_json(p, res)
    log('=== stage', name, 'done in %.1f min' % ((time.time() - t) / 60))
    records.event(C.RUN, 'stage', stage=name, what='end', minutes=(time.time() - t) / 60, tasks=C.ENDS[0], by_clock=C.ENDS[1],
                  why='clock' if C.ENDS[1] else 'all in')
    return res


def daily(tag, folder, pattern='*.png'):
    dst = C.RUN / 'dailies' / tag
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in sorted(Path(folder).glob(pattern)):
        shutil.copyfile(p, dst / p.name)
        n += 1
    return n


def votes_for(items):
    """items: list of (answer, flip); left is the second candidate when flip. Returns [first, second, ties]."""
    v = [0, 0, 0]
    for ans, flip in items:
        if ans == 'L':
            v[1 if flip else 0] += 1
        elif ans == 'R':
            v[0 if flip else 1] += 1
        elif ans == 'tie':
            v[2] += 1
    return v


def failed(run, e):
    """The end of an experiment driver whose stage raised e, called while e is handled: the traceback, the line in
    the log and RUN/failed.flag. Returns the exit code."""
    import traceback
    traceback.print_exc()
    log('FAILED:', repr(e))
    (run / 'failed.flag').write_text(repr(e))
    return 1


def finish(rc, what='run', before_stop=None):
    guard()
    hf, h0 = home_free_gb(), read_json(C.RUN / 'home_start')
    if hf is not None and h0 is not None:
        log('home free space: %.2f GB at the start, %.2f GB now (change %+.0f MB)' % (h0, hf, (hf - h0) * 1000))
        write_json(C.RUN / 'home.json', dict(start_gb=h0, end_gb=hf, change_mb=(hf - h0) * 1000))
    if before_stop is not None:           # a reader may take stop.flag as the last write of this run
        result = before_stop()
        if rc == 0 and result:
            (C.RUN / 'failed.flag').write_text('could not publish the delivery record')
            return result
    if rc == 0:
        (C.RUN / 'stop.flag').write_text(str(time.time()))
    return rc
