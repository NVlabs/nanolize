# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The reel of a long take: the whole shot as a small film, and the one plan of what a lock proves along its length.

    blender -b --disable-autoexec out/scene_s1.blend -t 8 -P ~/kit/reel.py -- --shot S1 [--minutes 3] [--every K]
                                                                               [--width 480] [--samples N]

Why. A shot of five seconds is known from its first, middle and last frame and a strip of four moments. A shot of
thirty or forty seconds is not: a crane that lifts a load across a yard, a pendulum that is followed until it comes
to rest, a pianist's hands through a whole phrase, a storm that builds on a window. Between two stills ten seconds
apart the subject can leave the frame, the light can break, the picture can stand still for five seconds, and
nobody sees it before the farm has rendered a thousand frames. So such a shot (a "long take": `take.from` frames or
more in contracts.json, which the scheduler writes there from its config key `take_from`) is rendered once, small,
over its whole length, before anybody decides about it: by the lock of every version, and by a session on its own
work with the command above (run `build.py --shot S1 --save` first: the reel is made from the saved file).

What it renders. Every k-th frame of the shot from frame 1 on, and the last frame, WIDTH pixels wide (480), with
the motion blur the shot will have (the rule of kit/shutter.py is applied as the lock applies it: this is the film,
not a still), inside a wall time: `--minutes` when given, else 3 minutes. The lock calls it with `--task`: what is
left of the clock of the task it runs in (the node writes it to the work folder: a lock's reel takes what the lock's
check left, and the lock's clock is the config's `lock_min` plus `reel_min`).
It chooses the samples and k itself and says what it chose. Two test frames at 16 samples give what a frame costs:
the first builds the scene, the second is one more frame. A frame costs a part that every frame pays whatever its
samples (on a heavy scene nearly all of it) and a part per sample, which the lock's check measured (check.json;
without it a frame is taken to cost in proportion to its samples). k is the smallest of 4, 8, 16 ... and the
coarsest allowed that fits the time at 16 samples; the samples are then the most of 64, 48, 32, 24, 16 that still
fit. The program prints at once what every k would need in minutes (`REEL needs`). The
frames are rendered coarse to fine (the coarsest k first, then the frames between, and so on), and a finer pass is
kept only when all of it was rendered in time, so the reel is even over the whole shot whenever its time ends and
every frame of it has the same samples. `--every K`: start from this k instead of 4. `--samples N`: these samples.
A reel is never coarser than one picture a second (and has twelve pictures at least). Where even that does not fit
the time, there is no reel: the program says so right after its two test frames, with the minutes the coarsest reel
would need and the key to raise (`reel_min`), exits with an error, and writes no reel.json. The time is a real
limit: a guard stops the program when it is over, whatever it is doing, and what is there then is no reel either.
A file whose timeline binds another camera somewhere inside the shot has no reel either (the farm would stop there).

What it writes, all under out/check/ beside the saved file (interface 4 of the harness). For a finished
file mounted read-only, --out DIR uses the settings saved in that file and writes under DIR/check/.
  reel/f0001.jpg ...   the frames that were rendered; the name carries the frame number in the shot
  reel.mp4             the film of them at the shot's speed and exactly the shot's length (a frame is held until
                       the next one that was rendered)
  reel.json            written last: {"frames": [...], "every": k, "size": [w, h], "seconds_per_frame": s,
                       "samples": n} and more: shot, length, fps, resolution (of the shot), shutter (0: no motion
                       blur) and shutter_why, sheets (which frames are on which sheet, and its size), film, sha256
                       (the SHA-256 of every file named here, by its path under check/), asked, chose, test,
                       wall_s, cut_short, clock (where its time came from), minutes (what it had), needs
                       (minutes a reel of every k-th frame would need here, by k). seconds_per_frame is what one frame of the reel cost to render (seek,
                       render and write: wall seconds, the mean over the reel), not how long it is shown.
  reel/sheet.jpg       twelve moments of the whole shot on one sheet, rows of four in reading order, each with its
                       frame number in the corner: what a judge is shown of the shot's length
  reel/part1.jpg ...   the same for the shot in up to three consecutive parts, twelve pictures each (only where the
                       reel has more than twelve frames): what a session looks at
  reel/pair.jpg        only at a lock (where check/mid_small.jpg exists): that middle still with the sheet under it,
                       one picture for the judges who compare two versions frame by frame
A reel samples the shot. It shows what happens when; it cannot show that motion is smooth from one frame to the
next (a wobble of four turns a second is invisible at every 24th frame). Nothing here says otherwise.

The first part of this file is plain Python without Blender: which frames a lock proves and times along a long
take, which frames a reel has, what is on its sheets and what a valid reel.json says. kit/shotcheck.py uses it
inside Blender; take.py (the scheduler's side and the evidence check) loads this same file, so the two sides
cannot disagree.
"""
import hashlib
import json
import math
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.pycache_prefix = '/dev/null'
sys.dont_write_bytecode = True

TAKE_FROM = 240            # frames from which a shot is a long take when the config says nothing (ten seconds)
MIN_FROM = 12              # the smallest threshold a config may give: under it the plan below has too few distinct frames
LIMIT = 999                # frames a shot can have: the farm names a frame (shot number) * 1000 + frame
WIDTH = 480                # width of a reel frame
MINUTES = 3.0              # the stated time when none is given
TEST_SAMPLES = 16
SAMPLES = (64, 48, 32, 24, 16)
GOAL_FPS = 6.0             # pictures a second of film that the samples are chosen to leave room for
COLS, TILES = 4, 12        # a sheet: rows of four, twelve pictures
STRIP_COLS = 3             # the lock's sharp strip of a long take: rows of three
PARTS = 3                  # sheets that each show one consecutive part of the shot, at most
MORE = 4                   # full-size stills of a long take's lock beyond its first, middle and last frame, at most (see more)
MID_WIDTH = 1600           # the width of the lock's reduced middle still (check/mid_small.jpg)
REEL_MIN = (1, 120)        # the minutes the config's `reel_min` may be: take.check_cfg refuses any other, and no advice here names one
FF_VIDEO = 'scale=in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv'
FF_TAGS = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv']


# ---------------------------------------------------------------- plain Python: the plan
def start(con):
    """From how many frames a shot of this contract is a long take, or None when the contract knows none (the
    scheduler writes `"take": {"from": N}` into contracts.json only where a shot is one)."""
    t = (con or {}).get('take') if isinstance(con, dict) else None
    v = t.get('from') if isinstance(t, dict) else None
    return v if type(v) is int and v >= MIN_FROM else None


def grid(n):
    """The frames at which the lock of a long take renders a sharp still and checks the camera: five to nine places,
    evenly over the shot, the first, the middle and the last frame among them (about one every five seconds)."""
    n = int(n)
    parts = min(8, max(4, 2 * int(math.ceil((n - 1) / 240.0))))
    return sorted({1 + (j * (n - 1)) // parts for j in range(parts + 1)})


def more(n, shot):
    """([frames], [targets left out]). The lock looks closely at three frames: the first, the middle, the last. In
    forty seconds a thing can come and go between them. What the contract wants looked at during a `window` of
    frames (a target of the shot: the optional field `targets` of contracts.json, [{..., "window": [a, b]}]) gets
    one full-size still inside its window, at the middle of it, unless one of the three frames or a still chosen for
    an earlier target already lies inside. MORE at most: a full frame costs up to the shot's whole time limit. The
    targets beyond that are returned by their place in the list, and have no still in their window."""
    have, left = [1, (1 + n) // 2, n], []
    for i, t in enumerate((shot.get('targets') or []) if isinstance(shot, dict) else []):
        w = t.get('window') if isinstance(t, dict) else None
        w = [w, w] if type(w) is int else w
        if not (isinstance(w, list) and len(w) == 2 and all(type(x) is int for x in w) and 1 <= w[0] <= w[1] <= n):
            continue                                    # no window, or none that lies in the shot: the whole shot is meant
        if any(w[0] <= f <= w[1] for f in have):
            continue
        if len(have) - 3 < MORE:
            have.append((w[0] + w[1]) // 2)
        else:
            left.append(i)
    return sorted(have[3:]), left


def plan(n, con, sid=None):
    """None for a shot that is no long take. Else the one plan that the lock, the evidence check and the judges'
    texts share: `grid` (the sharp stills and the places of the rule checks), `small` (the stills among them that are
    rendered small: all but the first, the middle and the last), `timed` (the frames that are timed as the farm
    renders them: the price of the shot is their mean), and for the shot named by sid `more` (frames of full-size
    stills inside the windows of its targets) and `left` (the targets that got none), see more()."""
    first = start(con)
    n = int(n)
    if first is None or n < first:
        return None
    g, mid = grid(n), (1 + n) // 2
    shot = [s for s in con.get('shots') or [] if isinstance(s, dict) and str(s.get('id')).upper() == str(sid).upper()] if sid else []
    extra, left = more(n, shot[0]) if shot else ([], [])
    return dict(n=n, start=first, grid=g, mid=mid, timed=[1, mid, n], small=[f for f in g if f not in (1, mid, n)], more=extra, left=left)


def camera_frames(n, con, sid=None):
    """The frames at which a shot's camera is read: the grid of a long take, else the first, the middle and the last
    frame. A build that reports a camera's path (kit/build.py; the scheduler writes the zone of a chosen camera
    from it) and the lock that checks the camera against that zone (kit/shotcheck.py) both ask here, so a contract
    is checked at the instants it was written from. Written from three and checked at nine, the box of a path that
    winds between its ends does not hold the path, and every version of the shot fails a rule nobody broke."""
    p, n = plan(n, con, sid), int(n)
    return list(p['grid']) if p else [1, (1 + n) // 2, n]


def stills(p):
    """[(frame, by how much its still is reduced)] of a long take's lock, as kit/shotcheck.py renders them."""
    return [(1, 2), (p['mid'], 1), (p['n'], 2)] + [(f, 4) for f in p['small']] + [(f, 1) for f in p['more']]


def still_name(p, f):
    return ('proof_f%03d.png' if f in (1, p['mid'], p['n']) else 'small_f%03d.png') % f


def thumb(w, h, width):
    """The size ffmpeg's scale=WIDTH:-2 gives a w x h picture (as evidence.thumbnail)."""
    return width, 2 * ((width * h + w) // (2 * w))


def strip_tile(w, h):
    q = max(2, w // 4)
    return q, thumb(w // 4, h // 4, q)[1]


def strip_size(p, w, h):
    """The size of check/strip.png of a long take: its stills in rows of three, each a quarter of the frame wide."""
    q, th = strip_tile(w, h)
    return STRIP_COLS * q, -(-len(p['grid']) // STRIP_COLS) * th


def max_every(n, fps=24.0):
    """The coarsest reel that still is one: a picture a second at least, and twelve pictures over the shot."""
    return max(1, min(int(round(float(fps))), (int(n) - 1) // (TILES - 1)))


def reel_frames(n, every):
    """The frames of a reel: every k-th from frame 1 on, and the last frame."""
    n = int(n)
    out = list(range(1, n + 1, max(1, int(every))))
    return out if out[-1] == n else out + [n]


def spread(items, count):
    """`count` of the items, evenly over the list, the first and the last among them (all of them when there are fewer)."""
    m = len(items)
    if m <= count:
        return list(items)
    return [items[(i * (m - 1) + (count - 1) // 2) // (count - 1)] for i in range(count)]


def frame_size(rx, ry, width=WIDTH):
    """The size of a reel frame of a shot that is rx x ry: `width` wide (never wider than the shot), both sides even."""
    w = max(16, min(int(width), int(rx)) // 2 * 2)
    return [w, max(2, int(round(w * float(ry) / float(rx) / 2.0)) * 2)]


def mid_size(rx, ry):
    """The size of check/mid_small.jpg of a shot that is rx x ry."""
    return list(thumb(int(rx), int(ry), min(MID_WIDTH, int(rx))))


def tile_size(rx, ry, reel_w):
    """The size of one picture on a sheet: as the reel has it, and never wider than a quarter of the lock's reduced
    middle still, so that a sheet fits under that still (pair.jpg) and into a judge's message unreduced."""
    tw = max(2, min(int(reel_w), mid_size(rx, ry)[0] // COLS))
    return [tw, max(2, int(round(tw * float(ry) / float(rx))))]


def sheets_of(frames, rx, ry, reel_w, pair):
    """Every sheet of a reel with these frames: {file name under check/reel/: {frames, size, tile}}."""
    tw, th = tile_size(rx, ry, reel_w)
    out, frames = {}, list(frames)

    def one(name, picked, top=0):
        out[name] = dict(frames=picked, size=[COLS * tw, -(-len(picked) // COLS) * th + top], tile=[tw, th])
    one('sheet.jpg', spread(frames, TILES))
    if len(frames) > TILES:
        parts = min(PARTS, -(-len(frames) // TILES))
        for i in range(parts):
            one('part%d.jpg' % (i + 1), spread(frames[len(frames) * i // parts:len(frames) * (i + 1) // parts], TILES))
    if pair:
        mw, mh = mid_size(rx, ry)
        ptw = max(2, mw // COLS)
        pth = max(2, int(round(ptw * float(ry) / float(rx))))
        picked = spread(frames, TILES)
        out['pair.jpg'] = dict(frames=picked, size=[mw, mh + -(-len(picked) // COLS) * pth], tile=[ptw, pth], top=[mw, mh])
    return out


def problems(m, n, rx, ry, pair):
    """What is wrong with a reel.json for a shot of n frames at rx x ry (pair: a lock's reel, which has pair.jpg):
    a list of sentences, empty for a manifest that describes a whole reel. The files themselves are checked by
    whoever has them (their digests, that they decode): this is what both sides can say from the text alone."""
    bad = []

    def need(ok, what):
        if not ok:
            bad.append(what)
    try:
        num = lambda v: type(v) in (int, float) and math.isfinite(v)
        need(m.get('length') == n, 'the reel is of a shot of %s frames, not %d' % (m.get('length'), n))
        k, fps = m.get('every'), m.get('fps')
        need(num(fps) and fps > 0, 'no frame rate')
        need(type(k) is int and 1 <= k <= max_every(n, fps if num(fps) and fps > 0 else 24.0),
             'every %s: a reel has a picture a second at least, and twelve over the shot' % k)
        need(type(k) is int and k >= 1 and m.get('frames') == reel_frames(n, k), 'the frames are not every %s-th frame and the last' % k)
        size = m.get('size')
        need(isinstance(size, list) and len(size) == 2 and all(type(x) is int for x in size) and size == frame_size(rx, ry, size[0])
             and size[0] >= 16, 'the size of the frames does not fit a shot of %d x %d' % (rx, ry))
        need(m.get('resolution') == [rx, ry], 'the reel is of a shot of another resolution')
        need(type(m.get('samples')) is int and m['samples'] >= 1, 'no sample count')
        need(num(m.get('seconds_per_frame')) and m['seconds_per_frame'] > 0, 'no render time')
        need(num(m.get('shutter')) and 0 <= m['shutter'] <= 2, 'no shutter')
        film = m.get('film')
        need(isinstance(film, dict) and film.get('file') == 'reel.mp4' and film.get('frames') == n, 'the film has not the length of the shot')
        if not bad:
            want = sheets_of(m['frames'], rx, ry, size[0], pair)
            need(m.get('sheets') == want, 'the sheets are not the ones of this reel')
            names = ['reel/f%04d.jpg' % f for f in m['frames']] + ['reel/' + s for s in want] + ['reel.mp4']
            sha = m.get('sha256')
            need(isinstance(sha, dict) and sorted(sha) == sorted(names) and all(isinstance(v, str) and len(v) == 64 for v in sha.values()),
                 'the list of SHA-256 is not that of the reel\'s files')
    except (TypeError, ValueError, KeyError, AttributeError, IndexError) as e:
        bad.append('reel.json cannot be read as a reel: %r' % (e,))
    return bad


def nth(k):
    return 'every frame' if k == 1 else 'every %d%s frame' % (k, 'th' if 10 < k % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(k % 10, 'th'))


# ---------------------------------------------------------------- pictures (numpy and ffmpeg; no Blender needed)
FONT = {'0': '111101101101111', '1': '010110010010111', '2': '111001111100111', '3': '111001111001111', '4': '101101111001001',
        '5': '111100111001111', '6': '111100111101111', '7': '111001010010010', '8': '111101111101111', '9': '111101111001111'}


def digest(path):
    h = hashlib.sha256()
    with open(str(path), 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read_rgb(path, size, ffmpeg):
    """A picture file at this size as uint8 [h, w, 3]."""
    import numpy as np
    w, h = size
    p = subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-i', str(path), '-vf', 'scale=%d:%d:flags=lanczos' % (w, h), '-frames:v', '1',
                        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=120)
    if p.returncode or len(p.stdout) != w * h * 3:
        raise RuntimeError('cannot read %s: %s' % (path, p.stderr.decode(errors='replace')[-200:]))
    return np.frombuffer(p.stdout, np.uint8).reshape(h, w, 3).copy()


def write_picture(path, rgb, ffmpeg):
    """uint8 [h, w, 3] as a .jpg (high quality, no chroma reduction: frame numbers stay readable) or a .png."""
    import numpy as np
    h, w = rgb.shape[:2]
    kind = ['-c:v', 'png', '-f', 'image2'] if str(path).endswith('.png') else ['-pix_fmt', 'yuvj444p', '-q:v', '2', '-f', 'mjpeg']
    p = subprocess.run([ffmpeg, '-y', '-v', 'error', '-nostdin', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (w, h), '-i', '-',
                        '-frames:v', '1'] + kind + [str(path)], input=np.ascontiguousarray(rgb).tobytes(), capture_output=True, timeout=120)
    if p.returncode or not Path(str(path)).is_file():
        raise RuntimeError('cannot write %s: %s' % (path, p.stderr.decode(errors='replace')[-200:]))


def stamp(img, text):
    """The frame number in the top left corner of a picture: white digits on black, large enough to read on a sheet."""
    s = max(1, img.shape[0] // 45)
    hh, ww = 7 * s, len(text) * 4 * s + s
    if hh >= img.shape[0] or ww >= img.shape[1]:
        return
    img[:hh, :ww] = 0
    for i, ch in enumerate(text):
        bits = FONT.get(ch)
        for k in range(15 if bits else 0):
            if bits[k] == '1':
                y, x = s + (k // 3) * s, s + i * 4 * s + (k % 3) * s
                img[y:y + s, x:x + s] = 255


def make_sheet(path, files, numbers, tile, cols, ffmpeg, top=None):
    """One sheet: these picture files in rows of `cols`, each `tile` large and stamped with its number. top: (file,
    [w, h]) of a picture that is put above the rows, unstamped. Returns [width, height]."""
    import numpy as np
    tw, th = tile
    rows = -(-len(files) // cols)
    W, y0 = cols * tw, 0
    if top is not None:
        W, y0 = max(W, top[1][0]), top[1][1]
    img = np.zeros((y0 + rows * th, W, 3), np.uint8)
    if top is not None:
        img[:y0, :top[1][0]] = read_rgb(top[0], top[1], ffmpeg)
    for i, (f, num) in enumerate(zip(files, numbers)):
        one = read_rgb(f, (tw, th), ffmpeg)
        stamp(one, str(num))
        y, x = y0 + (i // cols) * th, (i % cols) * tw
        img[y:y + th, x:x + tw] = one
    write_picture(path, img, ffmpeg)
    return [W, y0 + rows * th]


def make_film(folder, frames, n, fps, dest, ffmpeg, timeout):
    """reel.mp4: the frames at the shot's speed, each held until the next one that was rendered: exactly n frames.
    Every picture goes down the pipe as often as it is shown, so the hold of the last ones is exact too."""
    data = []
    for i, f in enumerate(frames):
        hold = (frames[i + 1] if i + 1 < len(frames) else n + 1) - f
        data.append(Path(folder, 'f%04d.jpg' % f).read_bytes() * hold)
    rate = str(int(round(fps)))
    cmd = [ffmpeg, '-y', '-nostdin', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', rate, '-c:v', 'mjpeg', '-i', '-',
           '-vf', FF_VIDEO, '-r', rate, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p'] + FF_TAGS + [
           '-movflags', '+faststart', str(dest)]
    p = subprocess.run(cmd, input=b''.join(data), capture_output=True, timeout=max(10, timeout))
    if p.returncode or not Path(str(dest)).is_file():
        raise RuntimeError('ffmpeg: ' + p.stderr.decode(errors='replace')[-300:])
    return film_frames(dest, ffmpeg, timeout)


def film_frames(path, ffmpeg, timeout=120):
    """How many pictures a film file holds (its packets are counted, nothing is decoded)."""
    p = subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-i', str(path), '-map', '0:v:0', '-c', 'copy', '-f', 'framecrc', '-'],
                       capture_output=True, timeout=max(10, timeout))
    if p.returncode:
        raise RuntimeError('ffmpeg: ' + p.stderr.decode(errors='replace')[-300:])
    return sum(1 for line in p.stdout.decode(errors='replace').split('\n') if line.strip() and not line.startswith('#'))


# ---------------------------------------------------------------- the lock of a long take (called by kit/shotcheck.py)
def sharp_strip(ck, p, rx, ry, ffmpeg):
    """check/strip.png of a long take: the sharp stills of its grid in rows of three, each with its frame number.
    Returns the entry of the lock's proof list."""
    make_sheet(Path(ck) / 'strip.png', [Path(ck) / still_name(p, f) for f in p['grid']], p['grid'], strip_tile(rx, ry), STRIP_COLS, ffmpeg)
    return dict(frames=p['grid'])


def proof_name(f, pct):
    return ('proof_f%03d.png' if pct >= 50 else 'small_f%03d.png') % f


def still(sc, cam, f, pct, path, limit):
    """The shared render of a sharp proof. Its caller switches the shutter off."""
    import bpy
    sc.frame_set(f)
    if not cam or sc.camera != cam:
        raise RuntimeError('camera changed at frame %d' % f)
    sc.render.resolution_percentage = pct
    # A reduced proof gets the time that gives it the same samples per pixel as the full frame.
    sc.cycles.time_limit = max(limit * (pct / 100.0) ** 2, 8) if limit else 0
    sc.update_tag()
    sc.render.filepath = str(path)
    t = time.time()
    if 'FINISHED' not in bpy.ops.render.render(write_still=True):
        raise RuntimeError('frame %d did not render' % f)
    return time.time() - t


def timed_frame(sc, cam, f):
    import bpy
    sc.render.resolution_percentage = 100
    sc.frame_set(f)
    if not cam or sc.camera != cam:
        raise RuntimeError('camera changed at frame %d' % f)
    sc.update_tag()
    t = time.time()
    if 'FINISHED' in bpy.ops.render.render(write_still=False):
        return time.time() - t


def time_take(R, p, sc, cam, timed=None):
    """The first, the middle and the last frame of a long take, each timed as the farm will render it: full size,
    the samples and the time limit of the saved file, its motion blur. Nothing is written and nobody is shown them.
    The middle one is the lock's own `farm_frame` where that was rendered so. The record `take` of the lock's
    report: the grid, what each of the three cost, and their mean, which is what the farm of this shot is priced
    from (one middle frame says little about forty seconds). Unlike `farm_frame` this is no advice: a long take
    whose three frames could not be timed has no lock."""
    rec = dict(frames=p['n'], grid=p['grid'], timed=[])
    if p['more'] or p['left']:                          # full-size stills inside the windows of the shot's targets (more)
        rec.update(more=p['more'], left=p['left'])
    R['take'] = rec
    ff = R.get('farm_frame') or {}
    try:
        for f in p['timed']:
            if f == p['mid'] and ff.get('by') in ('frame', 'still') and ff.get('seconds'):
                rec['timed'].append(dict(frame=f, seconds=float(ff['seconds']), by=ff['by']))
                continue
            elapsed = timed_frame(sc, cam, f) if timed is None else timed[f]
            if elapsed is None:
                raise RuntimeError('frame %d did not render' % f)
            rec['timed'].append(dict(frame=f, seconds=max(0.01, round(elapsed, 2)), by='frame'))
        got = [x['seconds'] for x in rec['timed']]
        rec.update(mean_s=round(sum(got) / len(got), 2), min_s=round(min(got), 2), max_s=round(max(got), 2))
    except Exception as e:
        R['errors'].append('take timing: ' + str(e)[-300:])


# ---------------------------------------------------------------- every frame, without a render
WALK_S = 90.0              # the most seconds the walk through every frame takes at a lock
WALK_THINGS = 24           # the most objects of the shot's targets it follows, besides the camera


def odd_steps(path):
    """What a camera or a thing does not do inside one unbroken shot, found in its positions at every frame (path:
    one (x, y, z) per frame, from frame 1 on). `pop`: one step more than eight times the usual step around it (the
    four before and the four after), as when a key is missing or a constraint lets go for a frame. `freeze`: six
    frames or more without any movement between frames that move, as when a baked motion has a hole. A thing that
    starts, stops, turns round or is hit is neither, and a thing that never moves is neither. Returns
    [dict(frame, what, ...)]: where to look, no verdict; the reel shows every k-th frame and can miss both."""
    if len(path) < 12:
        return []
    d = [math.dist(path[i], path[i + 1]) for i in range(len(path) - 1)]      # d[i]: the step into frame i + 2
    lo, hi = [min(q[k] for q in path) for k in range(3)], [max(q[k] for q in path) for k in range(3)]
    tiny = 1e-5 * math.dist(lo, hi)                     # below this a step is no movement (numbers, not motion)
    if tiny <= 0:
        return []
    out = []
    for i, x in enumerate(d):
        near = sorted(d[max(0, i - 4):i] + d[i + 1:i + 5])
        usual = near[len(near) // 2]
        if x > 50 * tiny and x > 8 * max(usual, tiny):
            out.append(dict(frame=i + 2, what='pop', step=round(x, 5), usual=round(usual, 5)))
    run = 0
    for i, x in enumerate(d):
        if x <= tiny:
            run += 1
            continue
        if run >= 6 and any(y > tiny for y in d[:i - run]):
            out.append(dict(frame=i - run + 1, what='freeze', frames=run + 1))
        run = 0
    return sorted(out, key=lambda r: r['frame'])


def walk_range(sc, names, first, last, stop):
    """Positions over one inclusive range. A step can cross a boundary, so only the joined paths are measured."""
    from mathutils import Vector
    cam, ahead = sc.camera, Vector((0.0, 0.0, -1.0))
    things = [sc.objects[name] for name in names]
    paths = {'the camera': [], "the camera's aim": []}
    paths.update({name: [] for name in names})
    for f in range(first, last + 1):
        if time.time() > stop:
            break
        sc.frame_set(f)
        paths['the camera'].append(tuple(cam.matrix_world.translation))
        paths["the camera's aim"].append(tuple(cam.matrix_world @ ahead))
        for o in things:
            paths[o.name].append(tuple(o.matrix_world.translation))
    return paths


def walk(R, p, sc, con, sid, seconds=WALK_S, batch=None):
    """The lock of a long take steps through every frame once, without rendering, and writes down where the camera
    is and looks, and where the shot's own objects are (names that begin with the shot's id or with a target's `part`).
    odd_steps of each path go into the lock's report (take.walk.found): the frames between the reel's pictures that
    nothing else has seen. It takes WALK_S seconds at most and says how far it came. This is advice, like
    `farm_frame`: whatever goes wrong here is written down, and the lock goes on."""
    try:
        cam, t0, keep = sc.camera, time.time(), sc.frame_current
        shot = [s for s in con['shots'] if str(s['id']).upper() == sid][0]
        parts = sorted({str(t['part']).upper() for t in shot.get('targets') or [] if isinstance(t, dict) and t.get('part')} | {sid.upper() + '_'})
        names = [o.name for o in sc.objects if o != cam and any(o.name.upper().startswith(q) for q in parts)][:WALK_THINGS]
        if batch is None:
            paths = walk_range(sc, names, 1, p['n'], t0 + seconds)
        else:
            paths = batch.paths(names, p['n'], t0 + seconds)
        sc.frame_set(keep)
        last = len(paths['the camera'])
        found = sorted((dict(r, thing=name) for name, path in paths.items() for r in odd_steps(path)), key=lambda r: (r['frame'], r['thing']))
        R['take']['walk'] = dict(frames=last, of=p['n'], seconds=round(time.time() - t0, 1), things=names,
                                 found=found[:40], more=max(0, len(found) - 40))
        print('TAKE WALK: %d of %d frames in %.1f s, the camera and %d objects of the targets; %d places to look at%s' % (
            last, p['n'], time.time() - t0, len(names), len(found),
            ': ' + '; '.join('frame %d %s %s' % (r['frame'], r['thing'], r['what']) for r in found[:8]) if found else ''), flush=True)
    except Exception as e:
        R.setdefault('take', {})['walk'] = dict(error=str(e)[-300:])
        print('TAKE WALK: not done:', str(e)[-300:], flush=True)


# ---------------------------------------------------------------- what fits the time (no Blender needed)
def strides(n, fps, every=0):
    """The steps a reel of this shot may have, finest first: the one that is wanted (`every`, else about six pictures
    a second), its doublings, and the coarsest a reel may be."""
    kmax = max_every(n, fps)
    out = [min(kmax, every or max(1, int(round(fps / GOAL_FPS))))]
    while out[-1] * 2 <= kmax:
        out.append(out[-1] * 2)
    if out[-1] != kmax:
        out.append(kmax)
    return out


def choose(n, fps, left, cold, warm, per=None, every=0, samples=0, devices=1):
    """The reel that fits `left` seconds, from what its test frames cost: `cold` the first render (it builds the
    scene), `warm` one more frame at TEST_SAMPLES samples, `per` the seconds one sample costs at the reel's size
    (from the lock's own timing; None: not known, then a frame is taken to cost in proportion to its samples, which
    only errs towards fewer samples). A frame costs a part that every frame pays, whatever its samples (the scene
    moves on: on a heavy scene nearly all of it), and a part per sample. A queue can do up to `devices` pictures
    together, counting the one that renders the probes. The finest step that fits is taken first,
    then the most samples that still fit it. Where even the coarsest reel at the fewest samples does not fit, this
    says so (fits False) with the seconds it would need: nothing is rendered in vain."""
    per = warm / TEST_SAMPLES if per is None else min(max(0.0, float(per)), warm / TEST_SAMPLES)
    fixed = max(0.0, warm - per * TEST_SAMPLES)
    ks = strides(n, fps, every)
    least = samples or SAMPLES[-1]

    def need(k, s, margin=1.15):
        again = cold if s != TEST_SAMPLES else 0.0      # other samples: the scene is built once more
        return math.ceil(len(reel_frames(n, k)) / devices) * (fixed + per * s) * margin + again
    needs = {k: round(need(k, least), 1) for k in ks}
    out = dict(fixed=round(fixed, 3), per=round(per, 5), needs=needs, least=least)
    if need(ks[-1], least, 1.0) > left:
        return dict(out, fits=False, every=ks[-1], samples=least, cost=fixed + per * least, passes=[])
    target = next((k for k in ks if need(k, least) <= left), ks[-1])
    s = samples or next((x for x in SAMPLES if need(target, x) <= left), SAMPLES[-1])
    passes = [target]
    while passes[-1] * 2 in ks:                         # coarse to fine, each pass inside the next
        passes.append(passes[-1] * 2)
    return dict(out, fits=True, every=target, samples=s, cost=fixed + per * s, passes=passes[::-1])


def sample_cost(ck, small, full):
    """Seconds one sample costs at the reel's size, from the timing the lock's check wrote beside it (it measured
    the frame at full size at two sample counts); None where there is none."""
    try:
        per = float(json.loads((Path(ck) / 'check.json').read_text())['timing']['per_sample_s'])
        return per * small / float(full) if math.isfinite(per) and per > 0 else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def check_rest(timing, p):
    """Seconds the rest of a long take's check takes after its timing renders, from what those measured: every
    render pays the fixed part (the scene moves to another frame), and the sampling in proportion to its pixels.
    Counted: the three proofs (half, full, half size), a small still at the other places of the grid, the full
    stills inside target windows, the three timed frames, and two renders for the id passes."""
    fixed = float(timing['fixed_s'])
    part = max(0.0, float(timing['est_frame_s']) - fixed)
    renders = 3 + len(p['small']) + len(p['more']) + 3 + 2
    return renders * fixed + part * (0.25 + 1 + 0.25 + len(p['small']) / 16.0 + len(p['more']) + 3)


def stopped(out, step, measured, allowed, said):
    """A step that stops because the clock of its task cannot hold it leaves a receipt in the task's out/ folder
    (kit/receipt.py, from beside this file: take.py loads this file by its path, without the kit on its path). The
    node copies it into the record of the task's end, so the scheduler reads what stopped, and by how much."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location('c2v_kit_receipt', Path(__file__).resolve().parent / 'receipt.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.failed(out, step, 'clock', measured, allowed, 'minutes', said)
    except Exception as e:                              # a kit without receipt.py: the step stops as it did, with its sentence
        print('reel.py: no receipt written (%s)' % e, flush=True)


def is_lock(work):
    """Is this work folder a code task's (its ROLE says so)? The only code task that checks a long take is its lock,
    whose command renders the reel right after the check, in what the check left of the same clock (take.lock). A
    session that runs the check by hand has a role of its own, and no reel follows."""
    try:
        return (Path(work) / 'ROLE').read_text().strip() == 'code'
    except OSError:
        return False


def advice(more):
    """What a lock that is `more` minutes short says about the config. No value: the admissible ones depend on the
    run's other clocks, which the scheduler knows and names in the sentence of the wait (take.clock_stop)."""
    return ('The lock\'s clock is "lock_min" plus "reel_min" (the reel takes what the check leaves): raise them by %d together, '
            '"reel_min" to %d at most' % (more, REEL_MIN[1]))


def check_clock(timing, p, work, now=None, say=print, parallel=False):
    """Called by the lock's check of a long take right after its timing renders. Says what the rest of the check
    needs, and what the task's clock has left (the node writes it into the work folder). Where the clock cannot
    hold the rest, True: the check stops at once with the sentence that names the key, and no GPU time goes into
    stills of a lock that cannot end. Without a clock to read (a check run by hand), it only says the need.
    The reel that follows in a lock is not priced here: the timing renders are full pictures, each in a render
    session of its own, and a reel's picture can cost a fraction of their fixed part. The reel says what it needs
    after its two test frames (main)."""
    try:
        rest = check_rest(timing, p)
        if parallel:
            # Helpers can join after the check starts. Even with one for every picture there
            # is a full frame and the two serial ID passes. Only stop early on this lower estimate.
            rest = max(timing['fixed_s'], timing['est_frame_s']) + 2 * timing['fixed_s']
    except (KeyError, TypeError, ValueError):
        return False
    say(('LOCK needs at least ' if parallel else 'LOCK needs about ') +
        '%.1f more minutes for the check of this long take (%d renders of %.1f s before their first sample; '
        'the first render cost %s s)' % (rest / 60.0, 8 + len(p['small']) + len(p['more']), float(timing['fixed_s']), timing.get('first_render_s')))
    try:
        left = float((Path(work) / 'DEADLINE').read_text().strip()) - (time.time() if now is None else now)
    except (OSError, ValueError):
        return False
    lock = is_lock(work)
    if rest * 0.8 > left:
        said = ('LOCK CLOCK: the check of this long take does not fit its clock: it needs about %d more minutes and the task has %.1f. '
                'Raise "lock_min" in the run\'s config by %d or more, then repeat the lock. The check stops here'
                % (math.ceil(rest / 60.0), max(0.0, left) / 60.0, math.ceil((rest - left) / 60.0) + 1))
    else:
        return False
    say(said)
    if lock:
        stopped(Path(work) / 'out', 'check', rest / 60.0, max(0.0, left) / 60.0, said)
    return True


def clock(o, t0, work):
    """(when the reel must have ended, where that comes from). --minutes: so many, from the start of this process.
    --task (the lock): the clock of the task it runs in, which the node writes into the work folder (DEADLINE): the
    reel of a lock takes what the lock's check left of the task's time, so the time is no part of the command, and
    a lock can be given more of it without becoming another question. Else MINUTES: a session that renders a reel
    of its own never spends its whole clock on it by leaving the option out."""
    if o['minutes'] is not None:
        return t0 + 60.0 * o['minutes'], 'asked'
    if o.get('task'):
        try:
            end = float((Path(work) / 'DEADLINE').read_text().strip())
            if math.isfinite(end) and end > 0:
                return end - 15.0, 'task'
        except (OSError, ValueError):
            pass
    return t0 + 60.0 * MINUTES, 'default'


# ---------------------------------------------------------------- the reel itself (inside Blender)
def options(args):
    o = dict(sid=None, minutes=None, every=0, width=WIDTH, samples=0, task=False, out=None)
    kinds = {'--minutes': float, '--every': int, '--width': int, '--samples': int, '--out': str}
    i = 0
    try:
        while i < len(args):
            a = args[i]
            if a == '--shot':
                o['sid'] = args[i + 1].upper()
                i += 2
            elif a == '--task':                       # the lock's reel: its time is the task's clock (see clock)
                o['task'] = True
                i += 1
            elif a in kinds:
                o[a[2:]] = kinds[a](args[i + 1])
                i += 2
            elif not a.startswith('--') and o['sid'] is None:
                o['sid'] = a.upper()
                i += 1
            else:
                raise ValueError(a)
    except (ValueError, IndexError):
        raise SystemExit('reel.py: cannot read the options %s (see the head of ~/kit/reel.py)' % ' '.join(args))
    if o['minutes'] is not None and not (math.isfinite(o['minutes']) and o['minutes'] > 0):
        raise SystemExit('reel.py: --minutes is a positive number')
    if not o['sid'] or o['every'] < 0 or o['width'] < 16 or o['samples'] < 0:
        raise SystemExit('reel.py: give the shot (--shot S1) and positive numbers')
    return o


def started():
    """When this process began (seconds since 1970): the time a reel is given counts from there, so the opening of
    the file is inside it. Now, where the system does not say."""
    try:
        ticks = float(Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19])
        age = float(Path('/proc/uptime').read_text().split()[0]) - ticks / os.sysconf('SC_CLK_TCK')
        return time.time() - age if 0 <= age < 86400 else time.time()
    except (OSError, ValueError, IndexError):
        return time.time()


WATCH = ('import os, select, signal, sys\n'
         'r, _, _ = select.select([0], [], [], float(sys.argv[2]))\n'       # the pipe closes when the reel ends, however it ends
         'if not r:\n'
         '    os.kill(int(sys.argv[1]), signal.SIGKILL)\n')


TASK = {}                  # 'out': the out/ folder of the task whose clock this reel runs on (--task), once main() knows it


def watchdog(deadline):
    """The wall limit is real. A timer in this process ends it at the deadline with a sentence; a render that does
    not let Python run meanwhile is ended ten seconds later by a small process of its own, which goes away by itself
    as soon as this one has ended (it waits on a pipe that only this process holds). The reel of a task leaves the
    sentence as a receipt as well (stopped)."""
    def late():
        said = 'REEL ERROR: the time of the reel is over: there is no reel'
        print(said, flush=True)
        if TASK.get('out'):
            stopped(TASK['out'], 'reel', None, None, said)
        os._exit(4)
    timer = threading.Timer(max(1.0, deadline - time.time()), late)
    timer.daemon = True
    timer.start()
    try:
        if sys.executable and os.path.isfile(sys.executable):
            return subprocess.Popen([sys.executable, '-c', WATCH, str(os.getpid()), str(max(1.0, deadline + 10 - time.time()))],
                                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass
    return None


def unfit(need, had, what, table=''):
    """A reel that does not fit its time: the sentence, the receipt where the time is a task's clock, and the exit
    code. `need` minutes against the `had` it had. The sentence names a `reel_min` only when the config accepts that
    value; a larger need is said as minutes the lock's clock is short (see advice)."""
    how = ('Set "reel_min" in the run\'s config to %d or more%s' % (need, table) if need <= REEL_MIN[1] else
           'No "reel_min" the config accepts is enough alone%s. %s' % (table, advice(int(math.ceil(need - had)) + 1)))
    said = 'REEL ERROR: the reel does not fit its time: %s. %s, then repeat the lock; by hand: --minutes. There is no reel' % (what, how)
    print(said, flush=True)
    if TASK.get('out'):
        stopped(TASK['out'], 'reel', need, had, said)
    return 3


def clean(ck):
    """An earlier reel of this file: nothing of it stays beside the new one."""
    folder = Path(ck) / 'reel'
    folder.mkdir(parents=True, exist_ok=True)
    for p in list(folder.iterdir()) + [Path(ck) / 'reel.mp4', Path(ck) / 'reel.json']:
        if p.is_file() or p.is_symlink():
            p.unlink()


def camera_cut(sc, cam, n):
    # One camera from the first frame to the last. A marker that binds another one for a single frame falls between
    # the frames of any reel and stops the farm at that frame: the markers are read, which costs nothing. (A marker
    # whose camera is hidden from the render binds nothing, as in Blender.)
    cuts = sorted((m.frame, m.camera.name) for m in sc.timeline_markers
                  if m.camera is not None and not m.camera.hide_render and m.camera != cam and 1 < m.frame <= n)
    if cuts:
        return ('REEL ERROR: the camera changes inside the shot: a marker at frame %d binds %s, the shot begins on %s. '
                         'A shot is one camera; move it with keys. There is no reel' % (cuts[0][0], cuts[0][1], cam.name))


def setup_reel(sc, n, fps, w, h):
    """The lock and its workers use the same JPEG settings and the saved camera, shutter, exposure and seed."""
    r = sc.render
    sc.frame_start, sc.frame_end = 1, n
    r.fps, r.fps_base = int(round(fps)), 1.0
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.use_border = False
    r.use_crop_to_border = False
    r.image_settings.file_format = 'JPEG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.quality = 90
    sc.cycles.time_limit = 0


def fresh(sc, samples):
    # A kept render session does not always take a new sample count. The next render starts a fresh one.
    sc.cycles.samples = samples
    sc.render.use_persistent_data = False
    sc.render.use_persistent_data = True
    sc.update_tag()


def render(sc, cam, f, path):
    import bpy
    t = time.time()
    sc.frame_set(f)
    if sc.camera != cam:
        raise RuntimeError('the camera changes at frame %d' % f)
    sc.render.filepath = str(path)
    if 'FINISHED' not in bpy.ops.render.render(write_still=True) or not Path(str(path)).is_file():
        raise RuntimeError('frame %d did not render' % f)
    return time.time() - t


def next_cost(spent, cost, cold, samples):
    return sum(spent[-8:]) / len(spent[-8:]) if spent else cost + (cold if samples != TEST_SAMPLES else 0.0)


def main():
    import bpy
    t0 = started()
    o = options(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    # the work folder of the task: beside --out where that is given (a finished file is mounted read-only), else the file's
    deadline, by = clock(o, t0, Path(o['out']).resolve().parent if o.get('out') else Path(bpy.data.filepath).parent.parent if bpy.data.filepath else '.')
    had = round((deadline - t0) / 60.0, 1)              # the minutes this reel has, wherever they come from
    guard = watchdog(deadline)                          # (kept to the end: the guard goes when its pipe is let go)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cuda_setup
    import idpass
    import shutter as shutter_rule
    sid, ff = o['sid'], idpass.FFMPEG
    if not bpy.data.filepath:
        raise SystemExit('reel.py: open the saved shot: blender -b --disable-autoexec out/scene_s1.blend -P ~/kit/reel.py -- --shot S1')
    out = Path(o['out']).resolve() if o.get('out') else Path(bpy.data.filepath).parent
    ck, folder = out / 'check', out / 'check' / 'reel'
    clean(ck)
    TASK.clear()
    if by == 'task':                                    # a reel on a task's clock says in a receipt when that clock stops it
        TASK['out'] = out
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    sc.frame_set(1)
    cam = sc.camera
    if cam is None:
        raise SystemExit('reel.py: the scene has no camera')
    try:
        con = None if o.get('out') else json.loads((out / 'contracts.json').read_text())
        shot = [s for s in con['shots'] if str(s['id']).upper() == sid][0] if con else None
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        con, shot = None, None                          # no contract beside the file: the file as it is
    n = int(shot['frames']) if shot else int(sc.frame_end)
    rx, ry = [int(x) for x in con['resolution']] if con and con.get('resolution') else (r.resolution_x, r.resolution_y)
    fps = float(con.get('fps', 24)) if con else r.fps / r.fps_base
    if not 2 <= n <= LIMIT:
        raise SystemExit('reel.py: a shot of %d frames has no reel (2 to %d frames)' % (n, LIMIT))
    cut = camera_cut(sc, cam, n)
    if cut:
        raise SystemExit(cut)
    why = 'file'
    if con:                                             # the blur the film will have: the lock's rule, on this file
        why = shutter_rule.decide(sc, con, sid)['why']
    gpu = cuda_setup.enable_cuda(sc)
    w, h = frame_size(rx, ry, o['width'])
    setup_reel(sc, n, fps, w, h)
    # Leave time for the sheets, movie and digests, but never consume a short clock on this
    # estimate alone. The watchdog still enforces the end of the entire job.
    reserve = min(25.0 + n / 30.0, max(25.0, 0.4 * 60 * had))
    stop = deadline - 10.0 - reserve                    # no frame is started that would end after this

    # two test frames: the first builds the scene, the second is what one more frame costs
    batch, devices = None, 1
    if os.environ.get('BOX_PROOF') and o['task'] and not o.get('out'):
        import lockqueue
        batch = lockqueue.Controller(out, sid)
        batch.warm(len(reel_frames(n, strides(n, fps, o['every'])[0])))
    probe = folder / 'probe.jpg'
    fresh(sc, TEST_SAMPLES)
    cold = render(sc, cam, 1, probe)
    warm = render(sc, cam, n, probe)
    probe.unlink()
    if batch is not None:
        batch.probes(cold, warm)
        devices = batch.devices(stop)
    left = stop - time.time()
    plan_ = choose(n, fps, left, cold, warm, sample_cost(ck, w * h, rx * ry), o['every'], o['samples'], devices=devices)
    used = time.time() - t0 + reserve + 10.0            # what a reel takes besides its frames
    needs = {k: int(math.ceil((v + used) / 60.0)) for k, v in plan_['needs'].items()}
    said = ', '.join('%s %d' % (nth(k), needs[k]) for k in sorted(needs, reverse=True))
    print('REEL needs, in minutes at %d samples: %s. A picture costs %.2f s here, %.2f s of it before its first sample; '
          'the first one cost %.1f s' % (plan_['least'], said, warm, plan_['fixed'], cold), flush=True)
    if not plan_['fits']:
        # said at once, after the two test frames: no GPU time goes into a reel that cannot be finished
        return unfit(needs[plan_['every']], had, 'even the coarsest reel (%s, %d pictures at %d samples) needs about %d minutes and had %g'
                     % (nth(plan_['every']), len(reel_frames(n, plan_['every'])), plan_['samples'], needs[plan_['every']], had), ' (%s)' % said)
    samples, target, cost = plan_['samples'], plan_['every'], plan_['cost']
    chose = ('%d samples and %s: a test frame cost %.2f s at %d samples (%.2f s of it before the first sample; %.1f s for the '
             'first, which builds the scene), and %d frames of about %.2f s fit the %.1f minutes that were left' % (
                 samples, nth(target), warm, TEST_SAMPLES, plan_['fixed'], cold, len(reel_frames(n, target)), cost, left / 60.0))
    print('REEL chose ' + chose, flush=True)
    if samples != TEST_SAMPLES:
        fresh(sc, samples)
    c.time_limit = max(5.0, 6.0 * cost)                 # one frame far dearer than the test is cut short, not the reel
    made, spent, slow = {}, [], []

    def run(frames):
        """Render these frames. False when the time ends before the last of them."""
        if batch is not None:
            got = batch.pictures(frames, folder, sc, stop, cost)
            if got is None:
                return False
            if set(got) != set(frames):
                raise RuntimeError('the reel workers returned a different set of frames')
            made.update(got)
            spent.extend(got[f] for f in frames)
            slow.extend(f for f in frames if got[f] >= c.time_limit)
            return True
        for f in frames:
            est = next_cost(spent, cost, cold, samples)
            if time.time() + est * 1.05 > stop:
                return False
            made[f] = render(sc, cam, f, folder / ('f%04d.jpg' % f))
            spent.append(made[f])
            if made[f] >= c.time_limit:
                slow.append(f)
        return True

    every = None
    for k in plan_['passes']:                           # coarse to fine: whatever is finished covers the whole shot
        new = [f for f in reel_frames(n, k) if f not in made]
        if every is not None and batch is not None:
            devices = batch.devices(stop)
        if every is not None and sum(spent[-8:]) / len(spent[-8:]) * math.ceil(len(new) / devices) * 1.1 > stop - time.time():
            break                                       # the finer pass would not be finished: not begun
        if not run(new):
            for f in new:                               # a pass that was not finished is taken away again
                if made.pop(f, None) is not None:
                    (folder / ('f%04d.jpg' % f)).unlink()
            break
        every = k
    if every is None:
        k = plan_['passes'][0]
        count = len(reel_frames(n, k))
        need = math.ceil(count / devices) * max(spent or [cost]) * 1.15 + used
        return unfit(int(math.ceil(need / 60.0)), had,
                     '%d frames (%s) at %d samples were not rendered in %g minutes; a frame cost %.2f s, more than the test frames said'
                     % (count, nth(k), samples, had, max(spent or [cost])))
    frames = sorted(made)
    pair = (ck / 'mid_small.jpg').is_file()             # at a lock: the judges' picture of the middle still with the sheet under it
    sheets = sheets_of(frames, rx, ry, w, pair)
    for name, s in sheets.items():
        top = (ck / 'mid_small.jpg', s['top']) if name == 'pair.jpg' else None
        size = make_sheet(folder / name, [folder / ('f%04d.jpg' % f) for f in s['frames']], s['frames'], s['tile'], COLS, ff, top)
        if size != s['size']:
            raise RuntimeError('sheet %s is %s, not %s' % (name, size, s['size']))
    count = make_film(folder, frames, n, fps, ck / 'reel.mp4', ff, deadline - time.time() - 5)
    if count != n:
        raise RuntimeError('the film has %d pictures, the shot %d' % (count, n))
    names = ['reel/f%04d.jpg' % f for f in frames] + ['reel/' + s for s in sheets] + ['reel.mp4']
    rec = dict(shot=sid, length=n, fps=fps, resolution=[rx, ry], frames=frames, every=every, size=[w, h], samples=samples,
               seconds_per_frame=round(max(0.001, sum(made.values()) / len(made)), 3),
               shutter=round(float(r.motion_blur_shutter), 4) if r.use_motion_blur else 0, shutter_why=why,
               sheets=sheets, film=dict(file='reel.mp4', frames=count, fps=int(round(fps)), seconds=round(n / fps, 3)),
               sha256={name: digest(ck / name) for name in names},
               asked=dict(minutes=o['minutes'], every=o['every'] or None, width=o['width'], samples=o['samples'] or None),
               clock=by, minutes=had, needs={str(k): v for k, v in sorted(needs.items())},
               chose=chose, test=dict(first_s=round(cold, 2), frame_s=round(warm, 3), samples=TEST_SAMPLES, gpu=gpu,
                                      fixed_s=plan_['fixed'], per_sample_s=plan_['per']),
               cut_short=sorted(f for f in slow if f in made), wall_s=round(time.time() - t0, 1))
    bad = problems(rec, n, rx, ry, pair)
    if bad:
        raise RuntimeError('the reel is not whole: ' + '; '.join(bad))
    if batch is not None:
        batch.close()
    tmp = ck / '.reel.json.tmp'
    tmp.write_text(json.dumps(rec, indent=1))
    os.replace(str(tmp), str(ck / 'reel.json'))         # written last, whole or not at all: without it there is no reel
    print('REEL %s: %s of %d (%d frames), %d x %d, %d samples, %s, %.2f s a frame, %.1f of %g minutes' % (
        sid, nth(every), n, len(frames), w, h, samples,
        'motion blur %g (%s)' % (rec['shutter'], why) if rec['shutter'] else 'no motion blur in this file',
        rec['seconds_per_frame'], rec['wall_s'] / 60.0, had), flush=True)
    if every > target:
        print('REEL note: coarser than planned (%s): the frames cost more than the test said' % nth(target), flush=True)
    for name, s in sheets.items():
        print('REEL sheet %s: frames %s' % (folder / name, ', '.join(map(str, s['frames']))), flush=True)
    print('REEL film %s' % (ck / 'reel.mp4'), flush=True)
    del guard
    return 0


if __name__ == '__main__':
    rc = 1
    try:
        rc = main()
    except SystemExit as e:
        print(e, flush=True)
    except Exception:
        import traceback
        traceback.print_exc()
        print('REEL ERROR: see above; there is no reel', flush=True)
    sys.stdout.flush()
    os._exit(rc)
