# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The lock's reading of a proof picture (kit/shotcheck.py picture_stats) takes a picture of any size: one smaller
than its tile of 32 pixels (the reduced proof of a small lock, 27 x 48 of a 108 x 192 picture) is read as tiles of
its own size instead of failing the lock, and a picture of 32 pixels or more reads exactly as before. No Blender:
the function's own source is run on arrays.
"""
import ast
import sys
from pathlib import Path

import numpy as np

tree = Path(sys.argv[1]).resolve()
src = (tree / 'kit' / 'shotcheck.py').read_text()
fn = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'picture_stats']
assert len(fn) == 1, 'kit/shotcheck.py has no picture_stats'
ns = dict(luma=lambda a: a, load=lambda a: a)
exec(compile(ast.Module(body=fn, type_ignores=[]), 'picture_stats', 'exec'), ns)
stats = ns['picture_stats']


def before(y):
    """The share of flat tiles as the lock always counted it (tiles of 32)."""
    h, w = y.shape
    ty = y[:h // 32 * 32, :w // 32 * 32].reshape(h // 32, 32, w // 32, 32).transpose(0, 2, 1, 3).reshape(h // 32, w // 32, -1)
    return float((ty.std(axis=2) < .008).mean())


rng = np.random.default_rng(3)
for h, w in ((144, 256), (540, 960), (32, 32), (70, 33)):
    y = rng.random((h, w)).astype(np.float32)
    y[: h // 2] = .5                                # half of it flat
    got = stats(y, 1.0)
    assert got['size'] == [w, h] and got['flat_tile_share'] == before(y), (h, w, got)
for h, w in ((48, 27), (27, 48), (16, 16), (1, 1), (5, 300)):
    y = rng.random((h, w)).astype(np.float32)
    got = stats(y, 1.0)
    assert got['size'] == [w, h] and 0 <= got['flat_tile_share'] <= 1 and abs(got['mean'] - float(y.mean())) < 1e-6, (h, w, got)
    assert stats(np.full((h, w), .3, np.float32), 1.0)['flat_tile_share'] == 1.0
print('lock_small: a proof picture smaller than a tile is read; one of 32 pixels or more reads as before')
