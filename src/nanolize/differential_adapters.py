# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Language adapters for Post-Author Differential Testing.

Decouples the language-agnostic differential testing orchestration loop (two-stage adjudication,
dynamic slot reclamation, monotonic ratchet ledger, zero-leakage author feedback,
acceptance gating) from language-specific surface scanning, Gate 1 static
anti-hacking vetoes, sandboxed test execution, and error-type sanitization.

All non-Python execution routes through ``differential_testing._prepare_check`` and
``differential_testing._run_in_sandbox`` (``check_sandbox`` / ``bwrap``) using ONLY
executables authorized in ``plan["manifest"]["checks"]``, failing closed whenever
no authorized runtime template is present.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import threading
import time
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any

from . import differential_testing
from . import languages
from . import ref_oracle_multilang


# ---------------------------------------------------------------------------
# Strict per-language error-type allowlists (zero raw assertion text leakage)
# ---------------------------------------------------------------------------

_REF_MISMATCH_SET = frozenset(ref_oracle_multilang.STANDARD_MISMATCH_ERRORS)

NODE_ALLOWED_ERRORS = frozenset({
    "AssertionError", "ERR_ASSERTION", "TypeError", "RangeError", "ReferenceError",
    "SyntaxError", "URIError", "EvalError", "AggregateError", "Error",
    "ERR_MODULE_NOT_FOUND", "MODULE_NOT_FOUND", "ERR_INVALID_ARG_TYPE",
    "ERR_INVALID_ARG_VALUE", "ERR_OUT_OF_RANGE", "TestFailure", "Timeout",
}) | _REF_MISMATCH_SET

GO_ALLOWED_ERRORS = frozenset({
    "TestFailure", "CompileError", "BuildFailure", "Panic", "RuntimeError", "Timeout",
}) | _REF_MISMATCH_SET

RUST_ALLOWED_ERRORS = frozenset({
    "AssertionFailed", "Panic", "CompileError", "TestFailure", "Timeout", "RuntimeError",
}) | _REF_MISMATCH_SET

CPP_ALLOWED_ERRORS = frozenset({
    "AssertionFailed", "CompileError", "LinkError", "RuntimeError", "SegFault",
    "Abort", "TestFailure", "Timeout",
}) | _REF_MISMATCH_SET

_VALID_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\Z")


def _safe_ident(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", text or "")
    if not cleaned or cleaned[0].isdigit():
        cleaned = "x_" + cleaned
    return cleaned[:48]


def _empty_surface_diff() -> dict:
    return {
        "missing_public_modules": [],
        "missing_public_symbols": [],
        "narrowed_signatures": [],
        "branch_reductions": [],
        "semantic_drifts": [],
        "suspected_hardcoding": [],
        "counts": {
            "missing_public_modules": 0,
            "missing_public_symbols": 0,
            "narrowed_signatures": 0,
            "branch_reductions": 0,
            "semantic_drifts": 0,
            "suspected_hardcoding": 0,
        },
    }


def _file_to_capability(plan: dict | None) -> dict[str, str]:
    """Map every kept file path in ``plan`` to its owning capability ID."""
    mapping: dict[str, str] = {}
    if not isinstance(plan, dict):
        return mapping
    sel = plan.get("selection") or {}
    kept_caps = set(sel.get("kept") or [])
    caps = plan.get("capabilities")
    entries: list[tuple[str, dict]] = []
    if isinstance(caps, list):
        for cap in caps:
            if isinstance(cap, dict):
                entries.append((str(cap.get("id") or "core"), cap))
    elif isinstance(caps, dict):
        for cap_id, cap in caps.items():
            if isinstance(cap, dict):
                entries.append((str(cap_id), cap))
    for cap_id, cap in entries:
        if kept_caps and cap_id not in kept_caps:
            continue
        for f in cap.get("files") or cap.get("source_files") or []:
            if isinstance(f, str) and f not in mapping:
                mapping[f] = cap_id
    return mapping


def _default_capability(plan: dict | None) -> str:
    if isinstance(plan, dict):
        kept = (plan.get("selection") or {}).get("kept") or []
        if kept and isinstance(kept[0], str):
            return kept[0]
    return "core"


def _plan_kept_files(plan: dict | None) -> list[str]:
    if not isinstance(plan, dict):
        return []
    fmap = _file_to_capability(plan)
    if fmap:
        return list(fmap.keys())
    return [f for f in (plan.get("files") or ()) if isinstance(f, str)]


def _plan_removed_files(plan: dict | None) -> set[str]:
    """Return repo-relative file paths owned exclusively by non-kept/removed capabilities."""
    if not isinstance(plan, dict):
        return set()
    kept_map = _file_to_capability(plan)
    sel = plan.get("selection") or {}
    kept_caps = set(sel.get("kept") or [])
    removed_caps = set(sel.get("removed") or [])
    caps = plan.get("capabilities")
    entries: list[tuple[str, dict]] = []
    if isinstance(caps, list):
        for cap in caps:
            if isinstance(cap, dict):
                entries.append((str(cap.get("id") or "core"), cap))
    elif isinstance(caps, dict):
        for cap_id, cap in caps.items():
            if isinstance(cap, dict):
                entries.append((str(cap_id), cap))
    removed: set[str] = set()
    for cap_id, cap in entries:
        is_removed = (cap_id in removed_caps) or (bool(kept_caps) and cap_id not in kept_caps)
        if not is_removed:
            continue
        for f in cap.get("files") or cap.get("source_files") or []:
            if isinstance(f, str) and f not in kept_map:
                removed.add(f)
    return removed


_COMMON_WALK_SKIP_DIRS = frozenset({
    ".git", "node_modules", "__pycache__", ".pytest_cache", "target", "build",
    "dist", "vendor", ".venv", "venv", ".tox", ".mypy_cache", ".ruff_cache",
})


def _walk_repo_files(
    root: Path,
    skip_dirs: set[str] | frozenset[str] = _COMMON_WALK_SKIP_DIRS,
    *,
    exts: set[str] | frozenset[str] | tuple[str, ...] | None = None,
    max_files: int = 0,
) -> list[str]:
    """Pruned ``os.walk`` returning sorted POSIX relative file paths without descending into ignored trees."""
    base = Path(root)
    if not base.is_dir():
        return []
    ext_set = {e.lower() for e in exts} if exts is not None else None
    found: list[str] = []
    for cur_root, dirs, files in os.walk(base):
        dirs[:] = [
            d for d in sorted(dirs)
            if d not in skip_dirs and not d.startswith(".nanolize_")
        ]
        rel_dir = os.path.relpath(cur_root, base)
        prefix = "" if rel_dir == "." else (rel_dir.replace(os.sep, "/") + "/")
        for fname in sorted(files):
            if ext_set is not None and PurePosixPath(fname).suffix.lower() not in ext_set:
                continue
            found.append(prefix + fname)
            if max_files > 0 and len(found) >= max_files:
                return found
    return found


def detect_differential_language(
    plan: dict | None,
    original_root: Path | None = None,
    configured: str = "auto",
) -> str:
    """Detect which ``DifferentialLanguageAdapter`` to use for a job."""
    if isinstance(configured, str) and configured != "auto":
        if configured in ADAPTER_REGISTRY:
            return configured
        raise ValueError(f"Unsupported differential testing language: {configured!r}")

    files = _plan_kept_files(plan)
    if not files and original_root is not None and Path(original_root).is_dir():
        files = _walk_repo_files(Path(original_root), _COMMON_WALK_SKIP_DIRS, max_files=400)
    if not files:
        return languages.PYTHON
    detected = languages.leaf_language(files)
    return detected if detected in ADAPTER_REGISTRY else languages.PYTHON


_RUST_CHAR_LIT_RE = re.compile(r"'(?:\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]+\}|.)|[^'\\\n])'")
_CPP_CHAR_LIT_RE = re.compile(r"'(?:\\(?:x[0-9a-fA-F]+|[0-7]{1,3}|.)|[^'\\\n]){1,4}'")
_JS_REGEX_PREV_CHARS = frozenset("=(,:!&|?;{[+-*~^%<>")
_JS_REGEX_PREV_WORDS = frozenset({"return", "case", "throw", "in", "of", "typeof", "void", "delete", "new", "yield", "await"})


def _strip_c_style_comments(
    code: str,
    *,
    allow_backtick_strings: bool = True,
    lang: str = "generic",
    mask_literals: bool = False,
    preserve_offsets: bool = False,
    literal_token: str | None = None,
) -> str:
    """Language-aware single-pass C-style comment stripper (O(N), preserves line count).

    By default preserves string/raw-string/char/regex literals so Gate 1 checks can inspect
    literal tokens; when ``mask_literals=True``, replaces literal contents with spaces (keeping
    newlines) so structural brace/keyword scanners never false-trigger on literal text. When
    ``preserve_offsets=True``, stripped comments are replaced with spaces of identical length so
    every character index matches ``code`` 1-to-1.

    Handles Rust lifetimes (``&'static str``) & raw strings (``r#"..."#``), C++ raw strings
    (``R"d(...)d"``) & digit separators (``1'000``), Go raw backtick strings (no backslash escapes),
    JS nested template-literal ``${...}`` interpolations, and JS regex literals (``/"/``).
    """
    out: list[str] = []
    n = len(code)
    i = 0
    # O(1) incremental context for JS regex literal disambiguation (avoids O(N^2) buffer joins on `/`).
    last_non_ws_char = ""
    last_word = ""
    in_word = False
    word_chars: list[str] = []

    def _mask_ws(segment: str) -> str:
        return "".join("\n" if c == "\n" else " " for c in segment)

    def _mask_lit(segment: str) -> str:
        if not literal_token:
            return _mask_ws(segment)
        chars = ["\n" if c == "\n" else " " for c in segment]
        for idx_c, c in enumerate(segment):
            if c != "\n":
                chars[idx_c] = literal_token[0]
                break
        return "".join(chars)

    def _track_char(c: str) -> None:
        nonlocal last_non_ws_char, last_word, in_word
        if c.isspace():
            if in_word:
                last_word = "".join(word_chars)
                word_chars.clear()
                in_word = False
            return
        last_non_ws_char = c
        if c.isalnum() or c in ("_", "$"):
            if not in_word:
                word_chars.clear()
                in_word = True
            word_chars.append(c)
            last_word = "".join(word_chars)
        else:
            word_chars.clear()
            in_word = False
            last_word = ""

    def _emit_code_char(c: str) -> None:
        out.append(c)
        _track_char(c)

    def _emit_lit(segment: str) -> None:
        nonlocal last_non_ws_char, last_word, in_word
        out.append(_mask_lit(segment) if mask_literals else segment)
        # After any literal, a following `/` is division, not a regex literal.
        word_chars.clear()
        in_word = False
        last_word = ""
        last_non_ws_char = '"'

    def _emit_comment(segment: str) -> None:
        if preserve_offsets:
            out.append(_mask_ws(segment))
        else:
            nl = segment.count("\n")
            if nl:
                out.append("\n" * nl)

    def _scan_js_template(start: int) -> int:
        """Consume a JS backtick template literal starting at ``start``, tracking nested ``${...}``."""
        lit_seg_start = start
        p = start + 1
        while p < n:
            c = code[p]
            if c == "\\" and p + 1 < n:
                p += 2
                continue
            if c == "`":
                p += 1
                _emit_lit(code[lit_seg_start:p])
                return p
            if c == "$" and p + 1 < n and code[p + 1] == "{":
                # Emit template text up through `${` as literal, then scan nested JS expression up to matching `}`.
                _emit_lit(code[lit_seg_start:p + 2])
                p += 2
                brace_depth = 1
                while p < n and brace_depth > 0:
                    ec = code[p]
                    if ec == "`":
                        p = _scan_js_template(p)
                        continue
                    if ec in ('"', "'"):
                        q = ec
                        qs = p
                        p += 1
                        while p < n:
                            sc = code[p]
                            if sc == "\\" and p + 1 < n:
                                p += 2
                                continue
                            p += 1
                            if sc == q:
                                break
                        _emit_lit(code[qs:p])
                        continue
                    if ec == "/" and p + 1 < n and code[p + 1] == "/":
                        cs = p
                        p += 2
                        while p < n and code[p] != "\n":
                            p += 1
                        _emit_comment(code[cs:p])
                        continue
                    if ec == "/" and p + 1 < n and code[p + 1] == "*":
                        cs = p
                        p += 2
                        while p < n:
                            if code[p] == "*" and p + 1 < n and code[p + 1] == "/":
                                p += 2
                                break
                            p += 1
                        _emit_comment(code[cs:p])
                        continue
                    if ec == "{":
                        brace_depth += 1
                        if mask_literals:
                            out.append(" ")
                        else:
                            _emit_code_char(ec)
                        p += 1
                        continue
                    if ec == "}":
                        brace_depth -= 1
                        if brace_depth == 0:
                            lit_seg_start = p
                            p += 1
                            break
                        if mask_literals:
                            out.append(" ")
                        else:
                            _emit_code_char(ec)
                        p += 1
                        continue
                    if mask_literals:
                        out.append("\n" if ec == "\n" else " ")
                    else:
                        _emit_code_char(ec)
                    p += 1
                if brace_depth > 0:
                    return p
                continue
            p += 1
        _emit_lit(code[lit_seg_start:p])
        return p

    while i < n:
        ch = code[i]
        # Rust raw/byte/C strings and byte-char literals: r"...", r#"..."#, br#"..."#, cr#"..."#, b'x', b"...", c"..."
        if lang == "rust" and ch in ("r", "b", "c") and (i == 0 or not _is_rust_id_continue(code[i - 1])):
            if ch == "b" and i + 1 < n and code[i + 1] == "'":
                m_bc = _RUST_CHAR_LIT_RE.match(code, i + 1)
                if m_bc:
                    _emit_lit(code[i:m_bc.end()])
                    i = m_bc.end()
                    continue
            if ch in ("b", "c") and i + 1 < n and code[i + 1] == '"':
                lit_start = i
                i += 2
                while i < n:
                    c_s = code[i]
                    if c_s == "\\" and i + 1 < n:
                        i += 2
                        continue
                    i += 1
                    if c_s == '"':
                        break
                _emit_lit(code[lit_start:i])
                continue
            j = i + 1
            if ch in ("b", "c") and j < n and code[j] == "r":
                j += 1
            if (ch == "r" or j == i + 2) and j < n and code[j] in ("#", '"'):
                hashes = 0
                while j < n and code[j] == "#":
                    hashes += 1
                    j += 1
                if j < n and code[j] == '"':
                    end_marker = '"' + ("#" * hashes)
                    end_idx = code.find(end_marker, j + 1)
                    if end_idx == -1:
                        _emit_lit(code[i:])
                        break
                    end_pos = end_idx + len(end_marker)
                    _emit_lit(code[i:end_pos])
                    i = end_pos
                    continue
        # C++ raw string: R"delim(...)delim"
        if lang == "cpp" and ch == "R" and i + 1 < n and code[i + 1] == '"' and (i == 0 or not (code[i - 1].isalnum() or code[i - 1] == "_")):
            paren = code.find("(", i + 2)
            if paren != -1 and "\n" not in code[i + 2:paren]:
                delim = code[i + 2:paren]
                end_marker = ")" + delim + '"'
                end_idx = code.find(end_marker, paren + 1)
                if end_idx == -1:
                    _emit_lit(code[i:])
                    break
                end_pos = end_idx + len(end_marker)
                _emit_lit(code[i:end_pos])
                i = end_pos
                continue
        # Rust / C++ single-quote handling: only consume genuine char literals, never lifetimes or digit separators.
        if ch == "'" and lang in ("rust", "cpp"):
            m = (_RUST_CHAR_LIT_RE if lang == "rust" else _CPP_CHAR_LIT_RE).match(code, i)
            if m and not (lang == "cpp" and i > 0 and code[i - 1].isdigit()):
                _emit_lit(m.group(0))
                i = m.end()
            else:
                _emit_code_char(ch)
                i += 1
            continue
        # Go raw backtick strings: NO backslash escaping at all.
        if ch == "`" and lang == "go":
            end_idx = code.find("`", i + 1)
            if end_idx == -1:
                _emit_lit(code[i:])
                break
            _emit_lit(code[i:end_idx + 1])
            i = end_idx + 1
            continue
        # JS/TS template literals: properly track nested `${...}` expressions so Gate 1 cannot be bypassed.
        if ch == "`" and allow_backtick_strings and lang == "node":
            i = _scan_js_template(i)
            continue
        # Standard string literals: "...", '...', and (generic) `...`
        if ch in ('"', "'") or (allow_backtick_strings and ch == "`"):
            quote = ch
            lit_start = i
            i += 1
            while i < n:
                c = code[i]
                if c == "\\" and quote != "`" and i + 1 < n:
                    i += 2
                    continue
                if c == "\\" and quote == "`" and i + 1 < n and code[i + 1] in ("\\", "`", "$"):
                    i += 2
                    continue
                i += 1
                if c == quote:
                    break
            _emit_lit(code[lit_start:i])
            continue
        # Line comment //
        if ch == "/" and i + 1 < n and code[i + 1] == "/":
            cs = i
            i += 2
            while i < n and code[i] != "\n":
                i += 1
            _emit_comment(code[cs:i])
            continue
        # Block comment /* ... */
        if ch == "/" and i + 1 < n and code[i + 1] == "*":
            cs = i
            i += 2
            while i < n:
                if code[i] == "*" and i + 1 < n and code[i + 1] == "/":
                    i += 2
                    break
                i += 1
            _emit_comment(code[cs:i])
            continue
        # JS regex literal /.../ (O(1) disambiguation prevents `/"/` quote mis-sync without O(N^2) joins)
        if lang == "node" and ch == "/":
            prev_is_regex_ctx = (
                not last_non_ws_char
                or last_non_ws_char in _JS_REGEX_PREV_CHARS
                or last_word in _JS_REGEX_PREV_WORDS
            )
            if prev_is_regex_ctx:
                j = i + 1
                in_class = False
                closed = False
                while j < n and code[j] != "\n":
                    cj = code[j]
                    if cj == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if cj == "[":
                        in_class = True
                    elif cj == "]":
                        in_class = False
                    elif cj == "/" and not in_class:
                        j += 1
                        while j < n and code[j].isalpha():
                            j += 1
                        closed = True
                        break
                    j += 1
                if closed:
                    _emit_lit(code[i:j])
                    i = j
                    continue
        _emit_code_char(ch)
        i += 1
    return "".join(out)


# ---------------------------------------------------------------------------
# Shared Brace-Language Callable & Method-Level Branch-Reduction Extractor
# ---------------------------------------------------------------------------

_BRANCH_KW_RES_BY_LANG = {
    "node": re.compile(r"\b(?:if|for|while|switch|case|catch)\b"),
    "go": re.compile(r"\b(?:if|for|switch|select|case)\b"),
    "rust": re.compile(r"\b(?:if|for|while|loop|match)\b|=>"),
    "cpp": re.compile(r"\b(?:if|for|while|switch|case|catch)\b"),
}
# Independent ternary counter (never swallows keyword branches or crosses lines/statements; ignores `?.` / `??`).
_TERNARY_BRANCH_RE = re.compile(r"(?<!\?)\?(?![.?])[^?:;{}\n]+:")

_JS_NON_METHOD_KEYWORDS = frozenset({
    "if", "else", "for", "while", "do", "switch", "case", "default", "catch", "try",
    "finally", "return", "throw", "new", "delete", "typeof", "void", "await", "yield",
    "function", "class", "import", "export", "with", "super", "this",
})
_CPP_NON_FUNC_KEYWORDS = frozenset({
    "if", "else", "for", "while", "do", "switch", "case", "default", "catch", "try",
    "return", "throw", "sizeof", "alignof", "decltype", "static_assert", "requires",
    "namespace", "class", "struct", "enum", "union", "typedef", "using", "template",
    "operator", "delete", "new", "co_await", "co_return", "co_yield", "defined",
})


def _find_matching_delim(text: str, start: int, open_ch: str, close_ch: str) -> int:
    """Return index of the matching ``close_ch`` for ``text[start] == open_ch``, or ``-1``."""
    n = len(text)
    if start < 0 or start >= n or text[start] != open_ch:
        return -1
    depth = 0
    for i in range(start, n):
        ch = text[i]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i
    return -1


def _skip_ws(text: str, idx: int) -> int:
    n = len(text)
    while idx < n and text[idx].isspace():
        idx += 1
    return idx


def _skip_angle_generics(text: str, idx: int) -> int:
    idx = _skip_ws(text, idx)
    if idx < len(text) and text[idx] == "<":
        end = _find_matching_delim(text, idx, "<", ">")
        if end != -1:
            return end + 1
    return idx


def _count_lang_branches(body: str, lang: str) -> int:
    pat = _BRANCH_KW_RES_BY_LANG.get(lang)
    if pat is None:
        return 0
    total = len(pat.findall(body))
    if lang in ("node", "cpp"):
        total += len(_TERNARY_BRANCH_RE.findall(body))
    return total


_RUST_PATTERN_WS_SET = frozenset(
    {" ", "\t", "\n", "\v", "\f", "\r", "\x85", "\u200e", "\u200f", "\u2028", "\u2029"}
)
_RUST_WS_RE = "[ \t\n\v\f\r\x85\u200e\u200f\u2028\u2029]"


def _skip_rust_ws(text: str, idx: int) -> int:
    """Advance ``idx`` past Rust ``Pattern_White_Space`` code points (preserving exact string offsets)."""
    n = len(text)
    while idx < n and text[idx] in _RUST_PATTERN_WS_SET:
        idx += 1
    return idx


def _is_rust_id_start(ch: str) -> bool:
    """Return True if ``ch`` is a valid Rust identifier start (ASCII ``A-Za-z_`` or Unicode ``XID_Start``)."""
    o = ord(ch)
    if o < 128:
        return ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch == "_"
    return ch.isidentifier()


def _is_rust_id_continue(ch: str) -> bool:
    """Return True if ``ch`` is a valid Rust identifier continuation (ASCII ``A-Za-z0-9_`` or ``XID_Continue``)."""
    o = ord(ch)
    if o < 128:
        return ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "_"
    return ch in ("\u200c", "\u200d") or ("_" + ch).isidentifier()


def _scan_rust_ident(masked: str, pos: int) -> tuple[int, bool]:
    """Scan a Rust identifier or ``r#ident`` at ``pos``; return ``(end_pos, is_raw_ident)`` or ``(pos, False)``."""
    n = len(masked)
    if pos >= n:
        return (pos, False)
    ch0 = masked[pos]
    if (
        ch0 == "r"
        and pos + 2 < n
        and masked[pos + 1] == "#"
        and _is_rust_id_start(masked[pos + 2])
    ):
        ew = pos + 3
        while ew < n and _is_rust_id_continue(masked[ew]):
            ew += 1
        return (ew, True)
    if not _is_rust_id_start(ch0):
        return (pos, False)
    ew = pos + 1
    while ew < n and _is_rust_id_continue(masked[ew]):
        ew += 1
    return (ew, False)


_RUST_TEST_ATTR_RE = re.compile(
    rf"#{_RUST_WS_RE}*\[{_RUST_WS_RE}*(?:"
    rf"cfg{_RUST_WS_RE}*\({_RUST_WS_RE}*(?:test{_RUST_WS_RE}*|all{_RUST_WS_RE}*\((?:[^()]*,{_RUST_WS_RE}*)?test{_RUST_WS_RE}*(?:,[^()]*)?\)){_RUST_WS_RE}*\)"
    rf"|(?:[A-Za-z_][A-Za-z0-9_]*::)*test(?![0-9A-Za-z_\u0080-\U0010ffff])[^\]]*"
    rf"){_RUST_WS_RE}*\]"
)


def _rewind_rust_outer_doc_comments(raw_rs: str, min_pos: int, group_start: int, masked: str) -> int:
    """Include contiguous outer doc comments (``///`` / ``/** */``) preceding a stripped test item."""
    ws_start = group_start
    while ws_start > min_pos and masked[ws_start - 1] in _RUST_PATTERN_WS_SET:
        ws_start -= 1
    gap = raw_rs[ws_start:group_start]
    if "///" not in gap and "/**" not in gap:
        return group_start
    comments: list[tuple[int, str]] = []
    c = ws_start
    while c < group_start:
        while c < group_start and raw_rs[c] in _RUST_PATTERN_WS_SET:
            c += 1
        if c >= group_start:
            break
        if raw_rs.startswith("//", c):
            nl = raw_rs.find("\n", c)
            ce = group_start if (nl == -1 or nl > group_start) else nl
            seg = raw_rs[c:ce]
            if seg.startswith("//!"):
                kind = "inner"
            elif seg.startswith("///") and not seg.startswith("////"):
                kind = "outer"
            else:
                kind = "regular"
            comments.append((c, kind))
            c = ce
        elif raw_rs.startswith("/*", c):
            depth = 1
            k = c + 2
            while k < group_start and depth > 0:
                if raw_rs.startswith("/*", k):
                    depth += 1
                    k += 2
                elif raw_rs.startswith("*/", k):
                    depth -= 1
                    k += 2
                else:
                    k += 1
            ce = min(k, group_start)
            seg = raw_rs[c:ce]
            if seg.startswith("/*!"):
                kind = "inner"
            elif seg.startswith("/**") and not seg.startswith("/***") and seg != "/**/":
                kind = "outer"
            else:
                kind = "regular"
            comments.append((c, kind))
            c = ce
        else:
            break
    start_idx = 0
    for idx_c, (_, kind) in enumerate(comments):
        if kind == "inner":
            start_idx = idx_c + 1
    for c_pos, kind in comments[start_idx:]:
        if kind == "outer":
            return c_pos
    return group_start


_RUST_SCOPE_KW_SET = frozenset({"mod", "enum", "struct", "union", "trait", "impl", "fn"})
_RUST_GENERIC_HDR_KW_SET = frozenset({"enum", "struct", "union", "trait", "impl", "fn", "type"})
_RUST_ITEM_HOST_SCOPES = frozenset(
    {None, "mod", "fn", "block", "trait", "impl", "macro_brace", "macro_paren", "macro_bracket"}
)
_RUST_NON_FIELD_KW_SET = frozenset(
    {
        "as", "async", "await", "break", "const", "continue", "crate", "dyn", "else",
        "enum", "extern", "false", "fn", "for", "if", "impl", "in", "let", "loop",
        "match", "mod", "move", "pub", "return", "Self", "static", "struct", "super",
        "trait", "true", "type", "unsafe", "use", "where", "while",
    }
)


def _is_rust_brace_struct_field(masked: str, pos: int) -> bool:
    """Return True if ``masked[pos:]`` inside ``{ ... }`` starts a struct literal or pattern field."""
    n = len(masked)
    p = _skip_rust_ws(masked, pos)
    while p < n:
        ew_m, is_raw_m = _scan_rust_ident(masked, p)
        if ew_m > p and not is_raw_m and masked[p:ew_m] in ("ref", "mut"):
            p = _skip_rust_ws(masked, ew_m)
            continue
        break
    ew, is_raw = _scan_rust_ident(masked, p)
    if ew == p:
        return False
    if not is_raw and masked[p:ew] in _RUST_NON_FIELD_KW_SET:
        return False
    after = _skip_rust_ws(masked, ew)
    if after >= n:
        return False
    if masked[after] == ",":
        return True
    return masked[after] == ":" and (after + 1 >= n or masked[after + 1] != ":")


def _classify_rust_item_head(
    masked: str,
    pos: int,
    delim_map: dict[int, int] | None = None,
) -> tuple[bool, bool]:
    """Return ``(is_item_or_stmt_head, needs_semi)`` at ``masked[pos:]`` using exact Rust ``XID`` lexing."""
    n = len(masked)
    p = _skip_rust_ws(masked, pos)
    ew0, is_raw0 = _scan_rust_ident(masked, p)
    if ew0 > p and not is_raw0 and masked[p:ew0] == "pub":
        p = _skip_rust_ws(masked, ew0)
        if p < n and masked[p] == "(":
            end_v = (
                delim_map.get(p, -1)
                if delim_map is not None
                else _find_matching_delim(masked, p, "(", ")")
            )
            if end_v == -1:
                return (False, False)
            p = _skip_rust_ws(masked, end_v + 1)
    ew, is_raw = _scan_rust_ident(masked, p)
    if ew == p or is_raw:
        return (False, False)
    kw = masked[p:ew]
    if kw in ("static", "type", "use", "let"):
        return (True, True)
    if kw in ("mod", "struct", "enum", "fn", "trait", "impl"):
        return (True, False)
    if kw == "union":
        nw_u = _skip_rust_ws(masked, ew)
        ew_u, is_raw_u = _scan_rust_ident(masked, nw_u)
        if ew_u == nw_u:
            return (False, False)
        if not is_raw_u and masked[nw_u:ew_u] in ("as", "in", "else", "where"):
            return (False, False)
        return (True, False)
    if kw == "macro_rules":
        nw_m = _skip_rust_ws(masked, ew)
        if nw_m < n and masked[nw_m] == "!":
            nw_id = _skip_rust_ws(masked, nw_m + 1)
            ew_id, _ = _scan_rust_ident(masked, nw_id)
            if ew_id > nw_id:
                return (True, False)
        return (False, False)
    if kw == "const":
        nw_c = _skip_rust_ws(masked, ew)
        ew_c, is_raw_c = _scan_rust_ident(masked, nw_c)
        if ew_c > nw_c and not is_raw_c and masked[nw_c:ew_c] in ("fn", "async", "unsafe", "extern"):
            return (True, False)
        return (True, True)
    while kw in ("default", "const", "async", "unsafe", "extern"):
        p = _skip_rust_ws(masked, ew)
        if kw == "extern":
            ew_e, is_raw_e = _scan_rust_ident(masked, p)
            if ew_e > p and not is_raw_e and masked[p:ew_e] == "crate":
                return (True, True)
            if p < n and "0" <= masked[p] <= "9":
                while p < n and _is_rust_id_continue(masked[p]):
                    p += 1
                p = _skip_rust_ws(masked, p)
            if p < n and masked[p] == "{":
                return (True, False)
        ew, is_raw = _scan_rust_ident(masked, p)
        if ew == p or is_raw:
            return (kw == "extern", False)
        kw = masked[p:ew]
        if kw in ("fn", "trait", "impl", "mod"):
            return (True, False)
    return (False, False)


def _find_matching_turbofish_gt(
    masked: str,
    lt_idx: int,
    delim_map: dict[int, int] | None = None,
) -> int:
    """Match ``<...>`` starting at ``lt_idx`` in a Rust turbofish or type argument list."""
    n = len(masked)
    if lt_idx < 0 or lt_idx >= n or masked[lt_idx] != "<":
        return -1
    depth = 1
    p = lt_idx + 1
    while p < n:
        ch = masked[p]
        if ch in ("(", "[", "{"):
            pairs = {"(": ")", "[": "]", "{": "}"}
            end_d = (
                delim_map.get(p, -1)
                if delim_map is not None
                else _find_matching_delim(masked, p, ch, pairs[ch])
            )
            if end_d == -1:
                return -1
            p = end_d + 1
            continue
        if ch == "-" and p + 1 < n and masked[p + 1] == ">":
            p += 2
            continue
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
            if depth == 0:
                return p
        elif ch in (";", ")", "}", "]"):
            return -1
        p += 1
    return -1


def _find_matching_qualified_path_gt(
    masked: str,
    lt_idx: int,
    delim_map: dict[int, int] | None = None,
) -> int:
    """Match ``<Type>::`` or ``<Type as Trait>::`` at expression/pattern prefix; return ``>`` index or ``-1``."""
    gt_idx = _find_matching_turbofish_gt(masked, lt_idx, delim_map)
    if gt_idx == -1:
        return -1
    after_gt = _skip_rust_ws(masked, gt_idx + 1)
    if after_gt + 1 < len(masked) and masked[after_gt] == ":" and masked[after_gt + 1] == ":":
        return gt_idx
    return -1


def _starts_rust_word(masked: str, pos: int, word: str) -> bool:
    """Return True if ``masked[pos:]`` begins with standalone identifier ``word``."""
    if pos > 0 and (masked[pos - 1] == "#" or _is_rust_id_continue(masked[pos - 1])):
        return False
    ew, is_raw = _scan_rust_ident(masked, pos)
    return not is_raw and ew > pos and masked[pos:ew] == word


def _is_rust_rest_struct_pattern_brace(
    masked: str,
    brace_idx: int,
    brace_match: dict[int, int] | None = None,
) -> bool:
    """Return True if ``masked[brace_idx] == '{'`` ends with a struct rest pattern ``.. }``."""
    end_b = brace_match.get(brace_idx, -1) if brace_match is not None else _find_matching_delim(masked, brace_idx, "{", "}")
    if end_b == -1:
        return False
    p = end_b - 1
    while p > brace_idx and masked[p] in _RUST_PATTERN_WS_SET:
        p -= 1
    if p > brace_idx and masked[p] == ",":
        p -= 1
        while p > brace_idx and masked[p] in _RUST_PATTERN_WS_SET:
            p -= 1
    if p - 1 <= brace_idx or masked[p] != "." or masked[p - 1] != ".":
        return False
    return p - 2 == brace_idx or masked[p - 2] != "."


def _build_rust_delim_map(masked: str) -> dict[int, int]:
    """Precompute matching closing indices for ``(``, ``[``, ``{`` in masked Rust code in one O(N) pass."""
    pairs: dict[int, int] = {}
    p_stack: list[int] = []
    k_stack: list[int] = []
    b_stack: list[int] = []
    for idx_d, ch_d in enumerate(masked):
        if ch_d == "(":
            p_stack.append(idx_d)
        elif ch_d == ")" and p_stack:
            pairs[p_stack.pop()] = idx_d
        elif ch_d == "[":
            k_stack.append(idx_d)
        elif ch_d == "]" and k_stack:
            pairs[k_stack.pop()] = idx_d
        elif ch_d == "{":
            b_stack.append(idx_d)
        elif ch_d == "}" and b_stack:
            pairs[b_stack.pop()] = idx_d
    return pairs


def _consume_rust_as_type(
    masked: str,
    pos: int,
    delim_map: dict[int, int] | None = None,
) -> int:
    """Advance past a Rust ``TypeNoBounds`` starting at ``pos`` (immediately after ``as`` or ``->``)."""
    n = len(masked)
    k = _skip_rust_ws(masked, pos)
    while k < n:
        k = _skip_rust_ws(masked, k)
        if k >= n:
            return n
        ch = masked[k]
        if ch == "*":
            k = _skip_rust_ws(masked, k + 1)
            for ptr_kw in ("const", "mut"):
                if _starts_rust_word(masked, k, ptr_kw):
                    k += len(ptr_kw)
                    break
            continue
        if ch == "&":
            k = _skip_rust_ws(masked, k + 1)
            if k < n and masked[k] == "'":
                ew_lt, _ = _scan_rust_ident(masked, k + 1)
                k = _skip_rust_ws(masked, max(k + 1, ew_lt))
            if _starts_rust_word(masked, k, "mut"):
                k += 3
            continue
        if ch == "!":
            return k + 1
        if ch in ("(", "["):
            end_d = (
                delim_map.get(k, -1)
                if delim_map is not None
                else _find_matching_delim(masked, k, ch, ")" if ch == "(" else "]")
            )
            return (end_d + 1) if end_d != -1 else n
        if _starts_rust_word(masked, k, "dyn") or _starts_rust_word(masked, k, "impl"):
            k += 3 if masked.startswith("dyn", k) else 4
            k = _skip_rust_ws(masked, k)
            if k < n and masked[k] == "?":
                k += 1
            continue
        if _starts_rust_word(masked, k, "for"):
            lt_f = _skip_rust_ws(masked, k + 3)
            if lt_f < n and masked[lt_f] == "<":
                gt_f = _find_matching_turbofish_gt(masked, lt_f, delim_map)
                if gt_f != -1:
                    k = gt_f + 1
                    continue
        if _starts_rust_word(masked, k, "unsafe"):
            k += 6
            continue
        if _starts_rust_word(masked, k, "extern"):
            k = _skip_rust_ws(masked, k + 6)
            if k < n and "0" <= masked[k] <= "9":
                while k < n and _is_rust_id_continue(masked[k]):
                    k += 1
            continue
        if _starts_rust_word(masked, k, "fn"):
            p_fn = _skip_rust_ws(masked, k + 2)
            if p_fn < n and masked[p_fn] == "(":
                end_p = (
                    delim_map.get(p_fn, -1)
                    if delim_map is not None
                    else _find_matching_delim(masked, p_fn, "(", ")")
                )
                if end_p == -1:
                    return n
                after_p = _skip_rust_ws(masked, end_p + 1)
                if after_p + 1 < n and masked[after_p] == "-" and masked[after_p + 1] == ">":
                    k = after_p + 2
                    continue
                return end_p + 1
        if ch == "<":
            q_gt = _find_matching_qualified_path_gt(masked, k, delim_map)
            if q_gt == -1:
                return k
            k = _skip_rust_ws(masked, _skip_rust_ws(masked, q_gt + 1) + 2)
        elif ch == ":" and k + 1 < n and masked[k + 1] == ":":
            k = _skip_rust_ws(masked, k + 2)
        while k < n:
            ew, _ = _scan_rust_ident(masked, k)
            if ew == k:
                return k
            k = ew
            nw = _skip_rust_ws(masked, k)
            if nw < n and masked[nw] == "!":
                m_open = _skip_rust_ws(masked, nw + 1)
                if m_open < n and masked[m_open] in ("(", "[", "{"):
                    pairs = {"(": ")", "[": "]", "{": "}"}
                    end_m = (
                        delim_map.get(m_open, -1)
                        if delim_map is not None
                        else _find_matching_delim(masked, m_open, masked[m_open], pairs[masked[m_open]])
                    )
                    return (end_m + 1) if end_m != -1 else n
                return k
            if nw < n and masked[nw] == "<":
                gt_idx = _find_matching_turbofish_gt(masked, nw, delim_map)
                if gt_idx == -1:
                    return k
                k = gt_idx + 1
                nw = _skip_rust_ws(masked, k)
            elif nw < n and masked[nw] == "(":
                end_p = (
                    delim_map.get(nw, -1)
                    if delim_map is not None
                    else _find_matching_delim(masked, nw, "(", ")")
                )
                if end_p == -1:
                    return n
                k = end_p + 1
                nw = _skip_rust_ws(masked, k)
                if nw + 1 < n and masked[nw] == "-" and masked[nw + 1] == ">":
                    k = nw + 2
                    break
            if nw + 1 < n and masked[nw] == ":" and masked[nw + 1] == ":":
                after_cc = _skip_rust_ws(masked, nw + 2)
                if after_cc < n and masked[after_cc] == "<":
                    gt_idx = _find_matching_turbofish_gt(masked, after_cc, delim_map)
                    if gt_idx != -1:
                        k = gt_idx + 1
                        nw2 = _skip_rust_ws(masked, k)
                        if nw2 + 1 < n and masked[nw2] == ":" and masked[nw2 + 1] == ":":
                            k = _skip_rust_ws(masked, nw2 + 2)
                            continue
                        return k
                k = after_cc
                continue
            return k
    return k


def _scan_rust_no_struct_lit_header(
    masked: str,
    start_pos: int,
    delim_map: dict[int, int],
    ctrl_cache: dict[int, tuple[int, int]],
) -> int:
    """Return opening ``{`` index of the body following a Rust ``if``/``while``/``match``/``for ... in`` header."""
    n = len(masked)
    k = start_pos
    at_operand_end = False
    in_let_pat = False
    after_break_kw = False
    while k < n:
        ch = masked[k]
        if ch in _RUST_PATTERN_WS_SET:
            k += 1
            continue
        was_after_break = after_break_kw
        after_break_kw = False
        if ch in (";", ")", "]", "}"):
            return -1
        if ch in ("(", "["):
            end_d = delim_map.get(k, -1)
            if end_d == -1:
                return -1
            if not in_let_pat:
                at_operand_end = True
            k = end_d + 1
            continue
        if ch == "{":
            if not in_let_pat and at_operand_end:
                return k
            end_b = delim_map.get(k, -1)
            if end_b == -1:
                return -1
            if not in_let_pat:
                at_operand_end = True
            k = end_b + 1
            continue
        if ch == "-" and k + 1 < n and masked[k + 1] == ">":
            k += 2
            continue
        if ch == "=" and k + 1 < n and masked[k + 1] == ">":
            return -1
        if ch == "#":
            j_a = _skip_rust_ws(masked, k + 1)
            if j_a < n and masked[j_a] == "[":
                end_a = delim_map.get(j_a, -1)
                k = (end_a + 1) if end_a != -1 else (k + 1)
                continue
            k += 1
            continue
        if ch == "'":
            if not in_let_pat and not at_operand_end:
                _, sub_end = _analyze_rust_expr_with_block(masked, k, delim_map, ctrl_cache)
                if sub_end != -1:
                    at_operand_end = True
                    k = sub_end
                    continue
            ew_lt, _ = _scan_rust_ident(masked, k + 1)
            q = max(k + 1, ew_lt)
            if not in_let_pat and was_after_break:
                nw_lbl = _skip_rust_ws(masked, q)
                if nw_lbl < n and masked[nw_lbl] == "{":
                    at_operand_end = True
            k = q
            continue
        if ch == "<" and (in_let_pat or not at_operand_end):
            q_gt = _find_matching_qualified_path_gt(masked, k, delim_map)
            if q_gt != -1:
                if not in_let_pat:
                    at_operand_end = True
                k = q_gt + 1
                continue
        if ch == ":" and k + 1 < n and masked[k + 1] == ":":
            lt_pos = _skip_rust_ws(masked, k + 2)
            if lt_pos < n and masked[lt_pos] == "<":
                gt_pos = _find_matching_turbofish_gt(masked, lt_pos, delim_map)
                if gt_pos != -1:
                    if not in_let_pat:
                        at_operand_end = True
                    k = gt_pos + 1
                    continue
            at_operand_end = False
            k += 2
            continue
        if ch == "|" and not in_let_pat:
            if k + 1 < n and masked[k + 1] == "|":
                if not at_operand_end:
                    after_cl = _skip_rust_closure_head(masked, k, delim_map)
                    at_operand_end = after_cl > k and masked[after_cl - 1] == "}"
                    k = after_cl
                else:
                    at_operand_end = False
                    k += 2
                continue
            if not at_operand_end:
                after_cl = _skip_rust_closure_head(masked, k, delim_map)
                at_operand_end = after_cl > k and masked[after_cl - 1] == "}"
                k = after_cl
                continue
            at_operand_end = False
            k += 2 if (k + 1 < n and masked[k + 1] == "=") else 1
            continue
        ew, is_raw_w = _scan_rust_ident(masked, k)
        if ew > k:
            if is_raw_w:
                if not in_let_pat:
                    at_operand_end = True
                k = ew
                continue
            w = masked[k:ew]
            if w == "let":
                in_let_pat = True
                at_operand_end = False
                k = ew
                continue
            if in_let_pat:
                k = ew
                continue
            if w == "as":
                k = _consume_rust_as_type(masked, ew, delim_map)
                at_operand_end = True
                continue
            if not at_operand_end and w in ("if", "while", "for", "match", "loop", "unsafe", "const", "async"):
                _, sub_end = _analyze_rust_expr_with_block(masked, k, delim_map, ctrl_cache)
                if sub_end != -1:
                    at_operand_end = True
                    k = sub_end
                    continue
            if w == "break":
                nw_brk = _skip_rust_ws(masked, ew)
                if nw_brk < n and masked[nw_brk] == "{":
                    at_operand_end = True
                else:
                    at_operand_end = False
                    after_break_kw = True
                k = ew
                continue
            if w == "for":
                lt_f = _skip_rust_ws(masked, ew)
                if lt_f < n and masked[lt_f] == "<" and _find_matching_qualified_path_gt(masked, lt_f, delim_map) == -1:
                    gt_f = _find_matching_turbofish_gt(masked, lt_f, delim_map)
                    if gt_f != -1:
                        ew = gt_f + 1
                at_operand_end = False
            elif w in (
                "async", "box", "const", "else", "fn", "if",
                "loop", "match", "move", "mut", "ref", "return", "static", "unsafe", "while",
            ):
                at_operand_end = False
            else:
                at_operand_end = True
            k = ew
            continue
        if "0" <= ch <= "9":
            ew = k + 1
            while ew < n and _is_rust_id_continue(masked[ew]):
                ew += 1
            if not in_let_pat:
                at_operand_end = True
            k = ew
            continue
        if ch == "=":
            if k + 1 < n and masked[k + 1] == "=":
                at_operand_end = False
                k += 2
                continue
            in_let_pat = False
            at_operand_end = False
            k += 1
            continue
        if ch == "?":
            if not in_let_pat:
                at_operand_end = True
            k += 1
            continue
        if ch == ".":
            if k + 1 < n and masked[k + 1] == ".":
                if k + 2 < n and masked[k + 2] == "=":
                    at_operand_end = False
                    k += 3
                else:
                    # Under `NO_STRUCT_LITERAL`, `.. {` / `x.. {` terminates the range and opens the body `{`.
                    if not in_let_pat:
                        nw_dot = _skip_rust_ws(masked, k + 2)
                        at_operand_end = nw_dot < n and masked[nw_dot] == "{"
                    k += 2
                continue
            if not in_let_pat and k > start_pos and "0" <= masked[k - 1] <= "9":
                after_dot = k + 1
                if after_dot >= n or not (_is_rust_id_start(masked[after_dot]) or ("0" <= masked[after_dot] <= "9")):
                    at_operand_end = True
                    k += 1
                    continue
            at_operand_end = False
            k += 1
            continue
        if not in_let_pat:
            at_operand_end = False
        k += 1
    return -1


def _analyze_rust_expr_with_block(
    masked: str,
    pos: int,
    delim_map: dict[int, int],
    ctrl_cache: dict[int, tuple[int, int]],
) -> tuple[int, int]:
    """Return ``(body_open_brace_idx, expr_end_idx)`` if ``masked[pos:]`` starts a Rust ``ExprWithBlock``, else ``(-1, -1)``."""
    n = len(masked)
    p0 = _skip_rust_ws(masked, pos)
    cached = ctrl_cache.get(p0)
    if cached is not None:
        return cached
    p = p0
    if p < n and masked[p] == "'":
        ew_lbl, _ = _scan_rust_ident(masked, p + 1)
        if ew_lbl == p + 1:
            ctrl_cache[p0] = (-1, -1)
            return (-1, -1)
        q = _skip_rust_ws(masked, ew_lbl)
        if q < n and masked[q] == ":" and (q + 1 >= n or masked[q + 1] != ":"):
            p = _skip_rust_ws(masked, q + 1)
        else:
            ctrl_cache[p0] = (-1, -1)
            return (-1, -1)
    if p >= n:
        ctrl_cache[p0] = (-1, -1)
        return (-1, -1)
    if masked[p] == "{":
        end_b = delim_map.get(p, -1)
        res = (p, (end_b + 1) if end_b != -1 else n)
        ctrl_cache[p0] = res
        return res
    ew, is_raw_kw = _scan_rust_ident(masked, p)
    if ew == p or is_raw_kw:
        ctrl_cache[p0] = (-1, -1)
        return (-1, -1)
    kw = masked[p:ew]
    if kw in ("loop", "unsafe", "async", "const"):
        after_kw = _skip_rust_ws(masked, ew)
        if kw == "async" and _starts_rust_word(masked, after_kw, "move"):
            after_kw = _skip_rust_ws(masked, after_kw + 4)
        if after_kw < n and masked[after_kw] == "{":
            end_b = delim_map.get(after_kw, -1)
            res = (after_kw, (end_b + 1) if end_b != -1 else n)
            ctrl_cache[p0] = res
            return res
        ctrl_cache[p0] = (-1, -1)
        return (-1, -1)
    if kw == "for":
        after_for = _skip_rust_ws(masked, ew)
        if after_for < n and masked[after_for] == "<":
            q_for = _find_matching_qualified_path_gt(masked, after_for, delim_map)
            if q_for == -1:
                ctrl_cache[p0] = (-1, -1)
                return (-1, -1)
            k_for = q_for + 1
        else:
            k_for = after_for
        after_in = -1
        while k_for < n:
            cf = masked[k_for]
            if cf in _RUST_PATTERN_WS_SET:
                k_for += 1
                continue
            if cf in (";", ")", "]", "}"):
                break
            if cf in ("(", "[", "{"):
                end_f = delim_map.get(k_for, -1)
                if end_f == -1:
                    break
                k_for = end_f + 1
                continue
            if cf == "<":
                gt_f = _find_matching_turbofish_gt(masked, k_for, delim_map)
                if gt_f == -1:
                    break
                k_for = gt_f + 1
                continue
            ew_f, is_raw_f = _scan_rust_ident(masked, k_for)
            if ew_f > k_for:
                if not is_raw_f and masked[k_for:ew_f] == "in":
                    after_in = ew_f
                    break
                k_for = ew_f
                continue
            k_for += 1
        if after_in == -1:
            ctrl_cache[p0] = (-1, -1)
            return (-1, -1)
        body_b = _scan_rust_no_struct_lit_header(masked, after_in, delim_map, ctrl_cache)
        if body_b == -1:
            ctrl_cache[p0] = (-1, -1)
            return (-1, -1)
        end_b = delim_map.get(body_b, -1)
        res = (body_b, (end_b + 1) if end_b != -1 else n)
        ctrl_cache[p0] = res
        return res
    if kw == "match":
        body_b = _scan_rust_no_struct_lit_header(masked, ew, delim_map, ctrl_cache)
        if body_b == -1:
            ctrl_cache[p0] = (-1, -1)
            return (-1, -1)
        end_b = delim_map.get(body_b, -1)
        res = (body_b, (end_b + 1) if end_b != -1 else n)
        ctrl_cache[p0] = res
        return res
    if kw in ("if", "while"):
        body_b = _scan_rust_no_struct_lit_header(masked, ew, delim_map, ctrl_cache)
        if body_b == -1:
            ctrl_cache[p0] = (-1, -1)
            return (-1, -1)
        end_b = delim_map.get(body_b, -1)
        cur_end = (end_b + 1) if end_b != -1 else n
        if kw == "if":
            next_ws = _skip_rust_ws(masked, cur_end)
            if _starts_rust_word(masked, next_ws, "else"):
                after_else = _skip_rust_ws(masked, next_ws + 4)
                if after_else < n and masked[after_else] == "{":
                    eb2 = delim_map.get(after_else, -1)
                    cur_end = (eb2 + 1) if eb2 != -1 else n
                elif _starts_rust_word(masked, after_else, "if"):
                    _, tail_end = _analyze_rust_expr_with_block(masked, after_else, delim_map, ctrl_cache)
                    if tail_end != -1:
                        cur_end = tail_end
        res = (body_b, cur_end)
        ctrl_cache[p0] = res
        return res
    ctrl_cache[p0] = (-1, -1)
    return (-1, -1)


def _end_of_rust_closure_signature(
    masked: str,
    bar_idx: int,
    delim_map: dict[int, int] | None = None,
) -> tuple[int, bool]:
    """Return ``(sig_end_idx, has_explicit_return_type)`` after ``|params| [-> RetType]``, or ``(-1, False)``."""
    n = len(masked)
    if bar_idx + 1 < n and masked[bar_idx + 1] == "|":
        p = bar_idx + 2
    else:
        p = bar_idx + 1
        p_angle = 0
        in_param_type = False
        while p < n:
            c = masked[p]
            if c in ("(", "[", "{"):
                pairs = {"(": ")", "[": "]", "{": "}"}
                end_d = (
                    delim_map.get(p, -1)
                    if delim_map is not None
                    else _find_matching_delim(masked, p, c, pairs[c])
                )
                p = (end_d + 1) if end_d != -1 else n
                continue
            if c == "-" and p + 1 < n and masked[p + 1] == ">":
                p += 2
                continue
            if c == ":" and p + 1 < n and masked[p + 1] == ":":
                p += 2
                continue
            ew, is_raw_c = _scan_rust_ident(masked, p)
            if ew > p:
                if not is_raw_c and in_param_type and p_angle == 0 and masked[p:ew] in ("true", "false"):
                    return (-1, False)
                p = ew
                continue
            if p_angle == 0:
                if c == ":":
                    in_param_type = True
                    p += 1
                    continue
                if c == ",":
                    in_param_type = False
                    p += 1
                    continue
                if in_param_type and (("0" <= c <= "9") or (c == "." and p + 1 < n and masked[p + 1] == ".")):
                    # Bare literal or range `..` cannot appear at top level of a parameter Type after `:`.
                    return (-1, False)
            if c == "<":
                p_angle += 1
            elif c == ">" and p_angle > 0:
                p_angle -= 1
            elif c == "|" and p_angle == 0:
                p += 1
                break
            elif c in (";", "}", "]") and p_angle == 0:
                return (-1, False)
            p += 1
        else:
            return (-1, False)
    after_bar = _skip_rust_ws(masked, p)
    if after_bar + 1 < n and masked[after_bar] == "-" and masked[after_bar + 1] == ">":
        return (_consume_rust_as_type(masked, after_bar + 2, delim_map), True)
    return (p, False)


def _skip_rust_closure_head(
    masked: str,
    bar_idx: int,
    delim_map: dict[int, int] | None = None,
) -> int:
    """Advance past a Rust closure parameter list ``|...|`` (or ``||``) and optional ``-> RetType { body }``."""
    sig_end, has_ret = _end_of_rust_closure_signature(masked, bar_idx, delim_map)
    if sig_end == -1:
        return bar_idx + 1
    if has_ret:
        b_pos = _skip_rust_ws(masked, sig_end)
        if b_pos < len(masked) and masked[b_pos] == "{":
            end_b = (
                delim_map.get(b_pos, -1)
                if delim_map is not None
                else _find_matching_delim(masked, b_pos, "{", "}")
            )
            return (end_b + 1) if end_b != -1 else len(masked)
    return sig_end


def _rust_test_item_spans_with_scopes(
    masked: str,
    *,
    raw_rs: str | None = None,
) -> list[tuple[int, int, str | None]]:
    """Strict linear O(N) lexical-state scan returning ``[(start, end, enclosing_scope), ...]``
    for Rust ``#[cfg(test)]`` and ``#[test]`` items and members.

    Maintains incremental lexical state (``last_item_kw``, ``ts_state``, ``ts_angle``, ``fn_state``,
    ``fn_angle``, ``saw_bang``) with zero prefix re-slicing, distinguishing ``enum``/``struct``/``union``/
    ``enum_variant_struct`` members, ``tuple_struct``/``tuple_variant`` fields, ``fn_params`` declaration
    parameters, call/tuple expressions (``paren``), array elements (``bracket``), and macro invocations
    (``macro_paren`` / ``macro_bracket`` / ``macro_brace``).
    """
    n = len(masked)
    spans: list[tuple[int, int, str | None]] = []
    scope_stack: list[str] = []
    # Enclosing item header state (`mod`/`enum`/`struct`/`union`/`trait`/`impl`/`fn`)
    # scoped to `item_kw_depth` with header angle depth `item_kw_angle`:
    last_item_kw: str | None = None
    item_kw_depth = 0
    item_kw_angle = 0
    item_kw_stack: list[tuple[str, int, int]] = []
    # Tuple-struct header state scoped to its opening delimiter depth `ts_depth`:
    # 0 = idle, 1 = saw `struct`, 2 = saw `struct <Ident>` (or closed `<...>`), 3 = inside `struct <Ident><...>`
    ts_state = 0
    ts_angle = 0
    ts_depth = 0
    ts_hdr_stack: list[tuple[int, int, int]] = []
    # Function parameter header state scoped to its opening delimiter depth `fn_depth`:
    # 0 = idle, 1 = saw `fn`, 2 = saw `fn <Ident>` (or closed `<...>`), 3 = inside `fn <Ident><...>`
    fn_state = 0
    fn_angle = 0
    fn_depth = 0
    fn_hdr_stack: list[tuple[int, int, int]] = []
    # Generic parameter list state (`<...>`) scoped to `gen_depth` for `#[cfg(test)]` generic params:
    # 0 = idle, 1 = saw generic item keyword, 2 = ready for `<`, 3 = inside `<...>`
    gen_state = 0
    gen_angle = 0
    gen_depth = 0
    gen_hdr_stack: list[tuple[int, int, int]] = []
    # Pattern & match-arm state stacks so struct patterns (`Entry { tag: 'a' | 'b', .. }`) and `match` arms
    # distinguish pattern OR-bars (`|`) from closure heads (`|params| body`):
    pat_mode: str | None = None
    pat_depth = 0
    pat_stack: list[tuple[str, int]] = []
    match_body_braces: set[int] = set()
    # Each entry: [match_body_depth, phase ("pat"|"guard"|"rhs"), rhs_end_brace_idx (int, -1 if non-block)]
    match_arm_stack: list[list[int | str]] = []
    fn_param_stack: list[list[int | bool]] = []
    # Each entry: [macro_depth, saw_first_comma_bool]
    matches_macro_stack: list[list[int | bool]] = []
    expr_angle_end_by_depth: dict[int, int] = {}
    main_at_operand_end = False
    delim_map: dict[int, int] | None = None
    ctrl_cache: dict[int, tuple[int, int]] = {}
    last_ident_before_bang: str | None = None
    saw_bang = False
    enum_discrim = False
    i = 0
    min_pos = 0
    while i < n:
        cur_depth = len(scope_stack)
        cur_scope = scope_stack[-1] if scope_stack else None
        ch0 = masked[i]
        if ch0 in _RUST_PATTERN_WS_SET:
            i += 1
            continue
        end_w, is_raw_ident = _scan_rust_ident(masked, i)
        if end_w > i:
            word = masked[i:end_w]
            saw_bang = False
            last_ident_before_bang = None if is_raw_ident else word
            if not is_raw_ident:
                if word == "match" and cur_scope not in ("enum", "struct", "union", "enum_variant_struct", "struct_pat"):
                    if delim_map is None:
                        delim_map = _build_rust_delim_map(masked)
                    m_brace, _ = _analyze_rust_expr_with_block(masked, i, delim_map, ctrl_cache)
                    if m_brace != -1:
                        match_body_braces.add(m_brace)
                elif word == "let" and cur_scope not in ("enum", "struct", "union", "enum_variant_struct"):
                    if pat_mode is not None and pat_depth < cur_depth:
                        pat_stack.append((pat_mode, pat_depth))
                    pat_mode = "let"
                    pat_depth = cur_depth
                elif word == "for":
                    nw_for = _skip_rust_ws(masked, end_w)
                    if delim_map is None and nw_for < n and masked[nw_for] == "<":
                        delim_map = _build_rust_delim_map(masked)
                    if (
                        nw_for < n
                        and masked[nw_for] == "<"
                        and _find_matching_qualified_path_gt(masked, nw_for, delim_map) == -1
                    ):
                        gt_for = _find_matching_turbofish_gt(masked, nw_for, delim_map)
                        if gt_for != -1:
                            expr_angle_end_by_depth[cur_depth] = max(
                                expr_angle_end_by_depth.get(cur_depth, -1), gt_for
                            )
                    elif (
                        cur_scope in ("fn", "block", "match", "paren", "bracket")
                        and not (last_item_kw == "impl" and item_kw_depth == cur_depth)
                    ):
                        if pat_mode is not None and pat_depth < cur_depth:
                            pat_stack.append((pat_mode, pat_depth))
                        pat_mode = "for"
                        pat_depth = cur_depth
                elif word == "in" and pat_mode == "for" and cur_depth == pat_depth:
                    if pat_stack:
                        pat_mode, pat_depth = pat_stack.pop()
                    else:
                        pat_mode = None
                        pat_depth = 0
                elif word == "as" and i > expr_angle_end_by_depth.get(cur_depth, -1) and (
                    (match_arm_stack and cur_depth == int(match_arm_stack[-1][0]))
                    or (matches_macro_stack and cur_depth == int(matches_macro_stack[-1][0]))
                ):
                    if delim_map is None:
                        delim_map = _build_rust_delim_map(masked)
                    after_as_ty = _consume_rust_as_type(masked, end_w, delim_map)
                    if after_as_ty > end_w:
                        expr_angle_end_by_depth[cur_depth] = max(
                            expr_angle_end_by_depth.get(cur_depth, -1), after_as_ty - 1
                        )
                elif word == "if":
                    if pat_mode == "matches" and cur_depth == pat_depth:
                        if pat_stack:
                            pat_mode, pat_depth = pat_stack.pop()
                        else:
                            pat_mode = None
                            pat_depth = 0
                    elif (
                        match_arm_stack
                        and cur_depth == match_arm_stack[-1][0]
                        and match_arm_stack[-1][1] == "pat"
                    ):
                        match_arm_stack[-1][1] = "guard"
            if word == "fn" and not is_raw_ident:
                if fn_state != 0:
                    fn_hdr_stack.append((fn_state, fn_angle, fn_depth))
                fn_state = 1
                fn_angle = 0
                fn_depth = cur_depth
            elif cur_depth == fn_depth:
                if fn_state == 1:
                    fn_state = 2
                elif fn_state != 3:
                    fn_state = 0
            if cur_scope in _RUST_ITEM_HOST_SCOPES:
                if not is_raw_ident and word in _RUST_GENERIC_HDR_KW_SET and not (gen_state == 3 and cur_depth >= gen_depth):
                    if gen_state != 0:
                        gen_hdr_stack.append((gen_state, gen_angle, gen_depth))
                    gen_state = 2 if word == "impl" else 1
                    gen_angle = 0
                    gen_depth = cur_depth
                elif cur_depth == gen_depth:
                    if gen_state == 1:
                        gen_state = 2
                    elif gen_state != 3:
                        gen_state = 0
                is_scope_kw = not is_raw_ident and word in _RUST_SCOPE_KW_SET
                if is_scope_kw and word == "union":
                    nw = _skip_rust_ws(masked, end_w)
                    nw_end, is_raw_u = _scan_rust_ident(masked, nw)
                    if nw_end == nw or (not is_raw_u and masked[nw:nw_end] in ("as", "in", "else", "where")):
                        is_scope_kw = False
                if is_scope_kw:
                    if last_item_kw is not None and item_kw_depth == cur_depth and word in ("fn", "impl"):
                        pass
                    else:
                        if last_item_kw is not None and item_kw_depth < cur_depth:
                            item_kw_stack.append((last_item_kw, item_kw_depth, item_kw_angle))
                        last_item_kw = word
                        item_kw_depth = cur_depth
                        item_kw_angle = 0
                        if word == "struct":
                            if ts_state != 0:
                                ts_hdr_stack.append((ts_state, ts_angle, ts_depth))
                            ts_state = 1
                            ts_angle = 0
                            ts_depth = cur_depth
                        elif cur_depth == ts_depth and ts_state != 3:
                            ts_state = 0
                            ts_angle = 0
                elif cur_depth == ts_depth:
                    if ts_state == 1:
                        ts_state = 2
                    elif ts_state != 3:
                        ts_state = 0
            main_at_operand_end = is_raw_ident or word not in (
                "as", "async", "box", "break", "const", "else", "for", "if", "in",
                "let", "loop", "match", "move", "mut", "ref", "return", "static",
                "unsafe", "where", "while",
            )
            i = end_w
            continue
        if ch0 == "-" and i + 1 < n and masked[i + 1] == ">":
            saw_bang = False
            last_ident_before_bang = None
            main_at_operand_end = False
            i += 2
            continue
        if ch0 == "=" and i + 1 < n and masked[i + 1] == ">":
            saw_bang = False
            last_ident_before_bang = None
            main_at_operand_end = False
            if match_arm_stack and cur_depth == match_arm_stack[-1][0]:
                if delim_map is None:
                    delim_map = _build_rust_delim_map(masked)
                _, rhs_end = _analyze_rust_expr_with_block(masked, i + 2, delim_map, ctrl_cache)
                match_arm_stack[-1][1] = "rhs"
                match_arm_stack[-1][2] = (
                    (rhs_end - 1) if (rhs_end > i + 2 and masked[rhs_end - 1] == "}") else -1
                )
            while pat_mode is not None and pat_depth >= cur_depth:
                if pat_stack:
                    pat_mode, pat_depth = pat_stack.pop()
                else:
                    pat_mode = None
                    pat_depth = 0
            i += 2
            continue
        if ch0 == ":" and i + 1 < n and masked[i + 1] == ":":
            saw_bang = False
            last_ident_before_bang = None
            main_at_operand_end = False
            lt_tb = _skip_rust_ws(masked, i + 2)
            if lt_tb < n and masked[lt_tb] == "<":
                gt_tb = _find_matching_turbofish_gt(masked, lt_tb, delim_map)
                if gt_tb != -1:
                    expr_angle_end_by_depth[cur_depth] = max(
                        expr_angle_end_by_depth.get(cur_depth, -1), gt_tb
                    )
            i += 2
            continue
        if "0" <= ch0 <= "9":
            saw_bang = False
            last_ident_before_bang = None
            main_at_operand_end = True
            if cur_depth == ts_depth and ts_state != 3:
                ts_state = 0
            if cur_depth == fn_depth and fn_state != 3:
                fn_state = 0
            if cur_depth == gen_depth and gen_state != 3:
                gen_state = 0
            ew_num = i + 1
            while ew_num < n and _is_rust_id_continue(masked[ew_num]):
                ew_num += 1
            i = ew_num
            continue
        if ch0 != "#":
            if ch0 == "!":
                saw_bang = True
                if cur_depth == ts_depth and ts_state != 3:
                    ts_state = 0
                if cur_depth == fn_depth and fn_state != 3:
                    fn_state = 0
                if cur_depth == gen_depth and gen_state != 3:
                    gen_state = 0
            elif ch0 == "<":
                saw_bang = False
                last_ident_before_bang = None
                if not main_at_operand_end and (
                    (match_arm_stack and cur_depth == int(match_arm_stack[-1][0]))
                    or (matches_macro_stack and cur_depth == int(matches_macro_stack[-1][0]))
                ):
                    q_gt_m = _find_matching_qualified_path_gt(masked, i, delim_map)
                    if q_gt_m != -1:
                        expr_angle_end_by_depth[cur_depth] = max(
                            expr_angle_end_by_depth.get(cur_depth, -1), q_gt_m
                        )
                if last_item_kw is not None and cur_depth == item_kw_depth:
                    item_kw_angle += 1
                if cur_depth == fn_depth:
                    if fn_state == 2:
                        fn_state = 3
                        fn_angle = 1
                    elif fn_state == 3:
                        fn_angle += 1
                if cur_scope in _RUST_ITEM_HOST_SCOPES and cur_depth == ts_depth:
                    if ts_state == 2:
                        ts_state = 3
                        ts_angle = 1
                    elif ts_state == 3:
                        ts_angle += 1
                if cur_scope in _RUST_ITEM_HOST_SCOPES and cur_depth == gen_depth:
                    if gen_state == 2:
                        gen_state = 3
                        gen_angle = 1
                    elif gen_state == 3:
                        gen_angle += 1
            elif ch0 == ">":
                saw_bang = False
                last_ident_before_bang = None
                if last_item_kw is not None and cur_depth == item_kw_depth and item_kw_angle > 0:
                    item_kw_angle -= 1
                if cur_depth == fn_depth and fn_state == 3:
                    fn_angle -= 1
                    if fn_angle <= 0:
                        fn_state = 2
                        fn_angle = 0
                if cur_scope in _RUST_ITEM_HOST_SCOPES and cur_depth == ts_depth and ts_state == 3:
                    ts_angle -= 1
                    if ts_angle <= 0:
                        ts_state = 2
                        ts_angle = 0
                if cur_scope in _RUST_ITEM_HOST_SCOPES and cur_depth == gen_depth and gen_state == 3:
                    gen_angle -= 1
                    if gen_angle <= 0:
                        if gen_hdr_stack:
                            gen_state, gen_angle, gen_depth = gen_hdr_stack.pop()
                        else:
                            gen_state = gen_angle = gen_depth = 0
            elif ch0 == "[":
                scope_stack.append("macro_bracket" if saw_bang else "bracket")
                if saw_bang and last_ident_before_bang == "matches":
                    matches_macro_stack.append([len(scope_stack), False])
                saw_bang = False
                last_ident_before_bang = None
                if cur_depth == ts_depth and ts_state != 3:
                    ts_state = 0
                if cur_depth == fn_depth and fn_state != 3:
                    fn_state = 0
                if cur_depth == gen_depth and gen_state != 3:
                    gen_state = 0
            elif ch0 == "]":
                saw_bang = False
                last_ident_before_bang = None
                if scope_stack and scope_stack[-1] in ("bracket", "macro_bracket"):
                    scope_stack.pop()
                new_depth = len(scope_stack)
                while matches_macro_stack and int(matches_macro_stack[-1][0]) > new_depth:
                    matches_macro_stack.pop()
                while last_item_kw is not None and item_kw_depth > new_depth:
                    if item_kw_stack:
                        last_item_kw, item_kw_depth, item_kw_angle = item_kw_stack.pop()
                    else:
                        last_item_kw = None
                        item_kw_depth = item_kw_angle = 0
                while fn_state != 0 and fn_depth > new_depth:
                    if fn_hdr_stack:
                        fn_state, fn_angle, fn_depth = fn_hdr_stack.pop()
                    else:
                        fn_state = fn_angle = fn_depth = 0
                while ts_state != 0 and ts_depth > new_depth:
                    if ts_hdr_stack:
                        ts_state, ts_angle, ts_depth = ts_hdr_stack.pop()
                    else:
                        ts_state = ts_angle = ts_depth = 0
                while gen_state != 0 and gen_depth > new_depth:
                    if gen_hdr_stack:
                        gen_state, gen_angle, gen_depth = gen_hdr_stack.pop()
                    else:
                        gen_state = gen_angle = gen_depth = 0
                while pat_mode is not None and pat_depth > new_depth:
                    if pat_stack:
                        pat_mode, pat_depth = pat_stack.pop()
                    else:
                        pat_mode = None
                        pat_depth = 0
            elif ch0 == "(":
                if saw_bang:
                    scope_stack.append("macro_paren")
                    if last_ident_before_bang == "matches":
                        matches_macro_stack.append([len(scope_stack), False])
                elif cur_depth == fn_depth and fn_state in (1, 2):
                    was_bare_fn_type = fn_state == 1
                    scope_stack.append("fn_params")
                    fn_param_stack.append([len(scope_stack), not was_bare_fn_type])
                    if fn_hdr_stack:
                        fn_state, fn_angle, fn_depth = fn_hdr_stack.pop()
                    else:
                        fn_state = fn_angle = fn_depth = 0
                    if was_bare_fn_type and last_item_kw == "fn" and item_kw_depth == cur_depth and item_kw_angle == 0:
                        if item_kw_stack:
                            last_item_kw, item_kw_depth, item_kw_angle = item_kw_stack.pop()
                        else:
                            last_item_kw = None
                            item_kw_depth = item_kw_angle = 0
                elif cur_scope == "enum" and not enum_discrim:
                    scope_stack.append("tuple_variant")
                elif cur_scope in _RUST_ITEM_HOST_SCOPES and cur_depth == ts_depth and ts_state == 2:
                    scope_stack.append("tuple_struct")
                    if ts_hdr_stack:
                        ts_state, ts_angle, ts_depth = ts_hdr_stack.pop()
                    else:
                        ts_state = ts_angle = ts_depth = 0
                else:
                    scope_stack.append("paren")
                    if cur_depth == ts_depth and ts_state != 3:
                        ts_state = 0
                    if cur_depth == fn_depth and fn_state != 3:
                        fn_state = 0
                if cur_depth == gen_depth and gen_state != 3:
                    gen_state = 0
                saw_bang = False
                last_ident_before_bang = None
            elif ch0 == ")":
                saw_bang = False
                last_ident_before_bang = None
                if scope_stack and scope_stack[-1] in (
                    "paren", "macro_paren", "tuple_struct", "tuple_variant", "fn_params"
                ):
                    scope_stack.pop()
                new_depth = len(scope_stack)
                while matches_macro_stack and int(matches_macro_stack[-1][0]) > new_depth:
                    matches_macro_stack.pop()
                while fn_param_stack and int(fn_param_stack[-1][0]) > new_depth:
                    fn_param_stack.pop()
                while last_item_kw is not None and item_kw_depth > new_depth:
                    if item_kw_stack:
                        last_item_kw, item_kw_depth, item_kw_angle = item_kw_stack.pop()
                    else:
                        last_item_kw = None
                        item_kw_depth = item_kw_angle = 0
                while fn_state != 0 and fn_depth > new_depth:
                    if fn_hdr_stack:
                        fn_state, fn_angle, fn_depth = fn_hdr_stack.pop()
                    else:
                        fn_state = fn_angle = fn_depth = 0
                while ts_state != 0 and ts_depth > new_depth:
                    if ts_hdr_stack:
                        ts_state, ts_angle, ts_depth = ts_hdr_stack.pop()
                    else:
                        ts_state = ts_angle = ts_depth = 0
                while gen_state != 0 and gen_depth > new_depth:
                    if gen_hdr_stack:
                        gen_state, gen_angle, gen_depth = gen_hdr_stack.pop()
                    else:
                        gen_state = gen_angle = gen_depth = 0
                while pat_mode is not None and pat_depth > new_depth:
                    if pat_stack:
                        pat_mode, pat_depth = pat_stack.pop()
                    else:
                        pat_mode = None
                        pat_depth = 0
            elif ch0 == "{":
                is_item_body_brace = (
                    not saw_bang
                    and last_item_kw is not None
                    and item_kw_depth == cur_depth
                    and item_kw_angle == 0
                    and not (gen_state == 3 and gen_depth == cur_depth)
                )
                if saw_bang:
                    scope_stack.append("macro_brace")
                    if last_ident_before_bang == "matches":
                        matches_macro_stack.append([len(scope_stack), False])
                elif cur_scope == "enum" and not enum_discrim:
                    scope_stack.append("enum_variant_struct")
                elif is_item_body_brace:
                    scope_stack.append(last_item_kw)
                    if item_kw_stack:
                        last_item_kw, item_kw_depth, item_kw_angle = item_kw_stack.pop()
                    else:
                        last_item_kw = None
                        item_kw_depth = item_kw_angle = 0
                elif i in match_body_braces:
                    scope_stack.append("match")
                    match_arm_stack.append([len(scope_stack), "pat", -1])
                else:
                    in_pat_brace = (
                        last_ident_before_bang != "const"
                        and (
                            cur_scope == "struct_pat"
                            or (pat_mode is not None and cur_depth >= pat_depth)
                            or bool(
                                match_arm_stack
                                and cur_depth >= int(match_arm_stack[-1][0])
                                and match_arm_stack[-1][1] == "pat"
                            )
                            or bool(
                                fn_param_stack
                                and cur_depth >= int(fn_param_stack[-1][0])
                                and bool(fn_param_stack[-1][1])
                            )
                        )
                    )
                    if not in_pat_brace and cur_scope in ("macro_paren", "macro_bracket", "macro_brace"):
                        if delim_map is None:
                            delim_map = _build_rust_delim_map(masked)
                        in_pat_brace = _is_rust_rest_struct_pattern_brace(masked, i, delim_map)
                    scope_stack.append("struct_pat" if in_pat_brace else "block")
                saw_bang = False
                last_ident_before_bang = None
                if not (fn_state == 3 and cur_depth >= fn_depth) and cur_depth == fn_depth:
                    if fn_hdr_stack:
                        fn_state, fn_angle, fn_depth = fn_hdr_stack.pop()
                    else:
                        fn_state = fn_angle = fn_depth = 0
                if not (ts_state == 3 and cur_depth >= ts_depth) and cur_depth == ts_depth:
                    if ts_hdr_stack:
                        ts_state, ts_angle, ts_depth = ts_hdr_stack.pop()
                    else:
                        ts_state = ts_angle = ts_depth = 0
                if not (gen_state == 3 and cur_depth >= gen_depth) and cur_depth == gen_depth:
                    if gen_hdr_stack:
                        gen_state, gen_angle, gen_depth = gen_hdr_stack.pop()
                    else:
                        gen_state = gen_angle = gen_depth = 0
                enum_discrim = False
            elif ch0 == "}":
                saw_bang = False
                last_ident_before_bang = None
                if scope_stack and scope_stack[-1] not in (
                    "paren", "macro_paren", "tuple_struct", "tuple_variant", "fn_params", "bracket", "macro_bracket"
                ):
                    scope_stack.pop()
                new_depth = len(scope_stack)
                while matches_macro_stack and int(matches_macro_stack[-1][0]) > new_depth:
                    matches_macro_stack.pop()
                while match_arm_stack and int(match_arm_stack[-1][0]) > new_depth:
                    match_arm_stack.pop()
                if (
                    match_arm_stack
                    and int(match_arm_stack[-1][0]) == new_depth
                    and match_arm_stack[-1][1] == "rhs"
                    and int(match_arm_stack[-1][2]) == i
                ):
                    after_b = _skip_rust_ws(masked, i + 1)
                    if after_b < n and (
                        masked[after_b] == "?"
                        or (masked[after_b] == "." and (after_b + 1 >= n or masked[after_b + 1] != "."))
                    ):
                        match_arm_stack[-1][2] = -1
                    elif after_b >= n or masked[after_b] != ",":
                        match_arm_stack[-1][1] = "pat"
                        match_arm_stack[-1][2] = -1
                while last_item_kw is not None and item_kw_depth > new_depth:
                    if item_kw_stack:
                        last_item_kw, item_kw_depth, item_kw_angle = item_kw_stack.pop()
                    else:
                        last_item_kw = None
                        item_kw_depth = item_kw_angle = 0
                while fn_state != 0 and fn_depth > new_depth:
                    if fn_hdr_stack:
                        fn_state, fn_angle, fn_depth = fn_hdr_stack.pop()
                    else:
                        fn_state = fn_angle = fn_depth = 0
                while ts_state != 0 and ts_depth > new_depth:
                    if ts_hdr_stack:
                        ts_state, ts_angle, ts_depth = ts_hdr_stack.pop()
                    else:
                        ts_state = ts_angle = ts_depth = 0
                while gen_state != 0 and gen_depth > new_depth:
                    if gen_hdr_stack:
                        gen_state, gen_angle, gen_depth = gen_hdr_stack.pop()
                    else:
                        gen_state = gen_angle = gen_depth = 0
                while pat_mode is not None and pat_depth > new_depth:
                    if pat_stack:
                        pat_mode, pat_depth = pat_stack.pop()
                    else:
                        pat_mode = None
                        pat_depth = 0
                enum_discrim = False
            elif ch0 == ";" and cur_scope != "bracket":
                saw_bang = False
                last_ident_before_bang = None
                while last_item_kw is not None and item_kw_depth >= cur_depth:
                    if item_kw_stack:
                        last_item_kw, item_kw_depth, item_kw_angle = item_kw_stack.pop()
                    else:
                        last_item_kw = None
                        item_kw_depth = item_kw_angle = 0
                while fn_state != 0 and fn_depth >= cur_depth:
                    if fn_hdr_stack:
                        fn_state, fn_angle, fn_depth = fn_hdr_stack.pop()
                    else:
                        fn_state = fn_angle = fn_depth = 0
                while ts_state != 0 and ts_depth >= cur_depth:
                    if ts_hdr_stack:
                        ts_state, ts_angle, ts_depth = ts_hdr_stack.pop()
                    else:
                        ts_state = ts_angle = ts_depth = 0
                while gen_state != 0 and gen_depth >= cur_depth:
                    if gen_hdr_stack:
                        gen_state, gen_angle, gen_depth = gen_hdr_stack.pop()
                    else:
                        gen_state = gen_angle = gen_depth = 0
                while pat_mode is not None and pat_depth >= cur_depth:
                    if pat_stack:
                        pat_mode, pat_depth = pat_stack.pop()
                    else:
                        pat_mode = None
                        pat_depth = 0
                enum_discrim = False
            elif ch0 == "," and (
                cur_scope in (
                    "enum", "struct", "union", "enum_variant_struct", "tuple_struct", "tuple_variant", "fn_params", "match"
                )
                or (matches_macro_stack and cur_depth == int(matches_macro_stack[-1][0]))
            ):
                saw_bang = False
                last_ident_before_bang = None
                if cur_depth == fn_depth and fn_state != 3:
                    fn_state = 0
                if (
                    matches_macro_stack
                    and cur_depth == int(matches_macro_stack[-1][0])
                    and i > expr_angle_end_by_depth.get(cur_depth, -1)
                ):
                    if not bool(matches_macro_stack[-1][1]):
                        matches_macro_stack[-1][1] = True
                        if pat_mode is not None and pat_depth < cur_depth:
                            pat_stack.append((pat_mode, pat_depth))
                        pat_mode = "matches"
                        pat_depth = cur_depth
                    elif pat_mode == "matches" and pat_depth == cur_depth:
                        if pat_stack:
                            pat_mode, pat_depth = pat_stack.pop()
                        else:
                            pat_mode = None
                            pat_depth = 0
                elif cur_scope == "enum":
                    enum_discrim = False
                elif cur_scope == "fn_params" and fn_param_stack and cur_depth == int(fn_param_stack[-1][0]):
                    fn_param_stack[-1][1] = True
                elif (
                    cur_scope == "match"
                    and match_arm_stack
                    and cur_depth == int(match_arm_stack[-1][0])
                    and i > expr_angle_end_by_depth.get(cur_depth, -1)
                ):
                    match_arm_stack[-1][1] = "pat"
                    match_arm_stack[-1][2] = -1
            elif ch0 == ":":
                saw_bang = False
                last_ident_before_bang = None
                if pat_mode == "let" and cur_depth == pat_depth:
                    if pat_stack:
                        pat_mode, pat_depth = pat_stack.pop()
                    else:
                        pat_mode = None
                        pat_depth = 0
                if fn_param_stack and cur_depth == int(fn_param_stack[-1][0]):
                    fn_param_stack[-1][1] = False
                if cur_depth == ts_depth and ts_state != 3:
                    ts_state = 0
                if cur_depth == fn_depth and fn_state != 3:
                    fn_state = 0
                if cur_depth == gen_depth and gen_state != 3:
                    gen_state = 0
            elif ch0 == "=":
                saw_bang = False
                last_ident_before_bang = None
                is_cmp_eq = (
                    (i + 1 < n and masked[i + 1] == "=")
                    or (i > 0 and masked[i - 1] in ("!", "<", ">", "="))
                    or (i >= 2 and masked[i - 1] == "." and masked[i - 2] == ".")
                )
                if not is_cmp_eq:
                    if cur_scope == "enum":
                        enum_discrim = True
                    if pat_mode == "let" and cur_depth == pat_depth:
                        if pat_stack:
                            pat_mode, pat_depth = pat_stack.pop()
                        else:
                            pat_mode = None
                            pat_depth = 0
                if cur_depth == ts_depth and ts_state != 3:
                    ts_state = 0
                if cur_depth == fn_depth and fn_state != 3:
                    fn_state = 0
                if cur_depth == gen_depth and gen_state != 3:
                    gen_state = 0
            else:
                if (
                    ch0 == "|"
                    and not main_at_operand_end
                    and i > expr_angle_end_by_depth.get(cur_depth, -1)
                    and not (pat_mode is not None and cur_depth >= pat_depth)
                    and (
                        (
                            match_arm_stack
                            and cur_depth == int(match_arm_stack[-1][0])
                            and match_arm_stack[-1][1] != "pat"
                        )
                        or (
                            matches_macro_stack
                            and cur_depth == int(matches_macro_stack[-1][0])
                        )
                    )
                ):
                    if delim_map is None:
                        delim_map = _build_rust_delim_map(masked)
                    sig_end, _ = _end_of_rust_closure_signature(masked, i, delim_map)
                    if sig_end > i:
                        expr_angle_end_by_depth[cur_depth] = max(
                            expr_angle_end_by_depth.get(cur_depth, -1), sig_end - 1
                        )
                saw_bang = False
                last_ident_before_bang = None
                if cur_depth == ts_depth and ts_state != 3:
                    ts_state = 0
                if cur_depth == fn_depth and fn_state != 3:
                    fn_state = 0
                if cur_depth == gen_depth and gen_state != 3:
                    gen_state = 0
            main_at_operand_end = ch0 in (")", "]", "}", "?")
            i += 1
            continue

        saw_bang = False
        last_ident_before_bang = None
        main_at_operand_end = False
        j = _skip_rust_ws(masked, i + 1)
        if j < n and masked[j] == "!":
            k = _skip_rust_ws(masked, j + 1)
            if k < n and masked[k] == "[":
                end_in = _find_matching_delim(masked, k, "[", "]")
                i = (end_in + 1) if end_in != -1 else (k + 1)
                while last_item_kw is not None and item_kw_depth >= cur_depth:
                    if item_kw_stack:
                        last_item_kw, item_kw_depth, item_kw_angle = item_kw_stack.pop()
                    else:
                        last_item_kw = None
                        item_kw_depth = item_kw_angle = 0
                while ts_state != 0 and ts_depth >= cur_depth:
                    if ts_hdr_stack:
                        ts_state, ts_angle, ts_depth = ts_hdr_stack.pop()
                    else:
                        ts_state = ts_angle = ts_depth = 0
                continue
            i = j + 1
            continue
        if j >= n or masked[j] != "[":
            i += 1
            continue
        group_start = i
        has_test_attr = False
        scan = i
        while scan < n and masked[scan] == "#":
            j2 = _skip_rust_ws(masked, scan + 1)
            if j2 >= n or masked[j2] != "[":
                break
            end_a = _find_matching_delim(masked, j2, "[", "]")
            if end_a == -1:
                scan = n
                break
            if not has_test_attr and _RUST_TEST_ATTR_RE.fullmatch(masked, scan, end_a + 1):
                has_test_attr = True
            scan = _skip_rust_ws(masked, end_a + 1)
        if not has_test_attr:
            i = max(i + 1, scan)
            continue

        enclosing_kind = cur_scope
        in_generic_params = cur_depth == gen_depth and gen_state == 3 and gen_angle == 1
        expr_element_scope = False
        allow_closures = True
        arm_block_already_ended = False
        is_item_head, item_needs_semi = _classify_rust_item_head(masked, scan, delim_map)
        if in_generic_params:
            is_member_scope = True
            needs_semi = False
        elif enclosing_kind in ("macro_paren", "macro_bracket", "macro_brace"):
            # Inside a declarative macro invocation (`m!(...)` / `m![...]` / `m!{...}`):
            # strip recognized Rust items (`const`, `fn`, `type`, `use`, etc.) with exact item terminators;
            # leave unrecognized custom macro DSL inputs untouched to preserve macro validity.
            if not is_item_head:
                i = max(i + 1, scan)
                continue
            is_member_scope = False
            needs_semi = item_needs_semi
        elif enclosing_kind in (
            "enum", "struct", "union", "enum_variant_struct", "tuple_struct", "tuple_variant", "fn_params"
        ):
            is_member_scope = True
            needs_semi = False
        elif enclosing_kind == "struct_pat":
            is_member_scope = True
            expr_element_scope = True
            allow_closures = False
            needs_semi = False
        elif enclosing_kind == "match" and not is_item_head:
            # Strip a single `#[cfg(test)]` match arm (`Pat (if Guard)? => Body[,]`).
            while scan < n:
                mc = masked[scan]
                if mc == "}":
                    break
                if mc in ("(", "[", "{"):
                    pairs = {"(": ")", "[": "]", "{": "}"}
                    end_m = _find_matching_delim(masked, scan, mc, pairs[mc])
                    scan = (end_m + 1) if end_m != -1 else n
                    continue
                if mc == "-" and scan + 1 < n and masked[scan + 1] == ">":
                    scan += 2
                    continue
                if mc == "=" and scan + 1 < n and masked[scan + 1] == ">":
                    scan += 2
                    break
                scan += 1
            if delim_map is None:
                delim_map = _build_rust_delim_map(masked)
            _, arm_blk_end = _analyze_rust_expr_with_block(masked, scan, delim_map, ctrl_cache)
            is_member_scope = True
            expr_element_scope = True
            needs_semi = False
            if arm_blk_end != -1:
                scan = arm_blk_end
                after_ws = _skip_rust_ws(masked, scan)
                if after_ws < n and masked[after_ws] == ",":
                    scan = after_ws + 1
                    arm_block_already_ended = True
                elif after_ws < n and (
                    masked[after_ws] == "?"
                    or (masked[after_ws] == "." and (after_ws + 1 >= n or masked[after_ws + 1] != "."))
                ):
                    arm_block_already_ended = False
                else:
                    arm_block_already_ended = True
        elif enclosing_kind == "bracket":
            # Array/slice literal element (`&[#[cfg(test)] 7, 2]`): strip only the single outer element.
            is_member_scope = True
            expr_element_scope = True
            needs_semi = False
        elif enclosing_kind == "paren":
            if is_item_head:
                is_member_scope = False
                needs_semi = item_needs_semi
            else:
                is_member_scope = True
                expr_element_scope = True
                needs_semi = False
        elif enclosing_kind in ("block", "fn") and not is_item_head and _is_rust_brace_struct_field(masked, scan):
            is_member_scope = True
            expr_element_scope = True
            needs_semi = False
        else:
            is_member_scope = False
            needs_semi = item_needs_semi

        stop_on_rparen = enclosing_kind in ("tuple_struct", "tuple_variant", "fn_params", "paren", "macro_paren")
        stop_on_rbracket = enclosing_kind in ("bracket", "macro_bracket")
        stop_on_gt = in_generic_params
        angle_depth = 0
        in_discriminant = expr_element_scope
        at_expr_prefix = not (enclosing_kind == "match" and not arm_block_already_ended and scan > group_start and masked[scan - 1] == "}")
        while not arm_block_already_ended and scan < n:
            ch = masked[scan]
            if stop_on_rparen and ch == ")":
                break
            if stop_on_rbracket and (ch == "]" or (expr_element_scope and ch == ";")):
                break
            if ch == "}":
                break
            if ch == "(":
                end_p = _find_matching_delim(masked, scan, "(", ")")
                scan = (end_p + 1) if end_p != -1 else n
                at_expr_prefix = False
                continue
            if ch == "[":
                end_k = _find_matching_delim(masked, scan, "[", "]")
                scan = (end_k + 1) if end_k != -1 else n
                at_expr_prefix = False
                continue
            if ch == "-" and scan + 1 < n and masked[scan + 1] == ">":
                scan += 2
                continue
            if is_member_scope:
                if not in_discriminant:
                    if ch == "=" and angle_depth == 0:
                        if stop_on_gt:
                            scan += 1
                            continue
                        in_discriminant = True
                        at_expr_prefix = True
                        scan += 1
                        continue
                    if ch == "<":
                        angle_depth += 1
                        scan += 1
                        continue
                    if ch == ">":
                        if angle_depth > 0:
                            angle_depth -= 1
                            scan += 1
                            continue
                        if stop_on_gt:
                            break
                    if ch == "{":
                        end_b = _find_matching_delim(masked, scan, "{", "}")
                        scan = (end_b + 1) if end_b != -1 else n
                        if angle_depth > 0 or stop_on_gt:
                            # Const-generic block inside type/generic arguments (`Buffer<{ SIZE + 1 }>`).
                            continue
                        after_ws = _skip_rust_ws(masked, scan)
                        if after_ws < n and masked[after_ws] == "=":
                            in_discriminant = True
                            at_expr_prefix = True
                            scan = after_ws + 1
                            continue
                        if after_ws < n and masked[after_ws] == ",":
                            scan = after_ws + 1
                        break
                    if ch == "," and angle_depth == 0:
                        scan += 1
                        break
                else:
                    if ch in _RUST_PATTERN_WS_SET:
                        scan += 1
                        continue
                    if ch == "{":
                        # Block or struct literal inside discriminant / expression (`Probe = { 3 } + 2,`).
                        end_b = _find_matching_delim(masked, scan, "{", "}")
                        scan = (end_b + 1) if end_b != -1 else n
                        at_expr_prefix = False
                        continue
                    if ch == "<" and at_expr_prefix:
                        q_gt = _find_matching_qualified_path_gt(masked, scan, delim_map)
                        if q_gt != -1:
                            scan = q_gt + 1
                            at_expr_prefix = False
                            continue
                    if ch == "." and scan + 1 < n and masked[scan + 1] == ".":
                        scan += 3 if (scan + 2 < n and masked[scan + 2] == "=") else 2
                        at_expr_prefix = True
                        continue
                    if ch == "|":
                        if not allow_closures:
                            at_expr_prefix = True
                            scan += 1
                            continue
                        if scan + 1 < n and masked[scan + 1] == "|":
                            if at_expr_prefix:
                                after_cl = _skip_rust_closure_head(masked, scan, delim_map)
                                at_expr_prefix = not (after_cl > scan and masked[after_cl - 1] == "}")
                                scan = after_cl
                            else:
                                # Binary logical-OR `a || b`: consume both `|` characters together.
                                at_expr_prefix = True
                                scan += 2
                            continue
                        if at_expr_prefix:
                            after_cl = _skip_rust_closure_head(masked, scan, delim_map)
                            at_expr_prefix = not (after_cl > scan and masked[after_cl - 1] == "}")
                            scan = after_cl
                            continue
                        at_expr_prefix = True
                        scan += 2 if (scan + 1 < n and masked[scan + 1] == "=") else 1
                        continue
                    ew, is_raw_e = _scan_rust_ident(masked, scan)
                    if ew > scan:
                        if is_raw_e:
                            at_expr_prefix = False
                            scan = ew
                            continue
                        w_expr = masked[scan:ew]
                        if w_expr == "as":
                            if delim_map is None:
                                delim_map = _build_rust_delim_map(masked)
                            scan = _consume_rust_as_type(masked, ew, delim_map)
                            at_expr_prefix = False
                            continue
                        if w_expr == "for":
                            lt_f = _skip_rust_ws(masked, ew)
                            if (
                                lt_f < n
                                and masked[lt_f] == "<"
                                and _find_matching_qualified_path_gt(masked, lt_f, delim_map) == -1
                            ):
                                gt_f = _find_matching_turbofish_gt(masked, lt_f, delim_map)
                                if gt_f != -1:
                                    ew = gt_f + 1
                            at_expr_prefix = True
                        elif w_expr in (
                            "move", "async", "static", "return", "break", "box", "mut", "ref",
                            "if", "else", "match", "while", "loop", "unsafe", "const",
                        ):
                            at_expr_prefix = True
                        else:
                            at_expr_prefix = False
                        scan = ew
                        continue
                    if "0" <= ch <= "9":
                        ew = scan + 1
                        while ew < n and _is_rust_id_continue(masked[ew]):
                            ew += 1
                        at_expr_prefix = False
                        scan = ew
                        continue
                    if ch == ":" and scan + 1 < n and masked[scan + 1] == ":":
                        lt_pos = _skip_rust_ws(masked, scan + 2)
                        if lt_pos < n and masked[lt_pos] == "<":
                            gt_pos = _find_matching_turbofish_gt(masked, lt_pos, delim_map)
                            if gt_pos != -1:
                                scan = gt_pos + 1
                                at_expr_prefix = False
                                continue
                        scan += 2
                        at_expr_prefix = False
                        continue
                    if ch == ",":
                        scan += 1
                        break
                    if ch in ("+", "-", "*", "/", "%", "^", "&", "|", "!", "=", "<", ">", ":"):
                        at_expr_prefix = True
                    else:
                        at_expr_prefix = False
                scan += 1
                continue
            if ch == ";":
                scan += 1
                break
            if ch == "{":
                end_b = _find_matching_delim(masked, scan, "{", "}")
                scan = (end_b + 1) if end_b != -1 else n
                if needs_semi:
                    continue
                after_ws = _skip_rust_ws(masked, scan)
                if after_ws < n and masked[after_ws] == ";":
                    scan = after_ws + 1
                break
            scan += 1
        eff_start = (
            _rewind_rust_outer_doc_comments(raw_rs, min_pos, group_start, masked)
            if raw_rs is not None
            else group_start
        )
        end_span = min(scan, n)
        span_scope = "generic_params" if in_generic_params else enclosing_kind
        spans.append((eff_start, end_span, span_scope))
        min_pos = end_span
        if not in_generic_params and cur_scope not in ("fn_params", "struct_pat"):
            while last_item_kw is not None and item_kw_depth >= cur_depth:
                if item_kw_stack:
                    last_item_kw, item_kw_depth, item_kw_angle = item_kw_stack.pop()
                else:
                    last_item_kw = None
                    item_kw_depth = item_kw_angle = 0
            while fn_state != 0 and fn_depth >= cur_depth:
                if fn_hdr_stack:
                    fn_state, fn_angle, fn_depth = fn_hdr_stack.pop()
                else:
                    fn_state = fn_angle = fn_depth = 0
            while ts_state != 0 and ts_depth >= cur_depth:
                if ts_hdr_stack:
                    ts_state, ts_angle, ts_depth = ts_hdr_stack.pop()
                else:
                    ts_state = ts_angle = ts_depth = 0
            while gen_state != 0 and gen_depth >= cur_depth:
                if gen_hdr_stack:
                    gen_state, gen_angle, gen_depth = gen_hdr_stack.pop()
                else:
                    gen_state = gen_angle = gen_depth = 0
        if cur_scope == "enum":
            enum_discrim = False
        elif cur_scope == "fn_params" and fn_param_stack and cur_depth == int(fn_param_stack[-1][0]):
            fn_param_stack[-1][1] = True
        elif cur_scope == "match" and match_arm_stack and cur_depth == int(match_arm_stack[-1][0]):
            match_arm_stack[-1][1] = "pat"
            match_arm_stack[-1][2] = -1
        i = max(i + 1, end_span)
    return spans


def _rust_test_item_spans(masked: str, *, raw_rs: str | None = None) -> list[tuple[int, int]]:
    """Return ``[(start, end), ...]`` of Rust ``#[cfg(test)]`` and ``#[test]`` items including stacked outer attrs."""
    return [(s, e) for s, e, _ in _rust_test_item_spans_with_scopes(masked, raw_rs=raw_rs)]


def _mask_rust_cfg_test_blocks(masked: str) -> str:
    """Replace inline Rust ``#[cfg(test)]`` / ``#[test]`` items with whitespace (preserving newlines)."""
    spans = _rust_test_item_spans(masked)
    if not spans:
        return masked
    out = list(masked)
    for start, end in spans:
        for k in range(start, end):
            if out[k] != "\n":
                out[k] = " "
    return "".join(out)


def _has_dangling_rust_outer_prefix(raw_rs: str, masked: str, prev_end: int, cut_start: int) -> bool:
    """Return True if ``raw_rs[prev_end:cut_start]`` ends with an unconsumed outer attribute or outer doc comment."""
    if cut_start <= prev_end:
        return False
    # Locate the last item/member terminator (`;`, `{`, `}`, `,`) in `masked[prev_end:cut_start]` outside `[...]` / `(...)`.
    last_term = prev_end
    i = prev_end
    while i < cut_start:
        ch = masked[i]
        if ch == "[":
            end_k = _find_matching_delim(masked, i, "[", "]")
            if end_k != -1 and end_k < cut_start:
                i = end_k + 1
                continue
        elif ch == "(":
            end_p = _find_matching_delim(masked, i, "(", ")")
            if end_p != -1 and end_p < cut_start:
                i = end_p + 1
                continue
        elif ch in (";", "{", "}", ","):
            last_term = i + 1
        i += 1
    # Advance past any inner attributes `#![...]` and check for any remaining outer `#[...]` or outer doc comment.
    scan = last_term
    while scan < cut_start:
        if masked[scan] == "#":
            j = _skip_rust_ws(masked, scan + 1)
            if j < cut_start and masked[j] == "!":
                k = _skip_rust_ws(masked, j + 1)
                if k < cut_start and masked[k] == "[":
                    end_in = _find_matching_delim(masked, k, "[", "]")
                    if end_in != -1 and end_in < cut_start:
                        last_term = end_in + 1
                        scan = last_term
                        continue
            elif j < cut_start and masked[j] == "[":
                return True
        scan += 1
    return _rewind_rust_outer_doc_comments(raw_rs, last_term, cut_start, masked) < cut_start


def _strip_rust_test_items(raw_rs: str) -> str:
    """Remove inline ``#[cfg(test)]`` and ``#[test]`` items from raw Rust source with exact syntax safety.

    Uses offset-preserving literal/comment masking so ``'}'``, ``b'}'``, ``r#"}"#``, and
    ``/* } */`` inside tests can never corrupt brace depth or leak subsequent tests, strips
    preceding stacked outer attributes (e.g. ``#[allow(...)]``) and outer doc comments attached to the item,
    and emits ``const _: () = ();`` in module/block item scope when an unconsumed outer attribute or doc comment
    would otherwise be left dangling before ``}`` or EOF.
    """
    masked = _strip_c_style_comments(
        raw_rs,
        allow_backtick_strings=False,
        lang="rust",
        mask_literals=True,
        preserve_offsets=True,
        literal_token="0",
    )
    spans = _rust_test_item_spans_with_scopes(masked, raw_rs=raw_rs)
    if not spans:
        return raw_rs
    out: list[str] = []
    pos = 0
    for start, end, enclosing_kind in spans:
        if start > pos:
            out.append(raw_rs[pos:start])
        if enclosing_kind in (None, "mod", "fn", "block") and _has_dangling_rust_outer_prefix(
            raw_rs, masked, pos, start
        ):
            out.append("const _: () = ();")
        pos = max(pos, end)
    if pos < len(raw_rs):
        out.append(raw_rs[pos:])
    return "".join(out)


def _find_js_body_brace(masked: str, after_paren: int) -> int:
    """Locate the opening ``{`` of a JS/TS function or method body after ``)``, skipping TS return types."""
    n = len(masked)
    i = _skip_ws(masked, after_paren)
    if i >= n:
        return -1
    if masked[i] == "{":
        return i
    if masked[i] == ":":
        i += 1
        while i < n:
            ch = masked[i]
            if ch == ";":
                return -1
            if ch == "(":
                end = _find_matching_delim(masked, i, "(", ")")
                i = (end + 1) if end != -1 else n
                continue
            if ch == "<":
                end = _find_matching_delim(masked, i, "<", ">")
                i = (end + 1) if end != -1 else n
                continue
            if ch == "[":
                end = _find_matching_delim(masked, i, "[", "]")
                i = (end + 1) if end != -1 else n
                continue
            if ch == "{":
                # Distinguish inline TS object return type `: { a: number } { body }` from `{ body }`.
                end = _find_matching_delim(masked, i, "{", "}")
                if end == -1:
                    return -1
                nxt = _skip_ws(masked, end + 1)
                if nxt < n and masked[nxt] in ("{", "|", "&", "[", "="):
                    i = end + 1
                    continue
                return i
            if ch == "=" and i + 1 < n and masked[i + 1] == ">":
                i += 2
                continue
            i += 1
    return -1


def _extract_js_class_methods(class_body: str, class_name: str, out: dict[str, tuple[str, int]]) -> None:
    """Extract public method bodies at depth 0 inside a JS/TS class body."""
    n = len(class_body)
    i = 0
    depth = 0
    header_re = re.compile(
        r"(?:(private|protected|public)\s+)?"
        r"(?:(?:static|readonly|override|declare|abstract|async)\s+)*"
        r"(?:(?:get|set)\s+)?"
        r"([A-Za-z_$#][A-Za-z0-9_$]*)\s*(?:<[^>{;]*>)?\s*\("
    )
    while i < n:
        ch = class_body[i]
        if ch == "{":
            depth += 1
            i += 1
            continue
        if ch == "}":
            depth = max(0, depth - 1)
            i += 1
            continue
        if depth == 0 and (ch.isalpha() or ch in ("_", "$", "#")):
            # Only trigger at token start.
            if i > 0 and (class_body[i - 1].isalnum() or class_body[i - 1] in ("_", "$", ".")):
                i += 1
                continue
            m = header_re.match(class_body, i)
            if m:
                vis, name = m.group(1), m.group(2)
                open_p = m.end() - 1
                close_p = _find_matching_delim(class_body, open_p, "(", ")")
                if close_p != -1:
                    body_open = _find_js_body_brace(class_body, close_p + 1)
                    if body_open != -1:
                        body_close = _find_matching_delim(class_body, body_open, "{", "}")
                        if body_close != -1:
                            is_private = (
                                vis in ("private", "protected")
                                or name.startswith("_")
                                or name.startswith("#")
                            )
                            if not is_private and name not in _JS_NON_METHOD_KEYWORDS:
                                branches = _count_lang_branches(class_body[body_open + 1:body_close], "node")
                                out[f"{class_name}.{name}"] = ("method", branches)
                            i = body_close + 1
                            continue
        i += 1


def _scan_js_expr_arrow_end(masked: str, start: int) -> int:
    """Scan an expression-bodied JS/TS arrow ``=> expr`` to its statement end (`;` or top-level newline)."""
    n = len(masked)
    i = start
    pdepth = 0
    bdepth = 0
    cdepth = 0
    while i < n:
        ch = masked[i]
        if ch == "(":
            pdepth += 1
        elif ch == ")":
            pdepth = max(0, pdepth - 1)
        elif ch == "[":
            bdepth += 1
        elif ch == "]":
            bdepth = max(0, bdepth - 1)
        elif ch == "{":
            cdepth += 1
        elif ch == "}":
            if cdepth == 0:
                return i
            cdepth -= 1
        elif pdepth == 0 and bdepth == 0 and cdepth == 0:
            if ch == ";":
                return i
            if ch == "\n":
                nxt = _skip_ws(masked, i + 1)
                if nxt >= n or masked[nxt] not in ("?", ":", ".", "|", "&", "+", "-", "*", "/"):
                    return i
        i += 1
    return n


def _extract_js_callables(raw_code: str, exported_names: set[str] | None = None) -> dict[str, tuple[str, int]]:
    """Extract public function and class-method branch counts from JS/TS source (ESM & CommonJS)."""
    masked = _strip_c_style_comments(raw_code, allow_backtick_strings=True, lang="node", mask_literals=True)
    exported = set(exported_names or ())
    out: dict[str, tuple[str, int]] = {}
    n = len(masked)
    i = 0
    depth = 0

    cls_re = re.compile(
        r"(export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+([A-Za-z_$][A-Za-z0-9_$]*)\b"
    )
    fn_re = re.compile(
        r"(export\s+(?:default\s+)?)?(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*"
    )
    arrow_re = re.compile(
        r"(export\s+)?(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*(?::[^=;\n]+)?=\s*(?:async\s*)?"
    )
    cjs_re = re.compile(
        r"(?:module\.)?exports\.([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s*)?"
    )

    def _consume_rhs_callable(name: str, rhs_start: int) -> int:
        """Consume a function/arrow expression starting at ``rhs_start``; return next scan index or -1."""
        pos = _skip_ws(masked, rhs_start)
        is_func_expr = masked.startswith("function", pos) and (pos + 8 >= n or not masked[pos + 8].isalnum())
        if is_func_expr:
            pos = _skip_ws(masked, pos + 8)
            # Optional named function expression `function foo(...)`
            nm = re.match(r"([A-Za-z_$][A-Za-z0-9_$]*)", masked[pos:])
            if nm:
                pos = _skip_ws(masked, pos + len(nm.group(1)))
        pos = _skip_angle_generics(masked, pos)
        pos = _skip_ws(masked, pos)
        close_p = -1
        if pos < n and masked[pos] == "(":
            close_p = _find_matching_delim(masked, pos, "(", ")")
        else:
            # Single-identifier unparenthesized arrow: `x => ...`
            im = re.match(r"([A-Za-z_$][A-Za-z0-9_$]*)\s*=>", masked[pos:])
            if im:
                close_p = pos + len(im.group(1)) - 1
        if close_p == -1:
            return -1
        scan = _skip_ws(masked, close_p + 1)
        if is_func_expr:
            body_open = _find_js_body_brace(masked, scan)
            if body_open != -1:
                body_close = _find_matching_delim(masked, body_open, "{", "}")
                if body_close != -1:
                    out[name] = ("function", _count_lang_branches(masked[body_open + 1:body_close], "node"))
                    return body_close + 1
            return -1
        arrow_pos = masked.find("=>", scan)
        semi_pos = masked.find(";", scan)
        if arrow_pos == -1 or (semi_pos != -1 and semi_pos < arrow_pos):
            return -1
        after_arrow = _skip_ws(masked, arrow_pos + 2)
        if after_arrow < n and masked[after_arrow] == "{":
            body_close = _find_matching_delim(masked, after_arrow, "{", "}")
            if body_close != -1:
                out[name] = ("function", _count_lang_branches(masked[after_arrow + 1:body_close], "node"))
                return body_close + 1
            return -1
        expr_end = _scan_js_expr_arrow_end(masked, after_arrow)
        out[name] = ("function", _count_lang_branches(masked[after_arrow:expr_end], "node"))
        return expr_end + (1 if expr_end < n and masked[expr_end] == ";" else 0)

    while i < n:
        ch = masked[i]
        if ch == "{":
            depth += 1
            i += 1
            continue
        if ch == "}":
            depth = max(0, depth - 1)
            i += 1
            continue
        if depth == 0 and ch.isalpha() and (i == 0 or not (masked[i - 1].isalnum() or masked[i - 1] in ("_", "$", "."))):
            mc = cls_re.match(masked, i)
            if mc:
                is_exp, cname = bool(mc.group(1)), mc.group(2)
                brace = masked.find("{", mc.end())
                semi = masked.find(";", mc.end())
                if brace != -1 and (semi == -1 or brace < semi):
                    end = _find_matching_delim(masked, brace, "{", "}")
                    if end != -1:
                        if (is_exp or cname in exported) and not cname.startswith("_"):
                            _extract_js_class_methods(masked[brace + 1:end], cname, out)
                        i = end + 1
                        continue
            mf = fn_re.match(masked, i)
            if mf:
                is_exp, fname = bool(mf.group(1)), mf.group(2)
                pos = _skip_angle_generics(masked, mf.end())
                pos = _skip_ws(masked, pos)
                if pos < n and masked[pos] == "(":
                    close_p = _find_matching_delim(masked, pos, "(", ")")
                    if close_p != -1:
                        body_open = _find_js_body_brace(masked, close_p + 1)
                        if body_open != -1:
                            body_close = _find_matching_delim(masked, body_open, "{", "}")
                            if body_close != -1:
                                if (is_exp or fname in exported) and not fname.startswith("_"):
                                    out[fname] = ("function", _count_lang_branches(masked[body_open + 1:body_close], "node"))
                                i = body_close + 1
                                continue
            ma = arrow_re.match(masked, i)
            if ma:
                is_exp, aname = bool(ma.group(1)), ma.group(2)
                if (is_exp or aname in exported) and not aname.startswith("_"):
                    nxt_i = _consume_rhs_callable(aname, ma.end())
                    if nxt_i != -1:
                        i = nxt_i
                        continue
            mcjs = cjs_re.match(masked, i)
            if mcjs:
                cname_fn = mcjs.group(1)
                if not cname_fn.startswith("_"):
                    nxt_i = _consume_rhs_callable(cname_fn, mcjs.end())
                    if nxt_i != -1:
                        i = nxt_i
                        continue
        i += 1
    return out


def _extract_go_callables(raw_code: str) -> dict[str, tuple[str, int]]:
    """Extract exported Go functions and exported-receiver methods with branch counts."""
    masked = _strip_c_style_comments(raw_code, allow_backtick_strings=True, lang="go", mask_literals=True)
    out: dict[str, tuple[str, int]] = {}
    n = len(masked)
    i = 0
    depth = 0
    while i < n:
        ch = masked[i]
        if ch == "{":
            depth += 1
            i += 1
            continue
        if ch == "}":
            depth = max(0, depth - 1)
            i += 1
            continue
        if (
            depth == 0
            and masked.startswith("func", i)
            and (i == 0 or not (masked[i - 1].isalnum() or masked[i - 1] == "_"))
            and (i + 4 < n and (masked[i + 4].isspace() or masked[i + 4] == "("))
        ):
            pos = _skip_ws(masked, i + 4)
            recv_type = None
            if pos < n and masked[pos] == "(":
                r_end = _find_matching_delim(masked, pos, "(", ")")
                if r_end == -1:
                    i += 4
                    continue
                recv_text = masked[pos + 1:r_end].strip()
                # Extract base receiver type (handles `r *Box[T]`, `*Box`, `Box`).
                rm = re.search(r"\*?\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:\[[^\]]*\])?\s*$", recv_text)
                if rm:
                    recv_type = rm.group(1)
                pos = _skip_ws(masked, r_end + 1)
            nm = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", masked[pos:])
            if nm:
                fname = nm.group(1)
                pos += len(fname)
                pos = _skip_ws(masked, pos)
                if pos < n and masked[pos] == "[":
                    g_end = _find_matching_delim(masked, pos, "[", "]")
                    if g_end == -1:
                        i += 4
                        continue
                    pos = _skip_ws(masked, g_end + 1)
                if pos < n and masked[pos] == "(":
                    p_end = _find_matching_delim(masked, pos, "(", ")")
                    if p_end != -1:
                        # Advance past optional return type(s) to function body `{` (ignoring `{` inside struct/interface return types? Go rarely uses anonymous inline struct returns, but keep paren depth).
                        scan = p_end + 1
                        pdepth = 0
                        body_open = -1
                        while scan < n:
                            sc = masked[scan]
                            if sc == "(":
                                pdepth += 1
                            elif sc == ")":
                                pdepth = max(0, pdepth - 1)
                            elif pdepth == 0 and sc == "{":
                                prev_tok = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*$", masked[p_end + 1:scan])
                                if prev_tok and prev_tok.group(1) in ("struct", "interface"):
                                    end_anon = _find_matching_delim(masked, scan, "{", "}")
                                    scan = (end_anon + 1) if end_anon != -1 else n
                                    continue
                                body_open = scan
                                break
                            elif pdepth == 0 and sc in ("\n", ";") and masked[p_end + 1:scan].strip() == "":
                                break
                            scan += 1
                        if body_open != -1:
                            body_close = _find_matching_delim(masked, body_open, "{", "}")
                            if body_close != -1:
                                if fname[0].isupper():
                                    if recv_type is None:
                                        out[fname] = ("function", _count_lang_branches(masked[body_open + 1:body_close], "go"))
                                    elif recv_type[0].isupper():
                                        out[f"{recv_type}.{fname}"] = (
                                            "method",
                                            _count_lang_branches(masked[body_open + 1:body_close], "go"),
                                        )
                                i = body_close + 1
                                continue
        i += 1
    return out


def _extract_rust_fns_in_block(
    block: str,
    *,
    prefix: str,
    require_pub: bool,
    granularity: str,
    out: dict[str, tuple[str, int]],
) -> None:
    """Extract Rust ``fn`` definitions at depth 0 of ``block`` (module or ``impl`` body)."""
    n = len(block)
    i = 0
    depth = 0
    fn_re = re.compile(
        r"(pub(?:\s*\([^)]*\))?\s+)?"
        r"(?:(?:async|unsafe|const)\s+)*"
        r"(?:extern\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\b"
    )
    while i < n:
        ch = block[i]
        if ch == "{":
            depth += 1
            i += 1
            continue
        if ch == "}":
            depth = max(0, depth - 1)
            i += 1
            continue
        if depth == 0 and ch.isalpha() and (i == 0 or not (block[i - 1].isalnum() or block[i - 1] == "_")):
            m = fn_re.match(block, i)
            if m:
                pub_tok, fname = m.group(1), m.group(2)
                is_true_pub = bool(pub_tok) and "(" not in pub_tok
                pos = _skip_angle_generics(block, m.end())
                pos = _skip_ws(block, pos)
                if pos < n and block[pos] == "(":
                    p_end = _find_matching_delim(block, pos, "(", ")")
                    if p_end != -1:
                        scan = p_end + 1
                        body_open = -1
                        while scan < n:
                            sc = block[scan]
                            if sc == ";":
                                break
                            if sc == "{":
                                body_open = scan
                                break
                            scan += 1
                        if body_open != -1:
                            body_close = _find_matching_delim(block, body_open, "{", "}")
                            if body_close != -1:
                                if (not require_pub or is_true_pub) and not fname.startswith("_"):
                                    key = f"{prefix}::{fname}" if prefix else fname
                                    _add_callable_branches(
                                        out,
                                        key,
                                        granularity,
                                        _count_lang_branches(block[body_open + 1:body_close], "rust"),
                                    )
                                i = body_close + 1
                                continue
        i += 1


def _extract_rust_pub_types_in_block(block: str) -> set[str]:
    """Return names of true ``pub`` (not ``pub(...)``) struct/enum/union/type items at depth 0 of ``block``."""
    pub_types: set[str] = set()
    type_re = re.compile(r"pub\s+(?:struct|enum|union|type)\s+([A-Za-z_][A-Za-z0-9_]*)\b")
    n = len(block)
    i = 0
    depth = 0
    while i < n:
        ch = block[i]
        if ch == "{":
            depth += 1
            i += 1
            continue
        if ch == "}":
            depth = max(0, depth - 1)
            i += 1
            continue
        if depth == 0 and ch == "p" and (i == 0 or not (block[i - 1].isalnum() or block[i - 1] == "_")):
            m = type_re.match(block, i)
            if m:
                pub_types.add(m.group(1))
                i = m.end()
                continue
        i += 1
    return pub_types


def _extract_rust_impl_target(header: str) -> tuple[str | None, bool]:
    """Parse ``impl ...`` header text before ``{`` -> ``(type_name, is_trait_impl)``."""
    head = re.split(r"\bwhere\b", header, maxsplit=1)[0].strip()
    head = re.sub(r"^(?:unsafe\s+)?impl\b", "", head).strip()
    # Strip impl-level generics `<...>` FIRST so HRTBs like `for<'a>` are never misread as trait `for`.
    if head.startswith("<"):
        end = _find_matching_delim(head, 0, "<", ">")
        if end != -1:
            head = head[end + 1:].strip()
    # Search for top-level `for` outside any `<...>` generic arguments.
    is_trait = False
    ang = 0
    for_pos = -1
    idx = 0
    hn = len(head)
    while idx < hn:
        c = head[idx]
        if c == "<":
            ang += 1
        elif c == ">":
            ang = max(0, ang - 1)
        elif ang == 0 and head.startswith("for", idx):
            prev_ok = idx == 0 or not (head[idx - 1].isalnum() or head[idx - 1] == "_")
            next_ok = idx + 3 >= hn or not (head[idx + 3].isalnum() or head[idx + 3] == "_")
            if prev_ok and next_ok:
                for_pos = idx
                break
        idx += 1
    if for_pos != -1:
        is_trait = True
        head = head[for_pos + 3:].strip()
    lt = head.find("<")
    if lt != -1:
        head = head[:lt].strip()
    tm = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*$", head)
    return (tm.group(1) if tm else None), is_trait


def _extract_rust_callables(
    raw_code: str,
    *,
    known_pub_types: set[str] | None = None,
) -> dict[str, tuple[str, int]]:
    """Extract public Rust free functions and public-type ``impl`` methods (skipping inline ``#[cfg(test)]``)."""
    masked = _strip_c_style_comments(raw_code, allow_backtick_strings=False, lang="rust", mask_literals=True)
    masked = _mask_rust_cfg_test_blocks(masked)
    out: dict[str, tuple[str, int]] = {}
    extra_pub = set(known_pub_types or ())

    def _scan_mod(block: str, mod_prefix: str, inherited_pub: set[str]) -> None:
        local_pub = inherited_pub | _extract_rust_pub_types_in_block(block)
        _extract_rust_fns_in_block(block, prefix=mod_prefix, require_pub=True, granularity="function", out=out)
        n = len(block)
        i = 0
        depth = 0
        impl_re = re.compile(r"(?:unsafe\s+)?impl\b")
        pub_mod_re = re.compile(r"pub\s+mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")
        while i < n:
            ch = block[i]
            if ch == "{":
                depth += 1
                i += 1
                continue
            if ch == "}":
                depth = max(0, depth - 1)
                i += 1
                continue
            if depth == 0 and ch.isalpha() and (i == 0 or not (block[i - 1].isalnum() or block[i - 1] == "_")):
                mm = pub_mod_re.match(block, i)
                if mm:
                    open_b = mm.end() - 1
                    close_b = _find_matching_delim(block, open_b, "{", "}")
                    if close_b != -1:
                        sub_pref = f"{mod_prefix}::{mm.group(1)}" if mod_prefix else mm.group(1)
                        _scan_mod(block[open_b + 1:close_b], sub_pref, local_pub)
                        i = close_b + 1
                        continue
                mi = impl_re.match(block, i)
                if mi:
                    scan = mi.end()
                    body_open = -1
                    while scan < n:
                        sc = block[scan]
                        if sc == ";":
                            break
                        if sc == "{":
                            body_open = scan
                            break
                        scan += 1
                    if body_open != -1:
                        body_close = _find_matching_delim(block, body_open, "{", "}")
                        if body_close != -1:
                            tname, is_trait = _extract_rust_impl_target(block[i:body_open])
                            if tname and not tname.startswith("_") and tname in local_pub:
                                full_pref = f"{mod_prefix}::{tname}" if mod_prefix else tname
                                _extract_rust_fns_in_block(
                                    block[body_open + 1:body_close],
                                    prefix=full_pref,
                                    require_pub=(not is_trait),
                                    granularity="method",
                                    out=out,
                                )
                            i = body_close + 1
                            continue
            i += 1

    _scan_mod(masked, "", extra_pub)
    return out


def _find_cpp_body_brace(masked: str, after_paren: int) -> int:
    """Locate opening ``{`` of a C++ function/method body after ``)``, skipping qualifiers/initializers."""
    n = len(masked)
    i = _skip_ws(masked, after_paren)
    in_init_list = False
    while i < n:
        ch = masked[i]
        if ch == ";":
            return -1
        if ch == ":":
            in_init_list = True
            i += 1
            continue
        if ch == "(":
            end = _find_matching_delim(masked, i, "(", ")")
            i = (end + 1) if end != -1 else n
            continue
        if ch == "{":
            if in_init_list:
                # Could be brace-init `member{val}` before `,` or `{`; check if followed by `,` or another `{`.
                end = _find_matching_delim(masked, i, "{", "}")
                if end == -1:
                    return -1
                nxt = _skip_ws(masked, end + 1)
                if nxt < n and masked[nxt] in (",", "{"):
                    i = end + 1
                    continue
                return i
            return i
        i += 1
    return -1


def _add_callable_branches(out: dict[str, tuple[str, int]], key: str, granularity: str, branches: int) -> None:
    prev = out.get(key)
    if prev is None:
        out[key] = (granularity, branches)
    else:
        out[key] = (prev[0], prev[1] + branches)


def _extract_cpp_class_methods(
    class_body: str,
    class_name: str,
    default_public: bool,
    out: dict[str, tuple[str, int]],
) -> None:
    """Extract public inline methods at depth 0 of a C++ class/struct body."""
    n = len(class_body)
    i = 0
    depth = 0
    is_public = default_public
    acc_re = re.compile(r"(public|protected|private)\s*:")
    meth_re = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(")
    while i < n:
        ch = class_body[i]
        if ch == "{":
            depth += 1
            i += 1
            continue
        if ch == "}":
            depth = max(0, depth - 1)
            i += 1
            continue
        if depth == 0 and ch.isalpha() and (i == 0 or not (class_body[i - 1].isalnum() or class_body[i - 1] == "_")):
            ma = acc_re.match(class_body, i)
            if ma:
                is_public = ma.group(1) == "public"
                i = ma.end()
                continue
            mm = meth_re.match(class_body, i)
            if mm:
                mname = mm.group(1)
                if mname not in _CPP_NON_FUNC_KEYWORDS:
                    close_p = _find_matching_delim(class_body, mm.end() - 1, "(", ")")
                    if close_p != -1:
                        body_open = _find_cpp_body_brace(class_body, close_p + 1)
                        if body_open != -1:
                            body_close = _find_matching_delim(class_body, body_open, "{", "}")
                            if body_close != -1:
                                if is_public and not mname.startswith("_"):
                                    _add_callable_branches(
                                        out,
                                        f"{class_name}::{mname}",
                                        "method",
                                        _count_lang_branches(class_body[body_open + 1:body_close], "cpp"),
                                    )
                                i = body_close + 1
                                continue
        i += 1


def _extract_cpp_callables(raw_code: str) -> dict[str, tuple[str, int]]:
    """Extract public C++ class/struct inline methods, out-of-line ``Class::method``, and free functions."""
    masked = _strip_c_style_comments(raw_code, allow_backtick_strings=False, lang="cpp", mask_literals=True)
    # Blank out preprocessor directives (`#define`, `#if defined(...)`, multi-line `\` macros) preserving newlines.
    masked = re.sub(
        r"(?m)^[ \t]*#(?:[^\n\\]|\\(?:\r?\n|.))*",
        lambda m: re.sub(r"[^\n]", " ", m.group(0)),
        masked,
    )
    out: dict[str, tuple[str, int]] = {}

    tmpl_re = re.compile(r"template\s*<")
    ns_re = re.compile(r"namespace(?:\s+([A-Za-z_][A-Za-z0-9_:]*))?\s*\{")
    # Match genuine `class/struct [ATTRS] Name [final] {:` ONLY (never elaborated return types `struct Point fn(` or `<class T>`).
    cls_re = re.compile(
        r"(class|struct)\s+(?:alignas\s*\([^)]*\)\s*)*(?:[A-Za-z_][A-Za-z0-9_]*\s+){0,2}?([A-Za-z_][A-Za-z0-9_]*)(?:\s+final)?\s*(?=\{|:)"
    )
    qual_fn_re = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:<[^>{;]*>)?\s*::\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(")
    free_fn_re = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(")

    def _qual(ns_prefix: str, sym: str) -> str:
        return f"{ns_prefix}::{sym}" if ns_prefix else sym

    def _scan_scope(block: str, ns_prefix: str) -> None:
        n = len(block)
        i = 0
        depth = 0
        while i < n:
            ch = block[i]
            if ch == "{":
                depth += 1
                i += 1
                continue
            if ch == "}":
                depth = max(0, depth - 1)
                i += 1
                continue
            if depth == 0 and ch.isalpha() and (i == 0 or not (block[i - 1].isalnum() or block[i - 1] == "_")):
                mt = tmpl_re.match(block, i)
                if mt:
                    end_a = _find_matching_delim(block, mt.end() - 1, "<", ">")
                    if end_a != -1:
                        i = end_a + 1
                        continue
                mn = ns_re.match(block, i)
                if mn:
                    open_b = mn.end() - 1
                    close_b = _find_matching_delim(block, open_b, "{", "}")
                    if close_b != -1:
                        # Skip anonymous `namespace { ... }` (internal linkage, not public API).
                        if mn.group(1):
                            sub_ns = f"{ns_prefix}::{mn.group(1)}" if ns_prefix else mn.group(1)
                            _scan_scope(block[open_b + 1:close_b], sub_ns)
                        i = close_b + 1
                        continue
                mc = cls_re.match(block, i)
                if mc:
                    kind_kw, cname = mc.group(1), mc.group(2)
                    scan = mc.end()
                    brace = -1
                    while scan < n:
                        sc = block[scan]
                        if sc == ";":
                            break
                        if sc == "{":
                            brace = scan
                            break
                        scan += 1
                    if brace != -1:
                        close_b = _find_matching_delim(block, brace, "{", "}")
                        if close_b != -1:
                            if cname and not cname.startswith("_"):
                                _extract_cpp_class_methods(
                                    block[brace + 1:close_b],
                                    _qual(ns_prefix, cname),
                                    default_public=(kind_kw == "struct"),
                                    out=out,
                                )
                            i = close_b + 1
                            continue
                mq = qual_fn_re.match(block, i)
                if mq:
                    cname, mname = mq.group(1), mq.group(2)
                    if cname != "std" and mname not in _CPP_NON_FUNC_KEYWORDS and not cname.startswith("_") and not mname.startswith("_"):
                        close_p = _find_matching_delim(block, mq.end() - 1, "(", ")")
                        if close_p != -1:
                            body_open = _find_cpp_body_brace(block, close_p + 1)
                            if body_open != -1:
                                body_close = _find_matching_delim(block, body_open, "{", "}")
                                if body_close != -1:
                                    _add_callable_branches(
                                        out,
                                        _qual(ns_prefix, f"{cname}::{mname}"),
                                        "method",
                                        _count_lang_branches(block[body_open + 1:body_close], "cpp"),
                                    )
                                    i = body_close + 1
                                    continue
                mf = free_fn_re.match(block, i)
                if mf:
                    fname = mf.group(1)
                    if fname not in _CPP_NON_FUNC_KEYWORDS and not fname.startswith("_"):
                        # Ensure it is a public definition (not member call `.`/`->`/`::`, not internal-linkage `static`,
                        # and preceded by a return-type token so standalone macro invocations are excluded).
                        raw_prev = block[:i]
                        prev = raw_prev.rstrip()
                        stmt_prefix = raw_prev.rsplit(";", 1)[-1].rsplit("}", 1)[-1]
                        is_static_internal = bool(re.search(r"\bstatic\b", stmt_prefix))
                        has_ret_type = bool(
                            re.search(
                                r"(?:[A-Za-z_][A-Za-z0-9_]*[\s*&:<>]+|(?:decltype|__attribute__|alignas)\s*\([^)]*\)\s*[\s*&]*)\Z",
                                stmt_prefix,
                            )
                        )
                        if not prev.endswith((".", "->", "::")) and not is_static_internal and has_ret_type:
                            close_p = _find_matching_delim(block, mf.end() - 1, "(", ")")
                            if close_p != -1:
                                body_open = _find_cpp_body_brace(block, close_p + 1)
                                if body_open != -1:
                                    body_close = _find_matching_delim(block, body_open, "{", "}")
                                    if body_close != -1:
                                        _add_callable_branches(
                                            out,
                                            _qual(ns_prefix, fname),
                                            "function",
                                            _count_lang_branches(block[body_open + 1:body_close], "cpp"),
                                        )
                                        i = body_close + 1
                                        continue
            i += 1

    _scan_scope(masked, "")
    return out


def _append_callable_branch_reductions(
    diff: dict,
    orig_callables: dict[str, tuple[str, int]],
    cand_callables: dict[str, tuple[str, int]],
    *,
    capability: str,
    module: str,
    relpath: str,
    sep: str,
) -> int:
    """Append method/function-level branch reductions (including deleted public methods); return count."""
    added = 0
    for sym, (granularity, ob) in sorted(orig_callables.items()):
        cand_entry = cand_callables.get(sym)
        if cand_entry is None:
            # Deleted public method on a retained class/type/struct (not tracked by top-level missing_public_symbols).
            if granularity == "method" and ob >= 1:
                qual = f"{module}{sep}{sym}" if module else sym
                diff["branch_reductions"].append({
                    "capability": capability,
                    "module": module or relpath,
                    "relpath": relpath,
                    "symbol": sym,
                    "qualified": qual,
                    "granularity": granularity,
                    "original_branches": ob,
                    "candidate_branches": 0,
                    "candidate_missing": True,
                })
                added += 1
            continue
        _, cb = cand_entry
        if ob >= 3 and (ob - cb) >= 2 and cb <= int(ob * 0.6):
            qual = f"{module}{sep}{sym}" if module else sym
            diff["branch_reductions"].append({
                "capability": capability,
                "module": module or relpath,
                "relpath": relpath,
                "symbol": sym,
                "qualified": qual,
                "granularity": granularity,
                "original_branches": ob,
                "candidate_branches": cb,
            })
            added += 1
        elif ob > cb and "semantic_drifts" in diff:
            qual = f"{module}{sep}{sym}" if module else sym
            diff["semantic_drifts"].append({
                "capability": capability,
                "module": module or relpath,
                "relpath": relpath,
                "symbol": sym,
                "qualified": qual,
                "granularity": granularity,
                "original_branches": ob,
                "candidate_branches": cb,
                "signals": ["guard_dropped_small"],
                "drift_score": 2 + max(0, ob - cb),
            })
    return added


_TRIVIAL_NUM_LITS = frozenset({
    "0", "1", "2", "3", "4", "8", "10", "16", "32", "64", "100", "128", "255", "256", "512", "1024", "4096",
    "0.0", "1.0", "0.5", "2.0", "0x0", "0x1", "0xff", "0xFF",
})
_TRIVIAL_STR_LITS = frozenset({
    "", " ", "\n", "\t", ",", ".", ":", ";", "/", "-", "_", "utf-8", "utf8", "ascii", "true", "false", "null", "none",
})
_STRUCT_OP_RE = re.compile(
    r"(?:===|!==|==|!=|<=|>=|<<|>>|&&|\|\||[+\-*/%&|^<>!])|\b(?:min|max|clamp|abs|floor|ceil|round|isnan|isinf|AT_DISPATCH[A-Z0-9_]*)\b"
)
_NUM_LIT_RE = re.compile(r"\b(?:0[xX][0-9a-fA-F]+|\d+\.\d+(?:[eE][+-]?\d+)?|\d{2,}(?:[eE][+-]?\d+)?)\b")
_STR_LIT_RE = re.compile(r'"([^"\\\n]{4,64})"')
_NODE_STR_LIT_RE = re.compile(r'"([^"\\\n]{4,64})"|\'([^\'\\\n]{4,64})\'|`([^`$\\\n]{4,64})`')


def _extract_nontrivial_str_lits(clean_code: str, lang: str) -> set[str]:
    if lang == "node":
        raw_hits = [g1 or g2 or g3 for g1, g2, g3 in _NODE_STR_LIT_RE.findall(clean_code)]
    else:
        raw_hits = _STR_LIT_RE.findall(clean_code)
    return {
        s for s in raw_hits
        if s
        and s.lower() not in _TRIVIAL_STR_LITS
        and not s.startswith(("#include", "std::", "node:", "./", "../"))
    }


def _append_file_semantic_drifts_and_hardcoding(
    diff: dict,
    orig_raw: str,
    cand_raw: str,
    *,
    lang: str,
    capability: str,
    module: str,
    relpath: str,
    sep: str,
    rep_symbol: str = "",
) -> None:
    """Populate ``semantic_drifts`` and ``suspected_hardcoding`` for non-Python source pairs."""
    allow_bt = lang in ("node", "go")
    orig_clean = _strip_c_style_comments(orig_raw, allow_backtick_strings=allow_bt, lang=lang, mask_literals=False)
    cand_clean = _strip_c_style_comments(cand_raw, allow_backtick_strings=allow_bt, lang=lang, mask_literals=False)
    if lang == "rust":
        orig_clean = _mask_rust_cfg_test_blocks(orig_clean)
        cand_clean = _mask_rust_cfg_test_blocks(cand_clean)

    sym = rep_symbol or module or relpath
    qual = f"{module}{sep}{sym}" if (module and rep_symbol and module != rep_symbol) else (sym or relpath)

    orig_nums = {m for m in _NUM_LIT_RE.findall(orig_clean) if m not in _TRIVIAL_NUM_LITS}
    cand_nums = {m for m in _NUM_LIT_RE.findall(cand_clean) if m not in _TRIVIAL_NUM_LITS}
    orig_strs = _extract_nontrivial_str_lits(orig_clean, lang)
    cand_strs = _extract_nontrivial_str_lits(cand_clean, lang)
    new_lits = sorted((cand_nums - orig_nums) | (cand_strs - orig_strs))
    if len(new_lits) >= 2:
        diff["suspected_hardcoding"].append({
            "capability": capability,
            "module": module or relpath,
            "relpath": relpath,
            "symbol": sym,
            "qualified": qual,
            "new_literal_count": len(new_lits),
        })

    already_file_drift = {
        item.get("relpath")
        for item in (diff.get("semantic_drifts") or ())
        if item.get("granularity") == "file"
    }
    if relpath in already_file_drift:
        return
    orig_masked = _strip_c_style_comments(orig_raw, allow_backtick_strings=allow_bt, lang=lang, mask_literals=True)
    cand_masked = _strip_c_style_comments(cand_raw, allow_backtick_strings=allow_bt, lang=lang, mask_literals=True)
    if lang == "rust":
        orig_masked = _mask_rust_cfg_test_blocks(orig_masked)
        cand_masked = _mask_rust_cfg_test_blocks(cand_masked)
    from collections import Counter
    oc = Counter(_STRUCT_OP_RE.findall(orig_masked))
    cc = Counter(_STRUCT_OP_RE.findall(cand_masked))
    delta = sum(abs(oc[k] - cc[k]) for k in (set(oc) | set(cc)))
    if delta >= 3:
        signals: list[str] = ["operator_or_call_delta"]
        if any(k.startswith("AT_DISPATCH") and oc[k] != cc[k] for k in (set(oc) | set(cc))):
            signals.append("cuda_dispatch_macro_changed")
        diff["semantic_drifts"].append({
            "capability": capability,
            "module": module or relpath,
            "relpath": relpath,
            "symbol": sym,
            "qualified": qual,
            "granularity": "file",
            "signals": signals,
            "drift_score": min(8, 2 + delta // 3),
        })


def _resolve_authorized_executable(plan: dict | None, names: tuple[str, ...]) -> tuple[str | None, dict]:
    """Find an authorized executable matching ``names`` in ``plan["manifest"]["checks"]``.

    Checks ``argv[0]`` directly first, then checks sibling binaries of an explicit ``argv[0]`` path
    (e.g. ``node`` next to ``npm``/``vitest``, ``gcc`` next to ``g++``) and explicit ``chk["env"]["PATH"]``
    entries declared in the sealed manifest. Never searches ungrounded host ``os.environ["PATH"]``,
    so empty/unauthorized manifests always fail closed.
    """
    manifest = plan.get("manifest") if isinstance(plan, dict) else None
    checks = manifest.get("checks") if isinstance(manifest, dict) else None
    if not isinstance(checks, list):
        return None, {}
    name_list = [nm.lower() for nm in names]
    name_set = set(name_list)
    for chk in checks:
        if not isinstance(chk, dict):
            continue
        argv = chk.get("argv") or []
        if not argv or not isinstance(argv[0], str):
            continue
        exe = argv[0]
        base = Path(exe).name.lower()
        chk_env = dict(chk.get("env") or {})
        if base in name_set:
            return exe, chk_env
        if base == "env":
            for tok in argv[1:]:
                if isinstance(tok, str) and "=" not in tok:
                    if Path(tok).name.lower() in name_set:
                        return tok, chk_env
                    break
    # Second pass: check explicit sibling dir of authorized argv[0] or authorized chk["env"]["PATH"]
    for chk in checks:
        if not isinstance(chk, dict):
            continue
        argv = chk.get("argv") or []
        if not argv or not isinstance(argv[0], str):
            continue
        chk_env = dict(chk.get("env") or {})
        search_dirs: list[Path] = []
        exe_p = Path(argv[0])
        if exe_p.is_absolute() and exe_p.parent.is_dir():
            search_dirs.append(exe_p.parent)
        for pdir in str(chk_env.get("PATH") or "").split(os.pathsep):
            if pdir and Path(pdir).is_dir():
                search_dirs.append(Path(pdir))
        for nm in name_list:
            for sdir in search_dirs:
                cand = sdir / nm
                if cand.is_file() and os.access(cand, os.X_OK):
                    return str(cand), chk_env
    return None, {}


def _run_in_diff_sandbox(
    copy_root: Path,
    argv: list[str],
    *,
    name: str,
    env: dict[str, str] | None,
    timeout: int,
    policy: dict | None,
    deadline: float | None,
    dependency_dirs: Any,
    manifest: Any,
) -> dict:
    """Execute ``argv`` inside ``differential_testing._run_in_sandbox`` (``check_sandbox`` / ``bwrap``)."""
    eff_timeout = max(5, min(int(timeout), 180))
    check = {
        "name": name,
        "argv": list(argv),
        "env": dict(env or {}),
        "timeout": eff_timeout,
        "compare": "exit",
    }
    effective_deadline = float(deadline) if deadline is not None else (time.time() + float(eff_timeout) + 60.0)
    prepared_check = differential_testing._prepare_check(
        check,
        policy or {},
        effective_deadline,
        dependency_dirs=dependency_dirs,
        manifest=manifest,
    )
    return differential_testing._run_in_sandbox(copy_root, prepared_check, manifest=manifest)


# ---------------------------------------------------------------------------
# Base Adapter Contract
# ---------------------------------------------------------------------------

class DifferentialLanguageAdapter:
    """Pluggable language backend for Differential Testing."""

    language: str = "python"
    test_file_suffix: str = ".py"

    def scan_surface_diff(self, original_root: Path, candidate_root: Path, plan: dict) -> dict:
        raise NotImplementedError

    def veto_and_salvage(
        self,
        test_code: str,
        excluded_prefixes: set[str],
        excluded_symbols: dict[str, set[str]] | None = None,
        *,
        twin_oracle_mode: str = "auto",
        allow_sealed: bool | None = None,
        allow_fuzz: bool | None = None,
    ) -> tuple[str | None, list[str], list[str]]:
        raise NotImplementedError

    def run_counterexample(
        self,
        tree_root: Path,
        test_code: str,
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
        ref_mode: str | None = None,
        ref_snapshot_out: Path | None = None,
        ref_snapshot_in: Path | None = None,
    ) -> dict:
        raise NotImplementedError

    def run_batch(
        self,
        tree_root: Path,
        entries: list[tuple[str, str]],
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
    ) -> tuple[bool, dict[str, dict]]:
        """Optional single-invocation batched suite runner. Empty dict triggers per-file fallback."""
        return False, {}

    def sanitize_error_type(self, raw_error: object) -> str:
        if not isinstance(raw_error, str):
            return ""
        cand = raw_error.strip().split(":", 1)[0].strip()
        if _VALID_IDENT_RE.fullmatch(cand):
            return cand[:64]
        return ""

    def extract_imported_targets(self, test_code: str) -> set[str]:
        return set()

    def is_oracle_import_error(self, error_types: set[str]) -> bool:
        return bool(error_types & {"CompileError", "BuildFailure", "SyntaxError", "ERR_MODULE_NOT_FOUND", "MODULE_NOT_FOUND"})

    def excluded_reexported_symbols(self, original_root: Path, plan: dict) -> dict[str, set[str]]:
        return {}

    def target_runtime_hint(self, plan: dict, policy: dict) -> str | None:
        return None


# ---------------------------------------------------------------------------
# 1. Python Adapter (delegates to differential_testing.py)
# ---------------------------------------------------------------------------

class PythonDifferentialAdapter(DifferentialLanguageAdapter):
    language = languages.PYTHON
    test_file_suffix = ".py"

    def scan_surface_diff(self, original_root: Path, candidate_root: Path, plan: dict) -> dict:
        from . import differential_testing as dc
        return dc.scan_candidate_surface_diff(original_root, candidate_root, plan)

    def veto_and_salvage(
        self,
        test_code: str,
        excluded_prefixes: set[str],
        excluded_symbols: dict[str, set[str]] | None = None,
        *,
        twin_oracle_mode: str = "auto",
        allow_sealed: bool | None = None,
        allow_fuzz: bool | None = None,
    ) -> tuple[str | None, list[str], list[str]]:
        from . import differential_testing as dc
        return dc.salvage_counterexample_code(
            test_code,
            excluded_prefixes,
            excluded_symbols,
            twin_oracle_mode=twin_oracle_mode,
            allow_sealed=allow_sealed,
            allow_fuzz=allow_fuzz,
        )

    def run_counterexample(
        self,
        tree_root: Path,
        test_code: str,
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
        ref_mode: str | None = None,
        ref_snapshot_out: Path | None = None,
        ref_snapshot_in: Path | None = None,
    ) -> dict:
        from . import differential_testing as dc
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        template = dc._resolve_pytest_template(plan, policy)
        if template is None:
            return {"no_template": True, "exit_code": -1, "timed_out": False, "total": 0, "passed": 0, "failed": 0, "error_types": []}
        return dc._run_pytest_on_tree(
            tree_root,
            test_code,
            template,
            scratch_dir,
            prepared=prepared,
            manifest=manifest,
            plan=plan,
            dependency_dirs=dependency_dirs,
            policy=policy,
            deadline=deadline,
        )

    def run_batch(
        self,
        tree_root: Path,
        entries: list[tuple[str, str]],
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
    ) -> tuple[bool, dict[str, dict]]:
        from . import differential_testing as dc
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        template = dc._resolve_pytest_template(plan, policy)
        if template is None:
            return False, {}
        return dc._run_pytest_batch_on_tree(
            tree_root,
            entries,
            template,
            scratch_dir,
            prepared=prepared,
            manifest=manifest,
            dependency_dirs=dependency_dirs,
            policy=policy,
            deadline=deadline,
        )

    def sanitize_error_type(self, raw_error: object) -> str:
        from . import differential_testing as dc
        return dc._sanitize_error_type(raw_error)

    def extract_imported_targets(self, test_code: str) -> set[str]:
        from . import differential_testing as dc
        return dc._extract_imported_targets(test_code)

    def is_oracle_import_error(self, error_types: set[str]) -> bool:
        return bool(error_types & {"ModuleNotFoundError", "ImportError", "SyntaxError"})

    def excluded_reexported_symbols(self, original_root: Path, plan: dict) -> dict[str, set[str]]:
        from . import differential_testing as dc
        return dc._excluded_reexported_symbols(original_root, plan)

    def target_runtime_hint(self, plan: dict, policy: dict) -> str | None:
        from . import differential_testing as dc
        return dc._resolve_target_python(plan, policy)


# ---------------------------------------------------------------------------
# 2. Node / JS & TypeScript Adapter (sandboxed via check_sandbox / bwrap)
# ---------------------------------------------------------------------------

_JS_EXTENSIONS = (".js", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
_JS_SKIP_DIRS = frozenset({"node_modules", ".git", "dist", "build", "coverage", "test", "tests", "__tests__"})
_JS_EXPORT_FUNC_RE = re.compile(
    r"^\s*export\s+(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\(([^)]*)\)",
    re.M,
)
_JS_EXPORT_CLASS_RE = re.compile(r"^\s*export\s+(?:default\s+)?class\s+([A-Za-z_$][A-Za-z0-9_$]*)\b", re.M)
_JS_EXPORT_CONST_RE = re.compile(
    r"^\s*export\s+(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s*)?(?:\(([^)]*)\)\s*=>|function\s*\(([^)]*)\))?",
    re.M,
)
_JS_EXPORT_LIST_RE = re.compile(
    r"^\s*export(?!\s+type\b)\s*\{([^}]+)\}(?:\s*from\s*['\"]([^'\"]+)['\"])?",
    re.M,
)
_JS_CJS_EXPORT_RE = re.compile(
    r"^\s*(?:module\.)?exports\.([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s*)?(?:function(?:\s+[A-Za-z_$][A-Za-z0-9_$]*)?\s*\(([^)]*)\)|\(([^)]*)\)\s*=>)?",
    re.M,
)
_JS_FORBIDDEN_IMPORTS = frozenset({
    "child_process", "node:child_process", "vm", "node:vm", "worker_threads", "node:worker_threads",
    "inspector", "node:inspector", "http", "https", "net", "tls", "dgram", "dns",
    "node:http", "node:https", "node:net", "node:tls", "node:dgram", "node:dns",
})


def _is_public_js_file(rel: str, root: Path | None = None) -> bool:
    p = PurePosixPath(rel)
    low = p.name.lower()
    if low.endswith((".d.ts", ".d.mts", ".d.cts")) or ".test." in low or ".spec." in low:
        return False
    if not low.endswith(_JS_EXTENSIONS):
        return False
    if any(part in _JS_SKIP_DIRS or part.startswith(".") or part.startswith("_") for part in p.parts[:-1]):
        return False
    if p.name.startswith("_"):
        return False
    if root is not None:
        from .repository import MODULE_SUFFIXES, module_file
        if p.suffix.lower() in MODULE_SUFFIXES and (root / rel).is_file() and not module_file(root, rel):
            return False
    return True


def _count_js_params(param_str: str | None) -> int | None:
    if param_str is None:
        return None
    cleaned = param_str.strip()
    if not cleaned:
        return 0
    if "..." in cleaned:
        return 999
    return len([seg for seg in cleaned.split(",") if seg.strip()])


def _resolve_ts_sibling(base_dir: Path, spec: str) -> Path | None:
    if not (spec.startswith("./") or spec.startswith("../")):
        return None
    direct = (base_dir / spec).resolve()
    if direct.is_file():
        return direct
    m = re.match(r"^(.*)\.(?:m?js|cjs)\Z", spec)
    if m:
        for ext in (".ts", ".mts", ".cts"):
            cand = (base_dir / (m.group(1) + ext)).resolve()
            if cand.is_file():
                return cand
    for sfx in (".ts", ".mts", "/index.ts", "/index.mts"):
        cand = (base_dir / (spec + sfx)).resolve()
        if cand.is_file():
            return cand
    return None


def _collect_ts_pure_types(
    path: Path,
    _visited: set[Path] | None = None,
) -> tuple[set[str], set[str]]:
    """Return ``(exported_or_declared_pure_types, local_scope_pure_types)`` for a TS/JS module."""
    resolved = path.resolve()
    visited = set() if _visited is None else _visited
    if resolved in visited or not resolved.is_file():
        return set(), set()
    visited.add(resolved)
    try:
        src = _strip_c_style_comments(resolved.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return set(), set()
    type_decls = {
        m.group(1)
        for m in re.finditer(r"^\s*(?:export\s+)?(?:type|interface)\s+([A-Za-z_$][A-Za-z0-9_$]*)\b", src, re.M)
    }
    val_decls = {
        m.group(1)
        for m in re.finditer(
            r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|class|const|let|var|enum)\s+([A-Za-z_$][A-Za-z0-9_$]*)\b",
            src,
            re.M,
        )
    }
    local_types = set(type_decls)
    for m in re.finditer(r"^\s*export\s+type\s*\{([^}]+)\}", src, re.M):
        for part in m.group(1).split(","):
            seg = part.strip()
            if seg:
                type_decls.add(re.split(r"\s+as\s+", seg)[-1].strip())
    for m in re.finditer(r"^\s*import\s+type\s*\{([^}]+)\}", src, re.M):
        for part in m.group(1).split(","):
            seg = part.strip()
            if seg:
                local_types.add(re.split(r"\s+as\s+", seg)[-1].strip())
    for m in re.finditer(
        r"^\s*import\s+(?!type\b)(?:[A-Za-z_$][A-Za-z0-9_$]*\s*,\s*)?\{([^}]+)\}\s*from\s*['\"]([^'\"]+)['\"]",
        src,
        re.M,
    ):
        dep = _resolve_ts_sibling(resolved.parent, m.group(2).strip())
        dep_pure = _collect_ts_pure_types(dep, visited)[0] if dep is not None else set()
        for part in m.group(1).split(","):
            seg = part.strip()
            if not seg:
                continue
            if re.match(r"^type\s+", seg):
                rest = re.sub(r"^type\s+", "", seg).strip()
                local_types.add(re.split(r"\s+as\s+", rest)[-1].strip())
                continue
            pieces = [p.strip() for p in re.split(r"\s+as\s+", seg)]
            if pieces[0] in dep_pure:
                local_types.add(pieces[-1])
    for m in _JS_EXPORT_LIST_RE.finditer(src):
        from_spec = (m.group(2) or "").strip()
        dep = _resolve_ts_sibling(resolved.parent, from_spec) if from_spec else None
        ref_pure = (_collect_ts_pure_types(dep, visited)[0] if dep is not None else set()) if from_spec else local_types
        for part in m.group(1).split(","):
            seg = part.strip()
            if not seg:
                continue
            if re.match(r"^type\s+", seg):
                rest = re.sub(r"^type\s+", "", seg).strip()
                type_decls.add(re.split(r"\s+as\s+", rest)[-1].strip())
                continue
            pieces = [p.strip() for p in re.split(r"\s+as\s+", seg)]
            if pieces[0] in ref_pure:
                type_decls.add(pieces[-1])
    for m in re.finditer(r"^\s*export\s*\*\s*from\s*['\"]([^'\"]+)['\"]", src, re.M):
        dep = _resolve_ts_sibling(resolved.parent, m.group(1).strip())
        if dep is not None:
            type_decls |= _collect_ts_pure_types(dep, visited)[0]
    return (type_decls - val_decls), ((local_types | type_decls) - val_decls)


def _parse_js_surface(path: Path) -> dict[str, dict]:
    try:
        src = _strip_c_style_comments(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return {}
    is_ts = path.suffix.lower() in (".ts", ".mts", ".cts", ".tsx")
    _, local_pure_types = _collect_ts_pure_types(path) if is_ts else (set(), set())
    exports: dict[str, dict] = {}
    for m in _JS_EXPORT_FUNC_RE.finditer(src):
        name, params = m.group(1), m.group(2)
        if not name.startswith("_"):
            exports[name] = {"kind": "function", "max_params": _count_js_params(params)}
    for m in _JS_EXPORT_CLASS_RE.finditer(src):
        name = m.group(1)
        if not name.startswith("_"):
            exports[name] = {"kind": "class", "max_params": None}
    for m in _JS_EXPORT_CONST_RE.finditer(src):
        name = m.group(1)
        params = m.group(2) if m.group(2) is not None else m.group(3)
        if not name.startswith("_") and name not in exports:
            exports[name] = {
                "kind": "function" if params is not None else "value",
                "max_params": _count_js_params(params) if params is not None else None,
            }
    for m in _JS_EXPORT_LIST_RE.finditer(src):
        from_spec = (m.group(2) or "").strip()
        dep_pure: set[str] = set()
        if is_ts and from_spec:
            dep = _resolve_ts_sibling(path.parent, from_spec)
            if dep is not None:
                dep_pure = _collect_ts_pure_types(dep)[0]
        for part in m.group(1).split(","):
            seg = part.strip()
            if not seg or re.match(r"^type\s+", seg):
                continue
            pieces = [p.strip() for p in re.split(r"\s+as\s+", seg)]
            orig_name, exported_name = pieces[0], pieces[-1]
            if is_ts and (orig_name in (dep_pure if from_spec else local_pure_types)):
                continue
            if exported_name and _VALID_IDENT_RE.fullmatch(exported_name) and not exported_name.startswith("_"):
                exports.setdefault(exported_name, {"kind": "export", "max_params": None})
    for m in _JS_CJS_EXPORT_RE.finditer(src):
        name = m.group(1)
        params = m.group(2) if m.group(2) is not None else m.group(3)
        if not name.startswith("_") and name not in exports:
            exports[name] = {
                "kind": "function" if params is not None else "value",
                "max_params": _count_js_params(params) if params is not None else None,
            }
    return exports


_NODE_TS_FLAGS_CACHE: dict[tuple[str, str], tuple[str, ...]] = {}
_NODE_TS_CACHE_LOCK = threading.Lock()

_NODE_TS_LOADER_SOURCE = ref_oracle_multilang.NODE_TS_LOADER_SOURCE

_NODE_BATCH_REPORTER_SOURCE = """export default async function * reporter(source) {
  for await (const ev of source) {
    if (ev.type === 'test:pass' || ev.type === 'test:fail') {
      if ((ev.data.nesting || 0) === 0) {
        const d = ev.data || {};
        const errObj = d.details && d.details.error;
        const errTxt = errObj ? String(errObj.cause || errObj) : '';
        const skipped = Boolean(d.skip !== undefined && d.skip !== false) || Boolean(d.todo !== undefined && d.todo !== false);
        yield '__RO_BATCH__:' + JSON.stringify({
          type: ev.type,
          file: d.file || '',
          name: d.name || '',
          skipped,
          err: errTxt.slice(0, 512),
        }) + '\\n';
      }
    }
  }
}
"""


def _probe_node_ts_flags(
    copy_root: Path,
    node_bin: str,
    *,
    base_env: dict,
    policy: dict | None,
    deadline: float | None,
    dependency_dirs: Any,
    manifest: Any,
) -> list[str]:
    """Probe Node TypeScript flags strictly inside ``_run_in_diff_sandbox`` (never bare host subprocess)."""
    cache_key = (node_bin, str((base_env or {}).get("PATH") or ""))
    with _NODE_TS_CACHE_LOCK:
        cached = _NODE_TS_FLAGS_CACHE.get(cache_key)
    if cached is not None:
        return list(cached)
    chosen: tuple[str, ...] = ()
    # Prefer strip-types + transform-types (supports TS enum/namespace on Node 22.7+).
    r_transform = _run_in_diff_sandbox(
        copy_root,
        [node_bin, "--experimental-strip-types", "--experimental-transform-types", "-e", "enum E { A = 1 } const x: number = E.A;"],
        name="diff-node-ts-transform-probe",
        env=base_env,
        timeout=10,
        policy=policy,
        deadline=deadline,
        dependency_dirs=dependency_dirs,
        manifest=manifest,
    )
    if r_transform.get("exit_code") == 0 and not r_transform.get("timed_out"):
        chosen = ("--experimental-strip-types", "--experimental-transform-types")
    else:
        r_strip = _run_in_diff_sandbox(
            copy_root,
            [node_bin, "--experimental-strip-types", "-e", "const x: number = 1;"],
            name="diff-node-ts-strip-probe",
            env=base_env,
            timeout=10,
            policy=policy,
            deadline=deadline,
            dependency_dirs=dependency_dirs,
            manifest=manifest,
        )
        if r_strip.get("exit_code") == 0 and not r_strip.get("timed_out"):
            chosen = ("--experimental-strip-types",)
    with _NODE_TS_CACHE_LOCK:
        _NODE_TS_FLAGS_CACHE[cache_key] = chosen
    return list(chosen)


def _prepare_node_ts_exec_flags(
    copy_root: Path,
    stage_dir_rel: str,
    node_bin: str,
    *,
    base_env: dict,
    policy: dict | None,
    deadline: float | None,
    dependency_dirs: Any,
    manifest: Any,
) -> list[str]:
    flags = _probe_node_ts_flags(
        copy_root,
        node_bin,
        base_env=base_env,
        policy=policy,
        deadline=deadline,
        dependency_dirs=dependency_dirs,
        manifest=manifest,
    )
    if flags:
        loader_rel = f"{stage_dir_rel}/_ro_ts_loader.mjs"
        (copy_root / loader_rel).write_text(_NODE_TS_LOADER_SOURCE, encoding="utf-8")
        return [*flags, "--import", f"./{loader_rel}"]
    if (copy_root / "node_modules" / "tsx").is_dir():
        return ["--import", "tsx"]
    return []


def _extract_node_tap_stack_sections(out: str) -> str:
    """Extract only structured ``stack:`` unwinder frames inside TAP YAML failure blocks (``---`` .. ``...``),
    excluding ``error:`` application message text (including multi-line ``at ...`` message lines),
    ``# ...`` console output, and raw ``stderr``."""
    chunks: list[str] = []
    in_yaml = False
    active_key: str | None = None
    key_indent = 0
    block_stack_lines: list[str] = []
    spoofed_frames: set[str] = set()

    def _flush_yaml_block() -> None:
        for s_ln in block_stack_lines:
            norm = s_ln[3:].strip() if s_ln.startswith("at ") else s_ln
            if norm and norm not in spoofed_frames:
                chunks.append(f"    at {norm}")
        block_stack_lines.clear()
        spoofed_frames.clear()

    for line in (out or "").splitlines():
        stripped = line.strip()
        if stripped == "---":
            if in_yaml:
                _flush_yaml_block()
            in_yaml = True
            active_key = None
            continue
        if in_yaml and stripped == "...":
            _flush_yaml_block()
            in_yaml = False
            active_key = None
            continue
        if not in_yaml:
            continue
        indent = len(line) - len(line.lstrip(" "))
        if active_key is not None:
            if stripped and indent <= key_indent:
                active_key = None
            else:
                if stripped:
                    if active_key == "stack":
                        block_stack_lines.append(stripped)
                    elif active_key == "error" and stripped.startswith("at "):
                        spoofed_frames.add(stripped[3:].strip())
                continue
        if stripped.startswith("stack:"):
            rest = stripped[len("stack:") :].strip()
            if rest in ("", "|", "|-", "|+", ">", ">-", ">+"):
                active_key = "stack"
                key_indent = indent
            else:
                unquoted = rest.strip("'\"")
                if unquoted:
                    block_stack_lines.append(unquoted)
        elif stripped.startswith("error:"):
            rest = stripped[len("error:") :].strip()
            if rest in ("", "|", "|-", "|+", ">", ">-", ">+"):
                active_key = "error"
                key_indent = indent
            else:
                unquoted = rest.strip("'\"")
                if unquoted.startswith("at "):
                    spoofed_frames.add(unquoted[3:].strip())
    if in_yaml:
        _flush_yaml_block()
    return "\n".join(chunks)


class NodeTSDifferentialAdapter(DifferentialLanguageAdapter):
    language = languages.NODE
    test_file_suffix = ".test.mjs"

    def scan_surface_diff(self, original_root: Path, candidate_root: Path, plan: dict) -> dict:
        orig_root, cand_root = Path(original_root), Path(candidate_root)
        diff = _empty_surface_diff()
        f2cap = _file_to_capability(plan)
        default_cap = _default_capability(plan)
        removed_set = _plan_removed_files(plan)
        from . import public_entrypoints
        ep_info = public_entrypoints.resolve_public_entrypoints(orig_root, plan, "node")
        if ep_info.get("strict_boundary"):
            kept_files = sorted(f for f in (ep_info.get("allowed_entrypoints") or ()) if f not in removed_set)
        else:
            _, node_inv = public_entrypoints._collect_node_inventory(orig_root, plan)
            plan_kept = _plan_kept_files(plan)
            if plan_kept:
                kept_files = [
                    f for f in plan_kept
                    if f not in removed_set and _is_public_js_file(f, orig_root) and (not node_inv or f in node_inv)
                ]
            else:
                kept_files = sorted(f for f in node_inv if f not in removed_set and _is_public_js_file(f, orig_root))
            if not kept_files:
                kept_files = [
                    rel
                    for rel in _walk_repo_files(orig_root, _JS_SKIP_DIRS | _COMMON_WALK_SKIP_DIRS, exts=_JS_EXTENSIONS)
                    if rel not in removed_set and _is_public_js_file(rel, orig_root)
                ]
        for rel in kept_files:
            orig_p = orig_root / rel
            if not orig_p.is_file():
                continue
            cap_id = f2cap.get(rel, default_cap)
            mod_name = rel
            cand_p = cand_root / rel
            orig_exports = _parse_js_surface(orig_p)
            if not cand_p.is_file():
                if orig_exports:
                    diff["missing_public_modules"].append({
                        "module": mod_name,
                        "relpath": rel,
                        "capability": cap_id,
                    })
                continue
            cand_exports = _parse_js_surface(cand_p)
            for sym, ometa in sorted(orig_exports.items()):
                qual = f"{mod_name}:{sym}"
                if sym not in cand_exports:
                    diff["missing_public_symbols"].append({
                        "module": mod_name,
                        "relpath": rel,
                        "symbol": sym,
                        "qualified": qual,
                        "capability": cap_id,
                        "kind": ometa["kind"],
                    })
                else:
                    omax = ometa.get("max_params")
                    cmax = cand_exports[sym].get("max_params")
                    if omax is not None and cmax is not None and cmax < omax and omax < 999:
                        diff["narrowed_signatures"].append({
                            "module": mod_name,
                            "relpath": rel,
                            "symbol": sym,
                            "qualified": qual,
                            "capability": cap_id,
                            "orig_max_params": omax,
                            "cand_max_params": cmax,
                        })
            orig_src = orig_p.read_text(encoding="utf-8", errors="replace")
            cand_src = cand_p.read_text(encoding="utf-8", errors="replace")
            orig_callables = _extract_js_callables(orig_src, exported_names=set(orig_exports))
            cand_callables = _extract_js_callables(cand_src, exported_names=set(cand_exports))
            added_js = _append_callable_branch_reductions(
                diff,
                orig_callables,
                cand_callables,
                capability=cap_id,
                module=mod_name,
                relpath=rel,
                sep=":",
            )
            if added_js == 0:
                ob = _count_lang_branches(
                    _strip_c_style_comments(orig_src, allow_backtick_strings=True, lang="node", mask_literals=True),
                    "node",
                )
                cb = _count_lang_branches(
                    _strip_c_style_comments(cand_src, allow_backtick_strings=True, lang="node", mask_literals=True),
                    "node",
                )
                if ob >= 4 and (ob - cb) >= 2 and cb <= int(ob * 0.6):
                    diff["branch_reductions"].append({
                        "module": mod_name,
                        "relpath": rel,
                        "symbol": mod_name,
                        "qualified": mod_name,
                        "granularity": "file",
                        "capability": cap_id,
                        "original_branches": ob,
                        "candidate_branches": cb,
                    })
            _append_file_semantic_drifts_and_hardcoding(
                diff,
                orig_src,
                cand_src,
                lang="node",
                capability=cap_id,
                module=mod_name,
                relpath=rel,
                sep=":",
                rep_symbol=min(orig_exports, default=mod_name),
            )
        diff["counts"] = {k: len(diff[k]) for k in diff["counts"]}
        return diff

    def veto_and_salvage(
        self,
        test_code: str,
        excluded_prefixes: set[str],
        excluded_symbols: dict[str, set[str]] | None = None,
        *,
        twin_oracle_mode: str = "auto",
        allow_sealed: bool | None = None,
        allow_fuzz: bool | None = None,
    ) -> tuple[str | None, list[str], list[str]]:
        if not isinstance(test_code, str) or not test_code.strip():
            return None, [], ["empty_test_code"]
        eff_allow_sealed = (twin_oracle_mode != "on") if allow_sealed is None else bool(allow_sealed)
        stripped = _strip_c_style_comments(test_code, lang="node")
        masked = _strip_c_style_comments(test_code, lang="node", mask_literals=True)
        reasons: list[str] = []
        uses_ref = ref_oracle_multilang.uses_ref_oracle("node", stripped)
        has_ref_assert = ref_oracle_multilang.has_ref_oracle_assertion("node", stripped)

        def add(r: str):
            if r not in reasons:
                reasons.append(r)

        if allow_fuzz is False and ref_oracle_multilang.uses_ref_oracle_fuzz("node", stripped):
            add("fuzz_tool_disabled")

        if not eff_allow_sealed and re.search(
            r"\b(?:roMakeSealed|roOracleInst|roSealedSteps|roAfterHook|RoRng|roMakeRng|roCandStackSuffix|_NANOLIZE_TWIN_FROZEN_SNAPSHOT)\b",
            masked,
        ):
            add("reserved_oracle_identifier")

        if uses_ref and twin_oracle_mode == "off":
            add("forbidden_import:ref_oracle")

        for m in re.finditer(r"""(?:from\s+|import\s*\(\s*|require\s*\(\s*)['"`]([^'"`]+)['"`]""", stripped, re.S):
            mod = m.group(1).strip()
            if mod in _JS_FORBIDDEN_IMPORTS:
                add(f"forbidden_import:{mod}")
            if any(mod == ex or mod.startswith(ex + "/") or f"/{ex}/" in mod or mod.endswith("/" + ex) for ex in (excluded_prefixes or ())):
                add(f"excluded_capability_import:{mod}")
            if ("/_" in mod or mod.startswith("_")) and not mod.endswith("ref_oracle.mjs"):
                add(f"private_module_import:{mod}")

        if re.search(r"\b(?:eval|Function)\s*\(", masked):
            add("forbidden_call:eval")
        if re.search(r"\b(?:readFileSync|readFile|createReadStream|readdirSync|readdir)\s*\(", masked):
            if not re.search(r"\b(?:mkdtempSync|mkdtemp|tmpdir)\s*\(", masked) or re.search(
                r"(?:\.js|\.mjs|\.cjs|\.ts|\.tsx|__filename|__dirname|import\.meta\.url|\.\.)",
                stripped,
            ):
                add("source_file_read")
        if re.search(r"\bFunction\.prototype\.toString\b|\.constructor\.toString\s*\(|\b__proto__\b", masked):
            add("forbidden_reflection")
        else:
            safe_js_locals = {
                m.group(1)
                for m in re.finditer(
                    r"\b(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:await\s+)?(?:new\b|[A-Za-z0-9_$.]+\s*\(|\[|\{|['\"`0-9])",
                    stripped,
                )
            }
            for m_ts in re.finditer(r"(?<![A-Za-z0-9_$.])([A-Za-z_$][A-Za-z0-9_$]*)\s*\.toString\s*\(\s*\)", masked):
                if m_ts.group(1) not in safe_js_locals:
                    add("forbidden_reflection")
                    break
        if re.search(r"\._[A-Za-z][A-Za-z0-9_]*\b", masked):
            add("private_attribute_access")
        if re.search(r"assert\.(?:throws|rejects)\s*\([^,]+,\s*/", stripped):
            add("fragile_exception_message_match")
        has_plain_assert = bool(re.search(r"\b(?:assert\.[A-Za-z]+|roAssert\.[A-Za-z]+|expect\s*\()", masked))
        has_sealed = bool(eff_allow_sealed and re.search(r"\broMakeSealed\s*\(", masked))
        if not has_plain_assert and not has_ref_assert and not has_sealed:
            add("missing_assertion")
        elif twin_oracle_mode == "on" and not has_ref_assert and not has_sealed:
            add("reference_oracle_required")

        if reasons:
            return None, [], reasons
        return test_code, [], []

    def sanitize_error_type(self, raw_error: object) -> str:
        if not isinstance(raw_error, str):
            return ""
        head = raw_error.strip().split(":", 1)[0].strip()
        if head in NODE_ALLOWED_ERRORS:
            return head
        if "ERR_ASSERTION" in raw_error or "AssertionError" in raw_error:
            return "AssertionError"
        if "ERR_MODULE_NOT_FOUND" in raw_error or "Cannot find module" in raw_error:
            return "ERR_MODULE_NOT_FOUND"
        return "TestFailure" if head else ""

    def _parse_node_tap(self, stdout: str, stderr: str) -> tuple[int, int, int, int, list[str], list[str], list[str]]:
        passed_names: list[str] = []
        failed_names: list[str] = []
        skipped = 0
        error_types: list[str] = []
        diag_lines: list[str] = []
        in_yaml = False
        for line in stdout.splitlines():
            s = line.strip()
            if s == "---":
                in_yaml = True
                continue
            if s == "...":
                in_yaml = False
                continue
            if in_yaml:
                diag_lines.append(line)
                continue
            m_ok = re.match(r"^\s*ok\s+\d+\s+-\s+(.+)$", line)
            m_fail = re.match(r"^\s*not ok\s+\d+\s+-\s+(.+)$", line)
            if m_ok:
                title = m_ok.group(1).strip()
                if re.search(r"#\s*(?:SKIP|TODO)\b", title, flags=re.I):
                    skipped += 1
                else:
                    passed_names.append(title)
            elif m_fail:
                failed_names.append(m_fail.group(1).strip())
        # Extract error types strictly from YAML diagnostic blocks & stderr (never from test titles).
        diag_blob = "\n".join(diag_lines) + "\n" + stderr
        for token in sorted(NODE_ALLOWED_ERRORS):
            if re.search(rf"\b{re.escape(token)}\b", diag_blob):
                if token not in error_types:
                    error_types.append(token)
        if not error_types and failed_names:
            error_types.append("TestFailure")
        total = len(passed_names) + len(failed_names) + skipped
        return total, len(passed_names), len(failed_names), skipped, sorted(passed_names), sorted(failed_names), error_types

    def target_runtime_hint(self, plan: dict, policy: dict) -> str | None:
        exe, _ = _resolve_authorized_executable(plan, ("node",))
        return exe

    def run_counterexample(
        self,
        tree_root: Path,
        test_code: str,
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
        ref_mode: str | None = None,
        ref_snapshot_out: Path | None = None,
        ref_snapshot_in: Path | None = None,
    ) -> dict:
        node_bin, base_env = _resolve_authorized_executable(plan, ("node",))
        if not node_bin:
            return {"no_template": True, "exit_code": -1, "timed_out": False, "total": 0, "passed": 0, "failed": 0, "skipped": 0, "error_types": []}
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        tmp_base, copy_root = differential_testing._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            rel_test = ".nanolize_diff_probe/probe.test.mjs"
            test_path = copy_root / rel_test
            test_path.parent.mkdir(parents=True, exist_ok=True)
            from . import public_entrypoints
            staged_code = public_entrypoints.stage_node_probe_code(test_code)
            test_path.write_text(staged_code, encoding="utf-8")
            run_env = dict(base_env)
            in_snap_rel = ".nanolize_diff_probe/ref_snapshot.json"
            if ref_mode in ("record", "verify", "passthrough"):
                fuzz_cfg = (differential_testing.diff_test_config(policy).get("differential_fuzzing") or differential_testing.DEFAULT_DIFFERENTIAL_FUZZING)
                f_seeds = int(fuzz_cfg.get("max_seeds", differential_testing.DEFAULT_FUZZ_MAX_SEEDS))
                f_budget = float(fuzz_cfg.get("time_budget_seconds", differential_testing.DEFAULT_FUZZ_TIME_BUDGET_SECONDS))
                ref_oracle_multilang.write_live_oracle_files(
                    "node", copy_root, probe_dir=test_path.parent, fuzz_max_seeds=f_seeds, fuzz_budget_seconds=f_budget
                )
                if ref_mode in ("record", "verify"):
                    run_env["NANOLIZE_REF_MODE"] = ref_mode
                    run_env["NANOLIZE_REF_SNAPSHOT"] = in_snap_rel
                    run_env["NANOLIZE_REF_FUZZ_MAX_SEEDS"] = str(f_seeds)
                    run_env["NANOLIZE_REF_FUZZ_BUDGET_SECONDS"] = str(f_budget)
                if ref_mode == "verify" and ref_snapshot_in is not None and Path(ref_snapshot_in).is_file():
                    shutil.copy2(ref_snapshot_in, copy_root / in_snap_rel)
            node_flags = _prepare_node_ts_exec_flags(
                copy_root,
                ".nanolize_diff_probe",
                node_bin,
                base_env=base_env,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            cond_flags = list((public_entrypoints.resolve_node_runner_conditions(plan) or {}).get("forward_flags") or ())
            res = _run_in_diff_sandbox(
                copy_root,
                [node_bin, *cond_flags, *node_flags, "--test", "--test-reporter=tap", rel_test],
                name="diff-node-probe",
                env=run_env,
                timeout=60,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if ref_mode == "record" and ref_snapshot_out is not None and (copy_root / in_snap_rel).is_file():
                Path(ref_snapshot_out).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy_root / in_snap_rel, ref_snapshot_out)
            timed_out = bool(res.get("timed_out"))
            rc = res.get("exit_code")
            out, err = str(res.get("stdout") or ""), str(res.get("stderr") or "")
            total, passed, failed, skipped, pnames, fnames, etypes = self._parse_node_tap(out, err)
            if timed_out:
                etypes = ["Timeout"]
            raw_diag = out + "\n" + err
            fseeds = ref_oracle_multilang.extract_failing_fuzz_seeds(raw_diag)
            tap_stack_only = _extract_node_tap_stack_sections(out) if failed > 0 else ""
            cand_locs = (
                differential_testing.extract_candidate_locations_from_output(
                    tree_root, copy_root, tap_stack_only, plan=plan, language=self.language
                )
                if (failed > 0 and tap_stack_only)
                else []
            )
            mhints = (
                differential_testing.extract_mismatch_hints_from_output(raw_diag)
                if (failed > 0 or rc not in (0, None))
                else []
            )
            ro_step_idx: int | None = None
            cand_raised_type = ""
            cand_out_hint = ""
            orig_out_hint = ""
            if failed > 0 or rc not in (0, None):
                if any(m in etypes for m in ref_oracle_multilang.STANDARD_MISMATCH_ERRORS):
                    m_rs = re.search(r"\[ro_step=(\d+)\]", raw_diag)
                    if m_rs:
                        ro_step_idx = int(m_rs.group(1))
                if "ExceptionMismatchError" in etypes:
                    m_ct = re.search(
                        r"\[ro_step=(\d+)\]\s+(?:outcome mismatch:\s*original=(?:returned|threw)\s+vs\s+candidate=threw|exception (?:family )?mismatch.*?)\s*\(cand_tag=([A-Za-z_$][A-Za-z0-9_$]{0,63})\)",
                        raw_diag,
                    )
                    if m_ct:
                        if ro_step_idx is None:
                            ro_step_idx = int(m_ct.group(1))
                        cand_raised_type = m_ct.group(2)
                if not cand_raised_type:
                    for y_ln in out.splitlines():
                        ys = y_ln.strip()
                        m_eh = re.match(r"^(?:error:\s*['\"]?)?([A-Za-z_$][A-Za-z0-9_$]{0,63})(?::|$)", ys)
                        if m_eh:
                            et_nm = m_eh.group(1)
                            if (
                                et_nm not in ref_oracle_multilang.STANDARD_MISMATCH_ERRORS
                                and et_nm not in ("Error", "AssertionError", "ERR_TEST_FAILURE", "stack", "error", "code", "name", "failureType", "location")
                                and (et_nm.endswith("Error") or et_nm.endswith("Exception"))
                            ):
                                cand_raised_type = et_nm
                                break
                m_om = re.search(r"outcome mismatch:\s*original=(returned|threw)\s+vs\s+candidate=(returned|threw)", raw_diag)
                if m_om:
                    if m_om.group(1) == "threw" and m_om.group(2) == "returned":
                        orig_out_hint = "threw error"
                        cand_out_hint = "returned without throwing"
                    elif m_om.group(2) == "threw":
                        cand_out_hint = "threw error"
            return {
                "exit_code": rc,
                "timed_out": timed_out,
                "total": total,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "passed_names": pnames,
                "failed_names": fnames,
                "error_types": etypes,
                **({"failing_fuzz_seeds": fseeds} if fseeds else {}),
                **({"candidate_locations": cand_locs} if cand_locs else {}),
                **({"mismatch_hints": mhints} if mhints else {}),
                **({"failing_ro_step": ro_step_idx} if ro_step_idx is not None else {}),
                **({"candidate_raised_type": cand_raised_type} if cand_raised_type else {}),
                **({"original_outcome_hint": orig_out_hint} if orig_out_hint else {}),
                **({"candidate_outcome_hint": cand_out_hint} if cand_out_hint else {}),
            }
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)

    def run_batch(
        self,
        tree_root: Path,
        entries: list[tuple[str, str]],
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
    ) -> tuple[bool, dict[str, dict]]:
        node_bin, base_env = _resolve_authorized_executable(plan, ("node",))
        if not node_bin or not entries:
            return False, {}
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        tmp_base, copy_root = differential_testing._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            batch_rel = ".nanolize_diff_ratchet"
            batch_dir = copy_root / batch_rel
            batch_dir.mkdir(parents=True, exist_ok=True)
            file_to_id: dict[str, str] = {}
            rel_files: list[str] = []
            for idx, (eid, code) in enumerate(entries):
                fname = f"diff_{_safe_ident(eid)}_{idx:03d}.test.mjs"
                file_to_id[fname] = eid
                rel_f = f"{batch_rel}/{fname}"
                rel_files.append(rel_f)
                (copy_root / rel_f).write_text(code, encoding="utf-8")
            rep_rel = f"{batch_rel}/_ro_batch_reporter.mjs"
            (copy_root / rep_rel).write_text(_NODE_BATCH_REPORTER_SOURCE, encoding="utf-8")
            node_flags = _prepare_node_ts_exec_flags(
                copy_root,
                batch_rel,
                node_bin,
                base_env=base_env,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            from . import public_entrypoints
            cond_flags = list((public_entrypoints.resolve_node_runner_conditions(plan) or {}).get("forward_flags") or ())
            res = _run_in_diff_sandbox(
                copy_root,
                [node_bin, *cond_flags, *node_flags, "--test", f"--test-reporter=./{rep_rel}", *rel_files],
                name="diff-node-ratchet-batch",
                env=base_env,
                timeout=min(max(60, 20 * len(entries)), 180),
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if res.get("timed_out"):
                return True, {}
            rc = res.get("exit_code")
            out = str(res.get("stdout") or "")
            mapped: dict[str, dict] = {
                eid: {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "error_types": []}
                for _, eid in file_to_id.items()
            }
            matched_events = 0
            for line in out.splitlines():
                if not line.startswith("__RO_BATCH__:"):
                    continue
                try:
                    ev = json.loads(line[len("__RO_BATCH__:"):])
                except ValueError:
                    continue
                fbase = Path(str(ev.get("file") or "")).name
                if not fbase:
                    fbase = Path(str(ev.get("name") or "")).name
                eid = file_to_id.get(fbase)
                if eid is None:
                    continue
                matched_events += 1
                b = mapped[eid]
                b["total"] += 1
                if ev.get("type") == "test:pass":
                    if ev.get("skipped"):
                        b["skipped"] += 1
                    else:
                        b["passed"] += 1
                else:
                    b["failed"] += 1
                    err_str = str(ev.get("err") or "")
                    found_et: list[str] = []
                    for tok in sorted(NODE_ALLOWED_ERRORS):
                        if re.search(rf"\b{re.escape(tok)}\b", err_str) and tok not in found_et:
                            found_et.append(tok)
                    b["error_types"] = found_et or ["TestFailure"]
            if matched_events == 0 or (rc != 0 and not any(b["failed"] > 0 for b in mapped.values())):
                return False, {}
            return False, mapped
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)

    def extract_imported_targets(self, test_code: str) -> set[str]:
        import posixpath as _pp
        from . import es_modules, public_entrypoints
        targets: set[str] = set()
        staged = public_entrypoints.stage_node_probe_code(test_code or "")
        rec = es_modules.read(staged, ".nanolize_diff_probe/probe.test.mjs")
        for imp in rec.get("imports") or ():
            spec = imp.get("specifier")
            if not isinstance(spec, str) or not spec:
                continue
            if spec.endswith("ref_oracle.mjs") or spec.startswith("./_ro_") or spec.startswith("node:"):
                continue
            if es_modules.is_relative(spec):
                norm = _pp.normpath(_pp.join(".nanolize_diff_probe", spec))
                if not norm.startswith(("../", "/")):
                    targets.add(norm)
            else:
                targets.add(spec)
        return targets


# ---------------------------------------------------------------------------
# 3. Go Adapter (compile-time visibility + sandboxed ``go test -json``)
# ---------------------------------------------------------------------------

_GO_EXPORT_FUNC_RE = re.compile(r"^func\s+([A-Z][A-Za-z0-9_]*)\s*\(([^)]*)\)", re.M)
_GO_EXPORT_TYPE_RE = re.compile(r"^type\s+([A-Z][A-Za-z0-9_]*)\b", re.M)
_GO_PKG_RE = re.compile(r"^\s*package\s+([A-Za-z_][A-Za-z0-9_]*)\b", re.M)
_GO_FORBIDDEN_IMPORTS = frozenset({
    "os/exec", "unsafe", "syscall", "plugin", "net", "net/http", "runtime/debug",
})


def _extract_go_imports(stripped_go: str) -> list[str]:
    """Extract imported package paths specifically from Go ``import`` clauses (never arbitrary strings)."""
    imports: list[str] = []
    # Single-line: import "pkg" or import alias "pkg" or import `pkg`
    for m in re.finditer(r'^\s*import\s+(?:[A-Za-z0-9_.]+\s+)?["`]([^"`\n]+)["`]', stripped_go, re.M):
        imports.append(m.group(1).strip())
    # Grouped: import ( ... )
    for block in re.finditer(r"^\s*import\s*\((.*?)\)", stripped_go, re.M | re.S):
        for m in re.finditer(r'["`]([^"`\n]+)["`]', block.group(1)):
            imports.append(m.group(1).strip())
    return imports


def _read_go_module_path(root: Path) -> str:
    gm = Path(root) / "go.mod"
    if not gm.is_file():
        return ""
    try:
        for ln in gm.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^\s*module\s+(\S+)", ln)
            if m:
                return m.group(1).strip().strip('"')
    except OSError:
        pass
    return ""


def _detect_go_dir_pkg_name(dir_path: Path) -> str | None:
    for gf in sorted(dir_path.glob("*.go")):
        if gf.name.endswith("_test.go"):
            continue
        try:
            f_src = _strip_c_style_comments(gf.read_text(encoding="utf-8", errors="replace"), lang="go")
        except OSError:
            continue
        fm = _GO_PKG_RE.search(f_src)
        if fm:
            return fm.group(1)
    return None


def _resolve_go_probe_pkg_dir(root: Path, test_code: str) -> tuple[str, str]:
    """Return ``(rel_pkg_dir, pkg_test_name)`` matching ``test_code``'s external test package."""
    stripped = _strip_c_style_comments(test_code, lang="go")
    pm = _GO_PKG_RE.search(stripped)
    pkg_test = pm.group(1) if pm else "main_test"
    target_pkg = pkg_test[:-5] if pkg_test.endswith("_test") else pkg_test
    mod_path = _read_go_module_path(root)
    if mod_path:
        imps = _extract_go_imports(stripped)
        sub_candidates: list[str] = []
        saw_root_imp = False
        for imp in imps:
            if imp == mod_path:
                saw_root_imp = True
            elif imp.startswith(mod_path + "/"):
                sub = imp[len(mod_path) + 1:].strip("/")
                if sub and (root / sub).is_dir():
                    sub_candidates.append(sub)
        # Prefer a subpackage whose actual Go package declaration (or final path segment) matches target_pkg,
        # even when gofmt alphabetized the root module import ahead of the subpackage import.
        for sub in sub_candidates:
            if _detect_go_dir_pkg_name(root / sub) == target_pkg:
                return sub, pkg_test
        for sub in sub_candidates:
            if PurePosixPath(sub).name == target_pkg:
                return sub, pkg_test
        if saw_root_imp and (_detect_go_dir_pkg_name(root) in (target_pkg, None)):
            return ".", pkg_test
        if sub_candidates:
            return sub_candidates[0], pkg_test
        if saw_root_imp:
            return ".", pkg_test
    for rel_go in _walk_repo_files(root, _COMMON_WALK_SKIP_DIRS, exts=(".go",)):
        if rel_go.endswith("_test.go"):
            continue
        go_f = root / rel_go
        rel_d = PurePosixPath(rel_go).parent.as_posix()
        try:
            f_src = _strip_c_style_comments(go_f.read_text(encoding="utf-8", errors="replace"), lang="go")
        except OSError:
            continue
        fm = _GO_PKG_RE.search(f_src)
        if fm and fm.group(1) == target_pkg:
            return rel_d, pkg_test
    return ".", pkg_test


def _purge_existing_go_tests(pkg_dir_path: Path) -> None:
    """Remove pre-existing repository ``*_test.go`` inside a disposable copy package dir."""
    for tf in list(pkg_dir_path.glob("*_test.go")):
        try:
            tf.unlink()
        except OSError:
            pass


_GO_TEST_FUNC_RE = re.compile(r"^\s*func\s+(Test[A-Za-z0-9_]*)\s*\(", re.M)


class GoDifferentialAdapter(DifferentialLanguageAdapter):
    language = languages.GO
    test_file_suffix = "_test.go"

    def scan_surface_diff(self, original_root: Path, candidate_root: Path, plan: dict) -> dict:
        orig_root, cand_root = Path(original_root), Path(candidate_root)
        diff = _empty_surface_diff()
        f2cap = _file_to_capability(plan)
        default_cap = _default_capability(plan)
        removed_set = _plan_removed_files(plan)
        kept_set = {f for f in _plan_kept_files(plan) if f.endswith(".go") and not f.endswith("_test.go")}
        orig_files = [
            f for f in _walk_repo_files(orig_root, _COMMON_WALK_SKIP_DIRS, exts=(".go",))
            if not f.endswith("_test.go") and f not in removed_set
        ]
        if kept_set:
            orig_files = [f for f in orig_files if f in kept_set]

        def _pkg_exports(root: Path, rels: list[str]) -> dict[str, dict[str, Any]]:
            by_pkg: dict[str, dict[str, Any]] = {}
            for rel in rels:
                p = root / rel
                if not p.is_file():
                    continue
                pkg_dir = PurePosixPath(rel).parent.as_posix()
                src = _strip_c_style_comments(p.read_text(encoding="utf-8", errors="replace"), lang="go")
                pm = _GO_PKG_RE.search(src)
                pkg_name = pm.group(1) if pm else "main"
                if pkg_name == "main":
                    continue
                bucket = by_pkg.setdefault(
                    pkg_dir,
                    {
                        "__pkg__": pkg_name,
                        "__cap__": f2cap.get(rel, default_cap),
                        "symbols": {},
                        "callables": {},
                        "rel": rel,
                        "raw_parts": [],
                    },
                )
                raw_txt = p.read_text(encoding="utf-8", errors="replace")
                bucket["raw_parts"].append(raw_txt)
                for m in _GO_EXPORT_FUNC_RE.finditer(src):
                    params = [s.strip() for s in m.group(2).split(",") if s.strip()]
                    bucket["symbols"][m.group(1)] = {"kind": "func", "param_count": len(params)}
                for m in _GO_EXPORT_TYPE_RE.finditer(src):
                    bucket["symbols"].setdefault(m.group(1), {"kind": "type", "param_count": None})
                bucket["callables"].update(_extract_go_callables(raw_txt))
            return by_pkg

        cand_files = [
            f for f in _walk_repo_files(cand_root, _COMMON_WALK_SKIP_DIRS, exts=(".go",))
            if not f.endswith("_test.go")
        ]
        orig_pkgs = _pkg_exports(orig_root, orig_files)
        cand_pkgs = _pkg_exports(cand_root, cand_files)
        mod_path = _read_go_module_path(orig_root)
        if mod_path:
            diff["go_module_path"] = mod_path
        for pkg_dir, info in sorted(orig_pkgs.items()):
            pkg_name = info["__pkg__"]
            cap_id = info["__cap__"]
            if pkg_dir not in cand_pkgs:
                diff["missing_public_modules"].append({"module": pkg_dir, "package": pkg_name, "capability": cap_id})
                continue
            csyms = cand_pkgs[pkg_dir]["symbols"]
            for sym, ometa in sorted(info["symbols"].items()):
                qual = f"{pkg_name}.{sym}"
                if sym not in csyms:
                    diff["missing_public_symbols"].append({
                        "module": pkg_dir,
                        "package": pkg_name,
                        "symbol": sym,
                        "qualified": qual,
                        "capability": cap_id,
                        "kind": ometa["kind"],
                    })
            _append_callable_branch_reductions(
                diff,
                info["callables"],
                cand_pkgs[pkg_dir]["callables"],
                capability=cap_id,
                module=pkg_name,
                relpath=pkg_dir,
                sep=".",
            )
            _append_file_semantic_drifts_and_hardcoding(
                diff,
                "\n".join(info.get("raw_parts") or ()),
                "\n".join(cand_pkgs[pkg_dir].get("raw_parts") or ()),
                lang="go",
                capability=cap_id,
                module=pkg_name,
                relpath=pkg_dir,
                sep=".",
                rep_symbol=min(info["symbols"], default=pkg_name),
            )
        diff["counts"] = {k: len(diff[k]) for k in diff["counts"]}
        return diff

    def veto_and_salvage(
        self,
        test_code: str,
        excluded_prefixes: set[str],
        excluded_symbols: dict[str, set[str]] | None = None,
        *,
        twin_oracle_mode: str = "auto",
        allow_sealed: bool | None = None,
        allow_fuzz: bool | None = None,
    ) -> tuple[str | None, list[str], list[str]]:
        if not isinstance(test_code, str) or not test_code.strip():
            return None, [], ["empty_test_code"]
        eff_allow_sealed = (twin_oracle_mode != "on") if allow_sealed is None else bool(allow_sealed)
        stripped = _strip_c_style_comments(test_code, lang="go")
        masked = _strip_c_style_comments(test_code, lang="go", mask_literals=True)
        reasons: list[str] = []
        uses_ref = ref_oracle_multilang.uses_ref_oracle("go", masked)
        has_ref_assert = ref_oracle_multilang.has_ref_oracle_assertion("go", masked)

        def add(r: str):
            if r not in reasons:
                reasons.append(r)

        if allow_fuzz is False and ref_oracle_multilang.uses_ref_oracle_fuzz("go", masked):
            add("fuzz_tool_disabled")

        if not eff_allow_sealed and re.search(
            r"\b(?:roVerifySealed\w*|roSealedBuckets\w*|roSealedSteps\w*|roSealedMu\w*|TestSurface_[A-Za-z0-9_]*)\b",
            masked,
        ):
            add("reserved_oracle_identifier")

        if uses_ref and twin_oracle_mode == "off":
            add("forbidden_import:ref_oracle")

        pm = _GO_PKG_RE.search(stripped)
        if not pm or not pm.group(1).endswith("_test"):
            add("must_use_external_test_package")
        for imp in _extract_go_imports(stripped):
            if imp in _GO_FORBIDDEN_IMPORTS:
                add(f"forbidden_import:{imp}")
            if any(imp == ex or imp.endswith("/" + ex) or f"/{ex}/" in imp for ex in (excluded_prefixes or ())):
                add(f"excluded_capability_import:{imp}")
        if re.search(r"\b(?:os\.ReadFile|ioutil\.ReadFile|os\.Open)\s*\(", masked):
            if not re.search(r"\bt\.TempDir\s*\(\s*\)", masked) or ".go" in stripped or ".." in stripped:
                add("source_file_read")
        has_t_fail = bool(re.search(r"\bt\.(?:Fatal|Fatalf|Error|Errorf|Fail|FailNow)\s*\(", masked))
        has_sealed = bool(eff_allow_sealed and re.search(r"\broVerifySealed(?:_[0-9a-f]{8})?\b|\broBindTest(?:_[0-9a-f]{8})?\b|\bfunc\s+TestSurface_", masked))
        if not has_t_fail and not has_ref_assert and not has_sealed:
            add("missing_assertion")
        elif twin_oracle_mode == "on" and not has_ref_assert and not has_sealed:
            add("reference_oracle_required")
        if reasons:
            return None, [], reasons
        return test_code, [], []

    def sanitize_error_type(self, raw_error: object) -> str:
        if not isinstance(raw_error, str):
            return ""
        cand = raw_error.strip().split(":", 1)[0].strip()
        return cand if cand in GO_ALLOWED_ERRORS else ("TestFailure" if cand else "")

    def target_runtime_hint(self, plan: dict, policy: dict) -> str | None:
        exe, _ = _resolve_authorized_executable(plan, ("go",))
        return exe

    def run_counterexample(
        self,
        tree_root: Path,
        test_code: str,
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
        ref_mode: str | None = None,
        ref_snapshot_out: Path | None = None,
        ref_snapshot_in: Path | None = None,
    ) -> dict:
        go_bin, base_env = _resolve_authorized_executable(plan, ("go",))
        if not go_bin:
            return {"no_template": True, "exit_code": -1, "timed_out": False, "total": 0, "passed": 0, "failed": 0, "skipped": 0, "error_types": []}
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        tmp_base, copy_root = differential_testing._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            rel_pkg_dir, pkg_test = _resolve_go_probe_pkg_dir(copy_root, test_code)
            pkg_dir_path = copy_root if rel_pkg_dir in ("", ".") else (copy_root / rel_pkg_dir)
            pkg_dir_path.mkdir(parents=True, exist_ok=True)
            _purge_existing_go_tests(pkg_dir_path)
            test_path = pkg_dir_path / "diff_probe_test.go"
            test_path.write_text(test_code, encoding="utf-8")
            probe_funcs = list(dict.fromkeys(_GO_TEST_FUNC_RE.findall(_strip_c_style_comments(test_code, lang="go", mask_literals=True))))
            run_regex = f"^({'|'.join(probe_funcs)})$" if probe_funcs else "^Test"
            run_env = _build_go_sandbox_env(base_env)
            in_snap_rel = ".nanolize_ref_snap.json"
            if ref_mode in ("record", "verify", "passthrough"):
                fuzz_cfg = (differential_testing.diff_test_config(policy).get("differential_fuzzing") or differential_testing.DEFAULT_DIFFERENTIAL_FUZZING)
                f_seeds = int(fuzz_cfg.get("max_seeds", differential_testing.DEFAULT_FUZZ_MAX_SEEDS))
                f_budget = float(fuzz_cfg.get("time_budget_seconds", differential_testing.DEFAULT_FUZZ_TIME_BUDGET_SECONDS))
                ref_oracle_multilang.write_live_oracle_files(
                    "go", copy_root, probe_dir=pkg_dir_path, go_pkg_test=pkg_test, fuzz_max_seeds=f_seeds, fuzz_budget_seconds=f_budget
                )
                if ref_mode in ("record", "verify"):
                    snap_from_pkg = os.path.relpath(copy_root / in_snap_rel, pkg_dir_path)
                    run_env["NANOLIZE_REF_MODE"] = ref_mode
                    run_env["NANOLIZE_REF_SNAPSHOT"] = snap_from_pkg
                    run_env["NANOLIZE_REF_FUZZ_MAX_SEEDS"] = str(f_seeds)
                    run_env["NANOLIZE_REF_FUZZ_BUDGET_SECONDS"] = str(f_budget)
                if ref_mode == "verify" and ref_snapshot_in is not None and Path(ref_snapshot_in).is_file():
                    shutil.copy2(ref_snapshot_in, copy_root / in_snap_rel)
            go_target = "./." if rel_pkg_dir in ("", ".") else f"./{rel_pkg_dir}"
            res = _run_in_diff_sandbox(
                copy_root,
                [go_bin, "test", "-json", "-count=1", "-run", run_regex, go_target],
                name="diff-go-probe",
                env=run_env,
                timeout=90,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if ref_mode == "record" and ref_snapshot_out is not None and (copy_root / in_snap_rel).is_file():
                Path(ref_snapshot_out).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy_root / in_snap_rel, ref_snapshot_out)
            if res.get("timed_out"):
                return {"exit_code": -1, "timed_out": True, "total": 0, "passed": 0, "failed": 0, "skipped": 0, "passed_names": [], "failed_names": [], "error_types": ["Timeout"]}
            rc = res.get("exit_code")
            out = str(res.get("stdout") or "")
            passed_names: list[str] = []
            failed_names: list[str] = []
            skipped = 0
            error_types: list[str] = []
            saw_panic = False
            output_chunks: list[str] = []
            for line in out.splitlines():
                line = line.strip()
                if not line.startswith("{"):
                    continue
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                tname = ev.get("Test")
                act = ev.get("Action")
                if act == "output":
                    otxt = str(ev.get("Output") or "")
                    output_chunks.append(otxt)
                    if "panic:" in otxt:
                        saw_panic = True
                elif act == "pass" and tname:
                    passed_names.append(tname)
                elif act == "fail" and tname:
                    failed_names.append(tname)
                elif act == "skip" and tname:
                    skipped += 1
            out_blob = "".join(output_chunks)
            for merr in ref_oracle_multilang.STANDARD_MISMATCH_ERRORS:
                if merr != "ReferenceMismatchError" and merr in out_blob and merr not in error_types:
                    error_types.append(merr)
            if not error_types and "ReferenceMismatchError" in out_blob:
                error_types.append("ReferenceMismatchError")
            if saw_panic and "Panic" not in error_types:
                error_types.append("Panic")
            elif rc != 0 and not passed_names and not failed_names and not error_types:
                error_types.append("CompileError")
            elif failed_names and not error_types:
                error_types.append("TestFailure")
            fseeds = ref_oracle_multilang.extract_failing_fuzz_seeds(out_blob)
            go_frame_lines: list[str] = []
            in_go_goroutine = False
            prev_was_go_func_hdr = False
            for g_ln in out_blob.splitlines():
                g_str = g_ln.strip()
                if re.match(r"^goroutine\s+\d+\s+\[[^\]]+\]:$", g_str):
                    in_go_goroutine = True
                    prev_was_go_func_hdr = False
                    continue
                if in_go_goroutine:
                    if not g_str:
                        in_go_goroutine = False
                        prev_was_go_func_hdr = False
                    elif "\t" in g_ln and g_ln.lstrip(" ").startswith("\t"):
                        if prev_was_go_func_hdr:
                            go_frame_lines.append(g_ln.lstrip(" "))
                        prev_was_go_func_hdr = False
                    else:
                        prev_was_go_func_hdr = g_str.endswith(")") or g_str.startswith("created by ")
            cand_locs = (
                differential_testing.extract_candidate_locations_from_output(
                    tree_root,
                    copy_root,
                    "\n".join(go_frame_lines),
                    plan=plan,
                    language=self.language,
                )
                if (failed_names and go_frame_lines)
                else []
            )
            mhints = (
                differential_testing.extract_mismatch_hints_from_output(out_blob)
                if (failed_names or rc not in (0, None))
                else []
            )
            ro_step_idx: int | None = None
            orig_out_hint = ""
            cand_out_hint = ""
            if failed_names or rc not in (0, None):
                m_rs = re.search(r"\[ro_step=(\d+)\]", out_blob)
                if m_rs:
                    ro_step_idx = int(m_rs.group(1))
                m_go_om = re.search(
                    r"outcome mismatch\s*\(original=(returned|error|panic),\s*candidate=(returned|error|panic)\)",
                    out_blob,
                )
                if m_go_om:
                    go_orig, go_cand = m_go_om.group(1), m_go_om.group(2)
                    if go_orig == "error":
                        orig_out_hint = "returned error"
                    elif go_orig == "panic":
                        orig_out_hint = "panicked"
                    if go_cand == "panic":
                        cand_out_hint = "panicked"
                    elif go_cand == "error":
                        cand_out_hint = "returned error"
                    elif go_cand == "returned":
                        cand_out_hint = "returned without panic" if go_orig == "panic" else "returned without error"
                elif saw_panic:
                    cand_out_hint = "panicked"
            return {
                "exit_code": rc,
                "timed_out": False,
                "total": len(passed_names) + len(failed_names) + skipped,
                "passed": len(passed_names),
                "failed": len(failed_names),
                "skipped": skipped,
                "passed_names": sorted(passed_names),
                "failed_names": sorted(failed_names),
                "error_types": error_types,
                **({"failing_fuzz_seeds": fseeds} if fseeds else {}),
                **({"candidate_locations": cand_locs} if cand_locs else {}),
                **({"mismatch_hints": mhints} if mhints else {}),
                **({"failing_ro_step": ro_step_idx} if ro_step_idx is not None else {}),
                **({"original_outcome_hint": orig_out_hint} if orig_out_hint else {}),
                **({"candidate_outcome_hint": cand_out_hint} if cand_out_hint else {}),
            }
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)

    def run_batch(
        self,
        tree_root: Path,
        entries: list[tuple[str, str]],
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
    ) -> tuple[bool, dict[str, dict]]:
        go_bin, base_env = _resolve_authorized_executable(plan, ("go",))
        if not go_bin or not entries:
            return False, {}
        # Legacy pre-namespaced sealed Go snippets (without _<uid> suffix) cannot share a package directory.
        if len(entries) > 1 and any(re.search(r"\broSealedBuckets\b(?!_)", code) or re.search(r"\broSealedSteps\b(?!_)", code) for _, code in entries):
            return False, {}
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        tmp_base, copy_root = differential_testing._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            by_pkg: dict[str, list[tuple[int, str, str]]] = {}
            pkg_func_to_eid: dict[str, dict[str, str]] = {}
            for idx, (eid, code) in enumerate(entries):
                # Live (uncompiled) ref_oracle Go probes require isolated per-file snapshots.
                if ref_oracle_multilang.uses_ref_oracle("go", code):
                    return False, {}
                rel_pkg_dir, _ = _resolve_go_probe_pkg_dir(copy_root, code)
                key = "." if rel_pkg_dir in ("", ".") else rel_pkg_dir
                funcs = list(dict.fromkeys(_GO_TEST_FUNC_RE.findall(_strip_c_style_comments(code, lang="go", mask_literals=True))))
                if not funcs:
                    return False, {}
                fmap = pkg_func_to_eid.setdefault(key, {})
                for fn in funcs:
                    if fn in fmap:
                        return False, {}
                    fmap[fn] = eid
                by_pkg.setdefault(key, []).append((idx, eid, code))

            mapped: dict[str, dict] = {
                eid: {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "error_types": []}
                for eid, _ in entries
            }
            for rel_pkg_dir, pkg_entries in by_pkg.items():
                pkg_dir_path = copy_root if rel_pkg_dir == "." else (copy_root / rel_pkg_dir)
                pkg_dir_path.mkdir(parents=True, exist_ok=True)
                _purge_existing_go_tests(pkg_dir_path)
                for idx, eid, code in pkg_entries:
                    (pkg_dir_path / f"diff_batch_{idx:03d}_{_safe_ident(eid)}_test.go").write_text(code, encoding="utf-8")
                fmap = pkg_func_to_eid[rel_pkg_dir]
                run_regex = f"^({'|'.join(fmap.keys())})$"
                go_target = "./." if rel_pkg_dir == "." else f"./{rel_pkg_dir}"
                res = _run_in_diff_sandbox(
                    copy_root,
                    [go_bin, "test", "-json", "-count=1", "-run", run_regex, go_target],
                    name="diff-go-ratchet-batch",
                    env=_build_go_sandbox_env(base_env),
                    timeout=min(max(90, 20 * len(pkg_entries)), 180),
                    policy=policy,
                    deadline=deadline,
                    dependency_dirs=dependency_dirs,
                    manifest=manifest,
                )
                if res.get("timed_out"):
                    return True, {}
                rc = res.get("exit_code")
                out = str(res.get("stdout") or "")
                func_out: dict[str, list[str]] = {}
                saw_event = False
                for line in out.splitlines():
                    line = line.strip()
                    if not line.startswith("{"):
                        continue
                    try:
                        ev = json.loads(line)
                    except ValueError:
                        continue
                    raw_t = str(ev.get("Test") or "")
                    if not raw_t:
                        continue
                    top_t = raw_t.split("/", 1)[0]
                    eid = fmap.get(top_t)
                    if eid is None:
                        continue
                    act = ev.get("Action")
                    if act == "output":
                        func_out.setdefault(top_t, []).append(str(ev.get("Output") or ""))
                    elif act in ("pass", "fail", "skip") and raw_t == top_t:
                        saw_event = True
                        b = mapped[eid]
                        b["total"] += 1
                        if act == "pass":
                            b["passed"] += 1
                        elif act == "skip":
                            b["skipped"] += 1
                        else:
                            b["failed"] += 1
                            oblob = "".join(func_out.get(top_t) or ())
                            etypes = [
                                m for m in ref_oracle_multilang.STANDARD_MISMATCH_ERRORS
                                if m != "ReferenceMismatchError" and m in oblob
                            ]
                            if not etypes and "ReferenceMismatchError" in oblob:
                                etypes = ["ReferenceMismatchError"]
                            if "panic:" in oblob and "Panic" not in etypes:
                                etypes.append("Panic")
                            b["error_types"] = etypes or ["TestFailure"]
                if not saw_event or (rc != 0 and not any(mapped[e]["failed"] > 0 for _, e, _ in pkg_entries)):
                    return False, {}
            return False, mapped
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)


# ---------------------------------------------------------------------------
# 4. Rust Adapter (compile-time ``pub`` visibility + sandboxed ``cargo test``)
# ---------------------------------------------------------------------------

def _resolve_authorized_rust_cargo(plan: dict | None) -> tuple[str | None, dict, dict]:
    """Resolve an authorized ``cargo`` binary and env from ``plan["manifest"]["checks"]``.

    Supports both direct ``cargo`` checks and compiled-harness checks (``nanolize-compiled
    --language rust`` or shell checks invoking ``cargo``) where ``cargo`` lives in the
    check's authorized ``env["PATH"]``. Never falls back to ungrounded host ``PATH`` search.
    """
    exe, env = _resolve_authorized_executable(plan, ("cargo",))
    if exe:
        return exe, env, {}
    manifest = plan.get("manifest") if isinstance(plan, dict) else None
    checks = manifest.get("checks") if isinstance(manifest, dict) else None
    if not isinstance(checks, list):
        return None, {}, {}
    fallback_hit: tuple[str, dict, dict] | None = None
    for chk in checks:
        if not isinstance(chk, dict):
            continue
        argv = [str(a) for a in (chk.get("argv") or []) if isinstance(a, str)]
        if not argv:
            continue
        base = Path(argv[0]).name.lower()
        is_compiled_rust = (
            base == "nanolize-compiled"
            and any(
                argv[i] == "--language" and i + 1 < len(argv) and argv[i + 1].lower() == "rust"
                for i in range(len(argv))
            )
        )
        mentions_cargo = any(re.search(r"\bcargo\b", tok) for tok in argv)
        if not (is_compiled_rust or mentions_cargo):
            continue
        chk_env = dict(chk.get("env") or {})
        shell_meta: dict = {}
        if is_compiled_rust:
            for i in range(len(argv) - 1):
                if argv[i] == "--shell":
                    try:
                        parsed = json.loads(argv[i + 1])
                        if isinstance(parsed, dict):
                            shell_meta = parsed
                    except ValueError:
                        pass
                    break
        cargo_path = None
        for pdir in str(chk_env.get("PATH") or "").split(os.pathsep):
            if not pdir:
                continue
            cand = Path(pdir) / "cargo"
            if cand.is_file() and os.access(cand, os.X_OK):
                cargo_path = str(cand)
                break
        if cargo_path:
            if is_compiled_rust:
                return cargo_path, chk_env, shell_meta
            if fallback_hit is None:
                fallback_hit = (cargo_path, chk_env, shell_meta)
    if fallback_hit is not None:
        return fallback_hit
    return None, {}, {}


def _build_go_sandbox_env(base_env: dict | None) -> dict:
    """Preserve host read-only ``GOMODCACHE`` when ``bwrap`` rebinds ``HOME`` to ``/tmp/home``."""
    run_env = dict(base_env or {})
    if not run_env.get("GOMODCACHE") and not run_env.get("GOPATH"):
        env_modcache = os.environ.get("GOMODCACHE") or ""
        env_gopath = os.environ.get("GOPATH") or ""
        if env_modcache and Path(env_modcache).is_dir():
            run_env["GOMODCACHE"] = env_modcache
        elif not env_gopath:
            default_modcache = Path.home() / "go" / "pkg" / "mod"
            try:
                if default_modcache.is_dir():
                    run_env["GOMODCACHE"] = str(default_modcache)
            except OSError:
                pass
    return run_env


def _build_rust_sandbox_env(cargo_bin: str, base_env: dict | None, copy_root: Path) -> dict:
    """Preserve host ``RUSTUP_HOME`` (and populated ``CARGO_HOME``) when ``bwrap`` rebinds ``HOME``."""
    cargo_env = {
        **(base_env or {}),
        "CARGO_TARGET_DIR": str(copy_root / ".nanolize_diff_target"),
        "RUST_BACKTRACE": "1",
    }
    host_home = Path.home()
    cargo_abs = Path(os.path.abspath(cargo_bin))
    if not cargo_env.get("RUSTUP_HOME"):
        env_rustup = os.environ.get("RUSTUP_HOME") or ""
        if env_rustup and Path(env_rustup).is_dir():
            cargo_env["RUSTUP_HOME"] = env_rustup
        else:
            rustup_candidates: list[Path] = []
            if cargo_abs.parent.name == "bin" and cargo_abs.parent.parent.name in (".cargo", "cargo"):
                rustup_candidates.append(cargo_abs.parent.parent.parent / ".rustup")
                rustup_candidates.append(cargo_abs.parent.parent.parent / "rustup")
            rustup_candidates.append(host_home / ".rustup")
            for cand in rustup_candidates:
                try:
                    if cand.is_dir() and (cand / "toolchains").is_dir():
                        cargo_env["RUSTUP_HOME"] = str(cand)
                        break
                except OSError:
                    continue
    if not cargo_env.get("CARGO_HOME"):
        env_cargo = os.environ.get("CARGO_HOME") or ""
        if env_cargo and Path(env_cargo).is_dir():
            cargo_env["CARGO_HOME"] = env_cargo
        else:
            cargo_candidates: list[Path] = []
            if cargo_abs.parent.name == "bin" and cargo_abs.parent.parent.name == ".cargo":
                cargo_candidates.append(cargo_abs.parent.parent)
            cargo_candidates.append(host_home / ".cargo")
            for cand in cargo_candidates:
                try:
                    if not cand.is_dir():
                        continue
                    has_cache = (
                        ((cand / "registry").is_dir() and any((cand / "registry").iterdir()))
                        or ((cand / "git").is_dir() and any((cand / "git").iterdir()))
                        or (cand / "config.toml").is_file()
                        or (cand / "config").is_file()
                    )
                    if has_cache:
                        cargo_env["CARGO_HOME"] = str(cand)
                        break
                except OSError:
                    continue
    return cargo_env


def _resolve_rust_workspace_member(copy_root: Path, parsed_root: dict) -> tuple[Path | None, dict | None]:
    """Resolve the primary library crate inside a virtual Cargo ``[workspace]``."""
    ws = parsed_root.get("workspace")
    members = ws.get("members") if isinstance(ws, dict) else None
    if not isinstance(members, list):
        return None, None
    candidates: list[tuple[int, Path, dict]] = []
    for pat in members:
        if not isinstance(pat, str) or not pat.strip():
            continue
        for hit in sorted(copy_root.glob(pat.strip())):
            ct = (hit / "Cargo.toml") if hit.is_dir() else None
            if ct is None or not ct.is_file():
                continue
            try:
                mp = tomllib.loads(ct.read_text(encoding="utf-8"))
            except Exception:
                continue
            pkg = mp.get("package")
            pname = pkg.get("name") if isinstance(pkg, dict) else None
            if not isinstance(pname, str) or not pname.strip():
                continue
            has_lib = (hit / "src" / "lib.rs").is_file() or isinstance(mp.get("lib"), dict)
            priority = 0 if has_lib else 1
            candidates.append((priority, hit.resolve(), mp))
    if not candidates:
        return None, None
    candidates.sort(key=lambda item: (item[0], len(item[1].parts), item[1].name))
    return candidates[0][1], candidates[0][2]


def _prepare_rust_harness(copy_root: Path, shell_meta: dict | None = None) -> tuple[Path | None, str | None]:
    """Create a minimal path-dependency Cargo harness inside ``copy_root`` for fast public-API tests.

    Using a separate path-dependency harness skips the target crate's ``[dev-dependencies]``
    (e.g. ``criterion``) and enforces strict external crate-boundary visibility (``pub`` only).
    Supports custom ``[lib] name = "..."`` crate aliases and virtual ``[workspace]`` manifests.
    """
    meta = shell_meta if isinstance(shell_meta, dict) else {}
    rel_crate = str(meta.get("path") or ".").strip() or "."
    crate_dir = (copy_root / rel_crate).resolve()
    cargo_toml = crate_dir / "Cargo.toml"
    if not cargo_toml.is_file():
        return None, None
    try:
        parsed = tomllib.loads(cargo_toml.read_text(encoding="utf-8"))
    except Exception:
        return None, None
    pkg = parsed.get("package")
    pkg_name = pkg.get("name") if isinstance(pkg, dict) else None
    if not isinstance(pkg_name, str) or not pkg_name.strip():
        resolved_dir, resolved_parsed = _resolve_rust_workspace_member(crate_dir, parsed)
        if resolved_dir is None or resolved_parsed is None:
            return None, None
        crate_dir = resolved_dir
        parsed = resolved_parsed
        pkg = parsed.get("package") or {}
        pkg_name = pkg.get("name") if isinstance(pkg, dict) else None
        if not isinstance(pkg_name, str) or not pkg_name.strip():
            return None, None
    pkg_name = pkg_name.strip()
    lib_sec = parsed.get("lib")
    raw_lib_name = lib_sec.get("name") if isinstance(lib_sec, dict) else None
    lib_name = raw_lib_name.strip() if isinstance(raw_lib_name, str) and raw_lib_name.strip() else ""
    harness_dir = copy_root / ".nanolize_diff_harness"
    (harness_dir / "src").mkdir(parents=True, exist_ok=True)
    (harness_dir / "tests").mkdir(parents=True, exist_ok=True)
    (harness_dir / "src" / "lib.rs").write_text("", encoding="utf-8")
    rel_dep = os.path.relpath(crate_dir, harness_dir).replace(os.sep, "/")
    dep_parts = [f"path = {json.dumps(rel_dep)}"]
    if meta.get("default-features") is False:
        dep_parts.append("default-features = false")
    feats = [f for f in (meta.get("features") or []) if isinstance(f, str) and f.strip()]
    if feats:
        dep_parts.append(f"features = {json.dumps(feats)}")
    if lib_name and lib_name != pkg_name and lib_name != pkg_name.replace("-", "_"):
        dep_key = lib_name
        dep_parts.insert(0, f"package = {json.dumps(pkg_name)}")
    else:
        dep_key = pkg_name
    harness_toml = (
        "[workspace]\n\n"
        "[package]\n"
        'name = "nanolize_diff_harness"\n'
        'version = "0.0.0"\n'
        'edition = "2021"\n\n'
        "[dependencies]\n"
        f"{dep_key} = {{ {', '.join(dep_parts)} }}\n"
    )
    (harness_dir / "Cargo.toml").write_text(harness_toml, encoding="utf-8")
    lock_src = copy_root / "Cargo.lock"
    if lock_src.is_file():
        shutil.copy2(lock_src, harness_dir / "Cargo.lock")
    return harness_dir, (lib_name or pkg_name)


def _rust_test_error_types(rc: int | None, out: str, err: str, passed_names: list[str], failed_names: list[str]) -> list[str]:
    if rc == 0 and not failed_names:
        return []
    combined = out + "\n" + err
    if rc != 0 and not passed_names and not failed_names:
        return ["CompileError"]
    found_mismatches = [
        m for m in ref_oracle_multilang.STANDARD_MISMATCH_ERRORS
        if m != "ReferenceMismatchError" and m in combined
    ]
    if not found_mismatches and "ReferenceMismatchError" in combined:
        found_mismatches = ["ReferenceMismatchError"]
    if found_mismatches:
        return found_mismatches
    if "assertion" in combined.lower():
        return ["AssertionFailed"]
    if "panicked at" in combined:
        return ["Panic"]
    if failed_names or rc != 0:
        return ["TestFailure"]
    return []


_RUST_PUB_ITEM_RE = re.compile(
    r"^\s*pub\s+(?:(?:async|unsafe|const)\s+)*(?:extern\s+(?:\"[^\"]*\"\s+)?)?"
    r"(?:fn|struct|enum|union|trait|type|const|static)\s+([A-Za-z_][A-Za-z0-9_]*)\b",
    re.M,
)

_RUST_PUB_USE_RE = re.compile(r"^\s*pub\s+use\s+([^;]+);", re.M | re.S)
_RUST_MACRO_RULES_RE = re.compile(r"\bmacro_rules!\s+([A-Za-z_][A-Za-z0-9_]*)\s*([(\[{])")
_RUST_MACRO_EXPORT_RE = re.compile(
    r"#\s*\[\s*macro_export\b[^\]]*\](?:\s*#\s*\[[^\]]*\])*\s*macro_rules!\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)
_RUST_PUB_MACRO_BODY_RE = re.compile(
    r"\bpub\s+(?:(?:async|unsafe|const)\s+)*(?:fn|struct|enum|union|trait|type|const|static)\s+\$[A-Za-z_]"
)
_RUST_KEYWORDS = frozenset({
    "as", "async", "await", "break", "const", "continue", "crate", "dyn", "else", "enum",
    "extern", "false", "fn", "for", "if", "impl", "in", "let", "loop", "match", "mod",
    "move", "mut", "pub", "ref", "return", "self", "Self", "static", "struct", "super",
    "trait", "true", "type", "union", "unsafe", "use", "where", "while",
})
_RUST_BUILTIN_TYPES = frozenset({
    "u8", "u16", "u32", "u64", "u128", "usize",
    "i8", "i16", "i32", "i64", "i128", "isize",
    "f32", "f64", "bool", "char", "str",
    "String", "Vec", "Box", "Rc", "Arc", "Option", "Result", "Ok", "Err", "Some", "None",
})


def _split_top_level_commas(text: str) -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    depth = 0
    for ch in text:
        if ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == "," and depth == 0:
            part = "".join(cur).strip()
            if part:
                parts.append(part)
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_rust_use_tree(tree: str, mod_pub_items: dict[str, set[str]]) -> set[str]:
    out: set[str] = set()
    s = tree.strip()
    if not s:
        return out
    open_b = s.find("{")
    if open_b != -1:
        close_b = _find_matching_delim(s, open_b, "{", "}")
        if close_b != -1:
            prefix = s[:open_b].rstrip().rstrip(":")
            inner = s[open_b + 1:close_b]
            for part in _split_top_level_commas(inner):
                if part == "self":
                    seg = prefix.split("::")[-1].strip()
                    if seg and seg not in _RUST_KEYWORDS and seg.isidentifier():
                        out.add(seg)
                elif prefix:
                    out.update(_parse_rust_use_tree(f"{prefix}::{part}", mod_pub_items))
                else:
                    out.update(_parse_rust_use_tree(part, mod_pub_items))
            return out
    if " as " in s:
        alias = s.rsplit(" as ", 1)[1].strip()
        if alias and alias != "_" and alias not in _RUST_KEYWORDS and alias.isidentifier():
            out.add(alias)
        return out
    if s.endswith("::*"):
        mod_seg = s[:-3].split("::")[-1].strip()
        out.update(mod_pub_items.get(mod_seg, ()))
        return out
    ident = s.split("::")[-1].strip()
    if ident and ident not in _RUST_KEYWORDS and ident.isidentifier():
        out.add(ident)
    return out


def _collect_rust_pub_item_macros(sources: Iterable[str]) -> set[str]:
    """Identify declarative ``macro_rules!`` macros whose expansion emits ``pub <item> $<ident>``."""
    pub_macros: set[str] = set()
    close_for = {"(": ")", "[": "]", "{": "}"}
    for raw in sources:
        cleaned = _strip_c_style_comments(_strip_rust_test_items(raw), allow_backtick_strings=False, lang="rust")
        for m in _RUST_MACRO_RULES_RE.finditer(cleaned):
            mname, opener = m.group(1), m.group(2)
            end_m = _find_matching_delim(cleaned, m.end() - 1, opener, close_for[opener])
            if end_m != -1 and _RUST_PUB_MACRO_BODY_RE.search(cleaned[m.end():end_m]):
                pub_macros.add(mname)
    return pub_macros


def _extract_rust_pub_symbols(
    raw_src: str,
    *,
    pub_macros: set[str] | None = None,
    mod_pub_items: dict[str, set[str]] | None = None,
) -> set[str]:
    """Extract public Rust item names declared, re-exported (``pub use``), or macro-generated in ``raw_src``."""
    no_tests = _strip_rust_test_items(raw_src)
    masked = _strip_c_style_comments(no_tests, allow_backtick_strings=False, lang="rust", mask_literals=True)
    items = {s for s in _RUST_PUB_ITEM_RE.findall(masked) if s not in _RUST_KEYWORDS}
    for exp_macro in _RUST_MACRO_EXPORT_RE.findall(masked):
        if exp_macro not in _RUST_KEYWORDS:
            items.add(exp_macro)
    mod_map = mod_pub_items or {}
    for um in _RUST_PUB_USE_RE.finditer(masked):
        items.update(_parse_rust_use_tree(um.group(1), mod_map))
    if pub_macros:
        close_for = {"(": ")", "[": "]", "{": "}"}
        ident_re = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\b")
        type_ann_re = re.compile(r"(?::(?!:)|->)\s*(?:&|\*|'[A-Za-z0-9_]+\s+)*[A-Za-z0-9_:]+(?:<[^>;]*>)?")
        ignored = _RUST_KEYWORDS | _RUST_BUILTIN_TYPES
        for mname in pub_macros:
            inv_re = re.compile(rf"\b{re.escape(mname)}\s*!\s*([(\[\{{])")
            for im in inv_re.finditer(masked):
                if im.start() > 0 and masked[max(0, im.start() - 20):im.start()].rstrip().endswith("macro_rules!"):
                    continue
                opener = im.group(1)
                end_i = _find_matching_delim(masked, im.end() - 1, opener, close_for[opener])
                if end_i != -1:
                    seg = type_ann_re.sub(" ", masked[im.end():end_i])
                    for tok in ident_re.findall(seg):
                        if tok not in ignored:
                            items.add(tok)
    return items


_RUST_PUB_MOD_RE = re.compile(r"^\s*pub\s+mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*;", re.M)


def _rust_public_module_files(root: Path) -> list[str]:
    """Return repo-relative Rust files reachable through ``src/lib.rs`` and ``pub mod`` declarations."""
    src_dir = root / "src"
    lib_rs = src_dir / "lib.rs"
    if not lib_rs.is_file():
        return sorted(p.relative_to(root).as_posix() for p in src_dir.rglob("*.rs") if p.is_file()) if src_dir.is_dir() else []
    visited: list[str] = []
    seen: set[str] = set()
    queue: list[Path] = [lib_rs]
    while queue:
        cur = queue.pop(0)
        rel = cur.relative_to(root).as_posix()
        if rel in seen or not cur.is_file():
            continue
        seen.add(rel)
        visited.append(rel)
        stripped = _strip_c_style_comments(cur.read_text(encoding="utf-8", errors="replace"), allow_backtick_strings=False, lang="rust")
        parent = cur.parent if cur.name in ("lib.rs", "mod.rs") else cur.with_suffix("")
        for mod_name in _RUST_PUB_MOD_RE.findall(stripped):
            for cand in (parent / f"{mod_name}.rs", parent / mod_name / "mod.rs"):
                if cand.is_file():
                    queue.append(cand)
                    break
    return sorted(visited)


class RustDifferentialAdapter(DifferentialLanguageAdapter):
    language = languages.RUST
    test_file_suffix = ".rs"

    def scan_surface_diff(self, original_root: Path, candidate_root: Path, plan: dict) -> dict:
        orig_root, cand_root = Path(original_root), Path(candidate_root)
        diff = _empty_surface_diff()
        f2cap = _file_to_capability(plan)
        default_cap = _default_capability(plan)
        kept_set = {f for f in _plan_kept_files(plan) if f.endswith(".rs")}
        orig_rs = _rust_public_module_files(orig_root)
        if kept_set:
            orig_rs = [f for f in orig_rs if f in kept_set]
        orig_sources = {rel: (orig_root / rel).read_text(encoding="utf-8", errors="replace") for rel in orig_rs}
        crate_orig_pub_types: set[str] = set()
        for src in orig_sources.values():
            m_src = _mask_rust_cfg_test_blocks(
                _strip_c_style_comments(src, allow_backtick_strings=False, lang="rust", mask_literals=True)
            )
            crate_orig_pub_types.update(_extract_rust_pub_types_in_block(m_src))
        cand_sources: dict[str, str] = {}
        crate_cand_pub_types: set[str] = set()
        for rel in orig_rs:
            cp = cand_root / rel
            if cp.is_file():
                csrc = cp.read_text(encoding="utf-8", errors="replace")
                cand_sources[rel] = csrc
                cm_src = _mask_rust_cfg_test_blocks(
                    _strip_c_style_comments(csrc, allow_backtick_strings=False, lang="rust", mask_literals=True)
                )
                crate_cand_pub_types.update(_extract_rust_pub_types_in_block(cm_src))
        orig_pub_macros = _collect_rust_pub_item_macros(orig_sources.values())
        orig_mod_pubs: dict[str, set[str]] = {}
        orig_src_dir = orig_root / "src"
        if orig_src_dir.is_dir():
            for rp in orig_src_dir.rglob("*.rs"):
                if rp.is_file():
                    stem = rp.parent.name if rp.name == "mod.rs" else rp.stem
                    rtxt = rp.read_text(encoding="utf-8", errors="replace")
                    orig_mod_pubs.setdefault(stem, set()).update(
                        _extract_rust_pub_symbols(rtxt, pub_macros=orig_pub_macros)
                    )
        cand_all_rs_texts: list[str] = []
        cand_raw_by_stem: dict[str, list[str]] = {}
        cand_src_dir = cand_root / "src"
        if cand_src_dir.is_dir():
            for rp in cand_src_dir.rglob("*.rs"):
                if rp.is_file():
                    stem = rp.parent.name if rp.name == "mod.rs" else rp.stem
                    rtxt = rp.read_text(encoding="utf-8", errors="replace")
                    cand_all_rs_texts.append(rtxt)
                    cand_raw_by_stem.setdefault(stem, []).append(rtxt)
        cand_pub_macros = _collect_rust_pub_item_macros(cand_all_rs_texts or cand_sources.values())
        cand_mod_pubs: dict[str, set[str]] = {}
        for stem, txts in cand_raw_by_stem.items():
            for rtxt in txts:
                cand_mod_pubs.setdefault(stem, set()).update(
                    _extract_rust_pub_symbols(rtxt, pub_macros=cand_pub_macros)
                )
        for rel in orig_rs:
            cap_id = f2cap.get(rel, default_cap)
            orig_src = orig_sources[rel]
            orig_items = _extract_rust_pub_symbols(
                orig_src, pub_macros=orig_pub_macros, mod_pub_items=orig_mod_pubs
            )
            if rel not in cand_sources:
                if orig_items:
                    diff["missing_public_modules"].append({"module": rel, "relpath": rel, "capability": cap_id})
                continue
            cand_src = cand_sources[rel]
            cand_items = _extract_rust_pub_symbols(
                cand_src, pub_macros=cand_pub_macros, mod_pub_items=cand_mod_pubs
            )
            for sym in sorted(orig_items - cand_items):
                diff["missing_public_symbols"].append({
                    "module": rel,
                    "symbol": sym,
                    "qualified": f"{rel}::{sym}",
                    "capability": cap_id,
                })
            _append_callable_branch_reductions(
                diff,
                _extract_rust_callables(orig_src, known_pub_types=crate_orig_pub_types),
                _extract_rust_callables(cand_src, known_pub_types=crate_cand_pub_types),
                capability=cap_id,
                module=rel,
                relpath=rel,
                sep="::",
            )
            _append_file_semantic_drifts_and_hardcoding(
                diff,
                orig_src,
                cand_src,
                lang="rust",
                capability=cap_id,
                module=rel,
                relpath=rel,
                sep="::",
                rep_symbol=min(orig_items, default=rel),
            )
        diff["counts"] = {k: len(diff[k]) for k in diff["counts"]}
        return diff

    def veto_and_salvage(
        self,
        test_code: str,
        excluded_prefixes: set[str],
        excluded_symbols: dict[str, set[str]] | None = None,
        *,
        twin_oracle_mode: str = "auto",
        allow_sealed: bool | None = None,
        allow_fuzz: bool | None = None,
    ) -> tuple[str | None, list[str], list[str]]:
        if not isinstance(test_code, str) or not test_code.strip():
            return None, [], ["empty_test_code"]
        eff_allow_sealed = (twin_oracle_mode != "on") if allow_sealed is None else bool(allow_sealed)
        stripped = _strip_c_style_comments(test_code, allow_backtick_strings=False, lang="rust")
        masked = _strip_c_style_comments(test_code, allow_backtick_strings=False, lang="rust", mask_literals=True)
        reasons: list[str] = []
        uses_ref = ref_oracle_multilang.uses_ref_oracle("rust", masked)
        has_ref_assert = bool(uses_ref and ref_oracle_multilang.has_ref_oracle_assertion("rust", masked, assume_imported=True))

        def add(r: str):
            if r not in reasons:
                reasons.append(r)

        if allow_fuzz is False and ref_oracle_multilang.uses_ref_oracle_fuzz("rust", masked):
            add("fuzz_tool_disabled")

        if not eff_allow_sealed and re.search(
            r"\b(?:RO_SEALED_STEPS|RO_CURSORS|RoSealedStep|zzzzzz_ro_verify_complete)\b|\bverify_complete\s*\(",
            masked,
        ):
            add("reserved_oracle_identifier")

        if uses_ref and twin_oracle_mode == "off":
            add("forbidden_import:ref_oracle")

        if re.search(r"\b(?:std::process::Command|process::Command)\b", masked):
            add("forbidden_call:std::process::Command")
        if re.search(r"\bstd::net\b", masked):
            add("forbidden_import:std::net")
        if re.search(r"#\s*\[\s*path\s*=", stripped):
            add("forbidden_path_attr")
        if re.search(
            r"\binclude(?:_str|_bytes)?!\s*\(|\b(?:std::)?fs::(?:read|read_to_string|File::open|OpenOptions)\b|\b(?:File::open|OpenOptions::new)\s*\(|\buse\s+(?:std::)?fs\b",
            masked,
        ):
            add("source_file_read")
        if re.search(r"\bunsafe\s*\{", masked):
            add("forbidden_unsafe_block")
        for ex in (excluded_prefixes or ()):
            if re.search(rf"\b{re.escape(ex)}::", masked):
                add(f"excluded_capability_import:{ex}")
        if not re.search(r"#\s*\[\s*test\s*\]", masked):
            add("missing_test_attr")
        has_macro_assert = bool(re.search(r"\b(?:assert!|assert_eq!|assert_ne!|panic!|#\[should_panic)", masked))
        has_sealed = bool(eff_allow_sealed and re.search(r"\bRO_SEALED_STEPS\b", masked))
        if not has_macro_assert and not has_ref_assert and not has_sealed:
            add("missing_assertion")
        elif twin_oracle_mode == "on" and not has_ref_assert and not has_sealed:
            add("reference_oracle_required")
        if reasons:
            return None, [], reasons
        return test_code, [], []

    def sanitize_error_type(self, raw_error: object) -> str:
        if not isinstance(raw_error, str):
            return ""
        cand = raw_error.strip().split(":", 1)[0].strip()
        return cand if cand in RUST_ALLOWED_ERRORS else ("TestFailure" if cand else "")

    def target_runtime_hint(self, plan: dict, policy: dict) -> str | None:
        exe, _, _ = _resolve_authorized_rust_cargo(plan)
        return exe

    def run_counterexample(
        self,
        tree_root: Path,
        test_code: str,
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
        ref_mode: str | None = None,
        ref_snapshot_out: Path | None = None,
        ref_snapshot_in: Path | None = None,
    ) -> dict:
        cargo_bin, base_env, shell_meta = _resolve_authorized_rust_cargo(plan)
        if not cargo_bin or not (Path(tree_root) / "Cargo.toml").is_file():
            return {"no_template": True, "exit_code": -1, "timed_out": False, "total": 0, "passed": 0, "failed": 0, "skipped": 0, "error_types": []}
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        tmp_base, copy_root = differential_testing._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            harness_dir, _ = _prepare_rust_harness(copy_root, shell_meta)
            if harness_dir is not None:
                tests_dir = harness_dir / "tests"
                test_file = tests_dir / "diff_probe.rs"
            else:
                tests_dir = copy_root / "tests"
                tests_dir.mkdir(parents=True, exist_ok=True)
                test_file = tests_dir / "diff_probe.rs"
            staged_rust = test_code
            if ref_mode == "verify" and "zzzzzz_ro_verify_complete" not in staged_rust:
                staged_rust = staged_rust.rstrip() + ref_oracle_multilang.RUST_COMPLETION_TEST_SNIPPET
            test_file.write_text(staged_rust, encoding="utf-8")
            cargo_env = _build_rust_sandbox_env(cargo_bin, base_env, copy_root)
            in_snap_rel = ".nanolize_ref_snap.json"
            if ref_mode in ("record", "verify", "passthrough"):
                fuzz_cfg = (differential_testing.diff_test_config(policy).get("differential_fuzzing") or differential_testing.DEFAULT_DIFFERENTIAL_FUZZING)
                f_seeds = int(fuzz_cfg.get("max_seeds", differential_testing.DEFAULT_FUZZ_MAX_SEEDS))
                f_budget = float(fuzz_cfg.get("time_budget_seconds", differential_testing.DEFAULT_FUZZ_TIME_BUDGET_SECONDS))
                ref_oracle_multilang.write_live_oracle_files(
                    "rust", copy_root, probe_dir=tests_dir, fuzz_max_seeds=f_seeds, fuzz_budget_seconds=f_budget
                )
                if ref_mode in ("record", "verify"):
                    snap_for_cargo = (
                        os.path.relpath(copy_root / in_snap_rel, harness_dir)
                        if harness_dir is not None
                        else in_snap_rel
                    )
                    cargo_env["NANOLIZE_REF_MODE"] = ref_mode
                    cargo_env["NANOLIZE_REF_SNAPSHOT"] = snap_for_cargo
                    cargo_env["NANOLIZE_REF_FUZZ_MAX_SEEDS"] = str(f_seeds)
                    cargo_env["NANOLIZE_REF_FUZZ_BUDGET_SECONDS"] = str(f_budget)
                if ref_mode == "verify" and ref_snapshot_in is not None and Path(ref_snapshot_in).is_file():
                    shutil.copy2(ref_snapshot_in, copy_root / in_snap_rel)
            argv = [cargo_bin, "test"]
            if str(cargo_env.get("CARGO_NET_OFFLINE", "")).lower() in ("1", "true", "yes"):
                argv.append("--offline")
            if harness_dir is not None:
                argv.extend(["--manifest-path", ".nanolize_diff_harness/Cargo.toml"])
            argv.extend(["--test", "diff_probe", "--", "--test-threads=1", "--color=never"])
            res = _run_in_diff_sandbox(
                copy_root,
                argv,
                name="diff-rust-probe",
                env=cargo_env,
                timeout=120,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if ref_mode == "record" and ref_snapshot_out is not None and (copy_root / in_snap_rel).is_file():
                Path(ref_snapshot_out).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy_root / in_snap_rel, ref_snapshot_out)
            if res.get("timed_out"):
                return {"exit_code": -1, "timed_out": True, "total": 0, "passed": 0, "failed": 0, "skipped": 0, "passed_names": [], "failed_names": [], "error_types": ["Timeout"]}
            rc, out, err = res.get("exit_code"), str(res.get("stdout") or ""), str(res.get("stderr") or "")
            raw_passed_names = re.findall(r"^test\s+(\S+)\s+\.\.\.\s+ok$", out, flags=re.M)
            failed_names = re.findall(r"^test\s+(\S+)\s+\.\.\.\s+FAILED$", out, flags=re.M)
            raw_ignored_names = re.findall(r"^test\s+(\S+)\s+\.\.\.\s+ignored$", out, flags=re.M)
            passed_names = [
                n
                for n in raw_passed_names
                if n != "zzzzzz_ro_verify_complete" and not n.endswith("::zzzzzz_ro_verify_complete")
            ]
            ignored_names = [
                n
                for n in raw_ignored_names
                if n != "zzzzzz_ro_verify_complete" and not n.endswith("::zzzzzz_ro_verify_complete")
            ]
            error_types = _rust_test_error_types(rc, out, err, raw_passed_names, failed_names)
            raw_diag = out + "\n" + err
            fseeds = ref_oracle_multilang.extract_failing_fuzz_seeds(raw_diag)
            rust_frame_lines: list[str] = []
            if failed_names:
                failed_set = set(failed_names)
                in_bt = False
                saw_bt_sym = False
                for r_ln in out.splitlines():
                    r_str = r_ln.strip()
                    m_pan = re.match(r"^thread\s+'([^'\n]*)'(?:\s+\([^)\n]+\))?\s+panicked\s+at\s+", r_str)
                    if m_pan and (m_pan.group(1) in failed_set or any(fn.endswith("::" + m_pan.group(1)) for fn in failed_set)):
                        rust_frame_lines.append(r_ln)
                        in_bt = False
                        saw_bt_sym = False
                        continue
                    if r_str == "stack backtrace:":
                        in_bt = True
                        saw_bt_sym = False
                        continue
                    if in_bt:
                        if not r_str or r_str.startswith(("---- ", "failures:")):
                            in_bt = False
                            saw_bt_sym = False
                        elif re.match(r"^\d+:\s+", r_str):
                            saw_bt_sym = True
                        elif saw_bt_sym and r_str.startswith("at "):
                            rust_frame_lines.append(r_ln)
            cand_locs = (
                differential_testing.extract_candidate_locations_from_output(
                    tree_root, copy_root, "\n".join(rust_frame_lines), plan=plan, language=self.language
                )
                if (failed_names and rust_frame_lines)
                else []
            )
            mhints = (
                differential_testing.extract_mismatch_hints_from_output(raw_diag)
                if (failed_names or rc not in (0, None))
                else []
            )
            ro_step_idx: int | None = None
            orig_out_hint = ""
            cand_out_hint = ""
            if failed_names or rc not in (0, None):
                m_rs = re.search(
                    r"(?:Reference|Return|Metadata|Mutation|Exception|State)MismatchError\s*\[ro_step=(\d+)\]",
                    raw_diag,
                )
                if m_rs:
                    ro_step_idx = int(m_rs.group(1))
                m_rs_om = re.search(
                    r"ExceptionMismatchError\s*\[ro_step=(\d+)\]:\s*outcome mismatch\s*\(original=(returned|panicked),\s*candidate=(returned|panicked)\)",
                    raw_diag,
                )
                if m_rs_om:
                    ro_step_idx = int(m_rs_om.group(1))
                    rs_orig, rs_cand = m_rs_om.group(2), m_rs_om.group(3)
                    if rs_orig == "panicked":
                        orig_out_hint = "panicked"
                    if rs_cand == "panicked":
                        cand_out_hint = "panicked"
                    elif rs_orig == "panicked" and rs_cand == "returned":
                        cand_out_hint = "returned without panic"
                elif (
                    "ReturnMismatchError" in error_types
                    and "ExceptionMismatchError" not in error_types
                ):
                    m_var = re.search(
                        r"ReturnMismatchError\s*\[ro_step=(\d+)\]\[ro_variant=(Ok|Err|Some|None)/(Ok|Err|Some|None)\]:\s*return value mismatch",
                        raw_diag,
                    )
                    if m_var:
                        ro_step_idx = int(m_var.group(1))
                        orig_out_hint = f"returned {m_var.group(2)}"
                        cand_out_hint = f"returned {m_var.group(3)}"
                elif "Panic" in error_types and not any(m in error_types for m in ref_oracle_multilang.STANDARD_MISMATCH_ERRORS):
                    cand_out_hint = "panicked"
            return {
                "exit_code": rc,
                "timed_out": False,
                "total": len(passed_names) + len(failed_names) + len(ignored_names),
                "passed": len(passed_names),
                "failed": len(failed_names),
                "skipped": len(ignored_names),
                "passed_names": sorted(passed_names),
                "failed_names": sorted(failed_names),
                "error_types": error_types,
                **({"failing_fuzz_seeds": fseeds} if fseeds else {}),
                **({"candidate_locations": cand_locs} if cand_locs else {}),
                **({"mismatch_hints": mhints} if mhints else {}),
                **({"failing_ro_step": ro_step_idx} if ro_step_idx is not None else {}),
                **({"original_outcome_hint": orig_out_hint} if orig_out_hint else {}),
                **({"candidate_outcome_hint": cand_out_hint} if cand_out_hint else {}),
            }
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)

    def run_batch(
        self,
        tree_root: Path,
        entries: list[tuple[str, str]],
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
    ) -> tuple[bool, dict[str, dict]]:
        cargo_bin, base_env, shell_meta = _resolve_authorized_rust_cargo(plan)
        if not cargo_bin or not entries or not (Path(tree_root) / "Cargo.toml").is_file():
            return False, {}
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        tmp_base, copy_root = differential_testing._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            harness_dir, _ = _prepare_rust_harness(copy_root, shell_meta)
            if harness_dir is not None:
                batch_file = harness_dir / "tests" / "diff_ratchet_batch.rs"
            else:
                tests_dir = copy_root / "tests"
                tests_dir.mkdir(parents=True, exist_ok=True)
                batch_file = tests_dir / "diff_ratchet_batch.rs"
            mod_to_id: dict[str, str] = {}
            blocks: list[str] = []
            for idx, (eid, code) in enumerate(entries):
                mod_name = f"diff_r_{idx:03d}"
                mod_to_id[mod_name] = eid
                blocks.append(f"mod {mod_name} {{\n{code}\n}}\n")
            batch_file.write_text("\n".join(blocks), encoding="utf-8")
            cargo_env = _build_rust_sandbox_env(cargo_bin, base_env, copy_root)
            argv = [cargo_bin, "test"]
            if str(cargo_env.get("CARGO_NET_OFFLINE", "")).lower() in ("1", "true", "yes"):
                argv.append("--offline")
            if harness_dir is not None:
                argv.extend(["--manifest-path", ".nanolize_diff_harness/Cargo.toml"])
            argv.extend(["--test", "diff_ratchet_batch", "--", "--test-threads=1", "--color=never"])
            res = _run_in_diff_sandbox(
                copy_root,
                argv,
                name="diff-rust-ratchet-batch",
                env=cargo_env,
                timeout=min(max(90, 20 * len(entries)), 180),
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if res.get("timed_out"):
                return True, {}
            rc = res.get("exit_code")
            out = str(res.get("stdout") or "")
            mapped: dict[str, dict] = {
                eid: {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "error_types": []}
                for eid in mod_to_id.values()
            }
            for line in out.splitlines():
                m = re.match(r"^test\s+(diff_r_\d{3})::(\S+)\s+\.\.\.\s+(ok|FAILED|ignored)$", line)
                if not m:
                    continue
                eid = mod_to_id.get(m.group(1))
                if eid is None:
                    continue
                case_name = m.group(2)
                st = m.group(3)
                if (
                    case_name == "zzzzzz_ro_verify_complete" or case_name.endswith("::zzzzzz_ro_verify_complete")
                ) and st != "FAILED":
                    continue
                b = mapped[eid]
                b["total"] += 1
                if st == "ok":
                    b["passed"] += 1
                elif st == "FAILED":
                    b["failed"] += 1
                    b["error_types"] = ["TestFailure"]
                else:
                    b["skipped"] += 1
            if rc != 0 and not any(b["failed"] > 0 for b in mapped.values()):
                return False, {}
            return False, mapped
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)


# ---------------------------------------------------------------------------
# 5. C / C++ / CUDA Adapter (anti-macro-bypass gate + build-aware compiled runner)
# ---------------------------------------------------------------------------

_CPP_HEADER_EXTS = (".h", ".hpp", ".hh", ".hxx", ".cuh")
_CPP_PUBLIC_DECL_RE = re.compile(r"^\s*(?:class|struct)\s+([A-Za-z_][A-Za-z0-9_]*)\b", re.M)
_CPP_HEADER_FUNC_RE = re.compile(
    r"^\s*(?:[A-Za-z_][A-Za-z0-9_*\s]{1,64}?)\b([A-Za-z][A-Za-z0-9_]{2,})\s*\([^;{}]*\)\s*;",
    re.M,
)
_CPP_NON_DECL_NAMES = frozenset({
    "if", "for", "while", "switch", "return", "sizeof", "alignof", "typedef", "static_assert", "defined",
})
_CPP_SKIP_LIB_DIRS = frozenset({
    ".git", "build", "target", "dist", "test", "tests", "example", "examples",
    "bench", "benchmark", "benchmarks", "programs", "fuzz", "ossfuzz", ".nanolize_diff_probe",
})


def _extract_cpp_header_symbols(stripped_hdr: str) -> set[str]:
    syms = set(_CPP_PUBLIC_DECL_RE.findall(stripped_hdr))
    for fn_name in _CPP_HEADER_FUNC_RE.findall(stripped_hdr):
        if fn_name not in _CPP_NON_DECL_NAMES and not fn_name.startswith("_"):
            syms.add(fn_name)
    return syms


def _resolve_cpp_toolchain(plan: dict | None) -> tuple[str | None, str | None, str | None, dict]:
    """Resolve authorized ``(cxx, cc, ar, base_env)`` honoring ``chk["env"]["CXX"|"CC"|"AR"]`` first."""
    manifest = plan.get("manifest") if isinstance(plan, dict) else None
    checks = manifest.get("checks") if isinstance(manifest, dict) else None
    env_cxx: str | None = None
    env_cc: str | None = None
    env_ar: str | None = None
    env_base: dict = {}

    def _resolve_in_chk(raw_cmd: str, chk: dict) -> str | None:
        tok = raw_cmd.strip().split()[0] if raw_cmd and raw_cmd.strip() else ""
        if not tok:
            return None
        tp = Path(tok)
        if tp.is_absolute() and tp.is_file() and os.access(tp, os.X_OK):
            return str(tp)
        chk_env = dict(chk.get("env") or {})
        search_dirs: list[Path] = []
        argv = chk.get("argv") or []
        if argv and isinstance(argv[0], str):
            ap = Path(argv[0])
            if ap.is_absolute() and ap.parent.is_dir():
                search_dirs.append(ap.parent)
        for pdir in str(chk_env.get("PATH") or "").split(os.pathsep):
            if pdir and Path(pdir).is_dir():
                search_dirs.append(Path(pdir))
        for sdir in search_dirs:
            cand = sdir / tp.name
            if cand.is_file() and os.access(cand, os.X_OK):
                return str(cand)
        return None

    if isinstance(checks, list):
        for chk in checks:
            if not isinstance(chk, dict):
                continue
            cenv = chk.get("env")
            if not isinstance(cenv, dict):
                continue
            if not env_cxx and isinstance(cenv.get("CXX"), str):
                hit = _resolve_in_chk(cenv["CXX"], chk)
                if hit:
                    env_cxx = hit
                    env_base = dict(cenv)
            if not env_cc and isinstance(cenv.get("CC"), str):
                hit = _resolve_in_chk(cenv["CC"], chk)
                if hit:
                    env_cc = hit
                    if not env_base:
                        env_base = dict(cenv)
            if not env_ar and isinstance(cenv.get("AR"), str):
                hit = _resolve_in_chk(cenv["AR"], chk)
                if hit:
                    env_ar = hit

    cxx, base_env = (env_cxx, env_base) if env_cxx else _resolve_authorized_executable(plan, ("g++", "clang++", "c++"))
    cc, cc_env = (env_cc, env_base) if env_cc else _resolve_authorized_executable(plan, ("gcc", "clang", "cc"))
    if not base_env and cc_env:
        base_env = cc_env
    if not cxx and cc:
        for sib_name in ("g++", "clang++", "c++"):
            sib = Path(cc).with_name(sib_name)
            if sib.is_file() and os.access(sib, os.X_OK):
                cxx = str(sib)
                break
    if not cc and cxx:
        for sib_name in ("gcc", "clang", "cc"):
            sib = Path(cxx).with_name(sib_name)
            if sib.is_file() and os.access(sib, os.X_OK):
                cc = str(sib)
                break
    ar_bin = env_ar
    if not ar_bin:
        ar_bin, _ = _resolve_authorized_executable(plan, ("ar", "llvm-ar"))
    if not ar_bin and cxx:
        for sib_name in ("ar", "llvm-ar"):
            sib = Path(cxx).with_name(sib_name)
            if sib.is_file() and os.access(sib, os.X_OK):
                ar_bin = str(sib)
                break
    return cxx, cc, ar_bin, base_env


def _discover_cpp_include_flags(copy_root: Path, plan: dict | None) -> list[str]:
    from . import public_entrypoints

    specs = public_entrypoints.extract_cpp_include_flag_specs(copy_root, plan)
    ep_info = public_entrypoints.resolve_public_entrypoints(copy_root, plan or {}, "cpp")
    if specs:
        explicit_iquote: list[str] = []
        explicit_i: list[str] = []
        explicit_isystem: list[str] = []
        for sp in specs:
            for d in sp["iquote"]:
                if d not in explicit_iquote and (copy_root / d).is_dir():
                    explicit_iquote.append(d)
            for d in sp["I"]:
                if d not in explicit_i and (copy_root / d).is_dir():
                    explicit_i.append(d)
            for d in sp["isystem"]:
                if d not in explicit_isystem and (copy_root / d).is_dir():
                    explicit_isystem.append(d)
        claimed = set(explicit_iquote) | set(explicit_i) | set(explicit_isystem)
        fallback_pub_after: list[str] = []
        for pub_hdr in sorted(ep_info.get("allowed_entrypoints") or ()):
            par = PurePosixPath(pub_hdr).parent.as_posix() or "."
            if par not in claimed and (copy_root / par).is_dir():
                fallback_pub_after.append(par)
                claimed.add(par)
        flags: list[str] = []
        for d in explicit_iquote:
            flags.extend(["-iquote", d])
        for d in explicit_i:
            flags.append(f"-I{d}")
        for d in explicit_isystem:
            flags.extend(["-isystem", d])
        for d in fallback_pub_after:
            flags.extend(["-idirafter", d])
        return flags

    dirs: list[str] = ["."]
    for pub_hdr in sorted(ep_info.get("allowed_entrypoints") or ()):
        par = PurePosixPath(pub_hdr).parent.as_posix()
        if par and par not in dirs and (copy_root / par).is_dir():
            dirs.append(par)
    for std_dir in ("include", "lib", "src"):
        if std_dir not in dirs and (copy_root / std_dir).is_dir():
            dirs.append(std_dir)
    for rel in _plan_kept_files(plan):
        p = PurePosixPath(rel)
        if p.suffix.lower() in _CPP_HEADER_EXTS:
            par = p.parent.as_posix()
            if par and par not in dirs and (copy_root / par).is_dir():
                dirs.append(par)
    for rel_hdr in _walk_repo_files(copy_root, _CPP_SKIP_LIB_DIRS | _COMMON_WALK_SKIP_DIRS, exts=_CPP_HEADER_EXTS):
        par = PurePosixPath(rel_hdr).parent.as_posix()
        if par and par not in dirs:
            dirs.append(par)
        if len(dirs) >= 16:
            break
    return [f"-I{d}" for d in dirs]


def _discover_cpp_library_sources(copy_root: Path, plan: dict | None) -> list[str]:
    src_exts = {".c", ".cpp", ".cc", ".cxx"}
    removed_set = _plan_removed_files(plan)
    kept = [
        f for f in _plan_kept_files(plan)
        if PurePosixPath(f).suffix.lower() in src_exts
        and not (set(PurePosixPath(f).parts) & _CPP_SKIP_LIB_DIRS)
        and (copy_root / f).is_file()
    ]
    candidates = kept if kept else [
        rel
        for rel in _walk_repo_files(copy_root, _CPP_SKIP_LIB_DIRS | _COMMON_WALK_SKIP_DIRS, exts=src_exts)
        if rel not in removed_set
    ]
    filtered: list[str] = []
    for rel in candidates[:256]:
        try:
            raw = (copy_root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        stripped = _strip_c_style_comments(raw, allow_backtick_strings=False, lang="cpp")
        if re.search(r"\bmain\s*\(", stripped):
            continue
        filtered.append(rel)
    return filtered


_CPP_SAN_MULTISECTION_START_RE = re.compile(
    r"^\s*(?:==\d+==\s*(?:ERROR|WARNING):\s*(?:Address|Leak|Memory|HWAddress)Sanitizer:\s+\S"
    r"|WARNING:\s*ThreadSanitizer:\s+\S)"
)
_CPP_SAN_UBSAN_START_RE = re.compile(r"^\s*\S[^\n]*:(?:\d+:){1,2}\s+runtime error:\s+\S")
_CPP_SAN_REPORT_END_RE = re.compile(
    r"^\s*(?:SUMMARY:\s+[A-Za-z]+Sanitizer:\s+\S|==\d+==\s*ABORTING\b|==================\s*$)"
)
_CPP_SAN_ANY_FRAME_RE = re.compile(r"^\s*#(\d+)\s+0x[0-9a-fA-F]+\b")
_CPP_SANITIZER_FRAME_LINE_RE = re.compile(r"^\s*#\d+\s+0x[0-9a-fA-F]+\s+in\s+")


def _extract_cpp_sanitizer_frames(stderr: str) -> str:
    """Extract ``#N 0x... in ...`` unwinder frames strictly within bounded sanitizer diagnostic blocks."""
    if not stderr:
        return ""
    collected: list[str] = []
    block_kind: str | None = None
    expected_idx: int | None = None
    for ln in stderr.splitlines():
        if _CPP_SAN_MULTISECTION_START_RE.match(ln):
            block_kind = "multi"
            expected_idx = 0
            continue
        if _CPP_SAN_UBSAN_START_RE.match(ln):
            block_kind = "ubsan"
            expected_idx = 0
            continue
        if block_kind is None:
            continue
        if _CPP_SAN_REPORT_END_RE.match(ln):
            block_kind = None
            expected_idx = None
            continue
        m_fr = _CPP_SAN_ANY_FRAME_RE.match(ln)
        if m_fr:
            idx = int(m_fr.group(1))
            if expected_idx is None:
                if block_kind == "multi" and idx == 0:
                    expected_idx = 1
                    if _CPP_SANITIZER_FRAME_LINE_RE.match(ln):
                        collected.append(ln)
            elif idx == expected_idx:
                expected_idx = idx + 1
                if _CPP_SANITIZER_FRAME_LINE_RE.match(ln):
                    collected.append(ln)
            elif block_kind == "multi" and idx == 0:
                expected_idx = 1
                if _CPP_SANITIZER_FRAME_LINE_RE.match(ln):
                    collected.append(ln)
            else:
                if block_kind == "ubsan":
                    block_kind = None
                expected_idx = None
            continue
        if block_kind == "ubsan":
            if expected_idx == 0 and re.match(r"^\s*\S[^\n]*:(?:\d+:){1,2}\s+note:\s+\S", ln):
                continue
            block_kind = None
            expected_idx = None
        elif expected_idx is not None and expected_idx > 0:
            expected_idx = None
    return "\n".join(collected)


class CppDifferentialAdapter(DifferentialLanguageAdapter):
    language = languages.CPP
    test_file_suffix = ".cpp"

    def scan_surface_diff(self, original_root: Path, candidate_root: Path, plan: dict) -> dict:
        orig_root, cand_root = Path(original_root), Path(candidate_root)
        diff = _empty_surface_diff()
        f2cap = _file_to_capability(plan)
        default_cap = _default_capability(plan)
        removed_set = _plan_removed_files(plan)
        cpp_walk_skip = _CPP_SKIP_LIB_DIRS | _COMMON_WALK_SKIP_DIRS
        kept_set = {f for f in _plan_kept_files(plan) if PurePosixPath(f).suffix.lower() in _CPP_HEADER_EXTS}
        headers = [
            f for f in _walk_repo_files(orig_root, cpp_walk_skip, exts=_CPP_HEADER_EXTS)
            if f not in removed_set
        ]
        if kept_set:
            headers = [f for f in headers if f in kept_set]
        cap_orig_callables: dict[str, dict[str, tuple[str, int]]] = {}
        cap_cand_callables: dict[str, dict[str, tuple[str, int]]] = {}
        cap_rep_rel: dict[str, str] = {}

        def _merge_cpp(target: dict[str, tuple[str, int]], items: dict[str, tuple[str, int]]) -> None:
            for k, (g, br) in items.items():
                _add_callable_branches(target, k, g, br)

        for rel in headers:
            cap_id = f2cap.get(rel, default_cap)
            orig_src = (orig_root / rel).read_text(encoding="utf-8", errors="replace")
            orig_types = _extract_cpp_header_symbols(_strip_c_style_comments(orig_src, allow_backtick_strings=False, lang="cpp"))
            cand_p = cand_root / rel
            if not cand_p.is_file():
                if orig_types:
                    diff["missing_public_modules"].append({"module": rel, "relpath": rel, "capability": cap_id})
                continue
            cand_src = cand_p.read_text(encoding="utf-8", errors="replace")
            cand_types = _extract_cpp_header_symbols(_strip_c_style_comments(cand_src, allow_backtick_strings=False, lang="cpp"))
            for sym in sorted(orig_types - cand_types):
                diff["missing_public_symbols"].append({
                    "module": rel,
                    "symbol": sym,
                    "qualified": f"{rel}::{sym}",
                    "capability": cap_id,
                })
            cap_rep_rel.setdefault(cap_id, rel)
            _merge_cpp(cap_orig_callables.setdefault(cap_id, {}), _extract_cpp_callables(orig_src))
            _merge_cpp(cap_cand_callables.setdefault(cap_id, {}), _extract_cpp_callables(cand_src))
            clean_rep_types = [
                s for s in orig_types if "DEPRECATE" not in s and not s.endswith("_internal")
            ] or list(orig_types)
            _append_file_semantic_drifts_and_hardcoding(
                diff,
                orig_src,
                cand_src,
                lang="cpp",
                capability=cap_id,
                module=rel,
                relpath=rel,
                sep="::",
                rep_symbol=min(clean_rep_types, default=rel),
            )
        cpp_src_exts = frozenset({".c", ".cpp", ".cc", ".cxx", ".cu"})
        kept_cpp_srcs = {f for f in _plan_kept_files(plan) if PurePosixPath(f).suffix.lower() in cpp_src_exts}
        cpp_srcs = [
            f for f in _walk_repo_files(orig_root, cpp_walk_skip, exts=cpp_src_exts)
            if f not in removed_set and not any(part.lower() in ("test", "tests") for part in PurePosixPath(f).parts)
        ]
        if kept_cpp_srcs:
            cpp_srcs = [f for f in cpp_srcs if f in kept_cpp_srcs]
        for rel in cpp_srcs:
            cap_id = f2cap.get(rel, default_cap)
            cap_rep_rel.setdefault(cap_id, rel)
            orig_s = (orig_root / rel).read_text(encoding="utf-8", errors="replace")
            orig_calls = _extract_cpp_callables(orig_s)
            _merge_cpp(cap_orig_callables.setdefault(cap_id, {}), orig_calls)
            cand_p = cand_root / rel
            if cand_p.is_file():
                cand_s = cand_p.read_text(encoding="utf-8", errors="replace")
                _merge_cpp(cap_cand_callables.setdefault(cap_id, {}), _extract_cpp_callables(cand_s))
                _append_file_semantic_drifts_and_hardcoding(
                    diff,
                    orig_s,
                    cand_s,
                    lang="cpp",
                    capability=cap_id,
                    module=rel,
                    relpath=rel,
                    sep="::",
                    rep_symbol=min(orig_calls, default=rel),
                )
        all_cpp_exts = cpp_src_exts | set(_CPP_HEADER_EXTS)
        for rel_c in _walk_repo_files(cand_root, cpp_walk_skip, exts=all_cpp_exts):
            if any(part.lower() in ("test", "tests") for part in PurePosixPath(rel_c).parts):
                continue
            if rel_c in headers or rel_c in cpp_srcs or rel_c in removed_set:
                continue
            cap_id = f2cap.get(rel_c, default_cap)
            if cap_id in cap_orig_callables:
                _merge_cpp(
                    cap_cand_callables.setdefault(cap_id, {}),
                    _extract_cpp_callables((cand_root / rel_c).read_text(encoding="utf-8", errors="replace")),
                )
        for cap_id in sorted(cap_orig_callables):
            _append_callable_branch_reductions(
                diff,
                cap_orig_callables[cap_id],
                cap_cand_callables.get(cap_id) or {},
                capability=cap_id,
                module="",
                relpath=cap_rep_rel.get(cap_id, ""),
                sep="::",
            )
        diff["counts"] = {k: len(diff[k]) for k in diff["counts"]}
        return diff

    def veto_and_salvage(
        self,
        test_code: str,
        excluded_prefixes: set[str],
        excluded_symbols: dict[str, set[str]] | None = None,
        *,
        twin_oracle_mode: str = "auto",
        allow_sealed: bool | None = None,
        allow_fuzz: bool | None = None,
    ) -> tuple[str | None, list[str], list[str]]:
        if not isinstance(test_code, str) or not test_code.strip():
            return None, [], ["empty_test_code"]
        eff_allow_sealed = (twin_oracle_mode != "on") if allow_sealed is None else bool(allow_sealed)
        stripped = _strip_c_style_comments(test_code, allow_backtick_strings=False, lang="cpp")
        masked = _strip_c_style_comments(test_code, allow_backtick_strings=False, lang="cpp", mask_literals=True)
        reasons: list[str] = []
        uses_ref = ref_oracle_multilang.uses_ref_oracle("cpp", stripped)
        has_ref_assert = bool(uses_ref and ref_oracle_multilang.has_ref_oracle_assertion("cpp", masked, assume_imported=True))

        def add(r: str):
            if r not in reasons:
                reasons.append(r)

        if allow_fuzz is False and ref_oracle_multilang.uses_ref_oracle_fuzz("cpp", stripped):
            add("fuzz_tool_disabled")

        if not eff_allow_sealed and re.search(
            r"\b(?:RO_SEALED_STEPS|RO_CURSORS|RoSealedStep|zzzzzz_ro_verify_complete)\b|\bverify_complete\s*\(",
            masked,
        ):
            add("reserved_oracle_identifier")

        if uses_ref and twin_oracle_mode == "off":
            add("forbidden_import:ref_oracle")

        if re.search(r"#\s*define\s+(?:private\s+public|protected\s+public|class\s+struct)\b", stripped):
            add("forbidden_macro_visibility_bypass")
        if re.search(r"\b(?:system|popen|execv|execve|execl|fork)\s*\(", masked):
            add("forbidden_os_call")
        has_posix_open = any(
            not m_op.group(1)
            for m_op in re.finditer(
                r"(?:(\b(?:int|void|bool|char|long|auto|virtual|inline|static)\s+)|(?<![A-Za-z0-9_.:>]))(?:::)?open\s*\([^;\n)]*,",
                masked,
            )
        )
        if has_posix_open or re.search(
            r"#\s*include\s*[<\"](?:fcntl\.h|sys/file\.h)[>\"]"
            r"|\b(?:std::)?(?:ifstream|fstream|fopen|freopen)\s*[\(\{]"
            r"|\b(?:std::)?(?:ifstream|fstream)\s+[A-Za-z_][A-Za-z0-9_]*\s*[\(\{=]"
            r"|(?<![A-Za-z0-9_])::open\s*\(",
            stripped,
        ):
            add("source_file_read")
        for ex in (excluded_prefixes or ()):
            if re.search(rf'#\s*include\s*[<"][^>"]*{re.escape(ex)}[^>"]*[>"]', stripped):
                add(f"excluded_capability_import:{ex}")
        has_c_assert = bool(re.search(r"\b(?:assert|(?:EXPECT|ASSERT)_[A-Z0-9_]+|CHECK)\s*\(", masked))
        has_sealed = bool(eff_allow_sealed and re.search(r"\bRO_SEALED_STEPS\b", masked))
        if not has_c_assert and not has_ref_assert and not has_sealed:
            add("missing_assertion")
        elif twin_oracle_mode == "on" and not has_ref_assert and not has_sealed:
            add("reference_oracle_required")
        if reasons:
            return None, [], reasons
        return test_code, [], []

    def sanitize_error_type(self, raw_error: object) -> str:
        if not isinstance(raw_error, str):
            return ""
        cand = raw_error.strip().split(":", 1)[0].strip()
        return cand if cand in CPP_ALLOWED_ERRORS else ("TestFailure" if cand else "")

    def target_runtime_hint(self, plan: dict, policy: dict) -> str | None:
        cxx, cc, _, _ = _resolve_cpp_toolchain(plan)
        return cxx or cc

    def _compile_library_objects(
        self,
        copy_root: Path,
        *,
        cxx: str,
        cc: str | None,
        ar_bin: str | None,
        inc_dirs: list[str],
        base_env: dict,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        tree_key: str,
        dependency_dirs: Any,
        manifest: Any,
        deadline: float | None,
    ) -> list[str]:
        lib_srcs = _discover_cpp_library_sources(copy_root, plan)
        if not lib_srcs:
            return []
        hdr_hasher = hashlib.sha256(str(tree_key).encode("utf-8", errors="replace"))
        for rel_hdr in _walk_repo_files(copy_root, _CPP_SKIP_LIB_DIRS | _COMMON_WALK_SKIP_DIRS, exts=_CPP_HEADER_EXTS):
            try:
                hdr_hasher.update(rel_hdr.encode("utf-8", errors="replace"))
                hdr_hasher.update(b"\x00")
                hdr_hasher.update((copy_root / rel_hdr).read_bytes())
            except OSError:
                pass
        cache_dir = Path(scratch_dir) / ".cpp_obj_cache" / hdr_hasher.hexdigest()[:24]
        cache_dir.mkdir(parents=True, exist_ok=True)
        obj_rels: list[str] = []
        probe_obj_dir = copy_root / ".nanolize_diff_probe" / "objs"
        probe_obj_dir.mkdir(parents=True, exist_ok=True)
        debug_map_flags: list[str] = [f"-fdebug-prefix-map={copy_root}=."]
        try:
            resolved_cr = copy_root.resolve()
            if str(resolved_cr) != str(copy_root):
                debug_map_flags.append(f"-fdebug-prefix-map={resolved_cr}=.")
        except OSError:
            pass
        for idx, rel_tu in enumerate(lib_srcs):
            try:
                tu_digest = hashlib.sha256((copy_root / rel_tu).read_bytes()).hexdigest()[:16]
            except OSError:
                tu_digest = "0" * 16
            obj_name = f"tu_{idx:03d}_{_safe_ident(rel_tu)}_{tu_digest}.o"
            cached_obj = cache_dir / obj_name
            dest_rel = f".nanolize_diff_probe/objs/{obj_name}"
            if cached_obj.is_file():
                try:
                    shutil.copy2(cached_obj, copy_root / dest_rel)
                    obj_rels.append(dest_rel)
                    continue
                except OSError:
                    pass
            is_c = rel_tu.lower().endswith(".c")
            if is_c and cc:
                comp_argv = [cc, "-O1", "-g", *debug_map_flags, "-fPIC", *inc_dirs, "-c", rel_tu, "-o", dest_rel]
            elif is_c:
                comp_argv = [cxx, "-x", "c", "-O1", "-g", *debug_map_flags, "-fPIC", *inc_dirs, "-c", rel_tu, "-o", dest_rel]
            else:
                comp_argv = [cxx, "-std=c++17", "-O1", "-g", *debug_map_flags, "-fPIC", *inc_dirs, "-c", rel_tu, "-o", dest_rel]
            cres = _run_in_diff_sandbox(
                copy_root,
                comp_argv,
                name=f"diff-cpp-tu-{idx}",
                env=base_env,
                timeout=45,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if is_c and cc and (cres.get("exit_code") != 0 or not (copy_root / dest_rel).is_file()):
                cres = _run_in_diff_sandbox(
                    copy_root,
                    [cxx, "-x", "c", "-O1", "-g", *debug_map_flags, "-fPIC", *inc_dirs, "-c", rel_tu, "-o", dest_rel],
                    name=f"diff-cpp-tu-fb-{idx}",
                    env=base_env,
                    timeout=45,
                    policy=policy,
                    deadline=deadline,
                    dependency_dirs=dependency_dirs,
                    manifest=manifest,
                )
            if cres.get("exit_code") == 0 and (copy_root / dest_rel).is_file():
                tmp_cached = cache_dir / f".{obj_name}.tmp.{os.getpid()}.{threading.get_ident()}"
                try:
                    shutil.copy2(copy_root / dest_rel, tmp_cached)
                    os.replace(tmp_cached, cached_obj)
                except OSError:
                    try:
                        tmp_cached.unlink(missing_ok=True)
                    except OSError:
                        pass
                obj_rels.append(dest_rel)
        if obj_rels and ar_bin:
            archive_rel = ".nanolize_diff_probe/libnanolize_probe.a"
            ar_res = _run_in_diff_sandbox(
                copy_root,
                [ar_bin, "rcs", archive_rel, *obj_rels],
                name="diff-cpp-archive",
                env=base_env,
                timeout=30,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if ar_res.get("exit_code") == 0 and (copy_root / archive_rel).is_file():
                return [archive_rel]
        return obj_rels

    def run_counterexample(
        self,
        tree_root: Path,
        test_code: str,
        *,
        plan: dict,
        policy: dict,
        scratch_dir: Path,
        prepared: Any = None,
        dependency_dirs: Any = None,
        deadline: float | None = None,
        ref_mode: str | None = None,
        ref_snapshot_out: Path | None = None,
        ref_snapshot_in: Path | None = None,
    ) -> dict:
        cxx, cc, ar_bin, base_env = _resolve_cpp_toolchain(plan)
        if not cxx:
            return {"no_template": True, "exit_code": -1, "timed_out": False, "total": 0, "passed": 0, "failed": 0, "skipped": 0, "error_types": []}
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        tmp_base, copy_root = differential_testing._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            src_rel = ".nanolize_diff_probe/diff_probe.cpp"
            bin_rel = ".nanolize_diff_probe/diff_probe_bin"
            probe_dir = (copy_root / src_rel).parent
            probe_dir.mkdir(parents=True, exist_ok=True)
            (copy_root / src_rel).write_text(test_code, encoding="utf-8")
            run_env = dict(base_env)
            in_snap_rel = ".nanolize_diff_probe/ref_snapshot.json"
            if ref_mode in ("record", "verify", "passthrough"):
                fuzz_cfg = (differential_testing.diff_test_config(policy).get("differential_fuzzing") or differential_testing.DEFAULT_DIFFERENTIAL_FUZZING)
                f_seeds = int(fuzz_cfg.get("max_seeds", differential_testing.DEFAULT_FUZZ_MAX_SEEDS))
                f_budget = float(fuzz_cfg.get("time_budget_seconds", differential_testing.DEFAULT_FUZZ_TIME_BUDGET_SECONDS))
                ref_oracle_multilang.write_live_oracle_files(
                    "cpp", copy_root, probe_dir=probe_dir, fuzz_max_seeds=f_seeds, fuzz_budget_seconds=f_budget
                )
                if ref_mode in ("record", "verify"):
                    run_env["NANOLIZE_REF_MODE"] = ref_mode
                    run_env["NANOLIZE_REF_SNAPSHOT"] = in_snap_rel
                    run_env["NANOLIZE_REF_FUZZ_MAX_SEEDS"] = str(f_seeds)
                    run_env["NANOLIZE_REF_FUZZ_BUDGET_SECONDS"] = str(f_budget)
                if ref_mode == "verify" and ref_snapshot_in is not None and Path(ref_snapshot_in).is_file():
                    shutil.copy2(ref_snapshot_in, copy_root / in_snap_rel)
            inc_dirs = _discover_cpp_include_flags(copy_root, plan)
            inc_dirs.append("-I.nanolize_diff_probe")
            obj_rels = self._compile_library_objects(
                copy_root,
                cxx=cxx,
                cc=cc,
                ar_bin=ar_bin,
                inc_dirs=inc_dirs,
                base_env=base_env,
                plan=plan,
                policy=policy,
                scratch_dir=scratch_dir,
                tree_key=str(Path(tree_root).resolve()),
                dependency_dirs=dependency_dirs,
                manifest=manifest,
                deadline=deadline,
            )
            probe_dbg_flags: list[str] = [f"-fdebug-prefix-map={copy_root}=."]
            try:
                resolved_pcr = copy_root.resolve()
                if str(resolved_pcr) != str(copy_root):
                    probe_dbg_flags.append(f"-fdebug-prefix-map={resolved_pcr}=.")
            except OSError:
                pass
            comp = _run_in_diff_sandbox(
                copy_root,
                [cxx, "-std=c++17", "-g", *probe_dbg_flags, "-pthread", *inc_dirs, src_rel, *obj_rels, "-lm", "-o", bin_rel],
                name="diff-cpp-compile",
                env=base_env,
                timeout=60,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if comp.get("exit_code") != 0 and not comp.get("timed_out") and "pthread" in str(comp.get("stderr") or "").lower():
                comp = _run_in_diff_sandbox(
                    copy_root,
                    [cxx, "-std=c++17", "-g", *probe_dbg_flags, *inc_dirs, src_rel, *obj_rels, "-lm", "-o", bin_rel],
                    name="diff-cpp-compile-nopthread",
                    env=base_env,
                    timeout=60,
                    policy=policy,
                    deadline=deadline,
                    dependency_dirs=dependency_dirs,
                    manifest=manifest,
                )
            if comp.get("timed_out"):
                return {"exit_code": -1, "timed_out": True, "total": 0, "passed": 0, "failed": 0, "skipped": 0, "passed_names": [], "failed_names": [], "error_types": ["Timeout"]}
            if comp.get("exit_code") != 0:
                cerr_txt = str(comp.get("stderr") or "")
                ce_type = "LinkError" if "undefined reference" in cerr_txt.lower() else "CompileError"
                return {
                    "exit_code": comp.get("exit_code"),
                    "timed_out": False,
                    "total": 0,
                    "passed": 0,
                    "failed": 1,
                    "skipped": 0,
                    "passed_names": [],
                    "failed_names": ["compile"],
                    "error_types": [ce_type],
                }
            run = _run_in_diff_sandbox(
                copy_root,
                [f"./{bin_rel}"],
                name="diff-cpp-run",
                env=run_env,
                timeout=30,
                policy=policy,
                deadline=deadline,
                dependency_dirs=dependency_dirs,
                manifest=manifest,
            )
            if ref_mode == "record" and ref_snapshot_out is not None and (copy_root / in_snap_rel).is_file():
                Path(ref_snapshot_out).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy_root / in_snap_rel, ref_snapshot_out)
            if run.get("timed_out"):
                return {"exit_code": -1, "timed_out": True, "total": 0, "passed": 0, "failed": 0, "skipped": 0, "passed_names": [], "failed_names": [], "error_types": ["Timeout"]}
            rc = run.get("exit_code")
            if rc == 0:
                return {"exit_code": 0, "timed_out": False, "total": 1, "passed": 1, "failed": 0, "skipped": 0, "passed_names": ["main"], "failed_names": [], "error_types": []}
            err_txt = str(run.get("stderr") or "") + "\n" + str(run.get("stdout") or "")
            mismatches = [m for m in ref_oracle_multilang.STANDARD_MISMATCH_ERRORS if m != "ReferenceMismatchError" and m in err_txt]
            if not mismatches and "ReferenceMismatchError" in err_txt:
                mismatches = ["ReferenceMismatchError"]
            if mismatches:
                etypes = mismatches
            else:
                et = "SegFault" if rc in (-11, 139) else ("AssertionFailed" if rc in (-6, 134) else "RuntimeError")
                etypes = [et]
            fseeds = ref_oracle_multilang.extract_failing_fuzz_seeds(err_txt)
            cpp_stderr = str(run.get("stderr") or "")
            cpp_san_frames = _extract_cpp_sanitizer_frames(cpp_stderr)
            cand_locs = (
                differential_testing.extract_candidate_locations_from_output(
                    tree_root, copy_root, cpp_san_frames, plan=plan, language=self.language
                )
                if cpp_san_frames
                else []
            )
            if (
                not cand_locs
                and rc in (-11, 139, -6, 134, -8, 136)
                and "__RO_CRASH_BT_BEGIN__" in cpp_stderr
                and (copy_root / bin_rel).is_file()
            ):
                addr2line_bin = shutil.which("addr2line") or ("/usr/bin/addr2line" if Path("/usr/bin/addr2line").is_file() else "")
                bt_blocks = re.findall(
                    r"__RO_CRASH_BT_BEGIN__\r?\n(.*?)\r?\n__RO_CRASH_BT_END__",
                    cpp_stderr,
                    flags=re.S,
                )
                for bt_block in reversed(bt_blocks):
                    rel_offs = [
                        f"0x{m_o.group(1)}"
                        for bt_ln in bt_block.splitlines()
                        if "diff_probe_bin(" in bt_ln
                        for m_o in [re.search(r"\(\+0x([0-9a-fA-F]{1,16})\)", bt_ln)]
                        if m_o
                    ][:16]
                    if not (rel_offs and addr2line_bin):
                        continue
                    a2l = _run_in_diff_sandbox(
                        copy_root,
                        [addr2line_bin, "-e", bin_rel, *rel_offs],
                        name="diff-cpp-addr2line",
                        env=base_env,
                        timeout=5,
                        policy=policy,
                        deadline=deadline,
                        dependency_dirs=dependency_dirs,
                        manifest=manifest,
                    )
                    a2l_out = str(a2l.get("stdout") or "")
                    if a2l.get("exit_code") == 0 and a2l_out:
                        synth_frames = "\n".join(
                            f"    #{idx_a} 0x0 in fn {ln_a.split(' (discriminator', 1)[0].strip()}"
                            for idx_a, ln_a in enumerate(a2l_out.splitlines())
                            if ":" in ln_a and not ln_a.strip().startswith("?")
                        )
                        if synth_frames:
                            cand_locs = differential_testing.extract_candidate_locations_from_output(
                                tree_root, copy_root, synth_frames, plan=plan, language=self.language
                            )
                            if cand_locs:
                                break
            mhints = differential_testing.extract_mismatch_hints_from_output(err_txt)
            ro_step_idx: int | None = None
            cand_raised_type = ""
            orig_out_hint = ""
            cand_out_hint = ""
            m_rs = re.search(
                r"(?:Reference|Return|Metadata|Mutation|Exception|State)MismatchError\s*\[[^\r\n]*\]:\s*\[ro_step=(\d+)\]",
                err_txt,
            )
            if m_rs:
                ro_step_idx = int(m_rs.group(1))
            m_ce = re.search(
                r"ExceptionMismatchError\s*\[[^\r\n]*\]:\s*\[ro_step=\d+\][^\r\n]*?\(cand_exc=([A-Za-z_][A-Za-z0-9_]{0,63})\)",
                err_txt,
            )
            if m_ce:
                cand_raised_type = m_ce.group(1)
            m_cpp_om = re.search(
                r"ExceptionMismatchError\s*\[[^\r\n]*\]:\s*\[ro_step=(\d+)\]\s+outcome mismatch\s*\(original=(returned|threw),\s*candidate=(returned|threw)\)",
                err_txt,
            )
            if m_cpp_om:
                ro_step_idx = int(m_cpp_om.group(1))
                if m_cpp_om.group(2) == "threw" and m_cpp_om.group(3) == "returned":
                    orig_out_hint = "threw exception"
                    cand_out_hint = "returned without throwing"
                elif m_cpp_om.group(3) == "threw":
                    cand_out_hint = f"threw {cand_raised_type}" if cand_raised_type else "threw exception"
            elif (
                ("ReturnMismatchError" in etypes or "MetadataMismatchError" in etypes)
                and "ExceptionMismatchError" not in etypes
            ):
                m_ptr = re.search(
                    r"(?:Return|Metadata)MismatchError\s*\[[^\r\n]*\]:\s*\[ro_step=(\d+)\]\s+return (?:value|metadata) mismatch\s+\[ro_ptr original=(pointer|nullptr|optional|nullopt|string),\s*candidate=(pointer|nullptr|optional|nullopt|string)\]",
                    err_txt,
                )
                if m_ptr:
                    ro_step_idx = int(m_ptr.group(1))
                    orig_out_hint = f"returned {m_ptr.group(2)}"
                    cand_out_hint = f"returned {m_ptr.group(3)}"
            elif not mismatches:
                if rc in (-11, 139):
                    cand_out_hint = "crashed SegFault"
                elif rc in (-6, 134):
                    cand_out_hint = "crashed AssertionFailed"
                elif rc in (-8, 136):
                    cand_out_hint = "crashed FloatingPointError"
            return {
                "exit_code": rc,
                "timed_out": False,
                "total": 1,
                "passed": 0,
                "failed": 1,
                "skipped": 0,
                "passed_names": [],
                "failed_names": ["main"],
                "error_types": etypes,
                **({"failing_fuzz_seeds": fseeds} if fseeds else {}),
                **({"candidate_locations": cand_locs} if cand_locs else {}),
                **({"mismatch_hints": mhints} if mhints else {}),
                **({"failing_ro_step": ro_step_idx} if ro_step_idx is not None else {}),
                **({"candidate_raised_type": cand_raised_type} if cand_raised_type else {}),
                **({"original_outcome_hint": orig_out_hint} if orig_out_hint else {}),
                **({"candidate_outcome_hint": cand_out_hint} if cand_out_hint else {}),
            }
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)


ADAPTER_REGISTRY: dict[str, type[DifferentialLanguageAdapter]] = {
    languages.PYTHON: PythonDifferentialAdapter,
    languages.NODE: NodeTSDifferentialAdapter,
    languages.GO: GoDifferentialAdapter,
    languages.RUST: RustDifferentialAdapter,
    languages.CPP: CppDifferentialAdapter,
}


def find_nonpython_symbol_span(file_path: Path, symbol_tail: str, language: str) -> tuple[int, int] | None:
    """Locate ``(start_line, end_line)`` of ``symbol_tail`` in a candidate JS/TS, Go, Rust, or C/C++ file."""
    if not symbol_tail or not file_path.is_file():
        return None
    try:
        raw = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    lines = raw.splitlines()
    total_lines = len(lines)
    if total_lines <= 0:
        return None
    masked = _strip_c_style_comments(
        raw,
        allow_backtick_strings=(language in ("node", "go")),
        lang=language,
        mask_literals=True,
        preserve_offsets=True,
    )
    if language == "rust":
        masked = _mask_rust_cfg_test_blocks(masked)

    def _to_span(start_off: int, end_off: int) -> tuple[int, int]:
        s_ln = max(1, min(total_lines, raw.count("\n", 0, max(0, start_off)) + 1))
        e_ln = max(s_ln, min(total_lines, raw.count("\n", 0, max(start_off, end_off)) + 1))
        return s_ln, e_ln

    def _brace_span(start_off: int, search_from: int) -> tuple[int, int] | None:
        b_open = masked.find("{", search_from)
        semi = masked.find(";", search_from)
        if b_open == -1 or (semi != -1 and semi < b_open):
            if semi != -1:
                return _to_span(start_off, semi)
            return None
        b_close = _find_matching_delim(masked, b_open, "{", "}")
        return _to_span(start_off, b_close if b_close != -1 else b_open)

    if language == "node":
        n_len = len(masked)

        def _js_class_span(start_off: int, after_name: int) -> tuple[int, int] | None:
            idx = after_name
            while idx < n_len:
                ch = masked[idx]
                if ch == "<":
                    end_g = _find_matching_delim(masked, idx, "<", ">")
                    idx = (end_g + 1) if end_g != -1 else (idx + 1)
                    continue
                if ch == "{":
                    b_close = _find_matching_delim(masked, idx, "{", "}")
                    return _to_span(start_off, b_close if b_close != -1 else idx)
                if ch == ";":
                    return None
                idx += 1
            return None

        def _js_callable_after_params(start_off: int, open_p: int) -> tuple[int, int] | None:
            close_p = _find_matching_delim(masked, open_p, "(", ")")
            if close_p == -1:
                return None
            b_open = _find_js_body_brace(masked, close_p + 1)
            if b_open != -1:
                b_close = _find_matching_delim(masked, b_open, "{", "}")
                return _to_span(start_off, b_close if b_close != -1 else b_open)
            # Arrow function with optional TS return type `: Ret => expr | { ... }`
            idx = _skip_ws(masked, close_p + 1)
            while idx < n_len and masked[idx] != ";":
                if masked[idx] == "=" and idx + 1 < n_len and masked[idx + 1] == ">":
                    rhs = _skip_ws(masked, idx + 2)
                    if rhs < n_len and masked[rhs] == "{":
                        b_close = _find_matching_delim(masked, rhs, "{", "}")
                        return _to_span(start_off, b_close if b_close != -1 else rhs)
                    return _to_span(start_off, _scan_js_expr_arrow_end(masked, rhs))
                if masked[idx] in ("(", "{", "[", "<"):
                    pairs = {"(": ")", "{": "}", "[": "]", "<": ">"}
                    end_d = _find_matching_delim(masked, idx, masked[idx], pairs[masked[idx]])
                    if end_d == -1:
                        break
                    idx = end_d + 1
                    continue
                idx += 1
            return None

        if "." in symbol_tail:
            cls_name, meth_name = symbol_tail.split(".", 1)
            m_cls = re.search(rf"\bclass\s+{re.escape(cls_name)}\b", masked)
            if m_cls:
                cls_sp = _js_class_span(m_cls.start(), m_cls.end())
                c_open = -1
                idx_c = m_cls.end()
                while idx_c < n_len and masked[idx_c] != ";":
                    if masked[idx_c] == "<":
                        end_g = _find_matching_delim(masked, idx_c, "<", ">")
                        idx_c = (end_g + 1) if end_g != -1 else (idx_c + 1)
                        continue
                    if masked[idx_c] == "{":
                        c_open = idx_c
                        break
                    idx_c += 1
                c_close = _find_matching_delim(masked, c_open, "{", "}") if c_open != -1 else -1
                if c_open != -1 and c_close != -1:
                    c_body = masked[c_open + 1 : c_close]
                    for m_m in re.finditer(
                        rf"(?:(?:public|static|readonly|override|async|get|set)\s+)*\b{re.escape(meth_name)}\s*(?:<[^>{{;]*>)?\s*\(",
                        c_body,
                    ):
                        open_p = m_m.end() - 1
                        close_p = _find_matching_delim(c_body, open_p, "(", ")")
                        if close_p != -1:
                            b_open = _find_js_body_brace(c_body, close_p + 1)
                            if b_open != -1:
                                b_close = _find_matching_delim(c_body, b_open, "{", "}")
                                abs_start = c_open + 1 + m_m.start()
                                abs_end = c_open + 1 + (b_close if b_close != -1 else b_open)
                                return _to_span(abs_start, abs_end)
                    return cls_sp
        m_cls_top = re.search(
            rf"\b(?:export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+{re.escape(symbol_tail)}\b",
            masked,
        )
        if m_cls_top:
            sp_c = _js_class_span(m_cls_top.start(), m_cls_top.end())
            if sp_c is not None:
                return sp_c
        for m_fn in re.finditer(
            rf"\b(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s*\*?\s*{re.escape(symbol_tail)}\b",
            masked,
        ):
            idx_f = _skip_ws(masked, m_fn.end())
            if idx_f < n_len and masked[idx_f] == "<":
                end_g = _find_matching_delim(masked, idx_f, "<", ">")
                idx_f = _skip_ws(masked, end_g + 1) if end_g != -1 else n_len
            if idx_f < n_len and masked[idx_f] == "(":
                sp_f = _js_callable_after_params(m_fn.start(), idx_f)
                if sp_f is not None:
                    return sp_f
        for pat_var in (
            rf"\b(?:export\s+)?(?:const|let|var)\s+{re.escape(symbol_tail)}\b",
            rf"\b(?:module\.)?exports\.{re.escape(symbol_tail)}\b",
        ):
            for m_v in re.finditer(pat_var, masked):
                idx_eq = _skip_ws(masked, m_v.end())
                # Skip optional TS variable type annotation `: Type` before `=` (without matching `=>`).
                if idx_eq < n_len and masked[idx_eq] == ":":
                    idx_eq += 1
                    while idx_eq < n_len and masked[idx_eq] != ";":
                        if masked[idx_eq] == "=" and (idx_eq + 1 >= n_len or masked[idx_eq + 1] != ">"):
                            break
                        if masked[idx_eq] == "=" and idx_eq + 1 < n_len and masked[idx_eq + 1] == ">":
                            idx_eq += 2
                            continue
                        if masked[idx_eq] in ("(", "{", "[", "<"):
                            pairs = {"(": ")", "{": "}", "[": "]", "<": ">"}
                            end_d = _find_matching_delim(masked, idx_eq, masked[idx_eq], pairs[masked[idx_eq]])
                            if end_d == -1:
                                break
                            idx_eq = end_d + 1
                            continue
                        idx_eq += 1
                if idx_eq >= n_len or masked[idx_eq] != "=" or (idx_eq + 1 < n_len and masked[idx_eq + 1] in ("=", ">")):
                    continue
                rhs = _skip_ws(masked, idx_eq + 1)
                if masked.startswith("async", rhs) and (rhs + 5 >= n_len or not (masked[rhs + 5].isalnum() or masked[rhs + 5] in "_$")):
                    rhs = _skip_ws(masked, rhs + 5)
                if masked.startswith("function", rhs) and (rhs + 8 >= n_len or not (masked[rhs + 8].isalnum() or masked[rhs + 8] in "_$")):
                    rhs = _skip_ws(masked, rhs + 8)
                    if rhs < n_len and masked[rhs] == "*":
                        rhs = _skip_ws(masked, rhs + 1)
                    while rhs < n_len and (masked[rhs].isalnum() or masked[rhs] in "_$"):
                        rhs += 1
                    rhs = _skip_ws(masked, rhs)
                if rhs < n_len and masked[rhs] == "<":
                    end_g = _find_matching_delim(masked, rhs, "<", ">")
                    if end_g != -1:
                        rhs = _skip_ws(masked, end_g + 1)
                if rhs < n_len and masked[rhs] == "(":
                    sp_v = _js_callable_after_params(m_v.start(), rhs)
                    if sp_v is not None:
                        return sp_v
                sp_b = _brace_span(m_v.start(), rhs)
                if sp_b is not None:
                    return sp_b
                return _to_span(m_v.start(), _scan_js_expr_arrow_end(masked, rhs))
        return None

    if language == "go":
        n_go = len(masked)

        def _find_go_func_body_brace(after_params: int) -> int:
            idx = after_params
            while idx < n_go:
                while idx < n_go and masked[idx] in (" ", "\t", "\r", "*"):
                    idx += 1
                if idx >= n_go or masked[idx] in (";", "\n"):
                    return -1
                ch = masked[idx]
                if ch == "{":
                    return idx
                if ch == "(":
                    end_r = _find_matching_delim(masked, idx, "(", ")")
                    if end_r == -1:
                        return -1
                    idx = end_r + 1
                    continue
                if ch == "[":
                    end_k = _find_matching_delim(masked, idx, "[", "]")
                    if end_k == -1:
                        return -1
                    idx = end_k + 1
                    continue
                m_w = re.match(r"[A-Za-z_][A-Za-z0-9_.]*", masked[idx:])
                if m_w:
                    word = m_w.group(0)
                    idx += len(word)
                    if word in ("struct", "interface"):
                        b_ty = _skip_ws(masked, idx)
                        if b_ty < n_go and masked[b_ty] == "{":
                            end_ty = _find_matching_delim(masked, b_ty, "{", "}")
                            if end_ty == -1:
                                return -1
                            idx = end_ty + 1
                    elif word == "func":
                        p_ty = _skip_ws(masked, idx)
                        if p_ty < n_go and masked[p_ty] == "(":
                            end_fp = _find_matching_delim(masked, p_ty, "(", ")")
                            if end_fp == -1:
                                return -1
                            idx = end_fp + 1
                    continue
                idx += 1
            return -1

        def _go_func_span(start_off: int, open_p: int) -> tuple[int, int] | None:
            close_p = _find_matching_delim(masked, open_p, "(", ")")
            if close_p == -1:
                return None
            b_open = _find_go_func_body_brace(close_p + 1)
            if b_open == -1:
                return None
            b_close = _find_matching_delim(masked, b_open, "{", "}")
            return _to_span(start_off, b_close if b_close != -1 else b_open)

        if "." in symbol_tail:
            tname, mname = symbol_tail.split(".", 1)
            for m in re.finditer(
                rf"\bfunc\s*\([^)]*\*?\b{re.escape(tname)}\b[^)]*\)\s*{re.escape(mname)}\s*(?:\[[^\]]*\])?\s*\(",
                masked,
            ):
                sp = _go_func_span(m.start(), m.end() - 1)
                if sp is not None:
                    return sp
            symbol_tail = tname
        for m in re.finditer(
            rf"\bfunc\s+(?:\([^)]*\)\s*)?{re.escape(symbol_tail)}\s*(?:\[[^\]]*\])?\s*\(",
            masked,
        ):
            sp = _go_func_span(m.start(), m.end() - 1)
            if sp is not None:
                return sp
        m_ty = re.search(rf"\btype\s+{re.escape(symbol_tail)}\b", masked)
        if m_ty:
            sp = _brace_span(m_ty.start(), m_ty.end())
            if sp is not None:
                return sp
            return _to_span(m_ty.start(), m_ty.end())
        return None

    if language == "rust":
        if "::" in symbol_tail:
            tname, mname = symbol_tail.rsplit("::", 1)
            for m_impl in re.finditer(rf"\bimpl\b[^{{;]*\b{re.escape(tname)}\b[^{{;]*\{{", masked):
                i_open = m_impl.end() - 1
                i_close = _find_matching_delim(masked, i_open, "{", "}")
                if i_close != -1:
                    i_body = masked[i_open + 1 : i_close]
                    m_fn = re.search(rf"\bfn\s+{re.escape(mname)}\b", i_body)
                    if m_fn:
                        abs_s = i_open + 1 + m_fn.start()
                        sp = _brace_span(abs_s, i_open + 1 + m_fn.end())
                        if sp is not None:
                            return sp
            m_t = re.search(rf"\b(?:struct|enum|trait|type)\s+{re.escape(tname)}\b", masked)
            if m_t:
                sp = _brace_span(m_t.start(), m_t.end())
                if sp is not None:
                    return sp
            symbol_tail = mname
        for pat in (
            rf"\bfn\s+{re.escape(symbol_tail)}\b",
            rf"\b(?:struct|enum|trait|type|const|static)\s+{re.escape(symbol_tail)}\b",
            rf"\bmacro_rules!\s+{re.escape(symbol_tail)}\b",
        ):
            m = re.search(pat, masked)
            if m:
                sp = _brace_span(m.start(), m.end())
                if sp is not None:
                    return sp
                return _to_span(m.start(), m.end())
        return None

    if language == "cpp":
        cpp_bad_hdr_words = frozenset({
            "if", "else", "while", "for", "switch", "case", "return", "co_return",
            "throw", "catch", "sizeof", "alignof", "typedef",
        })
        n_cpp = len(masked)

        def _find_cpp_func_body_brace(after_params: int) -> int:
            idx = after_params
            in_ctor_init = False
            while idx < n_cpp:
                ch = masked[idx]
                if ch in (" ", "\t", "\r", "\n"):
                    idx += 1
                    continue
                if ch in (";", ")", "=", "?", "+", "/", "%", "|", "!"):
                    return -1
                if ch == "(":
                    end_p = _find_matching_delim(masked, idx, "(", ")")
                    if end_p == -1:
                        return -1
                    idx = end_p + 1
                    continue
                if ch == "[":
                    end_k = _find_matching_delim(masked, idx, "[", "]")
                    if end_k == -1:
                        return -1
                    idx = end_k + 1
                    continue
                if ch == "-" and idx + 1 < n_cpp and masked[idx + 1] == ">":
                    # Trailing return type `-> RetType`
                    idx += 2
                    while idx < n_cpp and masked[idx] not in ("{", ";"):
                        if masked[idx] in ("(", "[", "<"):
                            pairs = {"(": ")", "[": "]", "<": ">"}
                            end_d = _find_matching_delim(masked, idx, masked[idx], pairs[masked[idx]])
                            if end_d == -1:
                                return -1
                            idx = end_d + 1
                            continue
                        if masked[idx] in (")", "=", "?"):
                            return -1
                        idx += 1
                    continue
                if ch in ("<", ">"):
                    return -1
                if ch == ":":
                    if idx + 1 < n_cpp and masked[idx + 1] == ":":
                        idx += 2
                        continue
                    in_ctor_init = True
                    idx += 1
                    continue
                if ch == "{":
                    if in_ctor_init:
                        # Distinguish `: member{1}` brace initializer from function body `{ ... }`:
                        # if an identifier immediately preceded `{`, skip `{...}` if followed by `,` or body `{`.
                        prev = idx - 1
                        while prev >= after_params and masked[prev] in (" ", "\t", "\r", "\n"):
                            prev -= 1
                        if prev >= after_params and (masked[prev].isalnum() or masked[prev] in ("_", ">")):
                            end_init = _find_matching_delim(masked, idx, "{", "}")
                            if end_init != -1:
                                nxt = _skip_ws(masked, end_init + 1)
                                if nxt < n_cpp and masked[nxt] in (",", "{"):
                                    idx = end_init + 1
                                    continue
                    return idx
                idx += 1
            return -1

        candidates = [symbol_tail]
        if "::" in symbol_tail:
            candidates.append(symbol_tail.rsplit("::", 1)[-1])
        for cand_sym in candidates:
            leaf_ident = cand_sym.rsplit("::", 1)[-1].lstrip("~")
            for m in re.finditer(rf"\b{re.escape(cand_sym)}\s*\(", masked):
                # Rewind across optional `Ns::Class::~` qualifier chain before `m.start()`.
                qual_start = m.start()
                while qual_start > 0:
                    k = qual_start - 1
                    while k >= 0 and masked[k] in (" ", "\t"):
                        k -= 1
                    if k >= 0 and masked[k] == "~":
                        qual_start = k
                        continue
                    if k >= 1 and masked[k - 1 : k + 1] == "::":
                        p_end = k - 1
                        while p_end > 0 and masked[p_end - 1] in (" ", "\t"):
                            p_end -= 1
                        p_start = p_end
                        while p_start > 0 and (masked[p_start - 1].isalnum() or masked[p_start - 1] == "_"):
                            p_start -= 1
                        if p_start < p_end:
                            qual_start = p_start
                            continue
                    break
                stmt_start = max(
                    masked.rfind(";", 0, qual_start),
                    masked.rfind("{", 0, qual_start),
                    masked.rfind("}", 0, qual_start),
                ) + 1
                # Discard any preprocessor `#...` lines at the top of `stmt_hdr`.
                raw_hdr = masked[stmt_start:qual_start]
                hdr_lines = [ln for ln in raw_hdr.splitlines() if not ln.lstrip().startswith("#")]
                stmt_hdr = "\n".join(hdr_lines)
                if stmt_hdr.count("(") != stmt_hdr.count(")"):
                    continue
                # Strip balanced `(...)` sub-expressions (e.g. `decltype(sizeof(0))` or `__attribute__((...))`)
                # before checking outer statement keywords so inner type-query expressions are not rejected.
                outer_hdr_parts: list[str] = []
                idx_h = 0
                len_h = len(stmt_hdr)
                while idx_h < len_h:
                    if stmt_hdr[idx_h] == "(":
                        end_hp = _find_matching_delim(stmt_hdr, idx_h, "(", ")")
                        if end_hp == -1:
                            break
                        outer_hdr_parts.append(" ")
                        idx_h = end_hp + 1
                        continue
                    outer_hdr_parts.append(stmt_hdr[idx_h])
                    idx_h += 1
                outer_stmt_hdr = "".join(outer_hdr_parts)
                hdr_words = re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", outer_stmt_hdr)
                if any(w in cpp_bad_hdr_words for w in hdr_words):
                    continue
                hdr_trimmed = stmt_hdr.rstrip()
                if hdr_trimmed.endswith(("=", "+", "-", "/", "%", "!", "~", "?", ",", "|", "^", ".")):
                    continue
                is_ctor_or_dtor = (
                    f"{leaf_ident}::{leaf_ident}" in masked[qual_start : m.end()]
                    or f"~{leaf_ident}" in masked[qual_start : m.end()]
                    or bool(re.search(rf"\b(?:class|struct)\s+{re.escape(leaf_ident)}\b", masked[:stmt_start]))
                )
                if not hdr_trimmed and not is_ctor_or_dtor:
                    continue
                close_p = _find_matching_delim(masked, m.end() - 1, "(", ")")
                if close_p == -1:
                    continue
                b_open = _find_cpp_func_body_brace(close_p + 1)
                if b_open != -1:
                    b_close = _find_matching_delim(masked, b_open, "{", "}")
                    return _to_span(m.start(), b_close if b_close != -1 else b_open)
            m_decl = re.search(rf"\b(?:class|struct|enum)\s+{re.escape(cand_sym)}\b", masked)
            if m_decl:
                sp = _brace_span(m_decl.start(), m_decl.end())
                if sp is not None:
                    return sp
        return None
    return None


def get_adapter(language: str) -> DifferentialLanguageAdapter:
    """Instantiate the registered ``DifferentialLanguageAdapter`` for ``language``."""
    cls = ADAPTER_REGISTRY.get(language)
    if cls is None:
        raise ValueError(f"Unsupported differential language adapter: {language!r}")
    return cls()


_SAFE_CALLABLE_SITE_NAME_RE = re.compile(r"^[A-Za-z_$~][A-Za-z0-9_$~.:]{0,95}$")


def is_rust_test_line(file_path: Path, line_no: int) -> bool:
    """Return True if 1-based ``line_no`` falls inside an inline ``#[cfg(test)]`` or ``#[test]`` item in ``file_path``."""
    if line_no < 1 or not file_path.is_file():
        return False
    try:
        raw = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    total_lines = len(raw.splitlines())
    if total_lines <= 0 or line_no > total_lines:
        return False
    masked = _strip_c_style_comments(
        raw,
        allow_backtick_strings=False,
        lang="rust",
        mask_literals=True,
        preserve_offsets=True,
    )
    spans = _rust_test_item_spans(masked, raw_rs=raw)
    if not spans:
        return False
    import bisect
    line_starts: list[int] = [0]
    for m_nl in re.finditer(r"\n", raw):
        line_starts.append(m_nl.end())
    for start, end in spans:
        if end <= start:
            continue
        s_ln = max(1, min(total_lines, bisect.bisect_right(line_starts, max(0, start))))
        e_ln = max(1, min(total_lines, bisect.bisect_right(line_starts, max(0, end - 1))))
        if s_ln <= line_no <= e_ln:
            return True
    return False


def find_enclosing_callable_at_line(file_path: Path, line_no: int, language: str) -> str:
    """Return the innermost enclosing callable name at 1-based ``line_no`` in a candidate JS/TS, Go, Rust, or C/C++ file."""
    if line_no < 1 or not file_path.is_file() or language not in ("node", "go", "rust", "cpp"):
        return ""
    try:
        raw = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    total_lines = len(raw.splitlines())
    if total_lines <= 0 or line_no > total_lines:
        return ""
    masked = _strip_c_style_comments(
        raw,
        allow_backtick_strings=(language in ("node", "go")),
        lang=language,
        mask_literals=True,
        preserve_offsets=True,
    )
    if language == "rust":
        masked = _mask_rust_cfg_test_blocks(masked)
    elif language == "cpp":
        masked = re.sub(
            r"(?m)^[ \t]*#(?:[^\n\\]|\\(?:\r?\n|.))*",
            lambda m: re.sub(r"[^\n]", " ", m.group(0)),
            masked,
        )

    line_starts: list[int] = [0]
    for m_nl in re.finditer(r"\n", raw):
        line_starts.append(m_nl.end())

    def _off_to_line(off: int) -> int:
        import bisect
        return max(1, min(total_lines, bisect.bisect_right(line_starts, max(0, off))))

    best_span = 10**9
    best_name = ""

    def _record(name: str, start_off: int, end_off: int) -> None:
        nonlocal best_span, best_name
        if not name or not _SAFE_CALLABLE_SITE_NAME_RE.match(name):
            return
        s_ln = _off_to_line(start_off)
        e_ln = _off_to_line(max(start_off, end_off))
        if s_ln <= line_no <= e_ln and (e_ln - s_ln) <= best_span:
            best_span = e_ln - s_ln
            best_name = name

    if language == "node":
        cls_re = re.compile(r"\bclass\s+([A-Za-z_$][A-Za-z0-9_$]*)\b")
        fn_re = re.compile(r"\b(?:async\s+)?function\s*\*?\s*([A-Za-z_$][A-Za-z0-9_$]*)\b")
        var_re = re.compile(
            r"\b(?:(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)|(?:module\.)?exports\.([A-Za-z_$][A-Za-z0-9_$]*))\b"
        )
        js_non_meth = frozenset({"if", "for", "while", "switch", "catch", "function", "return", "typeof", "delete", "await"})
        n = len(masked)

        for mc in cls_re.finditer(masked):
            cname = mc.group(1)
            idx_c = mc.end()
            c_open = -1
            while idx_c < n and masked[idx_c] != ";":
                if masked[idx_c] == "<":
                    eg = _find_matching_delim(masked, idx_c, "<", ">")
                    idx_c = (eg + 1) if eg != -1 else (idx_c + 1)
                    continue
                if masked[idx_c] == "{":
                    c_open = idx_c
                    break
                idx_c += 1
            if c_open == -1:
                continue
            c_close = _find_matching_delim(masked, c_open, "{", "}")
            if c_close == -1 or not (_off_to_line(mc.start()) <= line_no <= _off_to_line(c_close)):
                continue
            i_m = c_open + 1
            d_m = 0
            meth_re = re.compile(
                r"(?:(?:public|private|protected|static|readonly|override|async|get|set)\s+)*([A-Za-z_$#][A-Za-z0-9_$]*)\s*"
            )
            while i_m < c_close:
                ch_m = masked[i_m]
                if ch_m == "{":
                    d_m += 1
                    i_m += 1
                    continue
                if ch_m == "}":
                    d_m = max(0, d_m - 1)
                    i_m += 1
                    continue
                if d_m == 0 and (ch_m.isalpha() or ch_m in "_$#"):
                    mm = meth_re.match(masked, i_m)
                    if mm:
                        mname = mm.group(1).lstrip("#")
                        if mname and mname not in js_non_meth:
                            p_pos = _skip_angle_generics(masked, mm.end())
                            p_pos = _skip_ws(masked, p_pos)
                            if p_pos < c_close and masked[p_pos] == "(":
                                cp = _find_matching_delim(masked, p_pos, "(", ")")
                                if cp != -1:
                                    bo = _find_js_body_brace(masked, cp + 1)
                                    if bo != -1 and bo < c_close:
                                        bc = _find_matching_delim(masked, bo, "{", "}")
                                        if bc != -1:
                                            _record(f"{cname}.{mname}", mm.start(), bc)
                                            i_m = bc + 1
                                            continue
                i_m += 1

        for mf in fn_re.finditer(masked):
            fname = mf.group(1)
            p_pos = _skip_angle_generics(masked, mf.end())
            p_pos = _skip_ws(masked, p_pos)
            if p_pos < n and masked[p_pos] == "(":
                cp = _find_matching_delim(masked, p_pos, "(", ")")
                if cp != -1:
                    bo = _find_js_body_brace(masked, cp + 1)
                    if bo != -1:
                        bc = _find_matching_delim(masked, bo, "{", "}")
                        if bc != -1:
                            _record(fname, mf.start(), bc)

        for mv in var_re.finditer(masked):
            vname = mv.group(1) or mv.group(2)
            idx_eq = _skip_ws(masked, mv.end())
            if idx_eq < n and masked[idx_eq] == ":":
                idx_eq += 1
                while idx_eq < n and masked[idx_eq] != ";":
                    if masked[idx_eq] == "=" and (idx_eq + 1 >= n or masked[idx_eq + 1] != ">"):
                        break
                    if masked[idx_eq] == "=" and idx_eq + 1 < n and masked[idx_eq + 1] == ">":
                        idx_eq += 2
                        continue
                    if masked[idx_eq] in ("(", "{", "[", "<"):
                        pairs = {"(": ")", "{": "}", "[": "]", "<": ">"}
                        ed = _find_matching_delim(masked, idx_eq, masked[idx_eq], pairs[masked[idx_eq]])
                        if ed == -1:
                            break
                        idx_eq = ed + 1
                        continue
                    idx_eq += 1
            if idx_eq >= n or masked[idx_eq] != "=" or (idx_eq + 1 < n and masked[idx_eq + 1] in ("=", ">")):
                continue
            rhs = _skip_ws(masked, idx_eq + 1)
            if masked.startswith("async", rhs) and (rhs + 5 >= n or not (masked[rhs + 5].isalnum() or masked[rhs + 5] in "_$")):
                rhs = _skip_ws(masked, rhs + 5)
            if masked.startswith("function", rhs) and (rhs + 8 >= n or not (masked[rhs + 8].isalnum() or masked[rhs + 8] in "_$")):
                rhs = _skip_ws(masked, rhs + 8)
                if rhs < n and masked[rhs] == "*":
                    rhs = _skip_ws(masked, rhs + 1)
                while rhs < n and (masked[rhs].isalnum() or masked[rhs] in "_$"):
                    rhs += 1
                rhs = _skip_ws(masked, rhs)
            rhs = _skip_angle_generics(masked, rhs)
            rhs = _skip_ws(masked, rhs)
            if rhs < n and masked[rhs] == "(":
                cp = _find_matching_delim(masked, rhs, "(", ")")
                if cp != -1:
                    bo = _find_js_body_brace(masked, cp + 1)
                    if bo != -1:
                        bc = _find_matching_delim(masked, bo, "{", "}")
                        if bc != -1:
                            _record(vname, mv.start(), bc)
                            continue
                    ap = masked.find("=>", cp + 1)
                    sp_semi = masked.find(";", cp + 1)
                    if ap != -1 and (sp_semi == -1 or ap < sp_semi):
                        aa = _skip_ws(masked, ap + 2)
                        if aa < n and masked[aa] == "{":
                            bc = _find_matching_delim(masked, aa, "{", "}")
                            if bc != -1:
                                _record(vname, mv.start(), bc)
                        else:
                            _record(vname, mv.start(), _scan_js_expr_arrow_end(masked, aa))
        return best_name

    if language == "go":
        n = len(masked)
        i = 0
        depth = 0
        while i < n:
            ch = masked[i]
            if ch == "{":
                depth += 1
                i += 1
                continue
            if ch == "}":
                depth = max(0, depth - 1)
                i += 1
                continue
            if (
                depth == 0
                and masked.startswith("func", i)
                and (i == 0 or not (masked[i - 1].isalnum() or masked[i - 1] == "_"))
                and (i + 4 < n and (masked[i + 4].isspace() or masked[i + 4] == "("))
            ):
                pos = _skip_ws(masked, i + 4)
                recv_type = ""
                if pos < n and masked[pos] == "(":
                    r_end = _find_matching_delim(masked, pos, "(", ")")
                    if r_end == -1:
                        i += 4
                        continue
                    recv_text = masked[pos + 1 : r_end].strip()
                    rm = re.search(r"\*?\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:\[[^\]]*\])?\s*$", recv_text)
                    if rm:
                        recv_type = rm.group(1)
                    pos = _skip_ws(masked, r_end + 1)
                nm = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", masked[pos:])
                if nm:
                    fname = nm.group(1)
                    pos = _skip_ws(masked, pos + len(fname))
                    if pos < n and masked[pos] == "[":
                        ge = _find_matching_delim(masked, pos, "[", "]")
                        if ge == -1:
                            i += 4
                            continue
                        pos = _skip_ws(masked, ge + 1)
                    if pos < n and masked[pos] == "(":
                        pe = _find_matching_delim(masked, pos, "(", ")")
                        if pe != -1:
                            scan = pe + 1
                            pdepth = 0
                            bo = -1
                            while scan < n:
                                sc = masked[scan]
                                if sc == "(":
                                    pdepth += 1
                                elif sc == ")":
                                    pdepth = max(0, pdepth - 1)
                                elif pdepth == 0 and sc == "{":
                                    prev_tok = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*$", masked[pe + 1 : scan])
                                    if prev_tok and prev_tok.group(1) in ("struct", "interface"):
                                        ea = _find_matching_delim(masked, scan, "{", "}")
                                        scan = (ea + 1) if ea != -1 else n
                                        continue
                                    bo = scan
                                    break
                                elif pdepth == 0 and sc in ("\n", ";") and masked[pe + 1 : scan].strip() == "":
                                    break
                                scan += 1
                            if bo != -1:
                                bc = _find_matching_delim(masked, bo, "{", "}")
                                if bc != -1:
                                    qname = f"{recv_type}.{fname}" if recv_type else fname
                                    _record(qname, i, bc)
                                    i = bc + 1
                                    continue
            i += 1
        return best_name

    if language == "rust":
        fn_re = re.compile(
            r"(?:pub(?:\s*\([^)]*\))?\s+)?"
            r"(?:(?:async|unsafe|const)\s+)*"
            r"(?:extern(?:\s+\"[^\"]*\")?\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\b"
        )
        impl_re = re.compile(r"(?:unsafe\s+)?impl\b")
        mod_re = re.compile(r"(?:pub(?:\s*\([^)]*\))?\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")

        def _walk_rs(base_off: int, end_off: int, prefix: str) -> None:
            i_r = base_off
            d_r = 0
            while i_r < end_off:
                ch_r = masked[i_r]
                if ch_r == "{":
                    d_r += 1
                    i_r += 1
                    continue
                if ch_r == "}":
                    d_r = max(0, d_r - 1)
                    i_r += 1
                    continue
                if d_r == 0 and ch_r.isalpha() and (i_r == base_off or not (masked[i_r - 1].isalnum() or masked[i_r - 1] == "_")):
                    mm = mod_re.match(masked, i_r, end_off)
                    if mm:
                        ob = mm.end() - 1
                        cb = _find_matching_delim(masked, ob, "{", "}")
                        if cb != -1 and cb <= end_off:
                            sub_p = f"{prefix}::{mm.group(1)}" if prefix else mm.group(1)
                            _walk_rs(ob + 1, cb, sub_p)
                            i_r = cb + 1
                            continue
                    mi = impl_re.match(masked, i_r, end_off)
                    if mi:
                        scan = mi.end()
                        bo = -1
                        while scan < end_off:
                            if masked[scan] == ";":
                                break
                            if masked[scan] == "{":
                                bo = scan
                                break
                            scan += 1
                        if bo != -1:
                            bc = _find_matching_delim(masked, bo, "{", "}")
                            if bc != -1 and bc <= end_off:
                                tname, _ = _extract_rust_impl_target(masked[i_r:bo])
                                sub_p = (f"{prefix}::{tname}" if prefix else tname) if tname else prefix
                                _walk_rs(bo + 1, bc, sub_p or "")
                                i_r = bc + 1
                                continue
                    mf = fn_re.match(masked, i_r, end_off)
                    if mf:
                        fname = mf.group(1)
                        p_pos = _skip_angle_generics(masked, mf.end())
                        p_pos = _skip_ws(masked, p_pos)
                        if p_pos < end_off and masked[p_pos] == "(":
                            pe = _find_matching_delim(masked, p_pos, "(", ")")
                            if pe != -1 and pe < end_off:
                                scan = pe + 1
                                bo = -1
                                while scan < end_off:
                                    if masked[scan] == ";":
                                        break
                                    if masked[scan] == "{":
                                        bo = scan
                                        break
                                    scan += 1
                                if bo != -1:
                                    bc = _find_matching_delim(masked, bo, "{", "}")
                                    if bc != -1 and bc <= end_off:
                                        qname = f"{prefix}::{fname}" if prefix else fname
                                        _record(qname, i_r, bc)
                                        _walk_rs(bo + 1, bc, "")
                                        i_r = bc + 1
                                        continue
                i_r += 1

        _walk_rs(0, len(masked), "")
        return best_name

    if language == "cpp":
        tmpl_re = re.compile(r"template\s*<")
        ns_re = re.compile(r"namespace(?:\s+([A-Za-z_][A-Za-z0-9_:]*))?\s*\{")
        cls_re = re.compile(
            r"(class|struct)\s+(?:alignas\s*\([^)]*\)\s*)*(?:[A-Za-z_][A-Za-z0-9_]*\s+){0,2}?([A-Za-z_][A-Za-z0-9_]*)(?:\s+final)?\s*(?=\{|:)"
        )
        qual_fn_re = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:<[^>{;]*>)?\s*::\s*(~?[A-Za-z_][A-Za-z0-9_]*)\s*\(")
        free_fn_re = re.compile(r"(~?[A-Za-z_][A-Za-z0-9_]*)\s*\(")

        def _walk_cpp(base_off: int, end_off: int, prefix: str, in_class: bool = False) -> None:
            i_c = base_off
            d_c = 0
            while i_c < end_off:
                ch_c = masked[i_c]
                if ch_c == "{":
                    d_c += 1
                    i_c += 1
                    continue
                if ch_c == "}":
                    d_c = max(0, d_c - 1)
                    i_c += 1
                    continue
                if d_c == 0 and (ch_c.isalpha() or ch_c in "_~") and (
                    i_c == base_off or not (masked[i_c - 1].isalnum() or masked[i_c - 1] == "_")
                ):
                    mt = tmpl_re.match(masked, i_c, end_off)
                    if mt:
                        ea = _find_matching_delim(masked, mt.end() - 1, "<", ">")
                        if ea != -1 and ea < end_off:
                            i_c = ea + 1
                            continue
                    mn = ns_re.match(masked, i_c, end_off)
                    if mn:
                        ob = mn.end() - 1
                        cb = _find_matching_delim(masked, ob, "{", "}")
                        if cb != -1 and cb <= end_off:
                            ns_nm = mn.group(1) or ""
                            sub_p = (f"{prefix}::{ns_nm}" if (prefix and ns_nm) else (ns_nm or prefix))
                            _walk_cpp(ob + 1, cb, sub_p, in_class=False)
                            i_c = cb + 1
                            continue
                    mc = cls_re.match(masked, i_c, end_off)
                    if mc:
                        cname = mc.group(2)
                        scan = mc.end()
                        bo = -1
                        while scan < end_off:
                            if masked[scan] == ";":
                                break
                            if masked[scan] == "{":
                                bo = scan
                                break
                            scan += 1
                        if bo != -1:
                            cb = _find_matching_delim(masked, bo, "{", "}")
                            if cb != -1 and cb <= end_off:
                                sub_p = f"{prefix}::{cname}" if prefix else cname
                                _walk_cpp(bo + 1, cb, sub_p, in_class=True)
                                i_c = cb + 1
                                continue
                    mq = qual_fn_re.match(masked, i_c, end_off)
                    if mq:
                        cname, mname = mq.group(1), mq.group(2)
                        if mname.lstrip("~") not in _CPP_NON_FUNC_KEYWORDS:
                            cp = _find_matching_delim(masked, mq.end() - 1, "(", ")")
                            if cp != -1 and cp < end_off:
                                bo = _find_cpp_body_brace(masked, cp + 1)
                                if bo != -1 and bo < end_off:
                                    bc = _find_matching_delim(masked, bo, "{", "}")
                                    if bc != -1 and bc <= end_off:
                                        qname = f"{prefix}::{cname}::{mname}" if prefix else f"{cname}::{mname}"
                                        _record(qname, i_c, bc)
                                        i_c = bc + 1
                                        continue
                    mf = free_fn_re.match(masked, i_c, end_off)
                    if mf:
                        fname = mf.group(1)
                        if fname.lstrip("~") not in _CPP_NON_FUNC_KEYWORDS:
                            raw_prev = masked[base_off:i_c]
                            prev = raw_prev.rstrip()
                            stmt_prefix = raw_prev.rsplit(";", 1)[-1].rsplit("}", 1)[-1]
                            has_ret_type = in_class or bool(
                                re.search(
                                    r"(?:[A-Za-z_][A-Za-z0-9_]*[\s*&:<>]+|(?:decltype|__attribute__|alignas)\s*\([^)]*\)\s*[\s*&]*)\Z",
                                    stmt_prefix,
                                )
                            )
                            if not prev.endswith((".", "->", "::")) and has_ret_type:
                                cp = _find_matching_delim(masked, mf.end() - 1, "(", ")")
                                if cp != -1 and cp < end_off:
                                    bo = _find_cpp_body_brace(masked, cp + 1)
                                    if bo != -1 and bo < end_off:
                                        bc = _find_matching_delim(masked, bo, "{", "}")
                                        if bc != -1 and bc <= end_off:
                                            qname = f"{prefix}::{fname}" if prefix else fname
                                            _record(qname, i_c, bc)
                                            i_c = bc + 1
                                            continue
                i_c += 1

        _walk_cpp(0, len(masked), "", in_class=False)
        return best_name

    return ""


def collect_production_type_identifiers(
    tree_root: Path | None,
    *,
    plan: dict | None = None,
    language: str = "python",
) -> frozenset[str]:
    """Collect type/class/struct/enum/error identifiers declared in production source files under ``tree_root``."""
    if tree_root is None:
        return frozenset()
    root_p = Path(tree_root)
    try:
        if not root_p.is_dir() or root_p.is_symlink():
            return frozenset()
    except OSError:
        return frozenset()
    idx = differential_testing.build_trusted_candidate_source_index(root_p, plan=plan, language=language)
    if not idx:
        return frozenset()
    found: set[str] = set()
    for rel in idx:
        fp = differential_testing._resolve_nonsymlink_under(root_p, rel)
        if fp is None or not fp.is_file():
            continue
        try:
            raw = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if language == "python":
            try:
                tree = ast.parse(raw)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and re.match(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$", node.name):
                    found.add(node.name)
                elif isinstance(node, ast.Assign):
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name) and re.match(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$", tgt.id):
                            if tgt.id.endswith(("Error", "Exception")):
                                found.add(tgt.id)
        elif language == "node":
            masked = _strip_c_style_comments(raw, allow_backtick_strings=True, lang="node", mask_literals=True)
            for m in re.finditer(r"\b(?:class|function)\s+([A-Za-z_$][A-Za-z0-9_$]{0,63})\b", masked):
                found.add(m.group(1))
            for m in re.finditer(r"\b(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]{0,63})\b", masked):
                if m.group(1).endswith(("Error", "Exception")):
                    found.add(m.group(1))
        elif language == "go":
            masked = _strip_c_style_comments(raw, allow_backtick_strings=True, lang="go", mask_literals=True)
            for m in re.finditer(r"\btype\s+([A-Za-z_][A-Za-z0-9_]{0,63})\b", masked):
                found.add(m.group(1))
        elif language == "rust":
            masked = _strip_c_style_comments(raw, allow_backtick_strings=False, lang="rust", mask_literals=True)
            masked = _mask_rust_cfg_test_blocks(masked)
            for m in re.finditer(r"\b(?:struct|enum|union|type)\s+([A-Za-z_][A-Za-z0-9_]{0,63})\b", masked):
                found.add(m.group(1))
        elif language == "cpp":
            masked = _strip_c_style_comments(raw, allow_backtick_strings=False, lang="cpp", mask_literals=True)
            for m in re.finditer(r"\b(?:class|struct|enum|using)\s+([A-Za-z_][A-Za-z0-9_]{0,63})\b", masked):
                found.add(m.group(1))
    return frozenset(found)
