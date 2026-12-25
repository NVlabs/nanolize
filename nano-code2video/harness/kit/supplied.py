# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Resolve a builder's receipt in any later build and keep the choice in the saved shot."""
import json
import os
import re
from pathlib import Path

import bpy

import assets
import stock
from archive import archive


def load(row):
    source = row['source']
    name = source['id']
    item = assets.info(name)
    if not stock.allowed(item) or stock.describe(item) != source:
        raise ValueError('catalogue entry changed')
    if stock.files(assets.ROOT, item, archive.digest) != row['files']:
        raise ValueError('library files changed')
    return name


def take(package, use, fallback):
    """Call use(id) or fallback(). A missing receipt or unnamed fallback is a build error."""
    if os.environ.get('C2V_ASSETS_ALLOWED') != '1' or not re.fullmatch('[A-Z0-9]{1,8}', package):
        raise ValueError('a library grant and a package id are required')
    path = Path.home() / 'work/supply' / (package + '.json')
    row = json.loads(path.read_text())
    if row.get('package') != package or not row['request'].get('fallback'):
        raise ValueError('missing request or fallback for ' + package)
    used = dict(package=package, request=row['request'])
    try:
        if row['status'] != 'supplied':
            raise ValueError(row['reason'])
        name = load(row)
        value = use(name)
        used['item'] = name
    except (ValueError, OSError, KeyError, RuntimeError) as e:
        value = fallback()
        used.update(fallback=row['request']['fallback'], reason=str(e))
    scene = bpy.context.scene
    log = json.loads(scene.get('asset_supply', '[]'))
    log.append(used)
    scene['asset_supply'] = json.dumps(log)
    return value
