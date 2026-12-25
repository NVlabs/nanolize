# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Pure-stdlib HCL2 & `.tf.json` lexical analyzer, contract extractor, and RefOracle compiler.

Zero internal `nanolize` imports so the exact same parser and compiler functions power both the
host verifier (`TerraformDifferentialAdapter`) and the standalone workspace helper (`ref_oracle_tf.py`).
"""

from __future__ import annotations

import base64
import inspect
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
from typing import Any

_HEREDOC_START_RE = re.compile(r"<<(-?)([A-Za-z_][A-Za-z0-9_-]*)[ \t]*(?=\r?\n)")
_HCL_BLOCK_START_RE = re.compile(
    r"(?:^|[;\n])[ \t]*(?P<kind>[A-Za-z_][A-Za-z0-9_-]*)"
    r"(?P<labels>(?:[ \t]+(?:\"(?:\\.|[^\"\\\n])*\"|[A-Za-z_][A-Za-z0-9_-]*))*)"
    r"[ \t]*\{",
)
_HCL_LABEL_TOKEN_RE = re.compile(r'"((?:\\.|[^"\\\n])*)"|([A-Za-z_][A-Za-z0-9_-]*)')
_HCL_ATTR_NAME_RE = re.compile(r"^[ \t]*([A-Za-z_][A-Za-z0-9_-]*)[ \t]*=(?!=)", re.M)
_HCL_BRANCH_TOKEN_RE = re.compile(
    r"\?|\b(?:for|if|try|can|coalesce|coalescelist|lookup|one)\b"
)
_RO_CALL_MACRO_RE = re.compile(
    r"\b(?:RefOracle\.check|ref_oracle\.check|ro_check)\s*\(",
)
_RO_ASSERT_TAG_RE = re.compile(
    r'error_message\s*=\s*"ref_oracle:([A-Za-z0-9_./:-]{1,96})"'
)
_RO_RECORD_DIAG_RE = re.compile(r"NANOLIZE_RO_REC:(\d+):([A-Za-z0-9+/=]+)")


def is_terraform_source_path(rel_path: str) -> bool:
    """Return True if ``rel_path`` is a production Terraform/OpenTofu `.tf` or `.tf.json` module file."""
    p = PurePosixPath(str(rel_path).replace("\\", "/"))
    low_name = p.name.lower()
    if low_name.endswith((".tftest.hcl", ".tftest.json", ".tofutest.hcl", ".tofutest.json", ".tfvars", ".tfvars.json")):
        return False
    if any(seg.lower() in ("test", "tests", "__tests__") for seg in p.parts[:-1]):
        return False
    return low_name.endswith(".tf") or low_name.endswith(".tf.json")


def mask_hcl_source_checked(
    source: str,
    *,
    mask_literals: bool = True,
    collapse_block_comment_newlines: bool = False,
) -> tuple[str, bool]:
    """Mask HCL2 comments (``#``, ``//``, ``/* */``) and optionally string/heredoc template literals,
    preserving exact character offsets (and every ``\\n`` 1-for-1 unless ``collapse_block_comment_newlines``).

    Tracks nested ``${ ... }`` / ``%{ ... }`` template interpolations and ``$${`` / ``%%{`` escapes
    inside both quoted strings and ``<<MARKER`` / ``<<-MARKER`` heredocs (including nested heredocs).
    """
    out = list(source)
    n = len(source)
    i = 0
    stack: list[tuple[Any, ...]] = []

    def _blank(start: int, end: int, *, flatten_newlines: bool = False) -> None:
        for k in range(start, min(end, n)):
            if flatten_newlines or out[k] != "\n":
                out[k] = " "

    while i < n:
        ch = source[i]
        top = stack[-1] if stack else None

        if top is not None and top[0] == "STRING":
            if ch == "\\":
                if mask_literals:
                    _blank(i, min(i + 2, n))
                i += 2
                continue
            if ch == '"':
                stack.pop()
                i += 1
                continue
            if ch == "\n":
                return "".join(out), False
            if ch in ("$", "%") and source[i : i + 3] == ch + ch + "{":
                if mask_literals:
                    _blank(i, i + 3)
                i += 3
                continue
            if ch in ("$", "%") and i + 1 < n and source[i + 1] == "{":
                if mask_literals:
                    out[i] = " "
                    out[i + 1] = " "
                stack.append(("INTERP", 1))
                i += 2
                continue
            if mask_literals:
                out[i] = " "
            i += 1
            continue

        if top is not None and top[0] == "HEREDOC":
            end_re = top[1]
            if i == 0 or source[i - 1] == "\n":
                next_nl = source.find("\n", i)
                line_end = n if next_nl == -1 else next_nl
                if end_re.match(source[i:line_end]):
                    if mask_literals:
                        _blank(i, line_end)
                    stack.pop()
                    i = line_end
                    continue
            if ch in ("$", "%") and source[i : i + 3] == ch + ch + "{":
                if mask_literals:
                    _blank(i, i + 3)
                i += 3
                continue
            if ch in ("$", "%") and i + 1 < n and source[i + 1] == "{":
                if mask_literals:
                    out[i] = " "
                    out[i + 1] = " "
                stack.append(("INTERP", 1))
                i += 2
                continue
            if mask_literals and ch != "\n":
                out[i] = " "
            i += 1
            continue

        if ch == "#":
            nl = source.find("\n", i)
            end = n if nl == -1 else nl
            _blank(i, end)
            i = end
            continue
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            nl = source.find("\n", i + 2)
            end = n if nl == -1 else nl
            _blank(i, end)
            i = end
            continue
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            end_c = source.find("*/", i + 2)
            if end_c == -1:
                _blank(i, n, flatten_newlines=collapse_block_comment_newlines)
                return "".join(out), False
            end = end_c + 2
            _blank(i, end, flatten_newlines=collapse_block_comment_newlines)
            i = end
            continue
        if ch == '"':
            stack.append(("STRING",))
            i += 1
            continue
        if ch == "<" and i + 1 < n and source[i + 1] == "<":
            m_hd = _HEREDOC_START_RE.match(source, i)
            if m_hd:
                indented = m_hd.group(1) == "-"
                marker = m_hd.group(2)
                nl_after = source.find("\n", m_hd.end())
                if mask_literals:
                    _blank(i, m_hd.end())
                if nl_after == -1:
                    return "".join(out), False
                end_re = (
                    re.compile(rf"^[ \t]*{re.escape(marker)}[ \t]*\r?$")
                    if indented
                    else re.compile(rf"^{re.escape(marker)}[ \t]*\r?$")
                )
                stack.append(("HEREDOC", end_re))
                i = nl_after + 1
                continue

        if top is not None and top[0] == "INTERP":
            if ch == "{":
                stack[-1] = ("INTERP", top[1] + 1)
            elif ch == "}":
                new_depth = top[1] - 1
                if new_depth <= 0:
                    stack.pop()
                    if mask_literals:
                        out[i] = " "
                else:
                    stack[-1] = ("INTERP", new_depth)
        i += 1

    return "".join(out), len(stack) == 0


def mask_hcl_source(source: str, *, mask_literals: bool = True) -> str:
    return mask_hcl_source_checked(source, mask_literals=mask_literals)[0]


def find_matching_delim(masked: str, open_pos: int, open_ch: str = "{", close_ch: str = "}") -> int:
    """Find matching closing delimiter in ``masked`` (already comment- and literal-masked)."""
    if open_pos < 0 or open_pos >= len(masked) or masked[open_pos] != open_ch:
        return -1
    depth = 0
    for idx in range(open_pos, len(masked)):
        ch = masked[idx]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return idx
    return -1


def _parse_block_labels(raw_labels: str) -> list[str]:
    return [m.group(1) if m.group(1) is not None else m.group(2) for m in _HCL_LABEL_TOKEN_RE.finditer(raw_labels)]


def iter_top_level_hcl_blocks(raw_source: str) -> list[dict[str, Any]]:
    """Extract top-level HCL blocks with exact ``(start_line, end_line)`` and raw/masked bodies."""
    no_comments = mask_hcl_source(raw_source, mask_literals=False)
    masked = mask_hcl_source(raw_source, mask_literals=True)
    header_masked, _ = mask_hcl_source_checked(
        raw_source,
        mask_literals=True,
        collapse_block_comment_newlines=True,
    )
    blocks: list[dict[str, Any]] = []
    pos = 0
    n = len(header_masked)
    while pos < n:
        m = _HCL_BLOCK_START_RE.search(header_masked, pos)
        if not m:
            break
        b_open = m.end() - 1
        b_close = find_matching_delim(masked, b_open, "{", "}")
        if b_close == -1:
            break
        labels = _parse_block_labels(no_comments[m.start("labels") : m.end("labels")])
        hdr_start = m.start() + (1 if raw_source[m.start()] in ";\n" else 0)
        start_line = raw_source.count("\n", 0, hdr_start) + 1
        end_line = raw_source.count("\n", 0, b_close) + 1
        blocks.append({
            "kind": m.group("kind"),
            "labels": labels,
            "start_offset": hdr_start,
            "open_brace": b_open,
            "close_brace": b_close,
            "start_line": start_line,
            "end_line": max(start_line, end_line),
            "raw_body": no_comments[b_open + 1 : b_close],
            "masked_body": masked[b_open + 1 : b_close],
        })
        pos = b_close + 1
    return blocks


def extract_top_attributes(raw_body: str, masked_body: str) -> dict[str, str]:
    """Extract top-level ``name = <expr>`` attribute expressions inside an HCL block body."""
    attrs: dict[str, str] = {}
    n = len(masked_body)
    top_only = list(masked_body)
    idx = 0
    while idx < n:
        if masked_body[idx] == "{":
            end_b = find_matching_delim(masked_body, idx, "{", "}")
            if end_b == -1:
                break
            for k in range(idx + 1, end_b):
                if top_only[k] != "\n":
                    top_only[k] = " "
            idx = end_b + 1
            continue
        idx += 1
    flat_masked = "".join(top_only)

    matches = list(_HCL_ATTR_NAME_RE.finditer(flat_masked))
    for i_m, m in enumerate(matches):
        attr_name = m.group(1)
        val_start = m.end()
        next_start = matches[i_m + 1].start() if i_m + 1 < len(matches) else n
        depth = 0
        val_end = val_start
        k = val_start
        line_start = val_start
        while k < next_start:
            ch = masked_body[k]
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth = max(0, depth - 1)
            elif ch == "\n" and depth == 0:
                m_hd = _HEREDOC_START_RE.search(raw_body, line_start, k + 1)
                if m_hd is not None:
                    indented = m_hd.group(1) == "-"
                    marker = m_hd.group(2)
                    end_re = (
                        re.compile(rf"^[ \t]*{re.escape(marker)}[ \t]*\r?$")
                        if indented
                        else re.compile(rf"^{re.escape(marker)}[ \t]*\r?$")
                    )
                    scan_p = k + 1
                    while scan_p <= next_start:
                        nl_p = raw_body.find("\n", scan_p, next_start)
                        l_end = next_start if nl_p == -1 else nl_p
                        if end_re.match(raw_body[scan_p:l_end]):
                            k = l_end
                            line_start = k + 1
                            break
                        if nl_p == -1:
                            k = next_start
                            break
                        scan_p = nl_p + 1
                    continue
                if raw_body[val_start:k].strip():
                    val_end = k
                    break
                line_start = k + 1
            k += 1
        else:
            val_end = next_start
        attrs[attr_name] = raw_body[val_start:val_end].strip()
    return attrs


def _iter_tf_json_labeled_1(section: Any) -> list[tuple[str, dict[str, Any]]]:
    """Normalize Terraform `.tf.json` 1-label sections (`variable`, `output`, `module`) across dict and block-array forms."""
    items: list[tuple[str, dict[str, Any]]] = []
    entries = section if isinstance(section, list) else ([section] if isinstance(section, dict) else [])
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for label, body in entry.items():
            if not isinstance(label, str) or not label:
                continue
            if isinstance(body, dict):
                items.append((label, body))
            elif isinstance(body, list):
                for sub in body:
                    if isinstance(sub, dict):
                        items.append((label, sub))
    return items


def _iter_tf_json_labeled_2(section: Any) -> list[tuple[str, str, dict[str, Any]]]:
    """Normalize Terraform `.tf.json` 2-label sections (`resource`, `data`) across dict and block-array forms."""
    items: list[tuple[str, str, dict[str, Any]]] = []
    entries = section if isinstance(section, list) else ([section] if isinstance(section, dict) else [])
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for rtype, rmap in entry.items():
            if not isinstance(rtype, str) or not rtype:
                continue
            for rname, rbody in _iter_tf_json_labeled_1(rmap):
                items.append((rtype, rname, rbody))
    return items


def _normalize_hcl_type_expr(type_expr: str) -> str:
    if not type_expr:
        return "any"
    cleaned = mask_hcl_source(type_expr, mask_literals=False)
    compact = re.sub(r"\s+", " ", cleaned).strip()
    compact = re.sub(r"\s*([(){}\[\]=,])\s*", r"\1", compact)
    compact = re.sub(r",([}\])])", r"\1", compact)
    return "any" if compact in ("", "any") else compact


def extract_hcl_module_surface(sources_by_rel: dict[str, str]) -> dict[str, Any]:
    """Extract canonical public contract (`variables`, `outputs`, `resources`, `data_sources`, `provider_aliases`)
    across all `.tf` and `.tf.json` files (both object and block-array JSON forms) in one module directory."""
    variables: dict[str, dict[str, Any]] = {}
    outputs: dict[str, dict[str, Any]] = {}
    resources: dict[str, dict[str, Any]] = {}
    data_sources: set[str] = set()
    provider_aliases: set[str] = set()
    required_providers: set[str] = set()
    origins: dict[str, str] = {}

    for rel, raw in sorted(sources_by_rel.items()):
        if rel.lower().endswith(".tf.json"):
            try:
                data = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            tf_sec = data.get("terraform")
            for tf_obj in (tf_sec if isinstance(tf_sec, list) else ([tf_sec] if isinstance(tf_sec, dict) else [])):
                if not isinstance(tf_obj, dict):
                    continue
                req_p = tf_obj.get("required_providers")
                for rp_map in (req_p if isinstance(req_p, list) else ([req_p] if isinstance(req_p, dict) else [])):
                    if not isinstance(rp_map, dict):
                        continue
                    for p_key, p_cfg in rp_map.items():
                        if isinstance(p_key, str) and p_key:
                            required_providers.add(p_key)
                        if isinstance(p_cfg, dict):
                            for al in p_cfg.get("configuration_aliases") or ():
                                if isinstance(al, str) and al.strip():
                                    provider_aliases.add(al.strip())
            for vname, vcfg in _iter_tf_json_labeled_1(data.get("variable")):
                sym = f"variable.{vname}"
                origins.setdefault(sym, rel)
                val_raw = vcfg.get("validation")
                v_cnt = len(val_raw) if isinstance(val_raw, list) else (1 if isinstance(val_raw, dict) else 0)
                variables[vname] = {
                    "has_default": "default" in vcfg,
                    "type": _normalize_hcl_type_expr(str(vcfg.get("type") or "any")),
                    "nullable": vcfg.get("nullable") is not False,
                    "sensitive": bool(vcfg.get("sensitive", False)),
                    "validations": v_cnt,
                    "relpath": rel,
                    "line": 1,
                }
            for oname, ocfg in _iter_tf_json_labeled_1(data.get("output")):
                sym = f"output.{oname}"
                origins.setdefault(sym, rel)
                val_s = json.dumps(ocfg.get("value"), sort_keys=True)
                outputs[oname] = {
                    "sensitive": bool(ocfg.get("sensitive", False)),
                    "branches": len(_HCL_BRANCH_TOKEN_RE.findall(val_s)),
                    "relpath": rel,
                    "line": 1,
                }
            for rtype, rname, rcfg in _iter_tf_json_labeled_2(data.get("resource")):
                sym = f"resource.{rtype}.{rname}"
                origins.setdefault(sym, rel)
                resources[sym] = {
                    "branches": len(_HCL_BRANCH_TOKEN_RE.findall(json.dumps(rcfg, sort_keys=True))),
                    "relpath": rel,
                    "line": 1,
                }
            for dtype, dname, _dcfg in _iter_tf_json_labeled_2(data.get("data")):
                data_sources.add(f"{dtype}.{dname}")
            continue

        for blk in iter_top_level_hcl_blocks(raw):
            kind, labels = blk["kind"], blk["labels"]
            attrs = extract_top_attributes(blk["raw_body"], blk["masked_body"])
            if kind == "variable" and len(labels) == 1:
                vname = labels[0]
                origins.setdefault(f"variable.{vname}", rel)
                val_blocks = [b for b in iter_top_level_hcl_blocks(blk["raw_body"]) if b["kind"] == "validation"]
                variables[vname] = {
                    "has_default": "default" in attrs,
                    "type": _normalize_hcl_type_expr(attrs.get("type", "any")),
                    "nullable": attrs.get("nullable", "true").strip() != "false",
                    "sensitive": attrs.get("sensitive", "false").strip() == "true",
                    "validations": len(val_blocks),
                    "relpath": rel,
                    "line": blk["start_line"],
                }
            elif kind == "output" and len(labels) == 1:
                oname = labels[0]
                origins.setdefault(f"output.{oname}", rel)
                outputs[oname] = {
                    "sensitive": attrs.get("sensitive", "false").strip() == "true",
                    "branches": len(_HCL_BRANCH_TOKEN_RE.findall(blk["masked_body"])),
                    "relpath": rel,
                    "line": blk["start_line"],
                }
            elif kind == "resource" and len(labels) == 2:
                sym = f"resource.{labels[0]}.{labels[1]}"
                origins.setdefault(sym, rel)
                resources[sym] = {
                    "branches": len(_HCL_BRANCH_TOKEN_RE.findall(blk["masked_body"])),
                    "relpath": rel,
                    "line": blk["start_line"],
                }
            elif kind == "data" and len(labels) == 2:
                data_sources.add(f"{labels[0]}.{labels[1]}")
            elif kind == "terraform":
                for sub in iter_top_level_hcl_blocks(blk["raw_body"]):
                    if sub["kind"] == "required_providers":
                        rp_attrs = extract_top_attributes(sub["raw_body"], sub["masked_body"])
                        required_providers.update(rp_attrs.keys())
                        for m_al in re.finditer(r"configuration_aliases\s*=\s*\[([^\]]*)\]", sub["raw_body"]):
                            for tok in m_al.group(1).split(","):
                                if tok.strip():
                                    provider_aliases.add(tok.strip())

    return {
        "variables": variables,
        "outputs": outputs,
        "resources": resources,
        "data_sources": data_sources,
        "required_providers": required_providers,
        "provider_aliases": provider_aliases,
        "origins": origins,
    }


def normalize_hcl_symbol_parts(symbol_tail: str) -> list[str]:
    """Normalize HCL expression references (`var.x`, `aws_s3_bucket.b.arn`, `output.y.id`) to block address parts."""
    tail = re.sub(r"\[[^\]]*\]", "", symbol_tail.split(":", 1)[-1].strip())
    parts = [p for p in tail.split(".") if p]
    if len(parts) >= 2 and parts[0] == "var":
        return ["variable", parts[1]]
    if len(parts) >= 2 and parts[0] in ("variable", "output", "module"):
        return [parts[0], parts[1]]
    if len(parts) >= 3 and parts[0] in ("resource", "data"):
        return [parts[0], parts[1], parts[2]]
    if len(parts) >= 3 and parts[0] not in ("local", "each", "self", "count", "path", "terraform"):
        # `<resource_type>.<resource_name>.<attr>` -> `resource.<resource_type>.<resource_name>`
        return ["resource", parts[0], parts[1]]
    return parts


def _find_tf_json_key_span(raw: str, parts: list[str]) -> tuple[int, int] | None:
    surf = extract_hcl_module_surface({"module.tf.json": raw})
    total_lines = max(1, len(raw.splitlines()))
    target_key = parts[-1] if parts else ""
    exists = False
    if len(parts) == 2 and parts[0] == "variable":
        exists = parts[1] in surf["variables"]
    elif len(parts) == 2 and parts[0] == "output":
        exists = parts[1] in surf["outputs"]
    elif len(parts) == 3 and parts[0] == "resource":
        exists = f"resource.{parts[1]}.{parts[2]}" in surf["resources"]
    elif len(parts) == 2:
        exists = f"resource.{parts[0]}.{parts[1]}" in surf["resources"]
    if not exists:
        return None
    m_ln = re.search(rf'"{re.escape(target_key)}"\s*:', raw)
    if m_ln:
        ln = raw.count("\n", 0, m_ln.start()) + 1
        return ln, ln
    return 1, total_lines


def find_hcl_symbol_span(file_path: Path, symbol_tail: str) -> tuple[int, int] | None:
    """Locate ``(start_line, end_line)`` of ``variable.<n>``, ``output.<n>``, or ``resource.<t>.<n>``."""
    if not symbol_tail or not file_path.is_file():
        return None
    try:
        raw = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    parts = normalize_hcl_symbol_parts(symbol_tail)
    if file_path.name.lower().endswith(".tf.json"):
        return _find_tf_json_key_span(raw, parts)
    for blk in iter_top_level_hcl_blocks(raw):
        kind, labels = blk["kind"], blk["labels"]
        if len(parts) == 2 and parts[0] in ("variable", "output", "module") and kind == parts[0] and labels == [parts[1]]:
            return blk["start_line"], blk["end_line"]
        if len(parts) == 3 and parts[0] in ("resource", "data") and kind == parts[0] and labels == [parts[1], parts[2]]:
            return blk["start_line"], blk["end_line"]
        if len(parts) == 2 and kind == "resource" and labels == parts:
            return blk["start_line"], blk["end_line"]
        if len(parts) == 1 and labels and labels[-1] == parts[0] and kind in ("variable", "output", "resource", "module"):
            return blk["start_line"], blk["end_line"]
    return None


def enclosing_hcl_symbol_name(file_path: Path, line_no: int) -> str | None:
    """Return the enclosing HCL block symbol (`variable.<n>`, `output.<n>`, `resource.<t>.<n>`) for ``line_no``."""
    if line_no < 1 or not file_path.is_file():
        return None
    try:
        raw = file_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if file_path.name.lower().endswith(".tf.json"):
        lines = raw.splitlines()
        if line_no > len(lines):
            return None
        surf = extract_hcl_module_surface({file_path.name: raw})
        for vname in surf["variables"]:
            if f'"{vname}"' in lines[line_no - 1]:
                return f"variable.{vname}"
        for oname in surf["outputs"]:
            if f'"{oname}"' in lines[line_no - 1]:
                return f"output.{oname}"
        return None
    for blk in iter_top_level_hcl_blocks(raw):
        if blk["start_line"] <= line_no <= blk["end_line"]:
            kind, labels = blk["kind"], blk["labels"]
            if kind in ("variable", "output", "module") and len(labels) == 1:
                return f"{kind}.{labels[0]}"
            if kind in ("resource", "data") and len(labels) == 2:
                return f"{kind}.{labels[0]}.{labels[1]}"
            return kind
    return None


def _unwrap_can_jsonencode(cond_raw: str) -> str:
    """Unwrap ``can(jsonencode(<expr>))`` only when ``can(...)`` wraps the entire condition expression."""
    stripped = cond_raw.strip()
    masked = mask_hcl_source(stripped, mask_literals=True)
    m_can = re.match(r"^can\s*\(", masked)
    if not m_can:
        return stripped
    open_can = m_can.end() - 1
    close_can = find_matching_delim(masked, open_can, "(", ")")
    if close_can != len(stripped) - 1:
        return stripped
    inner_raw = stripped[open_can + 1 : close_can].strip()
    inner_masked = masked[open_can + 1 : close_can].strip()
    m_je = re.match(r"^jsonencode\s*\(", inner_masked)
    if not m_je:
        return stripped
    open_je = m_je.end() - 1
    close_je = find_matching_delim(inner_masked, open_je, "(", ")")
    if close_je != len(inner_raw) - 1:
        return stripped
    return inner_raw[open_je + 1 : close_je].strip()


def iter_ro_macros_and_tagged_asserts(raw_code: str) -> list[dict[str, Any]]:
    """Locate all ``ro_check("lbl", expr)`` macros and ``error_message = "ref_oracle:lbl"`` assert blocks."""
    no_comments = mask_hcl_source(raw_code, mask_literals=False)
    masked = mask_hcl_source(raw_code, mask_literals=True)
    items: list[dict[str, Any]] = []

    pos = 0
    while pos < len(masked):
        m = _RO_CALL_MACRO_RE.search(masked, pos)
        if not m:
            break
        open_p = m.end() - 1
        close_p = find_matching_delim(masked, open_p, "(", ")")
        if close_p == -1:
            break
        inner_raw = no_comments[open_p + 1 : close_p]
        inner_masked = masked[open_p + 1 : close_p]
        comma_idx = -1
        depth = 0
        for idx_c, ch in enumerate(inner_masked):
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                comma_idx = idx_c
                break
        if comma_idx != -1:
            lbl_raw = inner_raw[:comma_idx].strip()
            expr_raw = inner_raw[comma_idx + 1 :].strip()
            lbl = lbl_raw[1:-1].strip() if (len(lbl_raw) >= 2 and lbl_raw[0] == '"' and lbl_raw[-1] == '"') else lbl_raw
            if lbl and expr_raw:
                items.append({"start": m.start(), "end": close_p + 1, "label": lbl, "expr": expr_raw})
        pos = close_p + 1

    for r_blk in iter_top_level_hcl_blocks(raw_code):
        if r_blk["kind"] != "run":
            continue
        body_start = r_blk["open_brace"] + 1
        run_slice = raw_code[body_start : r_blk["close_brace"]]
        for sub in iter_top_level_hcl_blocks(run_slice):
            if sub["kind"] != "assert":
                continue
            abs_s = body_start + sub["start_offset"]
            abs_e = body_start + sub["close_brace"] + 1
            if any(not (abs_e <= it["start"] or abs_s >= it["end"]) for it in items):
                continue
            m_tag = _RO_ASSERT_TAG_RE.search(sub["raw_body"])
            if not m_tag:
                continue
            lbl = m_tag.group(1)
            attrs = extract_top_attributes(sub["raw_body"], sub["masked_body"])
            cond_expr = attrs.get("condition", "").strip()
            expr = _unwrap_can_jsonencode(cond_expr) if cond_expr else ""
            if lbl and expr:
                items.append({"start": abs_s, "end": abs_e, "label": lbl, "expr": expr})

    items.sort(key=lambda d: d["start"])
    return items


def iter_hcl_expect_failure_runs(raw_code: str) -> list[dict[str, str]]:
    """Return `run` blocks declaring non-empty `expect_failures = [...]`."""
    runs: list[dict[str, str]] = []
    for rb in iter_top_level_hcl_blocks(raw_code):
        if rb["kind"] != "run" or len(rb["labels"]) != 1:
            continue
        r_attrs = extract_top_attributes(rb["raw_body"], rb["masked_body"])
        ef_val = r_attrs.get("expect_failures", "").strip()
        if ef_val.startswith("[") and ef_val.endswith("]") and ef_val[1:-1].strip():
            runs.append({"run_name": rb["labels"][0], "targets": ef_val})
    return runs


def uses_hcl_ref_oracle(test_code: str) -> bool:
    return bool(iter_ro_macros_and_tagged_asserts(test_code) or iter_hcl_expect_failure_runs(test_code))


def compile_hcl_probe(
    test_code: str,
    mode: str,
    snapshot: dict[str, Any] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Compile a `.tftest.hcl` probe for ``passthrough``, ``record``, ``verify``, or ``sealed`` execution."""
    items = iter_ro_macros_and_tagged_asserts(test_code)
    if not items:
        return test_code, []

    steps_by_idx: dict[int, dict[str, Any]] = {}
    for idx_s, st in enumerate((snapshot or {}).get("steps") or ()):
        if isinstance(st, dict):
            steps_by_idx[int(st.get("idx", idx_s))] = st

    parts: list[str] = []
    cursor = 0
    for idx, it in enumerate(items):
        parts.append(test_code[cursor : it["start"]])
        lbl = re.sub(r'["\\\r\n$%]', "_", it["label"])[:96]
        expr = it["expr"]
        json_expr = f"try(nonsensitive(jsonencode({expr})), jsonencode({expr}))"
        if mode == "passthrough":
            parts.append(
                "assert {\n"
                f"    condition     = can({json_expr})\n"
                f'    error_message = "ReferenceMismatchError: expression evaluation failed for {lbl}"\n'
                "  }"
            )
        elif mode == "record":
            parts.append(
                "assert {\n"
                f'    condition     = {json_expr} == "__NANOLIZE_RO_NEVER__"\n'
                f'    error_message = "NANOLIZE_RO_REC:{idx}:${{base64encode({json_expr})}}"\n'
                "  }"
            )
        else:
            st = steps_by_idx.get(idx) or {}
            b64 = str(st.get("b64") or "")
            if not b64 and "json" in st:
                b64 = base64.b64encode(str(st["json"]).encode("utf-8")).decode("ascii")
            parts.append(
                "assert {\n"
                f'    condition     = {json_expr} == jsonencode(jsondecode(base64decode("{b64}")))\n'
                f'    error_message = "ReturnMismatchError [ro_step={idx}]: value mismatch for {lbl}"\n'
                "  }"
            )
        cursor = it["end"]
    parts.append(test_code[cursor:])
    return "".join(parts), items


def compile_standalone_hcl_test(test_code: str, snapshot: dict[str, Any]) -> str:
    return compile_hcl_probe(test_code, "sealed", snapshot=snapshot)[0]


def extract_probe_submodule_targets(test_code: str) -> set[str]:
    """Return normalized repo-relative directory paths of local ``module { source = "./..." }`` blocks in ``test_code``."""
    targets: set[str] = set()
    for rb in iter_top_level_hcl_blocks(test_code):
        if rb["kind"] != "run":
            continue
        for sb in iter_top_level_hcl_blocks(rb["raw_body"]):
            if sb["kind"] != "module":
                continue
            m_attrs = extract_top_attributes(sb["raw_body"], sb["masked_body"])
            raw_src = m_attrs.get("source", "").strip()
            if len(raw_src) >= 2 and raw_src[0] == '"' and raw_src[-1] == '"':
                try:
                    decoded = json.loads(raw_src)
                except ValueError:
                    continue
                if isinstance(decoded, str) and decoded.startswith("./"):
                    norm = posixpath.normpath(decoded)
                    if norm not in ("", ".", "..") and not norm.startswith("../"):
                        targets.add(norm)
    return targets


def validate_local_module_source_expr(raw_src_expr: str, excluded_prefixes: set[str]) -> str | None:
    """Strictly allowlist ``module { source = "./..." }`` to plain single-line repo-local relative paths."""
    src_expr = raw_src_expr.strip()
    if not src_expr or "\n" in src_expr or "\r" in src_expr:
        return "external_module_network_source"
    if not (len(src_expr) >= 2 and src_expr[0] == '"' and src_expr[-1] == '"'):
        return "external_module_network_source"
    inner_m, ok_s = mask_hcl_source_checked(src_expr, mask_literals=True)
    if not ok_s or inner_m.strip('"').strip():
        return "external_module_network_source"
    try:
        decoded = json.loads(src_expr)
    except ValueError:
        return "external_module_network_source"
    if not isinstance(decoded, str) or not decoded.strip():
        return "external_module_network_source"
    if "\\" in decoded or decoded.startswith("/") or decoded == ".." or decoded.startswith("../"):
        return "escaped_module_source"
    if not decoded.startswith("./"):
        return "external_module_network_source"
    norm = posixpath.normpath(decoded)
    if norm in ("", "..") or norm.startswith("../") or norm.startswith("/"):
        return "escaped_module_source"
    if norm != ".":
        for ex_pref in sorted(excluded_prefixes or ()):
            clean_ex = posixpath.normpath(ex_pref.strip().strip("/"))
            if clean_ex not in ("", ".") and (norm == clean_ex or norm.startswith(clean_ex + "/")):
                return "excluded_capability_import"
    return None


def _is_plugin_ipc_blocked(output: str) -> bool:
    low = output.lower()
    return any(
        tok in low
        for tok in (
            "unrecognized remote plugin message",
            "failed to instantiate provider",
            "plugin_client",
            "socket: operation not permitted",
            "bind: operation not permitted",
        )
    )


def _extract_hcl_object_entries(inner_raw: str, inner_masked: str) -> tuple[dict[str, str], bool]:
    """Parse top-level entries of an HCL `{ ... }` object literal (`k = v`, `"k" = v`, `k : v`, `"k" : v`).

    Returns ``(entries, has_dynamic_syntax)`` so dynamic comprehensions or interpolated keys defer cleanly to host execution.
    """
    entries: dict[str, str] = {}
    pos = 0
    n = len(inner_raw)
    ident_re = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
    while pos < n:
        while pos < n and inner_masked[pos] in " \t\r\n,":
            pos += 1
        if pos >= n:
            break
        if inner_masked[pos] == '"':
            close_q = inner_masked.find('"', pos + 1)
            if close_q == -1 or "{" in inner_masked[pos + 1 : close_q]:
                return {}, True
            try:
                key = json.loads(inner_raw[pos : close_q + 1])
            except ValueError:
                return {}, True
            if not isinstance(key, str):
                return {}, True
            k_end = close_q + 1
        else:
            m_id = ident_re.match(inner_masked, pos)
            if not m_id or m_id.group(0) == "for":
                return {}, True
            key = m_id.group(0)
            k_end = m_id.end()
        sep = k_end
        while sep < n and inner_masked[sep] in " \t\r\n":
            sep += 1
        if sep >= n or inner_masked[sep] not in ("=", ":") or (inner_masked[sep] == "=" and inner_masked[sep + 1 : sep + 2] == "="):
            return {}, True
        cur = sep + 1
        while cur < n and inner_masked[cur] in " \t\r\n":
            cur += 1
        val_start = cur
        depth = 0
        while cur < n:
            ch = inner_masked[cur]
            if ch in "{[(":
                depth += 1
            elif ch in "}])":
                depth = max(0, depth - 1)
            elif depth == 0 and ch in (",", "\n"):
                break
            cur += 1
        entries[key] = inner_raw[val_start:cur].strip()
        pos = cur + 1
    return entries, False


def _validate_iam_policy_mock_block(mock_data_blk: dict[str, Any]) -> list[str]:
    """Statically validate literal `defaults` on `mock_data "aws_iam_policy_document"` blocks."""
    allowed_fields = frozenset({"json", "id", "policy_id", "minified_json"})
    md_attrs = extract_top_attributes(mock_data_blk["raw_body"], mock_data_blk["masked_body"])
    raw_defaults = md_attrs.get("defaults", "").strip()
    if not raw_defaults:
        for sb in iter_top_level_hcl_blocks(mock_data_blk["raw_body"]):
            if sb["kind"] == "defaults":
                raw_defaults = "{" + sb["raw_body"] + "}"
                break
    if not raw_defaults:
        return [
            'mock_data "aws_iam_policy_document" must specify `defaults = { json = "{\\"Version\\":\\"2012-10-17\\",\\"Statement\\":[]}" }`.'
        ]
    if not (raw_defaults.startswith("{") and raw_defaults.endswith("}")):
        return []
    inner_raw = raw_defaults[1:-1]
    inner_masked, ok = mask_hcl_source_checked(inner_raw, mask_literals=True)
    if not ok:
        return ['Malformed `defaults` map inside `mock_data "aws_iam_policy_document"`.']
    d_attrs, has_dynamic = _extract_hcl_object_entries(inner_raw, inner_masked)
    if has_dynamic:
        return []
    errs: list[str] = []
    unknown_keys = sorted(set(d_attrs) - allowed_fields)
    if unknown_keys:
        errs.append(
            f'Invalid field(s) {unknown_keys} in `mock_data "aws_iam_policy_document"` `defaults` (allowed: {sorted(allowed_fields)}).'
        )
    if "json" not in d_attrs:
        errs.append(
            '`mock_data "aws_iam_policy_document"` `defaults` is missing required `json` policy string.'
        )
        return errs
    json_expr = d_attrs["json"].strip()
    no_comments = mask_hcl_source(json_expr, mask_literals=False).strip()
    if json_expr.startswith('"') and json_expr.endswith('"') and "${" not in no_comments:
        try:
            unquoted = json.loads(json_expr)
            parsed_doc = json.loads(unquoted) if isinstance(unquoted, str) else None
            if not isinstance(parsed_doc, dict):
                errs.append(
                    '`mock_data "aws_iam_policy_document"` `defaults.json` literal must decode to a valid JSON object.'
                )
        except ValueError:
            errs.append(
                '`mock_data "aws_iam_policy_document"` `defaults.json` literal is not valid JSON.'
            )
    return errs


def _static_preflight_audit(probe_src: str, orig_dir: Path, cand_dir: Path) -> list[str]:
    errors: list[str] = []
    masked, ok = mask_hcl_source_checked(probe_src, mask_literals=True)
    if not ok:
        return ["Unterminated HCL string, interpolation, or heredoc literal."]
    if re.search(r"\blocal\s*\.", masked):
        errors.append("Gate 1 violation: private `local.*` reference is forbidden in differential probes.")
    blocks = iter_top_level_hcl_blocks(probe_src)
    runs = [b for b in blocks if b["kind"] == "run" and len(b["labels"]) == 1]
    if not runs:
        errors.append('Probe must define at least one `run "<name>" { command = plan ... }` block.')
    mocked_providers: set[str] = set()
    mocked_aliases: set[str] = set()
    mocked_data_types: set[str] = set()
    top_vars: set[str] = set()
    for blk in blocks:
        if blk["kind"] == "mock_provider" and len(blk["labels"]) == 1:
            pname = blk["labels"][0]
            b_attrs = extract_top_attributes(blk["raw_body"], blk["masked_body"])
            al = b_attrs.get("alias", "").strip().strip('"')
            if al:
                mocked_aliases.add(f"{pname}.{al}")
            else:
                mocked_providers.add(pname)
            for sb in iter_top_level_hcl_blocks(blk["raw_body"]):
                if sb["kind"] == "mock_data" and len(sb["labels"]) == 1:
                    dtype_name = sb["labels"][0]
                    mocked_data_types.add(dtype_name)
                    if dtype_name == "aws_iam_policy_document":
                        errors.extend(_validate_iam_policy_mock_block(sb))
        elif blk["kind"] == "variables":
            top_vars.update(extract_top_attributes(blk["raw_body"], blk["masked_body"]).keys())

    for rb in runs:
        r_attrs = extract_top_attributes(rb["raw_body"], rb["masked_body"])
        if r_attrs.get("command", "").strip() != "plan":
            errors.append(f"Run `{rb['labels'][0]}` must declare `command = plan`.")
        mod_sub = "."
        run_vars = set(top_vars)
        for sb in iter_top_level_hcl_blocks(rb["raw_body"]):
            if sb["kind"] == "variables":
                run_vars.update(extract_top_attributes(sb["raw_body"], sb["masked_body"]).keys())
            elif sb["kind"] == "module":
                m_src = extract_top_attributes(sb["raw_body"], sb["masked_body"]).get("source", "").strip().strip('"')
                if m_src.startswith("./"):
                    mod_sub = m_src[2:].strip("/") or "."
        mod_root = orig_dir if mod_sub == "." else (orig_dir / mod_sub)
        cand_mod_root = cand_dir if mod_sub == "." else (cand_dir / mod_sub)
        orig_sources = {
            p.name: p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(mod_root.glob("*.tf*"))
            if p.is_file() and (p.name.endswith(".tf") or p.name.endswith(".tf.json"))
        }
        cand_sources = {
            p.name: p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(cand_mod_root.glob("*.tf*"))
            if p.is_file() and (p.name.endswith(".tf") or p.name.endswith(".tf.json"))
        }
        if orig_sources:
            surf = extract_hcl_module_surface(orig_sources)
            for vname, vmeta in sorted(surf["variables"].items()):
                if not vmeta["has_default"] and vname not in run_vars:
                    errors.append(f"Run `{rb['labels'][0]}` omits required input variable `{vname}`.")
            for req_al in sorted(surf["provider_aliases"]):
                if req_al not in mocked_aliases:
                    p_head, a_tail = req_al.split(".", 1)
                    errors.append(f'Missing aliased `mock_provider "{p_head}" {{ alias = "{a_tail}" }}` block.')
            for req_p in sorted(surf["required_providers"]):
                if req_p not in mocked_providers:
                    errors.append(f'Missing default `mock_provider "{req_p}" {{}}` block.')
            all_data = set(surf["data_sources"])
            if cand_sources:
                all_data |= set(extract_hcl_module_surface(cand_sources)["data_sources"])
            if any(ds.startswith("aws_iam_policy_document.") for ds in all_data) and "aws_iam_policy_document" not in mocked_data_types:
                errors.append(
                    'Module evaluates `data "aws_iam_policy_document"`: add `mock_data "aws_iam_policy_document" '
                    '{ defaults = { json = "{\\"Version\\":\\"2012-10-17\\",\\"Statement\\":[]}" } }` inside `mock_provider "aws"` '
                    "so downstream IAM/SNS policy JSON validators do not fail with PlanError."
                )
    if not (iter_ro_macros_and_tagged_asserts(probe_src) or iter_hcl_expect_failure_runs(probe_src)):
        errors.append('Probe must include `ro_check("lbl", expr)`, `error_message = "ref_oracle:lbl"`, or `expect_failures = [...]`.')
    return errors


def _run_tofu(tf_bin: str, tree: Path, probe_text: str, timeout_sec: int) -> tuple[int, str]:
    import subprocess
    import tempfile

    src_tree = tree.resolve()
    stage = Path(tempfile.mkdtemp(prefix="ro-tf-"))
    try:
        pt_dir = stage / ".pt"
        tf_home = stage / ".tfh"
        pt_dir.mkdir(parents=True, exist_ok=True)
        tf_home.mkdir(parents=True, exist_ok=True)
        rc_file = tf_home / "empty.tofurc"
        rc_file.write_text("", encoding="utf-8")
        for entry in src_tree.iterdir():
            if entry.name in (".terraform", ".git") or entry.name.startswith(".nanolize"):
                continue
            os.symlink(entry, stage / entry.name)
        prov_dir = src_tree / ".terraform" / "providers"
        if prov_dir.is_dir():
            (stage / ".terraform").mkdir(exist_ok=True)
            os.symlink(prov_dir, stage / ".terraform" / "providers")
        tdir = stage / ".nanolize_diff_tftest"
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "probe.tftest.hcl").write_text(probe_text, encoding="utf-8")
        env = {
            **os.environ,
            "TMPDIR": ".pt",
            "HOME": str(tf_home),
            "TF_CLI_CONFIG_FILE": str(rc_file),
            "TF_IN_AUTOMATION": "1",
            "CHECKPOINT_DISABLE": "1",
        }
        proc = subprocess.run(
            [tf_bin, "test", "-test-directory=.nanolize_diff_tftest", "-no-color", "-json"],
            cwd=str(stage),
            env=env,
            text=True,
            capture_output=True,
            timeout=timeout_sec,
        )
        combined = proc.stdout + "\n" + proc.stderr
        if proc.returncode != 0 and (
            "Module not installed" in combined
            or ("provider" in combined.lower() and "init" in combined.lower())
        ):
            init_cmd = [tf_bin, "init", "-backend=false", "-test-directory=.nanolize_diff_tftest", "-no-color"]
            if (stage / ".terraform" / "providers").is_dir():
                init_cmd.insert(3, "-plugin-dir=.terraform/providers")
            init_proc = subprocess.run(
                init_cmd,
                cwd=str(stage),
                env=env,
                text=True,
                capture_output=True,
                timeout=timeout_sec,
            )
            if init_proc.returncode != 0:
                return init_proc.returncode, combined + "\n" + init_proc.stdout + "\n" + init_proc.stderr
            proc = subprocess.run(
                [tf_bin, "test", "-test-directory=.nanolize_diff_tftest", "-no-color", "-json"],
                cwd=str(stage),
                env=env,
                text=True,
                capture_output=True,
                timeout=timeout_sec,
            )
            combined = proc.stdout + "\n" + proc.stderr
        return proc.returncode, combined
    except subprocess.TimeoutExpired:
        return 124, "Timed out executing tofu/terraform test"
    finally:
        import shutil as _shutil

        _shutil.rmtree(stage, ignore_errors=True)


def _live_oracle_cli_main(argv: list[str] | None = None) -> int:
    import shutil as _shutil
    import sys as _sys

    args = list(_sys.argv if argv is None else argv)
    if len(args) < 2:
        print("Usage: python3 ref_oracle_tf.py <probe.tftest.hcl> [tofu_or_terraform_bin]", file=_sys.stderr)
        return 2
    timeout_sec = max(10, int(float(os.environ.get("NANOLIZE_TF_TIMEOUT", "80"))))
    probe_src = Path(args[1]).read_text(encoding="utf-8")
    tf_bin = args[2] if len(args) >= 3 else (_shutil.which("tofu") or _shutil.which("terraform") or "tofu")
    pass_code, items = compile_hcl_probe(probe_src, "passthrough")
    rc_o, out_o = _run_tofu(tf_bin, Path("original"), pass_code, timeout_sec)
    if rc_o != 0:
        if _is_plugin_ipc_blocked(out_o):
            pf_errs = _static_preflight_audit(probe_src, Path("original"), Path("candidate"))
            if pf_errs:
                print("PREFLIGHT FAILED:\n- " + "\n- ".join(pf_errs), file=_sys.stderr)
                return 1
            print(
                "PREFLIGHT=VALID_DEFERRED_TO_HOST_SANDBOX (local provider gRPC socket blocked by inner session seccomp; "
                "submit this `.tftest.hcl` probe in `counterexamples` so the host verifier's `check_sandbox` executes "
                "bilateral provider plan & RefOracle sealing)"
            )
            return 0
        print("ORIGINAL FAILED:", out_o, file=_sys.stderr)
        return 1
    steps: list[dict[str, Any]] = []
    if items:
        rec_code, _ = compile_hcl_probe(probe_src, "record")
        _, rec_out = _run_tofu(tf_bin, Path("original"), rec_code, timeout_sec)
        captured = {int(m.group(1)): m.group(2) for m in _RO_RECORD_DIAG_RE.finditer(rec_out)}
        if len(captured) != len(items):
            print("ORIGINAL RECORD FAILED:", rec_out, file=_sys.stderr)
            return 1
        steps = [{"idx": idx, "b64": captured[idx]} for idx in range(len(items))]
    ver_code, _ = compile_hcl_probe(probe_src, "verify", snapshot={"steps": steps})
    rc_c, out_c = _run_tofu(tf_bin, Path("candidate"), ver_code, timeout_sec)
    print(f"ORIGINAL=PASS CANDIDATE={'PASS' if rc_c == 0 else 'FAIL'}")
    if rc_c != 0:
        print(out_c)
    return 0 if rc_c != 0 else 3


def build_live_tf_oracle_helper_source() -> str:
    """Assemble ``ref_oracle_tf.py`` directly from real `hcl_oracle.py` functions (zero string-embedded programs)."""
    shared_fns = "\n\n".join(
        inspect.getsource(fn)
        for fn in (
            mask_hcl_source_checked,
            mask_hcl_source,
            find_matching_delim,
            _parse_block_labels,
            iter_top_level_hcl_blocks,
            extract_top_attributes,
            _iter_tf_json_labeled_1,
            _iter_tf_json_labeled_2,
            _normalize_hcl_type_expr,
            extract_hcl_module_surface,
            _unwrap_can_jsonencode,
            iter_ro_macros_and_tagged_asserts,
            iter_hcl_expect_failure_runs,
            compile_hcl_probe,
            _is_plugin_ipc_blocked,
            _extract_hcl_object_entries,
            _validate_iam_policy_mock_block,
            _static_preflight_audit,
            _run_tofu,
            _live_oracle_cli_main,
        )
    )
    regex_defs = "\n".join(
        f"{nm} = re.compile({rx.pattern!r}{', re.M' if (rx.flags & re.M) else ''})"
        for nm, rx in (
            ("_HEREDOC_START_RE", _HEREDOC_START_RE),
            ("_HCL_BLOCK_START_RE", _HCL_BLOCK_START_RE),
            ("_HCL_LABEL_TOKEN_RE", _HCL_LABEL_TOKEN_RE),
            ("_HCL_ATTR_NAME_RE", _HCL_ATTR_NAME_RE),
            ("_HCL_BRANCH_TOKEN_RE", _HCL_BRANCH_TOKEN_RE),
            ("_RO_CALL_MACRO_RE", _RO_CALL_MACRO_RE),
            ("_RO_ASSERT_TAG_RE", _RO_ASSERT_TAG_RE),
            ("_RO_RECORD_DIAG_RE", _RO_RECORD_DIAG_RE),
        )
    )
    return (
        '#!/usr/bin/env python3\n'
        '"""Workspace helper for bilateral offline Terraform/OpenTofu RefOracle probe verification."""\n'
        "from __future__ import annotations\n\n"
        "import base64\n"
        "import json\n"
        "import os\n"
        "from pathlib import Path\n"
        "import re\n"
        "from typing import Any\n\n"
        + regex_defs
        + "\n\n"
        + shared_fns
        + "\n\n\ndef main() -> int:\n    return _live_oracle_cli_main()\n\n\nif __name__ == \"__main__\":\n    raise SystemExit(main())\n"
    )
