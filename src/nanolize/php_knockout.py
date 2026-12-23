# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Function and method knockouts for PHP source files.

Rewrites concrete PHP function bodies (functions, methods, closures, and PHP 8.0+ arrow
functions) so that every call throws ``\\Error('nanolize knockout')`` unless marked top-level
project or test file loading is active (``$GLOBALS['__nanolize_knockout_load']``).

Every injection stays on the opening line of its body (or wraps an arrow expression in place), so
original line numbers, return types, ``declare(strict_types=1)``, namespaces, generators
(``yield``), and return-by-reference declarations stay syntactically valid.
"""
from __future__ import annotations

import bisect
import re

from . import ecosystems

KNOCKED = "nanolize knockout"
SUFFIXES = (".php",)
NO_CASES = "no_cases"
UNREAD = "cannot be read"
UNWRITTEN = "could not be rewritten"
UNDECIDED = "undecided"
MAX_UNREPLACED = 12
LOAD_GLOBAL = "__nanolize_knockout_load"

_GUARDED_STMT = f" if (empty($GLOBALS['{LOAD_GLOBAL}'])) {{ throw new \\Error('{KNOCKED}'); }}"
_PLAIN_STMT = f" throw new \\Error('{KNOCKED}');"
_GUARDED_ARROW_PREFIX = f"(!empty($GLOBALS['{LOAD_GLOBAL}']) ? ("
_GUARDED_ARROW_SUFFIX = f") : throw new \\Error('{KNOCKED}'))"
_PLAIN_ARROW_PREFIX = f"(true ? throw new \\Error('{KNOCKED}') : ("
_PLAIN_ARROW_SUFFIX = "))"
_MARK_OPEN = f"$GLOBALS['{LOAD_GLOBAL}'] = ($GLOBALS['{LOAD_GLOBAL}'] ?? 0) + 1; try {{ "
_MARK_CLOSE = f" }} finally {{ $GLOBALS['{LOAD_GLOBAL}']--; }}"

_MULTI_PUNCT = (
    "===", "!==", "<=>", "...", "**=", "??=", "<<=", ">>=", "?->",
    "::", "->", "=>", "??", "**", "<<", ">>", "<=", ">=", "==", "!=", "<>",
    "&&", "||", "++", "--", "+=", "-=", "*=", "/=", ".=", "%=", "&=", "|=", "^=", "#[",
)
_SINGLE_PUNCT = set("()[]{};,.:?=+-*/%&|^~!<>@\\")
_OPEN_PAIRS = {"(": ")", "[": "]", "#[": "]", "{": "}"}
_CLOSE_PAIRS = {")", "]", "}"}
_MODIFIERS = frozenset({"public", "protected", "private", "static", "final", "abstract", "readonly"})
_BEFORE_FN_SKIP = frozenset({
    "function", "class", "interface", "trait", "enum", "const", "namespace", "use",
    "new", "extends", "implements", "case", "insteadof", "as",
})
_CONTAINER_WORDS = frozenset({"class", "interface", "trait", "enum"})
_ORDER = {UNREAD: 0, UNWRITTEN: 0, UNDECIDED: 1, "by-ref arrow": 1, "declaration": 2}

_PHP_OPEN = re.compile(r"<\?(?:php(?=$|\s)|=|(?!xml\b))", re.I)
_HEREDOC = re.compile(r"<<<[ \t]*(?:(?:'([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*)')|"
                      r'(?:"([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*)")|'
                      r"([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*))[ \t]*(?:\r\n|\r|\n)")
_IDENT = re.compile(r"[A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*")
_NUMBER = re.compile(r"0[xX][0-9a-fA-F](?:_?[0-9a-fA-F])*|0[bB][01](?:_?[01])*|0[oO][0-7](?:_?[0-7])*|"
                     r"(?:\d(?:_?\d)*\.(?:\d(?:_?\d)*)?|\.\d(?:_?\d)*|\d(?:_?\d)*)(?:[eE][+-]?\d(?:_?\d)*)?")
_COLORS = re.compile(r"\x1b\[[0-9;]*m")
_PHPUNIT_SUMMARY = re.compile(r"\bTests:\s*([1-9]\d*)\b.*\b(?:Failures|Errors):\s*([1-9]\d*)\b")
_RUNNER = re.compile(r"(?:^|[/\\])(?:phpunit(?:\.phar)?|pest|codecept|phpspec|behat|composer)(?:\.php)?$|"
                     r"(?:^|[/\\])vendor[/\\]bin[/\\]", re.I)


def is_source(path):
    """Whether ``path`` is a PHP source file, as ecosystems.is_source asks it."""
    return str(path).endswith(SUFFIXES) and str(path) != ".php" and not str(path).endswith("/.php")


def among(files):
    """Whether any of ``files`` is a PHP source file."""
    return any(is_source(path) for path in files)


def _line_starts(text):
    """Character offset of the start of each 1-indexed line in ``text``."""
    starts = [0]
    pos = text.find("\n")
    while pos != -1:
        starts.append(pos + 1)
        pos = text.find("\n", pos + 1)
    return starts


def _line_of(starts, offset):
    return bisect.bisect_right(starts, offset)


def _scan_interpolated(text, start, quote):
    """Advance past a double-quoted or backtick PHP string starting at ``start`` (after opening ``quote``).
    Handles backslash escapes and balanced ``{$...}`` / ``${...}`` interpolation expressions.
    Returns the offset right after the closing ``quote``, or None if unterminated."""
    n = len(text)
    i = start
    while i < n:
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == quote:
            return i + 1
        if (ch == "{" and i + 1 < n and text[i + 1] == "$") or (ch == "$" and i + 1 < n and text[i + 1] == "{"):
            i = _skip_brace_expr(text, i + 1 if ch == "$" else i)
            if i is None:
                return None
            continue
        i += 1
    return None


def _skip_brace_expr(text, open_brace):
    """Advance past a balanced ``{ ... }`` expression inside a PHP interpolated string or heredoc."""
    n = len(text)
    i = open_brace + 1
    depth = 1
    while i < n and depth > 0:
        ch = text[i]
        if ch == "{":
            depth += 1
            i += 1
        elif ch == "}":
            depth -= 1
            i += 1
        elif ch == "'":
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                elif text[i] == "'":
                    i += 1
                    break
                else:
                    i += 1
            else:
                return None
        elif ch in ('"', "`"):
            nxt = _scan_interpolated(text, i + 1, ch)
            if nxt is None:
                return None
            i = nxt
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                return None
            i = end + 2
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            nl = text.find("\n", i + 2)
            i = n if nl == -1 else nl + 1
        else:
            i += 1
    return i if depth == 0 else None


def _scan_heredoc(text, start, label):
    """Find the closing line of a PHP heredoc/nowdoc (PHP 7.3+ flexible indentation).
    Returns the offset right after ``label`` on its closing line, or None if unterminated."""
    n = len(text)
    i = start
    while i < n:
        j = i
        while j < n and text[j] in (" ", "\t"):
            j += 1
        if text.startswith(label, j):
            after = j + len(label)
            if after == n or not (text[after].isalnum() or text[after] == "_" or ord(text[after]) >= 0x80):
                return after
        nl = text.find("\n", i)
        if nl == -1:
            return None
        i = nl + 1
    return None


def tokenize(text):
    """Tokenize PHP code sections of ``text`` into ``(tokens, close, complete, error, php_spans)``.

    Each token is ``(kind, value, start, end, line)``.
    ``close`` maps opening bracket token indices (``(``, ``[``, ``#[``, ``{``) to their closing index.
    ``php_spans`` records ``[(tag, code_start, code_end)]`` for each PHP block in ``text``.
    """
    n = len(text)
    starts = _line_starts(text)
    tokens = []
    close = {}
    stack = []
    php_spans = []
    pos = 0

    while pos < n:
        match = _PHP_OPEN.search(text, pos)
        if match is None:
            break
        tag = match.group(0).lower()
        code_start = match.end()
        if tag == "<?=":
            tokens.append(("punct", "<?=", match.start(), code_start, _line_of(starts, match.start())))
        i = code_start
        closed_tag = False

        while i < n:
            ch = text[i]
            if ch in (" ", "\t", "\r", "\n", "\f", "\v"):
                i += 1
                continue
            # Closing PHP tag
            if ch == "?" and i + 1 < n and text[i + 1] == ">":
                php_spans.append((tag, code_start, i))
                tokens.append(("punct", "?>", i, i + 2, _line_of(starts, i)))
                i += 2
                closed_tag = True
                break
            # Multi-line comment
            if ch == "/" and i + 1 < n and text[i + 1] == "*":
                end = text.find("*/", i + 2)
                if end == -1:
                    return tokens, close, False, ("unterminated", _line_of(starts, i)), php_spans
                i = end + 2
                continue
            # Single-line // or # comment (but NOT PHP 8 attribute #[ )
            if (ch == "/" and i + 1 < n and text[i + 1] == "/") or (ch == "#" and not (i + 1 < n and text[i + 1] == "[")):
                nl = text.find("\n", i)
                tag_close = text.find("?>", i)
                if tag_close != -1 and (nl == -1 or tag_close < nl):
                    i = tag_close
                elif nl == -1:
                    i = n
                else:
                    i = nl + 1
                continue
            # Heredoc / Nowdoc
            if ch == "<" and text.startswith("<<<", i):
                hd = _HEREDOC.match(text, i)
                if hd is not None:
                    label = hd.group(1) or hd.group(2) or hd.group(3)
                    end = _scan_heredoc(text, hd.end(), label)
                    if end is None:
                        return tokens, close, False, ("unterminated", _line_of(starts, i)), php_spans
                    tokens.append(("string", None, i, end, _line_of(starts, i)))
                    i = end
                    continue
            # Single-quoted string
            if ch == "'":
                j = i + 1
                while j < n:
                    if text[j] == "\\":
                        j += 2
                    elif text[j] == "'":
                        j += 1
                        break
                    else:
                        j += 1
                else:
                    return tokens, close, False, ("unterminated", _line_of(starts, i)), php_spans
                tokens.append(("string", text[i:j], i, j, _line_of(starts, i)))
                i = j
                continue
            # Double-quoted string or backtick shell string
            if ch in ('"', "`"):
                end = _scan_interpolated(text, i + 1, ch)
                if end is None:
                    return tokens, close, False, ("unterminated", _line_of(starts, i)), php_spans
                kind = "backtick" if ch == "`" else "string"
                tokens.append((kind, text[i:end], i, end, _line_of(starts, i)))
                i = end
                continue
            # Variable
            if ch == "$":
                im = _IDENT.match(text, i + 1)
                if im is not None:
                    tokens.append(("var", text[i:im.end()], i, im.end(), _line_of(starts, i)))
                    i = im.end()
                    continue
                tokens.append(("punct", "$", i, i + 1, _line_of(starts, i)))
                i += 1
                continue
            # Number
            if ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
                nm = _NUMBER.match(text, i)
                if nm is not None:
                    tokens.append(("number", nm.group(0), i, nm.end(), _line_of(starts, i)))
                    i = nm.end()
                    continue
            # Identifier / keyword
            im = _IDENT.match(text, i)
            if im is not None:
                tokens.append(("name", im.group(0), i, im.end(), _line_of(starts, i)))
                i = im.end()
                continue
            # Multi-char punctuator
            matched_punct = None
            for punct in _MULTI_PUNCT:
                if text.startswith(punct, i):
                    matched_punct = punct
                    break
            if matched_punct is not None:
                idx = len(tokens)
                tokens.append(("punct", matched_punct, i, i + len(matched_punct), _line_of(starts, i)))
                if matched_punct in _OPEN_PAIRS:
                    stack.append((idx, _OPEN_PAIRS[matched_punct], _line_of(starts, i)))
                i += len(matched_punct)
                continue
            if ch in _SINGLE_PUNCT:
                idx = len(tokens)
                tokens.append(("punct", ch, i, i + 1, _line_of(starts, i)))
                if ch in _OPEN_PAIRS:
                    stack.append((idx, _OPEN_PAIRS[ch], _line_of(starts, i)))
                elif ch in _CLOSE_PAIRS:
                    if not stack or stack[-1][1] != ch:
                        return tokens, close, False, ("unbalanced", _line_of(starts, i)), php_spans
                    opened_idx, _, _ = stack.pop()
                    close[opened_idx] = idx
                i += 1
                continue
            i += 1

        if not closed_tag:
            php_spans.append((tag, code_start, n))
        pos = i

    if stack:
        return tokens, close, False, ("unbalanced", stack[-1][2]), php_spans
    return tokens, close, True, None, php_spans


def _tok_name(tokens, j):
    return tokens[j][1].lower() if 0 <= j < len(tokens) and tokens[j][0] == "name" else None


def _tok_punct(tokens, j, *values):
    return 0 <= j < len(tokens) and tokens[j][0] == "punct" and (not values or tokens[j][1] in values)


def _skip_return_type(tokens, close, j):
    """Advance from ``:`` past a PHP return type (including nullable, union, intersection, DNF ``(A&B)|null``)."""
    if not _tok_punct(tokens, j, ":"):
        return j
    j += 1
    n = len(tokens)
    while j < n:
        if _tok_punct(tokens, j, "{", ";", "=>"):
            return j
        if _tok_punct(tokens, j, "(") and j in close:
            j = close[j] + 1
            continue
        if _tok_punct(tokens, j, "?", "\\", "|", "&") or tokens[j][0] == "name":
            j += 1
            continue
        return j
    return j


def _arrow_body_end(tokens, close, start_idx):
    """Token index right after an arrow function's expression starting at ``start_idx``."""
    n = len(tokens)
    j = start_idx
    ternary = 0
    while j < n:
        if _tok_punct(tokens, j, ",", ";", ")", "]", "}", "?>"):
            return j
        word = _tok_name(tokens, j)
        if word == "fn" and not _tok_punct(tokens, j - 1, "->", "?->", "::", "\\"):
            k = j + 1
            if _tok_punct(tokens, k, "&"):
                k += 1
            if _tok_punct(tokens, k, "(") and k in close:
                k = _skip_return_type(tokens, close, close[k] + 1)
                if _tok_punct(tokens, k, "=>"):
                    j = k + 1
                    continue
        if word == "function" and not _tok_punct(tokens, j - 1, "->", "?->", "::", "\\"):
            k = j + 1
            if _tok_punct(tokens, k, "&"):
                k += 1
            if _tok_punct(tokens, k, "(") and k in close:
                k = close[k] + 1
                if _tok_name(tokens, k) == "use" and _tok_punct(tokens, k + 1, "(") and (k + 1) in close:
                    k = close[k + 1] + 1
                k = _skip_return_type(tokens, close, k)
                if _tok_punct(tokens, k, "{") and k in close:
                    j = close[k] + 1
                    continue
        if _tok_punct(tokens, j, "?"):
            ternary += 1
            j += 1
            continue
        if _tok_punct(tokens, j, ":"):
            if ternary == 0:
                return j
            ternary -= 1
            j += 1
            continue
        if _tok_punct(tokens, j, "(", "[", "#[", "{") and j in close:
            j = close[j] + 1
            continue
        j += 1
    return j


def _open_map(close):
    """Reverse map from closing bracket token index to opening bracket token index."""
    return {end: start for start, end in close.items()}


def _is_anonymous_class(tokens, open_of, class_idx):
    """Whether ``class`` at ``class_idx`` is an anonymous class (``new [#[Attr]] [readonly] class``)."""
    j = class_idx - 1
    while j >= 0:
        if tokens[j][0] == "name" and tokens[j][1].lower() in _MODIFIERS:
            j -= 1
            continue
        if _tok_punct(tokens, j, "]") and j in open_of and _tok_punct(tokens, open_of[j], "#["):
            j = open_of[j] - 1
            continue
        break
    return _tok_name(tokens, j) == "new"


def _decl_start(tokens, close, kw_idx, open_of=None):
    """Find the token index where a function/method declaration begins (leading modifiers and PHP 8 attributes)."""
    if open_of is None:
        open_of = _open_map(close)
    j = kw_idx - 1
    while j >= 0:
        if tokens[j][0] == "name" and tokens[j][1].lower() in _MODIFIERS:
            j -= 1
            continue
        if _tok_punct(tokens, j, "]") and j in open_of and _tok_punct(tokens, open_of[j], "#["):
            j = open_of[j] - 1
            continue
        break
    return j + 1


def scan_functions(text):
    """Find every PHP function, method, closure, and arrow function in ``text``.

    Returns ``{"complete": bool, "error": ..., "functions": [...], "tokens": ..., "close": ..., "php_spans": ...}``.
    """
    tokens, close, complete, error, php_spans = tokenize(text)
    if not complete:
        return {"complete": False, "error": error, "functions": [], "tokens": tokens,
                "close": close, "php_spans": php_spans}
    n = len(tokens)
    open_of = _open_map(close)
    namespace = ""
    containers = []  # [(close_brace_idx, name)]
    braced_ns = []   # [(close_brace_idx, prev_ns)]
    found = []
    j = 0
    while j < n:
        while containers and j > containers[-1][0]:
            containers.pop()
        while braced_ns and j > braced_ns[-1][0]:
            namespace = braced_ns.pop()[1]

        word = _tok_name(tokens, j)
        # Track namespace declarations
        if word == "namespace" and not _tok_punct(tokens, j - 1, "->", "?->", "::"):
            k = j + 1
            parts = []
            while k < n and (tokens[k][0] == "name" or _tok_punct(tokens, k, "\\")):
                parts.append(tokens[k][1])
                k += 1
            ns_name = "".join(parts).strip("\\")
            if _tok_punct(tokens, k, ";"):
                namespace = ns_name
                j = k + 1
                continue
            if _tok_punct(tokens, k, "{") and k in close:
                braced_ns.append((close[k], namespace))
                namespace = ns_name
                j = k + 1
                continue
        # Track class / interface / trait / enum scopes (skip ::class and anonymous new [readonly] class)
        if word in _CONTAINER_WORDS and not _tok_punct(tokens, j - 1, "->", "?->", "::"):
            if word == "class" and _is_anonymous_class(tokens, open_of, j):
                k = j + 1
                if _tok_punct(tokens, k, "(") and k in close:
                    k = close[k] + 1
                while k < n and not _tok_punct(tokens, k, "{", ";"):
                    if _tok_punct(tokens, k, "(") and k in close:
                        k = close[k] + 1
                    else:
                        k += 1
                if _tok_punct(tokens, k, "{") and k in close:
                    containers.append((close[k], f"anonymous@{tokens[j][4]}"))
                j += 1
                continue
            if j + 1 < n and tokens[j + 1][0] == "name":
                cname = tokens[j + 1][1]
                k = j + 2
                while k < n and not _tok_punct(tokens, k, "{", ";"):
                    k += 1
                if _tok_punct(tokens, k, "{") and k in close:
                    containers.append((close[k], cname))
            j += 1
            continue

        # Regular function, method, or anonymous closure
        if word == "function" and not _tok_punct(tokens, j - 1, "->", "?->", "::") \
                and _tok_name(tokens, j - 1) not in ("use", "const"):
            decl_idx = _decl_start(tokens, close, j, open_of)
            k = j + 1
            by_ref = _tok_punct(tokens, k, "&")
            if by_ref:
                k += 1
            fn_name = None
            if k < n and tokens[k][0] == "name":
                fn_name = tokens[k][1]
                k += 1
            if _tok_punct(tokens, k, "(") and k in close:
                k = close[k] + 1
                if _tok_name(tokens, k) == "use" and _tok_punct(tokens, k + 1, "(") and (k + 1) in close:
                    k = close[k + 1] + 1
                k = _skip_return_type(tokens, close, k)
                prefix = (namespace + "\\" if namespace else "")
                if containers:
                    cls_chain = "::".join(name for _, name in containers)
                    qualified = (prefix + cls_chain + "::" + fn_name) if fn_name else f"line {tokens[j][4]}"
                elif fn_name:
                    qualified = prefix + fn_name
                else:
                    qualified = f"line {tokens[j][4]}"
                if _tok_punct(tokens, k, "{") and k in close:
                    found.append({
                        "name": fn_name,
                        "qualified": qualified,
                        "line": tokens[j][4],
                        "decl_start": tokens[decl_idx][2],
                        "decl_line": tokens[decl_idx][4],
                        "kw_start": tokens[j][2],
                        "kw_end": tokens[j][3],
                        "body": "block",
                        "body_start": tokens[k][2],
                        "body_end": tokens[close[k]][3],
                        "by_ref": by_ref,
                    })
                elif _tok_punct(tokens, k, ";"):
                    found.append({
                        "name": fn_name,
                        "qualified": qualified,
                        "line": tokens[j][4],
                        "decl_start": tokens[decl_idx][2],
                        "decl_line": tokens[decl_idx][4],
                        "kw_start": tokens[j][2],
                        "kw_end": tokens[j][3],
                        "body": "declaration",
                        "body_start": None,
                        "body_end": None,
                        "by_ref": by_ref,
                    })
            j += 1
            continue

        # PHP 8.0+ arrow function: fn(...) => expr (allow ternary `: fn(...)` and named-arg `cb: fn(...)`)
        if word == "fn" and not _tok_punct(tokens, j - 1, "->", "?->", "::", "\\") \
                and _tok_name(tokens, j - 1) not in _BEFORE_FN_SKIP:
            k = j + 1
            by_ref = _tok_punct(tokens, k, "&")
            if by_ref:
                k += 1
            if _tok_punct(tokens, k, "(") and k in close:
                k = close[k] + 1
                k = _skip_return_type(tokens, close, k)
                if _tok_punct(tokens, k, "=>") and k + 1 < n:
                    expr_start = k + 1
                    expr_end_idx = _arrow_body_end(tokens, close, expr_start)
                    if expr_end_idx > expr_start:
                        found.append({
                            "name": None,
                            "qualified": f"line {tokens[j][4]}",
                            "line": tokens[j][4],
                            "decl_start": tokens[j][2],
                            "decl_line": tokens[j][4],
                            "kw_start": tokens[j][2],
                            "kw_end": tokens[j][3],
                            "body": "by-ref arrow" if by_ref else "expression",
                            "body_start": tokens[expr_start][2],
                            "body_end": tokens[expr_end_idx - 1][3],
                            "by_ref": by_ref,
                        })
            j += 1
            continue

        j += 1

    return {"complete": True, "error": None, "functions": found, "tokens": tokens,
            "close": close, "php_spans": php_spans}


def _top_level_exec_span(tokens, close, php_spans):
    """Return ``(insert_open_offset, insert_close_offset, needs_semicolon)`` to wrap executable
    top-level PHP statements in a single-block PHP file, or None if the file has no top-level
    executable statements or cannot be safely wrapped with ``try { ... } finally { ... }``."""
    if len(php_spans) != 1 or php_spans[0][0] != "<?php":
        return None
    n = len(tokens)
    # Strip trailing ?> from scan if present
    end_idx = n - 1 if n and _tok_punct(tokens, n - 1, "?>") else n
    if end_idx == 0:
        return None
    # __halt_compiler() is only valid at outermost scope and cannot be wrapped in try { ... }
    if any(tok[0] == "name" and tok[1].lower() == "__halt_compiler" for tok in tokens[:end_idx]):
        return None
    # Collect top-level statements and classify whether each is a pure declaration or executable.
    stmts = []
    j = 0
    while j < end_idx:
        if _tok_punct(tokens, j, ";"):
            j += 1
            continue
        start = j
        # Skip PHP 8 attributes preceding declarations
        while j < end_idx and _tok_punct(tokens, j, "#[") and j in close:
            j = close[j] + 1
        while j < end_idx and tokens[j][0] == "name" and tokens[j][1].lower() in _MODIFIERS:
            j += 1
        head = _tok_name(tokens, j)
        if head in ("declare", "namespace", "use", "const"):
            kind = "header"
            # Advance to statement terminator
            k = j
            while k < end_idx:
                if _tok_punct(tokens, k, ";"):
                    k += 1
                    break
                if _tok_punct(tokens, k, "{") and k in close:
                    # Braced namespace cannot be wrapped in try{}; braced declare ends at };
                    # grouped `use Ns\{A, B};` continues to consume its trailing `;`.
                    if head == "namespace":
                        return None
                    k = close[k] + 1
                    if head == "declare":
                        break
                    continue
                if _tok_punct(tokens, k, "(", "[", "#[") and k in close:
                    k = close[k] + 1
                else:
                    k += 1
            stmts.append((kind, start, k))
            j = k
            continue
        if head in _CONTAINER_WORDS or (head == "function" and not _tok_punct(tokens, j + 1, "(")):
            kind = "decl"
            k = j
            while k < end_idx:
                if _tok_punct(tokens, k, "{") and k in close:
                    k = close[k] + 1
                    break
                if _tok_punct(tokens, k, ";"):
                    k += 1
                    break
                if _tok_punct(tokens, k, "(", "[", "#[") and k in close:
                    k = close[k] + 1
                else:
                    k += 1
            stmts.append((kind, start, k))
            j = k
            continue
        # Executable top-level statement
        kind = "exec"
        k = start
        while k < end_idx:
            if _tok_punct(tokens, k, ";"):
                k += 1
                break
            if _tok_punct(tokens, k, "{") and k in close:
                k = close[k] + 1
                # Control structures / blocks end at }, unless followed by else/elseif/catch/finally/while
                if k < end_idx and _tok_name(tokens, k) in ("else", "elseif", "catch", "finally"):
                    continue
                break
            if _tok_punct(tokens, k, "(", "[", "#[") and k in close:
                k = close[k] + 1
            else:
                k += 1
        stmts.append((kind, start, k))
        j = k

    first_exec = next((idx for idx, (kind, _, _) in enumerate(stmts) if kind == "exec"), None)
    if first_exec is None:
        return None
    # If any header (declare/namespace/use/const) appears AFTER an executable statement, try{} cannot wrap it
    if any(kind == "header" for kind, _, _ in stmts[first_exec:]):
        return None
    open_offset = tokens[stmts[first_exec][1]][2]
    last_tok = tokens[end_idx - 1]
    close_offset = last_tok[3]
    needs_semi = not (last_tok[0] == "punct" and last_tok[1] in (";", "}"))
    return open_offset, close_offset, needs_semi


def _apply_edits(text, edits):
    """Apply ``[(offset, inserted_text)]`` to ``text`` preserving order for edits at the same offset."""
    if not edits:
        return text
    ordered = sorted(enumerate(edits), key=lambda item: (item[1][0], item[0]))
    pieces = []
    cursor = 0
    for _, (offset, addition) in ordered:
        pieces.append(text[cursor:offset])
        pieces.append(addition)
        cursor = offset
    pieces.append(text[cursor:])
    return "".join(pieces)


def mark(text, path):
    """Mark top-level executable code in PHP file ``text`` so knocked-out functions run as written
    while the file loads. Files with only declarations (classes, functions, namespaces) are untouched."""
    scanned = scan_functions(text)
    if not scanned["complete"]:
        return text
    span = _top_level_exec_span(scanned["tokens"], scanned["close"], scanned["php_spans"])
    if span is None:
        return text
    open_off, close_off, needs_semi = span
    written = _apply_edits(text, [
        (open_off, _MARK_OPEN),
        (close_off, (";" if needs_semi else "") + _MARK_CLOSE),
    ])
    return written if tokenize(written)[2] else text


def knock(text, path, places=None, guarded=True):
    """Return ``{"text", "bodies", "unreplaced", "replaced", "reader"}`` with every concrete PHP
    function, method, closure, and arrow function in ``text`` knocked out."""
    scanned = scan_functions(text)
    if not scanned["complete"]:
        return {"text": text, "bodies": 0, "unreplaced": [path + " (" + UNREAD + ")"], "replaced": [], "reader": 0}
    starts = _line_starts(text)
    all_fns = scanned["functions"]
    beside = 0
    chosen = list(all_fns)

    if places is not None:
        matched_ids = set()
        indexed_list = []
        for line, column, name in sorted({tuple(place) for place in places}):
            if not (1 <= line <= len(starts)):
                indexed_list.append((name, {"body": UNDECIDED}))
                continue
            off = starts[line - 1] + column
            match = next(
                (fn for fn in all_fns if id(fn) not in matched_ids and (
                    fn["decl_start"] <= off <= fn["kw_end"]
                    or fn["decl_line"] == line or fn["line"] == line)),
                None,
            )
            if match is not None:
                matched_ids.add(id(match))
                indexed_list.append((name, match))
            else:
                indexed_list.append((name, {"body": UNDECIDED}))
        extra = [(fn["qualified"], fn) for fn in all_fns
                 if id(fn) not in matched_ids and fn["body"] in ("block", "expression")]
        beside = len(extra)
        items = indexed_list + extra
    else:
        items = [(fn["qualified"], fn) for fn in chosen]

    edits = []
    seen = set()
    left = []
    replaced = []

    for name, fn in items:
        form = fn["body"]
        start = fn.get("body_start")
        end = fn.get("body_end")
        key = (form, start, end)
        if key in seen and start is not None:
            continue
        seen.add(key)
        if form == "block" and start is not None and text[start:start + 1] == "{":
            edits.append((start + 1, _GUARDED_STMT if guarded else _PLAIN_STMT))
            replaced.append(path + ":" + name)
        elif form == "expression" and start is not None and end is not None:
            if guarded:
                edits.append((start, _GUARDED_ARROW_PREFIX))
                edits.append((end, _GUARDED_ARROW_SUFFIX))
            else:
                edits.append((start, _PLAIN_ARROW_PREFIX))
                edits.append((end, _PLAIN_ARROW_SUFFIX))
            replaced.append(path + ":" + name)
        else:
            left.append((_ORDER.get(form, 2), path + ":" + name + " (" + form + ")"))

    unreplaced = list(dict.fromkeys(item for _, item in sorted(left)))
    if not edits:
        return {"text": text, "bodies": 0, "unreplaced": unreplaced, "replaced": [], "reader": 0}

    if guarded:
        span = _top_level_exec_span(scanned["tokens"], scanned["close"], scanned["php_spans"])
        if span is not None:
            open_off, close_off, needs_semi = span
            edits.append((open_off, _MARK_OPEN))
            edits.append((close_off, (";" if needs_semi else "") + _MARK_CLOSE))

    written = _apply_edits(text, edits)
    again = scan_functions(written)
    if not again["complete"] or len(again["functions"]) < len(all_fns):
        return {"text": text, "bodies": 0, "unreplaced": [path + " (" + UNWRITTEN + ")"], "replaced": [], "reader": 0}
    return {"text": written, "bodies": len(replaced), "unreplaced": unreplaced,
            "replaced": sorted(set(replaced)), "reader": beside}


def _text(target):
    try:
        return target.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return None


def rewrite(target, path, places=None, unreplaced=None, mixed=None, guarded=True):
    """Knock out the PHP file at ``target`` in place and return how many bodies were replaced."""
    text = _text(target)
    found = (knock(text, path, places, guarded=guarded) if text is not None
             else {"bodies": 0, "unreplaced": [path + " (" + UNREAD + ")"], "replaced": [], "reader": 0})
    if mixed is not None and places is not None and found["reader"]:
        mixed.append(path)
    if unreplaced is not None:
        unreplaced.extend(found["unreplaced"])
    if found["bodies"]:
        target.write_bytes(found["text"].encode("utf-8"))
    return found["bodies"]


def knock_out(tree, names, beside=(), placed=None, unreplaced=None, mixed=None, guarded=True):
    """Knock out the PHP files ``names`` of a leaf in ``tree`` and, when guarded, mark other
    project/test PHP files ``beside`` so their top-level loading runs as written."""
    bodies, bare = 0, []
    for name in names:
        count = rewrite(tree / name, name, (placed or {}).get(name), unreplaced, mixed, guarded=guarded)
        bodies += count
        bare += [] if count else [name]
    if bodies and guarded:
        for name in (*bare, *beside):
            target = tree / name
            text = _text(target) if target.is_file() and not target.is_symlink() else None
            if text is not None:
                marked = mark(text, name)
                if marked != text:
                    target.write_bytes(marked.encode("utf-8"))
    return bodies


def index_places(database, files):
    """``{file: [(line, column, name)]}`` of PHP functions and methods in ``codegraph`` ``database``."""
    from . import codegraph_tool
    wanted = set(files)
    connection = codegraph_tool.open_index(database)
    try:
        places = {path: [] for path, errors in connection.execute("SELECT path, errors FROM files")
                  if path in wanted and errors in (None, "", "[]")}
        for path, line, column, name in connection.execute(
                "SELECT file_path, start_line, start_column, qualified_name FROM nodes WHERE kind IN ('function', 'method')"):
            if path in places and isinstance(line, int) and isinstance(column, int):
                places[path].append((line, column, str(name)))
    finally:
        connection.close()
    return places


def plain_program(argv):
    """Whether ``argv`` runs a plain PHP script with the PHP interpreter (not PHPUnit or Composer)."""
    return bool(argv) and ecosystems.interpreter_of(str(argv[0])) == ecosystems.PHP and not any(
        _RUNNER.search(word) for word in map(str, argv[1:]))


def kill_kind(text, reported, plain=False):
    """Classify a PHP knockout failure when case reports did not settle it: ``import``, ``behavior`` or ``unknown``."""
    clean = _COLORS.sub("", text)
    if KNOCKED not in clean:
        return "unknown"
    if reported:
        return "import"
    if _PHPUNIT_SUMMARY.search(clean) or "FAILURES!" in clean or "ERRORS!" in clean:
        return "behavior"
    return "behavior" if plain else "unknown"
