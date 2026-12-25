#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The revision of a delivered film, film level: film.py with the config key `adopt` (docs/FILM.md).

A film that was delivered is taken up again from a revision brief: free text, in the client's words. Nothing of
the delivered film is written to. It is read, and what the revision needs of it is copied into the new run.

  0-adopt     read the delivered film (its plan, its cut, its scenes); copy the bible, the scene texts, the
              shared module and the reference pack; a contact sheet of every delivered shot; the table of the
              delivered cut
  0-music     the beat grid the delivered film was planned on, as it is (an even grid is made longer by
              `revise_grow` bars)
  1-show      one revision director session reads the brief, the bible, the cut and the sheets and writes the
              plan (revision.json): a note for each shot that changes, the lane triggers a scene needs, inserted
              sequences, what must not change
  2-scenes    as for a new film. A delivered scene with a note or a trigger becomes an adopted scene run (scene
              config `adopt`, RUN/notes/<shot>.md written before the run is registered): its scheduler reopens
              the shots that have a note and keeps the others. A delivered scene without one is not started:
              its frames are copied as delivered, with receipts made at the copy. An inserted sequence is a
              scene of the kind graphic
  3-edit      no session: the delivered cut part for part. A revised shot plays where its delivered version
              played, frame for frame; a sequence goes in at a cut on a bar line; whole bars are taken off
              elsewhere so that the film keeps its length (`revise_grow` lets it grow). A shot whose note gave it
              another length (`frames`) and whose scene kept a version of that length plays its new length where it
              played: what that adds comes off elsewhere like the frames of a sequence (first the director's trims,
              those marked `for` that shot only when its new length is there), what it frees makes the film shorter
              or pays for what another shot or a sequence adds. A shot whose new length was not kept plays as
              delivered, and nothing is taken off for it
  3-cut       as for a new film (music, conform, masters and their check)
  4-revision  two advisory checks (which shot was made later; the new cut against the delivered one) and the
              change list: film/revision.json, film/REVISION.md

film.py holds one object of this module (REV) and calls it at a few places; without `adopt` every call returns the
empty value its caller ignores, so that a film that is not a revision is made exactly as before."""
import hashlib
import json
import math
import os
import re
import shutil
import time
from pathlib import Path

import c2vtree
import looked

HERE = c2vtree.ROOT
MASTERS = ('film_4k.mp4', 'film_1080.mp4', 'film_1080_no_music.mp4')
STAGES = ('fix', 'motion', 'shot')
GROUPS = ('camera', 'shutter', 'aperture', 'focus')  # what a revised shot holds unless its note names it (the scene level measures it)
# Settings of a delivered scene that a run which continues it does not take over: what the film driver writes for
# every scene, the kit of the install that made it, a look after the farm (the delivered frames carry theirs), and
# what the lanes do in a scene (this revision's plan decides that, not the delivered film's).
NOT_CARRIED = ('scene', 'shared', 'scene_line', 'fades', 'ref', 'research', 'nolimit', 'time_scale', 'frames_total', 'max_shots', 'min_shots', 'free_shots',
               'kit', 'adopt', 'film_look', 'mode', 'solo_role')
LANE_KEYS = ('design', 'gfx_', 'lane_', 'archive', 'people', 'figure_kit')     # where a note may ask its shot to be reopened (the scene level reads it)


def on(cfg):
    return bool((cfg or {}).get('adopt'))


import fileio
from fileio import read_json_io as rj


def wj(path, obj):
    fileio.write_json(path, obj, tmp='%s.tmp%d', indent=1)


from fileio import sha256_file as sha


def held(run, seen=()):
    """The settings the driver of a delivered film held: its config.json, and, for a film that is itself a
    revision, what it took over from the film it revised (film_cfg), which its own config.json does not name.
    A revision is a film like any other: the film's description and the music it was planned on are found
    however many revisions lie between."""
    run = Path(str(run))
    cfg = dict(rj(run / 'config.json', {}) or {})
    here = str(run.resolve())
    if on(cfg) and here not in seen and len(seen) < 16:
        for k, v in film_cfg(cfg, seen + (here,)).items():
            if cfg.get(k) in (None, ''):
                cfg[k] = v
                made = rj(run / 'stage' / '0-music.json', {}) or {}
                if k == 'music_seconds' and made.get('adopted') and made.get('seconds'):
                    cfg[k] = made['seconds']         # ... as long as that revision left it (it may have made the film longer)
    return cfg


def film_cfg(cfg, seen=()):
    """film.py, when it reads its config: what a revision takes over from the delivered film unless its own config
    says otherwise ({} for a film that is not a revision). The film's description, the tempo and the length of the
    music it was planned on, the music file when it is still there, and its timeline when it had one. Its
    reference pack is the revision's (no research), with its archive pack when it has one. A revision always has
    the stage 3-edit (the program lays the cut), and a scene is as long as its row says. The delivered film may
    be a revision itself: its settings are read as its driver held them (held)."""
    if not on(cfg):
        return {}
    out = dict(editor=True, free=True)
    old = Path(str(cfg['adopt']))
    was = held(old, seen)
    if was.get('timeline_runs') and 'timeline_runs' not in cfg:
        out['timeline_runs'] = True
    for k in ('film_text', 'tempo', 'music_seconds'):
        if cfg.get(k) in (None, '') and was.get(k) not in (None, ''):
            out[k] = was[k]
    if not cfg.get('music') and was.get('music') and Path(str(was['music'])).is_file():
        out['music'] = was['music']
    if (old / 'shared' / 'timeline.json').is_file():
        out['timeline'] = True
    if any((old / 'ref' / name).is_file() for name in ('FACTS.md', 'LOOK.md', 'CINEMA.md', 'MEANING.md')):
        out['research'] = False                      # the reference pack of the delivered film is the revision's: it is not researched again
        if cfg.get('archive') and not cfg.get('archive_pack') and (old / 'ref' / 'archive' / 'MANIFEST.json').is_file():
            out['archive_pack'] = str(old / 'ref' / 'archive')      # ... and its archive pack, when the film had one
    return out


# ---------------------------------------------------------------------------------------------------------------
# the delivered film, read


from timeline import sound_offsets as _sound_offsets


def offsets(shots, groups):
    """The frame at which each shot's sound begins in its scene's track (as film.sound_offsets)."""
    return _sound_offsets(shots, groups)


def source_of(run):
    """(the scene run a delivered scene can be continued from, the record of the copy or None). A revision leaves
    a scene it does not touch as a copy of its frames (seed_kept): such a run holds no set and no modules, and
    the scene is continued from the run the frames were copied from, however many revisions kept it."""
    run, first = Path(run), None
    for _ in range(16):
        rec = rj(run / KEPT)
        if not (isinstance(rec, dict) and rec.get('as_delivered') and rec.get('from')):
            break
        first = first or rec
        run = Path(str(rec['from']))
    return run, first


def delivered(path):
    """What the run of a delivered film holds, as plain data. Raises ValueError that names what is missing: a
    film that was not finished cannot be revised. Read only. The film may be a revision itself: a scene it
    kept as delivered has `source`, the run it is continued from."""
    import adopt
    old = Path(str(path)).resolve()
    cfg, show = rj(old / 'config.json'), rj(old / 'stage' / '1-show.json')
    if not isinstance(cfg, dict) or not isinstance(cfg.get('scene_runs'), list):
        raise ValueError('%s has no config.json with scene_runs: not the run of a film' % old)
    if not isinstance(show, dict):
        raise ValueError('%s has no stage/1-show.json: the film was never planned' % old)
    cut = rj(old / 'film' / 'edl.json') or {}
    done = rj(old / 'stage' / '3-cut.json') or {}
    played = cut.get('clips') or done.get('parts')
    # A cut that was moved onto the beats of a music file at the end (conform) is not the cut the film was planned
    # with: the revision starts from the plan (the editor's cut) and the conform is made again at its own cut.
    conformed = bool(cut.get('conformed') or (done.get('conform') or {}).get('done'))
    ed = rj(old / 'stage' / '3-edit.json') or {}
    parts = ed.get('edl') if conformed and ed.get('ok') and ed.get('edl') else played
    if not isinstance(parts, list) or not parts:
        raise ValueError('%s has no cut (film/edl.json): the film was not finished' % old)
    names = cfg['scene_runs'][:len(show.get('scenes') or []) or len(cfg['scene_runs'])]
    titles, rows = show.get('titles') or [], show.get('scenes') or []
    scenes = []
    for k, name in enumerate(names):
        run = old.parent / name
        con, plan = rj(run / 'hand' / 'contracts.json'), rj(run / 'farm' / 'plan.json')
        if not isinstance(con, dict) or not isinstance(plan, dict):
            scenes.append(dict(name=name, run=str(run), letter=chr(65 + k), title=str(titles[k]) if k < len(titles) else name, usable=False,
                               fixed='the scene has no contract or no farm plan', shots=[], groups=[], seconds=0.0, kind='set',
                               resolution=[3840, 2160]))
            continue
        shots = [s for s in con.get('shots') or [] if isinstance(s, dict) and s.get('id')]
        groups = [dict(sid=g['sid'], frames=int(g['frames']), base=(gi + 1) * 1000, sha256=g.get('sha256'))
                  for gi, g in enumerate(plan.get('groups') or []) if isinstance(g, dict) and not g.get('pick')]
        src, copied = source_of(run)
        counts = adopt.handles(run, plan['groups'])
        said = (copied or {}).get('graphics') or {}
        for g in groups:                             # a shot whose graphics a blind vote kept: the delivered film played those frames
            g.update(printed(run, g))
            if not g.get('dir') and counts.get(g['sid']):
                g['handle'] = counts[g['sid']]
            if said.get(g['sid']) and not g.get('graphics'):
                g['graphics'] = said[g['sid']]       # a copy holds the printed frames as its own: what they say is in the record of the copy
        offs = offsets(shots, groups)
        row = rows[k] if k < len(rows) and isinstance(rows[k], dict) else {}
        scenes.append(dict(name=name, run=str(run), letter=chr(65 + k), title=str(titles[k]) if k < len(titles) else name, usable=True,
                           **({'source': str(src)} if copied else {}),
                           fixed=cannot_continue(src), kind=row.get('kind') or 'set', seconds=float(row.get('seconds') or sum(g['frames'] for g in groups) / 24.0),
                           resolution=list(con.get('resolution') or [3840, 2160]),
                           shots=[dict(id=s['id'], frames=int(s.get('frames') or 0), title=str(s.get('title') or ''), intent=str(s.get('intent') or ''),
                                       size=s.get('size')) for s in shots],
                           groups=[dict(g, offset=offs[g['sid']]) for g in groups]))
    known = {'%s.%s' % (s['letter'], g['sid']) for s in scenes for g in s['groups']}
    def rows(parts):
        return [dict(clip=str(p['clip']), **{'from': int(p['from']), 'to': int(p['to'])}) for p in parts or []
                if isinstance(p, dict) and str(p.get('clip')) in known]
    good = rows(parts)
    if not good:
        raise ValueError('the cut of %s names no shot that its scene runs hold' % old)
    return dict(run=str(old), title=str(show.get('title') or ''), music_to=show.get('music_to'), scenes=scenes, parts=good, played=rows(played) or good,
                conformed=conformed, frames=sum(p['to'] - p['from'] + 1 for p in good), cut_by=cut.get('by') or done.get('cut_by'))


def printed(run, g):
    """{} or, for a shot of a delivered scene on which a lane printed graphics that were kept: `dir`, the folder
    of the frames the delivered film played (film.clips_of reads them the same way), and `graphics`, what they
    say. A scene of an install without lanes has none."""
    try:
        import lanerun
    except ImportError:
        return {}
    got = lanerun.checked_clip(run, g['sid'], g['base'], g['frames'])
    return dict(dir=str(got['dir']), graphics=got.get('graphics') or {}) if got.get('dir') else {}


def cannot_continue(run):
    """None, or why the scene level cannot continue this delivered scene (adopt.py says what it can take over;
    an install without it is not asked)."""
    try:
        import adopt as scene
    except ImportError:
        return None
    try:
        scene.delivered(run)
        return None
    except Exception as e:
        return re.sub(r'\s+', ' ', str(e))[:300] or 'the scene level cannot read it'


def old_clips(old):
    """The delivered shots, in film order: what film.clips_of gives for a film, read from the delivered runs."""
    out = []
    for s in old['scenes']:
        info = {x['id']: x for x in s['shots']}
        for g in s['groups']:
            x = info.get(g['sid'], {})
            out.append(dict(id='%s.%s' % (s['letter'], g['sid']), scene=s['name'], letter=s['letter'], title=s['title'], sid=g['sid'], frames=g['frames'],
                            base=g['base'], dir=g.get('dir') or str(Path(s['run']) / 'farm' / 'out'), offset=g.get('offset', 0), size=x.get('size'),
                            intent=x.get('intent', ''), shot_title=x.get('title', ''), resolution=s['resolution'], graphics=g.get('graphics')))
    return out


from timeline import frame_of as old_frame


# ---------------------------------------------------------------------------------------------------------------
# bars


def bar_frames(grid):
    """One bar of the grid in frames (a fraction as a rule), or None for a film without a beat grid."""
    if not grid or not grid.get('beats') or not grid.get('bars'):
        return None
    import beats as beatlib
    return 24.0 * beatlib.even(grid)[1] * int(grid.get('beats_per_bar') or 4)


def bar_at(grid, frame0):
    """(bar number from 1, distance in frames) of the bar line nearest to a film frame counted from 0."""
    bars = [float(b) * 24 for b in (grid or {}).get('bars') or []]
    if not bars:
        return None, None
    step = bar_frames(grid)
    k = min(range(len(bars)), key=lambda i: abs(bars[i] - frame0))
    if frame0 > bars[-1] and step:                   # past the listed bars the grid goes on evenly
        n = int(round((frame0 - bars[-1]) / step))
        return len(bars) + n, abs(bars[-1] + n * step - frame0)
    return k + 1, abs(bars[k] - frame0)


def starts(parts):
    out, k = [], 0
    for p in parts:
        out.append(k)
        k += p['to'] - p['from'] + 1
    return out + [k]


# ---------------------------------------------------------------------------------------------------------------
# the plan of the revision director, made valid


def check_plan(raw, old, cfg, out=None, grid=None, room=0, sequences=False):
    """revision.json as the director wrote it, made valid: (plan, notes) or (None, [why]). old: the delivered
    film (delivered()). out: the folder the session wrote into (the texts of the inserted sequences). room: how
    many scene runs the film has left for sequences; sequences: does the film permit them at all.
    A note or a row that cannot be read is dropped and named; the plan is refused only when nothing is left of
    it, or when it is no object at all."""
    notes = []
    if not isinstance(raw, dict):
        return None, ['revision.json is not an object']
    most = rounds(cfg) - 1                           # how many fallbacks a note may have
    rows = raw.get('scenes')
    if isinstance(rows, dict):
        rows = [dict(v, scene=k) for k, v in rows.items() if isinstance(v, dict)]
    rows = [r for r in rows or [] if isinstance(r, dict)]
    by = {}
    for r in rows:
        letter = str(r.get('scene') or '').strip().upper()[:1]
        if letter in by or not any(s['letter'] == letter for s in old['scenes']):
            notes.append('dropped a row for scene %r: no such scene, or named twice' % (r.get('scene'),))
            continue
        by[letter] = r
    scenes = []
    for s in old['scenes']:
        r = by.get(s['letter'], {})
        ids = {x['sid'] for x in s['groups']}
        mine = {}
        given = r.get('notes') if isinstance(r.get('notes'), dict) else {}
        for sid, n in given.items():
            sid = str(sid).split('.')[-1].strip()
            if isinstance(n, str):
                n = dict(note=n)
            text = str((n or {}).get('note') or '').strip() if isinstance(n, dict) else ''
            if sid not in ids:
                notes.append('dropped the note for %s.%s: the delivered film has no such shot' % (s['letter'], sid))
                continue
            if s.get('fixed'):
                notes.append('dropped the note for %s.%s: this scene cannot be changed (%s)' % (s['letter'], sid, s['fixed']))
                continue
            if len(text) < 20:
                notes.append('dropped the note for %s.%s: it does not say what is to change' % (s['letter'], sid))
                continue
            row = dict(note=up_to(text, 6000, 'the note for %s.%s' % (s['letter'], sid), notes), kind=re.sub(r'[^a-z0-9_-]+', '-', str(n.get('kind') or 'change').lower()).strip('-')[:24] or 'change')
            row.update(note_hints(n, 'the note for %s.%s' % (s['letter'], sid), notes))
            was = next(g['frames'] for g in s['groups'] if g['sid'] == sid)
            length_asked(row, was, cfg, 'the note for %s.%s' % (s['letter'], sid), notes)
            fb, given_fb = [], n.get('fallbacks')
            for j, x in enumerate(given_fb if isinstance(given_fb, list) else [given_fb] if isinstance(given_fb, (str, dict)) else [], 1):
                tag = 'fallback %d of the note for %s.%s' % (j, s['letter'], sid)
                x = dict(note=x) if isinstance(x, str) else x
                way = str(x.get('note') or '').strip() if isinstance(x, dict) else ''
                if len(way) < 20:
                    notes.append('dropped %s: it does not say what is to be tried' % tag)
                elif len(fb) >= most:
                    notes.append('dropped %s: %s' % (tag, 'a note is tried %d times at most in this revision (`revise_rounds`)' % (most + 1) if most else
                                                     'this revision tries each note once (`revise_rounds`)'))
                else:
                    hints = note_hints(x, tag, notes)
                    length_asked(hints, was, cfg, tag, notes)
                    if hints.get('risk') and 'part' not in hints and row.get('part'):
                        hints['part'] = row['part']    # the scene level takes nothing over from the part above: the thing is in the same work package
                    fb.append(dict(hints, note=up_to(way, 6000, tag, notes)))
            if fb:
                row['fallbacks'] = fb                 # what is tried next, in this order, when no version of the way before was kept
            mine[sid] = row
        lane = {k: r[k] for k in ('info', 'archive', 'people') if r.get(k) not in (None, '', [], {})}
        if any(x.get('people') for n in mine.values() for x in [n] + (n.get('fallbacks') or [])) and 'people' not in lane:
            notes.append('scene %s: a note asks for people by motion capture and the row of the scene does not ask for people: '
                         'the scene refuses that request, and the change list says so' % s['letter'])
        if lane and s.get('fixed'):
            notes.append('dropped what scene %s asks of the lanes: this scene cannot be changed (%s)' % (s['letter'], s['fixed']))
            lane = {}
        scenes.append(dict(letter=s['letter'], notes=mine, row=lane))
        if r.get('again') not in (None, '', [], {}):
            got, why = sequence_again(r['again'], s, old, out, sequences, bar_frames(grid), notes)
            if got:
                scenes[-1]['again'] = got            # a sequence of the delivered film, made again in its place and at its length
            else:
                notes.append('scene %s stays as delivered: %s' % (s['letter'], why))
    bar = bar_frames(grid)
    inserts = []
    for j, x in enumerate(raw.get('inserts') if isinstance(raw.get('inserts'), list) else []):
        tag = 'insert %d' % (j + 1)
        if not isinstance(x, dict):
            notes.append('dropped %s: not an object' % tag)
            continue
        if not sequences:
            notes.append('dropped %s: this film does not permit inserted sequences (design: full)' % tag)
            continue
        if len(inserts) >= room:
            notes.append('dropped %s: the film has no scene run left for it' % tag)
            continue
        says = str(x.get('says') or '').strip()
        name = str(x.get('file') or '')
        text = Path(out) / name if out and re.fullmatch(r'insert_[0-9]+\.md', name) else None
        if len(says) < 10 or text is None or text.is_symlink() or not text.is_file() or text.stat().st_size < 150:
            notes.append('dropped %s: it needs "says" and a text file insert_<n>.md of its own' % tag)
            continue
        after = x.get('after')
        if isinstance(after, str) and not after.strip().isdigit():        # a shot's id: after the last part of the cut that plays it
            hits = [i + 1 for i, p in enumerate(old['parts']) if p['clip'] == after.strip()]
            after = hits[-1] if hits else None
        try:
            after = int(after)
            if bar:
                bars = float(x.get('bars'))
                seconds = bars * bar / 24.0
            else:
                bars, seconds = None, float(x.get('seconds'))
            assert 0 <= after <= len(old['parts']) and math.isfinite(seconds) and 2.0 <= seconds <= 60.0 and (bars is None or bars == int(bars) >= 1)
        except (TypeError, ValueError, AssertionError, OverflowError):
            notes.append('dropped %s: "after" must be a part of the cut (0 to %d) and %s' % (
                tag, len(old['parts']), '"bars" a whole number of bars' if bar else '"seconds" its length'))
            continue
        inserts.append(dict(file=name, title=str(x.get('title') or 'sequence %d' % (len(inserts) + 1))[:80], after=after, bars=int(bars) if bars else None,
                            seconds=round(seconds, 3), says=up_to(says, 600, 'what %s says' % tag, notes), text=text.read_text(errors='replace')))
        items = x.get('archive')
        if isinstance(items, list) and items and all(isinstance(i, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,80}', i.strip()) for i in items):
            inserts[-1]['archive'] = [i.strip() for i in items]         # the items of the film's archive pack this sequence may show
        elif items:
            notes.append('%s: "archive" could not be read and is left out (a list of item ids of the pack)' % tag)
    trims = []
    longer = {'%s.%s' % (s['letter'], sid) for s in scenes for sid, n in s['notes'].items()     # the shots a note of this plan may make longer
              if any(x.get('frames') for x in [n] + (n.get('fallbacks') or []))}
    for x in raw.get('trims') if isinstance(raw.get('trims'), list) else []:
        try:
            part = int(x['part'])
            n = float(x.get('bars') if bar else x.get('frames'))
            assert 1 <= part <= len(old['parts']) and n == int(n) >= 1
            trims.append(dict(part=part, n=int(n), end='head' if x.get('end') == 'head' else 'tail'))
        except (TypeError, ValueError, KeyError, AssertionError, OverflowError):
            notes.append('dropped a trim that names no part or no whole number of %s: %r' % ('bars' if bar else 'frames', x))
            continue
        who = str(x.get('for') or '').strip()
        if who in longer:
            trims[-1]['for'] = who                   # it pays for the new length of that shot: made only when a version of that length is kept
        elif who:
            notes.append('the trim of part %d says it is for %r, and no note of this plan gives that shot another length: it is a trim like any other' % (part, who))
    lens = {'%s.%s' % (s['letter'], g['sid']): int(g['frames']) for s in old['scenes'] for g in s['groups']}
    for cid in sorted(longer):                       # what a longer shot adds against the trims the plan marks for it: said here, settled by the cut
        n = next(s for s in scenes if s['letter'] == cid.split('.')[0])['notes'][cid.split('.', 1)[1]]
        adds = max(x['frames'] - lens[cid] for x in [n] + (n.get('fallbacks') or []) if x.get('frames'))
        paid = int(round(sum(t['n'] for t in trims if t.get('for') == cid) * (bar or 1)))
        if adds - paid >= max(1, (bar or 1) / 2) and not int(cfg.get('revise_grow', 0) or 0):
            notes.append('the new length of %s adds %d frames and the trims marked for it take %d off: if a version of that length is kept, a program takes '
                         'the rest off the tails of the parts near the shot, in whole %s' % (cid, adds, paid, 'bars' if bar else 'frames'))
    if not inserts and not any(s['notes'] or s['row'] or s.get('again') for s in scenes):
        return None, notes + ['the plan changes nothing: no note, no trigger and no sequence could be read']
    plan = dict(scenes=scenes, inserts=inserts, trims=trims, keep=up_to(str(raw.get('keep') or ''), 3000, 'what must stay (`keep`)', notes),
                note=up_to(str(raw.get('note') or ''), 1500, 'the note on the plan', notes))
    if raw.get('words_style'):                       # the scheme of the words the revision shows, when the director wrote one
        import lib
        style = lib.words_style(dict(words_style=raw.get('words_style')))
        if lib.words_style(cfg):
            notes.append('"words_style" of the plan is not used: the film was given its scheme')
        elif style:
            plan['words_style'] = style
            if len(style) < len(re.sub(r'\s+', ' ', str(raw.get('words_style'))).strip()):
                notes.append('"words_style" is longer than %d characters: it is used up to its last whole sentence within them' % lib.WORDS_STYLE_MAX)
        else:
            notes.append('"words_style" could not be read and is left out: one paragraph of plain text, 20 to %d characters' % lib.WORDS_STYLE_MAX)
    return plan, notes


def sequence_again(x, scene, old, out, sequences, bar, notes):
    """A row's `again`: the sequence of the delivered film this scene is, made again from a new text. It plays
    where the delivered one played and as long; the rest of the cut does not move. (entry, None) or (None, why)."""
    if scene.get('kind') != 'graphic':
        return None, 'only a sequence of the delivered film can be made again ("again"); a built scene is changed by notes'
    if not sequences:
        return None, 'this film does not permit sequences (design: full), so its sequence cannot be made again'
    if not isinstance(x, dict):
        return None, '"again" is not an object'
    says, name = str(x.get('says') or '').strip(), str(x.get('file') or '')
    text = Path(out) / name if out and re.fullmatch(r'insert_[0-9]+\.md', name) else None
    if len(says) < 10 or text is None or text.is_symlink() or not text.is_file() or text.stat().st_size < 150:
        return None, '"again" needs "says" and a text file insert_<n>.md of its own'
    at = [k for k, p in enumerate(old['parts'], 1) if p['clip'].split('.')[0] == scene['letter']]
    if not at or at != list(range(at[0], at[-1] + 1)):
        return None, 'the delivered cut does not play it in one piece'
    frames = sum(p['to'] - p['from'] + 1 for p in old['parts'][at[0] - 1:at[-1]])
    bars = frames / bar if bar else None
    got = dict(file=name, title=str(x.get('title') or scene['title'])[:80], says=up_to(says, 600, 'what %s says' % name, notes), text=text.read_text(errors='replace'), parts=at, after=at[0] - 1,
               frames=frames, seconds=round(frames / 24.0, 3), bars=int(round(bars)) if bars and abs(bars - round(bars)) * bar <= 1.0 else None)
    items = x.get('archive')
    if isinstance(items, list) and items and all(isinstance(i, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,80}', i.strip()) for i in items):
        got['archive'] = [i.strip() for i in items]
    return got, None


def keep_text(keep):
    """What the director wants left alone in the whole revision, as it goes under every note: every sentence of
    it, in one paragraph. The words of a note unlock nothing (only its line `unlock` does), so a sentence that
    speaks of the camera or the focus holds them and cannot open them."""
    return ' '.join(line.strip() for line in str(keep or '').splitlines() if line.strip())


def words_in(cfg):
    """The language of every word the film shows (on the picture, in a sequence, readable in a shot), when the
    film's config names one (`words_language`, a film setting: lib.words_language is the rule for every text of
    the harness); None: the language of the brief, which nobody has to name."""
    import lib
    return lib.words_language(cfg)


def rounds(cfg):
    """How often a note of this revision may be tried: its first way, then its fallbacks (`revise_rounds`, a film
    setting passed to every continued scene, or set in `scene_cfg`; 1 to 3, and 1 when nothing is set: no
    fallback is worked)."""
    scene_cfg = (cfg or {}).get('scene_cfg') or {}
    for v in ((cfg or {}).get('revise_rounds'), scene_cfg.get('revise_rounds') if isinstance(scene_cfg, dict) else None):
        try:
            if v is not None and not isinstance(v, bool):
                return max(1, min(3, int(v)))
        except (TypeError, ValueError):
            pass
    return 1


def note_hints(n, tag, notes):
    """The hints of a note, or of one of its fallbacks, as far as they can be read: candidates, stage, risk,
    part, unlock and people. What cannot be read is left out and named in `notes`."""
    row = {}
    try:
        if n.get('candidates') is not None:
            row['candidates'] = max(1, min(3, int(n['candidates'])))
    except (TypeError, ValueError):
        pass
    if n.get('stage') in STAGES:
        row['stage'] = n['stage']
    for key, ok in (('risk', lambda w: re.fullmatch(r'[a-z][a-z-]{1,20}', w)), ('unlock', lambda w: w in GROUPS)):
        said = n.get(key)
        said = [w.strip().lower() for w in (re.split(r'[,;]', said) if isinstance(said, str) else said if isinstance(said, list) else []) if str(w).strip()]
        if said and all(isinstance(w, str) and ok(w) for w in said):
            row[key] = said
        elif n.get(key):
            notes.append('%s: "%s" could not be read and is left out' % (tag, key))
    what = n.get('part')
    if isinstance(what, str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}', what.strip()):
        row['part'] = what.strip().upper()             # the work package the thing of `risk` belongs to
    elif what:
        notes.append('%s: "part" could not be read and is left out' % tag)
    ask = n.get('people')
    if isinstance(ask, str) and ask.strip():
        row['people'] = ' '.join(ask.split())[:600]     # people moved by motion capture are asked for in this shot: one line
    elif ask:
        notes.append('%s: "people" could not be read and is left out' % tag)
    long = n.get('frames')
    if long not in (None, ''):
        try:
            assert not isinstance(long, bool) and float(long) == int(float(long)) and 1 <= int(float(long)) <= 9999
            row['frames'] = int(float(long))           # the shot's new length in frames (length_asked says whether the shot can have it)
        except (TypeError, ValueError, AssertionError, OverflowError):
            notes.append('%s: "frames" could not be read and is left out: the shot keeps its length' % tag)
    return row


def length_asked(row, was, cfg, tag, notes):
    """The line `frames` of a note or of one of its fallbacks, against the rule of the scene level (revise.
    length_rule): it stays in the row only when the shot can get that length. was: the shot's delivered length."""
    n = row.get('frames')
    if n is None:
        return
    if n == was:
        del row['frames']                            # the length it has
        return
    try:
        import revise
        why = revise.length_rule(n, was, row.get('stage') or 'fix', dict(cfg or {}, **((cfg or {}).get('scene_cfg') or {})))
    except ImportError:
        why = 'this install cannot change the length of a shot'
    if why:
        del row['frames']
        notes.append('%s: the new length of %d frames is not taken: %s. The shot keeps its %d frames' % (tag, n, why, was))


FALLBACK = '--- fallback ---'                        # the line before each further part of a note file (the scene level tries the parts in order)


def note_text(n, keep=None, words=None):
    """RUN/notes/<shot>.md of an adopted scene run: the optional first lines (`key: value`, as the scene level
    reads them), then the note in the director's words, then what the director wants left alone in the whole
    revision, and the language of the words a viewer can read when the film's config names one. A note with
    fallbacks has one further part for each, after a line `--- fallback ---`: a part is written as a note is,
    with its own first lines, and the scene level tries it only when no version of the part before was kept."""
    keep = keep_text(keep)
    tail = ('\n\nFor the whole revision the director asks that this stays as it is:\n\n' + keep) if keep else ''
    if words:
        tail += '\n\nEvery word a viewer can read in this film is in %s.' % words

    def one(x, keys):
        head = []
        if x.get('candidates'):
            head.append('candidates: %d' % x['candidates'])
        if x.get('stage'):
            head.append('stage: %s' % x['stage'])
        if x.get('frames'):
            head.append('frames: %d' % x['frames'])
        for key in keys:
            if x.get(key):
                head.append('%s: %s' % (key, ', '.join(x[key]) if isinstance(x[key], list) else x[key]))
        return ('\n'.join(head) + '\n\n' if head else '') + x['note'].strip() + tail
    return ''.join([one(n, ('risk', 'part', 'unlock', 'people'))] +
                   ['\n\n%s\n%s' % (FALLBACK, one(x, ('risk', 'part', 'unlock', 'people'))) for x in n.get('fallbacks') or []]) + '\n'


GUIDE = '''# This film was delivered and is being revised

Its client has seen it and asks for a revision, in these words:

%s
%s
Where these words and the guide below disagree, these words hold; everything else in the guide holds as it did.
Whoever makes a part of the film finds what is asked of that part in their own task: what is asked here and is not
in that task belongs to somebody else.

# The guide the film was delivered with

%s
'''


def guide_text(guide, brief, keep=None):
    """The guide of a revision: what the client asks now, what the director leaves alone, and the delivered guide,
    with the order they hold in. Everybody who gets the guide of a film gets this text, so that nobody works or
    judges by a rule that the client has taken back."""
    keep = keep_text(keep)
    return GUIDE % (brief.strip(), '\nThe director of the revision asks that this stays as it is in the whole film:\n\n%s\n' % keep if keep else '', guide.strip())


def up_to(text, most, tag, notes):
    """A text of the plan within `most` characters, up to its last whole sentence there; what is cut off is said."""
    if len(text) <= most:
        return text
    end = max(text.rfind(x, 0, most) for x in ('. ', '.\n', '! ', '? '))
    text = text[:end + 1 if end >= most // 2 else most].rstrip()
    notes.append('%s is longer than %d characters: it ends for everybody with "%s"' % (tag, most, ' '.join(text.split())[-80:]))
    return text


# ---------------------------------------------------------------------------------------------------------------
# the cut of a revision: the delivered cut with the sequences put in


def revised_cut(parts, clips, inserts=(), trims=(), grid=None, grow=0, valid=None, least=12, was=None):
    """parts: the delivered cut [{clip, from, to}]. clips: the rendered shots of the new film (film.clips_of).
    inserts: [dict(name, clips=[ids in order], after=k, bars=n or frames=n)], a sequence that goes in after part k
    of the delivered cut (0: before the first); with `parts` (numbers of delivered parts) it is a sequence of the
    delivered film made again: it plays in the place of those parts, and only what it is longer counts as added. trims: what the director asked to take off, [dict(part, n, end)],
    n in bars (frames for a film without a grid). grow: how much longer than the delivered film this one may get
    (bars, or frames). valid(edl): the film's own check of a cut; it returns (the cut as it will play, None) or
    (None, why).

    Returns (edl, report). Every delivered part keeps its shot and its frames unless a trim names it; a part that
    cannot (its shot has fewer frames now and no note asked for that, or is not rendered) is listed in the report
    under `lost` with the frames it played and the frames it would play, and the caller decides (lost_text). A sequence
    goes in only at a cut that lies on a bar line (the nearest one), as whole bars. What it adds beyond `grow`
    comes off in whole bars: first where the director said; then, by the program, at the tails of the parts
    nearest to the sequence (the longest first; none is left under one bar, and none loses more than half of
    itself while another way is open), so that the rest of the film stays on the bars it was cut to. The program
    looks further away, and to one side only, when the film's own check (its timeline) does not hold otherwise. A sequence for which no room can be made is left out and
    the report says why: without sequences the cut is the delivered one.

    was: {clip id: its length in the delivered film}. A shot that is rendered at another length now (its note gave
    it one, and its scene kept a version of that length) plays its new length: the part of the delivered cut that
    played the latest frames of the shot keeps its first frame and ends as far from the shot's last frame as it
    did (a part that played the whole shot plays the whole new one); other parts of the same shot play the frames
    they played. What a longer shot adds is paid like the frames of a sequence: by `grow`, by what shorter shots
    free, by the director's trims (one marked `for` a shot is made only when that shot is longer in this cut), then
    by the program, never off the longer shot itself. When it cannot be paid, the shot plays as many frames as it
    played before, from the same first frame, and the report says so. A shorter shot needs nothing: the film gets
    shorter by what nothing else takes up. With these rules the cut has the same length whether a version of
    another length was kept or not, unless the film may grow or a shot got shorter."""
    by = {c['id']: c for c in clips}
    bar = bar_frames(grid)
    rep = dict(inserts=[], trims=[], left_out=[], notes=[])
    base = []
    gone = {k for x in inserts for k in x.get('parts') or []}      # parts a sequence made again replaces: it plays in their place
    # the shots that have another length now, and the part of the delivered cut that takes the difference
    resized = {cid: (int(n), int(by[cid]['frames'])) for cid, n in (was or {}).items() if cid in by and int(by[cid]['frames']) != int(n)}
    takes = {}
    for k, p in enumerate(parts, 1):
        if p['clip'] in resized and k not in gone and (p['clip'] not in takes or p['to'] >= parts[takes[p['clip']] - 1]['to']):
            takes[p['clip']] = k
    longer, freed, rep['lengths'], rep['lost'] = [], 0, [], []
    for k, p in enumerate(parts, 1):
        if k in gone:
            continue
        c = by.get(p['clip'])
        if c is None:
            rep['notes'].append('part %d (%s) of the delivered cut has no rendered shot now: passed over' % (k, p['clip']))
            rep['lost'].append(dict(part=k, clip=p['clip'], played=[p['from'], p['to']], plays=None))
            continue
        h = int(c.get('handle') or 0)
        n0, n1 = resized.get(p['clip'], (c['frames'], c['frames']))
        mine = takes.get(p['clip']) == k
        to = p['to'] + (n1 - n0 if mine and n1 < n0 else 0)          # a shorter shot: this part ends as far from the new last frame as it did
        a, b = max(p['from'], 1 - h), min(to, c['frames'] + h)
        if (a, b) != (p['from'], p['to']) and not (mine and n1 < n0 and (a, b) == (p['from'], to)):
            rep['notes'].append('part %d (%s) plays frames %d-%d, not %d-%d: the shot has no more now' % (k, p['clip'], a, b, p['from'], p['to']))
        if ((a, b) != (p['from'], p['to']) or b - a + 1 < least) and not (mine and n1 < n0 and (a, b) == (p['from'], to)):
            # nobody asked for this: only a shot that a note made shorter may play fewer frames than it played (Revision.edit stops on it)
            rep['lost'].append(dict(part=k, clip=p['clip'], played=[p['from'], p['to']], plays=[a, b] if b - a + 1 >= least else None))
        if b - a + 1 < least:
            rep['notes'].append('part %d (%s) is passed over: fewer than %d frames of it are left' % (k, p['clip'], least))
            if mine:
                freed += p['to'] - p['from'] + 1
                rep['lengths'].append(dict(clip=p['clip'], part=k, was=n0, now=n1, played=[p['from'], p['to']], plays=None, frames=-(p['to'] - p['from'] + 1)))
            continue
        row = dict(clip=p['clip'], part=k, **{'from': a, 'to': b})
        if mine and n1 < n0:
            freed += (p['to'] - p['from']) - (b - a)
            rep['lengths'].append(dict(clip=p['clip'], part=k, was=n0, now=n1, played=[p['from'], p['to']], plays=[a, b], frames=(b - a) - (p['to'] - p['from'])))
        elif mine:                                   # a longer shot: what it adds must be paid before it plays
            b2 = min(p['to'] + (n1 - n0), c['frames'] + h)
            if b2 > b:
                longer.append(dict(name='the new length of %s' % p['clip'], clip=p['clip'], after=k, part=k, rows=[], frames=b2 - b, longer=True,
                                   plays=(a, b2), was=n0, now=n1, played=[p['from'], p['to']]))
        base.append(row)
    rep['delivered_frames'] = sum(p['to'] - p['from'] + 1 for p in parts)      # what the delivered film played, whatever of it is there now
    cuts = starts(parts)                             # the film frame (from 0) at which each delivered part begins, and the end
    where = {p['part']: i for i, p in enumerate(base)}

    def on_bar(k):
        return bar is None or bar_at(grid, cuts[k])[1] <= 1.0

    todo = []
    for x in sorted(inserts, key=lambda x: (x['after'], 0 if x.get('parts') else 1)):
        have = [by[i] for i in x['clips'] if i in by]
        total = sum(c['frames'] for c in have)
        want = int(round(x['bars'] * bar)) if bar and x.get('bars') else int(x.get('frames') or total)
        if total < want:                             # fewer frames than planned: the whole bars that are there
            want = int(round(math.floor(total / bar + 1e-6) * bar)) if bar else total
        rows, left = [], want
        for c in have:
            n = min(c['frames'], left)
            if n < least:
                break
            rows.append({'clip': c['id'], 'from': 1, 'to': n})
            left -= n
        if bar and rows and left:                    # the last piece is too short to play: end on the bar line before it
            keep, rows2 = int(round(math.floor((want - left) / bar + 1e-6) * bar)), []
            for r in rows:
                n = min(r['to'], keep)
                if n >= least:
                    rows2.append(dict(r, to=n))
                keep -= n
            rows = rows2
        got = sum(r['to'] for r in rows)
        if not rows or got < least or (bar and got < int(round(bar)) - 1):
            rep['left_out'].append(dict(name=x.get('name'), why='no frames of it are rendered, or less than one bar'))
            continue
        k = min(max(0, int(x['after'])), len(parts))
        room = sum(parts[i - 1]['to'] - parts[i - 1]['from'] + 1 for i in x.get('parts') or [])
        if room:                                     # made again: where the delivered one played, whatever the bars say there
            todo.append(dict(name=x.get('name'), after=k, rows=rows, frames=got, room=room))
            if got != room:
                rep['notes'].append('%s plays %d frames where the delivered sequence played %d' % (x.get('name'), got, room))
            continue
        if not on_bar(k):
            near = min((i for i in range(len(cuts)) if on_bar(i)), key=lambda i: abs(cuts[i] - cuts[k]), default=None)
            if near is None:
                rep['left_out'].append(dict(name=x.get('name'), why='no cut of the film lies on a bar line'))
                continue
            rep['notes'].append('%s goes in after part %d, not %d: that cut lies on a bar line' % (x.get('name'), near, k))
            k = near
        todo.append(dict(name=x.get('name'), after=k, rows=rows, frames=got))
    todo += longer                                   # after the sequences: when no room can be made, a longer shot gives way before a sequence does

    def build(ins, off):
        """The cut with these sequences in and these frames off: off = {part: [head, tail]}."""
        out, at = [], {}
        grown = {x['part']: x['plays'] for x in ins if x.get('longer')}      # the parts that play a longer shot at its new length
        for x in ins:                                # a sequence after a part that is gone plays after the last part before it
            before = [p['part'] for p in base if p['part'] <= x['after']]
            at.setdefault(before[-1] if before else 0, []).append(x)
        for x in at.get(0, []):
            out += x['rows']
        for p in base:
            h, t = off.get(p['part'], (0, 0))
            a, b = grown.get(p['part'], (p['from'], p['to']))
            out.append({'clip': p['clip'], 'from': a + h, 'to': b - t})
            for x in at.get(p['part'], []):
                out += x['rows']
        return out

    def take(length, need, pool, floor_of):
        """Whole bars off the tails of the parts in `pool`, the longest first, until `need` frames are off:
        {part: frames} or None when these parts cannot give that much."""
        got, length = {}, dict(length)
        step = int(round(bar)) if bar else 12        # a bar; half a second in a film without a grid
        while need > 0:
            n = step
            if n > need or need - n < step / 2:
                n = need                             # the last one takes what the rounding of a bar to frames left over
            free = [p for p in pool if length[p] - n >= floor_of(p)]
            if not free:
                return None
            p = max(free, key=lambda p: (length[p], -p))
            got[p] = got.get(p, 0) + n
            length[p] -= n
            need -= n
        return got

    one = int(round(bar)) if bar else 24             # what is left of a part that gives frames: a bar at least (a second without a grid)
    allow = (int(round(grow * bar)) if bar else int(grow or 0)) + freed      # what the film may grow, and what shorter shots free
    unit = (lambda n: int(round(n * bar))) if bar else (lambda n: int(n))
    edl = None
    while edl is None:
        growing = {x['part']: x for x in todo if x.get('longer')}
        full = {p['part']: (growing[p['part']]['plays'][1] - growing[p['part']]['plays'][0] if p['part'] in growing else p['to'] - p['from']) + 1 for p in base}
        paid_for = {x['clip'] for x in growing.values()}
        total = sum(x['frames'] - x.get('room', 0) for x in todo)       # what the sequences and the longer shots add (a sequence made again adds nothing at its own length)
        tries = []                                   # (the director's trims or not, how far from the sequence, which side)
        if todo and total > allow:
            spans = sorted({w for w in (1, 2, 3, 5, 8, 13, 21, 34, 55) if w < len(base)} | {len(base)})
            tries = [(d, w, side) for d in ((True, False) if trims else (False,)) for w in spans for side in ('both', 'before', 'after')]
            tries += [(False, len(base), 'any')]
        else:
            tries = [(False, 0, 'none')]
        why = None
        for director, w, side in tries:
            off, made, length = {}, [], dict(full)
            credit = allow                           # what the film may grow, then what the director took off, count for the first sequences
            if director:
                for t in trims:
                    n = unit(t['n'])
                    if t['part'] not in length or length[t['part']] - n < max(least, 24) or total - credit <= 0:
                        continue
                    if t.get('for') and t['for'] not in paid_for:      # it pays for a new length that is not in this cut
                        continue
                    if total - credit - n < (bar or 0) / 2:      # the last one takes exactly what is still to come off
                        n = total - credit
                    h, tl = off.get(t['part'], (0, 0))
                    off[t['part']] = (h + n, tl) if t['end'] == 'head' else (h, tl + n)
                    length[t['part']] -= n
                    credit += n
                    made.append(dict(part=t['part'], frames=n, end=t['end'], by='director'))
            good = True
            for x in todo:
                more = x['frames'] - x.get('room', 0)
                need = more - min(credit, more)
                credit -= more - need
                if need <= 0:
                    continue
                i = max((where[p] for p in where if p <= x['after']), default=-1)      # the place in `base` of the part before the sequence
                lo, hi = (0, len(base)) if side == 'any' else (i - w + 1 if side != 'after' else i + 1, i + w + 1 if side != 'before' else i + 1)
                pool = [p['part'] for p in base[max(0, lo):max(0, hi)] if p['part'] not in growing]      # (never off a shot that is being made longer)
                got = take(length, need, pool, (lambda p: one) if side == 'any' else (lambda p: max(one, (full[p] + 1) // 2)))
                if got is None:
                    good, why = False, why or 'no %d frames can be taken off other parts to keep the length of the film' % need
                    break
                for p, n in got.items():
                    h, tl = off.get(p, (0, 0))
                    off[p] = (h, tl + n)
                    length[p] -= n
                    made.append(dict(part=p, frames=n, end='tail', by='program'))
            if not good:
                continue
            cand, bad = valid(build(todo, off)) if valid else (build(todo, off), None)
            if cand is not None:
                edl, rep['trims'] = cand, made
                if trims and not director:
                    rep['notes'].append('the trims the director asked for were not made: with them the cut did not pass the film\'s own check')
                break
            why = 'the film\'s own check does not hold with it: %s' % str(bad)[:300]
        if edl is None:
            if not todo:                             # the delivered cut itself does not pass: it is still what the film has
                edl = build([], {})
                rep['notes'].append('the delivered cut does not pass the film\'s own check as it stands: %s' % str(why)[:300])
                break
            gone = todo.pop()                        # without the last sequence (a longer shot first: it then plays as many frames as it played)
            rep['left_out'].append(dict(name=gone['name'], why=(why or 'no room could be made for it') +
                                        ('; the shot plays %d frames from frame %d, as it did' % (gone['played'][1] - gone['played'][0] + 1, gone['plays'][0])
                                         if gone.get('longer') else '')))
            if gone.get('longer'):
                rep['lengths'].append(dict(clip=gone['clip'], part=gone['part'], was=gone['was'], now=gone['now'], played=gone['played'],
                                           plays=[gone['plays'][0], gone['plays'][0] + gone['played'][1] - gone['played'][0]], frames=0, taken=False))
    for x in todo:
        if x.get('longer'):
            rep['lengths'].append(dict(clip=x['clip'], part=x['part'], was=x['was'], now=x['now'], played=x['played'], plays=list(x['plays']), frames=x['frames']))
    rep['lengths'].sort(key=lambda x: x['part'])
    todo = [x for x in todo if not x.get('longer')]
    rep['inserts'] = [dict(dict(name=x['name'], after=x['after'], frames=x['frames'], clips=[r['clip'] for r in x['rows']]), **(dict(again=True) if x.get('room') else {}))
                      for x in todo]
    rep['trims'] = [dict(t, clip=next(p['clip'] for p in base if p['part'] == t['part'])) for t in rep['trims']]
    rep['frames'] = sum(e['to'] - e['from'] + 1 for e in edl)
    return edl, rep


# ---------------------------------------------------------------------------------------------------------------
# a delivered scene used as it is


KEPT = Path('adopt') / 'as_delivered.json'           # in a scene run: the record of a delivered scene that was copied and is used as it is


def lost_text(rep):
    """None, or why the cut of a revision cannot be laid: parts of the delivered cut that no note, trim or sequence
    of the revision names would play fewer frames than the delivered film played (report `lost` of revised_cut).
    Such a cut is shorter than the film and moves everything after it, so it is never laid without a word."""
    lost = rep.get('lost') or []
    if not lost:
        return None
    rows = ['part %d (%s) played frames %d-%d and would %s' % (
        x['part'], x['clip'], x['played'][0], x['played'][1], 'play %d-%d' % tuple(x['plays']) if x['plays'] else 'not play at all') for x in lost]
    n = sum(x['played'][1] - x['played'][0] - (x['plays'][1] - x['plays'][0] if x['plays'] else -1) for x in lost)
    return ('the revision would take %d frame%s off %d part%s of the delivered cut that it does not name: %s. These frames are not in the scene runs '
            'of this film (the extra frames of a shot, config `handle`, or a shot that is not rendered): when they are there the cut is laid as '
            'delivered; a shot that is meant to play fewer frames gets a note with `frames`' % (
                n, '' if n == 1 else 's', len(lost), '' if len(lost) == 1 else 's', '; '.join(rows[:12]) + ('; and %d more' % (len(rows) - 12) if len(rows) > 12 else '')))


def seed_kept(scene, run, copies=6, log=print):
    """A delivered scene that the revision does not touch: its contract, its plan, its sound and its frames are
    copied into the scene run of the new film (of a shot with graphics on the picture: the frames the delivered
    film played). Each frame gets a receipt made at the copy: its digest and size as they were read while
    copying, and the file it was copied from. Nothing is invented: a delivered frame whose
    plan names the digest of its scene file keeps that, one of an older install has none, as its group has none.
    No scheduler is started for such a run. The delivered run is only read. Done once: a second call finds the
    record and returns it; a copy that was interrupted is finished."""
    from concurrent.futures import ThreadPoolExecutor
    import evidence
    run, src = Path(run), Path(scene['run'])
    total = sum(g['frames'] for g in scene['groups'])
    done = rj(run / KEPT)
    if isinstance(done, dict) and done.get('from') == str(src) and done.get('frames') == total and (run / 'farm' / 'closed').is_file():
        return done
    for d in ('hand', 'farm/out', 'sound'):
        (run / d).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / 'hand' / 'contracts.json', run / 'hand' / 'contracts.json')
    size = [int(x) for x in scene['resolution']]
    import farmprice
    jobs = [(g, f) for g in scene['groups'] for f in range(1, g['frames'] + 1)]
    jobs += [(g, f) for g in scene['groups'] for f in farmprice.handle_ids(0, g['frames'], g.get('handle', 0))]

    def one(job):
        g, f = job
        fid = g['base'] + f
        a, b = Path(g.get('dir') or src / 'farm' / 'out') / ('%04d.png' % fid), run / 'farm' / 'out' / ('%04d.png' % fid)
        was = rj(b.with_suffix('.json'))
        if isinstance(was, dict) and b.is_file() and not b.is_symlink() and was.get('adopted_from') == str(a) and was.get('bytes') == b.stat().st_size:
            return fid, was['sha256']
        if not a.is_file() or a.is_symlink():
            raise RuntimeError('the delivered scene lacks frame %s' % a)
        tmp = b.with_name('.%s.part' % b.name)
        h = hashlib.sha256()
        with open(a, 'rb') as fa, open(tmp, 'wb') as fb:
            for block in iter(lambda: fa.read(1 << 20), b''):
                h.update(block)
                fb.write(block)
        evidence.png(tmp, size)                      # a whole picture of the size the contract names
        os.replace(tmp, b)
        seen = rj(a.with_suffix('.json'), {}) or {}
        if not 1 <= f <= g['frames'] and (seen.get('frame'), seen.get('shot'), seen.get('f')) != (fid, g['sid'], f):
            raise RuntimeError('wrong receipt for spare frame %s' % a)
        if seen.get('sha256') and seen['sha256'] != h.hexdigest():
            raise RuntimeError('the delivered frame differs from its receipt: %s' % a)
        rec = dict(frame=fid, shot=g['sid'], f=f, size=size, sha256=h.hexdigest(), bytes=b.stat().st_size, adopted_from=str(a),
                   delivered_render_s=seen.get('render_s'))
        if g.get('sha256'):
            rec['blend_sha256'] = g['sha256']
        wj(b.with_suffix('.json'), rec)
        return fid, h.hexdigest()
    with ThreadPoolExecutor(max(1, int(copies))) as ex:
        got = list(ex.map(one, jobs))
    groups = []                                      # as the scene level writes a shot whose delivered frames stand (evidence.farm reads `adopted`)
    for g in scene['groups']:
        mine = [(fid, d) for fid, d in got if g['base'] < fid <= g['base'] + g['frames']]
        row = dict(sid=g['sid'], frames=g['frames'], length=g['frames'], pick=None, adopted=dict(frames_sha256=frames_print(mine), source=str(src)))
        if g.get('handle'):
            row['handle'] = g['handle']
        if g.get('sha256'):
            row['sha256'] = g['sha256']
        groups.append(row)
    wj(run / 'farm' / 'plan.json', dict(groups=groups, adopted=True))
    if (src / 'sound' / 'ambience.wav').is_file():
        shutil.copyfile(src / 'sound' / 'ambience.wav', run / 'sound' / 'ambience.wav')
    lic = rj(src / 'lanes' / 'LICENCES.json')        # what of the lanes is in these pictures: the record goes with the copy
    if isinstance(lic, dict):
        wj(run / 'lanes' / 'LICENCES.json', dict(lic, kept_from=str(src)))
    # The revision uses these pictures and sound unchanged. It makes new masters of its own.
    if (src / 'film/delivery.json').is_file():
        import deliver
        lacks = {k: v for k, v in deliver.read(src / 'film')['lacks'].items() if not v.get('master')}
        if lacks:
            wj(run / 'film/delivery.json', dict(version=deliver.VERSION, tasks={}, masters={}, lacks=lacks, kept_from=str(src)))
    (run / 'farm' / 'closed').touch()
    rec = dict(as_delivered=True, at=time.time(), frames=total, frames_sha256=frames_print(got), **{'from': str(src)})
    said = {g['sid']: g['graphics'] for g in scene['groups'] if g.get('graphics')}
    if said:
        rec['graphics'] = said                       # shots whose frames carry graphics a lane printed: a later revision asks for the same words
    wj(run / KEPT, rec)
    log('scene', run.name, 'is used as delivered: %d frames copied from %s' % (total, src))
    return rec


def frames_print(rows):
    """One fingerprint over pictures: [(picture number, digest)], in order."""
    return hashlib.sha256(json.dumps(sorted([int(f), str(d)] for f, d in rows), separators=(',', ':')).encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------------------
# what film.py calls


class Revision:
    def __init__(self, ns):
        self.ns = ns                                 # the film driver's own names: its config, its folders, its functions
        self._old = self._plan = self._known = None

    @property
    def cfg(self):
        return self.ns['CFG']

    @property
    def on(self):
        return on(self.cfg)

    @property
    def dir(self):
        return self.ns['RUN'] / 'revise'

    def log(self, *a):
        self.ns['log'](*a)

    def old(self):
        if self._old is None:
            self._old = rj(self.dir / 'delivered.json')
        return self._old

    def plan(self):
        if self._plan is None:
            self._plan = rj(self.dir / 'plan.json')
        return self._plan

    def grid(self):
        return rj(self.ns['MUSIC'] / 'beats.json') if self.ns['has_music']() else None

    # ---- 0-adopt

    def adopt(self):
        from concurrent.futures import ThreadPoolExecutor
        f, cfg = self.ns, self.cfg
        RUN, POOL, SHARED, REF = f['RUN'], f['POOL'], f['SHARED'], f['REF']
        try:
            old = delivered(cfg['adopt'])
        except (ValueError, OSError, KeyError, TypeError) as e:
            raise RuntimeError('the delivered film cannot be read: %s' % e)
        src = Path(old['run'])
        if f['N'] < len(old['scenes']):
            raise RuntimeError('the delivered film has %d scenes and this revision names %d scene runs: name at least as many in scene_runs '
                               '(one more for each sequence that may be inserted)' % (len(old['scenes']), f['N']))
        clash = [s['name'] for s, name in zip(old['scenes'], cfg['scene_runs']) if (POOL / name).resolve() == Path(s['run']).resolve()]
        if clash or src == RUN.resolve():
            raise RuntimeError('the revision would write into the delivered film (%s): give it runs of its own' % (clash or src))
        self.dir.mkdir(parents=True, exist_ok=True)
        SHARED.mkdir(exist_ok=True)
        note = {}
        for name in ('BIBLE.md', 'shared.py', 'BEATS.md', 'timeline.json'):
            if (src / 'shared' / name).is_file():
                shutil.copyfile(src / 'shared' / name, SHARED / name)
        if not (SHARED / 'BIBLE.md').is_file():
            (SHARED / 'BIBLE.md').write_text('The delivered film has no guide. Keep to the film\'s description:\n\n' + str(f['TEXT']) + '\n')
            note['BIBLE.md'] = 'missing'
        shutil.copyfile(SHARED / 'BIBLE.md', self.dir / 'BIBLE.md')      # the guide as delivered, for the director; the one in shared/ gets the revision's words (show)
        if not (SHARED / 'shared.py').is_file():
            (SHARED / 'shared.py').write_text('"""The delivered film has no shared module."""\n')
            note['shared.py'] = 'missing'
        (RUN / 'scenes').mkdir(exist_ok=True)
        for k, s in enumerate(old['scenes'], 1):
            text = src / 'scenes' / ('%d.md' % k)
            (RUN / 'scenes' / ('%d.md' % k)).write_text(text.read_text(errors='replace') if text.is_file() else
                                                         '"%s"\n\nA scene of the delivered film; its shots are in its contract.\n' % s['title'])
        if (src / 'ref').is_dir():                   # the reference pack: copied whole (a second start copies only what is missing)
            for p in sorted((src / 'ref').rglob('*')):
                dst = REF / p.relative_to(src / 'ref')
                if p.is_dir() and not p.is_symlink():
                    dst.mkdir(parents=True, exist_ok=True)
                elif p.is_file() and not (dst.is_file() and dst.stat().st_size == p.stat().st_size):
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    tmp = dst.with_name('.%s.part' % dst.name)
                    shutil.copyfile(p, tmp)
                    os.replace(tmp, dst)
        clips = old_clips(old)
        sheets = self.dir / 'sheets'
        if sheets.exists():
            shutil.rmtree(sheets)
        sheets.mkdir()
        jobs = []
        for c in clips:
            n = c['frames']
            three = sorted({1, max(1, round(n * .5)), n})
            cmd = [f['FF'], '-y', '-loglevel', 'error']
            for x in three:
                cmd += ['-i', old_frame(c, x)]
            cmd += ['-filter_complex', ''.join('[%d:v]scale=480:-2[s%d];' % (i, i) for i in range(len(three))) +
                    ''.join('[s%d]' % i for i in range(len(three))) + ('hstack=%d' % len(three) if len(three) > 1 else 'null'), '-q:v', '4',
                    str(sheets / (c['id'] + '.jpg'))]
            w, h = c['resolution']
            jobs.append((cmd, (len(three) * 480, f['evidence'].thumbnail(w, h, 480)[1])))
        with ThreadPoolExecutor(6) as ex:
            bad = sum(1 for r in ex.map(lambda job: f['evidence'].derive(*job), jobs) if not r)
        masters = {name: sha(src / 'film' / name) for name in MASTERS if (src / 'film' / name).is_file()}
        old['masters'] = masters
        wj(self.dir / 'delivered.json', old)
        self._old = old
        self.log('revision: the delivered film %s: %d scenes, %d shots, a cut of %d parts and %d frames%s' % (
            src, len(old['scenes']), len(clips), len(old['parts']), old['frames'], '; %d contact sheets could not be made' % bad if bad else ''))
        return dict(ok=True, scenes=len(old['scenes']), shots=len(clips), parts=len(old['parts']), frames=old['frames'], sheets_failed=bad,
                    masters=masters, note=note, **{'from': str(src)})

    # ---- 0-music

    def music(self):
        """The grid the delivered film was planned on. An even grid (no file was there) is made longer by the
        bars the revision may add; a grid found in a file is as long as the file."""
        f, cfg = self.ns, self.cfg
        import beats as beatlib
        src = Path(self.old()['run'])
        grid = rj(src / 'music' / 'beats.json')
        if not isinstance(grid, dict) or not grid.get('beats'):
            return f['stage_music']()                # the delivered film had none: as for a new film
        grow = max(0, int(cfg.get('revise_grow', 0) or 0))
        if grow and not grid.get('analysed'):
            per = int(grid.get('beats_per_bar') or 4)
            grid = beatlib.grid(float(grid['tempo_bpm']), float(grid['seconds']) + grow * per * 60.0 / float(grid['tempo_bpm']), per)
        beatlib.write(grid, f['MUSIC'])
        f['SHARED'].mkdir(exist_ok=True)
        shutil.copyfile(f['MUSIC'] / 'BEATS.md', f['SHARED'] / 'BEATS.md')      # what the scenes are given, as the showrunner's stage does
        was = rj(src / 'stage' / '0-music.json', {}) or {}
        self.log('music: the grid of the delivered film, %.1f s, %.1f beats a minute, %d bars' % (grid['seconds'], grid['tempo_bpm'], len(grid['bars'])))
        return dict(ok=True, seconds=grid['seconds'], tempo=grid['tempo_bpm'], bars=len(grid['bars']), sections=grid.get('sections') or [],
                    analysed=bool(grid.get('analysed')), note='the grid of the delivered film', sha256=was.get('sha256'), adopted=True)

    # ---- 1-show

    def table(self, old, grid):
        """CLIPS.md for the director: the delivered cut part by part, and where each part begins on the music."""
        clips = {c['id']: c for c in old_clips(old)}
        cuts = starts(old['parts'])
        bar = bar_frames(grid)
        L = ['# The delivered cut', '', 'Every part of the film as it was delivered, in the order it plays. A shot is named by its scene\'s letter, '
             'a dot and its id. 24 frames are one second.', '',
             '| part | shot | scene | frames of the shot | plays from | %swhat the shot is for |' % ('begins on | ' if bar else ''),
             '|---|---|---|---|---|%s---|' % ('---|' if bar else '')]
        for k, p in enumerate(old['parts'], 1):
            c = clips[p['clip']]
            t = cuts[k - 1] / 24.0
            where = ''
            if bar:
                n, d = bar_at(grid, cuts[k - 1])
                where = ' bar %d |' % n if d <= 1.0 else ' between bar lines |'
            L.append('| %d | `%s` | %s | %d-%d of %d | %d:%04.1f |%s %s |' % (
                k, c['id'], c['title'], p['from'], p['to'], c['frames'], int(t // 60), t % 60, where,
                re.sub(r'\s+', ' ', (c['shot_title'] + ': ' + c['intent']).strip(': ')).replace('|', '/')[:300] +
                (' [words on the picture: "%s"]' % re.sub(r'\s+', ' ', str(c['graphics'].get('says'))).replace('|', '/')[:120] if (c.get('graphics') or {}).get('says') else '')))
        t = cuts[-1] / 24.0
        L += ['', 'The film is %d frames long (%d:%04.1f).' % (cuts[-1], int(t // 60), t % 60)]
        left = sorted(set(clips) - {p['clip'] for p in old['parts']})
        if left:
            L += ['', 'Rendered and not in the cut: %s. A note for one of them changes nothing a viewer sees.' % ', '.join('`%s`' % x for x in left)]
        for s in old['scenes']:
            if s.get('fixed'):
                L += ['', 'Scene %s ("%s") cannot be changed in a revision (%s): write no note and no trigger for it.' % (s['letter'], s['title'], s['fixed'])]
                if s.get('kind') == 'graphic':
                    L[-1] += ' It is a sequence: where this revision can make sequences, it can be made again as a whole (`"again"` in its row).'
        if bar:
            L.append('One bar of its music is %.1f frames. A sequence can be put in only where a part begins on a bar line.' % bar)
        return '\n'.join(L) + '\n'

    def around(self, old, k):
        """The titles of the scenes on both sides of the cut after part k of the delivered film."""
        title = {s['letter']: s['title'] for s in old['scenes']}
        parts = old['parts']
        return (title.get(parts[k - 1]['clip'].split('.')[0], '') if 1 <= k <= len(parts) else 'the beginning of the film',
                title.get(parts[k]['clip'].split('.')[0], '') if 0 <= k < len(parts) else 'the end of the film')

    def rows(self, plan, old):
        """The scenes of the revised film as rows of the show (the delivered ones in their order, then the
        sequences), with what the lanes of this film take of each row. Marks in the plan which delivered scenes
        stay as they are (`kept`) and which scene run each sequence gets (`scene`, from 1). Returns (rows, notes)."""
        cfg, lanerun = self.cfg, self.ns['lanerun']
        scenes, notes = [], []
        pack = Path(self.ns['REF']) / 'archive'
        have = {r['id'] for r in lanerun.pack_items(pack)} if (pack / 'MANIFEST.json').is_file() else None

        def admitted(items, who):                    # the items of a row that the film's archive pack has (all, when the film has no pack to compare with)
            items = items if isinstance(items, list) else []
            if have is None:
                return items
            gone = [i for i in items if i not in have]
            if gone:
                notes.append('%s names archive items the pack of this film does not have: %s (left out)' % (who, ', '.join(str(i) for i in gone)[:300]))
            return [i for i in items if i in have]
        for k, s in enumerate(old['scenes']):
            row = dict(file='scene_%d.md' % (k + 1), title=s['title'], seconds=s['seconds'], kind=s.get('kind') or 'set')
            x = plan['scenes'][k].get('again')
            if x:                                    # a sequence of the delivered film, made again: a sequence like an inserted one, in the run of its scene
                new = dict(row, title=x['title'], seconds=x['seconds'], kind='graphic')
                items = admitted(x.get('archive'), 'sequence %s' % s['letter'])
                new.update(lanerun.film_row(cfg, dict(new, info=[dict(form='sequence', says=x['says'], **{'from': 'director'})], **(dict(archive=items) if items else {}))))
                if new.get('kind') == 'graphic':
                    plan['scenes'][k].update(kept=False, notes={}, row={})
                    scenes.append(new)
                    continue
                notes.append('scene %s: this film does not take it as a sequence: it stays as delivered' % s['letter'])
                del plan['scenes'][k]['again']
            mine = dict(plan['scenes'][k]['row'])
            if 'archive' in mine:
                mine['archive'] = admitted(mine['archive'], 'scene %s' % s['letter'])
                if not mine['archive']:
                    del mine['archive']
            asked = {a: b for a, b in lanerun.film_row(cfg, dict(row, **mine)).items() if a != 'kind'}
            if mine and not asked:
                notes.append('scene %s asks the lanes for something this film has not switched on: nothing of it is made' % s['letter'])
            plan['scenes'][k]['kept'] = not plan['scenes'][k]['notes'] and not asked
            # A scene that is continued gets its delivered frames without the graphics a lane printed on them (the
            # lane of the new run prints again, or takes over the delivered print of a shot whose frames and words
            # stand: lanerun.delivered_print): the words its delivered shots carry are asked for again, on the
            # same shots, unless the director asks for words on that shot. A scene that is kept plays them as they are.
            words = [g for g in s['groups'] if (g.get('graphics') or {}).get('says')]
            if words and not plan['scenes'][k]['kept']:
                info = mine.get('info') if isinstance(mine.get('info'), list) else [mine['info']] if mine.get('info') else []
                named = {str(x.get('shot') or '').split('.')[-1].strip().upper() for x in info if isinstance(x, dict)}
                again = [dict(form='onpicture', shot=g['sid'], says=g['graphics']['says'], **{'from': g['graphics'].get('asked_by') or 'director'})
                         for g in words if g['sid'].upper() not in named]
                got = {a: b for a, b in lanerun.film_row(cfg, dict(row, **dict(mine, info=info + again))).items() if a != 'kind'}
                have = {str(x.get('shot') or '').upper() for x in got.get('info') or [] if isinstance(x, dict)}
                lost = [g['sid'] for g in words if g['sid'].upper() not in have]
                if lost:
                    notes.append('scene %s is continued, and its shots %s carry words on the picture in the delivered film: this film cannot print them again '
                                 '(graphics on the picture are not switched on), so these shots play without them' % (s['letter'], ', '.join(lost)))
                asked = got or asked
            row.update(asked)                        # what the lanes of this film accept of the row ({} with none on)
            scenes.append(row)
        good = []
        for x in plan['inserts']:
            row = dict(file=x['file'], title=x['title'], seconds=x['seconds'], kind='graphic')
            items = admitted(x.get('archive'), 'sequence %s' % x['file'])
            row.update(lanerun.film_row(cfg, dict(row, info=[dict(form='sequence', says=x['says'], **{'from': 'director'})], **(dict(archive=items) if items else {}))))
            if row.get('kind') != 'graphic':
                notes.append('sequence %s: this film does not take it as a sequence: left out' % x['file'])
                continue
            x['scene'] = len(scenes) + 1
            scenes.append(row)
            good.append(x)
        plan['inserts'] = good
        return scenes, notes

    def cold_read(self, old):
        """Advisory: the readers of the plan review read the shot list of the delivered film, so that the director
        knows what a first-time viewer could not tell. Waits a few minutes at most; returns the file or None."""
        f, cfg = self.ns, self.cfg
        an = f['animatic']
        try:
            if an.mode(cfg) == 'off':
                return None
            show = dict(title=old['title'], scenes=[dict(title=s['title'], seconds=s['seconds']) for s in old['scenes']])
            runs = [Path(s['run']) for s in old['scenes']]
            if an.film_poll(f['RUN'], show, runs, cfg, force=True, log=self.log) is None:
                return None
            state = an.read(f['RUN'] / 'plan' / 'state.json') or {}
            until = time.time() + 60 * float(cfg.get('revise_read_min', 6))
            names = [r['name'] for r in state.get('readers') or []]
            while names and time.time() < until and len(an.answers_of(state)) < len(names):
                time.sleep(5)
            return an.decide(f['RUN'] / 'plan', 'revise', None, self.log)
        except Exception as e:                      # the review is advice: the director works without it
            self.log('revision: no cold read of the delivered film:', repr(e)[:300])
            return None

    def show(self):
        f, cfg = self.ns, self.cfg
        RUN, SHARED, REF, MUSIC = f['RUN'], f['SHARED'], f['REF'], f['MUSIC']
        lanerun, lib = f['lanerun'], f['lib']
        old = self.old()
        grid = self.grid()
        tline = f['film_timeline']()
        bar = bar_frames(grid)
        D = len(old['scenes'])
        (self.dir / 'CLIPS.md').write_text(self.table(old, grid))
        (self.dir / 'contracts').mkdir(exist_ok=True)
        for s in old['scenes']:
            if (Path(s['run']) / 'hand' / 'contracts.json').is_file():
                shutil.copyfile(Path(s['run']) / 'hand' / 'contracts.json', self.dir / 'contracts' / (s['letter'] + '.json'))
        brief = str(cfg.get('revise_text') or '')
        if brief and len(brief) < 400 and Path(brief).is_file():
            brief = Path(brief).read_text(errors='replace')
        brief = brief.strip()
        if len(brief) < 20:
            raise RuntimeError('a revision needs its brief: config `revise_text`, a text or the path of one')
        (self.dir / 'BRIEF.md').write_text(brief + '\n')
        seq = bool(cfg.get('graphic'))               # the film permits scenes of the kind graphic (its own key, or design "full")
        room = max(0, f['N'] - D) if seq else 0
        grow = max(0, int(cfg.get('revise_grow', 0) or 0))
        guide = self.dir / 'BIBLE.md'
        if not guide.is_file():                      # (a run whose film was read before this guide was kept)
            shutil.copyfile(SHARED / 'BIBLE.md', guide)
        files = [(guide, 'BIBLE.md'), (self.dir / 'CLIPS.md', 'CLIPS.md'), (self.dir / 'sheets', 'sheets'), (self.dir / 'contracts', 'contracts')]
        files += [(RUN / 'scenes' / ('%d.md' % k), 'scenes/%s.md' % s['letter']) for k, s in enumerate(old['scenes'], 1)]
        if grid:
            files += [(MUSIC / 'BEATS.md', 'BEATS.md'), (MUSIC / 'beats.json', 'beats.json')]
        if tline:
            (self.dir / 'TIMELINE.md').write_text(f['timelib'].for_editor(tline, old_clips(old), f['pinned'](grid)))
            files.append((self.dir / 'TIMELINE.md', 'TIMELINE.md'))
        review = self.cold_read(old)
        if review and Path(review).is_file():
            files.append((review, f['animatic'].NAME))
        minutes = int(round(float(cfg.get('revise_plan_min', 40)) * f['SCALE']))
        if bar:
            length = ('A sequence is a whole number of bars long (`"bars"`). The film may get up to %d bars longer than it was; beyond that, what a '
                      'sequence adds must come off elsewhere in whole bars.' % grow) if grow else \
                     ('A sequence is a whole number of bars long (`"bars"`). The film keeps its length: what a sequence adds must come off '
                      'elsewhere in whole bars.')
        else:
            length = 'A sequence has a length in seconds (`"seconds"`); the film %s.' % (
                'may get up to %d seconds longer' % grow if grow else 'keeps its length, so the same number of frames must come off elsewhere (`"frames"` in a trim)')
        longest = float((cfg.get('scene_cfg') or {}).get('revise_length_max') or cfg.get('revise_length_max', 3.0))
        if bar:
            pay = ('What a longer shot adds must come off elsewhere%s: name the trims that pay for it (`trims`, each with `"for"` and the shot); '
                   'where you name none, or too few, a program takes whole bars off the tails of the longest parts near the shot. Change a length by '
                   'whole bars (one bar is %.1f frames), or by whole beats at the least, so that the cuts after the shot stay on the music. A shot '
                   'that gets shorter makes the film that much shorter, unless a longer shot or a sequence takes the time up.'
                   % (', beyond the %d bars the film may grow' % grow if grow else ' (the film keeps its length)', bar))
        else:
            pay = ('What a longer shot adds must come off elsewhere%s: name the trims that pay for it (`trims`, in frames, each with `"for"` and the '
                   'shot); where you name none, or too few, a program takes the frames off the tails of the longest parts near the shot. A shot that '
                   'gets shorter makes the film that much shorter, unless a longer shot or a sequence takes the time up.'
                   % (', beyond the %d seconds the film may grow' % grow if grow else ' (the film keeps its length)'))
        import figureplan
        plans = figureplan.on(cfg.get('scene_cfg'))
        text = (f['ROLES'] / 'REVDIRECTOR.md').read_text()
        tail = lanerun.show_tail(cfg, REF).replace('`film.json`', '`revision.json`')        # how to ask for a lane this film has on ('' with none)
        style, most = lib.words_style(cfg), rounds(cfg) - 1
        again = seq and any(s.get('kind') == 'graphic' for s in old['scenes'])     # a sequence of the delivered film can be made again in its own scene run
        for tag, keep in (('FIGPLAIN', not plans), ('FIGPLAN', plans),
                          ('MUSIC', bool(grid)), ('TIMELINE', bool(tline)), ('REF', f['has_ref']()), ('SEQ', room > 0), ('NOSEQ', room <= 0), ('AGAIN', bool(again)),
                          ('READ', bool(review)), ('NOLIMIT', bool(cfg.get('nolimit'))), ('FALLBACK', most > 0),
                          ('ARCHIVE', 'The archive pack of this film' in tail and (room > 0 or again)),
                          ('WORDSTYLE', bool(style)), ('WORDSTYLEASK', '"words_style"' in tail)):
            text = lib.cut(text, tag, keep=keep)
        text = f['fill'](text, FILM_TEXT=f['TEXT'], REVISE_TEXT=brief, REVISE_MIN=minutes, PARTS=len(old['parts']), ROOM=room, LENGTH=length, LENGTH_MAX='%g' % longest, LENGTH_PAY=pay, SEQ_MADE=lanerun.lanes.seq_made(cfg),
                         WORDS_LANGUAGE=words_in(cfg) or "the language of the client's words above",
                         **dict(dict(FALLBACKS='one' if most == 1 else 'two') if most > 0 else {}, **(dict(WORDS_STYLE=style) if style else {})))
        text += tail
        if review:
            text += '\n\n' + f['animatic'].note()
        res, plan, earlier = dict(tries=[]), None, ''
        for k, name in enumerate(('revise', 'revise2')):
            model = 'claude' if (k == 0 and cfg.get('fable') and cfg.get('revise_model', 'codex') == 'claude') else 'codex'
            d = f['new_session'](name, text + earlier, 'revision director', files=files, pool=None if model == 'claude' else 'hi', warm=False)
            kw = dict(ro=['%s:ref' % REF]) if f['has_ref']() else {}
            if cfg.get('nolimit'):
                kw.update(nolimit=True, topup=2)
            f['submit'](name, d, kind=model, ngpu=0, minutes=minutes, **kw)
            rec = f['wait']([name])[name]
            out = d / 'work' / 'out'
            raw = rj(out / 'revision.json') if f['evidence'].admit(d) else None
            plan, notes = check_plan(raw, old, cfg, out, grid, room, seq) if raw is not None else (None, ['the session left no revision.json that can be read'])
            if plan is not None:
                scenes, more = self.rows(plan, old)
                notes += more
                if not plan['inserts'] and all(s['kept'] for s in plan['scenes']):      # (a sequence made again is not kept)
                    plan, notes = None, notes + ['nothing of the plan can be made by this film: no note, no trigger its lanes take, no sequence']
            res['tries'].append(dict(name=name, model=model, rc=rec.get('rc'), valid=plan is not None, notes=notes))
            if plan is not None:
                for name2 in ('revision.json', 'REVISION.md'):
                    if (out / name2).is_file():
                        shutil.copyfile(out / name2, self.dir / ('director_' + name2))
                break
            self.log('revision director session', name, 'left no valid plan:', notes)
            earlier = ('\n\n## A plan before yours was refused\n\nAnother director wrote a `revision.json` for this film and the program that reads it '
                       'did not accept it, for this reason: %s\n\nYou do not see that plan. Make yours so that this cannot be said of it.\n'
                       % re.sub(r'\s+', ' ', str(notes))[:1500])
        if plan is None:
            raise RuntimeError('two revision director sessions left no valid plan')
        for x in plan['inserts']:                    # the text of each sequence, as a scene of the film
            length = ('It is %d bars of the film\'s music long (%d frames), and its first frame is on a bar line: counted from there a beat is '
                      '%.1f frames and a bar %.1f frames.' % (x['bars'], round(x['bars'] * bar), bar / int(grid.get('beats_per_bar') or 4), bar)) \
                if bar and x.get('bars') else 'It is %.1f seconds long.' % x['seconds']
            (RUN / 'scenes' / ('%d.md' % x['scene'])).write_text(x.pop('text').strip() + (('\n\nEvery word this sequence shows is in %s.' % words_in(cfg)) if words_in(cfg) else '') + f['PART'] % (
                x['scene'], len(scenes), '', 'It is a sequence put into a film that exists: it plays after part %d of the cut in `CLIPS.md` of that '
                'film, between "%s" and "%s". %s' % (x['after'], self.around(old, x['after'])[0], self.around(old, x['after'])[1], length)))
        for k, s in enumerate(plan['scenes'], 1):   # a sequence made again: the director's new text is the text of its scene
            x = s.get('again')
            if not x:
                continue
            was = RUN / 'scenes' / ('%d.md' % k)
            if was.is_file() and not (RUN / 'scenes' / ('%d.delivered.md' % k)).exists():
                shutil.copyfile(was, RUN / 'scenes' / ('%d.delivered.md' % k))
            length = ('It is %d bars of the film\'s music long (%d frames), and its first frame is on a bar line: counted from there a beat is '
                      '%.1f frames and a bar %.1f frames.' % (x['bars'], x['frames'], bar / int(grid.get('beats_per_bar') or 4), bar)) \
                if bar and x.get('bars') else 'It is %d frames long (%.1f seconds).' % (x['frames'], x['seconds'])
            was.write_text(x.pop('text').strip() + (('\n\nEvery word this sequence shows is in %s.' % words_in(cfg)) if words_in(cfg) else '') + f['PART'] % (
                k, len(scenes), '', 'It is a sequence of a film that exists, made again: it plays where the delivered sequence "%s" played, after part %d of '
                'the cut in `CLIPS.md` of that film, between "%s" and "%s", and exactly as long. %s' % (
                    old['scenes'][k - 1]['title'], x['after'], self.around(old, x['after'])[0], self.around(old, x['parts'][-1])[1], length)))
        titles = [s['title'] for s in scenes]
        (SHARED / 'BIBLE.md').write_text(guide_text(guide.read_text(errors='replace'), brief, plan.get('keep')))
        wj(self.dir / 'plan.json', plan)
        self._plan = plan
        to = old.get('music_to')
        if grid and bar and isinstance(to, (int, float)) and not isinstance(to, bool) and grow:
            to = min(float(grid['seconds']), float(to) + grow * bar / 24.0)
        n_notes = sum(len(s['notes']) for s in plan['scenes'])
        self.log('revision plan: %d notes in %d scenes, %d scenes as delivered, %d sequences, %d trims' % (
            n_notes, sum(1 for s in plan['scenes'] if not s['kept']), sum(1 for s in plan['scenes'] if s['kept']), len(plan['inserts']), len(plan['trims'])))
        res.update(title=old['title'], titles=titles, scenes=scenes, sources=f['source_order'](len(scenes)), music_to=to, note={}, shared_ok=True,
                   bible_lines=len((SHARED / 'BIBLE.md').read_text(errors='replace').split('\n')),
                   revision=dict(notes=n_notes, adopted=[s['letter'] for s in plan['scenes'] if not s['kept'] and not s.get('again')],
                                 kept=[s['letter'] for s in plan['scenes'] if s['kept']], sequences=len(plan['inserts']), trims=len(plan['trims']),
                                 read=bool(review)))
        if any(s.get('again') for s in plan['scenes']):      # sequences of the delivered film that are made again
            res['revision']['again'] = [s['letter'] for s in plan['scenes'] if s.get('again')]
        if plan.get('words_style'):                  # the scheme of the words the revision shows, as the director wrote it: every scene's config gets it
            res['words_style'] = plan['words_style']
            self.log('revision: the scheme of the words this film shows:', plan['words_style'][:300])
        if any(n.get('fallbacks') for s in plan['scenes'] for n in s['notes'].values()):
            res['revision']['fallbacks'] = sum(len(n.get('fallbacks') or []) for s in plan['scenes'] for n in s['notes'].values())
        return res

    # ---- 2-scenes

    def kept_names(self):
        """The scene runs of delivered scenes the revision leaves as they are (no note, no trigger)."""
        if not self.on:
            return set()
        plan = self.plan() or {}
        return {self.cfg['scene_runs'][k] for k, s in enumerate(plan.get('scenes') or []) if s.get('kept') and k < len(self.cfg['scene_runs'])}

    def kept(self, name):
        return self.on and name in self.kept_names()

    def scene_cfg(self, i, name, show=None):
        """stage_scenes, when it writes the config of scene run i (from 1): {} for a film that is not a revision.
        A delivered scene gets `adopt` (its delivered run); its notes are written into the run before it is
        registered; a scene that is kept as delivered gets its frames now. A sequence is a scene like any other."""
        if not self.on:
            return {}
        old, plan = self.old(), self.plan()
        if i > len(old['scenes']):
            return {}
        s, p = old['scenes'][i - 1], plan['scenes'][i - 1]
        run = self.ns['POOL'] / name
        if p.get('again'):
            return {}                                # a sequence made again: made from its new text like an inserted one, nothing is taken over
        if p.get('kept'):
            seed_kept(s, run, copies=int(self.cfg.get('revise_copies', 6)), log=self.log)
        else:
            (run / 'notes').mkdir(parents=True, exist_ok=True)
            for stale in (run / 'notes').glob('*.md'):                # a note of an earlier plan would start a revision nobody asks for now
                if stale.stem not in p['notes']:
                    os.replace(stale, stale.with_name(stale.name + '.aside'))
            for sid, n in p['notes'].items():
                (run / 'notes' / (sid + '.md')).write_text(note_text(n, plan.get('keep'), words_in(self.cfg)))
        out = dict({} if p.get('kept') else self.carried(s, run), adopt=s['run'] if p.get('kept') else s.get('source') or s['run'])
        if not p.get('kept') and 'res' not in (self.cfg.get('scene_cfg') or {}):
            out['res'] = [int(x) for x in s['resolution']]      # a revised shot is rendered at the size its scene was delivered in (the scene level refuses another)
        if not p.get('kept'):
            if self.cfg.get('revise_rounds') is not None and 'revise_rounds' not in (self.cfg.get('scene_cfg') or {}):
                out['revise_rounds'] = rounds(self.cfg)         # the film's setting, for every scene it continues (a fallback of a note is a further round)
            if self.cfg.get('revise_length_max') is not None and 'revise_length_max' not in (self.cfg.get('scene_cfg') or {}):
                out['revise_length_max'] = self.cfg.get('revise_length_max')      # how much longer a note may make its shot: the scene asks the same rule
            import lib
            beats = self.shot_beats(s['letter']) if lib.words_cfg(self.cfg, show).get('words_style') else {}
            if beats:
                out['words_beats'] = beats           # for the sessions that time words by the film's scheme: the beats, in frames of each shot
        if (self.cfg.get('scene_cfg') or {}).get('film_look'):
            # the delivered frames carry their look already: a look after the farm would be laid on them a second time
            out['film_look'] = None
            self.log('scene', name, 'continues a delivered scene: the look after the farm (film_look) is off for it')
        return out

    def shot_beats(self, letter):
        """Where the beats of the film's grid fall in the shots of a delivered scene, as each shot plays in the
        delivered cut: {shot id: {"beats": [frames of the shot], "bars": [those on which a bar begins]}}, {} for a
        film without a grid. A revised shot keeps its place in the cut, and what a revision puts in or takes out
        is whole bars: the beats stay on these frames, within a frame."""
        grid, old = self.grid(), self.old()
        if not grid or not grid.get('beats'):
            return {}
        at = {key: [float(b) * 24 for b in grid.get(key) or []] for key in ('beats', 'bars')}
        cuts, got = starts(old['parts']), {}
        for k, part in enumerate(old['parts']):
            scene, _, sid = part['clip'].partition('.')
            if scene != letter:
                continue
            row = got.setdefault(sid, dict(beats=set(), bars=set()))
            for key in ('beats', 'bars'):
                for b in at[key]:
                    x = part['from'] + int(round(b - cuts[k]))       # the frame of the shot that plays when the beat falls
                    if part['from'] <= x <= part['to']:
                        row[key].add(x)
        return {sid: dict(beats=sorted(v['beats']), bars=sorted(v['bars'] & v['beats'])) for sid, v in got.items() if v['beats']}

    def carried(self, scene, run):
        """The settings the delivered scene was made with, for the run that continues it: a revised shot is made
        and judged under the settings of its scene (its render budget, its clocks, its cards), not under the
        defaults of this install. Only keys this install reads; never what the revision's own `scene_cfg` or the
        run's config sets, never the keys of NOT_CARRIED and of the lanes, and never who worked in the old run
        (adopt.CREW): that is the present order's to say, and what it leaves unsaid is this install's default."""
        try:
            import adopt
            if self._known is None:
                import configref
                self._known = configref.known()
            old = rj(Path(scene.get('source') or scene['run']) / 'config.json', {}) or {}
            mine = set(self.cfg.get('scene_cfg') or {}) | set(rj(run / 'config.json', {}) or {})
            out = {k: v for k, v in old.items() if k in self._known and k not in mine and k not in NOT_CARRIED + adopt.CREW and not k.startswith(LANE_KEYS)}
            if out:
                self.log('scene', run.name, 'continues its scene with the settings it was made with:', sorted(out))
            left = {k: old[k] for k in adopt.CREW if k in old and k not in mine}
            if left:
                self.log('scene', run.name, ': who works in it is said by this film, not by the run it continues; not taken over:', left)
            return out
        except Exception as e:                      # the settings of the revision alone are a valid config
            self.log('scene', run.name, ': the settings of the delivered scene were not read:', repr(e)[:200])
            return {}

    def kept_state(self, names):
        """stage_scenes: the state of the delivered scenes that are used as they are. They are never registered. A
        copy that was lost or never finished (the driver was killed while it copied) is made whole first."""
        out = {}
        for n in names if self.on else ():
            if self.kept(n):
                if not (self.ns['POOL'] / n / KEPT).is_file():
                    seed_kept(self.old()['scenes'][self.cfg['scene_runs'].index(n)], self.ns['POOL'] / n, copies=int(self.cfg.get('revise_copies', 6)), log=self.log)
                out[n] = 'done'
        return out

    def kept_rows(self, names):
        return {n: dict(state='done', ok=True, partial=False, lost_shots=[], minutes=0.0, failed=None, as_delivered=True)
                for n in names if self.kept(n)} if self.on else {}

    def check_kept(self, run, i, Blocked):
        """film.check_sources for a scene that is used as delivered: no scheduler made its records, so it is checked
        against the record of its copy (the full digest of every frame is checked where the frames are read)."""
        f = self.ns
        rec = rj(run / KEPT)
        plan = rj(run / 'farm' / 'plan.json')
        try:
            f['lib'].release.verify(run)
            good = (isinstance(rec, dict) and rec.get('as_delivered') and isinstance(plan, dict) and plan.get('groups')
                    and rj(run / 'config.json', {}).get('scene') == str(f['RUN'] / 'scenes' / ('%d.md' % i))
                    and sum(g['frames'] for g in plan['groups']) == rec.get('frames') and (run / 'farm' / 'closed').is_file()
                    and not any((run / p).exists() for p in ('failed.flag', 'blocked.json', 'hold.flag', 'held.flag')))
            if good:                                 # the receipts are those of the copy (the pictures themselves are read where the frames are used)
                got = [(p.stem, (rj(p, {}) or {}).get('sha256')) for p in (run / 'farm' / 'out').glob('*.json') if p.stem.isdigit()]
                extra = 2 * sum(g.get('handle', 0) for g in plan['groups'])
                good = len(got) == rec['frames'] + extra and frames_print(got) == rec.get('frames_sha256')
        except Exception as e:
            raise Blocked('%s is kept as delivered, but its copy cannot be checked: %s' % (run.name, repr(e)[:200]))
        if not good:
            raise Blocked('%s is kept as delivered, but its copy is not what was copied' % run.name)

    def optional(self, show=None):
        """film.check_cut: scene runs the cut may leave out. A sequence the cut found no room for (the record of
        the edit says why), and a delivered scene the delivered cut did not use."""
        if not self.on:
            return set()
        names = self.cfg['scene_runs']
        old, out = self.old(), set()
        used = {p['clip'].split('.')[0] for p in old['parts']}
        out |= {names[k] for k, s in enumerate(old['scenes']) if s['letter'] not in used and k < len(names)}
        ed = rj(self.ns['RUN'] / 'stage' / '3-edit.json', {}) or {}
        gone = {x.get('name') for x in (ed.get('revision') or {}).get('left_out') or []}
        out |= {names[x['scene'] - 1] for x in (self.plan() or {}).get('inserts') or [] if x.get('file') in gone and x['scene'] <= len(names)}
        out |= {names[k] for k, s in enumerate((self.plan() or {}).get('scenes') or []) if (s.get('again') or {}).get('file') in gone and k < len(names)}
        return out

    # ---- 3-edit

    def edit(self, show, sc):
        f, cfg = self.ns, self.cfg
        clips = f['clips_of'](show, sc)
        if not clips:
            return dict(ok=False, why='no scene was finished')
        old, plan = self.old(), self.plan()
        grid, tline = self.grid(), f['film_timeline']()
        limit = f['music_frames'](show)
        when, beat = f['pinned'](grid), f['beat_len'](grid)
        inserts = []
        for x in plan['inserts']:
            name = cfg['scene_runs'][x['scene'] - 1]
            mine = [c['id'] for c in clips if c['scene'] == name]
            inserts.append(dict(name=x['file'], after=x['after'], clips=mine, bars=x.get('bars'), frames=None if x.get('bars') else int(round(x['seconds'] * 24))))
        for k, s in enumerate(plan['scenes']):       # a sequence made again: its clips in the place of the delivered parts, as many frames
            x = s.get('again')
            if x:
                inserts.append(dict(name=x['file'], after=x['after'], clips=[c['id'] for c in clips if c['scene'] == cfg['scene_runs'][k]], bars=None,
                                    frames=x['frames'], parts=x['parts']))

        def valid(edl):
            # the film's own check of a cut (footage, the end of the music, the timeline with its pins). It may end the
            # cut where the music ends; anything else it would change makes the cut one that was not meant.
            got, why = f['check_edl'](dict(clips=edl), clips, limit, tline, when, beat)
            if got is None:
                return None, why
            n = len(got)
            same = n and [(e['clip'], e['from'], e['to']) for e in got[:n - 1]] == [(e['clip'], e['from'], e['to']) for e in edl[:n - 1]] \
                and (got[-1]['clip'], got[-1]['from']) == (edl[n - 1]['clip'], edl[n - 1]['from']) and got[-1]['to'] <= edl[n - 1]['to']
            return (got, None) if same else (None, 'it would not play as laid: %s' % str(why)[:300])
        again = {s['letter'] for s in old['scenes'] if plan['scenes'][old['scenes'].index(s)].get('again')}
        was = {c['id']: c['frames'] for c in old_clips(old) if c['letter'] not in again}      # (a sequence made again is a new sequence under an old name)
        grow = max(0, int(cfg.get('revise_grow', 0) or 0)) * (1 if bar_frames(grid) else 24)      # bars; seconds in a film without a beat grid, and there the cut counts frames
        edl, rep = revised_cut(old['parts'], clips, inserts, plan['trims'], grid, grow, valid, was=was)
        if lost_text(rep) and f['required']():       # (a film that may be partial was told that parts of it can be missing)
            raise f['ScenesBlocked'](lost_text(rep))
        if cfg.get('timeline_runs'):
            for why in f['editsafe'].cut_runs(edl, clips, cfg, f['SHARED']):
                raise f['ScenesBlocked'](why)
        ed = f['RUN'] / 'edit'
        ed.mkdir(exist_ok=True)
        wj(ed / 'edit.json', dict(clips=edl, note='the delivered cut, with what the revision put in and took off', revision=rep))
        self.log('revision cut: %d parts, %d frames (delivered: %d); sequences in %s, left out %s; trims %s%s' % (
            len(edl), rep['frames'], rep['delivered_frames'], [x['name'] for x in rep['inserts']], [x['name'] for x in rep['left_out']],
            [(x['part'], x['frames'], x['by']) for x in rep['trims']],
            '; shots of another length %s' % [(x['clip'], x['was'], x['now'], x['plays']) for x in rep['lengths']] if rep.get('lengths') else ''))
        res = dict(ok=True, clips=len(clips), sheets_failed=0, tries=[], slate=f['slate'](show, clips), edl=edl,
                   note='the delivered cut; revised shots play where their delivered versions played', revision=rep)
        if cfg.get('timeline_runs'):
            res.update(f['editsafe'].edit_record(edl, clips, cfg, f['SHARED']))
        if tline:                                    # where each moment plays in this cut
            res['timeline'] = f['timelib'].check(tline, edl, clips, when, None, beat)
            hard = lambda t: [x for x in t['problems'] if '(a hard pin)' in x]
            had = hard(f['timelib'].check(tline, old['parts'], old_clips(old), when, None, beat))
            new = [x for x in hard(res['timeline']) if x not in had]
            if new and f['required']():
                # A hard pin that the delivered cut kept and this cut breaks: no editor could hand in such a cut
                # (film.check_edl), and the revision does not lay it. What the delivered cut itself did not keep is
                # still what the film has.
                raise f['ScenesBlocked']('the cut of the revision breaks the timeline of the film where the delivered cut kept it: %s. What differs from the '
                                         'delivered cut: %s' % (' | '.join(new)[:600], '; '.join(rep['notes'] + [
                                             '%s is %d frames long now (delivered: %d)' % (x['clip'], x['now'], x['was']) for x in rep.get('lengths') or []])[:600]
                                             or 'see the record of the revision'))
        return res

    # ---- 4-revision

    def changed(self, clips, different=None):
        """Which delivered shots are not the delivered pictures any more: {clip id: True/False}, by the digest of
        the first, middle and last frame. With change, also find the differing frames for the film checks."""
        by = {c['id']: c for c in clips}
        out, kept = {}, self.kept_names()
        again = {s['letter'] for s in (self.plan() or {}).get('scenes') or [] if s.get('again')}
        for c in old_clips(self.old()):
            new = by.get(c['id'])
            if new is None or (different is None and c['letter'] in again):
                continue
            if new['scene'] in kept:                 # copied, and checked against its receipts where its frames are read
                out[c['id']] = False
                continue
            resized = int(new['frames']) != int(c['frames'])
            if different is not None:
                import change_recut
                frames = change_recut.differing(self.ns, c, new, self.old().get('played') or self.old()['parts'])
                if frames:
                    different[c['id']] = frames
                if c['letter'] not in again:        # the film check sees remakes too, the change list names those separately
                    out[c['id']] = resized or bool(frames)
                continue
            if resized:                              # a shot of another length is not the delivered shot
                out[c['id']] = True
                continue
            diff = False
            for x in sorted({1, max(1, c['frames'] // 2), c['frames']}):
                a, b = old_frame(c, x), self.ns['frame_of'](new, x)
                rec = rj(Path(b).with_suffix('.json'), {}) or {}
                try:
                    diff = diff or (rec.get('sha256') or sha(b)) != sha(a)
                except OSError:
                    diff = True
            out[c['id']] = diff
        return out

    def deliver(self, show, sc, cut):
        """The change list and the two advisory checks. Never raises: the film is delivered whatever happens here."""
        res = dict(ok=True, problems=[])
        try:
            self._deliver(show, sc, cut, res)
        except Exception as e:
            import traceback
            traceback.print_exc()
            res.update(ok=False)
            res['problems'].append(repr(e)[:400])
            self.log('revision: the change list is incomplete:', repr(e)[:300])
        return res

    def _deliver(self, show, sc, cut, res):
        f, cfg = self.ns, self.cfg
        RUN, POOL, FF = f['RUN'], f['POOL'], f['FF']
        old, plan = self.old(), self.plan()
        film = RUN / 'film'
        out = film / 'revision'
        out.mkdir(parents=True, exist_ok=True)
        clips = f['clips_of'](show, sc)
        by = {c['id']: c for c in clips}
        again = {s['letter']: s['again'] for s in plan['scenes'] if s.get('again')}
        was = {c['id']: c for c in old_clips(old) if c['id'].split('.')[0] not in again}      # (a sequence made again is a new sequence, not a shot that changed)
        different = {} if cfg.get('change', False) is True else None
        diff = self.changed(clips, different)
        notes = {'%s.%s' % (s['letter'], sid): n for s in plan['scenes'] for sid, n in s['notes'].items()}
        scene_rec = {}
        for k, s in enumerate(plan['scenes']):
            if not s.get('kept'):
                scene_rec[s['letter']] = rj(POOL / cfg['scene_runs'][k] / 'revise.json') or {}
        played = {p['clip'] for p in cut.get('parts') or []}
        shots = []

        def still(src, dst, c, strip=False, frame=None):
            w, h = c.get('resolution') or rj(POOL / c['scene'] / 'hand' / 'contracts.json', {}).get('resolution', [3840, 2160])
            if not strip:
                x = frame if frame is not None else max(1, c['frames'] // 2)
                return f['evidence'].derive([FF, '-y', '-loglevel', 'error', '-i', src(x), '-vf', 'scale=1280:-2', '-q:v', '3', str(dst)],
                                            f['evidence'].thumbnail(w, h, 1280))
            five = sorted({1, max(1, round(c['frames'] * .25)), max(1, round(c['frames'] * .5)), max(1, round(c['frames'] * .75)), c['frames']})
            cmd = [FF, '-y', '-loglevel', 'error']
            for x in five:
                cmd += ['-i', src(x)]
            cmd += ['-filter_complex', ''.join('[%d:v]scale=384:-2[s%d];' % (i, i) for i in range(len(five))) + ''.join('[s%d]' % i for i in range(len(five))) +
                    ('hstack=%d' % len(five) if len(five) > 1 else 'null'), '-q:v', '4', str(dst)]
            return f['evidence'].derive(cmd, (len(five) * 384, f['evidence'].thumbnail(w, h, 384)[1]))
        for cid, c in was.items():
            n = notes.get(cid)
            if not n and not diff.get(cid):
                continue
            rec = (scene_rec.get(c['letter']) or {}).get('shots') or {}
            mine = rec.get(c['sid']) if isinstance(rec, dict) else next((x for x in rec if isinstance(x, dict) and x.get('id') == c['sid']), None)
            new = by.get(cid) or {}
            lane = bool(new) and Path(new['dir']) != POOL / new['scene'] / 'farm' / 'out'      # its pictures are those a lane printed on
            row = dict(clip=cid, scene=c['title'], kind=(n or {}).get('kind') or ('words on the picture' if lane else 'pictures'),
                       note=(n or {}).get('note'), revised=bool(diff.get(cid)), in_cut=cid in played, scene_record=mine, files={})
            asked = [x['frames'] for x in [n or {}] + ((n or {}).get('fallbacks') or []) if x.get('frames')]
            if asked or (new and int(new['frames']) != int(c['frames'])):      # the length of the shot: delivered, asked, and what it has now
                row['length'] = dict(delivered=int(c['frames']), asked=asked, now=int(new['frames']) if new else None)
            if (n or {}).get('fallbacks'):
                row['fallbacks'] = [x['note'] for x in n['fallbacks']]
            if diff.get(cid) and cid in by:
                new = by[cid]
                if different and cid in different:
                    row['still_frame'] = sorted(different[cid])[len(different[cid]) // 2]
                for tag, src, cc in (('before', lambda x, c=c: old_frame(c, x), c), ('after', lambda x, new=new: f['frame_of'](new, x), dict(new, resolution=c['resolution']))):
                    for kind, strip in (('still', False), ('strip', True)):
                        dst = out / ('%s_%s_%s.jpg' % (cid, tag, kind))
                        if still(src, dst, cc, strip, row.get('still_frame')):
                            row['files']['%s_%s' % (tag, kind)] = str(dst.relative_to(film))
            shots.append(row)
        new_shots = []
        for x in plan['inserts']:
            name = cfg['scene_runs'][x['scene'] - 1]
            for c in [c for c in clips if c['scene'] == name]:
                row = dict(clip=c['id'], scene=x['title'], kind='sequence', says=x['says'], in_cut=c['id'] in played, files={})
                dst = out / ('%s_after_strip.jpg' % c['id'])
                if still(lambda n, c=c: f['frame_of'](c, n), dst, c, True):
                    row['files']['after_strip'] = str(dst.relative_to(film))
                new_shots.append(row)
        for k, s in enumerate(plan['scenes']):
            x = s.get('again')
            for c in [c for c in clips if x and c['scene'] == cfg['scene_runs'][k]]:
                row = dict(clip=c['id'], scene=x['title'], kind='sequence made again', says=x['says'], in_cut=c['id'] in played, files={},
                           replaces=['%s.%s' % (s['letter'], g['sid']) for g in old['scenes'][k]['groups']])
                dst = out / ('%s_after_strip.jpg' % c['id'])
                if still(lambda n, c=c: f['frame_of'](c, n), dst, c, True):
                    row['files']['after_strip'] = str(dst.relative_to(film))
                new_shots.append(row)
        ed = rj(RUN / 'stage' / '3-edit.json', {}) or {}
        res.update(shots=len(shots), revised=sum(1 for s in shots if s['revised']), noted_unchanged=[s['clip'] for s in shots if s['note'] and not s['revised']],
                   sequences=len(new_shots))
        checks = {}
        for name, fn in (('made_later', self.check_new), ('against_delivered', self.check_film)):
            try:
                # (the whole delivered film is compared, with the sequence that was made again as it was delivered)
                checks[name] = fn(shots, clips, was if name == 'made_later' else {c['id']: c for c in old_clips(old)}, cut, out, different)
            except Exception as e:                  # a judge that cannot be asked (no home left, a picture missing) is no reason to hold the film
                checks[name] = dict(asked=0, why=repr(e)[:300])
                if different is not None:
                    checks[name]['state'] = 'not observed'
                self.log('revision: check', name, 'not made:', repr(e)[:300])
        res['checks'] = {k: {a: b for a, b in v.items() if a != 'rows'} for k, v in checks.items()}
        cost = self.cost(notes)
        review = None                                # advisory: what a cold reader made of the plan of the revised film, when one read it
        try:
            got = f['animatic'].decide(RUN / 'plan', 'revision', None, self.log) if f['animatic'].mode(cfg) != 'off' else None
            review = str(got.relative_to(RUN)) if got and got.is_file() else None
        except Exception as e:
            self.log('revision: no plan review to name:', repr(e)[:200])
        untouched = {name: sha(Path(old['run']) / 'film' / name) == d for name, d in (old.get('masters') or {}).items()
                     if (Path(old['run']) / 'film' / name).is_file()}
        res['delivered_untouched'] = all(untouched.values()) if untouched else None
        if untouched and not all(untouched.values()):
            res['problems'].append('a master of the delivered film is not the file that was read at the start: %s' % sorted(k for k, v in untouched.items() if not v))
        rec = dict(adopted=old['run'], made=time.strftime('%Y-%m-%d %H:%M:%S'), brief=(self.dir / 'BRIEF.md').read_text(errors='replace'),
                   keep=plan.get('keep'), director_note=plan.get('note'), words_style=show.get('words_style') or f['lib'].words_style(cfg),
                   shots=shots, sequences=new_shots, cut=ed.get('revision'),
                   plan_notes=[x for t in ((rj(RUN / 'stage' / '1-show.json', {}) or {}).get('tries') or [])[-1:] for x in t.get('notes') or []],
                   frames=dict(delivered=old['frames'], now=cut.get('frames')), checks=checks, cost=cost, plan_review=review,
                   delivered_untouched=untouched,
                   delivered_masters={k: str(Path(old['run']) / 'film' / k) for k in old.get('masters') or {}},
                   masters={k: v.get('sha256') for k, v in (cut.get('files') or {}).items()})
        wj(film / 'revision.json', rec)
        (film / 'REVISION.md').write_text(readable(rec))
        self.log('revision: %d shots revised, %d noted and unchanged, %d sequences; change list in %s' % (
            res['revised'], len(res['noted_unchanged']), len(new_shots), film / 'REVISION.md'))

    def judges(self):
        n = max(0, int(self.cfg.get('revise_judges', 3)))
        return (['codex', 'codex', 'claude'] if self.cfg.get('fable') else ['codex', 'codex', 'codex'])[:n]

    def check_new(self, shots, clips, was, cut, out, different=None):
        """Blind: one frame each of three parts of the new cut that play one after the other, whole and as a
        piece at full size. In half of the questions the middle shot was revised and its neighbours were not; in
        the other half none of the three was touched. Can a viewer tell which one was made later? A revision
        that sits in its film is named no more often than a shot is named where nothing was revised."""
        f, cfg = self.ns, self.cfg
        by = {c['id']: c for c in clips}
        revised = {s['clip'] for s in shots if s['revised']}
        parts = [p for p in cut.get('parts') or [] if p['clip'] in by]
        new, plain, samples = [], [], {}
        for i in range(1, len(parts) - 1):
            trio = parts[i - 1:i + 2]
            ids = [p['clip'] for p in trio]
            if len(set(ids)) < 3 or any(x not in was for x in ids):
                continue
            if ids[1] in revised and ids[0] not in revised and ids[2] not in revised and not any(t[1]['clip'] == ids[1] for t in new):
                if different is not None:
                    p = trio[1]
                    frames = sorted(x for x in different.get(ids[1], ()) if p['from'] <= x <= p['to'])
                    if not frames:
                        continue
                    samples[ids[1]] = frames[len(frames) // 2]
                new.append(trio)
            elif not revised & set(ids):
                plain.append(trio)
        most = max(0, int(cfg.get('revise_checks', 8)))

        def spread(rows, n):
            return rows if len(rows) <= n else [rows[int(round(j * (len(rows) - 1) / max(1, n - 1)))] for j in range(n)] if n > 1 else rows[:n]
        new = spread(new, most)
        if different is not None:
            import change_recut
            def distinct(cid):
                return change_recut.distinct(f, old_frame(was[cid], samples[cid]), f['frame_of'](by[cid], samples[cid]))
            new = [t for t in new if distinct(t[1]['clip'])]
        plain = spread(plain, min(most, len(new)))
        prompt = (f['JUDGE'] / 'MADELATER.md').read_text()
        ask, rows = [], []
        for n, (kind, trio) in enumerate([('revised', t) for t in new] + [('untouched', t) for t in plain]):
            order = [(n + j) % 3 for j in range(3)]  # the middle shot stands in each of the three places in turn
            frames = [samples.get(p['clip'], (p['from'] + p['to']) // 2) for p in trio]
            pics = []
            for place, j in enumerate(order):
                p = trio[j]
                c = by[p['clip']]
                w, h = f['read_json'](f['POOL'] / c['scene'] / 'hand' / 'contracts.json').get('resolution', [3840, 2160])
                src, tag = f['frame_of'](c, frames[j]), 'ABC'[place]
                side = min(640, w, h)
                whole, piece = out / ('later%d_%s.png' % (n, tag)), out / ('later%d_%s_detail.png' % (n, tag))
                if f['evidence'].derive([f['FF'], '-y', '-loglevel', 'error', '-i', src, '-vf', 'scale=1280:-2:flags=lanczos', str(whole)],
                                        f['evidence'].thumbnail(w, h, 1280)) and \
                   f['evidence'].derive([f['FF'], '-y', '-loglevel', 'error', '-i', src, '-vf', 'crop=%d:%d' % (side, side), str(piece)], (side, side)):
                    pics += [(whole, tag + '.png'), (piece, tag + '_detail.png')]
            if len(pics) < 6:
                continue
            pics.sort(key=lambda x: ('detail' in x[1], x[1]))
            truth = 'ABC'[order.index(1)] if kind == 'revised' else None
            for j, model in enumerate(self.judges()):
                nm = 'later_%d_%d' % (n, j)
                f['judge'](nm, prompt, pics, 'madelater_schema.json', minutes=cfg['judge_min'], model=model)
                ask.append((nm, prompt, pics, 'madelater_schema.json', model))
                rows.append(dict(name=nm, kind=kind, clips=[trio[j]['clip'] for j in order], model=model, revised=truth))
                if different is not None:
                    rows[-1]['frames'] = [frames[j] for j in order]
        got = f['judged'](ask, minutes=cfg['judge_min']) if ask else {}
        for r in rows:
            r['answer'] = got.get(r['name'])
        said = [r for r in rows if r['answer']]
        a, b = [r for r in said if r['kind'] == 'revised'], [r for r in said if r['kind'] == 'untouched']
        res = dict(asked=len(rows), answered=len(said), shots=len(new), untouched_trios=len(plain),
                   revised=dict(answers=len(a), named_the_revised=sum(1 for r in a if r['answer']['made_later'] == r['revised']),
                                named_another=sum(1 for r in a if r['answer']['made_later'] not in (r['revised'], 'cannot tell')),
                                cannot_tell=sum(1 for r in a if r['answer']['made_later'] == 'cannot tell')),
                   untouched=dict(answers=len(b), named_one=sum(1 for r in b if r['answer']['made_later'] != 'cannot tell'),
                                  cannot_tell=sum(1 for r in b if r['answer']['made_later'] == 'cannot tell')),
                   disagree={k: sum(1 for r in a if r['answer'][k + '_agrees'] == 'no') for k in ('colour', 'grain', 'blur')},
                   disagree_untouched={k: sum(1 for r in b if r['answer'][k + '_agrees'] == 'no') for k in ('colour', 'grain', 'blur')}, rows=rows)
        if not rows:
            res['why'] = 'no revised shot of the cut stands between two shots that were not touched'
            if different is not None:
                res['why'] = 'no distinct revised frame between untouched shots was shown'
        seen = {r['clips']['ABC'.index(r['revised'])] for r in said if r['kind'] == 'revised'}       # the revised shots a judge answered about
        res['coverage'] = looked.seen(len(seen), len({p['clip'] for p in parts if p['clip'] in revised}))
        return res

    def guide(self):
        """The guide as the judges of the film read it: whole. Its beginning alone would be the client's words without
        the look the film is held to, or, in a long brief, half of the client's words."""
        return '"' + (self.ns['SHARED'] / 'BIBLE.md').read_text(errors='replace').strip() + '"'

    def check_film(self, shots, clips, was, cut, out, different=None):
        """Blind: the delivered film and the new cut as two contact sheets of sixteen moments each, the sides
        swapped from judge to judge. Which is the better film? The existing pair path: sheets that are the same
        picture are not sent, and a share of the seats gets a control twin."""
        f, cfg = self.ns, self.cfg
        old = self.old()
        by = {c['id']: c for c in clips}

        def at(parts, table, frame_fn, k):           # the picture that plays at film frame k (from 0) of a cut
            n = 0
            for p in parts:
                m = p['to'] - p['from'] + 1
                if k < n + m:
                    return frame_fn(table[p['clip']], p['from'] + k - n), table[p['clip']]
                n += m
            p = parts[-1]
            return frame_fn(table[p['clip']], p['to']), table[p['clip']]
        new_parts = [p for p in cut.get('parts') or [] if p['clip'] in by]
        old_parts = [p for p in old.get('played') or old['parts'] if p['clip'] in was]
        report = dict(answered=0, state='not observed') if different is not None else {}
        if not new_parts or not old_parts:
            return dict(asked=0, why='no cut to compare', **report)
        n = 16
        sheets, shown, cases = {}, [], None          # shown: the clip of the new cut at each moment of its sheet; cases: with `change`, every change and its tiles

        def cover(rows=()):                          # the one record of what the comparison looked at (with `change` it names every change and its tiles)
            return film_cover(shots, new_parts, was, shown, rows, cases)

        def unseen(why):                             # a comparison that asks nobody; with `change` its record still says what was to be shown
            return dict(asked=0, why=why, **report, **(dict(coverage=cover()) if cases is not None else {}))
        if different is not None:
            import change_recut
            report.update(change_recut.sample(old_parts, new_parts, different, n))
            cases = report.pop('coverage')
            if not any(c['tiles'] for c in cases):
                return unseen('no changed frame in the played cuts')
        for tag, parts, table, fn in (('delivered', old_parts, was, old_frame), ('revised', new_parts, by, f['frame_of'])):
            total = sum(p['to'] - p['from'] + 1 for p in parts)
            cmd, c0 = [f['FF'], '-y', '-loglevel', 'error'], None
            for j in range(n):
                k = report['samples'][j][tag]['at'] - 1 if different is not None else int((j + .5) * total / n)
                src, c = at(parts, table, fn, k)
                c0 = c0 or c
                cmd += ['-i', src]
                shown += [c['id']] if tag == 'revised' else []
            w, h = c0.get('resolution') or f['read_json'](f['POOL'] / c0['scene'] / 'hand' / 'contracts.json').get('resolution', [3840, 2160])
            tw, th = f['evidence'].thumbnail(w, h, 400)
            dst = out / ('film_%s.png' % tag)
            cmd += ['-filter_complex', ''.join('[%d:v]scale=%d:%d[s%d];' % (i, tw, th, i) for i in range(n)) + ''.join('[s%d]' % i for i in range(n)) +
                    'xstack=inputs=16:layout=' + '|'.join('%d_%d' % ((i % 4) * tw, (i // 4) * th) for i in range(n)), str(dst)]
            if not f['evidence'].derive(cmd, (4 * tw, 4 * th)):
                return unseen('the contact sheet of the %s film could not be made' % tag)
            sheets[tag] = dst
        if different is not None and not change_recut.visible(f, cases, sheets, tw, th):
            return unseen('no distinct change verified on the sheets')
        prompt = f['fill']((f['JUDGE'] / 'RECUT.md').read_text(), BIBLE_LINE=self.guide())
        if different is not None:
            prompt = prompt.replace('taken at the same sixteen moments of the film', 'sampled around edits and across the cut', 1)
        ask, rows = [], []
        for j, model in enumerate(self.judges()):
            left = 'revised' if j % 2 == 0 else 'delivered'
            right = 'delivered' if left == 'revised' else 'revised'
            pics = [(sheets[left], 'LEFT.png'), (sheets[right], 'RIGHT.png')]
            nm = 'recut_%d' % j
            f['judge'](nm, prompt, pics, 'recut_schema.json', minutes=cfg['judge_min'], model=model)
            ask.append((nm, prompt, pics, 'recut_schema.json', model))
            rows.append(dict(name=nm, model=model, left=left))
        got = f['judged'](ask, minutes=cfg['judge_min']) if ask else {}
        votes = {q: dict(revised=0, delivered=0, tie=0) for q in ('better_film', 'clearer', 'holds_together')}
        for r in rows:
            a = r['answer'] = got.get(r['name'])
            if different is not None and (a or {}).get('identical'):
                r['synthetic'], r['answer'] = a, None
                continue
            for q in votes:
                side = (a or {}).get(q)
                if a and not a.get('identical'):     # a seat nobody was asked (the same picture twice) saw no difference and no film: no tie
                    votes[q]['tie' if side not in ('L', 'R') else r['left'] if side == 'L' else ('delivered' if r['left'] == 'revised' else 'revised')] += 1
        result = dict(asked=len(rows), answered=sum(1 for r in rows if r['answer']), votes=votes, rows=rows,
                      sheets={k: str(v.relative_to(out.parent)) for k, v in sheets.items()})
        if different is not None:
            result.update(samples=report['samples'], synthetic=sum('synthetic' in r for r in rows))
            result['asked'] -= result['synthetic']
            result['state'] = 'judged' if result['answered'] else 'not observed'
            if not result['asked']:
                result['why'] = 'automatic ties only' if result['synthetic'] else 'no judge seats'
            if not result['answered']:
                for c in cases:
                    if c['shown']:
                        c.update(state='not observed', shown=[], why=result.get('why', 'no answer'))
        result['coverage'] = cover(rows)
        return result

    def cost(self, notes):
        """What the revision used, by kind of change, from the usage reader: the sessions of an adopted scene
        whose name carries a shot's id are that shot's; the rest of a scene and the film's own sessions are
        listed apart. The reader opens every session's record: for a large revision that takes minutes."""
        f, cfg = self.ns, self.cfg
        try:
            import usage
            plan = self.plan()
            runs = [(None, f['RUN'])] + [('+' if s.get('again') else s['letter'], f['POOL'] / cfg['scene_runs'][k]) for k, s in enumerate(plan['scenes']) if not s.get('kept')]
            runs += [('+', f['POOL'] / cfg['scene_runs'][x['scene'] - 1]) for x in plan['inserts']]
            jobs = [(letter, j) for letter, run in runs if (run / 's').is_dir() for j in usage.jobs_of(run)]
            if len(jobs) > int(cfg.get('revise_cost_sessions', 3000)):
                return dict(read=False, why='%d session folders: run usage.py --film %s in a job' % (len(jobs), f['RUN']))
            kinds = {}
            # a session or a task of a continued scene is a shot's when its name carries that shot's id (S2rva, lock_S2dl, rja_S2_f1_0)
            ids = {s['letter']: re.compile(r'(?<![A-Za-z0-9])(%s)(?![0-9])' % '|'.join(re.escape(g['sid']) for g in sorted(s['groups'], key=lambda g: -len(g['sid']))))
                   for s in self.old()['scenes'] if s['groups']}

            def put(kind, row):
                k = kinds.setdefault(kind, dict(sessions=0, codex_input=0, codex_cached=0, codex_output=0, fable_usd=0.0))
                k['sessions'] += 1
                for b in row['buckets'].values():
                    k['codex_input'] += b['codex'][0]
                    k['codex_cached'] += b['codex'][1]
                    k['codex_output'] += b['codex'][3]
                    k['fable_usd'] += b['cost']
            for letter, job in jobs:
                row = usage.scan(job)
                if not row:
                    continue
                if letter is None:
                    put('film (director, checks)', row)
                elif letter == '+':
                    put('sequence', row)
                else:
                    m = ids[letter].search(row['name']) if letter in ids else None
                    n = notes.get('%s.%s' % (letter, m.group(1))) if m else None
                    put(n['kind'] if n else 'a shot without a note (lane work)' if m else 'scene (shared work)', row)
            for k in kinds.values():
                k['fable_usd'] = round(k['fable_usd'], 2)
            return dict(read=True, by_kind=kinds)
        except Exception as e:
            return dict(read=False, why=repr(e)[:300])


def kept_part(r):
    """Which part of its note file a shot's kept revision was made from, as far as the scene's record says:
    (part, tried) with part 1 for the note itself, 2 for its first fallback ..., None when no part was kept;
    tried is how many parts were worked. (None, 0) when the record says nothing about parts.
    Read, in this order: `kept_part` or `kept_round` (the number of the part that was kept; null or 0: none);
    a number under `round`; `rounds`, a list with one entry per part worked (as the scene level writes it: `round`,
    `part`, `candidates` and, once settled, `kept`: the name of the kept version, or null); else the `round` of
    each candidate, the kept one marked by `result` "kept" or `kept` true."""
    num = lambda v: int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    worked = r.get('rounds') if isinstance(r.get('rounds'), list) else None
    cands = [c for c in r.get('candidates') or [] if isinstance(c, dict) and num(c.get('round')) is not None]
    tried = len(worked) if worked else max([num(c.get('round')) for c in cands] or [0])
    for key in ('kept_part', 'kept_round'):
        if key in r and (r[key] is None or num(r[key]) is not None):
            return (num(r[key]) or None), max(tried, num(r[key]) or 0)
    if num(r.get('round')) is not None:
        return (num(r['round']) or None), max(tried, num(r['round']))
    if worked:
        hit = [num(x.get('round')) or k for k, x in enumerate(worked, 1) if isinstance(x, dict) and x.get('kept')]
        return (hit[0] if hit else None), max([tried] + hit)
    hit = [num(c.get('round')) for c in cands if c.get('kept') is True or c.get('result') == 'kept']
    return (hit[0] if hit else None), tried


def scene_lines(clip, r):
    """What the scene of a shot recorded about its revision, for REVISION.md: its state, which part of its note
    was kept (the note itself or one of its fallbacks) when the scene says so, its candidates with their votes,
    what became of a request for people by motion capture, and how its note was read."""
    L = ['- `%s`: %s%s' % (clip, r.get('state') or 'no state', (': ' + str(r['why'])) if r.get('why') else '')]
    part, tried = kept_part(r)
    if tried > 1 or (part or 0) > 1:
        way = lambda k: 'the note itself' if k == 1 else 'fallback %d of the note' % (k - 1)
        L.append('  - %d parts of the note were worked, one after the other: %s' % (tried, ('kept is what %s asked for' % way(part)) if part else
                                                                                   'none was kept, the delivered shot stands'))
    left = r.get('fallbacks') if isinstance(r.get('fallbacks'), dict) else {}
    if left.get('not_tried'):                       # the scene's own words on why a fallback part stayed unused
        L.append('  - of the %s fallback part(s) of the note %s tried; the rest was not: %s' % (left.get('parts', '?'), left.get('tried', '?'),
                                                                                             re.sub(r'\s+', ' ', str(left['not_tried']))[:200]))
    for c in r.get('candidates') or []:
        v = c.get('votes') if isinstance(c, dict) else None
        count = lambda k: '%s/%s/%s' % tuple((v.get(k) or {}).get(x, '-') for x in ('delivered', 'revision', 'tie'))
        k = c.get('round') if isinstance(c, dict) else None
        L.append('  - %s%s: %s%s' % (c.get('name'), (' (part %s)' % k) if isinstance(k, int) and not isinstance(k, bool) and tried > 1 else '', c.get('result') or 'no result',
                                     (' (does what the note asks %s, fits the film %s)' % (count('asked'), count('fits'))) if isinstance(v, dict) else ''))
    ppl = r.get('people') if isinstance(r.get('people'), dict) else {}
    if ppl:
        L.append('  - people by motion capture ("%s"): %s' % (re.sub(r'\s+', ' ', str(ppl.get('asked')))[:200],
                                                               ('refused: %s' % ppl.get('why')) if ppl.get('state') == 'refused' else 'the team was pointed to the people tool'))
    for x in r.get('read') or []:
        if not (ppl and str(x).startswith('the hint `people` is refused')):      # said in the line above
            L.append('  - how the note was read: %s' % re.sub(r'\s+', ' ', str(x))[:300])
    return L


def film_cover(shots, parts, was, shown, rows, cases=None):
    """What the comparison of the two cuts as contact sheets looked at (RevFilm.check_film). changed: of the shots
    of the new cut that are not what the delivered film played (revised, or new to the film), how many stand on the
    sheet at one of its moments at least; seats: of the seats, how many a judge answered about two pictures that
    differ (a seat whose two sheets are the same picture is asked nothing: lib.judged).
    cases (a film with `change`; change_recut.sample and .visible): every change between the two cuts, the tiles that
    were to show it and the tiles on which it was verified. They are part of the same record, and a changed shot then
    stands on the sheet only where a tile was verified to show a changed or added picture of it (a tile of frames that
    were taken out shows the new cut's next frame); a seat that was given an automatic tie there (`synthetic`) is a
    seat whose two sheets are the same picture."""
    revised = {s['clip'] for s in shots if s.get('revised')}
    changed = {p['clip'] for p in parts if p['clip'] in revised or p['clip'] not in was}
    same = sum(1 for r in rows if (r.get('answer') or r.get('synthetic') or {}).get('identical'))
    saw = sum(1 for r in rows if r.get('answer') and not r['answer'].get('identical'))
    on_sheet = set(shown) if cases is None else {c['clip'] for c in cases if c['state'] == 'visible' and c['kind'] != 'removed'}
    cov = dict(moments=len(shown), moments_on_changed=sum(1 for c in shown if c in changed), changed=looked.seen(len(changed & on_sheet), len(changed)),
               seats=looked.seen(saw, len(rows), 'the two sheets are the same picture' if same else None), same_picture=same)
    return cov if cases is None else dict(cov, cases=cases)


def film_cover_says(cov):
    """The sentence of the change list about it: a comparison that showed no changed shot is no vote on the change."""
    c, n = cov.get('changed') or {}, cov.get('moments')
    shows = 'The two contact sheets show %s of the %d changed shots of the new cut (on %d of their %s moments)' % (
        c.get('looked') or 'none', c.get('of', 0), cov.get('moments_on_changed', 0), n)
    if not looked.observed(cov.get('seats')):
        return shows + ' and are the same picture: no judge was asked, and this says nothing about the change, for it or against it.'
    return shows + ': the answers above say nothing about %s.' % ('the others' if c.get('looked') else 'the change')

def readable(rec):
    """REVISION.md: the change list for a person."""
    L = ['# What this revision changed', '', 'The delivered film: `%s`. It was only read; its files are as they were%s.' % (
        rec['adopted'], '' if all((rec.get('delivered_untouched') or {}).values()) else ' (NOT ALL: see revision.json)'), '',
         '## The brief', '', rec['brief'].strip(), '']
    if rec.get('keep'):
        L += ['## What was to stay as it is', '', rec['keep'].strip(), '']
    if rec.get('words_style'):
        L += ['## The scheme of the words the film shows', '', rec['words_style'].strip(), '']
    L += ['## Shots', '', '| shot | kind | pictures changed | in the cut | what was asked |', '|---|---|---|---|---|']
    for s in rec['shots']:
        L.append('| `%s` | %s | %s | %s | %s |' % (s['clip'], s['kind'], 'yes' if s['revised'] else 'no: the delivered version stands',
                                                   'yes' if s['in_cut'] else 'no', re.sub(r'\s+', ' ', s.get('note') or '(no note: a lane worked on it)').replace('|', '/')[:400] +
                                                   ''.join(' / if that is not kept, fallback %d: %s' % (j, re.sub(r'\s+', ' ', x).replace('|', '/')[:300])
                                                           for j, x in enumerate(s.get('fallbacks') or [], 1))))
    if not rec['shots']:
        L.append('| (none) | | | | |')
    L += ['', 'Before and after of every changed shot: `revision/<shot>_before_still.jpg`, `_after_still.jpg`, `_before_strip.jpg`, `_after_strip.jpg`.', '']
    said = [(s['clip'], s['scene_record']) for s in rec['shots'] if isinstance(s.get('scene_record'), dict) and (s['scene_record'].get('state') or s['scene_record'].get('candidates'))]
    if said:
        L += ['What the scene of each shot recorded (its votes compare each revision with the delivered version: delivered / revision / tie):', '']
        for clip, r in said:
            L += scene_lines(clip, r)
        L.append('')
    if rec['sequences']:
        L += ['## Sequences put in', '', '| shot | title | in the cut | what it says |', '|---|---|---|---|']
        L += ['| `%s` | %s | %s | %s |' % (s['clip'], s['scene'], 'yes' if s['in_cut'] else 'no', re.sub(r'\s+', ' ', s['says']).replace('|', '/')[:300]) for s in rec['sequences']]
        L.append('')
    if rec.get('plan_notes'):
        L += ['## How the plan was read', '', 'What the program that reads the director\'s plan dropped or changed, and why:', '']
        L += ['- ' + re.sub(r'\s+', ' ', str(x))[:400] for x in rec['plan_notes']] + ['']
    c = rec.get('cut') or {}
    L += ['## The cut', '', 'Delivered: %s frames. Now: %s frames.' % (rec['frames']['delivered'], rec['frames']['now']), '']
    cut_len = {x['clip']: x for x in c.get('lengths') or []}
    for s in rec['shots']:
        ln = s.get('length')
        if not ln:
            continue
        x = cut_len.get(s['clip'])
        asked = ', then '.join(str(a) for a in ln.get('asked') or []) or 'none'
        if ln.get('now') == ln['delivered']:
            L.append('- `%s`: another length was asked (%s frames; delivered: %d). No version of another length was kept: the shot plays its delivered '
                     'length, and nothing was taken off elsewhere for it.' % (s['clip'], asked, ln['delivered']))
        elif x and x.get('taken') is False:
            L.append('- `%s` is %s frames long now (delivered: %d), but the cut found no room for the difference: it plays frames %d-%d, as many as it played.' % (
                s['clip'], ln.get('now'), ln['delivered'], x['plays'][0], x['plays'][1]))
        elif x and x.get('plays'):
            paid = [t for t in c.get('trims') or [] if x['frames'] > 0]
            L.append('- `%s` is %s frames long now (delivered: %d; asked: %s): part %d of the cut plays its frames %d-%d where it played %d-%d, %d frames %s.%s' % (
                s['clip'], ln.get('now'), ln['delivered'], asked, x['part'], x['plays'][0], x['plays'][1], x['played'][0], x['played'][1], abs(x['frames']),
                'more' if x['frames'] > 0 else 'fewer',
                (' The time came from the trims below.' if paid else ' Nothing was taken off elsewhere: the film may grow by that much, or shorter shots freed it.')
                if x['frames'] > 0 else ' What it frees makes the film shorter, or pays for what another shot or a sequence adds.'))
        else:
            L.append('- `%s` is %s frames long now (delivered: %d; asked: %s); the cut does not play its last frames.' % (s['clip'], ln.get('now'), ln['delivered'], asked))
    for x in c.get('inserts') or []:
        L.append('- `%s` plays after part %d of the delivered cut, %d frames.' % (x['name'], x['after'], x['frames']))
    for x in c.get('trims') or []:
        L.append('- %d frames off the %s of part %d (`%s`), by the %s.' % (x['frames'], x['end'], x['part'], x['clip'], x['by']))
    for x in c.get('left_out') or []:
        L.append('- `%s` is not in the film: %s.' % (x['name'], x['why']))
    for x in c.get('notes') or []:
        L.append('- ' + x)
    L += ['', '## Checks (advice; they decide nothing)', '']
    a = (rec.get('checks') or {}).get('made_later') or {}
    if a.get('answered'):
        r, u = a['revised'], a['untouched']
        L.append('- Which of three neighbouring shots was made later (%d revised shots between untouched ones): in %d answers the revised shot was named '
                 '%d times, another shot %d times, and %d could not tell. Where nothing was revised (%d answers) a shot was named %d times.' % (
                     a['shots'], r['answers'], r['named_the_revised'], r['named_another'], r['cannot_tell'], u['answers'], u['named_one']))
        L.append('  Finish said to disagree, around revised shots: colour %d, grain %d, blur %d of %d answers; where nothing was revised: '
                 'colour %d, grain %d, blur %d of %d.' % (a['disagree']['colour'], a['disagree']['grain'], a['disagree']['blur'], r['answers'],
                                                         a['disagree_untouched']['colour'], a['disagree_untouched']['grain'],
                                                         a['disagree_untouched']['blur'], u['answers']))
        if not looked.complete(a.get('coverage')):
            L.append('  That is %d of the %d revised shots the cut plays: the others have a revised or a new shot beside them, or are more than the '
                     'check asks about, and nothing is said of them here.' % (a['coverage']['looked'], a['coverage']['of']))
    else:
        L.append('- Which shot was made later: %s.' % (('not asked (%s)' % a['why']) if a.get('why') else 'asked %d times, no judge answered' % (a.get('asked') or 0)))
    b = (rec.get('checks') or {}).get('against_delivered') or {}
    cov = b.get('coverage') or {}
    cases = cov.get('cases')                         # with `change`: every change between the two cuts and the tiles that show it
    if cases:
        L.append('- The vote concerns the sheets as a whole. Tiles are numbered from 1 in reading order.')
        for c in cases:
            shown = 'shown in tile ' + ', '.join(map(str, c['shown'])) if c['state'] == 'visible' else 'not observed (%s)' % c['why']
            L.append('  - `%s` (%s) %s.' % (c['clip'], c['kind'], shown))
    if b.get('synthetic'):
        L.append('- Automatic ties excluded from the vote (%d).' % b['synthetic'])
    if b.get('answered') and not looked.observed(cov.get('seats')):
        L.append('- The new cut against the delivered film: not observed. %s' % film_cover_says(cov))
    elif b.get('answered'):
        tie = 'ties' if cases is not None else 'see no difference'
        for q, text in (('better_film', 'the better film'), ('clearer', 'clearer to a viewer'), ('holds_together', 'more of one piece')):
            v = b['votes'][q]
            L.append('- The new cut against the delivered film, %s: %d for the new cut, %d for the delivered film, %d %s.' % (
                text, v['revised'], v['delivered'], v['tie'], tie))
        if not looked.complete(cov.get('changed')):
            L.append('  ' + film_cover_says(cov))
    else:
        L.append('- The new cut against the delivered film: %s.' % (('not asked (%s)' % b['why']) if b.get('why') else 'asked %d times, no judge answered' % (b.get('asked') or 0)))
    if rec.get('plan_review'):
        L.append('- What a cold reader made of the plan of the revised film: `%s`.' % rec['plan_review'])
    cost = rec.get('cost') or {}
    L += ['', '## What it used', '']
    if cost.get('read') and not cost.get('by_kind'):
        L.append('No session of this revision has a usage record.')
    elif cost.get('read'):
        L += ['| kind of change | sessions | Codex input tokens | of which cached | Codex output tokens | Fable $ |', '|---|---|---|---|---|---|']
        L += ['| %s | %d | %d | %d | %d | %.2f |' % (k, v['sessions'], v['codex_input'], v['codex_cached'], v['codex_output'], v['fable_usd'])
              for k, v in sorted(cost['by_kind'].items())]
    else:
        L.append('Not read here: %s.' % cost.get('why'))
    return '\n'.join(L) + '\n'
