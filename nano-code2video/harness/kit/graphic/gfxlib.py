# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""gfxlib.py: what the design tools share: where the browser and ffmpeg are, PNG headers, pixels, digests.
Standard library, plus numpy only inside the functions that return pixels."""
import hashlib
import json
import os
import struct
import subprocess
from pathlib import Path

BROWSERS = ('~/assets/tools/chrome-headless-shell/chrome-headless-shell', '~/work/chrome/chrome-headless-shell',
            '~/chrome/chrome-headless-shell')
NO_BROWSER = 3            # exit code of a tool that needs the browser and finds none


def browser(path=None):
    """The headless browser, or None. It is not part of the tree: the asset library holds it
    (assets/tools/chrome-headless-shell, shown to sessions as ~/assets/tools/...)."""
    for p in [path, os.environ.get('C2V_BROWSER')] + list(BROWSERS):
        if p and os.path.isfile(os.path.expanduser(p)) and os.access(os.path.expanduser(p), os.X_OK):
            return os.path.expanduser(p)
    return None


def no_browser_text():
    return ('no headless browser: looked for ' + ', '.join(BROWSERS) + '. The design lane paints with '
            'chrome-headless-shell from the asset library; without it nothing can be painted (tracking, layout '
            'and all checks of texts and fonts still work).')


def ffmpeg():
    for p in (os.environ.get('C2V_FFMPEG'), '~/bin/ffmpeg'):
        if p and os.path.isfile(os.path.expanduser(p)):
            return os.path.expanduser(p)
    return 'ffmpeg'


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name('.%s.%d.tmp' % (path.name, os.getpid()))
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')
    os.replace(tmp, path)


def png_info(path):
    """dict(size=[w, h], depth, alpha) of a complete PNG file, or None: signature, IHDR, some image data, IEND."""
    try:
        with open(path, 'rb') as f:
            if f.read(8) != b'\x89PNG\r\n\x1a\n' or f.read(8) != b'\x00\x00\x00\rIHDR':
                return None
            w, h, depth, ctype = struct.unpack('>IIBB', f.read(10))
            f.seek(3 + 4, 1)
            data = 0
            while True:
                head = f.read(8)
                if len(head) < 8:
                    return None
                length, tag = struct.unpack('>I4s', head)
                if tag == b'IEND':
                    return dict(size=[w, h], depth=depth, alpha=ctype in (4, 6)) if data and length == 0 else None
                if tag == b'IDAT':
                    data += length
                f.seek(length + 4, 1)
    except (OSError, struct.error):
        return None


FAULT = (0xC0, 0x00, 0xC0)        # the colour of the bar a page paints across its top when it cannot draw a frame


def first_row(path, count=16):
    """The first pixels of the top row of a PNG as (r, g, b) of 8 bits, read without decoding the picture, or
    None if the file is not a plain 8- or 16-bit RGB(A) PNG."""
    import zlib
    try:
        with open(path, 'rb') as f:
            if f.read(8) != b'\x89PNG\r\n\x1a\n' or f.read(8) != b'\x00\x00\x00\rIHDR':
                return None
            w, _h, depth, ctype, _c, _f, lace = struct.unpack('>IIBBBBB', f.read(13))
            f.seek(4, 1)
            if ctype not in (2, 6) or depth not in (8, 16) or lace:
                return None
            bpp = (3 if ctype == 2 else 4) * depth // 8
            need = 1 + min(w, count) * bpp
            z, raw = zlib.decompressobj(), b''
            while len(raw) < need:
                head = f.read(8)
                if len(head) < 8:
                    return None
                length, tag = struct.unpack('>I4s', head)
                if tag == b'IEND':
                    return None
                if tag != b'IDAT':
                    f.seek(length + 4, 1)
                    continue
                left = length
                while left and len(raw) < need:
                    part = f.read(min(left, 4096))
                    left -= len(part)
                    raw += z.decompress(part, need - len(raw))
                    while z.unconsumed_tail and len(raw) < need:
                        raw += z.decompress(z.unconsumed_tail, need - len(raw))
                f.seek(left + 4, 1)
    except (OSError, struct.error, zlib.error):
        return None
    kind, row = raw[0], bytearray(raw[1:need])
    for i in range(bpp, len(row)):                 # the row above the first one counts as zeros
        if kind in (1, 4):
            row[i] = (row[i] + row[i - bpp]) & 255
        elif kind == 3:
            row[i] = (row[i] + row[i - bpp] // 2) & 255
    step = depth // 8
    return [tuple(row[i * bpp + c * step] for c in range(3)) for i in range(len(row) // bpp)]


def page_fault(path):
    """Did the page paint its fault bar on this frame? (frame.js and overlay.js paint it across the top when a
    font does not load or a shot or a text is missing: a fault is in the picture, and the tools refuse the frame.)"""
    row = first_row(path)
    return bool(row) and all(max(abs(a - b) for a, b in zip(px, FAULT)) <= 2 for px in row)


def pixels(path, alpha=True):
    """A picture as float32 in 0..1, shape (h, w, 4 or 3), decoded by ffmpeg (16 bits per channel kept)."""
    import numpy as np
    info = png_info(path)
    if not info:
        raise ValueError('not a complete PNG: %s' % path)
    w, h = info['size']
    fmt, n = ('rgba64le', 4) if alpha else ('rgb48le', 3)
    p = subprocess.run([ffmpeg(), '-nostdin', '-v', 'error', '-threads', '1', '-i', str(path), '-frames:v', '1', '-f', 'rawvideo',
                        '-pix_fmt', fmt, '-'], capture_output=True, timeout=120)
    if p.returncode or len(p.stdout) != w * h * n * 2:
        raise ValueError('cannot decode %s: %s' % (path, p.stderr.decode(errors='replace')[-300:]))
    return np.frombuffer(p.stdout, dtype='<u2').reshape(h, w, n).astype(np.float32) / 65535.0


def save_png(path, rgb, depth=8):
    """Write float pixels (h, w, 3 or 4) in 0..1 as a PNG of 8 or 16 bits per channel."""
    import numpy as np
    h, w, n = rgb.shape
    src = 'rgba64le' if n == 4 else 'rgb48le'
    dst = {(3, 8): 'rgb24', (3, 16): 'rgb48be', (4, 8): 'rgba', (4, 16): 'rgba64be'}[(n, depth)]
    raw = (np.clip(rgb, 0, 1) * 65535.0 + 0.5).astype('<u2').tobytes()
    tmp = '%s.%d.tmp.png' % (path, os.getpid())
    p = subprocess.run([ffmpeg(), '-nostdin', '-v', 'error', '-threads', '1', '-y', '-f', 'rawvideo', '-pix_fmt', src, '-s', '%dx%d' % (w, h),
                        '-i', '-', '-frames:v', '1', '-pix_fmt', dst, '-f', 'image2', '-c:v', 'png', tmp], input=raw, capture_output=True, timeout=180)
    if p.returncode or not png_info(tmp):
        raise ValueError('cannot write %s: %s' % (path, p.stderr.decode(errors='replace')[-300:]))
    os.replace(tmp, path)


def frame_list(text):
    """'1-48', '1,25,48' or '1-96:4' (every fourth) -> [int]."""
    out = []
    for part in str(text).split(','):
        step = 1
        if ':' in part:
            part, s = part.split(':')
            step = int(s)
        a, _, b = part.partition('-')
        out += list(range(int(a), int(b or a) + 1, step))
    return out


def size_of(text):
    w, _, h = str(text).lower().partition('x')
    return int(w), int(h)
