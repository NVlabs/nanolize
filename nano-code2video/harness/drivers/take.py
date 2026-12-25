# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""take.py: one long unbroken shot, the scheduler's side. The kit's side is kit/reel.py, which this file loads, so
that the lock in the sandbox and the checks out here go by the same plan.

A shot of five seconds is known from three stills and a strip of four moments, and its farm is priced from its
middle frame. A shot of thirty or forty seconds is not: a crane that lifts a load across a yard, a pendulum that
is followed until it rests, a pianist's hands through a whole phrase. So a shot of `take_from` frames or more
(config, 240: ten seconds) is a "long take", and for such a shot only:

  the lock      proves it at five to nine places along its length (kit/reel.grid) instead of three, times the first,
                the middle and the last frame as the farm renders them, and renders the reel: every k-th frame small,
                with the shot's motion blur, as frames, as a film and as sheets. lock() adds the reel to the
                lock's command and `reel_min` minutes (config, 12) to its clock; the reel takes what the check left
                of that clock and plans from its own test frames. It chooses k (4 where its time allows);
                `reel_every` (config, 0) names the k it begins with, 1 for every frame. The check also steps
                through every frame once without a render (kit/reel.walk) and names pops and freezes.
  the clocks    a lock that ends on a machine clock says which and how many minutes it needs (kit/reel.py) and
                leaves that as a receipt, which the node puts into the record of the lock's end (failure.py). The
                scene waits with that sentence and with clocks the config accepts (clock_refusal, fit), and
                `python3 drivers/take.py RUN --locks` (relock) puts such locks aside so that the next start repeats them
                alone, with the clocks the config has then.
                session_clocks() refuses at the start a clock that no node of the pool lasts for.
  the evidence  admit() is the part of evidence.lock for such a shot: the plan, the three timings, and the reel whole
                and unchanged (every file by its SHA-256 from check/reel.json). No reel, no lock.
  the judges    see the sheet of the reel where they saw the strip (the checklist, the motion judges, the judges of a
                fix), and the pair judges get the middle still with the sheet under it. view_key(), view_text() and
                template() say which picture and which words.
  the price     price(): the mean of the three timed frames, scaled by the finish's middle frame where a finish won,
                plus the first render of each farm worker spread over the shot's frames.
  the people    the chosen version's reel goes to RUN/dailies/reel_<shot>.mp4 (daily), and with `farm_hold` (config,
                off) the scene stops once before the farm until somebody has watched it and says go (hold).
  the texts     cut() keeps the parts of a role text marked TAKE for a long take and those marked SHORT otherwise.

Whether a shot is a long take is decided once, at the hand-over: keys() writes `"take": {"from": N}` into
contracts.json when a shot of the contract is one. A contract without it has none, whatever its lengths, and every
function here does nothing for it: a scene without a long take runs exactly as it did before this file existed.

A shot has 999 frames at most: the farm names a picture (shot number) * 1000 + frame, in seventeen places. limit()
refuses a contract that asks for more by the shot's name, before anything is clamped.

Not here: nothing of this is special in a run that continues a delivered scene (config adopt) or under the film
driver. A long shot is locked with its reel there as everywhere, because the lock is shared; `farm_hold` is refused
for those runs at the start (check_cfg), since the ways on from its stop were not made for them.
"""
import math
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import failure
import farmprice
import gate
import lib
import looked
import runnames

HERE = Path(__file__).resolve().parent.parent
HOLD = 'farm_hold.json'    # RUN/farm_hold.json: what the go-ahead before the farm was asked for, and when it was given


reel = failure.kit('reel')                          # the kit is not on the scheduler's path: loaded by its path
LIMIT = reel.LIMIT
VIEW = {'take': 'reel/sheet.jpg', 'takemid': 'reel/pair.jpg'}       # the views of a long take, as files under its lock's check/
TEMPLATES = {'MOTION.md': 'TAKE.md', 'FIXJ.md': 'TAKEFIX.md', 'CHECK.md': 'TAKECHECK.md'}
_SAID = set()


def good(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


# ---------------------------------------------------------------- the config and the contract
def check_cfg(cfg, free):
    """A wrong value stops the scene at its start, not after the lead's session."""
    n, m, h, k = cfg['take_from'], cfg['reel_min'], cfg['farm_hold'], cfg['reel_every']
    if type(n) is not int or n < reel.MIN_FROM:
        raise ValueError('config: "take_from" is a whole number of frames, %d at least; got %r' % (reel.MIN_FROM, n))
    if not good(m) or not reel.REEL_MIN[0] <= m <= reel.REEL_MIN[1]:
        raise ValueError('config: "reel_min" is a number of minutes from %d to %d; got %r' % (reel.REEL_MIN + (m,)))
    if type(k) is not int or not 0 <= k <= 24:
        raise ValueError('config: "reel_every" is 0 (the reel chooses) or the k of "every k-th frame" it begins with, 1 to 24; got %r' % (k,))
    if type(h) is not bool:
        raise ValueError('config: "farm_hold" is true or false; got %r' % (h,))
    for key in ('frames_min', 'frames_max') if free else ('frames',):
        if int(cfg.get(key, 0)) > LIMIT:
            raise ValueError('config: "%s" is %s: a shot can have %d frames at most (the farm names a frame by three digits within its '
                             'shot). Ask for more shots instead of a longer one.' % (key, cfg[key], LIMIT))
    if h and (cfg.get('adopt') or cfg.get('shared')):
        raise ValueError('config: "farm_hold" is not there for a run that continues a delivered scene (adopt) nor for a scene of a '
                         'film (shared): take it out, and watch RUN/dailies/reel_<shot>.mp4 while the farm runs')


NODE_MIN = 240             # the longest node a session can run on (supply.py KINDS: four hours), and
NODE_SPARE = 6             # ... the minutes a session must end before its node does (its grace, the node's start)
VARIANT_MORE = 15          # minutes a variant of a setting adds to the lock it builds again (variant.MORE_MIN)


def session_clocks(cfg, long):
    """A run that can hold a long take is often given longer session clocks (time_scale). A clock that no node of the
    pool lasts for is never started on time: refused at the scene's start, by the keys that make it."""
    if not long:
        return
    if good(cfg.get('lock_min')) and good(cfg.get('reel_min')):
        # the clock a lock can really get (lock_clock: every still the reel may add, at the largest budget), and what a
        # variant of a setting adds when it builds the lock again
        b = cfg.get('budget')
        b = max([v for v in b.values() if good(v)] or [0.0]) if isinstance(b, dict) else 0.0
        again = VARIANT_MORE if any('--set' in str(v) for v in (cfg.get('variants') or [])) else 0
        most = lock_clock(cfg, reel.MORE, b) + again
        if most > NODE_MIN - NODE_SPARE and most == cfg['lock_min'] + cfg['reel_min'] + 1:
            raise ValueError('config: "lock_min" (%g) plus "reel_min" (%g) is the clock of a long take\'s lock, and no node of the pool lasts '
                             'longer than %d minutes: together they are %d at most.' % (cfg['lock_min'], cfg['reel_min'], NODE_MIN, NODE_MIN - NODE_SPARE - 1))
        if most > NODE_MIN - NODE_SPARE:
            raise ValueError('config: the lock of a long take can take %d minutes: its check (the larger of "lock_min" (%g) and %d stills at '
                             'the largest "budget", %g seconds a frame), then "reel_min" (%g) and one more%s. No node of the pool lasts longer '
                             'than %d minutes: together they are %d at most.'
                             % (math.ceil(most), cfg['lock_min'], 6 + reel.MORE, b, cfg['reel_min'],
                                ', and %d for a variant of a setting, which builds the lock again' % again if again else '', NODE_MIN, NODE_MIN - NODE_SPARE - 1))
    keys = ('solo_min',) if cfg.get('mode') == 'solo' else ('lead_min', 'build_min', 'integ_min', 'shot_min', 'fix_min')
    for k in keys:
        if good(cfg.get(k)) and cfg[k] > NODE_MIN - NODE_SPARE:
            raise ValueError('config: "%s" is %g minutes%s: no node of the pool lasts longer than %d minutes, and a session ends %d '
                             'minutes before its node at the latest. Lower "time_scale" or "%s" so that this clock is %d minutes or less.'
                             % (k, cfg[k], ' after "time_scale" %g' % float(cfg['time_scale']) if float(cfg.get('time_scale') or 1) != 1 else '',
                                NODE_MIN, NODE_SPARE, k, NODE_MIN - NODE_SPARE))


def long_run(cfg, free, fmax, ftotal):
    """Can a shot of this run be a long take? From the config alone: this is asked before there is a contract."""
    possible = int(fmax)
    if free:
        least = max(1, min(int(cfg.get('min_shots', 1)), int(cfg.get('max_shots', 1))))
        floor = int(cfg['frames_min'])
        possible = max(floor, min(possible, int(ftotal) - (least - 1) * floor))
    return possible >= cfg['take_from']


class Said(str):
    """What a hand-over was refused for, in a sentence that names the shot (see limit)."""


class TooLong(ValueError):
    pass


def limit(sid, frames):
    """A contract that asks for a shot over 999 frames is refused by the shot's name, before any length is clamped:
    cut down in silence, the shot would be another shot than the one that was planned."""
    try:
        n = int(frames)
    except (TypeError, ValueError):
        return
    if n > LIMIT:
        raise TooLong('shot %s asks for %d frames: a shot can have %d frames at most (the farm names a frame by three digits '
                      'within its shot). Make it two shots, or shorter' % (sid, n, LIMIT))


def said(hand_over, *a, **kw):
    """hand_over(...), with a shot that is too long given back as the sentence of the refusal instead of raised."""
    try:
        return hand_over(*a, **kw)
    except TooLong as e:
        return Said(e)


def refuse(missing, refused):
    """After the last try: a hand-over that failed on a shot over 999 frames stops the scene with that sentence
    (it waits, it has not failed); any other failure is left to the caller."""
    if isinstance(missing, Said):
        e = refused(str(missing), ['no session of this run can go on from here: start a new run whose scene text and config ask for '
                                   'shots of %d frames at most (more shots, or shorter ones)' % LIMIT])
        e.only = True
        raise e


def keys(con, cfg):
    """What the hand-over adds to contracts.json for the kit: the threshold, only where a shot of the contract is a
    long take. Without it every reader treats every shot as it always did."""
    n = cfg.get('take_from', reel.TAKE_FROM)
    return {'take': {'from': n}} if any(int(s['frames']) >= n for s in con['shots']) else {}


def resize(con, cfg):
    """An adopted set or a revision has its own lengths and threshold."""
    con.pop('take', None)
    con.update(keys(con, cfg))


def events(raw, shots, cfg):
    """A long take keeps its list of moments (`events`: [{frame, what}]) also in a run whose pilots are off: the
    shot's author plans from it. raw: the kept shots as the lead wrote them, in the order of `shots`."""
    import pilots
    for r, s in zip(raw, shots):
        if s['frames'] >= cfg['take_from'] and 'events' not in s and isinstance(r.get('events'), list):
            s['events'] = pilots._events(r['events'], s['frames'], 'shot %s' % s['id'], [])


def contract(hand=None):
    """The contract the scheduler handed over. Trusted: no task writes there."""
    hand = Path(hand) if hand else (lib.C.RUN / 'hand' if lib.C.RUN else None)
    return (lib.read_json(hand / 'contracts.json', {}) or {}) if hand else {}


def is_take(n, hand=None):
    return reel.plan(n, contract(hand)) is not None


# ---------------------------------------------------------------- the lock and its evidence
def reel_options(sid, cfg):
    """What a task asks of the reel: the shot, its task's clock (--task: what is left of it, see kit/reel.clock) and
    the stride it begins with. No minutes: a machine clock is no part of a question."""
    return '--shot %s --task%s' % (sid, ' --every %d' % cfg['reel_every'] if cfg.get('reel_every') else '')


def reel_command(sid, cfg):
    """The exact tail of a long take's command. A variant nobody votes on can leave this part out."""
    return (' && blender -b --disable-autoexec out/scene_%s.blend -t 8 --python-exit-code 1 -P ~/kit/reel.py -- %s '
            '>> out/build.log 2>&1' % (sid.lower(), reel_options(sid, cfg)))


def lock(cmd, minutes, sid, n, budget, cfg, hand):
    """The lock of a long take: the same command and then the reel on the saved file, and the time for three timed
    frames, up to six more stills and the reel. Any other shot: (cmd, minutes) as they are."""
    p = plan(n, sid, hand, cfg)
    if not p:
        return cmd, minutes
    # No minutes in the command (--task): the reel takes what the check left of the task's clock (kit/reel.clock). A machine
    # clock is no part of the question, so a lock can be repeated with a raised lock_min or reel_min (relock below).
    return cmd + reel_command(sid, cfg), lock_clock(cfg, len(p['more']), budget)


def lock_clock(cfg, stills, budget):
    """Minutes of a long take's lock: its check (three timed frames, six more stills and `stills` inside the windows
    of the shot's targets, each up to `budget` seconds), then the reel. session_clocks() holds the longest of these
    against the longest node."""
    return max(float(cfg['lock_min']), ((6 + stills) * budget + 480) / 60.0) + float(cfg['reel_min']) + 1


def plan(n, sid=None, hand=None, cfg=None):
    """evidence.lock: the plan of a long take of n frames, or None for any other shot. With the shot's id the plan
    has the full-size stills inside the windows of the shot's targets (reel.more)."""
    con = contract(hand)
    if cfg is None and lib.C.RUN:
        cfg = lib.read_json(Path(lib.C.RUN) / 'config.json', {}) or {}
    if cfg and cfg.get('adopt'):
        # The hand may describe either side of the revision. Evaluate the threshold at this
        # version's own length even when no shot reached it in the earlier delivery.
        con['take'] = {'from': cfg.get('take_from', reel.TAKE_FROM)}
    return reel.plan(n, con, sid)


def stills(p):
    return reel.stills(p)


def files(p):
    """What a long take's lock has in check/ beyond the usual: the reel's manifest, its film and the folder of its
    frames and sheets. The manifest is the proof (it lists the SHA-256 of every other file, see admit)."""
    return {'reel.json', 'reel.mp4', 'reel'} if p else set()


def strip_size(p, w, h):
    return reel.strip_size(p, w, h)


def admit_stills(ck, chk, p):
    """The whole take even for a variant that delivers a few frames. Check the contract, camera grid,
    target windows and three timings before the movie is considered."""
    import evidence
    need = evidence.require
    need(reel.start(evidence.read(ck.parent / 'contracts.json')) == p['start'], 'locked with another long-take threshold than the hand-over')
    need(chk['rules'].get('frames_ok') is True, 'a long take whose file was authored for another frame range')
    t = chk.get('take')
    need(isinstance(t, dict) and t.get('frames') == p['n'] and t.get('grid') == p['grid'], 'the lock has no plan of the long take')
    need((t.get('more') or []) == p['more'] and (t.get('left') or []) == p['left'], 'the lock has other stills for the targets than the hand-over asks for')
    timed = t.get('timed')
    need(isinstance(timed, list) and [x.get('frame') for x in timed] == p['timed']
         and all(x.get('by') in ('frame', 'still') and good(x.get('seconds')) for x in timed), 'a long take needs three timed frames')
    need(good(t.get('mean_s')) and abs(t['mean_s'] - sum(x['seconds'] for x in timed) / len(timed)) < 0.02, 'the mean of the timed frames')
    need([e.get('frame') for e in chk.get('camera_path') or []] == p['grid'], 'the camera was not checked along the take')


def admit(ck, chk, p, w, h):
    """A lock seen by the judges always needs the complete reel as well as the stills."""
    if not p:
        return
    admit_stills(ck, chk, p)
    now = (chk.get('shutter') or {}).get('now')
    expected = (now['shutter'] if now['on'] else 0) if now else None
    admit_movie(ck, chk['shot'], p['n'], w, h, True, expected)


def admit_movie(ck, sid, n, w, h, pair, shutter=None):
    """Validate one movie against the scheduled shot. Only locks have the pair sheet."""
    import evidence
    need = evidence.require
    m = evidence.read(ck / 'reel.json')
    bad = reel.problems(m, n, w, h, pair)
    need(not bad, 'reel: ' + '; '.join(bad))
    need(m.get('shot') == sid, 'reel: wrong shot')
    film = m['film']
    need(m.get('fps') == film.get('fps') == 24 and film.get('seconds') == round(n / 24, 3), 'reel: wrong playback')
    if shutter is not None:
        # The lock rounds to six places and the movie rounds to four.
        need(abs(m['shutter'] - shutter) <= 0.00005051, 'reel: wrong shutter')
    folder = ck / 'reel'
    need(folder.is_dir() and not folder.is_symlink(), 'no reel folder')
    need(sorted('reel/' + q.name for q in folder.iterdir()) == sorted(k for k in m['sha256'] if k != 'reel.mp4'),
         'unexpected or missing files in ' + str(folder))
    for name, d in m['sha256'].items():
        q = ck / name
        need(q.is_file() and not q.is_symlink() and evidence.digest(q) == d, 'changed reel file ' + name)
    for f in (m['frames'][0], m['frames'][-1]):
        evidence.picture(folder / ('f%04d.jpg' % f), tuple(m['size']))
    for name, s in m['sheets'].items():
        evidence.picture(folder / name, tuple(s['size']))
    return m['sha256']['reel.mp4']


def ran_out(run, name, task=None):
    """Why the lock of this version (or another task that renders a reel, by its name) ended on a machine clock and
    not on the work, in a sentence; None when it did not (it was not run, it has its reel, or it failed on what it
    checked). A failed task publishes nothing, so what it left is read in the folder of its attempt (failure.out).
    The record of its end says what stopped it (failure.py: the receipt of the step, or the node's own for a command
    that `timeout` ended); only a record from before that receipt is read by the last lines of its log."""
    run, task = Path(run), task or 'lock_' + name
    done = lib.read_json(run / 'q' / 'done' / (task + '.json'), None)
    out = failure.out(run / 's' / task, done)
    if not isinstance(done, dict) or (out / 'check' / 'reel.json').is_file():
        return None
    if 'failed_in' in done:
        got = failure.of(done)
        if not got or got['limit'] != 'clock':
            return None                                 # it stopped on the work: no text in a log makes that a clock
        if got['step'] != 'task':
            return got['said'] or 'its %s did not fit the clock of its task' % got['step']
    else:
        try:
            said = [l.strip() for l in (out / 'build.log').read_text(errors='replace')[-8000:].splitlines()
                    if l.startswith(('REEL ERROR: the reel does not fit', 'REEL ERROR: the time of the reel is over', 'LOCK CLOCK:'))]
        except OSError:
            said = []
        if said:
            return said[-1][:600]
    if done.get('rc') in failure.CLOCK_RCS:             # `timeout` ended the command at the task's hard limit
        t = lib.read_json(run / 'tasks' / (task + '.json'), {}) or {}
        return 'its task was stopped at the end of its clock of %g minutes, %s' % (
            float(t.get('minutes') or 0), 'inside its reel' if (out / 'check' / 'check.json').is_file() else 'before its check had ended')
    return None


def clock_refusal(sid, candidates, cfg, refused, here, run):
    """A long take whose lock ended on a machine clock: the scene waits with a sentence that names the clock and the
    way to repeat the lock alone. Asking for fewer authors would not help, and nobody is asked again."""
    late = [(c['name'], ran_out(run, c['name'])) for c in candidates
            if not c.get('valid') and reel.plan(int(c.get('frames') or 0), contract(Path(run) / 'hand'), sid)]
    late = [(n, why) for n, why in late if why]
    if late:
        clock_stop(sid, late, cfg, refused, here, run)


def short(run, task):
    """(minutes the clock of a task was too short by, minutes its clock was), from the receipt of the step that
    stopped (what it needed against what it had); (None, ...) where the record has no such numbers."""
    run = Path(run)
    got = failure.of(lib.read_json(run / 'q' / 'done' / (task + '.json'), None))
    had = float((lib.read_json(run / 'tasks' / (task + '.json'), {}) or {}).get('minutes') or 0)
    if got and got['limit'] == 'clock' and got['unit'] == 'minutes' and good(got['measured']) and type(got['allowed']) is float:
        return max(0.0, got['measured'] - got['allowed']), had
    return None, had


def fit(cfg, more, had, lock=True):
    """The `reel_min` and `lock_min` that give a task `more` minutes beyond the clock of `had` minutes it ran on,
    or None when the config accepts no such pair. `reel_min` is raised first, as far as check_cfg() lets it go; the
    reel takes what the check leaves, so for a lock the rest goes to `lock_min` (a finish's reel has `reel_min`
    alone). The pair is then put to session_clocks(), which refuses at a start what no node lasts for: an advice is
    never a value that the next start refuses."""
    was = float(cfg['reel_min'])
    r = min(float(reel.REEL_MIN[1]), math.ceil(was + more))
    rest = was + more - r                               # what `reel_min` cannot take
    if rest > 0 and not lock:
        return None
    check = max(float(cfg['lock_min']), had - was - 1)   # the part of its clock the lock's check had (lock_clock)
    trial = dict(cfg, reel_min=r, lock_min=float(math.ceil(check + rest)) if rest > 0 else cfg['lock_min'])
    try:
        session_clocks(trial, True)
    except ValueError:
        return None
    return trial['reel_min'], trial['lock_min']


def clock_stop(sid, late, cfg, refused, here, run):
    """late: [(version or task, the sentence of ran_out)]. The way on names clocks the config accepts (fit); where
    none exists it says that the plan does not fit and what would make it fit, and the general ways on follow."""
    rows = [short(run, n if n.startswith('reel_look_') else 'lock_' + n) for n, _ in late]
    lock = not all(n.startswith('reel_look_') for n, _ in late)
    known = [m for m, _ in rows if m is not None]
    more = max(known) if known else None
    again = ('then python3 %s %s --locks (it puts the ended locks aside; no author is asked again), then python3 %s %s --resume'
             % (c2vtree.find('take.py'), run, Path(here) / 'gate.py', run))
    only, pair = True, None
    if more is None:                                    # no numbers (a task ended by `timeout`, a record from before the receipt)
        ways = ['to repeat the lock with more time: raise "reel_min" (%d at most) or "lock_min" in %s, %s'
                % (reel.REEL_MIN[1], Path(run) / 'config.json', again)]
    else:
        more = math.ceil(more) + 1                      # a minute over what the step measured
        pair = fit(cfg, more, max(h for _, h in rows), lock)
        if pair:
            ways = ['to repeat the lock with the %d more minutes it needs: set "reel_min" to %g%s in %s (values the start of a run '
                    'accepts), %s' % (more, pair[0], ' and "lock_min" to %g' % pair[1] if pair[1] != cfg['lock_min'] else '',
                                      Path(run) / 'config.json', again)]
        else:
            only = False                                # the general ways on follow (sched.ways_on): the work must change
            ways = ['the plan does not fit: the lock needs %d more minutes, and no "reel_min" (%d at most) and "lock_min" that the '
                    'start of a run accepts give it that (a clock must end inside the %d minutes a node of the pool lasts, and the '
                    'reel of a finish has "reel_min" alone). Repeating the lock alone ends the same way. What '
                    'makes it fit is a picture that costs less (the lock\'s log says what one costs before its first sample: '
                    'what the scene works out anew on every frame) or a shorter shot'
                    % (more, reel.REEL_MIN[1], NODE_MIN)]
    kind = type('LockClock', (refused,), dict(only=only))
    raise kind('shot %s is a long take whose lock did not end inside its machine clock (the authors are not at fault): %s. The '
               'lock\'s clock is "lock_min" (%g; the check) plus "reel_min" (%g; the reel takes what the check leaves); the reel of '
               'a finish has "reel_min" and one minute' % (
                   sid, '; '.join('%s: %s' % x for x in late), float(cfg['lock_min']), float(cfg['reel_min'])), ways)


def relock(run, dry=False):
    """python3 drivers/take.py RUN --locks: put aside every lock of this run that ended on a machine clock (its journal entry,
    its result and its folder go to RUN/relock-<time>/), so that the next start of the scheduler runs these locks
    again with the clocks the config has by then. Authors, judges and every other task stay as they are."""
    import idle
    import records
    run = Path(run).resolve()
    if not (run / 'stage').is_dir() or not (run / 'q').is_dir():
        sys.exit('%s is not a run folder' % run)
    lib.release.verify(run)
    hb = lib.read_json(run / 'lease' / 'hb', {}) or {}
    ended = idle.ended(run)
    if not ended and time.time() - float(hb.get('t') or 0) < 60:
        sys.exit('the scheduler of this run is alive: stop the run first, or wait until the scene waits')
    tasks = [p.stem for p in sorted((run / 'tasks').glob('lock_*.json')) + sorted((run / 'tasks').glob('reel_look_*.json'))
             if ran_out(run, None, p.stem)]             # locks, and the reels of finishes (finish_reels)
    names = [t[5:] if t.startswith('lock_') else t for t in tasks]
    dst = run / ('relock-' + time.strftime('%m%d-%H%M%S'))
    for t in tasks:
        print('%s: %s' % (t, ran_out(run, None, t)))
    print('%s: %d locks that ended on a machine clock%s' % (run.name, len(names), ' (dry run)' if dry else ', put aside in ' + dst.name if names else ''))
    if dry or not names:
        return names
    for t in tasks:
        for src, sub in ((run / 'tasks' / (t + '.json'), 'tasks'), (run / 'q' / 'done' / (t + '.json'), 'done'), (run / 's' / t, 's')):
            if src.exists():
                (dst / sub).mkdir(parents=True, exist_ok=True)
                os.rename(src, dst / sub / src.name)
    records.manual(run, 'relock: %d locks that ended on a machine clock were put aside in %s: %s' % (len(names), dst.name, ', '.join(names)))
    print('    now: python3 %s %s --resume' % (Path(__file__).resolve().parent.parent / 'gate.py', run))
    return names


def note(e, out):
    """The admitted reel in short, on the record of its lock: what the judges' texts are written from."""
    if e.get('valid') and isinstance((e.get('check') or {}).get('take'), dict):
        e['reel'] = summary(out)
        w = e['check']['take'].get('walk') or {}        # the walk through every frame (kit/reel.walk): where to look between the reel's pictures
        if w.get('found'):
            e['walk'] = w['found']
            lib.log('the lock of %s walked %s of %s frames and names %d places to look at: %s' % (
                e['name'], w.get('frames'), w.get('of'), len(w['found']) + int(w.get('more') or 0),
                '; '.join('frame %s %s %s' % (r.get('frame'), r.get('thing'), r.get('what')) for r in w['found'][:8])))
        c = looked.walk(w, e.get('frames'))           # a walk that came to its end leaves the record as it was
        if c and not looked.complete(c):
            e['walk_cover'] = c                         # "no place named" says nothing about the frames it did not reach
            lib.log('the lock of %s walked %d of %d frames (%s): frames %d to %d were not looked at, and that no place is named in them '
                    'says nothing about them' % (e['name'], c['looked'], c['of'], c.get('why'), c['looked'] + 1, c['of']))


def summary(out):
    m = lib.read_json(Path(out) / 'check' / 'reel.json', {}) or {}
    return dict(every=m['every'], frames=len(m['frames']), size=m['size'], samples=m['samples'], shutter=m['shutter'],
                sheet=m['sheets']['sheet.jpg'], pair=m['sheets']['pair.jpg'])


# ---------------------------------------------------------------- what the judges see
def view_key(tag, key, first, second):
    """The view a judge gets in place of `key` when both versions are long takes: the sheet of the reel in place of
    the strip, and for the pair judges (tag pj...) the middle still with that sheet under it."""
    if not (first.get('reel') and second.get('reel')):
        return key
    if key == 'strip':
        return 'take'
    return 'takemid' if key == 'f2' and tag.startswith('pj') else key


def template(name, key):
    """The judge text for a view of a long take (the usual texts speak of a strip of four frames)."""
    return TEMPLATES.get(name, name) if key in VIEW else name


def pic_name(key, name):
    return 'sheet.jpg' if key in VIEW else name


def more_keys(first, second):
    """The judges of a fix also compare the reels of two long takes: a fix can mend a still and break second 25."""
    return ['strip'] if first.get('reel') and second.get('reel') else []


def _length(n):
    return '%d frames at 24 fps (%g seconds)' % (n, round(n / 24.0, 2))


def _side(e, which):
    r = e['reel']
    s = r[which]
    return 'frames %s of %d (%s was rendered, at %d samples, %s)' % (
        ', '.join(map(str, s['frames'])), e['frames'], reel.nth(r['every']), r['samples'],
        'with the motion blur of the film' if r['shutter'] else 'without motion blur, like the film')


def view_text(key, left, right, rx, ry):
    """What a judge is told about the pictures of two long takes. Every number is from the admitted reel.json of
    its side. A sheet samples the shot, and the text says so: nobody is told that motion is smooth."""
    nl, nr = int(left['frames']), int(right['frames'])
    runs = 'The shot runs for %s.' % _length(nl) if nl == nr else 'LEFT runs for %s, RIGHT for %s.' % (_length(nl), _length(nr))
    which = 'sheet' if key == 'take' else 'pair'
    a, b = _side(left, which), _side(right, which)
    shown = 'Both show ' + a if a == b else 'LEFT shows %s; RIGHT shows %s' % (a, b)
    tile = left['reel'][which]['tile']
    sample = ('The small pictures sample the shot. They cannot show whether the motion between two of them is smooth. '
              'Picture sizes here are before any reduction to fit this message.')
    if key == 'take' and left is right:                 # one version, one sheet (the checklist)
        return ('%s The sheet shows small frames taken along its whole length, in rows from left to right, top row first; the number in the '
                'corner of each is its frame, and each is %d x %d pixels: %s. %s' % (runs, tile[0], tile[1], a, sample))
    if key == 'take':
        return ('%s Each picture is a sheet of small frames taken along the whole length of one version, in rows from left to right, top row '
                'first; the number in the corner of each is its frame, and each is %d x %d pixels. %s. %s' % (runs, tile[0], tile[1], shown, sample))
    mid = lambda e: (1 + int(e['frames'])) // 2
    sharp = lambda e: (((e.get('check') or {}).get('shutter') or {}).get('proofs')) == 'off'
    blur = (' The large frame is rendered without motion blur; the film will have it.' if sharp(left) and sharp(right) else
            ' The large frame of %s is rendered without motion blur; in the film it will have it.' % ('LEFT' if sharp(left) else 'RIGHT')
            if sharp(left) or sharp(right) else '')
    top = left['reel']['pair']['top']
    return ('%s Each picture has two parts. On top is the middle frame of the version (%s), rendered at %d x %d and saved %d pixels wide.%s '
            'Under it are small frames of the same version along its whole length, in rows from left to right, with the frame number '
            'in the corner of each: %s. %s Answer more_things and finer_detail from the large frame alone. For better_frame judge the '
            'large frame first; where the two are close, let the small frames decide: the version that keeps its subject in view and '
            'brings something new all the way to the end is the better one, and a dark, empty or unchanging stretch counts against a version.'
            % (runs, 'frame %d' % mid(left) if nl == nr else 'LEFT frame %d, RIGHT frame %d' % (mid(left), mid(right)), rx, ry, top[0], blur, shown, sample))


def proof_files(d):
    """What a fix session of a long take gets beside the usual proofs: the sheets of the reel that was reviewed."""
    folder = Path(d) / 'check' / 'reel'
    if not (Path(d) / 'check' / 'reel.json').is_file():
        return []
    return [(p, 'proof/reel_' + p.name) for p in sorted(folder.glob('*.jpg')) if p.name == 'sheet.jpg' or p.name.startswith('part')]


# ---------------------------------------------------------------- the texts
def cut(text, long):
    """Keep what a role text marks for a long take (<!--TAKE-->) or for any other shot (<!--SHORT-->)."""
    return lib.cut(lib.cut(text, 'TAKE', keep=long), 'SHORT', keep=not long)


def words(cfg, n=None):
    """The names a text for a long take is filled with; n: the length of the shot the text is about."""
    kw = dict(TAKE_FROM=cfg['take_from'], TAKE_FROM_S='%g' % round(cfg['take_from'] / 24.0, 1), REEL_MIN='%g' % cfg['reel_min'], LIMIT=LIMIT)
    lo, hi = int(cfg['min_shots']), int(cfg['max_shots'])
    kw['TAKE_SHOTS'] = ('one shot, `S1`' if lo == hi == 1 else
                        '%s shots, `S1`, `S2`, ... in film order' % (lo if lo == hi else '%d to %d' % (lo, hi)))
    kw['TAKE_ONE'] = (' This scene is one shot, `S1`: where an example on this page says `S2`, `S3` or `shot_s2.py`, read `S1` and '
                      '`shot_s1.py`.' if hi == 1 else '')
    if n:
        g = reel.grid(n)
        kw.update(TAKE_N=n, TAKE_S='%g' % round(n / 24.0, 1), TAKE_PLACES=len(g), TAKE_GRID=', '.join(map(str, g)))
    return kw


def solo_role(name, long):
    """The text of a solo session whose shot list can hold a long take: SOLO.md speaks of three shots of 120 frames
    throughout, and stays as it is for every other run."""
    return 'TAKESOLO.md' if long and name == 'SOLO.md' else name


def nshots(cfg, long, usual):
    return 'one long shot' if long and int(cfg['max_shots']) == 1 else usual


# ---------------------------------------------------------------- the price of the farm
FARM_GPUS = 64             # the most GPUs the supply gives a farm when nothing else is said (supply.py --farm-gpus)


def _timing(f):
    t = (lib.read_json(Path(f['dir']) / 'check' / 'check.json', {}) or {}).get('take') if f.get('dir') else None
    return t if isinstance(t, dict) and good(t.get('mean_s')) else None


def price(sid, f):
    """Seconds a frame of a long take costs on the farm, or None for any other shot: the mean of the first, the
    middle and the last frame as the lock timed them, each as the farm renders it. Where a finish won, its file was
    timed at the middle frame only: the mean is scaled by what the finish made of that frame. Said once in the log."""
    t = _timing(f)
    if not t:
        return None
    secs, how = float(t['mean_s']), 'the mean of %d frames timed at the lock (%s s)' % (
        len(t['timed']), ', '.join('%g' % x['seconds'] for x in t['timed']))
    if f.get('look') and f.get('blend'):
        fin = (lib.read_json(str(f['blend']) + '.json', {}) or {}).get('mid_frame_s')
        mid = [x['seconds'] for x in t['timed'] if x['frame'] == (1 + int(t['frames'])) // 2]
        if good(fin) and mid and good(mid[0]):
            secs, how = secs * fin / mid[0], how + ', times %.2f: the middle frame of the finish %s cost %g s, at the lock %g s' % (
                fin / mid[0], f['look'], fin, mid[0])
    # Every farm worker that takes a chunk of this shot renders its first frame cold (it builds the scene once): the
    # lock measured that render. Spread over the shot's frames it is part of what a frame costs. The workers: as
    # many as the supply gives a farm at most, and no more than the shot has chunks.
    first = ((lib.read_json(Path(f['dir']) / 'check' / 'check.json', {}) or {}).get('timing') or {}).get('first_render_s')
    n = int(t['frames'])
    if good(first) and n > 0:
        per = farmprice.chunk_frames(secs)                        # the frames of one chunk, as sched.farm_layout cuts the farm
        workers = min(FARM_GPUS, -(-n // per))                    # no more workers than chunks
        share = float(first) * workers / n
        secs, how = secs + share, how + ', plus %.2f s a frame for the first render (%g s) of each of up to %d farm workers' % (
            share, first, workers)
    if (sid, how) not in _SAID:
        _SAID.add((sid, how))
        lib.log('farm price of the long take %s: %.2f s a frame, %s' % (sid, secs, how))
    return secs


def expect(sid, f, est):
    """The seconds a frame of the farm's plan expects: for a long take its price, else `est`."""
    return price(sid, f) or est


# ---------------------------------------------------------------- the reel for people, and the go-ahead before the farm
def finish_reels(shots, fx, cfg, task, wait, refused):
    """Only an elected finish of a long shot needs a new movie. Submit before committing stage 5b."""
    pending = {}
    for s in shots:
        sid = s['id']
        f = fx['shots'][sid]
        if f.get('look') and not f.get('adopted') and plan(s['frames'], sid, cfg=cfg):
            b = Path(f['blend'])
            cmd = ('cd ~/work && mkdir -p out && blender -b --disable-autoexec src/%s -t 8 --python-exit-code 1 '
                   '-P ~/kit/reel.py -- %s --out out > out/build.log 2>&1' % (b.name, reel_options(sid, cfg)))
            pending[sid] = task('reel_look_' + sid, [], cmd, minutes=float(cfg['reel_min']) + 1, excl=True,
                                ro=['%s:src' % b.parent])
    if pending:
        wait([d.name for d in pending.values()])
        for s in shots:
            sid = s['id']
            if sid in pending:
                f = fx['shots'][sid]
                f['finish_reel'] = finish_movie(pending[sid], f, s, cfg, refused)


def finish_movie(d, f, shot, cfg, refused):
    """Recheck the read-only input and the receipt, including on a cached stage."""
    import evidence
    sid = shot['id']
    b = Path(f['blend'])
    task = lib.read_json(d.parents[1] / 'tasks' / (d.name + '.json'), {}) or {}
    if task.get('ro', [])[:1] != ['%s:src' % b.parent] or 'src/' + b.name not in task.get('cmd', ''):
        raise refused('wrong source of the finish reel for ' + sid)
    digest = evidence.admit(d, lambda out: admit_movie(out / 'check', sid, shot['frames'], *cfg['res'], False))
    if not digest or digest != f.get('finish_reel', digest):
        why = ran_out(d.parents[1], None, d.name)       # its reel did not fit reel_min: said by the clock's name, and repeated like a lock
        if why:
            clock_stop(sid, [(d.name, why)], cfg, refused, HERE, d.parents[1])
        raise refused('missing or changed finish reel for ' + sid)
    return digest


def daily(run, sid, d):
    """RUN/dailies/reel_<shot>.mp4: the reel of the version that goes on, for whoever wants to watch it."""
    src = Path(d) / 'check' / 'reel.mp4'
    if (Path(d) / 'check' / 'reel.json').is_file() and src.is_file():
        lib.copy_into(src, Path(run) / 'dailies' / ('reel_%s.mp4' % sid))


def held(run, cfg):
    """Does this run's farm still wait for its go-ahead (config farm_hold)? Then nobody is told when it will open,
    so no node is ordered for it; the forecast is written when somebody has said go."""
    rec = lib.read_json(Path(run) / HOLD, None)
    return not rec.get('go') if isinstance(rec, dict) else cfg['farm_hold']


def picks(cfg, shot):
    """The same in the question and in the queue. An empty list means the whole shot."""
    return sorted({int(x) for x in (cfg.get('farm_frames') or []) if 1 <= int(x) <= shot['frames']})


def stills_of(sid, f):
    """The same files as the dailies of the winning stage. A look has one middle picture."""
    if f.get('look'):
        return '6-look-' + sid, [Path(f['blend']).parent / 'check/mid_small.jpg']
    return ('6-fix-' if f.get('fixed') else '5-shot-') + sid, sorted((Path(f['dir']) / 'check').glob('*.png'))


def check_replay(run, shots, fx, cfg):
    """Cached stages skip submit(), so compare the chosen lock's reel request before using it."""
    con = contract(run / 'hand')
    if not con.get('shots'):
        return
    if con.get('take') != keys(con, cfg).get('take'):
        raise lib.QuestionChanged('take_from changed since hand-over')
    for s in shots:
        sid = s['id']
        f = (fx.get('shots') or {}).get(sid) or {}
        if f.get('adopted') or not reel.plan(s['frames'], con, sid):
            continue
        name = 'lock_' + f['version']
        t = lib.read_json(run / 'tasks' / (name + '.json'), {}) or {}
        requested = '-P ~/kit/reel.py -- ' + reel_options(sid, cfg) + ' >>'
        if requested not in t.get('cmd', ''):
            raise lib.QuestionChanged('reel request differs from the journal of ' + name)


def _selection(run, shots, fx, hashes):
    """Exactly what would be rendered: every shot's version, the digest of its file, its proofs (the reel's manifest
    among them, which lists every reel file) and its finish; and when the stages that chose them ended, so that the
    same files made again are another selection."""
    rows = []
    for s in shots:
        f = (fx.get('shots') or {}).get(s['id']) or {}
        d = Path(f['dir']) if f.get('dir') else None
        rows.append(dict(shot=s['id'], frames=s['frames'], version=f.get('version'), blend=hashes.get(s['id']), look=f.get('look'),
                         proof=lib.release.proof_files(d) if d and d.is_dir() else None,
                         reel=bool(d and (d / 'check' / 'reel.json').is_file())))
    ends = {n: (lib.read_json(Path(run) / 'stage' / (n + '.json'), {}) or {}).get('_end') for n in runnames.SELECTION_STAGES}
    return lib.fingerprint([rows, ends]), rows


def hold(run, shots, fx, cfg, refused, now, inputs, rows, log, here):
    """Before the farm. The reels of the versions that go on are put into RUN/dailies. With `farm_hold` the scene
    then stops once, with a refusal that names the reels to watch and the two ways on, until somebody says go:

        gate.py RUN --resume          the farm renders exactly what was shown
        redo.py RUN --from 4-shots    the shots are made again (and the question is asked again for the new ones)

    The go-ahead belongs to one selection (_selection). gate.py takes the marker away before the scheduler starts
    again, so the go-ahead is read from the marker it leaves behind (previous-block.json): it counts when it is this
    refusal, for this selection and this presentation of it. It is then kept in RUN/farm_hold.json, and a
    later stop and resume of the same scene does not ask again. Another winner, a fix, a redo: another selection,
    and the old go-ahead is worth nothing. A reel in dailies/ that is not the one of the selection is put back and
    the question is asked again. A scene whose farm has begun is past this point."""
    run = Path(run)
    check_replay(run, shots, fx, cfg)
    rec = lib.read_json(run / HOLD, None)
    rec = rec if isinstance(rec, dict) else None
    sources = {}
    for s in shots:
        sid = s['id']
        f = (fx.get('shots') or {}).get(sid) or {}
        if f.get('dir'):
            sources[sid] = Path(f['dir'])
            if f.get('look') and is_take(s['frames'], run / 'hand') and not f.get('adopted'):
                d = run / 's' / ('reel_look_' + sid)
                finish_movie(d, f, s, cfg, refused)
                sources[sid] = d / 'work/out'
    if not cfg['farm_hold'] and not rec:            # an existing question still applies if the key is switched off
        for sid, source in sources.items():
            daily(run, sid, source)
        return
    if (run / 'stage' / '6-farm.json').exists() or (run / 'farm' / 'open').exists():
        return
    import evidence
    import farmprice
    token, picked = _selection(run, shots, fx, inputs())             # inputs(): every chosen file is still the one that was elected
    priced = rows()
    handles = farmprice.fit_handles([s['frames'] for s in shots], [h for _, _, _, _, h in priced])
    for s, r, h in zip(shots, picked, handles):
        r.update(pick=picks(cfg, s) or None, handle=h)
        if r['look'] and r['reel']:
            r['finish_reel'] = fx['shots'][s['id']]['finish_reel']
    token = lib.fingerprint([token, picked, priced, cfg.get('film_look')])
    same = bool(rec) and rec.get('for') == token
    if same and rec.get('go'):
        return
    names = {r['shot']: 'reel_%s.mp4' % r['shot'] for r in picked if r['reel']}
    stills = {r['shot']: stills_of(r['shot'], fx['shots'][r['shot']]) for r in picked if not r['reel'] and r['version']}
    paths = {folder + '/' + p.name: p for folder, files in stills.values() for p in files}
    pictures = {name: evidence.digest(src) for name, src in paths.items()}
    changed = same and (rec.get('stills') != pictures or any(
        not (run / 'dailies' / name).is_file() or evidence.digest(run / 'dailies' / name) != sha for name, sha in pictures.items()))
    seen = {n: evidence.digest(run / 'dailies' / n) if (run / 'dailies' / n).is_file() else None for n in names.values()}
    shown = {n: evidence.digest(sources[sid] / 'check/reel.mp4') for sid, n in names.items()}
    swapped = changed or (same and (seen != shown or shown != rec.get('dailies')))
    prev = gate.read(run / gate.PREVIOUS) or {}
    if (same and not swapped and rec.get('request') and prev.get('kind') == 'FarmHold'
            and prev.get('selection') == token and prev.get('request') == rec['request']):
        lib.write_json(run / HOLD, dict(rec, go=time.time(), waited_s=round(time.time() - float(rec['asked']))))
        log('farm_hold: go-ahead given for this selection (gate.py --resume); the farm renders', [(r['shot'], r['version']) for r in picked])
        return
    hours = sum((n + 2 * h) * t for (_, n, t, _, _), h in zip(priced, handles)) / 3600.0
    if not same or swapped or not rec.get('request'):
        # Invalidate any old answer before replacing the first file. A kill between copies must leave
        # a question whose answer cannot already be in previous-block.json.
        rec = {'for': token, 'request': uuid.uuid4().hex, 'asked': time.time(), 'shots': picked,
               'dailies': shown, 'stills': pictures, 'gpu_hours': round(hours, 2), 'go': None}
        lib.write_json(run / HOLD, rec)
    for sid in names:
        daily(run, sid, sources[sid])
    for name, src in paths.items():
        lib.copy_into(src, run / 'dailies' / name)
    watch = ['%s (shot %s, version %s, %d frames)' % (run / 'dailies' / names[r['shot']], r['shot'], r['version'], r['frames'])
             + (' with finish ' + r['look'] if r['look'] else '')
             for r in picked if r['reel']]
    stills_ = ['%s (shot %s)' % (run / 'dailies' / folder, sid) for sid, (folder, _) in stills.items()]
    reason = 'farm_hold: the farm waits for a go-ahead. %s%sThe farm would render %d frames in about %.1f GPU hours (%s).%s' % (
        'Watch ' + ', '.join(watch) + '. ' if watch else '', 'Look at the stills in ' + ', '.join(stills_) + '. ' if stills_ else '',
        sum(n for _, n, _, _, _ in priced) + 2 * sum(handles), hours,
        ', '.join('%s: %.1f s a frame, %s' % (sid, t, src) + (' plus %d handle frames' % (2 * h) if h else '')
                  for (sid, _, t, src, _), h in zip(priced, handles)),
        ' A picture in dailies/ changed. Check the restored files again.' if changed else
        ' A reel in dailies/ was not the one of this selection: it has been put back, watch it again.' if swapped else '')
    back = ('to make the shots again: python3 %s %s --from 4-shots (it takes this marker away; the reels in dailies/ and this question go '
            'with the shots, and the new ones are shown before their farm)' % (here / 'redo.py', run) if cfg['mode'] != 'solo' else
            'a solo run has no stage to make the shots again from: to change them, start a new run')
    if (run / 'second.json').exists():
        back = 'to change the selection, use second.py on the original scene again with a new name'
    kind = type('FarmHold', (refused,), dict(only=True))             # the name the marker carries; `only`: these are all the ways on
    e = kind(reason, ['to render what was shown: python3 %s %s --resume (a node of the pool starts the scheduler, and the farm opens for '
                      'exactly these versions)' % (here / 'gate.py', run), back])
    e.marker = dict(selection=token, request=rec['request'])
    now['stage'] = '6-farm'
    raise e


if __name__ == '__main__':
    if len(sys.argv) < 3 or '--locks' not in sys.argv[2:]:
        sys.exit('usage: python3 drivers/take.py RUN --locks [--dry]   (repeat the locks of long takes that ended on a machine clock)')
    if any(k.split('=')[0] in ('--only', '--minutes', '--by') for k in sys.argv[2:]):
        import relock as named
        named.main()
    else:
        relock(sys.argv[1], '--dry' in sys.argv)
