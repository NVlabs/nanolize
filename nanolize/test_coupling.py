# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Read-only static detection of native test coupling to internal production symbols,
plus frozen production-symbol indexing for zero-leakage compiler diagnostic verification.

Covers:
1. Go same-package tests (``package p`` vs external ``package p_test``), honoring
   ``GOOS``/``GOARCH`` filename suffixes and ``//go:build`` / ``// +build`` tags,
   comment/string masking, test-package declarations, lexical block shadowing, and
   receiver-qualified methods vs free functions.
2. C/C++ whitebox tests that ``#include`` production ``.c/.cc/.cpp`` implementation
   files directly and reference internal ``static`` functions or globals.
3. Production-only symbol indexing on ``plan["inventory"]`` so compiler ``undefined`` /
   ``undeclared`` diagnostics only disclose identifiers independently verified in the
   frozen original production source (never leaking test variables or assertions).
"""

from __future__ import annotations

import os
import platform
import posixpath
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

MAX_SOURCE_BYTES = 2 * 1024 * 1024

_KNOWN_GOOS = frozenset({
    "aix", "android", "darwin", "dragonfly", "freebsd", "hurd", "illumos", "ios",
    "js", "linux", "nacl", "netbsd", "openbsd", "plan9", "solaris", "wasip1", "windows", "zos",
})
_UNIX_GOOS = frozenset({
    "aix", "android", "darwin", "dragonfly", "freebsd", "hurd", "illumos", "ios",
    "linux", "netbsd", "openbsd", "solaris",
})
_KNOWN_GOARCH = frozenset({
    "386", "amd64", "amd64p32", "arm", "armbe", "arm64", "arm64be", "loong64",
    "mips", "mipsle", "mips64", "mips64le", "mips64p32", "mips64p32le", "ppc",
    "ppc64", "ppc64le", "riscv", "riscv64", "s390", "s390x", "sparc", "sparc64", "wasm",
})

_GO_KEYWORDS_AND_BUILTINS = frozenset({
    # Keywords
    "break", "default", "func", "interface", "select", "case", "defer", "go",
    "map", "struct", "chan", "else", "goto", "package", "switch", "const",
    "fallthrough", "if", "range", "type", "continue", "for", "import", "return", "var",
    # Predeclared types, constants, functions
    "any", "bool", "byte", "comparable", "complex64", "complex128", "error",
    "float32", "float64", "int", "int8", "int16", "int32", "int64", "rune",
    "string", "uint", "uint8", "uint16", "uint32", "uint64", "uintptr",
    "true", "false", "iota", "nil",
    "append", "cap", "clear", "close", "complex", "copy", "delete", "imag",
    "len", "make", "max", "min", "new", "panic", "print", "println", "real", "recover",
    "_",
})

_GO_PKG_DECL_RE = re.compile(r"^\s*package\s+([A-Za-z_][A-Za-z0-9_]*)\b", re.M)
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _extract_go_check_configs(plan: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Extract Go target configurations (GOOS, GOARCH, CGO_ENABLED, build tags) from retained checks."""
    plat = sys.platform.lower()
    host_goos = (
        "linux" if plat.startswith("linux")
        else "darwin" if plat == "darwin"
        else "windows" if plat in ("win32", "cygwin", "msys")
        else "freebsd" if "freebsd" in plat
        else "linux"
    )
    mach = platform.machine().lower()
    host_goarch = (
        "amd64" if mach in ("x86_64", "amd64")
        else "arm64" if mach in ("aarch64", "arm64")
        else "386" if mach in ("i386", "i686", "x86")
        else "amd64"
    )
    env_goos = os.environ.get("GOOS", "").strip() or host_goos
    env_goarch = os.environ.get("GOARCH", "").strip() or host_goarch
    env_cgo = os.environ.get("CGO_ENABLED", "").strip() != "0"

    def _parse_tags_from_tokens(tokens: list[str]) -> set[str]:
        found: set[str] = set()
        i = 0
        while i < len(tokens):
            tok = str(tokens[i])
            if tok in ("-tags", "--tags") and i + 1 < len(tokens):
                for part in re.split(r"[,\s]+", str(tokens[i + 1]).strip()):
                    if part:
                        found.add(part)
                i += 2
                continue
            for pfx in ("-tags=", "--tags="):
                if tok.startswith(pfx):
                    for part in re.split(r"[,\s]+", tok[len(pfx) :].strip().strip("\"'")):
                        if part:
                            found.add(part)
            i += 1
        return found

    kept = set(((plan or {}).get("selection") or {}).get("kept") or ())
    configs: list[dict[str, Any]] = []
    for chk in ((plan or {}).get("manifest") or {}).get("checks") or ():
        if not isinstance(chk, dict) or chk.get("count") is True:
            continue
        declared = set(chk.get("capabilities") or ())
        if kept and declared and not (declared & kept):
            continue
        argv = [str(a) for a in (chk.get("argv") or ()) if isinstance(a, (str, int, float))]
        is_go_chk = any(PurePosixPath(a).name == "go" for a in argv[:3]) or any("go test" in a for a in argv)
        env = chk.get("env") if isinstance(chk.get("env"), dict) else {}
        if not is_go_chk and not any(k in env for k in ("GOOS", "GOARCH", "CGO_ENABLED", "GOFLAGS")):
            continue
        c_goos = (str(env.get("GOOS") or "").strip()) or env_goos
        c_goarch = (str(env.get("GOARCH") or "").strip()) or env_goarch
        cgo_raw = str(env.get("CGO_ENABLED") if "CGO_ENABLED" in env else ("1" if env_cgo else "0")).strip()
        c_cgo = cgo_raw != "0"
        goflags = str(env.get("GOFLAGS") or "").split()
        c_tags = _parse_tags_from_tokens(argv) | _parse_tags_from_tokens(goflags)
        cfg_item = {"goos": c_goos, "goarch": c_goarch, "cgo": c_cgo, "tags": sorted(c_tags)}
        if cfg_item not in configs:
            configs.append(cfg_item)

    if not configs:
        configs.append({"goos": env_goos, "goarch": env_goarch, "cgo": env_cgo, "tags": []})
    return configs


def _default_go_env(plan: dict[str, Any] | None = None) -> tuple[str, str]:
    cfg0 = _extract_go_check_configs(plan)[0]
    return cfg0["goos"], cfg0["goarch"]


_GO_MINOR_CACHE: dict[tuple[str, float], int | None] = {}


def _detect_target_go_minor(root_path: Path | None, plan: dict[str, Any] | None) -> int | None:
    """Detect target Go 1.<minor> release strictly from pinned manifest toolchain or ``go.mod`` (never host PATH)."""
    kept = set(((plan or {}).get("selection") or {}).get("kept") or ())
    for chk in ((plan or {}).get("manifest") or {}).get("checks") or ():
        if not isinstance(chk, dict) or chk.get("count") is True:
            continue
        declared = set(chk.get("capabilities") or ())
        if kept and declared and not (declared & kept):
            continue
        argv = [str(a) for a in (chk.get("argv") or ()) if isinstance(a, (str, int, float))]
        if not argv:
            continue
        chk_env = chk.get("env") if isinstance(chk.get("env"), dict) else {}
        cand_exe: Path | None = None
        exe0 = Path(argv[0])
        if exe0.name.lower() in ("go", "go.exe") and exe0.is_absolute() and exe0.is_file():
            cand_exe = exe0
        elif exe0.name.lower() in ("go", "go.exe") and chk_env.get("PATH"):
            for pdir in str(chk_env.get("PATH") or "").split(os.pathsep):
                p = Path(pdir) / exe0.name
                if pdir and p.is_file():
                    cand_exe = p
                    break
        if cand_exe is not None:
            try:
                rp = str(cand_exe.resolve())
                mt = cand_exe.stat().st_mtime
                ckey = (rp, mt)
            except OSError:
                ckey = None
            if ckey is not None and ckey in _GO_MINOR_CACHE:
                if _GO_MINOR_CACHE[ckey] is not None:
                    return _GO_MINOR_CACHE[ckey]
            elif ckey is not None:
                try:
                    proc = subprocess.run([rp, "version"], capture_output=True, text=True, timeout=2)
                    m_ver = re.search(r"\bgo1\.(\d+)\b", proc.stdout or "")
                    val = int(m_ver.group(1)) if (proc.returncode == 0 and m_ver) else None
                except (OSError, subprocess.SubprocessError, ValueError):
                    val = None
                _GO_MINOR_CACHE[ckey] = val
                if val is not None:
                    return val

    if root_path is not None and (root_path / "go.mod").is_file():
        gomod = _read_bounded(root_path, "go.mod") or ""
        m_tc = re.search(r"^\s*toolchain\s+go1\.(\d+)\b", gomod, re.M)
        m_go = re.search(r"^\s*go\s+1\.(\d+)\b", gomod, re.M)
        minors = [int(m.group(1)) for m in (m_tc, m_go) if m]
        if minors:
            return max(minors)
    return None


def _active_go_tags(
    goos: str,
    goarch: str,
    extra_tags: Iterable[str] = (),
    *,
    cgo: bool = True,
    go_minor: int | None = None,
) -> set[str]:
    tags = {goos, goarch, *(str(t).strip() for t in (extra_tags or ()) if str(t).strip())}
    if cgo:
        tags.add("cgo")
    if goos in _UNIX_GOOS:
        tags.add("unix")
    if go_minor is not None and go_minor >= 1:
        for minor in range(1, go_minor + 1):
            tags.add(f"go1.{minor}")
    return tags


def _eval_go_build_expr(expr: str, active_tags: set[str]) -> bool:
    """Evaluate a ``//go:build`` boolean expression against ``active_tags``."""
    tokens = re.findall(r"\|\||&&|!|\(|\)|[A-Za-z0-9_.-]+", expr)
    if not tokens:
        return True
    pos = 0

    def parse_or() -> bool:
        val = parse_and()
        nonlocal pos
        while pos < len(tokens) and tokens[pos] == "||":
            pos += 1
            rhs = parse_and()
            val = val or rhs
        return val

    def parse_and() -> bool:
        val = parse_unary()
        nonlocal pos
        while pos < len(tokens) and tokens[pos] == "&&":
            pos += 1
            rhs = parse_unary()
            val = val and rhs
        return val

    def parse_unary() -> bool:
        nonlocal pos
        if pos < len(tokens) and tokens[pos] == "!":
            pos += 1
            return not parse_unary()
        if pos < len(tokens) and tokens[pos] == "(":
            pos += 1
            val = parse_or()
            if pos < len(tokens) and tokens[pos] == ")":
                pos += 1
            return val
        if pos < len(tokens):
            atom = tokens[pos]
            pos += 1
            if atom == "ignore":
                return False
            return atom in active_tags
        return True

    try:
        res = parse_or()
        return res
    except RecursionError:
        return False


def _eval_plus_build_lines(plus_build_lines: list[str], active_tags: set[str]) -> bool:
    for pl in plus_build_lines:
        or_clauses = pl.split()
        if not or_clauses:
            continue
        line_ok = False
        for clause in or_clauses:
            and_atoms = clause.split(",")
            clause_ok = True
            for atom in and_atoms:
                if not atom:
                    continue
                neg = atom.startswith("!")
                tag = atom[1:] if neg else atom
                if tag == "ignore" and not neg:
                    clause_ok = False
                    break
                hit = tag in active_tags
                if (not hit and not neg) or (hit and neg):
                    clause_ok = False
                    break
            if clause_ok:
                line_ok = True
                break
        if not line_ok:
            return False
    return True


def _go_file_activation_state(
    rel_path: str,
    raw_text: str,
    goos: str,
    goarch: str,
    extra_tags: Iterable[str] = (),
    *,
    cgo: bool = True,
    go_minor: int | None = None,
) -> str:
    """Return ``'active'``, ``'inactive'``, or ``'uncertain'`` (when dependent on unknown Go release tags)."""
    name = PurePosixPath(rel_path).name
    if name.startswith(("_", ".")):
        return "inactive"
    stem = name[:-len("_test.go")] if name.endswith("_test.go") else name[:-len(".go")]
    parts = stem.split("_")
    if len(parts) >= 2:
        last = parts[-1]
        prev = parts[-2] if len(parts) >= 3 else ""
        if prev in _KNOWN_GOOS and last in _KNOWN_GOARCH:
            if prev != goos or last != goarch:
                return "inactive"
        elif last in _KNOWN_GOOS:
            if last != goos:
                return "inactive"
        elif last == "unix":
            if goos not in _UNIX_GOOS:
                return "inactive"
        elif last in _KNOWN_GOARCH:
            if last != goarch:
                return "inactive"

    go_build_exprs: list[str] = []
    plus_build_lines: list[str] = []
    for raw_ln in raw_text.splitlines():
        s = raw_ln.strip()
        if not s:
            continue
        if s.startswith("package "):
            break
        if s.startswith("//go:build"):
            go_build_exprs.append(s[len("//go:build"):].strip())
        elif s.startswith("// +build") or s.startswith("//+build"):
            idx = s.find("+build")
            plus_build_lines.append(s[idx + len("+build"):].strip())
        elif not s.startswith("//") and not s.startswith("/*"):
            break

    if not go_build_exprs and not plus_build_lines:
        return "active"

    def _eval_with_tags(tset: set[str]) -> bool:
        if go_build_exprs:
            return all(_eval_go_build_expr(e, tset) for e in go_build_exprs)
        return _eval_plus_build_lines(plus_build_lines, tset)

    if go_minor is not None:
        return "active" if _eval_with_tags(_active_go_tags(goos, goarch, extra_tags, cgo=cgo, go_minor=go_minor)) else "inactive"

    combined_directives = "\n".join([*go_build_exprs, *plus_build_lines])
    mentioned_minors = [int(m) for m in re.findall(r"\bgo1\.(\d+)\b", combined_directives)]
    base_tags = _active_go_tags(goos, goarch, extra_tags, cgo=cgo, go_minor=None)
    if not mentioned_minors:
        return "active" if _eval_with_tags(base_tags) else "inactive"
    hi_tags = base_tags | {f"go1.{m}" for m in range(1, max(mentioned_minors) + 1)}
    lo_ok = _eval_with_tags(base_tags)
    hi_ok = _eval_with_tags(hi_tags)
    if lo_ok and hi_ok:
        return "active"
    if not lo_ok and not hi_ok:
        return "inactive"
    return "uncertain"


def _go_file_is_active(
    rel_path: str,
    raw_text: str,
    goos: str,
    goarch: str,
    extra_tags: Iterable[str] = (),
    *,
    cgo: bool = True,
    go_minor: int | None = None,
) -> bool:
    """Check Go filename rules (ignoring leading ``_``/``.``), GOOS/GOARCH suffixes, and build tags."""
    return _go_file_activation_state(
        rel_path, raw_text, goos, goarch, extra_tags, cgo=cgo, go_minor=go_minor
    ) != "inactive"


def _mask_go_comments_and_strings(text: str) -> str:
    """Replace Go comments, strings, raw strings, and rune literals with spaces, preserving newlines."""
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            end = text.find("\n", i + 2)
            if end < 0:
                out.append(" " * (n - i))
                break
            out.append(" " * (end - i))
            i = end
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            seg = text[i:] if end < 0 else text[i : end + 2]
            out.append("".join("\n" if c == "\n" else " " for c in seg))
            if end < 0:
                break
            i = end + 2
            continue
        if ch == "`":
            end = text.find("`", i + 1)
            seg = text[i:] if end < 0 else text[i : end + 1]
            out.append("".join("\n" if c == "\n" else " " for c in seg))
            if end < 0:
                break
            i = end + 1
            continue
        if ch in ('"', "'"):
            quote = ch
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == quote or text[j] == "\n":
                    j += 1 if text[j] == quote else 0
                    break
                j += 1
            seg = text[i:j]
            out.append(quote + (" " * max(0, len(seg) - 2)) + (quote if len(seg) >= 2 else ""))
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _is_go_unexported(name: str) -> bool:
    return bool(name) and name != "_" and (name[0].islower() or name[0] == "_")


def _read_bounded(root: Path, rel: str) -> str | None:
    p = root / rel
    try:
        if not p.is_file() or p.is_symlink() or p.stat().st_size > MAX_SOURCE_BYTES:
            return None
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _extract_balanced_parens(text: str, open_idx: int) -> tuple[str, int]:
    """Given ``text[open_idx] == '('``, return ``(inner_text, close_idx)``."""
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        c = text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i], i
        i += 1
    return text[open_idx + 1 :], n - 1


def _parse_go_param_names(param_list: str) -> set[str]:
    """Extract parameter/receiver variable names from a Go ``(...)`` signature list."""
    if not param_list.strip():
        return set()
    # Split top-level commas (ignoring nested (), [], {})
    segs: list[str] = []
    cur: list[str] = []
    d_par = d_brk = d_brc = 0
    for ch in param_list:
        if ch == "(":
            d_par += 1
        elif ch == ")":
            d_par = max(0, d_par - 1)
        elif ch == "[":
            d_brk += 1
        elif ch == "]":
            d_brk = max(0, d_brk - 1)
        elif ch == "{":
            d_brc += 1
        elif ch == "}":
            d_brc = max(0, d_brc - 1)
        if ch == "," and d_par == 0 and d_brk == 0 and d_brc == 0:
            segs.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur:
        segs.append("".join(cur).strip())

    # In Go, `func(a, b int)` has `a` as a bare identifier followed by `b int`.
    # Conversely `func(int, string)` has bare type names with NO trailing type!
    # Check if any segment has >= 2 top-level tokens (`name Type`), which indicates named params.
    parsed_segs: list[list[str]] = []
    any_has_explicit_type = False
    for seg in segs:
        if not seg:
            continue
        # Collapse nested brackets/parens/structs in type part
        words = re.findall(r"\.\.\.|[*&\[]|[A-Za-z_][A-Za-z0-9_.]*", seg)
        parsed_segs.append(words)
        if len(words) >= 2 and _IDENT_RE.fullmatch(words[0]):
            any_has_explicit_type = True

    if not any_has_explicit_type:
        return set()
    names: set[str] = set()
    pending_bare: list[str] = []
    for words in parsed_segs:
        if not words:
            continue
        if len(words) == 1 and _IDENT_RE.fullmatch(words[0]):
            pending_bare.append(words[0])
        elif len(words) >= 2 and _IDENT_RE.fullmatch(words[0]):
            for b in pending_bare:
                if b != "_":
                    names.add(b)
            pending_bare.clear()
            if words[0] != "_":
                names.add(words[0])
        else:
            pending_bare.clear()
    return names


def _parse_go_receiver_type(recv_inner: str) -> str:
    tokens = _IDENT_RE.findall(recv_inner)
    if not tokens:
        return ""
    # `r *MyType` -> tokens=['r', 'MyType']; `*MyType` -> tokens=['MyType']; `r *MyType[T]` -> ['r', 'MyType', 'T']
    raw = recv_inner.strip()
    if "[" in raw:
        raw = raw.split("[", 1)[0].strip()
    toks = _IDENT_RE.findall(raw)
    return toks[-1] if toks else ""


def _parse_go_imports_aliases(raw_text: str, masked_text: str) -> set[str]:
    """Return local package identifier aliases imported by a Go file."""
    aliases: set[str] = set()
    # Match single-line imports on raw_text using line structure from masked_text
    for m in re.finditer(r'^\s*import\s+(?:([A-Za-z_.][A-Za-z0-9_]*)\s+)?["`]([^"`\n]+)["`]', raw_text, re.M):
        alias, path = m.group(1), m.group(2).strip()
        if alias in (".", "_"):
            continue
        local = alias or path.rsplit("/", 1)[-1]
        local = local.split("-", 1)[0]
        if _IDENT_RE.fullmatch(local):
            aliases.add(local)
    for blk in re.finditer(r"^\s*import\s*\((.*?)\)", raw_text, re.M | re.S):
        for ln in blk.group(1).splitlines():
            s = ln.split("//", 1)[0].strip()
            if not s:
                continue
            m = re.match(r'^(?:([A-Za-z_.][A-Za-z0-9_]*)\s+)?["`]([^"`]+)["`]', s)
            if m:
                alias, path = m.group(1), m.group(2).strip()
                if alias in (".", "_"):
                    continue
                local = alias or path.rsplit("/", 1)[-1]
                local = local.split("-", 1)[0]
                if _IDENT_RE.fullmatch(local):
                    aliases.add(local)
    return aliases


def _split_top_level_commas(text: str) -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    dp = db = dc = 0
    for ch in text:
        if ch == "(":
            dp += 1
        elif ch == ")":
            dp = max(0, dp - 1)
        elif ch == "[":
            db += 1
        elif ch == "]":
            db = max(0, db - 1)
        elif ch == "{":
            dc += 1
        elif ch == "}":
            dc = max(0, dc - 1)
        if ch == "," and dp == 0 and db == 0 and dc == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur).strip())
    return parts


def _extract_go_var_names(lhs: str) -> list[str]:
    """Extract declared variable/constant names from Go ``a, b Type`` or ``a, b`` LHS."""
    segs = _split_top_level_commas(lhs)
    names: list[str] = []
    for seg in segs:
        if not seg:
            continue
        # Only the leading identifier of each top-level comma segment is the variable name
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\b", seg)
        if m and m.group(1) not in _GO_KEYWORDS_AND_BUILTINS:
            names.append(m.group(1))
    return names


def _extract_go_top_level_decls(rel: str, raw_text: str, masked: str) -> dict[str, Any]:
    """Extract package-level functions, methods, types, vars, and consts at brace depth 0."""
    funcs: dict[str, dict[str, Any]] = {}
    methods: dict[tuple[str, str], dict[str, Any]] = {}
    types: dict[str, dict[str, Any]] = {}
    values: dict[str, dict[str, Any]] = {}

    lines_raw = raw_text.splitlines()
    lines_msk = masked.splitlines()
    brc_depth = 0
    par_block_kind: str | None = None

    i = 0
    n_lines = len(lines_msk)
    while i < n_lines:
        ln = lines_msk[i]
        stripped = ln.strip()
        lineno = i + 1

        if brc_depth == 0 and par_block_kind is not None:
            if stripped.startswith(")"):
                par_block_kind = None
            elif par_block_kind in ("var", "const"):
                lhs = stripped.split("=", 1)[0].strip()
                for vname in _extract_go_var_names(lhs):
                    values.setdefault(vname, {
                        "name": vname,
                        "kind": par_block_kind,
                        "signature": f"{par_block_kind} {vname}",
                        "file": rel,
                        "line": lineno,
                        "exported": vname[0].isupper(),
                    })
            elif par_block_kind == "type":
                m_t = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\b", stripped)
                if m_t and m_t.group(1) not in _GO_KEYWORDS_AND_BUILTINS:
                    tname = m_t.group(1)
                    types.setdefault(tname, {
                        "name": tname,
                        "kind": "type",
                        "signature": f"type {tname}",
                        "file": rel,
                        "line": lineno,
                        "exported": tname[0].isupper(),
                    })

        elif brc_depth == 0 and stripped:
            m_blk = re.match(r"^(var|const|type)\s*\(\s*$", stripped)
            if m_blk:
                par_block_kind = m_blk.group(1)
            elif stripped.startswith("func ") or stripped.startswith("func("):
                # Reconstruct full signature header up to opening `{` (or newline if extern decl)
                header_raw = lines_raw[i].strip()
                j = i
                while "{" not in lines_msk[j] and j + 1 < n_lines and not lines_msk[j + 1].strip().startswith("func "):
                    j += 1
                    header_raw += " " + lines_raw[j].strip()
                sig_clean = " ".join(header_raw.split("{", 1)[0].split())
                # Parse receiver vs function name on masked text slice
                chunk_msk = "\n".join(lines_msk[i : j + 1])
                pos_after_func = chunk_msk.find("func") + 4
                while pos_after_func < len(chunk_msk) and chunk_msk[pos_after_func].isspace():
                    pos_after_func += 1
                if pos_after_func < len(chunk_msk) and chunk_msk[pos_after_func] == "(":
                    recv_inner, close_idx = _extract_balanced_parens(chunk_msk, pos_after_func)
                    recv_type = _parse_go_receiver_type(recv_inner)
                    rest = chunk_msk[close_idx + 1 :].lstrip()
                    m_mn = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)", rest)
                    if m_mn and recv_type:
                        mname = m_mn.group(1)
                        methods.setdefault((recv_type, mname), {
                            "name": mname,
                            "receiver": recv_type,
                            "kind": "method",
                            "signature": sig_clean[:180],
                            "file": rel,
                            "line": lineno,
                            "exported": mname[0].isupper() and recv_type[0].isupper(),
                        })
                else:
                    m_fn = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)", chunk_msk[pos_after_func:])
                    if m_fn:
                        fname = m_fn.group(1)
                        funcs.setdefault(fname, {
                            "name": fname,
                            "kind": "func",
                            "signature": sig_clean[:180],
                            "file": rel,
                            "line": lineno,
                            "exported": fname[0].isupper(),
                        })
            else:
                m_t1 = re.match(r"^type\s+([A-Za-z_][A-Za-z0-9_]*)\b", stripped)
                if m_t1:
                    tname = m_t1.group(1)
                    types.setdefault(tname, {
                        "name": tname,
                        "kind": "type",
                        "signature": f"type {tname}",
                        "file": rel,
                        "line": lineno,
                        "exported": tname[0].isupper(),
                    })
                else:
                    m_vc = re.match(r"^(var|const)\s+(.+)$", stripped)
                    if m_vc:
                        vkind, vrest = m_vc.group(1), m_vc.group(2)
                        lhs = vrest.split("=", 1)[0].strip()
                        for vname in _extract_go_var_names(lhs):
                            values.setdefault(vname, {
                                "name": vname,
                                "kind": vkind,
                                "signature": f"{vkind} {vname}",
                                "file": rel,
                                "line": lineno,
                                "exported": vname[0].isupper(),
                            })

        brc_depth += ln.count("{") - ln.count("}")
        if brc_depth < 0:
            brc_depth = 0
        i += 1

    return {"funcs": funcs, "methods": methods, "types": types, "values": values}


def _scan_go_same_package_test_refs(
    test_rel: str,
    raw_text: str,
    masked: str,
    *,
    prod_unexported: dict[str, dict[str, Any]],
    prod_unexported_methods: dict[str, list[dict[str, Any]]],
    prod_all_types: set[str],
    test_pkg_decls: set[str],
    test_pkg_methods: set[tuple[str, str]],
) -> list[dict[str, Any]]:
    """Scan a same-package Go test file for unshadowed references to unexported production symbols."""
    import_aliases = _parse_go_imports_aliases(raw_text, masked)
    excluded_globals = _GO_KEYWORDS_AND_BUILTINS | test_pkg_decls | import_aliases

    # Tokenize masked text into identifiers, punctuation, and newlines with line tracking
    tok_re = re.compile(r"\n|:=|\.\.\.|[A-Za-z_][A-Za-z0-9_]*|[{}()\[\].,;:=*&]")
    tokens: list[tuple[str, int, int]] = []
    line_no = 1
    for m in tok_re.finditer(masked):
        tok = m.group(0)
        if tok == "\n":
            line_no += 1
            continue
        tokens.append((tok, line_no, m.start()))

    scope_stack: list[set[str]] = [set()]
    type_env_stack: list[dict[str, str]] = [{}]
    pending_func_locals: set[str] = set()
    composite_brace_depths: dict[int, str] = {}
    last_closed_composite: tuple[int, str] | None = None
    # Control-statement header (`if x := 1; x > 0 { ... }`, `for`, `switch`, `select`):
    # bindings made in the header live only across that header and its body/else chain.
    in_ctrl_header = False
    ctrl_paren_depth = 0
    pending_ctrl_locals: set[str] = set()
    pending_ctrl_types: dict[str, str] = {}
    ctrl_body_depths: dict[int, tuple[set[str], dict[str, str]]] = {}
    hits: list[dict[str, Any]] = []

    def is_shadowed(name: str) -> bool:
        if name in excluded_globals or name in pending_ctrl_locals:
            return True
        return any(name in sc for sc in scope_stack)

    def lookup_local_type(name: str) -> str:
        if name in pending_ctrl_types:
            return pending_ctrl_types[name]
        for tenv in reversed(type_env_stack):
            if name in tenv:
                return tenv[name]
        return ""

    n = len(tokens)
    idx = 0
    while idx < n:
        tok, lno, pos = tokens[idx]

        # Track `func` headers (top-level or closure literal) to bind receiver, params, named returns
        if tok == "func":
            p_idx = idx + 1
            func_locals: set[str] = set()
            # Optional receiver `(r *T)` for method
            if p_idx < n and tokens[p_idx][0] == "(":
                raw_open = tokens[p_idx][2]
                recv_inner, raw_close = _extract_balanced_parens(masked, raw_open)
                func_locals |= _parse_go_param_names(recv_inner)
                while p_idx < n and tokens[p_idx][2] <= raw_close:
                    p_idx += 1
            # Optional function name + optional generic `[T any]`
            if p_idx < n and _IDENT_RE.fullmatch(tokens[p_idx][0]) and tokens[p_idx][0] not in _GO_KEYWORDS_AND_BUILTINS:
                p_idx += 1
            if p_idx < n and tokens[p_idx][0] == "[":
                d_b = 1
                p_idx += 1
                while p_idx < n and d_b > 0:
                    if tokens[p_idx][0] == "[":
                        d_b += 1
                    elif tokens[p_idx][0] == "]":
                        d_b -= 1
                    p_idx += 1
            # Params `(...)`
            if p_idx < n and tokens[p_idx][0] == "(":
                raw_open = tokens[p_idx][2]
                par_inner, raw_close = _extract_balanced_parens(masked, raw_open)
                func_locals |= _parse_go_param_names(par_inner)
                while p_idx < n and tokens[p_idx][2] <= raw_close:
                    p_idx += 1
            # Optional named returns `(...)`
            if p_idx < n and tokens[p_idx][0] == "(":
                raw_open = tokens[p_idx][2]
                ret_inner, raw_close = _extract_balanced_parens(masked, raw_open)
                func_locals |= _parse_go_param_names(ret_inner)
                while p_idx < n and tokens[p_idx][2] <= raw_close:
                    p_idx += 1
            pending_func_locals |= func_locals
            # Also scan any unexported production type names referenced in the func signature!
            for h_i in range(idx + 1, p_idx):
                htok, hlno, _ = tokens[h_i]
                hprev = tokens[h_i - 1][0] if h_i > 0 else ""
                if (
                    _IDENT_RE.fullmatch(htok)
                    and _is_go_unexported(htok)
                    and htok not in func_locals
                    and hprev != "."
                    and not is_shadowed(htok)
                    and htok in prod_unexported
                    and prod_unexported[htok]["kind"] == "type"
                ):
                    pinfo = prod_unexported[htok]
                    hits.append({
                        "symbol": htok,
                        "bare_name": htok,
                        "kind": pinfo["kind"],
                        "signature": pinfo["signature"],
                        "defined_in": pinfo["file"],
                        "defined_line": pinfo["line"],
                        "test_file": test_rel,
                        "test_line": hlno,
                        "confidence": "confirmed",
                    })
            idx = p_idx
            continue

        if tok in ("if", "for", "switch", "select") and len(scope_stack) > 1 and not in_ctrl_header:
            in_ctrl_header = True
            ctrl_paren_depth = 0
            idx += 1
            continue

        if in_ctrl_header and tok == "(":
            ctrl_paren_depth += 1
        elif in_ctrl_header and tok == ")":
            ctrl_paren_depth = max(0, ctrl_paren_depth - 1)

        if tok == "{":
            # Detect composite literal `TypeName{` or `&TypeName{` or `[]T{`
            prev_tok = tokens[idx - 1][0] if idx > 0 else ""
            is_comp_type = bool(_IDENT_RE.fullmatch(prev_tok) and prev_tok not in _GO_KEYWORDS_AND_BUILTINS)
            is_comp = (is_comp_type or prev_tok == "]") and not pending_func_locals and not (in_ctrl_header and ctrl_paren_depth == 0 and not is_comp_type)
            # In Go `if x == (T{}) {`: inside parens `T{}` is a composite literal; outside parens `{` opens the control block unless `prev_tok` is a known type followed by `}` before block `{`
            if in_ctrl_header and ctrl_paren_depth == 0 and is_comp_type:
                # Look ahead to matching `}`: if followed immediately by `.` or comparison/operator before another `{`, it's a composite literal in the header
                d_c = 1
                la = idx + 1
                while la < n and d_c > 0:
                    if tokens[la][0] == "{":
                        d_c += 1
                    elif tokens[la][0] == "}":
                        d_c -= 1
                    la += 1
                after_close = tokens[la][0] if la < n else ""
                is_comp = after_close in (".", "==", "!=", ";", ",")
            new_depth = len(scope_stack)
            if is_comp:
                composite_brace_depths[new_depth] = prev_tok if is_comp_type else ""
                scope_stack.append(set())
                type_env_stack.append({})
            else:
                init_locals = set(pending_func_locals)
                init_types: dict[str, str] = {}
                pending_func_locals.clear()
                if in_ctrl_header and ctrl_paren_depth == 0:
                    init_locals |= pending_ctrl_locals
                    init_types.update(pending_ctrl_types)
                    ctrl_body_depths[new_depth] = (set(pending_ctrl_locals), dict(pending_ctrl_types))
                    pending_ctrl_locals.clear()
                    pending_ctrl_types.clear()
                    in_ctrl_header = False
                scope_stack.append(init_locals)
                type_env_stack.append(init_types)
            idx += 1
            continue

        if tok == "}":
            cur_depth = len(scope_stack) - 1
            closed_comp = composite_brace_depths.pop(cur_depth, None)
            if closed_comp:
                last_closed_composite = (idx, closed_comp)
            saved_ctrl = ctrl_body_depths.pop(cur_depth, None)
            if len(scope_stack) > 1:
                scope_stack.pop()
                type_env_stack.pop()
            # Preserve `if` header bindings into immediately chained `else` / `else if`
            if saved_ctrl and idx + 1 < n and tokens[idx + 1][0] == "else":
                pending_ctrl_locals |= saved_ctrl[0]
                pending_ctrl_types.update(saved_ctrl[1])
                in_ctrl_header = True
                ctrl_paren_depth = 0
            idx += 1
            continue

        # Detect local `:=` bindings (`a, b := ...`) and trivial receiver type (`x := MyType{}` / `x := &MyType{}`)
        if tok == ":=" and len(scope_stack) > 1:
            j = idx - 1
            lhs_idents: list[str] = []
            while j >= 0:
                pt = tokens[j][0]
                if _IDENT_RE.fullmatch(pt) and pt not in _GO_KEYWORDS_AND_BUILTINS:
                    lhs_idents.append(pt)
                    j -= 1
                    if j >= 0 and tokens[j][0] == ",":
                        j -= 1
                        continue
                    break
                break
            target_scope = pending_ctrl_locals if (in_ctrl_header and ctrl_paren_depth == 0) else scope_stack[-1]
            target_tenv = pending_ctrl_types if (in_ctrl_header and ctrl_paren_depth == 0) else type_env_stack[-1]
            for lid in lhs_idents:
                target_scope.add(lid)
            if len(lhs_idents) == 1:
                rhs1 = tokens[idx + 1][0] if idx + 1 < n else ""
                rhs2 = tokens[idx + 2][0] if idx + 2 < n else ""
                rhs3 = tokens[idx + 3][0] if idx + 3 < n else ""
                inferred_t = ""
                if _IDENT_RE.fullmatch(rhs1) and rhs2 == "{":
                    inferred_t = rhs1
                elif rhs1 == "&" and _IDENT_RE.fullmatch(rhs2) and rhs3 == "{":
                    inferred_t = rhs2
                elif rhs1 == "new" and rhs2 == "(" and _IDENT_RE.fullmatch(rhs3):
                    inferred_t = rhs3
                if inferred_t:
                    target_tenv[lhs_idents[0]] = inferred_t
            idx += 1
            continue

        # Detect local `var x Type` or `const x = ...` inside function scope
        if tok in ("var", "const") and len(scope_stack) > 1:
            j = idx + 1
            bound_vars: list[str] = []
            while j < n and _IDENT_RE.fullmatch(tokens[j][0]) and tokens[j][0] not in _GO_KEYWORDS_AND_BUILTINS:
                bound_vars.append(tokens[j][0])
                scope_stack[-1].add(tokens[j][0])
                j += 1
                if j < n and tokens[j][0] == ",":
                    j += 1
                    continue
                break
            if tok == "var" and bound_vars and j < n:
                t_tok = tokens[j + 1][0] if tokens[j][0] == "*" and j + 1 < n else tokens[j][0]
                if _IDENT_RE.fullmatch(t_tok) and t_tok not in _GO_KEYWORDS_AND_BUILTINS:
                    for bv in bound_vars:
                        type_env_stack[-1][bv] = t_tok
            idx += 1
            continue

        # Check identifier references
        if _IDENT_RE.fullmatch(tok) and _is_go_unexported(tok):
            prev_tok = tokens[idx - 1][0] if idx > 0 else ""
            next_tok = tokens[idx + 1][0] if idx + 1 < n else ""

            # Skip declaration sites (`func foo`, `type foo`)
            if prev_tok in ("func", "type", "package"):
                idx += 1
                continue

            # Skip LHS of `:=` (look ahead across `, ident` to `:=`)
            if len(scope_stack) > 1 and next_tok in (":=", ","):
                k = idx + 1
                is_decl_lhs = False
                while k < n:
                    kt = tokens[k][0]
                    if kt == ":=":
                        is_decl_lhs = True
                        break
                    if kt == "," or (_IDENT_RE.fullmatch(kt) and kt not in _GO_KEYWORDS_AND_BUILTINS):
                        k += 1
                        continue
                    break
                if is_decl_lhs:
                    idx += 1
                    continue

            # Selector `lhs.tok`
            if prev_tok == ".":
                lhs_tok = tokens[idx - 2][0] if idx >= 2 else ""
                if lhs_tok in import_aliases:
                    idx += 1
                    continue
                if tok in prod_unexported_methods:
                    cand_methods = prod_unexported_methods[tok]
                    inferred_recv = ""
                    if _IDENT_RE.fullmatch(lhs_tok):
                        inferred_recv = lookup_local_type(lhs_tok)
                    elif lhs_tok == "}" and last_closed_composite and last_closed_composite[0] == idx - 2:
                        inferred_recv = last_closed_composite[1]
                    elif lhs_tok == ")" and last_closed_composite and last_closed_composite[0] == idx - 3:
                        inferred_recv = last_closed_composite[1]
                    if inferred_recv:
                        if (inferred_recv, tok) in test_pkg_methods:
                            idx += 1
                            continue
                        matched_m = [m for m in cand_methods if m["receiver"] == inferred_recv]
                        for mm in matched_m:
                            hits.append({
                                "symbol": f"{mm['receiver']}.{tok}",
                                "bare_name": tok,
                                "receiver": mm["receiver"],
                                "kind": "method",
                                "signature": mm["signature"],
                                "defined_in": mm["file"],
                                "defined_line": mm["line"],
                                "test_file": test_rel,
                                "test_line": lno,
                                "confidence": "confirmed",
                            })
                    else:
                        # Ambiguous receiver without full Go typechecker: downgrade to candidate
                        for mm in cand_methods:
                            hits.append({
                                "symbol": f"{mm['receiver']}.{tok}",
                                "bare_name": tok,
                                "receiver": mm["receiver"],
                                "kind": "method",
                                "signature": mm["signature"],
                                "defined_in": mm["file"],
                                "defined_line": mm["line"],
                                "test_file": test_rel,
                                "test_line": lno,
                                "confidence": "needs_type_verification",
                            })
                idx += 1
                continue

            # Composite literal struct field key `{ field: val }`
            cur_depth = len(scope_stack) - 1
            if next_tok == ":" and cur_depth in composite_brace_depths and prev_tok in ("{", ","):
                idx += 1
                continue

            # Unqualified identifier reference
            if not is_shadowed(tok) and tok in prod_unexported:
                pinfo = prod_unexported[tok]
                hits.append({
                    "symbol": tok,
                    "bare_name": tok,
                    "kind": pinfo["kind"],
                    "signature": pinfo["signature"],
                    "defined_in": pinfo["file"],
                    "defined_line": pinfo["line"],
                    "test_file": test_rel,
                    "test_line": lno,
                    "confidence": "confirmed",
                })

        idx += 1

    return hits


_C_INCLUDE_RE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.M)
_C_CONTROL_WORDS = frozenset({
    "if", "else", "for", "while", "do", "switch", "case", "default",
    "return", "sizeof", "alignof", "_Alignof", "defined", "typedef",
    "struct", "union", "enum", "static_assert", "_Static_assert",
})


def _mask_c_comments_and_strings(text: str) -> str:
    """Mask C/C++ comments, string/char literals, and ``#if 0 ... #endif`` blocks, preserving newlines."""
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        if text.startswith("//", i):
            end = text.find("\n", i + 2)
            if end < 0:
                out.append(" " * (n - i))
                break
            out.append(" " * (end - i))
            i = end
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            seg = text[i:] if end < 0 else text[i : end + 2]
            out.append("".join("\n" if c == "\n" else " " for c in seg))
            if end < 0:
                break
            i = end + 2
            continue
        if text[i] in ('"', "'"):
            # Preserve `#include "..."` directives on preprocessor lines so include scanning works
            line_start = text.rfind("\n", 0, i) + 1
            line_prefix = text[line_start:i]
            if text[i] == '"' and re.match(r"^\s*#\s*include\s*$", line_prefix):
                end_q = text.find('"', i + 1)
                if end_q > i and "\n" not in text[i:end_q]:
                    out.append(text[i : end_q + 1])
                    i = end_q + 1
                    continue
            quote = text[i]
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == quote or text[j] == "\n":
                    j += 1 if text[j] == quote else 0
                    break
                j += 1
            seg = text[i:j]
            out.append("".join("\n" if c == "\n" else (quote if idx in (0, len(seg) - 1) else " ") for idx, c in enumerate(seg)))
            i = j
            continue
        out.append(text[i])
        i += 1

    # Mask `#if 0 ... #endif` inactive preprocessor blocks
    lines = out and "".join(out).splitlines() or []
    if_stack: list[bool] = []
    final_lines: list[str] = []
    for ln in lines:
        m_pp = re.match(r"^\s*#\s*(if|ifdef|ifndef|elif|else|endif)\b(.*)$", ln)
        if m_pp:
            kw, rest = m_pp.group(1), m_pp.group(2).strip()
            parent_dead = any(not active for active in if_stack)
            if kw == "if":
                if_stack.append((not parent_dead) and rest != "0")
            elif kw in ("ifdef", "ifndef"):
                if_stack.append(not parent_dead)
            elif kw == "elif" and if_stack:
                parent_d = any(not active for active in if_stack[:-1])
                if_stack[-1] = (not parent_d) and rest != "0"
            elif kw == "else" and if_stack:
                parent_d = any(not active for active in if_stack[:-1])
                if_stack[-1] = (not parent_d) and (not if_stack[-1])
            elif kw == "endif" and if_stack:
                if_stack.pop()
            final_lines.append(" " * len(ln) if any(not active for active in if_stack) else ln)
            continue
        if any(not active for active in if_stack):
            final_lines.append(" " * len(ln))
        else:
            final_lines.append(ln)
    return "\n".join(final_lines)


def _strip_default_args_in_params(param_str: str) -> str:
    """Strip ``= <default>`` from C++/Rust parameter lists so no literal values remain."""
    segs = _split_top_level_commas(param_str)
    cleaned = [seg.split("=", 1)[0].strip() for seg in segs if seg.strip()]
    return ", ".join(cleaned)


def _extract_c_top_level_decls(masked: str) -> list[dict[str, Any]]:
    """Extract brace-depth-0 C/C++ declarations with sanitized headers (no bodies, no initializers)."""
    decls: list[dict[str, Any]] = []
    n = len(masked)
    i = 0
    brc_depth = 0
    stmt_start = 0

    while i < n:
        ch = masked[i]
        # Skip preprocessor lines at top level
        if brc_depth == 0 and ch == "#":
            nl = masked.find("\n", i)
            while nl >= 0 and nl > 0 and masked[nl - 1] == "\\":
                nl = masked.find("\n", nl + 1)
            i = (nl + 1) if nl >= 0 else n
            stmt_start = i
            continue
        if ch == "{":
            if brc_depth == 0:
                header = masked[stmt_start:i]
                lineno = masked[:stmt_start].count("\n") + 1
                lineno += len(header) - len(header.lstrip("\n"))
                _parse_one_c_header(header, lineno, has_body=True, out=decls)
            brc_depth += 1
            i += 1
            continue
        if ch == "}":
            brc_depth = max(0, brc_depth - 1)
            i += 1
            if brc_depth == 0:
                stmt_start = i
            continue
        if ch == ";" and brc_depth == 0:
            header = masked[stmt_start:i]
            lineno = masked[:stmt_start].count("\n") + 1
            lineno += len(header) - len(header.lstrip("\n"))
            _parse_one_c_header(header, lineno, has_body=False, out=decls)
            i += 1
            stmt_start = i
            continue
        i += 1
    return decls


def _parse_one_c_header(header: str, lineno: int, *, has_body: bool, out: list[dict[str, Any]]) -> None:
    # Strip any `= <initializer>` at paren-depth 0 before inspecting declaration tokens
    buf: list[str] = []
    dp = db = 0
    for ch in header:
        if ch == "(":
            dp += 1
        elif ch == ")":
            dp = max(0, dp - 1)
        elif ch == "[":
            db += 1
        elif ch == "]":
            db = max(0, db - 1)
        if ch == "=" and dp == 0 and db == 0:
            break
        buf.append(ch)
    clean_hdr = " ".join("".join(buf).split())
    if not clean_hdr or clean_hdr.startswith(("typedef ", "struct ", "union ", "enum ", "namespace ", "class ")):
        if not clean_hdr.startswith("static "):
            return

    is_static = bool(re.match(r"^(?:__extension__\s+)?static\b", clean_hdr))
    # Remove `__attribute__((...))` and `__declspec(...)` noise
    norm = re.sub(r"\b__attribute__\s*\(\([^)]*\)\)", " ", clean_hdr)
    norm = re.sub(r"\b__declspec\s*\([^)]*\)", " ", norm)
    norm = " ".join(norm.split())

    # Function declaration/definition: ends with `(...)` (optionally followed by `const` / `noexcept`)
    norm_no_trail = re.sub(r"(?:\s+(?:const|noexcept))+\s*$", "", norm)
    if norm_no_trail.endswith(")"):
        # Find matching `(` for the trailing `)`
        depth = 0
        open_p = -1
        for k in range(len(norm_no_trail) - 1, -1, -1):
            if norm_no_trail[k] == ")":
                depth += 1
            elif norm_no_trail[k] == "(":
                depth -= 1
                if depth == 0:
                    open_p = k
                    break
        if open_p > 0:
            prefix = norm_no_trail[:open_p].rstrip()
            params = _strip_default_args_in_params(norm_no_trail[open_p + 1 : -1])
            m_name = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*$", prefix)
            if m_name:
                fname = m_name.group(1)
                before_name = prefix[: m_name.start()].strip()
                # Must have a return type or export macro before `fname`
                if fname not in _C_CONTROL_WORDS and before_name:
                    sig = f"{prefix}({params})"[:160]
                    out.append({
                        "name": fname,
                        "kind": "static_symbol" if is_static else "func",
                        "is_static": is_static,
                        "line": lineno,
                        "signature": sig,
                    })
                    return

    # Top-level static variable/array declaration (`static const int table[4]`, `static Hooks global_hooks`)
    if is_static and not has_body:
        no_arr = re.sub(r"\[[^\]]*\]", "", norm)
        m_var = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*$", no_arr.strip())
        if m_var and m_var.group(1) not in _C_CONTROL_WORDS:
            vname = m_var.group(1)
            out.append({
                "name": vname,
                "kind": "static_symbol",
                "is_static": True,
                "line": lineno,
                "signature": norm[:160],
            })


def _mask_c_local_shadowed_idents(masked: str) -> str:
    """Blank out local variable scopes inside C function bodies where a local shadows a static name."""
    # Tokenize by braces and statements to find local variable names inside `{ ... }`
    tok_re = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[{}();,=*\[\]]")
    tokens = [(m.group(0), m.start(), m.end()) for m in tok_re.finditer(masked)]
    chars = list(masked)
    scope_stack: list[set[str]] = [set()]
    c_types = {
        "int", "char", "long", "short", "unsigned", "signed", "float", "double",
        "size_t", "ssize_t", "ptrdiff_t", "bool", "_Bool", "void",
        "uint8_t", "uint16_t", "uint32_t", "uint64_t",
        "int8_t", "int16_t", "int32_t", "int64_t",
    }
    i, n = 0, len(tokens)
    while i < n:
        tok, s, e = tokens[i]
        if tok == "{":
            scope_stack.append(set())
            i += 1
            continue
        if tok == "}":
            if len(scope_stack) > 1:
                scope_stack.pop()
            i += 1
            continue
        if len(scope_stack) > 1:
            # Simple local declaration `int x = ...;` or `const char *x = ...;`
            if tok in c_types:
                j = i + 1
                while j < n and (tokens[j][0] in c_types or tokens[j][0] in ("const", "*")):
                    j += 1
                if j < n and _IDENT_RE.fullmatch(tokens[j][0]) and tokens[j][0] not in _C_CONTROL_WORDS:
                    next_t = tokens[j + 1][0] if j + 1 < n else ""
                    if next_t in ("=", ";", ",", "["):
                        lname = tokens[j][0]
                        scope_stack[-1].add(lname)
                        for k in range(tokens[j][1], tokens[j][2]):
                            chars[k] = " "
                        i = j + 1
                        continue
            if _IDENT_RE.fullmatch(tok) and any(tok in sc for sc in scope_stack[1:]):
                for k in range(s, e):
                    chars[k] = " "
        i += 1
    return "".join(chars)


def _inspect_c_translation_unit_coupling(root: Path, plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect retained C/C++ test files that ``#include`` production ``.c/.cc/.cpp`` source directly."""
    kept = set((plan.get("selection") or {}).get("kept") or ())
    inv_set = set(plan.get("inventory") or ())
    kept_c_sources: dict[str, str] = {}
    for cap in plan.get("capabilities") or ():
        if not isinstance(cap, dict) or cap.get("id") not in kept:
            continue
        for f in cap.get("files") or ():
            if isinstance(f, str) and f in inv_set and PurePosixPath(f).suffix.lower() in (".c", ".cc", ".cpp", ".cxx"):
                kept_c_sources[f] = cap["id"]
    if not kept_c_sources:
        return []

    measured = plan.get("size_measurement") or {}
    excluded = (measured.get("excluded_files") or {}).keys()
    cand_test_files = sorted({
        rel for rel in excluded
        if isinstance(rel, str)
        and rel not in inv_set
        and PurePosixPath(rel).suffix.lower() in (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp")
    })
    if not cand_test_files:
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.is_symlink():
                continue
            if any(part.startswith(".") or part in ("build", "node_modules", "target") for part in p.relative_to(root).parts):
                continue
            rel = p.relative_to(root).as_posix()
            if rel not in inv_set and p.suffix.lower() in (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"):
                cand_test_files.append(rel)

    cand_test_set = set(cand_test_files)
    static_by_src: dict[str, dict[str, dict[str, Any]]] = {}
    findings: list[dict[str, Any]] = []
    included_by_tests: list[tuple[str, str, int]] = []
    test_texts: dict[str, str] = {}
    # Reverse & forward local `#include` edges among test files so only files in the SAME translation unit are scanned
    included_by_graph: dict[str, set[str]] = {}
    includes_graph: dict[str, set[str]] = {}

    for trel in cand_test_files:
        raw = _read_bounded(root, trel)
        if raw is None:
            continue
        cleaned = _mask_c_comments_and_strings(raw)
        tdir = posixpath.dirname(trel)
        for m in _C_INCLUDE_RE.finditer(cleaned):
            inc = m.group(1).strip()
            resolved = posixpath.normpath(posixpath.join(tdir, inc))
            if resolved in kept_c_sources:
                lno = cleaned[: m.start()].count("\n") + 1
                included_by_tests.append((trel, resolved, lno))
            elif resolved in cand_test_set:
                includes_graph.setdefault(trel, set()).add(resolved)
                included_by_graph.setdefault(resolved, set()).add(trel)
        test_texts[trel] = _mask_c_local_shadowed_idents(cleaned)

    if not included_by_tests:
        return []

    def _tu_files_for(includer: str) -> set[str]:
        # Every test `.c` that transitively includes `includer`, plus local test headers those TUs include
        up_queue = [includer]
        tus = {includer}
        while up_queue:
            cur = up_queue.pop(0)
            for parent in included_by_graph.get(cur, ()):
                if parent not in tus:
                    tus.add(parent)
                    up_queue.append(parent)
        down_queue = list(tus)
        all_tu = set(tus)
        while down_queue:
            cur = down_queue.pop(0)
            for child in includes_graph.get(cur, ()):
                if child not in all_tu:
                    all_tu.add(child)
                    down_queue.append(child)
        return all_tu

    for trel, src_rel, inc_line in included_by_tests:
        if src_rel not in static_by_src:
            s_raw = _read_bounded(root, src_rel) or ""
            s_clean = _mask_c_comments_and_strings(s_raw)
            s_map: dict[str, dict[str, Any]] = {}
            for d in _extract_c_top_level_decls(s_clean):
                if d["is_static"]:
                    s_map.setdefault(d["name"], d)
            static_by_src[src_rel] = s_map

        tu_scope = sorted(_tu_files_for(trel) & set(test_texts))
        used_statics: list[dict[str, Any]] = []
        for sname, sinfo in sorted(static_by_src[src_rel].items()):
            pat = re.compile(rf"\b{re.escape(sname)}\b")
            for other_trel in tu_scope:
                t_clean = test_texts[other_trel]
                m_use = pat.search(t_clean)
                if m_use:
                    ulno = t_clean[: m_use.start()].count("\n") + 1
                    used_statics.append({
                        "symbol": sname,
                        "kind": "static_symbol",
                        "signature": sinfo["signature"],
                        "defined_in": src_rel,
                        "defined_line": sinfo["line"],
                        "test_file": other_trel,
                        "test_line": ulno,
                        "confidence": "confirmed",
                    })
                    break
        findings.append({
            "language": "c",
            "capability": kept_c_sources[src_rel],
            "included_source": src_rel,
            "included_by": trel,
            "include_line": inc_line,
            "coupled_static_symbols": used_statics,
        })

    return findings


def _mask_rust_comments_and_strings(text: str) -> str:
    """Mask Rust comments, raw strings, normal strings, and char literals, preserving newlines."""
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        if text.startswith("//", i):
            end = text.find("\n", i + 2)
            if end < 0:
                out.append(" " * (n - i))
                break
            out.append(" " * (end - i))
            i = end
            continue
        if text.startswith("/*", i):
            depth = 1
            j = i + 2
            while j < n and depth > 0:
                if text.startswith("/*", j):
                    depth += 1
                    j += 2
                elif text.startswith("*/", j):
                    depth -= 1
                    j += 2
                else:
                    j += 1
            seg = text[i:j]
            out.append("".join("\n" if c == "\n" else " " for c in seg))
            i = j
            continue
        # Raw string `r#"..."#` / `br#"..."#`
        m_raw = re.match(r"b?r(#*)\"", text[i:])
        if m_raw:
            hashes = m_raw.group(1)
            close_seq = '"' + hashes
            start_body = i + len(m_raw.group(0))
            end_pos = text.find(close_seq, start_body)
            j = (end_pos + len(close_seq)) if end_pos >= 0 else n
            seg = text[i:j]
            out.append("".join("\n" if c == "\n" else " " for c in seg))
            i = j
            continue
        if text[i] == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            seg = text[i:j]
            out.append("".join("\n" if c == "\n" else " " for c in seg))
            i = j
            continue
        # Rust char literal `'x'` or `'\n'` (distinguished from `'lifetime` which has no closing `'`)
        if text[i] == "'":
            m_ch = re.match(r"'(?:\\.|[^'\\\n])'", text[i:])
            if m_ch:
                out.append(" " * len(m_ch.group(0)))
                i += len(m_ch.group(0))
                continue
        out.append(text[i])
        i += 1
    return "".join(out)


def _split_rust_top_level_args(arg_str: str) -> list[str]:
    """Split comma-separated arguments inside ``(...)`` at balanced delimiter depth 0."""
    parts: list[str] = []
    cur: list[str] = []
    dp = db = dc = 0
    for ch in arg_str:
        if ch == "(":
            dp += 1
        elif ch == ")":
            dp = max(0, dp - 1)
        elif ch == "[":
            db += 1
        elif ch == "]":
            db = max(0, db - 1)
        elif ch == "{":
            dc += 1
        elif ch == "}":
            dc = max(0, dc - 1)
        elif ch == "," and dp == 0 and db == 0 and dc == 0:
            part = "".join(cur).strip()
            if part:
                parts.append(part)
            cur = []
            continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def _eval_rust_cfg_non_test(pred_str: str) -> bool | None:
    """Three-valued evaluation of a Rust ``cfg(...)`` predicate under a non-test production build (``test = False``).

    Returns ``False`` when provably disabled in production (e.g. ``test``, ``all(unix, test)``),
    ``True`` when provably enabled (e.g. ``not(test)``), and ``None`` when dependent on target/features.
    """
    s = pred_str.strip()
    if not s:
        return None
    m_call = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*$", s, re.S)
    if m_call:
        op, body = m_call.group(1), m_call.group(2)
        args = _split_rust_top_level_args(body)
        if op == "not":
            if len(args) != 1:
                return None
            v = _eval_rust_cfg_non_test(args[0])
            return (not v) if v is not None else None
        if op == "all":
            vals = [_eval_rust_cfg_non_test(a) for a in args]
            if any(v is False for v in vals):
                return False
            if all(v is True for v in vals):
                return True
            return None
        if op == "any":
            if not args:
                return False
            vals = [_eval_rust_cfg_non_test(a) for a in args]
            if any(v is True for v in vals):
                return True
            if all(v is False for v in vals):
                return False
            return None
        return None
    if "=" in s:
        return None
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", s):
        if s in ("test", "false", "FALSE"):
            return False
        if s in ("true", "TRUE"):
            return True
    return None


def _is_rust_test_attr(attr_text: str) -> bool:
    """Return True if a Rust ``#[...]`` / ``#![...]`` attribute gates a test-only item or module."""
    inner = attr_text.strip()
    if inner.startswith("#![") and inner.endswith("]"):
        inner = inner[3:-1].strip()
    elif inner.startswith("#[") and inner.endswith("]"):
        inner = inner[2:-1].strip()
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*(?:\s*::\s*[A-Za-z_][A-Za-z0-9_]*)*)\s*(.*)$", inner, re.S)
    if not m:
        return False
    norm_path = re.sub(r"\s+", "", m.group(1))
    rest = m.group(2).strip()
    # Test/bench procedural macro attributes with or without arguments (e.g. `#[test]`, `#[tokio::test(flavor = "...")]`)
    if norm_path in ("test", "bench") or norm_path.endswith(("::test", "::bench")):
        return True
    if norm_path == "cfg" and rest.startswith("(") and rest.endswith(")"):
        return _eval_rust_cfg_non_test(rest[1:-1]) is False
    if norm_path == "cfg_attr" and rest.startswith("(") and rest.endswith(")"):
        args = _split_rust_top_level_args(rest[1:-1])
        if len(args) >= 2:
            cond_val = _eval_rust_cfg_non_test(args[0])
            if cond_val is False:
                # e.g. `#[cfg_attr(test, inline)]` applies nothing in production builds and keeps the item!
                return False
            if cond_val is True:
                return any(_is_rust_test_attr(f"#[{a}]") for a in args[1:])
        return False
    return False


def _extract_rust_production_decls_and_submods(
    raw_text: str,
) -> tuple[list[dict[str, Any]], list[tuple[tuple[str, ...], str, str | None]]]:
    """Extract non-test Rust declarations (with sanitized signatures) plus non-test ``mod name;`` submodule edges."""
    masked = _mask_rust_comments_and_strings(raw_text)
    decls: list[dict[str, Any]] = []
    submods: list[tuple[tuple[str, ...], str, str | None]] = []
    n = len(masked)
    i = 0
    brc_depth = 0
    impl_depths: set[int] = set()
    mod_scopes: dict[int, tuple[str, bool]] = {}
    pending_test_gated = False
    pending_mod_path: str | None = None

    def _skip_balanced(open_pos: int, open_ch: str, close_ch: str) -> int:
        d = 0
        k = open_pos
        while k < n:
            if masked[k] == open_ch:
                d += 1
            elif masked[k] == close_ch:
                d -= 1
                if d == 0:
                    return k + 1
            k += 1
        return n

    while i < n:
        while i < n and masked[i].isspace():
            i += 1
        if i >= n:
            break

        # Outer `#[...]` or inner `#![...]` attributes
        if masked.startswith("#[", i) or masked.startswith("#![", i):
            is_inner_attr = masked.startswith("#![", i)
            br_open = masked.find("[", i)
            br_end = _skip_balanced(br_open, "[", "]")
            attr_slice = masked[i:br_end]
            raw_attr = raw_text[i:br_end]
            if is_inner_attr:
                if _is_rust_test_attr(attr_slice):
                    if brc_depth == 0:
                        # File/crate-wide `#![cfg(test)]` marks the entire file as test-only!
                        return [], []
                    if brc_depth in mod_scopes:
                        # Skip to closing brace of the enclosing inline `mod`
                        d_cur = 1
                        k = br_end
                        while k < n and d_cur > 0:
                            if masked[k] == "{":
                                d_cur += 1
                            elif masked[k] == "}":
                                d_cur -= 1
                            k += 1
                        mod_scopes.pop(brc_depth, None)
                        brc_depth = max(0, brc_depth - 1)
                        pending_test_gated = False
                        pending_mod_path = None
                        i = k
                        continue
            else:
                if _is_rust_test_attr(attr_slice):
                    pending_test_gated = True
                m_path = re.match(r'^#\[\s*path\s*=\s*"([^"]+)"\s*\]$', raw_attr.strip())
                if m_path:
                    pending_mod_path = m_path.group(1)
            i = br_end
            continue

        ch = masked[i]
        if ch == "{":
            brc_depth += 1
            pending_test_gated = False
            pending_mod_path = None
            i += 1
            continue
        if ch == "}":
            impl_depths.discard(brc_depth)
            mod_scopes.pop(brc_depth, None)
            brc_depth = max(0, brc_depth - 1)
            pending_test_gated = False
            pending_mod_path = None
            i += 1
            continue

        # Skip entire item if preceded by `#[cfg(test)]` / `#[test]` / `#[tokio::test(...)]`
        if pending_test_gated:
            pending_test_gated = False
            pending_mod_path = None
            while i < n and masked[i] not in "{;":
                i += 1
            if i < n and masked[i] == "{":
                i = _skip_balanced(i, "{", "}")
            elif i < n and masked[i] == ";":
                i += 1
            continue

        if brc_depth == 0 or brc_depth in mod_scopes or brc_depth in impl_depths:
            start_item = i
            dp = db = 0
            while i < n:
                c = masked[i]
                if c == "(":
                    dp += 1
                elif c == ")":
                    dp = max(0, dp - 1)
                elif c == "[":
                    db += 1
                elif c == "]":
                    db = max(0, db - 1)
                elif dp == 0 and db == 0 and c in "{;":
                    break
                i += 1
            term = masked[i] if i < n else ""
            hdr = masked[start_item:i].strip()
            mod_path_override = pending_mod_path
            pending_mod_path = None

            # Strip any `= <initializer>` so no constant/static values ever enter signatures!
            hdr_no_init_buf: list[str] = []
            dp2 = db2 = da2 = 0
            for c in hdr:
                if c == "(":
                    dp2 += 1
                elif c == ")":
                    dp2 = max(0, dp2 - 1)
                elif c == "[":
                    db2 += 1
                elif c == "]":
                    db2 = max(0, db2 - 1)
                elif c == "<":
                    da2 += 1
                elif c == ">":
                    da2 = max(0, da2 - 1)
                if c == "=" and dp2 == 0 and db2 == 0 and da2 == 0:
                    break
                hdr_no_init_buf.append(c)
            clean_hdr = " ".join("".join(hdr_no_init_buf).split())

            if brc_depth not in impl_depths:
                m_mod = re.match(
                    r"^(pub(?:\s*\([^)]*\))?\s+)?(?:unsafe\s+)?mod\s+(?:r#)?([A-Za-z_][A-Za-z0-9_]*)\s*$",
                    clean_hdr,
                )
                if m_mod:
                    mod_pub = bool(m_mod.group(1) and "pub" in m_mod.group(1) and "(" not in m_mod.group(1))
                    mod_name = m_mod.group(2)
                    inline_stack = tuple(mod_scopes[d][0] for d in sorted(mod_scopes) if d <= brc_depth)
                    if term == ";":
                        submods.append((inline_stack, mod_name, mod_path_override))
                        i += 1
                        continue
                    if term == "{":
                        brc_depth += 1
                        parent_pub = all(mod_scopes[d][1] for d in mod_scopes if d < brc_depth)
                        mod_scopes[brc_depth] = (mod_path_override or mod_name, mod_pub and parent_pub)
                        i += 1
                        continue

                if re.match(r"^(?:unsafe\s+)?impl\b", clean_hdr) and term == "{":
                    brc_depth += 1
                    impl_depths.add(brc_depth)
                    i += 1
                    continue

            m_rs = re.match(
                r"^(pub(?:\s*\([^)]*\))?\s+)?(?:default\s+)?(?:async\s+|const\s+|unsafe\s+|extern(?:\s+\S+)?\s+)*"
                r"(fn|struct|enum|trait|type|const|static)\s+([A-Za-z_][A-Za-z0-9_]*)\b",
                clean_hdr,
            )
            if m_rs:
                pub_kw, rkind, rname = m_rs.group(1), m_rs.group(2), m_rs.group(3)
                enclosing_pub = all(mod_scopes[d][1] for d in mod_scopes if d <= brc_depth)
                is_pub = bool(pub_kw and "pub" in pub_kw and "(" not in pub_kw) and enclosing_pub
                decls.append({
                    "name": rname,
                    "kind": rkind,
                    "signature": clean_hdr[:160],
                    "exported": is_pub,
                })
            if term == "{":
                i = _skip_balanced(i, "{", "}")
            elif term == ";":
                i += 1
            continue

        i += 1
    return decls, submods


def _extract_rust_production_decls(raw_text: str) -> list[dict[str, Any]]:
    return _extract_rust_production_decls_and_submods(raw_text)[0]


def _discover_rust_production_reachable_files(
    root_path: Path,
    kept_rs_files: set[str],
) -> dict[str, list[dict[str, Any]]]:
    """Trace non-test Rust module reachability strictly from crate roots (`[lib]` / `[[bin]]`) along non-test ``mod`` edges."""
    if not kept_rs_files:
        return {}

    def _norm_rel(base_dir: str, rel: str) -> str:
        joined = posixpath.join(base_dir, rel) if base_dir else rel
        return posixpath.normpath(joined)

    # 1. Discover non-test crate roots (`(root_rel, is_dir_owner)`) via `Cargo.toml` or standard Cargo root layout
    crate_roots: list[tuple[str, bool]] = []
    seen_manifests: set[str] = set()
    covered_pkg_dirs: list[str] = []

    cand_pkg_dirs = {""}
    for rs_rel in kept_rs_files:
        parts = PurePosixPath(rs_rel).parts
        for k in range(len(parts)):
            cand_pkg_dirs.add("/".join(parts[:k]))

    for pkg_dir in sorted(cand_pkg_dirs, key=len):
        manifest_rel = _norm_rel(pkg_dir, "Cargo.toml") if pkg_dir else "Cargo.toml"
        manifest_fs = root_path / manifest_rel
        if manifest_rel in seen_manifests or not manifest_fs.is_file():
            continue
        seen_manifests.add(manifest_rel)
        raw_toml = _read_bounded(root_path, manifest_rel)
        if not raw_toml:
            continue
        try:
            cargo = tomllib.loads(raw_toml)
        except Exception:
            continue
        pkg_tbl = cargo.get("package")
        if not isinstance(pkg_tbl, dict):
            continue
        covered_pkg_dirs.append(pkg_dir)

        lib_tbl = cargo.get("lib")
        if isinstance(lib_tbl, dict) and isinstance(lib_tbl.get("path"), str):
            lp = _norm_rel(pkg_dir, lib_tbl["path"])
            if (root_path / lp).is_file():
                crate_roots.append((lp, True))
        elif pkg_tbl.get("autolib", True) is not False:
            lp = _norm_rel(pkg_dir, "src/lib.rs")
            if (root_path / lp).is_file():
                crate_roots.append((lp, True))

        bins_tbl = cargo.get("bin")
        if isinstance(bins_tbl, list):
            for b in bins_tbl:
                if not isinstance(b, dict):
                    continue
                if isinstance(b.get("path"), str):
                    bp = _norm_rel(pkg_dir, b["path"])
                    if (root_path / bp).is_file():
                        crate_roots.append((bp, PurePosixPath(bp).name in ("main.rs", "lib.rs")))
                elif isinstance(b.get("name"), str):
                    bname = b["name"]
                    for cand_b, owner in (
                        (_norm_rel(pkg_dir, f"src/bin/{bname}.rs"), False),
                        (_norm_rel(pkg_dir, f"src/bin/{bname}/main.rs"), True),
                        (_norm_rel(pkg_dir, "src/main.rs"), True),
                    ):
                        if (root_path / cand_b).is_file():
                            crate_roots.append((cand_b, owner))
                            break
        if pkg_tbl.get("autobins", True) is not False:
            mp = _norm_rel(pkg_dir, "src/main.rs")
            if (root_path / mp).is_file():
                crate_roots.append((mp, True))
            bin_dir = root_path / (_norm_rel(pkg_dir, "src/bin"))
            if bin_dir.is_dir():
                for child in sorted(bin_dir.iterdir()):
                    if child.is_file() and not child.is_symlink() and child.suffix == ".rs":
                        crate_roots.append((child.relative_to(root_path).as_posix(), False))
                    elif child.is_dir() and not child.is_symlink() and (child / "main.rs").is_file():
                        crate_roots.append(((child / "main.rs").relative_to(root_path).as_posix(), True))

    # Fallback ONLY for directories not governed by any `Cargo.toml` (standard Cargo root conventions only)
    def _under_covered_pkg(rel_p: str) -> bool:
        return any(
            (d == "" or rel_p == d or rel_p.startswith(d + "/"))
            for d in covered_pkg_dirs
        )

    for rs_rel in sorted(kept_rs_files):
        if _under_covered_pkg(rs_rel):
            continue
        p = PurePosixPath(rs_rel)
        if rs_rel in ("src/lib.rs", "lib.rs", "src/main.rs", "main.rs"):
            crate_roots.append((rs_rel, True))
        elif len(p.parts) == 3 and p.parts[:2] == ("src", "bin") and p.suffix == ".rs":
            crate_roots.append((rs_rel, False))
        elif len(p.parts) == 4 and p.parts[:2] == ("src", "bin") and p.name == "main.rs":
            crate_roots.append((rs_rel, True))

    # 2. BFS along non-test `mod` declarations
    parsed_by_file: dict[str, list[dict[str, Any]]] = {}
    visited_states: set[tuple[str, bool]] = set()
    queue: list[tuple[str, bool]] = list(dict.fromkeys(crate_roots))

    while queue:
        cur_rel, is_dir_owner = queue.pop(0)
        if (cur_rel, is_dir_owner) in visited_states:
            continue
        visited_states.add((cur_rel, is_dir_owner))
        raw = _read_bounded(root_path, cur_rel)
        if raw is None:
            continue
        decls, submods = _extract_rust_production_decls_and_submods(raw)
        if cur_rel in kept_rs_files and cur_rel not in parsed_by_file:
            parsed_by_file[cur_rel] = decls

        file_dir = posixpath.dirname(cur_rel)
        stem = PurePosixPath(cur_rel).stem
        own_mod_dir = file_dir if is_dir_owner else (posixpath.join(file_dir, stem) if file_dir else stem)

        for inline_stack, sub_name, custom_path in submods:
            if custom_path:
                cand_bases = [
                    posixpath.join(file_dir, *inline_stack) if (file_dir or inline_stack) else "",
                    posixpath.join(own_mod_dir, *inline_stack) if (own_mod_dir or inline_stack) else "",
                ]
                for bdir in dict.fromkeys(cand_bases):
                    c_rel = _norm_rel(bdir, custom_path)
                    if not c_rel.startswith("../") and (root_path / c_rel).is_file():
                        queue.append((c_rel, PurePosixPath(c_rel).name == "mod.rs"))
                        break
            else:
                parent_dir = posixpath.join(own_mod_dir, *inline_stack) if (own_mod_dir or inline_stack) else ""
                c_file = _norm_rel(parent_dir, f"{sub_name}.rs")
                c_mod = _norm_rel(parent_dir, f"{sub_name}/mod.rs")
                if not c_file.startswith("../") and (root_path / c_file).is_file():
                    queue.append((c_file, False))
                elif not c_mod.startswith("../") and (root_path / c_mod).is_file():
                    queue.append((c_mod, True))

    return parsed_by_file


def inspect_test_internal_coupling(
    root: str | Path,
    plan: dict[str, Any],
    *,
    goos: str | None = None,
    goarch: str | None = None,
    build_tags: Iterable[str] = (),
) -> dict[str, Any]:
    """Read-only pre-flight audit of native tests coupled to unexported/internal production symbols."""
    root_path = Path(root).expanduser().resolve()
    kept = set((plan.get("selection") or {}).get("kept") or ())
    inv_set = set(plan.get("inventory") or ())
    check_cfgs = _extract_go_check_configs(plan)
    if goos or goarch or build_tags:
        base0 = check_cfgs[0]
        check_cfgs = [{
            "goos": goos or base0["goos"],
            "goarch": goarch or base0["goarch"],
            "cgo": base0["cgo"],
            "tags": sorted({*base0["tags"], *(str(t) for t in build_tags if str(t).strip())}),
        }]
    eff_goos, eff_goarch = check_cfgs[0]["goos"], check_cfgs[0]["goarch"]
    go_minor = _detect_target_go_minor(root_path, plan)

    # 1. Go same-package unexported coupling (evaluated per active check configuration, then aggregated!)
    cap_by_go_file: dict[str, str] = {}
    for cap in plan.get("capabilities") or ():
        if not isinstance(cap, dict) or cap.get("id") not in kept:
            continue
        for f in cap.get("files") or ():
            if isinstance(f, str) and f in inv_set and f.endswith(".go") and not f.endswith("_test.go"):
                cap_by_go_file[f] = cap["id"]

    go_packages: list[dict[str, Any]] = []
    if cap_by_go_file:
        prod_by_dir: dict[str, list[str]] = {}
        for f in sorted(cap_by_go_file):
            prod_by_dir.setdefault(posixpath.dirname(f) or ".", []).append(f)

        for pkg_dir, prod_files in sorted(prod_by_dir.items()):
            dir_fs = root_path if pkg_dir == "." else (root_path / pkg_dir)
            if not dir_fs.is_dir():
                continue
            pkg_name: str | None = None
            pkg_caps: set[str] = set()
            all_same_pkg_test_files: list[str] = []
            all_external_test_files: list[str] = []
            per_cfg_hits: list[tuple[dict[str, Any], dict[str, Any]]] = []

            # Pre-read files once per package
            prod_raw_cache = {pf: _read_bounded(root_path, pf) for pf in prod_files}
            test_candidates: list[tuple[str, str]] = []
            for tp in sorted(dir_fs.glob("*_test.go")):
                if not tp.is_file() or tp.is_symlink() or tp.name.startswith(("_", ".")):
                    continue
                trel = tp.relative_to(root_path).as_posix()
                traw = _read_bounded(root_path, trel)
                if traw is not None:
                    test_candidates.append((trel, traw))

            for cfg in check_cfgs:
                cfg_target = {
                    "goos": cfg["goos"],
                    "goarch": cfg["goarch"],
                    "cgo": bool(cfg["cgo"]),
                    "tags": list(cfg["tags"]),
                }
                cfg_pkg_name: str | None = None
                prod_unexported: dict[str, dict[str, Any]] = {}
                prod_unexported_methods: dict[str, list[dict[str, Any]]] = {}
                prod_all_types: set[str] = set()
                ambig_names_in_cfg: set[str] = set()
                uncertain_defs_in_cfg: set[str] = set()

                for pf in prod_files:
                    raw = prod_raw_cache.get(pf)
                    if raw is None:
                        continue
                    act_state = _go_file_activation_state(
                        pf, raw, cfg["goos"], cfg["goarch"], cfg["tags"], cgo=cfg["cgo"], go_minor=go_minor
                    )
                    if act_state == "inactive":
                        continue
                    file_cap = cap_by_go_file[pf]
                    pkg_caps.add(file_cap)
                    masked = _mask_go_comments_and_strings(raw)
                    pm = _GO_PKG_DECL_RE.search(masked)
                    if pm:
                        if cfg_pkg_name is None:
                            cfg_pkg_name = pm.group(1)
                        if pkg_name is None:
                            pkg_name = pm.group(1)
                    decls = _extract_go_top_level_decls(pf, raw, masked)
                    for bucket_items in (decls["funcs"].items(), decls["types"].items(), decls["values"].items()):
                        for sym_nm, info in bucket_items:
                            if decls["types"].get(sym_nm) is info:
                                prod_all_types.add(sym_nm)
                            if not _is_go_unexported(sym_nm):
                                continue
                            if act_state == "uncertain":
                                uncertain_defs_in_cfg.add(sym_nm)
                            if sym_nm in prod_unexported and prod_unexported[sym_nm]["signature"] != info["signature"]:
                                ambig_names_in_cfg.add(sym_nm)
                            else:
                                prod_unexported.setdefault(sym_nm, {**info, "capability": file_cap})
                    for (rtype, mname), info in decls["methods"].items():
                        if _is_go_unexported(mname):
                            if act_state == "uncertain":
                                uncertain_defs_in_cfg.add(f"{rtype}.{mname}")
                            existing_m = [
                                m for m in prod_unexported_methods.get(mname, ())
                                if m.get("receiver") == rtype and m.get("signature") != info["signature"]
                            ]
                            if existing_m:
                                ambig_names_in_cfg.add(f"{rtype}.{mname}")
                            prod_unexported_methods.setdefault(mname, []).append({**info, "capability": file_cap})

                if not cfg_pkg_name:
                    continue

                cfg_same_tests: list[tuple[str, str, str, bool]] = []
                test_pkg_decls: set[str] = set()
                test_pkg_methods: set[tuple[str, str]] = set()
                for trel, traw in test_candidates:
                    t_state = _go_file_activation_state(
                        trel, traw, cfg["goos"], cfg["goarch"], cfg["tags"], cgo=cfg["cgo"], go_minor=go_minor
                    )
                    if t_state == "inactive":
                        continue
                    tmasked = _mask_go_comments_and_strings(traw)
                    tpm = _GO_PKG_DECL_RE.search(tmasked)
                    tpkg = tpm.group(1) if tpm else ""
                    if tpkg == cfg_pkg_name:
                        if trel not in all_same_pkg_test_files:
                            all_same_pkg_test_files.append(trel)
                        cfg_same_tests.append((trel, traw, tmasked, t_state == "uncertain"))
                        tdecls = _extract_go_top_level_decls(trel, traw, tmasked)
                        test_pkg_decls.update(tdecls["funcs"].keys())
                        test_pkg_decls.update(tdecls["types"].keys())
                        test_pkg_decls.update(tdecls["values"].keys())
                        test_pkg_methods.update(tdecls["methods"].keys())
                    elif tpkg == f"{cfg_pkg_name}_test":
                        if trel not in all_external_test_files:
                            all_external_test_files.append(trel)

                for trel, traw, tmasked, t_uncertain in cfg_same_tests:
                    refs = _scan_go_same_package_test_refs(
                        trel,
                        traw,
                        tmasked,
                        prod_unexported=prod_unexported,
                        prod_unexported_methods=prod_unexported_methods,
                        prod_all_types=prod_all_types,
                        test_pkg_decls=test_pkg_decls,
                        test_pkg_methods=test_pkg_methods,
                    )
                    for ref in refs:
                        sym = ref["symbol"]
                        eff_conf = ref["confidence"]
                        if sym in ambig_names_in_cfg or ref["bare_name"] in ambig_names_in_cfg:
                            eff_conf = "ambiguous"
                        elif eff_conf == "confirmed" and (
                            t_uncertain or sym in uncertain_defs_in_cfg or ref["bare_name"] in uncertain_defs_in_cfg
                        ):
                            eff_conf = "likely"
                        per_cfg_hits.append((cfg_target, {**ref, "confidence": eff_conf}))

            if not pkg_name or (not all_same_pkg_test_files and not all_external_test_files):
                continue

            # Aggregate per-config findings by symbol & signature, preserving platform targets when multi-target differs
            variants_by_sym: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
            for cfg_target, ref in per_cfg_hits:
                sym = ref["symbol"]
                vkey = (ref["kind"], ref["signature"])
                def_cap = cap_by_go_file.get(ref["defined_in"])
                sym_map = variants_by_sym.setdefault(sym, {})
                if vkey not in sym_map:
                    sym_map[vkey] = {
                        "symbol": sym,
                        "bare_name": ref["bare_name"],
                        "kind": ref["kind"],
                        "signature": ref["signature"],
                        "defined_in": ref["defined_in"],
                        "defined_line": ref["defined_line"],
                        "capability": def_cap,
                        "confidence": ref["confidence"],
                        "targets": [cfg_target],
                        "call_sites": [{"test_file": ref["test_file"], "line": ref["test_line"]}],
                    }
                else:
                    entry = sym_map[vkey]
                    if ref["confidence"] == "ambiguous":
                        entry["confidence"] = "ambiguous"
                    elif ref["confidence"] == "confirmed" and entry["confidence"] != "ambiguous":
                        entry["confidence"] = "confirmed"
                    if cfg_target not in entry["targets"]:
                        entry["targets"].append(cfg_target)
                    site = {"test_file": ref["test_file"], "line": ref["test_line"]}
                    if site not in entry["call_sites"] and len(entry["call_sites"]) < 20:
                        entry["call_sites"].append(site)

            unexported_deps: list[dict[str, Any]] = []
            for sym in sorted(variants_by_sym):
                vlist = list(variants_by_sym[sym].values())
                if len(vlist) == 1:
                    unexported_deps.append(vlist[0])
                else:
                    # Multiple signatures across configs: check whether target configs are strictly disjoint
                    target_sets = [
                        {(t["goos"], t["goarch"], t["cgo"], tuple(t["tags"])) for t in v["targets"]}
                        for v in vlist
                    ]
                    has_overlap = any(
                        bool(target_sets[a] & target_sets[b])
                        for a in range(len(target_sets))
                        for b in range(a + 1, len(target_sets))
                    )
                    for v in sorted(vlist, key=lambda x: x["signature"]):
                        if has_overlap:
                            v = {**v, "confidence": "ambiguous"}
                        unexported_deps.append(v)

            go_packages.append({
                "package_dir": pkg_dir,
                "package": pkg_name,
                "capabilities": sorted(pkg_caps),
                "same_package_test_files": all_same_pkg_test_files,
                "external_test_files": all_external_test_files,
                "unexported_dependencies": unexported_deps,
            })

    c_couplings = _inspect_c_translation_unit_coupling(root_path, plan)

    return {
        "goos": eff_goos,
        "goarch": eff_goarch,
        "go_same_package": go_packages,
        "c_translation_unit_includes": c_couplings,
        "has_internal_coupling": any(bool(p["unexported_dependencies"]) for p in go_packages) or bool(c_couplings),
    }


def author_compatibility_requirements(
    root: str | Path,
    plan: dict[str, Any],
    capabilities: Iterable[str] | None = None,
) -> dict[str, Any] | None:
    """Return zero-leakage internal test-compatibility declarations for Author ``request_feedback``.

    Discloses ONLY confirmed, production-verified symbol names, kinds, and sanitized signatures
    required for retained native whitebox tests to compile (never test source, inputs, or values).
    """
    from . import prompts

    report = inspect_test_internal_coupling(root, plan)
    if not report["has_internal_coupling"]:
        return None
    cap_filter = {str(c) for c in capabilities} if capabilities else None
    items: list[dict[str, Any]] = []

    for pkg in report["go_same_package"]:
        for dep in pkg["unexported_dependencies"]:
            if dep.get("confidence") != "confirmed":
                continue
            if cap_filter is not None and dep.get("capability") not in cap_filter:
                continue
            go_item: dict[str, Any] = {
                "language": "go",
                "package": pkg["package"],
                "package_dir": pkg["package_dir"],
                "symbol": dep["symbol"],
                "kind": dep["kind"],
                "signature": dep["signature"],
                "confidence": "confirmed",
            }
            if dep.get("targets"):
                go_item["targets"] = dep["targets"]
            items.append(go_item)

    for c_inc in report["c_translation_unit_includes"]:
        if cap_filter is not None and c_inc["capability"] not in cap_filter:
            continue
        if not c_inc["coupled_static_symbols"]:
            continue
        items.append({
            "language": "c",
            "included_source": c_inc["included_source"],
            "coupled_static_symbols": [
                {"symbol": s["symbol"], "kind": s["kind"], "signature": s["signature"]}
                for s in c_inc["coupled_static_symbols"]
                if s.get("confidence") == "confirmed"
            ],
        })

    if not items:
        return None
    return {
        "policy": "retained_test_compile_compatibility_only",
        "elevated_to_public_api": False,
        "note": prompts.render("author.feedback.test_coupled_internal_surface"),
        "symbols": items[:80],
    }


def index_production_symbols(root: str | Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Index top-level production declarations strictly in ``kept`` capabilities (excluding test scopes and initializers)."""
    root_path = Path(root).expanduser().resolve()
    kept = set((plan.get("selection") or {}).get("kept") or ())
    inv_set = set(plan.get("inventory") or ())
    by_name: dict[str, list[dict[str, Any]]] = {}
    check_cfgs = _extract_go_check_configs(plan)
    go_minor = _detect_target_go_minor(root_path, plan)

    kept_rs_files = {
        rel
        for cap in (plan.get("capabilities") or ())
        if isinstance(cap, dict) and cap.get("id") in kept
        for rel in (cap.get("files") or ())
        if isinstance(rel, str) and rel in inv_set and PurePosixPath(rel).suffix.lower() == ".rs"
    }
    rust_reachable_decls = _discover_rust_production_reachable_files(root_path, kept_rs_files)

    def _add(name: str, entry: dict[str, Any]) -> None:
        by_name.setdefault(name, []).append(entry)

    for cap in plan.get("capabilities") or ():
        if not isinstance(cap, dict) or cap.get("id") not in kept:
            continue
        cap_id = str(cap["id"])
        for rel in cap.get("files") or ():
            if not isinstance(rel, str) or rel not in inv_set:
                continue
            sfx = PurePosixPath(rel).suffix.lower()
            rel_dir = posixpath.dirname(rel) or "."
            if sfx == ".go" and not rel.endswith("_test.go") and not PurePosixPath(rel).name.startswith(("_", ".")):
                raw = _read_bounded(root_path, rel)
                if raw is None:
                    continue
                if not any(
                    _go_file_activation_state(
                        rel, raw, cfg["goos"], cfg["goarch"], cfg["tags"], cgo=cfg["cgo"], go_minor=go_minor
                    ) == "active"
                    for cfg in check_cfgs
                ):
                    continue
                masked = _mask_go_comments_and_strings(raw)
                decls = _extract_go_top_level_decls(rel, raw, masked)
                for name, info in (*decls["funcs"].items(), *decls["types"].items(), *decls["values"].items()):
                    _add(name, {
                        "language": "go",
                        "capability": cap_id,
                        "file": rel,
                        "dir": rel_dir,
                        "kind": info["kind"],
                        "signature": info["signature"],
                        "exported": bool(info["exported"]),
                    })
                for (rtype, mname), info in decls["methods"].items():
                    rec = {
                        "language": "go",
                        "capability": cap_id,
                        "file": rel,
                        "dir": rel_dir,
                        "receiver": rtype,
                        "kind": "method",
                        "signature": info["signature"],
                        "exported": bool(info["exported"]),
                    }
                    _add(mname, rec)
                    _add(f"{rtype}.{mname}", rec)
            elif sfx in (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"):
                raw = _read_bounded(root_path, rel)
                if raw is None:
                    continue
                cleaned = _mask_c_comments_and_strings(raw)
                is_header = sfx in (".h", ".hpp")
                for d in _extract_c_top_level_decls(cleaned):
                    _add(d["name"], {
                        "language": "c",
                        "capability": cap_id,
                        "file": rel,
                        "dir": rel_dir,
                        "kind": d["kind"],
                        "signature": d["signature"],
                        "exported": bool(is_header and not d["is_static"]),
                    })
            elif sfx == ".rs":
                if rel not in rust_reachable_decls:
                    continue
                for d in rust_reachable_decls[rel]:
                    _add(d["name"], {
                        "language": "rust",
                        "capability": cap_id,
                        "file": rel,
                        "dir": rel_dir,
                        "kind": d["kind"],
                        "signature": d["signature"],
                        "exported": bool(d["exported"]),
                    })

    # Keep backwards-compatible direct dict access where unique, plus `_definitions` for scoped disambiguation
    summary: dict[str, Any] = {"_definitions": by_name}
    for name, entries in by_name.items():
        sigs = {(e["kind"], e["signature"], e["exported"]) for e in entries}
        if len(sigs) == 1:
            summary[name] = entries[0]
        elif all(e.get("language") == "c" for e in entries):
            hdrs = [e for e in entries if e.get("exported")]
            if len({(e["kind"], e["signature"]) for e in hdrs}) == 1 and hdrs:
                summary[name] = hdrs[0]
    return summary


def resolve_verified_production_symbol(
    prod_symbols: dict[str, Any] | None,
    symbol: str,
    *,
    compile_file: str | None = None,
    check_capabilities: set[str] | Iterable[str] | None = None,
) -> dict[str, Any] | None:
    """Resolve a compiler-reported missing symbol strictly against unique in-scope production declarations."""
    if not isinstance(prod_symbols, dict) or not isinstance(symbol, str) or not symbol:
        return None
    defs_map = prod_symbols.get("_definitions")
    if not isinstance(defs_map, dict):
        legacy = prod_symbols.get(symbol)
        return legacy if isinstance(legacy, dict) else None

    candidates = list(defs_map.get(symbol) or ())
    if not candidates:
        return None

    if check_capabilities is not None:
        cap_set = {str(c) for c in check_capabilities}
        if cap_set:
            candidates = [c for c in candidates if c.get("capability") in cap_set]
            if not candidates:
                return None

    if isinstance(compile_file, str) and compile_file.strip():
        cf = posixpath.normpath(compile_file.strip())
        if cf.endswith(".go"):
            cdir = posixpath.dirname(cf) or "."
            # Unqualified Go test `undefined: sym` or same-package error can only bind in the same package directory
            same_dir = [c for c in candidates if c.get("dir") == cdir]
            if cf.endswith("_test.go"):
                # External `_test` or another package's test: require same dir unless exported & unique
                if same_dir:
                    candidates = same_dir
                else:
                    candidates = [c for c in candidates if c.get("exported")]
                    if len(candidates) != 1:
                        return None
            else:
                if not same_dir:
                    return None
                candidates = same_dir

    # Prefer public header declarations over matching C `.c` definitions of the same function
    if len(candidates) > 1 and all(c.get("language") == "c" for c in candidates):
        hdrs = [c for c in candidates if c.get("exported")]
        if len(hdrs) == 1:
            return hdrs[0]

    unique_identities = {(c.get("language"), c.get("dir"), c.get("signature")) for c in candidates}
    if len(unique_identities) != 1:
        return None
    return candidates[0]
