# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/cards/fitout.md against kit/fitout/parts.py, without Blender: every call the card writes names a function
that exists, with keywords that function takes; and where the card writes a bare parameter name as a positional
argument (`strap(path, .05, color, ...)`) that parameter stands at that position, so the call a builder copies
binds the way the card reads. The card stays under 70 lines."""
import ast
import re
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
card = (tree / "kit/cards/fitout.md").read_text()
src = ast.parse((tree / "kit/fitout/parts.py").read_text())
sig = {}
for node in src.body:
    if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
        a = node.args
        sig[node.name] = ([x.arg for x in a.args], a.kwarg is not None)
names = {n for params, _ in sig.values() for n in params}

assert len(card.splitlines()) < 70, "the card has %d lines" % len(card.splitlines())
flat = " ".join(card.split())
calls = 0
for m in re.finditer(r"`(?:parts\.)?([a-z_]+)\(", flat):
    fn = m.group(1)
    if fn not in sig:
        continue
    depth, i = 1, m.end()
    while depth and i < len(flat):
        depth += {"(": 1, "[": 1, ")": -1, "]": -1}.get(flat[i], 0)
        i += 1
    body = flat[m.end():i - 1]
    params, open_kw = sig[fn]
    parts_, depth, cur = [], 0, ""
    for ch in body:
        depth += {"(": 1, "[": 1, ")": -1, "]": -1}.get(ch, 0)
        if ch == "," and depth == 0:
            parts_.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts_.append(cur.strip())
    calls += 1
    for pos, arg in enumerate(parts_):
        if arg in ("...", ""):
            break
        kw = re.match(r"([a-z_]+)=", arg)
        if kw:
            assert kw.group(1) in params or open_kw, "the card writes %s(%s=...): %s() has no such argument" % (fn, kw.group(1), fn)
        elif re.fullmatch(r"[a-z_]+", arg) and arg in names:
            assert pos < len(params) and params[pos] == arg, \
                "the card writes %s(%s): `%s` is argument %d there, but argument %d of %s() is `%s`" % (
                    fn, body, arg, pos + 1, pos + 1, fn, params[pos] if pos < len(params) else "nothing")
assert calls >= 25, "only %d calls of parts were found in the card" % calls
print("fitout_card ok: %d calls of the card bind to parts.py" % calls)
