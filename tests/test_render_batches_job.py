# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Render batches that are outstanding together (the owner's ``render_batches``), in a job's own steps.

A product job sends renders in three of its steps: the capture of its reference (three sendings:
the first render, the second, and a third where the original does not render one film), each
comparison of a candidate (one sending), and the renders that count what ran (one sending for each
command). tests/test_render_batches.py holds the rules of one sending; here the steps themselves
run, on jobs whose checks have settled on compute nodes:

- the renders that count what ran, with a script in the place of the sending: as many at once as
  the owner lets be, the hint being the one they give one after another;
- the capture and the comparisons of the sample film, of the film that does not render the same
  twice, and of the film that is compared by the pictures its encoder reads, each rendered for
  real by a scheduler whose node is this machine: once one after another and once with two batches
  outstanding together, the reference and the verdicts being the same;
- a background operation that is cancelled while it waits for its batches.

The tests that render skip themselves where the sample cannot be rendered on a node.
"""
import contextlib
import json
import os
import re
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import product_pictures as pictures
import test_check_executor as fixture
import test_product_compare as compare
import test_product_coverage_step as coverage
import test_product_reference as reference
import test_product_runs as render_tests
import test_product_visual_two as two
import test_render_batches as batches
from nanolize import check_executor, execution, product_batches
from nanolize.job_tools import background, invoke, product, product_steps

NAMES = ("titles", "film", "credits")  # the commands a job of these tests delivers, in the block's order
HINTS = coverage.counts({"src/a.c": [{"name": "f", "line": 3}]}, nothing=["render.sh", "tools/b.py"])


def together(number):
    """What check_executor.remote answers for a job whose owner lets ``number`` render batches be outstanding."""
    return SimpleNamespace(settings={"render_batches": number})


class CoverageTests(unittest.TestCase):
    """The renders that count what ran (collect_product_coverage), with a script in the place of the sending."""

    FILES, job, record = coverage.Step.FILES, coverage.Step.job, coverage.Step.record

    def send(self, root, made, renders, deadline, **more):
        """The sending, scripted (test_product_coverage_step.Step.send), from whichever thread sends it:
        ``self.before(name)`` first, in that thread. It keeps the threads that sent each command's render
        (``threads``) and the most renders that were outstanding at once (``most``)."""
        name = renders[0]["commands"][0]
        with self.lock:
            self.active.append(name)
            self.threads.setdefault(name, []).append(threading.current_thread())
            self.most = max(self.most, len(self.active))
        try:
            self.before(name)
            return coverage.Step.send(self, root, made, renders, deadline, thread=threading.current_thread(), **more)
        finally:
            with self.lock:
                self.active.remove(name)

    def counted(self, remote, answers=None, before=None):
        """The step on a job that delivers NAMES and whose executor is ``remote``: (its answer, the hint the
        job kept or None, the events it said)."""
        ctx = self.job(coverage.block(full=NAMES), coverage.sealed(film=50))
        self.answers = answers or {name: coverage.rendered(name, HINTS) for name in NAMES}
        self.lock, self.active, self.threads, self.most = threading.Lock(), [], {}, 0
        self.before = before or (lambda name: None)
        with patch.object(check_executor, "remote", return_value=remote):
            result = product_steps.collect_product_coverage(ctx)
        kept = self.directory / "product" / "coverage.json"
        return result, self.record() if kept.exists() else None, self.events

    def commands(self, thread=None):
        """The commands whose renders were sent (by ``thread`` alone where one is named), in that order."""
        return [sent["renders"][0]["commands"][0] for sent in self.sent if thread is None or sent["thread"] is thread]

    def test_without_the_setting_and_with_one_the_renders_are_sent_one_after_another_by_the_steps_own_thread(self):
        expected, own = None, threading.current_thread()
        for remote in (None, SimpleNamespace(settings={}), together(1), object()):
            with self.subTest(remote=remote), \
                    patch.object(product_batches, "Ahead", side_effect=AssertionError("no render is sent ahead")):
                found = self.counted(remote)
                self.assertEqual((self.commands(), self.commands(own), self.most), (list(NAMES), list(NAMES), 1))
                expected = expected or found
                self.assertEqual(found, expected)
        self.assertEqual((expected[0]["outcome"], expected[0]["commands"]), ("done", list(NAMES)))

    def test_as_many_counting_renders_as_the_owner_lets_are_outstanding_at_once_and_the_hint_is_the_same(self):
        alone = self.counted(None)
        gate = threading.Barrier(2)

        def before(name):
            if name in NAMES[:2]:
                gate.wait(batches.WAIT)  # neither of the first two goes on before the other is outstanding beside it
        found = self.counted(together(2), before=before)
        self.assertEqual(found, alone)
        self.assertEqual((sorted(self.commands()), self.most), (sorted(NAMES), 2))  # each once, and never three at once
        threads = {thread for sent in self.threads.values() for thread in sent}
        self.assertNotIn(threading.current_thread(), threads)
        self.assertTrue(all(thread.name.startswith("nanolize-render") for thread in threads), threads)
        # Each has its own time from the moment it is sent, as one after another: the film's by what its reference's
        # render took, the others' what a batch of the command is given.
        known = coverage.sealed(film=50)
        for sent in self.sent:
            command = next(command for command in sent["block"]["commands"] if command["id"] == sent["renders"][0]["commands"][0])
            self.assertAlmostEqual(sent["left"], product_steps.counting_seconds(sent["block"], known, command), delta=5)
            self.assertEqual((sent["kind"], sent["hide"]), ({"machine": "test"}, ["/the/job/s/own"]))
        # With more slots than renders all of them are outstanding at once.
        all_three = threading.Barrier(3)
        self.assertEqual(self.counted(together(64), before=lambda name: all_three.wait(batches.WAIT)), alone)
        self.assertEqual(self.most, 3)

    def test_a_render_that_gives_no_counts_is_left_out_and_ends_no_other_render_as_one_after_another(self):
        cases = {"the node is away": (RuntimeError("away"), "render_unavailable"),
                 "its build failed with the counting": (coverage.rendered("titles", status="build_failed"), "build_failed"),
                 "the batch rendered nothing": ({"reason": "other_node_kind", "renders": {}}, "other_node_kind")}
        for name, (answer, reason) in cases.items():
            with self.subTest(name):
                answers = {"titles": answer, "film": coverage.rendered("film", HINTS), "credits": coverage.rendered("credits", HINTS)}
                alone = self.counted(None, answers)
                found = self.counted(together(3), answers)
                self.assertEqual(found, alone)
                self.assertEqual((found[0]["outcome"], found[0]["commands"], found[0]["left_out"]),
                                 ("done", ["film", "credits"], {"titles": reason}))
                self.assertEqual(sorted(self.commands()), sorted(NAMES))  # the one that failed ended none of the others

    def test_where_the_jobs_checks_run_here_after_all_the_steps_own_thread_renders_from_that_command_on(self):
        alone, own = self.counted(None), threading.current_thread()

        def before(name):
            if name != NAMES[0] and threading.current_thread() is not own:
                product_batches.here()  # what product_runs._sent says for a batch whose executor sent nothing
        found = self.counted(together(2), before=before)
        self.assertEqual(found, alone)
        # The first was rendered through the executor; the second one's batch said that the checks run here, and
        # the step rendered it and the third itself, in order. No thread of a batch rendered either.
        self.assertEqual((self.commands(), self.commands(own)), (list(NAMES), list(NAMES[1:])))
        self.assertEqual([thread is own for thread in self.threads[NAMES[0]]], [False])

    def test_the_workers_stop_that_one_render_hears_ends_the_step_at_once_and_withdraws_the_other_renders(self):
        seen = []

        def before(name):
            if name == NAMES[1]:
                raise execution.JobStopped("the worker stops")
            seen.append(batches.waiting())  # as the executor's wait: until its sender withdraws it
            raise check_executor.Withdrawn()
        with self.assertRaises(execution.JobStopped):
            self.counted(together(3), before=before)
        self.assertEqual(seen, [True, True])  # withdrawn as by a sender that is being stopped: nobody waits for the scheduler
        self.assertEqual((self.commands(), self.events), ([], []))
        self.assertFalse((self.directory / "product" / "coverage.json").exists())


class StopTests(unittest.TestCase):
    def test_a_background_operation_that_is_cancelled_withdraws_the_batches_it_waits_for(self):
        job_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        arrived, seen = threading.Semaphore(0), []

        def start(answers):
            arrived.release()
            seen.append(batches.waiting())
            raise check_executor.Withdrawn()

        def body(started):
            started("operation-1")
            with product_batches.Ahead(2, [((), start)] * 3) as ahead:
                return ahead.answer(0)
        with patch.object(product_batches, "SLICE", 0.01):
            operation, _ = background.start(job_dir, body)
            self.assertEqual(operation, "operation-1")
            for _ in range(2):
                self.assertTrue(arrived.acquire(timeout=batches.WAIT))  # two are outstanding, and the third is not sent
            ended = background.cancel(job_dir, operation)
        # The operation's own thread heard the cancel where it waited for its batches (product_batches._cancelled),
        # withdrew both as a sender that is stopped, and ended; no third batch was sent.
        self.assertEqual((ended["ended"], seen), (True, [True, True]))
        self.assertIsNone(background.failure(job_dir))  # a cancelled operation is no failure of its job
        self.assertEqual(background.running(job_dir), [])
        batches.until(lambda: not any(thread.name.startswith("nanolize-render") for thread in threading.enumerate()))


class Nodes:
    """A scheduler whose node is this machine and that is asked from several threads: sbatch runs the batch's
    script at once, in the thread that asked, and returns when it has ended (as test_check_executor.Scheduler,
    which is asked by one thread). ``together``: the renders (by name) whose batches are held until two of
    them are with the scheduler; a second one that never comes fails the first (BrokenBarrierError).

    ``asked``: every render batch in the order it came, with its render and command (``key``), what it was
    asked (``arguments``), the render batches that were with the scheduler then (``beside``) and the thread
    that sent it (``thread``). ``most``: the most render batches that were with the scheduler at once."""

    def __init__(self, together=()):
        self.lock, self.calls, self.asked, self.active, self.most = threading.Lock(), [], [], [], 0
        self.gates = {name: threading.Barrier(2) for name in together}

    def __call__(self, argv):
        with self.lock:
            self.calls.append(list(argv))
            job = str(4710 + sum(1 for call in self.calls if call[0] == "sbatch"))
        if argv[0] == "sinfo":
            return "batch* up\n"
        if argv[0] != "sbatch":
            return ""  # squeue: nothing of the batch is left (its script ended inside sbatch); scancel: nothing to end
        request, key = json.loads((Path(argv[-1]).parent / "request.json").read_text()), None
        if request["function"] == "product":
            entry, = request["arguments"]["renders"]
            key = (entry["name"], entry["commands"][0])
            with self.lock:
                self.asked.append({"key": key, "arguments": request["arguments"], "beside": list(self.active),
                                   "thread": threading.current_thread()})
                self.active.append(key)
                self.most = max(self.most, len(self.active))
        try:
            if key is not None and key[0] in self.gates:
                self.gates[key[0]].wait(batches.WAIT)
            subprocess.run(["/bin/sh", argv[-1]], env={"PATH": os.environ.get("PATH", "")}, check=False, capture_output=True)
        finally:
            if key is not None:
                with self.lock:
                    self.active.remove(key)
        return job + ";cluster\n"

    def keys(self):
        return [item["key"] for item in self.asked]

    def numbered(self):
        """What each render batch was asked, by its render, its command and how many such batches came before it."""
        found = {}
        for item in self.asked:
            found[(*item["key"], sum(1 for key in found if key[:2] == item["key"]))] = item
        return found


def plain(arguments, directory):
    """What a render batch of the job in ``directory`` was asked, without what is one job's alone: the place
    of its state, the folder its capture wrote into, the commit of its candidate, and what it hides."""
    entry, = arguments["renders"]
    rest = {key: value for key, value in arguments.items() if key not in ("renders", "root", "hide")}
    text = json.dumps({**rest, "render": {key: value for key, value in entry.items() if key != "commit"}}, sort_keys=True)
    return json.loads(re.sub(r"\.incoming-[0-9a-f]{32}", ".incoming", text.replace(str(directory), "<job>")))


def rows(found, *more):
    """What a comparison answered of each command, without how long its render took."""
    return found["outcome"], [{key: row.get(key) for key in ("id", "tier", "status", "bytes_equal", "first", "frames_differing",
                                                              *more)} for row in found["commands"]]


class OnNodes:
    """For a class of product jobs (test_product_reference.ProductJob): jobs whose checks have settled on
    compute nodes like this machine, and the scheduler their batches go to."""

    def node_job(self, number=None, block=None):
        """A job whose owner lets ``number`` render batches be outstanding together (None: says nothing of it)."""
        config, directory = self.job(block, check_executor={"kind": "auto", "keep_alive": 0,
                                                            **({} if number is None else {"render_batches": number})})
        self.assertEqual(config["check_executor"].get("render_batches"), number)
        (directory / check_executor.STATE).write_text(json.dumps(
            {"kind": "slurm", "requested": "auto", "confirmed": True, "reason": "test", "node": fixture.HERE}))
        return config, directory

    @contextlib.contextmanager
    def nodes(self, scheduler):
        """While the block runs, the batches of the jobs' tools go to ``scheduler``."""
        with patch.dict(os.environ), patch.object(check_executor, "detect", return_value={"kind": "slurm", "reason": "test"}), \
                patch.object(check_executor, "_command", scheduler), patch.object(check_executor, "POLL_SECONDS", 0.01):
            os.environ.pop(check_executor.ENVIRONMENT, None)  # the suite keeps every job local; these jobs are on nodes
            yield
        self.assertEqual(check_executor._WAITING, set())  # no batch is left waited for
        self.assertEqual(scheduler.active, [])

    def captured(self, scheduler, number=None, block=None):
        """A job whose reference is captured through ``scheduler``: (config, directory, the capture's result)."""
        config, directory = self.node_job(number, block)
        with self.nodes(scheduler):
            self.assertEqual(invoke(config, "create_workspace")["outcome"], "created")
            return config, directory, invoke(config, "capture_product_reference")

    def sent_together(self, scheduler, own):
        """``scheduler`` held two render batches at once and never more, each sent by a thread of its own."""
        self.assertEqual(scheduler.most, 2)
        self.assertTrue(all(item["thread"] is not own and item["thread"].name.startswith("nanolize-render")
                            for item in scheduler.asked), scheduler.asked)
        for item in scheduler.asked:
            self.assertTrue({str(self.state), str(self.root)} <= set(item["arguments"]["hide"]), item["arguments"]["hide"])


@unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
class ExactTests(OnNodes, compare.Sealed):
    ORDER = [(name, command) for name in ("1", "2", "candidate", "candidate") for command in ("film-small", "film")]

    def test_the_reference_and_the_verdicts_of_batches_that_render_together_are_those_of_one_after_another(self):
        found, schedulers, own = [], [], threading.current_thread()
        for number in (None, 2):
            # With two: the second render's two batches, and each comparison's two, are held until both are with
            # the scheduler. (The first render's are not: its first batch is sent alone.)
            scheduler = Nodes(("2", "candidate") if number else ())
            config, directory, captured = self.captured(scheduler, number)
            self.assertEqual({key: captured[key] for key in ("outcome", "match", "commands", "renders")},
                             {"outcome": "captured", "match": "exact", "commands": 2, "renders": 2}, captured)
            with self.nodes(scheduler):
                self.assertEqual(invoke(config, "seal_contract")["outcome"], "done")
                same = invoke(config, "compare_product", {"commands": ["film", "film-small"]})
                invoke(config, "test_product_candidate", {"files": self.changed("src/scene_b.c", *compare.SCENE_B)})
                other = invoke(config, "compare_product", {"commands": ["film", "film-small"]})
            sealed = product.contract(directory)
            found.append({
                "sealed": {key: sealed.get(key) for key in ("match", "acceptance", "node", "tools", "trace", "need", "need_from")},
                "commands": {name: {"tier": kept["tier"], "renders": kept["reference"]["renders"],
                                    "outputs": kept["reference"]["outputs"], "intermediates": sorted(kept["reference"]["intermediates"])}
                             for name, kept in sealed["commands"].items()},
                "same": rows(same), "other": rows(other),
                "asked": {key: plain(item["arguments"], directory) for key, item in scheduler.numbered().items()}})
            schedulers.append(scheduler)
        alone, both = schedulers
        # One after another: each batch when the one before it had answered, by the step's own thread.
        self.assertEqual((alone.keys(), alone.most), (self.ORDER, 1))
        self.assertTrue(all(item["thread"] is own and not item["beside"] for item in alone.asked))
        # Together: the same batches. The first render's first batch was with the scheduler alone, and the other
        # one came when it had gone; every later sending had both of its batches there at once.
        self.assertEqual((sorted(both.keys()), both.keys()[:2], both.asked[1]["beside"]), (sorted(self.ORDER), self.ORDER[:2], []))
        self.sent_together(both, own)
        # Each batch was asked what it is asked one after another: the kind of node, the files to look at, what
        # the candidate's films are held against.
        self.assertEqual(sorted(found[1]["asked"]), sorted(found[0]["asked"]))
        for key, asked in found[0]["asked"].items():
            self.assertEqual(found[1]["asked"][key], asked, key)
        self.assertEqual([found[0]["asked"][(*key, 0)]["kind"] is None for key in self.ORDER[:4]], [True, False, False, False])
        # The reference is the same reference, and the verdicts are the same verdicts.
        self.assertEqual(found[1]["sealed"], found[0]["sealed"])
        self.assertEqual(found[1]["commands"], found[0]["commands"])
        self.assertEqual((found[1]["same"], found[1]["other"]), (found[0]["same"], found[0]["other"]))
        self.assertEqual((found[0]["same"][0], [(row["id"], row["tier"], row["status"], row["bytes_equal"]) for row in found[0]["same"][1]]),
                         ("identical", [("film-small", "probe", "identical", True), ("film", "full", "identical", True)]))
        self.assertEqual((found[0]["other"][0], [row["status"] for row in found[0]["other"][1]]), ("different", ["different"] * 2))


@unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
class ToleranceTests(OnNodes, reference.ProductJob):
    def test_the_originals_own_differences_are_measured_by_the_batch_that_keeps_each_commands_films(self):
        self.noisy()
        own = threading.current_thread()
        for number in (None, 2):
            with self.subTest(render_batches=number):
                scheduler = Nodes(("2", "3") if number else ())
                config, directory, captured = self.captured(scheduler, number)
                self.assertEqual({key: captured[key] for key in ("outcome", "match", "renders")},
                                 {"outcome": "captured", "match": "tolerance", "renders": 3}, captured)
                self.assertEqual(sorted(scheduler.keys()), sorted((name, command) for name in "123" for command in ("film-small", "film")))
                measured = {item["key"][1]: sorted(item["arguments"].get("envelopes") or {})
                            for item in scheduler.asked if item["key"][0] == "3"}
                kept = json.loads((directory / "product" / "reference" / "envelopes.json").read_text())
                of = {command: sorted(key for key in kept if key.startswith(command + ":")) for command in ("film-small", "film")}
                self.assertTrue(of["film"] and of["film-small"] and len(of["film"]) + len(of["film-small"]) == len(kept), sorted(kept))
                if number:
                    # Each batch of the third render measures the films it keeps itself, beside the two renders before it.
                    self.assertEqual(measured, of)
                    self.sent_together(scheduler, own)
                else:
                    # One after another the last batch measures them all, when every render is kept.
                    self.assertEqual(measured, {"film-small": [], "film": sorted(kept)})
                    self.assertEqual(scheduler.most, 1)
                self.assertTrue(all(found.get("kind") == "video-tolerance" and found.get("renders") == 3 for found in kept.values()), kept)
                sealed = product.contract(directory)
                self.assertEqual((sealed["match"], sealed["jitter"]["renders"],
                                  {name: found["reference"]["renders"] for name, found in sealed["commands"].items()}),
                                 ("tolerance", 3, {"film-small": 3, "film": 3}))
                self.assertEqual(invoke(config, "seal_contract")["match"], "tolerance")


@unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
class VisualTests(OnNodes, two.TwoCommands):
    def test_a_job_that_is_compared_by_pictures_is_frozen_and_compared_the_same_with_its_batches_together(self):
        found, own = [], threading.current_thread()
        for number in (None, 2):
            scheduler = Nodes(("2", "candidate") if number else ())
            config, directory, captured = self.captured(scheduler, number, self.block)
            self.assertEqual({key: captured.get(key) for key in ("outcome", "match", "asked", "why", "commands", "renders")},
                             {"outcome": "captured", "match": "visual", "asked": "visual", "why": None, "commands": 2, "renders": 2},
                             captured)
            with self.nodes(scheduler):
                self.assertEqual(invoke(config, "seal_contract")["match"], "visual")
                self.assertEqual(invoke(config, "start_from_original")["outcome"], "done")
                # Some of scene a's pictures a level off in one channel: within the bounds at both commands.
                invoke(config, "test_product_candidate", {"files": pictures.files("changed")})
                near = invoke(config, "compare_product", {"commands": ["film", "film-small"]})
            sealed = product.contract(directory)
            found.append({"acceptance": sealed["acceptance"],
                          "visual": {name: kept["reference"]["visual"] for name, kept in sealed["commands"].items()},
                          "near": rows(near, "share", "worst", "outside")})
            # The film is declared first: its batch of the first render is the one that is sent alone.
            self.assertEqual(scheduler.keys()[:2], [("1", "film"), ("1", "film-small")])
            self.assertEqual(sorted(scheduler.keys()), sorted((name, command) for name in ("1", "2", "candidate")
                                                              for command in ("film", "film-small")))
            if number:
                self.sent_together(scheduler, own)
            else:
                self.assertEqual(scheduler.most, 1)
        self.assertEqual(found[1], found[0])
        self.assertEqual((found[0]["acceptance"]["mode"], found[0]["near"][0], [row["status"] for row in found[0]["near"][1]]),
                         ("visual", "within_bounds", ["within_bounds"] * 2))
        for name, _, output, _ in two.COMMANDS:
            self.assertEqual(sorted(found[0]["visual"][name]), [output])  # each command is held by the pictures of its own film


if __name__ == "__main__":
    unittest.main()
