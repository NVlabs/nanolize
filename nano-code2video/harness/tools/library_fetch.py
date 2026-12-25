#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Bring CC0 items into the material library: download, convert, index, contact sheets. One item at a time; what
is already there is not done again, so a run that stopped can be started once more.

    PY tools/library_fetch.py LIB [--list FILE] [ITEM ...] [--work DIR] [--streams N] [--jobs N] [--threads N]
                                  [--steps fetch,convert,index | sheets] [--redo] [--blender PATH]

    PY     any Python 3 (standard library only for this part); Blender does the converting and the sheets
    LIB    the library folder (ROOT/assets, beside ROOT/exp)
    ITEM   ph:<id>   an item of Poly Haven (model, texture set or HDRI; the kind is read from its API)
           acg:<Id>  an item of ambientCG (Material, Atlas, Decal, 3DModel, HDRI)
           followed, on a line of the list file, by fields: group=<word or two> res=2k|4k size=<metres across
           the picture, for an atlas or a texture set whose source gives none> card=<word the cut-outs are
           named with> pivot=bottom|top|left|right (the side the stalks are on; default bottom) or auto|lr|tb (the
           narrower end, of all four sides or of two) lod=no  kind=atlas (a texture set that is a sheet of cut-outs)
           origin=buried|keep (a model; without it every thing gets its origin under it, at its lowest point.
           buried: a plant, a rock, a tree whose maker put the origin at the ground line keeps it, and its roots
           or its foot stay below. keep: the maker's point stays wherever it is: a part of a kit that is joined
           by it, a thing for a wall or a ceiling. The index then says 'ground', 'top' or 'inside' per thing)
           opacity=yes|no (a texture set: keep the map that makes it see-through; default yes for the groups
           'decal ...' and 'imperfection' and no for the others, because many sets carry such a map only to mark
           one material among others: say yes for a net, a grate, a perforated sheet)
           tags=a,b  desc=<one line, to the end of the line: what the picture shows>
           A change of group, tags or desc is taken over without converting, unless the new group decides otherwise
           about the map that makes a texture set see-through; any other change needs --redo.
    --steps    fetch, convert, index (the default: all three), or sheets: the index, and every sheet drawn again
               (the step index draws only the sheets of a kind in which something changed)
    --work     where the downloads and the unpacked files go (default LIB/_raw; can be removed afterwards)
    --streams  downloads at the same time (default 1: use 1 on a login node, a few inside a batch job)
    --jobs     Blender conversions at the same time, each with --threads threads (default 1 and 8)
    --blender  the Blender to convert with (default: `blender` of the path, else this machine's install)

Only Poly Haven and ambientCG are read: each says on its licence page that every asset it offers is CC0 1.0
(the record their APIs give for one item has no licence field of its own; LIB/LICENCES.md quotes the pages). A
request carries the client name `asset-fetch/1.0` and nothing else. Nothing is sent to either site.

What it writes into LIB: models/<id>/<id>.blend, atlas/<id>/, pbr/<id>/, hdri/<id>.exr, thumbs/<kind>/<id>.jpg,
_meta/<kind>/<id>.json (the item's record: it is the mark that the item is done), and with the step `index`:
index.json (through a temporary file and a rename), hdri_light.json, sheets/<kind>_NN.jpg.

To take out an item that this tool brought in: remove its files, its picture in thumbs/ and its record in
_meta/, then run the step `index`. Items that were in the library before (they have no `fetched`) are never
dropped and never rewritten.

The same file is the script Blender runs for the steps that need it (`blender -b -P library_fetch.py -- _convert
...`, `-- _index ...`); the driver starts those itself.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

try:
    import bpy
except ImportError:                                    # the driver: plain Python
    bpy = None

UA = 'asset-fetch/1.0'
KINDS = ('hdri', 'pbr', 'space', 'model', 'atlas')    # the order of the index
PH_KIND = {0: 'hdri', 1: 'pbr', 2: 'model'}
ACG_KIND = {'Material': 'pbr', 'Decal': 'pbr', 'Atlas': 'atlas', '3DModel': 'model', 'HDRI': 'hdri'}
PH_MAPS = (('color', 'Diffuse', 'jpg'), ('rough', 'Rough', 'jpg'), ('normal', 'nor_gl', 'jpg'), ('disp', 'Displacement', 'png'),
           ('ao', 'AO', 'jpg'), ('metal', 'Metal', 'jpg'), ('opacity', 'Mask', 'jpg'))
ACG_MAPS = dict(Color='color', Roughness='rough', NormalGL='normal', Displacement='disp', AmbientOcclusion='ao',
                Metalness='metal', Opacity='opacity', Emission='emission', Scattering='translucency')
ATLAS_MAPS = ('color', 'opacity', 'normal', 'rough', 'translucency')


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


# ================================================================ the driver (plain Python)
def parse_item(line):
    """'ph:fern_02 group=fern res=4k desc=four low rosettes' -> a dict; None for a blank line or a comment."""
    line = line.strip()
    if not line or line.startswith('#'):
        return None
    desc = None
    if ' desc=' in line:
        line, desc = line.split(' desc=', 1)
    parts = line.split()
    src, _, sid = parts[0].partition(':')
    if src not in ('ph', 'acg') or not re.fullmatch(r'[A-Za-z0-9_\-]+', sid):
        raise ValueError('not an item: %r' % parts[0])
    it = dict(src=src, sid=sid, key='%s_%s' % (src, sid), id=(sid if src == 'ph' else 'acg_' + sid).lower())
    for p in parts[1:]:
        k, _, v = p.partition('=')
        it[k] = v.replace('_', ' ') if k == 'group' else v
    if desc:
        it['desc'] = desc.strip()
    return it


def get(url, dst, tries=4, min_bytes=200):
    """Download url to dst through dst.part, with curl. True when the file is there."""
    if os.path.exists(dst) and os.path.getsize(dst) >= min_bytes:
        return True
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    part = dst + '.part'
    err = ''
    for k in range(tries):
        p = subprocess.run(['curl', '-s', '-S', '-L', '-f', '-m', '1800', '--connect-timeout', '25', '-A', UA, '-o', part, url],
                           capture_output=True, text=True)
        if p.returncode == 0 and os.path.exists(part) and os.path.getsize(part) >= min_bytes:
            os.replace(part, dst)
            return True
        err = (p.stderr or '').strip()[-160:]
        time.sleep(3 + 5 * k)
    log('FAILED', url, err)
    return False


def api(url, cache):
    if not get(url, cache, min_bytes=2):
        return None
    try:
        with open(cache) as f:
            return json.load(f)
    except ValueError:
        os.remove(cache)
        return None


def fetch_ph(it, d):
    """Poly Haven: the record and the files of one item into folder d. Returns the record (item.json) or None."""
    sid = it['sid']
    info = api('https://api.polyhaven.com/info/' + sid, os.path.join(d, 'api_info.json'))
    files = api('https://api.polyhaven.com/files/' + sid, os.path.join(d, 'api_files.json'))
    if not info or not files:
        return None
    kind = PH_KIND.get(info.get('type'))
    res = it.get('res', '4k' if kind == 'hdri' else '2k').lower()
    rec = dict(it, kind=kind, res=res, source='Poly Haven', url='https://polyhaven.com/a/' + sid, licence='CC0 1.0',
               author=', '.join(sorted(info.get('authors', {}))), name=info.get('name'), fetched=time.strftime('%Y-%m-%d'),
               src_tags=sorted(set(info.get('tags', []) + info.get('categories', []))), src_desc=info.get('description') or '',
               src_category=info.get('category') or '', dims_mm=info.get('dimensions'), polycount=info.get('polycount'),
               evs=info.get('evs_cap'), whitebalance=info.get('whitebalance'), got={})
    if kind == 'model':
        try:
            b = files['blend'][res]['blend']
        except KeyError:
            log('no %s blend for' % res, sid)
            return None
        if not get(b['url'], os.path.join(d, 'src', sid + '.blend'), min_bytes=2000):
            return None
        rec['got']['blend'] = 'src/%s.blend' % sid
        light = {}                                      # 8-bit pictures of the maps the file names as EXR
        for m, v in files.items():
            for fmt in ('jpg', 'png'):
                u = v.get(res, {}).get(fmt, {}).get('url') if isinstance(v, dict) else None
                if u:
                    light.setdefault(os.path.splitext(u.rsplit('/', 1)[-1])[0], u)
        for rel, v in b.get('include', {}).items():
            if '..' in rel or rel.startswith('/'):
                continue
            stem, ext = os.path.splitext(os.path.basename(rel))
            url = v['url']
            if ext.lower() == '.exr' and stem in light:          # half the memory on the GPU, a tenth on disk
                url = light[stem]
                rel = os.path.join(os.path.dirname(rel), stem + os.path.splitext(url)[1])
            if not get(url, os.path.join(d, 'src', rel)):
                return None
        get('https://cdn.polyhaven.com/asset_img/thumbs/%s.png?width=256&height=256' % sid, os.path.join(d, 'thumb.png'), tries=2)
    elif kind == 'pbr':
        for name, key, ext in PH_MAPS:
            try:
                f = files[key][res]
                e = ext if ext in f else ('jpg' if 'jpg' in f else 'png')
                if get(f[e]['url'], os.path.join(d, 'src', '%s.%s' % (name, e))):
                    rec['got'][name] = 'src/%s.%s' % (name, e)
            except (KeyError, TypeError):
                continue
        for alt in ('coll1', 'col1', 'col_1', 'diff_1'):       # sets that come in several colours: the first one
            if 'color' not in rec['got'] and alt in files:
                try:
                    f = files[alt][res]
                    e = 'jpg' if 'jpg' in f else 'png'
                    if get(f[e]['url'], os.path.join(d, 'src', 'color.' + e)):
                        rec['got']['color'] = 'src/color.' + e
                except (KeyError, TypeError):
                    pass
        if 'color' not in rec['got']:
            log('no colour map for', sid)
            return None
        get('https://cdn.polyhaven.com/asset_img/thumbs/%s.png?width=256&height=256' % sid, os.path.join(d, 'thumb.png'), tries=2)
    elif kind == 'hdri':
        try:
            url = files['hdri'][res]['exr']['url']
        except KeyError:
            log('no %s exr for' % res, sid)
            return None
        if not get(url, os.path.join(d, 'src', sid + '.exr'), min_bytes=1e6):
            return None
        rec['got']['hdri'] = 'src/%s.exr' % sid
    else:
        log('unknown kind of', sid, info.get('type'))
        return None
    return rec


def fetch_acg(it, d):
    """ambientCG: the record and the archive of one item into folder d, unpacked into d/src (flat names only)."""
    sid = it['sid']
    a = api('https://ambientcg.com/api/v2/full_json?id=%s&include=tagData,dimensionsData,displayData,downloadData' % sid,
            os.path.join(d, 'api_info.json'))
    v = ((a or {}).get('foundAssets') or [None])[0]
    if not v or v.get('assetId') != sid:
        log('no record for', sid)
        return None
    kind = ACG_KIND.get(v.get('dataType'))
    res = it.get('res', '4k' if kind == 'hdri' else '2k').upper()
    downs = {}
    for cat in v.get('downloadFolders', {}).get('default', {}).get('downloadFiletypeCategories', {}).values():
        for f in cat.get('downloads', []):
            downs[f['attribute']] = f
    want = ['%s-JPG' % res, 'SQ-%s-JPG' % res, 'HQ-%s-JPG' % res, 'LQ-%s-JPG' % res] if kind != 'hdri' else ['%s_HDR' % res, '%s-HDR' % res]
    pick = [w for w in want if w in downs]
    if kind == 'model':                                 # every quality the source has is one level of detail
        pick = [w for w in ('HQ-%s-JPG' % res, 'SQ-%s-JPG' % res, 'LQ-%s-JPG' % res) if w in downs] or pick[:1]
    else:
        pick = pick[:1]
    if not kind or not pick:
        log('nothing to take for', sid, v.get('dataType'), sorted(downs)[:12])
        return None
    rec = dict(it, kind=kind, res=res.lower(), source='ambientCG', url='https://ambientcg.com/a/' + sid, licence='CC0 1.0',
               author='ambientCG (Lennart Demes)', name=v.get('displayName'), fetched=time.strftime('%Y-%m-%d'),
               src_tags=[t for t in v.get('tags', []) if not t.isdigit()], src_desc=v.get('description') or '',
               src_category=v.get('displayCategory') or v.get('dataType'), data_type=v.get('dataType'),
               dims_cm=[v.get('dimensionX'), v.get('dimensionY'), v.get('dimensionZ')], got={}, packs=[])
    for w in pick:
        f = downs[w]
        name = os.path.basename(f['fileName'])
        dst = os.path.join(d, name)
        if not get(f['downloadLink'], dst, min_bytes=1000):
            return None
        if name.lower().endswith('.zip'):
            sub = os.path.join(d, 'src', w)
            os.makedirs(sub, exist_ok=True)
            try:
                with zipfile.ZipFile(dst) as zf:
                    for n in zf.namelist():
                        base = os.path.basename(n)       # flat: no folder of the archive is trusted
                        if not base or os.path.splitext(base)[1].lower() not in ('.jpg', '.png', '.obj', '.exr', '.hdr'):
                            continue
                        with open(os.path.join(sub, base), 'wb') as o:
                            o.write(zf.read(n))
            except zipfile.BadZipFile:
                os.remove(dst)
                log('bad archive', name)
                return None
            rec['packs'].append('src/' + w)
        else:
            os.makedirs(os.path.join(d, 'src'), exist_ok=True)
            os.replace(dst, os.path.join(d, 'src', name))
            rec['got']['hdri'] = 'src/' + name
    return rec


def fetch(it, work):
    d = os.path.join(work, it['key'])
    done = os.path.join(d, 'item.json')
    if os.path.exists(done):
        with open(done) as f:
            rec = json.load(f)
        if rec.get('res') == it.get('res', rec.get('res')).lower():
            return rec
        shutil.rmtree(d)                                # another resolution is asked for: the item is fetched anew
    os.makedirs(d, exist_ok=True)
    rec = fetch_ph(it, d) if it['src'] == 'ph' else fetch_acg(it, d)
    if rec:
        with open(done + '.tmp', 'w') as f:
            json.dump(rec, f, indent=1)
        os.replace(done + '.tmp', done)
        log('fetched', it['key'], rec['kind'], rec['res'])
    return rec


def run_blender(blender, threads, args, logfile):
    # --disable-autoexec: a downloaded file never runs the scripts and drivers its makers left in it
    cmd = [blender, '-b', '--factory-startup', '--disable-autoexec', '-noaudio', '-t', str(threads), '--python-exit-code', '1',
           '-P', os.path.abspath(__file__), '--'] + args
    with open(logfile, 'w') as lf:
        return subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT).returncode


def main(argv):
    from concurrent.futures import ThreadPoolExecutor
    o = dict(work=None, streams=1, jobs=1, threads=8, steps='fetch,convert,index', redo=False, blender=None, list=None)
    items, pos, i = [], [], 0
    while i < len(argv):
        a = argv[i]
        if a == '--redo':
            o['redo'] = True
        elif a.startswith('--') and a[2:] in o:
            i += 1
            o[a[2:]] = argv[i]
        else:
            pos.append(a)
        i += 1
    if not pos:
        print(__doc__)
        return 2
    lib = os.path.abspath(pos[0])
    work = os.path.abspath(o['work'] or os.path.join(lib, '_raw'))
    if not (o['blender'] or shutil.which('blender')):                       # a session has it on its path, a compute node has not:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # there the site file says where it is
        import siteconf
        o['blender'] = siteconf.site().blender + '/blender'
    o['blender'] = o['blender'] or shutil.which('blender')
    lines = pos[1:]
    if o['list']:
        with open(o['list']) as f:
            lines += f.read().splitlines()
    for ln in lines:
        it = parse_item(ln)
        if it and it['key'] not in [x['key'] for x in items]:
            items.append(it)
    steps = o['steps'].split(',')
    os.makedirs(os.path.join(work, 'logs'), exist_ok=True)
    recs = {}
    if 'fetch' in steps:
        with ThreadPoolExecutor(max_workers=int(o['streams'])) as ex:
            for it, rec in zip(items, ex.map(lambda x: fetch(x, work), items)):
                if rec:
                    recs[it['key']] = rec
        log('fetch: %d of %d items are here' % (len(recs), len(items)))
    if 'convert' in steps:
        def conv(it):
            p = os.path.join(work, it['key'], 'item.json')
            if not os.path.exists(p):
                return it['key'], 'not fetched'
            with open(p) as f:
                rec = json.load(f)
            rec.update({k: v for k, v in it.items() if k not in ('src', 'sid', 'key', 'id')})    # the list's fields win
            with open(p + '.use', 'w') as f:
                json.dump(rec, f, indent=1)
            meta = os.path.join(lib, '_meta', rec['kind'], rec['id'] + '.json')
            if os.path.exists(meta) and not o['redo']:
                with open(meta) as f:
                    m = json.load(f)
                lab = labels(rec)
                same = rec['kind'] != 'pbr' or see_through(rec, m.get('group', '')) == see_through(rec, lab['group'])
                if m.get('res', rec.get('res')) == rec.get('res') and same:       # only the words changed: no need to convert again
                    if all(m.get(k) == v for k, v in lab.items()):
                        return it['key'], 'there'
                    m.update(lab)
                    with open(meta + '.tmp', 'w') as f:
                        json.dump(m, f, indent=1)
                    os.replace(meta + '.tmp', meta)
                    return it['key'], 'described'
            rc = run_blender(o['blender'], o['threads'], ['_convert', lib, os.path.join(work, it['key'])], os.path.join(work, 'logs', it['key'] + '.log'))
            return it['key'], 'ok' if rc == 0 and os.path.exists(meta) else 'FAILED (see %s)' % os.path.join(work, 'logs', it['key'] + '.log')
        with ThreadPoolExecutor(max_workers=int(o['jobs'])) as ex:
            for key, state in ex.map(conv, items):
                log('convert', key, state)
    if 'index' in steps or 'sheets' in steps:
        rc = run_blender(o['blender'], o['threads'], ['_index', lib] + (['redraw'] if 'sheets' in steps else []), os.path.join(work, 'logs', '_index.log'))
        with open(os.path.join(work, 'logs', '_index.log')) as f:
            tail = [ln for ln in f.read().splitlines() if ln.startswith('INDEX')]
        log('index', 'ok' if rc == 0 else 'FAILED', *tail[-3:])
        return rc
    return 0


# ================================================================ inside Blender: pictures
def _oiio():
    import OpenImageIO as oiio
    return oiio


def read_image(path, channels=3):
    """A picture as a float array (h, w, channels), top row first, values as stored (0..1 for 8-bit files)."""
    import numpy as np
    oiio = _oiio()
    buf = oiio.ImageBuf(path)
    if buf.has_error:
        raise IOError('%s: %s' % (path, buf.geterror()))
    a = np.asarray(buf.get_pixels(oiio.FLOAT), dtype=np.float32)
    if a.ndim == 2:
        a = a[..., None]
    if a.shape[2] < channels:
        a = np.concatenate([a] + [a[..., -1:]] * (channels - a.shape[2]), axis=2) if a.shape[2] == 1 else \
            np.concatenate([a, np.ones(a.shape[:2] + (channels - a.shape[2],), np.float32)], axis=2)
    return a[..., :channels]


def write_image(path, a, quality=88):
    """Write a uint8 array (h, w, 3) as JPEG or PNG, through a temporary file."""
    import numpy as np
    oiio = _oiio()
    a = np.ascontiguousarray(a, dtype=np.uint8)
    h, w, c = a.shape
    spec = oiio.ImageSpec(w, h, c, oiio.UINT8)
    spec.attribute('CompressionQuality', quality)
    tmp = os.path.join(os.path.dirname(path), '.tmp_' + os.path.basename(path))
    out = oiio.ImageOutput.create(tmp)
    if not out or not out.open(tmp, spec):
        raise IOError('cannot write ' + path)
    out.write_image(a)
    out.close()
    os.replace(tmp, path)


def resize(a, w, h):
    """Area-average down (or nearest up) to w x h; a is (H, W, C) float."""
    import numpy as np
    H, W = a.shape[:2]
    ys = (np.arange(h + 1) * H / h).astype(int)
    xs = (np.arange(w + 1) * W / w).astype(int)
    if H >= h and W >= w:
        c = np.cumsum(np.cumsum(np.pad(a.astype(np.float64), ((1, 0), (1, 0), (0, 0))), axis=0), axis=1)
        ys2, xs2 = np.maximum(ys[1:], ys[:-1] + 1), np.maximum(xs[1:], xs[:-1] + 1)
        s = c[ys2][:, xs2] - c[ys[:-1]][:, xs2] - c[ys2][:, xs[:-1]] + c[ys[:-1]][:, xs[:-1]]
        n = ((ys2 - ys[:-1])[:, None] * (xs2 - xs[:-1])[None, :])[..., None]
        return (s / n).astype(np.float32)
    return a[np.minimum(ys[:-1], H - 1)][:, np.minimum(xs[:-1], W - 1)]


def fit(a, cell):
    """The picture reduced to fit a square of `cell` pixels, keeping its shape."""
    h, w = a.shape[:2]
    k = min(cell / w, cell / h)
    return resize(a, max(1, int(round(w * k))), max(1, int(round(h * k))))


def to8(a, gamma=False):
    import numpy as np
    a = np.clip(a, 0.0, 1.0)
    if gamma:
        a = a ** (1 / 2.2)
    return (a * 255.0 + 0.5).astype(np.uint8)


def draw_texts(w, h, texts, font_path=None):
    """Text over a transparent picture of w x h: texts = [(x, y_top, size, (r, g, b), string)]. Returns the
    picture as float (h, w, 4), top row first. Blender's own text drawing is used (blf into an image buffer)."""
    import blf
    import imbuf
    import tempfile
    font = 0
    if font_path and os.path.exists(font_path):
        font = blf.load(font_path)
        font = 0 if font < 0 else font
    ib = imbuf.new((w, h))
    with blf.bind_imbuf(font, ib, display_name='sRGB'):
        for x, y, size, col, s in texts:
            blf.size(font, size)
            blf.color(font, col[0], col[1], col[2], 1.0)
            blf.position(font, x, h - y - size, 0)
            blf.draw_buffer(font, s)
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, 'text.png')
        imbuf.write(ib, filepath=p)
        return read_image(p, 4)


def text_width(s, size, font_path=None):
    import blf
    font = 0
    if font_path and os.path.exists(font_path):
        font = max(0, blf.load(font_path))
    blf.size(font, size)
    return blf.dimensions(font, s)[0]


# ================================================================ inside Blender: an atlas
def components(mask):
    """Connected regions of a boolean picture (8-neighbours): a list of (x0, y0, x1, y1, pixels), by rows of runs."""
    import numpy as np
    h, w = mask.shape
    parent, box = [], []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    prev = []
    for y in range(h):
        row = mask[y]
        d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        starts, ends = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
        cur = []
        j = 0
        for s, e in zip(starts.tolist(), ends.tolist()):
            lab = len(parent)
            parent.append(lab)
            box.append([s, y, e, y + 1, e - s])
            while j < len(prev) and prev[j][1] < s:           # runs of the row above that end before this one starts
                j += 1
            k = j
            while k < len(prev) and prev[k][0] <= e:
                a, b = find(prev[k][2]), find(lab)
                if a != b:
                    parent[b] = a
                k += 1
            cur.append((s, e, lab))
        prev = cur
    out = {}
    for i, b in enumerate(box):
        r = find(i)
        if r not in out:
            out[r] = list(b)
        else:
            o = out[r]
            o[0], o[1], o[2], o[3], o[4] = min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3]), o[4] + b[4]
    return [tuple(v) for v in out.values()]


def find_cards(opacity, word='card', pivot='bottom'):
    """The cut-outs of an opacity map (float (H, W), 1 = opaque): a list of dicts with `uv` [u0, v0, u1, v1] (v up,
    as Blender's UVs), `pivot` [u, v] (where the cut-out is attached: the end of its stalk) and `fill` (the share
    of the rectangle that is opaque), in reading order."""
    import numpy as np
    H, W = opacity.shape
    k = max(1, int(math.ceil(max(H, W) / 1024)))
    hh, ww = H // k, W // k
    small = opacity[:hh * k, :ww * k].reshape(hh, k, ww, k).max(axis=(1, 3)) > 0.5      # max: thin stalks survive
    comps = [c for c in components(small)]
    big = sorted(comps, key=lambda c: -c[4])
    keep = []
    for c in big:                                       # a fragment whose middle lies in a bigger region's box joins it
        cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        host = next((q for q in keep if q[0] <= cx <= q[2] and q[1] <= cy <= q[3]), None)
        if host is not None:
            host[0], host[1], host[2], host[3], host[4] = min(host[0], c[0]), min(host[1], c[1]), max(host[2], c[2]), max(host[3], c[3]), host[4] + c[4]
        elif c[4] >= 0.0004 * hh * ww and (c[2] - c[0]) >= 0.012 * ww and (c[3] - c[1]) >= 0.012 * hh:
            keep.append(list(c))
    rows = sorted(keep, key=lambda c: c[1])
    order, line = [], []
    for c in rows:                                      # reading order: lines of boxes that overlap in height
        if line and c[1] > min(q[3] for q in line) - 0.25 * (c[3] - c[1]):
            order += sorted(line, key=lambda q: q[0])
            line = []
        line.append(c)
    order += sorted(line, key=lambda q: q[0])
    cards = []
    for n, c in enumerate(order):
        x0, y0, x1, y1 = max(0, c[0] - 1), max(0, c[1] - 1), min(ww, c[2] + 1), min(hh, c[3] + 1)
        m = small[y0:y1, x0:x1]
        side = pivot if pivot in ('bottom', 'top', 'left', 'right') else _stalk_side(m, dict(lr=('left', 'right'), tb=('bottom', 'top')).get(pivot))
        px, py = _stalk_end(m, side)
        cards.append(dict(name='%s_%02d' % (word, n + 1),
                          uv=[round(x0 * k / W, 5), round(1 - y1 * k / H, 5), round(x1 * k / W, 5), round(1 - y0 * k / H, 5)],
                          pivot=[round((x0 + px) * k / W, 5), round(1 - (y0 + py) * k / H, 5)], side=side,
                          fill=round(float((opacity[y0 * k:y1 * k, x0 * k:x1 * k] > 0.5).mean()), 3)))     # of the picture itself
    return cards


def _stalk_side(m, among=None):
    """Which side of a cut-out its stalk leaves from: the side whose outer band holds the narrowest opaque part
    (`among`: only these sides are looked at)."""
    import numpy as np
    h, w = m.shape
    best, side = None, (among or ['bottom'])[0]
    for name, band, along in (('bottom', m[h - max(1, h // 12):, :], 1), ('top', m[:max(1, h // 12), :], 1),
                              ('left', m[:, :max(1, w // 12)], 0), ('right', m[:, w - max(1, w // 12):], 0)):
        prof = band.any(axis=0 if along else 1)
        if not prof.any() or (among and name not in among):
            continue
        idx = np.nonzero(prof)[0]
        width = (idx[-1] - idx[0] + 1) / max(1, prof.size)
        score = width + (0.0 if name == 'bottom' else 0.02)      # a tie goes to the bottom, where most stalks are
        if best is None or score < best:
            best, side = score, name
    return side


def _stalk_end(m, side):
    """The middle of the opaque pixels in the outermost rows (or columns) of the cut-out at that side, in pixels.
    The rectangle may have an empty rim, so the rows are counted from the first one that holds something."""
    import numpy as np
    h, w = m.shape
    across = side in ('bottom', 'top')
    full = np.nonzero(m.any(axis=1 if across else 0))[0]          # the rows (columns) that hold anything
    if not full.size:
        return (w / 2, h if side == 'bottom' else 0) if across else (0 if side == 'left' else w, h / 2)
    n = max(1, (h if across else w) // 50)
    a, b = (max(0, full[-1] - n + 1), full[-1] + 1) if side in ('bottom', 'right') else (full[0], full[0] + n)
    idx = np.nonzero((m[a:b, :] if across else m[:, a:b]).any(axis=0 if across else 1))[0]
    mid = float(idx.mean()) + 0.5
    return (mid, h if side == 'bottom' else 0) if across else (0 if side == 'left' else w, mid)


def check_picture(color, opacity, cards, size, font_path=None, names=True):
    """The atlas over a dark checker with every cut-out's rectangle, pivot and name: uint8 (size, size, 3)."""
    import numpy as np
    h = w = size
    col, opa = resize(color, w, h), resize(opacity[..., None], w, h)
    yy, xx = np.mgrid[0:h, 0:w]
    check = np.where(((yy // 16) + (xx // 16)) % 2 == 0, 0.16, 0.22)[..., None].astype(np.float32)
    out = col * opa + check * (1 - opa)
    for c in cards:
        x0, x1 = int(c['uv'][0] * w), min(w - 1, int(c['uv'][2] * w))
        y0, y1 = int((1 - c['uv'][3]) * h), min(h - 1, int((1 - c['uv'][1]) * h))
        out[y0, x0:x1 + 1] = out[y1, x0:x1 + 1] = out[y0:y1 + 1, x0] = out[y0:y1 + 1, x1] = (1.0, 0.85, 0.1)
        px, py = int(c['pivot'][0] * w), int((1 - c['pivot'][1]) * h)
        r = max(2, size // 200)
        out[max(0, py - r):py + r + 1, max(0, px - r):px + r + 1] = (1.0, 0.15, 0.1)
    img = to8(out)
    if names:
        fs = max(9, size // 64)
        t = draw_texts(w, h, [(int(c['uv'][0] * w) + 3, int((1 - c['uv'][3]) * h) + 2, fs, (1, 1, 1), c['name'].rsplit('_', 1)[-1]) for c in cards], font_path)
        img = to8(img / 255.0 * (1 - t[..., 3:]) + t[..., :3] * t[..., 3:])
    return img


def convert_atlas(rec, raw, lib):
    import numpy as np
    src = os.path.join(raw, rec['packs'][0])
    files = {}
    for n in sorted(os.listdir(src)):
        stem, ext = os.path.splitext(n)
        kind = ACG_MAPS.get(stem.rsplit('_', 1)[-1])
        if kind in ATLAS_MAPS and ext.lower() in ('.jpg', '.png'):
            files[kind] = n
    if 'color' not in files or 'opacity' not in files:
        raise ValueError('%s has no colour or no opacity map: %s' % (rec['id'], sorted(os.listdir(src))))
    color, opacity = read_image(os.path.join(src, files['color'])), read_image(os.path.join(src, files['opacity']), 1)[..., 0]
    cards = find_cards(opacity, rec.get('card', 'card'), rec.get('pivot', 'bottom'))
    if not cards:
        raise ValueError('no cut-out found in ' + rec['id'])
    dx = float((rec.get('dims_cm') or [0])[0] or 0) / 100.0
    across, known = (dx, 'source') if dx > 0 else (float(rec.get('size', 0) or 0), 'estimate')
    if across <= 0:
        across, known = 0.5, 'unknown'                  # nothing says how large the photographed sheet was
    H, W = opacity.shape
    for c in cards:
        c['size_m'] = [round((c['uv'][2] - c['uv'][0]) * across, 4), round((c['uv'][3] - c['uv'][1]) * across * H / W, 4)]
    d = os.path.join(lib, 'atlas', rec['id'])
    os.makedirs(d, exist_ok=True)
    out = {}
    for kind, n in files.items():
        ext = os.path.splitext(n)[1].lower()
        with open(os.path.join(src, n), 'rb') as f, open(os.path.join(d, kind + ext), 'wb') as o:
            o.write(f.read())
        out[kind] = 'atlas/%s/%s%s' % (rec['id'], kind, ext)
    font = os.path.join(lib, 'fonts', 'Inter', 'Inter-Regular.ttf')
    write_image(os.path.join(d, 'cards.jpg'), check_picture(color, opacity, cards, 1024, font))
    out['cards_picture'] = 'atlas/%s/cards.jpg' % rec['id']
    with open(os.path.join(d, 'cards.json'), 'w') as f:
        json.dump(cards, f, indent=1)
    out['cards'] = 'atlas/%s/cards.json' % rec['id']
    os.makedirs(os.path.join(lib, 'thumbs', 'atlas'), exist_ok=True)
    write_image(os.path.join(lib, 'thumbs', 'atlas', rec['id'] + '.jpg'), check_picture(color, opacity, cards, 300, font, names=False))
    longest = max(max(c['size_m']) for c in cards)
    return dict(resolution=[W, H], files=out, size_m=round(across, 3), size_from=known, cards=len(cards),
                card_m=[round(min(max(c['size_m']) for c in cards), 3), round(longest, 3)],
                mb=round(sum(os.path.getsize(os.path.join(lib, p)) for p in out.values()) / 1e6, 1))


# ================================================================ inside Blender: a texture set, an HDRI
def patch_m(rec):
    """The two sides of the photographed patch in metres, [across, up], where the source gives both; else None.
    `size_m` keeps the first alone, and a patch that is not square was then laid out as if it were."""
    d, per_m = (rec.get('dims_mm'), 1000.0) if rec.get('source') == 'Poly Haven' else (rec.get('dims_cm'), 100.0)
    try:
        x, y = float(d[0]) / per_m, float(d[1]) / per_m
    except (TypeError, ValueError, IndexError):
        return None
    return [round(x, 3), round(y, 3)] if x > 0 and y > 0 else None


def convert_pbr(rec, raw, lib):
    d = os.path.join(lib, 'pbr', rec['id'])
    os.makedirs(d, exist_ok=True)
    out, preview = {}, os.path.join(raw, 'thumb.png')
    holes = see_through(rec, labels(rec)['group'])
    if rec['source'] == 'Poly Haven':
        for kind, rel in rec['got'].items():
            if kind == 'opacity' and not holes:
                continue
            ext = os.path.splitext(rel)[1]
            with open(os.path.join(raw, rel), 'rb') as f, open(os.path.join(d, kind + ext), 'wb') as o:
                o.write(f.read())
            out[kind] = 'pbr/%s/%s%s' % (rec['id'], kind, ext)
        dim = rec.get('dims_mm') or [0]
        size = round(float(dim[0]) / 1000, 3) if dim and dim[0] else None
        known = 'source'
    else:
        src = os.path.join(raw, rec['packs'][0])
        for n in sorted(os.listdir(src)):
            stem, ext = os.path.splitext(n)
            kind = ACG_MAPS.get(stem.rsplit('_', 1)[-1])
            if kind == 'opacity' and not holes:
                continue
            if kind and kind != 'translucency' and ext.lower() in ('.jpg', '.png'):
                with open(os.path.join(src, n), 'rb') as f, open(os.path.join(d, kind + ext.lower()), 'wb') as o:
                    o.write(f.read())
                out[kind] = 'pbr/%s/%s%s' % (rec['id'], kind, ext.lower())
            elif stem == rec['sid'] and ext.lower() == '.png':
                preview = os.path.join(src, n)
        dx = float((rec.get('dims_cm') or [0])[0] or 0)
        size = round(dx / 100, 3) if dx else (float(rec['size']) if rec.get('size') else None)
        known = 'source' if dx else 'estimate'
    first = out.get('color') or out.get('rough') or out.get('opacity') or (sorted(out.values()) or [None])[0]
    if not first:
        raise ValueError('no maps in ' + rec['id'])
    for n in os.listdir(d):                              # a map of an earlier conversion that is no longer wanted
        if 'pbr/%s/%s' % (rec['id'], n) not in out.values():
            os.remove(os.path.join(d, n))
    os.makedirs(os.path.join(lib, 'thumbs', 'pbr'), exist_ok=True)
    try:
        a = read_image(preview, 4)
        a = a[..., :3] * a[..., 3:]                      # the previews stand on black, as the older ones do
    except (IOError, OSError):
        a = read_image(os.path.join(lib, first))
        s = min(a.shape[:2])
        a = a[(a.shape[0] - s) // 2:(a.shape[0] + s) // 2, (a.shape[1] - s) // 2:(a.shape[1] + s) // 2]
    write_image(os.path.join(lib, 'thumbs', 'pbr', rec['id'] + '.jpg'), to8(fit(a, 256)))
    oiio = _oiio()
    spec = oiio.ImageBuf(os.path.join(lib, first)).spec()
    made = dict(resolution=[spec.width, spec.height], files=out, size_m=size)
    if size:
        made['size_from'] = known
    if patch_m(rec):
        made['extent_m'] = patch_m(rec)
    return made


def measure_light(a):
    """What an environment picture does to a level white floor (the same measures as the older entries of
    hdri_light.json): a is (h, w, 3) linear, top row first."""
    import numpy as np
    a = a[::-1]                                          # row 0 is the bottom of the picture from here on
    h, w = a.shape[:2]
    lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    el = (np.arange(h) + 0.5) / h * math.pi - math.pi / 2
    dom = np.cos(el) * (math.pi / h) * (2 * math.pi / w)                 # solid angle of a pixel in each row
    up = el > 0
    contrib = lum[up] * (np.sin(el[up]) * dom[up])[:, None]              # what each sky pixel adds to a level floor
    E = float(contrib.sum())
    flat = np.sort(contrib.ravel())[::-1]
    k = max(1, int(0.005 * flat.size))
    small = lum[:h // 16 * 16, :w // 16 * 16].reshape(h // 16, 16, w // 16, 16).mean(axis=(1, 3))   # the brightest patch, not one hot pixel
    j, i = np.unravel_index(int(np.argmax(small)), small.shape)
    u, v = (i + 0.5) / small.shape[1], (j + 0.5) / small.shape[0]
    az = math.degrees(-2 * math.pi * (u - 0.5))
    return dict(floor=round(E / math.pi, 5), sun_azimuth_deg=round(az % 360, 1), sun_elevation_deg=round(math.degrees(math.pi * (v - 0.5)), 1),
                sun_share=round(float(flat[:k].sum()) / max(E, 1e-12), 3), mean=round(float((lum * dom[:, None]).sum() / (4 * math.pi)), 5),
                max=round(float(lum.max()), 2))


def convert_hdri(rec, raw, lib):
    import numpy as np
    src = os.path.join(raw, rec['got']['hdri'])
    dst = os.path.join(lib, 'hdri', rec['id'] + '.exr')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    a = read_image(src)
    if not src.lower().endswith('.exr'):
        raise ValueError('%s is not an EXR' % src)
    with open(src, 'rb') as f, open(dst + '.tmp', 'wb') as o:
        o.write(f.read())
    os.replace(dst + '.tmp', dst)
    light = measure_light(a)
    t = resize(a, 256, 128)
    os.makedirs(os.path.join(lib, 'thumbs', 'hdri'), exist_ok=True)
    write_image(os.path.join(lib, 'thumbs', 'hdri', rec['id'] + '.jpg'), to8(t / 0.12 * 0.5, gamma=True))
    return dict(resolution=[a.shape[1], a.shape[0]], files=dict(hdri='hdri/%s.exr' % rec['id']), mb=round(os.path.getsize(dst) / 1e6, 1),
                evs=rec.get('evs'), whitebalance=rec.get('whitebalance'), light=light)


# ================================================================ inside Blender: a model
def _world_box(objs):
    from mathutils import Vector
    lo, hi = Vector((1e9, 1e9, 1e9)), Vector((-1e9, -1e9, -1e9))
    for o in objs:
        m = o.matrix_world if o.parent is not None else o.matrix_basis     # true also for an object that is hidden
        for c in o.bound_box:
            p = m @ Vector(c)
            lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
    return lo, hi


def _tris(me):
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def _select(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


_SCATTER = ('GeometryNodeObjectInfo', 'GeometryNodeCollectionInfo', 'GeometryNodeInstanceOnPoints', 'GeometryNodeDistributePointsOnFaces')


def _scatters(o):
    """True for an object that a node modifier builds out of other objects (a demonstration that strews the model
    over a patch of ground): that is not the model. A node modifier that only smooths or shades ('Smooth by
    Angle', which most files carry) leaves the object what it is."""
    for m in o.modifiers:
        if m.type != 'NODES' or m.node_group is None:
            continue
        todo, seen = [m.node_group], set()
        while todo:
            g = todo.pop()
            if g.name in seen:
                continue
            seen.add(g.name)
            for n in g.nodes:
                if n.bl_idname in _SCATTER:
                    return True
                if n.bl_idname == 'GeometryNodeGroup' and n.node_tree is not None:
                    todo.append(n.node_tree)
    return False


def _rig_handles():
    """Names of the objects that only draw the handles of a rig: the shapes an armature gives its bones, and what
    lies in a collection the makers call `wdg_...` (arrows, and words such as "Open" and "Close" cut as meshes).
    They are an animator's controls beside the thing, not part of it."""
    names = set()
    for o in bpy.data.objects:
        if o.type == 'ARMATURE' and o.pose:
            names.update(b.custom_shape.name for b in o.pose.bones if b.custom_shape)
        if o.name.startswith('wdg_'):
            names.add(o.name)
    for c in bpy.data.collections:
        if c.name.startswith('wdg_'):
            names.update(o.name for o in c.all_objects)
    return names


def _source_objects(sid):
    """The objects of the source file that are the model: those of the collection named like the item (or of its
    `_static` collection), without demonstration objects that scatter the others and without a rig's handles."""
    handles = _rig_handles()

    def plain(o):
        # Text objects are left out: in the source files they are notes and
        # rig labels ("Open", "Close"), not part of the thing.
        return (o.type in ('MESH', 'CURVE', 'SURFACE') and o.name not in handles and not _scatters(o)
                and not (o.type == 'MESH' and len(o.data.polygons) == 0))
    for name in (sid, sid + '_static', sid + '_geometry'):
        col = bpy.data.collections.get(name)
        if col:
            objs = [o for o in col.all_objects if plain(o)]
            if objs:
                return objs
    objs = [o for o in bpy.data.objects if plain(o)]
    if not objs:                                         # everything is made by node modifiers: they are applied
        col = bpy.data.collections.get(sid)
        objs = [o for o in (col.all_objects if col else bpy.data.objects) if o.type == 'MESH' and o.name not in handles]
    return objs


def _pieces(objs):
    """Group the objects into things: an object with its children is one thing, and things whose boxes overlap by
    a third of the smaller footprint are one thing too (a chair of three loose parts). Returns lists of objects."""
    root = {}
    for o in objs:
        r = o
        while r.parent is not None:
            r = r.parent
        root.setdefault(r.name, []).append(o)
    groups = list(root.values())
    boxes = [_world_box(g) for g in groups]
    parent = list(range(len(groups)))

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i in range(len(groups)):
        for j in range(i):
            (a0, a1), (b0, b1) = boxes[i], boxes[j]
            ox = min(a1.x, b1.x) - max(a0.x, b0.x)
            oy = min(a1.y, b1.y) - max(a0.y, b0.y)
            oz = min(a1.z, b1.z) - max(a0.z, b0.z)
            if ox > 0 and oy > 0 and oz > -0.01:
                small = min((a1.x - a0.x) * (a1.y - a0.y), (b1.x - b0.x) * (b1.y - b0.y))
                if ox * oy > 0.33 * max(small, 1e-9):
                    parent[find(i)] = find(j)
    out = {}
    for i, g in enumerate(groups):
        out.setdefault(find(i), []).extend(g)
    return list(out.values())


CARDS_MIN = 24                                           # fewer see-through loose parts than this are not foliage
PART_MIN = 0.005                                         # a part with this share of a thing's surface is one to keep,
PART_REACH = 0.1                                         # and one as long as this share of the thing (an aerial, a handle)
LONG_MAX = 24                                            # more long parts than this are no aerials: blades of grass
PART = 'lib_part'                                        # a face attribute while a level is made: the part of the face


def _cut_out_slots(me):
    """The material slots of a mesh that are see-through in places: leaves and petals on cards, also glass."""
    out = set()
    for i, m in enumerate(me.materials):
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if (n.type == 'BSDF_PRINCIPLED' and n.inputs['Alpha'].is_linked) or n.type in ('BSDF_TRANSPARENT', 'BSDF_TRANSLUCENT'):
                    out.add(i)
    return out


def _parts(me):
    """The loose parts of a mesh: (the part of every face, the area of every part, whether every part is a card:
    made of see-through material alone, the box round every part: its lowest and its highest corner)."""
    import bmesh
    import numpy as np
    slots = _cut_out_slots(me)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    part, area, card = [-1] * len(bm.faces), [], []
    for f in bm.faces:
        if part[f.index] >= 0:
            continue
        n, stack, a, c = len(area), [f], 0.0, bool(slots)
        part[f.index] = n
        while stack:
            g = stack.pop()
            a += g.calc_area()
            c = c and g.material_index in slots
            for e in g.edges:
                for q in e.link_faces:
                    if part[q.index] < 0:
                        part[q.index] = n
                        stack.append(q)
        area.append(a)
        card.append(c)
    bm.free()
    part = np.array(part, np.int32)
    mid = np.zeros(3 * len(part), np.float32)
    me.polygons.foreach_get('center', mid)
    mid = mid.reshape(-1, 3)
    order = np.argsort(part, kind='stable')              # the faces part by part
    start = np.searchsorted(part[order], np.arange(len(area)))
    return part, np.array(area), np.array(card, bool), np.minimum.reduceat(mid[order], start), np.maximum.reduceat(mid[order], start)


def _without(me_src, faces, part=None):
    """A copy of a mesh without the faces whose numbers are given. With `part` every face of the copy carries the
    number of its part, through whatever is done to the copy later."""
    import bmesh
    me = me_src.copy()
    if part is not None:
        (me.attributes.get(PART) or me.attributes.new(PART, 'INT', 'FACE')).data.foreach_set('value', part)
    if len(faces):
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in faces.tolist()], context='FACES')
        bm.to_mesh(me)
        bm.free()
    return me


def _collapse(me, ratio, name):
    """The mesh with its edges collapsed until `ratio` of the faces is left (the Decimate modifier, which keeps
    UV seams as well as it can). The mesh that is given is used up."""
    if ratio >= 0.98:
        me.name = name
        return me
    ob = bpy.data.objects.new('tmp_lod', me)
    bpy.context.scene.collection.objects.link(ob)
    try:
        mod = ob.modifiers.new('dec', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.ratio = max(0.01, min(1.0, ratio))
        mod.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    finally:
        bpy.data.objects.remove(ob)
    for k in list(me.keys()):
        new[k] = me[k]
    bpy.data.meshes.remove(me)
    new.name = name
    return new


def _joined(a, b, name):
    """One mesh of two that have the same materials in the same slots. Both are used up."""
    obs = []
    for me in (a, b):
        ob = bpy.data.objects.new('tmp_lod', me)
        bpy.context.scene.collection.objects.link(ob)
        obs.append(ob)
    bpy.context.view_layer.update()                      # the layer still lists the objects that were removed before
    _select(obs, obs[0])
    bpy.ops.object.join()
    me = obs[0].data
    bpy.data.objects.remove(obs[0])
    if b.users == 0:
        bpy.data.meshes.remove(b)
    me.name = name
    return me


def _solid(me_src, name, ratio, parts, gone=None):
    """The mesh, without the faces `gone`, collapsed to `ratio` of its faces. The collapse folds what is thin (a
    board, a blade, a pane of glass, an aerial) until nothing is left of it, or a rag. So a part of some size
    (PART_MIN of the surface, or one of a few that are PART_REACH of the thing long) whose surface is no longer
    about what it was is put back as its makers made it."""
    import numpy as np
    part, area, card, lo, hi = parts
    here = np.ones(len(area), bool)
    if gone is not None:
        here[np.unique(part[gone])] = False
    new = _collapse(_without(me_src, np.zeros(0, np.int64) if gone is None else gone, part), ratio, name)
    ids, left = np.zeros(len(new.polygons), np.int32), np.zeros(len(new.polygons), np.float32)
    new.attributes[PART].data.foreach_get('value', ids)
    new.polygons.foreach_get('area', left)
    after = np.bincount(ids, weights=left, minlength=len(area))
    large = area >= PART_MIN * area[here].sum()
    long = here & ((hi - lo).max(axis=1) >= PART_REACH * float((hi[here].max(axis=0) - lo[here].min(axis=0)).max()))
    if long.sum() <= LONG_MAX:                           # a few: an aerial, a handle. Many are twigs or blades, and may go
        large |= long
    lost = here & large & ((after < 0.4 * area) | (after > 1.6 * area))
    if lost.any():
        rest = _without(new, np.nonzero(lost[ids])[0])            # what the collapse left of them goes
        back = _without(me_src, np.nonzero(~lost[part])[0])
        bpy.data.meshes.remove(new)
        new = _joined(rest, back, name)
        print('LOD %s: %d of %d parts put back whole' % (me_src.name, int(lost.sum()), int(here.sum())))
    if new.attributes.get(PART):
        new.attributes.remove(new.attributes[PART])
    return new


def _outline_differs(me, lighter, share=0.12):
    """Whether the box round a lighter level is not the box round the thing, by `share` of its largest side."""
    import numpy as np
    boxes = []
    for m in (me, lighter):
        co = np.zeros(3 * len(m.vertices), np.float32)
        m.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        boxes.append((co.min(axis=0), co.max(axis=0)))
    (lo, hi), (lo2, hi2) = boxes
    return float(max(np.abs(lo - lo2).max(), np.abs(hi - hi2).max())) > share * float((hi - lo).max())


def _lighter(me_src, name, ratio, parts):
    """A lighter copy of a mesh: its edges collapsed until `ratio` of the faces is left (_solid). Foliage is the
    exception. Its leaves are cards with a cut-out picture, and collapsing cards tears them. So where a mesh
    has many loose parts made of see-through material alone (`parts`, from _parts), some of those are dropped
    whole, the largest kept first, and what stays of them is collapsed mildly. Every other part (a trunk, a
    twig, a pot) is collapsed as any solid thing. A lighter level drops the cards a heavier one dropped and
    more, never others."""
    import random
    import numpy as np
    part, area, card, lo, hi = parts
    cards = [int(i) for i in np.argsort(-area, kind='stable') if card[i]]           # largest first
    if len(cards) < CARDS_MIN:
        return _solid(me_src, name, ratio, parts)
    rnd = random.Random(len(cards))
    keep_share = max(0.12, ratio ** 0.5)                 # half of the saving comes from dropping cards
    first = max(1, int(0.2 * len(cards) * keep_share))
    stays = np.zeros(len(area), bool)
    for i, c in enumerate(cards):                        # a draw for every card, so that the levels agree
        if rnd.random() <= keep_share or i < first:
            stays[c] = True
    for axis in range(3):                                # the outermost cards stay: the outline is theirs
        stays[cards[int(np.argmin(lo[cards, axis]))]] = stays[cards[int(np.argmax(hi[cards, axis]))]] = True
    leaves = _collapse(_without(me_src, np.nonzero(~stays[part])[0]), ratio / keep_share, name)
    if card.all():
        return leaves
    return _joined(_solid(me_src, name, ratio, parts, np.nonzero(card[part])[0]), leaves, name)


def _figure(height=1.8):
    """A flat outline of a standing person, `height` tall, in the XZ plane with its feet at the origin."""
    import bmesh
    pts = [(-0.10, 0.0), (-0.02, 0.0), (0.0, 0.82), (0.02, 0.0), (0.10, 0.0), (0.17, 0.86), (0.19, 1.0), (0.22, 1.42),
           (0.30, 0.86), (0.37, 0.88), (0.27, 1.50), (0.08, 1.56), (0.06, 1.62), (0.11, 1.68), (0.11, 1.75), (0.06, 1.80),
           (-0.06, 1.80), (-0.11, 1.75), (-0.11, 1.68), (-0.06, 1.62), (-0.08, 1.56), (-0.27, 1.50), (-0.37, 0.88),
           (-0.30, 0.86), (-0.22, 1.42), (-0.19, 1.0), (-0.17, 0.86)]
    me = bpy.data.meshes.new('LIBSTUDIO_figure')
    bm = bmesh.new()
    k = height / 1.8
    f = bm.faces.new([bm.verts.new((x * k, 0.0, z * k)) for x, z in pts])
    bmesh.ops.triangulate(bm, faces=[f])
    bm.to_mesh(me)
    bm.free()
    return me


def _flat_material(name, cols):
    """A material that shows plain colours whatever the light: bands along the object's X when two are given."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, em = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeEmission')
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    em.inputs['Strength'].default_value = 1.0
    if len(cols) == 1:
        em.inputs['Color'].default_value = tuple(cols[0]) + (1.0,)
    else:
        tc, sep, sc5, fr, gt, mix = (nt.nodes.new(k) for k in ('ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeMath',
                                                               'ShaderNodeMath', 'ShaderNodeMath', 'ShaderNodeMix'))
        nt.links.new(tc.outputs['Generated'], sep.inputs[0])
        sc5.operation, fr.operation, gt.operation = 'MULTIPLY', 'FRACT', 'GREATER_THAN'      # ten bands along the stick
        sc5.inputs[1].default_value, gt.inputs[1].default_value = 5.0, 0.5
        nt.links.new(sep.outputs[0], sc5.inputs[0])
        nt.links.new(sc5.outputs[0], fr.inputs[0])
        nt.links.new(fr.outputs[0], gt.inputs[0])
        mix.data_type = 'RGBA'
        nt.links.new(gt.outputs[0], mix.inputs[0])
        mix.inputs[6].default_value, mix.inputs[7].default_value = tuple(cols[0]) + (1.0,), tuple(cols[1]) + (1.0,)
        nt.links.new(mix.outputs[2], em.inputs['Color'])
    return m


def render_thumb(objs, path, px=380, samples=32, largest=None, floor_z=None):
    """The objects under one neutral light on a grey floor, with a scale beside them: a blue outline of a person
    of 1.8 m for large things, a red and white stick of 1 m (bands of 10 cm) for middle ones, a yellow and black
    stick of 10 cm (bands of 1 cm) for small ones. Everything it adds is removed again."""
    from mathutils import Vector
    sc = bpy.context.scene
    lo, hi = _world_box(objs)
    ext = hi - lo
    big = max(ext.x, ext.y, ext.z)
    one = largest or big                                 # the size of the largest single thing decides the scale shown
    made = []

    def add(name, data):
        ob = bpy.data.objects.new('LIBSTUDIO_' + name, data)
        sc.collection.objects.link(ob)
        made.append(ob)
        return ob
    import bmesh
    me = bpy.data.meshes.new('LIBSTUDIO_floor')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=max(60.0 * big, 5.0))
    bm.to_mesh(me)
    bm.free()
    floor = add('floor', me)
    if floor_z is not None:                              # what is under the floor is not part of the picture's box
        lo.z = max(lo.z, floor_z)
    floor.location = (0, 0, lo.z - 0.0005 * big)
    fm = bpy.data.materials.new('LIBSTUDIO_floor')
    fm.use_nodes = True
    b = fm.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.22, 0.22, 0.22, 1)
    b.inputs['Roughness'].default_value = 0.9
    me.materials.append(fm)
    az, elv = math.radians(-35), math.radians(28)
    direction = Vector((math.sin(az) * math.cos(elv), -math.cos(az) * math.cos(elv), math.sin(elv)))     # towards the camera
    right = direction.cross(Vector((0, 0, 1))).normalized() * -1.0          # to the right in the picture
    up = right.cross(direction).normalized() * -1.0
    near = Vector((direction.x, direction.y, 0)).normalized()               # towards the camera, along the floor
    mid = (lo + hi) / 2
    box = [Vector((x, y, z)) - mid for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    half_w, half_d = max(abs(p.dot(right)) for p in box), max(p.dot(near) for p in box)
    turn = math.atan2(right.y, right.x)
    if one >= 1.2:                                       # the person stands left of everything, turned to the camera
        ref = add('figure', _figure())
        ref.data.materials.append(_flat_material('LIBSTUDIO_blue', [(0.05, 0.32, 0.85)]))
        ref.location = Vector((mid.x, mid.y, lo.z)) - right * (half_w + 0.55)
        ref.rotation_euler = (0, 0, turn)
    else:                                                # the stick lies in front of everything, across the picture
        length, cols = (1.0, [(0.85, 0.05, 0.03), (0.9, 0.9, 0.9)]) if one >= 0.25 else (0.1, [(0.9, 0.75, 0.02), (0.02, 0.02, 0.02)])
        sm = bpy.data.meshes.new('LIBSTUDIO_stick')
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bm.to_mesh(sm)
        bm.free()
        ref = add('stick', sm)
        ref.scale = (length, length * 0.03, length * 0.03)
        ref.location = Vector((mid.x, mid.y, lo.z + length * 0.015)) + near * (half_d + 0.05 * big + length * 0.05)
        ref.rotation_euler = (0, 0, turn)
        sm.materials.append(_flat_material('LIBSTUDIO_bands', cols))
    bpy.context.view_layer.update()
    lo2, hi2 = _world_box(objs + [ref])
    lo2.z = max(lo2.z, lo.z)
    cam = bpy.data.cameras.new('LIBSTUDIO_cam')
    cam.lens = 70
    cam.sensor_width = 36
    co = add('cam', cam)
    corners = [Vector((x, y, z)) for x in (lo2.x, hi2.x) for y in (lo2.y, hi2.y) for z in (lo2.z, hi2.z)]
    c, t = (lo2 + hi2) / 2, 18.0 / 70.0
    for _ in range(3):                                   # the nearest place from which every corner is in the frame
        rel = [p - c for p in corners]
        dist = max(max(abs(r.dot(right)), abs(r.dot(up))) / t + r.dot(direction) for r in rel) * 1.04
        xs = [r.dot(right) / (dist - r.dot(direction)) for r in rel]
        ys = [r.dot(up) / (dist - r.dot(direction)) for r in rel]
        c = c + right * ((max(xs) + min(xs)) / 2 * dist) + up * ((max(ys) + min(ys)) / 2 * dist)
    co.location = c + direction * dist
    co.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    cam.clip_start, cam.clip_end = max(0.001, dist * 0.02), dist + 100 * big + 100
    sun = bpy.data.lights.new('LIBSTUDIO_sun', 'SUN')
    sun.energy, sun.angle = 1.1, math.radians(12)
    so = add('sun', sun)
    so.rotation_euler = (math.radians(48), 0, math.radians(-70))
    world = bpy.data.worlds.new('LIBSTUDIO_world')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.82, 0.88, 1.0, 1)
    bg.inputs['Strength'].default_value = 0.35
    old_world, sc.world, sc.camera = sc.world, world, co
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 24
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    sc.world, sc.camera = old_world, None
    for ob in made:
        data = ob.data
        bpy.data.objects.remove(ob)
        if data is not None and data.users == 0:
            bpy.data.batch_remove([data])
    bpy.data.worlds.remove(world)
    for m in [m for m in bpy.data.materials if m.name.startswith('LIBSTUDIO_')]:
        bpy.data.materials.remove(m)


def _import_obj_packs(rec, raw):
    """ambientCG models: one OBJ per quality, with its pictures beside it. Returns {lod: [objects]}."""
    out = {}
    for lod, rel in enumerate(rec['packs']):
        d = os.path.join(raw, rel)
        objs_before = set(bpy.data.objects)
        obj = next((n for n in sorted(os.listdir(d)) if n.lower().endswith('.obj')), None)
        if not obj:
            raise ValueError('no OBJ in ' + rel)
        bpy.ops.wm.obj_import(filepath=os.path.join(d, obj), forward_axis='NEGATIVE_Z', up_axis='Y')
        new = [o for o in bpy.data.objects if o not in objs_before and o.type == 'MESH']
        maps = {}
        for n in sorted(os.listdir(d)):
            kind = ACG_MAPS.get(os.path.splitext(n)[0].rsplit('_', 1)[-1])
            if kind:
                maps[kind] = os.path.join(d, n)
        mat = bpy.data.materials.new('%s_LOD%d' % (rec['id'], lod))
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes['Principled BSDF']

        def tex(kind, cs):
            if kind not in maps:
                return None
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = bpy.data.images.load(maps[kind])
            t.image.colorspace_settings.name = cs
            return t
        col, rgh, nor, aom, met = tex('color', 'sRGB'), tex('rough', 'Non-Color'), tex('normal', 'Non-Color'), tex('ao', 'Non-Color'), tex('metal', 'Non-Color')
        if col and aom:
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
            mx.inputs[0].default_value = 0.6
            nt.links.new(col.outputs[0], mx.inputs[6])
            nt.links.new(aom.outputs[0], mx.inputs[7])
            nt.links.new(mx.outputs[2], bsdf.inputs['Base Color'])
        elif col:
            nt.links.new(col.outputs[0], bsdf.inputs['Base Color'])
        if rgh:
            nt.links.new(rgh.outputs[0], bsdf.inputs['Roughness'])
        else:
            bsdf.inputs['Roughness'].default_value = 0.7
        if met:
            nt.links.new(met.outputs[0], bsdf.inputs['Metallic'])
        if nor:
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nt.links.new(nor.outputs[0], nm.inputs['Color'])
            nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
        for o in new:
            o.data.materials.clear()
            o.data.materials.append(mat)
            for p in o.data.polygons:
                p.use_smooth = True
        out[lod] = new
    return out


def _strip(objs):
    """Take out of the file what the model's faces do not use. A source file may carry a material in a slot that
    no face has (a trial: a UV checker, an older copy whose pictures lie on its maker's disk), and things that
    only a 'fake user' keeps (brushes, a grease pencil material, the pictures of tools) or that are scripts.
    The levels of one thing keep the same list of materials."""
    import numpy as np
    things = {}
    for o in objs:
        things.setdefault(o['asset_piece'], []).append(o.data)
    for meshes in things.values():
        used = []
        for me in meshes:
            idx = np.zeros(len(me.polygons), np.int32)
            me.polygons.foreach_get('material_index', idx)
            used.append(set(idx.tolist()))
        alike = len({len(me.materials) for me in meshes}) == 1
        for me, own in zip(meshes, used):
            keep = set().union(*used) if alike else own
            for i in reversed(range(len(me.materials))):
                if i not in keep:
                    me.materials.pop(index=i)            # the faces' numbers follow
    for t in list(bpy.data.texts):
        bpy.data.texts.remove(t)
    for kind in ('materials', 'images', 'textures', 'node_groups', 'brushes', 'palettes', 'linestyles', 'actions', 'worlds',
                 'grease_pencils', 'grease_pencils_v3', 'curves', 'fonts', 'cameras', 'lights', 'armatures', 'meshes',
                 'paint_curves', 'particles', 'movieclips', 'sounds', 'masks', 'cache_files', 'lattices', 'metaballs',
                 'volumes', 'pointclouds', 'hair_curves', 'lightprobes', 'speakers'):
        for idb in getattr(bpy.data, kind, ()):
            if idb.use_fake_user and idb.library is None:
                idb.use_fake_user = False
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)


def convert_model(rec, raw, lib):
    from mathutils import Matrix, Vector
    name = rec['id']
    if rec['source'] == 'Poly Haven':
        bpy.ops.wm.open_mainfile(filepath=os.path.join(raw, rec['got']['blend']), load_ui=False, use_scripts=False)
        for img in bpy.data.images:                      # the 8-bit picture that was fetched in place of an EXR
            p = bpy.path.abspath(img.filepath)
            if p and not os.path.exists(p):
                for ext in ('.jpg', '.png'):
                    q = os.path.splitext(p)[0] + ext
                    if os.path.exists(q):
                        cs = img.colorspace_settings.name
                        img.filepath = q
                        img.reload()
                        img.colorspace_settings.name = cs
                        break
        levels = {0: _source_objects(rec['sid'])}
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        levels = _import_obj_packs(rec, raw)
    sc = bpy.context.scene
    if not levels[0]:
        raise ValueError('no mesh object found in the source of ' + name)
    for old in list(bpy.data.collections):
        if old.name == name:
            old.name = 'src_' + old.name
    # ---- every level: real meshes, no parents, joined into things, rotation and scale applied
    things = {}                                          # lod -> [object]
    for lod, objs in sorted(levels.items()):
        for o in objs:
            if o.name not in sc.collection.objects:
                sc.collection.objects.link(o)
            o.hide_viewport = o.hide_select = o.hide_render = False
        bpy.context.view_layer.update()
        for o in objs:
            o.hide_set(False)
        for lc in bpy.context.view_layer.layer_collection.children:
            lc.exclude = False
        _select(objs)
        bpy.ops.object.make_single_user(object=True, obdata=True)
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
        # a curve that only guides (the path of a cable) has become a mesh without faces: it is no thing
        groups = _pieces([o for o in objs if o.type == 'MESH' and len(o.data.polygons) > 0])
        done = []
        for g in groups:
            g.sort(key=lambda o: -len(o.data.polygons))
            if len(g) > 1:
                _select(g, g[0])
                bpy.ops.object.join()
            _select([g[0]])
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            done.append(g[0])
        things[lod] = done
    if len(things) > 1 and len({len(v) for v in things.values()}) != 1:
        raise ValueError('the levels of %s have different numbers of things' % name)
    # ---- names, origins, a compact lay-out
    base = things[0]
    base.sort(key=lambda o: o.name)
    for lod in things:
        if lod:
            things[lod].sort(key=lambda o: o.name)
    # ---- `<thing>_lod1` beside `<thing>` is the makers' own lighter version of it: a level of that thing, not a
    # thing. It is laid over the thing (the file shows the two side by side); one that is not lighter is left out.
    spare = {}                                           # name of a thing -> its lighter versions, heaviest first
    if len(things) == 1:
        by_name = {o.name.lower(): o for o in base}
        for o in list(base):
            m = re.match(r'(.+)_lod([1-9])$', o.name.lower())
            first = by_name.get(m.group(1)) or by_name.get(m.group(1) + '_lod0') if m else None
            if first is not None:
                base.remove(o)
                spare.setdefault(first.name, []).append(o)
        for first_name, more in spare.items():
            lo, hi = _world_box([bpy.data.objects[first_name]])
            least, keep = _tris(bpy.data.objects[first_name].data), []
            for n, o in sorted(((_tris(q.data), q) for q in more), key=lambda t: -t[0]):
                if n < least:
                    l2, h2 = _world_box([o])
                    o.location += Vector(((lo.x + hi.x - l2.x - h2.x) / 2, (lo.y + hi.y - l2.y - h2.y) / 2, lo.z - l2.z))
                    least = n
                    keep.append(o)
            spare[first_name] = keep
        bpy.context.view_layer.update()
    used, pieces = set(), []
    mode = rec.get('origin', 'base')
    if mode not in ('base', 'buried', 'keep'):
        raise ValueError('origin=%s: base, buried or keep' % mode)
    for i, o in enumerate(base):
        lo, hi = _world_box([o])
        at = o.matrix_world.translation.copy()
        inside = lo.x - 0.1 * (hi.x - lo.x) <= at.x <= hi.x + 0.1 * (hi.x - lo.x) and lo.y - 0.1 * (hi.y - lo.y) <= at.y <= hi.y + 0.1 * (hi.y - lo.y) \
            and lo.z - 0.02 <= at.z <= hi.z + 0.02
        ext = hi - lo
        rel = (at.z - lo.z) / ext.z if ext.z > 1e-6 else 0.0
        # Where the origin goes. A made thing stands on it: the lowest point, under the maker's origin. A plant, a
        # rock or a tree (origin=buried) keeps a maker's origin low in the thing: it is the ground line, and what
        # is under it is roots and the buried foot. origin=keep leaves the maker's point where it is: a part made
        # to be joined to others, a thing for a wall or a ceiling, a stump scanned with its soil.
        kept = inside and (mode == 'keep' or (mode == 'buried' and rel <= 0.3))
        if not inside:                                   # an origin somewhere else in the source's lay-out
            at = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        elif not kept:
            at = Vector((at.x, at.y, lo.z))
        pn = re.sub(r'[^a-z0-9_]+', '_', o.name.lower()).strip('_') if len(base) > 1 else name
        if not pn.startswith(name):
            pn = name + '_' + pn
        pn = re.sub(r'_(geo|static|lod0)$', '', pn)
        if len(pn) > 48:                                 # Blender cuts names at 63 characters, and '_LOD2' must fit
            pn = '%s_%02d' % (name[:44], i + 1)
        while pn in used:
            pn += 'x'
        used.add(pn)
        pieces.append(dict(name=pn, at=at, lo=lo - at, hi=hi - at, own=kept and mode == 'keep',
                           objs=[things[lod][i] for lod in sorted(things)] + spare.get(o.name, [])))
    area = sum((p['hi'].x - p['lo'].x) * (p['hi'].y - p['lo'].y) for p in pieces)
    gap = 0.12 * math.sqrt(area / len(pieces))
    limit = math.sqrt(area) * 1.25 + gap * len(pieces) ** 0.5
    x = y = row = 0.0
    for p in pieces:                                     # rows of at most `limit` width; every thing at its own place
        w, d = p['hi'].x - p['lo'].x, p['hi'].y - p['lo'].y
        if x > 0 and x + w > limit:
            x, y, row = 0.0, y - row - gap, 0.0
        p['home'] = Vector((x - p['lo'].x, y - d - p['lo'].y, 0.0))
        x, row = x + w + gap, max(row, d)
    los = [p['home'] + p['lo'] for p in pieces]
    his = [p['home'] + p['hi'] for p in pieces]
    mid = Vector(((min(v.x for v in los) + max(v.x for v in his)) / 2, (min(v.y for v in los) + max(v.y for v in his)) / 2, 0.0))
    col = bpy.data.collections.new(name)
    sc.collection.children.link(col)
    want_lods = rec.get('lod', 'yes') != 'no' and len(things) == 1
    meta_pieces, all_objs, show = [], [], []
    for p in pieces:
        home = p['home'] - mid if len(pieces) > 1 else Vector((0.0, 0.0, 0.0))
        meshes = []
        for o in p['objs']:
            delta = p['at'] - o.matrix_world.translation
            o.data.transform(Matrix.Translation(-delta))
            meshes.append(o.data)
            bpy.data.objects.remove(o)
        tri0 = _tris(meshes[0])
        if want_lods and tri0 > 1200 and len(meshes) == 1:      # no lighter version came with it: made here
            parts = _parts(meshes[0])
            for ratio in (0.25, 0.06):
                if tri0 * ratio < 150 and ratio < 0.25:
                    break
                try:
                    new = _lighter(meshes[0], 'tmp', max(ratio, 300.0 / tri0), parts)
                except Exception as e:
                    print('LOD failed', p['name'], repr(e))
                    break
                if _tris(new) > 0.9 * _tris(meshes[-1]):          # nothing is won: this thing does not bear it
                    print('LOD %s: no level %d, it would be no lighter' % (p['name'], len(meshes)))
                    bpy.data.meshes.remove(new)
                    break
                if _outline_differs(meshes[0], new):
                    print('LOD %s: no level %d, its outline is not that of the thing' % (p['name'], len(meshes)))
                    bpy.data.meshes.remove(new)
                    break
                meshes.append(new)
        tris = []
        for lod, me in enumerate(meshes):
            me.name = '%s_LOD%d' % (p['name'], lod)
            me['asset_model'], me['asset_piece'], me['asset_lod'] = name, p['name'], lod
            me['asset_home'] = [round(v, 5) for v in home]
            ob = bpy.data.objects.new(me.name, me)
            ob.location = home
            ob['asset_model'], ob['asset_piece'], ob['asset_lod'] = name, p['name'], lod
            col.objects.link(ob)
            ob.hide_render = ob.hide_viewport = lod > 0
            all_objs.append(ob)
            tris.append(_tris(me))
            if lod == 0:
                show.append(ob)
        ext = p['hi'] - p['lo']
        below = max(0.0, -p['lo'].z)
        meta_pieces.append(dict(name=p['name'], size_m=[round(ext.x, 3), round(ext.y, 3), round(ext.z, 3)], tris=tris, below_m=round(below, 3),
                                origin='ground' if not p['own'] or below <= max(0.005, 0.02 * ext.z) else 'top' if p['hi'].z < 0.1 * ext.z else 'inside'))
    # ---- nothing else stays in the file
    for o in [o for o in bpy.data.objects if o not in all_objs]:
        bpy.data.objects.remove(o)
    for c in [c for c in bpy.data.collections if c != col]:
        bpy.data.collections.remove(c)
    fresh = bpy.data.scenes.new('library')               # the source's own render settings must not colour the picture
    fresh.collection.children.link(col)
    for s in [s for s in bpy.data.scenes if s != fresh]:
        bpy.data.scenes.remove(s)
    sc = bpy.context.scene
    _strip(all_objs)
    for m in bpy.data.materials:
        if m.users:
            m['asset_model'], m['asset_material'] = name, m.name
    bpy.context.view_layer.update()
    os.makedirs(os.path.join(lib, 'thumbs', 'model'), exist_ok=True)
    biggest = max(max(p['hi'] - p['lo']) for p in pieces)
    hangs = any(p['origin'] != 'ground' for p in meta_pieces)     # then the floor of the picture lies under the lowest point
    render_thumb(show, os.path.join(lib, 'thumbs', 'model', name + '.jpg'), largest=biggest, floor_z=None if hangs else 0.0)
    if os.environ.get('LIB_LODPIC') and max(len(p['tris']) for p in meta_pieces) > 1:     # the levels of the largest thing side by side
        p = max(meta_pieces, key=lambda q: q['size_m'][0] * q['size_m'][1] * q['size_m'][2])
        row = [o for o in all_objs if o['asset_piece'] == p['name']]
        keep = [(o, o.location.copy()) for o in row]
        for o in all_objs:
            o.hide_render = o not in row
        for i, o in enumerate(row):
            o.location = (i * 1.15 * p['size_m'][0], 0, 0)
        bpy.context.view_layer.update()
        render_thumb(row, os.path.join(os.environ['LIB_LODPIC'], name + '.jpg'), px=384, largest=biggest, floor_z=None if hangs else 0.0)
        for o, at in keep:
            o.location = at
    for ob in all_objs:
        ob.hide_render = ob.hide_viewport = ob['asset_lod'] > 0
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    missing = []
    for img in bpy.data.images:
        if img.source == 'FILE' and not img.packed_file:
            try:
                img.pack()
            except RuntimeError:
                missing.append(img.name)
    d = os.path.join(lib, 'models', name)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, '.tmp_' + name + '.blend')
    bpy.ops.wm.save_as_mainfile(filepath=tmp, compress=True, copy=True, relative_remap=False)
    os.replace(tmp, os.path.join(d, name + '.blend'))
    res = max([max(i.size[:]) for i in bpy.data.images if i.size[0]] or [0])
    lods = max(len(p['tris']) for p in meta_pieces)
    largest = max(meta_pieces, key=lambda p: p['size_m'][0] * p['size_m'][1] * p['size_m'][2])
    return dict(resolution=[res, res], files=dict(blend='models/%s/%s.blend' % (name, name)), size_m=largest['size_m'],
                tris=sum(p['tris'][0] for p in meta_pieces), lods=lods, pieces=meta_pieces, images=len(bpy.data.images),
                materials=sorted(m.name for m in bpy.data.materials), missing=missing, source_polys=rec.get('polycount'),
                mb=round(os.path.getsize(os.path.join(d, name + '.blend')) / 1e6, 1))


# ================================================================ inside Blender: one item, the index, the sheets
def _words(text):
    return [w for w in re.split(r'[^a-z0-9]+', text.lower()) if w]


def labels(rec):
    """group, tags, description of an item and where the description is from: the list's fields first, then
    what the source says."""
    group = rec.get('group') or (rec.get('src_category') or rec['kind']).split('/')[-1].lower()
    tags = sorted(set(_words(group) + [t.lower() for t in rec.get('src_tags', [])] + [t for t in rec.get('tags', '').split(',') if t]))
    desc = rec.get('desc') or (rec.get('src_desc') or rec.get('name') or rec['id']).replace('Free (CC0) ', '').replace('Free ', '', 1)
    if rec['source'] == 'ambientCG' and not rec.get('desc'):
        desc = '%s (%s)' % (rec.get('name') or rec['sid'], rec.get('src_category'))
    return dict(group=group, tags=tags, desc=desc, desc_from='picture' if rec.get('desc') else 'source')


def see_through(rec, group):
    """Is the opacity map of a texture set kept? The kit makes a surface see-through wherever that map is dark, so a
    map that only marks the grass among the stones, or the paint on the metal, must not be kept under that name."""
    return rec.get('opacity', 'yes' if group.startswith('decal') or group == 'imperfection' else 'no') == 'yes'


def convert(lib, raw):
    with open(os.path.join(raw, 'item.json.use')) as f:
        rec = json.load(f)
    kind = rec['kind']
    made = dict(model=convert_model, atlas=convert_atlas, pbr=convert_pbr, hdri=convert_hdri)[kind](rec, raw, lib)
    lab = labels(rec)
    meta = dict(id=rec['id'], kind=kind, group=lab['group'], tags=lab['tags'], source=rec['source'], url=rec['url'], licence=rec['licence'])
    light = made.pop('light', None)
    meta.update(made)
    meta.update(desc=lab['desc'], desc_from=lab['desc_from'], author=rec.get('author'), fetched=rec.get('fetched'), source_id=rec['sid'], res=rec.get('res'))
    if light:
        meta['light'] = light
    os.makedirs(os.path.join(lib, '_meta', kind), exist_ok=True)
    p = os.path.join(lib, '_meta', kind, rec['id'] + '.json')
    with open(p + '.tmp', 'w') as f:
        json.dump(meta, f, indent=1)
    os.replace(p + '.tmp', p)
    print('CONVERTED', rec['id'], kind, {k: v for k, v in made.items() if k in ('tris', 'lods', 'mb', 'cards', 'size_m', 'missing')})


def sheet(lib, kind, items, cols, rows, cell, lines, font_path, note=''):
    """Contact sheets of one kind: thumbs/<kind>/<id>.jpg in a grid, the name under each picture and under it the
    lines the caller gives (`lines(item)` -> list of strings). Returns the sheets' names."""
    import numpy as np
    label = 16 + 14 * (1 + len(lines(items[0]))) if items else 46
    per, out = cols * rows, []
    os.makedirs(os.path.join(lib, 'sheets'), exist_ok=True)
    notes, cur = [], ''                                  # the note under the grid, broken into lines as wide as the sheet
    for word in note.split():
        if cur and text_width(cur + ' ' + word, 13, font_path) > cols * (cell + 8) - 8:
            notes.append(cur)
            cur = word
        else:
            cur = (cur + ' ' + word).strip()
    if cur:
        notes.append(cur)
    for k in range(0, len(items), per):
        part = items[k:k + per]
        r = (len(part) + cols - 1) // cols
        W, H = cols * (cell + 8) + 8, r * (cell + label + 8) + 8 + (2 + 16 * len(notes) if notes else 0)
        canvas = np.full((H, W, 3), 24 / 255.0, np.float32)
        texts = []
        for i, it in enumerate(part):
            x, y = 8 + (i % cols) * (cell + 8), 8 + (i // cols) * (cell + label + 8)
            t = os.path.join(lib, 'thumbs', kind, it['id'] + '.jpg')
            if os.path.exists(t):
                im = fit(read_image(t), cell)
                oy, ox = y + (cell - im.shape[0]) // 2, x + (cell - im.shape[1]) // 2
                canvas[oy:oy + im.shape[0], ox:ox + im.shape[1]] = im
            name, cur, ln = [], '', 0                   # the whole name, broken at an underscore when it is too long
            for word in it['id'].replace('_', '_ ').split(' '):
                if cur and text_width(cur + word, 13, font_path) > cell:
                    name.append(cur)
                    cur = word
                else:
                    cur += word
            name.append(cur)
            for ln, s in enumerate(name[:2]):
                texts.append((x, y + cell + 2 + 14 * ln, 13, (0.92, 0.92, 0.92), s))
            for j, s in enumerate(lines(it)):
                texts.append((x, y + cell + 2 + 14 * (ln + 1 + j), 13, (0.59, 0.59, 0.59), s))
        for j, s in enumerate(notes):
            texts.append((8, H - 4 - 16 * (len(notes) - j), 13, (0.75, 0.75, 0.75), s))
        t = draw_texts(W, H, texts, font_path)
        canvas = canvas * (1 - t[..., 3:]) + t[..., :3] * t[..., 3:]
        fn = '%s_%02d.jpg' % (kind, k // per + 1)
        write_image(os.path.join(lib, 'sheets', fn), to8(canvas), quality=86)
        out.append('sheets/' + fn)
    k = len(out) + 1                                     # sheets of an earlier, longer list
    while os.path.exists(os.path.join(lib, 'sheets', '%s_%02d.jpg' % (kind, k))):
        os.remove(os.path.join(lib, 'sheets', '%s_%02d.jpg' % (kind, k)))
        k += 1
    return out


def _short(n):
    return '%.1fM' % (n / 1e6) if n >= 1e6 else '%dk' % round(n / 1e3) if n >= 1e4 else '%.1fk' % (n / 1e3) if n >= 1e3 else str(n)


def build_index(lib, redraw=False):
    """Join the records in _meta/ into index.json (older items keep their records as they are), measure what is
    new in hdri_light.json, draw the sheets of every kind that changed; with `redraw` those of every kind that
    holds something this tool brought in."""
    with open(os.path.join(lib, 'index.json')) as f:
        idx = json.load(f)
    have = {it['id']: it for it in idx['items']}
    changed = set()
    for iid, it in list(have.items()):                   # taken out again: only what this tool brought in can go
        if it.get('fetched') and not os.path.exists(os.path.join(lib, '_meta', it['kind'], iid + '.json')):
            del have[iid]
            changed.add(it['kind'])
            print('INDEX drops', iid, '(its record in _meta/ is gone)')
    for kind in KINDS:
        d = os.path.join(lib, '_meta', kind)
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if not n.endswith('.json'):
                continue
            with open(os.path.join(d, n)) as f:
                it = json.load(f)
            if not all(os.path.exists(os.path.join(lib, p)) for p in it['files'].values()):
                print('INDEX skips', it['id'], '(a file is missing)')
                continue
            if it['id'] in have and have[it['id']]['kind'] != kind:
                print('INDEX skips', it['id'], '(the name is taken by a %s)' % have[it['id']]['kind'])
                continue
            if kind in ('hdri', 'pbr', 'space') and it['id'] in have and 'fetched' not in it:
                continue                                 # an older item: its record in the index stays as it is
            light = it.pop('light', None)
            if light:
                lp = os.path.join(lib, 'hdri_light.json')
                with open(lp) as f:
                    table = json.load(f)
                if table.get(it['id']) != light:
                    table[it['id']] = light
                    with open(lp + '.tmp', 'w') as f:
                        json.dump(table, f, indent=1)
                    os.replace(lp + '.tmp', lp)
            thumb = os.path.join(lib, 'thumbs', kind, it['id'] + '.jpg')
            first = os.path.join(lib, 'sheets', kind + '_01.jpg')
            if have.get(it['id']) != it or not os.path.exists(first) or (os.path.exists(thumb) and os.path.getmtime(thumb) > os.path.getmtime(first)):
                changed.add(kind)                        # a new record or a new picture: the sheets of the kind are drawn again
            have[it['id']] = it
    if redraw:
        changed.update(it['kind'] for it in have.values() if it.get('fetched'))
    items = []
    for kind in KINDS:
        items += sorted([it for it in have.values() if it['kind'] == kind], key=lambda it: (it.get('group', ''), it['id']))
    font = os.path.join(lib, 'fonts', 'Inter', 'Inter-Regular.ttf')
    sheets = dict(idx.get('sheets', {}))
    for kind in sorted(changed):
        mine = [it for it in items if it['kind'] == kind]
        if kind == 'model':
            sheets[kind] = sheet(lib, kind, mine, 4, 4, 380, lambda it: [
                it.get('group', ''), '%s m, %s%s tris%s' % (' x '.join('%.2f' % v for v in it['size_m']), '%d things, ' % len(it['pieces']) if len(it['pieces']) > 1 else '',
                                                           _short(it['tris']), ', %d levels' % it['lods'] if it['lods'] > 1 else '')], font,
                note='Scale: blue outline = a person of 1.8 m; red and white stick = 1 m (bands of 10 cm); yellow and black stick = 10 cm (bands of 1 cm). Size: the largest thing. The floor is where the origins are (under the lowest point when a thing hangs or is a part to be joined).')
        elif kind == 'atlas':
            sheets[kind] = sheet(lib, kind, mine, 5, 4, 300, lambda it: [
                it.get('group', ''), '%d cut-outs of %s to %s m%s' % (it['cards'], it['card_m'][0], it['card_m'][1], '' if it.get('size_from') == 'source' else ' (size %s)' % it.get('size_from'))], font,
                note='Yellow: the rectangle of each cut-out (cards.json). Red: its pivot, where it is attached. A larger picture with the names: atlas/<name>/cards.jpg.')
        else:
            sheets[kind] = sheet(lib, kind, mine, 8, 6, 188, lambda it: [it.get('group', '')[:28]], font)
    sheets = {k: v for k, v in sheets.items() if v}
    total = 0
    for top in ('hdri', 'pbr', 'space', 'models', 'atlas', 'thumbs', 'sheets'):
        for base, _, names in os.walk(os.path.join(lib, top)):
            total += sum(os.path.getsize(os.path.join(base, n)) for n in names)
    new = dict(idx, counts={k: sum(1 for it in items if it['kind'] == k) for k in KINDS if any(it['kind'] == k for it in items)},
               gigabytes=round(total / 1e9, 2), sheets=sheets, items=items, updated=time.strftime('%Y-%m-%d'))
    tmp = os.path.join(lib, '.index.json.tmp')
    with open(tmp, 'w') as f:
        json.dump(new, f, indent=1)
    os.replace(tmp, os.path.join(lib, 'index.json'))
    print('INDEX', new['counts'], new['gigabytes'], 'GB; sheets redrawn:', sorted(changed))


if __name__ == '__main__':
    if bpy is None:
        sys.exit(main(sys.argv[1:]))
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if args and args[0] == '_convert':
        convert(args[1], args[2])
    elif args and args[0] == '_index':
        build_index(args[1], redraw='redraw' in args[2:])
