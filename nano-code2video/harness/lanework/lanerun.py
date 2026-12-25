# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""lanerun.py: what the scene scheduler and the film driver do for the optional lanes (lanes.py): graphics on the
picture, 2D design sequences, archive material, people in the distance.

sched.py holds one object of this module and calls it in one line each (docs/LANES.md has the whole picture):

    LANES.scene_tail()              the text after SCENE.md, for the sessions of a scene that was passed a lane
    LANES.shot_row(raw, row)        norm_contracts: a shot's own "info", the director's answer (default: none)
    LANES.contract(file, c, note)   hand_over: the "people" block of the contract; what this scene may use and its licences
    LANES.task_kw(kw)               sessions and code tasks: the film's archive pack, read-only
    LANES.ask(sh)                   after the shots are chosen: the cold read's list of what a viewer could not tell is
                                    the occasion to ask the director's question for those shots (default answer: no)
    LANES.begin(fx)                 before the farm: one design session for each shot with a trigger, the checks of
                                    people and archive material in the saved shots; nothing is waited for
    LANES.printed(plan)             before the clip: the graphics are printed over the farm's frames, compared blind
                                    with the plain frames, and kept only by the keep rule; {} or the frames that go on
    LANES.sequence()                a scene that is a 2D design sequence: made, painted on CPUs and cut here

film.py calls the functions at the end of this file. The rules of every entry point:
  - with no lane on it returns its empty value at once, reads no file of the lanes and writes nothing;
  - it never raises and never stops or fails a scene: what goes wrong is written to RUN/lanes/record.json and the
    scene goes on as it would without the lane. A design session that fails or is late leaves the plain frames;
  - it waits only where it says so, and never longer than the clock of the task it waits for or its own budget
    (`gfx_wait_min`).
Config keys of a scene (all optional): gfx_min 20 (the design session), gfx_print_min 20, gfx_wait_min 45 (everything
after the farm), gfx_pairs 2 (frames compared), gfx_judges 2 (Codex judges per frame; one Claude judge is added when
`fable` is on), gfx_model 'codex', lane_check_min 10, design_paint_min (computed from the length when absent).
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

import c2vtree

HERE = c2vtree.ROOT
import figureplan  # noqa: E402
import lanes  # noqa: E402
from lib import QuestionChanged, copy_into  # noqa: E402
from deliver import RecordError  # noqa: E402

KEEP_SCHEMA, NEED_SCHEMA = 'infokeep_schema.json', 'infoneed_schema.json'
DEFAULTS = dict(gfx_min=20, gfx_print_min=20, gfx_wait_min=45, gfx_pairs=2, gfx_judges=2, gfx_model='codex', lane_check_min=10,
                design_paint_min=None, archive_min=25, archive_model='codex')
# the one reason a shot stays plain that is the lane's own rule and not a loss (what else leaves a shot plain is written
# into the scene's delivery record: lacks())
KEEP_RULE = 'the keep rule: the graphics must win "understands more" and must not lose "fits the film"'
ASKED = dict(director='The director asked that it carry', brief='The brief of this film asks that it carry',
             coldread='Someone who read the plan of this scene without knowing the film could not tell it, and the director '
                      'decided that the shot must carry')


def options(cfg):
    """The lanes' own settings of a scene, read by their names (configref.py finds them so; docs/CONFIG.md, docs/LANES.md)."""
    return dict(gfx_min=cfg.get('gfx_min', 20), gfx_print_min=cfg.get('gfx_print_min', 20), gfx_wait_min=cfg.get('gfx_wait_min', 45),
                gfx_pairs=cfg.get('gfx_pairs', 2), gfx_judges=cfg.get('gfx_judges', 2), gfx_model=cfg.get('gfx_model', 'codex'),
                lane_check_min=cfg.get('lane_check_min', 10), design_paint_min=cfg.get('design_paint_min'))


from fileio import read_json as read
from fileio import write_json_sorted as write


def assets_dir(cfg=None):
    """The asset library as the scheduler sees it (the sessions see it as ~/assets)."""
    return Path((cfg or {}).get('assets_dir') or HERE.parent.parent / 'assets')


def people_block(v, ids):
    """The "people" block of a lead's contract, as far as it can be used: None when it names no role with a place.
    The clips always come from the asset library: a contract cannot point at another folder."""
    if not isinstance(v, dict) or not isinstance(v.get('roles'), list):
        return None
    roles = []
    for r in v['roles']:
        if not isinstance(r, dict) or not str(r.get('id') or '').strip():
            continue
        if not any(isinstance(r.get(k), list) and r[k] for k in ('paths', 'spots')):
            continue
        r = dict(r)
        if 'shots' in r:
            r['shots'] = [x for x in (re.sub(r'[^A-Z0-9]', '', str(s).upper())[:4] for s in (r['shots'] if isinstance(r['shots'], list) else [])) if x in ids]
            if not r['shots']:
                continue
        roles.append(r)
    if not roles:
        return None
    out = {k: v[k] for k in ('seed', 'ground', 'collection', 'outfits') if k in v}
    out.update(library='~/assets/' + lanes.MOCAP, roles=roles)
    try:
        json.dumps(out)
    except (TypeError, ValueError):
        return None
    return out


def people_check_cmd(blend, sid):
    """The command of the people check of one saved shot (kit/people/people.py check), in a task that sees the
    folder of the shot file as ~/work/src. It ends well when the check wrote its report, whatever it found."""
    return ('cd ~/work && blender -b src/%s --disable-autoexec -t 4 --python-exit-code 1 -P ~/kit/people/people.py -- '
            'check out/contracts.json --shot %s --out out/people.json > out/people.log 2>&1; test -s out/people.json' % (blend, sid))


def mocap_licence(cfg=None):
    """What the motion-capture library says about itself (its manifest has the form of an archive manifest: one
    item per clip, with the licence, the sentence that grants the use, and "recheck" where it must be read again).
    None when the library is not installed."""
    m = read(assets_dir(cfg) / lanes.MOCAP / 'MANIFEST.json')
    if not isinstance(m, dict):
        return None
    clips = [c for c in m.get('items') or [] if isinstance(c, dict)]
    return dict(manifest='~/assets/%s/MANIFEST.json' % lanes.MOCAP, clips=len(clips),
                licence=sorted({str(c.get('licence')) for c in clips if c.get('licence')}),
                acknowledgment=sorted({str(c.get('acknowledgment')) for c in clips if c.get('acknowledgment')}),
                recheck=sorted({str(c.get('recheck')) for c in clips if c.get('recheck')}))


def archive_kit():
    name = 'c2v_archive_kit'
    if name not in sys.modules:
        import importlib.util
        spec = importlib.util.spec_from_file_location(name, HERE / 'kit' / 'archive' / 'archive.py')
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


def pack_items(pack, only=None):
    """The admitted items of a pack (those named in `only`, when it is given), with what a credit needs."""
    m = read(Path(pack) / 'MANIFEST.json', {}) or {}
    rows = []
    for it in m.get('items') or []:
        if isinstance(it, dict) and (only is None or it.get('id') in only):
            rows.append(dict(id=it.get('id'), what=it.get('what'), licence=it.get('licence'), cls=it.get('class'), recheck=it.get('recheck') or None,
                             credit=it.get('credit') or it.get('author') or it.get('source_url'), acknowledgment=it.get('acknowledgment'),
                             reconstruction=it.get('kind') == 'reconstruction'))
    return rows


class Lanes:
    """The lanes of one scene run. ns: the scheduler's own namespace (its globals), looked up when a call needs it."""

    def __init__(self, ns):
        self.ns = ns
        self._st = None
        self._fx = None

    # ------------------------------------------------------------ small things
    @property
    def cfg(self):
        return self.ns['CFG']

    @property
    def run(self):
        return Path(self.ns['RUN'])

    def opt(self, key):
        v = options(self.cfg)[key]
        return DEFAULTS[key] if v is None else v

    def log(self, *a):
        self.ns['log']('lanes:', *a)

    def state(self):
        if self._st is None:
            try:
                self._st = lanes.state(self.cfg)
            except ValueError as e:               # a misspelt switch: the lanes are off for this scene, and it is said
                self._st = dict(design='off', archive=False, people=False, error=str(e))
        return self._st

    def on(self, lane=None):
        s = self.state()
        if lane is None:
            return s['design'] != 'off' or s['archive'] or s['people']
        return s['design'] != 'off' if lane == 'design' else bool(s[lane])

    def file(self):
        return self.run / 'lanes' / 'record.json'

    def rec(self):
        r = read(self.file(), None) or {}
        for k in ('design', 'people', 'archive'):
            r.setdefault(k, {})
        r.setdefault('notes', [])
        return r

    def save(self, r):
        write(self.file(), r)

    def note(self, where, what):
        """Something that went wrong or was left out: written down for whoever runs the film, and logged."""
        r = self.rec()
        r['notes'].append(dict(at=round(time.time(), 1), where=where, what=str(what)[:600]))
        self.save(r)
        self.log(where + ':', str(what)[:600])
        try:
            import records
            records.event(self.run, 'lane', where=where, what=str(what)[:200])
        except Exception:
            pass

    def safe(self, where, default, fn, *a):
        """Run fn. An error is the lane's, never the scene's: it is noted and `default` is returned."""
        try:
            return fn(*a)
        except (QuestionChanged, RecordError):
            raise
        except Exception as e:
            try:
                self.note(where, 'error; the scene goes on without this: ' + repr(e)[:400])
            except Exception:
                pass
            return default

    def shots(self):
        return (read(Path(self.ns['HAND']) / 'contracts.json', {}) or {}).get('shots') or []

    def done(self, name):
        return (Path(self.ns['Q']) / 'done' / (name + '.json')).exists()

    def wait_for(self, names, until):
        """Wait for tasks: never past `until`, and for none past its own clock. Returns the names that are done."""
        import lib

        def hard(n):
            try:
                return lib._hard(n)
            except Exception:                     # not handed out by this start of the scheduler: the journal knows its clock
                return float((read(self.run / 'tasks' / (n + '.json'), {}) or {}).get('hard') or 0.0)
        pending = [n for n in names if not self.done(n)]
        while pending and time.time() < until:
            now = time.time()
            pending = [n for n in pending if not self.done(n) and now <= hard(n) + 180]
            if pending:
                time.sleep(2)
        got = [n for n in names if self.done(n)]
        try:
            if got:
                self.ns['wait'](got)              # their records, read as every stage reads them; returns at once
        except QuestionChanged:
            raise
        except Exception:
            pass
        return got

    def finish(self, tasks, about, inspect, wait, until=None):
        """Every finishing code task of the lanes passes one place (deliver.finish), after it was waited for: one that
        failed is made once more (config `finish_retry`), why each try failed is kept, and what was lost is written
        down. Returns {key: (the task whose result counts, what it left or None, why not)}."""
        import deliver
        return deliver.finish(self.cfg, tasks, wait, about, inspect=inspect, until=until, log=self.ns['log'])

    def lost(self, key, what, why=None, **more):
        import deliver
        deliver.lack(key, what, why, **more)

    def lacks(self, plan):
        """What this scene was asked to carry and goes without, into its delivery record (deliver.py), so that the
        scene and its film say it in their last line and not only in a file: a shot whose graphics were lost on the
        way (not one the blind comparison decided against: that is the lane's rule), a check of people or archive
        material that did not run. Written again at every start; a row that is no loss any more is taken out. A
        scene in which the lanes did nothing has no record of theirs, and nothing is read or written here."""
        import deliver
        picks = {g['sid'] for g in plan['groups'] if g.get('pick')}
        requested = [str(t.get('says') or '') for t in self.cfg.get('design_info') or []
                     if isinstance(t, dict) and t.get('form') == 'onpicture']
        if not self.file().is_file() and not requested:
            return
        r = self.rec()
        if requested and self.on('design') and not picks:
            if not r['design'].get('shots'):
                deliver.lack('unplaced graphics', 'no shot carries the requested graphics (%s)' % ', '.join(requested))
            else:
                deliver.have('unplaced graphics')
        for sid, e in (r['design'].get('shots') or {}).items():
            if sid in picks:                         # a preview deliberately makes no clip
                continue
            key = 'graphics ' + sid
            if e.get('state') in ('plain', 'asked') and e.get('why') != KEEP_RULE:
                deliver.lack(key, 'shot %s goes out without the graphics it was asked to carry ("%s")' % (sid, str((e.get('trigger') or {}).get('says'))[:120]),
                             e.get('why') or 'the lane stopped before this shot was decided: see lanes/record.json', shot=sid,
                             task=(e.get('print') or {}).get('task') or e.get('print_task'))
            else:
                deliver.have(key)
        for lane, said in (('people', 'the people in shot %s were not checked'), ('archive', 'shot %s was not compared with the archive pack')):
            for sid, e in (r[lane].get('shots') or {}).items():
                key = '%s check %s' % (lane, sid)
                if e.get('state') == 'not checked':
                    deliver.lack(key, said % sid, e.get('why'), shot=sid, task=e.get('task'))
                else:
                    deliver.have(key)

    def pack(self):
        """The film's archive pack as the scheduler sees it, or None."""
        for p in (self.cfg.get('archive_pack'), Path(self.ns['REF']) / 'archive'):
            if p and (Path(p) / 'MANIFEST.json').is_file():
                return Path(p)
        return None

    # ------------------------------------------------------------ texts and the contract
    def scene_tail(self):
        if not self.on():
            return ''
        return self.safe('scene text', '', lanes.scene_tail, self.cfg, HERE)

    def shot_row(self, raw, row):
        """norm_contracts: the director's answer for one shot, when the scene may have graphics on the picture."""
        if not self.on('design'):
            return
        try:
            got = [t for t in lanes.triggers(self.cfg, raw) if t['form'] == 'onpicture']
            if got:
                row['info'] = dict(form='onpicture', says=got[0]['says'], source=got[0]['source'])
        except Exception:
            pass

    def contract(self, src, cc, note):
        """hand_over: the "people" block of the lead's contract goes into the hand-over; requests that cannot be
        met are noted; LICENCES.md tells every later session what this scene may use from outside."""
        if not self.on():
            return
        self.safe('contract', None, self._contract, src, cc, note)

    def _contract(self, src, cc, note):
        raw = read(src, {}) or {}
        if self.on('people'):
            blk = people_block(raw.get('people'), [s['id'] for s in cc['shots']])
            if blk:
                cc['people'] = blk
            elif raw.get('people') is not None:
                note['people'] = 'the "people" block cannot be used (it needs "roles", each with an id and paths or spots): no people are placed'
        if self.on('design'):
            rows = [s for s in raw.get('shots') or [] if isinstance(s, dict)]
            bad = lanes.refused(self.cfg, rows)
            bad += [(s.get('id'), 'a sequence is a whole scene, not a shot') for s in rows
                    if any(t['form'] != 'onpicture' for t in lanes.triggers(self.cfg, s))]
            if bad:
                note['info'] = '; '.join('%s: %s' % b for b in bad)
            asked = [t for t in self.cfg.get('design_info') or [] if isinstance(t, dict) and t.get('form') == 'onpicture']
            if asked and not any(s.get('info') for s in cc['shots']):
                note['info_unplaced'] = ('%d piece(s) of information were asked for on the picture and no shot of the contract carries '
                                         '"info": no graphics are made' % len(asked))
        text = self.licence_text(cc)
        if text:
            hand = Path(self.ns['HAND'])
            hand.mkdir(exist_ok=True)
            (hand / 'LICENCES.md').write_text(text)

    def licence_text(self, cc):
        """LICENCES.md of the hand-over: the outside material this scene may use, with its licence."""
        lines = []
        if self.on('archive'):
            pack, named = self.pack(), list(self.cfg.get('archive_items') or [])
            lines += ['## Archive material', '']
            if not pack:
                lines += ['The film has no archive pack: no outside picture, footage or sound may be used.', '']
            else:
                rows = pack_items(pack, named)
                lines += ['Only these items of `~/work/ref/archive/MANIFEST.json` may appear in this scene:', '']
                lines += ['- `%s`: %s. Licence: %s (%s)%s. Credit: %s' % (r['id'], r['what'], r['licence'], r['cls'],
                                                                      ', to be read again before a public release' if r['recheck'] else '', r['credit'])
                          for r in rows] or ['- none was named for this scene: use none']
                lines += ['']
        if self.on('people'):
            lic = mocap_licence(self.cfg)
            lines += ['## People (motion capture)', '']
            if not lic:
                lines += ['The motion-capture library is not installed (`~/assets/%s`): no people can be placed.' % lanes.MOCAP, '']
            else:
                lines += ['Clips: `%s` (%d clips). Licence: %s.' % (lic['manifest'], lic['clips'], '; '.join(lic['licence']) or 'see the manifest')]
                lines += ['The film must carry this acknowledgment: "%s".' % a for a in lic['acknowledgment']]
                lines += ['To be read again before a public release: %s.' % x for x in lic['recheck']] + ['']
                if not cc.get('people'):
                    lines += ['The contract has no usable "people" block: no people are placed in this scene.', '']
        return ('# What this scene may use from outside\n\n' + '\n'.join(lines)) if lines else ''

    def task_kw(self, kw):
        """The archive pack, read-only at ~/work/ref/archive, for a session or a code task of a scene that may
        show archive material (a build loads the files; build.py packs them into the saved shot)."""
        if not self.on('archive'):
            return kw
        return self.safe('archive pack', kw, self._task_kw, kw)

    def _task_kw(self, kw):
        pack = self.pack()
        ro = [str(x) for x in kw.get('ro') or []]
        if not pack or any(x.endswith(':ref/archive') for x in ro):
            return kw
        shown = [x.rsplit(':', 1)[0] for x in ro if x.endswith(':ref')]
        if shown:                                 # the reference pack is shown: the archive pack is its folder `archive`, or cannot be shown
            if not (Path(shown[0]) / 'archive' / 'MANIFEST.json').is_file() and not getattr(self, '_hidden', False):
                self._hidden = True
                self.note('archive pack', 'the pack %s is not inside the reference pack %s that this scene shows its sessions: they cannot '
                                          'read it' % (pack, shown[0]))
            return kw
        kw['ro'] = list(kw.get('ro') or []) + ['%s:ref/archive' % pack]
        return kw

    # ------------------------------------------------------------ the director's question
    def untold(self):
        """{shot: [what a viewer could not tell]} from the cold read of the plan (RUN/plan/untold.json)."""
        rows = read(self.run / 'plan' / 'untold.json', []) or []
        ids = [s['id'] for s in self.shots()]
        out = {}
        for u in rows if isinstance(rows, list) else []:
            if not isinstance(u, dict):
                continue
            tok = (str(u.get('shot') or '').split() or [''])[0].split('.')[-1]
            sid = re.sub(r'[^A-Z0-9]', '', tok.upper())
            what = ' '.join(str(u.get('what') or '').split())
            if sid in ids and what:
                item = '%s: %s' % (' '.join(str(u.get('kind') or 'something').split()), what)
                if item not in out.setdefault(sid, []):
                    out[sid].append(item)
        return out

    def picture(self, sid, sh=None, fx=None):
        """The middle frame of a shot as it stands: the proof of its chosen version, after the finish when there is one."""
        dirs = []
        if fx:
            f = (fx.get('shots') or {}).get(sid) or {}
            dirs = [Path(f['blend']).parent if f.get('blend') else None, f.get('dir')]
        elif sh:
            win = ((sh.get('shots') or {}).get(sid) or {}).get('winner')
            dirs = [(((sh.get('locked') or {}).get(sid) or {}).get(win) or {}).get('dir')]
        for d in dirs:
            p = Path(d) / 'check' / 'mid_small.jpg' if d else None
            if p and p.is_file():
                return p
        return None

    def ask(self, sh=None, fx=None, final=False):
        """With graphics permitted: for every shot the cold read named and the director did not, one question to
        one session that sees the shot as it stands (judge/INFONEED.md). Each shot is asked once; nothing is waited for."""
        if not self.on('design'):
            return
        self.safe('the director\'s question', None, self._ask, sh, fx, final)

    def need_prompt(self, row, items):
        return self.ns['jprompt']('INFONEED.md', SHOT=row['id'], INTENT=row.get('intent') or row.get('title') or 'no description',
                                  UNTOLD='\n'.join('- ' + i for i in items))

    def _ask(self, sh, fx, final):
        if not (self.run / 'plan' / 'untold.json').is_file():
            return                                # no cold read of the plan: there is no occasion to ask
        cfg = self.cfg
        new = {}
        rows = {s['id']: s for s in self.shots()}
        for sid, items in self.untold().items():
            if sid in (self.rec()['design'].get('asked') or {}) or rows[sid].get('info'):
                continue                          # asked before, or the director has answered for this shot
            pic = self.picture(sid, sh, fx)
            if not pic:
                if final:
                    self.note('the director\'s question', 'not asked for %s: the shot has no picture to show' % sid)
                continue
            name, model = 'need_' + sid, 'claude' if cfg.get('fable') else 'codex'
            try:
                self.ns['judge'](name, self.need_prompt(rows[sid], items[:8]), [(pic, 'FRAME' + pic.suffix)], NEED_SCHEMA, minutes=cfg['judge_min'], model=model)
                new[sid] = dict(name=name, model=model, untold=items[:8], picture=str(pic))
            except Exception as e:
                self.note('the director\'s question', 'not asked for %s: %s' % (sid, repr(e)[:200]))
        if new:
            r = self.rec()
            r['design']['asked'] = dict(r['design'].get('asked') or {}, **new)
            self.save(r)
        if new:
            self.log('the cold read left something untold in', sorted(new), ': the director\'s question is asked for each')

    def answers(self):
        """Triggers {shot: trigger} from the director's answers that have arrived, read as every ballot is read
        (the session must have been shown the picture). Never waits."""
        import lib
        r, out, changed = self.rec(), {}, False
        rows = {s['id']: s for s in self.shots()}
        for sid, a in (r['design'].get('asked') or {}).items():
            if 'answer' not in a and sid in rows and self.done(a['name']):
                pic = Path(a['picture'])
                try:
                    if a['name'] not in lib.C.SUB:        # asked before this start of the scheduler: the same question, not asked twice
                        self.ns['judge'](a['name'], self.need_prompt(rows[sid], a['untold']), [(pic, 'FRAME' + pic.suffix)], NEED_SCHEMA,
                                         minutes=self.cfg['judge_min'], model=a['model'])
                    got = lib.ballot(a['name'], self.need_prompt(rows[sid], a['untold']), [(pic, 'FRAME' + pic.suffix)], NEED_SCHEMA, a['model'])
                except Exception:
                    got = None
                a['answer'], changed = got if isinstance(got, dict) else dict(need='no', says='', reason='no valid answer'), True
            got = a.get('answer')
            if got and got.get('need') == 'label':
                t = lanes.trigger(self.cfg, dict(info=dict(form='onpicture', says=got.get('says'), source='coldread')))
                if t:
                    out[sid] = t
        if changed:
            self.save(r)
        return out

    def triggers(self):
        """{shot: trigger} for graphics on the picture: the contract's own rows (the director's answer when the
        shot was written, or the brief's word), then the answers given on the occasion of the cold read."""
        out = {}
        for s in self.shots():
            got = [t for t in lanes.triggers(self.cfg, s) if t['form'] == 'onpicture']
            if got:
                out[s['id']] = got[0]
        for sid, t in self.answers().items():
            out.setdefault(sid, t)
        return out

    # ------------------------------------------------------------ before the farm
    def begin(self, fx):
        """Start what can run beside the farm. Nothing here is waited for."""
        if not self.on():
            return
        self._fx = fx
        if self.state().get('error'):
            self.safe('config', None, self.note, 'config', self.state()['error'] + ': the lanes are off for this scene')
        if self.on('design'):
            self.ask(fx=fx, final=True)
            asked = dict(self.safe('triggers', {}, self.triggers) or {})
            for sid, e in (self.rec()['design'].get('shots') or {}).items():
                asked.setdefault(sid, e.get('trigger'))       # started before this start of the scheduler
            for sid, t in asked.items():
                self.safe('graphics ' + sid, None, self.design, sid, t, fx)
        if self.on('people'):
            self.safe('people', None, self.checks, 'people', fx)
        if self.on('archive'):
            self.safe('archive', None, self.checks, 'archive', fx)

    def delivered_print(self, sid, t):
        """In a scene that continues a delivered one: the print of the delivered film stands for this shot ({} when
        it does not, see delivered_print below). Decided once, for a shot that keeps its delivered frames: the row
        is written as a kept print, so nothing is designed, printed or voted on for it and the film plays the
        frames it played. The caller knows that the shot keeps its frames (it has no note, or its revision lost)."""
        if not self.cfg.get('adopt') or not self.on('design'):
            return {}
        r = self.rec()
        old = (r['design'].get('shots') or {}).get(sid)
        if old:
            return old['print'] if old.get('delivered') and old.get('state') == 'kept' else {}
        ids = [s['id'] for s in self.shots()]
        got = delivered_print(self.run, self.cfg, sid, 1000 * (ids.index(sid) + 1), self.shots()[ids.index(sid)]['frames'], t['says']) if sid in ids else {}
        if got:
            r['design'].setdefault('shots', {})[sid] = dict(trigger=t, at=round(time.time(), 1), state='kept', delivered=got['delivered'], print=got,
                                                           why='the shot and its words are as delivered: the frames the delivered film played stand')
            self.save(r)
            self.log('shot', sid, 'carries "%s" as delivered: its %d printed frames are taken over from %s, nothing is designed or printed again'
                     % (t['says'][:80], got['frames'], got['delivered']))
        return got

    def design(self, sid, t, fx):
        """One session lays out the graphics of one shot from its saved file. Started once; a scheduler that starts
        again hands the same session out again, which the queue answers with the one it has."""
        r = self.rec()
        old = (r['design'].get('shots') or {}).get(sid)
        if old and old.get('state') != 'asked':
            return
        t = old['trigger'] if old else t
        ns, cfg = self.ns, self.cfg
        f = ((fx or {}).get('shots') or {}).get(sid) or {}
        if not old and f.get('adopted') and self.delivered_print(sid, t):
            return                                # the delivered version of the shot stands, and so does what was printed on it
        row = next((s for s in self.shots() if s['id'] == sid), None)
        e = dict(trigger=t, at=round(time.time(), 1))
        if not row or not f.get('blend') or not Path(f['blend']).is_file():
            e.update(state='plain', why='the shot has no usable version')
        else:
            blend, n = Path(f['blend']), int(row['frames'])
            lanes.role('GRAPHIC.md', cfg, 'onpicture')        # refuses when the film does not permit it
            name, minutes = 'gfx_' + sid, self.opt('gfx_min')
            text = ns['scene'](cfg['mode'] != 'solo') + ns['role'](lanes.PARTS['onpicture'], SID=sid, SAYS=t['says'], ASKED=ASKED[t['source']],
                                                                 BLEND=blend.name, GFX_MIN=minutes, MIDF=(1 + n) // 2)
            model = self.opt('gfx_model')
            d = ns['session'](name, text, 'graphic %s' % sid, files=ns['shared_files'](), model=model, warm=False)
            ns['prod'](name, d, minutes, model=model, ngpu=0, ro=['%s:src' % blend.parent])
            e.update(state='asked', session=name, blend=str(blend), frames=n)
            if not old:
                self.log('shot', sid, 'is to carry "%s" (asked by: %s): design session %s started' % (t['says'][:80], t['source'], name))
        if old:
            return
        r = self.rec()
        r['design'].setdefault('shots', {})[sid] = e
        self.save(r)

    def checks(self, lane, fx):
        """One CPU task per saved shot: are the people as the kit asks (kit/people/people.py check); does the
        shot load an outside file that is not an admitted item of the pack (kit/archive/blendcheck.py). The task
        ends well when the check wrote its report, whatever it found: a finding is read from the report."""
        ns = self.ns
        con = read(Path(ns['HAND']) / 'contracts.json', {}) or {}
        r = self.rec()
        rows = r[lane].setdefault('shots', {})
        if lane == 'people' and not con.get('people'):
            if not any(e.get('revision') for e in rows.values()):         # (people that a revision placed in its own shot: revised_people)
                r[lane]['state'] = 'no people: the contract has no "people" block'
            return self.save(r)
        if lane == 'archive' and not self.pack():
            r[lane]['state'] = 'no archive pack was found: nothing is compared'
            if self.cfg.get('archive_items'):
                for shot in con.get('shots') or []:
                    rows[shot['id']] = dict(state='not checked', why=r[lane]['state'])
            self.save(r)
            return self.note('archive', 'the scene may show archive material but there is no pack (REF/archive/MANIFEST.json)')
        for s in con.get('shots') or []:
            sid = s['id']
            f = ((fx or {}).get('shots') or {}).get(sid) or {}
            if sid in rows or not f.get('blend') or not Path(f['blend']).is_file():
                continue
            if lane == 'people' and not any(sid in (role.get('shots') or [sid]) for role in con['people']['roles']):
                continue
            blend = Path(f['blend'])
            if lane == 'people':
                name = 'ppl_' + sid
                cmd = people_check_cmd(blend.name, sid)
            else:
                name = 'arc_' + sid
                cmd = ('cd ~/work && blender -b src/%s --disable-autoexec -t 4 --python-exit-code 1 -P ~/kit/archive/blendcheck.py -- '
                       'ref/archive/MANIFEST.json --guard ~/work/ref --out out/archive.json > out/archive.log 2>&1; test -s out/archive.json' % blend.name)
            ns['code_task'](name, [(Path(ns['HAND']) / 'contracts.json', 'out/contracts.json')], cmd, ngpu=0, minutes=self.opt('lane_check_min'),
                            ro=['%s:src' % blend.parent])
            rows[sid] = dict(task=name, state='asked')
        self.save(r)

    def revised_people(self, sid, row):
        """A scene that continues a delivered one (revise.py): the revision of this shot that is kept placed people
        in its own shot (row: the people check that was its gate, with the block it handed in), or no such revision
        is kept (row None). The contract is the delivered scene's and is not written to: the row stands here as this
        shot's people check, so that the scene's record and its licence record count the figures. The shot is not
        checked a second time: the check looked at every figure in the saved shot."""
        if not self.on('people'):
            return
        r = self.rec()
        rows = r['people'].setdefault('shots', {})
        if row:
            rows[sid] = dict(row, revision=True)
            r['people']['state'] = 'people placed by a revision'
        elif (rows.get(sid) or {}).get('revision'):
            rows.pop(sid)
        else:
            return
        self.save(r)

    @staticmethod
    def check_report(path, lane):
        """An empty list may be a valid finding. An absent list is not a completed check."""
        rep = read(path)
        key = 'files' if lane == 'archive' else 'figures'
        if not isinstance(rep, dict) or not isinstance(rep.get(key), list) or not all(isinstance(x, dict) for x in rep[key]):
            raise ValueError('missing or invalid ' + key + ' in ' + path.name)
        if lane == 'archive':
            if any(type(x.get('ok')) is not bool for x in rep[key]) or rep.get('strangers') != sum(not x['ok'] for x in rep[key]):
                raise ValueError('invalid archive findings')
        elif not isinstance(rep.get('frames'), list) or len(rep['frames']) != 2 or not isinstance(rep.get('problems', []), list):
            raise ValueError('invalid people findings')
        return rep

    def collect(self):
        """Write down what the checks of people and archive material found. Reads what is there; waits only for the
        second try of a check that ran and failed (deliver.finish), and for that no longer than a check's own time."""
        r, changed = self.rec(), False
        until = None
        for lane, fname in (('people', 'people.json'), ('archive', 'archive.json')):
            for sid, e in (r[lane].get('shots') or {}).items():
                if e.get('state') != 'asked':
                    continue
                changed = True
                if not self.done(e['task']):
                    e.update(state='not checked', why='the check had not finished when the clip was made')
                    continue
                if until is None:
                    until = time.time() + 60 * float(self.opt('lane_check_min')) + 210
                name, rep, why = self.finish({sid: e['task']}, lambda k: dict(what='the %s check' % lane, shot=k),
                                             lambda k, out: self.check_report(out / fname, lane),
                                             lambda names: self.wait_for(names, until), until)[sid]
                if not isinstance(rep, dict):
                    e.update(state='not checked', why='the check did not run: ' + why)
                elif lane == 'people':
                    e['task'] = name                  # the task whose report this is (the second try, when the first failed)
                    bad = [str(x) for x in rep.get('problems') or []]
                    if figureplan.on(self.cfg):
                        cc = read(Path(self.ns['HAND']) / 'contracts.json', {}) or {}
                        bad.extend(figureplan.missing(cc, sid, rep))
                    e.update(state='failed' if bad else 'ok', figures=len(rep.get('figures') or []), problems=bad)
                else:
                    e['task'] = name
                    files = [x for x in rep.get('files') or [] if isinstance(x, dict)]
                    bad = [str(x.get('file')) for x in files if not x.get('ok')]
                    e.update(state='failed' if bad else 'ok', used=sorted({x['id'] for x in files if x.get('by') == 'manifest' and x.get('id')}), strangers=bad)
                if e['state'] != 'ok':
                    self.log('WARNING: the %s check of shot %s:' % (lane, sid), e['state'], (e.get('problems') or e.get('strangers') or [e.get('why')])[:3])
        if changed:
            self.save(r)
        return r

    # ------------------------------------------------------------ after the farm
    def printed(self, plan):
        """Before the clip is made: {frame file name: that frame with its graphics} for the shots whose graphics
        won the blind comparison; {} when there are none. The plain frames in the farm's folder are never touched."""
        if not self.on():
            return {}
        out = self.safe('graphics', {}, self._printed, plan)
        self.safe('delivery', None, self.lacks, plan)
        self.safe('licence record', None, self.licences)
        return out

    def _printed(self, plan):
        self.collect()
        if not self.on('design'):
            return {}
        r = self.rec()
        if r['design'].get('done'):               # decided before this start: nobody is asked again
            self.publish_kept(r['design']['shots'])
            for i, g in enumerate(plan['groups'], 1):
                if (r['design']['shots'].get(g['sid']) or {}).get('state') == 'kept':
                    checked_clip(self.run, g['sid'], i * 1000, g['frames'])
            return self.kept(r, plan)
        ns, cfg = self.ns, self.cfg
        import evidence
        until = time.time() + 60 * float(self.opt('gfx_wait_min'))
        self.wait_for([a['name'] for a in (r['design'].get('asked') or {}).values() if 'answer' not in a], until)
        for sid, t in self.triggers().items():    # an answer of the director that came after the farm began
            if sid not in (r['design'].get('shots') or {}) and self._fx:
                self.safe('graphics ' + sid, None, self.design, sid, t, self._fx)
        r = self.rec()
        shots = r['design'].setdefault('shots', {})
        if not shots:
            return {}                             # nobody asked anything of this scene: nothing is decided, nothing is written
        todo = {sid: e for sid, e in shots.items() if e.get('state') == 'asked'}
        self.wait_for([e['session'] for e in todo.values()], until)
        groups = {g['sid']: (gi, g) for gi, g in enumerate(plan['groups'])}
        S, prints = Path(ns['S']), {}
        for sid, e in todo.items():
            if not self.done(e['session']):
                e.update(state='plain', why='the design session was not finished in time')
                continue
            if sid not in groups or groups[sid][1].get('pick') or Path(str(groups[sid][1].get('blend'))) != Path(e['blend']):
                e.update(state='plain', why='the farm did not render the whole shot from the file the graphics were laid out on')
                continue
            spec = evidence.admit(S / e['session'], lambda out: self.spec(out, sid))
            if not spec:
                e.update(state='plain', why='the design session failed or left no spec that can be read')
                continue
            try:
                prints[sid] = self.print_task(sid, e, spec, groups[sid][0])
            except QuestionChanged:
                raise
            except Exception as exc:
                e.update(state='plain', why='the print task could not be made: ' + repr(exc)[:200])
        self.save(r)
        self.wait_for(list(prints.values()), until)
        # a print that failed is made once more inside the same wait, and why it failed is read from what it left
        tried = self.finish(prints, lambda sid: dict(what='the print of the graphics', shot=sid),
                            lambda sid, out: self.print_ok(out, sid, *groups[sid]), lambda names: self.wait_for(names, until), until)
        asks = []
        for sid in prints:
            e, (gi, g) = shots[sid], groups[sid]
            name, got, why = tried[sid]
            if not got:
                e.update(state='plain', why=('the graphics were not printed: ' + why) if self.done(prints[sid]) else 'the graphics were not printed in time',
                         print_task=name)
                continue
            e['print'] = dict(got, task=name)
            try:
                asks += self.vote(sid, got)
            except QuestionChanged:
                raise
            except Exception as exc:
                e.update(state='plain', why='the comparison could not be asked: ' + repr(exc)[:200])
        self.save(r)
        got = ns['judged']([a[:5] for a in asks], again=time.time() + 900 < until, minutes=cfg['judge_min']) if asks else {}
        for sid in prints:
            e = shots[sid]
            if e.get('state') != 'asked':
                continue
            mine = [a for a in asks if a[6] == sid]
            votes = {}
            for q in ('understands', 'fits'):       # [plain, with graphics, tie]
                votes[q] = ns['votes_for']([((got.get(a[0]) or {}).get(q), a[5]) for a in mine if (got.get(a[0]) or {}).get(q)])
            e['votes'] = dict(understands=dict(plain=votes['understands'][0], graphics=votes['understands'][1], tie=votes['understands'][2]),
                              fits=dict(plain=votes['fits'][0], graphics=votes['fits'][1], tie=votes['fits'][2]),
                              identical=sum(1 for a in mine if (got.get(a[0]) or {}).get('identical')),
                              reasons=[(got.get(a[0]) or {}).get('reason') for a in mine if got.get(a[0])][:8])
            if not sum(votes['understands']) or not sum(votes['fits']):
                e.update(state='plain', why='no judge left a valid ballot')
            elif lanes.keep((votes['understands'][1], votes['understands'][0]), (votes['fits'][1], votes['fits'][0])):
                e.update(state='kept', why='viewers understand more with the graphics and do not find that they fit the film less')
            else:
                e.update(state='plain', why=KEEP_RULE)
            self.log('shot', sid, 'graphics', 'KEPT' if e['state'] == 'kept' else 'not kept', e['votes']['understands'], e['votes']['fits'], '-', e['why'])
        for sid, e in shots.items():
            if e.get('state') == 'plain' and sid not in prints:
                self.log('shot', sid, 'stays as it is:', e.get('why'))
        r['design']['done'] = round(time.time(), 1)
        self.save(r)
        out = self.kept(r, plan)
        self.publish_kept(shots)
        if out:
            try:
                for sid, e in shots.items():
                    if e.get('state') == 'kept':
                        self.ns['daily']('7-graphics-' + sid, Path(e['print']['dir']).parent / 'pairs', '*.jpg')
            except Exception:
                pass
        return out

    def publish_kept(self, shots):
        """The film reads this index. Recover it if the scheduler died just after saving the verdict."""
        path = self.run / 'lanes' / 'kept.json'
        rows = {sid: dict(dir=e['print']['dir'], says=e['trigger']['says'], source=e['trigger']['source'])
                for sid, e in shots.items() if e.get('state') == 'kept'}
        if read(path) != rows:
            write(path, rows)

    def spec(self, out, sid):
        p = Path(out) / 'onpicture' / (sid + '.json')
        s = json.loads(p.read_text())
        if not isinstance(s, dict) or not s.get('items') or not s.get('texts'):
            raise ValueError('the spec has no items or no texts')
        return p

    def print_task(self, sid, e, spec, gi):
        """One CPU task: track the saved shot again, lay out, paint, print over the farm's frames, verify, and
        write the small pictures of the comparison."""
        ns = self.ns
        blend, ref = Path(e['blend']), Path(ns['REF'])
        files = [(spec, 'out/onpicture/%s.json' % sid)]
        if (spec.parent / 'fonts').is_dir():
            files.append((spec.parent / 'fonts', 'out/onpicture/fonts'))
        cmd = print_cmd(sid, blend.name, (gi + 1) * 1000, (ref / 'FACTS.md').is_file(), int(self.opt('gfx_pairs')))
        ro = ['%s:src' % blend.parent, '%s:plates' % (Path(ns['FARM']) / 'out')] + (['%s:ref' % ref] if ref.is_dir() else [])
        name = 'gfxp_' + sid
        ns['code_task'](name, files, cmd, ngpu=0, minutes=self.opt('gfx_print_min'), ro=ro)
        return name

    def print_ok(self, out, sid, gi, g):
        """The printed version of a shot as evidence: every frame is there with a receipt that names the plain
        frame it was printed on, and the pictures of the comparison exist."""
        import evidence
        ns = self.ns
        res, n, base = [ns['RX'], ns['RY']], int(g['frames']), (gi + 1) * 1000
        out = Path(out)
        lay = read(out / 'onpicture' / (sid + '.layout.json'), {}) or {}
        if not lay.get('ok') or int(lay.get('frames', 0)) != n or lay.get('size') != res:
            raise ValueError('the layout did not pass, or is for another shot length or frame size')
        frames, plates, shown = out / 'frames', Path(ns['FARM']) / 'out', 0
        for f in range(1, n + 1):
            p = frames / ('%04d.png' % (base + f))
            rec, plain = read(p.with_suffix('.json'), {}) or {}, read(plates / ('%04d.json' % (base + f)), {}) or {}
            if (not p.is_file() or p.is_symlink() or rec.get('size') != res or rec.get('plate_sha256') != plain.get('sha256') or not plain.get('sha256')
                    or rec.get('sha256') != evidence.digest(p)):
                raise ValueError('bad printed frame %s' % p.name)
            evidence.png(p, res)
            shown += bool(rec.get('printed'))
        pj = read(out / 'pairs' / 'pairs.json', {}) or {}
        pairs = [[str(out / 'pairs' / x['plain']), str(out / 'pairs' / x['gfx']), int(x['f'])] for x in pj.get('frames') or []]
        if not shown or not pairs or not all(Path(a).is_file() and Path(b).is_file() for a, b, _ in pairs):
            raise ValueError('nothing was printed, or the pictures of the comparison are missing')
        return dict(dir=str(frames), frames=n, shown=shown, pairs=pairs, width=pj.get('width'), derived=lay.get('derived') or [],
                    fonts=pj.get('fonts') or [], texts=[dict(id=t.get('id'), text=t.get('text'), mark=t.get('mark')) for t in lay.get('texts') or []])

    def vote(self, sid, got):
        """The blind comparison, through the judges every vote uses: each pair to `gfx_judges` Codex judges with the
        sides swapped between them, and to one Claude judge when Claude takes part."""
        ns, cfg = self.ns, self.cfg
        models = ['codex'] * int(self.opt('gfx_judges')) + (['claude'] if cfg.get('fable') else [])
        asks = []
        for vi, (plain, gfx, f) in enumerate(got['pairs']):
            plain, gfx = Path(plain), Path(gfx)
            prompt = ns['jprompt']('INFOKEEP.md', VIEW='Both show frame %d of the shot, reduced to %s pixels wide.' % (f, got.get('width') or '?'))
            for j, model in enumerate(models):
                flip = (vi + j) % 2 == 1
                left, right = (gfx, plain) if flip else (plain, gfx)
                nm = 'gk_%s_%d_%d' % (sid, vi, j)
                pics = [(left, 'LEFT' + left.suffix), (right, 'RIGHT' + right.suffix)]
                ns['judge'](nm, prompt, pics, KEEP_SCHEMA, minutes=cfg['judge_min'], model=model)
                asks.append((nm, prompt, pics, KEEP_SCHEMA, model, flip, sid))
        return asks

    def kept(self, r, plan):
        out = {}
        for gi, g in enumerate(plan['groups']):
            e = (r['design'].get('shots') or {}).get(g['sid']) or {}
            if e.get('state') == 'kept':
                d = Path(e['print']['dir'])
                for f in range(1, int(g['frames']) + 1):
                    name = '%04d.png' % ((gi + 1) * 1000 + f)
                    out[name] = d / name
        return out

    def licences(self):
        """RUN/lanes/LICENCES.json: what of the lanes is in this scene's pictures and under which licence, and
        whether anything stands against a public release. A scene in which the lanes did nothing gets no file."""
        if not self.file().is_file():
            return None
        r = self.rec()
        why = []
        out = dict(scene=self.run.name, at=round(time.time(), 1))
        if self.on('archive'):
            rows = r['archive'].get('shots') or {}
            used = sorted({i for e in rows.values() for i in e.get('used') or []})
            strangers = sorted({'%s: %s' % (sid, x) for sid, e in rows.items() for x in e.get('strangers') or []})
            named = list(self.cfg.get('archive_items') or [])
            pack = self.pack()
            items = pack_items(pack, used) if pack else []
            out['archive'] = dict(items=items, strangers=strangers, not_named=[i for i in used if i not in named],
                                  not_checked=sorted(sid for sid, e in rows.items() if e.get('state') == 'not checked'))
            why += ['an outside file that is not an admitted item of the archive pack: ' + s for s in strangers]
            why += ['archive item %s: %s' % (i['id'], i['recheck']) for i in items if i['recheck']]
            why += ['shot %s was not compared with the archive pack' % s for s in out['archive']['not_checked']]
        if self.on('people'):
            rows = r['people'].get('shots') or {}
            figures = sum(int(e.get('figures') or 0) for e in rows.values())
            lic = mocap_licence(self.cfg)
            out['people'] = dict(figures=figures, library=lic, problems={sid: e.get('problems') for sid, e in rows.items() if e.get('problems')})
            if figures and not lic:
                why.append('motion capture: the library has no manifest here, so the licence of the clips is not on record')
            why += ['motion capture: ' + x for x in (lic or {}).get('recheck') or [] if figures]
        if self.on('design'):
            kept = {sid: e for sid, e in (r['design'].get('shots') or {}).items() if e.get('state') == 'kept'}
            out['graphics'] = {sid: dict(says=e['trigger']['says'], asked_by=e['trigger']['source'], fonts=e['print'].get('fonts'),
                                         derived=e['print'].get('derived'), texts=e['print'].get('texts')) for sid, e in kept.items()}
        out.update(release_ok=not why, before_release=why)
        write(self.run / 'lanes' / 'LICENCES.json', out)
        return out

    # ------------------------------------------------------------ a scene that is a 2D design sequence
    def sequence(self):
        """True when this scene is a 2D design sequence (design "full", a scene of the kind graphic, the web route)
        and was made here: one session writes the page, one CPU task checks and paints it, and the clip is cut as
        for every scene (stages 1-design, 6-farm, 7-film). False when the scene is not one, or when the design
        failed: then the scene is set to the same sequence built in Blender (roles/GRAPHIC.md, as before the
        lanes) and the caller goes on in the usual way."""
        try:
            if not (self.on('design') and self.cfg.get('design_seq') and self.state()['design'] == 'full'):
                return False
        except Exception:
            return False
        ns, cfg = self.ns, self.cfg
        stage = ns['stage']
        farm = None
        try:
            if cfg.get('research') or cfg.get('ref'):
                stage('0-ref', ns['stage_ref'])
            res = stage('1-design', self._design)
            if res.get('ok'):
                farm = stage('6-farm', lambda: self._deliver(res))
            else:
                why = res.get('why')
        except QuestionChanged:
            raise
        except Exception as e:
            why = repr(e)[:300]
        if farm is None:
            self.safe('sequence', None, self.note, 'design sequence', 'not made (%s): the scene is built in Blender instead' % why)
            self.safe('delivery', None, self.lost, 'design sequence', 'the scene was to be a 2D design sequence and is built in Blender instead', why)
            cfg.update(design='off', design_seq=False, mode='solo', solo_role=lanes.PARTS['built'])
            self._st = None
            return False
        stage('7-film', lambda: ns['stage_film'](farm))      # the clip, as for every scene: an error here is the scene's
        import lib
        ns['log']('scene finished in %.1f min (a 2D design sequence)' % ((time.time() - lib.C.T0) / 60))
        return True

    def _design(self):
        try:
            return self._design_work()
        except QuestionChanged:
            raise
        except Exception as e:
            return dict(ok=False, why='error: ' + repr(e)[:300])

    def _design_work(self):
        import evidence
        ns, cfg = self.ns, self.cfg
        lanes.role('GRAPHIC.md', cfg, 'sequence')
        text = ns['scene'](False) + ns['role'](lanes.PARTS['sequence'], SOLO_MIN=cfg['solo_min'], BUDGETS=ns['budgets_text']())
        model = self.opt('gfx_model')
        d = ns['session']('design', text, 'design', files=ns['shared_files'](), model=model, warm=False)
        ns['prod']('design', d, cfg['solo_min'], model=model, ngpu=0)
        rec = ns['wait'](['design'])['design']
        out = evidence.admit(d, lambda o: o if read(o / 'design' / 'design.json') else None)
        if not out:
            return dict(ok=False, why='the design session failed or left no design folder', rc=rec.get('rc'))
        des = read(out / 'design' / 'design.json')
        total = sum(int(s.get('frames') or 0) for s in des.get('shots') or [])
        ref = Path(ns['REF'])
        cmd = sequence_cmd((ref / 'FACTS.md').is_file(), bool(self.on('archive') and self.pack()))
        minutes = self.opt('design_paint_min') or max(20.0, 0.2 * total)
        ro = ['%s:ref' % ref] if ref.is_dir() else []
        ns['code_task']('design_frames', [(out / 'design', 'out/design')], cmd, ngpu=0, minutes=minutes, ro=ro)
        ns['wait'](['design_frames'])
        _, got, why = self.finish(dict(paint='design_frames'), lambda k: dict(what='the painting of the design sequence'),
                                  lambda k, o: self.sequence_ok(o), ns['wait'])['paint']
        if not got:
            return dict(ok=False, why='the design did not pass its check or was not painted: ' + why)
        if (out / 'ambience.wav').exists():
            ns['copy_into'](out / 'ambience.wav', self.run / 'sound' / 'ambience.wav')
        return dict(got, ok=True, session=rec.get('rc'))

    def sequence_ok(self, out):
        """What the paint task left, as evidence: a contract and frames that agree, inside the scene's limits."""
        import evidence
        ns, cfg = self.ns, self.cfg
        out = Path(out)
        con, plan = read(out / 'contracts.json'), read(out / 'farm' / 'plan.json')
        res = [ns['RX'], ns['RY']]
        shots = con['shots']
        total = sum(int(s['frames']) for s in shots)
        if con.get('resolution') != res or int(con.get('fps') or 24) != 24:
            raise ValueError('the design is %s at %s frames a second; the scene is %s at 24' % (con.get('resolution'), con.get('fps'), res))
        if not shots or len(shots) > int(cfg['max_shots']) or total > int(ns['FTOTAL']) or [(s['id'], int(s['frames'])) for s in shots] != [
                (g['sid'], int(g['frames'])) for g in plan['groups']]:
            raise ValueError('the design has %d shots and %d frames; the scene allows %s shots and %s frames' % (len(shots), total, cfg['max_shots'], ns['FTOTAL']))
        evidence.farm(out / 'farm' / 'out', plan['groups'], res)
        return dict(out=str(out), frames=total, shots=len(shots), derived=plan.get('derived') or [], bundle=plan.get('bundle_sha256'))

    def _deliver(self, res):
        """The painted frames become the scene's frames: the contract into the hand-over, the frames (hard links,
        else copies) and their receipts into the farm's folder, the plan, and the mark that the farm is closed.
        No GPU is asked for. If anything fails, what was put there is moved aside: the folder is left as it was."""
        import evidence
        ns = self.ns
        out, farm, hand = Path(res['out']), Path(ns['FARM']), Path(ns['HAND'])
        t0 = time.time()
        con, plan = read(out / 'contracts.json'), read(out / 'farm' / 'plan.json')
        try:
            hand.mkdir(exist_ok=True)
            ns['write_json'](hand / 'contracts.json', con)
            (farm / 'out').mkdir(parents=True, exist_ok=True)
            for p in sorted((out / 'farm' / 'out').iterdir()):
                dst = farm / 'out' / p.name
                if dst.exists():
                    continue
                if p.suffix == '.png':
                    try:
                        os.link(p, dst)
                    except OSError:
                        shutil.copyfile(p, dst)
                elif p.suffix == '.json':
                    shutil.copyfile(p, dst)
            groups = [dict(g, blend=str(out / 'design'), version='design', expect_s=0.0, pick=None) for g in plan['groups']]
            ns['write_json'](farm / 'plan.json', dict(groups=groups, created=time.time(), chunks=0, lost=[], design=True))
            evidence.farm(farm / 'out', groups, [ns['RX'], ns['RY']])
            (farm / 'closed').write_text(str(time.time()))
        except Exception:
            aside = farm / 'stale' / ('design-%d' % int(time.time()))
            aside.mkdir(parents=True, exist_ok=True)
            for name in ('out', 'plan.json', 'closed'):
                if (farm / name).exists():
                    os.rename(farm / name, aside / name)
            raise
        return dict(frames=res['frames'], chunks=0, lost_shots=[], wall_min=(time.time() - t0) / 60, painted=True, design=res.get('bundle'),
                    derived=res.get('derived'))


def print_cmd(sid, blend, base, facts=True, pairs=2):
    """The command of the print task, for the session sandbox: ~/work/src holds the saved shot, ~/work/plates the
    farm's frames, ~/work/out/onpicture the spec and its fonts."""
    return ('cd ~/work && P=%s && K=~/kit/onpicture/onpic.py && J=out/onpicture/%s && '
            '$P $K track src/%s $J.json $J.track.json > out/print.log 2>&1 && '
            '$P $K all $J.json $J.track.json --plates plates --base %d --out out/frames%s --pairs out/pairs --pairs-n %d >> out/print.log 2>&1'
            % (lanes.PY, sid, blend, base, ' --facts ref/FACTS.md' if facts else '', pairs))


def sequence_cmd(facts=True, archive=False, jobs=8):
    """The command that checks a design folder, writes its contract and paints every frame with receipts."""
    return ('cd ~/work && P=%s && Q=~/kit/graphic/seq.py && $P $Q check-design out/design%s%s > out/design.log 2>&1 && '
            '$P $Q contracts out/design out/contracts.json >> out/design.log 2>&1 && '
            '$P $Q deliver out/design out/farm --jobs %d >> out/design.log 2>&1'
            % (lanes.PY, ' --facts ref/FACTS.md' if facts else '', ' --archive ref/archive/MANIFEST.json' if archive else '', jobs))


# ---------------------------------------------------------------- the film driver's side
_ERR = []


def film_cfg(cfg):
    """Changes to the film's own config that follow from its switches ({} with none). design "full" allows
    scenes of the kind graphic; when only the lane allowed them (the film did not set `graphic` itself), such a
    scene needs the director's trigger like every design work (film_row). A misspelt switch turns the lanes off
    for the film; film_start() says so in the log."""
    try:
        lanes.state(cfg)
        out = lanes.film_updates(cfg)
        if out.get('graphic') and not cfg.get('graphic'):
            out['graphic_by_lane'] = True
        return out
    except Exception as e:
        _ERR.append(str(e))
        for k in ('design', 'archive', 'people'):
            cfg.pop(k, None)
        return {}


def film_on(cfg):
    try:
        return lanes.any_on(cfg)
    except Exception:
        return False


def film_row(cfg, entry, fj=None):
    """scene_list: what a scene's row of film.json asks of the lanes ({} with none on, and for a row that asks
    nothing). A film with a fixed number of scenes rebuilds its rows from the file names: the row of film.json
    with the same file (else at the same place) is read for the lanes' keys."""
    if not film_on(cfg):
        return {}
    try:
        row = entry
        rows = [r for r in (fj or {}).get('scenes') or [] if isinstance(r, dict)] if isinstance(fj, dict) and isinstance((fj or {}).get('scenes'), list) else []
        if rows and not any(k in entry for k in ('info', 'archive', 'people')):
            same = [r for r in rows if r.get('file') == entry.get('file')]
            m = re.fullmatch(r'scene_([0-9]+)\.md', str(entry.get('file') or ''))
            row = same[0] if same else rows[int(m.group(1)) - 1] if m and 1 <= int(m.group(1)) <= len(rows) and not rows[int(m.group(1)) - 1].get('file') else entry
        out = {}
        asked = lanes.triggers(cfg, row)
        if asked:
            out['info'] = asked
        if cfg.get('graphic_by_lane') and entry.get('kind') == 'graphic' and not any(t['form'] == 'sequence' for t in asked):
            out['kind'] = 'set'                   # no trigger names what the sequence is to say: the scene is an ordinary one
        if lanes.flag(cfg, 'archive') and isinstance(row.get('archive'), list) and row['archive']:
            out['archive'] = [str(x) for x in row['archive']]
        if lanes.flag(cfg, 'people') and isinstance(row.get('people'), str) and row['people'].strip():
            out['people'] = row['people'].strip()
        return out
    except Exception:
        return {}


def font_families(cfg=None):
    """The font families of the asset library (the folders of ~/assets/fonts), for a planner that names one."""
    try:
        return sorted(p.name for p in (assets_dir(cfg) / lanes.FONTS).iterdir() if p.is_dir() and not p.name.startswith(('.', '_')))
    except OSError:
        return []


def show_tail(cfg, ref=None):
    """What the showrunner of a film with a lane on is told, after its own role ('' with none)."""
    if not film_on(cfg):
        return ''
    try:
        text = lanes.show_tail(cfg, fonts=font_families(cfg))
        if lanes.flag(cfg, 'archive'):
            pack = Path(ref) / 'archive' if ref else None
            rows = pack_items(pack) if pack else []
            if pack and (pack / 'INDEX.md').is_file():
                text += '\nThe archive pack of this film:\n\n' + (pack / 'INDEX.md').read_text(errors='replace').strip()[:6000] + '\n'
            elif rows:
                text += '\nThe archive pack of this film:\n\n' + '\n'.join('- `%s`: %s (%s)' % (r['id'], r['what'], r['licence']) for r in rows[:200]) + '\n'
            else:
                text += '\nNo archive pack could be made for this film: plan no scene around real material.\n'
        return text
    except Exception:
        return ''


def scene_cfg(cfg, sc, ref=None):
    """stage_scenes: the config keys one scene run gets from its row: {} with no lane on. Archive material and people
    reach only a scene whose row names them. Graphics on the picture are a question the lead answers for every shot
    it writes (default no) and the cold read can raise, so every built scene of a film that permits them gets the
    level "onpicture"; it starts nothing by itself."""
    if not film_on(cfg):
        return {}
    try:
        out = lanes.scene_updates(cfg, sc)
        if lanes.level(cfg) != 'off' and (sc or {}).get('kind') != 'graphic':
            out['design'] = 'onpicture'           # a built scene, also in a film that permits sequences: what a built scene can use
        if out.get('archive') and ref and (Path(ref) / 'archive' / 'MANIFEST.json').is_file():
            out['archive_pack'] = str(Path(ref) / 'archive')
        for k in DEFAULTS:
            if out and cfg.get(k) is not None and k.startswith(('gfx_', 'lane_', 'design_')):
                out[k] = cfg[k]
        return out
    except Exception:
        return {}


def film_start(run, ref, text, cfg, log=print):
    """Film, before the showrunner: says what is on and what is missing on disk; makes the archive pack when the
    film has the archive lane on (one session with access to the web, roles/ARCHIVE.md; waited for no longer than
    its clock, `archive_min`). Never raises: without a pack the film is made without archive material."""
    for e in _ERR:
        log('lanes: config error, the lanes are OFF for this film:', e)
    if not film_on(cfg):
        return None
    try:
        log('lanes:', lanes.state(cfg), 'missing on disk:', lanes.needs(cfg, assets_dir(cfg)) or 'nothing')
        if not lanes.flag(cfg, 'archive'):
            return None
        run, pack = Path(run), Path(ref) / 'archive'
        state = read(run / 'lanes' / 'archive.json')
        if state and state.get('done'):
            return state
        import evidence
        import lib
        src = Path(cfg['archive_pack']) if cfg.get('archive_pack') else None
        if src is None:
            mins = int(round(float(cfg.get('archive_min') or DEFAULTS['archive_min']) * float(cfg.get('time_scale') or 1.0)))
            model = cfg.get('archive_model') or DEFAULTS['archive_model']
            d = lib.new_session('archive', lib.fill(lanes.role('ARCHIVE.md', cfg), ARCHIVE_MIN=mins, FILM_TEXT=text), 'archive',
                                pool=None if model == 'claude' else 'hi', warm=False)
            lib.submit('archive', d, kind=model, ngpu=0, minutes=mins, web=True, topup=1)
            lib.wait(['archive'])
            src = evidence.admit(d, lambda o: o / 'archive' if (o / 'archive' / 'MANIFEST.json').is_file() else None)
        state = dict(done=round(time.time(), 1), ok=False)
        if not src or not (Path(src) / 'MANIFEST.json').is_file():
            state['why'] = 'the archive session failed or left no manifest'
        else:
            err, warn = archive_kit().problems(Path(src) / 'MANIFEST.json')
            if err:
                state.update(why='the manifest has %d problem(s): %s' % (len(err), '; '.join(err[:4])))
            else:
                if Path(src).resolve() != pack.resolve():
                    shutil.copytree(src, pack, dirs_exist_ok=True)
                m = read(pack / 'MANIFEST.json', {}) or {}
                state.update(ok=True, items=len(m.get('items') or []), rejected=len(m.get('rejected') or []), warnings=warn[:20],
                             recheck=[i.get('id') for i in m.get('items') or [] if i.get('recheck')])
        write(run / 'lanes' / 'archive.json', state)
        log('lanes: archive pack', 'ready: %d items, %d held back' % (state['items'], state['rejected']) if state['ok'] else 'NOT made: ' + state['why'])
        return state
    except Exception as e:
        log('lanes: no archive pack:', repr(e)[:300])
        return None


def clip(run, sid, base, frames):
    """clips_of: {} or {'dir': folder} with the frames of a shot whose graphics a blind vote kept (the same file
    names as the farm's). The printed frames are read against their receipts and the plain frames' receipts
    first; anything wrong, and the plain frames go into the film. Extra frames before and after the shot are
    not printed: such a shot has none in the cut."""
    try:
        run = Path(run)
        e = (read(run / 'lanes' / 'kept.json', {}) or {}).get(sid)
        if not e:
            return {}
        d = Path(e['dir'])
        if not on_plates(run, d, base, frames):
            return {}
        return dict(dir=str(d), graphics=dict(says=e.get('says'), asked_by=e.get('source')))
    except Exception:
        return {}


def on_plates(run, d, base, frames):
    """Is every frame of the print in folder D the file its receipt describes, laid over the plain frame this run
    holds under the same number (the receipt names that frame's digest)?"""
    import evidence
    run, d = Path(run), Path(d)
    for f in range(1, int(frames) + 1):
        p = d / ('%04d.png' % (int(base) + f))
        rec, plain = read(p.with_suffix('.json'), {}) or {}, read(run / 'farm' / 'out' / ('%04d.json' % (int(base) + f)), {}) or {}
        if not p.is_file() or p.is_symlink() or not plain.get('sha256') or rec.get('plate_sha256') != plain['sha256'] or rec.get('sha256') != evidence.digest(p):
            return False
    return True


def delivered_print(run, cfg, sid, base, frames, says):
    """A scene that continues a delivered one (config `adopt`), and a shot of it that keeps its delivered frames and
    is asked to carry the words it carried: {} or the print the delivered film played, as the `print` row of the
    lanes' record, its frames and receipts copied to RUN/lanes/delivered/SID. A revision that names neither the
    shot nor its words must not change them: a new design session would set the same words in another way, on
    frames nobody asked to change. The copy counts only while every frame of it lies over the frame this run
    holds (on_plates); with other words, another length or other plates the shot is designed and printed as before."""
    try:
        src = Path(cfg['adopt'])
        was = (read(src / 'lanes' / 'kept.json', {}) or {}).get(sid) or {}
        if not was.get('dir') or was.get('says') != says or not on_plates(run, was['dir'], base, frames):
            return {}
        dst = Path(run) / 'lanes' / 'delivered' / sid
        for f in range(1, int(frames) + 1):
            for name in ('%04d.png' % (int(base) + f), '%04d.json' % (int(base) + f)):
                copy_into(Path(was['dir']) / name, dst / name)
        if not on_plates(run, dst, base, frames):
            return {}
        row = ((((read(src / 'lanes' / 'record.json', {}) or {}).get('design') or {}).get('shots') or {}).get(sid) or {}).get('print') or {}
        return dict({k: v for k, v in row.items() if k in ('fonts', 'texts', 'derived', 'shown')}, dir=str(dst), frames=int(frames), delivered=str(was['dir']))
    except (OSError, KeyError, TypeError, ValueError):
        return {}


def checked_clip(run, sid, base, frames):
    """A changed print cannot stand in for what the blind vote kept, even on a later cut."""
    selected = clip(run, sid, base, frames)
    record = read(Path(run) / 'lanes/record.json', {}) or {}
    row = ((record.get('design') or {}).get('shots') or {}).get(sid) or {}
    if row.get('state') == 'kept' and (not selected or selected['dir'] != (row.get('print') or {}).get('dir')):
        raise QuestionChanged('missing or changed kept graphics: %s %s' % (run, sid))
    return selected


def film_licences(run, runs, cfg, log=print):
    """Film, after the cut: RUN/film/LICENCES.json collects the licence records of the scenes and of the archive
    pack, and says whether anything stands against a public release. A revision plays pictures of the film it
    adopts (config `adopt`): what stood against a release of that film stands against a release of this one,
    and its archive record is this film's when this film made none. A film with no lane on has a record when
    a scene it uses as delivered came with one. Never raises."""
    try:
        old = read(Path(str(cfg['adopt'])) / 'film' / 'LICENCES.json') if cfg.get('adopt') else None
    except Exception:
        old = None
    try:
        run = Path(run)
        scenes = {Path(r).name: read(Path(r) / 'lanes' / 'LICENCES.json') for r in runs}
        if not film_on(cfg) and not isinstance(old, dict) and not any(scenes.values()):
            return None                              # no lane on, and no picture of this film came with a record
        why = ['%s: %s' % (n, w) for n, s in scenes.items() if s for w in s.get('before_release') or []]
        out = dict(at=round(time.time(), 1), scenes=scenes, archive=read(run / 'lanes' / 'archive.json'))
        if isinstance(old, dict):
            said = {w.split(': ', 1)[-1] for w in why}
            for w in old.get('before_release') or []:
                w = re.sub(r'^(delivered film: )+', '', str(w))
                if w.split(': ', 1)[-1] not in said:        # a point this film's own scenes do not already make
                    why.append('delivered film: ' + w)
            out['delivered'] = dict(film=str(cfg['adopt']), release_ok=old.get('release_ok'), before_release=old.get('before_release') or [])
            if out['archive'] is None and old.get('archive'):
                out['archive'] = dict(old['archive'], from_delivered=str(cfg['adopt']))
        out.update(before_release=why, release_ok=not why)
        write(run / 'film' / 'LICENCES.json', out)
        log('lanes: licence record written,', 'nothing stands against a release' if not why else '%d point(s) before a public release: %s' % (len(why), '; '.join(why[:4])))
        return out
    except Exception as e:
        log('lanes: no licence record:', repr(e)[:300])
        return None
