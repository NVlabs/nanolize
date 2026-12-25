# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Standard package consumer public-entrypoint resolution, contract self-checking,
and full-import boundary fencing / re-export salvage for differential probes.

Separates:
1. Authoritative consumer entrypoints (e.g. Node ``package.json`` ``exports`` condition &
   pattern-specificity resolution with explicit ``null`` subpath blocks, ``types`` condition
   filtering, and ``graph_contract.es_entry`` generation/validation; Python contracted public
   modules; C/C++ public headers) from internal implementation files and test-only couplings.
2. Internal hotspot attribution (``target_symbol`` may legitimately name an internal module
   where code changed) from actual probe imports (every direct repo-local static, side-effect,
   ``require``, or literal dynamic ``import()`` in a probe MUST resolve to an allowed public
   entrypoint, salvaging named imports to a unique public barrel re-export when unambiguous
   so they still undergo full dual-side Original + Candidate sandbox adjudication).
"""

from __future__ import annotations

import ast
import json
import os
import posixpath
import re
import shlex
import shutil
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

from . import ecosystems, es_contract, es_imports, es_modules, graph_contract

_TYPE_ONLY_CONDITIONS = frozenset({"types", "typings"})
_PROBE_VIRTUAL_PATH = ".nanolize_diff_probe/probe.test.mjs"
_STAGE_REL_PREFIX_RE = re.compile(
    r"""((?:from\s+|import\s+(?!.*?\bfrom\b)|import\s*\(\s*|require\s*\(\s*)['"])\./(?!(?:ref_oracle|_ro_)[A-Za-z0-9_.-]*['"])"""
)


def stage_node_probe_code(test_code: str) -> str:
    """Normalize root-relative ``./...`` specifiers to ``../...`` for ``.nanolize_diff_probe/probe.test.mjs``."""
    if not isinstance(test_code, str) or not test_code:
        return ""
    # Handle both `from './...'` / `import('./...')` / `require('./...')` AND side-effect `import './...'`
    code = re.sub(
        r"""((?:from\s+|import\s*\(\s*|require\s*\(\s*)['"])\./(?!(?:ref_oracle|_ro_)[A-Za-z0-9_.-]*['"])""",
        r"\1../",
        test_code,
    )
    code = re.sub(
        r"""(^\s*import\s+['"])\./(?!(?:ref_oracle|_ro_)[A-Za-z0-9_.-]*['"])""",
        r"\1../",
        code,
        flags=re.M,
    )
    return code


def _normalize_exports_table(exports_val: Any) -> dict[str, Any] | None:
    """Normalize ``package.json`` ``exports`` into a ``{"./...": target}`` subpath dictionary."""
    if exports_val is None:
        return None
    if isinstance(exports_val, (str, list)):
        return {".": exports_val}
    if isinstance(exports_val, dict):
        if not exports_val:
            return {}
        if any(isinstance(k, str) and k.startswith(".") for k in exports_val):
            return {k: v for k, v in exports_val.items() if isinstance(k, str) and k.startswith(".")}
        return {".": exports_val}
    return None


def _pattern_key_sort_key(key: str) -> tuple[int, int, str]:
    """Node ESM ``PATTERN_KEY_COMPARE`` ordering: longer prefix before ``*``, then longer suffix after ``*``."""
    before, _, after = key.partition("*")
    return (-len(before), -len(after), key)


_BASE_CONDITIONS_BY_MODE: dict[str, frozenset[str]] = {
    "import": frozenset({"node", "import", "default"}),
    "require": frozenset({"node", "require", "default"}),
}
_RUNNER_DEPENDENT_NODE_CONDITIONS: frozenset[str] = frozenset({"node-addons", "module-sync"})
_NODE_VALUE_FLAGS: frozenset[str] = frozenset({
    "-r", "--require", "--import", "--loader", "--experimental-loader",
    "-C", "--conditions", "--input-type", "--test-reporter", "--test-reporter-destination",
    "--test-name-pattern", "--test-skip-pattern", "--test-concurrency", "--test-timeout",
    "--watch-path", "--redirect-warnings", "--diagnostic-dir", "--heapsnapshot-signal",
    "--prof-process", "--title", "--max-old-space-size",
})
_NODE_RUNNER_COND_CACHE: dict[tuple[str, float, tuple[str, ...], str], tuple[frozenset[str], frozenset[str]]] = {}


def parse_node_condition_flags(
    node_argv_tokens: list[str] | tuple[str, ...],
    node_options_raw: str = "",
) -> tuple[set[str], set[str], list[str]]:
    """Parse Node CLI / ``NODE_OPTIONS`` condition flags in evaluation order (``NODE_OPTIONS`` then ``argv``).

    Returns ``(explicitly_enabled, explicitly_disabled, forward_cli_flags)``.
    """
    enabled: set[str] = set()
    disabled: set[str] = set()
    forward: list[str] = []

    try:
        opt_tokens = shlex.split(node_options_raw) if node_options_raw.strip() else []
    except ValueError:
        opt_tokens = node_options_raw.split()

    def _consume(tokens: list[str] | tuple[str, ...], *, record_forward: bool) -> None:
        i = 0
        while i < len(tokens):
            tok = str(tokens[i])
            if tok == "--" or tok in ("-e", "--eval", "-p", "--print", "-c", "--check", "-i", "--interactive"):
                break
            if not tok.startswith("-"):
                # Reached script positional argument; subsequent flags belong to the user script, not Node
                break
            if tok == "--no-addons":
                disabled.add("node-addons")
                enabled.discard("node-addons")
                if record_forward:
                    forward.append(tok)
                i += 1
                continue
            if tok == "--no-experimental-require-module":
                disabled.add("module-sync")
                enabled.discard("module-sync")
                if record_forward:
                    forward.append(tok)
                i += 1
                continue
            if tok == "--experimental-require-module":
                enabled.add("module-sync")
                disabled.discard("module-sync")
                if record_forward:
                    forward.append(tok)
                i += 1
                continue
            if tok in ("-C", "--conditions") and i + 1 < len(tokens):
                cval = str(tokens[i + 1]).strip()
                if cval:
                    enabled.add(cval)
                    disabled.discard(cval)
                    if record_forward:
                        forward.extend([tok, cval])
                i += 2
                continue
            if tok.startswith("--conditions="):
                cval = tok[len("--conditions=") :].strip()
                if cval:
                    enabled.add(cval)
                    disabled.discard(cval)
                    if record_forward:
                        forward.append(tok)
                i += 1
                continue
            if tok in _NODE_VALUE_FLAGS and i + 1 < len(tokens):
                i += 2
                continue
            i += 1

    _consume(opt_tokens, record_forward=False)
    _consume(node_argv_tokens, record_forward=True)
    return enabled, disabled, forward


def resolve_node_runner_conditions(plan: dict[str, Any] | None) -> dict[str, Any]:
    """Determine active and unconfirmed Node ``exports`` conditions for the authorized runner in ``plan``."""
    checks = (((plan or {}).get("manifest") or {}).get("checks")) if isinstance(plan, dict) else None
    kept = set(((plan or {}).get("selection") or {}).get("kept") or ())
    if not isinstance(checks, list) or not checks:
        return {
            "runner_confirmed": False,
            "extra_active": frozenset(),
            "uncertain": _RUNNER_DEPENDENT_NODE_CONDITIONS,
            "forward_flags": [],
        }

    runner_profiles: list[tuple[set[str], set[str], list[str]]] = []
    for chk in checks:
        if not isinstance(chk, dict) or chk.get("count") is True:
            continue
        declared = set(chk.get("capabilities") or ())
        if kept and declared and not (declared & kept):
            continue
        argv = [str(a) for a in (chk.get("argv") or ()) if isinstance(a, (str, int, float))]
        if not argv:
            continue
        chk_env = chk.get("env") if isinstance(chk.get("env"), dict) else {}
        node_opts = str(chk_env.get("NODE_OPTIONS") or "")

        node_exe: str | None = None
        node_flag_tokens: list[str] = []
        base0 = Path(argv[0]).name.lower()
        if base0 in ("node", "node.exe"):
            node_exe = argv[0]
            node_flag_tokens = argv[1:]
        elif base0 == "env":
            for idx, tok in enumerate(argv[1:], start=1):
                if "=" not in tok:
                    if Path(tok).name.lower() in ("node", "node.exe"):
                        node_exe = tok
                        node_flag_tokens = argv[idx + 1 :]
                    break
        if node_exe is None:
            # Check sibling `node` next to an authorized absolute tool path or inside explicit `chk_env["PATH"]`
            exe_p = Path(argv[0])
            search_dirs: list[Path] = []
            if exe_p.is_absolute() and exe_p.parent.is_dir():
                search_dirs.append(exe_p.parent)
            for pdir in str(chk_env.get("PATH") or "").split(os.pathsep):
                if pdir and Path(pdir).is_dir():
                    search_dirs.append(Path(pdir))
            for sdir in search_dirs:
                cand = sdir / "node"
                if cand.is_file() and os.access(cand, os.X_OK):
                    node_exe = str(cand)
                    break

        if node_exe is None:
            continue

        enabled, disabled, fwd = parse_node_condition_flags(node_flag_tokens, node_opts)
        resolved_bin: str | None = None
        p_bin = Path(node_exe)
        if p_bin.is_file() and os.access(p_bin, os.X_OK):
            resolved_bin = str(p_bin.resolve())
        elif chk_env.get("PATH"):
            resolved_bin = shutil.which(node_exe, path=str(chk_env["PATH"]))
        else:
            resolved_bin = shutil.which(node_exe)

        active_here = set(enabled)
        uncertain_here: set[str] = set()
        need_probe = _RUNNER_DEPENDENT_NODE_CONDITIONS - enabled - disabled
        if need_probe:
            if resolved_bin and Path(resolved_bin).is_file():
                try:
                    st_mt = Path(resolved_bin).stat().st_mtime
                except OSError:
                    st_mt = 0.0
                ckey = (resolved_bin, st_mt, tuple(fwd), node_opts)
                cached = _NODE_RUNNER_COND_CACHE.get(ckey)
                if cached is None:
                    probe_env = {**os.environ, **{str(k): str(v) for k, v in chk_env.items()}, "NODE_NO_WARNINGS": "1"}
                    try:
                        proc = subprocess.run(
                            [
                                resolved_bin,
                                *fwd,
                                "-p",
                                "JSON.stringify({rm:!!(process.features&&process.features.require_module),na:process.execArgv.includes('--no-addons')})",
                            ],
                            env=probe_env,
                            capture_output=True,
                            text=True,
                            timeout=3,
                        )
                        lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip().startswith("{")]
                        parsed = json.loads(lines[-1]) if (proc.returncode == 0 and lines) else None
                    except (OSError, subprocess.SubprocessError, ValueError):
                        parsed = None
                    if isinstance(parsed, dict):
                        p_act: set[str] = set()
                        if not parsed.get("na"):
                            p_act.add("node-addons")
                        if parsed.get("rm"):
                            p_act.add("module-sync")
                        cached = (frozenset(p_act), frozenset())
                    else:
                        cached = (frozenset(), frozenset(need_probe))
                    _NODE_RUNNER_COND_CACHE[ckey] = cached
                active_here |= (set(cached[0]) & need_probe)
                uncertain_here |= (set(cached[1]) & need_probe)
            else:
                uncertain_here |= need_probe

        active_here -= disabled
        runner_profiles.append((active_here, uncertain_here, fwd))

    if not runner_profiles:
        return {
            "runner_confirmed": False,
            "extra_active": frozenset(),
            "uncertain": _RUNNER_DEPENDENT_NODE_CONDITIONS,
            "forward_flags": [],
        }

    common_active = set(runner_profiles[0][0])
    union_active = set(runner_profiles[0][0])
    union_uncertain = set(runner_profiles[0][1])
    for act_s, unc_s, _ in runner_profiles[1:]:
        common_active &= act_s
        union_active |= act_s
        union_uncertain |= unc_s
    disagreed = union_active - common_active
    return {
        "runner_confirmed": not bool(union_uncertain | disagreed),
        "extra_active": frozenset(common_active),
        "uncertain": frozenset(union_uncertain | disagreed),
        "forward_flags": list(runner_profiles[0][2]),
    }


def _conditions_for_mode(
    mode: str,
    runner_conditions: dict[str, Any] | None = None,
) -> tuple[frozenset[str], frozenset[str]]:
    base = _BASE_CONDITIONS_BY_MODE.get(mode, _BASE_CONDITIONS_BY_MODE["import"])
    if runner_conditions is None:
        return base, _RUNNER_DEPENDENT_NODE_CONDITIONS
    extra = frozenset(runner_conditions.get("extra_active") or ())
    unc = frozenset(runner_conditions.get("uncertain") or ()) - base - extra
    return base | extra, unc


def _eval_condition_for_mode(
    node: Any,
    subst: str | None = None,
    mode: str = "import",
    *,
    runner_conditions: dict[str, Any] | None = None,
) -> tuple[str, str | None]:
    """Evaluate a ``package.json`` ``exports`` target for ``mode`` under ``runner_conditions``.

    Follows Node.js ``PACKAGE_TARGET_RESOLVE`` declaration-order semantics with five states:
    - ``('resolved', target_path)``: matched a confirmed active runtime target;
    - ``('blocked', None)``: matched a confirmed active ``null`` block before any runtime target;
    - ``('uncertain', None)``: encountered an unconfirmed runner-dependent condition that could resolve or block;
    - ``('unmatched', None)``: no active runtime condition matched (e.g. only ``types`` or opposite mode);
    - ``('invalid', None)``: malformed target value.
    """
    if node is None:
        return "blocked", None
    if isinstance(node, str):
        val = node.replace("*", subst) if subst is not None else node
        if not val.startswith("./"):
            return "invalid", None
        if ecosystems.is_declaration(val) or PurePosixPath(val).name == "package.json":
            return "unmatched", None
        return "resolved", val
    if isinstance(node, list):
        if not node:
            return "blocked", None
        saw_blocked = False
        for item in node:
            state, target = _eval_condition_for_mode(item, subst, mode=mode, runner_conditions=runner_conditions)
            if state == "resolved" and target is not None:
                return "resolved", target
            if state == "uncertain":
                return "uncertain", None
            if state == "blocked":
                saw_blocked = True
        return ("blocked" if saw_blocked else "unmatched"), None
    if isinstance(node, dict):
        active, uncertain = _conditions_for_mode(mode, runner_conditions)
        for cond, inner in node.items():
            if not isinstance(cond, str) or cond in _TYPE_ONLY_CONDITIONS:
                continue
            if cond in uncertain:
                u_state, _ = _eval_condition_for_mode(inner, subst, mode=mode, runner_conditions=runner_conditions)
                if u_state == "unmatched":
                    continue
                return "uncertain", None
            if cond not in active:
                continue
            state, target = _eval_condition_for_mode(inner, subst, mode=mode, runner_conditions=runner_conditions)
            if state == "resolved" and target is not None:
                return "resolved", target
            if state == "uncertain":
                return "uncertain", None
            if state == "blocked":
                # In Node.js, matching an active condition mapped to `null` immediately blocks the subpath
                # without falling through to later `"default"` keys!
                return "blocked", None
        return "unmatched", None
    return "invalid", None


def resolve_exports_subpath_for_mode(
    subpath: str,
    exports_table: dict[str, Any],
    *,
    mode: str = "import",
    runner_conditions: dict[str, Any] | None = None,
) -> tuple[str, str | None]:
    """Resolve ``subpath`` for ``mode``; returns ``(state, target_path)`` in ``{'resolved','blocked','uncertain','unmatched'}``."""
    if subpath in exports_table:
        state, target = _eval_condition_for_mode(
            exports_table[subpath], None, mode=mode, runner_conditions=runner_conditions
        )
        if state == "resolved" and target:
            return "resolved", target
        if state in ("blocked", "uncertain"):
            return state, None
        return "unmatched", None

    pattern_keys = sorted(
        (k for k in exports_table if k.count("*") == 1),
        key=_pattern_key_sort_key,
    )
    for key in pattern_keys:
        before, after = key.split("*")
        if subpath.startswith(before) and subpath.endswith(after) and len(subpath) >= len(before) + len(after):
            subst = subpath[len(before) : len(subpath) - len(after)]
            state, target = _eval_condition_for_mode(
                exports_table[key], subst, mode=mode, runner_conditions=runner_conditions
            )
            if state == "resolved" and target:
                return "resolved", target
            if state in ("blocked", "uncertain"):
                return state, None
            return "unmatched", None

    return "blocked", None


def resolve_exports_subpath(
    subpath: str,
    exports_table: dict[str, Any],
    *,
    modes: tuple[str, ...] = ("import", "require"),
    runner_conditions: dict[str, Any] | None = None,
) -> tuple[list[str], bool]:
    """Resolve ``subpath`` across ``modes``; return ``(reachable_runtime_targets, blocked_across_all_modes)``."""
    targets: list[str] = []
    for mode in modes:
        state, target = resolve_exports_subpath_for_mode(
            subpath, exports_table, mode=mode, runner_conditions=runner_conditions
        )
        if state == "resolved" and target and target not in targets:
            targets.append(target)
    return targets, not targets


def _source_of_target(
    target_path: str,
    *,
    subpath: str,
    package: dict[str, Any],
    inventory: set[str],
) -> str | None:
    """Map a ``package.json`` target path to a **unique** source file in ``inventory`` (never guessing when ambiguous)."""
    if target_path in inventory:
        return target_path
    norm_exact = posixpath.normpath(target_path)
    if norm_exact in inventory:
        return norm_exact
    if norm_exact.startswith(("../", "/")) or norm_exact in (".", ".."):
        return None

    stem = es_contract._stem(norm_exact)
    parts = [p for p in stem.split("/") if p]
    stripped_built = False
    while parts and parts[0] in es_contract.BUILT:
        parts.pop(0)
        stripped_built = True

    matches: list[str] = []
    if parts:
        rel_stem = "/".join(parts)
        cand_stems = ("src/" + rel_stem, rel_stem) if stripped_built else (rel_stem,)
        for cand_stem in cand_stems:
            for ending in (*es_contract.SOURCE, *("/index" + e for e in es_contract.SOURCE)):
                cand = cand_stem + ending
                if cand in inventory and cand not in matches:
                    matches.append(cand)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        return None

    # Fallback strictly via `es_contract.source_of` ONLY when `es_contract.source_of` itself finds a unique match
    direct = es_contract.source_of(target_path, inventory)
    if direct:
        return direct

    # For root `.` export whose built artifact has a bundle name (e.g. `./dist/bundle.mjs`),
    # honor explicit `package.json` `"source"` when it uniquely names a runtime file in `inventory`.
    if subpath == ".":
        pkg_source = package.get("source")
        if isinstance(pkg_source, str) and pkg_source:
            src_resolved = es_contract.source_of(pkg_source, inventory)
            if src_resolved:
                return src_resolved
    return None


def _collect_node_inventory(root: Path, plan: dict[str, Any]) -> tuple[set[str], set[str]]:
    """Return ``(every_repo_file, production_node_inventory)`` on ``root``."""
    removed = set()
    kept = set((plan.get("selection") or {}).get("kept") or ())
    removed_caps = set((plan.get("selection") or {}).get("removed") or ())
    for cap in plan.get("capabilities") or ():
        if isinstance(cap, dict) and cap.get("id") in removed_caps and cap.get("id") not in kept:
            for f in cap.get("files") or ():
                if isinstance(f, str):
                    removed.add(f)

    every: set[str] = set()
    skip_dirs = {".git", "node_modules", ".nanolize_diff_probe", "__pycache__"}
    if root.is_dir():
        for p in root.rglob("*"):
            if not p.is_file() or p.is_symlink():
                continue
            rel_parts = p.relative_to(root).parts
            if any(part in skip_dirs for part in rel_parts):
                continue
            rel = p.relative_to(root).as_posix()
            if rel not in removed:
                every.add(rel)

    from .repository import MODULE_SUFFIXES, module_file

    def _is_valid_node_source(rel_path: str, entry: dict | None = None) -> bool:
        if not rel_path or rel_path in removed:
            return False
        if not ecosystems.is_source(rel_path, ecosystems.NODE):
            return False
        if ecosystems.is_test_name(rel_path, ecosystems.NODE):
            return False
        if any(part in ("test", "tests", "__tests__", "dist", "build") for part in PurePosixPath(rel_path).parts[:-1]):
            return False
        if PurePosixPath(rel_path).suffix.lower() in MODULE_SUFFIXES:
            if isinstance(entry, dict) and entry.get("kind") is not None and entry.get("kind") != "source":
                return False
            if root.is_dir() and (root / rel_path).is_file() and not module_file(root, rel_path):
                return False
        return True

    raw_inv: list[str] = []
    for item in plan.get("inventory") or ():
        if isinstance(item, str):
            if _is_valid_node_source(item):
                raw_inv.append(item)
        elif isinstance(item, dict) and isinstance(item.get("path"), str):
            if _is_valid_node_source(item["path"], entry=item):
                raw_inv.append(item["path"])
    if raw_inv:
        inv = set(raw_inv)
        every |= inv
        return every, inv

    inv = {rel for rel in every if _is_valid_node_source(rel)}
    return every, inv


def _resolve_binding_identity(
    files_helper: es_contract._Files,
    module_path: str,
    export_name: str,
    _seen: frozenset[tuple[str, str]] = frozenset(),
) -> tuple[str, str, str | None, bool] | None:
    """Resolve ``(module_path, export_name)`` to canonical ``(defining_file, defining_local_name, kind, type_only)``.

    Returns ``None`` on cycle, missing export, or ambiguous ``export *`` star collision across multiple barrels.
    """
    key = (module_path, export_name)
    if key in _seen:
        return None
    next_seen = _seen | {key}
    own, taken, stars = files_helper.shape(module_path)
    if export_name in own:
        kind, is_type = own[export_name]
        return (module_path, export_name, kind, bool(is_type))
    if export_name in taken:
        target, local_name, is_type = taken[export_name]
        if is_type:
            return (target, local_name, None, True)
        return _resolve_binding_identity(files_helper, target, local_name, next_seen)
    if export_name not in ("default", "*"):
        star_hits: list[tuple[str, str, str | None, bool]] = []
        for star_target in stars:
            hit = _resolve_binding_identity(files_helper, star_target, export_name, next_seen)
            if hit is not None and not hit[3]:
                star_hits.append(hit)
        unique_defs = {(h[0], h[1]) for h in star_hits}
        if len(unique_defs) == 1:
            return star_hits[0]
        if len(unique_defs) > 1:
            return None
    return None


def _is_pure_type_module(files_helper: es_contract._Files, rel_path: str) -> bool:
    """Return True if ``rel_path`` is a declaration file or exports exclusively TypeScript types/interfaces."""
    if ecosystems.is_declaration(rel_path):
        return True
    rec = files_helper.record(rel_path)
    if rec is None:
        return False
    exported_names = files_helper.names(rel_path)
    if not exported_names:
        # Check if the file only has `export type` / `type` / `interface` declarations and zero runtime exports
        exports_raw = rec.get("exports") or []
        if exports_raw and all(bool(item.get("type_only")) for item in exports_raw):
            return True
        return False
    has_runtime_value = False
    for name in exported_names:
        where = files_helper.where(rel_path, name)
        if where is None or not where[2]:
            has_runtime_value = True
            break
    return not has_runtime_value


def _match_wildcard_subpaths_to_inventory(
    exports_table: dict[str, Any],
    package: dict[str, Any],
    inventory: set[str],
    *,
    mode: str = "import",
    runner_conditions: dict[str, Any] | None = None,
) -> tuple[dict[str, set[str]], set[str]]:
    """Expand wildcard keys in ``exports_table`` against ``inventory`` for ``mode`` while honoring ``null`` blocks."""
    subpath_sources: dict[str, set[str]] = {}
    blocked_sources: set[str] = set()
    pattern_keys = sorted((k for k in exports_table if k.count("*") == 1), key=_pattern_key_sort_key)
    if not pattern_keys:
        return subpath_sources, blocked_sources

    for key in pattern_keys:
        key_before, key_after = key.split("*")
        t_state, tmpl = _eval_condition_for_mode(
            exports_table[key], "*", mode=mode, runner_conditions=runner_conditions
        )
        if t_state != "resolved" or not tmpl or tmpl.count("*") != 1:
            continue
        t_norm = posixpath.normpath(tmpl)
        t_before, t_after = t_norm.split("*")
        t_after_stem = es_contract._stem(t_after) if t_after else ""
        t_parts = [p for p in t_before.split("/") if p]
        while t_parts and t_parts[0] in es_contract.BUILT:
            t_parts.pop(0)
        alt_prefixes = [t_before.lstrip("./")]
        if t_parts != [p for p in t_before.split("/") if p]:
            rest_pref = "/".join(t_parts)
            alt_prefixes.extend([f"src/{rest_pref}".rstrip("/") + ("/" if t_before.endswith("/") or not rest_pref else ""), rest_pref])

        for inv_file in sorted(inventory):
            inv_stem = es_contract._stem(inv_file)
            for pref in alt_prefixes:
                if not inv_stem.startswith(pref):
                    continue
                rem = inv_stem[len(pref) :]
                if t_after_stem and not rem.endswith(t_after_stem):
                    continue
                subst = rem[: len(rem) - len(t_after_stem)] if t_after_stem else rem
                if not subst:
                    continue
                candidate_subpath = f"{key_before}{subst}{key_after}"
                win_state, win_target = resolve_exports_subpath_for_mode(
                    candidate_subpath, exports_table, mode=mode, runner_conditions=runner_conditions
                )
                if win_state != "resolved" or not win_target:
                    blocked_sources.add(inv_file)
                else:
                    s = _source_of_target(win_target, subpath=candidate_subpath, package=package, inventory=inventory)
                    if s == inv_file:
                        subpath_sources.setdefault(candidate_subpath, set()).add(inv_file)

    return subpath_sources, blocked_sources


def check_manifest_contract_declarations(manifest: dict[str, Any] | None, kept: set[str] | None = None) -> dict[str, Any]:
    """Detect external capabilities with non-empty ``interface`` entries that parse to 0 contract symbols."""
    if not isinstance(manifest, dict):
        return {"has_external_interface": False, "parsed_count": 0, "warning": None}
    caps = manifest.get("capabilities") or []
    has_ext_entries = False
    raw_count = 0
    for node in caps:
        if not isinstance(node, dict):
            continue
        if kept is not None and node.get("id") not in kept:
            continue
        entries = node.get("interface") or []
        if entries:
            has_ext_entries = True
            raw_count += len(entries)
    if not has_ext_entries:
        return {"has_external_interface": False, "parsed_count": 0, "warning": None}
    py_n = graph_contract.names(manifest, kept)
    es_n = graph_contract.es_names(manifest, kept)
    progs = graph_contract.program_paths(manifest, kept)
    parsed_total = len(py_n) + len(es_n) + len(progs)
    warning = (
        f"Manifest declares {raw_count} interface entries on retained capabilities, but graph_contract parsed 0 structured symbols."
        if parsed_total == 0
        else None
    )
    return {
        "has_external_interface": True,
        "raw_entry_count": raw_count,
        "parsed_count": parsed_total,
        "warning": warning,
    }


def resolve_public_entrypoints(
    original_root: str | Path,
    plan: dict[str, Any] | None,
    language: str,
) -> dict[str, Any]:
    """Resolve authoritative consumer public entrypoints and runtime re-export provenance."""
    orig_root = Path(original_root).expanduser().resolve()
    eff_plan = plan if isinstance(plan, dict) else {}
    manifest = eff_plan.get("manifest") if isinstance(eff_plan.get("manifest"), dict) else None
    kept_list = (eff_plan.get("selection") or {}).get("kept")
    kept = set(kept_list) if isinstance(kept_list, list) and kept_list else None
    decl_check = check_manifest_contract_declarations(manifest, kept)

    if language == "python":
        raw_syms = set(graph_contract.names(manifest, kept)) if manifest else set()
        gc_obj = eff_plan.get("graph_contract")
        if isinstance(gc_obj, dict):
            for entry in gc_obj.get("interface") or ():
                if isinstance(entry, str) and "." in entry:
                    raw_syms.add(entry.strip())
        leaf_mods = {sym.rsplit(".", 1)[0] for sym in raw_syms if "." in sym}
        c_mods = set(leaf_mods)
        for mod in list(leaf_mods):
            parts = mod.split(".")
            for idx in range(1, len(parts)):
                c_mods.add(".".join(parts[:idx]))
        p_roots = {m.split(".", 1)[0] for m in c_mods if m}
        return {
            "language": "python",
            "strict_boundary": bool(raw_syms and c_mods),
            "allowed_entrypoints": leaf_mods,
            "leaf_contract_modules": leaf_mods,
            "contract_symbols": raw_syms,
            "contract_modules": c_mods,
            "project_roots": p_roots,
            "subpath_to_sources": {},
            "reexport_map": {},
            "contract_warning": decl_check["warning"],
            "es_entries": [],
        }

    if language == "cpp":
        inv_raw = eff_plan.get("inventory")
        inv_set = set(inv_raw.keys() if isinstance(inv_raw, dict) else (inv_raw or ()))
        headers = {
            f for f in inv_set
            if isinstance(f, str) and PurePosixPath(f).suffix.lower() in (".h", ".hpp", ".hh", ".hxx")
        }
        pub_inc_headers = {f for f in headers if f.startswith("include/") or "/include/" in f}
        return {
            "language": "cpp",
            "strict_boundary": bool(pub_inc_headers and (headers - pub_inc_headers)),
            "allowed_entrypoints": pub_inc_headers if pub_inc_headers else headers,
            "inventory": inv_set,
            "subpath_to_sources": {},
            "reexport_map": {},
            "contract_warning": decl_check["warning"],
            "es_entries": [],
        }

    if language == "swift":
        from . import differential_adapters

        sw_info = differential_adapters._parse_swiftpm_manifest_details(orig_root)
        if sw_info:
            allowed_mods = set((sw_info.get("library_targets") or {}).keys())
            for _, tgts in (sw_info.get("library_products") or ()):
                allowed_mods.update(tgts)
            disallowed_mods = (
                set(sw_info.get("executable_targets") or ())
                | set(sw_info.get("internal_targets") or ())
                | set((sw_info.get("test_targets") or {}).keys())
            ) - allowed_mods
        else:
            allowed_mods, disallowed_mods = set(), set()
        return {
            "language": "swift",
            "strict_boundary": bool(allowed_mods),
            "allowed_entrypoints": allowed_mods,
            "disallowed_modules": disallowed_mods,
            "subpath_to_sources": {},
            "reexport_map": {},
            "contract_warning": decl_check["warning"],
            "es_entries": [],
        }

    if language != "node":
        return {
            "language": language,
            "strict_boundary": False,
            "allowed_entrypoints": set(),
            "subpath_to_sources": {},
            "reexport_map": {},
            "contract_warning": decl_check["warning"],
            "es_entries": [],
        }

    every, inventory = _collect_node_inventory(orig_root, eff_plan)
    package = es_contract._read_package(orig_root)
    pkg_name = package.get("name") if isinstance(package.get("name"), str) else ""
    exports_table = _normalize_exports_table(package.get("exports")) if "exports" in package else None
    files_helper = es_contract._Files(orig_root, every, inventory)

    allowed_by_mode: dict[str, set[str]] = {"import": set(), "require": set()}
    subpath_to_sources: dict[str, set[str]] = {}
    unmapped_targets: list[dict[str, Any]] = []
    uncertain_subpaths: list[dict[str, Any]] = []
    strict_boundary = False
    runner_cond = resolve_node_runner_conditions(eff_plan)
    contract_es = set(graph_contract.es_names(manifest, kept)) if manifest else set()
    contract_files = {item.split(":", 1)[0] for item in contract_es if ":" in item}

    if exports_table is not None:
        # Whenever `package.json` declares `"exports"`, the package boundary is STRICT
        # even if 0 runtime entrypoints exist (e.g. `{".": null}`, types-only, or unconfirmed runner conditions)!
        strict_boundary = True
        for mode in ("import", "require"):
            for key in sorted(k for k in exports_table if "*" not in k):
                state, target = resolve_exports_subpath_for_mode(
                    key, exports_table, mode=mode, runner_conditions=runner_cond
                )
                if state == "uncertain":
                    uncertain_subpaths.append({"subpath": key, "mode": mode, "reason": "runner_condition_unconfirmed"})
                    continue
                if state != "resolved" or not target:
                    continue
                src = _source_of_target(target, subpath=key, package=package, inventory=inventory)
                if src is None:
                    unmapped_targets.append({"subpath": key, "mode": mode, "target": target})
                    continue
                if not _is_pure_type_module(files_helper, src):
                    allowed_by_mode[mode].add(src)
                    subpath_to_sources.setdefault(key, set()).add(src)
            wc_map, _ = _match_wildcard_subpaths_to_inventory(
                exports_table, package, inventory, mode=mode, runner_conditions=runner_cond
            )
            for sp, srcs in wc_map.items():
                for src in srcs:
                    if not _is_pure_type_module(files_helper, src):
                        allowed_by_mode[mode].add(src)
                        subpath_to_sources.setdefault(sp, set()).add(src)
        allowed_entrypoints = allowed_by_mode["import"] | allowed_by_mode["require"]
    elif contract_files:
        allowed_entrypoints = {f for f in contract_files if f in inventory and not _is_pure_type_module(files_helper, f)}
        allowed_by_mode["import"] = set(allowed_entrypoints)
        allowed_by_mode["require"] = set(allowed_entrypoints)
        strict_boundary = True
    else:
        entry_candidates: list[str] = []
        for field in ("source", "module", "main", "browser"):
            val = package.get(field)
            if isinstance(val, str) and val:
                src = _source_of_target(val, subpath=".", package=package, inventory=inventory)
                if src and not _is_pure_type_module(files_helper, src) and src not in entry_candidates:
                    entry_candidates.append(src)
        if entry_candidates:
            allowed_entrypoints = set(entry_candidates)
            allowed_by_mode["import"] = set(allowed_entrypoints)
            allowed_by_mode["require"] = set(allowed_entrypoints)
            subpath_to_sources["."] = set(allowed_entrypoints)
        else:
            allowed_entrypoints = set()
        if decl_check["warning"]:
            strict_boundary = True

    # Build runtime `graph_contract.es_entry` list & exact canonical `(def_file, def_local_name) -> [(ep, pub_export)]` map
    es_entries: list[str] = []
    identity_to_public_import: dict[tuple[str, str], list[tuple[str, str]]] = {}

    for ep in sorted(allowed_entrypoints):
        ep_allows_esm = ep in allowed_by_mode["import"]
        for exp_name in files_helper.names(ep):
            ident = _resolve_binding_identity(files_helper, ep, exp_name)
            if ident is not None and ident[3]:
                continue
            where = files_helper.where(ep, exp_name)
            if where is not None and where[2]:
                continue
            kind = (ident[2] if ident else (where[1] if where else None))
            if kind in ("name", "expression"):
                kind = None
            entry_str = graph_contract.es_entry(ep, exp_name, kind)
            if entry_str is not None:
                es_entries.append(entry_str)
            if ep_allows_esm and ident is not None and not ident[3] and exp_name not in ("*", "default"):
                def_key = (ident[0], ident[1])
                identity_to_public_import.setdefault(def_key, []).append((ep, exp_name))

    # Strict uniqueness ONLY (`len(dedup_opts) == 1`): never guess among multiple public entrypoints!
    identity_reexport_map: dict[tuple[str, str], tuple[str, str]] = {}
    for def_key, options in identity_to_public_import.items():
        dedup_opts = list(dict.fromkeys(options))
        if len(dedup_opts) == 1:
            identity_reexport_map[def_key] = dedup_opts[0]

    # Map `(internal_module, export_name_on_that_module)` -> `(unique_ep, public_export_name)` ONLY when
    # `(internal_module, export_name_on_that_module)` resolves to the exact same canonical `(def_file, def_local_name)`!
    reexport_map: dict[tuple[str, str], tuple[str, str]] = dict(identity_reexport_map)
    if identity_reexport_map:
        for mod_file in sorted(inventory - allowed_by_mode["import"]):
            for mod_exp in files_helper.names(mod_file):
                ident = _resolve_binding_identity(files_helper, mod_file, mod_exp)
                if ident is not None and not ident[3]:
                    pub_hit = identity_reexport_map.get((ident[0], ident[1]))
                    if pub_hit is not None:
                        reexport_map[(mod_file, mod_exp)] = pub_hit

    verified_es_names = graph_contract.es_names(
        {"capabilities": [{"id": "_check", "surface": "external", "interface": sorted(set(es_entries))}]}
    ) if es_entries else []

    return {
        "language": "node",
        "package_name": pkg_name,
        "has_exports_field": exports_table is not None,
        "exports_table": exports_table,
        "strict_boundary": strict_boundary,
        "allowed_entrypoints": allowed_entrypoints,
        "allowed_entrypoints_by_mode": {m: sorted(s) for m, s in allowed_by_mode.items()},
        "runner_conditions": runner_cond,
        "uncertain_subpaths": uncertain_subpaths,
        "unmapped_targets": unmapped_targets,
        "subpath_to_sources": {k: sorted(v) for k, v in subpath_to_sources.items()},
        "identity_reexport_map": identity_reexport_map,
        "reexport_map": reexport_map,
        "contract_warning": decl_check["warning"],
        "es_entries": sorted(set(es_entries)),
        "verified_es_names": verified_es_names,
        "every": every,
        "inventory": inventory,
    }


def generate_node_public_interface(
    root: str | Path,
    inventory: set[str] | list[str] | None = None,
    *,
    plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate validated ``graph_contract.es_entry`` declarations strictly from ``package.json`` public entrypoints."""
    root_p = Path(root).expanduser().resolve()
    eff_plan = dict(plan) if isinstance(plan, dict) else {}
    if inventory is not None:
        eff_plan["inventory"] = list(inventory)
    info = resolve_public_entrypoints(root_p, eff_plan, "node")
    return {
        "entry_points": sorted(info["allowed_entrypoints"]),
        "interface": info["es_entries"],
        "es_names": info["verified_es_names"],
        "has_exports_field": info["has_exports_field"],
        "uncertain_subpaths": info.get("uncertain_subpaths") or [],
        "roundtrip_ok": len(info["es_entries"]) == len(info["verified_es_names"]),
    }


def _resolve_raw_node_specifier(
    raw_spec: str,
    *,
    original_root: Path | None,
    all_files: set[str],
    inv_files: set[str],
    pkg: dict[str, Any],
    ts_paths: dict[str, Any],
    proj: es_imports.Project | None,
) -> tuple[bool, str | None]:
    """Return ``(is_project_import, resolved_repo_path)`` for a raw probe specifier."""
    if raw_spec in ("./ref_oracle.mjs", "ref_oracle.mjs") or raw_spec.endswith("/ref_oracle.mjs") or raw_spec.startswith("./_ro_"):
        return False, None
    if raw_spec.startswith("node:"):
        return False, None
    bare_root = "/".join(raw_spec.split("/")[:2]) if raw_spec.startswith("@") else raw_spec.split("/")[0]
    if not es_modules.is_relative(raw_spec) and not raw_spec.startswith("#") and bare_root in es_contract.BUILTIN:
        return False, None

    pkg_name = pkg.get("name") if isinstance(pkg.get("name"), str) else ""
    staged_spec = ("../" + raw_spec[2:]) if raw_spec.startswith("./") else raw_spec

    if es_modules.is_relative(staged_spec):
        resolved = es_modules.resolve(staged_spec, _PROBE_VIRTUAL_PATH, all_files) if all_files else None
        if resolved is None:
            norm = posixpath.normpath(posixpath.join(posixpath.dirname(_PROBE_VIRTUAL_PATH), staged_spec))
            if not norm.startswith(("../", "/")):
                resolved = norm
        return True, resolved

    if pkg_name and (raw_spec == pkg_name or raw_spec.startswith(pkg_name + "/")):
        resolved = None
        if proj is not None:
            hits = [f for f in proj.resolve(raw_spec, _PROBE_VIRTUAL_PATH) if f in inv_files]
            resolved = hits[0] if len(hits) == 1 else None
        if resolved is None and original_root is not None:
            resolved, _ = es_contract.followed(raw_spec, _PROBE_VIRTUAL_PATH, all_files, inv_files, pkg, ts_paths)
        return True, resolved

    if raw_spec.startswith("#") or (ts_paths and es_contract._mapped(raw_spec, ts_paths)):
        resolved = None
        if proj is not None:
            hits = [f for f in proj.resolve(raw_spec, _PROBE_VIRTUAL_PATH) if f in inv_files]
            resolved = hits[0] if len(hits) == 1 else None
        if resolved is None and original_root is not None:
            resolved, _ = es_contract.followed(raw_spec, _PROBE_VIRTUAL_PATH, all_files, inv_files, pkg, ts_paths)
        return True, resolved

    return False, None


def extract_node_repo_imports(
    test_code: str,
    *,
    original_root: Path | None = None,
    every: set[str] | None = None,
    inventory: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Parse all static, side-effect, ``require``, re-export, and dynamic ``import()`` statements in ``test_code``."""
    rec = es_modules.read(test_code, _PROBE_VIRTUAL_PATH)
    items: list[dict[str, Any]] = []
    if not rec.get("complete") or rec.get("undecided"):
        items.append({"kind": "unparseable_module", "resolved": None, "line": 1})
    all_files = every or set()
    inv_files = inventory or all_files
    pkg = es_contract._read_package(original_root) if original_root else {}
    ts_paths = es_contract.aliases(original_root) if original_root else {}
    proj = es_imports.Project(original_root, all_files) if (original_root and all_files) else None

    for imp in rec.get("imports") or ():
        spec = imp.get("specifier")
        if spec is None:
            items.append({**imp, "kind": "computed_dynamic", "resolved": None})
            continue
        is_proj, resolved = _resolve_raw_node_specifier(
            spec,
            original_root=original_root,
            all_files=all_files,
            inv_files=inv_files,
            pkg=pkg,
            ts_paths=ts_paths,
            proj=proj,
        )
        if is_proj:
            items.append({**imp, "kind": "project", "resolved": resolved})
    return items


def validate_and_salvage_probe_imports(
    test_code: str,
    *,
    language: str,
    original_root: str | Path,
    plan: dict[str, Any] | None,
    contract_symbols: set[str] | None = None,
    contract_modules: set[str] | None = None,
    project_roots: set[str] | None = None,
    gc_strict: bool = False,
    entrypoint_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate that EVERY direct repo-local import in ``test_code`` targets an allowed public entrypoint."""
    if not isinstance(test_code, str) or not test_code.strip():
        return {"ok": True, "test_code": test_code, "salvaged": False, "veto_reasons": [], "details": []}

    orig_root = Path(original_root).expanduser().resolve()

    if language == "node":
        info = entrypoint_info or resolve_public_entrypoints(orig_root, plan, "node")
        if not info.get("strict_boundary"):
            return {"ok": True, "test_code": test_code, "salvaged": False, "veto_reasons": [], "details": []}

        allowed_all: set[str] = set(info["allowed_entrypoints"])
        by_mode_raw = info.get("allowed_entrypoints_by_mode") or {}
        allowed_import: set[str] = set(by_mode_raw.get("import") if "import" in by_mode_raw else allowed_all)
        allowed_require: set[str] = set(by_mode_raw.get("require") if "require" in by_mode_raw else allowed_all)
        exports_table = info.get("exports_table")
        runner_cond = info.get("runner_conditions") or resolve_node_runner_conditions(plan)
        pkg_name = info.get("package_name") or ""
        pkg = es_contract._read_package(orig_root)
        every: set[str] = set(info.get("every") or ())
        inventory: set[str] = set(info.get("inventory") or ())
        identity_reexport_map: dict[tuple[str, str], tuple[str, str]] = info.get("identity_reexport_map") or {}
        reexport_map: dict[tuple[str, str], tuple[str, str]] = info.get("reexport_map") or {}
        files_helper = es_contract._Files(orig_root, every, inventory)

        repo_imports = extract_node_repo_imports(
            test_code, original_root=orig_root, every=every, inventory=inventory
        )
        violations: list[dict[str, Any]] = []
        # Collect span-exact salvage edits `(start, end, replacement_stmt, expected_identities_by_local)`
        span_edits: list[tuple[int, int, str, str, list[tuple[str, str, tuple[str, str]]]]] = []

        for imp in repo_imports:
            if imp["kind"] in ("computed_dynamic", "unparseable_module"):
                violations.append({"reason": imp["kind"], "line": imp.get("line")})
                continue

            spec = str(imp.get("specifier") or "")
            resolved = imp.get("resolved")
            form = str(imp.get("form") or "static")
            load_mode = "require" if form == "require" else "import"
            mode_allowed = allowed_require if load_mode == "require" else allowed_import

            # 1. Package self-name subpath (`pkg` or `pkg/sub`) evaluated strictly under `load_mode` & `runner_cond`!
            if pkg_name and (spec == pkg_name or spec.startswith(pkg_name + "/")) and isinstance(exports_table, dict):
                subpath = "." + spec[len(pkg_name) :]
                state, target = resolve_exports_subpath_for_mode(
                    subpath, exports_table, mode=load_mode, runner_conditions=runner_cond
                )
                if state != "resolved" or not target:
                    violations.append({
                        "reason": "uncontracted_internal_import",
                        "detail": f"subpath_{state}_for_{load_mode}",
                        "specifier": spec,
                        "line": imp.get("line"),
                    })
                    continue
                mapped_src = _source_of_target(target, subpath=subpath, package=pkg, inventory=inventory)
                if mapped_src is None or mapped_src not in mode_allowed:
                    violations.append({
                        "reason": "uncontracted_internal_import",
                        "detail": "subpath_target_unmapped_or_disallowed",
                        "specifier": spec,
                        "line": imp.get("line"),
                    })
                    continue
                resolved = mapped_src

            if resolved is None:
                violations.append({
                    "reason": "uncontracted_internal_import",
                    "detail": "unresolved_project_import",
                    "specifier": spec,
                    "line": imp.get("line"),
                })
                continue

            if _is_pure_type_module(files_helper, resolved):
                violations.append({
                    "reason": "uncontracted_internal_import",
                    "detail": "type_only_module_import",
                    "specifier": spec,
                    "resolved": resolved,
                    "line": imp.get("line"),
                })
                continue

            if resolved in mode_allowed:
                continue

            # 2. Internal module import: attempt binding-identity-verified salvage ONLY for static value named imports
            names = imp.get("names") or []
            start_off = imp.get("start")
            end_off = imp.get("end")
            if (
                form == "static"
                and not imp.get("type_only")
                and names
                and isinstance(start_off, int)
                and isinstance(end_off, int)
                and 0 <= start_off < end_off <= len(test_code)
                and all(
                    isinstance(n.get("name"), str)
                    and n["name"] not in ("*", "default", "=")
                    and not n.get("type_only")
                    for n in names
                )
            ):
                orig_stmt = test_code[start_off:end_off]
                # Ensure statement is purely a named import `import { ... } from '...'` (no default `import d, { ... }`)
                if re.match(r"^\s*import\s*\{", orig_stmt):
                    mapped_eps: set[str] = set()
                    spec_bindings: list[str] = []
                    expected_identities: list[tuple[str, str, tuple[str, str]]] = []
                    seen_locals: set[str] = set()
                    all_mapped = True

                    for n_obj in names:
                        orig_exp = str(n_obj["name"])
                        local_as = str(n_obj.get("as") or orig_exp)
                        if local_as in seen_locals:
                            all_mapped = False
                            break
                        seen_locals.add(local_as)
                        orig_ident = _resolve_binding_identity(files_helper, resolved, orig_exp)
                        if orig_ident is None or orig_ident[3]:
                            all_mapped = False
                            break
                        def_pair = (orig_ident[0], orig_ident[1])
                        hit = identity_reexport_map.get(def_pair) if identity_reexport_map else reexport_map.get((resolved, orig_exp))
                        if hit is None or hit[0] not in allowed_import:
                            all_mapped = False
                            break
                        ep_file, pub_exp = hit
                        # Double-check that `(ep_file, pub_exp)` resolves back to the EXACT same `def_pair`!
                        pub_ident = _resolve_binding_identity(files_helper, ep_file, pub_exp)
                        if pub_ident is None or pub_ident[3] or (pub_ident[0], pub_ident[1]) != def_pair:
                            all_mapped = False
                            break
                        mapped_eps.add(ep_file)
                        spec_bindings.append(pub_exp if pub_exp == local_as else f"{pub_exp} as {local_as}")
                        expected_identities.append((pub_exp, local_as, def_pair))

                    if all_mapped and len(mapped_eps) == 1:
                        target_ep = next(iter(mapped_eps))
                        prefix = "./" if spec.startswith("./") else "../"
                        quote = "'" if "'" in orig_stmt else '"'
                        semi = ";" if orig_stmt.rstrip().endswith(";") else ""
                        new_stmt = f"import {{ {', '.join(spec_bindings)} }} from {quote}{prefix}{target_ep}{quote}{semi}"
                        span_edits.append((start_off, end_off, new_stmt, target_ep, expected_identities))
                        continue

            violations.append({
                "reason": "uncontracted_internal_import",
                "detail": "direct_internal_module_import",
                "specifier": spec,
                "resolved": resolved,
                "line": imp.get("line"),
            })

        if violations:
            return {
                "ok": False,
                "test_code": test_code,
                "salvaged": False,
                "veto_reasons": ["uncontracted_internal_import"],
                "details": violations,
            }

        if not span_edits:
            return {"ok": True, "test_code": test_code, "salvaged": False, "veto_reasons": [], "details": []}

        # Apply span edits in reverse offset order, then re-parse & verify every binding identity!
        cur_code = test_code
        for s_off, e_off, repl_stmt, _, _ in sorted(span_edits, key=lambda item: item[0], reverse=True):
            cur_code = cur_code[:s_off] + repl_stmt + cur_code[e_off:]

        post_staged = stage_node_probe_code(cur_code)
        post_rec = es_modules.read(post_staged, _PROBE_VIRTUAL_PATH)
        if not post_rec.get("complete") or post_rec.get("undecided"):
            return {
                "ok": False,
                "test_code": test_code,
                "salvaged": False,
                "veto_reasons": ["uncontracted_internal_import"],
                "details": [{"reason": "salvage_reparse_incomplete"}],
            }

        # Verify every post-rewrite project import resolves to `allowed` and preserves exact binding identities
        post_imports = extract_node_repo_imports(cur_code, original_root=orig_root, every=every, inventory=inventory)
        for p_imp in post_imports:
            if p_imp["kind"] != "project":
                return {
                    "ok": False,
                    "test_code": test_code,
                    "salvaged": False,
                    "veto_reasons": ["uncontracted_internal_import"],
                    "details": [{"reason": "salvage_post_check_failed"}],
                }
            p_mode = "require" if p_imp.get("form") == "require" else "import"
            p_allowed = allowed_require if p_mode == "require" else allowed_import
            if p_imp.get("resolved") not in p_allowed:
                return {
                    "ok": False,
                    "test_code": test_code,
                    "salvaged": False,
                    "veto_reasons": ["uncontracted_internal_import"],
                    "details": [{"reason": "salvage_target_not_allowed", "resolved": p_imp.get("resolved")}],
                }

        post_local_bindings: dict[str, tuple[str, str]] = {}
        for p_imp in post_imports:
            p_res = p_imp.get("resolved")
            for n_obj in p_imp.get("names") or ():
                if isinstance(p_res, str) and isinstance(n_obj.get("name"), str):
                    loc_n = str(n_obj.get("as") or n_obj["name"])
                    if loc_n in post_local_bindings:
                        return {
                            "ok": False,
                            "test_code": test_code,
                            "salvaged": False,
                            "veto_reasons": ["uncontracted_internal_import"],
                            "details": [{"reason": "salvage_duplicate_local_binding", "binding": loc_n}],
                        }
                    p_id = _resolve_binding_identity(files_helper, p_res, n_obj["name"])
                    if p_id is not None and not p_id[3]:
                        post_local_bindings[loc_n] = (p_id[0], p_id[1])

        for _, _, _, _, exp_list in span_edits:
            for _, loc_as, exp_def_pair in exp_list:
                if post_local_bindings.get(loc_as) != exp_def_pair:
                    return {
                        "ok": False,
                        "test_code": test_code,
                        "salvaged": False,
                        "veto_reasons": ["uncontracted_internal_import"],
                        "details": [{"reason": "salvage_binding_identity_mismatch", "binding": loc_as}],
                    }

        return {"ok": True, "test_code": cur_code, "salvaged": True, "veto_reasons": [], "details": []}

    if language == "python":
        py_info = entrypoint_info or resolve_public_entrypoints(orig_root, plan, "python")
        eff_strict = bool(gc_strict or py_info.get("strict_boundary"))
        c_syms = contract_symbols if contract_symbols is not None else set(py_info.get("contract_symbols") or ())
        c_mods = contract_modules if contract_modules is not None else set(py_info.get("contract_modules") or ())
        p_roots = project_roots if project_roots is not None else set(py_info.get("project_roots") or ())
        leaf_mods = set(py_info.get("leaf_contract_modules") or ())
        if not leaf_mods and c_syms:
            leaf_mods = {s.rsplit(".", 1)[0] for s in c_syms if "." in s and ":" not in s}
        if eff_strict and c_mods and p_roots:
            try:
                tree = ast.parse(test_code)
            except SyntaxError:
                return {
                    "ok": False,
                    "test_code": test_code,
                    "salvaged": False,
                    "veto_reasons": ["unparseable_probe_syntax"],
                    "details": [{"reason": "python_syntax_error"}],
                }

            inv_raw = (plan or {}).get("inventory")
            py_inv = set(inv_raw.keys() if isinstance(inv_raw, dict) else (inv_raw or ()))

            def _is_repo_submodule(dotted: str) -> bool:
                rel_base = dotted.replace(".", "/")
                if f"{rel_base}.py" in py_inv or f"{rel_base}/__init__.py" in py_inv:
                    return True
                return (orig_root / f"{rel_base}.py").is_file() or (orig_root / rel_base / "__init__.py").is_file()

            def _py_mod_allowed(mod: str, imported_name: str | None = None) -> bool:
                top = mod.split(".", 1)[0]
                if top not in p_roots:
                    return True
                if imported_name is None:
                    return mod in c_mods or mod in c_syms
                cand_full = f"{mod}.{imported_name}"
                if cand_full in c_syms or cand_full in c_mods:
                    return True
                # Block `from pkg import misc` when `pkg.misc` is an uncontracted submodule or `mod` is only an ancestor namespace!
                if _is_repo_submodule(cand_full):
                    return False
                if leaf_mods and mod not in leaf_mods:
                    return False
                if any(s.startswith(mod + ".") for s in c_syms):
                    return False
                return mod in c_mods

            violations = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name and not _py_mod_allowed(alias.name):
                            violations.append({"reason": "uncontracted_internal_import", "module": alias.name, "line": node.lineno})
                elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                    for alias in node.names:
                        if alias.name == "*":
                            if not (node.module in leaf_mods or (not leaf_mods and node.module in c_mods)):
                                violations.append({"reason": "uncontracted_internal_import", "module": node.module, "line": node.lineno})
                        elif not _py_mod_allowed(node.module, alias.name):
                            violations.append({
                                "reason": "uncontracted_internal_import",
                                "module": f"{node.module}.{alias.name}",
                                "line": node.lineno,
                            })
                elif isinstance(node, ast.Call):
                    fn_name = getattr(node.func, "attr", getattr(node.func, "id", None))
                    if fn_name in ("import_module", "__import__") and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                        m_arg = node.args[0].value
                        if not m_arg.startswith(".") and not _py_mod_allowed(m_arg):
                            violations.append({"reason": "uncontracted_internal_import", "module": m_arg, "line": node.lineno})

            if violations:
                return {
                    "ok": False,
                    "test_code": test_code,
                    "salvaged": False,
                    "veto_reasons": ["uncontracted_internal_import"],
                    "details": violations,
                }

    if language == "cpp":
        from .test_coupling import _mask_c_comments_and_strings

        cpp_info = entrypoint_info or resolve_public_entrypoints(orig_root, plan, "cpp")
        cpp_strict = bool(cpp_info.get("strict_boundary"))
        cpp_allowed = set(cpp_info.get("allowed_entrypoints") or ())
        cpp_inv = set(cpp_info.get("inventory") or ())
        cpp_headers = {
            f for f in cpp_inv
            if PurePosixPath(f).suffix.lower() in (".h", ".hpp", ".hh", ".hxx")
        }
        cpp_private_headers = cpp_headers - cpp_allowed
        quote_orders, angle_orders = extract_cpp_include_search_orders(orig_root, plan)
        masked_cpp = _mask_c_comments_and_strings(test_code)
        violations = []
        for m in re.finditer(r'^\s*#\s*include\s*([<"])([^>"]+)[>"]', masked_cpp, re.M):
            delim = m.group(1)
            inc = m.group(2).strip()
            if PurePosixPath(inc).suffix.lower() in (".c", ".cc", ".cpp", ".cxx"):
                violations.append({"reason": "uncontracted_internal_import", "include": inc})
                continue
            if cpp_strict and cpp_headers:
                # Direct probe-relative `../...` path (probe lives in `.nanolize_diff_probe/diff_probe.cpp`)
                if delim == '"' and inc.startswith("../") and not inc.startswith("../../"):
                    direct_rel = posixpath.normpath(inc[3:])
                    if direct_rel in cpp_private_headers:
                        violations.append({
                            "reason": "uncontracted_internal_import",
                            "detail": "direct_private_header_include",
                            "include": inc,
                            "resolved": direct_rel,
                        })
                        continue
                    if direct_rel in cpp_allowed:
                        continue

                norm_inc = posixpath.normpath(inc.lstrip("./"))
                while norm_inc.startswith("../"):
                    norm_inc = norm_inc[3:]

                pub_hits = {
                    h for h in cpp_allowed
                    if h == norm_inc or h.endswith("/" + norm_inc)
                }
                priv_hits = {
                    h for h in cpp_private_headers
                    if h == norm_inc or h.endswith("/" + norm_inc)
                }

                active_orders = quote_orders if delim == '"' else angle_orders
                if active_orders:
                    order_bad = False
                    matched_any_order = False
                    for dir_order in active_orders:
                        first_hit: str | None = None
                        for inc_dir in dir_order:
                            cand_h = posixpath.normpath(inc if inc_dir in ("", ".") else posixpath.join(inc_dir, inc))
                            if cand_h in cpp_headers:
                                first_hit = cand_h
                                break
                        if first_hit is not None:
                            matched_any_order = True
                            if first_hit in cpp_private_headers:
                                violations.append({
                                    "reason": "uncontracted_internal_import",
                                    "detail": "resolved_to_private_header_by_include_order",
                                    "include": inc,
                                    "resolved": first_hit,
                                })
                                order_bad = True
                                break
                        elif priv_hits:
                            violations.append({
                                "reason": "uncontracted_internal_import",
                                "detail": "unmatched_include_order_with_private_collision",
                                "include": inc,
                            })
                            order_bad = True
                            break
                    if order_bad or matched_any_order:
                        continue

                # No explicit `-I` search order resolved `inc`: fail closed on private or ambiguous public/private collision!
                if priv_hits:
                    violations.append({
                        "reason": "uncontracted_internal_import",
                        "detail": "ambiguous_public_private_header" if pub_hits else "private_header_include",
                        "include": inc,
                    })
        if violations:
            return {
                "ok": False,
                "test_code": test_code,
                "salvaged": False,
                "veto_reasons": ["uncontracted_internal_import"],
                "details": violations,
            }

    if language == "swift":
        from . import differential_adapters

        sw_ep = entrypoint_info or resolve_public_entrypoints(orig_root, plan, "swift")
        no_comments_sw = differential_adapters._mask_swift_source(test_code, mask_literals=False)
        masked_sw = differential_adapters._mask_swift_source(test_code, mask_literals=True)
        violations = []
        if re.search(r"@testable\s+import\b", no_comments_sw):
            violations.append({"reason": "uncontracted_internal_import", "detail": "testable_import_forbidden"})
        disallowed_sw = set(sw_ep.get("disallowed_modules") or ())
        if disallowed_sw:
            for m_imp in re.finditer(
                r"^\s*import\s+(?:(?:struct|class|enum|protocol|func|var|let|typealias)\s+)?([A-Za-z_][A-Za-z0-9_]*)\b",
                masked_sw,
                re.M,
            ):
                if m_imp.group(1) in disallowed_sw:
                    violations.append({
                        "reason": "uncontracted_internal_import",
                        "detail": "non_library_target_import",
                        "module": m_imp.group(1),
                    })
        if violations:
            return {
                "ok": False,
                "test_code": test_code,
                "salvaged": False,
                "veto_reasons": ["uncontracted_internal_import"],
                "details": violations,
            }

    return {"ok": True, "test_code": test_code, "salvaged": False, "veto_reasons": [], "details": []}


_CPP_COMPILER_NAMES_RE = re.compile(
    r"^(?:cc|c\+\+|gcc|g\+\+|clang|clang\+\+|c89|c99|c11|(?:[A-Za-z0-9_.-]+-)(?:gcc|g\+\+|clang|clang\+\+))(?:\.exe|-\d+(?:\.\d+)*)?$",
    re.I,
)


def extract_cpp_include_flag_specs(
    orig_root: Path,
    plan: dict[str, Any] | None,
) -> list[dict[str, list[str]]]:
    """Extract ordered repo-relative ``{"iquote": [...], "I": [...], "isystem": [...]}`` specs per C/C++ check."""
    checks = (((plan or {}).get("manifest") or {}).get("checks")) if isinstance(plan, dict) else None
    if not isinstance(checks, list) or not checks:
        return []
    kept = set(((plan or {}).get("selection") or {}).get("kept") or ())
    root_resolved = orig_root.resolve()
    specs: list[dict[str, list[str]]] = []

    def _to_repo_rel_dir(raw_dir: str, chk_cwd: str) -> str | None:
        d = raw_dir.strip()
        if not d:
            return None
        p = Path(d)
        if p.is_absolute():
            try:
                rel = p.resolve().relative_to(root_resolved).as_posix()
                return rel or "."
            except ValueError:
                return None
        joined = posixpath.normpath(posixpath.join(chk_cwd, d) if chk_cwd not in ("", ".") else d)
        if joined.startswith("../"):
            return None
        return joined

    for chk in checks:
        if not isinstance(chk, dict) or chk.get("count") is True:
            continue
        declared = set(chk.get("capabilities") or ())
        if kept and declared and not (declared & kept):
            continue
        argv = [str(a) for a in (chk.get("argv") or ()) if isinstance(a, (str, int, float))]
        chk_env = chk.get("env") if isinstance(chk.get("env"), dict) else {}
        chk_cwd = str(chk.get("cwd") or ".")

        is_compiler = False
        if argv:
            b0 = Path(argv[0]).name
            if _CPP_COMPILER_NAMES_RE.match(b0):
                is_compiler = True
            elif b0.lower() == "env":
                for tok in argv[1:]:
                    if "=" not in tok:
                        is_compiler = bool(_CPP_COMPILER_NAMES_RE.match(Path(tok).name))
                        break

        env_flag_tokens: list[str] = []
        for ek in ("CPPFLAGS", "CXXFLAGS", "CFLAGS"):
            ev = str(chk_env.get(ek) or "").strip()
            if ev:
                try:
                    env_flag_tokens.extend(shlex.split(ev))
                except ValueError:
                    env_flag_tokens.extend(ev.split())

        if not is_compiler and not env_flag_tokens:
            continue

        scan_tokens = [*(argv[1:] if is_compiler else ()), *env_flag_tokens]
        iquote_dirs: list[str] = []
        i_dirs: list[str] = []
        isystem_dirs: list[str] = []
        idx = 0
        while idx < len(scan_tokens):
            tok = scan_tokens[idx]
            if tok in ("-I", "-iquote", "-isystem") and idx + 1 < len(scan_tokens):
                rdir = _to_repo_rel_dir(scan_tokens[idx + 1], chk_cwd)
                if rdir is not None:
                    target_list = iquote_dirs if tok == "-iquote" else (isystem_dirs if tok == "-isystem" else i_dirs)
                    if rdir not in target_list:
                        target_list.append(rdir)
                idx += 2
                continue
            for pfx, target_list in (("-iquote", iquote_dirs), ("-isystem", isystem_dirs), ("-I", i_dirs)):
                if tok.startswith(pfx) and len(tok) > len(pfx):
                    rdir = _to_repo_rel_dir(tok[len(pfx) :], chk_cwd)
                    if rdir is not None and rdir not in target_list:
                        target_list.append(rdir)
                    break
            idx += 1

        if iquote_dirs or i_dirs or isystem_dirs:
            spec = {"iquote": iquote_dirs, "I": i_dirs, "isystem": isystem_dirs}
            if spec not in specs:
                specs.append(spec)

    return specs


def extract_cpp_include_search_orders(
    orig_root: Path,
    plan: dict[str, Any] | None,
) -> tuple[list[list[str]], list[list[str]]]:
    """Extract ordered repo-relative C/C++ preprocessor include search lists ``(quote_orders, angle_orders)`` from ``plan``."""
    quote_orders: list[list[str]] = []
    angle_orders: list[list[str]] = []
    for spec in extract_cpp_include_flag_specs(orig_root, plan):
        q_ord = list(dict.fromkeys([*spec["iquote"], *spec["I"], *spec["isystem"]]))
        a_ord = list(dict.fromkeys([*spec["I"], *spec["isystem"]]))
        if q_ord not in quote_orders:
            quote_orders.append(q_ord)
        if a_ord not in angle_orders:
            angle_orders.append(a_ord)
    return quote_orders, angle_orders
