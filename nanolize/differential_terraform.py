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
import posixpath
import re
import shutil
from typing import Any

from . import case_reports, hcl_oracle
from .hcl_oracle import (
    _RO_RECORD_DIAG_RE,
    _decode_recorded_ro_b64,
    compile_hcl_probe,
    compile_standalone_hcl_test,
    enclosing_hcl_symbol_name,
    extract_hcl_module_surface,
    extract_probe_submodule_targets,
    extract_top_attributes as _extract_top_attributes,
    find_hcl_symbol_span,
    find_matching_delim,
    has_nonempty_hcl_expect_failures as _has_nonempty_hcl_expect_failures,
    is_contained_hcl_dir,
    is_terraform_source_path,
    iter_hcl_expect_failure_runs as _iter_hcl_expect_failure_runs,
    iter_ro_macros_and_tagged_asserts as _iter_ro_macros_and_tagged_asserts,
    iter_top_level_hcl_blocks,
    mask_hcl_source,
    mask_hcl_source_checked,
    read_contained_hcl_file,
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


def _reset_scratch_entry(path: Path) -> None:
    """Force-remove any existing symlink, file, or directory (including read-only dirs) at ``path``."""
    if not os.path.lexists(path):
        return
    parent_p = path.parent
    if parent_p.is_dir() and not parent_p.is_symlink() and not os.access(parent_p, os.W_OK):
        os.chmod(parent_p, 0o700)
    if path.is_symlink() or not path.is_dir():
        path.unlink()
    else:
        for cur_d, dirs, _files in os.walk(path, topdown=True, followlinks=False):
            os.chmod(cur_d, 0o700)
            for d in dirs:
                dp = Path(cur_d) / d
                if not dp.is_symlink() and dp.is_dir():
                    os.chmod(dp, 0o700)
        shutil.rmtree(path)
    if os.path.lexists(path):
        raise OSError(f"Failed to remove scratch path: {path}")


def _write_contained_tf_scratch_file(copy_root: Path, target: Path, content: str) -> None:
    """Write ``content`` strictly inside ``copy_root`` using ``O_NOFOLLOW`` with zero symlink traversal."""
    root_p = Path(copy_root)
    if root_p.is_symlink():
        raise OSError(f"Refusing scratch write into symlinked copy_root: {copy_root}")
    root_real = root_p.resolve(strict=True)
    target_abs = Path(os.path.abspath(target))
    root_abs = Path(os.path.abspath(root_p))
    try:
        rel_p = target_abs.relative_to(root_abs)
    except ValueError:
        try:
            rel_p = target_abs.relative_to(root_real)
        except ValueError as exc:
            raise OSError(f"Refusing scratch write outside copy_root: {target}") from exc
    parts = rel_p.parts
    if not parts or any(
        not part
        or "\x00" in part
        or part in (".", "..")
        or os.sep in part
        or (os.altsep and os.altsep in part)
        for part in parts
    ):
        raise OSError(f"Invalid scratch path components: {rel_p}")
    cur = root_real
    for part in parts[:-1]:
        cur = cur / part
        if cur.is_symlink() or (os.path.lexists(cur) and not cur.is_dir()):
            _reset_scratch_entry(cur)
        if not cur.exists():
            cur.mkdir(mode=0o700)
        elif not os.access(cur, os.W_OK):
            os.chmod(cur, 0o700)
        if cur.is_symlink() or not cur.is_dir():
            raise OSError(f"Scratch parent directory is not a real directory: {cur}")
    leaf = cur / parts[-1]
    if os.path.lexists(leaf):
        _reset_scratch_entry(leaf)
    open_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(leaf, open_flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            fd = -1
            fp.write(content)
    finally:
        if fd >= 0:
            os.close(fd)


def extract_hcl_codegraph_symbols(tree_root: Path, rel_path: str) -> list[Any]:
    """Extract ``GraphSymbol`` nodes for `.tf` / `.tf.json` files so Stage B sharding & hotspots align."""
    from . import differential_codegraph as graph

    fp = Path(tree_root) / rel_path
    raw = read_contained_hcl_file(fp, root=Path(tree_root))
    if raw is None:
        return []
    lines = raw.splitlines()
    mod_dir = PurePosixPath(rel_path).parent.as_posix()
    mod_prefix = "" if mod_dir in ("", ".") else f"{mod_dir}:"
    symbols: list[Any] = []

    if rel_path.lower().endswith((".tf.json", ".tofu.json")):
        surf = extract_hcl_module_surface({rel_path: raw})
        for kind, names in (("variable", sorted(surf["variables"])), ("output", sorted(surf["outputs"]))):
            for nm in names:
                qname = f"{mod_prefix}{kind}.{nm}"
                sp = find_hcl_symbol_span(fp, f"{kind}.{nm}", root=Path(tree_root)) or (1, max(1, len(lines)))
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
            sp = find_hcl_symbol_span(fp, rsym, root=Path(tree_root)) or (1, max(1, len(lines)))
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


def _resolve_authorized_terraform_with_allowlist(
    plan: dict | None,
) -> tuple[str | None, dict[str, str], list[str] | None]:
    """Resolve an explicitly authorized ``tofu`` or ``terraform`` executable, its check env, and its ``env_allowlist``.

    Never substitutes ``tofu`` when a check explicitly requested a missing ``terraform`` (or vice versa),
    and only searches ``terragrunt`` sibling / check ``PATH`` directories when ``terragrunt`` is authorized.
    """
    from . import differential_adapters as da

    manifest = plan.get("manifest") if isinstance(plan, dict) else None
    checks = manifest.get("checks") if isinstance(manifest, dict) else None
    if not isinstance(checks, list):
        return None, {}, None
    for chk in checks:
        if not isinstance(chk, dict):
            continue
        cmd_tok, clean_env, ign_inh, unset_k = da._extract_check_command_env_and_restrictions(chk)
        if not cmd_tok:
            continue
        chk_allow = da._extract_chk_env_allowlist(chk, ignore_inherited=ign_inh, unset_keys=unset_k)
        cmd_base = Path(cmd_tok).name.lower()
        if cmd_base in ("tofu", "terraform"):
            resolved = da._resolve_existing_authorized_cmd(cmd_tok, clean_env, env_allowlist=chk_allow)
            if resolved is not None:
                return resolved, clean_env, chk_allow
            continue
        if cmd_base == "terragrunt":
            resolved_tg = da._resolve_existing_authorized_cmd(cmd_tok, clean_env, env_allowlist=chk_allow)
            search_dirs: list[Path] = []
            if resolved_tg is not None:
                tg_p = Path(resolved_tg)
                if tg_p.is_absolute() and tg_p.parent.is_dir():
                    search_dirs.append(tg_p.parent)
            if "PATH" in clean_env:
                for pdir in str(clean_env["PATH"]).split(os.pathsep):
                    if pdir and os.path.isabs(pdir) and Path(pdir).is_dir():
                        search_dirs.append(Path(pdir))
            for nm in ("tofu", "terraform"):
                for sdir in search_dirs:
                    cand = sdir / nm
                    if cand.is_file() and os.access(cand, os.X_OK):
                        return str(cand), clean_env, chk_allow
    return None, {}, None


def _resolve_authorized_terraform(plan: dict | None) -> tuple[str | None, dict[str, str]]:
    exe, env, _ = _resolve_authorized_terraform_with_allowlist(plan)
    return exe, env


_ORIG_RESOLVE_AUTHORIZED_TERRAFORM = _resolve_authorized_terraform


def _stage_validated_local_modules_index(src_root: Path, dst_root: Path) -> None:
    """Write a sanitized `.terraform/modules/modules.json` iff every indexed module & source resolves strictly inside ``dst_root``."""
    src_p, dst_p = Path(src_root), Path(dst_root)
    src_idx = src_p / ".terraform" / "modules" / "modules.json"
    dst_tf = dst_p / ".terraform"
    dst_mods = dst_tf / "modules"
    dst_idx = dst_mods / "modules.json"
    if dst_tf.is_symlink() or dst_mods.is_symlink() or os.path.lexists(dst_idx):
        return
    raw_idx = read_contained_hcl_file(src_idx, root=src_p, max_bytes=1024 * 1024)
    if raw_idx is None or hcl_oracle._json_exceeds_max_depth(raw_idx):
        return
    try:
        payload = json.loads(raw_idx)
    except (ValueError, RecursionError):
        return
    if not isinstance(payload, dict) or set(payload.keys()) != {"Modules"}:
        return
    modules = payload.get("Modules")
    if not isinstance(modules, list):
        return
    try:
        dst_real = dst_p.resolve(strict=True)
    except (OSError, RuntimeError):
        return

    allowed_entry_keys = {"key", "source", "dir", "version"}
    dir_by_key: dict[str, Path] = {"": dst_real}
    validated_entries: list[tuple[str, str, str, str | None, Path]] = []
    for entry in modules:
        if not isinstance(entry, dict):
            return
        lower_map: dict[str, Any] = {}
        for k_raw, v_raw in entry.items():
            if not isinstance(k_raw, str):
                return
            kl = k_raw.lower()
            if kl not in allowed_entry_keys or kl in lower_map:
                return
            lower_map[kl] = v_raw
        key = lower_map.get("key", "")
        local_dir = lower_map.get("dir")
        origin_src = lower_map.get("source", "")
        version_val = lower_map.get("version")
        def _has_bad_str(val: Any) -> bool:
            return not isinstance(val, str) or "\x00" in val or any(0xD800 <= ord(c) <= 0xDFFF for c in val)

        if (
            _has_bad_str(key)
            or _has_bad_str(local_dir)
            or _has_bad_str(origin_src)
            or (version_val is not None and _has_bad_str(version_val))
        ):
            return
        if "\\" in local_dir or Path(local_dir).is_absolute() or local_dir.startswith("/") or not is_contained_hcl_dir(dst_p, local_dir):
            return
        target = (dst_real / local_dir).resolve()
        if not target.is_relative_to(dst_real) or not target.is_dir():
            return
        dir_by_key[key] = target
        validated_entries.append((key, origin_src, local_dir, version_val, target))

    sanitized_modules: list[dict[str, str]] = []
    for key, origin_src, local_dir, version_val, target in validated_entries:
        if not origin_src:
            if key != "" or target != dst_real:
                return
        else:
            if "\\" in origin_src or not origin_src.startswith(("./", "../")):
                return
            parent_key = key.rsplit(".", 1)[0] if "." in key else ""
            if parent_key not in dir_by_key:
                return
            caller_dir = dir_by_key[parent_key]
            caller_rel = "." if caller_dir == dst_real else caller_dir.relative_to(dst_real).as_posix()
            raw_joined_idx = origin_src if caller_rel == "." else f"{caller_rel}/{origin_src}"
            resolved_rel_idx = hcl_oracle.resolve_contained_hcl_dir(dst_p, raw_joined_idx)
            if resolved_rel_idx is None:
                return
            try:
                src_resolved = (caller_dir / origin_src).resolve(strict=True)
            except (OSError, RuntimeError, ValueError):
                return
            expected_target = dst_real if resolved_rel_idx == "." else (dst_real / resolved_rel_idx).resolve(strict=True)
            if not src_resolved.is_relative_to(dst_real) or src_resolved != target or expected_target != target:
                return
        norm_rel_dir = "." if target == dst_real else target.relative_to(dst_real).as_posix()
        clean_item: dict[str, str] = {"Key": key, "Source": origin_src, "Dir": norm_rel_dir}
        if version_val:
            clean_item["Version"] = version_val
        sanitized_modules.append(clean_item)

    try:
        _write_contained_tf_scratch_file(
            dst_p,
            dst_idx,
            json.dumps({"Modules": sanitized_modules}, ensure_ascii=True),
        )
    except (OSError, UnicodeError, ValueError):
        return


def _copy_contained_provider_tree(src_prov: Path, dst_prov: Path) -> None:
    """Copy regular provider files and strictly internal relative symlinks without hardlinking caller assets."""
    src_prov_real = src_prov.resolve(strict=True)
    for cur_dir, dirs, files in os.walk(src_prov_real, followlinks=False):
        cur_p = Path(cur_dir)
        rel_dir = cur_p.relative_to(src_prov_real)
        kept_dirs: list[str] = []
        for d in dirs:
            dp = cur_p / d
            if dp.is_symlink():
                try:
                    link_txt = os.readlink(dp)
                    resolved_d = dp.resolve(strict=True)
                    if not os.path.isabs(link_txt) and resolved_d.is_relative_to(src_prov_real):
                        target_d = dst_prov / rel_dir / d
                        target_d.parent.mkdir(parents=True, exist_ok=True)
                        if not os.path.lexists(target_d):
                            rel_in_prov = resolved_d.relative_to(src_prov_real)
                            safe_rel = os.path.relpath(dst_prov / rel_in_prov, target_d.parent)
                            os.symlink(safe_rel, target_d)
                except (OSError, RuntimeError):
                    pass
                continue
            kept_dirs.append(d)
        dirs[:] = kept_dirs
        out_dir = dst_prov / rel_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        for fn in files:
            sp = cur_p / fn
            dp_out = out_dir / fn
            if os.path.lexists(dp_out):
                continue
            if sp.is_symlink():
                try:
                    link_txt = os.readlink(sp)
                    resolved_f = sp.resolve(strict=True)
                    if not os.path.isabs(link_txt) and resolved_f.is_relative_to(src_prov_real):
                        rel_in_prov = resolved_f.relative_to(src_prov_real)
                        safe_rel = os.path.relpath(dst_prov / rel_in_prov, dp_out.parent)
                        os.symlink(safe_rel, dp_out)
                except (OSError, RuntimeError):
                    pass
                continue
            if sp.is_file():
                shutil.copy2(sp, dp_out)


def stage_terraform_providers(src_root: Path, dst_root: Path) -> None:
    """Stage offline provider binaries, lockfile, and validated purely-local module index onto ``dst_root``."""
    src_p, dst_p = Path(src_root), Path(dst_root)
    if src_p.is_symlink() or dst_p.is_symlink():
        return
    try:
        src_real = src_p.resolve(strict=True)
    except (OSError, RuntimeError):
        return
    dst_tf = dst_p / ".terraform"
    if dst_tf.is_symlink() or (os.path.lexists(dst_tf) and not dst_tf.is_dir()):
        _reset_scratch_entry(dst_tf)

    src_tf = src_p / ".terraform"
    src_prov = src_tf / "providers"
    dst_prov = dst_tf / "providers"
    if dst_prov.is_symlink() or (os.path.lexists(dst_prov) and not dst_prov.is_dir()):
        _reset_scratch_entry(dst_prov)
    if (
        not src_tf.is_symlink()
        and src_prov.is_dir()
        and not src_prov.is_symlink()
        and src_prov.resolve().is_relative_to(src_real)
        and not dst_prov.is_dir()
    ):
        dst_prov.mkdir(parents=True, exist_ok=True)
        _copy_contained_provider_tree(src_prov, dst_prov)

    src_lock = src_p / ".terraform.lock.hcl"
    dst_lock = dst_p / ".terraform.lock.hcl"
    raw_lock = read_contained_hcl_file(src_lock, root=src_p, max_bytes=4 * 1024 * 1024)
    if raw_lock is not None and not os.path.lexists(dst_lock):
        dst_lock.write_text(raw_lock, encoding="utf-8")
    _stage_validated_local_modules_index(src_p, dst_p)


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
    output_truncated: bool = False,
    exit_code: int | None = None,
) -> dict[str, Any]:
    """Normalize `tofu/terraform test -json` events via `case_reports.iter_terraform_test_events`."""
    from . import differential_testing as dt

    passed_names: list[str] = []
    failed_names: list[str] = []
    skipped_names: list[str] = []
    file_statuses: dict[str, str] = {}
    file_runs: dict[str, dict[str, list[str]]] = {}
    abstract_runs_by_file: dict[str, list[str]] = {}
    summary_status: str | None = None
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
        if etype == "test_abstract" and isinstance(ev.get("test_abstract"), dict):
            for fpath_raw, runs_raw in ev["test_abstract"].items():
                if not isinstance(fpath_raw, str) or not fpath_raw:
                    continue
                norm_abs_p = fpath_raw.replace("\\", "/")
                bucket_abs = abstract_runs_by_file.setdefault(norm_abs_p, [])
                if runs_raw is None:
                    continue
                if isinstance(runs_raw, list):
                    for rn in runs_raw:
                        if isinstance(rn, str) and rn and rn not in bucket_abs:
                            bucket_abs.append(rn)
                else:
                    synth_rn = PurePosixPath(norm_abs_p).name or "probe"
                    failed_names.append(synth_rn)
                    file_runs.setdefault(norm_abs_p, {"pass": [], "fail": [], "skip": []})["fail"].append(synth_rn)
        elif etype == "test_file" and isinstance(ev.get("test_file"), dict):
            fpath = str(ev["test_file"].get("path") or "").replace("\\", "/")
            if fpath:
                file_statuses[fpath] = str(ev["test_file"].get("status") or "")
        elif etype == "test_run" and isinstance(ev.get("test_run"), dict):
            tr = ev["test_run"]
            rname = str(tr.get("run") or "")
            fpath = str(tr.get("path") or "").replace("\\", "/")
            status = str(tr.get("status") or "")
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
        elif etype == "test_summary" and isinstance(ev.get("test_summary"), dict):
            st_s = ev["test_summary"].get("status")
            if isinstance(st_s, str) and st_s:
                summary_status = st_s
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

    if not (output_truncated and exit_code in (0, None)):
        for abs_fpath, expected_runs in abstract_runs_by_file.items():
            bucket = file_runs.setdefault(abs_fpath, {"pass": [], "fail": [], "skip": []})
            finished = set(bucket["pass"]) | set(bucket["fail"]) | set(bucket["skip"])
            for exp_rn in expected_runs:
                if exp_rn not in finished:
                    failed_names.append(exp_rn)
                    bucket["fail"].append(exp_rn)
                    if "PlanError" not in error_types:
                        error_types.append("PlanError")
    for fpath_k, f_st in file_statuses.items():
        if f_st in ("fail", "error"):
            bucket = file_runs.setdefault(fpath_k, {"pass": [], "fail": [], "skip": []})
            if not bucket["fail"]:
                synth_f = PurePosixPath(fpath_k).name or "probe"
                failed_names.append(synth_f)
                bucket["fail"].append(synth_f)
                if "PlanError" not in error_types:
                    error_types.append("PlanError")
    if summary_status in ("fail", "error") and not failed_names:
        failed_names.append("probe")
        if "PlanError" not in error_types:
            error_types.append("PlanError")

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
    rem_run = list(rb["masked_body"])
    for sb in sub_blks:
        for k_r in range(sb["start_offset"], sb["close_brace"] + 1):
            if rem_run[k_r] != "\n":
                rem_run[k_r] = " "
    if re.search(r"\bmodule\b(?!\s*\.)", "".join(rem_run)):
        reasons.append("unparsed_module_block")
    if not (
        uses_hcl_ref_oracle(r_slice)
        or any(sb["kind"] == "assert" for sb in sub_blks)
        or _has_nonempty_hcl_expect_failures(r_attrs.get("expect_failures", ""))
    ):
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
    if twin_oracle_mode == "off" and _iter_ro_macros_and_tagged_asserts(r_slice):
        reasons.append("forbidden_import:ref_oracle")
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
        kept_files = set(da._plan_kept_files(plan))
        if kept_files:
            try:
                from . import capabilities, differential_testing
                for rel_c in capabilities.carried_paths(plan, measured=True):
                    nf = differential_testing._normalize_plan_rel(rel_c)
                    if nf:
                        kept_files.add(nf)
                kept_files.update(differential_testing._verifier_readonly_files(plan))
            except Exception:
                pass
            if isinstance(plan, dict):
                for rel_c in (plan.get("carried") or ()):
                    if isinstance(rel_c, str) and rel_c:
                        kept_files.add(PurePosixPath(rel_c).as_posix())

        def _collect_tf_by_dir(root: Path, filter_kept: bool) -> dict[str, dict[str, str]]:
            by_dir: dict[str, dict[str, str]] = {}
            for rel in da._walk_repo_files(root, da._COMMON_WALK_SKIP_DIRS, exts={".tf", ".tofu", ".json"}):
                if not is_terraform_source_path(rel):
                    continue
                if filter_kept:
                    if kept_files:
                        if rel not in kept_files:
                            continue
                    elif repository.in_test_directory(rel):
                        continue
                raw_txt = read_contained_hcl_file(root / rel, root=root)
                if raw_txt is not None:
                    mod_dir = PurePosixPath(rel).parent.as_posix()
                    by_dir.setdefault(mod_dir, {})[rel] = raw_txt
            return by_dir

        orig_by_dir = _collect_tf_by_dir(orig_root, filter_kept=True)
        cand_by_dir = _collect_tf_by_dir(cand_root, filter_kept=False)
        tf_exe, _ = _resolve_authorized_terraform(plan)
        tf_exe_name = Path(tf_exe).name.lower() if tf_exe else ""

        seen_missing_mods: set[str] = set()
        seen_missing_syms: set[str] = set()
        seen_narrowed: set[str] = set()
        seen_branches: set[str] = set()

        for mod_dir, orig_sources in sorted(orig_by_dir.items()):
            mod_label = "root" if mod_dir in ("", ".") else mod_dir
            mod_prefix = "" if mod_dir in ("", ".") else f"{mod_dir}:"
            sample_rel = next(iter(orig_sources))
            cap_id = f2cap.get(sample_rel, default_cap)
            cand_sources = cand_by_dir.get(mod_dir)
            if not cand_sources:
                diff["missing_public_modules"].append({"module": mod_label, "relpath": sample_rel, "capability": cap_id})
                continue

            has_tf_orig = any(r.lower().endswith((".tf", ".tf.json")) for r in orig_sources)
            has_tofu_any = any(r.lower().endswith((".tofu", ".tofu.json")) for r in (*orig_sources, *cand_sources))
            if tf_exe_name.startswith("tofu"):
                flavors = ("opentofu",)
            elif tf_exe_name.startswith("terraform"):
                flavors = ("terraform",) if has_tf_orig else ("opentofu",)
            elif has_tf_orig and has_tofu_any:
                flavors = ("opentofu", "terraform")
            else:
                flavors = ("opentofu",)

            rep_cand_rel = sorted(cand_sources)[0]
            for flv in flavors:
                o_surf = extract_hcl_module_surface(orig_sources, flavor=flv)
                c_surf = extract_hcl_module_surface(cand_sources, flavor=flv)

                for alias in sorted(o_surf["provider_aliases"] - c_surf["provider_aliases"]):
                    mod_key = f"{mod_prefix}provider.{alias}"
                    if mod_key not in seen_missing_mods:
                        seen_missing_mods.add(mod_key)
                        diff["missing_public_modules"].append({
                            "module": mod_key,
                            "relpath": rep_cand_rel,
                            "capability": cap_id,
                        })

                for vname, o_var in sorted(o_surf["variables"].items()):
                    bare_sym = f"variable.{vname}"
                    qual_sym = f"{mod_prefix}{bare_sym}"
                    c_var = c_surf["variables"].get(vname)
                    if c_var is None:
                        if qual_sym not in seen_missing_syms:
                            seen_missing_syms.add(qual_sym)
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
                    if reasons and qual_sym not in seen_narrowed:
                        seen_narrowed.add(qual_sym)
                        diff["narrowed_signatures"].append({
                            "module": mod_label, "symbol": bare_sym, "qualified": qual_sym,
                            "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id), "detail": "; ".join(reasons),
                        })
                    if c_var["validations"] < o_var["validations"] and qual_sym not in seen_branches:
                        seen_branches.add(qual_sym)
                        diff["branch_reductions"].append({
                            "module": mod_label, "symbol": bare_sym, "qualified": qual_sym, "granularity": "function",
                            "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id),
                            "original_branches": o_var["validations"], "candidate_branches": c_var["validations"],
                        })

                for vname, c_var in sorted(c_surf["variables"].items()):
                    if vname in o_surf["variables"] or c_var["has_default"]:
                        continue
                    bare_sym = f"variable.{vname}"
                    qual_sym = f"{mod_prefix}{bare_sym}"
                    if qual_sym not in seen_narrowed:
                        seen_narrowed.add(qual_sym)
                        c_rel = c_var["relpath"]
                        diff["narrowed_signatures"].append({
                            "module": mod_label,
                            "symbol": bare_sym,
                            "qualified": qual_sym,
                            "relpath": c_rel,
                            "capability": f2cap.get(c_rel, cap_id),
                            "detail": "candidate added required variable without default value",
                        })

                for oname, o_out in sorted(o_surf["outputs"].items()):
                    bare_sym = f"output.{oname}"
                    qual_sym = f"{mod_prefix}{bare_sym}"
                    c_out = c_surf["outputs"].get(oname)
                    if c_out is None:
                        if qual_sym not in seen_missing_syms:
                            seen_missing_syms.add(qual_sym)
                            diff["missing_public_symbols"].append({
                                "module": mod_label, "symbol": qual_sym, "qualified": qual_sym,
                                "relpath": rep_cand_rel, "capability": cap_id,
                            })
                        continue
                    c_rel = c_out["relpath"]
                    if o_out["sensitive"] != c_out["sensitive"] and qual_sym not in seen_narrowed:
                        seen_narrowed.add(qual_sym)
                        diff["narrowed_signatures"].append({
                            "module": mod_label, "symbol": bare_sym, "qualified": qual_sym,
                            "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id),
                            "detail": "output sensitive contract changed",
                        })
                    if o_out["branches"] > c_out["branches"] and qual_sym not in seen_branches:
                        seen_branches.add(qual_sym)
                        diff["branch_reductions"].append({
                            "module": mod_label, "symbol": bare_sym, "qualified": qual_sym, "granularity": "function",
                            "relpath": c_rel, "capability": f2cap.get(c_rel, cap_id),
                            "original_branches": o_out["branches"], "candidate_branches": c_out["branches"],
                        })

                for rsym, o_res in sorted(o_surf["resources"].items()):
                    c_res = c_surf["resources"].get(rsym)
                    qual_rsym = f"{mod_prefix}{rsym}"
                    if c_res is not None and o_res["branches"] > c_res["branches"] and qual_rsym not in seen_branches:
                        seen_branches.add(qual_rsym)
                        c_rel = c_res["relpath"]
                        diff["branch_reductions"].append({
                            "module": mod_label, "symbol": rsym, "qualified": qual_rsym,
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

    def _has_unconfined_root_module_sources(self, copy_root: Path, *, flavor: str = "opentofu") -> bool:
        """Return True if ``copy_root`` or any reachable local child module contains unconfined/unreadable config."""
        err, _ = hcl_oracle.validate_contained_terraform_module_tree(copy_root, (".",), flavor=flavor)
        return err is not None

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

        if _resolve_authorized_terraform is _ORIG_RESOLVE_AUTHORIZED_TERRAFORM:
            eff_plan = (
                plan
                if (isinstance(plan, dict) and isinstance(plan.get("manifest"), dict))
                else ({**(plan if isinstance(plan, dict) else {}), "manifest": manifest} if isinstance(manifest, dict) else plan)
            )
            tf_bin, base_env, chk_allowlist = _resolve_authorized_terraform_with_allowlist(eff_plan)
        else:
            tf_bin, base_env = _resolve_authorized_terraform(plan)
            chk_allowlist = (
                da._find_manifest_env_allowlist(
                    manifest,
                    ("tofu", "terraform", "terragrunt"),
                    resolved_executable=tf_bin,
                    primary_names=("tofu", "terraform"),
                )
                if tf_bin
                else None
            )
        if not tf_bin:
            return {"no_template": True, "timed_out": False, "exit_code": -1, "stdout": "", "stderr": "terraform/tofu not authorized or not found"}
        tf_flavor = hcl_oracle._hcl_flavor_for_executable(tf_bin)

        tdir = copy_root / ".nanolize_diff_tftest"
        pt_dir = copy_root / ".pt"
        tfh_dir = copy_root / ".tfh"
        try:
            for scratch_p in (tdir, pt_dir, tfh_dir, copy_root / ".terraform", copy_root / ".terragrunt-cache"):
                _reset_scratch_entry(scratch_p)
            # Remove any pre-existing `.tftest.*` / `.tofutest.*` / `.tfmock.*` / `.tofumock.*` files from `copy_root`
            # because `terraform/tofu init` and `test` always auto-discover root-level `*.tftest.hcl` alongside `-test-directory`.
            for cur_d, dirs, files in os.walk(copy_root, followlinks=False):
                dirs[:] = [
                    d for d in dirs
                    if d not in (".terraform", ".terragrunt-cache", ".git", ".nanolize_diff_tftest", ".pt", ".tfh")
                    and not (Path(cur_d) / d).is_symlink()
                ]
                cur_p = Path(cur_d)
                for fn in files:
                    if fn.lower().endswith(hcl_oracle._TF_TEST_AND_MOCK_SUFFIXES):
                        _reset_scratch_entry(cur_p / fn)
        except OSError as exc:
            return {"timed_out": False, "exit_code": 1, "stdout": "", "stderr": f"Error: failed to clean scratch directory: {exc}"}

        # Stage provider binaries ONLY from sealed/trusted `dependency_dirs` whose declared relative path
        # targets `.terraform/providers` (or root/`.`/``.terraform``), never unrelated dirs like `node_modules`.
        if isinstance(dependency_dirs, (list, tuple)):
            exact_prov_roots: list[Path] = []
            fallback_prov_roots: list[Path] = []
            for entry in dependency_dirs:
                if isinstance(entry, dict):
                    raw_rel = entry.get("path")
                    abs_d = entry.get("directory")
                elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
                    raw_rel, abs_d = entry[0], entry[1]
                else:
                    continue
                norm_rel = ""
                if isinstance(raw_rel, str) and raw_rel.strip():
                    norm_rel = posixpath.normpath(raw_rel.strip().replace("\\", "/"))
                    if norm_rel not in (".", ".terraform", ".terraform/providers"):
                        continue
                elif raw_rel is not None and not isinstance(raw_rel, str):
                    continue
                if not isinstance(abs_d, str) or not Path(abs_d).is_dir() or Path(abs_d).is_symlink():
                    continue
                p_obj = Path(abs_d)
                if p_obj.name == "providers" and p_obj.parent.name == ".terraform" and not p_obj.parent.is_symlink():
                    (exact_prov_roots if norm_rel in ("", ".terraform/providers") else fallback_prov_roots).append(
                        p_obj.parent.parent
                    )
                    continue
                cand_p = p_obj / "providers" if p_obj.name == ".terraform" else p_obj / ".terraform" / "providers"
                if cand_p.is_dir() and not cand_p.is_symlink() and not cand_p.parent.is_symlink():
                    (exact_prov_roots if norm_rel == ".terraform/providers" else fallback_prov_roots).append(
                        cand_p.parent.parent
                    )
            chosen_prov_roots = exact_prov_roots or fallback_prov_roots
            if chosen_prov_roots:
                stage_terraform_providers(chosen_prov_roots[0], copy_root)
        _stage_validated_local_modules_index(tree_root, copy_root)

        probe_subdirs = ["."]
        needs_init = False
        for fname, content in sorted(probe_files.items()):
            for sub_t in extract_probe_submodule_targets(content):
                if not is_contained_hcl_dir(copy_root, sub_t):
                    return {"timed_out": False, "exit_code": 1, "stdout": "", "stderr": f"Error: submodule {sub_t} is missing or unconfined"}
                if sub_t not in probe_subdirs:
                    probe_subdirs.append(sub_t)
            if not skip_init and re.search(r"\bmodule\s*\{", mask_hcl_source(content, mask_literals=True)):
                needs_init = True

        tree_err, saw_any_module = hcl_oracle.validate_contained_terraform_module_tree(
            copy_root,
            probe_subdirs,
            flavor=tf_flavor,
        )
        if tree_err is not None:
            return {"timed_out": False, "exit_code": 1, "stdout": "", "stderr": f"Error: {tree_err}"}

        try:
            tdir.mkdir(mode=0o700, parents=True, exist_ok=True)
            pt_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            empty_plug_dir = tfh_dir / "empty-plugins"
            empty_plug_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            prov_dir = copy_root / ".terraform" / "providers"
            has_prov = prov_dir.is_dir() and not prov_dir.is_symlink()
            mirror_abs = prov_dir.resolve() if has_prov else empty_plug_dir.resolve()
            plugin_rel = ".terraform/providers" if has_prov else ".tfh/empty-plugins"
            _write_contained_tf_scratch_file(
                copy_root,
                tfh_dir / "empty.tofurc",
                f"provider_installation {{\n  filesystem_mirror {{\n    path = {json.dumps(str(mirror_abs))}\n  }}\n}}\n",
            )
            for fname, content in sorted(probe_files.items()):
                _write_contained_tf_scratch_file(copy_root, tdir / fname, content)
        except OSError as exc:
            return {"timed_out": False, "exit_code": 1, "stdout": "", "stderr": f"Error: scratch staging failed: {exc}"}

        if not skip_init and not needs_init and saw_any_module and not (copy_root / ".terraform" / "modules" / "modules.json").is_file():
            needs_init = True

        from . import workflow as _wf

        sanitized_base_env = {
            k: v
            for k, v in base_env.items()
            if not k.upper().startswith(("TF_DATA_DIR", "TF_CLI_ARGS", "TF_CLI_CONFIG_FILE", "TF_PLUGIN_CACHE"))
        }
        run_env = {
            **sanitized_base_env,
            "TMPDIR": ".pt",
            "HOME": str(tfh_dir),
            "TF_DATA_DIR": ".terraform",
            "TF_CLI_CONFIG_FILE": str(tfh_dir / "empty.tofurc"),
            "TF_PLUGIN_CACHE_DIR": "",
            "TF_PLUGIN_CACHE_MAY_BREAK_DEPENDENCY_LOCK_FILE": "",
            "TF_CLI_ARGS": "",
            "TF_CLI_ARGS_init": "",
            "TF_CLI_ARGS_test": "",
            "TF_CLI_ARGS_plan": "",
            "TF_CLI_ARGS_apply": "",
            "TF_IN_AUTOMATION": "1",
            "CHECKPOINT_DISABLE": "1",
        }
        from . import runtime_guard

        tf_dir = str(Path(os.path.abspath(tf_bin)).parent)
        inh_env = runtime_guard.inherited()
        if "PATH" in run_env:
            cur_path = str(run_env["PATH"])
        elif chk_allowlist is not None and "PATH" not in chk_allowlist:
            cur_path = ""
        else:
            cur_path = str(inh_env["PATH"]) if "PATH" in inh_env else os.defpath
        tf_path_parts = [p for p in cur_path.split(os.pathsep) if p]
        if tf_dir not in tf_path_parts:
            run_env["PATH"] = os.pathsep.join([tf_dir, *tf_path_parts])
        elif tf_path_parts:
            run_env["PATH"] = os.pathsep.join(tf_path_parts)
        else:
            run_env["PATH"] = tf_dir

        base_allow = chk_allowlist if chk_allowlist is not None else list(_wf.SYSTEM_ENVIRONMENT)
        tf_allowlist = [
            k for k in base_allow
            if isinstance(k, str)
            and not k.upper().startswith(("TF_DATA_DIR", "TF_CLI_ARGS", "TF_CLI_CONFIG_FILE", "TF_PLUGIN_CACHE"))
        ]

        def _do_init() -> dict[str, Any]:
            init_argv = [
                tf_bin, "init", "-backend=false", f"-plugin-dir={plugin_rel}",
                "-test-directory=.nanolize_diff_tftest", "-no-color",
            ]
            return da._run_in_diff_sandbox(
                copy_root, init_argv, name="diff-terraform-init", env=run_env,
                timeout=90, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs,
                manifest=manifest, env_allowlist=tf_allowlist,
            )

        if needs_init:
            init_res = _do_init()
            if da._is_sandbox_timed_out(init_res):
                return init_res

        filter_args = [f"-filter=.nanolize_diff_tftest/{fname}" for fname in sorted(probe_files)]
        test_argv = [tf_bin, "test", "-test-directory=.nanolize_diff_tftest", *filter_args, "-no-color", "-json"]
        res = da._run_in_diff_sandbox(
            copy_root, test_argv, name="diff-terraform-probe", env=run_env,
            timeout=120, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs,
            manifest=manifest, env_allowlist=tf_allowlist,
        )
        raw_out = str(res.get("stdout") or "") + "\n" + str(res.get("stderr") or "")
        if (
            not da._is_sandbox_timed_out(res)
            and res.get("exit_code") != 0
            and not needs_init
            and ("Module not installed" in raw_out or ("provider" in raw_out.lower() and "init" in raw_out.lower()))
        ):
            init_res = _do_init()
            if da._is_sandbox_timed_out(init_res):
                return init_res
            if init_res.get("exit_code") == 0:
                res = da._run_in_diff_sandbox(
                    copy_root, test_argv, name="diff-terraform-probe", env=run_env,
                    timeout=120, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs,
                    manifest=manifest, env_allowlist=tf_allowlist,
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
        from . import differential_adapters as da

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
            if (
                da._is_sandbox_timed_out(rec_res)
                or rec_res.get("output_truncated")
                or len(captured_b64) != len(ro_items)
                or any(idx_i not in captured_b64 for idx_i in range(len(ro_items)))
            ):
                return None
            for idx_i, it in enumerate(ro_items):
                b64_val = captured_b64[idx_i]
                decoded_json = _decode_recorded_ro_b64(b64_val)
                if decoded_json is None:
                    return None
                steps_out.append({
                    "idx": idx_i,
                    "kind": "state",
                    "label": it["label"],
                    "b64": b64_val,
                    "json": decoded_json,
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
                json.dumps({"language": TERRAFORM, "steps": steps_out}, ensure_ascii=True),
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
        from . import differential_adapters as da
        from . import differential_testing as dt

        tf_bin, _ = _resolve_authorized_terraform(plan)
        if not tf_bin:
            return {
                "no_template": True,
                "exit_code": -1,
                "timed_out": False,
                "total": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "passed_names": [],
                "failed_names": [],
                "skipped_names": [],
                "error_types": [],
            }

        eff_ref_mode = ref_mode or "off"
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        ro_items_pre = _iter_ro_macros_and_tagged_asserts(test_code) if eff_ref_mode != "off" else []
        ef_items_pre = _iter_hcl_expect_failure_runs(test_code)
        has_ro_macros = bool(ro_items_pre)
        snap_in_data: dict[str, Any] | None = None
        if eff_ref_mode == "verify" and ref_snapshot_in is not None and Path(ref_snapshot_in).is_file():
            try:
                snap_in_data = json.loads(Path(ref_snapshot_in).read_text(encoding="utf-8"))
            except (OSError, ValueError, RecursionError):
                snap_in_data = None

        exec_mode = (
            "passthrough"
            if (eff_ref_mode in ("passthrough", "record") and has_ro_macros)
            else ("verify" if (eff_ref_mode == "verify" and has_ro_macros) else "off")
        )
        compiled_probe = compile_hcl_probe(test_code, exec_mode, snapshot=snap_in_data)[0] if exec_mode != "off" else test_code

        probe_subdirs = ["."]
        for sub_t in sorted(extract_probe_submodule_targets(compiled_probe)):
            if not is_contained_hcl_dir(Path(tree_root), sub_t):
                return {
                    "exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0,
                    "passed_names": [], "failed_names": ["probe"], "skipped_names": [], "error_types": ["ConfigError"],
                }
            if sub_t not in probe_subdirs:
                probe_subdirs.append(sub_t)
        tf_flavor = hcl_oracle._hcl_flavor_for_executable(tf_bin)
        src_tree_err, _ = hcl_oracle.validate_contained_terraform_module_tree(
            Path(tree_root),
            probe_subdirs,
            flavor=tf_flavor,
        )
        if src_tree_err is not None:
            return {
                "exit_code": 1, "timed_out": False, "total": 1, "passed": 0, "failed": 1, "skipped": 0,
                "passed_names": [], "failed_names": ["probe"], "skipped_names": [], "error_types": ["ConfigError"],
            }

        tmp_base, copy_root = dt._make_copy(tree_root, scratch_dir, prepared=prepared, copy_files=True)
        try:
            res = self._execute_tofu_in_copy(
                tree_root, copy_root, {"probe.tftest.hcl": compiled_probe},
                plan=plan, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs, manifest=manifest,
            )
            if res.get("no_template"):
                return {
                    "no_template": True, "exit_code": -1, "timed_out": False, "total": 0, "passed": 0, "failed": 0,
                    "skipped": 0, "passed_names": [], "failed_names": [], "skipped_names": [], "error_types": [],
                }
            if da._is_sandbox_timed_out(res):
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

            is_trunc = bool(res.get("output_truncated"))
            raw_out = str(res.get("stdout") or "") + "\n" + str(res.get("stderr") or "")
            parsed = _parse_tf_test_json_output(
                raw_out,
                candidate_root=tree_root,
                copy_root=copy_root,
                plan=plan,
                probe_files={"probe.tftest.hcl": compiled_probe},
                output_truncated=is_trunc,
                exit_code=rc,
            )
            passed_names, failed_names, skipped_names = parsed["passed_names"], parsed["failed_names"], parsed["skipped_names"]
            error_types = parsed["error_types"]
            if is_trunc:
                rc = rc if rc not in (0, None) else 1
                if not failed_names:
                    failed_names = ["probe"]

            if eff_ref_mode == "record" and not is_trunc and rc == 0 and passed_names and not failed_names and not skipped_names:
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
            if not is_trunc and rc not in (0, None) and not error_types:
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
            eff_rc = 0 if (not is_trunc and rc == 0 and len(passed_names) > 0 and not failed_names and not skipped_names) else (rc or 1)
            return {
                "exit_code": eff_rc,
                "timed_out": False,
                "total": len(passed_names) + len(failed_names) + len(skipped_names),
                "passed": len(passed_names),
                "failed": len(failed_names),
                "skipped": len(skipped_names),
                "passed_names": passed_names,
                "failed_names": failed_names,
                "skipped_names": skipped_names,
                "error_types": error_types,
                **({"output_truncated": True} if is_trunc else {}),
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
        from . import differential_adapters as da
        from . import differential_testing as dt

        tf_bin, _ = _resolve_authorized_terraform(plan)
        if not tf_bin or not entries:
            return False, {}

        tf_flavor = hcl_oracle._hcl_flavor_for_executable(tf_bin)
        manifest = plan.get("manifest") if isinstance(plan, dict) else None
        probe_files: dict[str, str] = {}
        path_to_id: dict[str, str] = {}
        pre_failed_map: dict[str, dict] = {}
        for idx, (eid, code) in enumerate(entries):
            sub_targets = extract_probe_submodule_targets(code)
            if any(not is_contained_hcl_dir(Path(tree_root), st) for st in sub_targets):
                pre_failed_map[eid] = {"total": 1, "passed": 0, "failed": 1, "skipped": 0}
                continue
            src_err_b, _ = hcl_oracle.validate_contained_terraform_module_tree(
                Path(tree_root),
                [".", *sorted(sub_targets)],
                flavor=tf_flavor,
            )
            if src_err_b is not None:
                pre_failed_map[eid] = {"total": 1, "passed": 0, "failed": 1, "skipped": 0}
                continue
            fname = f"batch_{idx:03d}.tftest.hcl"
            probe_files[fname] = code
            path_to_id[f".nanolize_diff_tftest/{fname}"] = eid
            path_to_id[fname] = eid

        if not probe_files:
            return False, pre_failed_map

        tmp_base, copy_root = dt._make_copy(tree_root, scratch_dir, prepared=prepared, copy_files=True)
        try:
            res = self._execute_tofu_in_copy(
                tree_root, copy_root, probe_files,
                plan=plan, policy=policy, deadline=deadline, dependency_dirs=dependency_dirs, manifest=manifest,
            )
            if da._is_sandbox_timed_out(res):
                return True, {}
            if res.get("output_truncated"):
                return False, {}
            rc_batch = res.get("exit_code")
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
                f_status = parsed["file_statuses"].get(raw_fpath, "")
                if f_status in ("fail", "error") and f_cnt == 0:
                    f_cnt = 1
                elif rc_batch not in (0, None) and f_status != "pass" and f_cnt == 0:
                    f_cnt = 1
                elif p_cnt == 0 and f_cnt == 0 and s_cnt == 0:
                    f_cnt = 1
                out_map[eid] = {"total": p_cnt + f_cnt + s_cnt, "passed": p_cnt, "failed": f_cnt, "skipped": s_cnt}
            for fname_staged in sorted(probe_files):
                eid_staged = path_to_id.get(fname_staged)
                if eid_staged and eid_staged not in out_map:
                    out_map[eid_staged] = {"total": 1, "passed": 0, "failed": 1, "skipped": 0}
            return False, out_map
        finally:
            shutil.rmtree(tmp_base, ignore_errors=True)
