# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""blendcheck.py: which outside files does a saved .blend load, and may the film use them? Runs in Blender.

    blender -b SHOT.blend --disable-autoexec --python-exit-code 1 -P ~/kit/archive/blendcheck.py -- \
            MANIFEST.json [--root DIR ...] [--guard DIR ...] [--out REPORT.json]

Every image, movie, sound and font that the file reads from disk must be either an admitted item of the
manifest (same bytes) or lie under one of the roots that carry their own licence record (by default ~/assets,
the library of CC0 material, and ~/kit). Generated pictures are the session's own work and pass, and so do
packed ones, with one exception: a packed file that was loaded from a guarded folder (--guard; the scheduler
names the film's reference pack, ~/work/ref) is still the file it was loaded from, and must be an admitted
item by its packed bytes. The harness's build packs everything a scene loads into the saved shot, so without
this a reference picture from the web could enter a film as "the session's own".
Exit 1 names each stranger. No rendering.
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import archive  # noqa: E402


def under(path, roots):
    real = os.path.realpath(path)
    return any(real == os.path.realpath(r) or real.startswith(os.path.realpath(r) + os.sep) for r in roots)


def externals(guard=()):
    """[(kind, name, path, packed bytes or None)]: what the file reads from disk, and what it carries packed
    that was loaded from a guarded folder."""
    out = []
    for im in bpy.data.images:
        if im.source in ('FILE', 'SEQUENCE', 'MOVIE') and im.filepath:
            path = bpy.path.abspath(im.filepath)
            if not im.packed_file:
                out.append(('image', im.name, path, None))
            elif under(path, guard):
                out.append(('image', im.name, path, bytes(im.packed_file.data)))
    for kind, coll in (('movie', bpy.data.movieclips), ('sound', bpy.data.sounds), ('font', bpy.data.fonts)):
        for d in coll:
            if getattr(d, 'filepath', '') and d.filepath != '<builtin>':
                path = bpy.path.abspath(d.filepath)
                packed = getattr(d, 'packed_file', None)
                if not packed:
                    out.append((kind, d.name, path, None))
                elif under(path, guard):
                    out.append((kind, d.name, path, bytes(packed.data)))
    return out


def main(argv):
    import hashlib
    manifest = argv[0]
    roots = [os.path.expanduser(p) for p in ('~/assets', '~/kit')]
    guard = []
    out = None
    i = 1
    while i < len(argv):
        if argv[i] == '--root':
            roots.append(os.path.abspath(os.path.expanduser(argv[i + 1])))
        elif argv[i] == '--guard':
            guard.append(os.path.abspath(os.path.expanduser(argv[i + 1])))
        elif argv[i] == '--out':
            out = argv[i + 1]
        i += 2
    have = archive.admitted(manifest)
    rows, bad = [], 0
    for kind, name, path, packed in externals(guard):
        real = os.path.realpath(path)
        sha = hashlib.sha256(packed).hexdigest() if packed is not None else archive.digest(real) if os.path.isfile(real) else None
        if packed is None and under(path, roots):
            rows.append(dict(kind=kind, name=name, file=path, ok=True, by='library'))
        elif sha in have:
            rows.append(dict(kind=kind, name=name, file=path, ok=True, by='manifest', id=have[sha]['id'], packed=packed is not None))
        else:
            bad += 1
            rows.append(dict(kind=kind, name=name, file=path, ok=False, packed=packed is not None))
            print('NOT IN THE MANIFEST: %s %s (%s%s)' % (kind, name, path, ', packed' if packed is not None else ''))
    if out:
        with open(out, 'w') as f:
            json.dump(dict(blend=bpy.data.filepath, files=rows, strangers=bad), f, indent=1)
    print('BLENDCHECK %s: %d outside files, %d not allowed' % ('FAIL' if bad else 'OK', len(rows), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[sys.argv.index('--') + 1:]))
