#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Put a piece of music on a finished cut, outside the pool, without encoding the picture again.

    python3 tools/addmusic.py MUSIC OUT TAG=FILMDIR [TAG=FILMDIR ...] [--tempo BPM] [--offset S] [--ambience-db DB]
                              [--only 1080|4k] [--analyse] [--ffmpeg PATH]

FILMDIR holds film_1080.mp4, film_4k.mp4, ambience.wav and edl.json (a film run's `film/` folder, or the folder
tools/recut.py wrote). MUSIC is anything ffmpeg reads; it is read where it lies and never copied. Writes into
OUT: `music/BEATS.md` and `music/beats.json` (the beats found in the file), `report.json` (how the cuts of each
film sit on those beats, and the offset within a few seconds at which most of them would), and per film
`TAG_1080_music.mp4`, `TAG_4k_music.mp4`: the same picture stream with the music and, under it, the scenes'
ambience. Each file is read back (pictures, sound to the sample) before `done.flag` is written.

--offset S    the music starts S seconds after the film's first frame (negative: the film starts S seconds into it)
--analyse     stop after the beat grid and the report
The cuts are not moved here. To move them onto the beats of the file, cut again: tools/recut.py --music MUSIC.
Needs numpy: run it in a CPU job (tools/addmusic_job.sh), not on a login node."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import beats as beatlib  # noqa: E402
import lib  # noqa: E402
import master  # noqa: E402

args = sys.argv[1:]


def opt(name, default=None):
    if name in args:
        i = args.index(name)
        v = args[i + 1]
        del args[i:i + 2]
        return v
    return default


analyse_only = '--analyse' in args
if analyse_only:
    args.remove('--analyse')
tempo, offset, amb_db, only = opt('--tempo'), float(opt('--offset', 0)), opt('--ambience-db'), opt('--only')
FF = opt('--ffmpeg') or lib.FF
if len(args) < 3:
    sys.exit(__doc__)
music, out = Path(args[0]).resolve(), Path(args[1]).resolve()
films = [(a.split('=', 1)[0], Path(a.split('=', 1)[1]).resolve()) for a in args[2:]]
out.mkdir(parents=True, exist_ok=True)

b = beatlib.analyse(str(music), FF, tempo=float(tempo) if tempo else None)
beatlib.write(b, out / 'music')
print('music: %.1f s, %.2f beats a minute, %d bars, %d sections, analysed %s' % (
    b['seconds'], b['tempo_bpm'], len(b['bars']), len(b['sections']), b['analysed']), flush=True)


def fit(starts, off):
    """How the cuts sit on the beats when the music starts `off` seconds into the film."""
    r = beatlib.on_beat([s - off * 24 for s in starts], b)
    return r['within_1_frame'], r['on_bar'], r['median_frames']


report = dict(music=dict(seconds=b['seconds'], tempo=b['tempo_bpm'], bars=len(b['bars']), first_beat=b['beats'][0] if b['beats'] else None,
                         first_bar=b['bars'][0] if b['bars'] else None, sections=b['sections']), offset=offset, films={})
length = {}
for tag, d in films:
    edl = json.loads((d / 'edl.json').read_text())
    cuts, length[tag] = beatlib.starts_of([dict(p, **{'from': 1, 'to': p['frames']}) for p in edl['clips']])
    cuts = cuts[1:]
    here = fit(cuts, offset)
    best = max(((fit(cuts, o / 240.0), o / 240.0) for o in range(-600, 601)), key=lambda x: (x[0][0], x[0][1], -abs(x[1]))) if cuts else (here, offset)
    report['films'][tag] = dict(frames=length[tag], cuts=len(cuts), on_beat=here[0], on_bar=here[1], median_frames=here[2],
                                best_offset=best[1], best_on_beat=best[0][0], best_on_bar=best[0][1])
    print('%s: %d frames, %d cuts; with offset %+.3f s: %d on a beat, %d on a bar; best offset within 2.5 s: %+.3f s -> %d on a beat, %d on a bar'
          % (tag, length[tag], len(cuts), offset, here[0], here[1], best[1], best[0][0], best[0][1]), flush=True)
(out / 'report.json').write_text(json.dumps(report, indent=1))
if analyse_only:
    sys.exit(0)

try:
    whole = master.decode_music(music, FF)
except Exception as e:
    sys.exit('the music could not be decoded: %s' % e)
if offset > 0:
    whole = np.concatenate([np.zeros((int(round(offset * master.RATE)), 2), np.float32), whole])
elif offset < 0:
    whole = whole[int(round(-offset * master.RATE)):]

bad = 0
for tag, d in films:
    n = length[tag]
    amb = master.exact(master.read_wav(d / 'ambience.wav'), n)        # the picture decides the length, to the sample
    mixed, info = master.mix(amb, whole, float(amb_db) if amb_db is not None else None)
    wav = out / ('%s_mix.wav' % tag)
    master.save_wav(wav, mixed)
    report['films'][tag]['mix'] = info
    for size in ('1080', '4k'):
        if only and only.lower() != size:
            continue
        src, dst = d / ('film_%s.mp4' % size), out / ('%s_%s_music.mp4' % (tag, size))
        p = subprocess.run([FF, '-y', '-nostdin', '-loglevel', 'error', '-i', str(src), '-i', str(wav), '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy',
                            '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', str(dst)], capture_output=True, text=True, timeout=1800)
        before = master.check(FF, src, n, sound=False, decode=False)   # a picture made before the tags were written keeps none
        chk = master.check(FF, dst, n, sound=True, source_peak=float(np.abs(mixed).max()), decode=False, colour=before['colour'] == master.WANT_COLOUR)
        ok = p.returncode == 0 and chk['ok']
        bad += not ok
        report['films'][tag][size] = dict(rc=p.returncode, check={k: chk.get(k) for k in ('frames', 'pairs', 'colour', 'size', 'peak_db', 'problems')})
        print('%s %s: rc %s, %s MB, %s%s' % (tag, size, p.returncode, round(dst.stat().st_size / 1e6, 1) if dst.exists() else None,
                                           'as meant' if ok else (p.stderr[-300:] + ' ' + '; '.join(chk['problems'])),
                                           '' if before['colour'] == master.WANT_COLOUR else '; the picture carries no BT.709 tags (cut it again with tools/recut.py to get them)'),
              flush=True)
(out / 'report.json').write_text(json.dumps(report, indent=1))
(out / ('failed.flag' if bad else 'done.flag')).write_text('%d failed\n' % bad)
sys.exit(1 if bad else 0)
