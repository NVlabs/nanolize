# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Reading pictures and sound for the quality check. Everything goes through one ffmpeg binary and pipes: no other
library is needed than numpy, so the check runs wherever the harness runs (a session's sandbox, a farm node)."""
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
from pathlib import Path

import numpy as np

IMG = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp', '.webp')
VID = ('.mp4', '.mov', '.mkv', '.m4v', '.webm', '.avi', '.mxf')
PIPE = {'.png': 'png_pipe', '.jpg': 'jpeg_pipe', '.jpeg': 'jpeg_pipe', '.bmp': 'bmp_pipe', '.tif': 'tiff_pipe',
        '.tiff': 'tiff_pipe', '.webp': 'webp_pipe'}
_CACHE = {}


def ffmpeg(explicit=None):
    """The ffmpeg to use: the one named, $C2V_FFMPEG, the one on PATH, the one the harness names in lib.py."""
    if 'ff' in _CACHE and not explicit:
        return _CACHE['ff']
    cands = [explicit, os.environ.get('C2V_FFMPEG'), shutil.which('ffmpeg'), os.path.expanduser('~/bin/ffmpeg')]
    try:
        text = (Path(__file__).resolve().parents[2] / 'lib.py').read_text()
        m = re.search(r"^FF = \(([^)]*)\)", text, re.M)
        if m:
            cands.append(''.join(re.findall(r"'([^']*)'", m.group(1))))
    except OSError:
        pass
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            _CACHE['ff'] = c
            return c
    raise SystemExit('qc: no ffmpeg found (give --ffmpeg PATH or set C2V_FFMPEG)')


def passthrough(ff):
    """The option that makes this ffmpeg write exactly the frames it decodes (its name changed between versions)."""
    if 'pt' not in _CACHE:
        _CACHE['pt'] = []
        for opt in (['-fps_mode', 'passthrough'], ['-vsync', '0']):
            try:
                p = subprocess.run([ff, '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=16x16:d=0.1'] + opt + ['-f', 'null', '-'],
                                   capture_output=True, timeout=60)
            except (OSError, subprocess.SubprocessError):
                continue
            if p.returncode == 0:
                _CACHE['pt'] = opt
                break
    return _CACHE['pt']


def natural(name):
    return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', str(name))]


def png_facts(path):
    """(width, height, complete) of a PNG file read from its first and last bytes, or None when it is not one."""
    try:
        size = os.path.getsize(path)
        with open(path, 'rb') as f:
            head = f.read(26)
            if size < 45 or head[:8] != b'\x89PNG\r\n\x1a\n' or head[12:16] != b'IHDR':
                return None
            f.seek(size - 12)
            tail = f.read(12)
        w, h = struct.unpack('>II', head[16:24])
        return w, h, tail[4:8] == b'IEND'
    except OSError:
        return None


def probe(ff, path):
    """What ffmpeg says about a file: picture size, rate, pixel format, colour tags, sound stream, duration."""
    p = subprocess.run([ff, '-hide_banner', '-nostdin', '-i', str(path)], capture_output=True, timeout=120)
    err = p.stderr.decode('utf-8', 'replace')
    out = dict(video=None, audio=None, duration=None)
    m = re.search(r'Duration: (\d+):(\d+):(\d+(?:\.\d+)?)', err)
    if m:
        out['duration'] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    for line in err.splitlines():
        if 'Video:' in line and out['video'] is None and 'Stream #' in line:
            v = dict(line=line.strip())
            m = re.search(r'Video: (\w+)', line)
            v['codec'] = m.group(1) if m else None
            m = re.search(r'[, ](\d{2,5})x(\d{2,5})[, \[]', line + ' ')
            if m:
                v['size'] = [int(m.group(1)), int(m.group(2))]
            m = re.search(r'([\d.]+) fps', line)
            v['fps'] = float(m.group(1)) if m else None
            m = re.search(r'Video: [^,]+(?:\([^)]*\))*, (\w+)(?:\(([^)]*)\))?', line)
            if m:
                v['pix_fmt'] = m.group(1)
                v['tags_text'] = m.group(2) or ''
            out['video'] = v
        if 'Audio:' in line and out['audio'] is None and 'Stream #' in line:
            a = dict(line=line.strip())
            m = re.search(r'Audio: (\w+)', line)
            a['codec'] = m.group(1) if m else None
            m = re.search(r'(\d+) Hz, ([^,]+)', line)
            if m:
                a['rate'] = int(m.group(1))
                lay = m.group(2).strip()
                a['layout'] = lay
                a['channels'] = {'mono': 1, 'stereo': 2, '2.1': 3, '5.1': 6, '5.1(side)': 6, '7.1': 8}.get(lay)
                m2 = re.match(r'(\d+) channels', lay)
                if m2:
                    a['channels'] = int(m2.group(1))
            out['audio'] = a
    return out


def colour_tags(ff, path):
    """The colour tags of the first frame as the decoder reports them: range, matrix, primaries, transfer.
    A value of None means the file does not say."""
    p = subprocess.run([ff, '-hide_banner', '-nostdin', '-i', str(path), '-map', '0:v:0', '-frames:v', '1', '-vf', 'showinfo', '-f', 'null', '-'],
                       capture_output=True, timeout=300)
    err = p.stderr.decode('utf-8', 'replace')
    tags = {}
    for key, name in (('color_range', 'range'), ('color_space', 'matrix'), ('color_primaries', 'primaries'), ('color_trc', 'transfer')):
        m = re.search(key + r':(\S+)', err)
        v = m.group(1) if m else None
        tags[name] = None if v in (None, 'unknown', 'unspecified', 'reserved', '') else v
    return tags, bool(re.search(r'color_range:', err))


def out_size(w, h, width):
    """The analysis raster of a WxH picture: at most WIDTH across, same shape, even numbers."""
    if w <= width:
        return w, h
    return width, max(2, int(round(h * width / w / 2.0)) * 2)


def _pump(proc, files):
    try:
        for f in files:
            try:
                with open(f, 'rb') as src:
                    shutil.copyfileobj(src, proc.stdin, 1 << 20)
            except OSError:
                pass
    except (BrokenPipeError, ValueError):
        pass
    finally:
        try:
            proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass


def _raw(proc, w, h):
    size = w * h * 3
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            return
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)


def _vf(wh, crop=None, select=None):
    """The filter chain: keep SELECT frames (numbers from 0), cut out CROP = (x, y, w, h) in source pixels, scale to WH."""
    vf = []
    if select is not None:
        vf.append("select='%s'" % '+'.join('eq(n\\,%d)' % i for i in sorted(set(select))))
    if crop is not None:
        vf.append('crop=%d:%d:%d:%d' % (crop[2], crop[3], crop[0], crop[1]))
    # area means; exact rounding and full chroma, without which ffmpeg's conversion from YUV reads a film about
    # one code darker than it is (measured: -0.9, -1.5, -0.8 in R, G, B; with these flags 0.1, 0.0, 0.2)
    vf.append('scale=%d:%d:flags=area+accurate_rnd+full_chroma_int' % tuple(wh))
    vf.append('format=rgb24')
    return ','.join(vf)


def read_images(ff, files, wh, threads=1, crop=None):
    """Decode image files in the order given, each (cut to CROP and) scaled to WH. Returns a list with one RGB
    array per file, or None in the place of a file that does not decode."""
    files = [str(f) for f in files]
    if not files:
        return []
    w, h = wh
    fmt = PIPE.get(Path(files[0]).suffix.lower())
    cmd = [ff, '-nostdin', '-v', 'error', '-threads', str(threads)] + (['-f', fmt] if fmt else []) + \
        ['-i', 'pipe:0', '-vf', _vf(wh, crop), '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1']
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err)
        feeder = threading.Thread(target=_pump, args=(proc, files), daemon=True)
        feeder.start()
        got = [a.copy() for a in _raw(proc, w, h)]
        proc.stdout.close()
        proc.wait()
        feeder.join()
    if len(got) == len(files):
        return got
    if len(files) == 1:
        return [None]
    return [read_images(ff, [f], wh, 1, crop)[0] for f in files]    # some file broke the stream: find which, one by one


def read_video(ff, path, wh, threads=1, select=None, crop=None):
    """Yield the frames of a film file in order, (cut to CROP and) scaled to WH; SELECT is a list of frame numbers
    (from 0) to keep, all frames when None."""
    w, h = wh
    cmd = [ff, '-nostdin', '-v', 'error', '-threads', str(threads), '-i', str(path), '-map', '0:v:0', '-vf', _vf(wh, crop, select)] + passthrough(ff) + \
        ['-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1']
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err)
        try:
            for a in _raw(proc, w, h):
                yield a
        finally:
            proc.stdout.close()
            proc.wait()


def read_sound(ff, path, audio=None):
    """The first sound stream of a file as float32 samples (n x channels) and its rate; (None, None) when the file
    has no sound stream."""
    info = audio if audio is not None else probe(ff, path)['audio']
    if not info or not info.get('rate'):
        return None, None
    ch = info.get('channels') or 2
    p = subprocess.run([ff, '-nostdin', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-ac', str(ch), '-f', 'f32le', '-acodec', 'pcm_f32le', 'pipe:1'],
                       capture_output=True, timeout=3600)
    x = np.frombuffer(p.stdout, np.float32)
    if x.size < ch:
        return np.zeros((0, ch), np.float32), info['rate']
    return x[:x.size // ch * ch].reshape(-1, ch), info['rate']


def write_jpeg(ff, rgb, path, quality=3):
    """Write an RGB array (HxWx3 uint8) as a JPEG file."""
    h, w = rgb.shape[:2]
    rgb = np.ascontiguousarray(rgb[:h // 2 * 2, :w // 2 * 2])
    h, w = rgb.shape[:2]
    p = subprocess.run([ff, '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (w, h), '-i', 'pipe:0',
                        '-frames:v', '1', '-update', '1', '-q:v', str(quality), str(path)], input=rgb.tobytes(), capture_output=True, timeout=300)
    if p.returncode != 0 or not os.path.isfile(path):
        raise RuntimeError('qc: could not write %s: %s' % (path, p.stderr.decode('utf-8', 'replace')[-300:]))
    return str(path)
