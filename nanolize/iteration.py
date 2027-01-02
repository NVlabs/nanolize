# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Repository iteration detection, delivery marker stamping, and source code line-length measurement."""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import tokenize
from pathlib import Path, PurePosixPath

from .records import read_json
from .repository import is_skipped_dir, made_by_nanolize, run_git

ITERATION_MARKER = ".nanolize.json"
MAX_MARKER_BYTES = 256
MAX_ITERATIONS = 1_000_000
MIN_LINE_LENGTH_WARNING_LIMIT = 200
_COMMIT_OID_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")


def _is_commit_oid(value: object) -> bool:
    return isinstance(value, str) and bool(_COMMIT_OID_RE.fullmatch(value))

_ROOT_LEGACY_MARKERS = ("README_NANO.md", "nanolize-report-site.json")
_PREP_COMMIT_SUBJECTS = frozenset({
    "Add designed leaf tests",
    "Add test files for a nanolize run",
    "Add the test files nanolize recovered",
})
_NON_DELIVERY_SUBJECTS = _PREP_COMMIT_SUBJECTS | frozenset({
    "nanolize export",
    "scope-baseline",
})
_HASH_COMMENT_SUFFIXES = frozenset({".sh", ".bash", ".rb"})
_TRIPLE_QUOTE_SUFFIXES = frozenset({".java", ".kt", ".swift"})
_STRING_TOKEN_TYPES = frozenset(
    tok for tok in (
        tokenize.STRING,
        getattr(tokenize, "FSTRING_START", None),
        getattr(tokenize, "FSTRING_MIDDLE", None),
        getattr(tokenize, "FSTRING_END", None),
    )
    if tok is not None
)
_IGNORED_TOKEN_TYPES = frozenset({
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.COMMENT,
    tokenize.ENCODING,
    tokenize.ENDMARKER,
})


def _strict_json_object(data: bytes) -> dict | None:
    """Decode a small JSON object without duplicate keys, or return None."""
    if not isinstance(data, (bytes, bytearray)) or len(data) > MAX_MARKER_BYTES:
        return None

    def unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
        obj: dict[str, object] = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError("duplicate key")
            obj[key] = value
        return obj

    try:
        parsed = json.loads(bytes(data).decode("utf-8"), object_pairs_hook=unique_pairs)
    except (UnicodeError, json.JSONDecodeError, ValueError, RecursionError):
        return None
    return parsed if isinstance(parsed, dict) else None


def marker_bytes(iterations: int) -> bytes:
    """Exact UTF-8 payload stamped into ``.nanolize.json`` on delivery."""
    if type(iterations) is not int or not 1 <= iterations <= MAX_ITERATIONS:
        raise ValueError("iterations must be a positive integer within bounds")
    return (json.dumps({"schema_version": 1, "iterations": iterations}) + "\n").encode("utf-8")


def parse_marker_bytes(data: bytes) -> int | None:
    """Parse ``iterations`` from ``.nanolize.json`` bytes (schema_version 1, bounded to ``MAX_MARKER_BYTES``), or None."""
    parsed = _strict_json_object(data)
    if parsed is None or set(parsed) != {"schema_version", "iterations"}:
        return None
    if type(parsed["schema_version"]) is not int or parsed["schema_version"] != 1:
        return None
    iterations = parsed["iterations"]
    if type(iterations) is int and 0 <= iterations <= MAX_ITERATIONS:
        return iterations
    return None


def is_valid_marker_bytes(data: bytes) -> bool:
    """Whether ``data`` is a valid zero-token ``.nanolize.json`` marker (schema_version 1, iterations >= 1)."""
    parsed = parse_marker_bytes(data)
    return parsed is not None and parsed >= 1


def is_valid_marker_file(path: str | os.PathLike, snapshot_entry: dict | None = None) -> bool:
    """Whether ``path`` is an ordinary file holding a valid zero-token ``.nanolize.json`` marker."""
    expected_size: int | None = None
    expected_sha: str | None = None
    if isinstance(snapshot_entry, dict):
        if "symlink_target" in snapshot_entry or snapshot_entry.get("directory") is True:
            return False
        if type(snapshot_entry.get("size")) is int:
            expected_size = snapshot_entry["size"]
            if expected_size > MAX_MARKER_BYTES:
                return False
        if isinstance(snapshot_entry.get("sha256"), str):
            expected_sha = snapshot_entry["sha256"]
    target = Path(path)
    try:
        if target.is_symlink() or not target.is_file():
            return False
        if target.stat().st_size > MAX_MARKER_BYTES:
            return False
        data = target.read_bytes()
    except OSError:
        return False
    if expected_size is not None and len(data) != expected_size:
        return False
    if expected_sha is not None and hashlib.sha256(data).hexdigest() != expected_sha:
        return False
    return is_valid_marker_bytes(data)


def _is_delivery_commit(author: str, committer: str, subject: str) -> bool:
    subject = subject.strip()
    if subject == "Apply reviewed nanolization scope" or subject.startswith("nanolize delivery of job"):
        return True
    if ("nanolize <nanolize@localhost>" in (author.strip(), committer.strip())
            and subject not in _NON_DELIVERY_SUBJECTS
            and not subject.startswith("Publish nanolize report")):
        return True
    return False


def _git_text(repo: Path, *args: str, timeout: float = 30) -> str | None:
    try:
        done = run_git(repo, *args, timeout=timeout, fetches=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout.decode("utf-8", errors="replace")


def _commit_meta(repo: Path, rev: str) -> tuple[str, str, str] | None:
    if rev != "HEAD" and not _is_commit_oid(rev):
        return None
    out = _git_text(repo, "log", "-1", "--format=%an <%ae>%n%cn <%ce>%n%s", rev)
    if out is None:
        return None
    lines = out.splitlines()
    if len(lines) < 3:
        return None
    return lines[0], lines[1], lines[2]


def _commit_touches_prefix(repo: Path, rev: str, prefix: str) -> bool:
    """Whether commit ``rev`` modified any path under ``prefix`` (always True when ``prefix`` is empty)."""
    if rev != "HEAD" and not _is_commit_oid(rev):
        return False
    if not prefix:
        return True
    try:
        done = run_git(repo, "diff-tree", "--root", "--first-parent", "--no-commit-id", "--name-only", "-r", "-z", rev,
                       "--", prefix, timeout=30, fetches=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    return done.returncode == 0 and bool(done.stdout.strip(b"\0"))


def _prep_commit_paths(repo_top: Path, rev: str) -> list[str] | None:
    """Return modified paths for single-parent commit ``rev``, or None if root/merge/empty/error."""
    if not _is_commit_oid(rev):
        return None
    if not _git_text(repo_top, "rev-parse", "--verify", "--quiet", rev + "^1^{commit}"):
        return None
    if _git_text(repo_top, "rev-parse", "--verify", "--quiet", rev + "^2^{commit}"):
        return None
    try:
        done = run_git(repo_top, "diff-tree", "--first-parent", "--no-commit-id", "--name-only", "-r", "-z", rev,
                       timeout=30, fetches=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    paths = [os.fsdecode(p) for p in done.stdout.split(b"\0") if p]
    return paths or None


def _touches_iteration_or_root_marker(paths: list[str], subdir: str = "") -> bool:
    prefix = (subdir.strip("/") + "/") if subdir.strip("/") else ""
    for rel in paths:
        parts = PurePosixPath(rel).parts
        if not parts:
            continue
        if ITERATION_MARKER in parts:
            return True
        if len(parts) == 1 and parts[0] in _ROOT_LEGACY_MARKERS:
            return True
        if prefix and rel.startswith(prefix):
            sub_parts = PurePosixPath(rel[len(prefix):]).parts
            if len(sub_parts) == 1 and sub_parts[0] in _ROOT_LEGACY_MARKERS:
                return True
    return False


def _only_prep_test_paths(paths: list[str]) -> bool:
    """Whether ``paths`` consists exclusively of recovered or designed contract tests."""
    if not paths:
        return False
    for rel in paths:
        parts = PurePosixPath(rel).parts
        if not parts:
            return False
        if not ("nanolize_contracts" in parts[:-1] or parts[-1].startswith("test_nanolize_recovered_")):
            return False
    return True


def _peel_prep_commits(repo_top: Path, commit: str, subdir: str = "") -> str:
    """Peel back pre-job designed-test / recovered-test preparation commits to the underlying base commit."""
    if not _is_commit_oid(commit):
        return commit
    log_out = _git_text(
        repo_top,
        "log",
        "--first-parent",
        "--format=%H\t%P\t%an <%ae>\t%cn <%ce>\t%s",
        commit,
        timeout=60,
    )
    if not log_out:
        return commit
    entries = []
    for line in log_out.splitlines():
        fields = line.split("\t", 4)
        if len(fields) == 5:
            sha, parents, author, committer, subj = fields
            entries.append((sha.strip(), parents.split(), author.strip(), committer.strip(), subj.strip()))
    if not entries:
        return commit
    idx = 0
    while idx + 1 < len(entries):
        sha, parents, author, committer, subj = entries[idx]
        if not _is_commit_oid(sha) or len(parents) != 1:
            break
        if _is_delivery_commit(author, committer, subj):
            break
        paths = _prep_commit_paths(repo_top, sha)
        if not paths or _touches_iteration_or_root_marker(paths, subdir):
            break
        if subj in _PREP_COMMIT_SUBJECTS or _only_prep_test_paths(paths):
            idx += 1
            continue
        break
    return entries[idx][0]


def _unwrap_origin(root: Path) -> tuple[Path, str, str] | None:
    """If ``root`` lies inside a nanolize job directory (worktree / original-worktree / scope-baseline /
    designed-tests), input_branch worktree, contracts branch, or private design tree, unwrap to
    ``(repo_top, project_subdir, base_commit)`` of the underlying input."""
    from . import input_branch

    current = Path(os.path.realpath(root))
    pinned: tuple[Path, str, str] | None = None

    # 1. Unwrap any internal tree of a job directory (except authoring / workspaces) via its config.json.
    for ancestor in (current, *current.parents):
        cfg_path = ancestor / "config.json"
        if not cfg_path.is_file() or cfg_path.is_symlink():
            continue
        try:
            rel_parts = current.relative_to(ancestor).parts
        except ValueError:
            continue
        if rel_parts and rel_parts[0] in ("authoring", "workspaces"):
            break
        try:
            cfg = read_json(cfg_path)
        except (OSError, ValueError):
            continue
        if (isinstance(cfg, dict)
                and isinstance(cfg.get("job_dir"), str)
                and os.path.realpath(cfg["job_dir"]) == str(ancestor)
                and isinstance(cfg.get("root"), str)
                and _is_commit_oid(cfg.get("base_commit"))):
            orig_root = Path(os.path.realpath(cfg["root"]))
            subdir = (cfg.get("project_subdir") or "").strip("/")
            fallback_wt = ancestor / "worktree"
            probe = orig_root if orig_root.is_dir() else (fallback_wt if fallback_wt.is_dir() else current)
            top_raw = _git_text(probe, "rev-parse", "--show-toplevel")
            repo_top = Path(os.path.realpath(top_raw.strip())) if top_raw else probe
            if not subdir and orig_root.is_dir():
                try:
                    rel = orig_root.relative_to(repo_top).as_posix()
                    subdir = "" if rel in ("", ".") else rel.strip("/")
                except ValueError:
                    pass
            pinned = (repo_top, subdir, cfg["base_commit"])
            current = orig_root
            break

    # 2. Unwrap an input_branch worktree (<state>/input/<id>/<repo>) back to its user base_commit.
    for cand in (current, *current.parents):
        saved = input_branch.recorded(cand)
        if saved is None or not _is_commit_oid(saved.get("base_commit")):
            continue
        try:
            within = current.relative_to(cand).as_posix()
        except ValueError:
            within = ""
        subdir = "" if within in ("", ".") else within.strip("/")
        orig_repo = Path(os.path.realpath(saved["repository"]))
        repo_top = orig_repo if orig_repo.is_dir() else (cand if cand.is_dir() else (pinned[0] if pinned else cand))
        pinned = (repo_top, subdir, saved["base_commit"])
        break

    if pinned is not None:
        return (pinned[0], pinned[1], _peel_prep_commits(pinned[0], pinned[2], pinned[1]))

    # 3. Unwrap a private leaf_test_design tree (made_by_nanolize) or a nanolize/input-* or nanolize/contracts-* branch.
    try:
        internal = made_by_nanolize(current)
    except (OSError, RuntimeError, ValueError):
        internal = False
    if not internal:
        branch_raw = _git_text(current, "symbolic-ref", "--quiet", "--short", "HEAD")
        branch = branch_raw.strip() if branch_raw else ""
        internal = branch.startswith(("nanolize/input-", "nanolize/contracts-"))
    if internal:
        top_raw = _git_text(current, "rev-parse", "--show-toplevel")
        head_raw = _git_text(current, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
        if top_raw and head_raw and _is_commit_oid(head_raw.strip()):
            top = Path(os.path.realpath(top_raw.strip()))
            try:
                within = current.relative_to(top).as_posix()
            except ValueError:
                within = ""
            subdir = "" if within in ("", ".") else within.strip("/")
            return (top, subdir, _peel_prep_commits(top, head_raw.strip(), subdir))

    return None


def _has_legacy_path_marker(rel_posix: str) -> bool:
    parts = PurePosixPath(rel_posix).parts
    if not parts:
        return False
    if len(parts) == 1 and parts[0] in _ROOT_LEGACY_MARKERS:
        return True
    if "nanolize_contracts" in parts[:-1]:
        return True
    if parts[-1].startswith("test_nanolize_recovered_"):
        return True
    return False


def _detect_from_commit(repo_top: Path, subdir: str, commit: str) -> int:
    if not _is_commit_oid(commit):
        return 0
    prefix = (subdir.strip("/") + "/") if subdir.strip("/") else ""
    marker_rel = prefix + ITERATION_MARKER
    try:
        ls_marker = run_git(repo_top, "ls-tree", "-l", "-z", "--full-tree", commit, "--", marker_rel,
                            timeout=30, fetches=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        ls_marker = None
    if ls_marker is not None and ls_marker.returncode == 0 and ls_marker.stdout:
        for entry in ls_marker.stdout.split(b"\0"):
            if not entry or b"\t" not in entry:
                continue
            meta, path_bytes = entry.split(b"\t", 1)
            if os.fsdecode(path_bytes) != marker_rel:
                continue
            fields = meta.decode("utf-8", errors="replace").split()
            if (len(fields) >= 4
                    and fields[0] in ("100644", "100755")
                    and fields[1] == "blob"
                    and _is_commit_oid(fields[2])):
                try:
                    blob_size = int(fields[3])
                except ValueError:
                    return 0
                if blob_size > MAX_MARKER_BYTES:
                    return 0
                try:
                    blob = run_git(repo_top, "cat-file", "blob", fields[2], timeout=30, fetches=False)
                except (OSError, ValueError, subprocess.SubprocessError):
                    return 0
                if blob.returncode == 0:
                    parsed = parse_marker_bytes(blob.stdout)
                    return parsed if parsed is not None and parsed >= 1 else 0
            return 0

    try:
        ls_all = run_git(repo_top, "ls-tree", "-r", "--name-only", "-z", "--full-tree", commit,
                         timeout=60, fetches=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        ls_all = None
    if ls_all is not None and ls_all.returncode == 0:
        for raw in ls_all.stdout.split(b"\0"):
            if not raw:
                continue
            full = os.fsdecode(raw)
            if prefix:
                if not full.startswith(prefix):
                    continue
                rel = full[len(prefix):]
            else:
                rel = full
            if rel and _has_legacy_path_marker(rel):
                return 1

    meta = _commit_meta(repo_top, commit)
    if meta is not None and _is_delivery_commit(*meta) and _commit_touches_prefix(repo_top, commit, prefix):
        return 1
    return 0


def detect_prior_iterations(root: str | os.PathLike, snapshot: dict | None = None) -> int:
    """Return ``prior_iterations`` (>= 0) for ``root`` using 2-tier detection:

    1. Explicit ``.nanolize.json`` at project root with integer ``iterations >= 1``.
    2. When ``.nanolize.json`` is absent, legacy official ``*-nano`` fallback: ``README_NANO.md``
       or ``nanolize-report-site.json`` at project root, ``nanolize_contracts/`` directory or
       ``test_nanolize_recovered_*`` file in the tree/snapshot, or a ``nanolize`` delivery commit
       at ``HEAD``.
    """
    target = Path(os.path.realpath(root))
    unwrapped = _unwrap_origin(target)
    if unwrapped is not None:
        return _detect_from_commit(*unwrapped)

    marker = target / ITERATION_MARKER
    if os.path.lexists(marker):
        if marker.is_file() and not marker.is_symlink():
            try:
                if marker.stat().st_size <= MAX_MARKER_BYTES:
                    parsed = parse_marker_bytes(marker.read_bytes())
                    if parsed is not None:
                        return parsed if parsed >= 1 else 0
            except OSError:
                pass
        return 0

    for name in _ROOT_LEGACY_MARKERS:
        candidate = target / name
        if candidate.is_file() and not candidate.is_symlink():
            return 1

    files = snapshot.get("files") if isinstance(snapshot, dict) else None
    if isinstance(files, dict):
        for rel in files:
            if isinstance(rel, str) and _has_legacy_path_marker(rel):
                return 1

    if target.is_dir():
        for base, dirs, names in os.walk(target):
            kept = []
            for d in dirs:
                full_dir = Path(base) / d
                if is_skipped_dir(d) or full_dir.is_symlink():
                    continue
                if d == "nanolize_contracts":
                    return 1
                kept.append(d)
            dirs[:] = kept
            for fname in names:
                if fname.startswith("test_nanolize_recovered_"):
                    return 1
                if Path(base) == target and fname in _ROOT_LEGACY_MARKERS:
                    return 1

    top_raw = _git_text(target, "rev-parse", "--show-toplevel")
    if top_raw:
        top = Path(os.path.realpath(top_raw.strip()))
        in_repo = top == target
        prefix = ""
        if not in_repo:
            try:
                within = target.relative_to(top).as_posix()
                prefix = "" if within in ("", ".") else (within.strip("/") + "/")
                listed = run_git(target, "ls-files", "-z", "--", ".", timeout=30, fetches=False)
                in_repo = listed.returncode == 0 and bool(listed.stdout)
            except (OSError, ValueError, subprocess.SubprocessError):
                in_repo = False
        if in_repo:
            meta = _commit_meta(top, "HEAD")
            if meta is not None and _is_delivery_commit(*meta) and _commit_touches_prefix(top, "HEAD", prefix):
                return 1

    return 0


def _pure_quoted_line(stripped: str) -> bool:
    """Whether ``stripped`` consists solely of one or more adjacent string literals."""
    i, n = 0, len(stripped)
    if n < 2:
        return False
    saw_literal = False
    while i < n:
        while i < n and stripped[i].isspace():
            i += 1
        if i >= n:
            break
        if stripped[i] in "rRbBuUfF" and i + 1 < n and stripped[i + 1] in ("'", '"'):
            i += 1
        quote = stripped[i]
        if quote not in ("'", '"', "`"):
            return False
        saw_literal = True
        triple = stripped[i:i + 3] == quote * 3
        step = 3 if triple else 1
        i += step
        closed = False
        while i < n:
            if stripped[i] == "\\":
                i += 2
                continue
            if triple and stripped[i:i + 3] == quote * 3:
                i += 3
                closed = True
                break
            if not triple and stripped[i] == quote:
                i += 1
                closed = True
                break
            i += 1
        if not closed:
            return False
    return saw_literal


def _python_code_lines(text: str) -> list[tuple[int, int]]:
    # Split using io.StringIO so physical row numbers match tokenize.generate_tokens 1-to-1
    # even when the file contains \f, \v, U+2028 or U+2029.
    lines = [raw.rstrip("\r\n") for raw in io.StringIO(text)]
    if not lines:
        return []
    code_rows: set[int] = set()
    last_row = 0
    failed = False
    try:
        for tok_type, _, (srow, _), (erow, _), _ in tokenize.generate_tokens(io.StringIO(text).readline):
            last_row = max(last_row, erow)
            if tok_type in _IGNORED_TOKEN_TYPES or tok_type in _STRING_TOKEN_TYPES:
                continue
            for row in range(srow, erow + 1):
                code_rows.add(row)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        failed = True
    if failed:
        for lineno in range(max(1, last_row), len(lines) + 1):
            stripped = lines[lineno - 1].strip()
            if stripped and not stripped.startswith("#") and not _pure_quoted_line(stripped):
                code_rows.add(lineno)
    return [(lineno, len(lines[lineno - 1])) for lineno in sorted(code_rows) if 1 <= lineno <= len(lines)]


def _rust_raw_open(line: str, pos: int) -> tuple[int, int] | None:
    """If ``line[pos:]`` opens a Rust raw string ``r#"..."#`` or ``br#"..."#``, return ``(hashes, next_pos)``."""
    i, n = pos, len(line)
    if i < n and line[i] == "b":
        i += 1
    if i >= n or line[i] != "r":
        return None
    i += 1
    hashes = 0
    while i < n and line[i] == "#":
        hashes += 1
        i += 1
    if i < n and line[i] == '"':
        return hashes, i + 1
    return None


def _rust_single_quote(line: str, pos: int) -> tuple[bool, int]:
    """Distinguish a Rust char literal (``'x'``, ``'\\n'``, ``'\\u{10ff}'``) from a lifetime (``'static``).
    Returns ``(is_char_literal, next_pos)``."""
    n = len(line)
    if pos + 2 < n and line[pos + 1] != "\\" and line[pos + 2] == "'":
        return True, pos + 3
    if pos + 3 < n and line[pos + 1] == "\\":
        end = line.find("'", pos + 3, min(n, pos + 14))
        if end != -1:
            return True, end + 1
    return False, pos + 1


def _non_python_code_lines(text: str, suffix: str) -> list[tuple[int, int]]:
    lines = [raw.rstrip("\r\n") for raw in io.StringIO(text)]
    if not lines:
        return []
    if suffix in _HASH_COMMENT_SUFFIXES:
        result = []
        for lineno, line in enumerate(lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or _pure_quoted_line(stripped):
                continue
            result.append((lineno, len(line)))
        return result

    line_comments = suffix != ".css"
    hash_comments = suffix in {".tf", ".tofu", ".hcl"}
    allow_backtick = suffix in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts", ".go"}
    allow_triple = suffix in _TRIPLE_QUOTE_SUFFIXES
    is_rust = suffix == ".rs"
    in_block_comment = False
    in_backtick = False
    in_triple_double = False
    in_rust_double = False
    rust_raw_hashes: int | None = None
    interp_depth = 0
    result = []
    for lineno, line in enumerate(lines, 1):
        saw_code = False
        i, n = 0, len(line)
        while i < n:
            if in_block_comment:
                end = line.find("*/", i)
                if end == -1:
                    break
                in_block_comment = False
                i = end + 2
                continue
            if in_triple_double:
                while i < n:
                    if line[i] == "\\":
                        i += 2
                        continue
                    if line[i:i + 3] == '"""':
                        in_triple_double = False
                        i += 3
                        break
                    i += 1
                continue
            if rust_raw_hashes is not None:
                closing = '"' + ("#" * rust_raw_hashes)
                end = line.find(closing, i)
                if end == -1:
                    break
                rust_raw_hashes = None
                i = end + len(closing)
                continue
            if in_rust_double:
                while i < n:
                    if line[i] == "\\":
                        i += 2
                        continue
                    if line[i] == '"':
                        in_rust_double = False
                        i += 1
                        break
                    i += 1
                continue
            if in_backtick and interp_depth == 0:
                if line[i] == "\\":
                    i += 2
                    continue
                if line[i:i + 2] == "${" and suffix != ".go":
                    interp_depth = 1
                    saw_code = True
                    i += 2
                    continue
                if line[i] == "`":
                    in_backtick = False
                i += 1
                continue
            ch = line[i]
            if ch.isspace():
                i += 1
                continue
            if line_comments and line[i:i + 2] == "//":
                break
            if hash_comments and ch == "#":
                break
            if line[i:i + 2] == "/*":
                in_block_comment = True
                i += 2
                continue
            if allow_triple and line[i:i + 3] == '"""':
                in_triple_double = True
                i += 3
                continue
            if is_rust:
                raw_open = _rust_raw_open(line, i)
                if raw_open is not None:
                    rust_raw_hashes, i = raw_open
                    continue
                if ch == '"':
                    in_rust_double = True
                    i += 1
                    continue
                if ch == "'":
                    is_char, i = _rust_single_quote(line, i)
                    if not is_char:
                        saw_code = True
                    continue
            if ch in ("'", '"'):
                i += 1
                while i < n:
                    if line[i] == "\\":
                        i += 2
                        continue
                    if line[i] == ch:
                        i += 1
                        break
                    i += 1
                continue
            if allow_backtick and ch == "`":
                in_backtick = True
                i += 1
                continue
            if in_backtick and interp_depth > 0:
                if ch == "{":
                    interp_depth += 1
                elif ch == "}":
                    interp_depth -= 1
                    i += 1
                    continue
            saw_code = True
            i += 1
        if saw_code:
            result.append((lineno, len(line)))
    return result


def code_line_lengths(text: str, suffix: str) -> list[tuple[int, int]]:
    """Return ``[(lineno, length), ...]`` for non-comment, non-pure-string code lines in ``text``."""
    suffix = suffix.lower()
    if suffix in {".py", ".pyi"}:
        return _python_code_lines(text)
    return _non_python_code_lines(text, suffix)


def _read_source_text(path: Path) -> str | None:
    try:
        if path.is_symlink() or not path.is_file():
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data:
        return None
    if path.suffix.lower() in {".py", ".pyi"}:
        try:
            encoding = tokenize.detect_encoding(io.BytesIO(data).readline)[0]
            return data.decode(encoding)
        except (SyntaxError, LookupError, UnicodeError):
            return None
    try:
        return data.decode("utf-8")
    except UnicodeError:
        return None


def max_original_code_line(root: str | os.PathLike, size_measurement: dict) -> int:
    """Maximum non-comment, non-pure-string code line length across counted source files."""
    base = Path(root)
    inventory = (size_measurement or {}).get("inventory") or {}
    longest = 0
    for name, entry in inventory.items():
        if not isinstance(entry, dict) or entry.get("category") != "source":
            continue
        text = _read_source_text(base / name)
        if text is None:
            continue
        low = name.lower()
        suffix = (".tf.json" if low.endswith(".tf.json")
                  else (".tofu.json" if low.endswith(".tofu.json") else Path(name).suffix.lower()))
        for _, length in code_line_lengths(text, suffix):
            if length > longest:
                longest = length
    return longest


def line_length_warning_limit(root: str | os.PathLike, size_measurement: dict) -> int:
    """Advisory line-length threshold ``max(200, max_original_code_line)`` for iteration >= 2."""
    return max(MIN_LINE_LENGTH_WARNING_LIMIT, max_original_code_line(root, size_measurement))


def marker_is_protected(protected: tuple | list | set = (), carried: tuple | list | set = (),
                        submodules: tuple | list | set | dict = ()) -> bool:
    """Whether ``.nanolize.json`` (or a path beneath a ``.nanolize.json/`` directory) is protected, carried,
    or holds a Git submodule."""
    for entry in (*(protected or ()), *(carried or ()), *(submodules or ())):
        if isinstance(entry, str) and (entry == ITERATION_MARKER or entry.startswith(ITERATION_MARKER + "/")):
            return True
    return False


def _commit_owns_marker(repo: Path, commit: str, subdir: str = "") -> bool | None:
    """Inspect ``commit`` in ``repo``: True if ``.nanolize.json`` exists there as a non-marker
    (symlink, directory, submodule, or non-marker file), False if absent or a valid marker, None if Git unavailable."""
    if not _is_commit_oid(commit):
        return None
    eff_subdir = subdir.strip("/")
    if not eff_subdir:
        detected = _git_text(repo, "rev-parse", "--show-prefix")
        if detected:
            eff_subdir = detected.strip().strip("/")
    prefix = (eff_subdir + "/") if eff_subdir else ""
    marker_rel = prefix + ITERATION_MARKER
    try:
        listed = run_git(repo, "ls-tree", "-l", "-z", "--full-tree", commit, "--", marker_rel,
                         timeout=30, fetches=False)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if listed.returncode != 0:
        return None
    for entry in listed.stdout.split(b"\0"):
        if not entry or b"\t" not in entry:
            continue
        meta, path_bytes = entry.split(b"\t", 1)
        rel = os.fsdecode(path_bytes)
        if rel != marker_rel and not rel.startswith(marker_rel + "/"):
            continue
        if rel.startswith(marker_rel + "/"):
            return True
        fields = meta.decode("utf-8", errors="replace").split()
        if len(fields) < 4 or fields[0] not in ("100644", "100755") or fields[1] != "blob" or not _is_commit_oid(fields[2]):
            return True
        try:
            size = int(fields[3])
        except ValueError:
            return True
        if size > MAX_MARKER_BYTES:
            return True
        try:
            blob = run_git(repo, "cat-file", "blob", fields[2], timeout=30, fetches=False)
        except (OSError, ValueError, subprocess.SubprocessError):
            return True
        return blob.returncode != 0 or not is_valid_marker_bytes(blob.stdout)
    return False


def original_owns_marker(original_size: dict | None) -> bool:
    """Whether a frozen ``measure_code_size`` record records ``.nanolize.json`` as a project file."""
    if not isinstance(original_size, dict):
        return False
    inv = original_size.get("inventory") if isinstance(original_size.get("inventory"), dict) else {}
    exc = original_size.get("excluded_files") if isinstance(original_size.get("excluded_files"), dict) else {}
    if ITERATION_MARKER in inv:
        return True
    if any(isinstance(k, str) and k.startswith(ITERATION_MARKER + "/") for k in (*inv, *exc)):
        return True
    if ITERATION_MARKER in exc and isinstance(exc[ITERATION_MARKER], dict):
        if exc[ITERATION_MARKER].get("category") not in ("verifier_configuration", "outside"):
            return True
    return False


def project_owns_marker(worktree: str | os.PathLike | None = None,
                        *, protected: tuple | list | set = (), carried: tuple | list | set = (),
                        submodules: tuple | list | set | dict = (),
                        original: dict | None = None, baseline: dict | None = None,
                        plan: dict | None = None, product: dict | None = None,
                        base_commit: str | None = None, subdir: str = "") -> bool:
    """Whether ``.nanolize.json`` (or ``.nanolize.json/...``) belongs to the user project rather than nanolize."""
    if marker_is_protected(protected, carried, submodules):
        return True
    if worktree is not None:
        marker_path = Path(worktree) / ITERATION_MARKER
        if os.path.lexists(marker_path) and not is_valid_marker_file(marker_path):
            return True
    if isinstance(plan, dict) and original_owns_marker(plan.get("size_measurement")):
        return True
    if original is None and isinstance(baseline, dict) and isinstance(baseline.get("original_baseline_path"), str):
        try:
            from . import verification
            original = verification._load_baseline(Path(baseline["original_baseline_path"]))
        except Exception:
            original = None
    snapshot = (original or {}).get("snapshot") if isinstance(original, dict) else None
    if isinstance(snapshot, dict):
        for finding in snapshot.get("findings") or ():
            fpath = finding.get("path") if isinstance(finding, dict) else None
            if isinstance(fpath, str) and (fpath == ITERATION_MARKER or fpath.startswith(ITERATION_MARKER + "/")):
                return True
        snap_files = snapshot.get("files")
        if isinstance(snap_files, dict):
            meta = snap_files.get(ITERATION_MARKER)
            if isinstance(meta, dict):
                if ("symlink_target" in meta or meta.get("directory") is True
                        or (type(meta.get("size")) is int and meta["size"] > MAX_MARKER_BYTES)):
                    return True
                snap_root = snapshot.get("root")
                if isinstance(snap_root, str) and isinstance(meta.get("sha256"), str):
                    snap_marker = Path(snap_root) / ITERATION_MARKER
                    try:
                        if (snap_marker.is_file() and not snap_marker.is_symlink()
                                and snap_marker.stat().st_size <= MAX_MARKER_BYTES):
                            raw = snap_marker.read_bytes()
                            if hashlib.sha256(raw).hexdigest() == meta["sha256"] and not is_valid_marker_bytes(raw):
                                return True
                    except OSError:
                        pass
            if any(isinstance(k, str) and k.startswith(ITERATION_MARKER + "/") for k in snap_files):
                return True
    if isinstance(product, dict) and isinstance(product.get("product"), dict) and "original" not in product:
        product = product["product"]
    prod_orig = (product or {}).get("original") if isinstance(product, dict) else None
    if prod_orig is not None and hasattr(prod_orig, "names"):
        names = prod_orig.names()
        if any(isinstance(k, str) and k.startswith(ITERATION_MARKER + "/") for k in names):
            return True
        if ITERATION_MARKER in names and hasattr(prod_orig, "read"):
            raw = prod_orig.read(ITERATION_MARKER)
            if raw is None or not is_valid_marker_bytes(raw):
                return True
    commit = (
        base_commit
        or (plan.get("git_head") if isinstance(plan, dict) and isinstance(plan.get("git_head"), str) else None)
        or (snapshot.get("git_head") if isinstance(snapshot, dict) and isinstance(snapshot.get("git_head"), str) else None)
        or (getattr(prod_orig, "_commit", None) if prod_orig is not None else None)
    )
    if worktree is not None and isinstance(commit, str):
        eff_subdir = subdir or (getattr(prod_orig, "_prefix", "") if prod_orig is not None else "")
        owned = _commit_owns_marker(Path(worktree), commit, eff_subdir)
        if owned is True:
            return True
    return False


def stamp_iteration_marker(worktree: str | os.PathLike, prior_iterations: int = 0,
                           *, protected: tuple | list | set = (), carried: tuple | list | set = (),
                           submodules: tuple | list | set | dict | None = None,
                           original: dict | None = None, baseline: dict | None = None,
                           plan: dict | None = None, product: dict | None = None,
                           base_commit: str | None = None, subdir: str = "") -> Path | None:
    """Write ``.nanolize.json`` with ``iterations = prior_iterations + 1`` at ``worktree`` root,
    unless the project itself owns ``.nanolize.json`` (protected, carried, submodule, symlink, directory, or product file)."""
    from . import rewrite

    root = Path(worktree)
    submods = rewrite.submodule_entries(root, strict=True) if submodules is None else submodules
    if project_owns_marker(root, protected=protected, carried=carried, submodules=submods,
                           original=original, baseline=baseline, plan=plan, product=product,
                           base_commit=base_commit, subdir=subdir):
        return None
    prior = prior_iterations if type(prior_iterations) is int and 1 <= prior_iterations < MAX_ITERATIONS else (
        MAX_ITERATIONS - 1 if type(prior_iterations) is int and prior_iterations >= MAX_ITERATIONS else 0
    )
    target = root / ITERATION_MARKER
    if os.path.lexists(target) and not is_valid_marker_file(target):
        return None
    target.unlink(missing_ok=True)
    target.write_bytes(marker_bytes(prior + 1))
    rewrite._include_ignored(root, [ITERATION_MARKER])
    return target
