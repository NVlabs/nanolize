# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Optional white-box leads share the existing verifier and cannot affect scoring."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from nanolize import controller_memory, differential_testing as dt, scopes
from nanolize.job_tools import authoring, joins, manage
from test_differential_optional_tools import _make_plan, _write_files


def signal(symbol, kind="shared_defect", prop="protocol"):
    return dict(target_symbol=symbol, kind=kind, property=prop)


def test_defaults_modes_and_strict_config():
    # Enabled differential_testing defaults review_invariants to True when dynamic_tests is True.
    assert dt.diff_test_config({"differential_testing": True})["review_invariants"] is True
    assert dt.diff_test_config({"differential_testing": False})["review_invariants"] is False
    assert (
        dt.diff_test_config({"differential_testing": {"enabled": True, "review_invariants": False}})[
            "review_invariants"
        ]
        is False
    )
    assert (
        dt.diff_test_config({"differential_testing": {"enabled": True, "dynamic_tests": False}})[
            "review_invariants"
        ]
        is False
    )
    for raw in (
        dict(enabled=False, review_invariants=True),
        dict(dynamic_tests=False, review_invariants=True),
        dict(review_invariants=1),
    ):
        with pytest.raises(ValueError):
            dt.diff_test_config({"differential_testing": raw})


def test_private_reexport_and_clean_filter(tmp_path):
    orig = _write_files(
        tmp_path / "original",
        {
            "pkg/__init__.py": "from .api import f as public\n",
            "pkg/api.py": "def f(x):\n    return x + 1\n\ndef g(x):\n    return x * 2\n",
        },
    )
    cand = _write_files(
        tmp_path / "candidate",
        {
            "pkg/__init__.py": "from .api import f as public\n",
            "pkg/api.py": "from ._impl import f\n\ndef g(x):\n    return x + x\n",
            "pkg/_impl.py": "def f(x):\n    return 1 + x\n",
        },
    )
    p = _make_plan(["pkg/__init__.py", "pkg/api.py", "pkg/_impl.py"])
    symptoms = [
        signal("pkg.api.f", "possible_improvement"),
        signal("pkg.public", "possible_improvement"),
        signal("pkg.api.g", "performance_lead", "allocation"),
        signal("pkg.invented"),
    ]
    clean = ["pkg.api.f", "pkg.public", "pkg.api.g"]

    def run(name, **settings):
        pol = {
            "differential_testing": dict(
                retry_empty_shards=False,
                streaming_wave2_retry=False,
                shards="auto",
                **settings,
            )
        }
        calls = []

        def challenge(prompt, payload, schema):
            calls.append((prompt, copy.deepcopy(schema)))
            return dict(
                result=dict(
                    counterexamples=[],
                    probed_clean_symbols=clean,
                    review_signals=symptoms,
                    summary="",
                ),
                status="completed",
                command_executions=1,
                runtime_command_executions=1,
            )

        job = tmp_path / name
        r = dt.run_differential_round(
            job, orig, cand, plan=p, policy=pol, candidate_id="c", challenger_fn=challenge
        )
        led = dt.load_ledger(job)
        assert len(calls) == 1 and not led["ratchet"]
        summary = dt.delivery_summary({"check_validation": pol}, job, r)
        return calls[0], r, led["rounds"][-1], summary

    plain_call, base, plain, summary = run("explicit_off", review_invariants=False)
    assert plain_call == (dt.challenger_prompt({}, fuzzing=False), dt.DIFF_CHALLENGER_SCHEMA)
    assert all("unverified_review_signals" not in x for x in (base, plain, summary))
    assert sorted(clean) == plain["stage_b_probed_targets"]
    (prompt, schema), r, record, report = run("default_on")
    assert run("opted_in", review_invariants=True)[0] == (prompt, schema)
    assert "review_signals" in prompt and "review_signals" in schema["required"]
    assert "review_signals" not in dt.DIFF_CHALLENGER_SCHEMA["properties"]
    assert record["stage_b_probed_targets"] == ["pkg.api.g"]
    assert record["unverified_review_signals"] == r["unverified_review_signals"]
    assert [h["target_symbol"] for h in report["unverified_review_signals"]] == [
        "pkg.api.f",
        "pkg.api.g",
    ]
    assert r["unverified_review_signals"][1]["capability"] == "core"
    for field in (
        "outcome",
        "completeness",
        "tool_statuses",
        "new_counterexamples",
        "ratchet_total",
        "ranking_ratchet_passed",
    ):
        assert r[field] == base[field]


def test_reject_bad_scope_invalid_and_duplicate_hints_across_waves():
    defs = {f"pkg.mod.f{i}": f"pkg/_impl.py:{i + 1}" for i in range(8)}
    defs["other.mod.f"] = "other.py:4"
    shards = {1: dict(shard=dict(assigned_modules=["pkg.mod"]))}

    def msg(wave, rows, **kwargs):
        return 1, wave, dict(parsed_resp=dict(review_signals=rows), **kwargs)

    bad = [
        signal("other.mod.f"),
        signal("pkg.mod.f0", prop="allocation"),
        dict(signal("pkg.mod.f1"), capability="forged"),
        signal("pkg.mod.f0()"),
    ]
    rows = [signal(s) for s in defs]
    records, blocked = dt._collect_review_signals(
        [
            msg(0, rows[4:], late_after_deadline=True),
            msg(1, bad),
            msg(2, rows[:2]),
            msg(3, rows[1:]),
        ],
        shards,
        defs,
        [],
        "python",
    )
    assert len(records) == 4 and blocked == set(list(defs)[:4])


def test_clean_withdrawal_is_persistent_until_new_evidence(tmp_path):
    old = dict(round=1, stage_b_probed_targets=["pkg.f", "pkg.g"])
    log = dict(rounds=[old, dict(round=2, withdrawn_clean_symbols=["pkg.f"])])

    def valid():
        return dt._valid_prior_probed_clean_symbols(
            log, tmp_path, current_round=4, language="python", surface_path_map={}
        )

    assert valid() == ["pkg.g"]
    log["rounds"].append(dict(old, round=3))
    assert valid() == ["pkg.f", "pkg.g"]


def test_grouped_feedback():
    items = [
        dict(id=str(i), capability="core", target_symbol="pkg.api.f", candidate_locations=[loc])
        for i, loc in enumerate(["pkg/a.py:1", "pkg/b.py:9", "pkg/b.py:2"])
    ]
    rec = dict(
        outcome="counterexamples_found",
        trusted_candidate_sources={"pkg/a.py": 14, "pkg/b.py": 10},
        open_counterexamples=items,
    )
    fb = dt.author_feedback(rec, plan=_make_plan(["pkg/a.py", "pkg/b.py"]))
    assert [x["id"] for x in fb["open_counterexamples"]] == ["0", "2", "1"]
    assert [(g["file"], g["issue_count"]) for g in fb["grouped_by_file"]] == [
        ("pkg/b.py", 2),
        ("pkg/a.py", 1),
    ]
    assert "verified fixes" in fb["note"]


def test_measured_gate_and_cap():
    hints = [
        dict(signal(f"pkg.fn{i}", "performance_lead", "repeated_work"), capability="core")
        for i in range(6)
    ]
    rec = dict(
        unverified_review_signals=[signal("pkg.bad"), dict(hints[1], property="other"), *hints]
    )

    def get(status="failed", delta=6, limit=5, owner="core", selected=None):
        finding = dict(slower_percent=delta, allowed_percent=limit, capabilities=[owner])
        return dt.measured_repair_leads(rec, dict(status=status, findings=[finding]), selected)

    assert len(get()["leads"]) == 4
    assert (
        get(status="passed") is None
        and get(owner="other") is None
        and get(selected=["other"]) is None
    )
    for d in [None, True, 5, 4, float("nan"), float("inf")]:
        assert get(delta=d) is None


@pytest.mark.parametrize(
    "role,mode,expected",
    [
        ("implement", "initial", False),
        ("repair", "behavior_repair", False),
        ("reviewer", "review", False),
        ("repair", authoring.SPEEDING, True),
        ("optimize", "task_optimization", True),
    ],
)
def test_author_role_gate(tmp_path, monkeypatch, role, mode, expected):
    perf = dict(
        status="failed", findings=[dict(capabilities=["core"], slower_percent=8, allowed_percent=5)]
    )
    differential = dict(
        unverified_review_signals=[
            dict(signal("pkg.fn", "performance_lead", "allocation"), capability="core")
        ]
    )
    ctx = SimpleNamespace(
        job_dir=tmp_path,
        checkpoint=dict(attempt=1),
        config={},
        state=SimpleNamespace(progress={}),
        read=lambda name: {},
        bound=dict(differential=differential, performance=perf),
    )
    handoff = dict(previous_attempt=None, current=dict(draft_matches_candidate=True))
    monkeypatch.setattr(
        controller_memory,
        "feedback",
        Mock(return_value=dict(handoff=handoff, repair_history=[], repair_context={})),
    )
    for key, val in dict(
        _replayed=False,
        _observed=dict(performance=copy.deepcopy(perf)),
        missing_imports=[],
        role_mode=mode,
        _policy={},
        _overlap=None,
        _refinement=None,
    ).items():
        monkeypatch.setattr(authoring, key, Mock(return_value=val))
    monkeypatch.setattr(joins, "told", Mock(return_value=None))
    monkeypatch.setattr(manage, "answered", Mock(return_value=[]))
    monkeypatch.setattr(scopes, "brief", Mock(return_value=None))
    monkeypatch.setattr(authoring.stages, "feedback", Mock(return_value={}))
    monkeypatch.setattr(
        authoring.performance_evidence, "repairs", Mock(return_value=dict(max=2, used=0))
    )
    monkeypatch.setattr(
        authoring.performance_evidence, "author_feedback", Mock(return_value=copy.deepcopy(perf))
    )
    result = authoring.request_feedback(
        ctx, dict(role=role, capabilities=["core"], issue_ids=[]), authoring=tmp_path
    )
    assert ("whitebox_leads" in result["performance"]) is expected


def test_reexport_and_first_body_line_keep_the_graph_owner():
    entry = SimpleNamespace(file_path="pkg/_impl.py", start_line=11)
    cone = SimpleNamespace(cand_entry=entry, contract_key="py:pkg.api:C.run", capability="math")
    defs = {
        "pkg.api.C.run": "pkg/_impl.py:12",
        "pkg.C.run": "pkg/_impl.py:12",
        "pkg._impl.C.run": "pkg/_impl.py:11",
    }
    rows = [signal("pkg.C.run", "performance_lead", "allocation"), signal("pkg.api.C.run")]
    hints, blocked = dt._collect_review_signals(
        [(1, 1, dict(parsed_resp=dict(review_signals=rows)))],
        {1: dict(shard={})},
        defs,
        [cone],
        "python",
    )
    assert hints[0]["capability"] == "math"
    assert blocked == set(defs)


def test_node_file_and_contract_are_aliases_without_blocking_sibling():
    entry = SimpleNamespace(file_path="src/a.ts", start_line=11)
    cone = SimpleNamespace(
        orig_entry=entry, cand_entry=entry, contract_key="ts:src/a:normalize", capability="core"
    )
    defs = {"src/a:normalize": "src/a.ts:11", "src/b:normalize": "src/b.ts:11"}
    msg = dict(parsed_resp=dict(review_signals=[signal("src/a.ts:normalize")]))
    _, blocked = dt._collect_review_signals(
        [(1, 1, msg)], {1: dict(shard={})}, defs, [cone], "node"
    )
    assert blocked == {"src/a.ts:normalize", "src/a:normalize"}


@pytest.mark.parametrize("value,regression", [(1, False), (0, True)])
def test_signal_cannot_waive_a_real_difference_or_claim_success(tmp_path, value, regression):
    orig = _write_files(
        tmp_path / "orig", {"pkg/__init__.py": "", "pkg/api.py": "def f(x):\n    return x + 1\n"}
    )
    cand = _write_files(
        tmp_path / "cand",
        {"pkg/__init__.py": "", "pkg/api.py": f"def f(x):\n    return {value} + x\n"},
    )
    plan = _make_plan(["pkg/__init__.py", "pkg/api.py"])
    probe = dict(
        target_symbol="pkg.api.f",
        target_capability="core",
        category="behavior_divergence",
        rationale="Check public return",
        test_code="import ref_oracle\nfrom pkg.api import f\ndef test_value():\n    ref_oracle.check(f,2)\n",
    )
    config = dict(
        review_invariants=True,
        retry_empty_shards=False,
        shards="auto",
    )

    def challenge(prompt, payload, schema):
        return dict(
            counterexamples=[probe],
            summary="",
            review_signals=[signal("pkg.api.f")],
            probed_clean_symbols=[],
        )

    result = dt.run_differential_round(
        tmp_path / "job",
        orig,
        cand,
        plan=plan,
        policy={"differential_testing": config},
        candidate_id="candidate",
        challenger_fn=challenge,
    )
    ledger = dt.load_ledger(tmp_path / "job")
    assert len(result["unverified_review_signals"]) == 1
    assert not ledger["rounds"][0].get("stage_b_probed_targets")
    assert result["tool_statuses"]["whitebox_audit"] == "executed"
    assert result["outcome"] == ("counterexamples_found" if regression else "converged")
    assert result["ratchet_total"] == result["new_counterexamples"] == int(regression)
    assert result["ranking_ratchet_passed"] == 0


def test_no_graph_owners_scope_and_private_split():
    plan = _make_plan(["pkg/api.py"])
    defs = {
        "pkg.api.f": "pkg/api.py:3",
        "pkg.api.g": "pkg/_impl.py:7",
        "unrelated.x": "unknown.py:3",
    }
    rows = [signal(s, "performance_lead", "allocation") for s in defs]

    def get(caps):
        resp = dict(parsed_resp=dict(review_signals=rows))
        shard = dict(shard=dict(assigned_capabilities=caps))
        return dt._collect_review_signals(
            [(1, 1, resp)], {1: shard}, defs, [], "python", plan=plan
        )[0]

    assert [r["capability"] for r in get(["core"])] == ["core", "core"]
    assert get(["unrelated"]) == []
    plan["capabilities"].append(dict(id="extra", files=["pkg/extra.py"]))
    assert len(get(["core"])) == 2
    plan["selection"]["kept"].append("extra")
    assert [r["target_symbol"] for r in get(["core"])] == ["pkg.api.f"]
    assert "capability" not in get([])[1]


@pytest.mark.parametrize(
    "member", ["__getitem__", "__len__", "__iter__", "__eq__", "__call__", "__enter__", "__exit__"]
)
def test_public_protocol_methods_only(member):
    names = [
        "pkg.api.Box." + member,
        "pkg.api.Box._impl",
        "pkg._api.Box." + member,
        "pkg.api.Box.__dict__",
    ]
    defs = {s: f"pkg/api.py:{i + 1}" for i, s in enumerate(names)}
    reply = dict(parsed_resp=dict(review_signals=[signal(s) for s in names]))
    hints, blocked = dt._collect_review_signals(
        [(1, 1, reply)], {1: dict(shard={})}, defs, [], "python"
    )
    assert [h["target_symbol"] for h in hints] == [names[0]]
    assert blocked == {names[0]}


def test_wide_funnel_without_alignment_binds_performance(tmp_path):
    orig = _write_files(
        tmp_path / "orig",
        {
            "pkg/__init__.py": "",
            "pkg/api.py": "def f(x):\n    if x:\n        return 1\n    return 0\n",
        },
    )
    cand = _write_files(
        tmp_path / "cand",
        {"pkg/__init__.py": "", "pkg/api.py": "def f(x):\n    return int(bool(x))\n"},
    )
    plan = _make_plan(["pkg/__init__.py", "pkg/api.py"])

    def challenge(prompt, payload, schema):
        return dict(
            counterexamples=[],
            probed_clean_symbols=[],
            summary="",
            review_signals=[signal("pkg.api.f", "performance_lead", "algorithmic_cost")],
        )

    pol = dict(
        differential_testing=dict(
            api_checks=False,
            review_invariants=True,
            retry_empty_shards=False,
            streaming_wave2_retry=False,
        )
    )
    assert not dt.diff_test_config(pol)["codegraph_alignment"]["enabled"]
    result = dt.run_differential_round(
        tmp_path / "job",
        orig,
        cand,
        plan=plan,
        policy=pol,
        candidate_id="a",
        challenger_fn=challenge,
    )
    lead = dt.measured_repair_leads(
        result,
        dict(
            status="failed",
            findings=[dict(capabilities=["core"], slower_percent=9, allowed_percent=4)],
        ),
    )
    assert lead["leads"] == [
        dict(capability="core", target_symbol="pkg.api.f", property="algorithmic_cost")
    ]


def test_no_graph_or_hotspot_still_resolves_public_definitions(tmp_path, monkeypatch):
    from nanolize import differential_codegraph as graph

    shared = "class Box:\n    def __getitem__(self, i): return i\nasync def read(x): return x\n"
    orig = _write_files(
        tmp_path / "orig",
        {"pkg/__init__.py": "", "pkg/api.py": shared + "def fast_fn(x): return x + 1\n"},
    )
    cand = _write_files(
        tmp_path / "cand",
        {
            "pkg/__init__.py": "",
            "pkg/api.py": "from ._impl import fast_fn\n" + shared,
            "pkg/_impl.py": "def fast_fn(x): return sum([x, 1])\n",
        },
    )
    plan = _make_plan(["pkg/__init__.py", "pkg/api.py"])
    signals = [
        signal("pkg.api.fast_fn", "performance_lead", "allocation"),
        signal("pkg.api.Box.__getitem__", "possible_improvement"),
        signal("pkg.api.read"),
        signal("pkg.api.missing"),
    ]

    def challenge(prompt, payload, schema):
        return dict(
            counterexamples=[],
            summary="",
            probed_clean_symbols=[h["target_symbol"] for h in signals[:3]],
            review_signals=signals,
        )

    pol = dict(
        differential_testing=dict(
            review_invariants=True,
            api_checks=False,
            retry_empty_shards=False,
            streaming_wave2_retry=False,
        )
    )
    mock = Mock(side_effect=AssertionError("Unexpected external graph"))
    monkeypatch.setattr(graph, "align_dual_repo_call_cones", mock)
    r = dt.run_differential_round(
        tmp_path / "job",
        orig,
        cand,
        plan=plan,
        policy=pol,
        candidate_id="a",
        challenger_fn=challenge,
    )
    rec = dt.load_ledger(tmp_path / "job")["rounds"][0]
    assert not mock.called and not any(rec["surface_counts"].values())
    assert [x["target_symbol"] for x in r["unverified_review_signals"]] == [
        h["target_symbol"] for h in signals[:3]
    ]
    assert rec["stage_b_probed_targets"] == ["pkg.api.fast_fn"]
    assert r["unverified_review_signals"][0]["capability"] == "core"
    assert r["ratchet_total"] == 0 and r["outcome"] == "converged"


def test_empty_review_avoids_index_and_node_fallback_uses_exports_only(tmp_path, monkeypatch):
    from nanolize import differential_codegraph as graph

    root = _write_files(
        tmp_path / "candidate",
        {"src/api.ts": "export function f() {return 2}\nfunction helper() {return 3}"},
    )
    plan = _make_plan(["src/api.ts"])
    index = Mock(wraps=graph.candidate_files_for_codegraph)
    monkeypatch.setattr(graph, "candidate_files_for_codegraph", index)

    def collect(rows):
        return dt._collect_review_signals(
            [(1, 1, dict(parsed_resp=dict(review_signals=rows)))],
            {1: dict(shard={})},
            {},
            [],
            "node",
            plan,
            candidate_root=root,
        )

    assert collect([]) == ([], set()) and not index.called
    result, blocked = collect([signal("src/api.ts:f"), signal("src/api.ts:helper")])
    assert len(result) == 1 and blocked == {"src/api.ts:f"}
