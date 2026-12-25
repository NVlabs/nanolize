#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Quality check of rendered pictures and of a finished film. It reports; it never decides.

    python kit/qc/qc.py shot  FRAMES  OUT     one take: a folder of frames, a pattern in quotes, or a film file
    python kit/qc/qc.py scene RUN     OUT     the farm's frames of a scene run (RUN/farm/plan.json, RUN/farm/out)
    python kit/qc/qc.py film  FILMDIR OUT     a cut film: FILMDIR/seq, its edl.json if any, its masters with sound

It writes OUT/qc.json (every finding with its measure, and every threshold that was used), OUT/qc.md (the same as
a list to read) and OUT/sheet.jpg (more pages as sheet_2.jpg ...): one row per finding to look at. The exit code is
0 whenever the check could run; findings are advice for whoever looks at the sheet, not a gate.

What it looks for is the same for every film, and every picture test is relative to the shot itself (see
qc_picture.py): black frames, a picture that repeats inside movement, a frame or two that flash or dip and come
back, a level that steps and stays, steps at a fixed interval, one frame softer or sharper than its neighbours;
of a master: size, frame count, rate, colour tags, whether it shows the frames it was cut from; of the sound:
present, as long as the picture, clipping, drop-outs, level jumps (named when they sit at a cut) and, where a
ceiling is set, a peak between the samples that is over it (`ceiling_dbtp`: a threshold with no default; a run
whose config has `master_peak` "report" or "fix" sets it to its `master_ceiling_dbtp`, and --set can).

Options: --set NAME=VALUE (any threshold of DEFAULTS, repeatable), --config FILE (a JSON object of thresholds, or
a run's config.json with them under "qc_set"; without the option `film` reads FILMDIR/../config.json and `scene`
reads RUN/config.json, when there is one), --jobs N (decoding processes; default: the cores this process may use, four at most), --fps F, --ffmpeg PATH,
--features FILE.npz (keep the per-frame measures; a second run with other thresholds reads them instead of the
pictures), --cuts auto|none (shot: look for cuts), --sheet-max N (rows on the sheet, default 40), --no-sheet,
--picture-only (film: leave the masters and the sound alone), --plan/--frames/--contracts (scene: the three inputs
by path, when they are not laid out as a run folder).
"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import argparse  # noqa: E402
import glob  # noqa: E402
import json  # noqa: E402
import multiprocessing  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qc_media as media  # noqa: E402
import qc_picture as pic  # noqa: E402
import qc_sheet as sheet  # noqa: E402
import qc_sound as snd  # noqa: E402

VERSION = 2
DEFAULTS = dict(
    # ---- reading
    analysis_width=1920,     # pictures wider than this are measured at this width (area means)
    min_frames=8,            # a shot shorter than this gets only the black and repeat tests
    noise_floor=0.25,        # codes: the least frame-to-frame spread assumed for a tile (a still, clean render has none)
    # ---- black and repeated pictures
    black_code=8.0,          # a frame is black when 99.9 % of it is under this code
    repeat_frac=0.02,        # a frame repeats when it differs from the one before by less than this part of the shot's usual change
    repeat_max_run=3,        # up to this many repeats in a row count as a stutter; more is a hold
    repeat_motion=0.5,       # ... and the picture must move at least this part of the usual change before or after
    hold_min_run=12,         # a hold is listed (as information) from this many frames
    # ---- a frame or two that leave and come back
    pop_max_run=2,           # length of the excursion in frames
    pop_z=8.0,               # times the tile's own spread over the shot
    pop_local=4.0,           # times the tile's running median of the same measure in the frames around
    pop_codes=2.0,           # and at least this many codes
    pop_return=0.5,          # the way back is at least this part of the way out
    pop_tiles=3,             # touching tiles needed when the place keeps its structure
    region_tiles=6,          # a region is this many tiles on a side (an eighth of the picture's width)
    pop_coherent=0.6,        # part of a region's tiles that must move with the region
    flash_codes=1.0,         # the mean of the whole picture, in codes
    flicker_frames=3,        # this many such frames close together are reported once, as a passage
    flicker_codes=2.0,       # a region that goes up and down by this much from frame to frame through the shot
    flicker_part=0.5,        # ... and by at least this part of the region's steady change from frame to frame
    moved_part=0.5,          # a tile's picture moved when its pattern changed by more than this part of its change of level
    travel_reach=3,          # tiles around a place in which the same change a frame or two apart means movement
    travel_part=0.5,         # ... when it is at least this part of the change itself
    # ---- a level that steps and stays
    step_side=3,             # frames on each side that must hold their level
    step_z=10.0, step_local=6.0, step_codes=4.0, step_tiles=2,
    step_calm=0.35,          # drift on each side, as part of the step
    step_abrupt=0.7,         # part of the step that happens between the two frames
    # ---- steps at a fixed interval (weaker steps count when they keep time)
    period_z=4.0, period_codes=1.5, period_events=4, period_tiles=2,
    period_reach=2,          # tiles a place may drift between events
    period_alike=0.5,        # the smallest of the steps is at least this part of their median
    period_span=24,          # frames from the first step to the last (or half the shot, if that is less)
    # ---- detail of one frame against its neighbours
    detail_z=6.0, detail_local=4.0,
    detail_change=0.5,       # 0.5: half more or a third less detail than the mean of the neighbours
    detail_regions=3,        # in at least this many of the 48 regions of the picture
    detail_floor=0.03, detail_min=0.05, detail_enough=2.0,
    # ---- cuts found from the pictures (only when no cut list is known)
    cut_corr=0.35, cut_ratio=2.0,
    # ---- master against its frames
    conform_codes=2.0,       # mean difference of a master frame from its source frame, in codes, after the fade is fitted
    conform_z=8.0,           # and times the spread of that difference over the film
    conform_shift_codes=1.5, # a shift of the whole film in brightness or colour
    # ---- sound
    silence_dbfs=-70.0, sound_len_frames=1.0, clip_level=0.999, clip_run=3,
    gap_drop_db=20.0, gap_min_ms=30.0, gap_max_ms=1000.0,
    jump_db=12.0, jump_z=6.0, jump_floor_db=1.0, jump_abrupt=0.6, jump_cut_frames=2.0,
)
OPTIONAL = dict(ceiling_dbtp=float)                  # thresholds without a default: a test that is off unless one is given
ORDER = ['unreadable_frame', 'missing_frame', 'frame_size', 'black_frame', 'repeated_frame', 'flash', 'periodic_step', 'step',
         'soft_frame', 'sharp_frame', 'flicker', 'colour_flash']


# ---------------------------------------------------------------- reading
def _scan_files(job):
    ff, files, wh, threads, lead = job
    imgs = media.read_images(ff, files, wh, threads)
    out, prev = [], None
    for i, im in enumerate(imgs):
        if im is None:
            out.append(None)
            prev = None
            continue
        f, prev = pic.features(im, prev)
        out.append(f)
    return out[1:] if lead else out


def _scan_batch(job):
    frames, lead = job
    out, prev = [], None
    for im in frames:
        f, prev = pic.features(im, prev)
        out.append(f)
    return out[1:] if lead else out


def scan_files(ff, files, wh, jobs, chunk=32):
    """The measures of every image file, in order (None for a file that does not decode)."""
    work = []
    for a in range(0, len(files), chunk):
        lead = a > 0
        work.append((ff, files[a - 1 if lead else a:a + chunk], wh, 2 if jobs > 1 else 1, lead))
    if jobs <= 1 or len(work) == 1:
        parts = [_scan_files(w) for w in work]
    else:
        with multiprocessing.get_context('fork').Pool(min(jobs, len(work))) as pool:
            parts = pool.map(_scan_files, work, 1)
    return [f for p in parts for f in p]


def scan_video(ff, path, wh, jobs, batch=12):
    """The measures of every frame of a film file, in order."""
    def batches():
        cur, last = [], None
        for im in media.read_video(ff, path, wh, max(2, jobs * 2)):
            im = im.copy()
            if not cur and last is not None:
                cur.append(last)
            cur.append(im)
            if len(cur) >= batch + (1 if last is not None else 0):
                yield (cur, last is not None)
                last, cur = im, []
        if cur and not (len(cur) == 1 and last is not None):
            yield (cur, last is not None)
    if jobs <= 1:
        parts = [_scan_batch(b) for b in batches()]
    else:
        with multiprocessing.get_context('fork').Pool(jobs) as pool:
            parts = list(pool.imap(_scan_batch, batches(), 1))
    return [f for p in parts for f in p]


KEYS2 = ('ty', 'rg', 'bg', 'corr', 'res', 'sharp')
KEYS1 = ('mad', 'lapmed', 'mean', 'p999')


def save_features(path, feats, ident):
    ok = [f is not None for f in feats]
    first = next((f for f in feats if f is not None), None)
    if first is None:
        return
    d = {k: np.stack([(f if f is not None else first)[k] for f in feats]) for k in KEYS2}
    d.update({k: np.array([(f if f is not None else first)[k] for f in feats], np.float64) for k in KEYS1})
    d['crc'] = np.array([(f if f is not None else first)['crc'] for f in feats], np.uint64)
    np.savez_compressed(path, ok=np.array(ok), ident=np.array(json.dumps(ident)), **d)


def load_features(path, ident):
    try:
        z = np.load(path, allow_pickle=False)
        if json.loads(str(z['ident'])) != ident:
            return None
        n = len(z['ok'])
        arr = {k: z[k] for k in KEYS2 + KEYS1 + ('crc',)}
        return [({k: arr[k][i] for k in KEYS2} | {k: float(arr[k][i]) for k in KEYS1} | {'crc': int(arr['crc'][i])}) if z['ok'][i] else None
                for i in range(n)]
    except (OSError, KeyError, ValueError):
        return None


# ---------------------------------------------------------------- shots
def shots_from_edl(edl, n):
    """Shots from an edit list ({"clips": [{"clip", "frames", ...}]}), when it accounts for all N frames."""
    try:
        clips = json.loads(Path(edl).read_text())['clips']
        counts = [int(c['frames']) for c in clips]
        if sum(counts) != n or min(counts) < 1:
            return None
        out, at = [], 0
        for c, k in zip(clips, counts):
            out.append(dict(id=str(c.get('clip') or 'clip%d' % (len(out) + 1)), first=at, frames=k, scene=c.get('scene')))
            at += k
        return out
    except (OSError, ValueError, KeyError, TypeError):
        return None


def shots_from_links(files):
    """Shots from where the frames of a sequence come from: a sequence made of links to farm frames changes shot
    when the folder or the thousand of the frame number changes, or when the numbers do not follow on."""
    keys = []
    for f in files:
        if not os.path.islink(f):
            return None
        p = Path(os.path.join(os.path.dirname(f), os.readlink(f)))
        num = int(p.stem) if p.stem.isdigit() else None
        scene = p.parent.parent.parent.name if (p.parent.name, p.parent.parent.name) == ('out', 'farm') else p.parent.name
        keys.append((str(p.parent), scene, num // 1000 if num is not None else None, num))
    out, used = [], {}
    for i, (folder, scene, group, num) in enumerate(keys):
        prev = keys[i - 1] if i else None
        if prev is None or prev[:3] != (folder, scene, group) or (num is not None and prev[3] is not None and num != prev[3] + 1):
            base = '%s.S%s' % (scene, group) if group is not None else scene
            used[base] = used.get(base, 0) + 1
            out.append(dict(id=base if used[base] == 1 else '%s#%d' % (base, used[base]), first=i, frames=0, scene=scene))
        out[-1]['frames'] += 1
    return out


def shots_auto(feats, T, name='shot'):
    cuts = [0] + pic.cuts_auto([f for f in feats], T) + [len(feats)]
    return [dict(id='%s%d' % (name, i + 1), first=a, frames=b - a) for i, (a, b) in enumerate(zip(cuts, cuts[1:])) if b > a]


# ---------------------------------------------------------------- the picture pass
def picture_pass(feats, shots, T, names):
    """Run the shot tests. FEATS: one entry per frame (None = unreadable). NAMES: a file name per frame or None.
    Returns (findings with film numbering from 1, per-shot facts)."""
    findings, facts = [], []
    for s in shots:
        a, b = s['first'], s['first'] + s['frames']
        part = list(feats[a:b])
        bad = [i for i, f in enumerate(part) if f is None]
        good = [f for f in part if f is not None]
        if not good:
            findings.append(dict(kind='unreadable_frame', severity='review', shot=s['id'], frames=[a + 1, b], shot_frames=[1, b - a], measure=dict(frames=b - a),
                                 why='no frame of this shot could be read', advice='render the shot again'))
            facts.append(dict(id=s['id'], first=a + 1, frames=b - a, unreadable=b - a))
            continue
        for i in bad:                                   # keep time in step: an unreadable frame stands in as its neighbour
            j = min((k for k in range(len(part)) if part[k] is not None), key=lambda k: abs(k - i))
            part[i] = dict(part[j])
            findings.append(dict(kind='unreadable_frame', severity='review', shot=s['id'], frames=[a + i + 1, a + i + 1], shot_frames=[i + 1, i + 1],
                                 measure={}, why='this frame could not be read', advice='render it again'))
        found, st = pic.analyse(part, T)
        for f in found:
            f0, f1 = f['frames']
            if bad and f['kind'] in ('repeated_frame', 'hold', 'flash', 'colour_flash', 'step', 'soft_frame', 'sharp_frame') \
                    and any(f0 - 2 <= i <= f1 + 2 for i in bad) or (bad and f['kind'] == 'flicker' and any(f0 <= i <= f1 for i in bad)):
                continue
            f['shot'] = s['id']
            f['shot_frames'] = [f0 + 1, f1 + 1]
            f['frames'] = [a + f0 + 1, a + f1 + 1]
            if 'at' in f:
                f['at'] = [a + t + 1 for t in f['at']]
            findings.append(f)
        facts.append(dict(id=s['id'], first=a + 1, **st, **({'unreadable': len(bad)} if bad else {})))
    for f in findings:
        if names:
            f['files'] = [os.path.basename(names[f['frames'][0] - 1]), os.path.basename(names[f['frames'][1] - 1])]
    return findings, facts


def file_facts(files):
    """Size and completeness of every frame file that is a PNG; findings where they disagree."""
    out, sizes = [], {}
    for i, f in enumerate(files):
        if not str(f).lower().endswith('.png'):
            continue
        k = media.png_facts(f)
        if k is None or not k[2]:
            out.append(dict(kind='unreadable_frame', severity='review', frames=[i + 1, i + 1], files=[os.path.basename(f)] * 2, measure={},
                            why='the file is not a complete PNG' if k else 'the file is missing, empty or not a PNG', advice='render it again'))
        else:
            sizes.setdefault((k[0], k[1]), []).append(i)
    if len(sizes) > 1:
        main = max(sizes, key=lambda s: len(sizes[s]))
        for s, idx in sizes.items():
            if s != main:
                out.append(dict(kind='frame_size', severity='review', frames=[idx[0] + 1, idx[-1] + 1], measure=dict(size=list(s), most=list(main), frames=len(idx)),
                                why='%d frame(s) are %dx%d, the others %dx%d' % (len(idx), s[0], s[1], main[0], main[1]), advice='render them at the size of the film'))
    return out, (list(max(sizes, key=lambda s: len(sizes[s]))) if sizes else None)


# ---------------------------------------------------------------- a master
def conform(ff, master, feats, T, jobs):
    """Does the master show the frames it was cut from? Compares tile means of every decoded frame with the source
    frame of the same number, after fitting one gain per frame (so a fade at the ends does not count)."""
    src = [f for f in feats]
    first = next((f for f in src if f is not None), None)
    info = dict()
    if first is None:
        return info, []
    rows, cols = first['ty'].shape
    w = cols * 10
    probe = media.probe(ff, master)['video'] or {}
    size = probe.get('size') or [w, rows * 10]
    wh = (w, max(2, int(round(size[1] * w / float(size[0]) / 2.0)) * 2))
    got = [pic.lite(im) for im in media.read_video(ff, master, wh, max(2, jobs * 2))]
    info['frames'] = len(got)
    out = []
    if not got or got[0]['ty'].shape != (rows, cols):
        info['compared'] = 0
        return info, out
    n = min(len(got), len(src))
    gain, res, dy, drg, dbg = np.ones(n), np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)

    def residual(m, s):
        g = float((m['ty'] * s['ty']).sum() / max(float((s['ty'] * s['ty']).sum()), 1e-6))
        r = float(np.abs(m['ty'] - g * s['ty']).mean() + 0.5 * (np.abs(m['rg'] - g * s['rg']).mean() + np.abs(m['bg'] - g * s['bg']).mean()))
        return g, r

    for i in range(n):
        if src[i] is None:
            res[i] = np.nan
            continue
        gain[i], res[i] = residual(got[i], src[i])
        dy[i] = float((got[i]['ty'] - src[i]['ty']).mean())
        drg[i] = float((got[i]['rg'] - src[i]['rg']).mean())
        dbg[i] = float((got[i]['bg'] - src[i]['bg']).mean())
    ok = ~np.isnan(res)
    full = ok & (np.abs(gain - 1.0) < 0.02)
    med = float(np.median(res[ok])) if ok.any() else 0.0
    spr = 1.4826 * float(np.median(np.abs(res[ok] - med))) if ok.any() else 0.0
    lim = max(T['conform_codes'], med + T['conform_z'] * spr)
    lead = 0
    while lead < n and ok[lead] and gain[lead] < 0.98:
        lead += 1
    tail = 0
    while tail < n - lead and ok[n - 1 - tail] and gain[n - 1 - tail] < 0.98:
        tail += 1
    info.update(compared=int(n), typical_difference_codes=round(med, 3), limit_codes=round(lim, 3), fade_in_frames=int(lead), fade_out_frames=int(tail),
                shift_codes=dict(brightness=round(float(np.median(dy[full])), 3) if full.any() else None,
                                 red_green=round(float(np.median(drg[full])), 3) if full.any() else None,
                                 blue_green=round(float(np.median(dbg[full])), 3) if full.any() else None))
    i = 0
    while i < n:
        if ok[i] and res[i] > lim:
            j = i
            while j + 1 < n and ok[j + 1] and res[j + 1] > lim:
                j += 1
            slip = None
            for d in (-2, -1, 1, 2):
                if 0 <= i + d < len(src) and src[i + d] is not None:
                    r2 = residual(got[i], src[i + d])[1]
                    if r2 < 0.5 * res[i] and (slip is None or r2 < slip[1]):
                        slip = (d, r2)
            out.append(dict(kind='master_frame_slip' if slip else 'master_frame_differs', severity='review', frames=[i + 1, j + 1],
                            measure=dict(difference_codes=round(float(res[i:j + 1].max()), 2), typical=round(med, 3),
                                         **({'matches_frame': i + 1 + slip[0]} if slip else {})),
                            why=('the master shows source frame %d at this place' % (i + 1 + slip[0]) if slip else
                                 'the master differs from the frame it was cut from by %.1f codes (typical for this film: %.2f)' % (float(res[i:j + 1].max()), med)),
                            advice='check the order and the range of the frames that were encoded' if slip else 'look at the master here: a damaged or over-compressed stretch'))
            i = j + 1
        else:
            i += 1
    sh = info['shift_codes']
    worst = max((abs(v) for v in sh.values() if v is not None), default=0.0)
    if worst >= T['conform_shift_codes']:
        out.append(dict(kind='master_colour_shift', severity='review', frames=[1, n], measure=sh,
                        why='the whole master differs from its frames by up to %.1f codes (brightness %s, red-green %s, blue-green %s)' % (
                            worst, sh['brightness'], sh['red_green'], sh['blue_green']),
                        advice='check the conversion to the delivery colour space and the range (full or limited) of the encode'))
    return info, out


def tags_from_text(text):
    """Colour tags as ffmpeg prints them after the pixel format: "tv, bt709, progressive" or "pc, a/b/c"."""
    tags = dict(range=None, matrix=None, primaries=None, transfer=None)
    for tok in [t.strip() for t in (text or '').split(',')]:
        if tok in ('tv', 'pc'):
            tags['range'] = tok
        elif tok and tok not in ('progressive', 'top first', 'bottom first', 'top coded first (swapped)', 'bottom coded first (swapped)'):
            parts = tok.split('/') if '/' in tok else [tok, tok, tok]
            if len(parts) == 3:
                for k, v in zip(('matrix', 'primaries', 'transfer'), parts):
                    tags[k] = None if v in ('unknown', 'unspecified', 'reserved', '') else v
    return tags


def master_pass(ff, path, feats, T, jobs, cuts, fps_hint, count=None):
    """Facts and findings of one master file. FEATS: the measures of the frames it was cut from (None when there
    are none); COUNT: its number of frames when already known."""
    info = media.probe(ff, path)
    v = info['video'] or {}
    rec = dict(file=os.path.basename(str(path)), size=v.get('size'), fps=v.get('fps'), codec=v.get('codec'), pix_fmt=v.get('pix_fmt'),
               duration_s=info['duration'])
    out = []
    if not info['video']:
        out.append(dict(kind='master_unreadable', severity='review', measure={}, why='no picture stream was found in the file', advice='encode it again'))
        return rec, out, None
    tags, seen = media.colour_tags(ff, path)
    if not seen:
        tags = tags_from_text(v.get('tags_text'))
    rec['colour'] = tags
    missing = [k for k in ('matrix', 'primaries', 'transfer') if tags.get(k) is None]
    if missing and str(v.get('pix_fmt', '')).startswith('yuv'):
        out.append(dict(kind='master_untagged', severity='review', measure=dict(colour=tags, pix_fmt=v.get('pix_fmt')),
                        why='the master does not say its %s: every player guesses, and they guess differently' % ', '.join(missing),
                        advice='write the colour tags of the conversion that was used into the encode (matrix, primaries, transfer, range)'))
    if feats is not None:
        c, found = conform(ff, path, feats, T, jobs)
        rec['against_frames'] = c
        rec['frames'] = c.get('frames')
        out += found
        if c.get('frames') is not None and c['frames'] != len(feats):
            out.append(dict(kind='master_frame_count', severity='review', measure=dict(master=c['frames'], sequence=len(feats)),
                            why='the master holds %d frames, the sequence %d' % (c['frames'], len(feats)), advice='encode from the whole sequence'))
    elif count is not None:
        rec['frames'] = count
    else:
        rec['frames'] = sum(1 for _ in media.read_video(ff, path, (64, 36), max(2, jobs * 2)))
    fps = v.get('fps') or fps_hint
    sound = None
    if info['audio']:
        x, rate = media.read_sound(ff, path, info['audio'])
        frames = rec.get('frames')
        found, facts = snd.analyse(x, rate, T, frames, fps, cuts)
        facts['codec'] = info['audio'].get('codec')
        rec['sound'] = facts
        out += found
        sound = (x, rate)
    else:
        rec['sound'] = None
        out.append(dict(kind='sound_missing', severity='review', measure={}, why='the master has no sound stream', advice='fine for a silent check copy; a film needs its mix'))
    for f in out:
        f['master'] = rec['file']
    return rec, out, sound


# ---------------------------------------------------------------- report
def score(f):
    m = f.get('measure', {})
    base = (len(ORDER) - ORDER.index(f['kind'])) if f['kind'] in ORDER else 0
    return (f['severity'] == 'review', base >= len(ORDER) - 4, float(m.get('z') or m.get('db') and abs(m['db']) or 0.0) * (1.0 + float(m.get('area_pct') or 0.0)) ** 0.5)


TEXT_ONLY = ('master_colour_shift', 'master_frame_count', 'master_untagged', 'master_unreadable', 'missing_frame', 'edit_list_differs',
             'sound_missing', 'sound_silent', 'sound_empty', 'sound_length')


def make_sheet(ff, out, title, lines, findings, grab, size, sound, cuts, fps, limit, grab_master=None):
    """Write the contact sheet pages. GRAB(indices, wh, crop) returns {index: picture}; GRAB_MASTER(file, indices,
    wh) does the same from a master; SOUND is (samples, rate)."""
    shown = [f for f in findings if f['severity'] == 'review' and f['kind'] not in TEXT_ONLY]
    pick = sorted(shown, key=score, reverse=True)[:limit]
    pick = [f for f in shown if any(f is p for p in pick)]
    rows = []
    for f in pick:
        label = '%s %s' % (f['id'], f['kind'].replace('_', ' '))
        if 'frames' in f and grab and size:
            a, b = f['frames'][0] - 1, f['frames'][1] - 1
            of_master = f['kind'].startswith('master_frame') and grab_master is not None
            total = f.get('_total', 0)
            if f['kind'] in ('step', 'periodic_step'):
                t = (f['at'][0] - 1) if f.get('at') else b
                idx, flagged = [t - 2, t - 1, t], 2
            elif f['kind'] == 'flicker':
                idx, flagged = [a - 1, a, a + 1], 1
            else:
                idx, flagged = [a - 1, a, min(b + 1, a + 2) if b == a else b + 1], 1
            lo, hi = f.get('_range', (0, total - 1))
            idx = [i if lo <= i <= hi else None for i in idx]
            where = f.get('where') or [0.0, 0.0, 1.0, 1.0]
            crop = sheet.crop_of(where, size)
            want = sorted({i for i in idx if i is not None})
            try:
                if of_master:                              # the master's own frames, whole; first cell: the source frame
                    whole = grab([idx[flagged]], sheet.CELL, None).get(idx[flagged])
                    crops = grab_master(f['master'], want, sheet.CELL)
                else:
                    whole = grab([idx[flagged]], sheet.CELL, None).get(idx[flagged]) if idx[flagged] is not None else None
                    crops = grab(want, sheet.CELL, crop)
            except (OSError, RuntimeError, ValueError):
                whole, crops = None, {}
            label += '  %s  film frame %s  %s' % (f.get('shot', ''), '%d' % (a + 1) if a == b else '%d-%d' % (a + 1, b + 1), short(f))
            rows.append(sheet.picture_row(label, whole, f.get('where'), [crops.get(i) if i is not None else None for i in idx],
                                          ['-' if i is None else 'F%d' % (i + 1) for i in idx], flagged))
            f['sheet_row'] = len(rows)
        elif 'time' in f and sound is not None:
            x, rate = sound
            t0 = f['time'][0]
            wpx = sheet.WIDTH - 2 * sheet.EDGE
            lo, hi = t0 - 1.5, t0 + 1.5
            bars = snd.curve(x, rate, lo, hi, wpx, 90)
            col = lambda t: int(round((t - lo) / (hi - lo) * wpx))      # noqa: E731
            label += '  at %.2f s  %s' % (t0, short(f))
            rows.append(sheet.sound_row(label, bars, (col(f['time'][0]), col(min(f['time'][1], hi))), [col(c / float(fps)) for c in cuts] if fps else []))
            f['sheet_row'] = len(rows)
    if not rows and grab and size:
        total = findings_total(findings)
        if total:
            idx = sorted({int(round(i * (total - 1) / 9.0)) for i in range(10)})
            try:
                got = grab(idx, sheet.CELL, None)
            except (OSError, RuntimeError, ValueError):
                got = {}
            for k in range(0, len(idx), 5):
                cells = [sheet.tag(got[i].copy(), 'F%d' % (i + 1)) if i in got else sheet.blank() for i in idx[k:k + 5]]
                rows.append(dict(label='nothing to review: frames across the whole' if k == 0 else '', cells=cells + [sheet.blank()] * (5 - len(cells))))
    paths = []
    for i, page in enumerate(sheet.pages(title, lines, rows)):
        paths.append(media.write_jpeg(ff, page, os.path.join(out, 'sheet.jpg' if i == 0 else 'sheet_%d.jpg' % (i + 1))))
    return [os.path.basename(p) for p in paths], len(shown) - len(pick)


def findings_total(findings):
    return max((f.get('_total', 0) for f in findings), default=0) or _TOTAL[0]


_TOTAL = [0]


def short(f):
    m = f.get('measure', {})
    bits = []
    for k in ('codes', 'detail_ratio', 'period', 'events', 'z', 'db', 'ms', 'difference_codes'):
        if k in m:
            bits.append('%s %s' % (k.replace('_', ' '), m[k]))
    return ', '.join(bits)


def write_report(out, res):
    lines = ['# Quality check: %s' % res['name'], '',
             'Use: %s. Source: `%s`. Frames: %s. Shots: %s (from %s). Findings to review: %d, for information: %d.' % (
                 res['use'], res['source'], res['picture'].get('frames'), len(res['picture'].get('shots', [])), res['picture'].get('shots_from'),
                 sum(1 for f in res['findings'] if f['severity'] == 'review'), sum(1 for f in res['findings'] if f['severity'] != 'review')), '',
             'These are places to look at, not verdicts: each test compares a frame with its neighbours in the same shot, and things that',
             'are meant (a lamp switched on, a strobe, a hold) are found as well. Look at the sheet row, then decide.', '']
    if res['counts']:
        lines += ['| kind | to review | information |', '|---|---|---|']
        for k, c in sorted(res['counts'].items()):
            lines.append('| %s | %d | %d |' % (k, c.get('review', 0), c.get('info', 0)))
        lines.append('')
    for m in res.get('masters', []):
        s = m.get('sound') or {}
        lines.append('- master `%s`: %s, %s fps, %s frames, %s, colour %s; sound %s' % (
            m['file'], 'x'.join(str(v) for v in (m.get('size') or [])), m.get('fps'), m.get('frames'), m.get('pix_fmt'), json.dumps(m.get('colour')),
            ('%s Hz, %s ch, %.3f s, peak %s dBFS%s' % (s.get('rate'), s.get('channels'), s.get('seconds', 0), s.get('peak_dbfs'),
                                                       ', true peak %s dBTP' % s['true_peak_dbtp'] if 'true_peak_dbtp' in s else '')) if s else 'none'))
    if res.get('masters'):
        lines.append('')
    for f in res['findings']:
        place = ''
        if 'frames' in f:
            a, b = f['frames']
            place = 'film frame %s' % (a if a == b else '%d-%d' % (a, b))
            if f.get('shot'):
                sa, sb = f.get('shot_frames', [a, b])
                place = '%s frame %s (%s)' % (f['shot'], sa if sa == sb else '%d-%d' % (sa, sb), place)
        elif 'time' in f:
            place = 'at %.2f s' % f['time'][0]
        if f.get('master'):
            place = (place + ', ' if place else '') + f['master']
        lines.append('- **%s** %s%s — %s: %s. *%s*%s' % (
            f['id'], f['kind'].replace('_', ' '), '' if f['severity'] == 'review' else ' (information)', place, f['why'], f['advice'],
            ' [sheet row %d]' % f['sheet_row'] if f.get('sheet_row') else ''))
    if not res['findings']:
        lines.append('Nothing was found.')
    lines += ['', 'Sheets: %s. Thresholds used are in `qc.json` under "thresholds"; change one with `--set NAME=VALUE`.' % (', '.join(res['sheets']) or 'none')]
    Path(out, 'qc.md').write_text('\n'.join(lines) + '\n')


def finish(res, findings, T):
    order = lambda f: (f['frames'][0] if 'frames' in f else int(f['time'][0] * (res.get('fps') or 24)) + 1 if 'time' in f else 0, f['kind'])   # noqa: E731
    findings.sort(key=order)
    for i, f in enumerate(findings):
        f['id'] = 'Q%03d' % (i + 1)
    counts = {}
    for f in findings:
        counts.setdefault(f['kind'], {}).setdefault(f['severity'], 0)
        counts[f['kind']][f['severity']] += 1
    res.update(tool='c2v quality check', version=VERSION, advice_only=True, thresholds=T, counts=counts)
    return findings


def run(args, T):
    t0 = time.time()
    ff = media.ffmpeg(args.ffmpeg)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    src = Path(args.source)
    res = dict(use=args.use, source=str(src), name=args.name or src.name, created=time.strftime('%Y-%m-%d %H:%M:%S'),
               frames=None, shots=None, review=None, information=None, sheet=None)      # the plain facts first: other tools copy them
    findings, files, video, masters, edl, fps, shots, shots_from = [], None, None, [], None, args.fps, None, None

    # ---- what is there
    if args.use == 'scene':
        frames_dir = Path(args.frames) if args.frames else src / 'farm' / 'out'
        plan = json.loads((Path(args.plan) if args.plan else src / 'farm' / 'plan.json').read_text())
        files, shots, at = [], [], 0
        for gi, g in enumerate(plan['groups']):
            ids = [(gi + 1) * 1000 + f for f in (g.get('pick') or range(1, int(g['frames']) + 1))]
            have = [(i, frames_dir / ('%04d.png' % i)) for i in ids]
            gone = [i for i, p in have if not p.is_file()]
            for i in gone:
                findings.append(dict(kind='missing_frame', severity='review', shot=g['sid'], measure=dict(file='%04d.png' % i),
                                     why='the farm has no frame %04d.png' % i, advice='render it'))
            seg, last = 0, None
            for i, p in have:
                if not p.is_file():
                    continue
                if last is None or i != last + 1:
                    seg += 1
                    shots.append(dict(id=g['sid'] if seg == 1 else '%s#%d' % (g['sid'], seg), first=at, frames=0))
                shots[-1]['frames'] += 1
                files.append(str(p))
                at += 1
                last = i
        shots_from = 'farm plan'
        try:
            fps = fps or float(json.loads((Path(args.contracts) if args.contracts else src / 'hand' / 'contracts.json').read_text()).get('fps') or 0) or None
        except (OSError, ValueError):
            pass
    elif args.use == 'film':
        seq = src / 'seq'
        if seq.is_dir():
            files = sorted((str(p) for p in seq.iterdir() if p.suffix.lower() in media.IMG), key=media.natural)
        masters = sorted((p for p in src.iterdir() if p.suffix.lower() in media.VID), key=lambda p: p.name)
        edl = src / 'edl.json' if (src / 'edl.json').is_file() else None
        if not files:
            files = None
            if not masters:
                raise SystemExit('qc: %s has neither seq/ frames nor a film file' % src)
            video = max(masters, key=lambda p: (media.probe(ff, p)['video'] or {}).get('size', [0])[0])
    else:
        if src.is_dir():
            files = sorted((str(p) for p in src.iterdir() if p.suffix.lower() in media.IMG), key=media.natural)
        elif src.suffix.lower() in media.VID and src.is_file():
            video = src
        else:
            files = sorted(glob.glob(str(src)), key=media.natural)
        if not files and not video:
            raise SystemExit('qc: no frames at %s' % src)

    # ---- the pictures
    size = None
    if files is not None and not files:
        raise SystemExit('qc: no frames at %s' % src)
    if files is not None:
        ff_out, size = file_facts(files)
        findings += ff_out
        if size is None:
            size = (media.probe(ff, files[0])['video'] or {}).get('size')
        if size is None:
            raise SystemExit('qc: cannot read the size of %s' % files[0])
        n = len(files)
    else:
        v = media.probe(ff, video)['video'] or {}
        size = v.get('size')
        fps = fps or v.get('fps')
        if size is None:
            raise SystemExit('qc: cannot read %s' % video)
        n = None
    wh = media.out_size(size[0], size[1], int(T['analysis_width']))
    ident = dict(n=n, wh=list(wh), source=str(src), version=VERSION)
    feats = load_features(args.features, ident) if args.features and os.path.isfile(args.features) else None
    if feats is None:
        feats = scan_files(ff, files, wh, args.jobs) if files is not None else scan_video(ff, video, wh, args.jobs)
        if args.features:
            if n is None:
                ident['n'] = None
            save_features(args.features, feats, ident)
    n = len(feats)
    _TOTAL[0] = n
    if shots is None:
        if edl is not None:
            shots, shots_from = shots_from_edl(edl, n), 'edit list'
            if shots is None:
                findings.append(dict(kind='edit_list_differs', severity='review', measure=dict(sequence=n),
                                     why='edl.json does not account for the %d frames of the sequence' % n, advice='write the edit list from the cut that was made'))
        if shots is None and files is not None and args.use == 'film':
            shots, shots_from = shots_from_links(files), 'frame links'
        if shots is None:
            if args.use == 'shot' and args.cuts != 'auto':
                shots, shots_from = [dict(id=args.name or 'shot', first=0, frames=n)], 'one take'
            else:
                clean = [f if f is not None else next(g for g in feats if g is not None) for f in feats] if any(f is not None for f in feats) else []
                shots, shots_from = (shots_auto(clean, T) if clean else [dict(id='shot1', first=0, frames=n)]), 'cuts found in the picture'
    found, facts = picture_pass(feats, shots, T, files)
    told = {f['frames'][0] for f in findings if f['kind'] == 'unreadable_frame' and 'frames' in f}
    findings += [f for f in found if not (f['kind'] == 'unreadable_frame' and f['frames'][0] in told and f['frames'][0] == f['frames'][1])]
    cuts = [s['first'] for s in shots[1:]]
    res['picture'] = dict(frames=n, size=size, analysis_size=list(wh), shots_from=shots_from, shots=facts)

    # ---- masters and sound
    sound, paths = None, {}
    if args.use == 'film' and args.picture_only:
        res['masters_skipped'] = True
    elif args.use == 'film':
        res['masters'] = []
        for m in masters:
            rec, found, snd_m = master_pass(ff, m, feats if files is not None else None, T, args.jobs, cuts, fps,
                                            n if files is None and m == video else None)
            fps = fps or rec.get('fps')
            paths[rec['file']] = m
            # the same mix in a second master is listed once: its events are named with the first master
            first = next((r for r in res['masters'] if r.get('sound')), None)
            if first and rec.get('sound') and abs(first['sound']['seconds'] - rec['sound']['seconds']) < 0.05 \
                    and abs(first['sound'].get('rms_dbfs', 0) - rec['sound'].get('rms_dbfs', 99)) < 0.5:
                rec['sound']['same_as'] = first['file']
                found = [f for f in found if f['kind'] not in ('sound_gap', 'sound_jump', 'sound_clipping')]
            res['masters'].append(rec)
            findings += found
            if sound is None and snd_m is not None:
                sound = snd_m
        if not masters:
            findings.append(dict(kind='master_missing', severity='info', measure={}, why='no film file was found beside the sequence', advice='nothing to check of the delivery'))
        if sound is None:
            for wav in sorted(src.glob('*.wav')):
                x, rate = media.read_sound(ff, wav)
                if x is not None:
                    found, sfacts = snd.analyse(x, rate, T, n, fps, cuts)
                    for f in found:
                        f['master'] = wav.name
                    findings += found
                    res['sound_file'] = dict(file=wav.name, **sfacts)
                    sound = (x, rate)
                    break
    elif video is not None and args.use == 'shot':
        info = media.probe(ff, video)
        if info['audio']:
            x, rate = media.read_sound(ff, video, info['audio'])
            found, sfacts = snd.analyse(x, rate, T, n, fps, cuts)
            findings += found
            res['sound'] = sfacts
            sound = (x, rate)
    res['fps'] = fps
    by_shot = {s['id']: (s['first'], s['first'] + s['frames'] - 1) for s in shots}
    for f in findings:
        f['_total'] = n
        if f.get('shot') in by_shot:
            f['_range'] = by_shot[f['shot']]
    findings = finish(res, findings, T)

    # ---- sheet and files
    res['sheets'], left = [], 0
    if not args.no_sheet:
        def grab(idx, cell, crop):
            idx = [i for i in idx if i is not None and 0 <= i < n]
            if not idx:
                return {}
            if files is not None:
                got = media.read_images(ff, [files[i] for i in idx], cell, 1, crop)
                return {i: g for i, g in zip(idx, got) if g is not None}
            got = list(media.read_video(ff, video, cell, 2, idx, crop))
            return {i: g.copy() for i, g in zip(sorted(set(idx)), got)}
        review = sum(1 for f in findings if f['severity'] == 'review')
        title = 'QC %s  %s  %d FRAMES  %d SHOTS  %d TO REVIEW' % (args.use, res['name'], n, len(shots), review)
        lines = ['%s %s%s: %s' % (f['id'], f['kind'].replace('_', ' '), ' (%s)' % f['master'] if f.get('master') else '', f['why'])
                 for f in findings if f['severity'] == 'review' and f['kind'] in TEXT_ONLY]

        def grab_master(name, idx, cell):
            idx = sorted({i for i in idx if i is not None and i >= 0})
            return {i: g.copy() for i, g in zip(idx, media.read_video(ff, paths[name], cell, 2, idx))} if name in paths and idx else {}
        res['sheets'], left = make_sheet(ff, str(out), title, lines, findings, grab, size, sound, cuts, fps, args.sheet_max, grab_master)
    for f in findings:
        f.pop('_total', None)
        f.pop('_range', None)
    res['findings'] = findings
    res.update(frames=n, shots=len(shots), review=sum(1 for f in findings if f['severity'] == 'review'),
               information=sum(1 for f in findings if f['severity'] != 'review'), sheet=(res['sheets'] or [None])[0])
    res['not_on_sheet'] = left
    res['seconds'] = round(time.time() - t0, 1)
    Path(out, 'qc.json').write_text(json.dumps(res, indent=1, default=float) + '\n')
    write_report(str(out), res)
    review = sum(1 for f in findings if f['severity'] == 'review')
    print('qc %s %s: %d frames, %d shots, %d to review, %d for information, %.0f s -> %s' % (
        args.use, res['name'], n, len(shots), review, len(findings) - review, res['seconds'], out / 'qc.json'))
    return res


def thresholds(args):
    T = dict(DEFAULTS)
    # a film's or a scene's own values: --config FILE, else the config.json of the run the pictures belong to
    conf = args.config or {'film': Path(args.source, '..', 'config.json'), 'scene': Path(args.source, 'config.json')}.get(args.use)
    try:
        d = json.loads(Path(conf).read_text()) if conf and Path(conf).is_file() else {}
    except (OSError, ValueError) as e:
        if args.config:
            raise SystemExit('qc: cannot read %s: %r' % (conf, e))
        d = {}
    if isinstance(d, dict) and d.get('master_peak') in ('report', 'fix'):
        # the run measures the true peak of its masters against a ceiling (deliver.py): the check names a master over it
        try:
            T['ceiling_dbtp'] = float(d.get('master_ceiling_dbtp', -1.0))
        except (TypeError, ValueError):
            pass
    if isinstance(d, dict) and isinstance(d.get('qc_set'), dict):
        d = d['qc_set']
    elif not args.config:                               # a run's config without the key says nothing about thresholds
        d = {}
    kinds = dict({k: type(v) for k, v in DEFAULTS.items()}, **OPTIONAL)
    for k, v in (d.items() if isinstance(d, dict) else ()):
        if k in kinds and isinstance(v, (int, float)) and not isinstance(v, bool):
            T[k] = kinds[k](v)
    for kv in args.set or []:
        k, _, v = kv.partition('=')
        if k not in kinds:
            raise SystemExit('qc: unknown threshold %s (known: %s)' % (k, ', '.join(sorted(kinds))))
        T[k] = kinds[k](float(v))
    return T


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('use', choices=('shot', 'scene', 'film'))
    ap.add_argument('source')
    ap.add_argument('out')
    ap.add_argument('--set', action='append', metavar='NAME=VALUE')
    ap.add_argument('--config')
    ap.add_argument('--jobs', type=int, default=0)
    ap.add_argument('--fps', type=float)
    ap.add_argument('--name')
    ap.add_argument('--ffmpeg')
    ap.add_argument('--features')
    ap.add_argument('--cuts', choices=('auto', 'none'), default='none')
    ap.add_argument('--sheet-max', type=int, default=40)
    ap.add_argument('--no-sheet', action='store_true')
    ap.add_argument('--picture-only', action='store_true')
    ap.add_argument('--plan', help='scene: the farm plan, when it is not RUN/farm/plan.json')
    ap.add_argument('--frames', help='scene: the folder of the farm frames, when it is not RUN/farm/out')
    ap.add_argument('--contracts', help='scene: contracts.json (for the frame rate), when it is not RUN/hand/contracts.json')
    args = ap.parse_args(argv)
    if args.jobs < 1:                                   # as many as this process may use, four at most
        try:
            args.jobs = max(1, min(4, len(os.sched_getaffinity(0))))
        except (AttributeError, OSError):
            args.jobs = 2
    run(args, thresholds(args))
    return 0


if __name__ == '__main__':
    sys.exit(main())
