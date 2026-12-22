# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Original documentation files referenced by verifier-kept or carried build manifests."""

from __future__ import annotations

import configparser
import fnmatch
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import tomllib

from .repository import classify, is_skipped_dir

_BUILD_MANIFEST_NAMES = frozenset({
    "cmakelists.txt",
    "cargo.toml",
    "pyproject.toml",
    "setup.cfg",
    "package.json",
    "meson.build",
})
_CMAKE_VAR_REF = re.compile(r"\$\{([A-Za-z0-9_]+)\}")
_CMAKE_SET = re.compile(
    r"(?im)^\s*(?:set|get_filename_component)\s*\(\s*([A-Za-z0-9_]+)\s+(\"[^\"\n]+\"|[^\s()#]+)"
)
_CMAKE_DOC_CALL = re.compile(
    r"(?is)\b(?:set\s*\(\s*(?:CPACK_PACKAGE_DESCRIPTION_FILE|CPACK_RESOURCE_FILE_README"
    r"|CPACK_RESOURCE_FILE_LICENSE|CPACK_RESOURCE_FILE_WELCOME)\b"
    r"|configure_file\s*\("
    r"|install\s*\(\s*FILES\b)([^()]*)\)"
)
_CMAKE_TOKEN = re.compile(r"\"([^\"\n]+)\"|([^\s()#\"]+)")
_MESON_DOC_CALL = re.compile(r"(?is)\b(?:install_data|files)\s*\(([^()]*)\)")
_QUOTED_STRING = re.compile(r"['\"]([^'\"\n]+)['\"]")


def is_build_manifest(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    return name in _BUILD_MANIFEST_NAMES or name.endswith(".cmake")


def is_documentation_file(path: str) -> bool:
    from . import code_size

    pure = PurePosixPath(path)
    suffix = pure.suffix.lower()
    return (
        suffix in code_size.DOCUMENT_SUFFIXES
        or suffix in {"", ".txt"} and pure.stem.lower() in code_size.DOCUMENT_NAMES
    )


def _kept_unmeasured_build_manifests(root: Path) -> set[str]:
    """Build manifests inside unmeasured/output directories that ``rewrite.integrate`` keeps
    untouched in every candidate (such as ``build/cmake/CMakeLists.txt``)."""
    from . import rewrite

    found: set[str] = set()
    for directory, dirs, names in os.walk(root):
        base = Path(directory)
        parts = base.relative_to(root).parts
        if parts and ("CMakeCache.txt" in names or "CACHEDIR.TAG" in names):
            dirs[:] = []
            continue
        kept_dirs = []
        for d in sorted(dirs):
            if d in {"CMakeFiles", "_deps", "node_modules", "__pycache__"} or (base / d).is_symlink():
                continue
            kind = rewrite._directory_kind(root, parts + (d,))
            if kind in {"private", "runtime"}:
                continue
            if not parts and kind == "normal":
                continue
            kept_dirs.append(d)
        dirs[:] = kept_dirs
        if not parts:
            continue
        if rewrite._directory_kind(root, parts) not in {"output", "unmeasured"}:
            continue
        for name in names:
            if rewrite._private_name(name):
                continue
            rel = PurePosixPath(*parts, name).as_posix()
            if is_build_manifest(rel) and rewrite._ordinary_file(base / name):
                found.add(rel)
    return found


def _cmake_referenced_paths(text: str, base_dir: str) -> list[str]:
    clean_lines = []
    for line in text.splitlines():
        in_quote = False
        out = []
        for ch in line:
            if ch == '"':
                in_quote = not in_quote
            elif ch == "#" and not in_quote:
                break
            out.append(ch)
        clean_lines.append("".join(out))
    cleaned = "\n".join(clean_lines)

    cur = "." if base_dir in ("", ".") else base_dir
    raw_defs: list[tuple[str, str]] = []
    for match in _CMAKE_SET.finditer(cleaned):
        var_name, raw_val = match.group(1), match.group(2).strip('"')
        raw_defs.append((var_name, raw_val))

    def _resolve_vars(proj_dir: str) -> dict[str, str]:
        variables: dict[str, str] = {
            "CMAKE_CURRENT_SOURCE_DIR": cur,
            "CMAKE_CURRENT_LIST_DIR": cur,
            "CMAKE_SOURCE_DIR": ".",
            "PROJECT_SOURCE_DIR": proj_dir,
        }
        for _ in range(4):
            changed = False
            for var_name, raw_val in raw_defs:
                if var_name in variables:
                    continue
                had_var = "${" in raw_val
                expanded = _CMAKE_VAR_REF.sub(lambda m: variables.get(m.group(1), m.group(0)), raw_val)
                if "${" not in expanded:
                    joined = expanded if (had_var or expanded.startswith("/")) else posixpath.join(cur, expanded)
                    norm = posixpath.normpath(joined)
                    if not norm.startswith("/"):
                        variables[var_name] = norm
                        changed = True
            if not changed:
                break
        return variables

    var_maps = [_resolve_vars(cur)]
    if cur != ".":
        var_maps.append(_resolve_vars("."))

    candidates: list[str] = []
    skip_keywords = {
        "DESTINATION",
        "COMPONENT",
        "OPTIONAL",
        "PERMISSIONS",
        "RENAME",
        "COPYONLY",
        "ESCAPE_QUOTES",
        "@ONLY",
        "NEWLINE_STYLE",
        "CPACK_PACKAGE_DESCRIPTION_FILE",
        "CPACK_RESOURCE_FILE_README",
        "CPACK_RESOURCE_FILE_LICENSE",
        "CPACK_RESOURCE_FILE_WELCOME",
    }
    for call in _CMAKE_DOC_CALL.finditer(cleaned):
        body = call.group(1)
        for tok_match in _CMAKE_TOKEN.finditer(body):
            token = tok_match.group(1) if tok_match.group(1) is not None else tok_match.group(2)
            if not token or token in skip_keywords:
                continue
            had_var = "${" in token
            resolved_any = False
            for variables in var_maps:
                expanded = _CMAKE_VAR_REF.sub(lambda m: variables.get(m.group(1), m.group(0)), token)
                if "${" not in expanded:
                    candidates.append(expanded if had_var else posixpath.join(cur, expanded))
                    resolved_any = True
            if not resolved_any:
                expanded = _CMAKE_VAR_REF.sub(lambda m: var_maps[0].get(m.group(1), m.group(0)), token)
                lead = re.fullmatch(r"\$\{[A-Za-z0-9_]+\}/([^${}]+)", expanded)
                if lead:
                    suffix = lead.group(1)
                    candidates.append(suffix)
                    if cur != ".":
                        candidates.append(posixpath.join(cur, suffix))
    return candidates


def _toml_referenced_paths(text: str, base_dir: str, file_name: str, root: Path, max_bytes: int) -> list[str]:
    from . import rewrite

    try:
        doc = tomllib.loads(text)
    except (tomllib.TOMLDecodeError, ValueError):
        return []
    if not isinstance(doc, dict):
        return []
    cur = "." if base_dir in ("", ".") else base_dir
    out: list[str] = []

    def add_rel(val: object, rel_base: str = cur) -> None:
        if isinstance(val, str) and val.strip():
            out.append(posixpath.join(rel_base, val.strip()))
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, str) and item.strip():
                    out.append(posixpath.join(rel_base, item.strip()))

    if file_name == "cargo.toml":
        ws_tbl = doc.get("workspace")
        ws_pkg = ws_tbl.get("package") if isinstance(ws_tbl, dict) else None
        if isinstance(ws_pkg, dict):
            readme = ws_pkg.get("readme")
            add_rel("README.md" if readme is True else readme, cur)
            add_rel(ws_pkg.get("license-file"), cur)
        pkg = doc.get("package")
        if isinstance(pkg, dict):
            for field, default_true in (("readme", "README.md"), ("license-file", None)):
                val = pkg.get(field)
                if val is True and default_true:
                    add_rel(default_true, cur)
                elif isinstance(val, str):
                    add_rel(val, cur)
                elif isinstance(val, dict) and val.get("workspace") is True:
                    root_cargo = root / "Cargo.toml"
                    if cur != "." and rewrite._ordinary_file(root_cargo) and root_cargo.stat().st_size <= max_bytes:
                        try:
                            root_doc = tomllib.loads(root_cargo.read_text(encoding="utf-8", errors="replace"))
                            root_ws = root_doc.get("workspace") if isinstance(root_doc, dict) else None
                            root_ws_pkg = root_ws.get("package") if isinstance(root_ws, dict) else None
                            ws_val = root_ws_pkg.get(field) if isinstance(root_ws_pkg, dict) else None
                            if ws_val is True and default_true:
                                add_rel(default_true, ".")
                                add_rel(default_true, cur)
                            elif isinstance(ws_val, str):
                                add_rel(ws_val, ".")
                                add_rel(ws_val, cur)
                        except (OSError, tomllib.TOMLDecodeError, ValueError):
                            pass
    elif file_name == "pyproject.toml":
        proj = doc.get("project")
        if isinstance(proj, dict):
            readme = proj.get("readme")
            if isinstance(readme, str):
                add_rel(readme)
            elif isinstance(readme, dict):
                add_rel(readme.get("file"))
            lic = proj.get("license")
            if isinstance(lic, dict):
                add_rel(lic.get("file"))
            add_rel(proj.get("license-files"))
        tool = doc.get("tool")
        if isinstance(tool, dict):
            poetry = tool.get("poetry")
            if isinstance(poetry, dict):
                add_rel(poetry.get("readme"))
            flit_meta = (tool.get("flit") or {}).get("metadata") if isinstance(tool.get("flit"), dict) else None
            if isinstance(flit_meta, dict):
                add_rel(flit_meta.get("description-file"))
            setuptools = tool.get("setuptools")
            if isinstance(setuptools, dict):
                dyn = setuptools.get("dynamic")
                if isinstance(dyn, dict) and isinstance(dyn.get("readme"), dict):
                    add_rel(dyn["readme"].get("file"))
    return out


def _setup_cfg_referenced_paths(text: str, base_dir: str) -> list[str]:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(text)
    except configparser.Error:
        return []
    if not parser.has_section("metadata"):
        return []
    cur = "." if base_dir in ("", ".") else base_dir
    out: list[str] = []
    long_desc = parser.get("metadata", "long_description", fallback="").strip()
    if long_desc.startswith("file:"):
        for part in re.split(r"[,\n]+", long_desc[len("file:"):]):
            if part.strip():
                out.append(posixpath.join(cur, part.strip()))
    for key in ("license_file", "license_files"):
        raw = parser.get("metadata", key, fallback="").strip()
        for part in re.split(r"[,\s]+", raw):
            if part.strip():
                out.append(posixpath.join(cur, part.strip()))
    return out


def _package_json_referenced_paths(text: str, base_dir: str) -> list[str]:
    try:
        doc = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return []
    if not isinstance(doc, dict):
        return []
    cur = "." if base_dir in ("", ".") else base_dir
    out: list[str] = []
    readme = doc.get("readmeFilename")
    if isinstance(readme, str) and readme.strip():
        out.append(posixpath.join(cur, readme.strip()))
    files_field = doc.get("files")
    if isinstance(files_field, list):
        for entry in files_field:
            if isinstance(entry, str) and entry.strip():
                out.append(posixpath.join(cur, entry.strip().lstrip("/")))
    return out


def build_referenced_documents(root, kept_paths, kinds, inventory) -> set[str]:
    """Original documentation files (such as ``README.md``) explicitly referenced by build or
    packaging manifests that the verifier keeps unchanged in every candidate (``kept_paths`` plus
    manifests inside verifier-kept unmeasured/output directories such as ``build/cmake/``).

    Only ordinary, unchanged non-source documentation files recorded in the original snapshot
    (``kinds``) are returned: they add zero tokens under ``code_size``'s free documentation
    category, cannot smuggle production source or rewritten tables, and prevent kept build
    manifests (CPack ``CPACK_PACKAGE_DESCRIPTION_FILE``, Cargo ``readme``, PEP 621 ``readme``)
    from pointing at a missing file during configuration or packaging."""
    from . import rewrite

    target = Path(root)
    real_root = os.path.realpath(target)
    max_bytes = rewrite.MAX_DEPENDENCY_LIST_BYTES
    manifests = {path for path in kept_paths if isinstance(path, str) and is_build_manifest(path)}
    manifests |= _kept_unmeasured_build_manifests(target)
    if not manifests:
        return set()

    raw_candidates: list[str] = []
    for manifest_rel in sorted(manifests):
        manifest_file = target / manifest_rel
        if not rewrite._ordinary_file(manifest_file):
            continue
        try:
            if manifest_file.stat().st_size > max_bytes:
                continue
            text = manifest_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        pure = PurePosixPath(manifest_rel)
        base_dir = pure.parent.as_posix()
        lower_name = pure.name.lower()
        if lower_name == "cmakelists.txt" or lower_name.endswith(".cmake"):
            raw_candidates.extend(_cmake_referenced_paths(text, base_dir))
        elif lower_name in {"cargo.toml", "pyproject.toml"}:
            raw_candidates.extend(_toml_referenced_paths(text, base_dir, lower_name, target, max_bytes))
        elif lower_name == "setup.cfg":
            raw_candidates.extend(_setup_cfg_referenced_paths(text, base_dir))
        elif lower_name == "package.json":
            raw_candidates.extend(_package_json_referenced_paths(text, base_dir))
        elif lower_name == "meson.build":
            cur = "." if base_dir in ("", ".") else base_dir
            for call in _MESON_DOC_CALL.finditer(text):
                for q in _QUOTED_STRING.finditer(call.group(1)):
                    raw_candidates.append(posixpath.join(cur, q.group(1)))

    other_files = [k for k, v in kinds.items() if v == "other" and k not in inventory]
    expanded_norms: set[str] = set()
    for raw in raw_candidates:
        if not isinstance(raw, str) or not raw or len(raw) > 256 or "\x00" in raw or "\n" in raw:
            continue
        cleaned = raw.strip().replace("\\", "/")
        if cleaned.startswith(("http://", "https://", "git://", "!")):
            continue
        norm = posixpath.normpath(cleaned)
        if norm in {"", "."} or norm.startswith(("/", "../")) or "/../" in f"/{norm}/":
            continue
        if any(ch in norm for ch in "*?["):
            for k in other_files:
                if fnmatch.fnmatchcase(k, norm):
                    expanded_norms.add(k)
        elif kinds.get(norm) == "other":
            expanded_norms.add(norm)
        else:
            prefix = norm + "/"
            for k in other_files:
                if k.startswith(prefix):
                    expanded_norms.add(k)

    frozen_docs: set[str] = set()
    for norm in expanded_norms:
        if kinds.get(norm) != "other" or norm in inventory or classify(norm) != "other":
            continue
        if rewrite.acted_on(norm) or any(is_skipped_dir(part) for part in PurePosixPath(norm).parts):
            continue
        if not is_documentation_file(norm):
            continue
        doc_path = target / norm
        if rewrite._ordinary_file(doc_path) and os.path.realpath(doc_path) == os.path.join(real_root, norm):
            frozen_docs.add(norm)
    return frozen_docs
