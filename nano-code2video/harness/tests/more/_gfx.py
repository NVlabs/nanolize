# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Shared by the gfx_* tests: a private folder, Blender, ffmpeg, and whether a headless browser is there."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
data = tree / 'tests' / 'data' / 'gfx'
tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
py = sys.executable
ff = str(Path.home() / 'bin' / 'ffmpeg') if (Path.home() / 'bin' / 'ffmpeg').is_file() else 'ffmpeg'
for sub in ('graphic', 'onpicture', 'archive', 'people'):
    sys.path.insert(0, str(tree / 'kit' / sub))
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (a test that imports this file finds the modules in the folders of the install)
import gfxlib  # noqa: E402

BROWSER = gfxlib.browser()
FONT = data / 'fonts' / 'BarlowSemiCondensed-Medium.ttf'      # an OFL font with its licence text, for the tests only
FONT_LICENCE = data / 'fonts' / 'OFL.txt'


def run(cmd, ok=True, cwd=None, timeout=600):
    """Run a command; assert its exit (ok: True = 0, False = not 0, an int = exactly that). Returns its output."""
    p = subprocess.run([str(c) for c in cmd], cwd=cwd or root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    good = (p.returncode == 0) if ok is True else (p.returncode != 0) if ok is False else (p.returncode == ok)
    assert good, 'exit %d from %s\n%s' % (p.returncode, ' '.join(str(c) for c in cmd)[:300], p.stdout[-3000:])
    return p.stdout


def blend(script, *args, src=None, ok=True, timeout=840):
    """Run a script in Blender (CPU, background). script: a path, or the text of a script."""
    if '\n' in str(script):
        path = root / ('s%d.py' % len(list(root.glob('s*.py'))))
        path.write_text(script)
        script = path
    return run(['blender', '-b', '--disable-autoexec', '-t', '4', '--python-exit-code', '1', src or '--factory-startup', '-P', script, '--', *args],
               ok=ok, timeout=timeout)


def write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) if not isinstance(obj, str) else obj)
    return path


def read(path):
    return json.loads(Path(path).read_text())


def tiny_font(path, chars='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ,.-'):
    """A font file with tables only (no outlines): enough for fonts.py to read characters and widths."""
    import struct
    cps = sorted(set(ord(c) for c in chars))
    segs = [(c, c, i + 1) for i, c in enumerate(cps)] + [(0xFFFF, 0xFFFF, 0)]
    n = len(segs)
    sub = struct.pack('>HHHHHHH', 4, 16 + 8 * n, 0, 2 * n, 0, 0, 0)
    sub += b''.join(struct.pack('>H', e) for _s, e, _g in segs) + b'\0\0'
    sub += b''.join(struct.pack('>H', s) for s, _e, _g in segs)
    sub += b''.join(struct.pack('>h', ((g - s) & 0xFFFF) - (0x10000 if ((g - s) & 0xFFFF) > 0x7FFF else 0)) for s, _e, g in segs)
    sub += b'\0\0' * n
    cmap = struct.pack('>HHHHI', 0, 1, 3, 1, 12) + sub
    head = bytearray(54); struct.pack_into('>H', head, 18, 1000)
    hhea = bytearray(36); struct.pack_into('>hh', hhea, 4, 800, -200); struct.pack_into('>H', hhea, 34, len(cps) + 1)
    hmtx = b''.join(struct.pack('>Hh', 600, 0) for _ in range(len(cps) + 1))
    maxp = struct.pack('>IH', 0x00005000, len(cps) + 1)
    os2 = bytearray(96); struct.pack_into('>H', os2, 0, 2); struct.pack_into('>h', os2, 88, 700)
    tables = [(b'OS/2', bytes(os2)), (b'cmap', cmap), (b'head', bytes(head)), (b'hhea', bytes(hhea)), (b'hmtx', hmtx), (b'maxp', maxp)]
    out = bytearray(struct.pack('>IHHHH', 0x00010000, len(tables), 0, 0, 0))
    off = 12 + 16 * len(tables)
    body = b''
    for tag, d in tables:
        out += struct.pack('>4sIII', tag, 0, off + len(body), len(d))
        body += d + b'\0' * (-len(d) % 4)
    Path(path).write_bytes(bytes(out) + body)
    return Path(path)


def flat_png(path, size, colour='0x808080', depth=8):
    """A one-colour picture written by ffmpeg."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    run([ff, '-nostdin', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=%s:s=%dx%d' % (colour, size[0], size[1]), '-frames:v', '1',
         '-pix_fmt', 'rgb48be' if depth == 16 else 'rgb24', path])
    return Path(path)
