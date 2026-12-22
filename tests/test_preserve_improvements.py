# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Tests for multi-language possible_improvement preservation hints and companion ratchet guards."""

from __future__ import annotations

from types import SimpleNamespace

from nanolize import differential_testing as dt
from test_differential_optional_tools import _make_plan, _write_files


def test_multilang_review_signals_node_go_cpp_and_module_group(tmp_path):
    # 1. Node/TS with module_group sharding, barrel re-exports, const exports, and exported class methods
    cand_node = _write_files(
        tmp_path / "cand_node",
        {
            "package.json": '{"name": "demo", "type": "module", "exports": {".": "./src/index.ts"}}\n',
            "src/index.ts": (
                'export {enableMap} from "./collections"\n'
                "export class Engine {\n"
                "  run(x: number) { return x + 1 }\n"
                "  private _secret() { return 0 }\n"
                "}\n"
                "const inst = new Engine()\n"
                "export const run: (x: number) => number = inst.run.bind(inst)\n"
                "function internalOnly() { return 42 }\n"
            ),
            "src/collections.ts": "export function enableMap() { return true }\n",
        },
    )
    plan_node = _make_plan(["src/index.ts", "src/core/old.ts"])
    cone_node = SimpleNamespace(
        orig_entry=SimpleNamespace(file_path="src/index.ts", start_line=1),
        cand_entry=SimpleNamespace(file_path="src/collections.ts", start_line=1),
        contract_key="ts:src/index:enableMap",
        capability="core",
    )
    shards_node = {
        2: {
            "shard": {
                "cluster_mode": "module_group",
                "assigned_capabilities": ["core"],
                "assigned_modules": ["src/collections.ts"],
            }
        }
    }
    resp_node = {
        "parsed_resp": {
            "review_signals": [
                {
                    "target_symbol": "src/index.ts:run",
                    "kind": "possible_improvement",
                    "property": "cleanup",
                    "guard_test_code": "import test from 'node:test';",
                },
                {
                    "target_symbol": "src/index.ts:Engine.run",
                    "kind": "possible_improvement",
                    "property": "protocol",
                    "guard_test_code": "",
                },
                {
                    "target_symbol": "src/index.ts:enableMap",
                    "kind": "shared_defect",
                    "property": "protocol",
                    "guard_test_code": "",
                },
                {
                    "target_symbol": "src/index.ts:internalOnly",
                    "kind": "possible_improvement",
                    "property": "other",
                    "guard_test_code": "",
                },
            ]
        }
    }
    rows_node, _ = dt._collect_review_signals(
        [(2, 1, resp_node)],
        shards_node,
        {},
        [cone_node],
        "node",
        plan=plan_node,
        candidate_root=cand_node,
        include_guard_code=True,
    )
    assert [r["target_symbol"] for r in rows_node] == [
        "src/index.ts:run",
        "src/index.ts:Engine.run",
        "src/index.ts:enableMap",
    ]
    assert rows_node[0]["capability"] == "core"
    assert rows_node[0]["_guard_test_code"] == "import test from 'node:test';"
    assert "_guard_test_code" not in rows_node[2]

    # 2. Go package-prefixed cone resolution (`demo.Get`) + C/C++ bare public function cone resolution (`c_parse`)
    cand_go = _write_files(
        tmp_path / "cand_go",
        {"lookup.go": "package demo\n\nfunc Get(s string) int { return len(s) }\n"},
    )
    plan_go = _make_plan(["lookup.go"])
    cone_go = SimpleNamespace(
        cand_entry=SimpleNamespace(file_path="lookup.go", start_line=3),
        contract_key="go:.:Get",
        capability="core",
    )
    rows_go, _ = dt._collect_review_signals(
        [(1, 1, {"parsed_resp": {"review_signals": [{"target_symbol": "demo.Get", "kind": "possible_improvement", "property": "protocol", "guard_test_code": ""}]}})],
        {1: {"shard": {"assigned_capabilities": ["core"]}}},
        {},
        [cone_go],
        "go",
        plan=plan_go,
        candidate_root=cand_go,
    )
    assert len(rows_go) == 1 and rows_go[0]["target_symbol"] == "demo.Get" and rows_go[0]["capability"] == "core"

    cone_cpp = SimpleNamespace(
        cand_entry=SimpleNamespace(file_path="parser.c", start_line=10),
        contract_key="cpp:c_parse(const char *)",
        capability="core",
    )
    rows_cpp, _ = dt._collect_review_signals(
        [(1, 1, {"parsed_resp": {"review_signals": [{"target_symbol": "c_parse", "kind": "possible_improvement", "property": "cleanup", "guard_test_code": ""}]}})],
        {1: {"shard": {"assigned_capabilities": ["core"]}}},
        {},
        [cone_cpp],
        "cpp",
        plan=_make_plan(["parser.c"]),
    )
    assert len(rows_cpp) == 1 and rows_cpp[0]["target_symbol"] == "c_parse" and rows_cpp[0]["capability"] == "core"


def test_improvement_guard_end_to_end_ratchet_and_author_feedback(tmp_path):
    # Original has a genuine state-cleanup bug on negative input AND an ordinary feature `double(x)`.
    orig = _write_files(
        tmp_path / "orig",
        {
            "pkg/__init__.py": "from .api import Tracker, double\n",
            "pkg/api.py": (
                "class Tracker:\n"
                "    def __init__(self):\n"
                "        self.active = False\n"
                "    def run(self, x):\n"
                "        self.active = True\n"
                "        if x < 0:\n"
                "            raise ValueError('neg')\n"
                "        self.active = False\n"
                "        return x + 1\n\n"
                "def double(x):\n"
                "    return x * 2\n"
            ),
        },
    )
    # Candidate-1 fixes Tracker.run cleanup via try/finally, but breaks `double(x)` (`x * 3`).
    cand = _write_files(
        tmp_path / "cand",
        {
            "pkg/__init__.py": "from .api import Tracker, double\n",
            "pkg/api.py": (
                "class Tracker:\n"
                "    def __init__(self):\n"
                "        self.active = False\n"
                "    def run(self, x):\n"
                "        self.active = True\n"
                "        try:\n"
                "            if x < 0:\n"
                "                raise ValueError('neg')\n"
                "            return x + 1\n"
                "        finally:\n"
                "            self.active = False\n\n"
                "def double(x):\n"
                "    return x * 3\n"
            ),
        },
    )
    plan = _make_plan(["pkg/__init__.py", "pkg/api.py"])
    policy = {
        "differential_testing": {
            "enabled": True,
            "review_invariants": True,
            "retry_empty_shards": False,
            "streaming_wave2_retry": False,
        }
    }

    valid_guard = (
        "import pytest\n"
        "from pkg import Tracker\n"
        "def test_cleanup_preserved():\n"
        "    t = Tracker()\n"
        "    with pytest.raises(ValueError):\n"
        "        t.run(-5)\n"
        "    assert t.active is False\n"
    )
    oracle_guard_must_veto = (
        "import ref_oracle\n"
        "from pkg import double\n"
        "def test_bad_oracle_guard():\n"
        "    ref_oracle.check(double, 4)\n"
    )
    noop_guard_must_reject = (
        "from pkg import Tracker\n"
        "def test_both_pass():\n"
        "    assert Tracker().run(2) == 3\n"
    )

    def challenge(_prompt, _payload, schema):
        assert "guard_test_code" in schema["properties"]["review_signals"]["items"]["required"]
        return {
            "counterexamples": [
                {
                    "target_capability": "core",
                    "target_symbol": "pkg.api.double",
                    "category": "behavior_divergence",
                    "rationale": "double multiplies by 3 instead of 2",
                    "test_code": (
                        "import ref_oracle\n"
                        "from pkg import double\n"
                        "def test_double():\n"
                        "    ref_oracle.check(double, 4)\n"
                    ),
                }
            ],
            "probed_clean_symbols": [],
            "review_signals": [
                {
                    "target_symbol": "pkg.api.Tracker.run",
                    "kind": "possible_improvement",
                    "property": "cleanup",
                    "guard_test_code": valid_guard,
                },
                {
                    "target_symbol": "pkg.api.double",
                    "kind": "possible_improvement",
                    "property": "numeric",
                    "guard_test_code": oracle_guard_must_veto,
                },
                {
                    "target_symbol": "pkg.api.Tracker",
                    "kind": "possible_improvement",
                    "property": "protocol",
                    "guard_test_code": noop_guard_must_reject,
                },
            ],
            "summary": "Verified 1 regression and 1 cleanup improvement.",
        }

    job_dir = tmp_path / "job"
    r1 = dt.run_differential_round(
        job_dir, orig, cand, plan=plan, policy=policy, candidate_id="cand-1", challenger_fn=challenge
    )
    assert r1["outcome"] == "counterexamples_found"
    assert r1["new_counterexamples"] == 1
    assert r1["ratchet_total"] == 2  # 1 open counterexample + 1 sealed improvement guard
    assert r1["ranking_ratchet_passed"] == 0

    # Zero test-code leakage into record / ledger / author_feedback
    for sig in r1["unverified_review_signals"]:
        assert "_guard_test_code" not in sig and "guard_test_code" not in sig

    fb1 = dt.author_feedback(r1, candidate_root=cand, plan=plan)
    assert fb1 is not None
    assert "improvements_to_preserve" in fb1
    guarded = [x for x in fb1["improvements_to_preserve"] if x["target_symbol"] == "pkg.api.Tracker.run"]
    assert len(guarded) == 1 and guarded[0]["ratchet_guarded"] is True
    assert "test_cleanup_preserved" not in str(fb1)
    assert "improvements_to_preserve lists candidate behaviors" in fb1["note"]

    # Bad repair (Candidate-2): fixes `double(x)` by copying Original's file verbatim (re-introducing Original's cleanup bug!)
    (cand / "pkg/api.py").write_text((orig / "pkg/api.py").read_text(encoding="utf-8"), encoding="utf-8")
    r2 = dt.run_differential_round(
        job_dir, orig, cand, plan=plan, policy=policy, candidate_id="cand-2", allow_discovery=False
    )
    assert r2["outcome"] == "counterexamples_found"
    assert r2["preserved_fix_regressed"] is True
    assert len(r2["open_counterexamples"]) == 1
    assert r2["open_counterexamples"][0]["id"] == "diff-guard-r1-01"
    assert r2["open_counterexamples"][0]["preserved_candidate_fix"] is True

    fb2 = dt.author_feedback(r2, candidate_root=cand, plan=plan)
    assert fb2 is not None
    assert fb2["open_counterexamples"][0]["preserved_candidate_fix"] is True
    assert "keep the previously verified candidate fix" in fb2["note"]

    # Good repair (Candidate-3): fixes `double(x)` AND preserves `try/finally` cleanup!
    (cand / "pkg/api.py").write_text(
        (
            "class Tracker:\n"
            "    def __init__(self):\n"
            "        self.active = False\n"
            "    def run(self, x):\n"
            "        self.active = True\n"
            "        try:\n"
            "            if x < 0:\n"
            "                raise ValueError('neg')\n"
            "            return x + 1\n"
            "        finally:\n"
            "            self.active = False\n\n"
            "def double(x):\n"
            "    return x * 2\n"
        ),
        encoding="utf-8",
    )
    r3 = dt.run_differential_round(
        job_dir, orig, cand, plan=plan, policy=policy, candidate_id="cand-3", allow_discovery=False
    )
    assert r3["outcome"] == "budget_exhausted"
    assert r3["ratchet_passed"] == r3["ratchet_total"] == 2
    assert dt.is_differential_cleared(r3)


def test_default_no_codegraph_multilang_namespace_aliases_and_drop_reasons(tmp_path):
    # 1. Go single-file -> multi-file split (`cones=[]`): `querypkg.Get`, `querypkg.Result.Get`, and `performance_lead`
    cand_go = _write_files(
        tmp_path / "cand_go_split",
        {
            "go.mod": "module example.com/querypkg\n\ngo 1.22\n",
            "lookup.go": (
                "// Comment mentioning package fake_comment_pkg should be ignored.\n"
                "package querypkg\n\n"
                "type Result struct{ Raw string }\n\n"
                "func Get(doc, path string) Result { return Result{Raw: doc} }\n\n"
                "func (r Result) Get(path string) Result { return r }\n"
            ),
            "parse.go": "package querypkg\n\nfunc Valid(doc string) bool { return len(doc) > 0 }\n",
        },
    )
    plan_go = {
        "name": "querypkg",
        "capabilities": [
            {"id": "querypkg", "files": [], "surface": "internal"},
            {"id": "query", "files": ["querypkg.go"], "surface": "external"},
        ],
        "selection": {"kept": ["querypkg", "query"], "retained_files": ["querypkg.go"]},
    }
    drops_go: dict[str, int] = {}
    rows_go, blocked_go = dt._collect_review_signals(
        [
            (
                1,
                1,
                {
                    "parsed_resp": {
                        "review_signals": [
                            {
                                "target_symbol": "querypkg.Get",
                                "kind": "possible_improvement",
                                "property": "protocol",
                                "guard_test_code": "",
                            },
                            {
                                "target_symbol": "querypkg.Result.Get",
                                "kind": "shared_defect",
                                "property": "shape",
                                "guard_test_code": "",
                            },
                            {
                                "target_symbol": "querypkg.Get",
                                "kind": "performance_lead",
                                "property": "allocation",
                                "guard_test_code": "",
                            },
                            {
                                "target_symbol": "querypkg.Missing",
                                "kind": "shared_defect",
                                "property": "other",
                                "guard_test_code": "",
                            },
                        ]
                    }
                },
            )
        ],
        {1: {"shard": {"assigned_capabilities": ["querypkg", "query"]}}},
        {},
        [],
        "go",
        plan=plan_go,
        candidate_root=cand_go,
        dropped_reasons=drops_go,
    )
    assert [r["target_symbol"] for r in rows_go] == [
        "querypkg.Get",
        "querypkg.Result.Get",
        "querypkg.Get",
    ]
    assert rows_go[0]["capability"] == "query"
    assert rows_go[0]["candidate_location"].startswith("lookup.go:")
    assert rows_go[2]["capability"] == "query"
    assert drops_go == {"unresolved_symbol": 1}
    assert "querypkg.Get" in blocked_go and "lookup.go:Get" in blocked_go
    leads_go = dt.measured_repair_leads(
        {"language": "go", "unverified_review_signals": rows_go},
        {"status": "failed", "findings": [{"capabilities": ["query"], "slower_percent": 18.0, "allowed_percent": 5.0}]},
    )
    assert leads_go is not None and leads_go["leads"] == [
        {"capability": "query", "target_symbol": "querypkg.Get", "property": "allocation"}
    ]

    # 2. Go cross-subpackage same-package-name collision safety (`alpha/util.go` vs `beta/util.go` both `package util`)
    cand_go_collision = _write_files(
        tmp_path / "cand_go_collision",
        {
            "go.mod": "module example.com/multi\n\ngo 1.22\n",
            "alpha/util.go": "package util\n\nfunc Parse(s string) int { return len(s) }\n",
            "beta/util.go": "package util\n\nfunc Parse(s string) int { return len(s) + 1 }\n",
        },
    )
    plan_go_collision = _make_plan(["alpha/util.go", "beta/util.go"])
    drops_collision: dict[str, int] = {}
    rows_col, _ = dt._collect_review_signals(
        [
            (
                1,
                1,
                {
                    "parsed_resp": {
                        "review_signals": [
                            {"target_symbol": "util.Parse", "kind": "shared_defect", "property": "protocol"},
                            {"target_symbol": "Parse", "kind": "shared_defect", "property": "protocol"},
                            {"target_symbol": "alpha.Parse", "kind": "possible_improvement", "property": "protocol"},
                        ]
                    }
                },
            )
        ],
        {1: {"shard": {"assigned_capabilities": ["core"]}}},
        {"Parse": "alpha/util.go:3"},
        [],
        "go",
        plan=plan_go_collision,
        candidate_root=cand_go_collision,
        dropped_reasons=drops_collision,
    )
    assert [r["target_symbol"] for r in rows_col] == ["alpha.Parse"]
    assert rows_col[0]["candidate_location"] == "alpha/util.go:3"
    assert drops_collision == {"ambiguous_symbol": 2}

    # 3. Node subpath `export const` arrow function + exported class method without `cones` (`cones=[]`)
    cand_node_sub = _write_files(
        tmp_path / "cand_node_sub",
        {
            "package.json": (
                '{"name": "idpkg", "type": "module", '
                '"exports": {".": "./index.js", "./sub": "./sub/index.js"}}\n'
            ),
            "index.js": (
                "export function makeId(n = 8) { return 'a'.repeat(n) }\n"
                "export class Generator {\n"
                "  next(n = 4) { return 'b'.repeat(n) }\n"
                "}\n"
            ),
            "sub/index.js": (
                "export const customMaker = (alphabet, size = 8) => {\n"
                "  return () => alphabet.slice(0, size)\n"
                "}\n"
            ),
        },
    )
    plan_node_sub = _make_plan(["index.js", "sub/index.js"])
    drops_node: dict[str, int] = {}
    rows_node_sub, _ = dt._collect_review_signals(
        [
            (
                1,
                1,
                {
                    "parsed_resp": {
                        "review_signals": [
                            {"target_symbol": "sub/index.js:customMaker", "kind": "shared_defect", "property": "shape"},
                            {
                                "target_symbol": "index.js:Generator.next",
                                "kind": "possible_improvement",
                                "property": "protocol",
                            },
                        ]
                    }
                },
            )
        ],
        {1: {"shard": {"assigned_capabilities": ["core"], "assigned_modules": ["index.js", "sub/index.js"]}}},
        {},
        [],
        "node",
        plan=plan_node_sub,
        candidate_root=cand_node_sub,
        dropped_reasons=drops_node,
    )
    assert [r["target_symbol"] for r in rows_node_sub] == [
        "sub/index.js:customMaker",
        "index.js:Generator.next",
    ]
    assert drops_node == {}

    # 4. Rust submodule (`crate::codec::Encoder::encode`) and C/C++ retained-header qualification (`include/codec.h::encode_block`)
    cand_rs = _write_files(
        tmp_path / "cand_rs",
        {
            "Cargo.toml": '[package]\nname = "demo_rs"\nversion = "0.1.0"\nedition = "2021"\n',
            "src/lib.rs": "pub mod codec;\n",
            "src/codec.rs": (
                "pub struct Encoder;\n"
                "impl Encoder {\n"
                "    pub fn encode(x: i32) -> i32 { x + 1 }\n"
                "}\n"
            ),
        },
    )
    plan_rs = _make_plan(["src/lib.rs", "src/codec.rs"])
    rows_rs, _ = dt._collect_review_signals(
        [
            (
                1,
                1,
                {
                    "parsed_resp": {
                        "review_signals": [
                            {
                                "target_symbol": "crate::codec::Encoder::encode",
                                "kind": "performance_lead",
                                "property": "allocation",
                            }
                        ]
                    }
                },
            )
        ],
        {1: {"shard": {"assigned_capabilities": ["core"], "assigned_modules": ["src/codec.rs"]}}},
        {},
        [],
        "rust",
        plan=plan_rs,
        candidate_root=cand_rs,
    )
    assert len(rows_rs) == 1 and rows_rs[0]["capability"] == "core"

    cand_cpp = _write_files(
        tmp_path / "cand_cpp",
        {
            "include/codec.h": "int encode_block(const char *src, int n);\n",
            "src/codec.c": '#include "codec.h"\nint encode_block(const char *src, int n) { return n; }\n',
        },
    )
    plan_cpp = _make_plan(["include/codec.h", "src/codec.c"])
    rows_cpp, _ = dt._collect_review_signals(
        [
            (
                1,
                1,
                {
                    "parsed_resp": {
                        "review_signals": [
                            {
                                "target_symbol": "include/codec.h::encode_block",
                                "kind": "possible_improvement",
                                "property": "cleanup",
                            }
                        ]
                    }
                },
            )
        ],
        {1: {"shard": {"assigned_capabilities": ["core"], "assigned_modules": ["src/codec.c"]}}},
        {},
        [],
        "cpp",
        plan=plan_cpp,
        candidate_root=cand_cpp,
    )
    assert (
        len(rows_cpp) == 1
        and rows_cpp[0]["capability"] == "core"
        and rows_cpp[0]["candidate_location"].startswith("src/codec.c:")
    )

    # 5. End-to-end `dropped_review_signal_reasons` in `run_differential_round` and `delivery_summary`
    orig_py = _write_files(
        tmp_path / "orig_py",
        {"pkg/__init__.py": "", "pkg/api.py": "def calc(x):\n    return x + 1\n"},
    )
    cand_py = _write_files(
        tmp_path / "cand_py",
        {"pkg/__init__.py": "", "pkg/api.py": "def calc(x):\n    return 1 + x\n"},
    )
    plan_py = _make_plan(["pkg/__init__.py", "pkg/api.py"])
    pol_py = {
        "differential_testing": {
            "enabled": True,
            "review_invariants": True,
            "retry_empty_shards": False,
            "streaming_wave2_retry": False,
        }
    }

    def challenge_py(_prompt, _payload, _schema):
        return {
            "counterexamples": [],
            "probed_clean_symbols": [],
            "review_signals": [
                {"target_symbol": "pkg.api.calc", "kind": "shared_defect", "property": "numeric"},
                {"target_symbol": "pkg.api.calc", "kind": "shared_defect", "property": "numeric"},
                {"target_symbol": "pkg.api.no_such_fn", "kind": "shared_defect", "property": "other"},
                {"target_symbol": "pkg.api.calc()", "kind": "shared_defect", "property": "other"},
            ],
            "summary": "Checked signals.",
        }

    job_py = tmp_path / "job_py"
    res_py = dt.run_differential_round(
        job_py, orig_py, cand_py, plan=plan_py, policy=pol_py, candidate_id="c1", challenger_fn=challenge_py
    )
    expected_drops = {"duplicate_signal": 1, "invalid_signal_schema": 1, "unresolved_symbol": 1}
    assert res_py["dropped_review_signal_reasons"] == expected_drops
    ledger_py = dt.load_ledger(job_py)
    assert ledger_py["rounds"][0]["dropped_review_signal_reasons"] == expected_drops
    summary_py = dt.delivery_summary({"check_validation": pol_py}, job_py, res_py)
    assert summary_py is not None and summary_py["dropped_review_signal_reasons"] == expected_drops


def test_same_symbol_distinct_exception_classes_and_rust_crate_name_signals(tmp_path):
    # 1. Same public entrypoint (`src/state.ts:Engine.apply`) with distinct concrete exception classes
    # (`TypeError` vs `RangeError` vs duplicate `RangeError` vs distinct `candidate_failure_site`)
    prop_type_err = {
        "target_symbol": "src/state.ts:Engine.apply",
        "target_capability": "core",
        "category": "behavior_divergence",
        "test_code": "test('type err', () => {})",
    }
    verd_type_err = {
        "accepted": True,
        "candidate_error_types": ["ExceptionMismatchError", "TypeError"],
        "candidate_outcome": "threw TypeError",
        "mismatch_axes": ["unexpected_exception_raised"],
    }
    prop_range_err = {
        "target_symbol": "src/state.ts:Engine.apply",
        "target_capability": "core",
        "category": "behavior_divergence",
        "test_code": "test('range err', () => {})",
    }
    verd_range_err = {
        "accepted": True,
        "candidate_error_types": ["ExceptionMismatchError", "RangeError"],
        "candidate_outcome": "threw RangeError",
        "mismatch_axes": ["unexpected_exception_raised"],
    }
    prop_range_dup = {
        "target_symbol": "src/state.ts:Engine.apply",
        "target_capability": "core",
        "category": "behavior_divergence",
        "test_code": "test('range dup', () => {})",
    }
    verd_range_dup = {
        "accepted": True,
        "candidate_error_types": ["ExceptionMismatchError", "RangeError"],
        "candidate_outcome": "threw RangeError",
        "mismatch_axes": ["unexpected_exception_raised"],
    }
    prop_range_other_site = {
        "target_symbol": "src/state.ts:Engine.apply",
        "target_capability": "core",
        "category": "behavior_divergence",
        "test_code": "test('range site 2', () => {})",
    }
    verd_range_other_site = {
        "accepted": True,
        "candidate_error_types": ["ExceptionMismatchError", "RangeError"],
        "candidate_outcome": "threw RangeError",
        "candidate_failure_site": "src/state.ts:94 (in Engine.apply)",
        "mismatch_axes": ["unexpected_exception_raised"],
    }
    selected, dropped = dt._select_diverse_accepted_proposals(
        [
            (1, prop_type_err, verd_type_err),
            (1, prop_range_err, verd_range_err),
            (1, prop_range_dup, verd_range_dup),
            (1, prop_range_other_site, verd_range_other_site),
        ],
        max_slots=5,
        max_per_symbol=1,
        max_per_module=2,
        language="node",
        orig_class_methods={},
        surface_path_map={"src/state.ts:Engine.apply": "src/state.ts"},
        def_id_by_alias={"src/state.ts:Engine.apply": "src/state.ts:20"},
        allow_orthogonal_second_axis=True,
    )
    assert [p["test_code"] for p, _, _ in selected] == [
        "test('type err', () => {})",
        "test('range err', () => {})",
        "test('range site 2', () => {})",
    ]
    assert dropped == 1

    # 2. Rust `Cargo.toml` package/lib crate-name prefix (`ver-pkg` -> `ver_pkg::RangeReq::parse` & root `ver_pkg::parse_chunk`)
    cand_rs_pkg = _write_files(
        tmp_path / "cand_rs_pkg",
        {
            "Cargo.toml": '[package]\nname = "ver-pkg"\nversion = "0.1.0"\nedition = "2021"\n',
            "src/lib.rs": (
                "pub mod ranges;\n"
                "pub use crate::ranges::RangeReq;\n"
                "pub fn parse_chunk(buf: &[u8]) -> usize { buf.len() }\n"
            ),
            "src/ranges.rs": (
                "pub struct RangeReq;\n"
                "impl RangeReq {\n"
                "    pub fn parse(text: &str) -> usize { text.len() }\n"
                "}\n"
            ),
        },
    )
    plan_rs_pkg = _make_plan(["src/lib.rs", "src/ranges.rs"])
    drops_rs_pkg: dict[str, int] = {}
    rows_rs_pkg, _ = dt._collect_review_signals(
        [
            (
                1,
                1,
                {
                    "parsed_resp": {
                        "review_signals": [
                            {
                                "target_symbol": "ver_pkg::RangeReq::parse",
                                "kind": "performance_lead",
                                "property": "algorithmic_cost",
                            },
                            {
                                "target_symbol": "ver_pkg::parse_chunk",
                                "kind": "shared_defect",
                                "property": "protocol",
                            },
                        ]
                    }
                },
            )
        ],
        {1: {"shard": {"assigned_capabilities": ["core"], "assigned_modules": ["src/lib.rs", "src/ranges.rs"]}}},
        {},
        [],
        "rust",
        plan=plan_rs_pkg,
        candidate_root=cand_rs_pkg,
        dropped_reasons=drops_rs_pkg,
    )
    assert [r["target_symbol"] for r in rows_rs_pkg] == [
        "ver_pkg::RangeReq::parse",
        "ver_pkg::parse_chunk",
    ]
    assert rows_rs_pkg[0]["capability"] == "core"
    assert drops_rs_pkg == {}
