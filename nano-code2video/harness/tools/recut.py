#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Cut a film again, outside the pool, with the film driver's own code.

    python3 tools/recut.py POOL FILM OUT [--edit edit.json] [--music FILE] [--tempo BPM] [--no-conform]
                           [--shift BEATS] [--grow FRAMES] [--ambience-db DB] [--xfade-ms MS] [--only 1080|4k]
                           [--no-verify] [--no-qc] [--ffmpeg PATH]

POOL/FILM is a film's run folder whose scenes are rendered. Reads the pool; writes only into OUT, which must lie
outside it: the masters, `edl.json`, `ambience.wav` (and `mix.wav`), `cut.json` (the record film.py would have
kept for its cut stage, without the judges), and `done.flag` or `failed.flag`. No session is started and no
judge is asked.

--edit FILE     an editor's edit.json ({"clips": [{"clip", "from", "to"}, ...]}); it goes through the driver's
                check, the film's timeline included. Without it: the showrunner's order, every shot whole.
--music FILE    the music to cut and mix to, in place of what the film's config names (anything ffmpeg reads).
                A film that was planned on a tempo alone is moved onto the beats of the file (see docs/FILM.md).
--no-conform    lay the music under the cut as it was planned
--shift BEATS   conform with every cut this many beats later (negative: earlier) than its planned beat
--grow FRAMES   a part may grow by up to this many frames into what its shot has left (default: parts only shorten)
--no-verify     do not ask that the scene runs are pinned to this install (for films made with an older one)
--ffmpeg PATH   the ffmpeg to use in place of the install's

Needs numpy and cores for the encoder: run it in a CPU job (tools/recut_job.sh), not on a login node."""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
args = sys.argv[1:]


def opt(name, default=None):
    if name in args:
        i = args.index(name)
        v = args[i + 1]
        del args[i:i + 2]
        return v
    return default


def flag(name):
    if name in args:
        args.remove(name)
        return True
    return False


edit, music, tempo, shift, grow = opt('--edit'), opt('--music'), opt('--tempo'), opt('--shift'), opt('--grow')
amb_db, xfade, only, ffmpeg = opt('--ambience-db'), opt('--xfade-ms'), opt('--only'), opt('--ffmpeg')
no_conform, no_verify, no_qc = flag('--no-conform'), flag('--no-verify'), flag('--no-qc')
if len(args) != 3:
    sys.exit(__doc__)
pool, name, out = Path(args[0]).resolve(), args[1], Path(args[2]).resolve()
if out == pool or pool in out.parents:
    sys.exit('OUT must be outside the pool')
sys.argv = ['film.py', str(pool / name)]            # film.py reads its run folder's config.json when it is imported
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lib  # noqa: E402
if ffmpeg:
    lib.FF = ffmpeg
import film  # noqa: E402
import timeline as timelib  # noqa: E402

film.log = lambda *a: print(*a, flush=True)
if no_verify:
    film.lib.release.verify = lambda *a, **k: None
for key, value in (('music', str(Path(music).resolve()) if music else None), ('tempo', float(tempo) if tempo else None),
                   ('conform_shift', int(shift) if shift is not None else None), ('conform_grow', int(grow) if grow else None),
                   ('ambience_db', float(amb_db) if amb_db is not None else None), ('ambience_xfade_ms', float(xfade) if xfade is not None else None)):
    if value is not None:
        film.CFG[key] = value
if no_conform:
    film.CFG['conform'] = False
if no_qc:
    film.CFG['qc'] = False
show = film.read_json(pool / name / 'stage' / '1-show.json')
if not show:
    sys.exit('the film has no showrunner stage')
sc = dict(scenes={})
for run_name in film.used_runs(show):               # the same test of "finished" as the driver's scene stage
    run = pool / run_name
    farm = film.read_json(run / 'stage' / '6-farm.json')
    done = film.read_json(run / 'stage' / '7-film.json')
    groups = (film.read_json(run / 'farm' / 'plan.json', {}) or {}).get('groups') or []
    partial = bool((done or {}).get('partial')) or any(isinstance(g, dict) and g.get('pick') for g in groups)
    sc['scenes'][run_name] = dict(state='done' if (run / 'stop.flag').exists() else 'unfinished',
                                  ok=bool(farm) and (run / 'farm' / 'closed').exists() and not partial)
sc['scenes'].update(film.REV.kept_rows(list(sc['scenes'])))    # a revision: delivered scenes that are used as they are have no scheduler's records
print('scenes finished:', {k: v['ok'] for k, v in sc['scenes'].items()}, flush=True)
clips = film.clips_of(show, sc)
if not clips:
    sys.exit('no scene is finished')
ed = None
if edit:
    written = film.read_json(edit)
    grid = film.read_json(film.MUSIC / 'beats.json') if film.has_music() else None
    tline, when = film.film_timeline(), film.pinned(grid)
    got, notes = film.check_edl(written, clips, film.music_frames(show), tline, when, film.beat_len(grid))
    print('the edit file:', 'valid' if got is not None else 'NOT valid', notes, flush=True)
    if got is None:
        sys.exit('the edit file is not a valid cut')
    ed = dict(ok=True, edl=got)
    if tline:
        ed['timeline'] = timelib.check(tline, got, clips, when, (written or {}).get('moved'), film.beat_len(grid))
out.mkdir(parents=True, exist_ok=True)
for old in ('done.flag', 'failed.flag'):            # nothing is deleted: an older verdict is set aside
    if (out / old).exists():
        (out / old).rename(out / ('%s.%d' % (old, time.time())))
try:
    res, _ = film.make_cut(show, sc, ed, film=out, only=only, clips=clips)
except Exception as e:
    (out / 'failed.flag').write_text('%s %r\n' % (time.strftime('%F %T'), e))
    raise
(out / 'cut.json').write_text(json.dumps(res, indent=1))
bad = res.get('encode_failed') or []
print('cut: %d frames, %.2f s, %d parts, by %s; sound %s; on the beat %s; failed encodes %s' % (
    res['frames'], res['seconds'], len(res['parts']), res['cut_by'], {k: v for k, v in res['sound'].items() if k != 'steps'}, res.get('on_beat'), bad), flush=True)
if res.get('conform'):
    print('music at the cut:', {k: v for k, v in res['conform'].items() if k != 'rows'}, flush=True)
if res.get('timeline'):
    print('timeline:', 'kept' if res['timeline']['ok'] else res['timeline']['problems'], flush=True)
(out / ('failed.flag' if bad else 'done.flag')).write_text(time.strftime('%F %T') + '\n')
sys.exit(1 if bad else 0)
