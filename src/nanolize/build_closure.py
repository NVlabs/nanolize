# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Static intra-repository build-description closure and scope-baseline criterion-loss audit.

Never executes target build tools or imports target code. Traces deterministic references
among intra-repository build descriptions (CMake ``add_subdirectory`` / ``include`` /
``configure_file``, Cargo workspace ``members`` / ``build`` / path dependencies, Make
``include``, Meson ``subdir``) so missing build descriptions omitted from a reduced scope
tree (e.g. a subdirectory ``CMakeLists.txt`` under a carried or excluded directory) are
detected before paid Author calls start, without silently carrying removed production source.
"""

from __future__ import annotations

import fnmatch
import posixpath
import re
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from . import scope_baseline

MAX_BUILD_FILE_BYTES = 2 * 1024 * 1024
MAX_BUILD_FILES = 512

_BUILD_ENTRY_NAMES = frozenset({
    "CMakeLists.txt",
    "Makefile",
    "GNUmakefile",
    "makefile",
    "Cargo.toml",
    "meson.build",
    "meson_options.txt",
    "meson.options",
})

_CMAKE_CALL_RE = re.compile(
    r"\b(add_subdirectory|include|configure_file)\s*\(([^)]*)\)",
    re.I | re.S,
)
_CMAKE_OPTIONS_INCLUDE = frozenset({"OPTIONAL", "RESULT_VARIABLE", "NO_POLICY_SCOPE"})
_MAKE_INCLUDE_RE = re.compile(r"^\s*(-?include|sinclude)\s+(.+)$")
_MESON_SUBDIR_RE = re.compile(r"\bsubdir\s*\(\s*['\"]([^'\"]+)['\"]\s*\)")


def is_build_description_path(rel_path: str) -> bool:
    """Return True if ``rel_path`` is a build description or build configuration template."""
    p = PurePosixPath(rel_path)
    name = p.name
    if name in _BUILD_ENTRY_NAMES:
        return True
    low = name.lower()
    if low.endswith((".cmake", ".mk", ".in", ".cmake.in", ".h.in", ".pc.in")):
        return True
    if name == "build.rs":
        return True
    return False


def _safe_rel(path_str: str) -> str | None:
    if not isinstance(path_str, str) or not path_str or "\x00" in path_str or "\\" in path_str:
        return None
    norm = posixpath.normpath(path_str.strip())
    if not norm or norm in (".", "..") or norm.startswith(("../", "/")):
        return None
    return norm


def _read_bounded(root: Path, rel: str) -> str | None:
    p = root / rel
    try:
        if not p.is_file() or p.is_symlink() or p.stat().st_size > MAX_BUILD_FILE_BYTES:
            return None
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _strip_cmake_comments_with_lines(text: str) -> str:
    """Strip CMake ``#...`` line comments outside double-quoted strings while preserving newlines."""
    out_lines: list[str] = []
    in_bracket = False
    bracket_eq = ""
    for line in text.splitlines():
        i, n = 0, len(line)
        buf: list[str] = []
        in_quote = False
        while i < n:
            if in_bracket:
                end_tok = f"]{bracket_eq}]"
                pos = line.find(end_tok, i)
                if pos < 0:
                    i = n
                    break
                in_bracket = False
                i = pos + len(end_tok)
                continue
            ch = line[i]
            if ch == '"' and not in_bracket:
                in_quote = not in_quote
                buf.append(ch)
                i += 1
                continue
            if ch == "#" and not in_quote:
                m_br = re.match(r"#\[(=*)\[", line[i:])
                if m_br:
                    in_bracket = True
                    bracket_eq = m_br.group(1)
                    i += len(m_br.group(0))
                    continue
                break
            buf.append(ch)
            i += 1
        out_lines.append("".join(buf))
    return "\n".join(out_lines)


def _tokenize_cmake_args(raw_args: str) -> list[str]:
    tokens: list[str] = []
    for m in re.finditer(r'"([^"\\]*(?:\\.[^"\\]*)*)"|([^\s"]+)', raw_args):
        tok = m.group(1) if m.group(1) is not None else m.group(2)
        if tok:
            tokens.append(tok)
    return tokens


_CMAKE_FALSE_CONSTS = frozenset({"0", "FALSE", "OFF", "NO", "N", "IGNORE", "NOTFOUND", '""'})
_CMAKE_TRUE_CONSTS = frozenset({"1", "TRUE", "ON", "YES", "Y"})
_CMAKE_CTRL_RE = re.compile(
    r"^\s*(if|elseif|else|endif|function|endfunction|macro|endmacro)\s*\(([^)]*)\)",
    re.I,
)


def _expand_known_cmake_vars(arg: str, cur_dir: str) -> tuple[str, bool, bool]:
    """Expand deterministic CMake directory variables; return ``(expanded, ambiguous, root_anchored)``."""
    cur_prefix = "" if cur_dir in ("", ".") else cur_dir
    stripped = arg.strip()
    root_anchored = stripped.startswith(("${CMAKE_SOURCE_DIR}", "${PROJECT_SOURCE_DIR}", "/"))
    expanded = stripped
    for var, val in (
        ("${CMAKE_CURRENT_SOURCE_DIR}", cur_prefix),
        ("${CMAKE_CURRENT_LIST_DIR}", cur_prefix),
        ("${CMAKE_SOURCE_DIR}", ""),
        ("${PROJECT_SOURCE_DIR}", ""),
    ):
        if var in expanded:
            if val:
                expanded = expanded.replace(var + "/", val + "/").replace(var, val)
            else:
                expanded = expanded.replace(var + "/", "").replace(var, ".")
    if root_anchored and cur_dir not in ("", ".") and expanded.startswith(cur_prefix + "/"):
        pass
    ambiguous = "${" in expanded or "$ENV{" in expanded
    return expanded, ambiguous, root_anchored


def _cmake_line_states(cleaned: str) -> list[str]:
    """Classify each line of ``cleaned`` as ``'active'``, ``'conditional'``, or ``'dead'``."""
    if_stack: list[dict[str, Any]] = []
    fn_depth = 0
    states: list[str] = []
    for line in cleaned.splitlines():
        m = _CMAKE_CTRL_RE.match(line)
        cmd = m.group(1).lower() if m else ""
        raw_cond = (m.group(2) or "").strip() if m else ""
        tok_cond = raw_cond.upper()

        if cmd in ("function", "macro"):
            fn_depth += 1
        elif cmd in ("endfunction", "endmacro"):
            fn_depth = max(0, fn_depth - 1)
        elif cmd == "if":
            parent_dead = any(frame["cur"] == "dead" for frame in if_stack)
            if parent_dead:
                if_stack.append({"cur": "dead", "taken": True, "dynamic": False})
            elif tok_cond in _CMAKE_FALSE_CONSTS or tok_cond.endswith("-NOTFOUND"):
                if_stack.append({"cur": "dead", "taken": False, "dynamic": False})
            elif tok_cond in _CMAKE_TRUE_CONSTS:
                if_stack.append({"cur": "active", "taken": True, "dynamic": False})
            else:
                if_stack.append({"cur": "conditional", "taken": False, "dynamic": True})
        elif cmd == "elseif" and if_stack:
            top = if_stack[-1]
            parent_dead = any(frame["cur"] == "dead" for frame in if_stack[:-1])
            if parent_dead or (top["taken"] and not top["dynamic"]):
                top["cur"] = "dead"
            elif not top["dynamic"] and (tok_cond in _CMAKE_FALSE_CONSTS or tok_cond.endswith("-NOTFOUND")):
                top["cur"] = "dead"
            elif not top["dynamic"] and tok_cond in _CMAKE_TRUE_CONSTS:
                top["cur"] = "active"
                top["taken"] = True
            else:
                top["cur"] = "conditional"
                top["dynamic"] = True
        elif cmd == "else" and if_stack:
            top = if_stack[-1]
            parent_dead = any(frame["cur"] == "dead" for frame in if_stack[:-1])
            if parent_dead:
                top["cur"] = "dead"
            elif top["dynamic"]:
                top["cur"] = "conditional"
            else:
                top["cur"] = "dead" if top["taken"] else "active"
                top["taken"] = True
        elif cmd == "endif" and if_stack:
            if_stack.pop()

        if any(frame["cur"] == "dead" for frame in if_stack):
            states.append("dead")
        elif fn_depth > 0 or any(frame["cur"] == "conditional" for frame in if_stack):
            states.append("conditional")
        else:
            states.append("active")
    return states


def _scan_cmake_references(
    root: Path,
    rel: str,
    text: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cleaned = _strip_cmake_comments_with_lines(text)
    line_states = _cmake_line_states(cleaned)
    cur_dir = posixpath.dirname(rel)
    refs: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []

    for m in _CMAKE_CALL_RE.finditer(cleaned):
        directive = m.group(1).lower()
        args = _tokenize_cmake_args(m.group(2))
        if not args:
            continue
        lineno = cleaned[: m.start()].count("\n") + 1
        lstate = line_states[lineno - 1] if 0 <= lineno - 1 < len(line_states) else "active"
        if lstate == "dead":
            continue
        first = args[0]
        upper_rest = {a.upper() for a in args[1:]}
        is_optional = (lstate == "conditional") or (directive == "include" and "OPTIONAL" in upper_rest)
        if directive == "include" and first.upper() in _CMAKE_OPTIONS_INCLUDE:
            continue
        expanded, is_amb, root_anchored = _expand_known_cmake_vars(first, cur_dir)
        if is_amb:
            if not is_optional:
                ambiguous.append({
                    "referenced_by": rel,
                    "directive": directive,
                    "raw_target": first,
                    "line": lineno,
                })
            continue
        base_dir = "" if root_anchored else cur_dir
        if directive == "add_subdirectory":
            cand = _safe_rel(posixpath.join(base_dir, expanded, "CMakeLists.txt"))
            if cand and (root / cand).is_file():
                refs.append({"path": cand, "referenced_by": rel, "directive": directive, "line": lineno, "optional": is_optional})
        elif directive == "include":
            bases = ("",) if root_anchored else ((cur_dir, "") if cur_dir else ("",))
            candidates = []
            for base in bases:
                c1 = _safe_rel(posixpath.join(base, expanded))
                c2 = _safe_rel(posixpath.join(base, expanded + ".cmake")) if not expanded.endswith(".cmake") else None
                for c in (c1, c2):
                    if c and c not in candidates and (root / c).is_file():
                        candidates.append(c)
            if len(candidates) == 1:
                refs.append({"path": candidates[0], "referenced_by": rel, "directive": directive, "line": lineno, "optional": is_optional})
            elif len(candidates) > 1 and not is_optional:
                ambiguous.append({
                    "referenced_by": rel,
                    "directive": directive,
                    "raw_target": first,
                    "line": lineno,
                    "candidates": candidates,
                })
        elif directive == "configure_file":
            cand = _safe_rel(posixpath.join(base_dir, expanded))
            if cand and (root / cand).is_file():
                refs.append({"path": cand, "referenced_by": rel, "directive": directive, "line": lineno, "optional": is_optional})
    return refs, ambiguous


def _scan_cargo_references(
    root: Path,
    rel: str,
    text: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    refs: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    try:
        doc = tomllib.loads(text)
    except (ValueError, TypeError):
        return refs, ambiguous
    if not isinstance(doc, dict):
        return refs, ambiguous
    cur_dir = posixpath.dirname(rel)

    ws = doc.get("workspace")
    if isinstance(ws, dict):
        excludes = {
            _safe_rel(posixpath.join(cur_dir, ex))
            for ex in (ws.get("exclude") or [])
            if isinstance(ex, str)
        } - {None}
        for member in ws.get("members") or ():
            if not isinstance(member, str) or not member.strip():
                continue
            pat = posixpath.normpath(posixpath.join(cur_dir, member.strip()))
            if "*" in pat or "?" in pat:
                matched = []
                for p in sorted(root.rglob("Cargo.toml")):
                    if not p.is_file() or p.is_symlink():
                        continue
                    mdir = p.parent.relative_to(root).as_posix()
                    if mdir not in excludes and fnmatch.fnmatchcase(mdir, pat):
                        matched.append(p.relative_to(root).as_posix())
                for mc in matched:
                    refs.append({"path": mc, "referenced_by": rel, "directive": "workspace.members", "line": 1})
            else:
                cand = _safe_rel(posixpath.join(pat, "Cargo.toml"))
                if cand and posixpath.dirname(cand) not in excludes and (root / cand).is_file():
                    refs.append({"path": cand, "referenced_by": rel, "directive": "workspace.members", "line": 1})

    pkg = doc.get("package")
    if isinstance(pkg, dict):
        build_val = pkg.get("build")
        if isinstance(build_val, str):
            cand = _safe_rel(posixpath.join(cur_dir, build_val))
            if cand and (root / cand).is_file():
                refs.append({"path": cand, "referenced_by": rel, "directive": "package.build", "line": 1})
        elif build_val is not False:
            cand = _safe_rel(posixpath.join(cur_dir, "build.rs"))
            if cand and (root / cand).is_file():
                refs.append({"path": cand, "referenced_by": rel, "directive": "package.build_default", "line": 1})

    def _collect_dep_tables(d: dict[str, Any]) -> list[dict[str, Any]]:
        tables = []
        for k in ("dependencies", "dev-dependencies", "build-dependencies"):
            if isinstance(d.get(k), dict):
                tables.append(d[k])
        if isinstance(d.get("workspace"), dict) and isinstance(d["workspace"].get("dependencies"), dict):
            tables.append(d["workspace"]["dependencies"])
        return tables

    for tbl in _collect_dep_tables(doc):
        for spec in tbl.values():
            if isinstance(spec, dict) and isinstance(spec.get("path"), str):
                cand = _safe_rel(posixpath.join(cur_dir, spec["path"], "Cargo.toml"))
                if cand and (root / cand).is_file():
                    refs.append({"path": cand, "referenced_by": rel, "directive": "dependency.path", "line": 1})

    return refs, ambiguous


def _scan_make_references(
    root: Path,
    rel: str,
    text: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cur_dir = posixpath.dirname(rel)
    refs: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.split("#", 1)[0]
        m = _MAKE_INCLUDE_RE.match(line)
        if not m:
            continue
        directive = m.group(1)
        is_opt_inc = directive in ("-include", "sinclude")
        for tok in m.group(2).split():
            if "$" in tok:
                if not is_opt_inc:
                    ambiguous.append({
                        "referenced_by": rel,
                        "directive": directive,
                        "raw_target": tok,
                        "line": lineno,
                    })
                continue
            if "*" in tok or "?" in tok:
                for base in ((cur_dir, "") if cur_dir else ("",)):
                    pat = posixpath.normpath(posixpath.join(base, tok))
                    matched = [
                        p.relative_to(root).as_posix()
                        for p in sorted(root.rglob("*"))
                        if p.is_file() and not p.is_symlink() and fnmatch.fnmatchcase(p.relative_to(root).as_posix(), pat)
                    ]
                    if matched:
                        for mc in matched:
                            refs.append({"path": mc, "referenced_by": rel, "directive": directive, "line": lineno, "optional": is_opt_inc})
                        break
                continue
            for base in ((cur_dir, "") if cur_dir else ("",)):
                cand = _safe_rel(posixpath.join(base, tok))
                if cand and (root / cand).is_file():
                    refs.append({"path": cand, "referenced_by": rel, "directive": directive, "line": lineno, "optional": is_opt_inc})
                    break
    return refs, ambiguous


def _scan_meson_references(
    root: Path,
    rel: str,
    text: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cur_dir = posixpath.dirname(rel)
    refs: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    cleaned_lines = [ln.split("#", 1)[0] for ln in text.splitlines()]
    cleaned = "\n".join(cleaned_lines)
    if rel == "meson.build":
        for opt_name in ("meson_options.txt", "meson.options"):
            if (root / opt_name).is_file():
                refs.append({"path": opt_name, "referenced_by": rel, "directive": "meson_options", "line": 1})
    for m in _MESON_SUBDIR_RE.finditer(cleaned):
        lineno = cleaned[: m.start()].count("\n") + 1
        sub = m.group(1)
        cand = _safe_rel(posixpath.join(cur_dir, sub, "meson.build"))
        if cand and (root / cand).is_file():
            refs.append({"path": cand, "referenced_by": rel, "directive": "subdir", "line": lineno})
    return refs, ambiguous


def _scan_one_build_file(
    root: Path,
    rel: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    text = _read_bounded(root, rel)
    if text is None:
        return [], []
    name = PurePosixPath(rel).name
    low = name.lower()
    if name == "CMakeLists.txt" or low.endswith(".cmake"):
        return _scan_cmake_references(root, rel, text)
    if name == "Cargo.toml":
        return _scan_cargo_references(root, rel, text)
    if name in ("Makefile", "GNUmakefile", "makefile") or low.endswith(".mk"):
        return _scan_make_references(root, rel, text)
    if name == "meson.build":
        return _scan_meson_references(root, rel, text)
    return [], []


def inspect_build_closure(
    root: str | Path,
    plan: dict[str, Any],
    protected: Iterable[str] = (),
) -> dict[str, Any]:
    """Audit active intra-repository build descriptions against ``scope_baseline.lists``.

    Returns deterministic missing build description files omitted from the reduced scope tree,
    ambiguous dynamic references (reported only, never guessed), and ``suggested_carry`` paths
    (strictly build/config descriptions, never removed production source).
    """
    root_path = Path(root).expanduser().resolve()
    prot_set = set(protected or ())
    lists = scope_baseline.lists(plan, prot_set)
    removed_set = set(lists["remove"])
    removed_source = lists["source"]
    removed_resources = lists["resources"]
    removed_kept = lists["kept"]

    # Seed entry build files present in the reduced tree (root build files, carried/protected,
    # and kept capabilities' build files that remain in the reduced tree).
    seeds: set[str] = set()
    for name in _BUILD_ENTRY_NAMES:
        if (root_path / name).is_file() and not (root_path / name).is_symlink() and name not in removed_set:
            seeds.add(name)
    for rel in lists["untouched"]:
        if is_build_description_path(rel) and (root_path / rel).is_file() and rel not in removed_set:
            seeds.add(rel)
    measured = plan.get("size_measurement") or {}
    all_known_paths = [
        *(plan.get("inventory") or ()),
        *((measured.get("inventory") or {}).keys()),
        *((measured.get("excluded_files") or {}).keys()),
    ]
    for rel in all_known_paths:
        if isinstance(rel, str) and rel not in removed_set and is_build_description_path(rel):
            if (root_path / rel).is_file() and not (root_path / rel).is_symlink():
                seeds.add(rel)

    entry_files = sorted(seeds)
    visited: set[str] = set(entry_files)
    queue: list[str] = list(entry_files)
    reachable: list[str] = list(entry_files)
    missing_by_path: dict[str, dict[str, Any]] = {}
    optional_missing_by_path: dict[str, dict[str, Any]] = {}
    removed_source_refs: list[dict[str, Any]] = []
    ambiguous_all: list[dict[str, Any]] = []
    unread_build_files: list[str] = []

    while queue and len(visited) < MAX_BUILD_FILES:
        cur = queue.pop(0)
        if _read_bounded(root_path, cur) is None:
            unread_build_files.append(cur)
            continue
        refs, amb = _scan_one_build_file(root_path, cur)
        ambiguous_all.extend(amb)
        for edge in refs:
            target = edge["path"]
            is_opt = bool(edge.get("optional"))
            if target in removed_set:
                if target in removed_source or not is_build_description_path(target):
                    if not is_opt:
                        removed_source_refs.append({
                            **edge,
                            "owners": list(removed_source.get(target) or removed_resources.get(target) or removed_kept.get(target) or []),
                        })
                    continue
                bucket = "kept" if target in removed_kept else "resources"
                owners = list((removed_kept if bucket == "kept" else removed_resources).get(target) or [])
                rec = {
                    **edge,
                    "removed_bucket": bucket,
                    "owners": owners,
                }
                if is_opt:
                    if target not in missing_by_path:
                        optional_missing_by_path.setdefault(target, rec)
                else:
                    optional_missing_by_path.pop(target, None)
                    missing_by_path.setdefault(target, rec)
            if not is_opt and target not in visited and len(visited) < MAX_BUILD_FILES:
                visited.add(target)
                reachable.append(target)
                queue.append(target)

    truncated = bool(queue) or bool(unread_build_files)
    missing_list = [missing_by_path[k] for k in sorted(missing_by_path)]
    optional_missing_list = [optional_missing_by_path[k] for k in sorted(optional_missing_by_path)]

    from . import capabilities as cap_mod
    removed_caps = list((plan.get("selection") or {}).get("removed") or ())
    retained_files = list((plan.get("selection") or {}).get("retained_files") or ())
    owned_files = {
        str(node.get("id")): list(node.get("files") or ())
        for node in (plan.get("capabilities") or ())
        if isinstance(node, dict) and isinstance(node.get("id"), str)
    }
    cap_paths = {
        str(node.get("id")): list(node.get("paths") or ())
        for node in (plan.get("capabilities") or ())
        if isinstance(node, dict) and isinstance(node.get("id"), str)
    }
    would_leave_out = set(
        cap_mod._left_with_capabilities(
            [item["path"] for item in missing_list],
            owned_files,
            removed_caps,
            retained_files,
            cap_paths,
        )
    )
    carryable_paths: list[str] = []
    unclosable_removed: list[dict[str, Any]] = []
    for item in missing_list:
        rel_f = item["path"]
        blocked = rel_f in would_leave_out
        item["carryable"] = not blocked
        if blocked:
            unclosable_removed.append(item)
        else:
            carryable_paths.append(rel_f)

    return {
        "complete": not truncated,
        "truncated": truncated,
        "unread_build_files": unread_build_files,
        "entry_files": entry_files,
        "reachable_build_files": sorted(reachable),
        "missing_in_reduced_tree": missing_list,
        "optional_or_conditional_missing": optional_missing_list,
        "unclosable_removed_references": unclosable_removed,
        "removed_source_references": removed_source_refs,
        "ambiguous_references": ambiguous_all,
        "suggested_carry": carryable_paths,
    }


def close_build_carry(
    root: str | Path,
    manifest: dict[str, Any],
    excluded: Iterable[str] = (),
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return ``(updated_manifest, closure_report)`` adding deterministic missing build descriptions to ``carry``."""
    from . import capabilities

    root_path = Path(root).expanduser().resolve()
    excl_list = list(excluded)
    plan = capabilities.plan_capabilities(root_path, manifest, excluded=excl_list)
    report = inspect_build_closure(root_path, plan)
    suggested = [p for p in report["suggested_carry"] if p not in (plan.get("inventory") or ())]
    if not suggested:
        return dict(manifest), {**report, "added_carry": []}
    existing_carry = [str(p) for p in (manifest.get("carry") or []) if isinstance(p, str)]
    new_carry = sorted({*existing_carry, *suggested})
    updated = {**manifest, "carry": new_carry}
    if isinstance(manifest.get("carry_reasons"), dict):
        reasons = dict(manifest["carry_reasons"])
        for p in new_carry:
            reasons.setdefault(p, "needed_by_scope")
        updated["carry_reasons"] = reasons
    post_plan = capabilities.plan_capabilities(root_path, updated, excluded=excl_list)
    # Guarantee carrying build descriptions never revived any removed production source file
    if set((post_plan.get("selection") or {}).get("retained_files") or ()) != set((plan.get("selection") or {}).get("retained_files") or ()):
        return dict(manifest), {**report, "added_carry": []}
    post_report = inspect_build_closure(root_path, post_plan)
    added_effective = sorted(set(capabilities.carried_paths(post_plan)) - set(capabilities.carried_paths(plan)))
    return updated, {
        **report,
        "added_carry": added_effective,
        "post_closure": post_report,
    }


def lost_criteria_summary(
    plan: dict[str, Any],
    failing_checks: Iterable[str],
    passing_on_original: Iterable[str] | None = None,
    tried_checks: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Identify whether 100% of retained original-passing behavior criteria fail in the reduced tree."""
    kept = set((plan.get("selection") or {}).get("kept") or ())
    whole = scope_baseline.kept_whole(plan)
    authored = sorted(kept - whole)
    failing_set = {str(name) for name in (failing_checks or ()) if isinstance(name, str)}
    passing_orig = (
        {str(name) for name in passing_on_original if isinstance(name, str)}
        if passing_on_original is not None
        else None
    )
    tried_set = (
        {str(name) for name in tried_checks if isinstance(name, str)}
        if tried_checks is not None
        else None
    )

    declarations = (plan.get("manifest") or {}).get("checks") or []
    eligible: list[dict[str, Any]] = []
    unsampled: list[str] = []
    for chk in declarations:
        if not isinstance(chk, dict) or chk.get("count") is True:
            continue
        name = chk.get("name")
        if not isinstance(name, str) or not name:
            continue
        declared = set(chk.get("capabilities") or ())
        if declared and not (declared & kept):
            continue
        if declared - kept:
            continue
        if tried_set is not None and name not in tried_set:
            unsampled.append(name)
            continue
        if passing_orig is not None and name not in passing_orig:
            continue
        eligible.append(chk)

    surviving = [chk["name"] for chk in eligible if chk["name"] not in failing_set]
    uncovered_authored: list[str] = []
    for cap in authored:
        unsampled_cov = [
            chk["name"]
            for chk in declarations
            if isinstance(chk, dict)
            and chk.get("count") is not True
            and isinstance(chk.get("name"), str)
            and chk["name"] in unsampled
            and (not chk.get("capabilities") or cap in (chk.get("capabilities") or ()))
        ]
        if unsampled_cov:
            continue
        covering = [
            chk["name"]
            for chk in eligible
            if not chk.get("capabilities") or cap in (chk.get("capabilities") or ())
        ]
        if covering and all(name in failing_set for name in covering):
            uncovered_authored.append(cap)

    complete_evidence = not unsampled
    return {
        "complete_evidence": complete_evidence,
        "unsampled_checks": unsampled,
        "authored_capabilities": authored,
        "eligible_checks": [chk["name"] for chk in eligible],
        "surviving_checks": surviving,
        "lost_all_checks": bool(eligible) and not surviving and complete_evidence,
        "uncovered_authored_capabilities": uncovered_authored,
    }
