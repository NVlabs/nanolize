# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A product's trial whose render batches are outstanding together (the owner's ``render_batches``).

The trial (product_trial.run) sends each command of each render as a batch of a job of its own.
Without the setting, and with 1, one goes when the one before it has answered, from the trial's
own thread. With more, the first batch goes alone (the others are held to its kind of node), the
second render of the compared command waits for that command's first render and for no other,
never more than the setting says are outstanding, and the record is the one the batches give one
after another, wherever the trial ends. Each batch waits for its node as long as the owner's
``queue_timeout`` says, and what a trial that was killed left with the scheduler is waited out
before the next trial's batches go.

The sample film is rendered once for a class, by three commands; a batch then answers its own
part of that (``piece``), from a node that is a function (Nodes, in the place of
check_trial._on_node) or from the scheduler of tests/test_render_batches.py (Cluster), through the
trial's own executors. One test renders for real, on the scheduler whose node is this machine.
"""
import copy
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import product_pictures as pictures
import product_sample as sample
import test_check_executor as fixture
import test_product_runs as render_tests
import test_product_trial as trials
import test_render_batches as batches
from nanolize import check_executor, check_trial, product_batches, product_contract, product_runs
from nanolize import product_trial as trial
from nanolize.check_executor import CheckExecutorUnavailable, SlurmExecutor
from nanolize.execution_backends import process_identity

PROBE = {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "32"], "outputs": [trials.SMALL], "timeout": 120}
FILM = {"id": "film", "argv": ["./render.sh"], "outputs": [trials.FILM], "timeout": 120}
MORE = {"id": "film-48", "argv": ["./render.sh", "48"], "outputs": ["out/film-48.mp4"], "timeout": 120}
# The batches of a trial of the three commands, the probe first: (the render, its command), in the order of the sending.
ORDER = [("first", "film-small"), ("first", "film"), ("first", "film-48"), ("second", "film-small")]
FOLDERS = ("batch", "batch-2", "batch-3", "batch-4")  # the job of each, by its place in that order
# What is one trial's alone in its record, and what the setting itself says there.
OWN = ("trial_id", "created_at", "elapsed_seconds", "record_path", "manifest_path", "render_batches")


def piece(value, name, command):
    """What the batch of ``command`` of the render ``name`` answers, of the answer of all renders together."""
    found = value["renders"][name]
    return copy.deepcopy({**value, "renders": {name: {**found, "commands": {command: found["commands"][command]}}}})


def of(arguments):
    """The batch that is asked with ``arguments`` (product_runs.product's): (its render, its command)."""
    entry, = arguments["renders"]
    command, = entry["commands"]
    return entry["name"], command


def own(arguments):
    """``arguments`` with the batch's ``look`` as the files of its own command, the only ones its render reads
    (product_runs.render): one after another a batch is also told the files of the other commands."""
    found = copy.deepcopy(arguments)
    entry, = found["renders"]
    if isinstance(entry.get("look"), dict):
        entry["look"] = {name: files for name, files in entry["look"].items() if name == entry["commands"][0]}
    return found


def stripped(record):
    """A trial's record without what is one trial's alone, and without what it says by the setting itself."""
    found = {key: value for key, value in record.items() if key not in OWN}
    if "comparison_seconds" in found:
        found["comparison_seconds"] = {**found["comparison_seconds"], "full": None}
    return found


class Nodes:
    """In the place of check_trial._on_node: every batch answers its own part of ``value`` from a node.

    ``before(key, nodes)`` runs in the thread that sent the batch, before it answers: a test holds a
    batch on its node there. ``answer(key, nodes)``: another answer for a batch (None: its own part).
    ``sent``: every batch in the order it came, with what it was sent with, the batches that were
    outstanding then (``beside``), its job's folder and the thread that sent it. ``most``: the most
    that were outstanding at once."""

    def __init__(self, value, before=None, answer=None):
        self.value, self.before, self.answer = value, before, answer
        self.lock, self.sent, self.open, self.most = threading.Lock(), [], [], 0

    def keys(self):
        with self.lock:
            return [row["key"] for row in self.sent]

    def row(self, key):
        with self.lock:
            return next(row for row in self.sent if row["key"] == key)

    def outstanding(self):
        with self.lock:
            return list(self.open)

    def __call__(self, settings, place, directory, root, checks, queue, seconds, heard=None, product=None):
        arguments = {name: found for name, found in product.items() if name != "root"}
        key = of(arguments)
        with self.lock:
            self.sent.append({"key": key, "arguments": copy.deepcopy(arguments), "seconds": seconds, "queue": queue,
                              "folder": Path(directory).name, "beside": list(self.open),
                              "thread": threading.current_thread().name})
            self.open.append(key)
            self.most = max(self.most, len(self.open))
        try:
            if self.before is not None:
                self.before(key, self)
            found = None if self.answer is None else self.answer(key, self)
            return found if found is not None else (piece(self.value, *key), {"node": "cpu-1", "asked": 0, "partition": "cpu"})
        finally:
            with self.lock:
                self.open.remove(key)


def withdrawn(left):
    """What a batch does on its node until its sender withdraws it, as the executor ends its wait
    (SlurmExecutor._pause): ``left`` then says whether its sender was being stopped."""
    def wait(key):
        withdraw = check_executor._WITHDRAW.get()
        if withdraw is None or not withdraw.wait(batches.WAIT):
            raise AssertionError("the batch %s was not withdrawn" % (key,))
        left[key] = withdraw.leaving
        raise check_executor.Withdrawn("the render batch was withdrawn")
    return wait


@unittest.skipIf(trials.MISSING, trials.MISSING)
class Rendered(trials.Trial):
    """The sample film with three commands, rendered once for the class: what the batches of a test answer."""

    @classmethod
    def setUpClass(cls):
        render_tests.unconfined_where_no_sandbox(cls)
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        root = Path(cls.temporary.name).resolve() / "repository"
        head = sample.project(root)
        cls.value = product_runs.product(root, block=product_contract.normalize(trials.block(PROBE, FILM, MORE)), renders=[
            {"name": "first", "commit": head, "commands": ["film-small", "film", "film-48"], "trace": True, "visual": True},
            {"name": "second", "commit": head, "commands": ["film-small"], "look": "first"}], budget=900)

    def setUp(self):
        super().setUp()
        self.assertIsNone(self.value.get("reason"), self.value)
        os.environ.pop(check_executor.ENVIRONMENT, None)  # (the fixture's own patch of the environment puts it back)
        for patcher in (patch.object(check_executor, "detect", return_value={"kind": "slurm", "reason": "test"}),
                        patch.object(check_executor, "_command", fixture.unreachable)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.product = trials.block(PROBE, FILM, MORE)

    def tried(self, nodes, product=None, **more):
        """The record of a trial whose batches go to ``nodes``."""
        with patch.object(check_trial, "_on_node", nodes):
            return self.run_trial(product or self.product, **more)

    def here(self, rendered):
        """In the place of the renders of this machine: each answers its part, and ``rendered`` says which were made."""
        def product(root, budget, **arguments):
            rendered.append((of(arguments), threading.current_thread().name))
            return piece(self.value, *of(arguments))
        return patch.object(product_runs, "product", product)


class OrderTests(Rendered):
    """Which batches are outstanding together, and what each is sent with."""

    def test_without_the_setting_and_with_one_the_batches_go_one_after_another_from_the_trials_own_thread(self):
        for executor in (None, {"render_batches": 1}, {"render_batches": 1, "queue_timeout": 900}):
            nodes = Nodes(self.value)
            with self.subTest(executor=executor), \
                    patch.object(product_batches, "Ahead", side_effect=AssertionError("a batch was sent ahead")), \
                    patch.object(trial, "_left_behind", side_effect=AssertionError("another trial's batches were looked for")):
                record = self.tried(nodes, executor=executor)
                self.assertEqual((record["status"], nodes.keys(), nodes.most), ("ready", ORDER, 1))
                self.assertEqual([(row["beside"], row["thread"], row["folder"]) for row in nodes.sent],
                                 [([], threading.current_thread().name, folder) for folder in FOLDERS])
                self.assertNotIn("render_batches", record)
                self.assertEqual(record["comparison_seconds"]["full"],
                                 round(sum(row["seconds"] for row in record["commands"] if row["tier"] == "full"), 3))
                # Each batch may wait for its node what the owner's executor says a batch waits, and 600 s without a word.
                self.assertEqual({row["queue"] for row in nodes.sent}, {(executor or {}).get("queue_timeout", trial.QUEUE_SECONDS)})

    def test_with_the_setting_the_first_batch_goes_alone_and_the_others_together_never_more_than_it_says(self):
        alone = Nodes(self.value)
        expected = self.tried(alone)
        self.assertEqual((expected["status"], alone.keys()), ("ready", ORDER))
        for most in (2, 3, check_executor.MAX_WORKERS):
            width = min(most, len(ORDER) - 1)  # of the batches behind the first
            met = threading.Barrier(width)

            def before(key, nodes, met=met, width=width):
                # The first batches behind the first one stay on their nodes until as many as may be outstanding are.
                if key in ORDER[1:1 + width]:
                    met.wait(batches.WAIT)
            nodes, told = Nodes(self.value, before=before), []
            with self.subTest(render_batches=most):
                record = self.tried(nodes, executor={"render_batches": most}, tell=lambda stage, **facts: told.append((stage, facts)))
                self.assertEqual((record["status"], nodes.most, sorted(nodes.keys(), key=ORDER.index)), ("ready", width, ORDER))
                # The first batch says the kind of node of all: no other one is sent before it has answered.
                self.assertEqual((nodes.sent[0]["key"], nodes.sent[0]["beside"]), (ORDER[0], []))
                self.assertEqual([ORDER[0] in row["beside"] for row in nodes.sent], [False] * len(ORDER))
                # Each from a thread of its own, into the folder of its place in the sending.
                self.assertEqual({row["thread"].startswith("nanolize-render") for row in nodes.sent}, {True})
                self.assertEqual({row["key"]: row["folder"] for row in nodes.sent}, dict(zip(ORDER, FOLDERS)))
                # Each is sent with what it is sent with one after another: the same render, checks, processors,
                # time and wait, the first one's node as its kind of node, and of the files the first render
                # found those of its own command.
                for row in nodes.sent:
                    before_it = alone.row(row["key"])
                    self.assertEqual((own(row["arguments"]), row["seconds"], row["queue"]),
                                     (own(before_it["arguments"]), before_it["seconds"], before_it["queue"]), row["key"])
                first = self.value["renders"]["first"]["commands"]
                self.assertEqual(nodes.row(ORDER[3])["arguments"]["renders"][0]["look"],
                                 {"film-small": sorted(first["film-small"].get("intermediates") or ())})
                self.assertEqual(sorted(alone.row(ORDER[3])["arguments"]["renders"][0]["look"]), sorted(first))
                self.assertEqual([nodes.row(key)["arguments"]["kind"] for key in ORDER], [None] + [self.value["node"]] * 3)
                # The record is the one of the batches one after another. It names the setting, and a full
                # comparison takes what its commands take with that many at once, not their sum.
                self.assertEqual(stripped(record), stripped(expected))
                full = [row["seconds"] for row in record["commands"] if row["tier"] == "full"]
                self.assertEqual((record["render_batches"], record["comparison_seconds"]["full"], len(full)),
                                 (most, round(product_batches.estimate(full, most), 3), 2))
                self.assertEqual(record["comparison_seconds"]["full"], round(max(full), 3))
                self.assertEqual(expected["comparison_seconds"]["full"], round(sum(full), 3))
                # Whoever reads on is told of every batch, from whichever thread sent it.
                self.assertEqual(sum(1 for _, facts in told if (facts.get("batch") or {}).get("state") == "sent"), len(ORDER))
                self.assertEqual(told[-1][0], "reading")

    def test_the_batch_with_the_shortest_time_limit_goes_alone_and_the_first_is_held_to_its_kind_like_the_others(self):
        # The third command may take the least time: its batch is the one that is sent alone.
        product, lead = trials.block(PROBE, FILM, {**MORE, "timeout": 60}), ("first", "film-48")
        alone = Nodes(self.value)
        expected = self.tried(alone, product)
        self.assertEqual((expected["status"], alone.keys()), ("ready", ORDER))
        nodes = Nodes(self.value)
        record = self.tried(nodes, product, executor={"render_batches": 3})
        self.assertEqual((record["status"], sorted(nodes.keys(), key=ORDER.index)), ("ready", ORDER))
        # No other batch is sent before it has answered, and each is then held to its kind of node: also the first.
        self.assertEqual((nodes.sent[0]["key"], nodes.sent[0]["beside"]), (lead, []))
        self.assertEqual([lead in row["beside"] for row in nodes.sent], [False] * len(ORDER))
        self.assertEqual([nodes.row(key)["arguments"]["kind"] for key in ORDER],
                         [self.value["node"], self.value["node"], None, self.value["node"]])
        self.assertEqual([alone.row(key)["arguments"]["kind"] for key in ORDER], [None] + [self.value["node"]] * 3)
        # Each in the folder of its place in the sending, and the record is the one of the batches one after another.
        self.assertEqual({row["key"]: row["folder"] for row in nodes.sent}, dict(zip(ORDER, FOLDERS)))
        self.assertEqual(stripped(record), stripped(expected))
        # Where the first command's time limit is the shortest, or as short as the shortest, its batch goes alone.
        for product in (trials.block({**PROBE, "timeout": 60}, FILM, MORE), trials.block(PROBE, {**FILM, "timeout": 300}, MORE)):
            nodes = Nodes(self.value)
            self.assertEqual(self.tried(nodes, product, executor={"render_batches": 3})["status"], "ready")
            self.assertEqual((nodes.sent[0]["key"], [ORDER[0] in row["beside"] for row in nodes.sent]), (ORDER[0], [False] * 4))
            self.assertEqual([nodes.row(key)["arguments"]["kind"] for key in ORDER], [None] + [self.value["node"]] * 3)

    def test_the_second_render_waits_for_the_first_render_of_its_own_command_and_for_no_other(self):
        # The probe is declared last: its second render is told what its first render found, which is the third batch.
        product = trials.block(FILM, MORE, PROBE)
        order = [("first", "film"), ("first", "film-48"), ("first", "film-small"), ("second", "film-small")]
        alone = Nodes(self.value)
        expected = self.tried(alone, product)
        self.assertEqual((expected["status"], expected["command"], alone.keys()), ("ready", "film-small", order))

        def before(key, nodes):
            if key == ("first", "film-48"):  # still on its node when the second render of the probe is sent
                batches.until(lambda: ("second", "film-small") in nodes.keys())
        nodes = Nodes(self.value, before=before)
        record = self.tried(nodes, product, executor={"render_batches": 3})
        self.assertEqual((record["status"], sorted(nodes.keys(), key=order.index)), ("ready", order))
        second = nodes.row(("second", "film-small"))
        self.assertEqual((second["beside"], second["folder"]), ([("first", "film-48")], "batch-4"))
        self.assertEqual(second["arguments"]["renders"][0]["look"], {"film-small": sorted(
            self.value["renders"]["first"]["commands"]["film-small"].get("intermediates") or ())})
        self.assertEqual((nodes.sent[0]["key"], [order[0] in row["beside"] for row in nodes.sent]), (order[0], [False] * 4))
        self.assertEqual(stripped(record), stripped(expected))


class EndTests(Rendered):
    """Where a trial ends, and what becomes of the batches that are outstanding then."""

    def setUp(self):
        super().setUp()
        self.nothing = {"node": product_runs.here(), "tools": None, "seconds": 0.0, "reason": "product_tool_missing", "renders": {}}

    def test_the_record_is_the_one_of_batches_sent_one_after_another_wherever_the_trial_ends(self):
        gone = {"cause": "sbatch", "message": "the scheduler took no job", "asked": 0, "partition": "cpu"}
        local = {"cause": None, "message": "the checks of this process do not run on a node", "asked": 0, "partition": None}

        def other(key):
            return {**piece(self.value, *key), "seconds": 0.0, "reason": "other_node_kind", "renders": {}}, {"node": "cpu-2"}

        def decoded(key):
            found = piece(self.value, *key)
            return {**found, "tools": {**found["tools"], "build": "another build"}}, {"node": "cpu-1"}
        endings = {"rendered nothing": lambda key: (dict(self.nothing), {"node": "cpu-1"}),
                   "reached no node": lambda key: (None, dict(gone)),
                   "another kind of node": other,
                   "another decoder": decoded,
                   "rendered here": lambda key: (None, dict(local))}
        for name, ending in endings.items():
            for at in ORDER:
                records, sent, made = [], [], []
                for executor in (None, {"render_batches": 3}):
                    nodes, rendered = Nodes(self.value, answer=lambda key, nodes: ending(key) if key == at else None), []
                    with self.here(rendered):
                        records.append(self.tried(nodes, executor=executor))
                    sent.append(nodes.keys())
                    made.append(rendered)
                with self.subTest(ending=name, at=at):
                    self.assertEqual(stripped(records[1]), stripped(records[0]))
                    # What is rendered here is rendered by the trial's own thread, one after another, either way.
                    self.assertEqual(made[1], made[0])
                    self.assertEqual({thread for _, thread in made[1]} - {threading.current_thread().name}, set())
                    # No batch is left out that one after another is sent, and the first is the first either way.
                    self.assertLessEqual(set(sent[0]), set(sent[1]))
                    self.assertEqual((sent[0][0], sent[1][0]), (ORDER[0], ORDER[0]))
                    if name == "rendered here":
                        self.assertEqual((records[1]["status"], records[1]["where"]["kind"], "render_batches" in records[1],
                                          [key for key, _ in made[1]]),
                                         ("ready", "local", False, ORDER[ORDER.index(at):]))
                        self.assertEqual(records[1]["comparison_seconds"], records[0]["comparison_seconds"])
                    else:
                        self.assertEqual((records[1]["status"], made[1]), ("failed", []))
        self.assertEqual(records[0]["where"]["kind"], "local")

    def test_a_batch_that_was_sent_alone_and_got_no_node_or_rendered_nothing_ends_the_trial_with_no_other_sent(self):
        # The third command may take the least time: its batch is sent alone, before the first of the sending.
        product, lead = trials.block(PROBE, FILM, {**MORE, "timeout": 60}), ("first", "film-48")
        gone = {"cause": "sbatch", "message": "the scheduler took no job", "asked": 0, "partition": "cpu"}
        local = {"cause": None, "message": "the checks of this process do not run on a node", "asked": 0, "partition": None}
        for name, ending, reason in (("rendered nothing", lambda: (dict(self.nothing), {"node": "cpu-1"}), "product_tool_missing"),
                                     ("reached no node", lambda: (None, dict(gone)), "node_unavailable")):
            nodes = Nodes(self.value, answer=lambda key, nodes: ending() if key == lead else None)
            with self.subTest(ending=name), patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
                record = self.tried(nodes, product, executor={"render_batches": 3})
                self.assertEqual((record["status"], record["reason"], nodes.keys(), nodes.most, nodes.outstanding()),
                                 ("failed", reason, [lead], 1, []))
                # The record says what it says where the first batch of a trial ends it so.
                first = Nodes(self.value, answer=lambda key, nodes: ending() if key == ORDER[0] else None)
                expected = self.tried(first, product)
                self.assertEqual((record["status"], record["reason"], record["where"]), (expected["status"], expected["reason"], expected["where"]))
        # A trial whose checks are kept on this machine renders every batch here, in order, in its own thread.
        nodes, rendered = Nodes(self.value, answer=lambda key, nodes: (None, dict(local)) if key == lead else None), []
        with self.here(rendered):
            record = self.tried(nodes, product, executor={"render_batches": 3})
        self.assertEqual((record["status"], record["where"]["kind"], "render_batches" in record, nodes.keys(), [key for key, _ in rendered]),
                         ("ready", "local", False, [lead], ORDER))
        self.assertEqual({thread for _, thread in rendered}, {threading.current_thread().name})
        # The first batch on another kind of node than the one that went alone: the nodes did not serve the trial.
        nodes = Nodes(self.value, answer=lambda key, nodes: (
            {**piece(self.value, *key), "seconds": 0.0, "reason": "other_node_kind", "renders": {}}, {"node": "cpu-2"})
            if key == ORDER[0] else None)
        with patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
            record = self.tried(nodes, product, executor={"render_batches": 3})
        self.assertEqual((record["status"], record["reason"], record["where"]["unavailable"]["cause"], nodes.sent[0]["key"]),
                         ("failed", "node_unavailable", "other_node_kind", lead))

    def test_the_batches_behind_the_one_that_ended_the_trial_are_withdrawn_and_those_before_it_go_on(self):
        def ended(key, nodes):
            return (dict(self.nothing), {"node": "cpu-1"}) if key == ("first", "film-48") else None
        alone = Nodes(self.value, answer=ended)
        expected = self.tried(alone)
        self.assertEqual((expected["status"], expected["reason"], alone.keys()), ("failed", "product_tool_missing", ORDER[:3]))
        left = {}

        def before(key, nodes):
            if key == ("first", "film"):  # before the batch that ends the trial: it goes on, and answers after it
                batches.until(lambda: len(left) == 1)
            elif key == ("first", "film-48"):  # ends the trial while the batch behind it is on its node
                batches.until(lambda: ("second", "film-small") in nodes.outstanding())
            elif key == ("second", "film-small"):
                withdrawn(left)(key)
        nodes = Nodes(self.value, before=before, answer=ended)
        with patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
            record = self.tried(nodes, executor={"render_batches": 3})
        self.assertEqual(stripped(record), stripped(expected))
        # Withdrawn, and waited for until its slot is free: the trial itself goes on to its record.
        self.assertEqual((left, sorted(nodes.keys(), key=ORDER.index), nodes.outstanding()), ({("second", "film-small"): False}, ORDER, []))

    def test_a_trial_that_is_stopped_withdraws_every_batch_and_waits_for_no_slot(self):
        left = {}

        def before(key, nodes):
            if key != ORDER[0]:
                withdrawn(left)(key)
        nodes = Nodes(self.value, before=before)

        def stopped():  # the worker's stop arrives in the trial's own thread, which waits for its batches
            if len(nodes.outstanding()) == 3:
                raise SystemExit(1)
        with patch.object(product_batches, "_cancelled", stopped), self.assertRaises(SystemExit):
            self.tried(nodes, executor={"render_batches": 3})
        self.assertEqual((left, nodes.outstanding()), (dict.fromkeys(ORDER[1:], True), []))

    def test_a_scheduler_that_does_not_let_an_earlier_trials_batches_go_gives_the_trial_no_node(self):
        nodes = Nodes(self.value)
        silent = CheckExecutorUnavailable("the scheduler did not answer 300 s after a render batch had ended or was cancelled: "
                                          "its slot is not free for the next one (render_batches)",
                                          cause=check_executor.SCHEDULER_SILENT)
        with patch.object(trial, "_left_behind", side_effect=silent) as looked, \
                patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
            record = self.tried(nodes, executor={"render_batches": 2})
        self.assertEqual((record["status"], record["reason"], record["where"]["kind"], nodes.sent, "render_batches" in record),
                         ("failed", "node_unavailable", "node", [], False))
        self.assertEqual(record["where"]["unavailable"]["cause"], check_executor.SCHEDULER_SILENT)
        self.assertIn("its slot is not free for the next one", record["where"]["unavailable"]["message"])
        # Asked once, of the trials beside this one's folder, with the owner's setting.
        (folder, settings), = [call.args for call in looked.call_args_list]
        self.assertEqual((folder, settings["render_batches"]), (self.state / "jobs" / trial.DIRECTORY / record["trial_id"], 2))


def answers(value):
    """What the node of a batch of the scheduler's writes: the batch's own part of ``value``, from a node like
    this machine; nothing for a batch that asks for no render."""
    def answer(request, number):
        if not (request.get("arguments") or {}).get("renders"):
            return None
        return {"value": piece(value, *of(request["arguments"])), "node": dict(fixture.HERE)}
    return answer


class SchedulerTests(Rendered):
    """The trial's batches through its own executors, on a scheduler that counts what it holds."""

    def setUp(self):
        super().setUp()
        self.clock = None
        patcher = patch.object(check_trial, "_executor", lambda config: SlurmExecutor(
            config, command=self.cluster, sleep=self.clock.sleep if self.clock else batches.nap, clock=self.clock))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(lambda: self.assertEqual(check_executor._WAITING, set()))  # no batch is left waited for

    @staticmethod
    def asked(cluster):
        """What each batch the scheduler took was asked with, and submitted with, by (its render, its command)."""
        return {of(job["request"]["arguments"]): (own(job["request"]["arguments"]), batches.plain(" ".join(job["argv"])))
                for job in cluster.jobs}

    def test_no_more_batches_than_the_setting_says_are_with_the_scheduler_and_the_record_is_the_same(self):
        # One after another (a scheduler that ends a batch as it answers: nothing of it is seen at the next one).
        alone = self.cluster = batches.Cluster(answer=answers(self.value), ending=0)
        expected = self.run_trial(self.product)
        self.assertEqual((expected["status"], alone.most, [job["beside"] for job in alone.jobs], [of(job["request"]["arguments"])
                                                                                                  for job in alone.jobs]),
                         ("ready", 1, [[]] * 4, ORDER))
        self.assertEqual({bool(job["record"].get("render")) for job in alone.jobs}, {False})
        for most in (2, 3):
            width = min(most, len(ORDER) - 1)
            # The batches behind the first one run until as many as may be outstanding are, and each is being
            # ended by the scheduler for some looks after its node has answered.
            cluster = self.cluster = batches.Cluster(answer=answers(self.value), ending=3)
            cluster.holding = lambda job, cluster=cluster, width=width: (
                job["number"] > 0 and job["state"] == "RUNNING" and cluster.most < width)
            with self.subTest(render_batches=most):
                record = self.run_trial(self.product, executor={"render_batches": most})
                self.assertEqual((record["status"], cluster.most, cluster.held(), len(cluster.jobs)), ("ready", width, [], 4))
                # The first batch alone, and its slot seen free before the next one is the scheduler's.
                self.assertEqual((of(cluster.jobs[0]["request"]["arguments"]), [0 in job["beside"] for job in cluster.jobs]),
                                 (ORDER[0], [False] * 4))
                self.assertEqual({bool(job["record"].get("render")) for job in cluster.jobs}, {True})
                self.assertEqual(self.asked(cluster), self.asked(alone))
                self.assertEqual(stripped(record), stripped(expected))
                self.assertEqual(record["render_batches"], most)
                self.assertEqual({name: record["where"]["node"][name] for name in check_executor.NODE_IDENTITY}, fixture.HERE)

    def test_a_batch_that_waits_longer_for_its_node_than_the_owner_said_ends_the_trial_and_gives_its_slot_back(self):
        self.clock = fixture.Clock()  # a look at the scheduler a minute
        cluster = self.cluster = batches.Cluster(answer=answers(self.value), holding=lambda job: job["state"] == "PENDING")
        with patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
            record = self.run_trial(self.product, executor={"render_batches": 2, "queue_timeout": 45})
        self.assertEqual((record["status"], record["reason"], record["where"]["unavailable"]["cause"],
                          record["where"]["unavailable"]["answer"]),
                         ("failed", "node_unavailable", check_executor.QUEUE_LIMIT, "timed_out"))
        self.assertIn("did not start within 45 s in the queue", record["where"]["unavailable"]["message"])
        # The first batch, and no other: cancelled, and waited for until the scheduler showed it no more.
        self.assertEqual(([job["cancelled"] for job in cluster.jobs], cluster.held()), ([1], []))

    def test_what_a_trial_that_was_killed_left_with_the_scheduler_is_cancelled_and_waited_out_before_the_next_ones_batches(self):
        home = self.state / "jobs" / trial.DIRECTORY
        cluster = self.cluster = batches.Cluster(answer=answers(self.value), ending=3)

        def earlier(pid, **status):
            """A trial of before whose worker ``pid`` sent two batches that the scheduler still holds."""
            folder = home / uuid.uuid4().hex
            left = []
            for name in ("batch-2", "batch-3"):
                (folder / name).mkdir(parents=True)
                left.append(batches.Jobs.abandoned(self, {"job_dir": str(folder / name)}, cluster, pid))
            (folder / check_trial.STATE).write_text(json.dumps({
                "schema_version": 1, "operation": trial.OPERATION, "id": folder.name, "status": "running",
                "repository": str(self.root), **status}))
            return left
        # One whose state says that it runs and whose worker never put its name there (killed as it started), and
        # one whose worker lives: this process.
        killed = earlier(batches.gone_pid(), claimed_epoch=time.time() - 10 * check_trial.LAUNCH_SECONDS)
        running = earlier(os.getpid(), claimed_epoch=time.time(), worker=process_identity(os.getpid()))
        cluster.holding = lambda job: job["number"] < 4 and job["state"] == "PENDING"
        self.assertEqual(cluster.held(), [0, 1, 2, 3])
        record = self.run_trial(self.product, executor={"render_batches": 2})
        self.assertEqual(record["status"], "ready")
        # The killed trial's batches were cancelled and were gone before this trial's first batch was the
        # scheduler's; the running trial's are its own.
        self.assertEqual(([job["cancelled"] for job in killed], [job["cancelled"] for job in running]), ([1, 1], [0, 0]))
        self.assertEqual((cluster.jobs[4]["beside"], cluster.held()), ([2, 3], [2, 3]))
        self.assertEqual([batches.Jobs.record(job).get("released") for job in killed], [True, True])
        self.assertEqual(json.loads((killed[0]["folder"].parents[2] / check_trial.STATE).read_text())["status"], "interrupted")
        # A trial without the setting looks for none of that: its batches go as they always did.
        more = earlier(batches.gone_pid(), claimed_epoch=time.time() - 10 * check_trial.LAUNCH_SECONDS)
        cluster.holding = lambda job: job["number"] < 4 or (job in more and job["state"] == "PENDING")
        self.assertEqual(self.run_trial(self.product)["status"], "ready")
        self.assertEqual([job["cancelled"] for job in more], [0, 0])


class QueueTests(batches.Jobs):
    """How long a batch may wait for its node (SlurmExecutor._batch), by whose batch it is."""

    def test_a_trials_batch_waits_as_long_as_its_owner_said_also_where_it_leaves_nodes_out(self):
        for name, flag, queue, expected in (
                # A job's batch: ten times the owner's queue_timeout, and that itself where it leaves nodes out.
                ("job", {}, 45, [45, 450]),
                # A batch of a product's trial whose owner said how long a batch waits: that, either way.
                ("trial", {"product_trial": True}, 45, [45, 45]),
                ("short", {"product_trial": True}, 30, [30, 30]),
                # ... and of one whose owner said nothing, as it always was (check_trial._on_node: 600 s in tenths).
                ("silent", {}, 60, [60, 600])):
            config = {**self.settled(name, queue_timeout=queue), **flag}
            state = Path(config["job_dir"]) / check_executor.STATE
            state.write_text(json.dumps({**json.loads(state.read_text()), "avoid": ["node-9"]}))
            clock, waits = fixture.Steady(), []
            executor = SlurmExecutor(config, command=fixture.Scheduler(pending=True), sleep=clock.sleep, clock=clock)

            def heard(how, **facts):
                if how == "queued":
                    waits.append(facts["waits"])
            # The submission that leaves the node out, and then the job's own request (SlurmExecutor._submit).
            with self.subTest(name=name), check_executor.told(config, heard):
                with self.assertRaisesRegex(CheckExecutorUnavailable, "did not start within %d s in the queue" % expected[1]):
                    self.render(executor)
                self.assertEqual(waits, expected)


class WaitTests(trials.Trial):
    """The owner's ``queue_timeout`` in a trial: what a batch's job is configured with, and the trial's limits."""

    def test_the_job_of_a_trials_batch_is_given_the_owners_queue_timeout_as_it_is(self):
        configs = []

        class Executor:
            settings = {"partition": "cpu"}

            def _gpus(self, request):
                return 0

            def _apart(self, request):
                return False

            def batch_seconds(self, seconds):
                return 1000.0

            def call(self, function, seconds, **arguments):
                return {"answered": function}
        checks = [{"name": "product-command-film", "argv": ["true"], "timeout": 60}]
        rendering = {"root": str(self.root), "block": {"kind": "video"}, "renders": [], "kind": None, "limits": None,
                     "cpus": 1, "checks": checks}
        cases = (
            # A product's trial of an owner who said how long a batch waits: that number, also one below ten seconds.
            ({"kind": "auto", "queue_timeout": 5}, 5, {"product": rendering}, (5, True)),
            ({"kind": "auto", "queue_timeout": 1800, "render_batches": 4}, 1800, {"product": rendering}, (1800, True)),
            # One who said nothing: a tenth of the trial's 600 s, which a job's later batch waits ten times.
            ({"kind": "auto"}, 600, {"product": rendering}, (60, None)),
            # Every other batch of a trial, as it was: a tenth of what the trial lets it wait.
            ({"kind": "auto", "queue_timeout": 5}, 300, {}, (30, None)))
        with patch.object(check_trial, "_executor", lambda config: configs.append(config) or Executor()):
            for number, (settings, queue, more, _) in enumerate(cases):
                folder = self.base / ("batch-%d" % number)
                folder.mkdir()
                check_trial._on_node(settings, {"kind": "slurm", "reason": "test"}, folder, self.root, checks, queue, 5000, **more)
        self.assertEqual([(config["check_executor"]["queue_timeout"], config.get("product_trial")) for config in configs],
                         [expected for *_, expected in cases])
        self.assertEqual({(config["check_executor"]["kind"], config["check_executor"]["keep_alive"]) for config in configs},
                         {("slurm", 0)})
        self.assertEqual(configs[1]["check_executor"]["render_batches"], 4)  # the batch's job knows that it holds a slot

    def test_a_batch_waits_for_its_node_what_the_owner_said_and_ten_minutes_without_a_word(self):
        trials.NodeTests.on_nodes(self, fixture.Scheduler(pending=True))
        for executor, words in ((None, "within 600 s"), ({"queue_timeout": 45}, "within 45 s"), ({"queue_timeout": 5}, "within 5 s"),
                                ({"queue_timeout": 1800}, "within 1800 s")):
            with self.subTest(executor=executor), patch.object(product_runs, "product", side_effect=AssertionError("rendered here")):
                record = self.run_trial(executor=executor)
                self.assertEqual((record["status"], record["reason"], record["where"]["unavailable"]["answer"]),
                                 ("failed", "node_unavailable", "timed_out"))
                self.assertIn("did not start " + words + " in the queue", record["where"]["unavailable"]["message"])

    def test_a_trials_worker_is_given_the_wait_of_every_batch_as_the_owner_said_it(self):
        one = product_runs.EXPORT_SECONDS + 120 + product_runs.FINGERPRINT_SECONDS
        for executor, queue, commands in ((None, trial.QUEUE_SECONDS, (PROBE, FILM)), ({"queue_timeout": 1800}, 1800, (PROBE, FILM)),
                                          ({"queue_timeout": 1800, "render_batches": 4}, 1800, (PROBE, FILM, MORE)),
                                          ({"render_batches": 4}, trial.QUEUE_SECONDS, (PROBE, FILM, MORE))):
            with self.subTest(executor=executor), patch.object(check_trial, "_launch"), patch.object(trial, "WAIT_SECONDS", 0.05):
                claimed = trial.prepare(self.root, trials.block(*commands), str(self.state), executor=executor, allow_execution=True)
                state = json.loads((self.state / "jobs" / trial.DIRECTORY / claimed["trial_id"] / check_trial.STATE).read_text())
                # A batch a command and one more, each with a wait of its own; the renders' time is the commands'.
                self.assertEqual(state["limits"], {"queue_seconds": (len(commands) + 1) * queue,
                                                   "run_seconds": (len(commands) + 1) * one + len(commands) * trials.PICTURES})


class RealTests(trials.Trial):
    """A trial that renders, on the scheduler whose node is this machine."""

    @unittest.skipIf(render_tests.SANDBOX, render_tests.SANDBOX)
    def test_a_trial_whose_batches_render_together_is_the_trial_of_one_after_another(self):
        class Recording(fixture.Scheduler):
            def __init__(self, **more):
                super().__init__(**more)
                self.asked = []

            def __call__(self, argv):
                if argv[0] == "sbatch":
                    self.asked.append(json.loads((Path(argv[-1]).parent / "request.json").read_text()))
                return super().__call__(argv)
        records, asked = [], []
        for executor in (None, {"render_batches": 2}):
            scheduler = Recording(node={"SLURMD_NODENAME": "cpu-b07"})
            trials.NodeTests.on_nodes(self, scheduler)
            records.append(self.run_trial(trials.block(PROBE, FILM, MORE), executor=executor))
            asked.append({of(request["arguments"]): request["arguments"] for request in scheduler.asked
                          if request["function"] == "product"})
            self.assertEqual((records[-1]["status"], records[-1]["where"]["kind"]), ("ready", "node"), records[-1])
        alone, together = records
        self.assertEqual((alone.get("render_batches"), together.get("render_batches")), (None, 2))
        # The same four batches; each after the first on the first one's kind of node; the second render of the
        # compared command told the intermediate files of its own first render.
        self.assertEqual((list(asked[0]), sorted(asked[1], key=ORDER.index)), (ORDER, ORDER))
        for key in ORDER:
            self.assertEqual({name: found for name, found in own(asked[1][key]).items() if name != "kind"},
                             {name: found for name, found in own(asked[0][key]).items() if name != "kind"}, key)
        kinds = [asked[1][key]["kind"] for key in ORDER]
        self.assertEqual((kinds[0], kinds[1] == kinds[2] == kinds[3], {name: kinds[1][name] for name in check_executor.NODE_IDENTITY}),
                         (None, True, fixture.HERE))
        self.assertEqual(asked[1][ORDER[3]]["renders"][0]["look"], {"film-small": trials.SEGMENTS if trials.traced(together) else []})
        # What the trial says of the film is what it says one after another.
        for key in ("reproducible", "trace", "command", "tier", "need", "left_out", "acceptance", "segments", "tools", "notes"):
            self.assertEqual(together.get(key), alone.get(key), key)
        self.assertEqual(together["reproducible"], True)
        self.assertEqual([(row["id"], row["status"], row["where"]) for row in together["commands"]],
                         [(row["id"], row["status"], row["where"]) for row in alone["commands"]])
        self.assertEqual([(row["status"], row["where"]) for row in together["renders"]], [("rendered", "node")] * 2)
        full = [row["seconds"] for row in together["commands"] if row["tier"] == "full"]
        self.assertEqual(together["comparison_seconds"]["full"], round(max(full), 3))

    @unittest.skipIf(render_tests.SANDBOX or trials.NO_PICTURES, render_tests.SANDBOX or trials.NO_PICTURES)
    def test_a_film_that_is_encoded_from_picture_files_is_forecast_to_be_compared_by_them_either_way(self):
        shutil.rmtree(self.root)  # the sample's repository: the pictures project takes its place
        pictures.project(self.root)
        # A quick command of the film at half the size, and the film (the sample's own two commands): the first
        # batch renders the quick one, and its second render is outstanding beside the film's.
        product = trials.block(PROBE, FILM)
        records = []
        for executor in (None, {"render_batches": 2}):
            trials.NodeTests.on_nodes(self, fixture.Scheduler())
            records.append(self.run_trial(product, executor=executor))
            self.assertEqual((records[-1]["status"], records[-1]["reproducible"], records[-1]["where"]["kind"]),
                             ("ready", True, "node"), records[-1])
        alone, together = records
        self.assertEqual((together["acceptance"], together["notes"], together["need"]),
                         (alone["acceptance"], alone["notes"], alone["need"]))
        self.assertEqual(together["render_batches"], 2)
        if not trials.traced(together):
            self.skipTest("no trace where this test runs: " + str(together.get("trace_reason")))
        self.assertEqual(together["acceptance"], {"asked": "visual", "mode": "visual", "why": None, "because": None})


if __name__ == "__main__":
    unittest.main()
