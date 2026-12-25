#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Motion that comes from data: the scheduler's side. Off unless the config says `data`; then nothing here is optional.

A scene may take the motion of what it shows from a simulation the team writes (a pendulum, a crane and its load,
a pinball run, a sewing machine): the lead's contract gets a block `data` that names channels and what each drives,
a program `simulate.py` writes them into `out/data/`, every build keys them into the shot's file between frames as
well as on them, and the lock holds the file to the data (kit/channels.py has all of that and the formats).

What this file does, in the order of a run (sched.py calls it through `SIM`, one line at a time):
  contract()   norm_contracts: the block is checked and kept, the led shots are marked; a wrong block refuses the
               contract with one sentence. A scene whose lengths the run would change is refused, not clamped.
  build()      the build.py such a scene gets: the kit's, with five lines after it that bind the data around every
               shot's set-up. The kit's own file stays as it is, so a scene without data gets the same bytes as before.
  take()       hand_over: the lead's program and first, provisional data are checked against the contract and come
               into hand/. Without usable first data the hand-over is refused (the second lead tries).
  seed()       stage 2 starts: that first version is kept aside (RUN/data/seed). Every session of stage 2 gets it from
               there, so a scheduler that starts again asks the same questions even after the data was replaced.
  start()      the simulation session(s) (roles/SIM.md, `sim_min`, `sim_cands` 1 or 2) beside the builders, and a
               run of the lead's own program, to know whether the fallback can be made again.
  choose()     each candidate's program is run again by a code task in a clean folder: twice, the same bytes both
               times and the same bytes as the session handed in, fit for the contract, no longer provisional. The
               first that passes is taken unless motion_review asks a judge to rank them before keep(). With none,
               the run waits or, with sim_fallback, the lead's data stays. What the task made goes to
               RUN/data/chosen, its version (`pin`: sha256 of the three data files and the program) to
               RUN/data/choice.json and into the stage record, and the files into hand/ and set/.
  hold()       stages 3, 4 and 5 start: hand/ and set/ still hold the chosen version, else the scene waits.
  eligible()   a lock whose data rules failed, or that was built from another version, is no candidate.
  gate()       farm_inputs: set/, every chosen lock and every chosen finish hold the chosen version, else the scene
               waits (fresh, open and cached farm plans all pass here).
Module-level functions are the three one-line hooks outside sched.py: lib.files_of (the data travels with a folder's
files), lib.new_session (AGENTS.md says the other case of motion), evidence.finish (a finish may not move what the
data drives). Standard library only; kit/channels.py (numpy) is loaded when a data-led scene needs it."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
from pathlib import Path

import c2vtree
import runnames
import lib
import motionrank
from lib import log, read_json, write_json, compiles, copy_into

HERE = c2vtree.ROOT
PROGRAM = 'simulate.py'
PINNED = ('data/channels.npz', 'data/events.jsonl', 'data/META.json', PROGRAM)    # what every version of the data has
EXTRA = re.compile(r'[a-z][a-z0-9]{1,15}_[a-z0-9_]{1,40}\.(?:npz|npy|json|jsonl)')   # an extra file of a simulation (kit/channels.py has the rule)
ABOUT, NOTES, MAX_NOTES = '.about.json', 'NOTES.md', 200000
RULES = ('data_match_ok', 'data_noise_ok', 'data_sampling_ok')
CANDS = ('sim_a', 'sim_b')
PY = runnames.SANDBOX_PY           # a python with numpy, inside a session's sandbox
TAIL = '''# A data-led scene (config `data`): the channels the contract binds are keyed from out/data around each shot's
# set-up (~/kit/channels.py, bind_shot). Everything above this comment is the kit's build.py, unchanged.
_spec = importlib.util.spec_from_file_location('kit_channels', '/home/c2v/kit/channels.py')   # by its path: out/ is ahead of the kit
_channels = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_channels)
setup_shot = _channels.around(setup_shot, HERE)
if 'optional' in globals():                          # before the cameras of the set are replaced: what the rig hung on the data
    optional = _channels.before_cams(optional, HERE)
main()
_channels.told(HERE)
'''
_KIT = {}


def program_ref(run):
    """The read-only pack the chosen simulation ran with, for its later reruns."""
    run = Path(run)
    if (run / 'second.json').exists():
        return (read_json(run / 'second.json') or {}).get('program_ref')
    choice = (read_json(run / 'data/choice.json', {}) or {}).get('chosen')
    suffix = {**{c: c[-1] for c in CANDS}, 'solo': 'solo', 'provisional': 'lead'}.get(choice)
    if suffix:
        task = read_json(run / 'tasks' / ('simrun_%s.json' % suffix), {}) or {}
        return next((p[:-4] for p in task.get('ro') or [] if p.endswith(':ref')), None)


def channels():
    """kit/channels.py of this harness (the pinned one), loaded once."""
    if 'm' not in _KIT:
        spec = importlib.util.spec_from_file_location('kit_channels', lib.KIT / 'channels.py')
        _KIT['m'] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_KIT['m'])
    return _KIT['m']


def names(folder):
    """The files of a data folder that make its version (kit/channels.py names()): the standard files first, then the
    extra files of the simulation with the about file of each and the notes, by name."""
    try:
        found = sorted(os.listdir(folder))
    except OSError:
        return []
    ok = [n for n in found if ('data/' + n in PINNED or n == NOTES or EXTRA.fullmatch(n) or (n.endswith(ABOUT) and EXTRA.fullmatch(n[:-len(ABOUT)] + '.npz')))
          and (Path(folder) / n).is_file() and not (Path(folder) / n).is_symlink()]
    return [n.split('/')[1] for n in PINNED[:3] if n.split('/')[1] in ok] + [n for n in ok if 'data/' + n not in PINNED]


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for part in iter(lambda: f.read(1 << 20), b''):
            h.update(part)
    return h.hexdigest()


def pinmap(out):
    """The version of the data in a folder: {name: sha256} of the program and of every file of data/ that names()
    lists; a file that is missing or a link is missing from the map (kit/channels.py has the same function)."""
    got = {}
    for name in ['data/' + n for n in names(Path(out) / 'data')] + [PROGRAM]:
        p = Path(out) / name
        if p.is_file() and not p.is_symlink():
            got[name] = sha(p)
    return got


def whole(pin):
    """Does a version have the four files every version has?"""
    return isinstance(pin, dict) and all(k in pin for k in PINNED)


def within(pin, got):
    """Does the version `got` of a folder hold every file the chosen version `pin` names, with its bytes? A file more
    in a session's folder is not looked at (it is not carried and not protected)."""
    return whole(pin) and isinstance(got, dict) and all(got.get(k) == v for k, v in pin.items())


def files(folder, rel='out'):
    """For lib.files_of: the files of the data folder of a folder that has one (the standard files, the extra files of
    the simulation, the notes), each under REL/data/. [] for every other folder and for every scene without `data`."""
    if lib.C.RUN is None or not lib.cfg('data'):
        return []
    d = Path(folder) / 'data'
    if not (d / 'channels.npz').is_file():
        return []
    return [(d / n, '%s/data/%s' % (rel, n)) for n in names(d)]


def agents(kit):
    """For lib.new_session: what a data-led scene adds to the AGENTS.md of every session ('' for every other scene)."""
    p = Path(kit) / 'AGENTS_DATA.md'
    if lib.C.RUN is None:                           # a session made outside a run (a test of another package): no scene, no data
        return ''
    return p.read_text() if lib.cfg('data') and p.exists() else ''


def finish_ok(rep, lock_out):
    """For evidence.finish: may this finish of a lock stand? True for a scene without data. In a data-led scene the
    finish's own saved file was held to the data again (kit/lookpass.py): the three rules must hold and the data it
    was held to must be the lock's."""
    con = read_json(Path(lock_out) / 'contracts.json', {}) or {}
    if not con.get('data'):
        return True
    d = rep.get('data') or {}
    return bool(d) and all(d.get('rules', {}).get(k) is True for k in RULES) and d.get('pin') == pinmap(lock_out)


def pinned(run):
    """The version of the data a run chose ({name: sha256}), or None: for the stages and tools that read set/data."""
    return (read_json(Path(run) / 'data' / 'choice.json', {}) or {}).get('pin')


def motion(con):
    """Only the clock and bindings. The camera election may change the other shot fields."""
    return lib.fingerprint(dict(fps=con.get('fps'), data=con.get('data'), shots=[
        [s.get(k) for k in ('id', 'frames', 'handle', 'data')] for s in con.get('shots', [])]))


class Sim:
    def __init__(self, ns):
        self.ns, self.cfg, self.run = ns, ns['CFG'], ns['RUN']
        self.store, self.said, self.hand, self.lead, self.choice = self.run / 'data', None, None, None, None

    def on(self):
        return bool(self.cfg.get('data'))

    def active(self):
        """After hand-over, a missing switch or block must not disable a recorded decision."""
        if not self.on():
            if (self.store / 'choice.json').exists() or ((read_json(self.run / 'stage' / '1-lead.json', {}) or {}).get('note') or {}).get('data'):
                raise lib.QuestionChanged('data was switched off after hand-over')
            return False
        if not (read_json(self.ns['HAND'] / 'contracts.json', {}) or {}).get('data'):
            self.refuse('the data block is missing from hand/contracts.json')
        return True

    def refuse(self, why):
        raise self.ns['Refused'](why)

    # ------------------------------------------------------------ before the first session
    def startup(self):
        """A wrong value stops the scene at its start, with a sentence. Nothing for a scene without `data`."""
        motionrank.validate(self.cfg)
        if type(self.cfg.get('data', False)) is not bool:
            raise ValueError('config: "data" must be true or false')
        try:
            if self.cfg.get('adopt'):
                self.adopted(self.cfg['adopt'])
        except TypeError:
            pass
        if not self.on():
            return
        n, m, r = self.cfg.get('sim_cands'), self.cfg.get('sim_min'), self.cfg.get('sim_run_min')
        if isinstance(n, bool) or n not in (1, 2):
            raise ValueError('config: "sim_cands" is 1 or 2; got %r' % (n,))
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0 for v in (m, r)):
            raise ValueError('config: "sim_min" and "sim_run_min" are minutes, above 0; got %r and %r' % (m, r))
        mb = self.cfg.get('sim_data_mb')
        if isinstance(mb, bool) or not isinstance(mb, (int, float)) or not mb > 0:
            raise ValueError('config: "sim_data_mb" is the most megabytes a data folder may have, above 0; got %r' % (mb,))
        if type(self.cfg.get('sim_fallback', False)) is not bool:
            raise ValueError('config: "sim_fallback" is true or false; got %r' % (self.cfg.get('sim_fallback'),))
        if self.cfg.get('adopt') or self.cfg.get('shared') is not None:
            raise ValueError('config: "data" (motion from a simulation) is for a scene of its own in this version: not for a scene '
                             'that continues or revises a delivered one ("adopt") and not for a scene of a film ("shared")')
        if self.cfg.get('solo_role') not in runnames.DATA_SOLO_ROLES:
            raise ValueError('config: "data" is not for a scene whose one session has another role than SOLO.md (%r): that role '
                             'text says nothing of the block' % (self.cfg.get('solo_role'),))
        kit = self.ns['KITX']
        if not (kit / 'channels.py').exists() or not (kit / 'build.py').read_text().endswith('\n\nmain()\n'):
            raise ValueError('config: "data" needs a kit with channels.py and with a build.py that ends with the line "main()"; '
                             'the kit of this run (%s) is not one' % kit)

    def adopted(self, src):
        """A run that continues a delivered scene: one whose motion came from data is refused with a sentence."""
        con = read_json(Path(src) / 'hand' / 'contracts.json', {}) or {}
        if con.get('data'):
            raise ValueError('%s is a scene whose motion comes from data (its contract has the block "data"): continuing or revising '
                             'such a scene is not in this version' % src)

    def build(self, src=None):
        """The build.py of this scene: the kit's; for a data-led scene the kit's with TAIL in the place of its last line.
        `src`: the script to make it from in the place of the kit's (the scheduler's build_files: the kit's as another
        part of the harness hands it out)."""
        src = Path(src) if src else self.ns['KITX'] / 'build.py'
        if not self.on():
            return src
        text = src.read_text()
        if not text.endswith('\n\nmain()\n'):
            raise ValueError('kit/build.py does not end with "main()": the build of a data-led scene cannot be made from it')
        new, dst = text[:-len('main()\n')] + TAIL, self.store / 'build.py'
        if not dst.exists() or dst.read_text() != new:
            self.store.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name('.build.%d.tmp' % os.getpid())
            tmp.write_text(new)
            os.replace(tmp, dst)
        return dst

    def hides(self, card):
        """The card on data is listed only in a data-led scene (the list is in every prompt)."""
        return Path(card).name == 'data.md' and not self.on()

    def fills(self):
        """What the tagged parts of the role texts need: the frames beyond both ends the data must cover."""
        return dict(DATA_EXTRA=self.handle([]), DATA_PY=PY, DATA_MB='%g' % float(self.cfg['sim_data_mb']), SIM_RUN_S=self.each(),
                    DATA_SHOTS=self.lengths()) if self.on() else {}

    def lengths(self):
        """One sentence: the shots and lengths this run takes (a role text that names its usual numbers gets it too)."""
        c, ns = self.cfg, self.ns
        if not ns.get('FREE'):
            return 'three shots of %d frames each' % int(c['frames'])
        lo, hi, a, b = int(c['min_shots']), int(c['max_shots']), int(c['frames_min']), int(ns['FMAX'])
        each = '%d frames' % a if a == b else '%d to %d frames' % (a, b)
        if lo == hi == 1:
            return 'one shot of %s' % each
        return '%s, each of %s, at most %d frames in all' % ('%d shots' % lo if lo == hi else '%d to %d shots' % (lo, hi), each, int(ns['FTOTAL']))

    def handle(self, shots):
        """The frames the farm may add at both ends of a shot (config `handle`, or a shot's own), at most the farm's limit."""
        h = [self.cfg.get('handle') or 0] + [s.get('handle') or 0 for s in shots]
        try:
            return max(0, min(48, max(int(x) for x in h)))
        except (TypeError, ValueError):
            return 0

    # ------------------------------------------------------------ stage 1: the contract and the first data
    def contract(self, raw, taken, con):
        """norm_contracts: `raw` is the lead's contract, `taken` its shots under the ids they now have, `con` the
        normalised contract, which gets `data` and, in every led shot, "data": true. Raises ValueError."""
        if not self.on():
            if isinstance(raw, dict) and raw.get('data') is not None and self.said != 'dropped':
                self.said = 'dropped'
                log('data: the contract has a block "data" but the config does not ask for one ("data": true): it is dropped')
            return
        try:
            mine = {t['id']: t for t in taken if isinstance(t, dict)}
            shots = []
            for s in con['shots']:
                t = mine.get(s['id'], {})
                asked = t.get('frames')
                if asked is None:                    # the run's own length: the first data is held to it at the hand-over
                    asked = s['frames']
                if type(asked) is not int:
                    raise ValueError('shot %s needs a whole number of frames, got %r' % (s['id'], asked))
                if asked > 999:
                    raise ValueError('shot %s asks for %d frames: a shot has at most 999' % (s['id'], asked))
                if asked != s['frames']:
                    raise ValueError('shot %s asks for %d frames and this run gives it %d (config frames, frames_min, frames_max, '
                                     'frames_total): the lengths of a data-led scene are not changed, the data was made for them'
                                     % (s['id'], asked, s['frames']))
                shots.append(dict(id=s['id'], frames=s['frames'], data=t.get('data')))
            wrote = [x for x in raw.get('shots', []) if isinstance(x, dict)]
            kept = [s['id'] for s in con['shots']]
            lost = [str(x.get('id')) for x in wrote if x.get('data') is True and re.sub(r'[^A-Z0-9]', '', str(x.get('id', '')).upper())[:4] not in kept]
            if lost:
                raise ValueError('shot %s is led by the data but is not among the shots this run keeps' % lost[0])
            if len(wrote) != len(kept):               # the clock of the data counts the frames of every shot before a moment
                raise ValueError('the contract has %d shots and this run keeps %d (config max_shots, frames_total; two shots of one id): '
                                 'the shots of a data-led scene are not dropped, the data was made for them' % (len(wrote), len(kept)))
            blk = raw.get('data') if isinstance(raw, dict) else None
            if isinstance(blk, dict):
                blk = dict(blk, handle=self.handle(con['shots']))
            blk, led = channels().block(blk, shots)
        except ValueError as e:
            if self.said != str(e):
                self.said = str(e)
                log('data: the contract is refused:', e)
            raise
        con['data'] = blk
        for s in con['shots']:
            if led[s['id']]:
                s['data'] = True
        motionrank.validate(self.cfg, con)

    def take(self, out, con, note):
        """hand_over: the program and the first data of a lead (or of a solo session) come into hand/. Returns None, or
        why they cannot be used (the hand-over is then refused)."""
        if not con.get('data'):
            return None
        hand = self.ns['HAND']
        shutil.rmtree(hand / 'data', ignore_errors=True)      # nothing of an earlier try stays
        (hand / PROGRAM).unlink(missing_ok=True)
        pin = pinmap(out)
        if not compiles(Path(out) / PROGRAM) or not whole(pin):
            return 'out/%s or one of out/data/{channels.npz, events.jsonl, META.json} is missing' % PROGRAM
        try:
            ch = channels()
            D = ch.load(Path(out) / 'data')
            bad = ch.verify(D, con['data'], con['shots'], con.get('fps', 24))
            if self.cfg.get('mode') != 'solo' and D.meta.get('provisional') is not True:
                bad.append('the lead must save the first data with provisional=True')
            if ch.size(Path(out) / 'data') > float(self.cfg['sim_data_mb']) * (1 << 20):
                bad.append('out/data is %.0f MB; it travels to every session and may be at most %g MB (config sim_data_mb)'
                           % (ch.size(Path(out) / 'data') / float(1 << 20), float(self.cfg['sim_data_mb'])))
        except Exception as e:
            bad = ['out/data cannot be read: %s' % str(e)[:200]]
        if bad:
            log('data: the first data is refused:', '; '.join(bad[:4]))
            return '; '.join(bad[:4])
        for name in pin:
            copy_into(Path(out) / name, hand / name)
        if pinmap(hand) != pin:
            return 'out/data changed while it was taken over'
        said = Path(out) / 'SIM_NOTES.md'                     # what the author of the first version wrote of it: kept for the case that it stays
        self.store.mkdir(parents=True, exist_ok=True)
        (self.store / 'first_notes.md').unlink(missing_ok=True)
        if said.is_file() and not said.is_symlink() and 0 < said.stat().st_size <= MAX_NOTES:
            copy_into(said, self.store / 'first_notes.md')
        note['data'] = dict(pin=pin, motion=motion(con), provisional=bool(D.meta.get('provisional')), steps=D.n, rate=D.rate, covers=[D.t0, D.end])
        return None

    # ------------------------------------------------------------ stage 2: the simulation
    def cands(self):
        return list(CANDS[:int(self.cfg['sim_cands'])])

    def place(self, dst, rel):
        """Where a file of a list (lib.files_of) goes in a folder that stands for `out`: sub-folders are kept."""
        p = Path(dst) / rel.split('/', 1)[1]
        if p.parent != Path(dst):
            p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def seed(self, hand):
        """Stage 2 starts. `hand`: files_of(hand/). Returns the same list with the program and the data taken from
        the copy that is kept of the lead's first version, whatever hand/ holds by now."""
        if not self.active():
            return hand
        seed = self.store / 'seed'
        note = ((read_json(self.run / 'stage' / '1-lead.json', {}) or {}).get('note') or {}).get('data') or {}
        want = note.get('pin')
        if note.get('motion') != motion(read_json(self.ns['HAND'] / 'contracts.json')):
            raise lib.QuestionChanged('data contract changed after hand-over')
        if not seed.is_dir():
            pin = pinmap(self.ns['HAND'])
            if not whole(pin) or (want and pin != want):
                self.refuse('the first data in hand/ is not what the lead\'s hand-over recorded (hand/data, hand/%s)' % PROGRAM)
            tmp = self.store / ('.seed.%d' % os.getpid())
            shutil.rmtree(tmp, ignore_errors=True)
            for name in pin:
                copy_into(self.ns['HAND'] / name, tmp / name)
            lib.guard()
            tmp.rename(seed)
        if pinmap(seed) != want:
            raise lib.QuestionChanged('the first data in RUN/data/seed changed after hand-over')
        pre = hand[0][1].split('/', 1)[0] if hand else 'out'
        rest = [(seed / PROGRAM if rel.split('/', 1)[1] == PROGRAM else p, rel) for p, rel in hand if not rel.split('/', 1)[1].startswith('data/')]
        self.hand = rest + [(seed / 'data' / n, '%s/data/%s' % (pre, n)) for n in names(seed / 'data')]
        return self.hand

    def plain(self):
        """The files a program is run with: the lead's hand-over without the data and without a program."""
        return [(p, rel) for p, rel in self.hand if rel.split('/', 1)[1] != PROGRAM and not rel.split('/', 1)[1].startswith('data/')]

    def each(self):
        """The seconds one run of a program may take: the task runs it twice and keeps a little for itself."""
        return max(20, int((float(self.cfg['sim_run_min']) * 60 - 40) / 2))

    def cmd(self):
        return ('cd ~/work && %s ~/kit/channels.py run out/%s %d %g > out/simrun.log 2>&1; mkdir -p out/check && cp out/data_check.json out/check/data_check.json'
                % (PY, PROGRAM, self.each(), float(self.cfg['sim_data_mb'])))

    def kw(self):
        """What the scheduler's own run of a program gets beside its files: the reference pack where the scene has one
        (read-only at ~/work/ref, as the session that wrote the program had it), no GPU, the minutes of `sim_run_min`."""
        ns = self.ns
        return dict(ngpu=0, minutes=self.cfg['sim_run_min'], **(dict(ro=['%s:ref' % ns['REF']]) if ns['has_ref']() else {}))

    def fixed(self, pin):
        """The first file the lead fixed (its about says "fixed": true) that a version `pin` does not have with the
        bytes of the lead's first version; None when there is none."""
        seed = self.store / 'seed'
        first = pinmap(seed)
        for name in sorted(first):
            if name.endswith(ABOUT) and (read_json(seed / name, {}) or {}).get('fixed') is True:
                for k in (name, 'data/' + str((read_json(seed / name, {}) or {}).get('file'))):
                    if pin.get(k) != first.get(k):
                        return k
        return None

    def start(self):
        """The simulation session(s), beside the builders, and a run of the lead's own program. A simulation
        session is a production session like a builder (a share of a GPU: it looks at its motion on the blockout)."""
        if not self.active():
            return
        ns = self.ns
        for k, nm in enumerate(self.cands()):
            model = 'claude' if k == 1 and self.cfg['fable'] else 'codex'       # a second candidate, where there is one, is of the other family
            text = ns['scene']() + ns['role']('SIM.md', SIM_MIN=self.cfg['sim_min'], TAG=nm[-1], SIM_RUN_S=self.each())
            d = ns['session'](nm, text, 'sim ' + nm[-1], files=self.hand, model=model)
            ns['prod'](nm, d, self.cfg['sim_min'], model=model)
        self.lead = ns['code_task']('simrun_lead', self.plain() + [(self.store / 'seed' / PROGRAM, 'out/' + PROGRAM)], self.cmd(), **self.kw())
        log('data: simulation session(s)', self.cands(), 'started,', self.cfg['sim_min'], 'min each')

    def verdict(self, d, handed_in, provisional_ok=False):
        """What the run of a program by a code task showed: dict(ok, why, pin, seconds)."""
        out = self.ns['evidence'].admit(d, lambda o: o)
        if not out:
            return dict(ok=False, why='the run of the program by the scheduler did not end well (%s)' % (d / 'work' / 'out' / 'simrun.log'))
        chk, pin = read_json(out / 'check' / 'data_check.json', {}) or {}, pinmap(out)
        why = None
        if not chk.get('ok'):
            why = 'the program is not usable: ' + '; '.join(str(x) for x in (chk.get('problems') or ['no check'])[:3])
        elif chk.get('pin') != pin or not whole(pin):
            why = 'the files of the run are not the ones its check names'
        elif chk.get('provisional') and not provisional_ok:
            why = 'its data still says provisional: the lead\'s plain version was not replaced'
        elif any(pin.get(k) != handed_in.get(k) for k in set(pin) | set(handed_in) if k != PROGRAM):
            why = 'run again, the program does not give the bytes that were handed in (%s)' % ', '.join(
                sorted(k for k in set(pin) | set(handed_in) if k != PROGRAM and pin.get(k) != handed_in.get(k))[:6])
        elif not provisional_ok and self.fixed(pin):
            why = 'it changed %s, which the lead fixed for the whole scene (its about says "fixed": true)' % self.fixed(pin)
        return dict(ok=why is None, why=why, pin=pin, seconds=chk.get('seconds'))

    def decide(self):
        """Wait for the simulation, run every candidate's program again, choose among the ones that pass."""
        ns = self.ns
        names, rows, runs = self.cands(), [], {}
        ns['wait'](names)
        for nm in names:
            d = ns['S'] / nm
            out, row = d / 'work' / 'out', dict(name=nm, ok=False)
            if not ns['evidence'].admit(d):
                row['why'] = 'the session did not end well'
            elif not compiles(out / PROGRAM):
                row['why'] = 'it left no out/%s that compiles' % PROGRAM
            else:
                row['handed_in'] = pinmap(out)
                runs[nm] = ns['code_task']('simrun_' + nm[-1], self.plain() + [(out / PROGRAM, 'out/' + PROGRAM)], self.cmd(), **self.kw())
            if nm not in runs and (self.run / 'tasks' / ('simrun_' + nm[-1] + '.json')).exists():
                raise lib.QuestionChanged('the answered simrun_%s lost its input: %s' % (nm[-1], row['why']))
            rows.append(row)
        ns['wait'](['simrun_' + nm[-1] for nm in runs] + ['simrun_lead'])
        for row in rows:
            if row['name'] in runs:
                row.update(self.verdict(runs[row['name']], row['handed_in']))
        seed = self.store / 'seed'
        lead = self.verdict(self.lead, pinmap(seed), provisional_ok=True)
        win, review = next((r for r in rows if r['ok']), None), {}
        if self.cfg.get('motion_review'):
            win, review = motionrank.rank(self, rows, runs)
        if not win and not self.cfg.get('sim_fallback'):
            self.stop('no usable simulation arrived', 'the lead\'s first, provisional motion',
                      '; '.join('%s: %s' % (r['name'], r.get('why')) for r in rows))
        src = runs[win['name']] / 'work' / 'out' if win else seed
        want = win['pin'] if win else read_json(self.run / 'stage' / '1-lead.json')['note']['data']['pin']
        notes = ns['S'] / win['name'] / 'work' / 'out' / 'SIM_NOTES.md' if win else self.store / 'first_notes.md'
        return self.keep(src, want, dict(chosen=win['name'] if win else 'provisional', provisional=not win, candidates=rows,
                                         lead=dict(reproduced=lead['ok'], why=lead['why']), **review), notes)

    def stop(self, what, film, causes):
        """The scene waits (Refused, exit 2, blocked.json) rather than film motion nobody could make again. The
        sentence says what happened, the key that lets it go on (first: an alarm line shows 300 characters), the
        causes and the other way on."""
        if self.said != what + causes:
            self.said = what + causes
            log('data: THE SCENE WAITS:', what, '(%s)' % causes)
        self.refuse('%s: the scene waits rather than film %s. To film it as it is, set "sim_fallback": true in the config of this run '
                    'and resume (the log, the record and the event then say so). Causes: %s. The other way on: give the simulation more '
                    'room ("sim_min" minutes for a session, "sim_run_min" minutes for the scheduler\'s two runs of a program: one run may '
                    'take %d s now; these runs need no GPU, and a clock, "time_scale" included, that is longer than the pool\'s node '
                    'without one lasts is never started) and start the scene again' % (what, film, causes, self.each()))

    def keep(self, src, want, choice, notes=None):
        """The chosen version goes to RUN/data/chosen and its pin into RUN/data/choice.json: from here on it is fixed.
        notes: the SIM_NOTES.md of whoever wrote the program that was taken; it goes into the folder as data/NOTES.md
        and under the pin, so every session that gets the data gets what its author said of it."""
        chosen, tmp = self.store / 'chosen', self.store / ('.chosen.%d' % os.getpid())
        for d in (tmp, chosen):
            shutil.rmtree(d, ignore_errors=True)
        for name in want:
            copy_into(Path(src) / name, tmp / name)
        if pinmap(tmp) != want:
            raise lib.QuestionChanged('the selected data changed while being copied')
        if notes is not None and notes.is_file() and not notes.is_symlink() and 0 < notes.stat().st_size <= MAX_NOTES:
            copy_into(notes, tmp / 'data' / NOTES)
        choice['pin'] = pinmap(tmp)
        choice['motion'] = motion(read_json(self.ns['HAND'] / 'contracts.json'))
        lib.guard()
        tmp.rename(chosen)
        write_json(self.store / 'choice.json', choice)
        return choice

    def announce(self, choice):
        if any(isinstance(e, dict) and e.get('ev') == 'data' and e.get('run') == self.run.name
               and e.get('pin') == choice['pin'] for e in lib.records.read(self.run)):
            return
        if choice['chosen'] == 'solo':                 # one session wrote the scene and its program: no candidates, no first version
            if choice['reproduced']:
                log('data: the program of the solo session gives the same bytes again; the data of the scheduler\'s own run is in use')
            else:
                log('data: THE PROGRAM OF THE SOLO SESSION DOES NOT GIVE ITS DATA AGAIN (%s).' % choice['lead']['why'],
                    'The data the session left stays in use for the whole scene')
            if choice['provisional']:
                log('data: the data of this scene still says provisional')
        else:
            for r in choice.get('candidates', []):
                log('data:', r['name'], 'passes: its program gives the same bytes again and they fit the contract' if r['ok'] else 'is not used: %s' % r.get('why'))
            if choice['provisional']:
                log('data: NO USABLE SIMULATION ARRIVED. The lead\'s first, provisional data stays in use for the whole scene;',
                    'the lead\'s own program', 'gives it again' if choice['lead']['reproduced'] else 'does NOT give it again: %s' % choice['lead']['why'])
            else:
                log('data: the simulation of', choice['chosen'], 'is in use from here on, as the scheduler\'s own run of its program made it')
        lib.records.event(self.run, 'data', chosen=choice['chosen'], provisional=choice['provisional'], pin=choice['pin'])

    def install(self, choice):
        """hand/ and set/ hold the chosen version (again, after a scheduler that stopped in between)."""
        motionrank.verify(self, choice)
        chosen = self.store / 'chosen'
        if pinmap(chosen) != choice['pin'] or not whole(choice['pin']):
            self.refuse('the data that was chosen for this scene changed (RUN/data/chosen is not what RUN/data/choice.json names)')
        self.announce(choice)
        for dst in (self.ns['HAND'], self.ns['SET']):
            if motion(read_json(dst / 'contracts.json', {}) or {}) != choice['motion']:
                raise lib.QuestionChanged('the data contract changed in ' + str(dst))
            if dst.is_dir() and pinmap(dst) != choice['pin']:
                for name in pinmap(dst):                 # nothing of another version stays beside the chosen one
                    if name not in choice['pin']:
                        (dst / name).unlink()
                for name in choice['pin']:
                    copy_into(chosen / name, dst / name)
        self.choice = choice
        return choice

    def choose(self):
        """Stage 2, after the integrator: decide once, then keep to it."""
        if not self.active():
            return {}
        return self.install(read_json(self.store / 'choice.json') or self.decide())

    def solo(self):
        """Solo mode: the one session wrote the program and its data. The program is run again in a clean folder; what
        that run gives is used when it is the same bytes, else the session's own data stays and the record says so."""
        if not self.active():
            return {}
        choice = read_json(self.store / 'choice.json')
        if choice is None:
            hand = self.ns['HAND']
            self.hand = self.ns['files_of'](hand)
            d = self.ns['code_task']('simrun_solo', self.plain() + [(hand / PROGRAM, 'out/' + PROGRAM)], self.cmd(), **self.kw())
            self.ns['wait'](['simrun_solo'])
            v = self.verdict(d, pinmap(hand), provisional_ok=True)
            first = bool((read_json(hand / 'data' / 'META.json', {}) or {}).get('provisional'))
            if not self.cfg.get('sim_fallback') and (first or not v['ok']):
                self.stop('no usable simulation', 'provisional motion' if v['ok'] else 'motion that cannot be made again',
                          'the data of the solo session still says provisional' if v['ok'] else
                          'the program of the solo session does not give its data again (%s)' % v['why'])
            review = {}
            if self.cfg.get('motion_review'):
                _, review = motionrank.rank(self, [dict(name='solo', **v)], {'solo': d})
            choice = self.keep(d / 'work' / 'out' if v['ok'] else hand, v['pin'] if v['ok'] else pinmap(hand), dict(
                chosen='solo', provisional=first, reproduced=v['ok'],
                candidates=[dict(name='solo', **v)], lead=dict(reproduced=v['ok'], why=v['why']), **review), self.store / 'first_notes.md')
        return dict(data=self.install(choice))        # what the stage record says of the data, as stage 2 of a team says it

    def result(self):
        """What the stage record says of the data ({} for a scene without)."""
        return dict(data=self.choice) if self.choice else {}

    # ------------------------------------------------------------ afterwards: the chosen version holds
    def pin(self):
        choice = read_json(self.store / 'choice.json', {}) or {}
        motionrank.verify(self, choice)
        keys = ('pin', 'motion') + (('review', 'chosen') if choice.get('review') else ())
        for name in ('2-build.json', '1-solo.json'):          # the stage that chose wrote it down too: the two must agree
            rec = read_json(self.run / 'stage' / name)
            if rec is not None and any((rec.get('data') or {}).get(k) != choice.get(k) for k in keys):
                self.refuse('the record of the data that was chosen changed (RUN/data/choice.json against stage/%s)' % name)
        if not whole(choice.get('pin')):
            self.refuse('this scene is led by data but no version of the data was chosen (RUN/data/choice.json)')
        if choice.get('motion') and choice['motion'] != motion(read_json(self.ns['HAND'] / 'contracts.json', {}) or {}):
            self.refuse('the data contract changed in hand/contracts.json')
        return choice['pin']

    def same_motion(self, dst):
        return motion(read_json(Path(dst) / 'contracts.json', {}) or {}) == motion(read_json(self.ns['HAND'] / 'contracts.json', {}) or {})

    def mend(self, folder, stage):
        """reset_set: the kept input of a stage that does not hold the chosen data. Its data files are put back from
        RUN/data/chosen where that copy still is the chosen version, and what was there is kept beside it; so a run
        whose damaged set was journalled (before the hold came first), or whose journal was damaged, can go on."""
        if stage not in runnames.DATA_SNAPSHOTS or not self.on() or not (self.store / 'choice.json').exists():
            return
        pin, chosen, folder = (read_json(self.store / 'choice.json', {}) or {}).get('pin'), self.store / 'chosen', Path(folder)
        if not whole(pin) or pinmap(folder) == pin or pinmap(chosen) != pin:
            return
        aside, k = self.store / ('damaged-%s' % stage), 1
        while aside.exists():
            k += 1
            aside = self.store / ('damaged-%s-%d' % (stage, k))
        for name in pinmap(folder):
            copy_into(folder / name, aside / name)
            if name not in pin:
                (folder / name).unlink()
        for name in pin:
            copy_into(chosen / name, folder / name)
        log('data: the kept input of stage', stage, 'did not hold the chosen data: its data files were put back from RUN/data/chosen,',
            'what was there is in', aside)

    def hold(self, where):
        """A stage starts: hand/ and set/ hold the chosen version, else the scene waits."""
        if not self.active():
            return
        pin = self.pin()
        for dst in (self.ns['HAND'], self.ns['SET']):
            if not self.same_motion(dst):
                self.refuse('the data contract changed in ' + str(dst))
            if pinmap(dst) != pin:
                self.refuse('the data of this scene changed after it was chosen (%s/data or %s/%s, found at %s); the chosen version '
                            'is kept in RUN/data/chosen, with its digests in RUN/data/choice.json' % (dst.name, dst.name, PROGRAM, where))

    def eligible(self, e, chk):
        """locked(): a lock of a data-led scene is a candidate only when its three data rules hold and it was built from
        the chosen version. The reason stays in the entry and in the log."""
        if not e.get('valid') or not self.active():
            return
        d, why = (chk or {}).get('data'), None
        if not isinstance(d, dict):
            why = 'the lock did not hold the file to the data'
        elif any((chk.get('rules') or {}).get(k) is not True for k in RULES):
            why = 'data rules failed: %s' % '; '.join(str(x) for x in (d.get('why') or [k for k in RULES if chk['rules'].get(k) is not True])[:3])
        elif not within(self.pin(), d.get('pin')) or pinmap(e['dir']) != d.get('pin'):
            why = 'the lock was built from another version of the data than the chosen one'
        elif not self.same_motion(e['dir']):
            why = 'the lock was built from a different data contract'
        if why:
            e.update(valid=False, why=why)
            log('lock', e.get('name'), 'is no candidate:', why)

    def because(self, candidates):
        """require_authors: for the sentence of a wait, why versions of a shot of a data-led scene are no candidates
        (what the lock and eligible() said). '' for a scene without data, and where nothing was said."""
        if not self.on():
            return ''
        why = ['%s: %s' % (c.get('name'), str(c['why'])[:240]) for c in candidates if isinstance(c, dict) and not c.get('valid') and c.get('why')]
        return '. No candidate: ' + '; '.join(why[:4]) if why else ''

    def spoiled(self, rep, sid=None):
        """A build report of the set (through a camera proposal, or with the chosen cameras): why the lock would
        refuse a led shot built on it (noise on what the data drives or on the camera, a channel that could not be
        keyed), or None. `sid`: that shot only. None for every scene without data."""
        if not self.active():
            return None
        for e in (rep or {}).get('shots') or []:
            d = e.get('data') if isinstance(e, dict) else None
            if not isinstance(d, dict) or not d.get('led') or (sid is not None and e.get('id') != sid):
                continue
            bad = [str(x) for x in (d.get('noise') or []) + (d.get('rides') or [])] + ['%s: %s' % kv for kv in sorted((d.get('errors') or {}).items())]
            if bad:
                return 'the lock would refuse shot %s (%s)' % (e.get('id'), '; '.join(bad[:3]))
        return None

    def gate(self, shots, fx):
        """farm_inputs: nothing of the chosen data changed since. Raises Refused (the scene waits)."""
        if not self.active():
            return
        pin = self.pin()
        if pinmap(self.ns['SET']) != pin:
            self.refuse('the data of this scene changed after it was chosen (set/data or set/%s); the chosen version is kept in '
                        'RUN/data/chosen, with its digests in RUN/data/choice.json' % PROGRAM)
        self.hold('6-farm')
        for s in shots:
            f = fx['shots'].get(s['id']) or {}
            if not f.get('dir'):
                continue
            chk = read_json(Path(f['dir']) / 'check' / 'check.json', {}) or {}
            if not self.same_motion(f['dir']):
                self.refuse('shot %s was locked with a different data contract' % s['id'])
            if not within(pin, pinmap(f['dir'])) or not within(pin, (chk.get('data') or {}).get('pin')):
                self.refuse('shot %s was locked with another version of the data than the chosen one, or its data changed since' % s['id'])
            if f.get('look'):
                rep = read_json(Path(str(f.get('blend')) + '.json'), {}) or {}
                if not within(pin, (rep.get('data') or {}).get('pin')):
                    self.refuse('the finish of shot %s was not held to the chosen data' % s['id'])
