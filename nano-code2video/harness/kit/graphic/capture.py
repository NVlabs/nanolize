# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""capture.py: a page drawn frame by frame by a headless browser, on CPU. One browser process per frame.

    python3.11 capture.py PAGE.html OUT --frames 1-96 --size 3840x2160 [--jobs 12] [--transparent]
                          [--query "shot=S1"] [--name "f_%04d.png"] [--budget 3000] [--force] [--browser PATH]
    python3.11 capture.py --probe            # is there a browser, does it paint, how long does a frame take

The page must draw frame N completely from its address (?f=N, plus what --query adds): no clock, no CSS
animation or transition, no random numbers, no file from the network. Then any frame can be painted alone, in any
order, on any node, and painted again with the same bytes.
--transparent: the page background is left clear and the PNG carries straight alpha (for graphics on the picture).
Frames that exist with the right size are kept unless --force. Exit 0: every frame is a complete PNG of the
asked size; 1: some frame failed (named on stderr); 3: no browser on this machine.
Measured on a CPU node of this cluster inside the session sandbox: 0.5 to 1 s per 4K frame of a simple page.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfxlib  # noqa: E402

PROBE = ('<!doctype html><meta charset="utf-8"><body style="margin:0;background:#203040"><canvas id="c"></canvas><script>'
         'var f=+(new URLSearchParams(location.search).get("f")||1),c=document.getElementById("c");c.width=innerWidth;c.height=innerHeight;'
         'var g=c.getContext("2d");g.fillStyle="#f0c000";g.fillRect(0,0,f*40,innerHeight/2);</script>')


def one(browser, page, dst, size, frame, param='f', query='', budget=3000, transparent=False, timeout=180):
    """Paint one frame. Returns None, or the reason it failed."""
    w, h = size
    prof = tempfile.mkdtemp(prefix='gfxprof')
    tmp = '%s.%d.part.png' % (dst, os.getpid())
    url = 'file://%s?%s=%d%s' % (os.path.abspath(page), param, frame, ('&' + query) if query else '')
    cmd = [browser, '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
           '--allow-file-access-from-files', '--user-data-dir=' + prof, '--window-size=%d,%d' % (w, h),
           '--virtual-time-budget=%d' % budget, '--screenshot=' + tmp]
    if transparent:
        cmd.append('--default-background-color=00000000')
    try:
        p = subprocess.run(cmd + [url], capture_output=True, timeout=timeout)
        info = gfxlib.png_info(tmp)
        if p.returncode or not info:
            return 'browser exit %d, no complete picture: %s' % (p.returncode, p.stderr.decode(errors='replace')[-200:])
        if info['size'] != [w, h]:
            return 'picture is %s, asked %dx%d' % (info['size'], w, h)
        if transparent and not info['alpha']:
            return 'asked for a transparent picture, got one without alpha'
        if gfxlib.page_fault(tmp):
            keep = dst + '.fault.png'
            os.replace(tmp, keep)
            return 'the page could not draw this frame: its fault bar says why, see %s' % keep
        os.replace(tmp, dst)
        if os.path.exists(dst + '.fault.png'):
            os.unlink(dst + '.fault.png')
        return None
    except subprocess.TimeoutExpired:
        return 'no picture after %d s' % timeout
    finally:
        shutil.rmtree(prof, ignore_errors=True)
        if os.path.exists(tmp):
            os.unlink(tmp)


def capture(page, out, frames, size, jobs=4, name='f_%04d.png', force=False, browser=None, **kw):
    """Paint the frames into the folder out. Returns {frame: reason} of the failures (empty: all there)."""
    b = gfxlib.browser(browser)
    if not b:
        raise FileNotFoundError(gfxlib.no_browser_text())
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    todo = []
    for f in frames:
        dst = out / (name % f)
        info = None if force else gfxlib.png_info(dst)
        if not info or info['size'] != list(size):
            todo.append(f)

    def run(f):
        why = one(b, page, str(out / (name % f)), size, f, **kw)
        if why:                                   # one more try: a node under load can miss the time budget
            why = one(b, page, str(out / (name % f)), size, f, **kw)
        return f, why
    with ThreadPoolExecutor(max(1, int(jobs))) as ex:
        return {f: why for f, why in ex.map(run, todo) if why}


def probe(browser=None):
    b = gfxlib.browser(browser)
    if not b:
        print(gfxlib.no_browser_text())
        return gfxlib.NO_BROWSER
    d = tempfile.mkdtemp(prefix='gfxprobe')
    try:
        page = os.path.join(d, 'p.html')
        Path(page).write_text(PROBE)
        t = time.time()
        bad = capture(page, d, [1, 2], (640, 360), jobs=1, browser=b)
        same = capture(page, os.path.join(d, 'again'), [2], (640, 360), jobs=1, browser=b)
        ok = not bad and not same and gfxlib.digest(os.path.join(d, 'f_0002.png')) == gfxlib.digest(os.path.join(d, 'again', 'f_0002.png')) \
            and gfxlib.digest(os.path.join(d, 'f_0001.png')) != gfxlib.digest(os.path.join(d, 'f_0002.png'))
        print('browser %s: %s, %.1f s for three small frames' % (b, 'paints, the same frame twice gives the same bytes' if ok else 'FAILED %s %s' % (bad, same),
                                                                 time.time() - t))
        return 0 if ok else 1
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main(argv):
    ap = argparse.ArgumentParser(prog='capture.py')
    ap.add_argument('page', nargs='?')
    ap.add_argument('out', nargs='?')
    ap.add_argument('--frames', default='1')
    ap.add_argument('--size', default='3840x2160')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--budget', type=int, default=3000)
    ap.add_argument('--param', default='f')
    ap.add_argument('--query', default='')
    ap.add_argument('--name', default='f_%04d.png')
    ap.add_argument('--transparent', action='store_true')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--browser')
    ap.add_argument('--probe', action='store_true')
    o = ap.parse_args(argv)
    if o.probe:
        return probe(o.browser)
    if not o.page or not o.out:
        ap.error('PAGE and OUT are needed')
    try:
        bad = capture(o.page, o.out, gfxlib.frame_list(o.frames), gfxlib.size_of(o.size), o.jobs, o.name, o.force, o.browser,
                      param=o.param, query=o.query, budget=o.budget, transparent=o.transparent)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return gfxlib.NO_BROWSER
    for f, why in sorted(bad.items()):
        print('frame %d: %s' % (f, why), file=sys.stderr)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
