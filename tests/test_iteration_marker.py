# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for repository iteration detection, zero-token marker stamping, and iteration >= 2 protections."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_execution as execution_fixture
from nanolize import (
    author_selfcheck,
    capabilities,
    code_size,
    execution,
    input_branch,
    iteration,
    prompts,
    repository,
    rewrite,
    rewrite_policy,
    token_count,
)

ITERATION_2_SENTENCES = (
    "Do not pack multiple statements, multiline signatures or code blocks onto a single long line, "
    "or strip useful type annotations, to save tokens.",
    "Merge duplicated logic and trivial wrappers freely, but do not collapse distinct responsibilities "
    "into one large monolithic function merely to save definition and call tokens.",
    "When further reductions would require such shortcuts rather than genuine structural simplification, "
    "keep the clearer implementation even if the advisory token target remains unmet.",
)


def _git(root: Path, *args: str, author_name: str = "Test", author_email: str = "test@example.com") -> str:
    done = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            f"user.name={author_name}",
            "-c",
            f"user.email={author_email}",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def _init_repo(root: Path, files: dict[str, str], *, subject: str = "Initial commit",
               author_name: str = "Test", author_email: str = "test@example.com") -> str:
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q")
    for rel, body in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    _git(root, "add", "--all")
    _git(root, "commit", "-qm", subject, author_name=author_name, author_email=author_email)
    return _git(root, "rev-parse", "HEAD")


class IterationDetectionTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nanolize-iter-detect-")))

    def test_tier1_explicit_marker_takes_precedence_and_rejects_non_int_or_symlink(self):
        repo = self.base / "r1"
        _init_repo(repo, {"pkg.py": "def f():\n    return 1\n"})
        self.assertEqual(iteration.detect_prior_iterations(repo), 0)

        (repo / ".nanolize.json").write_bytes(iteration.marker_bytes(1))
        self.assertEqual(iteration.detect_prior_iterations(repo), 1)

        (repo / ".nanolize.json").write_bytes(iteration.marker_bytes(3))
        self.assertEqual(iteration.detect_prior_iterations(repo), 3)

        # Explicit iterations == 0 stays 0 even when a Tier-2 legacy file exists.
        (repo / "README_NANO.md").write_text("# Nano\n", encoding="utf-8")
        (repo / ".nanolize.json").write_text('{"schema_version": 1, "iterations": 0}\n', encoding="utf-8")
        self.assertEqual(iteration.detect_prior_iterations(repo), 0)

        # Booleans, missing schema_version, and malformed payloads are rejected (never treated as int >= 1).
        (repo / ".nanolize.json").write_text('{"schema_version": 1, "iterations": true}\n', encoding="utf-8")
        self.assertEqual(iteration.detect_prior_iterations(repo), 0)
        (repo / ".nanolize.json").write_text('{"iterations": 1}\n', encoding="utf-8")
        self.assertIsNone(iteration.parse_marker_bytes(b'{"iterations": 1}\n'))
        self.assertEqual(iteration.detect_prior_iterations(repo), 0)
        (repo / ".nanolize.json").write_text("{not-json\n", encoding="utf-8")
        self.assertEqual(iteration.detect_prior_iterations(repo), 0)

        # A symlink at .nanolize.json is never followed.
        (repo / ".nanolize.json").unlink()
        (repo / "README_NANO.md").unlink()
        outside = self.base / "outside.json"
        outside.write_bytes(iteration.marker_bytes(2))
        (repo / ".nanolize.json").symlink_to(outside)
        self.assertEqual(iteration.detect_prior_iterations(repo), 0)

    def test_tier2_legacy_fuzzy_fallback_and_zero_false_positives_on_r0(self):
        clean = self.base / "clean"
        _init_repo(clean, {"src/app.py": "def run():\n    return 42\n", "docs/README_NANO.md": "nested doc only\n"})
        self.assertEqual(iteration.detect_prior_iterations(clean), 0)

        r_readme = self.base / "readme-nano"
        _init_repo(r_readme, {"app.py": "X = 1\n", "README_NANO.md": "# Nanolized\n"})
        self.assertEqual(iteration.detect_prior_iterations(r_readme), 1)

        r_report = self.base / "report-site"
        _init_repo(r_report, {"app.py": "X = 1\n", "nanolize-report-site.json": "{}\n"})
        self.assertEqual(iteration.detect_prior_iterations(r_report), 1)

        r_contracts = self.base / "contracts-dir"
        _init_repo(r_contracts, {"app.py": "X = 1\n", "tests/nanolize_contracts/test_app.py": "def test_x(): pass\n"})
        self.assertEqual(iteration.detect_prior_iterations(r_contracts), 1)

        r_recovered = self.base / "recovered-file"
        _init_repo(r_recovered, {"app.py": "X = 1\n", "tests/test_nanolize_recovered_core.py": "def test_x(): pass\n"})
        self.assertEqual(iteration.detect_prior_iterations(r_recovered), 1)

        r_commit_scope = self.base / "delivery-scope"
        _init_repo(
            r_commit_scope,
            {"app.py": "X = 1\n"},
            subject="Apply reviewed nanolization scope",
            author_name="nanolize",
            author_email="nanolize@localhost",
        )
        self.assertEqual(iteration.detect_prior_iterations(r_commit_scope), 1)

        r_commit_job = self.base / "delivery-job"
        _init_repo(
            r_commit_job,
            {"app.py": "X = 1\n"},
            subject="nanolize delivery of job 01234567 (completed)",
            author_name="nanolize",
            author_email="nanolize@localhost",
        )
        self.assertEqual(iteration.detect_prior_iterations(r_commit_job), 1)

        # Internal commit_plain_tree ("nanolize export") is NOT a delivery commit.
        plain_export = self.base / "plain-export"
        plain_export.mkdir()
        (plain_export / "app.py").write_text("X = 1\n", encoding="utf-8")
        repository.commit_plain_tree(plain_export)
        self.assertEqual(iteration.detect_prior_iterations(plain_export), 0)

    def test_input_branch_with_recovered_tests_preserves_underlying_iteration(self):
        # Critical invariant: on Iteration 1 (R0 -> R1), opening an input_branch and committing
        # test_nanolize_recovered_*.py before planning MUST still detect prior_iterations == 0.
        r0 = self.base / "upstream-r0"
        _init_repo(r0, {"core.py": "def add(a, b):\n    return a + b\n"})
        state_r0 = self.base / "state-r0"
        opened_r0 = input_branch.input_branch(r0, state_root=state_r0)
        wt_r0 = Path(opened_r0["path"])
        (wt_r0 / "test_nanolize_recovered_add.py").write_text(
            "from core import add\ndef test_add():\n    assert add(1, 2) == 3\n",
            encoding="utf-8",
        )
        input_branch.input_branch(
            wt_r0,
            commit=["test_nanolize_recovered_add.py"],
            message="Add the test files nanolize recovered",
        )
        self.assertEqual(iteration.detect_prior_iterations(wt_r0), 0)

        # Conversely, opening an input_branch on a delivered R1 repo preserves prior_iterations == 1.
        r1 = self.base / "delivered-r1"
        _init_repo(
            r1,
            {
                "core.py": "def add(a, b):\n    return a + b\n",
                ".nanolize.json": iteration.marker_bytes(1).decode("utf-8"),
            },
        )
        state_r1 = self.base / "state-r1"
        opened_r1 = input_branch.input_branch(r1, state_root=state_r1)
        self.assertEqual(iteration.detect_prior_iterations(opened_r1["path"]), 1)

    def test_contracts_branch_and_sibling_monorepo_package_have_zero_false_positives(self):
        # A nanolize/contracts-* branch stacking >10 designed-test commits on top of a recovered-test
        # commit over R0 must unwrap all preparation commits back to R0 (0).
        r0 = self.base / "contracts-r0"
        _init_repo(r0, {"core.py": "def f():\n    return 1\n"})
        _git(r0, "checkout", "-qb", "nanolize/contracts-demo")
        (r0 / "test_nanolize_recovered_f.py").write_text("def test_f(): pass\n", encoding="utf-8")
        _git(r0, "add", "--all")
        _git(r0, "commit", "-qm", "Add the test files nanolize recovered",
             author_name="nanolize", author_email="nanolize@localhost")
        for idx in range(12):
            p = r0 / "tests" / "nanolize_contracts" / f"test_leaf_{idx}.py"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("def test_x(): pass\n", encoding="utf-8")
            _git(r0, "add", "--all")
            _git(r0, "commit", "-qm", "Add designed leaf tests",
                 author_name="nanolize", author_email="nanolize@localhost")
        self.assertEqual(iteration.detect_prior_iterations(r0), 0)

        # In a monorepo, a delivery commit touching only packages/a must NOT mark untouched packages/b.
        mono = self.base / "mono"
        _init_repo(mono, {"packages/a/a.py": "A = 1\n", "packages/b/b.py": "B = 1\n"})
        (mono / "packages/a/a.py").write_text("A = 2\n", encoding="utf-8")
        _git(mono, "add", "packages/a/a.py")
        _git(mono, "commit", "-qm", "Apply reviewed nanolization scope",
             author_name="nanolize", author_email="nanolize@localhost")
        self.assertEqual(iteration.detect_prior_iterations(mono / "packages/a"), 1)
        self.assertEqual(iteration.detect_prior_iterations(mono / "packages/b"), 0)

        # Verify commit-based detection in a monorepo subdirectory (--full-tree) reads packages/a/.nanolize.json.
        (mono / "packages/a/.nanolize.json").write_bytes(iteration.marker_bytes(2))
        _git(mono, "add", "packages/a/.nanolize.json")
        head_mono = _git(mono, "commit", "-qm", "Stamp R2") or _git(mono, "rev-parse", "HEAD")
        self.assertEqual(iteration._detect_from_commit(mono, "packages/a", head_mono), 2)
        self.assertEqual(iteration._detect_from_commit(mono, "packages/b", head_mono), 0)

        # A merge commit bringing in .nanolize.json on a contracts branch is NEVER peeled away as prep-only.
        merged = self.base / "merge-r1"
        _init_repo(merged, {"core.py": "X = 1\n"})
        _git(merged, "checkout", "-qb", "side-r1")
        (merged / ".nanolize.json").write_bytes(iteration.marker_bytes(1))
        (merged / "core.py").write_text("X = 2\n", encoding="utf-8")
        _git(merged, "add", "--all")
        _git(merged, "commit", "-qm", "Deliver R1 on side branch")
        _git(merged, "checkout", "-q", "-")
        _git(merged, "merge", "--no-ff", "-qm", "Merge R1 delivery", "side-r1")
        _git(merged, "checkout", "-qb", "nanolize/contracts-merge")
        (merged / "tests" / "nanolize_contracts").mkdir(parents=True)
        (merged / "tests" / "nanolize_contracts" / "test_c.py").write_text("def test_c(): pass\n", encoding="utf-8")
        _git(merged, "add", "--all")
        _git(merged, "commit", "-qm", "Add designed leaf tests",
             author_name="nanolize", author_email="nanolize@localhost")
        self.assertEqual(iteration.detect_prior_iterations(merged), 1)

        # An invalid/option-like base_commit in an ancestor config.json is never passed as a Git option.
        bad_job = self.base / "bad-job"
        (bad_job / "worktree").mkdir(parents=True)
        sentinel = self.base / "should-not-be-created"
        (bad_job / "config.json").write_text(
            json.dumps({
                "job_dir": str(bad_job),
                "root": str(mono),
                "base_commit": f"--output={sentinel}",
            }),
            encoding="utf-8",
        )
        self.assertEqual(iteration.detect_prior_iterations(bad_job / "worktree"), 0)
        self.assertFalse(sentinel.exists())

        # A commit touching .nanolize.json or monorepo package README_NANO.md (or an empty commit) with a prep
        # subject is NEVER peeled away.
        sneaky = self.base / "sneaky-prep"
        _init_repo(sneaky, {"core.py": "X = 1\n", "packages/sub/app.py": "Y = 1\n"})
        _git(sneaky, "checkout", "-qb", "nanolize/contracts-sneaky")
        (sneaky / ".nanolize.json").write_bytes(iteration.marker_bytes(2))
        _git(sneaky, "add", ".nanolize.json")
        _git(sneaky, "commit", "-qm", "Add designed leaf tests")
        _git(sneaky, "commit", "--allow-empty", "-qm", "Add designed leaf tests")
        self.assertEqual(iteration.detect_prior_iterations(sneaky), 2)
        (sneaky / "packages/sub/README_NANO.md").write_text("# Nano\n", encoding="utf-8")
        _git(sneaky, "add", "packages/sub/README_NANO.md")
        _git(sneaky, "commit", "-qm", "Add designed leaf tests")
        self.assertEqual(iteration.detect_prior_iterations(sneaky / "packages/sub"), 1)


class Iteration1InvarianceAndIteration2ProtectionTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nanolize-invariance-")))

    def _sample_manifest(self) -> dict:
        return {
            "schema_version": 1,
            "name": "Demo",
            "goal": "Compute values cleanly",
            "capabilities": [
                {
                    "id": "core",
                    "label": "Core",
                    "description": "Compute values",
                    "required": True,
                    "paths": ["core.py"],
                }
            ],
            "checks": [
                {
                    "name": "unit",
                    "capabilities": ["core"],
                    "argv": [sys.executable, "-B", "tests/test_core.py"],
                    "inputs": ["tests/test_core.py"],
                    "compare": "exit",
                }
            ],
        }

    def test_iteration1_is_byte_for_byte_identical_to_main(self):
        r0 = self.base / "r0"
        _init_repo(
            r0,
            {
                "core.py": "def compute(x: int) -> int:\n    return x + 1\n",
                "tests/test_core.py": "from core import compute\nassert compute(2) == 3\n",
            },
        )
        plan = capabilities.plan_capabilities(r0, self._sample_manifest(), scope_preset="all")
        self.assertNotIn("prior_iterations", plan)
        self.assertNotIn("line_length_warning_limit", plan)

        # 1. policy_instructions & rewrite_policy invariance
        expected_policy = prompts.policy()
        self.assertEqual(rewrite_policy.rewrite_policy(), expected_policy)
        expected_instructions = [
            prompts.text("author.policy.objective"),
            *(item["requirement"] for item in expected_policy["requirements"]),
        ]
        self.assertEqual(rewrite_policy.policy_instructions(), expected_instructions)
        self.assertEqual(rewrite_policy.policy_instructions(prior_iterations=0), expected_instructions)
        for sentence in ITERATION_2_SENTENCES:
            self.assertNotIn(sentence, "\n".join(expected_instructions))

        # 2. contract.json invariance
        ws = self.base / "ws-r0"
        rewrite.make_workspace(ws, plan)
        contract_bytes = (ws / ".nanolize-rewrite" / "contract.json").read_bytes()
        contract_data = json.loads(contract_bytes.decode("utf-8"))
        self.assertNotIn("prior_iterations", contract_data)
        for sentence in ITERATION_2_SENTENCES:
            self.assertNotIn(sentence, contract_bytes.decode("utf-8"))

        # 3. author_prompt / runner_prompt invariance
        paths = rewrite.runner_paths(ws)
        prompt_via_runner = rewrite.runner_prompt(paths, controller=True)
        prompt_direct = rewrite.author_prompt(
            paths["worktree"],
            paths["plan_path"],
            controller=True,
        )
        self.assertEqual(prompt_via_runner.encode("utf-8"), prompt_direct.encode("utf-8"))
        for sentence in ITERATION_2_SENTENCES:
            self.assertNotIn(sentence, prompt_via_runner)

        # 4. Installed selfcheck.py (Python and Node) byte-for-byte identical to SCRIPT / SCRIPT_NODE
        author_selfcheck.install(ws, None, plan)
        installed_py = (ws / ".nanolize-rewrite" / "selfcheck.py").read_bytes()
        self.assertEqual(installed_py, author_selfcheck.SCRIPT.encode("utf-8"))

        node_repo = self.base / "r0-node"
        _init_repo(
            node_repo,
            {
                "package.json": '{"name": "demo", "version": "1.0.0"}\n',
                "src/index.ts": "export const add = (a: number, b: number): number => a + b;\n",
                "test/index.test.js": "console.log('ok');\n",
            },
        )
        node_manifest = {
            "schema_version": 1,
            "name": "NodeDemo",
            "goal": "Add numbers",
            "capabilities": [{"id": "core", "label": "Core", "required": True, "paths": ["src/index.ts"]}],
            "checks": [
                {
                    "name": "unit",
                    "capabilities": ["core"],
                    "argv": [sys.executable, "-c", "pass"],
                    "inputs": ["test/index.test.js"],
                    "compare": "exit",
                }
            ],
        }
        node_plan = capabilities.plan_capabilities(node_repo, node_manifest, scope_preset="all")
        ws_node = self.base / "ws-r0-node"
        rewrite.make_workspace(ws_node, node_plan)
        author_selfcheck.install(ws_node, None, node_plan)
        installed_node = (ws_node / ".nanolize-rewrite" / "selfcheck.py").read_bytes()
        self.assertEqual(installed_node, author_selfcheck.SCRIPT_NODE.encode("utf-8"))

    def test_iteration2_prompt_and_selfcheck_readonly_overlong_line_warning(self):
        long_docstring = '"""' + ("D" * 245) + "\n" + ("E" * 255) + '\n"""\n'
        long_comment = "# " + ("C" * 250) + "\n"
        r1 = self.base / "r1"
        _init_repo(
            r1,
            {
                ".nanolize.json": iteration.marker_bytes(1).decode("utf-8"),
                "core.py": long_docstring + long_comment + "def compute(x: int) -> int:\n    return x + 1\n",
                "tests/test_core.py": "from core import compute\nassert compute(2) == 3\n",
            },
        )
        plan = capabilities.plan_capabilities(r1, self._sample_manifest(), scope_preset="all")
        self.assertEqual(plan.get("prior_iterations"), 1)
        # Pure comments and pure docstrings > 240 chars must NOT inflate max_original_code_line above 200.
        self.assertEqual(plan.get("line_length_warning_limit"), 200)
        self.assertEqual(capabilities.replan(plan), {k: v for k, v in plan.items() if k != "operation_contract_digest"})

        ws = self.base / "ws-r1"
        rewrite.make_workspace(ws, plan)
        author_selfcheck.install(ws, None, plan)

        contract_text = (ws / ".nanolize-rewrite" / "contract.json").read_text(encoding="utf-8")
        prompt_text = rewrite.runner_prompt(rewrite.runner_paths(ws), controller=True)
        for sentence in ITERATION_2_SENTENCES:
            self.assertIn(sentence, contract_text)
            self.assertIn(sentence, prompt_text)

        # Write a draft with >240-char comment and >240-char docstring only: zero warnings, exit 0.
        (ws / "core.py").write_text(
            long_docstring + long_comment + "def compute(x: int) -> int:\n    return x + 1\n",
            encoding="utf-8",
        )
        done_clean = subprocess.run(
            [sys.executable, "-B", str(ws / ".nanolize-rewrite" / "selfcheck.py"), "--static"],
            cwd=ws,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(done_clean.returncode, 0, done_clean.stderr)
        report_clean = json.loads(done_clean.stdout)
        self.assertNotIn("line_length_warnings", report_clean)

        # Now add a packed 225-char code line: advisory warning emitted, exit status STILL 0!
        packed_code_line = "def compute(x: int) -> int: " + "; ".join(f"v{i} = x + {i}" for i in range(18)) + "; return v17"
        self.assertGreater(len(packed_code_line), 200)
        (ws / "core.py").write_text(
            long_docstring + long_comment + packed_code_line + "\n",
            encoding="utf-8",
        )
        done_warn = subprocess.run(
            [sys.executable, "-B", str(ws / ".nanolize-rewrite" / "selfcheck.py"), "--static"],
            cwd=ws,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(done_warn.returncode, 0, done_warn.stderr)
        report_warn = json.loads(done_warn.stdout)
        warnings = report_warn.get("line_length_warnings")
        self.assertIsNotNone(warnings)
        self.assertEqual(warnings["limit"], 200)
        self.assertEqual(warnings["count"], 1)
        self.assertEqual(
            iteration.code_line_lengths("# " + ("H" * 240) + "\n// " + ("S" * 240) + "\nresource \"x\" \"y\" {}\n", ".tf"),
            [(3, 19)],
        )
        self.assertEqual(warnings["lines"], [{"file": "core.py", "line": 5, "length": len(packed_code_line)}])

        # Verify max(200, max_original_code_line) when the input repo itself has a 232-char code line.
        r1_wide = self.base / "r1-wide"
        orig_wide_line = "RESULT = [" + ", ".join(f"{i}" for i in range(65)) + "]"
        self.assertGreater(len(orig_wide_line), 220)
        _init_repo(
            r1_wide,
            {
                ".nanolize.json": iteration.marker_bytes(1).decode("utf-8"),
                "core.py": orig_wide_line + "\n",
                "tests/test_core.py": "import core\nassert core.RESULT[0] == 0\n",
            },
        )
        wide_plan = capabilities.plan_capabilities(r1_wide, self._sample_manifest(), scope_preset="all")
        self.assertEqual(wide_plan.get("line_length_warning_limit"), len(orig_wide_line))

    def test_embedded_selfcheck_code_line_scanner_matches_iteration_module(self):
        namespace: dict = {}
        exec(author_selfcheck.LINE_LENGTH_CHECK, namespace)
        embedded = namespace["code_line_lengths"]
        samples = [
            (".py", '"""\n' + ("A" * 240) + "\u2028" + ("B" * 20) + '\n"""\n# ' + ("C" * 240) + "\nx = " + ("1 + " * 60) + "0\n"),
            (".ts", "/*\n" + ("C" * 240) + "\n*/\n// " + ("D" * 240) + "\n`pure template\n" + ("E" * 240) + "`\nexport const x = 1;\n"),
            (".rs", "// " + ("R" * 240) + '\nconst S: &\'static str = r#"\n' + ("M" * 240) + '\n"#;\n"\n' + ("N" * 240) + '"\nfn add(a: i32, b: i32) -> i32 { a + b }\n'),
            (".java", '"""\n' + ("J" * 240) + '\n"""\nclass A {}\n'),
            (".sh", "# " + ("S" * 240) + '\n"' + ("Q" * 240) + '"\necho ok\n'),
        ]
        for suffix, text in samples:
            self.assertEqual(embedded(text, suffix), iteration.code_line_lengths(text, suffix), suffix)
        # Verify U+2028 inside a Python docstring does not shift physical line numbers of following code.
        py_rows = iteration.code_line_lengths(samples[0][1], ".py")
        self.assertEqual([row for row, _ in py_rows], [5])
        # Verify Java text block and Rust &'static str + multiline raw/normal strings exclude interior literal lines.
        self.assertEqual([row for row, _ in iteration.code_line_lengths(samples[2][1], ".rs")], [2, 4, 7])
        self.assertEqual([row for row, _ in iteration.code_line_lengths(samples[3][1], ".java")], [4])


class ZeroTokenMarkerAndTwoStagePipelineTests(unittest.TestCase):
    setUp = execution_fixture.ExecutionTests.setUp
    git = execution_fixture.ExecutionTests.git
    write_runner = execution_fixture.ExecutionTests.write_runner
    controller = execution_fixture.ExecutionTests.controller
    selection = execution_fixture.ExecutionTests.selection
    private = execution_fixture.ExecutionTests.private
    control = execution_fixture.ExecutionTests.control
    read = execution_fixture.ExecutionTests.read
    explain = execution_fixture.ExecutionTests.explain
    direct_job = execution_fixture.ExecutionTests.direct_job

    def test_marker_has_zero_tokens_and_cannot_be_spoofed_by_author(self):
        marker_repo = self.base / "marker-size"
        _init_repo(
            marker_repo,
            {
                ".nanolize.json": iteration.marker_bytes(1).decode("utf-8"),
                "core.py": "VALUE = 1\n",
            },
        )
        orig_size = code_size.measure_code_size(marker_repo)
        self.assertNotIn(".nanolize.json", orig_size["inventory"])
        self.assertEqual(orig_size["excluded_files"][".nanolize.json"]["category"], "verifier_configuration")

        only_marker = self.base / "only-marker"
        only_marker.mkdir()
        (only_marker / ".nanolize.json").write_bytes(iteration.marker_bytes(1))
        only_size = code_size.measure_code_size(only_marker)
        self.assertEqual(
            (only_size["source_tokens"], only_size["configuration_tokens"], only_size["total_tokens"], only_size["complete"]),
            (0, 0, 0, True),
        )
        counted = token_count.count(only_marker)
        self.assertEqual((counted["source_tokens"], counted["configuration_tokens"], counted["total_tokens"]), (0, 0, 0))
        self.assertIn(".nanolize.json", counted["left_out"])

        # Candidate updating .nanolize.json from iterations=1 to iterations=2 still counts 0 tokens!
        (marker_repo / ".nanolize.json").write_bytes(iteration.marker_bytes(2))
        cand_size = code_size.measure_code_size(marker_repo, original=orig_size)
        self.assertEqual(cand_size["total_tokens"], orig_size["total_tokens"])
        self.assertNotIn(".nanolize.json", cand_size["inventory"])
        self.assertEqual(cand_size["excluded_files"][".nanolize.json"]["category"], "verifier_configuration")

        # Author-written .nanolize.json or .nanolize.json/... directory in authoring drafts is dropped.
        draft = self.base / "author-spoof"
        target = self.base / "target-spoof"
        draft.mkdir()
        shutil.copytree(marker_repo, target)
        (draft / "core.py").write_text("VALUE = 2\n", encoding="utf-8")
        (draft / ".nanolize.json").mkdir()
        (draft / ".nanolize.json" / "hidden.py").write_text("HIDDEN = 1\n", encoding="utf-8")
        integrated = rewrite.integrate(draft, target, [])
        self.assertIn(".nanolize.json/hidden.py", integrated["ignored_generated_files"])
        self.assertEqual((target / ".nanolize.json").read_bytes(), iteration.marker_bytes(2))

        # Spoofed/extra-key/duplicate-key/missing-schema .nanolize.json does NOT get zero-token exemption!
        for payload in (
            '{"schema_version": 1, "iterations": 1, "payload": "hidden configuration data"}\n',
            '{"iterations": 1}\n',
            '{"schema_version": 1, "iterations": "hidden", "iterations": 1}\n',
        ):
            spoof_repo = self.base / f"spoof-size-{abs(hash(payload))}"
            spoof_repo.mkdir(exist_ok=True)
            (spoof_repo / ".nanolize.json").write_text(payload, encoding="utf-8")
            spoof_size = code_size.measure_code_size(spoof_repo)
            self.assertIn(".nanolize.json", spoof_size["inventory"])
            self.assertGreater(spoof_size["configuration_tokens"], 0)

        # Protected or carried .nanolize.json (or .nanolize.json/nested) is left untouched by stamp_iteration_marker.
        kept_dir = self.base / "kept-marker"
        kept_dir.mkdir()
        (kept_dir / ".nanolize.json").write_text('{"custom": 1}\n', encoding="utf-8")
        self.assertIsNone(iteration.stamp_iteration_marker(kept_dir, 1, protected=[".nanolize.json"]))
        self.assertEqual((kept_dir / ".nanolize.json").read_text(encoding="utf-8"), '{"custom": 1}\n')
        # Even when unprotected, uncarried, and absent from the frozen baseline/plan, a regular non-marker
        # .nanolize.json is preserved across rewrite.integrate + stamp_iteration_marker and cannot be replaced
        # by an author-forged zero-token marker.
        unprot_target = self.base / "unprot-project-marker"
        unprot_target.mkdir()
        (unprot_target / ".nanolize.json").write_text('{"custom": 1}\n', encoding="utf-8")
        (unprot_target / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
        orig_custom_size = code_size.measure_code_size(unprot_target)
        self.assertIn(".nanolize.json", orig_custom_size["inventory"])
        unprot_draft = self.base / "unprot-draft"
        unprot_draft.mkdir()
        (unprot_draft / "core.py").write_text("VALUE = 2\n", encoding="utf-8")
        (unprot_draft / ".nanolize.json").write_bytes(iteration.marker_bytes(1))
        unprot_integrated = rewrite.integrate(unprot_draft, unprot_target, [])
        self.assertIn(".nanolize.json", unprot_integrated["ignored_generated_files"])
        self.assertEqual((unprot_target / ".nanolize.json").read_text(encoding="utf-8"), '{"custom": 1}\n')
        self.assertIsNone(iteration.stamp_iteration_marker(unprot_target, 0))
        self.assertEqual((unprot_target / ".nanolize.json").read_text(encoding="utf-8"), '{"custom": 1}\n')
        # Even if a candidate manually replaced a project-owned .nanolize.json with marker bytes, measure_code_size
        # against the original refuses the zero-token exemption.
        forged_cand = self.base / "forged-cand"
        shutil.copytree(unprot_target, forged_cand)
        (forged_cand / ".nanolize.json").write_bytes(iteration.marker_bytes(1))
        forged_size = code_size.measure_code_size(forged_cand, original=orig_custom_size)
        self.assertIn(".nanolize.json", forged_size["inventory"])
        self.assertGreater(forged_size["configuration_tokens"], 0)
        kept_sub = self.base / "kept-sub"
        (kept_sub / ".nanolize.json").mkdir(parents=True)
        (kept_sub / ".nanolize.json" / "LICENSE").write_text("Apache-2.0\n", encoding="utf-8")
        self.assertIsNone(iteration.stamp_iteration_marker(kept_sub, 1, protected=[".nanolize.json/LICENSE"]))
        self.assertTrue((kept_sub / ".nanolize.json" / "LICENSE").is_file())
        # Carried .nanolize.json/LICENSE and carried setup.cfg are preserved intact across rewrite.integrate(restore=False).
        draft_carried = self.base / "draft-carried"
        draft_carried.mkdir()
        (draft_carried / "core.py").write_text("VALUE = 3\n", encoding="utf-8")
        (kept_sub / "setup.cfg").write_text("[metadata]\nname = demo\n\n[tool:pytest]\naddopts = -q\n", encoding="utf-8")
        rewrite.integrate(draft_carried, kept_sub, [], carried=[".nanolize.json/LICENSE", "setup.cfg"], restore=False)
        self.assertIsNone(iteration.stamp_iteration_marker(kept_sub, 1, carried=[".nanolize.json/LICENSE"]))
        self.assertTrue((kept_sub / ".nanolize.json" / "LICENSE").is_file())
        self.assertIn("[metadata]", (kept_sub / "setup.cfg").read_text(encoding="utf-8"))

        # Submodules or preserved nonempty directories (e.g. vendor/) under .nanolize.json are never deleted.
        submod_dir = self.base / "submod-marker"
        (submod_dir / ".nanolize.json" / "sub").mkdir(parents=True)
        self.assertIsNone(
            iteration.stamp_iteration_marker(submod_dir, 1, submodules={".nanolize.json/sub": "a" * 40})
        )
        self.assertTrue((submod_dir / ".nanolize.json" / "sub").is_dir())
        vendor_dir = self.base / "vendor-marker"
        (vendor_dir / ".nanolize.json" / "vendor").mkdir(parents=True)
        (vendor_dir / ".nanolize.json" / "vendor" / "lib.py").write_text("LIB = 1\n", encoding="utf-8")
        self.assertIsNone(iteration.stamp_iteration_marker(vendor_dir, 1))
        self.assertTrue((vendor_dir / ".nanolize.json" / "vendor" / "lib.py").is_file())
        # Product job with .nanolize.json/LICENSE in original preserves it across integrate + stamp_iteration_marker.
        from nanolize import product_drafts
        prod_repo = self.base / "prod-marker-dir"
        prod_head = _init_repo(prod_repo, {"core.py": "X = 1\n", ".nanolize.json/LICENSE": "Apache-2.0\n"})
        prod_orig = product_drafts.Original(
            lambda *args: subprocess.check_output(["git", "-C", str(prod_repo), *args]),
            prod_head,
        )
        prod_draft = self.base / "prod-draft"
        shutil.copytree(prod_repo, prod_draft, ignore=shutil.ignore_patterns(".git"))
        (prod_draft / "core.py").write_text("X = 2\n", encoding="utf-8")
        prod_ctx = {"original": prod_orig, "unit": {"core.py", ".nanolize.json/LICENSE"}}
        rewrite.integrate(prod_draft, prod_repo, [], restore=False, product=prod_ctx)
        self.assertIsNone(iteration.stamp_iteration_marker(prod_repo, 1, product={"product": prod_ctx}))
        self.assertEqual((prod_repo / ".nanolize.json" / "LICENSE").read_text(encoding="utf-8"), "Apache-2.0\n")

        # Custom non-marker .nanolize.json, dangling symlink finding, and symlink in delivery_lacks are handled safely.
        custom_plan = {"size_measurement": {"inventory": {".nanolize.json": {"category": "configuration", "tokens": 5}}}}
        self.assertTrue(iteration.project_owns_marker(plan=custom_plan))
        dangling_orig = {"snapshot": {"files": {}, "findings": [{"path": ".nanolize.json", "kind": "dangling_symlink"}]}}
        self.assertTrue(iteration.project_owns_marker(original=dangling_orig))
        valid_plan = {"size_measurement": {"excluded_files": {".nanolize.json": {"category": "verifier_configuration"}}}}
        self.assertFalse(iteration.project_owns_marker(plan=valid_plan))

        from nanolize import delivery_lacks
        link_repo = self.base / "link-lacks"
        link_repo.mkdir()
        _git(link_repo, "init", "-q")
        (link_repo / "core.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        (link_repo / ".nanolize.json").symlink_to("missing-target")
        _git(link_repo, "add", "--all")
        _git(link_repo, "commit", "-qm", "Dangling marker link")
        h1 = _git(link_repo, "rev-parse", "HEAD")
        (link_repo / ".nanolize.json").unlink()
        _git(link_repo, "add", "--all")
        _git(link_repo, "commit", "-qm", "Removed link")
        h2 = _git(link_repo, "rev-parse", "HEAD")
        # Even after .nanolize.json dangling link was removed from worktree, base_commit h1 proves project owned it.
        self.assertTrue(iteration.project_owns_marker(link_repo, base_commit=h1))
        compared = delivery_lacks.compare({"git_head": h1, "selection": {"retained_files": ["core.py"]}}, link_repo, h2)
        self.assertEqual(compared["status"], "computed")
        self.assertIn(".nanolize.json", compared["other_files_gone"])

        # Product survey, job_tools.product._tracked, & measure_code_size(owned=...) exclude valid .nanolize.json markers.
        from nanolize import product_manifest
        from nanolize.job_tools import product as product_tool
        owned_size = code_size.measure_code_size(only_marker, owned=[".nanolize.json"])
        self.assertEqual(owned_size["total_tokens"], 0)
        self.assertNotIn(".nanolize.json", owned_size["inventory"])
        surveyed = product_manifest.survey(marker_repo)
        self.assertNotIn(".nanolize.json", surveyed["text"])
        self.assertNotIn(".nanolize.json", surveyed["carry"])
        self.assertNotIn(".nanolize.json", surveyed["tokens"])
        self.assertNotIn(".nanolize.json", product_tool._tracked(marker_repo))

    def test_two_stage_job_delivery_stamps_r1_then_detects_and_increments_r2(self):
        # Have the mock author write both capabilities so R1 delivers both core.py and extra.py.
        with self.runner.open("a", encoding="utf-8") as stream:
            stream.write("(root / 'extra.py').write_text('def export(v):\\n    return str(v)\\n')\n")
            stream.write(
                "(root / 'nanolize-report-mapping.json').write_text("
                "'{\"schema_version\":1,\"capabilities\":{\"core\":[\"core.py\"],\"extra\":[\"extra.py\"]}}\\n')\n"
            )
        # Stage 1: R0 -> R1 (executed under umask 0022 so stamped .nanolize.json permissions also pass job_debug.fork).
        import os
        from nanolize import job_debug
        self.assertEqual(iteration.detect_prior_iterations(self.root), 0)
        old_umask = os.umask(0o022)
        try:
            controller_r1 = self.controller(scope_preset="all")
            self.assertNotIn("prior_iterations", controller_r1.plan)
            job_r1, config_r1 = self.direct_job(controller_r1)
            execution._pipeline(config_r1)
            forked_r1 = job_debug.fork(config_r1["job_dir"])
            self.assertTrue((Path(forked_r1["fork"]) / "worktree" / ".nanolize.json").is_file())
        finally:
            os.umask(old_umask)
        status_r1 = controller_r1.status(job_r1["job_id"])
        self.assertIn(status_r1["status"], ("completed", "completed_with_gaps"), self.explain(status_r1))

        worktree_r1 = self.private(job_r1, "worktree")
        exported_r1 = Path(self.read(job_r1, "export.json")["path"])
        self.assertEqual((worktree_r1 / ".nanolize.json").read_bytes(), iteration.marker_bytes(1))
        self.assertEqual((exported_r1 / ".nanolize.json").read_bytes(), iteration.marker_bytes(1))

        # Verify R1 authoring workspace used unmodified Iteration-1 selfcheck.py and prompt.
        authoring_r1 = self.private(job_r1, "authoring")
        self.assertEqual(
            (authoring_r1 / ".nanolize-rewrite" / "selfcheck.py").read_bytes(),
            author_selfcheck.SCRIPT.encode("utf-8"),
        )

        # Stage 2: Take R1's exported delivery tree as a fresh standalone repo and run R1 -> R2!
        r1_standalone = self.base / "r1-standalone"
        shutil.copytree(exported_r1, r1_standalone, ignore=shutil.ignore_patterns(".git"))
        _git(r1_standalone, "init", "-q")
        _git(r1_standalone, "add", "--all")
        _git(r1_standalone, "commit", "-qm", "Delivered R1 tree")
        self.assertEqual(iteration.detect_prior_iterations(r1_standalone), 1)

        self.root = r1_standalone
        self.state = self.base / "state-r2"
        controller_r2 = self.controller(scope_preset="all")
        self.assertEqual(controller_r2.plan.get("prior_iterations"), 1)
        self.assertEqual(controller_r2.plan.get("line_length_warning_limit"), 200)

        job_r2, config_r2 = self.direct_job(controller_r2)
        execution._pipeline(config_r2)
        status_r2 = controller_r2.status(job_r2["job_id"])
        self.assertIn(status_r2["status"], ("completed", "completed_with_gaps"), self.explain(status_r2))

        authoring_r2 = self.private(job_r2, "authoring")
        contract_r2 = (authoring_r2 / ".nanolize-rewrite" / "contract.json").read_text(encoding="utf-8")
        for sentence in ITERATION_2_SENTENCES:
            self.assertIn(sentence, contract_r2)
        self.assertIn(
            "LINE_LENGTH_WARNING_LIMIT = 200",
            (authoring_r2 / ".nanolize-rewrite" / "selfcheck.py").read_text(encoding="utf-8"),
        )

        worktree_r2 = self.private(job_r2, "worktree")
        exported_r2 = Path(self.read(job_r2, "export.json")["path"])
        self.assertEqual((worktree_r2 / ".nanolize.json").read_bytes(), iteration.marker_bytes(2))
        self.assertEqual((exported_r2 / ".nanolize.json").read_bytes(), iteration.marker_bytes(2))


if __name__ == "__main__":
    unittest.main()
