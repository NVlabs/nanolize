# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Native PHP function slowdown: wraps concrete PHP function and method bodies so outermost calls
spend ``factor`` times their elapsed time again, preserving line numbers and behaviour.

Mirrors ``es_slowdown.py`` for PHP leaves:
- Uses ``php_knockout.scan_functions`` (no external parser required).
- Wraps each concrete non-empty, non-generator block body with an inline single-line ``try { ... }
  finally { ... }`` guard using ``$GLOBALS['__nanolize_slowdown']`` and ``\\hrtime(true)``.
- Appends NO helper declarations outside namespaces (so global, unbraced ``namespace Foo;`` and
  braced ``namespace Foo { ... }`` files all remain syntactically valid).
- ``mark_tree`` instruments with ``factor=0.0`` (identical instrumentation overhead, zero extra wait)
  so a slowed arm (``slow_tree``, ``factor > 0``) is always compared against a marked control arm.
"""
from __future__ import annotations

import math
from pathlib import Path

from . import php_knockout
from .php_knockout import UNDECIDED, UNREAD, UNWRITTEN

GENERATOR = "generator"
SLOWED = "slowed"
MAX_UNSLOWED = 12
STATE = "__nanolize_slowdown"
SPEND_NANOSECONDS = 1000.0  # 1 microsecond minimum spin threshold; smaller amounts accumulate in debt


def _is_generator(tokens, close, body_start_idx, body_end_idx):
    """Whether the function body between token indices ``body_start_idx`` and ``body_end_idx``
    contains a direct ``yield`` (ignoring nested closures/functions)."""
    j = body_start_idx + 1
    while j < body_end_idx:
        tok = tokens[j]
        if tok[0] == "name":
            low = tok[1].lower()
            prev_punct = tokens[j - 1][1] if j > 0 and tokens[j - 1][0] == "punct" else None
            if low == "yield" and prev_punct not in ("->", "?->", "::"):
                return True
            if low == "function" and prev_punct not in ("->", "?->", "::"):
                # Skip nested function/closure body
                k = j + 1
                while k < body_end_idx and not (tokens[k][0] == "punct" and tokens[k][1] in ("{", ";")):
                    if tokens[k][0] == "punct" and tokens[k][1] == "(" and k in close:
                        k = close[k] + 1
                    else:
                        k += 1
                if k < body_end_idx and tokens[k][0] == "punct" and tokens[k][1] == "{" and k in close:
                    j = close[k] + 1
                    continue
        j += 1
    return False


def _php_single_quote(value):
    """Single-quoted PHP string literal (no variable or ``{$expr}`` interpolation)."""
    return "'" + str(value).replace("\\", "\\\\").replace("'", "\\'") + "'"


def _inline_guard(path_lit, factor_lit):
    """Return ``(prefix, suffix)`` single-line PHP snippets inserted immediately after ``{`` and
    immediately before ``}`` of a concrete block body. Zero newlines so all original line numbers stay
    unchanged."""
    st = "$GLOBALS['" + STATE + "']"
    prefix = (
        " if(!isset(" + st + "['files'][" + path_lit + "])){" + st + "['files'][" + path_lit + "]="
        "['factor'=>" + factor_lit + ",'entered'=>0,'outermost'=>0,'owed'=>0.0];}"
        " " + st + "['files'][" + path_lit + "]['entered']++;"
        " $__nanolize_t=-1; if(empty(" + st + "['active'])){" + st + "['active']=true;"
        + st + "['files'][" + path_lit + "]['outermost']++;$__nanolize_t=\\hrtime(true);} try {"
    )
    suffix = (
        " } finally { if($__nanolize_t!==-1){" + st + "['active']=false;"
        "$__nanolize_d=(\\hrtime(true)-$__nanolize_t)*" + factor_lit + ";"
        "if($__nanolize_d>0.0){" + st + "['files'][" + path_lit + "]['owed']+=$__nanolize_d/1000.0;"
        "$__nanolize_e=(" + st + "['debt']??0.0)+$__nanolize_d;"
        "if($__nanolize_e>=" + repr(SPEND_NANOSECONDS) + "){"
        "$__nanolize_u=\\hrtime(true)+(int)$__nanolize_e;"
        "while(\\hrtime(true)<$__nanolize_u){}" + st + "['debt']=0.0;}"
        "else{" + st + "['debt']=$__nanolize_e;}}}} "
    )
    return prefix, suffix


def slow_text(text, path, factor=1.0):
    """Instrument concrete PHP function/method bodies in ``text`` to spend ``factor`` times their
    elapsed time again on outermost entry. Returns ``(rewritten_text, count, unslowed)``."""
    if not isinstance(factor, (int, float)) or isinstance(factor, bool) or not math.isfinite(factor) or factor < 0:
        raise ValueError("factor must be a finite non-negative number")
    if STATE in text:
        return text, 0, [{"name": path, "line": 1, "reason": SLOWED}]

    scanned = php_knockout.scan_functions(text)
    if not scanned["complete"]:
        return text, 0, [{"name": path, "line": 1, "reason": UNREAD}]

    tokens, close = scanned["tokens"], scanned["close"]
    tok_by_start = {tok[2]: idx for idx, tok in enumerate(tokens) if tok[0] == "punct" and tok[1] == "{"}
    path_lit = _php_single_quote(path)
    factor_lit = repr(float(factor))
    prefix, suffix = _inline_guard(path_lit, factor_lit)

    edits = []  # (offset, order_tiebreak, inserted_text)
    count = 0
    unslowed = []

    for fn in scanned["functions"]:
        if fn["body"] == "declaration":
            continue
        if fn["body"] != "block":
            unslowed.append({"name": fn["qualified"], "line": fn["line"], "reason": fn["body"]})
            continue
        b_start, b_end = fn["body_start"], fn["body_end"]
        if b_start is None or b_end is None or b_end - b_start < 2:
            continue
        if not text[b_start + 1 : b_end - 1].strip():
            continue
        open_idx = tok_by_start.get(b_start)
        if open_idx is None or open_idx not in close:
            unslowed.append({"name": fn["qualified"], "line": fn["line"], "reason": UNDECIDED})
            continue
        if _is_generator(tokens, close, open_idx, close[open_idx]):
            unslowed.append({"name": fn["qualified"], "line": fn["line"], "reason": GENERATOR})
            continue
        edits.append((b_start + 1, 1, prefix))
        edits.append((b_end - 1, 0, suffix))
        count += 1

    if not count:
        return text, 0, unslowed[:MAX_UNSLOWED]

    # Apply insertions from right to left so earlier offsets remain valid even for nested closures.
    edits.sort(key=lambda item: (item[0], item[1]), reverse=True)
    parts = [text]
    for offset, _, snippet in edits:
        head = parts.pop()
        parts.append(head[offset:])
        parts.append(snippet)
        parts.append(head[:offset])
    rewritten = "".join(reversed(parts))

    # Sanity-verify balanced tokenization on rewritten text before accepting.
    verify = php_knockout.scan_functions(rewritten)
    if not verify["complete"]:
        return text, 0, [{"name": path, "line": 1, "reason": UNWRITTEN}]
    return rewritten, count, unslowed[:MAX_UNSLOWED]


def slow_tree(tree, names, placed=None, unslowed=None, factor=1.0):
    """Instrument every PHP file in ``names`` inside ``tree`` with slowdown ``factor``.
    Returns total instrumented function/method bodies across all files."""
    tree = Path(tree)
    total = 0
    for name in sorted(set(names)):
        if not php_knockout.is_source(name):
            continue
        target = tree / name
        try:
            if target.is_symlink() or not target.is_file():
                continue
            original = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            if unslowed is not None:
                unslowed.append({"file": name, "name": name, "line": 1, "reason": UNREAD})
            continue
        rewritten, count, skipped = slow_text(original, name, factor=factor)
        if unslowed is not None:
            for item in skipped:
                if len(unslowed) < MAX_UNSLOWED:
                    unslowed.append({"file": name, **item})
        if count:
            target.write_text(rewritten, encoding="utf-8")
            total += count
    return total


def mark_tree(tree, names, placed=None, unslowed=None):
    """Instrument every PHP file in ``names`` inside ``tree`` with ``factor=0.0`` (identical
    instrumentation overhead to ``slow_tree`` without extra busy-wait spin)."""
    return slow_tree(tree, names, placed=placed, unslowed=unslowed, factor=0.0)
