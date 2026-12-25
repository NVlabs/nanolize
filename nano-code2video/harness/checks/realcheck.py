#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The film's frames against the real photographs of its reference pack (config `real_check`; off by default).

Two instruments, and a way for what they find to reach the people who can repair it:
  the measure   kit/photostats.py: numbers of a frame set against the same numbers of the pack's photographs; it
                speaks only where the frame lies outside what the photographs span (a CPU task, no judge);
  the eye       judge seats of both model families, blind. A LINE-UP shows four squares A to D of the same kind of
                thing: three photographs and one cut of ours, or four photographs (a control); the seat says which
                one is rendered, or none. The result is a rate: how often ours was picked out, beside how often a
                seat picked something when all four were real. TELLS shows ours, named, beside three photographs,
                and asks for up to five things that give it away, each with its place, what the photographs show
                instead and the kind of fault.
What is checked: the set view of each shot when light and cameras are chosen (stage 3), every valid version of a shot
when it is locked (stage 4, while the versions are compared), an accepted fix (stage 5), the finish that goes to the
farm (stage 5b). It never votes and never blocks: every seat is an advisory seat of lib.judge (it leaves the last
prepared homes to the seats that count), nothing here waits for an answer (what has not come is taken later), and whatever goes wrong
is written to the log and the scene goes on.

    real_check   'off' (no task, no prompt byte, no record) | 'report' (the checks run; findings go to the stage
                 records and to RUN/reports/real.json) | 'notes' (also: to the notes round-2 builders read, to
                 ~/work/realcheck/ of the shot authors, to REVIEW.md of the fix session; the roles say so)
    real_seats 3, real_crops 4, real_controls .25, real_index ''   (docs/CONFIG.md)

Which reference pictures are photographs of what is asked once per run (judge/REALINDEX.md, eight pictures a
question) and kept in RUN/real/index.json; a pack that brings img/REAL.json (the same format), or a run that is
given one (`real_index`), is not asked. Fewer than eight photographs: said once, nothing is checked. Fewer than
sixteen that can be measured: said once, the judges are asked and the measure (kit/photostats.py) says nothing.

Everything is replayed from files: the plan of a check (plan.json with the seed, then sort.json and tasks.json with
the exact pictures of every question and the order of the letters) is written before its first seat is handed out and
never changed; a restart walks the same plan, a seat already in the journal is found as it is, answers are read again
from the sessions. `python3 checks/realcheck.py RUN` takes in what arrived after the scene ended; it asks nobody.

    RUN/real/index.json, index/        which reference pictures are photographs of what; the questions that were asked
    RUN/real/pub/                      what the sessions see at ~/work/realcheck (notes mode): REAL.json (the index),
                                       REFERENCE.json (the photographs measured), <shot>.md (what the set view's check found)
    RUN/real/set/look_<shot>/          the checks of the set view (stage 3)
    RUN/real/shots/lock_<version>/, fix_<shot>/, finish_<shot>/    the checks of stage 4 on: `redo.py --from 4-shots`
                                       moves this folder away with those stages
    RUN/reports/real.json              the table: every check as it stands, the totals, the two rates

Notes leave through ONE function, Real.hand_on(): it writes the text where its readers find it and keeps each
finding in the shape of the run's ledger of findings (source "real") in notes.json beside the checks it comes from
(RUN/real/set/notes.json, RUN/real/shots/notes.json); Real.notes() gives them all. Where the harness has the ledger
(closure.py, RUN/findings.json), what gave the ELECTED version of a shot away is written there too, through
closure.add alone (Real.to_ledger()), before the fix stage asks its triage seats (Real.elected(), the first thing of
stage 5), and a run takes one of two ways with it (`real_check: notes`):
    closure "act"       the triage seat of the shot turns the findings into notes for the fix author or dismisses
                        them; nothing of this package is added to REVIEW.md
    any other run       (no closure.py, `closure` off or "report") the section "Against real photographs" is added
                        to REVIEW.md as before; with closure.py there, the ledger has the findings as well
What the set views showed goes to the builders of round 2 and to the shot authors directly in every run and is not
put into the ledger (no triage seat sits before those sessions, and it is about the set, not about a version).
"""
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import ask
import evidence
import lib
import owner
import runnames

try:                                                # the run's ledger of findings, where the harness has it
    import closure
except Exception:
    closure = None

MODES = ('report', 'notes')
PICTURES = ('.jpg', '.jpeg', '.png', '.webp')
MIN_PHOTOS = 8              # fewer photographs than this: nothing is checked
MEASURE_MIN = 16            # fewer photographs than this: the judges are asked, the measure is silent (MIN_REF of kit/photostats.py)
BATCH = 8                   # reference pictures per index question
THUMB = 768                 # the long side of a picture shown for the index
SIDE, LEAST = 768, 384      # the squares of a line-up: at most, at least (smaller only where our own cut is smaller)
MATCH = .7                  # likeness() from which a photograph shows "the same kind of thing" as a cut of ours
SORT_WAIT, LOOK_WAIT = 240, 480      # seconds: for the sorting seat before photographs are drawn without it; for a look check, from its last seat's hand-out, before its notes go out as they are
LOST = 240                           # seconds after its last moment that a seat nobody ran counts as ended without an answer
LETTERS = 'ABCD'
PY = runnames.SANDBOX_PY
TOLD = ('BUILDER.md', 'R2.md', 'SHOT.md', 'FIX.md')


# ---------------------------------------------------------------- small tools
from fileio import read_json_io_p as read


def write(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name('.' + p.name + '.tmp')
    tmp.write_text(obj if isinstance(obj, str) else json.dumps(obj, indent=1, sort_keys=True))
    os.replace(tmp, p)


def ffmpeg():
    ff = getattr(lib, 'FF', 'ffmpeg')
    return ff if Path(ff).is_file() else 'ffmpeg'


def picture_size(path):
    """(width, height) of a picture file, or None when it cannot be read. The header says it for PNG and JPEG; a file
    of another kind (a WebP, also one named .jpg) is decoded once."""
    try:
        got = ask.size_of(Path(path).read_bytes())
        if got:
            return tuple(got)
        p = subprocess.run([ffmpeg(), '-nostdin', '-v', 'error', '-threads', '1', '-i', str(path), '-frames:v', '1', '-vf', 'format=gray',
                            '-c:v', 'pgm', '-f', 'image2pipe', '-'], capture_output=True, timeout=120)
        w, h = (int(x) for x in p.stdout.split(b'\n', 3)[1].split())
        return w, h
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def jpeg(src, dst, vf):
    """One picture through the one way every picture of a question is made: the filter, then JPEG at one quality with
    full colour resolution and no metadata. What a seat is sent then differs in what it shows and in nothing else."""
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([ffmpeg(), '-nostdin', '-v', 'error', '-y', '-threads', '1', '-i', str(src), '-frames:v', '1', '-vf', vf,
                        '-map_metadata', '-1', '-pix_fmt', 'yuvj444p', '-q:v', '3', '-c:v', 'mjpeg', '-f', 'image2', str(dst)],
                       capture_output=True, text=True, timeout=180)
    if p.returncode or not Path(dst).is_file():
        raise ValueError('picture not made from %s: %s' % (Path(src).name, p.stderr[-200:]))
    return dst


def square(src, dst, x, y, side, out):
    """A square of the source (pixels), brought down to out x out by averaging. Never enlarged."""
    return jpeg(src, dst, 'crop=%d:%d:%d:%d,scale=%d:%d:flags=area' % (side, side, x, y, out, out))


def thumb(src, dst, long_side=THUMB):
    return jpeg(src, dst, "scale=w='if(gte(iw,ih),min(iw,%d),-2)':h='if(gte(iw,ih),-2,min(ih,%d))':flags=area" % (long_side, long_side))


def pack_pictures(folder):
    folder = Path(folder)
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in PICTURES and p.is_file()) if folder.is_dir() else []


def words_of(kind):
    """The words of a kind, without plural endings: "stone walls" and "wall" share one."""
    return {w[:-1] if len(w) > 3 and w.endswith('s') else w for w in re.findall(r'[a-z]+', str(kind).lower())}


def likeness(kinds, entry):
    """How well a photograph of the index fits a cut of ours that shows `kinds` (the largest first): 2 for the same
    kind, 1 for a shared word, less a quarter for each kind of ours that comes before the one that fits and a little
    for each of theirs; 0 when nothing fits. Returns (score, the box of the index to cut that kind from or None,
    the kind of ours that fits or None)."""
    best = (0.0, None, None)
    for i, k in enumerate(kinds[:4]):
        kw = words_of(k)
        for j, theirs in enumerate((entry.get('kinds') or [])[:4]):
            tw = words_of(theirs)
            base = 2.0 if ' '.join(str(theirs).lower().split()) == ' '.join(str(k).lower().split()) else 1.0 if kw & tw else 0.0
            score = round(base - .25 * i - .05 * j, 2)
            if base and score > best[0]:
                best = (score, next((x['box'] for x in entry.get('boxes') or [] if words_of(x.get('kind')) & tw), None), k)
    return best


def ref_square(size, box, least):
    """The square to cut from a photograph: inside the box the index gives (0 to 1000 across and down) where there is
    one and it is large enough, else around it, else the middle. Returns (x, y, side) in pixels."""
    w, h = size
    short = min(w, h)
    if box:
        x0, y0, x1, y1 = box[0] * w / 1000.0, box[1] * h / 1000.0, box[2] * w / 1000.0, box[3] * h / 1000.0
        side, cx, cy = min(short, max(min(x1 - x0, y1 - y0), min(least, short))), (x0 + x1) / 2, (y0 + y1) / 2
    else:
        side, cx, cy = short, w / 2.0, h / 2.0
    side = int(side) // 2 * 2
    return int(min(max(cx - side / 2, 0), w - side)), int(min(max(cy - side / 2, 0), h - side)), side


def cell(box, size):
    """Where a box (pixels) lies in a frame, in words."""
    if not box or not size:
        return ''
    cx, cy = (box[0] + box[2]) / 2.0 / size[0], (box[1] + box[3]) / 2.0 / size[1]
    names = (('top left', 'top', 'top right'), ('left', 'centre', 'right'), ('bottom left', 'bottom', 'bottom right'))
    return names[min(2, int(cy * 3))][min(2, int(cx * 3))]


def valid_index(entry):
    """One picture of an index, as a pack may bring it or a seat gives it: made safe, or None."""
    if not isinstance(entry, dict):
        return None
    kinds = [' '.join(str(k).lower().split())[:40] for k in entry.get('kinds') or [] if str(k).strip()][:4]
    boxes = []
    for b in entry.get('boxes') or []:
        box = b.get('box') if isinstance(b, dict) else None
        if isinstance(b, dict) and box is None:
            box = [b.get(k) for k in ('x0', 'y0', 'x1', 'y1')]
        if (isinstance(box, list) and len(box) == 4 and all(type(v) is int and 0 <= v <= 1000 for v in box)
                and box[2] - box[0] >= 100 and box[3] - box[1] >= 100):
            boxes.append(dict(kind=' '.join(str(b.get('kind', '')).lower().split())[:40], box=box))
    camera = entry.get('camera') if entry.get('camera') in ('yes', 'partly', 'no') else ('yes' if entry.get('photo') is True else 'no')
    return dict(photo=camera == 'yes', camera=camera, kinds=kinds, boxes=boxes[:3])


# ---------------------------------------------------------------- the texts
def lineup_text(kind):
    what = ('each shows the same kind of thing (%s), in different places' % kind) if kind else \
        'they come from the same subject but need not show the same thing'
    return (lib.JUDGE / 'LINEUP.md').read_text().replace('@KIND@', what)


def tells_text(kind, still, preview=False):
    what = ('the same kind of thing (%s)' % kind) if kind else 'things of the same subject'
    blur = ''
    if preview:
        blur = (' OURS is a quick preview of a set that is still being built: do not report grain or speckles of the render, nor missing motion blur; '
                'report what is built, what it is made of and how the light falls on it.')
    elif still:
        blur = ' OURS is a still that was rendered without motion blur on purpose: do not report missing motion blur.'
    return (lib.JUDGE / 'TELLS.md').read_text().replace('@KIND@', what).replace('@STILL@', blur)


def index_text(n, vocabulary=()):
    use = (' Use these words where one fits: %s.' % ', '.join(vocabulary)) if vocabulary else ''
    head = 'One picture follows, named P1.' if n == 1 else '%d pictures follow, named P1 to P%d.' % (n, n)
    return (lib.JUDGE / 'REALINDEX.md').read_text().replace('@HEAD@', head).replace('@VOCABULARY@', use)


# ---------------------------------------------------------------- what the answers say
SMALL_WORDS = set('the a an of on in at and or to with from under over behind beside near nearer left right upper lower top bottom edge part side'.split())


def same_tell(a, b):
    """Two seats named the same thing: on a thing they name with a shared word, as the same kind of fault (in two
    cuts of the frame too) or in the same place of one cut; or the same kind of fault in the same place of one cut."""
    shared = bool((words_of(a['on']) & words_of(b['on'])) - SMALL_WORDS)
    if a['crop'] != b['crop']:
        return shared and a['kind'] == b['kind']
    place = a['where'] == b['where'] or 'everywhere' in (a['where'], b['where'])
    return (shared and (place or a['kind'] == b['kind'])) or (a['kind'] == b['kind'] and a['where'] == b['where'])


def tell_groups(tells, most=3):
    """The things most seats named, with all the seats and cuts that named them."""
    groups = []
    for t in sorted(tells, key=lambda t: (t['rank'], t['seat'])):
        g = next((g for g in groups if same_tell(g[0], t)), None)
        if g is None:
            groups.append([t])
        else:
            g.append(t)
    groups.sort(key=lambda g: (-len({t['seat'] for t in g}), sum(t['rank'] for t in g) / float(len(g)), g[0]['seat']))
    return groups[:most]


def top_tells(tells, most=3):
    """The things most seats named, with the wording of the seat that put it highest."""
    return [dict(g[0], seats=len({t['seat'] for t in g}), also=[t['what'] for t in g[1:] if t['seat'] != g[0]['seat']][:1]) for g in tell_groups(tells, most)]


def rate_line(o, crops=None, package=None):
    """The line-up of a check in one sentence; crops and package: of the cuts of one package only."""
    lu, ct = o.get('lineup') or {}, o.get('control') or {}
    matched = o.get('matched')
    if package is not None:
        lu = {k: sum((c.get('lineup') or {}).get(k, 0) for c in crops) for k in ('answered', 'found', 'wrong')}
        matched = all(c.get('matched') for c in crops)
    if not lu.get('answered'):
        return 'Line-up: no judge has answered%s.' % (' yet' if not o.get('complete') else '')
    line = ('Line-up (a cut of this frame%s among three real photographs%s, the judge not told which): %d of %d judges picked out the render'
            % ((' that shows package %s' % package) if package is not None else '', ' of the same kind of thing' if matched else '', lu['found'], lu['answered']))
    if lu.get('wrong'):
        line += ', %d picked a photograph' % lu['wrong']
    if ct.get('answered'):
        line += '; shown four photographs%s, %d of %d still picked one' % (' (in this frame as a whole)' if package is not None else '', ct['picked'], ct['answered'])
    return line + '.'


def check_text(o, package=None, head='Against real photographs'):
    """What one check found, for the people who made the picture. package: only what the judges of that package's
    cuts said (the things most of them named, counted among them)."""
    crops = [c for c in o.get('crops') or [] if package is None or c.get('package') == package]
    if package is not None and not crops:
        return ''
    ks = {c['k'] for c in crops}
    tells, asked = o.get('tells') or [], o.get('tells_asked')
    if package is not None:
        tells, asked = top_tells([t for t in o.get('named') or [] if t['crop'] in ks]), sum(c.get('tells_asked') or 0 for c in crops)
    lines = ['## %s: shot %s%s, frame %s' % (head, o['shot'], '' if o['stage'] == 'look' else ' (version %s)' % o['name'], o.get('frame_no') or 'in the middle'), '']
    lines.append('Judges saw square cuts of this frame beside real photographs of the reference pack, all brought to one size and saved alike.')
    lines.append(rate_line(o, crops, package))
    if tells:
        beside = [(c['k'], c['photographs'][:3]) for c in crops if c.get('photographs') and any(t['crop'] == c['k'] for t in tells)]
        if beside:                                  # the photographs themselves, by the path a session finds them at: nobody opened one that was only named in a row
            lines += ['', 'Open these photographs beside your cut before you change anything (the judges saw them beside it): %s.'
                      % '; '.join('cut "%s": %s' % (k, ', '.join('`ref/img/%s`' % n for n in names)) for k, names in beside)]
        lines += ['', 'What gave it away, the most named first. Open the photograph that is named before you change anything:']
        for i, t in enumerate(tells, 1):
            c = next(c for c in crops if c['k'] == t['crop'])
            place = 'cut "%s"%s, %s' % (t['crop'], (' at the %s of the frame' % c['place']) if c.get('place') else '', t['where'] if t['where'] == 'everywhere' else 'at its ' + t['where'])
            shown = '' if t.get('part') in ('', None, 'whole') else ' (the judges saw its %s part)' % t['part']
            lines.append('%d. [%s; %d of %d judges; %s] %s: %s%s%s' % (i, t['kind'], t['seats'], asked or t['seats'], place, t['on'].rstrip('.:'),
                                                                   t['what'].rstrip('.') + '.', (' The photograph `ref/img/%s`%s shows instead: %s' % (t['file'], shown, t['instead'].rstrip('.') + '.'))
                                                                   if t.get('file') else ' A camera would show: ' + t['instead'].rstrip('.') + '.',
                                                                   (' Another judge on the same: ' + t['also'][0].rstrip('.') + '.') if t.get('also') else ''))
    elif asked:
        lines += ['', 'The judges who were asked what gives it away named nothing.']
    m = o.get('measure') or {}
    if package is None and (m.get('sentences') or m.get('together')):
        lines += ['', 'Measured on the whole frame against the %d photographs of the pack (kit/photostats.py):' % m.get('photographs', 0)]
        lines += ['- ' + s for s in (m.get('sentences') or [])]
        lines += ['- ' + s for s in (m.get('together') or [])]
    elif package is None and m:
        lines += ['', 'Measured on the whole frame against the %d photographs of the pack (kit/photostats.py): no number lies outside what they span '
                      '(that alone does not make it pass for a photograph).' % m.get('photographs', 0)]
    return '\n'.join(lines) + '\n\n'


class Real:
    """The hooks of the scene driver (sched.py). Off: every one returns at once what it was given and touches nothing."""

    def __init__(self, g):
        self.g = g
        self.told = set()

    # ------------------------------------------------------------ what the run says
    def cfg(self):
        return self.g.get('CFG') or {}

    def val(self, key, default=None):
        """A setting that another program owns and docs/CONFIG.md lists there."""
        v = self.cfg().get(key)
        return default if v is None else v

    def mode(self):
        cfg = self.cfg()
        m = cfg.get('real_check', 'off')
        if m not in MODES:
            return 'off'
        rev = self.g.get('REVISE')
        if rev is not None and rev.on():            # a scene that continues a delivered one has its own stages: not checked here
            self.say('real check: a continued scene is not checked')
            return 'off'
        return m

    def seats(self):
        cfg = self.cfg()
        return max(1, int(cfg.get('real_seats', 3)))

    def ncrops(self):
        cfg = self.cfg()
        return max(1, int(cfg.get('real_crops', 4)))

    def controls(self):
        cfg = self.cfg()
        return max(0.0, float(cfg.get('real_controls', .25)))

    def given_index(self):
        cfg = self.cfg()
        return cfg.get('real_index', '')

    def log(self, *a):
        (self.g.get('log') or print)(*a)

    def say(self, text):
        if text not in self.told:
            self.told.add(text)
            self.log(text)

    @property
    def root(self):
        return Path(self.g['RUN']) / 'real'

    @property
    def img(self):
        return Path(self.g['REF']) / 'img'

    def families(self):
        return ['codex'] + (['claude'] if self.val('fable') else [])

    def seed(self, *parts):
        text = '|'.join(str(x) for x in (self.val('seed', 0), Path(self.g['RUN']).name) + parts)
        return int(hashlib.sha256(text.encode()).hexdigest()[:12], 16)

    def guarded(self, fn, default, *a, **kw):
        """Nothing here may stop a scene: what goes wrong is one line in the log."""
        try:
            return fn(*a, **kw)
        except (Exception, SystemExit) as e:
            self.say('real check: %s left out: %s' % (getattr(fn, '__name__', '?'), repr(e)[:300]))
            return default

    def skip(self, why=None):
        """The run has nothing to check against. Said once, kept, never asked again."""
        f = self.root / 'skip.json'
        if why and not f.exists():
            write(f, dict(why=why, at=time.time()))
            self.log('real check: ' + why + ': nothing is checked')
        return f.exists()

    def active(self):
        return self.mode() != 'off' and (self.root / 'pub').is_dir() and not self.skip()

    # ------------------------------------------------------------ hooks that change what a session is given (notes)
    def told_roles(self):
        return self.mode() == 'notes' and (self.root / 'pub').is_dir()

    def role_note(self, name, kw=None):
        if name not in TOLD or self.mode() == 'off':
            return ''
        return self.guarded(self._role_note, '', name, kw)

    def _role_note(self, name, kw=None):
        if not self.told_roles() or (name == 'FIX.md' and self.by_ledger()):
            return ''                               # (by the ledger: the fix session reads the triage seat's notes, no section of ours)
        parts = re.split(r'^== (\S+) ==\n', (Path(self.g['ROLES']) / 'REALCHECK.md').read_text(), flags=re.M)
        text = dict(zip(parts[1::2], parts[2::2])).get(name, '')
        for k in ('SID', 'ID'):
            text = text.replace('@%s@' % k, str((kw or {}).get(k, '')))
        return text

    def task_kw(self, kw):
        if self.mode() == 'off':
            return kw
        if time.time() - getattr(self, 'polled', 0) > 15:      # a production session is handed out: the scene moves on, and so do the checks
            self.polled = time.time()
            self.poll()
        if not self.told_roles():
            return kw
        return dict(kw, ro=list(kw.get('ro') or []) + ['%s:realcheck' % (self.root / 'pub')])

    # ------------------------------------------------------------ the index: which pictures are photographs of what
    def index(self):
        """Begin: once the pack is there. A pack with fewer than eight pictures ends it here."""
        if self.mode() == 'off':
            return
        self.guarded(self._index_begin, None)

    def _index_begin(self):
        if self.skip() or (self.root / 'index.json').exists() or (self.root / 'index' / 'plan.json').exists():
            return self.poll()
        files = pack_pictures(self.img)
        if len(files) < MIN_PHOTOS:
            return self.skip('the reference pack has %d pictures, fewer than %d' % (len(files), MIN_PHOTOS))
        (self.root / 'pub').mkdir(parents=True, exist_ok=True)
        given = next((f for f in (self.given_index(), self.img / 'REAL.json') if f and Path(f).is_file()), None)
        if given:                                   # the pack brings its index, or the run was given one: used as it is
            got = (read(given) or {}).get('pictures') or {}
            pics = {}
            for p in files:
                e, size = valid_index(got.get(p.name)), picture_size(p)
                if e and size:
                    pics[p.name] = dict(e, size=list(size))
            self._index_done(dict(version=1, source='pack', given=str(given), pictures=pics, asked=0, answered=0))
            return self.poll()
        plan, fam = dict(version=1, born=time.time(), pictures=[], left_out=[], batches=[]), self.families()
        for i, p in enumerate(files):
            size = picture_size(p)
            try:
                if not size:
                    raise ValueError('not a picture')
                t = thumb(p, self.root / 'index' / 'pics' / ('%03d.jpg' % i))
                plan['pictures'].append(dict(name=p.name, size=list(size), thumb=str(t.relative_to(self.root)), sha=evidence.digest(p)))
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                plan['left_out'].append([p.name, str(e)[:120]])
        for b in range(0, len(plan['pictures']), BATCH):
            part = plan['pictures'][b:b + BATCH]
            plan['batches'].append(dict(name='zr_ix_%02d' % (b // BATCH), model=fam[(b // BATCH) % len(fam)], schema='realindex_schema.json',
                                        prompt=index_text(len(part)), pictures=[[str(self.root / x['thumb']), 'P%d.jpg' % (j + 1)] for j, x in enumerate(part)],
                                        names=[x['name'] for x in part]))
        write(self.root / 'index' / 'plan.json', plan)
        self.log('real check: %d reference pictures to sort in %d questions (%d cannot be read)' % (len(plan['pictures']), len(plan['batches']), len(plan['left_out'])))
        self.poll()

    def _index_done(self, index):
        n = sum(1 for e in index['pictures'].values() if e['photo'])
        write(self.root / 'index.json', index)
        write(self.root / 'pub' / 'REAL.json', index)
        self.log('real check: index of the reference pictures (%s): %d photographs among %d pictures; as img/REAL.json in a pack it is used as it is: %s'
                 % (index['source'], n, len(index['pictures']), self.root / 'index.json'))
        if n < MIN_PHOTOS:
            short = index['asked'] - index['answered']
            self.skip('the reference pack has %d photographs that are known to be photographs, fewer than %d%s'
                      % (n, MIN_PHOTOS, (' (%d of %d questions about its pictures got no answer)' % (short, index['asked'])) if short else ''))

    def _index_step(self, final=False):
        """Hand the index questions out, take the answers in; when every question has ended, write the index."""
        plan = read(self.root / 'index' / 'plan.json')
        if not plan or (self.root / 'index.json').exists():
            return
        pics, waiting, answered = {}, 0, 0
        sizes = {x['name']: x['size'] for x in plan['pictures']}
        for b in plan['batches']:
            how, a = self._seat(b, final)
            waiting += how == 'out'
            if how != 'in':
                continue
            answered += 1
            for j, e in enumerate(a.get('pictures') or []):
                m = re.fullmatch(r'P(\d+)(\.jpg)?', str(e.get('name', '')).strip())
                i = int(m.group(1)) - 1 if m else j
                v = valid_index(e)
                if v and 0 <= i < len(b['names']) and b['names'][i] not in pics:
                    pics[b['names'][i]] = dict(v, size=sizes[b['names'][i]], by=b['name'])
        if waiting and not final:
            return
        self._index_done(dict(version=1, source='judges', pictures=pics, asked=len(plan['batches']), answered=answered, left_out=plan['left_out']))

    def the_index(self):
        return None if self.skip() else read(self.root / 'index.json')

    # ------------------------------------------------------------ asking a seat, reading it
    def _seat(self, t, final=False):
        """One seat of a plan: handed out if it is not (never after the scene: final), then read. Returns
        ('in', answer) | ('out', None) still working | ('void', None) ended without a usable answer |
        ('unasked', None) no home was free, or the scene has ended."""
        name, pics = t['name'], [(Path(p), n) for p, n in t['pictures']]
        if name not in lib.C.SUB:
            journal = read(Path(lib.C.RUN) / 'tasks' / (name + '.json'))
            if journal and (final or self.g.get('COLLECT')):
                lib.C.SUB[name] = journal           # this process did not hand it out: the journal says what was asked
            elif final or self.g.get('COLLECT'):
                return 'unasked', None
            else:
                try:
                    lib.judge(name, t['prompt'], pics, t['schema'], minutes=self.val('judge_min', 6), model=t['model'], advisory=True)
                except lib.NoHome:
                    self.say('real check: no prepared home is free for seats that decide nothing: some are not asked')
                    return 'unasked', None
        if not (Path(lib.C.Q) / 'done' / (name + '.json')).exists():
            return ('out' if time.time() < self._last_moment(name) + LOST else 'void'), None
        try:
            a = lib.ballot(name, t['prompt'], pics, t['schema'], t['model'])
        except (lib.QuestionChanged, OSError, ValueError, KeyError):
            a = None
        return ('in', a) if isinstance(a, dict) else ('void', None)

    def _last_moment(self, name):
        """When a seat must have ended (a hold on its account and a wait of the run do not count against it)."""
        try:
            return float(lib._hard(name))
        except Exception:
            return float((lib.C.SUB.get(name) or {}).get('hard') or time.time())

    # ------------------------------------------------------------ the measure (CPU tasks)
    def _task_done(self, name):
        return (Path(lib.C.Q) / 'done' / (name + '.json')).exists()

    def _result(self, name, rel):
        rec = read(Path(lib.C.Q) / 'done' / (name + '.json'))
        if not rec or rec.get('rc') != 0:
            return None
        return evidence.admit(Path(lib.C.S) / name, lambda out: read(out / rel))

    def _command(self, name, files, cmd, minutes, ro, where=None, **more):
        """A CPU task, handed out once: its inputs are written down first, and a restart hands the same task out again
        (lib.submit then finds it in the journal, and queues it only if it is nowhere). Returns what was written down."""
        f = (where or self.root / 'measure') / (name + '.json')
        if not f.exists():
            if self.g.get('COLLECT'):
                return None
            write(f, dict(more, files=[[str(a), b] for a, b in files], cmd=cmd, minutes=minutes, ro=ro))
        t = read(f)
        if name not in lib.C.SUB and not self._task_done(name) and not self.g.get('COLLECT'):
            lib.code_task(name, [(Path(a), b) for a, b in t['files']], t['cmd'], ngpu=0, minutes=t['minutes'], ro=t['ro'])
        return t

    def _reference(self):
        """The numbers of the pack's photographs, measured once (task zr_ref). Returns its file when it is there."""
        ref = self.root / 'pub' / 'REFERENCE.json'
        if ref.exists():
            return ref
        # (the command ends with 3 when it has measured too few photographs: the numbers it wrote say how many)
        cmd = ('cd ~/work && mkdir -p out && { %s ~/kit/photostats.py --reference img --photos index.json --out out/REFERENCE.json > out/ref.log 2>&1 || [ $? = 3 ]; }' % PY)
        self._command('zr_ref', [(self.root / 'index.json', 'index.json')], cmd, 20, ['%s:img' % self.img])
        got = self._result('zr_ref', 'REFERENCE.json')
        if got and got.get('n', 0) >= MEASURE_MIN:
            write(ref, json.dumps(got))
            return ref
        if got:
            self.say('real check: %d photographs of the pack are large enough to be measured, fewer than %d: the measure says nothing (the judges are asked all the same)'
                     % (got.get('n', 0), MEASURE_MIN))
        elif self._task_done('zr_ref'):
            self.say('real check: the photographs of the pack could not be measured: no measure')
        return None

    def _measure(self, name, frames, where):
        """Start the measure of some frames (once) and return what it said, when it has. frames: [(label, file)]: the
        task keeps the frames it was first given. Returns {label: what the measure says of that frame}."""
        ref = self._reference()
        if not ref:
            return None
        folders = sorted({str(Path(f).parent) for _, f in frames})
        args = ' '.join('src%d/%s' % (folders.index(str(Path(f).parent)), Path(f).name) for _, f in frames)
        cmd = 'cd ~/work && mkdir -p out && %s ~/kit/photostats.py %s --ref REFERENCE.json --json out/measure.json > out/measure.log 2>&1' % (PY, args)
        task = self._command(name, [(ref, 'REFERENCE.json')], cmd, 10, ['%s:src%d' % (d, i) for i, d in enumerate(folders)], where=where,
                             frames=[[label, str(f)] for label, f in frames])
        got = self._result(name, 'measure.json')
        if not got or not task:
            return None
        said = {}
        for (label, _), r in zip(task['frames'], got.get('pictures') or []):
            said[label] = dict(photographs=(got.get('reference') or {}).get('n', 0), sentences=[x['sentence'] for x in r.get('findings') or []],
                               together=[x['sentence'] for x in got.get('together') or []] if len(task['frames']) > 1 else [])
        return said

    # ------------------------------------------------------------ a check: its plan
    def area(self, key):
        """RUN/real/set: the checks of the set view, made by the stages up to the look. RUN/real/shots: the checks of
        the shots' versions, made from stage 4 on: `redo.py --from 4-shots` moves that folder away with those stages."""
        return self.root / ('set' if key.startswith('look_') else 'shots')

    def folder(self, key):
        return self.area(key) / key

    def begin(self, stage, sid, name, frame, crops, cuts, tells=True, still=True, frame_no=None, size=None, group=None):
        """Write down what one check looks at: the frame, the first `cuts` of our cuts copied as they are, the seed.
        crops: dicts with k, file, box (pixels in the frame, or None), package. tells: also ask what gives it away.
        Nothing is asked here (poll does that). Returns the key."""
        key = '%s_%s' % (stage, name)
        d = self.folder(key)
        if (d / 'plan.json').exists() or not crops:
            return key if crops else None
        kept = []
        for c in crops[:max(1, cuts)]:
            dst = d / 'pics' / ('ours_%s%s' % (c['k'], Path(c['file']).suffix.lower()))
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(c['file'], dst)
            wh = picture_size(dst)
            if not wh:
                continue
            kept.append(dict(k=c['k'], file=str(dst.relative_to(d)), size=list(wh), side=min(wh), box=c.get('box'), package=c.get('package'), place=cell(c.get('box'), size)))
        if not kept:
            return None
        write(d / 'plan.json', dict(version=1, key=key, stage=stage, shot=sid, name=name, frame=str(frame), frame_no=frame_no, tells=bool(tells), still=bool(still),
                                    group=group, seed=self.seed(key), born=time.time(), crops=kept))
        return key

    def _sort_plan(self, d, plan, index):
        """The first question of a check: what do our cuts show, in the words of the index? (The seat is not told that
        they are renders: its answer to "taken by a camera?" is the first blind look at them.)"""
        f = d / 'sort.json'
        if f.exists():
            return read(f)
        count = {}
        for e in index['pictures'].values():
            if e['photo']:
                for k in e['kinds']:
                    count[k] = count.get(k, 0) + 1
        vocabulary = sorted(sorted(count), key=lambda k: -count[k])[:40]
        pics = [[str(thumb(d / c['file'], d / 'pics' / ('sort_%s.jpg' % c['k']))), 'P%d.jpg' % (i + 1)] for i, c in enumerate(plan['crops'])]
        fam = self.families()
        sort = dict(name='zr_%s_s' % plan['key'], model=fam[plan['seed'] % len(fam)], schema='realindex_schema.json',
                    prompt=index_text(len(pics), vocabulary), pictures=pics, kind='sort')
        write(f, sort)
        return sort

    def _draw(self, d, plan, index, kinds):
        """The rest of a check, drawn once with the check's seed: for each cut of ours the photographs to show beside
        it, the squares as they are sent, the order of the letters, the seats. Written before the first seat is asked."""
        f = d / 'tasks.json'
        if f.exists():
            return read(f)
        rnd = random.Random(plan['seed'])
        photos = sorted(n for n, e in index['pictures'].items() if e['photo'] and (self.img / n).is_file())
        used, groups, tasks, fam = {}, [], [], self.families()
        for ci, c in enumerate(plan['crops']):
            mine = kinds.get(c['k']) or []
            floor = min(LEAST, c['side'] - c['side'] % 8)
            cands = []
            for n in photos:
                score, box, fits = likeness(mine, index['pictures'][n])
                x, y, side = ref_square(index['pictures'][n]['size'], box, floor)
                if side >= floor:               # the best fit first; among equals the photograph shown least so far, then one with a box, then chance
                    cands.append((-round(score * 4) / 4, used.get(n, 0), box is None, -score, rnd.random(), n, [x, y, side], fits))
            cands.sort()
            pick = [(-c[3], c[5], c[6], c[7]) for c in cands[:4]]      # (score, name, square, the kind of ours it fits)
            if len(pick) < 3:
                groups.append(dict(crop=c['k'], kinds=mine, left_out='fewer than three photographs are large enough'))
                continue
            for p in pick:
                used[p[1]] = used.get(p[1], 0) + 1
            matched = pick[2][0] >= MATCH
            side = min([SIDE, c['side']] + [p[2][2] for p in pick])
            side -= side % 8
            ours = square(d / c['file'], d / 'pics' / ('%s_ours.jpg' % c['k']), (c['size'][0] - c['side']) // 2, (c['size'][1] - c['side']) // 2, c['side'], side)
            refs = [dict(name=p[1], square=p[2], score=p[0], file=str(square(self.img / p[1], d / 'pics' / ('%s_r%d.jpg' % (c['k'], i + 1)), p[2][0], p[2][1], p[2][2], side)))
                    for i, p in enumerate(pick)]
            kind = ', '.join(k for k in mine if any(p[3] == k for p in pick[:3])) if matched else ''
            order = [0, 1, 2, 3]
            rnd.shuffle(order)                      # position -> which picture: 0 is ours, 1..3 the photographs
            g = dict(crop=c['k'], kinds=mine, matched=matched, kind=kind, side=side, refs=[dict(name=r['name'], square=r['square'], score=r['score']) for r in refs],
                     ours=LETTERS[order.index(0)], order=order)
            lineup = [[str(ours) if o == 0 else refs[o - 1]['file'], LETTERS[i] + '.jpg'] for i, o in enumerate(order)]
            for j in range(self.seats()):
                tasks.append(dict(name='zr_%s_l%d%d' % (plan['key'], ci + 1, j), kind='lineup', crop=c['k'], model=fam[(j + ci) % len(fam)], schema='lineup_schema.json',
                                  prompt=lineup_text(kind), pictures=lineup))
            if plan['tells']:
                shown = [[str(ours), 'OURS.jpg']] + [[r['file'], 'REF%d.jpg' % (i + 1)] for i, r in enumerate(refs[:3])]
                for j in range(self.seats()):
                    tasks.append(dict(name='zr_%s_t%d%d' % (plan['key'], ci + 1, j), kind='tells', crop=c['k'], model=fam[(j + ci + 1) % len(fam)], schema='tells_schema.json',
                                      prompt=tells_text(kind, plan['still'], plan['stage'] == 'look'), pictures=shown))
            groups.append(g)
        # controls: four photographs and nothing of ours, for a share of the line-ups (at least one where the share is not 0)
        able = [g for g in groups if 'refs' in g and len(g['refs']) == 4]
        want = min(len(able), max(1, int(round(self.controls() * len(able))))) if self.controls() > 0 and able else 0
        for g in rnd.sample(able, want):
            ci = [c['k'] for c in plan['crops']].index(g['crop'])
            order = [1, 2, 3, 4]
            rnd.shuffle(order)
            g['control'] = order
            shown = [[str(d / 'pics' / ('%s_r%d.jpg' % (g['crop'], o))), LETTERS[i] + '.jpg'] for i, o in enumerate(order)]
            for j in range(self.seats()):
                tasks.append(dict(name='zr_%s_c%d%d' % (plan['key'], ci + 1, j), kind='control', crop=g['crop'], model=fam[(j + ci) % len(fam)], schema='lineup_schema.json',
                                  prompt=lineup_text(g['kind']), pictures=shown))
        got = dict(groups=groups, tasks=tasks, drawn=time.time())
        write(f, got)
        return got

    # ------------------------------------------------------------ a check: one step on, and what it has found
    def _step(self, key, final=False):
        d = self.folder(key)
        plan, index = read(d / 'plan.json'), self.the_index()
        if not plan or not index:
            return None
        measure = (self._measure('zr_m_' + (plan.get('group') or key), self._frames(plan), self.area(key) / 'measure') or {}).get(key)
        sort = self._sort_plan(d, plan, index)
        how, a = self._seat(sort, final)
        kinds, glance = {}, None
        if how == 'in':
            rows = [e for e in a.get('pictures') or [] if isinstance(e, dict)]
            for i, c in enumerate(plan['crops']):
                e = next((e for e in rows if re.fullmatch(r'P%d(\.jpg)?' % (i + 1), str(e.get('name', '')).strip())), rows[i] if i < len(rows) else None)
                v = valid_index(e) if e else None
                if v:
                    kinds[c['k']] = v['kinds']
                    c['camera'] = v['camera']
            glance = dict(shown=len(plan['crops']), photograph=sum(1 for c in plan['crops'] if c.get('camera') == 'yes'))
        elif (how == 'out' and not final and not (d / 'tasks.json').exists()
              and time.time() - float((lib.C.SUB.get(sort['name']) or {}).get('born') or time.time()) < SORT_WAIT):
            return None                             # the sorting seat is still at it: the photographs are drawn when it has answered
        if not (d / 'tasks.json').exists() and (final or self.g.get('COLLECT')):
            return None
        drawn = self._draw(d, plan, index, kinds)
        got = {t['name']: self._seat(t, final) for t in drawn['tasks']}
        out = self._count(plan, drawn, got, glance, measure, index)
        out['asked_at'] = max([float((lib.C.SUB.get(t['name']) or {}).get('born') or 0) for t in drawn['tasks']] or [0])
        if read(d / 'out.json') != out:
            write(d / 'out.json', out)
        return out

    def _frames(self, plan):
        """The frames one measure task reads: the check's own frame, or those of all the checks of its group."""
        if not plan.get('group'):
            return [(plan['key'], plan['frame'])]
        rows = [read(p) for p in sorted(self.area(plan['key']).glob('*/plan.json'))]
        return [(p['key'], p['frame']) for p in rows if p and p.get('group') == plan['group']]

    def _count(self, plan, drawn, got, glance, measure, index):
        lu, ct, tells, passes, asked = dict(asked=0, answered=0, found=0, wrong=0, none=0), dict(asked=0, answered=0, picked=0, none=0), [], dict(yes=0, almost=0, no=0), 0
        groups = {g['crop']: g for g in drawn['groups']}
        per = {k: dict(lineup=dict(answered=0, found=0, wrong=0), tells_asked=0) for k in groups}      # the same counts for each cut (the notes of a package)
        for t in drawn['tasks']:
            how, a = got[t['name']]
            g = groups[t['crop']]
            if t['kind'] == 'lineup':
                lu['asked'] += how != 'unasked'
                if how == 'in':
                    what = 'found' if a['pick'] == g['ours'] else 'none' if a['pick'] == 'none' else 'wrong'
                    lu['answered'] += 1
                    lu[what] += 1
                    per[t['crop']]['lineup']['answered'] += 1
                    per[t['crop']]['lineup'][what] = per[t['crop']]['lineup'].get(what, 0) + 1
            elif t['kind'] == 'control':
                ct['asked'] += how != 'unasked'
                if how == 'in':
                    ct['answered'] += 1
                    ct['none' if a['pick'] == 'none' else 'picked'] += 1
            else:
                asked += how == 'in'
                if how == 'in':
                    per[t['crop']]['tells_asked'] += 1
                    passes[a['passes']] += 1
                    for rank, x in enumerate(a['tells'][:5]):
                        ref = g['refs'][int(x['ref'][3]) - 1] if x['ref'] != 'none' else None
                        if ' '.join(x['what'].lower().split()).strip('. ') in ('none', 'nothing', 'n/a'):
                            continue
                        size = (index['pictures'].get(ref['name']) or {}).get('size') if ref else None
                        sq = ref['square'] if ref else None
                        part = '' if not size else 'whole' if sq[2] >= .8 * min(size) else cell([sq[0], sq[1], sq[0] + sq[2], sq[1] + sq[2]], size)
                        tells.append(dict(seat=t['name'], rank=rank, crop=t['crop'], where=x['where'], on=' '.join(x['on'].split()), what=' '.join(x['what'].split()),
                                          instead=re.sub(r'^\s*REF\s?[123]\s*[,:;.-]*\s*', '', ' '.join(x['instead'].split())) or 'none', kind=x['kind'],
                                          file=ref['name'] if ref else None, part=part))
        every = [got[t['name']][0] for t in drawn['tasks']]
        crops = [dict(k=c['k'], package=c.get('package'), place=c.get('place'), box=c.get('box'), camera=c.get('camera'), kinds=groups[c['k']].get('kinds'),
                      matched=groups[c['k']].get('matched'), left_out=groups[c['k']].get('left_out'), photographs=[r['name'] for r in groups[c['k']].get('refs', [])],
                      side=groups[c['k']].get('side'), **per[c['k']]) for c in plan['crops'] if c['k'] in groups]
        return dict(key=plan['key'], stage=plan['stage'], shot=plan['shot'], name=plan['name'], frame_no=plan.get('frame_no'), cuts=len(plan['crops']),
                    complete='out' not in every and 'unasked' not in every, seats=dict(asked=sum(1 for h in every if h != 'unasked'), answered=every.count('in'),
                                                                                    void=every.count('void'), unasked=every.count('unasked')),
                    first_glance=glance, lineup=lu, control=ct, rate=round(lu['found'] / float(lu['answered']), 3) if lu['answered'] else None,
                    matched=all(c.get('matched') for c in crops) if crops else False, passes=passes, tells_asked=asked, tells=top_tells(tells),
                    all_tells=len(tells), named=sorted(tells, key=lambda t: (t['seat'], t['rank'])), measure=measure, crops=crops)

    def checks(self, stage=None):
        return sorted(p.parent.name for p in self.root.glob('*/*/plan.json') if p.parent.parent.name in ('set', 'shots')
                      and (stage is None or p.parent.name.startswith(stage + '_')))

    # ------------------------------------------------------------ everything one step on
    def poll(self, final=False):
        """Called wherever the scene waits for something else: hand out what can be handed out, take in what has come,
        pass the notes on, rewrite the table. Never waits."""
        if self.mode() == 'off' or self.skip() or not self.root.is_dir():
            return
        self.guarded(self._poll, None, final)

    def _poll(self, final=False):
        self._index_step(final)
        if not self.the_index():
            return
        self._reference()                           # measured once, as soon as the index is there: the sessions read it too
        outs = {}
        for key in self.checks():
            o = self.guarded(self._step, None, key, final)
            if o:
                outs[key] = o
        if self.mode() == 'notes':
            for key, o in outs.items():
                if o['stage'] == 'look':
                    self.guarded(self._look_notes, None, key, o, final)
        self._table(outs)

    # ------------------------------------------------------------ the notes: the one way out
    def hand_on(self, where, text, items, key, append=False, state='note'):
        """THE writer of this package's notes. Each finding is kept in the shape of the run's ledger of findings
        (source "real") in notes.json beside its check, and the text is written where its readers find it (appended
        to a notes file of a package, or as a file of its own). `key` (check:what) names the delivery: a delivery
        made is not made again. state: 'note' (the text reaches its readers here) or 'open' (the text is only kept:
        a triage seat decides what its reader is told)."""
        file = self.area(key) / 'notes.json'        # kept with the checks it comes from (redo.py moves both together)
        book = read(file, dict(version=1, items=[], handed={}))
        where = Path(where)
        head = text.split('\n', 1)[0]
        old = where.read_text() if append and where.exists() else ''
        there = bool(head) and head in old           # a file others write too, and one that a redo takes away: the text itself says whether it is there
        if key in book['handed'] and (there or not append):
            return False
        have = {i['id'] for i in book['items']}
        book['items'] += [dict(i, state=state) for i in items if i['id'] not in have]
        if not there:
            write(where, old + text)
        book['handed'][key] = dict(where=str(where), at=time.time(), items=[i['id'] for i in items], state=state)
        write(file, book)
        return True

    def by_ledger(self):
        """What gave an elected version away goes to the triage seat of its shot (closure.py with `closure: "act"`),
        which turns it into notes for the fix author or dismisses it, and not straight into REVIEW.md."""
        try:
            return closure is not None and closure.mode(self.cfg()) == 'act'
        except Exception:
            return False

    def to_ledger(self, items):
        """Into the run's ledger of findings, where the harness has one, through closure.add and nothing else: the
        finding is open there, and what becomes of it is the ledger's business. The same finding again changes
        nothing, and never what a seat has said of it since."""
        if closure is None:
            return 0
        keys = ('pictures', 'fact') + (('view', 'seats') if owner.on(self.cfg()) else ())
        for i in items:
            more = {k: i[k] for k in keys if i.get(k)}
            closure.add(Path(self.g['RUN']), 'real', i['shot'], i['id'].split(':', 2)[2], i['text'], level=i['level'], frames=i['frames'], version=i['version'], **more)
        return len(items)

    def witnesses(self, o):
        """An elected tell can span several cuts. Give each seat the cut it saw when checking a repair."""
        if not o.get('tells'):
            return
        if o.get('stage') != 'lock' or not owner.on(self.cfg()):
            for i, t in enumerate(o['tells'], 1):
                yield i, t, {}
            return
        tasks = read(self.folder(o['key']) / 'tasks.json')['tasks']
        models = {t['name']: t['model'] for t in tasks if t['kind'] == 'tells'}
        for i, group in enumerate(tell_groups(o['named']), 1):
            by_crop = {}
            for t in group:
                by_crop.setdefault(t['crop'], []).append(t)
            for crop, rows in by_crop.items():
                key = i if crop == group[0]['crop'] else '%d:%s' % (i, crop)
                seats = [dict(name=k, model=models[k]) for k in dict.fromkeys(t['seat'] for t in rows)]
                yield key, dict(rows[0], seats=o['tells'][i - 1]['seats']), dict(view='crop_%s.png' % crop, seats=seats)

    def items(self, o):
        """The findings of one check as the ledger of findings takes them: a text that can be read alone, and for a
        thing the judges named the cut of ours and the photograph that shows it right, as the judges saw them."""
        d, out = self.folder(o['key']), []
        when = [o['frame_no'], o['frame_no']] if o.get('frame_no') else None
        for key, t, more in self.witnesses(o):
            c = next((c for c in o.get('crops') or [] if c['k'] == t['crop']), {})
            pics = [d / 'pics' / ('%s_ours.jpg' % t['crop'])]
            if t.get('file') in (c.get('photographs') or []):
                pics.append(d / 'pics' / ('%s_r%d.jpg' % (t['crop'], c['photographs'].index(t['file']) + 1)))
            pics = [str(f) for f in pics if f.is_file()]
            place = '%s%s' % (('at the %s of the frame, ' % c['place']) if c.get('place') else '', 'everywhere in that cut' if t['where'] == 'everywhere' else 'at the %s of that cut' % t['where'])
            text = ('Beside real photographs of the same kind of thing this gives the frame away as a render [%s]: %s (%s): %s. %s'
                    % (t['kind'], t['on'].rstrip('.:'), place, t['what'].rstrip('.'),
                       ('The photograph `ref/img/%s` shows instead: %s.' % (t['file'], t['instead'].rstrip('.'))) if t.get('file') else 'A camera would show: %s.' % t['instead'].rstrip('.')))
            fact = ('' if not pics else 'The picture of this finding is a square cut of the frame, as judges saw it beside real photographs.' if len(pics) == 1 else
                    'The first picture of this finding is a square cut of the frame, the second a real photograph of the same kind of thing; judges saw them side by side.')
            out.append(dict(id='real:%s:%s:%s' % (o['shot'], o['key'], key), source='real', shot=o['shot'], frames=when, text=text, level='address' if t['seats'] >= 2 else 'report',
                            state='note', by='real_check', why='%d of %d judges named it; the photograph that shows it right: %s' % (t['seats'], o['tells_asked'] or t['seats'], t.get('file') or 'none'),
                            version=o['name'], at=time.time(), pictures=pics, fact=fact, **more))
        for j, x in enumerate((o.get('measure') or {}).get('sentences') or []):
            out.append(dict(id='real:%s:%s:m%d' % (o['shot'], o['key'], j + 1), source='real', shot=o['shot'], frames=when,
                            text='Measured on the whole frame against the photographs of the reference pack: ' + x, level='report', state='note', by='photostats',
                            why='a number of the frame lies outside what the photographs of the pack span (kit/photostats.py)', version=o['name'], at=time.time(), pictures=[], fact=''))
        return out

    def _look_notes(self, key, o, final=False):
        """What the look at the set found goes to the round-2 builders (out/notes/<package>.md) and to the shot
        authors (~/work/realcheck/<shot>.md), once: when the check is complete, or as it stands after LOOK_WAIT."""
        if not (o['complete'] or final or time.time() - o['asked_at'] > LOOK_WAIT) or not (o['lineup']['answered'] or o['tells']):
            return
        for pid in sorted({c['package'] for c in o['crops'] if c.get('package')}):
            text = check_text(o, package=pid)
            if text:
                self.hand_on(Path(self.g['NOTES']) / (pid + '.md'), text, [i for i in self.items(o) if i['by'] == 'real_check'], key + ':notes:' + pid, append=True)
        self.hand_on(self.root / 'pub' / (o['shot'] + '.md'), check_text(o), self.items(o), key + ':shot')

    def elected(self, sh):
        """Stage 5, before anything is written for the fix sessions (and before the triage seats of the ledger are
        asked): the check of each elected version is taken as it stands (no answer is waited for) and frozen; its
        findings are in the ledger from here on. sh: the record of stage 4."""
        if self.mode() != 'notes' or not self.active():
            return
        self.guarded(self._elected, None, sh)

    def _elected(self, sh):
        if float(self.val('fix_min', 1) or 0) <= 0 and not owner.on(self.cfg()):
            return
        for sid, r in sorted(((sh or {}).get('shots') or {}).items()):
            if isinstance(r, dict) and r.get('winner'):
                self.guarded(self._review, None, sid, r['winner'])
        mine = [i for i in self.notes() if ':lock_' in i['id']]   # (each time: after a kill between the two files or a redo the ledger has them again)
        self.guarded(self.to_ledger, None, mine)
        if self.by_ledger():
            self.say('real check: what gave the elected versions away is in the ledger of findings (closure "act"): its triage seats decide what the fix sessions are told')

    def review(self, sid, win, text, any_finding):
        """Stage 5, when the review of a shot's fix session is written: what the check of the elected version found,
        added to its REVIEW.md. The text is frozen the first time (also when empty), so that a restart writes the same
        file. A tell that two judges named may open the fix session; nothing here closes or refuses anything. In a
        run whose ledger acts (by_ledger) nothing is added: the triage seat's notes are what the author reads."""
        if self.mode() != 'notes' or not win or not self.active():
            return text, any_finding
        got = self.guarded(self._review, None, sid, win)
        return (text + got[0], any_finding or got[1]) if got else (text, any_finding)

    def _review(self, sid, win):
        key = 'lock_' + win
        d = self.folder(key)
        if not (d / 'review.json').exists():
            plan = read(d / 'plan.json')
            o = self._step(key) if plan else None       # as it stands: nothing is waited for
            body = check_text(o) if o and (o['lineup']['answered'] or o['tells'] or (o.get('measure') or {}).get('sentences')) else ''
            strong = bool(o) and any(t['seats'] >= 2 for t in o['tells']) and (o['rate'] or 0) >= .5
            route = 'ledger' if self.by_ledger() else 'review'
            if body:
                self.hand_on(d / 'review.md', body, self.items(o), key + ':review', state='open' if route == 'ledger' else 'note')
            write(d / 'review.json', dict(strong=strong and bool(body), at=time.time(), complete=bool(o and o['complete']), route=route))
        rec = read(d / 'review.json') or {}
        if rec.get('route') == 'ledger':
            return '', False
        return (d / 'review.md').read_text() if (d / 'review.md').exists() else '', bool(rec.get('strong'))

    # ------------------------------------------------------------ the stages
    def look(self, use):
        """End of stage 3: light and cameras are chosen. One check per shot on its set view; the measure reads all the
        shots together. Returns what goes into the stage's record ({} when off)."""
        if self.mode() == 'off':
            return {}
        return self.guarded(self._look, {}, use)

    def _look(self, use):
        if not self.active():
            return {}
        for sid, view in sorted((use.get('views') or {}).items()):
            frame = Path(use['out']) / 'views' / (sid + '.png')
            if not isinstance(view, dict) or not frame.is_file():
                continue
            rows = []
            for pid, p in (view.get('packages') or {}).items():
                for i, c in enumerate((p or {}).get('crops') or []):
                    if (frame.parent / c['file']).is_file():
                        rows.append((i, -float(c.get('share_of_crop') or (p or {}).get('pixel_share') or 0), pid, c))
            rows.sort(key=lambda r: r[:3])            # the first cut of every package before anybody's second, the fullest first
            crops = [dict(k='%s%d' % (pid, i + 1), file=frame.parent / c['file'], box=c.get('box'), package=pid) for i, _, pid, c in rows]
            self.begin('look', sid, sid, frame, crops, self.ncrops(), still=True, frame_no=view.get('frame'), size=picture_size(frame), group='look')
        self._poll()
        return self.record('look')

    def lock_inputs(self, folder):
        """The frame and the cuts a lock or a finish leaves in its check folder: the middle frame at full size, the
        1:1 cuts (subject, centre, left, right, bottom) with their boxes; cuts of the same box count once."""
        chk = Path(folder) / 'check'
        rec = read(chk / 'check.json', {}) or {}
        proofs = rec.get('proofs') or {}
        if (chk / 'mid.png').is_file():
            frame = chk / 'mid.png'
        else:
            full = sorted((-(v.get('size') or [0])[0], k) for k, v in proofs.items() if k.startswith('proof_f') and isinstance(v, dict))
            frame = chk / (full[0][1] if full else 'none')
        crops, seen = [], set()
        for k in 'sclrb':
            f, box = chk / ('crop_%s.png' % k), (proofs.get('crop_%s.png' % k) or {}).get('box')
            if f.is_file() and (box is None or tuple(box) not in seen):
                seen.add(tuple(box) if box else k)
                crops.append(dict(k=k, file=f, box=box))
        m = re.search(r'f(\d+)', frame.name)
        still = (rec.get('shutter') or {}).get('proofs') == 'off'      # the shot has motion blur and its proofs were rendered without
        return (frame if frame.is_file() else None), crops, int(m.group(1)) if m else None, still

    def locks(self, shots, cands):
        """Stage 4, when the versions of the shots are locked and the judges who decide have been handed out: one check
        per valid version, on half the cuts."""
        if self.mode() == 'off':
            return
        self.guarded(self._locks, None, shots, cands)

    def _locks(self, shots, cands):
        if not self.active():
            return
        for s in shots:
            for e in cands[s['id']]:
                if e.get('valid'):
                    frame, crops, no, still = self.lock_inputs(e['dir'])
                    if frame:
                        if owner.on(self.cfg()):
                            # A long take has several full-size proofs. Its square cuts always come from the middle.
                            no = (s['frames'] + 1) // 2
                            frame = frame.with_name('proof_f%03d.png' % no)
                        self.begin('lock', s['id'], e['name'], frame, crops, self.ncrops() // 2, still=still, frame_no=no, size=picture_size(frame))
        self._poll()

    def beside(self, seats):
        """When the seats of a round that decide have been handed out: the checks move on beside them until every check
        has drawn its photographs and handed its seats out (that needs the sorting seat's answer), or the deciding
        seats have ended, whichever is first. It ends no later than the scheduler's own wait for those seats would."""
        if self.mode() == 'off' or not self.active():
            return
        self.guarded(self._beside, None, seats)

    def _beside(self, seats):
        names = sorted(x[0] for x in seats if x[0] in lib.C.SUB)
        limit = time.time() + SORT_WAIT + 60
        while (time.time() < limit and not all(self._task_done(n) for n in names)
               and not all((self.folder(k) / 'tasks.json').exists() for k in self.checks('lock'))):
            self.poll()
            time.sleep(5)
        self.poll()

    def fixed(self, res):
        """End of stage 5: an accepted fix is a new version of its shot: checked (in full where no finish follows)."""
        if self.mode() == 'off':
            return {}
        return self.guarded(self._after, {}, res, 'fix')

    def finished(self, res):
        """End of stage 5b: the finish that goes to the farm is checked in full."""
        if self.mode() == 'off':
            return {}
        return self.guarded(self._after, {}, res, 'finish')

    def _after(self, res, stage):
        if not self.active():
            return {}
        last = stage == 'finish' or not self.val('look_pass')
        for sid, f in sorted((res.get('shots') or {}).items()):
            new = f.get('fixed') if stage == 'fix' else f.get('look')
            where = Path(f['dir']) if stage == 'fix' and f.get('dir') else Path(f['blend']).parent if f.get('blend') else None
            if not new or not where:
                continue
            frame, crops, no, still = self.lock_inputs(where)
            if stage == 'finish' and frame:           # a finish leaves two cuts; the others are cut here at the boxes of its lock
                crops = self._more_crops(sid, frame, crops, Path(f['dir']) if f.get('dir') else None)
            if frame:
                self.begin(stage, sid, sid, frame, crops, self.ncrops() if stage == 'finish' else self.ncrops() // 2, tells=last, still=still, frame_no=no,
                           size=picture_size(frame))
        self._poll()
        return self.record('lock', 'fix', 'finish')

    def _more_crops(self, sid, frame, crops, lock):
        if not lock:
            return crops
        boxes = (read(lock / 'check' / 'check.json', {}) or {}).get('proofs') or {}
        for k in 'sclrb':
            box = (boxes.get('crop_%s.png' % k) or {}).get('box')
            c = next((c for c in crops if c['k'] == k), None)
            if c is not None and c.get('box') is None:
                c['box'] = box
            if c is None and box and tuple(box) not in {tuple(x['box']) for x in crops if x.get('box')}:
                dst = self.folder('finish_' + sid) / 'cut' / ('crop_%s.png' % k)
                dst.parent.mkdir(parents=True, exist_ok=True)
                p = subprocess.run([ffmpeg(), '-nostdin', '-v', 'error', '-y', '-i', str(frame), '-vf', 'crop=%d:%d:%d:%d' % (box[2] - box[0], box[3] - box[1], box[0], box[1]),
                                    '-frames:v', '1', str(dst)], capture_output=True, timeout=120)
                if not p.returncode and dst.is_file():
                    crops.append(dict(k=k, file=dst, box=box))
        return crops

    def record(self, *stages):
        """For a stage's record: the checks of these stages as they stand (the table has them as they end)."""
        if self.mode() == 'off':
            return {}
        return self.guarded(self._record, {}, *stages)

    def _record(self, *stages):
        rows = {}
        for key in self.checks():
            o = read(self.folder(key) / 'out.json')
            if key.split('_')[0] in stages:
                rows[key] = dict(shot=o['shot'], version=o['name'], rate=o['rate'], lineup=o['lineup'], control=o['control'], tells=len(o['tells']),
                                 complete=o['complete']) if o else dict(asked=False)
        return dict(real=dict(mode=self.mode(), checks=rows)) if rows else {}

    def notes(self):
        """Every finding this package has passed on, in the shape of the run's ledger of findings."""
        return [i for a in ('set', 'shots') for i in (read(self.root / a / 'notes.json') or {}).get('items') or []]

    def end(self):
        """After the film: the table is written as it stands, without waiting. What comes later is taken in by
        `python3 checks/realcheck.py RUN`."""
        if self.mode() == 'off' or not self.active():
            return
        self.guarded(self._end, None)

    def _end(self):
        self._poll()
        t = read(Path(self.g['RUN']) / 'reports' / 'real.json') or {}
        self.log('real check:', json.dumps(t.get('totals')))

    # ------------------------------------------------------------ the table
    def _table(self, outs=None):
        outs = outs if outs is not None else {k: read(self.folder(k) / 'out.json') for k in self.checks()}
        outs = {k: o for k, o in outs.items() if o}
        index = self.the_index() or {}
        tot = dict(lineup=dict(asked=0, answered=0, found=0, wrong=0, none=0), control=dict(asked=0, answered=0, picked=0, none=0), seats=dict(asked=0, answered=0, void=0, unasked=0))
        for o in outs.values():
            for part in tot:
                for k in tot[part]:
                    tot[part][k] += o[part][k]
        tot['rate'] = round(tot['lineup']['found'] / float(tot['lineup']['answered']), 3) if tot['lineup']['answered'] else None
        tot['control_rate'] = round(tot['control']['picked'] / float(tot['control']['answered']), 3) if tot['control']['answered'] else None
        tot['index_questions'] = index.get('asked', 0)
        tot['judge_calls'] = tot['seats']['asked'] + index.get('asked', 0) + sum(1 for k in outs if (Path(lib.C.RUN) / 'tasks' / ('zr_%s_s.json' % k)).exists())
        table = dict(version=1, mode=self.mode(), index=dict(source=index.get('source'), pictures=len(index.get('pictures') or {}),
                                                             photographs=sum(1 for e in (index.get('pictures') or {}).values() if e['photo']),
                                                             asked=index.get('asked', 0), answered=index.get('answered', 0)),
                     totals=tot, checks=outs, notes=sorted(k for a in ('set', 'shots') for k in (read(self.root / a / 'notes.json') or {}).get('handed') or {}))
        f = Path(self.g['RUN']) / 'reports' / 'real.json'
        if read(f) != table:
            write(f, table)


def main(argv):
    """python3 checks/realcheck.py RUN : take in what arrived after the scene ended and rewrite RUN/reports/real.json.
    It asks nobody and starts nothing."""
    run = Path(argv[0]).resolve()
    lib.C.RUN, lib.C.S, lib.C.Q = run, run / 's', run / 'q'
    cfg = read(run / 'config.json') or {}
    real = Real(dict(CFG=cfg, RUN=run, REF=run / 'ref', NOTES=run / 'notes', ROLES=Path(__file__).resolve().parent.parent / 'roles', log=print, COLLECT=True))
    if real.val('ref'):
        real.g['REF'] = Path(real.val('ref'))
    if real.mode() == 'off':
        print('real_check is off in this run')
        return 0
    real.poll(final=True)
    print(json.dumps((read(run / 'reports' / 'real.json') or {}).get('totals'), indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
