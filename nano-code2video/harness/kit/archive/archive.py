# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""archive.py: the record of every outside file a film may use (photographs, scans, footage, sound, fonts,
motion-capture clips), and the checks that keep everything else out. Standard library only; no network.

    python3.11 archive.py new    MANIFEST.json --pack NAME
    python3.11 archive.py add    MANIFEST.json FILE --id ID --kind event --what "..." --source-url URL
                                 --licence "Public domain (US federal work)" --class PD-USGov --licence-url URL
                                 --quote "the sentence that grants the use, copied from the page" --verified "how and when it was read"
                                 [--date 1973-06-30 --author "..." --credit "..." --recheck "why it must be read again"]
    python3.11 archive.py reject MANIFEST.json --what "..." --url URL --reason "why it stays out"
    python3.11 archive.py check  MANIFEST.json [--allow CC-BY ...] [--release]     # exit 0 only if every item may be used
    python3.11 archive.py use    MANIFEST.json PATH [PATH ...] [--own NAME ...]    # every media file under PATH is an admitted item
    python3.11 archive.py credits MANIFEST.json [OUT.md]                           # credit lines, attribution, what to re-check
    python3.11 archive.py show   MANIFEST.json [ID]

The manifest is one JSON file beside the files:
  {"pack": "...", "items": [ITEM, ...], "rejected": [{"what", "url", "reason"}, ...]}
  ITEM: id, file (relative to the manifest), kind, what, source_url, licence (the name as the source gives it),
        class (one of CLASSES), licence_url, licence_quote, verified, sha256, bytes; optional date, author, credit,
        pixel_size, recheck, based_on (reconstructions).
kind says what the file is evidence of:
  event           a record of the very thing the film shows
  related         a real record of something else (same type of aircraft, another year): never presented as the event
  reconstruction  made for this film (a designed "document", a redrawn map): class OWN, with based_on = the facts
                  it was drawn from; the film's credits say it is a reconstruction
  typeface, mocap, sound, data   material that is used rather than shown

Only classes without conditions enter by default: PD, PD-USGov, CC0, OFL (fonts), GRANT (an explicit grant for
any use, quoted), OWN. A film may allow attribution licences with --allow CC-BY: such an item needs a credit line.
An item with "recheck" passes `check` with a warning and fails `check --release`: its licence text has to be
read again at the source before the film is shown outside.
"""
import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

CLASSES = ('PD', 'PD-USGov', 'CC0', 'OFL', 'GRANT', 'OWN')
CONDITIONAL = ('CC-BY', 'CC-BY-SA')
KINDS = ('event', 'related', 'reconstruction', 'typeface', 'mocap', 'sound', 'data')
MEDIA = {'.png', '.jpg', '.jpeg', '.tif', '.tiff', '.webp', '.gif', '.bmp', '.exr', '.hdr', '.svg', '.pdf', '.mp4', '.mov',
         '.mkv', '.webm', '.avi', '.wav', '.mp3', '.flac', '.ogg', '.m4a', '.aac', '.ttf', '.otf', '.woff', '.woff2', '.bvh', '.fbx',
         '.c3d', '.glb', '.gltf', '.obj'}
NEED = ('id', 'file', 'kind', 'what', 'source_url', 'licence', 'class', 'licence_quote', 'verified', 'sha256', 'bytes')


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def pixel_size(path):
    """(width, height) of a PNG or JPEG, None for anything else. Header only."""
    try:
        with open(path, 'rb') as f:
            head = f.read(26)
            if head[:8] == b'\x89PNG\r\n\x1a\n' and head[12:16] == b'IHDR':
                return list(struct.unpack('>II', head[16:24]))
            if head[:2] == b'\xff\xd8':
                f.seek(2)
                while True:
                    b = f.read(4)
                    if len(b) < 4 or b[0] != 0xFF:
                        return None
                    marker, length = b[1], struct.unpack('>H', b[2:4])[0]
                    if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        d = f.read(5)
                        h, w = struct.unpack('>HH', d[1:5])
                        return [w, h]
                    f.seek(length - 2, 1)
    except (OSError, struct.error):
        pass
    return None


def read(path):
    m = json.loads(Path(path).read_text())
    if isinstance(m, list):                       # an older pack: a bare list of items
        m = dict(pack=Path(path).parent.name, items=m, rejected=[])
    m.setdefault('items', [])
    m.setdefault('rejected', [])
    return m


def write(path, m):
    tmp = str(path) + '.tmp'
    Path(tmp).write_text(json.dumps(m, indent=1, ensure_ascii=False) + '\n')
    os.replace(tmp, path)


def problems(path, allow=(), release=False):
    """(errors, warnings) of a manifest. An item is admitted only when nothing is wrong with it."""
    root = Path(path).parent
    m = read(path)
    err, warn, seen = [], [], set()
    ok_classes = set(CLASSES) | set(allow)
    for k, it in enumerate(m['items']):
        iid = it.get('id') or '#%d' % (k + 1)
        e = lambda s: err.append('%s: %s' % (iid, s))                     # noqa: E731
        for key in NEED:
            if it.get(key) in (None, '', []):
                e('no "%s"' % key)
        if iid in seen:
            e('the id is used twice')
        seen.add(iid)
        if it.get('kind') and it['kind'] not in KINDS:
            e('kind %r is not one of %s' % (it['kind'], ', '.join(KINDS)))
        c = it.get('class')
        if c and c not in ok_classes:
            e('licence class %r is not admitted (%s%s): move it to "rejected" with the reason'
              % (c, ', '.join(CLASSES), '; this film also allows ' + ', '.join(allow) if allow else ''))
        if c in CONDITIONAL and not it.get('credit'):
            e('a %s item needs a "credit" line' % c)
        if c == 'OFL' and it.get('kind') != 'typeface':
            e('class OFL is for typefaces')
        q = str(it.get('licence_quote') or '')
        if q and len(q.strip()) < 12:
            e('the licence quote is too short to be the sentence that grants the use')
        if c != 'OWN' and not (it.get('licence_url') or it.get('source_url')):
            e('no page where the licence can be read again')
        if it.get('kind') == 'reconstruction':
            if c != 'OWN':
                e('a reconstruction is made for this film: class OWN')
            if not it.get('based_on'):
                e('a reconstruction needs "based_on": the facts it was drawn from')
        elif c == 'OWN':
            e('class OWN is for reconstructions made by this film')
        f = root / str(it.get('file') or '')
        if it.get('file'):
            if (root / it['file']).resolve().parts[:len(root.resolve().parts)] != root.resolve().parts:
                e('the file lies outside the pack')
            elif not f.is_file() or f.is_symlink():
                e('file is missing: %s' % it['file'])
            else:
                if it.get('bytes') != f.stat().st_size:
                    e('size differs from the record (%s, now %d bytes)' % (it.get('bytes'), f.stat().st_size))
                elif it.get('sha256') != digest(f):
                    e('content differs from the record (sha256)')
        if it.get('recheck'):
            (err if release else warn).append('%s: to be re-checked before public release: %s' % (iid, it['recheck']))
    for k, r in enumerate(m['rejected']):
        if not r.get('what') or not r.get('url') or len(str(r.get('reason') or '').strip()) < 10:
            err.append('rejected #%d: needs what, url and a reason in a full sentence' % (k + 1))
    return err, warn


def admitted(path, allow=()):
    """{sha256: item} of the items that may be used; raises if the manifest has an error."""
    err, _ = problems(path, allow)
    if err:
        raise ValueError('the manifest has %d problem(s): %s' % (len(err), '; '.join(err[:4])))
    return {it['sha256']: it for it in read(path)['items']}


def path_of(manifest, iid, allow=()):
    """The file of an admitted item, for code that loads it: raises for anything that is not in the pack."""
    for it in admitted(manifest, allow).values():
        if it['id'] == iid:
            return str(Path(manifest).parent / it['file'])
    raise KeyError('%s is not an admitted item of %s' % (iid, manifest))


def use(manifest, paths, own=(), allow=()):
    """Every media file under the paths must be byte for byte an admitted item (or carry a name listed in own:
    a picture the session's own code wrote). Returns (used ids, strangers)."""
    have = admitted(manifest, allow)
    root = Path(manifest).parent.resolve()
    used, strangers = [], []
    for p in paths:
        p = Path(p)
        files = [p] if p.is_file() else sorted(q for q in p.rglob('*') if q.is_file())
        for q in files:
            if q.suffix.lower() not in MEDIA or q.name in own or root in q.resolve().parents:
                continue
            it = have.get(digest(q))
            if it:
                used.append(it['id'])
            else:
                strangers.append(str(q))
    return sorted(set(used)), strangers


def credits(path):
    m = read(path)
    out = ['# Credits and sources: %s' % m.get('pack', ''), '']
    groups = (('Records of the events shown', ('event',)), ('Related records (not the events themselves)', ('related',)),
              ('Reconstructions made for this film', ('reconstruction',)), ('Typefaces, motion capture, sound and data', ('typeface', 'mocap', 'sound', 'data')))
    for title, kinds in groups:
        rows = [it for it in m['items'] if it.get('kind') in kinds]
        if not rows:
            continue
        out += ['## ' + title, '']
        for it in rows:
            line = '- %s: %s' % (it.get('id'), it.get('credit') or it.get('author') or it.get('what'))
            line += ' (%s; %s)' % (it.get('licence'), it.get('source_url')) if it.get('class') != 'OWN' else ' (reconstruction, drawn from: %s)' % it.get('based_on')
            out.append(line)
        out.append('')
    ack = sorted({it['acknowledgment'] for it in m['items'] if it.get('acknowledgment')})
    if ack:
        out += ['## Acknowledgments asked for by the sources', ''] + ['- ' + a for a in ack] + ['']
    todo = [it for it in m['items'] if it.get('recheck')]
    if todo:
        out += ['## To be re-checked before public release', ''] + ['- %s: %s' % (it['id'], it['recheck']) for it in todo] + ['']
    out += ['## Held back (%d)' % len(m['rejected']), ''] + ['- %s (%s): %s' % (r.get('what'), r.get('url'), r.get('reason')) for r in m['rejected']]
    return '\n'.join(out) + '\n'


def main(argv):
    ap = argparse.ArgumentParser(prog='archive.py', description='licence manifest of outside material')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('new'); a.add_argument('manifest'); a.add_argument('--pack', default='')
    a = sub.add_parser('add'); a.add_argument('manifest'); a.add_argument('file')
    for k in ('id', 'kind', 'what', 'source-url', 'licence', 'class', 'quote', 'verified'):
        a.add_argument('--' + k, required=True)
    for k in ('licence-url', 'date', 'author', 'credit', 'recheck', 'based-on', 'direct-url', 'acknowledgment'):
        a.add_argument('--' + k)
    a = sub.add_parser('reject'); a.add_argument('manifest')
    for k in ('what', 'url', 'reason'):
        a.add_argument('--' + k, required=True)
    a = sub.add_parser('check'); a.add_argument('manifest'); a.add_argument('--allow', nargs='*', default=[]); a.add_argument('--release', action='store_true')
    a = sub.add_parser('use'); a.add_argument('manifest'); a.add_argument('paths', nargs='+'); a.add_argument('--own', nargs='*', default=[])
    a.add_argument('--allow', nargs='*', default=[])
    a = sub.add_parser('credits'); a.add_argument('manifest'); a.add_argument('out', nargs='?')
    a = sub.add_parser('show'); a.add_argument('manifest'); a.add_argument('id', nargs='?')
    o = ap.parse_args(argv)
    mp = Path(o.manifest)
    if o.cmd == 'new':
        if mp.exists():
            sys.exit('%s exists' % mp)
        mp.parent.mkdir(parents=True, exist_ok=True)
        write(mp, dict(pack=o.pack or mp.parent.name, items=[], rejected=[]))
        return 0
    if o.cmd == 'add':
        m = read(mp)
        f = Path(o.file).resolve()
        root = mp.parent.resolve()
        if root not in f.parents or not f.is_file():
            sys.exit('the file must lie in the pack folder %s' % root)
        it = dict(id=o.id, file=str(f.relative_to(root)), kind=o.kind, what=o.what, source_url=o.source_url, licence=o.licence,
                  licence_url=o.licence_url, licence_quote=o.quote, verified=o.verified, sha256=digest(f), bytes=f.stat().st_size)
        it['class'] = getattr(o, 'class')
        for k in ('date', 'author', 'credit', 'recheck', 'based_on', 'direct_url', 'acknowledgment'):
            if getattr(o, k):
                it[k] = getattr(o, k)
        if pixel_size(f):
            it['pixel_size'] = pixel_size(f)
        m['items'] = [x for x in m['items'] if x.get('id') != o.id] + [it]
        write(mp, m)
        err, _ = problems(mp, allow=CONDITIONAL)
        mine = [e for e in err if e.startswith(o.id + ':')]
        if mine:
            m['items'] = [x for x in m['items'] if x.get('id') != o.id]
            write(mp, m)
            sys.exit('not added: ' + '; '.join(mine))
        print('added', o.id, it['sha256'][:12], it['bytes'], 'bytes')
        return 0
    if o.cmd == 'reject':
        m = read(mp)
        m['rejected'].append(dict(what=o.what, url=o.url, reason=o.reason))
        write(mp, m)
        return 0
    if o.cmd == 'check':
        err, warn = problems(mp, o.allow, o.release)
        m = read(mp)
        for w in warn:
            print('WARNING', w)
        for e in err:
            print('PROBLEM', e)
        print('%s: %d items, %d held back, %d problems, %d to re-check' % (mp, len(m['items']), len(m['rejected']), len(err), len(warn)))
        return 1 if err else 0
    if o.cmd == 'use':
        used, strangers = use(mp, o.paths, o.own, o.allow)
        for s in strangers:
            print('NOT IN THE MANIFEST', s)
        print('used: %s' % (', '.join(used) or 'none'))
        return 1 if strangers else 0
    if o.cmd == 'credits':
        text = credits(mp)
        if o.out:
            Path(o.out).write_text(text)
        else:
            sys.stdout.write(text)
        return 0
    if o.cmd == 'show':
        for it in read(mp)['items']:
            if o.id in (None, it.get('id')):
                print(json.dumps(it, indent=1, ensure_ascii=False) if o.id else '%-24s %-14s %-9s %s' % (it.get('id'), it.get('kind'), it.get('class'), it.get('what')))
        return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
