# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The rules a designed PHPUnit test file obeys before it runs.

design_static holds these rules for a pytest file and design_static_es holds them for vitest and
Jest files. This module applies the same pre-run gate to a PHPUnit file (``<name>Test.php``) under
the same codes in the same order:

    does_not_parse      missing ``<?php``, or an unclosed string, heredoc, comment or bracket
    no_test_function    no concrete ``TestCase`` subclass with a runnable ``test*`` or ``#[Test]``
                        method (and matching the file name so PHPUnit collects it)
    no_assertion        no PHPUnit assertion or exception expectation call
    forbidden_import    importing reflection, mocking, process or network classes
    forbidden_call      shell/process execution, backticks, ``eval``, network calls, PHPUnit
                        mocking/stubbing helpers, reflection/``Closure::bind`` visibility bypasses,
                        ``markTestSkipped``/``markTestIncomplete``/``expectNotToPerformAssertions``,
                        remote URL streams, or references to nanolize's verifier state

This module is also written into a designer's workspace at SCRIPT (``.nanolize/check_php.py``) so
the designer can run:

    python3 .nanolize/check_php.py <the leaf's directory>/<name>Test.php ...

It imports only the Python standard library and keeps to Python 3.8+ syntax so any Python 3 on the
host can execute it.
"""

import bisect
import io
import json
import os
import re
import sys

try:
    from .design_static import MAX_CONTENT_BYTES, MAX_NAME, MAX_NAMED
except ImportError:
    MAX_CONTENT_BYTES, MAX_NAME, MAX_NAMED = 64 * 1024, 120, 5

SCRIPT = ".nanolize/check_php.py"
SETTINGS = ".nanolize/check_php.json"

FORBIDDEN_IMPORTS = (
    "ReflectionClass", "ReflectionMethod", "ReflectionProperty", "ReflectionFunction",
    "ReflectionObject", "ReflectionParameter", "ReflectionEnum", "ReflectionExtension",
    "ReflectionFiber", "ReflectionGenerator",
    "Mockery", "Prophecy", "PHPUnit\\Framework\\MockObject",
    "GuzzleHttp", "Symfony\\Component\\HttpClient", "Symfony\\Component\\Process",
    "React\\Socket", "React\\Http", "Amp\\Http", "Amp\\Socket",
    "CurlHandle", "CurlMultiHandle",
)

_FORBIDDEN_GLOBAL_CALLS = (
    "exec", "shell_exec", "system", "passthru", "proc_open", "popen", "pcntl_exec", "pcntl_fork",
    "eval", "create_function", "dl",
    "curl_init", "curl_exec", "curl_multi_init", "curl_multi_exec",
    "fsockopen", "pfsockopen", "stream_socket_client", "stream_socket_server",
    "socket_create", "socket_connect", "socket_bind", "dns_get_record",
    "gethostbyname", "gethostbynamel", "mail",
    "uopz_set_return", "uopz_redefine", "uopz_del_function", "uopz_set_property", "uopz_set_static",
    "runkit_function_redefine", "runkit7_function_redefine", "runkit_method_redefine", "runkit7_method_redefine",
)
_FORBIDDEN_METHOD_CALLS = (
    "createMock", "createStub", "createPartialMock", "createConfiguredMock", "createConfiguredStub",
    "createTestProxy", "getMockBuilder", "getMockForAbstractClass", "getMockFromWsdl",
    "getMockForTrait", "getObjectForTrait",
    "expectNotToPerformAssertions", "addToAssertionCount", "markTestSkipped", "markTestIncomplete",
)
FORBIDDEN_CALLS = _FORBIDDEN_GLOBAL_CALLS + _FORBIDDEN_METHOD_CALLS
_FORBIDDEN_GLOBAL_CALLS_LOWER = frozenset(name.lower() for name in _FORBIDDEN_GLOBAL_CALLS)
_FORBIDDEN_METHOD_CALLS_LOWER = frozenset(name.lower() for name in _FORBIDDEN_METHOD_CALLS)
_FORBIDDEN_IMPORTS_LOWER = tuple(name.lower() for name in FORBIDDEN_IMPORTS)
_IO_CALLS = frozenset({"file_get_contents", "fopen", "file", "readfile", "copy"})
_REMOTE_URL = re.compile(r"""^['"](?:https?|ftps?|php://filter|phar://)""", re.I)
_VERIFIER_MARKERS = ("__nanolize_knockout", "nanolize knockout", ".nanolize/")
_ASSERTION_RE = re.compile(
    r"^(?:assert[A-Z]\w*|expectException\w*|expectOutput\w*|expectError\w*|expectWarning\w*|"
    r"expectNotice\w*|expectDeprecation\w*|fail)$"
)
_FAIL_RECEIVERS = frozenset({"$this", "self", "static", "assert"})
_SKIP_MARKERS = frozenset({"marktestskipped", "marktestincomplete", "expectnottoperformassertions"})

_MULTI_PUNCT = (
    "===", "!==", "<=>", "...", "**=", "??=", "<<=", ">>=", "?->",
    "::", "->", "=>", "??", "**", "<<", ">>", "<=", ">=", "==", "!=", "<>",
    "&&", "||", "++", "--", "+=", "-=", "*=", "/=", ".=", "%=", "&=", "|=", "^=", "#[",
)
_SINGLE_PUNCT = set("()[]{};,.:?=+-*/%&|^~!<>@\\")
_OPEN_PAIRS = {"(": ")", "[": "]", "#[": "]", "{": "}"}
_CLOSE_PAIRS = {")", "]", "}"}
_MODIFIERS = frozenset({"public", "protected", "private", "static", "final", "abstract", "readonly"})
_PHP_OPEN = re.compile(r"<\?(?:php(?=$|\s)|=|(?!xml\b))", re.I)
_HEREDOC = re.compile(r"<<<[ \t]*(?:(?:'([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*)')|"
                      r'(?:"([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*)")|'
                      r"([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*))[ \t]*(?:\r\n|\r|\n)")
_IDENT = re.compile(r"[A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*")
_NUMBER = re.compile(r"0[xX][0-9a-fA-F](?:_?[0-9a-fA-F])*|0[bB][01](?:_?[01])*|0[oO][0-7](?:_?[0-7])*|"
                     r"(?:\d(?:_?\d)*\.(?:\d(?:_?\d)*)?|\.\d(?:_?\d)*|\d(?:_?\d)*)(?:[eE][+-]?\d(?:_?\d)*)?")
_DOC_TEST_TAG = re.compile(r"(?:^|\s)@test(?:\s|\*|$)")


def is_php(path):
    """Whether a designed file is a PHP file, by its name."""
    return str(path).lower().endswith(".php")


def _line_starts(text):
    starts = [0]
    pos = text.find("\n")
    while pos != -1:
        starts.append(pos + 1)
        pos = text.find("\n", pos + 1)
    return starts


def _line_of(starts, offset):
    return bisect.bisect_right(starts, offset)


def _scan_interpolated(text, start, quote):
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


def _tokenize(text):
    """Tokenize PHP code sections of ``text`` into ``(tokens, close, complete, error, doc_comments, has_php)``."""
    n = len(text)
    starts = _line_starts(text)
    tokens = []
    close = {}
    stack = []
    doc_comments = []  # [(end_offset, comment_text)]
    has_php = False
    pos = 0

    while pos < n:
        match = _PHP_OPEN.search(text, pos)
        if match is None:
            break
        has_php = True
        i = match.end()
        while i < n:
            ch = text[i]
            if ch in (" ", "\t", "\r", "\n", "\f", "\v"):
                i += 1
                continue
            if ch == "?" and i + 1 < n and text[i + 1] == ">":
                tokens.append(("punct", "?>", i, i + 2, _line_of(starts, i)))
                i += 2
                break
            if ch == "/" and i + 1 < n and text[i + 1] == "*":
                end = text.find("*/", i + 2)
                if end == -1:
                    return tokens, close, False, ("unterminated", _line_of(starts, i)), doc_comments, has_php
                if text.startswith("/**", i):
                    doc_comments.append((end + 2, text[i:end + 2]))
                i = end + 2
                continue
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
            if ch == "<" and text.startswith("<<<", i):
                hd = _HEREDOC.match(text, i)
                if hd is not None:
                    label = hd.group(1) or hd.group(2) or hd.group(3)
                    end = _scan_heredoc(text, hd.end(), label)
                    if end is None:
                        return tokens, close, False, ("unterminated", _line_of(starts, i)), doc_comments, has_php
                    tokens.append(("string", text[i:end], i, end, _line_of(starts, i)))
                    i = end
                    continue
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
                    return tokens, close, False, ("unterminated", _line_of(starts, i)), doc_comments, has_php
                tokens.append(("string", text[i:j], i, j, _line_of(starts, i)))
                i = j
                continue
            if ch in ('"', "`"):
                end = _scan_interpolated(text, i + 1, ch)
                if end is None:
                    return tokens, close, False, ("unterminated", _line_of(starts, i)), doc_comments, has_php
                tokens.append(("backtick" if ch == "`" else "string", text[i:end], i, end, _line_of(starts, i)))
                i = end
                continue
            if ch == "$":
                im = _IDENT.match(text, i + 1)
                if im is not None:
                    tokens.append(("var", text[i:im.end()], i, im.end(), _line_of(starts, i)))
                    i = im.end()
                    continue
                tokens.append(("punct", "$", i, i + 1, _line_of(starts, i)))
                i += 1
                continue
            if ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
                nm = _NUMBER.match(text, i)
                if nm is not None:
                    tokens.append(("number", nm.group(0), i, nm.end(), _line_of(starts, i)))
                    i = nm.end()
                    continue
            im = _IDENT.match(text, i)
            if im is not None:
                tokens.append(("name", im.group(0), i, im.end(), _line_of(starts, i)))
                i = im.end()
                continue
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
                        return tokens, close, False, ("unbalanced", _line_of(starts, i)), doc_comments, has_php
                    opened_idx, _, _ = stack.pop()
                    close[opened_idx] = idx
                i += 1
                continue
            i += 1
        pos = i

    if stack:
        return tokens, close, False, ("unbalanced", stack[-1][2]), doc_comments, has_php
    return tokens, close, True, None, doc_comments, has_php


def _name(tokens, j):
    return tokens[j][1].lower() if 0 <= j < len(tokens) and tokens[j][0] == "name" else None


def _punct(tokens, j, *values):
    return 0 <= j < len(tokens) and tokens[j][0] == "punct" and (not values or tokens[j][1] in values)


def _qualified(tokens, start):
    """Read a PHP qualified identifier (e.g. ``\\PHPUnit\\Framework\\TestCase``) from ``start``."""
    n = len(tokens)
    k = start
    parts = []
    expect_name = False
    while k < n:
        if _punct(tokens, k, "\\"):
            parts.append("\\")
            expect_name = True
            k += 1
        elif tokens[k][0] == "name" and (not parts or expect_name):
            parts.append(tokens[k][1])
            expect_name = False
            k += 1
        else:
            break
    return "".join(parts), k


def _is_anonymous_class(tokens, open_of, class_idx):
    """Whether ``class`` at ``class_idx`` is an anonymous class (``new [#[Attr]] [readonly] class``)."""
    j = class_idx - 1
    while j >= 0:
        if tokens[j][0] == "name" and tokens[j][1].lower() in _MODIFIERS:
            j -= 1
            continue
        if _punct(tokens, j, "]") and j in open_of and _punct(tokens, open_of[j], "#["):
            j = open_of[j] - 1
            continue
        break
    return _name(tokens, j) == "new"


def _qualified_back(tokens, end_idx):
    """Reconstruct a qualified identifier ending at ``end_idx`` (e.g. ``\\Symfony\\Component\\Process\\Process``)."""
    parts = [tokens[end_idx][1]]
    k = end_idx - 1
    expect_sep = True
    while k >= 0:
        if expect_sep and _punct(tokens, k, "\\"):
            parts.append("\\")
            expect_sep = False
            k -= 1
        elif not expect_sep and tokens[k][0] == "name":
            parts.append(tokens[k][1])
            expect_sep = True
            k -= 1
        else:
            break
    parts.reverse()
    return "".join(parts)


def _test_cases(tokens, close, doc_comments, content):
    """Find runnable PHPUnit test methods inside concrete ``*TestCase`` subclasses.

    Returns ``[{"class": short_name, "qualified_class": full_name, "method": method_name,
    "body_start_tok": int, "body_end_tok": int, "has_skip": bool}]``.
    """
    n = len(tokens)
    open_of = {end: start for start, end in close.items()}
    namespace = ""
    braced_ns = []
    use_aliases = {}
    found = []
    j = 0
    while j < n:
        while braced_ns and j > braced_ns[-1][0]:
            namespace, use_aliases = braced_ns.pop()[1:]
        word = _name(tokens, j)
        if word == "namespace" and not _punct(tokens, j - 1, "->", "?->", "::"):
            ns, k = _qualified(tokens, j + 1)
            if _punct(tokens, k, ";"):
                namespace = ns.strip("\\")
                use_aliases = {}
                j = k + 1
                continue
            if _punct(tokens, k, "{") and k in close:
                braced_ns.append((close[k], namespace, dict(use_aliases)))
                namespace = ns.strip("\\")
                use_aliases = {}
                j = k + 1
                continue
        if word == "use" and not _punct(tokens, j - 1, "->", "?->", "::") and not _punct(tokens, j + 1, "("):
            k = j + 1
            if _name(tokens, k) in ("function", "const"):
                k += 1
            while k < n and not _punct(tokens, k, ";"):
                qname, k = _qualified(tokens, k)
                if _punct(tokens, k, "{") and k in close:
                    prefix = qname.rstrip("\\") + "\\"
                    end_g = close[k]
                    g = k + 1
                    while g < end_g:
                        if _name(tokens, g) in ("function", "const"):
                            g += 1
                        sub, g = _qualified(tokens, g)
                        alias = None
                        if _name(tokens, g) == "as" and g + 1 < end_g and tokens[g + 1][0] == "name":
                            alias = tokens[g + 1][1]
                            g += 2
                        full = (prefix + sub).lstrip("\\")
                        if sub:
                            use_aliases[(alias or full.rsplit("\\", 1)[-1]).lower()] = full
                        while g < end_g and not _punct(tokens, g, ","):
                            g += 1
                        g += 1
                    k = end_g + 1
                    break
                alias = None
                if _name(tokens, k) == "as" and k + 1 < n and tokens[k + 1][0] == "name":
                    alias = tokens[k + 1][1]
                    k += 2
                full = qname.lstrip("\\")
                if full:
                    use_aliases[(alias or full.rsplit("\\", 1)[-1]).lower()] = full
                while k < n and not _punct(tokens, k, ",", ";"):
                    k += 1
                if _punct(tokens, k, ","):
                    k += 1
            j = k + 1 if _punct(tokens, k, ";") else k
            continue
        if word == "class" and not _punct(tokens, j - 1, "->", "?->", "::") and not _is_anonymous_class(tokens, open_of, j):
            # Check modifiers before class
            is_abstract = False
            m = j - 1
            while m >= 0 and tokens[m][0] == "name" and tokens[m][1].lower() in _MODIFIERS:
                if tokens[m][1].lower() == "abstract":
                    is_abstract = True
                m -= 1
            if j + 1 >= n or tokens[j + 1][0] != "name":
                j += 1
                continue
            cls_name = tokens[j + 1][1]
            k = j + 2
            extends_name = ""
            while k < n and not _punct(tokens, k, "{", ";"):
                if _name(tokens, k) == "extends":
                    extends_name, k = _qualified(tokens, k + 1)
                    continue
                k += 1
            if _punct(tokens, k, "{") and k in close:
                cls_end = close[k]
                resolved_parent = extends_name
                if extends_name and not extends_name.startswith("\\"):
                    head, sep, tail = extends_name.partition("\\")
                    aliased = use_aliases.get(head.lower())
                    if aliased:
                        resolved_parent = aliased + (sep + tail if sep else "")
                parent_short = resolved_parent.rsplit("\\", 1)[-1] if resolved_parent else ""
                if not is_abstract and parent_short.lower().endswith("testcase"):
                    full_cls = (namespace + "\\" + cls_name) if namespace else cls_name
                    found.extend(_class_test_methods(tokens, close, k + 1, cls_end, cls_name, full_cls,
                                                     doc_comments, content))
                j = cls_end + 1
                continue
        j += 1
    return found


def _has_test_attr(tokens, close, attr_indices):
    for a_idx in attr_indices:
        end_idx = close.get(a_idx, a_idx)
        k = a_idx + 1
        while k < end_idx:
            if tokens[k][0] == "name":
                qname, k = _qualified(tokens, k)
                if qname.rsplit("\\", 1)[-1].lower() == "test":
                    return True
                continue
            k += 1
    return False


def _has_doc_test(doc_comments, prev_end, decl_start):
    for end_off, text in doc_comments:
        if prev_end <= end_off <= decl_start and _DOC_TEST_TAG.search(text):
            return True
    return False


def _class_test_methods(tokens, close, start, end, cls_name, full_cls, doc_comments, content):
    methods = []
    j = start
    while j < end:
        # Skip nested braces (property hooks, class constants with arrays, other method bodies)
        if _punct(tokens, j, "{") and j in close:
            j = close[j] + 1
            continue
        if _name(tokens, j) == "function" and not _punct(tokens, j - 1, "->", "?->", "::"):
            # Inspect modifiers and attributes preceding this function
            m = j - 1
            modifiers = set()
            attrs = []
            while m >= start:
                if tokens[m][0] == "name" and tokens[m][1].lower() in _MODIFIERS:
                    modifiers.add(tokens[m][1].lower())
                    m -= 1
                elif _punct(tokens, m, "]"):
                    opened = next((idx for idx, cl in close.items() if cl == m and _punct(tokens, idx, "#[")), None)
                    if opened is not None and opened >= start:
                        attrs.append(opened)
                        m = opened - 1
                    else:
                        break
                else:
                    break
            decl_start_off = tokens[m + 1][2]
            prev_end_off = tokens[m][3] if m >= start else tokens[start - 1][3]
            k = j + 1
            if _punct(tokens, k, "&"):
                k += 1
            if k < end and tokens[k][0] == "name":
                method_name = tokens[k][1]
                k += 1
                if _punct(tokens, k, "(") and k in close:
                    k = close[k] + 1
                    while k < end and not _punct(tokens, k, "{", ";"):
                        if _punct(tokens, k, "(") and k in close:
                            k = close[k] + 1
                        else:
                            k += 1
                    if _punct(tokens, k, "{") and k in close:
                        body_end = close[k]
                        is_public = "private" not in modifiers and "protected" not in modifiers
                        is_runnable = is_public and "static" not in modifiers and "abstract" not in modifiers
                        is_test = (method_name.lower().startswith("test")
                                   or _has_test_attr(tokens, close, attrs)
                                   or _has_doc_test(doc_comments, prev_end_off, decl_start_off))
                        if is_runnable and is_test:
                            has_skip = any(
                                tokens[t][0] == "name" and tokens[t][1].lower() in _SKIP_MARKERS
                                and _punct(tokens, t + 1, "(")
                                for t in range(k + 1, body_end)
                            )
                            methods.append({
                                "class": cls_name,
                                "qualified_class": full_cls,
                                "method": method_name,
                                "body_start_tok": k,
                                "body_end_tok": body_end,
                                "has_skip": has_skip,
                            })
                        j = body_end + 1
                        continue
        j += 1
    return methods


def test_names(content, path="designedTest.php"):
    """Runnable test case names in ``content`` as ``Class::method``, or None if it does not parse."""
    tokens, close, complete, _, doc_comments, has_php = _tokenize(content)
    if not complete or not has_php:
        return None
    cases = _test_cases(tokens, close, doc_comments, content)
    return [item["qualified_class"] + "::" + item["method"] for item in cases if not item["has_skip"]]


def _forbidden_import(name):
    low = name.lstrip("\\").lower()
    return any(low == bad or low.startswith(bad + "\\") for bad in _FORBIDDEN_IMPORTS_LOWER)


def static_reasons(content, path="designedTest.php"):
    """Pre-run static gate reasons for a designed PHPUnit test file."""
    tokens, close, complete, error, doc_comments, has_php = _tokenize(content)
    if not has_php:
        return ["does_not_parse", "missing <?php tag (line 1)"]
    if not complete:
        return ["does_not_parse", "%s (line %d)" % (error[0], error[1])]

    reasons = set()
    imports = []
    called = []
    has_assertion = False

    cases = _test_cases(tokens, close, doc_comments, content)
    stem = os.path.splitext(os.path.basename(str(path)))[0]
    runnable = [item for item in cases if not item["has_skip"]]
    if not runnable or (stem.lower().endswith("test")
                        and not any(item["class"].lower() == stem.lower() for item in runnable)):
        reasons.add("no_test_function")

    n = len(tokens)
    # Scan top-level and in-file `use` imports, forbidden calls, backticks, Reflection, Closure::bind, verifier markers.
    j = 0
    while j < n:
        kind, value, _, _, _ = tokens[j]
        # Backtick shell execution
        if kind == "backtick":
            called.append("backtick shell execution")
            j += 1
            continue
        # Verifier internals anywhere in strings or identifiers
        if kind in ("string", "name", "var") and value:
            low_val = value.lower()
            for marker in _VERIFIER_MARKERS:
                if marker in low_val:
                    called.append(marker)
        # `use` statements (skip closure `use ($x)` and `use function`/`use const` prefixes)
        if kind == "name" and value.lower() == "use" and not _punct(tokens, j - 1, "->", "?->", "::"):
            k = j + 1
            if _punct(tokens, k, "("):
                j += 1
                continue
            if _name(tokens, k) in ("function", "const"):
                k += 1
            prefix = ""
            while k < n and not _punct(tokens, k, ";"):
                qname, k = _qualified(tokens, k)
                if _punct(tokens, k, "{") and k in close:
                    prefix = qname.rstrip("\\") + "\\"
                    end_g = close[k]
                    g = k + 1
                    while g < end_g:
                        if _name(tokens, g) in ("function", "const"):
                            g += 1
                        sub, g = _qualified(tokens, g)
                        full = prefix + sub
                        if sub and _forbidden_import(full):
                            imports.append(full.lstrip("\\"))
                        while g < end_g and not _punct(tokens, g, ","):
                            g += 1
                        g += 1
                    k = end_g + 1
                    break
                if qname and _forbidden_import(qname):
                    imports.append(qname.lstrip("\\"))
                while k < n and not _punct(tokens, k, ",", ";"):
                    k += 1
                if _punct(tokens, k, ","):
                    k += 1
            j = k + 1 if _punct(tokens, k, ";") else k
            continue
        # `new ForbiddenClass(...)`
        if kind == "name" and value.lower() == "new" and not _punct(tokens, j - 1, "->", "?->", "::"):
            qname, _ = _qualified(tokens, j + 1)
            if qname and _forbidden_import(qname):
                called.append("new " + qname.lstrip("\\"))
            j += 1
            continue
        # `Closure::bind` / `Closure::bindTo` or `Mockery::...` / `Reflection*::...` / `\Symfony\Component\Process\Process::...`
        if kind == "name" and _punct(tokens, j + 1, "::") and j + 2 < n and tokens[j + 2][0] == "name":
            full_cls = _qualified_back(tokens, j)
            cls_tok = full_cls.lstrip("\\").lower()
            mem_tok = tokens[j + 2][1].lower()
            if cls_tok == "closure" and mem_tok in ("bind", "bindto"):
                called.append(full_cls.lstrip("\\") + "::" + tokens[j + 2][1])
            elif _forbidden_import(full_cls):
                called.append(full_cls.lstrip("\\") + "::" + tokens[j + 2][1])
        # Function or method call: `name(`
        if kind == "name" and _punct(tokens, j + 1, "(") and (j + 1) in close:
            low = value.lower()
            is_member = _punct(tokens, j - 1, "->", "?->", "::")
            is_decl = _name(tokens, j - 1) == "function" or (_punct(tokens, j - 1, "&") and _name(tokens, j - 2) == "function")
            if not is_decl:
                if _ASSERTION_RE.match(value):
                    if low != "fail" or not is_member or (
                            j >= 2 and tokens[j - 2][1].lower() in _FAIL_RECEIVERS):
                        has_assertion = True
                if low in _FORBIDDEN_METHOD_CALLS_LOWER or (not is_member and low in _FORBIDDEN_GLOBAL_CALLS_LOWER):
                    called.append(value)
                elif is_member and low == "bindto":
                    called.append("bindTo")
                elif not is_member and low in _IO_CALLS:
                    # Check if first argument is a remote URL literal
                    arg_idx = j + 2
                    if arg_idx < close[j + 1] and tokens[arg_idx][0] == "string" and _REMOTE_URL.match(tokens[arg_idx][1]):
                        called.append(value + "(remote URL)")
        j += 1

    if not has_assertion:
        reasons.add("no_assertion")
    named = {"forbidden_import": ("imports: ", imports), "forbidden_call": ("calls: ", called)}
    reasons |= {code for code, (_, items) in named.items() if items}
    listed = []
    for code in sorted(reasons):
        listed.append(code)
        if code in named:
            listed.append(named[code][0] + ", ".join(
                item[:MAX_NAME] for item in list(dict.fromkeys(named[code][1]))[:MAX_NAMED]))
    return listed


PROGRAM_HEAD = ('"""The rules a designed PHPUnit file obeys before it runs, as a program for its designer.\n\n'
                "    python3 " + SCRIPT + " <directory>/<file> ...\n\n"
                "<directory> is the payload's directory, where this leaf's files are written (" + SETTINGS + " names it).\n"
                "It prints what the harness would refuse each file for before it runs it, and runs none of them.\n"
                "What it prints is no verdict: the harness applies the rules itself to the files an answer lists.\n"
                '"""\n')


def script():
    """The standalone program the harness writes at SCRIPT in a PHPUnit designer's workspace."""
    import ast
    import inspect
    source = inspect.getsource(sys.modules[__name__])
    head = ast.parse(source).body[0]
    return PROGRAM_HEAD + "".join(source.splitlines(True)[head.end_lineno:])


def settings(directory, pattern, ending=None, benchmark=None):
    """JSON settings written at SETTINGS beside SCRIPT in a PHPUnit designer's workspace."""
    return json.dumps({"directory": directory, "pattern": pattern,
                       **({"ending": ending} if ending else {}),
                       **({"benchmark": benchmark} if benchmark else {})}, indent=1) + "\n"


def report(path, directory=None, pattern=None, root=None, ending=None, benchmark=None):
    """Run the pre-run PHPUnit checks on ``path`` and return ``(passes, lines)``."""
    name = path if root is None else os.path.relpath(os.path.realpath(path), os.path.realpath(root))
    name = name.replace(os.sep, "/")
    while name.startswith("./"):
        name = name[2:]
    base = name.rpartition("/")[2]
    is_bench = bool(benchmark and re.match(benchmark + r"\Z", base))
    if not is_php(name) or (not is_bench and pattern and not re.match(pattern + r"\Z", base)):
        return False, ["invalid_path: a designed file is named <name>%s, with lowercase letters, digits and "
                       "underscores before %s" % ((ending or "Test.php",) * 2)]
    if directory and (not name.startswith(directory) or "/" in name[len(directory):]):
        return False, ["invalid_path: write the file directly in " + directory]
    try:
        with open(path, "rb") as stream:
            data = stream.read(MAX_CONTENT_BYTES + 1)
        if len(data) > MAX_CONTENT_BYTES:
            return False, ["too_large: a file holds at most %d bytes" % MAX_CONTENT_BYTES]
        content = data.decode("utf-8")
    except (OSError, ValueError) as error:
        return False, ["unreadable: " + type(error).__name__]
    reasons = static_reasons(content, name)
    if is_bench:
        reasons = [item for item in reasons if item not in ("no_test_function", "no_assertion")]
    lines = []
    for item in reasons:
        if re.match(r"[a-z_]+\Z", item) or not lines:
            lines.append(item)
        else:
            lines[-1] += ": " + item
    return not reasons, lines


def main(arguments=None):
    arguments = sys.argv[1:] if arguments is None else arguments
    if not arguments:
        print("usage: python3 %s FILE ...   (the designed PHPUnit files to check)" % SCRIPT)
        return 2
    found = {}
    try:
        with io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.path.basename(SETTINGS)),
                     encoding="utf-8") as stream:
            found = json.load(stream)
    except (OSError, ValueError):
        pass
    found = found if isinstance(found, dict) else {}
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    refused = 0
    for path in arguments:
        passes, lines = report(path, found.get("directory"), found.get("pattern"), root,
                               found.get("ending") if isinstance(found.get("ending"), str) else None,
                               found.get("benchmark") if isinstance(found.get("benchmark"), str) else None)
        refused += not passes
        print(path + ": " + ("passes the rules before a run" if passes else "REFUSED before it would run"))
        for line in lines:
            print("    " + line)
    print("These are the rules the harness applies to a file before it runs it; it applies them itself to what "
          "you answer with. They say nothing of what only a run shows (passing on the original, repeating, the "
          "time, the knockout of the leaf).")
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
