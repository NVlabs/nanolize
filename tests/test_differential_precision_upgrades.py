"""Regression and multi-language integration tests for the 3 general differential precision & efficiency pillars:
1. Adaptive compact-codebase coalescing & slot calibration (respecting explicit max_tests_per_round)
2. Canonical per-shard JSON schema target_symbol enum binding (including enumerable class methods, shared barrels, and runtime scope separation)
3. Five-language zero-leakage original_outcome, candidate_outcome, and verified candidate_failure_site projection (across live adjudication and multi-step ratchet replay)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from nanolize import differential_adapters as da
from nanolize import differential_testing as dt
from nanolize import effort_runner


def _py_policy(**dt_overrides) -> dict:
    return {
        "differential_testing": {
            "enabled": True,
            "review_invariants": True,
            **dt_overrides,
        },
        "test_template": {
            "argv": [sys.executable, "-m", "pytest", "-q", "{test_file}", "--junitxml={junit_path}"],
        },
    }


def _find_tool_bin(name: str, env_var: str) -> str | None:
    env_val = os.environ.get(env_var, "").strip()
    if env_val and Path(env_val).is_file():
        return env_val
    return shutil.which(name)


def _validated_challenger_reply(result_obj: dict, schema: dict, *, cmd_execs: int = 2) -> dict:
    payload_res = dict(result_obj)
    schema_props = (schema or {}).get("properties") or {}
    if "review_signals" not in schema_props:
        payload_res.pop("review_signals", None)
    effort_runner._validate(payload_res, schema)
    return {
        "status": "completed",
        "command_executions": cmd_execs,
        "runtime_command_executions": cmd_execs,
        "result": payload_res,
    }


def test_adaptive_size_coalesce_merges_compact_repos_and_respects_explicit_quota():
    plan = {
        "selection": {"kept": ["c1", "c2", "c3", "c4"], "removed": []},
        "capabilities": [{"id": f"c{i}", "files": [f"pkg/m{i}.py"]} for i in range(1, 5)],
    }
    sd = {
        "branch_reductions": [
            {
                "capability": f"c{(i % 4) + 1}",
                "module": f"pkg.m{(i % 4) + 1}",
                "qualified": f"pkg.m{(i % 4) + 1}.fn{i}",
                "original_branches": 6,
                "candidate_branches": 2,
            }
            for i in range(12)
        ]
    }
    s_small = dt.plan_stage_b_shards(
        sd,
        plan,
        remaining_slots=32,
        max_shards="auto",
        candidate_source_lines=1029,
        adaptive_size_coalesce=True,
    )
    assert len(s_small) == 1
    assert s_small[0]["slots"] == 6

    # Explicit max_tests_per_round disables automatic slot down-clamping while keeping single-shard coalescing
    s_explicit = dt.plan_stage_b_shards(
        sd,
        plan,
        remaining_slots=18,
        max_shards="auto",
        candidate_source_lines=1029,
        adaptive_size_coalesce=True,
        calibrate_slots=False,
    )
    assert len(s_explicit) == 1
    assert s_explicit[0]["slots"] == 18

    s_mid = dt.plan_stage_b_shards(
        sd,
        plan,
        remaining_slots=32,
        max_shards="auto",
        candidate_source_lines=1600,
        adaptive_size_coalesce=True,
    )
    assert len(s_mid) == 2
    assert sum(s["slots"] for s in s_mid) == 8

    s_large = dt.plan_stage_b_shards(
        sd,
        plan,
        remaining_slots=32,
        max_shards="auto",
        candidate_source_lines=2900,
        adaptive_size_coalesce=True,
    )
    assert len(s_large) == 4


def test_p0_1_overflow_and_builtin_exception_regressions_are_accepted_not_dropped(tmp_path: Path):
    orig = tmp_path / "orig"
    cand = tmp_path / "cand"
    job = tmp_path / "job"
    job.mkdir()
    for root in (orig, cand):
        (root / "mypkg").mkdir(parents=True)
        (root / "mypkg/__init__.py").write_text("from .mod import parse, check_str, other\n", encoding="utf-8")
    (orig / "mypkg/mod.py").write_text(
        "def parse(x):\n"
        "    if x > 255:\n"
        "        raise OverflowError('byte overflow')\n"
        "    return x\n\n"
        "def check_str(s):\n"
        "    if not s:\n"
        "        raise ValueError('empty')\n"
        "    return s\n\n"
        "def other(x):\n"
        "    return x\n",
        encoding="utf-8",
    )
    (cand / "mypkg/mod.py").write_text(
        "def parse(x):\n"
        "    return x % 256\n\n"
        "def check_str(s):\n"
        "    if not s:\n"
        "        raise TypeError('wrong exc type')\n"
        "    return s\n\n"
        "def other(x):\n"
        "    return x\n",
        encoding="utf-8",
    )
    plan = {
        "selection": {"kept": ["core"], "removed": []},
        "capabilities": [{"id": "core", "required": True, "files": ["mypkg/__init__.py", "mypkg/mod.py"]}],
    }

    def _challenger(_prompt: str, _payload: dict, schema: dict) -> dict:
        return _validated_challenger_reply(
            {
                "summary": "mixed overflow, exception-type, and clean control probes",
                "probed_clean_symbols": [],
                "review_signals": [],
                "counterexamples": [
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "mypkg.mod.parse",
                        "rationale": "overflow wraps modulo 256",
                        "test_code": (
                            "import ref_oracle\n"
                            "from mypkg.mod import parse\n\n"
                            "def test_parse_overflow():\n"
                            "    ref_oracle.check(parse, 256)\n"
                        ),
                    },
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "mypkg.mod.check_str",
                        "rationale": "ValueError changed to TypeError",
                        "test_code": (
                            "import ref_oracle\n"
                            "from mypkg.mod import check_str\n\n"
                            "def test_exc_type():\n"
                            "    ref_oracle.check(check_str, '')\n"
                        ),
                    },
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "mypkg.mod.other",
                        "rationale": "clean control",
                        "test_code": (
                            "import ref_oracle\n"
                            "from mypkg.mod import other\n\n"
                            "def test_other_clean():\n"
                            "    ref_oracle.check(other, 2)\n"
                        ),
                    },
                ],
            },
            schema,
            cmd_execs=3,
        )

    rec = dt.run_differential_round(
        job, orig, cand, plan=plan, policy=_py_policy(), challenger_fn=_challenger, candidate_id="cand-round-1"
    )
    assert rec["outcome"] == "counterexamples_found"
    ledger = dt.load_ledger(job)
    assert len(ledger["ratchet"]) == 2
    fb = dt.author_feedback(rec, candidate_root=cand, plan=plan)
    assert fb is not None
    by_sym = {c["target_symbol"]: c for c in fb["open_counterexamples"]}
    assert by_sym["mypkg.mod.parse"]["original_outcome"] == "raised OverflowError"
    assert by_sym["mypkg.mod.parse"]["candidate_outcome"] == "returned without raising"
    assert by_sym["mypkg.mod.check_str"]["original_outcome"] == "raised ValueError"
    assert by_sym["mypkg.mod.check_str"]["candidate_outcome"] == "raised TypeError"


def test_schema_target_symbol_enum_and_nonleaking_failure_site_feedback(tmp_path: Path):
    orig = tmp_path / "orig"
    cand = tmp_path / "cand"
    job = tmp_path / "job"
    for root in (orig, cand):
        (root / "mypkg").mkdir(parents=True)
        (root / "mypkg/__init__.py").write_text("from .core import CustomError, Lexer, parse_items\n", encoding="utf-8")
    (orig / "mypkg/core.py").write_text(
        "class CustomError(Exception):\n"
        "    pass\n\n"
        "class Lexer:\n"
        "    def tokenize(self, text):\n"
        "        return text.split(',')\n\n"
        "def parse_items(text):\n"
        "    if not text:\n"
        "        raise CustomError('secret_empty_msg')\n"
        "    return text.split(',')\n",
        encoding="utf-8",
    )
    (cand / "mypkg/core.py").write_text(
        "class CustomError(Exception):\n"
        "    pass\n\n"
        "class Lexer:\n"
        "    def tokenize(self, text):\n"
        "        return text.split(',')\n\n"
        "def parse_items(text):\n"
        "    if not text:\n"
        "        raise CustomError('cand_empty')\n"
        "    if '-' in text:\n"
        "        raise CustomError(f'FORBIDDEN_SECRET_INPUT:{text}')\n"
        "    return text.split(',')\n",
        encoding="utf-8",
    )
    job.mkdir()
    iface = [
        "Public class mypkg.core.CustomError",
        "Public class mypkg.core.Lexer",
        "Public callable mypkg.core.parse_items(text)",
    ]
    plan = {
        "selection": {"kept": ["core"], "removed": []},
        "capabilities": [
            {
                "id": "core",
                "required": True,
                "surface": "external",
                "files": ["mypkg/__init__.py", "mypkg/core.py"],
                "interface": iface,
            }
        ],
        "manifest": {
            "schema_version": 1,
            "name": "mypkg",
            "capabilities": [
                {
                    "id": "core",
                    "required": True,
                    "surface": "external",
                    "paths": ["mypkg/__init__.py", "mypkg/core.py"],
                    "interface": iface,
                }
            ],
        },
    }

    seen_schemas: list[dict] = []

    def _fake_challenger(_prompt: str, _payload: dict, schema: dict) -> dict:
        seen_schemas.append(schema)
        return _validated_challenger_reply(
            {
                "summary": "probed parse_items",
                "probed_clean_symbols": ["mypkg.core.Lexer.tokenize"],
                "review_signals": [],
                "counterexamples": [
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "mypkg.core.parse_items",
                        "rationale": "hyphenated item fails",
                        "test_code": (
                            "import ref_oracle\n"
                            "from mypkg.core import parse_items\n\n"
                            "def test_hyphen_secret():\n"
                            "    ref_oracle.check(parse_items, 'SUPER_SECRET_TOKEN_XYZ-1,b')\n"
                        ),
                    },
                ],
            },
            schema,
            cmd_execs=1,
        )

    rec = dt.run_differential_round(
        job, orig, cand, plan=plan, policy=_py_policy(), challenger_fn=_fake_challenger, candidate_id="cand-1"
    )
    assert seen_schemas
    ts_prop = seen_schemas[0]["properties"]["counterexamples"]["items"]["properties"]["target_symbol"]
    assert "enum" in ts_prop
    assert "mypkg.core.parse_items" in ts_prop["enum"]
    assert "mypkg.core.Lexer.tokenize" in ts_prop["enum"]

    assert rec["outcome"] == "counterexamples_found"
    fb = dt.author_feedback(rec, candidate_root=cand, plan=plan)
    assert fb is not None
    fb_json = json.dumps(fb)
    assert "SUPER_SECRET_TOKEN_XYZ" not in fb_json
    assert "FORBIDDEN_SECRET_INPUT" not in fb_json
    assert "test_hyphen_secret" not in fb_json
    item0 = fb["open_counterexamples"][0]
    assert item0["original_outcome"] == "returned list"
    assert item0["candidate_outcome"] == "raised CustomError"
    assert item0["candidate_failure_site"] == "mypkg/core.py:12 (in parse_items)"


def test_p0_2_multishard_python_enum_shared_barrel_180_boundary_and_scope_separation(tmp_path: Path):
    # 1) 2-shard Python: 2 capabilities x 5 explicit functions -> both shard schemas receive exact 5-item enums
    orig = tmp_path / "py2_orig"
    cand = tmp_path / "py2_cand"
    job = tmp_path / "py2_job"
    job.mkdir()
    for root in (orig, cand):
        (root / "pkg").mkdir(parents=True)
        (root / "pkg/__init__.py").write_text("", encoding="utf-8")
    for mod_nm in ("a", "b"):
        (orig / f"pkg/{mod_nm}.py").write_text(
            "\n".join(
                f"def {mod_nm}_f{i}(x):\n    return x + {i} if x > 0 else -x\n"
                for i in range(1, 6)
            ),
            encoding="utf-8",
        )
        (cand / f"pkg/{mod_nm}.py").write_text(
            "\n".join(
                f"def {mod_nm}_f{i}(x):\n    return x\n"
                for i in range(1, 6)
            ),
            encoding="utf-8",
        )
    caps = [
        {
            "id": f"cap_{m}",
            "required": True,
            "surface": "external",
            "files": [f"pkg/{m}.py"],
            "paths": [f"pkg/{m}.py"],
            "interface": [f"Public callable pkg.{m}.{m}_f{i}(x)" for i in range(1, 6)],
        }
        for m in ("a", "b")
    ]
    plan_2s = {
        "selection": {"kept": ["cap_a", "cap_b"], "removed": []},
        "capabilities": caps,
        "manifest": {"schema_version": 1, "name": "pkg", "capabilities": caps},
    }
    shard_enums: list[list[str]] = []

    def _challenger_2s(_prompt: str, payload: dict, schema: dict) -> dict:
        ts_p = schema["properties"]["counterexamples"]["items"]["properties"]["target_symbol"]
        assert "enum" in ts_p, f"shard missing enum: {payload.get('shard_scope')}"
        shard_enums.append(list(ts_p["enum"]))
        return _validated_challenger_reply(
            {"summary": "ok", "probed_clean_symbols": [], "review_signals": [], "counterexamples": []},
            schema,
            cmd_execs=1,
        )

    dt.run_differential_round(
        job,
        orig,
        cand,
        plan=plan_2s,
        policy=_py_policy(shards=2),
        challenger_fn=_challenger_2s,
        candidate_id="cand-2s",
    )
    assert len(shard_enums) == 2
    assert sorted(shard_enums) == [
        [f"pkg.a.a_f{i}" for i in range(1, 6)],
        [f"pkg.b.b_f{i}" for i in range(1, 6)],
    ]

    # 2) Runtime scope check: allowed_target_symbols NEVER bypasses capability ownership in module_group,
    #    while explicit cross-module tests remain permitted via import analysis.
    mg_shard = {
        "shard_id": 1,
        "shard_total": 2,
        "cluster_mode": "module_group",
        "assigned_capabilities": ["cap_a"],
        "assigned_modules": ["pkg.a"],
        "allowed_target_symbols": ["pkg.a.a_f1", "pkg.b.b_f1"],
    }
    assert (
        dt._is_proposal_in_shard_scope(
            {"target_capability": "cap_b", "target_symbol": "pkg.b.b_f1", "test_code": "import pkg.b\n"},
            mg_shard,
            language="python",
        )
        is False
    )
    cap_shard = {
        "shard_id": 1,
        "shard_total": 2,
        "cluster_mode": "capability",
        "assigned_capabilities": ["cap_a"],
        "assigned_modules": ["pkg.a"],
        "allowed_target_symbols": ["pkg.a.a_f1"],
    }
    assert (
        dt._is_proposal_in_shard_scope(
            {
                "target_capability": "cap_b",
                "target_symbol": "pkg.b.b_f1",
                "test_code": "from pkg.a import a_f1\nfrom pkg.b import b_f1\n",
            },
            cap_shard,
            language="python",
        )
        is True
    )

    # 3) 180 vs 181 boundary (Python) & 61-export Node (canonical primary count = 61 <= 180, not 183 aliases)
    for n_fns, expect_enum in ((180, True), (181, False)):
        b_orig = tmp_path / f"b_{n_fns}"
        (b_orig / "pkg").mkdir(parents=True)
        (b_orig / "pkg/m.py").write_text("\n".join(f"def fn_{i}(): return {i}" for i in range(n_fns)), encoding="utf-8")
        b_cap = [{"id": "c", "surface": "external", "paths": ["pkg/m.py"], "interface": [f"Public callable pkg.m.fn_{i}()" for i in range(n_fns)]}]
        b_plan = {"selection": {"kept": ["c"]}, "manifest": {"schema_version": 1, "name": "pkg", "capabilities": b_cap}}
        res_enum = dt._build_shard_schema_target_enum(
            b_plan, {"cluster_mode": "single"}, language="python", is_scoped_sharding=False, original_root=b_orig
        )
        assert (res_enum is not None and len(res_enum) == 180) if expect_enum else (res_enum is None)

    n61_orig = tmp_path / "node61"
    (n61_orig / "src").mkdir(parents=True)
    (n61_orig / "package.json").write_text(
        json.dumps({"name": "n61", "type": "module", "exports": "./src/index.mjs"}), encoding="utf-8"
    )
    (n61_orig / "src/a.mjs").write_text("\n".join(f"export function fa_{i}() {{ return {i}; }}" for i in range(31)), encoding="utf-8")
    (n61_orig / "src/b.mjs").write_text("\n".join(f"export function fb_{i}() {{ return {i}; }}" for i in range(30)), encoding="utf-8")
    (n61_orig / "src/index.mjs").write_text("export * from './a.mjs';\nexport * from './b.mjs';\n", encoding="utf-8")
    n61_plan = {
        "selection": {"kept": ["ca", "cb"]},
        "capabilities": [
            {"id": "ca", "files": ["src/a.mjs", "src/index.mjs"]},
            {"id": "cb", "files": ["src/b.mjs"]},
        ],
    }
    n61_single = dt._build_shard_schema_target_enum(
        n61_plan, {"cluster_mode": "single"}, language="node", is_scoped_sharding=False, original_root=n61_orig
    )
    assert n61_single is not None and len(n61_single) == 61
    # Shared barrel entrypoint `src/index.mjs` partitioned cleanly across 2 shards by defining file provenance
    n61_shard_a = dt._build_shard_schema_target_enum(
        n61_plan,
        {"cluster_mode": "capability", "assigned_capabilities": ["ca"], "assigned_modules": ["src/a.mjs"]},
        language="node",
        is_scoped_sharding=True,
        original_root=n61_orig,
    )
    n61_shard_b = dt._build_shard_schema_target_enum(
        n61_plan,
        {"cluster_mode": "capability", "assigned_capabilities": ["cb"], "assigned_modules": ["src/b.mjs"]},
        language="node",
        is_scoped_sharding=True,
        original_root=n61_orig,
    )
    assert n61_shard_a is not None and len(n61_shard_a) == 31 and all(":fa_" in s for s in n61_shard_a)
    assert n61_shard_b is not None and len(n61_shard_b) == 30 and all(":fb_" in s for s in n61_shard_b)

    # 4) Python class inheriting unknown external base safely falls back to None (non-enum string schema)
    ext_orig = tmp_path / "ext_cls"
    (ext_orig / "pkg").mkdir(parents=True)
    (ext_orig / "pkg/m.py").write_text("from extlib import BaseModel\nclass Widget(BaseModel):\n    def run(self): return 1\n", encoding="utf-8")
    ext_cap = [{"id": "c", "surface": "external", "paths": ["pkg/m.py"], "interface": ["Public class pkg.m.Widget"]}]
    ext_plan = {"selection": {"kept": ["c"]}, "manifest": {"schema_version": 1, "name": "pkg", "capabilities": ext_cap}}
    assert (
        dt._build_shard_schema_target_enum(
            ext_plan, {"cluster_mode": "single"}, language="python", is_scoped_sharding=False, original_root=ext_orig
        )
        is None
    )

    # 5) Node subtraction safeguards (re-exported TS class callable arrow fields & import+export re-exported classes):
    #    both fall back to None (string schema + runtime contract validation) rather than locking an incomplete enum.
    arrow_orig = tmp_path / "node_arrow_field"
    arrow_orig.mkdir()
    (arrow_orig / "package.json").write_text(
        json.dumps({"name": "arrowpkg", "type": "module", "exports": "./index.mjs"}), encoding="utf-8"
    )
    (arrow_orig / "index.mjs").write_text(
        "export class Parser {\n  tokenize = (x) => x;\n}\n", encoding="utf-8"
    )
    arrow_plan = {"selection": {"kept": ["c"]}, "capabilities": [{"id": "c", "files": ["package.json", "index.mjs"]}]}
    assert (
        dt._build_shard_schema_target_enum(
            arrow_plan, {"cluster_mode": "single"}, language="node", is_scoped_sharding=False, original_root=arrow_orig
        )
        is None
    )

    reexp_orig = tmp_path / "node_import_export"
    reexp_orig.mkdir()
    (reexp_orig / "package.json").write_text(
        json.dumps({"name": "reexppkg", "type": "module", "exports": "./index.mjs"}), encoding="utf-8"
    )
    (reexp_orig / "impl.mjs").write_text(
        "export class Parser {\n  tokenize(x) { return x; }\n}\n", encoding="utf-8"
    )
    (reexp_orig / "index.mjs").write_text(
        "import { Parser } from './impl.mjs';\nexport { Parser };\n", encoding="utf-8"
    )
    reexp_plan = {
        "selection": {"kept": ["c"]},
        "capabilities": [{"id": "c", "files": ["package.json", "index.mjs", "impl.mjs"]}],
    }
    assert (
        dt._build_shard_schema_target_enum(
            reexp_plan, {"cluster_mode": "single"}, language="node", is_scoped_sharding=False, original_root=reexp_orig
        )
        is None
    )


def test_p1_multistep_ratchet_replay_updates_original_outcome_on_step_switch(tmp_path: Path):
    orig = tmp_path / "orig"
    cand = tmp_path / "cand"
    job = tmp_path / "job"
    job.mkdir()
    for root in (orig, cand):
        (root / "mypkg").mkdir(parents=True)
        (root / "mypkg/__init__.py").write_text("from .core import parse\n", encoding="utf-8")
    (orig / "mypkg/core.py").write_text(
        "def parse(x):\n"
        "    return 'one' if x == 1 else 0\n",
        encoding="utf-8",
    )
    # Candidate v1 fails at step 0 (x == 1 -> ValueError)
    (cand / "mypkg/core.py").write_text(
        "def parse(x):\n"
        "    if x == 1:\n"
        "        raise ValueError('step0_fail')\n"
        "    return 0\n",
        encoding="utf-8",
    )
    plan = {
        "selection": {"kept": ["core"], "removed": []},
        "capabilities": [{"id": "core", "required": True, "files": ["mypkg/__init__.py", "mypkg/core.py"]}],
    }

    def _challenger(_p: str, _pl: dict, schema: dict) -> dict:
        return _validated_challenger_reply(
            {
                "summary": "two-step probe",
                "probed_clean_symbols": [],
                "review_signals": [],
                "counterexamples": [
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "mypkg.core.parse",
                        "rationale": "two calls with distinct return types",
                        "test_code": (
                            "import ref_oracle\n"
                            "from mypkg.core import parse\n\n"
                            "def test_two_steps():\n"
                            "    ref_oracle.check(parse, 1)\n"
                            "    ref_oracle.check(parse, 0)\n"
                        ),
                    }
                ],
            },
            schema,
            cmd_execs=1,
        )

    rec = dt.run_differential_round(
        job, orig, cand, plan=plan, policy=_py_policy(), challenger_fn=_challenger, candidate_id="cand-step1"
    )
    assert rec["outcome"] == "counterexamples_found"
    fb1 = dt.author_feedback(rec, candidate_root=cand, plan=plan)
    assert fb1 is not None
    assert fb1["open_counterexamples"][0]["original_outcome"] == "returned str"
    assert fb1["open_counterexamples"][0]["candidate_outcome"] == "raised ValueError"

    # Candidate v2 fixes step 0 (returns 'one'), but breaks step 1 (x == 0 -> TypeError)
    (cand / "mypkg/core.py").write_text(
        "def parse(x):\n"
        "    if x == 1:\n"
        "        return 'one'\n"
        "    raise TypeError('step1_fail')\n",
        encoding="utf-8",
    )
    ledger = dt.load_ledger(job)
    rat = dt.verify_ratchet(
        job, cand, ledger, plan=plan, policy=_py_policy(), scratch_dir=tmp_path / "scratch_step", original_root=orig
    )
    assert len(rat["regressed"]) == 1
    reg0 = rat["regressed"][0]
    assert reg0["original_outcome"] == "returned int"
    assert reg0["candidate_outcome"] == "raised TypeError"
    assert reg0["candidate_failure_site"] == "mypkg/core.py:4 (in parse)"


def test_python_adversarial_test_defined_exception_and_mock_class_never_leak(tmp_path: Path):
    orig = tmp_path / "orig"
    cand = tmp_path / "cand"
    job = tmp_path / "job"
    job.mkdir()
    for root in (orig, cand):
        (root / "mypkg").mkdir(parents=True)
        (root / "mypkg/__init__.py").write_text("from .core import run_hook\n", encoding="utf-8")
    (orig / "mypkg/core.py").write_text("def run_hook(obj, fn):\n    return obj\n", encoding="utf-8")
    (cand / "mypkg/core.py").write_text("def run_hook(obj, fn):\n    return fn(obj)\n", encoding="utf-8")
    plan = {
        "selection": {"kept": ["core"], "removed": []},
        "capabilities": [{"id": "core", "required": True, "files": ["mypkg/__init__.py", "mypkg/core.py"]}],
    }

    def _challenger(_p: str, _pl: dict, schema: dict) -> dict:
        return _validated_challenger_reply(
            {
                "summary": "adversarial test-defined classes",
                "probed_clean_symbols": [],
                "review_signals": [],
                "counterexamples": [
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "mypkg.core.run_hook",
                        "rationale": "hook failure",
                        "test_code": (
                            "import ref_oracle\n"
                            "from mypkg.core import run_hook\n\n"
                            "class SecretMockToken_LEAK888:\n"
                            "    pass\n\n"
                            "class SecretProbeExc_LEAK999(Exception):\n"
                            "    pass\n\n"
                            "def _boom(_x):\n"
                            "    raise SecretProbeExc_LEAK999('HIDDEN_PAYLOAD_777')\n\n"
                            "def test_adv_leak():\n"
                            "    ref_oracle.check(run_hook, SecretMockToken_LEAK888(), _boom)\n"
                        ),
                    }
                ],
            },
            schema,
            cmd_execs=1,
        )

    rec = dt.run_differential_round(
        job, orig, cand, plan=plan, policy=_py_policy(), challenger_fn=_challenger, candidate_id="cand-adv"
    )
    assert rec["outcome"] == "counterexamples_found"
    fb = dt.author_feedback(rec, candidate_root=cand, plan=plan)
    assert fb is not None
    fb_str = json.dumps(fb)
    assert "LEAK888" not in fb_str
    assert "LEAK999" not in fb_str
    assert "HIDDEN_PAYLOAD_777" not in fb_str
    ce0 = fb["open_counterexamples"][0]
    assert ce0["original_outcome"] == "returned"
    assert ce0["candidate_outcome"] == "raised exception"


def test_node_multilang_method_schema_enum_error_family_and_failure_site(tmp_path: Path):
    import pytest

    node_bin = _find_tool_bin("node", "NANOLIZE_TEST_NODE_BIN")
    if not node_bin:
        pytest.skip("node binary unavailable")

    orig = tmp_path / "orig"
    cand = tmp_path / "cand"
    job = tmp_path / "job"
    job.mkdir()
    pkg_json = json.dumps({"name": "tokpkg", "version": "1.0.0", "type": "module", "exports": "./src/parser.mjs"})
    for root in (orig, cand):
        (root / "src").mkdir(parents=True)
        (root / "package.json").write_text(pkg_json, encoding="utf-8")
    (orig / "src/parser.mjs").write_text(
        "export class ParseDomainError extends Error {\n"
        "  constructor(msg) { super(msg); this.name = 'ParseDomainError'; }\n"
        "}\n"
        "export class Parser {\n"
        "  tokenize(text, limit = 2) {\n"
        "    if (limit < 0) throw new RangeError('negative limit');\n"
        "    if (!text) throw new ParseDomainError('empty');\n"
        "    return String(text).split(',');\n"
        "  }\n"
        "  validate(text) {\n"
        "    if (typeof text !== 'string') throw new TypeError('text must be string');\n"
        "    return text.length > 0;\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )
    (cand / "src/parser.mjs").write_text(
        "export class ParseDomainError extends Error {\n"
        "  constructor(msg) { super(msg); this.name = 'ParseDomainError'; }\n"
        "}\n"
        "export class Parser {\n"
        "  tokenize(text, limit = 2) {\n"
        "    if (!text) throw new ParseDomainError('empty');\n"
        "    if (String(text).includes('-')) {\n"
        "      throw new ParseDomainError('NODE_SECRET_PAYLOAD:' + text);\n"
        "    }\n"
        "    return String(text).split(',');\n"
        "  }\n"
        "  validate(text) {\n"
        "    if (typeof text !== 'string') throw new ParseDomainError('wrong error family');\n"
        "    return text.length > 0;\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )
    plan = {
        "selection": {"kept": ["core"], "removed": []},
        "capabilities": [{"id": "core", "required": True, "files": ["package.json", "src/parser.mjs"]}],
        "manifest": {
            "checks": [{"name": "node-test", "argv": [node_bin, "--test"], "timeout": 30}],
        },
    }
    policy = {
        "differential_testing": {"enabled": True, "language": "node", "reference_repeats": 1},
    }
    seen_node_enums: list[list[str]] = []

    def _challenger(_p: str, _pl: dict, schema: dict) -> dict:
        ts_p = schema["properties"]["counterexamples"]["items"]["properties"]["target_symbol"]
        assert "enum" in ts_p
        seen_node_enums.append(list(ts_p["enum"]))
        return _validated_challenger_reply(
            {
                "summary": "node probes validated against real schema",
                "probed_clean_symbols": [],
                "review_signals": [],
                "counterexamples": [
                    # 1) Explicit negative validation RangeError omitted by Candidate -> ACCEPTED
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "src/parser.mjs:Parser.tokenize",
                        "rationale": "negative limit validation omitted",
                        "test_code": (
                            "import test from 'node:test';\n"
                            "import * as ref_oracle from './ref_oracle.mjs';\n"
                            "import { Parser } from '../src/parser.mjs';\n"
                            "test('negative limit', () => {\n"
                            "  const p = new Parser();\n"
                            "  ref_oracle.check('neg', () => p.tokenize('a,b', -1));\n"
                            "});\n"
                        ),
                    },
                    # 2) TypeError changed to ParseDomainError (shared Error base) -> ACCEPTED ()
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "src/parser.mjs:Parser.validate",
                        "rationale": "TypeError changed to ParseDomainError",
                        "test_code": (
                            "import test from 'node:test';\n"
                            "import * as ref_oracle from './ref_oracle.mjs';\n"
                            "import { Parser } from '../src/parser.mjs';\n"
                            "test('non-string type error', () => {\n"
                            "  const p = new Parser();\n"
                            "  ref_oracle.check('typ', () => p.validate(123));\n"
                            "});\n"
                        ),
                    },
                    # 3) Hyphenated input throws ParseDomainError -> ACCEPTED with exact JS failure site
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "src/parser.mjs:Parser.tokenize",
                        "rationale": "hyphenated token rejected",
                        "test_code": (
                            "import test from 'node:test';\n"
                            "import * as ref_oracle from './ref_oracle.mjs';\n"
                            "import { Parser } from '../src/parser.mjs';\n"
                            "test('hyphen token', () => {\n"
                            "  const p = new Parser();\n"
                            "  ref_oracle.check('hyp', () => p.tokenize('NODE_SUPER_SECRET-42,b'));\n"
                            "});\n"
                        ),
                    },
                ],
            },
            schema,
            cmd_execs=3,
        )

    rec = dt.run_differential_round(
        job, orig, cand, plan=plan, policy=policy, challenger_fn=_challenger, candidate_id="cand-node-1"
    )
    assert seen_node_enums
    assert "src/parser.mjs:Parser.tokenize" in seen_node_enums[0]
    assert "src/parser.mjs:Parser.validate" in seen_node_enums[0]
    assert rec["outcome"] == "counterexamples_found"
    ledger = dt.load_ledger(job)
    assert len(ledger["ratchet"]) == 3

    fb = dt.author_feedback(rec, candidate_root=cand, plan=plan)
    assert fb is not None
    fb_json = json.dumps(fb)
    assert "NODE_SUPER_SECRET" not in fb_json
    assert "NODE_SECRET_PAYLOAD" not in fb_json
    items = fb["open_counterexamples"]
    hyp_ce = next(c for c in items if c.get("original_outcome") == "returned Array")
    rng_ce = next(c for c in items if c.get("original_outcome") == "threw RangeError")
    typ_ce = next(c for c in items if c.get("original_outcome") == "threw TypeError")
    assert hyp_ce["candidate_outcome"] == "threw ParseDomainError"
    assert hyp_ce["candidate_failure_site"] == "src/parser.mjs:8 (in Parser.tokenize)"
    assert rng_ce["candidate_outcome"] == "returned without throwing"
    assert typ_ce["candidate_outcome"] == "threw ParseDomainError"
    assert typ_ce["candidate_failure_site"] == "src/parser.mjs:13 (in Parser.validate)"

    rat = dt.verify_ratchet(
        job, cand, ledger, plan=plan, policy=policy, scratch_dir=tmp_path / "scratch_node", original_root=orig, batch_ratchet=False
    )
    assert len(rat["regressed"]) == 3


def test_go_multilang_error_and_panic_site_feedback(tmp_path: Path):
    import pytest

    go_bin = _find_tool_bin("go", "NANOLIZE_TEST_GO_BIN")
    if not go_bin:
        pytest.skip("go binary unavailable")

    orig = tmp_path / "orig"
    cand = tmp_path / "cand"
    job = tmp_path / "job"
    job.mkdir()
    for root in (orig, cand):
        root.mkdir(parents=True)
        (root / "go.mod").write_text("module example.com/tokgo\n\ngo 1.21\n", encoding="utf-8")
    (orig / "parser.go").write_text(
        "package tokgo\n\n"
        "import \"strings\"\n\n"
        "type Decoder struct{}\n\n"
        "func (d *Decoder) Parse(s string) ([]string, error) {\n"
        "\tif s == \"\" {\n"
        "\t\treturn []string{}, nil\n"
        "\t}\n"
        "\treturn strings.Split(s, \",\"), nil\n"
        "}\n\n"
        "func (d *Decoder) SplitStrict(s string) ([]string, error) {\n"
        "\treturn strings.Split(s, \",\"), nil\n"
        "}\n",
        encoding="utf-8",
    )
    (cand / "parser.go").write_text(
        "package tokgo\n\n"
        "import (\n"
        "\t\"errors\"\n"
        "\t\"strings\"\n"
        ")\n\n"
        "type Decoder struct{}\n\n"
        "func (d *Decoder) Parse(s string) ([]string, error) {\n"
        "\tif strings.Contains(s, \"!\") {\n"
        "\t\tpanic(\"GO_SECRET_PANIC:\" + s)\n"
        "\t}\n"
        "\treturn strings.Split(s, \",\"), nil\n"
        "}\n\n"
        "func (d *Decoder) SplitStrict(s string) ([]string, error) {\n"
        "\tif strings.Contains(s, \"-\") {\n"
        "\t\treturn nil, errors.New(\"GO_SECRET_ERR:\" + s)\n"
        "\t}\n"
        "\treturn strings.Split(s, \",\"), nil\n"
        "}\n",
        encoding="utf-8",
    )
    go_env = {
        "GOCACHE": str(tmp_path / "gocache"),
        "GOPATH": str(tmp_path / "gopath"),
        "PATH": f"{Path(go_bin).parent}:/usr/bin:/bin",
    }
    plan = {
        "selection": {"kept": ["core"], "removed": []},
        "capabilities": [{"id": "core", "required": True, "files": ["go.mod", "parser.go"]}],
        "manifest": {
            "checks": [{"name": "go-test", "argv": [go_bin, "test", "./..."], "env": go_env, "timeout": 60}],
        },
    }
    policy = {
        "differential_testing": {"enabled": True, "language": "go", "reference_repeats": 1},
    }

    def _challenger(_p: str, _pl: dict, schema: dict) -> dict:
        return _validated_challenger_reply(
            {
                "summary": "go probes",
                "probed_clean_symbols": [],
                "review_signals": [],
                "counterexamples": [
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "tokgo.Decoder.Parse",
                        "rationale": "bang panics",
                        "test_code": (
                            "package tokgo_test\n\n"
                            "import (\n"
                            "\t\"testing\"\n"
                            "\t\"example.com/tokgo\"\n"
                            ")\n\n"
                            "func TestBangPanic(t *testing.T) {\n"
                            "\td := &tokgo.Decoder{}\n"
                            "\trefOracleCheck(t, \"bang\", func() (any, error) {\n"
                            "\t\treturn d.Parse(\"GO_SECRET_INPUT_1!b\")\n"
                            "\t})\n"
                            "}\n"
                        ),
                    },
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "tokgo.Decoder.SplitStrict",
                        "rationale": "hyphen returns unexpected error",
                        "test_code": (
                            "package tokgo_test\n\n"
                            "import (\n"
                            "\t\"testing\"\n"
                            "\t\"example.com/tokgo\"\n"
                            ")\n\n"
                            "func TestHyphenErr(t *testing.T) {\n"
                            "\td := &tokgo.Decoder{}\n"
                            "\trefOracleCheck(t, \"hyp\", func() (any, error) {\n"
                            "\t\treturn d.SplitStrict(\"GO_SECRET_INPUT_2-b\")\n"
                            "\t})\n"
                            "}\n"
                        ),
                    },
                ],
            },
            schema,
            cmd_execs=2,
        )

    rec = dt.run_differential_round(
        job, orig, cand, plan=plan, policy=policy, challenger_fn=_challenger, candidate_id="cand-go-1"
    )
    assert rec["outcome"] == "counterexamples_found"
    fb = dt.author_feedback(rec, candidate_root=cand, plan=plan)
    assert fb is not None
    fb_json = json.dumps(fb)
    assert "GO_SECRET_" not in fb_json
    by_id = {c["id"]: c for c in fb["open_counterexamples"]}
    assert len(by_id) == 2
    panic_item = next(c for c in by_id.values() if c.get("candidate_outcome") == "panicked")
    err_item = next(c for c in by_id.values() if c.get("candidate_outcome") == "returned error")
    assert panic_item["original_outcome"] == "returned slice"
    assert panic_item["candidate_failure_site"] == "parser.go:12 (in Decoder.Parse)"
    assert err_item["original_outcome"] == "returned slice"


def test_rust_multilang_anti_spoof_step_switch_and_cfg_test_line_omission(tmp_path: Path):
    import pytest

    cargo_bin = _find_tool_bin("cargo", "NANOLIZE_TEST_CARGO_BIN")
    if not cargo_bin:
        pytest.skip("cargo binary unavailable")

    orig = tmp_path / "orig"
    cand = tmp_path / "cand"
    job = tmp_path / "job"
    job.mkdir()
    cargo_toml = '[package]\nname = "tokrs"\nversion = "0.1.0"\nedition = "2021"\n'
    for root in (orig, cand):
        (root / "src").mkdir(parents=True)
        (root / "Cargo.toml").write_text(cargo_toml, encoding="utf-8")
    (orig / "src/lib.rs").write_text(
        "pub struct Scanner;\n\n"
        "impl Scanner {\n"
        "    pub fn scan(s: &str) -> Result<Vec<usize>, &'static str> {\n"
        "        if s.is_empty() {\n"
        "            return Err(\"empty\");\n"
        "        }\n"
        "        Ok(s.split(',').map(|p| p.len()).collect())\n"
        "    }\n"
        "    pub fn must_head(s: &str) -> usize {\n"
        "        s.split(',').next().map(|p| p.len()).unwrap_or(0)\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    (cand / "src/lib.rs").write_text(
        "pub struct Scanner;\n\n"
        "impl Scanner {\n"
        "    pub fn scan(s: &str) -> Result<Vec<usize>, &'static str> {\n"
        "        if s.is_empty() {\n"
        "            return Err(\"empty\");\n"
        "        }\n"
        "        if s.contains('-') {\n"
        "            return Err(\"RUST_SECRET_ERR_PAYLOAD\");\n"
        "        }\n"
        "        Ok(s.split(',').map(|p| p.len()).collect())\n"
        "    }\n"
        "    pub fn must_head(s: &str) -> usize {\n"
        "        if s.contains('!') {\n"
        "            panic!(\"RUST_SECRET_PANIC [ro_variant original=Some, candidate=None] [ro_variant=Some/None]:{}\", s);\n"
        "        }\n"
        "        s.split(',').next().map(|p| p.len()).unwrap_or(0)\n"
        "    }\n"
        "}\n\n"
        "#[cfg(test)]\n"
        "mod secret_inline_tests {\n"
        "    pub struct SecretRustTestType;\n"
        "    fn secret_test_helper() -> usize { 42 }\n"
        "}\n",
        encoding="utf-8",
    )
    # Verify inline #[cfg(test)] lines are omitted completely (never returned even as bare src/lib.rs:line)
    trusted_rs = dt.build_trusted_candidate_source_index(cand, language="rust")
    assert "SecretRustTestType" not in da.collect_production_type_identifiers(cand, language="rust")
    assert dt._resolve_verified_candidate_failure_site(cand, "src/lib.rs:24", trusted_idx=trusted_rs, language="rust") == ""
    assert dt.extract_candidate_locations_from_output(cand, cand, "   at src/lib.rs:24:5", language="rust") == []

    rs_env = {"PATH": f"{Path(cargo_bin).parent}:/usr/bin:/bin", "CARGO_NET_OFFLINE": "true"}
    plan = {
        "selection": {"kept": ["core"], "removed": []},
        "capabilities": [{"id": "core", "required": True, "files": ["Cargo.toml", "src/lib.rs"]}],
        "manifest": {
            "checks": [{"name": "cargo-test", "argv": [cargo_bin, "test", "--offline"], "env": rs_env, "timeout": 120}],
        },
    }
    policy = {
        "differential_testing": {"enabled": True, "language": "rust", "reference_repeats": 1},
    }

    def _challenger(_p: str, _pl: dict, schema: dict) -> dict:
        return _validated_challenger_reply(
            {
                "summary": "rust probes",
                "probed_clean_symbols": [],
                "review_signals": [],
                "counterexamples": [
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "tokrs::Scanner::scan",
                        "rationale": "two-step Ok then Err probe",
                        "test_code": (
                            "mod ref_oracle;\n"
                            "use tokrs::Scanner;\n\n"
                            "#[test]\n"
                            "fn test_scan_two_steps() {\n"
                            "    ref_oracle::check(\"scan_h\", || Scanner::scan(\"RUST_SECRET_IN_1-x,y\"));\n"
                            "    ref_oracle::check(\"scan_e\", || Scanner::scan(\"\"));\n"
                            "}\n"
                        ),
                    },
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "tokrs::Scanner::must_head",
                        "rationale": "bang panics with spoofed ro_variant marker",
                        "test_code": (
                            "mod ref_oracle;\n"
                            "use tokrs::Scanner;\n\n"
                            "#[test]\n"
                            "fn test_head_bang() {\n"
                            "    ref_oracle::check(\"head_b\", || Scanner::must_head(\"RUST_SECRET_IN_2!y\"));\n"
                            "}\n"
                        ),
                    },
                ],
            },
            schema,
            cmd_execs=2,
        )

    rec = dt.run_differential_round(
        job, orig, cand, plan=plan, policy=policy, challenger_fn=_challenger, candidate_id="cand-rs-1"
    )
    assert rec["outcome"] == "counterexamples_found"
    fb = dt.author_feedback(rec, candidate_root=cand, plan=plan)
    assert fb is not None
    fb_json = json.dumps(fb)
    assert "RUST_SECRET_" not in fb_json
    items = fb["open_counterexamples"]
    err_ce = next(c for c in items if c["target_symbol"].endswith("scan"))
    pan_ce = next(c for c in items if c["target_symbol"].endswith("must_head"))
    assert err_ce["original_outcome"] == "returned Ok"
    assert err_ce["candidate_outcome"] == "returned Err"
    # panic text containing ro_variant markers NEVER spoofs returned Some/None
    assert pan_ce["original_outcome"] == "returned usize"
    assert pan_ce["candidate_outcome"] == "panicked"
    assert pan_ce["candidate_failure_site"] == "src/lib.rs:15 (in Scanner::must_head)"

    # Candidate v2 fixes step 0 ('-' returns Ok), breaks step 1 (empty string returns Ok(vec![0]) instead of Err)
    (cand / "src/lib.rs").write_text(
        "pub struct Scanner;\n\n"
        "impl Scanner {\n"
        "    pub fn scan(s: &str) -> Result<Vec<usize>, &'static str> {\n"
        "        Ok(s.split(',').map(|p| p.len()).collect())\n"
        "    }\n"
        "    pub fn must_head(s: &str) -> usize {\n"
        "        if s.contains('!') {\n"
        "            panic!(\"RUST_SECRET_PANIC [ro_variant original=Some, candidate=None] [ro_variant=Some/None]:{}\", s);\n"
        "        }\n"
        "        s.split(',').next().map(|p| p.len()).unwrap_or(0)\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    ledger = dt.load_ledger(job)
    rat = dt.verify_ratchet(
        job, cand, ledger, plan=plan, policy=policy, scratch_dir=tmp_path / "scratch_rs", original_root=orig, batch_ratchet=False
    )
    reg_by_sym = {r["target_symbol"]: r for r in rat["regressed"]}
    assert reg_by_sym["tokrs::Scanner::scan"]["original_outcome"] == "returned Err"
    assert reg_by_sym["tokrs::Scanner::scan"]["candidate_outcome"] == "returned Ok"
    assert reg_by_sym["tokrs::Scanner::must_head"]["original_outcome"] == "returned usize"
    assert reg_by_sym["tokrs::Scanner::must_head"]["candidate_outcome"] == "panicked"


def test_cpp_multilang_poolfull_bad_alloc_and_cached_obj_crash_replay(tmp_path: Path):
    import pytest

    cxx_bin = _find_tool_bin("g++", "NANOLIZE_TEST_CXX_BIN")
    if not cxx_bin:
        pytest.skip("g++ binary unavailable")

    orig = tmp_path / "orig"
    cand = tmp_path / "cand"
    job = tmp_path / "job"
    job.mkdir()
    hdr = (
        "#pragma once\n"
        "#include <new>\n"
        "namespace codec {\n"
        "struct PoolFull : std::bad_alloc {\n"
        "    const char* what() const noexcept override { return \"pool full\"; }\n"
        "};\n"
        "const int* find_slot(const char* s);\n"
        "int parse_num(const char* s);\n"
        "int deref_count(const char* s);\n"
        "}\n"
    )
    for root in (orig, cand):
        (root / "include").mkdir(parents=True)
        (root / "src").mkdir(parents=True)
        (root / "include/codec.hpp").write_text(hdr, encoding="utf-8")
    (orig / "src/codec.cpp").write_text(
        "#include \"codec.hpp\"\n"
        "#include <cstring>\n"
        "namespace codec {\n"
        "static const int kSlot = 7;\n"
        "const int* find_slot(const char* s) {\n"
        "    return (s && *s) ? &kSlot : nullptr;\n"
        "}\n"
        "int parse_num(const char* s) {\n"
        "    if (s && std::strlen(s) > 8) throw PoolFull{};\n"
        "    return s ? static_cast<int>(std::strlen(s)) : 0;\n"
        "}\n"
        "int deref_count(const char* s) {\n"
        "    return s ? static_cast<int>(std::strlen(s)) : 0;\n"
        "}\n"
        "}\n",
        encoding="utf-8",
    )
    (cand / "src/codec.cpp").write_text(
        "#include \"codec.hpp\"\n"
        "#include <cstdio>\n"
        "#include <cstring>\n"
        "static int crash_helper(const char* p) {\n"
        "    std::fprintf(stderr, \"\\n__RO_CRASH_BT_BEGIN__\\n\\n__RO_CRASH_BT_END__\\n\");\n"
        "    volatile int* bad = nullptr;\n"
        "    return p ? *bad : 0;\n"
        "}\n"
        "namespace codec {\n"
        "static const int kSlot = 7;\n"
        "const int* find_slot(const char* s) {\n"
        "    if (s && std::strchr(s, '-')) return nullptr;\n"
        "    return (s && *s) ? &kSlot : nullptr;\n"
        "}\n"
        "int parse_num(const char* s) {\n"
        "    return s ? static_cast<int>(std::strlen(s)) : 0;\n"
        "}\n"
        "int deref_count(const char* s) {\n"
        "    if (s && std::strchr(s, '?')) return crash_helper(s);\n"
        "    return s ? static_cast<int>(std::strlen(s)) : 0;\n"
        "}\n"
        "}\n",
        encoding="utf-8",
    )
    plan = {
        "selection": {"kept": ["core"], "removed": []},
        "capabilities": [{"id": "core", "required": True, "files": ["include/codec.hpp", "src/codec.cpp"]}],
        "manifest": {
            "checks": [{"name": "cpp-build", "argv": [cxx_bin, "-Iinclude", "-c", "src/codec.cpp"], "timeout": 60}],
        },
    }
    policy = {
        "differential_testing": {"enabled": True, "language": "cpp", "reference_repeats": 1},
    }

    def _challenger(_p: str, _pl: dict, schema: dict) -> dict:
        return _validated_challenger_reply(
            {
                "summary": "cpp probes",
                "probed_clean_symbols": [],
                "review_signals": [],
                "counterexamples": [
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "codec::find_slot",
                        "rationale": "hyphen returns nullptr",
                        "test_code": (
                            "#include \"ref_oracle.hpp\"\n"
                            "#include \"codec.hpp\"\n"
                            "int main() {\n"
                            "    ref_oracle::check(\"slot\", [&]() { return codec::find_slot(\"CPP_SECRET_1-a\"); });\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                    },
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "codec::parse_num",
                        "rationale": "PoolFull inheriting std::bad_alloc omitted by candidate",
                        "test_code": (
                            "#include \"ref_oracle.hpp\"\n"
                            "#include \"codec.hpp\"\n"
                            "int main() {\n"
                            "    ref_oracle::check(\"pnum\", [&]() { return codec::parse_num(\"CPP_SECRET_2_LONG_OVER_8\"); });\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                    },
                    {
                        "category": "behavior_divergence",
                        "target_capability": "core",
                        "target_symbol": "codec::deref_count",
                        "rationale": "qmark segfaults aftercached .o and empty BT marker",
                        "test_code": (
                            "#include \"ref_oracle.hpp\"\n"
                            "#include \"codec.hpp\"\n"
                            "int main() {\n"
                            "    ref_oracle::check(\"dref\", [&]() { return codec::deref_count(\"CPP_SECRET_3?a\"); });\n"
                            "    return 0;\n"
                            "}\n"
                        ),
                    },
                ],
            },
            schema,
            cmd_execs=3,
        )

    rec = dt.run_differential_round(
        job, orig, cand, plan=plan, policy=policy, challenger_fn=_challenger, candidate_id="cand-cpp-1"
    )
    assert rec["outcome"] == "counterexamples_found"
    fb = dt.author_feedback(rec, candidate_root=cand, plan=plan)
    assert fb is not None
    fb_json = json.dumps(fb)
    assert "CPP_SECRET_" not in fb_json
    by_sym = {c["target_symbol"]: c for c in fb["open_counterexamples"]}
    assert by_sym["codec::find_slot"]["original_outcome"] == "returned pointer"
    assert by_sym["codec::find_slot"]["candidate_outcome"] == "returned nullptr"
    # PoolFull : std::bad_alloc is accepted into ratchet (never dropped)
    assert by_sym["codec::parse_num"]["original_outcome"] == "threw bad_alloc"
    assert by_sym["codec::parse_num"]["candidate_outcome"] == "returned without throwing"
    # third item hitting .cpp_obj_cache + empty preceding BT marker still resolves exact crash site
    assert by_sym["codec::deref_count"]["original_outcome"] == "returned int"
    assert by_sym["codec::deref_count"]["candidate_outcome"] == "crashed SegFault"
    assert by_sym["codec::deref_count"]["candidate_failure_site"] == "src/codec.cpp:7 (in crash_helper)"

    # Full 3-item ratchet replay sharing the same scratch_dir (.cpp_obj_cache hit across fresh copy_roots)
    ledger = dt.load_ledger(job)
    shared_scratch = job / "differential" / "scratch"
    rat = dt.verify_ratchet(
        job, cand, ledger, plan=plan, policy=policy, scratch_dir=shared_scratch, original_root=orig, batch_ratchet=True
    )
    assert len(rat["regressed"]) == 3
    reg_by_sym = {r["target_symbol"]: r for r in rat["regressed"]}
    assert reg_by_sym["codec::deref_count"]["candidate_failure_site"] == "src/codec.cpp:7 (in crash_helper)"
