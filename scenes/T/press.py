"""Authoring step. Proof the supplied copy and bake both sets of glyphs.

Run with Blender's stand-alone Python after adjusting the page in design/.
The .blend builder needs only the resulting plates.py, never a browser,
font path, page, intermediate image or frame handler.
"""
import base64
from pathlib import Path
import subprocess
import os
import json
import shutil
import sys
import textwrap
import zlib

import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'design'
PROOFS = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT.parents[1] / 'out/proofs'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT.parents[1] / 'tools'))
from captions import one
import gfxlib


def bands(mask):
    edge = np.flatnonzero(np.diff(np.pad((mask > 115).any(axis=1), 1)))
    return edge.reshape(-1, 2)


def prove(mask, copy):
    rows = bands(mask)
    bounds = []
    assert len(rows) == len(copy)
    for (top, end), content in zip(rows, copy):
        xx = np.nonzero((mask[top:end] > 115).any(axis=0))[0]
        left, right = xx[0], xx[-1]+1
        print('x %4d..%4d y %4d..%4d   %4d x %2d    %s' %
              (left, right, top, end, right-left, end-top, content))
        assert left >= 192 and right <= 3648 and top >= 108 and end <= 2052
        assert abs((left + right)*.5 - 1920) <= 2
        # Include the full print transition, with clear film past the last
        # nonzero sample. Adjacent lines never share a strip.
        bounds.append(tuple(map(int, (left-12, top-12, right+12, end+12))))
    assert abs((rows[0,0]+rows[-1,1])*.5 - 1080) <= 2
    assert 230 <= int(mask.max()) <= 234
    return bounds


def bake():
    page = PROOFS / 'page'
    shutil.copytree(SOURCE, page, dirs_exist_ok=True)
    strings = {i['id']: i['text'] for i in json.loads((SOURCE / 'texts.json').read_text())}
    design = json.loads((SOURCE / 'design.json').read_text())
    for file, data in (('design', design), ('texts', strings)):
        (page / (file + '.js')).write_text('window.' + file.upper() + ' = ' +
                                          json.dumps(data, ensure_ascii=False) + ';')
    title = [strings['call'], ' '.join(strings[k] for k in ('flight','number','dot','date'))]
    credits = [strings[k] for k in ('film','authors','render','flightRecords','motion','harness')]
    (PROOFS / 'S1').mkdir(exist_ok=True)
    for f in (7, 140):
        problem = one(os.environ['C2V_BROWSER'], page / 'index.html',
                      str(PROOFS / 'S1' / ('f_%04d.png' % f)), design['size'], f, query='shot=S1')
        if problem:
            raise RuntimeError(problem)
    masks, strips = [], []
    for f, copy in [(7, title),(140, credits)]:
        proof = PROOFS / 'S1' / ('f_%04d.png' % f)
        print('Page proof', proof)
        # Ask for the browser's native 8-bit samples. A swscale round trip
        # through rgb48 would shave one code value off the brighter ink.
        pixels = subprocess.check_output([
            gfxlib.ffmpeg(), '-nostdin', '-v', 'error', '-threads', '1',
            '-i', str(proof), '-frames:v', '1', '-pix_fmt', 'rgb24',
            '-f', 'rawvideo', '-'])
        # On black, the red channel is the coverage times the Porcelain
        # red primary. Preserve its precision through the material.
        mask = np.frombuffer(pixels, np.uint8).reshape(2160,3840,3)[:,:,0]
        bounds = prove(mask, copy)
        cutouts = np.zeros_like(mask)
        for x0,y0,x1,y1 in bounds:
            cutouts[y0:y1,x0:x1] = mask[y0:y1,x0:x1]
        assert np.array_equal(mask,cutouts)
        strips.extend(bounds)
        masks.append(mask)
    # A smaller swatch saves RAM in the scene. Keep a substantial black rim.
    x0, y0 = 640, 752
    planes = np.stack(masks, axis=-1)
    swatch = planes[y0:-y0,x0:-x0]
    assert np.count_nonzero(swatch) == np.count_nonzero(planes)
    raw = zlib.compress(swatch.tobytes(), 9)
    block = base64.b64encode(raw).decode('ascii')
    lines = '\n'.join('    b"'+s+'"' for s in textwrap.wrap(block, width=100))
    dst = PROOFS / 'plates.py'
    dst.write_text(
        '"""Inter and JetBrains Mono print masks. Rebuild with press.py."""\n'
        'TITLE = %r\nCREDITS = %r\n'
        'STRIPS = %r\n'
        'LEFT = %d\nTOP = %d\n'
        '# Interleaved title and credit coverage, top scanline first.\n'
        'COVERAGE = (\n%s\n)\n' % (title,credits,strips,x0,y0,lines))
    print('Wrote', dst, len(raw), 'compressed bytes')
    if dst.read_bytes() != (ROOT / 'plates.py').read_bytes():
        raise ValueError('Rebuilt masks differ. Inspect the proofs before replacing plates.py.')


if __name__ == '__main__':
    bake()
