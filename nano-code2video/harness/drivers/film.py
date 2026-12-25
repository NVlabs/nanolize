#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Driver of a film of several scenes, version 2.

    python3 drivers/film.py RUN [--term N] [--resume]

RUN is the film's own run folder in a pool; RUN/config.json names the scene runs (folders in the same pool, made
beforehand with `mkrun.py --hold`, in film order). The film is made in these stages:

  0-ref     (research) four research sessions with the web collect one reference pack for the whole film; the
            showrunner and every scene's sessions get it read-only
  0-music   (music or tempo) the beat grid of the music the film is cut to (beats.py)
  1-show    one showrunner session writes the bible (what must agree across scenes), one scene text per scene and
            a small shared module; the module is tried in Blender
  2-scenes  every scene run gets its scene text, the bible and the module, and is registered in the pool: from
            then on each scene has its own scheduler (sched.py) and they all run at the same time on the pool's
            nodes; scenes are isolated from each other, so a scene that fails does not stop the others.
            With free=true the showrunner decides how many of the scene runs are used and how long each scene is;
            with wave=N at most N scenes run at a time
  3-edit    (editor) an editor session sees every rendered shot and writes the cut: which shots, in which order,
            from which frame to which frame
  3-cut     the scenes' frames and sound are joined (as the editor decided, or in order) and encoded; fresh sessions judge whether the frames
            on both sides of each cut belong to the same film

Three things reach across the stages, each behind its own config key (docs/FILM.md):
  timeline  the showrunner may declare named moments of the film (timeline.py); the scenes are told theirs, the
            editor's cut is checked against them, and the cut's report says where each one plays
  music     a film planned on a tempo alone is moved onto the beats of the real file when that file is there at
            the cut (beats.conform)
  master    every encoded file is read back and must be what was meant (master.py): its pictures, its sound to
            the sample, its colour tags

Like sched.py it can be killed and started again at any point (see lib.py)."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path
from types import MappingProxyType as _Context

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import lib  # noqa: E402
from lib import (C, KIT, ROLES, JUDGE, FF, log, write_json, read_json, compiles, fill, cut, new_session, submit, wait,  # noqa: E402
                 code_task, judge, judged, stage)
import beats as beatlib  # noqa: E402
import hold  # noqa: E402
import gate  # noqa: E402
import animatic  # noqa: E402
import master  # noqa: E402
import timeline as timelib  # noqa: E402
import lanerun  # noqa: E402     the optional lanes (lanes.py): every call below is empty with none on, and none raises
import lookfarm  # noqa: E402    the optional look after the farm: its one call below does nothing unless a look is applied
import revfilm  # noqa: E402     the revision of a delivered film (config `adopt`): every call below is empty without that key
import qcact  # noqa: E402       the reading of the cut's quality check (config `qc_act`): its one call below returns {} without that key
import deliver  # noqa: E402     the last steps: a second try of an encode, the masters' true peak, what the film lacks
import editsafe  # noqa: E402    spare frames counted once, a stop that names its reason, readings that run: every call below is empty without spare frames and without `timeline_runs`

RUN = Path(sys.argv[1]).resolve()
TERM = int(sys.argv[sys.argv.index('--term') + 1]) if '--term' in sys.argv else None
POOL = RUN.parent
CFG = dict(film_text='', scene_runs=[], scene_cfg={}, show_min=15, judge_min=6, fable=True, scene_max_min=300, allow_partial_film=False,
           # round 3
           research=False, ref_min=12, free=False, min_scenes=1, seconds=None, scene_seconds=[8, 40], assets=False, graphic=False,
           graphic_cfg={}, wave=0, music=None, tempo=None, music_seconds=None, editor=False, edit_min=14, editor_model='claude',
           nolimit=False, time_scale=1.0, ambience_db=master.AMBIENCE_DB, cut_judges=8, bible_lines=60, show_model='codex',
           # the film's timeline (off: the film is made as before); music that arrives after the plan: move the cut onto its
           # beats (conform), by how many beats (None: the program tries 0, then one beat less), may a part grow into the frames
           # its shot has left (0: parts only get shorter); the join of the ambience at a cut; the quality-check kit after the cut
           timeline=False, conform=True, conform_shift=None, conform_grow=0, ambience_xfade_ms=master.XFADE_MS, qc=True,
           # a part of the cut without sound of its own takes the ambience of its neighbour (false: it stays silent)
           ambience_cover=True)
if (RUN / 'config.json').exists():
    CFG.update(json.loads((RUN / 'config.json').read_text()))
CFG.update(revfilm.film_cfg(CFG))                   # what a revision takes over from the film it adopts ({} otherwise)
CFG.update(lanerun.film_cfg(CFG))                   # design "full" allows scenes of the kind graphic ({} otherwise)
TEXT = Path(CFG['film_text']).read_text().strip() if CFG['film_text'] and len(CFG['film_text']) < 400 and Path(CFG['film_text']).exists() else CFG['film_text']
N = len(CFG['scene_runs'])
SHARED = RUN / 'shared'
REF, MUSIC = RUN / 'ref', RUN / 'music'
SCALE = float(CFG['time_scale'])
PART = ('\n\nThis scene is scene %d of %d of a short film; each scene is made by its own team at the same time, and the teams '
        'cannot talk to each other. What holds the film together is in two files that every session of your team finds in '
        '`~/work/out/`:\n\n- `BIBLE.md`, the showrunner\'s guide: read it before anything else and keep to it (time of day and weather, '
        'palette, the things that recur across scenes with their exact sizes and colours, how this scene cuts into the next).\n'
        '- `shared.py`, a module with the film\'s shared constants and builders: `import shared` works in every module of the scene. '
        'Use what it offers for the things that recur rather than building them differently.%s\n\n%s\n')


def has_ref():
    return REF.is_dir() and any((REF / f).exists() for f in ('FACTS.md', 'LOOK.md', 'CINEMA.md', 'MEANING.md'))


def has_music():
    # a whole grid and its description: a kill in the middle of writing them must not look like music
    return (MUSIC / 'BEATS.md').is_file() and isinstance(read_json(MUSIC / 'beats.json'), dict)


def film_timeline():
    """The timeline the showrunner declared, as it was published to the film; None when the film has none."""
    t = read_json(SHARED / 'timeline.json') if CFG.get('timeline') else None
    return t if isinstance(t, dict) and t.get('moments') else None


def variants(t, timeline=None):
    for tag, keep in (('FIXED', not CFG['free']), ('FREE', bool(CFG['free'])), ('OWN', not CFG['assets']), ('ASSETS', bool(CFG['assets'])),
                      ('GRAPHIC', bool(CFG['graphic']) and bool(CFG['free'])), ('REF', has_ref()), ('MUSIC', has_music()),
                      ('NOLIMIT', bool(CFG['nolimit'])), ('TIMELINE', bool(CFG.get('timeline')) if timeline is None else bool(timeline))):
        t = cut(t, tag, keep=keep)
    return lib.words(t, CFG)                        # the line on the language of shown words: only in a film that names one


def stage_ref():
    return dict(parts=lib.research(TEXT, REF, int(round(CFG['ref_min'] * SCALE)), fable=CFG['fable']))


def stage_music():
    """The beat grid of the music: from the file when there is one, else an even grid at the given tempo."""
    b, note, dur = None, None, None
    if CFG.get('music'):
        try:
            b = beatlib.analyse(CFG['music'], FF, tempo=CFG.get('tempo'))
        except Exception as e:
            note = 'the music file could not be analysed: %r' % e
            log(note)
            try:                                    # it may still decode: then the grid below has the file's real length
                dur = beatlib.duration(CFG['music'], FF)
            except Exception:
                dur = None
    if b is None and CFG.get('tempo'):
        b = beatlib.grid(float(CFG['tempo']), float(dur or CFG.get('music_seconds') or CFG.get('seconds') or 180))
    if b is None:
        return dict(ok=False, note=note or 'no music and no tempo')
    beatlib.write(b, MUSIC)
    log('music: %.1f s, %.1f beats a minute, %d bars, %d sections%s' % (b['seconds'], b['tempo_bpm'], len(b['bars']), len(b['sections']),
                                                                      '' if b['analysed'] else ' (an even grid, no file)'))
    sha = None                                      # which file the plan was made on: the cut asks whether it is still the same
    if b['analysed'] and Path(CFG['music']).is_file():
        sha = evidence.digest(Path(CFG['music']))
    return dict(ok=True, seconds=b['seconds'], tempo=b['tempo_bpm'], bars=len(b['bars']), sections=b['sections'], analysed=b['analysed'], note=note or b.get('note'),
                sha256=sha)


def music_end(b, end):
    """Where the film ends on the music, in seconds: the end the showrunner chose when it is a usable time inside
    the track, else the end of the track."""
    if isinstance(end, (int, float)) and not isinstance(end, bool) and math.isfinite(end) and 1.0 <= end <= b['seconds']:
        return float(end)
    return float(b['seconds'])


def music_frames(show):
    """The last frame the film may have when it is cut to music (whole frames inside the music), else None."""
    if not has_music():
        return None
    return int(math.floor(music_end(read_json(MUSIC / 'beats.json'), show.get('music_to')) * 24 + 1e-6))


def scene_list(out):
    """The scenes the showrunner planned: [(file, title, seconds, kind)], at most N, each with its text."""
    fj = read_json(out / 'film.json', {}) or {}
    if not isinstance(fj, dict):                    # anything but an object: the numbered files are read instead
        fj = {}
    lo, hi = CFG['scene_seconds']
    got = []
    listed = fj.get('scenes') if isinstance(fj.get('scenes'), list) else []
    if not CFG['free'] or not listed:
        listed = [dict(file='scene_%d.md' % i, title=(listed[i - 1].get('title') if i <= len(listed) and isinstance(listed[i - 1], dict) else None))
                  for i in range(1, N + 1)]
    for e in listed:
        if len(got) == N:
            break
        if not isinstance(e, dict):
            continue
        name = e.get('file')                        # a plain scene_<n>.md in out/, named once
        if not isinstance(name, str) or not re.fullmatch(r'scene_[0-9]+\.md', name) or any(g['file'] == name for g in got):
            continue
        f = out / name
        if f.is_symlink() or not (f.is_file() and f.stat().st_size > 150):
            continue
        try:
            sec = 0.0 if isinstance(e.get('seconds'), bool) else float(e.get('seconds') or 0)
        except (TypeError, ValueError, OverflowError):
            sec = 0.0
        if not math.isfinite(sec) or sec <= 0:
            m = re.search(r'Length:\s*([0-9]{1,5}(?:\.[0-9]{1,3})?)\s*seconds', f.read_text(errors='replace'))
            sec = float(m.group(1)) if m else 15.0
        got.append(dict(file=f.name, title=str(e.get('title') or 'scene %d' % (len(got) + 1)), seconds=min(hi, max(lo, sec)),
                        kind='graphic' if (e.get('kind') == 'graphic' and CFG['graphic']) else 'set'))
        got[-1].update(lanerun.film_row(CFG, e, fj))     # what this scene's row asks of the lanes: info, archive, people ({} otherwise)
    want = CFG.get('seconds')
    if has_music():
        want = music_end(read_json(MUSIC / 'beats.json'), fj.get('music_to'))
    if CFG['free'] and want and got:
        total = sum(g['seconds'] for g in got)
        if total > 1.1 * want or total < .75 * want:         # keep the film near the length that was asked for
            for g in got:
                g['seconds'] = min(hi, max(lo, round(g['seconds'] * want / total, 1)))
    return got, fj


def scene_frames(i, s):
    """The planned length in frames of scene i (from 1): what the showrunner gave it, else what its run is set to."""
    if CFG['free'] and s.get('seconds'):
        return int(round(s['seconds'] * 24))
    cfg = dict(read_json(POOL / CFG['scene_runs'][i - 1] / 'config.json', {}) or {}, **(CFG.get('scene_cfg') or {}))
    return int(cfg.get('frames_total') or int(cfg.get('max_shots', 3)) * int(cfg.get('frames', 120)))


def stage_show():
    res = dict(tries=[])
    lo, hi = CFG['scene_seconds']
    length = ('The film as a whole runs about %d seconds.' % CFG['seconds']) if CFG.get('seconds') else \
        'The film has no fixed length: it is as long as it needs to be, and no longer.'
    if has_music():
        length = 'The film is as long as the music it is cut to (see below), or ends on a bar of your choice.'
    files = [(HERE / 'scenes' / 'corner.md', 'example_scene.md')]
    if has_music():
        files += [(MUSIC / 'BEATS.md', 'out/BEATS.md'), (MUSIC / 'beats.json', 'out/beats.json')]
    minutes = int(round(CFG['show_min'] * SCALE))
    text = fill(variants((ROLES / 'SHOWRUNNER.md').read_text()), FILM_TEXT=TEXT, N=N, SHOW_MIN=minutes, MIN_SCENES=CFG['min_scenes'],
                SMIN=lo, SMAX=hi, LENGTH=length, BIBLE_LINES=CFG['bible_lines'], KINDS=' or `graphic`' if CFG['graphic'] else '')
    text += lanerun.show_tail(CFG, REF)             # how the director asks for a lane this film has on ('' otherwise)
    text += editsafe.show_tail(CFG)                 # how the showrunner declares runs ('' unless the film has `timeline_runs`)
    for k, name in enumerate(('show', 'show2')):
        model = CFG['show_model'] if (k == 0 and CFG['fable']) else 'codex'
        d = new_session(name, text, 'showrunner', files=files, pool=None if model == 'claude' else 'hi')
        (d / 'work' / 'N').write_text(str(N))
        kw = dict(ro=['%s:ref' % REF]) if has_ref() else {}
        if CFG['nolimit']:
            kw.update(nolimit=True, topup=2)
        submit(name, d, kind=model, minutes=minutes, **kw)
        rec = wait([name])[name]
        out = d / 'work' / 'out'
        scenes, fj = scene_list(out) if evidence.admit(d) else ([], {})
        res['tries'].append(dict(name=name, model=model, rc=rec.get('rc'), scenes=len(scenes)))
        if len(scenes) >= (CFG['min_scenes'] if CFG['free'] else N):
            break
        log('showrunner session', name, 'left', len(scenes), 'usable scene texts')
    else:
        raise RuntimeError('two showrunner sessions left no complete set of scene texts')
    SHARED.mkdir(exist_ok=True)
    note = {}
    if (out / 'BIBLE.md').exists() and (out / 'BIBLE.md').stat().st_size > 0:
        shutil.copyfile(out / 'BIBLE.md', SHARED / 'BIBLE.md')
    else:
        (SHARED / 'BIBLE.md').write_text('The showrunner wrote no guide. Keep to the film\'s description:\n\n' + TEXT + '\n')
        note['BIBLE.md'] = 'missing'
    good = False
    if (out / 'shared.py').exists() and compiles(out / 'shared.py'):
        td = code_task('sharedtest', [(out / 'shared.py', 'out/shared.py')],
                       'cd ~/work/out && blender -b --factory-startup --python-exit-code 1 --python-expr "import sys; sys.path.insert(0, \'.\'); import shared" > shared.log 2>&1',
                       ngpu=0, minutes=4)
        wait(['sharedtest'])
        good = bool(evidence.admit(td, lambda out: compiles(out / 'shared.py')))
        if not good:
            try:
                detail = (td / 'work' / 'out' / 'shared.log').read_text(errors='replace')[-300:]
            except OSError as e:                    # the check itself was lost before it wrote a log
                detail = 'the check left no log (%s)' % e
            note['shared.py'] = 'does not import in Blender: ' + detail
    else:
        note['shared.py'] = 'missing or does not compile'
    (SHARED / 'shared.py').write_text((out / 'shared.py').read_text(errors='replace') if good else '"""The showrunner left no usable shared module."""\n')
    titles = [s['title'] for s in scenes]
    n = len(scenes)
    (RUN / 'scenes').mkdir(exist_ok=True)
    tline = None
    if CFG.get('timeline'):                         # the moments the showrunner declared, made valid against the scenes it planned
        (SHARED / 'timeline.json').unlink(missing_ok=True)
        raw = read_json(out / 'timeline.json')
        if raw is None:
            tnotes = ['the showrunner wrote no timeline.json: the film has no timeline']
        else:
            tline, tnotes = timelib.load(raw, [scene_frames(i, s) for i, s in enumerate(scenes, 1)], read_json(MUSIC / 'beats.json') if has_music() else None)
        if tline:
            write_json(SHARED / 'timeline.json', tline)
        res['timeline'] = dict(moments=[(m['name'], m['scene'], m['frame'], m['pin']) for m in (tline or {}).get('moments', [])], notes=tnotes)
        log('timeline:', res['timeline'])
    res.update(editsafe.show_runs(CFG, out, SHARED, n, log))      # the runs the showrunner declared, kept in the timeline beside the moments ({} unless `timeline_runs`)
    music = ''
    if has_music():
        b = read_json(MUSIC / 'beats.json')
        shutil.copyfile(MUSIC / 'BEATS.md', SHARED / 'BEATS.md')
        music = ('\n- `BEATS.md`: the music the film is cut to (%.0f beats a minute: one beat is %.1f frames, one bar %.1f frames). An '
                 'editor cuts the film on its beats afterwards. Shots whose length is a whole number of beats or bars cut best, and a '
                 'move or an action inside a shot that lands on a beat is worth the trouble; the scene text says which bars this scene '
                 'plays under.' % (b['tempo_bpm'], 60 / b['tempo_bpm'] * 24, 60 / b['tempo_bpm'] * 24 * b['beats_per_bar']))
    for i, s in enumerate(scenes, 1):
        around = []
        if i > 1:
            around.append('The scene before yours is "%s".' % titles[i - 2])
        if i < n:
            around.append('The scene after yours is "%s".' % titles[i])
        if CFG['editor']:
            around.append('When all scenes are rendered an editor cuts the film from their shots and may shorten a shot at its head or '
                          'tail: let every shot start a little before and end a little after what it is for.')
        (RUN / 'scenes' / ('%d.md' % i)).write_text((out / s['file']).read_text(errors='replace').strip() + PART % (i, n, music, ' '.join(around))
                                                     + (timelib.for_scene(tline, timelib.letter(i - 1)) + '\n' if tline and timelib.for_scene(tline, timelib.letter(i - 1)) else ''))
    log('showrunner: title', fj.get('title'), 'scenes', [(s['title'], s['seconds'], s['kind']) for s in scenes], note)
    res.update(title=str(fj.get('title', '')), titles=titles, scenes=scenes, sources=source_order(len(scenes)), music_to=fj.get('music_to'), note=note, shared_ok=good,
               bible_lines=len((SHARED / 'BIBLE.md').read_text(errors='replace').split('\n')))
    style = lib.words_style(dict(words_style=fj.get('words_style'))) if fj.get('words_style') and lib.words_style(CFG) is None else None
    if style:                                       # the scheme of the words the film shows, as its planner wrote it: every scene's config gets it
        res['words_style'] = style
        log('showrunner: the scheme of the words this film shows:', style[:300])
    return res


def source_order(n):
    order = []
    for i, name in enumerate(CFG['scene_runs'][:n], 1):
        brief = RUN / 'scenes' / ('%d.md' % i)
        order.append([name, evidence.digest(brief) if brief.is_file() else None])
    return order


def used_runs(show):
    """The scene runs that carry a scene of this film, in film order (the showrunner may use fewer than were made)."""
    n = len(show.get('scenes') or []) or N
    if required() and 'sources' in show and show['sources'] != source_order(n):
        raise ScenesBlocked('scene order or brief differs from approved show')
    return CFG['scene_runs'][:n]


HOLD = -1                 # what wave_now() answers while no further scene may be registered


def wave_now():
    """How many scenes may be in work at once. A number in the run's file `wave.txt` takes the place of the configured
    one while the film runs (fewer when the model service limits us, more when there is room). The word `hold` in
    that file registers no further scene until the file says something else or is moved away: a pause to read a
    plan before its scenes start (written before the plan is in, it holds every scene). Scenes in work go on."""
    try:
        text = (RUN / 'wave.txt').read_text().strip()
    except OSError:
        return int(CFG['wave'] or 0)
    if text.lower() == 'hold':
        return HOLD
    try:
        return max(1, int(text))
    except ValueError:
        return int(CFG['wave'] or 0)


class ScenesBlocked(RuntimeError):
    def __init__(self, text, scenes=None):
        super().__init__(text)
        self.scenes = dict(scenes or {})             # the scenes the film waits for, each with the reason


def required():
    return CFG.get('allow_partial_film') is not True


ENDED = ('done', 'FAILED', 'LATE', 'HELD', 'MISSING')    # states of a scene the film does not wait in


def ways_on(stuck):
    """How a person lets a film that waits for scenes go on, the likeliest way first."""
    g, out = HERE / 'gate.py', []
    for name, why in sorted(stuck.items()):
        run = POOL / name
        if (run / 'blocked.json').exists():
            out.append('scene %s waits itself: `python3 %s %s` shows why and how; when it is released this film goes on with it' % (name, g, run))
        elif why == 'FAILED':
            out.append('scene %s failed (%s): `python3 %s %s --from 4-shots --film %s` makes it again from a stage, and this film '
                       'goes on with it' % (name, run / 'failed.flag', HERE / 'redo.py', run, RUN))
        elif why == 'LATE':
            out.append('scene %s is over its time and no scheduler works on it (does the pool have a node?): when the scene has '
                       'ended, `python3 %s %s --resume`' % (name, g, RUN))
        else:
            out.append('scene %s is %s (a hold flag or a failed check in %s): when that is settled, `python3 %s %s --resume`' % (name, why, run, g, RUN))
    out.append('`python3 %s %s --resume` lets the film driver start again; it stops again while a scene cannot go on' % (g, RUN))
    return out


def in_work(run, now, since):
    """Does a scheduler work on this scene, or is the pool about to start one? A heartbeat within the last five
    minutes. A scene that had a scheduler and was released a moment ago gets that long from `since`, the start of
    this driver's watch: the pool starts the scheduler of a run without one. A scene no scheduler ever worked on
    is not in work."""
    seen = []
    for name in ('hb', 'hb.gone'):                   # hb.gone: the node that ran the scheduler left in order
        rec = read_json(run / 'lease' / name)
        try:
            seen.append(float(rec['t']))
        except (KeyError, TypeError, ValueError):
            pass
    return bool(seen) and now - max(max(seen), since) < 300


def problem(run):
    if not (run / 'config.json').is_file():
        return 'MISSING'
    if (run / 'failed.flag').exists():
        return 'FAILED'
    if any((run / p).exists() for p in ('blocked.json', 'hold.flag', 'held.flag', 'reviews/repair_hold.json',
                                         'reports/evidence_failure.json')):
        return 'HELD'


def check_sources(show, sc):
    """A completed farm is not enough. Recheck live state even behind a cached stage."""
    if not required():
        return
    names = used_runs(show)
    if not names or len(names) != len(set(names)) or len(show.get('scenes') or names) != len(names):
        raise ScenesBlocked('invalid required scene list')
    for i, name in enumerate(names, 1):
        run = POOL / name
        if REV.kept(name):                           # a delivered scene the revision uses as it is: checked against the record of its copy
            REV.check_kept(run, i, ScenesBlocked)
            continue
        try:
            row = sc['scenes'][name]
            status = problem(run)
            if status or not (run / 'stop.flag').exists() or row['state'] != 'done' or row['ok'] is not True:
                raise ScenesBlocked('%s %s' % (name, status or row.get('state') or 'unfinished'))
            lib.release.verify(run)
            if read_json(run / 'config.json').get('scene') != str(RUN / 'scenes' / ('%d.md' % i)):
                raise ScenesBlocked(name + ' assigned to a different brief')
            film = read_json(run / 'stage/7-film.json')
            farm = read_json(run / 'stage/6-farm.json')
            plan = read_json(run / 'farm/plan.json')
            shots = read_json(run / 'hand/contracts.json')['shots']
            want = [(s['id'], s['frames']) for s in shots]
            have = [(g['sid'], g['frames']) for g in plan['groups'] if not g.get('pick')]
            total = sum(length for _, length in want)
            if (not want or have != want
                    or any(g.get('length', g['frames']) != g['frames'] for g in plan['groups'])
                    or not isinstance(film, dict) or not isinstance(farm, dict)
                    or 'frames' not in film and 'partial' not in film
                    or farm.get('frames', total) != total or film.get('frames', total) != total
                    or len(plan['groups']) != len(want) or plan.get('lost')
                    or not farm or farm.get('lost_shots') or not (run / 'farm/closed').is_file()
                    or not film or film.get('partial') or film.get('lost_shots') or film.get('encode_failed')):
                raise ScenesBlocked(name + ' incomplete')
        except (KeyError, AttributeError, TypeError) as exc:
            raise ScenesBlocked(name + ' missing or invalid reports') from exc


def check_cut(show, parts):
    if required():
        missing = set(used_runs(show)) - {p['scene'] for p in parts if p.get('frames', 0) > 0}
        missing -= REV.optional(show)                # a revision: a sequence the cut found no room for (nothing otherwise)
        if missing:
            raise ScenesBlocked('required scenes missing after trims: ' + ', '.join(sorted(missing)))


def check_sound(cfg, where):
    if cfg and cfg.get('sound') == 'follow':
        raise ScenesBlocked('sound "follow" is unsupported in a film (%s). Set sound to "ambience".' % where)


def check_film_sound():
    for cfg, where in ((CFG, 'film'), (CFG.get('scene_cfg'), 'scene_cfg'), (CFG.get('graphic_cfg'), 'graphic_cfg')):
        check_sound(cfg, where)


def stage_scenes(show):
    check_film_sound()
    names = used_runs(show)
    if required():
        for name in names:                           # a scene that waits or failed is watched below, with the others
            if problem(POOL / name) == 'MISSING':
                raise ScenesBlocked(name + ' MISSING', {name: 'MISSING'})
    clock = read_json(RUN / 'scene_clock.json', {}) or {}      # when each scene was registered: survives a restart of this driver
    limit = CFG['scene_max_min'] * 60 * max(1.0, SCALE)
    if len(names) < N:
        log('the showrunner planned', len(names), 'scenes; scene runs left unused:', CFG['scene_runs'][len(names):])
    for i, name in enumerate(names, 1):
        run = POOL / name
        lib.release.verify(run)
        cfg = read_json(run / 'config.json', {}) or {}
        if cfg.get('data'):
            raise ValueError('film scene %s uses simulation data, which requires a standalone scene' % name)
        if cfg.get('scene') != str(RUN / 'scenes' / ('%d.md' % i)):
            cfg.update(CFG.get('scene_cfg') or {})
            sc = (show.get('scenes') or [{}] * i)[i - 1]
            if sc.get('kind') == 'graphic':
                cfg.update(dict(mode='solo', solo_role='GRAPHIC.md'), **(CFG.get('graphic_cfg') or {}))
            cfg.update(lanerun.scene_cfg(CFG, sc, REF))     # the lanes this one scene was asked to use ({} for a scene that asks nothing)
            cfg.update(REV.scene_cfg(i, name, show))        # a revision: the delivered scene this run continues, its notes written ({} otherwise)
            cfg.update(lib.words_cfg(CFG, show))            # the language of the words the film shows and the scheme they are set by, for every team ({} with neither)
            cfg.update(lib.models_cfg(CFG))                 # a film that starts no Codex session: none of its scenes does either ({} otherwise)
            cfg.update(editsafe.scene_cfg(CFG, SHARED, chr(64 + i), cfg))     # combine the film's runs with the scene's own readings
            if CFG['free'] and sc.get('seconds'):
                total = int(round(sc['seconds'] * 24))
                fmin = int(cfg.get('frames_min', 48))
                most = max(1, min(int(cfg.get('max_shots', 6)), total // max(1, fmin)))      # as many as fit; one is a valid scene
                cfg.update(frames_total=total, max_shots=most, min_shots=max(1, min(int(cfg.get('min_shots', 3)), most)))
                cfg['free_shots'] = True
            if has_ref():
                cfg.update(ref=str(REF), research=False)
            if CFG['nolimit']:
                cfg.update(nolimit=True, time_scale=SCALE)
            first = re.split(r'(?<=[.!?"])\s', (RUN / 'scenes' / ('%d.md' % i)).read_text(errors='replace').strip().split('\n\n')[0])[0]
            shared = [str(SHARED / 'BIBLE.md'), str(SHARED / 'shared.py')] + ([str(SHARED / 'BEATS.md')] if (SHARED / 'BEATS.md').exists() else [])
            cfg.update(scene=str(RUN / 'scenes' / ('%d.md' % i)), shared=shared, scene_line=re.sub(r'\s+', ' ', first)[:240], fades=False)
            check_sound(cfg, name)
            lib.release.verify(run, cfg)
            write_json(run / 'config.json', cfg)
        else:
            check_sound(cfg, name)

    def state_of(name):
        run = POOL / name
        if required() and problem(run):
            return problem(run)
        st = sorted(p.stem for p in (run / 'stage').glob('*.json')) if (run / 'stage').is_dir() else []
        return 'done' if (run / 'stop.flag').exists() else 'FAILED' if (run / 'failed.flag').exists() else (st[-1] if st else 'starting')

    def registered():
        listed = (POOL / 'runs.txt').read_text().split('\n') if (POOL / 'runs.txt').exists() else []
        return {x.strip() for x in listed}

    def run_t0(name):
        try:
            return float((POOL / name / 'T0').read_text())
        except (OSError, ValueError):
            return None
    last, late, told, watch, since = 0.0, set(), {}, {}, time.time()
    held = False                                     # is the registration of scenes on hold (wave.txt says `hold`)
    while True:
        reg, now = registered(), time.time()
        fresh = read_json(RUN / 'scene_clock.json')  # redo.py --film starts a scene's clock again while this driver runs
        if isinstance(fresh, dict):
            clock.update(fresh)
        state = {name: (state_of(name) if str(POOL / name) in reg else 'waiting') for name in names}
        state.update(REV.kept_state(names))          # a revision: delivered scenes used as they are need no scheduler ({} otherwise)
        stuck = {}                                   # required scenes that do not go on by themselves
        for name in names:                           # each scene has its own clock, from the moment it was registered
            reason = problem(POOL / name) if required() else None
            if reason:
                # One scene that waits or failed does not stop the others: they stay in work, and the scenes of the
                # later waves are still registered. The film stops to wait when nothing else is left to go on.
                stuck[name] = state[name] = reason
                watch[name] = now                    # when it is released, the pool needs a moment to start its scheduler
                if told.get(name) != reason:
                    log('scene', name, 'is', reason + ': the film goes on with the other scenes and waits for this one')
                told[name] = reason
                continue
            told.pop(name, None)
            if state[name] not in ('done', 'FAILED', 'waiting'):
                if name not in clock:                # registered by an earlier start of this driver that did not get to write it
                    t0 = run_t0(name)
                    clock[name] = t0 if t0 else now
                    write_json(RUN / 'scene_clock.json', clock)
                # a hold on an account (of either kind: the scene's stages wait for both) does not count, nor the
                # time the scene itself stopped to wait
                if now - clock[name] - hold.shift(POOL, None, clock[name], run=POOL / name) > limit:
                    if required() and in_work(POOL / name, now, watch.get(name, since)):
                        # Over its time, but a scheduler works on it: the scene ends, fails or stops to wait by its
                        # own rules, and a film that left now would not come back when it ends. Say it once.
                        if name not in late:
                            late.add(name)
                            said = 'scene %s is over its time (%.0f min) and still in work: the film waits for it' % (name, limit / 60)
                            log(said)
                            try:
                                with open(POOL / 'alarm.log', 'a') as fh:
                                    fh.write('%s %s %s\n' % (time.strftime('%F %T'), RUN.name, said))
                            except OSError:
                                pass
                        continue
                    if required():
                        stuck[name] = state[name] = 'LATE'
                        continue
                    if name not in late:
                        late.add(name)
                        log('scene', name, 'is over its time (%.0f min): the film goes on without waiting for it' % (limit / 60))
                    state[name] = 'LATE'
        busy = sum(1 for v in state.values() if v not in ENDED + ('waiting',))      # a scene that waits takes no place in the wave
        wave = wave_now()
        if (wave == HOLD) != held and any(v == 'waiting' for v in state.values()):
            held = wave == HOLD
            log('scenes: wave.txt says hold, no further scene is registered until it says otherwise' if held
                else 'scenes: the hold in wave.txt is lifted')
        for name in names:                           # start scenes, at most `wave` at a time when a wave size is set
            if state[name] == 'waiting' and wave != HOLD and (not wave or busy < wave):
                with open(POOL / 'runs.txt', 'a') as f:
                    f.write(str(POOL / name) + '\n')
                clock[name] = now
                write_json(RUN / 'scene_clock.json', clock)
                log('scene', name, 'registered in the pool')
                state[name], busy = 'starting', busy + 1
        if now - last > 120:
            last = now
            log('scenes:', state)
            # advisory, never waits or raises: the animatic of the whole film, once every scene has its contract
            animatic.film_poll(RUN, show, [POOL / n for n in names], CFG, log=log)
        if all(v in ENDED for v in state.values()):
            if stuck:
                raise ScenesBlocked(', '.join('%s %s' % kv for kv in sorted(stuck.items())), stuck)
            break
        time.sleep(5)
    res = dict(scenes={})
    for name in names:
        run = POOL / name
        t0 = run_t0(name)
        film = read_json(run / 'stage' / '7-film.json')
        farm = read_json(run / 'stage' / '6-farm.json')
        groups = (read_json(run / 'farm' / 'plan.json', {}) or {}).get('groups') or []
        partial = bool((film or {}).get('partial')) or any(isinstance(g, dict) and g.get('pick') for g in groups)
        if partial:
            log('scene', name, 'was rendered with chosen frames only (farm_frames): it cannot go into a film')
        res['scenes'][name] = dict(state=state[name], ok=bool(farm) and (run / 'farm' / 'closed').exists() and not partial, partial=partial,
                                   lost_shots=(farm or {}).get('lost_shots') or [],
                                   minutes=round(((film or farm)['_end'] - t0) / 60, 1) if (film or farm) and (film or farm).get('_end') and t0 else None,
                                   failed=(run / 'failed.flag').read_text()[:300] if (run / 'failed.flag').exists() else None)
    res['scenes'].update(REV.kept_rows(names))
    check_sources(show, res)
    log('scenes ended:', {k: (v['state'], v['minutes']) for k, v in res['scenes'].items()})
    return res


def clips_of(show, sc):
    """Every rendered shot of every finished scene, in film order: id 'A.S1', its frames, where its pictures are.
    A shot may carry extra frames before its first and after its last one (`handle` in its group of the farm's
    plan: frame f of the shot is picture base + f, for f from 1 - handle to frames + handle). The shot's own frames
    are what the scene is; the extra ones are for the cut, and only as many count as are there on both sides."""
    check_sources(show, sc)
    out = []
    spare = editsafe.spare(RUN, POOL) if editsafe.sources_on(CFG) else None                # the counts of spare frames this film has fixed (none for a film that fixed none): read, not written
    for k, name in enumerate(used_runs(show)):
        if not sc['scenes'][name]['ok']:
            log('scene', name, 'is not finished: left out of the film')
            continue
        run = POOL / name
        lookfarm.aside(run / 'farm', log=log)            # an extra frame published after the scene's look pass is not a finished picture
        plan = read_json(run / 'farm' / 'plan.json', {}) or {}
        shots = [s for s in ((read_json(run / 'hand' / 'contracts.json', {}) or {}).get('shots') or []) if isinstance(s, dict) and s.get('id')]
        info = {s['id']: s for s in shots}
        title = (show.get('titles') or [])[k] if k < len(show.get('titles') or []) else name
        groups = plan.get('groups') or []
        delivery = None
        if required():
            try:
                resolution = read_json(run / 'hand/contracts.json').get('resolution', [3840,2160])
                delivery = evidence.farm(run / 'farm/out', groups, resolution)
            except (KeyError, ValueError, TypeError, OSError) as exc:
                raise ScenesBlocked(name + ' invalid farm frame: ' + str(exc)) from exc
        rows = editsafe.by_shot(run, CFG, chr(65 + k))
        if editsafe.sources_on(CFG) and required():
            track = run / 'sound' / 'ambience.wav'
            audio = evidence.digest(track) if track.is_file() else None
        offs = sound_offsets(shots, groups)
        for gi, g in enumerate(groups):
            s = info.get(g['sid'], {})
            gone = [f for f in range(1, int(g['frames']) + 1) if not good_frame(os.path.join(str(run / 'farm' / 'out'), '%04d.png' % ((gi + 1) * 1000 + f)))]
            if gone:
                if required():
                    raise ScenesBlocked('%s %s missing frame %s' % (name, g['sid'], gone[0]))
                log('shot %s of scene %s: %d of %d frames are missing or empty: left out of the film' % (g['sid'], name, len(gone), g['frames']))
                continue
            c = dict(id='%s.%s' % (chr(65 + k), g['sid']), scene=name, title=title, delivery=delivery, sid=g['sid'], frames=int(g['frames']),
                     base=(gi + 1) * 1000, dir=str(run / 'farm' / 'out'), offset=offs[g['sid']], size=s.get('size'), intent=s.get('intent', ''),
                     shot_title=s.get('title', ''), sound=str(run / 'sound' / 'ambience.wav'))
            c.update(lanerun.checked_clip(run, g['sid'], c['base'], c['frames']))     # the frames of a shot whose vote kept them
            try:
                asked = max(0, int(g.get('handle') or 0))
            except (TypeError, ValueError):
                asked = 0
            if asked:                                # a film without extra frames has no such key: its clips are as they were
                have = 0
                while have < asked and good_frame(frame_of(c, -have)) and good_frame(frame_of(c, c['frames'] + have + 1)):
                    have += 1
                c['handle'] = have
                if editsafe.sources_on(CFG):
                    c['handle'] = editsafe.count(spare, name, g['sid'], have)
            c.update(editsafe.clip(run, g['sid'], CFG, chr(65 + k), rows))      # the readings the shot shows ({} unless the film has `timeline_runs` and the contract registers some)
            if editsafe.sources_on(CFG) and required():
                editsafe.identify(c)
                c['sound_sha256'] = audio
            out.append(c)
    return out


from timeline import sound_offsets


def good_frame(path):
    try:
        return os.path.isfile(path) and os.path.getsize(path) > (0 if required() else 1000)
    except OSError:
        return False


from timeline import frame_of


def default_edl(clips):
    return [{'clip': c['id'], 'from': 1, 'to': c['frames']} for c in clips]


def check_edl(e, clips, limit=None, tline=None, when=None, beat_frames=None):
    """A cut as the editor wrote it, made valid: returns (list of {clip, from, to}, notes) or (None, why).
    limit: the most frames the film may have (the end of the music); the cut is trimmed to it here, so that the
    rule of twelve frames and the share of the footage are judged on what will really play.
    tline: the film's timeline. A cut that loses, moves, repeats or anticipates a hard moment is not valid; a
    soft one may move when the editor says why under "moved" (see timeline.check)."""
    by, out, notes, k = {c['id']: c for c in clips}, [], [], 0
    if not isinstance(e, dict) or not isinstance(e.get('clips'), list):
        return None, 'edit.json has no list "clips"'
    most = 4 * len(clips) + 20                      # a list far longer than the footage is not a cut
    if len(e['clips']) > most:
        notes.append('the cut lists %d entries: only the first %d are read' % (len(e['clips']), most))
    for x in e['clips'][:most]:
        try:
            c = by[str(x['clip']).strip()]
            h = int(c.get('handle') or 0)           # extra frames before and after the shot, when it has them
            a, b = max(1 - h, int(x.get('from', 1))), min(c['frames'] + h, int(x.get('to', c['frames'])))
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
            notes.append('dropped an entry that names no rendered shot: %r' % (x,))
            continue
        if any(u['clip'] == c['id'] and a <= u['to'] and b >= u['from'] for u in out):
            notes.append('dropped %s %d-%d: these frames are in the cut already' % (c['id'], a, b))
            continue
        if limit is not None and k + (b - a + 1) > limit:
            if limit - k < 12:
                notes.append('dropped %s and what follows: the music ends' % c['id'])
                break
            notes.append('%s %d-%d ends at frame %d: the music ends' % (c['id'], a, b, a + (limit - k) - 1))
            b = a + (limit - k) - 1
        if b - a + 1 < 12:
            notes.append('dropped %s %d-%d: shorter than 12 frames' % (c['id'], a, b))
            continue
        out.append({'clip': c['id'], 'from': a, 'to': b})
        k += b - a + 1
    have = sum(c['frames'] for c in clips)
    if limit is not None:
        have = min(have, limit)
    if not out or k < .35 * have:
        return None, 'the cut uses %d of %d frames that could play: too little to be meant' % (k, have)
    if tline:
        rep = timelib.check(tline, out, clips, when, e.get('moved'), beat_frames)
        if not rep['ok']:
            return None, 'the cut breaks the timeline of the film: ' + ' | '.join(rep['problems'])
        notes += ['timeline: ' + m for m in rep['moved']]
    for why in editsafe.cut_runs(out, clips, CFG, SHARED, notes):     # a cut that plays a reading backwards is not valid ([] unless `timeline_runs`)
        return None, why
    return out, notes


def pinned(grid, real=None, move=None, shift=0):
    """A function for the timeline: the film frame (from 1) of a pinned place. A bar and a beat are read on the
    grid the film was planned on, as BEATS.md lists them. When other music plays at the cut (`real`), the pin is
    the beat with the same number in that music (plus `shift` beats, as for the cuts), whether or not the cut was
    moved; `move` is the conform's map of a planned time to its time in the conformed cut, for pins that name a
    film frame."""
    place = beatlib.mapper(grid)[0] if grid else None
    real_time = beatlib.mapper(real)[1] if real else None

    def when(at):
        if 'bar' in at:
            if not grid:
                return None
            t = beatlib.beat_time(grid, at['bar'], at['beat'])
            if real_time:
                t = real_time(place(t) + shift)
        else:
            t = (at['frame'] - 1) / 24.0
            t = move(t) if move else t
        return int(round(t * 24)) + 1
    return when


def beat_len(grid):
    """One beat of a grid in frames, for intervals of the timeline that are counted in beats."""
    return 24 * beatlib.even(grid)[1] if grid and grid.get('beats') else None


def scaled(clip, width, count=1):
    w, h = read_json(POOL / clip['scene'] / 'hand/contracts.json').get('resolution', [3840,2160])
    return count * width, evidence.thumbnail(w, h, width)[1]


def slate(show, clips):
    inputs = [source_order(len(used_runs(show))), clips]
    if qcact.mode(CFG) != 'off':
        inputs.append(film_timeline())
        for name in sorted({c['scene'] for c in clips}):
            inputs.append([name, read_json(POOL / name / 'hand/contracts.json'), qcact.data_events(POOL / name)])
    return lib.fingerprint(inputs)


slate = editsafe.remembering(slate, CFG)            # the list a fingerprint is of, kept in mind (and on disk with `edit_wait_min`); without that key only a list in which a shot asks for spare frames


def stage_edit(show, sc):
    """An editor session sees every shot (contact sheets and every eighth frame) and writes the cut."""
    from concurrent.futures import ThreadPoolExecutor
    clips = clips_of(show, sc)
    if not clips:
        return dict(ok=False, why='no scene was finished')
    ed = RUN / 'edit'
    for sub in ('sheets', 'frames'):
        if (ed / sub).exists():
            shutil.rmtree(ed / sub)
    (ed / 'sheets').mkdir(parents=True, exist_ok=True)
    jobs = []
    for c in clips:
        n = c['frames']
        five = sorted({1, max(1, round(n * .25)), max(1, round(n * .5)), max(1, round(n * .75)), n})
        cmd = [FF, '-y', '-loglevel', 'error']
        for f in five:
            cmd += ['-i', frame_of(c, f)]
        cmd += ['-filter_complex', ''.join('[%d:v]scale=512:-2[s%d];' % (i, i) for i in range(len(five))) +
                ''.join('[s%d]' % i for i in range(len(five))) + 'hstack=%d' % len(five), '-q:v', '4', str(ed / 'sheets' / (c['id'] + '.jpg'))]
        jobs.append((cmd, scaled(c, 512, len(five))))
        (ed / 'frames' / c['id']).mkdir(parents=True, exist_ok=True)
        for f in sorted(set(range(1, n + 1, 8)) | {n}):
            jobs.append(([FF, '-y', '-loglevel', 'error', '-i', frame_of(c, f), '-vf', 'scale=640:-2', '-q:v', '5',
                         str(ed / 'frames' / c['id'] / ('%04d.jpg' % f))], scaled(c, 640)))
    with ThreadPoolExecutor(6) as ex:
        bad = sum(1 for r in ex.map(lambda job: evidence.derive(*job), jobs) if not r)
    tline, grid = film_timeline(), (read_json(MUSIC / 'beats.json') if has_music() else None)
    when = pinned(grid)
    spare = any(c.get('handle') for c in clips)
    lines = ['# The rendered shots', '', '| clip | scene | size | frames | seconds | what the shot is for |' + (' spare frames |' if spare else ''),
             '|---|---|---|---|---|---|' + ('---|' if spare else '')]
    for c in clips:
        lines.append('| `%s` | %s | %s | %d | %.1f | %s |' % (c['id'], c['title'], c['size'] or '', c['frames'], c['frames'] / 24,
                                                           re.sub(r'\s+', ' ', (c['shot_title'] + ': ' + c['intent']).strip(': '))[:300])
                     + ((' %d before frame 1 and %d after the last |' % (c['handle'], c['handle']) if c.get('handle') else ' |') if spare else ''))
    if spare:
        lines += ['', 'A shot with spare frames was rendered a little longer than its scene uses, at both ends: `from` may go below 1 (0 is '
                  'the frame before frame 1) and `to` above the length, by as many frames as the table says. They are for cuts that need '
                  'a few frames more; the scene\'s sound does not cover them.']
    if editsafe.sources_on(CFG) and required():
        lines += ['', 'Source list ' + slate(show, clips)]
    lines += editsafe.editor_lines(clips, CFG, SHARED)      # the shots that show a reading that runs, with their values ([] when none does)
    (ed / 'CLIPS.md').write_text('\n'.join(lines) + '\n')
    if tline:
        (ed / 'TIMELINE.md').write_text(timelib.for_editor(tline, clips, when))
    until, rule, limit = '', '', music_frames(show)
    if limit is not None:
        end = limit / 24.0
        until = ' and may not run past %d:%04.1f of it (frame %d)' % (int(end // 60), end % 60, limit)
    elif CFG.get('seconds'):
        rule = ' The film should run about %d seconds; between %d and %d is fine.' % (CFG['seconds'], round(CFG['seconds'] * .85), round(CFG['seconds'] * 1.1))
    minutes = int(round(CFG['edit_min'] * SCALE))
    files = [(SHARED / 'BIBLE.md', 'BIBLE.md'), (ed / 'CLIPS.md', 'CLIPS.md'), (ed / 'sheets', 'sheets'), (ed / 'frames', 'frames')]
    if has_music():
        files += [(MUSIC / 'BEATS.md', 'BEATS.md'), (MUSIC / 'beats.json', 'beats.json')]
    if tline:
        files += [(ed / 'TIMELINE.md', 'TIMELINE.md')]
    review = animatic.film_collect(RUN, show, [POOL / n for n in used_runs(show)], CFG, log=log)    # advisory: the plan review, if one came
    files += review
    files += editsafe.before(RUN)['files']           # the accepted cut that this one replaces ([] for a first edit)
    earlier = ''
    model = CFG['editor_model'] if CFG['fable'] else 'codex'
    res = dict(ok=False, clips=len(clips), sheets_failed=bad, tries=[], slate=slate(show, clips))
    if bad:
        log('editor previews incomplete, using show order')
        return res
    for name in ('edit', 'edit2'):
        text = fill(variants((ROLES / 'EDITOR.md').read_text(), timeline=bool(tline)), FILM_TEXT=TEXT, EDIT_MIN=minutes, MUSIC_END=until, LENGTH_RULE=rule,
                    EARLIER=earlier)
        if review:
            text += '\n\n' + animatic.note()
        text += editsafe.editor_note(clips, CFG)    # the rule on readings that run ('' when no shot shows one)
        text += editsafe.before(RUN)['note']        # why the cut before this one was set aside, and what to keep of it ('' for a first edit)
        d = new_session(name, text, 'editor', files=files, pool=None if model == 'claude' else 'hi', warm=False)
        kw = dict(nolimit=True, topup=1) if CFG['nolimit'] else {}
        submit(name, d, kind=model, ngpu=0, minutes=minutes, **kw)
        rec = wait([name])[name]
        out = d / 'work' / 'out'
        written = read_json(out / 'edit.json')
        edl, notes = check_edl(written, clips, limit, tline, when, beat_len(grid)) if evidence.admit(d) else (None, ['editor failed'])
        edl, notes = editsafe.in_order(editsafe.before(RUN), edl, notes, last=name == 'edit2')         # shots that did not change play in the order they had
        res['tries'].append(dict(name=name, model=model, rc=rec.get('rc'), valid=edl is not None, notes=notes))
        if edl is not None:
            res.update(ok=True, edl=edl, note=str((written or {}).get('note', ''))[:400])
            if tline:                                # where each moment plays in this cut, and which soft ones moved and why
                res['timeline'] = timelib.check(tline, edl, clips, when, (written or {}).get('moved'), beat_len(grid))
            res.update(editsafe.edit_record(edl, clips, CFG, SHARED))     # where each run stands in this cut ({} without readings)
            for f in ('edit.json', 'EDIT.md'):
                if (out / f).exists():
                    shutil.copyfile(out / f, ed / f)
            break
        log('editor session', name, 'left no valid cut:', notes)
        model = 'codex'
        # the next editor is told why the first cut was refused: without it the same mistake is as likely again
        earlier = ('\n\n## A cut before yours was refused\n\nAnother editor wrote an `edit.json` for this film and the program that reads it '
                   'did not accept it, for this reason: %s\n\nYou do not see that cut. Make yours so that this cannot be said of it.\n'
                   % re.sub(r'\s+', ' ', str(notes))[:1500]) if notes and notes != ['editor failed'] else ''
    log('editor:', 'a cut of %d clips, %.1f s' % (len(res['edl']), sum(x['to'] - x['from'] + 1 for x in res['edl']) / 24) if res['ok']
        else 'no valid cut: the film is cut in the showrunner\'s order')
    return res


def read_wav(path):
    return master.read_wav(path)


def lay(edl, by, limit=None):
    """The cut as it will play: ([{clip, scene, frames, from, to}], its length in frames). It is trimmed where the
    music ends; what would be left of a shot under twelve frames is a flash, and the film ends before it."""
    k, parts = 0, []
    for x in edl:
        c = by.get(x['clip'])
        if c is None:                              # a shot of the editor's cut whose frames are no longer all there
            log('the cut names', x['clip'], 'which is not among the rendered shots now: passed over')
            continue
        a, b = x['from'], x['to']
        if limit is not None and k + (b - a + 1) > limit:      # the film does not run past the music
            b = a + (limit - k) - 1
            if b - a + 1 < 12:                     # what is left is a flash, not a shot: the film ends before it
                break
        if b - a + 1 < 1:
            break
        parts.append(dict(clip=c['id'], scene=c['scene'], frames=b - a + 1, **{'from': a, 'to': b}))
        k += b - a + 1
    return parts, k


def late_music(show, grid, parts, by, film, tline, clips):
    """Music that the plan did not have: a film planned on a tempo alone whose file is there now, or a file that is
    not the one the beats were found in. Its beats are found (into film/music/) and the cut is moved onto them
    when that can be done by shortening parts (beats.conform). Returns None when the film was planned on this
    very file or has none, else dict(report, real, parts, limit, move, shift); `parts` is None when the cut stays
    as it was, `limit` the frames the film may have on the real music (None: as planned)."""
    src = CFG.get('music')
    if not src or not Path(src).is_file():
        return None
    planned_on = (read_json(RUN / 'stage' / '0-music.json', {}) or {}).get('sha256')
    if grid is not None and grid.get('analysed') and (not planned_on or planned_on == evidence.digest(Path(src))):
        return None
    rep = dict(done=False, file=Path(src).name)
    out = dict(report=rep, real=None, parts=None, limit=None, move=None, shift=int(CFG.get('conform_shift') or 0))
    try:                                            # the tempo of the plan says whether the file's beat is counted at half or double speed
        real = beatlib.analyse(src, FF, tempo=CFG.get('tempo') or (grid or {}).get('tempo_bpm'))
    except Exception as e:                          # the mix decodes the file next, and fails the stage if it cannot
        rep['why'] = 'the beats of the music file could not be found: %r' % e
        return out
    beatlib.write(real, film / 'music')
    rep.update(seconds=real['seconds'], tempo=real['tempo_bpm'], analysed=real['analysed'])
    if not real['analysed']:
        rep['why'] = 'no beat could be found in the music file: the cut stays as it was planned'
        return out
    out['real'] = real
    rep['before'] = rep['after'] = beatlib.on_beat(beatlib.starts_of(parts)[0][1:], real)
    if grid is None:
        rep['why'] = 'the film was not planned on a beat grid: the music is laid under the cut as it is'
        return out
    end = show.get('music_to')
    end = float(end) if isinstance(end, (int, float)) and not isinstance(end, bool) and math.isfinite(end) and 1.0 <= end <= grid['seconds'] else None
    out['limit'] = int(math.floor(min(real['seconds'], end if end is not None else real['seconds']) * 24 + 1e-6))
    if not CFG.get('conform', True):
        rep['why'] = 'conform is switched off in the config: the music is laid under the cut as it was planned'
        return out
    room = [by[p['clip']]['frames'] + int(by[p['clip']].get('handle') or 0) - p['to'] for p in parts]
    c = beatlib.conform(parts, grid, real, shift=CFG.get('conform_shift'), grow=int(CFG.get('conform_grow') or 0), room=room)
    rep.update(planned_grid=c['planned'], real_grid=c['real'], on_planned_grid=c['on_planned_grid'], frames_before=c['frames_before'])
    if not c['ok']:
        rep['why'] = 'the cut cannot be moved onto the beats of the file by shortening its parts (%s): it stays as it was planned' % c['why']
        return out
    place, real_time = beatlib.mapper(grid)[0], beatlib.mapper(real)[1]

    def move(t):                                     # a time of the planned cut, where the conform put it
        return real_time(place(t) + c['shift'])
    for why in editsafe.cut_runs(c['parts'], clips, CFG, SHARED):
        rep['why'] = 'kept the original cut because moving it onto the beats failed: ' + why
        return out
    if tline:                                       # a conform that keeps the timeline worse than the plan laid under the file is not taken
        was = timelib.check(tline, parts, clips, pinned(grid, real, None, out['shift']), beat_frames=beat_len(real))
        now = timelib.check(tline, c['parts'], clips, pinned(grid, real, move, c['shift']), beat_frames=beat_len(real))
        if len(now['problems']) > len(was['problems']):
            rep['why'] = ('moved onto the beats of the file the cut would break the timeline (%s): it stays as it was planned' % ' | '.join(now['problems']))[:700]
            return out
    if end is not None:
        out['limit'] = int(math.floor(min(real['seconds'], move(end)) * 24 + 1e-6))
    rep.update(done=True, shift=c['shift'], after=c['after'], frames_after=c['frames_after'], rows=c['rows'])
    out.update(parts=c['parts'], move=move, shift=c['shift'])
    return out


def quality(film):
    """The quality-check kit looks at the finished cut, when the install has one: a report and a sheet for whoever
    cuts next, never a verdict of this stage. Without the kit nothing happens and the stage's record has no entry."""
    qc = KIT / 'qc' / 'qc.py'
    if not CFG.get('qc', True) or not qc.is_file():
        return None
    out = film / 'qc'
    try:
        # A restart can run the cut again with a different edit. Only this invocation can vouch for a report.
        reading = qcact.mode(CFG) != 'off'
        if reading:
            (out / 'qc.json').unlink(missing_ok=True)
        p = subprocess.run([sys.executable, str(qc), 'film', str(film), str(out)], capture_output=True, text=True, timeout=1800)
        rep = None if reading and p.returncode else read_json(out / 'qc.json')
        return dict(rc=p.returncode, report=str(out / 'qc.json') if rep is not None else None,
                    summary={k: v for k, v in list(rep.items())[:24] if isinstance(v, (int, float, str, bool)) or v is None} if isinstance(rep, dict) else None,
                    error=p.stderr[-300:] if p.returncode else None)
    except Exception as e:
        return dict(rc=-1, report=None, summary=None, error=repr(e)[-300:])


def make_cut(show, sc, ed=None, film=None, only=None, clips=None):
    """Join the scenes' frames and sound as the editor decided (or in order) and encode the masters into `film`.
    Returns (the stage's record so far, the rendered shots by id). No session is started and no judge is asked
    here, so the same code cuts a film again outside the pool (tools/recut.py, which hands in the shots it has
    already checked)."""
    film = Path(film) if film else RUN / 'film'
    seq = film / 'seq'
    seq.mkdir(parents=True, exist_ok=True)
    clips = clips_of(show, sc) if clips is None else clips
    if not clips:
        raise RuntimeError('no scene was finished')
    by = {c['id']: c for c in clips}
    if editsafe.sources_on(CFG) and required():
        editsafe.check_live(RUN, ed, clips, ScenesBlocked)
    by_editor = bool(ed and ed.get('ok'))
    edl = ed['edl'] if by_editor else default_edl(clips)
    grid = read_json(MUSIC / 'beats.json') if has_music() else None
    tline = film_timeline()
    limit = music_frames(show)
    parts, k = lay(edl, by, limit)
    late = late_music(show, grid, parts, by, film, tline, clips) if parts else None
    active, move = grid, None
    if late:
        active, move = late['real'] or grid, late['move']
        if late['parts'] is not None or late['limit'] is not None:
            parts, k = lay(late['parts'] if late['parts'] is not None else edl, by, late['limit'] if late['limit'] is not None else limit)
    check_cut(show, parts)
    for why in editsafe.cut_runs(parts, clips, CFG, SHARED):
        raise ScenesBlocked(why)
    if not k:
        raise RuntimeError('the cut is empty: no frame of any shot is in it')
    for old in seq.glob('*.png'):
        old.unlink()
    n, starts, segs = 0, [], []
    for p in parts:
        c = by[p['clip']]
        starts.append(n)
        for f in range(p['from'], p['to'] + 1):
            n += 1
            os.symlink(os.path.realpath(frame_of(c, f)), seq / ('%06d.png' % n))
        segs.append((c['sound'], (c['offset'] + p['from'] - 1) * master.PER_FRAME, p['frames'] * master.PER_FRAME))
    dur = k / 24
    cut_by = 'editor' if by_editor else 'order'
    write_json(film / 'edl.json', dict(clips=parts, frames=k, seconds=dur, by=cut_by, conformed=bool(late and late['report']['done'])))
    res = dict(frames=k, seconds=dur, parts=parts, files={}, sound=dict(ok=False), cut_by=cut_by)
    if active and active.get('beats') and active.get('bars'):   # how many cuts sit on a beat (within one frame) and on a bar
        res['on_beat'] = beatlib.on_beat(starts[1:], active)
    if late:                                        # the music came after the plan: what was found, and the cuts before and after
        res['conform'] = late['report']
        log('music at the cut:', {a: b for a, b in late['report'].items() if a != 'rows'})
    if tline:                                       # where each declared moment plays in what was really cut
        said = {m['name']: m['reason'] for m in ((ed or {}).get('timeline') or {}).get('moments', []) if m.get('reason')} if by_editor else {}
        res['timeline'] = timelib.check(tline, parts, clips, pinned(grid, late['real'] if late else None, move, late['shift'] if late else 0), said, beat_len(active))
        if not res['timeline']['ok']:
            log('the cut does not keep the timeline of the film:', res['timeline']['problems'])
    silent, tracks = [], {}
    try:                                           # the ambience of each part from its scene's track, then the music over it
        for path in sorted({s[0] for s in segs}):
            try:
                scene = Path(path).parent.parent
                if Path(path).exists() or deliver.requested_sound(scene, read_json(scene / 'config.json', {}) or {}):
                    tracks[path] = deliver.audio(CFG, film, 'ambience of ' + scene.name,
                                                 'scene %s has no usable ambience of its own' % scene.name,
                                                 lambda: master.read_wav(path))
                else:                               # a scene that never asked for a track
                    tracks[path] = master.read_wav(path)
            except (OSError, EOFError, wave.Error, AssertionError, ValueError) as e:     # one bad track mutes its own scene only
                log('the ambience %s cannot be used (missing, not 48 kHz stereo 16 bit, or cut short): its scene is silent: %r' % (path, e))
                silent.append(path)
                tracks[path] = np.zeros((0, 2), np.float32)
        ms = CFG.get('ambience_xfade_ms')
        ms, covered = master.XFADE_MS if ms is None else float(ms), []
        if CFG.get('ambience_cover', True):         # a part without sound of its own (a drawn sequence, a scene whose track is
            segs, tracks, covered = master.cover(segs, tracks, xfade_ms=ms)      # missing) is no hole: its neighbour's sound runs under it
            covered = [dict(c, clip=parts[c['part']]['clip'], frames=parts[c['part']]['frames'], sound_of=parts[c['sound_of']]['clip']) for c in covered]
            if covered:
                log('parts without sound of their own, played over the ambience of a neighbour:', ['%s (%s %s, %s)' % (c['clip'], c['side'], c['sound_of'], c['how']) for c in covered])
        def join():
            amb, steps = master.ambience(segs, tracks, xfade_ms=ms)
            amb = master.exact(amb, k)
            master.save_wav(film / 'ambience.wav', amb)
            return amb, steps
        amb, steps = deliver.audio(CFG, film, 'join ambience', 'the ambience could not be joined', join)
        res['sound'] = dict(ok=True, seconds=len(amb) / 48000, music=False, silent_scenes=silent, covered=covered, steps=steps)
    except Exception as e:
        raise RuntimeError('film mix failed: %r' % e)
    peaks = {str(film / 'ambience.wav'): float(np.abs(amb).max()) if len(amb) else 0.0}
    if CFG.get('music'):                            # asked for: a film without it must not pass as mixed
        try:
            whole = deliver.audio(CFG, film, 'read music', 'the music could not be decoded', lambda: master.decode_music(CFG['music'], FF))
        except Exception as e:
            raise RuntimeError('film mix failed: the film asks for music (%s) and it could not be decoded: %s' % (CFG['music'], (str(e).strip() or repr(e))[-300:]))
        def mix():
            mixed, info = master.mix(amb, whole, CFG.get('ambience_db'))
            master.save_wav(film / 'mix.wav', mixed)
            return mixed, info
        mixed, info = deliver.audio(CFG, film, 'mix music', 'the music could not be mixed', mix)
        peaks[str(film / 'mix.wav')] = float(np.abs(mixed).max()) if len(mixed) else 0.0
        res['sound'].update(music=True, mix=info)
    w, h = read_json(POOL / clips[0]['scene'] / 'hand/contracts.json').get('resolution', [3840, 2160])
    fade = master.fades(dur)
    track = film / ('mix.wav' if res['sound']['music'] else 'ambience.wav')
    todo = [('film_4k.mp4', None, 16, track, [w, h]), ('film_1080.mp4', 1920, 20, track, list(scaled(clips[0], 1920)))]
    if res['sound']['music']:
        todo.append(('film_1080_no_music.mp4', 1920, 20, film / 'ambience.wav', list(scaled(clips[0], 1920))))
    if only:
        todo = [t for t in todo if str(only).lower() in t[0]]
    for name, width, crf, snd, size in todo:
        def one():                                 # one try: the encode, and the check that reads it back
            rec = master.encode(FF, seq / '%06d.png', snd, film / name, k, crf, fade=fade, width=width)
            if rec['rc'] == 0:                     # read it back: the pictures, the sound to the sample, the colour tags
                chk = master.check(FF, film / name, k, sound=True, size=size, source_peak=peaks[str(snd)])
                rec['check'] = {a: chk.get(a) for a in ('frames', 'pairs', 'colour', 'size', 'peak_db')}
                if chk['ok']:
                    rec['sha256'] = evidence.digest(film / name)
                else:
                    rec.update(rc=1, error='the file is not the master that was meant: ' + '; '.join(chk['problems']))
            return rec
        # a try that fails is made once more (config finish_retry); config master_peak: the sound of the encoded file is
        # measured, and with "fix" encoded again from a quieter mix while it is over the ceiling (deliver.py)
        rec = deliver.master(film / name, one, snd, k, '256k', CFG, log=log, where=film)
        res['files'][name] = rec
        log('encode', name, rec)
    bad = [name for name, v in res['files'].items() if v['rc'] != 0 or not (film / name).exists() or (film / name).stat().st_size < 2000]
    mains = [name for name in res['files'] if name in ('film_4k.mp4', 'film_1080.mp4')]
    if mains and all(name in bad for name in mains):
        raise RuntimeError('encoding failed: %s' % (res['files'][mains[0]].get('error') or 'empty file')[-300:])
    res['encode_failed'] = bad
    q = quality(film)
    if q is not None:
        res['qc'] = q
        log('quality check of the cut:', q)
    return res, by


def judge_cuts(film, parts, by):
    """Do the two sides of a cut between scenes belong to the same film? Fresh sessions look at both pictures."""
    res = {}
    bible = (SHARED / 'BIBLE.md').read_text(errors='replace').strip()
    line = '"' + re.sub(r'\s+', ' ', bible)[:900] + '"'
    line = REV.guide() if REV.on else line           # a revision: the client's words and the delivered guide, whole
    ask = []
    (film / 'cuts').mkdir(exist_ok=True)
    between = [i for i in range(1, len(parts)) if parts[i]['scene'] != parts[i - 1]['scene']]
    most = max(0, int(CFG['cut_judges']))
    if most <= 1:
        between = between[:most]
    elif len(between) > most:
        between = [between[int(round(j * (len(between) - 1) / (most - 1)))] for j in range(most)]
    res['cuts_not_judged'] = []
    for i in sorted(set(between)):
        pa, pb = parts[i - 1], parts[i]
        pics = []
        for tag, clip, frame in (('LEFT', by[pa['clip']], pa['to']), ('RIGHT', by[pb['clip']], pb['from'])):
            src = frame_of(clip, frame)
            dst = film / 'cuts' / ('cut%d_%s.png' % (i, tag))
            if evidence.derive([FF, '-y', '-loglevel', 'error', '-i', src, '-vf', 'scale=1920:-2:flags=lanczos', str(dst)], scaled(clip, 1920)):
                pics.append((dst, tag + '.png'))
        if len(pics) < 2:                          # a judge with one picture, or a stale one, judges nothing
            log('cut %d (%s to %s): a picture of it could not be made: not judged' % (i, pa['clip'], pb['clip']))
            res['cuts_not_judged'].append(i)
            continue
        prompt = fill((JUDGE / 'CONT.md').read_text(), BIBLE_LINE=line)
        for j, model in enumerate(['codex', 'codex'] + (['claude'] if CFG['fable'] else [])):
            nm = 'cont_%d_%d' % (i, j)
            judge(nm, prompt, pics, 'cont_schema.json', minutes=CFG['judge_min'], model=model)
            ask.append((nm, prompt, pics, 'cont_schema.json', model, i, pa['clip'], pb['clip']))
    got = judged([x[:5] for x in ask], minutes=CFG['judge_min']) if ask else {}
    res['cuts'] = [dict(cut=x[5], before=x[6], after=x[7], model=x[4], answer=got.get(x[0])) for x in ask]
    qs = ('same_film', 'same_time_and_weather', 'palette_consistent', 'same_level_of_detail')
    res['continuity'] = {q: '%d of %d yes' % (sum(1 for c in res['cuts'] if (c['answer'] or {}).get(q) == 'yes'), len([c for c in res['cuts'] if c['answer']])) for q in qs}
    return res


def stage_cut(show, sc, ed=None):
    res, by = make_cut(show, sc, ed)
    res.update(judge_cuts(RUN / 'film', res['parts'], by))
    res.update(qcact.film(_context, res, by))      # config qc_act: the check's findings sorted against the scenes' plans; repair orders with "act"
    log('film: %d frames, %.1f s, %d clips, cut by %s, continuity %s%s' % (res['frames'], res['seconds'], len(res['parts']), res['cut_by'], res['continuity'],
                                                                         ', on the beat %s' % res['on_beat'] if 'on_beat' in res else ''))
    return res


# Both readers see later replacements of the driver functions.
_context = _Context(globals())

REV = revfilm.Revision(_context)


def main():
    marker = RUN / 'blocked.json'
    if marker.exists() and '--resume' not in sys.argv:
        log_message = 'film waiting for required scenes, see ' + str(marker)
        print(log_message)
        return 2
    lib.init(RUN, TERM)
    if marker.exists():
        was = read_json(marker, {}) or {}
        gate.wait_over(RUN, was)                       # the film's own tasks keep the time they had left
        marker.replace(RUN / 'previous-block.json')
        gate.note(RUN, 'resume', state=was.get('state'), waited_s=round(time.time() - float(was.get('at') or time.time()), 1))
    log('film driver starts;', N, 'scenes:', CFG['scene_runs'])
    at = ['start']

    def stage(name, fn):                             # the stage a refusal is reported for
        at[0] = name
        return lib.stage(name, fn)
    try:
        if CFG.get('data') or (CFG.get('scene_cfg') or {}).get('data') or (CFG.get('graphic_cfg') or {}).get('data'):
            raise ValueError('simulation data requires a standalone scene in this version')
        check_film_sound()
        if REV.on:
            stage('0-adopt', REV.adopt)                 # a revision: the delivered film is read, its guide and reference pack are taken over
        if CFG['research']:
            stage('0-ref', stage_ref)
        lanerun.film_start(RUN, REF, TEXT, CFG, log)        # says which lanes are on; makes the archive pack of a film that has that lane on
        if CFG.get('music') or CFG.get('tempo'):
            stage('0-music', REV.music if REV.on else stage_music)
        show = stage('1-show', REV.show if REV.on else stage_show)
        editsafe.verify_runs(show, None, CFG, SHARED)
        sc = stage('2-scenes', lambda: stage_scenes(show))
        if editsafe.sources_on(CFG):
            editsafe.settle(RUN, POOL, used_runs(show), sc, CFG, log)        # spare frames: wait (edit_wait_min at most) until the work on them is over, then fix their count (nothing without spare frames)
        current = slate(show, clips_of(show, sc)) if required() else None
        if editsafe.sources_on(CFG):
            current = editsafe.taken(RUN, current, log)     # an edit made on an older list: kept (with that list's fingerprint) if every range it uses is unchanged, else set aside to be made again
        ed = stage('3-edit', lambda: (REV.edit if REV.on else stage_edit)(show, sc)) if CFG['editor'] else None
        if editsafe.sources_on(CFG):
            editsafe.edit_made(RUN, ed, current, ScenesBlocked)        # an edit made on another list than the film took: the stop names scene, shot, field and both values
        editsafe.verify_runs(show, ed, CFG, SHARED)
        if editsafe.late_spare(RUN, CFG, ed, current, lambda: clips_of(show, sc), lambda clips: slate(show, clips), ScenesBlocked, log):      # no `edit_wait_min`, and all that differs from the edit's list is spare frames that came since, outside what the edit uses
            current = ed['slate']
        if required() and ed and ed.get('ok') and ed.get('slate') != current:
            raise ScenesBlocked('edit sources changed')
        request = lib.fingerprint([current, ed])
        sources = [POOL / n for n in used_runs(show)]
        audio = deliver.master_inputs(CFG, sources, film=True)
        def checked_cut():
            deliver.start_masters(RUN, audio, request)
            result = stage_cut(show, sc, ed)
            if editsafe.sources_on(CFG):
                result.update(editsafe.report(RUN))
                if current is not None:
                    result['source_slate'] = current
            check_sources(show, sc)
            check_cut(show, result.get('parts', []))
            if result.get('encode_failed'):
                raise RuntimeError('failed film encodes: %s' % result['encode_failed'])
            result['request'] = request
            if audio is not None:
                if audio != deliver.master_inputs(CFG, sources, film=True):
                    raise lib.QuestionChanged('sound changed during cut')
                result['master_inputs'] = audio
            result['receipt'] = lib.fingerprint(result)
            return result
        cut = stage('3-cut', checked_cut)
        if cut.get('master_inputs') != audio:
            raise lib.QuestionChanged('changed 3-cut sound or master settings')
        deliver.end_masters(RUN)                    # the cut is complete: its own result binds its request from here on
        if editsafe.sources_on(CFG):
            editsafe.cut_made(RUN, cut, request, current, ed, ScenesBlocked)     # a cut of other sources or another edit: the stop names what changed
        if required() and cut.get('request') != request:
            raise ScenesBlocked('cut sources changed')
        contents = {k: v for k, v in cut.items() if k not in ('receipt', '_start', '_end')}
        if cut.get('receipt') != lib.fingerprint(contents):
            raise RuntimeError('changed cut record')
        for name, rec in cut.get('files', {}).items():
            path = RUN / 'film' / name
            if not path.is_file() or path.is_symlink() or rec.get('sha256') != evidence.digest(path):
                raise RuntimeError('changed master ' + name)
        check_sources(show, sc)
        check_cut(show, cut.get('parts', []))
        if cut.get('encode_failed'):
            raise RuntimeError('the film was cut but these files did not encode: %s' % cut['encode_failed'])
        log('film finished in %.1f min' % ((time.time() - C.T0) / 60))
        lanerun.film_licences(RUN, [POOL / n for n in used_runs(show)], CFG, log)     # the licence record of a film with a lane on
        if REV.on:
            stage('4-revision', lambda: REV.deliver(show, sc, cut))      # the change list and its advisory checks: never stops the film
        rc = 0
    except ScenesBlocked as exc:
        lib.guard()
        # the marker, the alarm line and the ways to go on as for a scene (gate.py); `scenes` lets the release of
        # a scene take this film with it
        gate.block(RUN, at[0], exc, ways_on(exc.scenes), state='WAITING_FOR_SCENES', kind='ScenesBlocked', scenes=sorted(exc.scenes))
        (RUN / 'stop.flag').unlink(missing_ok=True)
        log('WAITING_FOR_SCENES', exc)
        return 2
    except lib.NoHome as exc:                       # the film's own sessions have used up its homes: wait, as a scene does
        lib.guard()
        gate.block(RUN, at[0], exc, ['the film has used up its prepared session homes: python3 %s %s --hi N --med N --resume adds homes '
                                     'and lets the film go on (without a number it says how many each pool has left)' % (c2vtree.find('morehomes.py'), RUN)],
                   kind='NoHome')
        (RUN / 'stop.flag').unlink(missing_ok=True)
        log('WAITING for session homes:', exc)
        return 2
    except Exception as e:
        import traceback
        traceback.print_exc()
        log('FAILED:', repr(e))
        (RUN / 'stop.flag').unlink(missing_ok=True)
        (RUN / 'failed.flag').write_text(repr(e))
        rc = 1
    # the last line: what the film was asked to carry and goes without, its scenes' losses among them, if anything
    names = used_runs(show) if rc == 0 else CFG['scene_runs']
    return lib.finish(rc, before_stop=lambda: deliver.last(rc, log, scenes=[POOL / n for n in names], what='film'))


if __name__ == '__main__':
    sys.exit(main())
