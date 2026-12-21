# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The step that counts what the original runs, on the commands that are delivered.

collect_product_coverage (job_tools.product_steps) renders the original once more by each command
a candidate is verified by, each within a time limit of its own, and keeps the counts of all of
them as one hint (product_coverage.union). Here, without a render: which commands those are
(``measured``), how long each may take (``counting_seconds``), what the step sends and what it
makes of the answers (a job in a directory, its sending replaced by a script), when the job's
order asks for the step (strategies.product._coverage), and the rules by which several answers
become one. The step on a real job of the sample film is in tests/test_product_authoring.py.
"""
import contextlib
import hashlib
import json
import subprocess
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from nanolize import execution, job_tools, product_contract, product_coverage, product_runs, product_space, prompts
from nanolize.job_tools import freeze, product as reference, product_steps
from nanolize.strategies import product as order


def block(probe=True, space=False, full=("film",), build=(), timeout=3600):
    """A normalized product block: the commands ``full``, a probe before them and a space where asked."""
    commands = [*([{"id": "film-small", "tier": "probe", "argv": ["./render.sh", "32"], "outputs": ["out/small.mp4"],
                    "timeout": 600}] if probe else []),
                *({"id": name, "tier": "full", "argv": ["./render.sh", name], "outputs": ["out/" + name + ".mp4"],
                   "timeout": timeout} for name in full)]
    return product_contract.normalize({
        "kind": "video", "commands": commands, **({"build": [{"argv": ["make"], "timeout": limit} for limit in build]} if build else {}),
        **({"space": {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"],
                      "range": {"from": 16, "to": 64, "step": 4}}} if space else {})})


def sealed(**seconds):
    """A sealed contract as far as the step reads it: what the reference's render of each command took."""
    return {"node": {"machine": "test"}, "commands": {name: {"tier": "full", "reference": {"seconds": took}}
                                                       for name, took in seconds.items()}}


def counts(unrun=None, lines=None, nothing=(), **languages):
    """An answer of product_coverage.collect."""
    return {"unrun": unrun or {}, **({"lines": lines} if lines is not None else {}),
            "languages": languages or {"c": True, "python": False}, "nothing_for": list(nothing)}


def rendered(command, hints=None, **row):
    """A batch's answer for the counting render of ``command``: its row, and its counts where it has some."""
    return {"renders": {"coverage-" + command: {"commands": {command: {"status": "rendered", **row}},
                                                **({"coverage": hints} if hints is not None else {})}}}


class Commands(unittest.TestCase):
    def ids(self, made):
        return [command["id"] for command in product_steps.measured(made)[0]], product_steps.measured(made)[1]

    def test_the_delivered_commands_are_measured_and_a_probe_only_where_a_space_is_declared(self):
        # Without a space the probe is not measured, whatever it renders: the delivered command is, also where the
        # job compares by the probe while it works.
        self.assertEqual(self.ids(block()), (["film"], []))
        self.assertEqual(product_contract.probe(block())["id"], "film-small")
        self.assertEqual(self.ids(block(probe=False)), (["film"], []))
        self.assertEqual(self.ids(block(full=("film", "titles"))), (["film", "titles"], []))
        # With a space the job is held to several sizes: the probe is a declared value of another one, after the others.
        self.assertEqual(self.ids(block(space=True)), (["film", "film-small"], []))
        self.assertEqual(self.ids(block(space=True, probe=False)), (["film"], []))
        # Never a hidden value: the block the freeze renders holds them after the declared commands, and they have
        # a tier of their own.
        whole = product_space.extended(block(space=True), [20, 44])
        self.assertEqual(product_space.ids(whole), ["hidden-1", "hidden-2"])
        self.assertEqual(self.ids(whole), (["film", "film-small"], []))

    def test_at_most_a_few_commands_are_measured_and_the_later_ones_are_named_as_left_out(self):
        self.assertEqual(product_steps.MAX_MEASURED, 4)
        names = ("a", "b", "c", "d", "e")
        self.assertEqual(self.ids(block(full=names)), (["a", "b", "c", "d"], ["e"]))
        self.assertEqual(self.ids(block(full=names, space=True)), (["a", "b", "c", "d"], ["e", "film-small"]))
        self.assertEqual(self.ids(block(full=names[:3], space=True)), (["a", "b", "c", "film-small"], []))


class Time(unittest.TestCase):
    def test_a_counting_render_has_a_few_times_what_the_reference_s_render_took_and_never_more_than_a_batch(self):
        self.assertEqual((product_steps.COVERAGE_FACTOR, product_steps.COVERAGE_ALLOWANCE), (4, 1200))
        made = block(build=(100, 200))
        film = next(command for command in made["commands"] if command["id"] == "film")
        # Four times the 50 seconds of the reference's run, the build's own limits, and the allowance.
        self.assertEqual(product_steps.counting_seconds(made, sealed(film=50), film), 300 + 4 * 50 + 1200)
        # Never more than a batch of the command is given without the counting (its limits, as product_runs.budget
        # counts them): a slow original is held to the command's own limit.
        self.assertEqual(product_runs.budget(made, ["film"]), 300 + 300 + 3600 + 600)
        self.assertEqual(product_steps.counting_seconds(made, sealed(film=3000), film), product_runs.budget(made, ["film"]))
        # A contract that names no seconds of the command (none, nothing finite, nothing above zero): the batch's.
        for known in (None, {}, sealed(other=50), sealed(film=None), sealed(film=0), sealed(film=float("nan")), sealed(film="50")):
            self.assertEqual(product_steps.counting_seconds(made, known, film), product_runs.budget(made, ["film"]), known)
        # Every command of every normalized block: the limit without a record is what product_runs.budget counts.
        for one in (block(), block(space=True, build=(60,)), block(full=("a", "b"), timeout=14400)):
            for command in one["commands"]:
                self.assertEqual(product_steps.counting_seconds(one, None, command), product_runs.budget(one, [command["id"]]))

    def test_the_step_may_take_the_limits_of_its_renders_together(self):
        made = block(space=True)
        known = sealed(**{"film": 50, "film-small": 5})
        self.assertEqual(product_steps.coverage_seconds(made, known), (4 * 50 + 1200) + (4 * 5 + 1200))
        self.assertEqual(product_steps.coverage_seconds(block(), known), 4 * 50 + 1200)  # no space: the probe is not rendered
        self.assertEqual(product_steps.coverage_seconds(block(), None), 300 + 3600 + 600)
        # A block that names no limits (a job in memory): the limits a command and a build step have unless named.
        bare = {"kind": "video", "build": [{"argv": ["make"]}], "commands": [{"id": "film", "tier": "full"}]}
        self.assertEqual(product_steps.coverage_seconds(bare, None),
                         300 + product_contract.BUILD_TIMEOUT + product_contract.TIMEOUT + 600)


class Step(unittest.TestCase):
    """The step in a job's directory, with a script in the place of its sending."""

    FILES = ["render.sh", "src/a.c", "tools/b.py"]

    def job(self, made, known=None, left=10 ** 6):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.config = {"job_dir": str(self.directory), "product": made, "base_commit": "c" * 40,
                       "deadline_epoch": time.time() + left}
        (self.directory / "product").mkdir()
        if known is not None:
            execution._save(self.directory / "product" / "contract.json", known)
        plan = {"selection": {"kept": ["unit"]}, "capabilities": [{"id": "unit", "files": self.FILES}]}
        self.sent, self.events = [], []
        for item in (patch.object(product_steps, "kept_files", lambda plan: set()),
                     patch.object(freeze, "_telling", lambda ctx, tool, **first: contextlib.nullcontext()),
                     patch.object(reference, "_private", lambda config: ["/the/job/s/own"]),
                     patch.object(execution, "_event", lambda job_dir, phase, message, **more: self.events.append(
                         (more.get("event_codes"), message))),
                     patch.object(product_runs, "send", self.send)):
            item.start()
            self.addCleanup(item.stop)
        return types.SimpleNamespace(config=self.config, job_dir=self.directory, worktree=self.directory / "worktree",
                                     read=lambda name: plan)

    def send(self, root, made, renders, deadline, **more):
        """The sending, scripted: ``self.answers`` by the command of the one entry (an error is raised)."""
        self.sent.append({"root": root, "block": made, "renders": renders, "left": deadline - time.time(), **more})
        answer = self.answers[renders[0]["commands"][0]]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def record(self):
        return json.loads((self.directory / "product" / "coverage.json").read_text())

    def kept_graph(self, command, graph):
        """The graph the freeze kept of the recorded render of ``command``."""
        target = self.directory / "product" / "reference" / command
        target.mkdir(parents=True)
        execution._save(target / "graph.json", graph)

    def test_each_delivered_command_is_one_entry_of_one_sending_within_its_own_time(self):
        made = block(space=True, build=(100,))
        ctx = self.job(made, sealed(**{"film": 50, "film-small": 5}))
        self.answers = {"film": rendered("film", counts({"src/a.c": [{"name": "f", "line": 3}, {"name": "g", "line": 9}]},
                                                        nothing=["render.sh", "tools/b.py"])),
                        "film-small": rendered("film-small", counts({"src/a.c": [{"name": "g", "line": 9}]},
                                                                    nothing=["render.sh"], c=True, python=True))}
        result = product_steps.collect_product_coverage(ctx)
        # One sending a command, one entry each, of that command alone, in the order full then probe.
        self.assertEqual([[(entry["name"], entry["commands"]) for entry in sent["renders"]] for sent in self.sent],
                         [[("coverage-film", ["film"])], [("coverage-film-small", ["film-small"])]])
        for sent in self.sent:
            entry, = sent["renders"]
            # (This job kept no graph of a recorded render: no compiler is named that the build calls by a full path.)
            self.assertEqual(entry, {"name": entry["name"], "commit": "c" * 40, "commands": entry["commands"],
                                     "coverage": self.FILES, "compilers": []})
            self.assertEqual((sent["root"], sent["block"], sent["kind"], sent["hide"]),
                             (self.directory / "worktree", made, {"machine": "test"}, ["/the/job/s/own"]))
        # Each within its own limit from now, not the job's time (a million seconds here).
        self.assertAlmostEqual(self.sent[0]["left"], 100 + 4 * 50 + 1200, delta=5)
        self.assertAlmostEqual(self.sent[1]["left"], 100 + 4 * 5 + 1200, delta=5)
        # The hint is of both renders together: a function is named where both name it, a file is unknown where
        # neither speaks of it, a kind was counted where one counted it.
        self.assertEqual(self.record(), {
            "command": "film", "commands": ["film", "film-small"], "unrun": {"src/a.c": [{"name": "g", "line": 9}]},
            "lines": {}, "languages": {"c": True, "python": True}, "nothing_for": ["render.sh"]})
        self.assertEqual(result, {"outcome": "done", "command": "film", "commands": ["film", "film-small"], "unrun": 1,
                                  "ranges": 0, "files": 1, "unknown": 1})
        (codes, said), = self.events
        self.assertEqual(codes, ["product_coverage"])
        self.assertEqual(said, "Counted what ran in 2 more renders of the original, by what is delivered (film, film-small): "
                               "1 function of 1 file and 0 ranges of lines of 0 files ran in none; of 1 file nothing can be "
                               "said. The authors are told of it for their own unit, as a hint.")

    def test_the_job_s_own_time_is_the_limit_where_it_is_the_nearer_one(self):
        ctx = self.job(block(), sealed(film=50), left=400)
        self.answers = {"film": rendered("film", counts())}
        product_steps.collect_product_coverage(ctx)
        self.assertAlmostEqual(self.sent[0]["left"], 400, delta=5)

    def test_no_hidden_value_is_rendered_and_the_job_s_secret_is_not_read(self):
        made = block(space=True)
        ctx = self.job(made, {**sealed(**{"film": 50, "film-small": 5}),
                              "hidden": {"space": {}, "commands": {"hidden-1": {"reference": {}}, "hidden-2": {"reference": {}}}}})
        self.answers = {name: rendered(name, counts()) for name in ("film", "film-small")}
        refuse = AssertionError("the step does not open the job's hidden values")
        with patch.object(product_space, "secret", side_effect=refuse), patch.object(product_space, "draw", side_effect=refuse), \
                patch.object(product_space, "extended", side_effect=refuse):
            self.assertEqual(product_steps.collect_product_coverage(ctx)["commands"], ["film", "film-small"])
        declared = {command["id"] for command in made["commands"]}
        for sent in self.sent:
            # The block that is sent is the declared one (the hidden commands are commands of an extended block
            # alone), and every command that is asked for is one of it.
            self.assertEqual(sent["block"], made)
            self.assertEqual({command["id"] for command in sent["block"]["commands"]}, declared)
            self.assertTrue({name for entry in sent["renders"] for name in entry["commands"]} <= declared)
            self.assertNotIn("hidden", json.dumps(sent["renders"]))
        self.assertNotIn("hidden", json.dumps(self.record()))

    def test_one_command_that_gave_no_counts_is_left_out_and_named_and_the_others_make_the_hint(self):
        # (Two ranges as an author is told them: lines 3 to 7 are one, across the one line without counts between
        # them, and to line 12 lie more such lines than one range reaches across.)
        lines = {"src/a.c": {"never": [[3, 5], [7, 7], [12, 12]], "ran": [[1, 2]], "whole": [[3, 5]]}}
        hints = counts({"src/a.c": [{"name": "f", "line": 3}]}, lines, nothing=["render.sh", "tools/b.py"])
        cases = {
            "its build failed with the counting": (rendered("titles", status="build_failed"), "build_failed"),
            "its render ran to its own limit": (rendered("titles", status="timed_out"), "timed_out"),
            "the time of the counting ended in its render": (rendered("titles", status="timed_out", reason="budget_exhausted"), "timed_out"),
            "the time of the counting ended in its build": (rendered("titles", status="build_failed", reason="budget_exhausted"), "timed_out"),
            "the time of the counting ended while its counts were read": (
                {"renders": {"coverage-titles": {"commands": {"titles": {"status": "rendered"}},
                                                 "coverage_error": "TimeoutError: The time of the batch ended"}}}, "timed_out"),
            "its counts could not be read": (
                {"renders": {"coverage-titles": {"commands": {"titles": {"status": "rendered"}},
                                                 "coverage_error": "OSError: gone"}}}, "no_counts"),
            "its render left no counts": (rendered("titles", counts(c=False, python=False)), "no_counts"),
            "the batch rendered nothing": ({"reason": "other_node_kind", "renders": {}}, "other_node_kind"),
            "its export could not be made": ({"renders": {"coverage-titles": {"reason": "export_unavailable"}}}, "export_unavailable"),
            "the node is away": (RuntimeError("away"), "render_unavailable"),
        }
        for name, (answer, reason) in cases.items():
            with self.subTest(name):
                ctx = self.job(block(full=("titles", "film", "credits")), sealed(film=50))
                # (Its recorded render read none of the files that are counted: what it read is the next test's.)
                self.kept_graph("titles", {"launcher": {"reads": ["render.sh"]}, "steps": []})
                self.answers = {"titles": answer, "film": rendered("film", hints), "credits": rendered("credits", hints)}
                result = product_steps.collect_product_coverage(ctx)
                # The one that failed did not end the step: the commands after it were rendered.
                self.assertEqual([sent["renders"][0]["commands"] for sent in self.sent], [["titles"], ["film"], ["credits"]])
                self.assertEqual(result, {"outcome": "done", "command": "film", "commands": ["film", "credits"], "unrun": 1,
                                          "ranges": 2, "files": 1, "unknown": 2, "left_out": {"titles": reason}})
                kept = self.record()
                self.assertEqual((kept["command"], kept["commands"], kept["left_out"]), ("film", ["film", "credits"], {"titles": reason}))
                self.assertEqual((kept["unrun"], kept["lines"]), (hints["unrun"], lines))
                (codes, said), = self.events
                self.assertEqual(codes, ["product_coverage"])
                self.assertIn("in 2 more renders of the original, by what is delivered (film, credits): 1 function of 1 file "
                              "and 2 ranges of lines of 1 file ran in none; of 2 files nothing can be said. No counts of titles: ", said)
        # Where the limit ended it, the event says which limit that was.
        self.assertIn("No counts of titles: the counts were not read within its time for the counting (4500 s, or what the "
                      "job had left). The authors", self.event_of(cases, "the time of the counting ended while its counts were read"))

    def test_of_a_file_that_a_command_without_counts_read_in_its_recorded_render_nothing_is_said(self):
        lines = {"src/a.c": {"never": [[3, 5]], "ran": [[1, 2]], "whole": [[3, 5]]},
                 "tools/b.py": {"never": [[2, 2]], "ran": [[1, 1]], "whole": []}}
        hints = counts({"src/a.c": [{"name": "f", "line": 3}], "tools/b.py": [{"name": "g", "line": 2}]}, lines,
                       nothing=["render.sh"], c=True, python=True)
        cases = {  # the graph kept of the command without counts, and the files the hint still speaks of
            "it read none of them": ({"launcher": {"reads": ["render.sh"]}, "steps": [{"id": 0, "reads": ["out/a.o"]}]},
                                     ["src/a.c", "tools/b.py"]),
            "a step of it read one": ({"launcher": {}, "steps": [{"id": 0, "reads": ["src/a.c", "src/a.h"]}]}, ["tools/b.py"]),
            "it started one itself": ({"launcher": {"started": ["tools/b.py"]}, "steps": []}, ["src/a.c"]),
            "it read both": ({"steps": [{"id": 0, "reads": ["src/a.c"]}, {"id": 1, "started": ["tools/b.py"]}]}, []),
            "the job kept an empty graph of it": ({}, []),
            "the job kept no graph of it": (None, []),
        }
        for name, (graph, spoken) in cases.items():
            with self.subTest(name):
                ctx = self.job(block(full=("titles", "film")), sealed(film=50))
                if graph is not None:
                    self.kept_graph("titles", graph)
                self.kept_graph("film", {"steps": [{"id": 0, "reads": ["src/a.c", "tools/b.py"]}]})  # (it gave counts)
                self.answers = {"titles": rendered("titles", status="build_failed"), "film": rendered("film", hints)}
                result = product_steps.collect_product_coverage(ctx)
                kept, quiet = self.record(), sorted({"src/a.c", "tools/b.py"} - set(spoken))
                self.assertEqual((sorted(kept["unrun"]), sorted(kept["lines"])), (spoken, spoken))
                self.assertEqual(kept["nothing_for"], sorted(["render.sh", *quiet]))
                self.assertEqual((result["files"], result["unrun"], result["unknown"]), (len(spoken), len(spoken), 1 + len(quiet)))
                said = self.events[0][1]
                self.assertIn("of %d file%s nothing can be said. No counts of titles: " % (
                    1 + len(quiet), "" if not quiet else "s"), said)
                told = {0: None, 1: " Of 1 file among those nothing is said because a command without counts read it in its "
                                    "recorded render: what only that command runs was not counted.",
                        2: " Of 2 files among those nothing is said because a command without counts read them in its "
                           "recorded render: what only that command runs was not counted."}[len(quiet)]
                self.assertTrue(said.endswith(" as a hint." + (told or "")), said)
        # A command that was not measured is one without counts as well.
        ctx = self.job(block(full=("a", "b", "c", "d", "e")), sealed())
        self.answers = {name: rendered(name, hints) for name in "abcd"}
        self.kept_graph("e", {"steps": [{"id": 0, "reads": ["tools/b.py"]}]})
        product_steps.collect_product_coverage(ctx)
        self.assertEqual((sorted(self.record()["unrun"]), self.record()["nothing_for"]), (["src/a.c"], ["render.sh", "tools/b.py"]))

    def event_of(self, cases, name):
        ctx = self.job(block(full=("titles", "film")), sealed(film=50))
        self.answers = {"titles": cases[name][0], "film": rendered("film", counts())}
        product_steps.collect_product_coverage(ctx)
        return self.events[0][1]

    def test_a_render_is_made_only_for_files_of_a_kind_that_is_counted_and_the_scripts_node_runs_are_one(self):
        with patch.object(Step, "FILES", ["render.sh", "page/shader.glsl"]):
            ctx = self.job(block())
            self.assertEqual(product_steps.collect_product_coverage(ctx), {"outcome": "skipped", "reason": "no_counted_language"})
            self.assertEqual(self.sent, [])
        with patch.object(Step, "FILES", ["render.sh", "tools/frames.mjs"]):
            ctx = self.job(block())
            self.answers = {"film": rendered("film", counts())}
            self.assertEqual(product_steps.collect_product_coverage(ctx)["outcome"], "done")
            self.assertEqual([sent["renders"][0]["commands"] for sent in self.sent], [["film"]])

    def test_no_command_that_gave_counts_is_no_hint_and_every_reason_is_said(self):
        ctx = self.job(block(full=("titles", "film")), sealed(film=50))
        (self.directory / "product" / "coverage.json").write_text("{}")  # of an earlier call: it goes
        self.answers = {"titles": rendered("titles", status="build_failed"),
                        "film": rendered("film", status="timed_out", reason="budget_exhausted")}
        self.assertEqual(product_steps.collect_product_coverage(ctx),
                         {"outcome": "none", "reason": "build_failed", "left_out": {"titles": "build_failed", "film": "timed_out"}})
        self.assertFalse((self.directory / "product" / "coverage.json").exists())
        (codes, said), = self.events
        self.assertEqual(codes, ["product_coverage_none"])
        self.assertEqual(said, "No hint of what a render of the original leaves unrun: titles: the original did not build or "
                               "render with its compilers counting (build_failed); film: the original did not build and render "
                               "within its time for the counting (1400 s, or what the job had left). The authors are told "
                               "nothing of it, and nothing else of the job depends on it.")

    def test_a_command_beyond_the_bound_is_named_as_not_measured(self):
        ctx = self.job(block(full=("a", "b", "c", "d", "e")), sealed())
        self.answers = {name: rendered(name, counts()) for name in "abcd"}
        result = product_steps.collect_product_coverage(ctx)
        self.assertEqual((result["commands"], result["left_out"]), (["a", "b", "c", "d"], {"e": "not_measured"}))
        self.assertEqual(self.record()["left_out"], {"e": "not_measured"})
        self.assertIn(" No counts of e: not measured (a job measures 4 commands at most).", self.events[0][1])

    def test_a_job_whose_time_has_ended_sends_nothing(self):
        ctx = self.job(block(), sealed(film=50), left=-1)
        self.answers = {}
        self.assertEqual(product_steps.collect_product_coverage(ctx),
                         {"outcome": "none", "reason": "timed_out", "left_out": {"film": "timed_out"}})
        self.assertEqual(self.sent, [])

    def test_the_compilers_the_recorded_render_called_by_a_full_path_go_with_every_render(self):
        graph = {"steps": [{"id": 1, "commands": [["/opt/llvm/bin/clang++", "-c", "a.cc"]],
                            "runs": [{"argv": ["/opt/llvm/bin/clang++", "-c", "a.cc"], "program": "/opt/llvm/bin/clang++"},
                                     {"argv": ["sh", "render.sh"], "program": "/bin/sh"}]}]}
        ctx = self.job(block(space=True), sealed(film=50))
        execution._save(self.directory / "product" / "graph.json", graph)
        self.answers = {"film": rendered("film", counts()), "film-small": rendered("film-small", counts())}
        product_steps.collect_product_coverage(ctx)
        # From the graph the freeze recorded (product_coverage.compilers), with every entry.
        self.assertEqual([sent["renders"][0]["compilers"] for sent in self.sent], [["/opt/llvm/bin/clang++"]] * 2)
        self.assertEqual(sorted(self.sent[0]["renders"][0]), ["commands", "commit", "compilers", "coverage", "name"])

    def test_a_compiler_only_the_counted_command_s_own_recorded_render_started_goes_with_that_render(self):
        def graph(program):
            return {"steps": [{"id": 1, "runs": [{"argv": [program, "-c", "a.cc"], "program": program}]}]}

        ctx = self.job(block(full=("film", "credits")), sealed(film=50))
        execution._save(self.directory / "product" / "graph.json", graph("/opt/llvm/bin/clang++"))  # the quick command's
        self.kept_graph("film", graph("/usr/bin/g++-12"))
        self.kept_graph("credits", {})
        self.answers = {"film": rendered("film", counts()), "credits": rendered("credits", counts())}
        product_steps.collect_product_coverage(ctx)
        self.assertEqual([sent["renders"][0]["compilers"] for sent in self.sent],
                         [["/opt/llvm/bin/clang++", "/usr/bin/g++-12"], ["/opt/llvm/bin/clang++"]])


class Order(unittest.TestCase):
    """When the job's order asks for the step: only where the time left holds it beside what the order owes."""

    def asked(self, made, known, left, costs=(("probe", 10), ("full", 100))):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (directory / "product").mkdir()
        if known is not None:
            execution._save(directory / "product" / "contract.json", known)
        history = tuple({"kind": "op", "seq": number, "session": 1, "tool": "compare_product", "params": {"tier": tier},
                         "status": "ok", "result": {"outcome": "identical", "tier": tier}, "duration_seconds": seconds}
                        for number, (tier, seconds) in enumerate(costs, 1))
        state = job_tools.JobState({"job_dir": str(directory), "strategy": {"name": "product"}, "product": made},
                                   {"phase": "frozen"}, {}, history, history, 1)
        walk = order._Walk(state)
        walk.at = len(walk.ops)
        with patch.object(order, "_left", lambda state: left):
            try:
                order._coverage(walk, state, order.working(state))
            except order._Next as found:
                return (found.step.tool, found.step.params) == (order.COVERAGE, {})
        return False

    def test_the_step_is_asked_where_the_time_holds_its_own_limits_and_what_the_order_owes_after_it(self):
        made, known = block(), sealed(film=50)
        limit = 4 * 50 + 1200                       # the step's own limit (product_steps.coverage_seconds)
        owed = order.MARGIN * (10 + 100)            # the quick comparison and the delivered one after it, with the margin
        self.assertEqual((limit, owed, product_steps.coverage_seconds(made, known)), (1400, 137.5, 1400))
        self.assertTrue(self.asked(made, known, None))  # a job without a clock
        self.assertTrue(self.asked(made, known, limit + owed))
        self.assertFalse(self.asked(made, known, limit + owed - 1))
        # The time that held one more render like the quick one, or like the delivered one, does not hold it.
        self.assertFalse(self.asked(made, known, owed + 10))
        self.assertFalse(self.asked(made, known, owed + order.MARGIN * 100))
        # With a space the probe is rendered too, and the job works by the delivered commands without the hidden
        # values: both limits, and twice the delivered comparison after them.
        wide, both = block(space=True), sealed(**{"film": 50, "film-small": 5})
        need = (4 * 50 + 1200) + (4 * 5 + 1200) + order.MARGIN * (100 + 100)
        self.assertEqual(order.working(job_tools.JobState({"product": wide}, None, {}, (), (), 1)), "probe")
        self.assertTrue(self.asked(wide, both, (4 * 50 + 1200) + (4 * 5 + 1200) + owed))
        self.assertFalse(self.asked(wide, both, (4 * 50 + 1200) + owed + 1000))
        # A job whose contract cannot be read is held to the commands' own limits.
        self.assertTrue(self.asked(made, None, 300 + 3600 + 600 + owed))
        self.assertFalse(self.asked(made, None, 300 + 3600 + 600 + owed - 1))
        del need


class Union(unittest.TestCase):
    A = "src/a.c"

    def test_one_answer_comes_back_as_it_is_with_its_runs_joined(self):
        one = counts({self.A: [{"name": "f", "line": 3}]}, {self.A: {"never": [[3, 5], [9, 9]], "ran": [[1, 2]], "whole": [[3, 5]]}},
                     nothing=["render.sh"], c=True, python=False)
        self.assertEqual(product_coverage.union([one]), one)
        # An answer of a version that knows no lines, and one whose runs touch or come out of order.
        self.assertEqual(product_coverage.union([counts({self.A: [{"name": "f", "line": 3}]})]),
                         counts({self.A: [{"name": "f", "line": 3}]}, {}))
        loose = counts(lines={self.A: {"never": [[9, 9], [3, 4], [5, 5]], "ran": [[2, 2], [1, 1]], "whole": [[3, 5]]}})
        self.assertEqual(product_coverage.union([loose])["lines"], {self.A: {"never": [[3, 5], [9, 9]], "ran": [[1, 2]], "whole": [[3, 5]]}})
        self.assertEqual(product_coverage.union([]), {"unrun": {}, "lines": {}, "languages": {}, "nothing_for": []})

    def test_a_function_is_named_where_every_answer_that_speaks_of_its_file_names_it(self):
        f, g, h = ({"name": name, "line": line} for name, line in (("f", 3), ("g", 9), ("h", 20)))
        both = product_coverage.union([counts({self.A: [f, g]}), counts({self.A: [g, h]})])
        self.assertEqual(both["unrun"], {self.A: [g]})
        # An answer that speaks of the file and names nothing of it: every function ran there.
        self.assertEqual(product_coverage.union([counts({self.A: [f, g]}), counts()])["unrun"], {})
        # One that does not speak of the file takes nothing away; and the same name at another line is another function.
        self.assertEqual(product_coverage.union([counts({self.A: [f, g]}), counts(nothing=[self.A])])["unrun"], {self.A: [f, g]})
        self.assertEqual(product_coverage.union([counts({self.A: [f]}), counts({self.A: [{"name": "f", "line": 4}]})])["unrun"], {})

    def test_a_file_is_unknown_only_where_no_answer_speaks_of_it(self):
        found = product_coverage.union([counts(nothing=["x.rs", self.A]), counts({self.A: [{"name": "f", "line": 3}]}, nothing=["x.rs"])])
        self.assertEqual((found["nothing_for"], found["unrun"]), (["x.rs"], {self.A: [{"name": "f", "line": 3}]}))
        # A file no answer speaks of is nowhere else, whatever an answer holds of it.
        odd = counts({self.A: [{"name": "f", "line": 3}]}, {self.A: {"never": [[3, 5]], "ran": [], "whole": []}}, nothing=[self.A])
        self.assertEqual(product_coverage.union([odd, counts(nothing=[self.A])]),
                         {"unrun": {}, "lines": {}, "languages": {"c": True, "python": False}, "nothing_for": [self.A]})

    def test_a_line_never_ran_where_one_answer_says_so_and_none_says_it_ran(self):
        first = counts(lines={self.A: {"never": [[3, 8], [20, 22]], "ran": [[1, 2]], "whole": []}})
        second = counts(lines={self.A: {"never": [[3, 4], [30, 30]], "ran": [[1, 1], [5, 6], [21, 21]], "whole": []}})
        for answers in ([first, second], [second, first]):
            self.assertEqual(product_coverage.union(answers)["lines"][self.A], {
                "never": [[3, 4], [7, 8], [20, 20], [22, 22], [30, 30]], "ran": [[1, 2], [5, 6], [21, 21]], "whole": []})
        # An answer that does not speak of the file changes nothing of its lines.
        self.assertEqual(product_coverage.union([first, counts(nothing=[self.A])])["lines"], first["lines"])

    def test_an_extent_stays_where_no_answer_that_does_not_list_it_saw_a_line_of_it_run(self):
        def answer(ran, whole):
            return counts(lines={self.A: {"never": [], "ran": ran, "whole": whole}})
        whole = lambda *answers: product_coverage.union(answers)["lines"][self.A]["whole"]
        self.assertEqual(whole(answer([[1, 2]], [[3, 8], [20, 22]]), answer([[1, 2], [22, 22]], [[3, 8]])), [[3, 8]])
        self.assertEqual(whole(answer([[1, 2]], [[3, 8]]), answer([[8, 8]], [])), [])
        # The other render's build did not hold the function, and no line of it ran there: it stays.
        self.assertEqual(whole(answer([[1, 2]], [[3, 8]]), answer([[1, 2], [9, 9]], [])), [[3, 8]])
        # A line that an answer itself counts as run inside an extent it lists (the line of a def) is that answer's
        # own reading of a function that never ran: one answer comes back as it is, and two that agree keep it.
        own = answer([[3, 3]], [[3, 8]])
        self.assertEqual(whole(own), [[3, 8]])
        self.assertEqual(whole(own, own), [[3, 8]])

    def test_a_file_one_answer_knows_by_its_functions_alone_has_no_lines(self):
        f, g = {"name": "f<int>", "line": 3}, {"name": "f<double>", "line": 3}
        lined = counts({self.A: [f, g]}, {self.A: {"never": [[3, 8]], "ran": [[1, 2]], "whole": [[3, 8]]},
                                          "src/b.c": {"never": [[4, 4]], "ran": [], "whole": []}})
        # The other render entered one instance of the template and names the other: the lines ran there, and its
        # answer cannot say so. No line of the file is told; the function both name still is.
        named = counts({self.A: [g]}, {"src/b.c": {"never": [[4, 4]], "ran": [], "whole": []}})
        for answers in ([lined, named], [named, lined]):
            found = product_coverage.union(answers)
            self.assertEqual(found["unrun"], {self.A: [g]})
            self.assertEqual(found["lines"], {"src/b.c": {"never": [[4, 4]], "ran": [], "whole": []}})
        # Also where that answer names every function the other names.
        self.assertNotIn(self.A, product_coverage.union([lined, counts({self.A: [f, g]})])["lines"])

    def test_a_kind_was_counted_where_one_render_counted_it(self):
        found = product_coverage.union([counts(c=True, python=False), counts(c=False, python=True, node=False)])
        self.assertEqual(found["languages"], {"c": True, "python": True, "node": False})


if __name__ == "__main__":
    unittest.main()


class OnceTests(unittest.TestCase):
    """A hint never fails the author call it is for, and is made once for it."""

    def test_a_git_that_ran_out_of_its_time_gives_no_lines_and_the_call_goes_on(self):
        hints = {"lines": {"core.py": {"never": [[2, 2]], "ran": [[1, 1]], "whole": []}}}
        ctx = types.SimpleNamespace(config={}, worktree=Path("."))
        late = subprocess.TimeoutExpired("git", 120)

        class Slow:
            def names(self):
                raise late

        for name, made in {"the commit is not found in time": {"side_effect": late}, "its files are not listed in time":
                           {"return_value": Slow()}, "it cannot be read": {"side_effect": OSError("gone")}}.items():
            with self.subTest(name), patch.object(product_steps.product_drafts, "of_job", **made):
                self.assertEqual(product_steps.unrun_lines(ctx, hints, {"core.py"}, Path(".")), {})

    def test_a_repair_is_told_of_its_unit_once_and_its_difference_reads_the_segments_from_that(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        observed = {"match": "exact", "candidate": "c2", "commands": [
            {"id": "film", "tier": "full", "status": "different", "difference": {"segments": ["s1", "s2"]}}]}
        product = {"note": "the note", "segments": [{"id": "s1", "output": "out/film.mp4", "frames": [0, 9]}]}
        asked = []

        def once(ctx, plan, request, authoring):
            asked.append(authoring)
            return product

        ctx = types.SimpleNamespace(read=lambda name: {}, job_dir=directory, state={}, checkpoint={"attempt": 1})
        with patch.object(product_steps, "told", side_effect=once), \
                patch.object(product_steps.ledger, "candidate", return_value=None), \
                patch.object(product_steps.ledger, "current", return_value=(None, observed)), \
                patch.object(product_steps, "_record", side_effect=lambda ctx, name, default: default):
            feedback = product_steps.author_feedback(ctx, {"role": "repair"})
            # (told reads the original's commit and looks through every file of the unit for the lines.)
            self.assertEqual(asked, [directory / "authoring"])
            self.assertIs(feedback["product"], product)
            own = [{"id": "s1", "frames": None, "own": True}, {"id": "s2", "frames": None, "own": False}]
            self.assertEqual(feedback["product_difference"]["commands"][0]["segments"], own)
            # Asked by itself the difference still finds the call's segments.
            self.assertEqual(product_steps.difference(ctx, {}, {"role": "repair"})["commands"][0]["segments"], own)
            self.assertEqual(len(asked), 2)


    def test_a_call_for_a_group_of_repeated_passages_is_told_none_of_what_the_job_counted(self):
        hints = {"unrun": {"core.py": [{"name": "spare", "line": 2}]}, "nothing_for": ["render.sh"],
                 "lines": {"core.py": {"never": [[2, 3]], "ran": [[1, 1]], "whole": [[2, 3]]}}}
        group = {"id": "g1", "host": "core", "files": ["core.py", "render.sh"], "file": "shared_1.py"}
        lines = {"unrun_lines": {"core.py": [{"lines": [2, 3], "text": ["def spare():", "return 0"]}]}}
        from nanolize.job_tools import product_shared

        def told(passages):
            asked = []

            def looked(ctx, kept, files, authoring):
                asked.append(kept)
                return lines if kept.get("lines") else {}

            with patch.object(product_steps, "_record", side_effect=lambda ctx, name, default: (
                    hints if name == product_steps.COVERAGE else default)), \
                    patch.object(product_shared, "group", return_value=group if passages else None), \
                    patch.object(product_shared, "told", return_value={"note": "the group's note"}), \
                    patch.object(product_shared, "used", return_value={}), \
                    patch.object(product_steps, "added_now", return_value={}), \
                    patch.object(product_steps, "merged_copies", return_value={}), \
                    patch.object(product_steps, "call_units", return_value=["core"]), \
                    patch.object(product_steps.product_drafts, "unit_files", return_value={"core.py", "render.sh"}), \
                    patch.object(product_steps, "duplicates", return_value=[]), \
                    patch.object(product_steps, "kept_files", return_value=set()), \
                    patch.object(product_steps, "unrun_lines", side_effect=looked):
                return product_steps.told(types.SimpleNamespace(state={}), {}, {"scope": "core", "passages": passages},
                                          Path("."))["unit"], asked

        # The unit's own call is told all three: the function, its lines, the file nothing can be said of.
        unit, asked = told(None)
        self.assertEqual(unit, {"ids": ["core"], "files": ["core.py", "render.sh"], "unrun": {"core.py": ["spare"]},
                                "unknown": ["render.sh"], **lines})
        self.assertEqual(asked, [hints])
        # The call that moves the group's passages into one file reduces nothing: its files, and no hint.
        unit, asked = told("g1")
        self.assertEqual(unit, {"ids": ["core"], "files": ["core.py", "render.sh", "shared_1.py"]})
        self.assertEqual(asked, [{}])  # (and the original's commit is not read for it)


class MovedTests(unittest.TestCase):
    """What a call is told of the functions of a file that a step took repeated passages out of."""

    BLUR = ["static float blur(float value, float weight)", "{", "    return value * weight;", "}"]
    SPARE = ["static int spare(void)", "{", "    return 3;", "}"]
    MAIN = ["int main(void)", "{", "    return 0;", "}"]

    def setUp(self):
        self.drafts = Path(self.enterContext(tempfile.TemporaryDirectory()))
        # The original's a.c: blur at line 3, spare at line 8, main at line 13. The group's call moved blur into
        # the shared file, which b.c includes too and whose programs run it.
        self.original = {"a.c": ["#include <stdio.h>", "", *self.BLUR, "", *self.SPARE, "", *self.MAIN],
                         "b.c": ["#include <stdio.h>", "", *self.BLUR, "", *self.MAIN], "c.c": [*self.SPARE, "", *self.MAIN]}
        now = {"a.c": ['#include <stdio.h>', '#include "shared_1.inc"', "", *self.SPARE, "", *self.MAIN],
               "b.c": ['#include <stdio.h>', '#include "shared_1.inc"', "", *self.MAIN], "c.c": self.original["c.c"],
               "shared_1.inc": self.BLUR}
        for name, lines in now.items():
            (self.drafts / name).write_text("\n".join(lines) + "\n")
        self.hints = {"unrun": {"a.c": [{"name": "blur", "line": 3}, {"name": "spare", "line": 8}],
                                "c.c": [{"name": "spare", "line": 1}]}}
        self.passages = {"groups": [{"id": "passages-1", "file": "shared_1.inc", "files": ["a.c", "b.c"]}]}
        self.read = []

    def moved(self, files, original="there", hints=None):
        test = self

        class Original:
            def names(self):
                return set(test.original)

            def read(self, name):
                test.read.append(name)
                if original == "unread":
                    raise OSError("gone")
                return ("\n".join(test.original[name]) + "\n").encode()

        made = {"side_effect": subprocess.TimeoutExpired("git", 120)} if original == "late" else {"return_value": Original()}
        ctx = types.SimpleNamespace(config={}, worktree=Path("."))
        with patch.object(product_steps, "_record", side_effect=lambda ctx, name, default: (
                self.passages if name == product_steps.PASSAGES else default)), \
                patch.object(product_steps.product_drafts, "of_job", **made):
            return product_steps.moved_out(ctx, hints or self.hints, files, self.drafts)

    def test_a_function_that_was_moved_into_a_shared_file_is_not_named_by_the_path_it_had(self):
        host = {"a.c", "shared_1.inc"}
        moved = self.moved(host)
        self.assertEqual(moved, {"a.c": {("blur", 3)}})
        # spare still begins in a.c and never ran: it is named. blur stands in the shared file, where b.c runs it.
        self.assertEqual(product_steps.unrun(self.hints, host, None, moved), {"unrun": {"a.c": ["spare"]}})
        self.assertEqual(product_steps.unrun(self.hints, host), {"unrun": {"a.c": ["blur", "spare"]}})  # (without it)
        self.assertEqual(self.read, ["a.c"])

    def test_a_file_of_no_group_is_not_read_and_keeps_its_names(self):
        self.assertEqual(self.moved({"c.c"}), {})
        self.passages = {}
        self.assertEqual(self.moved({"a.c", "c.c"}), {})
        self.assertEqual(self.read, [])

    def test_where_nothing_says_where_a_function_stands_it_is_not_named(self):
        every = {"a.c": {("blur", 3), ("spare", 8)}}
        self.assertEqual(self.moved({"a.c"}, original="unread"), every)
        self.assertEqual(self.moved({"a.c"}, original="late"), every)  # (and a git out of its time fails no call)
        (self.drafts / "a.c").unlink()
        self.assertEqual(self.moved({"a.c"}), every)
        # A line the counts do not give, one beyond the original's file, and one too short to be looked for by.
        odd = {"unrun": {"b.c": [{"name": "nowhere"}, {"name": "beyond", "line": 99}, {"name": "brace", "line": 4},
                                 {"name": "main", "line": 8}]}}
        self.assertEqual(self.moved({"b.c"}, hints=odd), {"b.c": {("nowhere", None), ("beyond", 99), ("brace", 4)}})

    def test_a_call_is_told_no_function_that_moved_out_of_its_file(self):
        from nanolize.job_tools import product_shared
        with patch.object(product_steps, "_record", side_effect=lambda ctx, name, default: (
                self.hints if name == product_steps.COVERAGE else default)), \
                patch.object(product_shared, "group", return_value=None), \
                patch.object(product_shared, "used", return_value={}), \
                patch.object(product_steps, "added_now", return_value={}), \
                patch.object(product_steps, "merged_copies", return_value={}), \
                patch.object(product_steps, "call_units", return_value=["host"]), \
                patch.object(product_steps.product_drafts, "unit_files", return_value={"a.c"}), \
                patch.object(product_steps, "duplicates", return_value=[]), \
                patch.object(product_steps, "kept_files", return_value=set()), \
                patch.object(product_steps, "unrun_lines", return_value={}), \
                patch.object(product_steps, "moved_out", return_value={"a.c": {("blur", 3)}}) as asked:
            ctx = types.SimpleNamespace(state={})
            unit = product_steps.told(ctx, {}, {"scope": "host"}, self.drafts)["unit"]
        self.assertEqual(unit, {"ids": ["host"], "files": ["a.c"], "unrun": {"a.c": ["spare"]}})
        asked.assert_called_once_with(ctx, self.hints, {"a.c"}, self.drafts)


class NoteTests(unittest.TestCase):
    """feedback.product.note says what ``unit.unrun_lines`` is to every author that is given it: a job that
    compares visually tells its calls the lines as any other does, in the same words."""

    COUNTED = ("unit.unrun names, by file, the functions of the unit that did not run then",
               "unit.unrun_lines lists, by file, the ranges of lines whose code did not run then",
               "unit.unrun_lines_more says, by file, how many further ranges are not listed.",
               "These names and lines are a hint and no finding",
               "What decides is the film: taking a named function or range out is a change like any other")

    def test_both_notes_hold_the_one_text_of_what_the_job_counted_in_the_same_place(self):
        counted = prompts.text("author.product.feedback.unrun")
        for phrase in self.COUNTED:
            self.assertIn(phrase, counted)
        for visual in (False, True):
            with self.subTest(visual=visual):
                note = product_steps.note(visual)
                self.assertEqual(note.count(counted), 1)
                # After what the note says of the unit and its files, before what it says of the recorded commands.
                self.assertTrue(note.startswith("unit names what this call may change: ids (units of the contract) and files. "))
                self.assertIn(". " + counted + " replay lists the recorded commands", note)
                self.assertNotIn("${", note)
        # What stands before it is the same in both: a job that compares visually says nothing else of the unit.
        exact, visual = product_steps.note(), product_steps.note(True)
        self.assertEqual(exact[:exact.index(counted)], visual[:visual.index(counted)])
        # Each note keeps what is its own, and neither holds the other's.
        self.assertIn("match says how the job compares: exact, or tolerance", exact)
        self.assertNotIn("bounds says what those pictures are held to", exact)
        self.assertIn("match says how the job compares: visual, by the pictures the encoder reads.", visual)
        self.assertIn("bounds says what those pictures are held to", visual)
        # What a visual job's note said before it was told lines: the functions alone, counted by the quick command.
        self.assertNotIn("by its quick command", visual)
        self.assertNotIn("taking a named function out is a change", visual)

    def test_an_exact_job_s_note_is_byte_for_byte_what_it_was_as_one_entry(self):
        # The SHA-256 of author.product.feedback as it stood whole (with what the layer of repeated passages says
        # in it), before its sentences on the count became an entry of their own that the visual job's note takes too.
        self.assertEqual(hashlib.sha256(product_steps.note().encode("utf-8")).hexdigest(),
                         "895e19c75b840930aa6dd3e2eed6b8e0b3fd1281b85720249502c730c624fcd7")
        self.assertEqual(product_steps.note(), product_steps.note(False))

    def test_a_call_of_a_visual_job_is_given_the_lines_and_the_note_that_says_what_they_are(self):
        hints = {"unrun": {}, "lines": {"core.py": {"never": [[2, 2]], "ran": [[1, 1]], "whole": []}}}

        def record(ctx, name, default):
            if name == product_steps.COVERAGE:
                return hints
            if name == product_steps.CONTRACT:
                return {"match": "visual"}
            return default

        bounds = {"version": 1, "figures": {"mean_pixel": 1.0}}
        from nanolize.job_tools import product_shared
        with patch.object(product_steps, "_record", side_effect=record), \
                patch.object(product_shared, "group", return_value=None), \
                patch.object(product_shared, "used", return_value={}), \
                patch.object(product_steps, "added_now", return_value={}), \
                patch.object(product_steps, "visual_bounds", return_value=bounds), \
                patch.object(product_steps, "used", return_value=None), \
                patch.object(product_steps, "call_units", return_value=["core"]), \
                patch.object(product_steps.product_drafts, "unit_files", return_value={"core.py"}), \
                patch.object(product_steps, "duplicates", return_value=[]), \
                patch.object(product_steps, "kept_files", return_value=set()), \
                patch.object(product_steps, "unrun_lines", return_value={"unrun_lines": {"core.py": [
                    {"lines": [2, 2], "text": ["return 0"]}]}}):
            product = product_steps.told(types.SimpleNamespace(state={}), {}, {"scope": "core"}, Path("."))
        self.assertEqual(product["match"], "visual")
        self.assertEqual(product["unit"]["unrun_lines"], {"core.py": [{"lines": [2, 2], "text": ["return 0"]}]})
        self.assertEqual(product["note"], product_steps.note(True))
        self.assertIn("unit.unrun_lines lists, by file", product["note"])

