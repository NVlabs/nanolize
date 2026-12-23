# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Static PHP declaration and import reader (reuses ``php_knockout.tokenize``).

Reads a PHP source or test file without executing PHP and extracts:
- ``complete``: whether strings, comments, heredocs and brackets balanced cleanly;
- ``namespace``: primary namespace declared in the file;
- ``declarations``: top-level classes, interfaces, traits, enums, functions and constants with
  their fully-qualified names and public method names;
- ``imports``: top-level/namespace ``use`` imports (classes, functions, constants, grouped
  ``use Ns\\{A, B as C};``), excluding closure ``use ($x)`` and trait ``use MyTrait;`` inside
  class bodies;
- ``dynamic``: whether the file uses ``class_alias(`` or ``eval(``, which can define classes
  outside static declarations.
"""
from __future__ import annotations

from pathlib import Path

from . import php_knockout

SUFFIXES = (".php",)
_DECL_TYPES = frozenset({"class", "interface", "trait", "enum"})
_MODIFIERS = frozenset({"public", "protected", "private", "static", "final", "abstract", "readonly"})


def _tok_name(tokens, j):
    return tokens[j][1].lower() if 0 <= j < len(tokens) and tokens[j][0] == "name" else None


def _tok_punct(tokens, j, *values):
    return 0 <= j < len(tokens) and tokens[j][0] == "punct" and (not values or tokens[j][1] in values)


def _qualified(tokens, start):
    n = len(tokens)
    k = start
    parts = []
    expect_name = False
    while k < n:
        if _tok_punct(tokens, k, "\\"):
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


def _public_methods(tokens, close, start, end):
    """Names of public (or default-visibility) methods declared directly in a class/interface/trait/enum body."""
    methods = []
    j = start
    while j < end:
        if _tok_punct(tokens, j, "{") and j in close:
            j = close[j] + 1
            continue
        if _tok_name(tokens, j) == "function" and not _tok_punct(tokens, j - 1, "->", "?->", "::"):
            mods = set()
            m = j - 1
            while m >= start and tokens[m][0] == "name" and tokens[m][1].lower() in _MODIFIERS:
                mods.add(tokens[m][1].lower())
                m -= 1
            k = j + 1
            if _tok_punct(tokens, k, "&"):
                k += 1
            if k < end and tokens[k][0] == "name":
                name = tokens[k][1]
                if "private" not in mods and "protected" not in mods and not name.startswith("__"):
                    methods.append(name)
                k += 1
                if _tok_punct(tokens, k, "(") and k in close:
                    k = close[k] + 1
                    while k < end and not _tok_punct(tokens, k, "{", ";"):
                        if _tok_punct(tokens, k, "(") and k in close:
                            k = close[k] + 1
                        else:
                            k += 1
                    if _tok_punct(tokens, k, "{") and k in close:
                        j = close[k] + 1
                        continue
        j += 1
    return methods


def read(text, path=""):
    """Read declarations and ``use`` imports from PHP source ``text``."""
    tokens, close, complete, _, _ = php_knockout.tokenize(text)
    if not complete:
        return {"complete": False, "namespace": "", "declarations": [], "imports": [], "dynamic": False}

    n = len(tokens)
    open_of = php_knockout._open_map(close)
    namespace = ""
    first_namespace = ""
    braced_ns = []   # [(close_idx, prev_ns)]
    containers = []  # [(close_idx, kind)]
    declarations = []
    imports = []
    dynamic = False

    j = 0
    while j < n:
        while containers and j > containers[-1][0]:
            containers.pop()
        while braced_ns and j > braced_ns[-1][0]:
            namespace = braced_ns.pop()[1]

        word = _tok_name(tokens, j)
        if word in ("class_alias", "eval") and _tok_punct(tokens, j + 1, "("):
            dynamic = True

        # Track namespace declarations
        if word == "namespace" and not _tok_punct(tokens, j - 1, "->", "?->", "::"):
            qname, k = _qualified(tokens, j + 1)
            ns_clean = qname.strip("\\")
            if _tok_punct(tokens, k, ";"):
                namespace = ns_clean
                if not first_namespace:
                    first_namespace = ns_clean
                j = k + 1
                continue
            if _tok_punct(tokens, k, "{") and k in close:
                braced_ns.append((close[k], namespace))
                namespace = ns_clean
                if not first_namespace:
                    first_namespace = ns_clean
                j = k + 1
                continue

        # Top-level/namespace `use` imports (skip class body trait `use` and closure `use ($x)`)
        if word == "use" and not containers and not _tok_punct(tokens, j - 1, "->", "?->", "::"):
            k = j + 1
            if _tok_punct(tokens, k, "("):
                j += 1
                continue
            kind = "class"
            if _tok_name(tokens, k) in ("function", "const"):
                kind = _tok_name(tokens, k)
                k += 1
            line = tokens[j][4]
            while k < n and not _tok_punct(tokens, k, ";"):
                qname, k = _qualified(tokens, k)
                if _tok_punct(tokens, k, "{") and k in close:
                    prefix = qname.strip("\\") + "\\"
                    end_g = close[k]
                    g = k + 1
                    while g < end_g:
                        sub_kind = kind
                        if _tok_name(tokens, g) in ("function", "const"):
                            sub_kind = _tok_name(tokens, g)
                            g += 1
                        sub, g = _qualified(tokens, g)
                        alias = None
                        if _tok_name(tokens, g) == "as" and g + 1 < end_g and tokens[g + 1][0] == "name":
                            alias = tokens[g + 1][1]
                            g += 2
                        full = (prefix + sub.lstrip("\\")).strip("\\")
                        if sub and full:
                            imports.append({
                                "kind": sub_kind,
                                "name": full,
                                "as": alias or full.rsplit("\\", 1)[-1],
                                "line": line,
                                "conditional": False,
                            })
                        while g < end_g and not _tok_punct(tokens, g, ","):
                            g += 1
                        g += 1
                    k = end_g + 1
                    break
                alias = None
                if _tok_name(tokens, k) == "as" and k + 1 < n and tokens[k + 1][0] == "name":
                    alias = tokens[k + 1][1]
                    k += 2
                full = qname.strip("\\")
                if full:
                    imports.append({
                        "kind": kind,
                        "name": full,
                        "as": alias or full.rsplit("\\", 1)[-1],
                        "line": line,
                        "conditional": False,
                    })
                while k < n and not _tok_punct(tokens, k, ",", ";"):
                    k += 1
                if _tok_punct(tokens, k, ","):
                    k += 1
            j = k + 1
            continue

        # Top-level/namespace class, interface, trait, enum declarations
        if word in _DECL_TYPES and not containers and not _tok_punct(tokens, j - 1, "->", "?->", "::"):
            if word == "class" and php_knockout._is_anonymous_class(tokens, open_of, j):
                k = j + 1
                if _tok_punct(tokens, k, "(") and k in close:
                    k = close[k] + 1
                while k < n and not _tok_punct(tokens, k, "{", ";"):
                    if _tok_punct(tokens, k, "(") and k in close:
                        k = close[k] + 1
                    else:
                        k += 1
                if _tok_punct(tokens, k, "{") and k in close:
                    containers.append((close[k], "anonymous"))
                j = k + 1
                continue
            if j + 1 < n and tokens[j + 1][0] == "name":
                name = tokens[j + 1][1]
                k = j + 2
                while k < n and not _tok_punct(tokens, k, "{", ";"):
                    k += 1
                methods = []
                if _tok_punct(tokens, k, "{") and k in close:
                    body_end = close[k]
                    methods = _public_methods(tokens, close, k + 1, body_end)
                    containers.append((body_end, word))
                fqcn = (namespace + "\\" + name) if namespace else name
                declarations.append({
                    "kind": word,
                    "name": name,
                    "qualified": fqcn,
                    "line": tokens[j][4],
                    "methods": methods,
                })
                j = k + 1
                continue

        # Top-level/namespace concrete function declarations (not closures, not methods)
        if word == "function" and not containers and not _tok_punct(tokens, j - 1, "->", "?->", "::") \
                and _tok_name(tokens, j - 1) not in ("use", "const"):
            k = j + 1
            if _tok_punct(tokens, k, "&"):
                k += 1
            if k < n and tokens[k][0] == "name" and _tok_punct(tokens, k + 1, "(") and (k + 1) in close:
                name = tokens[k][1]
                fqcn = (namespace + "\\" + name) if namespace else name
                declarations.append({
                    "kind": "function",
                    "name": name,
                    "qualified": fqcn,
                    "line": tokens[j][4],
                    "methods": [],
                })
                # Skip past body so inner closures aren't treated as top-level
                m = close[k + 1] + 1
                while m < n and not _tok_punct(tokens, m, "{", ";"):
                    if _tok_punct(tokens, m, "(") and m in close:
                        m = close[m] + 1
                    else:
                        m += 1
                if _tok_punct(tokens, m, "{") and m in close:
                    j = close[m] + 1
                    continue
        j += 1

    return {
        "complete": True,
        "namespace": first_namespace,
        "declarations": declarations,
        "imports": imports,
        "dynamic": dynamic,
    }


def reads(path):
    """Whether ``path`` is a PHP source file read by this module."""
    return php_knockout.is_source(path)


def symbol_index(root, files, max_bytes=2 * 1024 * 1024):
    """Map lower-cased PHP FQCN/function names to ``{path, qualified, kind, methods}`` for PHP files in ``files``."""
    root = Path(root)
    index = {}
    dynamic_any = False
    for rel in sorted(files):
        if not php_knockout.is_source(rel):
            continue
        target = root / rel
        try:
            if target.is_symlink() or not target.is_file() or target.stat().st_size > max_bytes:
                continue
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        rec = read(text, rel)
        if not rec["complete"] or rec["dynamic"]:
            dynamic_any = True
        for decl in rec["declarations"]:
            index.setdefault(decl["qualified"].lower(), []).append({
                "path": rel,
                "qualified": decl["qualified"],
                "kind": decl["kind"],
                "methods": decl["methods"],
            })
    return index, dynamic_any


def table(root, files, paths, max_bytes=2 * 1024 * 1024):
    """Import table rows for PHP files ``paths`` resolved against symbols declared in ``files``:
    ``{"rows": [...], "undecided": {path: why}}``, matching the schema of ``es_imports.table``."""
    root = Path(root)
    php_files = [rel for rel in sorted(set(files)) if reads(rel)]
    index, _ = symbol_index(root, php_files, max_bytes=max_bytes)
    rows, undecided = [], {}
    for rel in sorted(path for path in set(paths) if reads(path)):
        target = root / rel
        try:
            if target.is_symlink() or not target.is_file() or target.stat().st_size > max_bytes:
                undecided[rel] = "unread"
                continue
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            undecided[rel] = "unread"
            continue
        rec = read(text, rel)
        if not rec["complete"]:
            undecided[rel] = "incomplete"
            continue
        for item in rec["imports"]:
            module = item["name"]
            targets = sorted({entry["path"] for entry in index.get(module.lower(), ()) if entry["path"] != rel})
            short = module.rsplit("\\", 1)[-1]
            rows.append({
                "path": rel,
                "line": item["line"],
                "end_line": item["line"],
                "module": module,
                "names": [short] if short else [],
                "form": "names",
                "how": "use",
                "inside": False,
                "type_only": False,
                "local": bool(targets),
                "local_targets": targets,
            })
    return {"rows": rows, "undecided": undecided}


def imported_files(root, inventory, sources):
    """[the files of ``inventory`` one import names] for each PHP ``use`` import in ``sources``."""
    asked = [path for path in sorted(sources) if reads(path)]
    if not asked:
        return []
    found = table(root, set(inventory) | set(sources), asked)
    return [named for row in found["rows"]
            if (named := [target for target in row["local_targets"] if target in inventory])]
