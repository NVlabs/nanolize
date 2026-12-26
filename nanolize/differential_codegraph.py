# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Dual-repository ``codegraph`` cross-file symbol alignment and k-hop private call-cone slicer.

Activated only when ``check_validation.differential_testing.codegraph_alignment.enabled`` is true
(or standalone same-file fallback when ``symbolic_solver.enabled`` runs with ``codegraph_alignment`` off).
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

from . import codegraph_tool

SAFE_PACKAGE_MANIFESTS = (
    "package.json",
    "tsconfig.json",
    "go.mod",
    "Cargo.toml",
    "pyproject.toml",
)


@dataclass
class GraphSymbol:
    node_id: str
    name: str
    qualified_name: str
    kind: str
    language: str
    file_path: str
    start_line: int
    end_line: int
    signature: str
    visibility: str | None
    is_exported: bool
    is_public: bool
    parent_class: str | None = None
    source_code: str = ""


@dataclass
class AlignedCallCone:
    contract_key: str
    language: str
    capability: str
    orig_entry: GraphSymbol
    cand_entry: GraphSymbol
    orig_helpers: list[GraphSymbol] = field(default_factory=list)
    cand_helpers: list[GraphSymbol] = field(default_factory=list)
    orig_ctor: GraphSymbol | None = None
    cand_ctor: GraphSymbol | None = None
    cone_changed: bool = False
    entry_unchanged_but_helper_drifted: bool = False
    orig_cone_sha256: str = ""
    cand_cone_sha256: str = ""
    resolution_notes: list[str] = field(default_factory=list)


def _is_nonsymlink_under(root: Path, rel_posix: str) -> Path | None:
    """Resolve ``rel_posix`` under ``root`` rejecting any symlink component or directory escape."""
    if not isinstance(rel_posix, str) or not rel_posix or rel_posix.startswith("/") or "\x00" in rel_posix:
        return None
    parts = PurePosixPath(rel_posix).parts
    if not parts or any(p in ("", ".", "..", ".git") for p in parts):
        return None
    try:
        if root.is_symlink() or not root.is_dir():
            return None
        root_real = root.resolve(strict=True)
    except OSError:
        return None
    cur = root
    for part in parts:
        cur = cur / part
        if cur.is_symlink():
            return None
    if not cur.is_file():
        return None
    try:
        cur.resolve(strict=True).relative_to(root_real)
    except (OSError, ValueError):
        return None
    return cur


def _is_source_module_file(tree_root: Path, rel: str) -> bool:
    from .repository import MODULE_SUFFIXES, module_file

    low = rel.lower()
    if low.endswith((
        ".d.ts", ".d.mts", ".d.cts",
        ".tftest.hcl", ".tftest.json", ".tofutest.hcl", ".tofutest.json",
        ".tfmock.hcl", ".tfmock.json", ".tofumock.hcl", ".tofumock.json",
    )):
        return False
    if PurePosixPath(rel).suffix.lower() == ".json" and not low.endswith((".tf.json", ".tofu.json")):
        return False
    if PurePosixPath(rel).suffix.lower() in MODULE_SUFFIXES:
        return bool(module_file(tree_root, rel))
    return True


def retained_files_from_plan(tree_root: Path, plan: dict | None) -> tuple[list[str], dict[str, str]]:
    """Return sorted exact retained relative paths and ``file -> capability`` mapping."""
    from . import differential_adapters, differential_testing

    exact_set = differential_testing._plan_exact_retained_sources(plan)
    fmap = differential_adapters._file_to_capability(plan)
    default_cap = differential_adapters._default_capability(plan)
    kept: dict[str, str] = {}
    if exact_set:
        for rel in sorted(exact_set):
            if _is_nonsymlink_under(tree_root, rel) is not None and _is_source_module_file(tree_root, rel):
                kept[rel] = fmap.get(rel, default_cap)
    else:
        for rel, cap in sorted(fmap.items()):
            if _is_nonsymlink_under(tree_root, rel) is not None and _is_source_module_file(tree_root, rel):
                kept[rel] = cap
        if not kept and isinstance(plan, dict):
            for rel in plan.get("files") or ():
                if (
                    isinstance(rel, str)
                    and _is_nonsymlink_under(tree_root, rel) is not None
                    and _is_source_module_file(tree_root, rel)
                ):
                    kept[rel] = default_cap
    return sorted(kept), kept


def candidate_files_for_codegraph(cand_root: Path, plan: dict | None) -> tuple[list[str], dict[str, str]]:
    """Return candidate production source files for ``codegraph`` indexing.

    Includes exact retained files present in ``cand_root`` plus newly consolidated/split production
    source files Author placed inside kept source directories of ``cand_root`` (e.g. ``pkg/merged.py``
    or ``src/compose/build.ts``), while strictly excluding symlinks, removed-capability files, tests,
    and excluded directories.
    """
    from . import differential_adapters, differential_testing

    kept_list, kept_map = retained_files_from_plan(cand_root, plan)
    orig_exact = differential_testing._plan_exact_retained_sources(plan)
    if not orig_exact:
        return kept_list, kept_map

    fmap = differential_adapters._file_to_capability(plan)
    default_cap = differential_adapters._default_capability(plan)
    sel_retained = {
        nf
        for nf in (
            differential_testing._normalize_plan_rel(f)
            for f in ((((plan or {}).get("selection") or {}).get("retained_files")) or ())
        )
        if nf
    }
    removed_set = {
        nf
        for nf in (differential_testing._normalize_plan_rel(f) for f in differential_adapters._plan_removed_files(plan))
        if nf
    } - sel_retained

    dir_to_cap: dict[str, str] = {}
    allowed_exts: set[str] = set()
    for orel in sorted(orig_exact):
        ext = PurePosixPath(orel).suffix.lower()
        if ext in differential_testing._ALL_CANDIDATE_SOURCE_EXTS and (
            _is_nonsymlink_under(cand_root, orel) is None or _is_source_module_file(cand_root, orel)
        ):
            allowed_exts.add(ext)
            if ext in (".ts", ".tsx", ".js", ".mjs", ".cjs", ".mts", ".cts"):
                allowed_exts.update({".ts", ".tsx", ".js", ".mjs", ".cjs", ".mts", ".cts"})
            elif ext in (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".hh", ".hxx"):
                allowed_exts.update({".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".hh", ".hxx"})
            elif ext in (".tf", ".tofu") or orel.lower().endswith((".tf.json", ".tofu.json")):
                allowed_exts.update({".tf", ".tofu", ".json"})
            parent_d = PurePosixPath(orel).parent.as_posix()
            dir_to_cap.setdefault(parent_d, fmap.get(orel, default_cap))

    if not dir_to_cap or not allowed_exts:
        return kept_list, kept_map

    merged: dict[str, str] = dict(kept_map)
    for d_rel, d_cap in sorted(dir_to_cap.items()):
        base_d = cand_root if d_rel == "." else (cand_root / d_rel)
        try:
            if base_d.is_symlink() or not base_d.is_dir():
                continue
        except OSError:
            continue
        iterator = base_d.iterdir() if d_rel == "." else base_d.rglob("*")
        for entry in iterator:
            if len(merged) >= 1024:
                break
            try:
                if entry.is_symlink() or not entry.is_file():
                    continue
                rel_p = entry.relative_to(cand_root).as_posix()
            except (OSError, ValueError):
                continue
            if rel_p in merged or rel_p in removed_set:
                continue
            if PurePosixPath(rel_p).suffix.lower() not in allowed_exts:
                continue
            if not differential_testing._is_allowed_candidate_relpath(rel_p):
                continue
            if _is_nonsymlink_under(cand_root, rel_p) is not None and _is_source_module_file(cand_root, rel_p):
                par_p = PurePosixPath(rel_p).parent.as_posix()
                merged[rel_p] = dir_to_cap.get(par_p, d_cap)
    return sorted(merged), merged


def _compute_retained_snapshot_sha(tree_root: Path, rels: list[str]) -> str:
    h = hashlib.sha256()
    for rel in sorted(rels):
        fp = _is_nonsymlink_under(tree_root, rel)
        if fp is None:
            continue
        data = fp.read_bytes()
        h.update(rel.encode("utf-8") + b"\x00" + hashlib.sha256(data).digest() + b"\n")
    return h.hexdigest()


def _build_retained_snapshot_index(
    tree_root: Path,
    retained_files: list[str],
    cache_root: Path,
    *,
    side_label: str,
    timeout_seconds: int | float = 120,
) -> dict[str, Any]:
    """Build or reuse a clean retained-only Git snapshot ``codegraph.db`` cached by content digest."""
    rels_to_copy = list(retained_files)
    for meta_rel in SAFE_PACKAGE_MANIFESTS:
        if meta_rel not in rels_to_copy and _is_nonsymlink_under(tree_root, meta_rel) is not None:
            rels_to_copy.append(meta_rel)
    valid_rels = [r for r in sorted(set(rels_to_copy)) if _is_nonsymlink_under(tree_root, r) is not None]
    if not valid_rels:
        return {"status": "unavailable", "reason": "no_retained_files", "copied_files": []}

    snap_sha = _compute_retained_snapshot_sha(tree_root, valid_rels)
    slot_dir = cache_root / f"{side_label}_{snap_sha[:24]}"
    cached_meta = slot_dir / "cached_receipt.json"
    if cached_meta.is_file():
        try:
            rec = json.loads(cached_meta.read_text(encoding="utf-8"))
            db_p = rec.get("db_path")
            if rec.get("status") == "ready" and isinstance(db_p, str) and Path(db_p).is_file():
                return {**rec, "cached": True}
        except (OSError, ValueError):
            pass

    try:
        with tempfile.TemporaryDirectory(prefix="nanolize-cg-snap-") as td:
            snap_repo = Path(td) / "repo"
            snap_repo.mkdir(mode=0o700)
            copied: list[str] = []
            for rel in valid_rels:
                src = _is_nonsymlink_under(tree_root, rel)
                if src is None:
                    continue
                dst = snap_repo / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
                copied.append(rel)
            if not copied:
                return {"status": "unavailable", "reason": "no_retained_files", "copied_files": []}
            from . import repository
            for git_args in (
                ("init", "-q"),
                ("-c", "user.name=verifier", "-c", "user.email=verifier@local", "add", "--", *copied),
                ("-c", "user.name=verifier", "-c", "user.email=verifier@local", "-c", "commit.gpgsign=false", "commit", "-qm", "retained-snapshot"),
            ):
                git_res = repository.run_git(snap_repo, *git_args, contained=True, fetches=False)
                if git_res.returncode != 0:
                    raise subprocess.CalledProcessError(git_res.returncode, git_args, git_res.stdout, git_res.stderr)
            slot_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            res = codegraph_tool.build_code_index(
                snap_repo,
                slot_dir,
                allow_execution=True,
                timeout=max(5, int(timeout_seconds)),
            )
            out = {**res, "copied_files": copied, "snapshot_sha256": snap_sha, "cached": False}
            if out.get("status") == "ready":
                try:
                    cached_meta.write_text(json.dumps(out), encoding="utf-8")
                except OSError:
                    pass
            return out
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        return {"status": "unavailable", "reason": f"snapshot_index_failed:{type(exc).__name__}", "copied_files": []}


def _classify_is_public(
    kind: str,
    name: str,
    qualified_name: str,
    language: str,
    visibility: str | None,
    is_exported: int | bool,
) -> bool:
    """Language-aware public visibility rule normalizing ``codegraph`` differences."""
    lang = (language or "").lower()
    if kind not in ("function", "method", "class", "struct"):
        return False
    if lang in ("typescript", "javascript", "tsx", "jsx", "node"):
        return bool(is_exported) or visibility == "public"
    if lang == "go":
        return bool(is_exported) or (bool(name) and name[0].isupper())
    if lang == "rust":
        return visibility == "public" or bool(is_exported)
    if lang == "python":
        if "::" in qualified_name or "." in qualified_name:
            tail_parts = re.split(r"[.:]+", qualified_name)
            for part in tail_parts[-2:]:
                if part.startswith("_") and not (part.startswith("__") and part.endswith("__")):
                    return False
        if name.startswith("_") and not (name.startswith("__") and name.endswith("__")):
            return False
        return True
    if lang in ("c", "cpp", "c++", "cxx"):
        if visibility in ("private", "protected"):
            return False
        return not name.startswith("_")
    if lang == "swift":
        return visibility in ("public", "open") or bool(is_exported)
    if lang == "terraform":
        return True
    return bool(is_exported)


def _slice_lines(tree_root: Path, rel_path: str, start_line: int, end_line: int) -> str:
    fp = _is_nonsymlink_under(tree_root, rel_path)
    if fp is None:
        return ""
    try:
        lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    if not lines:
        return ""
    s = max(1, min(len(lines), int(start_line or 1)))
    e = max(s, min(len(lines), int(end_line or s)))
    return "\n".join(lines[s - 1 : e])


def _extract_cpp_functions_pure(tree_root: Path, rel_path: str, lang_hint: str = "cpp") -> list[GraphSymbol]:
    """Pure-Python overload-preserving C/C++ function & constructor extractor (zero host native extensions)."""
    from . import differential_adapters

    fp = _is_nonsymlink_under(tree_root, rel_path)
    if fp is None:
        return []
    try:
        raw_text = fp.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    clean = differential_adapters._strip_c_style_comments(
        raw_text, allow_backtick_strings=False, lang="cpp", mask_literals=True, preserve_offsets=True
    )
    lines_raw = raw_text.splitlines()
    line_starts = [0]
    for ln in raw_text.splitlines(keepends=True):
        line_starts.append(line_starts[-1] + len(ln))

    def _offset_to_line(off: int) -> int:
        lo, hi = 0, len(line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if line_starts[mid] <= off:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    def _matching_brace(src: str, open_idx: int) -> int:
        depth = 0
        for idx in range(open_idx, len(src)):
            ch = src[idx]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return idx
        return -1

    def _normalize_param_sig(params_txt: str) -> str:
        items = [p.strip() for p in params_txt.split(",") if p.strip()]
        if not items or items == ["void"]:
            return "()"
        norm_types: list[str] = []
        for it in items:
            no_def = it.split("=", 1)[0].strip()
            toks = no_def.split()
            if len(toks) >= 2 and re.match(r"^[&\*]*[A-Za-z_][A-Za-z0-9_]*$", toks[-1]):
                ptr_prefix = ""
                while toks[-1].startswith(("*", "&")):
                    ptr_prefix += toks[-1][0]
                    toks[-1] = toks[-1][1:]
                tp = " ".join(toks[:-1]) + (f" {ptr_prefix}" if ptr_prefix else "")
            else:
                tp = " ".join(toks)
            norm_types.append(" ".join(tp.split()))
        return "(" + ", ".join(norm_types) + ")"

    out: list[GraphSymbol] = []
    fn_pat = re.compile(
        r"(?P<head>(?:[A-Za-z_~][A-Za-z0-9_:<>~,\s\*&]*?\s+)?(?P<name>[A-Za-z_][A-Za-z0-9_:]*)\s*\((?P<params>[^;{}()]*)\)\s*(?:const\s*)?(?:noexcept\s*)?(?::\s*[^{;]+?)?)\{",
        re.S,
    )
    skip_kw = {"if", "for", "while", "switch", "catch", "namespace", "class", "struct", "enum", "union"}

    def _scan_scope(start_off: int, end_off: int, ns_stack: list[str], cls_stack: list[str], default_vis: str) -> None:
        pos = start_off
        cur_vis = default_vis
        while pos < end_off:
            sub = clean[pos:end_off]
            vis_m = re.search(r"\b(public|private|protected)\s*:", sub)
            ns_m = re.search(r"\bnamespace\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{", sub)
            cls_m = re.search(r"\b(class|struct)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?::[^{;]*)?\{", sub)
            fn_m = fn_pat.search(sub)
            cands: list[tuple[int, str, Any]] = []
            if vis_m:
                cands.append((vis_m.start(), "vis", vis_m))
            if ns_m:
                cands.append((ns_m.start(), "ns", ns_m))
            if cls_m:
                cands.append((cls_m.start(), "cls", cls_m))
            if fn_m:
                cands.append((fn_m.start(), "fn", fn_m))
            if not cands:
                break
            cands.sort(key=lambda x: x[0])
            _, kind_tag, m = cands[0]
            if kind_tag == "vis":
                cur_vis = m.group(1)
                pos += m.end()
                continue
            if kind_tag == "ns":
                b_open = pos + m.end() - 1
                b_close = _matching_brace(clean, b_open)
                if b_close < 0:
                    break
                _scan_scope(b_open + 1, b_close, [*ns_stack, m.group(1)], cls_stack, "public")
                pos = b_close + 1
                continue
            if kind_tag == "cls":
                b_open = pos + m.end() - 1
                b_close = _matching_brace(clean, b_open)
                if b_close < 0:
                    break
                dv = "private" if m.group(1) == "class" else "public"
                _scan_scope(b_open + 1, b_close, ns_stack, [*cls_stack, m.group(2)], dv)
                pos = b_close + 1
                continue
            b_open = pos + m.end() - 1
            b_close = _matching_brace(clean, b_open)
            if b_close < 0:
                break
            raw_name = m.group("name").strip()
            short_name = raw_name.split("::")[-1]
            if short_name in skip_kw or short_name.startswith("~"):
                pos = b_close + 1
                continue
            head_txt = m.group("head")
            is_static_local = bool(re.search(r"\bstatic\b", head_txt)) and not cls_stack
            parent_cls = cls_stack[-1] if cls_stack else (raw_name.split("::")[-2] if "::" in raw_name else None)
            psig = _normalize_param_sig(m.group("params"))
            prefix_parts = [*ns_stack, *([parent_cls] if parent_cls and parent_cls not in ns_stack else [])]
            qname = "::".join([*prefix_parts, short_name]) if prefix_parts else raw_name
            is_ctor = parent_cls is not None and short_name == parent_cls
            is_pub = (not is_static_local) and (cur_vis == "public") and (not short_name.startswith("_"))
            s_ln = _offset_to_line(pos + m.start())
            e_ln = _offset_to_line(b_close)
            src_slice = "\n".join(lines_raw[max(0, s_ln - 1) : min(len(lines_raw), e_ln)])
            out.append(
                GraphSymbol(
                    node_id=f"cpp:{rel_path}:{qname}{psig}:{s_ln}",
                    name=short_name,
                    qualified_name=f"{qname}{psig}",
                    kind="constructor" if is_ctor else ("method" if parent_cls else "function"),
                    language=lang_hint,
                    file_path=rel_path,
                    start_line=s_ln,
                    end_line=e_ln,
                    signature=psig,
                    visibility="private" if is_static_local else cur_vis,
                    is_exported=is_pub,
                    is_public=is_pub,
                    parent_class=parent_cls,
                    source_code=src_slice,
                )
            )
            pos = b_close + 1

    _scan_scope(0, len(clean), [], [], "public")
    return out


class RepoGraphView:
    """Read-only structural view over one side (``Original`` or ``Candidate``)."""

    def __init__(
        self,
        tree_root: Path,
        retained_files: list[str],
        index_receipt: dict[str, Any],
    ) -> None:
        self.tree_root = tree_root
        self.retained_set = set(retained_files)
        self.receipt = index_receipt
        self.symbols: dict[str, GraphSymbol] = {}
        self.edges_out: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}
        self.file_nodes: dict[str, str] = {}
        self.skipped_large_files: set[str] = set()
        self.reexport_targets: dict[tuple[str, str], GraphSymbol] = {}
        self._load()

    def _load(self) -> None:
        db_path = self.receipt.get("db_path")
        if self.receipt.get("status") == "ready" and db_path and Path(db_path).is_file():
            conn = codegraph_tool.open_index(Path(db_path))
            try:
                conn.execute("PRAGMA query_only = ON")
                conn.execute("PRAGMA trusted_schema = OFF")
                for fpath, node_cnt, errs in conn.execute("SELECT path, node_count, errors FROM files"):
                    if fpath in self.retained_set and (int(node_cnt or 0) == 0 or "size_exceeded" in str(errs or "")):
                        self.skipped_large_files.add(fpath)

                raw_nodes = conn.execute(
                    "SELECT id, kind, name, qualified_name, file_path, language, start_line, end_line, "
                    "signature, visibility, is_exported FROM nodes"
                ).fetchall()
                for nid, kind, name, qname, fpath, lang, s_ln, e_ln, sig, vis, is_exp in raw_nodes:
                    if fpath not in self.retained_set:
                        continue
                    if kind == "file":
                        self.file_nodes[str(fpath)] = str(nid)
                        continue
                    if str(lang or "").lower() in ("c", "cpp", "c++"):
                        continue
                    parent_cls = None
                    if kind == "method" and qname:
                        parts = re.split(r"[.:]+", str(qname))
                        if len(parts) >= 2:
                            parent_cls = parts[-2]
                    is_pub = _classify_is_public(str(kind), str(name), str(qname or ""), str(lang or ""), vis, is_exp)
                    self.symbols[str(nid)] = GraphSymbol(
                        node_id=str(nid),
                        name=str(name),
                        qualified_name=str(qname or name),
                        kind=str(kind),
                        language=str(lang or ""),
                        file_path=str(fpath),
                        start_line=int(s_ln or 1),
                        end_line=int(e_ln or s_ln or 1),
                        signature=str(sig or ""),
                        visibility=str(vis) if vis is not None else None,
                        is_exported=bool(is_exp),
                        is_public=is_pub,
                        parent_class=parent_cls,
                        source_code=_slice_lines(self.tree_root, str(fpath), int(s_ln or 1), int(e_ln or s_ln or 1)),
                    )

                raw_edges = conn.execute(
                    "SELECT source, target, kind, metadata FROM edges WHERE kind != 'contains'"
                ).fetchall()
                for src, tgt, ekind, meta_raw in raw_edges:
                    try:
                        meta = json.loads(meta_raw or "{}") if meta_raw else {}
                    except ValueError:
                        meta = {}
                    self.edges_out.setdefault(str(src), []).append((str(tgt), str(ekind), meta))
            finally:
                conn.close()

        has_swift_db_syms = any(s.language.lower() == "swift" for s in self.symbols.values())
        for rel in sorted(self.retained_set):
            if rel.endswith((".c", ".cc", ".cpp", ".cxx", ".h", ".hpp")):
                cpp_syms = _extract_cpp_functions_pure(self.tree_root, rel, "cpp")
                by_name: dict[str, list[GraphSymbol]] = {}
                for s in cpp_syms:
                    self.symbols[s.node_id] = s
                    by_name.setdefault(s.name, []).append(s)
                for s in cpp_syms:
                    for callee_name, candidates in by_name.items():
                        if callee_name == s.name:
                            continue
                        if re.search(rf"\b{re.escape(callee_name)}\s*\(", s.source_code):
                            for tgt_sym in candidates:
                                self.edges_out.setdefault(s.node_id, []).append(
                                    (tgt_sym.node_id, "calls", {"resolvedBy": "cpp-scan"})
                                )
            elif rel.endswith(".swift") and not has_swift_db_syms:
                sw_syms = _extract_brace_lang_file_symbols(self.tree_root, rel, "swift")
                for s in sw_syms:
                    self.symbols[s.node_id] = s
            elif rel.lower().endswith((".tf", ".tf.json", ".tofu", ".tofu.json")):
                from . import differential_terraform
                for s in differential_terraform.extract_hcl_codegraph_symbols(self.tree_root, rel):
                    self.symbols[s.node_id] = s
        if not has_swift_db_syms:
            sw_all = [s for s in self.symbols.values() if s.language.lower() == "swift"]
            if sw_all:
                sw_by_name: dict[str, list[GraphSymbol]] = {}
                for s in sw_all:
                    sw_by_name.setdefault(s.name, []).append(s)
                for s in sw_all:
                    for callee_name, candidates in sw_by_name.items():
                        if callee_name == s.name:
                            continue
                        if re.search(rf"\b{re.escape(callee_name)}\s*\(", s.source_code):
                            for tgt_sym in candidates:
                                self.edges_out.setdefault(s.node_id, []).append(
                                    (tgt_sym.node_id, "calls", {"resolvedBy": "swift-scan"})
                                )

        self._resolve_reexports()

    def _resolve_reexports(self) -> None:
        """Resolve Python ``__init__.py``, TS barrel ``index.ts``, and Rust ``pub use`` aliases."""
        sym_by_file_and_name: dict[tuple[str, str], GraphSymbol] = {}
        for s in self.symbols.values():
            if s.kind in ("function", "class", "struct"):
                sym_by_file_and_name[(s.file_path, s.name)] = s

        for rel in sorted(self.retained_set):
            fp = _is_nonsymlink_under(self.tree_root, rel)
            if fp is None:
                continue
            try:
                txt = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            f_dir = str(PurePosixPath(rel).parent)
            if f_dir == ".":
                f_dir = ""

            if rel.endswith(".py"):
                for m in re.finditer(r"^\s*from\s+\.([A-Za-z0-9_.]*)\s+import\s+([^\n#]+)", txt, re.M):
                    mod_rel = m.group(1).replace(".", "/")
                    cand_paths = [
                        f"{f_dir}/{mod_rel}.py".lstrip("/"),
                        f"{f_dir}/{mod_rel}/__init__.py".lstrip("/"),
                    ]
                    for item in m.group(2).strip("() ").split(","):
                        tok = item.strip()
                        if not tok:
                            continue
                        orig_nm, pub_nm = ([x.strip() for x in tok.split(" as ", 1)] if " as " in tok else (tok, tok))
                        for cp in cand_paths:
                            if (cp, orig_nm) in sym_by_file_and_name:
                                self.reexport_targets[(rel, pub_nm)] = sym_by_file_and_name[(cp, orig_nm)]

            elif rel.endswith((".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs", ".jsx")):
                for m in re.finditer(r"""export\s*\{([^}]+)\}\s*from\s*['"]\.\/([^'"]+)['"]""", txt):
                    stem = re.sub(r"\.(?:ts|js|mjs|tsx)$", "", m.group(2))
                    cand_paths = [
                        f"{f_dir}/{stem}.ts".lstrip("/"),
                        f"{f_dir}/{stem}.js".lstrip("/"),
                        f"{f_dir}/{stem}.mjs".lstrip("/"),
                        f"{f_dir}/{stem}/index.ts".lstrip("/"),
                    ]
                    for item in m.group(1).split(","):
                        tok = " ".join(item.strip().split())
                        if not tok or tok.startswith("type "):
                            continue
                        orig_nm, pub_nm = ([x.strip() for x in tok.split(" as ", 1)] if " as " in tok else (tok, tok))
                        for cp in cand_paths:
                            if (cp, orig_nm) in sym_by_file_and_name:
                                self.reexport_targets[(rel, pub_nm)] = sym_by_file_and_name[(cp, orig_nm)]
                for m in re.finditer(r"""export\s*\*\s*from\s*['"]\.\/([^'"]+)['"]""", txt):
                    stem = re.sub(r"\.(?:ts|js|mjs|tsx)$", "", m.group(1))
                    cand_paths = [
                        f"{f_dir}/{stem}.ts".lstrip("/"),
                        f"{f_dir}/{stem}.js".lstrip("/"),
                        f"{f_dir}/{stem}.mjs".lstrip("/"),
                        f"{f_dir}/{stem}/index.ts".lstrip("/"),
                        f"{f_dir}/{stem}/index.js".lstrip("/"),
                    ]
                    for (cp, nm), target_sym in list(sym_by_file_and_name.items()):
                        if cp in cand_paths and target_sym.is_public:
                            self.reexport_targets[(rel, nm)] = target_sym

            elif rel.endswith(".rs"):
                for m in re.finditer(
                    r"pub\s+use\s+(?:crate|self|super)::([A-Za-z0-9_:]+)(?:\s+as\s+([A-Za-z0-9_]+))?\s*;",
                    txt,
                ):
                    chain = m.group(1).split("::")
                    orig_nm = chain[-1]
                    pub_nm = m.group(2) or orig_nm
                    mod_segs = "/".join(chain[:-1])
                    cand_paths = [
                        f"src/{mod_segs}.rs",
                        f"src/{mod_segs}/mod.rs",
                        f"{f_dir}/{mod_segs}.rs".lstrip("/"),
                    ]
                    for cp in cand_paths:
                        if (cp, orig_nm) in sym_by_file_and_name:
                            self.reexport_targets[(rel, pub_nm)] = sym_by_file_and_name[(cp, orig_nm)]

        # Propagate multi-hop barrel re-exports (e.g. src/index.ts -> src/public-api.ts -> src/parse/doc.ts).
        for _ in range(3):
            progressed = False
            for (rel_f, pub_nm), tgt_sym in list(self.reexport_targets.items()):
                chained = self.reexport_targets.get((tgt_sym.file_path, tgt_sym.name))
                if chained is not None and chained.node_id != tgt_sym.node_id:
                    self.reexport_targets[(rel_f, pub_nm)] = chained
                    progressed = True
            if not progressed:
                break

    def public_contracts(self) -> dict[str, GraphSymbol]:
        """Map language-normalized public contract keys to concrete definition ``GraphSymbol``s."""
        contracts: dict[str, GraphSymbol] = {}

        def _contract_key(entry_file: str, sym: GraphSymbol, exported_name: str | None = None) -> str:
            lang = sym.language.lower()
            nm = exported_name or sym.name
            if lang == "go":
                pkg_dir = str(PurePosixPath(entry_file).parent)
                pkg_key = "." if pkg_dir == "." else pkg_dir
                if sym.parent_class:
                    return f"go:{pkg_key}:{sym.parent_class}.{nm}"
                return f"go:{pkg_key}:{nm}"
            if lang in ("c", "cpp", "c++"):
                return f"cpp:{sym.qualified_name}"
            if lang == "python":
                mod = re.sub(r"\.py$", "", entry_file).replace("/", ".")
                if mod.endswith(".__init__"):
                    mod = mod[: -len(".__init__")]
                if sym.parent_class:
                    return f"py:{mod}:{sym.parent_class}.{nm}"
                return f"py:{mod}:{nm}"
            if lang in ("typescript", "javascript", "tsx", "jsx", "node"):
                mod = re.sub(r"\.(?:ts|tsx|js|mjs)$", "", entry_file)
                if mod.endswith("/index"):
                    mod = mod[: -len("/index")]
                elif mod == "index":
                    mod = "root"
                if sym.parent_class:
                    return f"ts:{mod}:{sym.parent_class}.{nm}"
                return f"ts:{mod}:{nm}"
            if lang == "rust":
                mod = re.sub(r"\.rs$", "", entry_file)
                if mod in ("src/lib", "lib"):
                    mod = "crate"
                elif mod.endswith("/mod"):
                    mod = "crate::" + mod[4:-4].replace("/", "::") if mod.startswith("src/") else mod[:-4]
                elif mod.startswith("src/"):
                    mod = "crate::" + mod[4:].replace("/", "::")
                if sym.parent_class:
                    return f"rs:{mod}:{sym.parent_class}::{nm}"
                return f"rs:{mod}:{nm}"
            if lang == "swift":
                if sym.parent_class:
                    return f"swift:{entry_file}:{sym.parent_class}.{nm}"
                return f"swift:{entry_file}:{nm}"
            if lang == "terraform":
                mod_d = PurePosixPath(entry_file).parent.as_posix()
                return f"terraform:{mod_d}:{sym.qualified_name}"
            return f"{lang}:{entry_file}:{nm}"

        for sym in self.symbols.values():
            if not sym.is_public or sym.kind not in ("function", "method"):
                continue
            if sym.name in ("__init__", "constructor"):
                continue
            if sym.language.lower() == "rust" and sym.parent_class and sym.name == "new":
                continue
            if sym.language.lower() == "go" and sym.name.startswith("New") and "&" in sym.source_code and "{" in sym.source_code:
                continue
            contracts[_contract_key(sym.file_path, sym)] = sym

        for (entry_file, pub_name), target_sym in self.reexport_targets.items():
            if target_sym.kind == "function":
                contracts[_contract_key(entry_file, target_sym, exported_name=pub_name)] = target_sym
            elif target_sym.kind in ("class", "struct"):
                for m_sym in self.symbols.values():
                    if (
                        m_sym.kind == "method"
                        and m_sym.file_path == target_sym.file_path
                        and m_sym.parent_class == target_sym.name
                        and m_sym.is_public
                        and m_sym.name not in ("__init__", "constructor")
                    ):
                        fake_cls_sym = GraphSymbol(**{**m_sym.__dict__, "parent_class": pub_name})
                        contracts[_contract_key(entry_file, fake_cls_sym, exported_name=m_sym.name)] = m_sym
        return contracts

    def find_constructor_for(self, method_sym: GraphSymbol) -> GraphSymbol | None:
        """Locate the public constructor (``__init__``, ``constructor``, ``new``, ``New<Struct>``, C++ ctor)."""
        cls = method_sym.parent_class
        if not cls:
            return None
        lang = method_sym.language.lower()
        for s in self.symbols.values():
            if s.file_path != method_sym.file_path and lang != "go":
                continue
            if lang == "python" and s.parent_class == cls and s.name == "__init__":
                return s
            if lang in ("typescript", "javascript", "tsx", "jsx", "node") and s.parent_class == cls and s.name == "constructor":
                return s
            if lang == "rust" and s.parent_class == cls and s.name == "new":
                return s
            if lang == "go" and s.kind == "function" and s.name in (f"New{cls}", "New"):
                if PurePosixPath(s.file_path).parent == PurePosixPath(method_sym.file_path).parent:
                    return s
            if lang in ("c", "cpp", "c++") and s.parent_class == cls and (s.kind == "constructor" or s.name == cls):
                return s
        return None

    def extract_private_call_cone(self, entry_sym: GraphSymbol, max_hops: int = 3) -> list[GraphSymbol]:
        """BFS over ``calls`` edges collecting up to ``max_hops`` helper functions/methods."""
        visited: set[str] = {entry_sym.node_id}
        frontier: list[str] = [entry_sym.node_id]
        cone: list[GraphSymbol] = []
        for _ in range(max_hops):
            next_frontier: list[str] = []
            for nid in frontier:
                for tgt_id, ekind, _meta in self.edges_out.get(nid, ()):
                    if ekind != "calls" or tgt_id in visited:
                        continue
                    tgt_sym = self.symbols.get(tgt_id)
                    if tgt_sym is None or tgt_sym.kind not in ("function", "method"):
                        continue
                    visited.add(tgt_id)
                    cone.append(tgt_sym)
                    next_frontier.append(tgt_id)
            if not next_frontier:
                break
            frontier = next_frontier
        return cone


def _cone_digest(entry: GraphSymbol, ctor: GraphSymbol | None, helpers: list[GraphSymbol]) -> str:
    h = hashlib.sha256()
    if ctor is not None:
        h.update(b"CTOR:\n" + ctor.source_code.strip().encode("utf-8") + b"\n")
    h.update(b"ENTRY:\n" + entry.source_code.strip().encode("utf-8") + b"\n")
    for hp in helpers:
        h.update(f"HELPER:{hp.name}:\n{hp.source_code.strip()}\n".encode("utf-8"))
    return h.hexdigest()


def align_dual_repo_call_cones(
    orig_root: Path,
    cand_root: Path,
    plan: dict | None,
    state_root: Path,
    *,
    max_hops: int = 3,
    timeout_seconds: int | float = 120,
) -> dict[str, Any]:
    """Build dual ``codegraph`` snapshots and align public contracts + k-hop helper cones."""
    orig_files, orig_cap_map = retained_files_from_plan(orig_root, plan)
    cand_files, cand_cap_map = candidate_files_for_codegraph(cand_root, plan)
    if not orig_files or not cand_files:
        return {
            "status": "unavailable",
            "reason": "no_retained_files",
            "aligned_cones": [],
            "hotspot_drifts": [],
            "missing_contracts": [],
            "skipped_large_files": [],
        }

    has_non_cpp = any(not f.endswith((".c", ".cc", ".cpp", ".cxx", ".h", ".hpp")) for f in (*orig_files, *cand_files))
    if has_non_cpp:
        orig_idx = _build_retained_snapshot_index(
            orig_root, orig_files, state_root, side_label="orig", timeout_seconds=timeout_seconds
        )
        cand_idx = _build_retained_snapshot_index(
            cand_root, cand_files, state_root, side_label="cand", timeout_seconds=timeout_seconds
        )
        if orig_idx.get("status") != "ready" or cand_idx.get("status") != "ready":
            reason = orig_idx.get("reason") if orig_idx.get("status") != "ready" else cand_idx.get("reason")
            return {
                "status": "unavailable",
                "reason": str(reason or "codegraph_not_ready"),
                "orig_index_status": orig_idx.get("status"),
                "cand_index_status": cand_idx.get("status"),
                "aligned_cones": [],
                "hotspot_drifts": [],
                "missing_contracts": [],
                "skipped_large_files": [],
            }
    else:
        orig_idx = {"status": "ready", "cached": True}
        cand_idx = {"status": "ready", "cached": True}

    orig_view = RepoGraphView(orig_root, orig_files, orig_idx)
    cand_view = RepoGraphView(cand_root, cand_files, cand_idx)
    orig_contracts = orig_view.public_contracts()
    cand_contracts = cand_view.public_contracts()

    aligned: list[AlignedCallCone] = []
    hotspot_drifts: list[dict[str, Any]] = []
    missing_in_cand: list[str] = []

    def _cpp_qname_arity(ckey: str) -> tuple[str, int] | None:
        if not ckey.startswith("cpp:") or "(" not in ckey or not ckey.endswith(")"):
            return None
        q_part, p_part = ckey[4:-1].split("(", 1)
        p_clean = p_part.strip()
        arity = 0 if p_clean in ("", "void") else (p_clean.count(",") + 1)
        return q_part.strip(), arity

    orig_cpp_arity_counts: dict[tuple[str, int], int] = {}
    for k in orig_contracts:
        qa = _cpp_qname_arity(k)
        if qa is not None:
            orig_cpp_arity_counts[qa] = orig_cpp_arity_counts.get(qa, 0) + 1
    cand_cpp_by_arity: dict[tuple[str, int], list[GraphSymbol]] = {}
    for k, csym in cand_contracts.items():
        qa = _cpp_qname_arity(k)
        if qa is not None:
            cand_cpp_by_arity.setdefault(qa, []).append(csym)

    from . import differential_testing

    readonly_files = differential_testing._verifier_readonly_files(plan)

    for key in sorted(orig_contracts):
        o_sym = orig_contracts[key]
        c_sym = cand_contracts.get(key)
        if c_sym is None:
            qa = _cpp_qname_arity(key)
            if (
                qa is not None
                and orig_cpp_arity_counts.get(qa) == 1
                and len(cand_cpp_by_arity.get(qa) or ()) == 1
            ):
                c_sym = cand_cpp_by_arity[qa][0]
        if c_sym is None:
            missing_in_cand.append(key)
            continue
        if readonly_files and o_sym.file_path in readonly_files and c_sym.file_path in readonly_files:
            continue
        o_ctor = orig_view.find_constructor_for(o_sym)
        c_ctor = cand_view.find_constructor_for(c_sym)
        o_helpers = orig_view.extract_private_call_cone(o_sym, max_hops=max_hops)
        c_helpers = cand_view.extract_private_call_cone(c_sym, max_hops=max_hops)

        o_sha = _cone_digest(o_sym, o_ctor, o_helpers)
        c_sha = _cone_digest(c_sym, c_ctor, c_helpers)
        entry_same = o_sym.source_code.strip() == c_sym.source_code.strip()
        cone_diff = o_sha != c_sha

        notes: list[str] = []
        signals: list[str] = []
        if o_sym.file_path != c_sym.file_path:
            notes.append(f"moved_across_files:{o_sym.file_path}->{c_sym.file_path}")
            signals.append("codegraph_cross_file_move")
        if o_sym.name != c_sym.name:
            notes.append(f"aliased_symbol:{o_sym.name}->{c_sym.name}")
            signals.append("codegraph_symbol_alias")
        if entry_same and cone_diff:
            notes.append("deep_private_helper_drift_only")
            signals.append("codegraph_private_helper_cone_drift")
        elif cone_diff and (o_helpers or c_helpers):
            signals.append("codegraph_call_cone_changed")

        cap = cand_cap_map.get(c_sym.file_path) or orig_cap_map.get(o_sym.file_path) or "core"
        cone = AlignedCallCone(
            contract_key=key,
            language=o_sym.language.lower(),
            capability=cap,
            orig_entry=o_sym,
            cand_entry=c_sym,
            orig_helpers=o_helpers,
            cand_helpers=c_helpers,
            orig_ctor=o_ctor,
            cand_ctor=c_ctor,
            cone_changed=cone_diff,
            entry_unchanged_but_helper_drifted=(entry_same and cone_diff),
            orig_cone_sha256=o_sha,
            cand_cone_sha256=c_sha,
            resolution_notes=notes,
        )
        aligned.append(cone)

        if signals:
            sym_label = f"{c_sym.parent_class}.{c_sym.name}" if c_sym.parent_class else c_sym.name
            if o_sym.language.lower() == "python" and c_sym.file_path.endswith(".py"):
                py_mod = re.sub(r"\.py$", "", c_sym.file_path).replace("/", ".")
                if py_mod.endswith(".__init__"):
                    py_mod = py_mod[: -len(".__init__")]
                mod_id = py_mod
                qual_id = f"{py_mod}.{sym_label}" if py_mod else sym_label
            else:
                mod_id = c_sym.file_path
                qual_id = f"{c_sym.file_path}:{sym_label}"
            hotspot_drifts.append({
                "capability": cap,
                "path": c_sym.file_path,
                "_cand_path": c_sym.file_path,
                "_cand_body_spans": [[int(c_sym.start_line), int(c_sym.end_line)]] if int(c_sym.start_line or 0) >= 1 else [],
                "module": mod_id,
                "qualified": qual_id,
                "symbol": sym_label,
                "signals": signals,
                "drift_score": 3,
            })

    return {
        "status": "ready",
        "orig_index_status": orig_idx.get("status"),
        "cand_index_status": cand_idx.get("status"),
        "aligned_cones": aligned,
        "hotspot_drifts": hotspot_drifts,
        "missing_contracts": missing_in_cand,
        "skipped_large_files": sorted(orig_view.skipped_large_files | cand_view.skipped_large_files),
    }


def _extract_python_file_symbols(tree_root: Path, rel_path: str) -> list[GraphSymbol]:
    fp = _is_nonsymlink_under(tree_root, rel_path)
    if fp is None:
        return []
    try:
        src = fp.read_text(encoding="utf-8", errors="replace")
        mod_ast = ast.parse(src)
    except (OSError, SyntaxError, ValueError):
        return []
    lines = src.splitlines()
    out: list[GraphSymbol] = []
    for node in mod_ast.body:
        if isinstance(node, ast.FunctionDef):
            s_ln = int(node.lineno)
            e_ln = int(getattr(node, "end_lineno", s_ln) or s_ln)
            is_pub = not (node.name.startswith("_") and not (node.name.startswith("__") and node.name.endswith("__")))
            out.append(
                GraphSymbol(
                    node_id=f"py:{rel_path}:{node.name}:{s_ln}",
                    name=node.name,
                    qualified_name=node.name,
                    kind="function",
                    language="python",
                    file_path=rel_path,
                    start_line=s_ln,
                    end_line=e_ln,
                    signature="",
                    visibility="public" if is_pub else "private",
                    is_exported=is_pub,
                    is_public=is_pub,
                    parent_class=None,
                    source_code="\n".join(lines[s_ln - 1 : e_ln]),
                )
            )
        elif isinstance(node, ast.ClassDef):
            cls_pub = not node.name.startswith("_")
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    s_ln = int(item.lineno)
                    e_ln = int(getattr(item, "end_lineno", s_ln) or s_ln)
                    m_pub = cls_pub and (
                        item.name == "__init__"
                        or not (item.name.startswith("_") and not (item.name.startswith("__") and item.name.endswith("__")))
                    )
                    out.append(
                        GraphSymbol(
                            node_id=f"py:{rel_path}:{node.name}.{item.name}:{s_ln}",
                            name=item.name,
                            qualified_name=f"{node.name}.{item.name}",
                            kind="method",
                            language="python",
                            file_path=rel_path,
                            start_line=s_ln,
                            end_line=e_ln,
                            signature="",
                            visibility="public" if m_pub else "private",
                            is_exported=m_pub,
                            is_public=m_pub,
                            parent_class=node.name,
                            source_code="\n".join(lines[s_ln - 1 : e_ln]),
                        )
                    )
    return out


def _extract_brace_lang_file_symbols(tree_root: Path, rel_path: str, lang: str) -> list[GraphSymbol]:
    if lang == "terraform":
        from . import differential_terraform
        return differential_terraform.extract_hcl_codegraph_symbols(tree_root, rel_path)
    """Pure-Python same-file function/method span extractor for TS/JS, Go, and Rust when ``codegraph`` is off."""
    from . import differential_adapters

    if lang in ("cpp", "c", "c++"):
        return _extract_cpp_functions_pure(tree_root, rel_path, "cpp")
    fp = _is_nonsymlink_under(tree_root, rel_path)
    if fp is None:
        return []
    try:
        raw_text = fp.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    eff_raw = differential_adapters._strip_rust_test_items(raw_text) if lang == "rust" else raw_text
    if lang == "swift":
        clean = differential_adapters._mask_swift_source(eff_raw, mask_literals=True)
    else:
        clean = differential_adapters._strip_c_style_comments(
            eff_raw,
            allow_backtick_strings=(lang in ("node", "typescript", "javascript", "go")),
            lang=lang,
            mask_literals=True,
            preserve_offsets=True,
        )
    lines_raw = eff_raw.splitlines()
    line_starts = [0]
    for ln in eff_raw.splitlines(keepends=True):
        line_starts.append(line_starts[-1] + len(ln))

    def _off_to_ln(off: int) -> int:
        lo, hi = 0, len(line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if line_starts[mid] <= off:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    def _match_b(src: str, o_idx: int) -> int:
        d = 0
        for i in range(o_idx, len(src)):
            if src[i] == "{":
                d += 1
            elif src[i] == "}":
                d -= 1
                if d == 0:
                    return i
        return -1

    out: list[GraphSymbol] = []
    if lang == "go":
        pat = re.compile(
            r"\bfunc\s*(?:\(\s*(?:[A-Za-z_][A-Za-z0-9_]*\s+)?\*?(?P<recv>[A-Za-z_][A-Za-z0-9_]*)\s*\)\s*)?"
            r"(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)[^{;]*\{",
            re.M,
        )
        for m in pat.finditer(clean):
            b_open = m.end() - 1
            b_close = _match_b(clean, b_open)
            if b_close < 0:
                continue
            recv = m.group("recv")
            nm = m.group("name")
            is_pub = bool(nm and nm[0].isupper()) and (not recv or recv[0].isupper())
            s_ln, e_ln = _off_to_ln(m.start()), _off_to_ln(b_close)
            out.append(
                GraphSymbol(
                    node_id=f"go:{rel_path}:{recv or ''}.{nm}:{s_ln}",
                    name=nm,
                    qualified_name=f"{recv}.{nm}" if recv else nm,
                    kind="method" if recv else "function",
                    language="go",
                    file_path=rel_path,
                    start_line=s_ln,
                    end_line=e_ln,
                    signature="",
                    visibility="public" if is_pub else "private",
                    is_exported=is_pub,
                    is_public=is_pub,
                    parent_class=recv,
                    source_code="\n".join(lines_raw[s_ln - 1 : e_ln]),
                )
            )
    elif lang == "rust":
        impl_pat = re.compile(r"\bimpl\b[^{;]*?\b(?P<cls>[A-Za-z_][A-Za-z0-9_]*)\s*\{")
        impl_spans: list[tuple[int, int, str]] = []
        for im in impl_pat.finditer(clean):
            bo = im.end() - 1
            bc = _match_b(clean, bo)
            if bc > bo:
                impl_spans.append((bo, bc, im.group("cls")))
        fn_pat = re.compile(r"(?P<pub>\bpub(?:\s*\([^)]*\))?\s+)?(?:const\s+)?fn\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)[^{;]*\{")
        for fm in fn_pat.finditer(clean):
            bo = fm.end() - 1
            bc = _match_b(clean, bo)
            if bc < 0:
                continue
            nm = fm.group("name")
            pub_tok = (fm.group("pub") or "").strip()
            is_pub = pub_tok == "pub"
            enclosing_cls = next((c for s0, e0, c in impl_spans if s0 < fm.start() < e0), None)
            s_ln, e_ln = _off_to_ln(fm.start()), _off_to_ln(bc)
            out.append(
                GraphSymbol(
                    node_id=f"rs:{rel_path}:{enclosing_cls or ''}::{nm}:{s_ln}",
                    name=nm,
                    qualified_name=f"{enclosing_cls}::{nm}" if enclosing_cls else nm,
                    kind="method" if enclosing_cls else "function",
                    language="rust",
                    file_path=rel_path,
                    start_line=s_ln,
                    end_line=e_ln,
                    signature="",
                    visibility="public" if is_pub else "private",
                    is_exported=is_pub,
                    is_public=is_pub,
                    parent_class=enclosing_cls,
                    source_code="\n".join(lines_raw[s_ln - 1 : e_ln]),
                )
            )
    elif lang == "swift":
        sibling_sources = {rel_path: raw_text}
        sw_info = differential_adapters._parse_swiftpm_manifest_details(tree_root)
        target_dir_rel = ""
        for _t_nm, t_dir in ((sw_info or {}).get("library_targets") or {}).items():
            norm_td = t_dir.strip("/")
            if norm_td and (rel_path == norm_td or rel_path.startswith(norm_td + "/")):
                if len(norm_td) > len(target_dir_rel):
                    target_dir_rel = norm_td
        if not target_dir_rel:
            p_parts = PurePosixPath(rel_path).parts
            if len(p_parts) >= 3 and p_parts[0] == "Sources":
                target_dir_rel = f"Sources/{p_parts[1]}"
        if target_dir_rel:
            t_dir_abs = tree_root / target_dir_rel
            if t_dir_abs.is_dir():
                for sib in sorted(t_dir_abs.rglob("*.swift")):
                    if sib.is_file() and not sib.is_symlink():
                        sib_rel = sib.relative_to(tree_root).as_posix()
                        if sib_rel not in sibling_sources:
                            try:
                                sibling_sources[sib_rel] = sib.read_text(encoding="utf-8", errors="replace")
                            except OSError:
                                pass
        pub_api = differential_adapters._extract_swift_module_public_api(sibling_sources)
        pub_types = {s for s in pub_api if "(" not in s}
        ty_re = re.compile(
            r"(?P<mods>(?:[A-Za-z_][A-Za-z0-9_]*\s+)*)"
            r"(?P<kind>struct|class|enum|actor|protocol|extension)\s+"
            r"(?!func\b|var\b|let\b|subscript\b)"
            r"`?(?P<name>[A-Za-z_][A-Za-z0-9_.]*)`?\b"
        )
        fn_re = re.compile(r"(?P<mods>(?:[A-Za-z_][A-Za-z0-9_]*\s+)*)func\s+`?(?P<name>[A-Za-z_][A-Za-z0-9_]*)`?\s*(?:<[^>{;]*>)?\s*\(")
        init_re = re.compile(r"(?P<mods>(?:[A-Za-z_][A-Za-z0-9_]*\s+)*)(?P<name>init|subscript)\s*[?!]?\s*(?:<[^>{;]*>)?\s*\(")

        def _walk_sw_syms(b_start: int, b_end: int, pref: str, parent_pub: bool, scope_mode: str) -> None:
            idx = b_start
            while idx < b_end:
                ch = clean[idx]
                if ch == "{":
                    cb = differential_adapters._find_matching_delim(clean, idx, "{", "}")
                    idx = (cb + 1) if cb != -1 else (idx + 1)
                    continue
                if ch.isalpha() and (idx == b_start or not (clean[idx - 1].isalnum() or clean[idx - 1] == "_")):
                    mt = ty_re.match(clean, idx, b_end)
                    if mt:
                        bo = differential_adapters._find_swift_body_brace(clean, mt.end(), allow_bodyless=False, limit=b_end)
                        if bo != -1:
                            cb = differential_adapters._find_matching_delim(clean, bo, "{", "}")
                            if cb != -1 and cb <= b_end:
                                tnm = mt.group("name")
                                mods = mt.group("mods") or ""
                                kind = mt.group("kind")
                                q_ty = f"{pref}.{tnm}" if (pref and "." not in tnm) else tnm
                                if kind == "extension":
                                    ext_pub = bool(differential_adapters._SWIFT_EXPLICIT_PUB_RE.search(mods))
                                    is_pub = not differential_adapters._SWIFT_EXPLICIT_NONPUB_RE.search(mods) and (ext_pub or tnm in pub_types)
                                    sub_mode = "public_extension" if ext_pub else "nominal_extension"
                                else:
                                    is_pub = parent_pub and differential_adapters._swift_member_is_public(mods, scope_mode)
                                    sub_mode = "public_protocol" if kind == "protocol" else "public_nominal"
                                _walk_sw_syms(bo + 1, cb, q_ty, is_pub, sub_mode)
                                idx = cb + 1
                                continue
                    mf = fn_re.match(clean, idx, b_end) or init_re.match(clean, idx, b_end)
                    if mf:
                        cp = differential_adapters._find_matching_delim(clean, mf.end() - 1, "(", ")")
                        if cp != -1 and cp < b_end:
                            bo = differential_adapters._find_swift_body_brace(clean, cp + 1, allow_bodyless=True, limit=b_end)
                            if bo != -1:
                                cb = differential_adapters._find_matching_delim(clean, bo, "{", "}")
                                if cb != -1 and cb <= b_end:
                                    nm = mf.group("name")
                                    mods = mf.group("mods") or ""
                                    is_pub = parent_pub and differential_adapters._swift_member_is_public(mods, scope_mode)
                                    qnm = f"{pref}.{nm}" if pref else nm
                                    s_ln, e_ln = _off_to_ln(idx), _off_to_ln(cb)
                                    out.append(
                                        GraphSymbol(
                                            node_id=f"swift:{rel_path}:{qnm}:{s_ln}",
                                            name=nm,
                                            qualified_name=qnm,
                                            kind="method" if pref else "function",
                                            language="swift",
                                            file_path=rel_path,
                                            start_line=s_ln,
                                            end_line=e_ln,
                                            signature="",
                                            visibility="public" if is_pub else "internal",
                                            is_exported=is_pub,
                                            is_public=is_pub,
                                            parent_class=pref or None,
                                            source_code="\n".join(lines_raw[s_ln - 1 : e_ln]),
                                        )
                                    )
                                    idx = cb + 1
                                    continue
                idx += 1

        _walk_sw_syms(0, len(clean), "", True, "top")
    else:
        fn_pat = re.compile(r"(?P<exp>\bexport\s+)?function\s+(?P<name>[A-Za-z_$][A-Za-z0-9_$]*)\s*(?:<[^>]*>)?\s*\([^)]*\)[^{;]*\{")
        for fm in fn_pat.finditer(clean):
            bo = fm.end() - 1
            bc = _match_b(clean, bo)
            if bc < 0:
                continue
            nm = fm.group("name")
            is_pub = bool(fm.group("exp"))
            s_ln, e_ln = _off_to_ln(fm.start()), _off_to_ln(bc)
            out.append(
                GraphSymbol(
                    node_id=f"ts:{rel_path}:{nm}:{s_ln}",
                    name=nm,
                    qualified_name=nm,
                    kind="function",
                    language="typescript",
                    file_path=rel_path,
                    start_line=s_ln,
                    end_line=e_ln,
                    signature="",
                    visibility="public" if is_pub else "private",
                    is_exported=is_pub,
                    is_public=is_pub,
                    parent_class=None,
                    source_code="\n".join(lines_raw[s_ln - 1 : e_ln]),
                )
            )
        cls_pat = re.compile(r"(?P<exp>\bexport\s+)?class\s+(?P<cls>[A-Za-z_$][A-Za-z0-9_$]*)[^{;]*\{")
        meth_pat = re.compile(r"(?:^|\n)\s*(?P<vis>public|private|protected)?\s*(?P<name>[A-Za-z_$][A-Za-z0-9_$]*)\s*\([^)]*\)[^{;]*\{")
        skip_ts = {"if", "for", "while", "switch", "catch", "function"}
        for cm in cls_pat.finditer(clean):
            c_bo = cm.end() - 1
            c_bc = _match_b(clean, c_bo)
            if c_bc < 0 or not cm.group("exp"):
                continue
            cls_nm = cm.group("cls")
            pos = c_bo + 1
            while pos < c_bc:
                mm = meth_pat.search(clean[pos:c_bc])
                if not mm:
                    break
                m_bo = pos + mm.end() - 1
                m_bc = _match_b(clean, m_bo)
                if m_bc < 0:
                    break
                mnm = mm.group("name")
                vis = mm.group("vis") or "public"
                if mnm not in skip_ts:
                    is_pub = vis == "public" and not mnm.startswith("_")
                    s_ln, e_ln = _off_to_ln(pos + mm.start()), _off_to_ln(m_bc)
                    out.append(
                        GraphSymbol(
                            node_id=f"ts:{rel_path}:{cls_nm}.{mnm}:{s_ln}",
                            name=mnm,
                            qualified_name=f"{cls_nm}.{mnm}",
                            kind="method",
                            language="typescript",
                            file_path=rel_path,
                            start_line=s_ln,
                            end_line=e_ln,
                            signature="",
                            visibility=vis,
                            is_exported=is_pub,
                            is_public=is_pub,
                            parent_class=cls_nm,
                            source_code="\n".join(lines_raw[s_ln - 1 : e_ln]),
                        )
                    )
                pos = m_bc + 1
    return out


def extract_same_file_public_cones(
    orig_root: Path,
    cand_root: Path,
    plan: dict | None,
    language: str,
) -> list[AlignedCallCone]:
    """Standalone same-file public function/method pairing used when ``codegraph_alignment`` is disabled."""
    orig_files, orig_cap_map = retained_files_from_plan(orig_root, plan)
    cand_files, cand_cap_map = candidate_files_for_codegraph(cand_root, plan)
    shared = sorted(set(orig_files) & set(cand_files))
    norm_lang = "typescript" if language in ("node", "ts", "js", "javascript") else language

    def _build_local_view(root: Path, files: list[str]) -> RepoGraphView:
        view = RepoGraphView(root, files, {"status": "skipped"})
        for rel in files:
            if rel.endswith((".c", ".cc", ".cpp", ".cxx", ".h", ".hpp")):
                continue
            syms = (
                _extract_python_file_symbols(root, rel)
                if rel.endswith(".py")
                else _extract_brace_lang_file_symbols(root, rel, norm_lang)
            )
            by_nm: dict[str, list[GraphSymbol]] = {}
            for s in syms:
                view.symbols[s.node_id] = s
                by_nm.setdefault(s.name, []).append(s)
            for s in syms:
                for cname, targets in by_nm.items():
                    if cname != s.name and re.search(rf"\b{re.escape(cname)}\s*\(", s.source_code):
                        for t in targets:
                            view.edges_out.setdefault(s.node_id, []).append((t.node_id, "calls", {}))
        return view

    orig_view = _build_local_view(orig_root, shared)
    cand_view = _build_local_view(cand_root, shared)
    orig_contracts = orig_view.public_contracts()
    cand_contracts = cand_view.public_contracts()

    from . import differential_testing

    readonly_files = differential_testing._verifier_readonly_files(plan)
    cones: list[AlignedCallCone] = []
    for key in sorted(orig_contracts):
        o_sym = orig_contracts[key]
        c_sym = cand_contracts.get(key)
        if c_sym is None or o_sym.file_path != c_sym.file_path:
            continue
        if readonly_files and o_sym.file_path in readonly_files and c_sym.file_path in readonly_files:
            continue
        o_ctor = orig_view.find_constructor_for(o_sym)
        c_ctor = cand_view.find_constructor_for(c_sym)
        o_helpers = orig_view.extract_private_call_cone(o_sym, max_hops=1)
        c_helpers = cand_view.extract_private_call_cone(c_sym, max_hops=1)
        o_sha = _cone_digest(o_sym, o_ctor, o_helpers)
        c_sha = _cone_digest(c_sym, c_ctor, c_helpers)
        cap = cand_cap_map.get(c_sym.file_path) or orig_cap_map.get(o_sym.file_path) or "core"
        cones.append(
            AlignedCallCone(
                contract_key=key,
                language=o_sym.language.lower(),
                capability=cap,
                orig_entry=o_sym,
                cand_entry=c_sym,
                orig_helpers=o_helpers,
                cand_helpers=c_helpers,
                orig_ctor=o_ctor,
                cand_ctor=c_ctor,
                cone_changed=(o_sha != c_sha),
                entry_unchanged_but_helper_drifted=(o_sym.source_code.strip() == c_sym.source_code.strip() and o_sha != c_sha),
                orig_cone_sha256=o_sha,
                cand_cone_sha256=c_sha,
            )
        )
    return cones
