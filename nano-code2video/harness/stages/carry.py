# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a session that makes a whole scene alone built with, beside its modules (sched.py, stage_solo).

The author's own builds see every file of `~/work/out/`: a module may read a table, a mask, a font or a texture
that lies in a folder beside it. The scheduler took the modules (`*.py`) and the hand-over files into the set and
nothing else, so the lock built without those files and failed within seconds, with no second author to fall back
on. Now the folders of the author's out/ go into the set with the modules, by the rule the kit's own build uses
when it builds in a fresh place (kit/build.py, isolated(), `assets`): every folder, whole, but hidden ones and the
folders the kit's tools write (SKIP_DIRS), and `data` in a scene led by simulation data (simlane.py carries it).

Files in out/ itself are taken as before (modules and hand-over files only): the names there are read by the
harness's own programs, in the set and in every later session, and a stray file must not be taken for one of them.

A link is not followed and no folder is cut: a folder is taken whole while everything taken stays within the
megabytes that data may have that travels with a set (config `sim_data_mb`), and one that would not fit is left
whole. What was taken and what was left, with the reason, is in SET/carried.json, in the stage's record and in the
log, so a lock that then fails on a missing file has its reason written down.

lib.files_of() adds the files of that record to the files of the set, so every later task of the scene (the lock,
a fix, a finish) is given them under the same paths. A set without the record is listed as it always was.
"""
import hashlib
import json
import os
import shutil
from pathlib import Path

NAME = 'carried.json'
SKIP_DIRS = ('live', 'preview', 'strips', 'views', 'check', '__pycache__')      # as kit/build.py isolated(), `assets`


def _sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def _record(folder):
    try:
        rec = json.loads((Path(folder) / NAME).read_text())
        return rec if isinstance(rec.get('files'), dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def folders(out, skip=()):
    """The folders of OUT that travel, in name order: [(name, [its files], bytes, why not)]. `why not` is None, or
    the reason the folder cannot be taken at all (a link in it)."""
    rows = []
    for p in sorted(Path(out).iterdir()):
        if not p.is_dir() or p.is_symlink() or p.name.startswith('.') or p.name in SKIP_DIRS or p.name in skip:
            continue
        files = [q for q in sorted(p.rglob('*')) if (q.is_symlink() or not q.is_dir()) and '__pycache__' not in q.parts]
        link = next((q for q in files if q.is_symlink() or not q.is_file()), None)
        if files:
            rows.append((p.name, files, 0 if link else sum(q.stat().st_size for q in files),
                         'it holds a link (%s), and links are not followed' % link.relative_to(out) if link else None))
    return rows


def collect(out, dst, skip=(), cap_mb=512, log=print):
    """Copy the folders of OUT (a session's out/) that its modules may read into the set DST, and write the record.
    Returns the record: dict(files={path in the set: sha256}, bytes, left=[dict(name, bytes, why)]). Nothing is
    written when there is nothing to say (an author who left no folder of its own): that set is as it always was.
    A second call (the scheduler started again) takes the same folders again."""
    out, dst = Path(out), Path(dst)
    mine = {f.split('/')[0] for f in _record(dst).get('files') or {}}
    files, left, total, cap = {}, [], 0, float(cap_mb) * (1 << 20)
    for name, paths, size, why in folders(out, skip):
        if why is None and (dst / name).exists() and name not in mine:
            why = 'the set has something of that name'
        if why is None and total + size > cap:
            why = 'with it the folders that travel would have %.0f MB, above the %g MB that data of a set may have (config sim_data_mb)' % (
                (total + size) / float(1 << 20), float(cap_mb))
        if why:
            left.append(dict(name=name, bytes=size, why=why))
            continue
        for p in paths:
            rel = p.relative_to(out)
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            tmp = (dst / rel).with_name('.%s.%d.tmp' % (rel.name, os.getpid()))
            shutil.copyfile(p, tmp)
            os.replace(tmp, dst / rel)
            files[str(rel)] = _sha(dst / rel)
        total += size
    rec = dict(files=files, bytes=total, left=left)
    if files or left:
        dst.mkdir(parents=True, exist_ok=True)
        (dst / NAME).write_text(json.dumps(rec, indent=1) + '\n')
        log('solo: %d files in folders beside the modules travel with the set (%.1f MB): %s' % (
            len(files), total / float(1 << 20), ', '.join(sorted({f.split('/')[0] for f in files})) or 'none'))
        for x in left:
            log('solo: the folder %s (%.1f MB) is LEFT BEHIND, and a module that reads it will not build: %s' % (
                x['name'], x['bytes'] / float(1 << 20), x['why']))
    return rec


def files(folder, rel='out'):
    """For lib.files_of: the files of a set that its record names, each under REL/<its path in the set>. [] for a
    folder without the record."""
    folder = Path(folder)
    return [(folder / n, '%s/%s' % (rel, n)) for n in sorted(_record(folder).get('files') or {}) if (folder / n).is_file()]
