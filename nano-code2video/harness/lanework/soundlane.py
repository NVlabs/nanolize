# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The late sound of a scene: made after the picture is final, from what the picture does (config `sound: "follow"`).

With `sound` absent or "ambience" nothing here does anything: every method returns at once, and the scene has its
one sound session in stage 2 as before.

With "follow" there is no sound session in stage 2. When the shots are final and the farm opens, this module

1. freezes what the sound may be made from, once, in RUN/soundlane/in/: the contract as the scheduler holds it,
   the synopsis, the data folder of the elected version (checked against the pin of stage 2 where there is one),
   the events on the scene's clock, small sheets of stills of the elected version (from its reel where the lock
   made one, else the lock's own stills), the lengths to the sample (picture.json), and a list of every file's
   SHA-256 (inputs.json);
2. hands that to `sound_cands` sessions (role SOUND_FOLLOW.md, CPU only, `sound_min` minutes). A session hands
   in a program, `out/sound.py`. Only the program is taken;
3. runs the program twice from nothing in a code task of the scheduler's own (`kit/soundcheck.py twice`): two
   runs that do not write the same bytes are no result;
4. measures what the second run wrote in another code task (`kit/soundcheck.py`), which reads the files
   read-only and seals what it read: a receipt with the SHA-256 of the report and of every file;
5. where the run gives its sessions extra passes (`review_passes` with `nolimit`, `claude_topup` for a Claude
   seat, `topup` for a Codex seat) and the check found something, gives one new session the program and the
   check's sentences, inside what is left of `sound_min`, and runs and measures its program the same way.

All of this is pumped from the farm's poll loop (`step`), a little at a time, and never waits there. The film
stage calls `settle`: it waits until every seat has ended, but never past the first time the farm closed plus
`sound_wait_min` minutes. That moment is written down once and survives a restart. Then one decision is written,
once (RUN/soundlane/decision.json): the usable result that was measured in time and is first by `rank` (the fewest
events without their sound, hits from the wrong side and loops, then the fewest findings), or
silence with the reason. A result that comes later changes nothing. The decided files go to RUN/sound/ (after
their hashes were computed again) and beside the masters (film/stems/); with silence RUN/sound/ holds no sound,
so nothing older can be cut into the film.

With `sound_judges` N > 0 the choice is not the meters' alone. The check draws every candidate (kit/soundsheet.py:
spectrograms of the mix and of each track with the events and the pitch the data predicts, the mix against the
frames). N judge seats, who see pictures and cannot hear, get the sheets of every usable first version, blind,
with the events and the measured table; each picks one and writes notes for its author. The author of the
candidate they pick gets the one repair pass, with those notes and the check's sentences; its program is run and
measured again, and N seats choose between the two versions. Cost: 2 N judge sessions of `judge_min` minutes and
the one repair that a scene with extra passes has anyway. Nothing of this may make the film late: a judge who
has not answered when the film stops waiting is left out and the record says so; without a judgement the
meters decide as they do with `sound_judges` 0.

Out of this version, refused with a sentence when the scheduler starts: "follow" in a scene of a film, in a
scene that continues a delivered one (adopt), and in a scene with one of the optional lanes (graphics, archive, people).
"""
from collections import defaultdict, deque
import json
import math
import os
import shutil
import subprocess
import time
from pathlib import Path

import c2vtree
import lib
import runnames

PY = runnames.SANDBOX_PY
ENV = 'export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1'
PER_FRAME = 2000                                  # pairs of samples under one frame of picture
GEN_MIN, CHECK_MIN = 22.0, 15.0                   # minutes of the two code tasks of an attempt
DATA = ('data/channels.npz', 'data/events.jsonl', 'data/META.json')      # the data files every version has; with the program: one version of the data
DATA_MOST = 256 << 20                             # bytes of one data file that is still handed to the sound's sessions
LOWER = 12.0                                      # dB a master's sound may lie under the checked mix and still be it (in_film)
SILENT_DB = -70.0                                 # a mix that never reaches this peak is silent (kit/soundcheck.py has the same number)
SLIPS = 3                                         # failures of the file system in a row that end the lane
GRACE = 90.0                                      # seconds after the film stopped waiting in which the record of a task that ended in time may still arrive
WAIT = object()                                   # hand_out: no start slot at this moment, come again


def sha(path):
    import evidence
    return evidence.digest(Path(path))


def program_hashes(folder):
    return {p.name: sha(p) for p in sorted(folder.glob('*.py')) if p.is_file() and not p.is_symlink()}


from fileio import read_json_dict as read


from fileio import write_json_line as write


from fileio import is_json_number as number


def bad_config(cfg):
    """A sentence for a setting of the late sound that cannot be meant, or None."""
    cands, wait, minutes, t = cfg.get('sound_cands', 1), cfg.get('sound_wait_min'), cfg['sound_min'], cfg.get('sound_targets')
    if not (isinstance(cands, int) and not isinstance(cands, bool) and 1 <= cands <= 3):
        return 'sound_cands has to be 1, 2 or 3, not %r' % (cands,)
    if wait is not None and not (number(wait) and wait >= 0):
        return 'sound_wait_min has to be a number of minutes, 0 or more, not %r' % (wait,)
    if not (number(minutes) and minutes > 0):
        return 'sound_min has to be more than 0, not %r' % (minutes,)
    judges = cfg.get('sound_judges', 0)
    if not (isinstance(judges, int) and not isinstance(judges, bool) and 0 <= judges <= 6):
        return 'sound_judges has to be a whole number from 0 to 6, not %r' % (judges,)
    if t is None:
        return None
    if not isinstance(t, dict) or set(t) - {'lufs', 'lufs_tol', 'peak_db', 'lra', 'tracks_min'}:
        return 'sound_targets may hold lufs, lufs_tol, peak_db, lra and tracks_min, not %r' % (t,)
    for k in ('lufs', 'lufs_tol', 'peak_db', 'tracks_min'):
        if k in t and not number(t[k]):
            return 'sound_targets.%s has to be a number, not %r' % (k, t[k])
    if 'lra' in t and not (isinstance(t['lra'], list) and len(t['lra']) == 2 and all(number(v) for v in t['lra']) and t['lra'][0] <= t['lra'][1]):
        return 'sound_targets.lra has to be [low, high], not %r' % (t['lra'],)
    if t.get('tracks_min', 1) < 0:
        return 'sound_targets.tracks_min cannot be negative'
    if t.get('lufs_tol', 1) < 0 or t.get('tracks_min', 1) != int(t.get('tracks_min', 1)):
        return 'sound_targets.lufs_tol cannot be negative and tracks_min is a whole number'
    return None


def targets_text(t):
    if not t:
        return 'This scene sets no targets of its own.'
    parts = []
    if 'lufs' in t:
        parts.append('integrated loudness %g LUFS within %g' % (t['lufs'], t.get('lufs_tol', 1)))
    if 'peak_db' in t:
        parts.append('true peak %g dB or under' % t['peak_db'])
    if 'lra' in t:
        parts.append('loudness range %g to %g LU' % tuple(t['lra']))
    if 'tracks_min' in t:
        parts.append('%d tracks or more that can be heard' % t['tracks_min'])
    return 'This scene\'s targets (`in/picture.json` has them, the check reports against them): %s.' % '; '.join(parts)


def setting_values(block):
    """The values a film is made with, from the `settings` block of its contract: {name: default}. The long form
    ({"default": v, "values": [...]}) and the two short ones (a list: its first value; a plain value)."""
    out = {}
    for k, v in (block.items() if isinstance(block, dict) else []):
        out[str(k)] = v.get('default') if isinstance(v, dict) else v[0] if isinstance(v, list) and v else v
    return out


def settings_text(block):
    rows = []
    for k, v in (block.items() if isinstance(block, dict) else []):
        vals = v.get('values') if isinstance(v, dict) else v if isinstance(v, list) else None
        rows.append('`%s` (%s; the film: %s)' % (k, ', '.join(json.dumps(x) for x in vals) if vals else 'any value', json.dumps(setting_values({k: v})[str(k)])))
    return '; '.join(rows)


def tables_text(rows):
    more = lambda r: ''.join('; its array `%s` has the columns %s' % (k, ', '.join(v)) for k, v in (r.get('arrays') or {}).items())
    return '; '.join('`%s` (`in/%s`, %s; columns %s%s%s)' % (r['name'], r['file'], '%d rows' % r['rows'] if r.get('rows') is not None else 'rows not counted',
                                                         ', '.join(r['columns']), more(r), ': ' + r['what'] if r.get('what') else '') for r in rows or [])


def key_of(r):
    return '%s%d' % (r['cand'], r['n'])


def rank(r):
    """The order in which the check takes a usable result: first by what a listener hears at once, named and
    counted by the check (events left without their sound, hits from the other side than their event names,
    loops), then by the number of its findings, the repair before the first pass, the earlier letter. The number
    of sentences alone cannot choose: one may be a word missing in the list, another a hit without a sound."""
    f = (r.get('numbers') or {}).get('faults') or {}
    return tuple(int(f.get(k) or 0) for k in ('events_unheard', 'hits_wrong_side', 'loops')) + (len(r['findings']), -r['n'], r['cand'])


class Sound:
    """The scheduler's hold on the late sound. ns: the scheduler's globals."""

    def __init__(self, ns):
        self.ns = ns
        self.fx = None
        self.foley = None
        self.seats = {}                             # task name -> its folder, for the tasks handed out in this process
        self.results = {}                           # (candidate, pass) -> what became of that attempt
        self.ended = set()                          # candidates with nothing left to wait for
        self.broken = None                          # why the lane cannot go on, if it cannot
        self.slips = 0                              # failures of the file system in a row (guarded)
        self.idle = None                            # why nothing was started (only chosen frames are rendered)
        self.told = set()
        self.posed = {}                             # judge seat -> its question and pictures, put together once per process

    # ------------------------------------------------------------ switches
    def on(self):
        cfg = self.ns['CFG']
        return cfg.get('sound', 'ambience') == 'follow'

    def judges(self):
        """Judge seats per round (config `sound_judges`); 0: the meters decide alone."""
        return int(self.ns['CFG'].get('sound_judges', 0) or 0) if self.on() else 0

    def home(self):
        return self.ns['RUN'] / 'soundlane'

    def say(self, *a):
        if a not in self.told:                      # the pump runs every few seconds: one line per thing that happened
            self.told.add(a)
            self.ns['log']('late sound:', *a)

    def start(self):
        """When the scheduler starts: refuse what cannot be meant or is not made yet. Nothing with "ambience"."""
        cfg = self.ns['CFG']
        mode = cfg.get('sound', 'ambience')
        pin = self.home() / 'options.json'
        library = cfg.get('sound_library')
        if library is not None and library is not False:
            if mode != 'follow' or not isinstance(library, str) or not Path(library).is_absolute():
                raise self.ns['Refused']('sound_library requires sound "follow" and the absolute folder of a CC0 effects pack')
        if mode == 'ambience':
            if pin.exists():
                raise lib.QuestionChanged('the scene already started with sound follow')
            return
        refuse = self.ns['Refused']
        if mode != 'follow':
            raise refuse('config sound is %r: it has to be "ambience" or "follow"' % (mode,))
        for key, what in (('adopt', 'a scene that continues a delivered one (config adopt)'), ('shared', 'a scene of a film')):
            if cfg.get(key):
                raise refuse('config sound "follow" is not made for %s in this version: take "sound": "ambience" there' % what)
        if self.ns['LANES'].on():
            raise refuse('config sound "follow" is not made for a scene with one of the optional lanes (graphics, archive, people) in this version: '
                         'take "sound": "ambience" there')
        if bad_config(cfg):
            raise refuse('config: ' + bad_config(cfg))
        if not (self.ns['KITX'] / 'soundcheck.py').is_file():
            raise refuse('sound "follow" needs soundcheck.py in the selected kit')
        options = dict(sound=mode, candidates=cfg.get('sound_cands', 1), minutes=cfg['sound_min'],
                       wait=cfg.get('sound_wait_min'), targets=cfg.get('sound_targets') or {},
                       mode=cfg['mode'], repair=self.repair_allowed())
        if library:
            from kit import foley
            bank = self.home() / 'in/foley'
            if not all((self.ns['KITX'] / n).is_file() for n in ('foley.py', 'archive/archive.py')):
                raise refuse('sound_library needs foley.py and archive/archive.py in the selected kit')
            try:
                self.foley = foley.catalogue(bank if pin.exists() and bank.exists() else Path(library), DATA_MOST)
            except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as e:
                raise refuse('sound_library: %s' % e) from e
            options['sound_library'] = dict(folder=library, sha256=self.foley['sha256'])
        if self.judges():
            options['judges'] = self.judges()
        if number(cfg.get('sound_wait_min')) and cfg['sound_wait_min'] < self.needs_min():
            self.say('sound_wait_min is %g: the film stops waiting %g minutes after the farm closed, though the sound\'s sessions and tasks may take %g '
                     'minutes by their own limits. A scene cut without its sound stops and says so (leave sound_wait_min out and the film waits as '
                     'long as they may take, and never longer than they do)' % (cfg['sound_wait_min'], cfg['sound_wait_min'], self.needs_min()))
        if pin.exists():
            if read(pin) != options:
                raise lib.QuestionChanged('the sound options changed')
        else:
            for name in ('lead', 'solo'):
                role = self.ns['RUN'] / 's' / name / 'inputs/ROLE'
                if role.exists() and role.read_text().strip() == name:
                    raise lib.QuestionChanged('the picture was requested with ambience')
            pin.parent.mkdir(exist_ok=True)
            write(pin, options)

    def keep_events(self, raw, con):
        """The events of each shot's contract stay in the contract the scheduler keeps, with their kind, side and
        strength, also where no pilot is on: the sound is made from them. raw: the lead's shots under the ids the
        scheduler gave them."""
        if not self.on():
            return
        theirs = {s['id']: s.get('events') for s in raw}
        for e in con['shots']:
            evs = theirs.get(e['id'])
            if not isinstance(evs, list):
                continue
            kept = []
            for v in evs:
                if isinstance(v, dict) and isinstance(v.get('frame'), int) and not isinstance(v.get('frame'), bool) \
                        and 1 <= v['frame'] <= e['frames'] and isinstance(v.get('what'), str) and v['what'].strip():
                    row = dict(frame=v['frame'], what=' '.join(v['what'].split()))
                    for k in ('id', 'kind'):
                        if isinstance(v.get(k), str) and v[k].strip():
                            row[k] = v[k].strip()[:40]
                    for k, lo in (('side', -1.0), ('strength', 0.0)):
                        if number(v.get(k)) and lo <= v[k] <= 1.0:
                            row[k] = float(v[k])
                    kept.append(row)
            if isinstance(e.get('events'), list):   # pilot rows retain their original order
                mine = defaultdict(deque)
                for r in kept:
                    mine[r['frame'], r['what']].append(r)
                for r in e['events']:
                    choices = mine.get((r.get('frame'), r.get('what')))
                    if choices:
                        r.update({k: v for k, v in choices.popleft().items() if k not in r})
            else:
                e['events'] = kept

    # ------------------------------------------------------------ the frozen inputs
    def verify_inputs(self, expected=None):
        inp = self.home() / 'in'
        pin = inp / 'inputs.json'
        actual = {str(p.relative_to(inp)): sha(p) for p in inp.rglob('*') if p.is_file() and p != pin}
        if not actual or read(pin) != actual or (expected and sha(pin) != expected):
            raise lib.QuestionChanged('frozen sound inputs changed')
        for name in ('contracts.json', 'SYNOPSIS.md'):
            source = self.ns['HAND'] / name
            if actual.get(name) != (sha(source) if source.is_file() else None):
                raise lib.QuestionChanged('picture input changed for sound: ' + name)
        if (read(inp / 'picture.json') or {}).get('targets') != (self.ns['CFG'].get('sound_targets') or {}):
            raise lib.QuestionChanged('sound targets changed')

    def inputs(self):
        """RUN/soundlane/in, made once. A restart finds it as it was; the sessions' questions hold its bytes."""
        inp = self.home() / 'in'
        if (inp / 'inputs.json').is_file():
            return inp
        ns = self.ns
        tmp = self.home() / 'in.tmp'
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True)
        con = ns['read_json'](ns['HAND'] / 'contracts.json')
        shutil.copyfile(ns['HAND'] / 'contracts.json', tmp / 'contracts.json')
        if (ns['HAND'] / 'SYNOPSIS.md').is_file():
            shutil.copyfile(ns['HAND'] / 'SYNOPSIS.md', tmp / 'SYNOPSIS.md')
        shots, before = [], 0
        for s in con['shots']:
            f = (self.fx.get('shots') or {}).get(s['id']) or {}
            shots.append(dict(id=s['id'], frames=s['frames'], frames_before=before, first_pair=before * PER_FRAME,
                              start_s=before / 24, end_s=(before + s['frames']) / 24, version=f.get('version'), dir=f.get('dir')))
            before += s['frames']
        data = self.data(tmp, shots)
        events = self.events(tmp, con, shots)
        stills = []
        for s in shots:
            try:
                stills += self.stills(tmp, s)
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
                self.say('no stills of', s['id'], repr(e)[:200])
        cfg = ns['CFG']
        pic = dict(fps=24, frames=before, pairs=before * PER_FRAME, seconds=before / 24, rate=48000, window_ms=20.0,
                   shots=[{k: v for k, v in s.items() if k != 'dir'} for s in shots], data=data, events=events, stills=stills,
                   targets=cfg.get('sound_targets') or {})
        if isinstance(con.get('settings'), dict) and con['settings']:      # a scene with settings: the values this film is made with
            pic['settings'] = setting_values(con['settings'])
        heard = self.recorded(tmp)
        if heard:
            pic['recorded'] = heard
        if self.foley:
            from kit import foley
            foley.freeze(Path(cfg['sound_library']), tmp / 'foley', self.foley['sha256'])
            pic['foley'] = self.foley
        write(tmp / 'picture.json', pic)
        write(tmp / 'inputs.json', {str(p.relative_to(tmp)): sha(p) for p in sorted(tmp.rglob('*')) if p.is_file()})
        os.rename(tmp, inp)
        self.say('inputs frozen:', before, 'frames,', 'data ' + data['state'] + ',', events['count'], 'events from', events['source'] + ',', len(stills), 'sheets of stills')
        return inp

    def recorded(self, dst, most=3):
        """Recorded sound of the real thing, where the reference pack holds some (REF/sound/*.wav or REF/*.wav, each
        under 40 MB): copied to in/ref, for the author to measure and for the sheets to set beside the mix."""
        ref = self.ns.get('REF')
        found = []
        for d in ([Path(ref) / 'sound', Path(ref)] if ref else []):
            found += [p for p in sorted(d.glob('*.wav')) if p.is_file() and not p.is_symlink() and p.stat().st_size < 40 << 20] if d.is_dir() else []
        for p in found[:most]:
            (dst / 'ref').mkdir(exist_ok=True)
            shutil.copyfile(p, dst / 'ref' / p.name)
        return ['ref/' + p.name for p in found[:most]]

    def pin(self):
        """The version of the data this scene chose, {name: sha256}, or None: as the stage that chose wrote it into
        its record (key `data`, there `pin`), else as RUN/data/choice.json has it."""
        run = self.ns['RUN']
        for p, key in ((run / 'stage' / '2-build.json', 'data'), (run / 'stage' / '1-solo.json', 'data'), (run / 'data' / 'choice.json', None)):
            rec = read(p) or {}
            rec = rec.get(key) if key else rec
            if isinstance(rec, dict) and isinstance(rec.get('pin'), dict) and rec['pin']:
                return rec['pin']
        return None

    def data(self, dst, shots):
        """The data the picture moves by, copied when it is the version the scene chose (or when the scene pinned
        none): from the folder of an elected version that has it, else from the set (RUN/set). What it is, is said
        in picture.json: absent, pinned, not pinned, or rejected (it is then left out)."""
        places = [(s['id'], Path(s['dir'])) for s in shots if s.get('dir')] + [('the set', self.ns['SET'])]
        where, base = next(((w, d) for w, d in places if any((d / n).is_file() for n in DATA[:2])), (None, None))
        if base is None:
            return dict(state='absent')
        meta = read(base / 'data' / 'META.json') or {}
        program = meta.get('program') if isinstance(meta.get('program'), str) and Path(meta['program']).name == meta['program'] else 'simulate.py'
        # the whole data folder, not only the three files every one has: a simulation keeps what is too much for
        # events there (kit/soundgrain.py: tables of impacts), and the sound is made from it
        plain = lambda f: f.is_file() and not f.is_symlink()
        files = {str(f.relative_to(base)): f for f in sorted((base / 'data').rglob('*')) if plain(f)} if (base / 'data').is_dir() else {}
        if plain(base / program):
            files[program] = base / program
        pin = self.pin()
        out = dict(state='not pinned', where=where, program=program, provisional=bool(meta.get('provisional')),
                   meta={k: meta[k] for k in ('rate', 't0', 'covers', 'seconds', 'seed', 'channels') if k in meta})
        if pin:
            # the files every version has are of the version or it is another one, as before; more files only where the pin names them
            off = sorted(k for k in set(pin) | (set(files) & set(DATA + (program,))) if k not in files or pin.get(k) != sha(files[k]))
            if off:
                self.say('the data found with %s is not the version this scene chose (%s): it is left out' % (where, ', '.join(off)))
                return dict(out, state='rejected', differs=off)
            out['state'] = 'pinned'
            loose = sorted(k for k in files if k not in pin)
            if loose:                                   # beside the chosen version, not of it
                out['not_pinned'] = loose[:40]
                self.say('files beside the data this scene chose that its pin does not name are left out:', ', '.join(loose[:8]))
            files = {k: f for k, f in files.items() if k in pin}
        # The chosen simulation may include one impact table larger than
        # DATA_MOST. Its entire data folder already passed sim_data_mb.
        limit = max(DATA_MOST, float(self.ns['CFG'].get('sim_data_mb') or 0) * (1 << 20)) if pin else DATA_MOST
        large = sorted(k for k, f in files.items() if f.stat().st_size > (limit if k.startswith('data/') else DATA_MOST))
        if any(k in files for k in large):
            out['too_large'] = [k for k in large if k in files]
            self.say('oversized data files are left out:', ', '.join(out['too_large'][:8]))
            files = {k: f for k, f in files.items() if k not in large}
        for rel, p in files.items():
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst / rel)
        if any(k not in DATA and k != program for k in files):
            out['files'] = sorted(files)                # more than the three files and the program: said, with the tables among them
        tabs = self.tables(dst)
        if tabs:
            out['tables'] = tabs
        return out

    def tables(self, dst):
        """The tables of impacts among the copied data, as picture.json lists them. Which files are one is asked of
        kit/soundgrain.py, the file the sessions read them by (compiled from its text: importing it would leave a
        cache file in the kit)."""
        rows = []
        try:
            src = lib.KIT / 'soundgrain.py'
            ns = {'__name__': 'soundgrain'}
            exec(compile(src.read_text(), str(src), 'exec'), ns)
            found = ns['tables'](dst / 'data') if (dst / 'data').is_dir() else {}
        except Exception as e:
            self.say('the tables of impacts in the data could not be listed (%s: %s)' % (type(e).__name__, str(e)[:200]))
            found = {}
        for name, m in found.items():
            row = dict(name=name, file='data/' + m['file'], columns=m['columns'], rows=m['rows'], what=str(m.get('what') or '')[:200])
            if m.get('arrays'):
                row['arrays'] = m['arrays']
            rows.append(row)
        return rows

    def shot_events(self, s, c):
        """The events of one shot: as the contract of its elected version has them, where that version keeps its
        contract (the picture was made from that one, whatever was written into the handed contract since)."""
        mine = c.get('events') if isinstance(c.get('events'), list) else []
        own = read(Path(s['dir']) / 'contracts.json') if s.get('dir') else None
        row = next((x for x in (own or {}).get('shots') or [] if isinstance(x, dict) and x.get('id') == s['id']), None)
        if row is None or (row.get('events') or []) == mine:
            return mine
        self.say('the events of', s['id'], 'in the handed contract are not the ones its elected version was made with: the version\'s own are used')
        return row['events'] if isinstance(row.get('events'), list) else []

    def events(self, dst, con, shots):
        """in/events.jsonl: the events the sound is checked against, on the scene's clock. The events of the shots'
        contracts (frame f of a shot with B frames before it is at (B + f - 1) / 24 s); where the scene has data,
        the data's events, and after them the contract's events of the kinds the data does not have (what the
        picture shows and the simulation does not know: a lamp that clicks on). Both are on the one clock, and
        in a file of both every row says where it is from ("source": "data" or "contract"); a file of the data's
        rows alone is the data's file as it is. Of a kind both name, the data's rows are the ones: the lead's
        plan of a moment the simulation decides would be asked for twice."""
        evs = []
        for s, c in zip(shots, con['shots']):
            for v in self.shot_events(s, c):
                if isinstance(v, dict) and isinstance(v.get('frame'), int):
                    e = dict(t=round((s['frames_before'] + v['frame'] - 1) / 24, 6), kind=str(v.get('kind') or 'event'), shot=s['id'], frame=v['frame'], what=v.get('what'))
                    e.update({k: v[k] for k in ('id', 'side', 'strength') if k in v})
                    evs.append(e)
        evs.sort(key=lambda e: e['t'])
        more = 0
        if (dst / 'data' / 'events.jsonl').is_file():
            text = (dst / 'data' / 'events.jsonl').read_text()
            rows, source, marked = [], 'data', []
            for line in text.splitlines():
                try:
                    row = json.loads(line)
                    rows.append(row['kind'])
                    marked.append(json.dumps(dict(row, source=row.get('source', 'data'))))
                except (ValueError, KeyError, TypeError, AttributeError):
                    marked.append(line)             # a line that is no event stays as written: the check says what it could not read
            have = set(map(str, rows))
            mine = [dict(e, source='contract') for e in evs if e['kind'] not in have]
            if mine:                                # the data's rows first, the contract's after them, each with its source
                (dst / 'events.jsonl').write_text(''.join(x + '\n' for x in marked + [json.dumps(e) for e in mine]))
                rows, source, more = rows + [e['kind'] for e in mine], 'data and contract', len(mine)
            else:
                shutil.copyfile(dst / 'data' / 'events.jsonl', dst / 'events.jsonl')
        else:
            (dst / 'events.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in evs))
            rows, source = [e['kind'] for e in evs], 'contract' if evs else 'none'
        out = dict(source=source, count=len(rows), kinds={k: rows.count(k) for k in sorted(set(map(str, rows)))})
        return dict(out, from_contract=more) if more else out

    def stills(self, dst, s, every=48, tiles=4, width=480):
        """Small pictures of one shot's elected version, none of them rendered for this. Where the lock made a reel
        (check/reel.json): the reel's own sheets for sessions as they are, or, for a reel without sheets, one
        sheet of four frames for every two seconds. Only files whose SHA-256 is the one reel.json names are taken.
        Without a reel: the lock's own small stills. Returns the list for picture.json: file, shot, frames, seconds."""
        out, d = [], Path(s['dir']) if s.get('dir') else None
        if d is None:
            return out
        ck = d / 'check'
        reel = read(ck / 'reel.json') or {}
        known = reel.get('sha256') if isinstance(reel.get('sha256'), dict) else None
        good = lambda rel: (ck / rel).is_file() and not (ck / rel).is_symlink() and (ck / rel).stat().st_size < 8 << 20 \
            and known is not None and known.get(rel) == sha(ck / rel)
        when = lambda frames: [round((s['frames_before'] + f - 1) / 24, 3) for f in frames]
        (dst / 'stills').mkdir(exist_ok=True)
        sheets = reel.get('sheets') if isinstance(reel.get('sheets'), dict) else {}
        parts = sorted(n for n in sheets if n.startswith('part')) or [n for n in sheets if n == 'sheet.jpg']
        for name in parts:
            frames = [f for f in (sheets[name] or {}).get('frames') or [] if isinstance(f, int)]
            if frames and good('reel/' + name):
                rel = 'stills/%s_%s' % (s['id'], name)
                shutil.copyfile(ck / 'reel' / name, dst / rel)
                out.append(dict(file=rel, shot=s['id'], frames=frames, seconds=when(frames),
                                order='rows of four, left to right, top row first; each picture has its frame number in a corner'))
        if out:
            return out
        have = sorted(f for f in reel.get('frames') or [] if isinstance(f, int) and good('reel/f%04d.jpg' % f))
        if not have:
            for name in ('strip.png', 'mid_small.jpg'):
                if (ck / name).is_file() and (ck / name).stat().st_size < 8 << 20:
                    shutil.copyfile(ck / name, dst / 'stills' / ('%s_%s' % (s['id'], name)))
                    proofs = (read(ck / 'check.json') or {}).get('proofs') or {}
                    frames = (proofs.get(name) or {}).get('frames') if name == 'strip.png' else [(1 + s['frames']) // 2]
                    item = dict(file='stills/%s_%s' % (s['id'], name), shot=s['id'], what='a still of the lock (%s)' % name)
                    if frames:
                        item.update(frames=frames, seconds=when(frames), order='left to right, top row first')
                    else:
                        item['what'] += ', no frame numbers'
                    out.append(item)
            return out
        for i, a in enumerate(range(1, s['frames'] + 1, every)):
            wanted = [a + j * every // tiles for j in range(tiles) if a + j * every // tiles <= s['frames']]
            picks = sorted({min(have, key=lambda f: abs(f - w)) for w in wanted})
            picks += [picks[-1]] * (tiles - len(picks))                            # a sheet is always four tiles: the last one again
            rel = 'stills/%s_sheet_%02d.jpg' % (s['id'], i + 1)
            cmd = [str(self.ns['FF']), '-v', 'error', '-y', '-threads', '1']
            for f in picks:
                cmd += ['-i', str(ck / 'reel' / ('f%04d.jpg' % f))]
            graph = ';'.join('[%d]scale=%d:-2[v%d]' % (j, width, j) for j in range(tiles))
            graph += ';' + ''.join('[v%d]' % j for j in range(tiles)) + 'xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0'
            subprocess.run(cmd + ['-filter_complex', graph, '-frames:v', '1', '-q:v', '5', str(dst / rel)], check=True, timeout=120,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            out.append(dict(file=rel, shot=s['id'], frames=picks, seconds=when(picks), order='left to right, top row first'))
        return out

    # ------------------------------------------------------------ seats and tasks
    def repair_allowed(self):
        """One repair where this run gives its sessions extra passes: the switch of the seat a sound author gets."""
        cfg = self.ns['CFG']
        if self.judges():
            return True                             # a scene that asks judges wants their notes acted on
        if cfg['nolimit']:
            return int(cfg['review_passes']) > 0
        try:
            kind = lib.seat('codex', author=True)
        except TypeError:                           # a lib whose seat() knows no authors yet
            kind = lib.seat('codex')
        return int(cfg.get('claude_topup', 2) if kind == 'claude' else cfg.get('topup') or 0) > 0

    def author_minutes(self):
        m = float(self.ns['CFG']['sound_min'])
        return round(m * 0.7, 2) if self.repair_allowed() else m        # the repair gets what the author leaves of sound_min

    def text(self, again=''):
        ns = self.ns
        pic = read(self.inputs() / 'picture.json')
        con = ns['read_json'](self.inputs() / 'contracts.json')     # the frozen copy: what the sessions of this sound were given
        tl, secs = ns['timeline'](con['shots'])
        t = ns['scene'](team=ns['CFG']['mode'] != 'solo') + ns['role'](
            'SOUND_FOLLOW.md', SOUND_MIN='%g' % self.author_minutes(), SECONDS='%.3f' % secs, TIMELINE=tl, FRAMES=pic['frames'],
            PAIRS=pic['pairs'], TARGETS=targets_text(pic['targets']), AGAIN=again, SETTINGS=settings_text(con.get('settings')),
            TABLES=tables_text((pic.get('data') or {}).get('tables')))
        # Each paragraph belongs only to a scene with the inputs it describes.
        for tag, keep in (('FOLEY', bool(pic.get('foley'))), ('NOFOLEY', not pic.get('foley')),
                          ('SOUNDSET', bool(pic.get('settings'))), ('SOUNDDATA', (pic.get('data') or {}).get('state') in ('pinned', 'not pinned')),
                          ('SOUNDBOTH', bool((pic.get('events') or {}).get('from_contract'))),
                          ('SOUNDREF', bool(pic.get('recorded'))), ('SOUNDTABLE', bool((pic.get('data') or {}).get('tables')))):
            t = lib.cut(t, tag, keep=keep)
        return t

    def in_time(self, name, minutes):
        """May the session `name` still be started? Not when it could not end before the film stops waiting. One that
        is in the journal was started before a restart and is gone on with, whatever the clock says now."""
        cut = self.cutoff()
        return (self.ns['RUN'] / 'tasks' / (name + '.json')).exists() or cut is None or time.time() + 60 * minutes + 120 <= cut

    def hand_out(self, name, make, session=True):
        """Create and hand out one seat, once per process (a restart repeats the same calls and gets the same seat).
        No session home left: said once and never passed on (sound is optional). The author is tried again at the
        next step, a repair is given up. A session needs a start slot (lib.pace would sleep until it has one, and
        the farm's poll loop with it): here one try, and WAIT when another start has the slot of this moment."""
        if name not in self.seats:
            cut = self.cutoff()
            if cut is not None and time.time() >= cut and not (lib.C.Q / 'done' / (name + '.json')).is_file():
                return None                         # only replay completed tasks after the wait
            fresh = session and not (self.ns['RUN'] / 'tasks' / (name + '.json')).exists()
            if fresh and not lib.slot():
                return WAIT
            lib.C.paced = fresh                     # submit() does not take a second slot
            try:
                self.seats[name] = make()
            except lib.NoHome as e:
                self.say('no session home for', name, 'yet:', str(e)[:120])
                return None
            finally:
                lib.C.paced = False
        return self.seats[name]

    def author(self, c):
        """The seat of candidate c: its folder, None while there is no home for it, False when it is too late for one."""
        if 'sndf_' + c not in self.seats and not self.in_time('sndf_' + c, self.author_minutes()):
            return False

        def make():
            d = self.ns['session']('sndf_' + c, self.text(), 'soundfollow ' + c, files=[(self.inputs(), 'in')], warm=False)
            self.ns['prod']('sndf_' + c, d, self.author_minutes(), ngpu=0, plain=True,
                            ro=['%s:in' % self.inputs()], defer_if_busy=True, submit_before=self.cutoff())
            return d
        return self.hand_out('sndf_' + c, make)

    def done(self, name):
        """The record of a task's end, or None while it runs. A task nobody ended three minutes after its last
        moment counts as lost, as lib.wait counts it; this never sleeps."""
        rec = lib.read_json(lib.C.Q / 'done' / (name + '.json'))
        if rec is not None:
            if rec.get('question') != lib.C.SUB[name]['question']:
                raise lib.QuestionChanged('wrong result: ' + name)
            return rec
        if time.time() > lib._hard(name) + 180:
            return lib.finish_lost(name, time.time())
        return None

    def attempt(self, c, n, sd):
        """One program through its two code tasks. Returns what became of it, or None while a task runs."""
        if (c, n) in self.results:
            return self.results[(c, n)]
        ns, ev, tag = self.ns, self.ns['evidence'], '%s%d' % (c, n)
        res = dict(cand=c, n=n, usable=False, failures=[], findings=[], session=sd.name)
        prog = ev.admit(sd, lambda out: out if (out / 'sound.py').is_file() else None)
        if prog is None:
            return self.result(res, 'the session handed in no out/sound.py that could be admitted')
        gd = self.hand_out('sndgen_' + tag, lambda: ns['code_task'](
            'sndgen_' + tag, [(p, 'out/' + p.name) for p in sorted(prog.glob('*.py'))] + [(self.inputs(), 'in')],
            'cd ~/work && %s && %s ~/kit/soundcheck.py twice out/sound.py > gen.log 2>&1' % (ENV, PY), ngpu=0, minutes=GEN_MIN, submit_before=self.cutoff()), session=False)
        if gd is None:
            return None
        rec = self.done('sndgen_' + tag)
        if rec is None:
            return None
        gen = ev.admit(gd, lambda out: out)
        receipt = read(gen / 'check' / 'receipt.json') if gen else None
        if not receipt or not receipt.get('repeatable'):
            why = (receipt or {}).get('error') or ('two runs of sound.py do not write the same bytes: %s differ' % ', '.join((receipt or {}).get('differ', [])[:8])
                                                 if receipt and receipt.get('ran') else 'the run of sound.py left no receipt (the task ended with %s)' % rec.get('rc'))
            return self.result(res, why)
        cd = self.hand_out('sndchk_' + tag, lambda: ns['code_task'](
            'sndchk_' + tag, [(self.inputs(), 'in'), (gen / 'check' / 'receipt.json', 'gen_receipt.json')],
            'cd ~/work && %s && mkdir -p out && %s ~/kit/soundcheck.py sound --receipt gen_receipt.json --seal out/check/receipt.json '
            '--json out/check.json --sheets out/sheets > check.log 2>&1' % (ENV, PY), ngpu=0, minutes=CHECK_MIN,
            ro=['%s:sound' % gen], submit_before=self.cutoff()), session=False)
        if cd is None:
            return None
        rec = self.done('sndchk_' + tag)
        if rec is None:
            return None
        chk = ev.admit(cd, lambda out: out)
        rep, seal = (read(chk / 'check.json'), read(chk / 'check' / 'receipt.json')) if chk else (None, None)
        if not rep or not seal:
            return self.result(res, 'the check left no report (the task ended with %s)' % rec.get('rc'))
        res.update(gen=str(gen), check=str(chk / 'check.json'), files=seal.get('files') or {}, check_sha=seal.get('check'), ended=rec.get('end'),
                   failures=list(rep.get('failures') or []), findings=list(rep.get('findings') or []))
        done = lib.C.Q / 'done' / ('sndchk_%s.json' % tag)
        res['seen'] = done.stat().st_mtime if done.is_file() else rec.get('end')      # when the record of that end arrived
        if seal.get('sheets'):
            res['sheets'] = seal['sheets']          # the pictures the check drew, with their SHA-256
        res['program'] = receipt.get('program') or {}
        if 'sound.py' not in res['program'] or res['program'] != program_hashes(gen):
            raise lib.QuestionChanged('generated sound program changed')
        why = self.sealed(res, receipt)
        if why:
            return self.result(res, why)
        if self.foley and rep.get('ok') and 'foley' not in rep:
            return self.result(res, 'no check of recorded sound from the selected kit')
        if (rep.get('mix') or {}).get('digital_silence'):
            return self.result(res, 'the measured mix is entirely silent')
        peak = (rep.get('mix') or {}).get('peak_db')
        if number(peak) and peak < SILENT_DB:       # what the check itself calls silent: nobody hears it, so it is no sound of the film
            return self.result(res, 'the measured mix is silent: it never reaches %g dB (its peak is %.1f dB)' % (SILENT_DB, peak))
        res['usable'] = bool(rep.get('ok')) and not res['failures']
        res['numbers'] = dict({k: (rep.get('mix') or {}).get(k) for k in ('lufs', 'lra', 'peak_db', 'true_peak_db')}, **(rep.get('counts') or {}))
        if isinstance(rep.get('faults'), dict):
            res['numbers']['faults'] = rep['faults']     # what the choice goes by first (rank)
        return self.result(res, None)

    def sealed(self, res, receipt=None):
        """Are the files still the ones that were measured? Hashes computed again; a sentence when not."""
        if not res.get('files') or 'ambience.wav' not in res['files']:
            return 'the check sealed no mix'
        if receipt is not None and receipt.get('files') != res['files']:
            return 'the check measured other files than the two runs wrote'
        self.verify_inputs()
        if sha(self.inputs() / 'inputs.json') != (read(Path(res['check']).parent / 'check' / 'receipt.json') or {}).get('inputs'):
            return 'the check read other inputs than the frozen ones'
        if not Path(res['check']).is_file() or sha(res['check']) != res['check_sha']:
            return 'the report of the check was changed after it was sealed'
        off = [rel for rel, h in sorted(res['files'].items()) if not (Path(res['gen']) / rel).is_file() or sha(Path(res['gen']) / rel) != h]
        return 'files were changed after they were measured: %s' % ', '.join(off[:6]) if off else None

    def result(self, res, why):
        if why:
            res.update(usable=False, state=why)
            res['failures'] = [why] + [f for f in res['failures'] if f != why]
        else:
            res['state'] = 'measured'
        self.results[(res['cand'], res['n'])] = res
        self.say('take %s%d:' % (res['cand'], res['n']), 'usable' if res['usable'] else 'not usable', '(%d failures, %d findings)' % (len(res['failures']), len(res['findings'])), why or '')
        write(self.home() / ('take_%s%d.json' % (res['cand'], res['n'])), res)
        return res

    def repair(self, c, first, arec, notes=()):
        """The seat of the one repair, or None when there is none: nothing to put right, no extra passes in this
        run, too little of sound_min left, or too little time before the film stops waiting. WAIT: no start slot
        now. notes: what the judges wrote for this author; they come before the check's sentences."""
        name = 'sndfix_' + c
        journal = self.ns['RUN'] / 'tasks' / (name + '.json')
        sentences = first['failures'] + first['findings']
        if notes:
            sentences = (['(judges who saw pictures of this sound, the spectrogram of every track with its events, wrote:)'] + list(notes)
                         + (['(and the check found:)'] + sentences if sentences else []))
        cfg = self.ns['CFG']
        used = (arec['end'] - arec['start']) / 60 if number(arec.get('end')) and number(arec.get('start')) else self.author_minutes()
        minutes = round(max(float(cfg['sound_min']) - used, 0.3 * float(cfg['sound_min'])), 2)
        if not journal.exists() and (not sentences or not self.repair_allowed() or not self.in_time(name, minutes)):
            return None                             # (a repair that was started is gone on with after a restart)
        prog = self.ns['evidence'].admit(self.seats['sndf_' + c], lambda out: out)

        def make():
            again = lib.fill((self.ns['ROLES'] / 'SOUND_AGAIN.md').read_text(), FINDINGS='\n'.join('- ' + s for s in sentences), FIX_MIN='%g' % minutes)
            files = [(self.inputs(), 'in')] + [(p, 'out/' + p.name) for p in (sorted(prog.glob('*.py')) if prog else [])]
            if first.get('check') and Path(first['check']).is_file():
                files.append((Path(first['check']), 'first/check.json'))
            d = self.ns['session'](name, self.text(again), 'soundfix ' + c, files=files, warm=False)
            self.ns['prod'](name, d, minutes, ngpu=0, plain=True, ro=['%s:in' % self.inputs()], defer_if_busy=True, submit_before=self.cutoff())
            return d
        return self.hand_out(name, make)

    def advance(self, c):
        """Move one candidate as far as it goes without waiting. True when it has ended."""
        sd = self.author(c)
        if sd is WAIT:
            return False
        if sd is False:
            if (c, 1) not in self.results:
                self.result(dict(cand=c, n=1, usable=False, failures=[], findings=[], session=None),
                            'no sound session could be started in time to end before the film stops waiting')
            return True
        if sd is None:
            return False
        arec = self.done('sndf_' + c)
        if arec is None:
            return False
        first = self.attempt(c, 1, sd)
        if first is None:
            return False
        if self.judges() and first['usable'] and first.get('sheets'):
            return True                             # its one repair is the one the judges' notes ask for (judging)
        fd = self.repair(c, first, arec)
        if fd is WAIT:
            return False
        if fd is None:
            return True
        if self.done('sndfix_' + c) is None:
            return False
        return self.attempt(c, 2, fd) is not None

    # ------------------------------------------------------------ the pump, the clock, the decision
    def guarded(self, fn, *a):
        """Run a step of the lane. What says that an input changed, or that the scheduler must stop, goes on up;
        anything else ends the lane with its reason: the film is cut without it. A file system that fails once
        often works the next time: after an OSError the step is tried again at the next look, and only the third
        failure in a row ends the lane (a step does the same calls again, as after a restart)."""
        try:
            got = fn(*a)
            self.slips = 0
            return got
        except (lib.QuestionChanged, lib.release.Mismatch, self.ns['Refused']):
            raise
        except Exception as e:
            self.slips = self.slips + 1 if isinstance(e, OSError) else SLIPS
            if self.slips < SLIPS:
                return self.say('a step of the late sound failed and is tried again (%d of %d): %r' % (self.slips, SLIPS - 1, e))
            self.broken = 'the late sound stopped: %r' % (e,)
            self.say(self.broken[:300])
            return None

    def begin(self, fx):
        """The shots are final and the farm is open: freeze the inputs and hand out the sessions. Called again
        after a restart, and when the farm's record was already there: the same calls, the same seats."""
        if not self.on() or self.broken:
            return
        if (self.ns['FARM'] / 'closed').is_file():
            self.guarded(self.closed)               # a farm that closed before this process: that first close is the one that counts
        dec = self.decision()
        if (self.home() / 'in').exists() or (dec or {}).get('inputs'):
            self.verify_inputs((dec or {}).get('inputs'))
        if dec:
            if dec['take']:
                self.verify_program(dec['take'])
            # A committed stage will bypass settle(). Check both archives before accepting that shortcut.
            previous = (read(self.ns['RUN'] / 'stage/7-film.json') or {}).get('sound_follow') or {}
            if previous.get('state') == 'published':
                self.verify_delivery(dec)
            return
        plan = read(self.ns['FARM'] / 'plan.json') or {}
        if any(g.get('pick') for g in plan.get('groups', [])):
            self.idle = 'only chosen frames are rendered: no clip is cut, so no sound is made'
            return self.say(self.idle)
        self.fx = fx
        self.guarded(self.pump)

    def pump(self):
        self.home().mkdir(exist_ok=True)
        cfg = self.ns['CFG']
        if (self.ns['RUN'] / 'sound').exists() and not (self.home() / 'in' / 'inputs.json').exists():
            self.aside()                            # a sound from before (another mode, a redo that kept it) is not this picture's
        for c in 'abc'[:cfg.get('sound_cands', 1)]:
            try:
                if c not in self.ended and self.advance(c):
                    self.ended.add(c)
            except lib.StartBusy:
                continue                            # the pool's session start slot is taken, retry next poll
        if len(self.ended) == cfg.get('sound_cands', 1):
            if self.judges() and not self.judging():
                return                              # the judges' round, the repair they ask for or their second round is still out
            self.decide('every sound session and its checks have ended' + (', and the judges\' rounds' if self.judges() else ''))

    # ------------------------------------------------------------ judges who see the sound
    def firsts(self):
        """The usable first versions that have their pictures: what the first round of judges is shown."""
        return [r for (c, n), r in sorted(self.results.items()) if n == 1 and r['usable'] and r.get('sheets')]

    def pictures(self, takes, order):
        """The pictures of one seat: of each take, in the seat's own order, the mix against the frames, up to three
        sheets of tracks and the sheet with recorded sound. Only files whose SHA-256 is the one the check sealed."""
        pics = []
        for j, k in enumerate(order):
            r = takes[k]
            d = Path(r['check']).parent / 'sheets'
            names = ['mix.png'] + sorted(n for n in r['sheets'] if n.startswith('tracks_'))[:3] + ['ref.png']
            pics += [(d / n, 'C%d_%s' % (j + 1, n)) for n in names if n in r['sheets'] and (d / n).is_file() and sha(d / n) == r['sheets'][n]]
        return pics

    def table(self, r):
        """What the meters found of one take, in lines a judge can read beside its pictures."""
        rep = read(r['check']) or {}
        drawn = read(Path(r['check']).parent / 'sheets' / 'sheets.json') or {}
        m, c = rep.get('mix') or {}, rep.get('counts') or {}
        rows = ['the mix: %s LUFS, loudness range %s LU, true peak %s dB; %s tracks, %s of them can be heard, %s without a named cause'
                % (m.get('lufs'), m.get('lra'), m.get('true_peak_db'), c.get('tracks'), c.get('heard'), c.get('without_a_named_cause'))]
        for name, t in sorted(((rep.get('events') or {}).get('tracks') or {}).items()):
            for kind, k in t.get('kinds', {}).items():
                lag = k.get('lag_ms') or {}
                rows.append('track %s, events %r: %s of %s have their start (lag %s ms in the middle, %s ms at worst); side right for %s; %s starts without an event; '
                            '%s of its energy lies outside its events' % (name, kind, k.get('matched'), k.get('events'), lag.get('median'), lag.get('worst'),
                                                                         '%s of %s' % tuple(k['side_agrees']) if k.get('side_agrees') else 'none that names one',
                                                                         t.get('extra_onsets'), t.get('energy_outside')))
        for t in rep.get('tracks') or []:
            for f in t.get('follows') or []:
                if f.get('found') and f.get('table'):
                    rows.append('track %s: its level goes with the number of impacts in table %s by %s (1 together, 0 not at all); where the table has no '
                                'impact (%s s) its level is %s dB against the rest' % (t.get('name'), f['table'], f.get('with_rate'), f.get('empty_s'),
                                                                                    f.get('level_where_empty_db')))
                elif f.get('found'):
                    rows.append('track %s: its level goes with channel %s by %s (1 together, 0 not at all), with how fast it changes by %s'
                                % (t.get('name'), f.get('channel'), f.get('with_value'), f.get('with_change')))
        for name, ln in sorted((drawn.get('lines') or {}).items()):
            if ln.get('found'):
                rows.append('track %s: %s of its energy lies on the pitch that channel %s predicts' % (name, ln.get('on_line'), ln.get('channel')))
        if self.foley:
            rows += rep.get('foley') or []
        rows += ['the check says: ' + f for f in (rep.get('findings') or [])[:12]]
        return rows

    def question(self, rnd, takes, order):
        """The text of one judge seat. The candidates carry numbers in the seat's own order: no seat knows whose is whose."""
        ns = self.ns
        evs = []
        for line in (self.inputs() / 'events.jsonl').read_text().splitlines()[:80]:
            try:
                e = json.loads(line)
                evs.append('- %.3f s: %s%s%s%s' % (e['t'], e.get('kind'), ', side %+.1f' % e['side'] if number(e.get('side')) else '',
                                                    ', strength %.1f' % e['strength'] if number(e.get('strength')) else '', ' (%s)' % str(e['what'])[:80] if e.get('what') else ''))
            except (ValueError, KeyError, TypeError):
                pass
        tables = '\n\n'.join('Candidate %d:\n' % (j + 1) + '\n'.join('- ' + x for x in self.table(takes[k])) for j, k in enumerate(order))
        syn = self.inputs() / 'SYNOPSIS.md'
        place = syn.read_text(errors='replace').strip()[:1500] if syn.is_file() else ''
        cands = ('There is one candidate. Its pictures are named `C1_...`.' if len(order) == 1 else
                 ('There are %d candidates, each by another author' if rnd == 1 else 'There are %d versions of one author\'s sound, one made after notes on the other') % len(order)
                 + '. Their pictures are named `C1_...` to `C%d_...`. You are not told which is whose.' % len(order))
        return ns['jprompt']('SOUNDJ.md', CANDS=cands, EVENTS='\n'.join(evs) or '(the scene names no events)', TABLES=tables,
                             PLACE=place or '(the scene has no synopsis)', PICKS=' or '.join(str(j + 1) for j in range(len(order))))

    def panel(self, rnd, rows, final=False):
        """One round of judge seats over these takes. Returns None while a seat is still out; else what the round
        gave: the votes, the take most seats picked (a draw: the one with fewer findings of the check), the notes
        for each take, and every seat with what became of it. final: the film stops waiting now; nobody is asked
        any more, and a seat that has not answered is left out and named. Written down once it is closed."""
        done = read(self.home() / ('panel%d.json' % rnd))
        if done:
            return done
        cfg, cut = self.ns['CFG'], self.cutoff()
        takes = {key_of(r): r for r in rows}
        keys = sorted(takes)
        minutes = float(cfg.get('judge_min', 6))
        seats, out_still = {}, False
        votes, notes = {k: 0 for k in keys}, {k: [] for k in keys}
        for i in range(self.judges()):
            name = 'sndj%d_%d' % (rnd, i)
            order = keys[i % len(keys):] + keys[:i % len(keys)]
            model = 'claude' if cfg.get('fable') and i % 2 else 'codex'
            seat = seats[name] = dict(order=order, model=model, state=None)
            asked = name in self.seats or (self.ns['RUN'] / 'tasks' / (name + '.json')).exists()
            if final and not asked:
                seat['state'] = 'not asked: the film had stopped waiting'
                continue
            if not asked and not self.in_time(name, minutes):
                seat['state'] = 'not asked: it could not have answered before the film stops waiting'
                continue
            if name not in self.posed:
                self.posed[name] = (self.question(rnd, takes, order), self.pictures(takes, order))
            prompt, pics = self.posed[name]
            if not pics:
                seat['state'] = 'not asked: no picture of the sound could be used'
                continue
            (self.home() / 'seats').mkdir(parents=True, exist_ok=True)      # which take a seat sees under which number: the seat is not told
            if not (self.home() / 'seats' / (name + '.json')).exists():
                write(self.home() / 'seats' / (name + '.json'), dict(order=order, model=model, pictures=[n for _, n in pics]))
            d = self.hand_out(name, lambda: lib.judge(name, prompt, pics, 'soundj_schema.json', minutes=minutes, model=model, advisory=True))
            if d is WAIT:
                out_still = True
                continue
            if d is None:
                seat['state'] = 'not asked: no session home for it'
                continue
            rec = self.done(name)
            if rec is None:
                out_still = True
                seat['state'] = 'had not answered when the film stopped waiting: left out'
                continue
            seat['ended'] = rec.get('end')
            if cut is not None and (rec.get('end') or 0) > cut:
                seat['state'] = 'answered after the film had stopped waiting: left out'
                continue
            ans = lib.ballot(name, prompt, pics, 'soundj_schema.json', model)
            if not ans or not 1 <= ans.get('pick', 0) <= len(order):
                seat['state'] = 'no answer that can be counted' if not ans else 'picked a candidate that is not there'
                continue
            pick = order[ans['pick'] - 1]
            votes[pick] += 1
            notes[pick] += [str(x).strip()[:400] for x in ans.get('repair') or [] if str(x).strip()][:6]
            seat.update(state='answered', pick=pick, answer={k: v for k, v in ans.items() if k != 'repair'}, notes=len(ans.get('repair') or []))
        if out_still and not final:
            return None
        top = max(votes.values()) if votes else 0
        pick = min((k for k in keys if votes[k] == top), key=lambda k: rank(takes[k])) if top else None
        res = dict(round=rnd, takes=keys, votes=votes, pick=pick, notes={k: list(dict.fromkeys(v))[:12] for k, v in notes.items()}, seats=seats, closed=time.time())
        write(self.home() / ('panel%d.json' % rnd), res)
        self.say('judges, round %d:' % rnd, json.dumps(votes, sort_keys=True), 'pick', pick, '; '.join('%s %s' % (n, v['state']) for n, v in seats.items() if v['state'] != 'answered'))
        return res

    def judging(self, final=False):
        """With judges, what follows the first versions: one round over them, the one repair of the author whose
        sound was picked (with the judges' notes and the check's sentences), and a second round between that
        author's two versions. True when nothing of it is left to wait for. final: close what is open, start nothing."""
        firsts = self.firsts()
        if not firsts:
            return True
        one = self.panel(1, firsts, final)
        if one is None:
            return False
        win = next((r for r in firsts if key_of(r) == one['pick']), None) or min(firsts, key=lambda r: (len(r['findings']), r['cand']))
        c = win['cand']
        if (c, 2) not in self.results:
            if final:
                return True
            fd = self.repair(c, win, self.done('sndf_' + c) or {}, one['notes'].get(key_of(win)) or [])
            if fd is WAIT:
                return False
            if fd is None:
                return True
            if self.done('sndfix_' + c) is None or self.attempt(c, 2, fd) is None:
                return False
        second = self.results[(c, 2)]
        if not second['usable'] or not second.get('sheets'):
            return True
        return self.panel(2, [win, second], final) is not None

    def judged(self, good):
        """The take to cut in where judges were asked, and what the record says of the judging. The second round
        decides between the two versions of the picked author; without it the check does (fewer findings, the
        repair when level); without any judgement in time the check decides among all, as with no judges."""
        self.judging(final=True)                    # nobody is asked any more: what is there is counted
        by = {key_of(r): r for r in good}
        measured = lambda rows: min(rows, key=rank)
        one, two = read(self.home() / 'panel1.json'), read(self.home() / 'panel2.json')
        note = dict(seats=self.judges(), round1=one, round2=two)
        c = one['pick'][0] if one and one.get('pick') else None
        pair = [by[k] for k in (str(c) + '1', str(c) + '2') if k in by]
        if two and two.get('pick') in by:
            return by[two['pick']], dict(note, how='judges chose the candidate, and then between its first version and its repair')
        if pair:
            return measured(pair), dict(note, how='judges chose the candidate; ' + (
                'between its two versions the check decided (no judgement of the second round in time)' if len(pair) > 1 else 'it has one version that counts'))
        if c:
            return measured(good), dict(note, how='the candidate the judges chose has no version that was measured in time: the check decided among the others')
        return measured(good), dict(note, how='no judgement that could be counted in time: the check decided alone')

    def step(self):
        """From the farm's poll loop: move what can move. Never waits, never raises for the sound's own troubles."""
        if self.on() and self.fx is not None and not self.broken and not self.idle and not self.decision():
            self.guarded(self.pump)

    def closed(self):
        """The farm has closed. The first time this happens is written down once and kept."""
        if not self.on():
            return None
        p = self.home() / 'closed'
        if not p.is_file():
            self.home().mkdir(exist_ok=True)
            farm = self.ns['FARM'] / 'closed'           # (a film that is made again without its farm waits from now)
            stamp = lib.read_stamp(farm) if farm.is_file() and not self.again() else time.time()
            tmp = Path(str(p) + '.tmp%d' % os.getpid())
            tmp.write_text(repr(float(stamp)))
            os.replace(tmp, p)
        return float(p.read_text())

    def again(self):
        """redo.py --from 7-film left RUN/soundlane/again: the film is made again from the frames that are there, and
        its sound has no farm to be made beside."""
        return (self.home() / 'again').is_file()

    def needs_min(self):
        """The most minutes the sound may take by the limits of its own seats and tasks: a candidate's sessions
        (sound_min in all), the two code tasks of each of its two attempts, the judges' two rounds where there are
        judges, and ten minutes for what lies between them."""
        cfg = self.ns['CFG']
        return float(cfg['sound_min']) + 2 * (GEN_MIN + CHECK_MIN) + (2 * float(cfg.get('judge_min', 6)) + 4 if self.judges() else 0) + 10

    def wait_min(self):
        """The minutes the film waits for its sound after the farm first closed. Without `sound_wait_min`: as long
        as the sound's seats and tasks may take by their own limits (the film never waits longer than they do run:
        it is cut as soon as every one of them has ended). With it: that many minutes, a bound the operator chose;
        a film that is made again without its farm (redo.py --from 7-film) waits from the scheduler's start, and
        then never less than the seats may take."""
        w = self.ns['CFG'].get('sound_wait_min')
        if not number(w):
            return self.needs_min()
        return max(float(w), self.needs_min()) if self.again() else float(w)

    def cutoff(self):
        """When the film stops waiting: the first close of the farm plus the wait. None while the farm is open."""
        p = self.home() / 'closed'
        return float(p.read_text()) + 60 * self.wait_min() if p.is_file() else None

    def grace(self):
        """Seconds after the film stopped waiting in which the record of a task that ended in time may still arrive:
        GRACE, and never more than half the wait itself (a scene that waits 0 minutes waits 0 seconds)."""
        return min(GRACE, 30 * self.wait_min())

    def decision(self):
        return read(self.home() / 'decision.json')

    def decide(self, why):
        """Write the decision, once: the usable take that is first by `rank` among those measured before the film
        stopped waiting (the repair before the first pass when they are level, then the earlier letter), or none."""
        if self.decision():
            return
        cut = self.cutoff()
        # in time: the check ended before the film stopped waiting, and the record of that end arrived within the
        # grace after it. Both are stamps on disk, so a scheduler that was started again decides as the first would have.
        late = lambda r: cut is not None and ((r.get('ended') or 0) > cut or (r.get('seen') or 0) > cut + self.grace())
        good = [r for r in self.results.values() if r['usable'] and not late(r)]
        best, judged = (min(good, key=rank) if good else None), None
        if self.judges() and good:
            try:
                best, judged = self.judged(good)
            except (lib.QuestionChanged, lib.release.Mismatch, self.ns['Refused']):
                raise
            except Exception as e:                  # whatever goes wrong with the judging, the film keeps the sound the check chose
                judged = dict(seats=self.judges(), how='the judging failed (%r): the check decided alone' % (e,))
                self.say(judged['how'][:300])
        took = lambda r: {k: r.get(k) for k in ('cand', 'n', 'state', 'usable', 'session', 'failures', 'findings', 'numbers', 'ended')}
        dec = dict(decided=time.time(), why=why, first_close=self.closed_at(), cutoff=cut, wait_min=self.wait_min(),
                   take=dict(took(best), gen=best['gen'], check=best['check'], check_sha=best['check_sha'], files=best['files'], program=best.get('program')) if best else None,
                   reason=None if best else self.broken or self.idle or '; '.join(
                       '%s%d: %s' % (r['cand'], r['n'], 'measured after the film had stopped waiting' if r['usable'] else (r['failures'] or [r['state']])[0])
                       for _, r in sorted(self.results.items())) or 'no sound session ended in time',
                   attempts=[took(r) for _, r in sorted(self.results.items())], inputs=sha(self.home() / 'in' / 'inputs.json') if (self.home() / 'in' / 'inputs.json').is_file() else None)
        if best and best.get('sheets'):
            dec['take']['sheets'] = best['sheets']
        if judged:
            dec['judged'] = judged
        self.home().mkdir(exist_ok=True)
        write(self.home() / 'decision.json', dec)
        self.say('decided:', 'take %s%d' % (best['cand'], best['n']) if best else 'no sound: ' + str(dec['reason'])[:200])

    def closed_at(self):
        p = self.home() / 'closed'
        return float(p.read_text()) if p.is_file() else None

    def settle(self, film, frames):
        """In the film stage, before the sound is read: wait for the decision, at most until the cutoff, then put
        the decided files into RUN/sound and beside the masters. Returns what the film's record says of it (None
        with "ambience")."""
        if not self.on():
            return None
        cut = self.closed() + 60 * self.wait_min()
        while not self.decision():
            if self.broken or self.idle or self.fx is None:
                self.decide(self.broken or self.idle or 'the late sound was never begun')
                break
            self.guarded(self.pump)
            if self.decision() or self.broken:
                continue
            now = time.time()
            if now >= cut + self.grace() or (now >= cut and not self.out()):
                self.decide('the film waited %g minutes after %s (by their own limits the sound\'s sessions and tasks may take %g minutes)'
                            % (self.wait_min(), 'it was started to be made again' if self.again() else 'the farm closed', self.needs_min()))
                break
            time.sleep(min(1.0, max(0.05, cut - now)) if now < cut else 1.0)
        return self.publish(film, frames)

    def out(self):
        """Is a task of the lane handed out and its end not yet on record? At the moment the film stops waiting such
        a task may have ended in time with its record still on the way (a node writes the end, then publishes it):
        the film gives it GRACE seconds more, so that a sound that was ready in time is not lost by seconds."""
        return any(lib.read_json(lib.C.Q / 'done' / (name + '.json')) is None and time.time() <= lib._hard(name) + 180
                   for name in self.seats if self.seats[name] is not None and name in lib.C.SUB)

    def aside(self):
        """Take whatever is in RUN/sound out of the film's way (kept under RUN/soundlane/before-<time>)."""
        pub = self.ns['RUN'] / 'sound'
        if pub.exists():
            self.home().mkdir(exist_ok=True)
            stem = time.strftime('before-%m%d-%H%M%S-') + str(os.getpid())
            dst, k = self.home() / stem, 1
            while dst.exists():                     # twice within a second: each its own folder
                k += 1
                dst = self.home() / ('%s-%d' % (stem, k))
            os.rename(pub, dst)

    def verify_program(self, take):
        if not take.get('program') or program_hashes(Path(take['gen'])) != take['program']:
            raise lib.QuestionChanged('the decided sound program changed')

    def verify_delivery(self, dec):
        root = self.ns['RUN']
        take = dec['take']
        if not take:
            raise lib.QuestionChanged('the film has sound but its sound decision is missing')
        files = dict(take['files'], **{'check.json': take['check_sha']})
        archive = dict(files, **take['program'], **{'inputs.json': dec['inputs']})
        for folder, names in ((root / 'sound', archive), (root / 'film/stems', {Path(k).name: h for k, h in files.items()})):
            if any(not (folder / k).is_file() or (folder / k).is_symlink() or sha(folder / k) != h
                   for k, h in names.items()):
                raise lib.QuestionChanged('the published sound changed in %s' % folder)

    def publish(self, film, frames):
        """RUN/sound and film/stems as the decision says, from the decision alone: also after a restart in the
        middle. The hashes are computed again before and after the copy."""
        dec = self.decision()
        take, pub = dec['take'], self.ns['RUN'] / 'sound'
        note = dict(state='silence', reason=dec['reason'], why=dec['why'], decided=dec['decided'], first_close=self.closed_at(),
                    cutoff=self.cutoff(), wait_min=dec['wait_min'], attempts=dec['attempts'], inputs=dec['inputs'])
        if dec.get('judged'):                       # who chose: the judges' votes in short (the whole is in decision.json)
            j = dec['judged']
            note['judged'] = dict(how=j['how'], seats=j['seats'], **{k: dict(votes=j[k]['votes'], pick=j[k]['pick'], seats={n: v['state'] for n, v in j[k]['seats'].items()})
                                                                     for k in ('round1', 'round2') if j.get(k)})
        why = None
        if take:
            self.verify_inputs(dec['inputs'])
            self.verify_program(take)
            names = dict(take['files'], **{'check.json': take['check_sha']})
            archive = dict(names, **take['program'], **{'inputs.json': dec['inputs']})
            made_for = (read(self.home() / 'in' / 'picture.json') or {}).get('frames')
            if made_for != frames:
                why = 'the sound was made for %s frames, the film has %d' % (made_for, frames)
            def src(rel):
                if rel == 'inputs.json':
                    return self.home() / 'in' / rel
                return Path(take['check']) if rel == 'check.json' else Path(take['gen']) / rel
            if not why and (program_hashes(pub) != take['program'] or
                            not all((pub / rel).is_file() and sha(pub / rel) == h for rel, h in archive.items())):
                off = [rel for rel, h in sorted(archive.items()) if not src(rel).is_file() or sha(src(rel)) != h]
                if off:
                    why = 'the files of the decided take are not the ones that were measured: %s' % ', '.join(off[:6])
                else:
                    new = self.ns['RUN'] / ('sound.new%d' % os.getpid())
                    if new.exists():
                        shutil.rmtree(new)
                    for rel in archive:
                        (new / rel).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(src(rel), new / rel)
                    for n, h in sorted((take.get('sheets') or {}).items()):   # the pictures of this sound, for whoever wants to see it
                        src_ = Path(take['check']).parent / 'sheets' / n
                        if src_.is_file() and sha(src_) == h:
                            (new / 'sheets').mkdir(exist_ok=True)
                            shutil.copyfile(src_, new / 'sheets' / n)
                    if any(sha(new / rel) != h for rel, h in archive.items()):
                        why = 'a file changed while it was copied'
                    else:
                        self.aside()
                        os.rename(new, pub)
        if take and not why:
            note.update(state='published', reason=None, take={k: take[k] for k in ('cand', 'n', 'session', 'findings', 'numbers')}, files=names)
            if take.get('sheets'):
                note['sheets'] = sorted(take['sheets'])
            if film is not None:
                dst = Path(film) / 'stems'
                if dst.exists():
                    shutil.rmtree(dst)
                dst.mkdir(parents=True)
                for rel in names:
                    shutil.copyfile(pub / rel, dst / Path(rel).name)
                if Path(film) == self.ns['RUN'] / 'film':
                    self.verify_delivery(dec)
        else:
            self.aside()                            # silence: no file of an earlier sound may lie where the film looks
            note['reason'] = why or dec['reason']
            if film is not None and (Path(film) / 'stems').exists():
                shutil.rmtree(Path(film) / 'stems')
        self.say('film:', note['state'], note['reason'] or '')
        self.tell(note)
        return note

    def in_film(self, res, mix, track, film, ff):
        """The film stage, after the masters are encoded with a published sound: is what the film carries the mix
        the check passed? The WAV under the picture must hold the mix's samples one for one. Each master is decoded
        and its sound held against the mix: as long, at its level, and its level over time the mix's (steps of
        50 ms: a codec changes samples, not levels). At its level: no more than 2 dB over it, and no more than
        LOWER dB under it (a master may be encoded from the track at a lower plain gain, to keep its peak under a
        ceiling: config master_peak of another module; the gain is in the row). The film's record gets the
        numbers; a film that carries another sound than the checked one stops the scene with the sentence
        (Refused): it is never a success."""
        import numpy as np
        import master
        a, b = master.read_wav(mix), master.read_wav(track)
        rows = dict(track=dict(same=bool(a.shape == b.shape and np.array_equal(a, b)), pairs=int(len(b))))
        bad = [] if rows['track']['same'] else ['%s is not the mix sample for sample' % Path(track).name]

        def level(x, step=2400):
            k = len(x) // step
            return np.sqrt((x[:k * step].astype(np.float64) ** 2).reshape(k, step * 2).mean(axis=1)) if k else np.zeros(0)
        la, ra = level(a), float(np.sqrt((a.astype(np.float64) ** 2).mean())) if len(a) else 0.0
        for name, rec in sorted(res['files'].items()):
            if rec.get('rc') != 0:
                continue                            # an encode that failed is the film stage's own failure
            got = subprocess.run([ff, '-nostdin', '-v', 'error', '-i', str(Path(film) / name), '-map', '0:a:0', '-f', 's16le', '-ac', '2', '-ar', '48000', '-'],
                                 capture_output=True, timeout=900)
            d = np.frombuffer(got.stdout[:len(got.stdout) // 4 * 4], np.int16).astype(np.float32).reshape(-1, 2)
            ld, rd = level(d), float(np.sqrt((d.astype(np.float64) ** 2).mean())) if len(d) else 0.0
            row = dict(pairs=int(len(d)), level_db=round(20 * math.log10(max(rd, 1e-9) / max(ra, 1e-9)), 2), with_mix=None)
            if len(la) >= 3 and len(ld) == len(la) and la.std() > 0.05 * la.mean() and ld.std() > 0:
                row['with_mix'] = round(float(np.corrcoef(la, ld)[0, 1]), 3)
            row['ok'] = bool(got.returncode == 0 and len(d) == len(a) and -LOWER <= row['level_db'] <= 2.0 and (row['with_mix'] is None or row['with_mix'] >= 0.8))
            rows[name] = row
            if not row['ok']:
                bad.append('the sound decoded from %s is not the mix (%d pairs for %d, %+.1f dB, level over time with the mix: %s)'
                           % (name, row['pairs'], len(a), row['level_db'], row['with_mix']))
        res['sound_follow'] = dict(res['sound_follow'], in_film=rows)
        self.say('the film\'s sound against the checked mix:', json.dumps(rows, sort_keys=True))
        if bad:
            raise self.ns['Refused']('the film does not carry the sound the check passed: ' + '; '.join(bad))

    def missing(self):
        """After the film stage: why the film was cut without the sound this scene was asked to have, or None (it
        has its sound, or none was to be made: "ambience", or only chosen frames were rendered)."""
        if not self.on():
            return None
        note = (read(self.ns['RUN'] / 'stage' / '7-film.json') or {}).get('sound_follow') or {}
        if note.get('state') != 'silence' or str(note.get('reason') or '').startswith('only chosen frames are rendered'):
            return None
        return str(note.get('reason') or 'no reason on record')

    def must(self):
        """The last thing of a scene: one whose film was cut without the sound it was asked to have is no finished
        scene. It stops here and waits for a person, like a refused gate (RUN/blocked.json and the scene's last line
        say why and how to go on), unless config sound_silent_ok lets a silent film pass."""
        why = self.missing()
        if not why:
            return
        cfg = self.ns['CFG']
        if cfg.get('sound_silent_ok', False):
            return self.say('the film goes out WITHOUT ITS SOUND, and sound_silent_ok lets it pass:', why[:300])
        e = self.ns['Refused']('the film is cut, but without the sound this scene was asked to have (config sound "follow"): %s' % why)
        here = c2vtree.ROOT
        e.resume = ['to cut the film again with its sound, without rendering a frame: python3 %s %s --from 7-film (the sound\'s sessions and what they '
                    'made stay and are decided again; with --new-sound new sessions make it from nothing)' % (here / 'redo.py', self.ns['RUN']),
                    'to let the silent film pass: "sound_silent_ok": true in %s, then python3 %s %s --resume' % (
                        self.ns['RUN'] / 'config.json', here / 'gate.py', self.ns['RUN'])]
        raise e

    def held_against(self, take):
        """What a listener holds against the sound that went out, from the numbers of its check and the scene's
        targets: events without their sound, a mix off its loudness or over its peak, too few tracks that are
        heard. [] when nothing is."""
        n, t, out = take.get('numbers') or {}, self.ns['CFG'].get('sound_targets') or {}, []
        unheard = (n.get('faults') or {}).get('events_unheard')
        if unheard:
            out.append('%d of %s events have no sound of their own in time' % (unheard, n.get('events')))
        if number(t.get('lufs')) and not (number(n.get('lufs')) and abs(n['lufs'] - t['lufs']) <= (t['lufs_tol'] if number(t.get('lufs_tol')) else 1.0)):
            out.append('the mix is at %s LUFS, the target is %g' % (n.get('lufs'), t['lufs']))
        if number(t.get('peak_db')) and number(n.get('true_peak_db')) and n['true_peak_db'] > t['peak_db']:
            out.append('its true peak is %.2f dB, the target is %g or under' % (n['true_peak_db'], t['peak_db']))
        if number(t.get('tracks_min')) and number(n.get('heard')) and n['heard'] < t['tracks_min']:
            out.append('%d tracks can be heard, the target is %d' % (n['heard'], t['tracks_min']))
        return out

    def tell(self, note):
        """Where the scheduler has the module that says at a scene's end what it lacks (`deliver`, another package:
        `lack(key, sentence, why)` and `have(key)`), a scene that goes out silent is noted there, and one that has its
        sound takes the note back. Without that module nothing happens; a note that fails never stops the film."""
        d = self.ns.get('deliver')
        try:
            if note['state'] == 'silence' and hasattr(d, 'lack'):
                d.lack('sound', 'the scene goes out silent: its sound was not made', note['reason'])
            elif note['state'] == 'published' and hasattr(d, 'have'):
                d.have('sound')
                if hasattr(d, 'told'):              # a sound that went out late, too loud or thin is said on the scene's last line too
                    off = self.held_against(note.get('take') or {})
                    d.told('sound check', off and 'the sound of the film is not what its check asks for', '; '.join(off))
        except Exception as e:
            self.say('the state of the sound could not be noted for the scene\'s last line:', repr(e)[:200])
