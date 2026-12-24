#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Accept an existing wheel and plugin ZIP; never rebuild or publish either."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
MAX_PLUGIN_BYTES = 32 * 1024 * 1024


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract_plugin(archive_path, destination):
    """Reject traversal, links and ambiguous entries before unpacking a plugin."""
    destination = Path(destination)
    with zipfile.ZipFile(archive_path) as archive:
        names, canonical_names = set(), set()
        if (len(archive.infolist()) > 2000
                or sum(item.file_size for item in archive.infolist()) > MAX_PLUGIN_BYTES):
            raise ValueError("Plugin exceeds the unpacked size limit")
        for item in archive.infolist():
            name = item.filename
            path = PurePosixPath(name)
            canonical = path.as_posix()
            mode = item.external_attr >> 16
            if (not name or canonical in canonical_names or "\\" in name or "\x00" in name
                    or path.is_absolute() or ".." in path.parts
                    or any(":" in part for part in path.parts)
                    or canonical != name.rstrip("/")
                    or stat.S_ISLNK(mode)):
                raise ValueError("Plugin contains an unsafe or duplicate archive path")
            names.add(name)
            canonical_names.add(canonical)
        required = {".agents/plugins/marketplace.json", ".antigravity-plugin/plugin.json", "mcp_config.json",
                    "package.json", ".pi/extensions/nanolize.ts",
                    ".codex-plugin/plugin.json", ".codex-plugin/mcp.json",
                    ".claude-plugin/plugin.json", "nanolize/skills/simplify-code/SKILL.md",
                    "scripts/plugin_mcp_launcher.py", "LICENSE"}
        if not required <= names:
            raise ValueError("Plugin archive is missing required metadata, skills or launcher")
        if archive.testzip() is not None:
            raise ValueError("Plugin archive CRC validation failed")
        archive.extractall(destination)
    check_plugin_links(destination)
    return names


_BQ_PREFIX = re.compile(r"^[ \t]{0,3}(?:>[ \t]?)+")
_FENCE_OPEN = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")
_REF_DEF = re.compile(
    r"^[ \t]{0,3}\[([^\]]+)\]:[ \t]*(?:<([^>\n]+)>|([^\s]+))"
    r"(?:[ \t]+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?[ \t]*$"
)


def _code_span_end(text, start):
    """If ``text[start:]`` begins a CommonMark inline code span, return the index after it; else None."""
    n = len(text)
    end = start
    while end < n and text[end] == "`":
        end += 1
    ticks = end - start
    pos = end
    while pos < n:
        if text[pos] == "`":
            run = pos
            while run < n and text[run] == "`":
                run += 1
            if run - pos == ticks:
                return run
            pos = run
        else:
            pos += 1
    return None


def _bracket_end(text, open_idx):
    """Return index of matching ``]`` for ``text[open_idx] == '['`` respecting escapes and code spans."""
    depth, i, n = 1, open_idx + 1, len(text)
    while i < n:
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "`":
            after = _code_span_end(text, i)
            i = after if after is not None else i + 1
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def _parse_inline_dest(text, paren_idx):
    """Parse ``(dest "optional title")`` starting at ``text[paren_idx] == '('``; return ``(dest, next_idx)`` or None."""
    n = len(text)
    i = paren_idx + 1
    while i < n and text[i] in " \t\n":
        i += 1
    if i >= n:
        return None
    if text[i] == ")":
        return "", i + 1
    if text[i] == "<":
        i += 1
        buf = []
        while i < n and text[i] not in ">\n":
            if text[i] == "\\" and i + 1 < n:
                i += 1
            buf.append(text[i])
            i += 1
        if i >= n or text[i] != ">":
            return None
        dest = "".join(buf)
        i += 1
    else:
        buf, depth = [], 0
        while i < n and text[i] not in " \t\n":
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                if depth == 0:
                    return "".join(buf), i + 1
                depth -= 1
                buf.append(ch)
            else:
                buf.append(ch)
            i += 1
        dest = "".join(buf)
    while i < n and text[i] in " \t\n":
        i += 1
    if i < n and text[i] == ")":
        return dest, i + 1
    if i < n and text[i] in "\"'(":
        closer = ")" if text[i] == "(" else text[i]
        i += 1
        while i < n and text[i] != closer:
            if text[i] == "\\" and i + 1 < n:
                i += 2
                continue
            i += 1
        if i >= n:
            return None
        i += 1
        while i < n and text[i] in " \t\n":
            i += 1
        if i < n and text[i] == ")":
            return dest, i + 1
    return None


def _markdown_targets(text):
    """Yield link and image destinations from CommonMark text without third-party dependencies."""
    kept_lines, refs = [], {}
    fence_char, fence_len, in_paragraph = None, 0, False
    for raw_line in text.splitlines():
        stripped = _BQ_PREFIX.sub("", raw_line)
        if fence_char is not None:
            close_m = re.match(r"^[ \t]{0,3}(" + re.escape(fence_char) + r"{3,})[ \t]*$", stripped)
            if close_m and len(close_m.group(1)) >= fence_len:
                fence_char, fence_len = None, 0
            continue
        open_m = _FENCE_OPEN.match(stripped)
        if open_m and ("`" not in open_m.group(2) or open_m.group(1)[0] != "`"):
            fence_char, fence_len, in_paragraph = open_m.group(1)[0], len(open_m.group(1)), False
            continue
        if not stripped.strip():
            in_paragraph = False
            kept_lines.append("")
            continue
        if not in_paragraph and (stripped.startswith("    ") or stripped.startswith("\t")):
            continue
        if not in_paragraph:
            ref_m = _REF_DEF.match(stripped)
            if ref_m:
                label = " ".join(ref_m.group(1).strip().split()).casefold()
                refs[label] = ref_m.group(2) if ref_m.group(2) is not None else ref_m.group(3)
                continue
        in_paragraph = not stripped.lstrip().startswith("#")
        kept_lines.append(stripped)

    def scan(segment):
        i, n = 0, len(segment)
        while i < n:
            ch = segment[i]
            if ch == "\\":
                i += 2
                continue
            if ch == "`":
                after = _code_span_end(segment, i)
                if after is not None:
                    i = after
                else:
                    while i < n and segment[i] == "`":
                        i += 1
                continue
            if ch == "!" and i + 1 < n and segment[i + 1] == "[":
                open_b = i + 1
            elif ch == "[":
                open_b = i
            else:
                i += 1
                continue
            close_b = _bracket_end(segment, open_b)
            if close_b is None:
                i = open_b + 1
                continue
            label_text = segment[open_b + 1:close_b]
            yield from scan(label_text)
            nxt = close_b + 1
            if nxt < n and segment[nxt] == "(":
                parsed = _parse_inline_dest(segment, nxt)
                if parsed is not None:
                    yield parsed[0]
                    i = parsed[1]
                    continue
            if nxt < n and segment[nxt] == "[":
                ref_close = _bracket_end(segment, nxt)
                if ref_close is not None:
                    ref_raw = segment[nxt + 1:ref_close].strip() or label_text.strip()
                    key = " ".join(ref_raw.split()).casefold()
                    if key in refs:
                        yield refs[key]
                    i = ref_close + 1
                    continue
            key = " ".join(label_text.strip().split()).casefold()
            if key in refs:
                yield refs[key]
            i = close_b + 1

    yield from scan("\n".join(kept_lines))


def check_plugin_links(unpacked):
    """Verify relative Markdown links in packaged skills and docs resolve inside the plugin."""
    root = Path(unpacked).resolve()
    missing = []
    for folder in ("nanolize/skills", "docs"):
        base = root / folder
        if not base.is_dir():
            continue
        for md in sorted(base.rglob("*.md")):
            for raw in _markdown_targets(md.read_text(encoding="utf-8")):
                raw = raw.strip()
                parsed = urlsplit(raw)
                if parsed.scheme or parsed.netloc or raw.startswith(("/", "mailto:", "data:")):
                    continue
                target = unquote(parsed.path).strip()
                if not target:
                    continue
                resolved = (md.parent / target).resolve()
                if not resolved.is_relative_to(root):
                    missing.append((md.relative_to(root).as_posix(), target))
                    continue
                # Manuals also link to Python sources, which ship separately in the wheel.
                if (folder == "docs" and resolved.is_relative_to(root / "nanolize")
                        and not resolved.is_relative_to(root / "nanolize/skills")):
                    continue
                if not resolved.exists():
                    missing.append((md.relative_to(root).as_posix(), target))
    if missing:
        sample = ", ".join(f"{src} -> {dst}" for src, dst in missing[:5])
        raise ValueError(f"Plugin archive has {len(missing)} broken relative Markdown link(s): {sample}")


def clean_environment(python):
    environment = dict(os.environ)
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "PYTHONUSERBASE"):
        environment.pop(key, None)
    environment.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
                       VIRTUAL_ENV=str(Path(python).parent.parent),
                       PATH=str(Path(python).parent) + os.pathsep + environment.get("PATH", ""))
    return environment


def verify(wheel, plugin, receipt_path):
    wheel, plugin, receipt_path = Path(wheel).resolve(), Path(plugin).resolve(), Path(receipt_path)
    for path in (wheel, plugin):
        if not path.is_file():
            raise ValueError("Both existing artifact files are required")
    artifacts = {"wheel": {"file": wheel.name, "sha256": digest(wheel), "bytes": wheel.stat().st_size},
                 "plugin": {"file": plugin.name, "sha256": digest(plugin), "bytes": plugin.stat().st_size}}
    receipt = {"schema_version": 1, "operation": "distribution_acceptance", "status": "failed",
               "created_at": datetime.now(timezone.utc).isoformat(), "artifacts": artifacts,
               "limitations": ["Synthetic acceptance, not full behavioral equivalence.",
                               "No PyPI publication or repository nano task is performed.",
                               "Dependency installation may require the configured package index."]}
    try:
        with tempfile.TemporaryDirectory(prefix="nanolize-distribution-") as temporary:
            base = Path(temporary)
            unpacked, environment_dir, work = base / "plugin", base / "venv", base / "unrelated-cwd"
            unpacked.mkdir()
            work.mkdir()
            extract_plugin(plugin, unpacked)
            subprocess.run([sys.executable, "-m", "venv", str(environment_dir)], check=True,
                           cwd=work, timeout=180)
            python = environment_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            environment = clean_environment(python)
            subprocess.run([str(python), "-m", "pip", "install", "--disable-pip-version-check",
                            "--no-input", str(wheel)], check=True, cwd=work, env=environment,
                           timeout=600)
            result = subprocess.run(
                [str(python), str(ROOT / "scripts/distribution_probe.py"),
                 "--plugin-root", str(unpacked), "--output", str(base / "probe.json")],
                cwd=work, env=environment, capture_output=True, text=True, timeout=240)
            if result.returncode:
                # Own synthetic fixture only; do not retain pip/host environment output in receipts.
                sys.stderr.write(result.stderr[-12000:])
                raise RuntimeError("Installed artifact protocol/fixture acceptance failed")
            receipt["acceptance"] = json.loads((base / "probe.json").read_text())
        for name, path in (("wheel", wheel), ("plugin", plugin)):
            if digest(path) != artifacts[name]["sha256"]:
                raise ValueError("An artifact changed during acceptance")
        receipt["status"] = "passed"
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        receipt["failure"] = {"type": type(exc).__name__, "message": "Artifact acceptance failed; see command output."}
        raise
    finally:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", required=True)
    parser.add_argument("--plugin", required=True)
    parser.add_argument("--receipt", required=True)
    args = parser.parse_args(argv)
    try:
        receipt = verify(args.wheel, args.plugin, args.receipt)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.stderr.write(type(exc).__name__ + ": " + str(exc) + "\n")
        return 1
    print(json.dumps({"status": receipt["status"], "artifacts": receipt["artifacts"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
