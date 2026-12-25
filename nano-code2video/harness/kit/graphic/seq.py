# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""seq.py: a 2D design sequence from a page to delivered frames. CPU only; the browser paints, this file checks.

    python3.11 seq.py new DIR [--size 3840x2160] [--fps 24]      # a starting folder: page, design.json, texts.json
    python3.11 seq.py sync DIR                                   # texts.json -> texts.js (the page reads its strings from it)
    python3.11 seq.py check-design DIR [--facts ref/FACTS.md] [--archive ref/archive/MANIFEST.json]
    python3.11 seq.py render DIR OUT [--shot S1] [--frames 1,24,48] [--width 960] [--jobs 4]      # previews
    python3.11 seq.py deliver DIR FARM [--jobs 12]               # every frame at full size, as the farm would deliver it
    python3.11 seq.py contracts DIR [OUT.json]                   # the shots of the design in the form of a scene's contracts.json
    python3.11 seq.py encode FRAMES OUT.mp4 [--fps 24] [--name f_%04d.png] [--width 1920]
    python3.11 seq.py probe

The folder of a design (DIR):
  design.json   {"size": [3840, 2160], "fps": 24, "shots": [{"id": "S1", "frames": 96, "title": "..."}],
                 "fonts": [{"family": "Text", "file": "fonts/Name.otf", "licence": "fonts/OFL.txt"}],
                 "own": ["img/drawn_by_my_code.png"]}
  index.html    draws frame N of a shot completely from its address: index.html?f=N&shot=S1 (see capture.py)
  texts.json    every text that will be readable, with its basis (see facts.py), and for each: "shot", "font"
                (a family of design.json) and "px" (font size at full size)
  texts.js      written by `sync`: the page takes its strings from here by id, so what is checked is what is painted
check-design stops a design that would put on screen a number without a source, a character its font file does
not have, type too small to read, a clock or a random number in the page, a file from the network, or a picture
that is neither the session's own nor an admitted item of the archive manifest. It writes DESIGN_OK.json with
the digest of the folder; deliver refuses a folder that changed after it.
deliver writes FARM/out/GFFF.png (G = number of the shot, FFF = frame, the farm's own numbering), a receipt
beside each frame and FARM/plan.json, so that everything after the farm treats the sequence like rendered shots.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'archive'))
import capture  # noqa: E402
import facts as factlib  # noqa: E402
import fonts as fontlib  # noqa: E402
import gfxlib  # noqa: E402

# what makes a page paint differently from run to run, or reach outside
BANNED = (('Date.now', 'a clock'), ('new Date(', 'a clock'), ('performance.now', 'a clock'), ('Math.random', 'a random number'),
          ('requestAnimationFrame', 'a clock'), ('setInterval', 'a clock'), ('animation:', 'a CSS animation'),
          ('animation-name', 'a CSS animation'), ('transition:', 'a CSS transition'), ('http://', 'a file from the network'),
          ('https://', 'a file from the network'), ('local(', 'a font taken from the system'))
ALLOWED_URLS = ('http://www.w3.org/',)                # namespace names in SVG and XML are not downloads
PAGE_FILES = ('.html', '.htm', '.js', '.css', '.svg')
SKIP = ('DESIGN_OK.json', 'CHECKED.json')
MIN_CAP_2160 = 36           # height of a capital letter in pixels on a 2160-line frame, below which type is not read


def bundle(d):
    """Digest of everything in the folder that decides the picture (previews and result files left out)."""
    d = Path(d)
    rows = []
    for p in sorted(d.rglob('*')):
        rel = p.relative_to(d).as_posix()
        if p.is_file() and not rel.startswith(('preview/', '.')) and p.name not in SKIP and '/.' not in rel:
            rows.append((rel, gfxlib.digest(p)))
    return hashlib.sha256(repr(rows).encode()).hexdigest(), [r for r, _ in rows]


def sync(d):
    """texts.json -> texts.js and design.json -> design.js: the page reads both as scripts (no file request)."""
    d = Path(d)
    texts = gfxlib.read_json(d / 'texts.json', [])
    items = texts.get('texts') if isinstance(texts, dict) else texts
    table = {str(t['id']): t['text'] for t in items or []}
    head = '// written by seq.py sync: do not edit\n'
    (d / 'texts.js').write_text(head + 'window.TEXTS = %s;\n' % json.dumps(table, indent=1, ensure_ascii=False, sort_keys=True))
    (d / 'design.js').write_text(head + 'window.DESIGN = %s;\n' % json.dumps(gfxlib.read_json(d / 'design.json', {}), indent=1, ensure_ascii=False, sort_keys=True))
    return table


def _script_value(path, name):
    js = Path(path).read_text(errors='replace') if Path(path).is_file() else ''
    m = re.search(r'window\.%s\s*=\s*(\{.*\})\s*;' % name, js, re.S)
    try:
        return json.loads(m.group(1)) if m else None
    except ValueError:
        return None


def check_design(d, facts=None, archive=None, min_cap=None):
    """Problems of a design folder, as sentences. Empty: it may be painted and delivered."""
    d = Path(d)
    bad = []
    des = gfxlib.read_json(d / 'design.json')
    if not isinstance(des, dict):
        return ['design.json is missing or not valid JSON']
    size = des.get('size') or [3840, 2160]
    shots = des.get('shots') or []
    if not shots or any(not s.get('id') or int(s.get('frames') or 0) < 1 for s in shots):
        bad.append('design.json: "shots" needs rows with "id" and "frames"')
    if any(int(s.get('frames') or 0) > 999 for s in shots):
        bad.append('a shot has more than 999 frames: split it')
    if len({s.get('id') for s in shots}) != len(shots):
        bad.append('design.json: a shot id is used twice')
    if not (d / 'index.html').is_file():
        bad.append('index.html is missing')
    for p in sorted(d.rglob('*')):
        if p.is_file() and p.suffix.lower() in PAGE_FILES and 'preview' not in p.relative_to(d).parts:
            src = p.read_text(errors='replace')
            for url in ALLOWED_URLS:
                src = src.replace(url, '')
            for token, what in BANNED:
                if token in src:
                    bad.append('%s uses %s (%s): every frame must come from its number alone' % (p.relative_to(d), what, token))
    texts = gfxlib.read_json(d / 'texts.json')
    if texts is None:
        bad.append('texts.json is missing: list every text that will be readable (an empty list if there is none)')
        texts = []
    items = (texts.get('texts') if isinstance(texts, dict) else texts) or []
    fp = Path(facts) if facts else None
    rows, fbad = factlib.check(items, fp.read_text(errors='replace') if fp and fp.is_file() else '')
    bad += fbad
    want = {str(t.get('id')): t.get('text') for t in items}
    if _script_value(d / 'texts.js', 'TEXTS') != want or _script_value(d / 'design.js', 'DESIGN') != des:
        bad.append('texts.js / design.js do not match texts.json / design.json: run `seq.py sync`')
    fam = {}
    for f in des.get('fonts') or []:
        name = f.get('family')
        path = d / str(f.get('file') or '')
        lic = d / str(f.get('licence') or '')
        if not name or not path.is_file():
            bad.append('font %s: file %s is missing' % (name, f.get('file')))
            continue
        if not f.get('licence') or not lic.is_file() or lic.stat().st_size < 200:
            bad.append('font %s: no licence text beside it ("licence": the file with the full licence)' % name)
        try:
            fam[name] = fontlib.Font(path)
        except (ValueError, IndexError, OSError) as exc:
            bad.append('font %s: %s' % (name, exc))
    floor = float(min_cap if min_cap is not None else des.get('min_cap_px') or MIN_CAP_2160 * size[1] / 2160.0)
    ids = {s.get('id') for s in shots}
    for t in items:
        tid = t.get('id')
        if t.get('shot') not in ids:
            bad.append('%s: "shot" must name a shot of design.json' % tid)
        font = fam.get(t.get('font'))
        if font is None:
            bad.append('%s: "font" must name a family of design.json (pages load fonts from files only)' % tid)
            continue
        miss = font.missing(t.get('text') or '')
        if miss:
            bad.append('%s: the font %s has no %s: it would be painted as empty boxes' % (tid, t.get('font'), ' '.join('%s (U+%04X)' % (c, ord(c)) for c in miss[:8])))
        px = float(t.get('px') or 0)
        if px <= 0:
            bad.append('%s: "px" (font size at full size) is missing' % tid)
        elif font.cap_px(px) < floor - 1e-6:
            bad.append('%s: capitals are %.0f px high at %g px; under %.0f px type is not read at this frame size' % (tid, font.cap_px(px), px, floor))
    own = set(des.get('own') or [])
    declared = {str(f.get(k)) for f in des.get('fonts') or [] for k in ('file', 'licence')}
    import archive as arch
    media = [p for p in sorted(d.rglob('*')) if p.is_file() and p.suffix.lower() in arch.MEDIA
             and p.relative_to(d).as_posix() not in own | declared and 'preview' not in p.relative_to(d).parts]
    if media:
        if not archive or not Path(archive).is_file():
            bad += ['%s is neither listed under "own" (made by your code) nor is there an archive manifest to admit it' % p.relative_to(d) for p in media]
        else:
            try:
                _, strangers = arch.use(archive, media)
                bad += ['%s is not an admitted item of the archive manifest and not listed under "own"' % Path(s).relative_to(d) for s in strangers]
            except ValueError as exc:
                bad.append(str(exc))
    digest, files = bundle(d)
    gfxlib.write_json(d / 'DESIGN_OK.json', dict(ok=not bad, bundle_sha256=digest, files=files, problems=bad, min_cap_px=floor,
                                                texts=rows, derived=[r['id'] for r in rows if r['mark'] == 'derived'],
                                                facts=str(facts) if facts else None))
    return bad


def render(d, out, shot=None, frames=None, width=None, jobs=4, force=False, browser=None, name='f_%04d.png'):
    """Paint frames of one shot (or of every shot) into out/SHOT/. Returns {(shot, frame): reason} of failures."""
    d, out = Path(d), Path(out)
    des = gfxlib.read_json(d / 'design.json')
    w, h = des.get('size') or [3840, 2160]
    if width:
        h = int(round(h * width / w / 2)) * 2
        w = int(width)
    bad = {}
    digest, _ = bundle(d)
    for s in des['shots']:
        if shot and s['id'] != shot:
            continue
        fl = [f for f in (frames or range(1, int(s['frames']) + 1)) if 1 <= f <= int(s['frames'])]
        mark = out / s['id'] / '.design'                  # pictures of another state of the folder are painted again
        same = mark.is_file() and mark.read_text() == digest
        got = capture.capture(str(d / 'index.html'), out / s['id'], fl, (w, h), jobs, name, force or not same, browser, query='shot=%s' % s['id'])
        mark.write_text(digest)
        bad.update({(s['id'], f): why for f, why in got.items()})
    return bad


def deliver(d, farm, jobs=8, browser=None):
    """Full-size frames of every shot as FARM/out/GFFF.png with receipts and FARM/plan.json."""
    d, farm = Path(d), Path(farm)
    ok = gfxlib.read_json(d / 'DESIGN_OK.json') or {}
    digest, _ = bundle(d)
    if not ok.get('ok') or ok.get('bundle_sha256') != digest:
        raise ValueError('the design was not checked, did not pass, or changed after the check: run `seq.py check-design` first')
    des = gfxlib.read_json(d / 'design.json')
    w, h = des.get('size') or [3840, 2160]
    out = farm / 'out'
    out.mkdir(parents=True, exist_ok=True)
    groups, t0 = [], time.time()
    for gi, s in enumerate(des['shots'], 1):
        n = int(s['frames'])
        tmp = farm / 'paint' / digest[:16] / s['id']          # one folder per state of the design: a re-run resumes, never reuses
        bad = capture.capture(str(d / 'index.html'), tmp, range(1, n + 1), (w, h), jobs, 'f_%04d.png', False, browser, query='shot=%s' % s['id'])
        if bad:
            raise ValueError('shot %s: %d frames were not painted, first %s' % (s['id'], len(bad), sorted(bad.items())[0]))
        for f in range(1, n + 1):
            fid = gi * 1000 + f
            src, dst = tmp / ('f_%04d.png' % f), out / ('%04d.png' % fid)
            if gfxlib.png_info(src)['alpha']:                         # the film takes pictures without an alpha channel
                p = subprocess.run([gfxlib.ffmpeg(), '-nostdin', '-v', 'error', '-threads', '1', '-y', '-i', str(src), '-frames:v', '1',
                                    '-pix_fmt', 'rgb24', '-f', 'image2', '-c:v', 'png', str(dst) + '.tmp.png'], capture_output=True, timeout=180)
                if p.returncode:
                    raise ValueError('cannot convert %s: %s' % (src, p.stderr.decode(errors='replace')[-200:]))
                os.replace(str(dst) + '.tmp.png', dst)
            else:
                shutil.copyfile(src, dst)
            gfxlib.write_json(out / ('%04d.json' % fid), dict(frame=fid, shot=s['id'], f=f, size=[w, h], sha256=gfxlib.digest(dst),
                                                             blend_sha256=digest, kind='design2d'))
        groups.append(dict(sid=s['id'], frames=n, length=n, sha256=digest, kind='design2d', title=s.get('title', '')))
    plan = dict(groups=groups, design=True, bundle_sha256=digest, seconds=round(time.time() - t0, 1), derived=ok.get('derived', []))
    gfxlib.write_json(farm / 'plan.json', plan)
    return plan


def contracts(d):
    """The shots of a design as a scene's contracts.json (what the film reads beside the farm's plan): the same
    ids and lengths as deliver's plan, the design's size as the resolution."""
    des = gfxlib.read_json(Path(d) / 'design.json') or {}
    return dict(title=str(des.get('title', '')), fps=int(des.get('fps') or 24), resolution=list(des.get('size') or [3840, 2160]), hero=None,
                shots=[dict(id=str(s['id']), title=str(s.get('title') or s['id']), frames=int(s['frames']), intent=str(s.get('intent', '')),
                            size=str(s.get('size') or 'wide'), moves=[], must_see=[]) for s in des.get('shots') or []])


def encode(frames, out, fps=24, name='f_%04d.png', width=1920):
    """An mp4 for looking at (H.264, BT.709 tags written, limited range)."""
    vf = ('scale=%d:-2:flags=lanczos+accurate_rnd:out_color_matrix=bt709:in_range=full:out_range=tv,format=yuv420p,'
          'setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv' % width)
    p = subprocess.run([gfxlib.ffmpeg(), '-nostdin', '-v', 'error', '-y', '-framerate', str(fps), '-start_number', '1', '-i', str(Path(frames) / name),
                        '-vf', vf, '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                        '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', str(out)], capture_output=True, timeout=3600)
    if p.returncode:
        raise ValueError(p.stderr.decode(errors='replace')[-400:])


def main(argv):
    ap = argparse.ArgumentParser(prog='seq.py')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('new'); a.add_argument('dir'); a.add_argument('--size', default='3840x2160'); a.add_argument('--fps', type=int, default=24)
    a = sub.add_parser('sync'); a.add_argument('dir')
    a = sub.add_parser('check-design'); a.add_argument('dir'); a.add_argument('--facts'); a.add_argument('--archive'); a.add_argument('--min-cap', type=float)
    a = sub.add_parser('render'); a.add_argument('dir'); a.add_argument('out'); a.add_argument('--shot'); a.add_argument('--frames')
    a.add_argument('--width', type=int); a.add_argument('--jobs', type=int, default=4); a.add_argument('--force', action='store_true'); a.add_argument('--browser')
    a = sub.add_parser('deliver'); a.add_argument('dir'); a.add_argument('farm'); a.add_argument('--jobs', type=int, default=8); a.add_argument('--browser')
    a = sub.add_parser('contracts'); a.add_argument('dir'); a.add_argument('out', nargs='?')
    a = sub.add_parser('encode'); a.add_argument('frames'); a.add_argument('out'); a.add_argument('--fps', type=int, default=24)
    a.add_argument('--name', default='f_%04d.png'); a.add_argument('--width', type=int, default=1920)
    sub.add_parser('probe')
    o = ap.parse_args(argv)
    try:
        if o.cmd == 'probe':
            return capture.probe()
        if o.cmd == 'new':
            d = Path(o.dir)
            if d.exists() and any(d.iterdir()):
                sys.exit('%s is not empty' % d)
            shutil.copytree(HERE / 'page', d, dirs_exist_ok=True)
            w, h = gfxlib.size_of(o.size)
            gfxlib.write_json(d / 'design.json', dict(size=[w, h], fps=o.fps, shots=[dict(id='S1', frames=96, title='')], fonts=[], own=[]))
            gfxlib.write_json(d / 'texts.json', [])
            sync(d)
            return 0
        if o.cmd == 'sync':
            print('%d texts' % len(sync(o.dir)))
            return 0
        if o.cmd == 'check-design':
            bad = check_design(o.dir, o.facts, o.archive, o.min_cap)
            for b in bad:
                print('PROBLEM', b)
            print('design %s: %d problems' % ('FAIL' if bad else 'OK', len(bad)))
            return 1 if bad else 0
        if o.cmd == 'render':
            bad = render(o.dir, o.out, o.shot, gfxlib.frame_list(o.frames) if o.frames else None, o.width, o.jobs, o.force, o.browser)
            for k, why in sorted(bad.items()):
                print('shot %s frame %d: %s' % (k[0], k[1], why), file=sys.stderr)
            return 1 if bad else 0
        if o.cmd == 'deliver':
            plan = deliver(o.dir, o.farm, o.jobs, o.browser)
            print('delivered %d frames of %d shots in %.0f s' % (sum(g['frames'] for g in plan['groups']), len(plan['groups']), plan['seconds']))
            return 0
        if o.cmd == 'contracts':
            con = contracts(o.dir)
            if o.out:
                gfxlib.write_json(o.out, con)
            print(json.dumps(con if not o.out else dict(shots=[(s['id'], s['frames']) for s in con['shots']])))
            return 0
        if o.cmd == 'encode':
            encode(o.frames, o.out, o.fps, o.name, o.width)
            return 0
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return gfxlib.NO_BROWSER if 'browser' in str(exc) else 1
    except ValueError as exc:
        print('PROBLEM', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
