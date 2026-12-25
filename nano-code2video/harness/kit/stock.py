# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The size and provenance in a library record. Usable on either side of the sandbox."""
import math
import re
from collections import Counter
from pathlib import Path


def _length(x):
    return type(x) in (int, float) and x > 0 and math.isfinite(x)


def scale(item):
    """Source width and, where recorded, both physical axes. Pixel aspect is not a measurement."""
    size, sides = item.get('size_m'), item.get('extent_m')
    if not (isinstance(sides, list) and len(sides) == 2 and all(map(_length, sides))):
        sides = None
    if item.get('kind') == 'model' and isinstance(size, list) and len(size) == 3 and all(map(_length, size)):
        return dict(size_m=size, size_from='geometry', measured=True, extent_m=None)
    if item.get('kind') in ('hdri', 'space'):
        return dict(size_m=None, size_from='not applicable', measured=False, extent_m=None)
    width = size if _length(size) else None
    origin = item.get('size_from')
    if not width:
        origin = 'unknown'
    elif origin not in ('source', 'estimate'):
        origin = 'unspecified'
    return dict(size_m=width, size_from=origin, measured=origin == 'source', extent_m=sides)


def unique(items):
    """Kit lookups resolve by id. Never take the licence or size of a different row with the same id."""
    valid = [i for i in items if isinstance(i, dict) and isinstance(i.get('id'), str)]
    count = Counter(i['id'] for i in valid)
    return {i['id']: i for i in valid if count[i['id']] == 1}


def by_file(root, items):
    """Absolute catalogue paths. A packed image can have a new name in Blender."""
    base = Path(root).resolve()
    paths = {}
    for item in items:
        for rel in item['files'].values():
            path = base / rel
            if path.is_relative_to(base) and '..' not in path.parts:
                if paths.setdefault(path, item) is not item:
                    paths[path] = None
    return paths


def allowed(item):
    """The two CC0 providers and the page form of tools/library_fetch.py."""
    domain = {'Poly Haven': 'polyhaven', 'ambientCG': 'ambientcg'}.get(str(item.get('source')))
    page = str(item.get('url'))
    name = ('acg_' if domain == 'ambientcg' else '') + page.rsplit('/', 1)[-1].lower()
    return (domain is not None and item.get('licence') == 'CC0 1.0'
            and bool(re.fullmatch(r'https://%s\.com/a/[A-Za-z0-9_-]+' % domain, page))
            and item.get('id') == name)


def describe(item):
    """Retain the page and licence alongside the id even for a library that predates author and fetched."""
    return dict({k: item[k] for k in ('id', 'kind', 'source', 'url', 'licence', 'author', 'fetched', 'resolution')
                 if k in item}, **scale(item))


def locations(root, item):
    """Check the files an asset call can open. Nothing outside the operator's library may enter a receipt."""
    base = Path(root).resolve()
    record = {}
    if not isinstance(item.get('files'), dict) or not item['files']:
        raise ValueError('no files listed')
    for key, rel in item['files'].items():
        if not isinstance(rel, str) or Path(rel).is_absolute() or '..' in Path(rel).parts:
            raise ValueError('invalid library path')
        p = (base / rel).resolve()
        if base not in p.parents or not p.is_file():
            raise ValueError('missing or external file for ' + key)
        record[key] = p
    return record


def files(root, item, digest):
    return {k: dict(path=item['files'][k], sha256=digest(p)) for k, p in locations(root, item).items()}
