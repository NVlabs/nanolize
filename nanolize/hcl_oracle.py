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
import stat
from typing import Any
import unicodedata

MAX_HCL_SOURCE_BYTES = 4 * 1024 * 1024
_HCL_FORBIDDEN_CALL_RE = re.compile(
    r"\b(?:file|filebase64|filebase64sha256|filebase64sha512|fileexists|filemd5|"
    r"filesha1|filesha256|filesha512|fileset|templatefile|pathexpand|abspath)\s*\("
)
_HCL_FORBIDDEN_PROVISIONER_RE = re.compile(
    r'\b(?:provisioner|data)\s+"(?:local-exec|remote-exec|file|external|http)"'
)
_HCL_PRIVATE_LOCAL_REF_RE = re.compile(r"\blocal\s*\.")
_HCL_ALLOWED_TOP_TEST_BLOCKS = frozenset({
    "run",
    "variables",
    "provider",
    "mock_provider",
    "override_resource",
    "override_data",
    "override_module",
})


def read_contained_hcl_file(
    file_path: Path,
    *,
    root: Path | None = None,
    max_bytes: int = MAX_HCL_SOURCE_BYTES,
) -> str | None:
    """Read a regular, non-symlink HCL/JSON file <= ``max_bytes`` strictly contained within ``root``."""
    try:
        if root is not None:
            root_p = Path(root)
            if root_p.is_symlink():
                return None
            root_real = root_p.resolve(strict=True)
            target_abs = Path(os.path.abspath(file_path))
            root_abs = Path(os.path.abspath(root_p))
            try:
                rel_p = target_abs.relative_to(root_abs)
            except ValueError:
                rel_p = target_abs.relative_to(root_real)
            parts = rel_p.parts
            if not parts or any(
                not part
                or "\x00" in part
                or part in (".", "..")
                or os.sep in part
                or (os.altsep and os.altsep in part)
                for part in parts
            ):
                return None
            cur = root_real
            for part in parts:
                cur = cur / part
                if cur.is_symlink():
                    return None
            target = cur
        else:
            target = Path(file_path)
            if target.is_symlink():
                return None
        fd = os.open(target, os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0))
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_size > max_bytes:
                return None
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                raw_bytes = stream.read(max_bytes + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw_bytes) > max_bytes:
            return None
        return raw_bytes.decode("utf-8", errors="replace")
    except (OSError, RuntimeError, ValueError):
        return None


def resolve_contained_hcl_dir(root: Path, rel_sub: str) -> str | None:
    """Resolve ``rel_sub`` step-by-step from ``root`` without lexical ``..`` collapse across symlinks.

    Returns the canonical repo-relative POSIX directory path (``'.'`` for ``root``) or ``None`` if
    any intermediate or final component is missing, is not a directory, is a symbolic link, or
    escapes ``root``.
    """
    if not isinstance(rel_sub, str) or "\x00" in rel_sub or "\\" in rel_sub or rel_sub.startswith("/"):
        return None
    try:
        root_p = Path(root)
        if root_p.is_symlink():
            return None
        root_real = root_p.resolve(strict=True)
        if not root_real.is_dir():
            return None
        stack_parts: list[str] = []
        for seg in rel_sub.split("/"):
            if seg in ("", "."):
                continue
            if seg == "..":
                if not stack_parts:
                    return None
                stack_parts.pop()
                continue
            cand = root_real.joinpath(*stack_parts, seg)
            if os.path.islink(cand) or not cand.is_dir():
                return None
            stack_parts.append(seg)
        final_p = root_real.joinpath(*stack_parts)
        if os.path.islink(final_p) or not final_p.is_dir():
            return None
        if not final_p.resolve(strict=True).is_relative_to(root_real):
            return None
        return "/".join(stack_parts) if stack_parts else "."
    except (OSError, RuntimeError, ValueError):
        return None


def is_contained_hcl_dir(root: Path, rel_sub: str) -> bool:
    """Verify ``rel_sub`` resolves to a real directory inside ``root`` with zero symlink traversal."""
    return resolve_contained_hcl_dir(root, rel_sub) is not None

_GO_TRIM_SPACE_CHARS = " \t\n\v\f\r\x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
_HEREDOC_START_RE = re.compile(r"<<(-?)([^\s<>{}()\[\]\"'=,;#/]+)[ \t]*(?=\r?\n)")


def _is_valid_hcl_ident(name: str) -> bool:
    """Return True if ``name`` conforms to HCL2 UAX #31 identifier syntax (``ID_Start (ID_Continue | '-')*``)."""
    return bool(name) and name[0] != "-" and name.replace("-", "_").isidentifier()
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
_RO_RECORD_DIAG_RE = re.compile(r"NANOLIZE_RO_REC:(\d+):([A-Za-z0-9+/=]+):END_RO")


_TF_TEST_AND_MOCK_SUFFIXES = (
    ".tftest.hcl",
    ".tftest.json",
    ".tofutest.hcl",
    ".tofutest.json",
    ".tfmock.hcl",
    ".tfmock.json",
    ".tofumock.hcl",
    ".tofumock.json",
)


def is_terraform_source_path(rel_path: str) -> bool:
    """Return True if ``rel_path`` is a production Terraform/OpenTofu `.tf`/`.tofu`/`.tf.json`/`.tofu.json` file."""
    p = PurePosixPath(str(rel_path).replace(os.sep, "/"))
    if p.name.startswith("."):
        return False
    if any(seg in (".terraform", ".terragrunt-cache", ".git") or seg.startswith(".nanolize") for seg in p.parts[:-1]):
        return False
    low_name = p.name.lower()
    if low_name.endswith((*_TF_TEST_AND_MOCK_SUFFIXES, ".tfvars", ".tfvars.json")):
        return False
    if any(seg.lower() in ("test", "tests", "__tests__") for seg in p.parts[:-1]):
        return False
    return low_name.endswith((".tf", ".tf.json", ".tofu", ".tofu.json"))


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
            hd_marker = top[1]
            if i == 0 or source[i - 1] == "\n":
                next_nl = source.find("\n", i)
                line_end = n if next_nl == -1 else next_nl
                if source[i:line_end].strip(_GO_TRIM_SPACE_CHARS) == hd_marker:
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
            if m_hd and _is_valid_hcl_ident(m_hd.group(2)):
                marker = m_hd.group(2)
                nl_after = source.find("\n", m_hd.end())
                if mask_literals:
                    _blank(i, m_hd.end())
                if nl_after == -1:
                    return "".join(out), False
                stack.append(("HEREDOC", marker))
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
            "raw_body": raw_source[b_open + 1 : b_close],
            "masked_body": masked[b_open + 1 : b_close],
        })
        pos = b_close + 1
    return blocks


def extract_top_attributes(raw_body: str, masked_body: str) -> dict[str, str]:
    """Extract top-level ``name = <expr>`` attribute expressions inside an HCL block body."""
    clean_body = mask_hcl_source(raw_body, mask_literals=False)
    collapsed_masked, _ = mask_hcl_source_checked(
        raw_body,
        mask_literals=True,
        collapse_block_comment_newlines=True,
    )
    attrs: dict[str, str] = {}
    n = len(collapsed_masked)
    top_only = list(collapsed_masked)
    idx = 0
    while idx < n:
        if collapsed_masked[idx] == "{":
            end_b = find_matching_delim(collapsed_masked, idx, "{", "}")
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
                m_hd = _HEREDOC_START_RE.search(clean_body, line_start, k + 1)
                if m_hd is not None:
                    marker = m_hd.group(2)
                    scan_p = k + 1
                    while scan_p <= next_start:
                        nl_p = clean_body.find("\n", scan_p, next_start)
                        l_end = next_start if nl_p == -1 else nl_p
                        if clean_body[scan_p:l_end].strip(_GO_TRIM_SPACE_CHARS) == marker:
                            k = l_end
                            line_start = k + 1
                            break
                        if nl_p == -1:
                            k = next_start
                            break
                        scan_p = nl_p + 1
                    continue
                if clean_body[val_start:k].strip():
                    val_end = k
                    break
                line_start = k + 1
            k += 1
        else:
            val_end = next_start
        attrs[attr_name] = clean_body[val_start:val_end].strip()
    return attrs


def _hcl_json_to_plain(val: Any) -> Any:
    if isinstance(val, _HclJsonObj):
        return val.to_merged_dict()
    if isinstance(val, list):
        return [_hcl_json_to_plain(el) for el in val]
    return val


class _HclJsonObj:
    """Lossless JSON object representation preserving duplicate HCL JSON keys in order."""

    __slots__ = ("pairs",)

    def __init__(self, pairs: list[tuple[str, Any]]) -> None:
        self.pairs = pairs

    def to_merged_dict(self) -> dict[str, Any]:
        merged: dict[str, Any] = {}
        val_acc: list[Any] = []
        for k, v in self.pairs:
            plain_v = _hcl_json_to_plain(v)
            if k == "validation":
                if isinstance(plain_v, list):
                    val_acc.extend(plain_v)
                elif isinstance(plain_v, dict):
                    val_acc.append(plain_v)
            merged[k] = plain_v
        if val_acc:
            merged["validation"] = val_acc
        return merged


def _parse_hcl_json_top_objects(raw: str) -> tuple[list[_HclJsonObj] | None, str | None]:
    """Parse an HCL JSON file (`.tf.json` / `.tofu.json`) whose root may be an object or array of objects."""
    if _json_exceeds_max_depth(raw):
        return None, "Excessively nested JSON"
    try:
        root_val = json.loads(raw, object_pairs_hook=_HclJsonObj)
    except (ValueError, RecursionError):
        return None, "Malformed JSON"
    if isinstance(root_val, _HclJsonObj):
        return [root_val], None
    if isinstance(root_val, list) and all(isinstance(el, _HclJsonObj) for el in root_val):
        return list(root_val), None
    return None, "Top-level JSON must be an object or array of objects"


def _iter_tf_json_labeled_1(section: Any) -> list[tuple[str, dict[str, Any]]]:
    """Normalize Terraform `.tf.json` 1-label sections (`variable`, `output`, `module`) across dict, `_HclJsonObj`, and block-array forms."""
    items: list[tuple[str, dict[str, Any]]] = []
    entries = section if isinstance(section, list) else ([section] if isinstance(section, (_HclJsonObj, dict)) else [])
    for entry in entries:
        pair_seq = entry.pairs if isinstance(entry, _HclJsonObj) else (list(entry.items()) if isinstance(entry, dict) else None)
        if pair_seq is None:
            continue
        for label, body in pair_seq:
            if not isinstance(label, str) or not label:
                continue
            if isinstance(body, _HclJsonObj):
                items.append((label, body.to_merged_dict()))
            elif isinstance(body, dict):
                items.append((label, body))
            elif isinstance(body, list):
                for sub in body:
                    if isinstance(sub, _HclJsonObj):
                        items.append((label, sub.to_merged_dict()))
                    elif isinstance(sub, dict):
                        items.append((label, sub))
    return items


def _iter_tf_json_labeled_2(section: Any) -> list[tuple[str, str, dict[str, Any]]]:
    """Normalize Terraform `.tf.json` 2-label sections (`resource`, `data`) across dict, `_HclJsonObj`, and block-array forms."""
    items: list[tuple[str, str, dict[str, Any]]] = []
    entries = section if isinstance(section, list) else ([section] if isinstance(section, (_HclJsonObj, dict)) else [])
    for entry in entries:
        pair_seq = entry.pairs if isinstance(entry, _HclJsonObj) else (list(entry.items()) if isinstance(entry, dict) else None)
        if pair_seq is None:
            continue
        for rtype, rmap in pair_seq:
            if not isinstance(rtype, str) or not rtype:
                continue
            for rname, rbody in _iter_tf_json_labeled_1(rmap):
                items.append((rtype, rname, rbody))
    return items


def _json_exceeds_max_depth(raw: str, max_depth: int = 64) -> bool:
    """Return True if unquoted `{` / `[` nesting in ``raw`` exceeds ``max_depth``."""
    depth = 0
    in_str = False
    esc = False
    for ch in raw:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch in ("{", "["):
                depth += 1
                if depth > max_depth:
                    return True
            elif ch in ("}", "]"):
                if depth > 0:
                    depth -= 1
    return False


def _normalize_hcl_type_expr(type_expr: str) -> str:
    if not type_expr:
        return "any"
    cleaned = mask_hcl_source(type_expr, mask_literals=False)
    tokens: list[tuple[bool, str]] = []
    pos = 0
    for m_q in re.finditer(r'"(?:\\.|[^"\\])*"', cleaned):
        if m_q.start() > pos:
            tokens.append((False, cleaned[pos : m_q.start()]))
        tokens.append((True, m_q.group(0)))
        pos = m_q.end()
    if pos < len(cleaned):
        tokens.append((False, cleaned[pos:]))
    norm_parts: list[str] = []
    for is_lit, seg in tokens:
        if is_lit:
            norm_parts.append(seg)
        else:
            c_seg = re.sub(r"\s+", " ", seg)
            c_seg = re.sub(r"\s*([(){}\[\]=,])\s*", r"\1", c_seg)
            norm_parts.append(c_seg)
    merged: list[str] = []
    for idx_p, (is_lit, _) in enumerate(tokens):
        cur_p = norm_parts[idx_p]
        if not is_lit:
            if idx_p > 0 and tokens[idx_p - 1][0]:
                cur_p = cur_p.lstrip(" ")
            if idx_p + 1 < len(tokens) and tokens[idx_p + 1][0]:
                cur_p = cur_p.rstrip(" ")
            cur_p = re.sub(r",([}\])])", r"\1", cur_p)
        if merged and not is_lit and cur_p.startswith(("}", "]", ")")) and not tokens[idx_p - 1][0] and merged[-1].endswith(","):
            merged[-1] = merged[-1][:-1]
        elif (
            len(merged) >= 2
            and not is_lit
            and cur_p.startswith(("}", "]", ")"))
            and not tokens[idx_p - 1][0]
            and merged[-1] == ""
            and merged[-2].endswith(",")
        ):
            merged[-2] = merged[-2][:-1]
        merged.append(cur_p)
    compact = "".join(merged).strip()
    return "any" if compact in ("", "any") else compact


def _is_hcl_override_filename(rel_or_name: str) -> bool:
    """Return True if ``rel_or_name`` is a Terraform/OpenTofu override file (`override.*` or `*_override.*`)."""
    nm = PurePosixPath(rel_or_name).name
    for suf in (".tf.json", ".tofu.json", ".tf", ".tofu"):
        if nm.endswith(suf):
            stem = nm[: -len(suf)]
            return stem == "override" or stem.endswith("_override")
    return False


def _filter_hcl_sources_for_flavor(
    sources_by_rel: dict[str, str],
    flavor: str = "opentofu",
) -> dict[str, str]:
    """Filter module configuration files per OpenTofu (`.tofu` shadows `<stem>.tf`) or Terraform (`.tf` only).

    Matches suffixes case-sensitively (`strings.HasSuffix` in OpenTofu/Terraform `parser_config_dir.go`) and
    excludes hidden dotfiles (`IsIgnoredFile`) so inactive `.backup.tf` or `main.TOFU` files never mask active ones.
    """
    if flavor == "terraform":
        return {
            rel: raw
            for rel, raw in sources_by_rel.items()
            if not PurePosixPath(rel).name.startswith(".")
            and PurePosixPath(rel).name.endswith((".tf", ".tf.json"))
            and not PurePosixPath(rel).name.endswith((*_TF_TEST_AND_MOCK_SUFFIXES, ".tfvars.json"))
        }
    tofu_hcl_stems: set[tuple[str, str]] = set()
    tofu_json_stems: set[tuple[str, str]] = set()
    for rel in sources_by_rel:
        p = PurePosixPath(rel)
        nm = p.name
        if nm.startswith("."):
            continue
        parent_s = p.parent.as_posix()
        if nm.endswith(".tofu"):
            tofu_hcl_stems.add((parent_s, nm[:-5]))
        elif nm.endswith(".tofu.json") and not nm.endswith((*_TF_TEST_AND_MOCK_SUFFIXES, ".tfvars.json")):
            tofu_json_stems.add((parent_s, nm[:-10]))
    filtered: dict[str, str] = {}
    for rel, raw in sources_by_rel.items():
        p = PurePosixPath(rel)
        nm = p.name
        if nm.startswith("."):
            continue
        parent_s = p.parent.as_posix()
        if not nm.endswith((".tf", ".tofu", ".tf.json", ".tofu.json")) or nm.endswith(
            (*_TF_TEST_AND_MOCK_SUFFIXES, ".tfvars.json")
        ):
            continue
        if nm.endswith(".tf") and (parent_s, nm[:-3]) in tofu_hcl_stems:
            continue
        if nm.endswith(".tf.json") and (parent_s, nm[:-8]) in tofu_json_stems:
            continue
        filtered[rel] = raw
    return filtered


def _eval_hcl_static_bool(raw_expr: Any, *, default: bool) -> bool:
    """Evaluate a static HCL2 or `.tf.json` boolean expression (including parenthesized/negated literals)."""
    if isinstance(raw_expr, bool):
        return raw_expr
    if not isinstance(raw_expr, str):
        return default
    s = mask_hcl_source(raw_expr, mask_literals=False).strip()
    if s.startswith("${") and s.endswith("}"):
        s = s[2:-1].strip()
    negate = False
    while s:
        if s.startswith("!"):
            negate = not negate
            s = s[1:].strip()
            continue
        if s.startswith("(") and find_matching_delim(s, 0, "(", ")") == len(s) - 1:
            s = s[1:-1].strip()
            continue
        break
    if s in ("true", '"true"'):
        return not negate
    if s in ("false", '"false"'):
        return negate
    return default


def extract_hcl_module_surface(
    sources_by_rel: dict[str, str],
    *,
    flavor: str = "opentofu",
) -> dict[str, Any]:
    """Extract canonical public contract (`variables`, `outputs`, `resources`, `data_sources`, `provider_aliases`)
    across effective `.tf`/`.tofu`/`.tf.json`/`.tofu.json` files in one module directory."""
    variables: dict[str, dict[str, Any]] = {}
    outputs: dict[str, dict[str, Any]] = {}
    resources: dict[str, dict[str, Any]] = {}
    data_sources: set[str] = set()
    provider_aliases: set[str] = set()
    required_providers: set[str] = set()
    origins: dict[str, str] = {}

    eff_sources = _filter_hcl_sources_for_flavor(sources_by_rel, flavor=flavor)
    ordered_eff = sorted(
        eff_sources.items(),
        key=lambda pair: (1 if _is_hcl_override_filename(pair[0]) else 0, PurePosixPath(pair[0]).name, pair[0]),
    )
    for rel, raw in ordered_eff:
        is_ovr = _is_hcl_override_filename(rel)
        if rel.lower().endswith((".tf.json", ".tofu.json")):
            top_objs, _ = _parse_hcl_json_top_objects(raw)
            if not top_objs:
                continue
            for top_obj in top_objs:
                for sec_key, sec_val in top_obj.pairs:
                    if sec_key == "terraform":
                        tf_items = sec_val if isinstance(sec_val, list) else ([sec_val] if isinstance(sec_val, (_HclJsonObj, dict)) else [])
                        for tf_obj in tf_items:
                            tf_pairs = tf_obj.pairs if isinstance(tf_obj, _HclJsonObj) else (list(tf_obj.items()) if isinstance(tf_obj, dict) else [])
                            for tf_k, req_p in tf_pairs:
                                if tf_k != "required_providers":
                                    continue
                                rp_items = req_p if isinstance(req_p, list) else ([req_p] if isinstance(req_p, (_HclJsonObj, dict)) else [])
                                for rp_map in rp_items:
                                    rp_pairs = rp_map.pairs if isinstance(rp_map, _HclJsonObj) else (list(rp_map.items()) if isinstance(rp_map, dict) else [])
                                    for p_key, p_cfg_raw in rp_pairs:
                                        if isinstance(p_key, str) and p_key:
                                            required_providers.add(p_key)
                                        p_cfg = p_cfg_raw.to_merged_dict() if isinstance(p_cfg_raw, _HclJsonObj) else p_cfg_raw
                                        if isinstance(p_cfg, dict):
                                            aliases_raw = p_cfg.get("configuration_aliases")
                                            if isinstance(aliases_raw, list):
                                                for al in aliases_raw:
                                                    if isinstance(al, str) and al.strip():
                                                        provider_aliases.add(al.strip())
                    elif sec_key == "variable":
                        for vname, vcfg in _iter_tf_json_labeled_1(sec_val):
                            sym = f"variable.{vname}"
                            origins.setdefault(sym, rel)
                            val_raw = vcfg.get("validation")
                            v_cnt = len(val_raw) if isinstance(val_raw, list) else (1 if isinstance(val_raw, dict) else 0)
                            v_type_raw = vcfg.get("type")
                            prev_v = variables.get(vname) if is_ovr else None
                            if prev_v is not None:
                                variables[vname] = {
                                    "has_default": True if "default" in vcfg else prev_v["has_default"],
                                    "type": _normalize_hcl_type_expr(v_type_raw if isinstance(v_type_raw, str) else "any") if "type" in vcfg else prev_v["type"],
                                    "nullable": _eval_hcl_static_bool(vcfg.get("nullable"), default=True) if "nullable" in vcfg else prev_v["nullable"],
                                    "sensitive": _eval_hcl_static_bool(vcfg.get("sensitive"), default=False) if "sensitive" in vcfg else prev_v["sensitive"],
                                    "validations": prev_v["validations"] + v_cnt,
                                    "relpath": prev_v["relpath"],
                                    "line": prev_v["line"],
                                }
                            else:
                                variables[vname] = {
                                    "has_default": "default" in vcfg,
                                    "type": _normalize_hcl_type_expr(v_type_raw if isinstance(v_type_raw, str) else "any"),
                                    "nullable": _eval_hcl_static_bool(vcfg.get("nullable"), default=True),
                                    "sensitive": _eval_hcl_static_bool(vcfg.get("sensitive"), default=False),
                                    "validations": v_cnt,
                                    "relpath": rel,
                                    "line": 1,
                                }
                    elif sec_key == "output":
                        for oname, ocfg in _iter_tf_json_labeled_1(sec_val):
                            sym = f"output.{oname}"
                            origins.setdefault(sym, rel)
                            val_s = json.dumps(ocfg.get("value"), sort_keys=True) if "value" in ocfg else ""
                            prev_o = outputs.get(oname) if is_ovr else None
                            if prev_o is not None:
                                outputs[oname] = {
                                    "sensitive": _eval_hcl_static_bool(ocfg.get("sensitive"), default=False) if "sensitive" in ocfg else prev_o["sensitive"],
                                    "branches": len(_HCL_BRANCH_TOKEN_RE.findall(val_s)) if "value" in ocfg else prev_o["branches"],
                                    "relpath": prev_o["relpath"],
                                    "line": prev_o["line"],
                                }
                            else:
                                outputs[oname] = {
                                    "sensitive": _eval_hcl_static_bool(ocfg.get("sensitive"), default=False),
                                    "branches": len(_HCL_BRANCH_TOKEN_RE.findall(val_s)),
                                    "relpath": rel,
                                    "line": 1,
                                }
                    elif sec_key == "resource":
                        for rtype, rname, rcfg in _iter_tf_json_labeled_2(sec_val):
                            sym = f"resource.{rtype}.{rname}"
                            origins.setdefault(sym, rel)
                            cur_rb = len(_HCL_BRANCH_TOKEN_RE.findall(json.dumps(rcfg, sort_keys=True)))
                            prev_r = resources.get(sym) if is_ovr else None
                            if prev_r is not None:
                                resources[sym] = {
                                    "branches": prev_r["branches"] + cur_rb,
                                    "relpath": prev_r["relpath"],
                                    "line": prev_r["line"],
                                }
                            else:
                                resources[sym] = {
                                    "branches": cur_rb,
                                    "relpath": rel,
                                    "line": 1,
                                }
                    elif sec_key == "data":
                        for dtype, dname, _dcfg in _iter_tf_json_labeled_2(sec_val):
                            data_sources.add(f"{dtype}.{dname}")
            continue

        for blk in iter_top_level_hcl_blocks(raw):
            kind, labels = blk["kind"], blk["labels"]
            attrs = extract_top_attributes(blk["raw_body"], blk["masked_body"])
            if kind == "variable" and len(labels) == 1:
                vname = labels[0]
                origins.setdefault(f"variable.{vname}", rel)
                val_blocks = [b for b in iter_top_level_hcl_blocks(blk["raw_body"]) if b["kind"] == "validation"]
                prev_v = variables.get(vname) if is_ovr else None
                if prev_v is not None:
                    variables[vname] = {
                        "has_default": True if "default" in attrs else prev_v["has_default"],
                        "type": _normalize_hcl_type_expr(attrs["type"]) if "type" in attrs else prev_v["type"],
                        "nullable": _eval_hcl_static_bool(attrs["nullable"], default=True) if "nullable" in attrs else prev_v["nullable"],
                        "sensitive": _eval_hcl_static_bool(attrs["sensitive"], default=False) if "sensitive" in attrs else prev_v["sensitive"],
                        "validations": prev_v["validations"] + len(val_blocks),
                        "relpath": prev_v["relpath"],
                        "line": prev_v["line"],
                    }
                else:
                    variables[vname] = {
                        "has_default": "default" in attrs,
                        "type": _normalize_hcl_type_expr(attrs.get("type", "any")),
                        "nullable": _eval_hcl_static_bool(attrs.get("nullable"), default=True),
                        "sensitive": _eval_hcl_static_bool(attrs.get("sensitive"), default=False),
                        "validations": len(val_blocks),
                        "relpath": rel,
                        "line": blk["start_line"],
                    }
            elif kind == "output" and len(labels) == 1:
                oname = labels[0]
                origins.setdefault(f"output.{oname}", rel)
                prev_o = outputs.get(oname) if is_ovr else None
                if prev_o is not None:
                    outputs[oname] = {
                        "sensitive": _eval_hcl_static_bool(attrs["sensitive"], default=False) if "sensitive" in attrs else prev_o["sensitive"],
                        "branches": len(_HCL_BRANCH_TOKEN_RE.findall(blk["masked_body"])) if "value" in attrs else prev_o["branches"],
                        "relpath": prev_o["relpath"],
                        "line": prev_o["line"],
                    }
                else:
                    outputs[oname] = {
                        "sensitive": _eval_hcl_static_bool(attrs.get("sensitive"), default=False),
                        "branches": len(_HCL_BRANCH_TOKEN_RE.findall(blk["masked_body"])),
                        "relpath": rel,
                        "line": blk["start_line"],
                    }
            elif kind == "resource" and len(labels) == 2:
                sym = f"resource.{labels[0]}.{labels[1]}"
                origins.setdefault(sym, rel)
                cur_rb = len(_HCL_BRANCH_TOKEN_RE.findall(blk["masked_body"]))
                prev_r = resources.get(sym) if is_ovr else None
                if prev_r is not None:
                    resources[sym] = {
                        "branches": prev_r["branches"] + cur_rb,
                        "relpath": prev_r["relpath"],
                        "line": prev_r["line"],
                    }
                else:
                    resources[sym] = {
                        "branches": cur_rb,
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
                        sub_clean = mask_hcl_source(sub["raw_body"], mask_literals=False)
                        for m_al in re.finditer(r"configuration_aliases\s*=\s*\[([^\]]*)\]", sub_clean):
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


def find_hcl_symbol_span(file_path: Path, symbol_tail: str, *, root: Path | None = None) -> tuple[int, int] | None:
    """Locate ``(start_line, end_line)`` of ``variable.<n>``, ``output.<n>``, or ``resource.<t>.<n>``."""
    if not symbol_tail:
        return None
    raw = read_contained_hcl_file(file_path, root=root)
    if raw is None:
        return None
    parts = normalize_hcl_symbol_parts(symbol_tail)
    if file_path.name.lower().endswith((".tf.json", ".tofu.json")):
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


def enclosing_hcl_symbol_name(file_path: Path, line_no: int, *, root: Path | None = None) -> str | None:
    """Return the enclosing HCL block symbol (`variable.<n>`, `output.<n>`, `resource.<t>.<n>`) for ``line_no``."""
    if line_no < 1:
        return None
    raw = read_contained_hcl_file(file_path, root=root)
    if raw is None:
        return None
    if file_path.name.lower().endswith((".tf.json", ".tofu.json")):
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
            m_tag = _RO_ASSERT_TAG_RE.search(mask_hcl_source(sub["raw_body"], mask_literals=False))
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


def has_nonempty_hcl_expect_failures(raw_ef_expr: str) -> bool:
    """Return True iff ``raw_ef_expr`` is a bracketed HCL list with at least one non-comment target."""
    s_ef = raw_ef_expr.strip()
    if not (s_ef.startswith("[") and s_ef.endswith("]")):
        return False
    masked_ef, ok_ef = mask_hcl_source_checked(s_ef, mask_literals=True)
    if not ok_ef or find_matching_delim(masked_ef, 0, "[", "]") != len(masked_ef) - 1:
        return False
    inner_ef = masked_ef[1:-1].strip()
    return bool(inner_ef and re.search(r"[A-Za-z_][A-Za-z0-9_-]*", inner_ef))


def _decode_recorded_ro_b64(b64_val: str) -> str | None:
    """Strictly decode and JSON-validate a recorded ``NANOLIZE_RO_REC`` Base64 diagnostic."""
    if not isinstance(b64_val, str) or not b64_val:
        return None
    try:
        raw_bytes = base64.b64decode(b64_val, validate=True)
        decoded_json = raw_bytes.decode("utf-8", errors="strict")
    except (ValueError, UnicodeDecodeError):
        return None
    if not decoded_json or _json_exceeds_max_depth(decoded_json):
        return None
    try:
        json.loads(decoded_json)
    except (ValueError, RecursionError):
        return None
    return decoded_json


def iter_hcl_expect_failure_runs(raw_code: str) -> list[dict[str, str]]:
    """Return `run` blocks declaring non-empty `expect_failures = [...]`."""
    runs: list[dict[str, str]] = []
    for rb in iter_top_level_hcl_blocks(raw_code):
        if rb["kind"] != "run" or len(rb["labels"]) != 1:
            continue
        r_attrs = extract_top_attributes(rb["raw_body"], rb["masked_body"])
        ef_val = r_attrs.get("expect_failures", "").strip()
        if has_nonempty_hcl_expect_failures(ef_val):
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
                f'    error_message = "NANOLIZE_RO_REC:{idx}:${{base64encode({json_expr})}}:END_RO"\n'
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


def _unescape_hcl_template_markers(s: str) -> str:
    """Unescape HCL2 string template escapes (`$${` -> `${`, `%%{` -> `%{`, `$$$${` -> `$${`)."""
    if "$$" in s:
        s = re.sub(r"(\$\$)+(?=\{)", lambda m: "$" * (len(m.group(0)) // 2), s)
    if "%%" in s:
        s = re.sub(r"(%%)+(?=\{)", lambda m: "%" * (len(m.group(0)) // 2), s)
    return s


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
                if isinstance(decoded, str):
                    decoded = unicodedata.normalize("NFC", _unescape_hcl_template_markers(decoded))
                    if decoded.startswith("./"):
                        norm = posixpath.normpath(decoded)
                        if norm not in ("", ".", "..") and not norm.startswith("../"):
                            targets.add(decoded)
    return targets


def validate_local_module_source_expr(
    raw_src_expr: str,
    excluded_prefixes: set[str],
    *,
    caller_rel_dir: str = ".",
    unescape_templates: bool = True,
) -> str | None:
    """Strictly allowlist ``module { source = "./..." | "../..." }`` to plain single-line repo-contained local paths."""
    src_expr = raw_src_expr.strip()
    if not src_expr or "\n" in src_expr or "\r" in src_expr:
        return "external_module_network_source"
    if not (len(src_expr) >= 2 and src_expr[0] == '"' and src_expr[-1] == '"'):
        return "external_module_network_source"
    if unescape_templates:
        inner_m, ok_s = mask_hcl_source_checked(src_expr, mask_literals=True)
        if not ok_s or inner_m.strip('"').strip():
            return "external_module_network_source"
    try:
        decoded_raw = json.loads(src_expr)
    except ValueError:
        return "external_module_network_source"
    if not isinstance(decoded_raw, str) or not decoded_raw.strip():
        return "external_module_network_source"
    decoded = unicodedata.normalize(
        "NFC",
        _unescape_hcl_template_markers(decoded_raw) if unescape_templates else decoded_raw,
    )
    if "\\" in decoded or decoded.startswith("/"):
        return "escaped_module_source"
    if not decoded.startswith(("./", "../")):
        return "external_module_network_source"
    base_rel = "." if caller_rel_dir in ("", ".") else posixpath.normpath(caller_rel_dir)
    if base_rel == ".." or base_rel.startswith(("../", "/")):
        return "escaped_module_source"
    norm = posixpath.normpath(posixpath.join(base_rel, decoded))
    if norm in ("", "..") or norm.startswith(("../", "/")):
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
        except (ValueError, RecursionError):
            errs.append(
                '`mock_data "aws_iam_policy_document"` `defaults.json` literal is not valid JSON.'
            )
    return errs


def _hcl_flavor_for_executable(tf_bin: str | None) -> str:
    if tf_bin and Path(str(tf_bin)).name.lower().startswith("terraform"):
        return "terraform"
    return "opentofu"


def validate_contained_terraform_module_tree(
    tree_root: Path,
    start_subdirs: tuple[str, ...] | list[str] = (".",),
    *,
    flavor: str = "opentofu",
) -> tuple[str | None, bool]:
    """Recursively verify that ``tree_root`` and all reachable local child modules contain only
    readable, non-symlink `.tf`/`.tf.json`/`.tfvars` files and strictly contained `./` or `../` local module sources.

    Returns ``(error_message_or_None, saw_any_module_call)``.
    """
    from collections import deque

    tree_p = Path(tree_root)
    try:
        if tree_p.is_symlink() or not tree_p.is_dir():
            return "Repository root is missing or symlinked.", False
        tree_real = tree_p.resolve(strict=True)
    except (OSError, RuntimeError):
        return "Repository root could not be resolved.", False

    queue: deque[str] = deque()
    for raw_sub in (start_subdirs or (".",)):
        if not isinstance(raw_sub, str) or "\x00" in raw_sub or "\\" in raw_sub:
            return f"Invalid module directory `{raw_sub}`.", False
        resolved_start = resolve_contained_hcl_dir(tree_p, "." if raw_sub == "" else raw_sub)
        if resolved_start is None:
            return f"Module directory `{raw_sub}` is missing or traverses a symlink.", False
        queue.append(resolved_start)

    visited: set[str] = set()
    saw_module = False
    while queue:
        rel_d = queue.popleft()
        if rel_d in visited:
            continue
        if len(visited) >= 128:
            return "Local module graph exceeds 128 directories.", saw_module
        visited.add(rel_d)
        if not is_contained_hcl_dir(tree_p, rel_d):
            return f"Module directory `{rel_d}` is missing or traverses a symlink.", saw_module
        mod_dir = tree_real if rel_d in ("", ".") else (tree_real / rel_d)
        try:
            entries = sorted(mod_dir.iterdir())
        except OSError:
            return f"Module directory `{rel_d}` is unreadable.", saw_module
        base_prefix = "." if rel_d in ("", ".") else rel_d
        cfg_raw_by_name: dict[str, str] = {}
        for entry in entries:
            if not entry.is_symlink() and entry.is_dir():
                continue
            ename = entry.name
            elower = ename.lower()
            is_tf_cfg = elower.endswith((".tf", ".tofu")) or (
                elower.endswith((".tf.json", ".tofu.json"))
                and not elower.endswith((".tftest.json", ".tofutest.json", ".tfvars.json"))
            )
            is_tfvars = elower.endswith((".tfvars", ".tfvars.json"))
            if not (is_tf_cfg or is_tfvars):
                continue
            raw = read_contained_hcl_file(entry, root=tree_p)
            if raw is None:
                return f"Configuration file `{base_prefix}/{ename}` is symlinked, unreadable, or exceeds size limit.", saw_module
            if is_tf_cfg:
                cfg_raw_by_name[ename] = raw

        active_cfgs = _filter_hcl_sources_for_flavor(cfg_raw_by_name, flavor=flavor)
        ordered_active = sorted(
            active_cfgs.items(),
            key=lambda pair: (1 if _is_hcl_override_filename(pair[0]) else 0, pair[0]),
        )
        base_module_names: set[str] = set()
        for ename, raw in ordered_active:
            is_ovr_cfg = _is_hcl_override_filename(ename)
            elower = ename.lower()
            if elower.endswith((".tf.json", ".tofu.json")):
                top_objs, j_err = _parse_hcl_json_top_objects(raw)
                if top_objs is None:
                    return f"{j_err} in `{base_prefix}/{ename}`.", saw_module
                mod_sections: list[Any] = []
                for top_obj in top_objs:
                    for k_obj, v_obj in top_obj.pairs:
                        if k_obj == "module":
                            mod_sections.append(v_obj)
                        elif k_obj.lower() == "module":
                            return f"Ambiguous case-variant `module` key in `{base_prefix}/{ename}`.", saw_module
                for mod_sec in mod_sections:
                    sec_items = mod_sec if isinstance(mod_sec, list) else [mod_sec]
                    for sec_obj in sec_items:
                        if not isinstance(sec_obj, _HclJsonObj):
                            return f"Malformed `module` section in `{base_prefix}/{ename}`.", saw_module
                        for mlbl, mbody in sec_obj.pairs:
                            saw_module = True
                            body_items = mbody if isinstance(mbody, list) else [mbody]
                            for b_item in body_items:
                                if not isinstance(b_item, _HclJsonObj):
                                    return f"Malformed `module` block in `{base_prefix}/{ename}`.", saw_module
                                src_vals = [v for k, v in b_item.pairs if k.lower() == "source"]
                                if not src_vals and is_ovr_cfg and isinstance(mlbl, str) and mlbl in base_module_names:
                                    continue
                                if len(src_vals) != 1 or not isinstance(src_vals[0], str):
                                    return f"Missing or duplicate `source` in `{base_prefix}/{ename}` `module` block.", saw_module
                                src_v = src_vals[0]
                                raw_nfc = unicodedata.normalize("NFC", src_v)
                                unesc_nfc = unicodedata.normalize("NFC", _unescape_hcl_template_markers(src_v))
                                raw_joined_raw = raw_nfc if base_prefix in ("", ".") else f"{base_prefix}/{raw_nfc}"
                                raw_joined_unesc = unesc_nfc if base_prefix in ("", ".") else f"{base_prefix}/{unesc_nfc}"
                                if elower.endswith(".tofu.json"):
                                    if validate_local_module_source_expr(
                                        json.dumps(src_v), set(), caller_rel_dir=base_prefix, unescape_templates=True
                                    ):
                                        return f"Unconfined or non-local module source `{src_v}` in `{base_prefix}/{ename}`.", saw_module
                                    cand_raw_paths = [raw_joined_unesc]
                                elif flavor == "terraform" or raw_nfc == unesc_nfc:
                                    if validate_local_module_source_expr(
                                        json.dumps(src_v), set(), caller_rel_dir=base_prefix, unescape_templates=False
                                    ):
                                        return f"Unconfined or non-local module source `{src_v}` in `{base_prefix}/{ename}`.", saw_module
                                    cand_raw_paths = [raw_joined_raw]
                                else:
                                    # `.tf.json` under OpenTofu/default flavor: OpenTofu unescapes `source` while
                                    # Terraform 1.9 preserves JSON strings verbatim; never drop an existing
                                    # symlinked/uncontained decoded or raw target before step-by-step containment check.
                                    err_raw = validate_local_module_source_expr(
                                        json.dumps(src_v), set(), caller_rel_dir=base_prefix, unescape_templates=False
                                    )
                                    err_unesc = validate_local_module_source_expr(
                                        json.dumps(src_v), set(), caller_rel_dir=base_prefix, unescape_templates=True
                                    )
                                    if err_raw or err_unesc:
                                        return f"Unconfined or non-local module source `{src_v}` in `{base_prefix}/{ename}`.", saw_module

                                    def _raw_path_touches_disk_or_symlink(rel_raw_p: str) -> bool:
                                        if rel_raw_p.startswith("/"):
                                            return False
                                        stack_p: list[str] = []
                                        for seg_p in rel_raw_p.split("/"):
                                            if seg_p in ("", "."):
                                                continue
                                            if seg_p == "..":
                                                if not stack_p:
                                                    return False
                                                stack_p.pop()
                                                continue
                                            cur_p = tree_p.joinpath(*stack_p, seg_p)
                                            if os.path.islink(cur_p):
                                                return True
                                            if not os.path.lexists(cur_p):
                                                return False
                                            stack_p.append(seg_p)
                                        return os.path.lexists(tree_p.joinpath(*stack_p))

                                    cand_raw_paths = []
                                    if _raw_path_touches_disk_or_symlink(raw_joined_unesc):
                                        cand_raw_paths.append(raw_joined_unesc)
                                    if _raw_path_touches_disk_or_symlink(raw_joined_raw) and raw_joined_raw not in cand_raw_paths:
                                        cand_raw_paths.append(raw_joined_raw)
                                    if not cand_raw_paths:
                                        cand_raw_paths.append(raw_joined_unesc)
                                for cand_raw_p in cand_raw_paths:
                                    child_rel = resolve_contained_hcl_dir(tree_p, cand_raw_p)
                                    if child_rel is None:
                                        return f"Module source `{src_v}` in `{base_prefix}/{ename}` escapes repository or traverses symlink.", saw_module
                                    if child_rel not in visited:
                                        queue.append(child_rel)
                                if not is_ovr_cfg and isinstance(mlbl, str) and mlbl:
                                    base_module_names.add(mlbl)
                continue

            masked_tf, lex_ok = mask_hcl_source_checked(raw, mask_literals=True)
            if not lex_ok:
                return f"Unterminated string, comment, or heredoc in `{base_prefix}/{ename}`.", saw_module
            blocks = iter_top_level_hcl_blocks(raw)
            rem_chars = list(masked_tf)
            for blk in blocks:
                for k_i in range(blk["start_offset"], blk["close_brace"] + 1):
                    if rem_chars[k_i] != "\n":
                        rem_chars[k_i] = " "
            if re.search(r"\bmodule\b", "".join(rem_chars)):
                return f"Unparsed `module` declaration in `{base_prefix}/{ename}`.", saw_module
            for blk in blocks:
                if blk["kind"] == "module":
                    saw_module = True
                    mlbl_hcl = blk["labels"][0] if len(blk["labels"]) == 1 else ""
                    b_attrs = extract_top_attributes(blk["raw_body"], blk["masked_body"])
                    if "source" not in b_attrs:
                        if re.search(r"\bsource\b", blk["masked_body"]):
                            return f"Unparsed `source` attribute in `{base_prefix}/{ename}` `module` block.", saw_module
                        if is_ovr_cfg and mlbl_hcl and mlbl_hcl in base_module_names:
                            continue
                    raw_src = b_attrs.get("source", "")
                    if validate_local_module_source_expr(raw_src, set(), caller_rel_dir=base_prefix):
                        return f"Unconfined or non-local module source in `{base_prefix}/{ename}`.", saw_module
                    src_str = unicodedata.normalize("NFC", _unescape_hcl_template_markers(json.loads(raw_src.strip())))
                    raw_joined_hcl = src_str if base_prefix in ("", ".") else f"{base_prefix}/{src_str}"
                    child_rel = resolve_contained_hcl_dir(tree_p, raw_joined_hcl)
                    if child_rel is None:
                        return f"Module source `{src_str}` in `{base_prefix}/{ename}` escapes repository or traverses symlink.", saw_module
                    if not is_ovr_cfg and mlbl_hcl:
                        base_module_names.add(mlbl_hcl)
                    if child_rel not in visited:
                        queue.append(child_rel)
    return None, saw_module


def _preflight_gate1_safety(
    probe_src: str,
    orig_dir: Path,
    cand_dir: Path,
    *,
    flavor: str = "opentofu",
) -> list[str]:
    """Enforce mandatory Gate 1 safety and module-path confinement before any helper execution."""
    if not isinstance(probe_src, str) or not probe_src.strip():
        return ["Probe file is empty."]
    if len(probe_src) > 65536:
        return ["Probe exceeds 64 KiB limit."]
    masked, ok = mask_hcl_source_checked(probe_src, mask_literals=True)
    if not ok:
        return ["Unterminated HCL string, interpolation, or heredoc literal."]
    nc_masked = mask_hcl_source(probe_src, mask_literals=False)
    errors: list[str] = []
    if _HCL_PRIVATE_LOCAL_REF_RE.search(masked):
        errors.append("Gate 1 violation: private `local.*` reference is forbidden in differential probes.")
    if _HCL_FORBIDDEN_CALL_RE.search(masked) or _HCL_FORBIDDEN_PROVISIONER_RE.search(nc_masked):
        errors.append("Gate 1 violation: file/path/network functions and exec/http/external provisioners or data sources are forbidden.")
    blocks = iter_top_level_hcl_blocks(probe_src)
    rem_top = list(masked)
    for blk in blocks:
        for k in range(blk["start_offset"], blk["close_brace"] + 1):
            if rem_top[k] != "\n":
                rem_top[k] = " "
    if "".join(rem_top).strip():
        errors.append("Gate 1 violation: unparsed top-level syntax outside allowed `.tftest.hcl` blocks.")
    for blk in blocks:
        if blk["kind"] not in _HCL_ALLOWED_TOP_TEST_BLOCKS:
            errors.append(f"Gate 1 violation: disallowed top-level block `{blk['kind']}`.")
        elif blk["kind"] != "run":
            b_attrs = extract_top_attributes(blk["raw_body"], blk["masked_body"])
            if "source" in b_attrs:
                src_err = validate_local_module_source_expr(b_attrs["source"], set())
                if src_err:
                    errors.append(f"Gate 1 violation: invalid module source ({src_err}).")
    if any(b["kind"] == "run" and len(b["labels"]) != 1 for b in blocks):
        errors.append("Gate 1 violation: every `run` block must have exactly one label.")
    runs = [b for b in blocks if b["kind"] == "run" and len(b["labels"]) == 1]
    if not runs:
        errors.append('Probe must define at least one `run "<name>" { command = plan ... }` block.')
    probe_subdirs = ["."]
    for rb in runs:
        r_attrs = extract_top_attributes(rb["raw_body"], rb["masked_body"])
        if r_attrs.get("command", "").strip() != "plan":
            errors.append(f"Gate 1 violation: run `{rb['labels'][0]}` must declare `command = plan` (`apply` is forbidden).")
        run_sub_blks = iter_top_level_hcl_blocks(rb["raw_body"])
        rem_run = list(rb["masked_body"])
        for sb in run_sub_blks:
            for k_r in range(sb["start_offset"], sb["close_brace"] + 1):
                if rem_run[k_r] != "\n":
                    rem_run[k_r] = " "
        if re.search(r"\bmodule\b(?!\s*\.)", "".join(rem_run)):
            errors.append(f"Gate 1 violation: unparsed `module` declaration inside run `{rb['labels'][0]}`.")
        for sb in run_sub_blks:
            if sb["kind"] == "module":
                m_attrs = extract_top_attributes(sb["raw_body"], sb["masked_body"])
                raw_src = m_attrs.get("source", "")
                src_err = validate_local_module_source_expr(raw_src, set())
                if src_err:
                    errors.append(f"Gate 1 violation: run `{rb['labels'][0]}` has invalid module source ({src_err}).")
                else:
                    dec_sub = unicodedata.normalize("NFC", _unescape_hcl_template_markers(json.loads(raw_src.strip())))
                    if dec_sub not in probe_subdirs:
                        probe_subdirs.append(dec_sub)
                    for side_name, side_dir in (("original", orig_dir), ("candidate", cand_dir)):
                        if side_dir.exists() and resolve_contained_hcl_dir(side_dir, dec_sub) is None:
                            errors.append(f"Gate 1 violation: submodule `{dec_sub}` is missing or traverses a symlink in `{side_name}`.")
    for side_name, side_dir in (("original", orig_dir), ("candidate", cand_dir)):
        if side_dir.exists():
            tree_err, _ = validate_contained_terraform_module_tree(side_dir, probe_subdirs, flavor=flavor)
            if tree_err is not None:
                errors.append(f"Gate 1 violation in `{side_name}`: {tree_err}")
    return errors


def _static_preflight_audit(
    probe_src: str,
    orig_dir: Path,
    cand_dir: Path,
    *,
    flavor: str = "opentofu",
) -> list[str]:
    errors = _preflight_gate1_safety(probe_src, orig_dir, cand_dir, flavor=flavor)
    if errors:
        return errors
    blocks = iter_top_level_hcl_blocks(probe_src)
    runs = [b for b in blocks if b["kind"] == "run" and len(b["labels"]) == 1]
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
        mod_sub = "."
        run_vars = set(top_vars)
        for sb in iter_top_level_hcl_blocks(rb["raw_body"]):
            if sb["kind"] == "variables":
                run_vars.update(extract_top_attributes(sb["raw_body"], sb["masked_body"]).keys())
            elif sb["kind"] == "module":
                raw_src = extract_top_attributes(sb["raw_body"], sb["masked_body"]).get("source", "").strip()
                if not validate_local_module_source_expr(raw_src, set()):
                    mod_sub = posixpath.normpath(
                        unicodedata.normalize("NFC", _unescape_hcl_template_markers(json.loads(raw_src)))
                    )
        if not is_contained_hcl_dir(orig_dir, mod_sub):
            errors.append(f"Run `{rb['labels'][0]}` submodule `{mod_sub}` is not a contained directory in `original`.")
            continue
        mod_root = orig_dir if mod_sub == "." else (orig_dir / mod_sub)
        orig_sources: dict[str, str] = {}
        for p in sorted(mod_root.iterdir()):
            if not p.is_symlink() and p.is_dir():
                continue
            if p.name.lower().endswith((".tf", ".tf.json", ".tofu", ".tofu.json")) and not p.name.lower().endswith((".tftest.json", ".tofutest.json", ".tfvars.json")):
                txt = read_contained_hcl_file(p, root=orig_dir)
                if txt is not None:
                    orig_sources[p.name] = txt
        cand_sources: dict[str, str] = {}
        if is_contained_hcl_dir(cand_dir, mod_sub):
            cand_mod_root = cand_dir if mod_sub == "." else (cand_dir / mod_sub)
            for p in sorted(cand_mod_root.iterdir()):
                if not p.is_symlink() and p.is_dir():
                    continue
                if p.name.lower().endswith((".tf", ".tf.json", ".tofu", ".tofu.json")) and not p.name.lower().endswith((".tftest.json", ".tofutest.json", ".tfvars.json")):
                    txt = read_contained_hcl_file(p, root=cand_dir)
                    if txt is not None:
                        cand_sources[p.name] = txt
        if orig_sources:
            surf = extract_hcl_module_surface(orig_sources, flavor=flavor)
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
                all_data |= set(extract_hcl_module_surface(cand_sources, flavor=flavor)["data_sources"])
            if any(ds.startswith("aws_iam_policy_document.") for ds in all_data) and "aws_iam_policy_document" not in mocked_data_types:
                errors.append(
                    'Module evaluates `data "aws_iam_policy_document"`: add `mock_data "aws_iam_policy_document" '
                    '{ defaults = { json = "{\\"Version\\":\\"2012-10-17\\",\\"Statement\\":[]}" } }` inside `mock_provider "aws"` '
                    "so downstream IAM/SNS policy JSON validators do not fail with PlanError."
                )
    if not (iter_ro_macros_and_tagged_asserts(probe_src) or iter_hcl_expect_failure_runs(probe_src)):
        errors.append('Probe must include `ro_check("lbl", expr)`, `error_message = "ref_oracle:lbl"`, or `expect_failures = [...]`.')
    return errors


def _run_tofu(
    tf_bin: str,
    tree: Path,
    probe_text: str,
    timeout_sec: int,
    *,
    trusted_provider_root: Path | None = None,
) -> tuple[int, str]:
    import shutil as _shutil
    import subprocess
    import tempfile

    sub_targets = [".", *sorted(extract_probe_submodule_targets(probe_text))]
    tree_err, _ = validate_contained_terraform_module_tree(
        Path(tree),
        sub_targets,
        flavor=_hcl_flavor_for_executable(tf_bin),
    )
    if tree_err is not None:
        return 1, f"GATE 1 REJECTED: {tree_err}"
    src_tree = Path(tree).resolve(strict=True)
    stage = Path(tempfile.mkdtemp(prefix="ro-tf-"))
    meta_stage = Path(tempfile.mkdtemp(prefix="ro-tf-meta-"))
    try:
        pt_dir = stage / ".pt"
        tf_home = meta_stage / "tfh"
        empty_plug = tf_home / "empty-plugins"
        empty_plug.mkdir(parents=True, exist_ok=True)
        for cur_d, dirs, files in os.walk(src_tree, followlinks=False):
            cur_p = Path(cur_d)
            rel_d = cur_p.relative_to(src_tree)
            dirs[:] = [
                d for d in dirs
                if d not in (".terraform", ".terragrunt-cache", ".git", ".tfh", ".pt")
                and not d.startswith(".nanolize")
                and not (cur_p / d).is_symlink()
            ]
            dst_d = stage / rel_d
            dst_d.mkdir(parents=True, exist_ok=True)
            for fn in files:
                if (
                    fn in (".tfh", ".pt")
                    or fn.startswith(".nanolize")
                    or fn.lower().endswith(_TF_TEST_AND_MOCK_SUFFIXES)
                ):
                    continue
                sp = cur_p / fn
                if sp.is_symlink():
                    continue
                try:
                    st_m = sp.lstat().st_mode
                except OSError:
                    continue
                if stat.S_ISREG(st_m):
                    _shutil.copy2(sp, dst_d / fn)
        pt_dir.mkdir(parents=True, exist_ok=True)
        has_valid_prov = False
        prov_dir: Path | None = None
        if trusted_provider_root is not None and not Path(trusted_provider_root).is_symlink():
            try:
                prov_root_real = Path(trusted_provider_root).resolve(strict=True)
                tf_meta = prov_root_real / ".terraform"
                cand_prov = tf_meta / "providers"
                if (
                    not tf_meta.is_symlink()
                    and cand_prov.is_dir()
                    and not cand_prov.is_symlink()
                    and cand_prov.resolve(strict=True).is_relative_to(prov_root_real)
                ):
                    has_valid_prov = True
                    prov_dir = cand_prov
            except (OSError, RuntimeError, ValueError):
                has_valid_prov = False
        if has_valid_prov and prov_dir is not None:
            (stage / ".terraform").mkdir(exist_ok=True)
            os.symlink(prov_dir, stage / ".terraform" / "providers")
        mirror_abs = (stage / ".terraform" / "providers").resolve() if has_valid_prov else empty_plug.resolve()
        plugin_arg = ".terraform/providers" if has_valid_prov else str(empty_plug.resolve())
        rc_file = tf_home / "empty.tofurc"
        rc_file.write_text(
            f"provider_installation {{\n  filesystem_mirror {{\n    path = {json.dumps(str(mirror_abs))}\n  }}\n}}\n",
            encoding="utf-8",
        )
        tdir = stage / ".nanolize_diff_tftest"
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "probe.tftest.hcl").write_text(probe_text, encoding="utf-8")
        safe_env_keys = (
            "PATH", "USERPROFILE", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT",
            "LANG", "LC_ALL", "LC_CTYPE", "SSL_CERT_FILE", "SSL_CERT_DIR",
        )
        env = {k: os.environ[k] for k in safe_env_keys if k in os.environ}
        env.update({
            "TMPDIR": ".pt",
            "HOME": str(tf_home),
            "TF_DATA_DIR": ".terraform",
            "TF_CLI_CONFIG_FILE": str(rc_file),
            "TF_PLUGIN_CACHE_DIR": "",
            "TF_PLUGIN_CACHE_MAY_BREAK_DEPENDENCY_LOCK_FILE": "",
            "TF_CLI_ARGS": "",
            "TF_CLI_ARGS_init": "",
            "TF_CLI_ARGS_test": "",
            "TF_CLI_ARGS_plan": "",
            "TF_CLI_ARGS_apply": "",
            "TF_IN_AUTOMATION": "1",
            "CHECKPOINT_DISABLE": "1",
        })
        test_cmd = [
            tf_bin,
            "test",
            "-test-directory=.nanolize_diff_tftest",
            "-filter=.nanolize_diff_tftest/probe.tftest.hcl",
            "-no-color",
            "-json",
        ]
        proc = subprocess.run(
            test_cmd,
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
            init_cmd = [
                tf_bin, "init", "-backend=false", f"-plugin-dir={plugin_arg}",
                "-test-directory=.nanolize_diff_tftest", "-no-color",
            ]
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
                test_cmd,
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
        _shutil.rmtree(meta_stage, ignore_errors=True)


def _live_oracle_cli_main(argv: list[str] | None = None) -> int:
    import shutil as _shutil
    import sys as _sys

    args = list(_sys.argv if argv is None else argv)
    if len(args) < 2:
        print("Usage: python3 ref_oracle_tf.py <probe.tftest.hcl> [tofu_or_terraform_bin]", file=_sys.stderr)
        return 2
    timeout_sec = max(10, int(float(os.environ.get("NANOLIZE_TF_TIMEOUT", "80"))))
    probe_src = read_contained_hcl_file(Path(args[1]), max_bytes=65536)
    if probe_src is None:
        print("GATE 1 REJECTED: probe file is unreadable, symlinked, or exceeds 64 KiB.", file=_sys.stderr)
        return 1
    tf_bin = args[2] if len(args) >= 3 else (_shutil.which("tofu") or _shutil.which("terraform") or "tofu")
    tf_flavor = _hcl_flavor_for_executable(tf_bin)
    gate1_errs = _preflight_gate1_safety(probe_src, Path("original"), Path("candidate"), flavor=tf_flavor)
    if gate1_errs:
        print("GATE 1 REJECTED:\n- " + "\n- ".join(gate1_errs), file=_sys.stderr)
        return 1
    pass_code, items = compile_hcl_probe(probe_src, "passthrough")
    rc_o, out_o = _run_tofu(tf_bin, Path("original"), pass_code, timeout_sec, trusted_provider_root=Path("original"))
    if rc_o != 0:
        if _is_plugin_ipc_blocked(out_o):
            pf_errs = _static_preflight_audit(probe_src, Path("original"), Path("candidate"), flavor=tf_flavor)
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
        rec_rc, rec_out = _run_tofu(tf_bin, Path("original"), rec_code, timeout_sec, trusted_provider_root=Path("original"))
        captured = {int(m.group(1)): m.group(2) for m in _RO_RECORD_DIAG_RE.finditer(rec_out)}
        if (
            rec_rc == 124
            or len(captured) != len(items)
            or any(idx not in captured or _decode_recorded_ro_b64(captured[idx]) is None for idx in range(len(items)))
        ):
            print("ORIGINAL RECORD FAILED:", rec_out, file=_sys.stderr)
            return 124 if rec_rc == 124 else 1
        steps = [{"idx": idx, "b64": captured[idx]} for idx in range(len(items))]
    ver_code, _ = compile_hcl_probe(probe_src, "verify", snapshot={"steps": steps})
    rc_c, out_c = _run_tofu(tf_bin, Path("candidate"), ver_code, timeout_sec, trusted_provider_root=Path("original"))
    if rc_c == 124:
        print("CANDIDATE TIMED OUT:", out_c, file=_sys.stderr)
        return 124
    if rc_c != 0 and _is_plugin_ipc_blocked(out_c):
        print("CANDIDATE PLUGIN IPC BLOCKED:", out_c, file=_sys.stderr)
        return 1
    print(f"ORIGINAL=PASS CANDIDATE={'PASS' if rc_c == 0 else 'FAIL'}")
    if rc_c != 0:
        print(out_c)
    return 0 if rc_c != 0 else 3


def build_live_tf_oracle_helper_source() -> str:
    """Assemble ``ref_oracle_tf.py`` directly from real `hcl_oracle.py` functions (zero string-embedded programs)."""
    shared_fns = "\n\n".join(
        inspect.getsource(fn)
        for fn in (
            read_contained_hcl_file,
            resolve_contained_hcl_dir,
            is_contained_hcl_dir,
            _is_valid_hcl_ident,
            mask_hcl_source_checked,
            mask_hcl_source,
            find_matching_delim,
            _parse_block_labels,
            iter_top_level_hcl_blocks,
            extract_top_attributes,
            _hcl_json_to_plain,
            _HclJsonObj,
            _parse_hcl_json_top_objects,
            _iter_tf_json_labeled_1,
            _iter_tf_json_labeled_2,
            _json_exceeds_max_depth,
            _normalize_hcl_type_expr,
            _is_hcl_override_filename,
            _filter_hcl_sources_for_flavor,
            _eval_hcl_static_bool,
            extract_hcl_module_surface,
            _unwrap_can_jsonencode,
            iter_ro_macros_and_tagged_asserts,
            has_nonempty_hcl_expect_failures,
            _decode_recorded_ro_b64,
            iter_hcl_expect_failure_runs,
            compile_hcl_probe,
            _unescape_hcl_template_markers,
            extract_probe_submodule_targets,
            validate_local_module_source_expr,
            _hcl_flavor_for_executable,
            validate_contained_terraform_module_tree,
            _is_plugin_ipc_blocked,
            _extract_hcl_object_entries,
            _validate_iam_policy_mock_block,
            _preflight_gate1_safety,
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
            ("_HCL_FORBIDDEN_CALL_RE", _HCL_FORBIDDEN_CALL_RE),
            ("_HCL_FORBIDDEN_PROVISIONER_RE", _HCL_FORBIDDEN_PROVISIONER_RE),
            ("_HCL_PRIVATE_LOCAL_REF_RE", _HCL_PRIVATE_LOCAL_REF_RE),
        )
    )
    const_defs = (
        f"MAX_HCL_SOURCE_BYTES = {MAX_HCL_SOURCE_BYTES}\n"
        f"_GO_TRIM_SPACE_CHARS = {_GO_TRIM_SPACE_CHARS!r}\n"
        f"_HCL_ALLOWED_TOP_TEST_BLOCKS = frozenset({sorted(_HCL_ALLOWED_TOP_TEST_BLOCKS)!r})\n"
        f"_TF_TEST_AND_MOCK_SUFFIXES = {_TF_TEST_AND_MOCK_SUFFIXES!r}\n"
    )
    return (
        '#!/usr/bin/env python3\n'
        '"""Workspace helper for bilateral offline Terraform/OpenTofu RefOracle probe verification."""\n'
        "from __future__ import annotations\n\n"
        "import base64\n"
        "import json\n"
        "import os\n"
        "from pathlib import Path, PurePosixPath\n"
        "import posixpath\n"
        "import re\n"
        "import stat\n"
        "from typing import Any\n"
        "import unicodedata\n\n"
        + const_defs
        + regex_defs
        + "\n\n"
        + shared_fns
        + "\n\n\ndef main() -> int:\n    return _live_oracle_cli_main()\n\n\nif __name__ == \"__main__\":\n    raise SystemExit(main())\n"
    )
