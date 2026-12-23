"""Print the original timed labels, or repaint their distinct layers from HTML."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import gfxlib

ROOT = Path(__file__).resolve().parents[1]
CAP = ROOT / 'captions'
INDEX = json.loads((CAP / 'index.json').read_text())


def boxes(lay, f, pad=None):
    """Rectangles (x0, y0, x1, y1) that the graphics may touch at frame f: words, line and point, with a margin."""
    pad = pad if pad is not None else max(8.0, lay['style']['point_px'] * 1.5 + lay['style']['line_px'])
    W, H = lay['size']
    out = []
    for it in lay['items']:
        v = it['per'].get(str(f))
        if not v or v['o'] <= 0:
            continue
        xs, ys = [v['x'], v['x'] + it['w']], [v['y'], v['y'] + it['h']]
        if 'end' in v:
            xs += [v['edge'][0], v['end'][0]]
            ys += [v['edge'][1], v['end'][1]]
        out.append((max(0, int(min(xs) - pad)), max(0, int(min(ys) - pad)), min(W, int(max(xs) + pad) + 1), min(H, int(max(ys) + pad) + 1)))
    return out


def blur(img, sigma):
    """Gaussian blur of an (h, w, c) array, separable, edges repeated."""
    import numpy as np
    r = max(1, int(3 * sigma + .5))
    kern = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    kern /= kern.sum()
    for axis in (0, 1):
        pad = [(0, 0)] * 3
        pad[axis] = (r, r)
        p = np.pad(img, pad, mode='edge')
        acc = np.zeros_like(img)
        for i, kv in enumerate(kern):
            sl = [slice(None)] * 3
            sl[axis] = slice(i, i + img.shape[axis])
            acc += kv * p[tuple(sl)]
        img = acc
    return img


def print_frame(plate, overlay, dst, box_list, soften=0.0):
    """Lay an overlay (straight alpha) over a plate inside the given rectangles only; everything else keeps the
    plate's exact values. The result has the plate's bit depth."""
    import numpy as np
    info = gfxlib.png_info(plate)
    base = gfxlib.pixels(plate, alpha=False).copy()
    ov = gfxlib.pixels(overlay, alpha=True)
    if list(ov.shape[:2]) != list(base.shape[:2]):
        raise ValueError('overlay %s and plate %s differ in size' % (overlay, plate))
    for x0, y0, x1, y1 in box_list:
        part = ov[y0:y1, x0:x1]
        a = part[..., 3:4]
        pre = part[..., :3] * a
        if soften > 0:
            both = blur(np.concatenate([pre, a], axis=2), soften)
            pre, a = both[..., :3], both[..., 3:4]
        base[y0:y1, x0:x1] = base[y0:y1, x0:x1] * (1 - a) + pre
    gfxlib.save_png(dst, base, 16 if info['depth'] == 16 else 8)


def one(browser, page, dst, size, frame, param='f', query='', budget=3000, transparent=False, timeout=180):
    """Paint one frame. Returns None, or the reason it failed."""
    w, h = size
    prof = tempfile.mkdtemp(prefix='gfxprof')
    tmp = '%s.%d.part.png' % (dst, os.getpid())
    url = '%s?%s=%d%s' % (Path(page).resolve().as_uri(), param, frame, ('&' + query) if query else '')
    cmd = [browser, '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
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


def repaint(dest, key):
    layout = json.loads((CAP / (key + '.json')).read_text())
    page = dest / 'pages' / key
    page.mkdir(parents=True, exist_ok=True)
    layers = dest / 'layers'
    layers.mkdir(exist_ok=True)
    for f in ('index.html', 'overlay.js'):
        shutil.copyfile(CAP / f, page / f)
    for i, font in enumerate(layout['fonts']):
        path = 'font_%d.ttf' % i
        shutil.copyfile(ROOT / font['file'], page / path)
        font['file'] = path
    (page / 'layout.js').write_text('window.LAYOUT = ' + json.dumps(layout, ensure_ascii=False) + ';\n')
    seen = set()
    for f, h in INDEX[key].items():
        if h in seen:
            continue
        seen.add(h)
        p = layers / (h + '.png')
        err = one(os.environ['C2V_BROWSER'], page / 'index.html', str(p),
                  layout['size'], int(f), transparent=True)
        if err:
            raise RuntimeError(err)
        if hashlib.sha256(p.read_bytes()).hexdigest() != h:
            raise ValueError(f'{key} frame {f} differs from the saved layer')
    print(key, len(seen), 'layers match')


def print_shot(dest, key, frames, layers):
    layout = json.loads((CAP / (key + '.json')).read_text())
    folder = dest / 'printed' / key
    folder.mkdir(exist_ok=True, parents=True)
    for f in frames:
        h = INDEX[key].get(str(f))
        if h:
            plate = dest / 'frames' / key.split('.')[0] / f"{int(key.split('.S')[1]) * 1000 + f:04d}.png"
            print_frame(plate, layers / (h + '.png'), folder / f'{f:04d}.png', boxes(layout, f), 0.8 if key == 'J.S6' else 0.0)
    print(key, 'printed')


if __name__ == '__main__':
    cmd, target, k, *args = sys.argv[1:]
    if cmd == 'repaint':
        repaint(Path(target), k)
    else:
        print_shot(Path(target), k, [int(f) for f in args], CAP / 'layers')
