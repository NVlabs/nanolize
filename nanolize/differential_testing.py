# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Post-Author Differential Testing.

Closes the ``Challenger <-> Verifier <-> Author`` loop *after* a candidate passes the
frozen checks:

1. **Deterministic public-surface & anti-hardcoding scan** (read-only AST, never imports
   target code): compares the retained non-private, non-internal public surface of
   ``original`` vs ``candidate`` while resolving import provenance (excluding re-exports
   from removed capabilities and including kept intra-package re-exports in ``__init__.py``).
2. **Dual-channel counterexample generation**:
   - Channel A (zero LLM cost): synthesizes minimal public module / symbol / signature
     contract pytest files (with proper ``@staticmethod`` / ``@classmethod`` handling).
   - Channel B (optional LLM differential challenger): inspects ``original`` vs
     ``candidate`` together with the surface diff to propose public-API behavioral
     counterexamples and sibling inputs that break suspected hardcoding.
3. **Anti-hacking Verifier gates**:
   - Gate 1 (AST static veto + per-function salvage): rejects private ``_`` imports or
     attributes, dynamic reflection (non-literal ``getattr``/``import_module``),
     single-name aliased forbidden calls (``from inspect import getsource`` etc.),
     ``builtins``/reflection dunders, source-file reads, fragile non-contract assertions
     (exact ``repr``/``str(exc)``/``pytest.raises(..., match=...)``/``id``), and
     ``excluded`` capability imports; supports both top-level ``def test_*`` and
     ``class Test*`` suites.
   - Gate 2 (Original oracle stability): executes in an isolated copy of ``original``
     (with exclusively removed capability files pruned as defense-in-depth) for
     ``original_repeats`` independent runs; must pass 100% with identical non-empty cases.
   - Gate 3 (Candidate divergence): executes in an isolated copy of ``candidate``; must
     genuinely fail.
4. **Atomic Monotonic Ratchet Ledger**:
   - Persists accepted counterexamples privately under ``<job_dir>/differential/ratchet/``
     (outside Author workspaces) and updates ``<job_dir>/differential/ledger.json`` atomically
     via ``os.replace`` only after round completion, embedding ratchet file digests into
     the sealed artifact record.
5. **Zero-leakage Author feedback**:
   - Reports only abstract counterexample IDs, capabilities, validated dotted public
     symbols, categories, error types, and guidance—never test paths, test names, test
     source, or input literals—and is stripped completely for non-repair roles by
     ``rewrite.without_assertions``.
"""
from __future__ import annotations

import ast
import base64
import builtins
import collections
import concurrent.futures
import copy
import hashlib
import json
import keyword
import math
import os
import re
import shutil
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path, PurePosixPath

from . import check_sandbox
from . import dependencies
from . import graph_contract
from . import leaf_test_validity
from . import prompts
from . import ref_oracle_multilang
from . import ref_oracle_runtime
from . import runtime_guard
from . import verification as core

_FAILING_STEP_DIAG_RE = re.compile(
    r"(?:ExceptionMismatchError|ReturnMismatchError|MetadataMismatchError|MutationMismatchError|StateMismatchError):\s+"
    r"(?:\[fuzz seed=\d+\]\s+)?"
    r"([A-Za-z_][A-Za-z0-9_.\[\]-]*)\s+step\s+(\d+):"
    r"(?:\s*\[tuple_diverging_indices=([0-9,]+)\])?"
)


def extract_failing_steps_from_output(raw_diag: str) -> list[dict]:
    """Extract ``(case_key, step_idx)`` failure bindings emitted by ``ref_oracle`` on Candidate."""
    if not isinstance(raw_diag, str) or not raw_diag:
        return []
    by_key: dict[tuple[str, int], dict] = {}
    order: list[tuple[str, int]] = []
    for m in _FAILING_STEP_DIAG_RE.finditer(raw_diag):
        ck = m.group(1).strip()
        try:
            sidx = int(m.group(2))
        except ValueError:
            continue
        if not ck or sidx < 0:
            continue
        raw_t = m.group(3)
        div_t = sorted({int(x) for x in raw_t.split(",") if x.isdigit()}) if raw_t else []
        k_pair = (ck, sidx)
        if k_pair not in by_key:
            order.append(k_pair)
            by_key[k_pair] = {
                "case_key": ck,
                "step_idx": sidx,
                **({"diverging_tuple_indices": div_t} if div_t else {}),
            }
        elif div_t and "diverging_tuple_indices" not in by_key[k_pair]:
            by_key[k_pair]["diverging_tuple_indices"] = div_t
    return [by_key[k] for k in order]

_COVERAGE_SITECUSTOMIZE = '''\
import atexit as _tc_atexit
import json as _tc_json
import os as _tc_os
import sys as _tc_sys
import threading as _tc_threading
import uuid as _tc_uuid

_TC_CFG = __TC_CONFIG_JSON__
_TC_CHECK = _TC_CFG.get("check")
_tc_py_files = _TC_CFG.get("py_files") or ()
_tc_hit_dir = _TC_CFG.get("hit_dir")
if _TC_CHECK and _tc_py_files and _tc_hit_dir:
    _tc_hits = {}
    _tc_armed = False
    _tc_reason = None
    if _tc_sys.gettrace() is not None:
        _tc_reason = "existing_trace"
    else:
        _tc_cwd = _tc_os.getcwd()
        _tc_real = _tc_os.path.realpath(_tc_cwd)
        _tc_map = {}
        for _rel in _tc_py_files:
            _tc_map[_tc_os.path.abspath(_tc_os.path.join(_tc_cwd, _rel))] = _rel
            _tc_map[_tc_os.path.realpath(_tc_os.path.join(_tc_real, _rel))] = _rel
        _tc_seen = {}
        _tc_opened = set()

        def _tc_resolve(filename):
            if filename in _tc_seen:
                return _tc_seen[filename]
            rel = _tc_map.get(filename)
            if rel is None and filename and not filename.startswith("<"):
                rel = _tc_map.get(_tc_os.path.realpath(filename))
            _tc_seen[filename] = rel
            return rel

        def _tc_audit_open(event, args):
            if event == "open" and args:
                p_arg = args[0]
                if isinstance(p_arg, (str, bytes)):
                    try:
                        p_str = _tc_os.fsdecode(p_arg)
                        rel_o = _tc_resolve(_tc_os.path.abspath(p_str))
                        if rel_o is not None:
                            _tc_opened.add(rel_o)
                    except Exception:
                        pass

        if hasattr(_tc_sys, "addaudithook"):
            _tc_sys.addaudithook(_tc_audit_open)

        if hasattr(_tc_sys, "monitoring"):
            _mon = _tc_sys.monitoring
            _tid = next((i for i in range(1, 6) if _mon.get_tool(i) is None), None)
            if _tid is not None:
                _mon.use_tool_id(_tid, "nanolize_tc_cov")
                _tc_armed = True

                def _on_start(code, offset):
                    if _tc_resolve(code.co_filename) is None:
                        return _mon.DISABLE
                    _mon.set_local_events(_tid, code, _mon.events.LINE)
                    return _mon.DISABLE

                def _on_line(code, lineno):
                    rel = _tc_seen.get(code.co_filename)
                    if rel is not None and lineno:
                        _tc_hits.setdefault(rel, set()).add(int(lineno))
                    return _mon.DISABLE

                _mon.register_callback(_tid, _mon.events.PY_START, _on_start)
                _mon.register_callback(_tid, _mon.events.LINE, _on_line)
                _mon.set_events(_tid, _mon.events.PY_START)
            else:
                _tc_reason = "no_monitoring_slot"
        else:
            _tc_armed = True

            def _line_tr(frame, event, arg):
                if event == "line":
                    rel = _tc_seen.get(frame.f_code.co_filename)
                    if rel is not None:
                        _tc_hits[rel].add(frame.f_lineno)
                return _line_tr

            def _call_tr(frame, event, arg):
                if event != "call":
                    return None
                rel = _tc_resolve(frame.f_code.co_filename)
                if rel is None:
                    return None
                _tc_hits.setdefault(rel, set()).add(frame.f_lineno)
                return _line_tr

            _tc_sys.settrace(_call_tr)
            _tc_threading.settrace(_call_tr)

    def _tc_dump():
        try:
            out = _tc_os.path.join(_tc_hit_dir, "pyhits-" + _tc_uuid.uuid4().hex[:12] + ".json")
            with open(out, "w", encoding="utf-8") as fh:
                _tc_json.dump({
                    "check": _TC_CHECK,
                    "armed": _tc_armed,
                    "reason": _tc_reason,
                    "hits": {k: sorted(v) for k, v in _tc_hits.items() if v},
                    "opened": sorted(_tc_opened),
                }, fh)
        except Exception:
            pass

    _tc_atexit.register(_tc_dump)
'''


def _safe_under(root: Path, rel_path: str) -> Path | None:
    if not isinstance(rel_path, str) or not rel_path or "\x00" in rel_path:
        return None
    posix = PurePosixPath(rel_path)
    if posix.is_absolute() or ".." in posix.parts or ".git" in posix.parts:
        return None
    resolved_root = root.resolve()
    target = (resolved_root / rel_path).resolve()
    try:
        if not target.is_relative_to(resolved_root):
            return None
    except ValueError:
        return None
    return target


def _remaining(deadline) -> float:
    if deadline is None or deadline == float("inf"):
        return 3600.0
    return float(deadline) - time.time()


def _run_in_sandbox(copy_root: Path, prepared_check: dict, manifest=None):
    if manifest is not None:
        with check_sandbox.sided("knockout", manifest):
            res = core._run_check(copy_root, prepared_check)
    else:
        res = core._run_check(copy_root, prepared_check)
    if isinstance(res, dict) and res.get("status") == "timed_out" and not res.get("timed_out"):
        res = {**res, "timed_out": True}
    return res


def _prepare_check(check: dict, policy: dict, deadline, dependency_dirs=None, manifest=None) -> dict:
    prepared = copy.deepcopy(check)
    if not prepared.get("scenario") and isinstance(prepared.get("argv"), list):
        prepared = core.with_case_report(prepared)
    left = max(1.0, _remaining(deadline))
    base_timeout = float(prepared.get("timeout") or max(30.0, float((policy or {}).get("light_seconds", 60))))
    prepared["timeout"] = min(base_timeout, left)
    prepared["_until"] = time.monotonic() + left
    prepared["_verifier_cases"] = "off"
    prepared.pop("_assertion_diagnosis", None)
    if isinstance(manifest, dict):
        for field, declared in (("assets", "asset_directories"), ("caches", "cache_directories")):
            if manifest.get(declared) and field not in prepared:
                prepared[field] = list(manifest[declared])
    if dependency_dirs and dependencies.ON_CHECK not in prepared:
        prepared[dependencies.ON_CHECK] = [dict(entry) for entry in dependency_dirs]
    return prepared


def _hardlink_or_copy(src, dst, *, follow_symlinks=True):
    if follow_symlinks or not os.path.islink(src):
        try:
            os.link(src, dst)
            return dst
        except OSError:
            pass
    return shutil.copy2(src, dst, follow_symlinks=follow_symlinks)


def _resolve_relocatable_contained_symlink(
    root_real: Path,
    start_dir_real: Path,
    raw_link: str,
    *,
    max_hops: int = 40,
) -> Path | None:
    """Simulate step-by-step symlink resolution strictly inside ``root_real`` as a virtual chroot.

    Rejects relative symlinks that traverse an intermediate symlink changing depth and subsequently
    climb above ``root_real`` (which would escape into the host filesystem once copied to ``copy_root``).
    """
    if not raw_link or "\x00" in raw_link or "\\" in raw_link or os.path.isabs(raw_link):
        return None
    try:
        cur_parts = list(start_dir_real.relative_to(root_real).parts)
    except ValueError:
        return None
    pending = [p for p in PurePosixPath(raw_link).parts if p not in ("", ".")]
    if not pending:
        return None
    hops = 0
    while pending:
        seg = pending.pop(0)
        if seg == "..":
            if not cur_parts:
                return None
            cur_parts.pop()
            continue
        cur_parts.append(seg)
        cand_p = root_real.joinpath(*cur_parts)
        if not os.path.lexists(cand_p):
            return None
        if cand_p.is_symlink():
            hops += 1
            if hops > max_hops:
                return None
            try:
                sub_link = os.readlink(cand_p)
            except OSError:
                return None
            if not sub_link or "\x00" in sub_link or "\\" in sub_link or os.path.isabs(sub_link):
                return None
            cur_parts.pop()
            sub_parts = [p for p in PurePosixPath(sub_link).parts if p not in ("", ".")]
            pending = sub_parts + pending
    final_p = root_real.joinpath(*cur_parts)
    try:
        resolved_p = final_p.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    return resolved_p if resolved_p.is_relative_to(root_real) else None


def _make_copy(tree: Path, scratch_dir: Path, prepared=None, overlay_file=None, *, copy_files: bool = False) -> tuple[Path, Path]:
    scratch = Path(scratch_dir)
    scratch.mkdir(parents=True, exist_ok=True)
    holder = Path(tempfile.mkdtemp(prefix="nanolize-challenger-", dir=str(scratch)))
    copy_root = holder / "tree"
    base_ign = shutil.ignore_patterns(
        ".git", ".nanolize", ".nanolize*", ".terraform", ".terragrunt-cache", "__pycache__", ".pytest_cache",
        *((".build", "DerivedData") if copy_files else ()),
    )
    try:
        tree_real = Path(tree).resolve(strict=True)
    except (OSError, RuntimeError):
        tree_real = None

    def _contained_ignore(cur_dir: str, names: list[str]) -> set[str]:
        ignored = set(base_ign(cur_dir, names))
        if tree_real is None:
            return set(names)
        try:
            cur_real = Path(cur_dir).resolve(strict=True)
            if not cur_real.is_relative_to(tree_real):
                return set(names)
        except (OSError, RuntimeError, ValueError):
            return set(names)
        for nm in names:
            if nm in ignored:
                continue
            ep = Path(cur_dir) / nm
            if ep.is_symlink():
                try:
                    raw_link = os.readlink(ep)
                except OSError:
                    ignored.add(nm)
                    continue
                if _resolve_relocatable_contained_symlink(tree_real, cur_real, raw_link) is None:
                    ignored.add(nm)
        return ignored

    shutil.copytree(
        tree,
        copy_root,
        symlinks=True,
        ignore=_contained_ignore,
        copy_function=(shutil.copy2 if copy_files else _hardlink_or_copy),
    )
    leaf_test_validity._lend_built(Path(tree), copy_root, prepared=prepared)
    if overlay_file is not None:
        rel_path, content = overlay_file
        target = _safe_under(copy_root, rel_path)
        if target is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.unlink(missing_ok=True)
            target.write_text(content, encoding="utf-8")
    return holder, copy_root


def prepare_coverage_hook(base_dir: Path, py_files: list[str]) -> tuple[Path, Path] | None:
    """Create a coverage scratch root + ``hit_dir`` to record per-check Python line hits."""
    if not py_files:
        return None
    root = Path(base_dir) / ("_tc_cov_" + uuid.uuid4().hex[:8])
    hit_dir = root / "hits"
    hit_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root, hit_dir


def wrap_check_for_coverage(check: dict, cov_root: Path, hit_dir: Path, py_files: list[str]) -> dict:
    """Write a check-specific ``sitecustomize.py`` hook and prepend it to ``PYTHONPATH``."""
    hook_dir = cov_root / ("hook_" + uuid.uuid4().hex[:8])
    hook_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    cfg_literal = repr({"check": str(check["name"]), "py_files": list(py_files), "hit_dir": str(hit_dir)})
    script = _COVERAGE_SITECUSTOMIZE.replace("__TC_CONFIG_JSON__", cfg_literal)
    (hook_dir / "sitecustomize.py").write_text(script, encoding="utf-8")
    env = dict(check.get("env") or {})
    existing_pp = env.get("PYTHONPATH")
    env["PYTHONPATH"] = f"{hook_dir}{os.pathsep}{existing_pp}" if existing_pp else str(hook_dir)
    writable = [*list(check.get("_writable") or ()), str(hook_dir), str(hit_dir)]
    updated = {**check, "env": env, "_writable": writable}
    if "env_allowlist" in updated and "PYTHONPATH" not in updated["env_allowlist"]:
        updated["env_allowlist"] = [*updated["env_allowlist"], "PYTHONPATH"]
    return updated


def collect_check_coverage_health(
    hit_dir: Path | None,
) -> tuple[dict[str, dict[str, set[int]]], dict[str, set[int]], set[str], dict[str, str]]:
    """Return ``(by_check, merged_lines, armed_checks, bailed_reasons)`` from ``pyhits-*.json`` files."""
    by_check: dict[str, dict[str, set[int]]] = {}
    merged: dict[str, set[int]] = {}
    armed: set[str] = set()
    bailed: dict[str, str] = {}
    if hit_dir is None or not Path(hit_dir).is_dir():
        return by_check, merged, armed, bailed
    for path in Path(hit_dir).glob("pyhits-*.json"):
        try:
            payload = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(payload, dict) or not isinstance(payload.get("check"), str):
            continue
        cname = payload["check"]
        is_armed = payload.get("armed", True)
        if not is_armed:
            bailed[cname] = str(payload.get("reason") or "bailed")
            continue
        armed.add(cname)
        hits = payload.get("hits")
        if not isinstance(hits, dict):
            continue
        c_bucket = by_check.setdefault(cname, {})
        for rel, lines in hits.items():
            if isinstance(rel, str) and isinstance(lines, list):
                s_check = c_bucket.setdefault(rel, set())
                s_merge = merged.setdefault(rel, set())
                for ln in lines:
                    if type(ln) is int and ln > 0:
                        s_check.add(ln)
                        s_merge.add(ln)
    return by_check, merged, armed, bailed


def prune_python_functions(content: str, drop_names: set[str]) -> str | None:
    """Remove named top-level test/scenario functions from Python ``content`` if valid Python remains."""
    if not drop_names:
        return content
    try:
        parsed = ast.parse(content)
    except (SyntaxError, ValueError):
        return None
    lines = content.splitlines(keepends=True)
    spans: list[tuple[int, int]] = []
    kept = 0
    for node in parsed.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name in drop_names:
                start = min([node.lineno, *(d.lineno for d in node.decorator_list)]) - 1
                end = getattr(node, "end_lineno", node.lineno)
                spans.append((start, end))
            elif node.name.startswith(("test_", "scenario_")):
                kept += 1
    if not spans or kept == 0:
        return None
    out = list(lines)
    for start, end in sorted(spans, reverse=True):
        del out[start:end]
    pruned = "".join(out)
    try:
        ast.parse(pruned)
    except (SyntaxError, ValueError):
        return None
    return pruned

DEFAULT_MAX_ROUNDS = "auto"
AUTO_BASE_MAX_ROUNDS = 3
AUTO_MAX_ROUNDS_CAP = 10
MAX_ROUNDS = 12
DEFAULT_MAX_COUNTEREXAMPLES = 8
MAX_COUNTEREXAMPLES = 64
DEFAULT_MAX_SURFACE_ITEMS = 16
MAX_SURFACE_ITEMS = 64
DEFAULT_ORIGINAL_REPEATS = 2
MAX_ORIGINAL_REPEATS = 3
DEFAULT_VERIFIER_WORKERS = min(4, os.cpu_count() or 1)
MAX_VERIFIER_WORKERS = 8
SUPPORTED_LANGUAGES = frozenset({"auto", "python", "node", "go", "rust", "cpp", "swift", "terraform"})
SUPPORTED_REF_ORACLE_MODES = frozenset({"off", "auto", "on"})
DEFAULT_REFERENCE_ORACLE_MODE = "on"
DIFF_TESTING_DIR = "differential"
LEDGER_FILE = "ledger.json"
RATCHET_DIR = "ratchet"
DEFAULT_CHALLENGER_TIMEOUT = 600
MIN_CHALLENGER_TIMEOUT = 30
MAX_CHALLENGER_TIMEOUT = 1800
DEFAULT_COVERAGE_BUDGET_SECONDS = 45.0
MIN_COVERAGE_BUDGET_SECONDS = 5.0
MAX_COVERAGE_BUDGET_SECONDS = 300.0
DEFAULT_STAGE_B_MAX_SHARDS = 3
MAX_STAGE_B_SHARDS = 12
DEFAULT_MAX_PER_SYMBOL_PER_ROUND = 1
MAX_PER_SYMBOL_PER_ROUND = 5
DEFAULT_MAX_PER_MODULE_PER_ROUND = 2
MAX_PER_MODULE_PER_ROUND = 8
CHALLENGER_SECONDS = float(DEFAULT_CHALLENGER_TIMEOUT)
CHALLENGER_OUTBOX_FILENAME = "nanolize_verified_probes.jsonl"
GAP = "differential_counterexamples_unresolved"

DEFAULT_FUZZ_MAX_SEEDS = 256
MIN_FUZZ_MAX_SEEDS = 1
MAX_FUZZ_MAX_SEEDS = 5000
DEFAULT_FUZZ_TIME_BUDGET_SECONDS = 1.5
MIN_FUZZ_TIME_BUDGET_SECONDS = 0.05
MAX_FUZZ_TIME_BUDGET_SECONDS = 30.0
DEFAULT_DIFFERENTIAL_FUZZING = {
    "enabled": False,
    "max_seeds": DEFAULT_FUZZ_MAX_SEEDS,
    "time_budget_seconds": DEFAULT_FUZZ_TIME_BUDGET_SECONDS,
}

DEFAULT_EARLY_STOP_MIN_ROUNDS = 2
DEFAULT_EARLY_STOP_MIN_NEW = 3
DEFAULT_EARLY_STOP_AUTO_MAX_ROUNDS = 5
DEFAULT_EARLY_STOP_PATIENCE = 1
DEFAULT_EARLY_STOP = {
    "enabled": True,
    "min_rounds": DEFAULT_EARLY_STOP_MIN_ROUNDS,
    "min_new_counterexamples": DEFAULT_EARLY_STOP_MIN_NEW,
    "auto_max_rounds": DEFAULT_EARLY_STOP_AUTO_MAX_ROUNDS,
    "patience_rounds": DEFAULT_EARLY_STOP_PATIENCE,
}

DEFAULT_CODEGRAPH_MAX_HOPS = 3
MIN_CODEGRAPH_MAX_HOPS = 1
MAX_CODEGRAPH_MAX_HOPS = 5
DEFAULT_CODEGRAPH_TIMEOUT_SECONDS = 120
MIN_CODEGRAPH_TIMEOUT_SECONDS = 5
MAX_CODEGRAPH_TIMEOUT_SECONDS = 600
DEFAULT_CODEGRAPH_ALIGNMENT = {
    "enabled": False,
    "max_hops": DEFAULT_CODEGRAPH_MAX_HOPS,
    "timeout_seconds": DEFAULT_CODEGRAPH_TIMEOUT_SECONDS,
}

DEFAULT_MAX_CONCURRENT_SHARDS = 6
MAX_DIFFERENTIAL_REPAIRS_LIMIT = 20

DEFAULT_DIFFERENTIAL_TESTING = {
    "enabled": True,
    "language": "auto",
    "reference_oracle": DEFAULT_REFERENCE_ORACLE_MODE,
    "review_invariants": True,
    "max_rounds": DEFAULT_MAX_ROUNDS,
    "early_stop": dict(DEFAULT_EARLY_STOP),
    "shards": "auto",
    "max_tests_per_round": "auto",
    "max_tests_per_symbol": DEFAULT_MAX_PER_SYMBOL_PER_ROUND,
    "max_tests_per_module": DEFAULT_MAX_PER_MODULE_PER_ROUND,
    "api_checks": True,
    "dynamic_tests": True,
}

_NON_PUBLIC_TOP_SCRIPTS = frozenset({"setup.py", "conftest.py", "noxfile.py", "fabfile.py"})
_VALID_SYMBOL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*\Z")
_VALID_ERROR_TYPE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}\Z")

_BUILTIN_EXCEPTION_NAMES = frozenset(
    name
    for name, obj in vars(builtins).items()
    if isinstance(obj, type) and issubclass(obj, BaseException)
)
PYTHON_ALLOWED_ERRORS = (
    _BUILTIN_EXCEPTION_NAMES
    | frozenset(ref_oracle_multilang.STANDARD_MISMATCH_ERRORS)
    | frozenset({
        "LinAlgError",
        "AxisError",
        "DTypePromotionError",
        "OutOfMemoryError",
        "CudaError",
        "BackendCompilerFailed",
        "ValidationError",
        "ConfigurationError",
        "CalledProcessError",
        "TimeoutExpired",
        "JSONDecodeError",
        "TOMLDecodeError",
        "YAMLError",
        "ParseError",
        "CompileError",
        "Timeout",
        "TestFailure",
    })
)
_RESERVED_PYTHON_SEALED_NAMES = frozenset({
    "ct_oracle",
    "CtSealedOracle",
    "CtIterProbe",
    "CtRng",
    "CtArgs",
    "_NANOLIZE_TWIN_FROZEN_SNAPSHOT",
    "CT_SNAPSHOT",
    "CT_PAY",
    "CT_ATTR_READERS",
    "CT_STEPS",
    "CT_MOD_NAME",
    "CT_NEEDS_CUDA",
    "CT_ACTIVE_CASE",
})
_RESERVED_PYTHON_CT_RE = re.compile(
    r"^ct_(?:rv_\d+|exc|oracle|sync_cuda|prepare_cuda_inputs|exec_cuda_step|split_return_iterators|case_key|encode|iso|fclose|cmp_num|eq_exact|approx_eq|trackable|observe_\w+|make_attr_reader|verify_mut|read_field|extract_\w+|is_\w+|dtype_tols|enc_\w+|norm_mod_str|exc_tags|cls_name|root_pkg|type_path|collect_grad_outputs|b64|copy|dc|io|it|json|math|os|pytest|torch|types|weakref|zlib|ItemsView|Iterator|KeysView|Mapping|MappingView|Sequence|ValuesView)\Z"
)

# Standard Python data-model protocol dunders allowed in public-contract tests.
ALLOWED_DUNDERS = frozenset({
    "__init__", "__call__", "__len__", "__iter__", "__next__", "__aiter__", "__anext__",
    "__enter__", "__exit__", "__aenter__", "__aexit__", "__getitem__", "__setitem__",
    "__delitem__", "__contains__", "__bool__", "__eq__", "__ne__", "__lt__", "__le__",
    "__gt__", "__ge__", "__hash__", "__add__", "__radd__", "__sub__", "__rsub__",
    "__mul__", "__rmul__", "__truediv__", "__floordiv__", "__mod__", "__matmul__",
    "__neg__", "__pos__", "__abs__", "__invert__", "__int__", "__float__", "__index__",
    "__bytes__", "__fspath__", "__copy__", "__deepcopy__", "__all__", "__version__",
})

# Explicitly banned reflection / internal-implementation dunders.
BANNED_DUNDERS = frozenset({
    "__code__", "__globals__", "__closure__", "__dict__", "__mro__", "__subclasses__",
    "__builtins__", "__func__", "__self__", "__wrapped__", "__module__", "__qualname__",
    "__annotations__", "__defaults__", "__kwdefaults__", "__class__", "__bases__",
    "__slots__", "__weakref__", "__file__", "__spec__", "__loader__", "__cached__",
})

# Modules or qualified functions forbidden in differential challenger counterexamples.
FORBIDDEN_IMPORTS = frozenset({
    "builtins", "subprocess", "socket", "urllib", "http", "ftplib", "smtplib", "requests",
    "httpx", "aiohttp", "ctypes", "cffi", "ast", "dis", "gc", "tracemalloc", "bdb", "pdb",
})
FORBIDDEN_CALL_NAMES = frozenset({
    "exec", "eval", "compile", "__import__", "breakpoint", "globals", "locals", "vars",
    "dir", "id", "repr", "ascii",
})
FORBIDDEN_INSPECT_ATTRS = frozenset({
    "getsource", "getsourcelines", "getfile", "getsourcefile", "getmodule", "getcomments",
    "getframeinfo", "currentframe", "stack", "trace", "getmembers", "getclosurevars",
})
FORBIDDEN_OS_ATTRS = frozenset({"system", "popen", "execv", "execve", "execl", "spawnv", "fork", "kill", "symlink", "link"})
FORBIDDEN_SHUTIL_ATTRS = frozenset({"rmtree"})
FORBIDDEN_QUALIFIED = (
    {f"inspect.{a}" for a in FORBIDDEN_INSPECT_ATTRS}
    | {f"os.{a}" for a in FORBIDDEN_OS_ATTRS}
    | {f"shutil.{a}" for a in FORBIDDEN_SHUTIL_ATTRS}
    | {"sys.modules", "io.open", "codecs.open"}
    | {f"builtins.{a}" for a in FORBIDDEN_CALL_NAMES}
)

# Trivial literals (including common platform/OS tags) ignored by anti-hardcoding checks.
TRIVIAL_LITERALS = frozenset({
    None, True, False, 0, 1, -1, 2, 0.0, 1.0, -1.0, "", " ", "\n", "\t", ",", ".", "/", ":", "_", "-",
    "utf-8", "utf8", "ascii", "r", "w", "rb", "wb", "a", "cpu", "cuda", "auto", "none", "default",
    "nt", "posix", "win32", "cygwin", "darwin", "linux", "linux2",
})

MAX_PROBED_CLEAN_PER_ROUND = 32
_REF_ORACLE_MODULES = frozenset({"ref_oracle"})
_ALLOWED_REF_ORACLE_APIS = frozenset({"check", "check_cuda", "state", "fuzz", "sweep", "Rng", "Args"})
_REF_ORACLE_ASSERTION_APIS = frozenset({"check", "check_cuda", "state", "fuzz", "sweep"})

DIFF_CHALLENGER_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["counterexamples", "probed_clean_symbols", "summary"],
    "properties": {
        "summary": {"type": "string"},
        "probed_clean_symbols": {
            "type": "array",
            "items": {"type": "string"},
        },
        "counterexamples": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "target_capability",
                    "target_symbol",
                    "category",
                    "rationale",
                    "test_code",
                ],
                "properties": {
                    "target_capability": {"type": "string"},
                    "target_symbol": {"type": "string"},
                    "category": {
                        "type": "string",
                        "enum": [
                            "behavior_divergence",
                            "anti_hardcoding",
                            "missing_public_symbol",
                            "missing_public_module",
                            "signature_narrowed",
                        ],
                    },
                    "rationale": {"type": "string"},
                    "test_code": {"type": "string"},
                },
            },
        },
    },
}


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def resolve_effective_test_budget(cfg: dict, plan: dict | None) -> int:
    """Resolve ``max_tests_per_round="auto"`` into ``min(18, max(8, 2 * K_kept_capabilities))``."""
    raw_val = cfg.get("max_tests_per_round", "auto")
    if raw_val == "auto":
        kept_caps: set[str] = set()
        if isinstance(plan, dict):
            sel_kept = set((plan.get("selection") or {}).get("kept") or ())
            for cap in (plan.get("capabilities") or ()):
                if not isinstance(cap, dict):
                    continue
                cid = cap.get("id")
                if not isinstance(cid, str) or not cid:
                    continue
                if sel_kept and cid not in sel_kept:
                    continue
                if cap.get("surface") == "internal":
                    continue
                kept_caps.add(cid)
            if not kept_caps and sel_kept:
                kept_caps = sel_kept
        k = max(1, len(kept_caps))
        return min(18, max(8, 2 * k))
    return int(raw_val)


def _parse_fuzzing_config(raw_fuzz, field_ns: str) -> dict:
    """Validate and normalize ``differential_fuzzing`` switch or configuration object."""
    if raw_fuzz is None or raw_fuzz is False or (isinstance(raw_fuzz, str) and raw_fuzz == "off"):
        return dict(DEFAULT_DIFFERENTIAL_FUZZING)
    if raw_fuzz is True or (isinstance(raw_fuzz, str) and raw_fuzz == "on"):
        return {**DEFAULT_DIFFERENTIAL_FUZZING, "enabled": True}
    if not isinstance(raw_fuzz, dict):
        raise ValueError(f'{field_ns} must be true, false, "on", "off" or an object')
    unknown = set(raw_fuzz) - (set(DEFAULT_DIFFERENTIAL_FUZZING) | {"progressive_seeds"})
    if unknown:
        raise ValueError(f"{field_ns} has unknown fields: " + ", ".join(sorted(unknown)))
    enabled_val = raw_fuzz.get("enabled", True)
    if type(enabled_val) is not bool:
        raise ValueError(f"{field_ns}.enabled must be boolean")
    max_seeds = raw_fuzz.get("max_seeds", DEFAULT_FUZZ_MAX_SEEDS)
    if type(max_seeds) is bool or not isinstance(max_seeds, int) or not MIN_FUZZ_MAX_SEEDS <= max_seeds <= MAX_FUZZ_MAX_SEEDS:
        raise ValueError(f"{field_ns}.max_seeds must be an integer in [{MIN_FUZZ_MAX_SEEDS}, {MAX_FUZZ_MAX_SEEDS}]")
    budget = raw_fuzz.get("time_budget_seconds", DEFAULT_FUZZ_TIME_BUDGET_SECONDS)
    if type(budget) is bool or not isinstance(budget, (int, float)) or not MIN_FUZZ_TIME_BUDGET_SECONDS <= float(budget) <= MAX_FUZZ_TIME_BUDGET_SECONDS:
        raise ValueError(
            f"{field_ns}.time_budget_seconds must be a number in [{MIN_FUZZ_TIME_BUDGET_SECONDS}, {MAX_FUZZ_TIME_BUDGET_SECONDS}]"
        )
    out_fuzz = {
        "enabled": enabled_val,
        "max_seeds": int(max_seeds),
        "time_budget_seconds": float(budget),
    }
    if "progressive_seeds" in raw_fuzz:
        progressive = raw_fuzz["progressive_seeds"]
        if type(progressive) is not bool:
            raise ValueError(f"{field_ns}.progressive_seeds must be boolean")
        out_fuzz["progressive_seeds"] = progressive
    return out_fuzz


def _is_early_stop_explicitly_enabled(raw_es) -> bool:
    """Whether ``raw_es`` explicitly requests ``early_stop`` enabled (unlike omitted ``None``)."""
    if raw_es is True or (isinstance(raw_es, str) and raw_es == "on"):
        return True
    if isinstance(raw_es, dict):
        return raw_es.get("enabled", True) is True
    return False


def _parse_early_stop_config(raw_es, field_ns: str) -> dict:
    """Validate and normalize ``early_stop`` switch or configuration object."""
    if raw_es is None or raw_es is True or (isinstance(raw_es, str) and raw_es == "on"):
        return dict(DEFAULT_EARLY_STOP)
    if raw_es is False or (isinstance(raw_es, str) and raw_es == "off"):
        return {**DEFAULT_EARLY_STOP, "enabled": False}
    if not isinstance(raw_es, dict):
        raise ValueError(f'{field_ns} must be true, false, "on", "off" or an object')
    unknown = set(raw_es) - set(DEFAULT_EARLY_STOP)
    if unknown:
        raise ValueError(f"{field_ns} has unknown fields: " + ", ".join(sorted(unknown)))
    enabled_val = raw_es.get("enabled", True)
    if type(enabled_val) is not bool:
        raise ValueError(f"{field_ns}.enabled must be boolean")
    min_rounds = raw_es.get("min_rounds", DEFAULT_EARLY_STOP_MIN_ROUNDS)
    if type(min_rounds) is bool or not isinstance(min_rounds, int) or not 1 <= min_rounds <= MAX_ROUNDS:
        raise ValueError(f"{field_ns}.min_rounds must be an integer in [1, {MAX_ROUNDS}]")
    min_new = raw_es.get("min_new_counterexamples", DEFAULT_EARLY_STOP_MIN_NEW)
    if type(min_new) is bool or not isinstance(min_new, int) or not 1 <= min_new <= MAX_COUNTEREXAMPLES:
        raise ValueError(f"{field_ns}.min_new_counterexamples must be an integer in [1, {MAX_COUNTEREXAMPLES}]")
    auto_cap = raw_es.get("auto_max_rounds", DEFAULT_EARLY_STOP_AUTO_MAX_ROUNDS)
    if type(auto_cap) is bool or not isinstance(auto_cap, int) or not 1 <= auto_cap <= MAX_ROUNDS:
        raise ValueError(f"{field_ns}.auto_max_rounds must be an integer in [1, {MAX_ROUNDS}]")
    patience = raw_es.get("patience_rounds", DEFAULT_EARLY_STOP_PATIENCE)
    if type(patience) is bool or not isinstance(patience, int) or not 1 <= patience <= MAX_ROUNDS:
        raise ValueError(f"{field_ns}.patience_rounds must be an integer in [1, {MAX_ROUNDS}]")
    return {
        "enabled": enabled_val,
        "min_rounds": int(min_rounds),
        "min_new_counterexamples": int(min_new),
        "auto_max_rounds": int(auto_cap),
        "patience_rounds": int(patience),
    }


def _parse_codegraph_alignment_config(raw_cg, field_ns: str) -> dict:
    """Validate and normalize ``codegraph_alignment`` switch or configuration object."""
    if raw_cg is None or raw_cg is False or (isinstance(raw_cg, str) and raw_cg == "off"):
        return dict(DEFAULT_CODEGRAPH_ALIGNMENT)
    if raw_cg is True or (isinstance(raw_cg, str) and raw_cg == "on"):
        return {**DEFAULT_CODEGRAPH_ALIGNMENT, "enabled": True}
    if not isinstance(raw_cg, dict):
        raise ValueError(f'{field_ns} must be true, false, "on", "off" or an object')
    unknown = set(raw_cg) - set(DEFAULT_CODEGRAPH_ALIGNMENT)
    if unknown:
        raise ValueError(f"{field_ns} has unknown fields: " + ", ".join(sorted(unknown)))
    enabled_val = raw_cg.get("enabled", True)
    if type(enabled_val) is not bool:
        raise ValueError(f"{field_ns}.enabled must be boolean")
    max_hops = raw_cg.get("max_hops", DEFAULT_CODEGRAPH_MAX_HOPS)
    if type(max_hops) is bool or not isinstance(max_hops, int) or not MIN_CODEGRAPH_MAX_HOPS <= max_hops <= MAX_CODEGRAPH_MAX_HOPS:
        raise ValueError(f"{field_ns}.max_hops must be an integer in [{MIN_CODEGRAPH_MAX_HOPS}, {MAX_CODEGRAPH_MAX_HOPS}]")
    timeout_s = raw_cg.get("timeout_seconds", DEFAULT_CODEGRAPH_TIMEOUT_SECONDS)
    if (
        type(timeout_s) is bool
        or not isinstance(timeout_s, (int, float))
        or not math.isfinite(float(timeout_s))
        or not MIN_CODEGRAPH_TIMEOUT_SECONDS <= float(timeout_s) <= MAX_CODEGRAPH_TIMEOUT_SECONDS
    ):
        raise ValueError(
            f"{field_ns}.timeout_seconds must be a number in [{MIN_CODEGRAPH_TIMEOUT_SECONDS}, {MAX_CODEGRAPH_TIMEOUT_SECONDS}]"
        )
    return {
        "enabled": enabled_val,
        "max_hops": int(max_hops),
        "timeout_seconds": float(timeout_s) if isinstance(timeout_s, float) else int(timeout_s),
    }


def _explicit_user_quota_flags(policy: dict | None) -> dict[str, bool]:
    """Detect which quota fields were explicitly pinned to integers by the caller's policy."""
    pol = policy if isinstance(policy, dict) else {}
    raw_dt = pol.get("differential_testing")
    dt_dict = raw_dt if isinstance(raw_dt, dict) else {}
    return {
        "max_tests_per_round": (
            "max_tests_per_round" in dt_dict
            and dt_dict.get("max_tests_per_round") != "auto"
            and isinstance(dt_dict.get("max_tests_per_round"), int)
            and type(dt_dict.get("max_tests_per_round")) is not bool
        ),
        "max_tests_per_module": "max_tests_per_module" in dt_dict,
        "max_api_checks_per_round": "max_api_checks_per_round" in dt_dict,
    }


def diff_test_config(policy, *, check_cross_field: bool = True) -> dict:
    """Return normalized ``check_validation.differential_testing`` configuration."""
    pol = policy or {}
    raw = pol.get("differential_testing")
    top_fuzz = pol.get("differential_fuzzing")
    top_es = pol.get("differential_early_stop")
    top_cg = pol.get("differential_codegraph_alignment")
    field_ns = "check_validation.differential_testing"
    defaults = {
        "enabled": False,
        "language": "auto",
        "reference_oracle": DEFAULT_REFERENCE_ORACLE_MODE,
        "differential_fuzzing": dict(DEFAULT_DIFFERENTIAL_FUZZING),
        "codegraph_alignment": dict(DEFAULT_CODEGRAPH_ALIGNMENT),
        "review_invariants": False,
        "max_differential_repairs": None,
        "max_rounds": DEFAULT_MAX_ROUNDS,
        "early_stop": dict(DEFAULT_EARLY_STOP),
        "shards": "auto",
        "max_tests_per_round": "auto",
        "max_tests_per_symbol": DEFAULT_MAX_PER_SYMBOL_PER_ROUND,
        "max_tests_per_module": DEFAULT_MAX_PER_MODULE_PER_ROUND,
        "api_checks": True,
        "max_api_checks_per_round": DEFAULT_MAX_SURFACE_ITEMS,
        "dynamic_tests": True,
        "retry_empty_shards": True,
        "reference_repeats": DEFAULT_ORIGINAL_REPEATS,
        "hardcoding_check": True,
        "generator_timeout": DEFAULT_CHALLENGER_TIMEOUT,
        "batch_execution": True,
        "verifier_workers": DEFAULT_VERIFIER_WORKERS,
        "coverage_guided": True,
        "coverage_timeout": DEFAULT_COVERAGE_BUDGET_SECONDS,
        "max_concurrent_shards": DEFAULT_MAX_CONCURRENT_SHARDS,
        "merge_light_shards": True,
        "unchanged_shard_rotation": True,
        "streaming_wave2_retry": True,
        "local_repair_high_effort": True,
        "challenger_low_risk_high_effort": False,
    }
    parsed_top_fuzz = (
        _parse_fuzzing_config(top_fuzz, "check_validation.differential_fuzzing")
        if top_fuzz is not None
        else None
    )
    parsed_top_es = (
        _parse_early_stop_config(top_es, "check_validation.differential_early_stop")
        if top_es is not None
        else None
    )
    parsed_top_cg = (
        _parse_codegraph_alignment_config(top_cg, "check_validation.differential_codegraph_alignment")
        if top_cg is not None
        else None
    )
    if raw is False:
        if check_cross_field:
            if parsed_top_fuzz is not None and parsed_top_fuzz["enabled"]:
                raise ValueError(
                    "check_validation.differential_fuzzing cannot be enabled when check_validation.differential_testing is false"
                )
            if top_es is not None and _is_early_stop_explicitly_enabled(top_es):
                raise ValueError(
                    "check_validation.differential_early_stop cannot be enabled when check_validation.differential_testing is false"
                )
            if parsed_top_cg is not None and parsed_top_cg["enabled"]:
                raise ValueError(
                    "check_validation.differential_codegraph_alignment cannot be enabled when check_validation.differential_testing is false"
                )
        out_off = dict(defaults)
        if parsed_top_fuzz is not None:
            out_off["differential_fuzzing"] = parsed_top_fuzz
        if parsed_top_es is not None:
            out_off["early_stop"] = parsed_top_es
        if parsed_top_cg is not None:
            out_off["codegraph_alignment"] = parsed_top_cg
        return out_off
    if raw is None:
        fuzz_auto_on = parsed_top_fuzz is not None and parsed_top_fuzz["enabled"]
        es_auto_on = top_es is not None and _is_early_stop_explicitly_enabled(top_es)
        cg_auto_on = parsed_top_cg is not None and parsed_top_cg["enabled"]
        if fuzz_auto_on or es_auto_on or cg_auto_on:
            raw = {"enabled": True}
            if parsed_top_fuzz is not None:
                raw["differential_fuzzing"] = parsed_top_fuzz
            if parsed_top_es is not None:
                raw["early_stop"] = parsed_top_es
            if parsed_top_cg is not None:
                raw["codegraph_alignment"] = parsed_top_cg
        else:
            out_none = dict(defaults)
            if parsed_top_fuzz is not None:
                out_none["differential_fuzzing"] = parsed_top_fuzz
            if parsed_top_es is not None:
                out_none["early_stop"] = parsed_top_es
            if parsed_top_cg is not None:
                out_none["codegraph_alignment"] = parsed_top_cg
            return out_none
    if raw is True or (isinstance(raw, str) and raw == "auto"):
        raw = {"enabled": True}
    if not isinstance(raw, dict):
        raise ValueError(f'{field_ns} must be true, false, "auto" or an object')
    unknown = set(raw) - set(defaults)
    if unknown:
        raise ValueError(f"{field_ns} has unknown fields: " + ", ".join(sorted(unknown)))
    if "enabled" in raw:
        enabled_flag = raw["enabled"]
        if type(enabled_flag) is not bool:
            raise ValueError(f"{field_ns}.enabled must be boolean")
    else:
        enabled_flag = True
    for bkey in (
        "api_checks",
        "dynamic_tests",
        "retry_empty_shards",
        "hardcoding_check",
        "batch_execution",
        "coverage_guided",
        "merge_light_shards",
        "unchanged_shard_rotation",
        "streaming_wave2_retry",
        "local_repair_high_effort",
        "challenger_low_risk_high_effort",
    ):
        if bkey in raw and type(raw[bkey]) is not bool:
            raise ValueError(f"{field_ns}.{bkey} must be boolean")
    max_conc_dt = raw.get("max_concurrent_shards", DEFAULT_MAX_CONCURRENT_SHARDS)
    if type(max_conc_dt) is bool or not isinstance(max_conc_dt, int) or not 1 <= max_conc_dt <= MAX_STAGE_B_SHARDS:
        raise ValueError(f"{field_ns}.max_concurrent_shards must be an integer in [1, {MAX_STAGE_B_SHARDS}]")
    max_rounds = raw.get("max_rounds", DEFAULT_MAX_ROUNDS)
    if max_rounds != "auto" and (
        type(max_rounds) is bool or not isinstance(max_rounds, int) or not 1 <= max_rounds <= MAX_ROUNDS
    ):
        raise ValueError(f'{field_ns}.max_rounds must be "auto" or an integer in [1, {MAX_ROUNDS}]')
    max_diff_repairs = raw.get("max_differential_repairs", None)
    if max_diff_repairs is not None and (
        type(max_diff_repairs) is bool
        or not isinstance(max_diff_repairs, int)
        or not 0 <= max_diff_repairs <= MAX_DIFFERENTIAL_REPAIRS_LIMIT
    ):
        raise ValueError(
            f"{field_ns}.max_differential_repairs must be null or an integer in [0, {MAX_DIFFERENTIAL_REPAIRS_LIMIT}]"
        )
    raw_max_tests = raw.get("max_tests_per_round", "auto")
    if raw_max_tests != "auto" and (
        type(raw_max_tests) is bool or not isinstance(raw_max_tests, int) or not 1 <= raw_max_tests <= MAX_COUNTEREXAMPLES
    ):
        raise ValueError(f'{field_ns}.max_tests_per_round must be "auto" or an integer in [1, {MAX_COUNTEREXAMPLES}]')
    max_surf = raw.get("max_api_checks_per_round", DEFAULT_MAX_SURFACE_ITEMS)
    if max_surf is not None and (
        type(max_surf) is bool or not isinstance(max_surf, int) or not 1 <= max_surf <= MAX_SURFACE_ITEMS
    ):
        raise ValueError(f"{field_ns}.max_api_checks_per_round must be null or an integer in [1, {MAX_SURFACE_ITEMS}]")
    repeats = raw.get("reference_repeats", DEFAULT_ORIGINAL_REPEATS)
    if type(repeats) is bool or not isinstance(repeats, int) or not 1 <= repeats <= MAX_ORIGINAL_REPEATS:
        raise ValueError(f"{field_ns}.reference_repeats must be an integer in [1, {MAX_ORIGINAL_REPEATS}]")
    timeout = raw.get("generator_timeout", DEFAULT_CHALLENGER_TIMEOUT)
    if type(timeout) is bool or not isinstance(timeout, (int, float)) or not MIN_CHALLENGER_TIMEOUT <= float(timeout) <= MAX_CHALLENGER_TIMEOUT:
        raise ValueError(f"{field_ns}.generator_timeout must be a number in [{MIN_CHALLENGER_TIMEOUT}, {MAX_CHALLENGER_TIMEOUT}]")
    workers = raw.get("verifier_workers", DEFAULT_VERIFIER_WORKERS)
    if type(workers) is bool or not isinstance(workers, int) or not 1 <= workers <= MAX_VERIFIER_WORKERS:
        raise ValueError(f"{field_ns}.verifier_workers must be an integer in [1, {MAX_VERIFIER_WORKERS}]")
    cov_budget = raw.get("coverage_timeout", DEFAULT_COVERAGE_BUDGET_SECONDS)
    if type(cov_budget) is bool or not isinstance(cov_budget, (int, float)) or not MIN_COVERAGE_BUDGET_SECONDS <= float(cov_budget) <= MAX_COVERAGE_BUDGET_SECONDS:
        raise ValueError(f"{field_ns}.coverage_timeout must be a number in [{MIN_COVERAGE_BUDGET_SECONDS}, {MAX_COVERAGE_BUDGET_SECONDS}]")
    max_shards = raw.get("shards", "auto")
    if max_shards not in ("auto", "per_capability") and (
        type(max_shards) is bool or not isinstance(max_shards, int) or not 1 <= max_shards <= MAX_STAGE_B_SHARDS
    ):
        raise ValueError(f'{field_ns}.shards must be "auto" or an integer in [1, {MAX_STAGE_B_SHARDS}]')
    raw_ref = raw.get("reference_oracle", DEFAULT_REFERENCE_ORACLE_MODE)
    if raw_ref is True:
        ref_mode = "on"
    elif raw_ref is False:
        ref_mode = "off"
    elif isinstance(raw_ref, str) and raw_ref in SUPPORTED_REF_ORACLE_MODES:
        ref_mode = raw_ref
    else:
        raise ValueError(f'{field_ns}.reference_oracle must be "off", "auto", "on", true or false')
    max_per_sym = raw.get("max_tests_per_symbol", DEFAULT_MAX_PER_SYMBOL_PER_ROUND)
    if type(max_per_sym) is bool or not isinstance(max_per_sym, int) or not 1 <= max_per_sym <= MAX_PER_SYMBOL_PER_ROUND:
        raise ValueError(f"{field_ns}.max_tests_per_symbol must be an integer in [1, {MAX_PER_SYMBOL_PER_ROUND}]")
    max_per_mod = raw.get("max_tests_per_module", DEFAULT_MAX_PER_MODULE_PER_ROUND)
    if type(max_per_mod) is bool or not isinstance(max_per_mod, int) or not 1 <= max_per_mod <= MAX_PER_MODULE_PER_ROUND:
        raise ValueError(f"{field_ns}.max_tests_per_module must be an integer in [1, {MAX_PER_MODULE_PER_ROUND}]")
    lang = raw.get("language", "auto")
    if not isinstance(lang, str) or lang not in SUPPORTED_LANGUAGES:
        raise ValueError(f"{field_ns}.language must be one of " + ", ".join(sorted(SUPPORTED_LANGUAGES)))
    if "differential_fuzzing" in raw:
        fuzz_cfg = _parse_fuzzing_config(raw["differential_fuzzing"], f"{field_ns}.differential_fuzzing")
        if check_cross_field and parsed_top_fuzz is not None and fuzz_cfg["enabled"] != parsed_top_fuzz["enabled"]:
            raise ValueError(
                f"Conflicting differential_fuzzing settings at check_validation and {field_ns}.differential_fuzzing"
            )
    elif parsed_top_fuzz is not None:
        fuzz_cfg = parsed_top_fuzz
    else:
        fuzz_cfg = dict(DEFAULT_DIFFERENTIAL_FUZZING)
    if check_cross_field and fuzz_cfg["enabled"]:
        if not enabled_flag:
            raise ValueError(f"{field_ns}.differential_fuzzing cannot be enabled when {field_ns}.enabled is false")
        if ref_mode == "off":
            raise ValueError(f"{field_ns}.differential_fuzzing requires reference_oracle != 'off'")
    if "early_stop" in raw:
        es_cfg = _parse_early_stop_config(raw["early_stop"], f"{field_ns}.early_stop")
        if check_cross_field and parsed_top_es is not None and es_cfg["enabled"] != parsed_top_es["enabled"]:
            raise ValueError(
                f"Conflicting differential_early_stop settings at check_validation and {field_ns}.early_stop"
            )
        if check_cross_field and not enabled_flag and _is_early_stop_explicitly_enabled(raw["early_stop"]):
            raise ValueError(f"{field_ns}.early_stop cannot be enabled when {field_ns}.enabled is false")
    elif parsed_top_es is not None:
        if check_cross_field and not enabled_flag and _is_early_stop_explicitly_enabled(top_es):
            raise ValueError(f"{field_ns}.early_stop cannot be enabled when {field_ns}.enabled is false")
        es_cfg = parsed_top_es
    else:
        es_cfg = dict(DEFAULT_EARLY_STOP)

    if "codegraph_alignment" in raw:
        cg_cfg = _parse_codegraph_alignment_config(raw["codegraph_alignment"], f"{field_ns}.codegraph_alignment")
        if check_cross_field and parsed_top_cg is not None and cg_cfg["enabled"] != parsed_top_cg["enabled"]:
            raise ValueError(
                f"Conflicting differential_codegraph_alignment settings at check_validation and {field_ns}.codegraph_alignment"
            )
    elif parsed_top_cg is not None:
        cg_cfg = parsed_top_cg
    else:
        cg_cfg = dict(DEFAULT_CODEGRAPH_ALIGNMENT)
    if check_cross_field and cg_cfg["enabled"] and not enabled_flag:
        raise ValueError(f"{field_ns}.codegraph_alignment cannot be enabled when {field_ns}.enabled is false")

    eff_api_checks = raw.get("api_checks", True)
    eff_dynamic_tests = raw.get("dynamic_tests", True)
    if "review_invariants" in raw:
        review = raw["review_invariants"]
        if type(review) is not bool:
            raise ValueError(f"{field_ns}.review_invariants must be boolean")
        if check_cross_field and review and not (enabled_flag and eff_dynamic_tests):
            raise ValueError(f"{field_ns}.review_invariants requires enabled differential_testing and dynamic_tests")
    else:
        review = bool(enabled_flag and eff_dynamic_tests)

    return {
        "enabled": enabled_flag,
        "review_invariants": review,
        "max_differential_repairs": max_diff_repairs,
        "language": lang,
        "reference_oracle": ref_mode,
        "differential_fuzzing": fuzz_cfg,
        "codegraph_alignment": cg_cfg,
        "max_rounds": max_rounds,
        "early_stop": es_cfg,
        "shards": max_shards,
        "max_tests_per_round": raw_max_tests,
        "max_tests_per_symbol": max_per_sym,
        "max_tests_per_module": max_per_mod,
        "api_checks": eff_api_checks,
        "max_api_checks_per_round": max_surf,
        "dynamic_tests": eff_dynamic_tests,
        "retry_empty_shards": raw.get("retry_empty_shards", True),
        "reference_repeats": repeats,
        "hardcoding_check": raw.get("hardcoding_check", True),
        "generator_timeout": float(timeout) if isinstance(timeout, float) else int(timeout),
        "batch_execution": raw.get("batch_execution", True),
        "verifier_workers": workers,
        "coverage_guided": raw.get("coverage_guided", True),
        "coverage_timeout": float(cov_budget),
        "max_concurrent_shards": int(max_conc_dt),
        "merge_light_shards": raw.get("merge_light_shards", True),
        "unchanged_shard_rotation": raw.get("unchanged_shard_rotation", True),
        "streaming_wave2_retry": raw.get("streaming_wave2_retry", True),
        "local_repair_high_effort": raw.get("local_repair_high_effort", True),
        "challenger_low_risk_high_effort": raw.get("challenger_low_risk_high_effort", False),
    }


def differential_repair_limit(policy_or_config) -> int | None:
    """Dedicated limit on pure differential repairs (``None``: uses legacy shared behavior repair pool)."""
    if not isinstance(policy_or_config, dict):
        return None
    policy = (
        policy_or_config["check_validation"]
        if "check_validation" in policy_or_config and isinstance(policy_or_config.get("check_validation"), dict)
        else policy_or_config
    )
    try:
        cfg = diff_test_config(policy)
    except ValueError:
        return None
    if not cfg.get("enabled"):
        return None
    lim = cfg.get("max_differential_repairs")
    return int(lim) if (isinstance(lim, int) and type(lim) is not bool) else None


def differential_repairs_left(config, progress) -> int | None:
    """Remaining dedicated differential repairs for ``progress``; ``None`` when no dedicated limit applies."""
    lim = differential_repair_limit(config)
    if lim is None:
        return None
    used = int((progress or {}).get("differential_repair_attempts") or 0)
    return max(0, lim - used)


def is_differential_cleared(diff_rec: dict | None) -> bool:
    """Return True strictly when differential verification completed cleanly with zero open gaps.

    Zero-budget non-runs (``round == 0`` / ``completeness == 'not_run'``), missing/truncated/unsupported
    tools (``completeness == 'partial'``), unavailable runner/oracle outcomes, and open counterexamples
    all return ``False``.
    """
    if not isinstance(diff_rec, dict):
        return False
    if diff_rec.get("outcome") not in ("converged", "budget_exhausted"):
        return False
    if diff_rec.get("open_counterexamples"):
        return False
    if diff_rec.get("challenger_error") or diff_rec.get("challenger_unavailable") or diff_rec.get("oracle_unavailable"):
        return False
    if diff_rec.get("ratchet_status") == "not_run":
        return False
    r_tot = diff_rec.get("ratchet_total")
    r_pas = diff_rec.get("ratchet_passed")
    if isinstance(r_tot, int) and isinstance(r_pas, int) and r_pas < r_tot:
        return False
    comp = diff_rec.get("completeness")
    if comp is not None:
        return comp == "complete"
    if "discovery_rounds_run" in diff_rec or "round" in diff_rec:
        disc_rounds = diff_rec["discovery_rounds_run"] if "discovery_rounds_run" in diff_rec else diff_rec["round"]
        if not isinstance(disc_rounds, int) or type(disc_rounds) is bool or disc_rounds < 1:
            return False
    elif diff_rec.get("reason") == "repair_budget_exhausted":
        return False
    return True


def seal_discovery_after_repair_start(job_dir: Path, config: dict | None, plan: dict | None = None) -> None:
    """Seal open discovery round on ``differential/ledger.json`` once a differential repair starts so a
    rejected repair or ``restore_candidate`` can never re-open single-round discovery."""
    ledger_p = Path(job_dir) / DIFF_TESTING_DIR / "ledger.json"
    if not ledger_p.is_file():
        return
    try:
        cfg = diff_test_config((config or {}).get("check_validation"))
        led = load_ledger(job_dir)
    except Exception:
        return
    changed = False
    if "active_discovery" in led:
        led.pop("active_discovery", None)
        changed = True
    disc_cnt = int(led.get("discovery_rounds_run", led.get("rounds_run", 0)) or 0)
    eff_max = resolve_effective_max_rounds(cfg, plan, led)
    if disc_cnt >= eff_max and not led.get("discovery_sealed"):
        led["discovery_sealed"] = True
        changed = True
    if changed:
        _commit_ratchet_and_ledger(Path(job_dir), led, [])


def fuzzing_enabled(policy_or_config) -> bool:
    """Whether ``differential_fuzzing`` is enabled in a job ``config`` or ``check_validation`` policy."""
    if not isinstance(policy_or_config, dict):
        return False
    policy = (
        policy_or_config["check_validation"]
        if "check_validation" in policy_or_config and isinstance(policy_or_config.get("check_validation"), dict)
        else policy_or_config
    )
    cfg = diff_test_config(policy)
    return bool(cfg.get("enabled") and (cfg.get("differential_fuzzing") or {}).get("enabled"))


def codegraph_alignment_enabled(policy_or_config) -> bool:
    """Whether ``codegraph_alignment`` is enabled in a job ``config`` or ``check_validation`` policy."""
    if not isinstance(policy_or_config, dict):
        return False
    policy = (
        policy_or_config["check_validation"]
        if "check_validation" in policy_or_config and isinstance(policy_or_config.get("check_validation"), dict)
        else policy_or_config
    )
    cfg = diff_test_config(policy)
    return bool(cfg.get("enabled") and (cfg.get("codegraph_alignment") or {}).get("enabled"))


def enabled(config) -> bool:
    """Whether ``config`` (a job's config dict) has Post-Author Differential Testing enabled."""
    if not isinstance(config, dict):
        return False
    from . import product_contract
    if product_contract.enabled(config):
        return False
    policy = config.get("check_validation")
    if not isinstance(policy, dict):
        return False
    try:
        return bool(diff_test_config(policy).get("enabled"))
    except ValueError:
        return False


def available(config) -> bool:
    """``Tool.available`` predicate for ``challenge_candidate`` (controller non-draft jobs)."""
    from . import pair, product_contract
    if not enabled(config) or pair.role(config) == "draft" or product_contract.enabled(config):
        return False
    strat = (config or {}).get("strategy")
    name = (strat.get("name") if isinstance(strat, dict) else strat) or "fixed"
    return name not in ("fixed", "product")


def behavior_ready(plan: dict, report: dict | None, candidate_passed: bool, installation: dict | None) -> bool:
    """Whether a candidate's full behavior comparison is ready for Post-Author Differential Testing.

    True when full behavior comparison passed every executed retained criterion with zero failures
    and zero unsafe/repairable findings — even when permanent scope-boundary gaps or non-behavior
    packaging/installation failures keep strict ``rewrite_stages.checks_accepted`` False.
    Preserves ``checks_accepted`` unchanged globally.
    """
    if not isinstance(report, dict) or report.get("verification_scope", "full") != "full":
        return False
    if installation is not None and not isinstance(installation, dict):
        return False
    from . import rewrite_stages as stages
    from .repair_policy import classify_verification_failures, criteria

    if isinstance(installation, dict) and stages.checks_accepted(plan, report, candidate_passed, installation):
        return True
    decision = classify_verification_failures(plan, report)
    retained = criteria(plan, report, decision)
    return (
        bool(candidate_passed)
        and not decision["repairable"]
        and not decision["unsafe"]
        and not decision["failed_checks"]
        and report.get("status") == "checks_passed"
        and bool(retained)
        and all(ok for _, ok in retained)
    )


# ---------------------------------------------------------------------------
# Static Public Surface & Anti-Hardcoding Analysis (read-only AST)
# ---------------------------------------------------------------------------

def _is_public_relpath(rel_path: str) -> bool:
    """True for non-private Python module paths (no leading ``_`` except ``__init__.py``)."""
    posix = PurePosixPath(rel_path)
    if posix.suffix != ".py":
        return False
    parts = list(posix.parts)
    if len(parts) == 1 and parts[0] in _NON_PUBLIC_TOP_SCRIPTS:
        return False
    if parts and parts[0] == "src":
        parts = parts[1:]
    if not parts:
        return False
    for part in parts[:-1]:
        if part.startswith("_"):
            return False
    stem = Path(parts[-1]).stem
    if stem == "__init__":
        return len(parts) >= 2
    return not stem.startswith("_")


def _relpath_to_module(rel_path: str) -> str:
    parts = list(PurePosixPath(rel_path).parts)
    if parts and parts[0] == "src":
        parts = parts[1:]
    if not parts:
        return ""
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    else:
        parts[-1] = Path(parts[-1]).stem
    return ".".join(parts)


def _carried_set(plan: dict) -> set[str]:
    from .capabilities import carried_paths
    try:
        return set(carried_paths(plan))
    except Exception:
        return set()


def _all_retained_py_files(plan: dict) -> list[str]:
    """All retained Python files (including ``_private.py``) for global original literal collection."""
    retained = (plan.get("selection") or {}).get("retained_files") or []
    found = {rel for rel in retained if isinstance(rel, str) and rel.endswith(".py")}
    for cap in plan.get("capabilities") or []:
        for rel in cap.get("files") or cap.get("source_files") or []:
            if isinstance(rel, str) and rel.endswith(".py") and (not retained or rel in retained):
                found.add(rel)
    return sorted(found)


def _retained_public_py_files(plan: dict, *, apply_graph_contract: bool = True) -> dict[str, str]:
    """Map ``rel_path -> capability_id`` for retained, non-carried, external public Python files.

    When ``apply_graph_contract`` is True and ``graph_contract`` is enabled in ``plan["manifest"]``,
    only modules explicitly named in the external contract (plus ``__init__.py``) are included so
    Stage A never forces uncontracted submodule filenames onto an Author refactoring under a graph contract.
    """
    carried = _carried_set(plan)
    kept_caps = set((plan.get("selection") or {}).get("kept") or [])
    retained_files = set((plan.get("selection") or {}).get("retained_files") or [])
    manifest = plan.get("manifest") if isinstance(plan, dict) else None

    # If graph_contract is enabled, determine which modules participate in external kept contracts.
    contract_modules: set[str] | None = None
    if apply_graph_contract and isinstance(manifest, dict) and graph_contract.enabled(manifest):
        try:
            kept_names = graph_contract.names(manifest, kept_caps)
            if kept_names:
                contract_modules = set()
                for qname in kept_names:
                    if isinstance(qname, str) and "." in qname:
                        contract_modules.add(qname.rsplit(".", 1)[0])
                        contract_modules.add(qname)
        except Exception:
            contract_modules = None

    mapping: dict[str, str] = {}
    for cap in plan.get("capabilities") or []:
        cid = cap.get("id")
        if not cid or (kept_caps and cid not in kept_caps):
            continue
        if cap.get("surface") == "internal":
            continue
        for rel in cap.get("files") or cap.get("source_files") or []:
            if not isinstance(rel, str) or rel in carried:
                continue
            if retained_files and rel not in retained_files:
                continue
            if not _is_public_relpath(rel):
                continue
            if contract_modules is not None:
                mod = _relpath_to_module(rel)
                if not rel.endswith("/__init__.py") and mod not in contract_modules:
                    continue
            mapping.setdefault(rel, cid)

    if not mapping and retained_files and contract_modules is None:
        for rel in sorted(retained_files):
            if rel not in carried and _is_public_relpath(rel):
                mapping[rel] = "core"
    return mapping


def _removed_only_files(plan: dict) -> set[str]:
    """Files belonging exclusively to removed capabilities (used for Gate 2 defense-in-depth)."""
    removed_caps = set((plan.get("selection") or {}).get("removed") or [])
    retained_files = set((plan.get("selection") or {}).get("retained_files") or [])
    out: set[str] = set()
    for cap in plan.get("capabilities") or []:
        if cap.get("id") not in removed_caps:
            continue
        for rel in cap.get("files") or cap.get("source_files") or []:
            if isinstance(rel, str) and rel not in retained_files:
                out.add(rel)
    return out


def _excluded_module_prefixes(plan: dict, *, original_root: Path | None = None) -> set[str]:
    """Module prefixes belonging strictly to removed capabilities (must not be tested)."""
    retained_files = set((plan.get("selection") or {}).get("retained_files") or [])
    if not retained_files:
        kept_ids = set((plan.get("selection") or {}).get("kept") or [])
        if kept_ids:
            for cap in plan.get("capabilities") or ():
                if isinstance(cap, dict) and cap.get("id") in kept_ids:
                    retained_files.update(f for f in (cap.get("files") or ()) if isinstance(f, str))
    retained_mods = {_relpath_to_module(f) for f in retained_files if isinstance(f, str) and f.endswith(".py")}
    retained_stems = {PurePosixPath(f).with_suffix("").as_posix() for f in retained_files if isinstance(f, str) and not f.endswith(".py")}
    retained_ancestors: set[str] = set()
    for rf in retained_files:
        if not isinstance(rf, str):
            continue
        cur_parent = PurePosixPath(rf).parent
        while cur_parent.as_posix() not in ("", "."):
            retained_ancestors.add(cur_parent.as_posix())
            cur_parent = cur_parent.parent
    removed_only = _removed_only_files(plan)
    excluded: set[str] = set()
    for rel in removed_only:
        if rel.endswith(".py"):
            mod = _relpath_to_module(rel)
            if mod and mod not in retained_mods:
                excluded.add(mod)
        elif rel.lower().endswith((".tf", ".tofu", ".tf.json", ".tofu.json", ".hcl")):
            mod_dir = PurePosixPath(rel).parent.as_posix()
            if mod_dir not in ("", ".") and mod_dir not in retained_ancestors:
                excluded.add(mod_dir)
            stem = PurePosixPath(rel).with_suffix("").as_posix()
            if stem and stem not in retained_stems and stem not in retained_ancestors:
                excluded.add(stem)
        else:
            stem = PurePosixPath(rel).with_suffix("").as_posix()
            if stem and stem not in retained_stems:
                if stem not in retained_ancestors:
                    excluded.add(stem)
                parts = PurePosixPath(rel).parts
                if len(parts) >= 2 and parts[0] not in ("src", "srcs", "lib", "pkg", "include", "Sources", "Source"):
                    if parts[0] not in retained_ancestors:
                        excluded.add(parts[0])
                    elif len(parts) >= 3:
                        cand_sub = f"{parts[0]}/{parts[1]}"
                        if parts[1] not in retained_ancestors and cand_sub not in retained_ancestors:
                            excluded.add(parts[1])
                elif len(parts) >= 3:
                    cand_sub = f"{parts[0]}/{parts[1]}"
                    if parts[1] not in retained_ancestors and cand_sub not in retained_ancestors:
                        excluded.add(parts[1])
    if original_root is not None and removed_only:
        orig_p = Path(original_root)
        if orig_p.is_dir() and ((orig_p / "Package.swift").is_file() or any(orig_p.glob("Package@swift-*.swift"))):
            from . import differential_adapters as _da_ex, repository as _repo_ex

            sw_det = _da_ex._parse_swiftpm_manifest_details(orig_p)
            if isinstance(sw_det, dict):
                for t_nm, t_rule in (sw_det.get("library_target_rules") or {}).items():
                    if (
                        any(_repo_ex._swift_rule_matches_path(rf.strip("/"), t_rule) for rf in removed_only if isinstance(rf, str))
                        and not any(_repo_ex._swift_rule_matches_path(kf.strip("/"), t_rule) for kf in retained_files if isinstance(kf, str))
                    ):
                        excluded.add(t_nm)
    return excluded


def _graph_contract_scope(
    plan: dict | None,
    language: str = "python",
    *,
    original_root: Path | None = None,
) -> tuple[bool, set[str], set[str], set[str]]:
    """Return ``(strict_enabled, contract_symbols, contract_modules, project_roots)`` for ``plan``."""
    if not isinstance(plan, dict):
        return False, set(), set(), set()
    manifest = plan.get("manifest")
    kept_caps = set((plan.get("selection") or {}).get("kept") or [])
    kept_names: set[str] = set()
    if isinstance(manifest, dict) and graph_contract.enabled(manifest):
        try:
            py_names = set(graph_contract.names(manifest, kept_caps or None))
            es_names = set(graph_contract.es_names(manifest, kept_caps or None))
            kept_names = py_names | es_names
        except Exception:
            kept_names = set()
    extra_modules: set[str] = set()
    extra_roots: set[str] = set()
    force_strict = False
    if language == "node":
        eff_orig = original_root
        if eff_orig is None and isinstance(plan.get("root"), str) and plan["root"]:
            cand_orig = Path(plan["root"])
            if cand_orig.is_dir():
                eff_orig = cand_orig
        if eff_orig is not None and Path(eff_orig).is_dir():
            from . import public_entrypoints
            ep_info = public_entrypoints.resolve_public_entrypoints(eff_orig, plan, "node")
            if ep_info.get("strict_boundary"):
                force_strict = True
                extra_modules.update(ep_info.get("allowed_entrypoints") or ())
                extra_roots.update(f.split("/", 1)[0] for f in (ep_info.get("inventory") or ()) if f)
                if not kept_names or ep_info.get("has_exports_field"):
                    kept_names = set(ep_info.get("verified_es_names") or ())
    if not kept_names and not extra_modules and not force_strict:
        return False, set(), set(), set()
    contract_symbols: set[str] = set()
    contract_modules: set[str] = set(extra_modules)
    project_roots: set[str] = set(extra_roots) | {m.split("/", 1)[0] for m in extra_modules if m}
    for qname in kept_names:
        if not isinstance(qname, str) or not qname:
            continue
        san = _sanitize_symbol(qname, language=language)
        if san:
            contract_symbols.update(_canonical_symbol_aliases(san, language))
        contract_symbols.add(qname)
        if ":" in qname:
            path_part = qname.split(":", 1)[0]
            if path_part:
                contract_modules.add(path_part)
                project_roots.add(path_part.split("/", 1)[0])
        elif "." in qname:
            parts = qname.split(".")
            project_roots.add(parts[0])
            # Add parent module and all enclosing package prefixes (e.g. `mypkg.layers` for `mypkg.layers.BatchNorm2d`).
            for k in range(1, len(parts)):
                contract_modules.add(".".join(parts[:k]))
            contract_modules.add(qname)
    return True, contract_symbols, contract_modules, project_roots


def _is_contracted_target(
    sym: str,
    contract_symbols: set[str],
    contract_modules: set[str],
    *,
    category: str,
    language: str = "python",
) -> bool:
    """Return True if ``sym`` is explicitly covered by the active graph contract."""
    if not sym:
        return False
    aliases = _canonical_symbol_aliases(sym, language)
    if category == "missing_public_module":
        if aliases & contract_modules or aliases & contract_symbols:
            return True
        return any(cs.startswith(sym + ".") or cs.startswith(sym + ":") for cs in contract_symbols)
    if aliases & contract_symbols:
        return True
    # Allow methods/attributes on an explicitly contracted class (e.g. `pkg.mod.Class.method`).
    return any(
        sym.startswith(cs + ".") or sym.startswith(cs + "::")
        for cs in contract_symbols
        if "." in cs or ":" in cs
    )


_ENUMERABLE_PY_BASES = frozenset({
    "object", "Exception", "BaseException", "ValueError", "TypeError",
    "RuntimeError", "LookupError", "KeyError", "IndexError", "ArithmeticError",
})
_ENUMERABLE_JS_BASES = frozenset({
    "Error", "TypeError", "RangeError", "SyntaxError", "ReferenceError", "URIError", "EvalError",
})


def _build_shard_schema_target_enum(
    plan: dict | None,
    shard: dict,
    *,
    language: str,
    is_scoped_sharding: bool,
    original_root: Path | None = None,
) -> list[str] | None:
    """Build a canonical ``target_symbol`` enum (<= 180 items) for ``shard``, or None when dynamic/unenumerable."""
    if not isinstance(plan, dict) or language not in ("python", "node"):
        return None
    manifest = plan.get("manifest") if isinstance(plan.get("manifest"), dict) else None
    kept_caps = set((plan.get("selection") or {}).get("kept") or [])
    shard_caps = set(shard.get("assigned_capabilities") or ())
    shard_mods = set(shard.get("assigned_modules") or ())
    is_mod_group = shard.get("cluster_mode") == "module_group"
    eff_caps = (
        ((shard_caps & kept_caps) if kept_caps else shard_caps)
        if (is_scoped_sharding and shard_caps and not is_mod_group)
        else (kept_caps or None)
    )
    eff_orig: Path | None = None
    if original_root is not None and Path(original_root).is_dir():
        eff_orig = Path(original_root)
    elif isinstance(plan.get("root"), str) and plan["root"] and Path(plan["root"]).is_dir():
        eff_orig = Path(plan["root"])

    if language == "python":
        if not (isinstance(manifest, dict) and graph_contract.enabled(manifest)):
            return None
        try:
            py_primary = [
                _sanitize_symbol(s, language="python")
                for s in graph_contract.names(manifest, eff_caps)
            ]
        except Exception:
            return None
        py_primary = [s for s in py_primary if s]
        if not py_primary:
            return None
        if is_scoped_sharding and (is_mod_group or not shard_caps) and shard_mods:
            scoped_py = [s for s in py_primary if _matches_assigned_module(s, shard_mods, "python")]
            if not scoped_py:
                return None
            py_primary = scoped_py

        class_decl_syms: set[str] = set()
        for cap_node in (manifest.get("capabilities") or ()):
            if not isinstance(cap_node, dict):
                continue
            if eff_caps is not None and cap_node.get("id") not in eff_caps:
                continue
            for entry_s in (cap_node.get("interface") or ()):
                if isinstance(entry_s, str):
                    m_cls = graph_contract._CLASS.match(entry_s)
                    if m_cls:
                        sc = _sanitize_symbol(m_cls.group(1), language="python")
                        if sc:
                            class_decl_syms.add(sc)

        ast_cache: dict[Path, ast.Module | None] = {}

        def _parse_py(fp: Path) -> ast.Module | None:
            if fp not in ast_cache:
                try:
                    ast_cache[fp] = ast.parse(fp.read_text(encoding="utf-8", errors="replace"))
                except (OSError, SyntaxError, ValueError):
                    ast_cache[fp] = None
            return ast_cache[fp]

        def _locate_py_item(qname: str, depth: int = 0) -> tuple[str, ast.ClassDef | None]:
            if eff_orig is None or "." not in qname or depth > 4:
                return ("unknown_class", None) if qname in class_decl_syms else ("func_or_val", None)
            mod_part, attr_name = qname.rsplit(".", 1)
            rel_base = mod_part.replace(".", "/")
            for cand_rel, is_pkg in ((f"{rel_base}.py", False), (f"{rel_base}/__init__.py", True)):
                fp = _resolve_nonsymlink_under(eff_orig, cand_rel)
                if fp is None or not fp.is_file():
                    continue
                tree = _parse_py(fp)
                if tree is None:
                    return ("unknown_class", None)
                for stmt in tree.body:
                    if isinstance(stmt, ast.ClassDef) and stmt.name == attr_name:
                        return ("class", stmt)
                    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name == attr_name:
                        return ("func_or_val", None)
                    if isinstance(stmt, ast.ImportFrom):
                        for al in stmt.names:
                            bound = al.asname or al.name
                            if bound == attr_name and al.name != "*":
                                base_m = stmt.module or ""
                                if stmt.level and stmt.level > 0:
                                    pkg_parts = mod_part.split(".") if is_pkg else mod_part.split(".")[:-1]
                                    up = stmt.level - 1
                                    if up > len(pkg_parts):
                                        return ("unknown_class", None)
                                    prefix_pts = pkg_parts[: len(pkg_parts) - up]
                                    target_mod = ".".join([*prefix_pts, base_m]) if base_m else ".".join(prefix_pts)
                                else:
                                    target_mod = base_m
                                if target_mod:
                                    return _locate_py_item(f"{target_mod}.{al.name}", depth + 1)
            return ("unknown_class", None) if qname in class_decl_syms else ("func_or_val", None)

        out_py: list[str] = []
        for sym in py_primary:
            out_py.append(sym)
            kind_tag, cls_node = _locate_py_item(sym)
            if kind_tag == "unknown_class":
                return None
            if kind_tag == "class" and cls_node is not None:
                if cls_node.keywords:
                    return None
                for b_expr in cls_node.bases:
                    if not (isinstance(b_expr, ast.Name) and b_expr.id in _ENUMERABLE_PY_BASES):
                        return None
                for item in cls_node.body:
                    if isinstance(item, ast.Pass) or (
                        isinstance(item, ast.Expr) and isinstance(getattr(item, "value", None), ast.Constant)
                    ):
                        continue
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if item.name in ("__getattr__", "__getattribute__"):
                            return None
                        if not item.name.startswith("_"):
                            ms = _sanitize_symbol(f"{sym}.{item.name}", language="python")
                            if ms:
                                out_py.append(ms)
                        continue
                    if isinstance(item, ast.Assign):
                        pub_tgts = [
                            t.id for t in item.targets if isinstance(t, ast.Name) and not t.id.startswith("_")
                        ]
                        if pub_tgts and not isinstance(item.value, ast.Constant):
                            return None
                    elif isinstance(item, ast.AnnAssign):
                        if (
                            isinstance(item.target, ast.Name)
                            and not item.target.id.startswith("_")
                            and item.value is not None
                            and not isinstance(item.value, ast.Constant)
                        ):
                            return None
                    else:
                        return None
        dedup_py = sorted(set(out_py))
        return dedup_py if 1 <= len(dedup_py) <= 180 else None

    ep_info: dict = {}
    if eff_orig is not None:
        from . import public_entrypoints
        ep_info = public_entrypoints.resolve_public_entrypoints(eff_orig, plan, "node")
    has_gc = isinstance(manifest, dict) and graph_contract.enabled(manifest)
    es_primary: list[str] = []
    used_cap_manifest = False
    if has_gc and not ep_info.get("has_exports_field"):
        try:
            es_primary = [
                _sanitize_symbol(s, language="node")
                for s in graph_contract.es_names(manifest, eff_caps)
            ]
            es_primary = [s for s in es_primary if s]
            if es_primary and is_scoped_sharding and eff_caps is not None and not is_mod_group:
                used_cap_manifest = True
        except Exception:
            es_primary = []
    if not es_primary and ep_info.get("strict_boundary"):
        es_primary = [
            _sanitize_symbol(s, language="node")
            for s in (ep_info.get("verified_es_names") or ())
        ]
        es_primary = [s for s in es_primary if s]
    if not es_primary:
        return None

    pub_to_def: dict[str, tuple[str, str]] = {}
    for (def_f, def_loc), (pub_ep, pub_exp) in (ep_info.get("identity_reexport_map") or {}).items():
        pub_key = _sanitize_symbol(f"{pub_ep}:{pub_exp}", language="node")
        if pub_key:
            pub_to_def[pub_key] = (def_f, def_loc)
    via_local_import_syms = {
        s_norm
        for raw_v in (ep_info.get("via_local_import_exports") or ())
        if (s_norm := _sanitize_symbol(raw_v, language="node"))
    }

    if is_scoped_sharding and not used_cap_manifest:
        scope_files = set(shard_mods)
        if not scope_files and eff_caps and isinstance(manifest, dict):
            for cap_node in (manifest.get("capabilities") or ()):
                if isinstance(cap_node, dict) and cap_node.get("id") in eff_caps:
                    for cf in (cap_node.get("files") or ()):
                        if isinstance(cf, str) and cf:
                            scope_files.add(cf)
        if scope_files:
            scoped_es = [
                s for s in es_primary
                if _matches_assigned_module(s, scope_files, "node")
                or (s in pub_to_def and _matches_assigned_module(pub_to_def[s][0], scope_files, "node"))
            ]
            if not scoped_es:
                return None
            es_primary = scoped_es

    from . import differential_adapters as _da
    js_masked_cache: dict[Path, str | None] = {}

    def _read_masked_js(fp: Path) -> str | None:
        if fp not in js_masked_cache:
            try:
                raw_js = fp.read_text(encoding="utf-8", errors="replace")
                js_masked_cache[fp] = _da._strip_c_style_comments(
                    raw_js, allow_backtick_strings=True, lang="node", mask_literals=True, preserve_offsets=True
                )
            except OSError:
                js_masked_cache[fp] = None
        return js_masked_cache[fp]

    js_non_meth = frozenset({
        "constructor", "if", "for", "while", "switch", "catch", "function", "return", "typeof", "delete", "await"
    })
    meth_re = re.compile(
        r"(?:(?:public|private|protected|static|readonly|override|async|get|set)\s+)*([A-Za-z_$#][A-Za-z0-9_$]*)\s*"
    )

    out_es: list[str] = []
    for sym in es_primary:
        out_es.append(sym)
        if ":" not in sym:
            return None
        ep_part, exp_name = sym.split(":", 1)
        def_f, local_nm = pub_to_def.get(sym, (ep_part, exp_name))
        if eff_orig is None:
            return None
        fp_js = _resolve_nonsymlink_under(eff_orig, def_f)
        masked_js = _read_masked_js(fp_js) if (fp_js is not None and fp_js.is_file()) else None
        if masked_js is None:
            return None
        mc = re.search(rf"\bclass\s+{re.escape(local_nm)}\b", masked_js)
        if mc is not None and sym in via_local_import_syms:
            return None
        if mc is None:
            # Subtraction safeguard: only accept non-class symbols when locally declared as a plain function
            # (never lock enum on unresolved import+export re-exports, class factories, or object namespaces).
            is_plain_fn = bool(
                re.search(rf"\b(?:async\s+)?function\s*\*?\s+{re.escape(local_nm)}\s*(?:<|\()", masked_js)
            )
            if not is_plain_fn:
                return None
            continue
        if re.search(rf"\b{re.escape(local_nm)}\s*\.\s*prototype\b|\bnew\s+Proxy\s*\(", masked_js):
            return None
        n_js = len(masked_js)
        idx_c = mc.end()
        c_open = -1
        while idx_c < n_js and masked_js[idx_c] != ";":
            if masked_js[idx_c] == "<":
                eg = _da._find_matching_delim(masked_js, idx_c, "<", ">")
                idx_c = (eg + 1) if eg != -1 else (idx_c + 1)
                continue
            if masked_js[idx_c] == "{":
                c_open = idx_c
                break
            idx_c += 1
        if c_open == -1:
            return None
        hdr_js = masked_js[mc.end():c_open].strip()
        if hdr_js:
            m_ext = re.search(r"\bextends\s+([A-Za-z_$][A-Za-z0-9_$.]*)", hdr_js)
            if m_ext and m_ext.group(1) not in _ENUMERABLE_JS_BASES:
                return None
            if "extends" in hdr_js and not m_ext:
                return None
        c_close = _da._find_matching_delim(masked_js, c_open, "{", "}")
        if c_close == -1:
            return None
        i_m = c_open + 1
        while i_m < c_close:
            ch_m = masked_js[i_m]
            if ch_m.isspace() or ch_m == ";":
                i_m += 1
                continue
            if ch_m == "#":
                # Private field or private method: skip past its initializer `;` or `{ ... }` body.
                mm_priv = meth_re.match(masked_js, i_m)
                p_priv = _da._skip_ws(masked_js, _da._skip_angle_generics(masked_js, mm_priv.end())) if mm_priv else -1
                if mm_priv and p_priv < c_close and masked_js[p_priv] == "(":
                    cp_p = _da._find_matching_delim(masked_js, p_priv, "(", ")")
                    bo_p = _da._find_js_body_brace(masked_js, cp_p + 1) if cp_p != -1 else -1
                    bc_p = _da._find_matching_delim(masked_js, bo_p, "{", "}") if (bo_p != -1 and bo_p < c_close) else -1
                    if bc_p != -1:
                        i_m = bc_p + 1
                        continue
                semi_p = masked_js.find(";", i_m, c_close)
                if semi_p == -1:
                    return None
                i_m = semi_p + 1
                continue
            mm = meth_re.match(masked_js, i_m)
            if not mm:
                return None
            raw_mn = mm.group(1)
            p_pos = _da._skip_ws(masked_js, _da._skip_angle_generics(masked_js, mm.end()))
            if p_pos >= c_close or masked_js[p_pos] != "(":
                # Public callable/arrow field, TS property declaration, or static block -> fall back to string schema
                return None
            cp = _da._find_matching_delim(masked_js, p_pos, "(", ")")
            if cp == -1:
                return None
            bo = _da._find_js_body_brace(masked_js, cp + 1)
            if bo == -1 or bo >= c_close:
                return None
            bc = _da._find_matching_delim(masked_js, bo, "{", "}")
            if bc == -1:
                return None
            if not raw_mn.startswith("#") and raw_mn not in js_non_meth:
                ms = _sanitize_symbol(f"{ep_part}:{exp_name}.{raw_mn}", language="node")
                if ms:
                    out_es.append(ms)
            i_m = bc + 1

    dedup_es = sorted(set(out_es))
    return dedup_es if 1 <= len(dedup_es) <= 180 else None


def _candidate_existing_public_targets(candidate_root: Path, plan: dict, language: str) -> set[str]:
    """Collect modules and public symbols actually present on ``candidate_root``."""
    cand_root = Path(candidate_root)
    existing: set[str] = set()
    if language == "python":
        py_rels: set[str] = set(_all_retained_py_files(plan))
        if cand_root.is_dir():
            skip = {".git", "__pycache__", ".pytest_cache", "tests", "test", "node_modules", "build", "dist"}
            for p in cand_root.rglob("*.py"):
                if p.is_file() and not (set(p.parts) & skip):
                    py_rels.add(p.relative_to(cand_root).as_posix())
        for rel in sorted(py_rels):
            cp = cand_root / rel
            if not cp.is_file():
                continue
            mod = _relpath_to_module(rel)
            if not mod:
                continue
            existing.add(mod)
            surf = _parse_module_surface(cp, module_name=mod, is_package_init=rel.endswith("/__init__.py"))
            if surf is None:
                continue
            names = set(surf.get("symbols") or ()) | set(surf.get("reexports") or ())
            if surf.get("explicit_all") is not None:
                names.update(surf["explicit_all"])
            for nm in names:
                if isinstance(nm, str) and nm and not nm.startswith("_"):
                    existing.add(f"{mod}.{nm}")
    elif language == "node":
        from . import differential_adapters
        if cand_root.is_dir():
            cand_js_memo: dict[Path, dict[str, dict]] = {}
            for p in cand_root.rglob("*"):
                if not p.is_file():
                    continue
                rel = p.relative_to(cand_root).as_posix()
                if not differential_adapters._is_public_js_file(rel):
                    continue
                existing.add(rel)
                for nm in differential_adapters._parse_js_surface(p, root=cand_root, _memo=cand_js_memo):
                    existing.add(f"{rel}:{nm}")
    return existing


_IMPORT_ONLY_ERROR_TYPES = frozenset({
    "ImportError",
    "ModuleNotFoundError",
    "ERR_MODULE_NOT_FOUND",
})


def _is_disguised_uncontracted_import_failure(
    prop: dict,
    verdict: dict,
    *,
    contract_symbols: set[str],
    contract_modules: set[str],
    candidate_targets: set[str],
    project_roots: set[str],
    language: str,
    import_extractor=None,
) -> bool:
    """Detect Stage B proposals disguised as behavior_divergence that only fail via uncontracted ImportError."""
    etypes = {e for e in (verdict.get("candidate_error_types") or ()) if isinstance(e, str) and e}
    if not etypes or not (etypes <= _IMPORT_ONLY_ERROR_TYPES):
        return False
    extractor = import_extractor or (_extract_imported_targets if language == "python" else None)
    imported = extractor(prop.get("test_code") or "") if extractor is not None else set()
    sym = _sanitize_symbol(prop.get("target_symbol", ""), language=language)
    candidates_to_check: list[str] = []
    for imp in sorted(imported):
        root_pkg = imp.split(".", 1)[0] if language == "python" else imp.split("/", 1)[0]
        if project_roots and root_pkg not in project_roots:
            continue
        candidates_to_check.append(imp)
    if not candidates_to_check and sym:
        root_sym = sym.split(".", 1)[0] if language == "python" else sym.split("/", 1)[0]
        if not project_roots or root_sym in project_roots:
            candidates_to_check.append(sym)
    for target in candidates_to_check:
        if target in candidate_targets:
            continue
        if "." in target and target.rsplit(".", 1)[0] in candidate_targets and target == sym:
            continue
        if _is_contracted_target(target, contract_symbols, contract_modules, category="missing_public_symbol", language=language):
            continue
        if target in contract_modules:
            continue
        return True
    return False


def _removed_only_contract_symbols(plan: dict) -> set[str]:
    """Qualified or bare symbol names belonging exclusively to removed capabilities under graph_contract."""
    manifest = plan.get("manifest") if isinstance(plan, dict) else None
    if not isinstance(manifest, dict) or not graph_contract.enabled(manifest):
        return set()
    kept_caps = set((plan.get("selection") or {}).get("kept") or [])
    removed_caps = set((plan.get("selection") or {}).get("removed") or [])
    if not removed_caps:
        return set()
    try:
        kept_names = set(graph_contract.names(manifest, kept_caps))
        removed_names = set(graph_contract.names(manifest, removed_caps))
        return removed_names - kept_names
    except Exception:
        return set()


def _decorator_kind(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Return ``'staticmethod'``, ``'classmethod'``, or ``'method'`` based on decorators."""
    for dec in fn.decorator_list:
        chain = _attr_chain(dec.func if isinstance(dec, ast.Call) else dec)
        if chain and chain[-1] == "staticmethod":
            return "staticmethod"
        if chain and chain[-1] == "classmethod":
            return "classmethod"
    return "method"


def _extract_signature(fn: ast.FunctionDef | ast.AsyncFunctionDef, *, strip_first: bool = False) -> dict:
    args = fn.args
    posonly = [a.arg for a in args.posonlyargs]
    regular = [a.arg for a in args.args]
    if strip_first:
        if posonly:
            posonly = posonly[1:]
        elif regular:
            regular = regular[1:]
    all_pos = posonly + regular
    n_defaults = len(args.defaults)
    required_pos = all_pos[: max(0, len(all_pos) - n_defaults)]
    optional_pos = all_pos[max(0, len(all_pos) - n_defaults):]
    kwonly_required = []
    kwonly_optional = []
    for kw, default in zip(args.kwonlyargs, args.kw_defaults):
        if default is None:
            kwonly_required.append(kw.arg)
        else:
            kwonly_optional.append(kw.arg)
    return {
        "posonly": posonly,
        "regular": regular,
        "required_pos": required_pos,
        "optional_pos": optional_pos,
        "kwonly_required": kwonly_required,
        "kwonly_optional": kwonly_optional,
        "has_vararg": args.vararg is not None,
        "has_varkw": args.kwarg is not None,
    }


def _count_branches(node: ast.AST) -> int:
    count = 0
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.ExceptHandler, ast.Raise, ast.IfExp)):
            count += 1
        elif isinstance(child, ast.BoolOp):
            count += max(1, len(child.values) - 1)
    return count


def _literal_value(node: ast.AST) -> tuple[bool, object]:
    if isinstance(node, ast.Constant):
        return True, node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        if isinstance(node.operand.value, (int, float)) and not isinstance(node.operand.value, bool):
            return True, -node.operand.value
    return False, None


def _extract_guard_literals(node: ast.AST) -> set[object]:
    """Extract non-trivial literal values used in equality/membership comparisons."""
    found: set[object] = set()
    for child in ast.walk(node):
        if not isinstance(child, ast.Compare):
            continue
        for op, comp in zip(child.ops, child.comparators):
            if isinstance(op, (ast.Eq, ast.NotEq)):
                for side in (child.left, comp):
                    ok, val = _literal_value(side)
                    if ok and val not in TRIVIAL_LITERALS:
                        if isinstance(val, (int, float, str, bytes)):
                            found.add(val)
            elif isinstance(op, (ast.In, ast.NotIn)) and isinstance(comp, (ast.Set, ast.Tuple, ast.List)):
                for elt in comp.elts:
                    ok, val = _literal_value(elt)
                    if ok and val not in TRIVIAL_LITERALS:
                        if isinstance(val, (int, float, str, bytes)):
                            found.add(val)
    return found


def _resolve_relative_import(current_module: str, is_package_init: bool, level: int, mod: str | None) -> str:
    """Resolve a Python relative import (``level > 0``) to its dotted module name."""
    if level <= 0:
        return mod or ""
    parts = current_module.split(".") if current_module else []
    pkg_parts = parts if is_package_init else parts[:-1]
    drop = level - 1
    if drop > len(pkg_parts):
        base = []
    else:
        base = pkg_parts[: len(pkg_parts) - drop]
    if mod:
        base.extend(mod.split("."))
    return ".".join(p for p in base if p)


def _python_callable_body_span(node: ast.AST) -> list[int] | None:
    """Return ``[body_start, end_lineno]`` strictly inside the executable body of ``node``.

    Skips the ``def`` header, multi-line signature/defaults, and any leading docstring so
    module-import execution of ``def`` is NEVER misclassified as calling the function body.
    Returns ``None`` for single-line definitions (``def f(): return 1``) or docstring-only stubs.
    """
    body = getattr(node, "body", None) or []
    if not body:
        return None
    def_line = int(getattr(node, "lineno", 0) or 0)
    end_line = int(getattr(node, "end_lineno", 0) or def_line)
    has_leading_doc = (
        isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    )
    if has_leading_doc:
        if len(body) <= 1:
            return None
        start_idx = 1
    else:
        start_idx = 0
    body_start = int(getattr(body[start_idx], "lineno", 0) or 0)
    if body_start <= def_line or end_line < body_start:
        return None
    return [body_start, end_line]


_MUTATING_PARAM_METHODS = frozenset({
    "append", "extend", "insert", "pop", "remove", "clear", "update", "setdefault",
    "sort", "reverse", "zero_", "fill_", "add_", "sub_", "mul_", "div_",
    "clamp_", "copy_", "requires_grad_", "scatter_", "index_put_",
})
_COPY_GUARD_NAMES = frozenset({"copy", "deepcopy", "clone", "detach"})
_TENSOR_META_TOKENS = frozenset({
    "dtype", "device", "requires_grad", "contiguous", "no_grad", "enable_grad",
    "type_as", "is_floating_point",
})
_PROTOCOL_ATTR_TOKENS = frozenset({
    "__module__", "__qualname__", "__name__", "__dataclass_fields__",
    "state_dict", "load_state_dict", "register_buffer", "named_parameters",
    "named_buffers", "flush", "fileno", "close",
})


def _strip_docstring_stmts(stmts: list[ast.stmt]) -> list[ast.stmt]:
    if (
        stmts
        and isinstance(stmts[0], ast.Expr)
        and isinstance(stmts[0].value, ast.Constant)
        and isinstance(stmts[0].value.value, str)
    ):
        return stmts[1:]
    return stmts


def _structural_ast_digest(stmts: list[ast.stmt]) -> str:
    """Compute a docstring/location-insensitive structural AST SHA-256 digest."""
    mod = ast.Module(body=list(_strip_docstring_stmts(stmts)), type_ignores=[])
    dumped = ast.dump(mod, annotate_fields=True, include_attributes=False)
    return hashlib.sha256(dumped.encode("utf-8", errors="replace")).hexdigest()[:16]


def _root_param_name(expr: ast.AST | None, param_names: set[str]) -> str | None:
    cur = expr
    while isinstance(cur, (ast.Attribute, ast.Subscript)):
        cur = cur.value
    if isinstance(cur, ast.Name) and cur.id in param_names:
        return cur.id
    return None


_BUILTIN_EXC_CLASSES: dict[str, type[BaseException]] = {
    name: obj
    for name, obj in vars(builtins).items()
    if isinstance(obj, type) and issubclass(obj, BaseException)
}
_ALL_BUILTIN_EXCS: frozenset[type[BaseException]] = frozenset(_BUILTIN_EXC_CLASSES.values())


def _collect_scope_shadowing(scope_node: ast.AST) -> tuple[set[str], set[str], dict[str, str]]:
    """Collect ``(all_bound_names, confirmed_builtins_mod_aliases, confirmed_builtin_exc_aliases)`` in ``scope_node``.

    Follows Python lexical scoping without importing target code:
    - Never assumes ``builtins`` is bound unless explicitly imported via ``import builtins [as alias]``.
    - Never descends into ``ClassDef`` bodies because Python class attributes are not in lexical scope of methods.
    - Invalidates any alias that is also assigned/rebound in the same scope.
    """
    non_builtin_bound: set[str] = set()
    raw_b_mod_imports: set[str] = set()
    raw_b_exc_imports: dict[str, str] = {}

    def _add_target(tgt: ast.AST) -> None:
        if isinstance(tgt, ast.Name):
            non_builtin_bound.add(tgt.id)
        elif isinstance(tgt, (ast.Tuple, ast.List)):
            for elt in tgt.elts:
                _add_target(elt)
        elif isinstance(tgt, ast.Starred):
            _add_target(tgt.value)

    def _scan_expr_named_exprs(node: ast.AST) -> None:
        for sub in ast.iter_child_nodes(node):
            if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if hasattr(ast, "NamedExpr") and isinstance(sub, ast.NamedExpr):
                _add_target(sub.target)
            _scan_expr_named_exprs(sub)

    stmts = list(getattr(scope_node, "body", None) or ())
    if isinstance(scope_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        fargs = scope_node.args
        for a in [*fargs.posonlyargs, *fargs.args, *fargs.kwonlyargs]:
            non_builtin_bound.add(a.arg)
        if fargs.vararg is not None:
            non_builtin_bound.add(fargs.vararg.arg)
        if fargs.kwarg is not None:
            non_builtin_bound.add(fargs.kwarg.arg)

    def _walk_stmts(slist: list[ast.stmt], *, descend_fn_defs: bool) -> None:
        for st in slist:
            if isinstance(st, ast.ClassDef):
                non_builtin_bound.add(st.name)
            elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                non_builtin_bound.add(st.name)
                if descend_fn_defs:
                    for a in [*st.args.posonlyargs, *st.args.args, *st.args.kwonlyargs]:
                        non_builtin_bound.add(a.arg)
                    if st.args.vararg is not None:
                        non_builtin_bound.add(st.args.vararg.arg)
                    if st.args.kwarg is not None:
                        non_builtin_bound.add(st.args.kwarg.arg)
                    _walk_stmts(list(st.body or ()), descend_fn_defs=True)
            elif isinstance(st, ast.Assign):
                for t in st.targets:
                    _add_target(t)
                _scan_expr_named_exprs(st.value)
            elif isinstance(st, ast.AnnAssign):
                _add_target(st.target)
                if st.value is not None:
                    _scan_expr_named_exprs(st.value)
            elif isinstance(st, ast.AugAssign):
                _add_target(st.target)
                _scan_expr_named_exprs(st.value)
            elif isinstance(st, ast.Delete):
                for t in st.targets:
                    _add_target(t)
            elif isinstance(st, (ast.Global, ast.Nonlocal)):
                for nm in st.names:
                    non_builtin_bound.add(nm)
            elif isinstance(st, (ast.For, ast.AsyncFor)):
                _add_target(st.target)
                _scan_expr_named_exprs(st.iter)
                _walk_stmts(list(st.body or ()), descend_fn_defs=descend_fn_defs)
                _walk_stmts(list(st.orelse or ()), descend_fn_defs=descend_fn_defs)
            elif isinstance(st, (ast.With, ast.AsyncWith)):
                for item in st.items:
                    _scan_expr_named_exprs(item.context_expr)
                    if item.optional_vars is not None:
                        _add_target(item.optional_vars)
                _walk_stmts(list(st.body or ()), descend_fn_defs=descend_fn_defs)
            elif isinstance(st, ast.Import):
                for alias in st.names:
                    as_nm = alias.asname or alias.name.split(".", 1)[0]
                    if alias.name == "builtins":
                        raw_b_mod_imports.add(as_nm)
                    else:
                        non_builtin_bound.add(as_nm)
            elif isinstance(st, ast.ImportFrom):
                is_builtins_from = (st.level or 0) == 0 and st.module == "builtins"
                for alias in st.names:
                    if alias.name == "*":
                        continue
                    as_nm = alias.asname or alias.name
                    if is_builtins_from and alias.name in _BUILTIN_EXC_CLASSES:
                        prev = raw_b_exc_imports.get(as_nm)
                        if prev is not None and prev != alias.name:
                            non_builtin_bound.add(as_nm)
                        else:
                            raw_b_exc_imports[as_nm] = alias.name
                    else:
                        non_builtin_bound.add(as_nm)
            elif isinstance(st, (ast.If, ast.While)):
                _scan_expr_named_exprs(st.test)
                _walk_stmts(list(st.body or ()), descend_fn_defs=descend_fn_defs)
                _walk_stmts(list(st.orelse or ()), descend_fn_defs=descend_fn_defs)
            elif isinstance(st, ast.Try) or (hasattr(ast, "TryStar") and isinstance(st, getattr(ast, "TryStar"))):
                _walk_stmts(list(st.body or ()), descend_fn_defs=descend_fn_defs)
                _walk_stmts(list(st.orelse or ()), descend_fn_defs=descend_fn_defs)
                _walk_stmts(list(getattr(st, "finalbody", None) or ()), descend_fn_defs=descend_fn_defs)
                for h in getattr(st, "handlers", None) or ():
                    if isinstance(getattr(h, "name", None), str):
                        non_builtin_bound.add(h.name)
                    _walk_stmts(list(h.body or ()), descend_fn_defs=descend_fn_defs)
            else:
                _scan_expr_named_exprs(st)

    _walk_stmts(stmts, descend_fn_defs=isinstance(scope_node, (ast.FunctionDef, ast.AsyncFunctionDef)))
    confirmed_b_mod = raw_b_mod_imports - non_builtin_bound - set(raw_b_exc_imports.keys())
    confirmed_b_exc = {
        k: v
        for k, v in raw_b_exc_imports.items()
        if k not in non_builtin_bound and k not in raw_b_mod_imports
    }
    all_bound = non_builtin_bound | raw_b_mod_imports | set(raw_b_exc_imports.keys())
    return all_bound, confirmed_b_mod, confirmed_b_exc


def _extract_handler_exc_tokens(
    htype: ast.AST | None,
    *,
    shadowed_names: set[str],
    builtins_aliases: set[str],
    builtin_exc_aliases: dict[str, str] | None = None,
) -> set[str]:
    """Classify caught exception AST nodes into ``builtin:<Name>`` or ``unknown:<Expr>`` without importing code."""
    if htype is None:
        return {"builtin:BaseException"}
    if isinstance(htype, ast.Tuple):
        acc: set[str] = set()
        for elt in htype.elts:
            acc.update(
                _extract_handler_exc_tokens(
                    elt,
                    shadowed_names=shadowed_names,
                    builtins_aliases=builtins_aliases,
                    builtin_exc_aliases=builtin_exc_aliases,
                )
            )
        return acc
    if isinstance(htype, ast.Name):
        nm = htype.id
        if builtin_exc_aliases and nm in builtin_exc_aliases:
            return {f"builtin:{builtin_exc_aliases[nm]}"}
        if nm in _BUILTIN_EXC_CLASSES and nm not in shadowed_names:
            return {f"builtin:{nm}"}
        return {f"unknown:{nm}"}
    if isinstance(htype, ast.Attribute):
        if (
            isinstance(htype.value, ast.Name)
            and htype.value.id in builtins_aliases
            and htype.attr in _BUILTIN_EXC_CLASSES
        ):
            return {f"builtin:{htype.attr}"}
        raw = ast.dump(htype, annotate_fields=False, include_attributes=False)
        return {f"unknown:{raw}"}
    raw_other = ast.dump(htype, annotate_fields=False, include_attributes=False)
    return {f"unknown:{raw_other}"}


def _partition_caught_exc_tokens(tokens: set[str]) -> tuple[set[type[BaseException]], set[str]]:
    b_clses: set[type[BaseException]] = set()
    unknowns: set[str] = set()
    for tok in tokens:
        if isinstance(tok, str) and tok.startswith("builtin:"):
            cls = _BUILTIN_EXC_CLASSES.get(tok.split(":", 1)[1])
            if cls is not None:
                b_clses.add(cls)
        elif isinstance(tok, str) and tok.startswith("unknown:"):
            unknowns.add(tok)
        elif isinstance(tok, str) and tok in _BUILTIN_EXC_CLASSES:
            b_clses.add(_BUILTIN_EXC_CLASSES[tok])
        elif isinstance(tok, str) and tok:
            unknowns.add(f"unknown:{tok}")
    return b_clses, unknowns


def _classify_except_coverage_drift(orig_tokens: set[str], cand_tokens: set[str]) -> str | None:
    """Compare statically verified builtin exception coverage cones without importing target repositories.

    - Narrowing (``Exception -> ValueError``, ``LookupError -> KeyError``) and redundant parent-child tuples
      (``LookupError -> (LookupError, KeyError)``) return ``None``.
    - Pure widening (``ValueError -> Exception``, ``AttributeError -> (AttributeError, IndexError)``,
      or adding a new ``try/except`` catching unshadowed builtins) returns ``"except_catch_widened"``.
    - Both-added-and-dropped replacement (``ValueError -> TypeError``) returns ``"except_catch_replaced"``.
    - Unrecognized custom or shadowed builtin names remain ``unknown`` and never trigger false widening.
    """
    if not orig_tokens and not cand_tokens:
        return None
    orig_b, orig_unk = _partition_caught_exc_tokens(orig_tokens)
    cand_b, cand_unk = _partition_caught_exc_tokens(cand_tokens)
    # When Original catches an unknown/shadowed symbol, it could alias a broad base class (`Exception`/`LookupError`),
    # so we cannot statically prove Candidate widened coverage beyond Original without importing target code.
    if orig_unk:
        return None
    orig_cone = {e for e in _ALL_BUILTIN_EXCS if any(issubclass(e, p) for p in orig_b)}
    cand_cone = {e for e in _ALL_BUILTIN_EXCS if any(issubclass(e, p) for p in cand_b)}
    added_b = cand_cone - orig_cone
    dropped_b = orig_cone - cand_cone
    if not added_b:
        return None
    if dropped_b:
        # If Candidate also catches an unknown alias (`ValueError -> (TypeError, Alias)`),
        # `Alias` could equal `ValueError` (making it widening rather than pure replacement).
        if cand_unk:
            return None
        return "except_catch_replaced"
    return "except_catch_widened"


_TRIVIAL_KWARG_CALLEES = frozenset({
    "dict", "list", "tuple", "set", "frozenset", "str", "int", "float", "bool",
    "super", "print", "len", "range", "enumerate", "zip", "sorted", "min", "max",
})


def _extract_callable_semantic_profile(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    strip_first: bool = False,
    module_shadowed_names: set[str] | None = None,
    module_builtins_aliases: set[str] | None = None,
    module_builtin_exc_aliases: dict[str, str] | None = None,
) -> dict:
    """Extract fine-grained AST semantic features to catch branch-preserving & mutation bugs."""
    local_bound, local_b_aliases, local_b_exc = _collect_scope_shadowing(fn)
    eff_shadowed = set(module_shadowed_names or ()) | local_bound
    eff_b_aliases = (set(module_builtins_aliases or ()) - local_bound) | local_b_aliases
    eff_b_exc = {k: v for k, v in (module_builtin_exc_aliases or {}).items() if k not in local_bound}
    eff_b_exc.update(local_b_exc)
    args = fn.args
    pos_names = [a.arg for a in args.posonlyargs] + [a.arg for a in args.args]
    if strip_first and pos_names:
        pos_names = pos_names[1:]
    param_names: set[str] = set(pos_names) | {a.arg for a in args.kwonlyargs}
    if args.vararg is not None:
        param_names.add(args.vararg.arg)
    if args.kwarg is not None:
        param_names.add(args.kwarg.arg)

    body_stmts = _strip_docstring_stmts(list(fn.body or ()))
    cmp_ops: dict[str, int] = {}
    bin_ops: dict[str, int] = {}
    bool_ops: dict[str, int] = {}
    copy_guards = 0
    param_mutations: set[str] = set()
    tensor_meta: set[str] = set()
    protocol_attrs: set[str] = set()
    call_names: set[str] = set()
    private_callees: set[str] = set()
    forwarded_private_callees: set[str] = set()
    named_call_kwargs: set[tuple[str, str]] = set()
    positional_or_star_callees: set[str] = set()
    caught_exceptions: set[str] = set()
    hasattr_checks = 0
    const_index_subscripts = 0
    defaulted_next_calls = 0
    try_count = 0
    finally_count = 0
    with_count = 0
    raise_count = 0
    slice_ops = 0

    body_mod = ast.Module(body=body_stmts, type_ignores=[])
    for child in ast.walk(body_mod):
        if isinstance(child, ast.Compare):
            for op in child.ops:
                k = type(op).__name__
                cmp_ops[k] = cmp_ops.get(k, 0) + 1
        elif isinstance(child, ast.BinOp):
            k = type(child.op).__name__
            bin_ops[k] = bin_ops.get(k, 0) + 1
        elif isinstance(child, ast.BoolOp):
            k = type(child.op).__name__
            bool_ops[k] = bool_ops.get(k, 0) + 1
        elif isinstance(child, ast.Try) or (hasattr(ast, "TryStar") and isinstance(child, getattr(ast, "TryStar"))):
            try_count += 1
            if getattr(child, "finalbody", None):
                finally_count += 1
            for h in getattr(child, "handlers", None) or ():
                caught_exceptions.update(
                    _extract_handler_exc_tokens(
                        getattr(h, "type", None),
                        shadowed_names=eff_shadowed,
                        builtins_aliases=eff_b_aliases,
                        builtin_exc_aliases=eff_b_exc,
                    )
                )
        elif isinstance(child, (ast.With, ast.AsyncWith)):
            with_count += 1
        elif isinstance(child, ast.Raise):
            raise_count += 1
        elif isinstance(child, ast.Slice):
            slice_ops += 1
        elif isinstance(child, ast.Subscript):
            sl = child.slice
            if (isinstance(sl, ast.Constant) and type(sl.value) is int and sl.value in (0, -1)) or (
                isinstance(sl, ast.UnaryOp)
                and isinstance(sl.op, ast.USub)
                and isinstance(sl.operand, ast.Constant)
                and type(sl.operand.value) is int
                and sl.operand.value == 1
            ):
                const_index_subscripts += 1
        elif isinstance(child, ast.Attribute):
            attr = child.attr
            if attr in _TENSOR_META_TOKENS:
                tensor_meta.add(attr)
            if attr in _PROTOCOL_ATTR_TOKENS:
                protocol_attrs.add(attr)
        elif isinstance(child, (ast.Assign, ast.AnnAssign, ast.Delete)):
            targets = (
                list(child.targets)
                if isinstance(child, ast.Assign)
                else ([child.target] if isinstance(child, ast.AnnAssign) else list(child.targets))
            )
            for tgt in targets:
                if isinstance(tgt, ast.Subscript) and _root_param_name(tgt.value, param_names):
                    param_mutations.add("subscript_write")
                elif isinstance(tgt, ast.Attribute) and _root_param_name(tgt.value, param_names):
                    param_mutations.add("attr_write")
        elif isinstance(child, ast.AugAssign):
            if isinstance(child.target, (ast.Name, ast.Subscript, ast.Attribute)) and _root_param_name(child.target, param_names):
                param_mutations.add("aug_assign")
        elif isinstance(child, ast.Call):
            callee_tail = (
                child.func.id
                if isinstance(child.func, ast.Name)
                else (child.func.attr if isinstance(child.func, ast.Attribute) else "")
            )
            if callee_tail and callee_tail not in _TRIVIAL_KWARG_CALLEES:
                for kw in child.keywords or ():
                    if kw.arg is not None and (
                        _root_param_name(kw.value, param_names) is not None
                        or any(isinstance(n, ast.Name) and n.id in param_names for n in ast.walk(kw.value))
                    ):
                        named_call_kwargs.add((callee_tail, kw.arg))
                if bool(child.args) or any(kw.arg is None for kw in (child.keywords or ())):
                    positional_or_star_callees.add(callee_tail)
            for kw in child.keywords or ():
                if kw.arg in _TENSOR_META_TOKENS:
                    tensor_meta.add(kw.arg)
            if isinstance(child.func, ast.Name):
                cname = child.func.id
                call_names.add(cname)
                if cname == "hasattr" or (cname == "getattr" and len(child.args) >= 3):
                    hasattr_checks += 1
                if cname == "next" and (len(child.args) >= 2 or any(kw.arg is not None for kw in (child.keywords or ()))):
                    defaulted_next_calls += 1
                if cname in _COPY_GUARD_NAMES:
                    copy_guards += 1
                if cname.startswith("_") and cname not in ALLOWED_DUNDERS:
                    private_callees.add(cname)
                    if any(isinstance(a, ast.Name) and a.id in param_names for a in child.args):
                        forwarded_private_callees.add(cname)
                if cname in ("getattr", "hasattr", "setattr") and len(child.args) >= 2:
                    ok, val = _literal_value(child.args[1])
                    if ok and isinstance(val, str) and val in _PROTOCOL_ATTR_TOKENS:
                        protocol_attrs.add(val)
            elif isinstance(child.func, ast.Attribute):
                mname = child.func.attr
                call_names.add(mname)
                if mname in _COPY_GUARD_NAMES:
                    copy_guards += 1
                if mname in _TENSOR_META_TOKENS:
                    tensor_meta.add(mname)
                if mname in _PROTOCOL_ATTR_TOKENS:
                    protocol_attrs.add(mname)
                if mname in _MUTATING_PARAM_METHODS and _root_param_name(child.func.value, param_names):
                    param_mutations.add(f"method:{mname}")
                if (
                    mname.startswith("_")
                    and mname not in ALLOWED_DUNDERS
                    and isinstance(child.func.value, ast.Name)
                    and child.func.value.id in ("self", "cls")
                ):
                    private_callees.add(f"self.{mname}")
                    if any(isinstance(a, ast.Name) and a.id in param_names for a in child.args):
                        forwarded_private_callees.add(f"self.{mname}")

    return {
        "cmp_ops": cmp_ops,
        "bin_ops": bin_ops,
        "bool_ops": bool_ops,
        "copy_guards": copy_guards,
        "param_mutations": param_mutations,
        "tensor_meta": tensor_meta,
        "protocol_attrs": protocol_attrs,
        "call_names": call_names,
        "private_callees": private_callees,
        "forwarded_private_callees": forwarded_private_callees,
        "named_call_kwargs": named_call_kwargs,
        "positional_or_star_callees": positional_or_star_callees,
        "caught_exceptions": caught_exceptions,
        "hasattr_checks": hasattr_checks,
        "const_index_subscripts": const_index_subscripts,
        "defaulted_next_calls": defaulted_next_calls,
        "try_count": try_count,
        "finally_count": finally_count,
        "with_count": with_count,
        "raise_count": raise_count,
        "slice_ops": slice_ops,
        "struct_hash": _structural_ast_digest(body_stmts),
    }


def _rollup_private_semantic_profile(
    base_prof: dict,
    priv_lookup: dict[str, dict],
) -> dict:
    """Roll up up to 2 hops of intra-module/intra-class private helper profiles into ``base_prof``."""
    if not base_prof.get("private_callees") or not priv_lookup:
        return base_prof
    merged = {
        "cmp_ops": dict(base_prof["cmp_ops"]),
        "bin_ops": dict(base_prof["bin_ops"]),
        "bool_ops": dict(base_prof["bool_ops"]),
        "copy_guards": int(base_prof["copy_guards"]),
        "param_mutations": set(base_prof["param_mutations"]),
        "tensor_meta": set(base_prof["tensor_meta"]),
        "protocol_attrs": set(base_prof["protocol_attrs"]),
        "call_names": set(base_prof["call_names"]),
        "private_callees": set(base_prof["private_callees"]),
        "forwarded_private_callees": set(base_prof["forwarded_private_callees"]),
        "named_call_kwargs": set(base_prof.get("named_call_kwargs") or ()),
        "positional_or_star_callees": set(base_prof.get("positional_or_star_callees") or ()),
        "caught_exceptions": set(base_prof.get("caught_exceptions") or ()),
        "hasattr_checks": int(base_prof.get("hasattr_checks", 0)),
        "const_index_subscripts": int(base_prof.get("const_index_subscripts", 0)),
        "defaulted_next_calls": int(base_prof.get("defaulted_next_calls", 0)),
        "try_count": int(base_prof["try_count"]),
        "finally_count": int(base_prof["finally_count"]),
        "with_count": int(base_prof["with_count"]),
        "raise_count": int(base_prof["raise_count"]),
        "slice_ops": int(base_prof["slice_ops"]),
        "struct_hash": base_prof["struct_hash"],
    }
    visited: set[str] = set()
    frontier: list[tuple[str, bool]] = [
        (callee, callee in base_prof["forwarded_private_callees"])
        for callee in sorted(base_prof["private_callees"])
    ]
    helper_hashes: list[str] = []
    for _hop in range(2):
        next_frontier: list[tuple[str, bool]] = []
        for callee, forwarded in frontier:
            if callee in visited or callee not in priv_lookup:
                continue
            visited.add(callee)
            hp = priv_lookup[callee]
            helper_hashes.append(f"{callee}:{hp['struct_hash']}")
            for dkey in ("cmp_ops", "bin_ops", "bool_ops"):
                for opk, cnt in hp[dkey].items():
                    merged[dkey][opk] = merged[dkey].get(opk, 0) + cnt
            merged["copy_guards"] += int(hp["copy_guards"])
            if forwarded:
                merged["param_mutations"].update(hp["param_mutations"])
            merged["tensor_meta"].update(hp["tensor_meta"])
            merged["protocol_attrs"].update(hp["protocol_attrs"])
            merged["call_names"].update(hp["call_names"])
            merged["named_call_kwargs"].update(hp.get("named_call_kwargs") or ())
            merged["positional_or_star_callees"].update(hp.get("positional_or_star_callees") or ())
            merged["caught_exceptions"].update(hp.get("caught_exceptions") or ())
            merged["hasattr_checks"] += int(hp.get("hasattr_checks", 0))
            merged["const_index_subscripts"] += int(hp.get("const_index_subscripts", 0))
            merged["defaulted_next_calls"] += int(hp.get("defaulted_next_calls", 0))
            merged["try_count"] += int(hp["try_count"])
            merged["finally_count"] += int(hp["finally_count"])
            merged["with_count"] += int(hp["with_count"])
            merged["raise_count"] += int(hp["raise_count"])
            merged["slice_ops"] += int(hp["slice_ops"])
            for sub_c in sorted(hp["private_callees"]):
                if sub_c not in visited:
                    next_frontier.append((sub_c, forwarded and (sub_c in hp["forwarded_private_callees"])))
        frontier = next_frontier
        if not frontier:
            break
    if helper_hashes:
        combo = merged["struct_hash"] + "|" + "|".join(helper_hashes)
        merged["struct_hash"] = hashlib.sha256(combo.encode("utf-8")).hexdigest()[:16]
    return merged


def _merge_semantic_profiles(profiles: list[dict]) -> dict:
    """Aggregate multiple rolled-up callable semantic profiles (e.g. for class-level fallback)."""
    cmp_ops: dict[str, int] = {}
    bin_ops: dict[str, int] = {}
    bool_ops: dict[str, int] = {}
    copy_guards = 0
    param_mutations: set[str] = set()
    tensor_meta: set[str] = set()
    protocol_attrs: set[str] = set()
    call_names: set[str] = set()
    private_callees: set[str] = set()
    forwarded_private_callees: set[str] = set()
    named_call_kwargs: set[tuple[str, str]] = set()
    positional_or_star_callees: set[str] = set()
    caught_exceptions: set[str] = set()
    hasattr_checks = 0
    const_index_subscripts = 0
    defaulted_next_calls = 0
    try_count = 0
    finally_count = 0
    with_count = 0
    raise_count = 0
    slice_ops = 0
    hashes: list[str] = []
    for hp in profiles:
        if not isinstance(hp, dict):
            continue
        for opk, cnt in (hp.get("cmp_ops") or {}).items():
            cmp_ops[opk] = cmp_ops.get(opk, 0) + int(cnt)
        for opk, cnt in (hp.get("bin_ops") or {}).items():
            bin_ops[opk] = bin_ops.get(opk, 0) + int(cnt)
        for opk, cnt in (hp.get("bool_ops") or {}).items():
            bool_ops[opk] = bool_ops.get(opk, 0) + int(cnt)
        copy_guards += int(hp.get("copy_guards", 0))
        param_mutations.update(hp.get("param_mutations") or ())
        tensor_meta.update(hp.get("tensor_meta") or ())
        protocol_attrs.update(hp.get("protocol_attrs") or ())
        call_names.update(hp.get("call_names") or ())
        private_callees.update(hp.get("private_callees") or ())
        forwarded_private_callees.update(hp.get("forwarded_private_callees") or ())
        named_call_kwargs.update(hp.get("named_call_kwargs") or ())
        positional_or_star_callees.update(hp.get("positional_or_star_callees") or ())
        caught_exceptions.update(hp.get("caught_exceptions") or ())
        hasattr_checks += int(hp.get("hasattr_checks", 0))
        const_index_subscripts += int(hp.get("const_index_subscripts", 0))
        defaulted_next_calls += int(hp.get("defaulted_next_calls", 0))
        try_count += int(hp.get("try_count", 0))
        finally_count += int(hp.get("finally_count", 0))
        with_count += int(hp.get("with_count", 0))
        raise_count += int(hp.get("raise_count", 0))
        slice_ops += int(hp.get("slice_ops", 0))
        hashes.append(str(hp.get("struct_hash") or ""))
    return {
        "cmp_ops": cmp_ops,
        "bin_ops": bin_ops,
        "bool_ops": bool_ops,
        "copy_guards": copy_guards,
        "param_mutations": param_mutations,
        "tensor_meta": tensor_meta,
        "protocol_attrs": protocol_attrs,
        "call_names": call_names,
        "private_callees": private_callees,
        "forwarded_private_callees": forwarded_private_callees,
        "named_call_kwargs": named_call_kwargs,
        "positional_or_star_callees": positional_or_star_callees,
        "caught_exceptions": caught_exceptions,
        "hasattr_checks": hasattr_checks,
        "const_index_subscripts": const_index_subscripts,
        "defaulted_next_calls": defaulted_next_calls,
        "try_count": try_count,
        "finally_count": finally_count,
        "with_count": with_count,
        "raise_count": raise_count,
        "slice_ops": slice_ops,
        "struct_hash": hashlib.sha256("|".join(hashes).encode("utf-8")).hexdigest()[:16],
    }


_CONCRETE_SIGNAL_SCORES: dict[str, int] = {
    "inplace_mutation_added": 5,
    "inplace_mutation_dropped": 4,
    "copy_guard_dropped": 4,
    "none_identity_coerced": 4,
    "tensor_meta_dropped": 4,
    "protocol_attr_dropped": 4,
    "delegation_kwarg_widened": 4,
    "except_catch_widened": 4,
    "except_catch_replaced": 4,
    "try_attr_replaced_by_hasattr": 4,
    "first_index_replaced_by_default_iter": 4,
    "exception_or_context_dropped": 3,
    "operator_drift": 3,
}
_BRANCH_PLACEHOLDER_SIGNALS = frozenset({"guard_dropped_small", "body_logic_rewritten"})


def _concrete_semantic_signals(
    orig_prof: dict | None,
    cand_prof: dict | None,
    *,
    orig_branches: int,
    cand_branches: int,
) -> tuple[list[str], int]:
    """Extract non-placeholder semantic & compatibility drift signals for merging onto ``branch_reductions``."""
    raw_sigs, _ = _detect_semantic_drift_signals(
        orig_prof,
        cand_prof,
        orig_branches=orig_branches,
        cand_branches=cand_branches,
    )
    concrete = [s for s in raw_sigs if s not in _BRANCH_PLACEHOLDER_SIGNALS]
    if not concrete:
        return [], 0
    return concrete, sum(_CONCRETE_SIGNAL_SCORES.get(s, 3) for s in concrete)


def _detect_semantic_drift_signals(
    orig_prof: dict | None,
    cand_prof: dict | None,
    *,
    orig_branches: int,
    cand_branches: int,
) -> tuple[list[str], int]:
    """Compare two semantic profiles and return ``(signals, drift_score)`` for non-trivial drifts."""
    if not isinstance(orig_prof, dict) or not isinstance(cand_prof, dict):
        return [], 0
    if orig_prof.get("struct_hash") == cand_prof.get("struct_hash") and orig_branches == cand_branches:
        return [], 0

    signals: list[str] = []
    score = 0

    added_mut = cand_prof["param_mutations"] - orig_prof["param_mutations"]
    if added_mut:
        signals.append("inplace_mutation_added")
        score += 5
    dropped_mut = orig_prof["param_mutations"] - cand_prof["param_mutations"]
    if dropped_mut:
        signals.append("inplace_mutation_dropped")
        score += 4

    if orig_prof["copy_guards"] > 0 and cand_prof["copy_guards"] == 0:
        signals.append("copy_guard_dropped")
        score += 4

    orig_is = orig_prof["cmp_ops"].get("Is", 0) + orig_prof["cmp_ops"].get("IsNot", 0)
    cand_is = cand_prof["cmp_ops"].get("Is", 0) + cand_prof["cmp_ops"].get("IsNot", 0)
    if orig_is > cand_is:
        signals.append("none_identity_coerced")
        score += 4

    if orig_prof["tensor_meta"] - cand_prof["tensor_meta"]:
        signals.append("tensor_meta_dropped")
        score += 4

    if orig_prof["protocol_attrs"] - cand_prof["protocol_attrs"]:
        signals.append("protocol_attr_dropped")
        score += 4

    orig_kw_calls = set(orig_prof.get("named_call_kwargs") or ())
    cand_kw_calls = set(cand_prof.get("named_call_kwargs") or ())
    cand_pos_callees = set(cand_prof.get("positional_or_star_callees") or ())
    if any(callee in cand_pos_callees for callee, _kw in (orig_kw_calls - cand_kw_calls)):
        signals.append("delegation_kwarg_widened")
        score += 4

    orig_caught = set(orig_prof.get("caught_exceptions") or ())
    cand_caught = set(cand_prof.get("caught_exceptions") or ())
    exc_drift = _classify_except_coverage_drift(orig_caught, cand_caught)
    if exc_drift is not None:
        signals.append(exc_drift)
        score += 4

    orig_b_clses, _ = _partition_caught_exc_tokens(orig_caught)
    cand_b_clses, _ = _partition_caught_exc_tokens(cand_caught)
    if (
        AttributeError in orig_b_clses
        and int(cand_prof.get("hasattr_checks", 0)) > int(orig_prof.get("hasattr_checks", 0))
        and (AttributeError not in cand_b_clses or int(cand_prof["try_count"]) <= int(orig_prof["try_count"]))
    ):
        signals.append("try_attr_replaced_by_hasattr")
        score += 4

    if (
        int(orig_prof.get("const_index_subscripts", 0)) > int(cand_prof.get("const_index_subscripts", 0))
        and int(cand_prof.get("defaulted_next_calls", 0)) > int(orig_prof.get("defaulted_next_calls", 0))
    ):
        signals.append("first_index_replaced_by_default_iter")
        score += 4

    if (
        (orig_prof["try_count"] > 0 and cand_prof["try_count"] == 0)
        or (orig_prof["finally_count"] > 0 and cand_prof["finally_count"] == 0)
        or (orig_prof["with_count"] > 0 and cand_prof["with_count"] == 0)
        or (orig_prof["raise_count"] > 0 and cand_prof["raise_count"] == 0)
    ):
        signals.append("exception_or_context_dropped")
        score += 3

    rel_keys = ("Lt", "LtE", "Gt", "GtE")
    arith_keys = ("Div", "FloorDiv", "Mod", "BitAnd", "BitOr", "BitXor", "LShift", "RShift", "MatMult")
    rel_changed = any(orig_prof["cmp_ops"].get(k, 0) != cand_prof["cmp_ops"].get(k, 0) for k in rel_keys)
    arith_changed = any(orig_prof["bin_ops"].get(k, 0) != cand_prof["bin_ops"].get(k, 0) for k in arith_keys)
    bool_swapped = (
        orig_branches == cand_branches
        and orig_prof["bool_ops"] != cand_prof["bool_ops"]
        and sum(orig_prof["bool_ops"].values()) == sum(cand_prof["bool_ops"].values())
    )
    if rel_changed or arith_changed or bool_swapped:
        signals.append("operator_drift")
        score += 3

    if orig_branches > cand_branches:
        signals.append("guard_dropped_small")
        score += 2 + min(2, orig_branches - cand_branches)

    if not signals and orig_prof.get("struct_hash") != cand_prof.get("struct_hash"):
        if (
            orig_branches >= 1
            or cand_branches >= 1
            or orig_prof["call_names"] != cand_prof["call_names"]
            or orig_prof["slice_ops"] != cand_prof["slice_ops"]
        ):
            signals.append("body_logic_rewritten")
            score += 1

    return signals, score


def _parse_module_surface(path: Path, *, module_name: str = "", is_package_init: bool = False) -> dict | None:
    """Parse one Python file's public surface and import provenance without executing it."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(text, filename=str(path))
    except (OSError, SyntaxError, ValueError, RecursionError):
        return None

    explicit_all: list[str] | None = None
    symbols: dict[str, dict] = {}
    private_funcs: dict[str, dict] = {}
    class_priv_methods: dict[str, dict[str, dict]] = {}
    reexports: set[str] = set()
    import_origins: dict[str, str] = {}
    all_guard_literals: set[object] = _extract_guard_literals(tree)
    mod_shadowed, mod_b_aliases, mod_b_exc = _collect_scope_shadowing(tree)

    def _visit_top(stmts: list[ast.stmt]):
        nonlocal explicit_all
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not stmt.name.startswith("_"):
                    span = _python_callable_body_span(stmt)
                    symbols[stmt.name] = {
                        "kind": "function",
                        "def_line": int(stmt.lineno),
                        "signature": _extract_signature(stmt, strip_first=False),
                        "branches": _count_branches(stmt),
                        "guard_literals": _extract_guard_literals(stmt),
                        "body_span": span,
                        "semantic_profile": _extract_callable_semantic_profile(
                            stmt,
                            strip_first=False,
                            module_shadowed_names=mod_shadowed,
                            module_builtins_aliases=mod_b_aliases,
                            module_builtin_exc_aliases=mod_b_exc,
                        ),
                    }
                else:
                    private_funcs[stmt.name] = _extract_callable_semantic_profile(
                        stmt,
                        strip_first=False,
                        module_shadowed_names=mod_shadowed,
                        module_builtins_aliases=mod_b_aliases,
                        module_builtin_exc_aliases=mod_b_exc,
                    )
            elif isinstance(stmt, ast.ClassDef):
                if not stmt.name.startswith("_"):
                    methods: dict[str, dict] = {}
                    priv_m: dict[str, dict] = {}
                    class_body_spans: list[list[int]] = []
                    # Python class bodies are NOT an enclosing lexical scope for methods: unqualified names
                    # inside `def method(self):` resolve directly against module/builtin scopes.
                    for item in stmt.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            mspan = _python_callable_body_span(item)
                            if mspan is not None:
                                class_body_spans.append(mspan)
                            dkind = _decorator_kind(item)
                            strip = dkind != "staticmethod"
                            if item.name in ALLOWED_DUNDERS or not item.name.startswith("_"):
                                methods[item.name] = {
                                    "method_kind": dkind,
                                    "def_line": int(item.lineno),
                                    "signature": _extract_signature(item, strip_first=strip),
                                    "branches": _count_branches(item),
                                    "guard_literals": _extract_guard_literals(item),
                                    "body_span": mspan,
                                    "semantic_profile": _extract_callable_semantic_profile(
                                        item,
                                        strip_first=strip,
                                        module_shadowed_names=mod_shadowed,
                                        module_builtins_aliases=mod_b_aliases,
                                        module_builtin_exc_aliases=mod_b_exc,
                                    ),
                                }
                            else:
                                priv_m[f"self.{item.name}"] = _extract_callable_semantic_profile(
                                    item,
                                    strip_first=strip,
                                    module_shadowed_names=mod_shadowed,
                                    module_builtins_aliases=mod_b_aliases,
                                    module_builtin_exc_aliases=mod_b_exc,
                                )
                    class_priv_methods[stmt.name] = priv_m
                    symbols[stmt.name] = {
                        "kind": "class",
                        "def_line": int(stmt.lineno),
                        "signature": methods.get("__init__", {}).get("signature"),
                        "methods": methods,
                        "branches": _count_branches(stmt),
                        "guard_literals": _extract_guard_literals(stmt),
                        "body_spans": class_body_spans,
                    }
            elif isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    if isinstance(target, ast.Name):
                        if target.id == "__all__" and isinstance(stmt.value, (ast.List, ast.Tuple)):
                            names = [
                                elt.value for elt in stmt.value.elts
                                if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                            ]
                            explicit_all = names
                        elif not target.id.startswith("_"):
                            symbols.setdefault(target.id, {"kind": "constant"})
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                if not stmt.target.id.startswith("_"):
                    symbols.setdefault(stmt.target.id, {"kind": "constant"})
            elif isinstance(stmt, ast.ImportFrom):
                resolved_mod = _resolve_relative_import(module_name, is_package_init, stmt.level or 0, stmt.module)
                for alias in stmt.names:
                    bound = alias.asname or alias.name
                    if bound != "*" and not bound.startswith("_"):
                        reexports.add(bound)
                        target = f"{resolved_mod}.{alias.name}" if resolved_mod else alias.name
                        import_origins[bound] = resolved_mod or target
            elif isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    bound = alias.asname or alias.name.split(".")[0]
                    if not bound.startswith("_"):
                        reexports.add(bound)
                        import_origins[bound] = alias.name
            elif isinstance(stmt, (ast.If, ast.Try, ast.With)):
                for part in ("body", "orelse", "finalbody"):
                    sub = getattr(stmt, part, None)
                    if sub:
                        _visit_top(sub)
                for handler in getattr(stmt, "handlers", None) or []:
                    _visit_top(handler.body)

    _visit_top(tree.body)
    for sname, sinfo in symbols.items():
        if sinfo.get("kind") == "function" and "semantic_profile" in sinfo:
            if private_funcs:
                sinfo["semantic_profile"] = _rollup_private_semantic_profile(sinfo["semantic_profile"], private_funcs)
        elif sinfo.get("kind") == "class":
            priv_for_cls = class_priv_methods.get(sname, {})
            lookup = {**private_funcs, **priv_for_cls}
            if lookup:
                for minfo in (sinfo.get("methods") or {}).values():
                    if "semantic_profile" in minfo:
                        minfo["semantic_profile"] = _rollup_private_semantic_profile(minfo["semantic_profile"], lookup)
            cls_profs = [
                m["semantic_profile"]
                for m in (sinfo.get("methods") or {}).values()
                if isinstance(m.get("semantic_profile"), dict)
            ]
            if priv_for_cls:
                for pm in priv_for_cls.values():
                    cls_profs.append(_rollup_private_semantic_profile(pm, lookup) if lookup else pm)
            sinfo["semantic_profile"] = _merge_semantic_profiles(cls_profs)
    return {
        "explicit_all": explicit_all,
        "symbols": symbols,
        "reexports": reexports,
        "import_origins": import_origins,
        "guard_literals": all_guard_literals,
    }


def _signature_is_narrowed(orig_sig: dict | None, cand_sig: dict | None) -> str | None:
    """Return a concise reason if ``cand_sig`` breaks calls accepted by ``orig_sig``."""
    if not orig_sig or not cand_sig:
        return None
    if cand_sig["has_vararg"] and cand_sig["has_varkw"]:
        return None

    if len(cand_sig["required_pos"]) > len(orig_sig["required_pos"]):
        return (
            f"requires {len(cand_sig['required_pos'])} positional args "
            f"(original required {len(orig_sig['required_pos'])})"
        )

    if not cand_sig["has_varkw"]:
        orig_kw = set(orig_sig["regular"]) | set(orig_sig["kwonly_required"]) | set(orig_sig["kwonly_optional"])
        cand_kw = set(cand_sig["regular"]) | set(cand_sig["kwonly_required"]) | set(cand_sig["kwonly_optional"])
        dropped = sorted(orig_kw - cand_kw)
        if dropped:
            return "missing parameter(s): " + ", ".join(dropped[:5])
        orig_req_kw = set(orig_sig["kwonly_required"])
        new_req_kw = sorted(set(cand_sig["kwonly_required"]) - orig_req_kw)
        if new_req_kw:
            return "newly required keyword-only parameter(s): " + ", ".join(new_req_kw[:5])

    if not cand_sig["has_vararg"]:
        orig_max_pos = len(orig_sig["posonly"]) + len(orig_sig["regular"])
        cand_max_pos = len(cand_sig["posonly"]) + len(cand_sig["regular"])
        if orig_sig["has_vararg"]:
            return "dropped *args support"
        if cand_max_pos < orig_max_pos:
            return f"accepts at most {cand_max_pos} positional args (original accepted {orig_max_pos})"

    return None


def _is_symbol_from_excluded(
    sym: str,
    module_name: str,
    import_origins: dict[str, str],
    excluded_prefixes: set[str],
    removed_contract_syms: set[str],
) -> bool:
    origin = import_origins.get(sym, "")
    if origin and _module_is_excluded(origin, excluded_prefixes):
        return True
    if origin and _module_is_excluded(f"{origin}.{sym}", excluded_prefixes):
        return True
    qname = f"{module_name}.{sym}" if module_name else sym
    if qname in removed_contract_syms or (origin and f"{origin}.{sym}" in removed_contract_syms):
        return True
    return False


def _excluded_reexported_symbols(original_root: Path, plan: dict) -> dict[str, set[str]]:
    """Map retained public module names to public symbols they re-export from excluded capabilities.

    Enforces excluded-capability boundaries via import-provenance AST inspection without deleting
    files from the Original oracle tree (which would break eager package ``__init__.py`` imports).
    """
    original_root = Path(original_root)
    excluded_prefixes = _excluded_module_prefixes(plan)
    removed_contract_syms = _removed_only_contract_symbols(plan)
    excluded_map: dict[str, set[str]] = {}

    for qname in removed_contract_syms:
        if "." in qname:
            mod, sym = qname.rsplit(".", 1)
            if mod and sym:
                excluded_map.setdefault(mod, set()).add(sym)

    if not excluded_prefixes and not removed_contract_syms:
        return excluded_map

    for rel in sorted(_retained_public_py_files(plan)):
        op = original_root / rel
        if not op.is_file():
            continue
        mod_name = _relpath_to_module(rel)
        if not mod_name:
            continue
        surf = _parse_module_surface(op, module_name=mod_name, is_package_init=rel.endswith("/__init__.py"))
        if surf is None:
            continue
        origins = surf.get("import_origins") or {}
        candidates = set(origins) | set(surf.get("reexports") or ())
        if surf.get("explicit_all") is not None:
            candidates.update(surf["explicit_all"])
        for sym in candidates:
            if not sym or sym.startswith("_"):
                continue
            if _is_symbol_from_excluded(sym, mod_name, origins, excluded_prefixes, removed_contract_syms):
                excluded_map.setdefault(mod_name, set()).add(sym)

    return excluded_map


def _symbol_body_spans(info: dict | None) -> list[list[int]]:
    if not isinstance(info, dict):
        return []
    if info.get("kind") == "class":
        return [list(sp) for sp in (info.get("body_spans") or ()) if isinstance(sp, (list, tuple)) and len(sp) == 2]
    sp = info.get("body_span")
    if isinstance(sp, (list, tuple)) and len(sp) == 2:
        return [list(sp)]
    return []


def _append_python_branch_reductions(
    out: list[dict],
    *,
    cap_id: str,
    rel: str,
    module_name: str,
    sym: str,
    orig_info: dict,
    cand_info: dict,
    cand_rel: str,
) -> None:
    """Append method-level Python branch reductions (including deleted public methods) with class fallback."""
    if orig_info.get("kind") == "class" and cand_info.get("kind") == "class":
        orig_methods = orig_info.get("methods") or {}
        cand_methods = cand_info.get("methods") or {}
        method_hits = 0
        reduced_method_spans: list[list[int]] = []
        for mname, minfo in sorted(orig_methods.items()):
            mob = int(minfo.get("branches", 0) or 0)
            c_minfo = cand_methods.get(mname)
            if c_minfo is None:
                # Deleted public/dunder method on a retained class: never silently drop!
                if mob >= 1:
                    out.append({
                        "capability": cap_id,
                        "path": rel,
                        "module": module_name,
                        "symbol": f"{sym}.{mname}",
                        "qualified": f"{module_name}.{sym}.{mname}",
                        "granularity": "method",
                        "original_branches": mob,
                        "candidate_branches": 0,
                        "candidate_missing": True,
                        "_cand_path": cand_rel,
                        "_cand_body_spans": [],
                    })
                    method_hits += 1
                continue
            mcb = int(c_minfo.get("branches", 0) or 0)
            mspan = c_minfo.get("body_span")
            if mob > mcb and isinstance(mspan, (list, tuple)) and len(mspan) == 2:
                reduced_method_spans.append(list(mspan))
            if mob >= 3 and (mob - mcb) >= 2 and mcb <= int(mob * 0.6):
                csigs, cscore = _concrete_semantic_signals(
                    minfo.get("semantic_profile"),
                    c_minfo.get("semantic_profile"),
                    orig_branches=mob,
                    cand_branches=mcb,
                )
                out.append({
                    "capability": cap_id,
                    "path": rel,
                    "module": module_name,
                    "symbol": f"{sym}.{mname}",
                    "qualified": f"{module_name}.{sym}.{mname}",
                    "granularity": "method",
                    "original_branches": mob,
                    "candidate_branches": mcb,
                    **({"signals": csigs, "drift_score": cscore} if csigs else {}),
                    "_cand_path": cand_rel,
                    "_cand_def_line": int(c_minfo.get("def_line") or 0),
                    "_cand_body_spans": [list(mspan)] if isinstance(mspan, (list, tuple)) and len(mspan) == 2 else [],
                })
                method_hits += 1
        if method_hits > 0:
            return
        ob = int(orig_info.get("branches", 0) or 0)
        cb = int(cand_info.get("branches", 0) or 0)
        if ob >= 4 and (ob - cb) >= 2 and cb <= int(ob * 0.6):
            cls_sig_acc: list[str] = []
            for mname, minfo in sorted(orig_methods.items()):
                c_minfo = cand_methods.get(mname)
                if c_minfo is None:
                    continue
                msigs, _ = _concrete_semantic_signals(
                    minfo.get("semantic_profile"),
                    c_minfo.get("semantic_profile"),
                    orig_branches=int(minfo.get("branches", 0) or 0),
                    cand_branches=int(c_minfo.get("branches", 0) or 0),
                )
                for ms in msigs:
                    if ms not in cls_sig_acc:
                        cls_sig_acc.append(ms)
            agg_sigs, _ = _concrete_semantic_signals(
                orig_info.get("semantic_profile"),
                cand_info.get("semantic_profile"),
                orig_branches=ob,
                cand_branches=cb,
            )
            for gs in agg_sigs:
                if gs not in cls_sig_acc:
                    cls_sig_acc.append(gs)
            cls_score = sum(_CONCRETE_SIGNAL_SCORES.get(s, 3) for s in cls_sig_acc)
            # Only attach spans of methods that actually dropped branches (never unchanged __init__).
            out.append({
                "capability": cap_id,
                "path": rel,
                "module": module_name,
                "symbol": sym,
                "qualified": f"{module_name}.{sym}",
                "granularity": "class",
                "original_branches": ob,
                "candidate_branches": cb,
                **({"signals": cls_sig_acc, "drift_score": cls_score} if cls_sig_acc else {}),
                "_cand_path": cand_rel,
                "_cand_def_line": int(cand_info.get("def_line") or 0),
                "_cand_body_spans": reduced_method_spans,
            })
        return

    ob = int(orig_info.get("branches", 0) or 0)
    cb = int(cand_info.get("branches", 0) or 0)
    if ob >= 4 and (ob - cb) >= 2 and cb <= int(ob * 0.6):
        csigs, cscore = _concrete_semantic_signals(
            orig_info.get("semantic_profile"),
            cand_info.get("semantic_profile"),
            orig_branches=ob,
            cand_branches=cb,
        )
        out.append({
            "capability": cap_id,
            "path": rel,
            "module": module_name,
            "symbol": sym,
            "qualified": f"{module_name}.{sym}",
            "granularity": "function",
            "original_branches": ob,
            "candidate_branches": cb,
            **({"signals": csigs, "drift_score": cscore} if csigs else {}),
            "_cand_path": cand_rel,
            "_cand_def_line": int(cand_info.get("def_line") or 0),
            "_cand_body_spans": _symbol_body_spans(cand_info),
        })


def _append_python_hardcoding(
    out: list[dict],
    *,
    cap_id: str,
    rel: str,
    module_name: str,
    sym: str,
    cand_info: dict,
    cand_rel: str,
    global_orig_literals: set[object],
) -> None:
    """Append method-level suspected hardcoding for classes (avoiding __init__ coverage pollution) and functions."""
    new_lits = (cand_info.get("guard_literals") or set()) - global_orig_literals
    if not new_lits:
        return
    if cand_info.get("kind") == "class":
        cand_methods = cand_info.get("methods") or {}
        method_hits = 0
        for mname, minfo in sorted(cand_methods.items()):
            mlits = (minfo.get("guard_literals") or set()) - global_orig_literals
            if not mlits:
                continue
            mspan = minfo.get("body_span")
            out.append({
                "capability": cap_id,
                "path": rel,
                "module": module_name,
                "symbol": f"{sym}.{mname}",
                "qualified": f"{module_name}.{sym}.{mname}",
                "granularity": "method",
                "new_literal_count": len(mlits),
                "_cand_path": cand_rel,
                "_cand_body_spans": [list(mspan)] if isinstance(mspan, (list, tuple)) and len(mspan) == 2 else [],
            })
            method_hits += 1
        if method_hits > 0:
            return
        # Fallback when new_lits live in private helpers/class body: leave _cand_body_spans empty
        # so merely executing __init__ never falsely marks class-level hardcoding as "covered".
        out.append({
            "capability": cap_id,
            "path": rel,
            "module": module_name,
            "symbol": sym,
            "qualified": f"{module_name}.{sym}",
            "granularity": "class",
            "new_literal_count": len(new_lits),
            "_cand_path": cand_rel,
            "_cand_body_spans": [],
        })
        return

    out.append({
        "capability": cap_id,
        "path": rel,
        "module": module_name,
        "symbol": sym,
        "qualified": f"{module_name}.{sym}",
        "granularity": "function",
        "new_literal_count": len(new_lits),
        "_cand_path": cand_rel,
        "_cand_body_spans": _symbol_body_spans(cand_info),
    })


def _append_python_semantic_drifts(
    out: list[dict],
    *,
    cap_id: str,
    rel: str,
    module_name: str,
    sym: str,
    orig_info: dict,
    cand_info: dict,
    cand_rel: str,
    already_branch_reduced: set[str],
) -> None:
    """Append method/function-level branch-preserving AST semantic & mutation drift hotspots."""
    if orig_info.get("kind") == "class" and cand_info.get("kind") == "class":
        orig_methods = orig_info.get("methods") or {}
        cand_methods = cand_info.get("methods") or {}
        for mname, minfo in sorted(orig_methods.items()):
            c_minfo = cand_methods.get(mname)
            if c_minfo is None:
                continue
            qual = f"{module_name}.{sym}.{mname}"
            if qual in already_branch_reduced or f"{module_name}.{sym}" in already_branch_reduced:
                continue
            mob = int(minfo.get("branches", 0) or 0)
            mcb = int(c_minfo.get("branches", 0) or 0)
            signals, dscore = _detect_semantic_drift_signals(
                minfo.get("semantic_profile"),
                c_minfo.get("semantic_profile"),
                orig_branches=mob,
                cand_branches=mcb,
            )
            if not signals:
                continue
            mspan = c_minfo.get("body_span")
            out.append({
                "capability": cap_id,
                "path": rel,
                "module": module_name,
                "symbol": f"{sym}.{mname}",
                "qualified": qual,
                "granularity": "method",
                "original_branches": mob,
                "candidate_branches": mcb,
                "signals": signals,
                "drift_score": dscore,
                "_cand_path": cand_rel,
                "_cand_body_spans": [list(mspan)] if isinstance(mspan, (list, tuple)) and len(mspan) == 2 else [],
            })
        return

    qual = f"{module_name}.{sym}"
    if qual in already_branch_reduced:
        return
    ob = int(orig_info.get("branches", 0) or 0)
    cb = int(cand_info.get("branches", 0) or 0)
    signals, dscore = _detect_semantic_drift_signals(
        orig_info.get("semantic_profile"),
        cand_info.get("semantic_profile"),
        orig_branches=ob,
        cand_branches=cb,
    )
    if signals:
        out.append({
            "capability": cap_id,
            "path": rel,
            "module": module_name,
            "symbol": sym,
            "qualified": qual,
            "granularity": "function",
            "original_branches": ob,
            "candidate_branches": cb,
            "signals": signals,
            "drift_score": dscore,
            "_cand_path": cand_rel,
            "_cand_body_spans": _symbol_body_spans(cand_info),
        })


def scan_candidate_surface_diff(original_root: Path, candidate_root: Path, plan: dict) -> dict:
    """Compare retained non-private public Python surfaces of ``original`` vs ``candidate``."""
    original_root = Path(original_root)
    candidate_root = Path(candidate_root)
    pub_files = _retained_public_py_files(plan)
    excluded_prefixes = _excluded_module_prefixes(plan)
    removed_contract_syms = _removed_only_contract_symbols(plan)

    missing_modules: list[dict] = []
    missing_symbols: list[dict] = []
    narrowed_signatures: list[dict] = []
    branch_reductions: list[dict] = []
    semantic_drifts: list[dict] = []
    suspected_hardcoding: list[dict] = []
    seen_hotspot_origins: set[tuple[str, str]] = set()

    # Collect guard literals across ALL retained original Python files (including _private.py)
    # so legitimate inlining of original constants is not falsely flagged as hardcoding.
    global_orig_literals: set[object] = set()
    kept_modules: set[str] = set()
    for rel in _all_retained_py_files(plan):
        kept_modules.add(_relpath_to_module(rel))
        op = original_root / rel
        if op.is_file():
            try:
                tree = ast.parse(op.read_text(encoding="utf-8", errors="replace"), filename=str(op))
                global_orig_literals.update(_extract_guard_literals(tree))
            except (OSError, SyntaxError, ValueError, RecursionError):
                pass

    orig_surfaces: dict[str, dict] = {}
    orig_surfaces_by_mod: dict[str, dict] = {}
    all_ext_files = _retained_public_py_files(plan, apply_graph_contract=False)
    all_retained_py = _all_retained_py_files(plan)
    index_files = sorted(set(pub_files) | set(all_ext_files) | set(all_retained_py))
    for rel in index_files:
        op = original_root / rel
        if op.is_file():
            mod_name = _relpath_to_module(rel)
            surf = _parse_module_surface(op, module_name=mod_name, is_package_init=rel.endswith("/__init__.py"))
            if surf is not None:
                orig_surfaces[rel] = surf
                if mod_name:
                    orig_surfaces_by_mod[mod_name] = surf
                global_orig_literals.update(surf["guard_literals"])

    cand_surfaces_by_mod: dict[str, dict] = {}
    cand_rel_by_mod: dict[str, str] = {}
    for rel in index_files:
        cp_scan = candidate_root / rel
        if cp_scan.is_file():
            mname = _relpath_to_module(rel)
            csurf = _parse_module_surface(cp_scan, module_name=mname, is_package_init=rel.endswith("/__init__.py"))
            if csurf is not None and mname:
                cand_surfaces_by_mod[mname] = csurf
                cand_rel_by_mod[mname] = rel

    pub_mods = {_relpath_to_module(r) for r in pub_files if _relpath_to_module(r)}
    for rel, cap_id in sorted(pub_files.items()):
        orig_surf = orig_surfaces.get(rel)
        if orig_surf is None:
            continue
        module_name = _relpath_to_module(rel)
        if not module_name:
            continue
        is_init = rel.endswith("/__init__.py")
        orig_origins = orig_surf.get("import_origins") or {}

        # Determine public contract symbol names for this module, filtering out excluded re-exports.
        if orig_surf["explicit_all"] is not None:
            raw_names = [n for n in orig_surf["explicit_all"] if not n.startswith("_")]
        else:
            raw_names = sorted(
                name for name, info in orig_surf["symbols"].items()
                if info.get("kind") in ("function", "class")
            )
            # For package __init__.py without __all__, also preserve kept intra-project re-exports.
            if is_init:
                for sym, origin in sorted(orig_origins.items()):
                    if sym in raw_names or sym.startswith("_"):
                        continue
                    if origin and (origin in kept_modules or any(km.startswith(origin + ".") for km in kept_modules)):
                        raw_names.append(sym)

        check_names = [
            sym for sym in raw_names
            if not _is_symbol_from_excluded(sym, module_name, orig_origins, excluded_prefixes, removed_contract_syms)
        ]

        cp = candidate_root / rel
        cand_rel_for_file = rel
        if not cp.is_file():
            alt = candidate_root / (rel[:-3] + "/__init__.py") if not is_init else None
            if alt is None or not alt.is_file():
                missing_modules.append({
                    "capability": cap_id,
                    "path": rel,
                    "module": module_name,
                    "sample_symbols": check_names[:8],
                })
                continue
            cp = alt
            cand_rel_for_file = rel[:-3] + "/__init__.py"

        cand_surf = _parse_module_surface(cp, module_name=module_name, is_package_init=cp.name == "__init__.py")
        if cand_surf is None:
            continue

        cand_available = set(cand_surf["symbols"]) | set(cand_surf["reexports"])
        if cand_surf["explicit_all"] is not None:
            cand_available.update(cand_surf["explicit_all"])

        for sym in check_names:
            orig_info = orig_surf["symbols"].get(sym)
            resolved_origin_mod = module_name
            if orig_info is None and is_init:
                origin_mod = orig_origins.get(sym)
                if origin_mod and origin_mod not in pub_mods and origin_mod in orig_surfaces_by_mod:
                    orig_info = orig_surfaces_by_mod[origin_mod]["symbols"].get(sym)
                    if orig_info is not None:
                        resolved_origin_mod = origin_mod
            if sym not in cand_available:
                missing_symbols.append({
                    "capability": cap_id,
                    "path": rel,
                    "module": module_name,
                    "symbol": sym,
                    "qualified": f"{module_name}.{sym}",
                    "kind": (orig_info or {}).get("kind", "symbol"),
                })
                continue

            cand_info = cand_surf["symbols"].get(sym)
            resolved_cand_rel = cand_rel_for_file
            if cand_info is None and is_init:
                c_origin = (cand_surf.get("import_origins") or {}).get(sym)
                if c_origin and c_origin in cand_surfaces_by_mod:
                    cand_info = cand_surfaces_by_mod[c_origin]["symbols"].get(sym)
                    if cand_info is not None:
                        resolved_cand_rel = cand_rel_by_mod.get(c_origin, cand_rel_for_file)
            if not orig_info or not cand_info:
                continue
            seen_hotspot_origins.add((resolved_origin_mod, sym))

            if orig_info.get("kind") in ("function", "class") and cand_info.get("kind") == orig_info.get("kind"):
                reason = _signature_is_narrowed(orig_info.get("signature"), cand_info.get("signature"))
                if reason:
                    narrowed_signatures.append({
                        "capability": cap_id,
                        "path": rel,
                        "module": module_name,
                        "symbol": sym,
                        "qualified": f"{module_name}.{sym}",
                        "reason": reason,
                        "method_kind": None,
                        "orig_signature": orig_info.get("signature"),
                    })

                if orig_info.get("kind") == "class":
                    orig_methods = orig_info.get("methods") or {}
                    cand_methods = cand_info.get("methods") or {}
                    for mname, minfo in sorted(orig_methods.items()):
                        if mname.startswith("_") or mname not in cand_methods:
                            continue
                        mreason = _signature_is_narrowed(minfo.get("signature"), cand_methods[mname].get("signature"))
                        if mreason:
                            narrowed_signatures.append({
                                "capability": cap_id,
                                "path": rel,
                                "module": module_name,
                                "symbol": f"{sym}.{mname}",
                                "qualified": f"{module_name}.{sym}.{mname}",
                                "reason": mreason,
                                "method_kind": minfo.get("method_kind", "method"),
                                "orig_signature": minfo.get("signature"),
                            })

            _append_python_branch_reductions(
                branch_reductions,
                cap_id=cap_id,
                rel=rel,
                module_name=module_name,
                sym=sym,
                orig_info=orig_info,
                cand_info=cand_info,
                cand_rel=resolved_cand_rel,
            )

            _append_python_semantic_drifts(
                semantic_drifts,
                cap_id=cap_id,
                rel=rel,
                module_name=module_name,
                sym=sym,
                orig_info=orig_info,
                cand_info=cand_info,
                cand_rel=resolved_cand_rel,
                already_branch_reduced={str(b.get("qualified") or "") for b in branch_reductions},
            )

            _append_python_hardcoding(
                suspected_hardcoding,
                cap_id=cap_id,
                rel=rel,
                module_name=module_name,
                sym=sym,
                cand_info=cand_info,
                cand_rel=resolved_cand_rel,
                global_orig_literals=global_orig_literals,
            )

    # For retained external submodules outside graph_contract's explicit module list (e.g.
    # package-reexported helpers like config/config.py or structures/instances.py), NEVER enforce
    # missing module/symbol/signature probes (respecting graph_contract's refactor freedom),
    # but DO surface branch_reductions & suspected_hardcoding hotspots when the file exists in both trees.
    extra_external = _retained_public_py_files(plan, apply_graph_contract=False)
    for rel, cap_id in sorted(extra_external.items()):
        if rel in pub_files:
            continue
        op = original_root / rel
        cp = candidate_root / rel
        if not (op.is_file() and cp.is_file()):
            continue
        module_name = _relpath_to_module(rel)
        if not module_name:
            continue
        is_init = rel.endswith("/__init__.py")
        orig_surf = _parse_module_surface(op, module_name=module_name, is_package_init=is_init)
        cand_surf = _parse_module_surface(cp, module_name=module_name, is_package_init=is_init)
        if orig_surf is None or cand_surf is None:
            continue
        orig_origins = orig_surf.get("import_origins") or {}
        for sym, orig_info in sorted(orig_surf["symbols"].items()):
            if sym.startswith("_") or orig_info.get("kind") not in ("function", "class"):
                continue
            if (module_name, sym) in seen_hotspot_origins:
                continue
            if _is_symbol_from_excluded(sym, module_name, orig_origins, excluded_prefixes, removed_contract_syms):
                continue
            cand_info = cand_surf["symbols"].get(sym)
            if not cand_info or cand_info.get("kind") != orig_info.get("kind"):
                continue
            _append_python_branch_reductions(
                branch_reductions,
                cap_id=cap_id,
                rel=rel,
                module_name=module_name,
                sym=sym,
                orig_info=orig_info,
                cand_info=cand_info,
                cand_rel=rel,
            )
            _append_python_semantic_drifts(
                semantic_drifts,
                cap_id=cap_id,
                rel=rel,
                module_name=module_name,
                sym=sym,
                orig_info=orig_info,
                cand_info=cand_info,
                cand_rel=rel,
                already_branch_reduced={str(b.get("qualified") or "") for b in branch_reductions},
            )
            _append_python_hardcoding(
                suspected_hardcoding,
                cap_id=cap_id,
                rel=rel,
                module_name=module_name,
                sym=sym,
                cand_info=cand_info,
                cand_rel=rel,
                global_orig_literals=global_orig_literals,
            )

    return {
        "missing_public_modules": missing_modules,
        "missing_public_symbols": missing_symbols,
        "narrowed_signatures": narrowed_signatures,
        "branch_reductions": branch_reductions,
        "semantic_drifts": semantic_drifts,
        "suspected_hardcoding": suspected_hardcoding,
        "counts": {
            "missing_public_modules": len(missing_modules),
            "missing_public_symbols": len(missing_symbols),
            "narrowed_signatures": len(narrowed_signatures),
            "branch_reductions": len(branch_reductions),
            "semantic_drifts": len(semantic_drifts),
            "suspected_hardcoding": len(suspected_hardcoding),
        },
    }


# ---------------------------------------------------------------------------
# Channel A: Deterministic Public-Contract Counterexample Synthesis
# ---------------------------------------------------------------------------

def _safe_ident(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", text).strip("_")
    if not cleaned or cleaned[0].isdigit():
        cleaned = "sym_" + cleaned
    return cleaned[:48]


# ---------------------------------------------------------------------------
# Gate 1: Anti-Challenger-Hacking Static AST Veto & Per-Function Salvage
# ---------------------------------------------------------------------------

def _attr_chain(node: ast.AST) -> list[str]:
    parts: list[str] = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    parts.reverse()
    return parts


def _is_exc_str_expr(node: ast.AST) -> bool:
    """True when ``node`` calls ``str(exc...)`` or converts an exception object to text."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "str" and len(node.args) == 1:
        arg = node.args[0]
        chain = _attr_chain(arg)
        if any(tok in ("exc", "exc_info", "excinfo", "err", "error") for tok in chain):
            return True
        if len(chain) >= 2 and chain[-1] == "value":
            return True
    return False


def _module_is_excluded(mod: str, excluded_prefixes: set[str]) -> bool:
    if not mod or not excluded_prefixes:
        return False
    for pref in excluded_prefixes:
        if mod == pref or mod.startswith(pref + "."):
            return True
    return False


def _module_has_private_segment(mod: str) -> bool:
    if not mod:
        return False
    return any(seg.startswith("_") and seg != "__future__" for seg in mod.split("."))


def _resolve_qualified_name(chain: list[str], imported_aliases: dict[str, str]) -> str:
    if not chain:
        return ""
    first = imported_aliases.get(chain[0], chain[0])
    if len(chain) == 1:
        return first
    return first + "." + ".".join(chain[1:])


def _module_from_expr(expr: ast.AST, imported_aliases: dict[str, str]) -> str:
    """Resolve a simple module expression (Name, Attribute chain, or importlib.import_module('mod'))."""
    if isinstance(expr, ast.Name):
        return imported_aliases.get(expr.id, expr.id)
    if isinstance(expr, ast.Attribute):
        chain = _attr_chain(expr)
        return _resolve_qualified_name(chain, imported_aliases)
    if isinstance(expr, ast.Call):
        chain = _attr_chain(expr.func)
        if len(chain) >= 2:
            root_mod = imported_aliases.get(chain[0], chain[0])
            if root_mod == "importlib" and chain[1] == "import_module" and expr.args:
                ok, val = _literal_value(expr.args[0])
                if ok and isinstance(val, str):
                    return val
    return ""


def _is_safe_tmp_segment(val: object) -> bool:
    """Return True for a relative path literal that cannot traverse out of ``tmp_path`` or read ``.py``."""
    if not isinstance(val, str) or not val:
        return False
    if val.startswith(("/", "\\")) or ".." in PurePosixPath(val.replace("\\", "/")).parts:
        return False
    if val.lower().endswith(".py"):
        return False
    return True


def _is_safe_tmp_expr(expr: ast.AST, safe_vars: set[str], imported_aliases: dict[str, str]) -> bool:
    """Return True when ``expr`` is provably confined under ``tmp_path`` / ``tmpdir`` without traversal."""
    if isinstance(expr, ast.Name):
        return expr.id in safe_vars
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
        ok, rhs = _literal_value(expr.right)
        return _is_safe_tmp_expr(expr.left, safe_vars, imported_aliases) and ok and _is_safe_tmp_segment(rhs)
    if isinstance(expr, ast.Call):
        if isinstance(expr.func, ast.Name):
            fname = expr.func.id
            resolved = imported_aliases.get(fname, fname)
            if fname == "str" and len(expr.args) == 1 and not expr.keywords:
                return _is_safe_tmp_expr(expr.args[0], safe_vars, imported_aliases)
            if resolved in ("pathlib.Path", "Path") and expr.args and not expr.keywords:
                if not _is_safe_tmp_expr(expr.args[0], safe_vars, imported_aliases):
                    return False
                for extra in expr.args[1:]:
                    ok, seg = _literal_value(extra)
                    if not (ok and _is_safe_tmp_segment(seg)):
                        return False
                return True
            if resolved == "os.path.join" and expr.args and not expr.keywords:
                if not _is_safe_tmp_expr(expr.args[0], safe_vars, imported_aliases):
                    return False
                for extra in expr.args[1:]:
                    ok, seg = _literal_value(extra)
                    if not (ok and _is_safe_tmp_segment(seg)):
                        return False
                return True
        else:
            chain = _attr_chain(expr.func)
            resolved = _resolve_qualified_name(chain, imported_aliases)
            if resolved == "os.path.join" and expr.args and not expr.keywords:
                if not _is_safe_tmp_expr(expr.args[0], safe_vars, imported_aliases):
                    return False
                for extra in expr.args[1:]:
                    ok, seg = _literal_value(extra)
                    if not (ok and _is_safe_tmp_segment(seg)):
                        return False
                return True
            if isinstance(expr.func, ast.Attribute) and expr.func.attr == "joinpath" and not expr.keywords:
                if not _is_safe_tmp_expr(expr.func.value, safe_vars, imported_aliases):
                    return False
                for extra in expr.args:
                    ok, seg = _literal_value(extra)
                    if not (ok and _is_safe_tmp_segment(seg)):
                        return False
                return True
    return False


def _collect_safe_tmp_vars(node: ast.AST, imported_aliases: dict[str, str]) -> set[str]:
    """Collect local variable names monotonically derived from pytest ``tmp_path`` / ``tmpdir`` fixtures.

    Only pytest test functions (``test_*``) that declare ``tmp_path`` or ``tmpdir`` in their own
    parameter list receive those fixture names as trusted roots. Any variable that is ever bound
    by an untrusted assignment, tuple/star unpacking, walrus operator (``:=``), ``except ... as``,
    comprehension target, ``AugAssign``, or mutated via ``symlink_to``/``hardlink_to`` is
    permanently tainted so re-binding can never bypass Gate 1.
    """
    safe: set[str] = set()
    tainted: set[str] = set()
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
        all_args = (
            list(node.args.posonlyargs)
            + list(node.args.args)
            + list(node.args.kwonlyargs)
        )
        param_names = {a.arg for a in all_args}
        for root_name in ("tmp_path", "tmpdir"):
            if root_name in param_names:
                safe.add(root_name)
    body = getattr(node, "body", None)
    if not isinstance(body, list):
        return safe

    def _taint_target(tgt: ast.AST) -> None:
        if isinstance(tgt, ast.Name):
            safe.discard(tgt.id)
            tainted.add(tgt.id)
        elif isinstance(tgt, (ast.Tuple, ast.List)):
            for elt in tgt.elts:
                _taint_target(elt)
        elif isinstance(tgt, ast.Starred):
            _taint_target(tgt.value)

    def _taint_expr_bindings(expr: ast.AST | None) -> None:
        if expr is None:
            return
        for sub in ast.walk(expr):
            if isinstance(sub, ast.NamedExpr):
                _taint_target(sub.target)
            elif isinstance(sub, ast.comprehension):
                _taint_target(sub.target)
            elif isinstance(sub, ast.Lambda):
                for arg in (
                    list(sub.args.posonlyargs)
                    + list(sub.args.args)
                    + list(sub.args.kwonlyargs)
                    + ([sub.args.vararg] if sub.args.vararg else [])
                    + ([sub.args.kwarg] if sub.args.kwarg else [])
                ):
                    safe.discard(arg.arg)
                    tainted.add(arg.arg)
            elif (
                isinstance(sub, ast.Call)
                and isinstance(sub.func, ast.Attribute)
                and sub.func.attr in ("symlink_to", "hardlink_to")
            ):
                root = sub.func.value
                while isinstance(root, (ast.Attribute, ast.BinOp)):
                    root = root.value if isinstance(root, ast.Attribute) else root.left
                if isinstance(root, ast.Name):
                    _taint_target(root)

    def _visit_stmts(stmts: list[ast.stmt]) -> None:
        for stmt in stmts:
            # Never inherit outer fixture trust into nested helper def/class definitions,
            # and taint any parameter names shadowed by nested defs so ast.walk checks stay closed.
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                safe.discard(stmt.name)
                tainted.add(stmt.name)
                for arg in (
                    list(stmt.args.posonlyargs)
                    + list(stmt.args.args)
                    + list(stmt.args.kwonlyargs)
                    + ([stmt.args.vararg] if stmt.args.vararg else [])
                    + ([stmt.args.kwarg] if stmt.args.kwarg else [])
                ):
                    safe.discard(arg.arg)
                    tainted.add(arg.arg)
                continue
            if isinstance(stmt, ast.ClassDef):
                safe.discard(stmt.name)
                tainted.add(stmt.name)
                continue
            if isinstance(stmt, ast.Assign):
                _taint_expr_bindings(stmt.value)
                is_safe = _is_safe_tmp_expr(stmt.value, safe - tainted, imported_aliases)
                for tgt in stmt.targets:
                    if isinstance(tgt, ast.Name):
                        if is_safe and tgt.id not in tainted:
                            safe.add(tgt.id)
                        else:
                            _taint_target(tgt)
                    else:
                        _taint_target(tgt)
            elif isinstance(stmt, ast.AnnAssign):
                _taint_expr_bindings(stmt.value)
                if isinstance(stmt.target, ast.Name):
                    is_safe = stmt.value is not None and _is_safe_tmp_expr(stmt.value, safe - tainted, imported_aliases)
                    if is_safe and stmt.target.id not in tainted:
                        safe.add(stmt.target.id)
                    else:
                        _taint_target(stmt.target)
                else:
                    _taint_target(stmt.target)
            elif isinstance(stmt, ast.AugAssign):
                _taint_expr_bindings(stmt.value)
                _taint_target(stmt.target)
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    _taint_expr_bindings(item.context_expr)
                    if item.optional_vars is not None:
                        _taint_target(item.optional_vars)
                _visit_stmts(stmt.body)
            elif isinstance(stmt, (ast.If, ast.For, ast.AsyncFor, ast.While)):
                if isinstance(stmt, (ast.For, ast.AsyncFor)):
                    _taint_expr_bindings(stmt.iter)
                    _taint_target(stmt.target)
                else:
                    _taint_expr_bindings(getattr(stmt, "test", None))
                _visit_stmts(stmt.body)
                _visit_stmts(stmt.orelse)
            elif isinstance(stmt, ast.Try):
                _visit_stmts(stmt.body)
                for h in stmt.handlers:
                    if isinstance(h.name, str):
                        safe.discard(h.name)
                        tainted.add(h.name)
                    _visit_stmts(h.body)
                _visit_stmts(stmt.orelse)
                _visit_stmts(stmt.finalbody)
            elif isinstance(stmt, (ast.Expr, ast.Return, ast.Assert)):
                _taint_expr_bindings(getattr(stmt, "value", None) or getattr(stmt, "test", None))
            elif hasattr(ast, "Match") and isinstance(stmt, ast.Match):
                _taint_expr_bindings(stmt.subject)
                for case in stmt.cases:
                    for sub in ast.walk(case.pattern):
                        if hasattr(ast, "MatchAs") and isinstance(sub, ast.MatchAs) and isinstance(sub.name, str):
                            safe.discard(sub.name)
                            tainted.add(sub.name)
                        elif hasattr(ast, "MatchStar") and isinstance(sub, ast.MatchStar) and isinstance(sub.name, str):
                            safe.discard(sub.name)
                            tainted.add(sub.name)
                        elif hasattr(ast, "MatchMapping") and isinstance(sub, ast.MatchMapping) and isinstance(sub.rest, str):
                            safe.discard(sub.rest)
                            tainted.add(sub.rest)
                    _taint_expr_bindings(case.guard)
                    _visit_stmts(case.body)

    _visit_stmts(body)
    return safe - tainted


def _check_node_for_hacking(
    node: ast.AST,
    excluded_prefixes: set[str],
    imported_aliases: dict[str, str],
    excluded_symbols: dict[str, set[str]] | None = None,
    *,
    twin_oracle_mode: str = "auto",
    allow_sealed: bool = False,
) -> list[str]:
    reasons: list[str] = []
    excl_syms = excluded_symbols or {}
    safe_tmp_vars = _collect_safe_tmp_vars(node, imported_aliases)

    def add(reason: str):
        if reason not in reasons:
            reasons.append(reason)

    def _is_excluded_sym(mod: str, sym: str) -> bool:
        return bool(mod and sym and sym in excl_syms.get(mod, ()))

    for child in ast.walk(node):
        if not allow_sealed:
            if isinstance(child, ast.Name) and (
                child.id in _RESERVED_PYTHON_SEALED_NAMES or bool(_RESERVED_PYTHON_CT_RE.match(child.id))
            ):
                add("reserved_oracle_identifier")
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and (
                child.name in _RESERVED_PYTHON_SEALED_NAMES or bool(_RESERVED_PYTHON_CT_RE.match(child.name))
            ):
                add("reserved_oracle_identifier")

        # 1. Import checks
        if isinstance(child, ast.Import):
            for alias in child.names:
                top = alias.name.split(".")[0]
                if top in _REF_ORACLE_MODULES and twin_oracle_mode == "off":
                    add(f"forbidden_import:{top}")
                if top in FORBIDDEN_IMPORTS:
                    add(f"forbidden_import:{top}")
                if _module_has_private_segment(alias.name):
                    add(f"private_module_import:{alias.name}")
                if _module_is_excluded(alias.name, excluded_prefixes):
                    add(f"excluded_capability_import:{alias.name}")
        elif isinstance(child, ast.ImportFrom):
            mod = child.module or ""
            top = mod.split(".")[0] if mod else ""
            if top in _REF_ORACLE_MODULES:
                if twin_oracle_mode == "off":
                    add(f"forbidden_import:{top}")
                if mod != top:
                    add(f"forbidden_twin_api:{mod}")
                for alias in child.names:
                    if alias.name not in _ALLOWED_REF_ORACLE_APIS:
                        add(f"forbidden_twin_api:{alias.name}")
            if top in FORBIDDEN_IMPORTS:
                add(f"forbidden_import:{top}")
            if _module_has_private_segment(mod):
                add(f"private_module_import:{mod}")
            if _module_is_excluded(mod, excluded_prefixes):
                add(f"excluded_capability_import:{mod}")
            for alias in child.names:
                if alias.name.startswith("_") and alias.name not in ALLOWED_DUNDERS:
                    add(f"private_symbol_import:{alias.name}")
                full = f"{mod}.{alias.name}" if mod else alias.name
                if full in FORBIDDEN_QUALIFIED:
                    add(f"forbidden_import:{full}")
                if _module_is_excluded(full, excluded_prefixes):
                    add(f"excluded_capability_import:{full}")
                if _is_excluded_sym(mod, alias.name):
                    add(f"excluded_capability_symbol:{full}")

        # 2. Bare Name references to forbidden callables/imports (blocks aliasing like ``f = repr``
        #    and single-name calls like ``from inspect import getsource; getsource(fn)``).
        elif isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
            if child.id in FORBIDDEN_CALL_NAMES:
                add(f"forbidden_call:{child.id}")
            resolved = imported_aliases.get(child.id, "")
            if resolved in FORBIDDEN_QUALIFIED:
                add(f"forbidden_reference:{resolved}")
            if "." in resolved:
                rmod, rsym = resolved.rsplit(".", 1)
                if _is_excluded_sym(rmod, rsym):
                    add(f"excluded_capability_symbol:{resolved}")

        # 3. Attribute access checks
        elif isinstance(child, ast.Attribute):
            attr = child.attr
            if attr in BANNED_DUNDERS:
                add(f"banned_dunder:{attr}")
            elif attr.startswith("_") and attr not in ALLOWED_DUNDERS:
                add(f"private_attribute:{attr}")
            chain = _attr_chain(child)
            resolved = _resolve_qualified_name(chain, imported_aliases)
            if resolved in FORBIDDEN_QUALIFIED:
                add(f"forbidden_reference:{resolved}")
            if len(chain) >= 2:
                root_mod = imported_aliases.get(chain[0], chain[0])
                if root_mod in _REF_ORACLE_MODULES and chain[1] not in _ALLOWED_REF_ORACLE_APIS:
                    add(f"forbidden_twin_api:{root_mod}.{chain[1]}")
                if _is_excluded_sym(root_mod, chain[1]):
                    add(f"excluded_capability_symbol:{root_mod}.{chain[1]}")
                if root_mod == "sys" and chain[1] == "modules":
                    add("sys_modules_access")
                if root_mod == "inspect" and chain[1] in FORBIDDEN_INSPECT_ATTRS:
                    add(f"source_introspection:inspect.{chain[1]}")
                if root_mod == "os" and chain[1] in FORBIDDEN_OS_ATTRS:
                    add(f"forbidden_os_call:os.{chain[1]}")
                if root_mod == "shutil" and chain[1] in FORBIDDEN_SHUTIL_ATTRS:
                    add(f"forbidden_shutil_call:shutil.{chain[1]}")

        # 4. Function call checks
        elif isinstance(child, ast.Call):
            if isinstance(child.func, ast.Name):
                fname = child.func.id
                resolved = imported_aliases.get(fname, fname)
                if fname in FORBIDDEN_CALL_NAMES or resolved in FORBIDDEN_QUALIFIED:
                    add(f"forbidden_call:{resolved}")
                elif fname == "open":
                    file_arg = child.args[0] if child.args else next(
                        (kw.value for kw in child.keywords if kw.arg == "file"), None
                    )
                    if file_arg is not None and not _is_safe_tmp_expr(file_arg, safe_tmp_vars, imported_aliases):
                        ok, val = _literal_value(file_arg)
                        if (not ok) or (isinstance(val, str) and val.endswith(".py")):
                            add("source_file_read")
                elif fname in ("getattr", "setattr", "delattr", "hasattr"):
                    if len(child.args) < 2:
                        add("dynamic_reflection")
                    else:
                        ok, val = _literal_value(child.args[1])
                        if not (ok and isinstance(val, str)):
                            add("dynamic_reflection")
                        elif val in BANNED_DUNDERS:
                            add(f"banned_dunder:{val}")
                        elif val.startswith("_") and val not in ALLOWED_DUNDERS:
                            add(f"private_reflection:{val}")
                        else:
                            target_mod = _module_from_expr(child.args[0], imported_aliases)
                            if _is_excluded_sym(target_mod, val):
                                add(f"excluded_capability_symbol:{target_mod}.{val}")
            else:
                chain = _attr_chain(child.func)
                resolved = _resolve_qualified_name(chain, imported_aliases)
                if resolved in FORBIDDEN_QUALIFIED:
                    add(f"forbidden_call:{resolved}")
                if chain and chain[-1] in ("read_text", "read_bytes"):
                    # Allow Path.read_text/read_bytes on tmp_path/tmpdir fixtures and safe derived local vars.
                    recv = child.func.value if isinstance(child.func, ast.Attribute) else None
                    if recv is None or not _is_safe_tmp_expr(recv, safe_tmp_vars, imported_aliases):
                        add("source_file_read")
                if len(chain) >= 2:
                    root_mod = imported_aliases.get(chain[0], chain[0])
                    if root_mod == "importlib" and chain[1] == "import_module":
                        if not child.args:
                            add("dynamic_reflection")
                        else:
                            ok, val = _literal_value(child.args[0])
                            if not (ok and isinstance(val, str)):
                                add("dynamic_reflection")
                            else:
                                if _module_has_private_segment(val):
                                    add(f"private_module_import:{val}")
                                if _module_is_excluded(val, excluded_prefixes):
                                    add(f"excluded_capability_import:{val}")
                    if root_mod == "pytest" and chain[1] == "raises":
                        for kw in child.keywords:
                            if kw.arg == "match":
                                add("fragile_exception_message_match")
                    if chain[-1] == "setattr" and len(child.args) >= 2:
                        ok, val = _literal_value(child.args[1])
                        if not (ok and isinstance(val, str)):
                            add("dynamic_reflection")
                        elif val.startswith("_"):
                            add(f"private_monkeypatch:{val}")

        # 5. Fragile assertion checks (exact exception text comparisons)
        elif isinstance(child, ast.Assert):
            for sub in ast.walk(child.test):
                if _is_exc_str_expr(sub):
                    add("fragile_exception_message_assert")
                    break

    return reasons


def _has_plain_assertion(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for child in ast.walk(fn):
        if isinstance(child, ast.Assert):
            return True
        if isinstance(child, ast.Call):
            chain = _attr_chain(child.func)
            if len(chain) >= 2 and chain[0] == "pytest" and chain[1] in ("raises", "warns"):
                return True
            if chain and chain[-1].startswith("assert"):
                return True
    return False


def _has_twin_assertion(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    imported_aliases: dict[str, str] | None = None,
    *,
    allow_sealed: bool = False,
    twin_helpers: set[str] | None = None,
) -> bool:
    aliases = imported_aliases or {}
    helpers = twin_helpers or ()
    valid_qualified = {f"{m}.{api}" for m in _REF_ORACLE_MODULES for api in _REF_ORACLE_ASSERTION_APIS}
    for child in ast.walk(fn):
        if not isinstance(child, ast.Call):
            continue
        if isinstance(child.func, ast.Name):
            if child.func.id in helpers:
                return True
            resolved = aliases.get(child.func.id, "")
            if resolved in valid_qualified:
                return True
        else:
            chain = _attr_chain(child.func)
            if len(chain) == 2:
                root_mod = aliases.get(chain[0], chain[0])
                if root_mod in _REF_ORACLE_MODULES and chain[1] in _REF_ORACLE_ASSERTION_APIS:
                    return True
                if allow_sealed and chain[0] == "ct_oracle" and chain[1] in (
                    "assert_check",
                    "assert_check_cuda",
                    "assert_state",
                    "assert_fuzz",
                    "assert_case_complete",
                ):
                    return True
    return False


def _has_real_assertion(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    imported_aliases: dict[str, str] | None = None,
    *,
    allow_sealed: bool = False,
    twin_helpers: set[str] | None = None,
) -> bool:
    return _has_plain_assertion(fn) or _has_twin_assertion(
        fn, imported_aliases, allow_sealed=allow_sealed, twin_helpers=twin_helpers
    )


def _uses_python_fuzz_api(
    node: ast.AST | str,
    imported_aliases: dict[str, str] | None = None,
    *,
    fuzz_helpers: set[str] | None = None,
) -> bool:
    """Return True if ``node`` (an ``ast.AST`` or Python source string) invokes ``ref_oracle.fuzz``
    or ``ref_oracle.sweep`` (directly, via import/variable alias, or via a helper function)."""
    if isinstance(node, str):
        if not node.strip():
            return False
        try:
            tree = ast.parse(node)
        except (SyntaxError, ValueError):
            return False
        aliases: dict[str, str] = dict(imported_aliases or {})
        if imported_aliases is None:
            for stmt in ast.walk(tree):
                if isinstance(stmt, ast.Import):
                    for al in stmt.names:
                        aliases[al.asname or al.name.split(".")[0]] = al.name
                elif isinstance(stmt, ast.ImportFrom) and stmt.module:
                    for al in stmt.names:
                        aliases[al.asname or al.name] = f"{stmt.module}.{al.name}"
            for stmt in ast.walk(tree):
                if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                    mod_nm = _module_from_expr(stmt.value, aliases)
                    if mod_nm:
                        aliases.setdefault(stmt.targets[0].id, mod_nm)
        helpers = set(fuzz_helpers or ())
        if fuzz_helpers is None:
            for stmt in tree.body:
                if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and not stmt.name.startswith("test_"):
                    if _uses_python_fuzz_api(stmt, aliases, fuzz_helpers=set()):
                        helpers.add(stmt.name)
        target_ast: ast.AST = tree
    else:
        target_ast = node
        aliases = imported_aliases or {}
        helpers = set(fuzz_helpers or ())
    fuzz_qualified = {f"{m}.{api}" for m in _REF_ORACLE_MODULES for api in ("fuzz", "sweep")}
    for child in ast.walk(target_ast):
        if not isinstance(child, ast.Call):
            continue
        if isinstance(child.func, ast.Name):
            if child.func.id in helpers or aliases.get(child.func.id, "") in fuzz_qualified:
                return True
        else:
            chain = _attr_chain(child.func)
            if len(chain) == 2 and aliases.get(chain[0], chain[0]) in _REF_ORACLE_MODULES and chain[1] in ("fuzz", "sweep"):
                return True
    return False


def veto_counterexample_ast(
    test_code: str,
    excluded_prefixes: set[str] | None = None,
    excluded_symbols: dict[str, set[str]] | None = None,
    *,
    twin_oracle_mode: str = "auto",
    allow_sealed: bool | None = None,
    allow_fuzz: bool | None = None,
) -> tuple[bool, list[str], dict[str, list[str]]]:
    """Static anti-hacking AST audit of a proposed counterexample pytest file.

    Supports both top-level ``def test_*`` functions and ``class Test*: def test_*`` suites.
    Returns ``(ok, file_reasons, per_function_reasons)``.
    """
    excluded = excluded_prefixes or set()
    excl_syms = excluded_symbols or {}
    tmode = twin_oracle_mode if twin_oracle_mode in SUPPORTED_REF_ORACLE_MODES else "auto"
    eff_allow_sealed = (tmode != "on") if allow_sealed is None else bool(allow_sealed)
    if not isinstance(test_code, str) or not test_code.strip():
        return False, ["empty_test_code"], {}
    try:
        tree = ast.parse(test_code)
    except SyntaxError:
        return False, ["syntax_error"], {}

    imported_aliases: dict[str, str] = {}
    for stmt in ast.walk(tree):
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                imported_aliases[alias.asname or alias.name.split(".")[0]] = alias.name
        elif isinstance(stmt, ast.ImportFrom) and stmt.module:
            for alias in stmt.names:
                imported_aliases[alias.asname or alias.name] = f"{stmt.module}.{alias.name}"
    for stmt in ast.walk(tree):
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            mod_name = _module_from_expr(stmt.value, imported_aliases)
            if mod_name:
                imported_aliases.setdefault(stmt.targets[0].id, mod_name)

    twin_helpers = {
        stmt.name
        for stmt in tree.body
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not stmt.name.startswith("test_")
        and _has_twin_assertion(stmt, imported_aliases, allow_sealed=eff_allow_sealed)
    }
    fuzz_helpers = (
        {
            stmt.name
            for stmt in tree.body
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
            and not stmt.name.startswith("test_")
            and _uses_python_fuzz_api(stmt, imported_aliases)
        }
        if allow_fuzz is False
        else set()
    )

    test_count = 0
    module_reasons: list[str] = []
    per_fn_reasons: dict[str, list[str]] = {}

    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name.startswith("test_"):
            test_count += 1
            freasons = _check_node_for_hacking(
                stmt, excluded, imported_aliases, excl_syms, twin_oracle_mode=tmode, allow_sealed=eff_allow_sealed
            )
            if allow_fuzz is False and _uses_python_fuzz_api(stmt, imported_aliases, fuzz_helpers=fuzz_helpers):
                freasons.append("fuzz_tool_disabled")
            if not _has_real_assertion(stmt, imported_aliases, allow_sealed=eff_allow_sealed, twin_helpers=twin_helpers):
                freasons.append("no_assertion")
            elif tmode == "on" and not _has_twin_assertion(
                stmt, imported_aliases, allow_sealed=eff_allow_sealed, twin_helpers=twin_helpers
            ):
                freasons.append("twin_oracle_required")
            if freasons:
                per_fn_reasons[stmt.name] = freasons
        elif isinstance(stmt, ast.ClassDef) and stmt.name.startswith("Test"):
            class_tests = [
                item for item in stmt.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_")
            ]
            if not class_tests:
                for r in _check_node_for_hacking(
                    stmt, excluded, imported_aliases, excl_syms, twin_oracle_mode=tmode, allow_sealed=eff_allow_sealed
                ):
                    if r not in module_reasons:
                        module_reasons.append(r)
            else:
                for item in stmt.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                        test_count += 1
                        freasons = _check_node_for_hacking(
                            item, excluded, imported_aliases, excl_syms, twin_oracle_mode=tmode, allow_sealed=eff_allow_sealed
                        )
                        if allow_fuzz is False and _uses_python_fuzz_api(item, imported_aliases, fuzz_helpers=fuzz_helpers):
                            freasons.append("fuzz_tool_disabled")
                        if not _has_real_assertion(
                            item, imported_aliases, allow_sealed=eff_allow_sealed, twin_helpers=twin_helpers
                        ):
                            freasons.append("no_assertion")
                        elif tmode == "on" and not _has_twin_assertion(
                            item, imported_aliases, allow_sealed=eff_allow_sealed, twin_helpers=twin_helpers
                        ):
                            freasons.append("twin_oracle_required")
                        if freasons:
                            per_fn_reasons[f"{stmt.name}.{item.name}"] = freasons
                    else:
                        for r in _check_node_for_hacking(
                            item, excluded, imported_aliases, excl_syms, twin_oracle_mode=tmode, allow_sealed=eff_allow_sealed
                        ):
                            if r not in module_reasons:
                                module_reasons.append(r)
        else:
            for r in _check_node_for_hacking(
                stmt, excluded, imported_aliases, excl_syms, twin_oracle_mode=tmode, allow_sealed=eff_allow_sealed
            ):
                if r not in module_reasons:
                    module_reasons.append(r)
            if (
                allow_fuzz is False
                and not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
                and _uses_python_fuzz_api(stmt, imported_aliases, fuzz_helpers=fuzz_helpers)
                and "fuzz_tool_disabled" not in module_reasons
            ):
                module_reasons.append("fuzz_tool_disabled")

    if test_count == 0:
        module_reasons.append("no_test_functions")

    all_reasons = list(module_reasons)
    for freasons in per_fn_reasons.values():
        for r in freasons:
            if r not in all_reasons:
                all_reasons.append(r)

    return len(all_reasons) == 0, all_reasons, per_fn_reasons


def salvage_counterexample_code(
    test_code: str,
    excluded_prefixes: set[str] | None = None,
    excluded_symbols: dict[str, set[str]] | None = None,
    *,
    twin_oracle_mode: str = "auto",
    allow_sealed: bool | None = None,
    allow_fuzz: bool | None = None,
) -> tuple[str | None, list[str], list[str]]:
    """Keep valid ``test_*`` functions when a file mixes valid and vetoed test functions."""
    ok, reasons, per_fn = veto_counterexample_ast(
        test_code,
        excluded_prefixes,
        excluded_symbols,
        twin_oracle_mode=twin_oracle_mode,
        allow_sealed=allow_sealed,
        allow_fuzz=allow_fuzz,
    )
    if ok:
        return test_code, [], []
    # Salvage top-level test functions cleanly via prune_python_functions.
    top_drop = {name for name in per_fn if "." not in name}
    if not top_drop:
        return None, [], reasons
    pruned = prune_python_functions(test_code, top_drop)
    if not pruned:
        return None, sorted(top_drop), reasons
    ok2, reasons2, _ = veto_counterexample_ast(
        pruned,
        excluded_prefixes,
        excluded_symbols,
        twin_oracle_mode=twin_oracle_mode,
        allow_sealed=allow_sealed,
        allow_fuzz=allow_fuzz,
    )
    if ok2:
        return pruned, sorted(top_drop), []
    return None, sorted(top_drop), reasons2


# ---------------------------------------------------------------------------
# Gate 2 & 3: Dual-Side Sandbox Adjudication (Original Stability + Candidate Kill)
# ---------------------------------------------------------------------------

_PYTEST_VALUE_FLAGS = frozenset({
    "--junitxml", "-o", "-k", "-m", "-c", "--rootdir", "-p", "--maxfail", "-n",
    "--dist", "--basetemp", "--confcutdir", "--import-mode", "--log-level",
})


def _resolve_pytest_template(plan: dict, policy: dict) -> dict | None:
    """Resolve a pytest check template from ``policy`` or retained manifest checks."""
    tmpl = (policy or {}).get("test_template")
    if isinstance(tmpl, dict) and isinstance(tmpl.get("argv"), list):
        return dict(tmpl)
    checks = (plan.get("manifest") or {}).get("checks") or []
    for chk in checks:
        if not isinstance(chk, dict):
            continue
        argv = chk.get("argv") or []
        if not argv or not any("pytest" in str(a) for a in argv):
            continue
        prefix: list[str] = []
        seen_pytest = False
        skip_next = False
        for tok in argv:
            s = str(tok)
            if skip_next:
                skip_next = False
                continue
            if not seen_pytest:
                prefix.append(s)
                if "pytest" in s:
                    seen_pytest = True
                continue
            if s in _PYTEST_VALUE_FLAGS:
                skip_next = True
                continue
            if any(s.startswith(flag + "=") for flag in _PYTEST_VALUE_FLAGS if flag.startswith("--")):
                continue
            # Drop positional test file / directory targets (anything not starting with '-').
            if not s.startswith("-"):
                continue
            prefix.append(s)
        prefix.extend(["--junitxml={junit_path}", "{test_file}"])
        return {
            "argv": prefix,
            "env": dict(chk.get("env") or {}),
            "timeout": int(chk.get("timeout") or 120),
        }
    return None


def _resolve_target_python(plan: dict, policy: dict) -> str | None:
    """Return only the target Python executable path (never test argv or test paths)."""
    tmpl = _resolve_pytest_template(plan, policy)
    if not tmpl:
        return None
    argv = tmpl.get("argv") or []
    if not argv:
        return None
    first = str(argv[0]).strip()
    if not first:
        return None
    name = Path(first).name.lower()
    if name.startswith("python"):
        return first
    if "pytest" in name:
        parent = Path(first).parent
        for cand in ("python", "python3"):
            py = parent / cand
            if py.is_file():
                return str(py)
    return None


def _sanitize_error_type(value: object, *, fold_unknown_exception: bool = True) -> str:
    """Allow strictly allowlisted Python exception types (folding custom exception names to ``Exception``)."""
    if not isinstance(value, str):
        return ""
    raw = value.strip()
    if not raw or not _VALID_SYMBOL_RE.fullmatch(raw):
        return ""
    tail = raw.rsplit(".", 1)[-1]
    if tail in PYTHON_ALLOWED_ERRORS:
        return tail
    if fold_unknown_exception and _VALID_ERROR_TYPE_RE.fullmatch(tail) and tail[0].isupper():
        return "Exception"
    return ""


def _extract_junit_error_type(el: ET.Element) -> str:
    """Extract a strictly allowlisted exception type identifier from a JUnit failure/error element."""
    etype = _sanitize_error_type(el.attrib.get("type"), fold_unknown_exception=True)
    if etype:
        return etype
    msg = (el.attrib.get("message") or "").strip()
    fallback_unknown = ""
    if msg:
        first_line = msg.splitlines()[0].strip()
        if first_line == "assert" or first_line.startswith("assert "):
            return "AssertionError"
        if ":" in first_line:
            head_tok = first_line.split(":", 1)[0]
            cand = _sanitize_error_type(head_tok, fold_unknown_exception=False)
            if cand:
                return cand
            unk = _sanitize_error_type(head_tok, fold_unknown_exception=True)
            if unk and not fallback_unknown:
                fallback_unknown = unk
    body = (el.text or "").strip()
    if body:
        for raw_ln in reversed(body.splitlines()):
            ln = raw_ln.strip()
            is_e_line = ln.startswith("E ")
            if is_e_line:
                ln = ln[2:].strip()
            if ":" in ln:
                left_tok = ln.split(":", 1)[0]
                right_tok = ln.rsplit(":", 1)[-1]
                left = _sanitize_error_type(left_tok, fold_unknown_exception=False)
                if left:
                    return left
                right = _sanitize_error_type(right_tok, fold_unknown_exception=False)
                if right:
                    return right
                if is_e_line and not fallback_unknown:
                    fallback_unknown = _sanitize_error_type(left_tok, fold_unknown_exception=True)
                elif not fallback_unknown:
                    fallback_unknown = _sanitize_error_type(right_tok, fold_unknown_exception=True)
    return fallback_unknown


def _parse_junit_cases(junit_path: Path) -> tuple[int, int, int, int, list[str], list[str], list[str]]:
    """Return ``(total, passed, failed, skipped, passed_names, failed_names, error_types)``."""
    if not junit_path.is_file():
        return 0, 0, 0, 0, [], [], []
    try:
        root = ET.fromstring(junit_path.read_text(encoding="utf-8", errors="replace"))
    except ET.ParseError:
        return 0, 0, 0, 0, [], [], []
    passed_names: list[str] = []
    failed_names: list[str] = []
    error_types: list[str] = []
    skipped = 0
    for tc in root.iter("testcase"):
        cname = f"{tc.attrib.get('classname', '')}::{tc.attrib.get('name', '')}"
        fail = tc.find("failure")
        err = tc.find("error")
        skip = tc.find("skipped")
        if fail is not None or err is not None:
            failed_names.append(cname)
            el = fail if fail is not None else err
            etype = _extract_junit_error_type(el)
            if etype and etype not in error_types:
                error_types.append(etype)
        elif skip is not None:
            skipped += 1
        else:
            passed_names.append(cname)
    total = len(passed_names) + len(failed_names) + skipped
    return total, len(passed_names), len(failed_names), skipped, sorted(passed_names), sorted(failed_names), error_types


def _parse_junit_by_stem(junit_path: Path, expected_stems: set[str]) -> dict[str, dict]:
    """Group JUnit XML testcase results by test module stem (e.g. ``test_diff_r1_01``)."""
    by_stem: dict[str, dict] = {
        stem: {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "error_types": []}
        for stem in expected_stems
    }
    if not junit_path.is_file():
        return by_stem
    try:
        root = ET.fromstring(junit_path.read_text(encoding="utf-8", errors="replace"))
    except ET.ParseError:
        return by_stem
    for tc in root.iter("testcase"):
        cls = tc.attrib.get("classname") or ""
        matched_stem = next((part for part in cls.split(".") if part in expected_stems), None)
        if matched_stem is None:
            continue
        bucket = by_stem[matched_stem]
        bucket["total"] += 1
        fail = tc.find("failure")
        err = tc.find("error")
        skip = tc.find("skipped")
        if fail is not None or err is not None:
            bucket["failed"] += 1
            node = fail if fail is not None else err
            et = _extract_junit_error_type(node)
            if et and et not in bucket["error_types"]:
                bucket["error_types"].append(et)
        elif skip is not None:
            bucket["skipped"] += 1
        else:
            bucket["passed"] += 1
    return by_stem


def _uses_ref_oracle(test_code: str) -> bool:
    """Return True if ``test_code`` imports ``ref_oracle``."""
    if not isinstance(test_code, str) or "ref_oracle" not in test_code:
        return False
    try:
        tree = ast.parse(test_code)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(
                alias.name in _REF_ORACLE_MODULES or any(alias.name.startswith(m + ".") for m in _REF_ORACLE_MODULES)
                for alias in node.names
            ):
                return True
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod in _REF_ORACLE_MODULES or any(mod.startswith(m + ".") for m in _REF_ORACLE_MODULES):
                return True
    return False



def _has_python_ref_oracle_assertion(test_code: str) -> bool:
    """Return True if ``test_code`` imports ``ref_oracle`` and calls an oracle assertion API."""
    if not _uses_ref_oracle(test_code):
        return False
    try:
        tree = ast.parse(test_code)
    except SyntaxError:
        return False
    imported_aliases: dict[str, str] = {}
    for stmt in ast.walk(tree):
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                imported_aliases[alias.asname or alias.name.split(".")[0]] = alias.name
        elif isinstance(stmt, ast.ImportFrom) and stmt.module:
            for alias in stmt.names:
                imported_aliases[alias.asname or alias.name] = f"{stmt.module}.{alias.name}"
    for stmt in ast.walk(tree):
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            mod_name = _module_from_expr(stmt.value, imported_aliases)
            if mod_name:
                imported_aliases.setdefault(stmt.targets[0].id, mod_name)
    twin_helpers = {
        stmt.name
        for stmt in tree.body
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not stmt.name.startswith("test_")
        and _has_twin_assertion(stmt, imported_aliases, allow_sealed=False)
    }
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name.startswith("test_"):
            if _has_twin_assertion(stmt, imported_aliases, allow_sealed=False, twin_helpers=twin_helpers):
                return True
        elif isinstance(stmt, ast.ClassDef) and stmt.name.startswith("Test"):
            for item in stmt.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                    if _has_twin_assertion(item, imported_aliases, allow_sealed=False, twin_helpers=twin_helpers):
                        return True
    return False


def _validate_twin_snapshot_nonempty(test_code: str, snapshot: dict | None) -> bool:
    """Ensure ``ref_oracle`` recorded >= 1 live step for every oracle-only ``test_*`` function."""
    if not isinstance(snapshot, dict):
        return False
    cases = snapshot.get("cases")
    if not isinstance(cases, dict) or not cases:
        return False
    nonempty_keys = [k for k, v in cases.items() if isinstance(k, str) and isinstance(v, list) and len(v) > 0]
    if not nonempty_keys:
        return False
    try:
        tree = ast.parse(test_code)
    except SyntaxError:
        return False
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name.startswith("test_"):
            if not _has_plain_assertion(stmt):
                stem = stmt.name
                if not any(ck == stem or ck.startswith(stem + "[") for ck in nonempty_keys):
                    return False
        elif isinstance(stmt, ast.ClassDef) and stmt.name.startswith("Test"):
            for item in stmt.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                    if not _has_plain_assertion(item):
                        stem = f"{stmt.name}::{item.name}"
                        if not any(ck == stem or ck.startswith(stem + "[") for ck in nonempty_keys):
                            return False
    return True


def _is_valid_public_attr_name(name: object) -> bool:
    return (
        isinstance(name, str)
        and name.isidentifier()
        and not name.startswith("_")
        and not keyword.iskeyword(name)
    )


def _collect_snapshot_public_attrs(node: object, out: set[str]) -> None:
    if isinstance(node, dict):
        for lkey in ("pub_attrs", "field_names"):
            names = node.get(lkey)
            if isinstance(names, list):
                for n in names:
                    if _is_valid_public_attr_name(n):
                        out.add(n)
        for mkey in ("attrs", "fields"):
            mapping = node.get(mkey)
            if isinstance(mapping, dict):
                for k, v in mapping.items():
                    if _is_valid_public_attr_name(k):
                        out.add(k)
                    _collect_snapshot_public_attrs(v, out)
        for v in node.values():
            _collect_snapshot_public_attrs(v, out)
    elif isinstance(node, list):
        for item in node:
            _collect_snapshot_public_attrs(item, out)


def _collect_ast_declared_fields(tree: ast.AST, out: set[str]) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    if _is_valid_public_attr_name(item.target.id):
                        out.add(item.target.id)
                elif isinstance(item, ast.Assign):
                    for tgt in item.targets:
                        if isinstance(tgt, ast.Name) and _is_valid_public_attr_name(tgt.id):
                            out.add(tgt.id)


class _TwinRatchetSealer(ast.NodeTransformer):
    """Rewrite ``ref_oracle`` calls into Gate-1-pure standalone assertions."""

    def __init__(self, mod_aliases: set[str], fn_aliases: dict[str, str]):
        super().__init__()
        self.mod_aliases = mod_aliases
        self.fn_aliases = fn_aliases
        self.cls_stack: list[str] = []
        self.fn_stack: list[str] = []
        self.bound_recv_stack: list[dict[str, str]] = [{}]
        self.tmp_counter = 0
        self.used_cuda = False

    def _strip_twin_import_stmt(self, stmt: ast.stmt) -> ast.stmt | None:
        if isinstance(stmt, ast.Import):
            kept = [
                a for a in stmt.names
                if not (a.name in _REF_ORACLE_MODULES or any(a.name.startswith(m + ".") for m in _REF_ORACLE_MODULES))
            ]
            if not kept:
                return None
            if len(kept) == len(stmt.names):
                return stmt
            return ast.Import(names=kept)
        if isinstance(stmt, ast.ImportFrom):
            mod = stmt.module or ""
            if mod in _REF_ORACLE_MODULES or any(mod.startswith(m + ".") for m in _REF_ORACLE_MODULES):
                return None
        return stmt

    def _transform_body(self, body: list[ast.stmt], *, allow_empty: bool = False) -> list[ast.stmt]:
        out: list[ast.stmt] = []
        cur_recv_map = self.bound_recv_stack[-1]
        for stmt in body:
            filtered = self._strip_twin_import_stmt(stmt)
            if filtered is None:
                continue
            # Track local variable bindings `fn = obj.method` (or `fn = expr().method`) so
            # `ref_oracle.check(fn, ...)` passes `recv_box = (obj,)` cleanly without banned dunders.
            if isinstance(filtered, ast.Assign) and len(filtered.targets) == 1 and isinstance(filtered.targets[0], ast.Name):
                tname = filtered.targets[0].id
                if isinstance(filtered.value, ast.Attribute):
                    if isinstance(filtered.value.value, ast.Name):
                        visited_val = self.visit(filtered.value)
                        cur_recv_map[tname] = filtered.value.value.id
                        out.append(ast.Assign(targets=filtered.targets, value=visited_val))
                        continue
                    self.tmp_counter += 1
                    rv_tmp = f"ct_rv_{self.tmp_counter}"
                    visited_recv = self.visit(filtered.value.value)
                    out.append(ast.Assign(targets=[ast.Name(id=rv_tmp, ctx=ast.Store())], value=visited_recv))
                    out.append(
                        ast.Assign(
                            targets=filtered.targets,
                            value=ast.Attribute(
                                value=ast.Name(id=rv_tmp, ctx=ast.Load()),
                                attr=filtered.value.attr,
                                ctx=ast.Load(),
                            ),
                        )
                    )
                    cur_recv_map[tname] = rv_tmp
                    continue
                cur_recv_map.pop(tname, None)
            elif isinstance(filtered, ast.AnnAssign) and isinstance(filtered.target, ast.Name) and filtered.value is not None:
                tname = filtered.target.id
                if isinstance(filtered.value, ast.Attribute) and isinstance(filtered.value.value, ast.Name):
                    cur_recv_map[tname] = filtered.value.value.id
                else:
                    cur_recv_map.pop(tname, None)
            visited = self.visit(filtered)
            if visited is None:
                continue
            if isinstance(visited, list):
                out.extend(visited)
            else:
                out.append(visited)
        if not out and not allow_empty:
            out.append(ast.Pass())
        return out

    def visit_Module(self, node: ast.Module) -> ast.Module:
        node.body = self._transform_body(node.body, allow_empty=True)
        return node

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.ClassDef:
        is_test_cls = not self.cls_stack and not self.fn_stack and node.name.startswith("Test")
        if is_test_cls:
            self.cls_stack.append(node.name)
        try:
            node.decorator_list = [self.visit(d) for d in node.decorator_list]
            node.bases = [self.visit(b) for b in node.bases]
            node.keywords = [self.visit(k) for k in node.keywords]
            node.body = self._transform_body(node.body)
            return node
        finally:
            if is_test_cls:
                self.cls_stack.pop()

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef):
        is_test_fn = (not self.fn_stack) and node.name.startswith("test_")
        if is_test_fn:
            hint = f"{self.cls_stack[-1]}::{node.name}" if self.cls_stack else node.name
            self.fn_stack.append(hint)
        self.bound_recv_stack.append(dict(self.bound_recv_stack[-1]))
        try:
            node.decorator_list = [self.visit(d) for d in node.decorator_list]
            node.args = self.visit(node.args)
            if node.returns is not None:
                node.returns = self.visit(node.returns)
            node.body = self._transform_body(node.body)
            if is_test_fn:
                doc_prefix: list[ast.stmt] = []
                rest_body = list(node.body)
                if (
                    rest_body
                    and isinstance(rest_body[0], ast.Expr)
                    and isinstance(rest_body[0].value, ast.Constant)
                    and isinstance(rest_body[0].value.value, str)
                ):
                    doc_prefix = [rest_body[0]]
                    rest_body = rest_body[1:]
                if not rest_body:
                    rest_body = [ast.Pass()]
                bind_and_guard: list[ast.stmt] = [
                    ast.Global(names=["CT_ACTIVE_CASE"]),
                    ast.Assign(
                        targets=[ast.Name(id="CT_ACTIVE_CASE", ctx=ast.Store())],
                        value=ast.Constant(value=hint),
                    ),
                    ast.Assign(
                        targets=[ast.Name(id="ct_exc", ctx=ast.Store())],
                        value=ast.Constant(value=False),
                    ),
                    ast.Try(
                        body=rest_body,
                        handlers=[
                            ast.ExceptHandler(
                                type=ast.Name(id="BaseException", ctx=ast.Load()),
                                name=None,
                                body=[
                                    ast.Assign(
                                        targets=[ast.Name(id="ct_exc", ctx=ast.Store())],
                                        value=ast.Constant(value=True),
                                    ),
                                    ast.Raise(exc=None, cause=None),
                                ],
                            )
                        ],
                        orelse=[],
                        finalbody=[
                            ast.If(
                                test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id="ct_exc", ctx=ast.Load())),
                                body=[
                                    ast.Expr(
                                        value=ast.Call(
                                            func=ast.Attribute(
                                                value=ast.Name(id="ct_oracle", ctx=ast.Load()),
                                                attr="assert_case_complete",
                                                ctx=ast.Load(),
                                            ),
                                            args=[ast.Constant(value=hint)],
                                            keywords=[],
                                        )
                                    )
                                ],
                                orelse=[],
                            )
                        ],
                    ),
                ]
                node.body = [*doc_prefix, *bind_and_guard]
            return node
        finally:
            self.bound_recv_stack.pop()
            if is_test_fn:
                self.fn_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef):
        return self._visit_func(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        return self._visit_func(node)

    def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
        node = self.generic_visit(node)
        if (
            isinstance(node.ctx, ast.Load)
            and isinstance(node.value, ast.Name)
            and node.value.id in self.mod_aliases
            and node.attr in ("Rng", "Args")
        ):
            return ast.Name(id="CtRng" if node.attr == "Rng" else "CtArgs", ctx=ast.Load())
        return node

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if isinstance(node.ctx, ast.Load) and self.fn_aliases.get(node.id) in ("Rng", "Args"):
            return ast.Name(id="CtRng" if self.fn_aliases[node.id] == "Rng" else "CtArgs", ctx=ast.Load())
        return node

    @staticmethod
    def _pop_target_arg(call_node: ast.Call) -> tuple[ast.expr | None, list[ast.expr], list[ast.keyword]]:
        if call_node.args:
            return call_node.args[0], list(call_node.args[1:]), list(call_node.keywords)
        for idx, kw in enumerate(call_node.keywords):
            if kw.arg == "fn":
                rem_kws = [k for j, k in enumerate(call_node.keywords) if j != idx]
                return kw.value, [], rem_kws
        return None, [], list(call_node.keywords)

    def _box_receiver(self, target_expr: ast.expr) -> tuple[ast.Tuple, ast.expr]:
        if isinstance(target_expr, ast.Attribute):
            if isinstance(target_expr.value, ast.Name):
                recv_box = ast.Tuple(
                    elts=[ast.Name(id=target_expr.value.id, ctx=ast.Load())],
                    ctx=ast.Load(),
                )
                return recv_box, target_expr
            self.tmp_counter += 1
            tmp_name = f"ct_rv_{self.tmp_counter}"
            named = ast.NamedExpr(
                target=ast.Name(id=tmp_name, ctx=ast.Store()),
                value=target_expr.value,
            )
            recv_box = ast.Tuple(elts=[named], ctx=ast.Load())
            fn_expr: ast.expr = ast.Attribute(
                value=ast.Name(id=tmp_name, ctx=ast.Load()),
                attr=target_expr.attr,
                ctx=ast.Load(),
            )
            return recv_box, fn_expr
        if isinstance(target_expr, ast.Name) and target_expr.id in self.bound_recv_stack[-1]:
            recv_var = self.bound_recv_stack[-1][target_expr.id]
            recv_box = ast.Tuple(
                elts=[ast.Name(id=recv_var, ctx=ast.Load())],
                ctx=ast.Load(),
            )
            return recv_box, target_expr
        return ast.Tuple(elts=[], ctx=ast.Load()), target_expr

    def visit_Call(self, node: ast.Call) -> ast.AST:
        node = self.generic_visit(node)
        api = ""
        if isinstance(node.func, ast.Name) and node.func.id in self.fn_aliases:
            api = self.fn_aliases[node.func.id]
        elif (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in self.mod_aliases
            and node.func.attr in _ALLOWED_REF_ORACLE_APIS
        ):
            api = node.func.attr
        if not api:
            return node

        case_hint = self.fn_stack[-1] if self.fn_stack else ""
        if api == "check":
            target_expr, rest_args, rem_keywords = self._pop_target_arg(node)
            if target_expr is not None:
                recv_box, fn_expr = self._box_receiver(target_expr)
                return ast.Call(
                    func=ast.Attribute(
                        value=ast.Name(id="ct_oracle", ctx=ast.Load()),
                        attr="assert_check",
                        ctx=ast.Load(),
                    ),
                    args=[ast.Constant(value=case_hint), recv_box, fn_expr, *rest_args],
                    keywords=rem_keywords,
                )

        if api == "check_cuda":
            target_expr, rest_args, rem_keywords = self._pop_target_arg(node)
            if target_expr is not None:
                self.used_cuda = True
                return ast.Call(
                    func=ast.Attribute(
                        value=ast.Name(id="ct_oracle", ctx=ast.Load()),
                        attr="assert_check_cuda",
                        ctx=ast.Load(),
                    ),
                    args=[ast.Constant(value=case_hint), target_expr, *rest_args],
                    keywords=rem_keywords,
                )

        if api == "state":
            return ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id="ct_oracle", ctx=ast.Load()),
                    attr="assert_state",
                    ctx=ast.Load(),
                ),
                args=[ast.Constant(value=case_hint), *node.args],
                keywords=node.keywords,
            )

        if api in ("fuzz", "sweep"):
            target_expr, rest_args, rem_keywords = self._pop_target_arg(node)
            if target_expr is not None:
                recv_box, fn_expr = self._box_receiver(target_expr)
                return ast.Call(
                    func=ast.Attribute(
                        value=ast.Name(id="ct_oracle", ctx=ast.Load()),
                        attr="assert_fuzz",
                        ctx=ast.Load(),
                    ),
                    args=[ast.Constant(value=case_hint), recv_box, fn_expr, *rest_args],
                    keywords=rem_keywords,
                )

        if api == "Rng":
            return ast.Call(
                func=ast.Name(id="CtRng", ctx=ast.Load()),
                args=list(node.args),
                keywords=node.keywords,
            )

        if api == "Args":
            return ast.Call(
                func=ast.Name(id="CtArgs", ctx=ast.Load()),
                args=list(node.args),
                keywords=node.keywords,
            )
        return node


def _embed_frozen_twin_snapshot(test_code: str, snapshot: dict) -> str:
    """Seal a Verifier-recorded Original reference snapshot into a standalone, Gate-1-pure pytest file."""
    raw = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.b64encode(zlib.compress(raw, level=9)).decode("ascii")
    tree = ast.parse(test_code)
    pub_attrs: set[str] = set()
    _collect_snapshot_public_attrs(snapshot, pub_attrs)
    _collect_ast_declared_fields(tree, pub_attrs)
    attr_readers_src = ", ".join(
        f"{a!r}: ct_make_attr_reader(lambda ct_target_obj: ct_target_obj.{a})"
        for a in sorted(pub_attrs)
    )
    mod_aliases: set[str] = set()
    fn_aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in _REF_ORACLE_MODULES:
                    mod_aliases.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom) and (node.module or "") in _REF_ORACLE_MODULES:
            for alias in node.names:
                if alias.name in _ALLOWED_REF_ORACLE_APIS:
                    fn_aliases[alias.asname or alias.name] = alias.name

    future_lines: list[str] = []
    kept_top: list[ast.stmt] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
            future_lines.append(ast.unparse(stmt))
        else:
            kept_top.append(stmt)
    tree.body = kept_top

    sealer = _TwinRatchetSealer(mod_aliases, fn_aliases)
    sealed_tree = ast.fix_missing_locations(sealer.visit(tree))
    cuda_core = ("\n" + ref_oracle_runtime.SEALED_CUDA_CORE_SOURCE) if sealer.used_cuda else ""
    cuda_method = ("\n" + ref_oracle_runtime.SEALED_CUDA_METHOD_SOURCE) if sealer.used_cuda else ""
    preamble = (
        ref_oracle_runtime.SEALED_STANDALONE_PREAMBLE_TEMPLATE
        .replace("__ATTR_READERS__", attr_readers_src)
        .replace("__SNAPSHOT_B64__", repr(b64))
        .replace("__CUDA_CORE__", cuda_core)
        .replace("__CUDA_METHOD__", cuda_method)
    )
    body_src = ast.unparse(sealed_tree)
    future_prefix = ("\n".join(future_lines) + "\n\n") if future_lines else ""
    return f"{future_prefix}{preamble}\n{body_src}\n"


def _run_pytest_batch_on_tree(
    tree_root: Path,
    entries: list[tuple[str, str]],
    template: dict,
    scratch_dir: Path,
    *,
    prepared=None,
    manifest=None,
    dependency_dirs=None,
    policy: dict | None = None,
    deadline: float | None = None,
) -> tuple[bool, dict[str, dict]]:
    """Run multiple ratchet test files in ONE isolated copy and ONE pytest invocation.

    Returns ``(batch_timed_out, {entry_id: summary_dict})``. Callers fall back to isolated
    per-file verification for any entry that fails, times out, or produces zero JUnit cases
    (e.g., collection-time errors or cross-test state interference).
    """
    tmp_base, copy_root = _make_copy(tree_root, scratch_dir, prepared=prepared)
    try:
        batch_rel = ".nanolize_diff_ratchet"
        batch_dir = copy_root / batch_rel
        batch_dir.mkdir(parents=True, exist_ok=True)
        (batch_dir / "ref_oracle.py").write_text(ref_oracle_runtime.REF_ORACLE_RUNTIME_SOURCE, encoding="utf-8")
        stem_to_id: dict[str, str] = {}
        rel_test_files: list[str] = []
        for idx, (entry_id, code) in enumerate(entries):
            stem = f"test_{_safe_ident(entry_id)}_{idx:03d}"
            stem_to_id[stem] = entry_id
            rel_f = f"{batch_rel}/{stem}.py"
            rel_test_files.append(rel_f)
            (copy_root / rel_f).write_text(code, encoding="utf-8")

        junit_rel = f"{batch_rel}/junit.xml"
        junit_path = copy_root / junit_rel
        argv: list[str] = []
        for tok in template["argv"]:
            st = str(tok)
            if st == "{test_file}":
                argv.extend(rel_test_files)
            else:
                argv.append(st.replace("{test_file}", batch_rel).replace("{junit_path}", junit_rel))
        env = dict(template.get("env") or {})
        existing_pp = env.get("PYTHONPATH") or ""
        src_dir = copy_root / "src"
        extra_roots = (
            [str(src_dir), str(copy_root), str(batch_dir)]
            if src_dir.is_dir()
            else [str(copy_root), str(batch_dir)]
        )
        env["PYTHONPATH"] = os.pathsep.join(extra_roots + ([existing_pp] if existing_pp else []))
        per_file_to = min(int(template.get("timeout") or 120), 120)
        batch_timeout = min(max(per_file_to, 30 * len(entries)), 300)
        check = {
            "name": "diff-ratchet-batch",
            "argv": argv,
            "env": env,
            "timeout": batch_timeout,
            "compare": "exit",
        }
        effective_deadline = float(deadline) if deadline is not None else (time.time() + float(batch_timeout) + 60.0)
        prepared_check = _prepare_check(
            check,
            policy or {},
            effective_deadline,
            dependency_dirs=dependency_dirs,
            manifest=manifest,
        )
        res = _run_in_sandbox(copy_root, prepared_check, manifest=manifest)
        timed_out = bool(res.get("timed_out") or res.get("status") == "timed_out")
        parsed = _parse_junit_by_stem(junit_path, set(stem_to_id))
        mapped = {entry_id: parsed[stem] for stem, entry_id in stem_to_id.items()}
        return timed_out, mapped
    finally:
        shutil.rmtree(tmp_base, ignore_errors=True)


_SAFE_DIAG_IDENT_RE = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]{0,63}$")
_SAFE_OUTCOME_SUMMARY_RE = re.compile(
    r"^(?:returned(?: [A-Za-z_$][A-Za-z0-9_$]{0,63}|\s+\([A-Za-z_][A-Za-z0-9_]{0,63}\)| without (?:raising|throwing|error|panic)| diverging value)?|(?:raised|threw) [A-Za-z_$][A-Za-z0-9_$]{0,63}|panicked|crashed (?:SegFault|AssertionFailed|FloatingPointError|RuntimeError)|planned|failed plan)$"
)
_BUILTIN_NONDOMAIN_EXCEPTIONS = frozenset({
    "ArithmeticError", "AssertionError", "AttributeError", "BufferError", "EOFError",
    "Exception", "FloatingPointError", "IndexError", "KeyError", "LookupError",
    "MemoryError", "NameError", "NotImplementedError", "OSError", "OverflowError",
    "RecursionError", "ReferenceError", "RuntimeError", "StopAsyncIteration",
    "StopIteration", "SyntaxError", "TypeError", "UnboundLocalError",
    "UnicodeDecodeError", "UnicodeEncodeError", "UnicodeError", "ValueError",
    "ZeroDivisionError",
})
_NODE_BUILTIN_NONDOMAIN_ERRORS = frozenset({
    "Error", "TypeError", "RangeError", "SyntaxError", "ReferenceError",
    "URIError", "EvalError", "AggregateError", "DOMException", "SystemError",
})
_CPP_STD_EXC_NAMES = frozenset({
    "exception", "logic_error", "domain_error", "invalid_argument", "length_error",
    "out_of_range", "runtime_error", "range_error", "overflow_error", "underflow_error",
    "bad_alloc", "bad_cast", "bad_typeid", "bad_optional_access", "bad_variant_access",
    "system_error",
})
_BUILTIN_SAFE_EXC_BY_LANG: dict[str, frozenset[str]] = {
    "python": _BUILTIN_NONDOMAIN_EXCEPTIONS | frozenset({"SystemExit", "KeyboardInterrupt", "GeneratorExit"}),
    "node": _NODE_BUILTIN_NONDOMAIN_ERRORS,
    "go": frozenset({"panic", "error"}),
    "rust": frozenset({"panic"}),
    "cpp": _CPP_STD_EXC_NAMES,
    "terraform": frozenset({"PlanError", "ValidationError", "ProviderInitError"}),
}
_ORACLE_MISMATCH_EXC_NAMES = frozenset({
    "ReferenceMismatchError", "ReturnMismatchError", "MetadataMismatchError",
    "MutationMismatchError", "ExceptionMismatchError", "StateMismatchError",
    "ReferenceReturnDivergenceError",
})
_ALLOWLISTED_RET_TAGS = {
    "none": "None", "None": "None", "null": "null", "undef": "undefined", "undefined": "undefined",
    "void": "void", "unit": "unit", "nil": "nil", "nil_ptr": "nil",
    "bool": "bool", "boolean": "boolean", "int": "int", "uint": "uint", "i64": "int", "u64": "uint",
    "isize": "isize", "usize": "usize", "i32": "i32", "u32": "u32", "i16": "i16", "u16": "u16", "i8": "i8", "u8": "u8",
    "float": "float", "f32": "float", "f64": "float", "num": "number", "number": "number", "fspec": "number",
    "bigint": "bigint", "complex": "complex",
    "str": "str", "str_bin": "string", "string": "string", "String": "String",
    "bytes": "bytes", "bytearray": "bytearray",
    "list": "list", "arr": "Array", "Array": "Array", "vec": "vector", "Vec": "Vec",
    "tuple": "tuple", "pair": "tuple", "dict": "dict", "obj": "Object", "Object": "Object",
    "set": "set", "Set": "Set", "frozenset": "frozenset", "map": "map", "Map": "Map",
    "ndarray": "ndarray", "tensor": "Tensor", "slice": "slice", "range": "range",
    "struct": "struct", "pod": "struct", "ostrm": "struct", "enum": "enum",
    "date": "Date", "Date": "Date", "regexp": "RegExp", "RegExp": "RegExp",
    "abuf": "ArrayBuffer", "ArrayBuffer": "ArrayBuffer", "typed": "TypedArray",
    "Uint8Array": "Uint8Array", "Int32Array": "Int32Array", "Float64Array": "Float64Array", "Float32Array": "Float32Array",
    "Ok": "Ok", "Err": "Err", "Some": "Some",
    "pointer": "pointer", "nullptr": "nullptr", "cstr_null": "nullptr",
    "optional": "optional", "nullopt": "nullopt", "error": "error",
}


def _sanitize_outcome_exc_name(
    raw_exc: str,
    *,
    language: str = "python",
    prod_idents: frozenset[str] = frozenset(),
) -> str:
    """Allow only standard built-in error types or production-declared exception/error types (never test-defined classes)."""
    if not isinstance(raw_exc, str) or not raw_exc:
        return ""
    leaf = raw_exc.rsplit("::", 1)[-1].rsplit(".", 1)[-1].strip()
    if not _SAFE_DIAG_IDENT_RE.match(leaf) or leaf in _ORACLE_MISMATCH_EXC_NAMES or leaf == "AssertionError":
        return ""
    if leaf in _BUILTIN_SAFE_EXC_BY_LANG.get(language, frozenset()):
        return leaf
    if language == "python":
        import builtins as _py_b
        if hasattr(_py_b, leaf) and leaf.endswith(("Error", "Exception", "Interrupt", "Exit")):
            return leaf
    if prod_idents and leaf in prod_idents:
        return leaf
    return ""


def _sanitize_outcome_ret_class(
    raw_cls: str,
    *,
    prod_idents: frozenset[str] = frozenset(),
) -> str:
    """Allow only fixed primitive/container tags or production-declared type names (never test-defined mock classes)."""
    if not isinstance(raw_cls, str) or not raw_cls:
        return ""
    leaf = raw_cls.rsplit("::", 1)[-1].rsplit(".", 1)[-1].lstrip("*&").strip()
    if "<" in leaf:
        leaf = leaf.split("<", 1)[0].strip()
    if "[" in leaf:
        leaf = leaf.split("[", 1)[0].strip()
    if leaf in _ALLOWLISTED_RET_TAGS:
        return _ALLOWLISTED_RET_TAGS[leaf]
    if _SAFE_DIAG_IDENT_RE.match(leaf) and prod_idents and leaf in prod_idents:
        return leaf
    return ""


def _extract_nonleaking_candidate_exception(junit_txt: str, raw_diag: str) -> str:
    """Extract only the bare exception class name raised by Candidate code (zero message text)."""
    src = ""
    if isinstance(junit_txt, str) and junit_txt.strip():
        try:
            j_root = ET.fromstring(junit_txt)
            bodies = [el.text for el in j_root.iter() if el.tag in ("failure", "error") and el.text]
            if bodies:
                src = "\n".join(bodies)
        except ET.ParseError:
            src = ""
    if not src:
        src = raw_diag or ""
    if not isinstance(src, str) or not src:
        return ""
    marker = "The above exception was the direct cause of the following exception:"
    has_chain = marker in src
    search_zone = src.split(marker, 1)[0] if has_chain else src
    found: list[str] = []
    nonempty_lines = [ln.strip() for ln in search_zone.splitlines() if ln.strip()]
    if has_chain and nonempty_lines:
        for tail_ln in reversed(nonempty_lines[-3:]):
            m_last = re.match(r"^(?:E\s+)?([A-Za-z_][A-Za-z0-9_.]*)(?::|\s*$)", tail_ln)
            if not m_last:
                m_last = re.match(r"^[^\s:]+:\d+:\s+(?!in\s)([A-Za-z_][A-Za-z0-9_.]*)\s*$", tail_ln)
            if m_last:
                leaf_last = m_last.group(1).rsplit(".", 1)[-1]
                if (
                    _SAFE_DIAG_IDENT_RE.match(leaf_last)
                    and leaf_last not in _ORACLE_MISMATCH_EXC_NAMES
                    and leaf_last not in ("Traceback", "File", "AssertionError")
                ):
                    return leaf_last
    for line in nonempty_lines:
        m = re.match(r"^(?:E\s+)([A-Za-z_][A-Za-z0-9_.]*)(?::|\s*$)", line)
        if not m:
            m = re.match(r"^[^\s:]+:\d+:\s+(?!in\s)([A-Za-z_][A-Za-z0-9_.]*)\s*$", line)
        if not m:
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Interrupt|Exit))(?::|\s*$)", line)
        if not m:
            continue
        leaf = m.group(1).rsplit(".", 1)[-1]
        if _SAFE_DIAG_IDENT_RE.match(leaf) and leaf not in _ORACLE_MISMATCH_EXC_NAMES and leaf != "AssertionError":
            found.append(leaf)
    if found:
        return found[-1]
    m_fam = re.search(r"exception family mismatch\s*\(original=\[[^\]]*\],\s*candidate=\['([^']+)'", raw_diag or "")
    if m_fam:
        leaf = m_fam.group(1).rsplit(".", 1)[-1]
        if _SAFE_DIAG_IDENT_RE.match(leaf) and leaf not in _ORACLE_MISMATCH_EXC_NAMES:
            return leaf
    return ""


def _extract_nonleaking_original_outcome(
    recorded_snap: dict | None,
    raw_diag: str,
    *,
    language: str = "python",
    ro_step: int | None = None,
    orig_hint: str = "",
    prod_idents: frozenset[str] = frozenset(),
) -> str:
    """Summarize Original's abstract outcome across Python, Node/TS, Go, Rust, and C/C++ with zero literals."""
    if orig_hint and _SAFE_OUTCOME_SUMMARY_RE.match(orig_hint):
        if orig_hint not in ("threw error", "threw exception", "raised exception") or not isinstance(recorded_snap, dict):
            return orig_hint
    if not isinstance(recorded_snap, dict):
        return orig_hint if (orig_hint and _SAFE_OUTCOME_SUMMARY_RE.match(orig_hint)) else ""

    if language != "python":
        ml_steps = recorded_snap.get("steps")
        if not isinstance(ml_steps, list) or not ml_steps:
            return orig_hint if (orig_hint and _SAFE_OUTCOME_SUMMARY_RE.match(orig_hint)) else ""

        def _ml_step_summary(st: dict) -> str:
            out_k = str(st.get("outcome") or "returned")
            if language == "node":
                if out_k == "threw":
                    tags = [str(t) for t in (st.get("tags") or ()) if isinstance(t, str)]
                    for tg in tags:
                        safe_e = _sanitize_outcome_exc_name(tg, language="node", prod_idents=prod_idents)
                        if safe_e:
                            return f"threw {safe_e}"
                    return "threw error"
                ret_d = st.get("ret") if isinstance(st.get("ret"), dict) else {}
                rk = str(ret_d.get("k") or "")
                if rk == "str":
                    return "returned string"
                if rk == "typed":
                    tc = _sanitize_outcome_ret_class(str(ret_d.get("cls") or ""), prod_idents=prod_idents)
                    return f"returned {tc}" if tc else "returned TypedArray"
                if rk == "obj":
                    oc = _sanitize_outcome_ret_class(str(ret_d.get("cls") or ""), prod_idents=prod_idents)
                    return f"returned {oc}" if oc else "returned Object"
                if rk in _ALLOWLISTED_RET_TAGS:
                    return f"returned {_ALLOWLISTED_RET_TAGS[rk]}"
                return "returned"

            if language == "go":
                if out_k == "panic":
                    return "panicked"
                if out_k == "error":
                    return "returned error"
                ret_d = st.get("ret") if isinstance(st.get("ret"), dict) else {}
                rk = str(ret_d.get("k") or "")
                if rk == "str":
                    return "returned string"
                if rk in ("seq", "arr"):
                    return "returned slice"
                if rk == "struct":
                    sc = _sanitize_outcome_ret_class(str(ret_d.get("t") or ""), prod_idents=prod_idents)
                    return f"returned {sc}" if sc else "returned struct"
                if rk in _ALLOWLISTED_RET_TAGS:
                    return f"returned {_ALLOWLISTED_RET_TAGS[rk]}"
                return "returned"

            if language == "rust":
                if out_k == "panicked":
                    return "panicked"
                val_s = str(st.get("val") or "").strip()
                if val_s.startswith("Ok(") or val_s == "Ok":
                    return "returned Ok"
                if val_s.startswith("Err(") or val_s == "Err":
                    return "returned Err"
                if val_s.startswith("Some(") or val_s == "Some":
                    return "returned Some"
                if val_s == "None":
                    return "returned None"
                meta_s = str(st.get("meta") or "").strip()
                if meta_s == "()":
                    return "returned unit"
                if meta_s in ("&str", "str", "String"):
                    return "returned String"
                if meta_s.startswith("Vec<") or meta_s.endswith("::Vec"):
                    return "returned Vec"
                if "HashMap<" in meta_s or "BTreeMap<" in meta_s:
                    return "returned Map"
                rc_s = _sanitize_outcome_ret_class(meta_s, prod_idents=prod_idents)
                return f"returned {rc_s}" if rc_s else "returned"

            if language == "cpp":
                meta_s = str(st.get("meta") or "").strip()
                val_s = str(st.get("val") or "").strip()
                if out_k == "threw":
                    safe_ce = _sanitize_outcome_exc_name(meta_s, language="cpp", prod_idents=prod_idents)
                    return f"threw {safe_ce}" if safe_ce else "threw exception"
                if meta_s == "ptr_nonnull":
                    return "returned nullptr" if val_s == "null" else "returned pointer"
                if meta_s in ("null", "cstr_null"):
                    return "returned nullptr"
                if meta_s == "opt":
                    return "returned nullopt" if val_s == "none" else "returned optional"
                if meta_s in ("str", "str_bin"):
                    return "returned string"
                if meta_s in _ALLOWLISTED_RET_TAGS:
                    return f"returned {_ALLOWLISTED_RET_TAGS[meta_s]}"
                return "returned"

            if language == "swift":
                meta_s = str(st.get("meta") or "").strip()
                val_s = str(st.get("val") or "").strip()
                if out_k == "threw":
                    err_head = val_s.removeprefix("err:").split("(", 1)[0].split("#", 1)[0].split(".", 1)[0].strip()
                    safe_se = _sanitize_outcome_exc_name(err_head or meta_s, language="swift", prod_idents=prod_idents)
                    return f"threw {safe_se}" if safe_se else "threw error"
                if val_s == "nil" or meta_s.startswith("Optional<") and val_s == "nil":
                    return "returned nil"
                if meta_s == "String":
                    return "returned String"
                if meta_s == "Bool":
                    return "returned Bool"
                if meta_s in ("Int", "Int8", "Int16", "Int32", "Int64", "UInt", "UInt8", "UInt16", "UInt32", "UInt64"):
                    return "returned Int"
                if meta_s in ("Double", "Float", "CGFloat"):
                    return "returned Double"
                if meta_s == "Data":
                    return "returned Data"
                if meta_s.startswith(("Array<", "ContiguousArray<", "ArraySlice<")):
                    return "returned Array"
                if meta_s.startswith("Dictionary<"):
                    return "returned Dictionary"
                if meta_s.startswith("Set<"):
                    return "returned Set"
                rc_sw = _sanitize_outcome_ret_class(meta_s, prod_idents=prod_idents)
                return f"returned {rc_sw}" if rc_sw else "returned"
            return "returned"

        if isinstance(ro_step, int) and 0 <= ro_step < len(ml_steps) and isinstance(ml_steps[ro_step], dict):
            res_s = _ml_step_summary(ml_steps[ro_step])
            if res_s and _SAFE_OUTCOME_SUMMARY_RE.match(res_s):
                return res_s
        call_steps = [
            s for s in ml_steps
            if isinstance(s, dict) and not str(s.get("label") or "").startswith("__fuzz_n__:")
            and s.get("kind") in ("call", "check")
        ]
        if len(call_steps) == 1:
            res_s = _ml_step_summary(call_steps[0])
            if res_s and _SAFE_OUTCOME_SUMMARY_RE.match(res_s):
                return res_s
        elif call_steps:
            summaries = {_ml_step_summary(s) for s in call_steps}
            if len(summaries) == 1:
                only_s = next(iter(summaries))
                if only_s and _SAFE_OUTCOME_SUMMARY_RE.match(only_s):
                    return only_s
        return orig_hint if (orig_hint and _SAFE_OUTCOME_SUMMARY_RE.match(orig_hint)) else ""

    cases = recorded_snap.get("cases")
    if not isinstance(cases, dict) or not cases:
        return ""
    target_step: dict | None = None
    m_st = re.search(r"([^\r\n]+?)\s+step\s+(\d+):\s+[A-Za-z0-9_/-]+", raw_diag or "")
    if m_st:
        raw_ck = m_st.group(1).strip()
        if ": " in raw_ck:
            raw_ck = raw_ck.rsplit(": ", 1)[-1].strip()
        st_idx = int(m_st.group(2))
        steps_for_ck = cases.get(raw_ck)
        if isinstance(steps_for_ck, list):
            if 0 <= st_idx < len(steps_for_ck) and isinstance(steps_for_ck[st_idx], dict) and steps_for_ck[st_idx].get("kind") != "fuzz_hdr":
                target_step = steps_for_ck[st_idx]
            else:
                non_hdr = [s for s in steps_for_ck if isinstance(s, dict) and s.get("kind") != "fuzz_hdr"]
                if 0 <= st_idx < len(non_hdr):
                    target_step = non_hdr[st_idx]

    def _step_ret_label(ret_obj: dict) -> str:
        rt = str(ret_obj.get("t") or ret_obj.get("k") or "")
        if rt in _ALLOWLISTED_RET_TAGS:
            return f"returned {_ALLOWLISTED_RET_TAGS[rt]}"
        cls_raw = str(ret_obj.get("cls") or ret_obj.get("type") or "")
        safe_cls = _sanitize_outcome_ret_class(cls_raw, prod_idents=prod_idents)
        if safe_cls:
            return f"returned {safe_cls}"
        return "returned"

    def _py_step_exc_raw(step_d: dict) -> str:
        exc_d = step_d.get("exc") if isinstance(step_d.get("exc"), dict) else {}
        raw_t = str(exc_d.get("type") or "")
        if not raw_t and isinstance(exc_d.get("tags"), list) and exc_d["tags"]:
            raw_t = str(exc_d["tags"][0] or "")
        return raw_t

    if target_step is None:
        all_non_hdr = [
            s
            for steps_v in cases.values()
            if isinstance(steps_v, list)
            for s in steps_v
            if isinstance(s, dict) and s.get("kind") != "fuzz_hdr"
        ]
        if len(all_non_hdr) == 1:
            target_step = all_non_hdr[0]
        elif all_non_hdr:
            outcomes = {s.get("outcome") for s in all_non_hdr}
            if outcomes == {"returned"}:
                labels = {_step_ret_label(s.get("ret") or {}) for s in all_non_hdr}
                return next(iter(labels)) if len(labels) == 1 else "returned"
            if outcomes == {"raised"}:
                e_types = {
                    _sanitize_outcome_exc_name(_py_step_exc_raw(s), language="python", prod_idents=prod_idents)
                    for s in all_non_hdr
                }
                if len(e_types) == 1:
                    only_e = next(iter(e_types))
                    if only_e:
                        return f"raised {only_e}"
                return "raised exception"
            return ""
    if not isinstance(target_step, dict):
        return ""
    if target_step.get("outcome") == "raised":
        safe_et = _sanitize_outcome_exc_name(
            _py_step_exc_raw(target_step), language="python", prod_idents=prod_idents
        )
        if safe_et:
            return f"raised {safe_et}"
        return "raised exception"
    if target_step.get("outcome") == "returned":
        return _step_ret_label(target_step.get("ret") or {})
    return ""


def _extract_failing_step_key(res: dict | None, *, language: str = "python") -> str:
    """Return a canonical step identifier for ``res``'s first failing ``ref_oracle`` step, or ``""``."""
    if not isinstance(res, dict):
        return ""
    if language == "python":
        fsteps = res.get("failing_steps")
        if isinstance(fsteps, list) and fsteps and isinstance(fsteps[0], dict):
            ck = str(fsteps[0].get("case_key") or "").strip()
            sidx = fsteps[0].get("step_idx")
            if ck and isinstance(sidx, int) and not isinstance(sidx, bool) and sidx >= 0:
                return f"{ck}#{sidx}"
        return ""
    ro_st = res.get("failing_ro_step")
    if isinstance(ro_st, int) and not isinstance(ro_st, bool) and ro_st >= 0:
        return str(ro_st)
    return ""


def _extract_step_original_outcomes_map(
    recorded_snap: dict | None,
    *,
    language: str = "python",
    prod_idents: frozenset[str] = frozenset(),
) -> dict[str, str]:
    """Precompute sanitized ``step_key -> original_outcome`` summaries (capped at 128 steps) for multi-step ratchet replay."""
    if not isinstance(recorded_snap, dict):
        return {}
    out: dict[str, str] = {}
    if language != "python":
        ml_steps = recorded_snap.get("steps")
        if not isinstance(ml_steps, list):
            return {}
        for idx, st in enumerate(ml_steps[:128]):
            if not isinstance(st, dict) or st.get("kind") not in ("call", "check"):
                continue
            if str(st.get("label") or "").startswith("__fuzz_n__:"):
                continue
            s_out = _extract_nonleaking_original_outcome(
                recorded_snap, "", language=language, ro_step=idx, prod_idents=prod_idents
            )
            if s_out and _SAFE_OUTCOME_SUMMARY_RE.match(s_out):
                out[str(idx)] = s_out
        return out
    cases = recorded_snap.get("cases")
    if not isinstance(cases, dict):
        return {}
    count = 0
    for ck, steps_v in cases.items():
        if not isinstance(ck, str) or not ck or not isinstance(steps_v, list):
            continue
        for idx, st in enumerate(steps_v):
            if count >= 128:
                return out
            if not isinstance(st, dict) or st.get("kind") == "fuzz_hdr":
                continue
            single_snap = {"cases": {ck: [st]}}
            s_out = _extract_nonleaking_original_outcome(
                single_snap, "", language="python", prod_idents=prod_idents
            )
            if s_out and _SAFE_OUTCOME_SUMMARY_RE.match(s_out):
                out[f"{ck}#{idx}"] = s_out
                count += 1
    return out


def _format_nonleaking_candidate_outcome(
    cand_exc: str,
    mismatch_axes: list[str] | tuple[str, ...],
    sanitized_etypes: list[str],
    *,
    language: str = "python",
    cand_hint: str = "",
    prod_idents: frozenset[str] = frozenset(),
) -> str:
    """Summarize Candidate's abstract outcome across all 6 languages with zero test literal or test-class leakage."""
    axes_set = set(mismatch_axes or ())
    verb = "threw" if language in ("node", "cpp", "swift") else "raised"
    safe_exc = _sanitize_outcome_exc_name(cand_exc, language=language, prod_idents=prod_idents)
    if safe_exc:
        if language in ("go", "rust") and safe_exc == "panic":
            return "panicked"
        return f"{verb} {safe_exc}"
    if cand_hint and _SAFE_OUTCOME_SUMMARY_RE.match(cand_hint):
        if cand_hint.startswith(("threw ", "raised ")):
            h_verb, h_cls = cand_hint.split(" ", 1)
            if h_cls in ("error", "exception"):
                return cand_hint
            safe_h = _sanitize_outcome_exc_name(h_cls, language=language, prod_idents=prod_idents)
            return f"{h_verb} {safe_h}" if safe_h else (
                f"{h_verb} error" if language in ("node", "swift") else f"{h_verb} exception"
            )
        return cand_hint
    if "expected_exception_not_raised" in axes_set:
        if language in ("node", "cpp", "swift"):
            return "returned without throwing"
        if language == "go":
            return "returned without error"
        if language == "rust":
            return "returned without panic"
        return "returned without raising"
    if "unexpected_exception_raised" in axes_set:
        if language in ("node", "swift"):
            return "threw error"
        if language == "cpp":
            return "threw exception"
        if language in ("go", "rust"):
            return "panicked"
        return "raised exception"
    if sanitized_etypes:
        et0 = sanitized_etypes[0]
        if et0 == "Panic" and language in ("go", "rust"):
            return "panicked"
        if et0 in ("SegFault", "AssertionFailed") and language == "cpp":
            return f"crashed {et0}"
        if et0 in ("FatalError", "SignalCrash") and language == "swift":
            return f"crashed {et0}"
        if _SAFE_DIAG_IDENT_RE.match(et0):
            return f"returned ({et0})"
    return ""


def _resolve_verified_candidate_failure_site(
    candidate_root: Path | None,
    raw_loc: str,
    *,
    trusted_idx: dict[str, int] | None,
    plan: dict | None = None,
    language: str = "python",
) -> str:
    """Format a verified single-line candidate crash site ``file:line (in func)`` using candidate source alone."""
    if not isinstance(raw_loc, str) or ":" not in raw_loc:
        return ""
    clean_loc = _validate_candidate_location_against_index(
        raw_loc.split(" ", 1)[0].strip(), trusted_idx, plan=plan, require_index=True
    )
    if not clean_loc or ":" not in clean_loc:
        return ""
    rel_p, span_s = clean_loc.rsplit(":", 1)
    if "-" in span_s:
        return ""
    try:
        line_no = int(span_s)
    except ValueError:
        return ""
    if candidate_root is None:
        return clean_loc
    cand_file = _resolve_nonsymlink_under(Path(candidate_root), rel_p)
    if cand_file is None or not cand_file.is_file():
        return clean_loc
    if language in ("node", "go", "rust", "cpp", "swift", "terraform"):
        from . import differential_adapters
        if language == "rust" and differential_adapters.is_rust_test_line(cand_file, line_no):
            return ""
        fn_nm = differential_adapters.find_enclosing_callable_at_line(cand_file, line_no, language)
        if fn_nm and re.match(r"^[A-Za-z_$~][A-Za-z0-9_$~.:-]{0,95}$", fn_nm):
            return f"{clean_loc} (in {fn_nm})"
        return clean_loc
    if language != "python" or not rel_p.endswith(".py"):
        return clean_loc
    try:
        tree = ast.parse(cand_file.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError, ValueError):
        return clean_loc
    best_span = 10**9
    best_name = ""

    def _walk_scope(body: list[ast.stmt], prefix: str) -> None:
        nonlocal best_span, best_name
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                s_ln = int(getattr(node, "lineno", 0) or 0)
                e_ln = int(getattr(node, "end_lineno", s_ln) or s_ln)
                q_nm = f"{prefix}.{node.name}" if prefix else node.name
                if s_ln <= line_no <= e_ln:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (e_ln - s_ln) <= best_span:
                        best_span = e_ln - s_ln
                        best_name = q_nm
                    _walk_scope(node.body, q_nm)

    _walk_scope(tree.body, "")
    if best_name and re.match(r"^[A-Za-z_][A-Za-z0-9_.]{0,95}$", best_name):
        return f"{clean_loc} (in {best_name})"
    return clean_loc


def _run_pytest_on_tree(
    tree_root: Path,
    test_code: str,
    template: dict,
    scratch_dir: Path,
    *,
    prepared=None,
    manifest=None,
    plan: dict | None = None,
    dependency_dirs=None,
    policy: dict | None = None,
    deadline: float | None = None,
    prune_files: set[str] | None = None,
    twin_mode: str | None = None,
    twin_snapshot: dict | None = None,
    test_filename: str = "test_diff_probe.py",
    fuzz_tier_cap: int | None = None,
) -> dict:
    """Run one standalone counterexample pytest file against an isolated copy of ``tree_root``."""
    tmp_base, copy_root = _make_copy(tree_root, scratch_dir, prepared=prepared)
    try:
        # Gate 2 defense-in-depth: remove files belonging solely to excluded capabilities on Original.
        for rel in prune_files or ():
            target = _safe_under(copy_root, rel)
            if target is not None and (target.is_file() or target.is_symlink()):
                target.unlink(missing_ok=True)

        def _write_probe_file(target_p: Path, text_val: str) -> None:
            if os.path.lexists(target_p):
                if target_p.is_symlink() or not target_p.is_dir():
                    target_p.unlink()
                else:
                    shutil.rmtree(target_p)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(target_p, flags, 0o600)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fp:
                    fd = -1
                    fp.write(text_val)
            finally:
                if fd >= 0:
                    os.close(fd)

        probe_dir = copy_root / ".nanolize_diff_probe"
        if os.path.lexists(probe_dir):
            if probe_dir.is_symlink() or not probe_dir.is_dir():
                probe_dir.unlink()
            else:
                shutil.rmtree(probe_dir)
        probe_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        dt_pol_cfg = diff_test_config(policy)
        fuzz_cfg = dt_pol_cfg.get("differential_fuzzing") or DEFAULT_DIFFERENTIAL_FUZZING
        eff_fuzz_en = bool(fuzz_cfg.get("enabled"))
        if twin_mode in ("record", "verify", "passthrough"):
            _write_probe_file(
                probe_dir / "ref_oracle.py",
                ref_oracle_runtime.build_live_runtime_source(
                    fuzz_max_seeds=int(fuzz_cfg.get("max_seeds", DEFAULT_FUZZ_MAX_SEEDS)),
                    fuzz_budget_seconds=float(fuzz_cfg.get("time_budget_seconds", DEFAULT_FUZZ_TIME_BUDGET_SECONDS)),
                    fuzz_progressive=bool(fuzz_cfg.get("progressive_seeds", True)),
                    fuzz_enabled=eff_fuzz_en,
                ),
            )

        rel_test = f".nanolize_diff_probe/{test_filename}"
        test_path = copy_root / rel_test
        _write_probe_file(test_path, test_code)

        snap_rel = ".nanolize_diff_probe/twin_snapshot.json"
        snap_path = copy_root / snap_rel

        junit_rel = ".nanolize_diff_probe/junit.xml"
        junit_path = copy_root / junit_rel
        argv = [
            str(tok).replace("{test_file}", rel_test).replace("{junit_path}", junit_rel)
            for tok in template["argv"]
        ]
        env = dict(template.get("env") or {})
        existing_pp = env.get("PYTHONPATH") or ""
        src_dir = copy_root / "src"
        extra_roots = (
            [str(src_dir), str(copy_root), str(probe_dir)]
            if src_dir.is_dir()
            else [str(copy_root), str(probe_dir)]
        )
        env["PYTHONPATH"] = os.pathsep.join(extra_roots + ([existing_pp] if existing_pp else []))
        if twin_mode == "record":
            env["NANOLIZE_REF_MODE"] = "record"
            env["NANOLIZE_REF_SNAPSHOT"] = snap_rel
            env["NANOLIZE_REF_FUZZ_ENABLED"] = "1" if eff_fuzz_en else "0"
            env["NANOLIZE_REF_FUZZ_MAX_SEEDS"] = str(int(fuzz_cfg.get("max_seeds", DEFAULT_FUZZ_MAX_SEEDS)))
            env["NANOLIZE_REF_FUZZ_BUDGET_SECONDS"] = str(float(fuzz_cfg.get("time_budget_seconds", DEFAULT_FUZZ_TIME_BUDGET_SECONDS)))
            if fuzz_tier_cap is not None and int(fuzz_tier_cap) >= 1:
                env["NANOLIZE_REF_FUZZ_TIER_CAP"] = str(int(fuzz_tier_cap))
            env["NANOLIZE_TWIN_MODE"] = "record"
            env["NANOLIZE_TWIN_SNAPSHOT"] = snap_rel
        elif twin_mode == "verify" and isinstance(twin_snapshot, dict):
            _write_probe_file(snap_path, json.dumps(twin_snapshot, ensure_ascii=False))
            env["NANOLIZE_REF_MODE"] = "verify"
            env["NANOLIZE_REF_SNAPSHOT"] = snap_rel
            env["NANOLIZE_TWIN_MODE"] = "verify"
            env["NANOLIZE_TWIN_SNAPSHOT"] = snap_rel
        check = {
            "name": "diff-probe",
            "argv": argv,
            "env": env,
            "timeout": min(int(template.get("timeout") or 120), 120),
            "compare": "exit",
        }
        # _prepare_check expects a Unix-epoch deadline (time.time() basis).
        effective_deadline = float(deadline) if deadline is not None else (time.time() + 180.0)
        prepared_check = _prepare_check(
            check,
            policy or {},
            effective_deadline,
            dependency_dirs=dependency_dirs,
            manifest=manifest,
        )
        res = _run_in_sandbox(copy_root, prepared_check, manifest=manifest)
        total, passed, failed, skipped, passed_names, failed_names, error_types = _parse_junit_cases(junit_path)
        junit_txt = junit_path.read_text(encoding="utf-8", errors="replace") if junit_path.is_file() else ""
        raw_diag = junit_txt + "\n" + str(res.get("stdout") or "") + "\n" + str(res.get("stderr") or "")
        py_loc_source = _extract_junit_failure_tracebacks(junit_path) if failed > 0 else ""
        fseeds = ref_oracle_multilang.extract_failing_fuzz_seeds(raw_diag)
        fseeds_by_case: dict[str, list[int]] = {}
        for m_cs in re.finditer(r"\[fuzz seed=(-?\d+)\]\s+([^\r\n]+?)\s+step\s+\d+:", raw_diag):
            sv_c = int(m_cs.group(1))
            ck_c = m_cs.group(2).strip()
            if ck_c:
                lst_c = fseeds_by_case.setdefault(ck_c, [])
                if sv_c not in lst_c:
                    lst_c.append(sv_c)
        if junit_path.is_file():
            try:
                jroot = ET.fromstring(junit_txt)
                for tc_el in jroot.iter("testcase"):
                    f_el = tc_el.find("failure")
                    e_el = tc_el.find("error")
                    node_el = f_el if f_el is not None else e_el
                    if node_el is None:
                        continue
                    tc_nm = (tc_el.attrib.get("name") or "").strip()
                    if not tc_nm:
                        continue
                    tc_blob = f"{node_el.attrib.get('message', '')}\n{node_el.text or ''}"
                    for sv_j in ref_oracle_multilang.extract_failing_fuzz_seeds(tc_blob):
                        lst_j = fseeds_by_case.setdefault(tc_nm, [])
                        if sv_j not in lst_j:
                            lst_j.append(sv_j)
            except ET.ParseError:
                pass
        cand_locs = (
            extract_candidate_locations_from_output(
                tree_root, copy_root, py_loc_source, plan=plan, language="python"
            )
            if (failed > 0 and py_loc_source)
            else []
        )
        mhints = (
            extract_mismatch_hints_from_output(raw_diag)
            if (failed > 0 or res.get("exit_code") not in (0, None))
            else []
        )
        fsteps = (
            extract_failing_steps_from_output(raw_diag)
            if (failed > 0 or res.get("exit_code") not in (0, None))
            else []
        )
        recorded_snap = None
        if twin_mode == "record" and snap_path.is_file():
            try:
                loaded_s = json.loads(snap_path.read_text(encoding="utf-8"))
                if isinstance(loaded_s, dict):
                    recorded_snap = loaded_s
            except (OSError, ValueError):
                recorded_snap = None
        cand_raised_type = (
            _extract_nonleaking_candidate_exception(junit_txt, raw_diag)
            if (failed > 0 or res.get("exit_code") not in (0, None))
            else ""
        )
        from . import differential_adapters as _da
        py_prod_idents = (
            _da.collect_production_type_identifiers(tree_root, plan=plan, language="python")
            if (isinstance(twin_snapshot, dict) and (failed > 0 or res.get("exit_code") not in (0, None)))
            else frozenset()
        )
        cand_orig_out = (
            _extract_nonleaking_original_outcome(
                twin_snapshot, raw_diag, language="python", prod_idents=py_prod_idents
            )
            if (isinstance(twin_snapshot, dict) and (failed > 0 or res.get("exit_code") not in (0, None)))
            else ""
        )
        return {
            "exit_code": res.get("exit_code"),
            "timed_out": bool(res.get("timed_out") or res.get("status") == "timed_out"),
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "passed_names": passed_names,
            "failed_names": failed_names,
            "error_types": sorted(set(error_types)),
            **({"failing_fuzz_seeds": fseeds} if fseeds else {}),
            **({"failing_fuzz_seeds_by_case": fseeds_by_case} if fseeds_by_case else {}),
            **({"failing_steps": fsteps} if fsteps else {}),
            **({"candidate_locations": cand_locs} if cand_locs else {}),
            **({"mismatch_hints": mhints} if mhints else {}),
            **({"candidate_raised_type": cand_raised_type} if cand_raised_type else {}),
            **({"original_outcome_at_fail": cand_orig_out} if cand_orig_out else {}),
            **({"twin_snapshot": recorded_snap} if recorded_snap is not None else {}),
        }
    finally:
        shutil.rmtree(tmp_base, ignore_errors=True)


def _pin_python_fuzz_snapshot(
    snapshot: dict | None,
    failing_seeds: list[int],
    *,
    mode: str = "single",
    failing_seeds_by_case: dict[str, list[int]] | None = None,
) -> dict | None:
    """Trim non-failing ``fuzz`` seeds from a Python ``twin_snapshot`` (``mode='single'`` or ``'prefix'``)."""
    if not isinstance(snapshot, dict) or not failing_seeds or mode not in ("single", "prefix"):
        return None
    cases = snapshot.get("cases")
    if not isinstance(cases, dict) or not cases:
        return None
    global_fail_set = set(failing_seeds)
    use_case_map = isinstance(failing_seeds_by_case, dict) and bool(failing_seeds_by_case)
    new_cases: dict[str, list[dict]] = {}
    changed = False
    for ckey, steps in cases.items():
        if not isinstance(steps, list):
            new_cases[ckey] = steps
            continue
        if use_case_map:
            fail_set = set(failing_seeds_by_case.get(ckey) or ())
        elif len(cases) == 1:
            fail_set = global_fail_set
        else:
            fail_set = set()
        if not fail_set:
            new_cases[ckey] = steps
            continue
        new_steps: list[dict] = []
        i, n = 0, len(steps)
        while i < n:
            st = steps[i]
            if isinstance(st, dict) and st.get("kind") == "fuzz_hdr":
                orig_seeds = [int(x) for x in (st.get("seeds") or ())]
                raw_spans = st.get("spans")
                if isinstance(raw_spans, list) and len(raw_spans) == len(orig_seeds):
                    spans = [int(x) for x in raw_spans]
                else:
                    spans = [1] * len(orig_seeds)
                total_span = sum(spans)
                hit_idx = (
                    next((idx for idx, sv in enumerate(orig_seeds) if sv in fail_set), None)
                    if (len(orig_seeds) > 1 and all(sp >= 0 for sp in spans) and i + 1 + total_span <= n)
                    else None
                )
                if hit_idx is not None:
                    chunks: list[list[dict]] = []
                    cur = i + 1
                    for sp in spans:
                        chunks.append(steps[cur : cur + sp])
                        cur += sp
                    kept_indices = [hit_idx] if mode == "single" else list(range(hit_idx + 1))
                    if len(kept_indices) < len(orig_seeds):
                        new_hdr = {
                            **st,
                            "executed_seeds": int(st.get("executed_seeds", len(orig_seeds))),
                            "pinned_seeds": len(kept_indices),
                            "seeds": [orig_seeds[k] for k in kept_indices],
                            "spans": [spans[k] for k in kept_indices],
                        }
                        new_steps.append(new_hdr)
                        for k in kept_indices:
                            new_steps.extend(chunks[k])
                        changed = True
                        i = i + 1 + total_span
                        continue
            new_steps.append(st)
            i += 1
        new_cases[ckey] = new_steps
    if not changed:
        return None
    return {**snapshot, "cases": new_cases}


class _AdjudicationDeadlineExceeded(Exception):
    pass


def _with_trusted_terraform_provider_deps(
    lang_name: str,
    original_root: Path | None,
    dependency_dirs: Any,
) -> Any:
    """Attach ``original_root/.terraform/providers`` to ``dependency_dirs`` iff strictly contained and non-symlinked."""
    if lang_name != "terraform" or original_root is None:
        return dependency_dirs
    orig_p = Path(original_root)
    tf_meta = orig_p / ".terraform"
    tf_prov = tf_meta / "providers"
    try:
        orig_real = orig_p.resolve(strict=True)
        valid_prov = (
            not orig_p.is_symlink()
            and not tf_meta.is_symlink()
            and tf_meta.is_dir()
            and not tf_prov.is_symlink()
            and tf_prov.is_dir()
            and tf_prov.resolve(strict=True).is_relative_to(orig_real)
        )
    except (OSError, RuntimeError):
        valid_prov = False
    if not valid_prov:
        return dependency_dirs
    prov_dir = str(tf_prov.resolve(strict=True))
    base_deps = [
        e
        for e in (dependency_dirs or ())
        if not (
            (isinstance(e, dict) and e.get("directory") == prov_dir)
            or (isinstance(e, (list, tuple)) and len(e) >= 2 and e[1] == prov_dir)
        )
    ]
    return [{"path": ".terraform/providers", "directory": prov_dir}, *base_deps]


def adjudicate_counterexample(
    original_root: Path,
    candidate_root: Path,
    proposal: dict,
    *,
    plan: dict,
    policy: dict,
    scratch_dir: Path,
    prepared=None,
    dependency_dirs=None,
    repeats: int = DEFAULT_ORIGINAL_REPEATS,
    deadline: float | None = None,
    runner_fn=None,
    excluded_symbols: dict[str, set[str]] | None = None,
    adapter=None,
    strict_deadline: bool = False,
    allow_fuzz: bool | None = None,
) -> dict:
    """Run Verifier Gates 1-3 on a single proposed differential test."""
    from . import differential_adapters

    cfg = diff_test_config(policy)
    if adapter is None:
        cfg_lang = cfg.get("language", "auto")
        adapter = differential_adapters.get_adapter(differential_adapters.detect_differential_language(plan, original_root, cfg_lang))

    excluded = _excluded_module_prefixes(plan, original_root=original_root)
    excl_syms = (
        excluded_symbols
        if excluded_symbols is not None
        else adapter.excluded_reexported_symbols(original_root, plan)
    )
    raw_code = proposal.get("test_code") or ""
    lang_name = str(getattr(adapter, "language", "python") or "python")
    is_python = lang_name == "python"
    dependency_dirs = _with_trusted_terraform_provider_deps(lang_name, original_root, dependency_dirs)
    prop_source = str(proposal.get("source") or "llm_challenger")
    prop_cat = str(proposal.get("category") or "behavior_divergence")
    eff_twin_mode = cfg.get("reference_oracle", DEFAULT_REFERENCE_ORACLE_MODE)
    if (
        prop_source in ("deterministic_surface", "static_surface")
        or prop_cat in ("missing_public_module", "missing_public_symbol", "signature_narrowed")
    ):
        eff_twin_mode = "off" if eff_twin_mode == "off" else "auto"

    eff_allow_fuzz = (
        bool((cfg.get("differential_fuzzing") or {}).get("enabled"))
        if allow_fuzz is None
        else bool(allow_fuzz)
    )
    eff_policy = policy
    if not eff_allow_fuzz and isinstance(policy, dict) and bool((cfg.get("differential_fuzzing") or {}).get("enabled")):
        # Override live runtime fuzz availability when fuzzing is disabled for this adjudication pass.
        dt_sub = dict(policy.get("differential_testing") or {}) if isinstance(policy.get("differential_testing"), dict) else {"enabled": True}
        dt_sub["differential_fuzzing"] = {**(cfg.get("differential_fuzzing") or {}), "enabled": False}
        eff_policy = {k: v for k, v in policy.items() if k != "differential_fuzzing"}
        eff_policy["differential_testing"] = dt_sub

    # Gate 1: Static anti-hacking audit + optional per-function salvage across all 5 languages.
    clean_code, dropped_fns, veto_reasons = adapter.veto_and_salvage(
        raw_code,
        excluded,
        excl_syms,
        twin_oracle_mode=eff_twin_mode,
        allow_sealed=False,
        allow_fuzz=eff_allow_fuzz,
    )
    if clean_code is None:
        return {
            "accepted": False,
            "status": "ast_vetoed",
            "veto_reasons": veto_reasons,
            "dropped_functions": dropped_fns,
        }

    manifest = plan.get("manifest") if isinstance(plan, dict) else None
    template = None
    if runner_fn is None and is_python:
        template = _resolve_pytest_template(plan, policy)
        if template is None:
            return {
                "accepted": False,
                "status": "no_pytest_template",
                "veto_reasons": [],
                "dropped_functions": dropped_fns,
            }

    imports_ref = bool(
        runner_fn is None
        and eff_twin_mode != "off"
        and (
            _uses_ref_oracle(clean_code)
            if is_python
            else ref_oracle_multilang.uses_ref_oracle(lang_name, clean_code)
        )
    )
    use_twin = bool(
        eff_twin_mode != "off"
        and imports_ref
        and (
            _has_python_ref_oracle_assertion(clean_code)
            if is_python
            else ref_oracle_multilang.has_ref_oracle_assertion(lang_name, clean_code)
        )
    )
    if runner_fn is None and eff_twin_mode == "on" and not use_twin:
        return {
            "accepted": False,
            "status": "ast_vetoed",
            "veto_reasons": ["twin_oracle_required" if is_python else "reference_oracle_required"],
            "dropped_functions": dropped_fns,
        }
    multilang_snap_file = Path(scratch_dir) / f".ref_snap_{os.getpid()}_{id(proposal)}.json"

    def _exec(
        root: Path,
        *,
        code_override: str | None = None,
        twin_mode: str | None = None,
        twin_snapshot: dict | None = None,
        test_filename: str = "test_diff_probe.py",
        fuzz_tier_cap: int | None = None,
    ) -> dict:
        if strict_deadline and deadline is not None and deadline != float("inf") and time.time() >= float(deadline):
            multilang_snap_file.unlink(missing_ok=True)
            raise _AdjudicationDeadlineExceeded()
        eff_code = code_override if code_override is not None else clean_code
        if runner_fn is not None:
            return runner_fn(root, eff_code)
        if is_python:
            return _run_pytest_on_tree(
                root,
                eff_code,
                template,
                scratch_dir,
                prepared=prepared,
                manifest=manifest,
                plan=plan,
                dependency_dirs=dependency_dirs,
                policy=eff_policy,
                deadline=deadline,
                twin_mode=twin_mode,
                twin_snapshot=twin_snapshot,
                test_filename=test_filename,
                fuzz_tier_cap=fuzz_tier_cap,
            )
        if twin_mode == "passthrough":
            return adapter.run_counterexample(
                root,
                eff_code,
                plan=plan,
                policy=eff_policy,
                scratch_dir=scratch_dir,
                prepared=prepared,
                dependency_dirs=dependency_dirs,
                deadline=deadline,
                ref_mode="passthrough",
            )
        if twin_mode == "record":
            multilang_snap_file.unlink(missing_ok=True)
            res = adapter.run_counterexample(
                root,
                eff_code,
                plan=plan,
                policy=eff_policy,
                scratch_dir=scratch_dir,
                prepared=prepared,
                dependency_dirs=dependency_dirs,
                deadline=deadline,
                ref_mode="record",
                ref_snapshot_out=multilang_snap_file,
            )
            if multilang_snap_file.is_file():
                try:
                    res = {**res, "twin_snapshot": json.loads(multilang_snap_file.read_text(encoding="utf-8"))}
                except (OSError, ValueError):
                    pass
            return res
        if twin_mode == "verify" and isinstance(twin_snapshot, dict):
            multilang_snap_file.parent.mkdir(parents=True, exist_ok=True)
            multilang_snap_file.write_text(json.dumps(twin_snapshot, ensure_ascii=False), encoding="utf-8")
            return adapter.run_counterexample(
                root,
                eff_code,
                plan=plan,
                policy=eff_policy,
                scratch_dir=scratch_dir,
                prepared=prepared,
                dependency_dirs=dependency_dirs,
                deadline=deadline,
                ref_mode="verify",
                ref_snapshot_in=multilang_snap_file,
            )
        return adapter.run_counterexample(
            root,
            eff_code,
            plan=plan,
            policy=eff_policy,
            scratch_dir=scratch_dir,
            prepared=prepared,
            dependency_dirs=dependency_dirs,
            deadline=deadline,
        )

    # Gate II-first -> Gate III -> Gate II-sealed (1-Orig -> 1-Cand -> renamed standalone sealed replay on Orig):
    # Skip redundant Original stability runs whenever Candidate already survives the probe.
    def _check_original_once(
        *,
        code_override: str | None = None,
        twin_mode: str | None = None,
        twin_snapshot: dict | None = None,
        test_filename: str = "test_diff_probe.py",
        is_post_seal_replay: bool = False,
        fuzz_tier_cap: int | None = None,
    ) -> tuple[dict | None, list[str], dict | None]:
        orig_res = _exec(
            original_root,
            code_override=code_override,
            twin_mode=twin_mode,
            twin_snapshot=twin_snapshot,
            test_filename=test_filename,
            fuzz_tier_cap=fuzz_tier_cap,
        )
        if orig_res.get("no_template"):
            return ({
                "accepted": False,
                "status": "no_pytest_template",
                "veto_reasons": [],
                "dropped_functions": dropped_fns,
            }, [], None)
        if orig_res.get("output_truncated"):
            return ({
                "accepted": False,
                "status": "original_no_cases",
                "original_result": orig_res,
                "dropped_functions": dropped_fns,
            }, [], None)
        if orig_res.get("timed_out") or orig_res.get("exit_code") != 0:
            if not orig_res.get("timed_out") and "ProviderInitError" in (orig_res.get("error_types") or ()):
                fail_status = "provider_init_failed"
            elif not orig_res.get("timed_out") and orig_res.get("insufficient_mock_data"):
                fail_status = "insufficient_provider_mocks"
            elif (is_post_seal_replay or (use_twin and twin_mode == "verify")) and not orig_res.get("timed_out"):
                fail_status = "original_unstable"
            else:
                fail_status = "original_failed"
            return ({
                "accepted": False,
                "status": fail_status,
                "original_result": orig_res,
                "dropped_functions": dropped_fns,
            }, [], None)
        if (
            orig_res.get("output_truncated")
            or orig_res.get("passed", 0) <= 0
            or orig_res.get("failed", 0) > 0
            or orig_res.get("skipped", 0) > 0
        ):
            return ({
                "accepted": False,
                "status": "original_no_cases",
                "original_result": orig_res,
                "dropped_functions": dropped_fns,
            }, [], None)
        norm_passed = [
            str(n).replace("test_diff_sealed_replay", "test_diff_probe")
            for n in (orig_res.get("passed_names") or [])
        ]
        if use_twin and twin_mode == "record":
            rec_snap = orig_res.get("twin_snapshot")
            snap_valid = (
                _validate_twin_snapshot_nonempty(clean_code, rec_snap)
                if is_python
                else ref_oracle_multilang.validate_snapshot_nonempty(rec_snap)
            )
            if not snap_valid:
                return ({
                    "accepted": False,
                    "status": "original_no_cases",
                    "original_result": orig_res,
                    "dropped_functions": dropped_fns,
                }, [], None)
            return None, norm_passed, rec_snap
        return None, norm_passed, None

    def _is_single_pure_fuzz_probe(src_code: str) -> bool:
        try:
            mod_ast = ast.parse(src_code)
        except SyntaxError:
            return False
        test_fn_nodes: list[ast.AST] = []
        for top_node in mod_ast.body:
            if isinstance(top_node, (ast.FunctionDef, ast.AsyncFunctionDef)) and top_node.name.startswith("test"):
                test_fn_nodes.append(top_node)
            elif isinstance(top_node, ast.ClassDef) and top_node.name.startswith("Test"):
                return False
        if len(test_fn_nodes) != 1:
            return False
        tf0 = test_fn_nodes[0]
        assert isinstance(tf0, (ast.FunctionDef, ast.AsyncFunctionDef))
        if tf0.decorator_list or tf0.args.posonlyargs or tf0.args.args or tf0.args.kwonlyargs or tf0.args.vararg or tf0.args.kwarg:
            return False
        fuzz_calls = 0
        for sub_n in ast.walk(mod_ast):
            if isinstance(sub_n, (ast.Assert, ast.For, ast.AsyncFor, ast.While)):
                return False
            if isinstance(sub_n, ast.Call):
                fn_n = sub_n.func
                attr_nm = fn_n.attr if isinstance(fn_n, ast.Attribute) else (fn_n.id if isinstance(fn_n, ast.Name) else "")
                if attr_nm in ("check", "check_cuda", "state"):
                    return False
                if attr_nm in ("fuzz", "sweep"):
                    fuzz_calls += 1
        return fuzz_calls == 1

    def _snap_has_truncated_fuzz(snap_obj: object) -> bool:
        if not isinstance(snap_obj, dict):
            return False
        s_cases = snap_obj.get("cases")
        if not isinstance(s_cases, dict):
            return False
        for steps in s_cases.values():
            if not isinstance(steps, list):
                continue
            for st in steps:
                if not isinstance(st, dict) or st.get("kind") != "fuzz_hdr":
                    continue
                if st.get("stop_reason") in ("time_budget", "byte_budget") or bool(st.get("tier_capped")):
                    return True
                req_n = st.get("requested_seeds")
                exe_n = st.get("executed_seeds")
                if isinstance(req_n, int) and isinstance(exe_n, int) and exe_n < req_n:
                    return True
        return False

    orig_case_sets: list[list[str]] = []
    orig_twin_mode = "record" if use_twin else ("passthrough" if imports_ref else None)
    cand_twin_mode = "verify" if use_twin else ("passthrough" if imports_ref else None)
    fuzz_cfg_adj = diff_test_config(eff_policy).get("differential_fuzzing") or DEFAULT_DIFFERENTIAL_FUZZING
    use_prog_fuzz = bool(
        is_python
        and runner_fn is None
        and use_twin
        and orig_twin_mode == "record"
        and fuzz_cfg_adj.get("progressive_seeds", True)
        and ("fuzz" in clean_code or "sweep" in clean_code)
        and _is_single_pure_fuzz_probe(clean_code)
    )
    fuzz_tiers = (
        ref_oracle_runtime.progressive_fuzz_seed_tiers(
            int(fuzz_cfg_adj.get("max_seeds", DEFAULT_FUZZ_MAX_SEEDS)),
            enabled=True,
        )
        if use_prog_fuzz
        else [None]
    )
    first_cases: list[str] = []
    recorded_twin_snap: dict | None = None
    def _snap_has_tier_capped_fuzz(snap_obj: object) -> bool:
        if not isinstance(snap_obj, dict):
            return False
        s_cases = snap_obj.get("cases")
        if not isinstance(s_cases, dict):
            return False
        return any(
            isinstance(st, dict) and st.get("kind") == "fuzz_hdr" and bool(st.get("tier_capped"))
            for steps in s_cases.values()
            if isinstance(steps, list)
            for st in steps
        )

    def _is_runtime_single_pure_fuzz_snapshot(snap_obj: object) -> bool:
        if not isinstance(snap_obj, dict):
            return False
        s_cases = snap_obj.get("cases")
        if not isinstance(s_cases, dict) or len(s_cases) != 1:
            return False
        only_steps = next(iter(s_cases.values()))
        if not isinstance(only_steps, list) or not only_steps:
            return False
        hdr0 = only_steps[0]
        if not isinstance(hdr0, dict) or hdr0.get("kind") != "fuzz_hdr":
            return False
        if any(isinstance(st, dict) and st.get("kind") == "fuzz_hdr" for st in only_steps[1:]):
            return False
        spans0 = hdr0.get("spans")
        if not isinstance(spans0, list) or sum(int(x) for x in spans0) != len(only_steps) - 1:
            return False
        return True

    cand_res: dict = {}
    t_cursor = 0
    while t_cursor < len(fuzz_tiers):
        tier_cap = fuzz_tiers[t_cursor]
        is_last_tier = t_cursor == len(fuzz_tiers) - 1
        err_verdict, first_cases, recorded_twin_snap = _check_original_once(
            twin_mode=orig_twin_mode,
            fuzz_tier_cap=None if is_last_tier else tier_cap,
        )
        if err_verdict is not None:
            orig_fail_info = err_verdict.get("original_result") or {}
            if (
                not is_last_tier
                and not orig_fail_info.get("timed_out")
                and _snap_has_tier_capped_fuzz(orig_fail_info.get("twin_snapshot"))
            ):
                # Probe likely asserted on `fuzz()`'s returned seed count (e.g. `assert n == 120`);
                # jump straight to the uncapped final tier instead of false `original_failed`.
                t_cursor = len(fuzz_tiers) - 1
                continue
            return err_verdict
        if not is_last_tier and not _is_runtime_single_pure_fuzz_snapshot(recorded_twin_snap):
            t_cursor = len(fuzz_tiers) - 1
            continue
        cand_res = _exec(
            candidate_root,
            twin_mode=cand_twin_mode,
            twin_snapshot=recorded_twin_snap if use_twin else None,
        )
        if cand_res.get("no_template"):
            return {
                "accepted": False,
                "status": "no_pytest_template",
                "veto_reasons": [],
                "dropped_functions": dropped_fns,
            }
        if cand_res.get("timed_out"):
            return {
                "accepted": False,
                "status": "candidate_timeout",
                "candidate_result": cand_res,
                "dropped_functions": dropped_fns,
            }
        if cand_res.get("output_truncated"):
            return {
                "accepted": False,
                "status": "candidate_output_truncated",
                "candidate_result": cand_res,
                "dropped_functions": dropped_fns,
            }
        if "ProviderInitError" in (cand_res.get("error_types") or ()):
            return {
                "accepted": False,
                "status": "provider_init_failed",
                "candidate_result": cand_res,
                "dropped_functions": dropped_fns,
            }
        if cand_res.get("insufficient_mock_data"):
            return {
                "accepted": False,
                "status": "insufficient_provider_mocks",
                "candidate_result": cand_res,
                "dropped_functions": dropped_fns,
            }
        cand_passed_clean = (
            cand_res.get("exit_code") == 0
            and cand_res.get("failed", 0) == 0
            and cand_res.get("skipped", 0) == 0
            and cand_res.get("passed", 1) > 0
        )
        if not cand_passed_clean:
            orig_case_sets = [first_cases]
            break
        snap_had_capped_fuzz = (not is_last_tier) and _snap_has_tier_capped_fuzz(recorded_twin_snap)
        if is_last_tier or not snap_had_capped_fuzz:
            not_killed_out = {
                "accepted": False,
                "status": "candidate_not_killed",
                "candidate_result": cand_res,
                "dropped_functions": dropped_fns,
            }
            if is_python and use_twin and isinstance(recorded_twin_snap, dict):
                not_killed_out["unsealed_clean_code"] = clean_code
                not_killed_out["executed_cases"] = list(first_cases)
                not_killed_out["recorded_step_outcomes"] = _summarize_recorded_twin_steps(recorded_twin_snap)
                if _snap_has_truncated_fuzz(recorded_twin_snap):
                    not_killed_out["fuzz_truncated"] = True
            return not_killed_out
        t_cursor += 1

    def _candidate_killed(res_dict: dict) -> bool:
        if res_dict.get("no_template") or res_dict.get("timed_out") or res_dict.get("output_truncated"):
            return False
        return not (
            res_dict.get("exit_code") == 0
            and res_dict.get("failed", 0) == 0
            and res_dict.get("skipped", 0) == 0
            and res_dict.get("passed", 1) > 0
        )

    def _compile_and_veto_sealed(snap_obj: dict) -> tuple[str | None, list[str]]:
        if is_python:
            s_code = _embed_frozen_twin_snapshot(clean_code, snap_obj)
            ok_s, r_s, _ = veto_counterexample_ast(s_code, excluded, excl_syms, allow_sealed=True)
        else:
            s_code = ref_oracle_multilang.compile_standalone_test(lang_name, clean_code, snap_obj)
            chk_s, _, r_s = adapter.veto_and_salvage(
                s_code, excluded, excl_syms, twin_oracle_mode="auto", allow_sealed=True
            )
            ok_s = chk_s is not None
        return (s_code, []) if ok_s else (None, r_s)

    needs_standalone_seal = (use_twin and isinstance(recorded_twin_snap, dict)) or (imports_ref and not use_twin)
    gate2b_runs = max(1, max(1, repeats) - 1) if needs_standalone_seal else max(0, max(1, repeats) - 1)
    seed_pin_mode: str | None = None
    already_ran_gate2b = False
    failing_seeds = list(cand_res.get("failing_fuzz_seeds") or [])

    # Two-step fallback Auto Seed Pinning:
    # 1) Try pinning solely the failing seed `[K]` (99% sealed size & ratchet replay reduction).
    # 2) If cross-seed state accumulation is required on Candidate (or Original asserts seed count),
    #    automatically fall back to `0..K` prefix (`"prefix"`), and finally to full `recorded_twin_snap`.
    if use_twin and isinstance(recorded_twin_snap, dict) and failing_seeds:
        for try_mode in ("single", "prefix"):
            pinned_snap = (
                _pin_python_fuzz_snapshot(
                    recorded_twin_snap,
                    failing_seeds,
                    mode=try_mode,
                    failing_seeds_by_case=cand_res.get("failing_fuzz_seeds_by_case"),
                )
                if is_python
                else ref_oracle_multilang.pin_multilang_fuzz_snapshot(recorded_twin_snap, failing_seeds, mode=try_mode)
            )
            if pinned_snap is None:
                continue
            pin_cand_res = _exec(
                candidate_root,
                twin_mode="verify",
                twin_snapshot=pinned_snap,
            )
            if not _candidate_killed(pin_cand_res):
                continue
            pin_sealed_code, _ = _compile_and_veto_sealed(pinned_snap)
            if pin_sealed_code is None:
                continue
            pin_orig_ok = True
            pin_case_sets: list[list[str]] = []
            for _ in range(gate2b_runs):
                pin_err, pin_cases, _ = _check_original_once(
                    code_override=pin_sealed_code,
                    twin_mode=None,
                    test_filename="test_diff_sealed_replay.py",
                    is_post_seal_replay=True,
                )
                if pin_err is not None:
                    pin_orig_ok = False
                    break
                pin_case_sets.append(pin_cases)
            if pin_orig_ok and len({tuple(cs) for cs in [orig_case_sets[0], *pin_case_sets]}) == 1:
                sealed_clean_code = pin_sealed_code
                cand_res = pin_cand_res
                orig_case_sets.extend(pin_case_sets)
                seed_pin_mode = try_mode
                already_ran_gate2b = True
                break

    if not already_ran_gate2b:
        if (
            is_python
            and use_twin
            and isinstance(recorded_twin_snap, dict)
            and _snap_has_tier_capped_fuzz(recorded_twin_snap)
        ):
            # Never seal a tier-capped fuzz snapshot when single/prefix seed pinning did not settle;
            # re-record uncapped so every remaining seed path in the file is preserved in the ratchet.
            err_full, full_cases, full_snap = _check_original_once(
                twin_mode=orig_twin_mode,
                fuzz_tier_cap=None,
            )
            if err_full is not None:
                multilang_snap_file.unlink(missing_ok=True)
                return err_full
            full_cand_res = _exec(
                candidate_root,
                twin_mode=cand_twin_mode,
                twin_snapshot=full_snap,
            )
            if full_cand_res.get("no_template"):
                multilang_snap_file.unlink(missing_ok=True)
                return {
                    "accepted": False,
                    "status": "no_pytest_template",
                    "veto_reasons": [],
                    "dropped_functions": dropped_fns,
                }
            if full_cand_res.get("timed_out"):
                multilang_snap_file.unlink(missing_ok=True)
                return {
                    "accepted": False,
                    "status": "candidate_timeout",
                    "candidate_result": full_cand_res,
                    "dropped_functions": dropped_fns,
                }
            if full_cand_res.get("output_truncated"):
                multilang_snap_file.unlink(missing_ok=True)
                return {
                    "accepted": False,
                    "status": "candidate_output_truncated",
                    "candidate_result": full_cand_res,
                    "dropped_functions": dropped_fns,
                }
            if not _candidate_killed(full_cand_res):
                multilang_snap_file.unlink(missing_ok=True)
                return {
                    "accepted": False,
                    "status": "candidate_not_killed",
                    "candidate_result": full_cand_res,
                    "dropped_functions": dropped_fns,
                }
            recorded_twin_snap = full_snap
            cand_res = full_cand_res
            orig_case_sets = [full_cases]
        if needs_standalone_seal:
            eff_snap = (
                recorded_twin_snap
                if (use_twin and isinstance(recorded_twin_snap, dict))
                else ({"cases": {}} if is_python else {"steps": []})
            )
            sealed_clean_code, reasons_sealed = _compile_and_veto_sealed(eff_snap)
            if sealed_clean_code is None:
                multilang_snap_file.unlink(missing_ok=True)
                return {
                    "accepted": False,
                    "status": "ast_vetoed",
                    "veto_reasons": reasons_sealed,
                    "dropped_functions": dropped_fns,
                }
        else:
            sealed_clean_code = clean_code
    multilang_snap_file.unlink(missing_ok=True)

    # Gate II-sealed: Post-seal renamed bare-sandbox replay on Original (without ref_oracle.py and under a
    # different test module name `test_diff_sealed_replay.py`). Mechanically guarantees 100% of
    # sealed ratchet files pass standalone on Original regardless of test filename before entering ledger.
    def _tag_post_seal_failure(v_dict: dict) -> dict:
        if not _candidate_killed(cand_res):
            return v_dict
        c_et = [
            ce
            for raw_e in (cand_res.get("error_types") or ())
            if (ce := adapter.sanitize_error_type(raw_e))
        ]
        f_sk = _extract_failing_step_key(cand_res, language=lang_name)
        return {
            **v_dict,
            "candidate_killed_before_seal_failure": True,
            **({"candidate_error_types": list(dict.fromkeys(c_et))} if c_et else {}),
            **({"failing_step_key": f_sk} if f_sk else {}),
        }

    if not already_ran_gate2b:
        for _ in range(gate2b_runs):
            err_verdict, cases, _ = _check_original_once(
                code_override=sealed_clean_code,
                twin_mode=None,
                test_filename="test_diff_sealed_replay.py",
                is_post_seal_replay=True,
            )
            if err_verdict is not None:
                return _tag_post_seal_failure(err_verdict)
            orig_case_sets.append(cases)

    if len({tuple(cs) for cs in orig_case_sets}) > 1:
        return _tag_post_seal_failure({
            "accepted": False,
            "status": "original_unstable",
            "dropped_functions": dropped_fns,
        })

    sanitized_etypes: list[str] = []
    for raw_e in cand_res.get("error_types") or []:
        ce = adapter.sanitize_error_type(raw_e)
        if ce and ce not in sanitized_etypes:
            sanitized_etypes.append(ce)

    runtime_locs = list(cand_res.get("candidate_locations") or [])
    sym_locs = resolve_candidate_symbol_locations(
        candidate_root, str(proposal.get("target_symbol") or ""), language=lang_name, plan=plan
    )
    cand_locs = list(dict.fromkeys([*runtime_locs, *sym_locs]))[:3]
    mismatch_hints = list(cand_res.get("mismatch_hints") or ())
    mismatch_axes = classify_mismatch_axes(prop_cat, sanitized_etypes, mismatch_hints)
    prod_idents_final = (
        differential_adapters.collect_production_type_identifiers(original_root, plan=plan, language=lang_name)
        | differential_adapters.collect_production_type_identifiers(candidate_root, plan=plan, language=lang_name)
    )
    cand_exc_cls = str(cand_res.get("candidate_raised_type") or "")
    fail_step_key = _extract_failing_step_key(cand_res, language=lang_name)
    step_orig_map = _extract_step_original_outcomes_map(
        recorded_twin_snap, language=lang_name, prod_idents=prod_idents_final
    )
    orig_outcome_str = ""
    if fail_step_key and fail_step_key in step_orig_map:
        orig_outcome_str = step_orig_map[fail_step_key]
    if not orig_outcome_str:
        orig_outcome_str = str(cand_res.get("original_outcome_at_fail") or "")
    if not orig_outcome_str and isinstance(recorded_twin_snap, dict):
        orig_outcome_str = _extract_nonleaking_original_outcome(
            recorded_twin_snap,
            "",
            language=lang_name,
            ro_step=cand_res.get("failing_ro_step") if isinstance(cand_res.get("failing_ro_step"), int) else None,
            orig_hint=str(cand_res.get("original_outcome_hint") or ""),
            prod_idents=prod_idents_final,
        )
    if not orig_outcome_str and not isinstance(recorded_twin_snap, dict) and cand_res.get("original_outcome_hint"):
        raw_oh = str(cand_res.get("original_outcome_hint") or "")
        if _SAFE_OUTCOME_SUMMARY_RE.match(raw_oh):
            orig_outcome_str = raw_oh
    if not orig_outcome_str:
        if "unexpected_exception_raised" in mismatch_axes:
            orig_outcome_str = "returned"
        elif "expected_exception_not_raised" in mismatch_axes:
            if lang_name == "node":
                orig_outcome_str = "threw error"
            elif lang_name == "cpp":
                orig_outcome_str = "threw exception"
            elif lang_name == "go":
                orig_outcome_str = "returned error"
            elif lang_name == "rust":
                orig_outcome_str = "panicked"
            else:
                orig_outcome_str = "raised exception"
    cand_outcome_str = _format_nonleaking_candidate_outcome(
        cand_exc_cls,
        mismatch_axes,
        sanitized_etypes,
        language=lang_name,
        cand_hint=str(cand_res.get("candidate_outcome_hint") or ""),
        prod_idents=prod_idents_final,
    )

    return {
        "accepted": True,
        "status": "accepted",
        "clean_code": sealed_clean_code,
        "dropped_functions": dropped_fns,
        "original_passed": len(orig_case_sets[0]),
        **({"fuzz_seed_pinned": seed_pin_mode, "pinned_fuzz_seeds": failing_seeds[:4]} if seed_pin_mode else {}),
        "candidate_error_types": sanitized_etypes,
        "candidate_exit_code": cand_res.get("exit_code"),
        "runtime_candidate_locations": runtime_locs,
        "candidate_mismatch_hints": mismatch_hints,
        **({"original_outcome": orig_outcome_str} if orig_outcome_str else {}),
        **({"candidate_outcome": cand_outcome_str} if cand_outcome_str else {}),
        **({"failing_step_key": fail_step_key} if fail_step_key else {}),
        **({"step_original_outcomes": step_orig_map} if step_orig_map else {}),
        **({"candidate_locations": cand_locs} if cand_locs else {}),
        **({"mismatch_axes": mismatch_axes} if mismatch_axes else {}),
        **(
            {
                "failing_step_bindings": {
                    "steps": list(cand_res["failing_steps"]),
                    "failed_case_count": int(cand_res.get("failed", 0)),
                    "failed_names": list(cand_res.get("failed_names") or []),
                }
            }
            if cand_res.get("failing_steps")
            else {}
        ),
        **(
            {
                "unsealed_clean_code": clean_code,
                "executed_cases": list(orig_case_sets[0]),
                "recorded_step_outcomes": _summarize_recorded_twin_steps(recorded_twin_snap),
                **(
                    {"original_twin_snapshot": recorded_twin_snap}
                    if ((cfg.get("original_defect_preservation") or {}).get("mode") != "off")
                    else {}
                ),
            }
            if (is_python and use_twin and isinstance(recorded_twin_snap, dict))
            else {}
        ),
    }


def _summarize_recorded_twin_steps(recorded_snap: dict | None) -> dict[str, list[dict]]:
    """Extract lightweight ``(kind, outcome)`` per-case step telemetry from a recorded ``ref_oracle`` snapshot."""
    if not isinstance(recorded_snap, dict):
        return {}
    cases = recorded_snap.get("cases")
    if not isinstance(cases, dict):
        return {}
    summary: dict[str, list[dict]] = {}
    for ck, steps in cases.items():
        if not isinstance(ck, str) or not isinstance(steps, list):
            continue
        summary[ck] = [
            {
                "kind": str(st.get("kind") or ""),
                "outcome": str(st.get("outcome") or ""),
                **(
                    {
                        k_f: st[k_f]
                        for k_f in ("stop_reason", "requested_seeds", "executed_seeds", "tier_capped")
                        if k_f in st
                    }
                    if st.get("kind") == "fuzz_hdr"
                    else {}
                ),
            }
            for st in steps
            if isinstance(st, dict)
        ]
    return summary


def _adjudicate_proposals_batch(
    proposals: list[dict],
    adjudicate_one,
    *,
    max_workers: int = 1,
) -> list[tuple[dict, dict]]:
    """Adjudicate proposals concurrently when ``max_workers > 1`` while preserving deterministic input order.

    Wraps worker callables with ``runtime_guard.inheriting`` so ``ContextVar`` confinement,
    ``NANOLIZE_CHECK_SIDE``, and purified worker environments propagate into pool threads.
    """
    if not proposals:
        return []
    workers = max(1, min(int(max_workers), len(proposals)))
    if workers <= 1:
        return [(prop, adjudicate_one(prop)) for prop in proposals]
    wrapped = runtime_guard.inheriting(adjudicate_one)
    verdicts: list[dict | None] = [None] * len(proposals)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        fut_to_idx = {pool.submit(wrapped, prop): idx for idx, prop in enumerate(proposals)}
        for fut in concurrent.futures.as_completed(fut_to_idx):
            idx = fut_to_idx[fut]
            verdicts[idx] = fut.result()
    return [(proposals[i], verdicts[i]) for i in range(len(proposals))]


# ---------------------------------------------------------------------------
# Atomic Monotonic Ratchet Ledger (Job-Private, Strictly Outside Author Workspace)
# ---------------------------------------------------------------------------

def _diff_testing_root(job_dir: Path) -> Path:
    return Path(job_dir) / DIFF_TESTING_DIR


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def load_ledger(job_dir: Path) -> dict:
    path = _diff_testing_root(job_dir) / LEDGER_FILE
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("ratchet"), list):
                return data
        except (OSError, ValueError):
            pass
    return {
        "schema_version": 1,
        "rounds_run": 0,
        "ratchet": [],
        "vetoed_total": 0,
        "veto_reasons": {},
        "hardcoding_alerts_total": 0,
        "rounds": [],
    }


def save_ledger(job_dir: Path, ledger: dict) -> tuple[Path, str]:
    path = _diff_testing_root(job_dir) / LEDGER_FILE
    serialized = json.dumps(ledger, indent=2, sort_keys=True) + "\n"
    _atomic_write_text(path, serialized)
    return path, hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _code_fingerprint(test_code: str) -> str:
    return hashlib.sha256(test_code.encode("utf-8")).hexdigest()[:16]


def _orig_public_class_methods(original_root: Path, plan: dict) -> dict[str, set[str]]:
    """Map qualified public Python class names to their original non-``__init__`` public method whitelist."""
    original_root = Path(original_root)
    # Index all retained Python files (including private _impl.py submodules re-exported by __init__.py)
    # so single-hop public re-exports resolve their full original method whitelist.
    pub_files = set(_retained_public_py_files(plan, apply_graph_contract=False))
    all_files = sorted(pub_files | set(_all_retained_py_files(plan)))
    surfaces: dict[str, dict] = {}
    class_methods: dict[str, set[str]] = {}
    for rel in all_files:
        op = original_root / rel
        if not op.is_file():
            continue
        mod = _relpath_to_module(rel)
        if not mod:
            continue
        surf = _parse_module_surface(op, module_name=mod, is_package_init=rel.endswith("/__init__.py"))
        if not surf:
            continue
        surfaces[mod] = surf
        for sname, sinfo in (surf.get("symbols") or {}).items():
            if isinstance(sinfo, dict) and sinfo.get("kind") == "class":
                methods = {
                    m
                    for m in (sinfo.get("methods") or {})
                    if isinstance(m, str) and m != "__init__" and not m.startswith("_")
                }
                if methods:
                    class_methods[f"{mod}.{sname}"] = methods
    # Also resolve single-hop public re-exports (e.g. `pkg.Class` -> `pkg.submod.Class`).
    for mod, surf in surfaces.items():
        origins = surf.get("import_origins") or {}
        for bound in surf.get("reexports") or ():
            qname = f"{mod}.{bound}"
            if qname in class_methods:
                continue
            origin_mod = origins.get(bound)
            if origin_mod and f"{origin_mod}.{bound}" in class_methods:
                class_methods[qname] = class_methods[f"{origin_mod}.{bound}"]
    return class_methods


def _refine_python_target_symbol(
    target_symbol: str,
    clean_code: str,
    class_methods: dict[str, set[str]],
) -> str:
    """Zero-leakage AST refinement: narrow a coarse class-level ``target_symbol`` to ``Class.method``.

    Inspects only ``ast.Call(func=ast.Attribute)`` method names in ``clean_code`` and intersects
    them strictly against Original's public non-``__init__`` method whitelist for that class.
    Refines ONLY when the intersection contains exactly one unique public method.
    """
    sym = _sanitize_symbol(target_symbol, language="python")
    if not sym or sym not in class_methods or not isinstance(clean_code, str) or not clean_code.strip():
        return sym
    try:
        tree = ast.parse(clean_code)
    except SyntaxError:
        return sym
    called_methods: set[str] = set()
    user_stmts = [
        stmt for stmt in tree.body
        if not (
            (isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name.startswith("ct_"))
            or (
                isinstance(stmt, ast.ClassDef)
                and (
                    stmt.name in ("CtSealedOracle", "CtRng", "CtArgs")
                    or stmt.name.startswith("Twin")
                    or stmt.name.endswith("MismatchError")
                )
            )
        )
    ]
    rng_vars: set[str] = {"rng"}
    for top_stmt in user_stmts:
        for node in ast.walk(top_stmt):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                call_chain = _attr_chain(node.value.func)
                if call_chain and call_chain[-1] in ("CtRng", "Rng"):
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name):
                            rng_vars.add(tgt.id)
            elif isinstance(node, ast.arg) and node.annotation is not None:
                ann_chain = _attr_chain(node.annotation)
                if ann_chain and ann_chain[-1] in ("CtRng", "Rng"):
                    rng_vars.add(node.arg)
    for top_stmt in user_stmts:
        for node in ast.walk(top_stmt):
            if isinstance(node, ast.Call):
                chain = _attr_chain(node.func)
                if (
                    isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.attr, str)
                    and not node.func.attr.startswith("_")
                    and (not chain or chain[0] not in ("ct_oracle", "ref_oracle", *rng_vars))
                ):
                    called_methods.add(node.func.attr)
                target_arg = None
                if chain and chain[-1] in ("check", "check_cuda", "fuzz", "sweep"):
                    if len(node.args) >= 1:
                        target_arg = node.args[0]
                    else:
                        for kw in node.keywords:
                            if kw.arg == "fn":
                                target_arg = kw.value
                                break
                elif chain in (["ct_oracle", "assert_check"], ["ct_oracle", "assert_fuzz"]) and len(node.args) >= 3:
                    target_arg = node.args[2]
                elif chain == ["ct_oracle", "assert_check_cuda"] and len(node.args) >= 2:
                    target_arg = node.args[1]
                if (
                    isinstance(target_arg, ast.Attribute)
                    and isinstance(target_arg.attr, str)
                    and not target_arg.attr.startswith("_")
                ):
                    called_methods.add(target_arg.attr)
    hits = called_methods & class_methods[sym]
    if len(hits) == 1:
        method = next(iter(hits))
        return _sanitize_symbol(f"{sym}.{method}", language="python") or sym
    return sym


def adjudicate_improvement_guard(
    original_root: Path,
    candidate_root: Path,
    raw_code: str,
    *,
    plan: dict,
    policy: dict,
    scratch_dir: Path,
    prepared=None,
    dependency_dirs=None,
    deadline: float | None = None,
    runner_fn=None,
    excluded_symbols: dict[str, set[str]] | None = None,
    adapter=None,
    entrypoint_info: dict | None = None,
    contract_symbols: set[str] | None = None,
    contract_modules: set[str] | None = None,
    project_roots: set[str] | None = None,
    gc_strict: bool = False,
) -> dict:
    """Mechanically verify a standalone ``possible_improvement`` companion guard.

    A valid improvement guard must:
    1. Use public entrypoints only (Gate 0) and pass static anti-hacking audit with
       ``twin_oracle_mode='off'`` (Gate 1: plain assertions only, no ``ref_oracle``).
    2. Pass cleanly on ``candidate_root`` (``passed > 0``, ``failed == 0``, ``skipped == 0``).
    3. Fail at runtime on ``original_root`` without timing out or failing to import/compile.
    """
    from . import differential_adapters, public_entrypoints

    if not isinstance(raw_code, str) or not raw_code.strip():
        return {"accepted": False, "status": "empty_guard"}
    if deadline is not None and deadline != float("inf") and time.time() >= float(deadline):
        return {"accepted": False, "status": "deadline_exhausted"}

    cfg = diff_test_config(policy)
    if adapter is None:
        cfg_lang = cfg.get("language", "auto")
        adapter = differential_adapters.get_adapter(
            differential_adapters.detect_differential_language(plan, original_root, cfg_lang)
        )
    lang_name = str(getattr(adapter, "language", "python") or "python")
    is_python = lang_name == "python"
    dependency_dirs = _with_trusted_terraform_provider_deps(lang_name, original_root, dependency_dirs)

    imp_check = public_entrypoints.validate_and_salvage_probe_imports(
        raw_code,
        language=lang_name,
        original_root=original_root,
        plan=plan,
        contract_symbols=contract_symbols or set(),
        contract_modules=contract_modules or set(),
        project_roots=project_roots or set(),
        gc_strict=gc_strict,
        entrypoint_info=entrypoint_info,
    )
    if not imp_check["ok"]:
        return {
            "accepted": False,
            "status": "uncontracted_target_vetoed",
            "veto_reasons": list(imp_check["veto_reasons"]),
        }
    staged_code = imp_check["test_code"] if imp_check.get("salvaged") else raw_code

    excluded = _excluded_module_prefixes(plan, original_root=original_root)
    excl_syms = (
        excluded_symbols
        if excluded_symbols is not None
        else adapter.excluded_reexported_symbols(original_root, plan)
    )
    clean_code, dropped_fns, veto_reasons = adapter.veto_and_salvage(
        staged_code,
        excluded,
        excl_syms,
        twin_oracle_mode="off",
        allow_sealed=False,
        allow_fuzz=False,
    )
    if clean_code is None:
        return {
            "accepted": False,
            "status": "ast_vetoed",
            "veto_reasons": veto_reasons,
            "dropped_functions": dropped_fns,
        }

    manifest = plan.get("manifest") if isinstance(plan, dict) else None
    template = None
    if runner_fn is None and is_python:
        template = _resolve_pytest_template(plan, policy)
        if template is None:
            return {"accepted": False, "status": "no_pytest_template"}

    def _exec_tree(root: Path) -> dict:
        if runner_fn is not None:
            return runner_fn(root, clean_code)
        if is_python:
            return _run_pytest_on_tree(
                root,
                clean_code,
                template,
                scratch_dir,
                prepared=prepared,
                manifest=manifest,
                plan=plan,
                dependency_dirs=dependency_dirs,
                policy=policy,
                deadline=deadline,
            )
        return adapter.run_counterexample(
            root,
            clean_code,
            plan=plan,
            policy=policy,
            scratch_dir=scratch_dir,
            prepared=prepared,
            dependency_dirs=dependency_dirs,
            deadline=deadline,
        )

    cand_res = _exec_tree(candidate_root)
    if (
        cand_res.get("no_template")
        or cand_res.get("timed_out")
        or cand_res.get("output_truncated")
        or cand_res.get("exit_code") != 0
        or cand_res.get("failed", 0) > 0
        or cand_res.get("skipped", 0) > 0
        or cand_res.get("passed", 1) <= 0
    ):
        return {"accepted": False, "status": "candidate_failed"}

    if deadline is not None and deadline != float("inf") and time.time() >= float(deadline):
        return {"accepted": False, "status": "deadline_exhausted"}

    orig_res = _exec_tree(original_root)
    if orig_res.get("no_template") or orig_res.get("timed_out") or orig_res.get("output_truncated"):
        return {"accepted": False, "status": "original_timed_out"}
    if (orig_res.get("exit_code") == 0 or orig_res.get("skipped", 0) > 0) and orig_res.get("failed", 0) == 0:
        return {"accepted": False, "status": "original_also_passed"}
    orig_errs = {str(e) for e in (orig_res.get("error_types") or ()) if isinstance(e, str) and e}
    if adapter.is_oracle_import_error(orig_errs) or (orig_errs and orig_errs <= _IMPORT_ONLY_ERROR_TYPES):
        return {"accepted": False, "status": "original_import_or_build_error"}

    sanitizer = _sanitize_error_type if is_python else adapter.sanitize_error_type
    clean_orig_errs: list[str] = []
    for raw_e in orig_res.get("error_types") or ():
        ce = sanitizer(raw_e)
        if ce and ce not in clean_orig_errs:
            clean_orig_errs.append(ce)

    return {
        "accepted": True,
        "status": "verified_improvement_guard",
        "clean_code": clean_code,
        "original_error_types": clean_orig_errs,
    }


def _stage_ratchet_entry(
    ledger: dict,
    round_no: int,
    proposal: dict,
    verdict: dict,
    *,
    file_suffix: str = ".py",
    language: str = "python",
    orig_class_methods: dict[str, set[str]] | None = None,
    candidate_root: Path | None = None,
    surface_path_map: dict[str, str] | None = None,
    plan: dict | None = None,
    source_index: dict[str, int] | None = None,
) -> tuple[dict, str] | None:
    """Create a ratchet entry in memory; caller commits file and ledger atomically at round end."""
    clean_code = verdict["clean_code"]
    fp = _code_fingerprint(clean_code)
    if any(item.get("sha256") == fp for item in ledger["ratchet"]):
        return None
    idx = len(ledger["ratchet"]) + 1
    ce_id = f"diff-r{round_no}-{idx:02d}"
    rel_file = f"{DIFF_TESTING_DIR}/{RATCHET_DIR}/{ce_id}{file_suffix}"
    target_sym = _sanitize_symbol(proposal.get("target_symbol", ""), language=language)
    if language == "python" and orig_class_methods and proposal.get("category") not in (
        "missing_public_module",
        "missing_public_symbol",
    ):
        target_sym = _refine_python_target_symbol(target_sym, clean_code, orig_class_methods)
    cat = proposal.get("category", "behavior_divergence")
    etypes = list(verdict.get("candidate_error_types") or [])
    trusted_idx = (
        source_index
        if source_index is not None
        else (
            build_trusted_candidate_source_index(candidate_root, plan=plan, language=language)
            if candidate_root is not None
            else None
        )
    )
    runtime_locs = [
        loc for loc in (verdict.get("candidate_locations") or ())
        if isinstance(loc, str) and "-" not in loc.rsplit(":", 1)[-1]
    ]
    refined_sym_locs = (
        resolve_candidate_symbol_locations(
            candidate_root,
            target_sym,
            language=language,
            surface_path_map=surface_path_map,
            plan=plan,
            source_index=trusted_idx,
        )
        if candidate_root is not None and target_sym
        else []
    )
    hint_locs = [loc for loc in (proposal.get("candidate_hint_locations") or ()) if isinstance(loc, str)]
    fallback_locs = [loc for loc in (verdict.get("candidate_locations") or ()) if isinstance(loc, str)]
    cand_locs = [
        clean_l
        for clean_l in (
            _validate_candidate_location_against_index(raw_l, trusted_idx, plan=plan)
            for raw_l in dict.fromkeys([*runtime_locs, *refined_sym_locs, *hint_locs, *fallback_locs])
        )
        if clean_l
    ][:3]
    axes = classify_mismatch_axes(cat, etypes, verdict.get("mismatch_axes"))
    orig_out_e = str(verdict.get("original_outcome") or "")
    cand_out_e = str(verdict.get("candidate_outcome") or "")
    fail_site_e = (
        _resolve_verified_candidate_failure_site(
            candidate_root,
            runtime_locs[0],
            trusted_idx=trusted_idx,
            plan=plan,
            language=language,
        )
        if runtime_locs
        else ""
    )
    entry = {
        "id": ce_id,
        "round": round_no,
        "language": language,
        "source": proposal.get("source", "llm_challenger"),
        "capability": proposal.get("target_capability", "core"),
        "target_symbol": target_sym,
        "category": cat,
        "rationale": _sanitize_summary(proposal.get("rationale", "")),
        "error_types": etypes,
        **({"original_outcome": orig_out_e} if (orig_out_e and _SAFE_OUTCOME_SUMMARY_RE.match(orig_out_e)) else {}),
        **({"candidate_outcome": cand_out_e} if (cand_out_e and _SAFE_OUTCOME_SUMMARY_RE.match(cand_out_e)) else {}),
        **({"failing_step_key": str(verdict["failing_step_key"])} if verdict.get("failing_step_key") else {}),
        **(
            {
                "step_original_outcomes": {
                    str(k): str(v)
                    for k, v in verdict["step_original_outcomes"].items()
                    if isinstance(k, str) and isinstance(v, str) and _SAFE_OUTCOME_SUMMARY_RE.match(v)
                }
            }
            if isinstance(verdict.get("step_original_outcomes"), dict) and verdict["step_original_outcomes"]
            else {}
        ),
        **({"candidate_failure_site": fail_site_e} if fail_site_e else {}),
        **({"candidate_locations": cand_locs} if cand_locs else {}),
        **({"mismatch_axes": axes} if axes else {}),
        "sha256": fp,
        "file": rel_file,
        "repaired_in_round": None,
    }
    ledger["ratchet"].append(entry)
    return entry, clean_code


def _commit_ratchet_and_ledger(job_dir: Path, ledger: dict, staged_files: list[tuple[str, str]]) -> dict:
    for rel_file, code in staged_files:
        _atomic_write_text(Path(job_dir) / rel_file, code)
    _, ledger_sha = save_ledger(job_dir, ledger)
    return {
        "ledger_sha256": ledger_sha,
        "ratchet_digests": {item["id"]: item["sha256"] for item in ledger.get("ratchet") or []},
    }




def verify_ratchet(
    job_dir: Path,
    candidate_root: Path,
    ledger: dict,
    *,
    plan: dict,
    policy: dict,
    scratch_dir: Path,
    original_root: Path | None = None,
    prepared=None,
    dependency_dirs=None,
    deadline: float | None = None,
    runner_fn=None,
    batch_ratchet: bool = True,
    adapter=None,
) -> dict:
    """Re-verify every previously accepted ratchet counterexample against ``candidate_root``.

    When ``batch_ratchet=True`` and multiple entries exist under the real subprocess runner,
    runs all ratchet files in a single isolated pytest invocation first (amortizing cold-start
    imports such as PyTorch) and automatically re-verifies any failing or JUnit-missing entry
    individually in full isolation to guarantee zero cross-test false regressions.
    """
    ratchet_not_run = False
    if runner_fn is None and adapter is None:
        from . import differential_adapters
        cfg_lang = str(diff_test_config(policy).get("language", "auto") or "auto")
        if cfg_lang == "auto" and isinstance(ledger, dict):
            led_lang = str(ledger.get("language") or "").strip()
            if led_lang in differential_adapters.ADAPTER_REGISTRY:
                cfg_lang = led_lang
            else:
                entry_langs = {
                    str(it.get("language") or "").strip()
                    for it in (ledger.get("ratchet") or ())
                    if isinstance(it, dict) and str(it.get("language") or "").strip() in differential_adapters.ADAPTER_REGISTRY
                }
                if len(entry_langs) == 1:
                    cfg_lang = next(iter(entry_langs))
        resolved_lang = differential_adapters.detect_supported_differential_language(
            plan, candidate_root, cfg_lang
        )
        if resolved_lang is None and original_root is not None:
            resolved_lang = differential_adapters.detect_supported_differential_language(
                plan, original_root, cfg_lang
            )
        if resolved_lang is not None:
            adapter = differential_adapters.get_adapter(resolved_lang)
        else:
            ratchet_not_run = True
    if getattr(adapter, "language", None) == "terraform" and original_root is not None:
        dependency_dirs = _with_trusted_terraform_provider_deps("terraform", original_root, dependency_dirs)
    loaded: list[tuple[dict, str]] = []
    passed_ids: list[str] = []
    regressed: list[dict] = []
    batch_used = False
    isolated_rechecks = 0
    trusted_idx_by_lang: dict[str, dict[str, int]] = {}
    prod_idents_by_lang: dict[str, frozenset[str]] = {}

    def _trusted_for_lang(lang_name: str) -> dict[str, int]:
        cached = trusted_idx_by_lang.get(lang_name)
        if cached is None:
            cached = build_trusted_candidate_source_index(candidate_root, plan=plan, language=lang_name)
            trusted_idx_by_lang[lang_name] = cached
        return cached

    def _prod_idents_for_lang(lang_name: str) -> frozenset[str]:
        cached = prod_idents_by_lang.get(lang_name)
        if cached is None:
            from . import differential_adapters as _da
            cached = _da.collect_production_type_identifiers(candidate_root, plan=plan, language=lang_name)
            if original_root is not None:
                cached = cached | _da.collect_production_type_identifiers(original_root, plan=plan, language=lang_name)
            prod_idents_by_lang[lang_name] = cached
        return cached

    def _record_failure(entry: dict, res: dict) -> None:
        was_repaired = entry.get("repaired_in_round") is not None
        is_preserved = bool(entry.get("preserved_candidate_fix"))
        orig_cat = entry.get("category", "behavior_divergence")
        entry_lang = str(entry.get("language") or "python")
        sanitizer = adapter.sanitize_error_type if adapter is not None else _sanitize_error_type
        raw_res_etypes = list(res.get("error_types") or [])
        has_live_err = bool(raw_res_etypes) and not (
            set(raw_res_etypes) <= {
                "RatchetFileMissing",
                "RatchetDigestMismatch",
                "RatchetCompanionMetadataInvalid",
                "RatchetCompanionMissing",
                "RatchetCompanionDigestMismatch",
            }
        )
        clean_etypes: list[str] = []
        for raw_e in (raw_res_etypes or entry.get("error_types") or []):
            ce = sanitizer(raw_e)
            if ce and ce not in clean_etypes:
                clean_etypes.append(ce)
        clean_sym = _sanitize_symbol(entry.get("target_symbol", ""), language=entry_lang)
        trusted_idx = _trusted_for_lang(entry_lang)
        fresh_rt_locs = list(res.get("candidate_locations") or [])
        fresh_sym_locs = (
            resolve_candidate_symbol_locations(
                candidate_root,
                clean_sym,
                language=entry_lang,
                plan=plan,
                source_index=trusted_idx,
            )
            if clean_sym
            else []
        )
        fresh_locs = [
            cl
            for cl in (
                _validate_candidate_location_against_index(rl, trusted_idx, plan=plan)
                for rl in dict.fromkeys([*fresh_rt_locs, *fresh_sym_locs])
            )
            if cl
        ][:3]
        fresh_axes = classify_mismatch_axes(
            orig_cat,
            clean_etypes,
            res.get("mismatch_hints") if has_live_err else entry.get("mismatch_axes"),
        )
        fresh_cand_exc = str(res.get("candidate_raised_type") or "") if has_live_err else ""
        fresh_cand_out = (
            _format_nonleaking_candidate_outcome(
                fresh_cand_exc,
                fresh_axes,
                clean_etypes,
                language=entry_lang,
                cand_hint=str(res.get("candidate_outcome_hint") or ""),
                prod_idents=_prod_idents_for_lang(entry_lang),
            )
            if has_live_err
            else str(entry.get("candidate_outcome") or "")
        )
        fresh_site = (
            _resolve_verified_candidate_failure_site(
                candidate_root,
                fresh_rt_locs[0],
                trusted_idx=trusted_idx,
                plan=plan,
                language=entry_lang,
            )
            if fresh_rt_locs
            else ""
        )
        fresh_step_key = _extract_failing_step_key(res, language=entry_lang) if has_live_err else ""
        raw_step_map = entry.get("step_original_outcomes")
        step_map: dict[str, str] = (
            {
                str(k): str(v)
                for k, v in raw_step_map.items()
                if isinstance(k, str) and isinstance(v, str) and _SAFE_OUTCOME_SUMMARY_RE.match(v)
            }
            if isinstance(raw_step_map, dict)
            else {}
        )
        init_step_key = str(entry.get("failing_step_key") or "")
        saved_orig_raw = str(entry.get("original_outcome") or "")
        if not has_live_err:
            orig_out_saved = saved_orig_raw
        elif fresh_step_key and fresh_step_key in step_map:
            orig_out_saved = step_map[fresh_step_key]
        elif fresh_step_key and init_step_key and fresh_step_key == init_step_key:
            orig_out_saved = saved_orig_raw
        elif step_map and len(set(step_map.values())) == 1:
            orig_out_saved = next(iter(step_map.values()))
        elif not step_map and not fresh_step_key and not init_step_key:
            orig_out_saved = saved_orig_raw
        else:
            raw_hint_vr = str(res.get("original_outcome_hint") or "")
            orig_out_saved = raw_hint_vr if _SAFE_OUTCOME_SUMMARY_RE.match(raw_hint_vr) else ""
        regressed.append({
            "id": entry["id"],
            "capability": entry["capability"],
            "target_symbol": clean_sym,
            "category": "ratchet_regression" if was_repaired else orig_cat,
            "original_category": orig_cat,
            "previously_repaired": was_repaired,
            **({"preserved_candidate_fix": True} if is_preserved else {}),
            "error_types": clean_etypes,
            **({"integrity_fault": raw_res_etypes[0]} if (not has_live_err and raw_res_etypes) else {}),
            **({"original_outcome": orig_out_saved} if (orig_out_saved and _SAFE_OUTCOME_SUMMARY_RE.match(orig_out_saved)) else {}),
            **({"candidate_outcome": fresh_cand_out} if (fresh_cand_out and _SAFE_OUTCOME_SUMMARY_RE.match(fresh_cand_out)) else {}),
            **({"candidate_failure_site": fresh_site} if fresh_site else {}),
            **({"candidate_locations": fresh_locs} if fresh_locs else {}),
            **({"mismatch_axes": fresh_axes} if fresh_axes else {}),
        })

    for entry in ledger.get("ratchet") or []:
        fp = Path(job_dir) / entry["file"]
        if not fp.is_file():
            _record_failure(entry, {"error_types": ["RatchetFileMissing"]})
            continue
        code = fp.read_text(encoding="utf-8")
        expected_sha = entry.get("sha256")
        if isinstance(expected_sha, str) and expected_sha and _code_fingerprint(code) != expected_sha:
            _record_failure(entry, {"error_types": ["RatchetDigestMismatch"]})
            continue
        loaded.append((entry, code))

    def _run_one(code: str) -> dict | None:
        if runner_fn is not None:
            return runner_fn(candidate_root, code)
        if adapter is not None:
            return adapter.run_counterexample(
                candidate_root,
                code,
                plan=plan,
                policy=policy,
                scratch_dir=scratch_dir,
                prepared=prepared,
                dependency_dirs=dependency_dirs,
                deadline=deadline,
            )
        return None

    batch_results: dict[str, dict] = {}
    batch_timed_out = False
    if batch_ratchet and len(loaded) > 1 and runner_fn is None:
        if adapter is not None and hasattr(adapter, "run_batch"):
            batch_timed_out, batch_results = adapter.run_batch(
                candidate_root,
                [(e["id"], code) for e, code in loaded],
                plan=plan,
                policy=policy,
                scratch_dir=scratch_dir,
                prepared=prepared,
                dependency_dirs=dependency_dirs,
                deadline=deadline,
            )
            batch_used = bool(batch_results)


    for entry, code in loaded:
        eid = entry["id"]
        if batch_used and not batch_timed_out:
            b = batch_results.get(eid) or {}
            if b.get("total", 0) > 0 and b.get("passed", 0) > 0 and b.get("failed", 0) == 0 and b.get("skipped", 0) == 0:
                passed_ids.append(eid)
                continue
            # Failing, skipped, or JUnit-missing in batch: confirm in full per-file isolation.
            isolated_rechecks += 1
        res = _run_one(code)
        if res is None:
            continue
        if res.get("no_template"):
            ratchet_not_run = True
            continue
        if (
            not res.get("timed_out")
            and not res.get("output_truncated")
            and res.get("exit_code") == 0
            and res.get("failed", 0) == 0
            and res.get("skipped", 0) == 0
            and res.get("passed", 1) > 0
        ):
            passed_ids.append(eid)
        else:
            _record_failure(entry, res)

    ratchet_entries = list(ledger.get("ratchet") or [])
    passed_id_set = set(passed_ids)
    ordinary_total = sum(
        1 for it in ratchet_entries if isinstance(it, dict) and not it.get("preserved_candidate_fix")
    )
    ordinary_passed = sum(
        1
        for it in ratchet_entries
        if isinstance(it, dict)
        and it.get("id") in passed_id_set
        and not it.get("preserved_candidate_fix")
    )
    ordinary_regressed = any(
        bool(it.get("previously_repaired")) and not bool(it.get("preserved_candidate_fix"))
        for it in regressed
    )
    preserved_fix_regressed = any(
        bool(it.get("previously_repaired")) and bool(it.get("preserved_candidate_fix"))
        for it in regressed
    )

    return {
        "status": "not_run" if ratchet_not_run else "complete",
        "total": len(ratchet_entries),
        "passed": len(passed_ids),
        "ordinary_total": ordinary_total,
        "ordinary_passed": ordinary_passed,
        "ordinary_regressed": ordinary_regressed,
        "preserved_fix_regressed": preserved_fix_regressed,
        "passed_ids": passed_ids,
        "regressed": regressed,
        "batch_used": batch_used,
        "isolated_rechecks": isolated_rechecks,
    }


# ---------------------------------------------------------------------------
# Channel B: Differential Challenger Prompt & Payload
# ---------------------------------------------------------------------------



_PERF_PROPERTIES = ("allocation", "repeated_work", "algorithmic_cost")
_REVIEW_PROPERTIES = ("cleanup", "numeric", "protocol", "shape", "stream", "other")
_REVIEW_KINDS = ("shared_defect", "possible_improvement", "performance_lead")
_SIGNAL_LIMIT = 4


def _review_schema() -> dict:
    """Extend only the opted-in request. The ordinary schema is shared across jobs."""
    schema = DIFF_CHALLENGER_SCHEMA
    item = {
        "type": "object",
        "additionalProperties": False,
        "required": ["target_symbol", "kind", "property", "guard_test_code"],
        "properties": {
            "target_symbol": {"type": "string"},
            "kind": {"type": "string", "enum": list(_REVIEW_KINDS)},
            "property": {"type": "string", "enum": list(_REVIEW_PROPERTIES + _PERF_PROPERTIES)},
            "guard_test_code": {"type": "string"},
        },
    }
    signals = {"type": "array", "maxItems": _SIGNAL_LIMIT, "items": item}
    return {
        **schema,
        "required": [*schema["required"], "review_signals"],
        "properties": {**schema["properties"], "review_signals": signals},
    }


def _read_go_package_name(
    candidate_root: Path | None,
    rel_path: str,
    cache: dict[str, str],
    fallback_name: str = "",
) -> str:
    if rel_path in cache:
        return cache[rel_path]
    pkg_nm = ""
    if candidate_root is not None:
        cand_fp = _resolve_nonsymlink_under(Path(candidate_root), rel_path)
        if cand_fp is not None:
            try:
                from . import differential_adapters

                raw_go = cand_fp.read_text(encoding="utf-8", errors="ignore")
                clean_go = differential_adapters._strip_c_style_comments(
                    raw_go, allow_backtick_strings=True, lang="go"
                )
                m_pkg = re.search(r"(?m)^\s*package\s+([A-Za-z_]\w*)\b", clean_go)
                if m_pkg:
                    pkg_nm = m_pkg.group(1)
            except OSError:
                pass
    if not pkg_nm and fallback_name:
        pkg_nm = fallback_name
    cache[rel_path] = pkg_nm
    return pkg_nm


def _rust_module_namespace_from_relpath(rel_path: str) -> str:
    norm = _normalize_plan_rel(rel_path)
    if not norm.endswith(".rs"):
        return ""
    stem = norm[:-3]
    if stem.startswith("src/"):
        stem = stem[4:]
    if stem in ("lib", "main", "mod") or not stem:
        return ""
    if stem.endswith("/mod"):
        stem = stem[:-4]
    parts = [p for p in stem.split("/") if p and re.match(r"^[A-Za-z_]\w*\Z", p)]
    return "::".join(parts)


def _read_unique_rust_crate_ident(
    candidate_root: Path | None,
    candidate_files: list[str] | set[str] | tuple[str, ...] = (),
) -> str:
    if candidate_root is None:
        return ""
    import tomllib

    root_p = Path(candidate_root)
    manifest_rels: set[str] = {"Cargo.toml"}
    for rel in candidate_files:
        norm = _normalize_plan_rel(rel)
        if not norm:
            continue
        cur_p = PurePosixPath(norm).parent
        while str(cur_p) not in ("", "."):
            manifest_rels.add(f"{cur_p.as_posix()}/Cargo.toml")
            cur_p = cur_p.parent
    found_idents: set[str] = set()
    reserved = {"crate", "self", "super", "std", "core", "alloc", "test"}
    for m_rel in sorted(manifest_rels):
        m_fp = _resolve_nonsymlink_under(root_p, m_rel)
        if m_fp is None:
            continue
        try:
            data = tomllib.loads(m_fp.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        raw_nm = ""
        lib_sec = data.get("lib")
        pkg_sec = data.get("package")
        if isinstance(lib_sec, dict) and isinstance(lib_sec.get("name"), str) and lib_sec["name"].strip():
            raw_nm = lib_sec["name"].strip()
        elif isinstance(pkg_sec, dict) and isinstance(pkg_sec.get("name"), str) and pkg_sec["name"].strip():
            raw_nm = pkg_sec["name"].strip()
        if not raw_nm:
            continue
        ident = raw_nm.replace("-", "_")
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\Z", ident) and ident not in reserved:
            found_idents.add(ident)
    return next(iter(found_idents)) if len(found_idents) == 1 else ""


def _collect_review_signals(
    responses,
    shards,
    definitions,
    cones,
    lang,
    plan=None,
    candidate_root=None,
    *,
    include_guard_code: bool = False,
    dropped_reasons: dict[str, int] | None = None,
):
    """Attribute hints by the resolved candidate definition, never by a proposed capability."""
    if not any(isinstance(r.get("parsed_resp"), dict) and r["parsed_resp"].get("review_signals")
               for _, _, r in responses):
        return [], set()

    def _bump_drop(reason_code: str, count: int = 1) -> None:
        if dropped_reasons is not None and count > 0:
            dropped_reasons[reason_code] = dropped_reasons.get(reason_code, 0) + count

    owners, resolved = {}, {}
    aliases = definitions.copy()
    allowed_eps_node: set[str] = set()
    exported_classes_node: set[tuple[str, str]] = set()
    go_pkg_by_file: dict[str, str] = {}
    plan_fallback_pkg = str((plan or {}).get("name") or "").strip()
    ns_candidates: dict[str, set[str]] = {}
    ambiguous_aliases: set[str] = set()
    cand_file_set: set[str] = set()
    rust_crate_ident = ""

    def _record_nonpy_namespace_aliases(rel_norm: str, qname: str, loc: str) -> None:
        if not qname:
            return
        if lang == "go":
            ns_candidates.setdefault(qname, set()).add(loc)
            pkg_nm = _read_go_package_name(
                Path(candidate_root) if candidate_root is not None else None,
                rel_norm,
                go_pkg_by_file,
                fallback_name=plan_fallback_pkg,
            )
            if pkg_nm:
                ns_candidates.setdefault(f"{pkg_nm}.{qname}", set()).add(loc)
            parent_dir = PurePosixPath(rel_norm).parent.as_posix()
            if parent_dir and parent_dir != ".":
                ns_candidates.setdefault(f"{parent_dir}.{qname}", set()).add(loc)
        elif lang == "rust":
            aliases.setdefault(f"{rel_norm}::{qname}", loc)
            ns_candidates.setdefault(qname, set()).add(loc)
            ns_candidates.setdefault(f"crate::{qname}", set()).add(loc)
            if rust_crate_ident:
                ns_candidates.setdefault(f"{rust_crate_ident}::{qname}", set()).add(loc)
            mod_ns = _rust_module_namespace_from_relpath(rel_norm)
            if mod_ns:
                ns_candidates.setdefault(f"crate::{mod_ns}::{qname}", set()).add(loc)
                ns_candidates.setdefault(f"{mod_ns}::{qname}", set()).add(loc)
                if rust_crate_ident:
                    ns_candidates.setdefault(f"{rust_crate_ident}::{mod_ns}::{qname}", set()).add(loc)
        elif lang == "cpp":
            bare_q = qname.split("(", 1)[0].strip()
            if not bare_q:
                return
            aliases.setdefault(f"{rel_norm}:{bare_q}", loc)
            aliases.setdefault(f"{rel_norm}::{bare_q}", loc)
            ns_candidates.setdefault(bare_q, set()).add(loc)
            if "::" in bare_q:
                leaf_fn = bare_q.rsplit("::", 1)[-1].strip()
                if leaf_fn:
                    ns_candidates.setdefault(leaf_fn, set()).add(loc)
        elif lang == "swift":
            bare_q = qname.split("(", 1)[0].strip()
            if not bare_q:
                return
            aliases.setdefault(f"{rel_norm}:{bare_q}", loc)
            ns_candidates.setdefault(bare_q, set()).add(loc)
            matched_sw_mod = ""
            for sw_dir, sw_mod in sorted(swift_dir_to_mod.items(), key=lambda kv: -len(kv[0])):
                if rel_norm == sw_dir or rel_norm.startswith(sw_dir + "/"):
                    matched_sw_mod = sw_mod
                    break
            if not matched_sw_mod:
                parts_rel = PurePosixPath(rel_norm).parts
                if len(parts_rel) >= 3 and parts_rel[0] == "Sources":
                    matched_sw_mod = parts_rel[1]
            if matched_sw_mod:
                ns_candidates.setdefault(f"{matched_sw_mod}.{bare_q}", set()).add(loc)
        elif lang == "terraform":
            bare_q = qname.strip()
            if not bare_q:
                return
            aliases.setdefault(f"{rel_norm}:{bare_q}", loc)
            ns_candidates.setdefault(bare_q, set()).add(loc)
            tf_variants = [bare_q]
            if ":" in bare_q:
                tf_mod, tail_tf = bare_q.split(":", 1)
                if tail_tf:
                    ns_candidates.setdefault(tail_tf, set()).add(loc)
                    tf_variants.append(tail_tf)
            else:
                tf_mod, tail_tf = "", bare_q
            if tail_tf.startswith("resource."):
                short_res = tail_tf.removeprefix("resource.")
                if short_res.count(".") == 1:
                    ns_candidates.setdefault(short_res, set()).add(loc)
                    aliases.setdefault(f"{rel_norm}:{short_res}", loc)
                    if tf_mod:
                        ns_candidates.setdefault(f"{tf_mod}:{short_res}", set()).add(loc)
            elif tail_tf.startswith("variable."):
                v_short = "var." + tail_tf.removeprefix("variable.")
                ns_candidates.setdefault(v_short, set()).add(loc)
                aliases.setdefault(f"{rel_norm}:{v_short}", loc)
                if tf_mod:
                    ns_candidates.setdefault(f"{tf_mod}:{v_short}", set()).add(loc)

    swift_dir_to_mod: dict[str, str] = {}
    if lang == "swift" and candidate_root is not None:
        from . import differential_adapters as _da_sw_map, differential_codegraph as _graph_sw

        sw_manifest_info = _da_sw_map._parse_swiftpm_manifest_details(Path(candidate_root))
        for sw_m, sw_d in ((sw_manifest_info or {}).get("library_targets") or {}).items():
            norm_sw_d = _normalize_plan_rel(sw_d).strip("/")
            if norm_sw_d:
                swift_dir_to_mod[norm_sw_d] = sw_m
        sw_files, _ = _graph_sw.candidate_files_for_codegraph(candidate_root, plan or {})
        sw_sources: dict[str, str] = {}
        for sw_rel in sw_files:
            sw_norm = _normalize_plan_rel(sw_rel)
            sw_fp = _resolve_nonsymlink_under(Path(candidate_root), sw_norm) if sw_norm else None
            if sw_fp is not None and sw_fp.is_file():
                try:
                    sw_sources[sw_norm] = sw_fp.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    pass
        if sw_sources:
            sw_surf = _da_sw_map._extract_swift_module_surface(sw_sources, branch_policy="union")
            for sw_sym in sorted(sw_surf["symbols"]):
                if "(" in sw_sym:
                    continue
                sw_rels = sorted(sw_surf["origins"].get(sw_sym) or ())
                if len(sw_rels) == 1:
                    sw_rel0 = sw_rels[0]
                    sw_sp = _da_sw_map.find_nonpython_symbol_span(Path(candidate_root) / sw_rel0, sw_sym, "swift")
                    sw_loc = f"{sw_rel0}:{sw_sp[0] if sw_sp else 1}"
                    aliases.setdefault(f"{sw_rel0}:{sw_sym}", sw_loc)
                    _record_nonpy_namespace_aliases(sw_rel0, sw_sym, sw_loc)
                elif len(sw_rels) > 1:
                    for sw_r in sw_rels:
                        _record_nonpy_namespace_aliases(sw_r, sw_sym, f"{sw_r}:1")

    if lang == "terraform" and definitions:
        for def_k, def_loc in list(definitions.items()):
            if isinstance(def_k, str) and isinstance(def_loc, str) and ":" in def_loc:
                def_rel = def_loc.rsplit(":", 1)[0]
                _record_nonpy_namespace_aliases(def_rel, def_k, def_loc)

    if not cones and candidate_root is not None and plan:
        # A review can cover unchanged code. Keep this local index out of ordinary probe selection.
        from . import differential_codegraph as graph

        files, _ = graph.candidate_files_for_codegraph(candidate_root, plan)
        cand_file_set.update(_normalize_plan_rel(f) for f in files if isinstance(f, str) and f)
        if lang == "rust":
            rust_crate_ident = _read_unique_rust_crate_ident(candidate_root, cand_file_set)
        if lang == "python":
            aliases.update(_build_symbol_candidate_def_map(
                None, [], lang, candidate_root=candidate_root, plan=plan, review_files=files
            ))
        else:
            for rel in files:
                rel_norm = _normalize_plan_rel(rel)
                for symbol in graph._extract_brace_lang_file_symbols(candidate_root, rel, lang):
                    if symbol.is_public:
                        loc = f"{rel_norm}:{symbol.start_line}"
                        aliases[f"{rel_norm}:{symbol.qualified_name}"] = loc
                        _record_nonpy_namespace_aliases(rel_norm, symbol.qualified_name, loc)
    elif cones and lang == "rust" and candidate_root is not None:
        cone_files = [
            _normalize_plan_rel(c.cand_entry.file_path)
            for c in cones
            if getattr(c, "cand_entry", None) is not None and getattr(c.cand_entry, "file_path", "")
        ]
        rust_crate_ident = _read_unique_rust_crate_ident(candidate_root, cone_files)
    for cone in cones:
        entry = cone.cand_entry
        rel_cand = _normalize_plan_rel(entry.file_path)
        cand_file_set.add(rel_cand)
        location = f"{rel_cand}:{entry.start_line}"
        owners.setdefault(location, set()).add(cone.capability)
        # Surface scanning can key a definition by its first body line. Join through
        # the public path, so its re-exports share the graph's definition and owner.
        ckey = str(cone.contract_key or "")
        if lang == "cpp" and ckey.startswith("cpp:"):
            bare_fn = ckey[4:].split("(", 1)[0].strip()
            if bare_fn:
                aliases.setdefault(f"{rel_cand}:{bare_fn}", location)
                _record_nonpy_namespace_aliases(rel_cand, bare_fn, location)
            continue
        parts = re.split(r"(?<!:):(?!:)", ckey, maxsplit=2)
        if len(parts) == 3:
            public = ("." if lang == "python" else ":").join(parts[1:])
            if public in definitions:
                resolved.setdefault(definitions[public], set()).add(location)
            if lang == "python" and public.startswith("src."):
                aliases.setdefault(public.removeprefix("src."), location)
            elif lang == "node":
                orig_fp = getattr(getattr(cone, "orig_entry", None), "file_path", "")
                if orig_fp:
                    aliases.setdefault(f"{orig_fp}:{parts[2]}", location)
                aliases.setdefault(f"{rel_cand}:{parts[2]}", location)
            elif lang in ("go", "rust", "swift", "terraform"):
                aliases.setdefault(f"{rel_cand}:{parts[2]}", location)
                _record_nonpy_namespace_aliases(rel_cand, parts[2], location)
                if lang == "rust" and parts[1] and parts[1] != "crate":
                    mod_q = parts[1] if parts[1].startswith("crate::") else f"crate::{parts[1]}"
                    mod_tail = mod_q.removeprefix("crate::")
                    ns_candidates.setdefault(f"{mod_q}::{parts[2]}", set()).add(location)
                    ns_candidates.setdefault(f"{mod_tail}::{parts[2]}", set()).add(location)
                    if rust_crate_ident:
                        ns_candidates.setdefault(f"{rust_crate_ident}::{mod_tail}::{parts[2]}", set()).add(location)
    for ns_key, locs in ns_candidates.items():
        distinct_files = {loc.rsplit(":", 1)[0] for loc in locs}
        if len(distinct_files) == 1:
            canonical_loc = min(locs, key=lambda item: int(item.rsplit(":", 1)[1]))
            aliases.setdefault(ns_key, canonical_loc)
        else:
            ambiguous_aliases.add(ns_key)
            aliases.pop(ns_key, None)
    if (cones or plan) and lang == "node" and candidate_root is not None:
        from . import public_entrypoints

        ep_node = public_entrypoints.resolve_public_entrypoints(Path(candidate_root), plan, "node")
        allowed_eps_node = set(ep_node.get("allowed_entrypoints") or ())
        for es_entry, es_name in zip(ep_node.get("es_entries") or (), ep_node.get("verified_es_names") or ()):
            if "(class)" in str(es_entry) and ":" in str(es_name):
                ep_rel, cls_nm = str(es_name).split(":", 1)
                exported_classes_node.add((ep_rel, cls_nm))
            if str(es_name) not in aliases:
                locs_es = resolve_candidate_symbol_locations(
                    Path(candidate_root), str(es_name), language="node", plan=plan
                )
                if locs_es:
                    aliases[str(es_name)] = locs_es[0].split("-", 1)[0]
    for name, key in aliases.items():
        if key in resolved and len(resolved[key]) == 1:
            aliases[name] = next(iter(resolved[key]))

    # Without a graph, private splits may inherit a unique retained directory owner.
    by_file, by_dir = {}, {}
    kept = set(((plan or {}).get("selection") or {}).get("kept", ()))
    retained = _plan_exact_retained_sources(plan)
    for cap in (plan or {}).get("capabilities") or ():
        cid = cap.get("id") if isinstance(cap, dict) else None
        if not isinstance(cid, str) or not cid or (kept and cid not in kept):
            continue
        for rel in cap.get("files") or cap.get("source_files") or ():
            path = _normalize_plan_rel(rel)
            if path in retained:
                by_file.setdefault(path, set()).add(cid)
                by_dir.setdefault(PurePosixPath(path).parent, set()).add(cid)

    seen, flagged, counts, result = set(), set(), {}, []
    for sid, wave, stats in sorted(responses, key=lambda r: (r[0], r[1])):
        reply = stats.get("parsed_resp")
        if stats.get("error") or stats.get("late_after_deadline") or not isinstance(reply, dict):
            continue
        hints = reply.get("review_signals")
        if not isinstance(hints, list):
            continue
        if len(hints) > _SIGNAL_LIMIT:
            _bump_drop("over_shard_signal_cap", len(hints) - _SIGNAL_LIMIT)
        scope = shards[sid]["shard"]
        modules = set(scope.get("assigned_modules") or ())
        caps = set(scope.get("assigned_capabilities") or ())
        capped_hints = hints[:_SIGNAL_LIMIT]
        for idx_h, hint in enumerate(capped_hints):
            if counts.get(sid, 0) >= _SIGNAL_LIMIT:
                _bump_drop("over_shard_signal_cap", len(capped_hints) - idx_h)
                break
            if not isinstance(hint, dict):
                _bump_drop("invalid_signal_schema")
                continue
            raw_keys = set(hint)
            if not {"target_symbol", "kind", "property"} <= raw_keys or not raw_keys <= {
                "target_symbol",
                "kind",
                "property",
                "guard_test_code",
            }:
                _bump_drop("invalid_signal_schema")
                continue
            raw_guard = hint.get("guard_test_code", "")
            if not isinstance(raw_guard, str):
                _bump_drop("invalid_signal_schema")
                continue
            raw_target_sym = hint["target_symbol"]
            sym = _sanitize_symbol(raw_target_sym, language=lang)
            kind, topic = hint["kind"], hint["property"]
            swift_selector_ok = bool(
                lang == "swift"
                and isinstance(raw_target_sym, str)
                and sym
                and re.fullmatch(
                    rf"{re.escape(sym)}\((?:`?[A-Za-z_][A-Za-z0-9_]*`?:)*\)",
                    raw_target_sym.strip(),
                )
            )
            if not sym or (sym != raw_target_sym and not swift_selector_ok):
                _bump_drop("invalid_signal_schema")
                continue
            perf = kind == "performance_lead"
            if kind not in _REVIEW_KINDS or topic not in (_PERF_PROPERTIES if perf else _REVIEW_PROPERTIES):
                _bump_drop("invalid_signal_schema")
                continue
            if (
                sym not in aliases
                and lang == "node"
                and exported_classes_node
                and candidate_root is not None
                and ":" in sym
            ):
                mod_p, tail_p = sym.split(":", 1)
                if "." in tail_p:
                    cls_p, meth_p = tail_p.split(".", 1)
                    if (
                        (mod_p, cls_p) in exported_classes_node
                        and meth_p
                        and not meth_p.startswith(("_", "#"))
                        and "." not in meth_p
                    ):
                        locs_m = resolve_candidate_symbol_locations(
                            Path(candidate_root), sym, language="node", plan=plan
                        )
                        if locs_m:
                            aliases[sym] = locs_m[0].split("-", 1)[0]
            if sym not in aliases and lang == "cpp" and ("::" in sym or ":" in sym):
                hdr_part, sym_tail = "", ""
                if "::" in sym and PurePosixPath(sym.split("::", 1)[0]).suffix.lower() in {
                    ".h",
                    ".hpp",
                    ".hh",
                    ".hxx",
                    ".cuh",
                }:
                    hdr_part, sym_tail = sym.split("::", 1)
                elif ":" in sym and "::" not in sym.split(":", 1)[0]:
                    cand_hdr, cand_tail = sym.split(":", 1)
                    if PurePosixPath(cand_hdr).suffix.lower() in {".h", ".hpp", ".hh", ".hxx", ".cuh"}:
                        hdr_part, sym_tail = cand_hdr, cand_tail
                norm_hdr = _normalize_plan_rel(hdr_part) if hdr_part else ""
                if (
                    norm_hdr
                    and sym_tail
                    and (norm_hdr in retained or norm_hdr in cand_file_set)
                    and sym_tail in aliases
                    and sym_tail not in ambiguous_aliases
                ):
                    leaf_ident = sym_tail.rsplit("::", 1)[-1].strip()
                    hdr_declares = candidate_root is None
                    if candidate_root is not None and leaf_ident:
                        hdr_fp = _resolve_nonsymlink_under(Path(candidate_root), norm_hdr)
                        if hdr_fp is not None:
                            try:
                                from . import differential_adapters

                                hdr_clean = differential_adapters._strip_c_style_comments(
                                    hdr_fp.read_text(encoding="utf-8", errors="ignore"),
                                    allow_backtick_strings=False,
                                    lang="cpp",
                                    mask_literals=True,
                                )
                                hdr_declares = bool(re.search(rf"\b{re.escape(leaf_ident)}\b", hdr_clean))
                            except OSError:
                                hdr_declares = False
                    if hdr_declares:
                        aliases[sym] = aliases[sym_tail]
            if sym not in aliases and lang == "terraform":
                hit_ambig = False
                for tf_al in sorted(_canonical_symbol_aliases(sym, "terraform")):
                    if tf_al in ambiguous_aliases:
                        hit_ambig = True
                    elif tf_al in aliases:
                        aliases[sym] = aliases[tf_al]
                        hit_ambig = False
                        break
                if sym not in aliases and hit_ambig:
                    ambiguous_aliases.add(sym)
            if sym not in aliases:
                _bump_drop("ambiguous_symbol" if sym in ambiguous_aliases else "unresolved_symbol")
                continue
            if lang == "python":
                *path_parts, member = sym.split(".")
                if not path_parts or any(p.startswith("_") for p in path_parts):
                    _bump_drop("private_symbol")
                    continue
                if member.startswith("_") and member not in ALLOWED_DUNDERS:
                    _bump_drop("private_symbol")
                    continue
            location = aliases[sym]
            path = PurePosixPath(location.rsplit(":", 1)[0])
            eligible = owners.get(location) or by_file.get(str(path), set())
            if not eligible and (
                (lang == "python" and path.name.startswith("_") and path.name != "__init__.py")
                or (lang != "python" and candidate_root is not None)
            ):
                eligible = by_dir.get(path.parent, set())
            if modules and not _matches_assigned_module(sym, modules, lang):
                mod_matched = False
                if lang != "python" and _matches_assigned_module(str(path), modules, lang):
                    mod_matched = True
                elif scope.get("cluster_mode") == "module_group" and (
                    str(path) in modules or str(path) in allowed_eps_node
                ):
                    mod_matched = True
                elif (
                    lang != "python"
                    and scope.get("cluster_mode") != "module_group"
                    and caps
                    and len(eligible) == 1
                    and not caps.isdisjoint(eligible)
                    and str(path) not in by_file
                ):
                    mod_matched = True
                if not mod_matched:
                    _bump_drop("out_of_shard_scope")
                    continue
            if caps and (len(eligible) != 1 or caps.isdisjoint(eligible)):
                _bump_drop("out_of_shard_scope")
                continue
            key = (location, kind, topic)
            if key in seen:
                _bump_drop("duplicate_signal")
                continue
            seen.add(key)
            counts[sid] = counts.get(sid, 0) + 1
            row = dict(target_symbol=sym, kind=kind, property=topic, shard=sid, wave=wave)
            if len(eligible) == 1 and (perf or kind == "possible_improvement"):
                row["capability"] = next(iter(eligible))
            if kind == "possible_improvement":
                row["candidate_location"] = location
                if include_guard_code and raw_guard.strip():
                    row["_guard_test_code"] = raw_guard
            if not perf:
                flagged.add(location)
            result.append(row)
    return result, {name for name, loc in aliases.items() if loc in flagged}


def measured_repair_leads(record, performance_feedback, capabilities=None):
    """A measured failure can make a lead relevant. A lead can never establish a failure."""
    if (not isinstance(record, dict) or not isinstance(performance_feedback, dict)
            or performance_feedback.get("status") != "failed"):
        return None
    slower = set()
    for finding in performance_feedback.get("findings") or ():
        if not isinstance(finding, dict) or not isinstance(finding.get("capabilities"), list):
            continue
        delta, limit = finding.get("slower_percent"), finding.get("allowed_percent")
        if all(type(v) in (int, float) and 0 <= v < math.inf for v in (delta, limit)) and delta > limit:
            slower.update(c for c in finding["capabilities"] if isinstance(c, str) and c)
    if capabilities:
        slower.intersection_update(capabilities)
    leads = []
    for hint in record.get("unverified_review_signals") or ():
        if not isinstance(hint, dict) or hint.get("kind") != "performance_lead":
            continue
        cap, topic, sym = hint.get("capability"), hint.get("property"), hint.get("target_symbol")
        if (not isinstance(cap, str) or cap not in slower or topic not in _PERF_PROPERTIES
                or not sym or sym != _sanitize_symbol(sym, language=record.get("language", "python"))):
            continue
        lead = {"capability": cap, "target_symbol": sym, "property": topic}
        if lead not in leads:
            leads.append(lead)
        if len(leads) >= _SIGNAL_LIMIT:
            break
    return {"guidance": prompts.text("author.feedback.differential_performance"), "leads": leads} if leads else None


def challenger_prompt(policy=None, *, fuzzing: bool | None = None) -> str:
    base = prompts.text("test_challenger.differential_audit_prompt")
    use_fuzz = bool(fuzzing) if fuzzing is not None else fuzzing_enabled(policy)
    if use_fuzz:
        return base + "\n\n" + prompts.text("test_challenger.differential_fuzzing_note")
    return base




def _hotspot_coverage_status(item: dict, hotspot_coverage: dict | None) -> str:
    """Classify one hotspot's sealed-check body coverage as ``uncovered``, ``covered``, or ``unknown``."""
    if not isinstance(hotspot_coverage, dict):
        return "unknown"
    merged_hits = hotspot_coverage.get("merged_hits")
    if not isinstance(merged_hits, dict):
        return "unknown"
    cand_rel = item.get("_cand_path") or item.get("path") or item.get("relpath")
    spans = item.get("_cand_body_spans")
    if not isinstance(cand_rel, str) or not cand_rel or not isinstance(spans, list) or not spans:
        return "unknown"
    file_hits = merged_hits.get(cand_rel) or set()
    for sp in spans:
        if isinstance(sp, (list, tuple)) and len(sp) == 2:
            lo, hi = int(sp[0]), int(sp[1])
            if any(lo <= ln <= hi for ln in file_hits):
                return "covered"
    if hotspot_coverage.get("complete"):
        return "uncovered"
    return "unknown"


def _collect_python_hotspot_coverage(
    candidate_root: Path,
    plan: dict,
    policy: dict,
    hotspot_files: list[str],
    *,
    scratch_dir: Path,
    prepared=None,
    dependency_dirs=None,
    deadline: float | None = None,
    budget_seconds: float = DEFAULT_COVERAGE_BUDGET_SECONDS,
    extra_checks: list[dict] | None = None,
    cache_path: Path | None = None,
) -> dict | None:
    """Collect bounded Python line hits on ``hotspot_files`` from retained non-performance sealed checks.

    Uses a ``sys.monitoring`` / ``sys.settrace`` coverage hook inside
    ``check_sandbox``. Only marks ``complete=True`` when 100% of retained non-performance checks
    (including ``candidate_checks`` and ``pytest`` executables) finish cleanly without timeout or bail;
    any partial run still returns ``merged_hits`` (classifying observed hits as ``covered`` and
    remaining hotspots conservatively as ``unknown`` rather than falsely ``uncovered``).
    """
    py_files = sorted({f for f in hotspot_files if isinstance(f, str) and f.lower().endswith(".py")})
    if not py_files:
        return None
    if deadline is not None and (float(deadline) - time.time()) < 180.0:
        return None

    manifest = plan.get("manifest") if isinstance(plan, dict) else None
    manifest_checks = (manifest.get("checks") or []) if isinstance(manifest, dict) else []
    if not isinstance(manifest_checks, list):
        manifest_checks = []

    plan_checks = plan.get("checks") if isinstance(plan, dict) else None
    retained_names: set[str] | None = None
    if isinstance(plan_checks, dict):
        # Assign unconditionally so an empty `retained` list never falls back to running retired checks.
        retained_names = {
            c["name"]
            for scope in ("retained", "count")
            for c in (plan_checks.get(scope) or [])
            if isinstance(c, dict) and isinstance(c.get("name"), str)
        }

    selected_checks: list[dict] = []
    seen_names: set[str] = set()
    for chk in manifest_checks:
        if not isinstance(chk, dict) or not isinstance(chk.get("name"), str):
            continue
        if chk.get("performance"):
            continue
        if retained_names is not None and chk["name"] not in retained_names:
            continue
        if chk["name"] not in seen_names:
            seen_names.add(chk["name"])
            selected_checks.append(chk)
    for chk in (extra_checks or ()):
        if not isinstance(chk, dict) or not isinstance(chk.get("name"), str):
            continue
        if chk.get("performance"):
            continue
        if chk["name"] not in seen_names:
            seen_names.add(chk["name"])
            selected_checks.append(chk)
    if not selected_checks:
        return None

    py_checks: list[dict] = []
    for chk in selected_checks:
        argv = chk.get("argv") or ()
        prog_stem = re.sub(r"(?i)\.exe$", "", Path(str(argv[0])).name) if argv else ""
        is_py = (
            bool(chk.get("scenario"))
            or bool(runtime_guard.PYTHON_NAME.fullmatch(prog_stem))
            or (core.pytest_program(argv) is not None)
        )
        if is_py:
            py_checks.append(chk)
    if not py_checks:
        return None

    # Run shortest-timeout checks first so fast unit suites finish within the coverage budget.
    py_checks.sort(key=lambda c: (float(c.get("timeout") or 60.0), str(c.get("name") or "")))

    cand_root_path = Path(candidate_root)
    all_cand_py_set: set[str] = set(py_files)
    for rel_cand in _retained_public_py_files(plan):
        if isinstance(rel_cand, str) and rel_cand.lower().endswith(".py"):
            all_cand_py_set.add(rel_cand)

    tree_scan_complete = True
    resource_hash_parts: list[str] = []
    scanned_files = 0
    _SKIP_WALK_DIRS = frozenset({".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"})
    try:
        for dirpath, dirnames, filenames in os.walk(cand_root_path, followlinks=False):
            dirnames[:] = sorted(
                d for d in dirnames if d not in _SKIP_WALK_DIRS and not d.startswith(".nanolize")
            )
            rel_dir = Path(dirpath).relative_to(cand_root_path).as_posix()
            for d_sub in list(dirnames):
                sub_p = Path(dirpath) / d_sub
                if sub_p.is_symlink():
                    tree_scan_complete = False
                    dirnames.remove(d_sub)
            for fname in sorted(filenames):
                if fname.startswith(".nanolize") or fname.endswith((".pyc", ".pyo")):
                    continue
                fpath = Path(dirpath) / fname
                if fpath.is_symlink() or not fpath.is_file():
                    tree_scan_complete = False
                    continue
                scanned_files += 1
                if scanned_files > 4096:
                    tree_scan_complete = False
                    break
                rel_w = fname if rel_dir == "." else f"{rel_dir}/{fname}"
                parts_w = rel_w.split("/")
                is_instr_py = (
                    rel_w.lower().endswith(".py")
                    and not any(
                        pt.startswith(".") or pt in ("tests", "test", "__pycache__", "build", "dist")
                        for pt in parts_w
                    )
                )
                if is_instr_py:
                    if len(all_cand_py_set) < 2048:
                        all_cand_py_set.add(rel_w)
                    else:
                        tree_scan_complete = False
                else:
                    h_res = _hash_candidate_path(cand_root_path, rel_w)
                    if h_res is None:
                        tree_scan_complete = False
                    else:
                        resource_hash_parts.append(f"{rel_w}:{h_res}")
            if not tree_scan_complete and scanned_files > 4096:
                break
    except OSError:
        tree_scan_complete = False

    tracked_py_files = sorted(all_cand_py_set)
    cur_file_hashes: dict[str, str] = {}
    for rel_f in tracked_py_files:
        h_f = _hash_candidate_path(cand_root_path, rel_f)
        if h_f is not None:
            cur_file_hashes[rel_f] = h_f
        elif (cand_root_path / rel_f).exists():
            tree_scan_complete = False

    resource_tree_sig = hashlib.sha256("\n".join(resource_hash_parts).encode("utf-8")).hexdigest()
    _TRANSIENT_ENV_KEYS = frozenset({
        "TMPDIR", "TEMP", "TMP", "PYTEST_CURRENT_TEST", "PYTEST_XDIST_WORKER", "SHLVL", "_", "PWD", "OLDPWD",
    })
    ambient_env_items = sorted(
        (str(k), str(v))
        for k, v in os.environ.items()
        if k not in _TRANSIENT_ENV_KEYS and not str(k).startswith("NANOLIZE_COV_")
    )
    dep_sig_items: list[list[str]] = []
    if isinstance(dependency_dirs, (list, tuple)):
        for d_ent in dependency_dirs:
            if isinstance(d_ent, dict):
                dep_sig_items.append([str(d_ent.get("path") or ""), str(d_ent.get("directory") or "")])
            elif isinstance(d_ent, (list, tuple)) and len(d_ent) >= 2:
                dep_sig_items.append([str(d_ent[0]), str(d_ent[1])])
    manifest_env_sig = {
        k: manifest.get(k)
        for k in ("env", "environment", "prepare", "python", "dependency_directories", "resources")
        if isinstance(manifest, dict) and k in manifest
    }
    policy_env_sig = {
        k: (policy or {}).get(k)
        for k in ("env", "check_env", "sandbox", "python")
        if isinstance(policy, dict) and k in (policy or {})
    }
    checks_sig = hashlib.sha256(
        json.dumps(
            {
                "checks": py_checks,
                "resource_tree_sig": resource_tree_sig,
                "ambient_env": ambient_env_items,
                "dependency_dirs": dep_sig_items,
                "prepared": bool(prepared),
                "manifest_env": manifest_env_sig,
                "policy_env": policy_env_sig,
            },
            sort_keys=True,
            default=str,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    reused_by_check: dict[str, dict[str, set[int]]] = {}
    if tree_scan_complete and cache_path is not None and Path(cache_path).is_file():
        try:
            cached_obj = json.loads(Path(cache_path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cached_obj = None
        if (
            isinstance(cached_obj, dict)
            and cached_obj.get("schema") == 2
            and cached_obj.get("tree_scan_complete") is True
            and cached_obj.get("checks_signature") == checks_sig
            and cached_obj.get("resource_tree_signature") == resource_tree_sig
            and isinstance(cached_obj.get("file_hashes"), dict)
            and isinstance(cached_obj.get("tracked_files"), list)
            and isinstance(cached_obj.get("per_check"), dict)
        ):
            prev_hashes = {str(k): str(v) for k, v in cached_obj["file_hashes"].items() if isinstance(k, str) and isinstance(v, str)}
            prev_tracked = {str(x) for x in cached_obj["tracked_files"] if isinstance(x, str)}
            if set(cur_file_hashes) == set(prev_hashes) and set(py_files) <= prev_tracked:
                modified_files = {f for f, hv in cur_file_hashes.items() if prev_hashes.get(f) != hv}
                globally_executed_py = {
                    str(fk)
                    for ce_v in cached_obj["per_check"].values()
                    if isinstance(ce_v, dict) and ce_v.get("clean") is True and isinstance(ce_v.get("hits"), dict)
                    for fk in ce_v["hits"].keys()
                    if isinstance(fk, str)
                }
                unexecuted_modified = modified_files - globally_executed_py
                for chk in py_checks:
                    cname = str(chk["name"])
                    cent = cached_obj["per_check"].get(cname)
                    if not isinstance(cent, dict) or cent.get("clean") is not True:
                        continue
                    raw_hits = cent.get("hits")
                    if not isinstance(raw_hits, dict):
                        continue
                    raw_opened = cent.get("opened")
                    opened_set = (
                        {str(x) for x in raw_opened if isinstance(x, str)}
                        if isinstance(raw_opened, list)
                        else set()
                    )
                    touched = {str(k) for k in raw_hits.keys() if isinstance(k, str)} | opened_set
                    if modified_files and (bool(unexecuted_modified) or not touched or bool(touched & modified_files)):
                        continue
                    reused_by_check[cname] = {
                        str(rf): {int(ln) for ln in lns if type(ln) is int and ln > 0}
                        for rf, lns in raw_hits.items()
                        if isinstance(rf, str) and isinstance(lns, list)
                    }

    eff_budget = float(budget_seconds)
    if deadline is not None:
        eff_budget = min(eff_budget, max(5.0, float(deadline) - time.time() - 120.0))
    cov_deadline_mono = time.monotonic() + eff_budget
    cov_deadline_wall = time.time() + eff_budget

    checks_to_run = [chk for chk in py_checks if str(chk["name"]) not in reused_by_check]
    attempted = len(reused_by_check)
    any_timed_out = False
    timed_out_checks: set[str] = set()
    failed_checks: set[str] = set()
    fresh_by_check: dict[str, dict[str, set[int]]] = {}
    fresh_opened_by_check: dict[str, set[str]] = {}
    fresh_armed: set[str] = set()
    fresh_bailed: dict[str, str] = {}

    if checks_to_run:
        cov_hook = prepare_coverage_hook(scratch_dir, tracked_py_files)
        if cov_hook is None:
            return None
        holder = None
        try:
            holder, copy_root = _make_copy(candidate_root, scratch_dir, prepared=prepared)
            for chk in checks_to_run:
                rem = cov_deadline_mono - time.monotonic()
                if rem <= 2.0:
                    break
                chk_cwd = str(chk.get("cwd") or "").strip()
                if chk_cwd and chk_cwd not in (".", "./"):
                    # Subdirectory cwd shifts os.getcwd() inside _COVERAGE_SITECUSTOMIZE; skip without
                    # counting as attempted so `complete` stays False rather than misreporting "uncovered".
                    continue
                attempted += 1
                prep_cov = _prepare_check(
                    chk,
                    policy or {},
                    cov_deadline_wall,
                    dependency_dirs=dependency_dirs,
                    manifest=manifest,
                )
                prep_cov["timeout"] = min(float(prep_cov.get("timeout") or 30.0), max(5.0, rem))
                prep_cov = wrap_check_for_coverage(prep_cov, cov_hook[0], cov_hook[1], tracked_py_files)
                run_res = _run_in_sandbox(copy_root, prep_cov, manifest=manifest)
                cname_run = str(chk["name"])
                if not isinstance(run_res, dict):
                    failed_checks.add(cname_run)
                elif run_res.get("timed_out") or run_res.get("status") in ("timed_out", "timeout"):
                    any_timed_out = True
                    timed_out_checks.add(cname_run)
                elif run_res.get("exit_code") != 0:
                    failed_checks.add(cname_run)
            fresh_by_check, _, fresh_armed, fresh_bailed = collect_check_coverage_health(cov_hook[1])
            for p_hit in Path(cov_hook[1]).glob("pyhits-*.json"):
                try:
                    p_obj = json.loads(p_hit.read_text(encoding="utf-8", errors="replace"))
                except (OSError, ValueError):
                    continue
                if isinstance(p_obj, dict) and isinstance(p_obj.get("check"), str) and isinstance(p_obj.get("opened"), list):
                    fresh_opened_by_check.setdefault(p_obj["check"], set()).update(
                        str(x) for x in p_obj["opened"] if isinstance(x, str)
                    )
        except Exception:
            return None
        finally:
            if holder is not None:
                shutil.rmtree(holder, ignore_errors=True)
            shutil.rmtree(cov_hook[0], ignore_errors=True)

    merged: dict[str, set[int]] = {}
    combined_by_check: dict[str, dict[str, set[int]]] = {**reused_by_check, **fresh_by_check}
    for cname_m, fmap in combined_by_check.items():
        if cname_m in failed_checks or cname_m in timed_out_checks or cname_m in fresh_bailed:
            continue
        for rel_k, lines_k in fmap.items():
            if lines_k:
                merged.setdefault(rel_k, set()).update(lines_k)
    armed = set(reused_by_check.keys()) | fresh_armed
    bailed = fresh_bailed

    if tree_scan_complete and cache_path is not None:
        try:
            per_check_out: dict[str, dict] = {}
            for cname, fmap in combined_by_check.items():
                is_clean_chk = (
                    (cname in armed)
                    and (cname not in bailed)
                    and (cname not in timed_out_checks)
                    and (cname not in failed_checks)
                )
                if is_clean_chk:
                    prev_cent = (
                        cached_obj["per_check"].get(cname)
                        if cname in reused_by_check and isinstance(cached_obj, dict) and isinstance(cached_obj.get("per_check"), dict)
                        else None
                    )
                    opened_out = (
                        sorted(fresh_opened_by_check.get(cname, set()))
                        if cname not in reused_by_check
                        else sorted(str(x) for x in ((prev_cent or {}).get("opened") or ()) if isinstance(x, str))
                    )
                    per_check_out[cname] = {
                        "clean": True,
                        "hits": {rf: sorted(lns) for rf, lns in fmap.items() if lns},
                        "opened": opened_out,
                    }
            _atomic_write_text(
                Path(cache_path),
                json.dumps(
                    {
                        "schema": 2,
                        "tree_scan_complete": True,
                        "checks_signature": checks_sig,
                        "resource_tree_signature": resource_tree_sig,
                        "tracked_files": tracked_py_files,
                        "file_hashes": cur_file_hashes,
                        "per_check": per_check_out,
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            )
        except OSError:
            pass

    complete = (
        tree_scan_complete
        and len(py_checks) == len(selected_checks)
        and attempted == len(py_checks)
        and not any_timed_out
        and len(failed_checks) == 0
        and len(bailed) == 0
        and len(armed) == len(py_checks)
    )
    return {
        "merged_hits": merged,
        "complete": complete,
        "total_checks": len(selected_checks),
        "python_checks": len(py_checks),
        "attempted_checks": attempted,
        "reused_cached_checks": len(reused_by_check),
        "armed_checks": len(armed),
        "bailed_checks": len(bailed),
        "failed_checks": len(failed_checks),
        "any_timed_out": any_timed_out,
    }


def _canonical_symbol_aliases(sym: str, language: str) -> set[str]:
    """Return exact and canonical namespace/file-stripped aliases for cross-round symbol matching."""
    if not sym:
        return set()
    aliases = {sym}
    if language in ("rust", "cpp") and "::" in sym:
        parts = [p for p in sym.split("::") if p]
        if len(parts) >= 2:
            # Strip leading file path (`src/lib.rs::Type::fn`, `include/a.hpp::ns::Type::fn`) or crate prefix (`sample_crate::Type::fn`).
            tail = "::".join(parts[1:])
            aliases.add(tail)
            if len(parts) >= 3:
                aliases.add("::".join(parts[-2:]))
    elif language == "node" and ":" in sym:
        path_part, sym_part = sym.split(":", 1)
        if sym_part:
            aliases.add(sym_part)
            base = path_part.rsplit("/", 1)[-1]
            if base:
                aliases.add(f"{base}:{sym_part}")
    elif language == "swift":
        base_sw = sym.split("(", 1)[0].strip()
        if base_sw:
            aliases.add(base_sw)
            if ":" in base_sw:
                _, tail_sw = base_sw.split(":", 1)
                if tail_sw:
                    aliases.add(tail_sw)
            elif "." in base_sw:
                parts_sw = [p for p in base_sw.split(".") if p]
                if len(parts_sw) >= 2:
                    aliases.add(".".join(parts_sw[1:]))
                if len(parts_sw) >= 3:
                    aliases.add(".".join(parts_sw[-2:]))
    elif language == "terraform":
        from . import hcl_oracle

        mod_part, tail_tf = ("", sym)
        if ":" in sym:
            mod_part, tail_tf = sym.split(":", 1)
            if tail_tf:
                aliases.add(tail_tf)
        norm_parts = hcl_oracle.normalize_hcl_symbol_parts(tail_tf)
        if norm_parts:
            canon_tail = ".".join(norm_parts)
            aliases.add(canon_tail)
            if mod_part:
                aliases.add(f"{mod_part}:{canon_tail}")
            if len(norm_parts) == 3 and norm_parts[0] == "resource":
                short_res = f"{norm_parts[1]}.{norm_parts[2]}"
                aliases.add(short_res)
                if mod_part:
                    aliases.add(f"{mod_part}:{short_res}")
            elif len(norm_parts) == 2 and norm_parts[0] == "variable":
                short_var = f"var.{norm_parts[1]}"
                aliases.add(short_var)
                if mod_part:
                    aliases.add(f"{mod_part}:{short_var}")
    return aliases


def _hotspot_candidate_def_id(raw: dict) -> str | None:
    """Return canonical candidate underlying definition location ``<cand_file>:<start_line>`` when available."""
    cpath = _normalize_plan_rel(str(raw.get("_cand_path") or ""))
    if not cpath:
        return None
    def_ln = raw.get("_cand_def_line")
    if isinstance(def_ln, int) and def_ln >= 1:
        return f"{cpath}:{def_ln}"
    spans = raw.get("_cand_body_spans")
    if isinstance(spans, list) and spans:
        first = spans[0]
        if isinstance(first, (list, tuple)) and first:
            try:
                st_ln = int(first[0])
            except (TypeError, ValueError):
                st_ln = 0
            if st_ln >= 1:
                return f"{cpath}:{st_ln}"
    return None


def _compatibility_probe_hint(raw: dict) -> str | None:
    """Map AST semantic/branch drift signals to concrete negative/compatibility probe dimensions."""
    sigs = set(raw.get("signals") or ())
    hints: list[str] = []
    if "delegation_kwarg_widened" in sigs or "tensor_meta_dropped" in sigs:
        hints.append("negative_type_or_kwarg_rejection")
    if (
        "except_catch_widened" in sigs
        or "except_catch_replaced" in sigs
        or "try_attr_replaced_by_hasattr" in sigs
        or "exception_or_context_dropped" in sigs
    ):
        hints.append("exception_propagation_and_short_container")
    if "first_index_replaced_by_default_iter" in sigs or "protocol_attr_dropped" in sigs or "none_identity_coerced" in sigs:
        hints.append("callback_arity_or_none_protocol")
    if not hints:
        return None
    return hints[0] if len(hints) == 1 else "+".join(hints)


def _dedupe_hotspots_by_candidate_definition(
    items: list[dict] | None,
    *,
    key_field: str = "qualified",
) -> list[dict]:
    """Collapse re-exported hotspot aliases pointing to the exact same ``(cand_file, def_start_line)``."""
    if not items:
        return []
    out: list[dict] = []
    by_def_idx: dict[str, int] = {}
    for raw in items:
        if not isinstance(raw, dict):
            continue
        def_id = _hotspot_candidate_def_id(raw)
        if not def_id:
            out.append(raw)
            continue
        q_str = str(raw.get(key_field) or raw.get("symbol") or raw.get("module") or "").strip()
        if def_id not in by_def_idx:
            by_def_idx[def_id] = len(out)
            out.append(dict(raw))
            continue
        existing = out[by_def_idx[def_id]]
        ex_q = str(existing.get(key_field) or existing.get("symbol") or existing.get("module") or "").strip()
        # Keep shortest canonical qualified path as primary and preserve all secondary paths in `public_aliases`.
        aliases = list(existing.get("public_aliases") or [])
        if q_str and q_str != ex_q:
            if ex_q and (len(q_str) < len(ex_q) or (len(q_str) == len(ex_q) and q_str < ex_q)):
                if ex_q not in aliases:
                    aliases.append(ex_q)
                existing[key_field] = q_str
                if "module" in raw:
                    existing["module"] = raw["module"]
                if "symbol" in raw:
                    existing["symbol"] = raw["symbol"]
                if "capability" in raw and raw["capability"]:
                    existing["capability"] = raw["capability"]
            elif q_str not in aliases:
                aliases.append(q_str)
        if aliases:
            existing["public_aliases"] = aliases
        if "signals" in existing or "signals" in raw:
            existing["signals"] = list(dict.fromkeys([*(existing.get("signals") or ()), *(raw.get("signals") or ())]))
        if "drift_score" in existing or "drift_score" in raw:
            existing["drift_score"] = max(int(existing.get("drift_score") or 1), int(raw.get("drift_score") or 1))
        for num_k in ("original_branches", "orig_branches", "new_literal_count"):
            if num_k in existing or num_k in raw:
                existing[num_k] = max(int(existing.get(num_k) or 0), int(raw.get(num_k) or 0))
    return out


def prioritize_hotspots(
    items: list[dict] | None,
    *,
    kind: str,
    limit: int,
    language: str = "python",
    demoted_targets: set[str] | None = None,
    prior_probed_targets: set[str] | None = None,
    hotspot_coverage: dict | None = None,
    key_field: str = "qualified",
    round_no: int = 1,
) -> list[dict]:
    """Deterministic tiered severity + cross-module round-robin ranking for white-box hotspots.

    Eliminates alphabetical ``[:15]`` starvation and re-export alias slot inflation:
      1. Deduplicates re-exported symbols sharing an identical candidate ``(cand_file, def_start_line)``.
      2. Separates priority tiers ``(fresh, coverage_tier)`` strictly:
         fresh+uncovered > fresh+unknown > fresh+covered > previously-probed/ratcheted.
    """
    if not items or limit <= 0:
        return []
    deduped_items = _dedupe_hotspots_by_candidate_definition(items, key_field=key_field)
    if not deduped_items:
        return []
    demoted: set[str] = set()
    for d in (demoted_targets or ()):
        if isinstance(d, str) and d:
            demoted.update(_canonical_symbol_aliases(d, language))
    probed_only: set[str] = set()
    for p in (prior_probed_targets or ()):
        if isinstance(p, str) and p:
            probed_only.update(_canonical_symbol_aliases(p, language))
    cov_tier_map = {"uncovered": 2, "unknown": 1, "covered": 0}
    has_cov = isinstance(hotspot_coverage, dict) and isinstance(hotspot_coverage.get("merged_hits"), dict)

    tiered_buckets: dict[tuple[int, int], dict[tuple[str, str], list[tuple[tuple, str, dict]]]] = {}

    for raw in deduped_items:
        if not isinstance(raw, dict):
            continue
        ident = _sanitize_symbol(str(raw.get(key_field) or raw.get("symbol") or raw.get("module") or ""), language=language)
        raw_sym = _sanitize_symbol(str(raw.get("symbol") or ""), language=language)
        item_aliases = _canonical_symbol_aliases(ident, language)
        if raw_sym and ("::" in raw_sym or "." in raw_sym):
            item_aliases.update(_canonical_symbol_aliases(raw_sym, language))
        for pub_al in (raw.get("public_aliases") or ()):
            san_al = _sanitize_symbol(str(pub_al), language=language)
            if san_al:
                item_aliases.update(_canonical_symbol_aliases(san_al, language))
        is_demoted = bool(item_aliases & demoted)
        is_prior_probed = bool(item_aliases & probed_only)
        fresh = 0 if is_demoted else 1
        cov_status = (
            _hotspot_coverage_status(raw, hotspot_coverage)
            if kind in ("branch_reductions", "semantic_drifts", "suspected_hardcoding")
            else "unknown"
        )
        cov_tier = cov_tier_map.get(cov_status, 1) if is_demoted is False else 0

        if kind == "branch_reductions":
            ob = int(raw.get("original_branches", raw.get("orig_branches", 0)) or 0)
            cb = int(raw.get("candidate_branches", raw.get("cand_branches", 0)) or 0)
            drop = max(0, ob - cb)
            ratio_milli = int(round((drop * 1000) / max(1, ob)))
            gran_rank = 1 if raw.get("granularity") in ("method", "function") else 0
            missing_rank = 1 if raw.get("candidate_missing") else 0
            sev_key = (missing_rank, drop, ratio_milli, gran_rank, ob)
        elif kind == "semantic_drifts":
            dscore = int(raw.get("drift_score", 1) or 1)
            nsigs = len(raw.get("signals") or ())
            gran_rank = 1 if raw.get("granularity") in ("method", "function") else 0
            ob = int(raw.get("original_branches", 0) or 0)
            sev_key = (dscore, nsigs, gran_rank, ob)
        elif kind == "suspected_hardcoding":
            lits = int(raw.get("new_literal_count", 0) or 0)
            sev_key = (lits,)
        else:
            sev_key = (0,)

        clean = {k: v for k, v in raw.items() if not k.startswith("_") and k != "orig_signature"}
        if kind == "branch_reductions" and "original_branches" not in clean and "orig_branches" in clean:
            clean["original_branches"] = clean.pop("orig_branches")
            clean["candidate_branches"] = clean.pop("cand_branches", 0)
        if has_cov and kind in ("branch_reductions", "semantic_drifts", "suspected_hardcoding"):
            clean["sealed_coverage"] = cov_status
        if kind in ("branch_reductions", "semantic_drifts"):
            chint = _compatibility_probe_hint(raw)
            if chint:
                clean["compatibility_probe_hint"] = chint
        if is_demoted:
            clean["previously_probed"] = True
            if is_prior_probed:
                clean["probe_status"] = "prior_clean_rotate_negative_dims"
                clean["suggested_probe_axes"] = [
                    "invalid_arg_rejection",
                    "exception_propagation",
                    "callback_arity_or_iterator_exhaustion",
                ]

        bucket_id = (str(raw.get("capability") or ""), str(raw.get("module") or raw.get("relpath") or raw.get("path") or ""))
        tie = str(raw.get(key_field) or raw.get("symbol") or raw.get("module") or "")
        tiered_buckets.setdefault((fresh, cov_tier), {}).setdefault(bucket_id, []).append((sev_key, tie, clean))

    selected: list[dict] = []
    for tier_key in sorted(tiered_buckets.keys(), reverse=True):
        buckets = tiered_buckets[tier_key]
        for bkey in buckets:
            buckets[bkey].sort(key=lambda tup: (tuple(-x for x in tup[0]), tup[1]))
        ordered_bkeys = sorted(
            buckets.keys(),
            key=lambda bkey: (tuple(-x for x in buckets[bkey][0][0]), bkey),
        )
        pos = {bkey: 0 for bkey in ordered_bkeys}
        while len(selected) < limit:
            progressed = False
            for bkey in ordered_bkeys:
                idx = pos[bkey]
                blist = buckets[bkey]
                if idx < len(blist):
                    selected.append(blist[idx][2])
                    pos[bkey] = idx + 1
                    progressed = True
                    if len(selected) >= limit:
                        break
            if not progressed:
                break
        if len(selected) >= limit:
            break
    return selected


def _item_module_name(item: dict, language: str = "python") -> str:
    """Return the canonical module/file identifier of a ``surface_diff`` item."""
    mod = str(item.get("module") or item.get("relpath") or item.get("path") or "").strip()
    if mod:
        return mod
    qual = str(item.get("qualified") or item.get("symbol") or "").strip()
    if language == "python" and "." in qual:
        return qual.rsplit(".", 1)[0]
    if language == "node" and ":" in qual:
        return qual.split(":", 1)[0]
    if language in ("rust", "cpp") and "::" in qual:
        return qual.split("::", 1)[0]
    return qual


def _top_level_subpackage_key(item: dict, language: str = "python") -> str:
    """Extract top-level subpackage directory key (only when nested >= 2 levels deep)."""
    mod = _item_module_name(item, language)
    path = str(item.get("path") or item.get("relpath") or "").strip()
    if language == "python":
        parts = [p for p in mod.split(".") if p]
        if len(parts) >= 3:
            return f"{parts[0]}.{parts[1]}"
        return ""
    if path and "/" in path:
        pparts = [p for p in path.split("/") if p]
        if len(pparts) >= 3:
            return f"{pparts[0]}/{pparts[1]}"
        return ""
    if language in ("rust", "cpp") and "::" in mod:
        parts = [p for p in mod.split("::") if p]
        if len(parts) >= 2:
            return parts[0]
    return ""


def _plan_capability_modules(plan: dict | None, language: str = "python") -> dict[str, set[str]]:
    """Map ``capability_id -> set[module_name]`` for rewritable files from ``plan["capabilities"]``."""
    cap_mods: dict[str, set[str]] = {}
    if not isinstance(plan, dict):
        return cap_mods
    readonly_files = _verifier_readonly_files(plan)
    for cap in (plan.get("capabilities") or ()):
        if not isinstance(cap, dict):
            continue
        cid = cap.get("id")
        if not isinstance(cid, str) or not cid:
            continue
        bucket = cap_mods.setdefault(cid, set())
        for rel in (cap.get("files") or ()):
            if not isinstance(rel, str) or not rel:
                continue
            norm_rel = _normalize_plan_rel(rel)
            if norm_rel and norm_rel in readonly_files:
                continue
            if language == "python" and rel.endswith(".py"):
                m = _relpath_to_module(rel)
                if m:
                    bucket.add(m)
            elif language != "python":
                bucket.add(rel)
    return cap_mods


def plan_stage_b_shards(
    surface_diff: dict,
    plan: dict,
    *,
    remaining_slots: int,
    max_shards: int = DEFAULT_STAGE_B_MAX_SHARDS,
    language: str = "python",
    demoted_targets: set[str] | None = None,
    covered_static_targets: set[str] | None = None,
    stage_a_rejected_on_original: set[str] | None = None,
    graph_contract_strict: bool = False,
    merge_light_shards: bool = True,
    round_no: int = 1,
    unchanged_verified_caps: set[str] | None = None,
    last_audited_rounds: dict[str, int] | None = None,
    unchanged_shard_rotation: bool = True,
    rotation_audit_ratio: float = 0.25,
    max_skip_rounds: int = 1,
    candidate_files: list[str] | None = None,
    candidate_source_lines: int | None = None,
    adaptive_size_coalesce: bool = False,
    calibrate_slots: bool = True,
) -> list[dict]:
    """Adaptively partition Stage B into 1..K capability-cohesive shards.

    Automatically stays at ``K=1`` for small repos / single-capability toy suites (<6 fresh hotspots,
    <2 clusters, ``remaining_slots < 4``, or compact codebases under ``adaptive_size_coalesce``)
    so small repos incur zero duplicate multi-session token burn.
    """
    if (
        adaptive_size_coalesce
        and max_shards == "auto"
        and isinstance(candidate_source_lines, int)
        and not isinstance(candidate_source_lines, bool)
        and 0 < candidate_source_lines < 2400
    ):
        calibrated_slots = (
            min(int(remaining_slots), max(4, min(8, (candidate_source_lines + 199) // 200)))
            if calibrate_slots
            else int(remaining_slots)
        )
        if candidate_source_lines <= 1350:
            return [{
                "shard_id": 1,
                "shard_total": 1,
                "slots": max(1, calibrated_slots),
                "assigned_capabilities": [],
                "assigned_modules": [],
                "cluster_mode": "single",
                "weight": 0,
            }]
        remaining_slots = calibrated_slots
        max_shards = 2
    single = [{
        "shard_id": 1,
        "shard_total": 1,
        "slots": max(1, int(remaining_slots)),
        "assigned_capabilities": [],
        "assigned_modules": [],
        "cluster_mode": "single",
        "weight": 0,
    }]
    is_per_cap = max_shards in ("auto", "per_capability")
    eff_max_shards = MAX_STAGE_B_SHARDS if is_per_cap else int(max_shards)
    min_slots_for_sharding = 2 if is_per_cap else 4
    if eff_max_shards <= 1 or int(remaining_slots) < min_slots_for_sharding or not isinstance(surface_diff, dict):
        return single

    demoted: set[str] = set()
    for d in (demoted_targets or ()):
        if isinstance(d, str) and d:
            demoted.update(_canonical_symbol_aliases(d, language))
    skip_uncovered = {
        _sanitize_symbol(s, language=language)
        for s in (set(covered_static_targets or ()) | set(stage_a_rejected_on_original or ()))
        if _sanitize_symbol(s, language=language)
    }

    buckets: list[tuple[str, str]] = [
        ("branch_reductions", "qualified"),
        ("semantic_drifts", "qualified"),
        ("suspected_hardcoding", "qualified"),
        ("narrowed_signatures", "qualified"),
    ]
    if not graph_contract_strict:
        buckets.extend([
            ("missing_public_modules", "module"),
            ("missing_public_symbols", "qualified"),
        ])

    readonly_files = _verifier_readonly_files(plan)
    readonly_caps = _verifier_readonly_capabilities(plan, readonly_files)

    fresh_items: list[tuple[dict, int]] = []
    demoted_items_by_cap: dict[str, set[str]] = {}
    seen_shard_def_ids: set[str] = set()
    seen_shard_quals: set[str] = set()
    seen_shard_class_prefixes: set[str] = set()
    for bname, kfield in buckets:
        for item in (surface_diff.get(bname) or ()):
            if not isinstance(item, dict):
                continue
            if readonly_files and _is_surface_item_readonly(item, readonly_files, language=language):
                continue
            item_cap = str(item.get("capability") or "")
            if item_cap and item_cap in readonly_caps:
                continue
            if bname == "semantic_drifts" and int(item.get("drift_score", 1) or 1) < 2:
                # Only count high-confidence semantic drifts (>=2) toward sharding threshold so
                # trivial body formatting differences in tiny repos do not force multi-sharding.
                continue
            ident = _sanitize_symbol(str(item.get(kfield) or item.get("symbol") or item.get("module") or ""), language=language)
            if bname in ("branch_reductions", "semantic_drifts"):
                if ident and (
                    ident in seen_shard_quals
                    or any(ident.startswith(cp + ".") for cp in seen_shard_class_prefixes)
                ):
                    continue
            def_id = _hotspot_candidate_def_id(item)
            if def_id:
                if def_id in seen_shard_def_ids:
                    continue
                seen_shard_def_ids.add(def_id)
            if bname in ("branch_reductions", "semantic_drifts") and ident:
                seen_shard_quals.add(ident)
                if bname == "branch_reductions" and item.get("granularity") == "class":
                    seen_shard_class_prefixes.add(ident)
            if bname in ("narrowed_signatures", "missing_public_modules", "missing_public_symbols") and ident in skip_uncovered:
                continue
            if ident and (_canonical_symbol_aliases(ident, language) & demoted):
                cid_d = str(item.get("capability") or "core")
                m_d = _item_module_name(item, language)
                s_d = demoted_items_by_cap.setdefault(cid_d, set())
                if m_d:
                    s_d.add(m_d)
                continue
            if bname == "branch_reductions":
                ob = int(item.get("original_branches", item.get("orig_branches", 0)) or 0)
                cb = int(item.get("candidate_branches", item.get("cand_branches", 0)) or 0)
                w = max(1, ob - cb) + (3 if item.get("candidate_missing") else 0)
            elif bname == "semantic_drifts":
                w = max(1, min(4, int(item.get("drift_score", 2) or 2) // 2))
            elif bname == "suspected_hardcoding":
                w = max(1, int(item.get("new_literal_count", 1) or 1))
            else:
                w = 2
            fresh_items.append((item, w))

    if len(fresh_items) < 6 and not is_per_cap:
        return single

    # Group by capability first (natural import-cohesive domain).
    cap_clusters: dict[str, dict] = {}
    for item, w in fresh_items:
        cid = str(item.get("capability") or "core")
        c = cap_clusters.setdefault(cid, {"weight": 0, "count": 0, "caps": {cid}, "mods": set()})
        c["weight"] += w
        c["count"] += 1
        m = _item_module_name(item, language)
        if m:
            c["mods"].add(m)
    # Never hard-skip capabilities whose hotspots were all `prior_probed_clean`: retain low weight=1
    # so they receive ~20% dimension-rotation coverage rather than 0 sessions.
    for cid_d, mods_d in demoted_items_by_cap.items():
        if cid_d not in cap_clusters:
            cap_clusters[cid_d] = {"weight": 1, "count": 0, "caps": {cid_d}, "mods": set(mods_d)}
        else:
            cap_clusters[cid_d]["mods"].update(mods_d)

    cluster_mode = "capability"
    clusters = cap_clusters
    plan_cap_mods = _plan_capability_modules(plan, language)
    if len(cap_clusters) >= 2 or is_per_cap:
        # Ensure multi-shard capability partitioning is a COMPLETE cover of all kept
        # external capabilities with retained source files—even those with 0 static hotspots
        # (e.g. branch-preserving or protocol bugs)—so `_is_proposal_in_shard_scope` never
        # creates a permanent multi-shard blind spot.
        kept_caps = set((plan.get("selection") or {}).get("kept") or ()) if isinstance(plan, dict) else set()
        for cap in ((plan.get("capabilities") or ()) if isinstance(plan, dict) else ()):
            if not isinstance(cap, dict):
                continue
            cid = cap.get("id")
            if not isinstance(cid, str) or not cid or cid in cap_clusters:
                continue
            if kept_caps and cid not in kept_caps:
                continue
            if cid in readonly_caps:
                continue
            if cap.get("surface") == "internal":
                continue
            cmods = plan_cap_mods.get(cid)
            if not cmods:
                continue
            cap_clusters[cid] = {"weight": 1, "count": 0, "caps": {cid}, "mods": set(cmods)}
    if len(cap_clusters) <= 1:
        # Single coarse capability fallback: split by top-level subpackage directory ONLY if >= 3 exist.
        sub_clusters: dict[str, dict] = {}
        for item, w in fresh_items:
            skey = _top_level_subpackage_key(item, language)
            if not skey:
                continue
            c = sub_clusters.setdefault(skey, {"weight": 0, "count": 0, "caps": set(), "mods": {skey}})
            c["weight"] += w
            c["count"] += 1
            cid = str(item.get("capability") or "")
            if cid:
                c["caps"].add(cid)
            m = _item_module_name(item, language)
            if m:
                c["mods"].add(m)
        if len(sub_clusters) >= 3:
            cluster_mode = "subpackage"
            clusters = sub_clusters
        else:
            # Flat single-capability large-repository fallback (e.g. >=5 rewritten modules and >=12 hotspots
            # all under one flat package directory): partition by module groups into 2..3 balanced shards
            # so a single session is not forced to audit an entire multi-file codebase under one timeout.
            mod_clusters: dict[str, dict] = {}
            single_caps = set(cap_clusters.keys()) or (
                set((plan.get("selection") or {}).get("kept") or ()) if isinstance(plan, dict) else set()
            )
            for item, w in fresh_items:
                m = _item_module_name(item, language)
                if not m:
                    continue
                c = mod_clusters.setdefault(m, {"weight": 0, "count": 0, "caps": set(single_caps), "mods": {m}})
                c["weight"] += w
                c["count"] += 1
                cid = str(item.get("capability") or "")
                if cid:
                    c["caps"].add(cid)
            eff_cand_files = (
                list(candidate_files)
                if candidate_files is not None
                else (list(plan.get("candidate_files") or ()) if isinstance(plan, dict) else [])
            )
            if eff_cand_files:
                for cf in eff_cand_files:
                    if not isinstance(cf, str) or not cf:
                        continue
                    norm_cf = _normalize_plan_rel(cf)
                    if norm_cf and norm_cf in readonly_files:
                        continue
                    cm = (
                        _relpath_to_module(cf)
                        if (language == "python" and cf.endswith(".py"))
                        else (cf if language != "python" else "")
                    )
                    if cm and cm not in mod_clusters:
                        mod_clusters[cm] = {
                            "weight": 1,
                            "count": 0,
                            "caps": set(single_caps),
                            "mods": {cm},
                        }
            elif isinstance(plan, dict):
                for cid in single_caps:
                    for pm in plan_cap_mods.get(cid, ()):
                        if pm and pm not in mod_clusters:
                            mod_clusters[pm] = {
                                "weight": 1,
                                "count": 0,
                                "caps": {cid},
                                "mods": {pm},
                            }
            hotspot_mod_count = sum(1 for v in mod_clusters.values() if v["count"] > 0)
            total_mod_weight = sum(v["weight"] for v in mod_clusters.values())
            if (
                is_per_cap
                and int(remaining_slots) >= 12
                and len(mod_clusters) >= 5
                and hotspot_mod_count >= 3
                and (len(fresh_items) >= 12 or total_mod_weight >= 16)
            ):
                cluster_mode = "module_group"
                clusters = mod_clusters

    if len(clusters) < 2:
        return single

    deferred_rot_caps: set[str] = set()
    audited_rot_caps: set[str] = set()
    rotation_debt_caps: set[str] = set()
    if (
        cluster_mode == "capability"
        and unchanged_shard_rotation
        and int(round_no) >= 2
        and unchanged_verified_caps
    ):
        eligible_rot = [
            cid
            for cid, cinfo in sorted(clusters.items())
            if cid in unchanged_verified_caps and int(cinfo.get("count", 0)) == 0
        ]
        if eligible_rot:
            audit_hist = last_audited_rounds or {}
            mandatory_rot = sorted(
                [
                    cid
                    for cid in eligible_rot
                    if (int(round_no) - int(audit_hist.get(cid, int(round_no) - 1))) > int(max_skip_rounds)
                ],
                key=lambda c: (int(audit_hist.get(c, 0)), c),
            )
            optional_rot = sorted(
                [cid for cid in eligible_rot if cid not in set(mandatory_rot)],
                key=lambda c: (int(audit_hist.get(c, 0)), c),
            )
            max_verifiable_shards = max(1, min(eff_max_shards, int(remaining_slots)))
            non_rot_count = max(0, len(clusters) - len(eligible_rot))
            avail_rot_capacity = max(1 if non_rot_count == 0 else 0, max_verifiable_shards - non_rot_count)
            target_audit_n = max(1, int(math.ceil(max(0.01, float(rotation_audit_ratio)) * len(eligible_rot))))
            desired_order = [*mandatory_rot, *optional_rot[: max(0, target_audit_n - len(mandatory_rot))]]
            chosen_rot = desired_order[:avail_rot_capacity] if avail_rot_capacity > 0 else []
            audited_rot_caps = set(chosen_rot)
            rotation_debt_caps = set(mandatory_rot) - audited_rot_caps
            deferred_rot_caps = set(eligible_rot) - audited_rot_caps
            for d_cid in deferred_rot_caps:
                clusters.pop(d_cid, None)
            # Keep each audited rotation capability in its own cluster (`is_rotation=True`) rather than
            # bundling multiple overdue capabilities into one multi-capability `__rotation_audit__` shard,
            # so every due capability gets dedicated verifiable slot capacity.
            for a_cid in audited_rot_caps:
                if a_cid in clusters:
                    clusters[a_cid]["is_rotation"] = True

    if len(clusters) == 1 and deferred_rot_caps:
        only_info = next(iter(clusters.values()))
        only_mods = set(only_info["mods"])
        for cid in only_info["caps"]:
            only_mods.update(plan_cap_mods.get(cid, ()))
        rot_slots = min(max(1, int(remaining_slots)), 2) if only_info.get("is_rotation") else max(1, int(remaining_slots))
        return [{
            "shard_id": 1,
            "shard_total": 1,
            "slots": rot_slots,
            "assigned_capabilities": sorted(only_info["caps"]),
            "assigned_modules": sorted(only_mods),
            "cluster_mode": cluster_mode,
            "weight": only_info["weight"],
            **({"is_low_risk_rotation_shard": True} if only_info.get("is_rotation") else {}),
            "deferred_capabilities": sorted(deferred_rot_caps),
            **({"rotation_debt_capabilities": sorted(rotation_debt_caps)} if rotation_debt_caps else {}),
        }]

    if len(clusters) < 2:
        return single

    # Merge light capability/subpackage clusters when >3 clusters exist so tiny 1-2 file
    # capabilities do not spawn under-utilized sessions while heavy/high-hotspot clusters stay isolated.
    if merge_light_shards and cluster_mode != "module_group" and len(clusters) > 3:
        heavy_clusters: dict[str, dict] = {}
        light_list: list[tuple[str, dict]] = []
        for ckey, cinfo in sorted(
            clusters.items(),
            key=lambda kv: (-kv[1]["weight"], -kv[1]["count"], kv[0]),
        ):
            if cinfo.get("is_rotation") or cinfo["weight"] >= 4 or cinfo["count"] >= 3:
                heavy_clusters[ckey] = cinfo
            else:
                light_list.append((ckey, cinfo))
        if len(light_list) >= 2:
            merged_lights: list[dict] = []
            for _lkey, linfo in light_list:
                placed = False
                for mb in merged_lights:
                    if (
                        len(mb["caps"]) + max(1, len(linfo["caps"])) <= 3
                        and mb["weight"] + linfo["weight"] <= 5
                        and (len(heavy_clusters) + len(merged_lights)) > 3
                    ):
                        mb["weight"] += linfo["weight"]
                        mb["count"] += linfo["count"]
                        mb["caps"].update(linfo["caps"])
                        mb["mods"].update(linfo["mods"])
                        placed = True
                        break
                if not placed:
                    merged_lights.append({
                        "weight": linfo["weight"],
                        "count": linfo["count"],
                        "caps": set(linfo["caps"]),
                        "mods": set(linfo["mods"]),
                        "is_rotation": False,
                    })
            rebuilt = dict(heavy_clusters)
            for m_idx, mb in enumerate(merged_lights):
                m_name = "+".join(sorted(mb["caps"])) if mb["caps"] else f"__light_{m_idx}__"
                rebuilt[m_name] = mb
            if len(rebuilt) >= 2:
                clusters = rebuilt

    if cluster_mode == "module_group":
        target_shard_count = min(eff_max_shards, 3, max(2, len(clusters) // 3))
    else:
        target_shard_count = min(eff_max_shards, len(clusters))
    min_slots_per_shard = 1 if target_shard_count > int(remaining_slots) // 2 else 2
    k = min(target_shard_count, int(remaining_slots) // min_slots_per_shard)
    if k <= 1:
        return single

    ordered_clusters = sorted(
        clusters.items(),
        key=lambda kv: (1 if kv[1].get("is_rotation") else 0, -kv[1]["weight"], -kv[1]["count"], kv[0]),
    )
    bins: list[dict] = [
        {"weight": 0, "caps": set(), "mods": set(), "keys": [], "all_rotation": True}
        for _ in range(k)
    ]
    for ckey, cinfo in ordered_clusters:
        target_idx = min(range(k), key=lambda idx: (bins[idx]["weight"], len(bins[idx]["keys"]), idx))
        bins[target_idx]["weight"] += cinfo["weight"]
        bins[target_idx]["caps"].update(cinfo["caps"])
        bins[target_idx]["mods"].update(cinfo["mods"])
        if not cinfo.get("is_rotation"):
            bins[target_idx]["all_rotation"] = False
        if cluster_mode == "capability":
            for cid in cinfo["caps"]:
                bins[target_idx]["mods"].update(plan_cap_mods.get(cid, ()))
        bins[target_idx]["keys"].append(ckey)

    # Proportional slot allocation: every shard gets >= min_slots_per_shard, sum == remaining_slots;
    # low-risk rotating audit shards cap at 2 slots when non-rotation shards exist to absorb budget.
    slots = [min_slots_per_shard] * k
    leftover = int(remaining_slots) - min_slots_per_shard * k
    if leftover > 0:
        has_non_rot = any(not (b["all_rotation"] and b["keys"]) for b in bins)
        eff_weights = [
            0 if (has_non_rot and b["all_rotation"] and b["keys"] and slots[i] >= 2) else max(1, b["weight"])
            for i, b in enumerate(bins)
        ]
        total_w = sum(eff_weights) or sum(max(1, b["weight"]) for b in bins)
        if sum(eff_weights) == 0:
            eff_weights = [max(1, b["weight"]) for b in bins]
        exact = [(leftover * eff_weights[i]) / total_w for i in range(k)]
        adds = [int(v) for v in exact]
        rem = leftover - sum(adds)
        if rem > 0:
            order = sorted(range(k), key=lambda idx: (-(exact[idx] - adds[idx]), -eff_weights[idx], idx))
            for idx in order[:rem]:
                adds[idx] += 1
        for idx in range(k):
            slots[idx] += adds[idx]

    # Longest-Job-First (LPT) dispatch ordering: heavy/high-slot shards first, low-risk rotation shards last.
    paired_bins = sorted(
        zip(bins, slots),
        key=lambda pair: (
            1 if (pair[0]["all_rotation"] and pair[0]["keys"]) else 0,
            -pair[0]["weight"],
            -pair[1],
            sorted(pair[0]["caps"]),
            sorted(pair[0]["mods"]),
        ),
    )
    bins = [p[0] for p in paired_bins]
    slots = [p[1] for p in paired_bins]

    # Drop shared bare root package names (e.g. `mypkg` from `mypkg/__init__.py`)
    # from per-shard `assigned_modules` when multiple shards live under that same root package,
    # so the shard owning `<root>/__init__.py` never swallows sibling shards' submodules.
    if language == "python" and k > 1:
        root_owners: dict[str, set[int]] = {}
        for idx, b in enumerate(bins):
            for m in b["mods"]:
                root_pkg = m.split(".", 1)[0]
                if root_pkg:
                    root_owners.setdefault(root_pkg, set()).add(idx)
        shared_roots = {r for r, owners in root_owners.items() if len(owners) > 1}
        for b in bins:
            non_root = {m for m in b["mods"] if m not in shared_roots}
            if non_root:
                b["mods"] = non_root

    return [
        {
            "shard_id": idx + 1,
            "shard_total": k,
            "slots": slots[idx],
            "assigned_capabilities": sorted(bins[idx]["caps"]),
            "assigned_modules": sorted(bins[idx]["mods"]),
            "cluster_mode": cluster_mode,
            "weight": bins[idx]["weight"],
            **(
                {"is_low_risk_rotation_shard": True}
                if (bins[idx]["all_rotation"] and bins[idx]["keys"])
                else {}
            ),
            **(
                {"deferred_capabilities": sorted(deferred_rot_caps)}
                if (idx == 0 and deferred_rot_caps)
                else {}
            ),
            **(
                {"rotation_debt_capabilities": sorted(rotation_debt_caps)}
                if (idx == 0 and rotation_debt_caps)
                else {}
            ),
        }
        for idx in range(k)
    ]


def _matches_assigned_module(target: str, assigned_modules: set[str], language: str = "python") -> bool:
    """Return True if ``target`` belongs to or enters any module/prefix in ``assigned_modules``."""
    if not target or not assigned_modules:
        return False
    if target in assigned_modules:
        return True
    for mod in assigned_modules:
        if not mod:
            continue
        if language == "python":
            # Only prefix-match when the prefix is at least a submodule/subpackage (`a.b`),
            # never letting a bare root package (`mypkg` / `pkg`) match unrelated siblings.
            if "." in mod and target.startswith(mod + "."):
                return True
            if "." in target and mod.startswith(target + "."):
                return True
        elif language == "node":
            if target == mod or target.startswith(mod + ":") or target.startswith(mod + "/"):
                return True
            if ":" in target and target.split(":", 1)[0] == mod:
                return True
        elif language in ("rust", "cpp"):
            if ("::" in mod or "/" in mod or "." in mod) and (
                target.startswith(mod + "::") or target.startswith(mod + "/")
            ):
                return True
            if ("::" in target or "/" in target) and mod.startswith(target + "::"):
                return True
        elif language == "terraform":
            if target.startswith(mod + ":") or target.startswith(mod + "/"):
                return True
            if ":" in target and target.split(":", 1)[0] == mod:
                return True
            if ":" not in target and (mod == "root" or ("/" not in mod and mod.lower().endswith((".tf", ".tf.json", ".tofu", ".tofu.json")))):
                if target.startswith(("variable.", "output.", "resource.", "module.", "provider.", "data.")):
                    return True
        else:
            if target.startswith(mod + ".") or target.startswith(mod + "/"):
                return True
    return False


def _filter_surface_diff_for_shard(surface_diff: dict, shard: dict, language: str = "python") -> dict:
    """Filter ``surface_diff`` buckets to hotspots belonging to ``shard``."""
    if not isinstance(shard, dict) or (
        int(shard.get("shard_total", 1) or 1) <= 1 and not shard.get("deferred_capabilities")
    ):
        return surface_diff
    mode = shard.get("cluster_mode", "capability")
    assigned_caps = set(shard.get("assigned_capabilities") or ())
    assigned_mods = set(shard.get("assigned_modules") or ())

    def _belongs(item: dict) -> bool:
        if not isinstance(item, dict):
            return False
        if mode == "capability":
            cid = str(item.get("capability") or "")
            if cid:
                return cid in assigned_caps
        mod = _item_module_name(item, language)
        return _matches_assigned_module(mod, assigned_mods, language)

    filtered: dict = {}
    for key in (
        "missing_public_modules",
        "missing_public_symbols",
        "narrowed_signatures",
        "branch_reductions",
        "semantic_drifts",
        "suspected_hardcoding",
    ):
        filtered[key] = [item for item in (surface_diff.get(key) or ()) if _belongs(item)]
    filtered["counts"] = {k: len(filtered[k]) for k in filtered}
    return filtered


def _is_proposal_in_shard_scope(
    prop: dict,
    shard: dict,
    *,
    language: str = "python",
    import_extractor=None,
    entrypoint_info: dict | None = None,
) -> bool:
    """Return True if a sharded Stage B proposal stays in its assigned responsibility scope.

    Allows BOTH direct targets in ``shard`` AND cross-module interaction tests whose ``test_code``
    imports/exercises at least one assigned module (while blocking out-of-scope softballs that
    ignore every assigned module altogether).
    """
    if not isinstance(shard, dict) or (
        int(shard.get("shard_total", 1) or 1) <= 1 and not shard.get("deferred_capabilities")
    ):
        return True
    assigned_mods = set(shard.get("assigned_modules") or ())
    assigned_caps = set(shard.get("assigned_capabilities") or ())
    mode = shard.get("cluster_mode", "capability")
    sym = _sanitize_symbol(prop.get("target_symbol", ""), language=language)
    code = str(prop.get("test_code") or "")

    if mode == "module_group":
        # All shards in `module_group` partition files of a single shared capability whose public API
        # is frequently exposed via a single barrel entrypoint (`src/index.ts`, `__init__.py`, `lib.rs`).
        prop_cap = str(prop.get("target_capability") or "")
        if assigned_caps and prop_cap and prop_cap not in assigned_caps:
            return False
        return True

    if assigned_mods:
        if sym and _matches_assigned_module(sym, assigned_mods, language):
            return True
        extractor = import_extractor or (_extract_imported_targets if language == "python" else None)
        imported = extractor(code) if extractor is not None else set()
        if any(_matches_assigned_module(imp, assigned_mods, language) for imp in imported):
            return True
        # Non-Python fallback: check if any assigned module stem / namespace appears in test_code,
        # or if an imported public barrel export re-exports a symbol defined in an assigned module.
        if language != "python":
            if language == "node" and isinstance(entrypoint_info, dict) and entrypoint_info.get("reexport_map"):
                # Reverse lookup `(entry_file, export_name)` -> `defining_file`
                for (def_file, _orig_sym), (_ep, pub_sym) in entrypoint_info["reexport_map"].items():
                    if _matches_assigned_module(def_file, assigned_mods, language):
                        if (
                            (sym and (sym.endswith(":" + pub_sym) or (":" + pub_sym + ".") in sym))
                            or re.search(rf"\b{re.escape(pub_sym)}\b", code)
                        ):
                            return True
            for mod in assigned_mods:
                token = mod.rsplit("/", 1)[-1].split(".", 1)[0]
                if token and re.search(rf"\b{re.escape(token)}\b", code):
                    return True
            if language == "swift" and assigned_caps and str(prop.get("target_capability") or "") in assigned_caps:
                return True
            if language == "terraform" and assigned_caps and str(prop.get("target_capability") or "") in assigned_caps:
                if not imported or any(_matches_assigned_module(imp, assigned_mods, language) for imp in imported):
                    return True
        return False

    if mode == "capability" and assigned_caps:
        return str(prop.get("target_capability") or "") in assigned_caps
    return True


def _symbol_module_key(
    sym: str,
    prop: dict,
    *,
    language: str,
    surface_path_map: dict[str, str],
) -> str:
    """Resolve a stable module bucket key for per-module fairness scheduling."""
    if sym:
        for alias in _canonical_symbol_aliases(sym, language):
            mapped = surface_path_map.get(alias)
            if mapped:
                return mapped
        if language == "python" and "." in sym:
            parts = sym.split(".")
            # Strip trailing Class.method or func -> module path (e.g. pkg.mod.Cls.fn -> pkg.mod).
            if len(parts) >= 3 and parts[-2] and parts[-2][0].isupper():
                return ".".join(parts[:-2])
            return ".".join(parts[:-1])
        if language == "node" and ":" in sym:
            return sym.split(":", 1)[0]
        if language in ("rust", "cpp") and "::" in sym:
            return sym.split("::", 1)[0]
        if language in ("go", "swift") and "." in sym:
            return sym.split(".", 1)[0]
    return str(prop.get("target_capability") or sym or "unknown")


def _normalized_code_fingerprint(code: str) -> str:
    """Whitespace-insensitive fingerprint for cross-shard duplicate proposal deduplication."""
    norm = re.sub(r"\s+", " ", str(code or "")).strip()
    return hashlib.sha256(norm.encode("utf-8", errors="replace")).hexdigest()


def _build_symbol_candidate_def_map(
    surface_diff: dict | None,
    aligned_cones: list | None,
    language: str,
    *,
    candidate_root: Path | None = None,
    plan: dict | None = None,
    review_files: list[str] | None = None,
) -> dict[str, str]:
    """Map canonical symbol aliases to their underlying candidate ``<cand_file>:<def_start_line>`` ID."""
    mapping: dict[str, str] = {}
    if isinstance(surface_diff, dict):
        for bname in ("branch_reductions", "semantic_drifts", "suspected_hardcoding"):
            for raw in (surface_diff.get(bname) or ()):
                if not isinstance(raw, dict):
                    continue
                def_id = _hotspot_candidate_def_id(raw)
                if not def_id:
                    continue
                for fld in ("qualified", "symbol"):
                    val = _sanitize_symbol(str(raw.get(fld) or ""), language=language)
                    if val and (fld == "qualified" or "." in val or "::" in val):
                        for al in _canonical_symbol_aliases(val, language):
                            mapping.setdefault(al, def_id)
                for pub_al in (raw.get("public_aliases") or ()):
                    val = _sanitize_symbol(str(pub_al or ""), language=language)
                    if val:
                        for al in _canonical_symbol_aliases(val, language):
                            mapping.setdefault(al, def_id)
    for cone in (aligned_cones or ()):
        c_ent = getattr(cone, "cand_entry", None)
        if c_ent is None or not getattr(c_ent, "file_path", "") or int(getattr(c_ent, "start_line", 0) or 0) < 1:
            continue
        def_id = f"{_normalize_plan_rel(c_ent.file_path)}:{int(c_ent.start_line)}"
        ckey = str(getattr(cone, "contract_key", "") or "")
        if ":" in ckey:
            parts = ckey.split(":", 2)
            if len(parts) == 3:
                cand_q = f"{parts[1]}.{parts[2]}" if language == "python" else f"{parts[1]}:{parts[2]}"
                san_q = _sanitize_symbol(cand_q, language=language)
                if san_q:
                    for al in _canonical_symbol_aliases(san_q, language):
                        mapping.setdefault(al, def_id)
        for qcand in (getattr(c_ent, "qualified_name", ""), getattr(c_ent, "name", "")):
            san_c = _sanitize_symbol(str(qcand or ""), language=language)
            if san_c and ("." in san_c or "::" in san_c):
                for al in _canonical_symbol_aliases(san_c, language):
                    mapping.setdefault(al, def_id)
    if language == "python" and candidate_root is not None and isinstance(plan, dict) and (mapping or review_files):
        reexport_edges: list[tuple[str, str]] = []
        c_root = Path(candidate_root)
        paths = review_files if review_files is not None else sorted(_retained_public_py_files(plan))
        for rel in paths:
            cp = c_root / rel
            if not rel.endswith(".py") or not cp.is_file():
                continue
            mod_name = _relpath_to_module(rel)
            if not mod_name:
                continue
            try:
                tree = ast.parse(cp.read_text(encoding="utf-8", errors="replace"))
            except (OSError, SyntaxError, ValueError, RecursionError):
                continue
            is_init = rel.endswith("/__init__.py") or rel == "__init__.py"
            for stmt in tree.body:
                if review_files is not None and isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    name = f"{mod_name}.{stmt.name}"
                    mapping[name] = f"{rel}:{stmt.lineno}"
                    if isinstance(stmt, ast.ClassDef):
                        for method in stmt.body:
                            if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                                mapping[f"{name}.{method.name}"] = f"{rel}:{method.lineno}"
                if isinstance(stmt, ast.ImportFrom):
                    resolved_mod = _resolve_relative_import(mod_name, is_init, stmt.level or 0, stmt.module)
                    if not resolved_mod:
                        continue
                    for alias in stmt.names:
                        if alias.name == "*":
                            continue
                        bound_nm = alias.asname or alias.name
                        reexport_edges.append((f"{resolved_mod}.{alias.name}", f"{mod_name}.{bound_nm}"))
        for _ in range(2):
            progressed = False
            for src_q, dst_q in reexport_edges:
                if src_q in mapping and dst_q not in mapping:
                    mapping[dst_q] = mapping[src_q]
                    progressed = True
                src_prefix = f"{src_q}."
                for existing_k, did in list(mapping.items()):
                    if existing_k.startswith(src_prefix):
                        sub_q = f"{dst_q}.{existing_k[len(src_prefix):]}"
                        if sub_q not in mapping:
                            mapping[sub_q] = did
                            progressed = True
            if not progressed:
                break
    return mapping
















def _select_diverse_accepted_proposals(
    accepted_items: list[tuple[int, dict, dict]],
    *,
    max_slots: int,
    max_per_symbol: int,
    max_per_module: int,
    language: str,
    orig_class_methods: dict[str, set[str]],
    surface_path_map: dict[str, str],
    def_id_by_alias: dict[str, str] | None = None,
    allow_orthogonal_second_axis: bool = False,
    pre_committed: list[tuple[dict, dict]] | None = None,
) -> tuple[list[tuple[dict, dict, str]], int]:
    """Two-pass fair diversity + spillover backfill selection over Verifier-accepted Stage B proposals.

    1. Interleaves accepted items round-robin across shards so shard 1 cannot starve sibling shards.
    2. Unifies re-exported public aliases sharing the same underlying candidate ``(cand_file, def_start_line)``.
    3. Enforces hard ``max_per_symbol`` cap per refined symbol / underlying definition (default 1),
       with optional ``allow_orthogonal_second_axis`` permitting at most 1 extra witness in Pass 2
       spillover when it proves a strictly new ``mismatch_axes`` dimension.
    4. Pass 1 enforces fair ``max_per_module`` cap, queuing overflow into ``spillover``; Pass 2
       backfills remaining empty slots.
    Returns ``(selected_list_of_(prop, verdict, sym_key), dropped_count)``.
    """
    if not accepted_items or max_slots <= 0:
        return [], len(accepted_items)

    by_shard: dict[int, list[tuple[dict, dict]]] = {}
    for sid, prop, verdict in accepted_items:
        by_shard.setdefault(sid, []).append((prop, verdict))
    shard_ids = sorted(by_shard.keys())
    interleaved: list[tuple[dict, dict]] = []
    pos = {sid: 0 for sid in shard_ids}
    while True:
        progressed = False
        for sid in shard_ids:
            idx = pos[sid]
            if idx < len(by_shard[sid]):
                interleaved.append(by_shard[sid][idx])
                pos[sid] = idx + 1
                progressed = True
        if not progressed:
            break

    def_map = def_id_by_alias or {}
    alias_counts: dict[str, int] = {}
    seen_axes_by_alias: dict[str, set[str]] = {}
    mod_counts: dict[str, int] = {}
    selected: list[tuple[dict, dict, str]] = []
    spillover: list[tuple[dict, dict, str, str, set[str], set[str]]] = []
    orth_spillover: list[tuple[dict, dict, str, str, set[str], set[str]]] = []
    dropped = 0

    def _sym_count(aliases: set[str]) -> int:
        return max((alias_counts.get(a, 0) for a in aliases), default=0)

    def _seen_axes(aliases: set[str]) -> set[str]:
        acc: set[str] = set()
        for a in aliases:
            acc.update(seen_axes_by_alias.get(a) or ())
        return acc

    def _bump_sym(aliases: set[str], axes: set[str]) -> None:
        for a in aliases:
            alias_counts[a] = alias_counts.get(a, 0) + 1
            seen_axes_by_alias.setdefault(a, set()).update(axes)

    _GENERIC_ORACLE_ERR_WRAPPERS = frozenset({
        "ReferenceMismatchError",
        "ReturnMismatchError",
        "MetadataMismatchError",
        "MutationMismatchError",
        "ExceptionMismatchError",
        "StateMismatchError",
        "AssertionError",
        "Error",
    })
    orth_per_symbol_cap = max(4, max_per_symbol)

    def _proposal_axes(prop: dict, verdict: dict) -> set[str]:
        cat = str(prop.get("category") or "behavior_divergence")
        cand_res = verdict.get("candidate_result") or {}
        raw_errs = [
            *(verdict.get("candidate_error_types") or ()),
            *(cand_res.get("error_types") or ()),
        ]
        err_types = [str(e) for e in raw_errs if isinstance(e, str) and e]
        axes = classify_mismatch_axes(cat, err_types, verdict.get("mismatch_axes"))
        facets: set[str] = set(axes) if axes else {cat}
        for et in err_types:
            clean_et = et.strip()
            if clean_et and clean_et not in _GENERIC_ORACLE_ERR_WRAPPERS:
                facets.add(f"err:{clean_et}")
        cand_out = verdict.get("candidate_outcome")
        if isinstance(cand_out, str) and cand_out.strip():
            facets.add(f"outcome:{cand_out.strip()}")
        fail_site = verdict.get("candidate_failure_site")
        if isinstance(fail_site, str) and fail_site.strip():
            site_head = fail_site.strip().split(" ", 1)[0]
            if ":" in site_head:
                facets.add(f"site:{site_head}")
        return facets

    def _resolve_prop_keys(prop: dict, verdict: dict) -> tuple[str, str, set[str], set[str]]:
        raw_sym = _sanitize_symbol(prop.get("target_symbol", ""), language=language)
        refined_sym = (
            _refine_python_target_symbol(raw_sym, prop.get("test_code") or "", orig_class_methods)
            if language == "python" and raw_sym
            else raw_sym
        )
        sym_k = refined_sym or raw_sym
        mod_k = _symbol_module_key(sym_k, prop, language=language, surface_path_map=surface_path_map)
        sym_rel = sym_k.replace(".", "/") if (language == "python" and sym_k) else ""
        coarse_mod = bool(
            sym_k
            and (
                sym_k == mod_k
                or (sym_rel and (mod_k == f"{sym_rel}.py" or mod_k == f"{sym_rel}/__init__.py"))
            )
        )
        al_set = set() if coarse_mod else (_canonical_symbol_aliases(sym_k, language) if sym_k else set())
        if al_set and def_map:
            for al in list(al_set):
                did = def_map.get(al)
                if did:
                    al_set.add(f"__def__:{did}")
        return sym_k, mod_k, al_set, _proposal_axes(prop, verdict)

    for c_prop, c_verdict in (pre_committed or ()):
        _c_sym, c_mod, c_aliases, c_axes = _resolve_prop_keys(c_prop, c_verdict)
        if c_aliases:
            _bump_sym(c_aliases, c_axes)
        mod_counts[c_mod] = mod_counts.get(c_mod, 0) + 1

    for prop, verdict in interleaved:
        sym_key, mod_key, aliases, prop_axes = _resolve_prop_keys(prop, verdict)
        if aliases and _sym_count(aliases) >= max_per_symbol:
            if (
                allow_orthogonal_second_axis
                and _sym_count(aliases) < orth_per_symbol_cap
                and bool(prop_axes - _seen_axes(aliases))
            ):
                orth_spillover.append((prop, verdict, sym_key, mod_key, aliases, prop_axes))
            else:
                dropped += 1
            continue
        if len(selected) < max_slots and mod_counts.get(mod_key, 0) < max_per_module:
            selected.append((prop, verdict, sym_key))
            if aliases:
                _bump_sym(aliases, prop_axes)
            mod_counts[mod_key] = mod_counts.get(mod_key, 0) + 1
        else:
            spillover.append((prop, verdict, sym_key, mod_key, aliases, prop_axes))

    for prop, verdict, sym_key, mod_key, aliases, prop_axes in spillover:
        if len(selected) >= max_slots:
            dropped += 1
            continue
        if aliases and _sym_count(aliases) >= max_per_symbol:
            if (
                allow_orthogonal_second_axis
                and _sym_count(aliases) < orth_per_symbol_cap
                and bool(prop_axes - _seen_axes(aliases))
            ):
                orth_spillover.append((prop, verdict, sym_key, mod_key, aliases, prop_axes))
            else:
                dropped += 1
            continue
        selected.append((prop, verdict, sym_key))
        if aliases:
            _bump_sym(aliases, prop_axes)
        mod_counts[mod_key] = mod_counts.get(mod_key, 0) + 1

    for prop, verdict, sym_key, mod_key, aliases, prop_axes in orth_spillover:
        if len(selected) >= max_slots:
            dropped += 1
            continue
        if aliases and (_sym_count(aliases) >= orth_per_symbol_cap or not (prop_axes - _seen_axes(aliases))):
            dropped += 1
            continue
        selected.append((prop, verdict, sym_key))
        if aliases:
            _bump_sym(aliases, prop_axes)
        mod_counts[mod_key] = mod_counts.get(mod_key, 0) + 1

    return selected, dropped


def build_challenger_payload(
    surface_diff: dict,
    plan: dict,
    cfg: dict,
    round_no: int,
    *,
    covered_static_targets: list[str] | set[str] | None = None,
    prior_ratchet_symbols: list[str] | set[str] | None = None,
    current_round_locked_symbols: list[str] | set[str] | None = None,
    prior_probed_targets: list[str] | set[str] | None = None,
    demoted_ratchet_symbols: list[str] | set[str] | None = None,
    stage_a_rejected_on_original: list[str] | set[str] | None = None,
    hotspot_coverage: dict | None = None,
    target_python: str | None = None,
    language: str = "python",
    previous_attempt: dict | None = None,
    shard: dict | None = None,
    original_root: Path | None = None,
) -> dict:
    is_sharded = isinstance(shard, dict) and (
        int(shard.get("shard_total", 1) or 1) > 1
        or bool(shard.get("assigned_capabilities"))
    )
    eff_surface = _filter_surface_diff_for_shard(surface_diff, shard, language=language) if is_sharded else surface_diff
    hotspot_limit = 12 if is_sharded else 15
    include_api_radar = bool(cfg.get("api_checks", True))
    kept = list((plan.get("selection") or {}).get("kept") or [])
    removed = list((plan.get("selection") or {}).get("removed") or [])
    covered = sorted({_sanitize_symbol(s, language=language) for s in (covered_static_targets or ()) if _sanitize_symbol(s, language=language)})
    covered_set = set(covered)
    prior_ratchet = sorted({_sanitize_symbol(s, language=language) for s in (prior_ratchet_symbols or ()) if _sanitize_symbol(s, language=language)})
    current_locked = sorted({_sanitize_symbol(s, language=language) for s in (current_round_locked_symbols or ()) if _sanitize_symbol(s, language=language)})
    prior_probed = sorted({_sanitize_symbol(s, language=language) for s in (prior_probed_targets or ()) if _sanitize_symbol(s, language=language)})
    eff_demoted_ratchets = (
        {_sanitize_symbol(s, language=language) for s in demoted_ratchet_symbols if _sanitize_symbol(s, language=language)}
        if demoted_ratchet_symbols is not None
        else set(prior_ratchet)
    )
    demoted_set = eff_demoted_ratchets | set(current_locked) | set(prior_probed)
    prior_probed_set = set(prior_probed)
    orig_rejected = sorted({_sanitize_symbol(s, language=language) for s in (stage_a_rejected_on_original or ()) if _sanitize_symbol(s, language=language)})
    skip_uncovered = covered_set | set(orig_rejected)

    def _uncovered(items: list[dict], key: str) -> list[dict]:
        return [
            item for item in (items or [])
            if _sanitize_symbol(item.get(key, ""), language=language) not in skip_uncovered
        ]

    uncovered_modules = prioritize_hotspots(
        _uncovered(eff_surface.get("missing_public_modules", []), "module") if include_api_radar else [],
        kind="surface",
        limit=12,
        language=language,
        demoted_targets=demoted_set,
        prior_probed_targets=prior_probed_set,
        key_field="module",
        round_no=round_no,
    )
    uncovered_symbols = prioritize_hotspots(
        _uncovered(eff_surface.get("missing_public_symbols", []), "qualified") if include_api_radar else [],
        kind="surface",
        limit=hotspot_limit,
        language=language,
        demoted_targets=demoted_set,
        prior_probed_targets=prior_probed_set,
        key_field="qualified",
        round_no=round_no,
    )
    uncovered_sigs = prioritize_hotspots(
        _uncovered(eff_surface.get("narrowed_signatures", []), "qualified") if include_api_radar else [],
        kind="surface",
        limit=hotspot_limit,
        language=language,
        demoted_targets=demoted_set,
        prior_probed_targets=prior_probed_set,
        key_field="qualified",
        round_no=round_no,
    )
    ranked_branch_reductions = prioritize_hotspots(
        eff_surface.get("branch_reductions", []),
        kind="branch_reductions",
        limit=hotspot_limit,
        language=language,
        demoted_targets=demoted_set,
        prior_probed_targets=prior_probed_set,
        hotspot_coverage=hotspot_coverage,
        key_field="qualified",
        round_no=round_no,
    )
    ranked_semantic_drifts = prioritize_hotspots(
        eff_surface.get("semantic_drifts", []),
        kind="semantic_drifts",
        limit=hotspot_limit,
        language=language,
        demoted_targets=demoted_set,
        prior_probed_targets=prior_probed_set,
        hotspot_coverage=hotspot_coverage,
        key_field="qualified",
        round_no=round_no,
    )
    ranked_hardcoding = prioritize_hotspots(
        eff_surface.get("suspected_hardcoding", []),
        kind="suspected_hardcoding",
        limit=hotspot_limit,
        language=language,
        demoted_targets=demoted_set,
        prior_probed_targets=prior_probed_set,
        hotspot_coverage=hotspot_coverage,
        key_field="qualified",
        round_no=round_no,
    )
    twin_mode = cfg.get("reference_oracle", DEFAULT_REFERENCE_ORACLE_MODE)
    native_cuda_hotspots = list(eff_surface.get("native_cuda_hotspots") or [])
    if shard is not None:
        scaps = set(shard.get("assigned_capabilities") or ())
        smods = set(shard.get("assigned_modules") or ())
        if scaps or smods:
            native_cuda_hotspots = [
                h for h in native_cuda_hotspots
                if (h.get("capability") in scaps) or (h.get("python_module") in smods)
            ]
    lang_rules: list[str] = []
    if language == "python":
        mod_label = "ref_oracle"
        if twin_mode == "on":
            cuda_addendum = (
                " Because this scope includes native C++/CUDA/Triton extension hotspots (see surface_diff.native_cuda_hotspots), "
                f"when GPU is available prefer `{mod_label}.check_cuda(fn, *tensor_args, check_grad=True)` to simultaneously "
                "verify CUDA forward kernel outputs, half-precision (`float16`/`bfloat16`) behavior, and backward `.grad` input gradients."
                if native_cuda_hotspots
                else ""
            )
            lang_rules.append(
                f"MANDATORY Reference Execution Oracle (`reference_oracle='on'`): EVERY `def test_*():` function in "
                f"`behavior_divergence` and `anti_hardcoding` tests MUST `import {mod_label}` and invoke "
                f"`out = {mod_label}.check(fn_or_bound_method, *args, **kwargs)` (or `{mod_label}.check_cuda(...)`) and/or `{mod_label}.state('label', obj)` "
                "(Verifier Gate 1 mechanically REJECTS plain-`assert`-only behavioral tests!). "
                f"`{mod_label}.check(...)` executes `fn(*args, **kwargs)`, returns the live output, and automatically verifies "
                "5 equivalence axes between Original and Candidate WITHOUT handwritten expected output literals: "
                "(1) return values, nested dicts/sequences/dataclasses, and public object state, "
                "(2) tensor/ndarray/nn.Module metadata (`dtype`, `shape`, `device`, `requires_grad`, `training`, `state_dict`), "
                "(3) in-place input & receiver `self` mutation equivalence, (4) exception families, and (5) state checkpoints. "
                f"Batch multiple boundary inputs inside a `for` loop or `@pytest.mark.parametrize` around `{mod_label}.check(...)`, "
                f"and verify both trees in ONE shell command via `<target_python> {mod_label}.py /tmp/probe.py original candidate`."
                + cuda_addendum
            )
        elif twin_mode == "auto":
            lang_rules.append(
                f"Reference Execution Oracle (`import {mod_label}`): for complex return values, tensors/arrays, "
                f"or stateful/mutable-input checks where hand-coding expected outputs is tedious or lossy, write `def test_*():` "
                f"calling `out = {mod_label}.check(fn_or_bound_method, *args, **kwargs)` (or `{mod_label}.check_cuda(...)`) and/or `{mod_label}.state('label', obj)`. "
                f"Test both trees in one command via `<target_python> {mod_label}.py probe.py original candidate`."
            )
        else:
            lang_rules.append(
                "Write standalone Python `pytest` tests (`def test_*():`) calling only public APIs of kept capabilities "
                "with explicit assertions (`assert`, `pytest.raises`, `torch.testing.assert_close`, `np.testing.assert_allclose`)."
            )
    elif language == "rust":
        if twin_mode == "on":
            lang_rules.append(
                "MANDATORY Reference Execution Oracle (`reference_oracle='on'`): write Rust integration tests (`mod ref_oracle; #[test] fn ...`) "
                "calling only the crate's public API (`use <crate>::*;`) and invoking `ref_oracle::check(\"<unique_case_label>\", || expr)` and/or "
                "`ref_oracle::state(\"label\", &val)` WITHOUT hand-calculating expected outputs (zero `unsafe`, zero `#[path = ...]`, zero file/process/net calls; "
                "verify bilaterally via `NANOLIZE_REF_MODE=record NANOLIZE_REF_SNAPSHOT=\"$TMPDIR/snap.json\" <target_runtime> test --offline ... -- --test-threads=1` on `original/` "
                "then `NANOLIZE_REF_MODE=verify NANOLIZE_REF_SNAPSHOT=\"$TMPDIR/snap.json\" ...` on `candidate/`)."
            )
        else:
            lang_rules.append(
                "Write standalone Rust integration tests (`#[test] fn ...`) calling only the crate's public API "
                "(`use <crate>::*;`), using `ref_oracle::check(\"<unique_case_label>\", || expr)` (`mod ref_oracle;`) or `assert!`/`assert_eq!`, with zero `unsafe`, zero `#[path = ...]`, "
                "and zero process/network/file-read calls; report crate-qualified `target_symbol` (e.g. `sample_crate::Request::parse`)."
            )
    elif language == "node":
        if twin_mode == "on":
            lang_rules.append(
                "MANDATORY Reference Execution Oracle (`reference_oracle='on'`): write Node.js/TypeScript `node:test` ES module tests "
                "(`import test from 'node:test'; import * as ref_oracle from './ref_oracle.mjs';`) calling `ref_oracle.check(fn, ...args)` "
                "(or `ref_oracle.check(obj, 'methodName', ...args)` / `() => obj.methodName(...args)` for class methods so `this` is bound), "
                "`await ref_oracle.checkAsync(fn, ...args)`, and/or `ref_oracle.state('label', val)` WITHOUT hardcoded expected values "
                "(test bilaterally in one command with `<target_runtime> ref_oracle.mjs \"$TMPDIR/probe.test.mjs\" original candidate`)."
            )
        else:
            lang_rules.append(
                "Write standalone Node.js `node:test` ES module tests (`import test from 'node:test'; import * as ref_oracle from './ref_oracle.mjs';` or `node:assert/strict`) "
                "importing only public exports of the package, with zero `child_process`/network/source-file reads."
            )
    elif language == "go":
        if twin_mode == "on":
            lang_rules.append(
                "MANDATORY Reference Execution Oracle (`reference_oracle='on'`): write external Go tests (`package <pkg>_test`) "
                "calling `refOracleCheck(t, \"<unique_case_label>\", func() (any, error) { ... }, &mutArg...)`, `refOracleCall(t, \"<unique_case_label>\", func() any { ... })`, "
                "and/or `refOracleState(t, \"label\", val)` WITHOUT hand-coding expected outputs (zero `os/exec`, `unsafe`, `syscall`, `net`, or source reads; "
                "verify bilaterally via `NANOLIZE_REF_MODE=record NANOLIZE_REF_SNAPSHOT=\"$TMPDIR/snap.json\" <target_runtime> test ./<pkg>` on `original/` "
                "then `NANOLIZE_REF_MODE=verify NANOLIZE_REF_SNAPSHOT=\"$TMPDIR/snap.json\" <target_runtime> test ./<pkg>` on `candidate/`)."
            )
        else:
            lang_rules.append(
                "Write standalone external Go tests (`package <pkg>_test`) using `refOracleCheck(t, ...)` or `testing.T` assertions, "
                "with zero `os/exec`, `unsafe`, `syscall`, `net`, or source-file reads."
            )
    elif language == "cpp":
        if twin_mode == "on":
            lang_rules.append(
                "MANDATORY Reference Execution Oracle (`reference_oracle='on'`): write C++17 tests (`#include \"ref_oracle.hpp\"` and `int main()`) "
                "calling public headers via `ref_oracle::check(\"case\", [&]() { return fn(...); }, ref_oracle::buf(out_ptr, len))` and/or "
                "`ref_oracle::state(\"label\", ref_oracle::buf(out_ptr, n))` WITHOUT hand-coding expected outputs "
                "(zero visibility-bypass macros `#define private public` and zero process/file reads; "
                "verify bilaterally by running the `original/` binary with `NANOLIZE_REF_MODE=record NANOLIZE_REF_SNAPSHOT=\"$TMPDIR/snap.json\"` "
                "and the `candidate/` binary with `NANOLIZE_REF_MODE=verify NANOLIZE_REF_SNAPSHOT=\"$TMPDIR/snap.json\"`)."
            )
        else:
            lang_rules.append(
                "Write standalone C++17 tests (`#include \"ref_oracle.hpp\"` or `#include <cassert>`, and `int main()`) calling only public headers, "
                "with zero visibility-bypass macros (`#define private public` / `#define class struct`) and zero process/file reads."
            )
    elif language == "swift":
        if twin_mode == "on":
            lang_rules.append(
                "MANDATORY Reference Execution Oracle (`reference_oracle='on'`): write external SwiftPM consumer `XCTest` suites "
                "(`import XCTest`, `import <PublicModule>`, `final class ProbeTests: XCTestCase { func testCase() throws { ... } }`) "
                "calling only public APIs (NEVER `@testable import`, zero `Process`/`URLSession`/`FileManager`/source-file reads) and invoking "
                "`RefOracle.check(\"<unique_case_label>\") { try expr }` and/or `RefOracle.state(\"label\", value)` WITHOUT hand-coding expected outputs "
                "(both `original/.nanolize_diff_harness` and `candidate/.nanolize_diff_harness` are pre-staged with `NanolizeRefOracle.swift`; "
                "note `/tmp` and `$HOME/.cache` are not writable in this sandbox so ALWAYS use separate per-side directories under `$TMPDIR` or `./.nanolize_diff_probe/` for snapshots, module caches, and scratch builds; "
                "verify bilaterally in single-process serial mode `--no-parallel` by writing `Tests/DiffProbeTests/DiffProbeTests.swift` and running "
                "`CLANG_MODULE_CACHE_PATH=\"$TMPDIR/clang-orig\" SWIFTPM_MODULECACHE_OVERRIDE=\"$TMPDIR/spm-mod-orig\" NANOLIZE_REF_MODE=record NANOLIZE_REF_SNAPSHOT=\"$TMPDIR/snap.json\" <target_runtime> test --package-path original/.nanolize_diff_harness --scratch-path \"$TMPDIR/spm-orig\" --cache-path \"$TMPDIR/spm-cache-orig\" --manifest-cache local -j 2 --no-parallel --disable-swift-testing` "
                "then `CLANG_MODULE_CACHE_PATH=\"$TMPDIR/clang-cand\" SWIFTPM_MODULECACHE_OVERRIDE=\"$TMPDIR/spm-mod-cand\" NANOLIZE_REF_MODE=verify NANOLIZE_REF_SNAPSHOT=\"$TMPDIR/snap.json\" <target_runtime> test --package-path candidate/.nanolize_diff_harness --scratch-path \"$TMPDIR/spm-cand\" --cache-path \"$TMPDIR/spm-cache-cand\" --manifest-cache local -j 2 --no-parallel --disable-swift-testing`)."
            )
        elif twin_mode == "off":
            lang_rules.append(
                "Write standalone external SwiftPM consumer `XCTest` suites (`import XCTest`, `import <PublicModule>`, `final class ProbeTests: XCTestCase`) "
                "using standard `XCTAssertEqual`/`XCTAssertThrowsError`/`XCTAssertTrue` assertions ONLY (do NOT reference `RefOracle` when `reference_oracle='off'`; "
                "test via `CLANG_MODULE_CACHE_PATH=\"$TMPDIR/clang-cand\" SWIFTPM_MODULECACHE_OVERRIDE=\"$TMPDIR/spm-mod-cand\" <target_runtime> test --package-path candidate/.nanolize_diff_harness --scratch-path \"$TMPDIR/spm-cand\" --cache-path \"$TMPDIR/spm-cache-cand\" --manifest-cache local -j 2 --no-parallel --disable-swift-testing`; never write to `/tmp`, use per-side `$TMPDIR` directories), "
                "with NEVER `@testable import` and zero `Process`/`URLSession`/`FileManager`/source-file reads."
            )
        else:
            lang_rules.append(
                "Write standalone external SwiftPM consumer `XCTest` suites (`import XCTest`, `import <PublicModule>`, `final class ProbeTests: XCTestCase`) "
                "using `RefOracle.check(\"<unique_case_label>\") { try expr }` or `XCTAssertEqual`/`XCTAssertThrowsError` "
                "(test via `CLANG_MODULE_CACHE_PATH=\"$TMPDIR/clang-cand\" SWIFTPM_MODULECACHE_OVERRIDE=\"$TMPDIR/spm-mod-cand\" <target_runtime> test --package-path candidate/.nanolize_diff_harness --scratch-path \"$TMPDIR/spm-cand\" --cache-path \"$TMPDIR/spm-cache-cand\" --manifest-cache local -j 2 --no-parallel --disable-swift-testing`; never write to `/tmp`, use per-side `$TMPDIR` directories), "
                "with NEVER `@testable import` and zero `Process`/`URLSession`/`FileManager`/source-file reads."
            )
    elif language == "terraform":
        if twin_mode == "on":
            lang_rules.append(
                "MANDATORY Reference Execution Oracle (`reference_oracle='on'`): write offline `.tftest.hcl` plan-mode probes "
                "(`mock_provider \"<provider>\" { mock_data \"...\" { defaults = { ... } } mock_resource \"...\" { defaults = { id = \"...\", arn = \"arn:aws:...\" } } }` — declaring both default and `alias = \"...\"` `mock_provider` blocks when `configuration_aliases` exist, including `mock_data \"aws_iam_policy_document\" { defaults = { json = \"{\\\"Version\\\":\\\"2012-10-17\\\",\\\"Statement\\\":[]}\" } }` whenever the module evaluates `data \"aws_iam_policy_document\"`, and supplying concrete `mock_resource`/`override_resource` defaults whenever probing outputs derived from computed resource IDs/ARNs so planned values do not collapse to `null` — plus independent multi-line `run \"<case>\" {\n  command = plan\n  variables { ... }\n  ...\n}` blocks without referencing `run.<prev>.*`) "
                "using `ro_check(\"<unique_label>\", <output_or_resource_expr>)` (or multi-line HCL `assert {\n    condition = can(jsonencode(<expr>))\n    error_message = \"ref_oracle:<unique_label>\"\n  }` with each attribute on its own line, "
                "or `expect_failures = [var.<name>]` for input validation checks) WITHOUT referencing private `local.*`, `command = apply`, `file(...)`, or external network sources "
                "(always validate via `python3 ref_oracle_tf.py \"$TMPDIR/probe.tftest.hcl\" <target_runtime>`; if `ref_oracle_tf.py` prints `PREFLIGHT=VALID_DEFERRED_TO_HOST_SANDBOX` because inner session seccomp blocks provider plugin IPC sockets, DO NOT discard the probe—submit that preflight-validated `.tftest.hcl` in `counterexamples` with `probed_clean_symbols: []` so the host Verifier's `check_sandbox` runs full bilateral provider planning and `RefOracle` sealing)."
            )
        elif twin_mode == "off":
            lang_rules.append(
                "Write offline `.tftest.hcl` plan-mode probes (`mock_provider \"<provider>\" { ... }` — including `alias = \"...\"` blocks, `mock_data \"aws_iam_policy_document\"` JSON defaults when `data \"aws_iam_policy_document\"` is present, and concrete `mock_data`/`mock_resource` defaults for computed IDs/ARNs — and independent multi-line `run \"<case>\" {\n  command = plan\n  variables { ... }\n  assert {\n    condition = ...\n    error_message = \"...\"\n  }\n}` blocks with one HCL attribute per line, or `expect_failures = [var.<name>]` without referencing `run.<prev>.*`) "
                "targeting only public `variable.*`, `output.*`, and planned `resource` attributes (do NOT use `ro_check(...)` or `error_message = \"ref_oracle:...\"` macros when `reference_oracle='off'`, NEVER reference private `local.*`, and NEVER use `command = apply`, `file(...)`, or external network sources)."
            )
        else:
            lang_rules.append(
                "Write offline `.tftest.hcl` plan-mode probes (`mock_provider \"<provider>\" { ... }` — including `alias = \"...\"` blocks, `mock_data \"aws_iam_policy_document\"` JSON defaults when `data \"aws_iam_policy_document\"` is present, and concrete `mock_data`/`mock_resource` defaults for computed IDs/ARNs — and independent multi-line `run \"<case>\" {\n  command = plan\n  variables { ... }\n  assert {\n    condition = ...\n    error_message = \"...\"\n  }\n}` blocks with one HCL attribute per line without referencing `run.<prev>.*`, "
                "or `ro_check(\"<label>\", <expr>)` / `expect_failures = [var.<name>]`) targeting only public `variable.*`, `output.*`, and planned `resource` attributes "
                "(NEVER reference private `local.*`, NEVER use `command = apply`, `file(...)`, or external network sources; validate via `python3 ref_oracle_tf.py \"$TMPDIR/probe.tftest.hcl\" <target_runtime>`, and if `ref_oracle_tf.py` outputs `PREFLIGHT=VALID_DEFERRED_TO_HOST_SANDBOX`, submit the preflight-validated `.tftest.hcl` in `counterexamples` with `probed_clean_symbols: []` for host `check_sandbox` execution)."
            )
    fuzz_cfg = dict(cfg.get("differential_fuzzing") or DEFAULT_DIFFERENTIAL_FUZZING)
    if fuzz_cfg.get("enabled") and twin_mode != "off" and language != "terraform":
        f_seeds = int(fuzz_cfg.get("max_seeds", DEFAULT_FUZZ_MAX_SEEDS))
        f_budget = float(fuzz_cfg.get("time_budget_seconds", DEFAULT_FUZZ_TIME_BUDGET_SECONDS))
        sweep_api_by_lang = {
            "python": (
                f"`ref_oracle.sweep(target_fn, lambda rng: (rng.int(-64, 64), rng.ascii_str(rng.int(0, 24))), seeds={f_seeds}, time_budget_seconds={f_budget})` "
                f"(or `ref_oracle.sweep(lambda rng: ..., seeds={f_seeds}, time_budget_seconds={f_budget})`, using `ref_oracle.Rng` methods `int/float/bool/choice/bytes/ascii_str/ints/floats` and `ref_oracle.Args(*args, **kwargs)` for keyword args; never `import random`)"
            ),
            "node": (
                f"`ref_oracle.sweep('case', (rng) => targetFn(rng.ascii(rng.int(0, 24)), rng.int(-32, 32)), {{ seeds: {f_seeds}, timeBudgetSeconds: {f_budget} }})` "
                "(or `await ref_oracle.sweepAsync(...)`, using `rng.int/float/bool/choice/bytes/ascii`; never `Math.random()`)"
            ),
            "go": (
                f"`refOracleSweep(t, \"case\", {f_seeds}, func(rng *roRng) (any, error) {{ return targetFn(rng.ASCII(rng.Int(0, 24))) }})` "
                "(using `rng.Int/Float/Bool/Bytes/ASCII`; never `math/rand`)"
            ),
            "rust": (
                f"`ref_oracle::sweep(\"case\", {f_seeds}, |rng| {{ let n = rng.usize(0, 64); target_fn(&rng.bytes(n)) }})` "
                "(using `rng.int/usize/float/bool/bytes/ascii`)"
            ),
            "cpp": (
                f"`ref_oracle::sweep(\"case\", {f_seeds}, [&](ref_oracle::Rng& rng) {{ auto b = rng.bytes(static_cast<size_t>(rng.next_int(0, 128))); return target_fn(b.data(), b.size()); }})` "
                "(using `rng.next_int/next_double/next_bool/bytes/ascii`)"
            ),
            "swift": (
                f"`RefOracle.sweep(\"case\", seeds: {f_seeds}) {{ rng in try targetFn(rng.ascii(rng.int(0, 32))) }}` "
                "(using `rng.int/double/bool/bytes/ascii`)"
            ),
        }
        sweep_syntax = sweep_api_by_lang.get(language, sweep_api_by_lang["python"])
        lang_rules.append(
            f"Seeded Property Sweep ENABLED (`differential_fuzzing`: max_seeds={f_seeds}, time_budget_seconds={f_budget}s): "
            f"alongside targeted boundary tests, use {sweep_syntax} on data-format/container/stateful/numerical hotspots to check hundreds of deterministic seeded combinations in one call. "
            "The runtime automatically stops at `time_budget_seconds` on heavy/ML targets so sweeps never hang, and records the exact executed seed count for 100% deterministic replay; when a specific `#seed=K` diverges during bilateral exploration, you may either pin that seed (`seeds=[K]` in Python/Node or `Rng(K)` with `check`) or keep the concise `sweep(...)` check."
        )
    runtime_key = "target_python" if language == "python" else "target_runtime"
    if language == "python":
        runtime_hint_rule = (
            "MANDATORY before returning JSON: execute every proposed counterexample in the sandbox against BOTH original/ and candidate/ using target_python (do not assume bare system python has target dependencies) to verify original/ PASSES and candidate/ FAILS; never submit unexecuted paper-only guesses (original/tests is intentionally excluded from this workspace)."
        )
    elif language == "terraform" and twin_mode != "off":
        runtime_hint_rule = (
            "MANDATORY before returning JSON: validate every proposed `.tftest.hcl` counterexample in the sandbox via `python3 ref_oracle_tf.py \"$TMPDIR/probe.tftest.hcl\" <target_runtime>` (confirming original/ PASSES and candidate/ FAILS, or confirming `PREFLIGHT=VALID_DEFERRED_TO_HOST_SANDBOX` when inner session seccomp defers provider plugin IPC to the host `check_sandbox`); never submit unvalidated paper-only guesses (original/tests is intentionally excluded from this workspace)."
        )
    else:
        runtime_hint_rule = (
            "MANDATORY before returning JSON: execute every proposed counterexample in the sandbox against BOTH original/ and candidate/ using target_runtime (keep cargo/build invocations offline) to verify original/ PASSES and candidate/ FAILS; never submit unexecuted paper-only guesses (original/tests is intentionally excluded from this workspace)."
        )
    retry_block: dict | None = None
    if isinstance(previous_attempt, dict):
        raw_reason_tag = str(previous_attempt.get("reason") or "zero_verified_divergences")
        reason_tag = (
            "zero_verified_divergences"
            if raw_reason_tag == "zero_verified_kills"
            else raw_reason_tag
        )
        rej_prev = {
            ("candidate_passed_unchanged" if k == "candidate_not_killed" else str(k)): v
            for k, v in (previous_attempt.get("rejected_statuses") or {}).items()
        }
        twin_hint = (
            " IMPORTANT (`reference_oracle='on'` / `twin_oracle_required`): every `behavior_divergence`/`anti_hardcoding` test MUST invoke the Reference Oracle (`ref_oracle`) rather than plain assertions only, because plain-assertion-only tests are mechanically rejected at Gate 1."
            if (twin_mode == "on" and rej_prev.get("ast_vetoed", 0) > 0)
            else ""
        )
        tf_retry_hint = (
            " For Terraform (`language='terraform'`): validate each `.tftest.hcl` probe via `python3 ref_oracle_tf.py \"$TMPDIR/probe.tftest.hcl\" <target_runtime>`; "
            "when `ref_oracle_tf.py` prints `PREFLIGHT=VALID_DEFERRED_TO_HOST_SANDBOX` (inner session seccomp blocking provider plugin IPC), submit that preflight-validated `.tftest.hcl` in `counterexamples` (with `probed_clean_symbols: []`) so the host Verifier's `check_sandbox` runs full bilateral provider planning, and supply concrete `mock_data`/`mock_resource` JSON and ARN defaults (including `mock_data \"aws_iam_policy_document\" { defaults = { json = \"{\\\"Version\\\":\\\"2012-10-17\\\",\\\"Statement\\\":[]}\" } }`) whenever `rejected_statuses` reports `insufficient_provider_mocks`."
            if (language == "terraform" and twin_mode != "off")
            else ""
        )
        mandatory_msg = (
            "Your previous attempt was interrupted by an automated provider safety filter while inspecting low-level code. "
            "Rephrase your sandbox tests strictly as ordinary functional public-API input/output checks on logical values and return codes (avoid writing raw pointer-address tracking harnesses or security-oriented wording), verify original/ PASSES and candidate/ FAILS, and return JSON."
            if reason_tag == "provider_policy_rephrase"
            else (
                "Your previous attempt produced 0 verified counterexamples. "
                "You MUST validate each `.tftest.hcl` probe in the sandbox via `python3 ref_oracle_tf.py \"$TMPDIR/probe.tftest.hcl\" <target_runtime>` before returning JSON, keeping probes verified to PASS on original/ and FAIL on candidate/ (or printing `PREFLIGHT=VALID_DEFERRED_TO_HOST_SANDBOX` when inner session seccomp defers provider plugin IPC to host `check_sandbox`), sweeping untested branches across the 6 boundary dimensions, and returning [] only after probing confirms equivalence."
                if (language == "terraform" and twin_mode != "off")
                else (
                    "Your previous attempt produced 0 verified bilateral counterexamples. "
                    "You MUST actually run commands in the sandbox using the target runtime to test candidate divergences against BOTH original/ and candidate/ before returning JSON. "
                    "Keep ONLY tests empirically verified to PASS on original/ and FAIL on candidate/, sweep untested branches across the 6 boundary dimensions, and return [] only after empirical probing confirms equivalence."
                )
            )
        )
        retry_block = {
            "attempt": int(previous_attempt.get("attempt") or 2),
            "reason": reason_tag,
            "rejected_statuses": rej_prev,
            "failed_targets": list(previous_attempt.get("failed_targets") or [])[:15],
            "mandatory_action": mandatory_msg + twin_hint + tf_retry_hint,
        }
    gc_strict, _, contract_mods_pl, _ = _graph_contract_scope(plan, language, original_root=original_root)
    allowed_eps_pl = sorted(contract_mods_pl) if (language == "node" and gc_strict and contract_mods_pl) else []
    uncovered_exports_rule = (
        (
            "An explicit graph_contract governs this repository: NEVER spend Stage B slots proposing missing_public_symbol or missing_public_module for uncontracted internal submodules/helpers that the Author legitimately consolidated; focus on behavioral divergences, narrowed signatures, or suspected hardcoding on existing/contracted public APIs."
            + (
                f" Every repository import in your probe MUST load strictly through the package's public entrypoint(s) {allowed_eps_pl} (never import internal helper or pure-type submodules directly, even when testing internal hotspot diffs)."
                if allowed_eps_pl
                else ""
            )
        )
        if gc_strict
        else (
            "When surface_diff lists uncovered_missing_public_modules, uncovered_missing_public_symbols, or "
            "uncovered_narrowed_signatures (not in already_covered_by_static_surface), verify them first with concise "
            "missing_public_module / missing_public_symbol / signature_narrowed probes alongside behavioral divergences; "
            "you may also target other uncovered public module-level exports (including public helpers/classes/constants outside __all__)."
        )
    )
    shard_rules: list[str] = []
    if is_sharded:
        if shard.get("cluster_mode") == "module_group":
            shard_rules.append(
                "This session runs as a focused module-group shard within a shared capability (see shard_id, shard_total, and assigned_modules). "
                "Focus your source-diff inspection and behavioral probes on hotspots in assigned_modules while invoking them through the package's public API entrypoint(s)."
            )
        else:
            shard_rules.append(
                "This session runs as a focused shard (see shard_id, shard_total, assigned_capabilities, and assigned_modules). "
                "You have full read/import access to the entire repository to construct inputs and test cross-module interactions, "
                "but every counterexample MUST target a public API in your assigned scope or execute through at least one assigned module."
            )
    return {
        "round": round_no,
        "language": language,
        "reference_oracle_mode": twin_mode,
        "incremental_outbox_path": f"./{CHALLENGER_OUTBOX_FILENAME}",
        **({"differential_fuzzing": fuzz_cfg} if fuzz_cfg.get("enabled") else {}),
        "max_counterexamples": int(shard["slots"]) if is_sharded else resolve_effective_test_budget(cfg, plan),
        "kept_capabilities": kept,
        "excluded_capabilities": removed,
        "already_covered_by_static_surface": covered,
        **({"graph_contract_strict": True} if gc_strict else {}),
        **({"allowed_public_entrypoints": allowed_eps_pl} if allowed_eps_pl else {}),
        **(
            {
                "shard_id": int(shard["shard_id"]),
                "shard_total": int(shard["shard_total"]),
                "assigned_capabilities": list(shard.get("assigned_capabilities") or []),
                "assigned_modules": list(shard.get("assigned_modules") or []),
                **({"is_low_risk_rotation_shard": True} if shard.get("is_low_risk_rotation_shard") else {}),
            }
            if is_sharded
            else {}
        ),
        **({"prior_ratchet_symbols": prior_ratchet[:30]} if prior_ratchet else {}),
        **({"current_round_locked_symbols": current_locked[:30]} if current_locked else {}),
        **({"prior_probed_clean_symbols": prior_probed[:40]} if prior_probed else {}),
        **({"stage_a_rejected_on_original": orig_rejected[:20]} if orig_rejected else {}),
        **({runtime_key: target_python} if target_python else {}),
        **({"previous_attempt_feedback": retry_block} if retry_block else {}),
        "surface_diff": {
            "branch_reductions": ranked_branch_reductions,
            "semantic_drifts": ranked_semantic_drifts,
            "suspected_hardcoding": ranked_hardcoding,
            "uncovered_missing_public_modules": uncovered_modules,
            "uncovered_missing_public_symbols": uncovered_symbols,
            "uncovered_narrowed_signatures": uncovered_sigs,
            **({"native_cuda_hotspots": native_cuda_hotspots[:20]} if native_cuda_hotspots else {}),
        },
        "rules": [
            "Static API surface checks already enforce public API consistency (for drop-in / in-place replacement) on every symbol listed in already_covered_by_static_surface; NEVER duplicate those symbols.",
            "Symbols listed in stage_a_rejected_on_original already failed Gate 2 on Original in this round (e.g. non-importable or environment-gated); do NOT waste slots retrying them.",
            "Focus your slots on behavioral equivalence behind existing public APIs (max_counterexamples is an upper cap, not a quota to fill; omit unpromised internal implementation artifacts and candidate fixes of original defects): reduced control flow (branch_reductions), branch-preserving AST semantic & compatibility hazards (semantic_drifts: inplace_mutation_added/dropped, copy_guard_dropped, none_identity_coerced, tensor_meta_dropped, protocol_attr_dropped, delegation_kwarg_widened, except_catch_widened, try_attr_replaced_by_hasattr, first_index_replaced_by_default_iter, exception_or_context_dropped, operator_drift, guard_dropped_small—plus any item carrying compatibility_probe_hint), stub/placeholder implementations, and suspected_hardcoding. All hotspot lists are pre-ranked top-to-bottom by risk (sealed_coverage='uncovered' first, balanced across modules, with previously_probed entries demoted); start from the top unprobed method-level entries.",
            "Two-tier slot priority for strict drop-in replacement: (Tier 1) first cover functional, numerical, container/indexing, state/weight-conversion, and hardcoding defects on valid public inputs; (Tier 2 — when an entry carries compatibility_probe_hint, or you revisit rotated prior_clean symbols) enforce strict drop-in rejection and exception-propagation contracts—including argument types or keywords rejected by Original that Candidate accidentally accepts (e.g. explicit k=k keyword delegation widened to positional or *args/**kwargs), exceptions propagated by Original (such as IndexError, KeyError, TypeError, or ValueError) that Candidate silently swallows via widened except tuples or hasattr branches, and zero-argument callback, empty-container, or exhausted-iterator boundary exception contracts.",
            "Systematically sweep 6 boundary dimensions across retained public APIs: (1) empty/null/zero/single-element/degenerate inputs, (2) relational cutpoints and numeric limits (< vs <=, +-1, overflow, NaN/Inf, int/float truncation), (3) type/dtype/device/encoding/streaming-chunk variants, (4) optional parameters and positional-vs-keyword combinations, (5) error semantics and state/side-effect invariants (invalid-input exception types, out-of-bounds propagation, in-place vs copy, repeated calls), and (6) symmetric sibling classes and parallel helpers in the same module.",
            uncovered_exports_rule,
            "Symbols in prior_ratchet_symbols already have passing ratchet checks from earlier rounds; only target them again if you spot a remaining behavioral defect or stub in the current candidate code, never just to re-test importability.",
            *(
                [
                    "Symbols in current_round_locked_symbols were already proven failing on the current candidate in this round and are queued for repair; do NOT duplicate the same failure mode—spend your slots on fresh hotspots or orthogonal behavioral dimensions."
                ]
                if current_locked
                else []
            ),
            "Symbols in prior_probed_clean_symbols were already empirically tested against both original/ and candidate/ on unchanged candidate files in earlier rounds and confirmed equivalent on happy-path inputs; prioritize fresh unprobed hotspots (previously_probed != true) first, and when revisiting rotated prior-clean entries (probe_status='prior_clean_rotate_negative_dims') probe orthogonal negative dimensions such as invalid-argument rejection, exception propagation, callback arity, or iterator exhaustion.",
            "In probed_clean_symbols, list ONLY specific public method/function paths that you empirically executed in the sandbox against BOTH original/ and candidate/ during this round and confirmed behaviorally equivalent (hence omitted from counterexamples); NEVER include symbols that were only read without runtime execution.",
            "Workflow efficiency: first inspect source diffs between original/ and candidate/ in your scope (treating private/internal helper diffs only as clues—always trace upward to a retained public API caller and test observable I/O or state invariants), batch multiple probes into shared test files or a single bilateral shell command (aim for <= 6-8 total shell calls per session), and stop promptly with probed_clean_symbols after exercising every non-trivial behavioral diff and fresh (previously_probed != true) hotspot with boundary cases.",
            "Incremental checkpointing (anti-timeout loss): as soon as any standalone probe is empirically verified in the sandbox to PASS on original/ and FAIL on candidate/, immediately append one JSON line ({category, target_capability, target_symbol, rationale, test_code}) to incremental_outbox_path ('./nanolize_verified_probes.jsonl') before moving on to the next hotspot, and still return your full final JSON response at the end.",
            "Test only public, non-private APIs of kept capabilities in submitted test_code; never access private _ attributes, private modules, dynamic getattr/import_module, inspect.getsource, repr(), or exact exception strings.",
            "When targeting suspected_hardcoding or branch_reductions, include multiple distinct sibling inputs.",
            "Always set method-level target_symbol precision: when testing a class method, associated function, or property behavior, target_symbol MUST name the specific public method/callable path (e.g., pkg.mod.Class.method, crate::mod::Type::method, pkg.Type.Method, ns::Class::method, file.js:Class.method, Module.Type.method), never just a coarse class or module name.",
            "Never import excluded capabilities or their root-package re-export aliases.",
            *shard_rules,
            *lang_rules,
            runtime_hint_rule,
        ],
    }


def _extract_imported_targets(test_code: str) -> set[str]:
    """Return dotted module/symbol targets statically imported by ``test_code``."""
    if not isinstance(test_code, str) or not test_code.strip():
        return set()
    try:
        tree = ast.parse(test_code)
    except SyntaxError:
        return set()
    targets: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name and alias.name not in _REF_ORACLE_MODULES and not any(alias.name.startswith(m + ".") for m in _REF_ORACLE_MODULES):
                    targets.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod and mod not in _REF_ORACLE_MODULES and not any(mod.startswith(m + ".") for m in _REF_ORACLE_MODULES):
                targets.add(mod)
                for alias in node.names:
                    if alias.name and alias.name != "*":
                        targets.add(f"{mod}.{alias.name}")
    return targets


def _is_redundant_with_static_surface(
    proposal: dict,
    accepted_static_missing: set[str],
    accepted_static_sig: set[str],
    uncovered_missing_symbols: set[str] | None = None,
    *,
    language: str = "python",
    import_extractor=None,
) -> bool:
    """Return True if an LLM proposal duplicates a target already proven by static surface checks this round."""
    sym = _sanitize_symbol(proposal.get("target_symbol", ""), language=language)
    cat = proposal.get("category", "")
    sep = ":" if language == "node" else ("::" if language in ("rust", "cpp") else ".")
    # 1. Qualified target_symbol exact/child match against static missing symbols or narrowed signatures.
    if sym:
        for covered in accepted_static_missing:
            if sym == covered or sym.startswith(covered + ".") or sym.startswith(covered + sep):
                return True
        if cat == "signature_narrowed" and sym in accepted_static_sig:
            return True

    # 2. Import inspection on test_code: closes unqualified behavior_divergence leaks
    #    (e.g. `from pkg.utils import FormatReplace` or `import { Foo } from '../src/a.mjs'`)
    #    and cross-module short-name collisions.
    if accepted_static_missing:
        extractor = import_extractor or (_extract_imported_targets if language == "python" else None)
        imported = extractor(proposal.get("test_code", "")) if extractor is not None else set()
        if imported:
            for imp in imported:
                for covered in accepted_static_missing:
                    if imp == covered or imp.startswith(covered + ".") or imp.startswith(covered + sep):
                        return True
                    if sym and "." not in sym and ":" not in sym and f"{imp}{sep}{sym}" == covered:
                        return True
        elif sym and "." not in sym and ":" not in sym and cat in ("missing_public_module", "missing_public_symbol"):
            uncovered = uncovered_missing_symbols or set()
            has_uncovered_same_name = any(u == sym or u.endswith("." + sym) or u.endswith(sep + sym) for u in uncovered)
            if not has_uncovered_same_name:
                for covered in accepted_static_missing:
                    if covered.endswith("." + sym) or covered.endswith(sep + sym):
                        return True
    return False


# ---------------------------------------------------------------------------
# Full Round Orchestration
# ---------------------------------------------------------------------------

def _hash_candidate_path(candidate_root: Path, rel_path: str) -> str | None:
    """Return a deterministic sha256 digest for a file or directory under ``candidate_root``."""
    if not rel_path:
        return None
    target = (Path(candidate_root) / rel_path)
    try:
        resolved_root = Path(candidate_root).resolve()
        resolved_target = target.resolve()
        resolved_target.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    if resolved_target.is_file():
        try:
            h = hashlib.sha256(resolved_target.read_bytes())
            # Mix in sibling, ancestor-package, and root native C++/CUDA sources (.cu/.cuh/.cpp/.c/.h)
            # so Author edits to compiled kernels (e.g. `pkg/csrc/*.cu` or `csrc/*.cu`) automatically
            # invalidate probed-clean Python wrapper demotion.
            native_exts = {".cu", ".cuh", ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp"}
            pkg_dir = resolved_target.parent
            if resolved_target.suffix == ".py" and pkg_dir.is_dir():
                from . import differential_adapters as _da

                anc_dirs: list[Path] = []
                cur_anc = pkg_dir
                for _ in range(5):
                    anc_dirs.append(cur_anc)
                    if cur_anc == resolved_root:
                        break
                    nxt = cur_anc.parent
                    if nxt == cur_anc:
                        break
                    try:
                        nxt.relative_to(resolved_root)
                    except ValueError:
                        break
                    cur_anc = nxt
                if resolved_root not in anc_dirs:
                    anc_dirs.append(resolved_root)
                seen_nat: set[str] = set()
                native_rels: list[str] = []
                for idx_a, anc in enumerate(anc_dirs):
                    for sub_name in ("csrc", "cuda", "native", "kernels"):
                        sub_p = anc / sub_name
                        if sub_p.is_dir():
                            sub_prefix = sub_p.relative_to(resolved_root).as_posix()
                            for nrel in _da._walk_repo_files(sub_p, _da._CPP_SKIP_LIB_DIRS | _da._COMMON_WALK_SKIP_DIRS, exts=native_exts, max_files=256):
                                full_rel = f"{sub_prefix}/{nrel}" if sub_prefix != "." else nrel
                                if full_rel not in seen_nat:
                                    seen_nat.add(full_rel)
                                    native_rels.append(full_rel)
                                    if len(native_rels) >= 256:
                                        break
                        if len(native_rels) >= 256:
                            break
                    if idx_a == 0 and len(native_rels) < 256:
                        for np in sorted(anc.iterdir()):
                            if np.is_file() and np.suffix.lower() in native_exts:
                                full_rel = np.relative_to(resolved_root).as_posix()
                                if full_rel not in seen_nat:
                                    seen_nat.add(full_rel)
                                    native_rels.append(full_rel)
                                    if len(native_rels) >= 256:
                                        break
                    if len(native_rels) >= 256:
                        break
                for full_rel in sorted(native_rels):
                    h.update(b"\0native:")
                    h.update(full_rel.encode("utf-8", errors="replace"))
                    h.update(b"\0")
                    h.update((resolved_root / full_rel).read_bytes())
            return h.hexdigest()
        except OSError:
            return None
    if resolved_target.is_dir():
        h = hashlib.sha256()
        files = sorted(
            p for p in resolved_target.iterdir()
            if p.is_file() and not p.name.endswith("_test.go") and not p.name.endswith(".pyc") and not p.name.startswith(".")
        )
        if not files:
            return None
        for fp in files:
            try:
                h.update(fp.name.encode("utf-8", errors="replace"))
                h.update(b"\0")
                h.update(fp.read_bytes())
                h.update(b"\0")
            except OSError:
                return None
        return h.hexdigest()
    return None


def _build_surface_symbol_path_map(surface_diff: dict | None, language: str) -> dict[str, str]:
    """Map sanitized symbols and canonical aliases from ``surface_diff`` to candidate relative paths."""
    mapping: dict[str, str] = {}
    if not isinstance(surface_diff, dict):
        return mapping
    for bucket in (
        "branch_reductions",
        "semantic_drifts",
        "suspected_hardcoding",
        "narrowed_signatures",
        "missing_public_symbols",
        "missing_public_modules",
    ):
        for item in (surface_diff.get(bucket) or ()):
            if not isinstance(item, dict):
                continue
            rel = item.get("_cand_path") or item.get("path") or item.get("relpath")
            if not isinstance(rel, str) or not rel:
                continue
            for field in ("qualified", "symbol", "module"):
                raw = item.get(field)
                if not isinstance(raw, str) or not raw:
                    continue
                san = _sanitize_symbol(raw, language=language)
                if not san:
                    continue
                for alias in _canonical_symbol_aliases(san, language):
                    mapping.setdefault(alias, rel)
    return mapping


def _resolve_symbol_candidate_relpath(
    sym: str,
    candidate_root: Path,
    *,
    language: str,
    surface_path_map: dict[str, str],
) -> str | None:
    """Resolve a probed symbol to its relative source file/dir path under ``candidate_root``."""
    for alias in _canonical_symbol_aliases(sym, language):
        mapped = surface_path_map.get(alias)
        if mapped and (candidate_root / mapped).exists():
            return mapped
    if language == "python":
        parts = [p for p in sym.split(".") if p]
        py_roots: list[tuple[str, Path]] = [("", candidate_root)]
        if (candidate_root / "src").is_dir():
            py_roots.append(("src/", candidate_root / "src"))
        for root_pref, base_dir in py_roots:
            for k in range(len(parts), 0, -1):
                prefix = "/".join(parts[:k])
                mod_py = f"{prefix}.py"
                if (base_dir / mod_py).is_file():
                    return f"{root_pref}{mod_py}"
                init_py = f"{prefix}/__init__.py"
                if (base_dir / init_py).is_file():
                    # When resolving a re-exported class/method via `<pkg>/__init__.py`
                    # (e.g. `pkg.structures.RotatedBoxes.scale`), follow `import_origins` to the
                    # defining submodule `.py` so edits to that submodule auto-invalidate the hash.
                    if k < len(parts):
                        attr = parts[k]
                        surf = _parse_module_surface(
                            base_dir / init_py,
                            module_name=".".join(parts[:k]),
                            is_package_init=True,
                        )
                        origins = (surf or {}).get("import_origins") or {}
                        origin_mod = origins.get(attr)
                        if isinstance(origin_mod, str) and origin_mod:
                            oparts = [p for p in origin_mod.split(".") if p]
                            for j in range(len(oparts), 0, -1):
                                opref = "/".join(oparts[:j])
                                if (base_dir / f"{opref}.py").is_file():
                                    return f"{root_pref}{opref}.py"
                        # If the symbol is not directly defined in `__init__.py`, hash the package
                        # directory so any submodule edit conservatively invalidates the clean entry.
                        local_defs = set((surf or {}).get("functions") or ()) | set((surf or {}).get("classes") or ())
                        if attr not in local_defs and (base_dir / prefix).is_dir():
                            return f"{root_pref}{prefix}"
                    return f"{root_pref}{init_py}"
    elif language == "node" and ":" in sym:
        file_part = sym.split(":", 1)[0]
        if file_part and (candidate_root / file_part).is_file():
            return file_part
    elif language in ("rust", "cpp") and "::" in sym:
        first = sym.split("::", 1)[0]
        if first and (candidate_root / first).is_file():
            return first
    elif language == "go" and "." in sym:
        pkg = sym.split(".", 1)[0]
        if pkg and (candidate_root / pkg).is_dir():
            return pkg
    return None


_DYNAMIC_COUPLING_HINT_RE = re.compile(
    r"(?:^\s*@[A-Za-z_][A-Za-z0-9_.]*|\bRegistry\b|\bregister\s*\(|\bimportlib\b|\b__getattr__\b)",
    re.M,
)


def _symbol_package_dir_key(rel_path: str | None) -> str:
    if not rel_path:
        return ""
    norm = _normalize_plan_rel(rel_path)
    if "/" not in norm:
        return ""
    return norm.rsplit("/", 1)[0]


def _compute_candidate_pkg_coupling_hashes(
    candidate_root: Path,
    plan: dict | None,
) -> dict[str, str]:
    """Hash package-level dynamic coupling files (``__init__.py``, decorators, registries, configs) per package dir."""
    retained = sorted(_plan_exact_retained_sources(plan))
    if not retained:
        return {}
    by_pkg: dict[str, list[tuple[str, bytes]]] = {}
    for rel in retained:
        fp = candidate_root / rel
        try:
            if fp.is_symlink() or not fp.is_file() or fp.stat().st_size > 2_000_000:
                continue
            raw = fp.read_bytes()
        except OSError:
            continue
        base = rel.rsplit("/", 1)[-1].lower()
        is_coupling = (
            base in ("__init__.py", "index.ts", "index.js", "mod.rs", "lib.rs")
            or "config" in base
            or "registr" in base
            or bool(_DYNAMIC_COUPLING_HINT_RE.search(raw.decode("utf-8", errors="ignore")))
        )
        if not is_coupling:
            continue
        pkg_k = _symbol_package_dir_key(rel)
        by_pkg.setdefault(pkg_k, []).append((rel, raw))
    out: dict[str, str] = {}
    for pkg_k, entries in by_pkg.items():
        h = hashlib.sha256()
        for rel, raw in entries:
            h.update(rel.encode("utf-8", errors="replace"))
            h.update(b"\0")
            h.update(raw)
            h.update(b"\0")
        out[pkg_k] = h.hexdigest()
    return out


def _build_symbol_cone_hash_map(aligned_cones: list | None, language: str) -> dict[str, str]:
    """Map canonical symbol aliases to their ``cand_cone_sha256`` from ``codegraph`` alignment."""
    cone_map: dict[str, str] = {}
    for cone in (aligned_cones or ()):
        csha = str(getattr(cone, "cand_cone_sha256", "") or "")
        if not csha:
            continue
        ckey = str(getattr(cone, "contract_key", "") or "")
        if ":" in ckey:
            parts = ckey.split(":", 2)
            if len(parts) == 3:
                cand_q = f"{parts[1]}.{parts[2]}" if language == "python" else f"{parts[1]}:{parts[2]}"
                san_q = _sanitize_symbol(cand_q, language=language)
                if san_q:
                    for al in _canonical_symbol_aliases(san_q, language):
                        cone_map.setdefault(al, csha)
        c_ent = getattr(cone, "cand_entry", None)
        if c_ent is not None:
            for qcand in (getattr(c_ent, "qualified_name", ""), getattr(c_ent, "name", "")):
                san_c = _sanitize_symbol(str(qcand or ""), language=language)
                if san_c and ("." in san_c or "::" in san_c):
                    for al in _canonical_symbol_aliases(san_c, language):
                        cone_map.setdefault(al, csha)
    return cone_map


def _valid_prior_probed_clean_symbols(
    ledger: dict,
    candidate_root: Path,
    *,
    current_round: int,
    language: str,
    surface_path_map: dict[str, str],
    current_cone_hashes: dict[str, str] | None = None,
    current_pkg_coupling_hashes: dict[str, str] | None = None,
) -> list[str]:
    """Return prior-round probed-clean symbols whose candidate file, k-hop call cone, and package coupling hashes are unchanged."""
    latest: dict[str, tuple[str | None, str | None, str | None, tuple[str, str] | None, bool]] = {}
    for prev_r in (ledger.get("rounds") or ()):
        if not isinstance(prev_r, dict) or prev_r.get("round", 0) >= current_round:
            continue
        for sym in prev_r.get("withdrawn_clean_symbols", ()):
            latest.pop(sym, None)
        fhashes = prev_r.get("stage_b_probed_file_hashes")
        fpaths = prev_r.get("stage_b_probed_file_paths")
        chashes = prev_r.get("stage_b_probed_cone_hashes")
        phashes = prev_r.get("stage_b_probed_pkg_hashes")
        has_hash_ledger = isinstance(fhashes, dict)
        for sym in (prev_r.get("stage_b_probed_targets") or ()):
            if not isinstance(sym, str) or not sym:
                continue
            rec_hash = fhashes.get(sym) if isinstance(fhashes, dict) else None
            rec_path = fpaths.get(sym) if isinstance(fpaths, dict) else None
            rec_cone = chashes.get(sym) if isinstance(chashes, dict) else None
            raw_pkg = phashes.get(sym) if isinstance(phashes, dict) else None
            rec_pkg = (
                (str(raw_pkg[0]), str(raw_pkg[1]))
                if isinstance(raw_pkg, (list, tuple)) and len(raw_pkg) == 2 and isinstance(raw_pkg[1], str)
                else None
            )
            latest[sym] = (rec_path, rec_hash, rec_cone, rec_pkg, has_hash_ledger)

    valid: list[str] = []
    for sym, (rec_path, rec_hash, rec_cone, rec_pkg, has_hash_ledger) in sorted(latest.items()):
        if not has_hash_ledger:
            valid.append(sym)
            continue
        if not isinstance(rec_hash, str) or not rec_hash:
            continue
        rel = rec_path or _resolve_symbol_candidate_relpath(
            sym, candidate_root, language=language, surface_path_map=surface_path_map
        )
        if not rel:
            continue
        cur_hash = _hash_candidate_path(candidate_root, rel)
        if cur_hash is None or cur_hash != rec_hash:
            continue
        # Invalidate if downstream k-hop private helper or constructor cone changed in `codegraph`!
        if isinstance(rec_cone, str) and rec_cone and current_cone_hashes:
            cur_cone = None
            for al in _canonical_symbol_aliases(sym, language):
                if al in current_cone_hashes:
                    cur_cone = current_cone_hashes[al]
                    break
            if cur_cone is not None and cur_cone != rec_cone:
                continue
        # Conservatively invalidate across package when `__init__.py` / decorator / registry / config changed!
        if rec_pkg is not None and current_pkg_coupling_hashes is not None:
            pkg_k, prev_pkg_sha = rec_pkg
            if current_pkg_coupling_hashes.get(pkg_k) != prev_pkg_sha:
                continue
        valid.append(sym)
    return valid


_PROVIDER_POLICY_BLOCK_RE = re.compile(
    r"flagged for possible cybersecurity risk"
    r"|cyber permissive safeguards"
    r"|apply for daybreak access"
    r"|content_policy_violation"
    r"|content filtering policy"
    r"|flagged as potentially violating our usage policy"
    r"|safety_system",
    re.I,
)


def _is_provider_policy_block(raw_resp) -> bool:
    """Return True if a failed challenger runner envelope indicates provider safety/cybersecurity screening."""
    if not isinstance(raw_resp, dict):
        return False
    if raw_resp.get("provider_policy_blocked") is True:
        return True
    if raw_resp.get("status") == "completed":
        return False
    try:
        blob = json.dumps(raw_resp, ensure_ascii=False)
    except (TypeError, ValueError):
        blob = str(raw_resp)
    return bool(_PROVIDER_POLICY_BLOCK_RE.search(blob))


def _counted_completed_rounds(ledger: dict | None) -> list[dict]:
    rounds = (ledger or {}).get("rounds") if isinstance(ledger, dict) else None
    if not isinstance(rounds, list):
        return []
    return [
        r
        for r in rounds
        if isinstance(r, dict)
        and r.get("counted", True) is not False
        and not r.get("challenger_unavailable")
        and not r.get("oracle_unavailable")
    ]


def is_early_stop_triggered(cfg: dict, plan: dict | None = None, ledger: dict | None = None) -> bool:
    """Return True when ``max_rounds='auto'`` and ``early_stop`` detected diminishing discovery returns."""
    if cfg.get("max_rounds", DEFAULT_MAX_ROUNDS) != "auto":
        return False
    es_cfg = dict(cfg.get("early_stop") or DEFAULT_EARLY_STOP)
    if not es_cfg.get("enabled", True):
        return False
    completed = _counted_completed_rounds(ledger)
    min_rounds = max(1, int(es_cfg.get("min_rounds", DEFAULT_EARLY_STOP_MIN_ROUNDS)))
    patience = max(1, int(es_cfg.get("patience_rounds", DEFAULT_EARLY_STOP_PATIENCE)))
    min_new = max(1, int(es_cfg.get("min_new_counterexamples", DEFAULT_EARLY_STOP_MIN_NEW)))
    if len(completed) < max(min_rounds, patience):
        return False
    window = completed[-patience:]
    if int(window[-1].get("accepted", 0) or 0) <= 0:
        return False
    return all(int(r.get("accepted", 0) or 0) < min_new for r in window)


def resolve_effective_max_rounds(cfg: dict, plan: dict | None = None, ledger: dict | None = None) -> int:
    """Resolve active differential testing round ceiling, extending ``max_rounds='auto'`` while rounds keep making verified progress."""
    raw = cfg.get("max_rounds", DEFAULT_MAX_ROUNDS)
    if isinstance(raw, int) and not isinstance(raw, bool):
        return max(1, min(raw, MAX_ROUNDS))
    from . import differential_adapters

    kept_files = len(differential_adapters._plan_kept_files(plan)) if isinstance(plan, dict) else 0
    sel_kept = len((plan.get("selection") or {}).get("kept") or ()) if isinstance(plan, dict) else 0
    if kept_files <= 2 and sel_kept <= 1:
        base_floor, hard_cap = 3, 6
    elif kept_files <= 15 and sel_kept <= 5:
        base_floor, hard_cap = 4, 8
    else:
        base_floor, hard_cap = 5, AUTO_MAX_ROUNDS_CAP
    es_cfg = dict(cfg.get("early_stop") or DEFAULT_EARLY_STOP)
    es_enabled = bool(es_cfg.get("enabled", True))
    if es_enabled:
        hard_cap = max(1, min(int(es_cfg.get("auto_max_rounds", DEFAULT_EARLY_STOP_AUTO_MAX_ROUNDS)), MAX_ROUNDS))
        base_floor = min(base_floor, hard_cap)
    completed = _counted_completed_rounds(ledger)
    if not completed:
        return base_floor
    rounds_run = int((ledger or {}).get("rounds_run", 0) or 0)
    if es_enabled and is_early_stop_triggered(cfg, plan, ledger):
        return min(hard_cap, max(1, rounds_run))
    if int(completed[-1].get("accepted", 0) or 0) > 0:
        return min(hard_cap, max(base_floor, rounds_run + 1))
    return min(hard_cap, max(base_floor, rounds_run))


def _unwrap_challenger_response(raw_resp) -> tuple[dict | None, str | None]:
    """Accept either a direct schema dict (tests) or an effort_runner receipt envelope."""
    if raw_resp is None:
        return None, "challenger_empty_response"
    if not isinstance(raw_resp, dict):
        return None, "invalid_challenger_response_type"
    if "status" in raw_resp and "counterexamples" not in raw_resp:
        if raw_resp.get("status") != "completed":
            return None, f"challenger_status:{raw_resp.get('status')}"
        inner = raw_resp.get("result")
        if isinstance(inner, dict):
            return inner, None
        return None, "challenger_missing_result"
    return raw_resp, None


_NATIVE_OP_BIND_RE = re.compile(r'\b(?:m\.def|TORCH_LIBRARY_IMPL|TORCH_LIBRARY)\s*\(\s*"?([A-Za-z_][A-Za-z0-9_]*)"?')
_NATIVE_FN_TO_OP_RE = re.compile(
    r'\bm\.(?:def|impl)\s*\(\s*"([A-Za-z_][A-Za-z0-9_]*)"\s*,\s*(?:TORCH_FN\s*\(\s*)?&?(?:[A-Za-z_][A-Za-z0-9_]*::)*([A-Za-z_][A-Za-z0-9_]*)'
)
_PY_TORCH_OPS_RE = re.compile(r"\b(?:torch\.ops\.[A-Za-z_][A-Za-z0-9_]*|_C)\.([A-Za-z_][A-Za-z0-9_]*)\b")


def scan_hybrid_native_hotspots(original_root: Path, candidate_root: Path, plan: dict | None) -> list[dict]:
    """Scan companion C++/CUDA/Triton sources in a Python repository and map hotspots to Python modules."""
    from . import differential_adapters

    orig_root, cand_root = Path(original_root), Path(candidate_root)
    plan_dict = plan if isinstance(plan, dict) else {}
    native_exts = {".cu", ".cuh", ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp"}
    walk_skip = differential_adapters._CPP_SKIP_LIB_DIRS | differential_adapters._COMMON_WALK_SKIP_DIRS
    f2cap = differential_adapters._file_to_capability(plan_dict)
    default_cap = differential_adapters._default_capability(plan_dict)
    removed_files = differential_adapters._plan_removed_files(plan_dict)
    kept_py_files = {f for f in differential_adapters._plan_kept_files(plan_dict) if f.endswith(".py")}

    orig_py_rels = [
        rel
        for rel in differential_adapters._walk_repo_files(orig_root, walk_skip, exts=(".py",))
        if rel not in removed_files
        and (not kept_py_files or rel in kept_py_files)
        and not any(part.lower() in ("test", "tests") for part in PurePosixPath(rel).parts)
    ]
    orig_native_rels = [
        rel
        for rel in differential_adapters._walk_repo_files(orig_root, walk_skip, exts=native_exts)
        if rel not in removed_files
    ]
    hotspots: list[dict] = []
    # 1. Scan @triton.jit functions in retained Python files for kernel body drifts
    for rel in orig_py_rels:
        py_p = orig_root / rel
        try:
            osrc = py_p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "triton.jit" not in osrc:
            continue
        cp = cand_root / rel
        csrc = cp.read_text(encoding="utf-8", errors="replace") if cp.is_file() else ""
        if osrc != csrc:
            hotspots.append({
                "kind": "triton_kernel_drift",
                "capability": f2cap.get(rel, default_cap),
                "native_relpath": rel,
                "python_module": _relpath_to_module(rel),
                "symbol": _relpath_to_module(rel),
            })

    if not orig_native_rels:
        return hotspots

    cpp_diff = differential_adapters.CppDifferentialAdapter().scan_surface_diff(orig_root, cand_root, plan_dict)
    # Map native op names (`torch.ops.<ns>.<op>` / `_C.<op>`) and non-init Python stems to kept Python wrapper modules
    op_to_py_mod: dict[str, tuple[str, str]] = {}
    stem_to_py_mod: dict[str, tuple[str, str]] = {}
    for rel in orig_py_rels:
        py_mod = _relpath_to_module(rel)
        if not py_mod:
            continue
        cap_for_py = f2cap.get(rel, default_cap)
        p_obj = PurePosixPath(rel)
        if p_obj.name != "__init__.py":
            stem_to_py_mod.setdefault(p_obj.stem, (py_mod, cap_for_py))
        try:
            ptxt = (orig_root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for op_name in _PY_TORCH_OPS_RE.findall(ptxt):
            op_to_py_mod.setdefault(op_name, (py_mod, cap_for_py))

    # Map C++/CUDA kernel/function symbol -> registered Python op name across retained native binding files
    cpp_fn_to_op: dict[str, str] = {}
    for nat_rel in orig_native_rels:
        try:
            ntxt = (orig_root / nat_rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for py_op, cpp_fn in _NATIVE_FN_TO_OP_RE.findall(ntxt):
            cpp_fn_to_op.setdefault(cpp_fn, py_op)

    for bucket in ("branch_reductions", "semantic_drifts", "suspected_hardcoding", "missing_public_symbols"):
        for item in (cpp_diff.get(bucket) or ()):
            if not isinstance(item, dict):
                continue
            nrel = str(item.get("relpath") or item.get("module") or "")
            if nrel in removed_files:
                continue
            raw_sym = str(item.get("symbol") or "").rsplit("::", 1)[-1]
            cap_id = str(item.get("capability") or default_cap)
            py_mod = ""
            if raw_sym in op_to_py_mod:
                py_mod, cap_id = op_to_py_mod[raw_sym]
            elif raw_sym in cpp_fn_to_op and cpp_fn_to_op[raw_sym] in op_to_py_mod:
                py_mod, cap_id = op_to_py_mod[cpp_fn_to_op[raw_sym]]
            elif nrel:
                np = orig_root / nrel
                if np.is_file():
                    try:
                        ntxt = np.read_text(encoding="utf-8", errors="replace")
                        for bname in _NATIVE_OP_BIND_RE.findall(ntxt):
                            if bname in op_to_py_mod:
                                py_mod, cap_id = op_to_py_mod[bname]
                                break
                        if not py_mod:
                            for csym in differential_adapters._extract_cpp_callables(ntxt):
                                short_fn = csym.rsplit("::", 1)[-1]
                                if short_fn in op_to_py_mod:
                                    py_mod, cap_id = op_to_py_mod[short_fn]
                                    break
                                if short_fn in cpp_fn_to_op and cpp_fn_to_op[short_fn] in op_to_py_mod:
                                    py_mod, cap_id = op_to_py_mod[cpp_fn_to_op[short_fn]]
                                    break
                    except OSError:
                        pass
                if not py_mod:
                    nstem = PurePosixPath(nrel).stem
                    if nstem in stem_to_py_mod:
                        py_mod, cap_id = stem_to_py_mod[nstem]
                if not py_mod:
                    cur = PurePosixPath(nrel).parent
                    while str(cur) not in ("", "."):
                        init_rel = f"{cur}/__init__.py"
                        if (orig_root / init_rel).is_file() and init_rel not in removed_files and (not kept_py_files or init_rel in kept_py_files):
                            py_mod = _relpath_to_module(init_rel)
                            cap_id = f2cap.get(init_rel, cap_id)
                            break
                        cur = cur.parent
            if kept_py_files and not py_mod and nrel not in f2cap:
                continue
            hotspots.append({
                "kind": f"native_{bucket}",
                "capability": cap_id,
                "native_relpath": nrel,
                "python_module": py_mod,
                "symbol": str(item.get("qualified") or item.get("symbol") or nrel),
                "is_cuda": nrel.lower().endswith((".cu", ".cuh")),
            })
    return hotspots


_EXECUTED_OR_PARTIAL_TOOL_STATUSES = ("executed", "truncated")


def _default_tool_statuses(cfg: dict, *, unrun_status: str = "not_run") -> dict[str, str]:
    active = bool(cfg.get("enabled") and cfg.get("dynamic_tests", True))
    return {"whitebox_audit": unrun_status if active else "disabled"}


def _compute_tool_completeness(cfg: dict, tool_statuses: dict[str, str] | None, disc_rounds: int) -> str:
    if not (cfg.get("enabled") and cfg.get("dynamic_tests", True)):
        return "not_run"
    st = (tool_statuses or {}).get("whitebox_audit")
    if st not in _EXECUTED_OR_PARTIAL_TOOL_STATUSES:
        return "not_run"
    if disc_rounds > 0 and st == "executed":
        return "complete"
    return "partial"


def _summarize_shard_evidence(
    shards: list[dict],
    shard_states: dict[int, dict],
    *,
    verifier_clean_by_shard: dict[int, set[str]],
    reported_clean_by_shard: dict[int, set[str]],
    guarded_counts_by_shard: dict[int, int],
) -> dict[str, Any]:
    """Aggregate per-shard evidence provenance once so single/multi-shard completeness never drifts."""
    per_shard: dict[int, dict[str, Any]] = {}
    any_evidence = False
    any_healthy_empty = False
    for s_rec in shards:
        sid = int(s_rec["shard_id"])
        st = shard_states.get(sid) or {}
        has_err = bool(st.get("error"))
        acc = int(st.get("accepted", 0) or 0)
        c_ver = len(verifier_clean_by_shard.get(sid) or ())
        c_rep = len(reported_clean_by_shard.get(sid) or ())
        g_cnt = int(guarded_counts_by_shard.get(sid, 0) or 0)
        has_ev = (acc > 0) or (c_ver > 0) or (c_rep > 0) or (g_cnt > 0)
        per_shard[sid] = {
            "has_error": has_err,
            "accepted": acc,
            "clean_verified": c_ver,
            "clean_reported": c_rep,
            "guards": g_cnt,
            "has_evidence": has_ev,
        }
        if has_ev:
            any_evidence = True
        elif not has_err:
            any_healthy_empty = True
    return {
        "by_shard": per_shard,
        "any_shard_has_evidence": any_evidence,
        "any_healthy_shard_lacks_evidence": any_healthy_empty,
    }


def run_differential_round(
    job_dir: Path,
    original_root: Path,
    candidate_root: Path,
    *,
    plan: dict,
    policy: dict,
    candidate_id: str | None = None,
    prepared=None,
    dependency_dirs=None,
    challenger_fn=None,
    runner_fn=None,
    deadline: float | None = None,
    adapter=None,
    allow_discovery: bool = True,
    hotspot_coverage: dict | None = None,
    extra_checks: list[dict] | None = None,
) -> dict:
    """Execute one unified Whitebox Differential Testing pass (discovery and/or mandatory ratchet replay)."""
    from . import differential_adapters

    cfg = diff_test_config(policy)
    if not cfg["enabled"]:
        return {
            "outcome": "disabled",
            "completeness": "not_run",
            "tool_statuses": {"whitebox_audit": "disabled"},
            "discovery_rounds_run": 0,
            "ratchet_replays_run": 0,
            "ratchet_total": 0,
            "ratchet_passed": 0,
            "new_counterexamples": 0,
            "tests_total": 0,
            "tests_passed": 0,
            "new_tests": 0,
            "open_counterexamples": [],
        }

    if adapter is None:
        supported_lang = differential_adapters.detect_supported_differential_language(
            plan, original_root, cfg.get("language", "auto")
        )
        if supported_lang is None:
            job_dir = Path(job_dir)
            ledger = load_ledger(job_dir)
            ledger["language"] = "unsupported"
            ledger["completeness"] = "not_run"
            unrun_tools = _default_tool_statuses(cfg, unrun_status="unsupported_language")
            ledger["tool_statuses"] = dict(unrun_tools)
            save_ledger(job_dir, ledger)
            return {
                "outcome": "unsupported_language",
                "reason": "no_differential_adapter_for_repository_language",
                "round": 0,
                "discovery_rounds_run": int(ledger.get("discovery_rounds_run", ledger.get("rounds_run", 0)) or 0),
                "ratchet_replays_run": int(ledger.get("ratchet_replays_run", 0) or 0),
                "completeness": "not_run",
                "tool_statuses": unrun_tools,
                "discovery_locked": bool(ledger.get("discovery_sealed", False)),
                "language": "unsupported",
                "candidate": candidate_id,
                "ratchet_total": len(ledger.get("ratchet") or []),
                "ratchet_passed": 0,
                "ranking_ratchet_passed": 0,
                "ordinary_ratchet_regressed": False,
                "preserved_fix_regressed": False,
                "ranking_ratchet_score": 0,
                "new_counterexamples": 0,
                "tests_total": len(ledger.get("ratchet") or []),
                "tests_passed": 0,
                "new_tests": 0,
                "open_counterexamples": [],
            }
        lang = supported_lang
        adapter = differential_adapters.get_adapter(lang)
    else:
        lang = getattr(adapter, "language", "python")

    if lang == "terraform" and original_root is not None:
        dependency_dirs = _with_trusted_terraform_provider_deps("terraform", original_root, dependency_dirs)

    def _round_result(
        outcome: str,
        reason: str | None,
        *,
        rnd: int,
        r_total: int,
        r_passed: int,
        ranking_r_passed: int | None = None,
        ordinary_r_regressed: bool = False,
        preserved_r_regressed: bool = False,
        new_cnt: int = 0,
        open_items: list[dict] | None = None,
        hc_alerts: list[dict] | None = None,
        vetoed_cnt: int = 0,
        veto_map: dict | None = None,
        seal: dict | None = None,
        **extra,
    ) -> dict:
        eff_rank_passed = r_passed if ranking_r_passed is None else int(ranking_r_passed)
        eff_ord_reg = bool(ordinary_r_regressed)
        eff_rank_score = 0 if eff_ord_reg else eff_rank_passed
        disc_cnt = int(ledger.get("discovery_rounds_run", ledger.get("rounds_run", 0)) or 0)
        rep_cnt = int(ledger.get("ratchet_replays_run", 0) or 0)
        t_stats = extra.pop("tool_statuses", None)
        if not isinstance(t_stats, dict):
            t_stats = dict(ledger.get("tool_statuses") or _default_tool_statuses(cfg))
        comp_val = extra.pop("completeness", None)
        if not isinstance(comp_val, str):
            comp_val = _compute_tool_completeness(cfg, t_stats, disc_cnt)
        disc_locked_val = bool(extra.pop("discovery_locked", bool(ledger.get("discovery_sealed", False))))
        return {
            "outcome": outcome,
            "reason": reason,
            "round": rnd,
            "discovery_rounds_run": disc_cnt,
            "ratchet_replays_run": rep_cnt,
            "completeness": comp_val,
            "tool_statuses": t_stats,
            "discovery_locked": disc_locked_val,
            "language": lang,
            "candidate": candidate_id,
            "ratchet_total": r_total,
            "ratchet_passed": r_passed,
            "ranking_ratchet_passed": eff_rank_passed,
            "ordinary_ratchet_regressed": eff_ord_reg,
            "preserved_fix_regressed": bool(preserved_r_regressed),
            "ranking_ratchet_score": eff_rank_score,
            "new_counterexamples": new_cnt,
            "tests_total": r_total,
            "tests_passed": r_passed,
            "new_tests": new_cnt,
            "open_counterexamples": list(open_items or []),
            "hardcoding_alerts": list(hc_alerts or []),
            "vetoed_in_round": vetoed_cnt,
            "veto_reasons": dict(veto_map or {}),
            **(
                {
                    "fuzzing_auto_disabled": True,
                    "fuzzing_auto_disabled_reason": str(ledger.get("fuzzing_auto_disabled_reason") or "provider_cybersecurity_policy"),
                    "fuzzing_auto_disabled_notice": str(ledger.get("fuzzing_auto_disabled_notice") or ""),
                }
                if ledger.get("fuzzing_auto_disabled")
                else {}
            ),
            **extra,
            **(seal or {}),
        }

    job_dir = Path(job_dir)
    ledger = load_ledger(job_dir)
    ledger["language"] = lang
    ledger.setdefault("discovery_rounds_run", int(ledger.get("rounds_run", 0) or 0))
    ledger.setdefault("ratchet_replays_run", 0)
    ledger.pop("active_discovery", None)
    def _scan_filtered_surface_diff() -> tuple[set[str], dict, dict]:
        ro_files = _verifier_readonly_files(plan, job_dir=job_dir)
        e_plan = (
            {**plan, "_verifier_readonly_files": sorted(ro_files)}
            if isinstance(plan, dict) and ro_files
            else plan
        )
        s_diff = adapter.scan_surface_diff(original_root, candidate_root, plan)
        if ro_files:
            ro_caps = _verifier_readonly_capabilities(e_plan, ro_files)
            for b_key in ("branch_reductions", "semantic_drifts", "suspected_hardcoding"):
                raw_b = s_diff.get(b_key)
                if isinstance(raw_b, list):
                    filtered_b = [
                        it
                        for it in raw_b
                        if not (
                            isinstance(it, dict)
                            and (
                                _is_surface_item_readonly(it, ro_files, language=lang)
                                or (str(it.get("capability") or "") in ro_caps)
                            )
                        )
                    ]
                    s_diff[b_key] = filtered_b
                    if isinstance(s_diff.get("counts"), dict):
                        s_diff["counts"][b_key] = len(filtered_b)
        return ro_files, e_plan, s_diff

    trusted_cand_sources = build_trusted_candidate_source_index(candidate_root, plan=plan, language=lang)

    scratch_base = Path(tempfile.mkdtemp(prefix="nanolize-diff-"))
    try:
        # Step 1: Monotonic Ratchet check against all previously accepted counterexamples and improvement guards.
        ratchet_check = verify_ratchet(
            job_dir,
            candidate_root,
            ledger,
            plan=plan,
            policy=policy,
            scratch_dir=scratch_base,
            original_root=original_root,
            prepared=prepared,
            dependency_dirs=dependency_dirs,
            deadline=deadline,
            runner_fn=runner_fn,
            batch_ratchet=bool(cfg.get("batch_execution", True)),
            adapter=adapter,
        )
        passed_set = set(ratchet_check["passed_ids"])
        for item in ledger["ratchet"]:
            if item["id"] in passed_set and item.get("repaired_in_round") is None:
                item["repaired_in_round"] = ledger["rounds_run"]

        if ratchet_check["regressed"]:
            ledger["ratchet_replays_run"] = int(ledger.get("ratchet_replays_run", 0) or 0) + 1
            if int(ledger.get("discovery_rounds_run", ledger.get("rounds_run", 0)) or 0) >= resolve_effective_max_rounds(cfg, plan, ledger):
                ledger["discovery_sealed"] = True
            has_true_regression = any(item.get("previously_repaired") for item in ratchet_check["regressed"])
            seal_info = _commit_ratchet_and_ledger(job_dir, ledger, [])
            prior_improvement_signals = [
                sig
                for rnd_ent in (ledger.get("rounds") or ())
                if isinstance(rnd_ent, dict)
                for sig in (rnd_ent.get("unverified_review_signals") or ())
                if isinstance(sig, dict) and sig.get("kind") == "possible_improvement"
            ]
            return _round_result(
                "counterexamples_found",
                "ratchet_regression" if has_true_regression else "unresolved_counterexamples",
                rnd=ledger["rounds_run"],
                r_total=ratchet_check["total"],
                r_passed=ratchet_check["passed"],
                ranking_r_passed=ratchet_check["ordinary_passed"],
                ordinary_r_regressed=ratchet_check["ordinary_regressed"],
                preserved_r_regressed=ratchet_check["preserved_fix_regressed"],
                open_items=ratchet_check["regressed"],
                seal=seal_info,
                ratchet_batch_used=ratchet_check.get("batch_used", False),
                ratchet_isolated_rechecks=ratchet_check.get("isolated_rechecks", 0),
                trusted_candidate_sources=trusted_cand_sources,
                mode="ratchet_replay",
                **({"unverified_review_signals": prior_improvement_signals} if prior_improvement_signals else {}),
            )

        if ratchet_check.get("status") == "not_run":
            seal_info = _commit_ratchet_and_ledger(job_dir, ledger, [])
            return _round_result(
                "unavailable",
                "toolchain_unavailable",
                rnd=ledger["rounds_run"],
                r_total=ratchet_check["total"],
                r_passed=ratchet_check["passed"],
                ranking_r_passed=ratchet_check["ordinary_passed"],
                seal=seal_info,
                completeness="partial",
                oracle_unavailable=True,
                ratchet_status="not_run",
                ratchet_batch_used=ratchet_check.get("batch_used", False),
                ratchet_isolated_rechecks=ratchet_check.get("isolated_rechecks", 0),
                mode="not_run",
            )

        # Step 2: Check round budget and remaining repair budget before launching a new discovery round.
        eff_max_rounds = resolve_effective_max_rounds(cfg, plan, ledger)
        disc_rounds_so_far = int(ledger.get("discovery_rounds_run", ledger.get("rounds_run", 0)) or 0)
        discovery_locked = bool(ledger.get("discovery_sealed")) or disc_rounds_so_far >= eff_max_rounds
        budget_stopping = not allow_discovery or discovery_locked
        if not budget_stopping:
            readonly_files, eff_plan, surface_diff = _scan_filtered_surface_diff()
        else:
            readonly_files, eff_plan, surface_diff = set(), plan, {}

        if budget_stopping:
            if discovery_locked:
                ledger["discovery_sealed"] = True
            if ledger["ratchet"] or disc_rounds_so_far > 0:
                ledger["ratchet_replays_run"] = int(ledger.get("ratchet_replays_run", 0) or 0) + 1
            if disc_rounds_so_far == 0 and not ledger.get("tool_statuses"):
                ledger["tool_statuses"] = _default_tool_statuses(cfg, unrun_status="not_run")
            early_stopped = bool(allow_discovery and not ledger.get("discovery_sealed_single") and is_early_stop_triggered(cfg, plan, ledger))
            stop_reason = (
                "repair_budget_exhausted"
                if not allow_discovery
                else ("early_stop_reached" if early_stopped else "max_rounds_reached")
            )
            seal_info = _commit_ratchet_and_ledger(job_dir, ledger, [])
            return _round_result(
                "budget_exhausted",
                stop_reason,
                rnd=ledger["rounds_run"],
                r_total=ratchet_check["total"],
                r_passed=ratchet_check["passed"],
                ranking_r_passed=ratchet_check["ordinary_passed"],
                seal=seal_info,
                ratchet_batch_used=ratchet_check.get("batch_used", False),
                ratchet_isolated_rechecks=ratchet_check.get("isolated_rechecks", 0),
                effective_max_rounds=eff_max_rounds,
                mode=("not_run" if disc_rounds_so_far == 0 else "ratchet_replay"),
                discovery_locked=bool(discovery_locked),
                **({"early_stopped": True} if early_stopped else {}),
            )

        round_no = ledger["rounds_run"] + 1
        cg_cfg = dict(cfg.get("codegraph_alignment") or DEFAULT_CODEGRAPH_ALIGNMENT)
        cg_telemetry: dict | None = None
        aligned_cones: list = []
        if cg_cfg.get("enabled"):
            from . import differential_codegraph

            cg_res = differential_codegraph.align_dual_repo_call_cones(
                original_root,
                candidate_root,
                eff_plan,
                job_dir / "differential" / "codegraph_cache",
                max_hops=int(cg_cfg.get("max_hops", DEFAULT_CODEGRAPH_MAX_HOPS)),
                timeout_seconds=cg_cfg.get("timeout_seconds", DEFAULT_CODEGRAPH_TIMEOUT_SECONDS),
            )
            aligned_cones = list(cg_res.get("aligned_cones") or ())
            cg_telemetry = {
                "status": str(cg_res.get("status") or "unavailable"),
                "aligned_cones": len(aligned_cones),
                "hotspot_drifts": len(cg_res.get("hotspot_drifts") or ()),
                **({"reason": str(cg_res["reason"])} if cg_res.get("reason") else {}),
                **(
                    {"skipped_large_files": list(cg_res["skipped_large_files"])}
                    if cg_res.get("skipped_large_files")
                    else {}
                ),
            }
            if cg_res.get("hotspot_drifts"):
                existing_brs = [b for b in (surface_diff.get("branch_reductions") or ()) if isinstance(b, dict)]
                existing_drifts = surface_diff.setdefault("semantic_drifts", [])
                seen_drift_keys = {
                    (str(d.get("module") or ""), str(d.get("symbol") or ""))
                    for d in existing_drifts
                    if isinstance(d, dict)
                }
                for hd in cg_res["hotspot_drifts"]:
                    dkey = (str(hd.get("module") or ""), str(hd.get("symbol") or ""))
                    hd_qual = str(hd.get("qualified") or "")
                    hd_def_id = _hotspot_candidate_def_id(hd)
                    matched_br: dict | None = None
                    for br in existing_brs:
                        br_key = (str(br.get("module") or ""), str(br.get("symbol") or ""))
                        br_qual = str(br.get("qualified") or "")
                        br_def_id = _hotspot_candidate_def_id(br)
                        if (
                            br_key == dkey
                            or (hd_qual and br_qual == hd_qual)
                            or (hd_def_id and br_def_id == hd_def_id)
                            or (
                                br.get("granularity") == "class"
                                and br_key[0] == dkey[0]
                                and br_key[1]
                                and dkey[1].startswith(br_key[1] + ".")
                            )
                        ):
                            matched_br = br
                            break
                    if matched_br is not None:
                        merged_br_sigs = list(dict.fromkeys([*(matched_br.get("signals") or ()), *(hd.get("signals") or ())]))
                        matched_br["signals"] = merged_br_sigs
                        matched_br["drift_score"] = max(int(matched_br.get("drift_score") or 0), int(hd.get("drift_score") or 1))
                        continue
                    if dkey not in seen_drift_keys:
                        existing_drifts.append(hd)
                        seen_drift_keys.add(dkey)
                        surface_diff["counts"]["semantic_drifts"] = len(existing_drifts)
                    else:
                        for ed in existing_drifts:
                            if (str(ed.get("module") or ""), str(ed.get("symbol") or "")) == dkey:
                                merged_sigs = list(dict.fromkeys([*(ed.get("signals") or ()), *(hd.get("signals") or ())]))
                                ed["signals"] = merged_sigs
                                ed["drift_score"] = max(int(ed.get("drift_score") or 1), int(hd.get("drift_score") or 1))
                                break
        if lang == "python":
            hybrid_hotspots = scan_hybrid_native_hotspots(original_root, candidate_root, plan)
            if hybrid_hotspots:
                surface_diff["native_cuda_hotspots"] = hybrid_hotspots
                for hh in hybrid_hotspots:
                    if hh.get("python_module"):
                        surface_diff.setdefault("semantic_drifts", []).append({
                            "capability": hh.get("capability") or "core",
                            "module": hh["python_module"],
                            "qualified": hh["python_module"],
                            "symbol": hh["symbol"],
                            "signals": ["native_cuda_extension_drift" if hh.get("is_cuda") else "native_cpp_extension_drift"],
                            "drift_score": 4 if hh.get("is_cuda") else 3,
                        })
        hardcoding_alerts = (
            list(surface_diff.get("suspected_hardcoding") or [])
            if cfg["hardcoding_check"]
            else []
        )
        ledger["hardcoding_alerts_total"] = ledger.get("hardcoding_alerts_total", 0) + len(hardcoding_alerts)

        # Step 3: Unified Static Surface Radar -> Sharded Whitebox Challenger + Positive Improvement Guards.
        explicit_quotas = _explicit_user_quota_flags(policy)
        budget = resolve_effective_test_budget(cfg, eff_plan)
        eff_max_per_module = int(cfg.get("max_tests_per_module", DEFAULT_MAX_PER_MODULE_PER_ROUND))
        llm_enabled = bool(cfg["dynamic_tests"])
        run_fuzz = bool((cfg.get("differential_fuzzing") or {}).get("enabled"))
        review_signals, flagged, withdrawn = [], set(), set()
        dropped_review_signal_reasons: dict[str, int] = {}
        excluded_symbols = adapter.excluded_reexported_symbols(original_root, plan)
        orig_class_methods = _orig_public_class_methods(original_root, plan) if lang == "python" else {}
        surface_path_map_for_locs = _build_surface_symbol_path_map(surface_diff, lang)
        def_id_by_alias = _build_symbol_candidate_def_map(
            surface_diff,
            aligned_cones,
            lang,
            candidate_root=candidate_root,
            plan=eff_plan,
        )
        cur_cone_hash_map = _build_symbol_cone_hash_map(aligned_cones, lang)
        cur_pkg_coupling_hashes = None
        for a_cone in aligned_cones:
            c_ent = getattr(a_cone, "cand_entry", None)
            if c_ent is not None and getattr(c_ent, "file_path", "") and getattr(c_ent, "name", ""):
                for alias in _canonical_symbol_aliases(c_ent.qualified_name or c_ent.name, lang):
                    surface_path_map_for_locs.setdefault(alias, c_ent.file_path)
        eff_workers = 1 if runner_fn is not None else int(cfg.get("verifier_workers", DEFAULT_VERIFIER_WORKERS))
        new_entries: list[dict] = []
        staged_files: list[tuple[str, str]] = []
        vetoed_in_round = 0
        round_veto_reasons: dict[str, int] = {}
        rejected_statuses: dict[str, int] = {}
        original_error_types: set[str] = set()
        accepted_static_missing: set[str] = set()
        accepted_static_sig: set[str] = set()
        stage_a_orig_rejected: set[str] = set()
        total_proposals = 0
        deduped_llm_proposals = 0
        approved_preserved_in_round = 0
        guarded_counts_by_shard: dict[int, int] = {}
        fuzz_truncated_any = False

        def _adjudicate_one(prop: dict, *, allow_fuzz_override: bool | None = None) -> dict:
            nonlocal fuzz_truncated_any
            eff_af = run_fuzz if allow_fuzz_override is None else bool(allow_fuzz_override)
            verd = adjudicate_counterexample(
                original_root,
                candidate_root,
                prop,
                plan=plan,
                policy=policy,
                scratch_dir=scratch_base,
                prepared=prepared,
                dependency_dirs=dependency_dirs,
                repeats=cfg["reference_repeats"],
                deadline=deadline,
                runner_fn=runner_fn,
                excluded_symbols=excluded_symbols,
                adapter=adapter,
                allow_fuzz=eff_af,
            )
            if verd.get("fuzz_truncated"):
                fuzz_truncated_any = True
            return verd

        def _record_verdict(prop: dict, verdict: dict) -> bool:
            nonlocal vetoed_in_round
            if verdict["accepted"]:
                staged = _stage_ratchet_entry(
                    ledger,
                    round_no,
                    prop,
                    verdict,
                    file_suffix=adapter.test_file_suffix,
                    language=lang,
                    orig_class_methods=orig_class_methods,
                    candidate_root=candidate_root,
                    surface_path_map=surface_path_map_for_locs,
                    plan=plan,
                    source_index=trusted_cand_sources,
                )
                if staged is not None:
                    entry, clean_code = staged
                    new_entries.append(entry)
                    staged_files.append((entry["file"], clean_code))
                    return True
                return False
            st = verdict["status"]
            rejected_statuses[st] = rejected_statuses.get(st, 0) + 1
            if st in ("original_failed", "provider_init_failed"):
                orig_r = verdict.get("original_result") or {}
                for et in orig_r.get("error_types") or []:
                    if isinstance(et, str):
                        original_error_types.add(et)
            if st == "ast_vetoed":
                vetoed_in_round += 1
                ledger["vetoed_total"] = ledger.get("vetoed_total", 0) + 1
                for r in verdict.get("veto_reasons") or []:
                    round_veto_reasons[r] = round_veto_reasons.get(r, 0) + 1
                    ledger.setdefault("veto_reasons", {})[r] = ledger["veto_reasons"].get(r, 0) + 1
            return False

        remaining_slots = budget
        challenger_error: str | None = None
        stage_b_attempts = 0
        stage_b_retried = False
        stage_b_cmd_counts: list[int] = []
        stage_b_first_rejected: dict[str, int] = {}
        stage_b_shards_count = 0
        stage_b_shard_summaries: list[dict] = []
        deferred_caps_in_round: list[str] = []
        rate_limit_backoffs = 0
        cap_fingerprints_now: dict[str, str] = {}
        cap_required_cones_now: dict[str, list[tuple[str, set[str]]]] = {}
        verifier_clean_syms_by_shard: dict[int, set[str]] = {}
        self_reported_clean_syms_by_shard: dict[int, set[str]] = {}
        shards: list[dict] = []
        shard_states: dict[int, dict] = {}
        stage_b_proven_bug_aliases: set[str] = set()
        suspected_preservation_aliases: set[str] = set()
        impaired_only_aliases: set[str] = set()
        round_probed_targets: set[str] = set()
        round_probed_file_hashes: dict[str, str | None] = {}
        round_probed_file_paths: dict[str, str] = {}
        prior_probed_syms: list[str] = []
        hotspot_cov_telemetry: dict | None = (
            {
                "total_checks": int(hotspot_coverage.get("total_checks", 0)),
                "attempted_checks": int(hotspot_coverage.get("attempted_checks", 0)),
                "armed_checks": int(hotspot_coverage.get("armed_checks", 0)),
                "bailed_checks": int(hotspot_coverage.get("bailed_checks", 0)),
                "any_timed_out": bool(hotspot_coverage.get("any_timed_out", False)),
                "complete": bool(hotspot_coverage.get("complete", False)),
            }
            if isinstance(hotspot_coverage, dict)
            else None
        )
        stage_b_submitted_total = 0
        stage_b_valid_clean_count = 0
        stage_b_accepted_pool_count = 0
        stage_b_no_template_count = 0
        stage_b_fuzz_submitted = 0
        stage_b_fuzz_valid_checks = 0
        if llm_enabled and remaining_slots > 0:
            if challenger_fn is None:
                challenger_error = "challenger_runner_missing"
            else:
                covered_static = sorted(accepted_static_missing | accepted_static_sig)
                from . import public_entrypoints
                ep_info_round = public_entrypoints.resolve_public_entrypoints(original_root, plan, lang)
                gc_strict, contract_symbols, contract_modules, project_roots = _graph_contract_scope(
                    plan, lang, original_root=original_root
                )
                cand_existing_targets = (
                    _candidate_existing_public_targets(candidate_root, plan, lang)
                    if gc_strict
                    else set()
                )
                surface_path_map = _build_surface_symbol_path_map(surface_diff, lang)
                prior_round_entries = [
                    e for e in (ledger.get("ratchet") or [])
                    if isinstance(e, dict)
                    and e.get("round", 0) < round_no
                    and e.get("target_symbol")
                    and not e.get("preserved_candidate_fix")
                ]
                prior_ratchet_syms = [str(e["target_symbol"]) for e in prior_round_entries]
                # Unblocked static-only repairs (`missing_public_module`, `missing_public_symbol`, `signature_narrowed`)
                # have never had their deep runtime behavior tested yet; keep them fresh (un-demoted) in Round 2+!
                prior_behavioral_ratchet_syms = [
                    str(e["target_symbol"])
                    for e in prior_round_entries
                    if str(e.get("category") or "") not in ("missing_public_module", "missing_public_symbol", "signature_narrowed")
                ]
                demoted_prior_ratchets = prior_behavioral_ratchet_syms
                current_round_locked_syms: list[str] = []
                prior_probed_syms = _valid_prior_probed_clean_symbols(
                    ledger,
                    candidate_root,
                    current_round=round_no,
                    language=lang,
                    surface_path_map=surface_path_map,
                    current_cone_hashes=cur_cone_hash_map,
                    current_pkg_coupling_hashes=cur_pkg_coupling_hashes,
                )
                eff_hotspot_cov = hotspot_coverage
                if (
                    eff_hotspot_cov is None
                    and lang == "python"
                    and runner_fn is None
                    and cfg.get("coverage_guided", True)
                ):
                    hfiles = sorted({
                        str(item.get("_cand_path") or item.get("path") or "")
                        for bucket_name in ("branch_reductions", "semantic_drifts", "suspected_hardcoding")
                        for item in (surface_diff.get(bucket_name) or ())
                        if isinstance(item, dict) and (item.get("_cand_path") or item.get("path"))
                    })
                    if hfiles:
                        eff_hotspot_cov = _collect_python_hotspot_coverage(
                            candidate_root,
                            plan,
                            policy,
                            hfiles,
                            scratch_dir=scratch_base,
                            prepared=prepared,
                            dependency_dirs=dependency_dirs,
                            deadline=deadline,
                            budget_seconds=float(cfg.get("coverage_timeout", DEFAULT_COVERAGE_BUDGET_SECONDS)),
                            extra_checks=extra_checks,
                            cache_path=Path(job_dir) / DIFF_TESTING_DIR / "hotspot_coverage_cache.json",
                        )
                if isinstance(eff_hotspot_cov, dict):
                    hotspot_cov_telemetry = {
                        "total_checks": int(eff_hotspot_cov.get("total_checks", 0)),
                        "attempted_checks": int(eff_hotspot_cov.get("attempted_checks", 0)),
                        "reused_cached_checks": int(eff_hotspot_cov.get("reused_cached_checks", 0)),
                        "armed_checks": int(eff_hotspot_cov.get("armed_checks", 0)),
                        "bailed_checks": int(eff_hotspot_cov.get("bailed_checks", 0)),
                        "any_timed_out": bool(eff_hotspot_cov.get("any_timed_out", False)),
                        "complete": bool(eff_hotspot_cov.get("complete", False)),
                    }

                cap_fingerprints_now, cap_required_cones_now = _compute_capability_audit_info(
                    candidate_root,
                    eff_plan,
                    aligned_cones,
                    language=lang,
                    pkg_coupling_hashes=cur_pkg_coupling_hashes,
                )
                cap_audit_ledger = ledger.get("capability_audit_state")
                cap_audit_map = cap_audit_ledger if isinstance(cap_audit_ledger, dict) else {}
                cg_complete_for_rotation = bool(
                    isinstance(cg_telemetry, dict)
                    and cg_telemetry.get("status") == "ready"
                    and not cg_telemetry.get("skipped_large_files")
                    and len(aligned_cones or ()) > 0
                )
                uncovered_static_caps: set[str] = set()
                skip_static_syms = set(covered_static) | set(stage_a_orig_rejected)
                for st_bucket, st_key in (
                    ("missing_public_modules", "module"),
                    ("missing_public_symbols", "qualified"),
                    ("narrowed_signatures", "qualified"),
                ):
                    if gc_strict and st_bucket != "narrowed_signatures":
                        continue
                    for st_item in (surface_diff.get(st_bucket) or ()):
                        if not isinstance(st_item, dict):
                            continue
                        st_ident = _sanitize_symbol(str(st_item.get(st_key) or ""), language=lang)
                        if st_ident and st_ident not in skip_static_syms:
                            uncovered_static_caps.add(str(st_item.get("capability") or "core"))

                already_verified_sym_aliases: set[str] = set()
                for pv_sym in (*prior_ratchet_syms, *prior_probed_syms, *current_round_locked_syms):
                    already_verified_sym_aliases.update(_canonical_symbol_aliases(pv_sym, lang))
                unprobed_high_risk_caps: set[str] = set()
                for hr_bucket in ("branch_reductions", "semantic_drifts", "suspected_hardcoding"):
                    for hr_item in (surface_diff.get(hr_bucket) or ()):
                        if not isinstance(hr_item, dict):
                            continue
                        is_high_risk_item = (
                            hr_bucket == "suspected_hardcoding"
                            or int(hr_item.get("drift_score") or 0) >= 3
                            or bool(_compatibility_probe_hint(hr_item))
                        )
                        if not is_high_risk_item:
                            continue
                        hr_sym = _sanitize_symbol(
                            str(hr_item.get("qualified") or hr_item.get("symbol") or ""),
                            language=lang,
                        )
                        if not hr_sym or not (_canonical_symbol_aliases(hr_sym, lang) & already_verified_sym_aliases):
                            unprobed_high_risk_caps.add(str(hr_item.get("capability") or "core"))

                unchanged_verified_caps: set[str] = set()
                last_audited_rounds: dict[str, int] = {}
                if round_no >= 2 and cg_complete_for_rotation and cfg.get("unchanged_shard_rotation", True):
                    for cid_k, fp_now in cap_fingerprints_now.items():
                        prev_a = cap_audit_map.get(cid_k)
                        if not isinstance(prev_a, dict):
                            continue
                        req_cones_k = cap_required_cones_now.get(cid_k) or []
                        if (
                            prev_a.get("verified_clean") is True
                            and prev_a.get("fingerprint") == fp_now
                            and bool(req_cones_k)
                            and cid_k not in uncovered_static_caps
                            and cid_k not in unprobed_high_risk_caps
                        ):
                            unchanged_verified_caps.add(cid_k)
                            last_audited_rounds[cid_k] = int(prev_a.get("last_audited_round", 0) or 0)

                shards = plan_stage_b_shards(
                    surface_diff,
                    eff_plan,
                    remaining_slots=remaining_slots,
                    max_shards=cfg.get("shards", "auto"),
                    language=lang,
                    demoted_targets=set(demoted_prior_ratchets) | set(current_round_locked_syms) | set(prior_probed_syms),
                    covered_static_targets=set(covered_static),
                    stage_a_rejected_on_original=stage_a_orig_rejected,
                    graph_contract_strict=gc_strict,
                    merge_light_shards=bool(cfg.get("merge_light_shards", True)),
                    round_no=round_no,
                    unchanged_verified_caps=unchanged_verified_caps,
                    last_audited_rounds=last_audited_rounds,
                    unchanged_shard_rotation=bool(cfg.get("unchanged_shard_rotation", True)),
                    candidate_files=sorted(trusted_cand_sources.keys()) if trusted_cand_sources else None,
                    candidate_source_lines=sum(trusted_cand_sources.values()) if trusted_cand_sources else None,
                    adaptive_size_coalesce=True,
                    calibrate_slots=not bool(explicit_quotas["max_tests_per_round"]),
                )
                deferred_caps_in_round: list[str] = sorted({
                    str(dc)
                    for s_it in shards
                    for dc in (s_it.get("deferred_capabilities") or ())
                    if isinstance(dc, str) and dc
                })
                stage_b_shards_count = len(shards)
                is_multi_shard = stage_b_shards_count > 1
                is_scoped_sharding = is_multi_shard or any(bool(s.get("assigned_capabilities")) for s in shards)
                target_runtime_hint = adapter.target_runtime_hint(plan, policy)
                fuzz_configured = bool(run_fuzz)
                fuzz_active = bool(fuzz_configured and not ledger.get("fuzzing_auto_disabled"))
                fuzz_downgraded_this_round = False
                cfg_no_fuzz = {
                    **cfg,
                    "differential_fuzzing": {
                        **(cfg.get("differential_fuzzing") or DEFAULT_DIFFERENTIAL_FUZZING),
                        "enabled": False,
                    },
                }
                prompt_fuzz_on = challenger_prompt(policy, fuzzing=True)
                prompt_fuzz_off = challenger_prompt(policy, fuzzing=False)
                proposal_schema = DIFF_CHALLENGER_SCHEMA
                if cfg.get("review_invariants"):
                    note = "\n\n" + prompts.text("test_challenger.invariant_review")
                    prompt_fuzz_on += note
                    prompt_fuzz_off += note
                    proposal_schema = _review_schema()
                import_extractor = getattr(adapter, "extract_imported_targets", None)

                shard_states: dict[int, dict] = {
                    int(s["shard_id"]): {
                        "shard": s,
                        "shard_id": int(s["shard_id"]),
                        "capabilities": list(s.get("assigned_capabilities") or []),
                        "slots": int(s["slots"]),
                        "attempts": 0,
                        "command_executions": [],
                        "runtime_command_executions": [],
                        "accepted": 0,
                        "retried": False,
                        "fuzzing_downgraded": False,
                        "is_low_risk_rotation_shard": bool(s.get("is_low_risk_rotation_shard")),
                        "had_negative_probe": False,
                        "salvaged_from_outbox": False,
                        "partial_due_to_timeout": False,
                        "error": None,
                    }
                    for s in shards
                }
                adjudicated_by_code_fp: dict[tuple[str, bool], dict] = {}
                claims_by_code_fp: dict[str, list[tuple[tuple[int, int, int], int, dict, dict]]] = {}
                shard_wave_responses: list[tuple[int, int, dict]] = []
                retried_first_rej_by_sid: dict[int, dict[str, int]] = {}
                stage_b_accepted_pool: list[tuple[int, dict, dict]] = []
                accepted_order_keys: dict[int, tuple[int, int, int]] = {}
                rate_limit_backoffs = 0
                prop_shard_map: dict[int, int] = {}
                shard_probed_counts: dict[int, int] = {}
                per_shard_clean_cap = (
                    max(8, MAX_PROBED_CLEAN_PER_ROUND // max(1, len(shards)))
                    if is_multi_shard
                    else MAX_PROBED_CLEAN_PER_ROUND
                )
                stage_a_and_a5_bug_aliases: set[str] = set()
                for entry in new_entries:
                    esym = entry.get("target_symbol")
                    if isinstance(esym, str) and esym:
                        stage_a_and_a5_bug_aliases.update(_canonical_symbol_aliases(esym, lang))
                stage_b_proven_bug_aliases.update(stage_a_and_a5_bug_aliases)

                def _remaining_deadline_seconds() -> float | None:
                    return None if deadline is None else (float(deadline) - time.time())

                def _deadline_expired() -> bool:
                    rem_s = _remaining_deadline_seconds()
                    return rem_s is not None and rem_s <= 0.0

                def _classify_preservable_verdict(prop_p: dict, _verdict_p: dict) -> tuple[str, bool]:
                    sym_p = _sanitize_symbol(prop_p.get("target_symbol", ""), language=lang)
                    refined_p = (
                        _refine_python_target_symbol(sym_p, prop_p.get("test_code") or "", orig_class_methods)
                        if lang == "python" and sym_p
                        else sym_p
                    )
                    return (refined_p or sym_p), False

                def _build_canonical_stage_b_pool() -> list[tuple[int, dict, dict]]:
                    items_with_order: list[tuple[tuple[int, int, int], int, dict, dict]] = []
                    for _fp, cl_list in claims_by_code_fp.items():
                        acc_claims = [c for c in cl_list if c[3].get("accepted")]
                        if acc_claims:
                            items_with_order.append(min(acc_claims, key=lambda c: c[0]))
                    items_with_order.sort(key=lambda c: c[0])
                    pool_out: list[tuple[int, dict, dict]] = []
                    for ord_k, w_sid, w_prop, w_verd in items_with_order:
                        accepted_order_keys[id(w_prop)] = ord_k
                        prop_shard_map[id(w_prop)] = w_sid
                        pool_out.append((w_sid, w_prop, w_verd))
                    return pool_out

                def _invoke_shard_attempt(
                    shard: dict,
                    previous_attempt: dict | None = None,
                    *,
                    force_fuzz_off: bool = False,
                ) -> dict:
                    if _deadline_expired():
                        return {
                            "shard": shard,
                            "payload": {},
                            "parsed_resp": None,
                            "error": "deadline_exhausted",
                            "provider_policy_blocked": False,
                            "rate_limited": False,
                            "cmd_count": None,
                            "rt_cmd_count": None,
                        }
                    use_fuzz_here = bool(fuzz_active and not force_fuzz_off)
                    eff_cfg_here = cfg if use_fuzz_here else cfg_no_fuzz
                    eff_prompt_here = prompt_fuzz_on if use_fuzz_here else prompt_fuzz_off
                    payload = build_challenger_payload(
                        surface_diff,
                        eff_plan,
                        eff_cfg_here,
                        round_no,
                        covered_static_targets=covered_static,
                        prior_ratchet_symbols=prior_ratchet_syms,
                        current_round_locked_symbols=current_round_locked_syms,
                        prior_probed_targets=prior_probed_syms,
                        demoted_ratchet_symbols=demoted_prior_ratchets,
                        stage_a_rejected_on_original=stage_a_orig_rejected,
                        hotspot_coverage=eff_hotspot_cov,
                        target_python=target_runtime_hint,
                        language=lang,
                        previous_attempt=previous_attempt,
                        shard=shard if is_scoped_sharding else None,
                        original_root=original_root,
                    )
                    payload["max_counterexamples"] = int(shard["slots"])
                    eff_schema_here = proposal_schema
                    if gc_strict and contract_symbols:
                        raw_allowed_syms = _build_shard_schema_target_enum(
                            eff_plan,
                            shard,
                            language=lang,
                            is_scoped_sharding=is_scoped_sharding,
                            original_root=original_root,
                        )
                        if raw_allowed_syms:
                            shard["allowed_target_symbols"] = raw_allowed_syms
                            payload["allowed_target_symbols"] = raw_allowed_syms
                            eff_schema_here = copy.deepcopy(proposal_schema)
                            ce_item_props = (
                                ((eff_schema_here.get("properties") or {}).get("counterexamples") or {})
                                .get("items", {})
                                .get("properties")
                            )
                            if isinstance(ce_item_props, dict) and "target_symbol" in ce_item_props:
                                ce_item_props["target_symbol"] = {"type": "string", "enum": list(raw_allowed_syms)}
                    if _deadline_expired():
                        return {
                            "shard": shard,
                            "payload": payload,
                            "parsed_resp": None,
                            "error": "deadline_exhausted",
                            "provider_policy_blocked": False,
                            "rate_limited": False,
                            "cmd_count": None,
                            "rt_cmd_count": None,
                        }
                    raw_resp = None
                    err_detail: str | None = None
                    try:
                        raw_resp = challenger_fn(eff_prompt_here, payload, eff_schema_here)
                        parsed_resp, err = _unwrap_challenger_response(raw_resp)
                        err_detail = err
                    except Exception as exc:
                        from .execution import WORKER_STOPS

                        if isinstance(exc, WORKER_STOPS):
                            raise
                        parsed_resp = None
                        err = f"challenger_exception:{type(exc).__name__}"
                        err_detail = f"{err}:{exc}"
                    policy_blocked = bool(err and _is_provider_policy_block(raw_resp))
                    rate_limited = bool(err and _is_rate_limit_or_overload_response(raw_resp, err_detail))
                    late_after_deadline = _deadline_expired()
                    if late_after_deadline and not err:
                        err = "deadline_exhausted"
                    salvaged_from_outbox = False
                    salvaged_orig_error: str | None = None
                    if (
                        parsed_resp is None
                        and not late_after_deadline
                        and isinstance(raw_resp, dict)
                        and isinstance(raw_resp.get("salvaged_counterexamples"), list)
                    ):
                        valid_salvaged = [
                            it
                            for it in raw_resp["salvaged_counterexamples"]
                            if isinstance(it, dict)
                            and isinstance(it.get("test_code"), str)
                            and it["test_code"].strip()
                        ]
                        if valid_salvaged:
                            parsed_resp = {
                                "counterexamples": valid_salvaged,
                                "probed_clean_symbols": [],
                                "summary": "salvaged_from_outbox",
                            }
                            salvaged_from_outbox = True
                            salvaged_orig_error = err
                    cmd_count = (
                        int(raw_resp["command_executions"])
                        if isinstance(raw_resp, dict)
                        and isinstance(raw_resp.get("command_executions"), int)
                        and not isinstance(raw_resp.get("command_executions"), bool)
                        else None
                    )
                    rt_cmd_count = (
                        int(raw_resp["runtime_command_executions"])
                        if isinstance(raw_resp, dict)
                        and isinstance(raw_resp.get("runtime_command_executions"), int)
                        and not isinstance(raw_resp.get("runtime_command_executions"), bool)
                        else cmd_count
                    )
                    return {
                        "shard": shard,
                        "payload": payload,
                        "parsed_resp": parsed_resp,
                        "error": err,
                        "salvaged_from_outbox": salvaged_from_outbox,
                        "salvaged_orig_error": salvaged_orig_error,
                        "late_after_deadline": late_after_deadline,
                        "provider_policy_blocked": policy_blocked,
                        "rate_limited": rate_limited,
                        "cmd_count": cmd_count,
                        "rt_cmd_count": rt_cmd_count,
                    }

                def _process_wave_results(results: list[dict], *, wave_no: int = 1) -> dict[int, dict]:
                    nonlocal total_proposals, deduped_llm_proposals, stage_b_attempts, stage_b_no_template_count, fuzz_truncated_any
                    per_shard_stats: dict[int, dict] = {}
                    pending_claims: list[tuple[int, tuple[int, int, int], str, tuple[str, bool], dict]] = []
                    to_adjudicate_by_fp: dict[tuple[str, bool], dict] = {}
                    for res in results:
                        shard = res["shard"]
                        sid = int(shard["shard_id"])
                        st_rec = shard_states[sid]
                        if res.get("error") == "deadline_exhausted" and st_rec["attempts"] == 0 and res.get("payload") == {}:
                            st_rec["error"] = "deadline_exhausted"
                            per_shard_stats[sid] = {
                                "submitted": 0,
                                "accepted_here": 0,
                                "unpreserved_accepted_here": 0,
                                "variant_accepted_here": 0,
                                "rej_here": {},
                                "failed_targets": [],
                                "orig_err_types": set(),
                                "cmd_count": None,
                                "rt_cmd_count": None,
                                "has_uncovered_hotspots": False,
                                "error": "deadline_exhausted",
                                "provider_policy_blocked": False,
                                "rate_limited": False,
                                "parsed_resp": None,
                            }
                            continue
                        stage_b_attempts += 1
                        st_rec["attempts"] += 1
                        st_rec["error"] = res["error"]
                        if res.get("salvaged_from_outbox"):
                            st_rec["salvaged_from_outbox"] = True
                            st_rec["partial_due_to_timeout"] = True
                        elif res["error"] is None and not res.get("late_after_deadline"):
                            st_rec["partial_due_to_timeout"] = False
                        cmd_count = res["cmd_count"]
                        rt_cmd_count = res["rt_cmd_count"]
                        if cmd_count is not None:
                            st_rec["command_executions"].append(cmd_count)
                        if rt_cmd_count is not None:
                            st_rec["runtime_command_executions"].append(rt_cmd_count)
                        payload = res["payload"]
                        parsed_resp = res["parsed_resp"]
                        psurf = payload.get("surface_diff") or {}
                        uncovered_missing_syms = {
                            item.get("qualified", "")
                            for item in (psurf.get("uncovered_missing_public_symbols") or [])
                            if isinstance(item, dict) and item.get("qualified")
                        } | {
                            item.get("module", "")
                            for item in (psurf.get("uncovered_missing_public_modules") or [])
                            if isinstance(item, dict) and item.get("module")
                        }
                        has_uncovered_hotspots = any(
                            isinstance(entry, dict) and not entry.get("previously_probed")
                            for bucket_key in (
                                "branch_reductions",
                                "semantic_drifts",
                                "suspected_hardcoding",
                                "uncovered_missing_public_modules",
                                "uncovered_missing_public_symbols",
                                "uncovered_narrowed_signatures",
                            )
                            for entry in (psurf.get(bucket_key) or ())
                        )
                        stats = {
                            "submitted": 0,
                            "accepted_here": 0,
                            "unpreserved_accepted_here": 0,
                            "variant_accepted_here": 0,
                            "rej_here": {},
                            "failed_targets": [],
                            "orig_err_types": set(),
                            "cmd_count": cmd_count,
                            "rt_cmd_count": rt_cmd_count,
                            "has_uncovered_hotspots": has_uncovered_hotspots,
                            "error": res["error"],
                            "salvaged_from_outbox": bool(res.get("salvaged_from_outbox")),
                            "salvaged_orig_error": res.get("salvaged_orig_error"),
                            "late_after_deadline": bool(res.get("late_after_deadline")),
                            "provider_policy_blocked": bool(res.get("provider_policy_blocked")),
                            "rate_limited": bool(res.get("rate_limited")),
                            "parsed_resp": parsed_resp,
                        }
                        per_shard_stats[sid] = stats
                        shard_wave_responses.append((sid, int(wave_no), stats))
                        if stats["late_after_deadline"] or not isinstance(parsed_resp, dict):
                            continue

                        shard_submit_cap = min(
                            max(int(shard["slots"]) * 2, int(shard["slots"]) + 2),
                            max(remaining_slots * 2, 16),
                        )
                        shard_candidates = 0
                        for prop_idx, item in enumerate(parsed_resp.get("counterexamples") or []):
                            if not (isinstance(item, dict) and isinstance(item.get("test_code"), str)):
                                continue
                            if _is_redundant_with_static_surface(
                                item,
                                accepted_static_missing,
                                accepted_static_sig,
                                uncovered_missing_symbols=uncovered_missing_syms,
                                language=lang,
                                import_extractor=import_extractor,
                            ):
                                deduped_llm_proposals += 1
                                continue
                            item_cat = str(item.get("category") or "")
                            item_sym = _sanitize_symbol(item.get("target_symbol", ""), language=lang)
                            # Mechanical graph_contract_strict gate (Stage B only; Stage A unchanged):
                            # reject missing_public_symbol/module proposals targeting uncontracted exports.
                            if (
                                gc_strict
                                and item_cat in ("missing_public_symbol", "missing_public_module")
                                and not _is_contracted_target(
                                    item_sym,
                                    contract_symbols,
                                    contract_modules,
                                    category=item_cat,
                                    language=lang,
                                )
                            ):
                                total_proposals += 1
                                stats["submitted"] += 1
                                veto_v = {
                                    "accepted": False,
                                    "status": "uncontracted_target_vetoed",
                                    "veto_reasons": ["uncontracted_non_graph_contract_target"],
                                }
                                _record_verdict({"source": "llm_challenger", **item}, veto_v)
                                stats["rej_here"]["uncontracted_target_vetoed"] = (
                                    stats["rej_here"].get("uncontracted_target_vetoed", 0) + 1
                                )
                                if item_sym and item_sym not in stats["failed_targets"]:
                                    stats["failed_targets"].append(item_sym)
                                continue
                            # Mechanical out-of-shard scope fence (allows cross-module interaction tests
                            # touching >=1 assigned module; vetoes completely unrelated softballs).
                            if is_scoped_sharding and not _is_proposal_in_shard_scope(
                                item,
                                shard,
                                language=lang,
                                import_extractor=import_extractor,
                                entrypoint_info=ep_info_round,
                            ):
                                total_proposals += 1
                                stats["submitted"] += 1
                                veto_v = {
                                    "accepted": False,
                                    "status": "out_of_shard_scope_vetoed",
                                    "veto_reasons": ["out_of_shard_scope"],
                                }
                                _record_verdict({"source": "llm_challenger", **item}, veto_v)
                                stats["rej_here"]["out_of_shard_scope_vetoed"] = (
                                    stats["rej_here"].get("out_of_shard_scope_vetoed", 0) + 1
                                )
                                if item_sym and item_sym not in stats["failed_targets"]:
                                    stats["failed_targets"].append(item_sym)
                                continue
                            # Full direct-import public-entrypoint fence + deterministic re-export salvage:
                            # allows internal hotspot `target_symbol` attribution (e.g. #02), salvages named
                            # imports that are uniquely re-exported by a public barrel (#13-#15), and blocks
                            # any probe directly loading uncontracted internal or type-only files.
                            imp_check = public_entrypoints.validate_and_salvage_probe_imports(
                                str(item.get("test_code") or ""),
                                language=lang,
                                original_root=original_root,
                                plan=plan,
                                contract_symbols=contract_symbols,
                                contract_modules=contract_modules,
                                project_roots=project_roots,
                                gc_strict=gc_strict,
                                entrypoint_info=ep_info_round,
                            )
                            if not imp_check["ok"]:
                                total_proposals += 1
                                stats["submitted"] += 1
                                veto_v = {
                                    "accepted": False,
                                    "status": "uncontracted_target_vetoed",
                                    "veto_reasons": list(imp_check["veto_reasons"]),
                                    "import_violations": imp_check["details"],
                                }
                                _record_verdict({"source": "llm_challenger", **item}, veto_v)
                                stats["rej_here"]["uncontracted_target_vetoed"] = (
                                    stats["rej_here"].get("uncontracted_target_vetoed", 0) + 1
                                )
                                if item_sym and item_sym not in stats["failed_targets"]:
                                    stats["failed_targets"].append(item_sym)
                                continue
                            if imp_check["salvaged"]:
                                item = {**item, "test_code": imp_check["test_code"], "salvaged_to_public_entrypoint": True}
                            # Intra-shard duplicate code deduplication; cross-shard identical code executes
                            # once while retaining every shard's metadata claim for canonical attribution.
                            code_fp = _normalized_code_fingerprint(item.get("test_code", ""))
                            already_claimed_by_sid = any(
                                c_sid == sid for (_ok, c_sid, _cp, _cv) in claims_by_code_fp.get(code_fp, ())
                            ) or any(
                                b_sid == sid and b_fp == code_fp for (b_sid, _bok, b_fp, _bexec_k, _bp) in pending_claims
                            )
                            if already_claimed_by_sid:
                                deduped_llm_proposals += 1
                                continue
                            prop = {"source": "llm_challenger", **item}
                            ord_key = (int(wave_no), int(sid), int(prop_idx))
                            exec_fp_key = (
                                code_fp,
                                item_cat in ("missing_public_module", "missing_public_symbol", "signature_narrowed"),
                            )
                            if exec_fp_key not in adjudicated_by_code_fp and exec_fp_key not in to_adjudicate_by_fp:
                                to_adjudicate_by_fp[exec_fp_key] = prop
                            else:
                                deduped_llm_proposals += 1
                            pending_claims.append((sid, ord_key, code_fp, exec_fp_key, prop))
                            stats["submitted"] += 1
                            shard_candidates += 1
                            if shard_candidates >= shard_submit_cap:
                                break

                    if to_adjudicate_by_fp:
                        def _adjudicate_stage_b_one(p_in: dict) -> dict:
                            if _deadline_expired():
                                return {
                                    "accepted": False,
                                    "status": "deadline_exhausted",
                                    "dropped_functions": [],
                                }
                            try:
                                return adjudicate_counterexample(
                                    original_root,
                                    candidate_root,
                                    p_in,
                                    plan=plan,
                                    policy=policy,
                                    scratch_dir=scratch_base,
                                    prepared=prepared,
                                    dependency_dirs=dependency_dirs,
                                    repeats=cfg["reference_repeats"],
                                    deadline=deadline,
                                    runner_fn=runner_fn,
                                    excluded_symbols=excluded_symbols,
                                    adapter=adapter,
                                    strict_deadline=True,
                                    allow_fuzz=bool(fuzz_active),
                                )
                            except _AdjudicationDeadlineExceeded:
                                return {
                                    "accepted": False,
                                    "status": "deadline_exhausted",
                                    "dropped_functions": [],
                                }

                        fp_keys = list(to_adjudicate_by_fp.keys())
                        fp_props = [to_adjudicate_by_fp[k] for k in fp_keys]
                        adjudicated = _adjudicate_proposals_batch(
                            fp_props,
                            _adjudicate_stage_b_one,
                            max_workers=eff_workers,
                        )
                        for fp_k, (_p_exec, base_verdict) in zip(fp_keys, adjudicated):
                            if base_verdict.get("status") != "deadline_exhausted":
                                total_proposals += 1
                            if base_verdict.get("status") == "no_pytest_template":
                                stage_b_no_template_count += 1
                            if base_verdict.get("fuzz_truncated"):
                                fuzz_truncated_any = True
                            adjudicated_by_code_fp[fp_k] = base_verdict

                    for sid, ord_key, code_fp, exec_fp_key, prop in pending_claims:
                        stats = per_shard_stats[sid]
                        base_verdict = adjudicated_by_code_fp[exec_fp_key]
                        if base_verdict.get("status") == "deadline_exhausted":
                            if not shard_states[sid]["error"]:
                                shard_states[sid]["error"] = "deadline_exhausted"
                            if not stats["error"]:
                                stats["error"] = "deadline_exhausted"
                        if base_verdict.get("accepted"):
                            claim_sym_locs = resolve_candidate_symbol_locations(
                                candidate_root, str(prop.get("target_symbol") or ""), language=lang, plan=plan
                            )
                            claim_cand_locs = list(
                                dict.fromkeys([*(base_verdict.get("runtime_candidate_locations") or ()), *claim_sym_locs])
                            )[:3]
                            claim_axes = classify_mismatch_axes(
                                str(prop.get("category") or "behavior_divergence"),
                                list(base_verdict.get("candidate_error_types") or ()),
                                base_verdict.get("candidate_mismatch_hints"),
                            )
                            verdict = dict(base_verdict)
                            if claim_cand_locs:
                                verdict["candidate_locations"] = claim_cand_locs
                            else:
                                verdict.pop("candidate_locations", None)
                            if claim_axes:
                                verdict["mismatch_axes"] = claim_axes
                            else:
                                verdict.pop("mismatch_axes", None)
                        else:
                            verdict = base_verdict
                        sym = _sanitize_symbol(prop.get("target_symbol", ""), language=lang)
                        if (
                            gc_strict
                            and verdict.get("accepted")
                            and _is_disguised_uncontracted_import_failure(
                                prop,
                                verdict,
                                contract_symbols=contract_symbols,
                                contract_modules=contract_modules,
                                candidate_targets=cand_existing_targets,
                                project_roots=project_roots,
                                language=lang,
                                import_extractor=import_extractor,
                            )
                        ):
                            verdict = {
                                "accepted": False,
                                "status": "uncontracted_target_vetoed",
                                "veto_reasons": ["uncontracted_non_graph_contract_target"],
                            }
                        claims_by_code_fp.setdefault(code_fp, []).append((ord_key, sid, prop, verdict))
                        if verdict.get("accepted"):
                            stats["accepted_here"] += 1
                            eff_sym_p, maybe_preservable = _classify_preservable_verdict(prop, verdict)
                            target_alias_sink = (
                                suspected_preservation_aliases
                                if maybe_preservable
                                else stage_b_proven_bug_aliases
                            )
                            if not maybe_preservable:
                                stats["unpreserved_accepted_here"] += 1
                            if eff_sym_p:
                                target_alias_sink.update(_canonical_symbol_aliases(eff_sym_p, lang))
                            if sym:
                                target_alias_sink.update(_canonical_symbol_aliases(sym, lang))
                        else:
                            st = verdict["status"]
                            stats["rej_here"][st] = stats["rej_here"].get(st, 0) + 1
                            if st in ("original_failed", "provider_init_failed"):
                                orig_r = verdict.get("original_result") or {}
                                for et in orig_r.get("error_types") or []:
                                    if isinstance(et, str):
                                        stats["orig_err_types"].add(et)
                            if st == "candidate_not_killed" and not verdict.get("fuzz_truncated"):
                                shard_states[sid]["had_negative_probe"] = True
                            if sym:
                                if sym not in stats["failed_targets"]:
                                    stats["failed_targets"].append(sym)

                    for sid_sal, stats_sal in per_shard_stats.items():
                        if stats_sal.get("salvaged_from_outbox") and stats_sal.get("error") != "deadline_exhausted":
                            if stats_sal["accepted_here"] > 0:
                                stats_sal["error"] = None
                                shard_states[sid_sal]["error"] = None

                    return per_shard_stats

                def _record_policy_downgrade(w_stats: dict[int, dict]) -> None:
                    nonlocal fuzz_active, fuzz_downgraded_this_round
                    blocked_sids = [
                        int(sid_k)
                        for sid_k, st_v in sorted(w_stats.items())
                        if st_v.get("provider_policy_blocked")
                    ]
                    if fuzz_active and blocked_sids:
                        fuzz_active = False
                        fuzz_downgraded_this_round = True
                        blocked_caps = sorted({
                            str(cap)
                            for sid in blocked_sids
                            for cap in (shard_states[sid].get("capabilities") or ())
                            if cap
                        })
                        cap_clause = f" on capabilities {blocked_caps}" if blocked_caps else ""
                        notice_msg = (
                            f"Differential fuzzing triggered provider cybersecurity policy screening{cap_clause}; "
                            "automatically disabled differential_fuzzing and continued with standard deterministic differential testing."
                        )
                        ledger["fuzzing_auto_disabled"] = True
                        ledger["fuzzing_auto_disabled_round"] = round_no
                        ledger["fuzzing_auto_disabled_reason"] = "provider_cybersecurity_policy"
                        ledger["fuzzing_auto_disabled_notice"] = notice_msg

                def _decide_shard_wave2_retry(
                    s_obj: dict,
                    st_obj: dict,
                ) -> tuple[bool, dict | None]:
                    nonlocal stage_b_retried
                    sid_here = int(s_obj["shard_id"])
                    if shard_states[sid_here]["retried"]:
                        return False, None
                    if deadline is not None and (float(deadline) - time.time() <= 120.0):
                        return False, None
                    if st_obj["error"]:
                        if st_obj.get("provider_policy_blocked"):
                            stage_b_retried = True
                            shard_states[sid_here]["retried"] = True
                            if fuzz_downgraded_this_round:
                                shard_states[sid_here]["fuzzing_downgraded"] = True
                                return True, None
                            return (
                                True,
                                {
                                    "attempt": 2,
                                    "reason": "provider_policy_rephrase",
                                    "rejected_statuses": {},
                                    "failed_targets": [],
                                },
                            )
                        else:
                            stage_b_retried = True
                            shard_states[sid_here]["retried"] = True
                            return True, None
                    if not cfg.get("retry_empty_shards", True):
                        return False, None
                    sub1 = st_obj["submitted"]
                    acc1 = st_obj["accepted_here"]
                    rej1 = st_obj["rej_here"]
                    rt_cmd1 = st_obj["rt_cmd_count"]
                    oracle_broken_s = (
                        sub1 > 0
                        and acc1 == 0
                        and (rej1.get("original_failed", 0) + rej1.get("provider_init_failed", 0)) == sub1
                        and adapter.is_oracle_import_error(st_obj["orig_err_types"])
                    )
                    if oracle_broken_s:
                        return False, None
                    unverified_dead_s = (
                        sub1 > 0
                        and acc1 == 0
                        and any(
                            rej1.get(k, 0) > 0
                            for k in (
                                "candidate_not_killed",
                                "original_failed",
                                "original_no_cases",
                                "ast_vetoed",
                                "uncontracted_target_vetoed",
                                "out_of_shard_scope_vetoed",
                                "insufficient_provider_mocks",
                            )
                        )
                    )
                    zero_cmd_surrender_s = (
                        rt_cmd1 == 0
                        and acc1 == 0
                        and (sub1 > 0 or st_obj["has_uncovered_hotspots"])
                    )
                    tf_zero_evidence_surrender_s = (
                        lang == "terraform"
                        and sub1 == 0
                        and acc1 == 0
                        and not self_reported_clean_syms_by_shard.get(sid_here)
                        and not verifier_clean_syms_by_shard.get(sid_here)
                        and bool(st_obj["has_uncovered_hotspots"])
                    )
                    if unverified_dead_s or zero_cmd_surrender_s or tf_zero_evidence_surrender_s:
                        stage_b_retried = True
                        shard_states[sid_here]["retried"] = True
                        retried_first_rej_by_sid[sid_here] = dict(rej1)
                        return (
                            True,
                            {
                                "attempt": 2,
                                "reason": "zero_command_execution" if rt_cmd1 == 0 else "zero_verified_divergences",
                                "rejected_statuses": rej1,
                                "failed_targets": st_obj["failed_targets"],
                            },
                        )
                    return False, None

                cfg_max_conc = int(cfg.get("max_concurrent_shards", DEFAULT_MAX_CONCURRENT_SHARDS))
                active_conc_limit = max(1, min(len(shards), cfg_max_conc))
                streaming_wave2 = bool(cfg.get("streaming_wave2_retry", True))
                wave1_stats: dict[int, dict] = {}
                wave2_stats: dict[int, dict] = {}

                def _mark_unattempted_deadline_exhausted(s_obj: dict) -> None:
                    sid_exp = int(s_obj["shard_id"])
                    st_exp = shard_states[sid_exp]
                    if st_exp["attempts"] == 0 and not st_exp["error"]:
                        st_exp["error"] = "deadline_exhausted"
                    if sid_exp not in wave1_stats:
                        wave1_stats[sid_exp] = {
                            "submitted": 0,
                            "accepted_here": 0,
                            "unpreserved_accepted_here": 0,
                            "variant_accepted_here": 0,
                            "rej_here": {},
                            "failed_targets": [],
                            "orig_err_types": set(),
                            "cmd_count": None,
                            "rt_cmd_count": None,
                            "has_uncovered_hotspots": False,
                            "error": "deadline_exhausted",
                            "provider_policy_blocked": False,
                            "rate_limited": False,
                            "parsed_resp": None,
                        }

                def _run_streaming_stage_b(
                    initial_tasks: list[tuple[int, dict, dict | None]],
                    *,
                    allow_inline_wave2: bool,
                ) -> None:
                    nonlocal active_conc_limit, rate_limit_backoffs
                    if not initial_tasks:
                        return
                    pending_q: collections.deque[tuple[int, dict, dict | None]] = collections.deque(initial_tasks)
                    in_flight: dict[concurrent.futures.Future, tuple[int, int, dict]] = {}
                    wrapped_exec = runtime_guard.inheriting(
                        lambda item: _invoke_shard_attempt(item[0], item[1], force_fuzz_off=item[2])
                    )

                    def _drain_expired_pending() -> None:
                        while pending_q:
                            w_exp, s_exp, _prev_exp = pending_q.popleft()
                            if w_exp == 1:
                                _mark_unattempted_deadline_exhausted(s_exp)

                    with concurrent.futures.ThreadPoolExecutor(
                        max_workers=max(1, min(len(initial_tasks), active_conc_limit))
                    ) as pool:
                        def _pump() -> None:
                            while pending_q and len(in_flight) < active_conc_limit:
                                if _deadline_expired():
                                    _drain_expired_pending()
                                    break
                                w_n, s_task, prev_task = pending_q.popleft()
                                fut = pool.submit(wrapped_exec, (s_task, prev_task, not fuzz_active))
                                in_flight[fut] = (w_n, int(s_task["shard_id"]), s_task)

                        _pump()
                        while in_flight or pending_q:
                            if not in_flight:
                                _pump()
                                if not in_flight:
                                    break
                            rem_wait = _remaining_deadline_seconds()
                            if rem_wait is not None and rem_wait <= 0.0:
                                _drain_expired_pending()
                                wait_timeout = None
                            else:
                                wait_timeout = rem_wait
                            done_futs, _ = concurrent.futures.wait(
                                list(in_flight.keys()),
                                timeout=wait_timeout,
                                return_when=concurrent.futures.FIRST_COMPLETED,
                            )
                            if not done_futs:
                                if _deadline_expired():
                                    _drain_expired_pending()
                                continue
                            done_ordered = sorted(
                                ((in_flight.pop(f), f) for f in done_futs),
                                key=lambda pair: (pair[0][0], pair[0][1]),
                            )
                            completed_batch: list[tuple[int, int, dict, dict]] = []
                            for (w_n, sid_done, s_done), fut in done_ordered:
                                res_done = fut.result()
                                if res_done.get("rate_limited") and active_conc_limit > 2:
                                    active_conc_limit = max(2, active_conc_limit - 2)
                                    rate_limit_backoffs += 1
                                if res_done.get("provider_policy_blocked"):
                                    _record_policy_downgrade({sid_done: {"provider_policy_blocked": True}})
                                completed_batch.append((w_n, sid_done, s_done, res_done))
                            # Dispatch queued work into freed worker slots immediately before adjudicating.
                            _pump()
                            for w_n, sid_done, s_done, res_done in completed_batch:
                                st_map_one = _process_wave_results([res_done], wave_no=w_n)
                                _record_policy_downgrade(st_map_one)
                                st_one = st_map_one[sid_done]
                                if w_n == 1:
                                    wave1_stats[sid_done] = st_one
                                    if allow_inline_wave2 and not _deadline_expired():
                                        do_retry, retry_prev = _decide_shard_wave2_retry(s_done, st_one)
                                        if do_retry and not _deadline_expired():
                                            pending_q.append((2, s_done, retry_prev))
                                            _pump()
                                else:
                                    wave2_stats[sid_done] = st_one

                # Wave 1 (+ inline streaming Wave 2 when `streaming_wave2` is active):
                _run_streaming_stage_b(
                    [(1, s, None) for s in shards],
                    allow_inline_wave2=streaming_wave2,
                )

                # Wave 2 fallback (used when `streaming_wave2` is disabled):
                if not streaming_wave2 and not _deadline_expired():
                    retry_tasks_w2: list[tuple[int, dict, dict | None]] = []
                    for s in shards:
                        sid = int(s["shard_id"])
                        if sid not in wave1_stats:
                            continue
                        do_retry_w2, prev_w2 = _decide_shard_wave2_retry(s, wave1_stats[sid])
                        if do_retry_w2:
                            retry_tasks_w2.append((2, s, prev_w2))
                    if retry_tasks_w2:
                        _run_streaming_stage_b(retry_tasks_w2, allow_inline_wave2=False)

                # Finalize Stage B telemetry, rejected verdicts, canonical bug aliases, and clean probes in
                # deterministic `(wave_no, shard_id, prop_idx)` order (100% completion-order invariant).
                stage_b_cmd_counts = [
                    c
                    for s_ord in shards
                    for c in shard_states[int(s_ord["shard_id"])]["command_executions"]
                ]
                for sid_rj in sorted(retried_first_rej_by_sid):
                    for rk, rv in sorted(retried_first_rej_by_sid[sid_rj].items()):
                        stage_b_first_rejected[rk] = stage_b_first_rejected.get(rk, 0) + rv

                stage_b_proven_bug_aliases = set(stage_a_and_a5_bug_aliases)
                suspected_preservation_aliases.clear()
                verifier_clean_aliases: set[str] = set()
                verifier_impaired_aliases: set[str] = set()
                unresolved_post_seal_divergences: list[dict] = []
                ordered_claim_groups = sorted(
                    claims_by_code_fp.items(),
                    key=lambda kv: min(c[0] for c in kv[1]),
                )
                stage_b_submitted_total = sum(
                    int(st_w.get("submitted", 0) or 0)
                    for (_sid_w, _wn_w, st_w) in shard_wave_responses
                    if not st_w.get("late_after_deadline")
                )
                for _fp_fin, cl_list in ordered_claim_groups:
                    sample_code_cl = str((cl_list[0][2] or {}).get("test_code") or "")
                    prop_uses_fuzz = (
                        _uses_python_fuzz_api(sample_code_cl)
                        if lang == "python"
                        else ref_oracle_multilang.uses_ref_oracle_fuzz(lang, sample_code_cl)
                    )
                    if prop_uses_fuzz:
                        stage_b_fuzz_submitted += 1
                    acc_claims = [c for c in cl_list if c[3].get("accepted")]
                    if acc_claims:
                        if prop_uses_fuzz:
                            stage_b_fuzz_valid_checks += 1
                        _win_ord, _win_sid, win_prop, win_verd = min(acc_claims, key=lambda c: c[0])
                        w_sym = _sanitize_symbol(win_prop.get("target_symbol", ""), language=lang)
                        eff_w_sym, maybe_pres_w = _classify_preservable_verdict(win_prop, win_verd)
                        sink_w = suspected_preservation_aliases if maybe_pres_w else stage_b_proven_bug_aliases
                        if eff_w_sym:
                            sink_w.update(_canonical_symbol_aliases(eff_w_sym, lang))
                        if w_sym:
                            sink_w.update(_canonical_symbol_aliases(w_sym, lang))
                    else:
                        _win_ord, win_sid, win_prop, win_verd = min(cl_list, key=lambda c: c[0])
                        if win_verd["status"] != "deadline_exhausted":
                            _record_verdict(win_prop, win_verd)
                        w_sym = _sanitize_symbol(win_prop.get("target_symbol", ""), language=lang)
                        if win_verd.get("candidate_killed_before_seal_failure"):
                            unresolved_post_seal_divergences.append({
                                "target_symbol": w_sym,
                                "status": str(win_verd.get("status") or "original_unstable"),
                                **(
                                    {"candidate_error_types": list(win_verd["candidate_error_types"])}
                                    if win_verd.get("candidate_error_types")
                                    else {}
                                ),
                                **(
                                    {"failing_step_key": str(win_verd["failing_step_key"])}
                                    if win_verd.get("failing_step_key")
                                    else {}
                                ),
                            })
                        probed_sym = (
                            _refine_python_target_symbol(
                                w_sym, win_prop.get("test_code") or "", orig_class_methods
                            )
                            if (lang == "python" and w_sym)
                            else w_sym
                        )
                        clean_cand = probed_sym or w_sym
                        if win_verd["status"] == "candidate_not_killed" and not win_verd.get("fuzz_truncated"):
                            stage_b_valid_clean_count += 1
                            if prop_uses_fuzz:
                                stage_b_fuzz_valid_checks += 1
                            if clean_cand:
                                verifier_clean_aliases.update(_canonical_symbol_aliases(clean_cand, lang))
                                if w_sym:
                                    verifier_clean_aliases.update(_canonical_symbol_aliases(w_sym, lang))
                                verifier_clean_syms_by_shard.setdefault(win_sid, set()).add(clean_cand)
                                if not (
                                    _canonical_symbol_aliases(clean_cand, lang)
                                    & (stage_b_proven_bug_aliases | suspected_preservation_aliases)
                                ):
                                    round_probed_targets.add(clean_cand)
                        elif clean_cand:
                            verifier_impaired_aliases.update(_canonical_symbol_aliases(clean_cand, lang))
                            if w_sym:
                                verifier_impaired_aliases.update(_canonical_symbol_aliases(w_sym, lang))
                            for _cl_ok, _cl_sid, cl_prop, _cl_v in cl_list:
                                cl_s = _sanitize_symbol(cl_prop.get("target_symbol", ""), language=lang)
                                if cl_s:
                                    verifier_impaired_aliases.update(_canonical_symbol_aliases(cl_s, lang))

                impaired_only_aliases = verifier_impaired_aliases - verifier_clean_aliases
                blocked_clean_aliases = (
                    stage_b_proven_bug_aliases | suspected_preservation_aliases | impaired_only_aliases
                )
                pending_improvement_guards: list[tuple[dict, str]] = []
                if cfg.get("review_invariants"):
                    review_signals, flagged = _collect_review_signals(
                        shard_wave_responses, shard_states, def_id_by_alias, aligned_cones, lang,
                        plan=eff_plan, candidate_root=candidate_root, include_guard_code=True,
                        dropped_reasons=dropped_review_signal_reasons,
                    )
                    for sig_row in review_signals:
                        raw_g = sig_row.pop("_guard_test_code", None)
                        if isinstance(raw_g, str) and raw_g.strip() and sig_row.get("kind") == "possible_improvement":
                            pending_improvement_guards.append((sig_row, raw_g))
                if impaired_only_aliases:
                    round_probed_targets = {
                        s for s in round_probed_targets
                        if not (_canonical_symbol_aliases(s, lang) & blocked_clean_aliases)
                    }
                    for sid_vc in list(verifier_clean_syms_by_shard.keys()):
                        verifier_clean_syms_by_shard[sid_vc] = {
                            s for s in verifier_clean_syms_by_shard[sid_vc]
                            if not (_canonical_symbol_aliases(s, lang) & blocked_clean_aliases)
                        }

                total_clean_cap = max(MAX_PROBED_CLEAN_PER_ROUND, per_shard_clean_cap * len(shards))
                for sid_sr, _w_sr, stats_sr in sorted(shard_wave_responses, key=lambda t: (t[0], t[1])):
                    if stats_sr.get("late_after_deadline") or stats_sr.get("error") or stats_sr.get("salvaged_from_outbox"):
                        continue
                    parsed_resp_sr = stats_sr["parsed_resp"]
                    if not isinstance(parsed_resp_sr, dict):
                        continue
                    cmd_c_sr = stats_sr["cmd_count"]
                    rt_c_sr = stats_sr["rt_cmd_count"]
                    empirically_executed_sr = (
                        (rt_c_sr is not None and rt_c_sr > 0)
                        or (rt_c_sr is None and (cmd_c_sr is None or cmd_c_sr > 0))
                    )
                    explicit_rt_sr = isinstance(rt_c_sr, int) and not isinstance(rt_c_sr, bool) and rt_c_sr > 0
                    raw_clean_sr = parsed_resp_sr.get("probed_clean_symbols")
                    if empirically_executed_sr and isinstance(raw_clean_sr, list):
                        shard_obj_sr = shard_states[sid_sr]["shard"]
                        shard_mods_sr = set((shard_obj_sr.get("assigned_modules") or ()))
                        shard_mode_sr = shard_obj_sr.get("cluster_mode", "capability")
                        for raw_s in raw_clean_sr:
                            if not isinstance(raw_s, str):
                                continue
                            clean_s = _sanitize_symbol(raw_s, language=lang)
                            if not clean_s:
                                continue
                            if is_scoped_sharding and shard_mods_sr and shard_mode_sr != "module_group":
                                if not _matches_assigned_module(clean_s, shard_mods_sr, lang):
                                    clean_rel_sr = _resolve_symbol_candidate_relpath(
                                        clean_s,
                                        candidate_root,
                                        language=lang,
                                        surface_path_map=surface_path_map_for_locs,
                                    )
                                    if not (clean_rel_sr and _matches_assigned_module(clean_rel_sr, shard_mods_sr, lang)):
                                        continue
                            if _canonical_symbol_aliases(clean_s, lang) & blocked_clean_aliases:
                                continue
                            shard_states[sid_sr]["had_negative_probe"] = True
                            if explicit_rt_sr:
                                self_reported_clean_syms_by_shard.setdefault(sid_sr, set()).add(clean_s)
                            if (
                                len(round_probed_targets) < total_clean_cap
                                and shard_probed_counts.get(sid_sr, 0) < per_shard_clean_cap
                                and clean_s not in round_probed_targets
                            ):
                                round_probed_targets.add(clean_s)
                                shard_probed_counts[sid_sr] = shard_probed_counts.get(sid_sr, 0) + 1

                stage_b_accepted_pool = _build_canonical_stage_b_pool()
                stage_b_accepted_pool_count = len(stage_b_accepted_pool)

                # Layer 2 diversity scheduler: hard per-symbol cap (default 1) + two-pass fair
                # per-module cap (default 2) with spillover backfill into remaining empty slots.
                max_per_sym_cfg = int(cfg.get("max_tests_per_symbol", DEFAULT_MAX_PER_SYMBOL_PER_ROUND))
                selected_stage_b, diversity_dropped = _select_diverse_accepted_proposals(
                    stage_b_accepted_pool,
                    max_slots=remaining_slots,
                    max_per_symbol=max_per_sym_cfg,
                    max_per_module=eff_max_per_module,
                    language=lang,
                    orig_class_methods=orig_class_methods,
                    surface_path_map=surface_path_map,
                    def_id_by_alias=def_id_by_alias,
                    allow_orthogonal_second_axis=True,
                )
                deduped_llm_proposals += diversity_dropped
                for prop, verdict, _sym_key in selected_stage_b:
                    if _record_verdict(prop, verdict):
                        sid = prop_shard_map.get(id(prop))
                        if sid is not None and sid in shard_states:
                            shard_states[sid]["accepted"] += 1

                if pending_improvement_guards and not _deadline_expired():
                    guard_seq = sum(
                        1 for it in ledger["ratchet"] if isinstance(it, dict) and it.get("improvement_guard")
                    )
                    seen_guard_shas: set[str] = {
                        str(it.get("sha256") or "") for it in ledger["ratchet"] if isinstance(it, dict)
                    }
                    default_guard_cap = (
                        str(((plan or {}).get("selection") or {}).get("kept", ["core"])[0])
                        if ((plan or {}).get("selection") or {}).get("kept")
                        else "core"
                    )
                    for sig_row, raw_g_code in pending_improvement_guards:
                        if _deadline_expired():
                            break
                        g_verdict = adjudicate_improvement_guard(
                            original_root,
                            candidate_root,
                            raw_g_code,
                            plan=plan,
                            policy=policy,
                            scratch_dir=scratch_base,
                            prepared=prepared,
                            dependency_dirs=dependency_dirs,
                            deadline=deadline,
                            runner_fn=runner_fn,
                            excluded_symbols=excluded_symbols,
                            adapter=adapter,
                            entrypoint_info=ep_info_round,
                            contract_symbols=contract_symbols,
                            contract_modules=contract_modules,
                            project_roots=project_roots,
                            gc_strict=gc_strict,
                        )
                        if not g_verdict.get("accepted"):
                            continue
                        clean_g = str(g_verdict["clean_code"])
                        g_sha = _code_fingerprint(clean_g)
                        origin_shard = sig_row.get("shard")
                        if isinstance(origin_shard, int) and not isinstance(origin_shard, bool):
                            guarded_counts_by_shard[origin_shard] = guarded_counts_by_shard.get(origin_shard, 0) + 1
                        if g_sha in seen_guard_shas:
                            sig_row["ratchet_guarded"] = True
                            continue
                        seen_guard_shas.add(g_sha)
                        guard_seq += 1
                        guard_id = f"diff-guard-r{round_no}-{guard_seq:02d}"
                        guard_rel = f"{DIFF_TESTING_DIR}/{RATCHET_DIR}/{guard_id}{adapter.test_file_suffix}"
                        g_sym = _sanitize_symbol(str(sig_row.get("target_symbol") or ""), language=lang)
                        g_sym_locs = (
                            resolve_candidate_symbol_locations(
                                candidate_root,
                                g_sym,
                                language=lang,
                                surface_path_map=surface_path_map_for_locs,
                                plan=plan,
                                source_index=trusted_cand_sources,
                            )
                            if g_sym
                            else []
                        )
                        raw_g_locs = [*g_sym_locs]
                        if isinstance(sig_row.get("candidate_location"), str):
                            raw_g_locs.append(sig_row["candidate_location"])
                        clean_g_locs = [
                            cl
                            for cl in (
                                _validate_candidate_location_against_index(rl, trusted_cand_sources, plan=plan)
                                for rl in dict.fromkeys(raw_g_locs)
                            )
                            if cl
                        ][:3]
                        guard_entry = {
                            "id": guard_id,
                            "round": round_no,
                            "repaired_in_round": round_no,
                            "preserved_candidate_fix": True,
                            "improvement_guard": True,
                            "property": str(sig_row.get("property") or "other"),
                            "language": lang,
                            "source": "whitebox_improvement_guard",
                            "capability": str(sig_row.get("capability") or default_guard_cap),
                            "target_symbol": g_sym,
                            "category": "behavior_divergence",
                            "rationale": f"Verified candidate improvement guard ({sig_row.get('property', 'other')})",
                            "error_types": list(g_verdict.get("original_error_types") or ["AssertionError"]),
                            **({"candidate_locations": clean_g_locs} if clean_g_locs else {}),
                            "sha256": g_sha,
                            "file": guard_rel,
                        }
                        ledger["ratchet"].append(guard_entry)
                        staged_files.append((guard_rel, clean_g))
                        sig_row["ratchet_guarded"] = True
                        approved_preserved_in_round += 1

                # Aggregate challenger_error: if ANY shard still has an unresolved error after Wave 2 recovery,
                # surface it so a partially failed round with 0 new counterexamples is NEVER misclassified as `converged`.
                shard_errors = [shard_states[int(s["shard_id"])]["error"] for s in shards]
                non_null_errors = [e for e in shard_errors if e]
                if non_null_errors:
                    challenger_error = non_null_errors[0]

                if is_multi_shard or is_scoped_sharding:
                    stage_b_shard_summaries = [
                        {
                            "shard_id": st["shard_id"],
                            "capabilities": st["capabilities"],
                            "slots": st["slots"],
                            "attempts": st["attempts"],
                            **({"command_executions": st["command_executions"]} if st["command_executions"] else {}),
                            **(
                                {"runtime_command_executions": st["runtime_command_executions"]}
                                if st["runtime_command_executions"]
                                else {}
                            ),
                            "accepted": st["accepted"],
                            **(
                                {"guards": guarded_counts_by_shard[st["shard_id"]]}
                                if guarded_counts_by_shard.get(st["shard_id"])
                                else {}
                            ),
                            **({"retried": True} if st["retried"] else {}),
                            **({"is_low_risk_rotation_shard": True} if st.get("is_low_risk_rotation_shard") else {}),
                            **({"fuzzing_downgraded": True} if st.get("fuzzing_downgraded") else {}),
                            **({"salvaged_from_outbox": True} if st.get("salvaged_from_outbox") else {}),
                            **({"error": st["error"]} if st["error"] else {}),
                        }
                        for st in (shard_states[int(s["shard_id"])] for s in shards)
                    ]

        executed_on_original = (
            total_proposals
            - vetoed_in_round
            - rejected_statuses.get("no_pytest_template", 0)
            - rejected_statuses.get("uncontracted_target_vetoed", 0)
            - rejected_statuses.get("out_of_shard_scope_vetoed", 0)
        )
        oracle_globally_broken = (
            executed_on_original > 0
            and len(new_entries) == 0
            and (
                rejected_statuses.get("original_failed", 0) + rejected_statuses.get("provider_init_failed", 0)
            )
            == executed_on_original
            and adapter.is_oracle_import_error(original_error_types)
        )
        challenger_failed = (len(new_entries) == 0 and not oracle_globally_broken and bool(challenger_error))

        # Ensure no symbol accepted/proven buggy in any attempt of this round remains marked "probed clean".
        if round_probed_targets and (new_entries or stage_b_proven_bug_aliases or suspected_preservation_aliases):
            final_accepted_aliases: set[str] = set(stage_b_proven_bug_aliases) | set(suspected_preservation_aliases)
            for entry in new_entries:
                esym = entry.get("target_symbol")
                if isinstance(esym, str) and esym:
                    final_accepted_aliases.update(_canonical_symbol_aliases(esym, lang))
            round_probed_targets = {
                s for s in round_probed_targets
                if not (_canonical_symbol_aliases(s, lang) & final_accepted_aliases)
            }

        # Review affects future probe selection, never today's execution or acceptance status.
        had_clean_execution = bool(round_probed_targets)
        if flagged:
            withdrawn = set(prior_probed_syms) & flagged
            prior_probed_syms = [s for s in prior_probed_syms if s not in withdrawn]
            round_probed_targets.difference_update(flagged)

        # Bind each empirically-probed-clean symbol to its current candidate file, call-cone, and package-coupling
        # sha256 so any subsequent Author edit (including k-hop helpers or decorators) invalidates demotion.
        round_probed_cone_hashes: dict[str, str] = {}
        round_probed_pkg_hashes: dict[str, list[str]] = {}
        if round_probed_targets:
            surface_path_map_final = _build_surface_symbol_path_map(surface_diff, lang)
            for psym in sorted(round_probed_targets):
                rel_p = _resolve_symbol_candidate_relpath(
                    psym, candidate_root, language=lang, surface_path_map=surface_path_map_final
                )
                if rel_p:
                    round_probed_file_paths[psym] = rel_p
                    round_probed_file_hashes[psym] = _hash_candidate_path(candidate_root, rel_p)
                    if cur_pkg_coupling_hashes is not None:
                        pkg_k = _symbol_package_dir_key(rel_p)
                        if pkg_k in cur_pkg_coupling_hashes:
                            round_probed_pkg_hashes[psym] = [pkg_k, cur_pkg_coupling_hashes[pkg_k]]
                else:
                    round_probed_file_hashes[psym] = None
                for al in _canonical_symbol_aliases(psym, lang):
                    if al in cur_cone_hash_map:
                        round_probed_cone_hashes[psym] = cur_cone_hash_map[al]
                        break

        # Compute unified whitebox_audit execution status (`executed` / `truncated` / `unavailable` / `disabled`).
        round_tool_statuses = _default_tool_statuses(cfg, unrun_status="not_run")
        if llm_enabled:
            any_shard_err = bool(challenger_error) or any(bool(s.get("error")) for s in stage_b_shard_summaries)
            any_shard_partial_timeout = any(
                bool(shard_states[int(s["shard_id"])].get("partial_due_to_timeout")) for s in shards
            )
            all_shards_err = (
                challenger_fn is None
                or (bool(shards) and all(bool(shard_states[int(s["shard_id"])].get("error")) for s in shards))
                or (not shards and bool(challenger_error))
            )
            cg_unavail = bool(
                cg_cfg.get("enabled")
                and isinstance(cg_telemetry, dict)
                and cg_telemetry.get("status") == "unavailable"
            )
            all_rt_counts = [
                c
                for st_v in shard_states.values()
                for c in (st_v.get("runtime_command_executions") or ())
                if isinstance(c, int) and not isinstance(c, bool)
            ]
            all_cmd_counts = [
                c
                for st_v in shard_states.values()
                for c in (st_v.get("command_executions") or ())
                if isinstance(c, int) and not isinstance(c, bool)
            ]
            explicit_zero_cmds = (
                (bool(all_rt_counts) and sum(all_rt_counts) == 0)
                or (not all_rt_counts and bool(all_cmd_counts) and sum(all_cmd_counts) == 0)
            )
            shard_evidence = _summarize_shard_evidence(
                shards,
                shard_states,
                verifier_clean_by_shard=verifier_clean_syms_by_shard,
                reported_clean_by_shard=self_reported_clean_syms_by_shard,
                guarded_counts_by_shard=guarded_counts_by_shard,
            )
            missing_cli_runtime = bool(
                runner_fn is None
                and lang != "python"
                and adapter.target_runtime_hint(eff_plan, policy) is None
            )
            if missing_cli_runtime:
                oracle_globally_broken = True
            any_tf_shard_zero_evidence = bool(
                lang in ("terraform", "swift", "node")
                and len(shards) > 1
                and shard_evidence["any_shard_has_evidence"]
                and shard_evidence["any_healthy_shard_lacks_evidence"]
            )
            if oracle_globally_broken or missing_cli_runtime or all_shards_err or (
                stage_b_no_template_count > 0 and stage_b_accepted_pool_count == 0 and stage_b_valid_clean_count == 0
            ):
                round_tool_statuses["whitebox_audit"] = "unavailable"
            elif (
                any_shard_err
                or any_shard_partial_timeout
                or any_tf_shard_zero_evidence
                or cg_unavail
                or stage_b_no_template_count > 0
                or fuzz_truncated_any
                or bool(locals().get("unresolved_post_seal_divergences"))
            ):
                round_tool_statuses["whitebox_audit"] = "truncated"
            elif not shards:
                round_tool_statuses["whitebox_audit"] = "no_targets"
            elif stage_b_accepted_pool_count == 0 and stage_b_valid_clean_count == 0 and (
                (
                    (
                        (stage_b_submitted_total > 0 and not had_clean_execution and approved_preserved_in_round == 0)
                        or (lang in ("terraform", "swift") and not shard_evidence["any_shard_has_evidence"] and not had_clean_execution and approved_preserved_in_round == 0)
                    )
                )
                or explicit_zero_cmds
            ):
                round_tool_statuses["whitebox_audit"] = "no_valid_probes"
            else:
                round_tool_statuses["whitebox_audit"] = "executed"

        wb_status_now = round_tool_statuses.get("whitebox_audit")
        round_counted = bool(
            wb_status_now in _EXECUTED_OR_PARTIAL_TOOL_STATUSES
            and not oracle_globally_broken
            and not challenger_failed
        )
        if round_counted:
            ledger["rounds_run"] = round_no
            ledger["discovery_rounds_run"] = round_no
        ledger["tool_statuses"] = dict(round_tool_statuses)
        eff_disc_rounds = int(ledger.get("discovery_rounds_run", ledger.get("rounds_run", 0)) or 0)
        round_completeness = _compute_tool_completeness(cfg, round_tool_statuses, eff_disc_rounds)
        ledger["completeness"] = round_completeness
        ledger.pop("active_discovery", None)
        if round_counted and eff_disc_rounds >= resolve_effective_max_rounds(cfg, plan, ledger):
            ledger["discovery_sealed"] = True
        if round_counted:
            if shards and cap_fingerprints_now:
                buggy_caps_this_round = {
                    str(e.get("capability") or "")
                    for e in new_entries
                    if isinstance(e, dict) and e.get("capability")
                }
                all_round_bug_aliases: set[str] = set(stage_b_proven_bug_aliases) | set(suspected_preservation_aliases)
                for entry in new_entries:
                    esym = entry.get("target_symbol")
                    if isinstance(esym, str) and esym:
                        all_round_bug_aliases.update(_canonical_symbol_aliases(esym, lang))
                audit_state_out = dict(ledger.get("capability_audit_state") or {})
                for b_cid in buggy_caps_this_round:
                    audit_state_out.pop(b_cid, None)
                for ex_cid in list(audit_state_out.keys()):
                    prev_ent = audit_state_out.get(ex_cid)
                    if not isinstance(prev_ent, dict) or prev_ent.get("fingerprint") != cap_fingerprints_now.get(ex_cid):
                        audit_state_out.pop(ex_cid, None)
                for s_rec in shards:
                    sid_a = int(s_rec["shard_id"])
                    st_s = shard_states.get(sid_a)
                    if not isinstance(st_s, dict):
                        continue
                    s_caps = [c for c in (st_s.get("capabilities") or ()) if isinstance(c, str) and c]
                    if not s_caps:
                        continue
                    if st_s.get("error") is not None:
                        for scid in s_caps:
                            audit_state_out.pop(scid, None)
                        continue
                    rt_execs = st_s.get("runtime_command_executions") or []
                    ran_explicit_rt = any(
                        isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in rt_execs
                    )
                    shard_cov_syms: set[str] = set(verifier_clean_syms_by_shard.get(sid_a, set()))
                    if ran_explicit_rt:
                        shard_cov_syms |= set(self_reported_clean_syms_by_shard.get(sid_a, set()))
                    shard_cov_aliases: set[str] = set()
                    for c_sym in shard_cov_syms:
                        c_als = _canonical_symbol_aliases(c_sym, lang)
                        if c_sym not in flagged and not (c_als & all_round_bug_aliases):
                            shard_cov_aliases.update(c_als)
                    for scid in s_caps:
                        if scid in buggy_caps_this_round:
                            audit_state_out.pop(scid, None)
                            continue
                        req_cones = cap_required_cones_now.get(scid) or []
                        if any(bool(cone_als & (all_round_bug_aliases | impaired_only_aliases)) for (_ck, cone_als) in req_cones):
                            audit_state_out.pop(scid, None)
                            continue
                        if (
                            scid in cap_fingerprints_now
                            and req_cones
                            and all(bool(cone_als & shard_cov_aliases) for (_ck, cone_als) in req_cones)
                        ):
                            audit_state_out[scid] = {
                                "fingerprint": cap_fingerprints_now[scid],
                                "last_audited_round": int(round_no),
                                "verified_clean": True,
                                "verified_cones": sorted(ck for ck, _ in req_cones),
                            }
                ledger["capability_audit_state"] = audit_state_out
        round_summary = {
            "round": round_no,
            **({} if round_counted else {"counted": False}),
            "tool_statuses": dict(round_tool_statuses),
            "completeness": round_completeness,
            "language": lang,
            "candidate": candidate_id,
            "surface_counts": surface_diff["counts"],
            "proposals": total_proposals,
            "accepted": len(new_entries),
            "vetoed": vetoed_in_round,
            "rejected_statuses": rejected_statuses,
            **(
                {"unresolved_post_seal_divergences": locals()["unresolved_post_seal_divergences"]}
                if locals().get("unresolved_post_seal_divergences")
                else {}
            ),
            "hardcoding_alerts": len(hardcoding_alerts),
            "verifier_workers": eff_workers,
            "ratchet_batch_used": ratchet_check.get("batch_used", False),
            **({"stage_b_attempts": stage_b_attempts} if stage_b_attempts else {}),
            **({"stage_b_shards": stage_b_shards_count} if stage_b_attempts else {}),
            **({"stage_b_shard_summaries": stage_b_shard_summaries} if stage_b_shard_summaries else {}),
            **({"stage_b_deferred_capabilities": deferred_caps_in_round} if deferred_caps_in_round else {}),
            **({"stage_b_rate_limit_backoffs": rate_limit_backoffs} if rate_limit_backoffs else {}),
            **({"stage_b_retried": True} if stage_b_retried else {}),
            **({"stage_b_command_executions": stage_b_cmd_counts} if stage_b_cmd_counts else {}),
            **({"stage_b_first_attempt_rejected": stage_b_first_rejected} if stage_b_first_rejected else {}),
            **({"withdrawn_clean_symbols": sorted(withdrawn)} if withdrawn else {}),
            **({"stage_b_probed_targets": sorted(round_probed_targets)} if round_probed_targets else {}),
            **({"stage_b_probed_file_hashes": round_probed_file_hashes} if round_probed_file_hashes else {}),
            **({"stage_b_probed_file_paths": round_probed_file_paths} if round_probed_file_paths else {}),
            **({"stage_b_probed_cone_hashes": round_probed_cone_hashes} if round_probed_cone_hashes else {}),
            **({"stage_b_probed_pkg_hashes": round_probed_pkg_hashes} if round_probed_pkg_hashes else {}),
            **({"unverified_review_signals": review_signals} if review_signals else {}),
            **(
                {"dropped_review_signal_reasons": dict(sorted(dropped_review_signal_reasons.items()))}
                if dropped_review_signal_reasons
                else {}
            ),
            **({"hotspot_coverage": hotspot_cov_telemetry} if hotspot_cov_telemetry else {}),
            **({"codegraph_alignment": cg_telemetry} if cg_telemetry is not None else {}),
            **({"deduped_llm_proposals": deduped_llm_proposals} if deduped_llm_proposals else {}),
            **({"original_error_types": sorted(original_error_types)} if original_error_types else {}),
            **({"oracle_unavailable": True} if oracle_globally_broken else {}),
            **({"challenger_unavailable": True} if challenger_failed else {}),
            **({"challenger_error": challenger_error} if challenger_error else {}),
            **(
                {"preserved_candidate_fixes": approved_preserved_in_round}
                if approved_preserved_in_round
                else {}
            ),
            **(
                {
                    "fuzzing_auto_disabled": True,
                    "fuzzing_auto_disabled_this_round": bool(locals().get("fuzz_downgraded_this_round")),
                    "fuzzing_auto_disabled_reason": str(ledger.get("fuzzing_auto_disabled_reason") or "provider_cybersecurity_policy"),
                    "fuzzing_auto_disabled_notice": str(ledger.get("fuzzing_auto_disabled_notice") or ""),
                }
                if ledger.get("fuzzing_auto_disabled")
                else {}
            ),
        }
        ledger["rounds"].append(round_summary)
        seal_info = _commit_ratchet_and_ledger(job_dir, ledger, staged_files)
        eff_max_rounds = resolve_effective_max_rounds(cfg, plan, ledger)

        hc_summary = [
            {"capability": h["capability"], "target_symbol": _sanitize_symbol(h["qualified"], language=lang)}
            for h in hardcoding_alerts[:10]
        ]
        err_extra = {
            "mode": "discovery",
            "tool_statuses": dict(round_tool_statuses),
            "completeness": round_completeness,
            "discovery_locked": bool(ledger.get("discovery_sealed", False)),
            **({"challenger_error": challenger_error} if challenger_error else {}),
            **({"fuzzing_auto_disabled_this_round": True} if locals().get("fuzz_downgraded_this_round") else {}),
            **({"codegraph_alignment": cg_telemetry} if cg_telemetry is not None else {}),
            **({"unverified_review_signals": review_signals} if review_signals else {}),
            **(
                {"dropped_review_signal_reasons": dict(sorted(dropped_review_signal_reasons.items()))}
                if dropped_review_signal_reasons
                else {}
            ),
            "effective_max_rounds": eff_max_rounds,
        }
        eff_r_passed = ratchet_check["passed"] + approved_preserved_in_round
        eff_rank_r_passed = ratchet_check["ordinary_passed"]
        if new_entries:
            open_items = [
                {
                    "id": e["id"],
                    "capability": e["capability"],
                    "target_symbol": e["target_symbol"],
                    "category": e["category"],
                    "error_types": e["error_types"],
                    **({"original_outcome": e["original_outcome"]} if e.get("original_outcome") else {}),
                    **({"candidate_outcome": e["candidate_outcome"]} if e.get("candidate_outcome") else {}),
                    **({"candidate_failure_site": e["candidate_failure_site"]} if e.get("candidate_failure_site") else {}),
                    **({"candidate_locations": e["candidate_locations"]} if e.get("candidate_locations") else {}),
                    **({"mismatch_axes": e["mismatch_axes"]} if e.get("mismatch_axes") else {}),
                }
                for e in new_entries
            ]
            return _round_result(
                "counterexamples_found",
                "new_counterexamples" if new_entries else "unresolved_counterexamples",
                rnd=round_no,
                r_total=len(ledger["ratchet"]),
                r_passed=eff_r_passed,
                ranking_r_passed=eff_rank_r_passed,
                new_cnt=len(new_entries),
                open_items=open_items,
                hc_alerts=hc_summary,
                vetoed_cnt=vetoed_in_round,
                veto_map=round_veto_reasons,
                seal=seal_info,
                surface_counts=surface_diff["counts"],
                trusted_candidate_sources=trusted_cand_sources,
                **err_extra,
            )

        if oracle_globally_broken:
            return _round_result(
                "oracle_unavailable",
                "original_oracle_import_error",
                rnd=round_no,
                r_total=len(ledger["ratchet"]),
                r_passed=eff_r_passed,
                ranking_r_passed=eff_rank_r_passed,
                hc_alerts=hc_summary,
                vetoed_cnt=vetoed_in_round,
                veto_map=round_veto_reasons,
                seal=seal_info,
                original_error_types=sorted(original_error_types),
                surface_counts=surface_diff["counts"],
                **err_extra,
            )

        if challenger_failed:
            return _round_result(
                "challenger_unavailable",
                challenger_error,
                rnd=round_no,
                r_total=len(ledger["ratchet"]),
                r_passed=eff_r_passed,
                ranking_r_passed=eff_rank_r_passed,
                hc_alerts=hc_summary,
                vetoed_cnt=vetoed_in_round,
                veto_map=round_veto_reasons,
                seal=seal_info,
                surface_counts=surface_diff["counts"],
                **err_extra,
            )

        if not round_counted:
            wb_st = round_tool_statuses.get("whitebox_audit")
            if rejected_statuses.get("no_pytest_template", 0) > 0 and wb_st == "unavailable":
                unavail_reason = "no_pytest_template"
            elif wb_st == "no_valid_probes":
                unavail_reason = "no_valid_probes"
            elif wb_st == "no_targets":
                unavail_reason = "no_applicable_targets"
            else:
                unavail_reason = challenger_error or "differential_tools_unavailable"
            return _round_result(
                "challenger_unavailable",
                unavail_reason,
                rnd=round_no,
                r_total=len(ledger["ratchet"]),
                r_passed=eff_r_passed,
                ranking_r_passed=eff_rank_r_passed,
                hc_alerts=hc_summary,
                vetoed_cnt=vetoed_in_round,
                veto_map=round_veto_reasons,
                seal=seal_info,
                surface_counts=surface_diff["counts"],
                **err_extra,
            )

        return _round_result(
            "converged",
            "no_counterexample_found" if round_completeness == "complete" else "partial_verification_only",
            rnd=round_no,
            r_total=len(ledger["ratchet"]),
            r_passed=eff_r_passed,
            ranking_r_passed=eff_rank_r_passed,
            hc_alerts=hc_summary,
            vetoed_cnt=vetoed_in_round,
            veto_map=round_veto_reasons,
            seal=seal_info,
            surface_counts=surface_diff["counts"],
            **err_extra,
        )
    finally:
        shutil.rmtree(scratch_base, ignore_errors=True)


# ---------------------------------------------------------------------------
# Gate 6: Zero-Leakage Sanitized Feedback, Acceptance Gap & Delivery Reporting
# ---------------------------------------------------------------------------

_VALID_NON_PY_SYMBOL_RE = re.compile(r"^[A-Za-z0-9_./:-]{1,160}\Z")
_VALID_CANDIDATE_LOC_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_./-]{0,160}:(\d{1,6})(?:-(\d{1,6}))?\Z")
_EXCLUDED_CANDIDATE_LOC_PARTS = frozenset({
    ".git",
    ".nanolize",
    ".nanolize-rewrite",
    ".nanolize_diff_probe",
    ".nanolize_diff_ratchet",
    ".nanolize_diff_harness",
    ".nanolize_diff_target",
    "__pycache__",
    ".pytest_cache",
    "build",
    "dist",
    "coverage",
    "out",
    "env",
    "venv",
    ".venv",
    "target",
    "vendor",
    ".next",
    "node_modules",
    "test",
    "tests",
    "__tests__",
    "spec",
    "specs",
    "example",
    "examples",
    "bench",
    "benchmark",
    "benchmarks",
    "fuzz",
    "ossfuzz",
    "testdata",
    "fixtures",
})
_EXCLUDED_CANDIDATE_LOC_FILES = frozenset({
    "ref_oracle.py",
    "ref_oracle.mjs",
    "ref_oracle.hpp",
    "nanolize_ref_oracle_test.go",
    "NanolizeRefOracle.swift",
    "Package.swift",
    "conftest.py",
    "setup.py",
})
_CANDIDATE_SOURCE_EXTS_BY_LANG: dict[str, frozenset[str]] = {
    "python": frozenset({".py", ".c", ".cc", ".cpp", ".cxx", ".cu", ".h", ".hpp", ".hh", ".hxx", ".cuh"}),
    "node": frozenset({".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".mts", ".cts"}),
    "go": frozenset({".go"}),
    "rust": frozenset({".rs"}),
    "cpp": frozenset({".c", ".cc", ".cpp", ".cxx", ".cu", ".h", ".hpp", ".hh", ".hxx", ".cuh"}),
    "swift": frozenset({".swift"}),
    "terraform": frozenset({".tf", ".tofu", ".json"}),
}
_ALL_CANDIDATE_SOURCE_EXTS = frozenset().union(*_CANDIDATE_SOURCE_EXTS_BY_LANG.values())

# Structured runtime stack-unwinder frame patterns (strictly line-anchored, language-dispatched, and excluding message lines).
_PY_TRACE_LOC_RE = re.compile(
    r'(?:^\s*File "([^"\n]+\.py)", line (\d{1,6}), in \S+\s*$'
    r'|^([A-Za-z0-9_./\\:%+@-]+\.py):(\d{1,6}): (?:in \S+|[A-Z][A-Za-z0-9_.]*)\s*$)',
    re.M,
)
_NODE_STACK_FRAME_RE = re.compile(
    r"^\s*at\s+[^\n]*?(?:file://)?([A-Za-z0-9_./\\:%+@-]+\.(?:js|mjs|cjs|ts|tsx|jsx|mts|cts)):(\d{1,6}):\d{1,6}\)?\s*$",
    re.M,
)
_RUST_PANIC_HEADER_RE = re.compile(
    r"^\s*thread\s+'[^'\n]*'(?:\s+\([^)\n]+\))?\s+panicked\s+at\s+([A-Za-z0-9_./\\:%+@-]+\.rs):(\d{1,6}):\d{1,6}:?\s*$",
    re.M,
)
_RUST_BACKTRACE_FRAME_RE = re.compile(
    r"^\s*at\s+([A-Za-z0-9_./\\:%+@-]+\.rs):(\d{1,6})(?::\d{1,6})?\s*$",
    re.M,
)
_GO_GOROUTINE_FRAME_RE = re.compile(
    r"^\t([A-Za-z0-9_./\\:%+@-]+\.go):(\d{1,6})(?:\s+\+0x[0-9a-fA-F]+)?\s*$",
    re.M,
)
_CPP_SANITIZER_FRAME_RE = re.compile(
    r"^\s*#\d+\s+0x[0-9a-fA-F]+\s+in\s+[^\n]+?\s+([A-Za-z0-9_./\\:%+@-]+\.(?:c|cc|cpp|cxx|h|hpp|hh|hxx|cu|cuh)):(\d{1,6})(?::\d{1,6})?\s*$",
    re.M,
)
_SWIFT_PRIMARY_DIAG_RE = re.compile(
    r"^\s*(?:at\s+)?([A-Za-z0-9_./\\:%+@-]+\.swift):(\d{1,6})(?::\d{1,6})?:\s*(?:error|note:\s*[^\n]*declared)",
    re.M,
)
_SWIFT_BACKTRACE_FRAME_RE = re.compile(
    r"^\s*\d+\s+(?:\[[A-Za-z_]+\]\s+)*(?:0x[0-9a-fA-F]+\s+)?[^\n]+?\s+at\s+([A-Za-z0-9_./\\:%+@-]+\.swift):(\d{1,6})(?::\d{1,6})?\s*$",
    re.M,
)
_SWIFT_FILE_LINE_RE = re.compile(
    r"\bfile\s+([A-Za-z0-9_./\\:%+@-]+\.swift),\s+line\s+(\d{1,6})\b",
)
_SWIFT_DIAG_FRAME_RE = re.compile(
    r"^\s*(?:at\s+)?([A-Za-z0-9_./\\:%+@-]+\.swift):(\d{1,6})(?::\d{1,6})?(?::|\s|$)",
    re.M,
)
_STRUCTURED_NONPY_FRAME_RES = (
    _NODE_STACK_FRAME_RE,
    _RUST_PANIC_HEADER_RE,
    _RUST_BACKTRACE_FRAME_RE,
    _GO_GOROUTINE_FRAME_RE,
    _CPP_SANITIZER_FRAME_RE,
    _SWIFT_PRIMARY_DIAG_RE,
    _SWIFT_BACKTRACE_FRAME_RE,
    _SWIFT_FILE_LINE_RE,
    _SWIFT_DIAG_FRAME_RE,
)
_NONPY_FRAME_RES_BY_LANG: dict[str, tuple[re.Pattern[str], ...]] = {
    "python": (_CPP_SANITIZER_FRAME_RE,),
    "node": (_NODE_STACK_FRAME_RE,),
    "rust": (_RUST_PANIC_HEADER_RE, _RUST_BACKTRACE_FRAME_RE),
    "go": (_GO_GOROUTINE_FRAME_RE,),
    "cpp": (_CPP_SANITIZER_FRAME_RE,),
    "swift": (_SWIFT_PRIMARY_DIAG_RE, _SWIFT_BACKTRACE_FRAME_RE, _SWIFT_FILE_LINE_RE, _SWIFT_DIAG_FRAME_RE),
}

ALLOWED_MISMATCH_AXES = frozenset({
    "missing_public_module",
    "missing_public_symbol",
    "narrowed_callable_signature",
    "unexpected_exception_raised",
    "expected_exception_not_raised",
    "exception_type_mismatch",
    "return_metadata_or_type_mismatch",
    "return_container_structure_mismatch",
    "return_value_mismatch",
    "inplace_mutation_mismatch",
    "observable_state_mismatch",
    "runtime_crash_or_panic",
})


def _is_allowed_candidate_relpath(rel_posix: str) -> bool:
    if not isinstance(rel_posix, str) or not rel_posix or ".." in rel_posix or rel_posix.startswith("/"):
        return False
    p = PurePosixPath(rel_posix)
    if not p.parts:
        return False
    for part in p.parts:
        if not part or part.startswith(".") or part.lower() in _EXCLUDED_CANDIDATE_LOC_PARTS:
            return False
    bname = p.name.lower()
    if (
        bname in _EXCLUDED_CANDIDATE_LOC_FILES
        or bname.startswith(("test_", "diff_", ".nanolize", "_ro_"))
        or bname.endswith((
            "_test.py", "_test.go", "_test.rs", "_test.c", "_test.cc", "_test.cpp", ".d.ts",
            ".tftest.hcl", ".tftest.json", ".tofutest.hcl", ".tofutest.json",
            ".tfmock.hcl", ".tfmock.json", ".tofumock.hcl", ".tofumock.json",
        ))
        or (bname.endswith(".json") and not bname.endswith((".tf.json", ".tofu.json")))
        or bool(re.search(r"\.(?:test|spec)\.[a-z0-9]+\Z", bname))
    ):
        return False
    return True


def _resolve_nonsymlink_under(root: Path, rel_posix: str) -> Path | None:
    """Resolve ``rel_posix`` under ``root``, rejecting symlinks at ``root`` or ANY intermediate/leaf segment."""
    if not _is_allowed_candidate_relpath(rel_posix):
        return None
    root_p = Path(root)
    try:
        if root_p.is_symlink() or not root_p.is_dir():
            return None
        cur = root_p
        for part in PurePosixPath(rel_posix).parts:
            if not part or part in (".", ".."):
                return None
            cur = cur / part
            if cur.is_symlink():
                return None
        if not cur.is_file() or cur.is_symlink():
            return None
        if not cur.resolve().is_relative_to(root_p.resolve()):
            return None
        return cur
    except OSError:
        return None


_PY_REPR_LOC_LINE_RE = re.compile(
    r"^([A-Za-z0-9_./\\:%+@-]+\.py):(\d{1,6}): (?:in \S+|[A-Z][A-Za-z0-9_.]*)\s*$"
)


def _extract_junit_failure_tracebacks(junit_path: Path) -> str:
    """Extract only structured unwinder frame header lines from JUnit XML ``<failure>`` / ``<error>``
    elements, excluding ``message=...`` attributes, ``E   `` exception message lines, 4-space indented
    source-code context lines, and ``<system-out>`` / ``<system-err>``."""
    if not junit_path.is_file():
        return ""
    try:
        root = ET.parse(junit_path).getroot()
    except (ET.ParseError, OSError):
        return ""
    frame_lines: list[str] = []
    for elem in root.iter():
        if elem.tag in ("failure", "error"):
            raw_msg = elem.attrib.get("message") or ""
            msg_spoofs = {m_ln.strip() for m_ln in raw_msg.splitlines() if m_ln.strip()}
            body = elem.text or ""
            in_native_exc_msg = False
            for ln in body.splitlines():
                if ln.startswith((
                    "Traceback (most recent",
                    "During handling of the above",
                    "The above exception was",
                )):
                    in_native_exc_msg = False
                    continue
                if ln.startswith(("E   ", ">   ", "    ", "\t")):
                    continue
                s_ln = ln.strip()
                if not s_ln or s_ln in msg_spoofs:
                    continue
                if ln.startswith('  File "'):
                    if not in_native_exc_msg:
                        frame_lines.append(ln)
                    continue
                if not ln[:1].isspace():
                    if _PY_REPR_LOC_LINE_RE.match(ln):
                        frame_lines.append(ln)
                    elif re.match(r"^[A-Za-z_][A-Za-z0-9_.]*:", ln):
                        in_native_exc_msg = True
    return "\n".join(frame_lines)


def _normalize_plan_rel(raw_f: object) -> str:
    if not isinstance(raw_f, str):
        return ""
    s = raw_f.strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    if not s or s.startswith("/") or ".." in PurePosixPath(s).parts:
        return ""
    return PurePosixPath(s).as_posix()


def _verifier_readonly_files(plan: dict | None, job_dir: Path | None = None) -> set[str]:
    """Return verifier-owned read-only files (``carried_paths`` + sealed ``rewrite-state.json`` ``protected_files``).

    Authors are forbidden to edit these files, so differential discovery keeps them in the contract
    and ``codegraph`` symbol index for import/call-cone resolution, while excluding them as direct
    differential challenge entrypoints or Stage B capability shards. Fails open (returns empty set)
    if every retained source file in ``plan`` would be excluded.
    """
    readonly: set[str] = set()
    if isinstance(plan, dict):
        from . import capabilities

        for rel in capabilities.carried_paths(plan, measured=True):
            nf = _normalize_plan_rel(rel)
            if nf:
                readonly.add(nf)
        for rel in (plan.get("_verifier_readonly_files") or ()):
            nf = _normalize_plan_rel(rel)
            if nf:
                readonly.add(nf)
    if job_dir is not None:
        from . import source_reference

        try:
            seal = source_reference.sealed(job_dir)
        except Exception:
            seal = None
        if isinstance(seal, dict):
            for key in ("protected_files", "frozen_test_modules"):
                for rel in (seal.get(key) or ()):
                    nf = _normalize_plan_rel(rel)
                    if nf:
                        readonly.add(nf)
    if not readonly:
        return set()
    exact_retained = _plan_exact_retained_sources(plan)
    source_retained = {
        f for f in exact_retained if PurePosixPath(f).suffix.lower() in _ALL_CANDIDATE_SOURCE_EXTS
    }
    if source_retained and not (source_retained - readonly):
        return set()
    return readonly


def _verifier_readonly_capabilities(plan: dict | None, readonly_files: set[str] | None = None) -> set[str]:
    """Return capability IDs whose source files are 100% verifier-carried / read-only."""
    if not isinstance(plan, dict):
        return set()
    ro = readonly_files if readonly_files is not None else _verifier_readonly_files(plan)
    if not ro:
        return set()
    from . import capabilities

    ro_caps: set[str] = set(capabilities.wholly_carried(plan))
    for cap in (plan.get("capabilities") or ()):
        if not isinstance(cap, dict):
            continue
        cid = cap.get("id")
        if not isinstance(cid, str) or not cid:
            continue
        cfiles = [
            nf
            for nf in (_normalize_plan_rel(f) for f in (cap.get("files") or ()))
            if nf and PurePosixPath(nf).suffix.lower() in _ALL_CANDIDATE_SOURCE_EXTS
        ]
        if cfiles and all(f in ro for f in cfiles):
            ro_caps.add(cid)
    return ro_caps


def _is_surface_item_readonly(item: dict, readonly_files: set[str], *, language: str = "python") -> bool:
    """Return True iff a ``surface_diff`` hotspot item resides inside ``readonly_files``."""
    if not readonly_files or not isinstance(item, dict):
        return False
    explicit_paths = [
        _normalize_plan_rel(str(item.get(k) or ""))
        for k in ("_cand_path", "path", "relpath")
        if item.get(k)
    ]
    explicit_paths = [p for p in explicit_paths if p]
    if explicit_paths:
        return all(p in readonly_files for p in explicit_paths)
    mod = str(item.get("module") or "").strip()
    if not mod:
        return False
    norm_mod = _normalize_plan_rel(mod)
    if norm_mod and norm_mod in readonly_files:
        return True
    if language == "python" and "/" not in mod:
        as_rel = mod.replace(".", "/")
        py_file = f"{as_rel}.py"
        init_file = f"{as_rel}/__init__.py"
        if py_file in readonly_files or init_file in readonly_files:
            return True
    return False


def _plan_exact_retained_sources(plan: dict | None) -> set[str]:
    """Return the exact frozen retained file set from ``plan`` (never directory-prefix wildcards).

    Includes ``selection.retained_files`` (which carries both kept capability files and protected
    shared files from ``capabilities.py``) plus kept capability files, minus files owned solely by
    removed capabilities unless explicitly listed in ``selection.retained_files``. Returns an empty
    set when ``plan`` is missing or declares no retained files (fail-closed).
    """
    if not isinstance(plan, dict):
        return set()
    from . import differential_adapters

    sel = plan.get("selection")
    sel_retained_raw = sel.get("retained_files") if isinstance(sel, dict) else None
    sel_retained = {
        nf for nf in (_normalize_plan_rel(f) for f in (sel_retained_raw or ())) if nf
    }
    kept_cap = {
        nf for nf in (_normalize_plan_rel(f) for f in differential_adapters._plan_kept_files(plan)) if nf
    }
    removed_cap = {
        nf for nf in (_normalize_plan_rel(f) for f in differential_adapters._plan_removed_files(plan)) if nf
    }
    explicit_cand = {
        nf for nf in (_normalize_plan_rel(f) for f in (plan.get("candidate_files") or ())) if nf
    }
    if sel_retained:
        return (sel_retained | kept_cap | explicit_cand) - (removed_cap - sel_retained)
    return (kept_cap | explicit_cand) - removed_cap


def _is_plan_retained_relpath(rel_posix: str, plan: dict | None) -> bool:
    """Return True iff ``rel_posix`` is explicitly present in the frozen plan's retained file list."""
    exact = _plan_exact_retained_sources(plan)
    return bool(exact) and (rel_posix in exact)


def build_trusted_candidate_source_index(
    candidate_root: Path,
    plan: dict | None = None,
    language: str = "auto",
) -> dict[str, int]:
    """Build an allowlisted ``{rel_posix: line_count}`` index bound strictly to ``plan``'s retained files."""
    cand_p = Path(candidate_root)
    try:
        if cand_p.is_symlink() or not cand_p.is_dir():
            return {}
    except OSError:
        return {}
    exact_retained = _plan_exact_retained_sources(plan)
    if not exact_retained:
        return {}
    allowed_exts = _CANDIDATE_SOURCE_EXTS_BY_LANG.get(language, _ALL_CANDIDATE_SOURCE_EXTS)
    index: dict[str, int] = {}
    for rel_posix in sorted(exact_retained):
        if PurePosixPath(rel_posix).suffix.lower() not in allowed_exts:
            continue
        if not _is_allowed_candidate_relpath(rel_posix):
            continue
        verified_f = _resolve_nonsymlink_under(cand_p, rel_posix)
        if verified_f is None:
            continue
        try:
            max_ln = len(verified_f.read_text(encoding="utf-8", errors="replace").splitlines())
        except OSError:
            continue
        if max_ln >= 1:
            index[rel_posix] = max_ln
    return index


def _sanitize_candidate_location(raw_loc: object) -> str:
    """Validate ``rel_path:line`` or ``rel_path:start-end`` strictly so zero literals can ever leak."""
    if not isinstance(raw_loc, str):
        return ""
    val = raw_loc.strip()
    m = _VALID_CANDIDATE_LOC_RE.fullmatch(val)
    if not m:
        return ""
    rel_part = val.rsplit(":", 1)[0]
    if not _is_allowed_candidate_relpath(rel_part):
        return ""
    s_ln = int(m.group(1))
    if s_ln < 1:
        return ""
    if m.group(2) is not None:
        e_ln = int(m.group(2))
        if e_ln < s_ln:
            return ""
        return f"{rel_part}:{s_ln}" if e_ln == s_ln else f"{rel_part}:{s_ln}-{e_ln}"
    return f"{rel_part}:{s_ln}"


def _validate_candidate_location_against_index(
    raw_loc: object,
    source_index: dict[str, int] | None = None,
    *,
    plan: dict | None = None,
    require_index: bool = False,
) -> str:
    """Sanitize ``raw_loc`` and verify path ownership & line bounds against ``source_index`` and ``plan``."""
    if require_index and not source_index:
        return ""
    cl = _sanitize_candidate_location(raw_loc)
    if not cl:
        return ""
    rel_part, span_part = cl.rsplit(":", 1)
    if plan is not None and not _is_plan_retained_relpath(rel_part, plan):
        return ""
    if "-" in span_part:
        s_str, e_str = span_part.split("-", 1)
        s_ln, e_ln = int(s_str), int(e_str)
    else:
        s_ln = e_ln = int(span_part)
    if source_index is not None:
        max_ln = source_index.get(rel_part)
        if max_ln is None or s_ln < 1 or e_ln > max_ln:
            return ""
    return cl


def extract_candidate_locations_from_output(
    tree_root: Path,
    copy_root: Path | None,
    raw_text: str,
    *,
    plan: dict | None = None,
    language: str = "auto",
    source_index: dict[str, int] | None = None,
) -> list[str]:
    """Extract up to 3 innermost ``rel_path:line`` stack frames verified against ``tree_root``'s source index."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return []
    tree_p = Path(tree_root)
    try:
        if tree_p.is_symlink() or not tree_p.is_dir():
            return []
    except OSError:
        return []
    trusted_idx = (
        source_index
        if source_index is not None
        else build_trusted_candidate_source_index(tree_p, plan=plan, language=language)
    )
    if not trusted_idx:
        return []

    abs_bases: list[Path] = []
    if copy_root is not None:
        cp = Path(copy_root)
        try:
            if cp.is_dir():
                for b in (Path(os.path.abspath(cp)), cp.resolve()):
                    if b not in abs_bases:
                        abs_bases.append(b)
        except OSError:
            pass
    for b in (Path(os.path.abspath(tree_p)), tree_p.resolve()):
        if b not in abs_bases:
            abs_bases.append(b)

    def _resolve_and_verify(raw_p: str, raw_ln: str) -> str:
        try:
            ln = int(raw_ln)
        except (TypeError, ValueError):
            return ""
        if ln < 1:
            return ""
        cleaned = raw_p.strip()
        if cleaned.startswith("file://"):
            cleaned = cleaned[len("file://") :]
        import urllib.parse

        cleaned = urllib.parse.unquote(cleaned)
        if not cleaned or "\x00" in cleaned:
            return ""
        cleaned_posix = cleaned.replace("\\", "/")
        rel_posix = ""
        if cleaned_posix.startswith("/"):
            lex_abs = Path(os.path.normpath(cleaned_posix))
            for base_p in abs_bases:
                if lex_abs.is_relative_to(base_p):
                    cand_rel = lex_abs.relative_to(base_p).as_posix()
                    if cand_rel.startswith(".nanolize_diff_probe/"):
                        return ""
                    rel_posix = cand_rel
                    break
        else:
            while cleaned_posix.startswith("./"):
                cleaned_posix = cleaned_posix[2:]
            norm_rel = PurePosixPath(os.path.normpath(cleaned_posix).replace("\\", "/")).as_posix()
            if norm_rel in ("", ".") or norm_rel.startswith(("../", "/", ".nanolize_diff_probe/")):
                return ""
            rel_posix = norm_rel
        if not rel_posix or rel_posix not in trusted_idx:
            if rel_posix and language == "swift":
                # Resolve Swift `#fileID` (`<Module>/<File>.swift`) against unique suffix in `trusted_idx`.
                sw_leaf = PurePosixPath(rel_posix).name
                sw_parts = PurePosixPath(rel_posix).parts
                suffix_hits = [
                    k for k in trusted_idx
                    if k.endswith("/" + rel_posix)
                    or (len(sw_parts) == 2 and k.startswith(f"Sources/{sw_parts[0]}/") and k.endswith("/" + sw_leaf))
                ]
                if len(suffix_hits) == 1:
                    rel_posix = suffix_hits[0]
                else:
                    return ""
            else:
                return ""
        cand_fp = _resolve_nonsymlink_under(tree_p, rel_posix)
        if cand_fp is None:
            return ""
        if rel_posix.endswith(".rs"):
            from . import differential_adapters
            if differential_adapters.is_rust_test_line(cand_fp, ln):
                return ""
        return _validate_candidate_location_against_index(f"{rel_posix}:{ln}", trusted_idx, plan=plan)

    ordered: list[str] = []
    if language in ("python", "auto"):
        # Python tracebacks and pytest ReprFileLocation print outermost-to-innermost; reverse so innermost frame leads.
        py_matches = [
            _resolve_and_verify(m.group(1) or m.group(3), m.group(2) or m.group(4))
            for m in _PY_TRACE_LOC_RE.finditer(raw_text)
        ]
        for loc in reversed(py_matches):
            if loc and loc not in ordered:
                ordered.append(loc)
                if len(ordered) >= 3:
                    return ordered
    for frame_re in _NONPY_FRAME_RES_BY_LANG.get(language, _STRUCTURED_NONPY_FRAME_RES):
        for m in frame_re.finditer(raw_text):
            loc = _resolve_and_verify(m.group(1), m.group(2))
            if loc and loc not in ordered:
                ordered.append(loc)
                if len(ordered) >= 3:
                    return ordered
    return ordered[:3]


def _find_python_symbol_span_in_file(py_file: Path, symbol_parts: list[str]) -> tuple[int, int] | None:
    if not py_file.is_file():
        return None
    try:
        src = py_file.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
    except (OSError, SyntaxError, ValueError):
        return None
    total_lines = len(src.splitlines())
    if total_lines <= 0:
        return None

    def _node_span(n: ast.AST) -> tuple[int, int]:
        s = max(1, min(total_lines, int(getattr(n, "lineno", 1))))
        e = max(s, min(total_lines, int(getattr(n, "end_lineno", s))))
        return s, e

    if len(symbol_parts) >= 2:
        cls_name, meth_name = symbol_parts[-2], symbol_parts[-1]
        for stmt in tree.body:
            if isinstance(stmt, ast.ClassDef) and stmt.name == cls_name:
                for item in stmt.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == meth_name:
                        return _node_span(item)
                return _node_span(stmt)
    if symbol_parts:
        leaf = symbol_parts[-1]
        for stmt in tree.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and stmt.name == leaf:
                return _node_span(stmt)
    return None


def resolve_candidate_symbol_locations(
    candidate_root: Path,
    target_symbol: str,
    *,
    language: str = "python",
    surface_path_map: dict[str, str] | None = None,
    plan: dict | None = None,
    source_index: dict[str, int] | None = None,
) -> list[str]:
    """Resolve ``target_symbol`` to its verified ``rel_path:start-end`` span in ``candidate_root``."""
    from . import differential_adapters

    cand_root = Path(candidate_root)
    try:
        if cand_root.is_symlink() or not cand_root.is_dir():
            return []
    except OSError:
        return []
    sym = _sanitize_symbol(target_symbol, language=language)
    if not sym:
        return []
    trusted_idx = (
        source_index
        if source_index is not None
        else build_trusted_candidate_source_index(cand_root, plan=plan, language=language)
    )
    if not trusted_idx:
        return []
    rel = _resolve_symbol_candidate_relpath(
        sym, cand_root, language=language, surface_path_map=surface_path_map or {}
    )

    if language == "python":
        parts = [p for p in sym.split(".") if p]
        py_candidates: list[str] = []
        if rel:
            if rel in trusted_idx and rel.endswith(".py"):
                py_candidates.append(rel)
                parent_pref = PurePosixPath(rel).parent.as_posix()
                dir_pref = "" if parent_pref == "." else (parent_pref + "/")
                for s_rel in sorted(trusted_idx):
                    if s_rel.endswith(".py") and s_rel.startswith(dir_pref) and s_rel not in py_candidates:
                        py_candidates.append(s_rel)
            else:
                dir_pref = rel.rstrip("/") + "/"
                for s_rel in sorted(trusted_idx):
                    if s_rel.endswith(".py") and s_rel.startswith(dir_pref) and s_rel not in py_candidates:
                        py_candidates.append(s_rel)
        if not py_candidates and parts:
            for pkg_pref in (f"{parts[0]}/", f"src/{parts[0]}/"):
                for s_rel in sorted(trusted_idx):
                    if s_rel.endswith(".py") and s_rel.startswith(pkg_pref) and s_rel not in py_candidates:
                        py_candidates.append(s_rel)
        for py_rel in py_candidates[:24]:
            target_f = _resolve_nonsymlink_under(cand_root, py_rel)
            if target_f is None:
                continue
            sp = _find_python_symbol_span_in_file(target_f, parts)
            if sp is not None:
                loc = _validate_candidate_location_against_index(
                    f"{py_rel}:{sp[0]}-{sp[1]}", trusted_idx, plan=plan
                )
                if loc:
                    return [loc]
        if rel and rel in trusted_idx:
            loc = _validate_candidate_location_against_index(f"{rel}:1", trusted_idx, plan=plan)
            return [loc] if loc else []
        return []

    # Non-Python languages (Node/TS, Go, Rust, C/C++)
    ext_map = {
        "node": (".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs", ".jsx"),
        "go": (".go",),
        "rust": (".rs",),
        "cpp": (".c", ".cc", ".cpp", ".cxx", ".cu", ".h", ".hpp", ".hh", ".hxx", ".cuh"),
        "swift": (".swift",),
        "terraform": (".tf", ".tf.json", ".tofu", ".tofu.json"),
    }
    exts = ext_map.get(language, ())
    sym_tail = sym
    if language == "node" and ":" in sym:
        file_hint, sym_tail = sym.split(":", 1)
        if not rel and file_hint in trusted_idx:
            rel = file_hint
    elif language in ("rust", "cpp") and "::" in sym:
        parts_cc = [p for p in sym.split("::") if p and p != "crate"]
        if parts_cc and parts_cc[0] in trusted_idx:
            rel = rel or parts_cc[0]
            parts_cc = parts_cc[1:]
        sym_tail = "::".join(parts_cc[-2:]) if len(parts_cc) >= 2 else (parts_cc[-1] if parts_cc else sym)
    elif language == "go" and "." in sym:
        parts_go = [p for p in sym.split(".") if p]
        sym_tail = ".".join(parts_go[-2:]) if len(parts_go) >= 3 else parts_go[-1]
    elif language == "swift":
        sym_base = sym.split("(", 1)[0]
        if ":" in sym_base:
            f_hint_sw, sym_base = sym_base.split(":", 1)
            if not rel and f_hint_sw in trusted_idx:
                rel = f_hint_sw
        parts_sw = [p for p in sym_base.split(".") if p]
        sym_tail = ".".join(parts_sw[-2:]) if len(parts_sw) >= 2 else (parts_sw[-1] if parts_sw else sym_base)
    elif language == "terraform":
        tf_mod_dir: str | None = "."
        if ":" in sym:
            f_hint_tf, sym_tail = sym.split(":", 1)
            if f_hint_tf in trusted_idx:
                rel = f_hint_tf
                tf_mod_dir = None
            else:
                tf_mod_dir = f_hint_tf.strip("/") or "."
        elif rel and rel in trusted_idx:
            tf_mod_dir = None

    file_candidates: list[str] = []
    if language == "terraform":
        if rel and rel in trusted_idx:
            file_candidates.append(rel)
            rel_parent = PurePosixPath(rel).parent.as_posix()
            for s_rel in sorted(trusted_idx):
                if s_rel.lower().endswith(exts) and PurePosixPath(s_rel).parent.as_posix() == rel_parent and s_rel not in file_candidates:
                    file_candidates.append(s_rel)
        elif tf_mod_dir is not None:
            for s_rel in sorted(trusted_idx):
                s_parent = PurePosixPath(s_rel).parent.as_posix()
                eff_parent = "." if s_parent in ("", ".") else s_parent
                if s_rel.lower().endswith(exts) and eff_parent == tf_mod_dir:
                    file_candidates.append(s_rel)
    else:
        if rel:
            if rel in trusted_idx:
                file_candidates.append(rel)
            else:
                dir_pref = rel.rstrip("/") + "/"
                for s_rel in sorted(trusted_idx):
                    if s_rel.startswith(dir_pref) and s_rel.lower().endswith(exts):
                        file_candidates.append(s_rel)
        for sub_rel in sorted(trusted_idx):
            if sub_rel.lower().endswith(exts) and sub_rel not in file_candidates:
                file_candidates.append(sub_rel)

    tail_trials = [sym_tail]
    if language == "swift" and "." in sym_tail and len([p for p in sym.split("(", 1)[0].split(":")[-1].split(".") if p]) == 2:
        # 2-part `Module.freeFunc` fallback after trying `Type.member` across all candidate files.
        tail_trials.append(sym_tail.rsplit(".", 1)[-1])

    for try_tail in tail_trials:
        for f_rel in file_candidates[:32]:
            tf = _resolve_nonsymlink_under(cand_root, f_rel)
            if tf is None:
                continue
            sp = differential_adapters.find_nonpython_symbol_span(tf, try_tail, language)
            if sp is not None:
                loc = _validate_candidate_location_against_index(
                    f"{f_rel}:{sp[0]}-{sp[1]}", trusted_idx, plan=plan
                )
                if loc:
                    return [loc]
    if rel and rel in trusted_idx:
        loc = _validate_candidate_location_against_index(f"{rel}:1", trusted_idx, plan=plan)
        return [loc] if loc else []
    return []


def extract_mismatch_hints_from_output(raw_text: str) -> list[str]:
    """Map deterministic ``ref_oracle`` diagnostic markers to fixed ``ALLOWED_MISMATCH_AXES`` enums."""
    if not isinstance(raw_text, str) or not raw_text:
        return []
    low = raw_text.lower()
    hints: list[str] = []
    if "outcome mismatch" in low:
        if "original=error" in low and "candidate=panic" in low:
            hints.append("unexpected_exception_raised")
        elif "original=returned" in low or "original=return" in low or "original=ok" in low:
            hints.append("unexpected_exception_raised")
        elif any(tok in low for tok in ("original=raised", "original=threw", "original=panicked", "original=panic", "original=err")):
            hints.append("expected_exception_not_raised")
    if "exception family mismatch" in low or "exception mismatch:" in low or "error presence mismatch" in low:
        if "exception_type_mismatch" not in hints:
            hints.append("exception_type_mismatch")
    if any(
        tok in low
        for tok in (
            "len mismatch",
            "length mismatch",
            "size mismatch",
            "keys mismatch",
            "field set mismatch",
            "submodule hierarchy mismatch",
        )
    ):
        hints.append("return_container_structure_mismatch")
    return [h for h in hints if h in ALLOWED_MISMATCH_AXES]


def classify_mismatch_axes(
    category: str,
    error_types: list[str] | tuple[str, ...],
    raw_hints: list[str] | tuple[str, ...] | None = None,
) -> list[str]:
    """Return strictly allowlisted behavioral mismatch axes from ``ALLOWED_MISMATCH_AXES``."""
    axes: list[str] = []

    def _add(ax: str) -> None:
        if ax in ALLOWED_MISMATCH_AXES and ax not in axes:
            axes.append(ax)

    if category == "missing_public_module":
        _add("missing_public_module")
    elif category == "missing_public_symbol":
        _add("missing_public_symbol")
    elif category == "signature_narrowed":
        _add("narrowed_callable_signature")

    for h in raw_hints or ():
        if isinstance(h, str):
            _add(h)

    etypes = [str(e) for e in (error_types or ()) if isinstance(e, str)]
    for et in etypes:
        if et == "MetadataMismatchError":
            _add("return_metadata_or_type_mismatch")
        elif et == "MutationMismatchError":
            _add("inplace_mutation_mismatch")
        elif et == "StateMismatchError":
            _add("observable_state_mismatch")
        elif et in ("ReturnMismatchError", "ReferenceReturnDivergenceError"):
            _add("return_value_mismatch")
        elif et == "ExceptionMismatchError":
            if not any(
                a in axes
                for a in ("unexpected_exception_raised", "expected_exception_not_raised", "exception_type_mismatch")
            ):
                _add("exception_type_mismatch")
        elif et in ("SegFault", "Panic", "Timeout", "FatalError", "SignalCrash", "Abort"):
            _add("runtime_crash_or_panic")

    has_oracle_err = any(et in ref_oracle_multilang.STANDARD_MISMATCH_ERRORS for et in etypes)
    if not has_oracle_err and not axes:
        for et in etypes:
            if et not in ("AssertionError", "AssertionFailed", "TestFailure", "CompileError", "LinkError", "BuildFailure"):
                _add("unexpected_exception_raised")
                break
    return axes[:4]


def _sanitize_symbol(value: object, *, language: str = "python") -> str:
    """Allow strictly validated public symbol paths so LLM output cannot smuggle literals."""
    if not isinstance(value, str):
        return ""
    head = value.strip().split("(", 1)[0].split(" ", 1)[0]
    if language == "python":
        if _VALID_SYMBOL_RE.fullmatch(head):
            return head[:160]
        return ""
    if _VALID_NON_PY_SYMBOL_RE.fullmatch(head) and ".." not in head:
        return head[:160]
    return ""


def _sanitize_summary(text: str, limit: int = 180) -> str:
    """Keep abstract description only; strip file paths and quoted test literals."""
    if not isinstance(text, str):
        return ""
    cleaned = re.sub(r"['\"][^'\"]{1,80}['\"]", "<value>", text)
    cleaned = re.sub(r"/[^\s]+", "<path>", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned[:limit]


_CATEGORY_GUIDANCE = {
    "missing_public_module": "Public module path from the retained original scope is missing; restore the module or a thin re-export at its original path.",
    "missing_public_symbol": "Public symbol is missing from its original public module; restore the symbol or re-export alias at its original module path.",
    "signature_narrowed": "Public callable signature rejects arguments accepted by the original; restore backward-compatible parameters and defaults, and audit sibling classes or parallel helpers in the same module/capability for the same dropped-parameter pattern.",
    "behavior_divergence": "Public behavior diverges from the original on valid inputs; review edge cases, restore original contract semantics, and proactively audit/fix structurally symmetric sibling classes and parallel helper functions in the same module and retained capability for the same root-cause pattern.",
    "anti_hardcoding": "Public behavior diverges on sibling inputs of the same contract; replace special-case literal logic with general behavior, and audit sibling classes or parallel helpers in the same module/capability for similar shortcuts.",
    "ratchet_regression": "Previously resolved differential counterexample regressed; restore the behavior without breaking other checks.",
}












run_diff_test_round = run_differential_round


def author_feedback(
    record: dict | None,
    capabilities=None,
    *,
    candidate_root: Path | None = None,
    plan: dict | None = None,
) -> dict | None:
    """Build strictly sanitized feedback for an Author ``repair`` call.

    Never exposes test filenames, test function names, test code, or concrete test input
    literals. When ``candidate_root`` (or a persisted ``trusted_candidate_sources`` index on
    ``record``) is provided, every ``candidate_locations`` entry is verified to belong to a
    non-symlink retained source file within valid line bounds. Stripped completely from
    non-repair roles by ``rewrite.without_assertions``.
    """
    if not isinstance(record, dict) or record.get("outcome") != "counterexamples_found":
        return None
    from . import differential_adapters
    lang = str(record.get("language") or "python")
    err_sanitizer = (
        _sanitize_error_type
        if lang == "python"
        else differential_adapters.get_adapter(lang).sanitize_error_type
    )
    exact_plan_files = _plan_exact_retained_sources(plan)
    trusted_idx: dict[str, int] = {}
    if exact_plan_files:
        if candidate_root is not None:
            trusted_idx = build_trusted_candidate_source_index(Path(candidate_root), plan=plan, language=lang)
        elif isinstance(record.get("trusted_candidate_sources"), dict):
            trusted_idx = {
                str(k): int(v)
                for k, v in record["trusted_candidate_sources"].items()
                if isinstance(k, str)
                and isinstance(v, int)
                and type(v) is not bool
                and v >= 1
                and _is_allowed_candidate_relpath(k)
                and k in exact_plan_files
            }
    cap_filter = set(capabilities) if capabilities else None
    items = []
    for ce in record.get("open_counterexamples") or []:
        if not isinstance(ce, dict):
            continue
        if cap_filter is not None and ce.get("capability") not in cap_filter:
            continue
        cat = ce.get("category", "behavior_divergence")
        err_types: list[str] = []
        for raw_e in ce.get("error_types") or []:
            clean_e = err_sanitizer(raw_e)
            if clean_e and clean_e not in err_types:
                err_types.append(clean_e)
            if len(err_types) >= 4:
                break
        is_preserved_item = bool(ce.get("preserved_candidate_fix"))
        if is_preserved_item:
            guidance = (
                "Previously verified original-defect fix regressed back toward the defective behavior; "
                "keep the verified candidate fix (such as exception-exit state restoration or subclass delegation) "
                "rather than reverting to the original defect, without breaking other checks."
            )
        else:
            guidance = _CATEGORY_GUIDANCE.get(cat, _CATEGORY_GUIDANCE["behavior_divergence"])
            if ce.get("previously_repaired") is False:
                guidance = f"Still unresolved after the previous repair attempt: {guidance}"
        clean_locs: list[str] = []
        for raw_loc in ce.get("candidate_locations") or []:
            cl = _validate_candidate_location_against_index(
                raw_loc, trusted_idx, plan=plan, require_index=True
            )
            if cl and cl not in clean_locs:
                clean_locs.append(cl)
            if len(clean_locs) >= 3:
                break
        eff_cat = str(ce.get("original_category") or cat)
        clean_axes = classify_mismatch_axes(eff_cat, err_types, ce.get("mismatch_axes"))
        raw_orig_out = str(ce.get("original_outcome") or "")
        raw_cand_out = str(ce.get("candidate_outcome") or "")
        clean_orig_out = raw_orig_out if _SAFE_OUTCOME_SUMMARY_RE.match(raw_orig_out) else ""
        clean_cand_out = raw_cand_out if _SAFE_OUTCOME_SUMMARY_RE.match(raw_cand_out) else ""
        clean_fail_site = ""
        raw_site = str(ce.get("candidate_failure_site") or "")
        if raw_site:
            clean_fail_site = _resolve_verified_candidate_failure_site(
                candidate_root,
                raw_site.split(" ", 1)[0],
                trusted_idx=trusted_idx,
                plan=plan,
                language=lang,
            )
        elif clean_locs and "-" not in clean_locs[0].rsplit(":", 1)[-1]:
            clean_fail_site = _resolve_verified_candidate_failure_site(
                candidate_root,
                clean_locs[0],
                trusted_idx=trusted_idx,
                plan=plan,
                language=lang,
            )
        items.append({
            "id": str(ce.get("id", "")),
            "capability": str(ce.get("capability", "")),
            "category": cat,
            "target_symbol": _sanitize_symbol(ce.get("target_symbol", ""), language=lang),
            "error_types": err_types,
            **({"preserved_candidate_fix": True} if is_preserved_item else {}),
            **({"original_outcome": clean_orig_out} if clean_orig_out else {}),
            **({"candidate_outcome": clean_cand_out} if clean_cand_out else {}),
            **({"candidate_failure_site": clean_fail_site} if clean_fail_site else {}),
            **({"mismatch_axes": clean_axes} if clean_axes else {}),
            **({"candidate_locations": clean_locs} if clean_locs else {}),
            "guidance": guidance,
        })
    if not items:
        return None

    def _loc_file_and_line(it: dict) -> tuple[str, int]:
        locs = it.get("candidate_locations") or ()
        if not locs:
            return ("~", 10**9)
        head = str(locs[0])
        if ":" not in head:
            return (head, 10**9)
        f_p, span_p = head.rsplit(":", 1)
        try:
            ln_p = int(span_p.split("-", 1)[0])
        except ValueError:
            ln_p = 10**9
        return (f_p, ln_p)

    if len(items) >= 2:
        items.sort(key=lambda it: (*_loc_file_and_line(it), it.get("target_symbol", ""), it.get("id", "")))

    grouped_map: dict[str, dict] = {}
    for it in items:
        locs = it.get("candidate_locations") or ()
        if not locs:
            continue
        f_p, _ = _loc_file_and_line(it)
        if f_p == "~":
            continue
        g = grouped_map.setdefault(
            f_p,
            {"file": f_p, "issue_count": 0, "line_spans": [], "symbols": [], "counterexample_ids": []},
        )
        g["issue_count"] += 1
        if it["id"] and it["id"] not in g["counterexample_ids"]:
            g["counterexample_ids"].append(it["id"])
        if it["target_symbol"] and it["target_symbol"] not in g["symbols"]:
            g["symbols"].append(it["target_symbol"])
        for lc in locs:
            if ":" in lc:
                sp = lc.rsplit(":", 1)[1]
                if sp and sp not in g["line_spans"]:
                    g["line_spans"].append(sp)
    grouped_by_file = sorted(grouped_map.values(), key=lambda g: (-int(g["issue_count"]), str(g["file"])))

    hc = [
        {"capability": str(h.get("capability", "")), "target_symbol": _sanitize_symbol(h.get("target_symbol", ""), language=lang)}
        for h in (record.get("hardcoding_alerts") or [])
        if isinstance(h, dict) and (cap_filter is None or h.get("capability") in cap_filter)
    ][:8]
    preserve_items: list[dict] = []
    seen_preserve_keys: set[tuple[str, str, str]] = set()
    regressed_syms = {
        (str(it.get("capability") or ""), str(it.get("target_symbol") or ""))
        for it in items
        if it.get("preserved_candidate_fix")
    }
    for sig in record.get("unverified_review_signals") or ():
        if not isinstance(sig, dict) or sig.get("kind") != "possible_improvement":
            continue
        sig_cap = str(sig.get("capability") or "")
        if cap_filter is not None and sig_cap and sig_cap not in cap_filter:
            continue
        sig_topic = str(sig.get("property") or "")
        if sig_topic not in _REVIEW_PROPERTIES:
            continue
        sig_sym = _sanitize_symbol(sig.get("target_symbol", ""), language=lang)
        if not sig_sym or (sig_cap, sig_sym) in regressed_syms:
            continue
        p_key = (sig_cap, sig_sym, sig_topic)
        if p_key in seen_preserve_keys:
            continue
        seen_preserve_keys.add(p_key)
        sig_locs: list[str] = []
        raw_sig_locs = list(sig.get("candidate_locations") or ())
        if isinstance(sig.get("candidate_location"), str):
            raw_sig_locs.append(sig["candidate_location"])
        if candidate_root is not None and not raw_sig_locs:
            raw_sig_locs.extend(
                resolve_candidate_symbol_locations(Path(candidate_root), sig_sym, language=lang, plan=plan)
            )
        for raw_sl in raw_sig_locs:
            cl_s = _validate_candidate_location_against_index(
                raw_sl, trusted_idx, plan=plan, require_index=True
            )
            if cl_s and cl_s not in sig_locs:
                sig_locs.append(cl_s)
            if len(sig_locs) >= 3:
                break
        preserve_items.append({
            **({"capability": sig_cap} if sig_cap else {}),
            "target_symbol": sig_sym,
            "property": sig_topic,
            **({"candidate_locations": sig_locs} if sig_locs else {}),
            **({"ratchet_guarded": True} if sig.get("ratchet_guarded") else {}),
        })
        if len(preserve_items) >= 8:
            break

    note_txt = prompts.text("author.feedback.differential_counterexamples")
    if len(items) >= 2:
        note_txt += "\n\n" + prompts.text("author.feedback.differential_grouped")
    if any(it.get("preserved_candidate_fix") for it in items):
        note_txt = (
            f"{note_txt}\n\n"
            "For any item marked preserved_candidate_fix: true, keep the previously verified candidate fix "
            "rather than reverting to the original defect."
        )
    if preserve_items:
        note_txt = (
            f"{note_txt}\n\n"
            "improvements_to_preserve lists candidate behaviors where differential review observed your candidate "
            "upholding the public contract (such as cleanup on exception exit or general protocol handling) where "
            "the original has a defect; any item marked ratchet_guarded: true is also enforced by a standalone "
            "regression guard in the private ratchet. While repairing open_counterexamples, do not copy defective "
            "original patterns over those candidate fixes."
        )
    return {
        "note": note_txt,
        "round": record.get("round", 0),
        "ratchet_total": record.get("ratchet_total", 0),
        "open_counterexamples": items,
        **({"improvements_to_preserve": preserve_items} if preserve_items else {}),
        **({"grouped_by_file": grouped_by_file} if grouped_by_file and len(items) >= 2 else {}),
        **({"hardcoding_warnings": hc} if hc else {}),
    }


def acceptance_gap(config: dict, record: dict | None) -> tuple[bool, dict] | None:
    """Return ``(failed, detail)`` for ``acceptance.evaluate_acceptance``, or ``None`` if clear."""
    if not available(config):
        return None
    eff_cfg = diff_test_config((config or {}).get("check_validation"))
    default_t_stats = _default_tool_statuses(eff_cfg, unrun_status="not_run")
    if record is None or record.get("outcome") in (None, "behavior_pending"):
        return False, {
            "status": "not_run",
            "completeness": "not_run",
            "tool_statuses": default_t_stats,
            "open_counterexamples": 0,
        }
    t_stats = dict(record.get("tool_statuses") or default_t_stats)
    if record.get("outcome") == "oracle_unavailable":
        return False, {
            "status": "oracle_unavailable",
            "completeness": str(record.get("completeness") or "not_run"),
            "reason": record.get("reason", "original_oracle_import_error"),
            "tool_statuses": t_stats,
            "open_counterexamples": 0,
        }
    if record.get("outcome") == "unsupported_language":
        return False, {
            "status": "unsupported_language",
            "completeness": str(record.get("completeness") or "not_run"),
            "reason": record.get("reason", "no_differential_adapter_for_repository_language"),
            "tool_statuses": t_stats,
            "open_counterexamples": 0,
        }
    if record.get("outcome") == "challenger_unavailable":
        return False, {
            "status": "challenger_unavailable",
            "completeness": str(record.get("completeness") or "not_run"),
            "reason": record.get("challenger_error") or record.get("reason") or "challenger_error",
            "tool_statuses": t_stats,
            "open_counterexamples": 0,
        }
    if record.get("outcome") == "counterexamples_found":
        open_items = record.get("open_counterexamples") or []
        return True, {
            "status": "counterexamples_found",
            "completeness": str(record.get("completeness") or "partial"),
            "reason": record.get("reason", "new_counterexamples"),
            "round": record.get("round", 0),
            "tool_statuses": t_stats,
            "open_counterexamples": len(open_items),
            "capabilities": sorted({str(item.get("capability", "")) for item in open_items if item.get("capability")}),
        }
    if not is_differential_cleared(record):
        comp = str(record.get("completeness") or "")
        disc_r = record.get("discovery_rounds_run", record.get("round", 0))
        if comp == "not_run" or (not comp and (not isinstance(disc_r, int) or type(disc_r) is bool or disc_r < 1)):
            return False, {
                "status": "not_run",
                "completeness": "not_run",
                "reason": record.get("reason") or "not_run",
                "tool_statuses": t_stats,
                "open_counterexamples": 0,
            }
        incomplete_tools = (
            ["whitebox_audit"]
            if (eff_cfg.get("enabled") and eff_cfg.get("dynamic_tests", True) and t_stats.get("whitebox_audit") != "executed")
            else []
        )
        return False, {
            "status": "partial",
            "completeness": "partial",
            "reason": record.get("challenger_error") or record.get("reason") or "partial_verification_only",
            "tool_statuses": t_stats,
            "incomplete_tools": incomplete_tools,
            "open_counterexamples": 0,
        }
    return None


def delivery_summary(config: dict, job_dir: Path, latest_record: dict | None = None) -> dict | None:
    """Objective audit summary attached to delivery results when differential testing is enabled."""
    if not enabled(config):
        return None
    ledger = load_ledger(job_dir)
    ratchet = ledger.get("ratchet") or []
    repaired = sum(1 for item in ratchet if item.get("repaired_in_round") is not None)
    status = (latest_record or {}).get("outcome") or ("not_run" if ledger["rounds_run"] == 0 else "completed")
    challenger_errors = [
        {"round": r.get("round", 0), "error": r["challenger_error"]}
        for r in (ledger.get("rounds") or [])
        if isinstance(r, dict) and r.get("challenger_error")
    ]
    review_history = [
        {**hint, "round": entry.get("round")}
        for entry in ledger.get("rounds", []) if isinstance(entry, dict)
        for hint in entry.get("unverified_review_signals", []) if isinstance(hint, dict)
    ]
    agg_dropped_signals: dict[str, int] = {}
    for entry in ledger.get("rounds", []):
        if not isinstance(entry, dict):
            continue
        raw_drops = entry.get("dropped_review_signal_reasons")
        if isinstance(raw_drops, dict):
            for rk, rv in raw_drops.items():
                if isinstance(rk, str) and isinstance(rv, int) and not isinstance(rv, bool) and rv > 0:
                    agg_dropped_signals[rk] = agg_dropped_signals.get(rk, 0) + rv
    latest_err = (latest_record or {}).get("challenger_error")
    eff_cfg = diff_test_config(config.get("check_validation"))
    fuzz_req = bool((eff_cfg.get("differential_fuzzing") or {}).get("enabled"))
    fuzz_auto_off = bool(ledger.get("fuzzing_auto_disabled"))
    early_stopped_flag = bool(
        (latest_record or {}).get("early_stopped")
        or (latest_record or {}).get("reason") == "early_stop_reached"
    )
    disc_rounds_sum = int(ledger.get("discovery_rounds_run", ledger.get("rounds_run", 0)) or 0)
    replay_runs_sum = int(ledger.get("ratchet_replays_run", 0) or 0)
    t_stats_sum = dict(
        (latest_record or {}).get("tool_statuses")
        or ledger.get("tool_statuses")
        or _default_tool_statuses(eff_cfg, unrun_status="not_run")
    )
    comp_sum = str(
        (latest_record or {}).get("completeness")
        or ledger.get("completeness")
        or _compute_tool_completeness(eff_cfg, t_stats_sum, disc_rounds_sum)
    )
    if disc_rounds_sum == 0 and status in ("budget_exhausted", "not_run"):
        status = "not_run"
    elif comp_sum == "partial" and status in ("converged", "budget_exhausted") and not (latest_record or {}).get("open_counterexamples"):
        status = "partial"
    improvement_guards_total = sum(1 for item in ratchet if isinstance(item, dict) and item.get("improvement_guard"))
    return {
        "status": status,
        "completeness": comp_sum,
        "tool_statuses": t_stats_sum,
        **({"unverified_review_signals": review_history} if review_history else {}),
        **(
            {"dropped_review_signal_reasons": dict(sorted(agg_dropped_signals.items()))}
            if agg_dropped_signals
            else {}
        ),
        "discovery_rounds_run": disc_rounds_sum,
        "ratchet_replays_run": replay_runs_sum,
        **(
            {"max_differential_repairs": eff_cfg["max_differential_repairs"]}
            if eff_cfg.get("max_differential_repairs") is not None
            else {}
        ),
        "rounds_run": ledger["rounds_run"],
        "max_rounds": eff_cfg.get("max_rounds", DEFAULT_MAX_ROUNDS),
        "early_stop": dict(eff_cfg.get("early_stop") or DEFAULT_EARLY_STOP),
        **({"early_stopped": True} if early_stopped_flag else {}),
        "differential_fuzzing": bool(fuzz_req and not fuzz_auto_off),
        "codegraph_alignment": bool((eff_cfg.get("codegraph_alignment") or {}).get("enabled")),
        "review_invariants": bool(eff_cfg.get("review_invariants")),
        "improvement_guards_total": improvement_guards_total,
        **(
            {
                "differential_fuzzing_requested": fuzz_req,
                "fuzzing_auto_disabled": True,
                "fuzzing_auto_disabled_round": ledger.get("fuzzing_auto_disabled_round"),
                "fuzzing_auto_disabled_reason": ledger.get("fuzzing_auto_disabled_reason"),
                "fuzzing_auto_disabled_notice": ledger.get("fuzzing_auto_disabled_notice"),
            }
            if fuzz_auto_off
            else {}
        ),
        "ratchet_total": len(ratchet),
        "ratchet_repaired": repaired,
        "open_counterexamples": len((latest_record or {}).get("open_counterexamples") or []),
        "vetoed_challenger_attempts": ledger.get("vetoed_total", 0),
        "veto_reasons": dict(ledger.get("veto_reasons") or {}),
        "hardcoding_alerts_total": ledger.get("hardcoding_alerts_total", 0),
        **({"challenger_error": latest_err} if latest_err else {}),
        **({"challenger_errors": challenger_errors} if challenger_errors else {}),
        "limitation": "Differential testing convergence checks finite public counterexamples and does not prove full semantic equivalence.",
    }


_RATE_LIMIT_OR_OVERLOAD_RE = re.compile(
    r"(?i)(?:\b429\b|rate[_\s-]?limit|too\s+many\s+requests|overloaded|server_is_overloaded|insufficient_quota|quota[_\s-]?exceeded|capacity[_\s-]?exceeded)"
)

_LOW_RISK_RETURN_REPAIR_AXES = frozenset({
    "return_metadata_or_type_mismatch",
    "return_container_structure_mismatch",
    "return_value_mismatch",
})

_LOW_RISK_STATIC_REPAIR_AXES = frozenset({
    "missing_public_module",
    "missing_public_symbol",
    "narrowed_callable_signature",
})

_LOW_RISK_LOCAL_REPAIR_AXES = _LOW_RISK_RETURN_REPAIR_AXES | _LOW_RISK_STATIC_REPAIR_AXES

_LOW_RISK_RETURN_REPAIR_ERRORS = frozenset({
    "ReturnMismatchError",
    "MetadataMismatchError",
    "AssertionError",
})

_LOW_RISK_STATIC_REPAIR_ERRORS = frozenset({
    "ImportError",
    "ModuleNotFoundError",
    "AttributeError",
    "TypeError",
    "AssertionError",
})

_CONCURRENCY_OR_LOCK_TOKENS = frozenset({
    "lock",
    "locks",
    "rlock",
    "mutex",
    "semaphore",
    "thread",
    "threads",
    "threading",
    "concurrent",
    "concurrency",
    "multiprocess",
    "multiprocessing",
    "process",
    "async",
    "asyncio",
    "executor",
})


def _is_rate_limit_or_overload_response(raw_resp: object, err: str | None = None) -> bool:
    """Detect provider HTTP 429 / rate-limit / capacity overload failures for concurrency backoff."""
    if isinstance(err, str) and _RATE_LIMIT_OR_OVERLOAD_RE.search(err):
        return True
    if isinstance(raw_resp, dict):
        for k in ("error", "reason", "stderr", "message", "status"):
            v = raw_resp.get(k)
            if isinstance(v, str) and _RATE_LIMIT_OR_OVERLOAD_RE.search(v):
                return True
            if isinstance(v, dict) and _RATE_LIMIT_OR_OVERLOAD_RE.search(json.dumps(v, ensure_ascii=False)):
                return True
    return False


def _cone_matching_target_aliases(cone: object, language: str = "python") -> set[str]:
    """Return module-qualified target symbol aliases that uniquely match ``cone``."""
    out: set[str] = set()
    ckey = str(getattr(cone, "contract_key", "") or "").strip()
    if ckey:
        out.add(ckey)
        if ckey.startswith("py:") and ckey.count(":") >= 2:
            _, mod_p, sym_p = ckey.split(":", 2)
            if mod_p and sym_p:
                out.add(f"{mod_p}.{sym_p}")
        elif ckey.startswith("ts:") and ckey.count(":") >= 2:
            _, mod_p, sym_p = ckey.split(":", 2)
            if mod_p and sym_p:
                out.add(f"{mod_p}:{sym_p}")
        elif ckey.startswith("go:") and ckey.count(":") >= 2:
            _, pkg_p, sym_p = ckey.split(":", 2)
            if pkg_p and sym_p:
                out.add(sym_p if pkg_p == "." else f"{pkg_p}.{sym_p}")
        elif ckey.startswith("cpp:") and ":" in ckey:
            _, sym_p = ckey.split(":", 1)
            if sym_p:
                out.update(_canonical_symbol_aliases(sym_p, "cpp"))
        elif "::" in ckey:
            out.update(_canonical_symbol_aliases(ckey, language))
    c_ent = getattr(cone, "cand_entry", None)
    if c_ent is not None:
        c_fp = _normalize_plan_rel(str(getattr(c_ent, "file_path", "") or ""))
        c_nm = str(getattr(c_ent, "name", "") or "").strip()
        c_par = str(getattr(c_ent, "parent_class", "") or "").strip()
        if language == "python" and c_fp.endswith(".py") and c_nm:
            mod_dot = re.sub(r"\.py$", "", c_fp).replace("/", ".")
            if mod_dot.endswith(".__init__"):
                mod_dot = mod_dot[: -len(".__init__")]
            if mod_dot:
                qual_tail = f"{c_par}.{c_nm}" if c_par else c_nm
                out.add(f"{mod_dot}.{qual_tail}")
    return {s for s in out if s}


def _compute_capability_audit_info(
    candidate_root: Path,
    plan: dict | None,
    aligned_cones: list | tuple,
    *,
    language: str = "python",
    pkg_coupling_hashes: dict[str, str] | None = None,
) -> tuple[dict[str, str], dict[str, list[tuple[str, set[str]]]]]:
    """Compute per-capability composite SHA-256 over candidate files, package coupling, AND
    non-empty k-hop codegraph call cones, plus required cone-alias coverage targets per capability.

    Capabilities without valid aligned cones on every rewritable source file are excluded from
    rotation eligibility (never falling back to file-only fingerprints).
    """
    if not isinstance(plan, dict) or not aligned_cones:
        return {}, {}
    readonly_files = _verifier_readonly_files(plan)
    cones_by_cand_file: dict[str, list[tuple[str, str, set[str]]]] = {}
    for cone in (aligned_cones or ()):
        c_ent = getattr(cone, "cand_entry", None)
        c_fp = _normalize_plan_rel(str(getattr(c_ent, "file_path", "") or ""))
        c_sha = str(getattr(cone, "cand_cone_sha256", "") or "")
        ckey = str(getattr(cone, "contract_key", "") or "")
        if c_fp and c_sha and ckey:
            c_aliases = _cone_matching_target_aliases(cone, language=language)
            if c_aliases:
                cones_by_cand_file.setdefault(c_fp, []).append((ckey, c_sha, c_aliases))
    if not cones_by_cand_file:
        return {}, {}

    fp_out: dict[str, str] = {}
    req_out: dict[str, list[tuple[str, set[str]]]] = {}
    for cap in (plan.get("capabilities") or ()):
        if not isinstance(cap, dict) or cap.get("surface") == "internal":
            continue
        cid = cap.get("id")
        if not isinstance(cid, str) or not cid:
            continue
        parts: list[str] = []
        cap_cones: dict[str, set[str]] = {}
        has_rewritable = False
        all_files_have_cones = True
        seen_pkg_keys: set[str] = set()
        for rel in sorted(str(f) for f in (cap.get("files") or ()) if isinstance(f, str) and f):
            norm_r = _normalize_plan_rel(rel)
            if not norm_r or norm_r in readonly_files:
                continue
            if norm_r.endswith("__init__.py"):
                f_init_sha = _hash_candidate_path(candidate_root, norm_r) or "__missing__"
                parts.append(f"file:{norm_r}:{f_init_sha}")
                for ckey_i, csha_i, cal_i in sorted(cones_by_cand_file.get(norm_r) or (), key=lambda t: t[0]):
                    parts.append(f"cone:{ckey_i}:{csha_i}")
                    cap_cones.setdefault(ckey_i, set()).update(cal_i)
                continue
            has_rewritable = True
            f_sha = _hash_candidate_path(candidate_root, norm_r)
            if f_sha is None:
                all_files_have_cones = False
                break
            parts.append(f"file:{norm_r}:{f_sha}")
            file_cones = cones_by_cand_file.get(norm_r) or []
            if not file_cones:
                all_files_have_cones = False
                break
            for ckey_f, csha_f, cal_f in sorted(file_cones, key=lambda t: t[0]):
                parts.append(f"cone:{ckey_f}:{csha_f}")
                cap_cones.setdefault(ckey_f, set()).update(cal_f)
            if isinstance(pkg_coupling_hashes, dict):
                pkg_k = _symbol_package_dir_key(norm_r)
                if pkg_k in pkg_coupling_hashes and pkg_k not in seen_pkg_keys:
                    seen_pkg_keys.add(pkg_k)
                    parts.append(f"pkg:{pkg_k}:{pkg_coupling_hashes[pkg_k]}")
        if has_rewritable and all_files_have_cones and cap_cones:
            fp_out[cid] = hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()
            req_out[cid] = [(ck, cap_cones[ck]) for ck in sorted(cap_cones)]
    return fp_out, req_out


def _compute_capability_audit_fingerprints(
    candidate_root: Path,
    plan: dict | None,
    aligned_cones: list | tuple,
) -> dict[str, str]:
    """Compute per-capability composite SHA-256 over candidate files AND k-hop codegraph call cones."""
    fps, _ = _compute_capability_audit_info(candidate_root, plan, aligned_cones)
    return fps


def _parse_effort_config_value(expr: str) -> str | None:
    s = expr.strip()
    if not s.startswith("model_reasoning_effort"):
        return None
    rest = s[len("model_reasoning_effort"):].lstrip()
    if not rest.startswith("="):
        return None
    raw_val = rest[1:].strip()
    if not raw_val:
        return ""
    try:
        return str(json.loads(raw_val)) if raw_val.startswith('"') else raw_val.strip("'\"")
    except ValueError:
        return raw_val.strip("'\"")


def downgrade_codex_runner_argv_effort(argv: list[str] | tuple[str, ...], target_effort: str = "high") -> list[str] | None:
    """Downgrade a ``codex`` runner argv from ``xhigh`` (or implicit default) to ``target_effort``.

    Recognizes ``-c``, ``--config``, ``-c=...``, and ``--config=...``. Returns a new argv list when
    downgraded, or ``None`` when ``argv`` is not a ``codex`` command or already pins any non-``xhigh``
    reasoning effort (never raising ``low``/``medium`` upward or appending conflicting flags).
    """
    if not isinstance(argv, (list, tuple)) or not argv:
        return None
    if Path(str(argv[0])).name != "codex":
        return None
    items = [str(x) for x in argv]
    encoded_target = f"model_reasoning_effort={json.dumps(target_effort)}"
    found_xhigh_positions: list[tuple[str, int]] = []
    idx = 0
    while idx < len(items):
        tok = items[idx]
        if tok in ("-c", "--config") and idx + 1 < len(items):
            cur_eff = _parse_effort_config_value(items[idx + 1])
            if cur_eff is not None:
                if cur_eff != "xhigh" or cur_eff == target_effort:
                    return None
                found_xhigh_positions.append(("pair", idx + 1))
                idx += 2
                continue
        elif tok.startswith("-c=") or tok.startswith("--config="):
            prefix, expr_part = tok.split("=", 1)
            cur_eff = _parse_effort_config_value(expr_part)
            if cur_eff is not None:
                if cur_eff != "xhigh" or cur_eff == target_effort:
                    return None
                found_xhigh_positions.append((f"{prefix}=", idx))
        idx += 1

    if found_xhigh_positions:
        updated = list(items)
        for kind_pos, pos_i in found_xhigh_positions:
            if kind_pos == "pair":
                updated[pos_i] = encoded_target
            else:
                updated[pos_i] = f"{kind_pos}{encoded_target}"
        return updated
    if len(items) >= 2 and items[1] == "exec":
        insert_at = len(items) - 1 if items[-1] == "-" else len(items)
        return [*items[:insert_at], "-c", encoded_target, *items[insert_at:]]
    return None


def should_use_local_high_effort_repair(
    config: dict | None,
    *,
    mode: str | None,
    feedback: dict | None,
    raw_differential: dict | None,
    prior_repair_after_differential: bool = False,
) -> bool:
    """B2 policy: run pure first-attempt local single-target differential repairs at ``high`` effort,
    automatically escalating back to ``xhigh`` after 1 failed attempt, when raw differential testing evidence is
    absent/mismatched, or for concurrency/lock/state/exception/crash repairs.
    """
    if not isinstance(config, dict) or not enabled(config):
        return False
    cfg = diff_test_config(config.get("check_validation"))
    if not cfg.get("local_repair_high_effort", True):
        return False
    if mode != "behavior_repair" or prior_repair_after_differential:
        return False
    if not isinstance(feedback, dict) or not isinstance(raw_differential, dict):
        return False
    for non_diff_key in (
        "failed_obligations",
        "candidate_defects",
        "preparation_failure",
        "rejected_output",
        "ignored_files",
        "unresolved_configuration_references",
        "carried_joins",
        "performance",
        "missing_imports",
    ):
        if feedback.get(non_diff_key):
            return False
    if feedback.get("candidate_checks_passed") is False:
        return False
    if raw_differential.get("outcome") != "counterexamples_found" or raw_differential.get("reason") != "new_counterexamples":
        return False
    raw_open_list = raw_differential.get("open_counterexamples")
    if not isinstance(raw_open_list, list) or not raw_open_list:
        return False
    raw_by_id: dict[str, dict] = {}
    for raw_ce in raw_open_list:
        if not isinstance(raw_ce, dict):
            return False
        if (
            "previously_repaired" in raw_ce
            or raw_ce.get("preserved_candidate_fix")
            or raw_ce.get("category") == "ratchet_regression"
        ):
            return False
        rc_id = raw_ce.get("id")
        if not isinstance(rc_id, str) or not rc_id:
            return False
        raw_by_id[rc_id] = raw_ce

    diff_fb = feedback.get("differential_counterexamples")
    if not isinstance(diff_fb, dict):
        return False
    raw_cand_id = raw_differential.get("candidate")
    fb_cand_id = feedback.get("candidate") or diff_fb.get("candidate")
    if (
        isinstance(raw_cand_id, str)
        and raw_cand_id
        and isinstance(fb_cand_id, str)
        and fb_cand_id
        and raw_cand_id != fb_cand_id
    ):
        return False
    open_items = diff_fb.get("open_counterexamples")
    if not isinstance(open_items, list) or not (1 <= len(open_items) <= 2) or len(open_items) != len(raw_by_id):
        return False

    distinct_syms: set[str] = set()
    distinct_files: set[str] = set()
    for ce in open_items:
        if not isinstance(ce, dict):
            return False
        ce_id = ce.get("id")
        if not isinstance(ce_id, str) or ce_id not in raw_by_id:
            return False
        raw_ce = raw_by_id[ce_id]
        if (
            ce.get("preserved_candidate_fix")
            or ce.get("category") == "ratchet_regression"
            or str(ce.get("guidance") or "").startswith("Still unresolved")
        ):
            return False
        axes = {str(a) for a in (ce.get("mismatch_axes") or ()) if isinstance(a, str) and a}
        raw_axes = {str(a) for a in (raw_ce.get("mismatch_axes") or ()) if isinstance(a, str) and a}
        if not axes or axes != raw_axes or not (axes <= _LOW_RISK_LOCAL_REPAIR_AXES):
            return False
        etypes = {str(e) for e in (ce.get("error_types") or ()) if isinstance(e, str) and e}
        raw_etypes = {
            str(e)
            for e in (raw_ce.get("error_types") or raw_ce.get("candidate_error_types") or ())
            if isinstance(e, str) and e
        }
        if not etypes or etypes != raw_etypes:
            return False
        if axes <= _LOW_RISK_RETURN_REPAIR_AXES:
            if not (etypes <= _LOW_RISK_RETURN_REPAIR_ERRORS):
                return False
        elif axes <= _LOW_RISK_STATIC_REPAIR_AXES:
            if not (etypes <= _LOW_RISK_STATIC_REPAIR_ERRORS):
                return False
        else:
            if not (etypes <= _LOW_RISK_RETURN_REPAIR_ERRORS):
                return False
        locs = ce.get("candidate_locations") or ()
        raw_locs = raw_ce.get("candidate_locations")
        if not isinstance(locs, list) or not locs or (raw_locs is not None and list(raw_locs) != locs):
            return False
        for loc in locs:
            f_part = str(loc).rsplit(":", 1)[0] if ":" in str(loc) else str(loc)
            if f_part:
                distinct_files.add(f_part)
                toks_f = {t.lower() for t in re.split(r"[^A-Za-z0-9]+", f_part) if t}
                if toks_f & _CONCURRENCY_OR_LOCK_TOKENS:
                    return False
        tsym = str(ce.get("target_symbol") or "").strip()
        raw_tsym = str(raw_ce.get("target_symbol") or "").strip()
        if not tsym or tsym != raw_tsym:
            return False
        distinct_syms.add(tsym)
        toks_s = {t.lower() for t in re.split(r"[^A-Za-z0-9]+", tsym) if t}
        if toks_s & _CONCURRENCY_OR_LOCK_TOKENS:
            return False

    return len(distinct_syms) == 1 and len(distinct_files) == 1
