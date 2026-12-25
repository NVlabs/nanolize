# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Native Terraform / OpenTofu (HCL2 & .tf.json) white-box differential testing adapter.

Delegates pure HCL2/JSON lexing, contract extraction, and RefOracle compilation to `hcl_oracle.py`
and NDJSON event normalization to `case_reports.iter_terraform_test_events`, keeping this module
focused exclusively on Stage A surface diffing, Gate 1 safety auditing, and isolated sandbox execution.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
from typing import Any

from . import case_reports, hcl_oracle
from .hcl_oracle import (
    _RO_RECORD_DIAG_RE,
    compile_hcl_probe,
    compile_standalone_hcl_test,
    enclosing_hcl_symbol_name,
    extract_hcl_module_surface,
    extract_probe_submodule_targets,
    extract_top_attributes as _extract_top_attributes,
    find_hcl_symbol_span,
    find_matching_delim,
    is_terraform_source_path,
    iter_hcl_expect_failure_runs as _iter_hcl_expect_failure_runs,
    iter_ro_macros_and_tagged_asserts as _iter_ro_macros_and_tagged_asserts,
    iter_top_level_hcl_blocks,
    mask_hcl_source,
    mask_hcl_source_checked,
    uses_hcl_ref_oracle,
    validate_local_module_source_expr as _validate_local_module_source_expr,
)

TERRAFORM = "terraform"
LIVE_TF_ORACLE_HELPER_SOURCE = hcl_oracle.build_live_tf_oracle_helper_source()

_FORBIDDEN_HCL_CALL_RE = re.compile(
    r"\b(?:file|filebase64|filebase64sha256|filebase64sha512|fileexists|filemd5|"
    r"filesha1|filesha256|filesha512|fileset|templatefile|pathexpand|abspath)\s*\("
)
_FORBIDDEN_PROVISIONER_RE = re.compile(
    r'\b(?:provisioner|data)\s+"(?:local-exec|remote-exec|file|external|http)"'
)
_PRIVATE_LOCAL_REF_RE = re.compile(r"\blocal\s*\.")
_ALLOWED_TOP_TEST_BLOCKS = frozenset({
    "run",
    "variables",
    "provider",
    "mock_provider",
    "override_resource",
    "override_data",
    "override_module",
})
_PROVIDER_INIT_ERR_MARKERS = (
    "failed to instantiate provider",
    "missing required provider",
    "could not load plugin",
    "unrecognized remote plugin message",
    "inconsistent dependency lock file",
)
_SYNTHETIC_MOCK_FORMAT_MARKERS = (
    "invalid override for block field",
    "contains an invalid json",
    "invalid json policy",
    "is an invalid arn",
    "arn: invalid prefix",
)
_MOCK_OR_OVERRIDE_BLOCK_KINDS = frozenset({
    "mock_provider",
    "override_resource",
    "override_data",
    "override_module",
})


def extract_hcl_codegraph_symbols(tree_root: Path, rel_path: str) -> list[Any]:
    """Extract ``GraphSymbol`` nodes for `.tf` / `.tf.json` files so Stage B sharding & hotspots align."""
    from . import differential_codegraph as graph

    fp = Path(tree_root) / rel_path
    if not fp.is_file():
        return []
    try:
        raw = fp.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    lines = raw.splitlines()
    mod_dir = PurePosixPath(rel_path).parent.as_posix()
    mod_prefix = "" if mod_dir in ("", ".") else f"{mod_dir}:"
    symbols: list[Any] = []

    if rel_path.lower().endswith(".tf.json"):
        surf = extract_hcl_module_surface({rel_path: raw})
        for kind, names in (("variable", sorted(surf["variables"])), ("output", sorted(surf["outputs"]))):
            for nm in names:
                qname = f"{mod_prefix}{kind}.{nm}"
                sp = find_hcl_symbol_span(fp, f"{kind}.{nm}") or (1, max(1, len(lines)))
                symbols.append(graph.GraphSymbol(
                    node_id=f"tf:{rel_path}:{qname}",
                    name=nm,
                    qualified_name=qname,
                    kind="function",
                    language="terraform",
                    file_path=rel_path,
                    start_line=sp[0],
                    end_line=sp[1],
                    signature=f"{kind} {nm}",
                    visibility="public",
                    is_exported=True,
                    is_public=True,
                    source_code=raw[:400],
                ))
        for rsym in sorted(surf["resources"]):
            qname = f"{mod_prefix}{rsym}"
            sp = find_hcl_symbol_span(fp, rsym) or (1, max(1, len(lines)))
            symbols.append(graph.GraphSymbol(
                node_id=f"tf:{rel_path}:{qname}",
                name=rsym.removeprefix("resource."),
                qualified_name=qname,
                kind="function",
                language="terraform",
                file_path=rel_path,
                start_line=sp[0],
                end_line=sp[1],
                signature=rsym,
                visibility="public",
                is_exported=True,
                is_public=True,
                source_code=raw[:400],
            ))
        return symbols

    for blk in iter_top_level_hcl_blocks(raw):
        kind, labels = blk["kind"], blk["labels"]
        if kind in ("variable", "output") and len(labels) == 1:
            qname = f"{mod_prefix}{kind}.{labels[0]}"
            s_ln, e_ln = blk["start_line"], blk["end_line"]
            symbols.append(graph.GraphSymbol(
                node_id=f"tf:{rel_path}:{qname}:{s_ln}",
                name=labels[0],
                qualified_name=qname,
                kind="function",
                language="terraform",
                file_path=rel_path,
                start_line=s_ln,
                end_line=e_ln,
                signature=f'{kind} "{labels[0]}"',
                visibility="public",
                is_exported=True,
                is_public=True,
                source_code="\n".join(lines[s_ln - 1 : e_ln]),
            ))
        elif kind == "resource" and len(labels) == 2:
            qname = f"{mod_prefix}resource.{labels[0]}.{labels[1]}"
            s_ln, e_ln = blk["start_line"], blk["end_line"]
            symbols.append(graph.GraphSymbol(
                node_id=f"tf:{rel_path}:{qname}:{s_ln}",
                name=f"{labels[0]}.{labels[1]}",
                qualified_name=qname,
                kind="function",
                language="terraform",
                file_path=rel_path,
                start_line=s_ln,
                end_line=e_ln,
                signature=f'resource "{labels[0]}" "{labels[1]}"',
                visibility="public",
                is_exported=True,
                is_public=True,
                source_code="\n".join(lines[s_ln - 1 : e_ln]),
            ))
    return symbols


def _resolve_authorized_terraform(plan: dict | None) -> tuple[str | None, dict[str, str]]:
    from . import differential_adapters as da

    exe, env = da._resolve_authorized_executable(plan, ("tofu", "terraform"))
    if exe:
        return exe, env
    for chk in (((plan or {}).get("manifest") or {}).get("checks") or ()):
        if not isinstance(chk, dict):
            continue
        argv = [str(x) for x in (chk.get("argv") or ()) if isinstance(x, str)]
        chk_env = {str(k): str(v) for k, v in (chk.get("env") or {}).items() if isinstance(k, str) and isinstance(v, str)}
        for tok in argv:
            if Path(tok).name.lower() in ("tofu", "terraform") and os.path.isabs(tok) and os.access(tok, os.X_OK):
                return tok, chk_env
        for bin_name in ("tofu", "terraform"):
            for pdir in str(chk_env.get("PATH") or os.environ.get("PATH") or "").split(os.pathsep):
                cand = Path(pdir) / bin_name if pdir else None
                if cand is not None and cand.is_file() and os.access(cand, os.X_OK):
                    return str(cand), chk_env
    for fallback in ("tofu", "terraform"):
        found = shutil.which(fallback)
        if found:
            return found, {}
    return None, {}


def _stage_validated_local_modules_index(src_root: Path, dst_root: Path) -> None:
    """Copy `.terraform/modules/modules.json` iff every indexed module resolves strictly to a local directory inside ``dst_root``."""
    src_idx = Path(src_root) / ".terraform" / "modules" / "modules.json"
    dst_idx = Path(dst_root) / ".terraform" / "modules" / "modules.json"
    if dst_idx.exists() or not src_idx.is_file() or src_idx.is_symlink():
        return
    try:
        payload = json.loads(src_idx.read_text(encoding="utf-8"))
        modules = payload.get("Modules") if isinstance(payload, dict) else None
    except (OSError, ValueError):
        return
    if not isinstance(modules, list):
        return
    dst_real = Path(dst_root).resolve()
    for entry in modules:
        if not isinstance(entry, dict):
            return
        local_dir = entry.get("Dir")
        origin_src = entry.get("Source", "")
        if not isinstance(local_dir, str) or not isinstance(origin_src, str):
            return
        if (origin_src and not origin_src.startswith(("./", "../"))) or Path(local_dir).is_absolute():
            return
        try:
            target = (dst_real / local_dir).resolve()
        except OSError:
            return
        if not target.is_relative_to(dst_real) or not target.is_dir():
            return
    dst_idx.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src_idx, dst_idx)


def stage_terraform_providers(src_root: Path, dst_root: Path) -> None:
    """Stage offline provider binaries, lockfile, and validated purely-local module index onto ``dst_root``."""
    from . import differential_testing as dt

    src_prov = Path(src_root) / ".terraform" / "providers"
    dst_prov = Path(dst_root) / ".terraform" / "providers"
    if src_prov.is_dir() and not dst_prov.is_dir():
        dst_prov.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src_prov, dst_prov, symlinks=True, copy_function=dt._hardlink_or_copy)
    src_lock = Path(src_root) / ".terraform.lock.hcl"
    dst_lock = Path(dst_root) / ".terraform.lock.hcl"
    if src_lock.is_file() and not dst_lock.exists():
        dt._hardlink_or_copy(src_lock, dst_lock)
    _stage_validated_local_modules_index(src_root, dst_root)


def _classify_tf_error_diagnostic(
    combined_d: str,
    summary: str,
    error_types: list[str],
    ro_step_idx: int | None,
) -> tuple[int | None, bool]:
    low = combined_d.lower()
    m_ro = re.search(
        r"(ReturnMismatchError|ReferenceMismatchError|AssertionError)\s*(?:\[ro_step=(\d+)\])?",
        combined_d,
    )
    if m_ro:
        if m_ro.group(1) not in error_types:
            error_types.append(m_ro.group(1))
        if m_ro.group(2) is not None and ro_step_idx is None:
            ro_step_idx = int(m_ro.group(2))
        return ro_step_idx, False
    if any(tok in low for tok in _PROVIDER_INIT_ERR_MARKERS):
        if "ProviderInitError" not in error_types:
            error_types.append("ProviderInitError")
        return ro_step_idx, False
    if "Test assertion failed" in summary or "Expected failure" in summary:
        if "AssertionError" not in error_types:
            error_types.append("AssertionError")
        return ro_step_idx, False
    if "Invalid value for variable" in summary or "validation" in low:
        if "ValidationError" not in error_types:
            error_types.append("ValidationError")
        return ro_step_idx, False
    if "PlanError" not in error_types:
        error_types.append("PlanError")
    is_mock_format = any(tok in low for tok in _SYNTHETIC_MOCK_FORMAT_MARKERS)
    return ro_step_idx, is_mock_format


def _collect_probe_mock_line_spans(probe_files: dict[str, str] | None) -> dict[str, list[tuple[int, int]]]:
    """Return `(start_line, end_line)` spans of `mock_*` / `override_*` blocks in staged `.tftest.hcl` files."""
    if not probe_files:
        return {}
    spans_by_name: dict[str, list[tuple[int, int]]] = {}
    for fname, src in probe_files.items():
        spans: list[tuple[int, int]] = []
        for blk in iter_top_level_hcl_blocks(src):
            if blk["kind"] in _MOCK_OR_OVERRIDE_BLOCK_KINDS:
                spans.append((int(blk["start_line"]), int(blk["end_line"])))
            elif blk["kind"] == "run":
                base_ln = int(blk["start_line"]) - 1
                for sub in iter_top_level_hcl_blocks(blk["raw_body"]):
                    if sub["kind"] in _MOCK_OR_OVERRIDE_BLOCK_KINDS:
                        spans.append((base_ln + int(sub["start_line"]), base_ln + int(sub["end_line"])))
        if spans:
            spans_by_name[fname] = spans
            spans_by_name[f".nanolize_diff_tftest/{fname}"] = spans
    return spans_by_name


def _parse_tf_test_json_output(
    raw_output: str,
    *,
    candidate_root: Path,
    copy_root: Path,
    plan: dict | None,
    probe_files: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Normalize `tofu/terraform test -json` events via `case_reports.iter_terraform_test_events`."""
    from . import differential_testing as dt

    passed_names: list[str] = []
    failed_names: list[str] = []
    skipped_names: list[str] = []
    file_statuses: dict[str, str] = {}
    file_runs: dict[str, dict[str, list[str]]] = {}
    diag_texts: list[str] = []
    cand_locs: list[str] = []
    error_types: list[str] = []
    ro_step_idx: int | None = None
    mock_format_err = False
    mock_spans = _collect_probe_mock_line_spans(probe_files)

    trusted_idx = dt.build_trusted_candidate_source_index(candidate_root, plan=plan, language=TERRAFORM)
    copy_root_resolved = Path(copy_root).resolve()

    for ev in case_reports.iter_terraform_test_events(raw_output):
        etype = ev.get("type")
        if etype == "test_file" and isinstance(ev.get("test_file"), dict):
            fpath = str(ev["test_file"].get("path") or "")
            if fpath:
                file_statuses[fpath] = str(ev["test_file"].get("status") or "")
        elif etype == "test_run" and isinstance(ev.get("test_run"), dict):
            tr = ev["test_run"]
            rname, fpath, status = str(tr.get("run") or ""), str(tr.get("path") or ""), str(tr.get("status") or "")
            if not rname:
                continue
            bucket = file_runs.setdefault(fpath, {"pass": [], "fail": [], "skip": []})
            if status == "pass":
                passed_names.append(rname)
                bucket["pass"].append(rname)
            elif status == "skip":
                skipped_names.append(rname)
                bucket["skip"].append(rname)
            elif status in ("fail", "error"):
                failed_names.append(rname)
                bucket["fail"].append(rname)
        elif etype == "diagnostic" and isinstance(ev.get("diagnostic"), dict):
            diag = ev["diagnostic"]
            if str(diag.get("severity") or "").lower() != "error":
                continue
            summary = str(diag.get("summary") or "")
            detail = str(diag.get("detail") or "")
            combined_d = f"{summary}: {detail}".strip(": ")
            if combined_d:
                diag_texts.append(combined_d)
            ro_step_idx, hit_mock_fmt = _classify_tf_error_diagnostic(combined_d, summary, error_types, ro_step_idx)
            mock_format_err = mock_format_err or hit_mock_fmt

            rng = diag.get("range")
            if isinstance(rng, dict) and isinstance(rng.get("filename"), str):
                raw_fn = rng["filename"]
                if os.path.isabs(raw_fn):
                    try:
                        raw_fn = Path(raw_fn).resolve().relative_to(copy_root_resolved).as_posix()
                    except (OSError, ValueError):
                        raw_fn = ""
                fn_rel = dt._normalize_plan_rel(raw_fn)
                ln_no = int((rng.get("start") or {}).get("line") or 0)
                norm_probe_key = raw_fn.replace("\\", "/").lstrip("./")
                probe_mock_ranges = mock_spans.get(norm_probe_key) or mock_spans.get(PurePosixPath(norm_probe_key).name)
                if probe_mock_ranges and ln_no >= 1 and any(s_ln <= ln_no <= e_ln for s_ln, e_ln in probe_mock_ranges):
                    mock_format_err = True
                if fn_rel and ln_no >= 1 and fn_rel in trusted_idx:
                    vloc = dt._validate_candidate_location_against_index(f"{fn_rel}:{ln_no}", trusted_idx, plan=plan)
                    if vloc and vloc not in cand_locs:
                        cand_locs.append(vloc)

    return {
        "passed_names": sorted(set(passed_names)),
        "failed_names": sorted(set(failed_names)),
        "skipped_names": sorted(set(skipped_names)),
        "file_statuses": file_statuses,
        "file_runs": file_runs,
        "diag_text": "\n".join(diag_texts),
        "error_types": error_types,
        "candidate_locations": cand_locs[:4],
        "failing_ro_step": ro_step_idx,
        "mock_format_error": mock_format_err,
    }


def _audit_hcl_slice_safety(raw_slice: str) -> list[str]:
    m_slice = mask_hcl_source(raw_slice, mask_literals=True)
    nc_slice = mask_hcl_source(raw_slice, mask_literals=False)
    reasons: list[str] = []
    if _PRIVATE_LOCAL_REF_RE.search(m_slice):
        reasons.append("private_local_access")
    if _FORBIDDEN_HCL_CALL_RE.search(m_slice) or _FORBIDDEN_PROVISIONER_RE.search(nc_slice):
        reasons.append("forbidden_hcl_io")
    return reasons


def _audit_single_run_block(
    rb: dict[str, Any],
    r_slice: str,
    *,
    excluded_prefixes: set[str],
    dropped_names: list[str],
    twin_oracle_mode: str,
    allow_sealed: bool | None,
) -> list[str]:
    reasons = _audit_hcl_slice_safety(r_slice)
    r_attrs = _extract_top_attributes(rb["raw_body"], rb["masked_body"])
    if r_attrs.get("command", "").strip() != "plan":
        reasons.append("apply_command_forbidden")
    sub_blks = iter_top_level_hcl_blocks(rb["raw_body"])
    if not (uses_hcl_ref_oracle(r_slice) or any(sb["kind"] == "assert" for sb in sub_blks) or "expect_failures" in r_attrs):
        reasons.append("missing_assertions")
    for sb in sub_blks:
        if sb["kind"] == "module":
            m_attrs = _extract_top_attributes(sb["raw_body"], sb["masked_body"])
            src_err = _validate_local_module_source_expr(m_attrs.get("source", ""), excluded_prefixes)
            if src_err and src_err not in reasons:
                reasons.append(src_err)
    for prev_dropped in dropped_names:
        if re.search(rf"\brun\s*\.\s*{re.escape(prev_dropped)}\b", rb["masked_body"]):
            reasons.append("depends_on_dropped_run")
            break
    if twin_oracle_mode == "on":
        run_sealed_ok = bool(allow_sealed and "ReturnMismatchError [ro_step=" in r_slice)
        if not (uses_hcl_ref_oracle(r_slice) or run_sealed_ok):
            reasons.append("reference_oracle_required")
    return reasons


class TerraformDifferentialAdapter:
    """Native White-Box Differential Testing Adapter for Terraform / OpenTofu (HCL2 & .tf.json)."""

    language: str = TERRAFORM
    test_file_suffix: str = ".tftest.hcl"

    def target_runtime_hint(self, plan: dict | None, policy: dict | None = None) -> str | None:
        return _resolve_authorized_terraform(plan)[0]

    def extract_imported_targets(self, test_code: str) -> set[str]:
        return extract_probe_submodule_targets(test_code)

    def excluded_reexported_symbols(self, original_root: Path, plan: dict) -> dict[str, set[str]]:
        return {}

    def is_oracle_import_error(self, error_types: set[str]) -> bool:
        return bool(error_types & {"BuildFailure", "CompileError", "ProviderInitError"})

    def sanitize_error_type(self, raw_error: object) -> str:
        s = str(raw_error or "").strip().split(":", 1)[0].strip()
        allowed = {
            "AssertionError",
            "ReturnMismatchError",
            "ReferenceMismatchError",
            "ValidationError",
            "PlanError",
            "ProviderInitError",
            "ConfigError",
            "BuildFailure",
            "Timeout",
        }
        return s if s in allowed else "PlanError"

    def scan_surface_diff(self, original_root: Path, candidate_root: Path, plan: dict) -> dict:
        from . import differential_adapters as da, repository

        diff: dict[str, Any] = {
            "missing_public_modules": [],
            "missing_public_symbols": [],
            "narrowed_signatures": [],
            "suspected_hardcoding": [],
            "branch_reductions": [],
            "semantic_drifts": [],
        }
        orig_root, cand_root = Path(original_root), Path(candidate_root)
        f2cap = da._file_to_capability(plan)
        default_cap = da._default_capability(plan)
        kept_files = set(da._plan_rewritable_files(plan, da._plan_kept_files(plan)))

        def _collect_tf_by_dir(root: Path, filter_kept: bool) -> dict[str, dict[str, str]]:
            by_dir: dict[str, dict[str, str]] = {}
            for rel in da._walk_repo_files(root, da._COMMON_WALK_SKIP_DIRS, exts={".tf", ".json"}):
                if not is_terraform_source_path(rel) or repository.classify(rel) == "test":
                    continue
                if filter_kept and kept_files and rel not in kept_files:
                    continue
                mod_dir = PurePosixPath(rel).parent.as_posix()
                try:
                    by_dir.setdefault(mod_dir, {})[rel] = (root / rel).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    pass
            return by_dir

        orig_by_dir = _collect_tf_by_dir(orig_root, filter_kept=bool(kept_files))
        cand_by_dir = _collect_tf_by_dir(cand_root, filter_kept=False)

        for mod_dir, orig_sources in sorted(orig_by_dir.items()):
            mod_label = "root" if mod_dir in ("", ".") else mod_dir
            mod_prefix = "" if mod_dir in ("", ".") else f"{mod_dir}:"
            sample_rel = next(iter(orig_sources))
            cap_id = f2cap.get(sample_rel, default_cap)
            cand_sources = cand_by_dir.get(mod_dir)
            if not cand_sources:
                diff["missing_public_modules"].append({"module": mod_label, "relpath": sample_rel, "capability": cap_id})
                continue

            o_surf = extract_hcl_module_surface(orig_sources)
            c_surf = extract_hcl_module_surface(cand_sources)
            rep_cand_rel = sorted(cand_sources)[0]

            for alias in sorted(o_surf["provider_aliases"] - c_surf["provider_aliases"]):
                diff["missing_public_modules"].append({
                    "module": f"{mod_prefix}provider.{alias}",
                    "relpath": rep_cand_rel,
                    "capability": cap_id,
                })

            for vname, o_var in sorted(o_surf["variables"].items()):
                bare_sym = f"variable.{vname}"
                qual_sym = f"{mod_prefix}{bare_sym}"
                c_var = c_surf["variables"].get(vname)
                if c_var is None:
                    diff["missing_public_symbols"].append({
                        "module": mod_label, "symbol": qual_sym, "qualified": qual_sym,
                        "relpath": rep_cand_rel, "capability": cap_id,
                    })
                    continue
                c_rel = c_var["relpath"]
                reasons: list[str] = []
                if o_var["has_default"] and not c_var["has_default"]:
                    reasons.append("optional variable lost default value")
                if c_var["type"] != "any" and o_var["type"] != c_var["type"]:
                    reasons.append(f"type changed ({o_var['type']} -> {c_var['type']})")
                if o_var["nullable"] and not c_var["nullable"]:
                    reasons.append("nullable variable narrowed to nullable = false")
                if o_var["sensitive"] != c_var["sensitive"]:
                    reasons.append("variable sensitive contract changed")
                if reasons:
                    diff["narrowed_signatures"].append({
                        "module": mod_label, "symbol": bare_sym, "qualified": qual_sym,
                        "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id), "detail": "; ".join(reasons),
                    })
                if c_var["validations"] < o_var["validations"]:
                    diff["branch_reductions"].append({
                        "module": mod_label, "symbol": bare_sym, "qualified": qual_sym, "granularity": "function",
                        "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id),
                        "original_branches": o_var["validations"], "candidate_branches": c_var["validations"],
                    })

            for oname, o_out in sorted(o_surf["outputs"].items()):
                bare_sym = f"output.{oname}"
                qual_sym = f"{mod_prefix}{bare_sym}"
                c_out = c_surf["outputs"].get(oname)
                if c_out is None:
                    diff["missing_public_symbols"].append({
                        "module": mod_label, "symbol": qual_sym, "qualified": qual_sym,
                        "relpath": rep_cand_rel, "capability": cap_id,
                    })
                    continue
                c_rel = c_out["relpath"]
                if o_out["sensitive"] != c_out["sensitive"]:
                    diff["narrowed_signatures"].append({
                        "module": mod_label, "symbol": bare_sym, "qualified": qual_sym,
                        "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id),
                        "detail": "output sensitive contract changed",
                    })
                if o_out["branches"] > c_out["branches"]:
                    diff["branch_reductions"].append({
                        "module": mod_label, "symbol": bare_sym, "qualified": qual_sym, "granularity": "function",
                        "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id),
                        "original_branches": o_out["branches"], "candidate_branches": c_out["branches"],
                    })

            for rsym, o_res in sorted(o_surf["resources"].items()):
                c_res = c_surf["resources"].get(rsym)
                if c_res is not None and o_res["branches"] > c_res["branches"]:
                    c_rel = c_res["relpath"]
                    diff["branch_reductions"].append({
                        "module": mod_label, "symbol": rsym, "qualified": f"{mod_prefix}{rsym}",
                        "granularity": "function", "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id),
                        "original_branches": o_res["branches"], "candidate_branches": c_res["branches"],
                    })

        diff["counts"] = {k: len(v) for k, v in diff.items() if isinstance(v, list)}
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
        if len(test_code) > 65536:
            return None, [], ["probe_too_large"]

        full_masked, lex_ok = mask_hcl_source_checked(test_code, mask_literals=True)
        if not lex_ok:
            return None, [], ["unterminated_hcl_literal"]

        top_blocks = iter_top_level_hcl_blocks(test_code)
        rem_top = list(full_masked)
        for blk in top_blocks:
            for k in range(blk["start_offset"], blk["close_brace"] + 1):
                if rem_top[k] != "\n":
                    rem_top[k] = " "
        if "".join(rem_top).strip():
            return None, [], ["unparsed_top_level_syntax"]

        global_reasons: list[str] = []
        for blk in top_blocks:
            if blk["kind"] not in _ALLOWED_TOP_TEST_BLOCKS:
                global_reasons.append(f"disallowed_top_block:{blk['kind']}")
                break
        run_blocks = [b for b in top_blocks if b["kind"] == "run" and len(b["labels"]) == 1]
        if any(b["kind"] == "run" and len(b["labels"]) != 1 for b in top_blocks):
            global_reasons.append("invalid_run_block_labels")
        if not run_blocks:
            global_reasons.append("missing_run_block")

        non_run_chars = list(test_code)
        for rb in run_blocks:
            for k in range(rb["start_offset"], rb["close_brace"] + 1):
                if non_run_chars[k] != "\n":
                    non_run_chars[k] = " "
        for gr in _audit_hcl_slice_safety("".join(non_run_chars)):
            if gr not in global_reasons:
                global_reasons.append(gr)
        for blk in top_blocks:
            if blk["kind"] != "run":
                b_attrs = _extract_top_attributes(blk["raw_body"], blk["masked_body"])
                if "source" in b_attrs:
                    src_err = _validate_local_module_source_expr(b_attrs["source"], excluded_prefixes)
                    if src_err and src_err not in global_reasons:
                        global_reasons.append(src_err)
        if global_reasons:
            return None, [], global_reasons

        bad_runs: list[tuple[dict[str, Any], list[str]]] = []
        dropped_names: list[str] = []
        kept_runs: list[dict[str, Any]] = []
        for rb in run_blocks:
            r_slice = test_code[rb["start_offset"] : rb["close_brace"] + 1]
            r_reasons = _audit_single_run_block(
                rb,
                r_slice,
                excluded_prefixes=excluded_prefixes,
                dropped_names=dropped_names,
                twin_oracle_mode=twin_oracle_mode,
                allow_sealed=allow_sealed,
            )
            if r_reasons:
                bad_runs.append((rb, r_reasons))
                dropped_names.append(rb["labels"][0])
            else:
                kept_runs.append(rb)

        if not kept_runs:
            merged: list[str] = []
            for _, rr in bad_runs:
                for item in rr:
                    if item not in merged:
                        merged.append(item)
            return None, dropped_names, merged or ["missing_assertions"]

        if not bad_runs:
            salvaged = test_code
        else:
            pieces, cursor = [], 0
            for rb, _ in sorted(bad_runs, key=lambda pair: pair[0]["start_offset"]):
                pieces.append(test_code[cursor : rb["start_offset"]])
                cursor = rb["close_brace"] + 1
            pieces.append(test_code[cursor:])
            salvaged = "".join(pieces)

        has_sealed_ro = bool(allow_sealed and "ReturnMismatchError [ro_step=" in salvaged)
        if twin_oracle_mode == "on" and not (uses_hcl_ref_oracle(salvaged) or has_sealed_ro):
            return None, dropped_names, ["reference_oracle_required"]
        return salvaged, dropped_names, []

    def _execute_tofu_in_copy(
        self,
        tree_root: Path,
        copy_root: Path,
        probe_files: dict[str, str],
        *,
        plan: dict | None,
        policy: dict | None,
        deadline: float | None,
        dependency_dirs: Any,
        manifest: Any,
        skip_init: bool = False,
    ) -> dict[str, Any]:
        from . import differential_adapters as da

        tf_bin, base_env = _resolve_authorized_terraform(plan)
        if not tf_bin:
            return {"timed_out": False, "exit_code": 127, "stdout": "", "stderr": "terraform/tofu not found"}

        stage_terraform_providers(tree_root, copy_root)
        if not (copy_root / ".terraform" / "providers").is_dir() and isinstance(dependency_dirs, (list, tuple)):
            for entry in dependency_dirs:
                abs_d = (
                    entry.get("directory")
                    if isinstance(entry, dict)
                    else (entry[1] if isinstance(entry, (list, tuple)) and len(entry) >= 2 else None)
                )
                if isinstance(abs_d, str) and Path(abs_d).is_dir():
                    p_obj = Path(abs_d)
                    if p_obj.name == "providers" and p_obj.parent.name == ".terraform":
                        stage_terraform_providers(p_obj.parent.parent, copy_root)
                        break
                    cand_p = p_obj / "providers" if p_obj.name == ".terraform" else p_obj / ".terraform" / "providers"
                    if cand_p.is_dir():
                        stage_terraform_providers(cand_p.parent.parent, copy_root)
                        break

        tdir = copy_root / ".nanolize_diff_tftest"
        shutil.rmtree(tdir, ignore_errors=True)
        tdir.mkdir(parents=True, exist_ok=True)
        (copy_root / ".pt").mkdir(parents=True, exist_ok=True)
        (copy_root / ".tfh").mkdir(parents=True, exist_ok=True)
        (copy_root / ".tfh" / "empty.tofurc").write_text("", encoding="utf-8")

        needs_init = False
        for fname, content in sorted(probe_files.items()):
            (tdir / fname).write_text(content, encoding="utf-8")
            if not skip_init and re.search(r"\bmodule\s*\{", mask_hcl_source(content, mask_literals=True)):
                needs_init = True

        if not skip_init and not needs_init and not (copy_root / ".terraform" / "modules" / "modules.json").is_file():
            for tf_p in copy_root.glob("*.tf"):
                try:
                    if re.search(r'\bmodule\s+"', mask_hcl_source(tf_p.read_text(encoding="utf-8", errors="ignore"))):
                        needs_init = True
                        break
                except OSError:
                    pass
            if not needs_init:
                for tfj_p in copy_root.glob("*.tf.json"):
                    try:
                        obj = json.loads(tfj_p.read_text(encoding="utf-8", errors="ignore"))
                        if isinstance(obj, dict) and obj.get("module"):
                            needs_init = True
                            break
                    except (OSError, ValueError):
                        pass

        run_env = {
            **base_env,
            "TMPDIR": ".pt",
            "HOME": str(copy_root / ".tfh"),
            "TF_CLI_CONFIG_FILE": str(copy_root / ".tfh" / "empty.tofurc"),
            "TF_IN_AUTOMATION": "1",
            "CHECKPOINT_DISABLE": "1",
        }
        tf_dir = str(Path(os.path.abspath(tf_bin)).parent)
        cur_path = str(run_env.get("PATH") or os.environ.get("PATH") or "/usr/bin:/bin")
        if tf_dir not in cur_path.split(os.pathsep):
            run_env["PATH"] = f"{tf_dir}{os.pathsep}{cur_path}"

        def _do_init() -> dict[str, Any]:
            init_argv = [tf_bin, "init", "-backend=false", "-test-directory=.nanolize_diff_tftest", "-no-color"]
            if (copy_root / ".terraform" / "providers").is_dir():
                init_argv.insert(3, "-plugin-dir=.terraform/providers")
            return da._run_in_diff_sandbox(
                copy_root, init_argv, name="diff-terraform-init", env=run_env,
                timeout=90, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs, manifest=manifest,
            )

        if needs_init:
            init_res = _do_init()
            if init_res.get("timed_out"):
                return init_res

        filter_args = [f"-filter=.nanolize_diff_tftest/{fname}" for fname in sorted(probe_files)]
        test_argv = [tf_bin, "test", "-test-directory=.nanolize_diff_tftest", *filter_args, "-no-color", "-json"]
        res = da._run_in_diff_sandbox(
            copy_root, test_argv, name="diff-terraform-probe", env=run_env,
            timeout=120, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs, manifest=manifest,
        )
        raw_out = str(res.get("stdout") or "") + "\n" + str(res.get("stderr") or "")
        if (
            not res.get("timed_out")
            and res.get("exit_code") != 0
            and not needs_init
            and ("Module not installed" in raw_out or ("provider" in raw_out.lower() and "init" in raw_out.lower()))
        ):
            init_res = _do_init()
            if not init_res.get("timed_out") and init_res.get("exit_code") == 0:
                res = da._run_in_diff_sandbox(
                    copy_root, test_argv, name="diff-terraform-probe", env=run_env,
                    timeout=120, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs, manifest=manifest,
                )
        return res

    def _record_oracle_snapshot(
        self,
        tree_root: Path,
        copy_root: Path,
        test_code: str,
        *,
        has_ro_macros: bool,
        ef_items_pre: list[dict[str, str]],
        ref_snapshot_out: Path | None,
        plan: dict,
        policy: dict,
        deadline: float | None,
        dependency_dirs: Any,
        manifest: Any,
    ) -> list[dict[str, Any]] | None:
        steps_out: list[dict[str, Any]] = []
        if has_ro_macros:
            rec_probe, ro_items = compile_hcl_probe(test_code, "record")
            rec_res = self._execute_tofu_in_copy(
                tree_root, copy_root, {"probe.tftest.hcl": rec_probe},
                plan=plan, policy=policy, deadline=deadline,
                dependency_dirs=dependency_dirs, manifest=manifest, skip_init=True,
            )
            rec_raw = str(rec_res.get("stdout") or "") + "\n" + str(rec_res.get("stderr") or "")
            captured_b64 = {int(m.group(1)): m.group(2) for m in _RO_RECORD_DIAG_RE.finditer(rec_raw)}
            if len(captured_b64) != len(ro_items):
                return None
            for idx_i, it in enumerate(ro_items):
                b64_val = captured_b64[idx_i]
                steps_out.append({
                    "idx": idx_i,
                    "kind": "state",
                    "label": it["label"],
                    "b64": b64_val,
                    "json": base64.b64decode(b64_val).decode("utf-8", errors="replace"),
                })
        for ef_it in ef_items_pre:
            steps_out.append({
                "idx": len(steps_out),
                "kind": "expect_failures",
                "label": ef_it["run_name"],
                "targets": ef_it["targets"],
            })
        if ref_snapshot_out is not None:
            Path(ref_snapshot_out).parent.mkdir(parents=True, exist_ok=True)
            Path(ref_snapshot_out).write_text(
                json.dumps({"language": TERRAFORM, "steps": steps_out}, ensure_ascii=False),
                encoding="utf-8",
            )
        return steps_out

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
        ref_mode: str | None = "off",
        ref_snapshot_in: Path | None = None,
        ref_snapshot_out: Path | None = None,
    ) -> dict:
        from . import differential_testing as dt

        eff_ref_mode = ref_mode or "off"
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        ro_items_pre = _iter_ro_macros_and_tagged_asserts(test_code)
        ef_items_pre = _iter_hcl_expect_failure_runs(test_code)
        has_ro_macros = bool(ro_items_pre)
        snap_in_data: dict[str, Any] | None = None
        if eff_ref_mode == "verify" and ref_snapshot_in is not None and Path(ref_snapshot_in).is_file():
            try:
                snap_in_data = json.loads(Path(ref_snapshot_in).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                snap_in_data = None

        exec_mode = (
            "passthrough"
            if (eff_ref_mode in ("off", "passthrough", "record") and has_ro_macros)
            else ("verify" if (eff_ref_mode == "verify" and has_ro_macros) else "off")
        )
        compiled_probe = compile_hcl_probe(test_code, exec_mode, snapshot=snap_in_data)[0] if exec_mode != "off" else test_code

        tmp_base, copy_root = dt._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            res = self._execute_tofu_in_copy(
                tree_root, copy_root, {"probe.tftest.hcl": compiled_probe},
                plan=plan, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs, manifest=manifest,
            )
            if res.get("timed_out"):
                return {
                    "exit_code": -1, "timed_out": True, "total": 0, "passed": 0, "failed": 0, "skipped": 0,
                    "passed_names": [], "failed_names": [], "skipped_names": [], "error_types": ["Timeout"],
                }
            rc = res.get("exit_code")
            if rc == 127:
                return {
                    "exit_code": 127, "timed_out": False, "total": 0, "passed": 0, "failed": 1, "skipped": 0,
                    "passed_names": [], "failed_names": ["probe"], "skipped_names": [], "error_types": ["BuildFailure"],
                }

            raw_out = str(res.get("stdout") or "") + "\n" + str(res.get("stderr") or "")
            parsed = _parse_tf_test_json_output(
                raw_out,
                candidate_root=tree_root,
                copy_root=copy_root,
                plan=plan,
                probe_files={"probe.tftest.hcl": compiled_probe},
            )
            passed_names, failed_names, skipped_names = parsed["passed_names"], parsed["failed_names"], parsed["skipped_names"]
            error_types = parsed["error_types"]

            if eff_ref_mode == "record" and rc == 0 and passed_names and not failed_names and not skipped_names:
                steps_out = self._record_oracle_snapshot(
                    tree_root, copy_root, test_code,
                    has_ro_macros=has_ro_macros, ef_items_pre=ef_items_pre, ref_snapshot_out=ref_snapshot_out,
                    plan=plan, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs, manifest=manifest,
                )
                if steps_out is None:
                    return {
                        "exit_code": 1, "timed_out": False, "total": len(passed_names), "passed": 0,
                        "failed": max(1, len(passed_names)), "skipped": 0, "passed_names": [],
                        "failed_names": passed_names or ["probe"], "skipped_names": [],
                        "error_types": ["ReferenceMismatchError"],
                    }

            if rc not in (0, None) and not failed_names:
                failed_names = ["probe"]
            if rc not in (0, None) and not error_types:
                error_types = ["PlanError"]

            has_mock_provider = any(
                b["kind"] in _MOCK_OR_OVERRIDE_BLOCK_KINDS for b in iter_top_level_hcl_blocks(test_code)
            )
            insufficient_mock = bool(
                has_mock_provider
                and parsed["mock_format_error"]
                and parsed["failing_ro_step"] is None
                and error_types == ["PlanError"]
            )
            mhints = dt.extract_mismatch_hints_from_output(parsed["diag_text"]) if (failed_names or rc not in (0, None)) else []
            is_plan_only_fail = (error_types == ["PlanError"] and parsed["failing_ro_step"] is None)
            return {
                "exit_code": 0 if (rc == 0 and len(passed_names) > 0 and not failed_names and not skipped_names) else (rc or 1),
                "timed_out": False,
                "total": len(passed_names) + len(failed_names) + len(skipped_names),
                "passed": len(passed_names),
                "failed": len(failed_names),
                "skipped": len(skipped_names),
                "passed_names": passed_names,
                "failed_names": failed_names,
                "skipped_names": skipped_names,
                "error_types": error_types,
                **({"candidate_locations": parsed["candidate_locations"]} if parsed["candidate_locations"] else {}),
                **({"mismatch_hints": mhints} if mhints else {}),
                **({"failing_ro_step": parsed["failing_ro_step"]} if parsed["failing_ro_step"] is not None else {}),
                **({"insufficient_mock_data": True} if insufficient_mock else {}),
                **({"original_outcome_hint": "planned", "candidate_outcome_hint": "failed plan"} if is_plan_only_fail else {}),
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
        from . import differential_testing as dt

        tf_bin, _ = _resolve_authorized_terraform(plan)
        if not tf_bin or not entries:
            return False, {}

        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        probe_files: dict[str, str] = {}
        path_to_id: dict[str, str] = {}
        pre_failed_map: dict[str, dict] = {}
        for idx, (eid, code) in enumerate(entries):
            sub_targets = extract_probe_submodule_targets(code)
            if any(not (Path(tree_root) / st).is_dir() for st in sub_targets):
                pre_failed_map[eid] = {"total": 1, "passed": 0, "failed": 1, "skipped": 0}
                continue
            fname = f"batch_{idx:03d}.tftest.hcl"
            probe_files[fname] = code
            path_to_id[f".nanolize_diff_tftest/{fname}"] = eid
            path_to_id[fname] = eid

        if not probe_files:
            return False, pre_failed_map

        tmp_base, copy_root = dt._make_copy(tree_root, scratch_dir, prepared=prepared)
        try:
            res = self._execute_tofu_in_copy(
                tree_root, copy_root, probe_files,
                plan=plan, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs, manifest=manifest,
            )
            if res.get("timed_out"):
                return True, {}
            raw_out = str(res.get("stdout") or "") + "\n" + str(res.get("stderr") or "")
            parsed = _parse_tf_test_json_output(
                raw_out,
                candidate_root=tree_root,
                copy_root=copy_root,
                plan=plan,
                probe_files=probe_files,
            )
            out_map: dict[str, dict] = dict(pre_failed_map)
            for raw_fpath in sorted(set(parsed["file_runs"]) | set(parsed["file_statuses"])):
                norm_fp = raw_fpath.replace("\\", "/").lstrip("./")
                eid = path_to_id.get(norm_fp) or path_to_id.get(PurePosixPath(norm_fp).name)
                if not eid:
                    continue
                runs = parsed["file_runs"].get(raw_fpath) or {"pass": [], "fail": [], "skip": []}
                p_cnt, f_cnt, s_cnt = len(runs["pass"]), len(runs["fail"]), len(runs["skip"])
                if parsed["file_statuses"].get(raw_fpath, "") in ("fail", "error") and f_cnt == 0:
                    f_cnt = 1
                out_map[eid] = {"total": p_cnt + f_cnt + s_cnt, "passed": p_cnt, "failed": f_cnt, "skipped": s_cnt}
            return False, out_map
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)
