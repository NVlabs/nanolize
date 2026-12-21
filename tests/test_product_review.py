# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The review of a product manifest: its readiness audit, its receipt, its Submit and its oracle.

A product manifest has no checks, so the audit asks none of it and has issues of its own, each one
certain to end a job at its freeze. Its review is always one nobody attends: the receipt carries
the submit code and what the job will render, and a submission that names no choice starts the
job. What gates such a job afterwards is its sealed product contract with a reference for a
command that is delivered, never the baseline of checks. Nothing here renders: jobs are submitted
and not launched.
"""
import http.client
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import product_sample
from nanolize import execution, execution_readiness, product_contract
from nanolize.capabilities import plan_capabilities
from nanolize.execution_readiness import (ReadinessBlocked, audit_execution_readiness, check_notes,
                                          require_execution_readiness)
from nanolize.execution_server import (ReviewServer, _code_digest, start_execution_review, stop_execution_review)

RUNNER = [sys.executable, "-c", "pass"]  # stands where a job's runner is named; nothing here calls it
CODE = "ABCD-EFGH-JKLM"
KEPT = {"salt": "5a" * 16, "sha256": _code_digest("5a" * 16, CODE)}


class Film(unittest.TestCase):
    """The sample film in a repository of its own, and a manifest that maps every source file of it."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / "film"
        product_sample.project(self.root)
        self.state = self.base / "state"
        self.block = json.loads(product_sample.PRODUCT.read_text())

    def manifest(self, **changes):
        made = {"schema_version": 1, "name": "Sample film", "goal": "Render the film", "checks": [],
                "capabilities": [
                    {"id": "product", "label": "The film", "required": True},
                    {"id": "unit-scenes", "label": "Scenes", "parent": "product",
                     "paths": ["src/common.h", "src/scene_a.c", "src/scene_b.c"]},
                    {"id": "unit-driver", "label": "Driver", "parent": "product", "paths": ["render.sh", "tools/score.py"]},
                    {"id": "unit-rest", "label": "Rest", "parent": "product",
                     "paths": ["src/unused_backend.c", "tools/preview.py"]}],
                "product": json.loads(json.dumps(self.block))}
        made.update(changes)
        return made

    def changed(self, command=1, **fields):
        """The manifest with fields of one command of its block replaced."""
        made = self.manifest()
        made["product"]["commands"][command].update(fields)
        return made

    def plan(self, manifest=None):
        return plan_capabilities(self.root, manifest or self.manifest())

    def controller(self, manifest=None, **options):
        return execution.ExecutionController(self.root, manifest or self.manifest(), self.state / "jobs",
                                             runner_argv=RUNNER, allow_execution=True, **options)

    def commit(self, files, force=False):
        """Write ``files`` (path -> text) into the film's repository and commit them (``force``: also at a
        path an ignore rule names)."""
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        for arguments in (("add", *(["--force"] if force else []), *files),
                          ("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "commit", "--quiet",
                           "-m", "More files")):
            subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)


class ReadinessTests(Film):
    def codes(self, manifest):
        audit = audit_execution_readiness(self.root, self.plan(manifest))
        self.assertEqual(audit["status"], "blocked" if audit["issues"] else "ready")
        return {issue["code"]: issue for issue in audit["issues"]}

    def test_a_product_manifest_is_ready_without_a_check(self):
        plan = self.plan()
        audit = audit_execution_readiness(self.root, plan)
        self.assertEqual((audit["status"], audit["issues"], audit["notes"]), ("ready", [], []))
        self.assertEqual(audit["operation"], "execution_readiness")
        leaves = ["unit-driver", "unit-rest", "unit-scenes"]
        self.assertEqual(audit["coverage"], {
            "selected_source_leaves": leaves, "covered_source_leaves": leaves, "uncovered_source_leaves": [],
            "exempted_source_leaves": [], "leaf_checks": {leaf: [] for leaf in leaves}, "usable_checks": [],
            "output_contract_checks": [], "retired_checks": [], "mixed_checks": [], "adaptations": {},
            "uninspected_checks": [], "product_commands": ["film-small", "film"]})
        self.assertEqual(audit["limitations"], execution_readiness.PRODUCT_LIMITATIONS)
        self.assertEqual(require_execution_readiness(self.root, plan), audit)  # refuses nothing, whatever the strategy
        self.assertEqual(check_notes(self.root, plan), [])

    def test_an_output_the_original_holds_is_no_output(self):
        found = self.codes(self.changed(outputs=["out/film-64.mp4", "docs/README.md"]))
        self.assertEqual(list(found), ["product_output_committed"])
        issue = found["product_output_committed"]
        self.assertEqual((issue["command"], issue["paths"]), ("film", ["docs/README.md"]))
        self.assertIn("Command film declares an output that is a file of the original, or a directory that holds one "
                      "(docs/README.md)", issue["detail"])
        # Also where the file is one the plan counts.
        self.assertEqual(self.codes(self.changed(0, outputs=["src/scene_a.c"]))["product_output_committed"]["command"],
                         "film-small")
        # And a directory of the original that holds a file is no place for an output either.
        for name in ("src", "docs"):
            found = self.codes(self.changed(outputs=[name]))
            self.assertEqual((list(found), found["product_output_committed"]["paths"]), (["product_output_committed"], [name]))

    def test_a_file_the_commit_holds_where_no_snapshot_lists_it_is_a_file_of_the_original(self):
        # Below build, dist, vendor or target a snapshot lists nothing, whatever the commit holds: a film that is
        # committed at its output's path there is exactly what the rule is for, and a program there is no missing one.
        self.commit({"build/film.mp4": "a committed film\n", "build/render.sh": "#!/bin/sh\n./render.sh\n",
                     "vendor/run": "#!/bin/sh\n./render.sh\n"}, force=True)
        found = self.codes(self.changed(outputs=["build/film.mp4"]))
        self.assertEqual(list(found), ["product_output_committed"])
        self.assertEqual(found["product_output_committed"]["paths"], ["build/film.mp4"])
        self.assertEqual(list(self.codes(self.changed(outputs=["vendor"]))), ["product_output_committed"])
        for program in ("./build/render.sh", "vendor/run"):
            with self.subTest(program=program):
                self.assertEqual(self.codes(self.changed(argv=[program, "64"])), {})
        self.assertEqual(list(self.codes(self.changed(argv=["./build/other.sh"]))), ["product_program_missing"])

    def test_the_rules_of_the_block_are_asked_without_a_plan_of_the_checkout_or_of_a_commit(self):
        from nanolize.execution_readiness import product_block_issues
        block = product_contract.normalize(self.block)
        self.assertEqual(product_block_issues(self.root, block), [])
        manifest = self.changed(outputs=["out/film-64.mp4", "docs/README.md", "render.sh/film.mp4"], argv=["./missing.sh"])
        found = product_block_issues(self.root, product_contract.normalize(manifest["product"]))
        self.assertEqual([(issue["code"], issue["command"], issue["paths"]) for issue in found],
                         [("product_output_below_file", "film", ["render.sh/film.mp4"]),
                          ("product_output_committed", "film", ["docs/README.md"]),
                          ("product_program_missing", "film", ["missing.sh"])])
        # They are the issues the review's audit names for that manifest, word for word.
        self.assertEqual(found, audit_execution_readiness(self.root, self.plan(manifest))["issues"])
        self.assertLessEqual({issue["code"] for issue in found}, execution_readiness.PRODUCT_FAILURES)

        def head():
            return subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, check=True, capture_output=True,
                                  text=True).stdout.strip()

        # Of a commit: what that commit holds decides, whatever the checkout holds now.
        before = head()
        self.commit({"out/film-64.mp4": "a committed film\n"}, force=True)
        codes = lambda **asked: [issue["code"] for issue in product_block_issues(self.root, block, **asked)]
        self.assertEqual(codes(), ["product_output_committed"])
        self.assertEqual(codes(head=head()), ["product_output_committed"])
        self.assertEqual(codes(head=before), [])
        # Files beside those Git lists (what a plan measured) are files of the original too.
        self.assertEqual(codes(head=before, files=["out/film-32.mp4"]), ["product_output_committed"])
        # A commit Git cannot list is no commit without files: nothing is said of it.
        with self.assertRaisesRegex(ValueError, "^Git lists no file of the commit " + "0" * 40):
            product_block_issues(self.root, block, head="0" * 40)

    def test_an_output_below_a_file_of_the_original_cannot_be_written(self):
        found = self.codes(self.changed(outputs=["render.sh/film.mp4"]))
        self.assertEqual(list(found), ["product_output_below_file"])
        self.assertEqual((found["product_output_below_file"]["command"], found["product_output_below_file"]["paths"]),
                         ("film", ["render.sh/film.mp4"]))
        # A directory of the original is where an output may lie.
        self.assertEqual(self.codes(self.changed(outputs=["docs/film.mp4"])), {})

    def test_a_program_the_original_does_not_hold_needs_a_build_step(self):
        found = self.codes(self.changed(argv=["./bin/render", "64"]))
        self.assertEqual(list(found), ["product_program_missing"])
        self.assertEqual((found["product_program_missing"]["command"], found["product_program_missing"]["paths"]),
                         ("film", ["bin/render"]))
        built = self.changed(argv=["./bin/render", "64"])
        built["product"]["build"] = [{"argv": ["make"]}]
        self.assertEqual(self.codes(built), {})  # a build step may make it: the freeze says
        for argv in (["./render.sh"], ["tools/../render.sh"], ["sh", "render.sh"], ["/bin/sh", "render.sh"],
                     ["python3", "tools/score.py"]):
            with self.subTest(argv=argv):
                self.assertEqual(self.codes(self.changed(argv=argv)), {})
        # A path that leads out of the tree names no program of the repository, with a build step or without.
        for manifest in (self.changed(argv=["../render.sh"]), built):
            manifest["product"]["commands"][1]["argv"] = ["tools/../../render.sh"]
            found = self.codes(manifest)
            self.assertEqual(list(found), ["product_program_missing"])
            self.assertIn("a path that leads out of the tree", found["product_program_missing"]["detail"])

    def test_a_manifest_that_maps_no_file_has_nothing_to_reduce(self):
        bare = self.manifest(capabilities=[{"id": "product", "label": "The film", "required": True}])
        found = self.codes(bare)
        self.assertIn("product_units_missing", found)
        self.assertEqual(found["product_units_missing"]["capabilities"], ["product"])

    def test_a_unit_is_a_capability_with_files_that_has_no_capability_below_it(self):
        nested = self.manifest()
        nested["capabilities"][1]["paths"] = ["src/common.h"]  # unit-scenes: now the parent of the two scenes
        nested["capabilities"] += [
            {"id": "unit-a", "label": "Scene a", "parent": "unit-scenes", "paths": ["src/scene_a.c"]},
            {"id": "unit-b", "label": "Scene b", "parent": "unit-scenes", "paths": ["src/scene_b.c"]}]
        audit = audit_execution_readiness(self.root, self.plan(nested))
        self.assertEqual(audit["status"], "ready")
        self.assertEqual(audit["coverage"]["selected_source_leaves"], ["unit-a", "unit-b", "unit-driver", "unit-rest"])

    def test_every_issue_of_a_product_manifest_refuses_and_names_its_command_to_the_owner(self):
        plan = self.plan(self.changed(outputs=["docs/README.md"], argv=["./bin/render"]))
        for advisory in (False, True):  # no job reports this as a gap, whatever its strategy makes of other issues
            with self.subTest(advisory=advisory), self.assertRaises(ReadinessBlocked) as caught:
                require_execution_readiness(self.root, plan, advisory=advisory)
            self.assertEqual(caught.exception.issues, {"product_output_committed": set(), "product_program_missing": set()})
            self.assertEqual(str(caught.exception),
                             "Execution readiness blocked: product_output_committed, product_program_missing")
            self.assertEqual(len(caught.exception.details), 2)
            self.assertTrue(all(detail.startswith("Command film ") for detail in caught.exception.details))
        self.assertLessEqual({"product_output_committed", "product_output_below_file", "product_program_missing",
                              "product_units_missing"}, execution_readiness.PRODUCT_FAILURES)

    def test_a_manifest_with_checks_is_audited_as_before(self):
        ordinary = self.manifest(checks=[{"name": "score", "argv": ["python3", "-B", "tools/score.py"], "compare": "output",
                                          "capabilities": ["unit-driver"]}])
        del ordinary["product"]
        audit = audit_execution_readiness(self.root, plan_capabilities(self.root, ordinary, scope_preset="all"))
        self.assertNotIn("product_commands", audit["coverage"])
        self.assertEqual(audit["limitations"], execution_readiness.LIMITATIONS)
        self.assertEqual({issue["code"] for issue in audit["issues"]}, {"selected_leaf_checks_missing"})
        self.assertEqual(audit["coverage"]["uncovered_source_leaves"], ["unit-rest", "unit-scenes"])


class OracleTests(Film):
    """What a product job is gated by where a job of checks is gated by its baseline."""

    def config(self):
        job = self.base / "job"
        (job / "product").mkdir(parents=True, exist_ok=True)
        return {"job_dir": str(job), "product": product_contract.normalize(self.block)}

    def reference(self, *names, digest="2" * 64):
        """A command's reference as the freeze keeps it: how many renders, and each output's digest."""
        return {"renders": 2, "outputs": {name: {"digest": digest, "frames": 48} for name in names}}

    def seal(self, config, **fields):
        sealed = {"match": "exact", "need": ["render.sh"],
                  "commands": {"film-small": {"tier": "probe", "reference": self.reference("out/film-32.mp4")},
                               "film": {"tier": "full", "reference": self.reference("out/film-64.mp4")}}, **fields}
        (Path(config["job_dir"]) / "product" / "contract.json").write_text(json.dumps(sealed))
        return sealed

    def refused(self, config):
        with self.assertRaises(execution.BaselineUnusable) as caught:
            execution._require_behavior_baseline(config, {}, stable_output=True)
        self.assertEqual(caught.exception.kind, "no_product_reference")
        self.assertIn("no sealed product contract with a reference for a full command", str(caught.exception))

    def test_a_sealed_contract_with_a_reference_for_a_full_command_is_the_oracle(self):
        config = self.config()
        self.refused(config)  # nothing sealed yet
        sealed = self.seal(config)
        self.assertEqual(product_contract.referenced(sealed, config["product"]), ["film"])
        self.assertIsNone(execution._require_behavior_baseline(config, {}, stable_output=True))
        self.assertIsNone(execution._require_behavior_baseline(config, {"checks": []}))
        self.seal(config, match="tolerance")  # a tolerance the freeze measured is an oracle too
        self.assertIsNone(execution._require_behavior_baseline(config, {}))

    def test_what_is_no_oracle(self):
        config = self.config()
        full = self.reference("out/film-64.mp4")
        for fields in ({"match": None}, {"match": "none"}, {"commands": {}}, {"commands": []},
                       # the probe alone is not delivered
                       {"commands": {"film-small": {"reference": self.reference("out/film-32.mp4")}}},
                       {"commands": {"film": {"reference": {}}}}, {"commands": {"film": {}}}, {"commands": {"film": None}},
                       {"commands": {"other": {"reference": full}}},
                       # a reference holds the digest of every output the command declares, and nothing stands in for it
                       {"commands": {"film": {"reference": self.reference("out/other.mp4")}}},
                       {"commands": {"film": {"reference": {"renders": 2, "outputs": {}}}}},
                       {"commands": {"film": {"reference": {"outputs": {"out/film-64.mp4": {"digest": ""}}}}}},
                       {"commands": {"film": {"reference": {"outputs": {"out/film-64.mp4": {"frames": 48}}}}}},
                       {"commands": {"film": {"reference": {"outputs": {"out/film-64.mp4": "2" * 64}}}}},
                       {"commands": {"film": {"reference": {"digests": []}}}}, {"commands": {"film": {"reference": [None]}}},
                       {"commands": {"film": {"reference": "unreproducible"}}}, {"commands": {"film": {"reference": True}}}):
            with self.subTest(fields=fields):
                self.assertEqual(product_contract.referenced(self.seal(config, **fields), config["product"]), [])
                self.refused(config)
        for text in ("{not json", "[" * 200000 + "]" * 200000, "[]", "null"):  # no reader takes it, or it is no record
            (Path(config["job_dir"]) / "product" / "contract.json").write_text(text)
            self.refused(config)
        for other in (None, [], "sealed", {}):
            self.assertEqual(product_contract.referenced(other, config["product"]), [])

    def test_a_job_of_checks_is_gated_by_its_baseline_as_before(self):
        job = self.base / "ordinary"
        job.mkdir()
        (job / "execution-readiness.json").write_text(json.dumps({"status": "blocked", "coverage": {}}))
        with self.assertRaises(execution.BaselineUnusable) as caught:
            execution._require_behavior_baseline({"job_dir": str(job)}, {"checks": []})
        self.assertEqual(caught.exception.kind, "no_behavior_contract")


class SubmitTests(Film):
    def selection(self, controller, **changes):
        return {"schema_version": 3, "manifest_sha256": controller.plan["manifest_sha256"], "retain_percent": 50,
                "locked": [], "excluded": [], **changes}

    def jobs(self):
        directory = self.state / "jobs" / "jobs"
        return sorted(path.name for path in directory.iterdir()) if directory.is_dir() else []

    def test_nothing_of_a_review_of_checks_refuses_a_product_job(self):
        controller = self.controller()
        self.assertEqual(execution.submission_refusals(controller._config, controller._plan, self.root), [])
        # The same selection without the block is one nothing could verify.
        self.assertNotEqual(execution.submission_refusals(
            {key: value for key, value in controller._config.items() if key != "product"}, controller._plan, self.root), [])

    def test_the_whole_product_is_submitted_and_its_job_is_a_product_job(self):
        controller = self.controller()
        with patch.object(controller, "_launch"):
            job = controller.submit(self.selection(controller), "first")
        self.assertEqual(self.jobs(), [job["job_id"]])
        saved = json.loads((self.state / "jobs" / "jobs" / job["job_id"] / "config.json").read_text())
        self.assertEqual(saved["product"], product_contract.normalize(self.block))
        self.assertEqual(saved["strategy"], {"name": "product"})
        self.assertEqual(saved["selection"]["excluded"], [])
        self.assertTrue(product_contract.enabled(saved))
        self.assertNotIn("check_validation", saved)
        # Its first event says what happened: nothing was selected, the product's contract was taken whole.
        said = json.loads((self.state / "jobs" / "jobs" / job["job_id"] / "public.json").read_text())["events"]
        self.assertEqual([(event["phase"], event["message"]) for event in said],
                         [("queued", "The product's contract is taken as reviewed; waiting for an execution slot.")])

    def test_the_tools_of_a_job_of_checks_answer_blocked_in_it(self):
        from nanolize import job_tools
        controller = self.controller()
        with patch.object(controller, "_launch"):
            job = controller.submit(self.selection(controller), "tools")
        directory = self.state / "jobs" / "jobs" / job["job_id"]
        config = json.loads((directory / "config.json").read_text())
        self.assertEqual(product_contract.NOT_OF_PRODUCT, {"capture_baseline", "design_leaf_tests", "settle_untested",
                                                           "run_checks", "compare_behavior", "check_installation",
                                                           "compare_performance"})
        for name in sorted(product_contract.NOT_OF_PRODUCT):
            with self.subTest(tool=name):
                self.assertIsNotNone(job_tools.lookup(name))  # a tool the registry has, by this name
                answer = job_tools.invoke(config, name, {})
                self.assertEqual(answer["outcome"], "blocked")
                self.assertTrue(answer["reason"].startswith("This is a product job, which has no checks: " + name
                                                            + " has nothing to do in it."), answer)
        # Each call is on the job's record, and nothing else of the job changed.
        blocked = [json.loads(line) for line in (directory / "operations.jsonl").read_text().splitlines()]
        self.assertEqual([(line["tool"], line["status"]) for line in blocked if line.get("kind") == "op"],
                         [(name, "blocked") for name in sorted(product_contract.NOT_OF_PRODUCT)])
        # A tool such a job has is not refused for this, and no tool of another job is.
        self.assertIsNone(product_contract.tool_refusal(config, "create_workspace"))
        self.assertIsNone(product_contract.tool_refusal(config, "seal_contract"))
        ordinary = {key: value for key, value in config.items() if key != "product"}
        for name in sorted(product_contract.NOT_OF_PRODUCT):
            self.assertIsNone(product_contract.tool_refusal(ordinary, name))

    def test_two_submissions_that_differ_only_in_a_pin_are_one_job(self):
        controller = self.controller()
        with patch.object(controller, "_launch"):
            first = controller.submit(self.selection(controller), "plain")
            pinned = controller.submit(self.selection(controller, locked=["unit-rest"]), "pinned")
        self.assertNotEqual(first["job_id"], pinned["job_id"])  # two request keys: two jobs, of one selection
        saved = [json.loads((self.state / "jobs" / "jobs" / job["job_id"] / "config.json").read_text())["selection"]
                 for job in (first, pinned)]
        self.assertEqual(saved[0], saved[1])
        self.assertEqual(saved[0]["locked"], [])

    def test_a_file_a_unit_owns_is_a_file_of_the_commit(self):
        # Written after the commit, into a directory a unit maps, with a suffix that is no source's: it would be
        # owned and counted, and no export of the commit holds it.
        (self.root / "src" / "notes.hx").write_text("#define NOTE 1\n")
        mapped = self.manifest()
        mapped["capabilities"][1]["paths"] = ["src"]
        mapped["capabilities"][3]["paths"] = ["tools/preview.py"]
        with self.assertRaisesRegex(ValueError, "^A product manifest's units own, or it carries, files that the reviewed "
                                                "commit does not hold: src/notes.hx; commit them"):
            self.controller(mapped)
        self.commit({"src/notes.hx": "#define NOTE 1\n"})
        self.assertIn("src/notes.hx", self.controller(mapped).plan["inventory"])

    def test_a_selection_that_leaves_a_unit_out_is_refused(self):
        controller = self.controller()
        with patch.object(controller, "_launch"), self.assertRaisesRegex(ValueError, "^A product manifest has no selection"):
            controller.submit(self.selection(controller, excluded=["unit-rest"]), "second")
        self.assertEqual(self.jobs(), [])

    def test_a_manifest_the_audit_refuses_starts_no_job(self):
        controller = self.controller(self.changed(outputs=["docs/README.md"]))
        with patch.object(controller, "_launch"), self.assertRaises(ReadinessBlocked) as caught:
            controller.submit(self.selection(controller), "third")
        self.assertEqual(set(caught.exception.issues), {"product_output_committed"})
        self.assertEqual(self.jobs(), [])

    def test_a_submission_without_a_page_names_no_choice(self):
        controller = self.controller()
        server = ReviewServer(controller, auth_token="private-test-token-" + "A" * 48, document=b"<html>Review</html>",
                              submit=KEPT)
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def control(choice):
            connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=60)
            try:
                connection.request("POST", "/_control/submit", body=json.dumps({**choice, "submit_code": CODE}),
                                   headers={"Content-Type": "application/json",
                                            "Authorization": "Bearer " + server.control_token})
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()
        with patch.object(controller, "_launch"):
            status, refused = control({"excluded": ["unit-rest"]})
            self.assertEqual(status, 400, refused)
            self.assertIn("A product manifest has no selection", refused["detail"])  # said on the owner's channel
            self.assertEqual(self.jobs(), [])
            status, job = control({})  # nothing chosen: the whole product
            self.assertEqual(status, 202, job)
            again = control({"scope_preset": "core"})[1]  # either preset is the same selection, so the same job
            self.assertEqual(again["job_id"], job["job_id"])
            self.assertEqual(control({"scope_preset": "all"})[1]["job_id"], job["job_id"])
        self.assertEqual(self.jobs(), [job["job_id"]])
        saved = json.loads((self.state / "jobs" / "jobs" / job["job_id"] / "config.json").read_text())
        self.assertEqual((saved["strategy"], saved["selection"]["excluded"]), ({"name": "product"}, []))


class NeedSetTests(Film):
    """A manifest as it is generated: its units own what the render reads, and the rest is left out."""

    def need(self):
        return self.manifest(capabilities=[
            {"id": "product", "label": "The film", "required": True},
            {"id": "unit-scenes", "label": "Scenes", "parent": "product",
             "paths": ["src/common.h", "src/scene_a.c", "src/scene_b.c"]},
            {"id": "unit-driver", "label": "Driver", "parent": "product", "paths": ["render.sh", "tools/score.py"]}])

    def test_source_the_render_never_reads_is_no_gap_of_the_manifest(self):
        plan = self.plan(self.need())
        self.assertEqual(sorted(plan["inventory"]), sorted(product_sample.USED))
        self.assertEqual(plan["protected_files"], [])
        audit = audit_execution_readiness(self.root, plan)
        self.assertEqual((audit["status"], audit["issues"]), ("ready", []))
        # An output is still held against every file of the original, also one outside the edition.
        blocked = self.need()
        blocked["product"]["commands"][1]["outputs"] = ["src/unused_backend.c"]
        self.assertEqual([issue["code"] for issue in audit_execution_readiness(self.root, self.plan(blocked))["issues"]],
                         ["product_output_committed"])

    def test_its_job_starts_and_keeps_the_measurement_of_the_edition(self):
        controller = self.controller(self.need())
        with patch.object(controller, "_launch"):
            job = controller.submit({"schema_version": 3, "manifest_sha256": controller.plan["manifest_sha256"],
                                     "retain_percent": 50, "locked": [], "excluded": []}, "need")
        saved = json.loads((self.state / "jobs" / "jobs" / job["job_id"] / "config.json").read_text())
        measured = saved["size_measurement"]
        self.assertEqual(measured["edition"], "product")
        self.assertEqual(sorted(measured["inventory"]), sorted(product_sample.USED))
        self.assertEqual({name for name, entry in measured["excluded_files"].items() if entry["category"] == "outside"},
                         set(product_sample.UNUSED))
        # The original is held to what was reviewed as before: a file of the edition that changes is seen.
        product_sample.edit(self.root, "src/scene_a.c", "int main(int argc, char **argv) {",
                            "int main(int argc, char **argv) { /* edited */")
        with patch.object(controller, "_launch"), self.assertRaises(execution.SourceVersionChanged):
            controller.submit({"schema_version": 3, "manifest_sha256": controller.plan["manifest_sha256"],
                               "retain_percent": 50, "locked": [], "excluded": []}, "changed")


class ReceiptTests(Film):
    """The review as a host starts it: a detached service and its receipt."""

    def start(self, manifest=None, **options):
        path = self.base / "manifest.json"
        path.write_text(json.dumps(manifest or self.manifest()))
        receipt = start_execution_review(self.root, path, self.state, runner_argv=RUNNER, allow_execution=True, **options)
        self.addCleanup(stop_execution_review, self.state, receipt["review_id"])
        return receipt

    def test_the_receipt_carries_the_submit_code_and_what_the_job_renders(self):
        # As the MCP tool starts it for a host that names nothing: its defaults, its scope check, no unattended.
        self.block["env"] = {"PATH": "/opt/toolchain/bin:/usr/bin:/bin"}  # a toolchain's place: withheld from the bundle
        receipt = self.start(check_validation={}, scope_check="block", runner_trial=True)
        self.assertRegex(receipt["submit_code"], r"\A[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}\Z")
        self.assertIs(receipt["unattended"], True)
        self.assertRegex(receipt["review_id"], r"\A[0-9a-f]{32}\Z")
        self.assertTrue(receipt["url"].startswith("http://127.0.0.1:"))
        self.assertEqual(receipt["product"], {"kind": "video", "accept": "visual", "commands": [
            {"id": "film-small", "tier": "probe", "outputs": ["out/film-32.mp4"]},
            {"id": "film", "tier": "full", "outputs": ["out/film-64.mp4"]}]})
        # Nothing that is of a selection, of checks or of an installation: such a review has none of them.
        for key in ("submit_refusals", "submit_warnings", "notice", "carry_candidates", "carry_candidates_unavailable",
                    "scope_check", "check_notes", "carried", "dropped", "performance_claims", "bundle_notes"):
            self.assertNotIn(key, receipt)
        saved = json.loads((self.state / "reviews" / receipt["review_id"] / "receipt.json").read_text())
        self.assertIs(saved["unattended"], True)

    def test_what_the_audit_refuses_is_said_in_the_receipt_with_its_command(self):
        receipt = self.start(self.changed(outputs=["docs/README.md"]))
        self.assertEqual(len(receipt["submit_refusals"]), 1)
        said = receipt["submit_refusals"][0]
        self.assertTrue(said.startswith("This selection cannot start: product_output_committed. The owner has to correct "
                                        "the manifest's product commands or what it maps (product_output_committed): a "
                                        "job with them fails at its freeze, or has nothing to reduce."), said)
        self.assertIn("Command film declares an output that is a file of the original, or a directory that holds one "
                      "(docs/README.md)", said)
        self.assertNotIn("Deselect", said)
        self.assertIn("submit_code", receipt)  # the review starts all the same

    def test_the_bundle_note_is_the_product_exporters_word(self):
        from nanolize import execution_server
        # A toolchain's PATH in the block's env: the job's seal exports the bundle and withholds the value (it
        # states the variable's name and the digest of its value), so the receipt has nothing to say. The rule of
        # a job of checks said here that no bundle would be exported.
        with_path = self.manifest()
        with_path["product"]["env"] = {"PATH": "/opt/toolchain/bin:/usr/bin:/bin"}
        self.assertEqual(execution_server._bundle_notes(self.controller(with_path)), [])
        self.assertEqual(execution_server._bundle_notes(self.controller()), [])
        # What the exporter does refuse is said, by its field and without the value.
        absolute = self.changed(argv=["/opt/render/bin/render", "64"])
        (said,) = execution_server._bundle_notes(self.controller(absolute))
        self.assertEqual(said, "A job of this review will not export its verification bundle: Portable metadata contains "
                               "an absolute path (product.block.commands[1].argv[0]); use relative check inputs")
        self.assertNotIn("/opt/render", said)
        # A review of a manifest with checks asks the rule of its own bundle, as before, and a product's does not.
        ordinary = self.manifest(checks=[{"name": "score", "argv": ["python3", "-B", "tools/score.py"], "compare": "output",
                                          "capabilities": ["unit-driver"]}])
        del ordinary["product"]
        checks = self.controller(ordinary, strategy="fixed", scope_preset="all")
        with patch("nanolize.verification_bundle.export_refusals", return_value=["the rule of a job of checks"]) as asked:
            self.assertEqual(execution_server._bundle_notes(checks), ["the rule of a job of checks"])
            self.assertEqual(execution_server._bundle_notes(self.controller(with_path)), [])
        self.assertEqual(asked.call_count, 1)

    def test_such_a_review_is_never_published(self):
        with self.assertRaisesRegex(ValueError, "^public does not go with a product manifest: nobody chooses a "
                                                "selection of a product, so its review is not published"):
            self.start(public=True)
        self.assertFalse((self.state / "reviews").exists())

    def test_an_audit_that_cannot_be_made_is_said_among_the_refusals(self):
        from nanolize import execution_server
        controller = self.controller()
        self.assertEqual(execution_server._known_refusals(controller, []), [])
        with patch("nanolize.execution_readiness.audit_execution_readiness",
                   side_effect=ValueError("Execution readiness requires a complete capability plan")):
            said = execution_server._known_refusals(controller, [])
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith("The readiness audit of this product manifest could not be made (Execution "
                                           "readiness requires a complete capability plan)"), said)


if __name__ == "__main__":
    unittest.main()
